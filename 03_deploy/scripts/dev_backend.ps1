<#
.SYNOPSIS
    Start the FastAPI backend server on http://127.0.0.1:8000 (auto-seeds SQLite demo DB if configured).
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$BackendDir = Join-Path $RepoRoot "01_source\backend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    throw "Backend virtual environment not found. Run .\03_deploy\scripts\setup.ps1 first."
}

Set-Location $BackendDir
Write-Host "Starting FastAPI backend at http://127.0.0.1:8000 (OpenAPI docs at /docs)..." -ForegroundColor Cyan
& $VenvPython -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
