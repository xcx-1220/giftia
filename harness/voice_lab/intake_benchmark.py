"""Interleave two installed releases on the same CPU, with no browser, network, ASR or chat model."""
from __future__ import annotations

import json
import sys
from argparse import ArgumentParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from latency_sixth import DYNAMIC, REPAIRS, flags, memory, read, service
from listening_ninth import PAIR


def measure(output, count=10):
    """Cold means a fresh reader process. It does not mean a cold OS page cache."""
    if output.exists() or not all(service.available(v) for v in PAIR):
        raise ValueError("Use a new destination and installed R8 and R9 packages")
    rows = []
    try:
        for index in range(count):
            for version in (PAIR if index % 2 == 0 else reversed(PAIR)):
                profile = flags(version)
                args = {k: v for k, v in profile.items() if k != "linked"}
                line = DYNAMIC[index % len(DYNAMIC)]
                fixed = REPAIRS[index % len(REPAIRS)]
                if service.short_name(line, **args) or not service.short_name(fixed, **args):
                    raise ValueError("Invalid benchmark conditions")
                service.READER.close()
                cold = read(line, profile)
                worker = service.READER.process
                warm = read(line, profile)
                cached = read(fixed, profile)
                if not all(t["ok"] for t in (cold, warm, cached)):
                    raise ValueError(f"Unclear benchmark utterance: {version} {index}")
                if worker is not service.READER.process or cold["digest"] != warm["digest"]:
                    raise ValueError("Unexpected restart or divergent waveform")
                rows.append(dict(version=version, index=index, cold=cold, warm=warm, fixed=cached, memory=memory()))
                print(index, version, *(r["milliseconds"] for r in (cold, warm, cached)), flush=True)
    finally:
        service.READER.close()
    output.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf8")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    measure(cli.parse_args().output)
