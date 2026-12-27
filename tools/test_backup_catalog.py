"""Вместе с базой копия хранит каталог товаров: catalog.json, архив убранных и
снимки позиций, загруженные из STAR.

Каталог правится из STAR прямо на диске сервера (catalog_edit.py), а почасовая
копия до 27 дек 2026 хранила только базу: пропал бы диск — пропали бы новые
позиции, их цены и фото. Здесь tools/backup.py и tools/b2_upload.py работают
целиком, теми же командами, что у юнитов и в инструкции. База — в памяти, папки —
временные, хранилище B2 — своё, в памяти; openssl и tar — настоящие, их команды
берутся из deploy/RUNBOOK-DB.md. Ни в сеть, ни в боевую базу тест не ходит.

  А. Копия: каталог и архив байт в байт и до первой коллекции, база — как была.
  Б. Каталог меняют в эту самую секунду: позиция не выпадает, файл не обрывок.
  В. Каталог пропал или битый: база скопирована, сбой виден.
  Г. Снимки: только из STAR и только новые; заменённый в зеркале остаётся.
  Д. Вернуть каталог: посмотреть, достать в папку, положить на место.
  Е. Прежние копии читаются, а новые читает и прежний код, и ежемесячная проверка.
  Ж. B2: копия с каталогом, архив снимков и когда он уходит снова, сбой, список.
  З. Соединение с B2: рукопожатие зависло — ещё раз; сам запрос уходит один раз.
  И. Сервер потерян целиком: по инструкции, из одного B2.
  К. Настоящий catalog_edit: имена файлов и порядок записи — те, на что надеется копия.
  Л. Чуткость: каждую порчу ловит провал пункта.

    python3 tools/test_backup_catalog.py          (--без-порч — только сценарии)
"""
import asyncio, base64, contextlib, copy, gzip, hashlib, io, json, os, re, shutil, socket, ssl
import subprocess, sys, tempfile, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime as _Дата, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
if os.environ.get("BACKUP_PATCH"):                              # прогон испорченной копии (Л)
    sys.path.insert(0, os.environ["BACKUP_PATCH"])
ОКРУЖЕНИЕ = {"MONGO_URI": "mongodb://stand/ambar", "MONGO_URI_STANDBY": "mongodb://zapas/ambar",
             "B2_KEY_ID": "stand", "B2_APP_KEY": "stand", "B2_RETENTION_DAYS": "30"}
os.environ.update(ОКРУЖЕНИЕ)

В_СЕТЬ = []
_connect = socket.socket.connect


def _только_сюда(self, addr):
    if isinstance(addr, tuple) and addr[0] not in ("127.0.0.1", "::1"):
        В_СЕТЬ.append(addr)
        raise OSError("тест в сеть не ходит")
    return _connect(self, addr)


socket.socket.connect = _только_сюда
import motor.motor_asyncio                                       # noqa: E402
from bson import Binary, ObjectId, json_util                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                 # noqa: E402
БАЗЫ = {}
motor.motor_asyncio.AsyncIOMotorClient = lambda uri="", **k: БАЗЫ.setdefault(uri, AsyncMongoMockClient())
import backup as B, b2_upload as X                               # noqa: E402

U, СВОЙ_OPEN = timezone.utc, X._open
ЧАСЫ = [_Дата(2026, 12, 27, 8, 0, tzinfo=U)]
ТИХО, FAIL, ПУНКТОВ = bool(os.environ.get("BACKUP_QUIET")), [], [0]
БОЕВАЯ, ЗАПАС = "mongodb://stand/ambar", "mongodb://zapas/ambar"
ИНСТРУКЦИЯ = (ROOT / "deploy" / "RUNBOOK-DB.md").read_text(encoding="utf-8")
КАТАЛОГ = json.loads((ROOT / "catalog.json").read_bytes())
ВСЕГО, НОВАЯ = len(КАТАЛОГ), f"p{max(int(p['id'][1:]) for p in КАТАЛОГ) + 1}"
JPG = lambda x: b"\xff\xd8\xff\xe0" + f"snimok-{x}-".encode() * 60


class Часы(_Дата):
    @classmethod
    def now(cls, tz=None):
        return ЧАСЫ[0].astimezone(tz) if tz else ЧАСЫ[0].replace(tzinfo=None)


B.datetime = X.datetime = Часы
B.time = X.time = SimpleNamespace(sleep=lambda s: None)


def eq(имя, дали, ждём):
    ПУНКТОВ[0] += 1
    ок = дали == ждём
    if not ок:
        FAIL.append(имя)
    if not ТИХО:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {str(дали)[:300]} ≠ {str(ждём)[:300]}"), flush=True)
    return ок


def есть(имя, вывод, *слова):
    """Все слова есть в выводе команды."""
    eq(имя, [w for w in слова if w not in вывод], [])


def шапка(s):
    if not ТИХО:
        print(s, flush=True)


def зов(модуль, *argv):
    """Команда целиком — как её запускает юнит или человек: (код выхода, вывод)."""
    было, sys.argv = sys.argv, [модуль.__file__, *map(str, argv)]
    вывод, код = io.StringIO(), 0
    try:
        with contextlib.redirect_stdout(вывод), contextlib.redirect_stderr(вывод):
            модуль.main()
    except SystemExit as e:
        if isinstance(e.code, str):
            вывод.write(e.code + "\n")
            код = 1
        else:
            код = e.code or 0
    except Exception as e:                                       # noqa: BLE001  у юнита это след в журнале и код 1
        вывод.write(f"{type(e).__name__}: {e}\n")
        код = 1
    finally:
        sys.argv = было
    return код, вывод.getvalue()


def имена(где):
    где = Path(где)
    return sorted(p.name for p in где.iterdir()) if где.is_dir() else []


def снимок_папки(где):
    где = Path(где)
    return {str(p.relative_to(где)): hashlib.sha1(p.read_bytes()).hexdigest()
            for p in sorted(где.rglob("*")) if p.is_file()}


ДОКИ = {
    "orders": [{"_id": ObjectId(b"%012d" % i), "sum": 100 + i, "note": "Черёмушки · «ёлка»", "at": _Дата(2026, 12, 1, 3, i, tzinfo=U)}
               for i in range(3)],
    "users": [{"_id": i, "name": f"Клиент {i}", "tags": ["a", None, 1.5]} for i in range(1203)],    # больше двух пачек по 500
    "zayavki": [{"_id": "Z1", "asked": {"p1": 2}}],
}
ПРОПУСК = {"qr_locks": [{"_id": "x"}],
           "expense_photos": [{"_id": "e1", "img": Binary(JPG("chek"))}], "writeoff_photos": []}


class Стенд:
    """Сервер во временной папке: рабочий каталог, products/, копии — и база в памяти."""

    def __init__(self, каталог=None, архив=None, снимки=(), база=True):
        self.дом = Path(tempfile.mkdtemp(prefix="backup-test-"))
        self.src, self.tmp = self.дом / "ambar", self.дом / "tmp"
        self.прод, self.копии = self.src / "products", self.src / "backups"
        self.зеркало = self.копии / "photos" / "products"
        self.прод.mkdir(parents=True); self.tmp.mkdir()
        tempfile.tempdir = str(self.tmp)
        self.кат, self.арх = self.src / "catalog.json", self.src / "catalog_archive.json"
        if каталог is None:
            shutil.copy(ROOT / "catalog.json", self.кат)
        elif каталог is not False:
            self.кат.write_bytes(каталог)
        if архив is not None:
            self.арх.write_bytes(архив)
        for n in ("p1.webp", "p96.webp", *снимки):
            (self.прод / n).write_bytes(JPG(n))
        B.SRC, B.DIR = str(self.src), str(self.копии)
        B.PHOTO_DIR, B.ITEM_DIR = str(self.копии / "photos"), str(self.зеркало)
        B.BAD.clear()
        X.ROOT, X.BACKUPS, X.PRODUCTS = str(self.src), str(self.копии), str(self.зеркало)
        X.PASS_FILE, X.CONF = str(self.src / ".b2-pass"), str(self.src / ".b2.env")
        БАЗЫ.clear()
        ЧАСЫ[0] = _Дата(2026, 12, 27, 8, 0, tzinfo=U)
        if база:
            asyncio.run(self._база())

    async def _база(self):
        db = B.motor.motor_asyncio.AsyncIOMotorClient(БОЕВАЯ)["ambar"]
        for имя, доки in {**ДОКИ, **ПРОПУСК}.items():
            if доки:
                await db[имя].insert_many(copy.deepcopy(доки))

    def __enter__(self): return self

    def __exit__(self, *a):
        tempfile.tempdir = None
        shutil.rmtree(self.дом, ignore_errors=True)

    def копия(self, *argv, минут=60):
        """Снять копию через столько минут: (код, вывод, путь к файлу)."""
        ЧАСЫ[0] += timedelta(minutes=минут)
        B.BAD.clear()                                            # у каждого запуска юнита процесс свой
        код, вывод = зов(B, *argv)
        файлы = sorted(self.копии.glob("ambar-*.jsonl.gz"))
        return код, вывод, (файлы[-1] if файлы else None)

    def положить(self, позиции, путь=None):
        (путь or self.кат).write_text(json.dumps(позиции, ensure_ascii=False, indent=2), encoding="utf-8")


