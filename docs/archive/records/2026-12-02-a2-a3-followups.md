# A2 续聊入口与 A3 记忆出处隔离验收

2026-12-02（Asia/Shanghai）。隔离候选沿用 Harness 0.2.2-rc.3、isla-test、艾拉 bundle 0.2.0 与应用网关 PDF。主验收开启 C2 和 C3，以核对带来源类型的原话及明确关闭事项。网页缓存升级到 v5。Edge 和隔离 HTTPS 验收通过，生产候选待发布。 [路线图](../../ROADMAP.md)

## 实现

- **A2 续聊入口。** 服务端从当前搭档的开放事项与当前会话待查看的工具、附件结果中选最多两条，两类同时存在时各取一条。普通回复及记忆工具的内部回执不会产生待看条目。提醒用 24 小时窗口，原聊天按既有历史规则保留。打开结果后写入按会话隔离的确认回执，其他同账户会话下次刷新时移除这条提醒。
- **A2 原话定位。** 用获准的原消息 ID 定位历史片段，并复用历史的实例、归属、绑定、水位线与撤回检查。关闭、撤回或有效期结束的事项退出列表。点击入口不发送新消息，也不修改输入草稿。
- **A3 记忆出处。** 普通网页聊天每轮可向模型提供最多四条当前搭档视角下清晰可见的记忆编号。只保留模型在该轮实际使用的合法编号，原始标记不进入保存的聊天正文。出处只读，打开时重新校验消息、记忆及证据可见性，呈现角色、时间、来源类型和最多三条原话短摘录。缺原话的旧条目显示来源未确认。PDF 页码仍走附件来源。
- **状态与撤回。** 旧偏好被更正、记忆合并、遗忘和撤回都让客户端核对历史版本并关闭过时的出处。后台事件或来源授权变化后，下一次读取以服务端当前状态为准。

## 实际验收

| 用例 | 结果 |
|---|---|
| 真实 Harness 回环 | 合成搭档记下未完事项和有原话的事实。模拟模型实际收到引用编号，合法编号生成出处，越界编号被丢弃。保留 10 次模拟模型请求，付费调用为 0。 |
| Edge 360 像素 | 点击续聊跳到实际原话。出处面板显示原消息和来源类型，再从面板跳回原对话。PDF 结果可打开第 2 页。切到访客无法读取搭档事项，视口无横向溢出。 |
| 双会话确认和重启 | 两个独立 Edge 浏览器上下文用同一合成身份登录，一边打开 PDF 结果后，另一边的待看入口消失。服务重启后确认仍有效，打开入口和来源没有产生模型调用。 |
| 完成、遗忘、撤回与过期 | 完成后未完事项退出。遗忘确认回复仍可见，旧出处和历史定位失效。删除 PDF 后待看入口和确认端点均失效。前任身份与新搭档之间不可互读。独立夹具快进 15 天确认事项到期，撤回原话也会移除续聊。 |
| 正式形态 HTTPS | 在本机 TLS 和隔离认证上复验三种身份、旧回执、重启及普通聊天。网页 v3 到 v5 缓存升级、离线壳和联网恢复通过，缓存 API 响应数为 0。 |

验收中修正了遗忘轮用户消息刚好位于历史截断点时，网页把本轮确认答复也过滤掉的问题。复测确认答复可见，旧历史与出处仍然失效。另修正了旧记忆夹具的引用排序假设、Edge 探针的尾部分号，以及缓存探针等待整页 load 的超时问题。Android ADB 本轮未发现设备，签名 TWA 新功能验收留到有真机时执行。C4 仍需真实模型核对引用是否确实支持答复中的事实，并评估人物体验。

## 复现和证据

证据根目录为 `harness/.stage1/a2-a3-validation/`。主夹具 `b8056be43b/` 保存实际模拟请求、API 状态、SQLite、`browser-result.txt`、`phone-followups.png` 和 `phone-memory-source.png`。含旧记忆的新夹具起始回归见 `fresh-citations.txt`，其余定向证据见 `acceptance-forget.txt`、`expiry-retraction.txt`、`https.txt`、`cache-retry.txt` 和 `android-devices.txt`。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD;$PWD\harness"
$env:Path = "$PWD\harness\.stage1\toolchain\node-v24.11.1-win-x64;$env:Path"
$evidence = 'harness/.stage1/a2-a3-validation'
$openssl = 'C:/Program Files/Git/usr/bin/openssl.exe'
python harness/verify_followups.py --root $evidence --browser
python harness/verify_r2_release.py --openssl $openssl --root "$evidence/https" --gateway-port 18165 --model-port 18166
python harness/verify_r2_cache.py --openssl $openssl --previous-web 'harness/.stage1/a1-validation/previous-web'
python tools/quality_selftest.py -v
```
