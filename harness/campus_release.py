"""Apply the first reviewed campus release with the existing R3 checkpoint mechanism."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from campus_files import BASELINE, BASELINE_SUM, ADDITIONS, TOOLS
import r3_deploy as release

SOURCE = Path(__file__).resolve().parents[1]


def verify_package(commit):
    manifest = json.loads((SOURCE/"campus-manifest.json").read_bytes())
    if not re.fullmatch("[a-f0-9]{40}", commit) or manifest.get("commit") != commit or manifest.get("base") != BASELINE:
        raise ValueError("Expected an approved production package, not a local rehearsal")
    targets = set(release.FILES) | set(ADDITIONS) | {Path(p) for p in TOOLS}
    if set(manifest["files"]) != {p.as_posix() for p in targets}:
        raise ValueError("Unexpected package paths")
    for path in targets:
        if (SOURCE/path).resolve() != SOURCE/path or sha256((SOURCE/path).read_bytes()).hexdigest() != manifest["files"][path.as_posix()]:
            raise ValueError("Unexpected package file")
    records = []
    for path in sorted(release.FILES, key=lambda p:p.as_posix()):
        live = release.live_path(path)
        if live.resolve() != live or not live.is_file():
            raise ValueError("Expected the verified origin layout")
        records.append(f"{sha256(live.read_bytes()).hexdigest()}  {path.as_posix()}\n")
    if sha256("".join(records).encode()).hexdigest() != BASELINE_SUM:
        raise ValueError("Running files differ from the verified predecessor")
    for path in ADDITIONS:
        live = release.live_path(path)
        if live.resolve() != live or live.exists() or live.is_symlink():
            raise ValueError("This is not the first campus installation")
    if (release.STATE/"campus.db").exists():
        raise ValueError("Existing game data needs a separate backup and upgrade plan")


def install_directories():
    for folder in ("game", "game/src", "game/campus", "game/art", "game/audio"):
        path = release.BASE/folder
        if path.resolve() != path:
            raise ValueError("Refusing a redirected game folder")
        if not path.exists():
            path.mkdir(mode=0o755)
            path.chmod(0o755)
        if not path.is_dir():
            raise ValueError("Unexpected game folder")


def main():
    import fcntl
    p = argparse.ArgumentParser(description=__doc__)
    choices = p.add_mutually_exclusive_group(required=True)
    choices.add_argument("--check", metavar="COMMIT")
    choices.add_argument("--apply", metavar="COMMIT")
    choices.add_argument("--rollback", type=Path)
    args = p.parse_args()
    if os.geteuid() != 0:
        p.error("Use the authorized origin release account")
    os.umask(0o077)
    with (release.STATE/"release.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if not args.rollback:
            verify_package(args.check or args.apply)
        release.FILES += ADDITIONS
        if args.check:
            release.validate_payload(SOURCE, release.FILES)
        elif args.apply:
            install_directories()
            release.deploy(SOURCE, args.apply)
        else:
            release.rollback(args.rollback)


if __name__ == "__main__":
    main()
