"""Профілі: версійований JSON зі списком id твіків із білого списку. Жодного виконуваного коду."""
import json
import re
from dataclasses import dataclass

from .db import Database, now
from .tweaks import BY_ID

SCHEMA = 1
MAX_BYTES = 64 * 1024
_NAME = re.compile(r"^[^\x00-\x1f]{1,60}$")


class ProfileError(ValueError):
    pass


@dataclass(frozen=True)
class Profile:
    name: str
    tweaks: tuple[str, ...]


BUILTIN = {
    "Balanced": Profile("Balanced", ("appearance.dark_theme", "privacy.ads", "gaming.game_mode")),
    "Gaming": Profile("Gaming", ("appearance.no_transparency", "privacy.ads", "gaming.game_mode")),
    "Office": Profile("Office", ("appearance.dark_theme", "privacy.ads", "taskbar.search_icon")),
    "Workstation": Profile("Workstation", ("appearance.dark_theme", "desktop.this_pc_icon", "privacy.ads")),
    "Laptop": Profile("Laptop", ("appearance.no_transparency", "privacy.ads")),
    "Maximum Stability": Profile("Maximum Stability", ()),
}


def parse(text: str) -> Profile:
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ProfileError("Файл профілю завеликий")
    try:
        obj = json.loads(text)
    except ValueError as e:
        raise ProfileError("Некоректний JSON") from e
    if not isinstance(obj, dict) or set(obj) != {"schema", "name", "tweaks"}:
        raise ProfileError("Профіль має містити лише поля schema, name, tweaks")
    if obj["schema"] != SCHEMA:
        raise ProfileError(f"Непідтримувана версія схеми: {obj['schema']!r}")
    if not isinstance(obj["name"], str) or not _NAME.match(obj["name"]):
        raise ProfileError("Некоректна назва профілю")
    ids = obj["tweaks"]
    if not isinstance(ids, list) or len(ids) > 200 or not all(isinstance(i, str) for i in ids):
        raise ProfileError("Поле tweaks має бути списком рядків")
    unknown = [i for i in ids if i not in BY_ID]
    if unknown:
        raise ProfileError(f"Невідомі твіки (поза білим списком): {unknown[:5]}")
    return Profile(obj["name"], tuple(dict.fromkeys(ids)))


def export(profile: Profile) -> str:
    return json.dumps({"schema": SCHEMA, "name": profile.name, "tweaks": list(profile.tweaks)}, ensure_ascii=False, indent=2)


def compare(a: Profile, b: Profile) -> dict[str, list[str]]:
    sa, sb = set(a.tweaks), set(b.tweaks)
    return {"only_a": sorted(sa - sb), "only_b": sorted(sb - sa), "common": sorted(sa & sb)}


def save(db: Database, profile: Profile) -> None:
    db.conn.execute("INSERT INTO optimization_profiles(name,schema,data) VALUES (?,?,?) ON CONFLICT(name) DO UPDATE SET data=excluded.data",
                    (profile.name, SCHEMA, export(profile)))


def load_all(db: Database) -> dict[str, Profile]:
    out = dict(BUILTIN)
    for row in db.conn.execute("SELECT data FROM optimization_profiles"):
        try:
            p = parse(row["data"])
            out[p.name] = p
        except ProfileError:
            continue
    return out


def apply_profile(manager, profile: Profile) -> dict[str, str]:  # noqa: ANN001
    """Застосовує твіки профілю; кожен у власній транзакції. Повертає {tweak_id: op_id або текст помилки}."""
    results: dict[str, str] = {}
    for tid in profile.tweaks:
        try:
            results[tid] = manager.apply(BY_ID[tid], module=f"profile:{profile.name}")
        except Exception as e:  # noqa: BLE001
            results[tid] = f"ПОМИЛКА: {e}"
    return results


__all__ = ["BUILTIN", "Profile", "ProfileError", "apply_profile", "compare", "export", "load_all", "now", "parse", "save"]
