"""CompX: каталог послуг, контакти, ліцензія Windows. Дані з офіційного сайту, кеш на диску."""
import json, logging, os, re, time, urllib.parse, urllib.request
from pathlib import Path
from PySide6.QtCore import QThread, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import *

log = logging.getLogger("nexus")
BASE = "https://compx.ua"
CACHE = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "NEXUS" / "cache" / "compx.json"
CHECKED = "2026-12-18"
GENERIC = "/posluhy-compx/"
LICENSE_URL = BASE + "/microsoft-windows-11-professional-64bit-ukrainian-1pk-dsp-oei-dvd-fqc-10557/"
LICENSE_PRICE = 10299
TERMS_NO = "Підтверджено на сторінці послуги."

# id, категорія, назва, ціна (грн), шлях, умови з картки, підтверджено на сайті
SERVICES = [
 ("win_os", "Windows і ПЗ", "Встановлення базової операційної системи (без ключа)", 599, "/posluga-vstanovlennja-bazovoji-operacijnoji-sistemi-bez-kljucha-2309901/", "Ліцензійний ключ не входить у вартість. Драйвери, програми, перенесення даних та додаткове налаштування можуть оплачуватися окремо.", True),
 ("drivers", "Windows і ПЗ", "Встановлення або оновлення драйверів", 499, "/posluga-vstanovlennja-abo-onovlennja-drajveriv-2396441/", "Доступність драйверів залежить від підтримки виробника. Оновлення BIOS і ремонт обладнання не входять у послугу.", True),
 ("win_setup", "Windows і ПЗ", "Налаштування Windows", 499, "/nalashtuvannja-dlja-pk-ta-noutbuka/", "", False),
 ("data500", "Windows і ПЗ", "Перенесення даних до 500 ГБ", 699, GENERIC, "", False),
 ("data1tb", "Windows і ПЗ", "Перенесення даних до 1 ТБ", 899, GENERIC, "", False),
 ("programs", "Windows і ПЗ", "Встановлення програм", 1399, GENERIC, "", False),
 ("program_cfg", "Windows і ПЗ", "Встановлення програми (конфігуратор)", 299, GENERIC, "Ціна взята з таблиці цін на сторінці послуг.", True),
 ("diag", "Ремонт", "Діагностика, перевірка / усунення несправності, проста", 599, "/posluga-diagnostika-perevirka-usunennja-nespravnosti-prosta-2258491/", "Вказано мінімальну вартість послуги. Повний час та кінцева вартість узгоджується у процесі надання послуги.", True),
 ("repair", "Ремонт", "Ремонт: охолодження, вузли, корпуси, залиття, BIOS, плати, відеокарти, зарядні станції", None, "/remont-pc/", "За FAQ сайту сервіс виконує діагностику, чистку охолодження, заміну вузлів і комплектуючих, ремонт корпусів, відновлення після залиття, прошивку BIOS і контролерів, ремонт плат, відеокарт і зарядних станцій, заміну термопасти й термопрокладок. Щоб уточнити можливість ремонту, напишіть або зателефонуйте.", True),
 ("service_base", "Обслуговування", "Технічне обслуговування: базовий ПК (чистка, заміна термопасти)", 1599, "/paket-poslug-kompleksna-chistka-bazovij-pk-povitrjane-oholodzhennja-prosti-zbirki-2698641/", "Продавець залишає за собою право змінювати перелік послуг без попереднього повідомлення.", True),
 ("paste", "Обслуговування", "Покращена термопаста", 299, GENERIC, "Ціна взята з таблиці цін на сторінці послуг.", True),
 ("bios_batt", "Обслуговування", "Заміна елемента живлення BIOS (батарейка плати)", 199, GENERIC, "Ціна взята з таблиці цін на сторінці послуг.", True),
 ("install_parts", "Обслуговування", "Встановлення комплектуючих у ПК (30 хвилин)", 599, "/ustanovka-komplektuushchikh-30-minut/", "Комплектуючі не входять у вартість. Робота понад 30 хвилин погоджується окремо.", True),
 ("rebuild", "Обслуговування", "Перезбірка ПК", 1399, "/posluga-perezbirka-pk-2299791/", "Комплектуючі не входять у вартість.", True),
 ("upgrade_pc", "Збірка й апгрейд", "Пакет «Апгрейд персонального комп’ютера»", 3099, "/paket-apgrejd-personalnogo-kompjutera-2563091/", "Комплектуючі не входять у вартість. Точний перелік робіт залежить від моделі та погодженої конфігурації.", True),
 ("upgrade_nb", "Збірка й апгрейд", "Пакет «Апгрейд ноутбука»", 2099, "/paket-apgrejd-noutbuka-2563101/", "Комплектуючі не входять у вартість. Точний перелік робіт залежить від моделі та погодженої конфігурації.", True),
 ("build_lite", "Збірка й апгрейд", "Збірка та тестування ПК Lite (конфігуратор)", 1699, "/kompleksna-posluga-zbirka-ta-testuvannja-pk-lite-konfigurator-2326921/", "Комплектуючі, ліцензійні ключі ОС та ПЗ не входять у вартість.", True),
 ("build_full", "Збірка й апгрейд", "Збірка та тестування ПК Full (конфігуратор)", 2099, "/kompleksna-posluga-zbirka-ta-testuvannja-pk-full-konfigurator-2326931/", "Комплектуючі, ліцензійні ключі ОС та ПЗ не входять у вартість.", True),
 ("pkg_base", "Збірка й апгрейд", "Пакет збірка та налаштування ПК «Базовий»", 1699, "/paket-nastroyki-bazovyy/", "Комплектуючі, ліцензійні ключі ОС та ПЗ не входять у вартість.", True),
 ("pkg_all", "Збірка й апгрейд", "Пакет збірка та налаштування ПК «All inclusive»", 2099, "/paket-all-inclusive/", "Комплектуючі, ліцензійні ключі ОС та ПЗ не входять у вартість.", True),
 ("warr1", "Гарантія та підтримка", "Розширення гарантії на +1 місяць", 199, "/rozshirennja-garantiji-na-1-misjac-1901511/", "Відсоткова послуга: 3% від вартості пристрою. Не покриваються негарантійні випадки.", True),
 ("warr6", "Гарантія та підтримка", "Розширення гарантії до 6 місяців", 299, GENERIC, "Ціна взята з таблиці цін на сторінці послуг.", True),
 ("warr9", "Гарантія та підтримка", "Розширення гарантії до 9 місяців", 399, "/rozshirennja-garantiji-do-9-misjaciv-2124041/", "Відсоткова послуга: 12% від вартості пристрою. Не покриваються негарантійні випадки.", True),
 ("warr12", "Гарантія та підтримка", "Розширення гарантії до 12 місяців", 499, "/dopolnitelnaya-garantiya-do-12-mes-12-bu-tovar/", "Відсоткова послуга: 14% від вартості пристрою. Не покриваються негарантійні випадки.", True),
 ("remote", "Гарантія та підтримка", "Віддалена технічна допомога", None, "/viddalena-tehnichna-dopomoga/", "За FAQ сайту віддалено вирішуються лише програмні проблеми (драйвери, застосунки, ОС, налаштування). Апаратні проблеми потребують сервісного центру.", True),
]
GENERAL = [("Оформлення замовлення", "+380501579323"), ("Оформлення замовлення", "+380639836378"), ("Оформлення замовлення", "+380677168102"), ("Trade-In", "+380633672994"), ("Технічні питання та гарантія", "+380672881848")]
STORES = [
 ("Київ", "пров. Херсонський, 1В", None), ("Львів", "вул. Газова, 26, офіс 102", None), ("Одеса", "вул. Італійська, 23", None),
 ("Харків", "просп. Науки, 23", None), ("Дніпро", "вул. Князя Володимира Великого, 15А", None), ("Чернівці", "просп. Незалежності, 52А", None),
 ("Івано-Франківськ", "вул. Бельведерська, 40", "+380973761410"), ("Черкаси", "вул. Смілянська, 40", None), ("Полтава", "вул. Соборності, 34", None),
]
HOURS = "Пн–Пт 10:00–20:00, Сб–Нд 11:00–18:00 (загальний графік із сайту)"
ACTIVATION_PS = r"""$p=Get-CimInstance SoftwareLicensingProduct -Filter "ApplicationID='55c92734-d682-4d71-983e-d6ec3f16059f' AND PartialProductKey IS NOT NULL" | Select-Object -First 1
$o=Get-CimInstance Win32_OperatingSystem
$s=@{0='Не ліцензовано';1='Активовано';2='Пільговий період';5='Потрібне повідомлення'}
"Редакція: $($o.Caption)"
if($p){"Продукт: $($p.Name)";"Статус: $($s[[int]$p.LicenseStatus])";"Тип ліцензії (канал): $($p.ProductKeyChannel)";"Опис: $($p.Description)";"Останні символи ключа: $($p.PartialProductKey)"}else{'Активного ліцензійного ключа не знайдено'}
"""
INFO = """Windows Home і Pro: Pro додає, зокрема, BitLocker, Hyper-V, віддалений робочий стіл (як хост), групові політики та приєднання до домену. Повні відмінності дивіться на сайті Microsoft.

OEM: ліцензія для встановлення на комп’ютер, зазвичай прив’язана до пристрою, на який її встановили вперше. Точні умови та обмеження дивіться в картці товару та ліцензійній угоді.

Що входить у товар: носій і ліцензія, описані в картці CompX. Склад комплектації завжди перевіряйте на сторінці товару.

Як перевірити активацію: кнопка нижче, або Параметри, Система, Активація. Тип ліцензії (канал) показує, чи це OEM, роздрібна чи корпоративна.

NEXUS не оформлює покупку: замовлення та оплата проходять на офіційному сайті CompX."""
PATTERNS = (r'itemprop="price"[^>]*content="([\d.]+)"', r'content="([\d.]+)"[^>]*itemprop="price"', r'property="product:price:amount"[^>]*content="([\d.]+)"', r'"price"\s*:\s*"?([\d.]+)')

