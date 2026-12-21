"""单写入者的日常活动账本。实做的活动、想分享、已经说到、主动送达分别记账。"""
from __future__ import annotations

from datetime import datetime, timedelta
import json
import re

from .appraisal import perceive, topic_of
from .clock import timestamp_in_view
from .inner_life import UNEASY
from .library import LIBRARY, verified
from . import margins, notebook
from .outreach import OutreachPlan, in_quiet_hours
from .psyche import Decision, HALF_LIFE
from .routine import ASK, TOPICS, WELCOME, activity, controls, describe, due_slots, rhythm

MAX_RECORDS = 64
INTEREST = re.compile(r"我(?:也|还|特别|很|挺|真的|有点|蛮)*(?:喜欢|想听|想看看|感兴趣)|有意思|好有趣|太有趣|好可爱|讲下去|再来一(?:个|首)|下次还想|下次也给我")
DISINTEREST = re.compile(r"没意思|不(?:太|是很|怎么|那么)?(?:喜欢|感兴趣|想听|有意思)|无聊透了|换个话题|聊点别的|有点腻|又是这个")
LESSONS = (
    (r"水温|泡茶|浸泡", "茶桌", "只改变水温时，还需要让哪些条件相同？"),
    (r"书名|小说|写作|结局", "写作", "换一个结尾会改变对前文的理解吗？"),
    (r"摄影|快门|相机", "摄影", "想留住运动的瞬间，哪一个参数值得先弄懂？"),
    (r"星星|星空|月亮|天文", "天文", "怎样分开自己看见的现象和对它的解释？"),
    (r"音乐|旋律|节奏", "音乐", "只改变节奏，听起来会有什么不同？"),
    (r"程序|编程|算法", "编程", "有没有最小的例子能检验这个说法？"),
)


def parse_time(value, now):
    try:
        return timestamp_in_view(value, now)
    except (TypeError, ValueError, OverflowError):
        return None


def _empty():
    return {"start": "", "last": "", "records": [], "progress": {}, "serial": 0,
            "rules": {}, "sent": {}, "unanswered": 0, "interest": "book"}


