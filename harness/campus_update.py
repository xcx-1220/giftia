"""Release an incremental campus update. The initial installation uses campus_release.py."""
import argparse
from contextlib import ExitStack, closing
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from campus_files import ADDITIONS, TOOLS

SUPPORT = (TOOLS - {"harness/campus_release.py"}) | {"harness/campus_update.py"}
SOURCE = Path("/opt/giftia-harness/source")
STATE = Path("/var/lib/giftia-harness")


def require(test, reason):
    if not test:
        raise ValueError(reason)


def checksum(data):
    return sha256(data).hexdigest()


def listing(hashes):
    return "".join(f"{hashes[n]}  {n}\n" for n in sorted(hashes)).encode("ascii")


def runtime(release):
    return {p.as_posix() for p in release.FILES + ADDITIONS}


def checked(path, digest):
    require(path.resolve() == path and path.is_file() and checksum(path.read_bytes()) == digest,
            f"Unexpected file {path}")


def stage(source, live, meta):
    """Fill the rest of the release from unchanged, individually authenticated assets only."""
    old, target = meta["before"], meta["after"]
    require(old.keys() <= target.keys(), "No removals during an incremental update")
    for name, digest in old.items():
        checked(live / name, digest)
    for name, digest in target.items():
        path = source / name
        require(path.resolve() == path and not path.is_symlink(), "Redirected candidate")
        if not path.exists() and old.get(name) == digest:
            path.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(live / name, path)
        checked(path, digest)


def git(*args):
    return subprocess.check_output(["git", "-c", "core.quotePath=false", *args], cwd=ROOT).decode().strip()


def snapshot(commit, names, out):
    git("-c", "core.autocrlf=true", "-c", "core.eol=lf", "archive", "--format=tar",
        "--output", str(out), commit, "--", *sorted(names))
    with tarfile.open(out, "r:") as stream:
        result = {e.name: stream.extractfile(e).read() for e in stream if e.isfile()}
    require(result.keys() == names, "Archive differs from release inventory")
    return result


def check_paths(meta):
    for name in (*meta["before"], *meta["after"]):
        p = PurePosixPath(name)
        require(re.fullmatch(r"[a-zA-Z0-9._/-]+", name) and p.parts[0] in ("game", "giftia", "harness", "web")
                and ".." not in p.parts and p.as_posix() == name, "Bad inventory path")
        if name in meta["after"] and meta["before"].get(name) != meta["after"][name]:
            require(name.startswith("game/") or name in {
                "harness/campus_memory.py", "harness/campus_files.py", "harness/web_campus.py",
                "harness/web/chat.js", "harness/web/chat.css", "harness/web/index.html", "harness/web/sw.js"
            }, "Unrelated runtime change: " + name)


def simulate(temp, release, meta, previous, payload):
    """Use real deploy/rollback and SQLite backup with fake service boundaries."""
    with ExitStack() as stack:
        for attr in ("BASE", "STATE", "DATA", "RELEASES"):
            root = temp / attr
            root.mkdir()
            stack.enter_context(patch.object(release, attr, root))
        live = release.BASE
        candidate = temp / "candidate"
        for folder, items in ((live, previous), (candidate, payload)):
            for name, raw in items.items():
                dest = folder / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(raw)
        stage(candidate, live, meta)
        for path in (release.DATA / "giftia.db", *(release.STATE / (key+".db") for key in
                     ("web", "web-revocations", "web-sessions", "campus"))):
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE synthetic (k INTEGER)")
                db.execute("INSERT INTO synthetic VALUES (14)")
        for method in ("healthy", "systemctl", "await_health", "verify_public"):
            stack.enter_context(patch.object(release, method))
        stack.enter_context(patch.object(release, "tunnel_pid", return_value="15"))
        stack.enter_context(patch.object(release, "active_jobs", return_value=0))
        paths = tuple(PurePosixPath(name) for name in sorted(meta["after"]))
        stack.enter_context(patch.object(release, "FILES", paths))

        def fixture_writer(path, data):
            require(path.resolve().is_relative_to(live), "Unsafe simulation")
            path.write_bytes(data)

        stack.enter_context(patch.object(release, "replace", fixture_writer))
        release.deploy(candidate, meta["commit"], include_campus=True)
        for name, digest in meta["after"].items():
            checked(live / name, digest)
        checkpoint, = release.RELEASES.iterdir()
        require(len(list(checkpoint.glob("*.db"))) == 5, "Backup inventory")
        with closing(sqlite3.connect(release.STATE / "campus.db")) as db, db:
            db.execute("UPDATE synthetic SET k=15")
        release.rollback(checkpoint)
        for name, digest in meta["before"].items():
            checked(live / name, digest)
        for name in meta["after"].keys() - meta["before"].keys():
            require(not (live/name).exists(), "Rollback left new code")
        for folder, value in ((checkpoint, 14), (release.STATE, 15)):
            with closing(sqlite3.connect(folder / "campus.db")) as db:
                require(db.execute("SELECT k FROM synthetic").fetchall() == [(value,)], "Save lost on rollback")


