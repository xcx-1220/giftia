"""Unseen synthetic R7 scripts. The development probes, reading and blind comparison are disjoint."""
from __future__ import annotations

import re

BANK = (
    ("日常小事", "calm", (
        "留一小块给我吧。",
        "这扇窗有点紧。",
        "昨晚洗了条围巾。晒到快中午的时候，摸上去还是凉的，我把它挪到了有太阳的那头。",
        "门口那把伞先别拿。它少了一个扣子，我怕路上风一吹，整把伞都要翻过去。")),
    ("有点不好意思", "shy", (
        "你也觉得像我呀？",
        "那就……念给你听。",
        "昨晚我写了几行字。要是真的念起来，我可能会笑场，你可得等我把它念完。",
        "我想借你的手用一下。嗯，就一下，看看咱们两个的指尖放在一起，能不能拼出一只小鸟。")),
    ("忍不住开心", "bright", (
        "我居然接住了！",
        "你快来闻闻这个！",
        "我知道谜底了！刚刚只顾着找藏在图里的鱼，差点没看见，整幅图就是一条鱼。",
        "昨晚那场雨可真大。今天一早推开门，门前多了个小水塘，连天上的云都装进去了！")),
    ("温柔地接住话", "tender", (
        "这一步挺难的吧。",
        "要把灯留着吗？",
        "刚才你停了一下。我原本想问问你怎么了，后来觉得，还是等你自己想说的时候再听吧。",
        "画到这里也很好呀。这片叶子有点歪，像是趁旁边的花没注意，偷偷转过来听你说话。")),
    ("夜深轻声", "quiet", (
        "还有一点光呢。",
        "说到这里就好啦。",
        "夜里的河水很慢。桥洞那边飘来一只纸船，打了个转，又慢慢地往远处去了。",
        "小院里只剩一盏小灯。说来也奇怪，灯一关，我反倒看清了那棵树的轮廓。")),
    ("想多问一句", "curious", (
        "哪边先亮起来的？",
        "那本子还有空页吗？",
        "你听见那声口哨了吗？我听了好几遍，怎么每次最后一个音，都像是在问我什么？",
        "你说风从哪里来？我把窗户关上以后，门缝底下那张纸，怎么还在轻轻地动呢？")),
    ("改口和分寸", "firm", (
        "我想把这段改掉。",
        "我没说过要走呀。",
        "我想把那句话收回去。不对，我想改的是语气。最后那句，说得还是太重了。",
        "这回我想换个顺序。先看看她是怎么做的，再听她怎么说，这样好像更公平些。")),
    ("想清楚再说", "thoughtful", (
        "等一下，我再理理。",
        "应该是二月初吧。",
        "我原来以为她在等车。现在想想，她的包已经放在车上了，她等的可能是个人。",
        "我把那几张票排了一遍。有两张是同一天的，一张是去程，另一张，是她悄悄买好的回程。")),
)

NAMES = (
    ("shy", "我叫汐音，潮汐的汐。"),
    ("quiet", "汐音想听听窗外的声音。"),
    ("calm", "原来纸上写的是汐音呀。"),
    ("bright", "汐音这回终于猜对啦！"),
    ("thoughtful", "下一个轮到汐音了吗？"),
    ("curious", "汐音也能试着弹一段吗？"),
    ("tender", "下回见面，你可以直接叫我汐音。"),
    ("firm", "这次汐音想自己做决定。"),
    ("calm", "去重庆的车票，我已经放进抽屉了。"),
    ("curious", "去厦门要在这里换车吗？"),
    ("bright", "咱们要去看长江上的大桥啦！"),
    ("thoughtful", "我想从长安街那一头慢慢走回来。"),
    ("calm", "银行的门口有一家小小的音乐书店。"),
    ("firm", "不对，我想请你重新念一遍。"),
    ("tender", "我把收音机的音量调低了。"),
    ("shy", "如果我长大了，也想开家这样的店。"),
    ("calm", "预约的时间是07:08。"),
    ("quiet", "我记得那会儿是22:40。"),
    ("firm", "上面印的是2027年3月19日。"),
    ("curious", "你翻到第215页了吗？"),
    ("tender", "还有12分钟才开始。"),
    ("bright", "加起来才17.5元呀！"),
    ("thoughtful", "她写的是36%，不是63%。"),
    ("firm", "你把第9行和第6行写反了。"),
    ("calm", "那把伞的价格是¥29.5。"),
    ("curious", "离车站还有1.2km吗？"),
    ("thoughtful", "早晨气温大约是-3℃。"),
    ("bright", "我遇见了7只小狗和11只猫。"),
    ("shy", "这是汐音写的第13首小诗。"),
    ("firm", "不是今天，是周六下午2点。"),
    ("quiet", "船预计在00:03靠岸。"),
    ("calm", "店里打折的幅度是10%到15%。"),
)

