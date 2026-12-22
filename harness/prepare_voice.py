"""Build the offline Chinese voice for Linux x86-64 CPython 3.12. No network or personal data."""
import argparse
from hashlib import sha256
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unicodedata
import zipfile

from voice_engine import VERSION, CANDIDATE, FIFTH, SIXTH, SEVENTH, EIGHTH, NINTH, PACK, FIXED, load, finish, encode, short_name

PROFILE = Path(__file__).with_name("voice_sources")
INPUTS = json.loads((PROFILE / "checksums.json").read_text(encoding="utf8"))


def digest(path):
    sha = sha256()
    with path.open("rb") as src:
        for block in iter(lambda: src.read(2**20), b""):
            sha.update(block)
    return sha.hexdigest()


def optimize(source, target):
    import onnxruntime as ort

    options = ort.SessionOptions()
    options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_EXTENDED
    options.intra_op_num_threads = options.inter_op_num_threads = 1
    options.add_session_config_entry("session.disable_prepacking", "1")
    options.optimized_model_filepath = str(target)
    ort.InferenceSession(str(source), sess_options=options, providers=["CPUExecutionProvider"])


def quantize(source, folder):
    """Quantize dense projections + lookups once. Deduplicate prefill and decode parameters."""
    import onnx
    from onnx import external_data_helper as external
    from onnxruntime.quantization import quantize_dynamic, QuantType

    offsets = {}
    with (folder / "q.data").open("wb") as out:
        for stage in ("local_fixed_sampled_frame", "prefill", "decode_step"):
            graph = onnx.load(source / ("moss_tts_" + stage + ".onnx"))
            # The local transformer is unrolled. Resolve aliases so that all 16 steps use INT8.
            aliases = {n.output[0]: n.input[0] for n in graph.graph.node if n.op_type == "Identity"}
            for node in graph.graph.node:
                for index, name in enumerate(node.input):
                    while name in aliases:
                        name = aliases[name]
                    node.input[index] = name
            outputs = {x.name for x in graph.graph.output}
            kept = [n for n in graph.graph.node if n.op_type != "Identity" or n.output[0] in outputs]
            del graph.graph.node[:]
            graph.graph.node.extend(kept)
            raw = folder / (stage + ".raw.onnx")
            quantize_dynamic(graph, raw, per_channel=True, weight_type=QuantType.QInt8,
                             op_types_to_quantize=["MatMul", "Gather"])
            del graph
            q = onnx.load(raw)
            for tensor in q.graph.initializer:
                if len(tensor.raw_data) < 1024:
                    continue
                key = sha256(tensor.raw_data).digest()
                if key not in offsets:
                    out.write(bytes((-out.tell()) % 4096))
                    offsets[key] = out.tell()
                    out.write(tensor.raw_data)
                external.set_external_data(tensor, location="q.data", offset=offsets[key], length=len(tensor.raw_data))
                tensor.ClearField("raw_data")
            raw.write_bytes(q.SerializeToString())
    # Windows 文件映射要求关掉共享权重的写句柄。
    for raw in sorted(folder.glob("*.raw.onnx")):
        optimize(raw, folder / raw.name.replace(".raw.onnx", ".onnx"))
        raw.unlink()


def sounds(folder, target):
    # 仅提取带许可的单字读音表。部署时不导入拼音包，不装整套词组库。
    name = next(k for k in INPUTS if "/pypinyin-" in k)
    with zipfile.ZipFile(folder / name) as wheel:
        data = json.loads(wheel.read("pypinyin/pinyin_dict.json"))
        license_name = next(k for k in wheel.namelist() if k.endswith("/licenses/LICENSE.txt"))
        (target / "pypinyin-LICENSE.txt").write_bytes(wheel.read(license_name))

    def plain(s):
        return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))

    readings = {chr(int(k)): sorted({plain(x) for x in v.split(",")})
                for k, v in data.items() if 0x3400 <= int(k) <= 0x9fff}
    (target / "pinyin.json").write_text(json.dumps(readings, ensure_ascii=False, separators=(",", ":")),
                                      encoding="utf8")


def tune(out):
    from voice_lab.merge import merge

    signature = merge(out, PROFILE / "tide.npz", gain=.45)
    if signature != "4ca6787fed7b5f01c8e89a7759c2fb447d94a299ee446e2129e2a9cf7edb46e9":
        raise ValueError("Unexpected merged weights. Check NumPy, architecture and input files.")
    tones = json.loads((PROFILE / "xiyin.json").read_bytes())
    tones.update(json.loads((PROFILE / "profiles.json").read_bytes()))
    (out / "xiyin.json").write_text(json.dumps(tones, separators=(",", ":")), encoding="utf8")


