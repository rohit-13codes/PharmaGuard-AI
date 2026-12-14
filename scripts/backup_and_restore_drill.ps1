param(
    [Parameter(Mandatory = $true)]
    [ValidateSet("backup", "restore", "drill")]
    [string]$Mode,

    [string]$SqlitePath = "",
    [string]$BackupDir = "",
    [string]$RestoreTargetPath = ""
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not $BackupDir) {
    $BackupDir = Join-Path $RepoRoot "backups\latest"
}

function Invoke-Backup {
    param([string]$SourceDb, [string]$OutDir)
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $dbDest = Join-Path $OutDir "database.sqlite3"
    Copy-Item -LiteralPath $SourceDb -Destination $dbDest -Force

    $hash = (Get-FileHash -LiteralPath $dbDest -Algorithm SHA256).Hash.ToLower()
    $manifest = @{
        created_utc = (Get-Date).ToUniversalTime().ToString("o")
        source_db   = $SourceDb
        backup_file = "database.sqlite3"
        sha256      = $hash
        size_bytes  = (Get-Item -LiteralPath $dbDest).Length
    }
    $manifestPath = Join-Path $OutDir "backup_manifest.json"
    $manifest | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $manifestPath -Encoding UTF8
    Write-Host "Backup complete: $dbDest (SHA-256: $hash)"
    return $manifestPath
}

function Invoke-Restore {
    param([string]$InDir, [string]$DestDb)
    $manifestPath = Join-Path $InDir "backup_manifest.json"
    if (-not (Test-Path -LiteralPath $manifestPath)) {
        throw "Missing backup manifest: $manifestPath"
    }
    $manifest = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
    $backupFile = Join-Path $InDir $manifest.backup_file
    $actualHash = (Get-FileHash -LiteralPath $backupFile -Algorithm SHA256).Hash.ToLower()
    if ($actualHash -ne $manifest.sha256) {
        throw "Checksum mismatch during restore! Expected $($manifest.sha256), got $actualHash"
    }
    $parent = Split-Path -Parent $DestDb
    if ($parent) {
        New-Item -ItemType Directory -Force -Path $parent | Out-Null
    }
    Copy-Item -LiteralPath $backupFile -Destination $DestDb -Force
    Write-Host "Restore verified (SHA-256 matched): $DestDb"
}

if ($Mode -eq "backup") {
    if (-not $SqlitePath) { throw "-SqlitePath is required for backup mode." }
    Invoke-Backup -SourceDb $SqlitePath -OutDir $BackupDir | Out-Null
} elseif ($Mode -eq "restore") {
    if (-not $RestoreTargetPath) { throw "-RestoreTargetPath is required for restore mode." }
    Invoke-Restore -InDir $BackupDir -DestDb $RestoreTargetPath
} elseif ($Mode -eq "drill") {
    $drillRoot = Join-Path $RepoRoot ".drill_tmp"
    New-Item -ItemType Directory -Force -Path $drillRoot | Out-Null
    try {
        $srcDb = Join-Path $drillRoot "source.db"
        $restoredDb = Join-Path $drillRoot "restored.db"
        $drillBackup = Join-Path $drillRoot "backup"
        $py = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"

        & $py -c "import sqlite3; c=sqlite3.connect(r'$srcDb'); c.execute('CREATE TABLE drill_check(id INT, label TEXT)'); c.execute('INSERT INTO drill_check VALUES (?, ?)', (1, 'ok')); c.commit(); c.close()"
        Invoke-Backup -SourceDb $srcDb -OutDir $drillBackup | Out-Null
        Invoke-Restore -InDir $drillBackup -DestDb $restoredDb
        $row = & $py -c "import sqlite3; c=sqlite3.connect(r'$restoredDb'); print(c.execute('SELECT label FROM drill_check WHERE id=1').fetchone()[0]); c.close()"
        if ($row.Trim() -ne "ok") {
            throw "Drill verification failed: expected 'ok', got '$row'"
        }
        Write-Host "Backup/Restore drill PASSED cleanly."
    } finally {
        Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $drillRoot
    }
}
