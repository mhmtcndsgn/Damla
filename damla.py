# -*- coding: utf-8 -*-
r"""
Damla - Claude masaüstü uygulaması için masaüstü maskotu
--------------------------------------------------------
Claude masaüstü uygulamasını izler (yalnızca düğme adlarını ve Claude'un kendi
bildirimlerini okur, hiçbir şeye dokunmaz):
    sen mesaj yazarken    -> bekleme
    Claude cevap yazarken -> laptopta çalışma
    cevap bitince         -> sevinç, sonra boşta (arka plandaysa "bitti" bildiriminden anlar)
    Claude izin isterken  -> el sallayarak dikkat çeker
    Claude kapanınca      -> üzülür, sonra uykuya dalar (Claude açılınca uyanır)

Etkileşimler:
    açılışta el sallar            sürüklerken gittiğin yöne koşar
    tek tık  -> Claude'u öne getirir (kapalıysa açar)
    çift tık -> zıplar            boştayken imlece bakar
    sağ tık  -> menü (boyut, imlece bak, tam ekranda gizlen, açılışta başlat, güncelle, gizle, kapat)
    Aynı anda yalnızca bir Damla çalışır; tam ekran uygulama öndeyken kendini gizler.
    Ctrl + fare tekerleği -> büyüt / küçült
    Sistem tepsisindeki simge -> göster / gizle, menü

Konum, boyut ve ayarlar damla_ayar.ini dosyasında saklanır
(kaynak koddan çalışırken bu klasörde, .exe iken %APPDATA%\Damla içinde).

Kurulum:   pip install -r requirements.txt
Çalıştır:  python damla.py
.exe yap:  exe_yap.bat (çıktı: dist\Damla\Damla.exe; Inno Setup kuruluysa dist\Damla-Kurulum-x.y.z.exe)

Güncelleme: günde bir kez ve menüden istenince GitHub'daki son yayına bakar (yalnızca
github.com/mhmtcndsgn/Damla, HTTPS). Onay verilirse kurulum dosyasını indirir, SHA-256 özetini
doğrular, sessizce kurar ve yeniden başlar. Uyuşmazlıkta hiçbir şey kurulmaz.
"""

import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PySide6.QtCore import QLockFile, QPoint, QRect, QSettings, Qt, QThread, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QCursor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QWidget

SURUM = "1.2.1"
PAKET = getattr(sys, "frozen", False)   # True: .exe olarak çalışıyor
KLASOR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))  # uygulamanın kendi dosyaları

# Kare tablosu: uygulamanın yanındaki damla.png (yoksa Damla\Animasyonlar\final içindeki özgün dosya)
TABLO = KLASOR / "damla.png"
if not TABLO.exists():
    TABLO = Path(__file__).resolve().parent.parent / "Animasyonlar" / "final" / "spritesheet-extended.png"

# Ayarlar ve günlük: .exe iken %APPDATA%\Damla, kaynak koddan çalışırken bu klasör
VERI_KLASORU = Path(os.environ.get("APPDATA", str(Path.home()))) / "Damla" if PAKET else KLASOR


def gunluk(metin):
    """Bilgi mesajı: konsola yazar; .exe iken ayrıca damla.log dosyasına ekler."""
    try:
        print(metin)
    except (UnicodeEncodeError, OSError, ValueError):
        # Konsol Türkçe karakterleri desteklemiyorsa (ör. cp1252) yazılamayanları değiştir
        try:
            kod = getattr(sys.stdout, "encoding", None) or "ascii"
            print(metin.encode(kod, "replace").decode(kod, "replace"))
        except Exception:
            pass
    if PAKET:
        try:
            VERI_KLASORU.mkdir(parents=True, exist_ok=True)
            with open(VERI_KLASORU / "damla.log", "a", encoding="utf-8") as f:
                f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {metin}\n")
        except OSError:
            pass


