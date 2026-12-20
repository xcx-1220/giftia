"""从有来源的相处片段整理经历与自我认识。只输出有限的描述，不复制对话正文。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import re

from .appraisal import TOPICS
from .associations import period

TASTES = {
    "finish": ("ending", "想把结局看完"), "open_end": ("ending", "偏爱有讨论余地的结局"),
    "happy_end": ("ending", "偏爱圆满的结局"), "tea": ("tea", "喜欢茶"),
    "story": ("story", "想动笔创作"), "music": ("music", "对音乐感兴趣"),
}
LESSONS = {
    "opinion": "面对不同意见或受邀直说时，你表达过自己的选择",
    "open": "你先有点犹豫，在他愿意听之后又多说了一点",
    "initiate": "你先发出过邀请，对方也愿意接下去",
    "repair": "你们经历了误会，也有过互相解释和缓和",
}
TYPES = ("工作", "情景", "语义", "情感", "程序性", "前瞻", "自传体")


@dataclass(frozen=True)
class Moment:
    at: datetime
    sources: tuple[int, ...]
    kind: str
    summary: str
    topic: str = ""
    key: str = ""


@dataclass
class Story:
    moments: list[Moment] = field(default_factory=list)
    tastes: dict[str, list[Moment]] = field(default_factory=dict)

    def notice(self, mind, event):
        u, own, at = event.user, event.own, event.at
        if u.blocked:
            return
        topic = u.topic or own.topic

        def add(kind, summary, sources=event.sources, key="", subject=topic):
            record = Moment(at, sources, kind, summary, subject, key)
            self.moments.append(record)
            return record

        # 取消和更正会使先前的打算失效，回放时不能把作废的说法当成历史事实。
        for w in mind.wishes.values():
            if event.sources[-1] != w.sources[-1]:
                continue
            self.moments = [x for x in self.moments if x.topic != w.topic or x.kind != "前瞻"]
            if w.status == "dismissed":
                self.moments = [x for x in self.moments if x.topic != w.topic]
                self.tastes.pop("ending" if w.topic in ("film", "book") else w.topic, None)
            elif w.status == "completed" and w.confirmed:
                add("情景", "他确认你们约好的事已经收尾，内容是" + TOPICS[w.topic].activity,
                    w.sources, "completed", w.topic)
            elif w.confirmed and w.active:
                add("前瞻", "双方说好过" + TOPICS[w.topic].activity, w.sources, "agreement", w.topic)
        if u.act in ("dismiss", "correct") or "放下" in u.tags:
            return
        if "跳过结尾" in u.tags:
            add("情景", "他曾提过不想看到结尾的想法，别把它概括成永久偏好", key="ending", subject="book")
        if "改读结尾" in u.tags:
            self.moments = [m for m in self.moments if m.key != "ending"]
        if "珍藏" in u.tags:
            add("情景", "他提到想留住当时的片刻，具体细节以仍可见的原话为准", key="keepsake")
        if u.hurt and own.apologize:
            add("情感", "他指出你理解得不对，你为此道过歉", key="hurt")
        elif u.affects and own.stated:
            add("情感", "你曾回应他的心情，也亲口表达过" + "、".join(own.stated[:2]), key="feeling")
        for key, rows in mind.observations.items():
            if rows and rows[-1].level > 0 and rows[-1].sources[-1] == event.sources[-1]:
                detail = "，" + own.point if key == "opinion" and own.point else ""
                add("自传体", LESSONS[key] + detail, rows[-1].sources, key)
        if "反证" in u.tags or "请别概括" in u.tags:
            self.tastes.clear()
        elif own.abandoned or own.refuse:
            if topic in ("book", "film"):
                self.tastes.pop("ending", None)
            elif topic:
                self.tastes.pop(topic, None)
            elif own.abandoned:
                self.tastes.clear()
        elif own.taste:
            domain, phrase = TASTES[own.taste]
            rows = self.tastes.setdefault(domain, [])
            if rows and rows[-1].key != own.taste:
                rows.clear()
            if not rows or rows[-1].at.date() != at.date():
                rows.append(Moment(at, event.sources, "自传体", phrase, topic, own.taste))

    def answer(self, mind, text, user, now, decision):
        """回顾时只给经过核对的片段。没有依据时保留原先的谨慎回答。"""
        from .psyche import Decision, evidence
        if user.blocked or user.hurt or user.pressure or user.quiet or user.act in ("correct", "dismiss", "defer"):
            return decision
        previous = mind.recent(now)
        follow = user.ask_proof and previous and (previous.user.ask_self or previous.user.ask_relation
                                                  or previous.user.ask_taste or previous.user.ask_past)
        reflect = user.ask_self or (follow and previous.user.ask_self)
        taste = user.ask_taste or (follow and previous.user.ask_taste)
        if not (reflect or taste or user.ask_past or follow):
            return decision
        if decision.action not in ("", "reflect", "uncertain", "relate", "frank"):
            return decision
        if "反证" in user.tags or "请别概括" in user.tags:
            return Decision("reconsider", "认真听清反例，先修正自己的理解，不为以前的概括找借口。")

        window = period(text, now)

        def visible(item):
            return ((not window or window[0] <= item.at.date() < window[1])
                    and (not user.topic or item.topic == user.topic))

        if taste:
            groups = [[m for m in group if visible(m)] for group in self.tastes.values()]
            groups = [group for group in groups if group]
            if not groups:
                return Decision("uncertain", "可以谈当下的选择和理由，没有证据时别声称一贯如此。")
            rows = max(groups, key=lambda g: (len(g) >= 2, g[-1].at))
            lead = ("不同日子里你几次表达过同样的偏好。" if len(rows) > 1 else
                    "只说过一次，适合谈当时的倾向，不能断言一直如此。")
            selected = rows[-2:]
            action = "preference"
        elif reflect:
            selected = []
            single = []
            for key in LESSONS:
                support = {r.sources for r in mind.learned(key)}
                found = [m for m in self.moments if m.key == key and m.sources in support and visible(m)]
                if len({m.at.date() for m in found}) >= 2:
                    selected = found[-2:]
                    break
                if rows := mind.observations.get(key):
                    last = rows[-1]
                    if last.level > 0:
                        single.extend(m for m in self.moments if m.key == key and m.sources == last.sources and visible(m))
            if not selected and single:
                last = max(single, key=lambda item: item.at)
                lead = "用这次选择举例，不重复上轮的概括。" if follow else "还没有足够的经历概括稳定变化。可以只说这一次，"
                return Decision("glimpse", lead +
                                f"{last.at:%Y年%m月%d日}，{last.summary}。不要把它推成一贯如此。", last.sources)
            if not selected:
                return (decision if not follow and not window and not user.topic else
                        Decision("uncertain", "这段范围里缺少能说明稳定变化的例子，不编经历。"))
            lead = decision.cue if decision.action == "reflect" else "可以用下面两次相处说明你自己的变化。"
            action = "reflect"
        else:
            rows = [m for m in self.moments if m.kind != "前瞻" and visible(m)]
            if re.search(r"误会|和好|道歉", text):
                rows = [m for m in rows if m.key in ("repair", "hurt")]
            if re.search(r"完成|一起做|共同做", text):
                rows = [m for m in rows if m.key == "completed"]
            if re.search(r"心情|感受", text):
                rows = [m for m in rows if m.kind == "情感"]
            if not rows:
                return Decision("uncertain", "可核对的片段还不够。不要编第一次、具体日期、结果或共同经历。")
            selected = rows[:1] if re.search(r"第一次|最初|最早", text) else rows[-2:]
            lead = "只回忆仍能核对的片段，最早能找到的一次不一定是第一次。"
            action = "reminisce"
        facts = "。".join(f"{m.at:%Y年%m月%d日}，{m.summary}" for m in selected)
        return Decision(action, lead + " 可参考的经历仅供组织回答，不用报日期或照念。" + facts + "。",
                        evidence(*(m.sources for m in selected)))

    def views(self, mind, *, recent=(), memories=(), habits=()):
        """按用途查看同一份可见资料。调用者只传已通过当前视角过滤的记录。"""
        views = {key: [] for key in TYPES}
        views["工作"] = list(recent)
        views["程序性"] = [h for h in habits if h.get("kind") in ("interaction_feedback", "habit", "ritual")]
        for m in memories:
            kind = m.get("quality_kind")
            views["语义" if kind in ("preference", "fact", "profile") else "情景"].append(m)
            if m.get("emotion"):
                views["情感"].append(m)
        for m in self.moments:
            if m.kind == "前瞻" and (m.topic not in mind.wishes or not mind.wishes[m.topic].active):
                continue
            if m.kind == "自传体" and not any(t.sources == m.sources for t in mind.learned(m.key)):
                continue
            views[m.kind].append(m)
        for group in self.tastes.values():
            if len(group) >= 2:
                views["自传体"].extend(group)
        views["前瞻"].extend(w for w in mind.wishes.values() if w.active and not w.confirmed)
        return views
