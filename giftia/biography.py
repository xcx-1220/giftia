"""把两段有来历的经历接起来，区分改变、回想、还没完成与暂时说不准。"""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
import re

from .afterwards import KINDS, SITUATIONS
from .attunement import DIRECT
from .continuity import asks_about_other
from .crafts import METRICS
from .identity import CALL
from .life_journal import parse_time
from .psyche import Decision, evidence

# 只处理对本人的提问。要求精确时刻、原话或他人的经历不能拿概况替代。
OTHER = re.compile(
    r"[他她它]|我(?:最近|的|自己|同事|朋友|家人|室友|同学|弟|哥|妹|姐|妈妈?|爸爸?|那件)|我有没有|别人|你们|"
    r"如果|假如|假装|仿照|例如|台词|举例|怎么做|写一|教程|请替|帮我|翻译|帮忙|推荐|评价一下|"
    r"今天|昨天|上周|上星期|前天|上个月|去年|第[一二三四五六七八九十]|具体时间|哪天|几次|几点|原话|哪年|"
    r"[《「“”」》\x22\x60<>0-9]|教我|怎么学|怎么编|怎么弹|证明|代码|提醒我|到时候|你会不会|"
    r"你觉得.{0,10}(?:我|小[一-龥]|阿[一-龥])(?:的|该|会|比|有|在|以前|现在|最近)|你和(?!我)|你跟(?!我)"
)
SELF = re.compile(
    rf"(?<![和对跟比给问])(?:你(?!们)|{CALL})(?=.{{0,14}}(?:你|自己|想|过|最近|之前|以前|学|啦|吗|哪|什么|"
    r"事情|发现|遇到|没|改|还|有|又|感觉|现在|[？?]))"
)
US = re.compile(r"我们(?:俩|两个)?|咱(?:俩|们)|你(?:和|跟)我|我(?:俩|跟你|和你)")
RELATION = re.compile(
    r"默契|没(?:有)?(?:接好|听懂我|接住|听对)|没看懂我的|我(?:说过|觉得|告诉你|不喜欢).{0,10}(?:问|说|不妥|不好)|"
    r"(?:哪|什么|那).{0,6}(?:说错|做错|搞砸|惹我|理解错|乱猜|听错|误会我|没分寸)|聊天.{0,8}(?:教训|改进|学到)|"
    r"你.{0,6}(?:安慰我|回应我|听我|陪我|接我|逗我|跟我说话).{0,12}(?:学|变|进步|合适|喜欢|不对)|"
    r"(?:相处|聊天).{0,8}(?:学会|学到|做得更好|拿捏|分寸)"
)
BETTER = re.compile(
    r"比以前.{0,6}(?:好|强|熟练|顺手|拿手)|有(?:没[有]?|了|什么|哪些)?.{0,7}(?:进步|长进|改进)|"
    r"做得更好|更擅长|练出|新学会|学[会到了].{0,4}(?:什么|哪)|哪件事.{0,7}(?:越做越|熟练)"
)
WRONG = re.compile(
    r"没.{0,6}(?:起作用|管用|能改善|变好|好转|改好|进展|进步|奏效|改动|接好|接住)|不(?:太)?(?:奏效|管用|起作用|成功)|"
    r"有卡住|遇到.{0,5}(?:瓶颈|卡|挫折)|失败|行不通|白费|总.{0,4}(?:卡在|卡住)|试了.{0,6}(?:没用|不行|白费)|没达到|越改越"
)
RETURN = re.compile(
    r"(?:放[下过弃]|搁[置下过]?|停[下来过]?|收起来).{0,12}(?:回来|重[拾新]|再|拿|捡|继续|又)|"
    r"重新(?:捡起|拿起|拾起|开始做)|又(?:拿起来|捡起来|翻出来)"
)
UNFINISHED = re.compile(
    r"半途|没(?:有)?(?:做完|完成|改完|收尾)|未完|没了下文|搁着|还想接着|留到以后|停在半路|没做成"
)
DROP = re.compile(
    r"决定不再[改做]|(?:已经|后来|最后|决定|真的|你自己|彻底|干脆).{0,4}放弃|不打算(?:再|继续)|不想再改"
)
TRANSFER = re.compile(
    r"(?:这里|学的|一件事|一个作品|一个爱好|以前|上次|原来|之前).{0,14}(?:别处|另一个|用上|用到|派上用场|借到|拿来)|"
    r"举一反三|沿用|老办法"
)
MAKING = re.compile(
    r"兴趣|练习|作品|小项目|独处|手上|写.{0,3}(曲|歌)|小曲|织纹|数织|旋律|谱子|花纹|做东西|改法|在学什么|尝试|自己做|稿子"
)
KIND = {"weave": r"织纹|编织|花纹", "melody": r"曲子|小曲|音乐|作曲|旋律|谱子", "nonogram": r"数织|填格|格子谜"}
MISSING = "这件事没有能核对的经历。只说一句自己一时想不起合适的例子。别编任何过往或替换话题。"
CARE = "只挑有把握的一点用自己的话讲，不背记录，不概括他是什么样的人。"
PERSONAL = (
    "这是你自己在书房做的练习。挑一处自己最在意的地方讲，像聊一件小事。"
    "只讲给出的这一步，不加日期、当时的想法、后续决定或对方的经历。别假装实际听过或手工织过。"
)


