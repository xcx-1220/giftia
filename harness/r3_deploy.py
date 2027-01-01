"""Update the existing R2 origin or rotate its bound partner credential."""

import argparse
from contextlib import closing
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import tomllib

from stage5_recovery import sqlite_backup

SERVICE = "giftia-harness.service"
BASE = Path("/opt/giftia-harness/source")
STATE = Path("/var/lib/giftia-harness")
DATA = Path("/opt/giftia/data")
RELEASES = DATA / "releases"
MANIFEST = STATE / "release.json"
ORIGIN = "https://giftia.icu"
LOOPBACK = "http://127.0.0.1:8111"
WINDOW_ART = ("xiyin-avatar-9a44addc.webp", "xiyin-window-8471cd39.webp")
NINTH_ASSETS = ("window-motion.js", "workshop.js", "workshop.css")
TENTH_ASSETS = ("together.js", "together.css")
ELEVENTH_ASSETS = ("desk.js", "desk.css")
ASSETS = {"/": "index.html", "/chat.css": "chat.css", "/chat.js": "chat.js", "/sw.js": "sw.js",
          **{"/" + name: name for name in WINDOW_ART + NINTH_ASSETS + TENTH_ASSETS + ELEVENTH_ASSETS},
          "/isla-0659c342.webp": "isla-0659c342.webp", "/room.css": "room.css", "/room.js": "room.js",
          "/listening.js": "listening.js", "/mic-worklet.js": "mic-worklet.js"}
IDENTITY_FILES = (Path("giftia/identity.py"), Path("giftia/push.py"), Path("web/manifest.json"),
                  Path("harness/isla-bundle/index.js"))
DEFAULTS = (Path("config/persona.toml"), Path("config/settings.toml"))
VOICE_FILES = tuple(Path("harness", name + ".py") for name in ("voice_break_model", "voice_guard", "voice_phrasing"))
GROWTH_FILES = (Path("giftia/growth.py"), Path("giftia/reading_room.py"), Path("giftia/studio.py"),
                Path("harness/web_studio.py"))
COMPANION_FILES = (Path("giftia/attunement.py"), Path("giftia/attunement_weights.json"),
                   Path("giftia/recall_checks.py"), Path("giftia/support.py"), Path("giftia/margins.py"))
EIGHTH_FILES = tuple(Path("giftia", name) for name in (
    "attention.py", "cadence.py", "cadence_weights.json", "character.py", "continuity.py",
    "projects.py", "project_material.py",
))
NINTH_CORE = tuple(Path("giftia", name) for name in (
    "afterwards.py", "biography.py", "hobbies.py", "crafts.py", "hobby_practice.py",
    "turn_model.py", "turn_weights.json", "turntaking.py", "endings.py", "ending_weights.json",
))
NINTH_FILES = NINTH_CORE + tuple(Path("harness/web", name) for name in NINTH_ASSETS)
TENTH_CORE = tuple(Path("giftia", name) for name in (
    "encounters.py", "questions.py", "rapport.py", "rapport_weights.json",
    "shared_reading.py", "aesthetics.py", "duet.py", "studio_archive.py",
))
# 旧网站交接辅助文件之前随包交付，本阶段开始随主程序一起校验和回退。
TENTH_EXISTING = (Path("giftia/webgate.py"), Path("harness/legacy_web.py"))
TENTH_FILES = TENTH_CORE + tuple(Path("harness/web", name) for name in TENTH_ASSETS) + TENTH_EXISTING
ELEVENTH_CORE = tuple(Path("giftia", name) for name in (
    "afterglow.py", "figures.py", "interests.py", "keepsakes.py",
    "self_image.py", "together.py", "phrasing.py", "phrasing_weights.json",
))
ELEVENTH_EXISTING = (Path("giftia/lifespan.py"),)
ELEVENTH_FILES = ELEVENTH_CORE + tuple(Path("harness/web", name) for name in ELEVENTH_ASSETS) + ELEVENTH_EXISTING
TWELFTH_FILES = tuple(Path("giftia", name) for name in (
    "ordinary.py", "ordinary_weights.json", "forms_of_address.py", "familiarity.py",
    "reading_trials.py", "inquiries.py", "studio_guard.py",
))
FILES = tuple(
    Path("giftia", name + ".py")
    for name in ("inference", "formation", "provenance", "reading_path", "relating", "revisions",
                 "agent_tools", "appraisal", "associations", "brain", "clock", "config", "conversation", "dialogue", "dream", "expression",
                 "experience", "inner_life", "library", "life_journal", "llm", "maintenance", "memory", "mood",
                 "notebook", "occasions", "outreach", "persona", "presence", "recycle", "routine",
                 "motivation", "psyche", "psyche_history", "retrieval", "semantic", "source_perspective", "store", "workshop")
) + tuple(
    Path("harness", name + ".py")
    for name in ("release_config", "role_gateway", "role_service", "serve_release", "voice_engine", "voice_capture", "web_gateway",
                 "web_history", "web_state", "web_voice")
) + tuple(Path("harness/web", name) for name in ASSETS.values()) + IDENTITY_FILES + VOICE_FILES + COMPANION_FILES + GROWTH_FILES + EIGHTH_FILES + NINTH_CORE + TENTH_CORE + TENTH_EXISTING + ELEVENTH_CORE + ELEVENTH_EXISTING + TWELFTH_FILES
SEVENTH_ASSETS = ("room.css", "room.js", "listening.js", "mic-worklet.js")
SEVENTH_FILES = (tuple(Path("giftia", name + ".py") for name in
                       ("inference", "formation", "provenance", "reading_path", "relating", "revisions"))
                 + (Path("harness/voice_capture.py"),)
                 + tuple(Path("harness/web", name) for name in SEVENTH_ASSETS))


