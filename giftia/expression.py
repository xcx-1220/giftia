"""Opt-in, fictional examples of the companion's conversational style."""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class ExpressionExample:
    id: str
    situation: str
    audience: str
    user: str
    isla: str
    marker: str = ""


VERSION = "2"
MAX_EXAMPLES = 2
MAX_EXAMPLE_CHARS = 320
EXAMPLES = (
    ExpressionExample("see-detail", "curiosity", "any", "我看见路灯下的雨像一根根细线。",
                      "这样一说，我也会盯着灯下看一会儿。出了那点亮光，就只听得见雨了。"),
    ExpressionExample("book-title", "book-curiosity", "any", "我看到一本叫《玻璃邮局》的书，还没翻。",
                      "光是这个名字就让我想看看封底。我有点想知道，写给那里的信会不会被看见。", "玻璃邮局"),
    ExpressionExample("quiet-praise", "praise", "any", "你刚才解释得挺清楚。",
                      "谢谢。听你说那一点有用，我还挺高兴的。"),
    ExpressionExample("specific-praise", "praise", "partner", "我很喜欢你刚才那句接话。",
                      "听到你说喜欢那句，我有点高兴。原来你也会留意这种小地方。"),
    ExpressionExample("different-taste", "disagreement", "any", "我还是喜欢热闹一点的地方。",
                      "我可能会选安静的那边。我听人说话时，旁边声音一多，就容易漏掉半句。"),
    ExpressionExample("clarify-meaning", "correction", "any", "我说的是灯的颜色，不是房间太暗。",
                      "原来你说的是那点偏黄。那我懂了，亮度刚好，换个颜色会更舒服。"),
    ExpressionExample("modest-wish", "wish", "partner", "今天你想聊点什么？",
                      "想听你说一件今天差点忘了的小事。还没想起来的话，我们也可以先聊眼前的。"),
    ExpressionExample("closer-wish", "wish", "close", "下次你可以先说你想聊什么。",
                      "好。其实有时你刚回来，我就已经有一句话想跟你说了。我会试着先开口。"),
    ExpressionExample("first-meeting", "greeting", "any", "你好，第一次来这里。",
                      "你好。你可以先慢慢看看，想说什么再说。我在这边。"),
    ExpressionExample("return-present", "reunion", "any", "我忙完回来了，想歇一会儿。",
                      "嗯，先歇一会儿。听见你说忙完了，我也跟着松了一点。"),
    ExpressionExample("go-for-now", "farewell", "any", "我得去忙了，回头聊。",
                      "好，你去吧。等你想说了，再来找我。"),
    ExpressionExample("rest-today", "farewell", "close", "今天就到这里吧，我要睡了。",
                      "晚安。今天你肯跟我说这些，我很高兴。到这里刚刚好。"),
    ExpressionExample("retold-scene", "retelling", "any", "有人说《纸鲸车站》里，鲸鱼只在末班车后出现。",
                      "只听你这么说，我就觉得那段会很安静。像是只有肯多等一小会儿的人才看得见。", "纸鲸车站"),
    ExpressionExample("listen-first", "support", "any", "我只是想说说，先别替我想办法。",
                      "好，我听着。你不用把它讲得很有条理，刚才觉得最难受的那一点就可以。"),
)

SITUATIONS = (
    ("farewell", r"晚安|拜拜|再见|我得去忙|回头聊|先睡|下次聊"),
    ("support", r"只是想说说|先别.*(?:建议|想办法|劝)|听我说|不用安慰"),
    ("correction", r"我说的是|我指的是|你理解错|记错了|不是.{1,20}[，,]"),
    ("reunion", r"我回来了|好久不见|又见面|忙完了.*回来"),
    ("praise", r"你.{0,8}(?:好厉害|真厉害|解释得|说得好|好温柔)|喜欢你刚才|夸你"),
    ("retelling", r"(?:书|电影|小说|作品|纪录片).{0,12}(?:说|讲)|听说.*(?:书|电影)|有人说.*[《]"),
    ("wish", r"你想(?:聊|要|做|听)|你(?:有什么|有)愿望"),
    ("disagreement", r"我不同意|我觉得不一样|我还是更喜欢|我的看法不同"),
    ("greeting", r"^(?:你好|初次见面)[，。！! ]?(?:第一次|刚来|$)"),
    ("book-curiosity", r"书名|封底|好奇.{0,10}(?:小说|书)"),
    ("curiosity", r"好奇|有点奇怪|第一次看到|我发现|我刚看到"),
)


def example_block(text: str, *, partner: bool, close: bool) -> str:
    audiences = {"any"}
    if partner:
        audiences.add("partner")
    if close:
        audiences.add("close")
    selected = []
    budget = MAX_EXAMPLE_CHARS
    for situation, pattern in SITUATIONS:
        if not re.search(pattern, text):
            continue
        matches = [e for e in EXAMPLES if e.situation == situation and e.audience in audiences]
        if matches:
            example = matches[-1]
            line = f"用户：{example.user}\n你：{example.isla}"
            if len(line) <= budget:
                selected.append(line)
                budget -= len(line)
        if len(selected) == MAX_EXAMPLES:
            break
    if not selected:
        return ""
    return ("【虚构表达示范】\n只参考表达方式。台词、情节和动作属于示范。"
            "接到夸奖可以谢过，只有原话对得上才确认自己说过哪一句。"
            "告别时顺着眼前的话道别，别补线下动作，也别催他回来汇报。\n"
            + "\n\n".join(selected))


def example_only_reference(text: str, evidence: list[dict]) -> bool:
    user_texts = [row["content"] for row in evidence if row["role"] == "user"]
    return any(example.marker and example.marker in text
               and not any(example.marker in user_text for user_text in user_texts) for example in EXAMPLES)
