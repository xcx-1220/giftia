# 汐音的声音构建和复验

[试听和使用](PRESENCE.md) · [合成](../harness/voice_engine.py) · [听写校对](../harness/voice_guard.py) · [构建脚本](../harness/prepare_voice.py)

## 第八版 · 晚汐

可以先听[六句「我知道啦」](samples/xiyin-wanxi-context.wav)，再听她[从玩笑转为认真](samples/xiyin-wanxi-playful.wav)和[读到半句停下，听你接话](samples/xiyin-wanxi-interrupted.wav)。搭档可以在「声音与表情」里试听晚汐，也可以继续使用浅夏、原有声音或关闭朗读。首次使用本站声音仍默认潮声。切换声音不会开启麦克风。

晚汐以浅夏为基础，用 336 句原创台本合成训练材料，筛选后 189 句实际参与训练。重点是停顿后再开口的音量和改口时的语气。两版都通过了 32 组同文材料的自动校读，晚汐有 6 组需要重读。陌生句子仍可能读错或要等几秒，听感还要由搭档判断。

[试听「你回来了呀」](samples/xiyin-wanxi.wav) · [第八版训练、打断、长读和复现](VOICE_R8.md) · [自动测量](../harness/evaluation/voice/exchange.json) · [逐句台本、校读和失败记录](../harness/evaluation/voice/exchange-reads.json)

## 第七版 · 浅夏

「浅夏」给汐音保留了清亮、略腼腆的语气，希望她说「我在听呢」时能轻一些，改口说「等等」时能跟上对话。搭档可以在「声音与表情」里试听、切换或关闭。已有偏好不变，首次使用本站声音仍默认「潮声」。轻澜、汐语、涟漪和设备声音都保留。

[试听「你回来了呀」](samples/xiyin-qianxia.wav) · [一次猜错的小对话](samples/xiyin-qianxia-dialogue.wav) · [同一句话的四种语气](samples/xiyin-qianxia-expressions.wav) · [连读「风车」](samples/xiyin-qianxia-reading.wav) · [第七版训练、盲听和长读实测](VOICE_R7.md)

这次在第六版基础上用 480 句带重音位置的原创对白做声音训练，筛选后实际训练 278 句。新增 40 句完整短答及更多轻声、明快版本。32 组新台词里，浅夏首次通过校读 27 组，重试后 32 组通过。开头送气音、重叠数字和长读中的等待仍值得留意。个人听感尚待搭档判断。

## 第六版 · 轻澜

搭档可以在「声音与表情」里试听并选用「轻澜」。保留潮声、涟漪、汐语、设备声音和关闭入口。已选声音不变，新设备第一次选择本站声音时仍默认第三版「潮声」。

[同文试听](samples/xiyin-qinglan.wav) · [「我想多陪你一会儿」的四种语气](samples/xiyin-qinglan-expressions.wav) · [海边的风，约 20 秒](samples/xiyin-qinglan-reading.wav) · [第六版训练、打断、盲听和复现](VOICE_R6.md)

第六版用 384 句原创对白继续训练，共有 95 个完整短答，其中 16 个还有轻声读法。试听时准备下一句，切换朗读时中止旧句的合成。独立 32 条盲听材料里，汐语和轻澜都通过了自动校读，两版在本机等到第一段的中位时间分别为 1.087 秒、0.854 秒。读音和自然度仍待搭档判断。请先听「我有件小事」前后的气口，再听连续几句有没有突然变响或换腔。

## 第五版 · 汐语

搭档可以在「声音与表情」里试听和选择「汐语」。原来选的声音、朗读开关和设备音量保持不变。第一次使用本站声音仍默认第三版「潮声」，也可以切回第四版「涟漪」。第五版还在等搭档判断听感。

[同文试听](samples/xiyin-suyu.wav) · [同一句话的四种语气](samples/xiyin-suyu-expressions.wav) · [一封没写完的信，约 23 秒](samples/xiyin-suyu-reading.wav) · [训练和测量记录](../harness/evaluation/voice/intonation.json) · [逐句台本与听写](../harness/evaluation/voice/intonation-reads.json)