def строки(путь):
    if not путь:
        return [{"нет": "копии"}] * 3
    with gzip.open(путь, "rt", encoding="utf-8") as f:
        return [json.loads(s) for s in f]


def файлы_копии(путь):
    """{имя: текст} — что записано в копии о каталоге."""
    return {x["__file__"]["name"]: x["__file__"]["text"] for x in строки(путь) if "__file__" in x}


def база(uri, имя="ambar"):
    """Что лежит в базе: {коллекция: документы по порядку _id}."""
    async def читать():
        db = B.motor.motor_asyncio.AsyncIOMotorClient(uri)[имя]
        out = {}
        for c in sorted(await db.list_collection_names()):
            d = [x async for x in db[c].find({})]
            if d:
                out[c] = sorted(json_util.dumps(x, sort_keys=True) for x in d)
        return out
    return asyncio.run(читать())


def дб(доки):
    return {c: sorted(json_util.dumps(x, sort_keys=True) for x in d) for c, d in sorted(доки.items()) if d}


def позиция(n, img=None, **k):
    return {"id": f"p{n}", "cat": "Водка", "name": f"Проба {n}", "price": 100 + n, "stock": True,
            "img": img or f"/products/p{n}.webp", "desc": "Чай «Ассам» — ёмкость", **k}


def файл(позиции):
    return json.dumps(позиции, ensure_ascii=False, indent=2).encode()


def ids(текст):
    return {p["id"] for p in json.loads(текст)} if текст else set()


# ── А. копия ──────────────────────────────────────────────────────────────────
def часть_а():
    шапка("── А. копия: каталог и архив — внутри, база — как была ──")
    архив = файл([позиция(127, "/products/p127_0123456789.jpg", archived_at="2026-12-27", before=["p1"])]).replace(b"\n", b"\r\n")
    with Стенд(архив=архив) as с:
        код, вывод, путь = с.копия("--mirror")
        eq("А копия снята", (код, путь.name), (0, "ambar-20261227-0900.jsonl.gz"))
        s = строки(путь)
        eq("А порядок: заголовок, каталог, архив, коллекции",
           [next(iter(x)) for x in s[:4]], ["__backup__", "__file__", "__file__", "__collection__"])
        f = файлы_копии(путь)
        eq("А имена файлов", list(f), ["catalog.json", "catalog_archive.json"])
        eq("А каталог байт в байт", (f.get("catalog.json") or "").encode() == с.кат.read_bytes(), True)
        eq("А архив убранных байт в байт", (f.get("catalog_archive.json") or "").encode() == архив, True)
        eq("А файл каталога в копии один", sum("__file__" in x for x in s), 2)
        eq("А в запасной базе — та же база, и ничего кроме", база(ЗАПАС),
           дб({**ДОКИ, "expense_photos": ПРОПУСК["expense_photos"]}))
        есть("А в журнале — сколько позиций", вывод, f"каталог: позиций {ВСЕГО}, убранных 1")
        eq("А сам каталог сервера не тронут", с.кат.read_bytes() == (ROOT / "catalog.json").read_bytes(), True)

        # следующий час — свой каталог
        было = с.кат.read_bytes()
        новый = json.loads(было); новый[0]["price"] = 777; новый.append(позиция(128)); с.положить(новый)
        с.арх.unlink()
        код, вывод, путь2 = с.копия()
        eq("А через час — другая копия", (код, путь2.name), (0, "ambar-20261227-1000.jsonl.gz"))
        eq("А в новой — каталог этого часа", (файлы_копии(путь2).get("catalog.json") or "").encode() == с.кат.read_bytes(), True)
        eq("А в прежней — каталог прежнего", (файлы_копии(путь).get("catalog.json") or "").encode() == было, True)
        eq("А архива не стало — в копии так и записано", файлы_копии(путь2).get("catalog_archive.json", "нет записи"), None)
        есть("А в журнале — новый счёт", вывод, f"каталог: позиций {ВСЕГО + 1}, убранных 0")

    # прореживание — как было: двое суток целиком, дальше по одной за день; каталогов и снимков не касается
    with Стенд(снимки=["p127_0123456789.jpg"]) as с:
        с.копия()
        (с.копии / "catalog-before-20261201-000000.json").write_text("[]")
        for ч in range(1, 24 * 5):
            (с.копии / f"ambar-{ЧАСЫ[0] - timedelta(hours=ч):%Y%m%d-%H%M}.jsonl.gz").write_bytes(b"")
        с.копия()
        eq("А копий осталось: двое суток и ещё три дня", len(list(с.копии.glob("ambar-*.jsonl.gz"))), 49 + 3)
        eq("А снимки и прежний каталог прореживание не трогает",
           (имена(с.зеркало), (с.копии / "catalog-before-20261201-000000.json").exists()),
           (["p127_0123456789.jpg"], True))


