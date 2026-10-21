@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1"
if %ERRORLEVEL% neq 0 (
    echo.
    echo Setup failed with error code %ERRORLEVEL%.
    pause
) else (
    echo.
    echo ============================================================
    echo Setup completed successfully!
    echo You can now start LANShare anytime by running: start.bat
    echo ============================================================
    echo.
    pause
)
endlocal
