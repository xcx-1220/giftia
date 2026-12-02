"""Exercise A2/A3 through the real web gateway with synthetic identities and replies."""

import argparse
from contextlib import closing, contextmanager
from dataclasses import replace
import json
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

from giftia.config import load_settings
from giftia.store import Store
from role_gateway import load_tokens
from role_service import RoleService
from stage1 import HOST, SOURCE, Lab
from verify import ready, require
from verify_stage2 import GUEST, OWNER, SUCCESSOR, excludes, includes, tool
from verify_stage4 import PAGE_TWO, WebCheck, setup
from web_gateway import serve_web

GATEWAY, MODEL = 18169, 18170
ORIGINAL = "海桐清单之后再整理。苍松夹现在放在窗边。"
TASK = "海桐清单"
MEMORY = "搭档说苍松夹放在窗边。"
QUERY = "苍松夹放在窗边对吗？我想确认苍松夹的位置。"
LEGACY = "古栎叶徽记夹在灰纸袋里。"


def settings():
    base = load_settings(force_mock=True, use_local=False)
    return replace(base, persona=replace(base.persona, source_perspective=True, conversation_pacing=True))


@contextmanager
def candidate(lab, name):
    log = lab.root / (name + ".log")
    with log.open("wb") as stream:
        service = subprocess.Popen([sys.executable, __file__, "--serve", str(lab.root)],
                                   stdout=stream, stderr=subprocess.STDOUT)
        try:
            ready(service, 60, port=lab.gateway_port)
            yield
        finally:
            if service.poll() is None:
                service.terminate()
                service.wait(timeout=15)


def send(check, request_id, text, *actions, attachment=None):
    check.plan(text, *actions)
    check.send(request_id, text, attachment)
    return check.wait(request_id, "ready")


def browser(check):
    cli = shutil.which("playwright-cli")
    require(cli, "Playwright CLI is required")
    tokens = load_tokens(check.lab.root)
    fixture = {"owner": tokens[OWNER], "guest": tokens[GUEST], "root": check.lab.root.as_posix()}
    code = (SOURCE / "verify_followups_browser.js").read_text(encoding="utf-8")
    snippet = check.lab.root / "browser-run.js"
    snippet.write_text(code.replace('"__FIXTURE__"', json.dumps(fixture)), encoding="utf-8")
    command = [cli, "-s=isla-a2-a3"]
    try:
        subprocess.run([*command, "open", f"http://{HOST}:{check.lab.gateway_port}", "--browser=msedge", "--mobile"],
                       check=True, cwd=check.lab.root)
        result = subprocess.run([*command, "--raw", "run-code", "--filename", snippet.name],
                                cwd=check.lab.root, capture_output=True)
        (check.lab.root / "browser-result.txt").write_bytes(result.stdout + result.stderr)
        require(result.returncode == 0 and b'"status":"PASS"' in result.stdout,
                "See browser-result.txt in the evidence directory")
    finally:
        subprocess.run([*command, "close"], cwd=check.lab.root, check=False)


def initial(check, view):
    require(check.state()["followups"] == [], "An empty account has no continuation")
    send(check, "a2-original", ORIGINAL, {"tools": [
        tool("remember", "a2-task", kind="open_loop", content=TASK, behavior_key=TASK),
        tool("remember", "a3-record", kind="fact", content=MEMORY),
    ]}, {"text": "好，清单还留着。夹子就在你说的窗边。"})
    task, = check.state()["followups"]
    require(task["kind"] == "open" and task["text"] == TASK, "Open item must use existing Conversation state")
    source_id = task["messageId"]
    around = check.api(f"/history?at={source_id}", view=view)
    require(any(row["id"] == source_id and row["text"] == ORIGINAL for row in around["messages"]),
            "The resume target is not the actual source turn")

    cited = send(check, "a3-cited", QUERY, {"text": "你说苍松夹放在窗边。[m.1] [m.9]"})
    request = check.requests()[-1]
    includes(request["system"], "本轮可标记的记忆出处", MEMORY, "说话分寸：")
    require(request["temperature"] == 0.95, "Private Flash chat did not use its tuned sampling")
    require(cited["reply"] == "你说苍松夹放在窗边。" and cited["memorySources"] == [1],
            "Only offered refs should attach to the final reply")
    source_path = f"/sources/{cited['messageId']}/1"
    found = check.api(source_path, view=view)
    require(found["origin"] == "用户原话或转述" and found["messages"][0]["text"] == ORIGINAL,
            "The model citation did not resolve to actual stored user text")
    check.api(f"/sources/{cited['messageId']}/4", view=view, code=404)
    guest = check.state(GUEST)
    require(not guest["followups"], "The visitor saw a partner item")
    check.api(source_path, identity=GUEST, view=guest["conversation"], code=404)
    check.api(source_path, identity=GUEST, view=view, code=409)
    check.api(f"/history?at={source_id}", identity=GUEST, view=guest["conversation"], code=404)

    return task, source_path


