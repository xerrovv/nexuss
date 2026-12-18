"""Доступ до реєстру через абстракцію: WinRegistry (winreg) для програми, MemoryRegistry для тестів."""
from dataclasses import dataclass
from typing import Any, Protocol

SUPPORTED_KINDS = ("DWORD", "SZ")


class UnsupportedValue(Exception):
    """Значення має тип, який NEXUS не вміє безпечно зберегти й відновити."""


@dataclass(frozen=True)
class RegValue:
    exists: bool
    kind: str | None = None
    data: Any = None


class Backend(Protocol):
    def read(self, hive: str, path: str, name: str) -> RegValue: ...
    def write(self, hive: str, path: str, name: str, kind: str, data: Any) -> None: ...
    def delete(self, hive: str, path: str, name: str) -> None: ...


class MemoryRegistry:
    def __init__(self) -> None:
        self.store: dict[tuple[str, str, str], tuple[str, Any]] = {}

    def read(self, hive: str, path: str, name: str) -> RegValue:
        item = self.store.get((hive, path, name))
        return RegValue(True, *item) if item else RegValue(False)

    def write(self, hive: str, path: str, name: str, kind: str, data: Any) -> None:
        self.store[(hive, path, name)] = (kind, data)

    def delete(self, hive: str, path: str, name: str) -> None:
        self.store.pop((hive, path, name), None)


class WinRegistry:
    def __init__(self) -> None:
        import winreg  # лише Windows
        self.w = winreg
        self.hives = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}
        self.kinds = {winreg.REG_DWORD: "DWORD", winreg.REG_SZ: "SZ"}

    def read(self, hive: str, path: str, name: str) -> RegValue:
        try:
            with self.w.OpenKey(self.hives[hive], path) as key:
                data, kind = self.w.QueryValueEx(key, name)
        except FileNotFoundError:
            return RegValue(False)
        if kind not in self.kinds:
            raise UnsupportedValue(f"{hive}\\{path}\\{name}: тип {kind}")
        return RegValue(True, self.kinds[kind], data)

    def write(self, hive: str, path: str, name: str, kind: str, data: Any) -> None:
        with self.w.CreateKeyEx(self.hives[hive], path, 0, self.w.KEY_SET_VALUE) as key:
            self.w.SetValueEx(key, name, 0, self.w.REG_DWORD if kind == "DWORD" else self.w.REG_SZ, data)

    def delete(self, hive: str, path: str, name: str) -> None:
        try:
            with self.w.OpenKey(self.hives[hive], path, 0, self.w.KEY_SET_VALUE) as key:
                self.w.DeleteValue(key, name)
        except FileNotFoundError:
            pass
