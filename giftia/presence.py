"""同一份表达方案供文字、网页表情、动作和设备朗读使用。只保存有限的表演参数。"""
from dataclasses import dataclass, replace
from datetime import timedelta
import json
import re

from .appraisal import expressed
from .clock import timestamp_in_view
from .routine import rhythm

# 表情、动作、语速、音高、分句间隔（毫秒）、本轮可用的文字节奏。
STYLES = {
    "calm": ("blink", 1., 1., 180, ""),
    "bright": ("lift", 1.06, 1.06, 130, "让开心先露出来。接着说你最想一起庆祝的那个细节。"),
    "tender": ("nod", .94, 1.02, 235, "把话说轻一点，先说最想让他听见的一句，给他留点空白。"),
    "shy": ("aside", .96, 1.05, 265, "想一下再开口。一次短停顿就够，别用一串省略号替代想说的话。"),
    "curious": ("tilt", 1.04, 1.03, 150, "先给一个具体发现或猜想，别用连环提问把话题推回去。"),
    "quiet": ("settle", .89, .97, 320, "节奏放慢，日常闲聊用短句。陪伴可以到此为止，不用每次都追问。"),
    "firm": ("still", .98, .98, 205, "一句说清自己的位置，再说理由，不把分歧说成关系破裂。"),
    "thoughtful": ("tilt", .93, .99, 260, "先说眼下的体会，需要时再举一处有依据的例子，别复述整段经历。"),
}
GESTURES = frozenset(v[0] for v in STYLES.values())
FEELING = {"遗憾": "tender", "自豪": "bright", "顾虑": "thoughtful",
           "生气": "firm", "羞涩": "shy", "失落": "quiet", "悲伤": "quiet", "愧疚": "thoughtful",
           "担心": "tender", "好奇": "curious", "安心": "tender", "愉悦": "bright", "满足": "tender",
           "怀念": "thoughtful", "亲近": "tender", "期待": "curious", "恐惧": "quiet", "嫉妒": "shy"}


@dataclass(frozen=True)
class Presence:
    expression: str
    gesture: str
    pace: str
    # 只控制本次生成，不放到网页或历史记录里。
    direction: str = ""
    fixed: bool = False

    def public(self):
        _, rate, pitch, pause, _ = STYLES[self.expression]
        adjust = {"slow": -.06, "normal": 0., "quick": .03}[self.pace]
        return {"expression": self.expression, "gesture": self.gesture,
                "rate": round(rate + adjust, 2), "pitch": pitch, "pauseMs": pause + (60 if adjust < 0 else 0)}

    def finish(self, reply):
        if self.fixed:
            return self
        own = expressed(reply)
        key = next((FEELING[t] for t in own.stated if t in FEELING), "")
        if own.apologize:
            key = "thoughtful"
        if not key or key == self.expression:
            return self
        motion = "still" if self.gesture == "still" else STYLES[key][0]
        return replace(self, expression=key, gesture=motion)


def profiles(store, key):
    try:
        rows = json.loads(store.state_get("presence:v1:" + key, "[]"))
    except (ValueError, TypeError):
        return {}
    valid = {}
    for row in rows[-128:] if isinstance(rows, list) else ():
        if (isinstance(row, list) and len(row) == 4 and type(row[0]) is int
                and all(isinstance(x, str) for x in row[1:]) and row[1] in STYLES
                and row[2] in GESTURES and row[3] in ("slow", "normal", "quick")):
            valid[row[0]] = Presence(*row[1:])
    return valid


def keep(state, reply_id, profile):
    history = profiles(state.store, state.key)
    history[reply_id] = profile
    rows = [[mid, p.expression, p.gesture, p.pace] for mid, p in history.items()]
    state.store.state_set("presence:v1:" + state.key, json.dumps(rows[-128:], separators=(",", ":")))


def last_hour(recent, now):
    recent_turns = []
    for row in recent[-18:]:
        try:
            elapsed = now - timestamp_in_view(row["ts"], now)
        except (ValueError, TypeError):
            continue
        if timedelta() <= elapsed < timedelta(hours=1):
            recent_turns.append(row)
    return recent_turns


