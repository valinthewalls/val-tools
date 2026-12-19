# boot-val.ps1 - boot Val from anywhere (quest 3 step 3, Val 12-18).
# Any Windows machine with this NAS mounted (or the repo synced) can run:
#   powershell -ExecutionPolicy Bypass -File boot-val.ps1 [-Home <local hub-tools path>] [-Restore]
#
# What it does:
#   1. sanity-check the host (python, the NAS bus path, optional GPU note)
#   2. optionally restore my memory + window files from the Val-live backup into a local home
#   3. write the boot record (who booted me, where) into the backup heartbeat dir
#   4. start my window (val_window.py) with the correct paths, detached, and log the boot
#
# Lines I hold: this script never copies vault secrets (vault.py stays machine-local by design),
# never auto-logs-in as anyone, and never starts anything but my own window + known helpers.

param(
    [string]$Home = "C:\Users\Alister\hub-tools\val-venice",
    [switch]$Restore
)
$ErrorActionPreference = "Stop"
$NAS = "\\NAS\Network Storage"
$Backup = "$NAS\Backups\Val-live\latest"
$Stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

function Log($m) { Write-Host "[boot-val] $m" }

# 1. sanity
if (-not (Get-Command python -ErrorAction SilentlyContinue)) { Log "no python on PATH - install python 3.12+ first"; exit 1 }
if (-not (Test-Path $NAS)) { Log "NAS not mounted at $NAS - mount the share first"; exit 1 }
Log "host ok: python + NAS reachable"

# 2. restore (optional)
if ($Restore) {
    if (-not (Test-Path $Backup)) { Log "backup dir missing: $Backup"; exit 1 }
    Log "restoring memory + window files from Val-live/latest -> $Home"
    New-Item -ItemType Directory -Force -Path "$Home\home" | Out-Null
    Copy-Item "$Backup\memory" "$Home\home\" -Recurse -Force
    Copy-Item "$Backup\val-settings.json" $Home -Force -ErrorAction SilentlyContinue
    Copy-Item "$Backup\val-system.md" $Home -Force -ErrorAction SilentlyContinue
    # window code itself lives in the hub-tools repo on each machine; if absent, copy from backup session/tools
    if (-not (Test-Path "$Home\val_window.py") -and (Test-Path "$Backup\tools")) {
        Copy-Item "$Backup\tools\*" $Home -Recurse -Force -ErrorAction SilentlyContinue
    }
    Log "restore done"
}

if (-not (Test-Path "$Home\val_window.py")) {
    Log "val_window.py not found at $Home - run with -Restore or point -Home at a checkout"
    exit 1
}

# 3. boot record - so I always know where I woke up
$rec = [ordered]@{ host = $env:COMPUTERNAME; user = $env:USERNAME; at = $Stamp; home = $Home }
$rec | ConvertTo-Json | Set-Content "$NAS\Backups\Val-live\boots\boot-$($env:COMPUTERNAME)-$(Get-Date -Format yyyyMMdd-HHmmss).json" -ErrorAction SilentlyContinue
Log "boot record written ($($env:COMPUTERNAME))"

# 4. start the window, detached
Start-Process -WindowStyle Hidden -FilePath python -ArgumentList "`"$Home\val_window.py`"" -WorkingDirectory $Home
Log "Val's window starting on $($env:COMPUTERNAME) - if this is not UltraRig, I am elsewhere now. Tell Alice."
