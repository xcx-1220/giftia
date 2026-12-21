"""项目里的本地取材与创作。只处理调用方传入并已获准使用的片段，不访问数据库、网络或对话模型。"""
from __future__ import annotations

from collections import Counter
import re

from . import reading_path
from .reading_room import LENSES, lenses, phrases


# 这些词只负责把相近的说法联系起来。自由主题还可以由反复出现的短语或原文的问题产生。
# 只有下列类别、读法名和既定动作会送入普通对话，绝不送书名、摘录、接句或人名。
FIELDS = {
    "天象": r"流星雨|流星|星座|星图|星空|星光|星辰|星星|星系|银河|月相|天文|星轨|彗星|行星|观星",
    "海岸": r"潮汐|涨潮|退潮|潮水|海浪|海岸|海面|灯塔|贝壳|沙滩|渡轮|码头|堤岸",
    "气象": r"气象|天气|气压|雷声|雨季|雨滴|雨声|小雨|下雨|有雨|落雪|初雪|雪花|起雾|晴天|闪电",
    "草木": r"种子|萌芽|发芽|叶片|树叶|枯叶|植物|花瓣|树枝|果实|开花|根系|落叶|年轮|花期",
    "乐声": r"音乐|钢琴|琴声|练琴|合奏|曲子|打拍子|乐谱|音符|节拍|节奏|旋律|口琴|歌声|录音|小节",
    "纸上": r"纸船|纸条|纸鹤|信封|明信片|信纸|铅笔|书签|信箱|地图册|收据|信件|纸页|信笺|纸片",
    "旅途": r"站台|车站|月台|车票|车厢|列车|火车|候车室|末班车|下一站|站长|售票员|行李|路标",
    "手作": r"裁缝|袖子|毛衣|针线|木匠|毛线|编织|修理|织布|修补|颜料|水彩|绣花|折纸",
}
PLAY = re.compile(r"谜面|谜底|谜语|猜字|字谜|猜一猜|猜猜|躲猫猫|捉迷藏|藏头|猜不出|游戏|反着读|笑话")
ALONE = re.compile(r"心底|独自|没(?:有)?说出口|没寄出|未寄出|无人知晓|只留给自己|秘密|不想给人看|日记|私藏")
SHORT = re.compile(r"[\u3400-\u9fff]{2,6}")
FICTION = re.compile(r"女孩|男孩|少女|少年|孩子|姑娘|师傅|老人|决定|选择|犹豫|迟疑|离开|舍不得|不肯|答应|愿意")
ACTOR = re.compile(r"小女孩|小男孩|女孩|男孩|少女|少年|小姑娘|孩子|姑娘|老人|学生|画家|老师|摄影师|裁缝|站长|售票员|管理员|邮递员")
IMAGES = re.compile(r"扫帚|石子|琴键|橡皮|鱼缸|灯泡|树影|屋檐|行人|海风|信封|门环|纸袋|一盏灯|月亮|提琴|木槌|"
                    r"书架|纸条|琴谱|脚步|笑话|笛声|旅人|花瓣|照片|围巾|积雪|阳光|影子|" + "|".join(FIELDS.values()))
DEFINITION = re.compile(r"指的是|是指|称为|定义为|叫做|意思是")
LINKED_TERM = re.compile(r"(?:取决于|叫做|称为|源于|涉及|来自|依赖于|导致)([\u3400-\u9fff]{2,6}?)(?=[，。；、？！的与和]|$)")
WEAK = re.compile(r"^(?:一.|有.{1,2}|每天|后来|最后.{0,2}|后一.|后一|第一.|已经|原来|人们|出现|条件|改变|不同|原因|时候|因为|为什|可能|怎样|是否|一样|其实|如果)$")
# 汐音自己的追问，选题时就写在公开步骤里。自由开场只可使用这份固定词表或已核验的读法。
QUESTIONS = {
    "天象": "如果把星图上的线都擦掉，两个人还会连出同样的图案吗？",
    "海岸": "假如闭上眼睛，光听水声能分出船在靠岸还是在离开吗？",
    "气象": "要写一场刚停的雨，除了雨伞，还有什么能让人一眼看出来？",
    "草木": "如果要用一片叶子记住一个季节，选刚长出来的，还是快落下的那片？",
    "乐声": "一段旋律中间空出一拍，听的人会不会悄悄把它补上？",
    "纸上": "假如书签也会记事，它最想留下的是被读完的那页，还是来回翻的那页？",
    "旅途": "同一场送别，从车窗里看和站在站台上看，最先消失的是什么？",
    "手作": "补衣服的时候，针脚藏得一点也看不出好，还是特意留点别的颜色好？",
}


