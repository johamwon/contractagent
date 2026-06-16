"""
llama.cpp 推理封装（llama-cpp-python，纯 CPU）。
- 进程内单例，第一次调用时加载 GGUF
- 支持按档位切换模型（3b/7b）后热重载
- 提供 chat() 与 chat_json()（约束 JSON 输出，给抽取用）
"""
from __future__ import annotations

import json
import logging
import threading
from typing import Optional

from backend.config import MODEL_REGISTRY, settings
from backend.store import repo

log = logging.getLogger(__name__)

_engine: Optional["LlamaEngine"] = None
_lock = threading.Lock()


def _current_tier() -> str:
    # 运行时设置优先于 config 默认
    return repo.get_setting("model_tier", settings.model_tier)


class LlamaEngine:
    def __init__(self, tier: str):
        from llama_cpp import Llama

        self.tier = tier
        meta = MODEL_REGISTRY[tier]
        model_path = settings.model_path if tier == settings.model_tier else \
            (settings.model_path.parent / meta["filename"])
        if not model_path.exists():
            raise FileNotFoundError(
                f"模型文件不存在：{model_path}\n"
                f"请先下载：python scripts/download_model.py --tier {tier}"
            )
        log.info("加载模型 %s (%s)…", meta["filename"], tier)
        self.llm = Llama(
            model_path=str(model_path),
            n_ctx=meta["n_ctx"],
            n_threads=settings.n_threads,
            n_batch=256,
            verbose=False,
        )
        log.info("模型加载完成：%s", meta["label"])

    def chat(self, messages: list[dict], temperature: float | None = None,
             max_tokens: int | None = None) -> str:
        out = self.llm.create_chat_completion(
            messages=messages,
            temperature=settings.temperature if temperature is None else temperature,
            max_tokens=max_tokens or settings.max_tokens,
        )
        return out["choices"][0]["message"]["content"].strip()

    def chat_json(self, messages: list[dict], max_tokens: int | None = None) -> dict:
        """约束模型输出 JSON 对象并解析。失败则尽力截取。"""
        out = self.llm.create_chat_completion(
            messages=messages,
            temperature=0.0,
            max_tokens=max_tokens or settings.max_tokens,
            response_format={"type": "json_object"},
        )
        text = out["choices"][0]["message"]["content"].strip()
        return _loads_lenient(text)


class OpenAIEngine:
    """通过 OpenAI 兼容 HTTP API（如 llama-server）推理。与 LlamaEngine 接口一致。"""

    tier = "server"

    def __init__(self, base_url: str):
        self.base_url = base_url.rstrip("/")

    def _post(self, payload: dict) -> str:
        import httpx
        # MiniCPM-V/Qwen3 默认开启 thinking，会在正文前输出 <think>；抽取/审查/问答需纯净输出，关掉。
        payload.setdefault("chat_template_kwargs", {"enable_thinking": False})
        r = httpx.post(f"{self.base_url}/chat/completions", json=payload, timeout=600.0)
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()

    def chat(self, messages: list[dict], temperature: float | None = None,
             max_tokens: int | None = None) -> str:
        return self._post({
            "messages": messages,
            "temperature": settings.temperature if temperature is None else temperature,
            "max_tokens": max_tokens or settings.max_tokens,
        })

    def chat_json(self, messages: list[dict], max_tokens: int | None = None) -> dict:
        text = self._post({
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": max_tokens or settings.max_tokens,
            "response_format": {"type": "json_object"},
        })
        return _loads_lenient(text)


def _loads_lenient(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # 截取第一个 { 到最后一个 }
        s, e = text.find("{"), text.rfind("}")
        if s != -1 and e != -1 and e > s:
            try:
                return json.loads(text[s:e + 1])
            except json.JSONDecodeError:
                pass
    log.warning("模型 JSON 解析失败，原文前 200 字：%s", text[:200])
    return {}


def get_engine():
    global _engine
    if settings.llm_server_url:
        with _lock:
            if _engine is None or getattr(_engine, "tier", None) != "server":
                _engine = OpenAIEngine(settings.llm_server_url)
                log.info("使用 OpenAI 兼容后端：%s", settings.llm_server_url)
        return _engine
    tier = _current_tier()
    with _lock:
        if _engine is None or _engine.tier != tier:
            _engine = LlamaEngine(tier)
    return _engine


def switch_tier(tier: str) -> None:
    """切换模型档位（下次推理时重载）。"""
    if tier not in MODEL_REGISTRY:
        raise ValueError(f"未知档位：{tier}")
    repo.set_setting("model_tier", tier)
    global _engine
    with _lock:
        _engine = None  # 释放旧模型，下次 get_engine 重载


def reset_engine() -> None:
    """释放已加载的模型，下次推理时按当前 settings 重新加载（如线程数变更后）。"""
    global _engine
    with _lock:
        _engine = None


def engine_ready() -> bool:
    """模型/后端是否就绪（不触发加载）。"""
    if settings.llm_server_url:
        return True
    tier = _current_tier()
    meta = MODEL_REGISTRY[tier]
    return (settings.model_path.parent / meta["filename"]).exists()