def build(out, base, base_sum, commit):
    import r3_deploy as release
    require(all(re.fullmatch("[0-9a-f]{40}", rev) for rev in (base, commit)), "Full commit required")
    require(git("rev-parse", "HEAD") == commit, "Run the update tool from the reviewed commit")
    git("merge-base", "--is-ancestor", base, commit)
    names = runtime(release)
    tracked = set(git("ls-tree", "-r", "--name-only", base).splitlines())
    with TemporaryDirectory(prefix="campus-update-") as working:
        temp = Path(working).resolve()
        previous = snapshot(base, names & tracked, temp / "old.tar")
        candidate = snapshot(commit, names | SUPPORT, temp / "new.tar")
        old = {n: checksum(b) for n, b in previous.items()}
        new = {n: checksum(candidate[n]) for n in names}
        require(checksum(listing(old)) == base_sum, "Wrong predecessor inventory")
        changed = {n for n in names if old.get(n) != new[n]}
        require(changed, "No update")
        meta = dict(base=base, commit=commit, before=old, after=new)
        check_paths(meta)
        for name in changed | SUPPORT:
            if name.endswith(".py"):
                compile(candidate[name], name, "exec")
            elif name.endswith(".js"):
                subprocess.run(["node", "--check", "-"], input=candidate[name], check=True)
        payload = {n: candidate[n] for n in changed | SUPPORT | {"harness/campus_files.py"}}
        payload["campus-update.json"] = json.dumps(meta, sort_keys=True, indent=2).encode()
        simulate(temp, release, meta, previous, payload)
    out.mkdir(exist_ok=False, parents=True)
    (out / "baseline.sha256").write_bytes(listing(old))
    (out / "installed.sha256").write_bytes(listing(new))
    file = out / ("giftia-update-"+commit[:12]+".tar.gz")
    with tarfile.open(file, "x:gz") as stream:
        for name, raw in sorted(payload.items()):
            entry = tarfile.TarInfo("release/"+name)
            entry.size = len(raw)
            stream.addfile(entry, BytesIO(raw))
    with tarfile.open(file, "r:gz") as stream:
        require(len(stream.getmembers()) == len(payload), "Unexpected item count")
        for name, raw in payload.items():
            require(stream.extractfile("release/"+name).read() == raw, "Corrupt archive")
    (out/"package.sha256").write_bytes(listing({file.name:checksum(file.read_bytes())}))
    print(json.dumps(dict(old=len(old), new=len(new), changed=sorted(changed), release=checksum(listing(new)),
                          archive=checksum(file.read_bytes()), rollback="PASS")))


def run(args):
    import fcntl
    require(os.geteuid() == 0, "Use the authorized release account")
    os.umask(0o077)
    meta = json.loads((ROOT/"campus-update.json").read_bytes())
    require(meta["commit"] == args.commit and meta["base"] == args.base, "Wrong release")
    check_paths(meta)
    old, new = meta["before"], meta["after"]
    require(checksum(listing(old)) == args.base_sum, "Wrong baseline")
    for name, values in (("baseline", old), ("installed", new)):
        require((ROOT.parent/(name+".sha256")).read_bytes() == listing(values), "Invalid checksum file")
    with (STATE/"release.lock").open("a") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.rollback:
            for name, digest in new.items():
                checked(SOURCE/name, digest)
            require((args.rollback/"commit").read_text().strip() == args.commit, "Wrong recovery point")
        else:
            stage(ROOT, SOURCE, meta)
            for name in new.keys() - old.keys():
                require(not (SOURCE/name).exists() and not (SOURCE/name).is_symlink()
                        and (SOURCE/name).parent.is_dir(), "Unexpected new target")
        import r3_deploy as release
        require(release.BASE == SOURCE and release.STATE == STATE and runtime(release) == new.keys(), "Inventory")
        release.FILES += ADDITIONS
        if args.rollback:
            release.rollback(args.rollback)
        else:
            release.validate_payload(ROOT, release.FILES)
            if args.apply:
                release.deploy(ROOT, args.commit, include_campus=True)
        for name, digest in (new if args.apply else old).items():
            checked(SOURCE/name, digest)
        print("Verified", args.commit, "files", len(new), "updated", sum(old.get(k) != v for k,v in new.items()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    op = parser.add_mutually_exclusive_group(required=True)
    op.add_argument("--pack", type=Path)
    op.add_argument("--check", action="store_true")
    op.add_argument("--apply", action="store_true")
    op.add_argument("--rollback", type=Path)
    parser.add_argument("--base", required=True)
    parser.add_argument("--base-sum", required=True)
    parser.add_argument("--commit", required=True)
    args = parser.parse_args()
    if args.pack:
        build(args.pack, args.base, args.base_sum, args.commit)
    else:
        run(args)