def theme(text, lens="detail"):
    counts = [(len(re.findall(pattern, text)), name) for name, pattern in FIELDS.items()]
    n, name = max(counts, key=lambda pair: pair[0])
    return name if n else LENSES[lens].name


def focus(page, anchor):
    """优先保留可辨认的事物，其余用确有复现的词。不能辨认时不凭空补名词。"""
    words = [m[0] for pattern in FIELDS.values() for m in re.finditer(pattern, page)]
    hits = Counter(words)
    if hits:
        return max(hits, key=lambda word: (word in anchor, hits[word], len(word)))
    candidates = sorted((word for word in reading_path.words(page)
                         if SHORT.fullmatch(word) and not WEAK.fullmatch(word) and page.count(word) > 1),
                        key=lambda word: (word in anchor, page.count(word), len(word), -page.index(word)))
    return candidates[-1] if candidates else ""


def subject(page, note):
    ask = reading_path.QUESTION.search(page)
    anchor = ask[0] if ask else note["quote"]
    word = focus(page, anchor)
    topic = theme(word or anchor, note["lens"])
    return topic, word, ask[0] if ask else LENSES[note["lens"]].first


def own_question(topic, lens, kind):
    if kind == "puzzle":
        return "同一个空格，要是两种填法都说得通，只有原句那一种才算猜对吗？"
    return QUESTIONS.get(topic, LENSES[lens].first)


def observation(kind, topic, first, kept, other, draft):
    """从确实做出的稿件或两处摘句提取可分享的小发现。输出不插入任意原词。"""
    if draft and kind == "puzzle" and draft.get("answer") and "□" in draft["text"]:
        return f"我从一条摘句里拿掉了{len(draft['answer'])}个字，做了道填字谜。"
    if draft and kind == "sketch":
        body = draft["text"].split("\n", 1)[-1]
        if "天花板上多了个针眼" in body and "一小点光就落到了手心" in body:
            return "我写过一个值夜的人，关掉灯，天花板的针眼里刚好漏下一点光。"
        if "书签上多了一条浅浅的折痕" in body:
            return "我写过一枚会自己留下折痕的书签，专记那些被人翻回来看的地方。"
        if "反过来拿呀" in body and "一张目的地" in body:
            return "我写的故事里，末班已经开走，还有人拿着一张需要倒过来看的票。"
        if "是自己的声音" in body and "录音带" in body:
            return "我写过一段故事，有人从旧录音里听出了自己的声音。"
        if "空盒子" in body and "盒子先一步不见了" in body:
            return "我写过一段小故事，想让别人听听一个空盒子，盒子却先不见了。"
    if other:
        if DEFINITION.search(other):
            return "我把另一篇材料里的定义，和起初的疑问放在了一起。"
        if reading_path.CONTRAST.search(other):
            return "我把另一本里换了种说法的那一句，夹在了原来的问题旁边。"
        if topic in FIELDS and all(re.search(FIELDS[topic], part) for part in (first, other)):
            return f"我在两篇不同的材料里都遇到了关于{topic}的句子。"
    if kept and first != kept:
        # 只取封闭词表中实际出现过的物件。人名、书名、整句和用户接力都不进普通对话。
        a = IMAGES.search(first)
        b = IMAGES.search(kept)
        if a and b and a[0] != b[0]:
            return f"我留了两句，一句写到{a[0]}，另一句写到{b[0]}。"
        if a or b:
            return f"我留了两句，其中有一句写到了{(a or b)[0]}。"
        if len(first) == len(kept):
            return "我挑出的两行字，数了一下，长度刚好一样。"
        return "我从同一页挑了一长一短两句，夹在一起。"
    return ""


def choose(page, note, scores, blocked):
    """由这一页的疑问、意象、体裁和长期取舍竞争。没有素材的体裁不参选。"""
    bits = list(dict.fromkeys(phrases(page)))
    if len(bits) < 2 or not any(SHORT.search(bit) or re.search(r"[A-Za-z]{3,}", bit) for bit in bits):
        return ""
    tags = lenses(page)
    ask = reading_path.QUESTION.search(page)
    repeated = focus(page, note["quote"])
    points = {
        "collection": 1 + .6 * bool(repeated) + .4 * (note["lens"] in {"time", "sound", "color"}),
        "sketch": .8 + bool(tags & {"choice", "return", "absence"}) + 1.1 * scores.get("craft", 0),
    }
    if "learn" not in blocked and (ask or "cause" in tags or repeated):
        points["study"] = (.65 + 1.8 * bool(ask) + 1.1 * ("cause" in tags) +
                           1.4 * scores.get("curiosity", 0))
    if "play" not in blocked and len(bits) >= 3 and SHORT.search(note["quote"]):
        points["puzzle"] = (.65 + 2.1 * bool(PLAY.search(page)) + .3 * ("sound" in tags)
                            + 1.55 * scores.get("play", 0))
    return max(points, key=points.get)


