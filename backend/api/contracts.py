"""合同相关接口：上传 / 列表 / 详情 / 删除 / 重抽取 / 原文 / 问答 / 检索。"""
from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel

from backend.config import CONTRACTS_DIR
from backend.llm.extract import FIELD_LABELS
from backend.parsing.extract import DOCX_EXT, IMG_EXT, PDF_EXT, detect_file_type
from backend.pipeline import ingest_contract
from backend.store import repo

router = APIRouter(prefix="/api/contracts", tags=["contracts"])

ALLOWED_EXT = PDF_EXT | DOCX_EXT | IMG_EXT


class QARequest(BaseModel):
    question: str
    k: int = 5


class NodeCreate(BaseModel):
    node_type: str = "custom"
    title: str
    node_date: str           # YYYY-MM-DD
    lead_days: list[int] | None = None
    note: str | None = None


@router.post("/upload")
async def upload(background: BackgroundTasks, file: UploadFile = File(...)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(400, f"不支持的文件类型：{ext or '未知'}（支持 PDF/DOCX/图片）")
    cid = uuid.uuid4().hex
    stored = CONTRACTS_DIR / f"{cid}{ext}"
    with stored.open("wb") as f:
        shutil.copyfileobj(file.file, f)

    # 用已生成的 cid 建记录（与文件名保持一致）
    repo.create_contract_with_id(
        cid, file.filename or f"{cid}{ext}", str(stored),
        detect_file_type(file.filename or ""),
    )
    background.add_task(ingest_contract, cid)
    return {"id": cid, "status": "new"}


@router.get("")
def list_contracts(q: str | None = None):
    return repo.list_contracts(q)


# ---- 存量管理：台账 / 文件夹导入 / 导出 / 失败重试（字面路由须在 /{cid} 之前）----
@router.get("/ledger")
def ledger(q: str | None = None):
    return repo.list_contracts_ledger(q)


class FolderImport(BaseModel):
    path: str


@router.post("/import_folder")
def import_folder(body: FolderImport, background: BackgroundTasks):
    root = Path(body.path.strip().strip('"'))
    if not root.is_dir():
        raise HTTPException(400, f"文件夹不存在：{root}")
    found = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in ALLOWED_EXT]
    if not found:
        return {"imported": 0, "total_found": 0, "message": "该文件夹下未找到 PDF/DOCX/图片"}
    imported = 0
    for p in found:
        cid = uuid.uuid4().hex
        stored = CONTRACTS_DIR / f"{cid}{p.suffix.lower()}"
        try:
            shutil.copyfile(p, stored)
        except OSError:
            continue
        repo.create_contract_with_id(cid, p.name, str(stored), detect_file_type(p.name))
        background.add_task(ingest_contract, cid)
        imported += 1
    return {"imported": imported, "total_found": len(found)}


@router.post("/reextract_failed")
def reextract_failed(background: BackgroundTasks):
    ids = repo.list_error_contract_ids()
    for cid in ids:
        repo.update_contract(cid, status="new", error=None)
        background.add_task(ingest_contract, cid)
    return {"retried": len(ids)}


EXPORT_COLUMNS = [
    ("title", "合同名称"), ("party_a", "甲方"), ("party_b", "乙方"),
    ("sign_date", "签订日"), ("effective_date", "生效日"), ("expiry_date", "到期日"),
    ("amount", "金额"), ("payment_method", "付款方式"), ("status", "状态"),
    ("original_filename", "原文件名"), ("created_at", "导入时间"),
]


