"""提醒接口：节点增删改、看板、立即扫描；渠道 CRUD 与测试发送。"""
from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from backend.reminder import channels as ch_mod
from backend.reminder.nodes import parse_date
from backend.reminder.scheduler import run_scan
from backend.store import repo

router = APIRouter(prefix="/api", tags=["reminders"])


# ---------------- 节点 ----------------
class NodeUpdate(BaseModel):
    title: str | None = None
    node_date: str | None = None
    lead_days: list[int] | None = None
    enabled: bool | None = None
    note: str | None = None
    review_status: str | None = None


@router.put("/nodes/{node_id}")
def update_node(node_id: int, body: NodeUpdate):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if "enabled" in fields:
        fields["enabled"] = 1 if fields["enabled"] else 0
    if not fields:
        return {"ok": True}
    repo.update_node(node_id, **fields)
    return {"ok": True}


@router.delete("/nodes/{node_id}")
def delete_node(node_id: int):
    repo.delete_node(node_id)
    return {"ok": True}


@router.post("/nodes/{node_id}/confirm")
def confirm_node(node_id: int):
    repo.confirm_node(node_id)
    return {"ok": True}


class ConfirmAll(BaseModel):
    contract_id: str


@router.post("/nodes/confirm_all")
def confirm_all(body: ConfirmAll):
    return {"confirmed": repo.confirm_all_for_contract(body.contract_id)}


NODE_TYPE_LABEL = {
    "expiry": "到期", "effective": "生效", "payment": "付款", "acceptance": "验收",
    "delivery": "交付", "warranty": "质保", "notice": "通知", "custom": "自定义", "other": "事件",
}


def _node_view(n: dict) -> dict:
    iso = parse_date(n["node_date"])
    days = (date.fromisoformat(iso) - date.today()).days if iso else None
    return {
        "id": n["id"], "contract_id": n["contract_id"],
        "contract_title": n.get("contract_title"), "title": n["title"],
        "node_type": n["node_type"], "node_type_label": NODE_TYPE_LABEL.get(n["node_type"], n["node_type"]),
        "node_date": iso or "", "has_date": bool(iso), "days_until": days,
        "note": n.get("note"), "source": n.get("source"),
        "review_status": n.get("review_status", "confirmed"),
    }


@router.get("/reminders/dashboard")
def dashboard():
    out = [_node_view(n) for n in repo.list_all_nodes(only_enabled=True, only_confirmed=True)]
    out = [x for x in out if x["days_until"] is not None]
    out.sort(key=lambda x: x["days_until"])
    return out


@router.get("/reminders/pending")
def pending():
    """待人工审核的自动抽取节点（审核队列）。"""
    return [_node_view(n) for n in repo.list_pending_nodes()]


@router.post("/reminders/scan")
def scan_now():
    return run_scan()


# ---------------- 渠道 ----------------
class ChannelCreate(BaseModel):
    type: str               # dingtalk / feishu / wecom
    name: str
    webhook_url: str
    secret: str | None = None


class ChannelUpdate(BaseModel):
    name: str | None = None
    webhook_url: str | None = None
    secret: str | None = None
    enabled: bool | None = None


def _mask(ch: dict) -> dict:
    ch = dict(ch)
    url = ch.get("webhook_url") or ""
    ch["webhook_url_masked"] = (url[:38] + "…") if len(url) > 40 else url
    ch.pop("webhook_url", None)
    ch["has_secret"] = bool(ch.pop("secret", None))
    return ch


@router.get("/channels")
def list_channels():
    return [_mask(c) for c in repo.list_channels()]


@router.post("/channels")
def add_channel(body: ChannelCreate):
    if body.type not in ("dingtalk", "feishu", "wecom"):
        raise HTTPException(400, "渠道类型须为 dingtalk/feishu/wecom")
    cid = repo.add_channel(body.type, body.name, body.webhook_url, body.secret)
    return {"id": cid}


class ChannelTestRaw(BaseModel):
    type: str
    webhook_url: str
    secret: str | None = None


@router.post("/channels/test_raw")
def test_channel_raw(body: ChannelTestRaw):
    """保存前直接用填写的 Webhook 测试一次（不落库）。"""
    if not body.webhook_url:
        raise HTTPException(400, "请先填写 Webhook URL")
    ok, detail = ch_mod.send(
        {"type": body.type, "webhook_url": body.webhook_url, "secret": body.secret},
        "【合同管理 Agent】测试推送，配置成功 ✅")
    return {"ok": ok, "detail": detail}


@router.put("/channels/{channel_id}")
def update_channel(channel_id: int, body: ChannelUpdate):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if "enabled" in fields:
        fields["enabled"] = 1 if fields["enabled"] else 0
    if fields:
        repo.update_channel(channel_id, **fields)
    return {"ok": True}


@router.delete("/channels/{channel_id}")
def delete_channel(channel_id: int):
    repo.delete_channel(channel_id)
    return {"ok": True}


@router.post("/channels/{channel_id}/test")
def test_channel(channel_id: int):
    ch = repo.get_channel(channel_id)
    if not ch:
        raise HTTPException(404, "渠道不存在")
    ok, detail = ch_mod.send(ch, "【合同管理 Agent】这是一条测试推送，配置成功 ✅")
    return {"ok": ok, "detail": detail}
