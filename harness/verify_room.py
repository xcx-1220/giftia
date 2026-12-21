"""Exercise the private room, ephemeral transcription and browser handoff on fresh harness identities."""
from __future__ import annotations

from argparse import ArgumentParser
from datetime import timedelta
import json
from io import BytesIO
from urllib.request import Request
from pathlib import Path
import shutil
import subprocess
import wave

from giftia.studio import Studio
from giftia import crafts
from giftia.hobbies import ACTIVITY, OBJECTS
from role_service import RoleService
from verify_stage4 import OWNER, GUEST, SOURCE, Lab, WebCheck, load_tokens, setup, uuid4, plan_browser
from verify_growth import add, MATERIAL
from voice_capture import MAX_BYTES, MIN_BYTES
from verify import OPENER


def prepare(lab, *, hobbies=False):
    setup(lab)
    svc = RoleService(lab.database, lab.root)
    try:
        hub = svc.hub
        days = 155 if hobbies else 7
        then = (hub.clock.now() - timedelta(days=days+1)).replace(hour=15)
        b = Studio(hub._journal(then), hub._owner_mind(then))
        if hobbies:
            b.set_decision_seed(123)
        if not b.items:
            add(b, MATERIAL, title="书房的合成手稿")
        for i in range(days):
            hub.advance_daily_life(then+timedelta(days=i))
    finally:
        svc.store.close()
    plan_browser(lab)


