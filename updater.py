# -*- coding: utf-8 -*-
"""面试点评器 · 自动更新（GitHub Release）

能力：
1) 版本检查    列出仓库全部 Release，按版本号取最高的一版，与 APP_VERSION 比对
2) 加速下载    GitHub 加速镜像自动测速 + 失败自动切换，流式下载并汇报进度
3) 软件内安装  下载完成后静默安装并自动重开软件（Inno Setup 安装包）
4) 适配规则包  从 Release 拉取规则包直接生效；把本机规则打包上传到 Release
5) 启动自检    软件启动后延迟在后台跑一次「规则包同步 + 版本检查 + 自动下载」

设计约束：
- 任何一步失败都只写日志 / 返回 ok=false，绝不阻断软件主流程
- 下载走 .part 临时文件，校验通过才改名，避免半个安装包被当成能用
- GitHub API 走 api.github.com（必要时用镜像代理），下载走镜像
"""

import os
import io
import re
import time
import json
import zipfile
import shutil
import socket
import subprocess
import threading

import requests

REPO = "lyckeven/InterviewLiveNote"
API = "https://api.github.com/repos/" + REPO
UA = "InterviewLiveNote-Updater"

# GitHub 加速镜像（前缀式）：最终地址 = 前缀 + 原始 GitHub 地址
MIRRORS = [
    ("ghfast", "https://ghfast.top/"),
    ("gh-proxy", "https://gh-proxy.com/"),
]
DIRECT = ("github", "")

CFG_NAME = "updater.json"
DEFAULT_SETTINGS = {
    "auto_check": True,        # 启动后自动检查新版本
    "auto_download": True,     # 发现新版本后自动在后台下载安装包
    "auto_install": False,     # 下载完直接静默安装（默认关，交给用户点）
    "auto_adapt": True,        # 启动后自动同步适配规则包
    "proxy": "auto",           # auto / github / ghfast / gh-proxy
    "github_token": "",        # 上传规则包用，仅存本机
    "skipped_version": "",     # 用户点过「跳过此版本」
}

_lock = threading.RLock()
_log = None
_DATA = ""
_APP_VERSION = "0"
_EXE_PATH = ""
_PROBE = {"ts": 0.0, "order": []}
_API_CHANNEL = {"ts": 0.0, "base": ""}
_CHECK_CACHE = {"ts": 0.0, "data": None}

# 下载状态（前端轮询）
DL = {
    "active": False, "name": "", "path": "", "done": 0, "total": 0, "pct": 0.0,
    "speed": 0.0, "mirror": "", "error": "", "finished": False,
    "verified": False, "started_at": 0.0, "elapsed": 0.0, "digest": "",
}
# 启动自检结果（前端读一次即可）
STARTUP = {"ran": False, "ts": 0.0, "msg": "", "has_update": False,
           "latest": "", "downloaded": False, "adapt": "", "error": ""}

_DL_THREAD = None
_CANCEL = threading.Event()


# --------------------------------------------------------------------------
# 初始化 / 设置
# --------------------------------------------------------------------------
def init(data_dir, app_version, exe_path="", logger=None):
    global _DATA, _APP_VERSION, _EXE_PATH, _log
    _DATA = data_dir
    _APP_VERSION = str(app_version or "0")
    _EXE_PATH = exe_path or ""
    _log = logger
    try:
        os.makedirs(_updates_dir(), exist_ok=True)
    except Exception:
        pass
    _recover()
    return {"data": _DATA, "version": _APP_VERSION}


def _recover():
    """启动时恢复“已下载待安装”的安装包，避免重启后更新入口失效"""
    try:
        upd = _updates_dir()
        if not os.path.isdir(upd):
            return
        cands = []
        for fn in os.listdir(upd):
            low = fn.lower()
            if low.endswith(".exe") and not low.startswith("apply_"):
                m = re.search(r"_v(\d+(?:\.\d+)*)\.exe$", fn, re.I)
                ver = m.group(1) if m else ""
                full = os.path.join(upd, fn)
                if ver and _APP_VERSION and not _newer(ver, _APP_VERSION):
                    continue          # 不比当前版本新，忽略
                cands.append((os.path.getmtime(full), full, fn, ver))
        if not cands:
            return
        cands.sort(reverse=True)
        _mt, full, fn, _ver = cands[0]
        size = os.path.getsize(full)
        _set_dl(active=False, finished=True, verified=False, path=full, name=fn,
                done=size, total=size, pct=100.0, speed=0.0, error="", mirror="cache",
                started_at=_mt, elapsed=0.0)
        _logmsg("恢复已下载安装包：%s（%s）" % (fn, _human(size)))
    except Exception as e:
        _logmsg("恢复已下载状态失败：%s" % e)


def _logmsg(msg):
    try:
        if _log is not None:
            _log.info("[updater] %s", msg)
        else:
            print("[updater] " + str(msg))
    except Exception:
        pass


def _updates_dir():
    return os.path.join(_DATA, "updates")