# ── Б. каталог меняют прямо сейчас ────────────────────────────────────────────
def часть_б():
    шапка("── Б. каталог меняют в эту самую секунду ──")
    a, b, x = позиция(1), позиция(2), позиция(127)
    настоящий = B._text
    плохо, чужие, раз = [], [], 0
    # STAR убирает позицию (архив, потом каталог) и возвращает (каталог, потом архив);
    # каждый из двух шагов — перед любым по счёту чтением копии.
    for дело in ("убрать", "вернуть"):
        с_ней, без = файл([a, x, b]), файл([a, b])
        шаги = ([("арх", файл([x])), ("кат", без)] if дело == "убрать" else [("кат", с_ней), ("арх", файл([]))])
        for i in range(8):
            for j in range(i, 8):
                with Стенд(каталог=с_ней if дело == "убрать" else без,
                           архив=None if дело == "убрать" else файл([x]), база=False) as с:
                    состояния = [(с.кат.read_bytes(), с.арх.read_bytes() if с.арх.exists() else None)]
                    n = [0]

                    def чтение(путь):
                        for когда, (что, текст) in zip((i, j), шаги):
                            if когда == n[0]:
                                (с.кат if что == "кат" else с.арх).write_bytes(текст)
                                состояния.append((с.кат.read_bytes(), с.арх.read_bytes() if с.арх.exists() else None))
                        n[0] += 1
                        return настоящий(путь)
                    B._text = чтение
                    try:
                        d = B.catalog_now()
                    finally:
                        B._text = настоящий
                    раз += 1
                    кат, арх = d["catalog.json"], d["catalog_archive.json"]
                    if "p127" not in ids(кат) | ids(арх):
                        плохо.append((дело, i, j))
                    if (кат.encode(), арх.encode() if арх is not None else None) not in состояния:
                        чужие.append((дело, i, j))
    eq("Б убирают и возвращают — позиция есть в копии всегда", (раз, плохо), (72, []))
    eq("Б в копии — то, что и было на диске в один момент", чужие, [])

    # цену STAR пишет поверх файла: застали пустым или обрывком
    целый = файл([a, b])
    for имя, обрывок in (("пустой", b""), ("обрывок", целый[:len(целый) // 2])):
        with Стенд(каталог=обрывок, база=False) as с:
            n = [0]

            def чтение(путь):
                n[0] += 1
                if n[0] == 5:
                    с.кат.write_bytes(целый)
                return настоящий(путь)
            B._text = чтение
            try:
                d = B.catalog_now()
            finally:
                B._text = настоящий
            eq(f"Б застали недописанным ({имя}) — дождались целого", (d["catalog.json"].encode() == целый, B.BAD), (True, []))


# ── В. каталога нет или он битый ──────────────────────────────────────────────
def часть_в():
    шапка("── В. каталог пропал или битый: база скопирована, сбой виден ──")
    хорошая = дб({**ДОКИ, "expense_photos": ПРОПУСК["expense_photos"]})
    with Стенд(каталог=False) as с:
        код, вывод, путь = с.копия("--mirror")
        eq("В файла нет — код выхода не ноль", код, 1)
        есть("В и сказано, чего нет", вывод, "база скопирована", "catalog.json: файла нет")
        eq("В база при этом скопирована и отзеркалена", база(ЗАПАС), хорошая)
        eq("В каталог в копии отмечен отсутствующим", файлы_копии(путь), {"catalog.json": None, "catalog_archive.json": None})
        код, вывод = зов(B, "--catalog", путь)
        eq("В из такой копии каталог не достать", код, 1)
    битый = b'[{"id": "p1", "name": "\xff\xfe\xd0'
    with Стенд(каталог=битый) as с:
        код, вывод, путь = с.копия("--mirror")
        eq("В битый каталог — код выхода не ноль", код, 1)
        есть("В и сказано", вывод, "не список позиций")
        eq("В база скопирована и отзеркалена", база(ЗАПАС), хорошая)
        eq("В битый файл лежит в копии как есть",
           (файлы_копии(путь).get("catalog.json") or "").encode("utf-8", "surrogateescape") == битый, True)
        цель = с.дом / "куда"
        код, вывод = зов(B, "--catalog", путь, "--to", цель)
        eq("В битый каталог на место не кладётся", (код, цель.exists()), (1, False))
        есть("В и сказано, что делать", вывод, "возьмите соседнюю")
    for имя, байты in (("пустой список", b"[]"), ("не список", b'{"id": "p1"}'), ("список не позиций", b'["p1"]')):
        with Стенд(каталог=байты) as с:
            eq(f"В {имя} вместо каталога — сбой виден", с.копия()[0], 1)
    with Стенд(архив=b"[{") as с:
        код, вывод, путь = с.копия()
        eq("В битый архив убранных — сбой виден", код, 1)
        eq("В каталог при этом в копии", (файлы_копии(путь).get("catalog.json") or "").encode() == с.кат.read_bytes(), True)
    with Стенд(каталог=False) as с:
        с.кат.mkdir()                                            # файл есть, а прочесть нельзя
        код, вывод, путь = с.копия("--mirror")
        eq("В каталог не читается — база скопирована, сбой виден", (код, база(ЗАПАС) == хорошая), (1, True))
    with Стенд(снимки=["p127_0123456789.jpg"]) as с:
        (с.копии / "photos").mkdir(parents=True); с.зеркало.write_text("на этом месте файл")
        код, вывод, путь = с.копия("--mirror")
        eq("В зеркало снимков не пишется — база скопирована, сбой виден", (код, база(ЗАПАС) == хорошая), (1, True))
        есть("В и сказано, что не вышло", вывод, "снимки позиций:")
        eq("В каталог при этом в копии", (файлы_копии(путь).get("catalog.json") or "").encode() == с.кат.read_bytes(), True)


# ── Г. снимки ─────────────────────────────────────────────────────────────────
def часть_г():
    шапка("── Г. снимки: только из STAR и только новые ──")
    а, б, в = "p127_0123456789.jpg", "p128_abcdef0123.webp", "p127_fedcba9876.png"
    with Стенд(снимки=[а, "p129_0000000000.jpg.tmp"]) as с:
        код, вывод, _ = с.копия()
        eq("Г взят загруженный из STAR; прежние и недописанный — нет", имена(с.зеркало), [а])
        eq("Г снимок байт в байт", снимок_папки(с.зеркало).get(а) == снимок_папки(с.прод)[а], True)
        есть("Г в журнале", вывод, "снимки позиций: было 0, добавлено 1")
        eq("Г чеки зеркалятся как раньше", (с.копии / "photos" / "expense_photos" / "e1.jpg").read_bytes(), JPG("chek"))

        if (с.зеркало / а).exists(): os.utime(с.зеркало / а, (1, 1))
        (с.прод / б).write_bytes(JPG(б))
        код, вывод, _ = с.копия()
        eq("Г прежний второй раз не копируется", (с.зеркало / а).exists() and (с.зеркало / а).stat().st_mtime, 1)
        eq("Г новый добавился", имена(с.зеркало), sorted([а, б]))
        есть("Г в журнале — только новый", вывод, "снимки позиций: было 1, добавлено 1")

        (с.прод / а).unlink(); (с.прод / в).write_bytes(JPG(в))  # фото заменили: catalog_edit прежнее убирает
        с.зеркало.mkdir(parents=True, exist_ok=True)
        (с.зеркало / (в + ".tmp")).write_bytes(b"\x89PNG")       # прошлую копию оборвали на середине
        код, вывод, _ = с.копия()
        eq("Г заменённый в зеркале остаётся, обрывок не считается снимком",
           имена(с.зеркало), sorted([а, б, в]))
        eq("Г вместо обрывка — целый снимок", снимок_папки(с.зеркало).get(в), hashlib.sha1(JPG(в)).hexdigest())
        есть("Г обрывок не посчитан", вывод, "снимки позиций: было 2, добавлено 1")

    with Стенд(снимки=[а, б]) as с:
        настоящий = shutil.copyfile

        def исчез(src, dst, **k):
            if src.endswith(а):
                raise FileNotFoundError(src)
            return настоящий(src, dst, **k)
        B.shutil.copyfile = исчез
        try:
            код, вывод, _ = с.копия()
        finally:
            B.shutil.copyfile = настоящий
        eq("Г снимок заменили, пока копировали, — не сбой, остальные взяты", (код, имена(с.зеркало)), (0, [б]))

        def полдела(src, dst, **k):
            Path(dst).write_bytes(b"\xff\xd8")
            raise OSError("диск кончился")
        B.shutil.copyfile = полдела
        try:
            код, вывод, _ = с.копия()
        finally:
            B.shutil.copyfile = настоящий
        eq("Г диск кончился на снимке — сбой виден", код, 1)
        eq("Г и половины снимка в зеркале нет", (с.зеркало / а).exists(), False)
        eq("Г следующая копия берёт его целиком", (с.копия()[0], снимок_папки(с.зеркало).get(а)), (0, hashlib.sha1(JPG(а)).hexdigest()))


# ── Д. вернуть каталог ────────────────────────────────────────────────────────
def часть_д():
    шапка("── Д. вернуть каталог ──")
    а, б, старый = "p127_0123456789.jpg", "p128_abcdef0123.webp", "p129_1111111111.jpg"
    кат = файл([позиция(1, "/products/p1.webp?v=2"), позиция(127, f"/products/{а}"), позиция(3)])
    арх = файл([позиция(128, f"/products/{б}", archived_at="2026-12-27", before=["p1"])])
    with Стенд(каталог=кат, архив=арх, снимки=[а, б, старый]) as с:
        _, _, путь = с.копия()
        до = снимок_папки(с.дом)
        код, вывод = зов(B, "--catalog", путь)
        eq("Д посмотреть — ничего не пишет", (код, снимок_папки(с.дом) == до), (0, True))
        есть("Д и говорит, что внутри", вывод, "копия от 2026-12-27T09:00", "позиций 3, убранных 1, снимков из STAR 2")

        цель = с.дом / "проверка" / "каталог"
        код, вывод = зов(B, "--catalog", путь, "--to", цель)
        eq("Д достать в новую папку", код, 0)
        eq("Д каталог байт в байт", (цель / "catalog.json").read_bytes() == кат, True)
        eq("Д архив убранных байт в байт", (цель / "catalog_archive.json").read_bytes() == арх, True)
        eq("Д снимки — те, что нужны каталогу и архиву, и ничего лишнего", sorted(снимок_папки(цель)),
           sorted(["catalog.json", "catalog_archive.json", f"products/{а}", f"products/{б}"]))
        eq("Д снимки байт в байт", снимок_папки(цель / "products"), {n: снимок_папки(с.прод)[n] for n in (а, б)})
        обрыв = с.дом / "ambar-20261227-0901.jsonl.gz"
        обрыв.write_bytes(путь.read_bytes()[:-2000])
        eq("Д копия оборвана на середине базы — каталог из неё достаётся", (зов(B, "--catalog", обрыв)[0], зов(B, "--restore", обрыв)[0]), (0, 1))
        обрыв.unlink(); БАЗЫ.clear()
        eq("Д рабочий каталог при этом не тронут", {k: v for k, v in снимок_папки(с.дом).items() if not k.startswith("проверка")}, до)

        # положить на место: после копии завели p130, убрали p3, заменили снимок p127
        новый = "p127_9999999999.jpg"
        (с.прод / а).unlink(); (с.прод / б).unlink(); (с.прод / новый).write_bytes(JPG(новый))
        теперь = файл([позиция(1), позиция(127, f"/products/{новый}"), позиция(130)])
        с.кат.write_bytes(теперь); os.chmod(с.кат, 0o640)
        арх2 = файл([позиция(128, f"/products/{б}"), позиция(3)]); с.арх.write_bytes(арх2)
        до = снимок_папки(с.дом)
        код, вывод = зов(B, "--catalog", путь, "--to", с.src)
        eq("Д поверх другого каталога без --yes — отказ, ничего не тронуто", (код, снимок_папки(с.дом) == до), (1, True))
        есть("Д и сказано, каких позиций в копии нет", вывод, "в копии нет позиций: p130\n", "--yes")
        ЧАСЫ[0] += timedelta(minutes=7)
        код, вывод = зов(B, "--catalog", путь, "--to", с.src, "--yes")
        eq("Д с --yes — вернулся", (код, с.кат.read_bytes() == кат, с.арх.read_bytes() == арх), (0, True, True))
        eq("Д права файла прежние", oct(с.кат.stat().st_mode & 0o777), oct(0o640))
        eq("Д снимки вернулись из зеркала", [снимок_папки(с.прод).get(n) == снимок_папки(с.зеркало)[n] for n in (а, б)], [True, True])
        eq("Д прежние снимки на месте", ((с.прод / "p1.webp").exists(), (с.прод / новый).exists()), (True, True))
        eq("Д прежний каталог остался в копиях", {p.name: p.read_bytes() for p in с.копии.glob("*-before-*")},
           {"catalog-before-20261227-090700.json": теперь, "catalog_archive-before-20261227-090700.json": арх2})
        eq("Д недописанных файлов не осталось", [p.name for p in с.дом.rglob("*.tmp")], [])
        до = снимок_папки(с.дом)
        код, вывод = зов(B, "--catalog", путь, "--to", с.src)
        eq("Д тот же каталог — повтор без --yes ничего не меняет", (код, снимок_папки(с.дом) == до), (0, True))
        eq("Д прежние копии каталога в списке копий базы не считаются", зов(B, "--list")[1].count("ambar-"), 1)

    # в час копии убранных ещё не было
    with Стенд(каталог=кат, снимки=[а]) as с:
        _, _, путь = с.копия()
        с.кат.write_bytes(файл([позиция(1)])); с.арх.write_bytes(арх)
        код, _ = зов(B, "--catalog", путь, "--to", с.src)
        eq("Д архив, которого в копии не было, без --yes не уходит", (код, с.арх.exists()), (1, True))
        код, _ = зов(B, "--catalog", путь, "--to", с.src, "--yes")
        eq("Д с --yes архива нет, как и в час копии", (код, с.кат.read_bytes() == кат, с.арх.exists()), (0, True, False))
        eq("Д а прежний архив — в копиях", [p.read_bytes() == арх for p in с.копии.glob("catalog_archive-before-*")], [True])

    # снимка нет в зеркале
    with Стенд(каталог=кат, архив=арх, снимки=[а]) as с:
        _, _, путь = с.копия()
        код, вывод = зов(B, "--catalog", путь)
        eq("Д снимка нет в зеркале — видно ещё при просмотре", код, 1)
        есть("Д и сказано, какого", вывод, f"нет в зеркале снимков: 1 ({б})", "db/products-")
        цель = с.дом / "куда"
        код, вывод = зов(B, "--catalog", путь, "--to", цель)
        eq("Д каталог всё равно на месте, снимок назван", (код, (цель / "catalog.json").read_bytes() == кат,
           (цель / "products" / а).exists(), б in вывод), (1, True, True, True))
        (с.прод / б).write_bytes(JPG(б))
        eq("Д снимок цел на месте — зеркало ему не нужно", зов(B, "--catalog", путь, "--to", с.src)[0], 0)
        (с.зеркало / б).write_bytes(JPG(б))
        код, вывод = зов(B, "--catalog", путь, "--to", цель)
        eq("Д снимок нашёлся — та же команда доделывает", (код, снимок_папки(цель / "products").get(б)), (0, снимок_папки(с.зеркало)[б]))

    with Стенд() as с:
        _, _, путь = с.копия()
        n = len(list(с.копии.glob("ambar-*")))
        код, _ = зов(B, "--catalog", путь, "--restore", путь, "--into", "proba")
        eq("Д --catalog вместе с --restore — отказ", (код, база(БОЕВАЯ, "proba")), (2, {}))
        ЧАСЫ[0] += timedelta(hours=1)
        код, _ = зов(B, "--to", с.дом / "куда")
        eq("Д --to без --catalog — отказ, копия не снимается", (код, len(list(с.копии.glob("ambar-*")))), (2, n))
        # чужое имя файла внутри копии наружу не выходит
        with gzip.open(с.копии / "ambar-20261227-2300.jsonl.gz", "wt", encoding="utf-8") as f:
            f.write(json.dumps({"__backup__": {"at": "2026-12-27T23:00", "db": "ambar", "collections": []}}) + "\n")
            f.write(json.dumps({"__file__": {"name": "../../чужой.json", "text": "[]"}}) + "\n")
            f.write(json.dumps({"__file__": {"name": "catalog.json", "text": кат.decode()}}) + "\n")
        зов(B, "--catalog", с.копии / "ambar-20261227-2300.jsonl.gz", "--to", с.дом / "а" / "б")
        eq("Д из копии берутся только каталог и архив", [p.name for p in с.дом.rglob("чужой.json")], [])


# ── Е. прежние копии и прежний код ────────────────────────────────────────────
async def прежний_restore(path, db):
    """Чтение копии, каким оно было до 27 дек 2026 (tools/backup.py на a781b5d)."""
    cur, batch = None, []
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            head = json.loads(line) if line.startswith('{"__') else None
            if head and "__backup__" in head:
                continue
            if head and "__collection__" in head:
                if cur and batch:
                    await db[cur].insert_many(batch)
                cur, batch = head["__collection__"], []
                await db[cur].delete_many({})
                continue
            batch.append(json_util.loads(line))
            if len(batch) >= 500:
                await db[cur].insert_many(batch); batch = []
    if cur and batch:
        await db[cur].insert_many(batch)


def прежняя_копия(путь):
    with gzip.open(путь, "wt", encoding="utf-8") as f:
        f.write(json.dumps({"__backup__": {"at": "2026-12-26T09:00:00+00:00", "db": "ambar", "collections": sorted(ДОКИ)}}) + "\n")
        for c in sorted(ДОКИ):
            f.write(json.dumps({"__collection__": c}) + "\n")
            for d in ДОКИ[c]:
                f.write(json_util.dumps(d) + "\n")
    return путь


def часть_е():
    шапка("── Е. прежние копии читаются, новые читает и прежний код ──")
    with Стенд() as с:
        с.копии.mkdir()
        старая = прежняя_копия(с.копии / "ambar-20261226-0900.jsonl.gz")
        код, вывод = зов(B, "--restore", старая, "--into", "proba")
        eq("Е прежняя копия — база та же", (код, база(БОЕВАЯ, "proba") == дб(ДОКИ)), (0, True))
        документов = sum(map(len, ДОКИ.values()))
        есть("Е и счёт документов", вывод, f": {документов} документов")
        eq("Е про каталог при ней ни слова", "--catalog" in вывод, False)
        до = снимок_папки(с.дом)
        код, вывод = зов(B, "--catalog", старая, "--to", с.src, "--yes")
        eq("Е каталог из прежней копии — отказ, ничего не тронуто", (код, снимок_папки(с.дом) == до), (1, True))
        есть("Е и сказано почему", вывод, "каталога в этой копии нет")

        _, _, новая = с.копия()
        код, вывод = зов(B, "--restore", новая, "--into", "proba2")
        eq("Е новая копия — база та же, каталог в неё не попал", (код, база(БОЕВАЯ, "proba2") == дб(ДОКИ)), (0, True))
        есть("Е и в счёт документов каталог не идёт", вывод, f": {документов} документов")
        eq("Е про каталог напомнено, но на место его при пробе не зовут",
           (f"--catalog {новая}" in вывод, "--yes" in вывод), (True, False))
        код, _ = зов(B, "--restore", новая, "--into", "ambar")
        eq("Е поверх боевой без --yes по-прежнему нельзя", код, 1)
        код, вывод = зов(B, "--restore", новая, "--into", "ambar", "--yes")
        есть("Е вернули боевую — напомнена и команда возврата каталога", вывод, f"--catalog {новая} --to {с.src} --yes")
        db = B.motor.motor_asyncio.AsyncIOMotorClient(БОЕВАЯ)["prezhniy"]
        asyncio.run(прежний_restore(новая, db))
        eq("Е прежний код читает новую копию, каталог в базу не кладёт", база(БОЕВАЯ, "prezhniy") == дб(ДОКИ), True)

        import restore_drill as D                                # ежемесячная проверка копии, ambar-drill.timer
        D.DIR, было = B.DIR, база(БОЕВАЯ)
        with contextlib.redirect_stdout(io.StringIO()) as вывод:
            код = asyncio.run(D.drill(quiet=True))
        eq("Е ежемесячная проверка новую копию принимает", (код, "копия проверена" in вывод.getvalue()), (0, True))
        eq("Е боевую базу она не меняет, учебную за собой убирает", (база(БОЕВАЯ) == было, база(БОЕВАЯ, "ambar_drill")), (True, {}))


# ── Ж. B2 ─────────────────────────────────────────────────────────────────────
class Хранилище:
    """B2 в памяти: те же ручки, страницы и отказы."""

    def __init__(self):
        self.файлы, self.срывы, self.запросы = [], set(), []

    def open(self, req, timeout=None):
        url, d = req.full_url, req.data
        дело = url.rsplit("/", 1)[-1]
        self.запросы.append(дело)
        if дело == "b2_authorize_account":
            return self._ответ({"authorizationToken": "t", "accountId": "a", "apiInfo": {"storageApi": {
                "apiUrl": "https://api.stand", "bucketId": "b", "bucketName": "stand"}}})
        if дело == "b2_get_upload_url":
            return self._ответ({"uploadUrl": "https://up.stand/file", "authorizationToken": "u"})
        if дело == "b2_list_file_names":
            q = json.loads(d)
            имена = sorted({f["fileName"] for f in self.файлы
                            if f["fileName"].startswith(q.get("prefix", "")) and f["fileName"] >= q.get("startFileName", "")})
            n = min(q["maxFileCount"], 3)                        # страница — три имени: листать приходится всегда
            последний = lambda имя: [f for f in self.файлы if f["fileName"] == имя][-1]
            return self._ответ({"files": [{k: v for k, v in последний(i).items() if k != "data"} for i in имена[:n]],
                                "nextFileName": имена[n] if len(имена) > n else None})
        h = {k.lower(): v for k, v in req.header_items()}
        имя = urllib.parse.unquote(h["x-bz-file-name"])
        if any(s in имя for s in self.срывы):
            raise urllib.error.URLError("связь оборвалась")
        assert hashlib.sha1(d).hexdigest() == h["x-bz-content-sha1"]
        self.файлы.append({"fileName": имя, "contentLength": len(d), "data": d,
                           "uploadTimestamp": int(ЧАСЫ[0].timestamp() * 1000),
                           "fileRetention": {"value": {"mode": h.get("x-bz-file-retention-mode"),
                                                       "retainUntilTimestamp": int(h.get("x-bz-file-retention-retain-until-timestamp", 0))}}})
        return self._ответ({"fileName": имя, "contentLength": len(d)})

    @staticmethod
    def _ответ(d): return io.BytesIO(json.dumps(d).encode())

    def лежит(self, начало="db/"): return [f["fileName"] for f in self.файлы if f["fileName"].startswith(начало)]


def команда(начало):
    """Команда из инструкции — та самая строка, которую выполнит человек."""
    return next(s for s in re.findall(r"^\s*`?([^`\n]+)`?\s*$", ИНСТРУКЦИЯ, re.M) if s.startswith(начало))


def расшифровать(данные, пароль, куда):
    """Как в инструкции: openssl enc -d … ФАЙЛ.enc."""
    enc = Path(str(куда) + ".enc"); enc.write_bytes(данные)
    строка = команда("openssl enc -d").replace("ФАЙЛ.enc", str(enc)).replace("ФАЙЛ.gz", str(куда)).replace(
        "/opt/ambar/.b2-pass", str(пароль))
    r = subprocess.run(строка, shell=True, capture_output=True, text=True)
    enc.unlink()
    return r.returncode


def часть_ж():
    шапка("── Ж. B2: копия с каталогом и архив снимков ──")
    а, б = "p127_0123456789.jpg", "p128_abcdef0123.webp"
    with Стенд() as с:
        х = Хранилище(); X._open = х.open
        _, _, путь = с.копия()
        код, вывод = зов(X)
        eq("Ж снимков нет — ушла одна копия", (код, х.лежит()), (0, ["db/ambar-20261227-0900.jsonl.gz.enc"]))
        eq("Ж и отметка для сторожа стоит", (с.src / ".b2-last").read_text(), ЧАСЫ[0].isoformat())
        eq("Ж наружу — только шифротекст", (х.файлы[0]["data"][:8], с.кат.read_bytes()[:200] in х.файлы[0]["data"]), (b"Salted__", False))
        из_b2 = с.дом / "из-b2.jsonl.gz"
        eq("Ж расшифровывается командой из инструкции", расшифровать(х.файлы[0]["data"], с.src / ".b2-pass", из_b2), 0)
        eq("Ж и это та же копия", из_b2.read_bytes() == путь.read_bytes(), True)
        цель = с.дом / "куда"
        eq("Ж каталог из неё — тот, что на сервере", (зов(B, "--catalog", из_b2, "--to", цель)[0],
           (цель / "catalog.json").read_bytes() == с.кат.read_bytes()), (0, True))

        (с.прод / а).write_bytes(JPG(а)); с.копия(); зов(X)
        архивы = х.лежит("db/products-")
        eq("Ж появился снимок — ушёл архив", [bool(re.fullmatch(r"db/products-20261227-1000-[0-9a-f]{10}\.tar\.enc", n)) for n in архивы], [True])
        eq("Ж копия базы ушла и в этот раз", len(х.лежит("db/ambar-")), 2)
        eq("Ж у каждого файла замок на тридцать дней",
           {(f["fileRetention"]["value"]["mode"], round((f["fileRetention"]["value"]["retainUntilTimestamp"] - f["uploadTimestamp"]) / 86_400_000))
            for f in х.файлы}, {("compliance", 30)})
        с.копия(); код, вывод = зов(X)
        eq("Ж новых снимков нет — архив второй раз не уходит", (код, len(х.лежит("db/products-"))), (0, 1))
        есть("Ж и это видно в журнале", вывод, "снимки позиций: 1, новых нет")

        (с.прод / б).write_bytes(JPG(б)); (с.прод / а).unlink(); с.копия(); зов(X)
        eq("Ж новый снимок — новый архив", len(х.лежит("db/products-")), 2)
        tar = с.дом / "products.tar"
        eq("Ж архив расшифровывается той же командой", расшифровать(х.файлы[-1]["data"], с.src / ".b2-pass", tar), 0)
        новое = с.дом / "новый"; новое.mkdir()
        r = subprocess.run(команда("mkdir -p backups/photos/products").replace("products.tar", str(tar)), shell=True, cwd=новое)
        eq("Ж распаковывается командой из инструкции, внутри — всё зеркало, и заменённый снимок",
           (r.returncode, снимок_папки(новое / "backups/photos/products")), (0, снимок_папки(с.зеркало)))
        eq("Ж и это оба снимка", имена(с.зеркало), sorted([а, б]))

        # недописанный снимок в зеркале — не снимок
        (с.зеркало / "p140_2222222222.jpg.tmp").write_bytes(b"\xff"); зов(X)
        eq("Ж обрывок в зеркале архив не трогает", len(х.лежит("db/products-")), 2)

        for дней, ждём, слово in ((24, 2, "ещё под замком — не уходит"), (2, 3, "скоро без замка — уходит заново")):
            ЧАСЫ[0] += timedelta(days=дней); зов(X)
            eq(f"Ж архиву {24 if дней == 24 else 26} дней: {слово}", len(х.лежит("db/products-")), ждём)
        зов(X)
        eq("Ж обновлённый — снова свежий", len(х.лежит("db/products-")), 3)
        for n in (а, б):
            if (с.зеркало / n).exists(): (с.зеркало / n).rename(с.зеркало / ("p160" + n[4:]))
        зов(X)
        eq("Ж столько же снимков, но другие, — новый архив", len(х.лежит("db/products-")), 4)
        for n in (а, б):
            if (с.зеркало / ("p160" + n[4:])).exists(): (с.зеркало / ("p160" + n[4:])).rename(с.зеркало / n)

        # связь рвётся
        отметка = (с.src / ".b2-last").read_text()
        (с.прод / а).write_bytes(JPG("иной")); (с.прод / "p150_3333333333.jpg").write_bytes(JPG("p150")); с.копия()
        х.срывы = {"products-"}; n = len(х.лежит("db/ambar-"))
        код, вывод = зов(X)
        eq("Ж архив не ушёл — код выхода не ноль, копия базы ушла", (код, len(х.лежит("db/ambar-"))), (1, n + 1))
        eq("Ж и отметки «всё ушло» нет", (с.src / ".b2-last").read_text(), отметка)
        х.срывы = set(); код, _ = зов(X)
        eq("Ж в следующий раз ушло всё", (код, len(х.лежит("db/products-")), (с.src / ".b2-last").read_text()), (0, 5, ЧАСЫ[0].isoformat()))
        х.срывы = {"ambar-"}; ЧАСЫ[0] += timedelta(hours=6)
        eq("Ж не ушла копия базы — тоже сбой", (зов(X)[0], (с.src / ".b2-last").read_text() == ЧАСЫ[0].isoformat()), (1, False))
        х.срывы = set()
        eq("Ж ни шифротекста, ни архива на диске не осталось", [p.name for p in с.tmp.iterdir()], [])

        (с.прод / "p151_4444444444.jpg").write_bytes(JPG("p151")); _, _, путь = с.копия(); n = len(х.файлы)
        зов(X, "--file", путь)
        eq("Ж --file — только этот файл", [f["fileName"] for f in х.файлы[n:]], ["db/" + путь.name + ".enc"])
        код, вывод = зов(X, "--list")
        разных = len(set(х.лежит()))
        есть("Ж --list показывает всё, а не первую страницу", вывод, f"всего файлов: {разных}", *set(х.лежит()))
        eq("Ж страниц было несколько", разных > 6, True)


# ── З. соединение ─────────────────────────────────────────────────────────────
class Сервер:
    """Свой TLS-сервер: первые соединения принимает и молчит, как это делает связь с B2."""

    def __init__(self, папка, молчит, ждать=0.0):
        ключ = Path(папка) / "ключ.pem"
        if not ключ.exists():
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=localhost",
                            "-addext", "subjectAltName=IP:127.0.0.1", "-keyout", ключ, "-out", Path(папка) / "серт.pem"],
                           check=True, capture_output=True)
        self.серт, self.молчит, self.ждать = Path(папка) / "серт.pem", молчит, ждать
        self.ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); self.ctx.load_cert_chain(self.серт, ключ)
        self.s = socket.create_server(("127.0.0.1", 0)); self.порт = self.s.getsockname()[1]
        self.соединений, self.запросы, self.висят = 0, [], []
        threading.Thread(target=self._жить, daemon=True).start()

    def _жить(self):
        while True:
            try:
                c, _ = self.s.accept()
            except OSError:
                return
            self.соединений += 1
            if self.соединений <= self.молчит:
                self.висят.append(c)
            else:
                threading.Thread(target=self._ответить, args=(c,), daemon=True).start()

    def _ответить(self, c):
        def ещё():
            d = w.recv(65536)
            if not d:
                raise OSError("закрыли")
            return d
        try:
            c.settimeout(5)
            w = self.ctx.wrap_socket(c, server_side=True)
            d = b""
            while b"\r\n\r\n" not in d:
                d += ещё()
            голова, тело = d.split(b"\r\n\r\n", 1)
            n = int(re.search(rb"content-length: (\d+)", голова, re.I).group(1))
            while len(тело) < n:
                тело += ещё()
            self.запросы.append(тело)
            time.sleep(self.ждать)
            w.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 11\r\nConnection: close\r\n\r\n{\"ok\": 200}")
            w.close()
        except OSError:
            pass

    def стоп(self):
        self.s.close()
        for c in self.висят: c.close()


