"""预热/重试下载中文向量模型 bge-small-zh-v1.5（fastembed）。
镜像读超时常见，这里调大超时并重试若干次。"""
import os
import sys
import time
from pathlib import Path

# 必须在导入 huggingface_hub / fastembed 之前设置
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "120"   # 单文件读超时
os.environ["HF_HUB_ETAG_TIMEOUT"] = "30"        # HEAD 超时

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

MODEL = "BAAI/bge-small-zh-v1.5"
RETRIES = 5


def main():
    from fastembed import TextEmbedding
    from backend.config import EMBED_CACHE_DIR
    print(f"endpoint={os.environ['HF_ENDPOINT']}  目标={MODEL}  cache={EMBED_CACHE_DIR}")
    for i in range(1, RETRIES + 1):
        try:
            print(f"[尝试 {i}/{RETRIES}] 下载/加载中…")
            m = TextEmbedding(model_name=MODEL, cache_dir=str(EMBED_CACHE_DIR))
            vec = next(iter(m.embed(["合同到期日与付款方式"])))
            print(f"成功 ✓  dim={len(vec)}  模型={MODEL}")
            return 0
        except Exception as e:  # noqa: BLE001
            print(f"  失败：{type(e).__name__}: {e}")
            time.sleep(3)
    print("多次重试仍失败。可稍后再试，或继续用多语言兜底模型。")
    return 1


if __name__ == "__main__":
    sys.exit(main())
