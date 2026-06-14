"""
下载本地 LLM 模型（GGUF）。

国内网络优先 ModelScope（魔搭，阿里官方，下 Qwen 最稳），失败再退 hf-mirror 镜像。

用法：
    python scripts/download_model.py                 # 下载默认档位(3b)
    python scripts/download_model.py --tier 7b       # 下载 7b
    python scripts/download_model.py --source hf     # 强制用 hf-mirror
    python scripts/download_model.py --source hf --official   # 用 huggingface.co 官方源
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")  # 必须早于 hf 导入
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _via_modelscope(repo: str, filename: str, models_dir: Path) -> Path:
    from modelscope.hub.file_download import model_file_download
    print(f"[modelscope] {repo} :: {filename}")
    path = model_file_download(model_id=repo, file_path=filename, local_dir=str(models_dir))
    return Path(path)


def _via_hf(repo: str, filename: str, models_dir: Path, official: bool) -> Path:
    if official:
        os.environ["HF_ENDPOINT"] = "https://huggingface.co"
    from huggingface_hub import hf_hub_download
    print(f"[hf endpoint={os.environ['HF_ENDPOINT']}] {repo} :: {filename}")
    path = hf_hub_download(repo_id=repo, filename=filename, local_dir=str(models_dir))
    return Path(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", default="3b", choices=["3b", "7b"])
    ap.add_argument("--source", default="modelscope", choices=["modelscope", "hf"])
    ap.add_argument("--official", action="store_true", help="--source hf 时改走 huggingface.co")
    args = ap.parse_args()

    from backend.config import MODEL_REGISTRY, MODELS_DIR

    meta = MODEL_REGISTRY[args.tier]
    target = MODELS_DIR / meta["filename"]
    if target.exists():
        print(f"已存在，跳过：{target}")
        return
    print(f"下载 {meta['label']}  ->  {target}")

    # 选源；ModelScope 失败自动回退 hf-mirror
    order = (["modelscope", "hf"] if args.source == "modelscope" else ["hf"])
    last_err = None
    for src in order:
        try:
            got = (_via_modelscope(meta["repo"], meta["filename"], MODELS_DIR) if src == "modelscope"
                   else _via_hf(meta["repo"], meta["filename"], MODELS_DIR, args.official))
            # 确保落在 target
            if got.resolve() != target.resolve():
                if got.exists():
                    shutil.copy2(got, target)
            if target.exists():
                print(f"完成：{target}（{target.stat().st_size/1e9:.2f} GB）")
                return
        except Exception as e:  # noqa: BLE001
            last_err = e
            print(f"[{src}] 失败：{e}")
    print(f"全部源失败。最后错误：{last_err}")
    sys.exit(1)


if __name__ == "__main__":
    main()
