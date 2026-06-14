"""
把手动下载的 bge-small-zh-v1.5 文件安装到 fastembed 缓存，使其离线可用。

步骤：
1) 从 https://hf-mirror.com/Qdrant/bge-small-zh-v1.5/tree/main 下载下列文件到任一文件夹：
       config.json  model_optimized.onnx  ort_config.json
       special_tokens_map.json  tokenizer.json  tokenizer_config.json  vocab.txt
2) 运行：
       .\.venv\Scripts\python.exe scripts\install_bge.py  <你存放这些文件的文件夹>
   例：.\.venv\Scripts\python.exe scripts\install_bge.py D:\downloads\bge
脚本会把文件摆成 fastembed 期望的缓存布局并做离线加载校验。
"""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# fastembed 对该模型固定使用的源仓库与 revision（与已安装 fastembed 版本对应）
REPO_DIR = "models--Qdrant--bge-small-zh-v1.5"
REVISION = "46fbe35fd4374a00fee7de77dfddaeb6dd6a2c59"
REQUIRED = [
    "config.json", "model_optimized.onnx", "ort_config.json",
    "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json", "vocab.txt",
]


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = Path(sys.argv[1]).expanduser()
    if not src.is_dir():
        print(f"源文件夹不存在：{src}")
        return 2

    missing = [f for f in REQUIRED if not (src / f).exists()]
    if missing:
        print("以下文件缺失，请先下载齐全：")
        for f in missing:
            print("  -", f)
        return 2

    from backend.config import EMBED_CACHE_DIR

    snap = EMBED_CACHE_DIR / REPO_DIR / "snapshots" / REVISION
    refs = EMBED_CACHE_DIR / REPO_DIR / "refs"
    snap.mkdir(parents=True, exist_ok=True)
    refs.mkdir(parents=True, exist_ok=True)

    for f in REQUIRED:
        shutil.copy2(src / f, snap / f)
        print(f"  copied {f}")
    (refs / "main").write_text(REVISION, encoding="utf-8")
    print(f"已写入缓存布局：{snap}")

    # 离线加载校验
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    try:
        from fastembed import TextEmbedding
        m = TextEmbedding(model_name="BAAI/bge-small-zh-v1.5", cache_dir=str(EMBED_CACHE_DIR))
        dim = len(next(iter(m.embed(["合同到期日与付款方式"]))))
        print(f"\n校验成功 ✓  bge-small-zh-v1.5 离线可用  dim={dim}")
        print("重启服务后，中文检索/问答即用 bge。")
        return 0
    except Exception as e:  # noqa: BLE001
        print(f"\n校验失败：{type(e).__name__}: {e}")
        print("请确认 7 个文件完整无损（model_optimized.onnx 应约 90MB）。")
        return 1


if __name__ == "__main__":
    sys.exit(main())
