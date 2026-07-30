# -*- coding: utf-8 -*-
"""
构建「方案B」单文件 exe 安装器（PyInstaller onefile，windowed）。

流程：
  1. 在 packaging/_bundle 下组装运行所需资源：
       - app_src/        应用源码（backend / scripts / frontend / requirements.txt / setup_gui.py）
       - python-embed.zip 官方「可嵌入 Python 3.12」（便携 Python，exe 自带，无需系统预装）
       - get-pip.py      给便携 Python 引导 pip
  2. 用 PyInstaller 把 packaging/setup_exe.py 冻结成一个无控制台 exe，
     并把 _bundle 作为数据打进 exe 内部。
  3. 产物：packaging/dist/ContractAgent.exe

用法（需先 pip install pyinstaller）：
  python packaging/build_exe.py
可加 --embed-url 指定 embed 包；可加 --pyver 指定 3.12.x。
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                       # 项目根
BUNDLE = HERE / "_bundle"
APP_SRC = BUNDLE / "app_src"

# 需要打进 app_src 的目录/文件（相对项目根）
APP_ITEMS = ["backend", "scripts", "frontend", "requirements.txt", "setup_gui.py"]

IGNORE_DIRS = {"__pycache__", ".git", ".venv", "data", "node_modules", "packaging", "tests"}
IGNORE_SUFFIXES = {".pyc", ".pyo"}


def _fix_encoding() -> None:
    # Windows runner 默认 stdout/stderr 为 cp1252，无法编码中文日志，强制切到 UTF-8。
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass


def _log(msg: str) -> None:
    line = "[build_exe] " + msg
    try:
        print(line)
    except UnicodeEncodeError:
        print(line.encode("utf-8", "replace").decode("ascii", "replace"))


def _download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    _log(f"下载 {url}  ->  {dest}")
    urllib.request.urlretrieve(url, dest)  # noqa: S310  (构建期可信源)


def _copy_app_src() -> None:
    if APP_SRC.exists():
        shutil.rmtree(APP_SRC)
    APP_SRC.mkdir(parents=True)
    for item in APP_ITEMS:
        src = ROOT / item
        if not src.exists():
            _log(f"跳过不存在的项：{item}")
            continue
        dst = APP_SRC / item
        if src.is_dir():
            shutil.copytree(src, dst, ignore=_ignore)
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    _log(f"已组装应用源码：{APP_SRC}")


def _ignore(dirname: str, names) -> set:
    out = set()
    for n in names:
        full = Path(dirname) / n
        if full.is_dir() and n in IGNORE_DIRS:
            out.add(n)
        elif full.is_file() and full.suffix in IGNORE_SUFFIXES:
            out.add(n)
    return out


def _prepare_embed(pyver: str, embed_url: str | None) -> None:
    zip_path = BUNDLE / "python-embed.zip"
    if not embed_url:
        embed_url = (
            f"https://www.python.org/ftp/python/{pyver}/"
            f"python-{pyver}-embed-amd64.zip"
        )
    if not zip_path.exists():
        try:
            _download(embed_url, zip_path)
        except Exception as e:  # noqa: BLE001
            _log(f"默认源下载失败：{e}；尝试备用镜像...")
            alt = f"https://mirrors.huaweicloud.com/python/{pyver}/python-{pyver}-embed-amd64.zip"
            _download(alt, zip_path)
    else:
        _log(f"已存在，跳过下载：{zip_path}")


def _prepare_getpip() -> None:
    dest = BUNDLE / "get-pip.py"
    if not dest.exists():
        _download("https://bootstrap.pypa.io/get-pip.py", dest)
    else:
        _log(f"已存在，跳过下载：{dest}")


def _run_pyinstaller() -> None:
    pyinstaller = shutil.which("pyinstaller") or "pyinstaller"
    out = HERE / "dist"
    work = HERE / "build"
    cmd = [
        pyinstaller,
        "--noconfirm",
        "--onefile",
        "--windowed",
        "--name", "ContractAgent",
        # setup_exe.py 顶层 import setup_gui（位于项目根），必须把项目根加入分析路径
        # 并显式声明 hidden-import，否则 setup_gui 不会被冻结进 exe，运行时报
        # ModuleNotFoundError: No module named 'setup_gui'。
        f"--paths={ROOT}",
        "--hidden-import=setup_gui",
        f"--distpath={out}",
        f"--workpath={work}",
        f"--add-data={BUNDLE};_bundle",
        str(HERE / "setup_exe.py"),
    ]
    _log("运行 PyInstaller：" + " ".join(cmd))
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        _log("PyInstaller 失败，退出码 " + str(rc))
        sys.exit(rc)
    _log(f"完成！产物：{out / 'ContractAgent.exe'}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pyver", default="3.12.7", help="可嵌入 Python 版本，如 3.12.7")
    ap.add_argument("--embed-url", default=None, help="可嵌入 Python zip 的直接下载地址")
    args = ap.parse_args()

    _fix_encoding()
    BUNDLE.mkdir(parents=True, exist_ok=True)
    _copy_app_src()
    _prepare_embed(args.pyver, args.embed_url)
    _prepare_getpip()
    _run_pyinstaller()


if __name__ == "__main__":
    main()
