---
AIGC:
    Label: "1"
    ContentProducer: 001191440300708461136T1XGW3
    ProduceID: 085864f8e2380e58c14cbcb129ac0e68_e59e6c73eb5b11f1aa8b525400dc9a98
    ReservedCode1: eZkBMp9+H1d2fGdrwxoL1+byP0k0V8b3BW27Xr3Gw8jlgSJbc/p/wFFwqO1A9veYoX9dA+IglF4TYuWCnhAyy2wIijZ0ygc6yWjMcJdS1UMKz5mvjm9Gina8kYgFunU3QPYelHzhDKnPR3pQkVzhytRgfGlr2D3q/v7BUNSxR14STY0iJTIBTpTJav4=
    ContentPropagator: 001191440300708461136T1XGW3
    PropagateID: 085864f8e2380e58c14cbcb129ac0e68_e59e6c73eb5b11f1aa8b525400dc9a98
    ReservedCode2: eZkBMp9+H1d2fGdrwxoL1+byP0k0V8b3BW27Xr3Gw8jlgSJbc/p/wFFwqO1A9veYoX9dA+IglF4TYuWCnhAyy2wIijZ0ygc6yWjMcJdS1UMKz5mvjm9Gina8kYgFunU3QPYelHzhDKnPR3pQkVzhytRgfGlr2D3q/v7BUNSxR14STY0iJTIBTpTJav4=
---

﻿# 面试点评器（InterviewLiveNote）

