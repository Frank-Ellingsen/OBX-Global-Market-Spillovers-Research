@echo off
setlocal
cd /d "%~dp0"

set "PYEXE=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYEXE=C:\venvs\obx25\Scripts\python.exe"

netstat -ano | findstr ":8080 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    start "" "http://127.0.0.1:8080"
    exit /b 0
)

echo ============================================================
echo  OBX25 Unified HTML Cockpit (http://127.0.0.1:8080)
echo  Runtime: %PYEXE%
echo ============================================================
"%PYEXE%" "control_server.py"
if errorlevel 1 pause
