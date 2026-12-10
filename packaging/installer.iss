; SPDX-License-Identifier: GPL-3.0-or-later
; Copyright (C) 2026 GyraCore (see LICENSE)
;
; The installer wizard for Windows: the user downloads ONE .exe file, clicks it
; twice and goes through the wizard (welcome -> licence -> folder -> shortcuts ->
; install -> run). The installation is "for me", that is without administrator
; rights and without asking for a password.
;
; Buduje: packaging\build_windows.ps1 (albo ISCC.exe packaging\installer.iss).

#ifndef MyAppVersion
  #define MyAppVersion "0.0.0"
#endif
#define MyAppName "GyraCore Primer Design"
#define MyAppExeName "GyraCorePrimerDesign.exe"
#define MyAppPublisher "GyraCore"
#define MyAppURL "https://github.com/GyraCore/GyraCore-Primer-Design"

[Setup]
AppId={{8E3B2F41-5C0A-4D77-9A2E-1F7C6B0D94A3}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
AppCopyright=Copyright (C) 2026 {#MyAppPublisher}. GNU GPL v3.0 or later.
VersionInfoCompany={#MyAppPublisher}
VersionInfoProductName={#MyAppName}
VersionInfoCopyright=Copyright (C) 2026 {#MyAppPublisher}
VersionInfoVersion={#MyAppVersion}
; without administrator rights: the installation goes into the user's folder
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=..\LICENSE
InfoBeforeFile=..\packaging\before_install.txt
OutputDir=..\dist
OutputBaseFilename=GyraCore_Primer_Design-{#MyAppVersion}-setup
SetupIconFile=..\assets\primer_design_icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; the program is not signed with a certificate - Windows will show a warning
; SmartScreen; opisuje to README (sekcja „Instalacja”)

[Languages]
Name: "polski"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\GyraCorePrimerDesign\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppName}}"; \
    Flags: nowait postinstall skipifsilent

[UninstallDelete]
; the user data (the projects, the downloaded genomes, the settings) is NOT
; deleted: it lies in %LOCALAPPDATA%\GyraCore Primer Design and in %USERPROFILE%\.config
Type: filesandordirs; Name: "{app}\_internal\__pycache__"
