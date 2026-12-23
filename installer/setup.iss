; Sahab - installer (Inno Setup 6). Build: ISCC.exe installer\setup.iss
#define AppName "Sahab"
#define AppVer "2.3.0"
#define AppExe "Sahab.exe"
#define Dist "..\dist_od\Sahab"
#define Tools "..\dist\bin"
#define Ext "..\extension"

[Setup]
AppId={{5A4B7C21-9D3E-4F60-8B12-5A4AB0C10D01}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
SetupIconFile=icon.ico
WizardStyle=modern
WizardImageFile=wizard.bmp,wizard@2x.bmp
WizardSmallImageFile=small.bmp,small@2x.bmp
OutputDir=out
OutputBaseFilename=Sahab-Setup-{#AppVer}
Compression=lzma2/ultra64
SolidCompression=yes
LZMAUseSeparateProcess=yes
; per-user by default (no admin prompt, and yt-dlp can self-update inside the folder);
; the user can still pick "all users" from the standard dialog.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=auto
UsePreviousLanguage=no
DisableWelcomePage=no

[Languages]
Name: "arabic"; MessagesFile: "compiler:Languages/Arabic.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
arabic.TaskDesktop=إنشاء اختصار على سطح المكتب
arabic.TaskStartup=تشغيل سحاب تلقائيًا عند بدء تشغيل ويندوز
arabic.RunNow=تشغيل {#AppName} الآن
arabic.NoWebView=لم يُعثر على Microsoft Edge WebView2 Runtime، وهو مكوّن مطلوب لعرض واجهة البرنامج.%nيتوفر هذا المكوّن افتراضيًا في ويندوز 11 ومعظم أجهزة ويندوز 10. يمكنك متابعة التثبيت، وإذا لم يفتح البرنامج فثبّت المكوّن من موقع مايكروسوفت.
arabic.KeepData=هل تريد الاحتفاظ بالإعدادات وسجل التنزيلات؟%n(لا تُحذف الملفات المنزّلة في الحالتين.)
english.TaskDesktop=Create a desktop shortcut
english.TaskStartup=Start with Windows
english.RunNow=Launch {#AppName} now
english.NoWebView=Microsoft Edge WebView2 Runtime was not found; the app needs it to show its window.%nIt ships with Windows 11 and most Windows 10 PCs. You can continue, and if the app does not open, install it from Microsoft.
english.KeepData=Keep your settings and download history?%n(Your downloaded files are never deleted.)

[Tasks]
Name: "desktopicon"; Description: "{cm:TaskDesktop}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "{cm:TaskStartup}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Tools}\*"; DestDir: "{app}\bin"; Flags: ignoreversion
; browser extension (Load unpacked from {app}\extension); dev-only scripts stay out
Source: "{#Ext}\*"; DestDir: "{app}\extension"; Excludes: "make_icons.py,*.zip,__pycache__"; Flags: ignoreversion recursesubdirs createallsubdirs

[Registry]
; sahab:// protocol for the browser extension (per-user, no admin). Removed on uninstall.
Root: HKCU; Subkey: "Software\Classes\sahab"; ValueType: string; ValueName: ""; ValueData: "URL:Sahab Protocol"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\sahab"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\sahab\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"",0"
Root: HKCU; Subkey: "Software\Classes\sahab\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:RunNow}"; Flags: nowait postinstall skipifsilent

[InstallDelete]
Type: files; Name: "{group}\YouTube Downloader.lnk"
Type: files; Name: "{autodesktop}\YouTube Downloader.lnk"

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM yt-dlp.exe /IM ffmpeg.exe /IM {#AppExe}"; Flags: runhidden; RunOnceId: "KillApp"

[UninstallDelete]
; yt-dlp -U may leave .old/.new files beside the tool
Type: filesandordirs; Name: "{app}\bin"
Type: filesandordirs; Name: "{app}\extension"
Type: files; Name: "{app}\ipc.port"

[Code]
function WebView2Present(): Boolean;
var v: String;
begin
  Result := RegQueryStringValue(HKLM, 'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v)
         or RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v)
         or RegQueryStringValue(HKLM, 'SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', v);
  if Result then Result := (v <> '') and (v <> '0.0.0.0');
end;

function InitializeSetup(): Boolean;
begin
  Result := True;
  if not WebView2Present() then
    if WizardSilent() = False then
      MsgBox(CustomMessage('NoWebView'), mbInformation, MB_OK);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    if (not UninstallSilent()) and (MsgBox(CustomMessage('KeepData'), mbConfirmation, MB_YESNO) = IDNO) then
    begin
      DeleteFile(ExpandConstant('{app}\settings.json'));
      DeleteFile(ExpandConstant('{app}\archive.txt'));
      DeleteFile(ExpandConstant('{app}\history.json'));
      DeleteFile(ExpandConstant('{app}\ipc.port'));
      DelTree(ExpandConstant('{userappdata}\Sahab'), True, True, True);
      RemoveDir(ExpandConstant('{app}'));
    end;
end;
