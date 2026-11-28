@echo off
setlocal
cd /d "%~dp0"

netstat -ano | findstr ":8502 " | findstr "LISTENING" >nul
if not errorlevel 1 (
    start "" "http://localhost:8502"
    exit /b 0
)

echo ============================================================
echo  OBX25 Knowledge Bank RAG & Data-Chatbot
echo  Starting Streamlit on http://localhost:8502
echo ============================================================

python -m streamlit run "finance_knowledge_bank\scripts\chatbot_app.py" --server.port 8502
if errorlevel 1 (
    echo [ERROR] Failed to start Knowledge Chatbot.
    pause
)
