@echo off
setlocal enabledelayedexpansion
title OBX25 Autonomous Trader (100k Start Portfolio)
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8:replace"

REM ============================================================================
REM  OBX25 START PORTFOLIO (100,000 NOK) - AUTONOMOUS LAUNCHER
REM  Supports:
REM    run_obx_trader_100k.bat                     -> Runs 2026-11-30 (interactive)
REM    run_obx_trader_100k.bat auto --no-pause     -> Resolves today's ISO date (Task Scheduler)
REM    run_obx_trader_100k.bat 2026-12-01          -> Runs explicit YYYY-MM-DD date
REM ============================================================================

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
cd /d "%PROJECT_DIR%"

if not exist "%PROJECT_DIR%\logs" mkdir "%PROJECT_DIR%\logs"
if not exist "%PROJECT_DIR%\07_backtest\100k_sleeve" mkdir "%PROJECT_DIR%\07_backtest\100k_sleeve"

for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set "LOG_DATE=%%I"
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "TODAY_ISO=%%I"
set "LOG_FILE=%PROJECT_DIR%\logs\trader_100k_%LOG_DATE%.log"

set "PYTHON_EXE=python"
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%PROJECT_DIR%\venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\venv\Scripts\python.exe"
if exist "%PROJECT_DIR%\.venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYTHON_EXE=C:\venvs\obx25\Scripts\python.exe"

set "TRADE_DATE=2026-11-30"
if not "%~1"=="" if /i not "%~1"=="--no-pause" set "TRADE_DATE=%~1"
if /i "%TRADE_DATE%"=="auto" (
    set "TRADE_DATE=%TODAY_ISO%"
    if "%TODAY_ISO%" LSS "2026-11-30" set "TRADE_DATE=2026-11-30"
)

echo ============================================================================
echo  OBX25 AUTONOMOUS TRADER - START PORTFOLIO 100,000 NOK
echo  Trade Date: %TRADE_DATE% ^| FMSB (2026) AI in Trading Governance
echo  Runtime:    %PYTHON_EXE%
echo  Log File:   %LOG_FILE%
echo ============================================================================
echo.

echo [%DATE% %TIME%] Starting OBX25 100k Trader for %TRADE_DATE% >> "%LOG_FILE%"
"%PYTHON_EXE%" "%PROJECT_DIR%\scripts\obx_autonomous_trader_100k.py" "%TRADE_DATE%" --capital 100000 --db "%PROJECT_DIR%\obx_spillovers.duckdb" --excel "%PROJECT_DIR%\07_backtest\obx_portfolio_reconciliation_100k.xlsx" --csv-dir "%PROJECT_DIR%\07_backtest\100k_sleeve" --reports-dir "%PROJECT_DIR%\07_backtest\reports"
set "EXIT_CODE=!ERRORLEVEL!"
echo [%DATE% %TIME%] Finished OBX25 100k Trader (Exit code: !EXIT_CODE!) >> "%LOG_FILE%"

echo.
echo ============================================================================
if !EXIT_CODE! EQU 0 echo  [OK] Run completed - Excel: 07_backtest\obx_portfolio_reconciliation_100k.xlsx
if !EXIT_CODE! NEQ 0 echo  [ERROR] Run failed with exit code !EXIT_CODE!.
echo ============================================================================
if /i "%~1" NEQ "--no-pause" if /i "%~2" NEQ "--no-pause" pause
exit /b !EXIT_CODE!
