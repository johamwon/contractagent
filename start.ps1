# 启动 合同管理 Agent（UTF-8 控制台）
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
Write-Host "启动 合同管理 Agent → http://127.0.0.1:8800" -ForegroundColor Cyan
Start-Process "http://127.0.0.1:8800"
& ".\.venv\Scripts\python.exe" -m backend.main
