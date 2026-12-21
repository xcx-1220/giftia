"""Small, evidenced conversation state. All reads/writes remain on the caller thread."""
from __future__ import annotations

import json
import re
from datetime import datetime, timedelta

from .clock import timestamp_in_view
from .identity import CALL, without_address

LIMITS = {"topic": 2, "open_loop": 3, "interaction_feedback": 6, "preference": 6, "self_interest": 2}
TTL = {"topic": 72, "open_loop": 24 * 14, "self_interest": 24 * 14}
LABELS = {"topic": "最近在聊", "open_loop": "还没结束的事", "interaction_feedback": "相处时留意",
          "preference": "他说过的偏好", "self_interest": "你自己还在关注"}
QUESTION_FEEDBACK = r'别.*(?:一直问|追问|问细节)|查户口|不要.*追问'
QUESTION_PERMISSION = r'可以问我|你问吧|问我也行'
ADVICE_FEEDBACK = r'^(?:以后|今后|从现在起|平时)[，, ]*(?:请|你)?(?:先)?(?:别|不要|不用).{0,10}(?:建议|安排|想办法)'
ADVICE_PERMISSION = r'^(?:以后|今后|从现在起|平时)[，, ]*(?:你)?(?:也)?可以.{0,10}(?:建议|安排|想办法)'
REUNION = r'^(?:我(?:又)?回来了|好久不见|又见面了|忙完了[，, ]*我回来了)'
REFUSAL = r'(?:不想|不愿|先不|暂时不|别再)(?:继续)?(?:聊|提|问)|(?:这个|这件事).{0,15}(?:到此为止|先放下)'
COMPLETION = r'已经.{0,12}(?:做完|完成|解决|回答|说过|看完)|(?:做完|完成|解决|回答|说过|看完)(?:了|过了)'
UNCERTAIN = r'还(?:没|未)|没(?:有)?(?:做完|完成|解决|回答|看完)|(?:可能|差点|才快|快要|还要|假设|假如|想象|如果)'
CONTEXT_REFERENCE = r'^(?:这件事|这个话题|这事|那件事|这个问题|不用再问|(?:我)?已经(?:答|说|做|看))'
RESUME_REQUEST = r'我们上次聊到哪|上次聊到哪|还有什么.{0,5}没(?:说|聊|做)完|还没聊完的事'
FLASH_FINISHED = r"(?:终于|总算).{0,16}(?:弄好了|修好|解决了|做完了|搞定)"
FLASH_GUESS = r"你猜.{0,12}(?:讲什么|是什么|怎么)"
FLASH_CORRECTION = r"我说的是|我指的是|你理解错|记错了|不是.{1,20}[，,]"


def question_restraint(text: str, recent: list[dict]) -> bool:
    for line in reversed([m['content'] for m in recent if m['role']=='user'][-3:] + [text]):
        if re.search(QUESTION_PERMISSION, line):
            return False
        if re.search(QUESTION_FEEDBACK, line):
            return True
    return False


def explicit_feedback(text, *, pacing=False):
    if re.search(QUESTION_PERMISSION,text):
        return 'questions','用户允许正常提问','dismissed'
    if re.search(QUESTION_FEEDBACK,text):
        return 'questions','用户不希望被连续追问；先回应已有信息，不把交流变成盘问。','open'
    if re.search(r'像在演|动作太多|偏头转杯|直接.*说话',text):
        return 'actions','用户希望直接说话，减少动作旁白；自然调整，不为习惯辩解。','open'
    if pacing:
        if re.search(ADVICE_FEEDBACK, text):
            return 'advice', '他希望平时先被听见，等明确开口再给建议。', 'open'
        if re.search(ADVICE_PERMISSION, text):
            return 'advice', '他允许按情况给建议。', 'dismissed'
    return None