def _cfg_path():
    return os.path.join(_DATA, CFG_NAME)


def settings():
    out = dict(DEFAULT_SETTINGS)
    p = _cfg_path()
    if os.path.isfile(p):
        try:
            with open(p, "r", encoding="utf-8") as f:
                d = json.load(f) or {}
            if isinstance(d, dict):
                for k in DEFAULT_SETTINGS:
                    if k in d and d[k] is not None:
                        out[k] = d[k]
        except Exception:
            pass
    return out


def public_settings():
    """给前端看的设置（token 只回 has_token）"""
    s = settings()
    tok = str(s.get("github_token") or "")
    return {
        "auto_check": bool(s.get("auto_check")),
        "auto_download": bool(s.get("auto_download")),
        "auto_install": bool(s.get("auto_install")),
        "auto_adapt": bool(s.get("auto_adapt")),
        "proxy": str(s.get("proxy") or "auto"),
        "skipped_version": str(s.get("skipped_version") or ""),
        "has_token": bool(tok.strip()),
        "token_tail": ("…" + tok[-4:]) if len(tok) >= 8 else "",
        "mirrors": [{"name": n, "prefix": p} for n, p in MIRRORS] + [{"name": DIRECT[0], "prefix": ""}],
        "updates_dir": _updates_dir(),
    }


def save_settings(patch):
    """只接受白名单字段；token 传空串表示不改，传 '-' 表示清空"""
    s = settings()
    patch = patch or {}
    for k in ("auto_check", "auto_download", "auto_install", "auto_adapt"):
        if k in patch:
            s[k] = bool(patch[k])
    if "proxy" in patch:
        v = str(patch["proxy"] or "auto").strip()
        if v in ("auto", "github") or any(v == n for n, _ in MIRRORS):
            s["proxy"] = v
    if "github_token" in patch:
        v = str(patch["github_token"] or "").strip()
        if v == "-":
            s["github_token"] = ""
        elif v:
            s["github_token"] = v
    if "skipped_version" in patch:
        s["skipped_version"] = str(patch["skipped_version"] or "").strip().lstrip("vV")
    try:
        os.makedirs(_DATA, exist_ok=True)
        tmp = _cfg_path() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(s, f, ensure_ascii=False, indent=2)
        os.replace(tmp, _cfg_path())
    except Exception as e:
        _logmsg("保存设置失败：%s" % e)
    return public_settings()


# --------------------------------------------------------------------------
# 版本号比较
# --------------------------------------------------------------------------
def ver_key(v):
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else ()


def _newer(a, b):
    ka, kb = ver_key(a), ver_key(b)
    if not ka:
        return False
    if not kb:
        return True
    return ka > kb


# --------------------------------------------------------------------------
# 镜像测速与通道选择
# --------------------------------------------------------------------------
_PROBE_SRC = {"url": "", "ts": 0.0}


def _probe_url():
    """用一条已知存在的发布资产做测速（Range 1MB，代价极小）。
    优先用最近一次 check() 拿到的最新安装包直连地址；还不知道时退回当前版本资产地址
    （当前版本尚未发布时该地址必然 404，会导致测速全失败，所以必须优先用已知资产）。"""
    u = str(_PROBE_SRC.get("url") or "")
    if u and (time.time() - float(_PROBE_SRC.get("ts") or 0.0) < 1800):
        return u
    return ("https://github.com/%s/releases/download/v%s/%s"
            % (REPO, _APP_VERSION, "InterviewLiveNote_Setup_v%s.exe" % _APP_VERSION))


PROBE_BYTES = 1024 * 1024     # 每个通道实测下载 1.5MB 判速度
DL_THREADS = 6                # 分片并发数


def _probe_one(prefix, timeout=9, sample=PROBE_BYTES):
    """实测下载 sample 字节，返回 MB/s；失败返回 None。比看首字节延迟准得多"""
    url = (prefix + _probe_url()) if prefix else _probe_url()
    t = time.time()
    got = 0
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Range": "bytes=0-%d" % (sample - 1)},
                         timeout=(timeout, timeout), stream=True)
        try:
            if r.status_code not in (200, 206):
                return None
            for ch in r.iter_content(128 * 1024):
                got += len(ch)
                if got >= sample or time.time() - t > timeout:
                    break
        finally:
            r.close()
    except Exception:
        return None
    dt = max(time.time() - t, 0.05)
    return (got / 1048576.0) / dt if got > 0 else None


