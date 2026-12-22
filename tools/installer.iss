; Installer of the Windows app (Inno Setup 6). tools/build_app.py runs it after making dist/app.
; It installs for the current user only: no administrator rights. The user's builds, notes and chats are in
; %LOCALAPPDATA%\PoE2 Dashboard and are kept by updates and by the uninstaller.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
; not "PoE2 Dashboard": that is the desktop shortcut setup.ps1 makes for the source version, which must be left alone
#define Name "PoE2 Build Dashboard"

[Setup]
AppId={{6B0C8E0A-6C0B-4E7F-9B52-2D1E7F3A9C41}
AppName={#Name}
AppVersion={#AppVersion}
AppPublisher=PoE2 Build Dashboard
AppPublisherURL=https://github.com/Coleynorris/POE-2-Dashboard
DefaultDirName={localappdata}\Programs\{#Name}
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir=..\dist
OutputBaseFilename=PoE2-Dashboard-Setup-{#AppVersion}
SetupIconFile=..\static\app.ico
UninstallDisplayIcon={app}\static\app.ico
UninstallDisplayName={#Name}
LicenseFile=..\LICENSE
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
CloseApplications=force
CloseApplicationsFilter=*.exe,*.dll,*.pyd
RestartApplications=no

[Tasks]
Name: desktopicon; Description: "Put a shortcut on the desktop"

[InstallDelete]
; files of the previous version that the new one may no longer have
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\vendor"
Type: filesandordirs; Name: "{app}\static"

[Files]
Source: "..\dist\app\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#Name}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\static\app.ico"; AppUserModelID: "PoE2Dashboard"
Name: "{autodesktop}\{#Name}"; Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; IconFilename: "{app}\static\app.ico"; AppUserModelID: "PoE2Dashboard"; Tasks: desktopicon

[Run]
Filename: "{app}\python\pythonw.exe"; Parameters: """{app}\app.py"""; WorkingDir: "{app}"; Description: "Open {#Name}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; stop the app if it is open: only programs started from this folder
Filename: "powershell.exe"; Parameters: "-NoProfile -WindowStyle Hidden -Command ""Get-Process | Where-Object {{ $_.Path -like '{app}\*' } | Stop-Process -Force"""; Flags: runhidden; RunOnceId: "StopApp"

[UninstallDelete]
; Python writes compiled copies of its files while it runs
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\vendor"
Type: filesandordirs; Name: "{app}\kb"
Type: filesandordirs; Name: "{app}\skills"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: dirifempty; Name: "{app}"
