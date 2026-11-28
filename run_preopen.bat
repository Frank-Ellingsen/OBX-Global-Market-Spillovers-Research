@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo  OBX25 Pre-Open Automation Cycle (08:35-08:45 CET)
echo ============================================================

python -c "from pathlib import Path; import ingest_market_data as imd; imd.capture_preopen_snapshot_0845(Path(r'%~dp0'.rstrip('\\')))"
if errorlevel 1 echo [WARN] Pre-open snapshot capture skipped or failed.

python "update_pipeline.py" "%~dp0."
if errorlevel 1 (
    echo [ERROR] update_pipeline.py failed.
    exit /b 1
)

python "agents\orchestrator.py" "%~dp0." --execute-preopen
if errorlevel 1 (
    echo [ERROR] orchestrator.py failed.
    exit /b 1
)

echo [OK] Pre-Open Cycle Completed.