def mirror_order(force=False):
    """返回按优先级排好的 [(name, prefix)]；auto 模式先测速"""
    s = settings()
    mode = str(s.get("proxy") or "auto")
    named = dict(MIRRORS)
    if mode == "github":
        return [DIRECT]
    if mode in named:
        return [(mode, named[mode]), DIRECT]
    with _lock:
        if (not force and _PROBE["order"] and len(_PROBE["order"]) > 1
                and (time.time() - _PROBE["ts"] < 600)):
            return list(_PROBE["order"])
    cands = list(MIRRORS) + [DIRECT]      # 直连也参与比速度
    scored = []
    got = {}

    def _one(name, prefix):
        try:
            got[name] = _probe_one(prefix)
        except Exception:
            got[name] = None

    ths = [threading.Thread(target=_one, args=(n, p), daemon=True) for n, p in cands]  # 并行测速，省时
    for th in ths:
        th.start()
    for th in ths:
        th.join(timeout=12)
    for name, prefix in cands:
        sp = got.get(name)
        if sp:
            scored.append((sp, name, prefix))
    scored.sort(reverse=True)             # 速度快的排前面
    order = [(n, p) for _sp, n, p in scored]
    if not order:
        # 一个都测不通（比如当前版本还没发布、探针 URL 404）：不能只剩直连，
        # 保留全部加速通道按固定优先级挨个试，直连放最后兜底
        order = list(MIRRORS) + [DIRECT]
    if not any(n == "github" for n, _p in order):
        order.append(DIRECT)
    with _lock:
        _PROBE["order"] = order
        _PROBE["ts"] = time.time()
    _logmsg("通道测速：%s" % ("、".join("%s %.2fMB/s" % (n, sp) for sp, n, _p in scored) or "全部失败，回退直连"))
    return list(order)


# --------------------------------------------------------------------------
# GitHub API（直连优先，失败换镜像代理）
# --------------------------------------------------------------------------
def _api_get(path, timeout=15, token=""):
    """path 形如 /releases?per_page=30，会拼到仓库 API 前缀后面"""
    bases = []
    with _lock:
        cached = _API_CHANNEL["base"] if (time.time() - _API_CHANNEL["ts"] < 900) else ""
    if cached:
        bases.append(cached)
    bases.append(API)
    for name, prefix in MIRRORS:
        bases.append(prefix.rstrip("/") + "/" + API)
    seen = set()
    last_err = ""
    got_404 = False
    for base in bases:
        if base in seen:
            continue
        seen.add(base)
        url = base + path
        h = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
        if token:
            h["Authorization"] = "Bearer " + token
        try:
            r = requests.get(url, headers=h, timeout=timeout)
        except Exception as e:
            last_err = "%s：%s" % (base, e)
            continue
        if r.status_code == 200:
            with _lock:
                _API_CHANNEL["base"] = base
                _API_CHANNEL["ts"] = time.time()
            try:
                return True, r.json()
            except Exception as e:
                last_err = "解析返回失败：%s" % e
                continue
        if r.status_code in (403, 429):
            last_err = "GitHub 接口访问受限（限流），请稍后再试"
            continue
        if r.status_code == 404:
            got_404 = True      # 可能是通道问题，继续换通道确认
            last_err = "仓库或资源不存在（404）"
            continue
        last_err = "GitHub 返回状态码 %s" % r.status_code
    return False, {"status": 404 if got_404 else 0, "msg": last_err or "网络不可用"}


# --------------------------------------------------------------------------
# 版本检查
# --------------------------------------------------------------------------
def _pick_assets(assets):
    setup, adapt = None, None
    for a in assets or []:
        name = str(a.get("name") or "")
        low = name.lower()
        if low.endswith(".exe") and ("setup" in low or "安装" in name):
            if setup is None or int(a.get("size") or 0) > int(setup.get("size") or 0):
                setup = a
        if low.endswith(".zip") and "adapt" in low:
            if adapt is None or str(a.get("name") or "") == "adapt_pack.zip":
                adapt = a
    return setup, adapt


def _release_info(d):
    setup, adapt = _pick_assets(d.get("assets"))
    tag = str(d.get("tag_name") or "").strip()
    notes = str(d.get("body") or "").strip()
    if len(notes) > 1200:
        notes = notes[:1200] + "…"
    return {
        "tag": tag,
        "version": tag.lstrip("vV"),
        "name": str(d.get("name") or tag),
        "body": notes,
        "published_at": str(d.get("published_at") or d.get("created_at") or ""),
        "html_url": str(d.get("html_url") or ""),
        "setup": setup or {},
        "adapt": adapt or {},
    }


def list_releases(timeout=15):
    ok, d = _api_get("/releases?per_page=30", timeout=timeout)
    if not ok:
        return False, d.get("msg") or "获取 Release 列表失败"
    if not isinstance(d, list):
        return False, "GitHub 返回格式异常"
    rels = []
    for r in d:
        if r.get("draft"):
            continue
        if r.get("prerelease"):
            continue
        info = _release_info(r)
        if not ver_key(info["version"]):
            continue        # 没有版本号的（如规则包专用的 adapt-latest）不参与软件升级
        rels.append(info)
    rels.sort(key=lambda x: ver_key(x["version"]), reverse=True)
    return True, rels


