@echo off
rem Damla'yi derler.
rem   Cikti 1: dist\Damla\Damla.exe                  (klasor halinde uygulama)
rem   Cikti 2: dist\Damla-Kurulum-x.y.z.exe          (Inno Setup kuruluysa)
rem   Cikti 3: dist\SHA256SUMS.txt                   (kurulum dosyasinin ozeti)
rem Ayrintili kayit: exe_yap_gunluk.txt (hata olursa bu dosyaya bakilir)
cd /d "%~dp0"
set "GUNLUK=%~dp0exe_yap_gunluk.txt"
echo Derleme basladi: %date% %time% > "%GUNLUK%"

echo [1/5] Calisan Damla kapatiliyor...
taskkill /IM Damla.exe /F >> "%GUNLUK%" 2>&1
timeout /t 2 /nobreak >nul 2>&1

if exist ".venv\Scripts\python.exe" goto paketler
echo       Temiz sanal ortam kuruluyor...
python -m venv .venv >> "%GUNLUK%" 2>&1 || goto hata

:paketler
echo [2/5] Paketler denetleniyor...
".venv\Scripts\python.exe" -m pip install -r requirements.txt pyinstaller >> "%GUNLUK%" 2>&1 || goto hata

echo [3/5] Damla.exe olusturuluyor, 1-2 dakika surebilir...
if exist "_derleme" rmdir /s /q "_derleme"
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir --windowed --noupx ^
  --name Damla --icon "%~dp0damla.ico" ^
  --distpath "_derleme\dist" --workpath "_derleme\work" --specpath "_derleme" ^
  --add-data "%~dp0damla.png;." ^
  --collect-all uiautomation ^
  --collect-submodules winrt ^
  --hidden-import winrt.runtime ^
  --hidden-import winrt.windows.foundation ^
  --hidden-import winrt.windows.foundation.collections ^
  --hidden-import winrt.windows.applicationmodel ^
  --hidden-import winrt.windows.ui.notifications ^
  --hidden-import winrt.windows.ui.notifications.management ^
  --exclude-module PySide6.QtNetwork --exclude-module PySide6.QtQml ^
  --exclude-module PySide6.QtQuick --exclude-module PySide6.QtPdf ^
  --exclude-module PySide6.QtTest ^
  damla.py >> "%GUNLUK%" 2>&1 || goto hata
if not exist "_derleme\dist\Damla\Damla.exe" goto hata

echo [4/5] Yeni surum yerine konuyor...
robocopy "_derleme\dist\Damla" "dist\Damla" /MIR /R:3 /W:1 >> "%GUNLUK%" 2>&1
if errorlevel 8 goto hata_kopya
rmdir /s /q "_derleme"

echo [5/5] Kurulum dosyasi olusturuluyor...
".venv\Scripts\python.exe" damla.py --surum > "_surum.txt" 2>> "%GUNLUK%"
set /p SURUM=<"_surum.txt"
del "_surum.txt"
if not defined SURUM goto hata
set "ISCC="
where iscc >nul 2>&1 && set "ISCC=iscc"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC goto kurulum_yok
"%ISCC%" /Q /DSurum=%SURUM% kurulum.iss >> "%GUNLUK%" 2>&1 || goto hata
if not exist "dist\Damla-Kurulum-%SURUM%.exe" goto hata
".venv\Scripts\python.exe" damla.py --ozet "dist\Damla-Kurulum-%SURUM%.exe" >> "%GUNLUK%" 2>&1 || goto hata
echo Derleme tamam (%SURUM%): %date% %time% >> "%GUNLUK%"

echo.
echo Tamam, surum %SURUM%:
echo   Uygulama: "%~dp0dist\Damla\Damla.exe"
echo   Kurulum : "%~dp0dist\Damla-Kurulum-%SURUM%.exe"
if not defined CI pause
exit /b 0

:kurulum_yok
echo Inno Setup bulunamadi; kurulum dosyasi uretilmedi >> "%GUNLUK%"
echo.
echo Tamam, surum %SURUM%: "%~dp0dist\Damla\Damla.exe"
echo NOT: Inno Setup kurulu olmadigi icin kurulum dosyasi (setup) uretilmedi.
echo      Kurmak icin:  winget install JRSoftware.InnoSetup
echo      Sonra bu dosyayi yeniden calistir.
if not defined CI pause
exit /b 0

:hata_kopya
echo Kopyalama hatasi >> "%GUNLUK%"
echo.
echo HATA: yeni surum dist\Damla klasorune kopyalanamadi.
echo Damla hala calisiyor olabilir: tepsi simgesinden kapatip yeniden dene.
if not defined CI pause
exit /b 1

:hata
echo Derleme hatasi >> "%GUNLUK%"
echo.
echo HATA: islem tamamlanamadi. Claude'a "derleme hata verdi" yaz; kaydi kendisi okuyacak.
if not defined CI pause
exit /b 1
