"""Kablosuz cihazların pili — Windows. Linux karşılığı: battery.py (UPower + openrazer). Arayüz aynı: `read(slow)`.

- **headsetcontrol** (PATH'te ya da `%LOCALAPPDATA%\\pc-panel\\headsetcontrol.exe`): SteelSeries, Logitech,
  Corsair, HyperX… kulaklıkları. https://github.com/Sapd/HeadsetControl (Windows sürümü var).
- **Razer fareler** (Synapse gerekmez): openrazer'ın kullandığı 90 baytlık özellik raporu (komut sınıfı 0x07,
  0x80 pil düzeyi, 0x84 şarj durumu) hidapi ile gönderilir. Windows fare koleksiyonunu okuma/yazma için açtırmaz;
  hidapi o zaman erişimsiz açar, özellik raporları yine çalışır.
Her ikisi de cihaza istek gönderdiği için yalnızca `slow` turlarında (5 dk'da bir, ekran kilitli değilken) okunur.
- **Xbox kumandaları** (XInput, en çok 4): sürücünün tuttuğu kaba düzey (boş / düşük / orta / dolu), her turda;
  kumandaya istek gitmez. Kablolu bağlı kumanda (pil yok) gösterilmez.

⚠️ Windows'ta henüz denenmedi (2026-12-03, Linux'ta yazıldı); bkz. docs/00-plan.md Faz 9 [SEN] adımı.
"""

from __future__ import annotations

import asyncio
import ctypes
import os
import shutil
import time
from functools import reduce

from ..battery import SLOW_S, Reading, _razer_rechargeable, headsetcontrol

RAZER_VID = 0x1532
_TRANSACTION_IDS = (0x1F, 0x3F, 0xFF, 0x00)  # cihaza göre değişiyor (openrazer razermouse_driver.c)
_good_tid: dict[int, tuple[bytes, int]] = {}   # PID → (çalışan HID yolu, işlem kimliği)
_cache: list[Reading] = []


def _report(tid: int, cls: int, cmd: int, size: int = 2) -> bytes:
    r = bytearray(90)
    r[1], r[5], r[6], r[7] = tid, size, cls, cmd
    r[88] = reduce(lambda a, b: a ^ b, r[2:88], 0)
    return bytes([0]) + bytes(r)  # başta rapor kimliği 0


def _query(dev, tid: int, cls: int, cmd: int) -> int | None:
    dev.send_feature_report(_report(tid, cls, cmd))
    time.sleep(0.08)
    resp = bytes(dev.get_feature_report(0, 91))
    if len(resp) == 91:
        resp = resp[1:]  # rapor kimliği
    # resp[0] durum: 0x02 başarılı · 0x01 meşgul · 0x03 hata · 0x04 zaman aşımı · 0x05 desteklenmiyor
    if len(resp) >= 10 and resp[0] == 0x02 and resp[6] == cls and resp[7] == cmd:
        return resp[9]  # argümanlar[1]
    return None


def _razer() -> list[Reading]:
    try:
        import hid  # hidapi paketi
    except ImportError:
        return []
    by_pid: dict[int, list[dict]] = {}
    for info in hid.enumerate(RAZER_VID, 0):
        by_pid.setdefault(info["product_id"], []).append(info)
    out = []
    for pid, infos in by_pid.items():
        usages = {(i.get("usage_page"), i.get("usage")) for i in infos}
        kind = "mouse" if (1, 2) in usages else "keyboard" if (1, 6) in usages else "other"
        name = next((i.get("product_string") for i in infos if i.get("product_string")), "") or "Razer"
        if kind != "mouse":
            continue  # şimdilik yalnızca fareler (klavyelerin çoğu kablolu)
        tries = [_good_tid[pid]] if pid in _good_tid else [(i["path"], t) for i in infos for t in _TRANSACTION_IDS]
        level = charging = None
        for path, tid in tries:
            dev = hid.device()
            try:
                dev.open_path(path)
                level = _query(dev, tid, 0x07, 0x80)
                if level is not None:
                    _good_tid[pid] = (path, tid)
                    charging = _query(dev, tid, 0x07, 0x84) if _razer_rechargeable(name) else 0
                    break
            except (OSError, ValueError):
                continue
            finally:
                dev.close()
        if level is None and pid in _good_tid:
            del _good_tid[pid]  # yol değişmiş olabilir (alıcı başka porta takıldı): bir dahakine hepsini dene
        on = bool(level)  # fare uykudaysa / kapalıysa alıcı 0 döndürüyor
        out.append(Reading(f"razer:1532:{pid:04X}", kind, name, level * 100 / 255 if on else None,
                           ("chg" if charging else "dis") if on else "off", _razer_rechargeable(name), SLOW_S))
    return out


class _XInputBattery(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ubyte), ("level", ctypes.c_ubyte)]


_XINPUT_LEVEL = {0: 5.0, 1: 25.0, 2: 60.0, 3: 100.0}  # BATTERY_LEVEL_EMPTY / LOW / MEDIUM / FULL → yaklaşık %
_xinput = None


def _xbox() -> list[Reading]:
    global _xinput
    if _xinput is None:
        _xinput = False
        for dll in ("xinput1_4", "xinput9_1_0"):
            try:
                _xinput = ctypes.WinDLL(dll)
                break
            except OSError:
                continue
    if not _xinput:
        return []
    out = []
    for i in range(4):
        info = _XInputBattery()
        if _xinput.XInputGetBatteryInformation(i, 0, ctypes.byref(info)) != 0:  # 0: BATTERY_DEVTYPE_GAMEPAD
            continue  # bağlı değil
        # type: 0 bağlı değil · 1 kablolu (pil yok) · 2 alkalin · 3 NiMH (şarjlı) · 0xFF bilinmiyor
        if info.type in (0, 1):
            continue
        out.append(Reading(f"xinput:{i}", "gamepad", f"Xbox kumandası {i + 1}", _XINPUT_LEVEL.get(info.level),
                           "dis", info.type != 2, approx=True))
    return out


def _headsetcontrol_exe() -> str | None:
    local = os.path.join(os.environ.get("LOCALAPPDATA", ""), "pc-panel", "headsetcontrol.exe")
    return shutil.which("headsetcontrol") or (local if os.path.isfile(local) else None)


async def read(slow: bool) -> list[Reading]:
    global _cache
    if slow:
        exe = _headsetcontrol_exe()
        _cache = await asyncio.to_thread(_razer) + (await asyncio.to_thread(headsetcontrol, exe) if exe else [])
    return list(_cache) + await asyncio.to_thread(_xbox)
