"""Build or atomically install a verified R6 sibling of R5. Standard library only."""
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

OLD = "xiyin-nano-zh-ort-1.28.0-r5"
NEW = "xiyin-nano-zh-ort-1.28.0-r6"
START = "378bd8d8f8a30c8ae7d41873fae2f57c11c7b2b2f0969ed0f1d728b233d56b90"
TARGET = "284b74992607ea7eb80f40835d229408a01eaa4680a042baea54b563afc94fce"
MODELS = {OLD: "f720f85e0c4fced691b45c4ce935dbf9bda2329995325555ab3c92fe843033b1",
          NEW: "f5c0d62a2102964c661366ab844d4f4b99f47fe0ced169d345785f9a534f9b47"}
ADAPTER = "e77cdc46491d7d70bde0717e517e7ee2ddd5745b660823f523485da8378002e3"
FRAMES = "106ff18795da489cf7efb282065c08467ce54bc3ead74e2297740abf3e170401"
AUDIO = "4a08dfb1ec19f303fdeb1a45c2873a49bca92b506b75ebe0d25e9773578e2da9"
GAIN = .65
CLIPS = 112
SLICE = 768 * 1024
# The eight R5 acoustic heads follow this exact layout. Never accept file offsets from the patch.
OFFSETS = tuple(32292864 + 2 * SLICE * i for i in range(8))
LIMIT = 16_000_000
PREFIX = b"Xiyin-R6\x01"
HEADER = struct.Struct(">28sI")


def require(ok, subject="package"):
    if not ok:
        raise ValueError(f"Unexpected R6 {subject}")


def signature(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def fingerprint(marks):
    return sha256(json.dumps(marks, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_model(folder):
    marks = json.loads((folder / "files.json").read_bytes())
    require(fingerprint(marks) == MODELS.get(folder.name), "manifest")
    for name, value in marks.items():
        path = folder / "model" / name
        require(not path.is_symlink() and path.is_file() and signature(path) == value, name)
    return marks


def audio_files(folder):
    clips = {path.name: path for path in (folder / "short").iterdir()}
    clips["preview.wav"] = folder / "preview.wav"
    require(len(clips) == CLIPS and all(not p.is_symlink() and p.is_file() for p in clips.values()), "clips")
    require(fingerprint({k: signature(p) for k, p in clips.items()}) == AUDIO, "clip digests")
    return clips


def xor(a, b):
    require(len(a) == len(b) == SLICE, "projection")
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(SLICE, "little")


def build(root, package):
    base, new = root / OLD, root / NEW
    for folder in (base, new):
        verify_model(folder)
    delta = bytearray(PREFIX)
    with (base / "model/q.data").open("rb") as source, (new / "model/q.data").open("rb") as target:
        for position in OFFSETS:
            source.seek(position)
            target.seek(position)
            delta.extend(xor(source.read(SLICE), target.read(SLICE)))
    for name, path in sorted(audio_files(new).items()):
        delta.extend(HEADER.pack(name.encode("ascii"), path.stat().st_size))
        delta.extend(path.read_bytes())
    require(len(delta) < LIMIT, "payload size")
    with package.open("xb") as f:
        f.write(zlib.compress(delta, 8))
    print(signature(package), package.stat().st_size)


def read_delta(package, expected):
    require(not package.is_symlink() and package.is_file() and package.stat().st_size < LIMIT, "input")
    blob = package.read_bytes()
    require(sha256(blob).hexdigest() == expected, "digest")
    z = zlib.decompressobj()
    data = z.decompress(blob, LIMIT)
    require(z.eof and not z.unused_data and not z.unconsumed_tail and data.startswith(PREFIX), "compressed data")
    require(len(PREFIX) + len(OFFSETS) * SLICE < len(data) < LIMIT, "contents")
    return memoryview(data)[len(PREFIX):]


def update(stage, parts):
    data = stage / "model/q.data"
    require(not data.is_symlink() and data.stat().st_nlink == 1 and signature(data) == START, "staged weights")
    with data.open("r+b") as f:
        for offset in OFFSETS:
            f.seek(offset)
            changed = xor(f.read(SLICE), parts[:SLICE])
            f.seek(offset)
            f.write(changed)
            parts = parts[SLICE:]
    require(signature(data) == TARGET, "updated weights")
    (stage / "short").mkdir()
    for _ in range(CLIPS):
        require(len(parts) >= HEADER.size, "clip header")
        raw, size = HEADER.unpack(parts[:HEADER.size])
        name = raw.rstrip(b"\0").decode("ascii")
        require(re.fullmatch(r"(?:preview|[a-f0-9]{24})\.wav", name), "clip name")
        parts = parts[HEADER.size:]
        require(1000 < size <= min(len(parts), 500_000) and parts[:4] == b"RIFF" and parts[8:12] == b"WAVE")
        path = stage / name if name == "preview.wav" else stage / "short" / name
        with path.open("xb") as f:
            f.write(parts[:size])
        parts = parts[size:]
    require(not len(parts), "suffix")
    audio_files(stage)


def install(root, package, expected):
    base, dest = root / OLD, root / NEW
    require(root.is_absolute() and root.resolve() == root and not dest.exists() and not dest.is_symlink(), "target")
    require((base / "python").is_dir() and (base / "model").is_dir(), "base")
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
        (stage / "model").mkdir(parents=True)
        for name in marks:
            shutil.copyfile(base / "model" / name, stage / "model" / name)
        update(stage, parts)
        marks["q.data"] = TARGET
        (stage / "files.json").write_text(json.dumps(marks, indent=1), encoding="utf8")
        verify_model(stage)
        shutil.copytree(base / "python", stage / "python")
        require(not dest.exists() and not dest.is_symlink(), "target")
        stage.rename(dest)
    print("verified", NEW, TARGET, "short", CLIPS - 1)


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
