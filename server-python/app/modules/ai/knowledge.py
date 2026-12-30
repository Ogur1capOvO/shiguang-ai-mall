"""管理员导入公开指南，只存可审阅的纯文本及分块。"""

from datetime import datetime
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile

from fastapi import APIRouter, Depends, UploadFile
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.core import response
from app.core.deps import require_admin
from app.core.errors import BizError
from app.db.models.ai import KnowledgeDocument as Document
from app.db.session import get_db
from app.modules.ai import guide, retrieval

router = APIRouter(
    prefix="/api/admin/knowledge", tags=["知识库"], dependencies=[Depends(require_admin)]
)
MAX_TEXT = 15000
MAX_BYTES = 5 * 1024 * 1024


class Draft(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=32)
    content: str = Field(min_length=1, max_length=MAX_TEXT)


class Publication(BaseModel):
    published: bool
    version: int


class Probe(BaseModel):
    question: str = Field(min_length=1, max_length=200)
    draft: str | None = None


def parse(name, data):
    ext = Path(name).suffix.lower()
    if len(data) > MAX_BYTES:
        raise BizError("文件不能超过 5 MB", 413)
    try:
        if ext in (".txt", ".md", ".markdown"):
            text = data.decode("utf-8-sig")
        elif ext == ".docx":
            from docx import Document as Word
            from docx.table import Table

            with ZipFile(BytesIO(data)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 24 * 1024 * 1024:
                    raise BizError("Word 解压后过大，请拆分上传")
            parts = []
            for item in Word(BytesIO(data)).iter_inner_content():
                if isinstance(item, Table):
                    parts.extend(" | ".join(c.text for c in row.cells) for row in item.rows)
                else:
                    parts.append(item.text)
            text = "\n".join(parts)
        elif ext == ".pdf":
            from pypdf import PdfReader

            pdf = PdfReader(BytesIO(data))
            if pdf.is_encrypted or len(pdf.pages) > 60:
                raise BizError("仅支持未加密且不超过 60 页的 PDF")
            text = "\n".join(page.extract_text() or "" for page in pdf.pages)
        else:
            raise BizError("只支持 PDF、DOCX、Markdown 和 TXT 文件")
    except BizError:
        raise
    except Exception:
        raise BizError("解析失败，请检查文件格式或 UTF-8 编码") from None
    text = text.replace("\r\n", "\n").strip()
    if not text or "\x00" in text:
        raise BizError("没有可读取的正文，扫描件请先进行文字识别")
    if len(text) > MAX_TEXT:
        raise BizError("正文超过 15000 字，请拆分后上传")
    return text


def split(text):
    parts = []
    while len(text) > 210:
        end = max(text.rfind(mark, 100, 210) for mark in "\n。！？；") + 1 or 210
        parts.append(text[:end].strip())
        text = text[end - 24 :]
    parts.append(text.strip())
    return [s for s in parts if s]


def passages(row):
    return [
        {
            "id": f"{row.id}-{i}",
            "title": f"{row.title} · {i}",
            "keywords": row.category,
            "text": chunk,
            "path": None,
        }
        for i, chunk in enumerate(row.chunks, 1)
    ]


def corpus(db: Session = Depends(get_db)):
    rows = db.scalars(select(Document).where(Document.published.is_(True)).order_by(Document.id))
    return [*guide.DOCS, *(chunk for row in rows for chunk in passages(row))]


def find(db, key):
    row = db.get(Document, key)
    if row is None:
        raise BizError("文档不存在", 404)
    return row


def info(row):
    return {
        "id": row.id,
        "title": row.title,
        "category": row.category,
        "published": row.published,
        "count": len(row.chunks),
        "version": row.version,
        "updatedAt": row.updated_at.isoformat(),
    }


def flush(db):
    try:
        db.flush()
    except StaleDataError:
        raise BizError("文档已变更，请刷新后重试", 409) from None


@router.get("")
def listing(db: Session = Depends(get_db)):
    rows = db.scalars(select(Document).order_by(Document.updated_at.desc(), Document.id))
    builtins = [
        {
            "id": d["id"],
            "title": d["title"],
            "category": "内置指南",
            "published": True,
            "count": 1,
            "builtin": True,
            "chunks": [d["text"]],
        }
        for d in guide.DOCS
    ]
    return response.ok([*[info(row) for row in rows], *builtins])


@router.post("/parse")
def preview(file: UploadFile):
    text = parse(file.filename or "", file.file.read(MAX_BYTES + 1))
    return response.ok({"content": text, "title": Path(file.filename or "").stem[:80]})


def assign(row, body):
    row.title = body.title
    row.category = body.category
    row.content = body.content
    row.chunks = split(body.content)
    row.updated_at = datetime.now()


@router.put("/{key}")
def edit(key: str, version: int, body: Draft, db: Session = Depends(get_db)):
    row = find(db, key)
    if row.published or row.version != version:
        raise BizError("请先下线文档并确认版本", 409)
    assign(row, body)
    flush(db)
    return response.ok(info(row))


@router.post("")
def create(body: Draft, db: Session = Depends(get_db)):
    row = Document(id=uuid4().hex)
    assign(row, body)
    db.add(row)
    flush(db)
    return response.ok(info(row))


@router.get("/{key}")
def detail(key: str, db: Session = Depends(get_db)):
    row = find(db, key)
    return response.ok({**info(row), "chunks": row.chunks, "content": row.content})


@router.put("/{key}/publication")
def publish(key: str, body: Publication, db: Session = Depends(get_db)):
    row = find(db, key)
    if row.version != body.version:
        raise BizError("文档已变更，请刷新后重试", 409)
    row.published = body.published
    row.updated_at = datetime.now()
    flush(db)
    return response.ok(info(row))


@router.delete("/{key}")
def remove(key: str, version: int, db: Session = Depends(get_db)):
    row = find(db, key)
    if row.published or row.version != version:
        raise BizError("请先下线文档并确认版本", 409)
    db.delete(row)
    flush(db)
    return response.ok({"deleted": True})


@router.post("/compare")
def compare(body: Probe, db: Session = Depends(get_db)):
    docs = corpus(db)
    if body.draft:
        row = find(db, body.draft)
        if not row.published:
            docs.extend(passages(row))
    lexical = guide.retrieve(body.question, docs)
    matches, mode = retrieval.search(body.question, docs, lexical)
    return response.ok({"bm25": lexical, "matches": matches, "mode": mode, "count": len(docs)})


@router.post("/reindex")
def rebuild(db: Session = Depends(get_db)):
    docs = corpus(db)
    guide.lexicon.cache_clear()
    guide.retrieve("", docs)
    with retrieval.init_lock:
        retrieval.index.cache_clear()
        dense = bool(retrieval.settings.guide_hybrid and retrieval.load("bge-zh"))
        if dense and retrieval.settings.guide_vector_path:
            retrieval.persistent(docs, retrieval.load("bge-zh"), rebuild=True)
        elif dense:
            retrieval.index(tuple(map(retrieval.passage, docs)))
    return response.ok({"dense": dense, "count": len(docs)})
