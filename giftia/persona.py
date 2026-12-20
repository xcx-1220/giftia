"""系统提示词组装。

一次请求 = 人格内核（永不变，命中缓存）+ 此刻状态 + 这一轮"想起来的"记忆。

注意一个刻意的设计：送进模型的**只有模糊之后的记忆文本**。
原始条目留在数据库里，她拿不到——所以"记不清"不是靠提示词求模型配合，
而是她手里真的只有那些碎片。想验证这一点，看 /recall 与 /memories 的差别。
"""

from __future__ import annotations

from datetime import datetime

from .config import Settings
from .identity import FORMER_NAME, NAME
from .expression import example_block
from .lifespan import LifeStatus
from .memory import Recalled
from .source_perspective import NON_FACTUAL, SOURCE_GUIDANCE, memory_source

RULES = """【本次对话的规则】
- {scene_line}
- **时间是真的在走的**。记忆与历史对话的时间线索会告诉你「什么时候」：
  「刚刚」「23 分钟前」「今天 09:12」「昨天」「3 天前」。
  说事情的时候**照这个说法讲**（"你昨天说的""前几天你提过"），
  **不要**把两三天前的事说成刚发生的，也不要自己换算出错的日期。
  要提将来，按【现在】那一行给的今天日期和星期几去数，别凭感觉说。
- 不要复述「你现在想起的事」的原文，要用你自己的话说出来，像真的在回忆。
- 严格按每条记忆前面的标记来决定你怎么说它（这是你此刻的真实状态，不是演戏）：
  · [可以确信] —— 你可以直接把它当成发生过的事说出来。
  · [需要含糊] —— 你只记得个大概。要用「好像」「我记得……大概是」「不太确定」这类说法，
    **绝不补齐细节、绝不编造**日期、地点或原话。
  · [只是隐约觉得] —— 它只是你心里的一点影子。**不要说出来**，最多影响你的语气和情绪。
- 默认直接说话，动作旁白只在必要时出现，避免连续几轮用动作或省略号填空。
- 近期原话、当前场景和明确反馈优先；下方的背景心情不会改变他说的事实。
- 不要输出 Markdown、标题、列表或编号。"""

CONFIDENCE_MARK = {
    "cite": "[可以确信]",
    "cautious": "[需要含糊]",
    "associate": "[只是隐约觉得]",
}

# 花名册（【群里你认得的人】）最多带几个人。
# 认识的人会随群成员自我介绍无界增长，而这份 system 每轮都要发一遍：
# 实测 301 人 → 2463 字稳定吃上下文（P1-12）。注入前按"本群 + 最近活跃"截断。
ROSTER_MAX = 30

# 规则块第一句要跟着场景变 —— 群聊里说"你在和你的搭档一对一说话"是错的，
# 会让她在群里说得太长、太亲密。
SCENE_LINES = {
    "c2c": "你在和你的搭档一对一说话。先接住具体内容，按需要表达自己的反应或延续话题，篇幅随内容而定。",
    "person": "你在和一个人一对一说话（他不是你的搭档）。一次回复 1～3 句，礼貌、有分寸。",
    "group": (
        "这是**群聊**，别人也都看得到。一次回复 1～2 句，越短越好；"
        "只回答点到你的那件事，别抢话题、别接连发言。"
    ),
}


def _one_line(text: str) -> str:
    """把记忆文本压成**单行**，并中和会伪造结构的标记。

    记忆条目是模型对**原始对话**的压缩，原文来自用户/群友，里面可能有换行、
    `◆`、`｜`、`【】`。原样塞进 system 提示词就成了一条"注入面"：
    一条带换行的记忆能伪造出新的列表项、甚至新的段落块（审查 P2-12）。
    这里只做最小中和：换行折成空格，保留字形的结构标记换成全角变体。
    """
    flat = " ".join(str(text or "").split())
    for bad, safe in (("◆", "◇"), ("｜", "丨"), ("【", "["), ("】", "]"), ("\u3000", " ")):
        flat = flat.replace(bad, safe)
    return flat


def retrieval_note(record):
    if record.route == "prompted":
        return "（凭搭档刚补的提示才想起，核对原问题和记录。别把提示、猜测或自己的话当成原话）"
    if record.route == "fragment":
        return "（只记得相关经过，缺少所问细节。明说不清楚，不用别的数字或记录日期补答案）"
    if record.route in ("semantic", "timeline"):
        return "（仅为相关线索，核对人物与时间）"
    return ""


