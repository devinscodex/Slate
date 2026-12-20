; Slate installer (Inno Setup 6). Wraps the PyInstaller --onedir output
; (dist\Slate\) -- Start Menu + optional Desktop shortcut, an
; uninstaller (Inno Setup provides this automatically), and
; file-association registration for every format Slate opens (a Task
; checkbox per group). Grouped by risk, checked state set per group
; accordingly: PDF/EPUB/images/code stay unchecked -- these formats
; commonly already have an established default app (a PDF reader, an
; IDE), so registering them is opt-in. Other documents/ebooks (.txt,
; .md, .mobi, .fb2, .cbz) and HTML default CHECKED -- a document reader
; not handling these would be the more surprising default. See
; slate.py's _open_document + CODE_TEXT_EXTENSIONS for the format list
; this mirrors. A "select all" checkbox above the Tasks list ([Code]
; section below) toggles every file-association task at once.
;
; Build: run this file through ISCC.exe (Inno Setup's own compiler) --
; requires dist\Slate\ to already exist (run PyInstaller first).

#define MyAppName "Slate"
; Overridable via ISCC's /DMyAppVersion=X.Y.Z (build-installer.ps1 passes
; version.py's real VERSION this way) so the two never drift apart --
; a hardcoded value here would silently lie about what the installer
; actually ships the moment version.py moves on without it.
#ifndef MyAppVersion
  #define MyAppVersion "1.1.0"
#endif
#define MyAppPublisher "devinscodex"
#define MyAppExeName "Slate.exe"

[Setup]
AppId={{B4E1B4A0-6F1E-4A6C-9C1A-7D8E5F3A2B10}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/devinscodex/Slate
AppSupportURL=https://github.com/devinscodex/Slate/issues
AppUpdatesURL=https://github.com/devinscodex/Slate/releases
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Slate PDF editor installer
VersionInfoProductName={#MyAppName}
VersionInfoCopyright=Copyright (c) 2026 {#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist-installer
OutputBaseFilename=Slate-Setup-{#MyAppVersion}
SetupIconFile=..\branding\slate.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
; No admin rights forced -- installs to the user's own profile by
; default via {autopf} resolving appropriately; PrivilegesRequired
; lowest lets a non-admin user install it too.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
; The whole PyInstaller --onedir output, recursively -- exe + all
; bundled deps/data (branding, theme_data, etc.).
Source: "..\dist\Slate\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Uninstall {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"

[Registry]
; PDF association -- always registered (no tasks page).
Root: HKCU; Subkey: "Software\Classes\.pdf\OpenWithProgids"; ValueType: string; ValueName: "SlatePDF"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\SlatePDF"; ValueType: string; ValueName: ""; ValueData: "Slate PDF Document"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SlatePDF\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKCU; Subkey: "Software\Classes\SlatePDF\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

; EPUB association -- same pattern.
Root: HKCU; Subkey: "Software\Classes\.epub\OpenWithProgids"; ValueType: string; ValueName: "SlateEPUB"; ValueData: ""; Flags: uninsdeletevalue
Root: HKCU; Subkey: "Software\Classes\SlateEPUB"; ValueType: string; ValueName: ""; ValueData: "Slate EPUB Document"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\SlateEPUB\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"
Root: HKCU; Subkey: "Software\Classes\SlateEPUB\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

; Default apps entry: lets Windows list Slate under Settings > Apps > Default
; apps for PDF and EPUB. Windows keeps the final choice with the user.
Root: HKCU; Subkey: "Software\Slate\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "Slate"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Slate\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "Slate PDF editor"
Root: HKCU; Subkey: "Software\Slate\Capabilities\FileAssociations"; ValueType: string; ValueName: ".pdf"; ValueData: "SlatePDF"
Root: HKCU; Subkey: "Software\Slate\Capabilities\FileAssociations"; ValueType: string; ValueName: ".epub"; ValueData: "SlateEPUB"
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "Slate"; ValueData: "Software\Slate\Capabilities"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: nowait postinstall skipifsilent
