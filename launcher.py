# -*- coding: utf-8 -*-
"""
一键启动（无控制台）。

- 若 .venv 或本地模型缺失，先调用窗口化安装向导 setup_gui.py；
- 安装完成后，后台以 pythonw 启动服务并打开浏览器 http://127.0.0.1:8800。

用系统 Python（pyw / pythonw）运行本文件即可做到全程无黑框。
"""
from __future__ import annotations

import subprocess
import sys
import time
import webbrowser
from pathlib import Path

APP = Path(__file__).resolve().parent
VENV_PY = APP / ".venv" / "Scripts" / "python.exe"
MODEL_3B = APP / "data" / "models" / "qwen2.5-3b-instruct-q4_k_m.gguf"
MODEL_7B = APP / "data" / "models" / "qwen2.5-7b-instruct-q4_k_m.gguf"


def main() -> None:
    if not VENV_PY.exists() or not (MODEL_3B.exists() or MODEL_7B.exists()):
        # 窗口化安装（pyw/系统 python 运行 setup_gui.py）
        subprocess.run([sys.executable, str(APP / "setup_gui.py")])
        if not VENV_PY.exists():
            sys.exit(1)

    detached = getattr(subprocess, "DETACHED_PROCESS", 0)
    subprocess.Popen([str(VENV_PY.parent / "pythonw.exe"), "-m", "backend.main"],
                     cwd=str(APP), creationflags=detached)
    time.sleep(2)
    webbrowser.open("http://127.0.0.1:8800")


if __name__ == "__main__":
    main()