四种语气依次是害羞、开心、安慰和疲倦。可以先听「你回来啦」的第一个字，再留意结尾。长段从「让我想想」开始，接下来连说六段。样音保留了实际生成的声音和计划停顿，在线还要等下一段合成和网络返回。

### 她怎样开口和收尾

- **短答**　增加「我在听」「让我想想」等 16 句。[固定台词](../harness/voice_lab/first_words.py)现有 47 句，都来自项目合成音色。整句匹配才直接播放。像「我在呢。你可以慢慢说。」这样以完整短答开头时，先给出短答，并预热后面的朗读。逗号连接的半句话不会借用陈述句录音。
- **语气**　同一个音色按八种情绪选择参考和起落曲线。害羞时第一个字慢慢放开，好奇时保留问句末尾，坚定时收尾较短。程序按有声音节对齐各段音量。长段试读里，「我本来想写一封很长的信」前面有一个很短的杂音。对元音前孤立的短脉冲降音量后，这一处的峰值从 0.175 降到 0.005，整句时长和转写没变。送气音、擦音和读音不确定的开头保留原样。
- **名字**　初测时她常在开头把「汐音」读成「新音」。现在只有以「汐音」开始的中文分句，才用[公开固定名字](../harness/voice_sources/fifth_short.json)开头五帧引导合成。第二个字和后文接着生成，整句一起校读，不拼接上一条对话的音频。12 条[名字专项台词](../harness/voice_lab/name_check.py)从 6 条通过提高到 12 条通过。
- **校对**　新增首尾实字检查。开发时「猜错了」被读成过「开错了」，旧校读会因后文相符而放过。第五版会拒绝这种首字替换。中文分句的校对副本在末尾补 100 毫秒静音，给听写器留完整的收尾。播放时不加这段静音。普通中文最多尝试三次，同一情绪的参考不变。仍读不准就停下来，保留文字。
- **播放**　浏览器保留声调，将本轮语速相对正常值的变化用到 63%。开发集里第五版的有声音量比第四版大约高 1.6 分贝，播放器只对第五版乘 0.84。部分手机浏览器可能忽略网页的音量设置。网页只提前取下一段，打断、撤回、换身份或切走页面时作废旧播放任务。

仅搭档能试听或请求已交付的普通回复。请求只带消息编号、分段编号和声线选择。服务端先核对会话和消息，生成后再查一次。游客、任意输入文本和已撤回消息不能触发朗读。第五版和旧版共用一个按需启动的合成进程，换声线时回收旧进程，没有新增第三方语音服务。

### 训练依据

[240 条原创台词](../harness/voice_sources/intonation.txt)分成八组。训练沿用已有 Kokoro 合成音色和授权模型。没有使用用户的聊天、录音、书房内容、动画原声或搭档偏好。按原始顺序每六句预留第五句做独立检查、第六句选参数。听写筛掉 15 句，剩下 149 句训练、37 句选参数、39 句独立检查。完整筛除编号在测量记录中。

从第四版的 8 位整数权重继续训练，冻结主网络，只更新八个决定声音编码的输出矩阵。每组使用秩为 12 的低秩更新，即用两个小矩阵表示改动，共 172,032 个可训练参数。训练参考与正式朗读使用同一组情绪组合。每句最前和最后四帧的训练权重向边缘逐步增加，随后在句内归一化。实际训练使用 4,542 帧。

交叉熵表示预测目标声音编码的平均误差，越低越好。把模型重新量化后，开发集在合入强度 0.65 时为 3.566919，0.8 时为 3.566849。两者几乎持平，0.65 使 35 句改善，0.8 使 33 句改善，因此在打开独立检查集前选了 0.65。

| 39 句独立检查，共 1,225 帧 | 整句交叉熵 | 起音四帧 | 收尾四帧 |
|---|---:|---:|---:|
| 涟漪 | 3.560096 | 2.686211 | 1.254320 |
| 汐语 | 3.540607 | 2.632488 | 1.209092 |

其中 38 句的整句误差下降。这项指标衡量模型学到了多少目标声音编码，听起来是否自然要另听。

### 读准、停顿和等待

