"""
llama.cpp 推理封装（llama-cpp-python，纯 CPU）。
- 进程内单例，第一次调用时加载 GGUF
- 支持按档位切换模型（3b/7b）后热重载
- 提供 chat() 与 chat_json()（约束 JSON 输出，给抽取用）
"""
from __future__ import annotations

import atexit
import json
import logging
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Optional

from backend.config import MODEL_REGISTRY, settings
from backend.store import repo

log = logging.getLogger(__name__)

_engine: Optional["LlamaEngine"] = None
_lock = threading.Lock()

# ---- 外部 llama-server 管理 ----
_SERVER_PROC: subprocess.Popen | None = None
_SERVER_URL: str = "http://127.0.0.1:8080/v1"


def _find_server_binary() -> Optional[Path]:
    candidates = [
        settings.model_path.parent.parent / "server" / "llama-server.exe",
        settings.model_path.parent.parent / "server" / "llama-server",
    ]
    # 也搜一下 scripts 同级的 bin/
    for base in (
        Path(sys.executable).parent,
        Path(sys.executable).parent.parent,
    ):
        if (base / "llama-server.exe").exists():
            candidates.append(base / "llama-server.exe")
    for p in candidates:
        if p.exists():
            return p
    return None


def _is_port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        s.close()
        return True
    except (socket.timeout, ConnectionRefusedError, OSError):
        return False


def _start_llama_server(binary: Path, model_path: Path, *, port: int = 8080,
                        n_threads: int | None = None) -> str | None:
    global _SERVER_PROC
    host = "127.0.0.1"
    if _is_port_open(host, port):
        log.info("端口 %d 已占用，复用已有服务", port)
        return _SERVER_URL

    cmd = [
        str(binary),
        "-m", str(model_path),
        "--host", host,
        "--port", str(port),
        "-ngl", "0",
        "-c", str(MODEL_REGISTRY[_current_tier()]["n_ctx"]),
    ]
    if n_threads is None:
        n_threads = settings.n_threads
    cmd.extend(["-t", str(n_threads)])

    log.info("启动 llama-server：%s", " ".join(cmd))
    _SERVER_PROC = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0,
    )
    # 等待服务就绪（最多 30 秒）
    for i in range(30):
        if _is_port_open(host, port):
            log.info("llama-server 已就绪（%.1f 秒）", i)
            return _SERVER_URL
        time.sleep(1)
    log.warning("llama-server 启动超时，但继续尝试连接")
    return _SERVER_URL


def _stop_llama_server() -> None:
    global _SERVER_PROC
    if _SERVER_PROC is None:
        return
    log.info("关闭 llama-server 进程...")
    try:
        _SERVER_PROC.terminate()
        _SERVER_PROC.wait(timeout=5)
    except Exception:
        try:
            _SERVER_PROC.kill()
        except Exception:
            pass
    _SERVER_PROC = None


atexit.register(_stop_llama_server)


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
    global _engine, _SERVER_PROC

    # 1) 显式配置了外部 URL → 直连
    if settings.llm_server_url:
        with _lock:
            if _engine is None or getattr(_engine, "tier", None) != "server":
                _engine = OpenAIEngine(settings.llm_server_url)
                log.info("使用 OpenAI 兼容后端：%s", settings.llm_server_url)
        return _engine

    # 2) 尝试自动启动 llama-server
    tier = _current_tier()
    meta = MODEL_REGISTRY[tier]
    model_path = settings.model_path.parent / meta["filename"]
    server_bin = _find_server_binary()

    if server_bin and model_path.exists() and not _is_port_open("127.0.0.1", 8080):
        url = _start_llama_server(server_bin, model_path)
        if url:
            with _lock:
                _engine = OpenAIEngine(url)
                log.info("自动启动 llama-server → 使用 OpenAI 兼容后端")
            return _engine

    # 已运行的服务（端口状态） → 复用
    if _is_port_open("127.0.0.1", 8080):
        with _lock:
            if _engine is None:
                _engine = OpenAIEngine(_SERVER_URL)
                log.info("复用已有 llama-server → %s", _SERVER_URL)
        return _engine

    # 3) 回退到 llama-cpp-python（进程内）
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
    if (settings.model_path.parent / meta["filename"]).exists():
        return True
    # 有 llama-server.exe 也算已就绪（配合自动启动）
    if _find_server_binary() is not None:
        return True
    return False
