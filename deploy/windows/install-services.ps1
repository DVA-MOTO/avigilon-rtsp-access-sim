param([string]$InstallRoot = (Resolve-Path "$PSScriptRoot\..\..").Path)
$ErrorActionPreference = "Stop"

powercfg /change standby-timeout-ac 0 | Out-Null
powercfg /change hibernate-timeout-ac 0 | Out-Null

$rules = @(
    @{ Name = "AvigilonSim-WebUI"; Proto = "TCP"; Port = "8080" },
    @{ Name = "AvigilonSim-RTSP"; Proto = "TCP"; Port = "8554" },
    @{ Name = "AvigilonSim-RTP"; Proto = "UDP"; Port = "8000-8001" },
    @{ Name = "AvigilonSim-WebRTC"; Proto = "TCP"; Port = "8889" },
    @{ Name = "AvigilonSim-ONVIF"; Proto = "UDP"; Port = "3702" }
)
foreach ($r in $rules) {
    if (-not (Get-NetFirewallRule -DisplayName $r.Name -ErrorAction SilentlyContinue)) {
        New-NetFirewallRule -DisplayName $r.Name -Direction Inbound -Action Allow -Protocol $r.Proto -LocalPort $r.Port | Out-Null
    }
}

$winsw = Join-Path $InstallRoot "bin\WinSW-x64.exe"
foreach ($svc in @("AvigilonSimMediaMTX", "AvigilonSimOrchestrator")) {
    $targetExe = Join-Path $InstallRoot "$svc.exe"
    $targetXml = Join-Path $InstallRoot "$svc.xml"
    Copy-Item $winsw $targetExe -Force
    Copy-Item (Join-Path $InstallRoot "deploy\windows\$svc.xml") $targetXml -Force
    & $targetExe stop 2>$null
    & $targetExe uninstall 2>$null
    & $targetExe install
    & $targetExe start
}

$wdScript = Join-Path $InstallRoot "deploy\windows\watchdog-check.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$wdScript`""
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
$principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName "AvigilonSimWatchdog" -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null