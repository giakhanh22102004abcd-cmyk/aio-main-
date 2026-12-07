<#
.SYNOPSIS
    Chạy tại máy đúng những kiểm tra mà CI chạy: ruff, pytest kèm độ phủ và (với -Ui)
    kiểm tra giao diện trên Chrome thật.

.DESCRIPTION
    Dùng Python trong .venv của dự án nếu có (tạo bằng scripts/start.ps1), nếu
    không thì dùng python trên PATH. Cần các thư viện trong requirements-dev.txt.
    Script dừng ở kiểm tra đầu tiên thất bại.

.PARAMETER Ui
    Chạy thêm scripts/ui_check.mjs: mở ứng dụng ở một cổng riêng (dữ liệu tạm trong
    thư mục TEMP) và đo giao diện trên Chrome headless. Cần Node 22+ và Google Chrome.

.EXAMPLE
    ./scripts/check.ps1

.EXAMPLE
    ./scripts/check.ps1 -Ui
#>
param([switch]$Ui)
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$Python = Join-Path $ProjectRoot ".venv/Scripts/python.exe"
if (-not (Test-Path $Python)) { $Python = "python" }

# .venv do scripts/start.ps1 tạo chỉ có thư viện để chạy ứng dụng. Thiếu công cụ
# kiểm tra thì dừng ngay với lệnh cài cần chạy, thay vì một lỗi khó hiểu ở bước đầu.
# Phép thử chỉ dùng mã thoát, không cần 2>$null: với $ErrorActionPreference = "Stop",
# Windows PowerShell 5.1 biến stderr bị chuyển hướng của lệnh ngoài thành lỗi dừng script.
& $Python -c "import importlib.util as u, sys; sys.exit(0 if all(u.find_spec(m) for m in ('ruff', 'pytest', 'pytest_cov')) else 1)"
if ($LASTEXITCODE -ne 0) { throw "Thiếu ruff/pytest/pytest-cov trong '$Python'. Hãy chạy: & '$Python' -m pip install -r requirements-dev.txt" }

function Invoke-Step([string]$Title, [string[]]$Arguments) {
    Write-Host "== $Title" -ForegroundColor Cyan
    & $Python @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Title thất bại." }
}

Invoke-Step "ruff: quy tắc" @("-m", "ruff", "check", ".")
Invoke-Step "ruff: định dạng" @("-m", "ruff", "format", "--check", ".")
Invoke-Step "pytest + độ phủ" @("-m", "pytest", "--cov=ai_notebook")

if ($Ui) {
    Write-Host "== giao diện trên Chrome" -ForegroundColor Cyan
    $Port = 8599
    $Runtime = Join-Path ([System.IO.Path]::GetTempPath()) "khanh-notebook-ui-check"
    $env:AI_NOTEBOOK_RUNTIME_DIR = $Runtime
    $Server = Start-Process -FilePath $Python -PassThru -WindowStyle Hidden -ArgumentList @(
        "-m", "streamlit", "run", "app.py", "--server.headless", "true", "--server.port", "$Port")
    try {
        $Ready = $false
        foreach ($Attempt in 1..30) {
            try { Invoke-WebRequest "http://localhost:$Port/_stcore/health" -UseBasicParsing | Out-Null; $Ready = $true; break }
            catch { Start-Sleep -Seconds 1 }
        }
        if (-not $Ready) { throw "Ứng dụng không khởi động được ở cổng $Port." }
        node scripts/ui_check.mjs "http://localhost:$Port"
        if ($LASTEXITCODE -ne 0) { throw "Kiểm tra giao diện thất bại." }
    }
    finally {
        Stop-Process -Id $Server.Id -Force -ErrorAction SilentlyContinue
        Remove-Item Env:AI_NOTEBOOK_RUNTIME_DIR
        Remove-Item $Runtime -Recurse -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "Mọi kiểm tra đều đạt." -ForegroundColor Green
