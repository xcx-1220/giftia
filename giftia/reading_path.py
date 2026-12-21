"""书房里的问题夹。只在已经读过且仍获准的页之间走一步，不联网，不进入云端写作。"""
from __future__ import annotations

from collections import Counter
from datetime import timedelta
import re

from .provenance import fingerprint
from .reading_room import LENSES, SHORT, pages, phrases, terms

OPEN = ("active", "complete")
LINK = re.compile(r"因为|由于|所以|导致|来自|取决于|称为|指的是|源于|主要是|意味着|随着|形成|造成|引起|影响|因此|有关")
CONTRAST = re.compile(r"并非|并不|不是|相反|未必|不一定|其实|纠正|更正|不同|不能证明")
QUESTION = re.compile(r"[^。！？!?\n]{3,64}[？?]")
ASK = re.compile(r"(?:书房|书里|你最近|读书|那本书|读到|你在).{0,12}(?:疑问|好奇|问题|弄明白|查到|线索|想知道|追着|研究|笔记)|"
                 r"(?:什么|哪个).{0,8}(?:问题|疑问).{0,6}(?:研究|想弄清|好奇)")


def read_rows(item):
    return [s for s in item["steps"] if s["kind"] == "read"]


def source(item, note, page=None):
    index = note["page"]
    if page is None:
        page = pages(item["text"])[index-1]
    # 短篇维持旧校验值。长篇已在载入书房时核对整本版本，逐页引用无须反复序列化全书。
    edition = item["text"] if len(item["text"]) <= SHORT else item["edition"]
    return {"id": item["id"], "page": index,
            "seal": fingerprint(item["id"], edition, note["at"], note["quote"], page)}


def live(index, ref):
    item = index.get(ref.get("id"))
    if not item or type(ref.get("page")) is not int:
        return None
    candidates = read_rows(item)
    n = ref["page"]
    book = pages(item["text"])
    if not 1 <= n <= min(len(candidates), len(book)):
        return None
    note = candidates[n-1]
    if note.get("page") != n or ref != source(item, note, book[n-1]):
        return None
    return item, book[n-1], note


def maintain(items, withdrawn=()):
    """只保存页码、版本和选择。材料移除后，反向链接和从它派生的后续问题一起失效。"""
    index = {item["id"]: item for item in items if item["state"] != "abandon" and item["id"] not in withdrawn}
    for item in items:
        path = item.get("path")
        if not path:
            continue
        if not live(index, path["origin"]):
            item.pop("path", None)
            continue
        for i, step in enumerate(path["checks"]):
            if step.get("source") and not live(index, step["source"]):
                del path["checks"][i:]
                break


def excerpts(page):
    return [s.strip() for s in re.split(r"(?<=[。！？!?])|\n", page) if 3 <= len(s.strip()) <= 128] or list(phrases(page))


def seed(item, note):
    if "path" in item:
        return
    item["path"] = {"origin": source(item, note), "since": note["at"], "checks": []}


def prompt(page, note):
    if question := QUESTION.search(page):
        return question[0]
    return LENSES[note["lens"]].first


def words(line):
    return {t for t in terms(line) if len(t) >= 2 and t not in ("为什么", "如何", "怎样", "是否", "什么", "哪里", "怎么")}


def search(items, item, corpus=None):
    """只检索一层，跨篇只用已读页。原文相同或只有一个泛词时宁可等待。"""
    path = item["path"]
    index = {i["id"]: i for i in items}
    _, page, note = live(index, path["origin"])
    core = words(note["quote"]) | words(prompt(page, note))
    hints = Counter(terms(page))
    hints = {t for t, n in hints.items() if n >= 2}
    ignored = {path["origin"]["seal"], *(s["source"]["seal"] for s in path["checks"] if s.get("source"))}
    if corpus is None:
        corpus = {}
    candidates = []
    for other in items:
        if other["state"] not in OPEN or any(
            c.get("source", {}).get("id") == item["id"] for c in other.get("path", {}).get("checks", [])
        ):
            continue
        if other["id"] not in corpus:
            rows = []
            for n, text in zip(read_rows(other), pages(other["text"])):
                origin = source(other, n, text)
                rows.extend((origin, number, line, words(line)) for number, line in enumerate(excerpts(text)))
            corpus[other["id"]] = rows
        for origin, number, sentence, tokens in corpus[other["id"]]:
            if origin["seal"] in ignored:
                continue
            if sentence in page:
                continue
            overlap = tokens & (core | hints)
            if not overlap:
                continue
            link = max(overlap, key=lambda t: (t in core, len(t), t))
            explains = bool(LINK.search(sentence))
            contrast = bool(CONTRAST.search(sentence))
            if not (explains or contrast or len(overlap) >= 2 or len(link) >= 3):
                continue
            score = (5 * int(explains or contrast) + 3 * int(bool(QUESTION.search(page))) + int(other is not item)
                     + min(4, len(overlap & core)) + min(3, len(overlap)) + min(4, len(link)))
            status = "contrast" if contrast else "clue" if explains else "echo"
            candidates.append((score, origin, number, status))
    return max(candidates, key=lambda r: r[0]) if candidates else None


