"""
文本向量化（fastembed，CPU/ONNX，不引入 torch）。
默认 bge-small-zh-v1.5；不支持时回退多语言 e5-small。
"""
from __future__ import annotations

import logging
import threading
from typing import Optional

from backend.config import EMBED_CACHE_DIR, settings

log = logging.getLogger(__name__)

# fastembed 用 loguru，会对「本地缓存未命中 bge 自动回退」打 ERROR 噪声；这里静音，错误由我们自己处理
try:
    from loguru import logger as _loguru
    _loguru.disable("fastembed")
except Exception:  # noqa: BLE001
    pass

_model = None
_model_name: Optional[str] = None
_dim: Optional[int] = None
_lock = threading.Lock()

# bge 中文检索：查询侧加指令前缀效果更好
_BGE_QUERY_PREFIX = "为这个句子生成表示以用于检索相关文章："


def _try(name: str, local_only: bool):
    from fastembed import TextEmbedding

    kwargs = {"cache_dir": str(EMBED_CACHE_DIR)}
    if local_only:
        kwargs["local_files_only"] = True   # 只读缓存，绝不联网
    m = TextEmbedding(model_name=name, **kwargs)
    vec = next(iter(m.embed(["测试"])))
    return m, len(vec)


def _load():
    global _model, _model_name, _dim
    if _model is not None:
        return
    candidates = [settings.embed_model, settings.embed_fallback]

    # 第一轮：仅本地缓存（运行时快、不卡网络）。bge 优先，没有则用多语言兜底。
    for name in candidates:
        try:
            _model, _dim = _try(name, local_only=True)
            _model_name = name
            log.info("Embedding 就绪（本地缓存）：%s (dim=%d)", name, _dim)
            return
        except Exception:  # noqa: BLE001
            pass

    # 第二轮：本地都没有 -> 允许联网下载（仅首次部署需要；网络差可改用 scripts/warm_embed.py 或 install_bge.py）
    for name in candidates:
        try:
            _model, _dim = _try(name, local_only=False)
            _model_name = name
            log.info("Embedding 就绪（已下载）：%s (dim=%d)", name, _dim)
            return
        except Exception as e:  # noqa: BLE001
            log.warning("加载 embedding 模型 %s 失败：%s", name, e)
    raise RuntimeError("没有可用的 embedding 模型。请运行 scripts/warm_embed.py 或 scripts/install_bge.py。")


def get_dim() -> int:
    with _lock:
        _load()
    return _dim  # type: ignore[return-value]


def embed_texts(texts: list[str], batch_size: int = 64) -> list[list[float]]:
    with _lock:
        _load()
    # 分批嵌入，降低大合同（数百块）的内存峰值
    out: list[list[float]] = []
    for i in range(0, len(texts), batch_size):
        for v in _model.embed(texts[i:i + batch_size]):  # type: ignore[union-attr]
            out.append(list(map(float, v)))
    return out


def embed_query(text: str) -> list[float]:
    with _lock:
        _load()
    q = text
    if _model_name and "bge" in _model_name.lower():
        q = _BGE_QUERY_PREFIX + text
    return list(map(float, next(iter(_model.embed([q])))))  # type: ignore[union-attr]
