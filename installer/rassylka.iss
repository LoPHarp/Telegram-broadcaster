; Установщик Рассылки для Windows 10/11 (Inno Setup 6.3+, https://jrsoftware.org/isinfo.php).
; Файл в UTF-8 с BOM — так Inno Setup правильно читает кириллицу.
;
; Сборка — см. installer/build_windows.bat или README («Сборка → Windows 10»):
;   1) pyinstaller --noconfirm rassylka.spec      → dist\Rassylka\Rassylka.exe
;   2) ISCC installer\rassylka.iss                → dist\Rassylka-Setup-<версия>.exe
;
; Ставится без прав администратора в %LOCALAPPDATA%\Programs\Rassylka (как браузеры и мессенджеры), можно
; выбрать «для всех пользователей». Данные программы (база, вход в Telegram, копии) лежат отдельно, в
; %APPDATA%\Rassylka, и при удалении НЕ стираются — переустановка ничего не теряет.

#define AppName "Rassylka"
#define AppNameRu "Рассылка"
#define AppVersion "1.1.0"          ; держать равной rassylka/__init__.py (это проверяет тест)
#define AppExe "Rassylka.exe"

[Setup]
AppId={{7C1E4B2A-5D3F-4E8B-9A61-2F0C8D4B7E15}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppNameRu} {#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppNameRu}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=Rassylka-Setup-{#AppVersion}
SetupIconFile=..\rassylka\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppNameRu}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; закрыть запущенную программу перед обновлением и снова открыть после
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
ru.DesktopIcon=Значок на рабочем столе
en.DesktopIcon=Desktop shortcut
ru.RunNow=Запустить Рассылку
en.RunNow=Start Rassylka

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\Rassylka\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\.env.example"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppNameRu}"; Filename: "{app}\{#AppExe}"
Name: "{group}\{cm:UninstallProgram,{#AppNameRu}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppNameRu}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; автозапуск включается в самой программе (Настройки → Система); при удалении убираем его запись, если она есть
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Rassylka"; Flags: uninsdeletevalue dontcreatekey

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:RunNow}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; программа может сидеть в трее — закрываем её перед удалением файлов
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM {#AppExe}"; Flags: runhidden; RunOnceId: "KillRassylka"
