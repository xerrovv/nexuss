"""Транзакції операцій: стан до зміни, зміна, перевірка результату, відкат. Відкат обіцяється лише за захопленого початкового стану."""
import json
import uuid
from dataclasses import asdict
from typing import Any

from .db import Database, now
from .registry import SUPPORTED_KINDS, Backend, RegValue, UnsupportedValue
from .tweaks import Tweak

PROCEDURE = "registry_restore_v1"


class OperationError(Exception):
    pass


class OperationManager:
    def __init__(self, db: Database, backend: Backend, build: int | None = None):
        self.db, self.backend, self.build = db, backend, build

    def compatible(self, tweak: Tweak) -> bool:
        return not tweak.min_build or self.build is None or self.build >= tweak.min_build

    def _set_status(self, op_id: str, status: str) -> None:
        self.db.conn.execute("UPDATE operations_history SET status=? WHERE id=?", (status, op_id))

    def apply(self, tweak: Tweak, module: str = "optimization") -> str:
        if not self.compatible(tweak):
            raise OperationError(f"{tweak.title}: недоступно на збірці {self.build} (потрібна {tweak.min_build}+)")
        old = []
        for op in tweak.ops:  # спершу фіксуємо весь початковий стан; нічого ще не змінено
            try:
                cur = self.backend.read(op.hive, op.path, op.name)
            except UnsupportedValue as e:
                raise OperationError(f"Не можу гарантувати відкат: {e}") from e
            if cur.exists and cur.kind not in SUPPORTED_KINDS:
                raise OperationError(f"Не можу гарантувати відкат: тип {cur.kind}")
            old.append({**asdict(op), "old": asdict(cur)})
        op_id = uuid.uuid4().hex
        self.db.conn.execute(
            "INSERT INTO operations_history(id,created,module,title,target,old_value,new_value,restore_procedure,status) VALUES (?,?,?,?,?,?,?,?,?)",
            (op_id, now(), module, tweak.title, tweak.id, json.dumps(old), json.dumps([asdict(o) for o in tweak.ops]), PROCEDURE, "pending"))
        try:
            for op in tweak.ops:
                self.backend.write(op.hive, op.path, op.name, op.kind, op.data)
            for op in tweak.ops:
                got = self.backend.read(op.hive, op.path, op.name)
                if not (got.exists and got.data == op.data):
                    raise OperationError(f"Перевірка не пройдена: {op.name}")
        except Exception:
            self._restore(old)
            self._set_status(op_id, "failed")
            raise
        self._set_status(op_id, "applied")
        return op_id

    def _restore(self, old: list[dict[str, Any]]) -> None:
        for item in old:
            prev = RegValue(**item["old"])
            if prev.exists:
                self.backend.write(item["hive"], item["path"], item["name"], prev.kind or "DWORD", prev.data)
            else:
                self.backend.delete(item["hive"], item["path"], item["name"])

    def rollback(self, op_id: str) -> None:
        row = self.db.conn.execute("SELECT status, old_value, restore_procedure FROM operations_history WHERE id=?", (op_id,)).fetchone()
        if row is None:
            raise OperationError("Операцію не знайдено")
        if row["status"] != "applied":
            raise OperationError(f"Відкат неможливий для статусу «{row['status']}»")
        if row["restore_procedure"] != PROCEDURE or not row["old_value"]:
            self._set_status(op_id, "rollback_unavailable")
            raise OperationError("Початковий стан не було збережено, відкат неможливий")
        old = json.loads(row["old_value"])
        self._restore(old)
        for item in old:
            got, prev = self.backend.read(item["hive"], item["path"], item["name"]), RegValue(**item["old"])
            if got.exists != prev.exists or (prev.exists and got.data != prev.data):
                raise OperationError(f"Відновлення не підтверджено: {item['name']}")
        self._set_status(op_id, "rolled_back")

    def last_applied(self, tweak_id: str) -> str | None:
        row = self.db.conn.execute("SELECT id FROM operations_history WHERE target=? AND status='applied' ORDER BY created DESC, rowid DESC LIMIT 1", (tweak_id,)).fetchone()
        return row["id"] if row else None

    def state(self, tweak: Tweak) -> str:
        """applied / not_applied / incompatible: за поточними значеннями реєстру."""
        if not self.compatible(tweak):
            return "incompatible"
        try:
            ok = all((v := self.backend.read(o.hive, o.path, o.name)).exists and v.data == o.data for o in tweak.ops)
        except UnsupportedValue:
            return "not_applied"
        return "applied" if ok else "not_applied"

    def history(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.db.conn.execute("SELECT id,created,module,title,target,status FROM operations_history ORDER BY created DESC, rowid DESC LIMIT ?", (limit,))
        return [dict(r) for r in rows]