开发用 44 条旧台本，另用 32 条新台本找问题。第一轮新台本里，涟漪首次通过 28 条，含重试通过 30 条。汐语首次通过 24 条，含重试通过 29 条。第五版没通过的三句分别涉及「沾到鼻尖」「两行读成一行」和「汐音写的是第十九页」。改用同一情绪参考重试并处理名字后，三句都通过了复测。原来的失败仍在记录里。

最终盲听另外写了 [32 条台词](../harness/voice_lab/listening_fifth.py)，每种情绪两条短答、两段连读。下表按整条台词统计，任何一段没通过，整条就算失败。每段时长、音量和间隔只统计完整通过的台词。

| 本机同文朗读 | 首次全部通过 | 含常规重试通过 | 首段等待中位数 | 相邻段音量差中位数 | 多段台词中最长静音的中位数 |
|---|---:|---:|---:|---:|---:|
| 涟漪 | 29/32 | 30/32 | 1.273 秒 | 0.457 分贝 | 300 毫秒 |
| 汐语 | 27/32 | 32/32 | 1.244 秒 | 0.036 分贝 | 275 毫秒 |

第五版更常需要重试，连读时各段音量更接近。两版相邻段实际气口中位数都是 204 毫秒。另一次完整复跑里，两版所有通过的 62 个音频文件逐字节相同。以每段有效声音的均方根幅度为基准，前 70 毫秒的相对音量中位数从 +1.206 降到 +0.580 分贝，最后 120 毫秒从 −5.284 降到 −6.043 分贝。计入停顿、未调播放器速度时，语速中位数从每秒 4.12 字到 4.23 字。分情绪结果见测量记录。

**通过自动校读不保证零错读。** 去掉标点后，涟漪 49 段里有 35 段转写逐字相同，汐语 56 段里有 37 段逐字相同。同音字、轻声、儿化和小量听写偏差都会影响这个计数。听写把「她」写成「他」、把「汐音」写成「吸音」，也把「一条缝」写成了「一条风」。字音表没有声调，尤其需要人复核这些地方。英文拼写仍无法靠中文听写确认。

四篇长读各约 21～24 秒，两版都能完成。第五版三篇从现成短答开始，第四篇需要动态合成。相邻段音量差中位数为 0.296 和 0.045 分贝。按实际生成耗时、正常播放速度和提前取一段估算，第五版 26 处衔接有 3 处可能需要额外等候，最长约 2.1 秒。第四版这四篇没有额外等候。网络、真机播放和打断仍要实测。

**独立进程的等待时间**　在 Windows 11 本地运行包上，首次冷启动加第一句为 5.37 和 6.43 秒。提前 1.2 秒准备后，同一句等待约 4.12 和 4.14 秒。四句动态短答预热后中位数为 1.04 和 1.07 秒。新增固定台词中抽四句，第四版现场生成的中位数为 565 毫秒，第五版直接返回约 2 毫秒。冷启动和重试仍可能打断语流。这些数据不含网络、对话模型生成时间和手机扬声器延迟。

### 怎样盲听

本地交付文件为 `output/voice/汐音-窗边的声音-第八阶段离线盲听.html`。打开后每组听两遍再选，16 组后可以休息。页面按说话音量配平，同文两个版本的前后顺序打乱。第四版有两条以「汐音」开头的录音没通过常规校读，分别另试 2 次、3 次后补齐。第五版没有补录。补录不计入上表，揭晓后逐条标出。偏好和笔记只存放在打开页面的浏览器里，可以导出，不会自动改线上声音或用于训练。

### 复现第五版

下面的 `ROOT` 是已校验第四版的上一级目录，`R4` 和 `R5` 是两版各自的完整目录，`WORK` 是全新的实验目录。`KOKORO`、`CODEC` 沿用第三版准备的本地模型。合成教师语音用 CPython 3.12 和 sherpa-onnx。本次训练用 CPython 3.14.3、PyTorch 2.14.1、NumPy 2.5.1、ONNX 1.24.0、ONNX Runtime 1.28.0、SciPy 1.18.1 和 SentencePiece 0.2.3。

只安装时使用仓库已训练的[声学更新](../harness/voice_sources/intonation.npz)和公开短句，不必重训。构建机要有上述本地推理和打包依赖。脚本核对第四版清单，在新目录完成合并、短句校读和音频校验，再创建并列的第五版。已有第五版时拒绝覆盖。

