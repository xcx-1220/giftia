"""Install a verified model override without recording the credential in the command line."""

import argparse
from contextlib import closing
from dataclasses import replace as with_fields
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tomllib
from urllib.parse import urlsplit

from giftia.config import ModelConfig
from giftia.inference import capabilities, destination, history_route, protect_history
from release_config import WebRelease, messages_base_url

ENV_NAME = "GIFTIA_GATEWAY_API_KEY"


def handoff_payload(path):
    entries = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            entries[name.strip()] = value.strip().strip("'\x22")
    return {field: next(value for name, value in entries.items() if name.endswith(suffix))
            for field, suffix in (("model", "_MODEL"), ("base_url", "_BASE_URL"), ("key", "_API_KEY"))}


def target(payload):
    """Build a proposed route without reading credentials or contacting an endpoint."""
    if not isinstance(payload, dict) or any(not isinstance(payload.get(k, ""), str) for k in
            ("provider", "model", "base_url", "wire", "history_route")):
        raise ValueError("Invalid model description")
    provider = payload.get("provider", "openai-compatible")
    deepseek = provider == "deepseek"
    base = payload.get("base_url", "https://api.deepseek.com" if deepseek else "").rstrip("/")
    if not deepseek and not base.endswith("/v1"):
        base += "/v1"
    model = ModelConfig(
        provider=provider, base_url=base, name=payload.get("model", ""),
        api_key_env="DEEPSEEK_API_KEY" if deepseek else "LOCAL_UNUSED" if provider == "local" else ENV_NAME,
        wire=payload.get("wire", "auto"), history_route=payload.get("history_route", ""),
        studio_writing=payload.get("studio_writing", deepseek), input_chars=payload.get("input_chars", 48000),
        temperature=0.95, thinking=False,
    )
    if (type(model.input_chars) is not int or not 1024 <= model.input_chars <= 1000000 or
            type(model.studio_writing) is not bool or (provider == "local" and model.studio_writing)):
        raise ValueError("Invalid input or writing capability")
    destination(model)
    return model


def describe(payload):
    model = target(payload)
    cap = capabilities(model)
    return {"provider": model.provider, "endpoint": destination(model), "name": model.name, "wire": cap.wire,
            "tools": cap.tools, "writing": cap.writing, "input_chars": model.input_chars,
            "history_route": history_route(model) if model.provider == "openai-compatible" else ""}


def plan(payload):
    model = target(payload)
    protect_history(model)
    key = payload.get("key", "")
    if model.provider == "local":
        if key:
            raise ValueError("Do not supply a cloud credential for a local model")
        return model, "local-only"
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9._~+=/-]{16,256}", key):
        raise ValueError("Invalid API key format")
    return model, key


def settings_bytes(original, model):
    wanted = {name: getattr(model, name) for name in
              ("provider", "base_url", "name", "api_key_env", "temperature", "thinking",
               "wire", "history_route", "input_chars", "studio_writing")}
    before = tomllib.loads(original)
    starts = list(re.finditer(r"(?m)^\s*\[model\]\s*(?:#[^\n]*)?$", original))
    if starts:
        start = starts[0].start()
        next_header = re.search(r"(?m)^\s*\[", original[starts[0].end():])
        stop = starts[0].end() + next_header.start() if next_header else len(original)
        body = original[start:stop]
        body = re.sub(r"(?m)^\s*(?:" + "|".join(wanted) + r")\s*=.*(?:\n|$)", "", body)
        part = body.rstrip() + "\n"
    else:
        start = stop = len(original)
        part = "\n\n[model]\n"
    part += "".join(f"{name} = {json.dumps(value, ensure_ascii=False)}\n" for name, value in wanted.items())
    result = original[:start] + part + "\n" + original[stop:].lstrip("\n")
    expected = {**before, "model": {**before.get("model", {}), **wanted}}
    if tomllib.loads(result) != expected:
        raise ValueError("The model override would alter unrelated settings")
    return result.encode("utf-8")


def env_bytes(original, key, name=ENV_NAME):
    if name not in (ENV_NAME, "DEEPSEEK_API_KEY"):
        raise ValueError("Unexpected credential slot")
    current = re.sub(r"(?m)^[ \t]*(?:export[ \t]+)?" + name + r"[ \t]*=.*(?:\n|$)", "", original)
    return (current.rstrip("\n") + "\n" + name + "=" + key + "\n").encode("utf-8")


def inputs(settings, env, payload):
    model, key = plan(payload)
    current = lambda path: path.read_text(encoding="utf-8-sig") if path.exists() else ""
    next_env = None if model.provider == "local" else env_bytes(current(env), key, model.api_key_env)
    return model, key, settings_bytes(current(settings), model), next_env


