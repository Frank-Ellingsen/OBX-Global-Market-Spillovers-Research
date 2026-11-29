# ==============================================================================
# OBX25 Windows 11 Task Scheduler Setup Script (Google Drive & Laptop Resilient)
# Registers Mon-Fri 08:35 CET (Pre-Open) and 16:26 CET (EOD Reconcile) tasks
# under the current interactive user session so G:\My Drive remains accessible.
# ==============================================================================

$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $PSScriptRoot
$RunnerBat  = Join-Path $ProjectDir "run_daily_pipeline.bat"

if (-not (Test-Path $RunnerBat)) {
    throw "Missing daily runner script: $RunnerBat"
}

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 1) `
    -MultipleInstances IgnoreNew

# 1. Morning Pre-Open Pipeline (Mon-Fri 08:35 CET)
$ActionMorning  = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"`"$RunnerBat`" morning`"" `
    -WorkingDirectory $ProjectDir
$TriggerMorning = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:35"

Register-ScheduledTask `
    -TaskName "OBX25_Morning_PreOpen" `
    -Action $ActionMorning `
    -Trigger $TriggerMorning `
    -Settings $Settings `
    -Description "OBX25 08:35 CET Pre-Open Data Refresh, 7-Agent CIO Orchestrator & AtTheOpening Limit-Collar Blotter" `
    -Force | Out-Null

# 2. Evening Post-Close Reconciliation & RAG Sync (Mon-Fri 16:26 CET)
$ActionEvening  = New-ScheduledTaskAction `
    -Execute "cmd.exe" `
    -Argument "/c `"`"$RunnerBat`" eod`"" `
    -WorkingDirectory $ProjectDir
$TriggerEvening = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:26"

Register-ScheduledTask `
    -TaskName "OBX25_Evening_EOD_Reconcile" `
    -Action $ActionEvening `
    -Trigger $TriggerEvening `
    -Settings $Settings `
    -Description "OBX25 16:26 CET EOD P&L Reconciliation, Rolling NAV, Excel/DuckDB Sync, Fritaksmetoden Tax Audit & RAG Sync" `
    -Force | Out-Null

Get-ScheduledTask -TaskName "OBX25_*" | ForEach-Object {
    $info = Get-ScheduledTaskInfo -TaskName $_.TaskName
    [PSCustomObject]@{
        TaskName        = $_.TaskName
        State           = $_.State
        NextRunTime     = $info.NextRunTime
        LastTaskResult  = $info.LastTaskResult
        AllowOnBattery  = $_.Settings.AllowStartIfOnBatteries
        StartIfMissed   = $_.Settings.StartWhenAvailable
        Execute         = $_.Actions[0].Execute
        Arguments       = $_.Actions[0].Arguments
        WorkingDir      = $_.Actions[0].WorkingDirectory
    }
} | Format-List
