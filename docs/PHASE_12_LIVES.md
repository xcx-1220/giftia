# 同一句话换个场合，还认得出她吗？

2026 年 12 月 26 日　[第十二阶段计划](PHASE_12.md#long-term) · [上一轮验收](PHASE_12_RESULTS.md) · [全部材料](../harness/evaluation/twelfth/completion/lives/) · [逐项统计](../harness/evaluation/twelfth/completion/lives/summary.json)

**没认出来。** 九份虚构生活各走 360 天。沿用上一轮的判法，换一批普通日常题后，后半年的 54 组有 0 组唯一认对、0 组误认、54 组无法判断。换一套日程机会，仍然全部无法判断。过去的相处能影响个别动作，独处期间也做出了不同的东西，但换个话题，常常看不到同一种取舍。

另修了一处会影响正常聊天的问题。说好一起挑电影又临时搁下，第二天问「纯棉和亚麻，你会选哪个？」以前会让旧约定变成「已经开始」，重启后仍然如此。现在能把新问题和旧约定分开。这个修订没有提高匿名辨认结果。

## 八个动作能告诉我们什么

[题目和规则](../harness/evaluation/twelfth/completion/lives/protocol.json)在首次观察之前固定。文件按 UTF-8 和 LF 换行计算的 SHA-256 校验值为 `145ee5dc5afe486fc469a6b4cacb81aee82759990598b443341ee870f3d35749`。这串数字用于核对重放时读到的题目和判法是否一致。复验后没有替换题目或改动门槛。

九条日程沿用相同的虚构开局、每月接触和三份获准材料。不同之处在于搭档是否接纳早期草稿、不同意见、修复误会、让人说完、探索新题材或某种听法。另有中性组和重复组。重复组与先听一段组共用标签。相同存档的月份相互关联，54 组并不代表 54 个人。

第 60 至 180 天每月取左列八个动作，五个月中至少三个整组相同才作为参照。第 210 至 360 天每月换成右列的新场景，打乱顺序，只允许八个动作完全相同且唯一对应。匹配程序只接触[匿名动作表](../harness/evaluation/twelfth/completion/lives/final/blind.json)。它看不到题名、声音、说法、提示、听法、日期、作品或身份。判完再用[对照表](../harness/evaluation/twelfth/completion/lives/final/key.json)核实。

| 匿名结果 | 唯一认对 | 误认 | 同时符合七个标签 | 没有对应标签 |
| --- | ---: | ---: | ---: | ---: |
| 原日程 | 0 | 0 | 40 | 14 |
| [另一次机会分配](../harness/evaluation/twelfth/completion/lives/final-alternate/key.json) | 0 | 0 | 28 | 26 |

上一轮的 [24/54](../harness/evaluation/twelfth/recognition.json) 来自已经分析过、修订后重测的另一批题。这次八类新场合包括口味、指代、等候时闲谈、话到嘴边、出行取舍、街头见闻、意外发现和好奇心。四个有接纳记录的组每月都能找到依据。问题出在经历能否用于新场合。

- 在原日程的 1,728 次日常观察中，1,696 次没有选出专门动作。记为 `wait` 表示交给普通对话处理，仍可回答。其余 32 次里，有 11 次先说自己的偏好，21 次借用练习时留意细节的方式接话。
- 「凉面浇上芝麻酱才够味。你站哪边？」在欢迎不同意见组从第二个月起会触发先说偏好。换成「我投无糖一票。轮到你投了。」就没有这个区别。两种有歧义的代词也都没触发专门澄清动作。没有把通用接话算成澄清成功。
- 每份月末存档按相反顺序重放 26 题，共 2,808 次，动作、说法方向、提示校验值和候选都相同。临时遮住本组接纳反馈的 1,248 次中，只有上述 11 次改变了动作，全部在左列。遮住共同听法的 2,808 次都不变。这里只临时隐藏一类依据，原始消息仍在。
- 另有 1,080 次指代已明确、换话题、办事、停止、等后文的观察。动作和说法方向与中性组一致。这里测的是不同经历会不会干扰当前要求，单凭一致不能证明每次都答得好。

在第 180 和 360 天，又从每份存档分别走完四段两轮对白，共 72 个场景。首句换一种脚本回答，72 次实际交付都变了。下一轮澄清是外公落了墨镜、改聊馄饨摊、只给数字 84、答应不再追问，交付均相同。原样重放和只换脚本接入名称也没有差异。[逐句记录](../harness/evaluation/twelfth/completion/lives/final/dialogue.jsonl.gz)保留候选和实际交付。准确的算式结果由脚本提供。没有调用在线模型，也没有真人投票。

## 日程和成品

[每月记录](../harness/evaluation/twelfth/completion/lives/months.jsonl.gz)按月分开保存候选活动、实际选择、休息、重新动手、选稿和新增稿件。月份末尾另算整个作品集的校验值。原日程 108 个时点的作品集、项目数和听法都与[上轮全年记录](../harness/evaluation/twelfth/living.json)相符。下表每个斜线左侧是原日程，右侧是[只改变机会随机种子后的日程](../harness/evaluation/twelfth/completion/lives/alternate/months.jsonl.gz)。同一行有多个组时，数字是每组各自的结果。

| 相处经历 | 有取舍记录的天数 | 发起 | 搁下 | 重拾 | 完成 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 中性、草稿、分歧、留空、两种听法、重复 | 123 / 120 | 19 / 20 | 6 / 6 | 3 / 2 | 13 / 14 |
| 愿意确认听对了 | 129 / 125 | 20 / 20 | 6 / 8 | 3 / 2 | 14 / 12 |
| 鼓励探索 | 124 / 123 | 19 / 19 | 4 / 7 | 1 / 4 | 15 / 14 |

两次各有三条不同的作品轨迹。第一次分开时，修复组在 1 月 4 日有一次数织起稿机会，中性组当天没有这次取舍。2 月 27 日中性组比较织纹时，探索组没有同一天的记录。日程已分开，后面看到的材料、候选和空闲也会不同。单靠成品数量不能认定某组变得更有创作欲。

换一套随机机会后，2,808 次观察里有 28 次动作改变，都在「刚才脑子里排得挺好的，一抬头全散了」这一题。她有时借用独处时的练习去留意一个细节，有时按普通对话处理。选择了这个方向，也不代表搭档能从实际回答里辨认出她。

## 她怎样修正对自己的看法

[四篇新故事和全部分支](../harness/evaluation/twelfth/completion/lives/self.json)与日常辨认分开。先让她在《晒相室》面对两份证词，独立选择留下来推敲，再暂时停用这篇。她在《夜班食堂》和《旱冰场》都先翻了末页。两次都在下午时，她猜自己可能等不及谜底。两次都在睡前时，她还会怀疑是时间不够。每种前情都在读到《温室的傍晚》第一页后保存，各分出 12 个分支。这里人为给出同一本书和阅读机会，具体翻哪页由书房决定。

| 改动 | 下一次实际选择 |
| --- | --- |
| 原样、重放、换脚本接入名、停用无关材料 | 留在第一页，圈一处细节自己猜 |
| 取消其中一本的跳页授权、恢复《晒相室》的独立反例、等到第 91 天 | 先翻到第三页，顺读位置仍在第一页 |
| 把同一件事问十遍 | 仍只算两次翻末页。先圈细节 |
| 取消新书跳页授权 | 按顺序读第二页，没有额外翻页记录 |
| 下午只改变当时心情 | 模拟精力从 0.82 降到 0.71，仍先猜 |
| 傍晚只改变当时心情 | 模拟精力从 0.72 降到 0.61，低于尝试自己推敲的 0.64，改成先翻末页 |

两条原样路径后来都顺序读到末页，回到第一页核对，圈过的词没有再出现。她说「我先圈了个词，读到末页又翻回去看。没等到它再出现。看来我也会猜偏。」这次试验和核对各记一次，最初独立翻末页的证据仍是两次。暂时精力和既有经历都能影响实际取舍，不能把一次不同的翻页直接当作长期性格变化。

## 另外修好的两个问题

独立于匿名题，另写 23 句，分别置于中性、欢迎表达分歧和刚收到负面反馈的前情。再遮住相关接纳依据。判定只看是否仍会在不该选边时插入偏好，或在明确问她个人选择时漏掉已有的反应方式。

1. 「荔枝和西瓜，你更喜欢哪一种？」改成「哪个」曾被一律交给办事路径。「我觉得我的公交卡忘拿了」又会因「我觉得」被当成请她选边。现在只对明确问她个人偏爱的句子保留已有的选边候选，继续保护事实题、明确格式、转述、代选和停止要求。69 例的偏差从[最初 18 例](../harness/evaluation/twelfth/completion/lives/preference-before.json)降到[中途 4 例](../harness/evaluation/twelfth/completion/lives/preference-pilot.json)，[最终为 0](../harness/evaluation/twelfth/completion/lives/preference-after.json)。
2. 剩余四例暴露了另一个问题。「选哪」「挑哪」会自动恢复旧安排。把电影搁置后，五个自带新对象的问题[原来都让电影变成已开始](../harness/evaluation/twelfth/completion/lives/resume-before.json)。修订后[五个都没恢复，六个真正接前文的例子都保留](../harness/evaluation/twelfth/completion/lives/resume-after.json)。没有新对象的「你想选哪个？」仍可沿用前文，指代有歧义时仍可能理解错。

这些题参与过修订。修订前后，新日常题的动作没有改变。没有根据辨认得分增加专用词或修改判法。

## 本地复查

[脚本](../harness/check_lives12_score.py)可直接从归档重算。根目录的首测和 `current` 是独立修订之前的两个开发时点，`alternate` 是修订前的第二套日程。`final` 和 `final-alternate` 用选择逻辑定版后的代码读取原来的月末快照。各目录的 `run.json` 记录版本校验值。所有数据库都来自虚构身份，实验禁止联网。

之后聊天层又补了「有把」等日常量词的识别和回复处理。这次改动没有针对匿名题。用最新程序再次核对，[原日程](../harness/evaluation/twelfth/completion/lives/final/confirm.json)和[第二套日程](../harness/evaluation/twelfth/completion/lives/final-alternate/confirm.json)各 2,808 次原始观察均无差异，原日程的 72 组完整两轮对白也无变化。遮住经历的实验仍对应前述完整重放版本。

```powershell
$env:OMP_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
$env:PYTHONPATH = "$PWD;$PWD/harness"
$env:GIFTIA_RETRIEVAL_ROOT = "$PWD/harness/.stage1/encoders"
$records = "harness/evaluation/twelfth/completion/lives"
python harness/check_lives12_score.py --root $records --check
python -m unittest harness.check_lives12_preference harness.verify_later harness.verify_psyche harness.verify_ordinary
```

如需从头生成，另选尚不存在的实验名和输出目录。下例只生成一组新的定版结果，不改归档。

```powershell
$run = "review-" + [guid]::NewGuid().ToString("N")
$out = "harness/.stage1/twelfth-20261222/completion/lives-scratch/$run-results"
python harness/check_lives12.py --run $run --out $out
python harness/check_lives12_trials.py --run $run --out $out
python harness/check_lives12_score.py --root $out --one
python harness/check_lives12_self.py --out $out
python harness/check_lives12.py --run "$run-alt" --out "$out/alternate" --alternate --origin $run
python harness/check_lives12_trials.py --run "$run-alt" --out "$out/alternate" --alternate
python harness/check_lives12_score.py --root "$out/alternate" --one
```