def boundary(check):
    state = check.state()
    guest = check.state(GUEST)
    assert "studioRevision" not in guest and not any(guest[k] for k in ("speechInput", "voiceEnabled", "voiceCandidate"))
    for route in ("/room", "/studio"):
        check.api(route, identity=GUEST, view=guest["conversation"], code=403)
        check.api(route, view="previous", code=409)
    view = state["conversation"]
    desk = check.api("/room", view=view)
    detail = check.api("/studio", view=view)
    assert desk["version"] == detail["version"] and set(desk) == {
        "version", "revision", "phase", "energy", "hour", "bookmark", "draft", "project", "desk",
        "shelf", "trail", "keepsakesEnabled", "keepsake"}
    assert desk["keepsake"] == detail["keepsake"] and desk["keepsakesEnabled"] == detail["keepsakesEnabled"]
    assert len(desk["shelf"]) <= 4
    for title in desk["shelf"]:
        assert set(title) == {"id", "title", "pages", "myPage", "read"}
        match = next(i for i in detail["items"] if i["id"] == title["id"])
        assert title["title"] == match["title"] and 0 <= title["myPage"] <= title["pages"]
    assert desk["revision"] == state["studioRevision"]
    assert set(desk["desk"]) == {"activity", "label", "season", "outfit", "object"}
    assert desk["desk"]["activity"] in ("read", "think", "write", "sort", "play", "rest", *ACTIVITY.values())
    assert desk["desk"]["season"] in ("spring", "summer", "autumn", "winter")
    assert desk["desk"]["outfit"] in ("tide", "spring", "night")
    assert desk["desk"]["object"] in ("leaf", "ticket", "pencil", "riddle", "none", *OBJECTS.values())
    assert type(detail["projectsEnabled"]) is bool and type(detail["projectsPaused"]) is bool
    assert type(detail["hobbiesEnabled"]) is bool and type(detail["hobbiesPaused"]) is bool
    if project := desk["project"]:
        public = next(p for p in detail["projects"] if p["id"] == project["id"])
        assert (project["title"], project["hint"]) == (public["title"], public["status"])
        if public["kind"] in crafts.KINDS:
            expected = {"title", "id", "hint", "kind", "number", "pinned"}
            assert project["kind"] == public["kind"] and type(project["pinned"]) is bool and not public["canJoin"]
            assert project["pinned"] == bool(public["pinned"])
            if project["number"]:
                expected.add("artifact")
                draft = next(s for s in public["steps"] if s.get("version") == project["number"])
                assert project["artifact"] == draft["artifact"] and crafts.valid(project["artifact"], project["kind"])
                assert desk["desk"]["object"] == OBJECTS[public["kind"]]
            assert set(project) == expected
        else:
            assert set(project) == {"title", "id", "hint"}
        # A newly made piece on the desk must not displace the older collaboration checks.
        public = next((p for p in detail["projects"] if p["canJoin"]), public)
        for row in public["steps"]:
            if "quote" in row:
                item = next(i for i in detail["items"] if i["id"] == row["sourceId"])
                assert row["quote"] in item["readPages"][row["page"]-1]
        if public["canJoin"]:
            attempt = {"version": detail["version"], "action": "project_join", "id": public["id"],
                       "text": "书房接口的合成接句"}
            check.api("/studio", data=attempt, view=view, code=400)
            attempt["consent"] = True
            check.api("/studio", identity=GUEST, data=attempt, view=guest["conversation"], code=403)
            joined = check.api("/studio", data=attempt, view=view)
            check.api("/studio", data=attempt, view=view, code=409)
            assert attempt["text"] in str(joined["projects"])
            assert attempt["text"] not in str(check.api("/room", view=view))
            assert joined["revision"] == check.state()["studioRevision"] != detail["revision"]
            restored = check.api("/studio", view=view, data={"action": "project_withdraw",
                                 "version": joined["version"], "id": public["id"]})
            assert restored["projects"] == detail["projects"] and attempt["text"] not in str(restored)
            assert restored["version"] != detail["version"]
            check.api("/studio", data=attempt, view=view, code=409)
            hidden = check.api("/studio", view=view, data={"action": "projects", "allow": False,
                               "version": restored["version"]})
            assert hidden["projects"] == [] and not hidden["projectsEnabled"]
            empty = check.api("/room", view=view)
            assert empty["project"] is None and empty["desk"]["object"] == "none"
            shown = check.api("/studio", view=view, data={"action": "projects", "allow": True,
                              "version": hidden["version"]})
            assert shown["projects"] == detail["projects"]
    for slot in ("bookmark", "draft"):
        ref = desk[slot]
        assert ref and set(ref) == {"title", "id", "step", "hint"}, slot
        entry = next(item for item in detail["items"] if item["id"] == ref["id"])
        step = entry["steps"][ref["step"]]
        if slot == "bookmark":
            assert step["quote"] in entry["readPages"][step["page"]-1]
        else:
            assert step["kind"] in ("story", "poem") and step["text"]
    mic = {"Content-Type":"application/octet-stream", "X-Mic-Consent":"transcribe-once"}
    silent = bytes(MIN_BYTES)
    warm = {"prepare": "once"}
    check.api("/mic-ready", identity=GUEST, data=warm, view=guest["conversation"], code=403)
    check.api("/mic-ready", data=warm, view="previous", code=409)
    check.api("/mic-ready", data={"text": "not an utterance"}, view=view, code=403)
    check.api("/listen", identity=GUEST, data=silent, headers=mic, view=guest["conversation"], code=403)
    check.api("/listen", data=silent, headers=mic, view="previous", code=409)
    check.api("/listen", data=silent, headers={"Content-Type":mic["Content-Type"]}, view=view, code=403)
    check.api("/listen", data=silent, headers={**mic, "Content-Type":"audio/wav"}, view=view, code=400)
    check.api("/listen", data=silent, headers={**mic, "Origin":"https://test.invalid"}, view=view, code=403)
    for n in (MIN_BYTES-2, MIN_BYTES+1):
        check.api("/listen", data=bytes(n), headers=mic, view=view, code=400)
    # Reject oversized headers before reading a body. Sending the whole rejected body can reset
    # the Windows client socket while the HTTP 400 is still in flight.
    check.api("/listen", data=b"", headers={**mic, "Content-Length": str(MAX_BYTES+2)}, view=view, code=400)
    if state["speechInput"]:
        assert check.api("/mic-ready", data=warm, view=view) == {}
        transcript = check.api("/listen", data=silent, headers=mic, view=view)
        assert not transcript["text"] and transcript["uncertain"]
    else:
        check.api("/listen", data=silent, headers=mic, view=view, code=503)
    assert state["items"] == check.state()["items"]
    print('PASS revocable references, participant isolation, stale conversation, payload, consent and silence')


def voice_boundary(check, version="r6"):
    owner, guest = check.state(), check.state(GUEST)
    assert all(owner[k] and not guest[k] for k in ("voiceEnabled", "voiceCandidate", "voiceFifth", "voiceSixth"))
    if version == "r8":
        assert owner["voiceEighth"] and not guest["voiceEighth"]
    if version in ("r7", "r8"):
        assert owner["voiceSeventh"] and not guest["voiceSeventh"]
    view = owner["conversation"]
    key, token = "spoken-test", uuid4().hex
    stopped = {"voice": version, "stop": token}
    for data in (stopped, {"preview": True, "voice": version}):
        check.api("/voice", identity=GUEST, data=data, view=guest["conversation"], code=403)
        check.api("/voice", data=data, view="previous", code=409)
    check.api("/voice", data={**stopped,"text":"不接受任意文本。"}, view=view, code=400)

    def listen(data):
        url = f"http://127.0.0.1:{check.lab.gateway_port}/api/web/voice"
        headers = {"Authorization": "Bearer "+load_tokens(check.lab.root)[OWNER], "Content-Type":"application/json",
                   "X-Conversation":view}
        with OPENER.open(Request(url, json.dumps(data).encode(), headers), timeout=35) as res:
            assert res.status == 200 and res.headers.get_content_type()=="audio/wav"
            assert "no-store" in res.headers["Cache-Control"]
            blob = res.read()
        with wave.open(BytesIO(blob)) as w:
            assert (w.getnchannels(),w.getframerate(),w.getsampwidth())==(1,24000,2) and w.getnframes()>1200
        return blob

    sample = listen({"voice":version, "preview":True})
    assert not check.state()["items"]
    check.send(key,"网页验收的普通消息。")
    check.wait(key,"ready",timeout=40)
    request = {"id":key, "part":0, "voice":version, "playback":token}
    assert check.api("/voice",data=stopped, view=view)=={}
    check.api("/voice",data=request,view=view,code=409)
    if version in ("r7", "r8"):
        earlier = listen({**request, "voice": "r7" if version == "r8" else "r6"})
        assert earlier
        check.api("/voice",data=request,view=view,code=409)
    reply = listen({**request,"playback":uuid4().hex})
    assert sample != reply and len(check.state()["items"]) == 1
    print("PASS", version.upper(), "HTTP preview, isolation, no-store, stop before prefetch, playback of committed reply",
          len(sample),len(reply))


