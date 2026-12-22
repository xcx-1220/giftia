"""Phase 12 synthetic listening panel. Never import or cache a participant's conversation."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

if __package__:
    from .listening_eighth import scripts as previous
else:
    from listening_eighth import scripts as previous

PAIR = ("r8", "r9")

# The pilot may be used to choose inference settings. Do not add the remaining scripts to the bank.
PILOT = (
    ("tender", "路上小心，雨还没停呢。"),
    ("quiet", "凉了就不好喝了。"),
    ("quiet", "嗯。其实我想把那张车票留着。还有一件事，你看背面的字。"),
    ("shy", "没怎么啦。只是你看过来的时候，我有点不好意思。"),
    ("bright", "哈哈，怎么又翻到这一页了！"),
    ("calm", "你瞧，就在第一行。"),
    ("calm", "我看看，你选的那张还在吗？"),
    ("curious", "那个词，念起来是不是有点像船名？"),
    ("firm", "不是今天，我是说明天下午。"),
    ("thoughtful", "嗯。让我想想。她说的不是昨天那一班。"),
    ("tender", "奶奶说，等过了桥再把伞收起来。"),
    ("tender", "落在长椅上的，是一本小画册。"),
    ("shy", "名字那栏，我能跟你写在一起吗？"),
    ("quiet", "楼下好像有人在唱歌。"),
    ("thoughtful", "年年都开到这个时候吗？"),
    ("curious", "吕老师也会来吗？"),
)

# Exactly the same words. Existing expression labels supply the only context reaching the worker.
CONTEXT = (
    ("猜错", "thoughtful", "你刚才猜是雨声，其实是豆子滚下来了。"),
    ("听懂", "calm", "两张半票合在一起，好朋友就能进去了。"),
    ("被逗", "bright", "那个小怪物是我画的，头顶上还藏了一只小一点的。"),
    ("小小失望", "quiet", "今年最后一场露天电影也取消了。"),
    ("被看穿", "shy", "我认出来了，你把我的名字藏进诗里了。"),
    ("释然", "tender", "她还记得那件事，只是一直没好意思开口。"),
)
ANSWER = "原来是这样啊。"

# Same material for the fixed, live and connected variants. Include a continuation after the pause.
HANDOFF = "嗯。我想想。那天我们到家的时候，风已经停了。"
STYLES = ("calm", "quiet", "shy", "tender")

# Previously unseen short replies. These deliberately include plain ones with no dramatic turn.
FRESH = (
    ("tender", "来得正好。"), ("quiet", "留一块给我。"), ("shy", "你也记得呀。"),
    ("calm", "我来开门。"), ("bright", "猜中了！"), ("calm", "那就后天。"),
    ("thoughtful", "好像是左手。"), ("firm", "不换，就这张。"), ("quiet", "猫睡着啦。"),
    ("curious", "你也看见了？"), ("shy", "还挺可爱的。"), ("calm", "放进去了。"),
    ("tender", "牛奶有点烫。"), ("quiet", "那就晚安啦。"), ("bright", "两张都在！"),
    ("calm", "我看反了。"), ("curious", "嗯，哪一站？"), ("thoughtful", "名字不太对。"),
    ("firm", "我还没选呢。"), ("shy", "那我念给你听。"), ("tender", "能听清啦。"),
    ("quiet", "慢一点也行。"), ("bright", "还有半个！"), ("calm", "行，我等你。"),
)
NEW_DIALOGUE = (
    ("thoughtful", "是你室友啊。我刚才把你们俩弄反了。"),
    ("quiet", "嗯。先不念了。你说的那一段，我想再看一眼。"),
    ("firm", "我说的是小吕，不是小刘。"),
    ("tender", "莉莉下周二回来，周一到的是她姐姐。"),
    ("bright", "两条鱼都游过来了！诶，你看，还有一条小的。"),
    ("calm", "门牌是320号。你上次说的230号，在另一条街。"),
    ("shy", "我想留一盏。等一下，我说的是纸灯，不是走廊那盏灯。"),
    ("curious", "你说的是那行小字，还是山下那家银行？"),
    ("firm", "我不想替她答应。这次得听她自己怎么说。"),
    ("thoughtful", "她说的是还书。我听成她还想再借一本了。"),
    ("tender", "嗯。我在听。你慢慢说，那件事是从什么时候开始的？"),
    ("calm", "你看，左边那页的最后一行，刚好和右边那句连起来了。"),
    ("quiet", "最后这句我想再念一遍。月光落在水里，灯就一盏盏睡了。"),
    ("shy", "那张我没有扔。只是放到书里了，翻到十二页看看。"),
    ("bright", "我找到了！原来从窗边看出去，那座小塔就在树后面。"),
    ("curious", "你们约的是18:30吗？我记得上次好像还要晚一点。"),
)

# Locked after the first short-form run. Never used to choose the acoustic update, voice bank or retries.
CONFIRMATION = (
    ("quiet", "明天再拆吧。"), ("quiet", "那我关灯啦。"), ("quiet", "落雨了。"), ("quiet", "小猫回来了。"),
    ("tender", "来，坐近点。"), ("tender", "留半碗给你。"), ("tender", "那杯有点满。"), ("tender", "冷不冷呀？"),
    ("shy", "真要听呀？"), ("shy", "我来试试吧。"), ("shy", "先别看嘛。"), ("shy", "我有点紧张。"),
    ("calm", "放在抽屉里。"), ("calm", "我先下去。"), ("calm", "那就周六。"), ("calm", "还有两站。"),
    ("bright", "轮到你了！"), ("bright", "都开花了！"), ("bright", "猜猜看！"), ("bright", "是第一名！"),
    ("thoughtful", "哪里不对。"), ("thoughtful", "原来在这儿。"), ("thoughtful", "等我想一下。"), ("thoughtful", "我看漏了。"),
    ("curious", "是哪一家？"), ("curious", "还有一页吗？"), ("curious", "我能听听吗？"), ("curious", "你会游泳呀？"),
    ("firm", "我要讲完。"), ("firm", "不是那天。"), ("firm", "这次我来选。"), ("firm", "我不想去了。"),
)
UNSEEN = (
    ("quiet", "屋里慢慢静下来了。我想把这句留到明早再读。"),
    ("tender", "老街那头还有一盏路灯。拐过弯，就是小时候买糖的地方。"),
    ("curious", "小周说的是银行旁边吗？我记得那边还有个小广场。"),
    ("calm", "她去图书馆还书了。要我帮你看一眼封面吗？"),
    ("shy", "我把你的名字写小了一点。别笑，旁边还要画只小熊。"),
    ("bright", "快来！窗台上那两盆花，今天居然一起开了。"),
    ("firm", "我不太喜欢这个结尾。明明可以自己走，为什么要一直等呢？"),
    ("thoughtful", "我听岔了。你说星期三回来，星期四才去看望她。"),
    ("quiet", "嗯。我听清了。你刚才说到搬家的事，后来呢？"),
    ("shy", "书签的背面有一行字。其实，我是写给你的。"),
    ("curious", "小林的林，是树林的林吗？"),
    ("calm", "票上印的是第107排。别看错了，不是170排。"),
    ("tender", "练习的时候也会紧张呀。你要再试一次，我就帮你听。"),
    ("thoughtful", "那条新闻是周日发的，不是周六。刚才是我看错日期了。"),
    ("bright", "听见了吗？门外那只小鸟，刚学会了另外一种叫声！"),
    ("firm", "我想先说清楚。她答应的是看一眼，没说要替你做。"),
)

GROUPS = ("pilot", "blind", "ordinary", "challenge", "followup", "public", "context", "fresh", "dialogue",
          "joins", "confirmation", "unseen")


def scripts(name):
    if name == "context":
        return [(mood, ANSWER) for _, mood, _ in CONTEXT]
    if name == "joins":
        return [(mood, HANDOFF) for mood in STYLES]
    new = {"pilot": PILOT, "fresh": FRESH, "dialogue": NEW_DIALOGUE,
           "confirmation": CONFIRMATION, "unseen": UNSEEN}
    return new[name] if name in new else previous(name)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("groups", nargs="+", choices=GROUPS)
    cli.add_argument("--only", choices=PAIR)
    args = cli.parse_args()
    from intonation import render
    for group in args.groups:
        for selected in ((args.only,) if args.only else PAIR):
            print(group, selected, flush=True)
            render(args.root, args.folder/group, selected, scripts(group), pair=PAIR, preserve_attempts=True)
