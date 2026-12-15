"""README görselleri (docs/gorseller/): karta örnek veriler gönderip her sekmenin görüntüsünü alır.

Gerçek veriler (sunucu adları, depolar, hesaplar) görünmesin diye bütün içerik örnektir; kapak resmi burada
üretilir. Uygulama ikonları karttaki son hâliyle kalır, bu yüzden servis önce bir kez çalışmış olmalı.

    systemctl --user stop pc-panel
    cd host && uv run python tools/readme_gorselleri.py ../docs/gorseller
    systemctl --user start pc-panel
"""
from __future__ import annotations

import importlib.util
import json
import math
import random
import sys
import time
import zlib
from pathlib import Path

import serial
from PIL import Image, ImageDraw, ImageFilter

from pc_panel.art import to_rgb565
from pc_panel.link import DEFAULT_BAUD, find_port

spec = importlib.util.spec_from_file_location("shot", Path(__file__).with_name("ekran_goruntusu.py"))
shot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shot)

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "../docs/gorseller")
OUT.mkdir(parents=True, exist_ok=True)


def make_art() -> Image.Image:
    """Soyut kapak: koyu laciverden mora geçiş, yumuşak ışık lekeleri (telifsiz, burada üretildi)."""
    w = h = 240
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = (x + y) / (w + h)
            px[x, y] = (int(18 + 60 * t), int(24 + 20 * (1 - t)), int(60 + 90 * t))
    glow = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(glow)
    d.ellipse((120, 30, 260, 170), fill=(255, 120, 90))
    d.ellipse((-40, 130, 110, 280), fill=(60, 170, 255))
    glow = glow.filter(ImageFilter.GaussianBlur(38))
    img = Image.blend(img, Image.eval(glow, lambda v: v), 0.45)
    return img


