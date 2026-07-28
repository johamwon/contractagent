@echo off
chcp 65001 >nul
cd /d %~dp0

:: 查找 Inno Setup 编译器 ISCC.exe
set ISCC=ISCC
where ISCC >nul 2>nul
if %errorlevel%==0 goto :build

set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if exist %ISCC% goto :build

set ISCC="C:\Program Files\Inno Setup 6\ISCC.exe"
if exist %ISCC% goto :build

echo [错误] 未找到 Inno Setup。请先安装：https://jrsoftware.org/isdl.php
echo        安装后也可直接双击 packaging\contractagent.iss 编译。
pause
exit /b 1

:build
%ISCC% "%~dp0contractagent.iss"
if %errorlevel%==0 (
  echo.
  echo [完成] 安装包已生成：packaging\out\ContractAgent-Setup.exe
) else (
  echo [失败] 编译出错，请检查上面的日志。
)
pause
