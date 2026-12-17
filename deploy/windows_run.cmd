@echo off
rem One unattended run. Started by the scheduled task that deploy\install_windows_schedule.ps1 creates.
cd /d "%~dp0.."
set PYTHONUTF8=1
set PYTHONUNBUFFERED=1
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
if not exist logs mkdir logs
uv run --no-sync src\daily_run.py >> logs\daily.log 2>&1
