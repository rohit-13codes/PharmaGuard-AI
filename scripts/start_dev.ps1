param(
    [string]$DbUrl = "sqlite:///./pharmaguard_dev.db",
    [int]$BackendPort = 8010,
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

Write-Host "Running Alembic migrations against $DbUrl..."
$env:DATABASE_URL = $DbUrl
Push-Location (Join-Path $RepoRoot "database")
try {
    & (Join-Path $RepoRoot "backend\.venv\Scripts\python.exe") -m alembic upgrade head
} finally {
    Pop-Location
}

Write-Host "Seeding default RBAC roles..."
& (Join-Path $RepoRoot "backend\.venv\Scripts\python.exe") (Join-Path $RepoRoot "backend\app\cli.py") --db-url $DbUrl seed-roles

Write-Host "Starting FastAPI backend on http://127.0.0.1:$BackendPort ..."
$backendProc = Start-Process -FilePath (Join-Path $RepoRoot "backend\.venv\Scripts\python.exe") `
    -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "$BackendPort" `
    -WorkingDirectory (Join-Path $RepoRoot "backend") `
    -PassThru

Write-Host "Starting Vite frontend on http://127.0.0.1:$FrontendPort ..."
$env:VITE_API_TARGET = "http://127.0.0.1:$BackendPort"
$frontendProc = Start-Process -FilePath "npm.cmd" `
    -ArgumentList "run", "dev", "--", "--host", "127.0.0.1", "--port", "$FrontendPort" `
    -WorkingDirectory (Join-Path $RepoRoot "frontend") `
    -PassThru

Write-Host "Backend PID: $($backendProc.Id) | Frontend PID: $($frontendProc.Id)"
Write-Host "Press Ctrl+C to stop this script; close spawned server windows when finished."
