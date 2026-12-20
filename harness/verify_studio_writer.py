"""Call the isolated writer through the packaged Harness and a loopback-only scripted provider."""
from datetime import datetime
from http.server import HTTPServer
import json
from secrets import token_urlsafe
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

from role_gateway import Callbacks, model_server
from role_service import RoleService
from stage1 import HOST, Lab, SOURCE
from stage5_probe import prepare
from verify_growth import MATERIAL, OTHER, OWNER, act, add
from web_studio import write_story


def main():
    lab = Lab(SOURCE / ".stage1" / "studio" / uuid4().hex[:12], 18285, 18286)
    assert not lab.live_relay and not lab.upstream
    prepare(lab)
    with HTTPServer((HOST, 0), Callbacks) as callbacks, model_server(lab):
        callbacks.token = token_urlsafe(32)
        callbacks.timeout = 0
        roles = callbacks.roles = RoleService(lab.database, lab.root)
        try:
            roles.hub.clock.now = lambda: datetime(2026, 12, 20, 16, 20)
            worker = SimpleNamespace(lab=lab, development=False, wake=Event(), stop=Event())
            s = roles.hub.studio(OWNER)
            item = add(s)
            add(s, OTHER, "不授权的一本")
            act(s, item, "author", allow=True, model="fiction-v1", consent=True)
            job = s.commission("fiction-v1")
            draft = {"text": "一枚车票落在一双新鞋里。小猫把鞋当作床睡了一整晚。早上，鞋的主人望着皱成一团的纸，决定把这趟远行留给明天。", "note": "把落脚点移到一双鞋上。"}
            script = {"actions": [{"match": job["payload"], "text": json.dumps(draft, ensure_ascii=False)}]}
            (lab.root / "mock-script.json").write_text(json.dumps(script), encoding="utf8")
            result = write_story(worker, roles, SimpleNamespace(callbacks=callbacks), OWNER, job)
            assert roles.hub.studio(OWNER).finish(job, result), "The isolated response was not accepted."
            records = [json.loads(line) for line in lab.capture.read_text(encoding="utf8").splitlines()]
            assert len(records) == 1 and not records[0].get("tools")
            assert len(records[0]["messages"]) == 1
            content = json.dumps(records[0], ensure_ascii=False)
            assert MATERIAL in content and OTHER not in content and OWNER not in content
            assert not roles.db.execute("SELECT 1 FROM harness_turns").fetchone()
            print("PASS one authorized material, one request, no tools, unrelated books, history or chat ledger rows")
        finally:
            roles.store.close()


if __name__ == "__main__":
    main()
