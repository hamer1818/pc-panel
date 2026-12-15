# Ana Plan — adım adım

**[SEN]** = senin yapacağın iş · **[CLAUDE]** = benim yapacağım iş · **[BİRLİKTE]** = ikimiz

Her fazın sonunda: Claude `gunluk.md`'yi ve bu dosyadaki kutucukları günceller, sen onaylarsan commit atılır.

---

## Faz 0 — Hazırlık
Amaç: proje klasörü, araçlar ve kartın bilgisayarda görünmesi.

- [x] **[SEN]** Proje klasörünü seç → `/mnt/veri/yazilim/esp32-lcd-controller-card`
- [x] **[CLAUDE]** Klasöre bu dokümanları taşı, `git init` yap, `.gitignore` ekle.
- [x] **[SEN]** Seri port izni için `uucp` grubu → kullanıcı zaten bu grupta, gerek kalmadı.
- [ ] **[SEN]** Test için yardımcı araçları kur:
      ```bash
      sudo pacman -S --needed playerctl python-pipx
      ```
- [x] **[CLAUDE]** PlatformIO'yu kullanıcı alanına kur → `~/.platformio/penv` venv'ine kuruldu (6.2.0), `~/.local/bin/pio` bağlantısı.
- [x] **[SEN]** Kartı bilgisayara tak → ilk denemede yanlış giriş; "USB-UART" girişine takınca tanındı.
- [x] **[CLAUDE]** Kartın göründüğünü doğrula ve fabrika yazılımının seri çıktısını oku → `/dev/ttyACM1`,
      CH343; çip/flash/PSRAM esptool ile okundu (16 MB flash, 8 MB PSRAM). Ayrıntı: `01-donanim.md`.

**Bitti ölçütü:** `pio` komutu çalışıyor, kart `/dev/ttyACM0` gibi bir portta görünüyor.

---

## Faz 1 — Kartı ayağa kaldırma (ekran + dokunmatik)
Amaç: kendi yazılımımızla ekrana bir şey çizmek ve dokunmayı okumak.

- [x] **[CLAUDE]** Fabrika yazılımının yedeğini al → `yedek/fabrika-16MB.bin` (+ `.sha256`), geri yükleme komutu `01-donanim.md`'de.
- [x] **[CLAUDE]** `firmware/` altında PlatformIO projesi aç: ESP32-S3, 16 MB flash, 8 MB OPI PSRAM ayarları.
- [x] **[CLAUDE]** `ESP32_Display_Panel` v1.0.4 + LVGL **8.4** ekle (9 yerine; bkz. `kararlar.md`); hazır kart tanımı
      `BOARD_WAVESHARE_ESP32_S3_TOUCH_LCD_4_3`, yırtılma önleme modu 3.
- [x] **[CLAUDE]** Test ekranı: başlık/sürümler, renk çubukları, gri geçiş, kenar çerçevesi, dokunma imleci + koordinat,
      sayaçlı düğme, dönen yay, çalışma süresi, FPS/CPU göstergesi (`firmware/src/main.cpp`).
- [x] **[CLAUDE]** Derle ve karta yükle → başarılı, açılış logunda hata yok.
- [x] **[SEN]** Yükleme takılırsa BOOT tuşu → gerek kalmadı, otomatik yükleniyor.
- [x] **[SEN]** Ekranı kontrol et → "hepsi düzgün": renkler, gri geçiş, kenarlar, dokunmatik (köşeler dahil), düğme, akıcılık.
- [x] **[CLAUDE]** Sorun varsa ekran zamanlamalarını / dokunmatik eksenlerini düzelt → gerek kalmadı, varsayılan kart tanımı doğru.

**Bitti ölçütü:** ekran düzgün, dokunmatik doğru noktada, 5 dakika titremesiz çalışıyor.

---

## Faz 2 — Bilgisayar servisi (veri toplama)
Amaç: karta gönderilecek bütün bilgileri bilgisayarda doğru toplamak.

- [x] **[CLAUDE]** `host/` altında Python projesi (`uv`, `.venv`, Python 3.12): `psutil`, `nvidia-ml-py`, `dbus-fast`.
      (`pyserial` Faz 3'te, `pillow` Faz 5'te eklenecek.)
- [x] **[CLAUDE]** Sistem verileri (`pc_panel/system.py`): CPU toplam + 16 iş parçacığı, MHz, `k10temp` Tctl, RAM, swap,
      `/` ve `/mnt/veri` doluluk, fiziksel NVMe okuma/yazma hızı, fiziksel ağ arayüzleri hızı, çalışma süresi, yük.
