#ifndef PackageDir
  #error PackageDir requerido
#endif
#ifndef OutputDir
  #error OutputDir requerido
#endif
[Setup]
AppId=Administracion360EDU
AppName=Administración360 EDU
AppVersion=1.0.0
AppPublisher=Administración360 EDU
DefaultDirName={localappdata}\Programs\Administracion360 EDU
DefaultGroupName=Administración360 EDU
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
AppMutex=Local\Administracion360EDU_Launcher
OutputDir={#OutputDir}
OutputBaseFilename=Administracion360_EDU_Setup_x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayName=Administración360 EDU
SetupLogging=yes
CloseApplications=no
RestartApplications=no
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
[Tasks]
Name: "desktopicon"; Description: "Crear acceso directo en el escritorio"; GroupDescription: "Accesos directos:"
[Files]
Source: "{#PackageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "datos-edu\*,test_*.py,__pycache__\*"
[Icons]
Name: "{group}\Administración360 EDU"; Filename: "{app}\Iniciar360.bat"; WorkingDir: "{app}"
Name: "{group}\Diagnóstico"; Filename: "{app}\Diagnostico360.bat"; WorkingDir: "{app}"
Name: "{userdesktop}\Administración360 EDU"; Filename: "{app}\Iniciar360.bat"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\Iniciar360.bat"; Description: "Abrir Administración360 EDU"; Flags: postinstall nowait skipifsilent shellexec
[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    if not SaveStringToFile(ExpandConstant('{app}\instalado.flag'), 'EDU', False) then
      RaiseException('No se pudo preparar la configuración de datos.');
end;
[UninstallDelete]
Type: files; Name: "{app}\instalado.flag"
