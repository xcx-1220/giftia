# C1～C3 表达、来源与对话节奏

2026-12-02（Asia/Shanghai）。从 F1/F2 隔离候选接续，保留 B 方向及 Harness `0.2.2-rc.3`、`isla-test`、艾拉 bundle `0.2.0` 基线。三层可独立启用，仓库默认关闭。生产待发布。 [总计划](../../ROADMAP.md) · [F1/F2 验收](2026-12-02-f1-f2-memory.md)

## 实现

- C1 使用 14 组原创短对话，覆盖好奇、被夸、分歧、更正、小愿望、初见、重逢、作品转述、倾听与告别。候选按本轮话题和关系选 0～2 组，示范正文最多 320 字符。示范单独放在系统提示里。整理和 `remember` 核对原话，遇到只在示范出现的作品名时拒绝写成真实记忆。
- C2 让系统提示区分用户转述、聊天原话、工具与文件、虚构及猜测。新整理条目保留来源类型，旧条目默认显示来源未确认。虚构、猜测与外部线索不会据此设置现实日程、长期偏好或未完约定。读取时照常遵守身份、绑定和撤回边界。同一 PDF 的出处与历史仍由应用网关提供。
- C3 重逢先接当下。没回答旧问题时不再用它催问。明确完成、已答或拒聊且能定位原事项时，对话状态立即关闭，可在之后有明确证据时重开。从本轮起生效的长期反馈和明确撤销进入现有 Conversation 状态。没有增加模型规划或回复重写调用。

## 隔离验收

在相同 B 人格、`deepseek-flash / Off / 1.15 / 900` 下，分别跑 E0 基线、E1 示范、E2 来源、E3 节奏和 E4 组合。六类独立留出场景各三轮，使用合成身份和回环模拟模型。每组都检查模型实际收到的开关差异、B 核心、模型参数和请求数。

| 组别 | 留出回复数 | HTTP 模拟请求数 | 提示长度 p50（字符） | 首个正文事件 p50（ms） | 整轮 p50／p95（ms） |
|---|---:|---:|---:|---:|---:|
| E0 | 18 | 18 | 3416 | 79.8 | 94.4／148.1 |
| E1 | 18 | 18 | 3444 | 75.6 | 92.9／145.3 |
| E2 | 18 | 18 | 3606 | 78.6 | 94.5／139.4 |
| E3 | 18 | 18 | 3416 | 81.5 | 98.1／133.7 |
| E4 | 18 | 39 | 3650 | 82.1 | 99.2／161.2 |

表中的耗时仅统计 90 条留出回复。每条一次模拟请求。E4 另外用了 21 次模拟请求核对工具写入、转题、明确完成、重开、拒聊、建议偏好、来源标签、访客及新搭档隔离，以及 PDF 引用和资料不进普通历史。E1、E4 各有 8 轮选中示范，其余按场景回退到 B 核心。这批真实模型调用和计费请求均为 0，延迟为本机模拟结果。

核心自测 320 项、质量自测 27 项、人物评测工具自测 11 项通过。筛查准备时修正了告别留出题与示范重合。一次 E0 探针把系统提示误读为数组，在第一条模拟请求后中止。修复解析后完成了五组正式筛查。真实模型是否更自然、是否把原话准确解释为证据，留给 C4 的真实分项和人工样本判断。

定向复测通过 F1 的更正关闭、跨身份撤回和遗忘，以及阶段 4 的真实网关上传、跨页引用与追问用例。旧版 F1 隔离库用 SQLite backup 复制后打开，14 条原消息、5 条记忆、3 条证据、6 条回执均保留，来源表为空且完整性检查通过。

## 复现与证据

`harness/.stage1/m1-validation/248d0051f1/` 下每组保存 `configuration.json`、`screening.jsonl`、`model-requests.jsonl` 和独立 SQLite。汇总在 `screening-summary.json`，E4 边界回合在 `E4/safeguards.jsonl`。回归和兼容检查见上一级的 `role-regression.txt`、`pdf-regression.txt`、`schema-upgrade.txt`。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD;$PWD\harness"
$env:Path = "$PWD\harness\.stage1\toolchain\node-v24.11.1-win-x64;$env:Path"
$evidence = 'harness/.stage1/m1-validation'
python harness/verify_character_m1.py --root $evidence
python tools/selftest.py
python tools/quality_selftest.py -v
python tools/isla_eval_selftest.py
python harness/verify_stage2.py --root "$evidence/role-regression" --case continuity --case privacy --case forgetting
python harness/verify_stage4.py --root "$evidence/pdf-regression" --case document
```

C4 可直接复用六类留出题、已验证的开关及配置指纹。批量真实评测前核对本阶段明确额度，另按路线图跑十二类场景、关系对照与独立重复。A2/A3 复用带原话和状态的未完事项，以及记忆的来源类型和授权后的原消息定位。
