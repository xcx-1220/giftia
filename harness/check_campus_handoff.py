"""Read-only local preflight. Never extract, call the network or operate a service."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
from tempfile import TemporaryDirectory
from unittest.mock import patch

import campus_release
from campus_files import BASELINE, BASELINE_SUM, CHANGES
from package_campus import LIVE, FILES, RELEASE_TOOLS, checksums, digest, require, gather


def inspect(folder, commit=None):
    if commit:
        require(re.fullmatch(r"[0-9a-f]{40}", commit), "Use a full reviewed commit")
    name = ("giftia-campus-" + commit[:12] if commit else "campus-rehearsal") + ".tar.gz"
    file = folder / name
    require(file.is_file() and not file.is_symlink(), "Package absent or redirected")
    with file.open("rb") as stream:
        h = sha256()
        for block in iter(lambda: stream.read(1024*1024), b""):
            h.update(block)
    require((folder/"package.sha256").read_text().strip() == h.hexdigest()+"  "+name, "Package digest mismatch")
    baseline = (folder/"baseline.sha256").read_bytes()
    require(digest(baseline) == BASELINE_SUM, "Different predecessor")
    old, current = gather(commit)
    require(checksums(old, LIVE) == baseline, "Predecessor inventory mismatch")
    require(checksums(current, FILES) == (folder/"installed.sha256").read_bytes(), "Candidate changed")
    manifest = "release/campus-manifest.json"
    paths = {"release/"+p for p in FILES | RELEASE_TOOLS} | {manifest}
    with tarfile.open(file, "r:gz") as archive:
        for entry in archive:
            require(entry.name in paths and entry.isfile(), "Unexpected, duplicate or non-file archive member")
            paths.remove(entry.name)
            if entry.name == manifest:
                require(entry.size < 100000, "Unexpected manifest size")
                raw = archive.extractfile(entry).read()
                expected = dict(base=BASELINE, commit=commit, files={p:digest(v) for p,v in current.items()})
                require(json.loads(raw) == expected, "Manifest differs from source")
            else:
                source = current[entry.name[8:]]
                require(entry.size == len(source) and archive.extractfile(entry).read() == source, entry.name)
    require(not paths, "Incomplete package")
    if not commit:
        with TemporaryDirectory() as temp, patch.object(campus_release, "SOURCE", Path(temp)):
            (Path(temp)/"campus-manifest.json").write_bytes(raw)
            try:
                campus_release.verify_package(BASELINE)
            except ValueError as exc:
                require("local rehearsal" in str(exc), "Unexpected reason for rejection")
            else:
                raise RuntimeError("Rehearsal passed the production gate")
    print(json.dumps(dict(mode="reviewed" if commit else "rehearsal-only", runtime=len(FILES),
                          changed=len(CHANGES), verified=True, production_touched=False)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--commit")
    args = p.parse_args()
    inspect(args.directory, args.commit)
