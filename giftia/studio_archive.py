"""同一份书房存档里的新版材料。旧程序只会改写它看得懂的书和项目。

长篇用了另一套分页。把它和需要新版页码、共读记录才能验证的引用移出旧版列表，
避免旧版把分页不同误当成「已撤回」。正文和作品只保存一份。不保存旧版可见
材料或控制的备份，切回后必须按当前书架、消息、版本和授权重新验证每个引用。
"""

from __future__ import annotations

from .hobbies import root_key
from .provenance import fingerprint
from .reading_room import SHORT

ARCHIVE = "longReadingV1"
STUDIES = "phraseStudiesV1"


def separate(records, hidden):
    return {
        "order": [r["id"] for r in records],
        "only": [r for r in records if r["id"] in hidden],
    }


def merge(shown, section):
    # 没有留在旧版的正文不会覆盖旧版的编辑。旧版删掉的记录也不能从次序表还原。
    current = {row["id"]: row for row in shown}
    for row in section["only"]:
        current.setdefault(row["id"], row)
    joined = [current.pop(key) for key in section["order"] if key in current]
    return joined + list(current.values())


def watch(item):
    """让旧程序在「放下又拾起」后，仍能留下这一本曾撤销授权的依据。

    旧程序用非空模型名表示允许外发。未授权写成空模型名，空路由按它原有的缺省值省略。
    普通阅读、暂停和恢复都原样保留。「放下」单独把 author 写成 False，保留原路由。
    仅取消写作权限则同时明确写入 route=""，这时仍应保留共读。
    """
    observed = dict(item, author=item["author"] or "")
    if observed.get("route") == "":
        observed.pop("route")
    return observed


def permission(item):
    # 只存这篇最后一次授权的版本，不留一份可供回填的模型配置。
    return fingerprint(item["author"], item.get("route", "")) if item["author"] else ""


def pack(scope, data):
    """生成向下兼容的视图，不修改内存中正在使用的列表。"""
    data = park_studies(scope, data)
    long_ids = {it["id"] for it in data["items"] if len(it["text"]) > SHORT}
    projects = data.get("projectsV1", {})
    portfolio = projects.get("tracks", [])
    hidden_books = {p["id"] for p in portfolio if any(r.get("ref", {}).get("id") in long_ids for r in p["steps"])}
    protected, pieces = set(), data.get("hobbiesV1", {})
    possible = isinstance(pieces, dict) and isinstance(pieces.get("tracks"), list)
    if possible:
        from .hobbies import Hobbies

        possible = Hobbies.inspectable(pieces)
    # 已由 Hobbies.validate 保证只能引用前面的稿子，不需要递归和推测跨代谱系。
    tracks = pieces["tracks"] if possible else []
    for p in tracks:
        for row in p["steps"]:
            ref = row.get("source", {})
            if (
                ref.get("type") == "reading"
                or ref.get("type") == "project"
                and ref.get("id") in hidden_books
                or ref.get("type") == "piece"
                and ref.get("id") in protected
            ):
                protected.add(p["id"])
                break
    # 只跟踪新版才看得懂的引用。某一篇在旧版被修改不应使整座书架的交流失效。
    watched = {row["ref"]["id"] for p in portfolio if p["id"] in hidden_books for row in p["steps"] if "ref" in row}
    paths = {}
    for it in data["items"]:
        key = it["id"]
        if it.get("readingV1", {}).get("mark") or it.get("returnsV1"):
            watched.add(key)
        checks = {c["source"]["id"] for c in it.get("path", {}).get("checks", []) if c.get("source")}
        if key in long_ids:
            watched.update(checks)
        elif checks & long_ids:
            paths[key] = it["path"]
            watched.update({key, *checks})
    if not long_ids and not protected and not watched:
        return data
    short, rights = [], {}
    for it in data["items"]:
        key = it["id"]
        if key in long_ids:
            continue
        if key in watched:
            rights[key] = {"emptyRoute": it.get("route") == "", "permission": permission(it)}
            it = watch(it)
        if key in paths:
            it.pop("path")
        short.append(it)
    saved = dict(data, items=short)
    archive = {"items": separate(data["items"], long_ids), "paths": paths, "rights": rights}
    if projects and long_ids:
        # 不能让旧版从同一个仍可见的起点另造一份可分享的作品。
        removed = set(projects["removed"])
        blocked = {p["steps"][0]["ref"]["id"] for p in portfolio if p["id"] in hidden_books}
        reserved = blocked - long_ids - removed
        archive["projects"] = dict(
            separate(portfolio, hidden_books), held=sorted(removed & long_ids), reserved=sorted(reserved)
        )
        saved["projectsV1"] = dict(
            projects,
            tracks=[p for p in portfolio if p["id"] not in hidden_books],
            removed=sorted(removed - long_ids | reserved),
        )
    if protected:
        retired = set(pieces.get("retired", ()))
        reserved = {root_key(p["steps"][0]["source"]) for p in tracks if p["id"] in protected} - retired
        archive["pieces"] = dict(separate(tracks, protected), reserved=sorted(reserved))
        saved["hobbiesV1"] = dict(
            pieces, tracks=[p for p in tracks if p["id"] not in protected], retired=sorted(retired | reserved)
        )
        if pieces.get("pin") and pieces["pin"][0] in protected:
            archive["pin"] = saved["hobbiesV1"].pop("pin")
    saved[ARCHIVE] = {"body": archive, "seal": fingerprint(scope, ARCHIVE, archive)}
    return saved


