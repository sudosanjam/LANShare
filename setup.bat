@echo off
setlocal
cd /d "%~dp0"

echo ============================================================
echo                 LANShare Setup ^& Installer
echo ============================================================
echo:

:: Automatically unblock scripts extracted from zip (strips Zone.Identifier)
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Get-ChildItem -Path '%~dp0' -Recurse -Include *.ps1,*.bat,*.exe,*.ico -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue" 2>nul

:: Automatically allow scripts for CurrentUser without needing Administrator elevation
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force -ErrorAction SilentlyContinue" 2>nul

:: Run installation script
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\install.ps1"
if errorlevel 1 (
    echo:
    echo ============================================================
    echo [ERROR] Setup encountered an issue.
    echo Please review the error messages above.
    echo ============================================================
    echo:
    pause
    exit /b 1
)

echo:
echo ============================================================
echo Setup completed successfully!
echo:
echo You can start LANShare anytime with:
echo   - LANShare.exe (Desktop launcher with icon)
echo   - Desktop shortcut "LANShare"
echo   - start.bat
echo ============================================================
echo:

set /p START_NOW="Would you like to start LANShare right now? (Y/n): "
if /i "%START_NOW%"=="" set START_NOW=Y
if /i "%START_NOW%"=="Y" (
    echo:
    echo Starting LANShare...
    powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" -OpenBrowser
)
endlocal