def check(force=False, timeout=15):
    """检查新版本；结果缓存 5 分钟"""
    with _lock:
        if (not force) and _CHECK_CACHE["data"] and (time.time() - _CHECK_CACHE["ts"] < 300):
            out = dict(_CHECK_CACHE["data"])
            out["cached"] = True
            return out
    ok, rels = list_releases(timeout=timeout)
    if not ok:
        return {"ok": False, "current": _APP_VERSION, "msg": rels}
    latest = rels[0] if rels else None
    if not latest:
        return {"ok": False, "current": _APP_VERSION, "msg": "仓库还没有可用的正式版本（Release）"}
    s = settings()
    skipped = str(s.get("skipped_version") or "")
    has = _newer(latest["version"], _APP_VERSION)
    adapt_asset = latest["adapt"] or next((r["adapt"] for r in rels if r["adapt"]), {}) or {}
    urls = []
    try:
        _dl_url = str((latest.get("setup") or {}).get("browser_download_url") or "")
        if _dl_url:
            _PROBE_SRC["url"] = _dl_url
            _PROBE_SRC["ts"] = time.time()
    except Exception:
        pass
    if latest["setup"].get("browser_download_url"):
        for name, prefix in mirror_order():
            urls.append({"mirror": name,
                         "url": (prefix + latest["setup"]["browser_download_url"]) if prefix
                         else latest["setup"]["browser_download_url"]})
    out = {
        "ok": True,
        "current": _APP_VERSION,
        "latest": latest["version"],
        "tag": latest["tag"],
        "has_update": bool(has and latest["version"] != skipped),
        "raw_has_update": bool(has),
        "skipped": bool(has and latest["version"] == skipped and skipped),
        "url": latest["html_url"] or ("https://github.com/%s/releases" % REPO),
        "published_at": latest["published_at"],
        "name": latest["name"],
        "notes": latest["body"],
        "download": {
            "name": str(latest["setup"].get("name") or ""),
            "size": int(latest["setup"].get("size") or 0),
            "digest": str(latest["setup"].get("digest") or ""),
            "urls": urls,
        },
        "adapt": {
            "name": str(adapt_asset.get("name") or ""),
            "size": int(adapt_asset.get("size") or 0),
            "url": str(adapt_asset.get("browser_download_url") or ""),
        },
        "cached": False,
        "checked_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with _lock:
        _CHECK_CACHE["data"] = dict(out)
        _CHECK_CACHE["ts"] = time.time()
    return out


# --------------------------------------------------------------------------
# 下载安装包
# --------------------------------------------------------------------------
def _dl_state():
    with _lock:
        return dict(DL)


def _set_dl(**kw):
    with _lock:
        DL.update(kw)


def _human(n):
    try:
        n = float(n)
    except Exception:
        return "?"
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return ("%.0f%s" % (n, u)) if u == "B" else ("%.1f%s" % (n, u))
        n /= 1024.0
    return "?"


def _verify(path, size=0, digest=""):
    try:
        if size and os.path.getsize(path) != int(size):
            return False, "文件大小不一致（%s / 应为 %s）" % (_human(os.path.getsize(path)), _human(size))
    except OSError as e:
        return False, "读取文件失败：%s" % e
    dig = str(digest or "")
    if dig.startswith("sha256:"):
        import hashlib
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1024 * 1024), b""):
                h.update(chunk)
        if h.hexdigest().lower() != dig.split(":", 1)[1].strip().lower():
            return False, "SHA256 校验不通过，安装包可能下载损坏"
    return True, ""


def _download(url, dest, total=0, name=""):
    """下载到 dest；大文件走多线程分片并发，小文件单流"""
    part = dest + ".part"
    if total and total >= 8 * 1024 * 1024:
        return _download_multi(url, part, dest, total)
    return _download_single(url, part, dest, total)


def _rm_quiet(path):
    """尽力清理临时文件：取消/失败时立即释放已占用的磁盘空间"""
    try:
        if path and os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


def _finish_part(part, dest, done, t0):
    try:
        if os.path.isfile(dest):
            os.remove(dest)
        os.replace(part, dest)
    except Exception as e:
        return False, "写入安装包失败：%s" % e
    _set_dl(done=done, pct=100.0, elapsed=round(time.time() - t0, 1))
    return True, ""


def _download_single(url, part, dest, total=0):
    """单流下载（小文件或服务器不支持 Range 时用）"""
    done = 0
    t0 = time.time()
    last_t = t0
    last_done = 0
    try:
        r = requests.get(url, headers={"User-Agent": UA}, timeout=(10, 40), stream=True)
        try:
            if r.status_code not in (200, 206):
                return False, "HTTP %s" % r.status_code
            real_total = int(r.headers.get("Content-Length") or 0) or total
            _set_dl(total=real_total, done=0, pct=0.0)
            with open(part, "wb") as f:
                for chunk in r.iter_content(256 * 1024):
                    if _CANCEL.is_set():
                        _rm_quiet(part)
                        return False, "已取消"
                    if not chunk:
                        continue
                    f.write(chunk)
                    done += len(chunk)
                    now = time.time()
                    if now - last_t >= 0.4:
                        sp = (done - last_done) / max(now - last_t, 0.001)
                        _set_dl(done=done, speed=sp,
                                pct=round(100.0 * done / real_total, 1) if real_total else 0.0,
                                elapsed=round(now - t0, 1))
                        last_t, last_done = now, done
        finally:
            r.close()
    except Exception as e:
        try:
            os.remove(part)
        except OSError:
            pass
        return False, "%s：%s" % (type(e).__name__, e)
    return _finish_part(part, dest, done, t0)


