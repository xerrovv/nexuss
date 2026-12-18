import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from nexus_core import health, live, shell, sysinfo

RAW = {"os": {"caption": "Windows 11 Pro", "build": 22631, "arch": "64-bit", "boot": "2026-12-01T00:00:00.0000000Z"},
       "cpu": {"name": "CPU", "cores": 6, "threads": 12, "max_mhz": 3600}, "gpus": {"name": "GPU", "driver": "1.0"},
       "ram_bytes": 17179869184, "volumes": [{"letter": "C", "size": 1000, "free": 80}, {"letter": "D", "size": 1000, "free": 600}],
       "problem_devices": [{"name": "Unknown", "code": 28}], "startup_count": 20, "defender": False, "firewall": True, "secure_boot": None}


def snap():
    return sysinfo.parse_snapshot(json.dumps(RAW), now=datetime(2026, 12, 18, tzinfo=UTC))


def test_parse_snapshot_normalizes():
    s = snap()
    assert s["windows_name"] == "Windows 11" and s["ram_gb"] == 16.0
    assert isinstance(s["gpus"], list) and len(s["gpus"]) == 1  # PowerShell віддає один елемент без масиву
    assert round(s["uptime_days"]) == 17


def test_parse_snapshot_missing_data_is_none():
    s = sysinfo.parse_snapshot("{}")
    assert s["windows_name"] is None and s["ram_gb"] is None and s["uptime_days"] is None and s["volumes"] == []


@pytest.mark.parametrize("text", ["не json", "[]", ""])
def test_parse_snapshot_rejects_garbage(text):
    with pytest.raises(sysinfo.SnapshotError):
        sysinfo.parse_snapshot(text)


def test_score_is_transparent():
    value, parts = health.score(snap())
    assert value == 100 - 5 - 15 - 20 and sum(p for _, p in parts) == 40
    assert health.label(value) == "Є проблеми" and health.label(95) == "Добре" and health.label(75) == "Потребує уваги"


def test_unknown_values_are_not_penalized():
    value, parts = health.score({"defender": None, "firewall": None, "volumes": [], "problem_devices": []})
    assert value == 100 and parts == []


def test_recommendations_separate_problems_from_optional():
    recs = {r.id: r for r in health.analyze(snap())}
    assert recs["devices.problem"].kind == "problem" and recs["disk.low"].kind == "problem" and recs["security.defender"].kind == "problem"
    assert recs["startup.many"].kind == "optional" and recs["boot.uptime"].kind == "optional"
    assert "security.firewall" not in recs and "hardware.secure_boot" not in recs  # secure_boot=None: нічого не стверджуємо
    assert all(r.evidence and r.solution for r in recs.values())


def test_disk_warning_is_optional_between_10_and_20_percent():
    s = {"volumes": [{"letter": "C", "size": 100, "free": 15}]}
    assert health.analyze(s)[0].kind == "optional" and health.score(s)[0] == 95


def test_live_metrics_without_psutil_returns_none():
    m = live.LiveMetrics(psutil_module=None)
    assert all(v is None for v in m.sample().values())


def test_live_metrics_with_fake_psutil():
    counters = iter([SimpleNamespace(bytes_recv=0, bytes_sent=0), SimpleNamespace(bytes_recv=2048, bytes_sent=1024)])
    fake = SimpleNamespace(cpu_percent=lambda _: 12.5, cpu_freq=lambda: SimpleNamespace(current=3400.4),
                           virtual_memory=lambda: SimpleNamespace(percent=50.0, used=8 * 1024**3, total=16 * 1024**3),
                           disk_usage=lambda _: SimpleNamespace(percent=61.0), net_io_counters=lambda: next(counters))
    m = live.LiveMetrics(fake)
    first = m.sample()
    assert first["net_down"] is None and first["cpu"] == 12.5 and first["ram_total_gb"] == 16.0
    second = m.sample()
    assert second["net_down"] is not None and second["net_down"] > 0
    assert list(m.history["cpu"]) == [12.5, 12.5]


def test_human_rate():
    assert live.human_rate(None) == "Недоступно" and live.human_rate(512) == "512 Б/с" and live.human_rate(2048) == "2 КБ/с"


def test_powershell_command_is_argument_list():
    import base64
    cmd = shell.powershell_command("Write-Output 'привіт; calc'")
    assert isinstance(cmd, list) and "-EncodedCommand" in cmd
    assert "привіт; calc" in base64.b64decode(cmd[-1]).decode("utf-16le")