- [x] **[CLAUDE]** GPU verileri (`pc_panel/gpu.py`, NVML): yük, bellek yükü, sıcaklık, VRAM, güç / sınır, fan, saat.
- [x] **[CLAUDE]** Medya (`pc_panel/media.py`, MPRIS): etkin çalar seçimi, şarkı, sanatçı, albüm, süre, konum, ses,
      kapak adresi, yetenekler; kontrol komutları (oynat/durdur, ileri, geri, sarma) hazır.
- [x] **[CLAUDE]** Konsol modu (`uv run pc-panel --konsol`) + `--json`, `--once`, `--komut`. Claude kendi denedi: Spotify ile çalışıyor.
- [x] **[SEN]** Konsol modunu çalıştır; değerleri KDE Sistem İzleyicisi / `nvtop` ile karşılaştır → doğru.
- [x] **[SEN]** Spotify, tarayıcıda YouTube ve bir yerel çalar (Elisa/VLC) ile şarkı bilgisinin geldiğini kontrol et → doğru.
- [x] **[SEN]** Kontrol komutlarını dene: `uv run pc-panel --komut play_pause`, `--komut next`, `--komut seek_rel:30` → çalışıyor.

**Bitti ölçütü:** konsolda bütün değerler doğru ve canlı, şarkı değişince bilgi güncelleniyor.

---

## Faz 3 — İletişim protokolü ve bağlantı
Amaç: bilgisayar ile kart arasında güvenilir iki yönlü bağlantı.

- [x] **[CLAUDE]** Protokolü `02-mimari.md`'ye yaz → protokol v1, 921600 baud, satır başına bir JSON.
- [x] **[CLAUDE]** Bilgisayar tarafı (`pc_panel/link.py`, `protocol.py`, servis modu): seri porta yazma, komut dinleme,
      2 sn arayla yeniden bağlanma; `uv run pc-panel` (+ `--debug`).
- [x] **[CLAUDE]** Kart tarafı (`firmware/src/main.cpp`): ArduinoJson 7.4.3 ile ayrıştırma, `hello` + 1 sn kalp atışı,
      3 sn mesaj gelmezse "NO LINK".
- [x] **[CLAUDE]** Geçici ekran (`firmware/src/ui.cpp`): sistem değerleri çubuklarla, medya bilgisi, ⏮ ⏯ ⏭ ve ±10 sn düğmeleri.
      Türkçe harfler geçici olarak ASCII'ye çevriliyor (yazı tipi Faz 4'te).
- [x] **[CLAUDE]** Uçtan uca deneme: `hello`, kalp atışı, `stat`/`media` akışı çalışıyor; karttan `next` komutu Spotify'da uygulandı.
- [x] **[SEN]** Test: servisi kapat-aç → çalışıyor.
- [x] **[SEN]** Test: kabloyu çıkar-tak → kullanıcı yaptı, sorun bildirmedi.
- [x] **[SEN]** Karttaki bütün düğmeleri dene: ⏮ ⏯ ⏭, −10 sn, +10 sn → hepsi "tamam" (log 16:02:49–16:02:56).

**Bitti ölçütü:** değerler karta akıyor, düğmeye basınca müzik duruyor/başlıyor, kopma sonrası kendiliğinden bağlanıyor.

---

## Faz 4 — Arayüz tasarımı
Amaç: panelin son görünümüne karar verip LVGL ile yapmak.

- [x] **[SEN]** Ekranlarda ne görmek istediğine karar ver → hepsi; kaydırmalı sayfalar; koyu, sade tema;
      Kısayollar sayfası olacak (ayrıntı: `kararlar.md`).
- [x] **[CLAUDE]** 800×480 ölçüsünde tıklanabilir bir tasarım taslağı (HTML) hazırla → `docs/tasarim/taslak-v1.html`
      (Sistem, Medya, Kısayollar; sürükleyerek / ← → ile sayfa değişimi; örnek canlı veri).
- [x] **[SEN]** Taslağı incele, değişiklik iste; **onay ver** → taslak v1 olduğu gibi onaylandı.
- [x] **[CLAUDE]** Onaylanan tasarımı LVGL'ye aktar (`firmware/src/ui.cpp`, yazılım 0.4.0): tileview ile 3 sayfa,
      yay göstergeler, 60 sn grafikler, ilerleme ve ses kaydırıcıları, 8 kısayol kutusu, bildirim balonu.
      Yedek yazı tipiyle hatasız derlendi.