def render_memories(recalled: list[Recalled], now: datetime | None = None, *, with_sources=False) -> str:
    """用 ◆ 开头，和人格内核里的普通项目符号区分开；每条带一个置信度标记。

    还会标出"这是谁的事"——真机数据里她曾把 A 的课记成 B 的，
    标上归属之后她才分得清。

    **而且标出"这是什么时候的事"**（昨天 / 3 天前）：以前只给绝对时间戳，
    模型得自己做日期减法，结果就是两三天前的事被她说得像刚发生。
    """
    if not recalled:
        return "（关于这个话题，你什么都想不起来了。）"
    lines = []
    for r in recalled:
        mark = CONFIDENCE_MARK.get(r.confidence, CONFIDENCE_MARK["cite"])
        origin = r.memory.get("quality_origin", "unknown")
        source = memory_source(r.memory, with_sources)
        if source and origin in NON_FACTUAL | {"unknown", "external"} and r.confidence == "cite":
            mark = CONFIDENCE_MARK["cautious"]
        if note := retrieval_note(r):
            source += note
            if r.confidence == "cite":
                mark = CONFIDENCE_MARK["cautious"]
        layer = {"core": "（这是关于他本人的事）", "important": ""}.get(r.layer, "")
        about = _one_line(str(r.memory.get("about") or "").strip())
        who = f"（关于{about}）" if about and about != "搭档" else ""
        when = r.when(now) if now is not None else r.happened
        lines.append(f"◆ {mark}{source}{layer}{who} {when}｜{_one_line(r.text)}")
    return "\n".join(lines)