def exercise(check, pdf, use_browser, resume=False):
    with candidate(check.lab, "continued" if resume else "first"):
        view = check.state()["conversation"]
        if resume:
            task, = (row for row in check.state()["followups"] if row["kind"] == "open")
            saved = check.get_status("a3-cited", OWNER)
            source_path = f"/sources/{saved['messageId']}/1"
        else:
            task, source_path = initial(check, view)
        source_id = task["messageId"]
        if not check.get_status("a3-legacy-citation", OWNER):
            legacy = send(check, "a3-legacy-citation", "你有关于古栎叶徽记和灰纸袋的印象吗？",
                          {"text": f"旧印象里，{LEGACY}[m.1][m.9]"})
            includes(check.requests()[-1]["system"], "[m.1] [来源未确认]" + LEGACY)
            unknown = [check.api(f"/sources/{legacy['messageId']}/{slot}", view=view) for slot in legacy["memorySources"]]
            require({"origin": "来源未确认", "messages": []} in unknown, "A legacy memory acquired invented source text")

        if saved_pdf := check.get_status("a2-pdf", OWNER):
            attachment = saved_pdf["attachmentId"]
        else:
            attachment = check.upload(pdf.read_bytes())
            check.wait(attachment, "ready")
            send(check, "a2-pdf", "PDF 第二页的标签是什么？", {"text": f"标签是 {PAGE_TWO} [p.2]。"},
                 attachment=attachment)
            request = check.requests()[-1]
            excludes(request["system"], "说话分寸：")
            require(request["temperature"] == 1.15, "PDF sampling should use the configured model")
        entries = check.state()["followups"]
        require([row["kind"] for row in entries] == ["open", "result"], "Expected one item and one unopened result")
        require(entries[1]["turnId"] == "a2-pdf", "A memory operation became an unread result")
        check.api("/turns/a2-pdf/opened", identity=GUEST, view=check.state(GUEST)["conversation"], data={}, code=404)
        count = len(check.requests())
        if use_browser:
            browser(check)
        check.api("/turns/a2-pdf/opened", view=view, data={})
        require(check.state()["followups"] == [task] and len(check.requests()) == count,
                "Reading or acknowledging caused a new reply")

    with candidate(check.lab, "restart"):
        require(check.state()["followups"] == [task], "Acknowledgment or open item did not survive restart")
        check.api(source_path, view=view)
        send(check, "a2-close", "海桐清单已经完成了。", {"text": "好，这件事可以收起来了。"})
        require(not check.state()["followups"], "Explicit completion did not remove the entry")
        memory_id = check.memory(MEMORY)[0][0]
        send(check, "a3-forget", "把苍松夹的位置忘掉吧。", {"tools": [
            tool("forget", "a3-forget-call", memory_id=memory_id),
        ]}, {"text": "好，我放下了。"})
        after_forget(check, view, source_path, source_id, attachment)
        sample = "今晚我会继续等你。\n\n晚安。"
        before = len(check.requests())
        plain = send(check, "flash-farewell", "晚安。", {"text": sample})
        require(plain["reply"] == "晚安。" and len(check.requests()) == before + 1,
                "Plain farewell cleanup changed the model call count or kept the extra ending")
        with_tool = send(check, "flash-tool-farewell", "晚安。", {"tools": [
            tool("remember", "flash-tool-test", kind="fact", content="合成睡前测试回执"),
        ]}, {"text": sample})
        require(with_tool["reply"] == sample, "Style cleanup touched a tool turn")

    switch_partner(check, view, source_path, source_id)


