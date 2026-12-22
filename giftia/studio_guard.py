"""已送达的书房回复可在聊天记录里查阅。再次使用时仍要尊重当下的材料许可。

账本属于当前绑定期，仅存消息编号和步骤摘要。相同依据的多次聊天共用一组摘要。
正常续读、修改另一稿、聊天和打开房间都不更换权限版本。来源消失后只留被挡住的
编号，旧语音和旧回答不能通过同名材料或重新授权恢复。
"""

from __future__ import annotations

import json
import re
from functools import lru_cache

from .provenance import anchors, fingerprint

_PREFIX = "studio-replies:v1:"
_TOKEN = re.compile(r"@?[a-f0-9]{32}")


def _interactions(state):
    for purpose in ("simile", "audience"):
        yield from anchors(state, purpose).values()


def _withdrawn(state, groups):
    """作品仍在，搭档也能单独收回围绕它说的一句话。只校验确实借过这些话的轮次。"""
    live = None
    for proofs, pairs in groups:
        for proof in proofs:
            if not proof.startswith("@"):
                continue
            if live is None:
                live = {"@" + source.version for source in _interactions(state)}
            if proof not in live:
                yield from pairs
                break


def item_proof(item):
    return fingerprint("book", item["id"], item["edition"])


def draft_proof(item, row):
    return fingerprint("draft", item["id"], item["edition"], row)


def bookmark_proof(item, page):
    return fingerprint("mark", item["id"], item["edition"], page)


def _permitted(studio):
    from . import familiarity, keepsakes
    from .hobbies import versions
    from .shared_reading import page_stamp
    from .studio import can_work

    if not studio or studio.unverified:
        return
    state = studio.journal.state
    links = list(_interactions(state))
    if links:
        rows = {
            m["id"]: m
            for m in state.store.messages_by_ids(
                [i for source in links for i in source.pair]
            )
        }
        for source in links:
            if source.matches(state, *(rows.get(i) for i in source.pair)):
                yield "@" + source.version
    if studio.links:
        yield fingerprint("links", studio.key)
    if studio.mind.character.active and studio.mind.notebook.mode == "active":
        yield fingerprint("reflect", studio.key)
    writing = can_work(studio.rules, True)
    for item in studio._items:
        if not studio.reading.available(item):
            continue
        key = item["id"]
        yield item_proof(item)
        for page in range(1, studio.reading.bookmark(item) + 1):
            yield bookmark_proof(item, page)
        for row in item["steps"]:
            if row["kind"] in ("read", "again"):
                yield row.get("pageStamp") or page_stamp(studio.key, item, row)
            elif writing and row["kind"] in ("poem", "story"):
                yield draft_proof(item, row)
        for row in (*studio.reading.talks[key], *studio.reading.returns[key]):
            yield row["seal"]
        if studio.trials._learning():
            for row in studio.trials._visits(item):
                yield row["seal"]
    inquiries = studio.inquiries
    if inquiries._enabled():
        for _, rows in inquiries._live(inquiries._allowed()):
            for row in rows:
                yield row["seal"]
    for project in studio.portfolio._public():
        if not project["paused"]:
            for row in project["steps"]:
                yield row["seal"]
    for project in studio.hobbies._public():
        for row in project["steps"]:
            yield row["seal"]
        for row in versions(project):
            yield familiarity.mark(project, row)
        if branch := studio.hobbies.duets.shown(project):
            yield branch["seal"]
            for row in branch["steps"]:
                yield row["seal"]
        if studio.hobbies.corner.offer(project):
            yield fingerprint("offer", project["steps"][-1]["seal"])
            if (record := studio.hobbies.data.get(keepsakes.KEY)) and record[
                "id"
            ] == project["id"]:
                yield record["seal"]


def _private(state):
    return getattr(state, "scope", "") == "private" and not state.subject


def _raw(state):
    return state.store.state_get(_PREFIX + state.key, "") if _private(state) else ""


def _ids(values):
    return isinstance(values, list) and all(
        type(i) is int and 0 < i < 2**63 for i in values
    )