```sh
python harness/prepare_voice.py "$ROOT" --fifth
python harness/voice_lab/distribute_fifth.py "$ROOT" "$WORK/r5.delta" --build
```

本次声学更新 SHA-256 为 `1fc018087fde331d8fe7fd0bdb8aec7f3e15f5376ade2b58d1cc224d1ccc3a85`，合入后 `model/q.data` 为 `378bd8d8f8a30c8ae7d41873fae2f57c11c7b2b2f0969ed0f1d728b233d56b90`。本机从头合并与增量安装都通过了 16 个模型文件、47 个固定短答和 1 个试听文件的校验。

已有第四版的 Linux 服务器只需[增量安装器](../harness/voice_lab/distribute_fifth.py)和本次 4,841,023 字节的差分包。管理员核对发布摘要后运行下列命令。服务器无须装训练依赖。回退时选回旧声线，旧包和历史保留。

```sh
python3 -IBS distribute_fifth.py /opt/giftia-harness/voice r5.delta --install 80e2e68bc5e2700949fbc6df8c61bf104258b497669a49808b7b0ce7950a2af4
```

需要重训时使用独立候选目录。重新训练产生的文件不会写入已发布权重。

```sh
python harness/voice_lab/synthesize.py "$KOKORO" "$WORK/teacher" --fifth
python harness/voice_lab/teacher_force.py "$R4/model" "$CODEC" "$WORK" --fifth
python harness/voice_lab/adapt.py "$R4/model" "$WORK" "$WORK/intonation.npz" --fifth
python harness/voice_lab/validate.py "$R4/model" "$WORK" "$WORK/intonation.npz" --fifth
python harness/voice_lab/validate.py "$R4/model" "$WORK" "$WORK/intonation.npz" --fifth --check 0.65
python harness/voice_lab/adapt.py "$R4/model" "$WORK" "$WORK/intonation.npz" --fifth --candidate "$WORK/candidate" --gain 0.65
python harness/voice_lab/first_words.py "$WORK/candidate" "$WORK/public" --learn
```

使用完整安装包复跑。`--pilot` 用当前程序重放第一轮台词，修正前结果保留在测量记录里。每次测试选一个空输出目录。

```sh
python harness/verify_intonation.py
python harness/verify_presence.py
python harness/voice_lab/intonation.py "$ROOT" "$WORK/development"
python harness/voice_lab/intonation.py "$ROOT" "$WORK/pilot" --pilot
python harness/voice_lab/name_check.py "$R5/model" "$WORK/name-probe.json"
python harness/voice_lab/intonation.py "$ROOT" "$WORK/retest" --regression --only r5
python harness/voice_lab/intonation.py "$ROOT" "$WORK/blind" --blind
python harness/voice_lab/intonation.py "$ROOT" "$WORK/long" --stamina
python harness/voice_lab/intonation.py "$ROOT" "$WORK/demo" --samples
python harness/voice_lab/recover_fifth.py "$ROOT" "$WORK/blind" "$WORK/extra"
python harness/voice_lab/package_listening.py "$WORK/blind" "$WORK/extra" "$WORK/listen.html" --fifth
GIFTIA_VOICE_ROOT="$ROOT" python harness/voice_lab/latency_fifth.py "$WORK/latency.json"
```

## 第四版 · 涟漪

搭档可以在「声音与表情」里选择第四版，随时切回第三版。两版用相同的试听台词。[听潮声](samples/tide-r3/xiyin-voice.wav) · [听涟漪](samples/xiyin-ripple.wav) · [训练、首次合成与失败记录](../harness/evaluation/voice/continuity.json)

这次主要处理连说两三句时的音量起伏、前后语气、气口和停顿。声线仍来自原有的中文合成器混合音色。人名、数字、否定和部分关键信息采用更严格的读音校对。音频同音识别仍会出错。读不准时允许停下，不把漏读算作成功。

### 实际训练

