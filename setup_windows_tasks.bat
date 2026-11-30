@echo off
setlocal enabledelayedexpansion

REM ==============================================================================
REM SETUP SCRIPT: Registers OBX25 Scheduled Tasks in Windows 11 Task Scheduler
REM Invokes scripts\setup_task_scheduler.ps1 to register both run_daily_pipeline.bat
REM and run_obx_trader_100k.bat under /rl LIMITED (interactive user context) so
REM Google Drive (G:\) and user Python packages remain accessible without UAC isolation.
REM ==============================================================================

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "PS_SETUP=%PROJECT_DIR%\scripts\setup_task_scheduler.ps1"

if not exist "%PS_SETUP%" (
    echo [ERROR] Missing setup script: "%PS_SETUP%"
    exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -File "%PS_SETUP%" -Mode Unified
set "EXIT_CODE=!ERRORLEVEL!"

if !EXIT_CODE! NEQ 0 (
    echo [ERROR] Task Scheduler setup failed with exit code !EXIT_CODE!.
    exit /b !EXIT_CODE!
)

echo ==============================================================================
echo  INSTALLATION COMPLETE - UNIFIED OBX25 SCHEDULED TASKS ACTIVE (08:35 and 16:26)
echo ==============================================================================
if /i "%~1" NEQ "--no-pause" pause
exit /b 0
