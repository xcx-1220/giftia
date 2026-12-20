"""Capability negotiation. No character state, stored credentials, or fallback between destinations."""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import os
import re
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Capabilities:
    wire: str
    tools: bool
    writing: bool
    concise: bool
    # This is the installed DSH plugin's transport id. It is not the upstream model/vendor.
    plugin: str = "deepseek-official"

    @property
    def direct(self):
        return self.wire == "chat"


def capabilities(model):
    mock = model.provider == "mock"
    wire = getattr(model, "wire", "auto")
    if mock:
        wire = "mock"
    elif wire == "auto":
        wire = "chat" if model.provider == "local" else "messages"
    if wire not in ("messages", "chat") and not mock:
        raise ValueError("Unexpected model wire")
    return Capabilities(
        wire, wire != "chat",
        not mock and getattr(model, "studio_writing", True) and (wire != "chat" or model.provider != "local"),
        model.name == "deepseek-flash" and not model.thinking and model.provider in ("mock", "deepseek"),
    )


def destination(model):
    """Validate the release target before looking up credentials. Only use an explicit loopback for local."""
    cap = capabilities(model)
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,120}", model.name) or model.thinking or cap.wire == "mock":
        raise ValueError("The release needs a named non-thinking model")
    base = model.base_url.rstrip("/")
    if not base.isascii() or re.search(r"[\s\\?#]", base):
        raise ValueError("Invalid gateway URL")
    uri = urlsplit(base)
    if (not uri.hostname or uri.username is not None or uri.password is not None or "%" in base
            or any(p in {".", ".."} for p in uri.path.split("/")) or uri.port == 0):
        raise ValueError("Invalid model host")
    if model.provider == "local":
        if not (cap.direct and uri.scheme == "http" and uri.hostname in {"127.0.0.1", "::1"}
                and uri.port and uri.path == "/v1"):
            raise ValueError("Local text mode needs an explicit loopback host, port and /v1")
        return base
    if model.provider == "deepseek" and base == "https://api.deepseek.com":
        return base if cap.direct else base + "/anthropic"
    if (model.provider == "openai-compatible" and uri.scheme == "https" and uri.path.endswith("/v1")
            and model.api_key_env != "DEEPSEEK_API_KEY"
            and re.fullmatch(r"[A-Z][A-Z0-9_]{0,79}_API_KEY", model.api_key_env)):
        return base if cap.direct else base.removesuffix("/v1")
    raise ValueError("Check the selected service, credential name and gateway protocol")


def history_route(model):
    return sha256("\n".join([model.provider, destination(model), capabilities(model).wire, model.name]).encode()).hexdigest()[:24]


def protect_history(model):
    """Operator confirmation binds to the exact alternate destination. No inherited access to real history."""
    destination(model)
    if model.provider == "openai-compatible" and getattr(model, "history_route", "") != history_route(model):
        raise PermissionError("为这个服务核对私聊使用范围后，才能设置 model.history_route = " + history_route(model))


def upstream(model):
    protect_history(model)
    endpoint = destination(model)
    # A local model never gets a cloud key, even when the user keeps the default api_key_env.
    if model.provider == "local":
        return endpoint, "local-only"
    key = os.environ.get(model.api_key_env, "").strip()
    if not key:
        raise RuntimeError("The configured model credential is missing")
    return endpoint, key


def bounded_context(model, context, text, blocks=()):
    """Budget initial text on both transports. Retain trusted instructions and whole user turns."""
    blocks = tuple(blocks or ())
    if any(not isinstance(b, dict) or b.get("type") != "text" or not isinstance(b.get("text"), str)
           for b in blocks):
        raise ValueError("Unsupported document block")
    history = list(context.get("history", ()))
    if any(not isinstance(row, dict) or not isinstance(row.get("content"), str) for row in history):
        raise ValueError("Invalid dialogue history")
    prefix = []
    if history and history[0].get("role") == "system" and history[0]["content"].startswith("时间线索："):
        prefix.append(history.pop(0))
    if any(row.get("role") not in ("user", "assistant") for row in history):
        raise ValueError("Unexpected history")
    lines = [context["system"], *(row["content"] for row in prefix)]
    lines.extend(context[k] for k in ("lastRound", "note") if context.get(k))
    base = len("\n\n".join(lines)) + len("\n\n".join([text, *(b["text"] for b in blocks)]))
    ceiling = getattr(model, "input_chars", 48000)
    if base > ceiling:
        raise ValueError("A complete request cannot fit this model")
    size = base + sum(len(row["content"]) for row in history)
    while size > ceiling and history:
        size -= len(history.pop(0)["content"])
        while history and history[0]["role"] == "assistant":
            size -= len(history.pop(0)["content"])
    return {**context, "history": prefix + history}


def text_messages(model, context, text, blocks=()):
    """Input for a non-tool adapter. A document is data, nested in the user message."""
    blocks = tuple(blocks or ())
    if context.get("tools"):
        raise ValueError("The text adapter cannot execute tools")
    history = bounded_context(model, context, text, blocks)["history"]
    note = context.get("note", "")
    # The trusted context builder can prepend a time hint. Match rolePrompt in the DSH adapter
    # without promoting user content, PDF blocks, tool messages or inline role labels.
    hints = [history[0]["content"]] if history and history[0]["role"] == "system" else []
    system = "\n\n".join([context["system"], *hints, *([note] if note else [])])
    messages = [{"role": "system", "content": system}]
    for row in history[len(hints):]:
        messages.append({"role": row["role"], "content": row["content"]})
    messages.append({"role": "user", "content": "\n\n".join([b["text"] for b in blocks] + [text])})
    return messages
