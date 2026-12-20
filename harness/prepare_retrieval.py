"""Build the offline text encoder from pinned model files and Linux x86-64 CPython 3.12 wheels."""
import argparse
from hashlib import sha256
import io
from pathlib import Path
import shutil
import sys
import tarfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from giftia.semantic import MODEL, VERSION, LOCAL

WHEELS = {
    "onnxruntime-1.28.0-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl":
        "0a83bdb70d143cede762b677789bf2a7acca54b3fb82565601d5c30695aa933c",
    "numpy-2.5.1-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl":
        "59fda5e192b570217ec2580c96f00e9a7e12ef6866a900eb089b62c1a32545ca",
    "tokenizers-0.23.3-cp310-abi3-manylinux_2_17_x86_64.manylinux2014_x86_64.whl":
        "376851d22bcf9d650a5c3090bb83e6cf9e895fbf0595369fa4cd43c1f69b5f87",
}


def check(folder, files):
    for name, digest in files.items():
        if sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected file digest for {name}")


def prepare(folder, local=False):
    check(folder, MODEL)
    if local:
        target = LOCAL / VERSION
        target.mkdir(parents=True, exist_ok=True)
        for name in MODEL:
            shutil.copyfile(folder / name, target / name)
        return
    check(folder / "wheels", WHEELS)
    target = folder / (VERSION + ".tgz")
    with tarfile.open(target, "w:gz", compresslevel=2) as archive:
        def add(path, data):
            if Path(path).is_absolute() or ".." in Path(path).parts or "\\" in path:
                raise ValueError("Unsafe member name")
            entry = tarfile.TarInfo(f"{VERSION}/{path}")
            entry.mode, entry.size = 0o644, len(data)
            archive.addfile(entry, io.BytesIO(data))

        for name in MODEL:
            add(name, (folder / name).read_bytes())
        for name in WHEELS:
            with zipfile.ZipFile(folder / "wheels" / name) as wheel:
                for member in wheel.infolist():
                    path = member.filename
                    if member.is_dir() or ".data/" in path or "/tests/" in path:
                        continue
                    add("python/" + path, wheel.read(member))
    print(target.name, target.stat().st_size, sha256(target.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--local", action="store_true", help="Install checked model files only in ignored workspace")
    args = parser.parse_args()
    prepare(args.folder, args.local)
