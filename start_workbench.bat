@echo off
setlocal
cd /d "%~dp0"

netstat -ano | findstr ":8501 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    echo ============================================================
    echo  Streamlit workbench is already running on http://localhost:8501
    echo  Opening browser...
    echo ============================================================
    start "" "http://localhost:8501"
    exit /b 0
)

echo ============================================================
echo  OBX Global Market Spillovers Research Workbench
echo  Starting Streamlit on http://localhost:8501
echo ============================================================

python -m streamlit run "app.py" --server.port 8501
if errorlevel 1 (
    echo.
    echo [ERROR] Failed to start Streamlit workbench.
    pause
)
