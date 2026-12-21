# 第十阶段的样本与重放

[结果和取舍](../../../docs/PHASE_10_RESULTS.md) · [根据经历改变做法](../../../docs/LATER.md) · [先匿名试读](blind.md) · [声音实验](../../../docs/VOICE_R7.md)

这里保留了两种不同的时间实验。一个把各组机会固定起来，另一个让书房正常过日子。所有身份、消息、材料和稿件都来自合成实验。只有 [official.jsonl](official.jsonl) 的 16 个末轮在本阶段实际请求了聊天模型。前几轮由实验设定。声音另有独立训练和合成记录。以下重放命令不调用真实聊天模型。

## 先读哪几个文件

| 想核对什么 | 原始记录 | 阅读方法 |
| --- | --- | --- |
| 一句话几天后怎样有了后续 | [最后一页](last_page.json) · [她的选稿](favorite.json) | `steps` 是系统实际登记的步骤，`phase` 是从来源重建的阶段。`cue` 是给模型的依据，不能当模型原话。 |
| 相同输入与选择机会的对照 | [汇总](matched.json) · [逐题记录](matched.jsonl.gz) | 后者用 gzip 压缩，每行一条 JSON。`action` 是实际选择，`ablated` 是同一份存档临时去掉这类习惯后的动作。`voice` 记录接话方式。`cue` 和 `bypassed` 只保留提示的摘要值。 |
| 为什么调整了对玩笑的判断 | [早期结果](pilot.json) · [早期逐题](pilot.jsonl.gz) | 初试时有 24 次本该保持不变的比较发生了变化。保留早期材料，题数与最终版不同。 |
| 日常是否能持续 | [真实旧版往返与 1,095 天](long_studio.json) · [逐篇撤回和容量](studio_audit.json) | 历史作品、稿次、来源、共创与存储字节分开计数。耗时受当时的机器负载影响。 |
| 中文接话如何取舍 | [离线学习与留出样本](language.json) · [历史输出重放](replay.jsonl) | 分类看 `raw`、`accepted` 和 `correct`，候选句比较看 `preferred`。`earlier` 是历史末轮，`raw` 是可取得的旧原话，`off`、`on` 共用同一条输入。 |
| 两个模型真正说了什么 | [初次生成](official.jsonl) · [修订后重新交付](redelivery.jsonl) · [试读](blind.md) | 初次 `raw` 是未调整的模型原话，`reply` 是当次实际交付。回放用 `sourceLine` 对齐原始文件行号，`previous` 是当次的交付。原始请求只记摘要、模型、耗时与用量。 |
| 本轮增加多少本地开销 | [两个历史长度](budget.json) | `first` 计到本地模拟模型返回，`throughCommit` 计到保存完成。`afterRestartMs` 单列每组重启后第一轮。无网络、真人录音或手机渲染。 |

## 相同机会怎样构造

[完整脚本](../../long_tenth.py)先用种子 123 得到同一份 96 天、有 4 个可见项目的存档，再复制给 13 组。此后固定作品机会，暂停书房自动排程。第 35 至 1,095 天选 13 个观察点。每组各用 182 轮受控交付建立相处经历，七个方向每次各一件事和一个后续反应，其他条件保持一致。

每个时点另做 50 次只读判断，检查消息行数、作品与来源容量。18 道对照题覆盖任务、拒绝、插话、转述和普通见闻。每年换一批 8 道新措辞，年内重复。每组共 650 次判断，其中新措辞 104 次，对照题 234 次。所有存档共 8,450 次。每个时点都检查重启后能否接上已有记录。

