$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

if (-not (Test-Path "$Root\frontend\dist\index.html")) {
    Write-Host "Building frontend..."
    Set-Location "$Root\frontend"
    npm run build
    Set-Location $Root
}

if (-not (Test-Path "$Root\node_modules\electron")) {
    Write-Host "Electron is not installed yet. Run 'npm install --save-dev electron' in the JARVIS root folder, or launch backend + frontend separately."
    exit 1
}

npx electron "$Root\electron\main.cjs"
