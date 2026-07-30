# -*- coding: utf-8 -*-
"""
合同管理 Agent —— 窗口化安装向导（tkinter，标准库，无需 venv 即可运行）。

用「系统 Python」双击/pyw 运行本文件，依次完成：
  1) 检查 Python 3.10+   2) 创建虚拟环境 .venv   3) 安装基础依赖
  4) 下载 llama-server.exe（预编译，无需编译器）   5) 安装 PaddleOCR（CPU）
  6) 下载本地模型（约 2GB，窗口内显示日志）   7) 预热中文向量模型
全程在窗口中显示进度与日志，不使用黑框控制台。
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk

# ----------------------------------------------------------------------------
# 运行模式（两种）：
#   1) 系统 Python 模式（未冻结）：用 sys.executable 建 .venv，依赖装进 venv。
#   2) 冻结模式（PyInstaller 单文件 exe，方案B）：依赖直接装进「内置便携 Python」
#      （%LOCALAPPDATA%\ContractAgent\python），不另外建 venv。
# 下面这组变量可被子类/构建入口（setup_exe.py）在 main() 前改写。
# ----------------------------------------------------------------------------
APP_DIR = Path(__file__).resolve().parent          # 应用源码目录（运行时）
USE_VENV = True                                    # 是否用 venv（冻结模式为 False）
PY = sys.executable                                # 运行 pip / 脚本的 python
PYW = None                                         # 无控制台启动后端的 pythonw
GETPIP = None                                      # 便携 Python 的 get-pip.py 路径

MODEL = APP_DIR / "data" / "models" / "qwen2.5-3b-instruct-q4_k_m.gguf"

# 档位 -> GGUF 文件名（setup_gui 用系统 Python 运行，不能 import backend.config）
MODEL_FILES = {
    "3b": "qwen2.5-3b-instruct-q4_k_m.gguf",
    "7b": "qwen2.5-7b-instruct-q4_k_m.gguf",
}

STEPS = [
    ("检查运行环境", "step_check_python"),
    ("准备 Python 环境", "step_make_venv"),
    ("安装基础依赖", "step_pip_base"),
    ("下载 llama-server.exe 推理服务", "step_download_server"),
    ("安装 OCR（PaddlePaddle / CPU）", "step_pip_paddle"),
    ("下载本地模型（约 2GB）", "step_download_model"),
    ("预热中文向量模型 bge", "step_warm_embed"),
]

MARK = {"idle": "○", "running": "●", "done": "✓", "error": "✗"}
COLOR = {"idle": "#555", "running": "#2563eb", "done": "#10B981", "error": "#DC2626"}


class Installer:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.cancelled = False
        self.proc = None
        self.running = False

        root.title("合同管理Agent · 安装向导")
        root.geometry("680x680")
        root.minsize(680, 560)
        root.resizable(False, True)
        try:
            root.tk.call("tk", "scaling", 1.4)
        except tk.TclError:
            pass

        # 顶部说明
        tk.Label(root, text="合同管理Agent 一键安装（模型将下载到本机 data\\models）",
                 font=("Microsoft YaHei", 12, "bold")).pack(padx=16, pady=(14, 6), anchor="w")
        tk.Label(root, text="安装过程中请保持联网；窗口关闭即取消当前步骤。",
                 font=("Microsoft YaHei", 9), fg="#666").pack(padx=16, pady=(0, 8), anchor="w")

        # 模型档位选择（默认推荐 3B）
        tier_frame = ttk.LabelFrame(root, text="本地模型档位", padding=(10, 6))
        tier_frame.pack(fill="x", padx=16, pady=4)
        self.tier_var = tk.StringVar(value="3b")
        self.rb3 = tk.Radiobutton(
            tier_frame, text="3B · 流畅（推荐：普通笔记本 4核/16G 即可）",
            variable=self.tier_var, value="3b", font=("Microsoft YaHei", 10))
        self.rb7 = tk.Radiobutton(
            tier_frame, text="7B · 质量优先（需 ≥6.5G 空闲内存，更慢）",
            variable=self.tier_var, value="7b", font=("Microsoft YaHei", 10))
        self.rb3.pack(anchor="w", padx=4, pady=2)
        self.rb7.pack(anchor="w", padx=4, pady=2)
        tk.Label(
            tier_frame,
            text="推荐 3B：CPU 推理抽取一份合同约 30–60 秒，内存占用小；若机器内存充裕且追求"
                 "更高抽取/问答质量，再选 7B（需先下载更大模型并关闭占用内存的程序）。",
            font=("Microsoft YaHei", 9), fg="#666", wraplength=600, justify="left",
        ).pack(anchor="w", padx=4, pady=(2, 4))

        # 步骤列表
        steps_frame = ttk.LabelFrame(root, text="安装步骤", padding=(10, 6))
        steps_frame.pack(fill="x", padx=16, pady=4)
        self.step_labels = []
        for label, _ in STEPS:
            l = tk.Label(steps_frame, text=f"{MARK['idle']}  {label}",
                         anchor="w", font=("Microsoft YaHei", 10), fg=COLOR["idle"])
            l.pack(fill="x", padx=4, pady=2)
            self.step_labels.append(l)

        # 进度条
        self.bar = ttk.Progressbar(root, mode="indeterminate")
        self.bar.pack(fill="x", padx=16, pady=(10, 4))

        # 按钮（先于日志区 pack 到窗口底部：即使高 DPI 缩放下内容超高，
        # 被压缩的也是日志区，按钮始终可见）
        btn_frame = tk.Frame(root)
        btn_frame.pack(side="bottom", fill="x", padx=16, pady=(0, 12))
        self.btn_start = tk.Button(btn_frame, text="开始安装", width=12,
                                   command=self.on_start, font=("Microsoft YaHei", 10))
        self.btn_start.pack(side="left")
        self.btn_cancel = tk.Button(btn_frame, text="取消", width=12,
                                    command=self.on_cancel, font=("Microsoft YaHei", 10))
        self.btn_cancel.pack(side="left", padx=8)
        self.btn_launch = tk.Button(btn_frame, text="启动应用", width=12, state="disabled",
                                     command=self.on_launch, font=("Microsoft YaHei", 10))
        self.btn_launch.pack(side="right")
        self.btn_exit = tk.Button(btn_frame, text="退出", width=12,
                                  command=root.destroy, font=("Microsoft YaHei", 10))
        self.btn_exit.pack(side="right", padx=8)

        # 日志
        self.log_box = scrolledtext.ScrolledText(
            root, height=11, font=("Consolas", 9),
            state="disabled", bg="#0d1117", fg="#d6deeb")
        self.log_box.pack(fill="both", expand=True, padx=16, pady=6)

        root.protocol("WM_DELETE_WINDOW", self.on_cancel)

    # ---- UI 辅助（线程安全） ----
    def log(self, text: str) -> None:
        self.root.after(0, lambda: self._append(text.rstrip("\n")))

    def _append(self, text: str) -> None:
        self.log_box.config(state="normal")
        self.log_box.insert("end", text + "\n")
        self.log_box.see("end")
        self.log_box.config(state="disabled")

    def set_step(self, idx: int, status: str) -> None:
        self.root.after(0, lambda i=idx, s=status: self.step_labels[i].config(
            text=f"{MARK[s]}  {STEPS[i][0]}", fg=COLOR[s]))

    def set_running(self, running: bool) -> None:
        self.root.after(0, lambda: (
            self.btn_start.config(state="disabled" if running else "normal"),
            self.btn_cancel.config(state="disabled" if not running else "normal"),
        ))

    def set_launch_enabled(self, ok: bool) -> None:
        self.root.after(0, lambda: self.btn_launch.config(state="normal" if ok else "disabled"))

    # ---- 子进程流式执行 ----
    def run(self, cmd, cwd=APP_DIR, warn_only=False):
        self.log("> " + " ".join(str(c) for c in cmd))
        self.proc = subprocess.Popen(
            cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", bufsize=1)
        assert self.proc.stdout is not None
        for line in self.proc.stdout:
            if self.cancelled:
                self.proc.terminate()
                break
            self.log(line.rstrip("\n"))
        rc = self.proc.wait()
        self.proc = None
        if rc != 0 and not warn_only:
            self.log(f"[失败] 退出码 {rc}")
        return rc == 0

    # ---- 各步骤 ----
    def step_check_python(self) -> bool:
        v = sys.version_info
        self.log(f"检测到 {v.major}.{v.minor}.{v.micro}")
        if (v.major, v.minor) < (3, 10):
            self.log("需要 Python 3.10+，请先安装 Python 3.12 并勾选 Add to PATH。")
            return False
        if USE_VENV:
            self.log("使用「系统 Python + 虚拟环境」模式。")
        else:
            self.log("使用「内置便携 Python」模式（无需系统预装 Python）。")
        return True

    def step_make_venv(self) -> bool:
        # 冻结模式：便携 Python 直接承载依赖，只需确保有 pip（用 get-pip.py 引导）
        if not USE_VENV:
            if GETPIP and Path(GETPIP).exists() and not self._has_pip():
                self.log("引导 pip 到便携 Python（首次）...")
                if not self.run([str(PY), str(GETPIP)], warn_only=True):
                    self.log("⚠ 引导 pip 失败，请检查网络。")
                    return False
            else:
                self.log("pip 已就绪，跳过。")
            return True
        venv_py = Path(PY)
        if venv_py.exists():
            self.log("venv 已存在，跳过。")
            return True
        self.log("创建虚拟环境 .venv ...")
        return self.run([sys.executable, "-m", "venv", ".venv"])

    def _has_pip(self) -> bool:
        rc = subprocess.run([str(PY), "-m", "pip", "--version"],
                            capture_output=True, text=True).returncode
        return rc == 0

    def step_pip_base(self) -> bool:
        self.run([str(PY), "-m", "pip", "install", "--upgrade", "pip"], warn_only=True)
        return self.run([str(PY), "-m", "pip", "install", "-r", "requirements.txt"])

    def step_download_server(self) -> bool:
        self.log("下载 llama-server.exe · 预编译推理服务（GitHub Releases）…")
        script = APP_DIR / "scripts" / "download_server.py"
        if not script.exists():
            self.log(f"未找到脚本：{script}")
            self.log("⚠ 推理服务将不可用")
            return True  # 允许继续

        ok = self.run([str(PY), str(script)])
        if not ok:
            self.log("⚠ llama-server 下载失败，启动时将自动重试")
        return ok

    def step_pip_paddle(self) -> bool:
        self.run([str(PY), "-m", "pip", "install", "paddlepaddle",
                  "-i", "https://www.paddlepaddle.org.cn/packages/stable/cpu/"], warn_only=True)
        self.run([str(PY), "-m", "pip", "install", "paddleocr",
                  "-i", "https://www.paddlepaddle.org.cn/packages/stable/cpu/"], warn_only=True)
        return True

    def step_download_model(self) -> bool:
        tier = self.tier_var.get()
        model_path = APP_DIR / "data" / "models" / MODEL_FILES[tier]
        # 检查是否是有效的 GGUF 文件（魔数校验）
        if model_path.exists():
            try:
                with model_path.open("rb") as f:
                    if f.read(4) == b"GGUF":
                        self.log(f"模型（{tier}）已存在，跳过下载。")
                        self._write_model_tier(tier)
                        return True
                self.log(f"模型文件无效（非 GGUF 或已损坏），重新下载：{model_path.name}")
                model_path.unlink()
            except OSError:
                pass
        self.log(f"开始下载本地模型（{tier}，约 2GB，请耐心等待）...")
        ok = self.run([str(PY), str(APP_DIR / "scripts" / "download_model.py"), "--tier", tier])
        if ok:
            self._write_model_tier(tier)
        return ok

    @staticmethod
    def _write_model_tier(tier: str) -> None:
        """把所选档位写入 .env（CA_MODEL_TIER），让应用在首次启动时加载对应模型。"""
        env = APP_DIR / ".env"
        lines = []
        if env.exists():
            lines = env.read_text(encoding="utf-8").splitlines()
        lines = [ln for ln in lines if not ln.strip().startswith("CA_MODEL_TIER")]
        lines.append(f"CA_MODEL_TIER={tier}")
        env.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def step_warm_embed(self) -> bool:
        self.run([str(PY), "scripts/warm_embed.py"], warn_only=True)
        return True

    # ---- 控制 ----
    def on_start(self):
        if self.running:
            return
        self.rb3.config(state="disabled")
        self.rb7.config(state="disabled")
        self.running = True
        self.set_running(True)
        self.set_launch_enabled(False)
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        ok_all = True
        for idx, (_, method) in enumerate(STEPS):
            if self.cancelled:
                ok_all = False
                break
            self.set_step(idx, "running")
            self.bar.start(15)
            ok = getattr(self, method)()
            self.bar.stop()
            self.set_step(idx, "done" if ok else "error")
            if not ok:
                ok_all = False
                self.log("安装未完全成功，请查看上方日志。")
                break
        if ok_all and not self.cancelled:
            self.log("安装完成 ✓  可点击「启动应用」。")
        self.set_running(False)
        self.running = False
        self.set_launch_enabled(ok_all and not self.cancelled)

    def on_cancel(self):
        if self.running:
            self.cancelled = True
            if self.proc is not None and self.proc.poll() is None:
                try:
                    self.proc.terminate()
                except Exception:
                    pass
            self.root.after(1500, self.root.destroy)
        else:
            self.root.destroy()

    def on_launch(self):
        try:
            pyw = PYW or (Path(PY).parent / "pythonw.exe")
            detached = getattr(subprocess, "DETACHED_PROCESS", 0)
            subprocess.Popen([str(pyw), "-m", "backend.main"],
                             cwd=str(APP_DIR), creationflags=detached)
            time.sleep(2)
            webbrowser.open("http://127.0.0.1:8800")
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("启动失败", str(e))
            return
        self.root.destroy()


def main():
    root = tk.Tk()
    Installer(root)
    root.mainloop()


if __name__ == "__main__":
    main()
