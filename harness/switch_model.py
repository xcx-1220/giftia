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
from release_config import WebRelease, messages_base_url

ENV_NAME = "GIFTIA_GEMINI_API_KEY"


def handoff_payload(path):
    entries = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            name, value = line.split("=", 1)
            entries[name.strip()] = value.strip().strip("'\x22")
    return {field: next(value for name, value in entries.items() if name.endswith(suffix))
            for field, suffix in (("model", "_MODEL"), ("base_url", "_BASE_URL"), ("key", "_API_KEY"))}


def plan(payload):
    base = payload.get("base_url", "").rstrip("/")
    if not base.endswith("/v1"):
        base += "/v1"
    model = ModelConfig(
        provider="openai-compatible", base_url=base,
        name=payload.get("model", ""), api_key_env=ENV_NAME, temperature=0.95, thinking=False,
    )
    key = payload.get("key", "")
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,120}", model.name):
        raise ValueError("Invalid model identifier")
    if not re.fullmatch(r"[A-Za-z0-9._~+=/-]{16,256}", key):
        raise ValueError("Invalid API key format")
    messages_base_url(model)
    return model, key


def settings_bytes(original, model):
    wanted = {name: getattr(model, name) for name in
              ("provider", "base_url", "name", "api_key_env", "temperature", "thinking")}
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


def env_bytes(original, key):
    current = re.sub(r"(?m)^[ \t]*(?:export[ \t]+)?" + ENV_NAME + r"[ \t]*=.*(?:\n|$)", "", original)
    return (current.rstrip("\n") + "\n" + ENV_NAME + "=" + key + "\n").encode("utf-8")


def inputs(settings, env, payload):
    model, key = plan(payload)
    current = lambda path: path.read_text(encoding="utf-8-sig") if path.exists() else ""
    return model, key, settings_bytes(current(settings), model), env_bytes(current(env), key)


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
        reply = json.loads(response.read())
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
                answer = DeepSeekLLM(with_fields(model, request_timeout=25), api_key=key, retries=1).chat(
                    [{"role": "user", "content": f"Return this synthetic marker exactly: {marker}."}])
                compatible = verify_cloud_messages(model, key, marker)
            except Exception:
                raise RuntimeError("Cloud model preflight did not return a valid completion") from None
            if marker not in answer or not compatible:
                raise RuntimeError("The cloud model did not return the marker on both supported protocols")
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
                deploy.replace(files[1], next_env)
                effective = release.settings(rehearsal=False).model
                if effective != with_fields(
                    effective, provider=model.provider, name=model.name,
                    base_url=model.base_url, api_key_env=model.api_key_env, temperature=model.temperature,
                    thinking=model.thinking,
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
    parser.add_argument("--restore", type=Path, help="Restore a production model checkpoint")
    args = parser.parse_args()
    switch_server(None if args.restore else json.load(sys.stdin), recovery=args.restore)


if __name__ == "__main__":
    main()