[240 条新台本](../harness/voice_sources/continuity.txt)分为八组，每组 30 条。沿用第三版的 Kokoro 合成器、四个预置音色及混合比例。校对器挡下 9 条合成音频，按从零起算的生成顺序为 3、5、12、13、72、105、157、164、210。保留 152 条训练、39 条选参数、40 条作最后检查。没有用搭档聊天、录音、书房资料或动画音频训练。

从第三版量化权重继续学习八组输出矩阵，每组低秩更新的秩为 12，共 172,032 个参数。其余网络冻结。比较合入强度 0、0.25、0.45、0.65、0.8 和 1，选用 0.8。开发集交叉熵从 3.736989 降到 3.671032。交叉熵衡量网络预测目标声音编码的误差。独立检查从 3.685073 降到 3.632558，40 条里 39 条变小。这项指标不能判断她听起来是否更自然。

| 44 条开发对白 | 首次通过 | 含常规重试后可用 | 相邻片段音量差中位数 | 片段间隔中位数 |
|---|---:|---:|---:|---:|
| 第三版 | 42 | 44 | 0.290 dB | 330 毫秒 |
| 只换语气和断句 | 42 | 44 | 0.165 dB | 295 毫秒 |
| 只换权重 | 43 | 43 | 0.216 dB | 335 毫秒 |
| 合并两项 | 42 | 43 | 0.209 dB | 310 毫秒 |

音量差以两段有效发声的均方根幅度比计算。只换断句在这一项上最稳。合并方案曾没读准「汐音记的是星期二，下午三点四十五」。调整名字读法后仅复测该句，转写得到「吸音」这个同音词，实际读音仍需人听。表中保留原始失败。

### 盲听怎样判断

[独立题](../harness/voice_lab/listening.py)包括日常、羞涩、好奇、玩笑、安慰、疲倦、分歧和准确朗读。每类两句短答、两段连读。第三版首次 29/32，常规重试后 30/32。第四版首次 27/32，常规重试后 31/32。两版都曾卡在「领结歪了很明显吗」，第三版还有一句自我介绍没通过。为了能听完全部 32 对，只对这三条单独补录，分别尝试 5、7、18 次。补录不改变原始通过率，也不能据此估算在线成功率。

[离线页面](../harness/voice_lab/listen_offline.html)的生成器会统一每对音量、交换版本顺序、隐藏答案，提供分段试听、记录和结果导出。完整页面由下面的脚本在本机生成，不随网站自动下载。试听结果只留在打开页面的浏览器，实际保存能力取决于浏览器对本地文件的支持。建议听到一半先导出一次。

