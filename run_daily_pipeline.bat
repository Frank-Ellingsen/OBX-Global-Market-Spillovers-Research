@echo off
setlocal enabledelayedexpansion

REM ==============================================================================
REM OBX25 QUANT & AGENTIC TRADING - UNIFIED ONE-GO DAILY PIPELINE
REM Supports: morning (08:35 CET), eod (16:26 CET), full, or auto (default)
REM Runs BOTH the 1M Institutional Pipeline and the 100k Autonomous Desk
REM sequentially in one go (zero concurrent DuckDB lock contention).
REM ==============================================================================

title OBX25 Unified One-Go Daily Pipeline
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8:replace"

set "PROJECT_DIR=%~dp0"
if "%PROJECT_DIR:~-1%"=="\" set "PROJECT_DIR=%PROJECT_DIR:~0,-1%"
set "BACKTEST_DIR=%PROJECT_DIR%\07_backtest"
set "SLEEVE_100K_DIR=%BACKTEST_DIR%\100k_sleeve"
set "REPORTS_DIR=%BACKTEST_DIR%\reports"
set "LOGS_DIR=%PROJECT_DIR%\logs"
set "EXCEL_FILE=%BACKTEST_DIR%\obx_portfolio_reconciliation.xlsx"
set "EXCEL_100K=%BACKTEST_DIR%\obx_portfolio_reconciliation_100k.xlsx"
set "DUCKDB_FILE=%PROJECT_DIR%\obx_spillovers.duckdb"

cd /d "%PROJECT_DIR%"
if not exist "%LOGS_DIR%" mkdir "%LOGS_DIR%"
if not exist "%SLEEVE_100K_DIR%" mkdir "%SLEEVE_100K_DIR%"
if not exist "%REPORTS_DIR%" mkdir "%REPORTS_DIR%"

for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd"') do set "LOG_DATE=%%I"
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "TODAY=%%I"
for /f %%I in ('powershell -NoProfile -Command "Get-Date -Format HH"') do set "CURR_HOUR=%%I"
set "LOG_FILE=%LOGS_DIR%\trading_pipeline_%LOG_DATE%.log"

echo ============================================================================== >> "%LOG_FILE%"
echo [%DATE% %TIME%] OBX25 UNIFIED PIPELINE STARTED (Arg: %~1) >> "%LOG_FILE%"
echo ============================================================================== >> "%LOG_FILE%"

echo ==============================================================================
echo  OBX25 UNIFIED ONE-GO DAILY PIPELINE (1M Sleeve + 100k Desk + RAG)
echo  Project Dir: %PROJECT_DIR%
echo  Trade Date:  %TODAY%
echo  Log File:    %LOG_FILE%
echo ==============================================================================

set "PYTHON_EXE=python"
if exist "%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe" set "PYTHON_EXE=%LOCALAPPDATA%\Python\pythoncore-3.14-64\python.exe"
if exist "%PROJECT_DIR%\venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\venv\Scripts\python.exe"
if exist "%PROJECT_DIR%\.venv\Scripts\python.exe" set "PYTHON_EXE=%PROJECT_DIR%\.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYTHON_EXE=C:\venvs\obx25\Scripts\python.exe"
echo [INFO] Python runtime: %PYTHON_EXE%
echo [INFO] Python runtime: %PYTHON_EXE% >> "%LOG_FILE%"

set "MODE=%~1"
if "%MODE%"=="" set "MODE=auto"
if /i "%MODE%"=="auto" (
    if 1%CURR_HOUR% LSS 112 set "MODE=morning"
    if 1%CURR_HOUR% GEQ 112 set "MODE=eod"
)

set "PIPE_STATUS=0"
echo [INFO] Executing unified workflow mode: [%MODE%]
echo [INFO] Executing unified workflow mode: [%MODE%] >> "%LOG_FILE%"

if /i "%MODE%"=="morning" goto :MODE_MORNING
if /i "%MODE%"=="eod" goto :MODE_EOD
if /i "%MODE%"=="full" goto :MODE_FULL

echo [ERROR] Unknown mode: "%MODE%". Use: morning, eod, full, or auto.
set "PIPE_STATUS=2"
goto :FINISH