- [x] **[CLAUDE]** Protokol v1.1 + bilgisayar tarafı: saat/tarih, `cpu_max`, `gpu_fan`, `swap`, `vol` mesajı;
      `vol_set` ve `shortcut` komutları (`audio.py`, `shortcuts.py`). Ses ve kısayollar Faz 5'ten öne alındı.
- [x] **[CLAUDE]** Yazı tipi üretme betiği: `firmware/tools/fontlari_uret.sh` (Montserrat + Türkçe + ikonlar, 12–30 px + 40 px ikon).
- [x] **[SEN]** Yazı tipi dönüştürücüsünü kur → kullanıcı kurdu (`firmware/tools/node`, lv_font_conv 1.5.2).
- [x] **[CLAUDE]** Yazı tiplerini üret, `PC_PANEL_TR_FONTS=1` ile derle, karta yükle → 7 yazı tipi; flash %15,5;
      yazılım 0.4.0 yüklendi, servis bağlandı, 12 sn denemede hata yok.
- [x] **[SEN]** Gerçek ekranda kontrol: Türkçe harfler, okunabilirlik, düğme büyüklüğü, sayfa kaydırma akıcılığı;
      ilerleme ve ses kaydırıcıları; 8 kısayolun her biri → **hepsi düzgün**.

Karar verilecek içerik listesi:
- Sistem: CPU %, CPU °C, GPU %, GPU °C, VRAM, RAM, disk, ağ, saat/tarih, çalışma süresi
- Medya: kapak, şarkı/sanatçı, ilerleme çubuğu, ⏮ ⏯ ⏭, ses kaydırıcısı, sessiz
- Kısayollar (isteğe bağlı): uygulama aç, ekran kilitle, mikrofonu kapat, ekran görüntüsü

**Bitti ölçütü:** onaylı tasarım kart üzerinde akıcı çalışıyor.

---

## Faz 5 — Medya kontrolünü tamamlama
- [x] **[CLAUDE]** Kapak resmini indir/oku → 240×240'a küçült → RGB565 olarak karta gönder; aynı kapağı tekrar gönderme.
      → `host/pc_panel/art.py` (Pillow), yazma iş parçacığı (`link.py`), protokol v1.2; kart 0.5.0: çift PSRAM tamponu,
      CRC-32 kontrolü, 2 sn hareketsizlik zaman aşımı. İlk deneme: 112 KB ≈1,5 sn'de alındı, CRC tuttu.
- [x] **[CLAUDE]** Sistem sesi (PipeWire, `wpctl`) okuma/ayarlama, sessiz; kaydırıcı ile çift yönlü eşleme → Faz 4'te yapıldı.
- [x] **[CLAUDE]** İlerleme çubuğuna dokunarak sarma (seek) → Faz 4'te yapıldı.
- [ ] **[CLAUDE]** Birden çok çalar varsa karttan çalar seçimi (isteğe bağlı).
- [x] **[SEN]** Farklı çalarlarla test: şarkı değişince kapak geliyor mu? Spotify, tarayıcıda YouTube, yerel çalar;
      çalar kapatılınca yer tutucuya dönüyor mu? → **hepsi düzgün**.

**Bitti ölçütü:** Spotify ve tarayıcıda bütün kontroller ve kapak çalışıyor.

---

## Faz 6 — Kalıcı kurulum (her açılışta kendiliğinden çalışsın)
- [x] ~~**[CLAUDE]** `deploy/99-pc-panel.rules`: kart her zaman `/dev/pcpanel` adıyla görünsün.~~
      → Gerek kalmadı: `/dev/serial/by-id/…` yolu zaten kalıcı (bkz. `kararlar.md`). [SEN] udev/sudo adımı da kalktı.
- [x] **[CLAUDE]** `deploy/pc-panel.service` (systemd kullanıcı servisi) + `deploy/kur.sh` (kur / `kaldir`).
      `systemd-analyze --user verify` temiz.
- [x] **[CLAUDE]** Ekran davranışı (kart 0.6.0): PC kilitliyken (`locked`), servis kapanırken (`bye`) ya da 60 sn
      bağlantı yoksa arka ışık kapanır; karanlıkta dokununca 20 sn açılır (dokunma düğmelere geçmez).
      Bilgisayarda: KDE kilit sorgusu, SIGTERM/Ctrl+C'de `bye`. Deneme: SIGTERM → çıkış 0, ekran karardı ve
      yeniden bağlanınca açıldı.
- [x] **[SEN]** Elle çalışan `pc-panel` varsa kapat (Ctrl+C), sonra servisi kur → kuruldu (enabled, active):
      ```bash
      /mnt/veri/yazilim/esp32-lcd-controller-card/deploy/kur.sh
      ```
