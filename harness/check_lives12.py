"""九份连续生活的陌生日常复验。只在新目录生成虚构快照，禁止覆盖旧实验。"""

from __future__ import annotations

import gzip
import json
from argparse import ArgumentParser
from datetime import timedelta
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

import verify_studio_11 as studio
from eleventh_lives import ARMS, expose
from long_tenth import digest
from psyche_replay import START
from verify_growth import add, book, tick

from giftia import self_image

HERE = Path(__file__).resolve().parent
SCRATCH = HERE / ".stage1/twelfth-20261222/completion/lives-scratch"
PROTOCOL = HERE / "evaluation/twelfth/completion/lives/protocol.json"
LOCK = "145ee5dc5afe486fc469a6b4cacb81aee82759990598b443341ee870f3d35749"
DAYS = range(30, 361, 30)


def protocol():
    text = PROTOCOL.read_text(encoding="utf8")
    if sha256(text.encode()).hexdigest() != LOCK:
        raise ValueError("复验必须使用预先固定的原题和规则")
    return json.loads(text)


def save(path, data):
    with path.open("x", encoding="utf8", newline="\n") as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def archive(path, rows):
    with (
        path.open("xb") as raw,
        gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as stream,
    ):
        for row in rows:
            text = json.dumps(row, ensure_ascii=False, separators=(",", ":"))
            stream.write((text + "\n").encode())


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as stream:
        return [json.loads(line) for line in stream]


def branch(root, arm, day):
    return root / f"{arm}-{day}.db"


def monthly(r, arm, day):
    s = book(r)
    assert not s.unverified and not s.hobbies.quarantined
    first = (START.date() + timedelta(days=day - 29)).isoformat()
    # 首月也记下第零天读过的开局材料。每个月只计新行动，不重复累计。
    since = START.date().isoformat() if day == 30 else first
    history = [
        {k: v for k, v in row.items() if k not in ("token", "sources", "key", "course")}
        for row in s.living_history()
        if row["at"][:10] >= since
    ]
    options = [
        {k: v for k, v in t.items() if k != "key"}
        for t in s.hobby_choices()
        if t["day"] >= since
    ]
    projects = list(s.hobbies.public())
    works = [[p["kind"], [t.get("artifact") for t in p["steps"]]] for p in projects]
    additions = [
        {
            "project": i,
            "kind": p["kind"],
            "at": t["at"],
            "version": t["version"],
            "artifact": t["artifact"],
        }
        for i, p in enumerate(projects)
        for t in p["steps"]
        if t["at"][:10] >= since and t.get("artifact") is not None and "version" in t
    ]
    return {
        "arm": arm,
        "day": day,
        "at": r.now.isoformat(),
        "opportunities": options,
        "history": history,
        "projects": len(projects),
        "works": digest(works),
        "drafts": additions,
        "guesses": [
            [g.field, g.kind, g.motif, g.state] for g in self_image.hypotheses(s, r.now)
        ],
        "customs": {k: v.side for k, v in s.mind.later.customs.items()},
    }


def schedule(folder, out, seed, *, origin=None):
    folder.mkdir(parents=True)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with patch.object(studio, "BASE", folder):
        initial = folder / "common.db"
        with studio.isolated(origin) as r:
            if origin is None:
                studio.start(r)
            else:
                book(r).set_decision_seed(seed)
            studio.snapshot(r, initial)
        for arm in ARMS:
            with studio.isolated(initial) as r:
                r.serial = 800
                for day in range(1, 361):
                    tick(r)
                    if day % 30 == 1:
                        expose(r, (day - 1) // 30, arm)
                    if day in (62, 145):
                        text, title = (
                            (studio.RIVER, "河湾")
                            if day == 62
                            else (studio.LOOM, "线轮")
                        )
                        add(book(r), text, title)
                    if day % 30:
                        continue
                    r.restart()
                    row = monthly(r, arm, day)
                    rows.append(row)
                    studio.snapshot(r, branch(folder, arm, day))
                    print(
                        seed,
                        arm,
                        day,
                        len(row["opportunities"]),
                        row["works"],
                        flush=True,
                    )
    assert len(rows) == len(ARMS) * len(DAYS)
    archive(out / "months.jsonl.gz", rows)


def args(description, *, schedule_run=False):
    cli = ArgumentParser(description=description)
    cli.add_argument("--run", required=True, help="临时快照的独立子目录名")
    cli.add_argument("--out", type=Path, required=True, help="另选空目录，不覆盖旧实验")
    cli.add_argument(
        "--alternate", action="store_true", help="只改变每天书房机会的随机种子"
    )
    if schedule_run:
        cli.add_argument("--origin", help="对照组从这份初始库分出，仅改变机会种子")
    else:
        cli.add_argument("--months", type=Path, help="从已有月份记录复查，不改原始结果")
        cli.add_argument(
            "--confirm", action="store_true", help="核对最新聊天层，保留与原存档的差异"
        )
    ns = cli.parse_args()
    ns.folder = (SCRATCH / ns.run).resolve()
    if ns.folder.parent != SCRATCH.resolve() or ns.folder.name != ns.run:
        cli.error("请使用单层子目录名")
    ns.seed = protocol()["seeds"]["alternate" if ns.alternate else "schedule"]
    if schedule_run:
        if bool(ns.origin) != ns.alternate:
            cli.error("换随机种子时必须用 --origin 指定原始组")
        if ns.origin:
            origin = (SCRATCH / ns.origin).resolve()
            if origin.parent != SCRATCH.resolve() or origin.name != ns.origin:
                cli.error("初始库必须在虚构实验目录内")
            ns.origin = origin / "common.db"
    return ns


if __name__ == "__main__":
    ns = args(__doc__, schedule_run=True)
    schedule(ns.folder, ns.out, ns.seed, origin=ns.origin)
