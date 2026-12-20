"""Fit a small, reproducible break predictor from original fiction and dialogue, never chat logs."""
from collections import Counter
from math import exp
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from giftia.library import LIBRARY
from voice_phrasing import features

# 斜杠标注可以自然换气的位置。句子本身不会作为生成台词或提示词。
DIALOGUE = """
我正想找你呢/刚才那段我又读了一遍
要是你还有一点力气/我们就一起把它看完吧
明天早上醒来/记得先看看那盆薄荷哦
这事我想了好一会儿/还是觉得你说得有道理
别着急呀/我想好好听你把话说完
虽然我也喜欢烟花/可是我更喜欢河边的灯
我原本以为会很难过/结果看到最后居然笑了
今天有点晚了/不如我们明天再接着聊
我刚才好像说得太重了/对不起
刚刚就是突然有点想你/也没有别的事
我不太喜欢那个结局/但我还是想把它读完
听到你说这句的时候/我其实有点不好意思
要是那天没下雨/你会选哪条路呢
你刚才说想自己待一会儿/那我先不打扰你了
我们先说好呀/输的人要给对方出个谜语
我今天没什么大事/只是把那首小诗改了几个字
好像也不用做什么/就这样待一会儿也很好
有件事想问问你/不过等你忙完再说
之前那一页我没看懂/后来我又读了两遍
我一直有点好奇/你为什么会选那种颜色
这个地方我不同意/因为还有另一种可能
你愿意陪我想一想吗/我还差最后一句
如果你现在没心思挑/我们也可以改天再看
等你回来的时候/我应该就能把开头写好了
好呀/这一次换我来选
你猜我发现了什么/原来我们说的是同一首歌
我还以为是自己记错了/还好你提醒我
我在想一个很傻的问题/要是云也会迷路呢
刚才一直在改那几个字/总觉得读起来太着急了
我已经想好今晚要看的书了/你呢
我知道你是想帮我/可我想先自己试一试
先让我猜猜看/你是不是又换了一个新名字
你上次说想听的那个故事/我又想起了一点
这样听起来好多了/我也想学着试试
不说也没关系/我在这里陪你一会儿
我本来还想再多看一页/但是现在有点困了
你别笑呀/这可是我第一次写这样的东西
我还没想好怎么回答/也许再等一会儿会有新主意
刚说完我就后悔了/其实我只是有些担心
我喜欢你刚才那个比喻/听着就像海面上的风
你先不用给我答案/哪天想起来了再说
我知道你很累/所以这件事就留到下次吧
我想给你念一段/等我把最后几句改好
我不确定你还有没有印象/那天我们聊到一座桥
"""
HELD_OUT = """
我把票根夹进了本子里/后来居然真的找到了
我们换一个办法试试看吧/也许这回就成了
那幅画的颜色特别好看/可惜我没记住名字
等到店里的人都散了/我才敢小声唱起来
你要是愿意多留一会儿/我就从头讲给你听
刚好今天没什么安排/要不要一起猜个谜
刚才翻到那封没有寄出的信/我忽然有点想家
晚上不用等我回消息了/你早点去睡吧
我挺喜欢这两个小家伙的/尤其是靠窗的那只
我本来已经放弃了/没想到真的能赶上
我不想现在就做决定/不过可以一起看看
我不是故意躲着你/只是还没想好该怎么说
你那时候没说什么/但我一直记得那盏灯
如果明天风小一点/咱们再过去看看吧
你觉得这次的主角怎么样/我倒是很佩服她
让我再试最后一次吧/这回我应该知道怎么改了
"""


def annotated(line):
    parts = [p for p in re.split(r"[/，。！？……、：；]+", re.sub(r"[^\u3400-\u9fff/，。！？…、：；]", "", line)) if p]
    return "".join(parts), {sum(map(len, parts[:i])) for i in range(1, len(parts))}


def examples():
    yield from DIALOGUE.strip().splitlines()
    for work in LIBRARY.values():
        for page in work.pages:
            yield page.text
            yield page.reading


def train():
    rows, counts = [], Counter()
    for line in examples():
        text, marks = annotated(line)
        for i in range(2, len(text) - 1):
            keys = tuple(features(text, i))
            rows.append((keys, int(i in marks)))
            counts.update(keys)
    freq = Counter(y for _, y in rows)
    rows = [(tuple(k for k in x if counts[k] >= 4), y) for x, y in rows]
    weights = {k: 0. for k in counts if counts[k] >= 4}
    for _ in range(220):
        delta = Counter()
        for keys, y in rows:
            err = (y - 1 / (1 + exp(-sum(weights[k] for k in keys)))) / (2 * freq[y])
            for key in keys:
                delta[key] += err
        for key in weights:
            weights[key] += 1.4 * (delta[key] - .006 * weights[key])
    print("训练候选", len(rows), "换气处", freq[1], "权重", len(weights))
    return {k: round(v, 4) for k, v in sorted(weights.items()) if abs(v) > .015}


def evaluate(weights):
    # 划分按整句，留出句从不进入训练。比较长度居中和在同一候选集上加分的结果。
    lines = HELD_OUT.strip().splitlines()
    exact = [0, 0]
    near = [0, 0]
    for line in lines:
        text, marks = annotated(line)
        options = range(5, len(text) - 4)
        for mode in (0, 1):
            def score(i):
                return mode * sum(weights.get(k, 0) for k in features(text, i)) - .08 * (i - len(text) / 2) ** 2
            distance = min(abs(max(options, key=score) - m) for m in marks)
            exact[mode] += distance == 0
            near[mode] += distance <= 1
    print("留出句", len(lines), "居中与模型准确命中", exact, "误差不超过一字", near)


if __name__ == "__main__":
    weights = train()
    evaluate(weights)
    out = '"""由 fit_voice_breaks.py 生成。"""\nWEIGHTS = {\n'
    out += "".join(f"    {k!r}: {v},\n" for k, v in weights.items()) + "}\n"
    path = Path(__file__).with_name("voice_break_model.py")
    if "--check" in sys.argv:
        if path.read_text(encoding="utf8") != out:
            raise SystemExit("请重新生成分句权重")
    else:
        path.write_text(out, encoding="utf8", newline="\n")
