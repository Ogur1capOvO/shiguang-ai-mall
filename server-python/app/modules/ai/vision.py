"""本地 CLIP 图像向量、零样本标签与商品检索。"""

import logging
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from threading import Lock

import numpy as np
from fastapi import APIRouter, Depends, Request, UploadFile
from PIL import Image, ImageOps
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import cache, response
from app.core.config import settings
from app.core.deps import LoginAccount, require_admin
from app.core.errors import BizError
from app.core.guard import client_ip
from app.db.models.catalog import Product
from app.db.session import get_db
from app.modules.ai import llm, metrics
from app.modules.ai.model_files import CLIP_FILES, valid
from app.modules.ai.retrieval import ROOT
from app.modules.product import assembler

router = APIRouter(tags=["图片找商品"])
logger = logging.getLogger("mall.vision")
MODELS = ROOT / "clip"
PUBLIC = (
    ROOT.parent / "public/images"
    if (ROOT.parent / "public/images").is_dir()
    else ROOT.parent.parent / "public/images"
)
MIN_SCORE = 0.65
LIMIT = 5 * 1024 * 1024
init_lock = Lock()
LABELS = [
    ("a pair of in ear headphones", "耳机", "听歌时光", "适合日常聆听、通勤和放松时使用。"),
    ("wristwatch", "腕表", "腕间点缀", "搭配日常通勤装或休闲穿搭，给腕间增添细节。"),
    ("sneakers", "运动鞋", "轻松出街", "可搭配牛仔裤、休闲裤或运动装。"),
    ("water bottle", "水杯", "日常饮水", "从办公桌到休闲时光，为日常饮水添一份仪式感。"),
    ("portable bluetooth speaker", "音箱", "音乐角落", "为书房、客厅或桌面增添音乐氛围。"),
    ("scarf", "围巾", "穿搭点缀", "适合搭配外套或针织单品，丰富穿搭层次。"),
    ("coffee", "咖啡", "悠闲一刻", "为早餐或午后休息时光加一份咖啡香。"),
    ("chocolate", "巧克力", "甜蜜时光", "可搭配茶饮或咖啡，享受一段甜蜜的休息时光。"),
    ("handbag", "手提包", "出行搭配", "为日常穿搭添一份实用的点缀。"),
    ("t-shirt", "短袖上衣", "日常搭配", "可单穿或搭配外套。"),
    ("laptop computer", "笔记本电脑", "桌面办公", "适合搭配日常学习和办公空间。"),
    ("mobile phone", "手机", "随身数码", "日常通讯和记录生活的随身单品。"),
    ("book", "书籍", "阅读时光", "给自己留一段安静的阅读时间。"),
    ("a landscape, person, pet or unrelated object", None, None, None),
]


def decode(data):
    if not data or len(data) > LIMIT:
        raise BizError("请选择不超过 5 MB 的图片")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as im:
            if im.width * im.height > 16_000_000 or max(im.size) > 10000:
                raise BizError("图片尺寸过大，请缩小后重试")
            return ImageOps.exif_transpose(im).convert("RGB")
    except BizError:
        raise
    except Exception:
        raise BizError("无法读取图片，请使用 JPG、PNG 或 WebP") from None


def local_file(url):
    for prefix, base in (("/images/", PUBLIC), ("/files/", Path(settings.upload_dir))):
        if url and url.startswith(prefix):
            base = base.resolve()
            path = (base / url[len(prefix) :]).resolve()
            if path.is_relative_to(base) and path.is_file() and path.stat().st_size <= LIMIT:
                return path
    return None


def normalized(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-9)


@lru_cache(maxsize=2)
def session(kind):
    import onnxruntime as ort

    filename = kind + "_model_quantized.onnx"
    verify(filename)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return ort.InferenceSession(str(MODELS / filename), options, providers=["CPUExecutionProvider"])


def verify(name):
    if not valid(MODELS / name, CLIP_FILES["clip"][2][name]):
        raise BizError("图片模型尚未就绪，请联系管理员安装 CLIP 模型", 503)