def _download_multi(url, part, dest, total):
    """分片并发下载：单连接被限速时，多连接能明显提速；单片失败自动续传重试"""
    n = DL_THREADS if total >= 32 * 1024 * 1024 else 4
    seg = (total + n - 1) // n
    try:
        with open(part, "wb") as f:
            f.truncate(total)
    except Exception as e:
        return False, "创建临时文件失败：%s" % e

    prog = [0] * n
    lock = threading.Lock()
    errs = []
    stop = threading.Event()

    def worker(i):
        s0 = i * seg
        e0 = min(total - 1, s0 + seg - 1)
        if s0 > e0:
            return
        for attempt in range(4):
            if _CANCEL.is_set() or stop.is_set():
                return
            with lock:
                have = prog[i]
            pos = s0 + have
            if pos > e0:
                return
            try:
                r = requests.get(url, headers={"User-Agent": UA, "Range": "bytes=%d-%d" % (pos, e0)},
                                 stream=True, timeout=(10, 45))
                try:
                    if r.status_code not in (200, 206):
                        raise IOError("HTTP %s" % r.status_code)
                    if r.status_code == 200 and not (s0 == 0 and e0 == total - 1):
                        raise IOError("该通道不支持分片下载")
                    with open(part, "r+b") as f:
                        f.seek(pos)
                        for chunk in r.iter_content(256 * 1024):
                            if _CANCEL.is_set() or stop.is_set():
                                return
                            if not chunk:
                                continue
                            f.write(chunk)
                            with lock:
                                prog[i] += len(chunk)
                    return
                finally:
                    r.close()
            except Exception as ex:
                errs.append(str(ex))
                time.sleep(1.0 + attempt)

    t0 = time.time()
    ths = [threading.Thread(target=worker, args=(i,), daemon=True) for i in range(n)]
    for th in ths:
        th.start()
    last_t, last_done = t0, 0
    while any(th.is_alive() for th in ths):
        if _CANCEL.is_set():
            stop.set()
            break
        time.sleep(0.4)
        with lock:
            done = sum(prog)
        now = time.time()
        sp = (done - last_done) / max(now - last_t, 0.001)
        _set_dl(done=done, total=total, speed=sp,
                pct=round(100.0 * done / total, 1) if total else 0.0,
                elapsed=round(now - t0, 1))
        last_t, last_done = now, done
    stop.set()
    for th in ths:
        th.join(timeout=3)
    if _CANCEL.is_set():
        _rm_quiet(part)          # 取消后立刻释放已占用的临时文件
        return False, "已取消"
    with lock:
        done = sum(prog)
    if done < total:
        _rm_quiet(part)
        return False, "下载不完整（%s / %s）%s" % (
            _human(done), _human(total), ("：" + errs[-1]) if errs else "")
    return _finish_part(part, dest, done, t0)


def _dl_worker(plan):
    name = plan.get("name") or "setup.exe"
    size = int(plan.get("size") or 0)
    digest = plan.get("digest") or ""
    dest = os.path.join(_updates_dir(), re.sub(r"[\\/:*?\"<>|]", "_", name))
    _logmsg("开始下载 %s（%s）" % (name, _human(size)))
    errs = []
    for one in plan.get("urls") or []:
        mirror = one.get("mirror") or ""
        url = one.get("url") or ""
        if not url:
            continue
        _set_dl(mirror=mirror, error="", done=0, pct=0.0)
        ok, msg = _download(url, dest, total=size, name=name)
        if ok:
            vok, vmsg = _verify(dest, size, digest)
            if vok:
                _set_dl(active=False, finished=True, verified=True, path=dest, name=name,
                        total=size or _safe_size(dest), done=_safe_size(dest), pct=100.0,
                        error="", mirror=mirror)
                _logmsg("下载完成：%s（镜像 %s，%s）" % (dest, mirror, _human(_safe_size(dest))))
                return
            errs.append("%s 校验失败：%s" % (mirror, vmsg))
            try:
                os.remove(dest)
            except OSError:
                pass
        else:
            errs.append("%s 失败：%s" % (mirror, msg))
        if _CANCEL.is_set():
            break
    if _CANCEL.is_set():
        _set_dl(active=False, finished=False, error="已取消下载")
        _logmsg("下载已取消")
        return
    _set_dl(active=False, finished=False, error="；".join(errs) or "所有下载通道均失败")
    _logmsg("下载失败：%s" % ("；".join(errs) or "无可用通道"))


