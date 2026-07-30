# -*- coding: utf-8 -*-
"""
方案B（PyInstaller 单文件 exe）的冻结入口。

运行逻辑：
  1) 未冻结时（开发/调试）：直接当作普通脚本运行窗口化安装向导。
  2) 冻结为 onefile exe 后：
       - 首次运行把内置的「便携 Python（embed 版）」+「应用源码」解压到
         %LOCALAPPDATA%\ContractAgent（持久化，不随临时目录被清理）；
       - 给便携 Python 的 _pth 开启 import site，使其能识别 pip 安装的包；
       - 让 setup_gui 以「便携 Python」模式运行（USE_VENV=False），依赖直接装进便携 Python；
       - 安装完成后双击 exe 再次运行会直接进入「已就绪」窗口（启动/重装）。

用户无需预装任何 Python；模型仍按原逻辑下载到本机 data\models。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tkinter as tk
import zipfile
from pathlib import Path

# 让 setup_exe 能 import 到 setup_gui：
#   - 冻结后：setup_gui 已被 PyInstaller 打进 exe（见 build_exe.py 的 --hidden-import），
#     同时把内置 _bundle/app_src 加进 sys.path 作为兜底；
#   - 开发/调试：直接用项目根的 setup_gui.py。
FROZEN = getattr(sys, "frozen", False)
BASE = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parent
BUNDLE = BASE / "_bundle"                       # 冻结后内置的资源目录

if FROZEN:
    sys.path.insert(0, str(BUNDLE / "app_src"))
else:
    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))

import setup_gui  # noqa: E402

LOCAL = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
TARGET = LOCAL / "ContractAgent"                # 持久化安装根目录
PY_DIR = TARGET / "python"                      # 便携 Python
APP_DIR = TARGET / "app"                        # 应用源码
GETPIP = TARGET / "get-pip.py"                  # 引导 pip 用
INSTALLED_FLAG = TARGET / ".installed"          # 安装完成标记


def _extract_zip(src: Path, dst: Path) -> None:
    dst.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(src) as zf:
        zf.extractall(dst)


def _patch_emb_pth(py_dir: Path) -> None:
    """开启 import site，使便携 Python 能识别 Lib\\site-packages 里的第三方包。"""
    for p in py_dir.glob("python*._pth"):
        lines = p.read_text(encoding="utf-8").splitlines()
        patched = []
        changed = False
        for ln in lines:
            if ln.strip() == "#import site":
                patched.append("import site")
                changed = True
            else:
                patched.append(ln)
        if not any(ln.strip() == "import site" for ln in patched):
            patched.append("import site")
            changed = True
        if changed:
            p.write_text("\n".join(patched) + "\n", encoding="utf-8")


def extract_once() -> None:
    """把内置资源解压到持久目录（已存在则跳过）。"""
    TARGET.mkdir(parents=True, exist_ok=True)
    if not (PY_DIR / "python.exe").exists():
        _extract_zip(BUNDLE / "python-embed.zip", PY_DIR)
        _patch_emb_pth(PY_DIR)
    if not APP_DIR.exists():
        shutil.copytree(BUNDLE / "app_src", APP_DIR)
    if not GETPIP.exists():
        shutil.copy(BUNDLE / "get-pip.py", GETPIP)


def _is_installed() -> bool:
    return (
        INSTALLED_FLAG.exists()
        and (PY_DIR / "python.exe").exists()
        and (APP_DIR / "backend" / "main.py").exists()
    )


def _run_wizard() -> None:
    """以便携 Python 模式运行完整安装向导。"""
    setup_gui.APP_DIR = APP_DIR
    setup_gui.USE_VENV = False
    setup_gui.PY = str(PY_DIR / "python.exe")
    setup_gui.PYW = str(PY_DIR / "pythonw.exe")
    setup_gui.GETPIP = str(GETPIP)
    setup_gui.main()
    # 向导结束后判断是否安装成功，写标记
    model_ok = (APP_DIR / "data" / "models").glob("qwen2.5-*-instruct-q4_k_m.gguf")
    if (PY_DIR / "python.exe").exists() and any(True for _ in model_ok):
        INSTALLED_FLAG.write_text("ok\n", encoding="utf-8")


def _launch_app() -> None:
    detached = getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([str(PY_DIR / "pythonw.exe"), "-m", "backend.main"],
                     cwd=str(APP_DIR), creationflags=detached)
    import webbrowser
    import time
    time.sleep(2)
    webbrowser.open("http://127.0.0.1:8800")


def _run_ready_window() -> None:
    """已安装完成：轻量窗口，提供启动 / 重装 / 退出。"""
    root = tk.Tk()
    root.title("合同管理Agent · 已就绪")
    root.geometry("440x220")
    root.resizable(False, False)
    try:
        root.tk.call("tk", "scaling", 1.4)
    except tk.TclError:
        pass
    tk.Label(root, text="安装已完成，应用已就绪。",
             font=("Microsoft YaHei", 13, "bold")).pack(padx=16, pady=(16, 6), anchor="w")
    tk.Label(root, text=f"安装位置：{TARGET}", font=("Microsoft YaHei", 9),
             fg="#666", wraplength=400, justify="left").pack(padx=16, pady=(0, 12), anchor="w")

    def on_launch():
        try:
            _launch_app()
        except Exception as e:  # noqa: BLE001
            tk.messagebox.showerror("启动失败", str(e))
            return
        root.destroy()

    def on_reinstall():
        try:
            if PY_DIR.exists():
                shutil.rmtree(PY_DIR)
            if INSTALLED_FLAG.exists():
                INSTALLED_FLAG.unlink()
        except Exception as e:  # noqa: BLE001
            tk.messagebox.showerror("清空失败", str(e))
            return
        root.destroy()
        _run_wizard()

    btn = tk.Frame(root)
    btn.pack(fill="x", padx=16, pady=(0, 14))
    tk.Button(btn, text="启动应用", width=12, font=("Microsoft YaHei", 10),
              command=on_launch).pack(side="left")
    tk.Button(btn, text="重装/换模型", width=14, font=("Microsoft YaHei", 10),
              command=on_reinstall).pack(side="left", padx=8)
    tk.Button(btn, text="退出", width=12, font=("Microsoft YaHei", 10),
              command=root.destroy).pack(side="right", padx=8)
    root.mainloop()


def main() -> None:
    if not FROZEN:
        # 开发/调试：直接跑向导（系统 Python + venv 模式）
        setup_gui.main()
        return
    extract_once()
    if _is_installed():
        _run_ready_window()
    else:
        _run_wizard()


if __name__ == "__main__":
    main()
