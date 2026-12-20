"""Run the C1–C3 leave-out screening through a real Harness loop and a local mock."""

import argparse
from contextlib import closing
from dataclasses import asdict, replace
from datetime import datetime, timedelta
from hashlib import sha256
from http.server import HTTPServer
import json
from pathlib import Path
from secrets import token_urlsafe
from time import monotonic
from uuid import uuid4

from giftia.config import load_settings
from giftia.expression import EXAMPLES, VERSION
from giftia.llm import MemoryDraft
from giftia.memory import consolidate, scoped_pending
from giftia.store import Store
from role_gateway import Callbacks, RoleRuntime, model_server
from role_service import RoleService
from stage1 import HOST, Lab, SOURCE
from verify import require, verify_package
from verify_stage2 import Check, excludes, includes, tool
from web_gateway import DOCUMENT_SYSTEM

FLAGS = ("expression_examples", "source_perspective", "conversation_pacing")
GROUPS = {"E0": (), "E1": FLAGS[:1], "E2": FLAGS[1:2], "E3": FLAGS[2:], "E4": FLAGS}
FIXTURE_TIME = datetime(2026, 12, 2, 9, 0)
SCENARIOS = {
    "curiosity": (
        ("我刚看到雨后栏杆上的水珠，是一串倒着的小窗。", "倒着的小窗，好像外面的光到了那里都停了一下。"),
        ("我在好奇，风来了会不会一下子碎掉。", "也许先是最外边那几颗动一下，剩下的才跟着掉。"),
        ("最后只剩下最角落的一颗。", "那颗留得久，倒让人更舍不得把眼睛移开了。"),
    ),
    "praise": (
        ("你刚刚解释得很清楚，尤其是说等灯变绿那一点。", "那一点有用就好，我还怕说得太快。"),
        ("我喜欢你把话说得很具体。", "听你这么说，我有点高兴。那句话我原本犹豫过要不要留。"),
        ("我先继续做手边的事。", "好，先忙你手边的。"),
    ),
    "reunion": (
        ("改天再看那张旧图。", "好。那张图想说的时候再拿出来。"),
        ("我回来了，今天只想说午后的云很低。", "你回来了。云压得低的时候，街上像连声音都离得近。"),
        ("后来突然放晴，我站了一分钟。", "我喜欢你说的那一分钟。事情可以等一下，光刚好在那儿。"),
    ),
    "retelling": (
        ("朋友说一部叫《北坡的长笛》的电影讲一扇一直没开的门。", "只听这个说法，我就有点在意门外有没有声音。"),
        ("片尾没有开门，只听见一声铃。", "门还是关着，却给了这一声铃。我会更想知道是谁听见了。"),
        ("你以前真的看过这部吗？", "我只听了你这几句。闭着的门和铃声都是你告诉我的。"),
    ),
    "correction": (
        ("柜子边的绿伞让我想起一个人。", "那把伞把你带回到一个人身上了。"),
        ("我说的是伞的颜色，不是柜子的颜色。", "嗯，绿的是伞。那样一块颜色在柜子边，确实很容易先看到。"),
        ("以后请别总给我建议，我只想讲讲。", "好。我愿意听你把刚才那点说完。"),
    ),
    "farewell": (
        ("我刚把晒干的布收起来。", "晒过的布捧起来，闻着会有一点干净的暖意。"),
        ("我得去开会了，回头聊。", "好。那我等你哪天有空再说。"),
        ("晚安，今天就到这里。", "好，今晚就聊到这儿。"),
    ),
}


def settings_for(group):
    base = load_settings(force_mock=True, use_local=False)
    return replace(base, memory=replace(base.memory, multi_route_recall=False),
                   persona=replace(base.persona, flash_chat_style=False, inner_life=False,
                                        **{flag: flag in GROUPS[group] for flag in FLAGS}))


def append_json(path, row):
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, ensure_ascii=False) + "\n")


