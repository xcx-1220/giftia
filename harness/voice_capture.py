"""One private 16 kHz PCM utterance over a pipe. No files, global recordings, network, or chat access."""
import json
import os
from pathlib import Path
import re
import sys

MIN_BYTES = 8000
MAX_BYTES = 16_000 * 2 * 15


def load_check(root):
    import numpy as np
    import onnxruntime as ort
    from voice_guard import Check

    def session(path):
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = opts.enable_mem_pattern = False
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        opts.add_session_config_entry("session.disable_prepacking", "1")
        return ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])

    return Check(root, session, np)


def recognize(data, root, *, check=None):
    if len(data) % 2 or not MIN_BYTES <= len(data) <= MAX_BYTES:
        raise ValueError("Invalid audio range")
    import numpy as np

    pcm = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    pcm -= float(pcm.mean())
    levels = np.sqrt(np.mean(pcm[:len(pcm)//320*320].reshape(-1, 320) ** 2, axis=1))
    loud = float(np.quantile(levels, .95))
    active = np.flatnonzero(levels > max(.003, loud*.11))
    if loud < .004 or len(active) < 6:
        return {"text": "", "uncertain": True}
    # Retain the unvoiced onset and release. Cap amplification instead of promoting background hiss.
    pcm = pcm[max(0, (active[0]-10)*320): (active[-1]+12)*320]
    pcm *= min(4., .18/max(loud, .001), .98/max(.001, float(abs(pcm).max())))

    if check is None:
        check = load_check(root)
    raw, confidence = check.listen(pcm)
    text = "".join(re.findall(r"[\u3400-\u9fff0-9A-Za-z]", raw))[:180]
    # Confidence is only a reason to stop. It never enables an external action.
    incomplete = raw != text or (len(text) <= 4 and active[-1] - active[0] > 125)
    return {"text": text, "uncertain": not text or incomplete or not confidence >= .73 or len(active) < 10 or
            float(np.mean(levels > .45)) > .1 or len(data) == MAX_BYTES}


if __name__ == "__main__":
    if sys.platform == "linux":
        import resource
        import signal
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (850 * 1024**2, 850 * 1024**2))
        signal.alarm(34)
    base = Path(sys.argv[1]).resolve(strict=True)
    sys.path.insert(0, str(base / "python"))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    check = load_check(base / "model")
    chunk = sys.stdin.buffer.read(MAX_BYTES + 1)
    if sys.platform == "linux":
        signal.alarm(12)
    result = recognize(chunk, base / "model", check=check)
    del chunk
    sys.stdout.write(json.dumps(result))
