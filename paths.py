"""Визначення каталогу даних. Portable-режим: прапорець --portable, файл portable.flag поруч із програмою або NEXUS_PORTABLE=1."""
import os
import sys
from pathlib import Path


def app_dir() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).resolve().parent.parent


def is_portable(argv: list[str] | None = None) -> bool:
    argv = sys.argv if argv is None else argv
    return "--portable" in argv or os.environ.get("NEXUS_PORTABLE") == "1" or (app_dir() / "portable.flag").exists()


def data_dir(argv: list[str] | None = None) -> Path:
    """Пріоритет: NEXUS_DATA_DIR, portable (папка data поруч), ProgramData (Windows), домашня папка."""
    override = os.environ.get("NEXUS_DATA_DIR")
    if override:
        base = Path(override)
    elif is_portable(argv):
        base = app_dir() / "data"
    elif os.name == "nt":
        base = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "NEXUS"
    else:
        base = Path.home() / ".nexus"
    base.mkdir(parents=True, exist_ok=True)
    return base


def safe_join(root: Path, *parts: str) -> Path:
    """Захист від path traversal: результат завжди всередині root."""
    target = root.joinpath(*parts).resolve()
    if root.resolve() not in (target, *target.parents):
        raise ValueError(f"Шлях виходить за межі каталогу: {target}")
    return target
