# 汐音 · 潮声的构建和复验

[试听和使用](PRESENCE.md) · [合成](../harness/voice_engine.py) · [听写校对](../harness/voice_guard.py) · [构建脚本](../harness/prepare_voice.py)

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

正式目录为 `/opt/giftia-harness/voice/xiyin-nano-zh-ort-1.28.0-r3`。语音按需运行，单线程，单实例，虚拟地址空间上限 1,152 MiB，空闲约 90 秒退出。客户端不能指定任意台词、音色文件或采样参数。网页在合成前后核对搭档、会话和普通回复是否仍然可见，撤回和换人后拒绝返回。预加载只启动进程，不朗读用户输入。普通响应不进入离线缓存。

回到第一版时一起恢复对应的语音代码，原版 r1 包仍在独立目录。也可将服务的 `GIFTIA_VOICE_ROOT` 指向空目录后重启，禁用本站声音。设备上随时可单独关掉「语音朗读」。
