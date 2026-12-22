"""训练和初轮改写结束后另写的陌生故事。对比是否完整保留原话及能否只去掉冗余尾句。"""

from __future__ import annotations

from collections import Counter
from datetime import timedelta
import sys

from twelfth_talk import DEST, freeze, line


# 话题、上文、她刚才的回应、搭档接下来的话、完整开头、仍有用的后文、多加的结论或追问。
# 配对检查删减风险。“保留”的后一句包括问题、反例、具体想象、比较和纠正。
STORIES = """conveyor|机场真大。|你找到出口没？|行李带上转来一把吉他。|多绕两圈，像在巡演。|琴盒上还挂着登机牌吗？|然后发生了什么呢？
snail|我在等水烧开。|嗯嗯。|窗台上有只蜗牛正沿着玻璃爬。|我肯定会忍不住替它数格子。|等水开了再看它爬到哪儿了。|你平时也是这么善于观察的吗？
barcode|买饮料的时候出了个小插曲。|怎么啦？|收银员扫了四次才扫出价钱。|这瓶汽水脾气挺倔。|瓶身是不是起了一层水汽呀？|这让你的心情产生了什么变化呢？
fans|我刚路过球场。|还热闹吗？|最后一排大叔们在织毛线。|看球的时候手也没闲着。|我光顾着看比分大概就织错了。|这么特别的瞬间，背后有什么故事吗？
scooter|下课啦。|回家路上慢点。|我看见有人用滑板车遛乌龟。|这就有点难想象了。|到底是谁在车上呀？|还有没有别的见闻可以分享给我？
parcel|我把门打开了。|门口有什么？|刚送来的箱子比里面的东西大好多。|拆到最后还挺像套娃的。|只收到了一枚螺丝的话，那就太夸张了。|这种反差让你有什么感想呢？
lift|我等电梯。|我也在呢。|电梯里挂了串塑料葡萄。|原来电梯也搭了个葡萄架。|它跟着电梯晃不晃？|我想你大概是个特别浪漫的人吧。
eraser|同桌还给我一样东西。|隔了很久吗？|那块橡皮只剩一个角了。|还回来一个角也算信守约定。|虽然我会想把它留着当印章。|看来你们之间一定有着很深厚的情谊。
mail|大门口那个邮箱还在。|颜色有变吗？|这周邮差在上面贴了张小熊贴纸。|给信找了个门卫。|是趴着睡觉的那种小熊吗？|你会怎么解读这件小事？
pot|排队的人终于少了点。|等着买什么？|门口有人现场做糖人，捏了条龙。|我光顾着看就舍不得吃了。|龙须会不会特别容易断？|这给了你怎样的启发呢？
pool|去游泳池绕了一圈。|嗯。|浅水那边有个游泳圈卡在扶手上了。|太大一个手镯了。|不过挡着人上来就有点麻烦。|下次你还愿意分享这种有趣的小事吗？
stencil|我去画室了。|今天玩什么？|外套上多了个彩色手印。|比签名还显眼。|是你自己的手印吗？|这恰好体现了你活泼的性格。
shoehorn|老屋翻出了件东西。|是什么呀？|鞋拔子后头刻着我爷爷的名字。|这件东西跟着他挺久了吧。|光想一想那个刻字我就有点好奇。|这份情感一定会陪伴你一生。
bank|街上好晒。|走树荫底下嘛。|刚才银行门口的石狮子戴了副墨镜。|怪不得一点也不眯眼。|左边那只还是右边那只？|你觉得这件事有什么特别的含义吗？
rind|晚饭后我在剥橙子。|酸不酸？|我剥出了一整条螺旋形的皮。|挂起来有点像小吊灯。|下一次你觉得还能剥得这么长吗？|你想继续讲讲当时的感受吗？
faucet|跑完步回来。|嗯，我听着。|操场旁边的水龙头装得好低。|得把腰弯成个问号吧。|说不定是专门给小孩装的。|这说明你对身边环境有着敏锐的洞察力。
drain|雨刚停。|窗户开了吗？|落水管里还有水滴一颗一颗掉出来。|像在给这场雨慢慢收尾。|我可能会等最后一滴，有点傻。|这样的画面是不是勾起了你内心的某些回忆呢？
curry|我今天去食堂了。|味道怎么样？|咖喱饭的米被压成了一座小山。|我会从山脚开一条隧道。|你觉得勺子该从哪边挖？|那你愿意告诉我更多吗？
audio|在整理桌子。|翻到什么了？|耳机线绕着杯把打了个结。|真会挑地方安家。|是耳机先穿过去的，还是插头呀？|从这件小事就能看出你是个细腻的人。
reel|放映厅散场了。|刚出来呀。|最后一排还有人在等片尾。|我也会想再坐一会儿。|有些电影确实会留个彩蛋。|你对此有何感触？"""


def run(source):
    temporary, record = freeze(source)
    from giftia import phrasing
    from giftia.rapport import SPLIT

    if source == "twelve":
        from giftia.ordinary import keep_prefix
    counts = Counter()
    data = STORIES.splitlines()
    assert len(data) == len({r.split("|")[0] for r in data}) == 20
    with (DEST / ("unseen_" + source + ".jsonl")).open("w", encoding="utf8", newline="\n") as out:
        for story in data:
            name, a, b, c, head, keep, tail = story.split("|")
            triple = a, b, c
            for target, extra in (("keep", keep), ("cut", tail)):
                original = head + extra
                preferred = original if target == "keep" else head
                parts = SPLIT.split(original)
                if source == "eleven":
                    isolated = phrasing.trim("plain", triple, parts)
                else:
                    isolated = keep_prefix(triple, parts)
                with temporary() as r:
                    r.say(a, b)
                    r.now += timedelta(seconds=15)
                    r.say(c, original)
                    h = r.service.hub
                    row = dict(
                        story=name,
                        before=[a, b],
                        text=c,
                        target=target,
                        raw=original,
                        preferred=preferred,
                        isolated=isolated or original,
                        reply=h.last_reply_text,
                        **record(h),
                    )
                    for field in ("isolated", "reply"):
                        counts[(field, target, row[field] == preferred)] += 1
                    line(out, row)
    print(source, sorted(counts.items()))


if __name__ == "__main__":
    if sys.argv[1:] not in (["eleven"], ["twelve"]):
        raise SystemExit("单独进程对比 eleven 或 twelve")
    run(sys.argv[1])
