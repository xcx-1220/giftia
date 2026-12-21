"""第十一阶段的可重复发布包。只取 Git 中的固定路径，不读取账号、书房或运行配置。"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import tomllib

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import r3_deploy as release
from stage5_package import HARNESS
from web_gateway import ARTWORK, ASSETS

OLD = "58d80e52a1a0c765c59ea5d65667d839f07374f8"
# Sorted SHA-256 manifest over the previous release, independent of Git's gzip version.
OLD_LIST = "39cc117b8f7d0755539443efdbb5f5bd787ecf2cee46b8adc03b63c237e682c4"
R8 = "eeb355f7f86cfde56f4ef02611c3ed99058f1095d58a64ba15a6c9c20af3bee1"
VOICE = {
    "harness/voice_lab/distribute_sixth.py": "b7b24f6eb2718e9143a93a3a4eb8f857c4aa23ae3b01355e78edc3907db8bd2e",
    "harness/voice_lab/latency_sixth.py": "706c55b7b2b0462ce2630bcc4e2c6845c67c9340ec906d00ec70f33987a6f17b",
}
from package_tenth import SUPPORT, archive, checksums, digest, git, require

LIVE = {p.as_posix() for p in release.FILES}
CONFIG = {p.as_posix() for p in release.DEFAULTS}
PROMOTED = {p.as_posix() for p in release.ELEVENTH_EXISTING}
NEW = {p.as_posix() for p in release.ELEVENTH_FILES} - PROMOTED
PACKAGE = LIVE | CONFIG | SUPPORT


def previous():
    require(
        len(release.FILES) == len(LIVE) == 119 and len(NEW) == 10 and len(PROMOTED) == 1 and len(PACKAGE) == 136,
        "Unexpected release inventory",
    )
    with TemporaryDirectory() as folder:
        old = archive(Path(folder) / "base.tar.gz", OLD, PACKAGE - NEW)
    require(digest(checksums(old, old)) == OLD_LIST, "Previous file list mismatch")
    return old


def reviewed(commit):
    require(
        commit == "HEAD" or re.fullmatch("[0-9a-f]{40}", commit),
        "Use a full commit hash",
    )
    sha = git("rev-parse", "--verify", commit + "^{commit}")
    require(
        git("for-each-ref", "--format=%(refname)", "--contains", sha, "refs/remotes"),
        "Check that the commit was pushed and fetch the matching remote branch",
    )
    git("merge-base", "--is-ancestor", OLD, sha)
    return sha


def check_sources(sha, old, files, voice):
    require(
        {url: item[0] for url, item in ASSETS.items()} == release.ASSETS,
        "Gateway inventory mismatch",
    )
    delta = set(git("diff", "--name-only", OLD, sha).splitlines())
    changed = {k for k, v in files.items() if old.get(k) != v}
    require(
        changed - LIVE == {"harness/r3_deploy.py"} and changed == delta & PACKAGE,
        "Check support files and default configuration",
    )
    missing = {p for p in delta - LIVE if p.startswith(("giftia/", "harness/web/"))}
    require(not missing, f"Check unlisted runtime files {sorted(missing)}")
    require(
        b"ella-shell-harness-v21" in files["harness/web/sw.js"],
        "Check web cache version",
    )
    require({k: digest(v) for k, v in voice.items()} == VOICE, "Voice tools mismatch")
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


def build(sha, destination, delta):
    old = previous()
    require(delta.is_file() and delta.stat().st_size == 10071543, "Check r8.delta size")
    audio = delta.read_bytes()
    require(digest(audio) == R8, "Check r8.delta origin")
    require(not destination.exists(), "Use a new output folder")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / "package"
        staged.mkdir()
        program = staged / f"giftia-r3-{sha[:12]}.tar.gz"
        files = archive(program, sha, PACKAGE)
        tools = archive(staged / "voice-tools.tar.gz", sha, VOICE, lf=True)
        changed = check_sources(sha, old, files, tools)
        # 第十版在正式站沿用本机安装的 LF 寿命模块，本次首次跟随发布清单一起校验。
        for module in PROMOTED:
            old[module] = old[module].replace(b"\r\n", b"\n")
        (staged / "baseline.sha256").write_bytes(checksums(old, LIVE - NEW))
        (staged / "installed.sha256").write_bytes(checksums(files, LIVE))
        (staged / "r8.delta").write_bytes(audio)
        report = {
            "sha": sha,
            "files": len(files),
            "runtime": len(LIVE),
            "changed": changed,
            "added": len(NEW),
            "promoted": len(PROMOTED),
            "defaults": [digest(files[p.as_posix()].replace(b"\r\n", b"\n")) for p in release.DEFAULTS],
            "archives": {p.name: [p.stat().st_size, digest(p.read_bytes())] for p in sorted(staged.iterdir())},
        }
        (staged / "release.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n")
        staged.rename(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument("--eighth", type=Path, help="Local r8.delta from the training pipeline")
    parser.add_argument("--check-base", action="store_true", help="Verify the previous manifest only")
    args = parser.parse_args()
    if args.check_base:
        print("Verified previous files", len(previous()))
        return
    if not args.output or not args.eighth:
        parser.error("Supply an unused output path and --eighth")
    print(json.dumps(build(reviewed(args.commit), args.output.resolve(), args.eighth), indent=2))


if __name__ == "__main__":
    main()
