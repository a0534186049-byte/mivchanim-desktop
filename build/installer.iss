#ifndef AppVersion
  #if GetEnv("MIVCHANIM_APP_VERSION") != ""
    #define AppVersion GetEnv("MIVCHANIM_APP_VERSION")
  #else
    #define AppVersion "1.0.0"
  #endif
#endif
#define AppName "מבחנון"

[Setup]
; AppId and installation path must remain stable so upgrades replace the existing app.
AppId={{A2E9E3D7-6BA1-4E94-9F8B-1C3D6E7A4B52}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName}
UninstallDisplayName={#AppName}
AppPublisher=מבחנון
DefaultDirName={localappdata}\Programs\Mivchanim
UsePreviousAppDir=yes
DisableDirPage=auto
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
VersionInfoCompany=מבחנון
VersionInfoDescription=תוכנה ליצירה ולהדפסה של מבחנים מקובץ Excel

[Languages]
Name: "hebrew"; MessagesFile: "compiler:Languages\Hebrew.isl"

[Tasks]
Name: "desktopicon"; Description: "יצירת קיצור דרך בשולחן העבודה"; GroupDescription: "קיצורים:"

[Files]
Source: "..\dist\Mivchanim\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\Mivchanim.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\Mivchanim.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Mivchanim.exe"; Description: "הפעל את מבחנון"; Flags: nowait postinstall skipifsilent

[Code]
const
  WebView2ClientId = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}';
  WebView2BootstrapperUrl = 'https://go.microsoft.com/fwlink/p/?LinkId=2124703';
  WebView2BootstrapperName = 'MicrosoftEdgeWebview2Setup.exe';

function IsWebView2RuntimeInstalled(): Boolean;
var
  Version: String;
begin
  Result := False;
  Version := '';
  if RegQueryStringValue(HKLM64,
       'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WebView2ClientId,
       'pv', Version) then
    Result := (Version <> '') and (Version <> '0.0.0.0');

  if not Result then begin
    Version := '';
    if RegQueryStringValue(HKLM32,
         'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WebView2ClientId,
         'pv', Version) then
      Result := (Version <> '') and (Version <> '0.0.0.0');
  end;

  if not Result then begin
    Version := '';
    if RegQueryStringValue(HKCU,
         'SOFTWARE\Microsoft\EdgeUpdate\Clients\' + WebView2ClientId,
         'pv', Version) then
      Result := (Version <> '') and (Version <> '0.0.0.0');
  end;
end;

function InitializeSetup(): Boolean;
var
  InstallerPath: String;
  ResultCode: Integer;
begin
  Result := True;
  if IsWebView2RuntimeInstalled() then
    Exit;

  if MsgBox(
    'כדי להפעיל את מבחנון נדרש רכיב Microsoft Edge WebView2 Runtime.' + #13#10 +
    'הרכיב לא נמצא במחשב. ההתקנה תוריד אותו ממיקרוסופט, ולכן נדרש חיבור לאינטרנט.' + #13#10#13#10 +
    'להתקין את הרכיב עכשיו?',
    mbConfirmation, MB_YESNO) <> IDYES then begin
    MsgBox(
      'ההתקנה נעצרה. יש להתקין את Microsoft Edge WebView2 Runtime כדי להפעיל את מבחנון.',
      mbError, MB_OK);
    Result := False;
    Exit;
  end;

  try
    DownloadTemporaryFile(WebView2BootstrapperUrl, WebView2BootstrapperName, '', nil);
    InstallerPath := ExpandConstant('{tmp}\' + WebView2BootstrapperName);
    if not FileExists(InstallerPath) then
      RaiseException('קובץ ההתקנה של WebView2 לא ירד בהצלחה.');

    if not Exec(InstallerPath, '/silent /install', '', SW_SHOWNORMAL,
                ewWaitUntilTerminated, ResultCode) then
      RaiseException('לא ניתן להפעיל את מתקין WebView2.');

    if (ResultCode <> 0) and (ResultCode <> 3010) then
      RaiseException('מתקין WebView2 החזיר קוד שגיאה: ' + IntToStr(ResultCode));

    if not IsWebView2RuntimeInstalled() then
      RaiseException('WebView2 עדיין לא זוהה לאחר ההתקנה.');

  except
    MsgBox(
      'לא ניתן להתקין את Microsoft Edge WebView2 Runtime.' + #13#10 +
      'ייתכן שאין חיבור לאינטרנט או שההורדה נחסמה.' + #13#10#13#10 +
      'חבר את המחשב לאינטרנט, הפעל שוב את ההתקנה, או התקן את WebView2 Runtime באופן עצמאי.' + #13#10#13#10 +
      GetExceptionMessage(),
      mbError, MB_OK);
    Result := False;
  end;
end;
