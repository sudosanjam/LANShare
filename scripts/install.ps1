<#
.SYNOPSIS
    LANShare Installation & Setup Script.
.DESCRIPTION
    True one-click installer: detects or automatically installs Python on fresh Windows,
    sets up a project-local virtual environment, installs dependencies,
    initializes directories and configuration, and configures Windows Firewall.
#>

[CmdletBinding()]
param(
    [string]$VenvName = ""
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

# Automatically unblock files extracted from downloaded zip (Zone.Identifier)
Get-ChildItem -Path $ProjectRoot -Recurse -Include *.ps1,*.bat,*.exe,*.ico -ErrorAction SilentlyContinue | ForEach-Object {
    Unblock-File $_.FullName -ErrorAction SilentlyContinue
}

# Automatically configure CurrentUser execution policy so future PowerShell sessions can run scripts
try {
    $curPolicy = Get-ExecutionPolicy -Scope CurrentUser
    if ($curPolicy -eq "Undefined" -or $curPolicy -eq "Restricted") {
        Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force -ErrorAction SilentlyContinue
    }
} catch {}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "                 LANShare Setup & Installer                 " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Project Root: $ProjectRoot"

# Helper: Test and find an operational Python executable
function Find-PythonExecutable {
    # 1. Try py -3 launcher
    if (Get-Command "py" -ErrorAction SilentlyContinue) {
        $test = & py -3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($test) {
            return @{ Cmd = "py -3"; Version = $test; Exe = (Get-Command "py").Source; IsLauncher = $true }
        }
    }

    # 2. Try python command in PATH (confirm it's not the Windows Store 0-byte stub)
    if (Get-Command "python" -ErrorAction SilentlyContinue) {
        $test = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($test) {
            return @{ Cmd = "python"; Version = $test; Exe = (Get-Command "python").Source; IsLauncher = $false }
        }
    }

    # 3. Search standard Windows installation locations
    $searchLocations = @(
        "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python310\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python39\python.exe",
        "$env:LOCALAPPDATA\Programs\Python\Python38\python.exe",
        "$env:ProgramFiles\Python313\python.exe",
        "$env:ProgramFiles\Python312\python.exe",
        "$env:ProgramFiles\Python311\python.exe",
        "$env:ProgramFiles\Python310\python.exe",
        "$env:ProgramFiles\Python39\python.exe",
        "$env:ProgramFiles\Python38\python.exe",
        "${env:ProgramFiles(x86)}\Python311\python.exe",
        "${env:ProgramFiles(x86)}\Python310\python.exe",
        "$env:SystemDrive\Python311\python.exe",
        "$env:SystemDrive\Python310\python.exe"
    )

    foreach ($loc in $searchLocations) {
        if ($loc -and (Test-Path "$loc")) {
            $test = & "$loc" -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
            if ($test) {
                return @{ Cmd = "`"$loc`""; Version = $test; Exe = $loc; IsLauncher = $false }
            }
        }
    }

    return $null
}

# Helper: Refresh PATH environment variable in the current process from Registry
function Refresh-ProcessPath {
    $userPath = [Environment]::GetEnvironmentVariable("Path", [EnvironmentVariableTarget]::User)
    $machinePath = [Environment]::GetEnvironmentVariable("Path", [EnvironmentVariableTarget]::Machine)
    $env:Path = "$userPath;$machinePath"
}

# 1. Locate or Auto-Install Python 3
Write-Host "`n[1/8] Checking Python installation..." -ForegroundColor Yellow
$pyInfo = Find-PythonExecutable

if (-not $pyInfo) {
    Write-Host "`n[!] Python 3 was not detected on this system." -ForegroundColor Yellow
    Write-Host "Setting up Python automatically for a seamless one-click experience..." -ForegroundColor Cyan

    $installedSuccessfully = $false

    # Method A: Try winget (built into modern Windows 10 & Windows 11)
    if (Get-Command "winget" -ErrorAction SilentlyContinue) {
        Write-Host "Installing Python 3.11 via Windows Package Manager (winget)..." -ForegroundColor Cyan
        try {
            $wProc = Start-Process -FilePath "winget" `
                                   -ArgumentList "install --id Python.Python.3.11 -e --silent --accept-package-agreements --accept-source-agreements --scope currentuser" `
                                   -Wait -PassThru -NoNewWindow
            if ($wProc.ExitCode -eq 0) {
                $installedSuccessfully = $true
            }
        } catch {
            Write-Host "Winget encounter an issue: $_" -ForegroundColor Gray
        }
    }

    # Method B: Direct official python.org download if winget not available or unsuccessful
    if (-not $installedSuccessfully) {
        Write-Host "Downloading official Python 3.11 installer from python.org..." -ForegroundColor Cyan
        $is64 = [Environment]::Is64BitOperatingSystem
        $installerUrl = if ($is64) {
            "https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe"
        } else {
            "https://www.python.org/ftp/python/3.11.9/python-3.11.9.exe"
        }

        $tempInstaller = Join-Path $env:TEMP "python-3.11.9-installer.exe"
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 -bor [Net.SecurityProtocolType]::Tls13
            Invoke-WebRequest -Uri $installerUrl -OutFile $tempInstaller -UseBasicParsing
            Write-Host "Running silent Python installation..." -ForegroundColor Cyan
            $iProc = Start-Process -FilePath $tempInstaller `
                                   -ArgumentList "/quiet InstallAllUsers=0 PrependPath=1 Include_pip=1 Shortcuts=0" `
                                   -Wait -PassThru
            Remove-Item -Path $tempInstaller -Force -ErrorAction SilentlyContinue

            if ($iProc.ExitCode -eq 0 -or $iProc.ExitCode -eq 3010) {
                $installedSuccessfully = $true
            }
        } catch {
            Write-Host "[WARNING] Automatic Python download failed: $_" -ForegroundColor Red
        }
    }

    # Refresh PATH in current session
    Refresh-ProcessPath
    $pyInfo = Find-PythonExecutable
}

if (-not $pyInfo) {
    Write-Host "`n[ERROR] Python 3 could not be installed automatically." -ForegroundColor Red
    Write-Host "Please install Python 3.8+ from https://www.python.org/downloads/ or run:" -ForegroundColor Yellow
    Write-Host "  winget install Python.Python.3.11" -ForegroundColor Gray
    Write-Host "Make sure to check 'Add Python to PATH' during installation, then re-run setup.bat." -ForegroundColor Yellow
    exit 1
}

Write-Host "Python confirmed: $($pyInfo.Cmd) (Version $($pyInfo.Version))" -ForegroundColor Green

# 2. Determine Virtual Environment Directory (Dual-Windows Safe)
Write-Host "`n[2/8] Configuring isolated virtual environment..." -ForegroundColor Yellow

if (-not $VenvName) {
    # Default to hostname-specific venv for dual-boot isolation
    $compName = $env:COMPUTERNAME
    if ($compName) {
        $cleanComp = ($compName -replace '[^a-zA-Z0-9_-]', '').ToLower()
        $VenvName = ".venv-$cleanComp"
    } else {
        $VenvName = ".venv"
    }
}

$VenvPath = Join-Path $ProjectRoot $VenvName
$VenvPython = Join-Path $VenvPath "Scripts\python.exe"
$VenvPip = Join-Path $VenvPath "Scripts\pip.exe"

Write-Host "Target Environment: $VenvName"

$recreateVenv = $false
if (Test-Path $VenvPython) {
    # Check if the existing virtual environment is actually functional
    $venvTest = & "$VenvPython" -c "import sys; print('ok')" 2>$null
    if ($venvTest -ne "ok") {
        Write-Host "Existing virtual environment is pointing to a missing or relocated interpreter. Rebuilding..." -ForegroundColor Yellow
        Remove-Item -Path $VenvPath -Recurse -Force -ErrorAction SilentlyContinue
        $recreateVenv = $true
    } else {
        Write-Host "Existing virtual environment is healthy and verified." -ForegroundColor Green
    }
} else {
    $recreateVenv = $true
}

if ($recreateVenv) {
    Write-Host "Creating virtual environment at $VenvPath..."
    if ($pyInfo.IsLauncher) {
        & py -3 -m venv $VenvPath
    } else {
        & "$($pyInfo.Exe)" -m venv $VenvPath
    }

    if (-not (Test-Path $VenvPython)) {
        Write-Host "[ERROR] Failed to create virtual environment." -ForegroundColor Red
        exit 1
    }
    Write-Host "Virtual environment created successfully." -ForegroundColor Green
}

# 3. Install Dependencies
Write-Host "`n[3/8] Installing dependencies from requirements.txt..." -ForegroundColor Yellow
$ReqFile = Join-Path $PSScriptRoot "requirements.txt"
if (-not (Test-Path $ReqFile)) { $ReqFile = Join-Path $ProjectRoot "requirements.txt" }
if (Test-Path $ReqFile) {
    & "$VenvPython" -m pip install --quiet --upgrade pip
    & "$VenvPython" -m pip install --quiet -r $ReqFile
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Retrying package installation with detailed output..." -ForegroundColor Yellow
        & "$VenvPython" -m pip install -r $ReqFile
    }
    Write-Host "Dependencies installed successfully." -ForegroundColor Green
} else {
    Write-Host "[WARNING] requirements.txt not found, skipping package install." -ForegroundColor Yellow
}

# 4. Initialize Directories & Default Config
Write-Host "`n[4/8] Initializing application data directories..." -ForegroundColor Yellow
$Dirs = @(
    "data",
    "storage\files",
    "storage\images",
    "storage\temp",
    "logs",
    "config",
    "web"
)
foreach ($dir in $Dirs) {
    $fullPath = Join-Path $ProjectRoot $dir
    if (-not (Test-Path $fullPath)) {
        New-Item -ItemType Directory -Path $fullPath -Force | Out-Null
    }
}

$ConfigFile = Join-Path $ProjectRoot "config\config.json"
if (-not (Test-Path $ConfigFile)) {
    $defaultConfig = @{
        host = "0.0.0.0"
        port = 8080
        fallback_ports = @(8081, 8082, 8083, 8888, 9090)
        auto_open_browser = $true
        max_file_size_mb = 2048
        retention_hours = 24
        theme = "dark"
        pin_enabled = $false
        pin_hash = ""
    } | ConvertTo-Json -Depth 5
    Set-Content -Path $ConfigFile -Value $defaultConfig -Encoding UTF8
    Write-Host "Created default config: config/config.json" -ForegroundColor Green
}

# 5. Initialize Database Schema
Write-Host "`n[5/8] Initializing SQLite database schema..." -ForegroundColor Yellow
& "$VenvPython" -c "from server.database import init_db; init_db(); print('SQLite database initialized successfully.')"

# 6. Windows Firewall Configuration
Write-Host "`n[6/8] Checking Windows Firewall rule for LAN access..." -ForegroundColor Yellow
$RuleName = "LANShare-Inbound-TCP-8080"
try {
    $existingRule = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue
    if (-not $existingRule) {
        New-NetFirewallRule -DisplayName $RuleName `
                            -Direction Inbound `
                            -Protocol TCP `
                            -LocalPort 8080 `
                            -Action Allow `
                            -Profile Private `
                            -Description "Allow LANShare local network file and text sharing on Private LAN" `
                            -ErrorAction Stop | Out-Null
        Write-Host "Windows Firewall rule created (Restricted to Private networks)." -ForegroundColor Green
    } else {
        Write-Host "Windows Firewall rule is active." -ForegroundColor Green
    }
} catch {
    Write-Host "Firewall note: If other LAN devices cannot connect, run:" -ForegroundColor Gray
    Write-Host "  .\lanshare.ps1 firewall" -ForegroundColor Cyan
}

# 7. Desktop, Start Menu & Browser Shortcuts with Application Icon
Write-Host "`n[7/8] Creating Desktop, Start Menu & Browser shortcuts with application icon..." -ForegroundColor Yellow
$IconFile = Join-Path $ProjectRoot "assets\icon.ico"
$DesktopDir = [Environment]::GetFolderPath("Desktop")
$StartMenuDir = [Environment]::GetFolderPath("Programs")

try {
    $wsh = New-Object -ComObject WScript.Shell

    # Target executable: prefer LANShare.exe if present, else scripts\start.bat
    $targetExe = Join-Path $ProjectRoot "LANShare.exe"
    if (-not (Test-Path $targetExe)) {
        $targetExe = Join-Path $PSScriptRoot "start.bat"
    }

    # 1. Desktop Application Shortcut (.lnk)
    if (Test-Path $DesktopDir) {
        $desktopLnk = Join-Path $DesktopDir "LANShare.lnk"
        $shortcut = $wsh.CreateShortcut($desktopLnk)
        $shortcut.TargetPath = $targetExe
        $shortcut.WorkingDirectory = $ProjectRoot
        if (Test-Path $IconFile) {
            $shortcut.IconLocation = "$IconFile,0"
        }
        $shortcut.Description = "LANShare - Local Network File & Text Sharing"
        $shortcut.Save()
        Write-Host "Created Desktop Shortcut: LANShare" -ForegroundColor Green

        # 2. Desktop Browser Shortcut (.url) with Application Icon
        $desktopUrl = Join-Path $DesktopDir "LANShare Web.url"
        $urlContent = @"
[{000214A0-0000-0000-C000-000000000046}]
Prop3=19,0
[InternetShortcut]
IDList=
URL=http://127.0.0.1:8080/
IconFile=$IconFile
IconIndex=0
HotKey=0
"@
        Set-Content -Path $desktopUrl -Value $urlContent -Encoding ASCII
        Write-Host "Created Desktop Browser Shortcut: LANShare Web" -ForegroundColor Green
    }

    # 3. Start Menu Shortcut (.lnk)
    if (Test-Path $StartMenuDir) {
        $startMenuLnk = Join-Path $StartMenuDir "LANShare.lnk"
        $shortcut = $wsh.CreateShortcut($startMenuLnk)
        $shortcut.TargetPath = $targetExe
        $shortcut.WorkingDirectory = $ProjectRoot
        if (Test-Path $IconFile) {
            $shortcut.IconLocation = "$IconFile,0"
        }
        $shortcut.Description = "LANShare - Local Network File & Text Sharing"
        $shortcut.Save()
        Write-Host "Created Start Menu Shortcut: LANShare" -ForegroundColor Green
    }

    # 4. In-Folder Web Shortcut (.url) with Application Icon
    $folderUrl = Join-Path $ProjectRoot "LANShare Web Shortcut.url"
    $urlContentFolder = @"
[{000214A0-0000-0000-C000-000000000046}]
Prop3=19,0
[InternetShortcut]
IDList=
URL=http://127.0.0.1:8080/
IconFile=$IconFile
IconIndex=0
HotKey=0
"@
    Set-Content -Path $folderUrl -Value $urlContentFolder -Encoding ASCII
} catch {
    Write-Host "[WARNING] Could not create shortcuts: $_" -ForegroundColor Yellow
}

# 8. Compile Native Windows Launchers with Icon (Setup.exe, LANShare.exe, Update.exe)
Write-Host "`n[8/8] Building native Windows executable launchers (Setup.exe, LANShare.exe, Update.exe)..." -ForegroundColor Yellow
$cscCandidate = @(
    "C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe",
    "C:\Windows\Microsoft.NET\Framework\v4.0.30319\csc.exe"
)
$cscPath = $null
foreach ($c in $cscCandidate) {
    if (Test-Path $c) { $cscPath = $c; break }
}

if ($cscPath) {
    $setupCs = Join-Path $PSScriptRoot "SetupLauncher.cs"
    $appCs = Join-Path $PSScriptRoot "AppLauncher.cs"
    $updateCs = Join-Path $PSScriptRoot "UpdateLauncher.cs"
    $setupExe = Join-Path $ProjectRoot "Setup.exe"
    $appExe = Join-Path $ProjectRoot "LANShare.exe"
    $updateExe = Join-Path $ProjectRoot "Update.exe"
    $setupIcon = if (Test-Path (Join-Path $ProjectRoot "assets\setup.ico")) { Join-Path $ProjectRoot "assets\setup.ico" } else { $IconFile }
    $updateIcon = if (Test-Path (Join-Path $ProjectRoot "assets\update.ico")) { Join-Path $ProjectRoot "assets\update.ico" } else { $IconFile }

    if (Test-Path $setupCs) {
        try {
            & "$cscPath" /nologo /target:winexe /win32icon:"$setupIcon" /out:"$setupExe" "$setupCs" 2>$null
            if (Test-Path $setupExe) {
                Write-Host "Setup.exe ready with embedded installer icon." -ForegroundColor Green
            }
        } catch {}
    }
    if (Test-Path $appCs) {
        try {
            & "$cscPath" /nologo /target:winexe /win32icon:"$IconFile" /out:"$appExe" "$appCs" 2>$null
            if (Test-Path $appExe) {
                Write-Host "LANShare.exe ready with embedded application icon." -ForegroundColor Green
            }
        } catch {}
    }
    if (Test-Path $updateCs) {
        try {
            & "$cscPath" /nologo /target:winexe /win32icon:"$updateIcon" /out:"$updateExe" "$updateCs" 2>$null
            if (Test-Path $updateExe) {
                Write-Host "Update.exe ready with embedded updater icon." -ForegroundColor Green
            }
        } catch {}
    }
}

# Detect LAN IP
$LanScript = Join-Path $PSScriptRoot "detect-ip.ps1"
$LanIp = & powershell -NoProfile -ExecutionPolicy Bypass -File $LanScript
if (-not $LanIp) { $LanIp = "127.0.0.1" }

Write-Host "`n============================================================" -ForegroundColor Green
Write-Host "           LANShare Setup Completed Successfully!           " -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host "`nYou can start LANShare right now with a single click:"
Write-Host "  LANShare.exe (Recommended desktop launcher with icon)" -ForegroundColor Cyan
Write-Host "  Desktop shortcut 'LANShare'" -ForegroundColor Cyan
Write-Host "  scripts\start.bat`n" -ForegroundColor Cyan
Write-Host "Local URL: http://127.0.0.1:8080"
Write-Host "LAN URL:   http://${LanIp}:8080`n"