def live_path(path):
    path = Path(path)
    return (DATA.parent if path in DEFAULTS else BASE) / path


def check_defaults(expected):
    """Opt in only for a known stock pair. Never replace local overrides."""
    manifest = json.loads(MANIFEST.read_bytes())
    for path, key, digest in zip(DEFAULTS, ("persona_file", "settings_file"), expected, strict=True):
        live = live_path(path)
        if (Path(manifest[key]) != live or not live.is_file() or live.resolve() != live
                or sha256(live.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != digest):
            raise RuntimeError(f"Unexpected path or local changes in {path}")


def log(**fields):
    print(json.dumps(fields, sort_keys=True), flush=True)


def systemctl(action, service=SERVICE):
    subprocess.run(["systemctl", action, service], check=True, timeout=90)


def tunnel_pid():
    return subprocess.check_output(
        ["systemctl", "show", "cloudflared.service", "--property=MainPID", "--value"], text=True
    ).strip()


def read(url):
    command = ["curl", "--fail", "--silent", "--max-time", "25" if url.endswith(".webp") else "8", "-H", "Cache-Control: no-cache"]
    if url.startswith(LOOPBACK + "/"):
        command.extend(["-H", "Host: giftia.icu", "-H", "X-Forwarded-Proto: https"])
    try:
        return subprocess.check_output([*command, url])
    except subprocess.CalledProcessError as error:
        # Only repeat a timed-out public GET. A mismatched payload or a bad health check still fails.
        if error.returncode != 28 or not url.startswith(ORIGIN + "/"):
            raise
        return subprocess.check_output([*command, url])


def healthy(base):
    value = json.loads(read(base + "/api/health"))
    if (value.get("harness"), value.get("profile"), value.get("synthetic")) != ("0.2.2-rc.3", "isla-test", False):
        raise RuntimeError("Unexpected Harness health payload")
    return value


def await_health():
    for _ in range(35):
        try:
            healthy(LOOPBACK)
            return
        except (OSError, subprocess.CalledProcessError):
            time.sleep(1)
    raise RuntimeError("Production Harness did not become healthy")


def active_jobs():
    with closing(sqlite3.connect((STATE / "web.db").as_uri() + "?mode=ro", uri=True)) as db:
        count, = db.execute("SELECT count(*) FROM jobs WHERE status IN ('queued','running','committing')").fetchone()
    return count


def drain():
    for _ in range(30):
        if active_jobs() == 0:
            return
        time.sleep(2)
    raise RuntimeError("Production still has active jobs")


def verify_public(*, previous_shell=False):
    payload = healthy(ORIGIN)
    hashes = {}
    for url, name in {**ASSETS, "/manifest.json": "manifest.json"}.items():
        path = BASE / ("web" if url == "/manifest.json" else "harness/web") / name
        if previous_shell and (name.endswith(".webp") or name in SEVENTH_ASSETS + NINTH_ASSETS + TENTH_ASSETS + ELEVENTH_ASSETS) and not path.exists():
            continue
        actual = sha256(read(ORIGIN + url)).hexdigest()
        if actual != sha256(path.read_bytes()).hexdigest():
            raise RuntimeError(f"Unexpected public asset {url}")
        hashes[name] = actual
    log(health=payload, public_assets=hashes, active_jobs=active_jobs())


def replace(path, data):
    metadata = path.stat() if path.is_file() else None
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temporary:
        target = Path(temporary.name)
        try:
            temporary.write(data)
            temporary.flush()
            os.fsync(temporary.fileno())
            mode = (metadata.st_mode & 0o777) if metadata else 0o644
            os.fchmod(temporary.fileno(), mode)
            if metadata:
                os.fchown(temporary.fileno(), metadata.st_uid, metadata.st_gid)
            target.replace(path)
        finally:
            target.unlink(missing_ok=True)


def checkpoint():
    folder = Path(tempfile.mkdtemp(prefix="harness-r3-", dir=RELEASES))
    log(checkpoint=str(folder))
    return folder


def check_password_rollback(originals):
    original_auth = originals.get("harness/release_config.py")
    if original_auth is not None and b"CREATE TABLE IF NOT EXISTS owner_password" in original_auth:
        return
    with closing(sqlite3.connect((STATE / "web-sessions.db").as_uri() + "?mode=ro", uri=True)) as db:
        has_table = db.execute("SELECT 1 FROM sqlite_master WHERE name='owner_password'").fetchone()
        if has_table and db.execute("SELECT 1 FROM owner_password LIMIT 1").fetchone():
            raise RuntimeError("Rotate the partner credential with the recovery command before rolling back to older authentication")


def check_visibility_rollback(originals):
    """已停用的称呼或有权限限制的历史不能交由不认识这些限制的旧程序公开播报。"""
    if (originals.get("giftia/studio_guard.py") and originals.get("giftia/forms_of_address.py")
            and b"studio_guard" in (originals.get("harness/web_history.py") or b"")):
        return
    with closing(sqlite3.connect((DATA / "giftia.db").as_uri() + "?mode=ro", uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='state'").fetchone():
            return
        if db.execute("""SELECT 1 FROM state WHERE value NOT IN ('', '[]') AND
                (key GLOB 'address-off:v1:*' OR key GLOB 'studio-replies:v1:*'
                 OR key GLOB 'anchor:v1:play_rule:*' OR key GLOB 'anchor:v1:play_today:*') LIMIT 1""").fetchone():
            raise RuntimeError("Restore a compatible program that preserves private reply and address restrictions")


def restore_code(folder):
    folder = folder.resolve(strict=True)
    manifest = folder / "files.json"
    if manifest.resolve() != manifest or not manifest.is_file():
        raise RuntimeError("Missing or redirected checkpoint manifest")
    marks = json.loads(manifest.read_text(encoding="utf-8"))
    required = {str(item) for item in FILES}
    with_defaults = required | {str(item) for item in DEFAULTS}
    before_twelfth = required - {str(item) for item in TWELFTH_FILES}
    before_eleventh = before_twelfth - {str(item) for item in ELEVENTH_FILES}
    before_tenth = before_eleventh - {str(item) for item in TENTH_FILES}
    before_ninth = before_tenth - {str(item) for item in NINTH_FILES}
    before_eighth = before_ninth - {str(item) for item in EIGHTH_FILES}
    before_window_art = before_eighth - {"harness/web/" + name for name in WINDOW_ART}
    pre_seventh = before_window_art - {str(item) for item in SEVENTH_FILES}
    pre_growth = pre_seventh - {str(item) for item in GROWTH_FILES}
    pre_companion = pre_growth - {str(item) for item in COMPANION_FILES}
    pre_voice = pre_companion - {str(item) for item in VOICE_FILES}
    pre_name = pre_voice - {str(item) for item in IDENTITY_FILES}
    phase_five = pre_name - {"harness/web/isla-0659c342.webp"}
    phase_four = phase_five - {"giftia/presence.py", "harness/web_voice.py", "harness/voice_engine.py"}
    phase_three = phase_four - {"giftia/library.py", "giftia/life_journal.py", "giftia/notebook.py",
                                "giftia/outreach.py", "giftia/routine.py", "giftia/workshop.py"}
    phase_two = phase_three - {"giftia/associations.py", "giftia/experience.py", "giftia/semantic.py"}
    phase_one = phase_two - {"giftia/appraisal.py", "giftia/psyche.py", "giftia/psyche_history.py", "giftia/motivation.py"}
    legacy = phase_one - {"giftia/dialogue.py", "giftia/inner_life.py", "giftia/retrieval.py"}
    compatible = legacy - {"harness/serve_release.py"}
    if not isinstance(marks, dict) or set(marks) not in (required, with_defaults,
                          before_twelfth, before_twelfth | {str(item) for item in DEFAULTS},
                          before_eleventh, before_eleventh | {str(item) for item in DEFAULTS},
                          before_tenth, before_tenth | {str(item) for item in DEFAULTS},
                          before_ninth, before_ninth | {str(item) for item in DEFAULTS},
                          before_eighth, before_eighth | {str(item) for item in DEFAULTS},
                          before_window_art, before_window_art | {str(item) for item in DEFAULTS},
                          pre_seventh, pre_seventh | {str(item) for item in DEFAULTS},
                          pre_growth, pre_growth | {str(item) for item in DEFAULTS},
                          pre_companion, pre_companion | {str(item) for item in DEFAULTS},
                          pre_voice, pre_voice | {str(item) for item in DEFAULTS},
                          pre_name, phase_five, phase_four, phase_three, phase_two,
                          phase_one, legacy, compatible,
                          compatible - {"harness/release_config.py"}):
        raise RuntimeError("Unexpected checkpoint file set")
    originals = {}
    for path, fingerprint in marks.items():
        backup = folder / "source" / path
        live = live_path(path)
        if backup.resolve() != backup or live.resolve() != live or (live.exists() and not live.is_file()):
            raise RuntimeError(f"Redirected checkpoint entry {path}")
        if fingerprint is None:
            if Path(path) in DEFAULTS or backup.exists() or backup.is_symlink():
                raise RuntimeError(f"Inconsistent missing checkpoint entry {path}")
            originals[path] = None
            continue
        if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint) or not backup.is_file():
            raise RuntimeError(f"Invalid checkpoint entry {path}")
        data = backup.read_bytes()
        if sha256(data).hexdigest() != fingerprint:
            raise RuntimeError(f"Corrupt checkpoint entry {path}")
        originals[path] = data
    check_password_rollback(originals)
    check_visibility_rollback(originals)
    for path, data in originals.items():
        if data is None:
            live_path(path).unlink(missing_ok=True)
        else:
            replace(live_path(path), data)


def validate_payload(source, paths):
    """Fail before stopping the service if a release or its rollback would follow a link."""
    source = source.absolute()
    payload = {}
    for path in paths:
        incoming, live = source / path, live_path(path)
        if (incoming.resolve() != incoming or not incoming.is_file() or live.resolve() != live
                or (live.exists() and not live.is_file())):
            raise RuntimeError(f"Missing or redirected release entry {path}")
        body = incoming.read_bytes()
        if path.suffix == ".py":
            compile(body, str(path), "exec")
        elif path.suffix == ".json":
            json.loads(body)
        elif path in DEFAULTS:
            tomllib.loads(body.decode("utf-8"))
        payload[path] = body
    return payload


def deploy(source, commit, expected_defaults=None, *, include_campus=False):
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise ValueError("Require the reviewed commit SHA")
    paths = FILES + (DEFAULTS if expected_defaults else ())
    if expected_defaults:
        check_defaults(expected_defaults)
    payload = validate_payload(source, paths)
    healthy(LOOPBACK)
    pid = tunnel_pid()
    if not pid.isdecimal() or int(pid) < 1:
        raise RuntimeError("Production Tunnel is not running")
    drain()
    folder = checkpoint()
    marks = {}
    for path in paths:
        live = live_path(path)
        if live.is_file():
            target = folder / "source" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live, target)
            marks[str(path)] = sha256(target.read_bytes()).hexdigest()
        else:
            marks[str(path)] = None
    (folder / "files.json").write_text(json.dumps(marks), encoding="utf-8")
    (folder / "commit").write_text(commit + "\n", encoding="ascii")
    changed = False
    try:
        systemctl("stop")
        if active_jobs():
            raise RuntimeError("A job arrived while stopping the service")
        databases = [DATA / "giftia.db", STATE / "web.db", STATE / "web-sessions.db",
                     STATE / "web-revocations.db"]
        if include_campus and (STATE / "campus.db").is_file():
            databases.append(STATE / "campus.db")
        for database in databases:
            sqlite_backup(database, folder / database.name)
        if expected_defaults:
            check_defaults(expected_defaults)
        changed = True
        for path, body in payload.items():
            if include_campus and marks[str(path)] == sha256(body).hexdigest():
                continue
            replace(live_path(path), body)
        systemctl("start")
        await_health()
        verify_public()
        if tunnel_pid() != pid:
            raise RuntimeError("Unexpected Tunnel process change")
    except BaseException:
        if changed:
            systemctl("stop")
        try:
            if changed:
                restore_code(folder)
        finally:
            systemctl("start")
        await_health()
        log(recovered=True)
        raise
    log(commit=commit, tunnel_unchanged=True, database_backups=len(databases))


def rotate_owner():
    digest = sys.stdin.readline().strip()
    if not re.fullmatch(r"[a-f0-9]{64}", digest):
        raise ValueError("Require a credential SHA-256 on stdin")
    original = MANIFEST.read_bytes()
    updated = json.loads(original)
    accounts = updated["accounts"]
    owner = updated["owner"]
    if owner not in accounts or digest in accounts.values():
        raise ValueError("Require a distinct credential for the original partner")
    accounts[owner] = digest
    healthy(LOOPBACK)
    drain()
    folder = checkpoint()
    (folder / "release-before.json").write_bytes(original)
    try:
        systemctl("stop")
        if active_jobs():
            raise RuntimeError("A job arrived while stopping the service")
        replace(MANIFEST, json.dumps(updated, ensure_ascii=True).encode("ascii") + b"\n")
        systemctl("start")
        await_health()
        healthy(ORIGIN)
    except BaseException:
        replace(MANIFEST, original)
        systemctl("restart")
        await_health()
        log(recovered=True)
        raise
    log(rotated_partner=True, guest_credentials_preserved=True)


def rollback(folder):
    folder = folder.resolve(strict=True)
    if folder.parent != RELEASES or not folder.name.startswith("harness-r3-"):
        raise ValueError("Require a production R3 checkpoint")
    drain()
    systemctl("stop")
    try:
        if active_jobs():
            raise RuntimeError("A job arrived while stopping the service")
        restore_code(folder)
    finally:
        systemctl("start")
    await_health()
    verify_public(previous_shell=True)
    log(rolled_back_code=True, current_databases_retained=True)


def main():
    import fcntl

    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--apply", metavar="COMMIT")
    actions.add_argument("--rollback", type=Path, metavar="CHECKPOINT")
    actions.add_argument("--rotate-owner", action="store_true")
    parser.add_argument("--refresh-defaults", nargs=2, metavar=("PERSONA_SHA256", "SETTINGS_SHA256"),
                        help="Also update both tracked defaults if the existing LF-normalized hashes match")
    args = parser.parse_args()
    if args.refresh_defaults and not args.apply:
        parser.error("--refresh-defaults requires --apply")
    if os.geteuid() != 0:
        parser.error("Run as root on the existing production origin")
    os.umask(0o077)
    with (STATE / "release.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.apply:
            deploy(Path(__file__).resolve().parent.parent, args.apply, args.refresh_defaults)
        elif args.rollback:
            rollback(args.rollback)
        else:
            rotate_owner()


if __name__ == "__main__":
    main()
