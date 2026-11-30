@echo off
setlocal enabledelayedexpansion
title OBX25 One-Go Master Launcher (Pipeline + Cockpit + PMS)

REM ============================================================================
REM  OBX25 ONE-GO MASTER LAUNCHER
REM  1. Runs unified daily pipeline (auto | morning | eod | full)
REM  2. Starts Unified Cockpit HTTP Server (:8080) if not already listening
REM  3. Opens Quantitative PMS (/pms) and Autonomous Trading PMS (/autonomous)
REM ============================================================================

set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8:replace"
set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
cd /d "%PROJECT_DIR%"

set "PIPE_MODE=auto"
if not "%~1"=="" if /i not "%~1"=="--no-browser" if /i not "%~1"=="--no-pause" set "PIPE_MODE=%~1"

echo ============================================================================
echo  OBX25 ONE-GO MASTER LAUNCHER (Mode: %PIPE_MODE%)
echo ============================================================================

call "%PROJECT_DIR%\run_daily_pipeline.bat" %PIPE_MODE%
set "PIPE_RC=!ERRORLEVEL!"

set "PYTHON_EXE=python"
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%PROJECT_DIR%\venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\venv\Scripts\python.exe"
if exist "%PROJECT_DIR%\.venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYTHON_EXE=C:\venvs\obx25\Scripts\python.exe"

netstat -ano | findstr ":8080 " | findstr "LISTENING" >nul
if errorlevel 1 (
    echo [INFO] Starting OBX25 Unified Cockpit Server on http://127.0.0.1:8080 ...
    start "OBX25 Cockpit Server (:8080)" /min "%PYTHON_EXE%" "%PROJECT_DIR%\control_server.py" --no-browser
    timeout /t 2 /nobreak >nul
) else (
    echo [INFO] Cockpit Server already listening on http://127.0.0.1:8080
)

if /i "%~1" NEQ "--no-browser" if /i "%~2" NEQ "--no-browser" (
    start "" "http://127.0.0.1:8080/pms"
    start "" "http://127.0.0.1:8080/autonomous"
)

echo ============================================================================
echo  [OK] One-Go complete (Pipeline exit code: !PIPE_RC!)
echo  Cockpit:    http://127.0.0.1:8080
echo  Quant PMS:  http://127.0.0.1:8080/pms
echo  Autonomous: http://127.0.0.1:8080/autonomous
echo ============================================================================
if /i "%~1" NEQ "--no-pause" if /i "%~2" NEQ "--no-pause" if /i "%~3" NEQ "--no-pause" pause
exit /b !PIPE_RC!
