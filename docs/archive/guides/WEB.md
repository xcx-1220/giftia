# 网页、身份与推送

正式入口为 [giftia.icu](https://giftia.icu) 与同站点 Android TWA。本文依据 2026-11-18 发布记录及当前 `harness/` 实现。 [R2 切换](../records/2026-11-17-harness-r2.md) · [新版网页与真机结果](../records/2026-11-18-native-ui.md#正式发布)

## 请求和身份

应用网关受理登录、消息、附件和历史请求。网页任务持久化在 `web.db`，普通聊天由 Harness 会话调用模型与工具，Giftia 仍负责角色上下文和提交。PDF 问答走独立用途，页内容不会自动成为艾拉的共同经历。网页通过状态接口恢复待处理或已结束的请求。

正式搭档与访客各用独立凭据，发布清单保存凭据摘要。登录后使用 `__Host-isla_session`，带 Secure、HttpOnly、SameSite=Strict，当前有效期为七天。退出时撤销服务端会话。授权绑定到身份、艾拉实例及会话视图。旧网页的共享访客身份、口令和浏览器历史在 R2 时按可验证归属处理。 [正式配置](../../../harness/release_config.py) · [R2 身份与交接](../records/2026-11-17-harness-r2.md)

搭档登录后，在顶部选「口令」，输入当前口令和两次新口令。可使用点号、汉字等 16～128 个可见字符，首尾须无空格。修改完成后当前设备保持登录，其他搭档设备需用新口令重新登录。访客仍使用原有凭据。自定义口令以加盐验证值保存在 `web-sessions.db`，服务器恢复搭档凭据时用新令牌轮换发布清单，原自定义口令随之失效。

普通请求以 `requestId` 幂等，同视图下原文本和同一个附件复用已有请求。冲突返回 409。先确认原请求状态，再选择重试；已提交答复可沿现有回执恢复。待处理请求以及附件的有效性按服务端状态显示。

## 对外接口

| 方法 | 路径 | 契约 |
|---|---|---|
| POST | `/api/web/login`、`/api/web/logout` | 登录请求体 `{token}`，成功建立会话，退出撤销 |
| GET | `/api/web/state` | 获取当前角色、视图、任务与附件状态，未登录为 401 |
| GET | `/api/web/history?before=...` | 普通聊天的授权分页，需 `X-Conversation`，每页至多 40 条 |
| POST | `/api/web/turns` | `{requestId,text,attachmentId}`，携带 `X-Conversation`，受理返回 202 |
| POST | `/api/web/attachments` | PDF 字节、`X-File-Name` 和 `X-Conversation`，受理返回 202 |
| GET | `/api/web/attachments/{id}/pages/{page}` | 读取已授权的来源页，越权、过期或撤销为 404 |
| POST | `/api/web/{attachments或turns}/{id}/{cancel或retry}` | 当前视图内按任务状态取消或重试 |
| POST | `/api/web/attachments/{id}/delete` | 撤销附件以及依赖它的资料引用入口 |
| GET | `/api/health` | 公开源站入口健康与当前 Harness/profile，生成、交付和推送分别验收 |
| GET / POST | `/api/web/push/status`、`/api/web/push/subscribe` | 搭档读取公钥及登记浏览器订阅 |
| GET | `/api/push/last` | 搭档的 Service Worker 读取最近主动通知正文 |

正文读取和操作权限见 [网关](../../../harness/web_gateway.py)。旧网关协议保存在 [切换前网页说明](../2026-11-plans/WEB_PRE_HARNESS.md)。

## 历史、附件和离线

- 「历史」分页读取 Giftia 普通聊天。经核对归属的旧浏览器独有历史可在原设备单独查看，授权回执可接续。网页和 App 在另一台设备登录后的完整恢复由 W3 验收。 [历史投影](../../../harness/web_history.py) · [切流记录](../records/2026-11-17-harness-r2.md)
- 现有文本 PDF 支持最多 2 MiB、12 页、16,000 字符提取文本。可上传、取消、重试、选择和删除，点击引用页码查看来源，默认有效期 24 小时。已撤销附件的恢复保护与旧备份清理见 [运行维护](OPERATIONS.md) 及总计划 H2。 [提取器](../../../harness/pdf_pages.py) · [网页任务账本](../../../harness/web_state.py)
- 网页使用文本节点展示回复。`ella-shell-harness-v3` 仅缓存静态资源，离线可打开页面壳，恢复网络后可继续取得授权状态和已提交答复。Android 真机通过旧缓存升级和重连。 [Service Worker](../../../harness/web/sw.js) · [真机缓存验收](../records/2026-11-18-native-ui.md#正式发布)

## 主动通知

网页通知仅向搭档开放。浏览器登记当前设备订阅，Service Worker 收到 VAPID 空载荷后，用会话读取最近正文。维护与主动联系沿用 Giftia 的配额、安静时段和交付记账逻辑。正式配置和访客拒绝已有检查。两台设备的登记、撤销、补取去重和实际显示仍按 W1/G3 验收。 [运行维护](OPERATIONS.md) · [总计划](../../ROADMAP.md)

保留已有 VAPID 密钥。新环境通过受控配置保存 `VAPID_PRIVATE_KEY`、`VAPID_SUBJECT`、`PUSH_RELAY_URL` 和 `PUSH_RELAY_SECRET`。网页凭据按正式发布清单分配，设备验收分别记录中转接受、正文读取和实际显示。 [腾讯云操作](OPERATIONS.md) · [Android 维护](ANDROID.md)
