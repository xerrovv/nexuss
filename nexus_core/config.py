"""Налаштування у JSON: значення за замовчуванням, валідація, атомарний запис, відновлення після пошкодження."""
import json
import os
import time
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "schema": 1,
    "language": "uk-UA",
    "theme": "Nexus Blue",
    "log_level": "INFO",
    "hardware_refresh_seconds": 2,
    "auto_update_check": False,
    "cloud_sync": False,
    "start_with_windows": False,
    "minimize_to_tray": False,
    "notifications": True,
}
ALLOWED = {
    "language": {"uk-UA", "en-US", "pl-PL"},
    "log_level": {"DEBUG", "INFO", "WARNING", "ERROR"},
}


def validate(raw: dict[str, Any]) -> dict[str, Any]:
    """Повертає лише відомі ключі з правильним типом; некоректні значення замінюються типовими."""
    out = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        if key not in raw:
            continue
        value = raw[key]
        if type(value) is not type(default):
            continue
        if key in ALLOWED and value not in ALLOWED[key]:
            continue
        if key == "hardware_refresh_seconds" and not 1 <= value <= 60:
            continue
        out[key] = value
    return out


class Settings:
    def __init__(self, path: Path):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("корінь має бути об'єктом")
            return validate(raw)
        except FileNotFoundError:
            return dict(DEFAULTS)
        except (OSError, ValueError):
            try:  # зберігаємо пошкоджений файл і стартуємо з типових налаштувань
                self.path.replace(self.path.with_suffix(f".bad-{int(time.time())}"))
            except OSError:
                pass
            return dict(DEFAULTS)

    def get(self, key: str) -> Any:
        return self.data[key]

    def set(self, key: str, value: Any) -> None:
        if key not in DEFAULTS:
            raise KeyError(key)
        candidate = validate({**self.data, key: value})
        if candidate[key] != value:
            raise ValueError(f"Недопустиме значення для {key}: {value!r}")
        self.data = candidate
        self.save()

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(tmp, self.path)
