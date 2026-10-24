@echo off
setlocal
cd /d "%~dp0"

:: Launch silently in the background, minimized to system tray, opening browser directly
if "%~1" neq "--daemon" (
    start "" /b powershell.exe -WindowStyle Hidden -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell.exe -ArgumentList '-WindowStyle Hidden -NoProfile -ExecutionPolicy Bypass -File ""%~dp0scripts\start.ps1"" -OpenBrowser' -WindowStyle Hidden"
    exit /b 0
)

powershell.exe -WindowStyle Hidden -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -OpenBrowser %*
if %ERRORLEVEL% neq 0 (
    echo.
    echo LANShare failed to start (error code %ERRORLEVEL%).
    pause
)
endlocal
