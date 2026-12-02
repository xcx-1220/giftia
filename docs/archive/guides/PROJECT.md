# 项目说明

核心机制以 2026-11-04 的 [运行基线](../records/2026-11-04-baseline.md) 为参考，正式拓扑以 2026-11-18 的 [切换](../records/2026-11-17-harness-r2.md) 和 [新版发布](../records/2026-11-18-native-ui.md#正式发布) 为准。后续事项见 [总计划](../../ROADMAP.md)。

## 定位与运行方式

Giftia 将艾拉的寿命、记忆和关系做成持久机制。它面向个人长期文字交流，一个进程只有一个实例和一个搭档；访客与群聊拥有隔离的记忆视角，不是独立角色租户。

Giftia 用 Python 和 SQLite 管理角色及持久状态，正式聊天使用 DeepSeek Harness 的会话和工具循环。`giftia-harness.service` 启动回环网关，网页无需前端构建，Android TWA 加载同一网站。原 QQ 网关作为历史运行路径和切换回退资产保留。

```mermaid
flowchart LR
  U[网页 / PWA / 安卓 TWA] --> C[Cloudflare HTTPS 与 Tunnel]
  C --> W[应用网关 127.0.0.1:8111]
  W --> Q[网页任务账本和 PDF]
  Q --> H[DSH 会话和工具]
  H --> B[艾拉插件与 Giftia 角色服务]
  B <--> D[(SQLite)]
  H <--> L[DeepSeek API]
  B --> M[维护线程：网络 / 纯计算]
  M --> B
  B --> P[Cloudflare 推送中转]
  P --> N[浏览器推送服务]
```

网页网关负责身份、视图绑定、请求恢复和附件访问。角色服务按轮读取和提交可变角色状态。维护线程接收数据快照，结果按来源、实例和版本校验后提交。Harness 会话记录支持推理和运行恢复，Giftia 数据库保存角色机制与长期记忆。

## 一轮对话

身份与场景 → 记忆视角与称呼 → 到期检查 → 关系/心情 → 近期原话与长期召回 → 人格、状态及来源提示 → 模型与工具 → 消息落库与交付 → 引用强化与维护调度。

默认原话窗口为最近 36 小时，受 40 条、9000 字符限制；每积累 6 条消息触发整理条件。默认启用后台维护与 Conversation 状态。这些是配置与实现能力；生产数据中是否产生预期来源和状态，需要独立核验，不能只靠开关推断。

## 核心机制与契约

| 机制 | 当前行为与边界 |
|---|---|
| 寿命 | 默认 81920 小时，激活时写入数据库；修改默认配置不改变本任寿命。虚拟时钟可用于隔离演示 |
| 长期记忆 | 模型提取摘要和层级；中文单字/二元组 BM25 结合重要性、保留率、层级排序；弱检索可触发查询改写 |
| 分层遗忘 | clear/hazy/blurred/fading/terminal 五阶段收紧召回与模糊；模糊发生在送入模型前，原始正文保留；core 层模糊系数为 0，仍受注入数量与长度预算限制 |
| 召回强化 | `R=exp(-Δt/S)`，`S=720h×(strength+recall_count)`；仅检索到不强化，回复满足字面引用判据才强化；同义转述可能漏判 |
| 置信度 | 注入时区分可确信、需含糊、仅隐约联想；不能借提示补回被模糊的细节 |
| 关系 | 日常互动和记忆奖励有每日上限，升级同时要求亲密度与认识天数；访客不能刷搭档关系 |
| 心情 | 寿命压力、用户语气和按日期确定的漂移共同影响；规则识别有局限，不保证理解所有否定或复杂情绪 |
| 纪念日与关注 | 根据真实日期、关系和记忆中的事件触发；已结束事项应退出活跃关注，具体缺口见路线图 |
| 梦 | 私有记忆模糊后重组；不作为真实经历或可检索事实记忆 |
| 主动联系 | 原因包括终端服务迫近、大日子、回访、心情、纪念日、梦与久未联系；网页仅发给搭档，受额度、间隔和安静时段限制 |
| 回收 | 搭档视角回忆录、运维封存、实例换代；称呼与关系重置。到期检查由下一条搭档消息触发，尚非独立定时回收 |
| 工具 | `remember/search/forget` 服从身份与视角；默认最多 3 轮工具循环、每轮对话最多 2 次主动写入，最后一轮撤去工具以保证回答 |

## 数据视角

| 场景 | 可读取的记忆范围 |
|---|---|
| 搭档私聊 | 搭档私有、其 person 分区及可见群记录 |
| 群聊 | 对应群公开内容，人物印象再按在场范围过滤 |
| 他人私聊 / 网页访客 | 自己的 person 分区；不读取搭档私有内容 |

数据库查询与工具权限承担隔离，提示词只是表达约束。旁听群消息可以落库和随后整理；“不触发时零模型调用”只指当次旁听路径。搭档日记不进入角色提示。全范围封存是运维资产，不能当普通用户可见的回忆录提供。

## 源码地图

| 入口 / 模块 | 职责 |
|---|---|
| [`run.py`](../../../run.py)、[`cli.py`](../../../giftia/cli.py) | CLI、管理指令与离线入口 |
| [`serve_release.py`](../../../harness/serve_release.py)、[`web_gateway.py`](../../../harness/web_gateway.py) | 正式网页入口、认证、请求、历史与 PDF |
| [`isla-bundle`](../../../harness/isla-bundle)、[`role_service.py`](../../../harness/role_service.py) | 艾拉 Cordis 插件、按轮角色上下文和幂等提交 |
| [`qq_official.py`](../../../adapters/qq_official.py) | 历史网关、QQ 事件、聚批与发送确认 |
| [`brain.py`](../../../giftia/brain.py) | 角色编排、身份、上下文、提示、工具和维护调度 |
| [`config.py`](../../../giftia/config.py)、[`config/`](../../../config) | 默认值、TOML、个人覆盖、环境变量 |
| [`persona.py`](../../../giftia/persona.py)、[`llm.py`](../../../giftia/llm.py) | 系统提示拼接、模型 HTTP、结构化任务、工具协议与 Mock |
| [`store.py`](../../../giftia/store.py)、[`memory.py`](../../../giftia/memory.py) | WAL、迁移、事务、消息、检索、整理、模糊与合并 |
| [`conversation.py`](../../../giftia/conversation.py)、[`maintenance.py`](../../../giftia/maintenance.py) | 有来源的对话状态；持久维护队列、重试和过期校验 |
| [`lifespan.py`](../../../giftia/lifespan.py)、[`clock.py`](../../../giftia/clock.py)、[`recycle.py`](../../../giftia/recycle.py) | 寿命、虚拟时间、回收与换代 |
| [`bond.py`](../../../giftia/bond.py)、[`mood.py`](../../../giftia/mood.py) | 关系与心情 |
| [`occasions.py`](../../../giftia/occasions.py)、[`dream.py`](../../../giftia/dream.py)、[`outreach.py`](../../../giftia/outreach.py) | 日期、梦、主动联系 |
| [`agent_tools.py`](../../../giftia/agent_tools.py)、[`trigger.py`](../../../giftia/trigger.py) | 记忆工具权限；QQ 开口与限流决策 |
| [`webgate.py`](../../../giftia/webgate.py)、[`requests.py`](../../../giftia/requests.py) | 旧网关和旧回执，供交接与回退 |
| [`push.py`](../../../giftia/push.py)、[`ws.py`](../../../giftia/ws.py) | Web Push/VAPID、WebSocket 协议 |
| [`harness/web/`](../../../harness/web)、[`web/`](../../../web)、[`deploy/`](../../../deploy)、[`tools/`](../../../tools) | 正式网页壳、共享 PWA 资源与旧网页、部署备份与推送 Worker、自测和评测工具 |

## 数据与配置

`data/giftia.db` 保存消息、记忆、关系、实例元数据、梦、日记、来源注解和维护任务。`data/回收日志/` 和 `data/封存/` 保存历史产物，`backups/` 为数据库热备，`releases/` 为发布快照。推送订阅和最近推送另存 JSON。网页任务、附件与撤销账本、Harness profile 和会话日志保存在独立运行目录。普通聊天按授权读取服务端历史，旧浏览器独有历史留在原设备。 [网页](WEB.md) · [备份与恢复](OPERATIONS.md)

`config/persona.toml` 是本地人物默认值，`settings.toml` 是行为参数；同名 `.local.toml` 合并覆盖对应键。`.env` 提供凭据，已存在的环境变量优先。Git 不保存 `data/`、`.env` 或个人覆盖，部署与迁移需另行处理。

当前“角色设定”“本任激活时间”“与当前搭档的共同经历”是不同来源，解释原则见[人物约定](CHARACTER.md)。