def reflection(mind, text, now):
    points = list(mind.after.lessons)
    if mind.joke_boundary:
        points = [p for p in points if p.action != "play"]
    recent = [p for p in points if now - p.at < timedelta(days=45)]
    if re.search(r"最近|这阵|这段|近来", text):
        points = recent
    if not points:
        return
    if re.search(r"没接|没听|不喜欢|不好|说错|做错|误会|教训|哪里不|搞砸|不妥|乱猜|分寸不", text):
        bad = next((p for p in reversed(points) if p.sign < 0), None)
        if not bad:
            return
        line = f"有一回{SITUATIONS[bad.scene]}，我{KINDS[bad.action]}。他后来明确说那样没接好。"
        if bad.heard:
            line += "当时我有回应他的提醒，不能据此断言误会已经解开。"
        if now - bad.at >= timedelta(days=45):
            line = "只剩下轮廓，不能还原当时的话或时间。" + line
        return Decision("remember_change", line + CARE, bad.sources)
    for latest in reversed(points):
        peers = [p for p in points if p.scene == latest.scene]
        # 之后有相反反馈时，不把旧经验当作仍然有效的默契。
        if latest is not peers[-1]:
            continue
        old = next(
            (
                p
                for p in reversed(peers[:-1])
                if p.at.date() < latest.at.date() and (p.sign != latest.sign or p.action == latest.action)
            ),
            None,
        )
        if not old:
            continue
        then = SITUATIONS[latest.scene]
        if old.sign < 0 and latest.sign > 0:
            line = (
                f"都遇到{then}的时候。早先我{KINDS[old.action]}，他提醒我那次没接好。"
                f"隔了一阵我{KINDS[latest.action]}，那一回他明确说喜欢。"
                "不把两回当成一个误会的前因后果。"
            )
        elif old.sign > 0 and latest.sign < 0:
            line = (
                f"遇到{then}，以前我{KINDS[old.action]}，他觉得合适。"
                f"另一天我{KINDS[latest.action]}，他后来明确说不合适。留意这一次的区别，别说已经懂他。"
            )
        elif old.sign > 0:
            if latest not in recent:
                continue
            line = f"不同日子碰上{then}，我{KINDS[latest.action]}，他几次明确肯定过这点。只说遇到类似情形会倾向这么做。"
        else:
            continue
        if now - old.at >= timedelta(days=45):
            line += "早些那次只说大概，别复原对白、日期或场景细节。"
        return Decision("remember_change", line + CARE, evidence(*(p.sources for p in peers)))
    return None