@lru_cache(maxsize=8)
def _read(scope, raw):
    """缓存只含不可变的编号和摘要。无法验证时不使用，也不静默覆盖损坏记录。"""
    try:
        seen, blocked, rows, stamp = json.loads(raw)
        if not isinstance(seen, str) or not _ids(blocked) or not isinstance(rows, dict):
            return
        if fingerprint(scope, seen, blocked, rows) != stamp:
            return
        groups = []
        for key, pairs in rows.items():
            proofs = key.split(".")
            if (
                not all(_TOKEN.fullmatch(v) for v in proofs)
                or not _ids(pairs)
                or len(pairs) % 2
            ):
                return
            groups.append((frozenset(proofs), tuple(pairs)))
        return seen, frozenset(blocked), tuple(groups)
    except (ValueError, TypeError, RecursionError):
        return


def _current(state):
    return state.store.meta_get("studio_revision", "")


def _scope(state):
    """单条私聊撤回也会刷新书房版本。只有书架、控制或可见范围真的变化才整体暂缓使用。"""
    daily = state.store.state_get("daily:v1:" + state.key, "{}")
    try:
        rules = json.loads(daily).get("rules", {})
    except (TypeError, ValueError, AttributeError, RecursionError):
        rules = None
    return fingerprint(
        state.store.state_get("studio:v1:" + state.key, ""),
        state.store.history_cut(state.instance, state.scope, state.subject),
        rules,
    )


def _pending(state, seen, groups):
    revision, _, scope = seen.partition(".")
    if not groups or revision == _current(state):
        return set()
    if not scope or scope != _scope(state):
        return {i for _, pairs in groups for i in pairs}
    # 单独撤回一条消息时，涉及这一对或引用这句比方的轮次停止使用。其他书稿不受牵连。
    recalled = {
        row[0]
        for row in state.store.conn.execute(
            "SELECT id FROM messages WHERE instance_no=? AND scope='private' AND subject_id='' AND recalled=1",
            (state.instance,),
        )
    }
    lost = {
        "@" + source.version
        for source in _interactions(state)
        if not recalled.isdisjoint(source.pair)
    }
    denied = set()
    for proofs, pairs in groups:
        if not lost.isdisjoint(proofs):
            denied.update(pairs)
        elif not recalled.isdisjoint(pairs):
            for user, reply in zip(pairs[::2], pairs[1::2]):
                if user in recalled or reply in recalled:
                    denied.update((user, reply))
    return denied


def _write(state, seen, blocked, groups, *, commit):
    seen += "." + _scope(state)
    rows = {".".join(sorted(proofs)): list(ids) for proofs, ids in groups}
    denied = sorted(blocked)
    data = [seen, denied, rows, fingerprint(state.key, seen, denied, rows)]
    state.store.state_set(
        _PREFIX + state.key, json.dumps(data, separators=(",", ":")), commit=commit
    )


def revision(state):
    """只有已交付材料的可用性改变才通知旧窗口。"""
    raw = _raw(state)
    if not raw:
        return ""
    if not (saved := _read(state.key, raw)):
        return "unverified"
    seen, blocked, groups = saved
    blocked = blocked.union(_withdrawn(state, groups), _pending(state, seen, groups))
    return fingerprint(sorted(blocked))[:16] if blocked else ""


def hidden(state, ids):
    """供历史、提示和语音共用。只在候选中屏蔽相关消息，不读聊天正文。"""
    raw = _raw(state)
    if not raw:
        return set()
    selected = set(ids)
    if not (saved := _read(state.key, raw)):
        return selected
    seen, blocked, groups = saved
    denied = selected.intersection(blocked)
    denied.update(selected.intersection(_withdrawn(state, groups)))
    # 旧版写入、撤回消息或刚收到停止指令，尚未来得及核对时不先行放出。
    denied.update(selected.intersection(_pending(state, seen, groups)))
    return denied


def _remaining(studio, blocked, groups):
    permitted = set(_permitted(studio))
    kept = []
    denied = set(blocked)
    for proofs, pairs in groups:
        if proofs <= permitted:
            kept.append((proofs, pairs))
        else:
            denied.update(pairs)
    return denied, kept, permitted


def before_change(studio):
    """旧版可能刚把某篇停下。先核对旧权限，再接受一次恢复操作，不给旧录音重新发许可。"""
    state = studio.journal.state
    if (raw := _raw(state)) and (saved := _read(state.key, raw)):
        seen, blocked, groups = saved
        if groups and seen.partition(".")[0] != studio.revision:
            return _remaining(studio, blocked, groups)[0]
    return ()