def parse_price(html):
    for p in PATTERNS:
        m = re.search(p, html)
        if m:
            try: v = float(m.group(1))
            except ValueError: continue
            if 50 <= v <= 200000: return int(round(v))
    return None

def fmt(v):
    return f"{v:,}".replace(",", " ") + " грн"

def load_cache():
    try: return json.loads(CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError): return {"prices": {}}

def save_cache(c):
    try:
        CACHE.parent.mkdir(parents=True, exist_ok=True); CACHE.write_text(json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e: log.warning("Кеш CompX не збережено: %s", e)

def is_stale(stamp):
    try: return time.time() - time.mktime(time.strptime(stamp, "%Y-%m-%d %H:%M")) > 7 * 86400
    except ValueError: return True

class PriceUpdater(QThread):
    done = Signal(dict, list)
    def __init__(self, targets):
        super().__init__(); self.targets = targets
    def run(self):
        got, bad = {}, []
        for sid, url in self.targets:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "NEXUS-Service-Center (перевірка ціни)"})
                html = urllib.request.urlopen(req, timeout=12).read(2_000_000).decode("utf-8", "replace")
                price = parse_price(html)
                if price: got[sid] = {"price": price, "updated": time.strftime("%Y-%m-%d %H:%M")}
                else: bad.append(sid)
            except Exception as e:
                log.warning("Ціна %s не оновлена: %s", sid, e); bad.append(sid)
            time.sleep(1.0)
        self.done.emit(got, bad)