def часть_з():
    шапка("── З. соединение с B2: зависло — ещё раз ──")
    X.SHAKE_SEC = 0.25
    with Стенд(база=False) as с:
        def запрос(молчит, ждать=0.0, попыток=X.SHAKE_TRIES):
            сервер = Сервер(с.дом, молчит, ждать)
            было, X.SHAKE_TRIES = X.SHAKE_TRIES, попыток
            X._open = urllib.request.build_opener(X._Https(context=ssl.create_default_context(cafile=str(сервер.серт)))).open
            try:
                with contextlib.redirect_stdout(io.StringIO()) as вывод:
                    try:
                        ответ = X._api(f"https://127.0.0.1:{сервер.порт}/x", "t", {"ключ": "тело"})
                    except Exception as e:                       # noqa: BLE001
                        ответ = type(e).__name__
                return ответ, сервер.соединений, [json.loads(t) for t in сервер.запросы], вывод.getvalue()
            finally:
                X.SHAKE_TRIES = было
                сервер.стоп()
        тело = [{"ключ": "тело"}]
        eq("З сама программа ходит через это соединение", [type(h).__name__ for h in СВОЙ_OPEN.__self__.handlers
           if isinstance(h, urllib.request.HTTPSHandler)], ["_Https"])
        eq("З ответили сразу", запрос(0)[::2], ({"ok": 200}, тело))
        ответ, n, ушло, вывод = запрос(3)
        eq("З три рукопожатия зависли — следующее прошло", (ответ, n >= 4), ({"ok": 200}, True))
        eq("З а запрос ушёл один раз", ушло, тело)
        есть("З и повторы видны в журнале", вывод, "попытка 2 из 10", "попытка 4 из 10")
        eq("З не отвечает совсем — сдаётся, а не висит", запрос(99, попыток=3)[:3], ("URLError", 3, []))
        eq("З ответа после рукопожатия ждёт дольше, чем самого рукопожатия", запрос(1, ждать=0.7)[::2], ({"ok": 200}, тело))
    X.SHAKE_SEC = 10


