"""Kablosuz cihazların pili (fare, kulaklık…) — Cihazlar sayfası (protokol v1.8, `bat` mesajı).

Cihazların pilini yememek için okumalar seyrek ve olabildiğince pasiftir:
- **UPower** (sistem D-Bus'ı): çekirdek sürücülerinin (ör. hid-steelseries-arctis) ve BlueZ'in zaten tuttuğu değeri
  okur; cihaza ek istek gitmez. 60 sn'de bir.
- **openrazer** (`/sys/bus/hid/drivers/razermouse/*/charge_level`): her okuma alıcı üzerinden fareye bir istek
  gönderir. Bu yüzden 5 dk'da bir ve yalnızca ekran kilitli değilken (fare kullanılıyorken) okunur.
- **headsetcontrol** (yedek): UPower kulaklık bulamazsa ve program kuruluysa, 5 dk'da bir.
Windows karşılığı: win/battery.py (headsetcontrol + Razer HID). İki taraf da `read(slow)` sunar.

Kalan süre tahmini: yalnızca cihazın okunabildiği (açık olduğu) süre sayılır, kapalıyken geçen zaman sayılmaz.
Pil yükselince (şarj, pil değişimi) ölçüm baştan başlar. Durum dosyası: ~/.local/state/pc-panel/pil.json
(Windows: %LOCALAPPDATA%\\pc-panel\\pil.json); servis yeniden başlasa da tahmin kaybolmaz.
"""

from __future__ import annotations

import asyncio
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

WINDOWS = sys.platform == "win32"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
FAST_S = 60     # pasif kaynaklar (UPower)
SLOW_S = 300    # cihaza istek gönderen kaynaklar (openrazer, headsetcontrol, Windows HID)
HYST = 5        # düşük pil uyarısı eşiğin bu kadar üstüne çıkınca yeniden kurulur
RISE = 2.0      # bu kadar yükselme = şarj / pil değişimi: tahmin baştan
EST_MIN_ACTIVE_S = 1800
EST_MIN_DROP = 2.0
MAX_ITEMS = 6          # kartta en çok 6 kutu: fare, kulaklık + 4 ek cihaz
EXTRA_ORDER = {"gamepad": 0, "keyboard": 1, "headset": 2, "mouse": 3, "other": 4}
FORGET_S = 30 * 86400  # bu kadar görülmeyen cihaz "kapalı" olarak da gösterilmez

if WINDOWS:
    STATE_PATH = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local") / "pc-panel" / "pil.json"
else:
    STATE_PATH = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local" / "state") / "pc-panel" / "pil.json"

KINDS = ("mouse", "headset", "keyboard", "gamepad", "other")
KIND_TR = {"mouse": "Fare", "headset": "Kulaklık", "keyboard": "Klavye", "gamepad": "Oyun kolu", "other": "Cihaz"}


@dataclass
class Reading:
    key: str            # kalıcı kimlik ("upower:…", "razer:1532:00B8")
    kind: str           # KINDS
    name: str
    pct: float | None   # None: cihaz kapalı / yanıt vermiyor
    state: str          # "dis" pilde · "chg" şarj oluyor · "full" dolu · "off" kapalı
    rechargeable: bool = True
    interval: float = FAST_S  # bu kaynağın okuma aralığı (açık kalma süresi hesabı için)
    approx: bool = False      # kaba düzey (ör. Xbox kumandası: boş / düşük / orta / dolu)


# --- Linux kaynakları ---------------------------------------------------------------------------

# UPower Device.Type → tür (bkz. UPower belgeleri: 5 Mouse, 6 Keyboard, 12 GamingInput, 17 Headset, 19 Headphones)
_UP_KIND = {5: "mouse", 6: "keyboard", 12: "gamepad", 17: "headset", 19: "headset", 18: "other", 21: "other",
            13: "other", 14: "other", 26: "other", 28: "other"}
