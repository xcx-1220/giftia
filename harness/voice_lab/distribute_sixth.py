"""Build or atomically install a verified R6, R7, R8 or R9 sibling. Standard library only."""
from __future__ import annotations

from argparse import ArgumentParser
from dataclasses import dataclass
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
# The eight acoustic heads follow this exact layout. Never accept file offsets from the patch.
OFFSETS = tuple(32292864 + 2 * SLICE * i for i in range(8))
LIMIT = 16_000_000
PREFIX = b"Xiyin-R6\x01"
HEADER = struct.Struct(">28sI")


@dataclass(frozen=True)
class Release:
    """Local allow-list. Neither file paths nor offsets, formats or expected hashes come from the patch."""
    OLD: str
    NEW: str
    START: str
    TARGET: str
    MODEL: str
    ADAPTER: str
    FRAMES: str
    AUDIO: str
    GAIN: float
    CLIPS: int
    PREFIX: bytes
    MAX_UNPACKED: int = LIMIT

    def verify_model(self, folder):
        return verify_model(folder, self)

    def audio_files(self, folder):
        return audio_files(folder, self)


R6 = Release(OLD, NEW, START, TARGET, MODELS[NEW], ADAPTER, FRAMES, AUDIO, GAIN, CLIPS, PREFIX)
R7 = Release(NEW, "xiyin-nano-zh-ort-1.28.0-r7", TARGET,
             "fac65a0ce78bcc9cdae54cc838af1b873d22c2c22e4e52038e3a7c81c68a0d76",
             "09c8fc0e911851b4a6780d373604222ab138884fd4b2637c444084e66c4c6188",
             "d07e9ea46f0213ebe0c99738348d47c92ade71f8b23e3d51133bb3f262a240ef",
             "293bb9b0a678c1e4d44acca0dfaceef15b193e859e04c484f2f46a216cbbfec0",
             "dd28e1a53a1d89df2cd2c356bcf2c5fbdc79cbe6fe7c12492af6c4dd445a02a9",
             .65, 180, b"Xiyin-R7\x01")
MODELS[R7.NEW] = R7.MODEL
R8 = Release(R7.NEW, "xiyin-nano-zh-ort-1.28.0-r8", R7.TARGET,
             "226f0c52439f9c39488bdc8aaa4797d245ec7ac6525af130e848fbb865ee2860",
             "d328fa169e7e74757c608d109b01ef87e3d331b00d47942a6d79793f10da2ee5",
             "b00f7561e8f792e79c7b62bade51bbb1a2c543e4da9600e5cbbbbc201c0de8ae",
             "5abc54d8bb9facb4933b11a0e6e6626e37a51d0520762b63940ec1e7b902d211",
             "3d4e1d5793aa440f932cca4c40d1fe584377f7dc719d027b006684b8f4475418",
             .8, 211, b"Xiyin-R8\x01")
MODELS[R8.NEW] = R8.MODEL
# R9's verified 244 audio files plus header and projections occupy 17,345,785 bytes.
# Its input and the decompression limit for previous releases stay capped at 16 MB.
R9 = Release(R8.NEW, "xiyin-nano-zh-ort-1.28.0-r9", R8.TARGET,
             "8cdfe420150f30a1a34073c3b168c2925ef167c2226cdfbe3c1a078f87103e07",
             "eeeb5b4c1ce74513eb41cb01eb30ad6a9318cd86a07b02cfdaf9e78f1fceefb1",
             "f8ef359b8b49268a63caee23a9ff96478b060bea58c42ae7a6883a6b34fdd165",
             "1a08066c6e9fd0b74b7bd2ed8cc5d5c657d259febd4544cf80941d3c106eeb8a",
             "305ade6551b655d9e46cdbc5011d94799cd05aa5a4848a54deb79f98f873c780",
             .65, 244, b"Xiyin-R9\x01", 17_345_786)


def require(ok, subject="package"):
    if not ok:
        raise ValueError(f"Unexpected voice {subject}")


