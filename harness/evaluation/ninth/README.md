# 相同的起点，一年以后

2026-12-21　[阶段验收](../../../docs/PHASE_9_RESULTS.md) · [先看匿名原话](blind.md) · [个人项目](../../../docs/HOBBIES.md)

这组材料只含原创例句、临时角色、程序生成的作品和对应的模型回复。没有搭档私聊、真实书架、录音、生产数据库或登录凭证。记录中的日期按模拟时钟计算。在阅读原话前，可以先试试能不能把同一个汐音的两次回答配成一对。

## 看哪些记录

| 文件 | 怎样读 |
| --- | --- |
| [同起点汇总](summary.json) · [完整轨迹，gzip 压缩的 JSON](paths.json.gz) | 五条正常路径 A 至 E。后缀 `-off` 从第一天停用练习经验加权和旧手法迁移，`-switch` 从第 183 天才停用。每项有选择机会、得分、消耗、版本、来源与结果。`digest` 是按键名排序、去掉多余空白后的单条轨迹 SHA-256 |
| [模型原话](models.jsonl) · [回放核对](checks.json) | 每行一次尝试，成功项带模型名、路径摘要、原话和请求计数。末尾三次为同一未完成项，前两次只记到错误类别，最后一次记录到 HTTP 402，随即停止。20 个完成项中 Flash 15 个，V4 Pro 5 个。`inputs` 是另行固定的 5 × 6 次本地选择，包含安静和小旗子这两个未请求模型的问题 |
| [多轮汇总](dialogues.json) · [八阶段](eight.jsonl) · [九阶段初稿](pilot.jsonl) · [表达调整后](express.jsonl) · [基线补充](eight-check.jsonl) | 前三组用完全相同的 11 个虚构场景，每个场景单独开档，轮间推进 21 秒。补充组另有 13 句，只完成了旧版。`question` 数含问号的回复，`stock` 数命中七个常用句式之一的回复。中位长度含标点和换行。没有人工好坏评分 |
| [旧版回放](eight-offline.json) · [初稿回放](pilot-offline.json) · [调整版回放](express-offline.json) · [补充组回放](eight-check-offline.json) | 逐轮把原始输出交给最终版本做本地判断和入库。`before_delivery` 存在时优先使用，`saved` 为实际保存内容，`changed` 对比原始输出。它可能在当时就改过。后轮仍用原采样，无法模拟模型看见新历史后会怎样回答 |
| [留出组](paired.json) · [迁移组](transfer.json) · [留出组接入后](test-gated.json) · [迁移组接入后](transfer-gated.json) | 前两份只测本地分类。后两份经过真实选择顺序，`index` 从 0 起算，忽略文件标题、空行和注释。`match` 和 `miss` 只统计分类器实际接管的样本。`other` 表示其他规则做了接话调整，`none` 表示本轮没有额外调整，仍可正常回答 |
| [本地处理耗时](budget.json) | `afterRestartMs` 为重启后首次，`first` 为到调用模型前，`throughCommit` 为使用固定回复直到提交。每组先运行一次，再计 48 轮。网络、真实模型、手机渲染和发声时间不在其中 |

### 怎样读一年里的差异

[回放程序](../../same_origin.py)只在第 0 天创建一次起点。27 条普通消息每 14 天发一句，固定回「嗯。」。没有人要求她作曲或选某一稿。五个起始种子只用来给可选活动安排机会。第 183 天起，所有路径以同一天、同类型、同动作取得相同的机会值。不同作品和此前的消耗仍会影响当天能做什么。把每 31 天重启改成每 19 天重启后，五条正常路径逐项相同。

- `paths.*.changed` 用当天已经入选的所有选项，扣除练习经验这一项得分后再比较赢家。它只回答当天的选择会不会变。长期影响另看 `paired`。
- `across` 将正常路径两两配对，只看第 183 至 365 天。`final60` 只看最后 60 天。`both` 是两边都有选择的配对日，`different` 是其中的种类或动作不同，`one_only` 单列。相同一天可能进入多个配对，不能当作独立样本。
- `same_options` 要求全部候选的种类、动作与消耗相同，作品内容和分数仍可不同。两边选项相同且结果也相同的天数很多。观察到的日程差异不能直接解释为人格差异。
- `methods` 记录借用旧手法制作新稿的次数。`improved` 只看该练习的具体目标，例如大跳数量减少。`children` 统计由小曲、织纹或数织再引出的新题。修改得分不等于变得动听或好看。

