# Daily encrypted, off-site, restore-verified backup of the CDSS database (DEC-100).
#
# One-time setup (run by the clinic's admin, in their own terminal):
#   1. & "C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql_config_editor.exe" set --login-path=client --host=127.0.0.1 --user=<backup user> --password
#      (stores the password obfuscated in %APPDATA%\MySQL\.mylogin.cnf; mysqldump reads it, nothing else needs it)
#   2. python scripts/db_backup.py keygen D:\cdss_keys\backup.key   (keep a second copy of this key off the machine)
#   3. powershell -ExecutionPolicy Bypass -File scripts/register_backup_task.ps1 -DbUser <backup user> -KeyFile D:\cdss_keys\backup.key -CopyTo "E:\OneDrive\cdss_backups"
# Test once without waiting for the schedule:  ... register_backup_task.ps1 -Run -DbUser ... -KeyFile ... -CopyTo ...
# Every run appends to backups\backup_log.txt; a failed verify makes the task's last result non-zero.
param(
    [Parameter(Mandatory)] [string]$DbUser,
    [Parameter(Mandatory)] [string]$KeyFile,
    [Parameter(Mandatory)] [string]$CopyTo,
    [string]$Database = "rag_healthcare",
    [string]$At = "02:00",
    [int]$Keep = 14,
    [switch]$Run
)
$Root = Split-Path $PSScriptRoot -Parent

if ($Run) {
    Set-Location $Root
    $env:DB_USER = $DbUser
    $Log = Join-Path $Root "backups\backup_log.txt"
    New-Item -ItemType Directory -Force (Split-Path $Log) | Out-Null
    "=== $(Get-Date -Format s) backup $Database" | Add-Content $Log
    python scripts/db_backup.py backup --db $Database --key-file $KeyFile --copy-to $CopyTo --keep $Keep 2>&1 | Add-Content $Log
    if ($LASTEXITCODE -ne 0) { "FAILED: backup exit $LASTEXITCODE" | Add-Content $Log; exit 1 }
    $Latest = Get-ChildItem "backups\$($Database)_*.sql.enc" | Sort-Object Name | Select-Object -Last 1
    python scripts/db_backup.py verify $Latest.FullName --key-file $KeyFile 2>&1 | Add-Content $Log
    if ($LASTEXITCODE -ne 0) { "FAILED: verify exit $LASTEXITCODE" | Add-Content $Log; exit 1 }
    exit 0
}

$TaskArgs = "-NoProfile -ExecutionPolicy Bypass -File `"$PSCommandPath`" -Run -DbUser $DbUser -KeyFile `"$KeyFile`" -CopyTo `"$CopyTo`" -Database $Database -Keep $Keep"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $TaskArgs -WorkingDirectory $Root
$Trigger = New-ScheduledTaskTrigger -Daily -At $At
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
Register-ScheduledTask -TaskName "CDSS database backup" -Action $Action -Trigger $Trigger -Settings $Settings -Force | Out-Null
Write-Output "Registered 'CDSS database backup' daily at $At. Check: Get-ScheduledTaskInfo 'CDSS database backup'"