- [x] **[SEN]** Kilit testi: ekranı kilitle (Meta+L) → kart kararmalı; karta dokun → 20 sn açılmalı; kilidi aç → panel geri gelmeli. → düzgün.
- [x] **[SEN]** Bilgisayarı yeniden başlat; panel hiçbir şeye dokunmadan geliyor mu? Kısayollar (Terminal vb.) servisten de çalışıyor mu?
      → düzgün. Günlük: açılış 16:47:07, servis 16:47:31'de kendiliğinden başladı, karta bağlandı, kapağı gönderdi.

**Bitti ölçütü:** yeniden başlatma sonrası hiçbir şeye dokunmadan panel çalışıyor.

---

## Faz 7 — İsteğe bağlı geliştirmeler
Kullanıcı 2026-11-17'de önce "kolay paket"i seçti (7A); ardından hava durumunu istemedi ve yazılımcı olarak
işine yarayacak özellikleri istedi (7B).

### 7A — Kolay paket (ayar dosyası, kısayollar, bildirim, kilit saati, uyarılar)
- [x] **[CLAUDE]** Ayar dosyası `~/.config/pc-panel/ayarlar.toml` (örnek: `deploy/ayarlar.ornek.toml`); değişince
      servis yeniden başlatılmadan uygulanır.
- [x] **[CLAUDE]** Kısayollar ayar dosyasından: en çok 12 kutu, ikon adları, uygulama / komut / adres / özel / makro.
- [x] **[CLAUDE]** Bildirimleri karta yansıtma (D-Bus izleme), hariç tutulan uygulamalar, kilitliyken gizli.
- [x] **[CLAUDE]** Kilitliyken büyük saat + tarih, süre dolunca karartma.
- [x] ~~Hava durumu (Open-Meteo)~~ → kullanıcı istemedi, 7B'de kaldırıldı.
- [x] **[CLAUDE]** Sıcaklık / RAM uyarısı (üst şeritte kırmızı), disk dolunca tek seferlik bildirim.

### 7B — Geliştirici paketi (kart 0.8.0, protokol v1.5)
- [x] **[CLAUDE]** Olay soketi `$XDG_RUNTIME_DIR/pc-panel.sock` + `pc-panel-olay` aracı (claude / komut / bildir).
- [x] **[CLAUDE]** Claude Code durumu: hook'lar (`deploy/claude_hooks.py kur|kaldir|durum`), oturum listesi,
      izin isteyince ve uzun iş bitince bildirim, üst şeritte "Claude: N bekliyor", kilit ekranında da.
- [x] **[CLAUDE]** İkinci Claude hesabı (`~/.claude-hesap2`, `claude2`): hook'lar iki dizine de kuruldu, kartta "proje · hesap2".
- [x] **[CLAUDE]** fish: 30 sn'den uzun süren komut bitince ✓/✗ bildirim (`deploy/pc-panel.fish`).
- [x] **[CLAUDE]** GitHub: son Actions çalışmaları, CI bitince / başarısız olunca bildirim, PR ve bildirim sayıları.
- [x] **[CLAUDE]** Sunucu/site sağlığı: 7 kayıt (iurl.tr, app.iurl.tr, hamza.tr, api.hamza.tr, tulparlang.dev,
      pkg.tulparlang.dev, myserver SSH); kapanınca uyarı + bildirim, SSL < 7 gün uyarısı.
- [x] **[CLAUDE]** Kart: 4. sayfa "Geliştirici", bildirim türleri (✓ yeşil, ✗ kırmızı, ⚠ sarı), hava durumu kaldırıldı.
      → Claude denedi: kart 0.8.0 yüklendi; hook olayları (13 ms, çıkış 0), izin bildirimi, `pc-panel-olay bildir`,
      fish'te `sleep 31; false` → "çıkış 1" bildirimi, gh verisi servisten geliyor; Claude ve sunucu mantığı birim denemeli.
- [ ] **[SEN]** Kartta gözle kontrol (7A + 7B birlikte):
      1. Kısayollar sayfası: 8 kutu, ikonlar ve Türkçe yazılar düzgün mü?
      2. Geliştirici sayfası (en sağ): Claude oturumları, GitHub satırları (iurl "Deploy API" kırmızı olmalı), 7 sunucu kutusu.
      3. **Yeni bir** Claude Code oturumu aç, bir şey sor → kartta "çalışıyor"; izin isteyince sarı + bildirim; bitince "bitti".
      4. Yeni bir fish terminalinde `sleep 31` → 31 sn sonra kartta ✓ bildirimi.
      5. `notify-send -a Deneme "Merhaba" "Kart bildirimi"` → balon kayarak geliyor mu, dokununca kapanıyor mu?
      6. Kilit saati: Meta+L → büyük saat; dokununca saat kalıyor; kilidi açınca panel geri geliyor.

