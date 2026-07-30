"""
下载本地 LLM 模型（GGUF）。

回退链：
  1) 自动 pip install 缺失的下载库（modelscope / huggingface_hub）
  2) 用 huggingface_hub 走 hf-mirror.com 镜像
  3) 用 huggingface_hub 走 huggingface.co 官方
  4) 直链 urllib 下载（hf-mirror.com / huggingface.co）
  5) ModelScope SDK 下载

用法：
    python scripts/download_model.py                 # 下载默认档位(3b)
    python scripts/download_model.py --tier 7b       # 下载 7b
    python scripts/download_model.py --source modelscope  # 优先 ModelScope
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------
HF_MIRROR_RAW = "https://hf-mirror.com"
HF_OFFICIAL = "https://huggingface.co"
MODELSCOPE_RAW = "https://modelscope.cn"

CHUNK = 8 * 1024 * 1024  # 8 MB 分块下载


def _is_valid_gguf(path: Path) -> bool:
    """检查文件是否为有效 GGUF（魔数 + 基本大小门槛）。"""
    try:
        st = path.stat()
        if st.st_size < 100 * 1024 * 1024:  # <100MB 不可能是有效模型
            return False
        with path.open("rb") as f:
            magic = f.read(4)
        return magic == b"GGUF"
    except OSError:
        return False


# ---------------------------------------------------------------------------
def _fix_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8")
            except Exception:
                pass


def _log(msg: str) -> None:
    line = f"[download] {msg}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("utf-8", "replace").decode("ascii", "replace"), flush=True)


def _ensure_pkg(pkg: str) -> bool:
    """确保某个 Python 包已安装，缺失则自动 pip install。"""
    try:
        __import__(pkg)
        return True
    except ImportError:
        pass
    _log(f"正在 pip install {pkg}…")
    py = sys.executable
    rc = subprocess.run(
        [py, "-m", "pip", "install", "--disable-pip-version-check", pkg],
        capture_output=False,
    ).returncode
    if rc != 0:
        _log(f"❌ pip install {pkg} 失败（退出码 {rc}）")
        return False
    try:
        __import__(pkg)
        return True
    except ImportError:
        return False


def _download_url(url: str, dest: Path) -> bool:
    """直链下载（urllib），带进度提示，校验完整才返回 True。"""
    _log(f"直链下载 {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ContractAgent/1.0"})
        with urllib.request.urlopen(req, timeout=120) as resp:  # noqa: S310
            total = int(resp.headers.get("Content-Length", 0))
            with dest.open("wb") as f:
                downloaded = 0
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded * 100 // total
                        mb = downloaded / (1024 * 1024)
                        _log(f"  {pct}% ({mb:.0f} MB / {total/(1024*1024):.0f} MB)")
            if total > 0 and downloaded != total:
                _log(f"下载不完整（收到 {downloaded} 字节 / 期望 {total} 字节）")
                if dest.exists():
                    dest.unlink()
                return False
        return True
    except Exception as e:
        _log(f"直链下载失败：{e}")
        if dest.exists():
            dest.unlink()
        return False


# ---------------------------------------------------------------------------
# 各源下载尝试
# ---------------------------------------------------------------------------
def _via_hf_hub(repo: str, filename: str, models_dir: Path, official: bool = False) -> Path | None:
    """通过 huggingface_hub 下载（会自动处理 LFS）。official=True 走官方源。"""
    if not _ensure_pkg("huggingface_hub"):
        _log("huggingface_hub 未安装，跳过")
        return None

    from huggingface_hub import hf_hub_download

    endpoint = HF_OFFICIAL if official else HF_MIRROR_RAW
    os.environ["HF_ENDPOINT"] = endpoint
    _log(f"huggingface_hub (endpoint={endpoint}) → {repo} :: {filename}")
    try:
        path = hf_hub_download(
            repo_id=repo,
            filename=filename,
            local_dir=str(models_dir),
            local_files_only=False,
        )
        return Path(path)
    except Exception as e:
        _log(f"huggingface_hub({endpoint}) 失败：{e}")
        return None


def _via_direct_url(repo: str, filename: str, models_dir: Path) -> Path | None:
    """直链 urllib 下载，依次尝试 hf-mirror.com 和 huggingface.co 的 raw URL。"""
    urls = [
        f"{HF_MIRROR_RAW}/{repo}/resolve/main/{filename}",
        f"{HF_OFFICIAL}/{repo}/resolve/main/{filename}",
    ]
    dst = models_dir / filename
    for url in urls:
        _log(f"尝试直链：{url}")
        if _download_url(url, dst):
            if dst.exists() and _is_valid_gguf(dst):
                return dst
    return None


def _via_modelscope(repo: str, filename: str, models_dir: Path) -> Path | None:
    """通过 ModelScope SDK 下载。"""
    if not _ensure_pkg("modelscope"):
        _log("modelscope SDK 未安装，跳过")
        return None

    from modelscope.hub.file_download import model_file_download

    _log(f"ModelScope SDK → {repo} :: {filename}")
    try:
        path = model_file_download(
            model_id=repo,
            file_path=filename,
            local_dir=str(models_dir),
        )
        return Path(path)
    except Exception as e:
        _log(f"ModelScope SDK 失败：{e}")
        return None


# ---------------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tier", default="3b", choices=["3b", "7b"])
    ap.add_argument(
        "--source", default="auto", choices=["auto", "modelscope", "hf", "hf-mirror", "direct"]
    )
    args = ap.parse_args()

    from backend.config import MODEL_REGISTRY, MODELS_DIR

    _fix_encoding()
    meta = MODEL_REGISTRY[args.tier]
    target = MODELS_DIR / meta["filename"]
    if target.exists():
        if _is_valid_gguf(target):
            _log(f"已存在，跳过：{target}（{target.stat().st_size/1e9:.2f} GB）")
            return
        else:
            _log(f"文件无效（非 GGUF 或已损坏），重新下载：{target}")
            target.unlink()

    _log(f"下载 {meta['label']}  ->  {target}")
    MODELS_DIR.mkdir(parents=True, exist_ok=True)

    # ---- 按 source 参数决定回退链 ----
    if args.source in ("modelscope",):
        order = ["modelscope", "hf_hub_mirror", "hf_hub_official", "direct", "modelscope_dir"]
    elif args.source in ("hf", "hf-mirror"):
        order = ["hf_hub_mirror", "hf_hub_official", "direct", "modelscope"]
    elif args.source == "direct":
        order = ["direct", "hf_hub_mirror"]
    else:  # auto — 优先 hf-mirror（比 ModelScope 快），再层层回退
        order = [
            "hf_hub_mirror",
            "hf_hub_official",
            "direct",
            "modelscope",
        ]

    last_err = None
    for src in order:
        try:
            got: Path | None = None
            if src == "hf_hub_mirror":
                got = _via_hf_hub(meta["repo"], meta["filename"], MODELS_DIR, official=False)
            elif src == "hf_hub_official":
                got = _via_hf_hub(meta["repo"], meta["filename"], MODELS_DIR, official=True)
            elif src == "direct":
                got = _via_direct_url(meta["repo"], meta["filename"], MODELS_DIR)
            elif src == "modelscope":
                got = _via_modelscope(meta["repo"], meta["filename"], MODELS_DIR)

            if got is not None and got.exists():
                if got.resolve() != target.resolve():
                    shutil.copy2(got, target)
                if target.exists() and _is_valid_gguf(target):
                    _log(f"下载完成：{target}（{target.stat().st_size/1e9:.2f} GB）")
                    return
        except Exception as e:
            last_err = e
            _log(f"[{src}] 失败：{e}")

    _log(f"❌ 全部源失败。最后错误：{last_err}")
    sys.exit(1)


if __name__ == "__main__":
    main()
