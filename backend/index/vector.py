"""
向量库（LanceDB）：合同分块的写入与检索，供 RAG 问答 / 语义检索。
"""
from __future__ import annotations

import logging
import threading

import lancedb

from backend.config import LANCEDB_DIR
from backend.index.chunk import chunk_text
from backend.index.embed import embed_query, embed_texts
from backend.sqlsafe import escape_sql_literal

log = logging.getLogger(__name__)

TABLE = "chunks"
_lock = threading.Lock()
_db = None


def _db_conn():
    global _db
    if _db is None:
        _db = lancedb.connect(str(LANCEDB_DIR))
    return _db


def _open_table():
    db = _db_conn()
    if TABLE in db.table_names():
        return db.open_table(TABLE)
    return None


def index_contract(contract_id: str, full_text: str) -> int:
    """为单份合同建立/重建索引，返回写入的块数。"""
    chunks = chunk_text(full_text)
    if not chunks:
        return 0
    vectors = embed_texts([c["text"] for c in chunks])
    records = [
        {
            "id": f"{contract_id}:{c['chunk_index']}",
            "contract_id": contract_id,
            "chunk_index": c["chunk_index"],
            "page": c["page"],
            "text": c["text"],
            "vector": v,
        }
        for c, v in zip(chunks, vectors)
    ]
    with _lock:
        db = _db_conn()
        tbl = _open_table()
        if tbl is None:
            db.create_table(TABLE, data=records)
        else:
            tbl.delete(f"contract_id = '{escape_sql_literal(contract_id)}'")
            tbl.add(records)
    return len(records)


def delete_contract(contract_id: str) -> None:
    with _lock:
        tbl = _open_table()
        if tbl is not None:
            tbl.delete(f"contract_id = '{escape_sql_literal(contract_id)}'")


def search(query: str, contract_id: str | None = None, k: int = 5) -> list[dict]:
    tbl = _open_table()
    if tbl is None:
        return []
    qv = embed_query(query)
    q = tbl.search(qv)
    if contract_id:
        q = q.where(f"contract_id = '{escape_sql_literal(contract_id)}'", prefilter=True)
    rows = q.limit(k).to_list()
    # 去掉向量本身，保留可读字段
    return [
        {"contract_id": r["contract_id"], "chunk_index": r["chunk_index"],
         "page": r["page"], "text": r["text"], "score": r.get("_distance")}
        for r in rows
    ]
