# 艾拉切换到 gemini-4-hydrogen

2026-12-05（Asia/Shanghai）。本地和正式站切换至用户提供的模型 ID `gemini-4-hydrogen`。Python 端通过 OpenAI 兼容 `/v1/chat/completions` 处理本地聊天及记忆整理。正式网页继续使用 Harness `0.2.2-rc.3`、`isla-test` 和艾拉 bundle `0.2.0`，通过同一供应商的 Anthropic 兼容 `/v1/messages` 调用。有效温度为 `0.95`，回复上限为 `900` token。

## 验收

- 模型目录包含指定 ID。两种协议的直接合成标记测试通过。正式服务器切换前也从云端验证了两个接口。
- 本地配置生效后，标准 Python 客户端返回合成标记。结构化记忆整理保留了合成原话的消息编号。
- 隔离 Harness 的搭档普通消息、计算工具实际调用及结果回传、两页 PDF 的正文和页码、访客聊天和附件隔离通过。计算结果为 `51.06`，PDF 两页的标记分别为 `ORBIT-41` 和 `LANTERN-72`。
- 发布后正式服务在线，公开健康和静态资源校验通过。模型切换验收使用合成内容。日常语气与长期记忆质量继续按 R3 观察。

## 版本、配置与回退

兼容代码提交为 `b67eda8415bcf3dfcb5a9b630d99b0c389879982`，已推送至 `codex/web-DSH更新`。本地及服务器的个性覆盖放在各自的 `config/settings.local.toml`。密钥从受保护的 `.env` 加载。提交及发布归档只包含代码和文档。

服务器代码检查点为 `/opt/giftia/data/releases/harness-r3-gmgz7j7l`，旧模型配置检查点为 `/opt/giftia/data/releases/harness-r3-5d1t5dry`。用后一处回到原 DeepSeek Flash 时，继续使用当前聊天、附件和会话数据。

```bash
stage=/opt/giftia-harness/r3-b67eda8415bc
sudo -n env PYTHONPATH="$stage/harness:/opt/giftia-harness/python:$stage" \
  PYTHONDONTWRITEBYTECODE=1 /usr/bin/python3 -P "$stage/harness/switch_model.py" \
  --restore /opt/giftia/data/releases/harness-r3-5d1t5dry
```

本机旧配置保存在受保护的 `harness/.stage1/model-switch-20261205/local-before-20261205-165148-794714/`。同一证据目录包含 `connectivity.txt`、`candidate-harness.txt`、`local-applied.txt`、`local-memory.txt`、`production-code.txt`、`production-model.txt` 和 `production-effective.txt`。
