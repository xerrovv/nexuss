import json

import pytest

from nexus_core import db, profiles, tweaks
from nexus_core.registry import MemoryRegistry, RegValue
from nexus_core.transactions import OperationError, OperationManager

DARK = tweaks.BY_ID["appearance.dark_theme"]


@pytest.fixture
def env(tmp_path):
    d, reg = db.Database(tmp_path / "n.db"), MemoryRegistry()
    return d, reg, OperationManager(d, reg, build=22631)


def test_apply_changes_registry_and_records_history(env):
    d, reg, m = env
    op = m.apply(DARK)
    assert reg.read("HKCU", tweaks.CV + r"\Themes\Personalize", "AppsUseLightTheme").data == 0
    assert m.history()[0]["status"] == "applied" and m.history()[0]["id"] == op
    assert m.state(DARK) == "applied"


def test_rollback_restores_previous_values(env):
    d, reg, m = env
    path = tweaks.CV + r"\Themes\Personalize"
    reg.write("HKCU", path, "AppsUseLightTheme", "DWORD", 1)  # SystemUsesLightTheme навмисно відсутній
    op = m.apply(DARK)
    m.rollback(op)
    assert reg.read("HKCU", path, "AppsUseLightTheme").data == 1
    assert not reg.read("HKCU", path, "SystemUsesLightTheme").exists
    assert m.history()[0]["status"] == "rolled_back"


def test_rollback_twice_is_refused(env):
    d, reg, m = env
    op = m.apply(DARK)
    m.rollback(op)
    with pytest.raises(OperationError):
        m.rollback(op)


def test_failed_verification_restores_and_marks_failed(env):
    d, reg, m = env

    class Liar(MemoryRegistry):
        def write(self, *a):  # запис «пройшов», але значення не змінилось
            pass
    m.backend = Liar()
    with pytest.raises(OperationError):
        m.apply(DARK)
    assert m.history()[0]["status"] == "failed"


def test_unsupported_value_type_blocks_apply(env):
    d, reg, m = env
    reg.write("HKCU", tweaks.CV + r"\Themes\Personalize", "AppsUseLightTheme", "BINARY", b"\x00")
    with pytest.raises(OperationError):
        m.apply(DARK)
    assert m.history() == []  # нічого не записано


def test_incompatible_build_refused(env):
    d, reg, m = env
    m.build = 19045
    with pytest.raises(OperationError):
        m.apply(tweaks.BY_ID["taskbar.align_left"])
    assert m.state(tweaks.BY_ID["taskbar.align_left"]) == "incompatible"


def test_rollback_unavailable_when_state_not_captured(env):
    d, reg, m = env
    op = m.apply(DARK)
    d.conn.execute("UPDATE operations_history SET old_value=NULL WHERE id=?", (op,))
    with pytest.raises(OperationError):
        m.rollback(op)
    assert m.history()[0]["status"] == "rollback_unavailable"


def test_last_applied_tracks_latest(env):
    d, reg, m = env
    first = m.apply(DARK)
    m.rollback(first)
    second = m.apply(DARK)
    assert m.last_applied(DARK.id) == second


def test_catalog_is_safe_and_unique():
    ids = [t.id for t in tweaks.CATALOG]
    assert len(ids) == len(set(ids))
    for t in tweaks.CATALOG:
        assert t.ops and all(o.hive == "HKCU" and o.kind == "DWORD" for o in t.ops) or t.admin
        assert t.risk in ("safe", "moderate")


def test_builtin_profiles_reference_known_tweaks():
    for p in profiles.BUILTIN.values():
        assert all(i in tweaks.BY_ID for i in p.tweaks)


def test_profile_roundtrip_and_compare():
    g, b = profiles.BUILTIN["Gaming"], profiles.BUILTIN["Balanced"]
    assert profiles.parse(profiles.export(g)) == g
    diff = profiles.compare(g, b)
    assert "gaming.game_mode" in diff["common"] and "appearance.dark_theme" in diff["only_b"]


@pytest.mark.parametrize("payload", [
    "{не json",
    json.dumps({"schema": 1, "name": "x", "tweaks": ["os.system('calc')"]}),
    json.dumps({"schema": 1, "name": "x", "tweaks": [], "run": "powershell -c calc"}),
    json.dumps({"schema": 2, "name": "x", "tweaks": []}),
    json.dumps({"schema": 1, "name": "bad\x00name", "tweaks": []}),
    json.dumps({"schema": 1, "name": "x", "tweaks": [1]}),
    json.dumps({"schema": 1, "name": "x", "tweaks": []}) + " " * 70000,
    "[]",
])
def test_malicious_profiles_rejected(payload):
    with pytest.raises(profiles.ProfileError):
        profiles.parse(payload)


def test_apply_profile_reports_per_tweak(env):
    d, reg, m = env
    m.build = 19045
    res = profiles.apply_profile(m, profiles.Profile("t", ("appearance.dark_theme", "taskbar.align_left")))
    assert not res["appearance.dark_theme"].startswith("ПОМИЛКА") and res["taskbar.align_left"].startswith("ПОМИЛКА")


def test_profile_saved_in_db(env):
    d, reg, m = env
    profiles.save(d, profiles.Profile("Мій", ("privacy.ads",)))
    assert profiles.load_all(d)["Мій"].tweaks == ("privacy.ads",)


def test_regvalue_dataclass():
    assert RegValue(False).exists is False
