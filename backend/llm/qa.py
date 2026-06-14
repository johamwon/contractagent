"""
基于检索的合同问答（RAG）。
"""
from __future__ import annotations

from backend.index.vector import search
from backend.llm.engine import get_engine

_SYS = (
    "你是合同问答助手。只根据【参考片段】回答问题，不要编造。"
    "若参考片段中没有答案，明确回答「未在合同中找到相关内容」。"
    "回答末尾用（第X页）标注依据所在页。"
)


def answer(question: str, contract_id: str | None = None, k: int = 5) -> dict:
    hits = search(question, contract_id=contract_id, k=k)
    if not hits:
        return {"answer": "未在合同中找到相关内容（索引为空或无匹配）。", "sources": []}

    context = "\n\n".join(
        f"[片段{i+1}｜第{h['page']}页]\n{h['text']}" for i, h in enumerate(hits)
    )
    user = f"【参考片段】\n{context}\n\n【问题】\n{question}"
    engine = get_engine()
    ans = engine.chat(
        [{"role": "system", "content": _SYS}, {"role": "user", "content": user}],
        temperature=0.2,
        max_tokens=800,
    )
    return {
        "answer": ans,
        "sources": [{"page": h["page"], "text": h["text"]} for h in hits],
    }
