"""
合同关键字段抽取（LLM）。
输出字段 + 原文出处（quote/页码/字符偏移），供前端「点回原文」。
"""
from __future__ import annotations

import logging
import re
from typing import Optional

from backend.llm.engine import get_engine

log = logging.getLogger(__name__)

MAX_EXTRACT_CHARS = 5000   # 受 CPU 上下文限制，长合同取首尾

# 字段定义：key -> 中文显示名
FIELD_LABELS: dict[str, str] = {
    "title": "合同名称",
    "party_a": "甲方",
    "party_b": "乙方",
    "sign_date": "签订日",
    "effective_date": "生效日",
    "expiry_date": "到期日",
    "amount": "合同金额",
    "payment_method": "付款方式",
    "obligations_a": "甲方核心履约条款",
    "obligations_b": "乙方核心履约条款",
}

_SYS = (
    "你是严谨的中文合同信息抽取助手。只依据给定合同原文抽取信息，"
    "绝不编造。找不到的字段，value 用空字符串。日期尽量规范成 YYYY-MM-DD。"
    "每个字段都要给出 quote：从原文中原样复制的、能支撑该结论的最短片段（不要改写）。"
)

_INSTRUCTION = """请从下面的合同原文中抽取字段，严格输出 JSON（不要多余文字），结构如下：
{
  "title":          {"value": "合同名称", "quote": "原文片段"},
  "party_a":        {"value": "甲方名称", "quote": "原文片段"},
  "party_b":        {"value": "乙方名称", "quote": "原文片段"},
  "sign_date":      {"value": "YYYY-MM-DD", "quote": "原文片段"},
  "effective_date": {"value": "YYYY-MM-DD", "quote": "原文片段"},
  "expiry_date":    {"value": "YYYY-MM-DD", "quote": "原文片段"},
  "amount":         {"value": "金额(含币种)", "quote": "原文片段"},
  "payment_method": {"value": "付款方式简述", "quote": "原文片段"},
  "obligations_a":  {"value": "甲方核心履约条款摘要", "quote": "代表性原文条款"},
  "obligations_b":  {"value": "乙方核心履约条款摘要", "quote": "代表性原文条款"},
  "key_events": [
    {"title": "节点名称(如 首期付款/项目验收/质保期满)",
     "type": "付款/验收/交付/质保/通知/其他",
     "date": "YYYY-MM-DD，无确切日期则留空",
     "amount": "该节点涉及金额，无则留空",
     "condition": "无确切日期时填触发条件，如 验收合格后30日内",
     "quote": "原文片段"}
  ]
}

说明：key_events 列出合同中需要跟进的核心事件（尤其各期付款、验收、交付、质保、重要通知期限）；
有确切日期填 date，只有条件触发的填 condition。没有则 key_events 给空数组。

合同原文：
\"\"\"
{TEXT}
\"\"\"
"""


def _truncate(full_text: str) -> str:
    if len(full_text) <= MAX_EXTRACT_CHARS:
        return full_text
    head = full_text[: MAX_EXTRACT_CHARS - 1500]
    tail = full_text[-1500:]
    return f"{head}\n……（中间内容略）……\n{tail}"


def _norm_ws(s: str) -> str:
    return re.sub(r"\s+", "", s)


def _locate(full_text: str, quote: str) -> tuple[Optional[int], Optional[int]]:
    """在原文中定位 quote，返回 (char_start, char_end)。先精确，再去空白模糊。"""
    if not quote:
        return None, None
    idx = full_text.find(quote)
    if idx != -1:
        return idx, idx + len(quote)
    # 去空白后在去空白文本里找，再映射回原始偏移
    target = _norm_ws(quote)
    if not target:
        return None, None
    mapping = []          # 去空白字符 -> 原始下标
    stripped = []
    for i, ch in enumerate(full_text):
        if not ch.isspace():
            stripped.append(ch)
            mapping.append(i)
    sidx = "".join(stripped).find(target)
    if sidx == -1:
        return None, None
    start = mapping[sidx]
    end = mapping[min(sidx + len(target) - 1, len(mapping) - 1)] + 1
    return start, end


_PAGE_RE = re.compile(r"=====\s*第\s*(\d+)\s*页\s*=====")


def _page_of(full_text: str, char_start: Optional[int]) -> Optional[int]:
    if char_start is None:
        return None
    page = None
    for m in _PAGE_RE.finditer(full_text):
        if m.start() <= char_start:
            page = int(m.group(1))
        else:
            break
    return page


# 事件类型（中文）-> 内部 node_type
EVENT_TYPE_MAP = {
    "付款": "payment", "验收": "acceptance", "交付": "delivery",
    "质保": "warranty", "通知": "notice", "其他": "other",
}


def _parse_fields(full_text: str, data: dict) -> list[dict]:
    results: list[dict] = []
    for key in FIELD_LABELS:
        item = data.get(key) or {}
        if isinstance(item, str):          # 模型偷懒只给字符串时兜底
            item = {"value": item, "quote": ""}
        value = (item.get("value") or "").strip() if isinstance(item, dict) else ""
        quote = (item.get("quote") or "").strip() if isinstance(item, dict) else ""
        cs, ce = _locate(full_text, quote)
        results.append({
            "field_key": key,
            "field_value": value,
            "source_quote": quote,
            "source_page": _page_of(full_text, cs),
            "char_start": cs,
            "char_end": ce,
            "confidence": None,
        })
    return results


def _parse_events(full_text: str, data: dict) -> list[dict]:
    items = data.get("key_events")
    if not isinstance(items, list):
        return []
    out: list[dict] = []
    seen: set[str] = set()
    for it in items[:15]:
        if not isinstance(it, dict):
            continue
        title = (it.get("title") or "").strip()
        if not title or title in seen:
            continue
        seen.add(title)
        quote = (it.get("quote") or "").strip()
        cs, ce = _locate(full_text, quote)
        out.append({
            "title": title,
            "node_type": EVENT_TYPE_MAP.get((it.get("type") or "").strip(), "other"),
            "date_raw": (it.get("date") or "").strip(),
            "amount": (it.get("amount") or "").strip(),
            "condition": (it.get("condition") or "").strip(),
            "source_quote": quote or None,
            "source_page": _page_of(full_text, cs),
            "char_start": cs,
            "char_end": ce,
        })
    return out


def extract_contract(full_text: str) -> dict:
    """一次 LLM 调用，返回 {"fields": [...], "events": [...]}。"""
    prompt = _INSTRUCTION.replace("{TEXT}", _truncate(full_text))
    engine = get_engine()
    data = engine.chat_json(
        [{"role": "system", "content": _SYS}, {"role": "user", "content": prompt}],
        max_tokens=2048,
    )
    return {"fields": _parse_fields(full_text, data), "events": _parse_events(full_text, data)}


def extract_fields(full_text: str) -> list[dict]:
    """仅返回字段（向后兼容）。"""
    return extract_contract(full_text)["fields"]
