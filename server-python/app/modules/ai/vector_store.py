"""已发布语料的派生索引。每次查询在同一事务中同步和搜索。"""

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

from app.modules.ai.model_files import MODELS


def lookup(path, docs, encoder, question=None, *, rebuild=False):
    import sqlite_vec

    Path(path).parent.mkdir(parents=True, exist_ok=True)
    revision = MODELS["bge-zh"][1]
    entries = {
        key: hashlib.sha256((revision + text).encode()).digest() for key, text in docs.items()
    }
    with closing(sqlite3.connect(path)) as db, db:
        db.enable_load_extension(True)
        try:
            sqlite_vec.load(db)
        finally:
            db.enable_load_extension(False)
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS chunks "
            "(id TEXT PRIMARY KEY, digest BLOB, embedding BLOB)"
        )
        if rebuild:
            db.execute("DELETE FROM chunks")
        old = dict(db.execute("SELECT id, digest FROM chunks"))
        db.executemany("DELETE FROM chunks WHERE id=?", [(k,) for k in old.keys() - entries.keys()])
        changed = [k for k in entries if entries[k] != old.get(k)]
        for offset in range(0, len(changed), 8):
            batch = changed[offset : offset + 8]
            vectors = encoder.embed([docs[k] for k in batch])
            db.executemany(
                "INSERT OR REPLACE INTO chunks VALUES (?, ?, ?)",
                [
                    (k, entries[k], v.astype("float32").tobytes())
                    for k, v in zip(batch, vectors, strict=True)
                ],
            )
        if question is None:
            return []
        query = encoder.embed([question])[0].astype("float32").tobytes()
        rows = db.execute(
            "SELECT id, vec_distance_cosine(embedding, ?) AS distance FROM chunks "
            "ORDER BY distance, rowid LIMIT 4",
            (query,),
        )
        return [key for key, distance in rows if distance <= 0.45]