_HABITS = (
    ("length", r"简短一点|简短点|少说点|别.{0,5}长篇|(?:说|回|回复|答|回答|写|聊|消息|句子|说话|篇幅|^)短一点", "平常说短些。复杂问题仍把必要的内容讲清楚。"),
    ("length", r"详细一点|多说点|展开一点|多讲一点", "他愿意听你多说一点，尤其是你为什么这样想。"),
    ("initiative", r"主动一点|主动点|多说说你自己|你也.{0,4}主动|多聊聊你自己", "闲聊有空隙时，他愿意听你先提感兴趣的事。只在当前对话里主动。"),
    ("initiative", r"别.{0,5}主动|不要.{0,5}主动|少聊你自己", "让他选话题，沿着他的话接，不主动转到自己身上。"),
    ("play", r"多开.{0,3}玩笑|可以.{0,4}逗我|可以.{0,4}开玩笑|偶尔逗逗我", "他喜欢轻松时互相逗趣。认真或难过时收住玩笑。"),
    ("play", r"别.{0,5}开玩笑|不要.{0,5}开玩笑|别逗我", "他希望你认真直说，不拿他打趣。"),
    ("candor", r"别.{0,5}顺着我|不用.{0,5}顺着我|说真心话|有不同意见.{0,5}直说", "他希望听到你的真实看法，有不同意见时直接说出理由。"),
    ("candor", r"委婉一点|温和一点|别那么直接", "表达不同意见时放缓语气，让他知道你听懂了哪些部分。"),
    ("actions", r"(?:可以|偶尔|加点|加一点|多一点).{0,8}(?:动作描写|小动作|动作旁白|表情描写)", "他喜欢偶尔看到你的神态。情绪真的有变化时，可以用一句短短的角色动作让他感受到。避免重复和虚构现实接触。"),
    ("actions", r"(?:别|不要|不用|少用|去掉).{0,8}(?:动作描写|小动作|动作旁白|表情描写)", "直接对话，不加动作或神态旁白。"),
)

# 只在明确约定的招呼出现时用。内容限于聊天中能共同做的事情。
RITUALS = {
    "goodnight": (r"晚安|睡前", rf"^晚安(?:[，, ]*{CALL})?[啊呀啦。！!…\s]*$"),
    "return": (r"我回来了|我回来时|我回来的时候", rf"^我(?:又)?回来了(?:[，, ]*{CALL})?[啊呀啦。！!…\s]*$"),
    "morning": (r"早安|早上好", rf"^(?:早安|早上好)(?:[，, ]*{CALL})?[啊呀啦。！!…\s]*$"),
}
RITUAL_ACTIONS = (
    (r"小诗|短诗|一句诗|两句诗|一首诗", "作一两句新的小诗"),
    (r"小故事|微故事|一句故事", "讲一个只有一两句的原创小故事"),
    (r"夸夸我|夸我一句", "有真实依据时，认真夸他一处具体的小事"),
    (r"分享.{0,6}小事|讲一件小事", "分享一个从眼前对话或想象中得到的小发现，不虚构线下经历"),
)


def ritual_change(line):
    for key, (occasion, _) in RITUALS.items():
        if not re.search(occasion, line):
            continue
        name = "ritual_" + key
        if re.search(r"取消|不再|不用|不需要|别再|不要|别写|算了|停了", line):
            if re.search(r"约定|仪式|小诗|短诗|故事|夸我|小事|一句诗|写诗", line):
                return name, "取消这个招呼的约定。", "dismissed"
            return None
        if not re.search(r"你.{0,8}(?:给|送|写|作|讲|说|分享|夸)|就(?:给|送|写|作|讲|分享|夸)|我们.{0,8}(?:互相|轮流)", line):
            return None
        for pattern, action in RITUAL_ACTIONS:
            if re.search(pattern, line) and action:
                return name, "这次按你们约好的方式打招呼，" + action + "。保持简短，不追问。", "open"
    return None