def _safe_size(p):
    try:
        return os.path.getsize(p)
    except OSError:
        return 0


def start_download(force=False):
    """后台下载最新安装包；已在下载中则直接返回当前状态"""
    global _DL_THREAD
    with _lock:
        if DL["active"]:
            return {"ok": True, "msg": "已在下载中", "state": dict(DL)}
        if not force and DL["finished"] and DL["path"] and os.path.isfile(DL["path"]):
            return {"ok": True, "msg": "安装包已就绪", "state": dict(DL)}
    info = check(force=True)
    if not info.get("ok"):
        return {"ok": False, "msg": info.get("msg") or "检查更新失败"}
    urls = (info.get("download") or {}).get("urls") or []
    if not urls:
        return {"ok": False, "msg": "该版本没有可下载的安装包（Release 未上传 Setup 资产）"}
    plan = {"name": info["download"]["name"], "size": info["download"]["size"],
            "digest": info["download"]["digest"], "urls": urls}
    _CANCEL.clear()
    try:                                  # 清掉上次异常退出残留的半截文件
        upd = _updates_dir()
        for fn in os.listdir(upd):
            if fn.endswith(".part"):
                _rm_quiet(os.path.join(upd, fn))
    except OSError:
        pass
    _set_dl(active=True, finished=False, verified=False, path="", name=plan["name"],
            digest=str(plan.get("digest") or ""),
            done=0, total=int(plan["size"] or 0), pct=0.0, speed=0.0, error="",
            started_at=time.time(), elapsed=0.0, mirror="")
    _DL_THREAD = threading.Thread(target=_dl_worker, args=(plan,), daemon=True, name="upd-dl")
    _DL_THREAD.start()
    return {"ok": True, "msg": "已开始下载", "state": _dl_state()}


def cancel_download():
    _CANCEL.set()
    with _lock:
        if DL["active"]:
            DL["error"] = "正在取消…"
    return {"ok": True, "state": _dl_state()}


# --------------------------------------------------------------------------
# 安装
# --------------------------------------------------------------------------
def _app_dir():
    if _EXE_PATH:
        return os.path.dirname(os.path.abspath(_EXE_PATH))
    import sys
    return os.path.dirname(os.path.abspath(sys.executable))


def _app_exe():
    if _EXE_PATH:
        return os.path.abspath(_EXE_PATH)
    import sys
    return os.path.abspath(sys.executable)


def _write_apply_bat(installer, exe):
    """生成静默安装批处理：等主进程退出 -> 静默安装 -> 重启软件 -> 自删"""
    bat = os.path.join(_updates_dir(), "apply_update.bat")
    lines = [
        "@echo off",
        "chcp 936 >nul 2>&1",
        "timeout /t 2 /nobreak >nul",
        'taskkill /f /im "%s" >nul 2>&1' % os.path.basename(exe),
        "timeout /t 2 /nobreak >nul",
        '"%s" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS' % installer,
        "timeout /t 2 /nobreak >nul",
        'start "" "%s"' % exe,
        'del "%~f0" >nul 2>&1',
    ]
    # cmd 默认按 GBK 解析，脚本里有中文路径，必须用 cp936 写
    with open(bat, "w", encoding="gbk", errors="replace", newline="\r\n") as f:
        f.write("\r\n".join(lines) + "\r\n")
    return bat


def install(on_exit=None, wait=1.2):
    """静默安装已下载的安装包；调用方负责随后退出进程"""
    st = _dl_state()
    path = st.get("path") or ""
    if not path or not os.path.isfile(path):
        return {"ok": False, "msg": "还没有下载好安装包，请先下载"}
    if not st.get("verified"):
        dig = str(st.get("digest") or "")
        size = int(st.get("total") or 0)
        if not dig:                    # 重启后内存态丢失，用 Release 元数据兜底校验
            info = check(force=False)
            dl = (info or {}).get("download") or {}
            if dl.get("name") == os.path.basename(path):
                dig = str(dl.get("digest") or "")
                size = size or int(dl.get("size") or 0)
        ok, msg = _verify(path, size, dig)
        if not ok:
            return {"ok": False, "msg": msg}
        _set_dl(verified=True)
    exe = _app_exe()
    try:
        bat = _write_apply_bat(path, exe)
    except Exception as e:
        return {"ok": False, "msg": "写安装脚本失败：%s" % e}
    try:
        flags = 0
        if os.name == "nt":
            flags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | \
                    getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
        subprocess.Popen(["cmd", "/c", bat], close_fds=True, creationflags=flags,
                         cwd=_updates_dir())
    except Exception as e:
        return {"ok": False, "msg": "启动安装程序失败：%s" % e}
    _logmsg("已启动静默安装：%s" % path)

    def _bye():
        time.sleep(wait)
        _logmsg("安装程序接管，主进程退出")
        try:
            if on_exit:
                on_exit()
        except Exception:
            pass
        os._exit(0)

    threading.Thread(target=_bye, daemon=True, name="upd-exit").start()
    return {"ok": True, "msg": "正在安装新版本，软件会自动重启", "installer": path}


