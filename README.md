# 汐音 · Giftia

[江安慢信 · 互通版 1.3](game/README.md)　·　[本机游戏入口](game/index.html)　·　[校园游戏与汐音服务的互通和回退说明](docs/CAMPUS_GAME.md)

[第十二阶段补验](docs/PHASE_12_FOLLOWUP.md) · 日常接话、表达分歧和暂停后换话题的修正，附轻汀连续朗读与两套全年模拟结果。

[和汐音聊天](https://giftia.icu/)　·　[安装到手机](android/README.md)　·　[窗边和房间](docs/AT_THE_WINDOW.md)　·　[文档目录](docs/README.md)　·　[运行与恢复](docs/HANDOVER.md)　·　[最新上线记录](docs/archive/records/2026-12-27-followup.md)

汐音（Xiyin，xī yīn）喜欢小说和淡茶。她会在独处时读书、写几小节旋律，也会把昨天改过的地方又改回去。你可以和她一起挑一稿，也可以只发一句「我回来了」。

<p>
  <a href="docs/samples/twelfth/desk-390.png"><img width="31%" src="docs/samples/twelfth/desk-390.png" alt="她的书桌和最近的问题"></a>
  <a href="docs/samples/twelfth/peek.png"><img width="31%" src="docs/samples/twelfth/peek.png" alt="独立翻页和顺读各自留在原处"></a>
  <a href="docs/samples/twelfth/note-melody.png"><img width="31%" src="docs/samples/twelfth/note-melody.png" alt="从问题到一段小曲"></a>
</p>

*图中是演示书房。你们的书架、稿件和纪念角从自己的经历开始。原汐音 Android 1.0.2 联网后随站点更新，保留原来的账号、聊天和设备偏好。*

## 第十二阶段 · 没什么特别的一天

「我分三条讲。」她可以让你把后两条发完。「现在有空，随便聊一会。」她不急着把搁下来的事又端出来。你只是想给她看看一颗星星形的白萝卜，也可以让这件事停在最后一口汤里。

她会好奇一本书的结尾。你逐本允许后，她可以翻到后面再回去找线索。顺读、你的书签、一起聊过的地方分别保存。也许她还会把一个小问题带到一段新旋律里。你喜欢第一稿，她留了第二稿，两个答案都可以保留。

| 想做的事 | 从哪里开始 |
| --- | --- |
| 只想聊一会儿 | 直接发消息。想安静一点，打开「更多设置 → 安静陪伴」。朗读和收音都会停下。 |
| 看她最近在忙什么 | 从「更多设置 → 汐音的房间」进书桌，点笔记本下的便笺，看她如何把[一段小曲变成织纹](docs/INTERESTS.md)。 |
| 读到同一页 | 点「一起读 → 汐音的书房 → ＋ 放入新材料」。只放有权分享的文字。你的书签、她的进度和上次一起聊到的地方分别保留。 |
| 改稿、留一件纪念 | 在小曲、织纹或数织里点「一起试试」。她有想摆的稿子，你也选中同一份后，才会出现在[纪念角](docs/AT_THE_WINDOW.md#在她的房间里)。可以随时收起。 |
| 听新声音或关闭朗读 | 点头像，打开「声音与表情 → 语音朗读」，选「汐音 · 轻汀」试听。潮声仍是默认声线，原来的关闭选择继续生效。 |

[听轻汀](docs/samples/xiyin-qingting.wav) · [听晚汐](docs/samples/xiyin-wanxi.wav) · [听她接话](docs/samples/xiyin-wanxi-context.wav) · [听打断后的接续](docs/samples/xiyin-wanxi-interrupted.wav) · [对照浅夏](docs/samples/xiyin-qianxia.wav) · [对照潮声](docs/samples/xiyin-voice.wav)

书房、窗边与共同作品只向搭档开放。游客有独立的对话范围，可以阅读公开短篇。使用房间无需开启麦克风。退出共读、暂停探索、停用声音和撤回作品的操作见[图解](docs/AT_THE_WINDOW.md)。

## 这次做到了哪里

[计划书](docs/PHASE_12.md) · [十一项愿景的验收与局限](docs/PHASE_12_RESULTS.md#vision) · [匿名试读](harness/evaluation/twelfth/blind.md) · [复现实验](harness/evaluation/twelfth/README.md) · [第九版声音](docs/VOICE_R9.md)

九份模拟生活各走过 360 天。遮住听曲习惯后，日常新题的 54 组中仍有 30 组无法唯一辨认。训练和复核使用原创材料与虚构身份。真实长期相处、手机听感和耗电仍待体验。

## 项目怎样运行

Giftia 是一个受《可塑性记忆》启发的个人 AI 陪伴项目。“汐”取潮水的起落，“音”是她逐渐形成的声音和看法。老搭档仍可叫她“艾拉”或“小艾”。改名沿用原来的账号和记忆，旧消息保留原文。剧情、插画和演示里的事不会自动成为她的经历。

- [人物内核](giftia/)使用 Python 与 SQLite 保存人物、寿命、记忆、关系、日程和作品。每个实例一位汐音、一位搭档，游客另有隔离范围。程序模拟可以观察的行为，无法证明主观意识。
- [对话服务](harness/README.md)使用 DeepSeek Harness 调用聊天模型与工具。默认 DeepSeek Flash，可[换模型](docs/HANDOVER.md#model)。检索会结合关键词、上下文、语义向量等线索，引用和后续判断还需核对原始来源。[记忆如何工作](docs/EXPERIENCE.md) · [为什么改变做法](docs/LATER.md)
- [正式网页](harness/web/)与 [Android](android/README.md) 共享站点。支持服务端历史、文本 PDF 页码引用、计算与换算、搭档待办。聊天依赖上游模型。书房的模型写作逐篇授权，默认关闭。手机通知是否送达以设备为准。旧网页与 QQ 适配器保留作历史运行路径。

### 在本地看一次

在仓库根目录打开 PowerShell。下面的测试用临时数据和预写对话，不需要登录正式站。依赖与完整步骤见[服务开发入口](harness/README.md)。

```powershell
$env:PYTHONPATH = "$PWD;$PWD/harness"
python tools/demo_life.py
python tools/selftest.py
python tools/retrieval_selftest.py
python -m unittest harness.verify_ordinary harness.verify_familiarity harness.verify_studio_12
```

`python run.py --mock` 会写入本机 `data/`，别让两个实例同时使用一份数据库。正式服务还需要独立的依赖、凭证和资源。[本地开发](docs/archive/guides/DEVELOPMENT.md) · [维护交接](docs/HANDOVER.md) · [历史资料](docs/archive/README.md)

原作与原作角色权利归相应权利人。外部参考、许可和平台信息按[当时的调研记录](docs/archive/reference/AI_COMPANION_REFERENCES.md)留存，复用前请重新核实。
