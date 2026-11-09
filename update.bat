@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo                 LANShare Software Updater
echo ============================================================
echo:

:: Automatically unblock scripts extracted from zip
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -Path '%~dp0' -Recurse -Include *.ps1,*.bat,*.exe,*.ico -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue" 2>nul

:: Run update script
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\update.ps1" %*
if errorlevel 1 (
    echo:
    echo ============================================================
    echo [ERROR] Update process encountered an issue.
    echo Please review the error messages above.
    echo ============================================================
    echo:
    pause
    exit /b 1
)

echo:
echo Update finished.
pause
endlocal

