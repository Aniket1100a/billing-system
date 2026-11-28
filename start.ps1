Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "    Starting Shop Billing & Inventory System...    " -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

# Start Backend
Write-Host "Starting Backend Server..." -ForegroundColor Yellow
Start-Process cmd.exe -ArgumentList "/k cd /d `"$PSScriptRoot\backend`" && .venv\Scripts\activate && python manage.py runserver"

# Start Frontend
Write-Host "Starting Frontend Server..." -ForegroundColor Yellow
Start-Process cmd.exe -ArgumentList "/k cd /d `"$PSScriptRoot\frontend`" && npm run dev"

# Wait and launch browser
Start-Sleep -Seconds 3
Start-Process "http://localhost:5173"

Write-Host "Servers running! Keep the terminal windows open." -ForegroundColor Green
