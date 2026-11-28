@echo off
setlocal
cd /d "%~dp0"

netstat -ano | findstr ":8080 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:8080"
    exit /b 0
)

echo ============================================================
echo  OBX25 Unified HTML Cockpit (http://127.0.0.1:8080)
echo ============================================================
python "control_server.py"
if errorlevel 1 (
    echo [ERROR] Failed to start cockpit server.
    pause
)