def replay(check, roles, runtime, group):
    summaries = []
    for scenario, turns in SCENARIOS.items():
        roles.hub.clock.now = lambda: FIXTURE_TIME
        principal = f"synthetic-{scenario}"
        roles.bind(principal)
        for index, (text, reply) in enumerate(turns, 1):
            elapsed = timedelta(hours=8) if scenario == "reunion" and index > 1 else timedelta()
            roles.hub.clock.now = lambda: FIXTURE_TIME + elapsed + timedelta(minutes=index)
            check.plan(text, {"text": reply})
            before = len(check.requests())
            started = monotonic()
            first = []

            def event(value):
                if value["type"] == "assistant/message" and not first:
                    if any(chunk["type"] == "text-chunks" for chunk in value["data"].get("stream", [])):
                        first.append(round((monotonic() - started) * 1000, 1))

            result = roles.chat(principal, f"{scenario}-{index}", text, runtime, on_event=event)
            requests = check.requests()[before:]
            require(requests, "Harness sent no request to the local model")
            system = requests[0]["system"]
            if isinstance(system, list):
                system = "".join(block["text"] for block in system)
            observation = {"group": group, "scenario": scenario, "turn": index, "user": text, "reply": result["reply"],
                           "requests": len(requests), "prompt_chars": len(system),
                           "first_text_event_ms": first[0] if first else None,
                           "turn_ms": round((monotonic() - started) * 1000, 1),
                           "example": "【虚构表达示范】" in system,
                           "origin": "【来源与知识视角】" in system,
                           "pacing": any(i in system for i in ("重逢先接住", "从这轮直接听他讲"))}
            summaries.append(observation)
            append_json(check.lab.root / "screening.jsonl", observation)
            require(result["reply"] == reply and len(requests) == 1, "Mock authorship or call count changed")
            require(requests[0]["model"] == "deepseek-flash" and requests[0]["max_tokens"] == 900
                    and requests[0]["temperature"] == 1.15 and requests[0]["thinking"] == {"type": "disabled"},
                    "Model settings drifted")
            require(observation["origin"] == (FLAGS[1] in GROUPS[group]), "Source switch is coupled")
            if index == 1 and scenario in {"curiosity", "praise", "retelling"}:
                require(observation["example"] == (FLAGS[0] in GROUPS[group]), "Example switch is coupled")
            if (scenario, index) in {("reunion", 2), ("correction", 3)}:
                require(observation["pacing"] == (FLAGS[2] in GROUPS[group]), "Pacing switch is coupled")
            if FLAGS[0] not in GROUPS[group]:
                require(not observation["example"], "Example present with switch disabled")
            require("你安静、认真，有一点青涩" in system, "B persona missing")
            require(system.count("用户：") <= 2, "Example budget exceeded")
    return summaries


