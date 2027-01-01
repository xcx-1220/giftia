"""Build and rehearse the reviewed campus update, leaving the production origin untouched."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
from io import BytesIO

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from campus_files import ADDITIONS, BASELINE, BASELINE_SUM, CHANGES, TOOLS
import r3_deploy as release
from package_tenth import archive, checksums, digest, git, require

LIVE = {p.as_posix() for p in release.FILES}
NEW = {p.as_posix() for p in ADDITIONS}
FILES = LIVE | NEW
RELEASE_TOOLS = TOOLS


def previous():
    require(len(LIVE) == 126, "Check the phase 12 inventory")
    with TemporaryDirectory() as temp:
        old = archive(Path(temp)/"old.tar.gz", BASELINE, LIVE | (RELEASE_TOOLS - {"harness/campus_release.py"}))
    require(digest(checksums(old, LIVE)) == BASELINE_SUM, "Review the origin version first")
    return old


def gather(commit):
    old = previous()
    if commit:
        require(bool(re.fullmatch("[0-9a-f]{40}", commit)), "Provide a full reviewed commit")
        git("merge-base", "--is-ancestor", BASELINE, commit)
        require(git("for-each-ref", "--format=%(refname)", "--contains", commit, "refs/remotes/origin"),
                "No remote tracking reference contains the reviewed commit")
        with TemporaryDirectory() as temp:
            files = archive(Path(temp)/"new.tar.gz", commit, FILES | RELEASE_TOOLS)
    else:
        # A local rehearsal can never be applied through campus_release.
        files = dict(old)
        git("diff", "--quiet", BASELINE, "--", *sorted((LIVE - set(CHANGES)) |
            (RELEASE_TOOLS - {"harness/campus_release.py"})))
        for name in set(CHANGES) | NEW | {"harness/campus_release.py"}:
            path = ROOT/name
            require(path.resolve() == path and path.is_file(), name)
            files[name] = path.read_bytes()
    require({name for name in old if old[name] != files[name]} == set(CHANGES), "Unexpected changes to chat")
    require(set(files) == FILES | RELEASE_TOOLS and not NEW & LIVE, "Inventory differs")
    require(b"ella-shell-harness-v23" in files["harness/web/sw.js"], "Check shell cache")
    for name, data in files.items():
        if name.endswith(".py"):
            compile(data, name, "exec")
        if name.endswith(".js") and (name.startswith("game/src/") or name in CHANGES):
            subprocess.run(["node", "--check", "-"], input=data, check=True)
    return old, files


def drill(old, files):
    """Run the existing validator and checkpoint reader only against disposable fixture paths."""
    originals = release.BASE, release.FILES, release.STATE, release.DATA
    with TemporaryDirectory(prefix="campus-trial-") as temp:
        base = Path(temp).resolve()
        incoming, target, checkpoint = base/"candidate", base/"simulation", base/"restore"
        for folder, items in ((incoming, files), (target, old), (checkpoint/"source", old)):
            for name, data in items.items():
                path = folder/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        try:
            release.BASE = target
            release.STATE, release.DATA = base/"state", base/"data"
            release.FILES = tuple(PurePosixPath(p.as_posix()) for p in release.FILES + ADDITIONS)
            marks = {str(path): digest(old[path.as_posix()]) if path.as_posix() in old else None
                     for path in release.FILES}
            (checkpoint/"files.json").write_text(json.dumps(marks), encoding="utf-8")
            payload = release.validate_payload(incoming, release.FILES)
            for path, data in payload.items():
                dest = target/path
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            require(all((target/p).read_bytes() == files[p] for p in FILES), "Stage failed")
            # The production atomic writer uses Linux fchown/fchmod. Keep the same checkpoint
            # checks on Windows with just the final write redirected to this temporary directory.
            writer = release.replace
            def fixture_write(path, data):
                require(path.resolve().is_relative_to(target), "Not a fixture")
                path.write_bytes(data)
            release.replace = fixture_write
            try:
                release.restore_code(checkpoint)
            finally:
                release.replace = writer
            require(all((target/p).read_bytes() == old[p] for p in LIVE), "Rollback mismatch")
            require(not any((target/p).exists() for p in NEW), "Unexpected leftover game file")
        finally:
            release.BASE, release.FILES, release.STATE, release.DATA = originals


def build(out, commit):
    old, files = gather(commit)
    drill(old, files)
    baseline, installed = checksums(old, LIVE), checksums(files, FILES)
    print(f"Verified {len(LIVE)} prior, {len(FILES)} staged, {len(CHANGES)} updated. Fixture rollback passed.")
    if out is None:
        return
    out.mkdir(parents=True, exist_ok=False)
    (out/"baseline.sha256").write_bytes(baseline)
    (out/"installed.sha256").write_bytes(installed)
    body = {"base":BASELINE, "commit":commit, "files":{n:digest(v) for n,v in files.items()}}
    files["campus-manifest.json"] = json.dumps(body, sort_keys=True, indent=2).encode()
    name = ("giftia-campus-"+commit[:12] if commit else "campus-rehearsal")+".tar.gz"
    with tarfile.open(out/name, "x:gz") as folder:
        for n,data in sorted(files.items()):
            entry = tarfile.TarInfo("release/"+n)
            entry.size = len(data)
            folder.addfile(entry, BytesIO(data))
    with tarfile.open(out/name, "r:gz") as folder:
        require(all(folder.extractfile("release/"+n).read()==data for n,data in files.items()), "Archive check failed")
    with (out/name).open("rb") as stream:
        h = sha256()
        for block in iter(lambda:stream.read(1024*1024), b""):
            h.update(block)
    (out/"package.sha256").write_bytes(f"{h.hexdigest()}  {name}\n".encode())
    print(name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit")
    parser.add_argument("--out", type=Path)
    options = parser.parse_args()
    build(options.out, options.commit)
