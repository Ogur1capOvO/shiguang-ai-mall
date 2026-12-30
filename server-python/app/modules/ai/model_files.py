"""固定的 ONNX 模型版本及 SHA-256。"""

import hashlib

WEIGHT = "model_quantized.onnx"
MODELS = {
    "bge-zh": (
        "bge-small-zh-v1.5",
        "75c43b069aac4d136ba6bc1122f995fedcfd2781",
        {
            "tokenizer.json": "48cea5d44424912a6fd1ea647bf4fe50b55ab8b1e5879c3275f80e339e8fae26",
            WEIGHT: "15b717c382bcb518ba457b93ea6850ede7f4f1cd8937454aa06972366cd19bcc",
        },
    ),
    "reranker": (
        "bge-reranker-base",
        "280bcc27a84e0b898c251e06fddb25171bd9b101",
        {
            "tokenizer.json": "48564c5c7d3fa64d85d95e65414a542385f88b0f128fd8d4163fd7a57f2be05c",
            WEIGHT: "dd98f3e67837d23210a6b7550c08cced4f61845b940ac45be3565840a10f3244",
        },
    ),
}


def valid(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest() == digest


CLIP_FILES = {
    "clip": (
        "clip-vit-base-patch32",
        "6b7c523703ae26e39be4b03774966f8571c7f523",
        {
            "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
            "vision_model_quantized.onnx": (
                "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"
            ),
            "text_model_quantized.onnx": (
                "73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a"
            ),
        },
    ),
}
