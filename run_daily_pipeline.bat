@echo off
setlocal enabledelayedexpansion

:: ==============================================================================
:: OBX25 QUANT & AGENTIC TRADING - DAILY WORKFLOW SCHEDULER
:: Supports: morning (08:35 CET), eod (16:26 CET), full, or auto (default)
:: Uses label-based dispatch (:MODE_*) to avoid cmd.exe parenthesis block bugs.
:: ==============================================================================

title OBX25 Daily Automated Trading Pipeline

:: 1. Resolve paths dynamically relative to script root (%~dp0)
set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "KB_DIR=%PROJECT_DIR%\finance_knowledge_bank"
set "BACKTEST_DIR=%PROJECT_DIR%\07_backtest"
set "LOGS_DIR=%PROJECT_DIR%\logs"
set "EXCEL_FILE=%BACKTEST_DIR%\obx_portfolio_reconciliation.xlsx"
set "DUCKDB_FILE=%PROJECT_DIR%\obx_spillovers.duckdb"

if not exist "%PROJECT_DIR%" (
    echo [ERROR] Finner ikke prosjektmappen: "%PROJECT_DIR%"
    exit /b 1
)

cd /d "%PROJECT_DIR%"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"

:: 2. Generate ISO date/time tags via PowerShell (wmic-free for Windows 11 24H2+)
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set "LOG_DATE=%%I"
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "TODAY=%%I"
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format HH"') do set "CURR_HOUR=%%I"
set "LOG_FILE=%LOGS_DIR%\trading_pipeline_%LOG_DATE%.log"

echo ============================================================================== >> "%LOG_FILE%"
echo [%DATE% %TIME%] OBX25 PIPELINE STARTED (Arg: %~1) >> "%LOG_FILE%"
echo ============================================================================== >> "%LOG_FILE%"

echo ==============================================================================
echo  OBX25 AUTOMATED DAILY TRADING PIPELINE
echo  Prosjektmappe: %PROJECT_DIR%
echo  Handelsdato:   %TODAY%
echo  Loggfil:       %LOG_FILE%
echo ==============================================================================

:: 3. Resolve Python interpreter (venv -> .venv -> C:\venvs\obx25 -> AppData Python -> PATH)
set "PYTHON_EXE=python"
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%PROJECT_DIR%\venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\venv\Scripts\python.exe"
if exist "%PROJECT_DIR%\.venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYTHON_EXE=C:\venvs\obx25\Scripts\python.exe"
echo [INFO] Python-runtime: %PYTHON_EXE%
echo [INFO] Python-runtime: %PYTHON_EXE% >> "%LOG_FILE%"

:: 4. Resolve execution mode (morning | eod | full | auto)
set "MODE=%~1"
if "%MODE%"=="" set "MODE=auto"

if /i "%MODE%"=="auto" (
    if 1%CURR_HOUR% LSS 112 set "MODE=morning"
    if 1%CURR_HOUR% GEQ 112 set "MODE=eod"
)

set "PIPE_STATUS=0"
echo [INFO] Utforer workflow-steg for modus: [%MODE%]
echo [INFO] Utforer workflow-steg for modus: [%MODE%] >> "%LOG_FILE%"

if /i "%MODE%"=="morning" goto :MODE_MORNING
if /i "%MODE%"=="eod" goto :MODE_EOD
if /i "%MODE%"=="full" goto :MODE_FULL

echo [ERROR] Ukjent modus: "%MODE%". Bruk: morning, eod, full, eller auto.
set "PIPE_STATUS=2"
goto :FINISH

:: ==============================================================================
:: MORGEN (08:35 CET): Data Refresh, 7-Agent Pre-Open CIO & AtTheOpening Collar
:: ==============================================================================
:MODE_MORNING
echo [STEG 1/3] Oppdaterer overnattingsdata og feature-matrise...
"%PYTHON_EXE%" "update_pipeline.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 (
    echo [WARN] update_pipeline.py returnerte kode !ERRORLEVEL!. Fortsetter med eksisterende features... >> "%LOG_FILE%"
)

echo [STEG 2/3] Kjorer 7-Agent Pre-Open CIO Orchestrator...
"%PYTHON_EXE%" "agents\orchestrator.py" "%PROJECT_DIR%" --execute-preopen >> "%LOG_FILE%" 2>&1

echo [STEG 3/3] Kjorer Auksjonsplanlegger, 3.0x Friksjonsvakt og AtTheOpening Ordreblotter...
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
set "PIPE_STATUS=!ERRORLEVEL!"

if !PIPE_STATUS! EQU 0 echo [OK] Morgenens pre-open analyse og AtTheOpening ordreblotter er fullfort!
if !PIPE_STATUS! NEQ 0 echo [ERROR] daily_scheduler_and_pnl_reconciler.py feilet med kode !PIPE_STATUS!
goto :FINISH

:: ==============================================================================
:: ETTERMIDDAG / EOD (16:26 CET): P&L Reconcile, Fritaksmetoden Skatt & RAG Sync
:: ==============================================================================
:MODE_EOD
echo [STEG 1/3] Utforer Post-Close EOD Avstemming, rullende NAV og Excel/CSV-sync...
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
set "PIPE_STATUS=!ERRORLEVEL!"

echo [STEG 2/3] Kjorer Fritaksmetoden skattereskontro og KS/DM modell-driftskontroll...
"%PYTHON_EXE%" "scripts\post_close_accounting.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1

echo [STEG 3/3] Synkroniserer Dual-Vault RAG Kunnskapsbank...
"%PYTHON_EXE%" "finance_knowledge_bank\scripts\update_vectordb.py" --all >> "%LOG_FILE%" 2>&1

if !PIPE_STATUS! EQU 0 echo [OK] EOD P^&L avstemming, skattereskontro, Excel-ark og vektordatabase er oppdatert!
if !PIPE_STATUS! NEQ 0 echo [ERROR] EOD avstemming feilet med kode !PIPE_STATUS!
goto :FINISH

:: ==============================================================================
:: FULL MODUS (Komplett ende-til-ende simulering / test)
:: ==============================================================================
:MODE_FULL
echo [INFO] Kjorer komplett 24-timers ende-til-ende syklus...
"%PYTHON_EXE%" "agents\orchestrator.py" "%PROJECT_DIR%" --execute-preopen >> "%LOG_FILE%" 2>&1
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
set "PIPE_STATUS=!ERRORLEVEL!"
"%PYTHON_EXE%" "scripts\post_close_accounting.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1
"%PYTHON_EXE%" "finance_knowledge_bank\scripts\update_vectordb.py" --all >> "%LOG_FILE%" 2>&1
goto :FINISH

:FINISH
echo ============================================================================== >> "%LOG_FILE%"
echo [%DATE% %TIME%] OBX25 PIPELINE FINISHED (Exit code: !PIPE_STATUS!) >> "%LOG_FILE%"
echo ============================================================================== >> "%LOG_FILE%"

echo ==============================================================================
echo [FERDIG] Kjoring fullfort kl. %TIME% (Kode: !PIPE_STATUS!).
echo Se detaljer i loggfil: "%LOG_FILE%"
echo ==============================================================================

exit /b !PIPE_STATUS!