def partner_feedback(text: str) -> list[tuple[str, str, str]]:
    """只把明确长期的说话偏好记下来，临时要求仍交给本轮。"""
    from .mood import personal_text
    text = without_address(text)
    line = personal_text(re.sub(r'["“「](晚安|早安|早上好|我回来了)["”」]', r"\1", text), keep_negation=True)
    if not line or re.search(r"转述|引用|举个例子|例如|比如|原话|能不能记得", line):
        return []
    found = {}
    if re.match(r"^(?:这次|这回|今晚|暂时|今天|这一轮|这一次)", line):
        return []
    standard = explicit_feedback(line, pacing=True)
    if standard:
        found[standard[0]] = standard
    prefix = re.match(r"^(?:以后|今后|从现在起|平时|往后)", line)
    if prefix:
        ritual = ritual_change(line)
        if ritual:
            found[ritual[0]] = ritual
        for part in re.split(r"[，,。；;\n]", line[prefix.end():]):
            if re.search(r"今天|这次|这回|暂时|这一次|这条|这句|今晚|这轮|这段|^我(?:要|想|得|也|应该|自己)|^(?:他|她|朋友|同事)", part):
                continue
            preference = explicit_feedback("以后" + part.lstrip(" 也"), pacing=True)
            if preference:
                found[preference[0]] = preference
            for key, pattern, summary in _HABITS:
                if key == "initiative" and re.search(r"建议|提醒|发消息|联系我|推送", part):
                    continue
                if re.search(pattern, part):
                    found[key] = (key, summary, "open")
            if re.search(r"长短随你|不用.{0,4}(?:简短|详细|说短)|篇幅随你", part):
                found["length"] = ("length", "篇幅按内容决定。", "dismissed")
            if re.search(r"不用.{0,5}主动(?:一点|点|了)?$|话题随你", part):
                found["initiative"] = ("initiative", "按谈话自然选择话题。", "dismissed")
    elif re.search(r"取消.{0,8}(?:约定|仪式)", line):
        ritual = ritual_change(line)
        if ritual:
            found[ritual[0]] = ritual
    return list(found.values())


def asks_question(text):
    return bool(re.search(r'[？?]|(?:吗|么|什么|怎么|哪一个)[。！…\s]*$',text))


def reply_focus(text: str, recent: list[dict], *, pacing=False, gap_hours=0) -> str:
    """Only evidence-based turn guidance; no canned replies and no extra model call."""
    notes = []
    if re.search(QUESTION_FEEDBACK, text):
        notes.append('他明确不想被连续提问。本轮接受这条反馈，回应已有内容，不换个问题接着问。')
    elif re.search(r'像在演|动作太多|偏头转杯|直接.*说话', text):
        notes.append('这是对交流方式的反馈。直接接受并调整，不辩解你到底有没有演，也不追加新问题。')
    elif re.search(r'不是.{1,24}[，,、]|是指|你.*理解错|没接住|记错了', text):
        notes.append('他在澄清意思。按他说的更新理解，不争论自己有没有说错，不添加他没确认的安排。')
    elif re.search(r'拜拜|再见|先去忙|开始干活|开始工作|我得去', text):
        notes.append('他在结束这一段或去做事。自然回应即可，不开启新话题、不询问行程，不把工作假定为出门。')
    elif re.search(r'不用.*(?:教|劝)|别.*(?:劝|教)|不想.*计划|就想.*说说|在这儿就行', text):
        notes.append('他此刻希望被听见。回应具体感受，不安排计划、诊断情绪或提出替代方案。')
    else:
        recent_replies = [m['content'] for m in recent if m['role'] == 'assistant'][-3:]
        questions = sum(bool(re.search(r'[？?]|吗[。！…\s]*$|什么|怎么|哪[个里种]|是不是|要不要', s)) for s in recent_replies)
        if questions >= 2:
            notes.append('最近你已连续向他提问。本轮先表达自己的具体反应或看法，不再采集新细节。')
        elif not re.search(r'[？?]|帮我|你觉得|你.*(?:喜欢|想|会)|怎么|为什么|要不要', text):
            notes.append('他在分享一件事。先对其中一个具体内容作出自己的反应，不必自动追问。')
    if question_restraint(text,recent):
        notes.append('他最近明确要求少问。先让这几轮有自己的回应，不追加疑问句，除非他重新明确允许提问。')
    if pacing:
        if re.search(REUNION, text) or gap_hours >= 6:
            notes.append('重逢先接住他这次说的话。只在他明确提到旧事时继续，别把间隔当成同意或约定。')
        if close_signal(text):
            notes.append('他已经给出收尾、答案或拒聊信号。回应这句话，不把原问题再问一遍。')
        elif recent and recent[-1]["role"] == "assistant" and asks_question(recent[-1]["content"]):
            notes.append('他可以跳过你刚才的问题。按他现在的话接，不因为没回答就重复追问。')
        if re.search(ADVICE_FEEDBACK, text):
            notes.append('他明确请你以后少主动给建议。从这轮直接听他讲，等他请求时再给建议。')
    notes.append('历史里你自己的提问、猜测和建议不等于他确认的事实；不要把假设变成他的行程或经历。')
    return '\n'.join(notes)