### 7D — Günlük kullanım ekleri (kart 0.9.0, protokol v1.6)
Kullanıcı "800 özellik değil, her gün kullanacağım şeyler" dedi; yalnızca ikisi seçildi.
- [x] **[CLAUDE]** Claude kullanım göstergesi: iki hesap için 5 saatlik penceredeki token ve sıfırlanmaya kalan süre
      (Geliştirici → Claude kutusunun altı). Yüzde, son 7 günün en yoğun penceresine göre.
- [x] **[CLAUDE]** Push / commit edilmemiş iş satırı (Geliştirici → GitHub kutusunun altı), son 7 günde dokunulan depolar.
- [ ] **[SEN]** Bir hafta kullan; hiç bakmadığın özellik varsa söyle, kaldıralım.

### 7E — Hızlı uygulama başlatma (kart 0.10.0, protokol v1.7)
- [x] **[CLAUDE]** Yeni "Uygulamalar" sayfası (Medya ile Kısayollar arası), 5×3 = en çok 15 uygulama, gerçek ikonlar
      (`.desktop` + ikon teması → 64×64 RGB565+alfa). Liste: Steam, Epic Games, Antigravity, VS Code, Zen, Discord,
      Spotify, RustDesk, AnyDesk, Thunderbird (`[uygulamalar] liste`).
- [ ] **[SEN]** Uygulamalar sayfasında ikonlar düzgün mü, dokununca uygulama açılıyor / öne geliyor mu?
      (İstersen Kısayollar'daki Tarayıcı ve Spotify kutularını ayar dosyasından sil: artık Uygulamalar'da var.)

### Yayın
- [x] **[CLAUDE]** Açık kaynak hazırlığı: sabit yollar / seri no / donanım adları genelleştirildi, LICENSE (MIT),
      THIRD_PARTY.md, README; commit e-postası `info@hamza.tr`; GitHub'da public yayın.

### 7C — Sonra (karar verilecek)
- [ ] Görev çalıştırıcı kutular (çalışıyor → ✓/✗ ve süre, tehlikeli işlerde onay)
- [ ] Geliştirme ortamı sayfası: dinlenen localhost portları, docker konteynerleri, adb / tailscale cihazları
- [ ] Odak modu: pomodoro + KDE "Rahatsız Etme"
- [ ] Karttan çalar seçimi · ses çıkışı seçimi
- [ ] Kartın kendi USB girişinden HID medya tuşları, mümkünse tek kablo
- [ ] Wi‑Fi + WebSocket ile kablosuz çalışma + OTA güncelleme
- [x] **[CLAUDE]** Kasa tasarımı (`kasa/`): gövde + 20° stand, build123d, Waveshare 3D modeliyle çakışma denetimi 0.
- [ ] **[SEN]** `kasa/pc-panel-kasa-baski.zip`'i baskıyı yapacak arkadaşa gönder; önce `deneme_cercevesi.stl`.
- [ ] **[SEN]** Kasayı bas (`kasa/cikti/govde.stl`, `stand.stl`), kartı kancalara bastırarak tak (vida isteğe bağlı); oturuyor mu, kancalar tutuyor mu, USB
      fişleri ve düğme delikleri denk geliyor mu, ısınma var mı?

---

## Faz 8 — Windows 11 desteği (aynı kart, aynı servis)
Amaç: bilgisayar Windows 11 ile açıldığında da panel Linux'taki gibi çalışsın; Linux kurulumu bozulmasın.

- [x] **[CLAUDE]** Servisi iki sisteme ayır: `pc_panel/backend.py` + `pc_panel/win/` (medya GSMTC, ses Core Audio,
      bildirimler, uygulamalar + gerçek ikonlar, kilit / kilitle / ekran görüntüsü, CPU adı / MHz / sıcaklık);
      Windows'a özgü bağımlılıklar `sys_platform` işaretli. Linux modülleri değişmeden kaldı.
- [x] **[CLAUDE]** Ortak düzeltmeler: COM portu VID:PID ile (COM4), olay kanalı Windows'ta 127.0.0.1:47613,
      `--gunluk` (penceresiz çalışma), WM_ENDSESSION'da "bye", alt süreçlerde konsol penceresi yok, UTF-8 çıktı,
      `--uygulamalar` listesi, Windows'ta sürücü harfli diskler (`C:`).
