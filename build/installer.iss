#define AppVersion "1.0.0"
#define AppName "מערכת מבחנים"

[Setup]
AppId={{A2E9E3D7-6BA1-4E94-9F8B-1C3D6E7A4B52}
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=מערכת מבחנים
DefaultDirName={localappdata}\Programs\Mivchanim
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
OutputDir=..\dist\installer
OutputBaseFilename=Mivchanim-Setup
SetupIconFile=..\assets\mivchanim.ico
UninstallDisplayIcon={app}\Mivchanim.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
Uninstallable=yes
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany=מערכת מבחנים
VersionInfoDescription=תוכנה ליצירה ולהדפסה של מבחנים מקובץ Excel

[Languages]
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"

[Tasks]
Name: "desktopicon"; Description: "יצירת קיצור דרך בשולחן העבודה"; GroupDescription: "קיצורי דרך:"

[Files]
Source: "..\dist\Mivchanim\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Mivchanim.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Mivchanim.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Mivchanim.exe"; Description: "הפעל את מערכת המבחנים"; Flags: nowait postinstall skipifsilent