def perform(text, signals, decision, mind, recent, now, state, *, daily=True, reading=None):
    from .attunement import CRITICAL
    if signals.blocked:
        return Presence("calm", "still", "normal", fixed=True)
    history = profiles(state.store, state.key)
    recent_turns = last_hour(recent, now)
    gestures = [history[row["id"]].gesture for row in recent_turns if row["id"] in history]
    feelings = mind.feelings_at(now)
    body = rhythm(now, recent_turns, feelings)
    act, affects = decision.action, set(signals.affects)
    fixed = False
    if CRITICAL.search(text):
        mood, fixed = "thoughtful", True
    elif signals.hurt or signals.pressure or act in ("boundary", "correct", "mend", "reconsider", "adjust", "own_error", "listen_again"):
        mood, fixed = ("firm" if signals.pressure or act == "boundary" else "thoughtful"), True
    elif act in ("warm_praise", "receive_praise"):
        mood, fixed = ("bright" if act == "warm_praise" else "shy"), True
    elif act in ("different_view", "tentative_tone", "consider_choice", "contrast", "hesitation", "check_self",
                 "tendency", "revision", "mixed", "outline", "connection", "consider", "angle_craft", "angle_candor"):
        mood, fixed = "thoughtful", True
    elif act == "angle_play":
        mood = "bright"
    elif act == "angle_patience":
        mood = "tender"
    elif act in ("lingering", "relieved", "settle", "known_pause", "heard_later", "forget_review"):
        mood, fixed = "tender", True
    elif act in ("self_view", "remember_change", "practice_review", "thought", "thread", "afterthought",
                 "later_outline", "remember_response", "let_go", "admit", "weigh"):
        mood, fixed = "thoughtful", True
    elif act == "show_line":
        mood = "curious" if mind.later.settled("draft") else "shy"
    elif act in ("pick_side", "keep_line"):
        mood = "thoughtful"
    elif act in ("treasure", "make_room", "offer_help"):
        mood = "tender"
    elif act in ("room_again", "leave_room"):
        mood, fixed = "quiet", True
    elif act in ("investigate", "angle_curiosity", "explore_alone", "project", "noticed_detail"):
        mood, fixed = "curious", True
    elif reading:
        mood, fixed = reading.expression, True
    elif signals.quiet or act in ("rest", "quiet", "dismiss", "stop_contact", "pause_activity") or "失落" in affects:
        mood, fixed = "quiet", True
    elif affects.intersection(("着急", "不平", "心疼")):
        mood, fixed = ("thoughtful" if "雀跃" in affects else "tender"), True
    elif signals.resolved or signals.repair or signals.listening or "柔软" in affects:
        mood = "tender"
    elif "害羞" in affects or "吃醋" in signals.tags:
        mood = "shy"
    elif affects.intersection(("雀跃", "玩心")):
        mood = "bright"
    elif act in ("reminisce", "preference", "reflect", "relate", "disclose"):
        mood = "thoughtful"
    elif act in ("activity", "resume", "share") or affects.intersection(("盼望", "好奇")):
        mood = "curious"
    elif signals.ask_feeling and feelings:
        mood = FEELING.get(max(feelings, key=feelings.get), "calm")
    elif daily and body.resting:
        mood = "quiet"
    else:
        mood = "calm"
    pace = ("slow" if daily and body.energy < .5 else
            "quick" if daily and body.energy >= .8 and mood in ("curious", "bright") else "normal")
    # 回应方向已由同一判断给出，避免再叠一层情绪指令。
    direction = "" if reading or act in (
        "self_view", "thread", "thought", "afterthought", "treasure", "let_go", "later_outline", "remember_response",
        "show_line", "keep_line", "pick_side", "weigh", "offer_help", "leave_room", "make_room", "admit", "room_again",
    ) else STYLES[mood][-1]
    if signals.ask_plan or re.search(r"详细|请展开|说清楚|具体步骤|详细说|长一点|只要答案|写一篇", text):
        direction = ""
    elif pace == "slow" and not direction and not reading:
        direction = "这一会儿精力稍低，闲聊轻一点。需要认真解释的事照样说清楚。"
    if direction:
        direction = "这一轮的语气可以这样把握。" + direction + "让措辞承载情绪，不必写出动作或状态名称。"
    gesture = STYLES[mood][0]
    if gesture in gestures[-2:] or (len(gestures) >= 2 and all(x != "still" for x in gestures[-2:])):
        gesture = "still"
    return Presence(mood, gesture, pace, direction, fixed)
