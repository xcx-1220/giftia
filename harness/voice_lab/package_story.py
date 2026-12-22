"""A portable, self-contained chapter and sentence player for the verified R7–R9 story."""
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from marathon import assemble

TITLES = ("木牌上的鱼", "一只木盒子", "再猜一次", "盼着风来", "灰布下的夹层",
          "一根红线", "叶尖上的刻痕", "没有风的夜晚", "一张收据", "街灯熄了",
          "码头的早饭", "做船桨的木头", "后院里的小车", "伞上的花", "响了三声",
          "两个办法", "父亲的记号", "等下一阵风", "纸上写了什么", "巷子那头")


def build(folder, destination, *, eighth=False, ninth=False):
    data, _, cues = assemble(folder, "r9" if ninth else "r8" if eighth else "r7")
    if destination.suffix.lower() != ".html" or cues[-1]["chapter"]+1 != len(TITLES):
        raise ValueError("Expected the complete story and an HTML destination")
    payload = json.dumps(dict(cues=cues, titles=TITLES), ensure_ascii=False, separators=(",", ":"))
    page = Path(__file__).with_name("story_offline.html").read_text(encoding="utf8")
    if ninth:
        page = page.replace("浅夏", "轻汀").replace("第十阶段", "第十二阶段")
    elif eighth:
        page = page.replace("浅夏", "晚汐").replace("第十阶段", "第十一阶段")
    page = page.replace("___STORY___", payload.replace("<", "\\u003c"))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("x", encoding="utf8", newline="\n") as f:
        head, tail = page.split("___AUDIO___")
        f.write(head)
        f.write(b64encode(data).decode("ascii"))
        f.write(tail)
    print("chapters", len(TITLES), "lines", len(cues), "audio sha256", sha256(data).hexdigest())


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("folder", type=Path)
    cli.add_argument("destination", type=Path)
    versions = cli.add_mutually_exclusive_group()
    versions.add_argument("--eighth", action="store_true")
    versions.add_argument("--ninth", action="store_true")
    build(**vars(cli.parse_args()))
