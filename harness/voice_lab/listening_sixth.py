"""Unseen R6 listening scripts. Keep the paired comparisons separate from development and speed checks."""
from __future__ import annotations

import re

BANK = (
    ("随口一说", "calm", (
        "我还留着半个梨。",
        "把那个小盘子递给我吧。",
        "水已经烧开了。茶叶在左边那个白罐子里，旁边的蓝罐子，装的是昨天剩下的糖。",
        "我给那把伞换了根带子。原来那根太短，每回收起来都要绕很久，今天一下就扣上了。")),
    ("有点害羞", "shy", (
        "我也想坐你旁边呀。",
        "这样会不会太明显了？",
        "我还有句话想说。你刚刚转身的时候，我在后面挥了好久的手，虽然知道你根本看不见。",
        "要不……先把信还给我？刚想起来，最下面那行字，我好像忘了用纸挡住。")),
    ("好奇", "curious", (
        "谁把窗户推开了？",
        "那只纸鹤还能飞吗？",
        "你有没有注意到，街角的花店换了块招牌？我每次经过那儿，都想知道上面那朵花叫什么。",
        "要是把这句话倒过来念，会怎么样？我试了一次，念到中间的时候，差点把自己绕进去。")),
    ("开心", "bright", (
        "我抢到最后一张啦！",
        "可算把你逗笑了。",
        "终于轮到我发球了！你先往旁边挪一点，上次那颗球飞到哪儿了，我到现在都没想明白。",
        "枕头底下还有一块！看样子，这只小松鼠真打算把家里的每个角落都塞满栗子。")),
    ("安慰", "tender", (
        "你可以靠着我歇会儿。",
        "已经过了最难的地方啦。",
        "先在这里坐一下吧。你要是想说话，我就在旁边听，不想说的话，我们看看路过的车。",
        "那张纸皱了一点，没关系呀。我倒是很喜欢右下角那个小太阳，看着就觉得暖和。")),
    ("夜里轻声", "quiet", (
        "我把声音放低些。",
        "最后一盏灯也灭了。",
        "小家伙睡得真熟。我刚才把毯子拉上去，它连眼睛都没睁开，只动了动耳朵。",
        "再往下读两句吧。船慢慢靠近岸边，水草擦过船底，发出很轻很轻的声音。")),
    ("有自己的意见", "firm", (
        "我还是想留下这张。",
        "我想先听她说完。",
        "那个问题我刚才答错了。你问的是她什么时候回来，我却一直在说她为什么要走。",
        "我不太喜欢这个安排。要是只剩下十分钟，我想坐下来喝杯茶，别再赶下一班车了。")),
    ("时间与名字", "thoughtful", (
        "汐音刚读完第九页。",
        "约的是下午四点半。",
        "汐音又核对了一次。那张纸上写的是星期三早上九点，不是星期二，也不是晚上。",
        "第一趟车已经开走了。下一趟要等到十点十五分，算一算，我们还有二十分钟。")),
)

LONG = (
    ("quiet", "慢慢来。小镇的钟停在半夜两点。修钟的人把梯子靠在墙边，爬上去一看，里面住着一窝刚出生的小鸟。"
              "他把工具又收回盒子里，轻手轻脚地下了楼。到了早上，有人问他，钟什么时候才能走？"
              "他看了一眼屋檐，说，等它们学会飞吧。"),
    ("shy", "我想给你看样东西。那天你说，海边的风吹起来，像有人在翻一本很厚的书。"
            "我回去以后，就试着把那句话画了下来。前几张画得都不太像，最后这张，我有点喜欢。"
            "等一下，你先别翻到背面，我还没想好要不要把那行字也给你看。"),
    ("bright", "你回来啦！今天我发现了一条近路。沿着小河一直走，过了第二座桥，就能看见一棵特别大的树。"
               "树底下有家小店，门口趴着一只猫。它听见袋子响，马上就跑过来了。"
               "至于这条路到底近了多少，我还真没算过，光顾着跟猫玩了。"),
    ("tender", "辛苦了。先坐一坐吧，鞋子放在门边就行。你看，阳台上那盆花又长出一片新叶子。"
               "之前好几天都没动静，我还以为它撑不过这个冬天。"
               "刚刚浇水的时候，才发现那片叶子一直藏在后面。等你想看了，我再把花盆转过来。"),
)


def trials():
    from synthesize import examples, SCRIPT, FOURTH, FIFTH, SIXTH
    from study import DEV
    from listening import trials as fourth
    from listening_fifth import trials as fifth, LONG as extended
    from name_check import NAMES

    def keys(items):
        return {re.sub(r"\W", "", line) for _, line in items}

    rows = [(mood, line) for _, mood, group in BANK for line in group]
    known = keys([*examples(SCRIPT), *examples(FOURTH), *examples(FIFTH), *examples(SIXTH),
                  *DEV, *NAMES, *fourth(), *fifth(pilot=True), *fifth(), *extended])
    new = keys([*rows, *LONG])
    if len(rows) != 32 or len(new) != 36 or new & known:
        raise ValueError("Evaluation scripts must be new")
    return rows
