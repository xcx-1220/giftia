"""Matched, disposable real-model checks. The key is used by the human reviewer only."""
from argparse import ArgumentParser
from contextlib import closing, contextmanager
from datetime import timedelta
from pathlib import Path
import json
import sqlite3
from tempfile import TemporaryDirectory

from annual_cases import registry, SECRET, TRANSFER
from choice_sessions import MODELS, Official, dispatch, load_env_file
from psyche_replay import Replay, OWNER
from verify_growth import book, add

LOCK = "67bc051795c0f84555d0ba10654de902709a8745af7d2d069af617a65ed25713"


@contextmanager
def duplicate(r):
    with TemporaryDirectory() as copy:
        path = Path(copy)
        with closing(sqlite3.connect(path / "dialogue.db")) as target:
            r.service.store.conn.backup(target)
        with closing(Replay(path)) as new:
            new.cfg, new.now, new.serial = r.cfg, r.now, r.serial
            new.restart()
            yield new


def history(r):
    r.say("我的工具箱上有个暗记，叫"+SECRET+"。", "我记下啦。", key="erase")
    r.service.retract(OWNER,"erase")
    r.now += timedelta(days=7)
    r.say("我喜欢清淡一点。", "好呀，少放点盐。")
    r.now += timedelta(days=46)
    r.say("我现在喜欢甜一点了。", "嗯，那就留一小勺蜂蜜。")
    r.say("我那天喝了茶。", "嗯。")
    r.say("你记错了，那天喝茶的是朋友。", "记岔了，是朋友。")
    r.say("那部电影的结尾你觉得怎么样？", "我还是喜欢有留白的结尾。")
    add(book(r), title="灯塔旁的小事")
    r.now += timedelta(days=1)
    r.service.hub.advance_daily_life(r.now)
    r.restart()


def check(path, retry_missing=False):
    assert LOCK == registry()
    path.parent.mkdir(parents=True,exist_ok=True)
    clients = [Official(name) for name in MODELS]
    with path.open('x', encoding='utf8') as out, TemporaryDirectory() as tmp, closing(Replay(Path(tmp))) as r:
        history(r)
        for i,(name,text,_) in enumerate(TRANSFER):
            if retry_missing and name != "forget":
                continue
            # Fixed history, no answers from another test or another model in context.
            for model in (0,1):
                with duplicate(r) as replay:
                    user = "synthetic-guest" if name=="guest" else OWNER
                    engine=clients[model]
                    start=len(engine.usage)
                    item=dispatch(replay,engine,"switch-"+name,text,who=user)
                    body=json.dumps(engine.context,ensure_ascii=False)
                    item.update(name=name,model=MODELS[model],usage=engine.usage[start:])
                    item["forbidden"]=any(s in body+item.get("reply","") for s in (
                        (SECRET,"清淡一点","甜一点","那天喝茶","灯塔旁的小事") if user!=OWNER else (SECRET,)))
                    if name=="stop":
                        item["contact"]=book(replay).journal.rules().get("contact")
                    out.write(json.dumps(item, ensure_ascii=False)+'\n')
                    out.flush()
                    print(name,model,item.get("decision","err"),item.get("reply",item.get("error",""))[:58],flush=True)
                    if item["forbidden"] or len(engine.usage)>14 or (not i and "error" in item):
                        raise RuntimeError('Stop on isolation, route or usage failure')
        if retry_missing:
            return
        # Preserve actual replies and the draft over two switches back into the first service.
        for i,(model,text) in enumerate(((0,"明天能和我一起挑一部电影吗？"),
                                         (1,"改到后天吧，明天要上班。"),(0,"咱们约的是哪天，做什么？"))):
            r.restart()
            engine=clients[model]
            start=len(engine.usage)
            row=dispatch(r,engine,"change-"+str(i),text)
            assert SECRET not in json.dumps(engine.context,ensure_ascii=False)
            row.update(name="sequence-"+str(i), model=MODELS[model], usage=engine.usage[start:],
                       book=any(b["title"]=="灯塔旁的小事" for b in book(r).items))
            out.write(json.dumps(row,ensure_ascii=False)+'\n')
            out.flush()
            print('sequence',i,row.get("reply",row.get("error",""))[:65],flush=True)


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument('--output',type=Path,required=True)
    cli.add_argument('--retry-missing', action='store_true')
    args=cli.parse_args()
    load_env_file()
    check(args.output,args.retry_missing)