def model_files(release):
    settings = release.settings_file
    return settings.with_name(settings.stem + ".local" + settings.suffix), Path("/opt/giftia/.env")


def content_hash(path):
    return sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def verify_cloud_messages(model, key, marker):
    url = urlsplit(messages_base_url(model))
    body = json.dumps({"model": model.name, "max_tokens": model.max_tokens,
                       "messages": [{"role": "user", "content": f"Return this synthetic marker exactly: {marker}."}]})
    with closing(HTTPSConnection(url.hostname, url.port, timeout=25)) as con:
        con.request("POST", url.path + "/v1/messages", body,
                    {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
        response = con.getresponse()
        if response.status != 200:
            return False
        raw = response.read(4194305)
        if len(raw) > 4194304:
            return False
        reply = json.loads(raw)
        if (reply.get("stop_reason") not in ("end_turn", "stop_sequence")
                or any(block.get("type") == "tool_use" for block in reply.get("content", []))):
            return False
        return any(block.get("type") == "text" and marker in block.get("text", "")
                   for block in reply.get("content", []))


def backup(directory, files):
    for path in files:
        if path.is_file():
            shutil.copy2(path, directory / path.name)


def restore(directory, files, write):
    for path in files:
        copy = directory / path.name
        if copy.is_file():
            write(path, copy.read_bytes())
        else:
            path.unlink(missing_ok=True)


def switch_server(payload, *, recovery=None):
    import fcntl
    import r3_deploy as deploy

    from giftia.llm import DeepSeekLLM

    if os.geteuid() != 0:
        raise ValueError("Production model changes require the host operator")
    os.umask(0o077)
    with (deploy.STATE / "release.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        release = WebRelease.load(deploy.MANIFEST)
        files = model_files(release)
        if recovery:
            previous = recovery.resolve(strict=True)
            if previous.parent != deploy.RELEASES or not previous.name.startswith("harness-r3-"):
                raise ValueError("Expected a production model checkpoint")
            check = json.loads((previous / "model-after.json").read_text(encoding="utf-8"))
            if check != {path.name: content_hash(path) for path in files}:
                raise RuntimeError("Active configuration has changed since this checkpoint")
        else:
            model, key, next_settings, next_env = inputs(*files, payload)
            marker = "ISLA-CLOUD-MODEL-052"
            try:
                if capabilities(model).direct:
                    answer = DeepSeekLLM(with_fields(model, request_timeout=25), api_key=key, retries=1).chat(
                        [{"role": "user", "content": f"Return this synthetic marker exactly: {marker}."}])
                    compatible = marker in answer
                else:
                    compatible = verify_cloud_messages(model, key, marker)
            except Exception:
                raise RuntimeError("Model preflight did not return a valid completion") from None
            if not compatible:
                raise RuntimeError("The selected protocol failed its synthetic check")
        deploy.healthy(deploy.LOOPBACK)
        deploy.drain()
        checkpoint = deploy.checkpoint()
        backup(checkpoint, files)
        try:
            deploy.systemctl("stop")
            if deploy.active_jobs():
                raise RuntimeError("A web job arrived while stopping")
            if recovery:
                restore(previous, files, deploy.replace)
            else:
                deploy.replace(files[0], next_settings)
                if next_env is not None:
                    deploy.replace(files[1], next_env)
                effective = release.settings(rehearsal=False).model
                if effective != with_fields(
                    effective, provider=model.provider, name=model.name,
                    base_url=model.base_url, api_key_env=model.api_key_env, temperature=model.temperature,
                    thinking=model.thinking, wire=model.wire, history_route=model.history_route,
                    input_chars=model.input_chars, studio_writing=model.studio_writing,
                ):
                    raise RuntimeError("Model override did not become effective")
            deploy.systemctl("start")
            deploy.await_health()
            deploy.verify_public()
        except BaseException:
            deploy.systemctl("stop")
            restore(checkpoint, files, deploy.replace)
            deploy.systemctl("start")
            deploy.await_health()
            raise
        (checkpoint / "model-after.json").write_text(
            json.dumps({path.name: content_hash(path) for path in files}), encoding="utf-8")
        effective = release.settings(rehearsal=False).model
        deploy.log(model=effective.name, provider=effective.provider, restored=bool(recovery))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--restore", type=Path, help="Restore a production model checkpoint")
    action.add_argument("--describe", action="store_true", help="Print proposed capabilities offline, no key required")
    args = parser.parse_args()
    if args.describe:
        print(json.dumps(describe(json.load(sys.stdin)), ensure_ascii=False, indent=2))
        return
    switch_server(None if args.restore else json.load(sys.stdin), recovery=args.restore)


if __name__ == "__main__":
    main()