# ── И. сервер потерян целиком ─────────────────────────────────────────────────
def часть_и():
    шапка("── И. сервер потерян: по инструкции, из одного B2 ──")
    а, б = "p127_0123456789.jpg", "p128_abcdef0123.webp"
    каталог = json.loads((ROOT / "catalog.json").read_bytes())
    каталог[5]["price"] = 4321; каталог[7]["stock"] = False; каталог.insert(9, позиция(127, f"/products/{а}"))
    арх = файл([позиция(128, f"/products/{б}", archived_at="2026-12-27", before=["p1"])])
    with Стенд(каталог=файл(каталог), архив=арх, снимки=[а, б]) as с:
        х = Хранилище(); X._open = х.open
        с.копия(); зов(X)
        было, пароль = {p: v for p, v in снимок_папки(с.src).items() if not p.startswith(("backups/", ".b2"))}, (с.src / ".b2-pass").read_bytes()
        shutil.rmtree(с.src)

        с.прод.mkdir(parents=True); с.копии.mkdir()              # шаг 2: чистый клон — каталог в гите старый
        shutil.copy(ROOT / "catalog.json", с.кат)
        for n in ("p1.webp", "p96.webp"): (с.прод / n).write_bytes(JPG(n))
        ключ = с.дом / "ключ-у-владельца"; ключ.write_bytes(пароль)
        копия = с.копии / "ambar-20261227-0900.jsonl.gz"         # шаг 3
        eq("И копия из B2 расшифрована", расшифровать(х.файлы[0]["data"], ключ, копия), 0)
        БАЗЫ.clear()
        код, _ = зов(B, *команда("venv/bin/python tools/backup.py --restore").replace(
            "backups/ФАЙЛ.jsonl.gz", str(копия)).split()[2:])
        eq("И база вернулась", (код, база(БОЕВАЯ) == дб(ДОКИ)), (0, True))
        tar = с.src / "products.tar"                             # шаг 5
        расшифровать(х.файлы[1]["data"], ключ, tar)
        r = subprocess.run(команда("mkdir -p backups/photos/products"), shell=True, cwd=с.src); tar.unlink()
        eq("И снимки распакованы в зеркало", (r.returncode, имена(с.зеркало)), (0, sorted([а, б])))
        шаг6 = [s for s in re.findall(r"`(venv/bin/python tools/backup\.py --catalog [^`]+)`", ИНСТРУКЦИЯ)]
        eq("И команда возврата каталога в инструкции одна", len(шаг6), 1)
        код, вывод = зов(B, *шаг6[0].replace("backups/ФАЙЛ.jsonl.gz", str(копия)).replace("/opt/ambar", str(с.src)).split()[2:])
        eq("И каталог возвращён", код, 0)
        eq("И рабочий каталог — тот же, что до потери: позиции, цены, архив, снимки",
           {p: v for p, v in снимок_папки(с.src).items() if not p.startswith("backups/")}, было)
    # команды из шапки backup.py — настоящие
    флаги = set(re.findall(r"--[a-z]+", B.__doc__))
    помощь = зов(B, "--help")[1]
    eq("И все команды из описания backup.py есть у программы", sorted(f for f in флаги if f not in помощь), [])