def skill(studio, text, now, goal):
    """Only public, revalidated pieces. Fields come from the local workshop, never uploaded prose."""
    if not studio:
        return
    history = studio.hobby_history()
    groups = defaultdict(list)
    for h in history:
        groups[h["key"]].append(h)
    kinds = [k for k, pattern in KIND.items() if re.search(pattern, text)]
    if len(kinds) > 1:
        return
    for row in reversed(history):
        kind, action, key = row["kind"], row["action"], row["key"]
        if kinds and kind not in kinds:
            continue
        steps = groups[key]
        last = steps[-1]
        age = now - parse_time(row["at"], now)
        if age < timedelta() or (age >= timedelta(days=30) and re.search(r"最近|这阵|这段|近来", text)):
            continue
        title = row["title"]
        label = f"「{title}」"
        refs = [last["sources"]]
        if goal in ("return", "unfinished", "drop"):
            if goal == "return":
                if action not in ("rediscover", "resume"):
                    continue
                put = next((s for s in steps if s["action"] == "shelf" and s["at"] < row["at"]), None)
                if not put:
                    continue
                line = f"{label}早先搁下过。{put['note']}后来又拿出来。{row['note']}"
                if last is not row:
                    line += "后来的进度另算，别说现在还在改。"
            elif goal == "drop" and last is row and action == "abandon":
                line = f"{label}已经决定不再继续。{row['note']}别许诺重开。"
            elif goal == "unfinished" and last is row and action not in ("finish", "abandon", "keep"):
                line = f"{label}还没收好。最近一步是{row['note']}"
                if action == "idea":
                    line = f"{label}还只是一个念头，没做出第一稿。"
                if action == "shelf":
                    line += "搁着不代表要重新开始。"
            else:
                continue
        else:
            if not row["artifact"] or not row["technique"] or row["improved"] is None:
                continue
            if goal == "better" and not row["improved"]:
                continue
            if goal == "wrong" and (row["improved"] or not row["before"]):
                continue
            if goal == "transfer" and not row["learnedFrom"]:
                continue
            before, after = row["before"], row["after"]
            line = f"{label}有一次试了{row['technique']}。"
            if origin := row["learnedFrom"]:
                source = next(
                    (
                        s
                        for s in reversed(groups[origin])
                        if s["artifact"]
                        and s["at"] < row["at"]
                        and s["technique"] == row["technique"]
                        and s["improved"]
                    ),
                    None,
                )
                if not source:
                    continue
                refs.append(source["sources"])
                other = f"「{source['title']}」" if source["title"] != title else "另一份同名的练习"
                line += f"这招是从先前做的{other}里学来的。"
            if row["improved"]:
                line += f"这次{METRICS[kind]}从 {before} 处减到 {after} 处。只代表这点进步，不断言更美。"
            else:
                line += f"这次{METRICS[kind]}仍是 {before} 处，没减少。"
                if not before:
                    line += "原本已经没有这种问题，别当作还存在缺陷。"
                if action == "draft":
                    line += "试完保留了原样。"
            line += "只是那一稿的结果，别当成最后定稿。"
        return Decision("practice_review", line + PERSONAL, evidence(*refs))


def review(mind, text, now, studio):
    if not 4 <= len(text) <= 86 or DIRECT.search(text) or OTHER.search(text) or asks_about_other(text):
        return None
    if RELATION.search(text) and (US.search(text) or SELF.search(text)):
        reply = reflection(mind, text, now)
        if reply:
            return reply
        if re.search("默契", text) and (mind.character.samples or mind.support.lessons):
            return None
        return Decision("remember_change", MISSING + "不能把一次表态说成习惯。", missing="change")
    if not SELF.search(text) or not studio or not studio.hobbies.available:
        return None
    for query, goal in (
        (RETURN, "return"),
        (DROP, "drop"),
        (UNFINISHED, "unfinished"),
        (TRANSFER, "transfer"),
        (WRONG, "wrong"),
        (BETTER, "better"),
    ):
        if not query.search(text):
            continue
        if not MAKING.search(text) and not re.search(
            r"自己|哪件事|拿起来|捡起来|有[^。]{0,8}进步|你.{0,8}学会|从前学的", text
        ):
            return None
        return skill(studio, text, now, goal) or Decision("practice_review", MISSING, missing="practice")
    return None


