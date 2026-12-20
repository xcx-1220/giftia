"""Reproducible R4 update for a verified Linux R3. Does not import inference dependencies on the server."""
from __future__ import annotations

from argparse import ArgumentParser
from hashlib import file_digest, sha256
from pathlib import Path
import json
import os
import shutil
import struct
import tempfile
import zlib

OLD = "xiyin-nano-zh-ort-1.28.0-r3"
NEW = "xiyin-nano-zh-ort-1.28.0-r4"
START = "4ca6787fed7b5f01c8e89a7759c2fb447d94a299ee446e2129e2a9cf7edb46e9"
TARGET = "0d1841d8e97315bd1565c3f1889a794da541666fadeba2c71dfc585abaa462c8"
PROFILES = "1bb3d96abfdfad6ecc1a13c1056ee58dd04b51cdb160bc3d475b0d189f9c341f"
SLICE = 768*1024
PREVIEW = "e48f4cef693572dee94d5b812b5f91b225862179bae30007fecb25415f1d10de"


def signature(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def require(ok):
    if not ok:
        raise ValueError("Expected verified voice package and a fresh sibling directory")


def build(root, preview, package):
    from merge import projections
    original, updated = (root / v / "model" for v in (OLD, NEW))
    require(signature(original/"q.data")==START and signature(updated/"q.data")==TARGET)
    require(signature(preview)==PREVIEW and signature(updated/"xiyin.json")==PROFILES)
    delta = bytearray()
    for offset, weights, _ in projections(updated):
        delta.extend(struct.pack(">Q",offset))
        delta.extend(weights.tobytes())
    require(len(delta)==8*(8+SLICE))
    delta.extend(preview.read_bytes())
    with package.open("xb") as f:
        f.write(zlib.compress(delta, 8))
    print(signature(package), package.stat().st_size)


def apply_delta(root, package, expected):
    base, dest = root/OLD, root/NEW
    require(root.is_absolute() and root.resolve()==root and not dest.exists() and not dest.is_symlink())
    if os.name=="posix":
        require(os.geteuid()==0 and str(root)=="/opt/giftia-harness/voice")
        for path in (root,base,*base.rglob("*")):
            require(not path.is_symlink() and path.stat().st_uid==0 and path.stat().st_mode & 0o022==0
                    and (path.is_dir() or path.is_file()))
    require(signature(base/"model/q.data")==START and signature(base/"model/xiyin.json")==PROFILES)
    require(not package.is_symlink() and package.is_file() and package.stat().st_size < 8_000_000)
    blob=package.read_bytes()
    require(sha256(blob).hexdigest()==expected)
    z=zlib.decompressobj()
    contents=z.decompress(blob,8_000_000)
    require(z.eof and not z.unused_data and not z.unconsumed_tail)
    parts=memoryview(contents)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        stage=Path(temp)/NEW
        shutil.copytree(base,stage)
        data=stage/"model/q.data"
        require(data.stat().st_nlink==1)
        positions=[]
        with data.open('r+b') as f:
            for _ in range(8):
                offset,=struct.unpack(">Q",parts[:8])
                require(offset+SLICE<=data.stat().st_size and all(abs(offset-p)>=SLICE for p in positions))
                positions.append(offset)
                f.seek(offset)
                f.write(parts[8:8+SLICE])
                parts=parts[8+SLICE:]
        require(signature(data)==TARGET and sha256(parts).hexdigest()==PREVIEW)
        (stage/"preview.wav").write_bytes(parts)
        marks=json.loads((stage/"files.json").read_bytes())
        marks["q.data"]=TARGET
        for name, value in marks.items():
            require(Path(name).name==name and signature(stage/"model"/name)==value)
        (stage/"files.json").write_text(json.dumps(marks,indent=1), encoding="utf8")
        require(len(list((stage/"short").glob("*.wav")))==31 and (stage/"python").is_dir())
        stage.rename(dest)
    print("verified",NEW,signature(dest/"model/q.data"),"short",31)


if __name__=="__main__":
    cli=ArgumentParser(description=__doc__)
    cli.add_argument("root",type=Path)
    cli.add_argument("delta",type=Path)
    task=cli.add_mutually_exclusive_group(required=True)
    task.add_argument("--build",type=Path,metavar="PREVIEW")
    task.add_argument("--install",metavar="SHA256")
    args=cli.parse_args()
    if args.build:
        build(args.root,args.build,args.delta)
    else:
        apply_delta(args.root,args.delta,args.install)
