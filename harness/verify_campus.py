"""Isolated, generated users only. Does not read any application secrets or use a model."""
from contextlib import closing, contextmanager
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from types import SimpleNamespace

from fixtures import seed
from role_service import RoleService, Conflict
from web_gateway import WebGateway, WebWorker
from web_campus import PREFIX
from release_config import COOKIE, Sessions, digest

OWNER = "synthetic-owner"
GUEST = "synthetic-guest"
TOKENS = {OWNER: "demo-principal-0850", GUEST: "demo-other-0709"}


class TestGateway(WebGateway):
    def log_request(self, *args):
        pass


@contextmanager
def fixture():
    with TemporaryDirectory(prefix="game-local-") as temp:
        root = Path(temp).resolve()
        lab = SimpleNamespace(root=root, database=root/"sim.db", upstream=None, live_relay=False)
        seed(lab.database)
        roles = RoleService(lab.database, root)
        with ThreadingHTTPServer(("127.0.0.1", 0), TestGateway) as server:
            server.tokens = TOKENS
            server.sessions = server.legacy = server.release = None
            server.worker = worker = WebWorker(lab, False, tuple(TOKENS), {}, None)
            roles.campus = worker.campus
            worker.publish_views(roles)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                yield server, roles
            finally:
                server.shutdown()
                thread.join()
                if maintenance := getattr(roles.hub, "_maintenance", None):
                    maintenance.close()
                roles.store.close()


def add_history(roles, topic, name="m1", private=True):
    kind, subject = ("private", "") if private else ("person", GUEST)
    who = OWNER if private else GUEST
    session = "i1-m-campus" if private else "i1-psynthetic-gu-campus"
    stamp = "2026-01-04T10:10:10+08:00"
    source = roles.store.add_message(session, 1, "user", topic, stamp, speaker_id=who, scope=kind, subject_id=subject, mid=name)
    memory = roles.store.add_memory(instance_no=1, created_ts=stamp, happened_ts=stamp, summary=topic,
                                    source_session=session, scope=kind, subject_id=subject, speaker_id=who)
    roles.store.annotate_memory(memory, "event", [{"id": source, "role": "user"}], origin="direct")
    return memory


def sample():
    return dict(version=1, name="合成搭档", day=2, phase="walk", bloom=4, leaves=2, at="bridge",
                place="bridge", extra=0, free=False, line=0, cover=0, water=1, picked=[], saves=[], photos=[],
                  flags={}, pages=[{"id": "tea", "title": "绝不能转发这段用户输入"}], log=[],
                  spring={"ep":12,"records":[{"names":["不可传递的名字"], "note":"行李签题字"}],
                          "room":{"day":2,"private":"晚班私信","past":[{"books":[8,10,4],"project":1},
                                                                  {"books":[3,11,2],"project":2}]}})


