<#
Sakshyam demo launcher (prototype, DATANYX'26).

  .\start-demo.ps1            # this laptop only:   console http://localhost:3000
  .\start-demo.ps1 -Lan       # share on the Wi-Fi: console http://<this-laptop-ip>:3000
  .\start-demo.ps1 -Dataset replayed_news -Weeks 52

Opens three windows: backend API (port 8000), data refresh (every 5 min) and the console (port 3000).
Close those windows (or press Ctrl+C in each) to stop. Run only ONE backend at a time: two backends would
overwrite each other's copy in Supabase.
#>
param(
    [switch]$Lan,
    [string]$Dataset = "MOCK",
    [int]$Weeks = 26
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Uvicorn = Join-Path $Backend ".venv\Scripts\uvicorn.exe"

if (-not (Test-Path $Uvicorn)) { throw "Backend environment missing. Run: cd backend; python -m venv .venv; .venv\Scripts\pip install -r requirements.txt" }
if (-not (Test-Path (Join-Path $Frontend "node_modules\next"))) { throw "Frontend dependencies missing. Run: cd frontend; npm ci" }
if (-not (Test-Path (Join-Path $Backend ".env"))) { throw "backend\.env missing. Copy backend\.env.example to backend\.env and fill it in." }

$HostIp = "localhost"
$Bind = "127.0.0.1"
if ($Lan) {
    $HostIp = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike "127.*" -and $_.IPAddress -notlike "169.254.*" -and $_.PrefixOrigin -ne "WellKnown" } | Select-Object -First 1).IPAddress
    if (-not $HostIp) { throw "No network address found. Are you connected to the Wi-Fi?" }
    $Bind = "0.0.0.0"
}
# Paths go into the command line of new PowerShell windows inside single quotes; double any apostrophe
# (this folder is literally named Datanyx'26).
function Q([string]$s) { "'" + ($s -replace "'", "''") + "'" }

$Api = "http://${HostIp}:8000"
$Console = "http://${HostIp}:3000"

# 1) Backend API. CORS_ORIGINS set here wins over backend\.env for this run.
$cors = "http://localhost:3000,$Console"
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "`$host.UI.RawUI.WindowTitle='Sakshyam API'; `$env:CORS_ORIGINS=$(Q $cors); Set-Location $(Q $Backend); & $(Q $Uvicorn) app.main:app --host $Bind --port 8000"
)

Write-Host "Waiting for the backend at $Api ..."
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-RestMethod "$Api/" -TimeoutSec 3 | Out-Null; $ok = $true; break } catch { Start-Sleep -Seconds 1 }
}
if (-not $ok) { Write-Warning "Backend did not answer yet. The console will use the last saved data (offline backup)." }

# 2) Data refresh: pulls /ui/data into frontend\src\lib\live-data.json now and every 5 minutes.
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "`$host.UI.RawUI.WindowTitle='Sakshyam data refresh'; `$env:SAKSHYAM_API=$(Q $Api); Set-Location $(Q $Frontend); npm run -s sync-data -- --dataset $Dataset --weeks $Weeks --watch 300"
)

# 3) Console (dev mode so refreshed data appears without a rebuild).
$hostArg = ""
if ($Lan) { $hostArg = "-H 0.0.0.0" }
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "`$host.UI.RawUI.WindowTitle='Sakshyam console'; `$env:NEXT_PUBLIC_SAKSHYAM_API=$(Q $Api); Set-Location $(Q $Frontend); npm run dev -- $hostArg"
)

Write-Host ""
Write-Host "Sakshyam is starting:" -ForegroundColor Green
Write-Host "  Console : $Console   (sign in as 'Crime Analyst' to review alerts)"
Write-Host "  API     : $Api/docs"
Write-Host "  Dataset : $Dataset ($Weeks weeks). Every record shows its data label (MOCK / replayed / live)."
if ($Lan) { Write-Host "  Others on the same Wi-Fi can open $Console" -ForegroundColor Yellow }
Write-Host "  Check   : backend\.venv\Scripts\python backend\scripts\smoke_test.py --api $Api"
