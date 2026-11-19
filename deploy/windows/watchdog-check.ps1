$ErrorActionPreference = "SilentlyContinue"
$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$portsFile = Join-Path $Root "data\active_ports.json"
$httpPort = 8080
$apiPort = 9997
if (Test-Path $portsFile) {
    $p = Get-Content $portsFile | ConvertFrom-Json
    if ($p.http_port) { $httpPort = $p.http_port }
    if ($p.mediamtx_api_port) { $apiPort = $p.mediamtx_api_port }
}
try {
    Invoke-RestMethod -Uri "http://127.0.0.1:$apiPort/v3/paths/list" -TimeoutSec 4 | Out-Null
} catch {
    Restart-Service -Name "AvigilonSimMediaMTX" -Force
    Start-Sleep -Seconds 2
}
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:$httpPort/healthz" -TimeoutSec 4
    if ($health.status -ne "ok") { Restart-Service -Name "AvigilonSimOrchestrator" -Force }
} catch {
    Restart-Service -Name "AvigilonSimOrchestrator" -Force
}