@router.get("/export")
def export(fmt: str = "xlsx", q: str | None = None):
    rows = repo.list_contracts_ledger(q)
    headers = [h for _, h in EXPORT_COLUMNS]
    keys = [k for k, _ in EXPORT_COLUMNS]
    ts = __import__("datetime").datetime.now().strftime("%Y%m%d_%H%M")

    if fmt == "csv":
        import csv
        import io
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(headers)
        for r in rows:
            w.writerow([(r.get(k) or "") for k in keys])
        data = "﻿" + buf.getvalue()      # UTF-8 BOM，Excel 正确识别中文
        return Response(
            content=data.encode("utf-8"),
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="contracts_{ts}.csv"'},
        )

    # xlsx
    import io
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "合同台账"
    ws.append(headers)
    for r in rows:
        ws.append([(r.get(k) or "") for k in keys])
    for i, h in enumerate(headers, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = max(12, len(h) * 2)
    bio = io.BytesIO()
    wb.save(bio)
    return Response(
        content=bio.getvalue(),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="contracts_{ts}.xlsx"'},
    )


@router.get("/{cid}")
def get_contract(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    fields = repo.get_fields(cid)
    # 附上中文显示名 + 排序
    order = list(FIELD_LABELS.keys())
    fields.sort(key=lambda f: order.index(f["field_key"]) if f["field_key"] in order else 99)
    for f in fields:
        f["label"] = FIELD_LABELS.get(f["field_key"], f["field_key"])
    return {
        "contract": contract,
        "fields": fields,
        "nodes": repo.get_nodes_for_contract(cid),
        "findings": [_label_finding(f) for f in repo.get_findings(cid)],
    }


CAT_LABEL = {"missing": "缺失条款", "unfavorable": "不利条款", "risk": "风险条款"}
SEV_LABEL = {"high": "高", "medium": "中", "low": "低"}


def _label_finding(f: dict) -> dict:
    f = dict(f)
    f["category_label"] = CAT_LABEL.get(f.get("category"), f.get("category"))
    f["severity_label"] = SEV_LABEL.get(f.get("severity"), f.get("severity"))
    return f


@router.post("/{cid}/review")
def review(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    if contract.get("status") != "ready" or not contract.get("full_text"):
        raise HTTPException(400, "合同尚未就绪，无法审查")
    from backend.llm.review import review_contract
    findings = review_contract(contract["full_text"])
    repo.replace_findings(cid, findings)
    return {"findings": [_label_finding(f) for f in repo.get_findings(cid)]}


@router.get("/{cid}/status")
def get_status(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    return {"status": contract["status"], "progress": contract.get("progress"),
            "error": contract.get("error")}


@router.get("/{cid}/text")
def get_text(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    return {"full_text": contract.get("full_text") or ""}


@router.get("/{cid}/file")
def get_file(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    path = Path(contract["stored_path"])
    if not path.exists():
        raise HTTPException(404, "原文件已丢失")
    return FileResponse(path, filename=contract["original_filename"])


@router.delete("/{cid}")
def delete_contract(cid: str):
    contract = repo.get_contract(cid)
    if not contract:
        raise HTTPException(404, "合同不存在")
    # 删原文件
    p = Path(contract["stored_path"])
    if p.exists():
        try:
            p.unlink()
        except OSError:
            pass
    # 删向量
    try:
        from backend.index.vector import delete_contract as del_vec
        del_vec(cid)
    except Exception:  # noqa: BLE001
        pass
    repo.delete_contract(cid)   # 级联删字段/节点
    return {"ok": True}


@router.post("/{cid}/reextract")
def reextract(cid: str, background: BackgroundTasks):
    if not repo.get_contract(cid):
        raise HTTPException(404, "合同不存在")
    repo.update_contract(cid, status="new", error=None)
    background.add_task(ingest_contract, cid)
    return {"ok": True}


@router.post("/{cid}/qa")
def qa(cid: str, req: QARequest):
    if not repo.get_contract(cid):
        raise HTTPException(404, "合同不存在")
    from backend.llm.qa import answer
    return answer(req.question, contract_id=cid, k=req.k)


@router.post("/{cid}/nodes")
def add_node(cid: str, body: NodeCreate):
    if not repo.get_contract(cid):
        raise HTTPException(404, "合同不存在")
    nid = repo.add_node(cid, body.node_type, body.title, body.node_date,
                        lead_days=body.lead_days, source="manual", note=body.note)
    return {"id": nid}