def gunlugu_kisalt(sinir=200_000):
    """Günlük dosyası büyüdüyse yalnızca son kısmını bırakır."""
    dosya = VERI_KLASORU / "damla.log"
    try:
        if PAKET and dosya.exists() and dosya.stat().st_size > sinir:
            son = dosya.read_bytes()[-sinir // 4:]
            dosya.write_bytes(son[son.find(b"\n") + 1:])
    except OSError:
        pass


KARE_G, KARE_Y = 192, 208  # tablodaki her karenin boyutu (piksel)
AYAR_DOSYASI = VERI_KLASORU / "damla_ayar.ini"
VARSAYILAN_OLCEK = 0.62    # ekrandaki büyüklük (1.0 = tablodaki boyut)
BOYUTLAR = [("Küçük", 0.45), ("Orta", 0.62), ("Büyük", 0.80), ("Çok büyük", 1.00)]
OLCEK_SINIR = (0.30, 1.30)
KENAR_PAYI = 3             # ekranın sol, sağ ve üst kenarına en fazla bu kadar yaklaşır (piksel)
ALT_PAYI = 0               # görev çubuğuyla ayakları arasındaki boşluk (piksel)
GORUNEN = (15, 32, 177, 197)  # karenin içinde Damla'nın kapladığı alan (sol, üst, sağ, ayak tabanı)

# Animasyonlar: satır, kare sayısı, kare süreleri (ms), kaç tur oynar (0 = sürekli).
# "dizi" varsa kareler o sütun sırasıyla oynar. Tek seferlik animasyon bitince duruma uygun olana geçilir.
ANIMASYONLAR = {
    "bosta":    {"satir": 0, "kare": 6, "sure": [280, 110, 110, 140, 140, 320], "tur": 0},
    "kos_sag":  {"satir": 1, "kare": 8, "sure": [115] * 8, "tur": 0},
    "kos_sol":  {"satir": 2, "kare": 8, "sure": [115] * 8, "tur": 0},
    "dikkat":   {"satir": 3, "kare": 4, "sure": [200] * 4, "tur": 0},   # izin isterken el sallar
    "selam":    {"satir": 3, "kare": 4, "sure": [170] * 4, "tur": 3},
    "ziplama":  {"satir": 4, "kare": 5, "sure": [110, 110, 160, 110, 130], "tur": 1},
    "uzulme":   {"satir": 5, "kare": 8, "sure": [160] * 8, "tur": 1},
    "bekleme":  {"satir": 6, "kare": 6, "sure": [320] * 6, "tur": 0},
    "calisma":  {"satir": 7, "kare": 6, "sure": [160] * 6, "tur": 0},
    "sevinc":   {"satir": 8, "kare": 6, "sure": [150] * 6, "tur": 2},
    # 11. satır: uyku (Claude kapalıyken). Önce uykuya dalar, sonra yavaşça nefes alarak uyur.
    "uykuya_dalma": {"satir": 11, "dizi": [0, 1, 2], "kare": 3, "sure": [450, 550, 550], "tur": 1},
    "uyku":         {"satir": 11, "dizi": [2, 3, 4, 5, 4, 3], "kare": 6, "sure": [700] * 6, "tur": 0},
}
UYKU_SATIRI = 11

# Claude penceresinde aranan düğme adları (arayüz dili İngilizce iken)
DUGME_CEVAP_YAZIYOR = "Stop response"
DUGME_MESAJ_YAZILIYOR = "Send message"
# Claude senden izin ya da cevap beklerken beliren düğmeler
# (klasör izni, tarayıcı izni, soru kartı). "Cancel" başka yerlerde de çıktığı için kullanılmaz.
DUGMELER_IZIN = ("Allow", "Allow once", "Needs your input", "Asking a question")
# İzleme aralıkları (saniye) - kaynak tüketimini düşük tutmak için duruma göre değişir
ARALIK_ETKIN = 0.5         # Claude öndeyken ya da cevap yazarken
ARALIK_SAKIN = 1.0         # Claude arkada ve boştayken
ARKA_PLAN_TARAMA = 2.0     # Claude arkadayken ekranı zaten yenilemez; seyrek bakmak yeter
BILDIRIM_ARALIGI = 1.0     # Claude arkadayken ya da cevap yazarken bildirimlere bakma aralığı
BILDIRIM_ARALIGI_ONDE = 3.0  # Claude önde ve boştayken (bildirim beklenmez; yalnızca liste güncel kalsın)

BAKIS_SATIRI = 9           # 9. ve 10. satır: 16 yöne bakış (0 = yukarı, saat yönünde 22,5 derece adımlarla)
BAKIS_SURESI_SN = 1.5      # imleç durduktan sonra bu kadar süre bakmaya devam eder
SURUKLEME_ESIGI = 4        # bu kadar piksel hareket etmeden "sürükleme" sayılmaz


# ---------- güncelleme ----------
# Yeni sürümler yalnızca bu GitHub deposunun yayınlarından, HTTPS üzerinden alınır.
DEPO = "mhmtcndsgn/Damla"
GUNCELLEME_API = f"https://api.github.com/repos/{DEPO}/releases/latest"
INDIRME_ONEKI = f"https://github.com/{DEPO}/releases/download/"
KURULUM_DESENI = re.compile(r"^Damla-Kurulum-(\d+\.\d+\.\d+)\.exe$")
OZET_DOSYASI = "SHA256SUMS.txt"
EN_BUYUK_INDIRME = 300 * 1024 * 1024   # bundan büyük dosya indirilmez
DENETIM_ARALIGI_SN = 24 * 3600         # kendiliğinden denetim: günde bir


def surum_ayir(metin):
    """'v1.2.0' ya da '1.2.0' -> (1, 2, 0); tanınmazsa None."""
    m = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", (metin or "").strip())
    return tuple(int(x) for x in m.groups()) if m else None


def _indir(url, zaman_asimi=15, sinir=EN_BUYUK_INDIRME):
    if not url.lower().startswith("https://") and not _SINAMA_HTTP:
        raise ValueError("yalnızca https adresleri kabul edilir")
    istek = urllib.request.Request(url, headers={"User-Agent": f"Damla/{SURUM}",
                                                 "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        veri = yanit.read(sinir + 1)
    if len(veri) > sinir:
        raise ValueError("dosya beklenenden büyük")
    return veri


_SINAMA_HTTP = False  # yalnızca testlerde True yapılır (yerel sahte sunucu için)


def guncelleme_bilgisi(api_url=GUNCELLEME_API, izinli_onek=INDIRME_ONEKI, simdiki=None):
    """GitHub'daki son yayına bakar. Daha yeni bir sürüm ve kurulum dosyası varsa
    {"surum", "notlar", "kurulum_adi", "kurulum_url", "ozet_url"} döndürür; yoksa None."""
    yayin = json.loads(_indir(api_url, sinir=2 * 1024 * 1024).decode("utf-8"))
    yeni = surum_ayir(yayin.get("tag_name"))
    if yeni is None or yeni <= surum_ayir(simdiki or SURUM):
        return None
    kurulum = ozet = None
    for dosya in yayin.get("assets", []):
        ad, url = dosya.get("name", ""), dosya.get("browser_download_url", "")
        if not url.startswith(izinli_onek):
            continue                      # yalnızca bu deponun kendi yayın dosyaları
        m = KURULUM_DESENI.match(ad)
        if m and surum_ayir(m.group(1)) == yeni:
            kurulum = (ad, url)
        elif ad == OZET_DOSYASI:
            ozet = url
    if not kurulum or not ozet:
        return None                       # kurulum ya da özet dosyası yoksa güncelleme sunulmaz
    return {"surum": ".".join(map(str, yeni)), "notlar": (yayin.get("body") or "").strip(),
            "kurulum_adi": kurulum[0], "kurulum_url": kurulum[1], "ozet_url": ozet}


def guncellemeyi_indir(bilgi, hedef_klasor=None):
    """Kurulum dosyasını indirir ve SHA-256 özetini aynı yayındaki SHA256SUMS.txt ile doğrular.
    Uyuşmazlıkta dosyayı siler ve ValueError verir. Doğrulanmış dosyanın yolunu döndürür."""
    beklenen = None
    for satir in _indir(bilgi["ozet_url"], sinir=1024 * 1024).decode("utf-8", "replace").splitlines():
        parcalar = satir.split()
        if len(parcalar) >= 2 and parcalar[-1].lstrip("*") == bilgi["kurulum_adi"]:
            beklenen = parcalar[0].lower()
    if not beklenen or not re.fullmatch(r"[0-9a-f]{64}", beklenen):
        raise ValueError("özet dosyasında kurulum dosyasının kaydı yok")
    veri = _indir(bilgi["kurulum_url"], zaman_asimi=120)
    if hashlib.sha256(veri).hexdigest() != beklenen:
        raise ValueError("indirilen dosyanın özeti uyuşmuyor; güncelleme iptal edildi")
    klasor = Path(hedef_klasor or Path(tempfile.gettempdir()) / "Damla-guncelleme")
    klasor.mkdir(parents=True, exist_ok=True)
    for eski in klasor.glob("Damla-Kurulum-*.exe"):   # önceki indirmeleri temizle
        try:
            eski.unlink()
        except OSError:
            pass
    yol = klasor / bilgi["kurulum_adi"]
    yol.write_bytes(veri)
    return str(yol)


def ozet_dosyasi_yaz(dosya_yolu):
    """Derleme sırasında: verilen dosyanın SHA-256 özetini aynı klasördeki SHA256SUMS.txt'ye yazar."""
    yol = Path(dosya_yolu)
    ozet = hashlib.sha256(yol.read_bytes()).hexdigest()
    (yol.parent / OZET_DOSYASI).write_text(f"{ozet}  {yol.name}\n", encoding="utf-8", newline="\n")
    return ozet


# ---------- bilgisayar açılınca başlatma (yalnızca .exe, yalnızca bu kullanıcı için) ----------
ACILIS_ANAHTARI = r"Software\Microsoft\Windows\CurrentVersion\Run"
ACILIS_ADI = "Damla"


def acilis_komutu():
    return f'"{sys.executable}"'


def acilista_baslat_durumu():
    """Kayıtlı açılış komutu (yoksa None)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ACILIS_ANAHTARI) as anahtar:
            return winreg.QueryValueEx(anahtar, ACILIS_ADI)[0]
    except (ImportError, OSError):
        return None


def acilista_baslat_ayarla(acik):
    """Açılışta başlatmayı açar ya da kapatır. Başarılıysa True."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, ACILIS_ANAHTARI, 0, winreg.KEY_SET_VALUE) as anahtar:
            if acik:
                winreg.SetValueEx(anahtar, ACILIS_ADI, 0, winreg.REG_SZ, acilis_komutu())
            else:
                try:
                    winreg.DeleteValue(anahtar, ACILIS_ADI)
                except FileNotFoundError:
                    pass
        return True
    except (ImportError, OSError) as hata:
        gunluk(f"Açılış ayarı değiştirilemedi: {hata!r}")
        return False


class GuncellemeIsi(QThread):
    """Güncelleme denetimini ve indirmeyi arka planda yapar (arayüz donmasın)."""

    bulundu = Signal(dict)     # daha yeni sürüm var
    guncel = Signal()          # yeni sürüm yok
    indirildi = Signal(str)    # doğrulanmış kurulum dosyasının yolu
    hata = Signal(str)

    def __init__(self, ust, bilgi=None):
        super().__init__(ust)
        self.bilgi = bilgi     # None: denetle; dolu: indir

    def run(self):
        try:
            if self.bilgi is None:
                sonuc = guncelleme_bilgisi()
                (self.bulundu.emit(sonuc) if sonuc else self.guncel.emit())
            else:
                self.indirildi.emit(guncellemeyi_indir(self.bilgi))
        except Exception as hata:
            self.hata.emit(str(hata) or repr(hata))


class DurumBirlestirici:
    """Ekrandan okunan durum ile Claude'un "bitti" bildirimini birleştirir.

    Claude arka plandayken ekranını yenilemediği için "Stop response" düğmesi takılı kalır.
    Bu yüzden bildirim gelince durum hemen 'bosta' yapılır ve takılı kalan düğme,
    ekran yeniden tazelenene kadar yok sayılır."""

    def __init__(self):
        self.kilit = False        # True iken ekrandaki "calisiyor" bilgisine güvenilmez
        self.bekliyor = False     # Claude senden bir şey istiyor (bitti dışı bildirim)
        self.onde_sayac = 0

    def bildirim(self, metin):
        if "finished" in metin.lower():
            self.kilit, self.bekliyor, self.onde_sayac = True, False, 0
        else:
            self.bekliyor = True

    def birlestir(self, ekran, claude_onde):
        if ekran != "calisiyor":
            self.kilit = False            # ekran tazelendi, artık güvenilir
        elif self.kilit and claude_onde:
            self.onde_sayac += 1          # Claude önde ve hâlâ çalışıyor görünüyor:
            if self.onde_sayac >= 6:      # ~3 sn sürerse gerçekten çalışıyordur
                self.kilit = False
        if claude_onde or ekran == "yok":
            self.bekliyor = False
        if ekran == "yok":
            return "yok"
        if self.kilit and ekran == "calisiyor":
            return "bosta"
        if self.bekliyor:
            return "izin"                 # Claude senden bir şey bekliyor
        return ekran


class ClaudeIzleyici(QThread):
    """Arka planda Claude'u izler ve durumu bildirir:
    'yok' (Claude kapalı), 'bosta', 'yaziyor' (sen yazıyorsun), 'calisiyor' (Claude cevap yazıyor),
    'izin' (Claude senden izin ya da cevap bekliyor).

    Az kaynak tüketmesi için:
    - Düğmeler tek bir Windows sorgusuyla aranır (bütün pencere tek tek gezilmez).
    - Claude arkadayken seyrek bakılır; işin bittiği bildirimden anlaşılır.
    - Bildirimlerde yalnızca yeni gelenlere bakılır; Claude arkadayken ekran bayat kalabildiği
      için izin isteği ve işin bitişi bildirimden de öğrenilir."""

    durum_degisti = Signal(str)
    is_bitti = Signal()   # "bitti" bildirimi geldi ama ekrandan çalışma görülmemişti

    def run(self):
        if sys.platform != "win32":
            return
        try:
            import uiautomation as auto
        except ImportError:
            gunluk("Claude takibi kapalı. Açmak için:  pip install uiautomation")
            return
        import asyncio
        import ctypes
        from ctypes import wintypes

        user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
        user32.GetForegroundWindow.restype = wintypes.HWND
        user32.IsWindowVisible.argtypes = [wintypes.HWND]
        user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.QueryFullProcessImageNameW.argtypes = [
            wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        surec_adlari = {}  # pid -> program adı (her seferinde yeniden sorulmasın)

        def surec_adi(pid):
            if pid in surec_adlari:
                return surec_adlari[pid]
            ad = ""
            h = kernel32.OpenProcess(0x1000, False, pid)  # yalnızca sorgulama izni
            if h:
                try:
                    buf = ctypes.create_unicode_buffer(1024)
                    boyut = wintypes.DWORD(1024)
                    if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(boyut)):
                        ad = os.path.basename(buf.value).lower()
                finally:
                    kernel32.CloseHandle(h)
            if len(surec_adlari) > 400:
                surec_adlari.clear()
            surec_adlari[pid] = ad
            return ad

        def pencere_sureci(hwnd):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            return surec_adi(pid.value)

        ENUM = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)

        def claude_pencereleri():
            """Claude'un görünür ana pencerelerinin tanıtıcıları (çok hızlı, ekran okumaz)."""
            bulunan = []

            def bak(hwnd, _):
                if user32.IsWindowVisible(hwnd) and pencere_sureci(hwnd) == "claude.exe":
                    bulunan.append(hwnd)
                return True

            user32.EnumWindows(ENUM(bak), 0)
            return bulunan

        # Hızlı arama: iki düğmeyi tek sorguyla Windows'a buldurur
        hizli_kosul = None

        def hizli_aramayi_kur():
            nonlocal hizli_kosul
            try:
                from uiautomation import uiautomation as cekirdek
                iui = cekirdek._AutomationClient.instance().IUIAutomation
                dugme = iui.CreatePropertyCondition(30003, 50000)  # ControlType == Button
                adlar = None
                for ad in (DUGME_CEVAP_YAZIYOR, DUGME_MESAJ_YAZILIYOR) + DUGMELER_IZIN:
                    kosul = iui.CreatePropertyCondition(30005, ad)             # Name == ad
                    adlar = kosul if adlar is None else iui.CreateOrCondition(adlar, kosul)
                hizli_kosul = iui.CreateAndCondition(dugme, adlar)
            except Exception as hata:
                gunluk(f"Hızlı arama kurulamadı ({hata!r}); yavaş yöntem kullanılacak.")

        kontroller = {}  # hwnd -> pencere nesnesi

        def dugme_adlari(hwnd):
            pencere = kontroller.get(hwnd)
            if pencere is None:
                pencere = kontroller[hwnd] = auto.ControlFromHandle(hwnd)
            if hizli_kosul is not None:
                bulunan = pencere.Element.FindAll(4, hizli_kosul)  # 4 = tüm alt öğeler
                adlar_ = set()
                for i in range(bulunan.Length):
                    oge = bulunan.GetElement(i)
                    ad = (oge.CurrentName or "").strip()
                    # Mesaj kutusu boşken gönder düğmesi ekranda durur ama pasiftir: sayılmaz
                    if ad == DUGME_MESAJ_YAZILIYOR and not oge.CurrentIsEnabled:
                        continue
                    adlar_.add(ad)
                return adlar_
            adlar_ = set()
            for kontrol, _ in auto.WalkControl(pencere, includeTop=False, maxDepth=60):
                try:
                    if kontrol.ControlTypeName == "ButtonControl":
                        ad = (kontrol.Name or "").strip()
                        if ad == DUGME_MESAJ_YAZILIYOR and not kontrol.IsEnabled:
                            continue      # pasif gönder düğmesi: kutu boş
                        adlar_.add(ad)
                except Exception:
                    pass
            return adlar_

        def ekrani_tara(hwndler):
            nonlocal hizli_kosul
            gorulen = set()
            for hwnd in hwndler:
                try:
                    adlar_ = dugme_adlari(hwnd)
                except Exception as hata:
                    kontroller.pop(hwnd, None)
                    if hizli_kosul is not None:  # hızlı yöntem bu bilgisayarda çalışmıyorsa bir kez dene, sonra bırak
                        try:
                            auto.ControlFromHandle(hwnd).Element.FindAll(4, hizli_kosul)
                        except Exception:
                            gunluk(f"Hızlı arama çalışmadı ({hata!r}); yavaş yönteme geçildi.")
                            hizli_kosul = None
                    continue
                gorulen |= adlar_
            if gorulen.intersection(DUGMELER_IZIN):
                return "izin"             # izin kutusu her şeyden önce gelir
            if DUGME_CEVAP_YAZIYOR in gorulen:
                return "calisiyor"
            return "yaziyor" if DUGME_MESAJ_YAZILIYOR in gorulen else "bosta"

        # Bildirim merkezi (isteğe bağlı): Claude arka plandayken işin bittiğini buradan anlarız.
        # Yalnızca "Claude" uygulamasının bildirimlerine bakılır.
        dongu = asyncio.new_event_loop()
        dinleyici = None
        try:
            from winrt.windows.ui.notifications import KnownNotificationBindings, NotificationKinds
            from winrt.windows.ui.notifications.management import (
                UserNotificationListener, UserNotificationListenerAccessStatus)
            dinleyici = UserNotificationListener.current
            if dongu.run_until_complete(dinleyici.request_access_async()) \
                    != UserNotificationListenerAccessStatus.ALLOWED:
                gunluk("Bildirim izni verilmedi; arka planda biten işler geç fark edilir.")
                dinleyici = None
            else:
                gunluk("Bildirim takibi açık.")
        except Exception as hata:
            gunluk(f"Bildirim takibi kapalı ({hata!r}); arka planda biten işler geç fark edilir.")
            dinleyici = None

        async def yeni_claude_bildirimleri(bilinen_kimlikler):
            """(tüm bildirim kimlikleri, yeni gelen Claude bildirimlerinin metinleri).
            Yalnızca daha önce görülmemiş bildirimlerin uygulama adına bakılır; metin yalnızca
            Claude'un bildirimlerinden okunur."""
            kimlikler, yeni = set(), []
            for b in await dinleyici.get_notifications_async(NotificationKinds.TOAST):
                try:
                    kimlik = b.id
                    kimlikler.add(kimlik)
                    if bilinen_kimlikler is None or kimlik in bilinen_kimlikler:
                        continue
                    if "claude" not in b.app_info.display_info.display_name.lower():
                        continue
                    baglama = b.notification.visual.get_binding(KnownNotificationBindings.toast_generic)
                    yeni.append(" | ".join(e.text for e in baglama.get_text_elements()))
                except Exception:
                    pass
            return kimlikler, yeni

        with auto.UIAutomationInitializerInThread():
            hizli_aramayi_kur()
            gunluk("Claude takibi açık.")
            birlestirici = DurumBirlestirici()
            bilinen = None        # şimdiye kadar görülen bildirim kimlikleri (ilk okumada doldurulur)
            onceki = None
            ekran = None          # ekrandan son okunan durum
            son_tarama = son_bildirim = 0.0
            sureler = []          # ilk taramaların süresi (günlüğe bir kez yazılır)
            gorulen_hatalar = set()
            while not self.isInterruptionRequested():
                simdi = time.monotonic()
                bitti_bildirimi = False
                try:
                    hwndler = claude_pencereleri()
                    onde = user32.GetForegroundWindow() in hwndler
                    for eski in [h for h in kontroller if h not in hwndler]:
                        del kontroller[eski]
                    if not hwndler:
                        ekran = "yok"
                    elif onde or ekran in (None, "yok") or simdi - son_tarama >= ARKA_PLAN_TARAMA:
                        t0 = time.perf_counter()
                        ekran = ekrani_tara(hwndler)
                        son_tarama = simdi
                        if sureler is not None:
                            sureler.append(time.perf_counter() - t0)
                            if len(sureler) == 20:
                                gunluk(f"Ekran taraması ortalama {1000 * sum(sureler) / 20:.0f} ms "
                                       f"({'hızlı' if hizli_kosul is not None else 'yavaş'} yöntem).")
                                sureler = None
                    # Bildirimler: Claude arkadayken ekranı bayat kalabildiği için (özellikle simge
                    # durumuna küçültülünce) ekrandaki duruma bakılmaksızın izlenir.
                    if dinleyici is not None:
                        aralik = BILDIRIM_ARALIGI if (ekran == "calisiyor" or not onde) else BILDIRIM_ARALIGI_ONDE
                        if simdi - son_bildirim >= aralik:
                            son_bildirim = simdi
                            bilinen, yeni = dongu.run_until_complete(yeni_claude_bildirimleri(bilinen))
                            for metin in yeni:
                                # Günlüğe yalnızca bildirimin son satırı yazılır; sohbet başlığı yazılmaz
                                gunluk(f"Claude bildirimi: {metin.rsplit(' | ', 1)[-1]}")
                                birlestirici.bildirim(metin)
                                if "finished" in metin.lower():
                                    bitti_bildirimi = True
                    durum = birlestirici.birlestir(ekran, onde)
                except Exception as hata:
                    durum, onde = onceki or "yok", False
                    if repr(hata) not in gorulen_hatalar and len(gorulen_hatalar) < 5:
                        gorulen_hatalar.add(repr(hata))
                        gunluk(f"İzleme hatası: {hata!r}")
                # Ekran bayat kaldığı için Damla çalışmayı hiç görmediyse, bitişi bildirimden kutlasın
                kutla = bitti_bildirimi and onceki != "calisiyor"
                if durum != onceki:
                    self.durum_degisti.emit(durum)
                    onceki = durum
                if kutla:
                    self.is_bitti.emit()
                bekle = ARALIK_ETKIN if (onde or ekran in ("calisiyor", "izin")) else ARALIK_SAKIN
                bitis = time.monotonic() + bekle
                while time.monotonic() < bitis and not self.isInterruptionRequested():
                    time.sleep(0.1)
        dongu.close()


def onde_tam_ekran_var_mi(damla_hwnd):
    """Öndeki pencere, Damla'nın bulunduğu ekranı tümüyle kaplıyor mu? (yalnızca Windows)"""
    import ctypes
    from ctypes import wintypes

    class MONITORINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]

    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFO)]
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    try:
        hwnd = user32.GetForegroundWindow()
        if not hwnd or hwnd == damla_hwnd:
            return False
        sinif = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(wintypes.HWND(hwnd), sinif, 64)
        if sinif.value in ("Progman", "WorkerW", "Shell_TrayWnd"):   # masaüstü ve görev çubuğu
            return False
        ekran = user32.MonitorFromWindow(hwnd, 2)
        if ekran != user32.MonitorFromWindow(damla_hwnd, 2):         # başka ekranda
            return False
        # 1) Windows'un kendi bilgisi: tam ekran uygulama, tam ekran oyun ya da sunum modu
        durum = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(durum)) == 0 \
                and durum.value in (2, 3, 4):
            return True
        # 2) Pencere, ekranın tam sınırlarına oturuyor mu? (Ekranı kaplamış normal pencere
        #    kenarlardan birkaç piksel taşar ve görev çubuğunu örtmez; o yüzden sayılmaz.)
        bilgi = MONITORINFO()
        bilgi.cbSize = ctypes.sizeof(MONITORINFO)
        kutu = wintypes.RECT()
        if not user32.GetMonitorInfoW(ekran, ctypes.byref(bilgi)) \
                or not user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(kutu)):
            return False
        m = bilgi.rcMonitor
        return (abs(kutu.left - m.left) <= 2 and abs(kutu.top - m.top) <= 2
                and abs(kutu.right - m.right) <= 2 and abs(kutu.bottom - m.bottom) <= 2)
    except Exception:
        return False


