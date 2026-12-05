@echo off
title Sudoku Mastery - Flask Server
cd /d "%~dp0"

echo Starting Sudoku Mastery on http://127.0.0.1:5000 ...
echo Keep this window open while playing. Close it (or press Ctrl+C) to stop the server.
echo.

start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:5000"
".\venv\Scripts\python.exe" -c "from app import app; app.run(host='127.0.0.1', port=5000, debug=False)"

if errorlevel 1 (
    echo.
    echo Server exited with an error.
    pause
)