# ── К. настоящий catalog_edit ─────────────────────────────────────────────────
def часть_к():
    шапка("── К. настоящий catalog_edit: имена и порядок записи ──")
    import test_drop_stock                                       # noqa: F401  окружение без токенов и базы
    import catalog_edit as CE, owner_routes
    os.environ.update(ОКРУЖЕНИЕ)                                 # тот тест адрес базы стирает

    async def ничего(*a, **k): return []
    with Стенд() as с:
        eq("К прежние файлы те же", (CE.ARCHIVE_NAME, CE._cat_file().name, CE._products_dir().name), (B.ARCHIVE, B.CATALOG, "products"))
        owner_routes.CATALOG_FILE = с.кат
        blocks, CE.blocks = CE.blocks, ничего
        dump_, видно = CE._dump, []

        def запись(path, data):
            dump_(path, data)
            d = B.catalog_now()                                  # копия снимается ровно между двумя записями
            видно.append(НОВАЯ in ids(d["catalog.json"]) | ids(d["catalog_archive.json"]))
        CE._dump = запись
        try:
            async def жизнь():
                тело = {"name": "Проба пера", "cat": json.loads(с.кат.read_text())[0]["cat"], "price": 250,
                        "photo": "data:image/jpeg;base64," + base64.b64encode(JPG("новая")).decode()}
                async def тихо(*a, **k): return None
                for m, n in ((CE.stock_routes, "change_log"),):
                    setattr(m, n, тихо)
                r = await CE.add(тело, 1)
                await CE.remove(r["item"]["id"]); await CE.restore(r["item"]["id"]); await CE.remove(r["item"]["id"])
                return r["item"]
            п = asyncio.run(жизнь())
        finally:
            CE._dump, CE.blocks = dump_, blocks
        eq("К завели, убрали, вернули, убрали — после каждой записи позиция в копии есть", (п["id"], len(видно), all(видно)), (НОВАЯ, 7, True))
        снимок = п["img"].rsplit("/", 1)[-1]
        код, вывод, путь = с.копия()
        eq("К снимок, как его кладёт STAR, попал в зеркало", (код, имена(с.зеркало)), (0, [снимок]))
        eq("К прежняя копия каталога (catalog.json.prev) в копию не идёт", len([x for x in строки(путь) if "__file__" in x]), 2)
        CE.photo_drop(п["img"], НОВАЯ)
        цель = с.дом / "куда"
        код, вывод = зов(B, "--catalog", путь, "--to", цель)
        есть("К в копии — убранная позиция со снимком", вывод, f"позиций {ВСЕГО}, убранных 1, снимков из STAR 1")
        owner_routes.CATALOG_FILE = цель / "catalog.json"
        eq("К возвращённое читает сам STAR", (код, len(CE._load()), [a["id"] for a in CE.archive_read()]), (0, ВСЕГО, [НОВАЯ]))
        r = asyncio.run(CE.restore(НОВАЯ))
        eq("К и «Вернуть» из возвращённого архива ставит позицию со снимком",
           (r["item"]["id"], (цель / r["item"]["img"].lstrip("/")).read_bytes() == JPG("новая")), (НОВАЯ, True))
        owner_routes.CATALOG_FILE = ROOT / "catalog.json"


