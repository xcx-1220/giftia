"""纪念角只持有引用。她在收尾时提出一稿，搭档点选同一件后才摆上。"""

from __future__ import annotations

import re
from copy import deepcopy

from . import crafts
from .hobbies import selected, status, versions
from .life_journal import parse_time
from .projects import find_step
from .provenance import fingerprint
from .psyche import Decision

KEY = "keepsakeV1"


def invitation(p):
    """明确挑出一处，过后仍愿意给它留个位置。光是按下置顶、完成或改得更规整都不算。"""
    pick = find_step(p, "keep")
    if not pick or not pick.get("lean") or not find_step(p, "compare"):
        return ""
    if not (pick.get("protected") or find_step(p, "rediscover")):
        return ""
    detail = {
        "melody": "这句的起伏",
        "weave": "这几针的疏密",
        "nonogram": "这道题落笔的地方",
    }[p["kind"]]
    return f"我还挺喜欢{detail}。我想把第 {pick['number']} 稿摆在纪念角。"


class Corner:
    def __init__(self, hobbies):
        self.h = hobbies

    @property
    def enabled(self):
        return self.h.data.get("keepsakesEnabled", True) is True

    def offer(self, p):
        if not self.enabled or not self.h.available or status(p) != "finished":
            return None
        last = p["steps"][-1]
        if last.get("offer") and selected(p) and self.h.disclose(p):
            return dict(number=selected(p), note=last["offer"])

    def stamp(self, stored):
        return fingerprint(self.h.s.key, KEY, {k: v for k, v in stored.items() if k != "seal"})

    def maintain(self):
        """撤回依据就解除展示。来源临时暂停时保留选择，只在重新核实后显示。"""
        record = self.h.data.get(KEY)
        if record is None:
            return
        try:
            p = self.h.index[record["id"]]
            last = p["steps"][-1]
            if (
                self.enabled
                and type(record["number"]) is int
                and record["number"] == selected(p)
                and last["kind"] == "finish"
                and last.get("offer")
                and record["offered"] == last["seal"]
                and record["seal"] == self.stamp(record)
                and parse_time(record["at"], self.h.now) >= parse_time(last["at"], self.h.now)
            ):
                return
        except (KeyError, TypeError, ValueError, IndexError):
            pass
        self.h.data.pop(KEY, None)

    def view(self):
        self.h.s.require_access()
        record = self.h.data.get(KEY)
        if not record or parse_time(record["at"], self.h.now) > self.h.now:
            return None
        p = self.h.index[record["id"]]
        if offer := self.offer(p):
            number = offer["number"]
            return dict(
                id=p["id"],
                title=self.h.title(p),
                kind=p["kind"],
                number=number,
                hint=f"第 {number} 稿 · 一起选的",
                at=record["at"],
                artifact=deepcopy(versions(p)[number - 1]["artifact"]),
            )

    def change(self, command, stale):
        h = self.h
        if h.quarantined or type(command.get("allow")) is not bool:
            raise ValueError
        fields = {"action", "version", "allow"}
        allow = command["allow"]
        if command["action"] == "keepsakes":
            if set(command) != fields:
                raise ValueError
            h.data["keepsakesEnabled"] = allow
            if not allow:
                h.data.pop(KEY, None)
        else:
            if (
                set(command) != fields | {"id", "number"}
                or not isinstance(command["id"], str)
                or type(command["number"]) is not int
            ):
                raise ValueError
            if not (p := h.index.get(command["id"])) or not (offer := self.offer(p)):
                raise stale
            if offer["number"] != command["number"]:
                raise ValueError
            existing = h.data.get(KEY)
            if bool(existing and existing["id"] == p["id"]) == allow:
                raise ValueError
            if allow:
                data = dict(
                    id=p["id"], number=command["number"], offered=p["steps"][-1]["seal"], at=h.now.isoformat()
                )
                h.data[KEY] = dict(data, seal=self.stamp(data))
            else:
                h.data.pop(KEY)
        h.dirty = True

    def cue(self, text):
        titles = re.findall(r"《([^《》]+)》", text)
        text = re.sub(r"《[^《》]+》", "这件", text)
        if (
            len(text) > 62
            or not re.search(r"纪念角|纪念一角", text)
            or re.search(
                r"假如|如果|帮我|不要|取消|收回|关掉|关闭|放上|摆上|换掉|别人|他们|重做|开关|怎么用|翻译|[「」“”《》]",
                text,
            )
            or not re.search(r"什么|哪|看看|有吗|还在|有没|第几|摆着|摆了|放了|放着|还有|是啥|那件", text)
        ):
            return None
        if re.search(r"昨天|前天|上周|曾经|上次|以前|过去|之前|何时|什么时候|多久|几天|上个?月", text):
            return Decision("project", "只能核对纪念角当下的陈列，没法确认过去的时间。", missing="period")
        if (
            not titles
            and re.search(r"你.{0,7}想|愿意|打算|希望放", text)
            and not re.search(r"现在|为什么|摆着|那件", text)
        ):
            invited = [p for p in self.h.public() if self.offer(p)]
            if not invited:
                return Decision("project", "眼下没有提出过想摆的一稿，不擅自替搭档做决定。", missing="work")
            p = max(invited, key=lambda item: item["steps"][-1]["at"])
            n = selected(p)
            fact = f"你自己愿意把「{self.h.title(p)}」的第 {n} 稿摆在纪念角。"
            proof = fingerprint("offer", p["steps"][-1]["seal"])
            if (self.view() or {}).get("id") == p["id"]:
                fact += "你们都选过这一稿，它现在已经在纪念角了。"
                proof = self.h.data[KEY]["seal"]
            else:
                fact += "这只是你的意愿，还没有摆上去。不催他操作。"
            return Decision("project", fact, self.h.source_ids(p), studio_proofs=(proof,))
        if not (item := self.view()):
            return Decision(
                "project", "现在没有可以展示的纪念角作品。别拿书桌上的稿子、合稿或礼物来代替。", missing="work"
            )
        if titles and (len(titles) != 1 or titles[0] not in (item["title"], item["title"].split(" · ")[0])):
            return Decision("project", "提到的题名和纪念角这一份对不上。不用别的版本代答。", missing="work")
        p = self.h.index[item["id"]]
        number = item["number"]
        piece = item["artifact"]
        first = versions(p)[0]["artifact"] if number > 1 else None
        if re.search(r"为什么|理由|喜欢|选它|选中", text):
            detail = find_step(p, "keep")["note"]
        else:
            detail, _ = crafts.talking_point(first, piece, kept=number > 1)
        fact = (
            f"纪念角现在摆着「{item['title']}」的第 {number} 稿。{detail}"
            "你自己做的这一稿，两人都选了展示。别说成一起创作的，也不推测他的理由。"
        )
        return Decision("project", fact, self.h.source_ids(p), studio_proofs=(self.h.data[KEY]["seal"],))