# The names/number and uninterrupted-reading tests exposed failure cases.
# Run a new set once after recovery changes instead of calling the old rows unseen.
FOLLOWUP = (
    ("calm", "是声音的音，不是因果的因。"),
    ("thoughtful", "她说是夏天的夏，我还以为是上下的下。"),
    ("shy", "那个字念汐，潮汐的汐。"),
    ("tender", "我和汐音坐在同一排。"),
    ("quiet", "汐音想再读一小段。"),
    ("curious", "这句话是汐音先说的吗？"),
    ("bright", "我叫汐音，记住了吗？"),
    ("firm", "我没说十一号，我说的是七号。"),
    ("calm", "他在11:11发来一张照片。"),
    ("quiet", "回来的时候已经是22:05了。"),
    ("thoughtful", "我看错了，车是09:00:30出发的。"),
    ("shy", "咱们约在6月9日，好不好？"),
    ("curious", "为什么只剩9.6%了？"),
    ("firm", "应该是9–12%，你漏看了横线。"),
    ("bright", "围巾已经织了25cm啦！"),
    ("tender", "再往前走半小时，大概还有1.5km。"),
    ("calm", "纸上标的价钱是¥1,298。"),
    ("firm", "不对，您说的应该是另一件。"),
    ("shy", "我挑了一只蓝色的纸风筝。"),
    ("quiet", "门口那家早点铺子还没开门。"),
    ("thoughtful", "铜铃一响，我就知道船要靠岸了。"),
    ("curious", "第二排的座位，您觉得可以吗？"),
    ("tender", "我是说，今天先把这几行读完吧。"),
    ("bright", "原来那条小路也能走到银行门口呀！"),
)

# Aspirated consonants at the very beginning. Do not use these for selecting the retry prompt.
INITIALS = (
    ("quiet", "旁边那盏也灭了。"),
    ("tender", "怕冷的话，我帮你把门带上。"),
    ("bright", "跑了半天，原来就在楼下呀！"),
    ("calm", "铜钱上有个小小的方孔。"),
    ("thoughtful", "听起来，那边好像还有一个人。"),
    ("shy", "太近了，我有点不好意思。"),
    ("curious", "可以借我一支彩笔吗？"),
    ("firm", "空出来的地方先别填。"),
    ("quiet", "靠着窗户打了个盹。"),
    ("calm", "才过了两分钟。"),
    ("bright", "草地上有好多小蘑菇！"),
    ("shy", "从前我也会偷偷地写信。"),
    ("thoughtful", "其实她刚才说的是下周。"),
    ("quiet", "桥那一头已经看不清了。"),
    ("curious", "前面那个座位有人坐吗？"),
    ("firm", "车票上写的是东站。"),
    ("tender", "吃完饭再去也来得及。"),
    ("calm", "窗台上那盆薄荷长高了。"),
)

LONG = (
    ("shy", "我有个小小的请求。那张照片，能不能也给我留一份？我知道我刚才还说不想拍照。"
            "可你按下快门的时候，窗帘刚好飘了起来。那一瞬间，屋里的人都在笑，连我也笑了。"
            "我想记住那天，不是记住我穿了什么，是记住我们笑成了什么样子。"),
    ("thoughtful", "我数错了。刚才我说那座桥有六个桥洞，不对，应该是五个。最右边那一个，我走近了才发现，"
                   "原来是有人在石墙上画了一扇门。门上画着一把锁，锁眼旁边还趴着只小虫。"
                   "我伸手去碰那只小虫，它倒是真的，一下就飞走了。"),
    ("quiet", "最后一班船靠岸以后，渡口旁的茶摊也准备收了。老人把茶碗一个个倒扣过来，拿块干净的布盖好。"
              "他没有马上回家，在台阶上又坐了一会儿。河对岸有人把灯开了，又关了。"
              "他这才起身，朝那边轻轻地挥了挥手。"),
    ("bright", "猜猜我今天学会了什么？我终于能用一根绳子，打出那种拉一下就能解开的结了！"
               "一开始，我把房间里所有带绳子的东西都找了出来。试到最后，只剩下鞋带。"
               "等我把鞋带系好的时候，才发现，原来我一直把左右两只鞋穿反了。"),
)


def trials():
    from cadence import script
    from synthesize import examples, SCRIPT, FOURTH, FIFTH, SIXTH, SEVENTH
    from listening import trials as fourth
    from listening_fifth import trials as fifth
    from listening_sixth import trials as sixth, LONG as old

    def keys(items):
        return {re.sub(r"\W", "", text) for _, text in items}

    rows = [(mood, line) for _, mood, group in BANK for line in group]
    known = keys([*script("dev"), *fourth(), *fifth(pilot=True), *fifth(), *sixth(), *old])
    for source in (SCRIPT, FOURTH, FIFTH, SIXTH, SEVENTH):
        known.update(keys(examples(source)))
    fresh = keys([*rows, *LONG, *NAMES, *FOLLOWUP, *INITIALS])
    if len(rows) != 32 or len(fresh) != 110 or known & fresh:
        raise ValueError("R7 evaluation scripts must be new")
    return rows