ЧАСТИ = {"А": часть_а, "Б": часть_б, "В": часть_в, "Г": часть_г, "Д": часть_д, "Е": часть_е, "Ж": часть_ж, "З": часть_з, "И": часть_и}


# ── Л. чуткость ───────────────────────────────────────────────────────────────
# (что испорчено, какая часть обязана заметить, файл, замены)
K, Z = "backup.py", "b2_upload.py"
ПИШЕТ = """        for name, text in files.items():
            f.write(json.dumps({"__file__": {"name": name, "text": text}}) + "\\n")
"""
ПОРЧИ = (
    ("каталог в копию не пишется", "А", K, [(ПИШЕТ, "")]),
    ("архив убранных в копию не пишется", "А", K, [("for name, text in files.items():\n            f.write", "for name, text in list(files.items())[:1]:\n            f.write")]),
    ("каталог — после коллекций", "А", K, [(ПИШЕТ, ""), ("            print(f\"  {name:<26} {n:>6}\")\n    size", "            print(f\"  {name:<26} {n:>6}\")\n" + ПИШЕТ + "    size")]),
    ("переводы строк каталога меняются", "А", K, [('errors="surrogateescape", newline="") as f:\n            return', 'errors="surrogateescape") as f:\n            return')]),
    ("каталог читается по разу", "Б", K, [("if cat == ещё and _rows(cat)", "if _rows(cat)")]),
    ("архив читается после обоих чтений каталога", "Б", K, [("cat, arch, ещё = (_text(os.path.join(SRC, n)) for n in (CATALOG, ARCHIVE, CATALOG))",
                                                           "cat, ещё, arch = (_text(os.path.join(SRC, n)) for n in (CATALOG, CATALOG, ARCHIVE))")]),
    ("недописанный каталог не перечитывается", "Б", K, [("for _ in range(20):", "for _ in range(1):")]),
    ("битый каталог сходит за целый", "В", K, [("if cat == ещё and _rows(cat) and", "if cat == ещё and cat is not None and")]),
    ("битый архив убранных сходит за целый", "В", K, [("(arch is None or _rows(arch) is not None)", "True")]),
    ("битый каталог валит копию исключением", "В", K, [('encoding="utf-8", errors="surrogateescape", newline="") as f:\n            return', 'encoding="utf-8", newline="") as f:\n            return')]),
    ("о пропавшем каталоге — ни слова", "В", K, [("    BAD.append(беда)\n", "")]),
    ("без каталога и база не копируется", "В", K, [("    BAD.append(беда)\n", "    sys.exit(беда)\n")]),
    ("каталог не читается — и база не копируется", "В", K, [("        except OSError as e:\n            беда = str(e)", "        except FileNotFoundError as e:\n            беда = str(e)")]),
    ("сбой не виден в коде выхода", "В", K, [("        if BAD:\n", "        if False:\n")]),
    ("зеркало не пишется — и база не копируется", "В", K, [("    except OSError as e:\n        BAD.append(f\"снимки", "    except ZeroDivisionError as e:\n        BAD.append(f\"снимки")]),
    ("зеркало не пишется — и молчок", "В", K, [("        BAD.append(f\"снимки позиций: {e}\")", "        pass")]),
    ("снимки совсем не зеркалятся", "Г", K, [("    mirror_items()\n    print", "    print")]),
    ("зеркалятся и снимки из репозитория", "Г", K, [('"p*_*.*"', '"p*.*"')]),
    ("недописанный снимок STAR зеркалится", "Г", K, [('if name in есть or name.endswith(".tmp"):', "if name in есть:")]),
    ("снимки копируются каждый час заново", "Г", K, [('if name in есть or name.endswith(".tmp"):', 'if name.endswith(".tmp"):')]),
    ("обрывок в зеркале считается снимком", "Г", K, [('есть = {f for f in os.listdir(ITEM_DIR) if not f.endswith(".tmp")}', "есть = set(os.listdir(ITEM_DIR))")]),
    ("обрыв оставляет в зеркале половину снимка", "Г", K, [('shutil.copyfile(src, dst + ".tmp")\n            except', "shutil.copyfile(src, dst)\n            except"),
                                                          ('            os.replace(dst + ".tmp", dst)       # обрыв', "            # обрыв")]),
    ("заменённый снимок уходит и из зеркала", "Г", K, [('        print(f"снимки позиций: было', '        for f in есть:\n            if not os.path.exists(os.path.join(SRC, "products", f)):\n                os.remove(os.path.join(ITEM_DIR, f))\n        print(f"снимки позиций: было')]),
    ("снимок исчез, пока копировали, — сбой", "Г", K, [("            except FileNotFoundError:\n                continue                        # заменили", "            except ZeroDivisionError:\n                continue                        # заменили")]),
    ("другой каталог заменяется без --yes", "Д", K, [('        if not yes:\n            sys.exit("ничего', '        if False:\n            sys.exit("ничего')]),
    ("прежний каталог не сохраняется", "Д", K, [("            _put(p, t)\n            print(f\"прежний", "            print(f\"прежний")]),
    ("каких позиций в копии нет, не сказано", "Д", K, [("_ids(было) - _ids(files)", "set()")]),
    ("архив, которого в копии не было, остаётся", "Д", K, [("        elif os.path.exists(p):\n            os.remove(p)", "        elif os.path.exists(p):\n            pass")]),
    ("права файла каталога теряются", "Д", K, [('        shutil.copymode(path, path + ".tmp")', "        pass")]),
    ("каталог пишется не разом", "Д", K, [('    os.replace(path + ".tmp", path)', '    shutil.copyfile(path + ".tmp", path)')]),
    ("снимки убранных позиций не возвращаются", "Д", K, [("for p in cat + arch\n", "for p in cat\n")]),
    ("из зеркала ждут и снимки репозитория", "Д", K, [(r"(p\d+_[^/?]+)", r"(p\d+[^/?]+)")]),
    ("снимки не возвращаются", "Д", K, [("        elif to:\n", "        elif False:\n")]),
    ("о пропавших снимках не сказано", "Д", K, [("    if нет:\n        sys.exit", "    if False:\n        sys.exit")]),
    ("снимок на месте, а его ищут в зеркале", "Д", K, [("        if to and os.path.exists(dst):\n            continue\n", "")]),
    ("просмотр кладёт каталог в текущую папку", "Д", K, [("    if to:\n        _replace(files, to, yes)", "    _replace(files, to or os.path.dirname(path), True)")]),
    ("из копии берётся файл с любым именем", "Д", K, [('if head["__file__"]["name"] in (CATALOG, ARCHIVE):', "if True:")]),
    ("ради каталога читается вся копия", "Д", K, [("            else:\n                break\n", "")]),
    ("--catalog вместе с --restore проходит", "Д", K, [("    if a.catalog and a.restore:", "    if False:")]),
    ("--to без --catalog снимает копию", "Д", K, [("    if a.to and not a.catalog:", "    if False:")]),
    ("битый каталог предлагают вернуть", "В", K, [("    if not cat or arch is None:", "    if False:")]),
    ("прежняя копия — «не читается»", "Е", K, [("    if not files:\n        sys.exit(", "    if False:\n        sys.exit(")]),
    ("строки каталога идут в счёт документов", "Е", K, [('            if head and "__file__" in head:\n                continue', '            if False:\n                continue')]),
    ("пробе подсказывают вернуть каталог на место", "Е", K, [('if a.into == "ambar" else ""', 'if True else ""')]),
    ("про каталог при возврате базы не напомнено", "Е", K, [("        if catalog_in(a.restore)[1]:", "        if False:")]),
    ("снимки в B2 не уходят", "Ж", Z, [("        send_products(a)\n", "        pass\n")]),
    ("архив снимков уходит каждый раз", "Ж", Z, [("    if any(f[", "    if False and any(f[")]),
    ("архив снимков не обновляется, и B2 его убирает", "Ж", Z, [(' and f["uploadTimestamp"] > свежее', "")]),
    ("архив обновляется, когда замок уже снят", "Ж", Z, [("REFRESH_DAYS = 25", "REFRESH_DAYS = 31")]),
    ("отпечаток — по числу снимков", "Ж", Z, [('"\\n".join(names).encode()', "str(len(names)).encode()")]),
    ("обрывок в зеркале уходит в архив", "Ж", Z, [('if not f.endswith(".tmp")) if', ") if")]),
    ("в архиве полные пути", "Ж", Z, [("t.add(os.path.join(PRODUCTS, name), arcname=name)", "t.add(os.path.join(PRODUCTS, name))")]),
    ("список — только первая страница", "Ж", Z, [("        if not start:\n            return out", "        if True:\n            return out")]),
    ("снимки не ушли, а отметка стоит", "Ж", Z, [("        send_products(a)\n", "        try:\n            send_products(a)\n        except OSError as e:\n            print(e)\n")]),
    ("--file тянет за собой и снимки", "Ж", Z, [("    if not args.file:\n        send", "    if True:\n        send")]),
    ("шифротекст остаётся на диске", "Ж", Z, [("            os.unlink(enc)", "            pass")]),
    ("файл уходит без замка", "Ж", Z, [('        "X-Bz-File-Retention-Mode": "compliance",\n', "")]),
    ("зависло — и сразу сдаётся", "З", Z, [("                if n == SHAKE_TRIES:", "                if True:")]),
    ("повтор сбрасывает начатый запрос", "З", Z, [("                    self.sock.close()\n                    self.sock = None", "                    self.close()")]),
    ("ответа ждёт столько же, сколько рукопожатия", "З", Z, [("        self.sock.settimeout(срок)", "        pass")]),
    ("попытки кончились — и дальше без соединения", "З", Z, [("                if n == SHAKE_TRIES:\n                    raise\n", "")]),
    ("программа ходит мимо повторов", "З", Z, [("_open = urllib.request.build_opener(_Https).open", "_open = urllib.request.build_opener().open")]),
)