def embed(image):
    square = ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)
    pixels = np.array(square, dtype=np.float32) / 255
    pixels = (pixels - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
    with init_lock:
        encoder = session("vision")
    values = pixels.transpose(2, 0, 1)[None].astype(np.float32)
    return normalized(encoder.run(None, {"pixel_values": values})[0])[0]


@lru_cache(maxsize=1)
def text_index():
    from tokenizers import Tokenizer

    verify("tokenizer.json")
    tok = Tokenizer.from_file(str(MODELS / "tokenizer.json"))
    model = session("text")
    vectors = []
    for label, *_ in LABELS:
        ids = tok.encode("a photo of " + label).ids
        vectors.append(model.run(None, {"input_ids": np.array([ids], dtype=np.int64)})[0][0])
    return normalized(np.stack(vectors))


def classify(vector):
    with init_lock:
        scores = text_index() @ vector
    rank = (-scores).argsort()
    best = rank[0]
    if scores[best] < 0.23 or scores[best] - scores[rank[1]] < 0.008:
        return None
    return LABELS[best] if LABELS[best][1] else None


@lru_cache(maxsize=1024)
def stored(path, mtime):
    return embed(decode(path.read_bytes()))


def vector_for(url):
    try:
        path = local_file(url)
        if path:
            return stored(path, path.stat().st_mtime_ns)
    except BizError as exc:
        if exc.code == 503:
            raise
    except (OSError, ValueError):
        logger.warning("无法读取商品主图")
    return None


def matches(db, vector, exclude=None, limit=8):
    products = list(
        db.scalars(
            select(Product)
            .where(Product.off_shelf.is_(False), Product.stock > 0)
            .order_by(Product.sales.desc(), Product.id)
        )
    )
    covers = assembler.cover_map(db, [p.id for p in products])
    seen = {exclude}
    ranked = []
    for product in products:
        url = covers.get(product.id)
        if not url or url in seen:
            continue
        seen.add(url)
        candidate = vector_for(url)
        if candidate is None:
            continue
        score = float(vector @ candidate)
        if score >= MIN_SCORE:
            ranked.append((score, assembler.product_card(product, url)))
    ranked.sort(key=lambda x: -x[0])
    # 已找到近似原图时，过滤仅背景或配色相似的弱候选。
    if not exclude and ranked and ranked[0][0] >= 0.9:
        ranked = [pair for pair in ranked if pair[0] >= ranked[0][0] - 0.12]
    return [{**item, "similarity": round(min(score, 1), 4)} for score, item in ranked[:limit]]


def guard(request: Request):
    address = client_ip(request)
    if not cache.allow("vision", address, 30):
        raise BizError("图片查询过于频繁，请稍后再试", 429)


@router.post("/api/shop/vision/search", dependencies=[Depends(guard)])
def search(file: UploadFile, db: Session = Depends(get_db)):
    vector = embed(decode(file.file.read(LIMIT + 1)))
    label = classify(vector)
    return response.ok({"label": label[1] if label else None, "items": matches(db, vector)})


@router.get("/api/shop/vision/similar/{product_id}", dependencies=[Depends(guard)])
def similar(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.off_shelf:
        raise BizError("商品不存在", 404)
    url = assembler.cover(db, product_id)
    vector = vector_for(url)
    return response.ok([] if vector is None else matches(db, vector, url, 4))


class Suggestion(BaseModel):
    cover: str = Field(max_length=512)
    rewrite: bool = False


class Copy(BaseModel):
    name: str = Field(min_length=2, max_length=45)
    subtitle: str = Field(min_length=2, max_length=80)
    description: str = Field(min_length=5, max_length=400)


def rewrite(name):
    model = llm.build_chat_model().bind(
        response_format={"type": "json_object"}, max_tokens=min(450, settings.ai_max_output_tokens)
    )
    metrics.model_call()
    try:
        with metrics.observe("generation", "vision.copy"):
            reply = model.invoke(
                f"为商品品类「{name}」写一版简洁的中文电商文案。标题含品类名。只写通用使用场景，"
                "不虚构材质、功能、价格、促销、品牌、认证、性能和任何技术规格。仅返回 JSON，"
                "name 为 20 字内标题，subtitle 为 40 字内副标题，description 为 100 字内描述。"
            )
            metrics.usage(reply)
        copy = Copy.model_validate_json(reply.content)
        if name not in copy.name:
            raise ValueError
        return {**copy.model_dump(), "label": name, "generated": True}
    except Exception:
        raise BizError("文案生成失败，请使用本地草稿或稍后重试", 503) from None


@router.post("/api/admin/vision/suggest")
def suggest(body: Suggestion, login: LoginAccount = Depends(require_admin)):
    if not cache.allow("vision-admin", str(login.id), settings.ai_limit_per_minute):
        raise BizError("操作频繁，请稍后重试", 429)
    vector = vector_for(body.cover)
    if vector is None:
        raise BizError("请先上传有效的本地商品主图")
    label = classify(vector)
    if not label:
        raise BizError("没有识别出明确品类，请更换主体清晰的图片或手动填写")
    _, name, scene, copy = label
    if body.rewrite:
        return response.ok(metrics.measured(login, "admin", lambda: rewrite(name)))
    return response.ok(
        {
            "label": name,
            "name": f"{name} · {scene}",
            "subtitle": scene + "，从一件好物开始",
            "description": copy,
        }
    )
