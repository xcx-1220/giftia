"""可选的离线中文句向量。只处理已授权的候选，不读数据库，不向外发请求。"""
from __future__ import annotations

from collections import OrderedDict
from functools import lru_cache
from hashlib import sha256
import os
from pathlib import Path
import re
import sys
from threading import Lock

from .memory import CONFIDENCE_CAUTIOUS, CONFIDENCE_CITE, _prefilter, ranked_memories

VERSION = "bge-small-zh-v1.5-q8-r1"
REVISION = "75c43b069aac4d136ba6bc1122f995fedcfd2781"
MODEL = {
    "model_quantized.onnx": "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
    "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
}
LOCAL = Path(__file__).resolve().parents[1] / "harness/.stage1/encoders"
SERVER = Path("/opt/giftia-harness/retrieval")
QUESTION = re.compile(r"还记得|记不记得|回忆|想得起|想起来|那回|那时|之前|以前|上次|那次|后来|提过|说过|曾经|原来|"
                      r"哪里|哪儿|哪个|哪种|哪一|哪位|哪颗|谁|多久|几[个点分天月年号]|什么|多少|怎么|怎样|[?？]")
FILLER = re.compile(r"你还记得|你记不记得|还记得|还想得起|记得|能想起|我想问|我说过|你说过|告诉过你|"
                    r"上一次|上次|那一次|那次|那回|第一次|什么时候|多少|多久|几点|哪里|哪儿|什么|是谁|"
                    r"来着|那个|我的|我们|那种|[吗呢啊呀了，。!！?？\s]")
LOCK = Lock()


def root():
    override = os.environ.get("GIFTIA_RETRIEVAL_ROOT", "")
    if override:
        return Path(override) / VERSION
    return (SERVER if sys.platform == "linux" and (SERVER / VERSION).is_dir() else LOCAL) / VERSION


class Encoder:
    def __init__(self, folder):
        for name, digest in MODEL.items():
            if sha256((folder / name).read_bytes()).hexdigest() != digest:
                raise ValueError("Unexpected retrieval package")
        # 生产仅允许受部署操作员管理的只读依赖目录。工作区的模型目录不加载代码。
        if sys.platform == "linux" and folder == SERVER / VERSION:
            deps = folder / "python"
            if deps.stat().st_uid != 0 or deps.stat().st_mode & 0o022:
                raise OSError("Unprotected encoder dependencies")
            if str(deps) not in sys.path:
                sys.path.append(str(deps))
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.np = np
        self.tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=128)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        opts.log_severity_level = 3
        opts.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(folder / "model_quantized.onnx"), sess_options=opts,
                                            providers=["CPUExecutionProvider"])
        self.vectors = OrderedDict()

    def encode(self, texts):
        # 中文分词采用发布包的原始词表，按批补齐。索引 0 为句首 CLS，归一化之后点积就是余弦相似度。
        np = self.np
        tokens = [self.tokenizer.encode(s).ids for s in texts]
        width = max(map(len, tokens))
        ids = np.zeros((len(tokens), width), dtype=np.int64)
        for i, row in enumerate(tokens):
            ids[i, :len(row)] = row
        data = {"input_ids": ids, "attention_mask": (ids != 0).astype(np.int64),
                "token_type_ids": np.zeros_like(ids)}
        vectors = self.session.run(["last_hidden_state"], data)[0][:, 0, :]
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-8)

    def score(self, rows, query, core):
        # 缓存不保存正文、用户标识、历史归属或查询。命中后仍须用本轮可见列表重新组合。
        groups = {}
        for row in rows:
            text = str(row.get("summary") or "").strip()[:256]
            if text:
                key = sha256(text.encode()).digest()
                groups.setdefault(key, (text, []))[1].append(row)
        if not groups:
            return []
        pending = []
        for key in groups:
            if key in self.vectors:
                self.vectors.move_to_end(key)
            elif len(pending) < 48:
                pending.append(key)
        # 每次最多处理 48 条未缓存摘要。按长度分组以减少补齐。
        pending.sort(key=lambda k: len(groups[k][0]))
        for start in range(0, len(pending), 8):
            keys = pending[start:start+8]
            encoded = self.encode([groups[k][0] for k in keys])
            for key, vec in zip(keys, encoded):
                self.vectors[key] = vec.copy()
        while len(self.vectors) > 2048:
            self.vectors.popitem(last=False)
        questions = self.encode([query, core])
        result = []
        for key, (_, entries) in groups.items():
            if key in self.vectors:
                full, subject = questions @ self.vectors[key]
                result.append((float(full), float(subject), entries))
        return sorted(result, key=lambda r: -r[0])


@lru_cache(maxsize=1)
def load(folder):
    try:
        return Encoder(folder)
    except Exception:
        # 缺包、版本不匹配或机器不支持时保留原有各路检索。
        return None


def similarities(rows, query, cfg):
    if not cfg.neural_recall or cfg.min_raw_score > 0 or not 5 <= len(query) <= 180 or not QUESTION.search(query):
        return []
    core = FILLER.sub("", query)
    if len(core) < 2:
        return []
    try:
        with LOCK:
            encoder = load(root())
            if encoder is None:
                return []
            choices = _prefilter(rows, cfg)
            # 首轮优先编码近期和高权重候选，保持词法、概念、时间线几条渠道独立。
            selected = sorted(choices, key=lambda r: (r.get("layer") == "core", int(r.get("id", 0))), reverse=True)
            scores = encoder.score(selected[:2000], query, core)
    except Exception:
        return []
    return scores


def corroborates(rows, question, hit, cfg):
    """新提示找到的记录也必须与原问题接近。这个弱判断不能单独发起任何召回。"""
    scores = similarities(rows, question, cfg)
    if not scores:
        return False
    for score, subject, group in scores[:4]:
        if score < .4 or scores[0][0] - score > .05 or subject < .36:
            continue
        if any(entry is hit.memory for entry in group):
            return homogeneous(group)
    return False


def homogeneous(group):
    return len({(r.get("instance_no"), r.get("scope"), r.get("subject_id"),
                 r.get("speaker_id"), r.get("about")) for r in group}) == 1


def dense_hits(rows, query, stage, cfg, now):
    scores = similarities(rows, query, cfg)
    if not scores:
        return []
    score, subject, entries = scores[0]
    margin = score - (scores[1][0] if len(scores) > 1 else 0)
    # 既看问题本身，也看剥去时间和问句套话的核心。无明显领先、归属冲突时不靠联想断言。
    if (score < .51 or subject < .44 or (score < .66 and margin < .045)
            or (len(scores) == 1 and score < .60)
            or not homogeneous(entries)):
        return []
    results = ranked_memories([(score, entries[0])], stage, cfg, now, route="semantic")
    for hit in results:
        if hit.confidence == CONFIDENCE_CITE:
            hit.confidence = CONFIDENCE_CAUTIOUS
    return results