按[原计划](PHASE_7.md#voice)，第四版至少获选 20/32、连读至少 10/16，关键人名、数字、否定零错读，才考虑替换默认版。相当和都不自然保留在分母。实际得票待搭档试听。有补录的三条另看，尤其留意反复起音、停顿过长和漏字。听过的材料若用于改参数，下次验收另换新题。

### 复现第四版

沿用下文第三版的工具和环境。`R3` 和 `R4` 是各自的运行包目录，`ROOT` 是它们的上一级。使用独立的空 `WORK`。第三版需先完成构建。仓库保留了[第四版更新](../harness/voice_sources/continuity.npz)，仅安装可直接执行 `prepare_voice.py` 这一行。每次重新训练使用单独的候选路径，核对权重后才考虑替换已有更新。

```sh
python harness/voice_lab/synthesize.py "$KOKORO" "$WORK/teacher" --fourth
python harness/voice_lab/teacher_force.py "$R3/model" "$CODEC" "$WORK" --fourth
python harness/voice_lab/adapt.py "$R3/model" "$WORK" "$WORK/continuity.npz" --fourth
python harness/voice_lab/validate.py "$R3/model" "$WORK" "$WORK/continuity.npz"
python harness/voice_lab/validate.py "$R3/model" "$WORK" "$WORK/continuity.npz" --check 0.8
python harness/prepare_voice.py "$ROOT" --fourth
python harness/voice_lab/study.py "$R3/model" "$R4/model" "$WORK/compare"
python harness/voice_lab/study.py "$R3/model" "$R4/model" "$WORK/blind" --blind
python harness/voice_lab/supplement.py "$R3/model" "$R4/model" "$WORK/blind" "$WORK/supplement"
python harness/voice_lab/package_listening.py "$WORK/blind" "$WORK/supplement" "$WORK/listen.html"
```

更新文件 SHA-256 为 `aee50558d18df04acb2d5ff973d290d7a87f38059fb8e37830356591c29fb665`，合入后 `model/q.data` 为 `0d1841d8e97315bd1565c3f1889a794da541666fadeba2c71dfc585abaa462c8`。本次安装用[差分工具](../harness/voice_lab/distribute.py)从已校验的第三版创建并列目录，保留原有模型许可证、固定短句和校对器。开发机与服务器上一次只运行一套动态合成器。

## 第三版 · 声学后训练

[同文试听](samples/tide-r3/xiyin-voice.wav) · [自我介绍](samples/tide-r3/xiyin-shy.wav) · [犹豫](samples/tide-r3/xiyin-hesitation.wav) · [轻声](samples/tide-r3/xiyin-tender.wav) · [玩笑](samples/tide-r3/xiyin-playful.wav) · [庆祝](samples/tide-r3/xiyin-celebrate.wav) · [安慰](samples/tide-r3/xiyin-rest.wav) · [改稿](samples/tide-r3/xiyin-draft.wav) · [晚安](samples/tide-r3/xiyin-quiet.wav)

本次实际训练了 MOSS-TTS-Nano 预测声音编码的八个输出矩阵。低秩更新是用两个小矩阵学习原权重需要改变的部分，发布时直接合入原有八位量化权重。秩为 12，学习参数共 172,032 个。语义主干、音频解码器、聊天模型和检索模型均保持原样。没有训练真人音色，没有收集搭档的录音、私聊或书房材料。

1. 用相同的原创合成音色生成[八组 192 句](../harness/voice_sources/spoken.txt)。经过独立的本地中文听写筛选，排除六句，154 句训练、32 句留作验证。有效训练帧 5,680，验证帧 1,204。
2. 用目标音频的历史编码作为条件，提取冻结网络的中间结果。用 AdamW 训练每组更新，正则项约束原始分布的偏移，并按重新量化后的验证损失分别早停。八组平均交叉熵从 3.84492 降到 3.69305。该数值只衡量对目标编码的预测。[训练参考](https://github.com/OpenMOSS/MOSS-TTS-Nano/blob/main/finetuning/README.md)与本项目的[实现](../harness/voice_lab/adapt.py)各有训练范围。
3. 比较原版、45% 和完整强度。另用 [36 句固定对白](../harness/voice_lab/compare.py)试听和校对，三者最多一次重试后均通过 36 句。完整强度在个别起音上不稳，最终选择 45%。另从训练集挑选八段参考，与基础音色组合，分开处理害羞、开心、安慰、轻声、思考、坚定、好奇和日常。参考顺序、采样和音量属于推理设置。最终组合 35 句首次通过，一句重试后通过。这批台词参与听感选择，不能用作独立盲测。轻声、短叹词和长句衔接仍有合成痕迹。
4. Linux 隔离实测 16 句全部通过，首句 4.707 秒，预热后 12 个动态句中位数 1.752 秒，三条固定短句在计时精度内即时返回，峰值 736.3 MiB。八段连续试听用本站运行包生成。同页第二版结果供历史对照，延迟会随负载变化。

### 重做训练与发布

训练环境另装 PyTorch、SciPy、NumPy、ONNX、ONNX Runtime、SentencePiece 和 sherpa-onnx。`BASE` 指向未合入更新的第二版 model 目录，`WORK` 为全新的工作目录，`CODEC` 是下面列出的音频编码器目录，`KOKORO` 为解压后的中文合成器。训练数据与模型均留在本机。普通构建直接使用已经训练好的 [tide.npz](../harness/voice_sources/tide.npz) 和[参考](../harness/voice_sources/profiles.json)。

```sh
python harness/voice_lab/synthesize.py "$KOKORO" "$WORK/teacher"
python harness/voice_lab/teacher_force.py "$BASE" "$CODEC" "$WORK"
python harness/voice_lab/adapt.py "$BASE" "$WORK" "$WORK/candidate.npz"
python harness/voice_lab/profiles.py "$WORK" "$WORK/profiles.json"
python harness/voice_lab/compare.py "$R3/model" "$WORK/listen"
```

第四条命令生成复验用参考码。最后一条里的 `R3` 是下方构建完成的第三版目录。`prepare_voice.py` 合入前校验基础图和权重摘要，合入后校验目标文件。请勿对在用包原地修改。更新针对 Apache 2.0 授权的 MOSS 模型，[许可证](../harness/voice_sources/Apache-2.0.txt)随构建保留。仅在第二版、第三版并列安装后切换代码。回退使用对应版本的 `voice_engine.py` 和匹配的包，保留语音开关。

## 第二版 · 音色和分句

旧版对中文语音整体升调，按字数切分，网页额外加一次等待。试听时尾音、词组和气口有时断得很突然。新版本换用 [MOSS-TTS-Nano](https://github.com/OpenMOSS/MOSS-TTS-Nano) 合成，保留原调，按情境改变参考、语速和停顿。只在静音区间中部压缩过长间隔，首字从稍低的音量进入，句尾淡出并保留余音。网页和 Android 安装包共用同一站点。

- **音色。** 比较过不同的中文合成器和七组参考。最终将 [Kokoro v1.1 中文](https://huggingface.co/hexgrad/Kokoro-82M-v1.1-zh) 的四种音色向量按 40%、21%、18%、21% 混合，对应 [Sherpa 发布包](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-multi-lang-v1_1.tar.bz2) 中的 28、4、55、31 号。用同一组向量合成三个不同语气的片段，由 [MOSS 音频编码器](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX) 转成[短参考码](../harness/voice_sources/xiyin.json)。线上没有参考录音上传接口。没有使用演员、特定角色、用户的语音或聊天记录。
- **分句训练。** [训练脚本](../harness/fit_voice_breaks.py)用 44 句新写的日常对白及项目书架七篇短篇的正文和读后感，去掉标点预测可换气的位置。使用带正则化的逻辑回归，按类别平衡正负例，保留常见的左右字、词和字类特征。2,270 个候选位置中有 179 个标注换气点。另留出 16 句未参与拟合的对白，按中间位置切分准确命中 3 句，加入模型评分后命中 12 句。允许相差一字时分别为 11 和 14 句。这只评价单一换气位置，标注带有主观性。实际播放还会考虑标点、语义连接词、数字、长度和下一段。运行时只用[固定权重](../harness/voice_break_model.py)。
- **模型处理。** MOSS 的矩阵和查表权重做了训练后八位量化，减少运行时内存。前缀和续写图共用一份整理过的权重，解码每块最多 18 帧，跨块保留当前句的注意力状态。当时的第二版保留了 MOSS 声学模型和 DeepSeek 的原始参数。没有足量授权录音和搭档偏好标注，因此先把能测量的断句、读准和音量问题单独处理。
- **校对。** [Zipformer 中文听写模型](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-ctc/icefall/zipformer.html)在同一子进程处理生成波形。将非空、去重后的字节标记按 [Icefall 编码约定](https://github.com/k2-fsa/icefall/blob/master/icefall/byte_utils.py)还原，用 [pypinyin 单字表](https://pypi.org/project/pypinyin/0.55.0/)允许同音字。实际遇到过句尾又多读“冷静一会”的情况，现已列为拒绝用例。校对有局限，尤其是多音字、轻声、语气词、数字和英文。无法确认时停止，保留文字和本机语音选项。
- **短句。** 将“晚安”等 31 个常用短句逐条合成、校对、试听，保存[固定音频码](../harness/voice_sources/short.json)。构建时解码校对后装入包内。只对名单内匹配的回复使用，不从会话写入缓存。

## 第二版的连续语句对照

第一次上线后，几段较长的试音暴露出另一个问题。短参考遇到感叹句和陈述句相接时，可能突然变调或把几个字拆开。第二版在本地比较九种参考组合，再把五组候选参数各自应用到 14 段、28 个分句。逐段听声线、语速和衔接，核对听写，辅助观察相邻分句的基频变化。试验中有一次漏掉了“我在这里呢”，听写拦截了这一段。这样筛选能排除已知问题，无法保证新台词都自然。

| 场景 | 两段参考的先后顺序 | 采样种子 |
|---|---|---|
| 平常、害羞、好奇、高兴 | 认真、轻声 | 1225 |
| 温柔、安静、明确表达立场 | 轻声、日常 | 1234 |
| 若有所思 | 轻声、认真 | 2807 |

参考全都来自同一组合成音色。每条回复的常规中文分句都按这一组参数重新合成，绝不把上句的语音或用户原话送入下一句作参考。中英文混排、校对重试例外。句首多留 25 毫秒空白，句尾多留 15 毫秒余音，分句间隔同步扣掉这 40 毫秒。高兴时稍微收住音量。短句仍用单独选过的录音码。

## 准备干净的构建目录

[校验清单](../harness/voice_sources/checksums.json)中的键就是相对路径。脚本只读取本地输入，不下载或执行模型仓库中的脚本。

| 目录 | 材料 |
|---|---|
| `moss/tts` | [MOSS-TTS-Nano-100M-ONNX 固定版本](https://huggingface.co/OpenMOSS-Team/MOSS-TTS-Nano-100M-ONNX/tree/1a901c370ea95b087bb36ed0b6e227c51c9801ef) 内清单列出的文件 |
| `moss/codec` | [音频编解码器固定版本](https://huggingface.co/OpenMOSS-Team/MOSS-Audio-Tokenizer-Nano-ONNX/tree/ceff0d0749bfb3fa2d61149794ec6feef0d1e1ae) 的分段解码图、共享权重和说明 |
| 构建目录根部 | [Zipformer 小型中文包](https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-zipformer-ctc-small-zh-int8-2025-07-16.tar.bz2)，保留原文件名 |
| `wheels` | 按校验清单取 Linux x86-64 CPython 3.12 的 NumPy、ONNX Runtime、SentencePiece 安装包，以及 pypinyin。后者只使用词表及许可 |

生成语音的隔离环境为 Python 3.12。构建端使用 NumPy 2.5.1、ONNX 1.24.0、ONNX Runtime 1.28.0、SentencePiece 0.2.3。先校验再量化、整理计算图。后续打包可复用同一次生成的模型。下面的 `$materials` 表示上述构建目录。

```powershell
python -X utf8 harness/prepare_voice.py $materials --prepare-only
python -X utf8 harness/prepare_voice.py $materials --bundle-only --preview docs/samples/xiyin-voice.wav
```

在 Linux x86-64 上把校验过的发布包解压到独立目录。将 `GIFTIA_VOICE_ROOT` 指向版本目录的父目录，执行 `python3 -B harness/benchmark_voice.py`。脚本只用固定台词，不访问会话、网络、推送或麦克风。不同处理器和运行库可能改变生成结果，应在目标机复验。模型、依赖和临时输出均不进 Git。

要复现[八段服务器试听](PRESENCE.md)，在同一个隔离环境运行 `python3 -B harness/benchmark_voice.py --samples ./listen`。指定一个尚未使用的新目录。输出为 24 kHz 单声道 WAV，公开台词按固定节奏拼接。此命令不读取聊天内容。第二版在两核 Linux 机器上跑通 16 条单句和 8 条完整回应，具体用时见[第五阶段记录](PRESENCE.md#性能和复验)。

## 发布边界

默认目录为 `/opt/giftia-harness/voice/xiyin-nano-zh-ort-1.28.0-r3`，另外三版的目录分别以 `-r4`、`-r5`、`-r6` 结尾。合成器按需运行，同时只保留一个实例。各模型推理采用单线程，第六版在多核设备上可以同时生成下一小块声音编码和解码上一块。Linux 子进程的虚拟地址空间上限为 1,152 MiB，空闲约 90 秒退出。客户端不能指定任意台词、音色文件或采样参数。网页在合成前后核对搭档、会话和普通回复是否仍然可见，撤回和换人后拒绝返回。预加载只启动进程，不朗读用户输入。普通响应不进入离线缓存。

回到第一版时一起恢复对应的语音代码，原版 r1 包仍在独立目录。也可将服务的 `GIFTIA_VOICE_ROOT` 指向空目录后重启，禁用本站声音。设备上随时可单独关掉「语音朗读」。
