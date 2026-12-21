"""第十阶段的可重复发布包。只取 Git 中的固定路径，不读取账号、书房或运行配置。"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tarfile
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

import tomllib

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

import r3_deploy as release
from stage5_package import HARNESS
from web_gateway import ARTWORK, ASSETS

OLD = "0049a5e073eb013e7bc43b68474bcc8055bf78c5"
# Sorted SHA-256 manifest over the previous release, independent of Git's gzip version.
OLD_LIST = "698c8344de625bda1e8543c2d9c084989b2aa91ba1c32bbdfdb24c7ed4c02cd1"
R7 = "c6382cfa9855d4ba588bbe883dd6ccf7e872b371779a51b45c89d27f1f02c677"
VOICE = {
    "harness/voice_lab/distribute_sixth.py": "94d6702c4188bdadd61805665a08d437a7ae9751fa138ef38b944b6ea0217e4c",
    "harness/voice_lab/latency_sixth.py": "9272fac03225438f45d10943d2eb896553e75548a40899e5e3271b541a746d9b",
}
SUPPORT = {
    "giftia/__init__.py",
    "giftia/bond.py",
    "giftia/cli.py",
    "giftia/lifespan.py",
    "giftia/requests.py",
    "giftia/trigger.py",
    "giftia/ws.py",
    "harness/continuity.py",
    "harness/fixtures.py",
    "harness/isla-bundle/package.json",
    "harness/mock_model.py",
    "harness/pdf_pages.py",
    "harness/r3_deploy.py",
    "harness/stage1.py",
    "harness/stage5_recovery.py",
    "harness/switch_model.py",
}
LIVE = {p.as_posix() for p in release.FILES}
CONFIG = {p.as_posix() for p in release.DEFAULTS}
PROMOTED = {p.as_posix() for p in release.TENTH_EXISTING}
NEW = {p.as_posix() for p in release.TENTH_FILES} - PROMOTED
PACKAGE = LIVE | CONFIG | SUPPORT


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def checksums(files, names):
    return "".join(
        f"{digest(files[name])}  {name}\n" for name in sorted(names)
    ).encode()


def git(*args):
    return (
        subprocess.check_output(["git", "-c", "core.quotepath=false", *args], cwd=ROOT)
        .decode("utf8")
        .strip()
    )


def archive(path, sha, expected, *, lf=False):
    # Use the line endings from the original Windows release. Model helpers are LF.
    git(
        "-c",
        "core.autocrlf=" + ("false" if lf else "true"),
        "-c",
        "core.eol=lf",
        "archive",
        "--format=tar.gz",
        "--output",
        str(path),
        sha,
        "--",
        *sorted(expected),
    )
    result = {}
    with tarfile.open(path, "r:gz") as t:
        for entry in t:
            if entry.isdir():
                require(
                    any(name.startswith(entry.name + "/") for name in expected),
                    entry.name,
                )
                continue
            require(
                entry.isfile() and entry.name in expected and entry.name not in result,
                entry.name,
            )
            result[entry.name] = t.extractfile(entry).read()
    require(result.keys() == set(expected), "Incomplete archive")
    return result


def previous():
    require(
        len(release.FILES) == len(LIVE) == 108
        and len(NEW) == 10
        and len(PROMOTED) == 2
        and len(PACKAGE) == 126,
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
        b"ella-shell-harness-v20" in files["harness/web/sw.js"],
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
            subprocess.run(
                ["node", "--input-type=" + mode, "--check"], input=body, check=True
            )
    return len(changed & LIVE)


def build(sha, destination, delta):
    old = previous()
    require(delta.is_file() and delta.stat().st_size == 9775410, "Check r7.delta size")
    audio = delta.read_bytes()
    require(digest(audio) == R7, "Check r7.delta origin")
    require(not destination.exists(), "Use a new output folder")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=destination.parent) as temp:
        staged = Path(temp) / "package"
        staged.mkdir()
        program = staged / f"giftia-r3-{sha[:12]}.tar.gz"
        files = archive(program, sha, PACKAGE)
        tools = archive(staged / "voice-tools.tar.gz", sha, VOICE, lf=True)
        changed = check_sources(sha, old, files, tools)
        # This previously unmanaged helper is installed with LF on the ninth origin.
        legacy = "harness/legacy_web.py"
        old[legacy] = old[legacy].replace(b"\r\n", b"\n")
        (staged / "baseline.sha256").write_bytes(checksums(old, LIVE - NEW))
        (staged / "installed.sha256").write_bytes(checksums(files, LIVE))
        (staged / "r7.delta").write_bytes(audio)
        report = {
            "sha": sha,
            "files": len(files),
            "runtime": len(LIVE),
            "changed": changed,
            "added": len(NEW),
            "promoted": len(PROMOTED),
            "defaults": [
                digest(files[p.as_posix()].replace(b"\r\n", b"\n"))
                for p in release.DEFAULTS
            ],
            "archives": {
                p.name: [p.stat().st_size, digest(p.read_bytes())]
                for p in sorted(staged.iterdir())
            },
        }
        (staged / "release.json").write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf8", newline="\n"
        )
        staged.rename(destination)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--commit", default="HEAD")
    parser.add_argument(
        "--seventh", type=Path, help="Local r7.delta from the training pipeline"
    )
    parser.add_argument(
        "--check-base", action="store_true", help="Verify the previous manifest only"
    )
    args = parser.parse_args()
    if args.check_base:
        print("Verified previous files", len(previous()))
        return
    if not args.output or not args.seventh:
        parser.error("Supply an unused output path and --seventh")
    print(
        json.dumps(
            build(reviewed(args.commit), args.output.resolve(), args.seventh), indent=2
        )
    )


if __name__ == "__main__":
    main()
