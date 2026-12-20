# 汐音的声音构建和复验

[试听和使用](PRESENCE.md) · [合成](../harness/voice_engine.py) · [听写校对](../harness/voice_guard.py) · [构建脚本](../harness/prepare_voice.py)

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

默认目录为 `/opt/giftia-harness/voice/xiyin-nano-zh-ort-1.28.0-r3`，试用目录以 `-r4` 结尾。语音按需运行，单线程，单实例，虚拟地址空间上限 1,152 MiB，空闲约 90 秒退出。客户端不能指定任意台词、音色文件或采样参数。网页在合成前后核对搭档、会话和普通回复是否仍然可见，撤回和换人后拒绝返回。预加载只启动进程，不朗读用户输入。普通响应不进入离线缓存。

回到第一版时一起恢复对应的语音代码，原版 r1 包仍在独立目录。也可将服务的 `GIFTIA_VOICE_ROOT` 指向空目录后重启，禁用本站声音。设备上随时可单独关掉「语音朗读」。
