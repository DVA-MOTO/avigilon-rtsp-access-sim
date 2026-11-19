$Root = (Resolve-Path "$PSScriptRoot\..\..").Path
$portsFile = Join-Path $Root "data\active_ports.json"
$httpPort = 8080
if (Test-Path $portsFile) {
    try {
        $p = Get-Content $portsFile -Raw | ConvertFrom-Json
        if ($p.http_port) { $httpPort = $p.http_port }
    } catch {}
}
Start-Process "http://127.0.0.1:$httpPort"