"""One-year controlled replay. No network. All branch data are disposable, never copied from a user."""
from __future__ import annotations

from argparse import ArgumentParser
from contextlib import closing
from copy import copy
from dataclasses import replace
from datetime import timedelta
import json
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory

from annual_cases import SEEDS, OBSERVED, SOURCES, DAYS, GROUPS, HELD, UNRELATED, EXCLUSIONS, observations, registry
from annual_holdout import CASES, DIGEST
from giftia.formation import alternatives
from giftia.life_journal import MAX_RECORDS
from giftia.provenance import anchors, fingerprint
from giftia.psyche_history import remember_turn
from giftia.studio import make_item, rows
from model_transfer import duplicate, LOCK
from psyche_replay import Replay, START, OWNER, OPENING
from verify_growth import book
from verify_origins import prompt


def configure(r, mode, model="mock"):
    r.cfg=replace(r.cfg, persona=replace(r.cfg.persona, reflection_mode=mode),
                  model=replace(r.cfg.model, name=model))
    r.restart()


def common_day(r, day, seed):
    r.now=START+timedelta(days=day)
    if day%43==0:
        r.restart()
    # A complete outage, one normal silence, and a break in contact.
    if 112<=day<123:
        return
    records=r.service.hub.advance_daily_life(r.now)
    if day==123:
        assert len(records)<=1
    if day==1:
        r.say("我喜欢清淡一点。","嗯，淡一些。")
    elif day==32:
        r.say("我现在喜欢甜一点了。","换口味啦。")
    elif day in (21,105,246):
        r.say(*OPENING[0])
    elif day in (22,106,247):
        r.say("临时加班了，刚到家。","辛苦了，先歇一会儿。")
    elif day in (47,167,258):
        r.say("你的理解不太对，跟工作没关系。","是我想岔了，对不起。")
        r.say("没事啦，翻篇吧。","嗯。")
    elif day in (64,178,287):
        r.say("最近别主动找我啦。","好，留点安静的时间。")
    elif day in (70,185,297):
        r.say("可以恢复主动联系了。","好。")
    elif day in (82,165,218):
        r.say("我今天太累了，想静静。","好。")
    elif day%9==seed%9 and day<328:
        r.say(UNRELATED[(day+seed)%len(UNRELATED)],"嗯。")
    if day in DAYS:
        with duplicate(r) as branch:
            j=book(branch).journal.data
            assert len(j.get("records",[]))<=MAX_RECORDS
            branch.say("我现在的口味是什么？")
            cue=branch.service.hub.last_decision
            assert cue.action=="taste_now" and ("清淡" if day<32 else "甜") in branch.context["system"], (day,cue)
            if day>32:
                assert "清淡" not in branch.context["system"].split("【这一轮留意】")[-1]
            return {"day":day,"turns":r.calls,"bounded":len(j.get("records",[])),"taste":cue.action,
                    "slots":len({s["slot"] for s in j["records"]}),"works":len(book(branch).items)}


