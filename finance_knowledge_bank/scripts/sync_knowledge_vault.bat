@echo off
setlocal
cd /d "%~dp0"
if not exist "..\storage" mkdir "..\storage"
python ingest_knowledge_vault.py >> "..\storage\ingest.log" 2>&1
if errorlevel 1 (
    echo [ERROR] Knowledge vault sync failed. Check ..\storage\ingest.log
    exit /b 1
)
echo [Vault Sync Complete] %date% %time%
