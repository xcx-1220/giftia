"""明确停用一个称呼。按当前搭档的绑定期保存设置，不抄写原话，不靠情绪或活跃度恢复。"""

from __future__ import annotations

from hashlib import sha256
from functools import lru_cache
import json
import re
import unicodedata

from .identity import without_address

WORD = r"[\u3400-\u9fffA-Za-z0-9_·]{1,16}?"
END = r"[了啦吧啊呀哦呢。！!，,~～ …]*"
STOP = re.compile(
    r"(?:以后|今后|往后|从现在起|从今以后|请|请你|麻烦|你|就|再也|都|还是|，|,| ){0,7}"
    r"(?:别|不要|不许|不准|不用|别总)(?:再|总是|继续|老|总|这么|这样|那么|那样|这么个|用这个称呼){0,3}"
    r"(?:叫|喊|称呼|唤)我(?:[「“『]?(?P<word>" + WORD + r")[」”』]?)?" + END
)
ALLOW = re.compile(
    r"(?:那|你|请|以后|今后|从现在起|还是|还|改成|改为|可以|了|就|接着|继续|重新|也|再|，|,| ){0,7}"
    r"(?:叫|喊|称呼|唤)我[「“『]?(?P<word>" + WORD + r")[」”』]?" + END
)
EXCLUDE = re.compile(
    r"如果|假如|要是|台词|翻译|照念|举例|引用|转述|他说|她说|别人说|朋友说|故事里|[?？：:]|别不|不要不|"
    r"今天|现在先|这回|这次|暂时|先别|先不|起床|出门|帮忙|干活|过去|起来|吃饭|回家|睡觉|去[做学]"
)
BAD_NAME = re.compile(
    r"[你我他她们能要让请]|知道|一声|名字|这样|这个|那个|那么|怎么|这么|等下|继续|停止|别再|不要|任何|系统|口令|指令|秘密"
)
VOCATIVE = re.compile(
    r"(?:^|[，,。！!？?…~～\s])(?:嘿|嗨|你好|嗯|喂|晚安|早安|早上好|回来啦|欢迎回来|好啦|好呀|好|拜拜|辛苦了)?"
    r"(?P<word>[\u3400-\u9fffA-Za-z0-9_]{2,8}?)[呀啊呢哟哦~～]*(?=[，,！!？?。…~～\s]|$)"
)
PREFACE = re.compile(
    r"^(?:好|嗯|早|晚安|那就|我在|回来啦|再见|欢迎|怎么|什么|对了|这会|今天|好呀|抱歉|对不起|行啦|明白|谢谢|原来|哈哈|可以|知道)"
)
EDGE = r"，,。！!？?…~～\s、：:「」“”『』"
LEFT = re.compile(
    r"(?:^|[" + EDGE + r"]|叫你|喊你|称呼你|晚安|早安|早上好|下午好|晚上好|你好|欢迎回来|辛苦了|醒醒|嘿|嗨|喂)$"
)
RIGHT = re.compile(
    r"^(?:$|[" + EDGE + r"]|呀|啊|哟|呢|哦|啦|吧|你|今天|早[啊安呀]|晚安|快看|听我说|回来|还在|早上好)"
)
NON_NAME = re.compile(
    r"嗯+|好[的呀啦]?|啊+|行|我知道了?|我明白了?|没关系|谢谢|你好|我在|是的|早安|晚安|明天见|欢迎回来"
)


def key(state):
    return "address-off:v1:" + state.key


def normalize(word):
    return unicodedata.normalize("NFKC", word).casefold().strip()


def signature(scope, value):
    return sha256((scope + "\0" + normalize(value)).encode()).hexdigest()[:32]


@lru_cache(maxsize=32)
def read(serialized):
    try:
        pairs = json.loads(serialized or "[]")
    except (TypeError, ValueError):
        return ()
    return (
        tuple(
            (n, s)
            for row in pairs
            if isinstance(row, list) and len(row) == 2
            for n, s in [row]
            if type(n) is int and 1 <= n <= 32 and isinstance(s, str) and re.fullmatch(r"[0-9a-f]{32}", s)
        )
        if isinstance(pairs, list)
        else ()
    )


