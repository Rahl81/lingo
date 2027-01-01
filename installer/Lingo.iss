; File di installazione di Lingo (Inno Setup 6). Si crea con: python tools/make_installer.py
; Installa solo per l'utente, in una cartella dove il programma puo' scrivere (dizionari e aggiornamenti).
#ifndef Version
  #error Usa tools/make_installer.py
#endif

[Setup]
AppId={{B7D2F0A4-6C1E-4B8E-9E57-2F6A1C4D8A31}
AppName=Lingo - Sims 4 Translator
AppVersion={#Version}
AppVerName=Lingo - Sims 4 Translator {#Version}
AppPublisher=Rahl81
AppPublisherURL=https://github.com/Rahl81/lingo
DefaultDirName={localappdata}\Programs\Lingo
DisableProgramGroupPage=yes
DisableDirPage=no
UsePreviousAppDir=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=Lingo - Sims 4 Translator
UninstallDisplayIcon={app}\Lingo.exe
LicenseFile={#Source}\LICENSE
OutputDir={#Output}
OutputBaseFilename=Lingo-{#Version}-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Lingo nelle schermate: grande all'inizio e alla fine, la testa in alto nelle altre
DisableWelcomePage=no
WizardImageFile=images\wizard-100.bmp,images\wizard-150.bmp,images\wizard-200.bmp,images\wizard-250.bmp
WizardSmallImageFile=images\small-100.bmp,images\small-150.bmp,images\small-200.bmp,images\small-250.bmp
CloseApplications=yes

[Languages]
Name: "it"; MessagesFile: "compiler:Languages\Italian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
it.BackupTitle=Copia di sicurezza
it.BackupText=Lingo può salvare da solo una copia di dizionari, glossario e regole quando lo chiudi.
it.BackupAsk=Scegli se vuoi la copia di sicurezza:
it.BackupYes=Sì, salva una copia in una cartella (consigliato)
it.BackupNo=No, per ora (si può attivare dopo, nelle Opzioni)
it.BackupDir=Scegli una cartella fuori da quella del programma:
it.BadDir=Scegli una cartella vuota, oppure quella di una installazione di Lingo: questa contiene altri file.
it.NoWrite=In questa cartella Lingo non potrebbe salvare i suoi file. Scegline un'altra.
it.BackupInside=La cartella della copia deve stare fuori da quella del programma.
it.Taskbar=Per tenerlo sulla barra delle applicazioni: avvialo, poi clic destro sulla sua icona e "Aggiungi alla barra delle applicazioni".
it.KeepData=Vuoi conservare i tuoi dizionari, il glossario, le regole e le impostazioni?%n%nSì: restano nella cartella del programma e li ritrovi se reinstalli Lingo lì.%nNo: vengono cancellati per sempre.
it.DeleteCopies=Vuoi cancellare anche le copie di sicurezza in questa cartella?%n%n%1%n%nConsiglio: No.
en.StartMenuIcon=Add Lingo to the Windows Start menu
it.StartMenuIcon=Aggiungi Lingo al menu Start di Windows
en.OpenWith=Open with Lingo
it.OpenWith=Apri con Lingo
en.OpenWithTask=Add "Open with Lingo" to the right-click menu of mod files
it.OpenWithTask=Aggiungi "Apri con Lingo" al tasto destro sui file dei mod
en.OpenWithGroup=Right-click menu:
it.OpenWithGroup=Menu del tasto destro:
en.BackupTitle=Safety copy
en.BackupText=Lingo can save a copy of dictionaries, glossary and rules by itself when you close it.
en.BackupAsk=Choose whether you want the safety copy:
en.BackupYes=Yes, save a copy in a folder (recommended)
en.BackupNo=Not now (you can turn it on later, in Options)
en.BackupDir=Choose a folder outside the program folder:
en.BadDir=Choose an empty folder, or the folder of a Lingo installation: this one contains other files.
en.NoWrite=Lingo could not save its files in this folder. Choose another one.
en.BackupInside=The safety copy folder must be outside the program folder.
en.Taskbar=To keep it on the taskbar: start it, then right-click its icon and "Pin to taskbar".
it.KeepKeys=Vuoi conservare le chiavi API (i codici dei servizi di traduzione) salvate in Windows?%n%nLe usano anche le altre copie di Lingo su questo PC.%n%nSì: restano.%nNo: vengono cancellate.
en.KeepKeys=Do you want to keep the API keys (translation service codes) saved in Windows?%n%nOther copies of Lingo on this PC use them too.%n%nYes: they stay.%nNo: they are deleted.
en.KeepData=Do you want to keep your dictionaries, glossary, rules and settings?%n%nYes: they stay in the program folder and are found again if you reinstall Lingo there.%nNo: they are deleted for good.
en.DeleteCopies=Do you also want to delete the safety copies in this folder?%n%n%1%n%nSuggested: No.

[Tasks]
Name: "startmenuicon"; Description: "{cm:StartMenuIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "openwith"; Description: "{cm:OpenWithTask}"; GroupDescription: "{cm:OpenWithGroup}"

[Files]
Source: "{#Source}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Lingo"; Filename: "{app}\Lingo.exe"; Tasks: startmenuicon
Name: "{autodesktop}\Lingo"; Filename: "{app}\Lingo.exe"; Tasks: desktopicon

; le stesse chiavi di utils/shell_menu.py; il doppio clic resta al programma di prima
[Registry]
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.package\shell\Lingo"; ValueType: string; ValueName: ""; ValueData: "{cm:OpenWith}"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.package\shell\Lingo"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Lingo.exe"",0"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.package\shell\Lingo"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.package\shell\Lingo"; ValueType: string; ValueName: "NeverDefault"; ValueData: ""; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.package\shell\Lingo\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Lingo.exe"" ""%1"""; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.stbl\shell\Lingo"; ValueType: string; ValueName: ""; ValueData: "{cm:OpenWith}"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.stbl\shell\Lingo"; ValueType: string; ValueName: "Icon"; ValueData: """{app}\Lingo.exe"",0"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.stbl\shell\Lingo"; ValueType: string; ValueName: "MultiSelectModel"; ValueData: "Player"; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.stbl\shell\Lingo"; ValueType: string; ValueName: "NeverDefault"; ValueData: ""; Tasks: openwith
Root: HKCU; Subkey: "Software\Classes\SystemFileAssociations\.stbl\shell\Lingo\command"; ValueType: string; ValueName: ""; ValueData: """{app}\Lingo.exe"" ""%1"""; Tasks: openwith

[Run]
Filename: "{app}\Lingo.exe"; Description: "{cm:LaunchProgram,Lingo}"; Flags: nowait postinstall skipifsilent

[Code]
var
  BackupChoice: TInputOptionWizardPage;
  BackupFolder: TInputDirWizardPage;
  KeepData: Boolean;
  KeepKeys: Boolean;

procedure InitializeWizard;
begin
  BackupChoice := CreateInputOptionPage(wpSelectDir, CustomMessage('BackupTitle'), CustomMessage('BackupText'),
    CustomMessage('BackupAsk'), True, False);
  BackupChoice.Add(CustomMessage('BackupYes'));
  BackupChoice.Add(CustomMessage('BackupNo'));
  BackupChoice.SelectedValueIndex := 0;
  BackupFolder := CreateInputDirPage(BackupChoice.ID, CustomMessage('BackupTitle'), CustomMessage('BackupText'),
    CustomMessage('BackupDir'), False, 'Lingo backup');
  BackupFolder.Add('');
  BackupFolder.Values[0] := ExpandConstant('{userdocs}\Lingo backup');
  WizardForm.FinishedLabel.AutoSize := False;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = BackupFolder.ID) and (BackupChoice.SelectedValueIndex <> 0);
end;

{ solo nomi che Lingo conosce: cosi' la disinstallazione non si trova mai accanto a file di altri }
function IsLingoName(Name: String): Boolean;
var
  Known: String;
begin
  Known := '|lingo.exe|_internal|prefs|fonts|dictionary|stanze|assistenti|logs|chat|recupero|backup_import|' +
    'glossario_utente.yaml|glossario_comunita.yaml|scelte_traduzioni.yaml|regole.yaml|regole_it.yaml|regole_aggiunte.yaml|regole_modello.yaml|' +
    'license|readme.md|guida.md|guide.md|news.md|novita.md|privacy.md|unins000.exe|unins000.dat|';
  Result := Pos('|' + Lowercase(Name) + '|', Known) > 0;
end;

function FolderAccepted(Dir: String): Boolean;
var
  Found: TFindRec;
begin
  Result := True;
  if not DirExists(Dir) then
    exit;
  if FileExists(Dir + '\Lingo.exe') then
    exit;
  if FindFirst(Dir + '\*', Found) then
  begin
    try
      repeat
        if (Found.Name <> '.') and (Found.Name <> '..') and not IsLingoName(Found.Name) then
          Result := False;
      until not FindNext(Found);
    finally
      FindClose(Found);
    end;
  end;
end;

function CanWrite(Dir: String): Boolean;
var
  Existed: Boolean;
  Probe: String;
begin
  Existed := DirExists(Dir);
  Result := ForceDirectories(Dir);
  if not Result then
    exit;
  Probe := Dir + '\lingo_prova.tmp';
  Result := SaveStringToFile(Probe, 'x', False);
  DeleteFile(Probe);
  if not Existed then
    RemoveDir(Dir);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var
  Dir, Copies: String;
begin
  Result := True;
  if CurPageID = wpSelectDir then
  begin
    Dir := RemoveBackslashUnlessRoot(WizardDirValue);
    if not FolderAccepted(Dir) then
    begin
      SuppressibleMsgBox(CustomMessage('BadDir'), mbError, MB_OK, IDOK);
      Result := False;
    end
    else if not CanWrite(Dir) then
    begin
      SuppressibleMsgBox(CustomMessage('NoWrite'), mbError, MB_OK, IDOK);
      Result := False;
    end;
  end
  else if CurPageID = BackupFolder.ID then
  begin
    Dir := Lowercase(AddBackslash(WizardDirValue));
    Copies := Lowercase(AddBackslash(BackupFolder.Values[0]));
    if Pos(Dir, Copies) = 1 then
    begin
      SuppressibleMsgBox(CustomMessage('BackupInside'), mbError, MB_OK, IDOK);
      Result := False;
    end;
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Lines: TArrayOfString;
begin
  if (CurStep = ssPostInstall) and not WizardSilent and (BackupChoice.SelectedValueIndex = 0) then
  begin
    SetArrayLength(Lines, 1);
    Lines[0] := BackupFolder.Values[0];
    SaveStringsToUTF8File(ExpandConstant('{app}\backup_folder.txt'), Lines, False);
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
  begin
    WizardForm.FinishedLabel.Height := ScaleY(110);
    WizardForm.FinishedLabel.Caption := WizardForm.FinishedLabel.Caption + #13#10#13#10 + CustomMessage('Taskbar');
    WizardForm.RunList.Top := WizardForm.FinishedLabel.Top + WizardForm.FinishedLabel.Height + ScaleY(8);
  end;
end;

{ ---- disinstallazione: chiede sempre; senza finestre conserva ---- }
function InitializeUninstall: Boolean;
begin
  Result := True;
  KeepData := True;
  KeepKeys := True;
#ifdef ProvaCancella
  KeepData := False;      { solo per le prove: la cancellazione senza finestre }
  KeepKeys := False;
  exit;
#endif
  if not UninstallSilent then
  begin
    KeepData := MsgBox(CustomMessage('KeepData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON1) <> IDNO;
    KeepKeys := MsgBox(CustomMessage('KeepKeys'), mbConfirmation, MB_YESNO or MB_DEFBUTTON1) <> IDNO;
  end;
end;

procedure DeleteCopiesIfAsked;
var
  Lines: TArrayOfString;
  Folder: String;
begin
  if UninstallSilent or not LoadStringsFromFile(ExpandConstant('{app}\prefs\backup_dir.txt'), Lines) then
    exit;
  if GetArrayLength(Lines) = 0 then
    exit;
  Folder := Trim(Lines[0]);
  { toglie il segno di codifica UTF-8 rimasto in testa }
  if (Length(Folder) > 0) and (Ord(Folder[1]) = $FEFF) then
    Delete(Folder, 1, 1);
  if (Length(Folder) < 4) or not DirExists(Folder) then
    exit;
  if MsgBox(FmtMessage(CustomMessage('DeleteCopies'), [Folder]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
  begin
    DelTree(AddBackslash(Folder) + 'Lingo_backup_*.zip', False, True, False);
    RemoveDir(Folder);          { solo se e' rimasta vuota }
  end;
end;

procedure DeleteTempFolders;
var
  Found: TFindRec;
  Temp: String;
begin
  Temp := AddBackslash(GetEnv('TEMP'));
  if FindFirst(Temp + 'lingo_*', Found) then
  begin
    try
      repeat
        if (Pos('lingo_update_', Found.Name) = 1) or (Pos('lingo_apply_', Found.Name) = 1) then
          DelTree(Temp + Found.Name, True, True, True);
      until not FindNext(Found);
    finally
      FindClose(Found);
    end;
  end;
end;

{ la voce "Apri con Lingo", messa dall'installatore o dalle Opzioni: si toglie solo se apre questa copia }
procedure DeleteOpenWith(Extension: String);
var
  Key, Command: String;
begin
  Key := 'Software\Classes\SystemFileAssociations\' + Extension + '\shell\Lingo';
  if RegQueryStringValue(HKCU, Key + '\command', '', Command) then
    if Pos(Lowercase(ExpandConstant('"{app}\Lingo.exe"')), Lowercase(Command)) = 1 then
      RegDeleteKeyIncludingSubkeys(HKCU, Key);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  App: String;
  Code: Integer;
begin
  App := ExpandConstant('{app}');
  if CurUninstallStep = usUninstall then
  begin
    { le chiavi salvate da Lingo nel Gestore credenziali di Windows: solo se l'utente ha detto di toglierle }
    if not KeepKeys then
      Exec(App + '\Lingo.exe', '--uninstall-cleanup', App, SW_HIDE, ewWaitUntilTerminated, Code);
    DeleteCopiesIfAsked;
    DeleteOpenWith('.package');
    DeleteOpenWith('.stbl');
  end
  else if CurUninstallStep = usPostUninstall then
  begin
    { quello che il programma ha creato o sostituito dopo l'installazione: solo nomi suoi, mai la cartella intera }
    DelTree(App + '\_internal', True, True, True);
    DelTree(App + '\_internal.old', True, True, True);
    DelTree(App + '\logs', True, True, True);
    DelTree(App + '\chat', True, True, True);
    DelTree(App + '\recupero', True, True, True);
    DelTree(App + '\fonts', True, True, True);
    DelTree(App + '\prefs\interface', True, True, True);
    DelTree(App + '\prefs\interface.bak', True, True, True);
    DeleteFile(App + '\Lingo.exe.old');
    DeleteFile(App + '\backup_folder.txt');
    DeleteFile(App + '\prefs\scan_cache.json');
    DeleteFile(App + '\prefs\scan_last.json');
    DeleteFile(App + '\prefs\update_release.json');
    DeleteFile(App + '\prefs\backup_dir.txt');
    DeleteFile(App + '\prefs\languages.xml');
    DeleteFile(App + '\prefs\dlc.ini');
    DeleteFile(App + '\prefs\config.xml.tmp');
    if not KeepData then
    begin
      DelTree(App + '\dictionary', True, True, True);
      DelTree(App + '\stanze', True, True, True);
      DelTree(App + '\assistenti', True, True, True);
      DelTree(App + '\backup_import', True, True, True);
      DeleteFile(App + '\glossario_utente.yaml');
      DeleteFile(App + '\glossario_comunita.yaml');
      DeleteFile(App + '\scelte_traduzioni.yaml');
      DeleteFile(App + '\regole.yaml');
      DeleteFile(App + '\regole_it.yaml');
      DeleteFile(App + '\regole_aggiunte.yaml');
      DeleteFile(App + '\regole_modello.yaml');
      DeleteFile(App + '\prefs\config.xml');
      DeleteFile(App + '\prefs\scan_marks.json');
    end;
    DeleteTempFolders;
    RemoveDir(App + '\prefs');          { solo se vuote }
    RemoveDir(App);
  end;
end;
