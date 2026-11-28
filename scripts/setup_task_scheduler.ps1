# ==============================================================================
# Antigravity OBX25 Windows Task Scheduler Setup Script
# Run in PowerShell: .\scripts\setup_task_scheduler.ps1
# ==============================================================================

$ProjectDir = Split-Path -Parent $PSScriptRoot
$PythonExe  = if (Test-Path "C:\venvs\obx25\Scripts\python.exe") {
    "C:\venvs\obx25\Scripts\python.exe"
} elseif (Test-Path "$ProjectDir\.venv\Scripts\python.exe") {
    "$ProjectDir\.venv\Scripts\python.exe"
} else {
    "python"
}

$Action1 = New-ScheduledTaskAction -Execute $PythonExe -Argument "update_pipeline.py `"$ProjectDir`"" -WorkingDirectory $ProjectDir
$Trigger1 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:30"
Register-ScheduledTask -TaskName "Antigravity_01_DataRefresh" -Action $Action1 -Trigger $Trigger1 -Description "Pulls global closes and updates feature matrix" -Force

$Action2 = New-ScheduledTaskAction -Execute $PythonExe -Argument "-c `"from agents.newsweb_agent import NewswebAgent; print(NewswebAgent().scan_headlines(fetch_live=True))`"" -WorkingDirectory $ProjectDir
$Trigger2 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:40"
Register-ScheduledTask -TaskName "Antigravity_02_NewswebAudit" -Action $Action2 -Trigger $Trigger2 -Description "Audits pre-open Oslo Bors Newsweb disclosures" -Force

$Action3 = New-ScheduledTaskAction -Execute $PythonExe -Argument "agents\orchestrator.py `"$ProjectDir`" --execute-preopen" -WorkingDirectory $ProjectDir
$Trigger3 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "08:45"
Register-ScheduledTask -TaskName "Antigravity_03_PreOpenExecution" -Action $Action3 -Trigger $Trigger3 -Description "Executes 7-agent pre-open auction portfolio cycle" -Force

$Action4 = New-ScheduledTaskAction -Execute $PythonExe -Argument "scripts\daily_scheduler_and_pnl_reconciler.py --live" -WorkingDirectory $ProjectDir
$Trigger4 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:30"
Register-ScheduledTask -TaskName "Antigravity_04_DailyPnLReconciler" -Action $Action4 -Trigger $Trigger4 -Description "Reconciles uncrossing slippage, EOD NAV/P&L, DuckDB, and Excel workbook" -Force

$Action5 = New-ScheduledTaskAction -Execute $PythonExe -Argument "scripts\post_close_accounting.py `"$ProjectDir`"" -WorkingDirectory $ProjectDir
$Trigger5 = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At "16:35"
Register-ScheduledTask -TaskName "Antigravity_05_PostCloseTaxDrift" -Action $Action5 -Trigger $Trigger5 -Description "Runs Fritaksmetoden tax ledger and KS/DM drift tests" -Force

Get-ScheduledTask -TaskName "Antigravity_*" | Select-Object TaskName, State
