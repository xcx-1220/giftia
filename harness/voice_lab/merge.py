"""Build-time merge of the eight modified MOSS-TTS-Nano acoustic projections (Apache-2.0)."""
import hashlib

import numpy as np
import onnx

HEADS = 8
LOCAL = "local_fixed_sampled_frame.onnx"
RANK = 12


def array_hash(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def heads(graph):
    tensors = {t.name: t for t in graph.initializer}
    ops = {n.name: n for n in graph.node}
    for i in range(HEADS):
        op = ops[f"/audio_lm_heads.{i}/MatMul_quant"]
        weight, scale, zero = (tensors[name] for name in op.input[1:4])
        if (op.op_type != "DynamicQuantizeMatMul" or tuple(weight.dims) != (768, 1024)
                or tuple(scale.dims) != (1024,) or onnx.numpy_helper.to_array(zero).any()):
            raise ValueError("Unexpected acoustic projection")
        yield op.input[0], weight, scale


def projections(base):
    net = onnx.load(base / LOCAL, load_external_data=False)
    data = base / "q.data"
    seen = set()
    for _, q, scale in heads(net.graph):
        record = {p.key: p.value for p in q.external_data}
        offset = int(record["offset"])
        if (record["location"] != data.name or int(record["length"]) != 768 * 1024
                or offset < 0 or offset + 768 * 1024 > data.stat().st_size or offset in seen
                or q.data_type != onnx.TensorProto.INT8):
            raise ValueError("Invalid or shared acoustic projection")
        seen.add(offset)
        weights = np.memmap(data, mode="r", shape=tuple(q.dims), offset=offset, dtype=np.int8)
        yield offset, weights, onnx.numpy_helper.to_array(scale).reshape(1, 1024)


def merge(base, adapter, gain=1., limit=HEADS):
    """Apply only inside an unpublished build. Re-merging over changed weights is rejected."""
    data = base / "q.data"
    if not 0 < gain <= 2 or not 1 <= limit <= HEADS or data.stat().st_nlink != 1 or data.is_symlink():
        raise ValueError("Unsafe candidate or invalid adapter settings")
    with np.load(adapter, allow_pickle=False) as params:
        if array_hash(data) != str(params["weights"]) or array_hash(base / LOCAL) != str(params["graph"]):
            raise ValueError("Adapter and base release differ")
        a, b = (params[name].astype(np.float32) for name in ("left", "right"))
        if (a.shape != (HEADS, 768, RANK) or b.shape != (HEADS, RANK, 1024)
                or not np.isfinite(a).all() or not np.isfinite(b).all()):
            raise ValueError("Unexpected adapter")
    updates = []
    for i, (pos, quantized, scale) in enumerate(projections(base)):
        if i == limit:
            break
        delta = gain * (a[i] @ b[i])
        q = np.rint(quantized + delta / scale).clip(-127, 127).astype(np.int8)
        updates.append((pos, q.tobytes()))
    with data.open("r+b") as file:
        for start, values in updates:
            file.seek(start)
            file.write(values)
    return array_hash(data)
