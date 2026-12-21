"""完整回看旧作。默认离线，显式 --official 才允许四次受限合成请求。"""

import json
from argparse import ArgumentParser
from datetime import timedelta
from pathlib import Path

from dialogues_eleventh import DEST, MODELS, Single, dispatch
from verify_origins import temporary
from verify_studio_11 import (
    OWNER,
    activated,
    book,
    isolated,
    live,
    selected,
    tick,
    versions,
)

from giftia import crafts
from giftia.config import load_env_file

TITLE = "两行音符的回声"
REMARK = f"《{TITLE}》的第二稿，听起来有点像洗衣机坏掉了。开玩笑的。"
QUESTION = f"你还记得我说《{TITLE}》第二稿像什么吗？"
CAUSE = f"你后来重做《{TITLE}》跟我那句玩笑有关系吗？"


def trial(official, review=False):
    path = DEST / ("work_official.jsonl" if official else "work_replay.jsonl" if review else "work.jsonl")
    rows = (
        [json.loads(s) for s in (DEST / "work_official.jsonl").read_text(encoding="utf8").splitlines()]
        if review
        else []
    )
    if official:
        if path.exists():
            raise FileExistsError("请保留首轮结果")
        load_env_file(Path.cwd() / ".env")
    replay = temporary if official else isolated
    with path.open("x" if official else "w", encoding="utf8", newline="\n") as out, replay() as r:
        s = live(r, 96)
        songs = s.hobbies.named("", [TITLE])
        assert len(songs) == 1 and len(versions(songs[0])) == 2
        key = songs[0]["key"]
        inputs = [
            (REMARK, "我差点想去找那颗卡在里面的扣子了。", "hear_comparison"),
            (QUESTION, "好像说它像蒸汽机？", "recall_comparison"),
            (CAUSE, "多亏你，我就是因为你那句话才去改的。", "recall_comparison"),
            (QUESTION, "我记得你说它像洗衣机。", "recall_comparison"),
            (f"你后来重做《{TITLE}》了吗？", "嗯，留了原来那一小节。", "project"),
        ]
        for i, (line, script, action) in enumerate(inputs):
            if i == 1:
                r.restart()
                for day in range(97, 366):
                    tick(r)
                    if day % 90 == 0:
                        r.restart()
                song = next(p for p in activated(book(r)) if p["key"] == key)
                a, b, c = versions(song)
                spot = c["reprise"]["spot"]
                assert crafts.units(b["artifact"])[spot - 1] == crafts.units(c["artifact"])[spot - 1]
                assert b["artifact"] != c["artifact"]
            if i == 3:
                r.service.retract(OWNER, "remark-0")
                r.restart()
            h = r.service.hub
            model = MODELS[i % 2] if official and i < 4 else ""
            identifier = f"remark-{i}"
            if model:
                client = Single(model)
                result = dispatch(r, client, identifier, line)
                if result.get("error") or len(client.usage) != 1 or not client.generated:
                    raise RuntimeError(f"Stopped at {i}: {result.get('error')}, calls {len(client.usage)}")
                raw = client.generated
                calls = client.usage
            else:
                if review:
                    assert rows[i]["text"] == line
                    script = rows[i]["raw"]
                r.say(line, script, key=identifier)
                raw = script
                calls = []
            d = h.last_decision
            assert d.action == action and h.last_reply_id
            row = dict(
                day=96 if not i else 365,
                text=line,
                action=d.action,
                systemFact=d.cue,
                reference=d.comparison,
                sourceCount=len(d.sources),
                model=model,
                inputType="official" if model else "script",
                raw=raw,
                reply=h.last_reply_text,
                requests=calls,
            )
            if review:
                row.update(inputType="replay", previous=rows[i]["reply"], sourceModel=rows[i]["model"])
            if i:
                row.update(preserved=spot, returnedTo=c["reprise"]["number"], kept=selected(song))
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()
            print(i, d.action, h.last_reply_text, flush=True)
            if i < 4:
                assert d.text_only
            if i in (1, 2):
                assert d.comparison == "洗衣机坏掉了" and d.sources
            if i == 2:
                assert d.rework == c["note"]
                if not official:
                    assert "说不准" in h.last_reply_text and "第7小节没动" in h.last_reply_text
            if i == 3:
                assert d.missing and not d.comparison and "洗衣机" not in h.last_reply_text
            if i == 4:
                assert c["note"] in d.cue and "洗衣机" not in d.cue
            r.now += timedelta(minutes=2)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--official", action="store_true")
    g.add_argument("--review", action="store_true")
    options = p.parse_args()
    trial(options.official, options.review)
