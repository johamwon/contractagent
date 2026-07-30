"""sqlsafe 纯逻辑单元测试(仅标准库,可直接 `python tests/test_sqlsafe.py` 运行)。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.sqlsafe import (CHANNEL_COLUMNS, CONTRACT_COLUMNS, NODE_COLUMNS,
                             ensure_columns, escape_sql_literal)


def test_escape():
    assert escape_sql_literal("abc123") == "abc123"
    assert escape_sql_literal("o'brien") == "o''brien"
    # 注入尝试:试图闭合引号注入条件,转义后单引号翻倍,无法闭合
    evil = "x' OR '1'='1"
    escaped = escape_sql_literal(evil)
    assert escaped == "x'' OR ''1''=''1"
    # 去掉成对的 '' 后不应残留任何裸单引号(即无法逃逸出字面量)
    assert "'" not in escaped.replace("''", "")
    assert escape_sql_literal(123) == "123"  # 非字符串兜底


def test_ensure_columns_ok():
    ensure_columns(["title", "status"], CONTRACT_COLUMNS)
    ensure_columns(["node_date", "enabled"], NODE_COLUMNS)
    ensure_columns(["webhook_url", "secret"], CHANNEL_COLUMNS)
    ensure_columns([], CONTRACT_COLUMNS)  # 空集合通过


def test_ensure_columns_reject():
    for bad in ["id = 1; DROP TABLE x", "title; --", "unknown_col", "1bad", "a b", "title)"]:
        try:
            ensure_columns([bad], CONTRACT_COLUMNS)
            raise AssertionError(f"应拒绝非法列名: {bad!r}")
        except ValueError:
            pass


if __name__ == "__main__":
    test_escape()
    test_ensure_columns_ok()
    test_ensure_columns_reject()
    print("test_sqlsafe OK")
