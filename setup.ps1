# One-time setup for SaleSync (Windows).
#
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1
#   powershell -ExecutionPolicy Bypass -File .\setup.ps1 -WithTests
#
# Safe to run again: an existing .env is kept and only missing pieces are fixed.

param([switch]$WithTests)

$ErrorActionPreference = 'Stop'
Set-Location -Path $PSScriptRoot

function Step($m) { Write-Host ""; Write-Host "==> $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "  [ok] $m" -ForegroundColor Green }
function Warn($m) { Write-Host "  [!] $m" -ForegroundColor Yellow }
function Fail($m) { Write-Host "  [x] $m" -ForegroundColor Red; Write-Host "  See SETUP.md, section 7 (Troubleshooting)."; exit 1 }

function Test-Cmd($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
function Test-DockerRunning { docker info *> $null; return ($LASTEXITCODE -eq 0) }

# ---------- 1. Docker ----------
Step "Checking Docker"

if (-not (Test-Cmd docker)) {
    if (Test-Cmd winget) {
        $reply = Read-Host "  Docker is not installed. Install Docker Desktop with winget now? [y/N]"
        if ($reply -match '^[Yy]$') {
            winget install -e --id Docker.DockerDesktop --accept-package-agreements --accept-source-agreements
            Warn "Docker Desktop was installed. Start it once (and restart Windows if it asks), then re-run this script."
            exit 0
        }
    }
    Fail "Docker Desktop is required: https://docs.docker.com/desktop/install/windows-install/ - install it and re-run setup.ps1"
}
Ok "Docker installed: $(docker --version)"

if (-not (Test-DockerRunning)) {
    $exe = Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe'
    if (Test-Path $exe) {
        Warn "Docker is not running; starting Docker Desktop..."
        Start-Process $exe
    }
    Write-Host -NoNewline "  waiting for Docker"
    for ($i = 0; $i -lt 90 -and -not (Test-DockerRunning); $i++) { Write-Host -NoNewline "."; Start-Sleep 2 }
    Write-Host ""
    if (-not (Test-DockerRunning)) { Fail "Docker is not running. Start Docker Desktop and re-run setup.ps1" }
}
Ok "Docker engine is running"

docker compose version *> $null
if ($LASTEXITCODE -ne 0) { Fail "Docker Compose v2 is missing. Update Docker Desktop." }
Ok "Compose available"

# ---------- 2. Configuration ----------
Step "Configuring .env"

function Get-EnvVal($key) {
    $line = Get-Content .env | Where-Object { $_ -match "^$key=" } | Select-Object -Last 1
    if ($line) { return $line.Substring($key.Length + 1) } else { return '' }
}
function Set-EnvVal($key, $value) {
    $lines = @(Get-Content .env)
    $found = $false
    $lines = $lines | ForEach-Object { if ($_ -match "^$key=") { $found = $true; "$key=$value" } else { $_ } }
    if (-not $found) { $lines += "$key=$value" }
    # Write without BOM so docker compose reads it correctly
    [System.IO.File]::WriteAllLines((Join-Path $PSScriptRoot '.env'), [string[]]$lines)
}

if (-not (Test-Path .env)) { Copy-Item .env.example .env; Ok "Created .env from .env.example" }
else { Ok "Keeping existing .env" }

$secret = Get-EnvVal 'JWT_SECRET'
if (-not $secret -or $secret.StartsWith('replace-with') -or $secret.Length -lt 32) {
    $bytes = New-Object byte[] 32
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    Set-EnvVal 'JWT_SECRET' (($bytes | ForEach-Object { $_.ToString('x2') }) -join '')
    Ok "Generated a random JWT_SECRET"
}

function Test-PortInUse($port) {
    try { $c = New-Object System.Net.Sockets.TcpClient; $c.Connect('127.0.0.1', [int]$port); $c.Close(); return $true }
    catch { return $false }
}

$running = (docker compose ps -q 2>$null)
if ($running) {
    Ok "Services already running; keeping configured ports"
} else {
    $defaults = [ordered]@{ FRONTEND_PORT = 3000; BACKEND_PORT = 8000; MAILPIT_UI_PORT = 8025; MYSQL_HOST_PORT = 3307 }
    foreach ($key in $defaults.Keys) {
        $port = Get-EnvVal $key
        if (-not $port) { $port = $defaults[$key] }
        $original = [int]$port; $port = [int]$port
        while (Test-PortInUse $port) { $port++ }
        if ($port -ne $original) { Warn "Port $original ($key) is in use; using $port instead" }
        Set-EnvVal $key $port
    }
}
$FrontendPort = Get-EnvVal 'FRONTEND_PORT'; $BackendPort = Get-EnvVal 'BACKEND_PORT'; $MailPort = Get-EnvVal 'MAILPIT_UI_PORT'
Set-EnvVal 'FRONTEND_URL' "http://localhost:$FrontendPort"
Ok "Ports: app $FrontendPort, API $BackendPort, mail $MailPort, MySQL $(Get-EnvVal 'MYSQL_HOST_PORT')"

# ---------- 3. Build & start ----------
$ErrorActionPreference = 'Continue'   # docker writes progress to stderr
Step "Building images (first run downloads ~1 GB and takes a few minutes)"
docker compose build
if ($LASTEXITCODE -ne 0) { Fail "Build failed (see above)." }

Step "Starting services"
docker compose up -d
if ($LASTEXITCODE -ne 0) { Fail "Could not start services (see above)." }

function Wait-Url($name, $url, $tries) {
    Write-Host -NoNewline "  waiting for $name"
    for ($i = 0; $i -lt $tries; $i++) {
        try { Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 3 *> $null; Write-Host ""; Ok "$name is up"; return $true }
        catch { Write-Host -NoNewline "."; Start-Sleep 2 }
    }
    Write-Host ""; return $false
}

if (-not (Wait-Url "API" "http://localhost:$BackendPort/api/health" 120)) {
    docker compose logs --tail=40 backend db
    Fail "The API did not start. See the logs above, or run: .\app.ps1 logs"
}
if (-not (Wait-Url "web app" "http://localhost:$FrontendPort/" 60)) { Fail "The web app did not start. Run: .\app.ps1 logs frontend" }

# ---------- 4. Tests (optional) ----------
if ($WithTests) {
    Step "Running the automated tests"
    docker compose run --rm backend pytest
    if ($LASTEXITCODE -ne 0) { Fail "Some tests failed (see above)." }
    Ok "All tests passed"
}

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host @"

  Web app        http://localhost:$FrontendPort
  API docs       http://localhost:$BackendPort/docs
  Email inbox    http://localhost:$MailPort

  Demo logins
    Admin     admin@example.com     Admin@123
    Manager   manager@example.com   Manager@123
    Sales     sales@example.com     Sales@123

  Start / stop later with:  .\app.ps1 start | stop | restart | status | logs | test
  Test walkthrough & help:  SETUP.md
"@
