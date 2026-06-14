"""
提醒扫描 + 定时调度。
- 每天固定时刻扫描所有启用节点，命中提前量则推送
- 去重（sent_log）+ 失败记录，桌面通知用 channel_id=0
- run_scan() 也可手动调用（立即扫描 / 测试）
"""
from __future__ import annotations

import json
import logging
from datetime import date

from backend.config import settings
from backend.reminder import channels as ch_mod
from backend.reminder.nodes import parse_date
from backend.reminder.notify import desktop_notify
from backend.store import repo

log = logging.getLogger(__name__)

_scheduler = None
_DESKTOP_CHANNEL_ID = 0


def _effective_leads(node: dict) -> set[int]:
    raw = node.get("lead_days")
    leads = set(json.loads(raw)) if raw else set(settings.reminder_lead_days)
    leads.add(0)  # 到期当天也提醒
    return leads


def _build_message(node: dict, days_until: int, contract_id: str) -> str:
    title = node.get("contract_title") or "（未命名合同）"
    when = "今天到期/触发" if days_until == 0 else f"剩 {days_until} 天"
    lines = [
        f"【合同提醒】{title}",
        f"{node.get('title')}：{node['node_date']}（{when}）",
    ]
    if settings.push_include_parties or settings.push_include_amount:
        fields = {f["field_key"]: f.get("field_value") for f in repo.get_fields(contract_id)}
        if settings.push_include_parties:
            pa, pb = fields.get("party_a"), fields.get("party_b")
            if pa or pb:
                lines.append(f"双方：{pa or '?'} / {pb or '?'}")
        if settings.push_include_amount and fields.get("amount"):
            lines.append(f"金额：{fields['amount']}")
    if node.get("note"):
        lines.append(f"备注：{node['note']}")
    return "\n".join(lines)


def run_scan(today: date | None = None) -> dict:
    today = today or date.today()
    today_str = today.isoformat()
    nodes = repo.list_all_nodes(only_enabled=True, only_confirmed=True)
    chans = repo.list_channels(only_enabled=True)

    checked = fired = sent = failed = 0
    for node in nodes:
        checked += 1
        nd = parse_date(node["node_date"])
        if not nd:
            continue
        days_until = (date.fromisoformat(nd) - today).days
        if days_until < 0 or days_until not in _effective_leads(node):
            continue
        fired += 1
        msg = _build_message(node, days_until, node["contract_id"])

        # 桌面通知（去重）
        if settings.desktop_notify and not repo.already_sent(
                node["id"], days_until, _DESKTOP_CHANNEL_ID, today_str):
            desktop_notify("合同提醒", msg)
            repo.log_sent(node["id"], days_until, _DESKTOP_CHANNEL_ID, today_str, "sent", "desktop")

        # 各 IM 渠道
        for ch in chans:
            if repo.already_sent(node["id"], days_until, ch["id"], today_str):
                continue
            ok, detail = ch_mod.send(ch, msg)
            repo.log_sent(node["id"], days_until, ch["id"], today_str,
                          "sent" if ok else "failed", detail[:300])
            if ok:
                sent += 1
            else:
                failed += 1
                log.warning("节点 %s 推送到渠道 %s 失败：%s", node["id"], ch["id"], detail)

    summary = {"date": today_str, "checked": checked, "fired": fired,
               "sent": sent, "failed": failed}
    log.info("提醒扫描完成：%s", summary)
    return summary


def start_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        return
    from apscheduler.schedulers.background import BackgroundScheduler

    _scheduler = BackgroundScheduler()
    _scheduler.add_job(
        run_scan, "cron",
        hour=settings.reminder_scan_hour, minute=settings.reminder_scan_minute,
        id="daily_scan", replace_existing=True,
    )
    _scheduler.start()
    log.info("提醒调度已启动：每天 %02d:%02d",
             settings.reminder_scan_hour, settings.reminder_scan_minute)


def shutdown_scheduler() -> None:
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=False)
        _scheduler = None