# Ordinary observations can pick up a practiced way of noticing, without retelling a project.
SCENE = re.compile(
    r"刚才|刚刚|路上|看到|看见|听到|听见|发现|注意到|遇见|碰到|新添|今天.{0,10}(?:多了|有个|有一|路过)|有点像"
)
SKIP = re.compile(
    r"别|不要|不想|只想|提醒|记得|工作|加班|下班|上班|吃饭|回家|到家|不舒服|麻烦|出事|病|忘|吓|丢|烦|难过|"
    r"开心|不安|着急|没赶上|睡|快递到|求助|讲个|紧张|痛|受伤|心情|失望|夸我|聊正事|认真|请|分析|告别|"
    r"刚好想起|有点累|前任|难受|找不到|不见了|出问题|没了|意外|失败|骗|跟踪|危险|在哭|分手|离开|身故|离世|"
    r"今天穿|^.{0,8}今天换了|[「“《\x22\x60<>?？]|https?://"
)
WAYS = {
    "melody": (
        "你最近写过一段旋律。可以留心他说的场景里，一种声音突然停下或又响起来的瞬间。",
        r"停顿|节奏|声音|又响|一拍|咔哒|咚|啪嗒|旋律|小曲|音符",
    ),
    "weave": (
        "你最近在排织纹。可以留心两样东西并排时哪里不太一样，或一个颜色挨着另一个颜色时的样子。",
        r"颜色|对称|并排|花纹|倒影|亮暗|一深一浅|两边|织纹|针脚|一左一右",
    ),
    "nonogram": (
        "你最近在试解格子谜。可以从一句小线索，猜猜画面里没有明说的那一小块。只说你的猜法。",
        r"我猜|大概是|会不会|线索|缺了|少了|谜底|数织|拼图|格子",
    ),
}


def notice(studio, text, now, recent):
    """One weak alternative for neutral scenes. No invitations to redirect a vulnerable turn."""
    if (
        not studio
        or not 11 <= len(text) <= 75
        or not SCENE.search(text)
        or SKIP.search(text)
        or studio.mind.growth.unresolved(now)
    ):
        return
    groups = defaultdict(list)
    for row in studio.hobby_history():
        groups[row["key"]].append(row)
    active = [
        s
        for g in groups.values()
        if g[-1]["action"] not in ("abandon", "shelf")
        for s in g
        if s["artifact"] and timedelta() <= now - parse_time(s["at"], now) < timedelta(days=45)
    ]
    if not active:
        return
    current = max(active, key=lambda s: s["at"])
    age = (now - parse_time(current["at"], now)).total_seconds() / 86400
    if age >= 7:
        return
    kind = current["kind"]
    practice = [row for row in active if row["kind"] == kind]
    if len({r["key"] for r in practice}) < 2:
        return
    cue, pattern = WAYS[kind]
    if any(re.search(pattern, m["content"]) for m in recent[-10:] if m["role"] == "assistant"):
        return
    cue += (
        "只回他刚刚分享的事，别提自己的练习、爱好或规则。顺口说一个第一反应，"
        "不用问他，别把联想说成亲眼看见，也别猜他心里怎么想。"
    )
    decision = Decision("noticed_detail", cue, evidence(*(r["sources"] for r in practice)))
    return decision, 0.43 + 0.09 * (1 - age / 7) + 0.02 * min(4, len(practice))
