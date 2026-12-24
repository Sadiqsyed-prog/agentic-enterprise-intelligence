<#
.SYNOPSIS
    Idempotent Windows 11 PowerShell setup script for Agentic Enterprise Intelligence System.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $RepoRoot

Write-Host "[1/5] Checking .env..." -ForegroundColor Cyan
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example (synthetic demo defaults)."
} else {
    Write-Host ".env already exists; leaving untouched."
}

Write-Host "[2/5] Setting up Python 3.12 backend virtual environment..." -ForegroundColor Cyan
$VenvPython = Join-Path $RepoRoot "01_source\backend\.venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    uv venv "01_source\backend\.venv" --python 3.12
}
uv pip install --python $VenvPython -r "01_source\backend\requirements.txt"

Write-Host "[3/5] Generating binary sample fixtures (.pdf, .docx, .xlsx)..." -ForegroundColor Cyan
& $VenvPython "03_deploy\scripts\generate_sample_binaries.py"

Write-Host "[4/5] Installing React + TypeScript frontend dependencies..." -ForegroundColor Cyan
Push-Location "01_source\frontend"
try {
    npm install
} finally {
    Pop-Location
}

Write-Host "[5/5] Setup complete!" -ForegroundColor Green
Write-Host "Next: run .\03_deploy\scripts\dev_backend.ps1 in Terminal 1 and .\03_deploy\scripts\dev_frontend.ps1 in Terminal 2."
