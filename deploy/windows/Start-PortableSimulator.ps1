param([switch]$DevMode)

$Root = if (Test-Path (Join-Path $PSScriptRoot "bin\mediamtx.exe")) {
    $PSScriptRoot
} else {
    (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
}
$env:AVIGILON_SIM_ROOT = $Root

$PyExe = if ($DevMode) { Join-Path $Root ".venv\Scripts\python.exe" } else { Join-Path $Root "AvigilonSimOrchestrator.exe" }
$resolveArgs = if ($DevMode) { @("-m", "orchestrator", "--resolve-ports") } else { @("--resolve-ports") }

$portsJson = & $PyExe @resolveArgs
$ports = $portsJson | ConvertFrom-Json

$env:AVIGILON_SIM_HTTP_PORT = "$($ports.http_port)"
$env:AVIGILON_SIM_RTSP_PORT = "$($ports.rtsp_port)"
$env:AVIGILON_SIM_WEBRTC_PORT = "$($ports.webrtc_port)"
$env:AVIGILON_SIM_MEDIAMTX_API_PORT = "$($ports.mediamtx_api_port)"

if ($ports.reassigned.PSObject.Properties.Count -gt 0) {
    Write-Host "Resolved host port conflicts automatically:" -ForegroundColor Yellow
    $ports.reassigned.PSObject.Properties | ForEach-Object {
        Write-Host ("  - {0}: {1} -> {2} ({3})" -f $_.Name, $_.Value.requested, $_.Value.assigned, $_.Value.conflict_owner) -ForegroundColor Yellow
    }
}

$mtxCfg = Join-Path $Root "data\mediamtx.runtime.yml"
$mtx = Start-Process -FilePath (Join-Path $Root "bin\mediamtx.exe") -ArgumentList "`"$mtxCfg`"" -PassThru -NoNewWindow

$orchArgs = if ($DevMode) { @("-m", "orchestrator") } else { @() }
$orch = Start-Process -FilePath $PyExe -ArgumentList $orchArgs -WorkingDirectory $Root -PassThru -NoNewWindow

$healthUrl = "http://127.0.0.1:$($ports.http_port)/healthz"
$uiUrl = "http://127.0.0.1:$($ports.http_port)"
$ready = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Milliseconds 300
    try {
        $res = Invoke-RestMethod -Uri $healthUrl -TimeoutSec 1
        if ($res.status -eq "ok") { $ready = $true; break }
    } catch {}
}

if ($ready) {
    Write-Host "Simulator READY -> Web UI: $uiUrl | RTSP Base: rtsp://127.0.0.1:$($ports.rtsp_port)" -ForegroundColor Green
    Start-Process $uiUrl
} else {
    Write-Host "Warning: Orchestrator did not respond on $healthUrl within 9s. Check logs\orchestrator.log" -ForegroundColor Red
}

try {
    Wait-Process -Id $orch.Id
} finally {
    if ($mtx -and -not $mtx.HasExited) { Stop-Process -Id $mtx.Id -Force }
}