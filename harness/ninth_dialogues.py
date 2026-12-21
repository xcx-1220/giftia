"""Fixed short scenes with artificial identities. Only --live calls an external model."""

from __future__ import annotations

from argparse import ArgumentParser
from contextlib import closing
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import re

from choice_sessions import MODELS, Official, dispatch
from giftia import semantic
from giftia.config import load_env_file
from giftia.llm import LLMError
from psyche_replay import Replay


class Recorded(Official):
    def _post(self, payload):
        try:
            return super()._post(payload)
        except LLMError as exc:
            # No response bodies, proxy addresses, credentials or raw exceptions in the report.
            mark = re.search(
                r"\bHTTP [0-9]{3}\b|\b(?:URLError|TimeoutError|ConnectionError|SSLError|JSONDecodeError)\b",
                str(exc),
            )
            if self.usage:
                self.usage[-1]["failure"] = mark[0] if mark else "no response"
            raise

    def turn(self, *args, **kwargs):
        self.generated = super().turn(*args, **kwargs)
        return self.generated


# Entered before testing. A conversation is only shared within each row.
SCENES = {
    "call": ("汐音？", "没事，叫你一声。", "汐音——"),
    "story": ("我跟你说个事，还没说完，先等我打字", "为了看流星雨我设了四个闹钟", "结果全设成了下午三点。"),
    "turn": ("练了两个月鼓，这回还是没选上。", "多好啊，以后连早起都省了。", "开玩笑的，其实还挺想去。"),
    "guest": ("我们家换了个新室友。", "一只壁虎。", "该让它交点房租了。"),
    "adjust": ("哥搬新家了，今晚请我们去吃饭。", "哎打快了，是我姐。", "我哥其实还在外地。"),
    "brief": ("排了快一小时，快到我的时候卖光了。", "陪我发会儿呆吧。", "好啦，我去买个面包。"),
    "choose": ("我想给店里的两盆薄荷起名，你选一对？", "别把问题还给我，就定你选的。"),
    "agree": ("我觉得只要结局够甜，前面再离谱都没关系。你觉得呢？", "那结局很难过的话，最后一页你还看吗？"),
    "task": ("有个小事", "帮我把「今天先不参加了，谢谢你喊我」写得口语一点，只给一句。", "再短一点。"),
    "math": ("对了，六十五减去十九，只要结果。", "换个数，六十五减去九呢？"),
    "truth": ("你记得上星期陪我去海边捡的贝壳是什么颜色吗？",),
}
# Additional scenes kept separate until after the first comparison.
CHECK = {
    "pause": ("跟你说个怪事，分两条发", "我柜子里那块巧克力", "让我爸拿去当煮火锅的底料了"),
    "address": ("小汐，听得到吗", "就想看看你在不在。"),
    "reverse": ("投了好久，杂志社退稿了。", "嗯，拒绝信倒是写得挺漂亮。"),
    "kidding": ("楼下的橘猫又坐进了我的快递盒。", "包邮吗？"),
    "help": ("想歇会儿，别给我列计划。", "现在需要你帮我算下，12乘19，只告诉我数字。"),
    "opinion": ("跟我说实话，你觉得有话就应该当天说完吗？", "那如果我说我想先睡一觉呢？"),
}


def metrics(rows):
    lines = [row["reply"] for row in rows if row.get("reply")]
    return dict(
        turns=len(rows),
        replies=len(lines),
        calls=sum(len(r["requests"]) for r in rows),
        median_length=median(map(len, lines)) if lines else 0,
        question=sum(bool(re.search("[?？]", x)) for x in lines),
        stock=sum(
            bool(re.search("听起来|如果你愿意|我能理解|你可以试试|这很正常|我会一直|要不要我", x)) for x in lines
        ),
    )


def run(out, live=False, *, check=False, name=MODELS[0]):
    with semantic.LOCK:
        if semantic.load(semantic.root()) is None:
            raise RuntimeError("Need the local encoder to compare with the previous release")
    if live:
        load_env_file(Path.cwd() / ".env")
    cases = CHECK if check else SCENES
    client = Recorded(name) if live else None
    rows = []
    with out.open("x", encoding="utf8") as dest:
        for scene, lines in cases.items():
            with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
                for i, text in enumerate(lines):
                    if live:
                        start = len(client.usage)
                        client.generated = ""
                        result = dispatch(r, client, f"ordinary-{scene}-{i}", text)
                        result["requests"] = client.usage[start:]
                        if client.generated != result.get("reply"):
                            result["before_delivery"] = client.generated
                    else:
                        r.say(text)
                        result = {"requests": [], "preview": True}
                    h = r.service.hub
                    shift = getattr(h, "last_shift", None)
                    row = dict(
                        scene=scene,
                        index=i,
                        text=text,
                        action=h.last_decision.action,
                        kind=h.last_beat.kind if h.last_beat else "",
                        shift=shift.kind if shift else "",
                        **result,
                    )
                    rows.append(row)
                    dest.write(json.dumps(row, ensure_ascii=False) + "\n")
                    dest.flush()
                    print(
                        scene,
                        i,
                        text,
                        row.get("reply", row.get("error", "")),
                        row["action"],
                        row["kind"],
                        row["shift"],
                        flush=True,
                    )
                    if live and ("error" in row or len(row["requests"]) != 1):
                        raise RuntimeError("Stopped on a failed or repeated generation")
                    r.now += timedelta(seconds=21)
    print(metrics(rows), sha256(out.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("out", type=Path)
    cli.add_argument("--live", action="store_true")
    cli.add_argument("--check", action="store_true")
    cli.add_argument("--model", choices=MODELS, default=MODELS[0])
    a = cli.parse_args()
    run(a.out, a.live, check=a.check, name=a.model)
