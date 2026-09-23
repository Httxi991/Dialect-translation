param([Parameter(Mandatory=$true)][string]$Target)
$ErrorActionPreference = 'Stop'
$sourceRoot = $PSScriptRoot
$targetRoot = (Resolve-Path -LiteralPath $Target).Path
if (!(Test-Path -LiteralPath (Join-Path $targetRoot 'app.py'))) { throw 'Target must be the existing folder containing app.py.' }
if ($sourceRoot -eq $targetRoot) { throw 'Extract the update to a separate folder first.' }
# Stop Uvicorn before running this script. No database or .env is overwritten.
$backupRoot = Join-Path (Split-Path $targetRoot -Parent) ('mufassih-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff'))
New-Item -ItemType Directory -Path $backupRoot | Out-Null
foreach ($item in @('data','.env')) {
    $oldPath = Join-Path $targetRoot $item
    if (Test-Path -LiteralPath $oldPath) { Copy-Item -LiteralPath $oldPath -Destination $backupRoot -Recurse }
}
$folders = @('services','static','templates','tests','docs')
$rootFiles = @('app.py','requirements.txt','requirements-dev.txt','.env.example','.gitignore','README.md','START_VSCODE.txt','UPDATE_EXISTING.ps1')
$updates = Get-ChildItem -LiteralPath $sourceRoot -File -Recurse | Where-Object {
    $relative = $_.FullName.Substring($sourceRoot.Length + 1)
    $first = ($relative -split '[\\/]')[0]
    ($folders -contains $first -or $rootFiles -contains $relative) -and $relative -notmatch '__pycache__' -and $_.Extension -ne '.pyc'
}
foreach ($file in $updates) {
    $relative = $file.FullName.Substring($sourceRoot.Length + 1)
    $destination = Join-Path $targetRoot $relative
    if (Test-Path -LiteralPath $destination) {
        $backupFile = Join-Path $backupRoot $relative
        New-Item -ItemType Directory -Path (Split-Path $backupFile -Parent) -Force | Out-Null
        Copy-Item -LiteralPath $destination -Destination $backupFile
    }
    New-Item -ItemType Directory -Path (Split-Path $destination -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $file.FullName -Destination $destination -Force
}
Write-Host ('Update complete. Existing data and .env preserved. Backup: ' + $backupRoot)
Write-Host 'Restart the server from the original project folder. No real OpenAI connection was tested by this script.'
