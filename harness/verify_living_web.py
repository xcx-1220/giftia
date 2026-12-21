"""只在本地隔离的网页服务上提交真实的共读与合稿操作。"""

from argparse import ArgumentParser
from uuid import uuid4

from verify_hobbies import BASE
from verify_room import prepare
from verify_stage4 import GUEST, Lab, WebCheck

from giftia import crafts

FORMAT = {"X-Studio-Format": "pages-v1"}


def restore(compact):
    assert compact.pop("format") == "pages-v1"
    for item in compact["items"]:
        assert "text" not in item and "readPages" not in item
        pages = item["reading"]["pages"]
        item.update(text="".join(pages), readPages=pages[: item["read"]])
    return compact


class Bookcase:
    def __init__(self, web):
        self.web = web
        self.view = web.state()["conversation"]
        self.guest = web.state(GUEST)["conversation"]
        self.details = web.api("/studio", view=self.view)
        assert self.details == restore(web.api("/studio", view=self.view, headers=FORMAT))
        web.api("/studio", identity=GUEST, view=self.guest, headers=FORMAT, code=403)
        web.api("/studio", view="wrong-view", headers=FORMAT, code=409)
        assert self.details == web.api("/studio", view=self.view, headers={"X-Studio-Format": "unknown"})
        assert self.room() == web.api("/room", view=self.view, headers=FORMAT)

    def post(self, action, obj=None, *, denied=False, **values):
        current = self.details
        sent = {"version": current["version"], "action": action, **values}
        if obj is not None:
            sent.update(id=obj["id"])
        if denied:
            self.web.api("/studio", view=self.view, data=sent, code=400)
            return
        self.web.api("/studio", identity=GUEST, view=self.guest, data=sent, code=403)
        self.web.api("/studio", view="wrong-view", data=sent, code=409)
        self.details = restore(self.web.api("/studio", view=self.view, data=sent, headers=FORMAT))
        self.web.api("/studio", view=self.view, data=sent, code=409)
        assert self.details["revision"] != current["revision"]
        assert self.details["revision"] == self.web.state()["studioRevision"]

    def item(self, old, key):
        return next(it for it in self.details[key] if it["id"] == old["id"])

    def room(self):
        return self.web.api("/room", view=self.view)

    def reading(self):
        original = next(it for it in self.details["items"] if it["read"] and it["reading"]["canMark"])

        def reading():
            return self.item(original, "items")["reading"]

        self.post("reading_talk", original, page=1, topic="echo", denied=True)
        self.post("reading_mark", original, page=1)
        assert reading()["canTalk"] and reading()["partner"] == 1
        self.post("reading_talk", original, page=2, topic="pause", denied=True)
        self.post("reading_talk", original, page=1, topic="turn", text="多余的字段", denied=True)
        self.post("reading_talk", original, page=1, topic="turn")
        (row,) = reading()["talks"]
        assert row["via"] == "room" and row["key"] == "turn" and reading()["together"] == row["page"] == 1
        assert row["quote"] in original["readPages"][0]
        assert row["quote"] not in str(self.room()) and row["note"] not in str(self.room())
        self.post("reading_toggle", original, allow=False)
        assert not reading()["enabled"] and not reading()["talks"]
        self.post("reading_talk", original, page=1, topic="pause", denied=True)
        self.post("reading_toggle", original, allow=True)
        assert reading()["talks"] == [row]
        self.post("reading_forget", original, page=1)
        assert reading()["partner"] == 1 and not reading()["talks"]
        self.post("reading_mark", original, page=0)
        assert self.item(original, "items") == original
        print("PASS shared reading, exact excerpt, reversible pause, withdrawal and permission checks")

    def duet(self):
        original = self.details["projects"]
        made = set()
        for p in original:
            if p["kind"] in made or not p.get("duet", {}).get("canStart"):
                continue
            choice = p["duet"]["choices"][-1]
            number = choice["version"]
            spot = choice["spots"][-1]["index"]
            expected = {"number": number, "spot": spot, "consent": True}
            for bad in (
                {"consent": False},
                {"consent": 1},
                {"number": True},
                {"spot": spot + 1},
                {"spot": 0},
                {"artifact": {"type": p["kind"]}},
            ):
                self.post("project_duet", p, denied=True, **{**expected, **bad})
            self.post("project_duet", {"id": "bad-id"}, denied=True, **expected)
            self.post("project_duet", p, **expected)
            self.post("project_duet", p, denied=True, **expected)
            now = self.item(p, "projects")
            branch = now["duet"]["branch"]
            assert branch["state"] == "waiting" and not branch["steps"] and not branch["keepsake"]
            assert (branch["version"], branch["spot"]) == (number, spot)
            assert now["steps"] == p["steps"] and now["duet"]["canWithdraw"] and not now["duet"]["canStart"]
            assert "variant" not in (self.room()["project"] or {})
            self.post("project_hobbies", allow=False)
            assert p["id"] not in str(self.room()) and p["id"] not in str(self.details["projects"])
            self.post("project_hobbies", allow=True)
            assert self.item(p, "projects") == now
            self.post("project_withdraw", p)
            assert self.details["projects"] == original
            made.add(p["kind"])
        assert made == set(crafts.KINDS), made
        print("PASS three kinds of collaboration, version, range, consent, pause and withdrawal")


def main():
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--gateway-port", type=int, default=19736)
    cli.add_argument("--model-port", type=int, default=19737)
    args = cli.parse_args()
    lab = Lab(BASE / ("projects-web-" + uuid4().hex[:10]), args.gateway_port, args.model_port)
    lab.env.update(npm_config_offline="true", npm_config_registry="http://127.0.0.1:9/")
    prepare(lab, hobbies=True)
    check = WebCheck(lab)
    with check.serve():
        shelf = Bookcase(check)
        shelf.reading()
        shelf.duet()
        assert check.state()["items"] == check.state(GUEST)["items"] == []


if __name__ == "__main__":
    main()