def hobby_boundary(check):
    view = check.state()["conversation"]
    detail = check.api("/studio", view=view)
    hobby = next(p for p in detail["projects"] if p.get("kept"))
    assert not hobby["canJoin"]
    attempt = dict(version=detail["version"], action="project_pin", id=hobby["id"], number=1)
    guest = check.state(GUEST)
    check.api("/studio", identity=GUEST, data=attempt, view=guest["conversation"], code=403)
    for fields in ({"number": True}, {"number": 4}, {"artifact": {"type": "weave"}}):
        check.api("/studio", data={**attempt, **fields}, view=view, code=400)
    pinned = check.api("/studio", data=attempt, view=view)
    check.api("/studio", data=attempt, view=view, code=409)
    room = check.api("/room", view=view)
    assert room["project"]["id"] == hobby["id"] and room["project"]["pinned"]
    assert room["project"]["artifact"] == next(s for s in hobby["steps"] if s.get("version") == 1)["artifact"]
    assert room["desk"]["object"] == OBJECTS[hobby["kind"]]
    hidden = check.api("/studio", view=view, data={"action": "project_hobbies", "allow": False,
                                                   "version": pinned["version"]})
    assert not hidden["hobbiesEnabled"] and not any(p["kind"] in crafts.KINDS for p in hidden["projects"])
    assert hobby["id"] not in str(check.api("/room", view=view))
    check.api("/studio", view=view, data={**attempt, "version": hidden["version"]}, code=409)
    restored = check.api("/studio", view=view, data={"action": "project_hobbies", "allow": True,
                                                     "version": hidden["version"]})
    assert restored["projects"] == pinned["projects"]
    clear = check.api("/studio", view=view, data={**attempt, "number": 0, "version": restored["version"]})
    assert clear["projects"] == detail["projects"]
    print("PASS local craft versions, desk pin, guest isolation, stale controls, pause and resume")


