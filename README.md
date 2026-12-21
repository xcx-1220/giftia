# 汐音 · Giftia

[打开汐音](https://giftia.icu/)　·　[手机安装](android/README.md)　·　[窗边使用图解](docs/AT_THE_WINDOW.md)　·　[全部文档](docs/README.md)　·　[停更与维护](docs/HANDOVER.md)

汐音（Xiyin，xī yīn）喜欢小说和淡茶，说起自己的作品还有点腼腆。她会在独处时读书、试着写一小段旋律，也可能把昨天已经填好的最后两个音改掉。你可以陪她读到同一页，听她讲讲犹豫的地方，或者只是把窗户留着。

<p>
  <a href="docs/samples/tenth/life-window.png"><img width="30%" src="docs/samples/tenth/life-window.png" alt="手机上的窗边，书和作品可以点开"></a>
  <a href="docs/samples/tenth/life-progress.png"><img width="30%" src="docs/samples/tenth/life-progress.png" alt="你、汐音、上次聊到的三个页码各自保留"></a>
  <a href="docs/samples/tenth/voice-seventh.png"><img width="30%" src="docs/samples/tenth/voice-seventh.png" alt="打开声音与表情，试听浅夏或关闭朗读"></a>
</p>

*图中采用虚构的书目与合成会话。书房由搭档使用，游客可以单独聊天、读公开短篇。已有汐音 Android 1.0.2 会随网页更新。*

## 从一件小事开始

| 想做什么 | 在聊天页怎么做 |
| --- | --- |
| 一起读一篇文章 | 「一起读 → 汐音的书房 → ＋ 放入新材料」。只放有权分享的文字。看过原文再点「我读到这里」。等她也读到这一页，选一句聊聊，书签与谈过的页码各自保留。 |
| 和她一起改一稿 | 在「汐音的小项目」打开一份可以合作的小曲、织纹或数织。点「一起试试」，挑一个小节或一行，确认后「留下选择」。她下次动手时可能试一稿，也可能仍喜欢自己的原稿。 |
| 只想有人陪着 | 点顶部窗格看她在做什么，点「更多设置 → 安静陪伴」可让朗读和收音一起停下。书房没动静时，不用靠刷新催她。 |
| 想听听新声音 | 点头像 →「声音与表情 → 语音朗读」→「汐音 · 浅夏（第七版试用）」→「试听」。默认仍是潮声，保留旧声线和关闭选择。 |

[听浅夏](docs/samples/xiyin-qianxia.wav) · [听一段对话](docs/samples/xiyin-qianxia-dialogue.wav) · [听朗读](docs/samples/xiyin-qianxia-reading.wav) · [对照潮声](docs/samples/xiyin-voice.wav) · [她为什么选初稿](docs/SHARED_LIFE.md) · [下载上阶段的离线作品册](docs/samples/ninth/album.html)

## 第十阶段 · 后来，我又想了想

2026-12-21 18:22（北京时间）[正式上线](docs/archive/records/2026-12-21-tenth.md)。沿用原账号、DeepSeek Flash 和手机应用。项目暂时停更，日常聊天、独处和共读照常运行。[维护与恢复](docs/HANDOVER.md)

这次最关心的是几天以后会发生什么。听见你纠正一句话，她能改口。你说今天很累，关于那个结局的不同看法可以等一等。等她自己又读到相关的片段，再遇到一首迟迟不肯收尾的曲子，才有理由把两件事联系起来。明确说停、撤回依据或换搭档，会改变她能拿来继续说的事。

- [计划书](docs/PHASE_10.md)和[验收报告](docs/PHASE_10_RESULTS.md)中保留了每一步的来源、做错的地方和[与最初愿景的距离](docs/PHASE_10_RESULTS.md#vision)。
- [匿名试读](harness/evaluation/tenth/blind.md)与[可重放的实验](harness/evaluation/tenth/README.md)分开记录了程序选择、模型原话和最终说法。三年指模拟时钟，几周相处后的默契与声音听感仍由搭档判断。
- [声音训练](docs/VOICE_R7.md)、[窗边动作](docs/WINDOW_ART.md)、[暂停与撤回](docs/AT_THE_WINDOW.md)、[发布和恢复](docs/HANDOVER.md)都有独立说明。

## 项目怎样运行

Giftia 是一个受《可塑性记忆》启发的个人 AI 陪伴项目。“汐”取潮水的起落，“音”是她逐渐形成的声音和看法。老搭档仍可叫她“艾拉”或“小艾”。改名沿用原来的账号和记忆，旧消息保留原文。剧情、插画和演示里的事不会自动成为她的经历。

- [人物内核](giftia/)使用 Python 与 SQLite 保存人物、寿命、记忆、关系、日程和作品。每个实例一位汐音、一位搭档，游客另有隔离范围。程序模拟可以观察的行为，无法证明主观意识。
- [对话服务](harness/)使用 DeepSeek Harness 调用聊天模型与工具。默认 DeepSeek Flash，可[换模型](docs/HANDOVER.md#model)。检索会结合关键词、上下文、语义向量等线索，引用和后续判断还需核对原始来源。[记忆如何工作](docs/EXPERIENCE.md) · [为什么改变做法](docs/LATER.md)
- [正式网页](harness/web/)与 [Android](android/README.md) 共享站点。支持服务端历史、文本 PDF 页码引用、计算与换算、搭档待办。聊天依赖上游模型。书房的模型写作逐篇授权，默认关闭。手机通知是否送达以设备为准。旧网页与 QQ 适配器保留作历史运行路径。

### 在本地看一次

从仓库根目录运行。以下命令用隔离数据，最后一条查看带来源的例子如何重放，详见[实验说明](harness/evaluation/tenth/README.md)。

```powershell
python tools/demo_life.py
python tools/selftest.py
python tools/retrieval_selftest.py
python harness/verify_later.py
python harness/tenth_evidence.py --help
```

`python run.py --mock` 会写入本机 `data/`，别让两个实例同时使用一份数据库。正式服务还需要独立的依赖、凭证和资源。[本地开发](docs/archive/guides/DEVELOPMENT.md) · [维护交接](docs/HANDOVER.md) · [历史资料](docs/archive/README.md)

原作与原作角色权利归相应权利人。外部参考、许可和平台信息按[当时的调研记录](docs/archive/reference/AI_COMPANION_REFERENCES.md)留存，复用前请重新核实。
