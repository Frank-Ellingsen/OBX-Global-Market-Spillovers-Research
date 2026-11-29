@echo off
setlocal enabledelayedexpansion

:: ==============================================================================
:: SETUP SCRIPT: Registrerer OBX25 Handelsoppgaver i Windows 11 Task Scheduler
:: Bruker /rl LIMITED (standard brukerkontekst) slik at Google Drive (G:\) og
:: brukerens Python-pakker alltid er tilgjengelige uten UAC-isolasjon.
:: ==============================================================================

echo ==============================================================================
echo  OBX25 WINDOWS 11 TASK SCHEDULER INSTALLER
echo ==============================================================================

set "BAT_PATH=%~dp0run_daily_pipeline.bat"

if not exist "%BAT_PATH%" (
    echo [ADVARSEL] Fant ikke run_daily_pipeline.bat paa stien:
    echo "%BAT_PATH%"
    exit /b 1
)

echo.
echo [1/2] Oppretter Oppgave 1: OBX25_Morning_PreOpen (Man-Fre kl. 08:35 CET)...
schtasks /create /tn "OBX25_Morning_PreOpen" /tr "cmd.exe /c \"\"%BAT_PATH%\" morning\"" /sc weekly /d MON,TUE,WED,THU,FRI /st 08:35 /rl LIMITED /f

if %ERRORLEVEL% EQU 0 (
    echo [OK] Morgen-oppgave (08:35 CET) registrert vellykket!
) else (
    echo [FEIL] Kunne ikke opprette morgen-oppgaven (kode %ERRORLEVEL%).
    exit /b %ERRORLEVEL%
)

echo.
echo [2/2] Oppretter Oppgave 2: OBX25_Evening_EOD_Reconcile (Man-Fre kl. 16:26 CET)...
schtasks /create /tn "OBX25_Evening_EOD_Reconcile" /tr "cmd.exe /c \"\"%BAT_PATH%\" eod\"" /sc weekly /d MON,TUE,WED,THU,FRI /st 16:26 /rl LIMITED /f

if %ERRORLEVEL% EQU 0 (
    echo [OK] Ettermiddags-oppgave (16:26 CET) registrert vellykket!
) else (
    echo [FEIL] Kunne ikke opprette ettermiddags-oppgaven (kode %ERRORLEVEL%).
    exit /b %ERRORLEVEL%
)

echo.
echo ==============================================================================
echo  INSTALLASJON FULLFORT!
echo ==============================================================================
if "%~1" NEQ "--no-pause" pause
