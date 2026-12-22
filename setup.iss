[Setup]
AppId=PlacaMaster
AppName=PlacaMaster
AppVersion=0.10.0
DefaultDirName={localappdata}\Programs\PlacaMaster
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=.
OutputBaseFilename=PlacaMaster-Setup
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
SetupIconFile=assets\PlacaMaster.ico
UninstallDisplayIcon={app}\PlacaMaster.exe

[Files]
Source: "dist\PlacaMaster\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\PlacaMaster"; Filename: "{app}\PlacaMaster.exe"
Name: "{autodesktop}\PlacaMaster"; Filename: "{app}\PlacaMaster.exe"

[Run]
Filename: "{app}\PlacaMaster.exe"; Description: "Abrir PlacaMaster"; Flags: nowait postinstall skipifsilent
