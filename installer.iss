; ---------------------------------------------------------------------------
; BDSolutionsUSB 2.2 - Inno Setup 6/7
;
; Instalador para el paquete portatil en carpeta (PyInstaller onedir):
;   dist\BDSolutionsUSB\BDSolutionsUSB.exe
;   dist\BDSolutionsUSB\_internal\   (Python 3.15 + PyQt5 + openpyxl + datos)
;
; El equipo destino NO necesita Python, pip ni descargar dependencias:
; el interprete y todas las librerias viajan dentro del instalador.
;
; Instalacion por usuario (sin administrador) en
;   %LOCALAPPDATA%\Programs\BDSolutionsUSB
; Los datos del usuario (datos.bin, reparaciones.jsonl, licencia.dat) se
; guardan en %LOCALAPPDATA%\BDSolutionsUSB y no se borran al actualizar.
; ---------------------------------------------------------------------------
#define MyAppName "BDSolutionsUSB"
#define MyAppVersion "2.2"
#define MyAppPublisher "Yasoft Soluciones Seguras"
#define MyAppExeName "BDSolutionsUSB.exe"
#define MySourceDir "dist\BDSolutionsUSB"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-1234567890AB}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion=2.2.0.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Instalador de {#MyAppName} {#MyAppVersion}
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion=2.2.0.0
DefaultDirName={localappdata}\Programs\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
AllowNoIcons=yes
UsePreviousAppDir=yes
OutputDir=installer_output
OutputBaseFilename=BDSolutionsUSB_Setup_{#MyAppVersion}
SetupIconFile=BDSolutionsUSB.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} {#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Paquete completo: .exe + _internal (Python, PyQt5, openpyxl, idiomas, iconos, dbusb.db)
; y herramientas\ChipGenius (ChipGenius.exe + Chips.wdb)
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; La documentacion (LEEME.html, LICENSE) viaja dentro del paquete dist\BDSolutionsUSB

[InstallDelete]
; Limpieza de restos de versiones anteriores (una sola copia activa del runtime)
Type: filesandordirs; Name: "{app}\_internal"
Type: filesandordirs; Name: "{app}\idiomas"
Type: filesandordirs; Name: "{app}\iconos"
Type: files; Name: "{app}\dbusb.db"

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: files; Name: "{app}\BDSolutionsUSB.log"
Type: dirifempty; Name: "{app}"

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

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: string;
begin
  if CurUninstallStep = usUninstall then begin
    DataDir := ExpandConstant('{localappdata}') + '\BDSolutionsUSB';
    if DirExists(DataDir) then begin
      if MsgBox('Deseas borrar tambien los datos del usuario?' + #13#10 +
                DataDir + #13#10 + #13#10 +
                'Incluye datos.bin (base de datos), reparaciones.jsonl y licencia.dat.' + #13#10 +
                'Si eliges No, se conservaran para una futura reinstalacion.',
                mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
        DelTree(DataDir, True, True, True);
    end;
  end;
end;