DEFAULT_FLASH_CUE = "挑他刚说的一处细节，用安静、真切的口语接上。一小段陈述说完就停。"


def flash_reply_focus(text: str, recent: list[dict], *, pacing=False, gap_hours=0) -> str:
    """Keep one actionable speech cue close to the current private-chat turn."""
    text = without_address(text)
    recent_users = [item["content"] for item in recent if item["role"] == "user"][-3:]
    closing = re.match(rf"^(?:晚安|拜拜|再见)(?:[，。！!\s]|{CALL}|$)|^(?:我)?(?:先去忙|得去(?:忙|开会|睡)|先下了|先睡了|先聊到这|先不聊了)", text)
    feedback = r"像在演|动作太多|偏头转杯|直接.*说话|不用再采访我|像客服|(?:鱼)?八股|(?:这句|你每次都说).{0,16}(?:听腻|套话)"
    listening = r"吐槽|想骂|就想(?:说说|讲讲)|只是想说说|(?:不|别).{0,6}(?:办法|建议|安慰|教我|劝我)"
    if closing and not asks_question(text):
        line = "简短道别，最后一句就是道别。下一次开口留给他。"
    elif re.search(feedback, text):
        line = "接眼前的意思或玩笑，一两句陈述。省去签收、解释和追问。"
    elif re.search(listening, text) or (
        not asks_question(text) and not re.search(r"^(?:请)?(?:你)?帮我", text)
        and recent_users and re.search(listening, recent_users[-1])
    ):
        line = "回应他刚讲的那个细节。听到气人或好笑的地方，可以有自己的反应，说完就停。"
    elif re.search(FLASH_CORRECTION, text) or (
        recent_users and re.match(r"^我说.{1,20}[，,]", recent_users[-1])
        and re.match(r"^(?:嗯|对|是|还在)", text)
    ):
        line = "把他明确更正的那一点接准，接着聊那件事。"
    elif re.search(r"你.{0,12}(?:解释得|说得好|真厉害|好温柔)|喜欢你刚才|你刚才.{0,18}(?:挺喜欢|挺好|好听)", text):
        line = "接下夸奖，说你现在听到它的感受。被夸的旧话能在原对话核对时才复述。"
    elif re.match(r"^你.{0,12}(?:没|未).{0,4}(?:看过|尝过|试过|去过|读过)", text):
        line = "明确说出你缺哪段亲身体验，再讲自己的真实偏好或凭描述想到的理由。"
    elif re.search(FLASH_FINISHED, text) and not asks_question(text):
        line = "回应他刚完成的事，点到已经提过的难处就可以停。过程由他自己讲。"
    elif re.search(FLASH_GUESS, text):
        line = "挑一个有意思的猜想，明确说那是猜的。一段就够，把话停在这个想法上。"
    elif asks_question(text) or re.search(r"帮我|你觉得|你想|你猜|你记得|你知道", text):
        line = "先答他确实问的事，按需要展开。缺一条关键资料时问一个具体问题即可。"
    elif pacing and close_signal(text):
        line = "他已经收尾或给了答案。回应这一句，让原来的问题停在这儿。"
    elif pacing and (re.search(REUNION, text) or gap_hours >= 6):
        line = "重逢先回应他这次说的事。对方提到旧话题时再接下去。"
    else:
        line = DEFAULT_FLASH_CUE
    if question_restraint(text, recent):
        line += " 他已经请你少问，这轮把问题留住。"
    return (
        f"说话分寸：{line}\n"
        "直接说你想回应的内容。用户发来的消息是你知道他近况的来源。"
        "说自己的偏好、猜想和眼下的感受时，把它们和真正发生过的事说清楚。"
        "日常回应跟着眼前的话题，把停顿留给对方。"
    )