def reading_boundary(check):
    view, guest = check.state()["conversation"], check.state(GUEST)["conversation"]
    s = check.api("/studio", view=view)
    text = (MATERIAL * (60_000 // len(MATERIAL) + 1))[:60_000]
    upload = dict(action="add", title="雨天的合成手稿", consent=True, text=text, version=s["version"])
    for changes in (dict(action="reading_talk"), dict(text=text+"。"), dict(consent=False)):
        check.api("/studio", view=view, data={**upload, **changes}, code=400)
    check.api("/studio", identity=GUEST, view=guest, data=upload, code=403)
    check.api("/studio", view="previous", data=upload, code=409)
    received = check.api("/studio", view=view, data=upload)
    item = received["items"][-1]
    assert item["pages"] > 5 and item["reading"]["partner"] == 0
    assert not item["reading"]["canAuthor"]
    sent = dict(id=item["id"], version=received["version"], page=item["pages"], action="reading_mark")
    check.api("/studio", view=guest, identity=GUEST, data=sent, code=403)
    mark = check.api("/studio", view=view, data=sent)
    check.api("/studio", view=view, data=sent, code=409)
    it = mark["items"][-1]
    assert it["reading"]["partner"] == it["pages"] and it["reading"]["together"] == 0
    assert it["read"] == item["read"]
    ask = {**sent, "version":mark["version"], "topic":"pause", "action":"reading_talk"}
    check.api("/studio", view=view, data=ask, code=400)
    deleted = check.api("/studio", view=view, data=dict(id=it["id"], version=mark["version"], action="remove"))
    assert item["id"] not in str(deleted)
    assert item["id"] not in str(check.api("/room", view=view))
    print("PASS 60,000-character reader, independent bookmark, permission, spoiler and removal")


def browser(lab, blind, rounds, browser_name, greeting=None):
    wav = (greeting or blind / "combined/00.wav").resolve(strict=True)
    with wave.open(str(wav)) as f:
        duration = int(f.getnframes()*1000/f.getframerate())
    fixture = {"port":lab.gateway_port, "owner":load_tokens(lab.root)[OWNER], "rounds":rounds,
               "wav":str(wav), "duration":duration}
    if greeting:
        replies = ["我把那一页折起来了。", "窗边的纸船还在呢。", "你先挑一张明信片吧。", "我在呢。"]
        fixture["timing"] = replies
        actions = [{"match": "我回来了", "text": text} for text in replies * 2]
        actions.append({"match":"一会儿我还有话说。", "text":"这段话等你说完再读。", "delay":2.1})
        (lab.root / "mock-script.json").write_text(json.dumps({"actions":actions}), encoding="utf8")
    else:
        fixture["long"] = str((blind / "combined/03.wav").resolve(strict=True))
    snippet = (SOURCE / "verify_room_browser.js").read_text(encoding="utf8")
    source = lab.root / "test-room.js"
    source.write_text(snippet.replace('"__ROOM_FIXTURE__"', json.dumps(fixture)), encoding="utf8")
    command = [shutil.which("playwright-cli"), "-s=room-"+lab.root.name]
    try:
        def run(*args):
            return subprocess.run([*command, *args], cwd=lab.root, timeout=170, capture_output=True, check=True).stdout
        run("open", f"http://127.0.0.1:{lab.gateway_port}", "--browser="+browser_name)
        run("snapshot")
        value = json.loads(run("--raw", "run-code", "--filename", source.name))
        assert value["status"] == "PASS"
        if greeting:
            assert len(value["times"]) == 8 and value["overlapSilent"]
        else:
            assert value["rounds"] == rounds and value["p95Ms"] <= 250
        print(value)
        (lab.root/"browser-result.json").write_text(json.dumps(value),encoding="utf8")
    finally:
        subprocess.run(command+["close"], cwd=lab.root, timeout=20)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--blind", type=Path, help="Also run real browser with the two synthetic WAV files from study")
    cli.add_argument("--timing", action="store_true", help="Measure release to browser playing with local scripted replies")
    cli.add_argument("--rounds", type=int, default=32)
    cli.add_argument("--browser", default="msedge")
    cli.add_argument("--gateway-port", type=int, default=19176)
    cli.add_argument("--model-port", type=int, default=19177)
    cli.add_argument("--hobbies", action="store_true", help="Replay real local craft steps on synthetic data")
    cli.add_argument("--sixth",action="store_true",help="Require installed R3–R6 readers. Check private playback over HTTP.")
    cli.add_argument("--seventh",action="store_true",help="Check R7 and isolated stops on installed R3–R7.")
    cli.add_argument("--eighth", action="store_true", help="Require R8, separate stops and public/private isolation.")
    cli.add_argument("--tenth",action="store_true",help="Include long text HTTP and consent checks.")
    args = cli.parse_args()
    if (args.sixth or args.seventh or args.eighth) and (args.blind or args.timing):
        cli.error("Use a fresh reader fixture for voice boundary tests")
    folder = SOURCE / ".stage1" / "room" / uuid4().hex[:10]
    if args.eighth:
        folder = SOURCE / ".stage1" / "eleventh-20261221" / ("room-web-" + uuid4().hex[:10])
    elif args.seventh or args.tenth:
        folder = SOURCE / ".stage1" / "tenth-20261221" / ("room-web-" + uuid4().hex[:10])
    elif args.hobbies:
        folder = SOURCE / ".stage1" / "ninth-20261221" / ("projects-web-" + uuid4().hex[:10])
    lab = Lab(folder, args.gateway_port, args.model_port)
    prepare(lab, hobbies=args.hobbies)
    web = WebCheck(lab)
    with web.serve():
        boundary(web)
        if args.hobbies:
            hobby_boundary(web)
        if args.tenth:
            reading_boundary(web)
        if args.eighth or args.seventh or args.sixth:
            voice_boundary(web, "r8" if args.eighth else "r7" if args.seventh else "r6")
        if args.blind or args.timing:
            state = web.state()
            assert state["speechInput"] and state["voiceCandidate"], "Install both local voice packages"
            web.send("voice-fixture", "网页验收的普通消息。")
            web.wait("voice-fixture", "ready", timeout=40)
            if args.blind:
                browser(lab, args.blind, args.rounds, args.browser)
                assert not [i for i in web.state()["items"] if i["id"] != "voice-fixture"]
            if args.timing:
                import web_voice
                greeting = lab.root / "greeting.wav"
                try:
                    greeting.write_bytes(web_voice.synthesize("我回来了。", {"expression": "calm"}))
                finally:
                    web_voice.READER.close()
                browser(lab, None, 0, args.browser, greeting)
                assert len(web.state()["items"]) == 10
