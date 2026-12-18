"""SQLite: версії схеми через PRAGMA user_version, міграції, транзакції, резервна копія, відновлення після пошкодження."""
import sqlite3
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

MIGRATIONS: list[str] = [
    """
    CREATE TABLE application_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE system_snapshots (id INTEGER PRIMARY KEY, created TEXT NOT NULL, data TEXT NOT NULL);
    CREATE TABLE optimization_profiles (id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL, schema INTEGER NOT NULL, data TEXT NOT NULL);
    CREATE TABLE operations_history (
        id TEXT PRIMARY KEY, created TEXT NOT NULL, module TEXT NOT NULL, title TEXT NOT NULL,
        target TEXT NOT NULL, old_value TEXT, new_value TEXT, restore_procedure TEXT,
        status TEXT NOT NULL CHECK (status IN ('pending','applied','failed','rolled_back','rollback_unavailable')));
    CREATE TABLE backups (id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL, path TEXT NOT NULL, sha256 TEXT);
    CREATE TABLE scan_results (id INTEGER PRIMARY KEY, created TEXT NOT NULL, kind TEXT NOT NULL, data TEXT NOT NULL);
    CREATE TABLE driver_inventory (id INTEGER PRIMARY KEY, scanned TEXT NOT NULL, device_id TEXT NOT NULL, name TEXT, version TEXT, date TEXT, vendor TEXT);
    CREATE TABLE software_inventory (id INTEGER PRIMARY KEY, scanned TEXT NOT NULL, name TEXT NOT NULL, version TEXT, publisher TEXT);
    CREATE TABLE benchmark_results (id INTEGER PRIMARY KEY, created TEXT NOT NULL, name TEXT NOT NULL, hardware TEXT NOT NULL, result TEXT NOT NULL, notes TEXT);
    CREATE TABLE notifications (id INTEGER PRIMARY KEY, created TEXT NOT NULL, level TEXT NOT NULL, message TEXT NOT NULL, read INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE cloud_cache (key TEXT PRIMARY KEY, fetched TEXT NOT NULL, expires TEXT NOT NULL, payload TEXT NOT NULL);
    CREATE INDEX idx_ops_created ON operations_history(created);
    """,
]


def now() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


class Database:
    def __init__(self, path: Path):
        self.path = path
        self.recovered_from: Path | None = None
        self.conn = self._open()

    def _open(self) -> sqlite3.Connection:
        try:
            conn = self._connect()
            if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise sqlite3.DatabaseError("integrity_check не пройдено")
            self.migrate(conn)
            return conn
        except sqlite3.DatabaseError:
            return self._recover()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _recover(self) -> sqlite3.Connection:
        """Пошкоджену БД переносимо вбік (дані не знищуються) і створюємо нову."""
        try:
            self.conn.close()  # type: ignore[attr-defined]
        except AttributeError:
            pass
        self.recovered_from = self.path.with_suffix(f".corrupt-{int(time.time())}")
        for suffix in ("", "-wal", "-shm"):
            src = Path(str(self.path) + suffix)
            if src.exists():
                src.replace(Path(str(self.recovered_from) + suffix))
        conn = self._connect()
        self.migrate(conn)
        return conn

    @staticmethod
    def migrate(conn: sqlite3.Connection) -> None:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise sqlite3.DatabaseError(f"БД створена новішою версією NEXUS (схема {version})")
        for number in range(version, len(MIGRATIONS)):
            conn.execute("BEGIN")
            try:
                for statement in MIGRATIONS[number].split(";"):
                    if statement.strip():
                        conn.execute(statement)
                conn.execute(f"PRAGMA user_version={number + 1}")
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise

    @property
    def schema_version(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        self.conn.execute("BEGIN")
        try:
            yield self.conn
            self.conn.execute("COMMIT")
        except Exception:
            self.conn.execute("ROLLBACK")
            raise

    def backup(self, target: Path) -> Path:
        dest = sqlite3.connect(target)
        try:
            self.conn.backup(dest)
        finally:
            dest.close()
        return target

    def close(self) -> None:
        self.conn.close()
