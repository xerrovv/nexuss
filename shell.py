"""Запуск PowerShell без shell=True: список аргументів, UTF-8, тайм-аут."""
import base64
import subprocess

PREFIX = "$ProgressPreference='SilentlyContinue';[Console]::OutputEncoding=[Text.Encoding]::UTF8\n$ErrorActionPreference='Stop'\n"


def powershell_command(code: str) -> list[str]:
    encoded = base64.b64encode((PREFIX + code).encode("utf-16le")).decode()
    return ["powershell", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def run_powershell(code: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(powershell_command(code), capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
