"""
从抽取字段自动派生重要节点（到期日 / 生效日）。
手动节点由前端单独增删。
"""
from __future__ import annotations

import logging
import re
from datetime import date, datetime

from backend.store import repo

log = logging.getLogger(__name__)

# 自动派生的字段 -> 节点类型/显示名
_AUTO = {
    "expiry_date": ("expiry", "到期日"),
    "effective_date": ("effective", "生效日"),
}

_DATE_RE = re.compile(r"(\d{4})\D{1,3}(\d{1,2})\D{1,3}(\d{1,2})")


def parse_date(value: str | None) -> str | None:
    """把各种写法的日期规范成 YYYY-MM-DD；失败返回 None。"""
    if not value:
        return None
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y.%m.%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            pass
    m = _DATE_RE.search(value)
    if m:
        try:
            y, mo, d = (int(x) for x in m.groups())
            return date(y, mo, d).isoformat()
        except ValueError:
            return None
    return None


def derive_nodes(contract_id: str, fields: list[dict],
                 events: list[dict] | None = None) -> int:
    """根据抽取字段 + 核心事件创建自动节点（全部标记为 pending 待审核）。
    先清掉旧的 auto 节点避免重复；manual 节点保留。"""
    by_key = {f["field_key"]: f.get("field_value") for f in fields}

    for n in repo.get_nodes_for_contract(contract_id):
        if n.get("source") == "auto":
            repo.delete_node(n["id"])

    created = 0
    # 1) 日期字段派生：到期 / 生效
    for key, (ntype, title) in _AUTO.items():
        iso = parse_date(by_key.get(key))
        if iso:
            repo.add_node(contract_id, ntype, title, iso, source="auto",
                          review_status="pending")
            created += 1

    # 2) 核心事件派生：付款 / 验收 / 交付 / 质保 / 通知 ...
    for ev in (events or []):
        iso = parse_date(ev.get("date_raw"))
        note_parts = []
        if ev.get("condition"):
            note_parts.append(ev["condition"])
        if ev.get("amount"):
            note_parts.append(f"金额：{ev['amount']}")
        if not iso and not ev.get("condition") and ev.get("date_raw"):
            note_parts.append(f"原始日期：{ev['date_raw']}")
        note = "；".join(note_parts) or None
        repo.add_node(contract_id, ev.get("node_type", "other"),
                      ev.get("title", "事件"), iso or "",
                      source="auto", note=note, review_status="pending")
        created += 1

    log.info("合同 %s 自动派生 %d 个待审核节点（字段+事件）", contract_id, created)
    return created
