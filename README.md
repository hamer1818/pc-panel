# PC Panel

Bilgisayarın yanında duran 4,3 inçlik dokunmatik bir durum ve kontrol paneli. Waveshare ESP32-S3-Touch-LCD-4.3
kartı üzerinde LVGL arayüzü, bilgisayarda ise Linux (KDE Plasma) ve Windows 10/11'de çalışan bir Python servisi.
İkisi USB üzerinden konuşur; çalışması için ağ, bulut ya da hesap gerekmez.

*[English summary below](#english)*

![Sistem sekmesi](docs/gorseller/sistem.png)

## Ekranlar

Altta dört sekme var, her biri tek dokunuşla açılır. Mikrofon ve ses düğmeleri alt çubukta, çalan şarkı üst
şeritte her sayfada durur.

| Medya | Başlat |
|:---:|:---:|
| ![Medya](docs/gorseller/medya.png) | ![Başlat](docs/gorseller/baslat.png) |
| Çalan şarkı ve kapak, sarma, sistem sesi | Uygulamalar (gerçek ikonlarıyla) ve kısayollar |
| **Diğer › Geliştirici** | **Diğer › Cihazlar** |
| ![Geliştirici](docs/gorseller/gelistirici.png) | ![Cihazlar](docs/gorseller/cihazlar.png) |
| Claude Code oturumları, GitHub Actions, sunucu sağlığı | Kablosuz fare, kulaklık ve oyun kolu pili |

<sub>Görüntüler doğrudan karttan alındı (`host/tools/ekran_goruntusu.py`); içerik örnek veridir.</sub>

## Özellikler

| Sekme | İçerik |
|---|---|
| **Sistem** | CPU ve GPU yükü, sıcaklık, frekans, güç, 60 saniyelik grafik; RAM, VRAM, diskler, ağ hızı, çalışma süresi |
| **Medya** | Çalan parça ve kapak resmi (Linux: MPRIS, Windows: GSMTC), önceki / oynat / sonraki, ±10 sn, sarma, sistem sesi |
| **Başlat** | En çok 15 uygulama, gerçek ikonlarıyla; en çok 12 kısayol: komut, adres, ekran kilidi, ekran görüntüsü, adım adım makrolar |
| **Diğer** | Claude Code oturumları (çalışıyor / izin bekliyor / bitti) ve 5 saatlik kullanım; GitHub Actions, PR'lar, push edilmemiş işler; HTTP / TCP sunucu denetimi ve SSL süresi; kablosuz cihazların pili, tahmini kalan süre |

Bunlara ek olarak:

- Masaüstü bildirimleri karta yansır; uzun süren terminal komutları (fish, PowerShell) bitince bildirim gelir.
- Sıcaklık, RAM, disk ve düşük pil uyarıları üst şeritte görünür.
- Bilgisayar kilitliyken büyük saat gösterilir, süre dolunca ekran kararır; servis kapanınca kart da kararır.
- Bütün ayarlar tek bir TOML dosyasındadır; kaydedince servis yeniden başlatılmadan uygulanır.

## Nasıl çalışır

```
┌──────────── Bilgisayar ──────────────┐   USB (CH343)   ┌────────── Kart ───────────┐
│ host/  Python servisi (uv)           │   921600 baud   │ firmware/  ESP32-S3       │
│  sistem · medya · ses · bildirim     │ ──────────────► │  LVGL 8.4 arayüzü         │
│  uygulamalar · pil · GitHub · Claude │ ◄────────────── │  dokunma → komut          │
└──────────────────────────────────────┘                 └───────────────────────────┘
```

Her mesaj tek satır JSON'dur; kapak resmi ve uygulama ikonları satırın ardından ikili blok olarak gönderilir.
Hangi verinin gösterileceğine servis, ekranın ne zaman kararacağına kart karar verir. Ayrıntılar:
[docs/02-mimari.md](docs/02-mimari.md).

## Donanım

- Waveshare **ESP32-S3-Touch-LCD-4.3**: 800×480 RGB ekran, kapasitif dokunmatik, 16 MB flash, 8 MB PSRAM.
  Bilgisayara kartın **USB-UART** girişinden bağlanır.
- İsteğe bağlı 3D baskı kasa: vidasız ve destek gerektirmeyen bir gövde ile 20° eğimli bir stand.
  Parametrik model ve STL dosyaları [kasa/](kasa/README.md) klasöründe.

<p>
  <img src="kasa/onizleme/on.jpg" alt="Kasa, önden" height="240">
  <img src="kasa/onizleme/yan.jpg" alt="Kasa, yandan" height="240">
</p>

## Kurulum

Gerekenler: Python 3.12 veya üstü, [uv](https://docs.astral.sh/uv/) ve kart yazılımı için
[PlatformIO](https://platformio.org/) (`pio`).

### Linux (KDE Plasma)

```bash
git clone https://github.com/hamer1818/pc-panel.git && cd pc-panel

# Kart yazılımı
cd firmware && pio run -t upload && cd ..

# Servis: önce elle dene, sonra kalıcı kur (sudo gerekmez)
cd host && uv sync && uv run pc-panel --konsol   # karta göndermeden değerleri gösterir, Ctrl+C ile çık
cd .. && deploy/kur.sh                            # systemd kullanıcı servisi, ayar dosyası, fish ve Claude hook'ları
```

Kısayollar `kstart`, `spectacle` ve `loginctl`, ses kontrolü PipeWire (`wpctl`) kullanır. Kaldırmak için
`deploy/kur.sh kaldir` ve `deploy/claude_hooks.py kaldir`.

### Windows 10/11

```powershell
git clone https://github.com/hamer1818/pc-panel.git; cd pc-panel
cd host; uv sync; uv run pc-panel --konsol; cd ..          # önce elle dene, Ctrl+C ile çık
powershell -ExecutionPolicy Bypass -File deploy\kur.ps1    # Görev Zamanlayıcı (yönetici gerekmez), ayarlar, Claude hook'ları
```

Medya, ses ve bildirimler Windows API'lerinden okunur, ek bir program gerekmez. CPU sıcaklığı için
[LibreHardwareMonitor](https://github.com/LibreHardwareMonitor/LibreHardwareMonitor) açık olmalıdır. Servis oturum
açılınca penceresiz başlar; günlük `%LOCALAPPDATA%\pc-panel\pc-panel.log` dosyasındadır. `-PowerShell` seçeneği
uzun süren PowerShell komutları için bildirimi açar. Kaldırmak için `deploy\kur.ps1 kaldir`.

Kart iki sistemde de USB kimliğiyle (`1a86:55d3`) kendiliğinden bulunur; çift açılışlı bir bilgisayarda aynı kart
ve aynı kart yazılımı iki sistemde de kullanılır. Bilgisayarda başka seri cihazlar varsa yükleme portunu
`firmware/kart.local.ini` dosyasına yazın (örnek: `firmware/platformio.ini`).

İsteğe bağlı: NVIDIA GPU (NVML; yoksa GPU kutusu boş kalır), `gh` (GitHub bölümü), Claude Code (Geliştirici
bölümü), `rsvg-convert` (SVG uygulama ikonları).

## Ayarlar

| Sistem | Dosya | Açıklamalı örnek |
|---|---|---|
| Linux | `~/.config/pc-panel/ayarlar.toml` | [deploy/ayarlar.ornek.toml](deploy/ayarlar.ornek.toml) |
| Windows | `%APPDATA%\pc-panel\ayarlar.toml` | [deploy/ayarlar.ornek.windows.toml](deploy/ayarlar.ornek.windows.toml) |

```bash
uv run pc-panel --ayar-kontrol    # ayar dosyasını denetler
uv run pc-panel --uygulamalar     # Başlat sekmesine yazılabilecek uygulama kimlikleri
uv run pc-panel --pil             # bulunan kablosuz cihazlar ve pil düzeyleri
journalctl --user -u pc-panel -f  # servis günlüğü (Linux)
```

Kendi betiklerinizden karta bildirim göndermek için: `host/.venv/bin/pc-panel-olay bildir "Başlık" "Gövde"`.

## Gizlilik

Her şey yerelde çalışır. Dışarıya yalnızca sizin açtığınız istekler gider: kapak resimleri (çaların verdiği
adres), `gh api` ve ayar dosyasına yazdığınız sunuculara yapılan sağlık denetimleri. Claude Code hook'ları servise
yalnızca olay adını, oturum kimliğini, klasörü ve bildirim metnini yerel bir soket üzerinden iletir; istemler ve
araç girdileri gönderilmez. Kullanım göstergesi konuşma kayıtlarından yalnızca token sayılarını okur.

## Proje yapısı

```
firmware/   kart yazılımı: PlatformIO, Arduino 3.1, LVGL 8.4, ESP32_Display_Panel
host/       bilgisayar servisi: Python, uv (Windows'a özgü kod host/pc_panel/win/)
deploy/     kurulum betikleri, systemd servisi, örnek ayarlar, fish eklentisi, Claude Code hook'ları
kasa/       3D baskı kasa (build123d), STL ve STEP dosyaları
docs/       mimari ve protokol, donanım notları, kararlar, geliştirme günlüğü
```

| Belge | İçerik |
|---|---|
| [docs/02-mimari.md](docs/02-mimari.md) | Mimari, seri protokol, ekran düzeni |
| [docs/01-donanim.md](docs/01-donanim.md) | Kart notları, pinler, fabrika yazılımını geri yükleme |
| [docs/kararlar.md](docs/kararlar.md) | Alınan tasarım kararları ve nedenleri |
| [docs/00-plan.md](docs/00-plan.md), [docs/gunluk.md](docs/gunluk.md) | Geliştirme planı ve günlüğü |

## Lisans

MIT, bkz. [LICENSE](LICENSE). Yazı tipleri ve kartın bazı yapılandırma dosyaları kendi lisanslarıyla dağıtılır:
[THIRD_PARTY.md](THIRD_PARTY.md).

---

## English

PC Panel turns a **Waveshare ESP32-S3-Touch-LCD-4.3** board into a desk-side status and control panel. An LVGL
UI on the board talks to a Python service on the PC over USB serial (newline-delimited JSON, with binary blocks for
album art and app icons). The service runs on **Linux (KDE Plasma)** and **Windows 10/11**; the same board and
firmware work with both, e.g. on a dual-boot machine. Nothing leaves the PC except the requests you configure.

**Tabs** (bottom bar; microphone and mute buttons and a mini player are available on every page):

- **System**: CPU/GPU load, temperature, clock, power and 60 s charts; RAM, VRAM, disks, network, uptime.
- **Media**: now playing with album art (MPRIS on Linux, GSMTC on Windows), transport controls, seek, volume.
- **Start**: app launcher with real application icons, plus shortcuts (commands, URLs, lock, screenshot, macros).
- **More**: Claude Code sessions and 5-hour usage, GitHub Actions and PRs, unpushed work, HTTP/TCP health checks
  with SSL expiry; battery levels of wireless mice, headsets and gamepads with estimated runtime.

It also mirrors desktop notifications, notifies when long shell commands finish, shows temperature/RAM/disk and
low-battery warnings, and displays a large clock while the PC is locked.

**Install:** flash the firmware with `pio run -t upload` in `firmware/`, run `uv sync` in `host/`, then
`deploy/kur.sh` on Linux (user-level systemd service, no sudo) or `deploy\kur.ps1` on Windows (per-user Task
Scheduler task, no admin). Configuration is a single TOML file; see the commented examples in `deploy/`.
Documentation and UI text are in Turkish; code identifiers are in English.

**Enclosure:** a parametric 3D-printable case (screwless snap-fit body and a 20° desk stand) is in
[`kasa/`](kasa/README.md).

**License:** MIT, see [LICENSE](LICENSE); third-party fonts and files: [THIRD_PARTY.md](THIRD_PARTY.md).