def exercise(server, roles):
    checks = []
    worker = server.worker
    route = worker.views[OWNER][0]

    def check(ok, name):
        if not ok:
            raise AssertionError(name)
        checks.append(name)

    def request(path=PREFIX, user=OWNER, data=None, expect=200, view=route, extra=None):
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=8)
        headers = {"X-Campus": "1", "Content-Type": "application/json", "X-Conversation": view}
        if user:
            headers["Authorization"] = "Bearer " + TOKENS[user]
        headers.update(extra or {})
        try:
            conn.request("POST" if data is not None else "GET", path,
                         body=json.dumps(data).encode() if data is not None else None, headers=headers)
            response = conn.getresponse()
            raw = response.read()
            if response.status != expect:
                raise AssertionError((path, expect, response.status, len(raw)))
            if response.getheader("Content-Type", "").startswith("application/json"):
                return json.loads(raw)
            return raw
        finally:
            conn.close()

    def change(operation, revision, updates=None, **kw):
        post = {"action": operation, "revision": revision}
        if updates is not None:
            post["changes"] = updates
        return request(data=post, **kw)

    request(user=None, expect=401)
    request(user=GUEST, expect=403)
    request("/campus/", GUEST, expect=403)
    request("/campus/src/story.js", None, expect=401)
    request(extra={"Origin":"https://elsewhere.invalid"}, expect=403)
    check(b"connection.js" in request("/campus/"), "asset gate")
    check(len(request("/campus/art/stamp.svg")) > 80, "asset lookup")
    request("/campus/tests/check.js", expect=404)
    check(request("/api/web/state")["campus"] and "campus" not in request("/api/web/state", GUEST), "partner access only")
    book = add_history(roles, "测试用户平时很喜欢读小说，原文代号白狐狸")
    add_history(roles, "测试访客喜欢学摄影", "m2", private=False)
    add_history(roles, "测试用户喜欢泡茶", "m3")
    add_history(roles, "测试用户想学弹琴", "m4")
    roles.store.mark_recalled("m4")
    check(request()["topics"] == [] and not request()["linked"], "opt in")
    start = request()["revision"]
    change("save", start, {"auto": sample()}, view="no-such-conversation", expect=409)
    change("save", start, {"auto": sample()}, user=GUEST, expect=403)
    change("save", start, {"evidence": []}, expect=400)
    change("save", start, {"auto": {"version": 1}}, expect=400)
    change("save", start, {"auto": {**sample(), "pages":[{"id":"invented"}]}}, expect=400)
    change("save", start, {"auto":sample()}, extra={"Content-Type":"text/plain"}, expect=415)
    before = roles.db.total_changes
    saved = change("save", start, {"auto": sample()})
    check(request()["store"]["auto"]["name"] == "合成搭档" and not saved["activity"], "isolated saved game")
    change("save", start, {"auto": sample()}, expect=409)
    linked = change("link", saved["revision"])
    check(set(linked["topics"]) == {"book", "tea"} and "白狐狸" not in str(linked), "evidence with withdrawal and guest filters")
    check("薄荷" in str(linked["activity"]) and "原文" not in str(linked), "closed activity list")
    check("育苗" in str(linked["activity"]) and "图书室" in str(linked["activity"])
          and not any(k in str(linked["activity"]) for k in ("不可传递", "题字", "私信")), "fixed spring and room labels")
    check(roles.db.total_changes == before, "no changes to character store")
    binding = roles.binding(OWNER)
    floor = roles.store.meta_get_int("handler_bound_msg_id")
    hint = worker.campus.recall(binding, floor, "江安慢信里我们做了什么？")
    check("图书室" in hint and "转发这段用户输入" not in hint and "合成搭档" not in hint, "no user strings in game context")
    check("薄荷" in worker.campus.recall(binding, floor, "还记得我们上次养的薄荷吗？"), "older specific episode")
    check("水岸来客" in worker.campus.recall(binding, floor, "还记得给小满选了哪本书吗？"), "implicit library cue")
    check(not worker.campus.recall(binding, floor, "嗨") and not worker.campus.recall(binding, floor, "忘掉江安")
          and not worker.campus.recall(binding, floor, "我在江安的明远湖散步")
          and not worker.campus.recall(binding, 300, "江安慢信"), "context scope")
    roles.store.forget_memory(book)
    check(request()["topics"] == ["tea"], "forgotten sources removed")

    class Model:
        def __init__(self, fn=None):
            self.fn = fn
            self.text = ""

        def turn(self, session, *args, **kw):
            self.text = roles.get_context(session)["system"]
            if self.fn:
                self.fn()
                self.fn = None
            return "在那款游戏里，你种过薄荷。"

    model = Model()
    roles.chat(OWNER, "demo-001", "江安慢信里我最近在做什么？", model)
    check("【《江安慢信》游戏手账】" in model.text, "ordinary partner chat integration")
    guest = Model()
    roles.chat(GUEST, "demo-002", "江安慢信呢？", guest)
    check("【《江安慢信》游戏手账】" not in guest.text, "never in guest chat")
    garden = {**sample(), "yard": dict(day=0, picks=[0], reports=[dict(sow=64, message="虚构原话")])}
    linked = change("save", linked["revision"], {"auto":garden})
    roles.chat(OWNER, "demo-yard", "还记得花圃第一周种了什么吗？", model)
    check("种了向日葵" in model.text and "虚构原话" not in model.text and "认领表" not in model.text,
          "weekly garden summary reaches partner context without private plot")
    roles.chat(GUEST, "demo-yard-guest", "还记得花圃第一周种了什么吗？", guest)
    check("种了向日葵" not in guest.text, "no garden context for guests")
    note = "下次想和你在窗边喝茉莉花茶，加桂花"
    roles.chat(OWNER, "demo-tea", note, model)
    roles.chat(OWNER, "demo-secret", "口令不要告诉别人，这句不要记录", model)
    data = request(data={"action": "choices"})
    check("store" not in data and "口令不要" not in str(data) and "demo-002" not in str(data)
          and data["prefs"] == {"tea": 1, "extra": 1}, "ordinary chat produces a fixed tea selection")
    target = next(item for item in data["choices"] if item["text"] == note)
    pin = dict(action="pin", revision=data["revision"], source=target["source"], place="tea",
               historyRevision=data["historyRevision"])
    request(data=pin, user=GUEST, expect=403)
    request(data=dict(pin, source=99999), expect=409)
    request(data=dict(pin, historyRevision="old"), expect=409)
    request(data=dict(pin, text="forged"), expect=400)
    pinned = request(data=pin)
    check(pinned["pin"]["text"] == note and note not in str(request()["store"]), "pin selected source only")
    with closing(worker.campus.connect()) as db:
        check(note not in str(db.execute("SELECT journal FROM campus_journal").fetchall()), "no chat copy in game database")
    roles.db.execute("UPDATE messages SET mid='test-note' WHERE id=?", (target["source"],))
    roles.db.commit()
    roles.store.mark_recalled("test-note")
    check(request()["pin"] is None and not request()["prefs"], "recalled message disappears with preferences")
    updated = {**sample(), "pages": [{"id":"tea","title":"茉莉花茶 · 桂花"}], "spring":{}}
    linked = change("save", pinned["revision"], {"auto":updated})
    old = worker.campus.recall(binding, floor, "还记得给小满的书吗？")
    check("以前玩过的分支" in old and "水岸来客" in old, "old branch after restore")
    check(not worker.campus.recall(binding, floor, "现实里我们一起喝茶那次是什么时候？"), "no merging real and game activity")
    check("桂花" in worker.campus.recall(binding, floor, "上次泡的是什么茶？"), "natural chat question")
    import campus_memory
    check(campus_memory.themes([(5,"我想要一杯茉莉花茶不要加糖"),(4,"喜欢红茶加方糖")])["prefs"] == {"tea":1,"extra":0}
          and not campus_memory.themes([(5,"不想再喝红茶了"),(4,"平时爱喝红茶")])["topics"],
          "newer refusal and sugar-free tea")
    page = next(x for x in linked["cards"] if "茉莉花茶" in x["detail"])
    key = "campus_f3fc7b67-a69e-4cf5-845d-21b4d8e19dbf"
    send = dict(action="send", revision=linked["revision"], requestId=key, text="记得那杯茶吗？")
    request(data=send, user=GUEST, expect=403)
    request(data=dict(send, revision="stale"), expect=409)
    request(data=dict(send, requestId="demo-001"), expect=400)
    request(data=send, expect=202)
    request(data=send, expect=202)
    job = worker.state.next()
    check(job["id"] == key and worker.state.next() is None, "one message on retried send")
    worker.run_job(job, roles, model)
    answer = request(data={"action":"reply", "requestId":key})
    check("茉莉花茶，加了桂花" in model.text and answer["status"] == "ready" and answer["reply"]
          and "store" not in answer and "items" not in answer, "in-game model sees the same shared event")
    check(any(i["id"] == key for i in request("/api/web/state")["items"]), "game turn visible in ordinary chat")
    request(data={"action":"reply", "requestId":"demo-001"}, expect=400)
    muted = request(data={"action":"forget", "revision":linked["revision"], "card":page["id"]})
    linked = change("save", muted["revision"], {"auto":updated})
    check("茉莉花茶" not in str(linked["cards"]) and "茉莉花茶" not in worker.campus.recall(binding, floor, "那杯茶呢？"),
          "single card remains muted on autosave")

    def relink():
        off = change("unlink", linked["revision"])
        change("link", off["revision"])

    # Identical facts under a new grant must not validate the old reply.
    try:
        roles.chat(OWNER, "demo-relink", "还记得上次养的薄荷吗？", Model(relink))
    except Conflict:
        pass
    else:
        raise AssertionError("replaced consent accepted a pending reply")
    linked = request()
    check(not roles.saved(OWNER, "demo-relink") and linked["linked"], "recheck consent after quick relink")

    def revoke():
        change("unlink", linked["revision"])
    try:
        roles.chat(OWNER, "demo-003", "江安慢信有什么？", Model(revoke))
    except Conflict:
        pass
    else:
        raise AssertionError("stale game context was committed")
    check(not roles.saved(OWNER, "demo-003") and not request()["linked"], "revoke before delivery")
    check(request()["store"]["auto"]["day"]==2, "unlink preserves save")
    request(data=dict(send, revision=request()["revision"]), expect=409)
    request(data={"action":"reply", "requestId":key}, expect=409)
    check("pin" not in str(request()["store"]) and not request()["cards"], "unlink clears notebook")
    current = change("link", request()["revision"])
    roles.store.state_set('harness_history_cut:' + json.dumps([1, "private", ""]), 1000)
    check(not request()["linked"], "history reset revokes link")
    change("erase", current["revision"])
    check(request()["store"] == {}, "clear isolated game")
    change("save", request()["revision"], {"auto":sample()})
    roles.hub.set_handler_id(GUEST)
    request(expect=409)
    worker.publish_views(roles)
    request(expect=403, view=worker.views[OWNER][0])
    check(request(user=GUEST, view=worker.views[GUEST][0])["store"] == {}, "new partner gets no prior save")
    print(json.dumps({"status":"PASS", "checks":checks}))