def open_url(url):
    QDesktopServices.openUrl(QUrl(url))

def btn(text, fn):
    b = QPushButton(text); b.clicked.connect(fn); b.setCursor(b.cursor()); return b

class CompXPage(QWidget):
    def __init__(self, run_code):
        super().__init__(); self.run_code = run_code; self.cache = load_cache(); self.updater = None
        v = QVBoxLayout(self); v.setContentsMargins(0, 0, 0, 0); tabs = QTabWidget(); v.addWidget(tabs)
        tabs.addTab(self.services_tab(), "Послуги CompX"); tabs.addTab(self.contacts_tab(), "Контакти"); tabs.addTab(self.license_tab(), "Windows 11 Pro")

    # ---- послуги
    def price_info(self, sid, default, verified):
        c = self.cache["prices"].get(sid)
        if c: return fmt(c["price"]), f"з сайту, {c['updated']}" + (" (застаріла)" if is_stale(c["updated"]) else "")
        if default is None: return "Перевірити на сайті", "ціну сайт не вказує як фіксовану"
        return fmt(default), (f"з сайту CompX, перевірено {CHECKED}" if verified else "зі ТЗ, на сайті не підтверджено")

    def services_tab(self):
        w = QWidget(); v = QVBoxLayout(w); row = QHBoxLayout()
        self.slist = QListWidget(); self.sdetail = QPlainTextEdit(); self.sdetail.setReadOnly(True)
        row.addWidget(self.slist, 3); row.addWidget(self.sdetail, 2); v.addLayout(row, 1)
        self.sstatus = QLabel(f"Каталог перевірено {CHECKED}. Натисніть «Оновити ціни» для свіжих даних."); self.sstatus.setWordWrap(True); v.addWidget(self.sstatus)
        r2 = QHBoxLayout(); r2.addWidget(btn("Перейти до CompX", self.open_service)); r2.addWidget(btn("Оновити ціни з сайту", self.update_prices)); r2.addWidget(btn("Усі послуги на сайті", lambda: open_url(BASE + GENERIC))); v.addLayout(r2)
        self.slist.currentRowChanged.connect(self.show_service); self.fill_services(); return w

    def fill_services(self):
        row = self.slist.currentRow(); self.slist.clear()
        for sid, cat, title, price, path, terms, ok in SERVICES:
            self.slist.addItem(f"{cat} · {title} — {self.price_info(sid, price, ok)[0]}")
        self.slist.setCurrentRow(max(row, 0))

    def show_service(self, row):
        if not 0 <= row < len(SERVICES): return
        sid, cat, title, price, path, terms, ok = SERVICES[row]; p, src = self.price_info(sid, price, ok)
        self.sdetail.setPlainText(f"{title}\n\nКатегорія: {cat}\nЦіна: {p}\nДжерело ціни: {src}\n\nУмови й що не входить:\n{terms or 'Дивіться картку послуги на сайті CompX.'}\n\nЩо входить: точний перелік робіт описано на сторінці послуги.\n\n{BASE + path}")

    def open_service(self):
        r = self.slist.currentRow()
        if r >= 0: open_url(BASE + SERVICES[r][4])

    def update_prices(self):
        targets = [(s[0], BASE + s[4]) for s in SERVICES if s[4] != GENERIC and s[3] is not None] + [("win11pro", LICENSE_URL)]
        self.sstatus.setText("Оновлюю ціни (по одному запиту на секунду)…"); self.updater = PriceUpdater(targets)
        self.updater.done.connect(self.prices_done); self.updater.start()

    def prices_done(self, got, bad):
        self.cache["prices"].update(got); save_cache(self.cache); self.fill_services(); self.refresh_license()
        self.sstatus.setText(f"Оновлено цін: {len(got)}. Не вдалося: {len(bad)} (для них показано збережену або «перевірити на сайті»).")

    # ---- контакти
    def contacts_tab(self):
        w = QWidget(); v = QVBoxLayout(w)
        lines = [f"{n}: {p}" for n, p in GENERAL] + ["Telegram-бот: https://telegram.me/CompX_bot", "Email: info@compx.ua (зі ТЗ, на сайті не перевірено)",
                 "Telegram гарантії: https://telegram.me/CompX_Warranty (зі ТЗ, не перевірено)", "", HOURS, "",
                 "Увага: номери відділу продажів у ТЗ відрізняються від опублікованих на сайті станом на " + CHECKED + ". Використано номери з сайту."]
        t = QPlainTextEdit("\n".join(lines)); t.setReadOnly(True); v.addWidget(t, 1)
        r = QHBoxLayout(); self.gcombo = QComboBox(); self.gcombo.addItems([f"{n}: {p}" for n, p in GENERAL]); r.addWidget(self.gcombo, 1)
        r.addWidget(btn("Зателефонувати", lambda: open_url("tel:" + GENERAL[self.gcombo.currentIndex()][1]))); r.addWidget(btn("Trade-In на сайті", lambda: open_url(BASE + "/trade-in/"))); v.addLayout(r)
        r2 = QHBoxLayout(); self.city = QComboBox(); self.city.addItems([s[0] for s in STORES]); self.city.currentIndexChanged.connect(self.show_store); r2.addWidget(self.city, 1)
        for text, fn in (("Телефон", self.call_store), ("Маршрут", lambda: open_url("https://www.google.com/maps/dir/?api=1&destination=" + self.addr_q())), ("На карті", lambda: open_url("https://www.google.com/maps/search/?api=1&query=" + self.addr_q())), ("Сайт", lambda: open_url(BASE + "/magaziny/"))): r2.addWidget(btn(text, fn))
        v.addLayout(r2); self.store = QLabel(); self.store.setWordWrap(True); v.addWidget(self.store); self.show_store(0); return w

    def addr_q(self):
        s = STORES[self.city.currentIndex()]; return urllib.parse.quote(f"{s[0]}, {s[1]}, Україна")

    def show_store(self, i):
        c, a, ph = STORES[max(i, 0)]
        self.store.setText(f"CompX {c}: {a}\nТелефон: {ph + ' (зі ТЗ, на сайті не підтверджено)' if ph else 'локальний номер не перевірено, див. сторінку контактів'}\nГрафік: {HOURS}")

    def call_store(self):
        ph = STORES[self.city.currentIndex()][2]
        open_url("tel:" + ph) if ph else open_url(BASE + "/magaziny/")

    # ---- ліцензія
    def license_tab(self):
        w = QWidget(); v = QVBoxLayout(w); self.lic = QLabel(); self.lic.setWordWrap(True); v.addWidget(self.lic)
        t = QPlainTextEdit(INFO); t.setReadOnly(True); v.addWidget(t, 1)
        self.licout = QPlainTextEdit(); self.licout.setReadOnly(True); self.licout.setPlaceholderText("Тут з’явиться результат перевірки активації"); self.licout.setMaximumHeight(130); v.addWidget(self.licout)
        r = QHBoxLayout(); r.addWidget(btn("Купити ліцензію (сайт CompX)", lambda: open_url(LICENSE_URL))); r.addWidget(btn("Перевірити мою активацію", self.check_activation)); v.addLayout(r)
        self.refresh_license(); return w

    def refresh_license(self):
        c = self.cache["prices"].get("win11pro")
        price, src = (fmt(c["price"]), f"з сайту, {c['updated']}" + (" (застаріла)" if is_stale(c["updated"]) else "")) if c else (fmt(LICENSE_PRICE), "зі ТЗ, мною не перевірено; натисніть «Оновити ціни»")
        self.lic.setText(f"Microsoft Windows 11 Professional 64-bit, українська, OEM, DVD\nЦіна: {price} ({src})\nГарантія: дивіться в картці товару на сайті.")

    def check_activation(self):
        self.licout.setPlainText("Перевіряю…"); self.run_code(ACTIVATION_PS, lambda t: self.licout.setPlainText(t or "Результату немає"))
