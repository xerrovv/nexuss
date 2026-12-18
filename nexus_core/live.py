"""Живі метрики через psutil. Без psutil або датчика значення None, нічого не вигадується."""
import os
import time
from collections import deque
from typing import Any


def _import_psutil() -> Any:
    try:
        import psutil
        return psutil
    except ImportError:
        return None


class LiveMetrics:
    def __init__(self, psutil_module: Any = "auto", history: int = 120):
        self.ps = _import_psutil() if psutil_module == "auto" else psutil_module
        self.history = {k: deque(maxlen=history) for k in ("cpu", "ram", "disk", "net_down", "net_up")}
        self._net: tuple[float, int, int] | None = None
        self.root = (os.environ.get("SystemDrive", "C:") + "\\") if os.name == "nt" else "/"

    def sample(self) -> dict[str, Any]:
        out: dict[str, Any] = dict.fromkeys(("cpu", "cpu_mhz", "ram", "ram_used_gb", "ram_total_gb", "disk", "net_down", "net_up"))
        if self.ps is None:
            return out
        ps = self.ps
        out["cpu"] = ps.cpu_percent(None)
        try:
            freq = ps.cpu_freq()
            out["cpu_mhz"] = round(freq.current) if freq else None
        except Exception:  # noqa: BLE001
            pass
        mem = ps.virtual_memory()
        out.update(ram=mem.percent, ram_used_gb=round(mem.used / 1024**3, 1), ram_total_gb=round(mem.total / 1024**3, 1))
        try:
            out["disk"] = ps.disk_usage(self.root).percent
        except OSError:
            pass
        counters, t = ps.net_io_counters(), time.monotonic()
        if self._net and t > self._net[0]:
            dt = t - self._net[0]
            out["net_down"] = max(0.0, (counters.bytes_recv - self._net[1]) / dt)
            out["net_up"] = max(0.0, (counters.bytes_sent - self._net[2]) / dt)
        self._net = (t, counters.bytes_recv, counters.bytes_sent)
        for key in self.history:
            if out.get(key) is not None:
                self.history[key].append(out[key])
        return out


def human_rate(value: float | None) -> str:
    if value is None:
        return "Недоступно"
    for unit in ("Б/с", "КБ/с", "МБ/с"):
        if value < 1024:
            return f"{value:.0f} {unit}"
        value /= 1024
    return f"{value:.1f} ГБ/с"
