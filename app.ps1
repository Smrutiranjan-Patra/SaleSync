# Start, stop and inspect the SaleSync services (Windows).
# Run setup.ps1 once first.
#
#   powershell -ExecutionPolicy Bypass -File .\app.ps1 <command> [service]

param(
    [Parameter(Position = 0)][string]$Command = 'help',
    [Parameter(Position = 1)][string]$Service
)

Set-Location -Path $PSScriptRoot

function Fail($m) { Write-Host "[x] $m" -ForegroundColor Red; exit 1 }

function Show-Usage {
    Write-Host @"
Usage: .\app.ps1 <command> [service]

  start            Start all services (database, mail, API, web app)
  stop             Stop all services (data is kept)
  restart          Stop, then start
  status           Show services, their health and the URLs
  logs [service]   Follow logs (services: frontend, backend, db, mailpit)
  test             Run the automated backend tests
  rebuild          Rebuild images after code changes, then start
  reset            Stop and DELETE all data, then start fresh with demo data

Full guide: SETUP.md
"@
}

if ($Command -in @('help', '-h', '--help')) { Show-Usage; exit 0 }

if (-not (Test-Path .env)) { Fail "No .env found. Run setup.ps1 first." }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Fail "Docker is not installed. Run setup.ps1 first." }
docker info *> $null
if ($LASTEXITCODE -ne 0) { Fail "Docker is not running. Start Docker Desktop and try again." }

function Get-EnvVal($key, $default) {
    $line = Get-Content .env | Where-Object { $_ -match "^$key=" } | Select-Object -Last 1
    if ($line) { return $line.Substring($key.Length + 1) } else { return $default }
}
$FrontendPort = Get-EnvVal 'FRONTEND_PORT' 3000
$BackendPort = Get-EnvVal 'BACKEND_PORT' 8000
$MailPort = Get-EnvVal 'MAILPIT_UI_PORT' 8025

function Show-Urls {
    Write-Host @"

  Web app        http://localhost:$FrontendPort
  API docs       http://localhost:$BackendPort/docs
  Email inbox    http://localhost:$MailPort
"@
}

function Test-Url($url) {
    try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 *> $null; return $true } catch { return $false }
}

function Wait-Ready {
    Write-Host -NoNewline "Waiting for the application"
    for ($i = 0; $i -lt 90; $i++) {
        if ((Test-Url "http://localhost:$BackendPort/api/health") -and (Test-Url "http://localhost:$FrontendPort/")) {
            Write-Host ""; Write-Host "Application is running." -ForegroundColor Green; Show-Urls; return
        }
        Write-Host -NoNewline "."; Start-Sleep 2
    }
    Write-Host ""
    Fail "Services did not become ready. Check: .\app.ps1 logs"
}

function Start-App { docker compose up -d; if ($LASTEXITCODE -ne 0) { Fail "Could not start services." }; Wait-Ready }

switch ($Command) {
    'start'   { Start-App }
    'stop'    { docker compose stop; Write-Host "Stopped. Data is kept; run .\app.ps1 start to resume." -ForegroundColor Green }
    'restart' { docker compose stop; Start-App }
    'status'  { docker compose ps; Show-Urls }
    'logs'    { if ($Service) { docker compose logs -f --tail=100 $Service } else { docker compose logs -f --tail=100 } }
    'test'    { docker compose run --rm backend pytest; exit $LASTEXITCODE }
    'rebuild' { docker compose up -d --build; if ($LASTEXITCODE -ne 0) { Fail "Build failed." }; Wait-Ready }
    'reset'   {
        $reply = Read-Host "This deletes ALL orders, products and users and reloads demo data. Continue? [y/N]"
        if ($reply -notmatch '^[Yy]$') { Write-Host "Cancelled."; exit 0 }
        docker compose down -v; Start-App
    }
    default   { Show-Usage; Fail "Unknown command: $Command" }
}
