"""第十二阶段发布。核对线上前版清单和 Git 里的新程序，声音候选独立交付。"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import r3_deploy as release
from package_tenth import SUPPORT, archive, checksums, digest, git, require
from stage5_package import HARNESS
from web_gateway import ARTWORK, ASSETS

OLD = "b196b6253b48b38e0a4661ff6621f3ea89329295"
OLD_LIST = "aff19f9740c5806f5e81d88f7d66480b317e36f44ed95da2aeb3e146238f3d23"
INITIAL = "00a9b62a074f0077753b681a7bea4c07f4d876ed"
INITIAL_LIST = "7ff5230b0f2fb4544751756aa2d860fb2b212a6f6b3569484363f7fb49166643"
FOLLOWUP = {f"giftia/{f}" for f in (
    "appraisal.py", "attention.py", "encounters.py", "endings.py", "ordinary.py", "ordinary_weights.json", "rapport.py",
)}
R9 = "d4a33857c73d75b3176b8c0b87ce984267cd8d35d7f0499cc86becc44501c01d"
VOICE = {
    "harness/voice_lab/distribute_sixth.py": "38e5594ef8c7002a5094032e1b618198c7a875f94e8575d3d5dd3b6f68ac8e21",
    "harness/voice_lab/latency_sixth.py": "0f19cb698c61369d35e02a138a54f29217821497e60f18fb9cc51311a16bf903",
}
LIVE = {p.as_posix() for p in release.FILES}
NEW = {p.as_posix() for p in release.TWELFTH_FILES}
DEFAULTS = {p.as_posix() for p in release.DEFAULTS}
PACKAGE = LIVE | DEFAULTS | SUPPORT


def previous(*, followup=False):
    require(
        len(release.FILES) == len(LIVE) == 126 and len(NEW) == 7 and len(PACKAGE) == 143,
        "Unexpected release inventory",
    )
    with TemporaryDirectory() as folder:
        if followup:
            old = archive(Path(folder) / "initial.tar.gz", INITIAL, PACKAGE)
            require(digest(checksums(old, LIVE)) == INITIAL_LIST, "Initial stage 12 installation does not match")
            return old
        old = archive(Path(folder) / "base.tar.gz", OLD, PACKAGE - NEW)
    require(digest(checksums(old, old)) == OLD_LIST, "Previous release does not match the deployed baseline")
    return old


def reviewed(commit):
    require(commit == "HEAD" or re.fullmatch("[0-9a-f]{40}", commit), "Use a full commit hash")
    sha = git("rev-parse", "--verify", commit + "^{commit}")
    require(
        git("for-each-ref", "--format=%(refname)", "--contains", sha, "refs/remotes/origin"),
        "Push and verify the reviewed commit first",
    )
    git("merge-base", "--is-ancestor", OLD, sha)
    return sha


def validate(sha, old, files, voice, *, followup=False):
    require({url: item[0] for url, item in ASSETS.items()} == release.ASSETS, "Gateway inventory mismatch")
    changes = set(git("diff", "--name-only", INITIAL if followup else OLD, sha).splitlines())
    changed = {path for path, data in files.items() if old.get(path) != data}
    require(
        (changed == FOLLOWUP if followup else changed - LIVE == {"harness/r3_deploy.py"})
        and changed == changes & PACKAGE,
        "Check unexpected changes to support files or default settings",
    )
    missing = {path for path in changes - LIVE if path.startswith(("giftia/", "harness/web/"))}
    require(not missing, f"Unlisted runtime paths {sorted(missing)}")
    require(b"ella-shell-harness-v22" in files["harness/web/sw.js"], "Check web cache version")
    require(not voice or {k: digest(v) for k, v in voice.items()} == VOICE, "Check voice installation tools")
    for url in ARTWORK:
        require(
            url.endswith(digest(files["harness/web" + url])[:8] + ".webp")
            and release.ASSETS[url] == url[1:]
            and "web" + url in HARNESS,
            url,
        )
    for name, body in (files | voice).items():
        local = (ROOT / name).read_bytes()
        if name.endswith(".webp"):
            require(body == local, name)
            continue
        require(body.replace(b"\r\n", b"\n") == local.replace(b"\r\n", b"\n"), name)
        if name.endswith(".py"):
            compile(body, name, "exec")
        elif name.endswith(".json"):
            json.loads(body)
        elif name.endswith(".toml"):
            tomllib.loads(body.decode("utf8"))
        elif name.endswith(".js"):
            mode = "module" if name.startswith("harness/isla-bundle/") else "commonjs"
            subprocess.run(["node", "--input-type=" + mode, "--check"], input=body, check=True)
    return len(changed & LIVE)


def build(sha, destination, delta=None, *, followup=False):
    if followup:
        require(delta is None, "Follow-up reuses the seven installed voices")
        git("merge-base", "--is-ancestor", INITIAL, sha)
    old = previous(followup=followup)
    require(not destination.exists(), "Use a new output folder")
    if delta:
        require(delta.is_file() and delta.stat().st_size == 12193450, "Check r9.delta size")
        audio = delta.read_bytes()
        require(digest(audio) == R9, "Check r9.delta origin")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "package"
        staged.mkdir()
        files = archive(staged / f"giftia-r3-{sha[:12]}.tar.gz", sha, PACKAGE)
        tools = archive(staged / "voice-tools.tar.gz", sha, VOICE, lf=True) if delta else {}
        count = validate(sha, old, files, tools, followup=followup)
        (staged / "baseline.sha256").write_bytes(checksums(old, LIVE if followup else LIVE - NEW))
        (staged / "installed.sha256").write_bytes(checksums(files, LIVE))
        if delta:
            (staged / "r9.delta").write_bytes(audio)
        report = dict(
            sha=sha,
            previous=INITIAL if followup else OLD,
            files=len(files),
            runtime=len(LIVE),
            changed=count,
            added=0 if followup else len(NEW),
            optional_voice="r9" if delta else None,
            defaults=[digest(files[p.as_posix()].replace(b"\r\n", b"\n")) for p in release.DEFAULTS],
            archives={p.name: [p.stat().st_size, digest(p.read_bytes())] for p in sorted(staged.iterdir())},
        )
        (staged / "release.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
        staged.rename(destination)
    return report


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, nargs="?")
    cli.add_argument("--commit", default="HEAD")
    cli.add_argument("--ninth", type=Path, help="Optional validated r9.delta from a local R8 installation")
    cli.add_argument("--check-base", action="store_true")
    cli.add_argument("--followup", action="store_true", help="Recheck all 126 files of the initial stage 12 rollout")
    args = cli.parse_args()
    if args.check_base:
        print("Verified previous files", len(previous(followup=args.followup)))
    elif args.output:
        print(json.dumps(build(reviewed(args.commit), args.output.resolve(), args.ninth, followup=args.followup), indent=2))
    else:
        cli.error("Supply an unused destination or --check-base")
