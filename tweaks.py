"""Декларативний каталог твіків. Лише записи реєстру з білого списку; жодного довільного коду."""
from dataclasses import dataclass

CV = r"Software\Microsoft\Windows\CurrentVersion"


@dataclass(frozen=True)
class RegOp:
    hive: str
    path: str
    name: str
    kind: str
    data: int | str


@dataclass(frozen=True)
class Tweak:
    id: str
    title: str
    description: str
    category: str
    risk: str  # safe | moderate
    admin: bool
    min_build: int
    ops: tuple[RegOp, ...]


def _dw(path: str, name: str, value: int, hive: str = "HKCU") -> RegOp:
    return RegOp(hive, path, name, "DWORD", value)


_CDM = CV + r"\ContentDeliveryManager"
CATALOG: tuple[Tweak, ...] = (
    Tweak("appearance.dark_theme", "Темна тема Windows", "Вмикає темну тему для системи й застосунків.", "appearance", "safe", False, 0,
          (_dw(CV + r"\Themes\Personalize", "AppsUseLightTheme", 0), _dw(CV + r"\Themes\Personalize", "SystemUsesLightTheme", 0))),
    Tweak("appearance.no_transparency", "Вимкнути ефекти прозорості", "Прибирає прозорість вікон і меню; трохи знижує навантаження на GPU.", "appearance", "safe", False, 0,
          (_dw(CV + r"\Themes\Personalize", "EnableTransparency", 0),)),
    Tweak("desktop.this_pc_icon", "Значок «Цей ПК» на робочому столі", "Показує значок «Цей ПК».", "appearance", "safe", False, 0,
          (_dw(CV + r"\Explorer\HideDesktopIcons\NewStartPanel", "{20D04FE0-3AEA-1069-A2D8-08002B30309D}", 0),)),
    Tweak("taskbar.align_left", "Панель завдань ліворуч (Windows 11)", "Вирівнює значки панелі завдань ліворуч.", "appearance", "safe", False, 22000,
          (_dw(CV + r"\Explorer\Advanced", "TaskbarAl", 0),)),
    Tweak("taskbar.hide_task_view", "Приховати кнопку «Перегляд завдань»", "Прибирає кнопку Task View.", "appearance", "safe", False, 0,
          (_dw(CV + r"\Explorer\Advanced", "ShowTaskViewButton", 0),)),
    Tweak("taskbar.search_icon", "Пошук значком", "Показує пошук компактним значком.", "appearance", "safe", False, 0,
          (_dw(CV + r"\Search", "SearchboxTaskbarMode", 1),)),
    Tweak("privacy.ads", "Вимкнути рекламу й поради Windows", "Вимикає рекламний ідентифікатор і пропозиції Windows для поточного користувача.", "privacy", "safe", False, 0,
          (_dw(CV + r"\AdvertisingInfo", "Enabled", 0), _dw(_CDM, "SilentInstalledAppsEnabled", 0), _dw(_CDM, "SystemPaneSuggestionsEnabled", 0),
           _dw(_CDM, "SubscribedContent-338388Enabled", 0), _dw(_CDM, "SubscribedContent-338389Enabled", 0))),
    Tweak("gaming.game_mode", "Ігровий режим Windows", "Вмикає автоматичний Game Mode.", "gaming", "safe", False, 0,
          (_dw(r"Software\Microsoft\GameBar", "AutoGameModeEnabled", 1),)),
)
BY_ID = {t.id: t for t in CATALOG}
