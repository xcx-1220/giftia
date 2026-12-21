"""Exercise both code versions on one temporary, synthetic database, including edits and stops."""
import argparse
from contextlib import closing
from datetime import timedelta
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]


def phase(checkout, database, stage):
    sys.path[:0] = [str(checkout), str(checkout/"harness")]
    from giftia import studio
    from giftia.config import load_settings
    from psyche_replay import Replay, OWNER, START
    from verify_growth import book, rows, add, act, tick
    assert Path(studio.__file__).resolve().is_relative_to(checkout)
    if stage == "seed":
        with closing(Replay(database.parent)) as r:
            r.say("刚才那次演出的暗号是榕树。", "嗯。", key="removed")
            r.service.retract(OWNER, "removed")
            r.say("我今天做了咸饼干。", "我喜欢咸的。", key="prior")
            add(book(r), title="原有作品")
        return

    r = Replay.__new__(Replay)
    r.path, r.now = database, START + timedelta(days={"next": 1, "older": 34, "again": 36, "erased": 38}[stage])
    r.serial, r.calls = 70, 0
    r.cfg = load_settings(force_mock=True, use_local=False)
    r.start()
    with closing(r):
        assert r.service.db.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        assert "榕树" not in str(r.service.hub.context_history())
        assert r.service.saved(OWNER, "prior")
        if stage == "next":
            from verify_origins import record, PRACTICE, MATERIAL
            first = next(x for x in book(r).items if x["title"] == "原有作品")
            act(book(r), first, "pause")
            record(r, PRACTICE)
            item = add(book(r), MATERIAL, title="候选作品")
            for _ in range(4):
                tick(r)
                if rows(book(r).find(item["id"]), "poem"):
                    break
            d = rows(book(r).find(item["id"]), "poem")[0]
            assert d["text"].endswith("白鹭") and d["text"] != d["original"]
            r.say("最近别主动找我啦。", "好。", key="stop")
            assert book(r).journal.rules().get("contact") == "stop"
        if stage == "older":
            s = book(r)
            item = next(x for x in s.items if x["title"] == "候选作品")
            original = rows(item, "poem")[0]
            # The sixth version sees only the original. Later versions must
            # restore the same edited poem and all five source references.
            if hasattr(studio, "unpack_edits"):
                assert len(original["influence"]) == 5 and original["text"].endswith("白鹭")
                assert original["text"] != original["original"] and not original["original"].endswith("白鹭")
            else:
                assert "influence" not in original and not original["text"].endswith("白鹭")
            assert all("edits" not in x for x in s.view("")["items"])
            assert s.journal.rules().get("contact") == "stop"
            act(s, item, "pause")
            r.say("我把雨伞放门口了。", "嗯。", key="downgraded")
        if stage == "again":
            assert r.service.saved(OWNER, "downgraded")
            assert book(r).journal.rules().get("contact") == "stop"
            item = next(x for x in book(r).items if x["title"] == "候选作品")
            assert item["state"] == "pause"
            d = rows(item, "poem")[0]
            assert d["text"].endswith("白鹭") and d["text"] != d["original"] and len(d["influence"]) == 5
            r.service.retract(OWNER, "72")
            assert not rows(book(r).find(item["id"]), "poem")
            act(book(r), item, "remove")
        if stage == "erased":
            assert all(x["title"] != "候选作品" for x in book(r).items)
            assert r.service.saved(OWNER, "stop") and r.service.saved(OWNER, "downgraded")
            assert book(r).journal.rules().get("contact") == "stop"


if __name__ == "__main__":
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("previous", type=Path)
    arg.add_argument("--worker", nargs=2)
    args = arg.parse_args()
    previous = args.previous.resolve(strict=True)
    if args.worker:
        step, path = args.worker
        assert Path(path).name == "dialogue.db" and Path(path).with_suffix(".synthetic").is_file()
        phase(previous if step in ("seed", "older", "erased") else ROOT, Path(path), step)
    else:
        assert (previous/"harness/psyche_replay.py").is_file() and previous != ROOT
        with TemporaryDirectory() as folder:
            (Path(folder)/"dialogue.synthetic").touch()
            for step in ("seed", "next", "older", "again", "erased"):
                subprocess.run([sys.executable, "-IB", str(Path(__file__).resolve()), str(previous),
                                "--worker", step, str(Path(folder)/"dialogue.db")],
                               check=True, cwd=folder, timeout=45)
                print("PASS", step, flush=True)
