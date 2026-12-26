$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$OutZip = Join-Path (Split-Path -Parent $Root) "JARVIS-clean-$Timestamp.zip"
$TempDir = Join-Path $env:TEMP "jarvis-export-$Timestamp"

New-Item -ItemType Directory -Path $TempDir -Force | Out-Null

$ExcludeDirs = @(
    ".venv", "venv", "node_modules", "dist", "__pycache__",
    ".pytest_cache", ".git"
)
$ExcludeFiles = @(
    "*.db", "*.db.bak", "*.sqlite*", "*.log", "*.tmp", "*.bak",
    "*.pem", "*.key", ".env", ".env.local"
)

Get-ChildItem -Path $Root -Recurse -Force | ForEach-Object {
    $rel = $_.FullName.Substring($Root.Length).TrimStart("\")
    $parts = $rel.Split("\")
    foreach ($dir in $ExcludeDirs) {
        if ($parts -contains $dir) { return }
    }
    if ($_.PSIsContainer) { return }
    foreach ($pattern in $ExcludeFiles) {
        if ($_.Name -like $pattern) { return }
    }
    $dest = Join-Path $TempDir $rel
    New-Item -ItemType Directory -Path (Split-Path -Parent $dest) -Force | Out-Null
    Copy-Item $_.FullName $dest -Force
}

Compress-Archive -Path "$TempDir\*" -DestinationPath $OutZip -Force
Remove-Item -Path $TempDir -Recurse -Force
Write-Host "Created clean export: $OutZip"