- [x] **[CLAUDE]** Kapak / ikon aktarımı: Windows'ta CRC hataları giderildi (ikili bloklar sıralı + yavaşlatılmış).
- [x] **[CLAUDE]** `deploy/kur.ps1` (Görev Zamanlayıcı, yönetici yok), `deploy/ayarlar.ornek.windows.toml`,
      `deploy/pc-panel.ps1` (PowerShell uzun komut bildirimi), `claude_hooks.py` Windows yolları, `.gitattributes`.
- [x] **[CLAUDE]** Deneme (Windows, kart COM4): stat / GPU / medya (Spotify) / ses / GitHub / Claude kullanımı /
      kısayollar / 4 uygulama ikonu / kapak karta gitti; `pc-panel-olay bildir` ve Claude hook olayları (çalışıyor →
      izin bekliyor → bitti) karta ulaştı; WM_ENDSESSION'da servis "kapanıyor" deyip 0 ile çıktı.
      Linux yolları Windows'ta `sys.platform="linux"` benzetimiyle denetlendi (ayar, disk, soket, kısayol aynı).
- [x] **[SEN]** Windows'ta kalıcı kurulum (yönetici gerekmez) → kullanıcı çalıştırdı; "PC Panel" görevi Running,
      hook'lar kurulu, ayar dosyası oluştu. Proje klasöründe PowerShell aç:
      ```powershell
      powershell -ExecutionPolicy Bypass -File deploy\kur.ps1
      ```
      Bu: `%APPDATA%\pc-panel\ayarlar.toml` oluşturur, Claude Code hook'larını ekler (önce yedek alır), "PC Panel"
      görevini ekleyip başlatır. Günlük: `Get-Content "$env:LOCALAPPDATA\pc-panel\pc-panel.log" -Wait -Tail 20`
- [x] **[SEN]** Çökme düzeltmesinden sonra görevi güncelle (kullanıcı 10:58'de çalıştırdı; `PT1M` doğrulandı) (servis çökerse dakikada bir yeniden başlasın).
      Proje klasöründe PowerShell'de:
      ```powershell
      powershell -ExecutionPolicy Bypass -File deploy\kur.ps1
      ```
      Kontrol: `(Get-ScheduledTask -TaskName 'PC Panel').Triggers.Repetition.Interval` → `PT1M`
- [ ] **[SEN]** (İsteğe bağlı) CPU sıcaklığı için LibreHardwareMonitor:
      ```powershell
      winget install LibreHardwareMonitor.LibreHardwareMonitor
      ```
      Programı aç (yönetici izni ister) → Options: "Start Minimized", "Minimize To Tray", "Run On Windows Startup"
      işaretle. Açık olduğu sürece kartta CPU °C görünür (servis 30 sn içinde kendiliğinden bağlanır).
- [ ] **[SEN]** (İsteğe bağlı) PowerShell'de 30 sn'den uzun komut bitince bildirim:
      ```powershell
      Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
      powershell -ExecutionPolicy Bypass -File deploy\kur.ps1 -PowerShell
      ```
- [x] **[SEN]** Kartta gözle kontrol (Windows) → kullanıcı: "her şey düzgün çalışıyor". Günlükte karttan
      play_pause ×2, seek_rel +10, Spotify / VS Code açma, Terminal / Dosyalar / Ayarlar / sessiz ×2 / ekran
      görüntüsü kısayolları "tamam", Claude "izin bekliyor" bildirimi geldi (00:16:09–00:16:50):
      1. Sistem: CPU / GPU / RAM / disk "Sistem C:" / ağ değerleri canlı mı?
      2. Medya: Spotify'da şarkı, kapak, ⏮ ⏯ ⏭, ±10 sn, ilerleme çubuğuna dokunarak sarma, ses kaydırıcısı.
      3. Uygulamalar: Steam, VS Code, Spotify, Discord ikonları; dokununca açılıyor / öne geliyor mu?
      4. Kısayollar: kilitle (Win+L gibi), mikrofon, ekran görüntüsü (Resimler\Ekran Görüntüleri), sesi kapat,
         Terminal, GitHub, Dosya Gezgini, Ayarlar.
      5. Kilit: Win+L → kilit saati; kilidi açınca panel geri geliyor mu?
      6. Bildirim: Windows'ta bir bildirim gelince (ör. Discord mesajı) kartta balon çıkıyor mu?
      7. Bilgisayarı yeniden başlat (Windows) → panel kendiliğinden geliyor mu? Sonra CachyOS'a geç → Linux'ta da
         eskisi gibi çalışıyor mu? (Linux tarafında `cd host && uv sync` bir kez gerekebilir: kilit dosyası güncellendi.)

**Bitti ölçütü:** Windows 11 açılınca hiçbir şeye dokunmadan panel çalışıyor; CachyOS'ta eskisi gibi çalışıyor.

✅ **2026-11-20 — kullanıcı doğruladı:** panel Windows 11'de kararlı çalışıyor (değerler, medya + kapak,
uygulamalar, kısayollar, Claude oturumları; görevden kendiliğinden başlıyor). Linux için kalan tek adım:
CachyOS açılışında `cd host && uv sync` ve kısa bir göz kontrolü.

