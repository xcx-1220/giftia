# DeepSeek Flash 私聊风格调整

2026-12-03（Asia/Shanghai）。基于 Harness 0.2.2-rc.3、`isla-test`、艾拉 bundle 0.2.0 和已上线的 B 方向人物。Flash 非思考私聊先按这一轮的意思选择一条说话提示。倾诉回应具体处境，被夸表达当下感受，重逢和旧事按可见依据接续。明确纠正后沿用用户说法。默认直接说内容，让用户自己决定是否继续。

- [鱼八股拦截](https://github.com/ericenyan/dsh-yubagu) 提供套话和疑似句式的检查思路。离线评测记录命中规则编号，供人结合上下文判断。
- [人味插件](https://github.com/MX3a48c5/dsh-fish-tone) 的语言节奏与角色风格分层用于区分回复的长短和艾拉原有性格。
- [Humanizer-zh](https://github.com/op7418/Humanizer-zh) 的保真原则用于核对事实、确定程度和说话来源。沿用艾拉项目自己的角色样本。

普通 Flash 私聊的采样温度上限为 0.95，思考模式、模型、输出限制和 PDF 的采样沿用现有配置。对少数明确的不要追问、分享完成、猜想和单独道别场景，保存前去掉多余尾句。含工具事件、引用、链接或代码等结构的答复沿用原有交付链路。风格调整自身新增模型请求为 0。若需要关闭这批调整，在 `persona.local.toml` 顶层设置 `flash_chat_style = false`。

## 真实模型与定向复测

使用 C4 同一份 12 类场景和两次旧基线回复。第一轮只调本轮提示，使用温度 1.15，完成 24 次。部分回复仍在告别后要求报到、把偏好说成亲历，或在调侃后追问。调整提示并把普通 Flash 私聊采样上限设为 0.95 后，定向复测完成、调侃、偏好、更正、猜书与告别 6 类。

合计 30 次真实请求，全部完成，失败与重试均为 0。未命中缓存输入 14,017 token，命中缓存输入 45,696 token，输出 1,090 token。使用合成数据。定向复测仍有多余尾问，随后用同一批实际输出离线复验尾句处理。事实来源和表达自然度继续由 R3 的正常交流观察验证。

定向 6 条的首字中位数为 882 ms，整轮中位数为 910 ms。最终离线复放把 4 个显式问号减为 1 个，独立道别只留下自然的道别句。偏好题明确承认没尝过。调侃书名的样本仍有无依据的封底描写，保留为后续观察问题。

基础自测 320 项、质量自测 29 项通过。最终隔离回归通过 12 次模拟模型请求，核对了 Edge 的续聊与记忆出处、PDF 第 2 页、授权变化、重启，以及普通尾句处理和工具回执的差别。实际请求显示私聊温度为 0.95，PDF 温度为 1.15。

## 复现与证据

本机目录 `harness/.stage1/flash-style-20261203/` 保留两版回复、实际模型输入、`usage.db`、`targeted-final-replay.jsonl` 和浏览器回归记录。正式聊天未参与评测。真实对照复现需要新批次额度。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONPATH = "$PWD;$PWD\harness"
$env:Path = "$PWD\harness\.stage1\toolchain\node-v24.11.1-win-x64;$env:Path"
$root = 'harness/.stage1/flash-style-20261203'
python tools/quality_selftest.py
python harness/verify_followups.py --root "$root/production-candidate" --browser
```

## 正式发布

代码版本为 `796cde4baa2e648250f392f2c6d73fc6becb2496`，归档 SHA-256 为 `c8496b3c10047c397bee3973b486dd023a053b6bbe10560934e32cbfbec097cd`。按 [R3 发布流程](2026-12-02-r3-release.md#复现与回退) 上线，暂存目录为 `/opt/giftia-harness/r3-796cde4baa2e`，回退检查点为 `/opt/giftia/data/releases/harness-r3-_i1dpgg7`。

上线前无活动任务，四份 SQLite 一致性备份通过校验。Tunnel 进程延续，服务重启计数为 0。公网健康探针、访客登录和历史通过，匿名访问受限。生产源码哈希及已加载的私聊和 PDF 采样配置通过，在生产验收中调用模型 0 次。证据为本机证据目录内的 `production.txt`、`production-style.txt`、`production-public.txt`。继续记录 R3 正常使用的自然度、事实出处和多余追问。
