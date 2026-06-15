"""
运行时设置覆盖：把可在界面里改的设置持久化到 app_settings，
并在启动时回填到 settings 对象。模型档位由 llm.engine 单独管理。
"""
from __future__ import annotations

from backend.config import settings
from backend.store import repo

OVERRIDABLE = {
    "push_include_amount": bool,
    "push_include_parties": bool,
    "desktop_notify": bool,
    "reminder_scan_hour": int,
    "reminder_scan_minute": int,
    "n_threads": int,
}


def load_overrides() -> None:
    for key in OVERRIDABLE:
        val = repo.get_setting(key, None)
        if val is not None:
            setattr(settings, key, val)


def set_override(key: str, value) -> None:
    if key not in OVERRIDABLE:
        raise ValueError(f"不可覆盖的设置：{key}")
    caster = OVERRIDABLE[key]
    value = caster(value)
    setattr(settings, key, value)
    repo.set_setting(key, value)
