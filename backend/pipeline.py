"""
合同入库流水线：解析 → 抽取字段 → 派生提醒节点 → 建立向量索引。
设计为后台任务调用（上传后异步处理），全程更新 contract.status 供前端轮询。
"""
from __future__ import annotations

import logging

from backend.llm.extract import extract_contract
from backend.parsing.extract import parse_document
from backend.reminder.nodes import derive_nodes
from backend.store import repo

log = logging.getLogger(__name__)


def ingest_contract(contract_id: str) -> None:
    contract = repo.get_contract(contract_id)
    if not contract:
        log.error("ingest: 合同不存在 %s", contract_id)
        return
    def _progress(text: str) -> None:
        repo.update_contract(contract_id, progress=text)

    try:
        # 1) 解析（含 OCR 路由，逐页进度）
        repo.update_contract(contract_id, status="parsing", progress="正在解析文档…")
        parsed = parse_document(contract["stored_path"], progress_cb=_progress)
        repo.update_contract(
            contract_id,
            full_text=parsed.full_text,
            page_count=parsed.page_count,
            used_ocr=1 if parsed.used_ocr else 0,
            file_type=parsed.file_type,
            status="extracting",
            progress="AI 抽取关键字段与核心事件…",
        )

        # 2) 抽取关键字段 + 核心事件（一次 LLM 调用）
        extracted = extract_contract(parsed.full_text)
        fields = extracted["fields"]
        repo.replace_fields(contract_id, fields)
        # 用抽取到的合同名称回填标题
        title = next((f["field_value"] for f in fields
                      if f["field_key"] == "title" and f["field_value"]), None)
        if title:
            repo.update_contract(contract_id, title=title)
        elif not contract.get("title"):
            repo.update_contract(contract_id, title=contract["original_filename"])

        # 3) 派生提醒节点（到期/生效 + 付款/验收/质保等核心事件，待人工审核）
        repo.update_contract(contract_id, progress="整理提醒节点…")
        derive_nodes(contract_id, fields, extracted["events"])

        # 4) 向量索引（RAG / 语义检索）
        repo.update_contract(contract_id, status="indexing", progress="建立检索索引…")
        from backend.index.vector import index_contract
        index_contract(contract_id, parsed.full_text)

        repo.update_contract(contract_id, status="ready", progress=None, error=None)
        log.info("合同入库完成：%s", contract_id)
    except Exception as e:  # noqa: BLE001
        log.exception("合同入库失败：%s", contract_id)
        repo.update_contract(contract_id, status="error", progress=None,
                             error=f"{type(e).__name__}: {e}"[:500])
