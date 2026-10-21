@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -OpenBrowser %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo LANShare failed to start (error code %ERRORLEVEL%).
    pause
)
endlocal
