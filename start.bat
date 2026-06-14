@echo off
chcp 65001 >nul
cd /d %~dp0
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
echo 正在启动 合同管理 Agent ...
echo 浏览器访问: http://127.0.0.1:8800
start "" http://127.0.0.1:8800
".venv\Scripts\python.exe" -m backend.main
pause
