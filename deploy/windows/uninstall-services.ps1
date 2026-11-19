param([string]$InstallRoot = (Resolve-Path "$PSScriptRoot\..\..").Path)
$ErrorActionPreference = "SilentlyContinue"

# 1. Remove scheduled watchdog task
Unregister-ScheduledTask -TaskName "AvigilonSimWatchdog" -Confirm:$false

# 2. Stop & uninstall WinSW Windows Services
foreach ($svc in @("AvigilonSimOrchestrator", "AvigilonSimMediaMTX")) {
    $exe = Join-Path $InstallRoot "$svc.exe"
    if (Test-Path $exe) {
        & $exe stop | Out-Null
        & $exe uninstall | Out-Null
    }
    sc.exe stop $svc | Out-Null
    sc.exe delete $svc | Out-Null
}

# 3. Terminate Tray Controller, Orchestrator, MediaMTX, and GStreamer workers so zero file locks remain
foreach ($proc in @("AvigilonSimTray.exe", "AvigilonSimOrchestrator.exe", "gst-launch-1.0.exe", "mediamtx.exe", "ffmpeg.exe")) {
    taskkill.exe /F /T /IM $proc 2>$null | Out-Null
}

# 4. Remove Windows Defender Firewall rules created during installation
foreach ($ruleName in @("AvigilonSim-WebUI", "AvigilonSim-RTSP", "AvigilonSim-RTP", "AvigilonSim-WebRTC", "AvigilonSim-WebRTC-UDP", "AvigilonSim-ONVIF")) {
    Remove-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
}

# 5. Clean up generated WinSW wrapper binaries, XML configs, and WinSW service logs
Start-Sleep -Milliseconds 400
Remove-Item -Path (Join-Path $InstallRoot "AvigilonSimMediaMTX.*") -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $InstallRoot "AvigilonSimOrchestrator.xml") -Force -ErrorAction SilentlyContinue
Remove-Item -Path (Join-Path $InstallRoot "AvigilonSimOrchestrator*.log") -Force -ErrorAction SilentlyContinue