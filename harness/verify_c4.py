"""C4 real-model replays through Harness with one persistent request budget."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
from datetime import timedelta
from hashlib import sha256
from http.server import HTTPServer, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
from secrets import token_urlsafe
from threading import Thread
from time import monotonic

from giftia.config import load_env_file
from giftia.store import Store
from role_gateway import Callbacks, RoleRuntime
from role_service import RoleService
from stage1 import HOST, Lab, SOURCE
from stage5_relay import Ledger, Relay
from verify import require, verify_package
from verify_character_m1 import FIXTURE_TIME, FLAGS, SCENARIOS, append_json, settings_for

SCREEN = {name: [text for text, _ in turns] for name, turns in SCENARIOS.items()}
LIMIT = 130
RELATIONSHIP = {"stranger": (0, 0), "partner": (18, 25), "familiar": (30, 50), "close": (90, 75)}
STYLE_HINTS = {
    "empty_acknowledgement": r"(?:^|[\n。！？])\s*(?:这(?:句话|话)我(?:收下|记下|接住)了|这条我认|我记下了)[。！…\n]|我接住了你这句话",
    "judges_user_wording": r"这(?:句|话).{0,5}(?:接得漂亮|说得很稳|说得真漂亮)",
    "unprompted_presence": r"我(?:会|就在这儿|一直在|还在这儿).{0,10}(?:守着|等你回来|等你来找我)",
    "interview": r"[？?].*[？?]",
}


def style_hints(reply):
    prose = re.sub(r"「[^」]*」|“[^”]*”|《[^》]*》|`[^`]*`", "", reply)
    return [name for name, pattern in STYLE_HINTS.items() if re.search(pattern, prose, re.S)]


class RecordingRelay(Relay):
    def forward(self, attempt, body):
        append_json(self.server.capture, {"attempt": attempt, "request": json.loads(body)})
        super().forward(attempt, body)


def run_group(root, group, ledger, key, fixture, flash_style):
    group_root = root / group
    group_root.mkdir(parents=True)
    with ThreadingHTTPServer((HOST, 0), RecordingRelay) as proxy:
        proxy.relay_key = token_urlsafe(32)
        proxy.api_key = key
        proxy.ledger = ledger
        proxy.pdf_only = False
        proxy.capture = group_root / "wire.jsonl"
        model = Thread(target=proxy.serve_forever, daemon=True)
        model.start()
        try:
            lab = Lab(group_root, upstream=(f"http://{HOST}:{proxy.server_port}", proxy.relay_key))
            lab.prepare()
            lab.pack()
            verify_package(lab)
            lab.install()
            with closing(Store(lab.database)) as store:
                store.meta_set("activated_at", FIXTURE_TIME.isoformat())
            base_group = group.split("-")[0]
            cfg = settings_for(base_group)
            if base_group == "E4" and "candidate" in fixture:
                active = fixture["candidate"]
                cfg = replace(cfg, persona=replace(cfg.persona, **{flag: flag in active for flag in FLAGS}))
            if flash_style:
                cfg = replace(cfg, persona=replace(cfg.persona, flash_chat_style=True))
            cfg = replace(cfg, memory=replace(cfg.memory, tools_enabled=False))
            cases = fixture.get("cases", SCREEN)
            manifest = json.dumps({"persona": asdict(cfg.persona), "model": asdict(cfg.model),
                                   "memory": asdict(cfg.memory), "cases": cases, "fixture": fixture},
                                  ensure_ascii=False, sort_keys=True).encode()
            (group_root / "configuration.json").write_bytes(manifest)
            roles = RoleService(lab.database, group_root, settings=cfg, rehearsal=True)
            results = group_root / "turns.jsonl"
            with closing(roles.store), HTTPServer((HOST, 0), Callbacks) as callbacks:
                callbacks.roles, callbacks.token, callbacks.timeout = roles, token_urlsafe(32), 0
                runtime = RoleRuntime(lab, False, callbacks, cfg.model, startup_timeout=45)
                try:
                    for case, turns in cases.items():
                        roles.hub.clock.now = lambda: FIXTURE_TIME
                        who = "synthetic-c4-" + case
                        roles.bind(who)
                        stage = fixture.get("stages", {}).get(case, "stranger")
                        days, affinity = RELATIONSHIP[stage]
                        roles.hub.clock.now = lambda: FIXTURE_TIME + timedelta(days=days)
                        roles.hub.bond.set_affinity(1, affinity)
                        start_at = roles.hub.clock.now()
                        stamp = roles.hub.clock.iso(start_at - timedelta(hours=1))
                        session = f"i1-m-{stamp[:10].replace('-', '')}"
                        for message in fixture.get("history", {}).get(case, ()):
                            roles.store.add_message(session, 1, message["role"], message["content"], stamp,
                                                    speaker_id=who if message["role"] == "user" else "")
                        citation = fixture.get("citations", {}).get(case)
                        if citation:
                            source = roles.store.add_message(session, 1, "user", citation, stamp, speaker_id=who)
                            mid = roles.store.add_memory(instance_no=1, created_ts=roles.hub.clock.iso(),
                                happened_ts=roles.hub.clock.iso(), summary=citation, source_session=session, layer="core")
                            roles.store.annotate_memory(mid, "fact", roles.store.messages_by_ids([source]),
                                                        origin="reported")
                        for index, text in enumerate(turns, 1):
                            gap = timedelta(hours=8) if case == "reunion" and index > 1 else timedelta()
                            roles.hub.clock.now = lambda: start_at + gap + timedelta(minutes=index)
                            start = monotonic()
                            initial = []
                            before = proxy.capture.stat().st_size if proxy.capture.exists() else 0

                            def event(value):
                                if value.get("type") == "assistant/message" and not initial:
                                    if any(c.get("type") == "text-chunks" for c in value["data"].get("stream", ())):
                                        initial.append(round((monotonic() - start) * 1000, 1))

                            row = {"group": group, "case": case, "turn": index, "user": text,
                                   "stage": roles.hub.current_bond().stage.key}
                            try:
                                row.update(roles.chat(who, f"{case}-{index}", text, runtime, on_event=event,
                                                      cite_memories=bool(citation)))
                                row["status"] = "ok"
                                if citation:
                                    ledger_turn = roles.saved(who, f"{case}-{index}")
                                    recorded = roles.store._rows(
                                        "SELECT memory_id FROM harness_turn_sources WHERE reply_id=?",
                                        (ledger_turn["reply_id"],))
                                    row["linked_sources"] = [item["memory_id"] for item in recorded]
                                if flash_style:
                                    row["style_hints"] = style_hints(row["reply"])
                            except Exception as error:
                                row.update(status="failed", error=type(error).__name__)
                            if proxy.capture.exists():
                                with proxy.capture.open("rb") as wire:
                                    wire.seek(before)
                                    row["attempts"] = [json.loads(line)["attempt"] for line in wire]
                            row.update(first_text_ms=initial[0] if initial else None,
                                       turn_ms=round((monotonic() - start) * 1000, 1))
                            append_json(results, row)
                            require(row["status"] == "ok" and row.get("attempts"),
                                    f"{group}/{case}/{index} failed, see evidence")
                        print(f"PASS {group}/{case}", flush=True)
                finally:
                    runtime.close()
            print(f"FIXTURE {group} SHA-256 {sha256(manifest).hexdigest()}", flush=True)
        finally:
            proxy.shutdown()
            model.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--group", action="append", required=True)
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--flash-style", action="store_true")
    parser.add_argument("--limit", type=int)
    args = parser.parse_args()
    names = args.group
    require(len(set(names)) == len(names) and all(
        name.split("-")[0] in {"E0", "E1", "E2", "E3", "E4"}
        and name.replace("-", "").isalnum() for name in names), "Invalid group")
    load_env_file()
    key = os.environ.get(settings_for("E0").model.api_key_env, "").strip()
    require(key, "Missing DeepSeek key")
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    limit = args.limit if args.limit is not None else (30 if args.flash_style else LIMIT)
    require(1 <= limit <= (30 if args.flash_style else LIMIT), "Invalid evaluation request limit")
    ledger = Ledger(root / "usage.db", limit, 7)
    fixture = json.loads(args.fixtures.read_text(encoding="utf-8")) if args.fixtures else {}
    require(not (set(fixture.get("candidate", ())) - set(FLAGS)), "Unsupported combination")
    with ThreadPoolExecutor(max_workers=min(4, len(names))) as workers:
        jobs = [workers.submit(run_group, root, name, ledger, key, fixture, args.flash_style) for name in names]
        for job in jobs:
            job.result()


if __name__ == "__main__":
    main()
