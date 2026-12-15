# Damla

Claude masaüstü uygulamasının yanında duran küçük bir masaüstü maskotu. Claude ne yapıyorsa
Damla ona göre davranır: çalışırken laptopunu açar, iş bitince sevinir, senden izin istendiğinde
el sallar.

> Damla, Anthropic'in resmi bir ürünü değildir ve Anthropic ile bir bağlantısı yoktur.
> Kişisel bir projedir. *(English summary below.)*

## Ne yapar

| Claude'da ne oluyor | Damla ne yapıyor |
|---|---|
| Sen mesaj yazıyorsun | Bekler |
| Claude cevap yazıyor | Laptopunda çalışır |
| Cevap bitti | Sevinir |
| Claude senden izin ya da cevap bekliyor | El sallayarak dikkatini çeker |
| Claude kapandı | Üzülür, sonra uyur; Claude açılınca uyanır |

Ayrıca:

- Tek tıkla Claude penceresini öne getirir, çift tıkla zıplar.
- Sürüklediğin yöne koşar; ekranın dışına ve görev çubuğunun üstüne çıkmaz.
- Boştayken fare imlecine bakar.
- Tam ekran bir uygulama (video, oyun, sunum) öndeyken kendini gizler.
- Sağ tık menüsünden boyutu, açılışta başlamayı ve diğer ayarları değiştirebilirsin.

## Kurulum

1. [Son sürüm](https://github.com/mhmtcndsgn/Damla/releases/latest) sayfasından
   `Damla-Kurulum-x.y.z.exe` dosyasını indir.
2. Çalıştır. Yönetici izni gerekmez; yalnızca senin kullanıcı hesabına kurulur.
3. Windows "bilinmeyen yayıncı" uyarısı gösterebilir, çünkü kurulum dosyası imzalı değil.
   "Ek bilgi" > "Yine de çalıştır" ile devam edebilirsin.

Kaldırmak için Windows'un "Uygulamalar" ayarlarından Damla'yı kaldırman yeterli.

## Gereksinimler ve sınırlar

- Yalnızca **Windows 10/11** ve yalnızca **Claude masaüstü uygulaması** ile çalışır
  (tarayıcıdaki Claude'u göremez).
- Claude'un arayüz dili **İngilizce** olmalı. Damla, Claude penceresindeki düğmeleri adlarından
  tanır; başka dilde bu adlar değişir.
- Claude arka plandayken ekranını yenilemez. Damla o sırada işin bittiğini ve izin isteklerini
  Claude'un Windows bildirimlerinden öğrenir. Claude'un bildirimlerini kapatırsan ya da Windows
  bildirimlere erişim izni vermezse, Damla bunları ancak Claude'a döndüğünde fark eder.
- Claude'un arayüzü bir güncellemeyle değişirse Damla'nın tanıdığı adların da güncellenmesi
  gerekebilir.

## Gizlilik

- Damla yalnızca **okur**: Claude penceresindeki düğme adlarına ve Claude'un kendi bildirimlerine
  bakar. Hiçbir şeye tıklamaz, yazmaz.
- Sohbetlerinin içeriğini okumaz ve hiçbir yere göndermez.
- İnternete yalnızca güncelleme denetimi için, GitHub'daki bu deponun yayın sayfasına bağlanır.
- Ayarlar ve günlük dosyası bilgisayarında, `%APPDATA%\Damla` klasöründe durur.

## Güncelleme

Damla günde bir kez yeni sürüm olup olmadığına bakar. Yeni sürüm varsa sağ tık menüsünde
**Güncelle** seçeneği belirir; menüden **Güncellemeleri kontrol et** ile elle de bakabilirsin.
Onay verirsen Damla kurulum dosyasını indirir, SHA-256 özetini aynı yayındaki `SHA256SUMS.txt`
ile doğrular, sessizce kurar ve yeniden açılır. Özet uyuşmazsa hiçbir şey kurulmaz.

## Kaynak koddan çalıştırma ve derleme

```
pip install -r requirements.txt
python damla.py
```

Testler: `python -m unittest -v`

`exe_yap.bat` uygulamayı `dist\Damla` klasörüne derler. [Inno Setup 6](https://jrsoftware.org/isinfo.php)
kuruluysa ayrıca `dist\Damla-Kurulum-x.y.z.exe` ve `dist\SHA256SUMS.txt` dosyalarını üretir.
Yayınlar GitHub Actions ile de derlenebilir: *Actions > Damla derle ve yayınla > Run workflow*.

## Lisans / License

Kaynak kod [MIT lisansı](LICENSE) ile sunulur. Damla karakterinin çizimleri (`damla.png`,
`damla.ico`) ve "Damla" adı bu lisansın kapsamında değildir; tüm hakları Mehmet Can Düşgün'e
aittir. Kendi maskotunu yapmak istersen `damla.png` dosyasını aynı düzende (192 × 208 piksellik
kareler) kendi çizimlerinle değiştirebilirsin.

---

## English summary

Damla is a small desktop mascot for the Claude desktop app on Windows. It watches the state of
the Claude window and reacts: it works on a laptop while Claude is responding, celebrates when
the response is done, waves when Claude needs your permission or input, and falls asleep when
Claude is closed.

- **Unofficial.** Damla is a personal project and is not affiliated with Anthropic.
- **Requirements.** Windows 10/11, the Claude desktop app, and Claude's interface language set
  to English (buttons are recognised by their names).
- **Privacy.** Read-only: it looks at button names in the Claude window and at Claude's own
  Windows notifications. It does not read or send your conversations. The only network access
  is the update check against this repository's releases.
- **Install.** Download `Damla-Kurulum-x.y.z.exe` from the latest release. The installer is
  unsigned, so Windows may show an "unknown publisher" warning.
- **License.** Source code is MIT. The Damla artwork and name are not covered by the MIT
  license; all rights reserved.
