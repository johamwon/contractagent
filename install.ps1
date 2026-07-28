< ############################################################################
#  合同管理 Agent —— 一键安装（Windows / 纯 CPU / 完全本地）
#
#  做了什么：
#    1) 检查 Python 3.10+
#    2) 创建独立虚拟环境 .venv
#    3) 安装 Python 依赖（含 llama.cpp CPU 轮子、PaddleOCR CPU）
#    4) 下载本地 LLM 模型（GGUF，约 2GB）到 data\models
#    5) 预热中文向量模型（bge）到本地缓存 data\embed_cache
#
#  用法：
#    双击 install.bat，或：
#    powershell -ExecutionPolicy Bypass -File install.ps1 [3b|7b]
#    （默认 3b；机器内存充裕可传 7b）
############################################################################ >
param(
    [ValidateSet("3b", "7b")]
    [string]$Tier = "3b"
)

$ErrorActionPreference = "Stop"
$PSDefaultParameterValues['Out-File:Encoding'] = 'utf8'
$PSDefaultParameterValues['*:Encoding'] = 'utf8'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"
$env:HF_ENDPOINT = "https://hf-mirror.com"

function Write-Step($n, $msg) { Write-Host "`n===== [$n] $msg =====" -ForegroundColor Cyan }
function Warn($msg) { Write-Host "  ! $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "`n[x] $msg" -ForegroundColor Red; exit 1 }

Write-Host "================================================" -ForegroundColor Green
Write-Host "  合同管理 Agent 一键安装（模型下载到本地）" -ForegroundColor Green
Write-Host "  目标目录: $PSScriptRoot" -ForegroundColor Gray
Write-Host "  模型档位: $Tier" -ForegroundColor Gray
Write-Host "================================================" -ForegroundColor Green

# ---- [1] Python 检查 -----------------------------------------------------------------
Write-Step "1/5" "检查 Python 3.10+"
$py = $null
foreach ($cand in @("py -3.12", "py -3.11", "py -3.10", "py -3", "python")) {
    try {
        $ver = Invoke-Expression "$cand --version" 2>&1
        if ($ver -match "Python 3\.([0-9]+)") {
            if ([int]$Matches[1] -ge 10) { $py = $cand; break }
        }
    } catch { }
}
if (-not $py) {
    Fail "未检测到 Python 3.10+。`n请到 https://www.python.org/downloads/ 安装 Python 3.12，并务必勾选 "Add python.exe to PATH"，然后重新运行本安装程序。"
}
Write-Host "  已找到 Python：$py" -ForegroundColor Green

# ---- [2] 虚拟环境 --------------------------------------------------------------------
if (Test-Path ".\.venv\Scripts\python.exe") {
    Write-Step "2/5" "虚拟环境 .venv 已存在，跳过创建"
} else {
    Write-Step "2/5" "创建虚拟环境 .venv"
    Invoke-Expression "$py -m venv .venv"
    if (-not (Test-Path ".\.venv\Scripts\python.exe")) { Fail "创建虚拟环境失败，请检查磁盘空间或权限。" }
}
$venv = ".\.venv\Scripts\python.exe"

# ---- [3] 基础依赖 --------------------------------------------------------------------
Write-Step "3/5" "安装 Python 依赖（基础包，可能需要几分钟）"
& $venv -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail "升级 pip 失败。" }
& $venv -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { Fail "安装基础依赖失败，请检查网络后重试（可重新运行本安装程序）。" }
Write-Host "  基础依赖安装完成。" -ForegroundColor Green

# ---- [4] 本地推理引擎 + OCR（需要额外镜像）--------------------------------------------
Write-Step "4/5" "安装本地 LLM 推理引擎（llama-cpp-python / CPU）"
& $venv -m pip install --upgrade llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
if ($LASTEXITCODE -ne 0) { Warn "llama-cpp-python 安装失败；可在设置里改用『外部 llama-server』模式，或稍后手动安装。" }

Write-Host "  安装 OCR（PaddlePaddle / CPU）..." -ForegroundColor Gray
& $venv -m pip install paddlepaddle -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
& $venv -m pip install paddleocr -i https://www.paddlepaddle.org.cn/packages/stable/cpu/
if ($LASTEXITCODE -ne 0) { Warn "PaddleOCR 安装失败；扫描件 OCR 将不可用，但电子 PDF / Word 不受影响。" }

# ---- [5] 下载模型（本地）------------------------------------------------------------
Write-Step "5/5" "下载本地 LLM 模型（档位 $Tier）到 data\models"
& $venv scripts/download_model.py --tier $Tier
if ($LASTEXITCODE -ne 0) { Warn "模型下载失败；可在安装完成后手动运行：.\.venv\Scripts\python.exe scripts\download_model.py --tier $Tier" }

Write-Host "  预热中文向量模型（bge）..." -ForegroundColor Gray
& $venv scripts/warm_embed.py
if ($LASTEXITCODE -ne 0) { Warn "bge 向量模型预热失败；首次使用时会自动重试，或降级到多语言向量模型。" }

Write-Host "`n================================================" -ForegroundColor Green
Write-Host "  [完成] 安装结束！" -ForegroundColor Green
Write-Host "  双击 start.bat 启动，浏览器访问 http://127.0.0.1:8800" -ForegroundColor White
Write-Host "================================================" -ForegroundColor Green
