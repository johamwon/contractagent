"""
SQL / 过滤表达式安全工具。
纯标准库实现(无第三方依赖),便于独立单元测试。

用途:
- escape_sql_literal:转义字符串字面量中的单引号,用于**无法参数化**的场景
  (如 LanceDB 的 where / delete 过滤表达式)。能参数化的一律用占位符,勿用此函数。
- ensure_columns:动态拼接 SQL 列名前做白名单校验,防止列名注入。
"""
from __future__ import annotations

import re
from typing import Iterable

# 合法 SQL 标识符:字母或下划线开头,后接字母/数字/下划线
_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

# 各表允许被「动态更新」的列白名单(update_* 拼列名时校验)
CONTRACT_COLUMNS = {
    "title", "original_filename", "stored_path", "file_type", "used_ocr",
    "page_count", "full_text", "status", "progress", "error", "updated_at",
}
NODE_COLUMNS = {
    "node_type", "title", "node_date", "lead_days", "source",
    "review_status", "enabled", "note",
}
CHANNEL_COLUMNS = {
    "type", "name", "webhook_url", "secret", "enabled",
}


def escape_sql_literal(value: str) -> str:
    """转义字符串字面量中的单引号(SQL 标准:' -> '')。
    用于 LanceDB 等无法参数化的过滤表达式的安全拼接。"""
    return str(value).replace("'", "''")


def ensure_columns(names: Iterable[str], allowed: set[str]) -> None:
    """校验列名均为合法标识符且在白名单内,否则抛 ValueError。"""
    for n in names:
        if not _IDENT_RE.match(n) or n not in allowed:
            raise ValueError(f"非法或不允许的列名:{n!r}")
