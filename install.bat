@echo off
chcp 65001 >nul
cd /d %~dp0
:: 一键安装（普通用户双击即用）。可传档位：install.bat 7b
powershell -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
pause