# UPower Device.State: 1 Charging, 2 Discharging, 3 Empty, 4 FullyCharged, 5 PendingCharge, 6 PendingDischarge
_UP_STATE = {1: "chg", 2: "dis", 3: "dis", 4: "full", 5: "chg", 6: "dis"}

_bus = None


async def _upower() -> list[Reading]:
    global _bus
    from dbus_fast import BusType, Message
    from dbus_fast.aio import MessageBus

    if _bus is None or not _bus.connected:
        _bus = await MessageBus(bus_type=BusType.SYSTEM).connect()

    async def call(path: str, iface: str, member: str, sig: str = "", body: list | None = None):
        r = await asyncio.wait_for(_bus.call(Message(
            destination="org.freedesktop.UPower", path=path, interface=iface, member=member,
            signature=sig, body=body or [])), 2.0)
        if r.message_type.name == "ERROR":
            raise OSError(f"UPower: {r.error_name}")
        return r.body

    out: list[Reading] = []
    (paths,) = await call("/org/freedesktop/UPower", "org.freedesktop.UPower", "EnumerateDevices")
    for p in paths:
        (props,) = await call(p, "org.freedesktop.DBus.Properties", "GetAll", "s", ["org.freedesktop.UPower.Device"])
        d = {k: v.value for k, v in props.items()}
        kind = _UP_KIND.get(int(d.get("Type", 0)))
        if kind is None or d.get("PowerSupply"):
            continue  # dizüstü pili, UPS, şebeke… değil; yalnızca çevre birimleri
        name = " ".join(x for x in (d.get("Vendor", ""), d.get("Model", "")) if x).strip() or KIND_TR[kind]
        state, pct = int(d.get("State", 0)), float(d.get("Percentage", 0))
        present = bool(d.get("IsPresent", True)) and (state != 0 or pct > 0)
        out.append(Reading(f"upower:{d.get('NativePath') or p}", kind, name, pct if present else None,
                           _UP_STATE.get(state, "dis") if present else "off"))
    return out


def _razer_sysfs() -> list[Reading]:
    out = []
    for path in glob.glob("/sys/bus/hid/drivers/razermouse/*/charge_level"):
        dev = os.path.dirname(path)
        hid_id = os.path.basename(dev).split(".")[0]  # 0003:1532:00B8
        name = _read(os.path.join(dev, "device_type")) or "Razer fare"
        try:
            level = int(_read(path) or "0")
        except ValueError:
            level = 0
        # Fare uykudaysa / kapalıysa alıcı 0 döndürüyor
        charging = _read(os.path.join(dev, "charge_status")) == "1"
        rechargeable = _razer_rechargeable(name)
        out.append(Reading(f"razer:{hid_id}", "mouse", name, level * 100 / 255 if level else None,
                           ("chg" if charging else "dis") if level else "off", rechargeable, SLOW_S))
    return out


def _razer_rechargeable(name: str) -> bool:
    # openrazer'ın "şarj durumu yok, AA pil" listesindeki fareler (razermouse_driver.c, charge_status)
    aa = ("Viper V3 HyperSpeed", "DeathAdder V2 X HyperSpeed", "Basilisk X HyperSpeed", "Basilisk V3 X HyperSpeed",
          "Atheris", "Orochi V2", "Naga V2 HyperSpeed", "Basilisk Mobile")
    return not any(a.casefold() in name.casefold() for a in aa)


