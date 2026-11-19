$ErrorActionPreference = "SilentlyContinue"
try {
    $mtx = Invoke-RestMethod -Uri "http://127.0.0.1:9997/v3/paths/list" -TimeoutSec 4
} catch {
    Restart-Service -Name "AvigilonSimMediaMTX" -Force
    Start-Sleep -Seconds 2
}
try {
    $health = Invoke-RestMethod -Uri "http://127.0.0.1:8080/healthz" -TimeoutSec 4
    if ($health.status -ne "ok") {
        Restart-Service -Name "AvigilonSimOrchestrator" -Force
    }
} catch {
    Restart-Service -Name "AvigilonSimOrchestrator" -Force
}