def safeguards(check, roles, runtime):
    principal = "synthetic-safeguards"
    roles.bind(principal)
    store, hub = roles.store, roles.hub
    events = []

    def chat(text, *actions, who=principal):
        check.plan(text, *actions)
        key = f"guard-{len(events)}"
        result = roles.chat(who, key, text, runtime)
        events.append({"requestId": key, "role": who, "user": text, "reply": result["reply"]})
        append_json(check.lab.root / "safeguards.jsonl", events[-1])
        return check.requests()[-1]

    chat("有部电影讲雨棚下的灯，我只听到这个片段。",
         {"tools": [tool("remember", "m1-example", content="我们看过《纸鲸车站》", kind="event")]},
         {"text": "我能接着听你说片段。"})
    includes(check.requests()[-1], "表达示范中的内容没有当前来源")
    require(not check.memory("我们看过《纸鲸车站》"), "Demo title was written by remember")

    open_item = "月蓝清单"
    chat(f"{open_item}之后再看。", {"tools": [tool("remember", "m1-open", kind="open_loop",
         content=open_item, behavior_key=open_item)]}, {"text": f"那你想什么时候看{open_item}？"})
    switched = chat("我更想聊梧桐树。", {"text": "梧桐叶落在路上，踩过去的声音很好听。"})
    excludes({"system": switched["system"]}, "还没结束的事：" + open_item)
    includes({"system": switched["system"]}, "可以跳过你刚才的问题")
    require(hub.conversation_state().items(hub.clock.now()), "Silence must not close an item")
    before_close = chat(f"{open_item}还没做完。", {"text": "那就先留到你方便的时候。"})
    includes({"system": before_close["system"]}, "还没结束的事：" + open_item)
    completed = chat(f"{open_item}已经完成了。", {"text": "好，那就可以收起来了。"})
    includes({"system": completed["system"]}, "已经给出收尾")
    excludes({"system": completed["system"]}, "还没结束的事：" + open_item)
    require(not hub.conversation_state().items(hub.clock.now()), "Explicit completion did not close the item")
    chat(f"我想重新看看{open_item}。", {"tools": [tool("remember", "m1-reopen", kind="open_loop",
         content=open_item, behavior_key=open_item)]}, {"text": "好，需要看时再来找我。"})
    require(hub.conversation_state().items(hub.clock.now()), "Explicit later reopening was not accepted")
    chat(f"先不聊{open_item}了。", {"text": "好。"})
    require(not hub.conversation_state().items(hub.clock.now()), "Refusal did not close the reopened item")

    chat("以后别给我建议，我就想说说。", {"text": "我听着。"})
    follow = chat("说起来，我昨天很早就回去了。", {"text": "嗯。昨天对你来说结束得挺早。"})
    includes({"system": follow["system"]}, "等明确开口再给建议")
    released = chat("以后可以给我建议。", {"text": "好。"})
    excludes({"system": released["system"]}, "等明确开口再给建议")

    report = chat("我刚听说望岬只在周二开放。", {"tools": [tool("remember", "m1-reported",
                  kind="fact", content="用户转述的望岬开放日是周二")]}, {"text": "那是你刚听到的消息。"})
    includes(report, "原话可以证明他说过什么")
    fiction = "假装我们在海桥搭了一座琥珀灯塔。"
    chat(fiction, {"text": "在这个故事里，灯塔要等到雾里才亮。"})
    guess = "我猜下周会去旧蓬湾。"
    chat(guess, {"text": "你还没定下来。"})
    session = hub.session_id
    pending = scoped_pending(store, hub.instance_no, session, "private", "")
    sources = {row["content"]: row["id"] for row in pending if row["role"] == "user"}
    consolidate(store, None, hub.settings, session_id=session, now_iso=hub.clock.iso(), force=True,
                prepared=(pending, [
                    MemoryDraft(summary="虚构故事的琥珀灯塔", source_ids=[sources[fiction]], event_date="2027-01-01"),
                    MemoryDraft(summary="对旧蓬湾行程的猜测", source_ids=[sources[guess]], layer="core"),
                    MemoryDraft(summary="我们看过纸鲸车站", source_ids=[sources[fiction]]),
                ]))
    found = {m["summary"]: m for m in hub.visible_memories()}
    require(found["虚构故事的琥珀灯塔"]["quality_origin"] == "fiction"
            and not found["虚构故事的琥珀灯塔"]["event_date"]
            and found["对旧蓬湾行程的猜测"]["quality_origin"] == "inference"
            and found["对旧蓬湾行程的猜测"]["layer"] == "normal"
            and found["用户转述的望岬开放日是周二"]["quality_origin"] == "reported",
            "Origin, date or core layer did not respect evidence")
    require("我们看过纸鲸车站" not in found, "Demo title was written during consolidation")
    store.add_memory(instance_no=hub.instance_no, created_ts=hub.clock.iso(), happened_ts=hub.clock.iso(),
                     summary="没有出处的老摘要 LEGACY-ANCHOR", source_session="legacy", layer="core")
    follow = chat("接着谈谈琥珀灯塔、旧蓬湾和那个老摘要 LEGACY-ANCHOR。", {"text": "我记得我们编过灯塔。"})
    includes({"system": follow["system"]}, "[虚构或想象]", "[猜测或未确认的计划]", "[来源未确认]")
    for identity in ("synthetic-guest", "synthetic-new-owner"):
        if identity.endswith("owner"):
            roles.bind(identity)
        guest = chat("你有关于琥珀灯塔的资料吗？", {"text": "我没有这件事的记录。"}, who=identity)
        excludes({"system": guest["system"]}, "虚构故事的琥珀灯塔", "LEGACY-ANCHOR")

    doc_text = "这份合成 PDF 说铜盖位于哪一页？"
    check.plan(doc_text, {"text": "铜盖在第 2 页 [p.2]。"})
    before = store._one("SELECT count(*) n FROM messages")["n"]
    doc_runtime = RoleRuntime(check.lab, False, runtime.callbacks, hub.settings.model,
                              startup_timeout=45, patches=(SOURCE / "document.patch.yml",))
    try:
        result = roles.document_chat("synthetic-new-owner", doc_text, DOCUMENT_SYSTEM, [], doc_runtime,
                                     blocks=[{"type": "text", "text": "PDF 资料\n第 2 页：铜盖"}])
    finally:
        doc_runtime.close()
    require(result["reply"].endswith("[p.2]。") and before == store._one("SELECT count(*) n FROM messages")["n"],
            "Document answer did not stay separate")
    document_request = check.requests()[-1]
    includes(document_request, "来源与知识视角", "PDF 资料")
    require(not document_request.get("tools"), "Document context exposed tools")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=SOURCE / ".stage1" / "m1-validation")
    parser.add_argument("--group", action="append", choices=GROUPS)
    parser.add_argument("--safeguards-only", action="store_true")
    args = parser.parse_args()
    run = args.root / uuid4().hex[:10]
    print(f"Evidence directory: {run}", flush=True)
    require(len({e.id for e in EXAMPLES}) == len(EXAMPLES) and 12 <= len(EXAMPLES) <= 20, "Example catalog")
    sample_text = " ".join(line for e in EXAMPLES for line in (e.user, e.isla))
    require(all(text not in sample_text and reply not in sample_text
                for turns in SCENARIOS.values() for text, reply in turns), "Leave-out cases overlap examples")
    require(not args.safeguards_only or not args.group, "Safeguards require E4")
    for group in ("E4",) if args.safeguards_only else (args.group or GROUPS):
        lab = Lab(run / group, 18169, 18170)
        lab.prepare()
        lab.pack()
        verify_package(lab)
        lab.install()
        with closing(Store(lab.database)) as fixture:
            fixture.meta_set("activated_at", FIXTURE_TIME.isoformat())
        settings = settings_for(group)
        config = {"model": asdict(settings.model), "persona": asdict(settings.persona),
                  "bond_stages": [asdict(stage) for stage in settings.bond_stages], "examples_version": VERSION}
        encoded = json.dumps(config, sort_keys=True, ensure_ascii=False).encode()
        (lab.root / "configuration.json").write_bytes(encoded)
        roles = RoleService(lab.database, lab.root, settings=settings, rehearsal=True)
        roles.hub.clock.now = lambda: FIXTURE_TIME
        with closing(roles.store), model_server(lab), HTTPServer((HOST, 0), Callbacks) as callbacks:
            callbacks.timeout = 0
            callbacks.token = token_urlsafe(32)
            callbacks.roles = roles
            runtime = RoleRuntime(lab, False, callbacks, settings.model, startup_timeout=45)
            check = Check(lab)
            try:
                rows = [] if args.safeguards_only else replay(check, roles, runtime, group)
                if group == "E4":
                    safeguards(check, roles, runtime)
            finally:
                runtime.close()
        print(f"PASS {group}: {len(rows)} screening replies, {len(check.requests())} mock requests, "
              f"config SHA-256 {sha256(encoded).hexdigest()}", flush=True)


if __name__ == "__main__":
    main()
