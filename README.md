# Giftia · 汐音

**第九阶段 · 一起度过普通的日子**　打开「一起读 → 汐音的书房 → 汐音的小项目」，等她做出第一稿，就能听一段小曲、对比织纹或试着解一道数织。想安静一会儿，点「更多设置 → 安静陪伴」。新声线「轻澜」可在「声音与表情」里试听。[窗边](docs/samples/ninth/room-390.png) · [试听轻澜](docs/samples/xiyin-qinglan.wav) · [五份存档的一年](docs/PHASE_9_RESULTS.md) · [匿名试读](harness/evaluation/ninth/blind.md)

汐音（Xiyin，xī yīn）是一位喜欢小说和淡茶的 AI 伙伴。这个项目最初受《可塑性记忆》启发。寿命、记忆、遗忘、关系成长、梦、主动联系和回收换代由程序与数据库实现。

Giftia 用 Python 和 SQLite 管理人物与记忆，DeepSeek Harness 运行正式聊天与工具。原生 HTML/CSS/JavaScript 网页和 Android TWA 共用同一入口。每个运行实例有一位汐音和一位搭档，访客拥有独立记忆分区。

“汐”取潮水的起落，“音”是她逐渐形成的声音和看法。老搭档仍可以叫她“艾拉”或“小艾”。改名沿用原来的账号和记忆，旧消息保留原文。她的经历由日常记录和实际相处决定，动画剧情与插画场景都不会成为她的亲身往事。

## 从这里开始

| 想了解什么 | 文档 |
|---|---|
| 汐音怎么接住情绪、记住相处习惯、查找回忆 | [人物与记忆检索架构、示例和本地验收](docs/INNER_LIFE.md) |
| 她怎样形成愿望、发展关系和安排日常 | [长期演进计划](docs/ISLA_EVOLUTION.md) · [心理与关系](docs/PSYCHE.md) · [日常生活](docs/DAILY_LIFE.md) · [书房与选稿](docs/GROWTH.md) · [个人项目与接力](docs/PROJECTS.md) · [小曲、织纹和数织](docs/HOBBIES.md) |
| 不同说法为什么能想起同一件事 | [记忆、句向量与成长](docs/EXPERIENCE.md) |
| 如何听她说话、一起读书、改变网页外观 | [语音与表情](docs/PRESENCE.md) · [试听](docs/samples/xiyin-voice.wav) · [界面设计](docs/DESIGN.md) |
| 如何安装新版安卓应用、保留旧版和签名升级 | [汐音 Android 1.0.2 安装记录与构建说明](android/README.md) |
| 离最初愿景还有多远 | [十一项愿景对照](docs/PHASE_9_RESULTS.md#vision) · [九十天模拟、失败用例与真实体验清单](docs/LONG_TERM.md) |
| 接下来做什么、先后顺序和验收标准 | [第九阶段计划书](docs/PHASE_9.md) · [汐音后续总计划](docs/ROADMAP.md) |
| 项目说明、维护指南、验收记录与历史资料 | [文档归档](docs/archive/README.md) |

## 当前状态

**第九阶段已于北京时间 2026-12-21 14:37 [上线](docs/archive/records/2026-12-21-ninth.md)。** 沿用 DeepSeek Flash、原账号和 Android 1.0.2。潮声仍为默认，轻澜可单独试听。书房模型写作仍需逐篇授权。[九项交付](docs/PHASE_9_RESULTS.md#delivery)包括日常接话、迟来的反馈、独处练习、[声音](docs/VOICE_R6.md)和[动作](docs/DESIGN.md)。[同起点实验](harness/evaluation/ninth/README.md)保留失败和缺失项。在线聊天需要上游模型可用。

还没等到她的第一稿，可以先下载[离线作品册](docs/samples/ninth/album.html)，用浏览器打开。里面有五份虚构存档实际产生的 217 份稿件，可以试听、比较和填格，不会改动你的书房。[预览](docs/samples/ninth/album-desktop.png)

- [第八阶段](docs/archive/records/2026-12-21-eighth.md)引入个人项目、接句、安静陪伴和汐语。[对照实验](docs/PHASE_8_RESULTS.md)保留了上一轮五种经历的结果。另见[第七阶段](docs/archive/records/2026-12-21-seventh.md)、[声音训练](docs/VOICE.md)和[按住说话](docs/PRESENCE.md)。
- [首次以汐音的名字上线](docs/archive/records/2026-12-20-xiyin.md)后，[声音与陪伴更新](docs/archive/records/2026-12-20-companion.md)增加了连贯语音、当轮语气判断、陪伴反馈、记忆核对和七篇故事的页边记。可对照试听[汐音 · 潮声](docs/samples/xiyin-voice.wav)和[旧声线](docs/samples/isla-soft.wav)，或查看[汐音独立安装包说明](android/README.md)。
- [giftia.icu](https://giftia.icu) 和现有安卓 App 由 `giftia-harness.service` 提供，QQ 适配器保留为历史运行路径与回退资产。
- 正式网页支持服务端普通历史、文本 PDF 页码引用、计算与换算，以及面向搭档的 DSH 原生待办。
- [桌面界面](docs/samples/xiyin-desktop.png)和[手机宽度界面](docs/samples/xiyin-mobile.png)使用合成对话展示。[人物设定](config/persona.toml)保留相处中的成长，旧称不改变原有关系。

## 本地体验

以下是项目根目录的 Python 内核演示和自测。正式 Harness 链路的依赖与环境见 [开发与使用](docs/archive/guides/DEVELOPMENT.md) 及 [阶段 1 验收](docs/archive/records/2026-11-16-harness-stage1.md)。

```powershell
python tools/demo_life.py
python tools/selftest.py
python harness/verify_inner_life.py
python tools/retrieval_selftest.py
python run.py --mock
```

演示与自测使用隔离数据；`run.py --mock` 则会使用并更新项目本地 `data/`。正式服务运行时不要再启动指向同一数据库的第二个实例。真实模型、网页启动和配置方式见[开发与使用](docs/archive/guides/DEVELOPMENT.md)。

## 项目边界

记忆检索结合关键词、上文、常用近义词和可选的模型改写。陌生的同义表达仍可能漏掉。旧浏览器独有的历史留在原设备，普通服务端历史按授权分页。推送送达以设备显示为最终核对，每日热备是同机的 Giftia 数据库副本。 [网页与推送](docs/archive/guides/WEB.md) · [总计划](docs/ROADMAP.md)

角色与原作设定属于原权利人，本仓库是个人同人项目。外部项目调研与引用见[参考资料](docs/archive/reference/AI_COMPANION_REFERENCES.md)；其中日期、许可和平台信息是历史记录，实际采用前需重新核实。

旧 README、历次方案、实验与审查报告完整保存在[历史归档](docs/archive/README.md)。
