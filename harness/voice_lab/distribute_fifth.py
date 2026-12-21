"""Build or atomically install a pinned R5 sibling of R4. The installer uses only the standard library."""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import file_digest, sha256
from pathlib import Path
import json
import os
import re
import shutil
import struct
import tempfile
import zlib

OLD = "xiyin-nano-zh-ort-1.28.0-r4"
NEW = "xiyin-nano-zh-ort-1.28.0-r5"
START = "0d1841d8e97315bd1565c3f1889a794da541666fadeba2c71dfc585abaa462c8"
TARGET = "378bd8d8f8a30c8ae7d41873fae2f57c11c7b2b2f0969ed0f1d728b233d56b90"
MODELS = {OLD: "b94e633515fac7b1859d3f9552e9779c6009cd114d3ceebe76d8e9a8290359be",
          NEW: "f720f85e0c4fced691b45c4ce935dbf9bda2329995325555ab3c92fe843033b1"}
AUDIO = "6f34e6328b62972c2376fc6a260559e83f22d251805cb0920fdcb96c023cee27"
ADAPTER = "1fc018087fde331d8fe7fd0bdb8aec7f3e15f5376ade2b58d1cc224d1ccc3a85"
FRAMES = "d8d45dec4a4412e46e32e503dcfafee5f62c2c3ee9c8b4dedde22039a417c0f2"
SLICE = 768*1024
LIMIT = 10_000_000
PREFIX = b"Xiyin-R5\x01"
HEADER = struct.Struct(">28sI")


def require(ok, subject="package"):
    if not ok:
        raise ValueError(f"Unexpected R5 {subject}")


def signature(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def fingerprint(marks):
    return sha256(json.dumps(marks, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_model(folder):
    marks = json.loads((folder / "files.json").read_bytes())
    require(fingerprint(marks) == MODELS[folder.name], "base manifest")
    for name, value in marks.items():
        require(signature(folder / "model" / name) == value, name)
    return marks


def audio_files(folder):
    clips = {p.name: p for p in (folder / "short").glob("*.wav")}
    clips["preview.wav"] = folder / "preview.wav"
    require(len(clips) == 48 and fingerprint({k: signature(p) for k, p in clips.items()}) == AUDIO, "audio")
    return clips


def xor(a, b):
    require(len(a) == len(b) == SLICE, "projection")
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(SLICE, "little")


def build(root, package):
    from merge import projections
    base, new = root / OLD, root / NEW
    for folder in (base, new):
        verify_model(folder)
    delta = bytearray(PREFIX)
    # XOR only the eight affected projections. No dependencies, voices or source recordings are fetched.
    with (base / "model/q.data").open("rb") as original:
        for position, values, _ in projections(new / "model"):
            original.seek(position)
            delta.extend(struct.pack(">Q", position))
            delta.extend(xor(original.read(SLICE), values.tobytes()))
    require(len(delta) == len(PREFIX) + 8*(8+SLICE))
    for name, path in sorted(audio_files(new).items()):
        delta.extend(HEADER.pack(name.encode("ascii"), path.stat().st_size))
        delta.extend(path.read_bytes())
    require(len(delta) < LIMIT)
    with package.open("xb") as f:
        f.write(zlib.compress(delta, 8))
    print(signature(package), package.stat().st_size)


def read_delta(package, expected):
    require(not package.is_symlink() and package.is_file() and package.stat().st_size < LIMIT, "input")
    blob = package.read_bytes()
    require(sha256(blob).hexdigest() == expected, "digest")
    stream = zlib.decompressobj()
    contents = stream.decompress(blob, LIMIT)
    require(stream.eof and not stream.unused_data and not stream.unconsumed_tail and contents.startswith(PREFIX))
    return memoryview(contents)[len(PREFIX):]


def update(stage, parts):
    data = stage / "model/q.data"
    require(data.stat().st_nlink == 1 and signature(data) == START, "staged weights")
    positions = []
    with data.open("r+b") as f:
        for _ in range(8):
            offset, = struct.unpack(">Q", parts[:8])
            require(offset+SLICE <= data.stat().st_size and all(abs(offset-p) >= SLICE for p in positions))
            positions.append(offset)
            f.seek(offset)
            updated = xor(f.read(SLICE), parts[8:8+SLICE])
            f.seek(offset)
            f.write(updated)
            parts = parts[8+SLICE:]
    seen = set()
    for _ in range(48):
        raw, size = HEADER.unpack(parts[:HEADER.size])
        name = raw.rstrip(b"\0").decode("ascii")
        require(re.fullmatch(r"(?:preview|[a-f0-9]{24})\.wav", name) and name not in seen, "clip name")
        seen.add(name)
        parts = parts[HEADER.size:]
        require(1000 < size <= min(len(parts), 500_000) and parts[:4] == b"RIFF" and parts[8:12] == b"WAVE")
        path = stage / name if name == "preview.wav" else stage / "short" / name
        path.write_bytes(parts[:size])
        parts = parts[size:]
    require(not len(parts))
    audio_files(stage)


def install(root, package, expected):
    base, dest = root / OLD, root / NEW
    require(root.is_absolute() and root.resolve() == root and not dest.exists() and not dest.is_symlink(), "target")
    require(not base.is_symlink() and (base / "python").is_dir() and (base / "short").is_dir(), "base")
    if os.name == "posix":
        require(os.geteuid() == 0 and str(root) == "/opt/giftia-harness/voice", "installation root")
    for path in (root, base, *base.rglob("*")):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "base entry")
        if os.name == "posix":
            require(path.stat().st_uid == 0 and not path.stat().st_mode & 0o022, "permissions")
    marks = verify_model(base)
    parts = read_delta(package, expected)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / NEW
        shutil.copytree(base, stage)
        update(stage, parts)
        marks["q.data"] = TARGET
        (stage / "files.json").write_text(json.dumps(marks, indent=1), encoding="utf8")
        verify_model(stage)
        require(not dest.exists() and not dest.is_symlink(), "target")
        stage.rename(dest)
    print("verified", NEW, TARGET, "short", 47)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("delta", type=Path)
    task = cli.add_mutually_exclusive_group(required=True)
    task.add_argument("--build", action="store_true")
    task.add_argument("--install", metavar="SHA256")
    args = cli.parse_args()
    if args.build:
        build(args.root, args.delta)
    else:
        install(args.root, args.delta, args.install)
