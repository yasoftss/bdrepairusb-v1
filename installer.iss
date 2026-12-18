; BDSolutionsUSB - Inno Setup 6
; Instalador para BDSolutionsUSB 2.1 portable (PyInstaller)
; Incluye el ejecutable portable con Python + PyQt5 y todas las dependencias embebidas.
#define MyAppName "BDSolutionsUSB"
#define MyAppVersion "2.1"
#define MyAppPublisher "Yasoft Soluciones Seguras"
#define MyAppExeName "BDSolutionsUSB.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-1234567890AB}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
AllowNoIcons=yes
OutputDir=installer_output
OutputBaseFilename=BDSolutionsUSB_Setup_{#MyAppVersion}
SetupIconFile=BDSolutionsUSB.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Ejecutable portable (incluye Python interpreter y dependencias PyQt5/OpenPyXL embebidas)
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; Datos de la aplicacion (idiomas, iconos, base de datos)
Source: "idiomas\*"; DestDir: "{app}\idiomas"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "iconos\*"; DestDir: "{app}\iconos"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "dbusb.db"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  DataDir, OldDataBin, NewDataBin: string;
begin
  if CurStep = ssInstall then begin
    // Crear carpeta de datos del usuario (%LOCALAPPDATA%\BDSolutionsUSB)
    DataDir := ExpandConstant('{localappdata}') + '\BDSolutionsUSB';
    if not DirExists(DataDir) then
      CreateDir(DataDir);

    // Migracion: si existe datos.bin viejo junto al .exe (version anterior),
    // copiarlo a la nueva ubicacion para no perder datos del usuario.
    OldDataBin := ExpandConstant('{app}') + '\datos.bin';
    NewDataBin := DataDir + '\datos.bin';
    if FileExists(OldDataBin) and not FileExists(NewDataBin) then
      CopyFile(OldDataBin, NewDataBin, False);
  end;
end;

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  DataDir, OldDataBin, NewDataBin: string;
begin
  if CurStep = ssInstall then begin
    // Crear carpeta de datos del usuario (%LOCALAPPDATA%\BDSolutionsUSB)
    DataDir := ExpandConstant('{localappdata}') + '\BDSolutionsUSB';
    if not DirExists(DataDir) then
      CreateDir(DataDir);

    // Migracion: si existe datos.bin viejo junto al .exe (version anterior),
    // copiarlo a la nueva ubicacion para no perder datos del usuario.
    OldDataBin := ExpandConstant('{app}') + '\datos.bin';
    NewDataBin := DataDir + '\datos.bin';
    if FileExists(OldDataBin) and not FileExists(NewDataBin) then
      CopyFile(OldDataBin, NewDataBin, False);
  end;
end;