def refresh(studio):
    """同书房保存一起提交。仅重新核对先前使用过的依据。"""
    state = studio.journal.state
    if not (raw := _raw(state)) or not (saved := _read(state.key, raw)):
        return
    _, blocked, groups = saved
    if groups:
        blocked = blocked.union(getattr(studio, "_prior_denied", ()))
        denied, kept, _ = _remaining(studio, blocked, groups)
        if blocked:
            kept = [
                (proofs, tuple(i for i in ids if i not in blocked))
                for proofs, ids in kept
                if any(i not in blocked for i in ids)
            ]
        _write(state, studio.revision, denied, kept, commit=False)


def _echo(hub, groups):
    """同一窗口的明显复述仍依赖原稿。短应答和泛泛的赞同不继承材料。"""
    if not groups:
        return ()

    def clean(text):
        return re.sub(r"\W+", "", text[:1024]).casefold()

    current = clean(hub.last_reply_text)
    if len(current) < 8:
        return ()
    rows = hub.store.recent_messages(hub.session_id, 12)
    if len(rows) < 4 or rows[-2]["id"] != hub.current_user_message_id:
        return ()
    for previous in reversed(rows[:-2]):
        if previous["role"] != "assistant":
            continue
        proofs = next(
            (signature for signature, pairs in groups if previous["id"] in pairs), ()
        )
        if not proofs:
            continue
        before = clean(previous["content"])
        same = 8 if previous is rows[-3] else 12
        if current == before or any(
            current[i : i + same] in before for i in range(len(current) - same + 1)
        ):
            return proofs
    return ()


def remember(hub, user_id, reply_id):
    """交付后关联准确的稿次。返回本轮是否使用了书房材料，便于跳过通用记忆提取。"""
    state = hub.conversation_state()
    if not _private(state):
        return False
    decision = hub.last_decision
    target = decision.work.target if decision.work else ""
    proofs = set(decision.studio_proofs)
    if target:
        proofs.add(target)
    current = _current(state)
    raw = _raw(state)
    if raw:
        if not (saved := _read(state.key, raw)):
            return True
        seen, blocked, groups = saved
    else:
        seen, blocked, groups = current, frozenset(), ()
    if not proofs:
        proofs.update(_echo(hub, groups))
    if (
        not proofs
        and (not groups or seen.partition(".")[0] == current)
        and not any(_withdrawn(state, groups))
    ):
        return False
    try:
        studio = hub.studio(hub.handler_id)
    except PermissionError:
        studio = None
    denied, kept, permitted = _remaining(studio, blocked, groups)
    if proofs:
        if target or decision.action == "hear_comparison":
            proofs.update(
                "@" + source.version
                for source in _interactions(state)
                if source.pair == (user_id, reply_id)
            )
        if (
            target
            and (decision.work.mine or decision.work.yours)
            and target in permitted
        ):
            from . import familiarity
            from .hobbies import versions

            for project in studio.hobbies._public():
                marks = {
                    row["version"]: familiarity.mark(project, row)
                    for row in versions(project)
                }
                if target in marks.values():
                    proofs.update(
                        marks[n]
                        for n in (decision.work.mine, decision.work.yours)
                        if n in marks
                    )
                    break
        if (
            studio
            and (exchange := getattr(hub, "_studio_share", None))
            and hasattr(exchange, "item")
        ):
            for entry in studio.reading.talks.get(exchange.item, ()):
                if tuple(entry.get("pair", ())) == (user_id, reply_id):
                    proofs.add(entry["seal"])
        if decision.sources and (
            target or decision.comparison or decision.action == "reading_trial"
        ):
            for basis, pairs in groups:
                if not set(decision.sources).isdisjoint(pairs):
                    proofs.update(basis)
        if proofs <= permitted:
            for i, (basis, pairs) in enumerate(kept):
                if proofs == basis:
                    kept[i] = (basis, (*pairs, user_id, reply_id))
                    break
            else:
                kept.append((proofs, (user_id, reply_id)))
        else:
            denied.update((user_id, reply_id))
    _write(state, current, denied, kept, commit=True)
    return bool(proofs)