# --------------------------------------------------------------------------
# 适配规则包：从 Release 拉取 / 上传到 Release
# --------------------------------------------------------------------------
def _download_bytes(url, timeout=30):
    r = requests.get(url, headers={"User-Agent": UA}, timeout=(10, timeout))
    try:
        if r.status_code != 200:
            raise RuntimeError("HTTP %s" % r.status_code)
        return r.content
    finally:
        r.close()


def _fetch_adapt_zip(timeout=30):
    """按镜像顺序下载规则包 zip 字节"""
    ok, rels = list_releases(timeout=15)
    if not ok:
        raise RuntimeError(rels)
    asset = {}
    for rel in rels:
        if rel.get("adapt"):
            asset = rel["adapt"]
            break
    if not asset.get("browser_download_url"):
        # 软件 Release 上没有，再看看规则包专用 Release
        ok2, d = _api_get("/releases/tags/adapt-latest")
        if ok2 and isinstance(d, dict):
            _s, ad = _pick_assets(d.get("assets"))
            if ad:
                asset = ad
    if not asset.get("browser_download_url"):
        raise RuntimeError("GitHub 上还没有发布适配规则包")
    last = ""
    for name, prefix in mirror_order():
        url = (prefix + asset["browser_download_url"]) if prefix else asset["browser_download_url"]
        try:
            data = _download_bytes(url, timeout=timeout)
            if zipfile.is_zipfile(io.BytesIO(data)):
                return data, str(asset.get("name") or "adapt_pack.zip"), name
            last = "%s：返回内容不是 zip" % name
        except Exception as e:
            last = "%s：%s" % (name, e)
    raise RuntimeError("规则包下载失败（%s）" % (last or "无可用通道"))


def _zip_manifest(data):
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "manifest.json" in zf.namelist():
                return json.loads(zf.read("manifest.json").decode("utf-8-sig"))
    except Exception:
        pass
    return {}


def adapt_remote(force=False):
    """检查 GitHub 上是否有更新的适配规则包"""
    try:
        import adapt_rules
        local = adapt_rules.manifest() or {}
        local_v = str(local.get("version") or "")
    except Exception:
        local_v = ""
    try:
        data, name, mirror = _fetch_adapt_zip()
    except Exception as e:
        return {"ok": False, "msg": str(e), "local": local_v}
    man = _zip_manifest(data)
    remote_v = str(man.get("version") or "")
    return {
        "ok": True,
        "local": local_v,
        "remote": remote_v,
        "has_update": bool(remote_v and (not local_v or remote_v != local_v)),
        "name": name,
        "bytes": len(data),
        "manifest": man,
        "mirror": mirror,
        "published_at": str(man.get("exported_at") or man.get("imported_at") or ""),
    }


def adapt_pull(force=False):
    """下载远端规则包并立即生效"""
    try:
        data, name, mirror = _fetch_adapt_zip()
    except Exception as e:
        return {"ok": False, "msg": str(e)}
    man = _zip_manifest(data)
    try:
        import adapt_rules
        st = adapt_rules.import_pack(data, name or "adapt_pack.zip", origin="release")
    except Exception as e:
        return {"ok": False, "msg": "规则包导入失败：%s" % e}
    st["ok"] = True
    st["msg"] = "已同步 GitHub 上的规则包 v%s（来自 %s）" % (man.get("version") or "?", mirror)
    _logmsg(st["msg"])
    return st