def signature(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def fingerprint(marks):
    return sha256(json.dumps(marks, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_model(folder, release=R6):
    marks = json.loads((folder / "files.json").read_bytes())
    expected = {release.OLD: MODELS[release.OLD], release.NEW: release.MODEL}
    require(fingerprint(marks) == expected.get(folder.name), "manifest")
    for name, value in marks.items():
        path = folder / "model" / name
        require(not path.is_symlink() and path.is_file() and signature(path) == value, name)
    return marks


def audio_files(folder, release=R6):
    clips = {path.name: path for path in (folder / "short").iterdir()}
    clips["preview.wav"] = folder / "preview.wav"
    require(len(clips) == release.CLIPS and all(not p.is_symlink() and p.is_file() for p in clips.values()), "clips")
    require(fingerprint({k: signature(p) for k, p in clips.items()}) == release.AUDIO, "clip digests")
    return clips


def xor(a, b):
    require(len(a) == len(b) == SLICE, "projection")
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).to_bytes(SLICE, "little")


def build(root, package, release=R6):
    base, new = root / release.OLD, root / release.NEW
    for folder in (base, new):
        verify_model(folder, release)
    delta = bytearray(release.PREFIX)
    with (base / "model/q.data").open("rb") as source, (new / "model/q.data").open("rb") as target:
        for position in OFFSETS:
            source.seek(position)
            target.seek(position)
            delta.extend(xor(source.read(SLICE), target.read(SLICE)))
    for name, path in sorted(audio_files(new, release).items()):
        delta.extend(HEADER.pack(name.encode("ascii"), path.stat().st_size))
        delta.extend(path.read_bytes())
    require(len(delta) < release.MAX_UNPACKED, "payload size")
    with package.open("xb") as f:
        f.write(zlib.compress(delta, 8))
    print(signature(package), package.stat().st_size)


def read_delta(package, expected, release=R6):
    require(not package.is_symlink() and package.is_file() and package.stat().st_size < LIMIT, "input")
    blob = package.read_bytes()
    require(sha256(blob).hexdigest() == expected, "digest")
    z = zlib.decompressobj()
    data = z.decompress(blob, release.MAX_UNPACKED)
    require(z.eof and not z.unused_data and not z.unconsumed_tail and data.startswith(release.PREFIX), "compressed data")
    require(len(release.PREFIX) + len(OFFSETS) * SLICE < len(data) < release.MAX_UNPACKED, "contents")
    return memoryview(data)[len(release.PREFIX):]


def update(stage, parts, release=R6):
    data = stage / "model/q.data"
    require(not data.is_symlink() and data.stat().st_nlink == 1 and signature(data) == release.START, "staged weights")
    with data.open("r+b") as f:
        for offset in OFFSETS:
            f.seek(offset)
            changed = xor(f.read(SLICE), parts[:SLICE])
            f.seek(offset)
            f.write(changed)
            parts = parts[SLICE:]
    require(signature(data) == release.TARGET, "updated weights")
    (stage / "short").mkdir()
    for _ in range(release.CLIPS):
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
    audio_files(stage, release)


def install(root, package, expected, release=R6):
    base, dest = root / release.OLD, root / release.NEW
    require(root.is_absolute() and root.resolve() == root and not dest.exists() and not dest.is_symlink(), "target")
    require((base / "python").is_dir() and (base / "model").is_dir(), "base")
    if os.name == "posix":
        require(os.geteuid() == 0 and str(root) == "/opt/giftia-harness/voice", "installation root")
    for path in (root, base, *base.rglob("*")):
        require(not path.is_symlink() and (path.is_dir() or path.is_file()), "base entry")
        if os.name == "posix":
            require(path.stat().st_uid == 0 and not path.stat().st_mode & 0o022, "permissions")
    marks = verify_model(base, release)
    parts = read_delta(package, expected, release)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp) / release.NEW
        (stage / "model").mkdir(parents=True)
        for name in marks:
            shutil.copyfile(base / "model" / name, stage / "model" / name)
        update(stage, parts, release)
        marks["q.data"] = release.TARGET
        (stage / "files.json").write_text(json.dumps(marks, indent=1), encoding="utf8")
        verify_model(stage, release)
        shutil.copytree(base / "python", stage / "python")
        require(not dest.exists() and not dest.is_symlink(), "target")
        stage.rename(dest)
    print("verified", release.NEW, release.TARGET, "short", release.CLIPS - 1)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("delta", type=Path)
    versions = cli.add_mutually_exclusive_group()
    versions.add_argument("--seventh", action="store_true", help="R6 to R7, preserving the original R6 directory")
    versions.add_argument("--eighth", action="store_true", help="R7 to R8, preserving the original R7 directory")
    versions.add_argument("--ninth", action="store_true", help="R8 to R9, preserving the original R8 directory")
    task = cli.add_mutually_exclusive_group(required=True)
    task.add_argument("--build", action="store_true")
    task.add_argument("--install", metavar="SHA256")
    args = cli.parse_args()
    release = R9 if args.ninth else R8 if args.eighth else R7 if args.seventh else R6
    if args.build:
        build(args.root, args.delta, release)
    else:
        install(args.root, args.delta, args.install, release)