def _read(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def headsetcontrol(exe: str | None = None) -> list[Reading]:
    """`headsetcontrol -o json -b` (Linux ve Windows). Kurulu değilse boş liste."""
    exe = exe or shutil.which("headsetcontrol")
    if not exe:
        return []
    try:
        r = subprocess.run([exe, "-o", "json", "-b"], capture_output=True, text=True, encoding="utf-8",
                           timeout=8, creationflags=NO_WINDOW)
        data = json.loads(r.stdout or "{}")
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return []
    out = []
    for d in data.get("devices", []):
        bat = d.get("battery") or {}
        st = bat.get("status", "")
        if not st:
            continue
        level = bat.get("level")
        on = st in ("BATTERY_AVAILABLE", "BATTERY_CHARGING") and isinstance(level, (int, float)) and level >= 0
        name = d.get("product") or d.get("device") or "Kulaklık"
        out.append(Reading(f"hsc:{d.get('id_vendor')}:{d.get('id_product')}", "headset", name,
                           float(level) if on else None,
                           ("chg" if st == "BATTERY_CHARGING" else "dis") if on else "off", True, SLOW_S))
    return out


_slow_cache: list[Reading] = []


async def read(slow: bool) -> list[Reading]:
    """Linux: UPower her çağrıda; `slow` True ise openrazer ve (gerekirse) headsetcontrol da okunur, yoksa onların
    son değeri kullanılır."""
    global _slow_cache, _bus
    try:
        fast = await _upower()
    except Exception:  # UPower yok / D-Bus koptu: bir sonraki turda yeniden bağlan
        fast, _bus = [], None
    if slow:
        res = await asyncio.to_thread(_razer_sysfs)
        if not any(r.kind == "headset" for r in fast):
            res += await asyncio.to_thread(headsetcontrol)
        _slow_cache = res
    return fast + _slow_cache


# --- Ortak: tahmin, yuvalar, uyarılar -----------------------------------------------------------

def _fmt_left(sec: float) -> str:
    if sec >= 86400:
        return f"{sec / 86400:.0f} gün"
    return f"{sec / 3600:.0f} sa" if sec >= 3600 else f"{sec / 60:.0f} dk"


class BatteryTracker:
    """Okumalardan kartın kutularını kurar: 1. fare, 2. kulaklık (yoksa başka pilli cihaz, o da yoksa "bulunamadı"),
    ardından bağlı ek cihazlar (en çok MAX_ITEMS). Kalan süre tahmini ve düşük pil uyarısı (bütün kutular için)."""

    def __init__(self, path: Path | None = STATE_PATH) -> None:  # None: durum dosyası yok (tanı komutu)
        self.path = path
        self.dev: dict[str, dict] = {}
        self._saved_at = 0.0
        self._dirty = False
        self.warn = ""
        try:
            self.dev = json.loads(path.read_text(encoding="utf-8")).get("dev", {}) if path else {}
        except (OSError, ValueError, AttributeError):
            self.dev = {}

    def _save(self, now: float, force: bool = False) -> None:
        if not self.path or not self._dirty or (not force and now - self._saved_at < 300):
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"dev": self.dev}, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self._saved_at, self._dirty = now, False
        except OSError:
            pass

    def _track(self, r: Reading, now: float) -> dict:
        d = self.dev.setdefault(r.key, {})
        d.update(kind=r.kind, name=r.name, rc=int(r.rechargeable), ax=int(r.approx))
        if r.pct is None:
            return d  # kapalı: süre sayılmaz, son değer kalır
        p = round(r.pct, 1)
        lp, lt = d.get("lp"), d.get("lt")
        if r.state in ("chg", "full") or lp is None or p > lp + RISE or "drop" not in d:
            d["drop"], d["act"] = 0.0, 0.0  # şarj / pil değişimi / ilk görüş: ölçüm baştan
        elif lt and 0 < now - lt <= 2 * r.interval + 30:
            # Yalnızca kesintisiz okunan aralıklar: hem süre hem düşüş (kapalıyken / PC kapalıyken olan sayılmaz)
            d["act"] = d.get("act", 0.0) + (now - lt)
            d["drop"] = d.get("drop", 0.0) + (lp - p)
        d["lp"], d["lt"], d["seen"] = p, now, now
        self._dirty = True
        return d

    def _estimate(self, d: dict) -> int:
        drop, act = d.get("drop", 0.0), d.get("act", 0.0)
        if act < EST_MIN_ACTIVE_S or drop < EST_MIN_DROP:
            return -1
        return int(d["lp"] / (drop / act))  # şimdiki düzey / ortalama düşüş hızı

    def update(self, readings: list[Reading], threshold: float, now: float | None = None
               ) -> tuple[dict, list[tuple[str, str, str]]]:
        """(`bat` mesajı, yeni bildirimler [(başlık, gövde, düzey)])."""
        now = now or time.time()
        current = {}
        for r in readings:
            if r.key not in current:
                current[r.key] = (r, self._track(r, now))

        def pick(kinds: tuple[str, ...], taken: set[str]) -> str | None:
            live = [k for k, (r, _) in current.items() if r.kind in kinds and k not in taken]
            on = [k for k in live if current[k][0].pct is not None]
            if on or live:
                return (on or live)[0]
            # Şu an görünmüyor (kulaklık kapalı, alıcı çıkarılmış): en son görülen cihaz, "kapalı" olarak
            old = sorted((k for k, d in self.dev.items() if d.get("kind") in kinds and k not in taken
                          and now - d.get("seen", 0) < FORGET_S),
                         key=lambda k: self.dev[k].get("seen", 0), reverse=True)
            return old[0] if old else None

        taken: set[str] = set()
        slots = []
        for kinds in (("mouse",), ("headset",)):
            k = pick(kinds, taken)
            if k is None:  # bu türde hiç cihaz yok: varsa başka bir pilli cihaz göster
                k = pick(("keyboard", "gamepad", "other"), taken)
            if k:
                taken.add(k)
            slots.append((kinds[0], k))
        # Ek cihazlar (oyun kolları, klavye, ikinci kulaklık…): yalnızca şu an kaynakların bildirdikleri; çıkarılınca
        # ya da kapanınca kaynaktan düşen cihazın kutusu kalkar (kart kutu sayısını buna göre kurar)
        extras = sorted((k for k in current if k not in taken),
                        key=lambda k: (EXTRA_ORDER.get(current[k][0].kind, 9), current[k][0].pct is None,
                                       current[k][0].name.casefold(), k))
        slots += [(current[k][0].kind, k) for k in extras[:MAX_ITEMS - len(slots)]]

        items, warns, notes = [], [], []
        for slot_kind, k in slots:
            if k is None:
                items.append({"k": slot_kind, "st": "none", "p": -1})
                continue
            d = self.dev[k]
            r = current.get(k, (None,))[0]
            state = r.state if r else "off"
            pct = d.get("lp")
            age = int(now - d["lt"]) if d.get("lt") else -1
            item = {"k": d["kind"], "n": d["name"][:40], "st": state, "p": -1 if pct is None else round(pct),
                    "nr": 0 if d.get("rc", 1) else 1, "left": self._estimate(d) if state == "dis" else -1,
                    "age": age}
            if d.get("ax"):
                item["ax"] = 1
            low = state == "dis" and pct is not None and threshold > 0 and pct <= threshold
            if low:
                item["low"] = 1
            items.append(item)

            # Düşük pil: eşik altına inince bir kez bildirim + üst şeritte uyarı; şarj / eşik+HYST üstü kurar
            if low:
                what = KIND_TR.get(d["kind"], "Cihaz")
                warns.append(f"{what} pili %{pct:.0f}")
                if not d.get("warned"):
                    d["warned"] = 1
                    self._dirty = True
                    todo = "Pili değiştirme zamanı" if not d.get("rc", 1) else "Şarj etme zamanı"
                    left = item["left"]
                    body = f"{d['name']} · {todo}" + (f" (yaklaşık {_fmt_left(left)} kaldı)" if left > 0 else "")
                    notes.append((f"{what} pili %{pct:.0f}", body, "err" if pct <= threshold / 2 else "wait"))
            elif d.get("warned") and (state in ("chg", "full") or (pct is not None and pct >= threshold + HYST)):
                d["warned"] = 0
                self._dirty = True

        self.warn = " · ".join(warns)
        self._save(now)
        return {"t": "bat", "items": items}, notes

    def close(self) -> None:
        self._save(time.time(), force=True)