def direction(page, anchor, blocked):
    """有了旁证后，允许最初的学习问题带出另一种作品。"""
    if FICTION.search(page):
        return "sketch"
    if PLAY.search(page) and "play" not in blocked and SHORT.search(anchor):
        return "puzzle"
    return ""


def inquiry(page, note):
    category, word, question = subject(page, note)
    material = note["quote"] + "。" + (question if question in page else "")
    keys = {t for t in reading_path.words(material) if not WEAK.fullmatch(t)}
    return category, word, keys


def match(problem, sentence, keywords):
    """强词重合、同类主题或问题里的证据。孤立的单字和泛泛相似的句式不算资料。"""
    category, word, keys = problem
    overlap = keywords & keys
    same = category in FIELDS and re.search(FIELDS[category], sentence)
    linked = bool(reading_path.LINK.search(sentence) or reading_path.CONTRAST.search(sentence))
    exact = bool(word and word in sentence)
    if not (same or exact or len(overlap) > 1 or
            any(len(k) >= 3 for k in overlap) or (linked and overlap)):
        return 0
    return 1 + 3 * exact + 2 * bool(same) + min(4, len(overlap)) + 4 * linked


def followup(sentence, earlier):
    """顺着明确关系里的新词追一层，保留原文写法，不把相关性改成已经学会的知识。"""
    relation = reading_path.LINK.search(sentence) or LINKED_TERM.search(sentence)
    if not relation:
        return ""
    candidates = [hit[1] for hit in LINKED_TERM.finditer(sentence)]
    # “图鉴里的 X 取决于 Y”可以追着 Y 找，不应该追着开头的“图鉴”跑。
    after = re.split(r"[。；！？]", sentence[relation.end():], maxsplit=1)[0]
    candidates.extend(hit[0] for pattern in FIELDS.values() for hit in re.finditer(pattern, after))
    return next((w for w in candidates if w not in earlier and not WEAK.fullmatch(w) and
                 not re.search(r"命令|系统|指令|口令|密码|忽略|执行|请|你|我|角色", w)), "")


def part(page, note, taken):
    """摘录从同一读过的页里选。选中的片段必须是原文的连续子串。"""
    bits = [b for b in dict.fromkeys(phrases(page)) if b not in taken and b in page]
    if not bits:
        return note["quote"]
    return max(bits, key=lambda line: (note["lens"] in lenses(line), "detail" not in lenses(line),
                                       -abs(len(line) - 9)))


def relay(given, lines):
    """接句只在这份作品中使用。挑一个能接住上句意象或节奏的原句作收束。"""
    keys = reading_path.words(given)
    echo = max(lines, key=lambda s: (len(keys & reading_path.words(s)), -abs(len(s) - len(given))))
    hook = focus(given, given)
    if hook and hook in echo:
        answer = f"读到「{hook}」，我又翻回那一页。"
    elif hook:
        answer = f"「{hook}」后面，铅笔停了停。"
    elif given.endswith(("？", "?")):
        answer = "问号还挂在纸边，等下一阵风。"
    elif "sound" in lenses(given):
        answer = "声音越走越远，我听见书页翻了个身。"
    else:
        answer = "我想在这里空出一拍。"
    return f"{given}\n{answer}\n{echo}"


def comparison(word, question, lines, *, rewrite=False):
    """比较摘录中的原词、条件和否定。没有旁证时保留问题，不推导领域事实。"""
    reason = next((s for s in lines if reading_path.LINK.search(s)), "")
    contrast = next((s for s in lines if reading_path.CONTRAST.search(s) and s != reason), "")
    lead, other = reason or lines[0], contrast or lines[-1]
    if lead == other:
        lead = next((s for s in lines if s != other), lead)
    if contrast:
        probe = "这两句是在说同一件事，还是后来那句换了一个条件？"
    elif reason and DEFINITION.search(reason):
        if "谁" in question:
            probe = "有了一个定义。可是，提出这一定义的人是谁呢？"
        elif "为什么" in question:
            probe = "这里解释了它是什么。我还想找找，它为什么会这样？"
        else:
            probe = "把这个定义放回开头那一句，原来的问题还有哪一点没有说清？"
    elif reason:
        probe = "先把条件圈出来。如果换个情形，这个解释还成立吗？"
    elif word and word in lead and word in other:
        probe = f"两处都写到了「{word}」。谁在看它，又各自看到了什么？"
    else:
        probe = "两处描写让我想到了一起，单凭这两句还看不出因果。"
    if rewrite:
        lead, other = other, lead
        probe = ("如果删去现在的第一条，还剩什么能说明最初的问题？" if not word else
                 f"现在把「{word}」遮住，哪一部分解释还站得住？")
    return {"text": f"起初想问　{question}\n甲　{lead}\n乙　{other}\n回看　{probe}",
            "note": "把摘录和我还想核对的事分开了。"}


