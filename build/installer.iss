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

[Files]
Source: "..\dist\AvigilonSimulator-Portable-win64\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Open Avigilon Simulator Web UI"; Filename: "http://127.0.0.1:8080"
Name: "{group}\Pico Hardware Bridge Firmware (.uf2)"; Filename: "{app}\bin"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\deploy\windows\install-services.ps1"" -InstallRoot ""{app}"""; StatusMsg: "Registering Windows Services, Firewall Rules, and 60s Watchdog..."; Flags: runhidden waituntilterminated
Filename: "http://127.0.0.1:8080"; Description: "Open Simulator Web UI in Browser"; Flags: shellexec postinstall skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\deploy\windows\uninstall-services.ps1"" -InstallRoot ""{app}"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveAvigilonSimServices"