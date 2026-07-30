# 启动 合同管理 Agent（UTF-8 控制台）
# 环境缺失时自动安装，模型缺失时自动下载。
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
    Write-Host "[首次运行] 未检测到环境，开始自动安装（含模型下载，可能需要几分钟）..." -ForegroundColor Yellow
    & powershell -ExecutionPolicy Bypass -File "$PSScriptRoot\install.ps1"
    if (-not (Test-Path ".\.venv\Scripts\python.exe")) {
        Write-Host "[错误] 安装未完成，请查看上方报错或手动运行 install.bat。" -ForegroundColor Red
        exit 1
    }
}

if (-not (Test-Path "data\models\qwen2.5-3b-instruct-q4_k_m.gguf")) {
    Write-Host "[提示] 本地模型未下载，正在自动下载（默认 3B）..." -ForegroundColor Yellow
    & ".\.venv\Scripts\python.exe" scripts/download_model.py --tier 3b
}

Write-Host "启动 合同管理 Agent → http://127.0.0.1:8800" -ForegroundColor Cyan
Start-Process "http://127.0.0.1:8800"
& ".\.venv\Scripts\python.exe" -m backend.main