def процесс(**среда):
    r = subprocess.run([sys.executable, __file__], capture_output=True, text=True, timeout=300,
                       env={**os.environ, "BACKUP_QUIET": "1", **среда})
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: {r.stderr.strip()[-300:]}"]}


def испорченный(папка, порча):
    имя, часть, файл_, замены = порча
    txt = (ROOT / "tools" / файл_).read_text(encoding="utf-8")
    for было, стало in замены:
        if txt.count(было) != 1:
            return порча, None, f"образец встречается {txt.count(было)} раз: {было[:60]}"
        txt = txt.replace(было, стало)
    try:
        compile(txt, файл_, "exec")
    except SyntaxError as e:
        return порча, None, f"испорченный код не разбирается: {e}"
    где = Path(tempfile.mkdtemp(dir=папка)); (где / файл_).write_text(txt, encoding="utf-8")
    return порча, процесс(BACKUP_PATCH=str(где), BACKUP_PARTS=часть), ""


def порчи():
    шапка(f"── Л. чуткость: порч {len(ПОРЧИ)} ──")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(min(6, os.cpu_count() or 2)) as ex:
        for (имя, часть, *_), о, беда in ex.map(lambda p: испорченный(папка, p), ПОРЧИ):
            if о is None:
                eq(f"Л порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not f.startswith("упал")]
            eq(f"Л {часть} ловит ({len(пунктом)}): {имя}", bool(пунктом) or о["провалы"][:1], True)
            eq(f"Л сценарий при этом цел: {имя}", [f for f in о["провалы"] if f.startswith("упал")][:1], [])


def сценарии(части):
    for ч in части:
        t0 = time.monotonic()
        try:
            ч()
        except Exception as e:                                   # noqa: BLE001
            if not ТИХО:
                import traceback; traceback.print_exc()
            FAIL.append(f"упал: {ч.__name__}: {type(e).__name__}: {e}")
        if "--время" in sys.argv:
            print(f"   {ч.__name__}: {time.monotonic() - t0:.1f} с", flush=True)


def main():
    if ТИХО:                                                     # прогон испорченной копии
        сценарии(ЧАСТИ[ч] for ч in os.environ.get("BACKUP_PARTS", "".join(ЧАСТИ)))
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    сценарии((*ЧАСТИ.values(), часть_к))
    eq("в сеть не ходил", В_СЕТЬ, [])
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'ВСЁ ВЕРНО' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
