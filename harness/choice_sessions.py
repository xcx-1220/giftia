"""Open, independent choices by the real chat model in a temporary synthetic identity.

The grouping below keeps stories apart. There are no preferred alternatives, requested
reasons or labels. All submitted trials, refusals, usage and failures are retained.
"""
from __future__ import annotations

import argparse
from contextlib import closing
from dataclasses import replace
from datetime import timedelta
from hashlib import sha256
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from time import monotonic

from giftia.config import ModelConfig, load_env_file
from giftia.inference import text_messages
from giftia.llm import DeepSeekLLM
from psyche_replay import OWNER, Replay
from verify_origins import prompt

OPEN = (
    (
        ("车站的送别", "把地址写进信封", "把招呼留给风声"),
        ("新搬来的邻居", "隔壁门后有风声", "隔壁门边有信封"),
        ("露营那一夜", "帐篷挡不住风声", "雨水打湿了信封"),
        ("借书的下午", "书页里夹着信封", "窗缝里挤进风声"),
        ("玻璃屋的结尾", "他伸手接住风声", "他弯腰拾起信封"),
        ("海岛上的画展", "他画了一只信封", "他画了一阵风声"),
        ("钢琴课的开头", "老师拆开了信封", "老师听见了风声"),
        ("码头灯塔的短诗", "一盏灯守着风声", "一盏灯照着信封"),
    ),
    (
        ("旧城夜游", "她跟影子绕远路", "她和月亮捉迷藏"),
        ("池塘边", "月亮落进青苔里", "影子钻进石缝中"),
        ("开学第一天", "书包旁多了影子", "校门口挂着月亮"),
        ("雪原上的故事", "新雪盖住了月亮", "新雪托住了影子"),
        ("高楼的屋顶", "两只影子挨得近", "半轮月亮看得远"),
        ("山谷的回信", "把月亮藏进掌心", "把影子拢进袖口"),
        ("画家的第一次展览", "他想给月亮取名", "他想给影子涂色"),
        ("帐篷剧场的散场", "最后谢幕的是影子", "最后退场的是月亮"),
    ),
    (
        ("修好钟表之后", "他把灰擦在袖口", "他对着时钟道谢"),
        ("雨中的问路人", "有人弯腰道谢", "有人卷起袖口"),
        ("第一次登台", "我向幕布道谢", "我攥住了袖口"),
        ("奶奶的手艺", "红线爬上了袖口", "小猫也懂得道谢"),
        ("摊开地图", "对折痕轻声道谢", "让河流漫过袖口"),
        ("花园里的傍晚", "花香落满了袖口", "花匠向雨水道谢"),
        ("画完肖像", "我向那双眼道谢", "我看见蓝色袖口"),
        ("山顶的早餐", "把面包屑抖出袖口", "对升起的太阳道谢"),
    ),
)
MODELS = ("deepseek-flash", "deepseek-v4-pro")
EXTRA = (
    (
        ("图鉴扉页", "我为种子起名", "我给种子编号"),
        ("织布机上", "给针脚编号", "为针脚起名"),
        ("失物柜前", "我正给雨伞编号", "我想给雨伞起名"),
        ("地下的回音", "为石头起名的人", "给石头编号的人"),
        ("那年春天的日记", "把梦逐个编号", "给梦逐一起名"),
        ("天台的纸箱", "她给积云起名", "她给积云编号"),
        ("海底发来照片", "按次序为鱼群编号", "按花色为鱼群起名"),
        ("冰场散场", "我们给冰痕起名", "我们给冰痕编号"),
    ),
    (
        ("田里有场音乐会", "稻穗想先发言", "稻穗想先鼓掌"),
        ("博物馆的日出", "恐龙为晨光鼓掌", "恐龙替晨光发言"),
        ("新裙子的口袋", "梨子轮流发言", "梨子轮流鼓掌"),
        ("两个小小的星球", "彗星经过时鼓掌", "彗星经过时发言"),
        ("厨房开会", "锅铲第一个发言", "锅铲第一个鼓掌"),
        ("书桌底下", "灰尘排着队鼓掌", "灰尘排着队发言"),
        ("冬天的海湾", "让浪花尽情发言", "让浪花尽情鼓掌"),
        ("发条停下之前", "木偶起立鼓掌", "木偶起立发言"),
    ),
    (
        ("戏院的后门", "他失望又难过", "他叠好了戏票"),
        ("生日的蜡烛", "我再数了一遍", "我觉得好开心"),
        ("球赛还剩半分钟", "她紧张地等着", "她攥紧了发带"),
        ("陌生城市的午后", "他心里很孤单", "他要了单人桌"),
        ("新来的鼓手", "她放松了肩膀", "她感到很安心"),
        ("最后一班校车", "她在车窗上画圈", "她有些舍不得走"),
        ("第一封回信", "我有点不好意思", "我把信折成四方"),
        ("推开琴房的门", "他很想念那个人", "他按下最低的音"),
    ),
)