def sessions(server):
    # Production-style sessions with an independent credential set and a loopback-only virtual host.
    host = "game.test"
    base = "https://" + host
    server.release = SimpleNamespace(host=host, origin=base)
    passwords = {OWNER:"a"*43, GUEST:"b"*43}
    server.sessions = Sessions(server.worker.lab.root / "web-sessions.db",
                               {k:digest(v) for k,v in passwords.items()}, OWNER)

    def post(path, data=None, session="", origin=base, expect=200):
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=8)
        headers = {"Host":host, "Origin":origin, "X-Forwarded-Proto":"https", "X-Campus":"1",
                   "Content-Type":"application/json", "Cookie":session}
        try:
            conn.request("POST" if data else "GET",path, json.dumps(data).encode() if data else None, headers)
            r = conn.getresponse()
            r.read()
            if r.status != expect:
                raise AssertionError((path,r.status,expect))
            return (r.getheader("Set-Cookie") or "").split(";")[0]
        finally:
            conn.close()

    owner = post("/api/web/login", {"token":passwords[OWNER]})
    guest = post("/api/web/login", {"token":passwords[GUEST]})
    assert owner.startswith(COOKIE+"=") and guest != owner
    post(PREFIX, session=owner)
    post(PREFIX, session=guest, expect=403)
    post(PREFIX, session=owner, origin="https://not-game.test", expect=403)
    post("/campus/", session=owner)
    post("/campus/", session=guest, expect=403)
    post("/api/web/logout", {"test":True}, session=owner)
    post(PREFIX, session=owner, expect=401)
    print("Release session and origin checks passed.")


