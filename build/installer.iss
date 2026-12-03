#define MyAppName "Avigilon RTSP & Access Control Simulator"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Avigilon Engineering Tools"
#define MyAppExeName "AvigilonSimOrchestrator.exe"

[Setup]
AppId={{8F4C2A91-6D13-4E9B-9B7A-3C1E8D5409A2}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\AvigilonSimulator
DefaultGroupName={#MyAppName}
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=AvigilonSimulator-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=..\assets\app_icon.ico
UninstallDisplayIcon={app}\assets\app_icon.ico
CloseApplications=force
CloseApplicationsFilter=*.exe

[Files]
Source: "..\dist\AvigilonSimulator-Portable-win64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Avigilon Simulator Service Tray"; Filename: "{app}\AvigilonSimTray.exe"
Name: "{group}\Open Avigilon Simulator Web UI"; Filename: "powershell.exe"; Parameters: "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""{app}\deploy\windows\Open-WebUI.ps1"""; IconFilename: "{app}\assets\app_icon.ico"
Name: "{group}\Pico Hardware Bridge Firmware (.uf2)"; Filename: "{app}\bin"
Name: "{group}\User & Hardware Setup Guide"; Filename: "{app}\docs\USER_GUIDE.md"
Name: "{commonstartup}\Avigilon Simulator Service Tray"; Filename: "{app}\AvigilonSimTray.exe"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\deploy\windows\install-services.ps1"" -InstallRoot ""{app}"""; StatusMsg: "Resolving free ports, configuring firewall, and starting Windows Services..."; Flags: runhidden waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""{app}\deploy\windows\Open-WebUI.ps1"""; Description: "Open Simulator Web UI in Browser"; Flags: postinstall skipifsilent
Filename: "{app}\AvigilonSimTray.exe"; Description: "Launch System Tray Service Controller"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\deploy\windows\uninstall-services.ps1"" -InstallRoot ""{app}"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveAvigilonSimServices"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\data"
Type: filesandordirs; Name: "{app}\logs"
Type: filesandordirs; Name: "{app}\media_library"
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}"

[Code]
procedure StopSimulatorProcesses();
var
  ResultCode: Integer;
begin
  Exec('sc.exe', 'stop AvigilonSimOrchestrator', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('sc.exe', 'stop AvigilonSimMediaMTX', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM AvigilonSimOrchestratorService.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM AvigilonSimMediaMTXService.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM AvigilonSimTray.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM AvigilonSimOrchestrator.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM gst-launch-1.0.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec('taskkill.exe', '/F /T /IM mediamtx.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Sleep(400);
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  StopSimulatorProcesses();
  Result := '';
end;

function InitializeUninstall(): Boolean;
begin
  StopSimulatorProcesses();
  Result := True;
end;