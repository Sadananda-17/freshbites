Write-Host "Starting Fresh Bites Gaming Zone..." -ForegroundColor Yellow

# 1. Start PostgreSQL if not already listening on 5433
$pgRunning = Test-NetConnection -ComputerName localhost -Port 5433 -InformationLevel Quiet
if (-not $pgRunning) {
    & "$PSScriptRoot\start-db.ps1"
    Start-Sleep -Seconds 2
}

# 2. Launch Django backend in a new PowerShell window
$backendDir = Join-Path $PSScriptRoot "..\backend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$backendDir'; .\.venv\Scripts\python.exe manage.py runserver 0.0.0.0:8000"

# 3. Launch Vite frontend in a new PowerShell window
$frontendDir = Join-Path $PSScriptRoot "..\frontend"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$frontendDir'; npm run dev -- --host"

Write-Host "Backend:  http://localhost:8000/api/health/" -ForegroundColor Green
Write-Host "Frontend: http://localhost:5173/" -ForegroundColor Green
Write-Host "Admin:    http://localhost:5173/admin/login" -ForegroundColor Cyan