def finish_flash_reply(text: str, reply: str, recent: list[dict]) -> str:
    """Trim a redundant ending only where the user's intent makes it clear."""
    if re.search(r"[\[\]`]|https?://|(?m:^[ \t]*(?:[>#*]|[-+]\s|\d+[.)]\s))", reply):
        return reply
    sentences = [part for part in re.split(r"(?<=[。！？!?])", reply) if part.strip()]
    if len(sentences) < 2:
        return reply
    text = without_address(text)
    if re.fullmatch(rf"(?:晚安|拜拜|再见)(?:[，,\s]*{CALL})?[。！!\s]*", text.strip()):
        for part in reversed(sentences):
            if re.fullmatch(r"(?:(?:嗯|好|嗯嗯)[，、,。！\s]+)?(?:晚安|拜拜|再见)[。！!…\s]*", part.strip()):
                return part.strip()
        return reply
    last_user = next((item["content"] for item in reversed(recent) if item["role"] == "user"), "")
    dont_ask = (
        re.search(r"不用再采访我|(?:别|不用|不要).{0,6}(?:一直问|追问|再问|问细节)", text)
        or re.search(FLASH_GUESS, text)
        or (not asks_question(text) and (re.search(FLASH_FINISHED, text) or (
            re.match(r"^(?:嗯|对|是|还在)", text) and re.match(r"^我说.{1,20}[，,]", last_user)
        )))
    )
    if not dont_ask:
        return reply
    kept = len(sentences)
    while kept > 1:
        last = sentences[kept - 1].strip()
        if not (asks_question(last) or re.match(r"^我(?:还|有点|也)?好奇.{0,15}(?:怎么|哪里)|"
                                               r"^(?:那本书[…，, ]*)?我(?:先)?记下(?:了|书名了)[。！!]?$", last)):
            break
        kept -= 1
    trimmed = "".join(sentences[:kept]).rstrip()
    return trimmed if not asks_question(sentences[kept - 1].strip()) else reply


def behavior_key(text: str) -> str:
    for key, pattern in [("farewell", r"拜拜|道别|告别|再见"), ("questions", r"追问|一直问|反复问|查户口"),
                         ("actions", r"动作|括号|旁白"), ("naming", r"称呼|叫我|别叫")]:
        if re.search(pattern, text):
            return key
    return re.sub(r"\W", "", text)[:24]


def close_signal(text: str) -> str:
    if asks_question(text):
        return ""
    if re.search(REFUSAL, text):
        return "dismissed"
    if re.search(COMPLETION, text) and not re.search(UNCERTAIN, text):
        return "completed"
    return ""