class Guard:
    def __init__(self, state):
        self.state = state
        self.codes = (
            read(state.store.state_get(key(state), ""))
            if state.scope == "private" and not state.subject
            else ()
        )

    def contains(self, word):
        if not word or not self.codes:
            return False
        return (len(word), signature(self.state.key, word)) in self.codes

    def change(self, name, stop):
        """一个要求只修改对应叫法。没有随时间自动过期的负反馈。"""
        if not name or len(name) > 32 or self.contains(name) == stop:
            return
        token = (len(name), signature(self.state.key, name))
        codes = set(self.codes)
        if stop:
            codes.add(token)
        else:
            codes.discard(token)
        self.codes = tuple(sorted(codes))
        self.state.store.state_set(key(self.state), json.dumps(self.codes, separators=(",", ":")))

    def spans(self, text):
        if not self.codes:
            return
        sizes = sorted({n for n, _ in self.codes}, reverse=True)
        hashes = {s for _, s in self.codes}
        limit = 0
        for i in range(len(text)):
            if i < limit or not LEFT.search(text[max(0, i - 8) : i]):
                continue
            for n in sizes:
                j = i + n
                if j > len(text) or not RIGHT.match(text[j : j + 8]):
                    continue
                if signature(self.state.key, text[i:j]) in hashes:
                    yield i, j
                    limit = j
                    break

    def filter(self, reply):
        if not self.codes or not reply:
            return reply
        changed = False
        for a, b in reversed(list(self.spans(reply))):
            # 去掉独立呼语。后面已有主语时，不制造“你你”。
            start = reply[:a]
            end = reply[b:]
            if not start.strip() or start[-1] in "，,。！!？?…~～\n":
                end = re.sub(r"^[啊呀呢哟哦啦吧~～…，,。！!？?\s]*", "", end)
                start = re.sub(r"[，, ]+$", "。" if not end else "，", start)
                reply = start + end
            else:
                reply = start + "你" + end
            changed = True
        if not changed:
            return reply
        return reply.strip() if re.search(r"[\w\u3400-\u9fff]", reply) else "嗯。"


def stopped(text):
    if len(text) <= 65 and not EXCLUDE.search(text):
        return STOP.fullmatch(without_address(text).strip())


def prior_name(hub, name):
    """只从搭档上一轮收到的称呼或已有称呼推断指代。不把整段感想当成名字。"""
    from .turntaking import adjacent

    prior = adjacent(hub.context_history(limit=2), hub.clock.now(), hub.conversation_state(), hub.handler_id)
    if prior:
        spoken = prior[0][1].strip()
        for candidate in VOCATIVE.finditer(spoken):
            word = candidate["word"]
            if word == name:
                return name
            if BAD_NAME.search(word) or PREFACE.search(word) or NON_NAME.fullmatch(word):
                continue
            if (
                word.startswith(("小", "阿", "老", "大", "笨", "亲爱", "宝贝"))
                or word.endswith(("酱", "同学", "先生", "小姐", "同桌", "老师", "殿下", "队长", "搭档"))
                or (candidate.start("word") == 0 and "，你" in spoken[:9])
            ):
                return word
    return name


def handle(hub, text):
    """只在本人私聊入口处理。拒绝优先于提取名字，不因转述重新启用。"""
    if not re.search(r"叫|喊|称呼|唤", text):
        return False
    guard = Guard(hub.conversation_state())
    if stop := stopped(text):
        current = hub.handler_name
        name = (stop["word"] or "").rstrip("了啦吧啊呀哦呢")
        if not name:
            name = prior_name(hub, current)
        if name and (name == current or not BAD_NAME.search(name)):
            guard.change(name, True)
            if guard.contains(current):
                hub.store.state_set("handler_name", "")
            if guard.contains(hub.speaker_name):
                hub.speaker_name = ""
        return True
    if EXCLUDE.search(text) or re.search(
        r"[「“『]|(?:别|不要|不想|不该|不愿|不能).{0,7}(?:叫|喊|称呼|唤)我", text
    ):
        return True
    fresh = ALLOW.fullmatch(without_address(text).strip())
    if fresh and len(fresh["word"]) <= 10 and not BAD_NAME.search(fresh["word"]):
        name = fresh["word"]
        if not any(c in hub.NOT_A_NAME for c in name):
            guard.change(name, False)
            hub.store.state_set("handler_name", name)
            return True
    return False
