@echo off
setlocal
cd /d "%~dp0"

set "PYEXE=python"
if exist "%~dp0.venv\Scripts\python.exe" set "PYEXE=%~dp0.venv\Scripts\python.exe"
if exist "C:\venvs\obx25\Scripts\python.exe" set "PYEXE=C:\venvs\obx25\Scripts\python.exe"

netstat -ano | findstr ":8502 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    start "" "http://localhost:8502"
    exit /b 0
)

echo ============================================================
echo  OBX25 Knowledge Bank RAG & Data-Chatbot (http://localhost:8502)
echo  Runtime: %PYEXE%
echo ============================================================
"%PYEXE%" -m streamlit run "finance_knowledge_bank\scripts\chatbot_app.py" --server.port 8502
if errorlevel 1 pause
