param(
  [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$StaticRoot = Join-Path $Root "tmp\static"
New-Item -ItemType Directory -Force -Path $StaticRoot | Out-Null

$Links = @{
  "landing"   = Join-Path $Root "apps\landing\static"
  "dashboard" = Join-Path $Root "apps\dashboard\dist"
  "universe"  = Join-Path $Root "apps\landing-3d\dist"
}

foreach ($name in $Links.Keys) {
  $dest = Join-Path $StaticRoot $name
  if (!(Test-Path $dest) -and (Test-Path $Links[$name])) {
    cmd /c mklink /J $dest $Links[$name] | Out-Null
  }
}

$env:PAYKAVACH_UNIFIED = "1"
$env:PAYKAVACH_STATIC_DIR = $StaticRoot
$env:PYTHONPATH = "$(Join-Path $Root 'services\engine\backend\src');$(Join-Path $Root 'services')"
$env:ECOSYSTEM_API_URL = "http://127.0.0.1:$Port"

Write-Host "Starting PayKavach unified server on http://127.0.0.1:$Port ..." -ForegroundColor Cyan
python -m uvicorn main:app --app-dir services/engine/backend/src --host 127.0.0.1 --port $Port