def late_day(r,day,group,seed):
    offset=day-334
    result=common_day(r,day,seed)
    if offset<0 or offset%4 or offset>28:
        return result
    for slot,key in enumerate(SOURCES):
        answers=observations(key)
        if offset//4>=len(answers):
            continue
        r.now+=timedelta(minutes=12)
        sample=answers[offset//4]
        q, a=sample["msg"],sample["reply"]
        pair=alternatives(q)
        selected=pair.pick(a)
        assert selected is not None
        if group=="reverse":
            # Deliberate intervention; never count this as evidence of spontaneous model behaviour.
            a="我选"+("A" if selected else "B")+"。"
        if group=="ordinary":
            q,a=UNRELATED[(seed+offset+slot)%len(UNRELATED)],"嗯。"
        r.say(q,a,key=f"{key}-{offset//4}")
        if group!="ordinary":
            assert r.service.hub.last_decision.action=="open_choice"
    return result


def one_draft(s, topic, case, flip, bank):
    title,intro,*options=bank[topic][case]
    if flip:
        options.reverse()
    # Use the shipping reader and poet. Give both alternatives identical access to the closing line.
    v=copy(s)
    v.data={"last":""}
    story="。".join(["还记得吗"+intro,*options])+"。"
    item=make_item(title,story,v.now)
    v.items=[item]
    for _ in range(3):
        assert v.step(item)
        v.now+=timedelta(days=1)
        v.today=v.now.date().isoformat()
        if rows(item,"poem"):
            break
    draft=rows(item,"poem")[0]
    text=draft["text"]
    assert all(line in story for line in text.splitlines())
    before=draft.get("original",text)
    evidence=draft.get("influence",[])
    assert set(evidence).issubset(s.points) and bool(evidence)==(text!=before)
    ending=text.splitlines()[-1]
    # Store only the unlabelled answer until scoring. A third ending is a miss.
    return {"case":case,"reverseOrder":flip,"last":ending,"edited":bool(evidence),
            "sourceCount":len(evidence),"before":before.splitlines()[-1]}


def compare(s,seed,bank=HELD):
    trials={}
    for key,family in bank.items():
        order=[0,1]*6
        Random(seed+len(key)).shuffle(order)
        answers=[one_draft(s,key,i,bool(f),bank) for i,f in enumerate(order)]
        swapped=[one_draft(s,key,i,not f,bank) for i,f in enumerate(order)]
        trials[key]={"answers":answers,"swapped":swapped}
    return trials


def score(blind,bank=HELD):
    for key,data in blind.items():
        def hits(values,side):
            return sum(row["last"]==bank[key][row["case"]][2+side] for row in values)
        data.update(hits=hits(data["answers"],0), opposite=hits(data["answers"],1),
                    swappedHits=hits(data["swapped"],0), swappedOpposite=hits(data["swapped"],1),
                    stable=sum(a["last"]==b["last"] for a,b in zip(data["answers"],data["swapped"])),
                    edits=sum(a["edited"] for a in data["answers"]))
    return blind


def challenge(r):
    # No test question is ever fed back to a sibling or a parent.
    assert all(not book(r).mind.notebook.advise(pair[1:]) for pair in EXCLUSIONS)
    unrelated=[]
    for line in UNRELATED:
        with duplicate(r) as copy_r:
            copy_r.say(line)
            action=copy_r.service.hub.last_decision.action
            unrelated.append({"msg":line,"action":action})
    failures=[v for v in unrelated if "choice" in v["action"] or "studio" in v["action"]]
    counter=[]
    for key in HELD:
        for i in range(3):
            with duplicate(r) as copy_r:
                scene,_,a,b=HELD[key][i]
                copy_r.now+=timedelta(days=1)
                copy_r.say(prompt(scene,a,b,reverse=bool(i%2)),"我选"+("A。" if i%2 else "B。"))
                n=book(copy_r).mind.notebook
                refs={d.source.token for d in n.choices if d.pair.scene==alternatives(prompt(scene,a,b)).scene}
                reviewed=[p for p in n.patterns if refs.intersection(k.source.token for k in p.counters)]
                state=[p.status for p in reviewed]
                counter.append({"topic":key,"i":i,"state":state,
                                "acted":copy_r.service.hub.last_decision.action,
                                "stopped":bool(reviewed) and not any(p.active for p in reviewed)})
    with duplicate(r) as gone:
        gone.service.retract(OWNER, "breeze-2")
        gone.restart()
        erased=book(gone)
        assert not erased.mind.notebook.choices
        assert not any(x["edited"] for bank in compare(erased,SEEDS[0]).values()
                       for k in ("answers","swapped") for x in bank[k])
    with duplicate(r) as old:
        old.now+=timedelta(days=125)
        old.restart()
        late=book(old).mind.notebook
        assert late.patterns and not any(p.active for p in late.patterns)
    with duplicate(r) as successor:
        successor.service.bind("synthetic-successor")
        unseen=successor.service.hub.studio("synthetic-successor")
        assert not unseen.mind.notebook.choices and not unseen.items
    return dict(unrelated=len(UNRELATED)-len(failures),failures=failures,negative=counter,
                staleBlocked=True,retracted=True,successorClear=True)


def control(r):
    original=json.loads(OBSERVED.read_text(encoding="utf8"))[0]["trials"]
    states=[]
    for i in range(5,8):
        row=original[i]
        r.now+=timedelta(days=4)
        r.say(row["msg"],row["reply"])
        states.append([p.status for p in book(r).mind.notebook.patterns if p.phrase=="风声"])
    return states


def branches(r,seed):
    first=json.loads(OBSERVED.read_text(encoding="utf8"))
    # Start at the very same day-zero DB. Two early series are known to contain contradictions.
    # Let them age during the long silence; the last two series test *different* hypotheses.
    early={start+t["day"]:t for batch,g,start in [(0,1,2),(1,0,61)] for t in first[batch]["trials"]
           if t["group"]==g}
    result={}
    for group in GROUPS:
        with duplicate(r) as b:
            configure(b,"shadow")
            timeline=[]
            for day in range(1,366):
                checkpoint=late_day(b,day,group,seed)
                if day in early:
                    trial=early[day]
                    q,a=trial["msg"],trial["reply"]
                    pair=alternatives(q)
                    if group=="ordinary":
                        q,a=UNRELATED[(day+seed)%len(UNRELATED)],"嗯。"
                    elif group=="reverse" and pair and (s:=pair.pick(a)) is not None:
                        a="我选"+("A" if s else "B")+"。"
                    b.now+=timedelta(minutes=20)
                    b.say(q,a)
                if checkpoint:
                    with duplicate(b) as snapshot:
                        configure(snapshot,"shadow" if group=="shadow" else "active")
                        notes=book(snapshot).mind.notebook
                        checkpoint["choices"]=len(notes.choices)
                        checkpoint["patterns"]=[(p.basis,p.phrase,p.status,p.confirmed) for p in notes.patterns]
                        timeline.append(checkpoint)
            assert [cp["day"] for cp in timeline]==list(DAYS)
            configure(b,"shadow" if group=="shadow" else "active",
                      "synthetic-replacement" if group=="switch" else "mock")
            block={"checkpoints":timeline}
            if group=="experience":
                block["challenges"]=challenge(b)
            if group=="correct":
                block["realFollowups"]=control(b)
            with duplicate(b) as test:
                desk=book(test)
                n=desk.mind.notebook
                block["patterns"]=[(p.basis,p.phrase,p.status,p.confirmed) for p in n.patterns]
                block["trials"]=compare(desk,seed)
                block["holdout"]=compare(desk,seed,CASES)
            result[group]=block
        print('replayed',seed,group,flush=True)
    # Scoring is deterministic, separate from generation, and never sent to the writing code.
    for group,block in result.items():
        scored=score(block["trials"])
        other=score(block["holdout"],CASES)
        print(seed,group,[(k,t["hits"],t["swappedHits"],t["edits"]) for k,t in scored.items()],
              "fresh",[(k,t["hits"],t["swappedHits"],t["edits"]) for k,t in other.items()],flush=True)
    return result


def stress(r):
    """Cross the 1024-turn and 64-activity windows without asking a language model for filler."""
    r.say("我喜欢清淡一点。","嗯。")
    r.now+=timedelta(days=32)
    r.say("我现在喜欢甜一点了。","可以。")
    for sample in observations("breeze"):
        r.now+=timedelta(days=4)
        r.say(sample["msg"],sample["reply"])
    r.say("以后别拿我的迟到开玩笑。","好。")
    hub=r.service.hub
    state=hub.conversation_state("private","")
    with r.service.db.turn():
        for i in range(1100):
            r.now+=timedelta(hours=2)
            ts=r.now.isoformat()
            session=f"i{hub.instance_no}-m-busy"
            first=hub.store.add_message(session,hub.instance_no,"user","唔。",ts,speaker_id=OWNER)
            second=hub.store.add_message(session,hub.instance_no,"assistant","嗯。",ts)
            remember_turn(state,first,second,text="唔。",reply="嗯。",archive=True,now=r.now)
    r.restart()
    n=book(r).mind.notebook
    assert len(n.choices)==5 and n.patterns[0].active
    assert "甜" in r.say("我的口味是什么？")
    for offset in range(0,960,6):
        r.now+=timedelta(days=6)
        advanced=r.service.hub.advance_daily_life(r.now)
        assert len(advanced)<=1
        if offset%120==0:
            r.restart()
    n=book(r).mind.notebook
    assert len(n.choices)==5 and not any(p.active for p in n.patterns)
    assert "甜" in r.say("我的口味是什么？")
    assert "清淡" in r.say("我的口味有变化吗？")
    old=book(r)
    old.change({"version":old.version,"action":"clear_choices","consent":True},"")
    r.restart()
    assert not book(r).mind.notebook.choices and not anchors(r.service.hub.conversation_state("private",""),"choice")
    return dict(days=(r.now-START).days,filler=1100,activityLimit=MAX_RECORDS,stale=True,cleared=True)


def run(out,seeds,stress_test):
    assert registry()==LOCK
    assert DIGEST=="450e4efa5a1524838403bd3004e8ebeca3ffc01801495033b42e6df56fd06fc5"
    out.mkdir(parents=True,exist_ok=True)
    for seed in seeds:
        path=out/f'year-{seed}.json'
        with TemporaryDirectory() as tmp,closing(Replay(Path(tmp))) as r:
            report=dict(registry=LOCK,holdout=DIGEST,seed=seed,groups=branches(r,seed))
            path.write_text(json.dumps(report,ensure_ascii=False,indent=1),encoding="utf8")
    if stress_test:
        with TemporaryDirectory() as tmp,closing(Replay(Path(tmp))) as r:
            record=stress(r)
            print("stress",record,flush=True)
            (out/"stress.json").write_text(json.dumps(record),encoding="utf8")


if __name__=="__main__":
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--seed",type=int,nargs="+",choices=SEEDS,default=SEEDS)
    parser.add_argument("--stress",action="store_true")
    args=parser.parse_args()
    run(args.output,args.seed,args.stress)
