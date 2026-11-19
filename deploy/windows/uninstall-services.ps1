param([string]$InstallRoot = (Resolve-Path "$PSScriptRoot\..\..").Path)
$ErrorActionPreference = "SilentlyContinue"

Unregister-ScheduledTask -TaskName "AvigilonSimWatchdog" -Confirm:$false
foreach ($svc in @("AvigilonSimOrchestrator", "AvigilonSimMediaMTX")) {
    $wrapperExe = Join-Path $InstallRoot "${svc}Service.exe"
    if (Test-Path $wrapperExe) {
        & $wrapperExe stop | Out-Null
        & $wrapperExe uninstall | Out-Null
    }
    sc.exe stop $svc | Out-Null
    sc.exe delete $svc | Out-Null
}

foreach ($proc in @("AvigilonSimTray.exe", "AvigilonSimOrchestratorService.exe", "AvigilonSimMediaMTXService.exe", "AvigilonSimOrchestrator.exe", "gst-launch-1.0.exe", "mediamtx.exe", "ffmpeg.exe")) {
    taskkill.exe /F /T /IM $proc 2>$null | Out-Null
}

foreach ($ruleName in @("AvigilonSim-WebUI", "AvigilonSim-RTSP", "AvigilonSim-RTP", "AvigilonSim-WebRTC", "AvigilonSim-WebRTC-UDP", "AvigilonSim-ONVIF")) {
    Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
}

Start-Sleep -Milliseconds 400
Remove-Item -Path (Join-Path $InstallRoot "*Service.exe") -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $InstallRoot "*Service.xml") -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $InstallRoot "AvigilonSimMediaMTX.*") -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $InstallRoot "AvigilonSimOrchestrator.xml") -Force -ErrorAction SilentlyContinue