<#
.SYNOPSIS
    Run all backend and frontend lint, type-check, unit/integration tests, and evaluation checks.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $RepoRoot

$BackendVenv = Join-Path $RepoRoot "01_source\backend\.venv\Scripts"
$PyExe = Join-Path $BackendVenv "python.exe"
$RuffExe = Join-Path $BackendVenv "ruff.exe"
$MypyExe = Join-Path $BackendVenv "mypy.exe"

Write-Host "[1/6] Backend lint (ruff)..." -ForegroundColor Cyan
& $RuffExe check --config "01_source\backend\pyproject.toml" "01_source\backend\app" "02_tests\backend" "02_tests\evaluation"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/6] Backend type check (mypy)..." -ForegroundColor Cyan
& $MypyExe --config-file "01_source\backend\pyproject.toml" "01_source\backend\app"
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/6] Backend unit & integration tests (pytest)..." -ForegroundColor Cyan
& $PyExe -m pytest -c "01_source\backend\pyproject.toml" "02_tests\backend" -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[4/6] Isolated RAG & SQL evaluation benchmark..." -ForegroundColor Cyan
& $PyExe "02_tests\evaluation\run_eval.py" --isolated
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[5/6] Frontend type check, production build & ESLint..." -ForegroundColor Cyan
Push-Location "01_source\frontend"
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    npm run lint
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    Write-Host "[6/6] Frontend Vitest suite..." -ForegroundColor Cyan
    npm test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

Write-Host "All backend, evaluation, and frontend checks passed!" -ForegroundColor Green
