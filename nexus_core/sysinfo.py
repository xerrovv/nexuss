"""Збір і розбір реальної інформації про систему. Чого немає, того None (в інтерфейсі «Недоступно»)."""
import json
from datetime import UTC, datetime
from typing import Any

from .shell import run_powershell

COLLECT_PS = r"""$o=Get-CimInstance Win32_OperatingSystem
$c=Get-CimInstance Win32_Processor | Select-Object -First 1
$b=Get-CimInstance Win32_BaseBoard; $i=Get-CimInstance Win32_BIOS
$sb=$null; try{$sb=[bool](Confirm-SecureBootUEFI)}catch{}
$av=$null; try{$av=[bool](Get-MpComputerStatus).AntivirusEnabled}catch{}
$fw=$null; try{$fw=(@(Get-NetFirewallProfile | Where-Object {-not $_.Enabled}).Count -eq 0)}catch{}
[pscustomobject]@{
 os=@{caption=$o.Caption;version=$o.Version;build=[int]$o.BuildNumber;arch=$o.OSArchitecture;boot=$o.LastBootUpTime.ToUniversalTime().ToString('o')}
 cpu=@{name=("$($c.Name)").Trim();cores=$c.NumberOfCores;threads=$c.NumberOfLogicalProcessors;max_mhz=$c.MaxClockSpeed}
 gpus=@(Get-CimInstance Win32_VideoController | ForEach-Object {@{name=$_.Name;driver=$_.DriverVersion}})
 ram_bytes=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory
 volumes=@(Get-Volume | Where-Object DriveLetter | ForEach-Object {@{letter="$($_.DriveLetter)";size=$_.Size;free=$_.SizeRemaining}})
 board=@{vendor=$b.Manufacturer;product=$b.Product}
 bios=@{version=$i.SMBIOSBIOSVersion}
 problem_devices=@(Get-CimInstance Win32_PnPEntity | Where-Object ConfigManagerErrorCode -ne 0 | ForEach-Object {@{name=$_.Name;code=$_.ConfigManagerErrorCode}})
 startup_count=@(Get-CimInstance Win32_StartupCommand).Count
 secure_boot=$sb; defender=$av; firewall=$fw
} | ConvertTo-Json -Depth 5 -Compress
"""


class SnapshotError(ValueError):
    pass


def _list(value: Any) -> list[Any]:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def parse_snapshot(text: str, now: datetime | None = None) -> dict[str, Any]:
    try:
        raw = json.loads(text)
    except ValueError as e:
        raise SnapshotError("Некоректна відповідь системи") from e
    if not isinstance(raw, dict):
        raise SnapshotError("Некоректна відповідь системи")
    snap: dict[str, Any] = dict(raw)
    snap["gpus"], snap["volumes"], snap["problem_devices"] = _list(raw.get("gpus")), _list(raw.get("volumes")), _list(raw.get("problem_devices"))
    os_info = raw.get("os") or {}
    build = os_info.get("build")
    snap["windows_name"] = None if not isinstance(build, int) else ("Windows 11" if build >= 22000 else "Windows 10")
    ram = raw.get("ram_bytes")
    snap["ram_gb"] = round(ram / 1024**3, 1) if isinstance(ram, (int, float)) and ram > 0 else None
    snap["uptime_days"] = None
    try:
        boot = datetime.fromisoformat(os_info["boot"].replace("Z", "+00:00"))
        snap["uptime_days"] = max(0.0, ((now or datetime.now(UTC)) - boot).total_seconds() / 86400)
    except (KeyError, ValueError, AttributeError):
        pass
    return snap


def collect() -> dict[str, Any]:
    result = run_powershell(COLLECT_PS, timeout=120)
    if result.returncode != 0 or not result.stdout.strip():
        raise SnapshotError(result.stdout.strip() or result.stderr.strip() or "PowerShell не повернув даних")
    return parse_snapshot(result.stdout)