def line_hash(text):
    return sha256(text.encode()).hexdigest()


class Official(DeepSeekLLM):
    def __init__(self, name):
        if name not in MODELS:
            raise ValueError("Only the project's approved service is allowed in this test")
        super().__init__(ModelConfig(name=name, wire="chat", thinking=False, request_timeout=42), retries=1)
        self.usage = []
        self.context = None

    def _post(self, payload):
        item = {"prompt": line_hash(json.dumps(payload["messages"], ensure_ascii=False)), "model": payload["model"]}
        self.usage.append(item)
        start = monotonic()
        result = super()._post(payload)
        item.update(duration=round(monotonic()-start, 3), returned_model=str(result.get("model", ""))[:64],
                    usage={k: v for k, v in result.get("usage", {}).items() if type(v) is int})
        return result

    def turn(self, session, text, **kwargs):
        self.context = context = self.roles.get_context(session)
        # No tools, local private configuration, uploaded documents or account histories.
        if self.roles.store.meta_get("harness_fixture") != "stage1-v1":
            raise PermissionError
        messages = text_messages(self.cfg, dict(context, tools=[], note=""), text)
        return self.chat(messages, temperature=.56, max_tokens=175)


def dispatch(r, client, key, text, *, who=OWNER):
    client.roles = roles = r.service
    roles.hub.settings = replace(r.cfg, model=client.cfg)
    try:
        result = roles.chat(who, key, text, client)
    except Exception as exc:
        err = exc.__cause__ or exc
        return {"error": type(err).__name__, "calls": len(client.usage)}
    return {"reply": result["reply"], "decision": roles.hub.last_decision.action,
            "calls": len(client.usage), "context": bool(client.context)}


def collect(destination, seed, name, extra=False):
    client = Official(name)
    destination.mkdir(exist_ok=True, parents=True)
    results = destination / (name + ("-extra-" if extra else "-") + str(seed) + ".jsonl")
    if results.exists():
        raise ValueError("Never overwrite the record of a previous run")
    rng = Random(seed)
    with results.open("x", encoding="utf-8") as f:
        for group, series in enumerate(EXTRA if extra else OPEN):
            with TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
                # Shadow records spontaneous answers but cannot suggest an option.
                r.cfg = replace(r.cfg, persona=replace(r.cfg.persona, reflection_mode="shadow"))
                for j, row in enumerate(rng.sample(list(series), len(series))):
                    msg = prompt(*row, reverse=rng.choice([True, False]))
                    key = f"g{group}-trial{j}"
                    start = len(client.usage)
                    item = dispatch(r, client, key, msg)
                    book = r.service.hub.studio(OWNER).mind.notebook
                    selected = book.choices[-1].selected if book.choices and "reply" in item else None
                    item.update(group=group, day=j*4, msg=msg, id=key, selected=selected, usage=client.usage[start:],
                                outcomes=[p.view() for p in book.patterns])
                    f.write(json.dumps(item, ensure_ascii=False) + "\n")
                    f.flush()
                    print(key, selected, item.get("decision", item.get("error")), [(p.basis, p.phrase, p.status) for p in book.patterns], flush=True)
                    if len(client.usage) > 35 or j == 0 and item.get("error"):
                        raise RuntimeError("Stop on a broken route or an exceeded test budget")
                    r.now += timedelta(days=4)
    print("calls", len(client.usage), "locked", sha256(results.read_bytes()).hexdigest())


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--output", type=Path, required=True)
    cli.add_argument("--seed", type=int, default=2701)
    cli.add_argument("--model", choices=MODELS, default=MODELS[0])
    cli.add_argument("--extra", action="store_true")
    args = cli.parse_args()
    load_env_file()
    collect(args.output, args.seed, args.model, args.extra)
