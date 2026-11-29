# ==============================================================================
# OBX-25 AUTONOMOUS TRADING DESK & RESEARCH PIPELINE - WINDOWS 11 TASK SCHEDULER
# ==============================================================================
# Unified Task Scheduler installer (incorporating setup_tasks.ps1):
#   1. OBX25_Morning_PreOpen          (Mon-Fri 08:35 CET -> run_daily_pipeline.bat morning)
#   2. OBX25_Evening_EOD_Reconcile    (Mon-Fri 16:26 CET -> run_daily_pipeline.bat eod)
#   3. OBX25_TradingDesk_Morning_0835 (Mon-Fri 08:35 CET -> run_obx_trader_100k.bat auto --no-pause)
#   4. OBX25_TradingDesk_Evening_1625 (Mon-Fri 16:25 CET -> run_obx_trader_100k.bat auto --no-pause)
#
# Uses -LogonType Interactive -RunLevel Limited so user-mounted Google Drive (G:\)
# and %LOCALAPPDATA%\Python remain accessible without UAC drive isolation.
# ==============================================================================

param(
    [ValidateSet("All", "Pipeline", "Trader100k")]
    [string]$Mode = "All"
)

$ErrorActionPreference = "Stop"
$ProjectDir  = Split-Path -Parent $PSScriptRoot
$PipelineBat = Join-Path $ProjectDir "run_daily_pipeline.bat"
$TraderBat   = Join-Path $ProjectDir "run_obx_trader_100k.bat"

Write-Host "======================================================================" -ForegroundColor Cyan
Write-Host " INSTALLING OBX-25 WINDOWS 11 SCHEDULED TASKS (MON - FRI, Mode=$Mode)" -ForegroundColor Cyan
Write-Host "======================================================================" -ForegroundColor Cyan

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -WakeToRun `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew

$Principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited

if ($Mode -in @("All", "Pipeline")) {
    if (-not (Test-Path $PipelineBat)) {
        throw "Missing daily pipeline script: $PipelineBat"
    }

    $ActionPipeMorning  = New-ScheduledTaskAction `
        -Execute "cmd.exe" `
        -Argument "/c `"`"$PipelineBat`" morning`"" `
        -WorkingDirectory $ProjectDir
    $TriggerPipeMorning = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:35"

    Register-ScheduledTask `
        -TaskName "OBX25_Morning_PreOpen" `
        -Action $ActionPipeMorning `
        -Trigger $TriggerPipeMorning `
        -Settings $Settings `
        -Principal $Principal `
        -Description "OBX25 08:35 CET Pre-Open Data Refresh, 7-Agent CIO Orchestrator & AtTheOpening Limit-Collar Blotter" `
        -Force | Out-Null
    Write-Host "[OK] Registered: OBX25_Morning_PreOpen (Mon-Fri 08:35 CET)" -ForegroundColor Green

    $ActionPipeEvening  = New-ScheduledTaskAction `
        -Execute "cmd.exe" `
        -Argument "/c `"`"$PipelineBat`" eod`"" `
        -WorkingDirectory $ProjectDir
    $TriggerPipeEvening = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:26"

    Register-ScheduledTask `
        -TaskName "OBX25_Evening_EOD_Reconcile" `
        -Action $ActionPipeEvening `
        -Trigger $TriggerPipeEvening `
        -Settings $Settings `
        -Principal $Principal `
        -Description "OBX25 16:26 CET EOD P&L Reconciliation, Rolling NAV, Excel/DuckDB Sync, Fritaksmetoden Tax Audit & RAG Sync" `
        -Force | Out-Null
    Write-Host "[OK] Registered: OBX25_Evening_EOD_Reconcile (Mon-Fri 16:26 CET)" -ForegroundColor Green
}

if ($Mode -in @("All", "Trader100k")) {
    if (-not (Test-Path $TraderBat)) {
        throw "Missing 100k autonomous trader script: $TraderBat"
    }

    $Action100kMorning  = New-ScheduledTaskAction `
        -Execute "cmd.exe" `
        -Argument "/c `"`"$TraderBat`" auto --no-pause`"" `
        -WorkingDirectory $ProjectDir
    $Trigger100kMorning = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:35"

    Register-ScheduledTask `
        -TaskName "OBX25_TradingDesk_Morning_0835" `
        -Action $Action100kMorning `
        -Trigger $Trigger100kMorning `
        -Settings $Settings `
        -Principal $Principal `
        -Description "OBX25 100k Trading Desk: 08:35 Pre-open briefing, FMSB 3.0x gatekeeper & 08:58 Euronext AtTheOpening orders." `
        -Force | Out-Null
    Write-Host "[OK] Registered: OBX25_TradingDesk_Morning_0835 (Mon-Fri 08:35 CET)" -ForegroundColor Green

    $Action100kEvening  = New-ScheduledTaskAction `
        -Execute "cmd.exe" `
        -Argument "/c `"`"$TraderBat`" auto --no-pause`"" `
        -WorkingDirectory $ProjectDir
    $Trigger100kEvening = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:25"

    Register-ScheduledTask `
        -TaskName "OBX25_TradingDesk_Evening_1625" `
        -Action $Action100kEvening `
        -Trigger $Trigger100kEvening `
        -Settings $Settings `
        -Principal $Principal `
        -Description "OBX25 100k Trading Desk: 16:25 Euronext post-close mark-to-market reconciliation, P&L ledger & Telegram dispatch." `
        -Force | Out-Null
    Write-Host "[OK] Registered: OBX25_TradingDesk_Evening_1625 (Mon-Fri 16:25 CET)" -ForegroundColor Green
}

Write-Host "`nActive OBX25 Windows 11 Scheduled Tasks:" -ForegroundColor Cyan
Get-ScheduledTask -TaskName "OBX25_*" | Sort-Object TaskName | ForEach-Object {
    $info = Get-ScheduledTaskInfo -TaskName $_.TaskName
    [PSCustomObject]@{
        TaskName       = $_.TaskName
        State          = $_.State
        NextRunTime    = $info.NextRunTime
        LastTaskResult = $info.LastTaskResult
        WakeToRun      = $_.Settings.WakeToRun
        AllowOnBattery = $_.Settings.AllowStartIfOnBatteries
        RunLevel       = $_.Principal.RunLevel
        Arguments      = $_.Actions[0].Arguments
    }
} | Format-Table -AutoSize
