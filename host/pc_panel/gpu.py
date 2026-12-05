"""NVIDIA GPU verileri (NVML / nvidia-ml-py). GPU ya da sürücü yoksa sessizce devre dışı kalır.

Sürücü çalışırken değişirse (Windows'ta NVIDIA App / Windows Update sürücüyü yeniden başlatmadan günceller;
sürücü sıfırlaması / TDR de olur) eski NVML tutamacı geçersiz kalır. Windows'ta ctypes, nvml.dll içindeki erişim
ihlalini `OSError` olarak fırlatır — bu yalnızca `NVMLError` yakalanırken servisin ölçüm döngüsünü öldürmüştü.
Artık: GPU "kayboldu" sayılır, değerler None ("-") olur, NVML her RETRY_S'de yeniden başlatılmayı dener.
Süreçteki nvml.dll eski sürücüye ait kaldığı için Windows'ta yeniden bağlanma olmayabilir; RESTART_AFTER deneme
sonra `need_restart` kalkar ve servis yeniden başlatılmak üzere çıkar (Görev Zamanlayıcı ≤1 dk'da açar).
Linux'ta yeniden başlatma istenmez: sürücü modülü yeniden açılışa kadar değişmez, servis döngüye girerdi.
"""

from __future__ import annotations

import sys
import time

import pynvml

RETRY_S = 10.0
RESTART_AFTER = 6  # ≈ 1 dk yeniden bağlanamazsa (yalnızca Windows)

# Bu hatalar "özellik yok" değil, tutamacın / sürücünün gittiği anlamına gelir
_LOST_CODES = {
    pynvml.NVML_ERROR_GPU_IS_LOST,
    pynvml.NVML_ERROR_UNINITIALIZED,
    pynvml.NVML_ERROR_DRIVER_NOT_LOADED,
    pynvml.NVML_ERROR_LIB_RM_VERSION_MISMATCH,
    getattr(pynvml, "NVML_ERROR_RESET_REQUIRED", -1),
}


class _Lost(Exception):
    pass


class GpuCollector:
    def __init__(self, index: int = 0, log=None) -> None:
        self.index = index
        self.log = log or (lambda _msg: None)
        self.available = False     # NVML bağlı, tutamaç geçerli
        self.name: str | None = None
        self.lost = False          # çalışıyordu, sonra koptu → yeniden bağlanmayı dene
        self.need_restart = False  # Windows: yeniden bağlanamadı, servis yeniden başlatılmalı
        self._h = None
        self._fails = 0
        self._retry_at = 0.0
        self._init()

    def _init(self) -> bool:
        try:
            pynvml.nvmlInit()
        except (pynvml.NVMLError, OSError):
            return False
        try:
            h = pynvml.nvmlDeviceGetHandleByIndex(self.index)
            name = pynvml.nvmlDeviceGetName(h)
        except (pynvml.NVMLError, OSError):
            self._shutdown()
            return False
        self._h = h
        self.name = name.decode() if isinstance(name, bytes) else name
        self.available = True
        return True

    def _shutdown(self) -> None:
        try:
            pynvml.nvmlShutdown()
        except (pynvml.NVMLError, OSError):
            pass

    def _drop(self, err: Exception) -> None:
        self.available = False
        self.lost = True
        self._h = None
        self._fails = 0
        self._retry_at = time.monotonic() + RETRY_S
        self.log(f"GPU okunamıyor ({err}); sürücü değişmiş / sıfırlanmış olabilir, yeniden bağlanılacak")
        self._shutdown()

    def _recover(self) -> None:
        if time.monotonic() < self._retry_at:
            return
        self._retry_at = time.monotonic() + RETRY_S
        if self._init():
            self.lost = False
            self.log(f"GPU yeniden bağlandı: {self.name}")
            return
        self._fails += 1
        if sys.platform == "win32" and self._fails >= RESTART_AFTER and not self.need_restart:
            self.need_restart = True
            self.log("GPU'ya yeniden bağlanılamadı (süreçteki nvml.dll eski sürücüye ait); servis yeniden başlatılacak")

    def _try(self, fn, *args):
        try:
            return fn(self._h, *args)
        except pynvml.NVMLError as e:
            if e.value in _LOST_CODES:
                raise _Lost(e) from e
            return None  # bu GPU'da desteklenmeyen değer (ör. fan)
        except OSError as e:  # Windows: nvml.dll içinde erişim ihlali (geçersiz tutamaç)
            raise _Lost(e) from e

    def sample(self) -> dict | None:
        if not self.available:
            if self.lost:
                self._recover()
            if not self.available:
                return None
        try:
            util = self._try(pynvml.nvmlDeviceGetUtilizationRates)
            mem = self._try(pynvml.nvmlDeviceGetMemoryInfo)
            power_mw = self._try(pynvml.nvmlDeviceGetPowerUsage)
            limit_mw = self._try(pynvml.nvmlDeviceGetEnforcedPowerLimit)
            temp = self._try(pynvml.nvmlDeviceGetTemperature, pynvml.NVML_TEMPERATURE_GPU)
            fan = self._try(pynvml.nvmlDeviceGetFanSpeed)
            clock = self._try(pynvml.nvmlDeviceGetClockInfo, pynvml.NVML_CLOCK_GRAPHICS)
        except _Lost as e:
            self._drop(e.__cause__ or e)
            return None
        return {
            "name": self.name,
            "util": util.gpu if util else None,
            "mem_util": util.memory if util else None,
            "temp": temp,
            "vram_used": mem.used if mem else None,
            "vram_total": mem.total if mem else None,
            "power_w": round(power_mw / 1000, 1) if power_mw is not None else None,
            "power_limit_w": round(limit_mw / 1000) if limit_mw is not None else None,
            "fan_pct": fan,
            "clock_mhz": clock,
        }

    def close(self) -> None:
        if self.available:
            self._shutdown()