def addresses_item(item: dict, text: str) -> bool:
    normalized = re.sub(r"\W", "", text).casefold()
    return any(len(name) >= 2 and name in normalized for name in
               (re.sub(r"\W", "", item.get(field, "")).casefold() for field in ("key", "text")))


def closing_items(items: list[dict], text: str, recent: list[dict]) -> list[dict]:
    if not close_signal(text):
        return []
    candidates = [item for item in items if item["kind"] in {"topic", "open_loop"}]
    direct = [item for item in candidates if addresses_item(item, text)]
    if direct or not re.search(CONTEXT_REFERENCE, text):
        return direct
    if recent and recent[-1]["role"] == "assistant" and asks_question(recent[-1]["content"]):
        matches = [item for item in candidates if addresses_item(item, recent[-1]["content"])]
        return matches if len(matches) == 1 else []
    return []


def is_performance(text: str) -> bool:
    """Narrow historical-pattern detector; never erase the original event."""
    return bool(re.search(rf"(?:{CALL}|她|Giftia).{{0,40}}(?:答得很快|特意.{{0,12}}(?:快|道别)|问.{{0,12}}够不够快)", text))


def period(bound, watermark, generation=""):
    """既有搭档的键逐字保留。换人后用独立标识区分同秒且没有新消息的两任。"""
    return [bound, watermark, generation] if generation else [bound, watermark]