---

## Faz 9 — Cihazlar sayfası: fare ve kulaklık pili (kart 0.12.0, protokol v1.8)
Kullanıcı (2026-12-03): "farem ve kulaklığımın şarjını gösterecek ekran; şarjımızı yiyecek bir ekran olmasın, güzel
bir ekran olsun." Cihazlar: Razer Viper V3 HyperSpeed (AA pilli, openrazer), SteelSeries Arctis Nova 7 Gen 2
(çekirdek sürücüsü → UPower).

- [x] **[CLAUDE]** `host/pc_panel/battery.py`: UPower (D-Bus, pasif, 60 sn) + openrazer sysfs (5 dk, yalnızca ekran
      kilitli değilken) + headsetcontrol yedeği; açık kalma süresine göre kalan süre tahmini (`~/.local/state/pc-panel/pil.json`),
      düşük pil bildirimi + üst şerit uyarısı (`[pil] uyari = 20`), `pc-panel --pil` tanı komutu.
- [x] **[CLAUDE]** Windows karşılığı `win/battery.py`: headsetcontrol + Razer HID özellik raporu (hidapi). Rapor
      biçimi ve yanıt ayrıştırma sahte cihazla denendi; **gerçek Windows'ta denenmedi**.
- [x] **[CLAUDE]** Kart: 6. sayfa "Cihazlar" — iki kart (fare, kulaklık; sonra dinamik, aşağıda), renkli halka (yeşil / sarı / kırmızı, şarjda
      mavi, kapalıyken soluk), 48 px yüzde (`num_font_48`), durum satırı, tahmini kullanım + son okuma. Animasyon yok.
- [x] **[CLAUDE]** Geliştirme aracı: karttan ekran görüntüsü (`{"t":"shot"}`, `host/tools/ekran_goruntusu.py`).
      Gerçek veriyle ve 6 durumla (düşük, şarjda, kapalı, dolu, cihaz yok, oyun kolu) karttan görüntü alındı.
- [x] **[CLAUDE]** Dinamik kutu sayısı (kullanıcı: "varsayılan 2, cihaz bağlandıkça kutular artsın"): fare + kulaklık
      her zaman, ek cihazlar (oyun kolu, klavye, ikinci kulaklık…) bağlandıkça; 3 → 3 uzun kart, 4 → 2×2,
      5–6 → 3 + 2/3 küçük kart. Düşük pil uyarısı bütün kutulara. Windows: Xbox kumandaları (XInput, kaba düzey).
      2, 3, 4, 5, 6 cihazla karttan görüntü alındı.
- [ ] **[SEN]** Bir oyun kolu bağla (Bluetooth): `cd host && uv run pc-panel --pil` listesinde görünüyor mu, kartta
      kutusu 1 dk içinde ekleniyor mu, kapatınca kalkıyor mu?
- [ ] **[SEN]** Kartta Cihazlar sayfasına (en sağ) bak: fare ve kulaklık doğru mu? Kulaklığı kapatınca 1 dk içinde
      "Kapalı ya da uykuda" oluyor mu, şarja takınca "Şarj oluyor" (mavi) çıkıyor mu?
