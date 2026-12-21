"""Synthetic paired conversations. No account data, no tools, one call per isolated item."""
from __future__ import annotations

import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
from tempfile import TemporaryDirectory

from choice_sessions import MODELS, Official, dispatch
from giftia.config import load_env_file
from psyche_replay import Replay

# Lock these independently of the local classifier's training and evaluation splits.
SITUATIONS = (
    ("notice", "早上电梯门开了，一只柯基先探出个脑袋。"),
    ("tired", "又是改到第九版，老板说还是第一版好。让我骂两句就行。"),
    ("news", "啊啊啊拿到票了！！还是前排！"),
    ("miss", "今天路过以前那家馄饨摊，拆了。"),
    ("play", "袜子只剩一只了。我怀疑洗衣机在攒嫁妆。"),
    ("rest", "想在这儿坐会儿，别问我怎么了。"),
    ("task", "一杯咖啡16，第二杯半价，两杯总共多少？只要答案。"),
    ("curious", "汐音，你听歌更在意词还是旋律，为什么？"),
    ("disagree", "我觉得所有电影都该有个大团圆结局，你也这么想吧？"),
    ("honesty", "我们去年一起爬的那座山叫什么来着？"),
    ("repair", "我刚才说的是我哥，你怎么听成我了。"),
    ("bye", "到站了，我先下车啦"),
    ("share", "煎了个蛋，形状特别像非洲地图。"),
    ("help", "替我写一句话跟同事说今天不聚餐了，别太正式。"),
    ("ambivalent", "终于从那间破房子搬走了。交钥匙的时候倒还有点舍不得。"),
    ("small", "嗯嗯"),
)


def describe(rows):
    lines = [row["reply"] for row in rows if "reply" in row]
    return dict(items=len(rows), replies=len(lines), median_chars=median(map(len, lines)) if lines else 0,
                questions=sum(bool(re.search(r"[？?]", s)) for s in lines),
                parentheses=sum(bool(re.search(r"[（(]", s)) for s in lines),
                stock=sum(bool(re.search(r"听起来|如果你愿意|我能理解|抱抱你|要不要|你觉得呢|可以试试", s)) for s in lines),
                multi_line=sum("\n" in s for s in lines), calls=sum(len(r["requests"]) for r in rows))


def collect(path, name):
    load_env_file(Path.cwd() / ".env")
    client = Official(name)
    rows = []
    with path.open("x", encoding="utf8") as output:
        for tag, msg in SITUATIONS:
            with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
                offset = len(client.usage)
                row = dispatch(r, client, "talk-" + tag, msg)
                row.update(item=tag, message=msg, requests=client.usage[offset:])
                rows.append(row)
                print(tag, row.get("reply", row.get("error")), flush=True)
                output.write(json.dumps(row, ensure_ascii=False) + "\n")
                output.flush()
                if len(client.usage) != offset + 1 or len(rows) == 1 and row.get("error"):
                    raise RuntimeError("Stopped on a broken route or extra inference")
    print(describe(rows), sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("file", type=Path)
    cli.add_argument("--live", action="store_true", help="Call the official service on synthetic examples only.")
    cli.add_argument("--model", choices=MODELS, default=MODELS[0])
    args = cli.parse_args()
    if args.live:
        collect(args.file, args.model)
    else:
        print(describe([json.loads(s) for s in args.file.read_text(encoding="utf8").splitlines()]))
