@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Start-ScholarHub.ps1" %*
set "ScholarHubExitCode=%errorlevel%"
echo.
if not "%SCHOLARHUB_NO_PAUSE%"=="1" pause
exit /b %ScholarHubExitCode%
