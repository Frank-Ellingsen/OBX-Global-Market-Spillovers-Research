@echo off
setlocal
cd /d "%~dp0"

set "PYEXE=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYEXE=C:\venvs\obx25\Scripts\python.exe"

netstat -ano | findstr ":8503 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    start "" "http://localhost:8503"
    exit /b 0
)

echo ============================================================
echo  OBX25 DuckDB Query & A/B Visualizer (http://localhost:8503)
echo  Runtime: %PYEXE%
echo ============================================================
"%PYEXE%" -m streamlit run "duckdb_query_and_ab_visualizer.py" --server.port 8503
if errorlevel 1 pause
