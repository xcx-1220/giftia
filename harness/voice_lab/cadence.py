"""R7 release rehearsals. The listening, names and long scripts remain sealed during development."""
from __future__ import annotations

from argparse import ArgumentParser
from pathlib import Path

from breath import script as previous
from intonation import render, Voice

PAIR = ("r6", "r7")
PROBE = (
    ("calm", "名字写成汐音就好。"),
    ("shy", "你刚刚是不是叫了汐音呀？"),
    ("thoughtful", "等等，汐音想把前面那句换一换。"),
    ("tender", "汐音陪你在这里休息一会儿吧。"),
    ("bright", "第十二页的汐音画得真像！"),
    ("quiet", "说到这里，汐音也有些困了。"),
    ("firm", "不对，我写的是第九行，不是第六行。"),
    ("thoughtful", "原来是14号，我把月份记错了。"),
    ("calm", "开始时间是08:05。"),
    ("curious", "你想订12:30的那一班吗？"),
    ("bright", "今天走了2.5公里！"),
    ("firm", "标牌上写的是36元。"),
    ("shy", "我……我想再问一遍。"),
    ("curious", "我说得太快了吗？"),
    ("tender", "不，刚才那句不合适。我想说的是，等你想好了再来告诉我。"),
    ("thoughtful", "是给姐姐的。啊，不对，是给妹妹带的。"),
    ("bright", "咦，我也有份呀！"),
    ("quiet", "我回去拿一下外套，你在门边等一等。"),
    ("shy", "我有件小事，想讲给你听。"),
    ("calm", "我拿的是第七卷，现在翻到第103页。"),
    ("firm", "我今天没去，也没有叫别人替我去。"),
    ("thoughtful", "她把最后一句改成了，我明天再来。"),
    ("quiet", "再往后，是路灯照不到的地方。"),
    ("tender", "要是冷了，就把毯子拉到肩膀上。"),
)


def script(group):
    if group == "dev":
        return [*previous("dev"), *PROBE]
    if group == "probe":
        return PROBE
    from listening_seventh import trials, NAMES, LONG, FOLLOWUP, INITIALS
    if group == "blind":
        return trials()
    if group == "names":
        return NAMES
    if group == "followup":
        return FOLLOWUP
    if group == "initials":
        return INITIALS
    return LONG


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("directory", type=Path)
    cli.add_argument("group", choices=("dev", "probe", "blind", "long", "names", "followup", "initials"))
    cli.add_argument("--only", type=str, choices=PAIR)
    cli.add_argument("--pilot", action="store_true", help="Reproduce the pre-calibration R7 development comparison")
    args = cli.parse_args()
    if args.pilot:
        if args.group != "dev" or args.only != "r7":
            cli.error("The pilot accepts R7 development rows only")
        Voice.calibrated_openings = False
    lines = script(args.group)
    for name in ([args.only] if args.only else PAIR):
        render(args.root, args.directory, name, lines, pair=PAIR)
