; SeatOne 离线交易台安装脚本（Inno Setup 6）
#define MyAppName "SeatOne"
#define MyAppNameZh "SeatOne 离线交易台"
#define MyAppVersion "2.0.2"
#define MyAppPublisher "SeatOne"
#define MyAppExeName "SeatOne.exe"
#define MyAppId "{{671459B1-F57B-45A1-9567-CFC07C196298}"

[Setup]
AppId={#MyAppId}
AppName={#MyAppNameZh}
AppVersion={#MyAppVersion}
AppVerName={#MyAppNameZh} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=MIT License · 严格离线 · 零付费 API · 零实盘连接
VersionInfoVersion={#MyAppVersion}.0
VersionInfoDescription={#MyAppNameZh} 安装程序
VersionInfoProductName={#MyAppNameZh}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCompany={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\SeatOne
DefaultGroupName={#MyAppNameZh}
DisableProgramGroupPage=yes
DisableWelcomePage=no
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=SeatOne-Setup-{#MyAppVersion}
SetupIconFile=..\assets\seatone.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppNameZh}
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ShowLanguageDialog=no

[Languages]
Name: "chinese"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion isreadme
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppNameZh}"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--dashboard"; Comment: "严格离线 · 合成数据回放与只读仪表盘"
Name: "{autodesktop}\{#MyAppNameZh}"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--dashboard"; Comment: "严格离线 · 合成数据回放与只读仪表盘"; Tasks: desktopicon