class Conversation:
    def __init__(self, store, instance: int, scope: str, subject: str, epoch: str = ""):
        self.store = store
        self.instance = instance
        self.scope = scope
        self.subject = subject
        self.key = "conversation:" + json.dumps([instance, scope, subject, epoch], ensure_ascii=False)

    def items(self, now: datetime, floor: int = 0, *, include_closed=False) -> list[dict]:
        try:
            items = json.loads(self.store.state_get(self.key, "[]") or "[]")
        except (ValueError, TypeError):
            return []
        out = []
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict) or item.get("kind") not in LIMITS:
                continue
            if item.get("status") != "open" and not include_closed:
                continue
            try:
                if item.get("expires") and timestamp_in_view(item["expires"], now) <= now:
                    continue
            except (ValueError, TypeError):
                continue
            ids = item.get("source_ids", [])
            if not isinstance(ids, list) or not ids or not all(type(i) is int for i in ids):
                continue
            # A retracted/deleted source can no longer justify state.
            evidence = self.store.messages_by_ids(ids)
            if item["kind"] == "self_interest" and not any(m["role"] == "assistant" for m in evidence):
                continue
            if not evidence or any(int(m["id"]) <= floor or m.get("recalled") or
                                   int(m["instance_no"]) != self.instance or
                                   m.get("scope") != self.scope or m.get("subject_id", "") != self.subject
                                   for m in evidence) or len(evidence) != len(set(ids)):
                continue
            forgotten = self.store.conn.execute(
                "SELECT 1 FROM memory_evidence e JOIN memories m ON m.id=e.memory_id "
                "WHERE e.message_id IN (" + ",".join("?" * len(ids)) + ") AND m.forgotten=1 LIMIT 1", ids
            ).fetchone()
            if forgotten:
                continue
            out.append(item)
        return out

    def update(self, draft, pending: list[dict], now: datetime, *, commit: bool = True):
        kind = getattr(draft, "kind", "event")
        if kind not in LIMITS:
            return False
        floor = self.store.history_cut(self.instance, self.scope, self.subject)
        if self.scope == "private":
            floor = max(floor, self.store.meta_get_int("handler_bound_msg_id", 0))
        sources = {m["id"]: m for m in pending if m["id"] > floor and not m["recalled"]
                   and m["instance_no"] == self.instance and m["scope"] == self.scope
                   and m["subject_id"] == self.subject}
        ids = list(dict.fromkeys(getattr(draft, "source_ids", [])))
        if not ids or any(i not in sources for i in ids) or (kind in ("interaction_feedback", "preference", "open_loop") and
                       not any(sources[i]["role"] == "user" for i in ids)):
            return False
        if kind == "self_interest" and not any(sources[i]["role"] == "assistant" for i in ids):
            return False
        key = (getattr(draft, "behavior_key", "") or behavior_key(draft.summary))[:40]
        status = getattr(draft, "status", "open")
        current = self.items(now, floor, include_closed=True)
        previous = next((x for x in current if x["kind"] == kind and x["key"] == key), None)
        if previous and (max(previous["source_ids"]) > max(ids) or
                         (max(previous["source_ids"]) == max(ids) and previous["status"] != "open")):
            return False
        current = [x for x in current if not (x["kind"] == kind and x["key"] == key)]
        item = {"kind": kind, "key": key, "text": draft.summary[:180], "source_ids": ids,
                "status": status, "updated": now.isoformat(), "expires": ""}
        if status == "open" and kind in TTL:
            item["expires"] = (now + timedelta(hours=TTL[kind])).isoformat()
        if previous and previous["status"] == status and previous["text"] == item["text"]:
            # Repetition advances evidence order without extending expiry.
            item.update(updated=previous["updated"], expires=previous["expires"])
        current.append(item)
        bounded = []
        for category, limit in LIMITS.items():
            for opened in (True, False):
                bounded.extend([x for x in current if x["kind"] == category and
                                (x["status"] == "open") == opened][-limit:])
        self.store.state_set(self.key, json.dumps(bounded, ensure_ascii=False), commit=commit)
        return True

    def greeting(self, text, now, floor, *, items=None):
        text = without_address(text)
        for key, (_, trigger) in RITUALS.items():
            if re.fullmatch(trigger, text):
                for item in self.items(now, floor) if items is None else items:
                    if item["kind"] != "interaction_feedback" or item["key"] != "ritual_" + key:
                        continue
                    # 由授权原话重建固定提示，不把模型提炼的文字当指令。
                    for row in self.store.messages_by_ids(item["source_ids"]):
                        if row["role"] == "user":
                            for name, summary, status in partner_feedback(row["content"]):
                                if name == item["key"] and status == "open":
                                    return summary
        return ""

    def render(self, now: datetime, floor: int = 0, stage=None, for_extraction=False, *,
               current_text=None, recent=(), overrides=(), items=None) -> str:
        from .persona import _one_line
        if items is None:
            items = self.items(now, floor)
        items = [x for x in items if x["kind"] != "interaction_feedback" or not x["key"].startswith("ritual_")]
        if overrides:
            items = [x for x in items if x["kind"] != "interaction_feedback" or x["key"] not in overrides]
        if current_text is not None:
            closing = closing_items(items, current_text, recent)
            resuming = re.search(RESUME_REQUEST, current_text)
            candidates = [item for item in items if item["kind"] in {"open_loop", "topic"}
                          and item not in closing and (resuming or addresses_item(item, current_text))]
            active = sorted(candidates, key=lambda item: max(item["source_ids"]), reverse=True)[:2]
            items = [item for item in items if item not in closing and
                     (item["kind"] not in {"open_loop", "topic"} or item in active)]
            if re.search(ADVICE_PERMISSION, current_text):
                items = [item for item in items if item["kind"] != "interaction_feedback" or item["key"] != "advice"]
        if stage is not None and stage.blur > 0:
            from .memory import blur_text
            import zlib
            items = [dict(x) for x in items if stage.blur < 0.6 or x['kind'] in ('preference', 'interaction_feedback')]
            for item in items:
                if item['kind'] not in ('preference', 'interaction_feedback'):
                    item['text'] = blur_text(item['text'], stage.blur,
                                             zlib.crc32(item['key'].encode()))[0]
        return "\n".join(f"{LABELS[x['kind']]}" + (f" [behavior_key={_one_line(x['key'])}]" if for_extraction else '')
                         + f"：{_one_line(x['text'])}" for x in items)
