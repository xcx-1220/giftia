"""Build the optional, isolated Linux CPU voice runtime from pinned upstream archives."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
import tarfile
import zipfile

from voice_engine import PACK, VERSION

ARCHIVE = "e58351ed7149f290a54534538badd4077cdbe6fddc964b24d0bee870415d1514"
WHEELS = {
    "sherpa_onnx_core-2.0.4-py3-none-manylinux2014_x86_64.whl":
        "085a997fd0d12f1b0dcc98c72dfeed8127be31d88399fb28122c524cb4585698",
    "sherpa_onnx-2.0.4-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl":
        "7b36dccf08068325026bd5424213c531620a2439b0e3486d8846e21a024d7210",
}
FILES = {"LICENSE", "README.md", "model.onnx", "tokens.txt", "lexicon.txt",
         "date.fst", "number.fst", "phone.fst"}


def check(path, expected):
    with path.open("rb") as source:
        digest = sha256()
        for block in iter(lambda: source.read(2**20), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"Checksum mismatch for {path.name}")


def build(folder, preview):
    check(folder / "melo.tar.bz2", ARCHIVE)
    for name, digest in WHEELS.items():
        check(folder / "wheels" / name, digest)
    target = folder / (VERSION + ".tgz")
    with tarfile.open(target, "w:gz", compresslevel=2) as archive:
        def add(path, data):
            if path.startswith("/") or ".." in Path(path).parts:
                raise ValueError("Invalid bundle path")
            entry = tarfile.TarInfo(f"{VERSION}/{path}")
            entry.mode, entry.size = 0o644, len(data)
            archive.addfile(entry, io.BytesIO(data))

        found = set()
        with tarfile.open(folder / "melo.tar.bz2", "r|bz2") as source:
            for item in source:
                path = Path(item.name)
                if not item.isfile() or path.parent != Path(PACK) or path.name not in FILES:
                    continue
                add(f"{PACK}/{path.name}", source.extractfile(item).read())
                found.add(path.name)
        if found != FILES:
            raise ValueError("Model files missing")
        bundled = set()
        for name in WHEELS:
            with zipfile.ZipFile(folder / "wheels" / name) as wheel:
                for member in wheel.infolist():
                    if not member.is_dir() and (member.filename.startswith(("sherpa_onnx/", "sherpa_onnx.libs/")) or
                                                 ".dist-info/" in member.filename):
                        add("python/" + member.filename, wheel.read(member))
                        bundled.add(member.filename)
        if not any(path.startswith("sherpa_onnx.libs/libasound-") for path in bundled):
            raise ValueError("Missing bundled ALSA dependency")
        if preview:
            wav = preview.read_bytes()
            if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE" or not 1000 < len(wav) < 1_000_000:
                raise ValueError("Invalid preview audio")
            add("preview.wav", wav)
    print(target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--preview", type=Path, help="Public sample generated with voice_engine.PREVIEW only")
    args = parser.parse_args()
    build(args.folder, args.preview)
