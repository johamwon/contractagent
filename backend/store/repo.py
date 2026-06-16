"""
数据访问层（CRUD）。返回普通 dict，便于直接 JSON 化。
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Optional

from backend.crypto import decrypt_field, encrypt_field
from backend.sqlsafe import (CHANNEL_COLUMNS, CONTRACT_COLUMNS, NODE_COLUMNS,
                             ensure_columns)
from backend.store.db import get_conn


def _row(r) -> Optional[dict]:
    return dict(r) if r is not None else None


def _rows(rs) -> list[dict]:
    return [dict(r) for r in rs]


# ---------------- contracts ----------------
def create_contract(original_filename: str, stored_path: str, file_type: str) -> str:
    return create_contract_with_id(uuid.uuid4().hex, original_filename, stored_path, file_type)


def create_contract_with_id(cid: str, original_filename: str, stored_path: str,
                            file_type: str, title: str | None = None) -> str:
    with get_conn() as c:
        c.execute(
            "INSERT INTO contracts(id, original_filename, stored_path, file_type, status, title) "
            "VALUES (?,?,?,?, 'new', ?)",
            (cid, original_filename, stored_path, file_type, title or original_filename),
        )
    return cid


def update_contract(cid: str, **fields: Any) -> None:
    if not fields:
        return
    fields["updated_at"] = "now"
    ensure_columns(fields, CONTRACT_COLUMNS)
    cols, vals = [], []
    for k, v in fields.items():
        if k == "updated_at":
            cols.append("updated_at = datetime('now','localtime')")
        else:
            cols.append(f"{k} = ?")
            vals.append(v)
    vals.append(cid)
    with get_conn() as c:
        c.execute(f"UPDATE contracts SET {', '.join(cols)} WHERE id = ?", vals)


def get_contract(cid: str) -> Optional[dict]:
    with get_conn() as c:
        return _row(c.execute("SELECT * FROM contracts WHERE id = ?", (cid,)).fetchone())


def list_contracts(q: str | None = None) -> list[dict]:
    sql = ("SELECT id, title, original_filename, file_type, used_ocr, page_count, "
           "status, created_at FROM contracts")
    args: list[Any] = []
    if q:
        sql += " WHERE title LIKE ? OR original_filename LIKE ? OR full_text LIKE ?"
        like = f"%{q}%"
        args = [like, like, like]
    sql += " ORDER BY created_at DESC"
    with get_conn() as c:
        return _rows(c.execute(sql, args).fetchall())


def delete_contract(cid: str) -> None:
    with get_conn() as c:
        c.execute("DELETE FROM contracts WHERE id = ?", (cid,))


def list_contracts_ledger(q: str | None = None) -> list[dict]:
    """合同台账：每行一份合同，透视出常用字段（甲乙方/到期/金额）。"""
    sql = """
        SELECT c.id, c.title, c.original_filename, c.file_type, c.used_ocr,
               c.page_count, c.status, c.progress, c.created_at,
               MAX(CASE WHEN f.field_key='party_a'     THEN f.field_value END) AS party_a,
               MAX(CASE WHEN f.field_key='party_b'     THEN f.field_value END) AS party_b,
               MAX(CASE WHEN f.field_key='sign_date'   THEN f.field_value END) AS sign_date,
               MAX(CASE WHEN f.field_key='effective_date' THEN f.field_value END) AS effective_date,
               MAX(CASE WHEN f.field_key='expiry_date' THEN f.field_value END) AS expiry_date,
               MAX(CASE WHEN f.field_key='amount'      THEN f.field_value END) AS amount,
               MAX(CASE WHEN f.field_key='payment_method' THEN f.field_value END) AS payment_method
        FROM contracts c
        LEFT JOIN contract_fields f ON f.contract_id = c.id
    """
    args: list[Any] = []
    if q:
        sql += " WHERE c.title LIKE ? OR c.original_filename LIKE ? OR c.full_text LIKE ?"
        like = f"%{q}%"
        args = [like, like, like]
    sql += " GROUP BY c.id ORDER BY c.created_at DESC"
    with get_conn() as c:
        return _rows(c.execute(sql, args).fetchall())


def list_error_contract_ids() -> list[str]:
    with get_conn() as c:
        return [r["id"] for r in c.execute(
            "SELECT id FROM contracts WHERE status = 'error'").fetchall()]


# ---------------- contract_fields ----------------
def replace_fields(contract_id: str, fields: list[dict]) -> None:
    """fields: [{field_key, field_value, source_quote, source_page, char_start, char_end, confidence}]"""
    with get_conn() as c:
        c.execute("DELETE FROM contract_fields WHERE contract_id = ?", (contract_id,))
        c.executemany(
            "INSERT INTO contract_fields"
            "(contract_id, field_key, field_value, source_quote, source_page, char_start, char_end, confidence)"
            " VALUES (?,?,?,?,?,?,?,?)",
            [
                (
                    contract_id,
                    f.get("field_key"),
                    f.get("field_value"),
                    f.get("source_quote"),
                    f.get("source_page"),
                    f.get("char_start"),
                    f.get("char_end"),
                    f.get("confidence"),
                )
                for f in fields
            ],
        )


def get_fields(contract_id: str) -> list[dict]:
    with get_conn() as c:
        return _rows(c.execute(
            "SELECT * FROM contract_fields WHERE contract_id = ? ORDER BY id", (contract_id,)
        ).fetchall())


# ---------------- reminder_nodes ----------------
def add_node(contract_id: str, node_type: str, title: str, node_date: str | None,
             lead_days: list[int] | None = None, source: str = "auto",
             note: str | None = None, review_status: str = "confirmed") -> int:
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO reminder_nodes(contract_id, node_type, title, node_date, lead_days, source, note, review_status)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (contract_id, node_type, title, node_date or "",
             json.dumps(lead_days) if lead_days else None, source, note, review_status),
        )
        return cur.lastrowid


def update_node(node_id: int, **fields: Any) -> None:
    if not fields:
        return
    if "lead_days" in fields and isinstance(fields["lead_days"], list):
        fields["lead_days"] = json.dumps(fields["lead_days"])
    ensure_columns(fields, NODE_COLUMNS)
    cols = [f"{k} = ?" for k in fields]
    with get_conn() as c:
        c.execute(f"UPDATE reminder_nodes SET {', '.join(cols)} WHERE id = ?",
                  [*fields.values(), node_id])


def delete_node(node_id: int) -> None:
    with get_conn() as c:
        c.execute("DELETE FROM reminder_nodes WHERE id = ?", (node_id,))


def get_nodes_for_contract(contract_id: str) -> list[dict]:
    with get_conn() as c:
        return _rows(c.execute(
            "SELECT * FROM reminder_nodes WHERE contract_id = ? ORDER BY node_date", (contract_id,)
        ).fetchall())


def list_all_nodes(only_enabled: bool = True, only_confirmed: bool = False) -> list[dict]:
    sql = ("SELECT n.*, c.title AS contract_title FROM reminder_nodes n "
           "JOIN contracts c ON c.id = n.contract_id")
    conds = []
    if only_enabled:
        conds.append("n.enabled = 1")
    if only_confirmed:
        conds.append("n.review_status = 'confirmed'")
    if conds:
        sql += " WHERE " + " AND ".join(conds)
    sql += " ORDER BY n.node_date"
    with get_conn() as c:
        return _rows(c.execute(sql).fetchall())


def list_pending_nodes() -> list[dict]:
    """待人工审核的自动抽取节点（审核队列）。"""
    with get_conn() as c:
        return _rows(c.execute(
            "SELECT n.*, c.title AS contract_title FROM reminder_nodes n "
            "JOIN contracts c ON c.id = n.contract_id "
            "WHERE n.review_status = 'pending' ORDER BY n.contract_id, n.node_date"
        ).fetchall())


def confirm_node(node_id: int) -> None:
    with get_conn() as c:
        c.execute("UPDATE reminder_nodes SET review_status='confirmed' WHERE id = ?", (node_id,))


def confirm_all_for_contract(contract_id: str) -> int:
    with get_conn() as c:
        cur = c.execute(
            "UPDATE reminder_nodes SET review_status='confirmed' "
            "WHERE contract_id = ? AND review_status='pending'", (contract_id,))
        return cur.rowcount


# ---------------- channels ----------------
def add_channel(type_: str, name: str, webhook_url: str, secret: str | None = None) -> int:
    with get_conn() as c:
        cur = c.execute(
            "INSERT INTO channels(type, name, webhook_url, secret) VALUES (?,?,?,?)",
            (type_, name, encrypt_field(webhook_url), encrypt_field(secret)),
        )
        return cur.lastrowid


def _decrypt_channel(d: Optional[dict]) -> Optional[dict]:
    """读取后解密敏感字段（webhook_url/secret）。明文/旧数据原样返回。"""
    if d is not None:
        if "webhook_url" in d:
            d["webhook_url"] = decrypt_field(d["webhook_url"])
        if "secret" in d:
            d["secret"] = decrypt_field(d["secret"])
    return d


def list_channels(only_enabled: bool = False) -> list[dict]:
    sql = "SELECT * FROM channels"
    if only_enabled:
        sql += " WHERE enabled = 1"
    sql += " ORDER BY id"
    with get_conn() as c:
        return [_decrypt_channel(r) for r in _rows(c.execute(sql).fetchall())]


def get_channel(channel_id: int) -> Optional[dict]:
    with get_conn() as c:
        return _decrypt_channel(
            _row(c.execute("SELECT * FROM channels WHERE id = ?", (channel_id,)).fetchone()))


def update_channel(channel_id: int, **fields: Any) -> None:
    if not fields:
        return
    ensure_columns(fields, CHANNEL_COLUMNS)
    fields = {**fields}
    for k in ("webhook_url", "secret"):
        if k in fields:
            fields[k] = encrypt_field(fields[k])
    cols = [f"{k} = ?" for k in fields]
    with get_conn() as c:
        c.execute(f"UPDATE channels SET {', '.join(cols)} WHERE id = ?",
                  [*fields.values(), channel_id])


def delete_channel(channel_id: int) -> None:
    with get_conn() as c:
        c.execute("DELETE FROM channels WHERE id = ?", (channel_id,))


# ---------------- sent_log ----------------
def already_sent(node_id: int, lead_day: int, channel_id: int, fire_date: str) -> bool:
    with get_conn() as c:
        r = c.execute(
            "SELECT 1 FROM sent_log WHERE node_id=? AND lead_day=? AND channel_id=? AND fire_date=? AND status='sent'",
            (node_id, lead_day, channel_id, fire_date),
        ).fetchone()
        return r is not None


def log_sent(node_id: int, lead_day: int, channel_id: int, fire_date: str,
             status: str, detail: str = "") -> None:
    with get_conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO sent_log(node_id, lead_day, channel_id, fire_date, status, detail)"
            " VALUES (?,?,?,?,?,?)",
            (node_id, lead_day, channel_id, fire_date, status, detail),
        )


# ---------------- risk_findings ----------------
def replace_findings(contract_id: str, findings: list[dict]) -> None:
    with get_conn() as c:
        c.execute("DELETE FROM risk_findings WHERE contract_id = ?", (contract_id,))
        c.executemany(
            "INSERT INTO risk_findings"
            "(contract_id, category, severity, title, detail, suggestion,"
            " source_quote, source_page, char_start, char_end, source)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            [
                (
                    contract_id, f.get("category"), f.get("severity"), f.get("title"),
                    f.get("detail"), f.get("suggestion"), f.get("source_quote"),
                    f.get("source_page"), f.get("char_start"), f.get("char_end"),
                    f.get("source", "llm"),
                )
                for f in findings
            ],
        )


def get_findings(contract_id: str) -> list[dict]:
    order = "CASE severity WHEN 'high' THEN 0 WHEN 'medium' THEN 1 ELSE 2 END"
    with get_conn() as c:
        return _rows(c.execute(
            f"SELECT * FROM risk_findings WHERE contract_id = ? ORDER BY {order}, id",
            (contract_id,),
        ).fetchall())


# ---------------- app_settings ----------------
def get_setting(key: str, default: Any = None) -> Any:
    with get_conn() as c:
        r = c.execute("SELECT value FROM app_settings WHERE key = ?", (key,)).fetchone()
    if r is None:
        return default
    try:
        return json.loads(r["value"])
    except (json.JSONDecodeError, TypeError):
        return r["value"]


def set_setting(key: str, value: Any) -> None:
    with get_conn() as c:
        c.execute("INSERT OR REPLACE INTO app_settings(key, value) VALUES (?, ?)",
                  (key, json.dumps(value)))