def adapt_publish(notes=""):
    """把当前生效规则打包上传到 GitHub Release（tag: adapt-latest）"""
    s = settings()
    token = str(s.get("github_token") or "").strip()
    if not token:
        return {"ok": False, "msg": "还没有配置 GitHub Token，无法上传（设置 → 关于 → 更新设置里填）"}
    try:
        import adapt_rules
        data = adapt_rules.export_pack()
        man = adapt_rules.manifest() or {}
    except Exception as e:
        return {"ok": False, "msg": "打包当前规则失败：%s" % e}
    ver = str(man.get("version") or time.strftime("%Y%m%d"))
    hdr = {"User-Agent": UA, "Accept": "application/vnd.github+json",
           "Authorization": "Bearer " + token}
    # 1) 取或建 adapt-latest 这个 Release
    rid = None
    try:
        r = requests.get(API + "/releases/tags/adapt-latest", headers=hdr, timeout=20)
        if r.status_code == 200:
            rid = (r.json() or {}).get("id")
        elif r.status_code not in (404,):
            return {"ok": False, "msg": "查询规则包 Release 失败：HTTP %s" % r.status_code}
    except Exception as e:
        return {"ok": False, "msg": "连接 GitHub 失败：%s" % e}
    body = {
        "tag_name": "adapt-latest",
        "name": "适配规则包（自动更新源）",
        "body": str(notes or ("规则包 v%s，由面试点评器 v%s 上传\n\n%s"
                              % (ver, _APP_VERSION, man.get("name") or ""))),
        "prerelease": True,
        "draft": False,
    }
    try:
        if rid:
            r = requests.patch(API + "/releases/%s" % rid, headers=hdr, json=body, timeout=20)
        else:
            body["make_latest"] = "false"
            r = requests.post(API + "/releases", headers=hdr, json=body, timeout=20)
        if r.status_code not in (200, 201):
            return {"ok": False, "msg": "创建/更新 Release 失败：HTTP %s %s"
                    % (r.status_code, str(r.text or "")[:200])}
        rel = r.json() or {}
        rid = rel.get("id")
    except Exception as e:
        return {"ok": False, "msg": "创建 Release 异常：%s" % e}
    # 2) 删掉同名旧资产
    try:
        for a in rel.get("assets") or []:
            if str(a.get("name") or "").lower() == "adapt_pack.zip":
                requests.delete(API + "/releases/assets/%s" % a.get("id"), headers=hdr, timeout=20)
    except Exception:
        pass
    # 3) 上传新资产
    up_url = "https://uploads.github.com/repos/%s/releases/%s/assets?name=adapt_pack.zip" % (REPO, rid)
    try:
        r = requests.post(up_url, headers={**{k: v for k, v in hdr.items()},
                                           "Content-Type": "application/zip"},
                          data=data, timeout=120)
        if r.status_code not in (200, 201):
            return {"ok": False, "msg": "上传规则包失败：HTTP %s %s"
                    % (r.status_code, str(r.text or "")[:200])}
        asset = r.json() or {}
    except Exception as e:
        return {"ok": False, "msg": "上传规则包异常：%s" % e}
    msg = "已上传规则包 v%s（%s）" % (ver, _human(len(data)))
    _logmsg(msg)
    return {"ok": True, "msg": msg, "version": ver, "bytes": len(data),
            "url": str(asset.get("browser_download_url") or ""),
            "release": "https://github.com/%s/releases/tag/adapt-latest" % REPO}


# --------------------------------------------------------------------------
# 启动自检（后台线程，延迟执行）
# --------------------------------------------------------------------------
def startup_worker(delay=12, on_exit=None):
    def run():
        time.sleep(max(2, int(delay or 12)))
        s = settings()
        res = {"ran": True, "ts": time.time(), "msg": "", "has_update": False,
               "latest": "", "downloaded": False, "adapt": "", "error": ""}
        msgs = []
        # 1) 适配规则包
        if s.get("auto_adapt"):
            try:
                a = adapt_remote()
                if a.get("ok") and a.get("has_update"):
                    st = adapt_pull()
                    if st.get("ok"):
                        res["adapt"] = "规则包已更新到 v%s" % (a.get("remote") or "?")
                        msgs.append(res["adapt"])
                    else:
                        res["adapt"] = "规则包同步失败：%s" % st.get("msg")
                elif a.get("ok"):
                    res["adapt"] = "规则包已是最新 v%s" % (a.get("remote") or a.get("local") or "?")
            except Exception as e:
                res["adapt"] = "规则包同步异常：%s" % e
        # 2) 版本检查
        if s.get("auto_check"):
            try:
                info = check(force=True)
                if not info.get("ok"):
                    res["error"] = info.get("msg") or "检查更新失败"
                elif info.get("has_update"):
                    res["has_update"] = True
                    res["latest"] = info.get("latest") or ""
                    msgs.append("发现新版本 v%s" % res["latest"])
                    if s.get("auto_download"):
                        r = start_download()
                        if r.get("ok"):
                            msgs.append("已开始后台下载")
                            if s.get("auto_install"):
                                for _i in range(900):
                                    if _dl_state().get("finished") or not _dl_state().get("active"):
                                        break
                                    time.sleep(2)
                                if _dl_state().get("finished"):
                                    ir = install(on_exit=on_exit)
                                    res["downloaded"] = bool(ir.get("ok"))
                                    msgs.append(ir.get("msg") or "")
                            else:
                                res["downloaded"] = True
                        else:
                            res["error"] = r.get("msg") or ""
            except Exception as e:
                res["error"] = "检查更新异常：%s" % e
        res["msg"] = "；".join([m for m in msgs if m])
        with _lock:
            STARTUP.update(res)
        _logmsg("启动自检：%s" % (res["msg"] or res["error"] or "无更新"))

    t = threading.Thread(target=run, daemon=True, name="upd-startup")
    t.start()
    return t


def state():
    with _lock:
        st = dict(STARTUP)
        st["dl"] = dict(DL)
        ready = bool(DL["finished"] and DL["path"] and os.path.isfile(DL["path"]))
        st["downloaded"] = ready
        st["downloaded_path"] = DL["path"] if ready else ""
        st["downloaded_size"] = DL["total"] if ready else 0
        st["version"] = _APP_VERSION
        st["checked_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(st["ts"])) if st.get("ts") else ""
        return st
