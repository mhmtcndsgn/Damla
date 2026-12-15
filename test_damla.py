# -*- coding: utf-8 -*-
"""Damla testleri. Çalıştır:  python -m unittest -v   (Windows gerekmez; ekransız da çalışır)"""
import hashlib
import http.server
import json
import os
import sys
import tempfile
import threading
import types
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import damla


class SahteSunucu:
    """GitHub yayınını taklit eden yerel sunucu."""

    def __init__(self, surum="9.9.9", bozuk_ozet=False, ozet_yok=False, kurulum=b"KURULUM" * 1000):
        self.kurulum = kurulum
        ad = f"Damla-Kurulum-{surum}.exe"
        ozet = hashlib.sha256(kurulum).hexdigest()
        if bozuk_ozet:
            ozet = "0" * 64
        dis = self

        class Isleyici(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                taban = f"http://127.0.0.1:{dis.port}/indir/"
                if self.path == "/son":
                    dosyalar = [{"name": ad, "browser_download_url": taban + ad}]
                    if not ozet_yok:
                        dosyalar.append({"name": "SHA256SUMS.txt", "browser_download_url": taban + "SHA256SUMS.txt"})
                    dosyalar.append({"name": "Damla-Kurulum-9.9.8.exe",
                                     "browser_download_url": "http://kotu.example/Damla-Kurulum-9.9.8.exe"})
                    govde = json.dumps({"tag_name": "v" + surum, "body": "Yenilikler", "assets": dosyalar}).encode()
                elif self.path == "/indir/" + ad:
                    govde = dis.kurulum
                elif self.path == "/indir/SHA256SUMS.txt":
                    govde = f"{ozet}  {ad}\n".encode()
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.send_header("Content-Length", str(len(govde)))
                self.end_headers()
                self.wfile.write(govde)

        self.sunucu = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Isleyici)
        self.port = self.sunucu.server_address[1]
        threading.Thread(target=self.sunucu.serve_forever, daemon=True).start()
        self.api = f"http://127.0.0.1:{self.port}/son"
        self.onek = f"http://127.0.0.1:{self.port}/indir/"

    def kapat(self):
        self.sunucu.shutdown()


