# Runs the writer every 4 hours on Windows. Safe to rerun. Run it from PowerShell, not as administrator:
#   powershell -ExecutionPolicy Bypass -File deploy\install_windows_schedule.ps1
#
# Steps: (1) offline mock run, (2) triage backtest, which spends a little Grok credit, (3) switch off older scheduled
# tasks for this writer, (4) create the new task. The first live run starts about 5 minutes later.
# Stop it:  Disable-ScheduledTask -TaskName "NeedsMoreRatings every 4h"
param([switch]$SkipBacktest)
$ErrorActionPreference = "Stop"
$name = "NeedsMoreRatings every 4h"
$scoringEnds = [datetime]"2027-02-05T23:00:00"  # no runs after official scoring
$daysLeft = [int][math]::Floor(($scoringEnds - (Get-Date)).TotalDays)  # whole days: Task Scheduler can reject fractions
if ($daysLeft -lt 1) { throw "official scoring is over, nothing was scheduled" }
$repo = Split-Path -Parent $PSScriptRoot
Set-Location $repo
$env:PYTHONUTF8 = "1"
$env:Path = "$HOME\.local\bin;$env:Path"
foreach ($tool in "uv", "xurl") {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$tool is not on the PATH" }
}

Write-Host "--- 1. Mock run (free, offline) ---"
uv run --no-sync src\main.py --mock | Select-Object -Last 2
if ($LASTEXITCODE -ne 0) { throw "mock run failed, nothing was scheduled" }

if (-not $SkipBacktest) {
    Write-Host "`n--- 2. Triage backtest ---"
    uv run --no-sync src\triage_backtest.py
    if ($LASTEXITCODE -ne 0) { Write-Warning "Backtest did not finish. The writer will reorder posts and drop none, unless triage_config.json already exists." }
}

Write-Host "`n--- 3. Older tasks for this writer ---"
$old = @(Get-ScheduledTask | Where-Object {
    $_.TaskName -ne $name -and $_.State -ne "Disabled" -and
    (($_.TaskName + " " + (($_.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments) $($_.WorkingDirectory)" }) -join " ")) -match "Needs-?More-?Ratings|daily_run\.py")
})
if ($old.Count -eq 0) { Write-Host "None found. If something else starts the daily run (for example a Claude task), turn that off yourself." }
foreach ($t in $old) {
    Disable-ScheduledTask -TaskName $t.TaskName -TaskPath $t.TaskPath | Out-Null
    Write-Host "Disabled: $($t.TaskPath)$($t.TaskName)"
}

Write-Host "`n--- 4. New task ---"
$cmd = Join-Path $PSScriptRoot "windows_run.cmd"
# Hidden window, so the run cannot be ended by closing a console by accident
$action = New-ScheduledTaskAction -Execute "powershell.exe" -WorkingDirectory $repo `
    -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -Command `"& '$cmd'; exit `$LASTEXITCODE`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(5) `
    -RepetitionInterval (New-TimeSpan -Hours 4) -RepetitionDuration (New-TimeSpan -Days $daysLeft)
# By default Windows ends a task when the laptop goes onto battery and skips runs missed while asleep
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -WakeToRun -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Force `
    -Description "Community Notes writer, see $repo" | Out-Null
Write-Host "Scheduled: $name. Next run: $((Get-ScheduledTaskInfo -TaskName $name).NextRunTime)"
Write-Host "Check it with: Get-Content logs\daily.log -Tail 20 -Encoding UTF8"