[![License](https://img.shields.io/badge/License-MIT-green.svg)](#许可证与第三方组件)
[![Release](https://img.shields.io/github/v/release/lyckeven/InterviewLiveNote)](https://github.com/lyckeven/InterviewLiveNote/releases)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078d4)](#下载安装)

给别人答题时**实时听记 + 实时标记 + AI 点评**的 Windows 本地工具。默认声音来源是**电脑系统内录**（WASAPI Loopback），不需要麦克风、不需要虚拟声卡，也不依赖外部服务；转写在本地离线完成，音频不出本机。软件支持**自动更新**与**规则包在线更新**，新版本和本地规则都能一键升级，不必重装。

## 功能特性

- **系统内录转写**：直接抓电脑正在播放的声音（也可切换为麦克风抓现场），VAD 最小静音判定 0.32 秒，说完一句话约 0.3 秒定稿上屏，中途还有 0.3 秒一次的渐进结果。
- **段落级计时**：按停顿、篇幅与语气词自动切段，每段记录起始时间、用时、字数、语速；段落头按需显示「亮点 / 问题 / 追问 / 口头禅 / ＋问题 / 备注 / AI速评 / 结构·点评 / 删除」，单段可回放、可编辑。
- **实时标记**：段落维度四类标记（亮点 / 问题 / 追问 / 口头禅），按 `1`–`4` 打在选中的段落上（再按一次取消），另有自定标注栏与自定义问题标（四类之外的要点可自定，多条用分隔符拼接）。
- **两档点评**：配了 API Key 走 AI 点评（参照参考要点与该题型的答题结构，题型未配置时按通用五环节：审题 / 提纲 / 重分析 / 抓落地 / 结尾）；不配 Key 走本地量化诊断，按出口成句率、冗余词、口头禅密度、结构完整度给分与建议，完全离线。
- **精简稿与要点**：去掉冗余词与口头禅后的精简逐字稿（可选按结构看板，按答题环节分组），并可一键提取考生答题要点。
- **题库外部导入**：题库不随软件内置，只有自己导入或新建，首次启动题库为空；支持纯文本、`.docx` / `.pdf` / `.txt` / `.md` / `.csv` / `.json` 文件与模板 JSON，自动识别题型、题干、参考要点。
- **题库 AI 优化**：选中题目可「AI 优化所选」，也可「优化全库」，优化结果可逐条「一键撤销」，需在设置里配好 API Key。
- **多考生与历史**：一场之内可添加多位考生分别作答；历史可按题型 / 考生 / 日期区间 / 关键词（题干或逐字稿）检索，一键导出 Word 复盘稿。
- **手机接入**：局域网内可用手机看逐字稿与标记，手机也可当麦把声音传回电脑（走 HTTPS 自签证书，满足浏览器要求的安全上下文）。
- **自动更新**：启动后台自检 GitHub Release，发现新版本弹层展示更新内容，点一次即下载、校验、安装并自动重启；也支持手动检查、下载通道自动测速、跳过指定版本。
- **规则包在线更新**：本地适配规则可只换规则包、不重装软件，规则包可直接从项目 Release 拉取，更新后立即生效并自动备份上一版。

## 界面

主界面三栏：左侧「本题信息 + 题库」，中间「逐字稿 / 精简版」，右侧「标记汇总 + 点评」；顶栏放声音来源（「系统内录 / 麦克风」切换 + 设置下拉 + 电平条）、「开始听记 / 停止」与计时、搜索题库输入框。

## 下载安装

安装包发布在 [Releases](https://github.com/lyckeven/InterviewLiveNote/releases) 页面，另有源码方式运行：

| 方式 | 适合 | 特点 |
| --- | --- | --- |
| 安装包（`面试点评器_安装程序_v2.9.2.exe`） | 日常使用 | 双击安装，自带运行环境与识别模型，装完即用；支持软件内自动更新 |
| 源码运行 | 想改代码 | 需自备 Python 3.10+ 与依赖（见「自行构建打包」） |

装好后的数据都在本地用户目录，删软件不会带走数据：

- 数据与配置：`%LOCALAPPDATA%\InterviewReviewer\data`
- 日志：`%LOCALAPPDATA%\InterviewReviewer\logs`
- 内核缓存：`%LOCALAPPDATA%\InterviewReviewer\webview`

首次启动会自检模型文件，缺模型时会在界面提示；软件默认单实例运行，重复双击只会把已开的窗口拉到前面（端口从 7788 起自动挑空闲的，最多试 40 个，可用环境变量 `IR_PORT` 固定）。

## 快速开始

1. 打开软件，顶栏确认声音来源是「系统内录」（讲课、录音、会议播放都走这个）。
2. 左栏先选题：从题库选题，或直接手填题干与参考要点；不选题也能记，只是点评少了参照。
3. 左侧填考生姓名，点「开始听记」，播放答题音频。
4. 边听边打标：选中段落按 `1`–`4`，写不出重点时用右栏「＋问题」记一句。
5. 答完点「停止」，右栏生成点评；不满意可点「重新点评」，满意就「导出复盘稿」。

## 题库导入

支持四种入口，都在左栏题库区：

| 入口 | 说明 |
| --- | --- |
| 导入文本 | 粘贴纯文本，按「第 N 题 / 【考点】/ 参考要点」等结构自动切题 |
| 导入文件 | 选 `.docx` / `.pdf` / `.txt` / `.md` / `.csv` / `.json`，也支持直接拖进来 |
| 模板 JSON | 仓库 `templates\题库模板.json`，填好 `items` 再导入，字段最稳 |
| 新建单题 | 手填题干、题型、参考要点，适合临时补题 |

题库文件存在 `%LOCALAPPDATA%\InterviewReviewer\data\banks\`，一个题库一个 JSON；导入时可另填题库名，同名则合并。题目来源会标注（内置 / AI 上传资料 / 用户导入 / 在线更新），便于区分。

带「【审题】【提纲】【重分析】」这类分段标记的备课笔记也能识别，会按分段切成参考要点；识别不准时可在导入弹层里手动改题型与要点。

## 自动更新（推荐开启）

### 怎么更新

1. 启动后约 12 秒，后台静默查询一次 GitHub Release，不打断使用。
2. 有新版本时弹出提示层：版本号、安装包大小、更新内容（即 Release 说明），两个按钮——
   - **下载并安装**：开始下载（显示百分比、进度条、速度与当前通道），下完自动校验 SHA256，校验通过后装上并自动重启软件。
   - **下次更新**：记下这个版本号，往后不再为它弹窗，下一个版本照常提示。
3. 也可随时手动检查：顶栏「设置」→ 面板底部「关于」→「检查更新」。

下载先写 `.part` 临时文件，校验通过才改成正式文件名；中途可「取消下载」，取消、断网、校验失败都只记日志并提示，不影响软件正常使用。

### 关于区里的更新设置

| 设置 | 默认 | 说明 |
| --- | --- | --- |
| 启动时自动检查新版本 | 开 | 启动后后台查一次，发现新版才提示 |
| 发现新版本后自动后台下载更新包 | 关 | 发现新版即开始下载，但仍由你点安装 |
| 下载完成后自动静默安装（会重启软件） | 关 | 下完直接装上并重启，不再询问 |
| 下载通道 | 自动测速（推荐） | 可选 GitHub 直连 / 加速 ghfast / 加速 gh-proxy；自动时对安装包做小样本测速挑最快的，失败自动换下一个 |

改完点「保存设置」；「立即检查」会重新测速并再查一次；「跳过此版本」把当前版本记进本机设置，清空后即可重新提示。更新日志与版本号以 Release 页面为准。

## 本地适配规则（可单独更新，不重装软件）

右栏「设置」→「本地适配」里有一套可读可改的规则，控制切题、取要点、口头禅识别、点评口径这些本地行为：

| 能力 | 说明 |
| --- | --- |
| 导出规则包 | 把当前规则打成一个 zip，方便备份与分享 |
| 导入规则包 | 选别人给的 zip 或 JSON，导入后立即生效 |
| 恢复内置 | 一键退回随包版本，自己改坏时用 |
| 从笔记取题 | 粘讲义或笔记，自动抽取题干与参考要点 |
| 在线更新 | 直接从项目 Release 拉远端规则包，见下 |

规则文件在 `%LOCALAPPDATA%\InterviewReviewer\data\adapt\`，分节存放（题目识别 `question_detect.json`、段落切分 `segment_rules.json`、点评口径 `comment_rules.json`、结构模板 `frameworks.json`、题库解析 `bank_parse.json`、题库条目 `bank_items.json`、文字修正 `text_fix.json`），版本记录在 `manifest.json`。

### 在线更新规则包

| 按钮 | 作用 |
| --- | --- |
| 检查远端 | 读 Release 上规则包标签的版本号与说明，和本机比对，不同就提示「点在线更新」 |
| 在线更新 | 下载远端规则包并立即生效，旧规则自动备份，可在「恢复内置」之外单独回退 |

安全约束：只接受白名单内的分节文件，单个文件 ≤ 5MB、解压总量 ≤ 12MB、zip 条目 ≤ 2000；拒绝绝对路径与 `../` 越级写入；正则一律预编译校验，任一项不合规整包拒绝，不会写入半套规则。

## 接入 AI（可选，但推荐）

设置里填 OpenAI 兼容接口即可，不填就用本地量化诊断。字段：

| 字段 | 说明 |
| --- | --- |
| 接口地址 | 兼容 `/v1/chat/completions` 的基址，如 `https://api.deepseek.com/v1` |
| 模型名 | 如 `deepseek-chat`、`gpt-4o-mini` |
| API Key | 只存本机配置文件，不上传、不外传 |
| 超时 / 温度 | 点评偏稳定可把温度调到 0.3 上下，超时默认够用 |
| 代理 | 直连不通时填 HTTP 代理 |

配置好以后，点评、精简要点、题库 AI 优化都会走你的模型；Key 失效时只提示错误，不影响听记与本地诊断。

## 快捷键

| 按键 | 作用 |
| --- | --- |
| `1` / `2` / `3` / `4` | 给选中段落打「亮点 / 问题 / 追问 / 口头禅」，再按一次取消 |
| `Enter` | 在备注、问题等单行输入框里提交 |
| `Ctrl + Enter` | 在长文本框里提交 |
| `Esc` | 关闭弹层 / 收起段落菜单 |

## 目录结构

```
InterviewLiveNote\
├─ launcher.py              # 启动器：挑端口、起服务、开窗口
├─ server.py                # 后端：转写、切段、切题、点评、导入导出、更新路由
├─ asr_engine.py            # 语音识别与 VAD 封装
├─ paragraphizer.py         # 段落切分与计时
├─ simplifier.py            # 精简逐字稿
├─ local_analyzer.py        # 本地量化诊断（不配 Key 时的点评）
├─ question_analyzer.py     # 题干与题型识别
├─ points_extract.py        # 答题要点提取
├─ corrector.py             # 文字修正（口头禅、错字）
├─ ai_client.py             # OpenAI 兼容接口调用
├─ updater.py               # 自动更新：查版本、测速下载、校验、安装重启
├─ adapt_rules.py           # 本地适配规则：加载、校验、导入导出、在线拉取
├─ cert_util.py / firewall_util.py / log_util.py
├─ requirements.txt
├─ templates\题库模板.json
├─ adapt\                   # 随包内置的规则包（分节 JSON）
├─ static\                  # 前端：index.html / app.js / style.css
│  └─ mobile.html / mobile.js / scan.html / desktop.js
├─ models\                  # 识别与断句模型（自备，不打进仓库，见下）
├─ LICENSES\                # 第三方许可文本
├─ tools\
│  ├─ publish_release.py    # 发安装包到 Release
│  ├─ publish_adapt.py      # 发规则包到 Release 的规则包标签
│  └─ build_adapt_pack.py   # 本地打包规则包（不上传）
├─ _packaging\
│  ├─ interview_reviewer.spec
│  └─ setup.iss             # Inno Setup 安装脚本
└─ README.md
```

## 常见问题

**1. 听记没反应、一直没字？**
先看顶栏电平条有没有跳：不跳说明没抓到声音，确认声音来源选的是对应的「系统内录」或「麦克风」；跳了没字则多为模型文件缺失，看 `logs` 里的报错。

**2. 声音来源选「系统内录」但只有一边有声音？**
部分机器上 WASAPI 只抓到单声道输出，检查系统声音设置里默认播放设备是否被你切换到了耳机或虚拟设备。

**3. 点评为空或提示 Key 错误？**
设置里点一次「测试连接」，401 说明 Key 错、404 说明接口地址少或多写了 `/v1`。

**4. 题库导入后题目串在一起？**
题干之间要有可识别分界（「第 N 题」「1.」「【考点】」）。串题时用模板 JSON 导入最稳。

**5. 端口被占用？**
软件从 7788 起自动挑空闲端口，最多试 40 个；要让手机固定访问，可设环境变量 `IR_PORT`。

**6. 检查更新失败 / 一直转圈？**
多半是网络到 GitHub 不通：把下载通道切成 ghfast 或 gh-proxy 再试一次；公司网络下需要先配代理。

**7. 规则包在线更新提示校验不通过？**
说明远端包结构不合规（分节或体积超标），软件整包拒绝、旧规则不受影响；等上游修好再更新，或先用「恢复内置」。

**8. 换电脑怎么搬数据？**
整个 `%LOCALAPPDATA%\InterviewReviewer` 拷过去即可，题库、历史、规则、设置都在里面。

## 自行构建打包

```bat
pip install -r requirements.txt
pyinstaller _packaging\interview_reviewer.spec
```

产物在 `dist\面试点评器\`。再装 [Inno Setup](https://jrsoftware.org/isdl.php)，用 `_packaging\setup.iss` 编译出安装包（脚本里 `SrcDir` 指向 `dist\面试点评器`，`OutputBaseFilename` 带版本号）。

识别模型（SenseVoice 等）、VAD 与标点模型体积大，不打进仓库，按 `interview_reviewer.spec` 里标注的路径放进 `models\` 后再打包。发版前记得同步版本号，共五处：`server.py` 的 `APP_VERSION`、`launcher.py` 的 `APP_VERSION`、`_packaging\setup.iss` 的 `MyAppVersion` 与 `OutputBaseFilename`、`static\index.html` 的版本标识。

## 发布新版本

发布脚本只读环境变量里的令牌，令牌绝不写进仓库或软件配置：

```bat
set IR_GH_TOKEN=你的令牌
python tools\publish_release.py            :: 上传 output\ 下当前版本的安装包
python tools\publish_release.py --notes notes.md
python tools\publish_adapt.py              :: 把 adapt\ 打成规则包，发到规则包标签
```

`publish_release.py` 会从 `setup.iss` 解析版本号，在 `output\` 里找同名 `.exe` 上传；`publish_adapt.py` 把 `adapt\` 下所有 JSON 平铺打包，客户端「在线更新」即拉这一份。缺令牌时脚本直接报错退出，不会静默失败。

## 许可证与第三方组件

本项目以 MIT 许可证开源，详见 [LICENSE](LICENSE)。

| 组件 | 用途 | 许可 |
| --- | --- | --- |
| SenseVoice（FunASR） | 语音识别 | MIT |
| sherpa-onnx | 识别推理运行时 | Apache-2.0 |
| VAD / 标点模型 | 断句与标点恢复 | Apache-2.0 |
| pywebview + WebView2 | 桌面外壳 | BSD-3 / Microsoft |
| sounddevice（PortAudio） | 系统内录采集 | MIT |

模型与运行库版权归各自作者，安装包内的第三方许可文本一并保留。

## 项目地址与反馈

- 项目主页：<https://github.com/lyckeven/InterviewLiveNote>
- 问题反馈：<https://github.com/lyckeven/InterviewLiveNote/issues>
- 版本下载：<https://github.com/lyckeven/InterviewLiveNote/releases>

## 致谢

感谢 FunASR、sherpa-onnx、pywebview 等开源项目，以及所有试用并反馈问题的同行。软件为本地面试练习工具，点评结果仅供参考，不构成任何评价结论。

*（内容由AI生成，仅供参考）*
