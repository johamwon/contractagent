"""
合同条款风险审查（第二阶段）。
- 规则层：检查常见重要条款是否缺失
- LLM 层：标注不利/风险条款（严重度 + 说明 + 修改建议 + 原文出处）
结果定位为「辅助审查意见」，需人工复核。
"""
from __future__ import annotations

import logging
import re

from backend.llm.engine import get_engine
from backend.llm.extract import _locate, _page_of, _truncate

log = logging.getLogger(__name__)

# 规则层：标准条款关键词。缺失即提示。
STANDARD_CLAUSES = [
    ("违约责任", ["违约责任", "违约金", "赔偿损失", "违约方"], "medium"),
    ("争议解决", ["争议", "仲裁", "诉讼", "管辖", "人民法院"], "medium"),
    ("保密条款", ["保密"], "low"),
    ("不可抗力", ["不可抗力"], "low"),
    ("通知与送达", ["通知", "送达"], "low"),
    ("合同解除/终止", ["解除", "终止"], "medium"),
    ("付款条款", ["付款", "支付", "价款", "费用", "金额"], "high"),
    ("合同期限", ["期限", "有效期", "生效", "到期", "届满"], "medium"),
]

_SYS = (
    "你是资深合同法务审查助手。基于给定合同原文，找出对委托方不利或存在风险的条款，"
    "以及表述含糊、易引发争议之处。务实、不夸大，只依据原文，不编造。"
)

_INSTRUCTION = """请审查下面合同，列出最多 8 条最重要的风险/不利条款。严格输出 JSON（不要多余文字）：
{
  "findings": [
    {
      "category": "风险",          // 取值：风险 / 不利
      "severity": "high",          // 取值：high / medium / low
      "title": "简短标题",
      "detail": "为何有风险/不利",
      "suggestion": "修改或补充建议",
      "quote": "对应的原文片段（原样复制，便于定位）"
    }
  ]
}

合同原文：
\"\"\"
{TEXT}
\"\"\"
"""

_CAT_MAP = {"风险": "risk", "不利": "unfavorable", "缺失": "missing"}
_SEV = {"high", "medium", "low"}


def _rule_findings(full_text: str) -> list[dict]:
    out = []
    for name, kws, sev in STANDARD_CLAUSES:
        if not any(k in full_text for k in kws):
            out.append({
                "category": "missing",
                "severity": sev,
                "title": f"疑似缺失：{name}",
                "detail": f"合同中未发现「{name}」相关约定，建议确认是否需要补充。",
                "suggestion": f"补充{name}相关条款。",
                "source_quote": None,
                "source_page": None,
                "char_start": None,
                "char_end": None,
                "source": "rule",
            })
    return out


def _llm_findings(full_text: str) -> list[dict]:
    prompt = _INSTRUCTION.replace("{TEXT}", _truncate(full_text))
    engine = get_engine()
    data = engine.chat_json(
        [{"role": "system", "content": _SYS}, {"role": "user", "content": prompt}],
        max_tokens=1600,
    )
    items = data.get("findings") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    out = []
    seen_titles: set[str] = set()      # 小模型常自我重复，去重
    seen_quotes: set[str] = set()
    for it in items:
        if not isinstance(it, dict) or len(out) >= 8:
            continue
        title = (it.get("title") or "风险条款").strip()
        quote = (it.get("quote") or "").strip()
        tkey = re.sub(r"\s+", "", title)
        qkey = re.sub(r"\s+", "", quote)
        if tkey in seen_titles or (qkey and qkey in seen_quotes):
            continue
        seen_titles.add(tkey)
        if qkey:
            seen_quotes.add(qkey)
        cs, ce = _locate(full_text, quote)
        sev = (it.get("severity") or "medium").lower()
        out.append({
            "category": _CAT_MAP.get((it.get("category") or "").strip(), "risk"),
            "severity": sev if sev in _SEV else "medium",
            "title": (it.get("title") or "风险条款").strip(),
            "detail": (it.get("detail") or "").strip(),
            "suggestion": (it.get("suggestion") or "").strip(),
            "source_quote": quote or None,
            "source_page": _page_of(full_text, cs),
            "char_start": cs,
            "char_end": ce,
            "source": "llm",
        })
    return out


def review_contract(full_text: str) -> list[dict]:
    """返回 findings 列表（规则 + LLM）。"""
    findings = _rule_findings(full_text)
    try:
        findings.extend(_llm_findings(full_text))
    except Exception as e:  # noqa: BLE001
        log.warning("LLM 风险审查失败：%s", e)
    return findings
