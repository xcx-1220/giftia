"""Build a self-contained album from the five published experiments. No account or network access."""

from __future__ import annotations

from argparse import ArgumentParser
from base64 import b64encode
from collections import Counter
from datetime import date
import json
from pathlib import Path

from giftia import crafts
from giftia.provenance import fingerprint
from ninth_models import validate
from same_origin import ARMS, END, book, branch, START

HERE = Path(__file__).resolve().parent
REPORT = HERE / "evaluation/ninth/summary.json"
OUT = HERE.parent / "output/ninth/汐音-一起度过普通的日子-离线作品册.html"


def collect(folder, letter, summary):
    source = folder / (letter + ".db")
    if source.resolve() != source or not source.is_file():
        raise ValueError("Expected a regular local replay")
    with branch(source, END) as replay:
        validate(replay, summary, letter)
        studio = book(replay)
        items = sorted(studio.hobbies.view(), key=lambda p: p["created"])
        history = studio.hobby_history()
    # Export no original identifiers, model text or source excerpts. Check every draft against the fixed run.
    public = {(s["at"], s["kind"], s["version"]): s for s in history}
    if len(public) != len(history):
        raise ValueError("Overlapping dates")
    index = {p["id"]: n for n, p in enumerate(items)}
    output = []
    counts = Counter()
    for item in items:
        kind = item["kind"]
        steps = []
        first_draft = None
        for row in item["steps"]:
            number = row.get("version", 0)
            origin = row.get("origin", {})
            original = public.pop((row["at"], kind, number))
            when = date.fromisoformat(row["at"][:10])
            if (row["note"], row["kind"], item["title"]) != (
                original["note"],
                original["action"],
                original["title"],
            ):
                raise ValueError("Step does not match the approved trace")
            view = dict(
                date=when.isoformat(),
                day=(when - START.date()).days,
                label=row["label"],
                action=row["kind"],
                note=row["note"],
            )
            if origin.get("id") in index:
                position = index[origin["id"]]
                ref = items[position]["steps"][origin["step"] - 1]
                if ref["at"] >= row["at"]:
                    raise ValueError("Reference to a future step")
                view["link"] = [position, origin["step"] - 1]
            if piece := row.get("artifact"):
                if (
                    not crafts.valid(piece, kind)
                    or fingerprint(piece) != original["artifact"]
                    or row["metric"] != original["metric"]
                ):
                    raise ValueError("Draft does not match the approved trace")
                fact, _ = crafts.talking_point(first_draft, piece)
                view.update(version=number, artifact=piece, metric=row["metric"], detail=fact)
                first_draft = first_draft or piece
                counts[kind] += 1
            steps.append(view)
        output.append(
            dict(
                kind=kind,
                title=item["title"].removesuffix(" · " + item["kindLabel"]),
                status=item["status"],
                kept=item["kept"],
                steps=steps,
            )
        )
    expected = summary["paths"][letter]
    if public or counts != expected["pieces"] or len(items) != expected["actions"]["idea"]:
        raise ValueError("Incomplete album")
    print(letter, len(items), sum(counts.values()), dict(counts))
    return output


def portion(source, begin, end):
    """Copy only the drawing, sound scheduling and puzzle functions from the reader."""
    if source.count(begin) != 1:
        raise ValueError(f"Update album adapter for {begin}")
    start = source.index(begin)
    return source[start : source.index(end, start)]


def build(folder):
    summary = json.loads(REPORT.read_text(encoding="utf8"))
    albums = {letter: collect(folder.resolve(), letter, summary) for letter in ARMS}
    data = json.dumps(albums, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    js = (HERE / "web/workshop.js").read_text(encoding="utf8")
    render = (
        portion(js, "  const ns =", "  function caption(")
        + portion(js, "  function noteName(", "  function melody(")
        + portion(js, "  function nonogram(", "  function controls(")
    )
    music = portion(js, "        out.gain.value = .16;", "        let last = -1;")
    text = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    for marker, value in (
        ("@@STYLE@@", (HERE / "web/workshop.css").read_text(encoding="utf8")),
        ("@@DRAW@@", render),
        ("@@PLAY@@", music),
        ("@@AVATAR@@", b64encode((HERE / "web/xiyin-avatar-9a44addc.webp").read_bytes()).decode("ascii")),
        ("@@BOOKS@@", data),
    ):
        if text.count(marker) != 1:
            raise ValueError("Unrecognized template")
        text = text.replace(marker, value)
    if any(t in text for t in ("fetch(", "XMLHttpRequest", "navigator.", "localStorage", "sessionStorage")):
        raise ValueError("Offline album must be self-contained")
    return text.encode("utf8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("replays", type=Path)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    album = build(args.replays)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as target:
        target.write(album)
    print("HTML", len(album))
