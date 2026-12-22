"""书架里的三种进度。明确标记、自己读过、实际交换过读法分别有自己的来源。

书房可以显示获准放入的材料。普通对话和生活回顾只取页码及已核对的结构特征，
不把书名、摘引、自由输入或未读的情节拼进模型提示。读取视图不会推进任何进度。
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import reading_path
from .life_journal import parse_time
from .projects import authorized
from .provenance import anchors, fingerprint
from .psyche import Decision
from .reading_room import LENSES, SHORT, pages, terms

TOPICS = {
    "pause": "这句会在哪里停？",
    "turn": "你换过读法吗？",
    "echo": "前面有相像的地方吗？",
}
TALKED = {"pause": "停顿", "turn": "另一种读法", "echo": "前后的呼应"}
_BLOCK = {"pause", "mute", "abandon"}
_ASIDE = re.compile(
    r"帮我|请写|翻译|造句|假如|如果|(?:他|她|朋友|别人)(?:说|问)|[“”「」]|"
    r"我(?:跟|和|陪|与)(?:他|她|同学|同事|家人|朋友|别人|老师)|(?:同学|朋友|他|她)(?:跟|和|与)我|"
    r"暂停|关闭|恢复|移除|撤回|取消|别再|不聊|不想|不许|不用|不要"
)
_TITLE = re.compile(r"《([^《》]+)》")
_MARK = re.compile(r"第\s*([0-9零〇一二三四五六七八九十百千两]+)\s*[页頁]")
_LOCATE = re.compile(r"读到|看到|读了几|看了几|第几页|书签|进度|聊到|谈到|说到|讨论到|聊过|谈过|讨论过|读完|看完")
_TALK = re.compile(
    r"聊聊|一起聊|聊一下|谈谈|说说|读法|怎么读|怎么看|怎么想|想法|你会|你觉得|哪句|"
    r"哪里停|哪儿停|停顿|特别|联想|相像|呼应|剧透|结局|最后|怎么了"
)
_ASK = re.compile(
    r"共读|一起读(?:过|的|到)|一起看(?:过|的|到).{0,8}(?:本书|篇|材料|书签|页)|"
    r"书房.{0,10}(?:那本|那篇|材料|书签|阅读|读到|读过|页)|"
    r"我们(?:的|上次)?书签"
)
_DENIAL = re.compile(r"没读|没看|还没|没到|不记得|想不起|不知道|没有读|不清楚|记不清|不能|不了解|没印象")
_ANSWER = {
    "pause": re.compile(r"停顿|停[了下住一在]|歇|读慢|慢[一了]|留白|空白|换气|句号|逗号|断句|节奏"),
    "turn": re.compile(r"换个|换一种|另一种|改主意|转折|改了|再读|倒过来|变了|想法|读法|反过来"),
    "echo": re.compile(r"呼应|相像|前面|重复|同一个|想起|像是|前几页|上一页"),
}
_SILENT = re.compile(
    r"(?:没能?|没有|不曾|没法|未曾|不再|不肯|始终不|说不)(?:亲口)?(?:说|开口|回答|告诉|讲|问|出声|解释|写出来|寄出|送出|发出)|"
    r"欲言又止|话到嘴边|吞了回去|沉默|沉静|没作声|闭上嘴|一言不发|"
    r"说到一半|话只说了|不言而喻|留白|无言|无声|不作答|一句也|一字未提|没能说完"
)
_OPEN = re.compile(
    r"亲口|明说|直说|讲明白|说清楚|写清楚|说出了|说出[来口]|说了出来|说完了|"
    r"说个明白|开口说|坦白|直截了当|大声说|说得[很清明]|朗声|告诉了|一字一句|回答道"
)
_AGAINST = re.compile(r"反而|但是|可是|然而|不过|却|偏偏|出乎|竟然|相反|居然")
_SWITCH = re.compile(r"改口|改主意|改变|改成|换成|重新|转身|转念|回头|还是决定|转折")
_END = re.compile(r"终章|结局|收尾|收笔|结尾|末尾|最后一句|落幕|到此为止")
_FIRST = re.compile(r"开头|第一句|开场|开篇|起初|最开始|最初")
_VOICE = re.compile(r"轻声|小声|悄声|低声|放轻|声音|耳语|听见|听到|回答|开口|声响")


def withdraw(item):
    """放下时撤销共读记录，显式关闭的开关仍保持关闭。"""
    reading = item.pop("readingV1", None)
    item.pop("returnsV1", None)
    if reading is not None and (not isinstance(reading, dict) or reading.get("enabled") is not True):
        item["readingV1"] = {"enabled": False}


def step_limit(item):
    """长篇保留每一页的初读位置，另留有限次重读和写稿机会。"""
    return 30 if len(item["text"]) <= SHORT else len(pages(item["text"])) + 24


def volume_key(item):
    """同一材料在隔离实验中可以对齐，运行时的权限仍需绑定期、随机书号和实际版本。"""
    return fingerprint("reading", item["created"], item["title"], item.get("edition"))


def page_stamp(scope, item, step):
    return fingerprint(
        "page",
        scope,
        item["id"],
        item["edition"],
        step["at"],
        step["kind"],
        step["page"],
        step["quote"],
        step["lens"],
        step.get("proof", []),
    )


def valid_note(scope, item, step, book, read):
    """旧版不含页签名，仍核对真实摘句、页码和先后顺序。"""
    n, quote = step.get("page"), step.get("quote")
    return (
        type(n) is int
        and 1 <= n <= len(book)
        and (n == read + 1 if step["kind"] == "read" else n <= read)
        and step.get("lens") in LENSES
        and isinstance(quote, str)
        and bool(quote.strip())
        and quote in book[n - 1]
        and ("pageStamp" not in step or step.get("pageStamp") == page_stamp(scope, item, step))
    )


def page_number(word):
    if len(word) > 4:
        return 0
    if word.isdecimal():
        return int(word)
    digits = "零一二三四五六七八九"
    word = word.replace("两", "二")
    if len(word) == 1 and word in digits:
        return digits.index(word)
    if re.fullmatch(r"[一二三四五六七八九]?十[一二三四五六七八九]?", word):
        a, b = word.split("十")
        return (digits.index(a) if a else 1) * 10 + (digits.index(b) if b else 0)
    return 0


def sentence(page, quote):
    """只在摘句所在的一个句子内判断结构。绝不读取下一页。"""
    offset = page.find(quote)
    start = max(page.rfind(ch, 0, offset) for ch in "。！？!?\n") + 1
    cuts = [page.find(ch, offset + len(quote)) for ch in "。！？!?\n"]
    end = min((n for n in cuts if n >= 0), default=len(page))
    return page[max(offset - 48, start) : min(offset + len(quote) + 48, end)].strip()


def structure(line):
    """direction 只表示文字里的对比，不能据此给作者或读者安上立场。"""
    if re.search(r"开门见山|^(?:开头|第一句|开篇|开场).{0,3}就(?:是|说|写|挑明)", line):
        return "beginning", 1
    quiet, open_ = _SILENT.search(line), _OPEN.search(line)
    if quiet or open_:
        if quiet and open_:
            if open_.start() >= quiet.start() and open_.start() < quiet.end():
                open_ = None
            else:
                return "contrast", 0
        if quiet and re.search(r"沉默|沉静|留白|无声|无言|没作声", quiet[0]):
            return "space", -1
        return ("voice", -1) if quiet else ("voice", 1)
    if _END.search(line):
        return "ending", 0
    if _FIRST.search(line):
        return "beginning", 0
    if _AGAINST.search(line):
        return "contrast", 1
    if _SWITCH.search(line):
        return "change", 0
    if _VOICE.search(line):
        return "voice", -1 if re.search(r"轻声|低声|小声|耳语|悄声", line) else 0
    return "", 0


def _pause(page, quote, line):
    position = page.find(quote)
    follow = page[position + len(quote) :].lstrip(" \t」』”")
    left = page[:position].rstrip(" \t「『“")
    if _SILENT.search(line):
        return "我会在这句后面多停一拍。急着念下一句，好像就没给那一点空白留地方。"
    if _OPEN.search(line):
        return "我会把声音放在把话说出来的地方，前面轻一点。念完再停，别从中间截断。"
    if follow.startswith(("？", "?")):
        return "我会把这个问号单独留一拍，先不拿下一句当答案。"
    if follow.startswith(("，", ",", "、", "；", ";")):
        return "这句后面还连着半句话。我想只换一口气，连着往下读，先不把它读成结尾。"
    if left.endswith(("，", ",", "、", "；", ";")):
        return "前面断了一下。我想把这里的头几个字读慢点，听听跟前半句连不连得上。"
    if position == 0:
        return "翻到这一页就是这几个字。我想把开头放慢一点，等第一句话站稳再往下读。"
    return "我数了数，摘下来的这一截有 " + str(len(quote)) + " 个字。想一口气把它念完，再停下来。"


def _turn(line, note):
    if _AGAINST.search(line):
        return "我想试一回先读转折后面的那截，再回头看前面。如果只读开头，可能就错过这一弯了。"
    if _SWITCH.search(line):
        return "这里有个改变。我更想看变之前那一瞬，先把后来的结果遮住。"
    if _SILENT.search(line):
        return "我会试着把没说出来的地方换成一句直白的话，再删回去。这里的空白让我想多留一会儿。"
    if _OPEN.search(line):
        return "我想试试把这句藏起来。不过读到这里，我倒更舍不得把话说清楚的这一刻。"
    return f"初读停在了「{LENSES[note['lens']].name}」上。换个读法的话，" + LENSES[note["lens"]].again


def _echo(book, number, note):
    if number == 1:
        return "这是第一页，前面还没有可以对照的页。我先把这一句记在这里。"
    words = {w for w in terms(note["quote"]) if 2 <= len(w) <= 6}
    earlier = next(
        (
            (n, [w for w in words if w in book[n - 1]])
            for n in range(number - 1, 0, -1)
            if any(w in book[n - 1] for w in words)
        ),
        None,
    )
    if earlier:
        n, overlaps = earlier
        word = max(overlaps, key=lambda w: (len(w), w))
        return f"第 {n} 页也有「{word}」。我想把两句放在一起读，看看同样几个字，落在这儿分量会不会变。"
    return "前面的页里还没找着能对上的词。我先把它当作这页自己的声音。"


def discussion(book, note, topic):
    page = book[note["page"] - 1]
    quote = note["quote"]
    line = sentence(page, quote)
    if topic == "pause":
        return _pause(page, quote, line)
    if topic == "turn":
        return _turn(line, note)
    return _echo(book, note["page"], note)


@dataclass(frozen=True)
class Exchange:
    item: str
    page: int
    topic: str
    seal: str


class Reading:
    def __init__(self, studio):
        self.s, self.now = studio, studio.now
        self.books, self.notes, self.talks, self.returns = {}, {}, {}, {}
        self._history = None
        self.maintain()

    def book(self, item):
        return list(self._book(self.s.find(item["id"])))

    def _book(self, item):
        key = item["id"]
        if key not in self.books:
            self.books[key] = pages(item["text"])
        return self.books[key]

    @property
    def allowed(self):
        return not any(self.s.rules.get(k) in _BLOCK for k in ("all", "book", "margins", "reading"))

    def unlocked(self, item):
        return self.allowed and item["state"] in reading_path.OPEN and authorized(item)

    def available(self, item):
        return self.unlocked(item) and item.get("readingV1", {}).get("enabled", True) is True

    def stamp(self, item, row):
        return fingerprint(
            "together", self.s.key, item["id"], item.get("edition"), {k: v for k, v in row.items() if k != "seal"}
        )

    def bookmark(self, item):
        return item.get("readingV1", {}).get("mark", {}).get("page", 0)

    def limit(self, item):
        return min(self.bookmark(item), len(self.notes[item["id"]]))

    def match(self, item, page):
        item = self.s.find(item["id"])
        if not self.available(item):
            return None
        return next((row for row in self.talks[item["id"]] if row["page"] == page), None)

    def anchor(self, item, page):
        note = self.notes[item["id"]][page - 1]
        return page_stamp(self.s.key, item, note)

    def valid_talk(self, item, row, seen, proofs):
        if not isinstance(row, dict):
            return False
        n = row.get("page")
        if (
            type(n) is not int
            or not 1 <= n <= self.limit(item)
            or n in seen
            or not isinstance(row.get("topic"), str)
            or row["topic"] not in TOPICS
            or not isinstance(row.get("note"), str)
            or len(row["note"]) > 300
            or row.get("seal") != self.stamp(item, row)
            or row.get("source") != self.anchor(item, n)
            or not (at := parse_time(row.get("at"), self.now))
            or at < parse_time(self.notes[item["id"]][n - 1]["at"], self.now)
        ):
            return False
        if "pair" in row:
            pair = row["pair"]
            if (
                not isinstance(pair, list)
                or not all(type(i) is int for i in pair)
                or not (proof := proofs.get(tuple(pair)))
                or proof[0].token != row.get("evidence")
            ):
                return False
        return True

    @property
    def can_return(self):
        mind = self.s.mind
        return self.s.links and mind.relationship_context and mind.notebook.mode == "active" and mind.character.active

    def question(self, pair, questions=None, proofs=None):
        """用原消息和当时的双向锚点核验。普通提问、换人和撤回不能触发这次回看。"""
        if not isinstance(pair, (list, tuple)) or len(pair) != 2 or not all(type(i) is int for i in pair):
            return None
        if questions is None:
            questions = anchors(self.s.journal.state, "wonder")
        if not (anchor := questions.get(tuple(pair))):
            return None
        result = self.s.portfolio.message(pair) if proofs is None else proofs.get(tuple(pair))
        if result and anchor.matches(self.s.journal.state, result[1], result[2]):
            return anchor
        return None

    def verify_returns(self, item, questions, proofs):
        rows = item.get("returnsV1", [])
        if not isinstance(rows, list) or len(rows) > 4 or not self.can_return:
            return []
        kept = []
        seen = set()
        for row in rows:
            if not isinstance(row, dict) or row.get("seal") != self.stamp(item, row):
                continue
            n = row.get("page")
            if (
                type(n) is not int
                or not 1 <= n <= len(self.notes[item["id"]])
                or self.anchor(item, n) != row.get("source")
                or not (at := parse_time(row.get("at"), self.now))
                or at.date() <= parse_time(self.notes[item["id"]][n - 1]["at"], self.now).date()
                or not (anchor := self.question(row.get("pair"), questions, proofs))
                or anchor.token != row.get("evidence")
                or anchor.token in seen
            ):
                continue
            seen.add(anchor.token)
            kept.append(row)
        if rows:
            item["returnsV1"] = kept
        return [r for r in kept if parse_time(r["at"], self.now) <= self.now and self.available(item)]

    def maintain(self):
        self._history = None
        # 一篇长文可有数十页共读对话。只在这轮核验期间保留原消息，避免逐页查库。
        pairs = []
        for item in self.s._items:
            data = item.get("readingV1", {})
            talks = data.get("talks") if isinstance(data, dict) else None
            if isinstance(talks, list) and len(talks) <= len(self._book(item)):
                pairs.extend(t.get("pair") for t in talks if isinstance(t, dict))
            returns = item.get("returnsV1")
            if isinstance(returns, list) and len(returns) <= 4:
                pairs.extend(t.get("pair") for t in returns if isinstance(t, dict))
        proofs = self.s.portfolio._messages(pairs)
        questions = anchors(self.s.journal.state, "wonder") if proofs else {}
        for item in self.s._items:
            key, data = item["id"], item.get("readingV1")
            self.notes[key] = reading_path.read_rows(item)
            self.talks[key] = []
            self.returns[key] = []
            if item["state"] == "abandon" or not authorized(item):
                withdraw(item)
                continue
            self.returns[key] = self.verify_returns(item, questions, proofs)
            if data is None:
                continue
            if not isinstance(data, dict) or type(data.get("enabled")) is not bool:
                item["readingV1"] = {"enabled": False}
                continue
            mark = data.get("mark")
            if (
                not isinstance(mark, dict)
                or type(mark.get("page")) is not int
                or not 1 <= mark["page"] <= len(self._book(item))
                or mark.get("seal") != self.stamp(item, mark)
                or not parse_time(mark.get("at"), self.now)
            ):
                data.pop("mark", None)
                data.pop("talks", None)
                continue
            rows = data.get("talks", [])
            kept, seen = [], set()
            for row in rows if isinstance(rows, list) and len(rows) <= len(self._book(item)) else []:
                if self.valid_talk(item, row, seen, proofs):
                    seen.add(row["page"])
                    kept.append(row)
            data["talks"] = kept
            self.talks[key] = [r for r in kept if parse_time(r["at"], self.now) <= self.now]

    def add(self, item, number, topic, *, proof=None):
        if (
            not self.available(item)
            or type(number) is not int
            or not 1 <= number <= self.limit(item)
            or not isinstance(topic, str)
            or topic not in TOPICS
            or self.match(item, number)
        ):
            raise ValueError
        note = self.notes[item["id"]][number - 1]
        at = self.now.isoformat()
        if parse_time(note["at"], self.now) > self.now:
            raise ValueError
        row = {
            "page": number,
            "topic": topic,
            "at": at,
            "source": self.anchor(item, number),
            "note": discussion(self._book(item), note, topic),
        }
        if proof:
            row.update(pair=list(proof.pair), evidence=proof.token)
            row["note"] = f"这次在聊天里谈了第 {number} 页的{TALKED[topic]}。原话留在那次对话里。"
        row["seal"] = self.stamp(item, row)
        item["readingV1"].setdefault("talks", []).append(row)
        self.talks[item["id"]].append(row)

    def change(self, item, payload):
        action = payload["action"]
        extra = {
            "reading_mark": {"page"},
            "reading_talk": {"page", "topic"},
            "reading_toggle": {"allow"},
            "reading_forget": {"page"},
        }.get(action)
        if action == "reading_browse" and set(payload) == {"action", "version", "id", "allow"}:
            # 即使正在暂停，仍可撤销已给出的提前翻页权限。
            self.s.trials.change(item, payload["allow"])
            return
        if (
            not extra
            or set(payload) != {"action", "version", "id"} | extra
            or not self.unlocked(item)
            or action != "reading_toggle"
            and not self.available(item)
        ):
            raise ValueError
        n = payload.get("page")
        if "page" in extra and (type(n) is not int or not 0 <= n <= len(self._book(item))):
            raise ValueError
        if action == "reading_toggle":
            if type(payload["allow"]) is not bool:
                raise ValueError
            item.setdefault("readingV1", {})["enabled"] = payload["allow"]
        elif action == "reading_mark":
            if n == self.bookmark(item):
                raise ValueError
            data = item.setdefault("readingV1", {"enabled": True})
            if n:
                mark = {"page": n, "at": self.now.isoformat()}
                mark["seal"] = self.stamp(item, mark)
                data["mark"] = mark
                data["talks"] = [row for row in data.get("talks", []) if row["page"] <= n]
            else:
                data.pop("mark", None)
                data.pop("talks", None)
        elif action == "reading_forget":
            if not (row := self.match(item, n)):
                raise ValueError
            item["readingV1"]["talks"].remove(row)
        else:
            self.add(item, n, payload["topic"])

    def view(self, item):
        return self._view(self.s.find(item["id"]))

    def _view(self, item):
        active = self.available(item)
        talks = self.talks[item["id"]] if active else []
        notes = self.notes[item["id"]]
        return {
            "pages": list(self._book(item)),
            **self.s.trials._view(item),
            "partner": self.bookmark(item),
            "together": talks[-1]["page"] if talks else 0,
            "enabled": item.get("readingV1", {}).get("enabled", True),
            "canToggle": self.unlocked(item),
            "canMark": active,
            "canTalk": active and bool(self.limit(item)),
            "canAuthor": len(item["text"]) <= SHORT,
            "topics": [{"key": k, "label": v} for k, v in TOPICS.items()],
            "talks": [
                {
                    "page": r["page"],
                    "at": r["at"],
                    "key": r["topic"],
                    "label": TOPICS[r["topic"]],
                    "note": r["note"],
                    "quote": notes[r["page"] - 1]["quote"],
                    "via": "chat" if "pair" in r else "room",
                }
                for r in talks
            ],
            "returns": [
                {"page": r["page"], "at": r["at"], "note": r["note"], "quote": notes[r["page"] - 1]["quote"]}
                for r in self.returns[item["id"]]
                if active
            ],
        }

    def progress(self):
        out = []
        for item in self.s.items:
            if not self.available(item):
                continue
            key = item["id"]
            talks = self.talks[key]
            out.append(
                {
                    "key": volume_key(item),
                    "partner": self.bookmark(item),
                    "read": len(self.notes[key]),
                    "together": talks[-1]["page"] if talks else 0,
                    "pages": len(self._book(item)),
                }
            )
        return out

    def shelf(self):
        """只展示翻过或标过页的四本。取书目不计算共读讨论，也不移动两份书签。"""
        found = []
        for item in self.s.items:
            if not self.available(item):
                continue
            key = item["id"]
            notes = [r for r in self.notes[key] if parse_time(r["at"], self.now) <= self.now]
            mark = item.get("readingV1", {}).get("mark", {})
            if mark and parse_time(mark["at"], self.now) > self.now:
                mark = {}
            if not notes and not mark:
                continue
            latest = max([r["at"] for r in (*notes, *self.returns[key])] + [mark.get("at", "")])
            found.append((latest, dict(id=key, title=item["title"], myPage=mark.get("page", 0),
                                       read=len(notes), pages=len(self._book(item)))))
        return [item for _, item in sorted(found, key=lambda pair: pair[0], reverse=True)[:4]]

    def inspiration(self, theme):
        """主动回看或明确共读过的一处结构，只在两种做法本来都可行时作为参考。"""
        if not self.s.links:
            return None
        candidates = []
        for item in self.s.items:
            if not self.available(item):
                continue
            key = item["id"]
            for row in [*self.talks[key], *self.returns[key]]:
                age = (self.now.date() - parse_time(row["at"], self.now).date()).days
                if not 1 <= age <= 21:
                    continue
                n = row["page"]
                quote = self.notes[key][n - 1]["quote"]
                motif, direction = structure(sentence(self._book(item)[n - 1], quote))
                if motif == theme and direction:
                    ref = {"type": "reading", "id": key, "page": n, "seal": row["seal"]}
                    candidates.append((row["at"], direction, ref))
        return max(candidates, key=lambda t: t[0])[1:] if candidates else None

    def resolve(self, ref):
        self.s.require_access()
        return self._resolve(ref)

    def _resolve(self, ref):
        item = self.s.portfolio.index.get(ref["id"])
        n = ref["page"]
        if not item or type(n) is not int or not 1 <= n <= len(self.notes[item["id"]]):
            return None
        old = [*item.get("readingV1", {}).get("talks", []), *item.get("returnsV1", [])]
        row = next(
            (
                r
                for r in old
                if isinstance(r, dict)
                and r.get("page") == n
                and r.get("seal") == ref["seal"]
                and r.get("seal") == self.stamp(item, r)
            ),
            None,
        )
        if not row:
            return None
        shown = (
            self.s.links
            and self.available(item)
            and (row in self.talks[item["id"]] or row in self.returns[item["id"]])
        )
        original = self.notes[item["id"]][n - 1]
        ids = tuple(dict.fromkeys((*self.message_ids(original), *row.get("pair", ()))))
        return item["title"], shown, ids

    def message_ids(self, note):
        return tuple(dict.fromkeys(i for k in note.get("proof", ()) for i in self.s.points[k]))

    def history(self):
        self.s.require_access()
        if self._history is not None:
            return self._history
        out = []
        for item in self.s._items:
            # 新书第一次读到本页时，证据只包括它进书房之前已记录过的步骤。
            if item["id"] not in self.notes or not self.available(item):
                continue
            key = item["id"]
            book = self._book(item)
            common = {"key": volume_key(item), "domain": "reading", "kind": "book", "version": 0, "lean": 0}
            for note in item["steps"]:
                if note["kind"] not in ("read", "again") or parse_time(note["at"], self.now) > self.now:
                    continue
                n = note["page"]
                motif, change = structure(sentence(book[n - 1], note["quote"]))
                verb = "重读了" if note["kind"] == "again" else "读了"
                out.append(
                    dict(
                        **common,
                        action=note["kind"],
                        page=n,
                        at=note["at"],
                        joint=False,
                        note=f"{verb}第 {n} 页，留意到{LENSES[note['lens']].name}。",
                        motif=motif,
                        direction=change,
                        sources=self.message_ids(note),
                        token=page_stamp(self.s.key, item, note),
                    )
                )
            for row in self.talks[key]:
                n = row["page"]
                note = self.notes[key][n - 1]
                motif, change = structure(sentence(book[n - 1], note["quote"]))
                ids = tuple(dict.fromkeys((*self.message_ids(note), *row.get("pair", ()))))
                out.append(
                    dict(
                        **common,
                        action="talk",
                        page=n,
                        at=row["at"],
                        joint=True,
                        note=f"一起聊过第 {n} 页的{TALKED[row['topic']]}。",
                        motif=motif,
                        direction=change,
                        sources=ids,
                        token=row["seal"],
                    )
                )
            for row in self.returns[key]:
                n = row["page"]
                note = self.notes[key][n - 1]
                motif, change = structure(sentence(book[n - 1], note["quote"]))
                ids = tuple(dict.fromkeys((*self.message_ids(note), *row["pair"])))
                out.append(
                    dict(
                        **common,
                        action="again",
                        page=n,
                        at=row["at"],
                        joint=False,
                        note=f"带着先前的问题，回看了第 {n} 页。",
                        motif=motif,
                        direction=change,
                        sources=ids,
                        token=row["seal"],
                    )
                )
        self._history = sorted(out, key=lambda r: r["at"])
        return self._history

    def pick_line(self, item, page, tied):
        """只在当前页已有同分摘句时，试试与近期猜想不同的写法。不能去未读页找答案。"""
        if (not self.s.links or not self.available(item) or self.s.mind.notebook.mode != "active"
                or item["feedback"]):
            return tied[0]
        from .self_image import hypotheses, next_trial
        motif = next_trial(self.s, self.now)
        if not motif:
            return tied[0]
        stance = next((g.side for g in hypotheses(self.s, self.now)
                       if g.field == "reading" and g.motif == motif), 0)

        def prefer(line):
            theme, direction = structure(sentence(page, line))
            return theme == motif, bool(theme == motif and stance and direction == -stance)

        return max(tied, key=prefer)

    def version(self):
        return fingerprint(
            self.allowed,
            [
                (
                    item["id"],
                    item.get("edition"),
                    self.bookmark(item),
                    [(r["page"], r["at"], r["quote"], r["lens"]) for r in self.notes[item["id"]]],
                    [r["seal"] for r in self.talks[item["id"]]],
                    [r["seal"] for r in self.returns[item["id"]]],
                )
                for item in self.s._items
                if self.available(item)
            ],
        )

    def revisit(self):
        """已有的新问题可以让一页旧书胜过今天的下一个选项。选不到合适的页就不行动。

        把这次回看放在原书的页边，和原有初读、剪贴诗、额外授权的写作明确分开。
        这样撤回这段对话只会收走它引起的联想，不会顺便改掉独自读完的进度。
        """
        if not self.can_return or not self.allowed or not self.s.items:
            return False
        from .questions import LINKS, seek

        theme, pair = seek(self.s.mind, self.now)
        if not theme or not (anchor := self.question(pair)):
            return False
        possible = []
        for item in self.s.items:
            if not self.available(item) or not isinstance(item.get("returnsV1", []), list):
                continue
            earlier = item.get("returnsV1", [])
            if any(r["evidence"] == anchor.token for r in earlier if isinstance(r, dict) and "evidence" in r):
                return False
            if len(earlier) >= 4 or (
                earlier and (self.now.date() - parse_time(earlier[-1]["at"], self.now).date()).days < 5
            ):
                continue
            seen = {r["page"] for r in earlier}
            book = self._book(item)
            for note in self.notes[item["id"]]:
                n = note["page"]
                age = (self.now.date() - parse_time(note["at"], self.now).date()).days
                if age < 1:
                    continue
                motif, direction = structure(sentence(book[n - 1], note["quote"]))
                direct = motif == theme
                if not direct and not (direction and motif in LINKS.get(theme, ())):
                    continue
                rank = (direct, n not in seen, bool(direction), age <= 30, -age)
                possible.append((rank, item, note, motif))
        if not possible:
            return False
        _, item, note, matched = max(possible, key=lambda r: r[0])
        page = note["page"]
        topic = "pause" if matched in ("voice", "space") else "turn"
        row = {
            "page": page,
            "at": self.now.isoformat(),
            "source": self.anchor(item, page),
            "note": discussion(self._book(item), note, topic),
            "pair": list(pair),
            "evidence": anchor.token,
        }
        row["seal"] = self.stamp(item, row)
        item.setdefault("returnsV1", []).append(row)
        return True

    def cue(self, text):
        """短篇库另有精读入口。这里只认手动选择过的材料或明确点名的书房条目。"""
        from .studio_guard import bookmark_proof, item_proof

        titles = _TITLE.findall(text)
        # 题名里的「昨天」「第八页」或「暂停」都不属于这次提问的时间、页码或指令。
        text = _TITLE.sub("这篇", text)
        if not self.allowed or _ASIDE.search(text) or not (_LOCATE.search(text) or _TALK.search(text)):
            return None
        usable = [it for it in self.s.items if self.available(it)]
        explicit = _ASK.search(text)
        named = [
            it
            for it in usable
            if (explicit or not it.get("origin") or self.bookmark(it))
            and (it["title"] in titles if titles else len(it["title"]) >= 2 and it["title"] in text)
        ]
        if not explicit and (not named or not (titles or _LOCATE.search(text) or _MARK.search(text))):
            return None
        choices = named or ([] if titles else [it for it in usable if self.bookmark(it)])
        if len(choices) != 1 or len(titles) > 1:
            msg = "有几篇可能对上，先弄清说的是哪一次。" if choices else "还没有可核对的共读进度。"
            return Decision("project", msg + "不要借用另一篇的页数或内容。", missing="book"), ""
        item = choices[0]
        talks = self.talks[item["id"]]
        own, partner = len(self.notes[item["id"]]), self.bookmark(item)
        joint = talks[-1] if talks else None
        count = len(self._book(item))
        marks = _MARK.findall(text)
        page = page_number(marks[0]) if len(marks) == 1 else self.limit(item)
        location = _LOCATE.search(text)
        if len(marks) > 1 or (marks and not 1 <= page <= (count if location else self.limit(item))):
            return Decision(
                "project", "这个范围还不能核实为双方都读过，不谈内容，也别推测接下来的情节。", missing="page"
            ), ""
        from .hobbies import period

        try:
            when = period(text, self.now.date())
        except (ValueError, OverflowError):
            return Decision("project", "具体时间无法核对，不拿现在的书签作答。", missing="period"), ""
        if when:
            if re.search(r"聊|谈|讨论|说到", text):
                eligible = [
                    row
                    for row in talks
                    if (not marks or row["page"] == page)
                    and when[0] <= parse_time(row["at"], self.now).date() <= when[1]
                ]
                if eligible:
                    last = eligible[-1]
                    note = self.notes[item["id"]][last["page"] - 1]
                    ids = tuple(dict.fromkeys((*self.message_ids(note), *last.get("pair", ()))))
                    fact = f"{last['at'][:10]}，一起聊过第 {last['page']} 页的{TALKED[last['topic']]}。"
                    return Decision("project", fact + "只说这次进度，不编情节。", ids, studio_proofs=(last["seal"],)), ""
            elif "你" in text and location:
                eligible = [
                    row
                    for row in self.notes[item["id"]]
                    if when[0] <= parse_time(row["at"], self.now).date() <= when[1]
                ]
                if eligible:
                    last = eligible[-1]
                    fact = f"那段时间新读了 {len(eligible)} 页，{last['at'][:10]} 读到第 {last['page']} 页。"
                    return Decision("project", fact + "只说自己的进度，不编内容。", self.message_ids(last),
                                    studio_proofs=(self.anchor(item, last["page"]),)), ""
            return Decision("project", "这段时间没有对得上的共读进度，不借用后来的页数。", missing="period"), ""
        if location or not page or re.search(r"结局|剧透|最后", text):
            proofs = [self.anchor(item, own) if own else item_proof(item)]
            if partner:
                proofs.append(bookmark_proof(item, partner))
            if joint:
                proofs.append(joint["seal"])
            fact = (
                f"书房这一篇一共 {count} 页。你自己读了 {own} 页。"
                + (f"搭档自己标记读到第 {partner} 页。" if partner else "搭档没有登记书签，不知道他读到哪。")
                + (
                    f"最近一起聊的是第 {joint['page']} 页的{TALKED[joint['topic']]}。"
                    if joint
                    else "还没有可核对的共读讨论。"
                )
            )
            return Decision(
                "project",
                fact + "只答问到的进度，没登记不等于没看。不要编书名、情节或结局。",
                tuple(dict.fromkeys((*self.s.proof(item), *(joint or {}).get("pair", ())))),
                studio_proofs=tuple(proofs),
            ), ""
        old = self.match(item, page)
        topic = (
            "echo"
            if re.search(r"重复|呼应|相像|联想|前面", text)
            else "turn"
            if re.search(r"换|改|转折|读法|想法|怎么看", text)
            else "pause"
        )
        note = self.notes[item["id"]][page - 1]
        # 对话中只给不含原文的形式观察。原页和摘句要在书房里看。
        if topic == "echo":
            detail = "只在前面双方都读过的部分找呼应。" if page > 1 else "第一页还没有可对照的前页。"
        elif topic == "turn":
            detail = LENSES[note["lens"]].again
        else:
            detail = _pause(
                self._book(item)[page - 1], note["quote"], sentence(self._book(item)[page - 1], note["quote"])
            )
        fact = (
            f"书房第 {page} 页双方都读到了，聊这一页的{TALKED[topic]}。{detail}"
            "只说读法，原句留在书房，不编情节书名或下一页。"
        )
        key = "" if old else Exchange(item["id"], page, topic, self.anchor(item, page))
        proofs = (self.anchor(item, page), bookmark_proof(item, page)) + ((old["seal"],) if old else ())
        return Decision("project", fact, self.message_ids(note), studio_proofs=proofs), key

    def delivered(self, exchange, reply, reply_id, user_id):
        """有问题且实际答到它，才算聊过。失败、泛泛应声和撤回不增加共同进度。"""
        item = next((it for it in self.s.items if it["id"] == exchange.item), None)
        if (
            not item
            or not self.available(item)
            or not self.s.current()
            or not 1 <= exchange.page <= self.limit(item)
            or self.match(item, exchange.page)
            or self.anchor(item, exchange.page) != exchange.seal
            or _DENIAL.search(reply)
            or not _ANSWER[exchange.topic].search(reply)
            or any(page_number(p) != exchange.page for p in _MARK.findall(reply))
        ):
            return False
        proof = self.s.portfolio.message((user_id, reply_id))
        if not proof or proof[2]["content"] != reply:
            return False
        checked = self.cue(proof[1]["content"])
        if not checked or checked[1] != exchange:
            return False
        self.add(item, exchange.page, exchange.topic, proof=proof[0])
        return True
