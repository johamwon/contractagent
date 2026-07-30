"""
SQLite 连接与表结构。
- 每次调用开新连接（线程安全：FastAPI 与 APScheduler 后台线程都能用）
- WAL 模式，外键开启
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from backend.config import DB_PATH

SCHEMA = """
-- 合同主表
CREATE TABLE IF NOT EXISTS contracts (
    id              TEXT PRIMARY KEY,
    title           TEXT,
    original_filename TEXT,
    stored_path     TEXT,
    file_type       TEXT,            -- pdf / docx / image
    used_ocr        INTEGER DEFAULT 0,
    page_count      INTEGER DEFAULT 0,
    full_text       TEXT,            -- 抽取出的纯文本（含分页标记）
    status          TEXT DEFAULT 'new',  -- new/parsing/extracting/indexing/ready/error
    progress        TEXT,            -- 处理进度文案，如「OCR 第2/5页」
    error           TEXT,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    updated_at      TEXT DEFAULT (datetime('now','localtime'))
);

-- 抽取字段（键值，带原文出处，便于点回原文）
CREATE TABLE IF NOT EXISTS contract_fields (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id     TEXT NOT NULL,
    field_key       TEXT NOT NULL,   -- title/party_a/party_b/sign_date/effective_date/
                                     -- expiry_date/amount/payment_method/obligations_a/obligations_b
    field_value     TEXT,
    source_quote    TEXT,            -- 原文片段
    source_page     INTEGER,
    char_start      INTEGER,         -- 在 full_text 中的偏移（可空）
    char_end        INTEGER,
    confidence      REAL,
    FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_fields_contract ON contract_fields(contract_id);

-- 重要节点（提醒）
CREATE TABLE IF NOT EXISTS reminder_nodes (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id     TEXT NOT NULL,
    node_type       TEXT NOT NULL,   -- expiry/effective/payment/acceptance/warranty/notice/delivery/custom
    title           TEXT,            -- 显示名，如「到期日」「首期付款」
    node_date       TEXT,            -- YYYY-MM-DD；条件型事件可为空(待定)
    lead_days       TEXT,            -- JSON 数组，如 [30,7,1]；空则用全局默认
    source          TEXT DEFAULT 'auto',  -- auto / manual
    review_status   TEXT DEFAULT 'confirmed', -- pending(待审核) / confirmed(已确认)；自动抽取为 pending
    enabled         INTEGER DEFAULT 1,
    note            TEXT,
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_nodes_contract ON reminder_nodes(contract_id);
CREATE INDEX IF NOT EXISTS idx_nodes_date ON reminder_nodes(node_date);

-- 推送渠道（钉钉/飞书/企业微信，可多群）
CREATE TABLE IF NOT EXISTS channels (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    type            TEXT NOT NULL,   -- dingtalk / feishu / wecom
    name            TEXT,            -- 备注，如「法务群」
    webhook_url     TEXT NOT NULL,
    secret          TEXT,            -- 加签密钥（钉钉/飞书可选）
    enabled         INTEGER DEFAULT 1,
    created_at      TEXT DEFAULT (datetime('now','localtime'))
);

-- 已发送记录（去重 + 失败重试依据）
CREATE TABLE IF NOT EXISTS sent_log (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    node_id         INTEGER NOT NULL,
    fire_date       TEXT NOT NULL,   -- 该提醒代表的日期 = node_date - lead
    lead_day        INTEGER NOT NULL,
    channel_id      INTEGER NOT NULL,
    status          TEXT NOT NULL,   -- sent / failed
    detail          TEXT,
    sent_at         TEXT DEFAULT (datetime('now','localtime')),
    UNIQUE(node_id, lead_day, channel_id, fire_date)
);

-- 运行时设置（覆盖 config 默认，如模型档位、隐私开关）
CREATE TABLE IF NOT EXISTS app_settings (
    key             TEXT PRIMARY KEY,
    value           TEXT
);

-- 风险审查结果（第二阶段）
CREATE TABLE IF NOT EXISTS risk_findings (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    contract_id     TEXT NOT NULL,
    category        TEXT,            -- missing(缺失) / unfavorable(不利) / risk(风险)
    severity        TEXT,            -- high / medium / low
    title           TEXT,
    detail          TEXT,
    suggestion      TEXT,
    source_quote    TEXT,
    source_page     INTEGER,
    char_start      INTEGER,
    char_end        INTEGER,
    source          TEXT DEFAULT 'llm',   -- rule / llm
    created_at      TEXT DEFAULT (datetime('now','localtime')),
    FOREIGN KEY (contract_id) REFERENCES contracts(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_findings_contract ON risk_findings(contract_id);
"""


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(DB_PATH, timeout=30, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = NORMAL")   # WAL 下兼顾安全与写入性能
    conn.execute("PRAGMA busy_timeout = 30000")   # 并发写等待,缓解 database is locked
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate(conn: sqlite3.Connection) -> None:
    """对已有库做轻量迁移（ALTER TABLE ADD COLUMN，重复则忽略）。"""
    migrations = [
        "ALTER TABLE reminder_nodes ADD COLUMN review_status TEXT DEFAULT 'confirmed'",
        "ALTER TABLE contracts ADD COLUMN progress TEXT",
    ]
    for sql in migrations:
        try:
            conn.execute(sql)
        except sqlite3.OperationalError:
            pass  # 列已存在


def init_db() -> None:
    with get_conn() as conn:
        conn.executescript(SCHEMA)
        _migrate(conn)


if __name__ == "__main__":
    init_db()
    print(f"DB initialized at {DB_PATH}")