- [ ] **[SEN]** Windows'a geçince bir kez:
      ```powershell
      cd host; uv sync; .venv\Scripts\pc-panel.exe --pil
      ```
      Fare (Razer) görünüyor mu? Kulaklık için headsetcontrol gerekir:
      [HeadsetControl sürümleri](https://github.com/Sapd/HeadsetControl/releases) → `headsetcontrol.exe`'yi
      `%LOCALAPPDATA%\pc-panel\` klasörüne koy, komutu yeniden çalıştır. Çıktıyı bana gönder.

**Bitti ölçütü:** Linux'ta iki cihazın pili kartta doğru görünüyor, kapalı / şarj durumları doğru; Windows'ta `--pil`
iki cihazı da buluyor.

## Faz 10 — Kullanışlı gezinme: sekme çubuğu ve her sayfada hızlı düğmeler
Karar: `kararlar.md` "Gezinme yeniden" (2026-12-15). Ekran: üst şerit 48 px, sayfa 368 px, alt çubuk 64 px.

```
┌ 14:32  15 Aralık Salı    ♪ Şarkı — Sanatçı   [⏯][⏭]       ● bağlı ┐  üst şerit (uyarı varsa mini çaların yerine)
│                                                                    │
│                       sayfa alanı (368 px)                         │
│                                                                    │
├ [▣ Sistem] [♫ Medya] [▶ Başlat] [⋯ Diğer•]      [🎤 Mikrofon] [🔊 Ses] ┤  alt çubuk (Diğer'de Claude bekliyorsa nokta)
```

- [x] **[CLAUDE]** Kart: alt sekme çubuğu (4 sekme, etkin sekme vurgulu), yatay kaydırmanın kaldırılması,
      sayfa adı ve noktaların kaldırılması.
- [x] **[CLAUDE]** Kart: alt çubukta mikrofon ve ses düğmeleri (durum renkli); üst şeritte mini çalar (Medya
      sayfasındayken ve bir şey çalmıyorken gizli); uyarı mini çaların yerine çıkar; Claude bekleyen oturumu
      Diğer sekmesinde nokta.
- [x] **[CLAUDE]** Sistem ve Medya sayfalarını 368 px yüksekliğe sığdırmak.
- [x] **[CLAUDE]** Başlat sayfası: uygulamalar üstte, kısayollar altta; sığmazsa dikey kaydırma.
- [x] **[CLAUDE]** Diğer sayfası: Geliştirici üstte, Cihazlar altta, dikey kaydırma.
- [x] **[CLAUDE]** Karttan ekran görüntüleriyle her sayfanın denetimi; `02-mimari.md` ve `ui.cpp` başlık yorumu güncellenir.
- [x] **[CLAUDE]** Servis: yeni `mic` komutu (alt çubuktaki mikrofon düğmesi, kısayol listesinden bağımsız).
- [ ] **[SEN]** Kartta bir gün kullan: her sayfaya tek dokunuşta gidiliyor mu, mikrofon / ses / mini çalar işe
      yarıyor mu, yanlış dokunma oluyor mu? Diğer sekmesinde aşağı kaydırınca Cihazlar geliyor mu?
- [ ] **[SEN]** İstersen ayar dosyasından (`~/.config/pc-panel/ayarlar.toml`) artık gereksiz kısayolları sil:
      "Mikrofon" ve "Sesi kapat" Başlat'ta zaten gösterilmiyor (alt çubukta); "Tarayıcı (Zen)" ve "Spotify"
      uygulamalar listesinde de var. "Ekran görüntüsü" başlığı kutuya sığmıyor ("Ekran…"), kısa bir ad verilebilir.
- [ ] **[SEN]** Windows'a geçince: `cd host; uv sync` sonrası mikrofon düğmesi çalışıyor mu?

**Bitti ölçütü:** her sayfa tek dokunuşla açılıyor; mikrofon, ses ve çalan şarkı her sayfadan kontrol ediliyor;
kullanıcı paneli "kullanışlı" buluyor.

---

## İlerleme özeti
| Faz | Durum |
|-----|-------|
| 0 Hazırlık | ✅ bitti (2026-11-17) |
| 1 Ekran + dokunmatik | ✅ bitti (2026-11-17) |
| 2 PC servisi | ✅ bitti (2026-11-17) |
| 3 Protokol | ✅ bitti (2026-11-17) |
| 4 Arayüz | ✅ bitti (2026-11-17) |
| 5 Medya | ✅ bitti (2026-11-17); karttan çalar seçimi isteğe bağlı, yapılmadı |
| 6 Kalıcı kurulum | ✅ bitti (2026-11-17) |
| 7 Ekstralar | 7A + 7B + 7D + 7E kodlandı, kart 0.10.0 (2026-11-17) — bir haftalık kullanım; 7C sonra |
| 8 Windows 11 | ✅ Windows'ta kuruldu ve kullanıcı onayladı (2026-11-20); sıradaki CachyOS açılışında `uv sync` + kısa kontrol |
| 9 Cihazlar (pil) | Linux'ta kodlandı ve karttan görüntüyle denendi, kart 0.12.0 (2026-12-03); Windows denemesi ve göz kontrolü bekliyor |
| 10 Kullanışlı gezinme | kodlandı, kart 0.13.0 yüklendi ve karttan görüntüyle denendi (2026-12-15); kullanıcı denemesi bekliyor |
