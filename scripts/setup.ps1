<#
.SYNOPSIS
  One-time (or repair) setup of OMNISCIENCE on this PC. Safe to run again at any time.

  1. Finds a suitable Python (3.11-3.13 preferred, 3.10 minimum); offers to install Python 3.12 with winget if none.
  2. Creates .venv, or rebuilds it if it was copied from another PC / is broken.
  3. Installs the pinned, tested package versions (requirements-lock.txt), falling back to requirements.txt.
  4. Verifies the installation.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Force      # always rebuild .venv
#>
param([switch]$Force, [switch]$NonInteractive)
$ErrorActionPreference = "Stop"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root
$venv = Join-Path $root ".venv"
$venvPy = Join-Path $venv "Scripts\python.exe"

function Say($msg, $color = "Gray") { Write-Host $msg -ForegroundColor $color }

function Get-PyVersion([string[]]$cmd) {
    # Returns [major, minor] or $null. Skips the Microsoft Store "python" stub, which opens the Store instead of running.
    try {
        $exe = $cmd[0]
        $resolved = (Get-Command $exe -ErrorAction Stop).Source
        if ($resolved -like "*\WindowsApps\*") { return $null }
        $args2 = @(); if ($cmd.Length -gt 1) { $args2 = $cmd[1..($cmd.Length - 1)] }
        $out = & $exe @args2 -c "import sys; print('%d %d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $p = "$out".Trim().Split(" ")
        return @([int]$p[0], [int]$p[1])
    } catch { return $null }
}

function Find-Python {
    $candidates = @(@("py", "-3.12"), @("py", "-3.13"), @("py", "-3.11"), @("py", "-3"), @("python"), @("python3"))
    foreach ($c in $candidates) {
        $v = Get-PyVersion $c
        if ($v -and $v[0] -eq 3 -and $v[1] -ge 10) { return @{ cmd = $c; ver = $v } }
    }
    return $null
}

function Test-Venv {
    if (-not (Test-Path $venvPy)) { return $false }
    try {
        & $venvPy -c "import omniscience, numpy, scipy, pandas, sklearn, yaml" 2>$null
        return ($LASTEXITCODE -eq 0)
    } catch { return $false }
}

Say "=== OMNISCIENCE setup ($root) ===" "Cyan"

if (-not $Force -and (Test-Venv)) {
    Say "Existing environment works - checking packages are up to date..." "Green"
} else {
    $py = Find-Python
    if (-not $py) {
        Say "No suitable Python (3.10+) was found on this PC." "Yellow"
        $winget = Get-Command winget -ErrorAction SilentlyContinue
        if ($winget -and -not $NonInteractive) {
            $ans = Read-Host "Install Python 3.12 now using winget (Microsoft's package manager)? [Y/n]"
            if ($ans -eq "" -or $ans -match "^[Yy]") {
                winget install --id Python.Python.3.12 -e --scope user --accept-package-agreements --accept-source-agreements
                $env:Path = [Environment]::GetEnvironmentVariable("Path", "User") + ";" + [Environment]::GetEnvironmentVariable("Path", "Machine")
                $py = Find-Python
            }
        }
        if (-not $py) {
            Say "Please install Python 3.12 from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then run this setup again." "Red"
            exit 1
        }
    }
    Say ("Using Python {0}.{1} ({2})" -f $py.ver[0], $py.ver[1], ($py.cmd -join " ")) "Green"
    if (Test-Path $venv) {
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        Say "Existing .venv is missing, broken or was copied from another PC - rebuilding it." "Yellow"
        try { Remove-Item -Recurse -Force $venv } catch { Rename-Item $venv "$venv.broken-$stamp" }
    }
    $exe = $py.cmd[0]; $pre = @(); if ($py.cmd.Length -gt 1) { $pre = $py.cmd[1..($py.cmd.Length - 1)] }
    & $exe @pre -m venv $venv
    if ($LASTEXITCODE -ne 0) { Say "Could not create the virtual environment." "Red"; exit 1 }
}

Say "Installing packages (first time can take a few minutes)..." "Cyan"
& $venvPy -m pip install --quiet --disable-pip-version-check --upgrade pip
& $venvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root "requirements-lock.txt")
if ($LASTEXITCODE -ne 0) {
    Say "Pinned versions are not available for this Python version - installing compatible versions instead." "Yellow"
    & $venvPy -m pip install --quiet --disable-pip-version-check -r (Join-Path $root "requirements.txt")
    if ($LASTEXITCODE -ne 0) { Say "Package installation failed (check the internet connection) and run setup again." "Red"; exit 1 }
}
& $venvPy -m pip install --quiet --disable-pip-version-check --no-deps -e $root
if ($LASTEXITCODE -ne 0) { Say "Installing OMNISCIENCE itself failed." "Red"; exit 1 }

if (-not (Test-Venv)) { Say "Verification failed: the environment cannot import OMNISCIENCE." "Red"; exit 1 }
& $venvPy -m omniscience status | Out-Null
if ($LASTEXITCODE -ne 0) { Say "Verification failed: 'omniscience status' did not run." "Red"; exit 1 }

$draws = & $venvPy -c "from omniscience.config import load_settings; from omniscience.pipeline import open_store; print(open_store(load_settings()).count())"
Say ""
Say "Setup complete." "Green"
if ([int]$draws -eq 0) {
    Say "The local database is empty. Open the dashboard and use 'Get started' to download the official archive," "Yellow"
    Say "or restore a backup from your other PC (Control centre > Backup & restore)." "Yellow"
} else {
    Say "Local database: $draws draws." "Green"
}
Say "Start the dashboard with:  Start OMNISCIENCE Dashboard.bat" "Cyan"
exit 0
