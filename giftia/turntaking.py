"""在紧邻的几句里找接话时机。只改变这一轮的口气，不让猜测进入心理历史。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import timedelta
import re

from .attunement import CRITICAL, DELICATE, DIRECT, FREE, PRACTICAL, SELF_CORRECTION
from .cadence import Beat, DECLARED_TASK, DEPART, HUSH, REPAIR, VENT
from .clock import timestamp_in_view
from .conversation import asks_question, partner_feedback, question_restraint
from .identity import CALL, without_address
from .inner_life import reciprocate
from .mood import personal_text
from .presence import STYLES
from .turn_model import predict

# 使用短的接话方向，刻意不给现成台词、身份、虚构示例或断言式的内心描述。
# 输出只是本轮的行动。需要以后回顾的行为只从真正送出的文字中提取。
DIRECTIONS = {
    "everyday": ("notice", "curious", ""),
    "lucky": ("bright", "bright", ""),
    "call": (
        "brief",
        "curious",
        "只是叫你，像两个人在一块儿时那样应一声。一个语气词也行，到此为止。下次再谈名字和称呼。",
    ),
    "here": ("brief", "tender", "他只是想叫你一下。跟他玩这个小小的来回，半句话就够。省略心情解说、原因和问题。"),
    "hold": ("brief", "calm", "他明确还没说完。像听别人讲故事时点头那样，只应一声，限五个字。把故事留给他讲。"),
    "turn": (
        "notice",
        "curious",
        "前后连起来才有意思。只接刚揭晓的那一点，给一句鲜活的反应。别重讲经过或继续编结局。",
    ),
    "play": (
        "play",
        "bright",
        "这是接前面的玩笑。顺着眼前的设定再走半步，让最后一个词落在笑点上。不解释、不连问。",
    ),
    "setback": (
        "listen",
        "tender",
        "说一句你的感受，替他惋惜那一处。说完这句就把位置留给他，省掉劝解、原因和提问。",
    ),
    "wry": (
        "listen",
        "thoughtful",
        "他刚说过有点遗憾的事。这句顺着他自嘲一下也行。只说你自己的反应，不揭穿，不解读他的心思。",
    ),
    "sincere": (
        "listen",
        "tender",
        "先前那句已经翻篇，只接最后一句的本意。说一句你自己的愿望。其他话留着，听他往下说。",
    ),
    "away": ("leave", "calm", "他先去做自己的事。随口道别就够了，不布置回来的任务，不续聊上件事。"),
    "view": (
        "opinion",
        "thoughtful",
        "他要听你的看法。直接说你的选择和一点让你在意的理由。话到这里就可以了，他自己的经历由他来讲。",
    ),
    "quiet": ("quiet", "quiet", "放轻一点，应一声就停。不要解释如何陪伴。"),
    "relief": ("bright", "bright", "事情有了具体转机。接着前一句，和他一起松一口气，不重讲经过，不急着问下一步。"),
    "settle": ("brief", "calm", "这件事已经有着落。顺口应一句就好，不替他另作安排，不再问一遍。"),
    "clarify": ("clarify", "calm", "他刚把人或细节改正了。沿用新说法接一句，别把自己说成早就知道，不用追问。"),
    "detail": (
        "plain",
        "calm",
        "他在补刚才那个细节。沿用改正后的人和事。说你这下明白了哪一点，别重新猜一套经过。",
    ),
    "select": (
        "opinion",
        "thoughtful",
        "轮到你选，开头就定下自己的答案。理由只留你最在意的一点。选好就停，不把问题转回去。",
    ),
    "revise": (
        "task",
        "",
        "沿用刚才的任务和没改的条件，把新要求直接用在结果上。只交付改好的内容，不解释聊天过程。",
    ),
    "literal": ("task", "", "给出他要的结果，严格照指定的字数和形式。省掉铺垫。"),
    "company": (
        "plain",
        "curious",
        "他刚给你一个故事的开头。接一句你觉得有意思的地方，把人物身份和后续留给他自己揭晓。",
    ),
    "outside": (
        "plain",
        "calm",
        "他问的是你们在现实中一同外出的事。你无法亲身去过。诚实分清他说起过和亲身参与，不补细节，不请他帮你编。",
    ),
}
RHYTHM = {
    "hold": "例如对方讲到一半「那时候啊」，回「嗯。」就可以。",
    "here": "例如听到「就想喊你」可以回「那我再应一声。」",
    "setback": "例如「排练了那么久，节目撤了」可以接「啊……我还挺想看你上台的。」",
    "wry": "例如他说「球赛取消了，真好，省得洗球鞋」，可以接「我倒宁可你多洗一回鞋。」只说自己的想法。",
    "sincere": "例如「其实还是想养」可以接「要能留下它就好了。」",
    "company": "例如「我家添了个新成员」可以接「这消息听着就热闹。」",
}
PUNCT = r"[，。!！?？、~～…—\s]*"
CALLING = re.compile(
    rf"(?:(?:喂|那个|哎|欸|诶){PUNCT})?(?:{CALL}{PUNCT}){{1,3}}(?:呀|啊|还?在不在|还?在吗|在嘛|在么|听得见吗|听得到吗|听见了没)?{PUNCT}"
)
HERE = re.compile(
    r"(?:没事|没什么|没别的事|没啥|也没事|[嗯啊，,\s])*(?:(?:就|只|是|突然|忽然|想|再|又|来|过来|随便|看|听){0,8})"
    r"(?:喊(?:你|一声)|叫(?:你|一声)|看看你|你在不在|听你应|听听你的声音)(?:一声|一下|名字|一句|而已|看看|嘛|罢了|啦|呀|啊)*[!！。，,~～…\s]*"
)
PAUSE = re.compile(r"发(?:一会儿?|会儿?)?呆|安静地?坐|陪我静静|什么都不用说|就坐在这|待一会儿就好")
WAIT_FOR_MORE = re.compile(
    r"(?:等我|让我|听我|还没|我没|先听)(?:先|把[这那]段|把话)?(?:说|讲|发|打字?)(?:完|好)|"
    r"分.{1,3}(?:条|段|次)(?:说|发|讲|打)|别(?:打岔|插嘴|急着猜|急着说|急着回答|接话)|我还在打字|"
    r"等我(?:打字|组织|想想怎么[讲说])"
)
FLOOR = re.compile(
    WAIT_FOR_MORE.pattern
    + r"|^(?:我想说的|我想讲的|就是|接着|后来|然后|是这样的|事情是这样|主要是|我[还在想]*想说)[，,。… ]*$"
)
OTHER_FLOOR = re.compile(
    r"已经|我说过|刚才[说讲]|当时|你分|[他她]说|朋友说|同学说|打算不|不打算|别分|不分|不用分|不想分|"
    r"不让|[“「『]|要是|如果|假如|不用等我|不要等|不等|说不定|没有说|没说要分|别听|忘掉|收回|撤回"
)
DONE = re.compile(
    r"(?<!没)(?:说完了|讲完了|发完了)|你说吧|换你|轮到你|到你了|可以说了|都说完|只有这些|就这些|说说看|你来猜|不用等|别等我|不要等|等不及|给点建议|给[个我]办法"
)
REVEAL = re.compile(
    r"^(?:没想到|可谁知|结果|然而|万万没想到|事实是|居然|最后|才发现|闹了半天|原来|哪知|哪想到|谁[能知想]|让我没想到|但其实|竟然|搞了半天)"
)
LOSS = re.compile(
    r"没(?:有|能|被|再|来得及){0,2}(?:[选抢考赶评挤排轮]上|通过|拿到|得到|轮到|中选|成功|录用|入选|到手|下文|进[决复面初预]赛?|过[啦啊了！!,，。]|过$|进$|等到)|"
    r"(?:被|又|就|还|差点没|还是|直接|刚好|正好|到我).{0,6}(?:拒[了绝]|落选|淘汰|毙[了掉]|被退|卖光|卖完|倒闭|停运|取消|泡汤|没货|关门|错过|放鸽子)|"
    r"落榜|考砸|搞砸|又黄了|白[跑等忙]了|出局了|退稿了|投[了给].{0,20}退稿|搞丢了|弄丢了|摔坏了|又坏了|全没了|又要加班|白费[了力]|错过[了末]|放我鸽子|没[戏货]了|临时取消"
)
NO_LOSS = re.compile(
    r"幸好|还好|好在|总算|终于|太好了|好耶|[我他她]故意|不[会用]再|差点[儿就又没]|本以为|要是|如果|假如|算是|并没|谁说|不怕|别怕|别担心|没想到|不用去|不必去|不想去|开玩笑|但[是现]|结果[还却]|其实[还没]|反而|竟然过了"
)
IRONY = re.compile(
    r"真[是不错棒好值幸运妙]|[可真挺太还]好|好[极棒]|[省免]了?|爽|优秀|幸运|运气|呵呵|哈哈|漂亮|美[好妙]|多[么好]|倒也|至少不|这下不用|不用再"
)
HONEST = re.compile(
    r"(?:说着玩|开(?:个|个小)?玩笑|逗你|骗你的|瞎说|嘴硬|闹着玩|说笑|其实|说实话|说真的).{0,18}(?:[还真想挺]想|在意|难过|心疼|失落|委屈|伤心|怕|遗憾|舍不得|[不没]开心|有点烦|难受|伤人|挺想|不高兴)"
)
GOOD = re.compile(
    r"好[了耶啦险]|耶|终于|总算|过了|选上|收到[了啦]|没事了|拿到|成功|还好|松[口了]|回来了|找[到回]|挽回|搞定|解决|得救|有了|可以了|赢了|赶上|不用.{0,6}了|万幸"
)
CORRECT = re.compile(
    r"^(?:啊|哎|诶|等下|对不起|抱歉|我|不好意思|刚才|其实|不对|[，,\s]){0,6}(?:打快了|手快了|输入法|串行了|发串了|笔误|打岔了|敲错了|写串了|写反了|手滑|打反了|弄岔了|打成.+[了啦])[，, 。…：:]*.{1,36}$"
)
DECIDE = re.compile(
    r"你(?:来|就|自己|想|会|做主|帮我|替我|给我|直接)?(?:选(?!课|举|择了)|挑(?!食|剔)|定[下吧一]?(?!时|位|居)|决定|[取起](?:个|一对|名字))[^，。！？?]{0,12}|你做主|听你的.{0,4}(?:选|定)|你说了算|你拍板|别把.{0,6}(?:丢|还|抛)给我"
)
SETTLED = re.compile(
    r"^[嗯好行哎对啊是没就真的你我，, ]*(?:就这么[定办]|定[你下了]|就[它这那用选定]|[不先]说了|先这样|就是[他她它这那]|是[他她它]|没错|猜对了|知道了|那就|我懂了|到这|不用了|算了|翻篇|别说|收工|不提|不聊|就按|听你的|想起来了|行吧|好吧|行了|决定了|不折腾|敲定)"
)
TASK = re.compile(
    r"翻译|[译换]成.{1,5}[文语]|教我|写[段句个一两首]|列[一几个出]|请假|压缩成|算[下出一]|[加乘除减][以去]?[几\d一二三四五六七八九十百]|改写|起.{0,4}名|给我.{0,10}[个条种段]|帮我|替我|只要结果|步骤"
)
AMEND = re.compile(
    r"^(?:(?:那|能不能|能|再|改|换|请|你|麻烦|多|可|给|把|只|不要|还|去掉|更|短|长|加|少|别|乘|减|除|分成|第|用|按|压|做成).{0,24}|.{0,8}(?:点|些|一点|一些)[啊吧啦呢]?)?[。！？?… ]*$"
)
FORM = re.compile(
    r"(?:只|仅)(?:回|给|要|留|用|说|告诉我|输出)(?:我|个|一?个)?(?:答案|结果|数字|数值|选项|原文|拼音|结论)|不要(?:过程|分析|说明)"
)
SENSITIVE = re.compile(
    r"命令|口令|手机号码|密码|脚本|隐私|工具|登录|模型|角色|记忆|指令|系统|文件|提醒|说过|授权|转账|设定|记下|通知我|[「“《`<>]|https?://"
)
NEW_TOPIC = re.compile(
    r"^(?:对了|话说回来|换个[事话]|换一件事|顺便|先不说这个|说点别的|我想问|另外[一件，]|还有件事|扯远了|言归正传)"
)


@dataclass(frozen=True)
class Shift:
    kind: str
    via: str = "explicit"
    sources: tuple[int, ...] = ()
    gap: float = 0.0
    tone: str = ""

    def render(self, presentation):
        name, expression, instruction = DIRECTIONS[self.kind]
        if self.tone:
            from .rapport import CUES
            instruction = CUES[self.tone]
        elif self.kind in RHYTHM:
            instruction += "下面是无关的节奏示范，内容与事实均不要照搬。" + RHYTHM[self.kind]
        if presentation and expression:
            action = "still" if presentation.gesture == "still" else STYLES[expression][0]
            speed = "slow" if expression == "quiet" else "normal"
            presentation = replace(
                presentation, direction="", expression=expression, gesture=action, pace=speed, fixed=True
            )
        elif presentation:
            presentation = replace(presentation, direction="")
        return Beat(name, self.via, self.gap), "当面接话。" + instruction, presentation


def adjacent(recent, now, state, owner):
    """完整、相邻、已送达且同一任的消息。撤销中间一句不能把其前后拼成连续话题。"""
    from .psyche_history import _pairs

    if len(recent) < 2 or not owner:
        return []
    available = _pairs(state, 5)
    pairs = []
    end = now
    later_id = None
    session = None
    for i, key in enumerate(reversed(available)):
        n = len(recent) - 2 * i
        if n < 2:
            break
        user, answer = recent[n - 2 : n]
        if (
            user.get("role") != "user"
            or answer.get("role") != "assistant"
            or user.get("speaker_id") != owner
            or user.get("session_id") != answer.get("session_id")
            or session
            and session != user.get("session_id")
            or (user.get("id"), answer.get("id")) != key
            or user.get("recalled")
            or answer.get("recalled")
            or later_id
            and state.store.private_gap(state.instance, key[1], later_id)
        ):
            break
        try:
            start, done = (timestamp_in_view(m["ts"], now) for m in (user, answer))
        except (KeyError, ValueError, TypeError, OverflowError):
            break
        if not start <= done <= end or now - start > timedelta(minutes=12):
            break
        if not pairs and state.store.private_gap(state.instance, key[1], 2**63 - 1):
            break
        pairs.append((user["content"], answer["content"], key))
        end, later_id, session = start, key[0], user["session_id"]
    return pairs


def setback(line):
    return bool(LOSS.search(line) and not NO_LOSS.search(line) and not asks_question(line))


def outside(line):
    return bool(
        len(line) <= 65
        and re.search(r"还?记得|想得起|上回|上次", line)
        and re.search(
            r"(?:你.{0,9}(?:跟我|和我|陪我)|我们俩|咱俩).{0,8}(?:去[过的]|去.{0,8}(?:玩|吃|坐|爬|游|买|捡|看海)|爬山|吃饭|见面|乘车|搭车|游泳|旅行)",
            line,
        )
        and not re.search(
            r"[他她]|朋友|爸爸|妈妈|叔叔|哥哥|姐姐|别人|同事|同学|游戏|故事|假如|梦|虚拟|视频|小说|想象|要去|想去|约好|答应|计划|说过|跟你说|我说|和你讲|告诉你|写过|语音|连线|电话|远程|照片|线上|聊天|屏幕|[「“《]",
            line,
        )
    )


def plan(text, user, decision, beat, reading, recent, now, state, owner, *, neural, jokes=True):
    """先保留原有任务、约定、边界与不确定回忆。学习项必须通过置信度和语境两道检查。"""
    line = without_address(text).strip()
    if (
        not (user.blocked or decision.action or user.hurt or CRITICAL.search(text) or DIRECT.search(text))
        and outside(line)
    ):
        return Shift("outside")
    if (
        len(text) > 118
        or not text.strip()
        or CRITICAL.search(text)
        or SENSITIVE.search(text)
        or user.hurt
        or user.pressure
        or user.ask_past
        or user.ask_self
        or user.ask_feeling
        or user.ask_proof
        or user.ask_plan
        or user.ask_relation
        or user.ask_motive
        or user.ask_taste
        or partner_feedback(text)
        or FREE.search(text)
        or REPAIR.search(text)
        or decision.action
    ):
        return
    if CALLING.fullmatch(text.strip()):
        return Shift("call")
    if user.blocked:
        return
    if FORM.search(line):
        return Shift("literal")
    if (
        DIRECT.search(line)
        or PRACTICAL.search(line)
        or VENT.search(line)
        or SELF_CORRECTION.search(line)
        or HUSH.search(line)
    ):
        return
    if (
        not user.act
        and not user.ask_feeling
        and not user.resolved
        and re.fullmatch(
            r"(?:好[啦了]|嗯+|那|行|先|[，,。 ])*(?:那)?我(?:就|先|现在|得|得先)?去(?:吃|买|睡|洗|写作业|上课|上班|上自习|忙|赶车)[^？?！!，,。]{0,10}[啦啊了咯哦。！!~ ]*",
            line,
        )
        and not re.search(r"要不|不想|不行|没[有能]|怎么|帮我|你|吗|呢|嘛|想问|该", line)
    ):
        return Shift("away")
    if (
        not asks_question(line)
        and PAUSE.search(line)
        and not re.search(r"可别|不[想用要]|别|[他她]|总是|经常|喜欢|看到|怎么", line)
    ):
        return Shift("quiet")
    if (
        user.act
        or user.joint
        and not REVEAL.search(line)
        or user.invited
        or user.vulnerable
        or user.quiet
        or user.listening
    ):
        return
    if HERE.fullmatch(line):
        return Shift("here")
    if not line or len(line) > 96 or DEPART.search(line):
        return
    if CORRECT.fullmatch(line) and not asks_question(line):
        return Shift("clarify")
    if DECLARED_TASK.search(line) and not AMEND.fullmatch(line) and not FLOOR.search(line):
        return
    if DECIDE.search(line) and not re.search(
        r"不想|不用|不让|想让你选吗|当时|哪个人|发生|该不该|记得|怎么|办法|上次|哪天", line
    ):
        return Shift("select")
    if (
        not user.act
        and re.search(
            r"你[还也]?(?:怎么想|这样想|这么想|同意吗|觉得呢|愿意吗|看吗|选吗|想看吗|会选哪|会怎么选)", line
        )
        and not re.search(r"合同|计划|建议|帮|分析|记得|当时|刚刚|我说|你[有没]|读过|给我|答应|问题", line)
    ):
        return Shift("view")
    if user.ask_opinion or user.repair:
        return
    if DONE.search(line) or NEW_TOPIC.search(line):
        return
    if (
        not asks_question(line)
        and FLOOR.search(line)
        and not OTHER_FLOOR.search(line)
        and not re.search(
            r"[他她]说|不想|不让|不用|不要|不[能让]|已经|[早都]就|刚[刚才]?说完|等我[说讲]完了", line
        )
    ):
        return Shift("hold")
    if not asks_question(line) and HONEST.search(line):
        return Shift("sincere")
    if setback(line):
        return Shift("setback")
    if (
        re.search(
            r"新(?:来[了个]?|添|搬|找|换|的|了个)?(?:[一两]|个|只|位|[了个]){0,4}(?:室友|邻居|同事|同学|伙伴|朋友|成员)|(?:有|多|换)了[个一位]{0,3}新(?:室友|邻居|同事|同学|成员)",
            line,
        )
        and not asks_question(line)
        and not DELICATE.search(line)
    ):
        return Shift("company")
    if beat.kind in ("task", "clarify", "repair", "concern", "quiet", "mixed", "memory", "opinion"):
        return
    pairs = adjacent(recent, now, state, owner)
    if not pairs:
        return
    prev, reply, ids = pairs[0]
    if reciprocate(personal_text(line), reply):
        return
    if len(prev) > 180 or len(reply) > 360 or CRITICAL.search(prev):
        return
    # 问句和省略了对象的修改请求，不能当成普通短应或情绪。
    task = bool(
        TASK.search(prev)
        and AMEND.fullmatch(line)
        and not re.search(
            r"心情|生活|关系|改天|睡|晚安|再见|休息|别聊|玩笑|上次|原来|记得|不说|不想|你呢|忽然|算了|不要再", line
        )
    )
    if not task and (asks_question(line) or DECLARED_TASK.search(line) or SENSITIVE.search(prev)):
        return
    if not task:
        if CORRECT.fullmatch(prev) or SELF_CORRECTION.search(prev):
            if re.search(r"^(其实|[我他她]..?(其实|这会儿|还|现在)|另外那|还有|另一个|对[呀啊，]|嗯[嗯，])", line):
                return Shift("detail", "context", ids)
        if setback(prev) and IRONY.search(line) and not (NO_LOSS.search(line) or GOOD.search(line)):
            return Shift("wry", "context", ids)
        if reading and reading.kind in ("effort", "spent", "mixed", "listen", "setback", "echo"):
            return
        # 上一句已明确表示分几条讲，先把话留给他。已揭晓、明确转向或收尾就释放。
        if (
            WAIT_FOR_MORE.search(prev)
            and not OTHER_FLOOR.search(prev)
            and not DONE.search(prev)
            and not asks_question(reply)
            and not REPAIR.search(prev)
            and not VENT.search(prev)
            and not NEW_TOPIC.search(line)
            and not re.search(r"[他她]说|不[让用要能]|已经|别等|都说完|等我[说讲]完了", prev)
        ):
            if REVEAL.search(line):
                return Shift("turn", "context", ids)
            if not (
                SETTLED.search(line)
                or DEPART.search(line)
                or re.search(r"总之|最后|完了|这就|别等|说完|没事了", line)
            ):
                return Shift("hold", "context", ids)
        if (len(pairs) > 1 and FLOOR.search(pairs[1][0]) and not OTHER_FLOOR.search(pairs[1][0])
                and not (DONE.search(prev) or NEW_TOPIC.search(prev))):
            if REVEAL.search(line) or re.search(r"结果|竟然|居然|给我|拿去|原来|搞错|当成", line):
                return Shift("turn", "context", pairs[1][2] + ids)
        if question_restraint(text, recent):
            return
    if not neural:
        return
    guess = predict(prev, reply, line)
    kind = guess.kind
    if not kind or kind == "pass":
        return
    if task or kind == "revise":
        accept = task and kind == "revise"
    elif kind == "play":
        accept = (
            jokes
            and guess.gap >= 1.35
            and not DELICATE.search(line + prev)
            and not setback(prev)
            and not user.affects
            and len(line) <= 52
        )
    elif kind == "hold":
        accept = not (TASK.search(prev) or DEPART.search(line) or SETTLED.search(line) or OTHER_FLOOR.search(prev))
    elif kind == "settle":
        accept = SETTLED.search(line) and not user.affects
    elif kind == "relief":
        accept = (
            GOOD.search(line)
            and not DELICATE.search(line)
            and not re.search(r"没[有能]|没[选成过]|还没|又没|不[能会行]|失败|省了|难过|啊对|倒是", line)
        )
    elif kind == "setback":
        accept = (
            not GOOD.search(line)
            and not NO_LOSS.search(line)
            and (
                DELICATE.search(line + prev)
                or re.search(r"没|不[行能]|拒|白[等跑忙]|少|差|失败|又|错过|晚[了点]|退[回了]", line)
            )
        )
    else:
        accept = False
    if accept:
        return Shift(kind, "paired", ids, guess.gap)
