@echo off
setlocal
if "%~1"=="" if exist "%~dp0OfflineApps.json" (
    "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0BenchDeploy.ps1" -Action Offline
    goto finish
)
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0BenchDeploy.ps1" %*
:finish
set "result=%ERRORLEVEL%"
if "%~1"=="" pause
exit /b %result%
