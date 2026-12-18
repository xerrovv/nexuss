"""Переклади з JSON-файлів. Ланцюжок запасних варіантів: обрана мова, потім en-US, потім сам ключ."""
import json
from pathlib import Path

LOCALES_DIR = Path(__file__).parent / "locales"
FALLBACK = "en-US"
DEFAULT = "uk-UA"


class Translator:
    def __init__(self, language: str = DEFAULT, locales_dir: Path = LOCALES_DIR):
        self.dir = locales_dir
        self.language = language
        self.tables = {code: self._read(code) for code in {language, FALLBACK}}

    def _read(self, code: str) -> dict[str, str]:
        try:
            data = json.loads((self.dir / f"{code}.json").read_text(encoding="utf-8"))
            return {k: v for k, v in data.items() if isinstance(k, str) and isinstance(v, str)}
        except (OSError, ValueError):
            return {}

    def available(self) -> list[str]:
        return sorted(p.stem for p in self.dir.glob("*.json"))

    def t(self, key: str, **kwargs: object) -> str:
        for code in (self.language, FALLBACK):
            text = self.tables.get(code, {}).get(key)
            if text is not None:
                try:
                    return text.format(**kwargs)
                except (KeyError, IndexError):
                    return text
        return key

    def number(self, value: float, digits: int = 0) -> str:
        """Локалізоване число: en-US 1,234.5; uk-UA і pl-PL 1 234,5."""
        text = f"{value:,.{digits}f}"
        if self.language == "en-US":
            return text
        return text.replace(",", "\u00a0").replace(".", ",")
