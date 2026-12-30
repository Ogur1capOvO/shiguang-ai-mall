"""本地向量索引、倒数排名融合与交叉编码器重排。"""

import logging
from functools import lru_cache
from pathlib import Path
from threading import Lock

from app.core.config import settings
from app.modules.ai import vector_store
from app.modules.ai.model_files import MODELS, valid

ROOT = Path(__file__).resolve().parents[3] / "models"
logger = logging.getLogger("mall.ai.retrieval")
init_lock = Lock()


class Encoder:
    def __init__(self, directory):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id("<pad>") or 0)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(directory / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"]
        )

    def run(self, texts):
        import numpy as np

        rows = self.tokenizer.encode_batch(texts)
        fields = {
            "input_ids": "ids",
            "attention_mask": "attention_mask",
            "token_type_ids": "type_ids",
        }
        feed = {
            item.name: np.array([getattr(r, fields[item.name]) for r in rows], dtype=np.int64)
            for item in self.session.get_inputs()
        }
        return self.session.run(None, feed)[0]

    def embed(self, texts):
        import numpy as np

        vectors = self.run(texts)[:, 0, :]
        return vectors / np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-9)


@lru_cache(maxsize=2)
def load(name):
    folder = ROOT / name
    if not all(valid(folder / f, digest) for f, digest in MODELS[name][2].items()):
        return None
    try:
        return Encoder(folder)
    except Exception:
        logger.exception("无法加载 %s", name)
        return None


@lru_cache(maxsize=3)
def index(texts):
    import numpy as np

    encoder = load("bge-zh")
    return np.vstack([encoder.embed(list(texts[i : i + 8])) for i in range(0, len(texts), 8)])


def passage(doc):
    return doc["title"] + "。" + doc["text"]


def fuse(*lists):
    scores = {}
    for ids in lists:
        for rank, key in enumerate(ids, 1):
            scores[key] = scores.get(key, 0) + 1 / (60 + rank)
    return sorted(scores, key=scores.get, reverse=True)


def persistent(docs, encoder, question=None, *, rebuild=False):
    return vector_store.lookup(
        settings.guide_vector_path,
        {d["id"]: passage(d) for d in docs},
        encoder,
        question,
        rebuild=rebuild,
    )


def search(question, docs, lexical):
    if not settings.guide_hybrid:
        return lexical, "bm25"
    try:
        with init_lock:
            encoder = load("bge-zh")
            if encoder is None:
                return lexical, "bm25"
            ranker = load("reranker")
            dense = None
            if settings.guide_vector_path:
                try:
                    dense = persistent(docs, encoder, question)
                except Exception:
                    logger.exception("向量库不可用，改用内存索引")
            if dense is None:
                matrix = index(tuple(map(passage, docs)))
                scores = matrix @ encoder.embed([question])[0]
                dense = [docs[i]["id"] for i in (-scores).argsort()[:4] if scores[i] >= 0.55]
        keys = fuse([d["id"] for d in lexical], dense)[:5]
        lookup = {d["id"]: d for d in docs}
        candidates = [lookup[k] for k in keys]
        if ranker is None or not candidates:
            return candidates[:3], "hybrid"
        logits = ranker.run(
            [(question, passage(d) + " " + d["keywords"]) for d in candidates]
        ).reshape(-1)
        ordered = sorted(zip(logits, candidates, strict=True), key=lambda x: -x[0])
        # 仅向量命中的弱相关问题容易引起误召回，要求更强的重排证据。
        matches = [
            doc
            for score, doc in ordered[:3]
            if score >= settings.guide_min_logit + (0 if doc in lexical else 2.5)
        ]
        return matches, "rerank"
    except Exception:
        logger.exception("本地推理失败，回退 BM25")
        return lexical, "bm25"
