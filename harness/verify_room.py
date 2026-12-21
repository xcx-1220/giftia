"""Exercise the private room, ephemeral transcription and browser handoff on fresh harness identities."""
from __future__ import annotations

from argparse import ArgumentParser
from datetime import timedelta
import json
from pathlib import Path
import shutil
import subprocess
import wave

from giftia.studio import Studio
from role_service import RoleService
from verify_stage4 import OWNER, GUEST, SOURCE, Lab, WebCheck, load_tokens, setup, uuid4, plan_browser
from verify_growth import add, MATERIAL
from voice_capture import MAX_BYTES, MIN_BYTES


def prepare(lab):
    setup(lab)
    svc = RoleService(lab.database, lab.root)
    try:
        hub = svc.hub
        then = (hub.clock.now() - timedelta(days=8)).replace(hour=15)
        b = Studio(hub._journal(then), hub._owner_mind(then))
        if not b.items:
            add(b, MATERIAL, title="书房的合成手稿")
        for i in range(7):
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
        "version", "revision", "phase", "energy", "hour", "bookmark", "draft", "project", "desk"}
    assert desk["revision"] == state["studioRevision"]
    assert set(desk["desk"]) == {"activity", "label", "season", "outfit", "object"}
    assert desk["desk"]["activity"] in ("read", "think", "write", "sort", "play", "rest")
    assert desk["desk"]["season"] in ("spring", "summer", "autumn", "winter")
    assert desk["desk"]["outfit"] in ("tide", "spring", "night")
    assert desk["desk"]["object"] in ("leaf", "ticket", "pencil", "riddle", "none")
    assert type(detail["projectsEnabled"]) is bool and type(detail["projectsPaused"]) is bool
    if project := desk["project"]:
        assert set(project) == {"title", "id", "hint"}
        public = next(p for p in detail["projects"] if p["id"] == project["id"])
        assert (project["title"], project["hint"]) == (public["title"], public["status"])
        for row in public["steps"]:
            if "quote" in row:
                item = next(i for i in detail["items"] if i["id"] == row["sourceId"])
                assert row["quote"] in item["readPages"][row["page"]-1]
        if public["canJoin"]:
            attempt = {"version": detail["version"], "action": "project_join", "id": project["id"],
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
                                 "version": joined["version"], "id": project["id"]})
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
    args = cli.parse_args()
    lab = Lab(SOURCE / ".stage1" / "room" / uuid4().hex[:10], args.gateway_port, args.model_port)
    prepare(lab)
    web = WebCheck(lab)
    with web.serve():
        boundary(web)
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
