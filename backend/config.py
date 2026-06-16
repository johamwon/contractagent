"""
集中配置。所有路径、模型档位、运行参数都在这里。
设计为纯本地：除「提醒推送」到钉钉/飞书/企微外，无任何出站网络。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 默认走 HF 镜像（国内直连 huggingface.co 常超时）。
# 想用官方源：先设置环境变量 HF_ENDPOINT=https://huggingface.co 再启动。
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

# ---- 路径 ----
BASE_DIR = Path(__file__).resolve().parent.parent          # H:\contractagent
DATA_DIR = BASE_DIR / "data"
CONTRACTS_DIR = DATA_DIR / "contracts"                      # 上传的合同原文件
MODELS_DIR = DATA_DIR / "models"                           # GGUF 模型
LANCEDB_DIR = DATA_DIR / "lancedb"                         # 向量库
EMBED_CACHE_DIR = DATA_DIR / "embed_cache"                 # fastembed 模型缓存（持久，不放 %TEMP%）
DB_PATH = DATA_DIR / "contracts.db"                        # SQLite 元数据/提醒

for _d in (DATA_DIR, CONTRACTS_DIR, MODELS_DIR, LANCEDB_DIR, EMBED_CACHE_DIR):
    _d.mkdir(parents=True, exist_ok=True)


# ---- 本地 LLM 模型档位（可在设置里切换） ----
# 默认 3B：本机 4 核 + 16G 上流畅。7B 质量更好但慢、占内存大。
ModelTier = Literal["3b", "7b"]

MODEL_REGISTRY: dict[str, dict] = {
    "3b": {
        "repo": "Qwen/Qwen2.5-3B-Instruct-GGUF",
        "filename": "qwen2.5-3b-instruct-q4_k_m.gguf",
        "n_ctx": 8192,
        "ram_gb_needed": 3.5,
        "label": "Qwen2.5-3B (Q4_K_M) · 流畅",
    },
    "7b": {
        "repo": "Qwen/Qwen2.5-7B-Instruct-GGUF",
        "filename": "qwen2.5-7b-instruct-q4_k_m.gguf",
        "n_ctx": 8192,
        "ram_gb_needed": 6.5,
        "label": "Qwen2.5-7B (Q4_K_M) · 质量优先",
    },
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CA_", env_file=".env", extra="ignore")

    # 服务
    host: str = "127.0.0.1"
    port: int = 8800
    # 访问控制:本机(127.0.0.1/::1)始终放行;若绑定到 0.0.0.0 被外部访问,
    # 需配置此 token(环境变量 CA_ACCESS_TOKEN)并在请求头 X-Access-Token 携带;
    # 未配置则拒绝一切外部访问(避免误暴露)。
    access_token: str = ""

    # LLM
    model_tier: ModelTier = "3b"
    # 配置后改用 OpenAI 兼容 API（如 llama-server：http://127.0.0.1:8080/v1），替代进程内 llama-cpp-python
    llm_server_url: str = ""
    n_threads: int = Field(default=max(1, (os.cpu_count() or 4) // 2),
                           description="llama.cpp 线程数，默认物理核数(逻辑核/2)")
    temperature: float = 0.1            # 抽取/审查要稳，低温
    max_tokens: int = 1536

    # 向量化（CPU / ONNX，中文）
    embed_model: str = "BAAI/bge-small-zh-v1.5"
    # fastembed 支持的多语言兜底（含中文）
    embed_fallback: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    chunk_size: int = 700               # 字符
    chunk_overlap: int = 120

    # OCR（PP-OCRv6）
    ocr_lang: str = "ch"
    ocr_version: str = "PP-OCRv6"       # 显式锁定；v6 模型取不到时自动降级到默认版本
    ocr_enabled: bool = True            # 装不上 paddleocr 时自动降级为 False
    # 判定"扫描件"：一页可提取文字字符数低于该阈值则走 OCR
    scanned_char_threshold: int = 40

    # 提醒
    reminder_lead_days: list[int] = [30, 7, 1]   # 默认提前量
    reminder_scan_hour: int = 9                  # 每天 09:00 扫描
    reminder_scan_minute: int = 0
    # 推送消息隐私：默认最小化，敏感字段不外发
    push_include_amount: bool = False
    push_include_parties: bool = False
    desktop_notify: bool = True

    @property
    def model_path(self) -> Path:
        return MODELS_DIR / MODEL_REGISTRY[self.model_tier]["filename"]

    @property
    def model_meta(self) -> dict:
        return MODEL_REGISTRY[self.model_tier]


settings = Settings()