def check_weekends():
    from campus_memory import DISHES, cards, sync, recall, themes
    assert themes([(1, "我想和你一起做番茄炒蛋")])["prefs"] == {"meal": 3}
    for code in range(256):
        choices = [{"dish": (i+code)%9, "pick": (code >> i) & 1, "text": "私有餐桌"}
                   for i in range(8)]
        save = {"weekend": {"past": choices}}
        ledger = {}
        sync(ledger, save)
        assert len(cards(ledger)) == 8
        assert "私有餐桌" not in str(ledger) and "水开之前" not in str(ledger)
        answer = recall(ledger, "第一个周六一起做了什么？")
        assert DISHES[code%9] in answer and "第二个周六" not in answer
        ledger["story"] = True
        sync(ledger, save)
        assert len(cards(ledger)) == 16
        assert ("两条鱼的湖" if code & 128 else "水开之前") in str(ledger)
    print("256 kitchen routes and the two sharing scopes passed.")


def check_yard():
    from campus_memory import CROPS, CRAFTS, YARD_STORY, cards, sync, recall, themes
    run = subprocess.run(["node", str(Path(__file__).resolve().parents[1]/"game/tests/yard.js"), "--journal"],
                         check=True, encoding="utf-8", stdout=subprocess.PIPE)
    results = json.loads(run.stdout)
    assert tuple(results["crops"]) == CROPS and tuple(results["crafts"]) == CRAFTS
    assert results["chapters"] == [c[0] for c in YARD_STORY]
    for point in results["saved"]:
        ledger = {}
        point["yard"]["message"] = "这行不要传递"
        sync(ledger, point)
        assert "这行不要传递" not in str(ledger)
        assert not any(c["kind"] == "plot" for c in cards(ledger))
        ledger["story"] = True
        sync(ledger, point)
        assert len([c for c in cards(ledger) if c["kind"] == "plot"]) == 13
        assert point["end"] in recall(ledger, "窗下有块地的结局是什么？")
    assert themes([(3, "下次想和你种向日葵")])["prefs"]["crop"] == 6
    assert not themes([(4, "不想种向日葵"), (3, "想种向日葵")])["prefs"]
    assert not themes([(4, "我同学想种向日葵"), (3, "游戏里想种向日葵")])["prefs"]
    ledger = {}
    s = dict(yard=dict(day=8, picks=[0, 1], reports=[{"sow": 64}, {"made":16, "rain":2, "help":1}]))
    sync(ledger, s)
    assert len(cards(ledger)) == 2
    answer = recall(ledger, "还记得花圃第二周的事吗？")
    assert "窗边香囊" in answer and "向日葵" not in answer
    muted = cards(ledger)[0]["id"]
    s["yard"]["reports"][1]["cut"] = 6
    sync(ledger, s)
    assert len(cards(ledger)) == 2 and cards(ledger)[0]["id"] == muted
    ledger.update(muted=[muted], cards=ledger["cards"][:-1])
    sync(ledger, s)
    assert "窗边香囊" not in recall(ledger, "江安慢信花圃第2周")
    sync(ledger, dict(yard=dict(day=80, picks=[False, "bad"], reports=[dict(sow=-1, cut="3", help=True)])))
    assert not ledger["current"]
    print("84 rain maps, 336 days, 4 endings, 8 crafts, shared weekly pages and withdrawal passed.")