- `neutral` 是普通相处。`draft`、`opinion`、`play`、`repair`、`ask`、`admit`、`space` 各自只改变一种反馈。`mixed` 同时改变七类。
- `reverse` 从第 548 天之后反转意见反馈。`remove` 撤回对应反馈。`repeat` 独立重跑 `opinion`，对比动作、说话方式、提示摘要、候选与来源数量。`fade` 在第一年之后不再得到有关初稿的正反馈。
- `different` 对比普通组。`causal` 临时屏蔽这一种习惯再比。`both` 是两次都不同，`unseen` 只数新措辞里屏蔽后改变的次数。两次选择一致也可能合情合理。变多不等于变好。
- `control_differences` 只查对照题的动作和接话方式，不能说明每条文字都会相同。初试每组 47 道、12 组共 7,332 次。玩笑组与混合组各有 12 次把纠正纳入打趣机会。修正后保留原题并加入「留出空间」一组。因为重复使用了已见错题，最终零差异应作回归结果理解。

## 怎样重放

以下在仓库根目录的 PowerShell 运行。使用项目 Python 环境、NumPy、已有的中文语义编码器和本地算子。用 `GIFTIA_RETRIEVAL_ROOT` 指向已准备的资源目录，相关准备见[记忆与语义检索](../../../docs/EXPERIENCE.md)。不带这些资源可以检查部分边界，无法复现学习结果。以下用新目录保护已记录的原始输出。

```powershell
$env:PYTHONUTF8 = "1"
$env:PYTHONPATH = "$((Get-Location).Path);$((Get-Location).Path)/harness"
$env:OPENBLAS_NUM_THREADS = "1"
$env:OMP_NUM_THREADS = "2"
$env:GIFTIA_RETRIEVAL_ROOT = (Resolve-Path "harness/.stage1/encoders").Path
$out = New-Item -ItemType Directory -Path ("harness/.stage1/check-" + [guid]::NewGuid().ToString("N"))
$records = "harness/evaluation/tenth"
python -m unittest harness.verify_later harness.verify_rapport harness.verify_period
python harness/tenth_evidence.py "$out/last_page.json" --duet "$out/favorite.json"
python harness/fit_rapport.py --check
python harness/fit_rapport.py --report "$out/language.json"
python harness/dialogues_tenth.py "$out/replay.jsonl"
python harness/dialogues_tenth.py --replay "$records/official.jsonl" "$out/redelivery.jsonl"
python harness/dialogues_tenth.py --blind "$out/redelivery.jsonl" "$out/blind.md"
python harness/long_tenth.py "$out/matched"
```

训练样本和候选偏好在[训练](../../rapport_train.txt)、[开发](../../rapport_dev.txt)、[留出](../../rapport_test.txt)、[迁移](../../rapport_transfer.txt)四个文件。`--check` 只读并重新计算，`--train` 会写入仓库权重。提前查看题目可以用 `dialogues_tenth.py --preview` 加一个全新的输出文件。`--official` 会从本机环境读取上游凭据，发出最多 16 次可能计费的真实请求。重放不需要此参数。不可用时保留缺失项，不要借别的模型补写。

### 用真实第九版往返

需要保留第九阶段的 Git 历史。下面把当时程序导出到实验脚本约定的位置。该路径已有内容时先核对来源，勿叠加另一版的文件。

```powershell
$lab = "harness/.stage1/tenth-20261221"
$prior = "$lab/base"
if (-not (Test-Path -LiteralPath $prior)) {
    New-Item -ItemType Directory -Path $prior -Force | Out-Null
    git archive --format=tar --output="$out/ninth.tar" 0049a5e073eb -- giftia config harness web
    tar -xf "$out/ninth.tar" -C $prior
}
python harness/verify_return.py $prior
python harness/long_studio.py
python harness/audit_studio.py
python harness/turn_budget.py --checkout $prior --history 240 --turns 48
python harness/turn_budget.py --checkout . --history 240 --turns 48
```

把两条耗时命令的 `240` 换成 `960` 可复现另一组。机器负载变化会影响耗时。`long_studio.py`、`audit_studio.py` 默认只打印结果，`--write` 会更新本目录的原始记录。`verify_return.py` 还可以单独给出更早的 `95e50f3` 工作树，核对当时只看得到原稿的情形。

[书房与接口验证](../../../docs/SHARED_LIFE.md) · [网页与设备模拟](../../../docs/DESIGN.md) · [语音专项](../../../docs/VOICE_R7.md) · [打包与恢复](../../../docs/HANDOVER.md)
