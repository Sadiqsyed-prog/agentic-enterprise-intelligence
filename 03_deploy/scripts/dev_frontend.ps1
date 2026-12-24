<#
.SYNOPSIS
    Start the React + Vite frontend development server on http://localhost:5173.
#>
$ErrorActionPreference = "Stop"
$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..\..")
$FrontendDir = Join-Path $RepoRoot "01_source\frontend"

Set-Location $FrontendDir
Write-Host "Starting Vite frontend at http://localhost:5173..." -ForegroundColor Cyan
npm run dev