def msgs() -> list[dict]:
    rnd = random.Random(7)
    out: list[dict] = [{"t": "hw", "cpu": "Ryzen 7 9800X3D", "gpu": "GeForce RTX 5080"}]
    for i in range(60):  # grafikler dolsun: 60 sn geçmiş
        cpu = 30 + 12 * math.sin(i / 6) + rnd.uniform(-5, 5)
        gpu = 78 + 8 * math.sin(i / 9 + 1) + rnd.uniform(-4, 4)
        out.append({
            "t": "stat", "cpu": round(cpu, 1), "cpu_t": 67, "cpu_mhz": 5120, "cpu_max": 71,
            "gpu": round(gpu, 1), "gpu_t": 66, "gpu_w": 286, "gpu_wmax": 360, "gpu_fan": 48,
            "vram": 9830, "vram_tot": 16303, "ram": 14540, "ram_tot": 31687, "swap": 0,
            "disks": [{"m": "/", "p": 61.4}, {"m": "/mnt/veri", "p": 42.2}],
            "net_dn": 3_480_000, "net_up": 184_000, "dsk_r": 41_000_000, "dsk_w": 1_200_000,
            "up": 93_840, "clock": "21:48", "date": "15 Aralık Salı", "locked": 0, "warn": "",
        })
    out += [
        {"t": "vol", "v": 45, "mute": 0, "mic": 80, "mic_mute": 0},
        {"t": "media", "st": "play", "ti": "Gece Yolu", "ar": "Deniz Aksoy", "al": "Kıyı Şeridi",
         "pl": "Spotify", "len": 214, "pos": 83, "can": {"pp": 1, "nx": 1, "pv": 1, "sk": 1}},
        {"t": "tiles", "items": [
            {"id": "lock", "ic": "lock", "ti": "Kilitle", "de": "Oturumu kilitle"},
            {"id": "shot", "ic": "camera", "ti": "Ekran resmi", "de": "Spectacle"},
            {"id": "term", "ic": "terminal", "ti": "Terminal", "de": "Konsole"},
            {"id": "files", "ic": "folder", "ti": "Dosyalar", "de": "Dolphin"},
            {"id": "gh", "ic": "github", "ti": "GitHub", "de": "tarayıcıda"},
            {"id": "clip", "ic": "clipboard", "ti": "Pano", "de": "geçmiş"},
            {"id": "sleep", "ic": "moon", "ti": "Uyku", "de": "ekranı kapat"},
            {"id": "set", "ic": "cog", "ti": "Ayarlar", "de": "Sistem ayarları"},
        ]},
        {"t": "cc", "items": [
            {"p": "pc-panel", "s": "wait", "m": "izin bekliyor", "age": 40},
            {"p": "web-sitesi", "s": "work", "age": 310},
            {"p": "api-servisi", "s": "done", "age": 1500},
        ], "wait": 1, "work": 1},
        {"t": "cu", "acc": [{"n": "kişisel", "pct": 34, "rst": 7800, "txt": "212 K"}]},
        {"t": "gh", "ok": 1, "runs": [
            {"r": "pc-panel", "s": "ok", "w": "Build", "age": 620},
            {"r": "web-sitesi", "s": "run", "age": 45},
            {"r": "api-servisi", "s": "fail", "age": 3600},
            {"r": "dotfiles", "s": "ok", "w": "Lint", "age": 172_800},
        ], "rev": 1, "prs": 3, "ntf": 2},
        {"t": "git", "txt": "push edilmemiş: web-sitesi (2 commit)", "n": 1},
        {"t": "srv", "items": [
            {"n": "example.com", "ok": 1, "ms": 182, "ssl": 64},
            {"n": "api.example.com", "ok": 1, "ms": 96, "ssl": 64},
            {"n": "grafana.lan", "ok": 1, "ms": 12},
            {"n": "NAS (SSH)", "ok": 1, "ms": 3},
            {"n": "yedek sunucu", "ok": 0},
        ]},
        {"t": "bat", "items": [
            {"k": "mouse", "n": "Kablosuz fare", "st": "dis", "p": 72, "nr": 0, "left": 345_600, "age": 120},
            {"k": "headset", "n": "Kablosuz kulaklık", "st": "chg", "p": 58, "nr": 0, "left": -1, "age": 40},
            {"k": "gamepad", "n": "Oyun kolu", "st": "dis", "p": 16, "nr": 0, "left": 9000, "age": 300, "low": 1},
        ]},
    ]
    return out


def send(ser: serial.Serial, m: dict) -> None:
    ser.write(json.dumps(m, ensure_ascii=False).encode() + b"\n")
    time.sleep(0.03)


def take(ser: serial.Serial, page: int, name: str) -> None:
    ser.reset_input_buffer()
    send(ser, {"t": "shot", "page": page})
    w, h, data = shot.read_shot(ser)
    shot.rgb565_to_png(w, h, data, str(OUT / name))  # Pillow optimize ile ayrıca küçültülebilir
    print(OUT / name)


def main() -> None:
    port = find_port(None)
    with serial.Serial(port, DEFAULT_BAUD, timeout=0.5, exclusive=True) as ser:
        time.sleep(0.3)
        for m in msgs():
            send(ser, m)
        px = to_rgb565(make_art())
        ser.write(json.dumps({"t": "art", "w": 240, "h": 240, "n": len(px), "crc": zlib.crc32(px)}).encode() + b"\n")
        ser.write(px)
        time.sleep(1.0)
        pages = [(0, "sistem.png"), (1, "medya.png"), (2, "baslat.png"), (3, "gelistirici.png"), (4, "cihazlar.png")]
        for page, name in pages:
            # Bağlantı göstergesi "Bağlı" kalsın: her görüntüden önce bir stat (3 sn kuralı)
            last = next(m for m in reversed(msgs()) if m["t"] == "stat")
            for _ in range(3):  # kart bağlantıyı yeniden "Bağlı" saysın
                send(ser, last)
                time.sleep(0.6)
            take(ser, page, name)


if __name__ == "__main__":
    main()