class Journal:
    def __init__(self, state, owner: str, floor: int, now: datetime):
        if state.scope != "private" or state.subject or not owner:
            raise ValueError("只有搭档私聊拥有这份日常记录")
        self.state, self.store, self.owner, self.floor, self.now = state, state.store, owner, floor, now
        self.instance = state.instance
        self.key = "daily:v1:" + state.key
        self.data = _empty()
        try:
            saved = json.loads(self.store.state_get(self.key, "{}"))
        except (ValueError, TypeError):
            saved = {}
        if (isinstance(saved, dict) and all(isinstance(saved.get(k), type(v)) for k, v in self.data.items())
                and type(saved["serial"]) is int and type(saved["unanswered"]) is int):
            self.data = saved
        self.data["records"] = [r for r in self.data["records"][-MAX_RECORDS:] if isinstance(r, dict)
                                and isinstance(r.get("id"), int) and isinstance(r.get("note"), str)
                                and r.get("kind") in ("read", "practice", "write", "workshop", "card", "lesson", "reflect", "rest")
                                and isinstance(r.get("sources", []), list)
                                and all(type(i) is int and 0 < i <= 2**63-1 for i in r.get("sources", []))
                                and (r.get("kind") not in ("read", "practice") or verified(r))]
        written = self.data.get("margin_versions", {})
        self.data["margin_versions"] = {k: v for k, v in written.items() if k in margins.NOTES
                                        and isinstance(v, str) and len(v) == 16} if isinstance(written, dict) else {}
        self.data.setdefault("projects", {})
        self.data["reactions"] = [r for r in self.data.get("reactions", [])[-24:]
                                  if isinstance(r, list) and len(r) >= 3 and r[0] in TOPICS
                                  and all(type(i) is int and 0 < i < 2**63 for i in r[1:])]
        self.data["records"] = [r for r in self.data["records"] if not r.get("reread") or (
            isinstance(r["reread"], str) and r["reread"] in LIBRARY and r.get("version") == LIBRARY[r["reread"]].version)]
        self._valid = self._influence = None
        self._reactions = None

    def save(self):
        self.store.state_set(self.key, json.dumps(self.data, ensure_ascii=False, separators=(",", ":")))

    def live(self):
        if self._valid is not None:
            return self._valid
        ids = {i for r in self.data["records"] for i in r.get("sources", [])}
        ids.update(r["reply"] for r in self.data["records"] if type(r.get("reply")) is int)
        ids.update(i for r in self.data["reactions"] for i in r[1:])
        game = self.data.get("game", {})
        if isinstance(game, dict):
            ids.update(game[key] for key in ("input", "reply") if type(game.get(key)) is int)
        ids.update(v[1] for v in self.data["rules"].values() if isinstance(v, list) and len(v) > 1 and type(v[1]) is int)
        ids = sorted(i for i in ids if self.floor < i <= 2**63-1)
        self._valid = {}
        if ids:
            forgotten = self.store.forgotten_sources(self.instance, "private", "")
            for offset in range(0, len(ids), 200):
                for m in self.store.messages_by_ids(ids[offset:offset+200]):
                    at = parse_time(m["ts"], self.now)
                    if (m["instance_no"] == self.instance and m["scope"] == "private" and not m["subject_id"]
                            and m["id"] not in forgotten and not m["recalled"] and at and at <= self.now
                            and (m["role"] == "assistant" or (m["role"] == "user" and m["speaker_id"] == self.owner))
                            and m["session_id"].startswith(f"i{self.instance}-m-")):
                        self._valid[m["id"]] = m
        return self._valid

    def rules(self, at=None):
        rules = {}
        live = self.live()
        for key, source in self.data["rules"].items():
            if not isinstance(source, list) or len(source) != 2 or type(source[1]) is not int:
                continue
            row = live.get(source[1])
            # “别主动联系”是由用户操作的关闭开关。原话离开窗口也不能自动恢复推送。
            if key == "contact" and source[0] == "stop":
                rules[key] = "stop"
            elif row and (at is None or parse_time(row["ts"], self.now) <= at):
                rules[key] = source[0]
        return rules

    def visible(self, mind=None, *, retain_paused=False):
        live = self.live()
        rules = self.rules()
        proof = (margins.evidence(mind, self.now)
                 if mind and any(r.get("margin") for r in self.data["records"]) else None)
        return [r for r in self.data["records"] if all(i in live for i in r.get("sources", ()))
                and rules.get(r.get("context")) not in ("mute", "abandon")
                and (not r.get("margin") or (margins.valid(r, self.data, proof)
                     and (retain_paused or (not margins.paused(rules) and rules.get(r.get("context")) != "pause"))))
                and (t := parse_time(r.get("processed"), self.now)) and t <= self.now]

    def reactions(self, at=None):
        """复核她上次确实讲过的活动和紧接着的回应。新回应覆盖旧回应，影响逐日减弱。"""
        at = at or self.now
        if at == self.now and self._reactions is not None:
            return self._reactions
        live = self.live()
        bias = {}
        for topic, reply_id, user_id, *sources in self.data["reactions"]:
            if not all(i in live for i in (reply_id, user_id, *sources)):
                continue
            reply, row = live[reply_id], live[user_id]
            if reply["role"] != "assistant" or row["role"] != "user" or reply_id >= user_id:
                continue
            when = parse_time(row["ts"], self.now)
            age = (at - when).total_seconds() / 86400
            if not 0 <= age < 14 or not timedelta() <= when - parse_time(reply["ts"], self.now) <= timedelta(hours=3):
                continue
            text = row["content"]
            if len(text) > 100 or text.rstrip().endswith(("?", "？")):
                continue
            signal = perceive(text, when)
            if (signal.blocked or (signal.topic and signal.topic != topic)
                    or signal.hurt or signal.pressure or signal.repair):
                continue
            sign = -1 if DISINTEREST.search(text) else 1 if INTEREST.search(text) else 0
            if sign:
                bias[topic] = sign * (1 - age / 14)
        if at == self.now:
            self._reactions = bias
        return bias

    def influence(self, mind):
        """最近实际处理的活动可以留下微弱余韵，不覆盖更强烈的对话感受。"""
        rules = self.rules()
        if rules.get("all") == "pause":
            return
        for record in reversed(self.visible(mind)):
            key = record.get("feeling")
            if key not in HALF_LIFE or rules.get(record["topic"]) in ("pause", "mute", "abandon"):
                continue
            at = parse_time(record["processed"], self.now)
            if (self.now - at).total_seconds() > 6 * 3600:
                break
            if mind.feelings_at(self.now).get(key, 0) >= .32:
                return
            mind.feel(key, at, tuple(record.get("sources", ())), "activity", .32)
            self._influence = record
            return

    def lessons(self):
        rows = self.store.context_messages(self.instance, f"i{self.instance}-m-", "private", "", 80)
        forgotten = self.store.forgotten_sources(self.instance, "private", "")
        lessons = []
        for row in rows:
            if (row["role"] != "user" or row["speaker_id"] != self.owner or row["id"] <= self.floor
                    or row["id"] in forgotten or not re.search(r"我教你|告诉你一个知识|给你讲个知识|分享个知识|小知识", row["content"])):
                continue
            at = parse_time(row["ts"], self.now)
            if not at or at > self.now or perceive(row["content"], at).blocked:
                continue
            for pattern, subject, _ in LESSONS:
                if re.search(pattern, row["content"]):
                    lessons.append((at, row["id"], subject))
                    break
        return lessons

    def due(self):
        last = parse_time(self.data["last"], self.now)
        return due_slots(last, self.now) if last and last < self.now else []

    def advance(self, mind, *, occupied=False):
        slots = self.due()
        if not slots:
            return []
        start = parse_time(self.data["start"], self.now)
        if not start:
            return []
        data = self.data
        data["records"] = self.visible(mind, retain_paused=True)
        lessons = self.lessons()
        made = []
        for slot in slots:
            rules = self.rules(slot)
            data["last"] = slot.isoformat()
            if occupied and slot == slots[-1]:
                # 书房占用了这次空闲，不同时再完成一项日常。
                continue
            number = (slot.date() - start.date()).days + 1
            record = activity(data, slot, mind, rules, number, lessons, self.reactions(slot))
            if not record:
                continue
            data["serial"] += 1
            record.update(id=data["serial"], slot=slot.isoformat(), processed=self.now.isoformat())
            if record.get("margin"):
                data["margin_versions"][record["margin"]] = record["version"]
            if record.get("work"):
                data["progress"][record["work"]] = {k: record[k] for k in ("version", "page")}
            if record["kind"] == "lesson":
                data["studied"] = (data.get("studied", []) + record["sources"])[-80:]
                question = next(q for _, subject, q in LESSONS if record["subject"] == subject)
                record["note"] = "根据他提过的" + record["subject"] + "知识写了一道复习题。" + question
            if record["kind"] in ("read", "practice", "write", "workshop"):
                data["interest"] = record["topic"]
            data["records"].append(record)
            data["records"] = data["records"][-MAX_RECORDS:]
            made.append(record)
        self._valid = self._reactions = None
        self.save()
        return made

    def record_turn(self, text, user_id, reply, reply_id, candidate, action=""):
        data = self.data
        if not data["start"]:
            data["last"] = data["start"] = self.now.isoformat()
            data["first"] = user_id
        data["unanswered"] = 0
        data["last_user"] = self.now.isoformat()
        settings = controls(text, self.now)
        u = perceive(text, self.now)
        prior = data.pop("last_shared", 0)
        # 一句感想或询问有没有新篇，不会把刚刚说过的篇目换掉。原回复仍须可见且在半小时内。
        anchor = data.pop("margin_follow", 0)
        if action in ("note_response", "no_new_note") and (prior or anchor):
            data["margin_follow"] = prior or anchor
        if prior and not u.blocked and (INTEREST.search(text) or DISINTEREST.search(text)):
            for row in self.visible():
                if row["id"] != prior or row["topic"] not in TOPICS:
                    continue
                if (original := self.live().get(row.get("reply"))) and self.mentions(row, original["content"]):
                    observation = [row["topic"], original["id"], user_id, *row.get("sources", ())]
                    data["reactions"] = (data["reactions"] + [observation])[-24:]
                    break
        if "改读结尾" in u.tags:
            data["records"] = [r for r in data["records"] if not (
                r["kind"] == "reflect" and r["topic"] == "book" and r.get("margin", "end") == "end")]
        if u.act == "dismiss" and not u.topic and not settings:
            previous = data.get("shared_topic")
            if previous and previous in TOPICS:
                settings.append((previous, "mute"))
        for topic, choice in settings:
            data["rules"][topic] = [choice, user_id]
        if settings or action in ("reset_habits", "owner_revision", "release_choice"):
            self.store.invalidate_studio()
        if action != "hint":
            data.pop("game", None)
        if candidate:
            for item in data["records"]:
                if item["id"] == candidate and self.mentions(item, reply):
                    item["reply"] = reply_id
                    data["last_shared"] = candidate
                    data["shared_topic"] = item["topic"]
                    if action == "puzzle" and item.get("answer") and notebook.contains_clue(item, reply):
                        data["game"] = {"id": candidate, "input": user_id, "reply": reply_id}
        self.save()

    @staticmethod
    def mentions(item, reply):
        if item.get("margin"):
            return margins.mentions(item, reply)
        if item.get("answer") and item.get("step") == 3:
            return notebook.contains_clue(item, reply)
        if item.get("work") in LIBRARY:
            work = LIBRARY[item["work"]]
            if work.title in reply or work.pages[item["page"]-1].detail in reply:
                return True
        return (topic_of(reply) == item["topic"] or any(token in reply for token in re.findall(
                r"灯泡|站长|售票员|鱼缸|小鱼|地图册|橡皮|候车室|复习题|虚拟书签|车票|书签|旧灯|空白|逗号|小卡片", item["note"])))

    def can_share(self, item):
        if item["kind"] == "rest" or item.get("delivered"):
            return False
        if original := self.live().get(item.get("reply")):
            if self.mentions(item, original["content"]):
                return False
        return (self.rules().get(item["topic"]) not in ("mute", "pause", "abandon")
                and self.reactions().get(item["topic"], 0) > -.5)

    def candidate(self, text, u, mind, decision):
        if u.blocked or u.hurt or u.pressure or u.repair or u.quiet or UNEASY.intersection(u.affects):
            return decision, 0
        rules = self.rules()
        change = controls(text, self.now)
        if change:
            if ("contact", "stop") in change:
                return Decision("stop_contact", "接受他不想被主动打扰的要求。私聊自动联系将暂停，不劝他改变主意。"), 0
            if ("contact", "allow") in change:
                return Decision("contact", "他愿意恢复主动交流。只说明自己的打算，实际发送仍受订阅、设置和时段限制。"), 0
            if any(x[1] in ("pause", "abandon", "mute") for x in change):
                return Decision("pause_activity", "尊重暂停或停止的意思，收住话题，不提前讲后面的内容。"), 0
            return Decision("plan_activity", "可以把这件事放回接下来的打算里，不把尚未进行的事说成完成。"), 0
        if u.act in ("dismiss", "defer", "correct") or "放下" in u.tags or rules.get("all") == "pause":
            return decision, 0
        records = self.visible(mind)
        can_discuss = decision.action not in ("correct", "recall", "clarify", "complete", "mend", "boundary", "disclose")
        if can_discuss:
            if note := margins.answer(text, records, self.data, self.live(), self.now, rules):
                return note
        if rules.get("play") not in ("mute", "abandon", "pause"):
            if play := notebook.puzzle(text, self.now, self.data, self.live(), records, self.can_share):
                return play
        if can_discuss:
            if answer := notebook.reading(self.data, text, records, rules):
                return answer
        if decision.action in ("", "uncertain") and (plan := notebook.future(self.data, text, records, rules, u)):
            return plan
        if self._influence and u.ask_feeling and decision.action == "mood":
            feeling = self._influence["feeling"]
            moods = mind.feelings_at(self.now)
            if moods and feeling == max(moods, key=moods.get):
                return Decision("mood", "你自己刚才有一点" + feeling + "，起因是" + describe(self._influence)
                                + "。只说自己的感受，不把它归因于他。", decision.sources), self._influence["id"]
        direct = bool(ASK.search(text))
        if not direct and decision.action:
            return decision, 0
        if direct:
            topic = u.topic
            if re.search(r"读到|在读|读了|读完|那本|小说|看书|看完", text):
                topic = "book"
            if re.search(r"你写|诗|小卡片|写了什么", text):
                topic = "story"
            rows = [r for r in records if (not topic or r["topic"] == topic)
                    and rules.get(r["topic"]) not in ("mute", "abandon")]
            if topic == "book" and re.search(r"读到|读了|看完|读完|哪一段", text):
                rows = [r for r in rows if r.get("work") or r.get("project")]
            if "昨天" in text:
                rows = [r for r in rows if parse_time(r["processed"], self.now).date() == (self.now - timedelta(days=1)).date()]
            if not rows:
                return Decision("no_activity", "还没有这段活动可供核对。可以说想做的事，不声称已经读过、写完或去过。"), 0
            selected = rows[-1]
        else:
            last = parse_time(self.data.get("last_user"), self.now)
            reunion = WELCOME.fullmatch(text.strip()) and last and self.now - last >= timedelta(hours=16)
            if (not u.invited and not reunion) or mind.busy or rhythm(self.now).resting:
                return decision, 0
            if u.invited and not u.topic and any(item["kind"] == "self_interest"
                                                 for item in self.state.items(self.now, self.floor)):
                return decision, 0
            if u.topic and not any(item["topic"] == u.topic for item in records):
                return decision, 0
            rows = [r for r in records if self.can_share(r) and (not u.topic or r["topic"] == u.topic)]
            if reunion:
                rows = [r for r in rows if r["kind"] in ("reflect", "card")]
            if not rows:
                return decision, 0
            bias = self.reactions()
            selected = max(rows, key=lambda r: (r["kind"] == "reflect", r["kind"] == "card",
                                                 r["id"] + 6 * bias.get(r["topic"], 0)))
        cue = ("只取一个细节，自然地说，不汇报流程。虚拟生活中的实际记录如下。"
               + describe(selected) + "。不要补写未读部分、现实感官或真实外出。")
        return Decision("activity", cue, tuple(selected.get("sources", ()))), selected["id"]

    def outreach(self, plan, settings, mind, *, force=False):
        """原有配额、时段、接收方和送达判据由调用者继续执行。这里永不发送。"""
        if not self.data["start"]:
            return plan
        rules = self.rules()
        if rules.get("contact") == "stop":
            return None
        count = self.data["unanswered"]
        sent = parse_time(self.data["sent"].get("at"), self.now)
        if not force and (count >= 3 or (count and sent and self.now - sent < timedelta(hours=24 if count == 1 else 72))):
            return None
        if not force and mind.busy:
            return None
        if plan and plan.reason not in ("mood_share", "missing_you"):
            return plan
        if (not settings.outreach.enabled or settings.outreach.target not in ("owner", "both")
                or in_quiet_hours(settings, self.now) or rules.get("all") == "pause"):
            return plan
        last = parse_time(self.data.get("last_user"), self.now)
        if not last or self.now - last < timedelta(hours=max(6, settings.outreach.mood_share_min_idle_hours)):
            return plan
        if not plan and rules.get("contact") != "allow":
            return None
        if self.data["sent"].get("day") == self.now.date().isoformat():
            return None
        for item in reversed(self.visible()):
            # 页边记只在搭档回来后说，不能作为离线推送的新理由。
            if item.get("margin"):
                continue
            if item["kind"] not in ("card", "reflect", "write", "read", "workshop") or not self.can_share(item):
                continue
            if item.get("project") and item["step"] != 3:
                continue
            if item["kind"] == "read" and item["page"] != len(LIBRARY[item["work"]].pages):
                continue
            if self.now - parse_time(item["processed"], self.now) > timedelta(days=3):
                continue
            if count and self.data["sent"].get("topic") == item["topic"]:
                continue
            return OutreachPlan("activity", "有一件想分享的小事",
                                "只分享一个虚拟日常里的细节，不催回信，不编造现实经历。" + describe(item),
                                urgency=.35, activity_id=item["id"])
        return plan

    def delivered(self, plan):
        if not self.data["start"]:
            return
        number = getattr(plan, "activity_id", 0)
        topic = ""
        for item in self.data["records"]:
            if item["id"] == number:
                item["delivered"] = self.now.isoformat()
                topic = self.data["shared_topic"] = item["topic"]
        self.data["unanswered"] = min(self.data["unanswered"] + 1, 3)
        self.data["sent"] = {"at": self.now.isoformat(), "day": self.now.date().isoformat(), "topic": topic}
        self.save()
