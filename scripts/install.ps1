<#
.SYNOPSIS
    LANShare Installation & Setup Script.
.DESCRIPTION
    Sets up a project-local Python virtual environment, installs dependencies,
    initializes directories and configuration, and supports multi-boot Windows installations.
#>

[CmdletBinding()]
param(
    [string]$VenvName = ""
)

$ErrorActionPreference = "Stop"

$ProjectRoot = (Resolve-Path "$PSScriptRoot\..").Path
Set-Location $ProjectRoot

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "                 LANShare Setup & Installer                 " -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "Project Root: $ProjectRoot"

# 1. Locate Python 3
Write-Host "`n[1/5] Checking Python installation..." -ForegroundColor Yellow
$PythonCmd = $null

if (Get-Command "py" -ErrorAction SilentlyContinue) {
    $pyVer = & py -3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
    if ($pyVer) {
        $PythonCmd = "py -3"
        Write-Host "Found Python launcher (py -3): Version $pyVer" -ForegroundColor Green
    }
}

if (-not $PythonCmd -and (Get-Command "python" -ErrorAction SilentlyContinue)) {
    $pyVer = & python -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
    if ($pyVer) {
        $PythonCmd = "python"
        Write-Host "Found Python executable: Version $pyVer" -ForegroundColor Green
    }
}

if (-not $PythonCmd) {
    Write-Host "`n[ERROR] Python 3 was not found in PATH." -ForegroundColor Red
    Write-Host "Please install Python 3.8+ from https://www.python.org/downloads/ or run:" -ForegroundColor Yellow
    Write-Host "  winget install Python.Python.3.11" -ForegroundColor Gray
    Write-Host "Make sure to check 'Add Python to PATH' during installation." -ForegroundColor Yellow
    exit 1
}

# 2. Determine Virtual Environment Directory (Dual-Windows Safe)
Write-Host "`n[2/5] Configuring isolated virtual environment..." -ForegroundColor Yellow

if (-not $VenvName) {
    # Default to .venv or hostname-specific venv for dual-boot isolation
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

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment at $VenvPath..."
    if ($PythonCmd -eq "py -3") {
        & py -3 -m venv $VenvPath
    } else {
        & python -m venv $VenvPath
    }
    if (-not (Test-Path $VenvPython)) {
        Write-Host "[ERROR] Failed to create virtual environment." -ForegroundColor Red
        exit 1
    }
    Write-Host "Virtual environment created successfully." -ForegroundColor Green
} else {
    Write-Host "Virtual environment already exists." -ForegroundColor Green
}

# 3. Install Dependencies
Write-Host "`n[3/5] Installing dependencies from requirements.txt..." -ForegroundColor Yellow
$ReqFile = Join-Path $ProjectRoot "requirements.txt"
if (Test-Path $ReqFile) {
    & $VenvPython -m pip install --quiet --upgrade pip
    & $VenvPython -m pip install --quiet -r $ReqFile
    Write-Host "Dependencies installed successfully." -ForegroundColor Green
} else {
    Write-Host "[WARNING] requirements.txt not found, skipping package install." -ForegroundColor Yellow
}

# 4. Initialize Directories & Default Config
Write-Host "`n[4/5] Initializing application data directories..." -ForegroundColor Yellow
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
        auto_open_browser = $false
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
Write-Host "`n[5/5] Initializing SQLite database schema..." -ForegroundColor Yellow
& $VenvPython -c "from server.database import init_db; init_db(); print('SQLite database initialized successfully.')"

# Detect LAN IP
$LanScript = Join-Path $PSScriptRoot "detect-ip.ps1"
$LanIp = & powershell -NoProfile -ExecutionPolicy Bypass -File $LanScript
if (-not $LanIp) { $LanIp = "127.0.0.1" }

Write-Host "`n============================================================" -ForegroundColor Green
Write-Host "           LANShare Setup Completed Successfully!           " -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
Write-Host "`nYou can now start LANShare with a single command:"
Write-Host "  .\lanshare.ps1 start" -ForegroundColor Cyan
Write-Host "or:"
Write-Host "  start.bat`n" -ForegroundColor Cyan
Write-Host "Local URL: http://127.0.0.1:8080"
Write-Host "LAN URL:   http://${LanIp}:8080`n"
