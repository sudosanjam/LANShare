@echo off
setlocal
cd /d "%~dp0"

:: If --silent is passed, launch quietly in background
if "%~1"=="--silent" (
    powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0scripts\start.ps1" -OpenBrowser
    exit /b 0
)

:: Normal launch
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -OpenBrowser %*
if errorlevel 1 (
    echo:
    echo ============================================================
    echo [ERROR] LANShare failed to start.
    echo Please check logs\server.log for details.
    echo ============================================================
    echo:
    pause
    exit /b 1
)
endlocal
