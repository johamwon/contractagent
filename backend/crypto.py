"""
敏感字段对称加密(at-rest)——用于 Webhook 凭据等。
- 密钥:本机生成并持久化到 data/.secret.key(不入库、不出本机)
- 算法:cryptography Fernet（AES128-CBC + HMAC-SHA256）
- 优雅降级:未安装 cryptography 或密钥不可用时回退明文存储，功能不受影响（与项目其余降级一致）
- 兼容:密文带 "enc:v1:" 前缀；无前缀按明文原样返回（兼容旧数据/降级数据）
"""
from __future__ import annotations

import logging

from backend.config import DATA_DIR

log = logging.getLogger(__name__)

_PREFIX = "enc:v1:"
_fernet = None
_init = False


def _get_fernet():
    global _fernet, _init
    if _init:
        return _fernet
    _init = True
    try:
        from cryptography.fernet import Fernet
    except Exception as e:  # noqa: BLE001
        log.warning("未安装 cryptography，Webhook 凭据将以明文存储（功能不受影响）：%s", e)
        _fernet = None
        return None
    key_path = DATA_DIR / ".secret.key"
    try:
        if key_path.exists():
            key = key_path.read_bytes()
        else:
            key = Fernet.generate_key()
            key_path.write_bytes(key)
            try:
                import os
                import stat
                os.chmod(key_path, stat.S_IRUSR | stat.S_IWUSR)  # best-effort 限制权限
            except OSError:
                pass
        _fernet = Fernet(key)
    except Exception as e:  # noqa: BLE001
        log.warning("初始化加密密钥失败，回退明文：%s", e)
        _fernet = None
    return _fernet


def encrypt_field(plaintext: str | None) -> str | None:
    """加密敏感字段。None / 空串原样返回;不可用时回退明文。"""
    if not plaintext:
        return plaintext
    f = _get_fernet()
    if f is None:
        return plaintext
    return _PREFIX + f.encrypt(plaintext.encode("utf-8")).decode("ascii")


def decrypt_field(stored: str | None) -> str | None:
    """解密。无 "enc:v1:" 前缀(明文/旧数据/降级)原样返回;解密失败返回原值。"""
    if not isinstance(stored, str) or not stored.startswith(_PREFIX):
        return stored
    f = _get_fernet()
    if f is None:
        return stored
    try:
        return f.decrypt(stored[len(_PREFIX):].encode("ascii")).decode("utf-8")
    except Exception as e:  # noqa: BLE001
        log.warning("解密失败，返回原值：%s", e)
        return stored
