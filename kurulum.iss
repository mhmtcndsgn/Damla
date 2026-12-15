; Damla kurulum betiği (Inno Setup 6)
; Derleme:  ISCC /DSurum=1.2.0 kurulum.iss   (exe_yap.bat bunu kendisi yapar)
; Kurulum yalnızca geçerli kullanıcı içindir; yönetici izni istemez.

#ifndef Surum
  #define Surum "0.0.0"
#endif

[Setup]
AppId={{6F3B2A74-5D0E-4C1B-9E2A-DA41A0C1A0DE}
AppName=Damla
AppVersion={#Surum}
AppVerName=Damla {#Surum}
AppPublisher=Mehmet Can Düşgün
AppPublisherURL=https://github.com/mhmtcndsgn/Damla
AppSupportURL=https://github.com/mhmtcndsgn/Damla/issues
AppUpdatesURL=https://github.com/mhmtcndsgn/Damla/releases
DefaultDirName={localappdata}\Programs\Damla
DisableDirPage=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=dist
OutputBaseFilename=Damla-Kurulum-{#Surum}
SetupIconFile=damla.ico
UninstallDisplayIcon={app}\Damla.exe
UninstallDisplayName=Damla
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Güncellemede çalışan Damla kapatılır; yeniden başlatmayı [Run] bölümü yapar.
CloseApplications=force
RestartApplications=no

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "masaustu"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; Eski sürümden kalan dosyalar yeni sürüme karışmasın
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "dist\Damla\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Damla"; Filename: "{app}\Damla.exe"
Name: "{autodesktop}\Damla"; Filename: "{app}\Damla.exe"; Tasks: masaustu

[Run]
; Elle kurulumda: son sayfadaki "Damla'yı başlat" kutusu
Filename: "{app}\Damla.exe"; Description: "{cm:LaunchProgram,Damla}"; Flags: nowait postinstall skipifsilent
; Sessiz kurulumda (uygulama içi güncelleme): kurulum bitince Damla yeniden açılır
Filename: "{app}\Damla.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Damla.exe /F"; Flags: runhidden; RunOnceId: "DamlaKapat"

[Registry]
; "Bilgisayar açılınca başlat" kaydını Damla kendisi yazar; kaldırırken temizlenir.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueName: "Damla"; ValueType: none; Flags: dontcreatekey uninsdeletevalue

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\Damla"