class GuncellemeTestleri(unittest.TestCase):
    def setUp(self):
        damla._SINAMA_HTTP = True
        self.addCleanup(setattr, damla, "_SINAMA_HTTP", False)

    def sunucu(self, **kw):
        s = SahteSunucu(**kw)
        self.addCleanup(s.kapat)
        return s

    def test_surum_ayirma(self):
        self.assertEqual(damla.surum_ayir("v1.2.0"), (1, 2, 0))
        self.assertEqual(damla.surum_ayir("1.10.3"), (1, 10, 3))
        self.assertIsNone(damla.surum_ayir("1.2"))
        self.assertIsNone(damla.surum_ayir("v1.2.0-beta"))
        self.assertIsNone(damla.surum_ayir(None))
        self.assertGreater(damla.surum_ayir("1.10.0"), damla.surum_ayir("1.9.9"))

    def test_yeni_surum_bulunur(self):
        s = self.sunucu()
        b = damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.2.0")
        self.assertEqual(b["surum"], "9.9.9")
        self.assertEqual(b["kurulum_adi"], "Damla-Kurulum-9.9.9.exe")
        self.assertTrue(b["kurulum_url"].startswith(s.onek))
        self.assertEqual(b["notlar"], "Yenilikler")

    def test_ayni_ya_da_eski_surum_sunulmaz(self):
        s = self.sunucu(surum="1.2.0")
        self.assertIsNone(damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.2.0"))
        self.assertIsNone(damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.3.0"))

    def test_baska_adresteki_dosya_kabul_edilmez(self):
        s = self.sunucu()
        self.assertIsNone(damla.guncelleme_bilgisi(s.api, "http://baska.example/", simdiki="1.2.0"))

    def test_ozet_dosyasi_yoksa_sunulmaz(self):
        s = self.sunucu(ozet_yok=True)
        self.assertIsNone(damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.2.0"))

    def test_indirme_ve_dogrulama(self):
        s = self.sunucu()
        b = damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.2.0")
        with tempfile.TemporaryDirectory() as k:
            (damla.Path(k) / "Damla-Kurulum-0.0.1.exe").write_bytes(b"")   # eski indirme temizlenmeli
            yol = damla.guncellemeyi_indir(b, k)
            self.assertEqual(damla.Path(yol).read_bytes(), s.kurulum)
            self.assertEqual(os.listdir(k), ["Damla-Kurulum-9.9.9.exe"])

    def test_bozuk_indirme_reddedilir(self):
        s = self.sunucu(bozuk_ozet=True)
        b = damla.guncelleme_bilgisi(s.api, s.onek, simdiki="1.2.0")
        with tempfile.TemporaryDirectory() as k:
            with self.assertRaises(ValueError):
                damla.guncellemeyi_indir(b, k)
            self.assertEqual(os.listdir(k), [])        # doğrulanmayan dosya diske yazılmaz

    def test_ag_yoksa_hata_verir_cokmez(self):
        with self.assertRaises(Exception):
            damla.guncelleme_bilgisi("http://127.0.0.1:9/son", "http://127.0.0.1:9/", simdiki="1.2.0")

    def test_https_olmayan_adres_reddedilir(self):
        damla._SINAMA_HTTP = False
        with self.assertRaises(ValueError):
            damla._indir("http://example.com/x")

    def test_buyuk_dosya_reddedilir(self):
        s = self.sunucu()
        with self.assertRaises(ValueError):
            damla._indir(s.onek + "Damla-Kurulum-9.9.9.exe", sinir=100)

    def test_ozet_dosyasi_yazma(self):
        with tempfile.TemporaryDirectory() as k:
            yol = os.path.join(k, "Damla-Kurulum-1.2.0.exe")
            damla.Path(yol).write_bytes(b"abc")
            ozet = damla.ozet_dosyasi_yaz(yol)
            self.assertEqual(ozet, hashlib.sha256(b"abc").hexdigest())
            self.assertEqual((damla.Path(k) / "SHA256SUMS.txt").read_text(), f"{ozet}  Damla-Kurulum-1.2.0.exe\n")


class AcilisTestleri(unittest.TestCase):
    """Windows kayıt defteri taklit edilerek sınanır."""

    def setUp(self):
        self.kayit = {}
        dis = self

        class Anahtar:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

        def query(anahtar, ad):
            if ad not in dis.kayit:
                raise FileNotFoundError(ad)
            return dis.kayit[ad], 1

        def delete(anahtar, ad):
            if ad not in dis.kayit:
                raise FileNotFoundError(ad)
            del dis.kayit[ad]

        sahte = types.SimpleNamespace(
            HKEY_CURRENT_USER=1, KEY_SET_VALUE=2, REG_SZ=1,
            OpenKey=lambda *a, **k: Anahtar(), QueryValueEx=query, DeleteValue=delete,
            SetValueEx=lambda anahtar, ad, _r, _t, deger: dis.kayit.__setitem__(ad, deger))
        yama = mock.patch.dict(sys.modules, {"winreg": sahte})
        yama.start()
        self.addCleanup(yama.stop)

    def test_ac_kapat(self):
        self.assertIsNone(damla.acilista_baslat_durumu())
        self.assertTrue(damla.acilista_baslat_ayarla(True))
        self.assertEqual(damla.acilista_baslat_durumu(), f'"{sys.executable}"')
        self.assertTrue(damla.acilista_baslat_ayarla(False))
        self.assertIsNone(damla.acilista_baslat_durumu())
        self.assertTrue(damla.acilista_baslat_ayarla(False))   # zaten kapalıyken hata vermez


class DurumTestleri(unittest.TestCase):
    def test_arka_planda_bitti_bildirimi(self):
        b = damla.DurumBirlestirici()
        sira = [("bosta", True), ("calisiyor", True), ("calisiyor", False)]
        self.assertEqual([b.birlestir(*x) for x in sira], ["bosta", "calisiyor", "calisiyor"])
        b.bildirim("Claude | Claude finished the response")
        self.assertEqual(b.birlestir("calisiyor", False), "bosta")      # bayat düğme yok sayılır
        self.assertEqual(b.birlestir("bosta", True), "bosta")
        self.assertEqual(b.birlestir("calisiyor", True), "calisiyor")   # yeni mesaj

    def test_arka_planda_izin_bildirimi(self):
        b = damla.DurumBirlestirici()
        b.birlestir("bosta", False)
        b.bildirim("Sohbet | Claude needs your input to continue")
        self.assertEqual(b.birlestir("bosta", False), "izin")
        self.assertEqual(b.birlestir("calisiyor", True), "calisiyor")   # öne gelince normale döner

    def test_claude_kapaninca(self):
        b = damla.DurumBirlestirici()
        b.bildirim("x | Claude needs your input to continue")
        self.assertEqual(b.birlestir("yok", False), "yok")
        self.assertEqual(b.birlestir("bosta", False), "bosta")

    def test_animasyon_tablosu_tutarli(self):
        for ad, a in damla.ANIMASYONLAR.items():
            self.assertEqual(len(a["sure"]), a["kare"], ad)
            if "dizi" in a:
                self.assertEqual(len(a["dizi"]), a["kare"], ad)
            self.assertLess(max(a.get("dizi", range(a["kare"]))), 8, ad)


class PencereTestleri(unittest.TestCase):
    """Pencere ekransız ortamda açılır; Claude durumları elle verilir."""

    @classmethod
    def setUpClass(cls):
        from PySide6.QtWidgets import QApplication
        cls.uygulama = QApplication.instance() or QApplication([])
        cls.klasor = tempfile.TemporaryDirectory()
        cls.yama = mock.patch.object(damla, "AYAR_DOSYASI", damla.Path(cls.klasor.name) / "ayar.ini")
        cls.yama.start()
        cls.izleyici_yamasi = mock.patch.object(damla.ClaudeIzleyici, "run", lambda self: None)
        cls.izleyici_yamasi.start()   # testte gerçek Claude penceresi ve bildirimler izlenmez
        cls.d = damla.Damla()
        cls.d.show()

    @classmethod
    def tearDownClass(cls):
        cls.d.izleyici.requestInterruption()
        cls.d.izleyici.wait(2000)
        cls.d.tepsi.hide()
        cls.d.close()
        cls.izleyici_yamasi.stop()
        cls.yama.stop()
        cls.klasor.cleanup()

    def test_tablo_ve_uyku_satiri(self):
        self.assertFalse(self.d.tablo.isNull())
        self.assertEqual(self.d.tablo.width(), 8 * damla.KARE_G)
        self.assertTrue(self.d.uyku_var)

    def test_durum_gecisleri(self):
        d = self.d
        beklenen = [("bosta", "bosta"), ("yaziyor", "bekleme"), ("calisiyor", "calisma"), ("izin", "dikkat"),
                    ("calisiyor", "calisma"), ("bosta", "sevinc"), ("yok", "uzulme"), ("bosta", "bosta")]
        d.claude_durumu("bosta")
        d.oynat("bosta")
        for durum, animasyon in beklenen:
            d.claude_durumu(durum)
            self.assertEqual(d.animasyon, animasyon, durum)

    def test_izin_sirasinda_erken_sevinmez(self):
        d = self.d
        d.claude_durumu("calisiyor")
        d.claude_durumu("izin")
        self.assertEqual(d.animasyon, "dikkat")
        d.claude_durumu("bosta")
        self.assertEqual(d.animasyon, "bosta")

    def test_bildirimden_kutlama(self):
        d = self.d
        d.claude_durumu("bosta")
        d.oynat("bosta")
        d.isi_kutla()
        self.assertEqual(d.animasyon, "sevinc")

    def test_ekran_disina_cikmaz(self):
        d = self.d
        g = d.screen().availableGeometry()
        from PySide6.QtCore import QPoint
        p = d.sinirla(QPoint(99999, 99999))
        self.assertLessEqual(p.y() + round(damla.GORUNEN[3] * d.olcek), g.bottom() + 1)
        p = d.sinirla(QPoint(-99999, -99999))
        self.assertGreaterEqual(p.x() + round(damla.GORUNEN[0] * d.olcek), g.left())

    def test_menu_ve_guncelleme_ogesi(self):
        d = self.d
        d.yeni_surum = None
        menu = d.menu_olustur()
        adlar = [a.text() for a in menu.actions()]
        self.assertIn("Güncellemeleri kontrol et", adlar)
        d.yeni_surum = {"surum": "9.9.9", "notlar": ""}
        menu = d.menu_olustur()
        adlar = [a.text() for a in menu.actions()]
        self.assertIn("Güncelle (9.9.9)", adlar)
        d.yeni_surum = None

    def test_bastan_sona_guncelleme_akisi(self):
        """Denetle -> bulundu -> onay -> indir -> doğrula -> sessiz kurulum -> kapan."""
        import functools
        from PySide6.QtTest import QTest
        d = self.d
        s = SahteSunucu()
        self.addCleanup(s.kapat)
        damla._SINAMA_HTTP = True
        self.addCleanup(setattr, damla, "_SINAMA_HTTP", False)
        hedef = tempfile.TemporaryDirectory()
        self.addCleanup(hedef.cleanup)
        with mock.patch.object(damla, "guncelleme_bilgisi",
                               functools.partial(damla.guncelleme_bilgisi, s.api, s.onek, "1.2.0")), \
                mock.patch.object(damla, "guncellemeyi_indir",
                                  functools.partial(damla.guncellemeyi_indir, hedef_klasor=hedef.name)), \
                mock.patch.object(damla, "PAKET", True), \
                mock.patch.object(d, "bilgi_kutusu", return_value=True) as kutu, \
                mock.patch.object(damla.subprocess, "Popen") as popen, \
                mock.patch.object(d, "kapat") as kapat:
            d.guncelleme_denetle(elle=True)
            for _ in range(100):
                QTest.qWait(50)
                if kapat.called:
                    break
            self.assertTrue(kutu.called)
            self.assertIn("9.9.9", kutu.call_args[0][0])
            yol = popen.call_args[0][0][0]
            self.assertTrue(yol.endswith("Damla-Kurulum-9.9.9.exe"))
            self.assertEqual(damla.Path(yol).read_bytes(), s.kurulum)
            kapat.assert_called_once()
        d.yeni_surum = None

    def test_bozuk_guncelleme_kurulmaz(self):
        import functools
        from PySide6.QtTest import QTest
        d = self.d
        s = SahteSunucu(bozuk_ozet=True)
        self.addCleanup(s.kapat)
        damla._SINAMA_HTTP = True
        self.addCleanup(setattr, damla, "_SINAMA_HTTP", False)
        hedef = tempfile.TemporaryDirectory()
        self.addCleanup(hedef.cleanup)
        mesajlar = []
        with mock.patch.object(damla, "guncelleme_bilgisi",
                               functools.partial(damla.guncelleme_bilgisi, s.api, s.onek, "1.2.0")), \
                mock.patch.object(damla, "guncellemeyi_indir",
                                  functools.partial(damla.guncellemeyi_indir, hedef_klasor=hedef.name)), \
                mock.patch.object(damla, "PAKET", True), \
                mock.patch.object(d, "bilgi_kutusu", side_effect=lambda m, **k: mesajlar.append(m) or True), \
                mock.patch.object(damla.subprocess, "Popen") as popen, \
                mock.patch.object(d, "kapat") as kapat:
            d.guncelleme_denetle(elle=True)
            for _ in range(100):
                QTest.qWait(50)
                if len(mesajlar) >= 2:
                    break
            popen.assert_not_called()
            kapat.assert_not_called()
            self.assertIn("uyuşmuyor", mesajlar[-1])
            self.assertEqual(os.listdir(hedef.name), [])
        d.yeni_surum = None

    def test_kaynak_koddan_kurulum_yapilmaz(self):
        d = self.d
        d.yeni_surum = {"surum": "9.9.9", "notlar": "", "kurulum_adi": "x", "kurulum_url": "x", "ozet_url": "x"}
        with mock.patch.object(d, "bilgi_kutusu", return_value=True) as kutu, \
                mock.patch.object(damla.subprocess, "Popen") as popen:
            d.guncellemeyi_kur()
            self.assertTrue(kutu.called)
            popen.assert_not_called()
        d.yeni_surum = None

    def test_kurulum_sessiz_baslatilir_ve_damla_kapanir(self):
        d = self.d
        with mock.patch.object(damla.subprocess, "Popen") as popen, mock.patch.object(d, "kapat") as kapat:
            d.kurulumu_baslat(r"C:\Temp\Damla-Kurulum-9.9.9.exe")
            komut = popen.call_args[0][0]
            self.assertEqual(komut[0], r"C:\Temp\Damla-Kurulum-9.9.9.exe")
            self.assertIn("/VERYSILENT", komut)
            kapat.assert_called_once()


if __name__ == "__main__":
    unittest.main()
