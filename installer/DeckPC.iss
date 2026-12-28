#define AppName "Deck PC"
#define AppVersion "21.3.1"
#define AppPublisher "Deck PC"
#define AppExeName "DeckPC.exe"

[Setup]
AppId={{8F5B1C74-7C1A-4D3D-A1C5-DA4D9C5B0019}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={autopf}\Deck PC
DefaultGroupName=Deck PC
OutputDir=..\Output
OutputBaseFilename=DeckPC-Setup-v21.3.1
SetupIconFile=..\pc\deck.ico
UninstallDisplayIcon={app}\{#AppExeName}
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"; GroupDescription: "Atalhos:"; Flags: unchecked
Name: "autostart"; Description: "Iniciar o serviço do Deck automaticamente com o Windows"; GroupDescription: "Inicialização:"; Flags: checkedonce

[Files]
Source: "..\dist\DeckPC\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "register_startup.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "MicrosoftEdgeWebView2RuntimeInstallerX64.exe"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\Deck PC"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\deck.ico"
Name: "{group}\Desinstalar Deck PC"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Deck PC"; Filename: "{app}\{#AppExeName}"; IconFilename: "{app}\deck.ico"; Tasks: desktopicon

[Run]
Filename: "{tmp}\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"; Parameters: "/silent /install"; Flags: runhidden waituntilterminated ignoreerrors
Filename: "schtasks.exe"; Parameters: "/Delete /TN DeckPC /F"; Flags: runhidden; Tasks: not autostart
Filename: "netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Deck PC"""; Flags: runhidden
Filename: "netsh.exe"; Parameters: "advfirewall firewall add rule name=""Deck PC v21 - Rede local"" dir=in action=allow program=""{app}\{#AppExeName}"" protocol=TCP localport=8765 remoteip=localsubnet profile=any enable=yes"; Flags: runhidden waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\register_startup.ps1"""; Flags: runhidden waituntilterminated; Tasks: autostart
Filename: "{app}\{#AppExeName}"; Description: "Abrir Deck PC agora"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "taskkill.exe"; Parameters: "/F /IM DeckPC.exe"; Flags: runhidden
Filename: "schtasks.exe"; Parameters: "/Delete /TN DeckPC /F"; Flags: runhidden
Filename: "netsh.exe"; Parameters: "advfirewall firewall delete rule name=""Deck PC v21 - Rede local"""; Flags: runhidden

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  Exec(ExpandConstant('{sys}\schtasks.exe'), '/End /TN DeckPC', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM DeckPC.exe', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := '';
end;
