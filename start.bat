@echo off
title Shop Billing & Inventory System Launcher

echo ===================================================
echo     Starting Shop Billing & Inventory System...
echo ===================================================

:: Start Django Backend in a new window
echo Starting Backend Server (http://127.0.0.1:8000)...
start "Django Backend Server" cmd /k "cd /d %~dp0backend && .venv\Scripts\activate && python manage.py runserver"

:: Start Frontend Vite Server in a new window
echo Starting Frontend Development Server (http://localhost:5173)...
start "Frontend Vite Server" cmd /k "cd /d %~dp0frontend && npm run dev"

:: Wait 3 seconds for servers to initialize
timeout /t 3 /nobreak >nul

:: Open browser
echo Opening Application in Browser...
start http://localhost:5173

echo.
echo Both servers are running! Do not close the command prompt windows while using the app.
pause
