# 第八阶段的对照材料

想先凭直觉读一遍，请直接打开[没有收信人的明信片](anonymous.md)和[换你开头](openers.md)，读完再看分组。两张表各自编号。问题和回答都来自隔离场景，组名没有出现在请求里。分段保留，仅去掉行末空格。两张表各自保留同题的全部回复，包括相似、没接好和编了细节的回答。

## 每份文件能说明什么

- [year.json](year.json) 存五种经历和四个对照。`phases` 是五个时间点的状态，`probes` 是从同一个年末副本分叉出来的八次判断。`focus` 是交给模型的提示，不能当成她说出口的话。`elapsed` 是本机模拟耗时，`size` 是当时的 SQLite 主文件字节数。测试用的回复是预先编写的。
- [models.json](models.json) 保存真实生成的 50 条回复。`pilot` 是检查开场过于相似时的首轮，`comparison` 对应明信片表，`followUp` 对应新开场题。`label` 对应各自表内的序号，`signature` 是本地决定、提示和来源编号的合并摘要。相同摘要只证明决定相同。调整过开场提示后，首轮结果不能当成未见题成绩。
- [ordinary.json](ordinary.json) 存同一组 16 道日常题的四次完整输出。`base-encoder` 取上一线上代码 `b2fa6a810380`，与后三轮使用相同的本地语义编码器。`v8`、`refined`、`release` 按开发顺序排列。`release` 是这组题的最后一次运行，后面针对网页协议另做了微调。四轮各自用空白对话开始，统计只看交付后的字面内容。未加载编码器的早期试跑不纳入比较。
- [wire.json](wire.json) 保存正式网页所用 Messages 协议的两次隔离回放。`first` 和 `recheck` 分别是调整前后每条实际交付的回答，第一组连续三句、第四组连续两句，组间换库。`offlineWithFinalGuard` 仅在本地最终检查会收掉一句无依据推测时单列，保留原始 `reply`。没有把重放写成新请求。
- [timing.json](timing.json) 包括两档历史长度、各 48 次热运行和两种模式各 90 天的回放。模型用本地替身，时间不含网络推理。语音测量和独立台词另见[声音记录](../../../docs/VOICE.md)。

## 复现

从仓库根目录启动，使用新的输出位置。模型调用全部需要显式的 `--live`。省略它时，文字对照只回放本地决定，协议检查使用写好的回答。普通题脚本省略它时只统计已有结果。需要安装仓库指定的 Node.js、Harness 依赖、中文句向量编码器和 Python 运行库。网页协议脚本使用临时目录及本机回环中继，未打开工具和后台维护。它仅从当前进程的 `DEEPSEEK_API_KEY` 读取正式调用凭据。

```powershell
$env:PYTHONPATH = "$PWD;$PWD/harness"
python -B harness/life_paths.py harness/.stage1/paths-replay --controls
python -B harness/life_dialogues.py harness/.stage1/dialogue-replay
python -B harness/evaluation/eighth/wire/dialogue.py
python -B harness/turn_budget.py --history 240 --turns 48
python -B harness/turn_budget.py --history 960 --turns 48
```

有意使用官方服务时再运行下列命令，会产生接口用量。各次分别为 16、20、10、8 个请求。模型会随机采样，重新运行时不应期待原话完全一致。正式网页还可携带工具清单与授权上下文，试验禁用了它们。完整判断和局限见[验收记录](../../../docs/PHASE_8_RESULTS.md)。

```powershell
python -B harness/ordinary_talk.py harness/.stage1/ordinary-recheck.jsonl --live
python -B harness/life_dialogues.py harness/.stage1/compared --live
python -B harness/life_dialogues.py harness/.stage1/new-opening --openers --live
python -B harness/evaluation/eighth/wire/dialogue.py --live
```