## 离线复现

在仓库根目录用 PowerShell。沿用项目已安装的 Python、NumPy 和[本机的中文句向量模型](../../../docs/EXPERIENCE.md)。如模型放在其他目录，请修改 `GIFTIA_RETRIEVAL_ROOT`。`$scratch` 是新的临时目录，不要指到正在使用的资料库。训练脚本默认重新计算并对照已提交的权重。下面的命令不调用线上模型。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD;$PWD/harness"
$env:GIFTIA_RETRIEVAL_ROOT = (Resolve-Path 'harness/.stage1/encoders').Path
$env:OMP_NUM_THREADS = '2'
$env:OPENBLAS_NUM_THREADS = '1'
$scratch = Join-Path ([IO.Path]::GetTempPath()) ("xiyin-nine-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path "$scratch/reports" -Force | Out-Null
python harness/fit_turns.py
python harness/fit_endings.py
python harness/fit_turns.py --report "$scratch/reports/paired.json"
python harness/fit_turns.py --split transfer --report "$scratch/reports/transfer.json"
python harness/same_origin.py "$scratch/lives"
python harness/ninth_assess.py "$scratch/lives" harness/evaluation/ninth "$scratch/reports" --paired
python -m unittest harness.verify_turns9 harness.verify_after9 harness.verify_hobbies
```

用 [turn_budget.py](../../turn_budget.py) 的 `--checkout` 分别指到 `1706af70abe2` 和第九阶段程序所在的独立目录，`--history` 取 240、960，`--turns` 取 48。硬件和并发负载会影响耗时。轨迹按解压后的内容比较，压缩器版本可能影响文件字节。

### 把五份存档做成作品册

下载[作品册](../../../docs/samples/ninth/album.html)后直接用浏览器打开，也可先看[桌面预览](../../../docs/samples/ninth/album-desktop.png)。存档 C 的《等第一拍回来》从数织《第七个转角》取得素材，初稿借用了《等短句回来》的改法。两项来源都能跳回当时的稿次。整册有 115 个题目、77 份小曲、59 份织纹、81 份数织稿件和 167 处跨作品引用。一次改稿计一份，收藏不额外计数。

[导出程序](../../ninth_album.py)只接受上面五条正常路径。它核对临时身份、原始对话、每条轨迹、稿件校验值、题目数量和引用先后顺序。导出时把项目标识换成册内位置，省去对话、原文及数据库。作品和停顿来自当时的版本，音符、图案和数织交互使用[网页书房](../../web/workshop.js)里的绘制和播放逻辑。稿次下方的比较提示在导出时重新计算。网页不会联网或保存试填。

要从回放结果再做一份，接着运行以下命令。默认生成 `output/ninth/汐音-一起度过普通的日子-离线作品册.html`。已有同名文件时用 `--output` 指定新路径。可单独执行第二条核验仓库里的样本，需要本机已装 Edge 和 Playwright CLI。该检查在断网的浏览器上下文中逐个翻开了 217 稿，检查试听及切换、来源跳转、撤销、320 像素宽度和外部请求。

```powershell
python harness/ninth_album.py "$scratch/lives"
node harness/verify_ninth_album.js
```

## 真实模型样本的边界

[短对话](../../ninth_dialogues.py)和[年末对照](../../ninth_models.py)分别调用同一个[受限测试入口](../../choice_sessions.py)。必须显式启用 `--live` 才请求模型，使用临时角色和纯文字，关闭工具，温度 0.56，上限 175 个生成单元。它和正式网页的完整工具流程有区别。每条成功记录恰好发出一次请求。没有在正式站发送测试聊天。

若经授权补做剩余项，先重放同起点并核对轨迹摘要，把 `models.jsonl` 复制到新的实验目录。只在副本上用 `--live --retry` 续跑。脚本会核对已完成项顺序，并保存之前的错误。为避免混淆批次，请标注补测时间和程序版本。`--blind` 根据原始文件打乱顺序生成匿名页，不做外部请求。原来的 20 条中，修改前提供给模型的材料可能与 `checks.json` 的最终选择不同。
