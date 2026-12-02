# Giftia · 一个会遗忘的陪伴型对话内核

以《可塑性记忆》为灵感的个人陪伴项目，角色为艾拉。寿命、记忆、遗忘、关系成长、梦、主动联系和回收换代由程序与数据库实现。

Giftia 用 Python 和 SQLite 管理人物与记忆，DeepSeek Harness 运行正式聊天与工具。原生 HTML/CSS/JavaScript 网页和 Android TWA 共用同一入口。每个运行实例有一个艾拉和一个搭档，访客拥有独立记忆分区。

## 从这里开始

| 想了解什么 | 文档 |
|---|---|
| 接下来做什么、先后顺序和验收标准 | [艾拉后续总计划](docs/ROADMAP.md) |
| 项目说明、维护指南、验收记录与历史资料 | [文档归档](docs/archive/README.md) |

## 当前状态

最近留档的正式发布核对为 **2026-11-18**。 [正式切换](docs/archive/records/2026-11-17-harness-r2.md) · [新版 UI 与待办](docs/archive/records/2026-11-18-native-ui.md#正式发布)

- [giftia.icu](https://giftia.icu) 和现有安卓 App 由 `giftia-harness.service` 提供，QQ 适配器保留为历史运行路径与回退资产。
- 正式网页支持服务端普通历史、文本 PDF 页码引用、计算与换算，以及面向搭档的 DSH 原生待办。
- B 人物方向已有候选、样本和评测工具。表现、事实来源和关系深度的完整验收见总计划。

## 本地体验

以下是项目根目录的 Python 内核演示和自测。正式 Harness 链路的依赖与环境见 [开发与使用](docs/archive/guides/DEVELOPMENT.md) 及 [阶段 1 验收](docs/archive/records/2026-11-16-harness-stage1.md)。

```powershell
python tools/demo_life.py
python tools/selftest.py
python run.py --mock
```

演示与自测使用隔离数据；`run.py --mock` 则会使用并更新项目本地 `data/`。正式服务运行时不要再启动指向同一数据库的第二个实例。真实模型、网页启动和配置方式见[开发与使用](docs/archive/guides/DEVELOPMENT.md)。

## 项目边界

记忆主要依赖词面检索和弱检索改写。旧浏览器独有的历史留在原设备，普通服务端历史按授权分页。推送送达以设备显示为最终核对，每日热备是同机的 Giftia 数据库副本。 [网页与推送](docs/archive/guides/WEB.md) · [总计划](docs/ROADMAP.md)

角色与原作设定属于原权利人，本仓库是个人同人项目。外部项目调研与引用见[参考资料](docs/archive/reference/AI_COMPANION_REFERENCES.md)；其中日期、许可和平台信息是历史记录，实际采用前需重新核实。

旧 README、历次方案、实验与审查报告完整保存在[历史归档](docs/archive/README.md)。
