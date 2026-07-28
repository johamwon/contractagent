@echo off
chcp 65001 >nul
cd /d %~dp0
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8

REM 环境缺失则自动安装（含模型下载），实现真正的一键使用
if not exist ".venv\Scripts\python.exe" (
    echo [首次运行] 未检测到环境，开始自动安装（含模型下载，可能需要几分钟）...
    powershell -ExecutionPolicy Bypass -File "%~dp0install.ps1"
    if not exist ".venv\Scripts\python.exe" (
        echo [错误] 安装未完成，请查看上方报错或手动运行 install.bat。
        pause
        exit /b 1
    )
)

REM 模型缺失则自动下载（默认 3B，可在 settings 里切 7B 后手动下载）
if not exist "data\models\qwen2.5-3b-instruct-q4_k_m.gguf" (
    if not exist "data\models\qwen2.5-7b-instruct-q4_k_m.gguf" (
        echo [提示] 本地模型未下载，正在自动下载（默认 3B）...
        ".venv\Scripts\python.exe" scripts\download_model.py --tier 3b
    )
)

echo 正在启动 合同管理 Agent ...
echo 浏览器访问: http://127.0.0.1:8800
start "" http://127.0.0.1:8800
".venv\Scripts\python.exe" -m backend.main
pause
