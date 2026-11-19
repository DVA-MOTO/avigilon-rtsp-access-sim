param([string]$InstallRoot = (Resolve-Path "$PSScriptRoot\..\..").Path)
$ErrorActionPreference = "SilentlyContinue"
Unregister-ScheduledTask -TaskName "AvigilonSimWatchdog" -Confirm:$false
foreach ($svc in @("AvigilonSimOrchestrator", "AvigilonSimMediaMTX")) {
    $exe = Join-Path $InstallRoot "$svc.exe"
    if (Test-Path $exe) {
        & $exe stop
        & $exe uninstall
    }
}