def after_forget(check, view, source_path, source_id, attachment):
    require(check.wait("a3-forget", "ready")["reply"] == "好，我放下了。", "Forget receipt was hidden")
    excludes({"system": check.requests()[-1]["system"]}, MEMORY)
    check.api(source_path, view=view, code=404)
    check.api(f"/history?at={source_id}", view=view, code=404)
    result = send(check, "a2-delete-pdf", "再读一下 PDF 第二页。", {"text": f"第二页写的是 {PAGE_TWO} [p.2]。"},
                  attachment=attachment)
    require(result["citations"][0]["page"] == 2 and
            check.state()["followups"][0]["turnId"] == "a2-delete-pdf", "Expected new PDF result")
    check.change("attachments", attachment, "delete")
    require(not check.state()["followups"], "Deleted attachment left an unread result")
    check.api("/turns/a2-delete-pdf/opened", view=view, data={}, code=404)


def switch_partner(check, view, source_path, source_id):
    roles = RoleService(check.lab.database, check.lab.root, settings=settings(), rehearsal=True)
    try:
        roles.bind(SUCCESSOR)
    finally:
        roles.store.close()
    with candidate(check.lab, "new-owner"):
        new_view = check.state(SUCCESSOR)["conversation"]
        require(not check.state(SUCCESSOR)["followups"], "New partner inherited a previous view")
        check.api(source_path, identity=SUCCESSOR, view=new_view, code=404)
        check.api(source_path, identity=OWNER, view=view, code=409)
        check.api(f"/history?at={source_id}", identity=SUCCESSOR, view=new_view, code=404)


def resume_after_forget(check):
    source_id = check.sql("SELECT input_id FROM harness_turns WHERE request_id='a2-original'")[0][0]
    cited_id = check.sql("SELECT reply_id FROM harness_turns WHERE request_id='a3-cited'")[0][0]
    source_path = f"/sources/{cited_id}/1"
    with candidate(check.lab, "after-forget"):
        view = check.state()["conversation"]
        attachment = check.get_status("a2-pdf", OWNER)["attachmentId"]
        after_forget(check, view, source_path, source_id, attachment)
    switch_partner(check, view, source_path, source_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=SOURCE / ".stage1" / "a2-a3-validation")
    parser.add_argument("--serve", type=Path)
    parser.add_argument("--browser", action="store_true")
    resume = parser.add_mutually_exclusive_group()
    resume.add_argument("--resume-first", type=Path, help="Continue a saved fixture after the initial citation checks")
    resume.add_argument("--resume-after-forget", type=Path, help="Retest post-forget reads in a saved fixture")
    args = parser.parse_args()
    if args.serve:
        serve_web(Lab(args.serve, GATEWAY, MODEL), False,
                  role_options={"settings": settings(), "rehearsal": True})
        return
    lab = Lab(args.resume_first or args.resume_after_forget or args.root / uuid4().hex[:10], GATEWAY, MODEL)
    print(f"Evidence directory: {lab.root}", flush=True)
    if args.resume_after_forget:
        check = WebCheck(lab)
        resume_after_forget(check)
        print(f"PASS A2/A3: {len(check.requests())} loopback model requests", flush=True)
        return
    pdf = lab.root / "synthetic-reference.pdf" if args.resume_first else setup(lab)
    with closing(Store(lab.database)) as store:
        require(store.meta_get("harness_fixture") == "stage1-v1", "Expected a synthetic database")
        if not store._one("SELECT 1 FROM memories WHERE summary=?", (LEGACY,)):
            store.add_memory(instance_no=1, created_ts="2026-12-02T09:20:00", happened_ts="2026-12-02T09:20:00",
                             source_session="legacy-fixture", summary=LEGACY, layer="core")
    check = WebCheck(lab)
    exercise(check, pdf, args.browser, bool(args.resume_first))
    print(f"PASS A2/A3: {len(check.requests())} loopback model requests", flush=True)


if __name__ == "__main__":
    main()
