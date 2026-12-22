"""Extract paired target codes and frozen MOSS local states. Offline only, no chat input."""
import argparse
import json
from pathlib import Path
import re
import sys
import time

import numpy as np
import onnx
from onnx import TensorProto, helper
import onnxruntime as ort
from scipy.signal import resample_poly
import sentencepiece

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import voice_engine as voice
from voice_guard import Check
from synthesize import annotated, key, SCRIPT, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, partition, options

from merge import HEADS, LOCAL, heads


def session(file):
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
    options.add_session_config_entry("session.intra_op.allow_spinning", "0")
    options.add_session_config_entry("session.disable_prepacking", "1")
    return ort.InferenceSession(file, options, providers=["CPUExecutionProvider"])


def local_states(base):
    """Teacher forcing: only earlier target groups enter each causal prediction, no token sampling."""
    net = onnx.load(base / LOCAL)
    graph = net.graph
    inputs = [graph.input[0]]
    outputs = [helper.make_tensor_value_info(name, TensorProto.FLOAT, ["batch", 768])
               for name, *_ in heads(graph)]
    for node in graph.node:
        if node.name == "/wte/Gather":
            node.input[1] = "assistant"
            inputs.append(helper.make_tensor_value_info("assistant", TensorProto.INT64, ["batch"]))
        match = re.fullmatch(r"/audio_embeddings\.(\d+)/Gather", node.name)
        if match and int(match[1]) < HEADS - 1:
            name = "prefix_" + match[1]
            node.input[1] = name
            inputs.append(helper.make_tensor_value_info(name, TensorProto.INT64, ["batch"]))
    needed = {x.name for x in outputs}
    kept = []
    for node in reversed(graph.node):
        if needed.intersection(node.output):
            kept.append(node)
            needed.update(node.input)
    weights = [x for x in graph.initializer if x.name in needed]
    for field, values in ((graph.node, reversed(kept)), (graph.input, inputs),
                          (graph.output, outputs), (graph.initializer, weights)):
        del field[:]
        field.extend(values)
    interpreter = session(net.SerializeToString())

    def run(global_state, target):
        feed = {"global_hidden": global_state, "assistant": np.full(len(target), 9, np.int64)}
        feed.update((f"prefix_{i}", target[:, i].astype(np.int64)) for i in range(HEADS - 1))
        result = np.stack(interpreter.run(None, feed), axis=1)
        if result.shape != (len(target), HEADS, 768) or not np.isfinite(result).all():
            raise ValueError("Bad teacher-forced states")
        return result
    return run


def prompting(base, *, conditioned=False):
    start = session(base / "prefill.onnx")
    spec = json.loads((base / "template.json").read_bytes())
    styles = json.loads((base / "xiyin.json").read_bytes())
    tokenizer = sentencepiece.SentencePieceProcessor(model_file=str(base / "tokenizer.model"))
    intro = voice.Voice.rows(spec["user_prompt_prefix_token_ids"] + [6])
    bridge = [7] + spec["user_prompt_after_reference_token_ids"]
    end = spec["assistant_prompt_prefix_token_ids"] + [6]

    def run(label, text, target):
        combo = (("soft", "everyday") if label in ("quiet", "firm", "tender") else
                 ("soft", "steady") if label == "thoughtful" else ("steady", "soft"))
        # R5 uses exactly the two references the online primary take will hear.
        if conditioned:
            combo = voice.PROFILES[label][:2]
        reference = [[8] + row for k in combo for row in styles[k]]
        ids = intro + reference + voice.Voice.rows(bridge + tokenizer.encode(text) + end)
        ids.extend([[9] + row.tolist() for row in target[:-1]])
        states, = start.run(["global_hidden"], {"input_ids": np.asarray([ids], dtype=np.int32),
                                               "attention_mask": np.ones((1, len(ids)), np.int32)})
        return states[0, -len(target):]
    return run


def encode(model, pcm):
    stereo = np.tile(pcm[None, None, :], (1, 2, 1))
    frames, lengths = model.run(None, {"waveform": stereo, "input_lengths": np.array([len(pcm)], np.int32)})
    return frames[0, :int(lengths[0])]


def collect(base, codec, work, smoke=False, script=SCRIPT):
    teacher = work / "teacher"
    target = work / "frozen"
    target.mkdir(exist_ok=True)
    marked_script = script in (SEVENTH, EIGHTH, NINTH)
    if marked_script:
        from focus import alignment, intake, pickups, target as focus_target
    global_state = prompting(base, conditioned=script in (FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH))
    states = local_states(base)
    check = Check(base, session, np)
    encoder = session(codec / "moss_audio_tokenizer_encode.onnx")
    start = time.monotonic()
    used, missing = [], 0
    for index, (label, line, span) in enumerate(annotated(script)):
        name = key(line)
        path = teacher / (name + ".npy")
        record = target / (name + ".npz")
        if not path.exists():
            missing += 1
            continue
        if not record.exists():
            pcm = resample_poly(np.load(path, allow_pickle=False), 2, 1)
            extra = {}
            if marked_script:
                marked = focus_target(check, pcm, line, span, label)
                if marked is None:
                    print("skip", index, "alignment", flush=True)
                    continue
                pcm, lift = marked
                if script in (EIGHTH, NINTH):
                    result = (intake if script == NINTH else pickups)(pcm, lift, label)
                    if result is None:
                        print("skip", index, "onset", flush=True)
                        continue
                    pcm, returns = result
            if not check.accepts(line, pcm, strict=script in (FIFTH, SIXTH), anchored=script == SIXTH,
                                 complete=marked_script, lexical=script in (EIGHTH, NINTH)):
                print("skip", index, "transcript", flush=True)
                continue
            frames = encode(encoder, pcm)
            if marked_script:
                extra["focus"] = alignment(lift, len(frames))
                if script in (EIGHTH, NINTH):
                    extra["returns"] = alignment(returns, len(frames))
            hidden = states(global_state(label, line, frames), frames)
            np.savez(record, frames=frames, hidden=hidden.astype(np.float16), validation=(index % 6 == 5),
                     split=partition(script, index), **extra)
        used.append(index)
        if smoke or len(used) % 12 == 0:
            print("encoded", len(used), "index", index, "time", round(time.monotonic()-start, 1), flush=True)
        if smoke:
            return
    print("usable", len(used), "split", {s: sum(partition(script, i) == s for i in used)
                                         for s in ('train', 'dev', 'check')}, "missing", missing, flush=True)
    if missing:
        raise SystemExit("Complete target synthesis before final training.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("codec", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--smoke", action="store_true")
    options(parser)
    args = parser.parse_args()
    collect(args.base, args.codec, args.work, args.smoke, args.script)
