$Root = $PSScriptRoot
$env:AVIGILON_SIM_ROOT = $Root
Write-Host "Starting Avigilon RTSP & Access Control Simulator from $Root ..." -ForegroundColor Cyan
$mtx = Start-Process -FilePath (Join-Path $Root "bin\mediamtx.exe") -ArgumentList "`"$(Join-Path $Root 'deploy\windows\mediamtx.yml')`"" -PassThru -NoNewWindow
Start-Sleep -Seconds 1
Start-Process "http://127.0.0.1:8080"
try {
    & (Join-Path $Root "AvigilonSimOrchestrator.exe")
} finally {
    if ($mtx -and -not $mtx.HasExited) { Stop-Process -Id $mtx.Id -Force }
}