def fourth(folder):
    """Only derive an unpublished sibling from a verified R3, never edit a live package."""
    from voice_lab.merge import merge
    adapter = PROFILE / "continuity.npz"
    if digest(adapter) != "aee50558d18df04acb2d5ff973d290d7a87f38059fb8e37830356591c29fb665":
        raise ValueError("Unexpected R4 adapter")
    current = folder / VERSION
    destination = folder / CANDIDATE
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    marks = json.loads((current / "files.json").read_bytes())
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staging = Path(tmp) / CANDIDATE
        out = staging / PACK
        out.mkdir(parents=True)
        for name, signature in marks.items():
            if name != Path(name).name or digest(current / PACK / name) != signature:
                raise ValueError("Invalid reference package")
            shutil.copyfile(current / PACK / name, out / name)
        marks["q.data"] = merge(out, adapter, gain=.8)
        if marks["q.data"] != "0d1841d8e97315bd1565c3f1889a794da541666fadeba2c71dfc585abaa462c8":
            raise ValueError("Unexpected R4 weights")
        for name in ("short", "python"):
            if (current / name).is_dir():
                shutil.copytree(current / name, staging / name)
        preview = Path(__file__).resolve().parents[1] / "docs/samples/xiyin-ripple.wav"
        if preview.is_file():
            from voice_lab.distribute import PREVIEW
            if digest(preview) != PREVIEW:
                raise ValueError("Unexpected R4 preview")
            shutil.copyfile(preview, staging / "preview.wav")
        (staging / "files.json").write_text(json.dumps(marks, indent=1), encoding="utf8")
        staging.rename(destination)
    print(CANDIDATE, marks["q.data"])


def sibling(folder, *, sixth=False, seventh=False, eighth=False, ninth=False):
    """Only derive a new opt-in sibling from the verified previous release."""
    from voice_lab.merge import merge
    if ninth:
        from functools import partial
        from voice_lab.eighth_words import generate as answers
        from voice_lab.distribute_sixth import R9 as release
        generate = partial(answers, ninth=True)
        base, name, weights, clips, gain = EIGHTH, NINTH, "intake.npz", "ninth_short.json", release.GAIN
    elif eighth:
        from voice_lab.eighth_words import generate
        from voice_lab.distribute_sixth import R8 as release
        base, name, weights, clips, gain = SEVENTH, EIGHTH, "exchange.npz", "eighth_short.json", release.GAIN
    elif seventh:
        from functools import partial
        from voice_lab.sixth_words import generate as answers
        from voice_lab.distribute_sixth import R7 as release
        generate = partial(answers, seventh=True)
        base, name, weights, clips, gain = SIXTH, SEVENTH, "focus.npz", "seventh_short.json", release.GAIN
    elif sixth:
        from voice_lab.sixth_words import generate
        from voice_lab import distribute_sixth as release
        base, name, weights, clips, gain = FIFTH, SIXTH, "breath.npz", "sixth_short.json", release.GAIN
    else:
        from voice_lab.first_words import generate
        from voice_lab import distribute_fifth as release
        base, name, weights, clips, gain = CANDIDATE, FIFTH, "intonation.npz", "fifth_short.json", .65
    current, destination = folder / base, folder / name
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    adapter = PROFILE / weights
    if digest(adapter) != release.ADAPTER or digest(PROFILE / clips) != release.FRAMES:
        raise ValueError(f"Unexpected {name} adapter or fixed phrases")
    marks = release.verify_model(current)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        staging = Path(tmp) / name
        out = staging / PACK
        out.mkdir(parents=True)
        for filename in marks:
            shutil.copyfile(current / PACK / filename, out / filename)
        marks["q.data"] = merge(out, adapter, gain=gain)
        if marks["q.data"] != release.TARGET:
            raise ValueError(f"Unexpected {name} weights")
        (staging / "files.json").write_text(json.dumps(marks, indent=1), encoding="utf8")
        release.verify_model(staging)
        if (current / "python").is_dir():
            shutil.copytree(current / "python", staging / "python")
        generate(out, staging)
        release.audio_files(staging)
        if destination.exists() or destination.is_symlink():
            raise FileExistsError(destination)
        staging.rename(destination)
    print(name, marks["q.data"])


def fifth(folder):
    sibling(folder, sixth=False)


