# 汐音的对话服务

[使用说明](../docs/AT_THE_WINDOW.md) · [线上维护](../docs/HANDOVER.md) · [第十一阶段验收](../docs/PHASE_11_RESULTS.md) · [实验记录与复现](evaluation/eleventh/README.md)

正式站使用 DeepSeek Harness 连接语言模型。Harness 是运行对话、调用工具、衔接请求和回复的程序。汐音怎样看待一段经历、哪些事可以提起、哪份稿件属于谁，由 [Python 内核](../giftia/)和当前存档判断。换模型不需要换人物存档。

## 顺着一轮聊天读代码

1. [网页入口](web_gateway.py)确认会话、当前搭档或游客及工作范围。[浏览器](web/)提交本轮消息和请求编号。账户切换、会话撤销和超时都要重新核对。书房、语音与普通对话有各自的可用条件。
2. [对话服务](role_service.py)先准备一轮。[人物内核](../giftia/brain.py)读取仍然可见的上下文。[经历重建](../giftia/psyche_history.py)核对来源。[取舍](../giftia/attention.py)决定先回应什么。[书房](../giftia/studio.py)管理阅读位置、作品、合稿与稿次。她可以没有新进展。
3. [模型适配](../giftia/inference.py)决定消息格式与工具能力。针对已核实的回忆、明确的资料缺口等问题，程序可以只让模型组织措辞，禁止工具操作。模型写作另有逐篇授权。
4. [接话](../giftia/rapport.py)和[改口校对](../giftia/phrasing.py)核对主体、否定、是否需要留一句话的空间。共同听法另查[共同选择](../giftia/together.py)。提交时重新核对消息版本、会话与权限。只有实际交付的内容才进入后续相处。
5. [网页声音](web_voice.py)只为有权使用的回复合成，试听走固定样句。[房间](web/desk.js)读取当前允许展示的投影。停止朗读、暂停练习和收起纪念互不替代。

## 本地检查

从仓库根目录打开 PowerShell，使用项目的 Python 环境。本轮主机为 Python 3.12，本地采用 3.14。检索实验还需 NumPy 和[本地语义资源](../docs/EXPERIENCE.md)。[网页依赖清单](web-requirements.txt)中的 pypdf 用于文件阅读。浏览器和网关的完整演练另需 Node.js 24、项目锁定的工具包、Edge 与 Playwright 命令行。声音依赖与模型安装见[晚汐](../docs/VOICE_R8.md)。

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "$PWD;$PWD/harness"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "2"
$env:GIFTIA_RETRIEVAL_ROOT = (Resolve-Path "harness/.stage1/encoders").Path
python -m unittest harness.verify_eleventh harness.verify_phrasing harness.verify_studio_11 harness.verify_voice8
python harness/fit_phrasing.py --check
python harness/verify_studio_11.py --sample
node harness/verify_eleventh_browser.js
```

要运行这里所有使用标准库 unittest 的验证模块，可沿用上面的环境，再执行以下命令。它不包含单独启动网页、长时间模拟、声音训练和收费的上游请求。

```powershell
$modules = Get-ChildItem harness -Filter 'verify*.py' |
    Where-Object { Select-String -LiteralPath $_.FullName -Pattern 'unittest.TestCase' -Quiet } |
    ForEach-Object { "harness.$($_.BaseName)" }
python -m unittest -v @modules
```

其他入口有[隔离书房与声音网关](verify_room.py)、[缓存升级](verify_r2_cache.py)、[恢复演练](verify_rollback8.py)、[长期对照](evaluation/eleventh/README.md)。演练账号和时钟都在临时目录。不要让演练程序连接正式数据库，也不要把口令、聊天、录音、签名、书房原文或个人配置提交到仓库。

## 发布

[第十一阶段打包器](package_eleventh.py)从已推送的提交中读取固定清单，校验基线、服务程序和声音增量。[切换工具](r3_deploy.py)会操作正式主机的服务与恢复点。具体版本、目录和操作顺序以[交接说明](../docs/HANDOVER.md)为准。程序回退应保留之后的新消息、账号和撤销记录。
