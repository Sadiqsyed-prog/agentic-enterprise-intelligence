<#
.SYNOPSIS
    Safely reset local SQLite demo databases and uploaded runtime files without touching code or git.
.PARAMETER ConfirmReset
    Explicit confirmation switch required before removing local runtime DBs and uploads.
#>
param(
    [switch]$ConfirmReset
)

$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$DataDir = Join-Path $RepoRoot "01_source\backend\data"
$UploadDir = Join-Path $RepoRoot "01_source\backend\storage\uploads"

if (-not $ConfirmReset) {
    Write-Host "DRY RUN — No files were deleted." -ForegroundColor Yellow
    Write-Host "This script resets only local development runtime files:"
    Write-Host "  - $DataDir\*.db"
    Write-Host "  - $UploadDir\*"
    Write-Host "Re-run with -ConfirmReset to apply. Sample fixtures in _reference/sample_data/ are never modified."
    exit 0
}

if (Test-Path $DataDir) {
    Get-ChildItem -Path $DataDir -Filter "*.db" -File | Remove-Item -Force
    Write-Host "Removed local SQLite databases in $DataDir."
}

if (Test-Path $UploadDir) {
    Get-ChildItem -Path $UploadDir -File | Remove-Item -Force
    Write-Host "Removed runtime uploaded files in $UploadDir."
}

Write-Host "Reset complete. Next backend startup will cleanly re-seed demo accounts, analytics, and sample docs." -ForegroundColor Green
