"""
下载 llama.cpp 预编译 llama-server.exe（无需 VS 编译器）。

从 GitHub Releases 获取最新版本，下载 Windows CPU 版 ZIP，
解压 llama-server.exe 及配套 DLL 到 data/server/。

用法：
    python scripts/download_server.py
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


FALLBACK_VERSION = "b10182"
DOWNLOAD_URL_FMT = "https://github.com/ggml-org/llama.cpp/releases/download/{version}/{filename}"


def _fix_encoding() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8")
            except Exception:
                pass


def _log(msg: str) -> None:
    line = f"[server] {msg}"
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("utf-8", "replace").decode("ascii", "replace"), flush=True)


def _fetch_latest_version() -> str:
    """从 GitHub API 获取最新 release tag，失败则用内置 fallback."""
    url = "https://api.github.com/repos/ggml-org/llama.cpp/releases/latest"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ContractAgent/1.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:  # noqa: S310
            data = json.loads(resp.read())
        tag = data.get("tag_name", "")
        if tag:
            _log(f"最新版本：{tag}")
            return tag
    except Exception as e:
        _log(f"获取最新版本号失败：{e}，使用 fallback {FALLBACK_VERSION}")
    return FALLBACK_VERSION


def _download_zip(url: str, dest: Path) -> bool:
    """下载 ZIP 文件，带进度提示."""
    _log(f"下载 {url}")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "ContractAgent/1.0"})
        with urllib.request.urlopen(req, timeout=600) as resp:  # noqa: S310
            total = int(resp.headers.get("Content-Length", 0))
            with dest.open("wb") as f:
                downloaded = 0
                while True:
                    chunk = resp.read(8 * 1024 * 1024)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total:
                        pct = downloaded * 100 // total
                        _log(f"  {pct}% ({downloaded / 1024 / 1024:.0f} MB / {total / 1024 / 1024:.0f} MB)")
        return True
    except Exception as e:
        _log(f"下载失败：{e}")
        return False


def main() -> None:
    _fix_encoding()

    # 目标目录：data/server/（与 engine.py _find_server_binary 保持一致）
    from backend.config import MODELS_DIR

    server_dir = MODELS_DIR.parent / "server"
    server_exe = server_dir / "llama-server.exe"

    if server_exe.exists():
        _log(f"llama-server.exe 已存在：{server_exe}")
        return

    server_dir.mkdir(parents=True, exist_ok=True)

    version = _fetch_latest_version()
    zip_name = f"llama-{version}-bin-win-cpu-x64.zip"
    url = DOWNLOAD_URL_FMT.format(version=version, filename=zip_name)

    with tempfile.TemporaryDirectory() as tmp_str:
        tmp = Path(tmp_str)
        tmp_zip = tmp / zip_name

        if not _download_zip(url, tmp_zip):
            _log("下载失败，请检查网络后重试")
            sys.exit(1)

        _log("解压中…")
        with zipfile.ZipFile(tmp_zip, "r") as zf:
            for member in zf.namelist():
                name = Path(member).name.lower()
                # 提取私有二进制和必要的 DLL
                if name.startswith("llama-server") or (
                    name.endswith(".dll") and "ggml" in name
                ):
                    _log(f"  解压 {member}")
                    zf.extract(member, tmp)
                    src = tmp / member
                    if src.is_file():
                        shutil.move(str(src), str(server_dir / Path(member).name))
                elif name.endswith(".dll"):
                    # 其他 DLL 也带上（如 vulkan / opencl / 运行时依赖）
                    zf.extract(member, tmp)
                    src = tmp / member
                    if src.is_file():
                        shutil.move(str(src), str(server_dir / Path(member).name))

    if server_exe.exists():
        _log(f"安装完成：{server_exe} ({server_exe.stat().st_size / 1024 / 1024:.0f} MB)")
    else:
        _log("错误：解压后未找到 llama-server.exe")
        sys.exit(1)


if __name__ == "__main__":
    main()
