"""
推送渠道适配器：钉钉 / 飞书 / 企业微信（群机器人 Webhook）。
- 唯一的出站网络请求就在这里
- 钉钉/飞书支持加签（secret）
返回 (ok: bool, detail: str)
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import time
import urllib.parse

import httpx

log = logging.getLogger(__name__)

TIMEOUT = 10.0


def _dingtalk_sign(secret: str) -> tuple[str, str]:
    ts = str(round(time.time() * 1000))
    string_to_sign = f"{ts}\n{secret}"
    h = hmac.new(secret.encode(), string_to_sign.encode(), hashlib.sha256).digest()
    sign = urllib.parse.quote_plus(base64.b64encode(h))
    return ts, sign


def _feishu_sign(secret: str) -> tuple[str, str]:
    ts = str(int(time.time()))
    string_to_sign = f"{ts}\n{secret}"
    h = hmac.new(string_to_sign.encode(), b"", hashlib.sha256).digest()
    sign = base64.b64encode(h).decode()
    return ts, sign


def _send_dingtalk(url: str, secret: str | None, text: str) -> tuple[bool, str]:
    if secret:
        ts, sign = _dingtalk_sign(secret)
        url = f"{url}&timestamp={ts}&sign={sign}"
    payload = {"msgtype": "text", "text": {"content": text}}
    r = httpx.post(url, json=payload, timeout=TIMEOUT)
    data = r.json()
    ok = data.get("errcode") == 0
    return ok, data.get("errmsg", str(data))


def _send_feishu(url: str, secret: str | None, text: str) -> tuple[bool, str]:
    payload: dict = {"msg_type": "text", "content": {"text": text}}
    if secret:
        ts, sign = _feishu_sign(secret)
        payload["timestamp"] = ts
        payload["sign"] = sign
    r = httpx.post(url, json=payload, timeout=TIMEOUT)
    data = r.json()
    ok = data.get("code", data.get("StatusCode", -1)) == 0
    return ok, str(data.get("msg", data))


def _send_wecom(url: str, secret: str | None, text: str) -> tuple[bool, str]:
    payload = {"msgtype": "text", "text": {"content": text}}
    r = httpx.post(url, json=payload, timeout=TIMEOUT)
    data = r.json()
    ok = data.get("errcode") == 0
    return ok, data.get("errmsg", str(data))


_SENDERS = {
    "dingtalk": _send_dingtalk,
    "feishu": _send_feishu,
    "wecom": _send_wecom,
}


def send(channel: dict, text: str) -> tuple[bool, str]:
    """channel: {type, webhook_url, secret}"""
    sender = _SENDERS.get(channel["type"])
    if sender is None:
        return False, f"未知渠道类型：{channel['type']}"
    try:
        return sender(channel["webhook_url"], channel.get("secret"), text)
    except Exception as e:  # noqa: BLE001
        log.warning("推送失败 type=%s: %s", channel["type"], e)
        return False, str(e)
