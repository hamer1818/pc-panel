"""Sistem sesi ve mikrofon (PipeWire / WirePlumber `wpctl`).

Mikrofon: varsayılan kaynak çoğu zaman sanal bir kaynaktır (ör. Easy Effects Source); yalnızca onu susturmak gerçek
mikrofonları (USB kulaklık, anakart girişi) açık bırakıyordu ve doğrudan cihazı kullanan uygulamalar (Discord vb.)
sesi almaya devam ediyordu. Bu yüzden mikrofon kapat/aç, varsayılan kaynakla birlikte bütün fiziksel kaynaklara
(`media.class = Audio/Source`) uygulanır; "kapalı" ancak hepsi sessizse kabul edilir.
"""

from __future__ import annotations

import asyncio
import json
import re
import time

SINK = "@DEFAULT_AUDIO_SINK@"
SOURCE = "@DEFAULT_AUDIO_SOURCE@"
MAX_VOLUME = 1.0  # %100 üstüne çıkılmasın (wpctl -l)
_VOL_RE = re.compile(r"Volume:\s*([0-9.]+)(\s*\[MUTED\])?")


async def _run(*args: str) -> str | None:
    try:
        proc = await asyncio.create_subprocess_exec(
            "wpctl", *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(proc.communicate(), 2.0)
    except (OSError, asyncio.TimeoutError):
        return None
    return out.decode(errors="replace") if proc.returncode == 0 else None


async def _get(node: str) -> tuple[int | None, bool | None]:
    out = await _run("get-volume", node)
    m = _VOL_RE.search(out or "")
    if not m:
        return None, None
    return round(float(m.group(1)) * 100), bool(m.group(2))


_sources: tuple[float, list[str]] = (0.0, [])  # (okunma anı, fiziksel kaynak kimlikleri)
SOURCES_TTL = 10.0


async def _physical_sources() -> list[str]:
    """Fiziksel mikrofon düğümleri (pw-dump; 10 sn önbellek: cihaz takılıp çıkarılabilir)."""
    global _sources
    if time.monotonic() - _sources[0] < SOURCES_TTL:
        return _sources[1]
    ids: list[str] = []
    try:
        proc = await asyncio.create_subprocess_exec(
            "pw-dump", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        out, _ = await asyncio.wait_for(proc.communicate(), 3.0)
        for o in json.loads(out or b"[]"):
            props = (o.get("info") or {}).get("props") or {}
            if o.get("type") == "PipeWire:Interface:Node" and props.get("media.class") == "Audio/Source":
                ids.append(str(o["id"]))
    except (OSError, asyncio.TimeoutError, ValueError):
        ids = _sources[1]
    _sources = (time.monotonic(), ids)
    return ids


async def _mic_nodes() -> list[str]:
    return [SOURCE, *await _physical_sources()]


async def state() -> dict:
    (v, mute), (mic, src_mute) = await asyncio.gather(_get(SINK), _get(SOURCE))
    phys = await asyncio.gather(*(_get(i) for i in await _physical_sources()))
    mutes = [src_mute] + [m for _, m in phys]
    mic_mute = None if src_mute is None else all(bool(m) for m in mutes if m is not None)
    return {"volume": v, "mute": mute, "mic": mic, "mic_mute": mic_mute}


async def set_volume(pct: float) -> bool:
    pct = max(0.0, min(100.0, pct))
    return await _run("set-volume", "-l", str(MAX_VOLUME), SINK, f"{pct / 100:.2f}") is not None


async def toggle_mute() -> bool:
    return await _run("set-mute", SINK, "toggle") is not None


async def toggle_mic() -> bool:
    """Hepsi sessizse hepsini aç, değilse hepsini sustur (karışık durumda önce susturmak güvenli olan)."""
    nodes = await _mic_nodes()
    states = await asyncio.gather(*(_get(n) for n in nodes))
    all_muted = all(bool(m) for _, m in states if m is not None)
    target = "0" if all_muted else "1"
    results = await asyncio.gather(*(_run("set-mute", n, target) for n in nodes))
    return results[0] is not None
