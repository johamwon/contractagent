"""
Windows 桌面通知（可选，winotify）。装不上则静默跳过。
"""
from __future__ import annotations

import logging

from backend.config import settings

log = logging.getLogger(__name__)


def desktop_notify(title: str, message: str) -> None:
    if not settings.desktop_notify:
        return
    try:
        from winotify import Notification

        Notification(app_id="合同管理 Agent", title=title, msg=message).show()
    except Exception as e:  # noqa: BLE001
        log.debug("桌面通知不可用：%s", e)
