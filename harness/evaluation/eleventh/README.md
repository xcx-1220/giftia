# 第十一阶段的实验和重放

[先匿名试读](blind.md) · [看九项验收](../../../docs/PHASE_11_RESULTS.md) · [开始前写下的判断方法](PROTOCOL.md) · [运行环境](../../README.md)

所有身份、故事、材料、口述与时间线均为合成。涉及真实聊天模型的条目只有三批，共 48 次请求，范围是本地生成的临时会话。没有使用正式账号、个人书房、私人录音或聊天历史。真实模型在这里指接通上游厂商的模型，与搭档自己生活了多少天是两件事。

## 读一件事的来龙去脉

[旧曲的离线反例](work.jsonl)、[四次真实请求及一次脚本复查](work_official.jsonl)和[修复后原样重放](work_replay.jsonl)使用同一份演练的开局。第 96 天出现关于第二稿的玩笑。独处推进至第 365 天，第三稿已经做好。后来撤回最初那一条消息，再问一遍比方与改稿。原模型把时间顺序说成了改稿原因。比方和实际改动分别核对后，程序会承认原因说不准。

每行的 `raw` 是交给本地校对的原话，`reply` 是当时交付的回答，`systemFact` 是当轮给模型的依据。`inputType` 区分模型请求、脚本和重放。最后一行的回答预先写好，只有决定与核实到的事实来自系统。模型首次请求用的隔离工具曾拦住网络，未产生回答。切换到专供合成请求的临时环境后才记录首批四条。重放只使用存下的原话，不再次请求模型。

## 相同机会和自由生活

| 资料 | 能核对什么 |
| --- | --- |
| [固定机会汇总](matched.json) · [逐题](matched.jsonl.gz) | 从第 96 天的同一书房开始。13 组各有 13 个观察点，每次 50 题，共 8,450 题。训练期间暂停书房日程以固定机会。每组有 182 次脚本交付。`both` 同时要求动作不同于中性组、屏蔽目标经历后也变了。 |
| [自由日程汇总](living.json) · [逐题](living.jsonl.gz) | 9 份档案，每份 360 天，每月 13 次脚本交付、23 道独立探题。接触机会和放入的短篇相同，书房可自行推进。1,404 次月内交付不含共同开局。2,484 道探题不向档案提交回答。 |
| [匿名动作](recognition.jsonl) · [揭晓](recognition.json) | 只保留五种场合下的动作。第 60 至 180 天的每月第一题建立参照，第 210 至 360 天换同类第二题辨认。重复组不参与建参照。五项完全匹配且只有一个方向才认领，否则留空。单看动作辨出 12/54，再计入先听一段或先听整首时辨出 30/54，分别留空 42、24。两次错认均为零。 |
| [作品、旧库往返、五种生命读数](studio.json) | 另一次 1,095 天演练，定时重启。对照旧稿、重做稿、合稿、纪念、独立阅读和撤回。具体事例见[兴趣与作品](../../../docs/INTERESTS.md)。 |
| [同机聊天](local.json) · [空书架与满书架](studio_capacity.json) | 第十版和本版轮换运行子进程。只测本地处理。记录首轮、重建准备、脚本交付、工作集与 SQLite 数据页。并行任务会影响尾部耗时。 |

压缩文件是 gzip 格式的逐行 JSON。`cue` 是给模型的提示摘要值，`voice` 在这两项实验中代表接话方式，不代表合成声音。`side` 为当前真正选中的次序，1 和 −1 对应两种方向。`without` 与 `alternate` 只在已有共同习惯、且正在问听法、临时变换或保护场景时才重新屏蔽这项习惯。其余题目沿用原值，不计作独立因果验证。`works` 比较实际作品内容与顺序。移除某篇的真实来源测试另见[书房专项](../../verify_studio_11.py)。

匿名动作使用程序决定的行为类别，含哪些场合有机会提出建议。没有用题名、检索结果、说话措辞、私密往事或提示摘要做辨认。各月来自同一档案，样本有相关性。场景相似、规则较固定，正确数不能换算成真人认出汐音的概率。

## 中文接话

- [第一轮 32 条](official.jsonl)保留两个模型各自的连续上下文。每个模型各 16 条，组成 9 个场合。先读[原话与最初交付的打乱版本](read.jsonl)，再看[顺序与统计](delivery.json)。[复查](reviewed.jsonl)每次只把同条原话交给修订过的程序，之前各轮沿用原交付。
- [换模型与新题材 12 条](transfer.jsonl)包含两段交替用模型的连续对话，另有否定、室友和没有听错三题各两版。原始样本里仍有一次把「倒过来」理解成先听第四小节再往前。[离线修正](reviewed_transfer.jsonl)保留全部输入和前文。[13 组试读](blind.md)把上述两批重放结果按场景配对，另有[对应表](dialogue_key.json)。
- [第十阶段的 16 条重放](redelivery.jsonl)只用[上轮原话](../tenth/official.jsonl)。两个误会修正为不同的说法。不能将离线重放算作新请求或新的真人评价。
- [第一版排序](phrasing_pilot.json)及[修订后排序](phrasing.json)保留失败题。原始训练、开发、留出与迁移文件在 `harness/phrasing_*.txt`。`better` 有明确方向，`keep` 倾向保留原话，`tie` 同样可用，`bad` 两句都有问题，`split` 可持不同意见。只用新训练文件的 63 对有方向样本和旧训练文件的 176 对拟合。其余分歧题不强选赢家。修订已看过部分题，读数属于工程回归，不能当作独立的人类偏好分数。
- [声音记录](../voice/exchange.json)与[逐句校读](../voice/exchange-reads.json)另计。另有[浅夏](../voice/exchange-live-r7.json)与[晚汐](../voice/exchange-live-r8.json)在真实网页播放器的对照。训练、长读、打断和两组半小时对照见[晚汐](../../../docs/VOICE_R8.md)。

## 如何复现

在仓库根目录按[开发入口](../../README.md)设置 Python 搜索路径与编码器。在新目录写长实验结果以保留原始证据。下列命令不调用聊天模型。

```powershell
$out = New-Item -ItemType Directory -Path ("harness/.stage1/compare-" + [guid]::NewGuid().ToString("N"))
python -m unittest harness.verify_eleventh harness.verify_phrasing harness.verify_studio_11
python harness/fit_phrasing.py --check
python harness/fit_phrasing.py --report
python harness/long_tenth.py $out.FullName
python harness/eleventh_lives.py $out.FullName
python harness/long_studio_11.py --only reading
```

完整旧版往返需要从 `58d80e52a1a0` 导出 `giftia`、`config`、`harness` 和 `web` 到 `harness/.stage1/eleventh-20261221/base`。导出应使用空目录。之后运行 `python harness/long_studio_11.py`。同机计时还要安装 psutil，执行 `python harness/benchmark_eleventh.py --base $base --out "$out/local.json"`，其中 `$base` 指向导出目录。满架实验步骤见[容量说明](../../../docs/INTERESTS.md)。

需要更新随仓库保存的重放记录时，在独立的工作副本执行 `python harness/dialogues_eleventh.py`、`python harness/eleventh_followup.py`、`python harness/eleventh_work.py`、`python harness/eleventh_work.py --review` 和 `python harness/eleventh_blind.py`。这些命令会重写各自的派生文件。新请求必须另选空白输出位置，使用受限合成语料和合法的模型配置。带 `--official` 或 `--fresh` 的程序会产生外部请求和费用，常规复验无需运行。
