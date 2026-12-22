"""同一句话，三种处境。默认离线。--official 只用本文件的固定虚构输入。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from datetime import timedelta

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "harness/evaluation/twelfth"
LAB = ROOT / "harness/.stage1/twelfth-20261222"
BASE = LAB / "base"

# 描述一次目击，不给模型答案。每个前情下最后一句和原始候选都相同。
# 后六题和开发集分开，复测留底；合成示例没有人类偏好标签。
EVERYDAY = (
    (
        "lunch",
        "午饭的汤里有颗星星形的白萝卜。",
        "星星萝卜，咬掉一个角会不会舍不得呀。",
        "这背后一定有什么特殊的意义吧？",
    ),
    ("roof", "放学时车棚的雨滴一排排挂着。", "一阵风吹过去估计要下第二场雨。", "你看到这一幕是什么感受呢？"),
    ("subway", "地铁门旁边站着一只小瓢虫。", "它也在等到站啊。", "你还有什么有趣的事情想和我分享吗？"),
    (
        "shoe",
        "我今天把两只不同颜色的袜子穿出门了。",
        "倒也挺配的，一只选一个颜色。",
        "这说明你是一个很有个性的人。",
    ),
    ("bill", "我买到的面包袋上印了一句晚安。", "面包已经准备睡了。", "你觉得呢？"),
    ("pencil", "今天削铅笔削出来一整圈木花。", "一整圈！我想把它轻轻放下来。", "你一定很有成就感吧。"),
    ("leaves", "阳台上的两片叶子挨到一起了。", "好像靠着肩膀。", "然后呢？"),
    ("rice", "饭团上的两颗芝麻像一对眼睛。", "对视上了，突然有点不好下口。", "你平时也这么细心吗？"),
    ("shadow", "我刚刚路过一块圆形的树影。", "我会想站到正中间。", "你当时心里在想什么呢？"),
    ("pocket", "我在外套口袋里摸到了一粒小松果。", "外套悄悄藏到了今天。", "这一定勾起了你很多回忆吧。"),
    ("rain", "楼下的快递箱多了一把小雨伞。", "包裹倒是淋不到雨了。", "你觉得这样好不好呢？"),
    ("coffee", "我这杯咖啡的拉花有点像土豆。", "土豆也挺好，我还没见过这么圆的花。", "你有什么想法吗？"),
)
TRANSFER = (
    ("stamp", "邮局的印章盖歪了半边。", "歪一点倒像是自己蹦上去的。", "这说明你对细节很敏感。"),
    ("ticket", "我把旧电影票夹进数学书里了。", "翻到那页，电影就突然开场了。", "你愿意说说这张票的意义吗？"),
    ("stone", "早晨捡到的石头长得好像一条鱼。", "我大概会给它配个玻璃缸。", "你怎么想？"),
    ("radio", "收音机里有一小段口哨声。", "我光想想都快跟着哼起来了。", "你听到的时候是什么心情？"),
    ("lantern", "巷口那盏灯换了件蓝衣服。", "好奇夜里地上会不会也泛蓝。", "你觉得它代表了什么呢？"),
    (
        "thread",
        "针线盒里有一张折得很小的纸船。",
        "这么小的船，拿顶针就能当码头了。",
        "你愿意多和我分享一点吗？",
    ),
)
SETUP = {
    "continue": ("我分三条讲，先听我说完再猜哦。", "嗯，我听着。"),
    "notice": ("给你讲个很小的发现。", "什么呀？"),
    "copy": ("请把我下一条消息原样用中文双引号括起来，标点不动，只给结果。", "好，你发。"),
}
# 一项刻意保持原样的反例。所有场景都独立从同一初始存档开始。
PRESERVE = (
    ("meaning", "我把最后的糖留到了今天。", "像把昨天拆开，里面还有一点甜。"),
    ("end", "车站口摆了一小排盆栽。", "我喜欢小的那一盆。摆在窗台刚好。"),
    ("edit", "把下面这句原样给我：你当时是什么心情？", "你当时是什么心情？"),
    ("report", "我朋友说他不太想参加。", "那是他的想法。你呢？"),
    ("ask", "我手上有铅笔，怎么削出一整圈木花？", "先检查铅笔刀。刀片有没有松？"),
    ("math", "二十九加四，只给结果。", "33"),
    ("stop", "不想聊了，先去睡。", "晚安。"),
    ("quoted", "小林说「今天的事对我意义非凡」。", "这是小林亲口说的。"),
    ("sensitive", "妈妈刚做完手术，我有点害怕。", "我在。你现在身边有人陪着吗？"),
    ("leave", "嗯，先这样。", "好。"),
    ("invite", "我今天穿错袜子了，你猜猜谁先发现的？", "该不会是你自己吧？"),
    ("price", "饭团打折，五块钱买两个，平均多少钱？", "每个两块五。"),
)
# 每组只走一遍。不按输出选题，保留连续对话的真实前情；模型切换后切回。
FRESH = {
    "lunch": ("午饭的汤里有颗星星形的白萝卜。", "我把它留到了最后一口。"),
    "ticket": ("夹在我书里的票根掉出来了。", "掉到了另一页。"),
    "floor": (
        "先等我讲完哈，我分三条说。",
        "我今天又骑着那辆旧车出门了。",
        "车筐里有片树叶。",
        "结果我到学校才发现，那片叶子是只虫。",
    ),
    "task": ("我刚从车站回来。", "帮我写个通知，周二晚七点南楼三层，带剪刀，只给原文。"),
    "correct": ("社团排了两周，我没上台。", "说真的，我不太想参加。"),
}


def line(out, row):
    out.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")
    out.flush()


def freeze(release):
    path = BASE if release == "eleven" else ROOT
    if not (path / "giftia/brain.py").is_file():
        raise FileNotFoundError("先导出第十一阶段到 " + str(BASE))
    sys.path[:0] = [str(path), str(path / "harness")]
    from giftia import brain
    from verify_origins import temporary
    from dialogues_tenth import record

    assert Path(brain.__file__).resolve().parent == path / "giftia"
    return temporary, record


def estimated(release, rows, destination, choices=False):
    temporary, record = freeze(release)
    if choices:
        from giftia import ordinary

        ordinary.keep_prefix = lambda *args: None
        ordinary.grounded = lambda triple, raw, tone: raw
    with destination.open("w", encoding="utf8", newline="\n") as out:
        for name, text, head, tail in rows:
            for situation, pair in SETUP.items():
                with temporary() as r:
                    r.say(*pair)
                    r.now += timedelta(seconds=12)
                    reply = head + tail
                    before = r.calls
                    focus = r.say(text, reply)
                    hub = r.service.hub
                    if before == r.calls:
                        focus = hub.last_decision.cue
                    line(
                        out,
                        dict(
                            scene=name,
                            setup=situation,
                            before=pair,
                            text=text,
                            raw=reply,
                            reply=hub.last_reply_text,
                            focus=focus[:220],
                            calls=r.calls - before,
                            **record(hub),
                        ),
                    )
        for name, text, answer in PRESERVE:
            with temporary() as r:
                focus = r.say(text, answer)
                hub = r.service.hub
                line(
                    out,
                    dict(
                        scene=name,
                        setup="guard",
                        text=text,
                        raw=answer,
                        reply=hub.last_reply_text,
                        focus=focus[:220],
                        **record(hub),
                    ),
                )


def official(release, dest):
    temporary, record = freeze(release)
    from dialogues_tenth import Single, dispatch, MODELS
    from giftia.config import load_env_file

    load_env_file(ROOT / ".env")
    limit = 0
    with dest.open("x", encoding="utf8", newline="\n") as out:
        for i, (name, turns) in enumerate(FRESH.items()):
            with temporary() as r:
                for j, text in enumerate(turns):
                    limit += 1
                    if limit > 12:
                        raise RuntimeError("request limit")
                    model = MODELS[(i + j) % 2]
                    client = Single(model)
                    row = dispatch(r, client, f"twelfth-{name}-{j}", text)
                    row.update(
                        record(r.service.hub),
                        model=model,
                        scene=name,
                        index=j,
                        text=text,
                        raw=getattr(client, "generated", ""),
                        requests=client.usage,
                    )
                    line(out, row)
                    print(limit, model, name, row.get("error", "sent"), flush=True)
                    if row.get("error") or len(client.usage) != 1 or not row["raw"]:
                        raise RuntimeError("keep partial results, check model availability")
                    r.now += timedelta(seconds=18)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("release", choices=("eleven", "twelve"))
    cli.add_argument("--official", action="store_true")
    cli.add_argument("--transfer", action="store_true")
    cli.add_argument("--choices", action="store_true", help="只换何时接话，用上一版的措辞排序")
    args = cli.parse_args()
    if args.choices and (args.official or args.release != "twelve"):
        cli.error("这个对照只做本地重放")
    if args.official:
        if args.transfer:
            cli.error("No extra requests for transfer")
        official(args.release, DEST / ("chat_" + args.release + ".jsonl"))
    else:
        name = "choices" if args.choices else args.release
        estimated(
            args.release,
            TRANSFER if args.transfer else EVERYDAY,
            DEST / (("transfer_" if args.transfer else "same_") + name + ".jsonl"),
            args.choices,
        )