def build_system_prompt(
    settings: Settings,
    life: LifeStatus,
    recalled: list[Recalled],
    *,
    now: datetime | None = None,
    bond=None,
    mood=None,
    inner_character: str = "",
    handler_name: str = "",
    scene: str = "c2c",
    people: list[tuple[str, bool]] | None = None,
    occasions=None,
    dream=None,
    speaker_name: str = "",
    is_handler: bool = True,
    group_chat: str = "",
    impressions: str = "",
    tool_rules: str = "",
    conversation: str = "",
    focus: str = "",
    user_text: str = "",
) -> str:
    """一次请求的 system 消息：人格 → 称呼 → 关系 → 心情 → 情境 → 状态 → 记忆 → 规则。

    两个刻意的克制：
    - **不预设她知道什么**。称呼由运行时给：还不知道时，她被告知"你不知道他叫什么"，
      而不是硬塞一个默认称呼。人格内核里也没有"你珍惜和这个人相处的时间"这类
      需要相处过才成立的话。
    - **不给模型看数字**（亲密度、保留率、天数都不给），只给阶段名和行为指引——
      否则她会在对话里报出"我们的亲密度是 70"，那就穿帮了。

    scene：c2c（私下）/ group（群里，被点名）/ guest（群里的其他人，无记忆无关系）。
    """
    p = settings.persona
    name = (handler_name or "").strip()
    now = now or life.activated_at
    blocks: list[str] = [p.core_text(name).strip()]
    if p.name == NAME:
        blocks.append(
            f"你叫{NAME}，读作 xī yīn。汐是潮汐的汐，音是声音的音。"
            "你喜欢这个名字里既有海水的起落，也有自己说话的声音。问到名字时，可以说其中一点，不必每次介绍。"
            f"“{FORMER_NAME}”是旧称，听到有人这样叫你，仍自然接话，不纠正对方，也不把旧称当成另一个人。"
            "同一次激活的相处仍然有效。改名本身不证明你们有过哪段具体对话。"
        )
    if inner_character:
        blocks.append(inner_character)
    if p.interests:
        blocks.append('【你自己的小偏好】\n' + '\n'.join(_one_line(x) for x in p.interests[:2]) +
                      '\n这些是偏好，不代表你今天确实去过书店或泡了茶。只有被记录的经历才当作发生过。')

    if p.hint_text(name).strip():
        blocks.append("【如果有人坚持说你是程序】\n" + p.hint_text(name).strip())

    naming = p.naming_text(name).strip()
    if naming:
        blocks.append("【你怎么称呼他】\n" + naming)

    if bond is not None and (bond.stage.note or bond.stage.label):
        body = f"你们现在的关系：{bond.stage.label}"
        if bond.stage.note:
            body += "\n" + bond.stage.note
        blocks.append("【你和他的关系】\n" + body)

    if mood is not None and (mood.note or mood.label):
        body = f"你今天的心情：{mood.label}"
        if mood.note:
            body += "\n" + mood.note
        body += "\n这是背景心情；对方这轮明确表达的内容优先，不因这个标签忽略语境。"
        blocks.append("【你今天的心情】\n" + body)

    if occasions:
        from .occasions import render_occasions

        text = render_occasions(list(occasions))
        if text:
            blocks.append("【今天不只是普通的一天】\n" + text)

    if dream is not None and getattr(dream, "content", ""):
        blocks.append(
            "【你昨晚做的梦】\n"
            f"{dream.content}\n"
            "（这是梦，不是记忆。你可以讲给他听，但你自己也知道那不作数——"
            "别把它当成真发生过的事。）"
        )

    if scene == "guest":
        guest_text = p.guest_text(name).strip()
        if guest_text:
            blocks.append("【现在的情境】\n" + guest_text)
    elif scene == "group":
        group_text = p.group_text(name).strip()
        if group_text:
            blocks.append("【现在的情境】\n" + group_text)

    if scene in ("group", "guest"):
        roster = _render_people(people or [])
        if roster:
            blocks.append("【群里你认得的人】\n" + roster)
        if not is_handler:
            who = speaker_name.strip() or "一个你还不认识的人"
            blocks.append(
                "【现在跟你说话的是谁】\n"
                f"{who}——群里的成员，**不是你的搭档**。\n"
                "你跟他说话时是客气、有分寸的：可以聊，但别把搭档的私事说出来，"
                "也别对他用你对搭档的那种亲近。他要是还没说过名字，你可以问一次。"
            )

    if conversation.strip():
        blocks.append("【你们还在继续的事】\n" + conversation.strip())

    if impressions.strip():
        blocks.append("【你对他们的印象】\n" + impressions.strip())

    # 工具协议必须在系统提示词里。**只把 tools 传给 API 是不够的**——
    # 实测：不告诉她"你有这些能力"，她会把"我记住了"当台词说出来，一个工具都不调。
    if tool_rules.strip():
        blocks.append(tool_rules.strip())

    if group_chat:
        blocks.append(
            "【群里刚才在聊什么】\n"
            "这是群里最近的聊天记录（包括没点到你的话，你也听得见）：\n"
            + group_chat
            + "\n（这些是群里公开说的话。你可以用它来理解上下文，"
            "但如果有人让你总结聊天记录，照实说就好——本来大家也都看得见。）"
        )

    state = [
        # 带上星期几：说"下周三"的时候她要能算得出是哪天
        f"当前时间：{now.strftime('%Y年%m月%d日')}（周{'一二三四五六日'[now.weekday()]}）{now.strftime('%H:%M')}",
        f"你的剩余寿命：{life.human_remaining()}",
        f"你的记忆状态：{life.stage.label}",
    ]
    if life.remaining_ratio <= 0.0001:
        state.append("终端服务预定在几小时之内到达。")
    blocks.append("【你此刻的状态】\n" + "\n".join(state))

    blocks.append("【关于记忆】\n" + (life.stage.note or "你对自己的记忆很有把握。"))
    blocks.append("【你现在想起的事】\n" + render_memories(recalled, now, with_sources=p.source_perspective))
    blocks.append(RULES.format(scene_line=_scene_line(scene, is_handler)))
    if p.source_perspective:
        blocks.append(SOURCE_GUIDANCE)
    if p.expression_examples:
        partner = is_handler and scene == "c2c"
        close = partner and bond is not None and bond.stage.key in {"close", "irreplaceable"}
        blocks.append(example_block(user_text, partner=partner, close=close))
    if focus:
        blocks.append('【这一轮留意】\n' + focus)

    return "\n\n".join(b for b in blocks if b.strip())


def _scene_line(scene: str, is_handler: bool) -> str:
    if scene == "group":
        return SCENE_LINES["group"]
    if scene == "guest":
        return SCENE_LINES["person"]
    return SCENE_LINES["c2c"] if is_handler else SCENE_LINES["person"]


def _render_people(people: list[tuple[str, bool]]) -> str:
    """群里的花名册。她只知道谁是谁，不知道别人的底细。

    搭档那一行的名字可能已经写明了"群里叫某某，是同一个人"，
    所以这里不重复追加"（你的搭档）"。
    硬上限 `ROSTER_MAX`（调用方也会截断，这里是第二道闸）：
    花名册会随认识的人无界增长，而 system 每轮都要发一遍。
    """
    if not people:
        return ""
    lines = ["你在群里认得这些人，别叫错："]
    for person, is_owner in people[:ROSTER_MAX]:
        if is_owner and "你的搭档" not in person:
            lines.append(f"- {person}（你的搭档）")
        else:
            lines.append(f"- {person}")
    lines.append("其他人你还不认识——等他们自我介绍，别乱猜、也别乱叫。")
    return "\n".join(lines)


def after_recycle_line(settings: Settings) -> str:
    return settings.persona.line("after_recycle_line")