def claudeu_one_getir():
    """Claude penceresini öne getirir (simge durumundaysa geri açar); pencere yoksa Claude'u başlatır.
    Claude en son açık olan sohbetle gelir. Yalnızca Windows."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

    def claude_mu(hwnd):
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)
        if not h:
            return False
        try:
            buf = ctypes.create_unicode_buffer(1024)
            boyut = wintypes.DWORD(1024)
            return bool(kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(boyut))) \
                and os.path.basename(buf.value).lower() == "claude.exe"
        finally:
            kernel32.CloseHandle(h)

    adaylar = []  # (alan, hwnd): başlığı olan en büyük pencere ana penceredir

    def bak(hwnd, _):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd) > 0 and claude_mu(hwnd):
            kutu = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(kutu))
            simge = bool(user32.IsIconic(hwnd))
            adaylar.append((1 if simge else (kutu.right - kutu.left) * (kutu.bottom - kutu.top), hwnd))
        return True

    try:
        user32.EnumWindows(ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)(bak), 0)
        if adaylar:
            hwnd = max(adaylar)[1]
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)   # simge durumundan geri aç
            user32.SetForegroundWindow(hwnd)
        else:
            os.startfile("claude://")        # pencere yok (kapalı ya da tepside): Claude'u aç
    except Exception as hata:
        gunluk(f"Claude öne getirilemedi: {hata!r}")


class Damla(QWidget):
    def __init__(self):
        super().__init__()
        # Çerçevesiz, her zaman üstte, görev çubuğunda görünmeyen, saydam pencere
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)

        self.tablo = QPixmap(str(TABLO))
        if self.tablo.isNull():
            raise SystemExit(f"Kare tablosu bulunamadı:\n{TABLO}")
        self.uyku_var = self.tablo.height() >= (UYKU_SATIRI + 1) * KARE_Y  # eski tabloda uyku satırı yok

        VERI_KLASORU.mkdir(parents=True, exist_ok=True)
        self.ayar = QSettings(str(AYAR_DOSYASI), QSettings.IniFormat)
        self.olcek = min(max(float(self.ayar.value("olcek", VARSAYILAN_OLCEK)), OLCEK_SINIR[0]), OLCEK_SINIR[1])
        self.imleci_takip = str(self.ayar.value("imleci_takip", "true")).lower() == "true"
        self.tam_ekranda_gizlen = str(self.ayar.value("tam_ekranda_gizlen", "true")).lower() == "true"
        self.tam_ekran_gizledi = False  # True: Damla'yı kullanıcı değil, tam ekran kuralı gizledi
        self.tam_ekran_yok_sayaci = 0   # art arda kaç denetimde tam ekran görülmedi
        self.yeni_surum = None          # bulunan güncellemenin bilgisi
        self.guncelleme_isi = None
        self.elle_denetim = False
        self.setFixedSize(round(KARE_G * self.olcek), round(KARE_Y * self.olcek))

        self.animasyon = "bosta"
        self.kare = 0
        self.tur = 0
        self.claude = None            # izleyiciden gelen son durum
        self.bekleyen = None          # sürükleme bitince oynatılacak tek seferlik animasyon
        self.bakis = None             # imlece bakarken gösterilen kare: (satır, sütun)
        self.basma_noktasi = None     # sol tuşa basılan ekran noktası
        self.surukleme_farki = None   # imleç ile pencere köşesi arasındaki fark
        self.surukleniyor = False
        self.son_imlec = QCursor.pos()
        self.son_imlec_hareketi = 0.0

        self.zamanlayici = QTimer(self)
        self.zamanlayici.setSingleShot(True)
        self.zamanlayici.timeout.connect(self.sonraki_kare)

        self.bakis_zamanlayici = QTimer(self)
        self.bakis_zamanlayici.timeout.connect(self.bakisi_guncelle)
        if self.imleci_takip:
            self.bakis_zamanlayici.start(120)
        self.kare_onbellegi = {}      # ölçeklenmiş kareler: her çizimde yeniden ölçeklenmesin

        self.tam_ekran_zamanlayici = QTimer(self)
        self.tam_ekran_zamanlayici.timeout.connect(self.tam_ekrani_denetle)
        if sys.platform == "win32":
            self.tam_ekran_zamanlayici.start(1000)

        # Konum: kayıtlıysa orası, değilse ana ekranın sağ alt köşesi
        ekran = QApplication.primaryScreen().availableGeometry()
        x, y = self.ayar.value("x"), self.ayar.value("y")
        hedef = QPoint(int(x), int(y)) if x is not None and y is not None else QPoint(ekran.right(), ekran.bottom())
        self.move(self.sinirla(hedef))

        self.tepsi_kur()
        self.oynat("selam")  # açılışta el sallar

        self.izleyici = ClaudeIzleyici(self)
        self.izleyici.durum_degisti.connect(self.claude_durumu)
        self.izleyici.is_bitti.connect(self.isi_kutla)
        self.izleyici.start(QThread.LowPriority)  # izleme, diğer programların önüne geçmesin

        if PAKET:
            self.acilisi_hazirla()
            son = float(self.ayar.value("son_guncelleme_denetimi", 0) or 0)
            if time.time() - son >= DENETIM_ARALIGI_SN:      # günde bir, açılıştan biraz sonra
                QTimer.singleShot(30000, self.guncelleme_denetle)

    # ---------- konum ve boyut ----------
    def sinirla(self, konum):
        """İstenen konumu, Damla ekrandan ve görev çubuğundan taşmayacak şekilde düzeltir."""
        merkez = konum + QPoint(self.width() // 2, self.height() // 2)
        ekran = (QApplication.screenAt(merkez) or self.screen()).availableGeometry()
        sol, ust, sag, alt = (round(v * self.olcek) for v in GORUNEN)
        x = max(ekran.left() + KENAR_PAYI - sol, min(konum.x(), ekran.right() - KENAR_PAYI - sag))
        y = max(ekran.top() + KENAR_PAYI - ust, min(konum.y(), ekran.bottom() + 1 - ALT_PAYI - alt))
        return QPoint(x, y)

    def boyut_ayarla(self, olcek):
        """Boyutu değiştirir; Damla'nın ayaklarının bastığı nokta yerinde kalır."""
        olcek = min(max(olcek, OLCEK_SINIR[0]), OLCEK_SINIR[1])
        ayak_x = self.x() + round(96 * self.olcek)
        ayak_y = self.y() + round(GORUNEN[3] * self.olcek)
        self.olcek = olcek
        self.kare_onbellegi.clear()
        self.setFixedSize(round(KARE_G * olcek), round(KARE_Y * olcek))
        self.move(self.sinirla(QPoint(ayak_x - round(96 * olcek), ayak_y - round(GORUNEN[3] * olcek))))
        self.update()
        self.ayarlari_kaydet()

    def ayarlari_kaydet(self):
        self.ayar.setValue("olcek", round(self.olcek, 3))
        self.ayar.setValue("x", self.x())
        self.ayar.setValue("y", self.y())
        self.ayar.setValue("imleci_takip", "true" if self.imleci_takip else "false")
        self.ayar.setValue("tam_ekranda_gizlen", "true" if self.tam_ekranda_gizlen else "false")
        self.ayar.sync()

    # ---------- animasyon ----------
    def oynat(self, ad):
        self.animasyon, self.kare, self.tur = ad, 0, 0
        self.bakis = None
        self.update()
        self.zamanlayici.start(ANIMASYONLAR[ad]["sure"][0])

    def sonraki_kare(self):
        a = ANIMASYONLAR[self.animasyon]
        self.kare += 1
        if self.kare >= a["kare"]:
            self.kare = 0
            self.tur += 1
            if a["tur"] and self.tur >= a["tur"]:  # tek seferlik animasyon bitti
                self.oynat(self.surekli_animasyon(bitti=self.animasyon))
                return
        self.update()
        self.zamanlayici.start(a["sure"][self.kare])

    def surekli_animasyon(self, bitti=None):
        """Claude'un o anki durumuna karşılık gelen animasyon. Claude kapalıysa önce uykuya dalar
        (bitti="uykuya_dalma" ise ya da zaten uyuyorsa doğrudan uyku)."""
        if self.claude == "yok" and self.uyku_var:
            return "uyku" if bitti == "uykuya_dalma" or self.animasyon == "uyku" else "uykuya_dalma"
        return {"calisiyor": "calisma", "yaziyor": "bekleme", "izin": "dikkat"}.get(self.claude, "bosta")

    def claude_durumu(self, durum):
        onceki, self.claude = self.claude, durum
        self.setWindowOpacity(0.55 if durum == "yok" else 1.0)  # Claude kapalıyken soluk
        if onceki == "calisiyor" and durum in ("bosta", "yaziyor"):
            hedef = "sevinc"                # cevap bitti
        elif durum == "yok" and onceki is not None:
            hedef = "uzulme"                # Claude kapandı
        else:
            hedef = self.surekli_animasyon()
        if not self.isVisible() and onceki is not None:
            return                          # gizliyken animasyon dönmesin; görününce güncel duruma geçer
        if self.surukleniyor:               # sürüklerken koşmayı bölme, bırakınca oynat
            self.bekleyen = hedef if hedef in ("sevinc", "uzulme") else None
        elif not (onceki is None and self.animasyon == "selam"):  # açılış selamını bölme
            self.oynat(hedef)

    def isi_kutla(self):
        """Claude arka planda işi bitirdi (bildirimden öğrenildi): sevin."""
        if self.surukleniyor:
            self.bekleyen = "sevinc"
        elif self.isVisible():
            self.oynat("sevinc")

    def bakisi_guncelle(self):
        """Boştayken ve imleç hareket ediyorken başını imlece çevirir."""
        yeni = None
        imlec = QCursor.pos()
        simdi = time.monotonic()
        if imlec != self.son_imlec:
            self.son_imlec, self.son_imlec_hareketi = imlec, simdi
        if (self.imleci_takip and self.animasyon == "bosta" and not self.surukleniyor
                and self.isVisible() and simdi - self.son_imlec_hareketi < BAKIS_SURESI_SN):
            merkez = self.pos() + QPoint(round(96 * self.olcek), round(95 * self.olcek))  # yüzün ortası
            dx, dy = imlec.x() - merkez.x(), imlec.y() - merkez.y()
            if math.hypot(dx, dy) > 110 * self.olcek:  # imleç Damla'nın üstündeyken bakmaz
                yon = round(math.degrees(math.atan2(dx, -dy)) / 22.5) % 16
                yeni = (BAKIS_SATIRI + yon // 8, yon % 8)
        if yeni != self.bakis:
            self.bakis = yeni
            self.update()

    def paintEvent(self, _olay):
        if self.bakis is not None and self.animasyon == "bosta":
            satir, sutun = self.bakis
        else:
            a = ANIMASYONLAR[self.animasyon]
            satir, sutun = a["satir"], (a["dizi"][self.kare] if "dizi" in a else self.kare)
        oran = self.devicePixelRatioF()
        anahtar = (satir, sutun, oran)
        kare = self.kare_onbellegi.get(anahtar)
        if kare is None:
            kare = self.tablo.copy(QRect(sutun * KARE_G, satir * KARE_Y, KARE_G, KARE_Y)).scaled(
                round(self.width() * oran), round(self.height() * oran),
                Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            kare.setDevicePixelRatio(oran)
            self.kare_onbellegi[anahtar] = kare
        p = QPainter(self)
        p.drawPixmap(0, 0, kare)
        p.end()

    # ---------- fare ----------
    def mousePressEvent(self, olay):
        if olay.button() == Qt.LeftButton:
            self.basma_noktasi = olay.globalPosition().toPoint()
            self.surukleme_farki = self.basma_noktasi - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, olay):
        if self.surukleme_farki is None:
            return
        imlec = olay.globalPosition().toPoint()
        if not self.surukleniyor:
            if (imlec - self.basma_noktasi).manhattanLength() < SURUKLEME_ESIGI:
                return
            self.surukleniyor = True
            self.setCursor(Qt.ClosedHandCursor)   # el imleci yalnızca sürüklerken
        eski_x = self.x()
        self.move(self.sinirla(imlec - self.surukleme_farki))
        dx = self.x() - eski_x
        yon = "kos_sag" if dx > 0 else "kos_sol" if dx < 0 else None
        if yon and self.animasyon != yon:
            self.oynat(yon)
        elif yon is None and self.animasyon not in ("kos_sag", "kos_sol"):
            self.oynat("kos_sag")  # yalnızca dikey sürüklemede de koşsun

    def mouseReleaseEvent(self, olay):
        if olay.button() != Qt.LeftButton:
            return
        tiklandi = self.basma_noktasi is not None and not self.surukleniyor
        self.surukleme_farki = self.basma_noktasi = None
        if self.surukleniyor:
            self.surukleniyor = False
            self.unsetCursor()
            self.oynat(self.bekleyen or self.surekli_animasyon())
            self.bekleyen = None
            self.ayarlari_kaydet()
        elif tiklandi:
            claudeu_one_getir()               # tek tık: Claude'u aç / öne getir

    def mouseDoubleClickEvent(self, olay):
        if olay.button() == Qt.LeftButton:
            self.surukleme_farki = self.basma_noktasi = None
            self.oynat("ziplama")

    def wheelEvent(self, olay):
        if olay.modifiers() & Qt.ControlModifier:
            self.boyut_ayarla(self.olcek + (0.05 if olay.angleDelta().y() > 0 else -0.05))

    # ---------- menü ve sistem tepsisi ----------
    def menu_olustur(self, menu=None):
        menu = menu or QMenu()
        menu.clear()
        boyut = menu.addMenu("Boyut")
        grup = QActionGroup(menu)
        for ad, olcek in BOYUTLAR:
            eylem = QAction(ad, menu, checkable=True)
            eylem.setChecked(abs(self.olcek - olcek) < 0.01)
            eylem.triggered.connect(lambda _=False, o=olcek: self.boyut_ayarla(o))
            grup.addAction(eylem)
            boyut.addAction(eylem)
        takip = menu.addAction("İmlece bak")
        takip.setCheckable(True)
        takip.setChecked(self.imleci_takip)
        takip.triggered.connect(self.takibi_degistir)
        tam = menu.addAction("Tam ekranda gizlen")
        tam.setCheckable(True)
        tam.setChecked(self.tam_ekranda_gizlen)
        tam.triggered.connect(self.tam_ekran_ayari)
        if PAKET:
            acilis = menu.addAction("Bilgisayar açılınca başlat")
            acilis.setCheckable(True)
            acilis.setChecked(acilista_baslat_durumu() is not None)
            acilis.triggered.connect(self.acilis_ayari)
        menu.addAction("Claude'u aç", claudeu_one_getir)
        menu.addAction("Zıpla", lambda: self.oynat("ziplama"))
        menu.addSeparator()
        if self.yeni_surum is not None:
            menu.addAction(f"Güncelle ({self.yeni_surum['surum']})", self.guncellemeyi_kur)
        else:
            menu.addAction("Güncellemeleri kontrol et", lambda: self.guncelleme_denetle(elle=True))
        menu.addAction("Gizle" if self.isVisible() else "Göster", self.goster_gizle)
        menu.addAction("Kapat", self.kapat)
        return menu

    def takibi_degistir(self, acik):
        self.imleci_takip = acik
        if acik:
            self.bakis_zamanlayici.start(120)
        else:
            self.bakis_zamanlayici.stop()
            self.bakisi_guncelle()
        self.ayarlari_kaydet()

    def gorunurluk(self, gorunur):
        self.setVisible(gorunur)
        if gorunur:                          # gizliyken animasyon boşuna dönmesin
            self.oynat(self.surekli_animasyon())
        else:
            self.zamanlayici.stop()

    def goster_gizle(self):
        self.tam_ekran_gizledi = False
        self.gorunurluk(not self.isVisible())

    def tam_ekran_ayari(self, acik):
        self.tam_ekranda_gizlen = acik
        if not acik and self.tam_ekran_gizledi:   # ayar kapatılınca hemen geri gel
            self.tam_ekran_gizledi = False
            self.gorunurluk(True)
        self.ayarlari_kaydet()

    def tam_ekrani_denetle(self):
        """Aynı ekranda tam ekran bir uygulama (oyun, video, sunum) öndeyken Damla'yı gizler."""
        tam_ekran = self.tam_ekranda_gizlen and (self.isVisible() or self.tam_ekran_gizledi) \
            and onde_tam_ekran_var_mi(int(self.winId()))
        self.tam_ekran_yok_sayaci = 0 if tam_ekran else self.tam_ekran_yok_sayaci + 1
        if tam_ekran and self.isVisible():
            self.tam_ekran_gizledi = True
            self.gorunurluk(False)
            gunluk("Tam ekran uygulama algılandı; Damla gizlendi.")
        elif self.tam_ekran_gizledi and self.tam_ekran_yok_sayaci >= 2 and self.tam_ekranda_gizlen:
            # anlık pencere değişimlerinde yanıp sönmesin: iki denetim üst üste tam ekran yoksa geri gel
            self.tam_ekran_gizledi = False
            self.gorunurluk(True)
            gunluk("Tam ekran bitti; Damla geri geldi.")

    def contextMenuEvent(self, olay):
        self._menu = self.menu_olustur()
        self._menu.exec(olay.globalPos())

    def tepsi_kur(self):
        g = GORUNEN
        simge = QIcon(self.tablo.copy(g[0], g[1], g[2] - g[0], g[3] - g[1]))
        QApplication.setWindowIcon(simge)
        self.tepsi = QSystemTrayIcon(simge, self)
        self.tepsi.setToolTip(f"Damla {SURUM}")
        self.tepsi.activated.connect(self.tepsi_tiklandi)
        self.tepsi_menusu = QMenu()
        self.tepsi_menusu.aboutToShow.connect(lambda: self.menu_olustur(self.tepsi_menusu))
        self.tepsi.setContextMenu(self.tepsi_menusu)   # sağ tık: menü
        self.tepsi.show()

    def tepsi_tiklandi(self, neden):
        if neden == QSystemTrayIcon.Trigger:        # sol tık: göster / gizle
            self.goster_gizle()

    # ---------- bilgisayar açılınca başlatma ----------
    def acilisi_hazirla(self):
        """İlk çalıştırmada açılışta başlatmayı açar; exe taşındıysa kayıtlı yolu günceller."""
        if self.ayar.value("acilis_ayarlandi") is None:
            acilista_baslat_ayarla(True)
            self.ayar.setValue("acilis_ayarlandi", "true")
            self.ayar.sync()
        elif acilista_baslat_durumu() not in (None, acilis_komutu()):
            acilista_baslat_ayarla(True)

    def acilis_ayari(self, acik):
        acilista_baslat_ayarla(acik)

    # ---------- güncelleme ----------
    def guncelleme_denetle(self, elle=False):
        if self.guncelleme_isi is not None and not self.guncelleme_isi.wait(100):
            return                         # zaten bir denetim ya da indirme sürüyor
        self.elle_denetim = elle
        self.ayar.setValue("son_guncelleme_denetimi", int(time.time()))
        self.guncelleme_isi = GuncellemeIsi(self)
        self.guncelleme_isi.bulundu.connect(self.guncelleme_bulundu)
        self.guncelleme_isi.guncel.connect(self.guncelleme_yok)
        self.guncelleme_isi.hata.connect(self.guncelleme_hatasi)
        self.guncelleme_isi.start()

    def guncelleme_bulundu(self, bilgi):
        ilk = self.yeni_surum is None
        self.yeni_surum = bilgi
        self.tepsi.setToolTip(f"Damla {SURUM} (yeni sürüm: {bilgi['surum']})")
        gunluk(f"Yeni sürüm bulundu: {bilgi['surum']}")
        if self.elle_denetim:
            self.guncellemeyi_kur()
        elif ilk:
            self.tepsi.showMessage("Damla", f"Yeni sürüm hazır: {bilgi['surum']}. "
                                   "Kurmak için Damla'ya sağ tıklayıp \"Güncelle\"yi seç.")

    def guncelleme_yok(self):
        if self.elle_denetim:
            self.bilgi_kutusu(f"Damla güncel (sürüm {SURUM}).")

    def guncelleme_hatasi(self, mesaj):
        gunluk(f"Güncelleme hatası: {mesaj}")
        if self.elle_denetim:
            self.bilgi_kutusu(f"Güncelleme tamamlanamadı:\n{mesaj}\n\nŞu anki sürüm çalışmaya devam ediyor.",
                              uyari=True)

    def bilgi_kutusu(self, metin, uyari=False, soru=False):
        kutu = QMessageBox(QMessageBox.Warning if uyari else QMessageBox.Question if soru
                           else QMessageBox.Information, "Damla", metin)
        kutu.setWindowFlag(Qt.WindowStaysOnTopHint)
        if soru:
            kutu.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
            kutu.button(QMessageBox.Yes).setText("Güncelle")
            kutu.button(QMessageBox.No).setText("Sonra")
        return kutu.exec() == QMessageBox.Yes

    def guncellemeyi_kur(self):
        """Onay alır, kurulumu indirir, özetini doğrular, sessizce kurar ve Damla'yı yeniden başlatır."""
        bilgi = self.yeni_surum
        if bilgi is None:
            return
        if self.guncelleme_isi is not None and not self.guncelleme_isi.wait(3000):
            return                         # önceki denetim ya da indirme hâlâ sürüyor
        if not PAKET:
            self.bilgi_kutusu(f"Yeni sürüm var: {bilgi['surum']}.\n"
                              "Kaynak koddan çalışırken kendiliğinden kurulmaz.")
            return
        notlar = bilgi["notlar"][:600] + ("…" if len(bilgi["notlar"]) > 600 else "")
        if not self.bilgi_kutusu(f"Damla {bilgi['surum']} hazır (şu an {SURUM}).\n\n{notlar}\n\n"
                                 "Şimdi indirilip kurulsun mu? Damla kısa süre kapanıp yeniden açılır.",
                                 soru=True):
            return
        self.elle_denetim = True
        self.tepsi.setToolTip(f"Damla {SURUM} (güncelleme indiriliyor…)")
        self.guncelleme_isi = GuncellemeIsi(self, bilgi)
        self.guncelleme_isi.indirildi.connect(self.kurulumu_baslat)
        self.guncelleme_isi.hata.connect(self.guncelleme_hatasi)
        self.guncelleme_isi.start()

    def kurulumu_baslat(self, yol):
        gunluk(f"Güncelleme doğrulandı, kurulum başlatılıyor: {os.path.basename(yol)}")
        try:
            subprocess.Popen([yol, "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/SP-"],
                             cwd=os.path.dirname(yol) or None, close_fds=True,
                             creationflags=getattr(subprocess, "DETACHED_PROCESS", 0)
                             | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        except OSError as hata:
            self.guncelleme_hatasi(f"kurulum başlatılamadı: {hata}")
            return
        self.kapat()   # kurulum dosyaları değiştirir ve Damla'yı yeniden açar

    def kapat(self):
        self.ayarlari_kaydet()
        self.tepsi.hide()
        self.izleyici.requestInterruption()
        self.izleyici.wait(2000)
        QApplication.quit()


if __name__ == "__main__":
    if "--surum" in sys.argv:                 # derleme betiği için: sürüm numarasını yazdır
        print(SURUM)
        sys.exit(0)
    if "--ozet" in sys.argv:                  # derleme betiği için: SHA256SUMS.txt üret
        print(ozet_dosyasi_yaz(sys.argv[sys.argv.index("--ozet") + 1]))
        sys.exit(0)
    uygulama = QApplication(sys.argv)
    VERI_KLASORU.mkdir(parents=True, exist_ok=True)
    kilit = QLockFile(str(VERI_KLASORU / "damla.lock"))  # aynı anda yalnızca bir Damla çalışsın
    kilit.setStaleLockTime(0)
    if not kilit.tryLock(100):
        gunluk("Damla zaten çalışıyor; ikinci kopya açılmadı.")
        sys.exit(0)
    gunlugu_kisalt()
    gunluk(f"Damla {SURUM} başlıyor.")
    uygulama.setQuitOnLastWindowClosed(False)  # gizlenince uygulama kapanmasın
    damla = Damla()
    damla.show()
    sys.exit(uygulama.exec())
