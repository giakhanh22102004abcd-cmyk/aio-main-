<#
.SYNOPSIS
    Cài đặt (nếu cần) và chạy Khánh AI Notebook.

.DESCRIPTION
    Tạo môi trường ảo .venv trong thư mục dự án ở lần chạy đầu, cài các thư viện
    trong requirements.txt, rồi mở ứng dụng. Script không xoá hay ghi đè tệp nào
    của dự án, và chạy lại bao nhiêu lần cũng an toàn.

.PARAMETER Port
    Cổng của máy chủ Streamlit (mặc định 8501).

.EXAMPLE
    .\scripts\start.ps1
    .\scripts\start.ps1 -Port 8600
#>
param(
    [int]$Port = 8501
)

$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Tạo môi trường ảo .venv ..." -ForegroundColor Cyan
    python -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Không tạo được môi trường ảo. Hãy kiểm tra Python 3.10+ đã được cài." }
}

Write-Host "Cài đặt thư viện ..." -ForegroundColor Cyan
& $VenvPython -m pip install --quiet --upgrade pip
& $VenvPython -m pip install --quiet -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Cài đặt thư viện thất bại." }

Write-Host "Mở ứng dụng tại http://localhost:$Port" -ForegroundColor Green
& $VenvPython -m streamlit run app.py --server.port $Port
