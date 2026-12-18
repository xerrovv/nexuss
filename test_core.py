import json
import sqlite3

import pytest

from nexus_core import config, db, i18n, paths


def test_safe_join_blocks_traversal(tmp_path):
    assert paths.safe_join(tmp_path, "a", "b.txt").parent.name == "a"
    with pytest.raises(ValueError):
        paths.safe_join(tmp_path, "..", "evil.txt")


def test_portable_flag_and_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("NEXUS_DATA_DIR", str(tmp_path / "custom"))
    assert paths.data_dir([]).exists()
    monkeypatch.delenv("NEXUS_DATA_DIR")
    assert paths.is_portable(["x", "--portable"])


def test_settings_defaults_and_roundtrip(tmp_path):
    s = config.Settings(tmp_path / "s.json")
    assert s.get("language") == "uk-UA"
    s.set("language", "pl-PL")
    assert config.Settings(tmp_path / "s.json").get("language") == "pl-PL"


def test_settings_rejects_invalid(tmp_path):
    s = config.Settings(tmp_path / "s.json")
    with pytest.raises(ValueError):
        s.set("language", "xx-XX")
    with pytest.raises(KeyError):
        s.set("unknown", 1)


def test_settings_corrupt_file_recovered(tmp_path):
    p = tmp_path / "s.json"
    p.write_text("{не json", encoding="utf-8")
    assert config.Settings(p).get("theme") == "Nexus Blue"
    assert list(tmp_path.glob("s.bad-*"))


def test_settings_malicious_types_ignored(tmp_path):
    p = tmp_path / "s.json"
    p.write_text(json.dumps({"language": 5, "hardware_refresh_seconds": 9999, "__import__": "os"}), encoding="utf-8")
    s = config.Settings(p)
    assert s.get("language") == "uk-UA" and s.get("hardware_refresh_seconds") == 2
    assert "__import__" not in s.data


def test_db_migrates_and_has_all_tables(tmp_path):
    d = db.Database(tmp_path / "n.db")
    names = {r[0] for r in d.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for table in ("application_settings", "system_snapshots", "optimization_profiles", "operations_history", "backups",
                  "scan_results", "driver_inventory", "software_inventory", "benchmark_results", "notifications", "cloud_cache"):
        assert table in names
    assert d.schema_version == len(db.MIGRATIONS)
    d.close()


def test_db_transaction_rolls_back(tmp_path):
    d = db.Database(tmp_path / "n.db")
    with pytest.raises(RuntimeError):
        with d.transaction() as c:
            c.execute("INSERT INTO notifications(created, level, message) VALUES ('t','info','x')")
            raise RuntimeError
    assert d.conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] == 0


def test_db_status_constraint(tmp_path):
    d = db.Database(tmp_path / "n.db")
    with pytest.raises(sqlite3.IntegrityError):
        d.conn.execute("INSERT INTO operations_history(id,created,module,title,target,status) VALUES ('1','t','m','t','x','bogus')")


def test_db_recovers_from_corruption(tmp_path):
    p = tmp_path / "n.db"
    p.write_bytes(b"this is not a sqlite database" * 100)
    d = db.Database(p)
    assert d.recovered_from is not None and d.recovered_from.exists()
    assert d.schema_version == len(db.MIGRATIONS)


def test_db_backup_is_valid(tmp_path):
    d = db.Database(tmp_path / "n.db")
    d.conn.execute("INSERT INTO notifications(created, level, message) VALUES ('t','info','hello')")
    copy = sqlite3.connect(d.backup(tmp_path / "copy.db"))
    assert copy.execute("SELECT message FROM notifications").fetchone()[0] == "hello"


def test_i18n_fallback_and_format():
    t = i18n.Translator("pl-PL")
    assert t.t("dashboard") == "Pulpit"
    assert t.t("items_count", count=3) == "Elementów: 3"
    assert t.t("no_such_key") == "no_such_key"


def test_i18n_missing_language_falls_back_to_english():
    assert i18n.Translator("de-DE").t("dashboard") == "Dashboard"


def test_i18n_all_locales_have_same_keys():
    t = i18n.Translator()
    sets = [set(json.loads((t.dir / f"{c}.json").read_text(encoding="utf-8"))) for c in t.available()]
    assert all(s == sets[0] for s in sets)


def test_number_format():
    assert i18n.Translator("en-US").number(1234.5, 1) == "1,234.5"
    assert i18n.Translator("uk-UA").number(1234.5, 1) == "1\u00a0234,5"