def restore_reading(scope, data, withdrawn):
    if ARCHIVE not in data:
        return data
    container = data[ARCHIVE]
    if (
        not isinstance(container, dict)
        or not isinstance(container.get("body"), dict)
        or container.get("seal") != fingerprint(scope, ARCHIVE, container["body"])
    ):
        return None
    archive = container["body"]
    result = dict(data, items=merge(data["items"], archive["items"]))
    result.pop(ARCHIVE)
    rights = archive.get("rights", {})
    for i, item in enumerate(result["items"]):
        key = item["id"]
        if key in rights:
            item = result["items"][i] = dict(item)
            old = rights[key]
            if item["author"] is False and item.get("route") != "":
                withdrawn.add(key)
                item["route"] = ""
            elif item["author"] and permission(item) != old["permission"]:
                # 旧程序不会留下操作顺序。重新授权也可能发生在放下之后。保留当前模型授权
                # 和有原稿可核验的内容，收起本篇在旧程序中无法核对的交流与引用。
                withdrawn.add(key)
                item["readingV1"] = {"enabled": False}
            elif item["author"] == "":
                item["author"] = False
            if old["emptyRoute"]:
                item.setdefault("route", "")
        saved = archive["paths"].get(key)
        if saved and "path" not in item and item["state"] != "abandon" and key not in withdrawn:
            result["items"][i] = dict(item, path=saved)
    if "projects" in archive:
        held, old = archive["projects"], data["projectsV1"]
        removed = set(old["removed"]) - set(held["reserved"])
        result["projectsV1"] = dict(
            old, tracks=merge(old["tracks"], held), removed=sorted(removed | set(held["held"]))
        )
    if "pieces" in archive:
        held, old = archive["pieces"], data["hobbiesV1"]
        pieces = dict(old, tracks=merge(old["tracks"], held))
        retired = sorted(set(old.get("retired", ())) - set(held["reserved"]))
        if retired:
            pieces["retired"] = retired
        else:
            pieces.pop("retired", None)
        if "pin" in archive and not old.get("pin"):
            pieces["pin"] = archive["pin"]
        result["hobbiesV1"] = pieces
    return result


def park_studies(scope, data):
    """十版能核对项目，不能核对开题原页的分句授权。只把这类作品及其后继另外存放。

    较早的稿件仍由原程序管理。保留顺序和占用的开题位置，不备份任何书、原项目或开关。
    """
    from .hobbies import Hobbies

    pieces = data.get("hobbiesV1")
    if not Hobbies.inspectable(pieces):
        return data
    hidden = set()
    tracks = pieces["tracks"]
    for p in tracks:
        for step in p["steps"]:
            source = step.get("source", {})
            if ("phrases" in source or source.get("type") == "piece" and source["id"] in hidden):
                hidden.add(p["id"])
                break
    if not hidden:
        return data
    retired = set(pieces.get("retired", ()))
    reserved = {root_key(p["steps"][0]["source"]) for p in tracks if p["id"] in hidden} - retired
    body = dict(separate(tracks, hidden), reserved=sorted(reserved))
    visible = dict(pieces, tracks=[p for p in tracks if p["id"] not in hidden], retired=sorted(retired | reserved))
    if pieces.get("pin") and pieces["pin"][0] in hidden:
        body["pin"] = visible.pop("pin")
    return {**data, "hobbiesV1": visible, STUDIES: {"body": body, "seal": fingerprint(scope, STUDIES, body)}}


def restore(scope, data, withdrawn):
    """依次恢复十版分页与十一版分句练习。损坏任一分区时都禁止覆盖原档。"""
    data = restore_reading(scope, data, withdrawn)
    if data is None or STUDIES not in data:
        return data
    container = data[STUDIES]
    body = container.get("body")
    if not isinstance(body, dict) or container.get("seal") != fingerprint(scope, STUDIES, body):
        return None
    pieces = data["hobbiesV1"]
    current = dict(pieces, tracks=merge(pieces["tracks"], body))
    retired = sorted(set(current.get("retired", ())) - set(body["reserved"]))
    if retired:
        current["retired"] = retired
    else:
        current.pop("retired", None)
    if "pin" in body and not current.get("pin"):
        current["pin"] = body["pin"]
    result = dict(data, hobbiesV1=current)
    result.pop(STUDIES)
    return result
