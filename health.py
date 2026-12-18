"""Аналіз стану системи за правилами. Оцінка прозора: кожен бал має причину й свідчення.

Критерії оцінки (старт 100 балів):
  проблемні пристрої: −5 за кожен, максимум −20
  вільного місця на диску менше 10%: −15; менше 20%: −5 (береться найгірший розділ)
  Microsoft Defender вимкнено: −20; брандмауер вимкнено: −10
Невідоме значення (None) не штрафується і не вважається проблемою.
Додаткові рекомендації (kind=optional) на оцінку не впливають."""
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Recommendation:
    id: str
    kind: str  # problem | optional
    title: str
    description: str
    condition: str
    evidence: str
    risk: str  # low | medium | high
    solution: str
    admin: bool
    restorable: bool


def _worst_volume(snap: dict[str, Any]) -> tuple[str, float] | None:
    ratios = [(v["letter"], v["free"] / v["size"]) for v in snap.get("volumes", []) if v.get("size") and v.get("free") is not None]
    return min(ratios, key=lambda x: x[1]) if ratios else None


def analyze(snap: dict[str, Any]) -> list[Recommendation]:
    recs: list[Recommendation] = []
    bad = snap.get("problem_devices", [])
    if bad:
        evidence = "; ".join(f"{d.get('name') or 'Невідомий пристрій'} (код {d.get('code')})" for d in bad[:5])
        recs.append(Recommendation("devices.problem", "problem", "Пристрої з помилками", "Диспетчер пристроїв повідомляє про помилки.", f"Пристроїв із помилкою: {len(bad)}",
                                   evidence, "medium", "Оновіть або перевстановіть драйвер пристрою.", True, False))
    worst = _worst_volume(snap)
    if worst and worst[1] < 0.20:
        low = worst[1] < 0.10
        recs.append(Recommendation("disk.low", "problem" if low else "optional", "Мало вільного місця", "Нестача місця уповільнює оновлення й роботу системи.",
                                   f"Вільно менше {'10' if low else '20'}% на диску {worst[0]}:", f"Вільно {worst[1] * 100:.0f}%", "medium" if low else "low",
                                   "Очистіть тимчасові файли або перенесіть дані.", False, False))
    if snap.get("defender") is False:
        recs.append(Recommendation("security.defender", "problem", "Microsoft Defender вимкнено", "Захист у реальному часі не працює.", "AntivirusEnabled = False", "Get-MpComputerStatus",
                                   "high", "Увімкніть захист або переконайтеся, що працює інший антивірус.", True, False))
    if snap.get("firewall") is False:
        recs.append(Recommendation("security.firewall", "problem", "Брандмауер вимкнено", "Принаймні один мережевий профіль без брандмауера.", "Профіль брандмауера вимкнено", "Get-NetFirewallProfile",
                                   "high", "Увімкніть брандмауер Windows.", True, False))
    if (snap.get("startup_count") or 0) >= 15:
        recs.append(Recommendation("startup.many", "optional", "Багато програм в автозапуску", "Це може сповільнювати запуск.", "15 і більше записів", f"Записів: {snap['startup_count']}",
                                   "low", "Перегляньте автозапуск у Диспетчері завдань.", False, True))
    if (snap.get("uptime_days") or 0) >= 14:
        recs.append(Recommendation("boot.uptime", "optional", "Давно не було перезавантаження", "Деякі оновлення застосовуються лише після перезавантаження.", "Аптайм 14 днів і більше",
                                   f"{snap['uptime_days']:.0f} днів", "low", "Перезавантажте комп'ютер у зручний час.", False, False))
    if snap.get("windows_name") == "Windows 10":
        recs.append(Recommendation("os.win10", "optional", "Windows 10", "Перевірте актуальний статус підтримки й оновлень безпеки на сайті Microsoft.", "Збірка нижче 22000",
                                   f"Збірка {snap['os'].get('build')}", "low", "Перевірте підтримку або ESU.", False, False))
    if snap.get("secure_boot") is False:
        recs.append(Recommendation("hardware.secure_boot", "optional", "Secure Boot вимкнено", "Деякі ігри й Windows 11 вимагають Secure Boot.", "Confirm-SecureBootUEFI = False", "Secure Boot вимкнено",
                                   "low", "Увімкніть Secure Boot у BIOS, якщо плата підтримує UEFI.", False, False))
    return recs


def score(snap: dict[str, Any]) -> tuple[int, list[tuple[str, int]]]:
    parts: list[tuple[str, int]] = []
    bad = len(snap.get("problem_devices", []))
    if bad:
        parts.append((f"Пристроїв із помилками: {bad}", min(20, 5 * bad)))
    worst = _worst_volume(snap)
    if worst and worst[1] < 0.10:
        parts.append((f"Диск {worst[0]}: вільно менше 10%", 15))
    elif worst and worst[1] < 0.20:
        parts.append((f"Диск {worst[0]}: вільно менше 20%", 5))
    if snap.get("defender") is False:
        parts.append(("Defender вимкнено", 20))
    if snap.get("firewall") is False:
        parts.append(("Брандмауер вимкнено", 10))
    return max(0, 100 - sum(p for _, p in parts)), parts


def label(value: int) -> str:
    return "Добре" if value >= 90 else "Потребує уваги" if value >= 70 else "Є проблеми"