def prepare(folder):
    for path, signature in INPUTS.items():
        if digest(folder / path) != signature:
            raise ValueError(f"Unexpected input digest for {path}")
    target = folder / VERSION / PACK
    target.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        out = Path(tmp)
        speech, codec = folder / "moss/tts", folder / "moss/codec"
        quantize(speech, out)
        shutil.copyfile(codec / "moss_audio_tokenizer_decode_shared.data", out / "moss_audio_tokenizer_decode_shared.data")
        optimize(codec / "moss_audio_tokenizer_decode_step.onnx", out / "wave.onnx")
        shutil.copyfile(speech / "tokenizer.model", out / "tokenizer.model")
        templates = json.loads((speech / "browser_poc_manifest.json").read_bytes())["prompt_templates"]
        # No other speaker presets or interactive voice-cloning interface in the release.
        (out / "template.json").write_text(json.dumps(templates), encoding="utf8")
        tune(out)
        shutil.copyfile(PROFILE / "Apache-2.0.txt", out / "Apache-2.0.txt")
        shutil.copyfile(speech / "README.md", out / "moss-speech.md")
        shutil.copyfile(codec / "README.md", out / "moss-codec.md")
        archive = next(k for k in INPUTS if k.endswith(".tar.bz2"))
        with tarfile.open(folder / archive, "r:bz2") as src:
            for name in ("model.int8.onnx", "tokens.txt"):
                data = src.extractfile(archive.removesuffix(".tar.bz2") + "/" + name).read()
                (out / name).write_bytes(data)
        optimize(out / "model.int8.onnx", out / "check.onnx")
        (out / "model.int8.onnx").unlink()
        sounds(folder, out)
        marks = {p.name: digest(p) for p in sorted(out.iterdir())}
        target.mkdir(exist_ok=True)
        for p in out.iterdir():
            p.replace(target / p.name)
        (target.parent / "files.json").write_text(json.dumps(marks, indent=2), encoding="utf8")
    print("prepared", VERSION, sum((target / f).stat().st_size for f in marks))


def fixed_clips(base):
    # 这些是项目自行合成并试听过的短语音码。不能按请求保存历史中的音频。
    clips = json.loads((PROFILE / "short.json").read_bytes())
    if clips.keys() != FIXED:
        raise ValueError("Unexpected fixed phrase list")
    engine = load(base)
    for text, frames in clips.items():
        audio = finish(engine.decode(frames), "tender", engine.np)
        if not engine.check.accepts(text, audio):
            raise ValueError(f"Fixed phrase failed readback: {text}")
        yield short_name(text), encode(engine.downsample(audio, 2, engine.np), engine.np)


def build(folder, preview):
    base = folder / VERSION
    marks = json.loads((base / "files.json").read_bytes())
    target = folder / (VERSION + ".tgz")
    with tarfile.open(target, "w:gz", compresslevel=2) as archive:
        def add(path, data):
            if path.startswith("/") or ".." in Path(path).parts or "\\" in path or ":" in path:
                raise ValueError("Unsafe member name")
            entry = tarfile.TarInfo(f"{VERSION}/{path}")
            entry.mode, entry.size = 0o644, len(data)
            archive.addfile(entry, io.BytesIO(data))

        for path, signature in marks.items():
            if Path(path).name != path:
                raise ValueError("Unexpected model path")
            source = base / PACK / path
            if digest(source) != signature:
                raise ValueError(f"Modified model file {path}")
            add(f"{PACK}/{path}", source.read_bytes())
        add("files.json", (base / "files.json").read_bytes())
        for name, signature in INPUTS.items():
            if not name.startswith("wheels/") or "/pypinyin-" in name:
                continue
            if digest(folder / name) != signature:
                raise ValueError(f"Invalid wheel {name}")
            with zipfile.ZipFile(folder / name) as wheel:
                for member in wheel.infolist():
                    path = member.filename
                    if member.is_dir() or ".data/" in path or "/tests/" in path:
                        continue
                    add("python/" + path, wheel.read(member))
        for name, data in fixed_clips(base):
            add("short/" + name, data)
        if preview:
            wav = preview.read_bytes()
            if wav[:4] != b"RIFF" or wav[8:12] != b"WAVE" or not 1000 < len(wav) < 1_000_000:
                raise ValueError("Invalid preview audio")
            add("preview.wav", wav)
    print(target.name, target.stat().st_size, digest(target))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--preview", type=Path, help="Only the fixed public sample generated with voice_engine.PREVIEW")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare-only", action="store_true")
    mode.add_argument("--bundle-only", action="store_true")
    mode.add_argument("--fourth", action="store_true", help="Derive an opt-in sibling of a completed R3 installation")
    mode.add_argument("--fifth", action="store_true", help="Derive an opt-in sibling of a completed R4 installation")
    mode.add_argument("--sixth", action="store_true", help="Derive an opt-in sibling of a completed R5 installation")
    mode.add_argument("--seventh", action="store_true", help="Derive an opt-in sibling of a completed R6 installation")
    mode.add_argument("--eighth", action="store_true", help="Derive an opt-in sibling of a completed R7 installation")
    mode.add_argument("--ninth", action="store_true", help="Derive an opt-in sibling of a completed R8 installation")
    args = parser.parse_args()
    if args.sixth or args.seventh or args.eighth or args.ninth:
        sibling(args.folder.resolve(), sixth=args.sixth, seventh=args.seventh, eighth=args.eighth, ninth=args.ninth)
        raise SystemExit()
    if args.fifth:
        fifth(args.folder.resolve())
        raise SystemExit()
    if args.fourth:
        fourth(args.folder.resolve())
        raise SystemExit()
    if not args.bundle_only:
        prepare(args.folder.resolve())
    if not args.prepare_only:
        build(args.folder.resolve(), args.preview)
