; Inno Setup script for PyIDE (needs Inno Setup 6.1 or newer, for the download page).
; Compiling by hand uses the version below. the GitHub workflow passes its own:
;   iscc /DAppVersion=1.0.0 installer\pyide.iss
#ifndef AppVersion
  #define AppVersion "1.5.3"
#endif
; The Python that the installer offers to download when none is found on the computer.
#ifndef PyVersion
  #define PyVersion "3.12.8"
#endif

[Setup]
; Keep this GUID forever: it is how Windows recognises an upgrade of the same app.
AppId={{6E2B6C1A-3D54-4B0E-9B8F-5A7C2D41E9A3}
AppName=PyIDE
AppVersion={#AppVersion}
AppPublisher=PyIDE
DefaultDirName={autopf}\PyIDE
DefaultGroupName=PyIDE
SetupIconFile=..\assets\pyide.ico
WizardImageFile=..\assets\wizard_large.bmp
WizardSmallImageFile=..\assets\wizard_small.bmp
UninstallDisplayIcon={app}\PyIDE.exe
OutputDir=Output
OutputBaseFilename=PyIDE-Setup-{#AppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; Installs just for the current user, so no administrator password is needed.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DisableProgramGroupPage=yes

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"
; Only shown when no Python is found (see NeedsPython below). Ticked by default.
Name: "installpython"; Description: "Download and install &Python {#PyVersion} (recommended)"; GroupDescription: "Python was not found on this computer:"; Check: NeedsPython

[Files]
; dist\PyIDE is the PyInstaller output with the bundled Python in dist\PyIDE\python
Source: "..\dist\PyIDE\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\PyIDE"; Filename: "{app}\PyIDE.exe"
Name: "{group}\Uninstall PyIDE"; Filename: "{uninstallexe}"
Name: "{autodesktop}\PyIDE"; Filename: "{app}\PyIDE.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\PyIDE.exe"; Description: "Launch PyIDE"; Flags: nowait postinstall skipifsilent
Filename: "{app}\PyIDE.exe"; Flags: nowait runasoriginaluser; Check: WizardSilent

[Code]
const
  PyUrl = 'https://www.python.org/ftp/python/{#PyVersion}/python-{#PyVersion}-amd64.exe';

var
  DownloadPage: TDownloadWizardPage;
  PyChecked: Boolean;
  PyMissing: Boolean;
  PyDownloaded: Boolean;

{ Is a real Python 3 registered in Windows under this registry root? }
function RegistryHasPython(RootKey: Integer): Boolean;
var
  Names: TArrayOfString;
  I: Integer;
  Base, Path: String;
begin
  Result := False;
  if not RegGetSubkeyNames(RootKey, 'SOFTWARE\Python\PythonCore', Names) then
    Exit;
  for I := 0 to GetArrayLength(Names) - 1 do
  begin
    if Copy(Names[I], 1, 2) <> '3.' then
      Continue;
    Base := 'SOFTWARE\Python\PythonCore\' + Names[I] + '\InstallPath';
    if RegQueryStringValue(RootKey, Base, 'ExecutablePath', Path) and FileExists(Path) then
    begin
      Result := True;
      Exit;
    end;
    if RegQueryStringValue(RootKey, Base, '', Path) and FileExists(AddBackslash(Path) + 'python.exe') then
    begin
      Result := True;
      Exit;
    end;
  end;
end;

{ A python.exe on PATH, ignoring the Microsoft Store shortcut that only opens the Store. }
function PythonOnPath: Boolean;
var
  P: String;
begin
  P := FileSearch('python.exe', GetEnv('PATH'));
  Result := (P <> '') and (Pos('WindowsApps', P) = 0);
end;

function NeedsPython: Boolean;
begin
  if not PyChecked then
  begin
    PyMissing := not (RegistryHasPython(HKCU) or RegistryHasPython(HKLM) or PythonOnPath);
    PyChecked := True;
  end;
  Result := PyMissing;
end;

procedure InitializeWizard;
begin
  DownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing), SetupMessage(msgPreparingDesc), nil);
end;

{ Download Python when the user pressed Install and kept the Python box ticked. }
function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if (CurPageID = wpReady) and WizardIsTaskSelected('installpython') then
  begin
    PyDownloaded := False;
    DownloadPage.Clear;
    DownloadPage.Add(PyUrl, 'python-installer.exe', '');
    DownloadPage.Show;
    try
      try
        DownloadPage.Download;
        PyDownloaded := True;
      except
        if DownloadPage.AbortedByUser then
          Result := False
        else
          SuppressibleMsgBox('Python could not be downloaded:' + #13#10 + GetExceptionMessage + #13#10#13#10 +
            'PyIDE will still be installed and will use its built-in Python. ' +
            'You can install Python later from python.org.', mbError, MB_OK, IDOK);
      end;
    finally
      DownloadPage.Hide;
    end;
  end;
end;

{ Run the downloaded Python installer once PyIDE itself is in place. It is per-user: no admin password. }
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if (CurStep = ssPostInstall) and PyDownloaded then
  begin
    WizardForm.StatusLabel.Caption := 'Installing Python (a Python window will show its progress)...';
    if (not Exec(ExpandConstant('{tmp}\python-installer.exe'),
        '/passive InstallAllUsers=0 PrependPath=1 Include_launcher=1 Include_test=0 Shortcuts=0',
        '', SW_SHOWNORMAL, ewWaitUntilTerminated, ResultCode)) or (ResultCode <> 0) then
      SuppressibleMsgBox('The Python installer did not finish (code ' + IntToStr(ResultCode) + ').' + #13#10 +
        'PyIDE is installed and will use its built-in Python. You can install Python later from python.org.',
        mbInformation, MB_OK, IDOK);
  end;
end;