:MODE_MORNING
echo [STEP 1/4] Refreshing overnight data and feature matrix...
"%PYTHON_EXE%" "update_pipeline.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 echo [WARN] update_pipeline.py returned !ERRORLEVEL!; continuing with latest features... >> "%LOG_FILE%"

echo [STEP 2/4] Running 7-Agent Pre-Open CIO Orchestrator...
"%PYTHON_EXE%" "agents\orchestrator.py" "%PROJECT_DIR%" --execute-preopen >> "%LOG_FILE%" 2>&1

echo [STEP 3/4] Running 1M Institutional Scheduler, FMSB Guardrails & Blotter...
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"

echo [STEP 4/4] Running 100k Autonomous Start Portfolio Desk...
"%PYTHON_EXE%" "scripts\obx_autonomous_trader_100k.py" %TODAY% --capital 100000 --db "%DUCKDB_FILE%" --excel "%EXCEL_100K%" --csv-dir "%SLEEVE_100K_DIR%" --reports-dir "%REPORTS_DIR%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"
goto :FINISH

:MODE_EOD
echo [STEP 1/4] Reconciling 1M Institutional Sleeve EOD P&L, Excel & DuckDB...
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"

echo [STEP 2/4] Reconciling 100k Autonomous Start Portfolio Sleeve...
"%PYTHON_EXE%" "scripts\obx_autonomous_trader_100k.py" %TODAY% --capital 100000 --db "%DUCKDB_FILE%" --excel "%EXCEL_100K%" --csv-dir "%SLEEVE_100K_DIR%" --reports-dir "%REPORTS_DIR%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"

echo [STEP 3/4] Running Fritaksmetoden Tax Ledger & KS/DM Drift Audit...
"%PYTHON_EXE%" "scripts\post_close_accounting.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1

echo [STEP 4/4] Syncing Dual-Vault RAG Knowledge Bank (ChromaDB + DuckDB/BM25)...
"%PYTHON_EXE%" "finance_knowledge_bank\scripts\update_vectordb.py" --all >> "%LOG_FILE%" 2>&1
goto :FINISH

:MODE_FULL
echo [FULL 1/6] Refreshing overnight data and feature matrix...
"%PYTHON_EXE%" "update_pipeline.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1
echo [FULL 2/6] Running 7-Agent Pre-Open CIO Orchestrator...
"%PYTHON_EXE%" "agents\orchestrator.py" "%PROJECT_DIR%" --execute-preopen >> "%LOG_FILE%" 2>&1
echo [FULL 3/6] Running 1M Institutional Scheduler & EOD Reconciler...
"%PYTHON_EXE%" "scripts\daily_scheduler_and_pnl_reconciler.py" %TODAY% --live --excel "%EXCEL_FILE%" --csv-dir "%BACKTEST_DIR%" --db "%DUCKDB_FILE%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"
echo [FULL 4/6] Running 100k Autonomous Start Portfolio Desk...
"%PYTHON_EXE%" "scripts\obx_autonomous_trader_100k.py" %TODAY% --capital 100000 --db "%DUCKDB_FILE%" --excel "%EXCEL_100K%" --csv-dir "%SLEEVE_100K_DIR%" --reports-dir "%REPORTS_DIR%" >> "%LOG_FILE%" 2>&1
if !ERRORLEVEL! NEQ 0 set "PIPE_STATUS=!ERRORLEVEL!"
echo [FULL 5/6] Running Fritaksmetoden Tax & Drift Audit...
"%PYTHON_EXE%" "scripts\post_close_accounting.py" "%PROJECT_DIR%" >> "%LOG_FILE%" 2>&1
echo [FULL 6/6] Syncing Dual-Vault RAG Knowledge Bank...
"%PYTHON_EXE%" "finance_knowledge_bank\scripts\update_vectordb.py" --all >> "%LOG_FILE%" 2>&1
goto :FINISH

:FINISH
echo ============================================================================== >> "%LOG_FILE%"
echo [%DATE% %TIME%] OBX25 UNIFIED PIPELINE FINISHED (Exit code: !PIPE_STATUS!) >> "%LOG_FILE%"
echo ============================================================================== >> "%LOG_FILE%"

echo ==============================================================================
echo [DONE] Unified pipeline finished at %TIME% (Exit code: !PIPE_STATUS!).
echo Log file: "%LOG_FILE%"
echo ==============================================================================
exit /b !PIPE_STATUS!
