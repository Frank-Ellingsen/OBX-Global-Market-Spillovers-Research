@echo off
setlocal
cd /d "%~dp0"

set "PYEXE=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYEXE=C:\venvs\obx25\Scripts\python.exe"

echo ============================================================
echo  OBX25 Pre-Open Automation Cycle (08:35-08:45 CET)
echo  Runtime: %PYEXE%
echo ============================================================

"%PYEXE%" -c "from pathlib import Path; import ingest_market_data as imd; imd.capture_preopen_snapshot_0845(Path(r'%~dp0'.rstrip('\\')))"
if errorlevel 1 echo [WARN] Pre-open snapshot capture skipped or failed.

"%PYEXE%" "update_pipeline.py" "%~dp0."
if errorlevel 1 exit /b 1

"%PYEXE%" "agents\orchestrator.py" "%~dp0." --execute-preopen
if errorlevel 1 exit /b 1

echo [OK] Pre-Open Cycle Completed.