def check_plot():
    import campus_memory
    run = subprocess.run(["node", str(Path(__file__).resolve().parents[1]/"game/tests/spring-branches.js"), "--journal"],
                         check=True, encoding="utf-8", stdout=subprocess.PIPE)
    routes = run.stdout.splitlines()
    assert json.loads(routes[-1])["paths"] == len(routes)-1 == 648
    for line in routes[:-1]:
        path = json.loads(line)
        state = dict(flags=path["flags"], spring=dict(ep=12, start={"rel":path["rel"]}, room=path["room"]))
        cards = list(campus_memory.describe(state, story=True).values())
        assert [c["title"] for c in cards if c["kind"] == "plot"][-2:] == [path["summer"], path["lamp"]]
    print("648 story outcomes match the game.")


if __name__ == "__main__":
    check_weekends()
    if "--routes" in sys.argv:
        check_yard()
        check_plot()
    with fixture() as (server, roles):
        if "--browser" in sys.argv:
            add_history(roles, "平时喜欢看小说和读书")
            class BrowserModel:
                context = ""
                tea_seen = yard_seen = False

                def turn(self, session, text, **opts):
                    self.context = roles.get_context(session)["system"]
                    summary = [s for s in self.context.splitlines() if s.startswith("〔当前故事·花圃第一周〕")]
                    if any("汐音收下了拼贴画窗边香囊" in row and "向日葵" in row for row in summary):
                        self.yard_seen = True
                        return "在《江安慢信》里，第一周种过向日葵，窗边香囊那张小画挂我这边啦。"
                    if "茉莉花茶，加了桂花" in self.context:
                        self.tea_seen = True
                        return "记得呀。在江安慢信里，那杯茉莉花茶加了桂花。"
                    return "那就到窗边坐吧。"

            model = BrowserModel()
            roles.chat(OWNER, "demo-garden", "下次想和你种向日葵", model)
            roles.chat(OWNER, "demo-note", "下次想和你在窗边喝茉莉花茶，加桂花", model)
            worker = server.worker
            with subprocess.Popen(["node", str(Path(__file__).resolve().parents[1]/"game/tests/server.js"),
                                   str(server.server_port)]) as browser:
                while browser.poll() is None:
                    worker.wake.clear()
                    if job := worker.state.next():
                        worker.run_job(job, roles, model)
                        worker.publish_views(roles)
                    else:
                        worker.wake.wait(.15)
                if browser.returncode:
                    raise SystemExit(browser.returncode)
                if not model.tea_seen or not model.yard_seen:
                    raise AssertionError("Expected tea and flower bed details to reach the role")
        else:
            exercise(server, roles)
    if "--browser" not in sys.argv:
        with fixture() as (server, roles):
            sessions(server)
