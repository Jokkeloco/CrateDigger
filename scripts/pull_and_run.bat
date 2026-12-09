@echo off
setlocal
cd /d "%~dp0.."
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0pull_and_run.ps1"
if errorlevel 1 (
    echo.
    echo [ERROR] pull_and_run.ps1 exited with an error.
    pause
)
endlocal