"""Kartın ekran görüntüsünü PNG olarak alır (geliştirme aracı, kart yazılımı 0.12.0+).

Port tek programa açıldığı için önce servisi durdurun:
    systemctl --user stop pc-panel          (Windows: Stop-ScheduledTask "PC Panel")
    uv run python tools/ekran_goruntusu.py --sayfa 4 -o cihazlar.png
    uv run python tools/ekran_goruntusu.py --sayfa 4 --gonder ornek.jsonl -o deneme.png
    systemctl --user start pc-panel

--gonder: görüntüden önce karta gönderilecek JSON satırları (ör. denemelik `bat` mesajları).
Sayfalar (kart 0.13.0+): 0 Sistem · 1 Medya · 2 Başlat · 3 Diğer (Geliştirici) · 4 Diğer › Cihazlar.
(0.12.0: 0 Sistem · 1 Medya · 2 Uygulamalar · 3 Kısayollar · 4 Geliştirici · 5 Cihazlar.)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import zlib

import serial
from PIL import Image

from pc_panel.link import DEFAULT_BAUD, find_port


def read_shot(ser: serial.Serial, timeout: float = 30.0) -> tuple[int, int, bytes]:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        line = ser.readline()
        if not line.startswith(b'{"t":"shot"'):
            continue
        head = json.loads(line)
        n = head.get("n", 0)
        if not n:
            sys.exit("kart görüntü alamadı (bellek yetmedi?)")
        data = bytearray()
        while len(data) < n and time.monotonic() < deadline:
            data += ser.read(n - len(data))
        if len(data) < n:
            sys.exit(f"görüntü yarım kaldı ({len(data)}/{n} bayt)")
        if zlib.crc32(data) != head["crc"]:
            sys.exit("CRC tutmadı, yeniden deneyin")
        return head["w"], head["h"], bytes(data)
    sys.exit("kart yanıt vermedi (yazılım 0.12.0+ mı? servis durduruldu mu?)")


def rgb565_to_png(w: int, h: int, data: bytes, path: str) -> None:
    # RGB565 küçük uçlu → RGB888
    px = memoryview(data).cast("H")
    out = bytearray(w * h * 3)
    for i, v in enumerate(px):
        r, g, b = v >> 11, (v >> 5) & 0x3F, v & 0x1F
        out[3 * i:3 * i + 3] = bytes(((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2)))
    Image.frombytes("RGB", (w, h), bytes(out)).save(path)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("-o", "--cikti", default="ekran.png")
    p.add_argument("--sayfa", type=int, default=-1, help="önce bu sayfaya geç (varsayılan: o anki sayfa)")
    p.add_argument("--gonder", help="önce gönderilecek JSON satırları dosyası")
    p.add_argument("--port")
    a = p.parse_args()
    port = find_port(a.port)
    if not port:
        sys.exit("kart bulunamadı")
    with serial.Serial(port, DEFAULT_BAUD, timeout=0.5, exclusive=True) as ser:
        time.sleep(0.3)
        ser.reset_input_buffer()
        if a.gonder:
            with open(a.gonder, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        ser.write(line.strip().encode() + b"\n")
                        time.sleep(0.05)
            time.sleep(0.5)
        ser.write(json.dumps({"t": "shot", "page": a.sayfa}).encode() + b"\n")
        w, h, data = read_shot(ser)
    rgb565_to_png(w, h, data, a.cikti)
    print(f"{a.cikti} ({w}×{h})")


if __name__ == "__main__":
    main()