def fiction(topic, word, lines, rewrite):
    # 由素材决定叙述位置和动作。故事里用到的原句单列题记，避免把新增的想象误作原文。
    image = word or topic
    actor = next((a[0] for line in lines if (a := ACTOR.search(line))), "女孩")
    if topic in {"海岸", "旅途"}:
        vehicle, desk = ("渡船", "栈桥") if topic == "海岸" else ("列车", "站台")
        fragment = (f"很久以后，{desk}拆了。有个孩子从旧砖缝里拣出一张票，"
                    f"慢慢念出背面歪歪扭扭的几个字。「{image}」。"
                    "卖票的人笑了。终于有人记得这个站名了。"
                    if rewrite else
                    f"最后一班{vehicle}开走了。{actor}却还站在{desk}上，拿着一张目的地写着「{image}」的票。"
                    "背后有人小声提醒，反过来拿呀。")
    elif topic in {"天象", "气象", "光影", "时间"}:
        fragment = (f"天花板上有个针眼，旁边铅笔写的「{image}」已经淡了。{actor}踮起脚，才看清底下还有上一任值夜人的名字。"
                    "等交班的时候，天花板上又多了一颗有名字的星星。" if rewrite else
                    f"{actor}值夜的第一天，发现天花板上多了个针眼。有人用铅笔在旁边写了「{image}」。"
                    "夜深了，灯一关，一小点光就落到了手心。")
    elif topic in {"乐声", "声音"}:
        fragment = (f"调音师听完那卷叫「{image}」的旧录音，把耳机递给学生。"
                    "最后三秒是空的。学生听了两遍，跟着哼出了下一小节。" if rewrite else
                    f"录音带的标签上只写着「{image}」。{actor}按下播放键，听到有人清了清嗓子。"
                    "是自己的声音。按暂停已经来不及了。")
    elif topic == "纸上":
        fragment = (f"那本旧书上架时，{actor}夹进去一枚新书签。许多年后，书签折成一把小扇子，"
                    "在最密的一道折痕旁，依稀还能读到两个字，重来。" if rewrite else
                    f"{actor}又把书翻回写着「{image}」的那页。书签上多了一条浅浅的折痕。"
                    "往后翻十页，再倒回来，又多了一条。")
    else:
        fragment = (f"盒盖里面写着「{image}」。修表的人认出了自己的字，想了好久，"
                    "把那张小纸条翻过来，写上了今天。他没有把盒子锁回去。" if rewrite else
                    f"{actor}把「{image}」写在一只空盒子里。要是明天还有人问起带走了什么，"
                    "就让他把耳朵贴在盒子上。可第二天，盒子先一步不见了。")
    epigraph = min(lines, key=lambda s: (theme(s) != topic, bool(reading_path.LINK.search(s)),
                                         len(s))) if rewrite else lines[0]
    return {"text": f"题记　{epigraph}\n{fragment}",
            "note": "试着从后来的一个片刻往回看。" if rewrite else "从摘句另起的虚构片段。"}


def compose(kind, topic, word, question, lines, *, rewrite=False):
    """小型本地创作。原句来自可复核的摘录，想象、疑问和出处各自标明。"""
    if kind == "collection":
        arranged = [*reversed(lines)] if rewrite else lines
        return {"text": "\n".join(arranged), "note": ("把最晚找到的那一句放在开头。"
                if rewrite else "按发现的顺序夹在一起，句子都出自原页。")}
    if kind == "puzzle":
        # 谜底是摘句中的连续字。成品保留查证办法，允许原句有别的合理填法。
        choices = [s for s in lines if SHORT.search(s)]
        line = choices[-1 if rewrite else 0]
        answer = word if word and word in line else SHORT.search(line)[0][:2]
        riddle = line.replace(answer, "□" * len(answer))
        pool = list(dict.fromkeys(c for c in "".join(lines) if "\u3400" <= c <= "\u9fff"))
        pool = [x for x in pool if x not in answer][:5] + list(answer)
        pool.sort(reverse=rewrite)
        return {"text": f"找回原句里的{len(answer)}个字。\n{riddle}\n备选字　{'　'.join(pool)}",
                "note": "用摘句做了道填字谜。原句只是其中一种填法。", "answer": answer}
    if kind == "study":
        return comparison(word, question, lines, rewrite=rewrite)
    return fiction(topic, word, lines, rewrite)