def consider(items, now, *, gap=False):
    """选出一个实际动作。暂停或长期停机后先检查现有条件，绝不补全过去的进度。"""
    from .life_journal import parse_time
    eligible, corpus = [], {}
    for item in items:
        if item["state"] not in OPEN or not item.get("path") or item.get("feedback"):
            continue
        path = item["path"]
        steps = path["checks"]
        last = steps[-1] if steps else {"at": path["since"], "status": "ask"}
        if last["status"] in ("rest", "settled") or len(steps) >= 4:
            continue
        elapsed = (now.date() - parse_time(last["at"], now).date()).days
        if elapsed < 1:
            continue
        if any(s.get("source") and not any(it["id"] == s["source"]["id"] and it["state"] in OPEN for it in items)
               for s in steps):
            continue
        match = search(items, item, corpus)
        if match and (gap or len(steps) < 2):
            eligible.append((match[0], item, match))
        elif elapsed >= 14 or gap and last["status"] == "ask" and elapsed >= 3:
            eligible.append((elapsed if elapsed >= 14 else 0, item, None))
    if not eligible:
        return None
    _, selected, match = max(eligible, key=lambda r: r[0])
    path = selected["path"]
    checks = path["checks"]
    row = {"at": now.isoformat(timespec="seconds"), "options": len(eligible)}
    if match:
        _, ref, sentence, status = match
        row.update(source=ref, line=sentence, status=status)
    else:
        row["status"] = ("settled" if any(c["status"] in ("clue", "contrast") for c in checks) else
                         "rest" if checks or (now - parse_time(path["since"], now)) >= timedelta(days=14) else "waiting")
    checks.append(row)
    return selected


LABELS = {
    "ask": ("想再读读", "下一次有精力时，比较读过的段落，看看有没有第二种解释。"),
    "clue": ("找到线索", "这段提到一个可能的原因，还想找一句能反驳它的话。"),
    "contrast": ("换个角度", "这句话让我想回去核对最初的理解，先保留两种解释。"),
    "echo": ("有了岔路", "两处都写到了相近的东西。它们之间是不是有联系，还得再看。"),
    "waiting": ("缺材料", "读过的几页还不够。先做别的，等有新材料再看。"),
    "rest": ("暂时放下", "没有新的依据，先把问题留在页边。"),
    "settled": ("暂告一段落", "保留找到的线索。没有查过书房以外的资料。"),
    "paused": ("已暂停", "等这篇恢复再继续。"),
}


def view(items, item):
    """把引用、理解和想象分开。书房以外的普通聊天只收到记录类型，绝不收到原文。"""
    if not item.get("path") or item["state"] == "abandon":
        return None
    index = {i["id"]: i for i in items}
    path = item["path"]
    first = live(index, path["origin"])
    if not first:
        return None
    _, page, note = first
    checks = []
    paused = item["state"] not in OPEN
    for step in path["checks"]:
        entry = {"at": step["at"], "status": step["status"], "options": step["options"],
                 "reflection": LABELS[step["status"]][1]}
        if step.get("source"):
            matched = live(index, step["source"])
            if not matched or matched[0]["state"] not in OPEN:
                paused = True
                break
            related, text, n = matched
            parts = excerpts(text)
            if not 0 <= step["line"] < len(parts):
                break
            sentence = parts[step["line"]]
            entry.update(id=related["id"], title=related["title"], page=n["page"], quote=sentence)
            common = words(sentence) & (words(page) | words(prompt(page, note)))
            if common:
                term = max(common, key=lambda t: (len(t), t))
                entry["bridge"] = term
                entry["question"] = f"两处写的「{term}」，指的会是同一件事吗？"
        checks.append(entry)
    status = "paused" if paused else checks[-1]["status"] if checks else "ask"
    output = {"question": prompt(page, note), "quote": note["quote"], "page": note["page"],
              "since": path["since"], "checks": checks, "state": status, "label": LABELS[status][0],
              "next": LABELS[status][1], "reading": note["note"], "lens": LENSES[note["lens"]].name}
    drafts = [r for r in item["steps"] if r["kind"] in ("poem", "story")]
    if drafts:
        output["imagined"] = {"version": drafts[-1]["version"], "kind": drafts[-1]["kind"]}
    return output
