@echo off
title Sudoku Mastery - Local Static Server
cd /d "%~dp0"

if not exist "public\js\config.js" copy "public\js\config.example.js" "public\js\config.js" >nul

echo Starting Sudoku Mastery on http://127.0.0.1:5000 ...
echo Keep this window open while playing. Close it (or press Ctrl+C) to stop the server.
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000"
".\venv\Scripts\python.exe" -m http.server 5000 --bind 127.0.0.1 --directory public

if errorlevel 1 (
    echo.
    echo Server exited with an error.
    pause
)
