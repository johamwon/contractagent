"""系统接口：状态、模型档位切换、隐私/提醒设置。"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.config import MODEL_REGISTRY, settings
from backend.llm.engine import engine_ready, switch_tier
from backend.runtime import set_override
from backend.store import repo

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("")
def status():
    tier = repo.get_setting("model_tier", settings.model_tier)
    model_label = (f"llama-server（{settings.llm_server_url}）" if settings.llm_server_url
                   else MODEL_REGISTRY[tier]["label"])
    # OCR 可用性（不强制初始化重模型，仅探测可导入）
    try:
        import importlib.util
        ocr_installed = importlib.util.find_spec("paddleocr") is not None
    except Exception:  # noqa: BLE001
        ocr_installed = False
    return {
        "model_tier": tier,
        "model_label": model_label,
        "model_ready": engine_ready(),
        "tiers": {k: v["label"] for k, v in MODEL_REGISTRY.items()},
        "ocr_installed": ocr_installed,
        "n_threads": settings.n_threads,
        "cpu_count": __import__("os").cpu_count() or 8,
        "scan_time": f"{settings.reminder_scan_hour:02d}:{settings.reminder_scan_minute:02d}",
        "lead_days": settings.reminder_lead_days,
        "privacy": {
            "push_include_amount": settings.push_include_amount,
            "push_include_parties": settings.push_include_parties,
            "desktop_notify": settings.desktop_notify,
        },
    }


class TierBody(BaseModel):
    tier: str


@router.post("/model_tier")
def set_model_tier(body: TierBody):
    if body.tier not in MODEL_REGISTRY:
        raise HTTPException(400, "未知档位")
    switch_tier(body.tier)
    return {"ok": True, "model_ready": engine_ready()}


class PrivacyBody(BaseModel):
    push_include_amount: bool | None = None
    push_include_parties: bool | None = None
    desktop_notify: bool | None = None


@router.post("/privacy")
def set_privacy(body: PrivacyBody):
    for k, v in body.model_dump().items():
        if v is not None:
            set_override(k, v)
    return {"ok": True}


class ThreadsBody(BaseModel):
    n_threads: int


@router.post("/threads")
def set_threads(body: ThreadsBody):
    import os
    n = max(1, min(os.cpu_count() or 16, body.n_threads))
    set_override("n_threads", n)
    from backend.llm.engine import reset_engine
    reset_engine()  # 线程数变更，下次推理重载模型
    return {"ok": True, "n_threads": n}
