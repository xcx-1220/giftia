"""R8. All dialogues and new listening items are fictional, with no user or guest material."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

PAIR = ("r7", "r8")
BANK = (
    ("收到提醒", "calm", (
        "我知道啦。",
        "我记得放哪了。",
        "你说的那把钥匙我记得。平时放在门边的小碟子里，今天换成了蓝色的盒子。",
        "好，你说。我把书先合上，这里夹一张小纸条就够了，等会再从这里读起。")),
    ("被你夸了", "shy", (
        "我知道啦。",
        "你怎么全看出来了。",
        "你刚才叫我小画家。还挺好听的，要不，今天就让我多当一会吧。",
        "你这么一夸，我差点把刚才想讲的事忘了。对了，书里还藏了一张给你的画。")),
    ("已经听过几遍", "thoughtful", (
        "我知道啦。",
        "已经说过两遍了。",
        "你又提到那把旧伞了。早上那场小雨，真的有让你担心到现在吗？",
        "等一下。你刚刚说地铁口，我一直想的是车站旁的那家店，这回听明白了。")),
    ("忍不住开心", "bright", (
        "我知道啦。",
        "你也收到票了呀！",
        "快看，那是我们种的第一朵花！说真的，我昨晚还在担心那场雨会把它打坏。",
        "我都准备好跟你一起庆祝了。等等，我是不是听错了，你说的是下个月才开张？")),
    ("有点困了", "quiet", (
        "我知道啦。",
        "念到这里就睡。",
        "小岛的灯一盏接着一盏熄了。最后一条船靠了岸，水面慢慢地平了。",
        "你先别关那盏小灯。我想再看一眼刚才那幅画，等一下就说晚安。")),
    ("还有一点别扭", "firm", (
        "我知道啦。",
        "我有点介意这句。",
        "我还没有说完呢。再让我多说一句，等我讲完你再笑，好不好？",
        "你先别替我选呀。你喜欢的是那张雪景，我想要的那张，画的是一场小雨。")),
    ("顺着你的话", "curious", (
        "还有一扇小门？",
        "你觉得是松子吗？",
        "我能先看看背面吗？如果这张纸是他从本子上撕下来的，那边一定还有字。",
        "你说厨房有一串小铃铛。是风吹过去的时候响，还是谁走进来都会响？")),
    ("安静地听着", "tender", (
        "我听着呢。",
        "今天很难开口吧。",
        "嗯，好。刚才那一段先放着吧，雨天回家的路上，还有什么想说给我听的吗？",
        "我有点明白你舍不得什么了。明天走的时候，要不要把那个空盒子也一起带上？")),
)

# Each selected style is already part of the shared conversation profile. No caller-supplied moods.
CONTEXT = ("记得留一把钥匙在门边呀。", "你认真画画的时候真可爱。", "我再提醒你一次，记得把伞带上。",
           "今天真的抽到两张票啦！", "很晚啦，该睡了。", "对不起，刚才我又替你把结尾说完了。")
ORDINARY = (
    ("calm", "嗯，放这里。"), ("calm", "还有两个。"), ("calm", "我拿右边那把。"),
    ("calm", "差不多了吧。"), ("calm", "我去看下一页。"), ("calm", "桌子下面还有一个。"),
)
PUBLIC = (
    ("calm", "我明白了。"), ("thoughtful", "我明白了。"), ("quiet", "我听着呢。"),
    ("tender", "我听着呢。"), ("bright", "好呀！"), ("shy", "好呀。"),
    ("firm", "等一下。"), ("calm", "你说。"), ("shy", "谢谢你。"), ("tender", "谢谢你。"),
    ("thoughtful", "我听错了。"), ("thoughtful", "是我弄错了。"), ("calm", "好，你说。"),
    ("tender", "你先说。"), ("quiet", "我不念了。"), ("calm", "那我先停下。"),
)
CHALLENGE = (
    ("calm", "汐音，潮汐的汐，声音的音。"),
    ("thoughtful", "苏晴说她还在重庆。"),
    ("bright", "小溪刚从长沙回来！"),
    ("quiet", "从南京到苏州，还得等半个小时。"),
    ("shy", "你刚才写的是汐音的名字吗？"),
    ("tender", "宁宁说，路过上海的时候可以去看她。"),
    ("firm", "杨柳明天不去杭州。"),
    ("curious", "你去过成都的那条老街吗？"),
    ("firm", "我没有答应周五过去。"),
    ("thoughtful", "那件事不是她让你做的。"),
    ("calm", "先别把第二页撕掉。"),
    ("shy", "我没说我不喜欢呀。"),
    ("quiet", "这次先不读结尾。"),
    ("tender", "我不催你，也不替你做决定。"),
    ("bright", "不对，其实我们还有两次机会！"),
    ("firm", "我没有说不想见你。"),
    ("calm", "回来的时间写着22:40。"),
    ("bright", "小船已经走了3.8公里！"),
    ("curious", "出发时间是07:06吗？"),
    ("firm", "要收的是32元，不是23元。"),
    ("shy", "我这页停在第108行了。"),
    ("thoughtful", "20:00到21:30都行。"),
    ("quiet", "夜里的温度是零下三度。"),
    ("tender", "还剩15%就做完了。"),
    ("calm", "银行就在路口的右手边。"),
    ("thoughtful", "我想重新听一遍这段音乐。"),
    ("firm", "别把音量调高，调低一些。"),
    ("bright", "他们俩的爱好都和音乐有关！"),
    ("quiet", "院子里的小树又长高了。"),
    ("curious", "你觉得这辆车的重量是多少？"),
    ("shy", "下次我想跟你一起弹琴。"),
    ("tender", "等车停稳再把行李拿下来。"),
)
PILOT = (
    ("bright", "我又猜错了呀！说真的，我还挺喜欢这个答案的。"),
    ("tender", "哦，我听明白了。那会一定很着急吧。"),
    ("shy", "你说是给我的？我有一点点不敢相信。"),
    ("quiet", "那就到这里吧，书签放在第二行。"),
    ("calm", "那只杯子里还有水，先别倒。"),
    ("curious", "好近呀，你下楼就能看见吗？"),
    ("thoughtful", "我记错了。上次天还没黑，天边挂着晚霞。"),
    ("firm", "这件事不能算在她头上。"),
    ("calm", "先不念了，刚才你说什么？"),
    ("shy", "我好像有点喜欢上那首歌了。"),
    ("firm", "好啦，我听见了。让我自己试一次嘛。"),
    ("thoughtful", "我刚想说那杯茶太烫。等等，茶还没泡呢。"),
    ("quiet", "明天见。出门的时候，我会小心别把你吵醒。"),
    ("curious", "你还想听那只小羊的故事吗？"),
    ("tender", "这会我先听你说，手头的事等下再想。"),
    ("bright", "太好了。我们能一起回去啦！"),
)

# A second set after the opening trials. No tuning uses these rows.
FOLLOWUP = (
    ("tender", "路边那盏灯，你还记得吗？"),
    ("tender", "练琴的时间放到傍晚吧。"),
    ("tender", "老街那家书店离家挺近的。"),
    ("tender", "梨子还热，先把小碗放下来。"),
    ("thoughtful", "云云说，明天再来借那本书。"),
    ("calm", "小满和星星今天都到了。"),
    ("bright", "咦，门上的小鱼转起来了！"),
    ("curious", "乐乐今天还去学游泳吗？"),
    ("calm", "最后一趟车是21:05。"),
    ("firm", "周末不去，也没让她留票。"),
    ("shy", "第33页的落款，我想写汐音。"),
    ("thoughtful", "明天不是14号，是15号。"),
    ("quiet", "放轻一点，里面的小家伙睡着了。"),
    ("bright", "我来念你的名字！等等，我是不是认反了？"),
    ("tender", "这一次听我说，什么都不做也可以。"),
    ("calm", "银行后面那条街，周三有音乐会。"),
    ("curious", "你说她走得快，还是说她走得远？"),
    ("firm", "刚才那一句我不同意。理由我想慢慢讲。"),
    ("thoughtful", "我说反了。红盒子留在车上，蓝盒子送给妹妹。"),
    ("shy", "我还在想你的那句话。其实，挺想再听一遍的。"),
    ("quiet", "这一页的最后一句很短。天亮以前，月亮先回家了。"),
    ("calm", "纸上有个小洞，从这个角度看，刚好能透过一颗星星。"),
    ("bright", "一起去吧！说真的，我从上次就想坐一回那辆小火车了。"),
    ("tender", "我先把手上的书放下。你说的那件事，后来怎么样了？"),
)


def trials():
    return [(mood, text) for _, mood, lines in BANK for text in lines]


def scripts(name):
    if name == "pilot":
        from cadence import PROBE
        return (*PILOT, *PROBE)
    if name == "recheck":
        from cadence import PROBE
        from exchange_session import REPLIES
        return REPLIES[2], CHALLENGE[5], PROBE[16]
    return {"blind": trials(), "ordinary": ORDINARY, "public": PUBLIC, "challenge": CHALLENGE,
            "followup": FOLLOWUP}[name]


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("folder", type=Path)
    cli.add_argument("groups", nargs="+", choices=("pilot", "blind", "ordinary", "public", "challenge",
                                                   "recheck", "followup"))
    cli.add_argument("--only", choices=PAIR)
    args = cli.parse_args()
    from intonation import render
    for group in args.groups:
        for selected in ((args.only,) if args.only else PAIR):
            render(args.root, args.folder/group, selected, scripts(group), pair=PAIR, preserve_attempts=True)
