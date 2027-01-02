"""Чаты сотрудников: сервер (пакет «AMBAR Team Messenger», 30 дек 2026).

Настоящее приложение (api_server.build_app) на базе в памяти. Вход — настоящей
подписью телеграма трёх ботов, запросы по HTTP, живые обновления — настоящим
сокетом звонков. Люди выдуманы, телеграм подменён: наружу не уходит ничего.

  А. вход: водитель, оператор, планшет, STAR; отвязан, уехал, закрыт вход, заблокирован;
  Б. кто кого видит — как в звонках; номеров телеграма нет ни в одном ответе;
  В. чат на двоих: один на пару, повтор отправки, правка, реакции, ответы, страницы;
  Г. группы: защищённых только приглашением, история с момента входа, кто управляет;
     фото и тема группы, жалоба на группу;
  Д. своё у каждого: закрепить, без звука, архив, убрать, очистить; тема личного чата — общая;
     своя запись о человеке (имя, заметка, фото) видна только записавшему;
  Е. папки: свои, по ссылке, карточкой в чате;
  Ж. поиск; З. файлы (размер снимка едет вместе с ним); И. голосовые (каждое сведено к одной громкости) и расшифровка;
  П. видеосообщения («кружки»): приняты с любой камеры, кадр не больше 480 точек, расшифрованы;
  Р. альбомы: от двух до десяти фото одной отправкой, повтор, обрыв, пересылка, удаление;
  Т. «Отмена» после «Удалить у всех»: возвращается всё, каким было, пока не вышел срок;
  К. живые обновления и «в сети»; Л. сообщение бота закрытому приложению;
  М. страница получает только то, что изменилось; Н. в журнале нет переписки;
  О. порчи: каждая ломает одно правило сервера. Испорченный файл лежит в своей папке
     и подменяет настоящий в отдельном процессе; поймана — только если провален пункт,
     а не упал сам прогон.

    python3 tools/test_team_api.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, base64, hashlib, hmac, json, os, re, struct, subprocess, sys, tempfile, time, urllib.parse, zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
if os.environ.get("TEAM_TEST_BROKEN"):                             # испорченные файлы — раньше настоящих
    sys.path.insert(0, os.environ["TEAM_TEST_BROKEN"])
import dotenv, dotenv.main                                         # noqa: E402
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False       # имена и ключи из .env тесту не нужны
for _k in ("AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "AMBAR_TEST_IDS", "AMBAR_TEST_OPERATOR_IDS", "PROMO_BOT_TOKEN",
           "AMBAR_GEO_BOT_TOKEN", "AMBAR_TEST_DRIVER_IDS", "CALL_KEY_ALIASES", "AMBAR_TEAM_INVITE_ONLY"):
    os.environ[_k] = ""
Т_ВОД, Т_ОПЕР, Т_STAR = "333:drv", "444:op", "555:own"
os.environ.update(MONGO_URI="", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test", DRIVER_BOT_TOKEN=Т_ВОД,
                  OPERATOR_BOT_TOKEN=Т_ОПЕР, AMBAR_OWNER_BOT_TOKEN=Т_STAR, AMBAR_OWNER_IDS="700001",
                  AMBAR_MANAGER_IDS="700002,700003", AMBAR_STAR_NAMES="700001:AMBAR,700002:Старший",
                  OPERATOR_IDS="700501,700502,700601,700700", AMBAR_OPERATOR_IDS="700501:Олеся,700502:Жанна",
                  AMBAR_DRIVER_IDS="Артём:700801,Богдан:700802,Виктор:700803,Денис:700805,Лев:700810",
                  DRIVER_WEBAPP_URL="https://x.test/driver", OPERATOR_WEBAPP_URL="https://x.test/operator",
                  OWNER_WEBAPP_URL="https://x.test/owner")
import logging                                                     # noqa: E402
from aiohttp.test_utils import TestClient, TestServer              # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import config_staff as staff                                       # noqa: E402
from config_offices import OFFICE_CODES                            # noqa: E402
СОСТАВ = [{"district": "jvc", "operator": "Олеся", "drivers": ["Артём", "Богдан"]},
          {"district": "tecom", "operator": "Олеся", "drivers": ["Виктор"]},
          {"district": "bbay", "operator": "Жанна", "drivers": ["Денис"]},
          {"district": "silicon", "operator": "Мирон", "drivers": ["Игнат"]},
          {"district": "alguses", "operator": "Мирон", "drivers": ["Лев"]}]
staff.DISTRICT_STAFF[:] = СОСТАВ
staff.SENIOR_OPERATORS[:] = [{"id": "savva", "name": "Савва", "telegram_id": 700503}]
staff.DEVICES[:] = [{"id": "tablet", "name": "Планшет операторов", "telegram_id": 700601}]
staff.DEVICE_BY_TG.clear(); staff.DEVICE_BY_TG.update({700601: staff.DEVICES[0]})
staff.DISPLAY_NAMES.clear()
staff._BASE_OPERATOR = {s["district"]: s["operator"] for s in СОСТАВ}
staff._CODE_DRIVERS = {s["district"]: list(s["drivers"]) for s in СОСТАВ}
staff._CODE_DRIVER_AT = {n: s["district"] for s in СОСТАВ for n in s["drivers"]}
staff._BASE_DRIVERS, staff._BASE_DRIVER_AT = dict(staff._CODE_DRIVERS), dict(staff._CODE_DRIVER_AT)
staff.SENIOR_BY_TG, staff.SENIOR_IDS = {}, ()
import api_server, call_routes as cr, db, driver_routes, operator_routes, support_stt      # noqa: E402
import team_core as tc, team_files as tf, team_routes as tr         # noqa: E402

ЛЮДИ = {"владелец": (700001, Т_STAR), "старший": (700002, Т_STAR), "менеджер": (700003, Т_STAR),
        "новый": (700004, Т_STAR), "чужой": (700999, Т_STAR),
        "олеся": (700501, Т_ОПЕР), "жанна": (700502, Т_ОПЕР), "планшет": (700601, Т_ОПЕР), "безымянный": (700700, Т_ОПЕР), "посторонний": (700998, Т_ОПЕР),
        "артём": (700801, Т_ВОД), "богдан": (700802, Т_ВОД), "виктор": (700803, Т_ВОД), "денис": (700805, Т_ВОД),
        "лев": (700810, Т_ВОД), "прохожий": (700899, Т_ВОД)}
КЛЮЧ = {"владелец": "star:700001", "старший": "star:700002", "менеджер": "star:700003", "новый": "star:700004",
        "олеся": "op:Олеся", "жанна": "op:Жанна", "мирон": "op:Мирон", "савва": "op:Савва", "артём": "drv:Артём",
        "богдан": "drv:Богдан", "виктор": "drv:Виктор", "денис": "drv:Денис", "лев": "drv:Лев", "игнат": "drv:Игнат"}
FAIL, ВСЕГО, ТИХО = [], [0], [False]
КЛ, БОТ, СТЁРТО, ОТВЕТЫ = [None], [], [], []


class Пусто(dict):
    """Чего в ответе нет — пусто, а не обрыв: порча должна провалить пункт."""
    def __missing__(self, k):
        return Пусто()


class Ряд(list):
    def __getitem__(self, i):
        try:
            return super().__getitem__(i)
        except IndexError:
            return Пусто()


def мягко(x):
    if isinstance(x, dict):
        return Пусто({k: мягко(v) for k, v in x.items()})
    return Ряд(мягко(v) for v in x) if isinstance(x, list) else x


class _Журнал(logging.Handler):
    def __init__(self):
        super().__init__()
        self.строки = []

    def emit(self, r):
        self.строки.append(r.getMessage())


ЖУРНАЛ = _Журнал()
logging.getLogger().handlers[:] = [ЖУРНАЛ]
logging.getLogger().setLevel(logging.DEBUG)


def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print("\n" + t)


# ── подпись и запросы ────────────────────────────────────────────────────────
def подпись(кто, назад=0):
    uid, токен = ЛЮДИ[кто]
    p = {"auth_date": str(int(time.time()) - назад), "user": json.dumps({"id": uid, "first_name": кто.title()})}
    ключ = hmac.new(b"WebAppData", токен.encode(), hashlib.sha256).digest()
    p["hash"] = hmac.new(ключ, "\n".join(f"{k}={v}" for k, v in sorted(p.items())).encode(), hashlib.sha256).hexdigest()
    return urllib.parse.urlencode(p)


def шапка(кто, как="", назад=0):
    h = {"Authorization": "tma " + подпись(кто, назад)}
    if как:
        h["X-Team-As"] = urllib.parse.quote(как)
    return h


async def зови(кто, путь, тело=None, как="", назад=0):
    async with КЛ[0].post("/api/team/" + путь, json=тело or {}, headers=шапка(кто, как, назад)) as r:
        d = await r.json()
        ОТВЕТЫ.append(d)
        return r.status, мягко(d)


async def дело(кто, op, **p):
    return await зови(кто, "action", {"op": op, **p})


async def код(кто, op, **p):
    return (await дело(кто, op, **p))[0]


async def чат(кто, op, **p):
    s, d = await дело(кто, op, **p)
    return d["room"] if s == 200 else f"отказ {s}: {d['error']}"


async def вид(кто, как=""):
    return (await зови(кто, "state", {}, как))[1]


async def комната(кто, rid):
    return next((r for r in (await вид(кто))["rooms"] or [] if r["id"] == rid), Пусто())


_N = [0]


async def пишу(кто, rid, text="", **p):
    _N[0] += 1
    s, d = await дело(кто, "send", room=rid, text=text, nonce=p.pop("nonce", f"n{_N[0]}"), **p)
    return (await комната(кто, rid))["messages"][-1] if s == 200 else Пусто(отказ=s, error=d["error"])


async def файл(кто, rid, name="заметка.txt", mime="text/plain", data=b"hello", voice=False, duration=0, round=None, **ещё):
    meta = {"room": rid, "name": name, "mime": mime, "voice": voice, "duration": duration, **ещё}
    if round is not None:                                          # видеосообщение («кружок»)
        meta["round"] = round
    meta = urllib.parse.quote(json.dumps(meta))
    async with КЛ[0].post("/api/team/upload", data=data, headers={**шапка(кто), "X-Team-File": meta,
                                                                   "Content-Type": "application/octet-stream"}) as r:
        return r.status, мягко(await r.json())


async def скачай(кто, fid):
    async with КЛ[0].get(f"/api/team/file/{fid}", headers=шапка(кто)) as r:
        return r.status, await r.read(), r.headers


def ид(кто):
    return tc.sid(КЛЮЧ[кто])


def тексты(r):
    return [m["text"] for m in r["messages"] or []]


async def тихо(секунд=0.0):
    """Дождаться рассылки, пущенной вдогонку ответу."""
    if секунд:
        await asyncio.sleep(секунд)
    for _ in range(40):
        ждут = [t for t in list(tr._TASKS) if not t.done()]
        if not ждут:
            return
        await asyncio.gather(*ждут, return_exceptions=True)


# ── мир ──────────────────────────────────────────────────────────────────────
async def _tg_send(token, chat_id, text, parse_mode="Markdown", reply_markup=None, reply_to_message_id=None):
    БОТ.append({"bot": token, "chat": chat_id, "text": text, "kb": reply_markup, "mid": 9000 + len(БОТ), "mode": parse_mode})
    return {"ok": True, "result": {"message_id": БОТ[-1]["mid"]}}


async def _tg_delete(token, chat, mid):
    СТЁРТО.append((token, chat, mid))


async def _tg_delete_many(token, chat, ids):
    СТЁРТО.extend((token, chat, mid) for mid in ids)
    return len(ids)


def _png(w=2, h=2):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\xd0\xa0\x40" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


_ЗВУК = {}


def звук(сек=2, вид="webm", сила=0.5):
    """Настоящая запись, собранная ffmpeg: тон полсекунды через полсекунды. wav — как после обрезки на странице."""
    if (сек, вид, сила) not in _ЗВУК:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "v." + {"wav8": "wav"}.get(вид, вид))
            кодек = {"m4a": ["-c:a", "aac", "-b:a", "32k", "-f", "mp4"], "wav": ["-c:a", "pcm_s16le", "-ar", "32000", "-ac", "1"],
                     "wav8": ["-c:a", "pcm_u8", "-ar", "32000", "-ac", "1"]}.get(вид, ["-c:a", "libopus", "-b:a", "32k"])
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"aevalsrc='{сила}*sin(440*2*PI*t)*gt(mod(t,1),0.5)':d={сек}", *кодек, p], check=True)
            _ЗВУК[(сек, вид, сила)] = open(p, "rb").read()
    return _ЗВУК[(сек, вид, сила)]


def кружок(сек=2, кадр=(240, 240), вид="mp4", со_звуком=True):
    """Настоящее видеосообщение, собранное ffmpeg: полосы и тихий тон. mp4 — как с айфона, webm — как с андроида."""
    ключ = ("кружок", сек, кадр, вид, со_звуком)
    if ключ not in _ЗВУК:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "r." + вид)
            картинка = (["-c:v", "libvpx", "-b:v", "150k", "-deadline", "realtime", "-cpu-used", "8"] if вид == "webm" else
                        ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p"])
            голос = (["-c:a", "libopus"] if вид == "webm" else ["-c:a", "aac"]) + ["-b:a", "32k"]
            тон = ["-f", "lavfi", "-i", f"aevalsrc='0.05*sin(440*2*PI*t)*gt(mod(t,1),0.5)':d={сек}"]
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={кадр[0]}x{кадр[1]}:r={10 if сек < 30 else 5}:d={сек}",
                            *(тон if со_звуком else []), *картинка, *(голос if со_звуком else []), p], check=True)
            _ЗВУК[ключ] = open(p, "rb").read()
    return _ЗВУК[ключ]


def _с_диска(данные, счёт):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.bin")
        with open(p, "wb") as f:
            f.write(данные if isinstance(данные, bytes) else b"")
        return счёт(p)


def ровно(данные):
    """Звук сведён к общей громкости (около −16 LUFS) — True; иначе то, что вышло."""
    def счёт(p):
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-map", "0:a:0", "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        m = re.search(r"I:\s+(-?[\d.]+) LUFS", r.stderr[r.stderr.rfind("Summary:"):])
        return float(m.group(1)) if m else "звука нет"
    вышло = _с_диска(данные, счёт)
    return True if isinstance(вышло, float) and -18.5 <= вышло <= -14.5 else вышло


def потоки(данные):
    """{вид потока: (кодек, ширина, высота)}."""
    def счёт(p):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height", "-of", "json", p],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        try:
            return {x["codec_type"]: (x["codec_name"], x.get("width"), x.get("height")) for x in json.loads(r.stdout)["streams"]}
        except (ValueError, KeyError):
            return {}
    return _с_диска(данные, счёт)


# Настоящий JPEG 8×8 — фото контакта и группы.
ФОТО = ("data:image/jpeg;base64,/9j/4AAQSkZJRgABAgAAAQABAAD//gAQTGF2YzYyLjExLjEwMAD/2wBDAAg+Pkk+SVVVVVVVVWRdZGhoaGRkZGRoaGhwcHCDg4NwcHBoaHBw"
        "fHyDg4+Tj4eHg4eTk5ubm7q6srLZ2eD/////xABLAAEBAAAAAAAAAAAAAAAAAAAABgEBAAAAAAAAAAAAAAAAAAAABhABAAAAAAAAAAAAAAAAAAAAABEBAAAAAAAAAAAA"
        "AAAAAAAAAP/AABEIAAgACAMBIgACEQADEQD/2gAMAwEAAhEDEQA/AJMArGX/2Q==")


def _фото(байты, начало="data:image/jpeg;base64,"):
    return начало + base64.b64encode(байты).decode()


НЕ_ФОТО = [(lambda: _фото(_png(), "data:image/png;base64,"), 400, "Нужно фото в формате JPEG"),
           (lambda: _фото(_png()), 400, "Некорректное фото"),                      # под видом JPEG — другое
           (lambda: ФОТО[:-4] + "!!!!", 400, "Некорректное фото"),
           (lambda: _фото(b"\xff\xd8\xff" + b"\0" * 30000 + b"\xff\xd9"), 413, "Слишком большое фото")]


def чел(d, кто):
    return next((u for u in d["users"] or [] if u["id"] == ид(кто)), Пусто())


async def мир():
    """Чистая база и настоящее приложение. → закрывалка."""
    db._db = AsyncMongoMockClient()["ambar_team"]
    for x in (tc._PEOPLE, tc._IDS, tc._PRES, tc._TAIL, tc._VER, tc._BACK, tr._DIRTY, tr._WAITING, cr._PEERS, cr._BY_KEY, cr._LAST_SEEN,
              cr._STAR_SEEN, БОТ, СТЁРТО, ОТВЕТЫ):
        x.clear()
    ЖУРНАЛ.строки.clear()
    staff.AWAY.clear()
    cr._NAMES_LOADED = True
    cr._STAR_SEEN[700003] = "Тимофей"
    cr._ROSTER_AT = tr._TOP["at"] = tr._STAFF["at"] = 0.0
    tmp = tempfile.TemporaryDirectory()
    tf.DIR = Path(tmp.name) / "team_private"
    tr.NOTICE_AFTER = 0.05
    tc.BACK_MS = 60                             # сколько ждём «Отмены»: настоящий срок — в части Т
    app = api_server.build_app()
    app.on_startup.clear(); app.on_cleanup.clear(); app.on_shutdown.clear()
    api_server._rate_limited = lambda *a, **k: False
    api_server.tg_send = _tg_send
    cr._tg_delete, api_server.tg_delete_many = _tg_delete, _tg_delete_many
    support_stt.available = lambda: ДВИЖОК["есть"]
    support_stt._engine = _движок
    ДВИЖОК.update(есть=False, ответы=[], слушал=0)
    await tc.ensure_indexes()
    await db._db.owner_managers.insert_one({"telegram_id": 700004, "name": "Роман", "blocked": False})
    await staff.sync(force=True)
    cl = TestClient(TestServer(app))
    await cl.start_server()
    КЛ[0] = cl
    await вид("владелец")                       # он видит всех — карточки людей заводятся на первом входе
    ОТВЕТЫ.clear()

    async def закрыть():
        await тихо()
        await cl.close()
        tmp.cleanup()
    return закрыть


ДВИЖОК = {}


async def _движок(pcm):
    """Вместо модели: что «услышал» движок — по очереди."""
    ДВИЖОК["слушал"] += 1
    ДВИЖОК.setdefault("секунд", []).append(len(pcm) / 32000)
    ДВИЖОК["разом"] = ДВИЖОК.get("разом", 0) + 1
    ДВИЖОК["больше"] = max(ДВИЖОК.get("больше", 0), ДВИЖОК["разом"])
    await asyncio.sleep(0)
    ДВИЖОК["разом"] -= 1
    r = ДВИЖОК["ответы"].pop(0) if ДВИЖОК["ответы"] else "Буду через десять минут"
    if isinstance(r, BaseException):
        raise r
    return r


# ── сценарии ─────────────────────────────────────────────────────────────────
async def вход():
    раздел("А. Вход")
    for кто, имя, роль in (("артём", "Артём", "driver"), ("олеся", "Олеся", "op"), ("владелец", "AMBAR", "owner"),
                           ("старший", "Старший", "star")):
        d = await вид(кто)
        я = next((u for u in d["users"] or [] if u["id"] == d["me"]), Пусто())
        eq(f"{кто}: свой профиль по подписи своего бота", (я["name"], я["role"], bool(я["staffCode"])), (имя, роль, True))
    eq("подписи нет — 401", (await КЛ[0].post("/api/team/state", json={})).status, 401)
    bad = {"Authorization": "tma " + подпись("артём").replace("%22id%22%3A+700801", "%22id%22%3A+700001")}
    eq("чужая подпись — 401", (await КЛ[0].post("/api/team/state", json={}, headers=bad)).status, 401)
    s, d = await зови("олеся", "state", назад=90000)
    eq("вчерашняя подпись оператора — 401 словами", (s, d["code"], d["error"]), (401, "unauthorized", tr.REOPEN))
    eq("не водитель и не из STAR — нет", ((await зови("прохожий", "state"))[0], (await зови("чужой", "state"))[0]), (403, 403))
    d = await вид("олеся", как="Жанна")
    eq("на своём телефоне оператор — это он сам, кем бы ни назвался", next(u["name"] for u in d["users"] if u["id"] == d["me"]), "Олеся")
    d = await вид("планшет", как="Мирон")
    eq("на планшете — тот, кто выбран", next(u["name"] for u in d["users"] if u["id"] == d["me"]), "Мирон")
    s, d = await зови("планшет", "state")
    eq("на планшете никто не выбран — чатов нет", (s, d["code"], "rooms" in d), (403, "no_person", False))
    eq("на планшете назвались не оператором — нет", (await зови("планшет", "state", {}, как="Артём"))[0], 403)
    eq("в панель пускают, а имени нет — личных чатов нет", (await зови("безымянный", "state"))[1]["code"], "no_person")
    s, d = await зови("посторонний", "state", {}, как="Олеся")
    eq("не из панели операторов — нет, кем бы ни назвался", (s, d["code"], "rooms" in d), (403, "forbidden", False))
    eq("менеджер из приложения входит", (await зови("новый", "state"))[0], 200)
    await db._db.owner_managers.update_one({"telegram_id": 700004}, {"$set": {"blocked": True}})
    eq("закрыли доступ — чаты закрыты той же минутой", (await зови("новый", "state"))[1]["code"], "blocked")
    rid = await чат("богдан", "direct", user=ид("олеся"))
    await пишу("богдан", rid, "я тут")
    await отвязать("Богдан", 700802)
    s, d = await зови("богдан", "state")
    eq("телефон отвязали — ответ тот же, по которому страница стирает своё", (s, d["error"], "rooms" in d), (403, "gone", False))
    eq("ни историю, ни отправку, ни поиск", [(await зови("богдан", п, т))[0] for п, т in
       (("history", {"room": rid, "before": 99}), ("action", {"op": "send", "room": rid, "text": "x", "nonce": "z"}), ("search", {"query": "тут"}))],
       [403, 403, 403])
    s, d = await зови("богдан", "state", назад=90000)
    eq("и по старой подписи — тоже «отвязан», а не просто отказ", (s, d["error"]), (403, "gone"))
    await db._db.fin_people.insert_one({"_id": "Виктор", "work": [{"from": "2026-01-01", "to": "2026-06-01"}]})
    await staff.sync(force=True)
    d = (await зови("виктор", "state"))[1]
    eq("уехал — закрыто, пока не вернётся", (d["error"], bool(d["since"])), ("away", True))


async def отвязать(имя, tid):
    await db._db.drivers.update_one({"name": имя}, {"$set": {"name": имя, "district": staff._CODE_DRIVER_AT[имя], "telegram_id": None}}, upsert=True)
    await db.drv_gone_add(tid, имя, "unlink")
    await staff.sync(force=True)


async def видимость():
    раздел("Б. Кто кого видит")
    имена = lambda d: {u["name"] for u in d["users"] or [] if u["id"] != d["me"] and not u["aside"]}
    а, о, в, с = await вид("артём"), await вид("олеся"), await вид("владелец"), await вид("старший")
    eq("водителю — операторы районов, старшие, все водители", имена(а),
       {"Олеся", "Жанна", "Мирон", "AMBAR", "Старший", "Богдан", "Виктор", "Денис", "Игнат", "Лев"})
    eq("менеджер без имени в настройках виден только владельцу", ["Тимофей" in имена(x) for x in (а, о, с, в)], [False, False, False, True])
    eq("водителю и оператору владелец — «старший», внутри STAR — владелец",
       [next(u["role"] for u in x["users"] if u["name"] == "AMBAR") for x in (а, о, с)], ["star", "star", "owner"])
    eq("район — кодом", [next(u["district"] for u in в["users"] if u["name"] == n) for n in ("Артём", "Денис", "Олеся")],
       [район("jvc"), район("bbay"), район("jvc") + " · " + район("tecom")])
    eq("планшета среди людей нет", any("Планшет" in u["name"] for x in (а, о, в) for u in x["users"]), False)
    eq("написать невидимому нельзя даже по id", await код("артём", "direct", user=ид("менеджер")), 403)
    eq("и позвать его в группу", await код("артём", "group", name="Тест", users=[ид("менеджер")]), 403)
    rid = await чат("менеджер", "direct", user=ид("артём"))
    await пишу("менеджер", rid, "Привет")
    а = await вид("артём")
    м = next((u for u in а["users"] if u["name"] == "Тимофей"), Пусто())
    eq("он написал сам — собеседник виден, но в контакты не встал", (м["aside"], имена(а) & {"Тимофей"}, тексты(а["rooms"][0])), (True, set(), ["Привет"]))
    eq("ответить ему можно", (await пишу("артём", rid, "Здравствуйте"))["text"], "Здравствуйте")
    eq("имя пользователя: своё — ставится, негодное — 400",
       [await код("артём", "username", value="Ёж_77"), await код("олеся", "username", value="a b"),
        await код("олеся", "username", value="xy")], [200, 400, 400])
    s, d = await дело("олеся", "username", value="@ёж_77")
    eq("занято — так и сказано, в каком бы регистре ни написали", (s, d["error"]), (409, "Это имя уже занято"))
    коды = [u["staffCode"] for u in (await вид("владелец"))["users"]]
    eq("код сотрудника у каждого свой, из шести цифр", (len(set(коды)) == len(коды), all(re.fullmatch(r"1\d{5}", k) for k in коды)), (True, True))


def район(d):
    return OFFICE_CODES[d]


async def вдвоём():
    раздел("В. Чат на двоих")
    пары = await asyncio.gather(*(чат(*(("артём", "direct") if i % 2 else ("олеся", "direct")),
                                       user=ид("олеся" if i % 2 else "артём")) for i in range(8)))
    eq("чат на пару один, кто бы и сколько раз ни открыл", len(set(пары)), 1)
    rid = пары[0]
    eq("сам с собой — нет", await код("артём", "direct", user=ид("артём")), 400)
    ответы = await asyncio.gather(*(дело("артём", "send", room=rid, text="Привет", nonce="один") for _ in range(4)))
    eq("повтор той же отправки не плодит сообщений", ([s for s, _ in ответы], тексты(await комната("олеся", rid))), ([200] * 4, ["Привет"]))
    eq("тот же ключ с другим текстом — 409", await код("артём", "send", room=rid, text="Другое", nonce="один"), 409)
    r = await комната("олеся", rid)
    a = r["messages"][0]
    eq("дошло: у получателя непрочитанное, у автора — нет", (r["unread"], (await комната("артём", rid))["unread"]), (1, 0))
    eq("пока не прочитано, автор это видит", (await комната("артём", rid))["read"][ид("олеся")], 0)
    await дело("олеся", "read", room=rid, id=a["id"])
    eq("прочитано — видят оба", ((await комната("артём", rid))["read"][ид("олеся")], (await комната("олеся", rid))["unread"]), (a["id"], 0))
    b = await пишу("олеся", rid, "Ответ", reply=a["id"])
    eq("ответ помнит, на что", b["reply"], a["id"])
    eq("чужое не изменить и не удалить", (await код("олеся", "edit", room=rid, id=a["id"], text="x"), await код("олеся", "delete", room=rid, id=a["id"])), (403, 403))
    await дело("артём", "edit", room=rid, id=a["id"], text="Исправил")
    m = (await комната("олеся", rid))["messages"][0]
    eq("правка видна обоим с пометкой", (m["text"], m["edited"]), ("Исправил", True))
    await asyncio.gather(*(дело("олеся", "react", room=rid, id=a["id"], emoji="❤️", active=True) for _ in range(4)))
    eq("двойное касание — одно сердце", (await комната("артём", rid))["messages"][0]["reactions"], {"❤️": [ид("олеся")]})
    await дело("олеся", "react", room=rid, id=a["id"], emoji="❤️")
    eq("повторное снимает", (await комната("артём", rid))["messages"][0]["reactions"], {})
    eq("вместо реакции — слово: нельзя", await код("олеся", "react", room=rid, id=a["id"], emoji="ок"), 400)
    await дело("олеся", "pin", room=rid, id=a["id"], active=True)
    eq("закреплено у обоих", [p["id"] for p in (await комната("артём", rid))["pins"]], [a["id"]])
    await дело("артём", "delete", room=rid, id=a["id"])
    r = await комната("олеся", rid)
    m = r["messages"][0]
    eq("удалено — ни текста, ни реакций, ни закрепа", (m["deleted"], m["text"], m["reactions"], r["pins"]), (True, "", {}, []))
    c = await пишу("артём", rid, "лишнее")
    было = ((await комната("олеся", rid))["unread"], await tc.badge(ид("олеся")))
    await дело("артём", "delete", room=rid, id=c["id"])
    eq("удалённое непрочитанным не числится: число на чате и на кнопке гаснет",
       (было, (await комната("олеся", rid))["unread"], await tc.badge(ид("олеся"))), ((1, 1), 0, 0))
    eq("ответить на удалённое нельзя", (await пишу("олеся", rid, "?", reply=c["id"]))["отказ"], 404)
    eq("пустое сообщение — 400, длинное — 400", (await код("артём", "send", room=rid, text="  ", nonce="p"),
                                                 await код("артём", "send", room=rid, text="я" * 4001, nonce="q")), (400, 400))
    for i in range(101):
        await дело("артём", "send", room=rid, text=f"№{i}", nonce=f"м{i}")
    r = await комната("олеся", rid)
    eq("на странице последние сто", (len(r["messages"]), r["unread"]), (100, 101))
    s, h = await зови("олеся", "history", {"room": rid, "before": r["messages"][0]["id"]})
    eq("старше — ещё страница", [m["text"] for m in h["messages"]], ["", "Ответ", "", "№0"])
    rev = r["historyRev"]
    await дело("олеся", "edit", room=rid, id=b["id"], text="Старое поправил")
    eq("правка старого меняет версию истории", (await комната("артём", rid))["historyRev"] != rev, True)
    eq("чужому чат не открыть", [await код("денис", op, room=rid, **p) for op, p in
       (("send", {"text": "x", "nonce": "1"}), ("read", {"id": b["id"]}), ("pinRoom", {"active": True}), ("leave", {}))] +
       [(await зови("денис", "history", {"room": rid, "before": 10 ** 6}))[0]], [403] * 5)
    staff.AWAY["Артём"] = "2026-12-01"; staff._refilter(); tr._STAFF["at"] = 0.0
    синк, staff.sync = staff.sync, _ничего
    try:
        d = await пишу("олеся", rid, "ты где?")
        eq("уехавшему не напишешь: он не прочтёт", (d["отказ"], d["error"]), (409, "Сейчас не в команде"))
        eq("а переписка с ним остаётся", (await комната("олеся", rid))["messages"][-1]["text"], "№100")
    finally:
        staff.sync = синк


async def _ничего(*a, **k):
    return None


async def группы():
    раздел("Г. Группы и приглашения")
    rid = await чат("олеся", "group", name="Смена", users=[ид("артём"), ид("денис"), ид("владелец"), ид("старший")])
    r = await комната("олеся", rid)
    eq("водители — сразу, люди из STAR — приглашением", ({*r["members"]}, {*r["pending"]}, r["owner"]),
       ({ид("олеся"), ид("артём"), ид("денис")}, {ид("владелец"), ид("старший")}, ид("олеся")))
    eq("ждущих видит только создатель", (await комната("артём", rid))["pending"], [])
    первое = await пишу("олеся", rid, "до входа")
    s = await вид("владелец")
    eq("у приглашённого — приглашение, а не чат", (s["rooms"], [(i["id"], i["name"], i["from"]) for i in s["invites"]]), ([], [(rid, "Смена", ид("олеся"))]))
    eq("приглашение входит в число на кнопке", await tc.badge(ид("владелец")), 1)
    eq("до ответа внутрь нельзя", [await код("владелец", "send", room=rid, text="x", nonce="1"), (await файл("владелец", rid))[0],
                                   (await зови("владелец", "history", {"room": rid, "before": 99}))[0]], [403, 403, 403])
    p = (await дело("владелец", "previewInvite", room=rid))[1]
    eq("но видно, куда зовут", (p["name"], p["members"], p["from"], [m["text"] for m in p["messages"]]), ("Смена", 3, ид("олеся"), ["до входа"]))
    eq("чужое приглашение не посмотреть", await код("виктор", "previewInvite", room=rid), 403)
    eq("принять за другого нельзя", await код("олеся", "accept", room=rid, user=ид("владелец")), 409)
    await дело("владелец", "accept", room=rid)
    r = await комната("владелец", rid)
    eq("вошёл — старого не видит", (r["messages"], r["unread"], r["since"][ид("владелец")]), ([], 0, первое["id"]))
    второе = await пишу("олеся", rid, "после", reply=первое["id"])
    r = await комната("владелец", rid)
    eq("видит новое, а цитату прежнего — нет", (тексты(r), r["messages"][0]["reply"]), (["после"], None))
    eq("отвечать на то, чего не видно, нельзя", (await пишу("владелец", rid, "?", reply=первое["id"]))["отказ"], 404)
    await дело("старший", "decline", room=rid)
    eq("отказался — приглашения нет", ((await комната("олеся", rid))["pending"], (await вид("старший"))["invites"]), ([], []))
    eq("не создатель не правит состав и название", [await код("артём", op, room=rid, **p) for op, p in
       (("rename", {"name": "x"}), ("add", {"users": [ид("лев")]}), ("remove", {"user": ид("денис")}))], [403] * 3)
    await дело("олеся", "add", room=rid, users=[ид("старший"), ид("лев")])
    eq("позвать снова можно", ((await комната("олеся", rid))["pending"], ид("лев") in (await комната("артём", rid))["members"]), ([ид("старший")], True))
    await дело("олеся", "remove", room=rid, user=ид("старший"))
    eq("отозвано — не войти", await код("старший", "accept", room=rid), 409)
    await дело("олеся", "remove", room=rid, user=ид("артём"))
    eq("исключили — чата нет", ((await комната("артём", rid)), await код("артём", "send", room=rid, text="x", nonce="2")), ({}, 403))
    await дело("олеся", "add", room=rid, users=[ид("артём")])
    eq("вернули — история с чистого листа", (await комната("артём", rid))["messages"], [])
    await дело("олеся", "add", room=rid, users=[ид("старший")])
    await дело("олеся", "leave", room=rid)
    r = await комната("денис", rid)
    eq("создатель вышел — управляет самый давний, приглашения отозваны", (r["owner"], r["pending"], await код("старший", "accept", room=rid)), (ид("денис"), [], 409))
    eq("и правда управляет", (await код("денис", "rename", room=rid, name="Ночь"), (await комната("лев", rid))["name"]), (200, "Ночь"))
    await дело("денис", "add", room=rid, users=[ид("старший")])
    staff.AWAY["Денис"] = "2026-12-01"; staff._refilter(); tr._STAFF["at"] = 0.0
    синк, staff.sync = staff.sync, _ничего
    try:
        r = await комната("владелец", rid)
        eq("управлявший уехал — следующий по старшинству, его в составе нет", (r["owner"], ид("денис") in r["members"]), (ид("владелец"), False))
        eq("приглашение уехавшего не действует", (await код("старший", "accept", room=rid), (await вид("старший"))["invites"]), (409, []))
        eq("новый управляющий правит", await код("владелец", "rename", room=rid, name="День"), 200)
    finally:
        staff.sync = синк
    await staff.sync(force=True)
    rid = await чат("владелец", "group", name="Своя", users=[ид("старший"), ид("олеся")])
    eq("и владелец ставит старшего только приглашением", (await комната("владелец", rid))["pending"], [ид("старший")])
    прежние, tr._ONLY = tr._ONLY, {700003}
    rid = await чат("олеся", "group", name="Точно", users=[ид("старший"), ид("владелец")])
    r = await комната("олеся", rid)
    eq("названы защищённые точно — остальные ставятся сразу, владелец — никогда", (ид("старший") in r["members"], r["pending"]), (True, [ид("владелец")]))
    tr._ONLY = прежние
    eq("группа из одного себя — нет; без имени — нет", (await код("олеся", "group", name="x", users=[ид("олеся")]), await код("олеся", "group", name=" ", users=[ид("лев")])), (400, 400))

    раздел("Г. Фото и тема группы, жалоба")
    g = await чат("олеся", "group", name="Смена B3", users=[ид("артём"), ид("лев"), ид("старший")])
    личный = await чат("олеся", "direct", user=ид("артём"))
    eq("фото группы ставит создатель вместе с названием — видят участники",
       (await код("олеся", "rename", room=g, name="Смена B3", picture=ФОТО), (await комната("артём", g))["picture"] == ФОТО,
        (await комната("лев", g))["name"]), (200, True, "Смена B3"))
    eq("назвали заново, фото в запросе нет — оно прежнее",
       (await код("олеся", "rename", room=g, name="Ночная B3"), (await комната("артём", g))["picture"] == ФОТО, (await комната("артём", g))["name"]),
       (200, True, "Ночная B3"))
    eq("участник не меняет ни название, ни фото",
       (await код("артём", "rename", room=g, name="Ночная B3", picture=""), (await комната("лев", g))["picture"] == ФОТО), (403, True))
    вышло = []
    for фото, *_ in НЕ_ФОТО:
        st, d = await дело("олеся", "rename", room=g, name="Другое", picture=фото())
        вышло.append((st, d["error"]))
    eq("фото группы — только небольшой настоящий JPEG", вышло, [(st, t) for _, st, t in НЕ_ФОТО])
    eq("с негодным фото и название не меняется", ((await комната("артём", g))["name"], (await комната("артём", g))["picture"] == ФОТО), ("Ночная B3", True))
    s = (await зови("артём", "state", {"pics": []}))[1]
    метка = str(next((r for r in s["rooms"] or [] if r["id"] == g), Пусто())["picture"])
    eq("странице, которая хранит фото, оно едет один раз, дальше — меткой",
       (re.fullmatch(r"#[0-9a-f]{20}", метка) is not None, s["pictures"] == {метка[1:]: ФОТО},
        (await зови("артём", "state", {"pics": [метка[1:]]}))[1]["pictures"], "pictures" in await вид("артём")), (True, True, {}, False))
    eq("у личного чата фото группы нет", "picture" in await комната("олеся", личный), False)
    eq("пустое фото — убрать", (await код("олеся", "rename", room=g, name="Ночная B3", picture=""), (await комната("артём", g))["picture"]), (200, ""))

    отказы = [(await дело("артём", "wallpaper", room=g, value=v)) for v in ("dusk", "photo")]
    eq("тему группы участник не меняет — ни общую, ни своё фото фоном", [(st, d["error"]) for st, d in отказы],
       [(403, "Тему группы может менять только администратор")] * 2)
    eq("создатель ставит тему — она у всех участников",
       (await код("олеся", "wallpaper", room=g, value="dusk"), [(await комната(к, g))["wallpaper"] for к in ("олеся", "артём", "лев")]),
       (200, ["dusk"] * 3))
    eq("своё фото фоном — только у него самого, у остальных тема прежняя",
       (await код("олеся", "wallpaper", room=g, value="photo"), [(await комната(к, g))["wallpaper"] for к in ("олеся", "артём", "лев")]),
       (200, ["photo", "dusk", "dusk"]))

    лишнее = await пишу("артём", g, "не туда")
    await пишу("лев", g, "по делу")
    await дело("артём", "delete", room=g, id=лишнее["id"])
    eq("удалённого в предпросмотре приглашения нет", [m["text"] for m in (await дело("старший", "previewInvite", room=g))[1]["messages"]], ["по делу"])

    до = (len((await комната("олеся", g))["messages"]), await tc.badge(ид("олеся")), await tc.badge(ид("лев")))
    st, d = await дело("артём", "reportGroup", room=g, reason="  спам в группе  ")
    жалобы = await db._db.team_reports.find({}).to_list(None)
    eq("жалоба на группу принята и лежит отдельно: какая группа, кто, причина",
       (st, d["room"], [(j["room"], j["name"], j["reporter"], j["reason"]) for j in жалобы]), (200, g, [(g, "Ночная B3", ид("артём"), "спам в группе")]))
    eq("в чат, в число на кнопке, в снимок и в поиск жалоба не попадает",
       ((len((await комната("олеся", g))["messages"]), await tc.badge(ид("олеся")), await tc.badge(ид("лев"))) == до,
        ["спам" in json.dumps(await вид(к), ensure_ascii=False) for к in ("олеся", "артём", "лев")],
        [(await зови(к, "search", {"query": "спам"}))[1]["hits"] for к in ("олеся", "артём")]), (True, [False] * 3, [[], []]))
    eq("без причины, с причиной длиннее пятисот знаков, не строкой — нет",
       [await код("артём", "reportGroup", room=g, **p) for p in ({"reason": "  "}, {"reason": "я" * 501}, {"reason": 5}, {})], [400] * 4)
    st, d = await дело("олеся", "reportGroup", room=личный, reason="x")
    eq("на личный чат не жалуются; не участник и приглашённый — тоже",
       ((st, d["error"]), await код("денис", "reportGroup", room=g, reason="x"), await код("старший", "reportGroup", room=g, reason="x")),
       ((403, "Пожаловаться можно только на группу"), 403, 403))
    await db._db.team_reports.insert_many([{"room": g, "name": "", "reporter": ид("артём"), "ts": tc.now() - i, "reason": "x"} for i in range(18)])
    st, d = await дело("артём", "reportGroup", room=g, reason="двадцатая"), await дело("артём", "reportGroup", room=g, reason="двадцать первая")
    eq("двадцать жалоб за сутки — можно, двадцать первая — нет", (st[0], d[0], d[1]["error"]), (200, 429, "Слишком много жалоб. Повторите позже"))
    eq("счёт у каждого свой", await код("лев", "reportGroup", room=g, reason="от другого"), 200)
    await db._db.team_reports.update_many({"reporter": ид("артём")}, {"$set": {"ts": tc.now() - 90_000_000}})
    eq("вчерашние жалобы в счёт не идут", await код("артём", "reportGroup", room=g, reason="на другой день"), 200)


async def фон_(rid):
    return [(await комната(к, rid))["wallpaper"] for к in ("олеся", "артём")]


async def запись(кто, о_ком, first="", last="", note="", **p):
    return await дело(кто, "editContact", user=ид(о_ком), first=first, last=last, note=note, **p)


async def контакты():
    раздел("Д. Своя запись о человеке")
    до = чел(await вид("олеся"), "артём")
    eq("своя запись о человеке: имя, фамилия, заметка", (await запись("олеся", "артём", " Тёма ", "Ночной", "звонить после шести"))[0], 200)
    мой = чел(await вид("олеся"), "артём")
    eq("у записавшего — своё имя, исходное рядом", (мой["name"], мой["originalName"], мой["contact"]),
       ("Тёма Ночной", "Артём", {"first": "Тёма", "last": "Ночной", "note": "звонить после шести", "picture": ""}))
    eq("роль, район, код и имя пользователя у человека прежние", [мой[k] == до[k] and bool(до[k]) for k in ("role", "district", "staffCode", "username")], [True] * 4)
    eq("остальные — и он сам — видят прежнее имя, записи у них нет",
       [(чел(d, "артём")["name"], "contact" in чел(d, "артём"), "originalName" in чел(d, "артём"))
        for d in [await вид(к) for к in ("лев", "артём", "владелец")]], [("Артём", False, False)] * 3)
    eq("фото контакта — тоже только у записавшего",
       ((await запись("олеся", "артём", "Тёма", picture=ФОТО))[0], чел(await вид("олеся"), "артём")["contact"]["picture"] == ФОТО,
        чел(await вид("олеся"), "артём")["name"], "contact" in чел(await вид("лев"), "артём")), (200, True, "Тёма", False))
    eq("поправили имя, фото в запросе нет — оно прежнее",
       ((await запись("олеся", "артём", "Артём Б."))[0], чел(await вид("олеся"), "артём")["contact"]["picture"] == ФОТО), (200, True))
    s = (await зови("олеся", "state", {"pics": []}))[1]
    метка = str(чел(s, "артём")["contact"]["picture"])
    eq("странице, которая хранит фото, оно едет один раз, дальше — меткой",
       (re.fullmatch(r"#[0-9a-f]{20}", метка) is not None, s["pictures"] == {метка[1:]: ФОТО},
        (await зови("олеся", "state", {"pics": [метка[1:]]}))[1]["pictures"], "pictures" in await вид("олеся")), (True, True, {}, False))
    вышло = []
    for фото, *_ in НЕ_ФОТО:
        st, d = await запись("олеся", "артём", "x", picture=фото())
        вышло.append((st, d["error"]))
    eq("фото контакта — только небольшой настоящий JPEG", вышло, [(st, t) for _, st, t in НЕ_ФОТО])
    eq("негодное фото записи не меняет", чел(await вид("олеся"), "артём")["name"], "Артём Б.")
    st, d = await запись("артём", "менеджер", "Кто")
    eq("о себе, о том, кого не видишь, с длинным именем или заметкой, без поля — нет",
       [(await запись("артём", "артём", "Я"))[0], (st, d["error"]), (await запись("олеся", "артём", "я" * 65))[0],
        (await запись("олеся", "артём", "Тёма", note="я" * 501))[0], await код("олеся", "editContact", user=ид("артём"), first="Тёма", last="")],
       [400, (404, "Нет в команде"), 400, 400, 400])
    eq("«Вернуть исходное имя»: всё пусто — записи нет",
       ((await запись("олеся", "артём", picture=""))[0], чел(await вид("олеся"), "артём")["name"], "contact" in чел(await вид("олеся"), "артём"),
        await db._db.team_contacts.count_documents({})), (200, "Артём", False, 0))


async def своё():
    раздел("Д. Своё у каждого")
    a = await чат("олеся", "direct", user=ид("артём"))
    b = await чат("олеся", "direct", user=ид("лев"))
    m1 = await пишу("артём", a, "раз")
    чужое = await комната("артём", a)
    await дело("олеся", "pinRoom", room=a, active=True)
    eq("закреплённый — первым", [r["id"] for r in (await вид("олеся"))["rooms"]], [a, b])
    for op, поле in (("muteRoom", "muted"), ("archiveRoom", "archived")):
        await дело("олеся", op, room=a, active=True)
        eq(f"{поле}: у себя — да, у собеседника — нет", ((await комната("олеся", a))[поле], (await комната("артём", a))[поле]), (True, False))
        eq(f"{поле}: число на кнопке этого чата не считает", await tc.badge(ид("олеся")), 0)
        await дело("олеся", op, room=a, active=False)
        eq(f"{поле}: вернули — снова считает", await tc.badge(ид("олеся")), 1)
    await дело("олеся", "markRoom", room=a, unread=False)
    eq("«прочитано» из списка — настоящее", (await комната("артём", a))["read"][ид("олеся")], m1["id"])
    await дело("олеся", "markRoom", room=a, unread=True)
    r = await комната("олеся", a)
    eq("«не прочитано» — своя пометка", (r["manualUnread"], r["unread"]), (True, 0))
    m2 = await пишу("артём", a, "два")
    await дело("олеся", "clearHistory", room=a, before=m1["id"])
    eq("очистила до границы — новое осталось, у собеседника всё на месте", (тексты(await комната("олеся", a)), тексты(await комната("артём", a))), (["два"], ["раз", "два"]))
    eq("чужую очистку не показываем", (await комната("артём", a))["since"][ид("олеся")], 0)
    eq("через очищенное не пройти", [await код("олеся", op, room=a, **p) for op, p in
       (("read", {"id": m1["id"]}), ("pin", {"id": m1["id"], "active": True}), ("react", {"id": m1["id"], "emoji": "👍"}),
        ("forward", {"ids": [m1["id"]], "to": [b], "nonce": "f"}))], [404] * 4)
    await дело("олеся", "hideRoom", room=a, before=m2["id"])
    r = await комната("олеся", a)
    eq("убрала чат — скрыт и пуст", (r["hidden"], r["messages"], r["pinnedAt"]), (True, [], 0))
    await пишу("артём", a, "три")
    r = await комната("олеся", a)
    eq("новое сообщение возвращает чат", (r["hidden"], тексты(r), r["unread"]), (False, ["три"], 1))
    await дело("олеся", "hideRoom", room=a, before=m2["id"])
    eq("пришло, пока подтверждала, — чат остаётся", (await комната("олеся", a))["hidden"], False)
    eq("тема личного чата — общая и из списка: поставила одна — видят оба",
       (await код("олеся", "wallpaper", room=a, value="lagoon"), await код("олеся", "wallpaper", room=a, value="url(x)"), await фон_(a)),
       (200, 400, ["lagoon", "lagoon"]))
    eq("ставит любой из двоих; «Любовь» в списке", (await код("артём", "wallpaper", room=a, value="love"), await фон_(a)), (200, ["love", "love"]))
    eq("тема — у этого чата, а не у всех чатов человека", (await комната("олеся", b))["wallpaper"], "default")
    eq("фото с телефона — фон только свой: у собеседника тема прежняя",
       (await код("олеся", "wallpaper", room=a, value="photo"), await фон_(a)), (200, ["photo", "love"]))
    eq("новая общая тема снимает и свой фон", (await код("артём", "wallpaper", room=a, value="midnight-day"), await фон_(a)),
       (200, ["midnight-day", "midnight-day"]))
    eq("«по умолчанию» убирает тему у обоих", (await код("олеся", "wallpaper", room=a, value="default"), await фон_(a)), (200, ["default", "default"]))
    c = await пишу("лев", b, "б")
    items = [{"room": a, "before": (await комната("олеся", a))["messages"][-1]["id"]}, {"room": b, "before": c["id"]}]
    до = await вид("олеся")
    eq("один негодный — не меняется ни один", (await код("олеся", "roomsAction", action="archive", items=items + [{"room": "нет", "before": 0}]),
       [r["archived"] for r in (await вид("олеся"))["rooms"]]), (403, [False, False]))
    await дело("олеся", "roomsAction", action="read", items=items)
    eq("прочитать выбранные разом", [r["unread"] for r in (await вид("олеся"))["rooms"]], [0, 0])
    eq("до этого были непрочитанные", sorted(r["unread"] for r in до["rooms"]), [1, 1])
    await дело("олеся", "roomsAction", action="hide", items=items)
    eq("убрать выбранные разом", [r["hidden"] for r in (await вид("олеся"))["rooms"]], [True, True])
    eq("открыть убранный чат заново", (await чат("олеся", "direct", user=ид("артём")), (await комната("олеся", a))["hidden"]), (a, False))
    await у_себя()
    await контакты()


async def у_себя():
    """«Удалить у меня»: сообщение пропадает у одного, у остальных остаётся."""
    g = await чат("олеся", "group", name="У себя", users=[ид("артём")])
    было = await tc.badge(ид("олеся"))
    m1, m2 = await пишу("артём", g, "чужое ёж"), await пишу("олеся", g, "своё")
    m3 = await пишу("артём", g, "ответ", reply=m1["id"])
    f = (await файл("артём", g))[1]["id"]
    m4 = await пишу("артём", g, file=f)
    await дело("артём", "pin", room=g, id=m1["id"], active=True)
    до = await комната("артём", g)
    eq("непрочитано всё чужое", ((await комната("олеся", g))["unread"], await tc.badge(ид("олеся")) - было), (3, 3))
    старое = await комната("олеся", g)
    eq("удалить у себя можно и своё, и чужое", await код("олеся", "deleteMine", room=g, ids=[m1["id"], m2["id"], m4["id"]]), 200)
    r = await комната("олеся", g)
    eq("у себя их нет", тексты(r), ["ответ"])
    eq("у остальных всё на месте", ((await комната("артём", g))["messages"], (await комната("артём", g))["v"]), (до["messages"], до["v"]))
    eq("страница узнаёт, что её копия устарела", r["v"] != старое["v"], True)
    eq("и непрочитанным удалённое не числится", (r["unread"], await tc.badge(ид("олеся")) - было), (1, 1))
    eq("цитата того, что удалила, пропала; у остальных — нет", (r["messages"][0]["reply"], (await комната("артём", g))["messages"][2]["reply"]), (None, m1["id"]))
    eq("закреплённое, которое удалила, — тоже", ([m["id"] for m in r["pins"]], [m["id"] for m in (await комната("артём", g))["pins"]]), ([], [m1["id"]]))
    eq("к удалённому у себя не подступиться", [await код("олеся", op, room=g, **p) for op, p in
       (("read", {"id": m4["id"]}), ("pin", {"id": m1["id"], "active": True}), ("react", {"id": m1["id"], "emoji": "👍"}),
        ("edit", {"id": m2["id"], "text": "x"}), ("delete", {"id": m2["id"]}), ("send", {"text": "x", "reply": m1["id"], "nonce": "у1"}),
        ("forward", {"ids": [m2["id"]], "to": [g], "nonce": "у2"}))], [404] * 7)
    eq("файл из него — тоже", ((await скачай("олеся", f))[0], (await скачай("артём", f))[0]), (404, 200))
    eq("и поиск его не находит", [len((await зови(кто, "search", {"query": "ёж"}))[1]["hits"]) for кто in ("олеся", "артём")], [0, 1])
    eq("повтор того же — не ошибка", await код("олеся", "deleteMine", room=g, ids=[m1["id"], m2["id"]]), 200)
    eq("ни одного, больше двадцати, чужой номер, чужой чат — нет",
       [await код("олеся", "deleteMine", room=g, ids=i) for i in ([], list(range(1, 22)), [10 ** 6], "все")]
       + [await код("лев", "deleteMine", room=g, ids=[m3["id"]])], [400, 400, 404, 400, 403])
    await дело("олеся", "hideRoom", room=g, before=0)
    eq("удалён не весь чат — убрать его нельзя незаметно: «ответ» не показали", (await комната("олеся", g))["hidden"], False)
    await дело("олеся", "deleteMine", room=g, ids=[m3["id"]])
    eq("удалила всё — чат пуст", ((await комната("олеся", g))["messages"], (await комната("олеся", g))["unread"]), ([], 0))
    await дело("олеся", "hideRoom", room=g, before=0)
    eq("и пустой убирается из списка", (await комната("олеся", g))["hidden"], True)
    d = await чат("олеся", "group", name="Сто тридцать", users=[ид("артём")])
    for i in range(130):
        await дело("артём", "send", room=d, text=f"т{i}", nonce=f"т{i}")
    r = await комната("олеся", d)
    eq("последняя сотня", (len(r["messages"]), тексты(r)[0], тексты(r)[-1]), (100, "т30", "т129"))
    await дело("олеся", "deleteMine", room=d, ids=[m["id"] for m in r["messages"][-3:]])
    s = await комната("олеся", d)
    eq("место удалённых занимают сообщения постарше", (len(s["messages"]), тексты(s)[0], тексты(s)[-1], s["historyRev"]), (100, "т27", "т126", r["historyRev"]))
    eq("и непрочитанные старше сотни считаются без них", (s["unread"], r["unread"]), (127, 130))
    _, h = await зови("олеся", "history", {"room": d, "before": s["messages"][0]["id"]})
    eq("выше — то, что выше", (len(h["messages"]), h["messages"][-1]["text"]), (27, "т26"))
    await дело("олеся", "deleteMine", room=d, ids=[h["messages"][-1]["id"]])
    eq("удалила старое — страница перечитает и его", ((await комната("олеся", d))["historyRev"] != s["historyRev"],
       (await зови("олеся", "history", {"room": d, "before": s["messages"][0]["id"]}))[1]["messages"][-1]["text"]), (True, "т25"))
    eq("а у собеседника ничего не менялось", (len((await зови("артём", "history", {"room": d, "before": s["messages"][0]["id"]}))[1]["messages"]),
       тексты(await комната("артём", d))[-1]), (27, "т129"))
    eq("и непрочитанных стало меньше на одно", (await комната("олеся", d))["unread"], 126)
    await дело("олеся", "markRoom", room=d, unread=False)
    eq("«прочитано» — по последнему, которое видно", (await комната("артём", d))["read"][ид("олеся")], s["messages"][-1]["id"])
    await дело("олеся", "clearHistory", room=d, before=s["messages"][-1]["id"])
    eq("очистила до последнего видимого — удалённое у себя не вернулось", тексты(await комната("олеся", d)), [])
    лично = next(m for m in (await db._db.team_rooms.find_one({"_id": d}))["members"] if m["u"] == ид("олеся"))
    eq("что ниже черты, больше не помним", len(лично["gone"]), 3)


async def папки():
    раздел("Е. Папки")
    s = await вид("олеся")
    eq("сначала «Личные» и «Группы»", ([(f["id"], f["name"]) for f in s["folders"]], s["folderVersion"]), ([("direct", "Личные"), ("group", "Группы")], 0))
    g1 = await чат("олеся", "group", name="Общая", users=[ид("артём")])
    g2 = await чат("олеся", "group", name="Другая", users=[ид("лев")])
    d1 = await чат("лев", "direct", user=ид("олеся"))
    await пишу("лев", d1, "мимо папки")
    своя = {"id": "f_1", "name": "Утро", "types": [], "include": [g1, g2], "exclude": [], "color": "green"}
    eq("сохранить", (await дело("олеся", "setFolders", version=0, folders=[своя]))[1]["folderVersion"], 1)
    eq("устаревшая версия — 409", await код("олеся", "setFolders", version=0, folders=[]), 409)
    eq("чужой чат в папку не положить", await код("артём", "setFolders", version=0, folders=[{**своя, "include": [g2]}]), 403)
    eq("цвет только из списка, папок не больше тридцати", (await код("олеся", "setFolders", version=1, folders=[{**своя, "color": "url(x)"}]),
       await код("олеся", "setFolders", version=1, folders=[{**своя, "id": f"f_{i}"} for i in range(31)])), (400, 400))
    await пишу("артём", g1, "новое")
    await дело("олеся", "folderAction", version=1, folder="f_1", action="mute")
    await дело("олеся", "folderAction", version=1, folder="f_1", action="read")
    r, мимо = await комната("олеся", g1), await комната("олеся", d1)
    eq("действие папки — на её чаты", (r["muted"], r["unread"]), (True, 0))
    eq("и только на её", (мимо["muted"], мимо["unread"]), (False, 1))
    ссылка = (await дело("олеся", "shareFolder", version=1, folder="f_1"))[1]["code"]
    p = (await дело("артём", "previewFolder", code=ссылка))[1]
    eq("по ссылке видны только общие группы", (p["folder"]["name"], p["folder"]["include"]), ("Утро", [g1]))
    в_базе = json.dumps(await db._db.team_shares.find({}).to_list(None), default=str)
    eq("самого кода в базе нет", ссылка in в_базе, False)
    m = await пишу("олеся", g1, folderCode=ссылка)
    eq("карточка в чате", (m["text"], m["folder"]["name"]), ("Папка «Утро»", "Утро"))
    к = (await комната("артём", g1))["messages"][-1]
    eq("получателю — свой номер копии, без кода и чужих чатов", (re.fullmatch(r"f_[0-9a-f]{32}", str(к["folder"]["id"])) is not None,
       ссылка in json.dumps(к), g2 in json.dumps(к)), (True, False, False))
    два = await asyncio.gather(*(дело("артём", "importFolder", room=g1, id=m["id"]) for _ in range(2)))
    s = await вид("артём")
    eq("добавить дважды — папка одна", ([x[1]["folderId"] for x in два], [f["name"] for f in s["folders"]]), ([к["folder"]["id"]] * 2, ["Личные", "Группы", "Утро"]))
    eq("карточку не переслать и не поправить", (await код("олеся", "forward", room=g1, ids=[m["id"]], to=[g2], nonce="q"),
                                                await код("олеся", "edit", room=g1, id=m["id"], text="x")), (403, 403))
    eq("чужой папкой не поделиться", await код("артём", "send", room=g1, folderCode=ссылка, nonce="ч"), 403)
    await дело("олеся", "setFolders", version=1, folders=[{**своя, "name": "Вечер"}])
    eq("набор изменился — прежний код не действует", await код("артём", "previewFolder", code=ссылка), 404)
    await дело("олеся", "setFolders", version=2, folders=[])
    eq("удалила все папки — первые две сами не возвращаются", (await вид("олеся"))["folders"], [])
    код2 = (await дело("артём", "shareFolder", version=1, folder="direct"))[1]["code"]
    настоящее, tc.now = tc.now, lambda: int(time.time() * 1000) + 8 * 86400_000
    eq("через неделю код протух", await код("олеся", "previewFolder", code=код2), 404)
    tc.now = настоящее


async def поиск():
    раздел("Ж. Поиск")
    g = await чат("олеся", "group", name="Поиск", users=[ид("артём"), ид("старший")])
    d = await чат("олеся", "direct", user=ид("артём"))
    a = await пишу("артём", g, "Ёлка [100%_.*]")
    await пишу("артём", g, "другое")
    b = await пишу("олеся", d, "ёлка [100%_.*] ещё")
    найти = lambda кто, q, **p: зови(кто, "search", {"query": q, **p})
    ids = lambda r: [h["id"] for h in r[1]["hits"] or []]
    eq("без учёта регистра, знаки — буквально, новые первыми", ids(await найти("олеся", "  ёЛкА [100%_.*]")), [b["id"], a["id"]])
    eq("точка — это точка", ids(await найти("олеся", "10.%")), [])
    eq("приглашённый не находит", ids(await найти("старший", "ёлка")), [])
    await дело("старший", "accept", room=g)
    eq("и войдя, старого не находит", ids(await найти("старший", "ёлка")), [])
    await дело("олеся", "archiveRoom", room=g, active=True)
    eq("только в архиве", ids(await найти("олеся", "ёлка", archivedOnly=True)), [a["id"]])
    await дело("артём", "edit", room=g, id=a["id"], text="сосна")
    eq("поправили — по-старому не находится, по-новому — да", (ids(await найти("олеся", "ёлка")), ids(await найти("олеся", "сосна"))), ([b["id"]], [a["id"]]))
    await дело("артём", "delete", room=g, id=a["id"])
    eq("удалённое не находится", ids(await найти("олеся", "сосна")), [])
    for i in range(42):
        await дело("артём", "send", room=d, text=f"счёт {i}", nonce=f"с{i}")
    s, r = await найти("олеся", "счёт")
    s2, r2 = await найти("олеся", "счёт", before=r["next"])
    eq("страницами по сорок", (len(r["hits"]), len(r2["hits"]), r2["next"]), (40, 2, None))
    eq("пустой и слишком длинный запрос — 400", ((await найти("олеся", " "))[0], (await найти("олеся", "я" * 161))[0], (await найти("олеся", "x", before=False))[0]), (400, 400, 400))


async def файлы():
    раздел("З. Файлы")
    g = await чат("олеся", "group", name="Файлы", users=[ид("артём"), ид("старший")])
    s, f = await файл("артём", g, "схема.png", "image/png", _png())
    eq("загружен, но пока не отправлен — не открыть никому", (s, (await скачай("артём", f["id"]))[0]), (200, 404))
    eq("чужую загрузку не отправить", (await пишу("олеся", g, file=f["id"]))["отказ"], 409)
    m = await пишу("артём", g, "смотри", file=f["id"])
    eq("в сообщении — имя, тип, размер", (m["file"]["name"], m["file"]["mime"], m["file"]["size"]), ("схема.png", "image/png", len(_png())))
    s, тело, h = await скачай("олеся", f["id"])
    eq("участник открывает ровно те байты", (s, тело == _png()), (200, True))
    eq("отдаётся вложением и не кэшируется", ("attachment" in h["Content-Disposition"], h["Cache-Control"], h["X-Content-Type-Options"]), (True, "private, no-store", "nosniff"))
    eq("посторонний и приглашённый — нет", ((await скачай("денис", f["id"]))[0], (await скачай("старший", f["id"]))[0]), (404, 404))
    eq("второй раз тот же файл не прикрепить", (await пишу("артём", g, file=f["id"]))["отказ"], 409)
    плохие = [("x.svg", "image/svg+xml", b"<svg/>"), ("x.html", "text/html", b"<b>"), ("x.png", "image/png", b"<html>"),
              ("../x.txt", "text/plain", b"a"), ("x.txt", "text/plain", b"\xff\xfe\x00"), ("x.pdf", "application/pdf", b"MZ")]
    eq("тип — по содержимому, а не по названию", [(await файл("артём", g, n, t, d))[0] for n, t, d in плохие], [415, 415, 415, 400, 415, 415])
    eq("пустой — 413, больше десяти мегабайт — 413", ((await файл("артём", g, data=b""))[0], (await файл("артём", g, data=b"a" * (10 * 1024 * 1024 + 1)))[0]), (413, 413))
    eq("типа телефон не назвал — смотрим на имя", (await файл("артём", g, "акт.pdf", "", b"%PDF-1.4 x"))[0], 200)
    eq("не участнику не загрузить", (await файл("денис", g))[0], 403)
    d = await чат("олеся", "direct", user=ид("лев"))
    чужой = await чат("денис", "direct", user=ид("лев"))
    eq("в чат, где тебя нет, не переслать", (await код("олеся", "forward", room=g, ids=[m["id"]], to=[чужой], nonce="ч"),
                                              (await комната("лев", чужой))["messages"]), (403, []))
    await дело("олеся", "forward", room=g, ids=[m["id"]], to=[d], nonce="к")
    await дело("олеся", "forward", room=g, ids=[m["id"]], to=[d], nonce="к")
    к = (await комната("лев", d))["messages"]
    eq("переслано один раз, с пометкой, без следа источника", (len(к), к[0]["forwarded"], к[0]["file"]["id"] != f["id"], g in json.dumps(к)), (1, True, True, False))
    eq("получатель открывает свою копию, но не исходный файл", ((await скачай("лев", к[0]["file"]["id"]))[1] == _png(), (await скачай("лев", f["id"]))[0]), (True, 404))
    await дело("артём", "delete", room=g, id=m["id"])
    await тихо()                                 # срок вернуть вышел, за байтами зашли
    eq("удалили исходное — копия жива", ((await скачай("олеся", f["id"]))[0], (await скачай("лев", к[0]["file"]["id"]))[0]), (404, 200))
    лежит = lambda: sorted(p.name for p in tf.DIR.iterdir())
    было = len(лежит())
    await дело("олеся", "delete", room=d, id=к[0]["id"])
    await тихо()
    eq("удалили последнюю — байтов на диске нет", было - len(лежит()), 1)
    своя = await чат("артём", "group", name="На час", users=[ид("олеся")])
    await файл("артём", своя, "черновик.txt")
    было = len(лежит())
    await дело("артём", "leave", room=своя)
    eq("вышел из группы — неотправленное стёрто", было - len(лежит()), 1)
    eq("каталог наружу не раздаётся",
       [(await КЛ[0].get(п)).status for п in ("/team_private/", "/team_private/" + (лежит() or ["x"])[0])], [404, 404])
    настоящее, tc.now = tc.now, lambda: int(time.time() * 1000) + 40 * 60_000
    await tr._sweep()
    tc.now = настоящее
    eq("неотправленное через полчаса убирается", (await db._db.team_files.count_documents({"msg": None}), len(лежит())), (0, 0))
    размер = lambda f: (f.get("w"), f.get("h"))
    m = await пишу("артём", g, file=(await файл("артём", g, "схема.png", "image/png", _png(), w=1200, h=800))[1]["id"])
    await дело("олеся", "forward", room=g, ids=[m["id"]], to=[d], nonce="размер")
    eq("размер снимка едет вместе с ним — и в пересланной копии, и в истории", (размер(m["file"]), размер((await комната("лев", d))["messages"][-1]["file"])),
       ((1200, 800), (1200, 800)))
    негодные = [{}, {"w": 1200}, {"h": 800}, {"w": 0, "h": 800}, {"w": -5, "h": 800}, {"w": 1200, "h": 20001}, {"w": 1200.5, "h": 800}, {"w": True, "h": True},
                {"w": "1200", "h": "800"}, {"w": None, "h": None}, {"w": [1], "h": {}}]
    вышло = []
    for р in негодные:
        s, f = await файл("артём", g, "схема.png", "image/png", _png(), **р)
        m = await пишу("артём", g, file=f["id"])
        вышло.append((s, "w" in m["file"] or "h" in m["file"]))
    eq("размера не прислали или он негодный — снимок принят и без него", вышло, [(200, False)] * len(негодные))
    s, f = await файл("артём", g, "схема.png", "image/png", _png(), w=20000, h=1)
    eq("самый большой размер — двадцать тысяч точек", размер((await пишу("артём", g, file=f["id"]))["file"]), (20000, 1))
    await файлами(g, d)


async def файлами(g, d):
    """Снимок файлом, посланное раньше — ещё раз, и список того, что посылали."""
    послать = lambda кто, rid, *ф, **п: файл(кто, rid, *ф, **п)
    s, f = await послать("артём", g, "план.png", "image/png", _png(), doc=True)
    снимок = await пишу("артём", g, "чертёж", file=f["id"])
    eq("снимок послан файлом — так и помечен, а обычный — нет",
       (снимок["file"]["doc"], "doc" in (await пишу("артём", g, file=(await послать("артём", g, "вид.png", "image/png", _png(3)))[1]["id"]))["file"]),
       (True, False))
    await дело("олеся", "forward", room=g, ids=[снимок["id"]], to=[d], nonce="доком")
    eq("и в пересланном, и в найденном он остаётся файлом",
       ((await комната("лев", d))["messages"][-1]["file"]["doc"],
        [h["file"].get("doc") for h in (await зови("олеся", "search", {"query": "чертёж"}))[1]["hits"] or []][:1]), (True, [True]))
    s, f = await послать("артём", g, "план.png", "image/png", _png(), doc=True)
    s2, f2 = await послать("артём", g, "вид.png", "image/png", _png(3))
    eq("в альбом посланное файлом не берём", (await пишу("артём", g, files=[f["id"], f2["id"]]))["отказ"], 415)
    акт = (await послать("артём", g, "акт.pdf", "application/pdf", b"%PDF-1.4 1", doc=True))[1]["id"]
    eq("у бумаги этой пометки нет: она и так файл", "doc" in (await пишу("артём", g, file=акт))["file"], False)
    голосовое = (await послать("артём", g, "voice.webm", "audio/webm", звук(1), True, 1, doc=True))[1]["id"]
    eq("и у голосового нет", "doc" in (await пишу("артём", g, file=голосовое))["file"], False)

    было = len(list(tf.DIR.iterdir()))
    ещё = await пишу("артём", g, "снова", again=акт)
    eq("посланное раньше уходит ещё раз без загрузки: имя новое, байты те же",
       (ещё["text"], ещё["file"]["name"], ещё["file"]["id"] != акт, (await скачай("олеся", ещё["file"]["id"]))[1], len(list(tf.DIR.iterdir())) - было),
       ("снова", "акт.pdf", True, b"%PDF-1.4 1", 0))
    прежде = len((await комната("артём", g))["messages"])
    await дело("артём", "send", room=g, text="", nonce="раз", again=акт)
    eq("повтор после обрыва — одно сообщение, другое под тем же именем — 409",
       (await код("артём", "send", room=g, text="", nonce="раз", again=акт), await код("артём", "send", room=g, text="", nonce="раз", again=снимок["file"]["id"]),
        len((await комната("артём", g))["messages"]) - прежде), (200, 409, 1))
    eq("чужое, которого не видишь, ещё раз не послать; голосовое — тоже",
       (await код("денис", "send", room=await чат("денис", "direct", user=ид("лев")), text="", nonce="чуж", again=акт),
        await код("артём", "send", room=g, text="", nonce="гол", again=голосовое),
        await код("артём", "send", room=g, text="", nonce="нет", again="х" * 20),
        await код("артём", "send", room=g, text="", nonce="оба", again=акт, file=f["id"])), (404, 400, 404, 400))

    песня = (await послать("артём", g, "песня.m4a", "audio/mp4", звук(1, "m4a")))[1]["id"]
    await пишу("артём", g, file=песня)
    полка = lambda кто: зови(кто, "action", {"op": "myFiles"})
    имена = lambda r, где="files": [x["name"] for x in r[1][где] or []]
    своё = await полка("артём")
    eq("под скрепкой — посланное самим, новое сверху, без повторов: бумаги и снимки файлом", имена(своё), ["акт.pdf", "план.png"])
    eq("у другого — своё: чужих бумаг из общих чатов там нет", имена(await полка("олеся")), ["план.png"])
    eq("у каждого — чем назвать, сколько весит, когда", sorted(своё[1]["files"][1]), ["doc", "id", "mime", "name", "size", "ts"])
    eq("музыка — из всех чатов, чья бы ни была; голосовых и картинок там нет", (имена(своё, "audio"), имена(await полка("олеся"), "audio"), имена(await полка("денис"), "audio")),
       (["песня.m4a"], ["песня.m4a"], []))
    eq("что из этого списка — то и уходит", (await пишу("артём", g, again=своё[1]["files"][0]["id"]))["file"]["name"], "акт.pdf")
    await дело("олеся", "clearHistory", room=g, before=(await комната("олеся", g))["messages"][-1]["id"])
    eq("очистил переписку — её музыки под скрепкой нет", имена(await полка("олеся"), "audio"), [])


async def голос():
    раздел("И. Голосовые")
    d = await чат("олеся", "direct", user=ид("артём"))
    s, f = await файл("артём", d, "voice.webm", "audio/webm", звук(2), True, 99)
    eq("длительность — по звуку, а не со слов страницы", (s, round(f["duration"])), (200, 2))
    eq("рисунок — сто столбиков от 2 до 16, тише там, где тишина", (len(f["waveform"]), min(f["waveform"]), max(f["waveform"])), (100, 2, 16))
    m = await пишу("артём", d, file=f["id"])
    eq("расшифровки на машине нет — так и сказано", (m["file"]["voice"], m["file"]["asr"], m["file"]["mime"]), (True, "off", "audio/mp4"))
    тело = (await скачай("олеся", f["id"]))[1]
    eq("запись с андроида приведена к виду, который играет айфон", тело[4:8], b"ftyp")
    s, f2 = await файл("олеся", d, "voice.m4a", "audio/mp4", звук(1, "m4a"), True, 1)
    m2 = await пишу("олеся", d, file=f2["id"])
    айфон = (await скачай("артём", f2["id"]))[1]
    eq("запись с айфона (уже в AAC) тоже сводится: файл другой, вид тот же",
       (айфон != звук(1, "m4a"), айфон[4:8], m2["file"]["mime"], m2["file"]["name"]), (True, b"ftyp", "audio/mp4", "voice.m4a"))
    тихая = (await файл("артём", d, "voice.webm", "audio/webm", звук(2, сила=0.004), True, 2))[1]
    await пишу("артём", d, file=тихая["id"])
    eq("громкость у голосовых одна, какой бы ни пришла запись: с андроида, с айфона, тихая",
       ([ровно(x) for x in (звук(2), звук(1, "m4a"), звук(2, сила=0.004))] == [True] * 3,
        [ровно(x) for x in (тело, айфон, (await скачай("олеся", тихая["id"]))[1])]), (False, [True] * 3))
    eq("рисунок тихой записи — в полный рост, а не ровная линия", (min(тихая["waveform"] or [0]), max(тихая["waveform"] or [0])), (2, 16))
    s, f6 = await файл("артём", d, "voice.wav", "audio/wav", звук(1, "wav"), True, 1)
    m6 = await пишу("артём", d, file=f6["id"])
    wav = (await скачай("олеся", f6["id"]))[1]
    eq("запись после обрезки (WAV) принята и приведена к тому же виду", (s, m6["file"]["mime"], m6["file"]["name"], wav[4:8], ровно(wav)),
       (200, "audio/mp4", "voice.m4a", b"ftyp", True))
    eq("WAV не в 16 бит — нет", (await файл("артём", d, "voice.wav", "audio/wav", звук(1, "wav8"), True, 1))[0], 415)
    eq("не звук и слишком длинная — нет", ((await файл("артём", d, "v.webm", "audio/webm", b"\x1aE\xdf\xa3" + b"x" * 99, True, 2))[0],
       (await файл("артём", d, "v.webm", "audio/webm", звук(125), True, 100))[0]), (415, 400))
    ДВИЖОК.update(есть=True, ответы=["Еду, буду через пять минут"], секунд=[])
    f3 = (await файл("артём", d, "voice.webm", "audio/webm", звук(2), True, 2))[1]
    eq("пока не отправлено — в очередь не встаёт", await tr._voice_once(), False)
    m3 = await пишу("артём", d, file=f3["id"])
    лев = await чат("олеся", "direct", user=ид("лев"))
    await дело("олеся", "forward", room=d, ids=[m3["id"]], to=[лев], nonce="г")
    eq("отправлено — ждёт расшифровки", (m3["file"]["asr"], await tr._voice_once()), ("queued", True))
    eq("текст встал у обоих и в пересланной копии", [(await комната(к, r))["messages"][-1]["file"]["transcript"] for к, r in (("олеся", d), ("артём", d), ("лев", лев))],
       ["Еду, буду через пять минут"] * 3)
    eq("слушали один раз; по словам из записи её находят", (ДВИЖОК["слушал"], [h["id"] for h in (await зови("артём", "search", {"query": "пять минут"}))[1]["hits"]]), (1, [m3["id"]]))
    ДВИЖОК["ответы"] = [support_stt.Busy("x"), "со второго раза"]
    m4 = await пишу("артём", d, file=(await файл("артём", d, "v.webm", "audio/webm", звук(1), True, 1))[1]["id"])
    await tr._voice_once()
    eq("движок занят — ждём и пробуем снова", ((await комната("артём", d))["messages"][-1]["file"]["asr"], await tr._voice_once()), ("queued", False))
    await db._db.team_files.update_many({}, {"$set": {"next": 0}})
    await tr._voice_once()
    eq("со второй попытки", (await комната("артём", d))["messages"][-1]["file"]["transcript"], "со второго раза")
    ДВИЖОК.update(ответы=["первая часть", "вторая часть"], секунд=[])
    await пишу("артём", d, file=(await файл("артём", d, "v.webm", "audio/webm", звук(100), True, 100))[1]["id"])
    await tr._voice_once()
    eq("дольше минуты — двумя частями, обе не длиннее минуты, текст целиком", ((await комната("артём", d))["messages"][-1]["file"]["transcript"],
       len(ДВИЖОК["секунд"]), max(ДВИЖОК["секунд"]) <= 60, round(sum(ДВИЖОК["секунд"]))), ("первая часть вторая часть", 2, True, 100))
    ДВИЖОК.update(ответы=[], разом=0, больше=0)
    await asyncio.gather(*(support_stt.read(b"\0" * 32000) for _ in range(3)))
    eq("движок один на чаты и поддержку: записи читает по одной", ДВИЖОК["больше"], 1)
    ДВИЖОК["ответы"] = [""]
    m5 = await пишу("артём", d, file=(await файл("артём", d, "v.webm", "audio/webm", звук(1), True, 1))[1]["id"])
    await дело("артём", "delete", room=d, id=m5["id"])
    eq("удалили до расшифровки — читать нечего", await tr._voice_once(), False)
    await прослушано()


async def прослушано():
    """Точка у длительности: сообщение прочитано, а слушать его не слушали."""
    d = await чат("лев", "direct", user=ид("олеся"))
    прежние = {m["id"] for m in (await комната("лев", d))["messages"] or []}
    async def шлю(кто, rid, *что, **p):
        return (await пишу(кто, rid, file=(await файл(кто, rid, *что, **p))[1]["id"]))["id"]
    async def точки(rid, *кто):
        return [[m["id"] for m in (await комната(к, rid))["messages"] or [] if m["unheard"] and m["id"] not in прежние] for к in кто]
    гс, кр = ("voice.webm", "audio/webm", звук(1), True, 1), ("round.mp4", "video/mp4", кружок(1))
    m = await шлю("лев", d, *гс)
    await дело("олеся", "read", room=d, id=m)
    eq("прочитали, но не слушали — точка у обоих", await точки(d, "лев", "олеся"), [[m], [m]])
    eq("автор слушает сам себя — точка остаётся", (await код("лев", "heard", room=d, id=m), await точки(d, "лев", "олеся")), (200, [[m], [m]]))
    eq("послушали — погасла у обоих, повтор ничего не меняет",
       ([await код("олеся", "heard", room=d, id=m) for _ in "12"], await точки(d, "лев", "олеся"),
        (await db._db.team_messages.find_one({"_id": m}))["heard"]), ([200, 200], [[], []], [ид("олеся")]))
    к = await шлю("олеся", d, *кр, round=True)
    await шлю("олеся", d, *кр)
    await пишу("олеся", d, "просто слова")
    eq("у кружка точка такая же, у обычного видео и у текста её нет", await точки(d, "лев", "олеся"), [[к], [к]])
    g = await чат("олеся", "group", name="Голоса", users=[ид("артём"), ид("лев")])
    for кто in ("артём", "лев"):
        await дело(кто, "accept", room=g)
    m2 = await шлю("олеся", g, *гс)
    await дело("лев", "heard", room=g, id=m2)
    eq("в группе послушал один — у автора погасла, у остальных стоит", await точки(g, "олеся", "лев", "артём"), [[], [], [m2]])
    eq("посторонний чужую точку не гасит, и чужим номером — тоже",
       (await код("денис", "heard", room=d, id=к), await код("артём", "heard", room=g, id=к), await точки(d, "олеся")), (403, 404, [[к]]))
    await дело("олеся", "forward", room=d, ids=[m], to=[g], nonce="точка")
    копия = (await комната("артём", g))["messages"][-1]["id"]
    eq("пересланное ещё никто не слушал — точка снова есть", await точки(g, "артём", "олеся"), [[m2, копия], [копия]])
    await db._db.team_messages.update_one({"_id": копия}, {"$unset": {"heard": ""}})
    tc._stale(g)
    eq("у сообщений, посланных до этой правки, точки нет", (await точки(g, "олеся"), await код("артём", "heard", room=g, id=копия)), ([[]], 200))
    eq("кто слушал — наружу не отдаём", [k for r in (await вид("олеся"))["rooms"] for x in r["messages"] or [] for k in x if "heard" in k and k != "unheard"], [])


async def кружки():
    раздел("П. Видеосообщения")
    d = await чат("олеся", "direct", user=ид("артём"))
    ДВИЖОК.update(есть=True, ответы=["Тут течёт крыша"], слушал=0)
    s, f = await файл("артём", d, "round.webm", "video/webm", кружок(2, вид="webm"), duration=99, round=True)
    eq("кружок принят: длительность — по кадрам, а не со слов страницы; рисунка громкости нет",
       (s, f["duration"] and round(f["duration"]), "waveform" in f), (200, 2, False))
    m = await пишу("артём", d, "смотри кружок", file=f["id"])
    eq("в истории он кружок, а не голосовое и не файл", (m["file"]["round"], m["file"]["voice"], m["file"]["mime"], m["file"]["name"]),
       (True, False, "video/mp4", "round.mp4"))
    eq("кружок отправлен — ждёт расшифровки, как и голосовое", (m["file"]["asr"], m["file"]["transcript"], await tr._voice_once(), ДВИЖОК["слушал"]), ("queued", "", True, 1))
    eq("текст кружка встал у обоих, и по словам из него кружок находят",
       ([(await комната(к, d))["messages"][-1]["file"]["transcript"] for к in ("олеся", "артём")],
        [(h["id"], h["file"]["transcript"], h["file"]["asr"]) for h in (await зови("олеся", "search", {"query": "течёт крыша"}))[1]["hits"] or []]),
       (["Тут течёт крыша"] * 2, [(m["id"], "Тут течёт крыша", "ready")]))
    тело = (await скачай("олеся", f["id"]))[1]
    eq("запись с андроида (WebM) приведена к MP4 с H.264 и AAC — играет и на айфоне",
       (тело[4:8], потоки(тело)), (b"ftyp", {"video": ("h264", 240, 240), "audio": ("aac", None, None)}))
    eq("звук кружка сведён к той же громкости, что и голосовые", (ровно(кружок(2, вид="webm")) is True, ровно(тело)), (False, True))
    s, f2 = await файл("олеся", d, "round.mp4", "video/mp4", кружок(2), round=True)
    m2 = await пишу("олеся", d, file=f2["id"])
    eq("запись с айфона (MP4) — тоже кружок, звук сведён", (s, m2["file"]["round"], ровно((await скачай("артём", f2["id"]))[1])), (200, True, True))
    s, f3 = await файл("артём", d, "video.mp4", "video/mp4", кружок(2))
    m3 = await пишу("артём", d, file=f3["id"], round=True)
    eq("обычное видео командой кружком не сделать, и расшифровки у него нет", (s, "round" in m3["file"], m3["file"]["name"], m3["file"]["asr"]),
       (200, False, "video.mp4", "off"))
    s, f4 = await файл("артём", d, "video.mp4", "video/mp4", кружок(2), round=1)
    m4 = await пишу("артём", d, file=f4["id"])
    eq("и при загрузке признак — только настоящее «да»", (s, "round" in m4["file"]), (200, False))
    eq("в поиске кружок — кружком, обычное видео — файлом",
       ([(h["id"], h["file"]["round"]) for h in (await зови("олеся", "search", {"query": "смотри кружок"}))[1]["hits"] or []],
        ["round" in h["file"] for h in (await зови("олеся", "search", {"query": "video.mp4"}))[1]["hits"] or []]), ([(m["id"], True)], [False, False]))
    лев = await чат("олеся", "direct", user=ид("лев"))
    await дело("олеся", "forward", room=d, ids=[m["id"], m3["id"]], to=[лев], nonce="кр")
    к = (await комната("лев", лев))["messages"]
    eq("пересланный кружок остаётся кружком и со своим текстом, обычное видео — видео",
       [(x["forwarded"], "round" in x["file"], x["file"]["transcript"]) for x in к], [(True, True, "Тут течёт крыша"), (True, False, "")])
    eq("получатель открывает свою копию", (await скачай("лев", к[0]["file"]["id"]))[1] == тело, True)
    g = await чат("олеся", "group", name="Кружки", users=[ид("артём"), ид("старший")])
    await пишу("артём", g, file=(await файл("артём", g, "round.mp4", "video/mp4", кружок(2), round=True))[1]["id"])
    await пишу("артём", g, file=(await файл("артём", g, "video.mp4", "video/mp4", кружок(2)))[1]["id"])
    p = (await дело("старший", "previewInvite", room=g))[1]
    eq("в предпросмотре приглашения кружок — кружком, файл — файлом, адреса файла нет",
       [(x["file"]["name"], x["file"]["mime"], sorted(x["file"])) for x in p["messages"] or []],
       [("round.mp4", "video/mp4", ["duration", "mime", "name", "round", "voice"]), ("video.mp4", "video/mp4", ["duration", "mime", "name", "voice"])])
    длинный = await файл("артём", d, "round.mp4", "video/mp4", кружок(63, (64, 64), со_звуком=False), round=True)
    eq("длиннее минуты — нет; минута с запасом на остановку записи и кружок без звука — да",
       ((длинный[0], длинный[1]["error"]), (await файл("артём", d, "round.mp4", "video/mp4", кружок(60.4, (64, 64), со_звуком=False), round=True))[0]),
       ((400, "Длительность видеосообщения до 60 секунд"), 200))
    async def кадр(ш, в, вид="mp4"):
        """Что вышло из записи с таким кадром: сторона сохранённого или отказ."""
        ст, х = await файл("артём", d, "round." + вид, "video/" + вид, кружок(1, (ш, в), вид, False), round=True)
        if ст != 200:
            return ст
        ф = await db._db.team_files.find_one({"_id": х["id"]})
        return потоки(tf.path_of(ф["blob"]).read_bytes()).get("video")
    eq("кадр — только квадрат; камера без малого кадра — тоже кружок: до 1080 точек, хранится 480",
       [await кадр(*к) for к in ((320, 240), (1082, 1082), (240, 240), (480, 480), (482, 482), (1080, 1080), (720, 720, "webm"))],
       [415, 415, ("h264", 240, 240)] + [("h264", 480, 480)] * 4)
    eq("голосовое и кружок разом — нет", (await файл("артём", d, "voice.webm", "audio/webm", звук(1), True, 1, round=True))[0], 400)
    не_видео = [await файл("артём", d, n, t, b, round=True) for n, t, b in
                (("round.webm", "audio/webm", кружок(2, вид="webm")), ("round.png", "image/png", _png()))]
    eq("кружком называют только видео", [(st, x["error"]) for st, x in не_видео], [(415, "Для видеосообщения нужен видеофайл")] * 2)
    eq("звук без картинки под видом видео — нет", (await файл("артём", d, "round.mp4", "video/mp4", звук(1, "m4a"), round=True))[0], 415)


async def снимки(кто, rid, n, с=1):
    """Загрузить n разных фотографий по порядку. → их номера."""
    return [(await файл(кто, rid, f"снимок {i}.png", "image/png", _png(1 + i, 2)))[1]["id"] for i in range(с, с + n)]


async def альбомы():
    раздел("Р. Альбомы")
    g = await чат("олеся", "group", name="Фото", users=[ид("артём"), ид("старший")])
    до = await пишу("олеся", g, "Как на складе?")
    имена = lambda r: [(m["file"] or Пусто())["name"] for m in r or []]
    async def лента(кто="олеся", rid=g, с=0):
        return Ряд(((await комната(кто, rid))["messages"] or [])[с:])
    разных = lambda поле, r: len({json.dumps(m[поле]) for m in r})
    async def шлю(ф, nonce, кто="артём", rid=g, **p):
        return await дело(кто, "send", room=rid, files=ф, nonce=nonce, **p)
    новости, настоящая = [], tr._news

    async def считаем(rid, author):
        новости.append(rid)
        await настоящая(rid, author)
    tr._news = считаем
    try:
        о = await открыл("олеся", "Олеся")
        ф = await снимки("артём", g, 4)
        await о.слей()
        новости.clear()
        с, д = await шлю(ф, "ал1", text="Вот так", reply=до["id"])
        м = await лента(с=1)
        eq("четыре фото одной отправкой: у каждого своё сообщение, ключ альбома и время — общие",
           (с, д["id"] == (м[0]["id"] or 0), [m["file"]["id"] for m in м] == ф, разных("album", м), bool(м[0]["album"]), разных("ts", м)),
           (200, True, True, 1, True, 1))
        eq("подпись и ответ — у первого", [(m["text"], m["reply"]) for m in м], [("Вот так", до["id"])] + [("", None)] * 3)
        await тихо()
        звон = await о.жди("team", где=lambda m: m["ring"])
        eq("альбом — одна новость: приложение звякнет раз и знает, сколько не прочитано", (len(новости), звон["unread"], (await о.жди("team", 0.4)).get("t")), (1, 4, None))
        await о.закрой()
        с, ещё = await шлю(ф, "ал1", text="Вот так", reply=до["id"])
        eq("ответ потерялся, пришёл повтор — тот же номер, копий и новостей нет", (с, ещё["id"] == д["id"], len(await лента()), len(новости)), (200, True, 5, 1))
        eq("под тем же именем другой альбом — нет", (await шлю(ф, "ал1", text="Иначе"))[0], 409)

        # сервер остановили посреди альбома: записаны два фото из четырёх
        х = await снимки("артём", g, 4)
        _, д2 = await шлю(х, "ал2", text="После сбоя")
        б = await лента(с=5)
        await db._db.team_messages.delete_many({"_id": {"$in": [m["id"] for m in б[2:]]}})
        await db._db.team_files.update_many({"_id": {"$in": х[2:]}}, {"$set": {"msg": None}})
        tc._TAIL.clear()
        await asyncio.sleep(0.01)
        оборван = len(await лента())
        с, д3 = await шлю(х, "ал2", text="После сбоя")
        н = await лента(с=5)
        eq("альбом оборвался на половине — повтор дописывает недостающее в тот же альбом",
           (оборван, с, д3["id"] == д2["id"], [m["file"]["id"] for m in н] == х, [m["album"] for m in н] == [б[0]["album"]] * 4, [m["ts"] for m in н] == [б[0]["ts"]] * 4, [m["text"] for m in н]),
           (7, 200, True, True, True, True, ["После сбоя", "", "", ""]))

        # отказы: в чате не остаётся ничего
        было = len(await лента())
        много = await снимки("артём", g, 11)
        текст = (await файл("артём", g))[1]["id"]
        отказ = lambda x: (x[0], x[1]["error"])
        eq("одно фото и одиннадцать — не альбом", [отказ(await шлю(x, "от1")) for x in (много[:1], много, [], "ф")], [(400, "Выберите от 2 до 10 фотографий")] * 4)
        eq("одно фото дважды, альбом вместе с файлом, альбом вместе с папкой — нет",
           [(await шлю(много[:1] * 2, "от2"))[0], (await шлю(много[:2], "от3", file=много[2]))[0], (await шлю(много[:2], "от4", folderCode="x"))[0]], [400] * 3)
        eq("не фото в альбом не кладут", отказ(await шлю([много[0], текст], "от5")), (415, "В альбом можно добавить только фотографии"))
        свои = await снимки("олеся", g, 1)
        л = await чат("олеся", "direct", user=ид("лев"))
        т = await чат("артём", "direct", user=ид("олеся"))
        eq("чужая загрузка и загрузка в другой чат — нет", [(await шлю([много[0], x], "от6"))[0] for x in (*свои, *await снимки("артём", т, 1), "нет-такой")], [409] * 3)
        eq("в чужой чат — нет, и приглашённому — нет", [(await шлю(много[:2], "от7", кто))[0] for кто in ("денис", "старший")], [403, 403])
        eq("имя запроса, каким сервер подписывает снимки и копии, — нет", [(await шлю(много[:2], x))[0] for x in ("al_1", "fw_1")] + [
            (await пишу("артём", g, "т", nonce="al_2"))["отказ"]], [400] * 3)
        await дело("олеся", "delete", room=g, id=до["id"])
        eq("ответить альбомом на удалённое — нет", (await шлю(много[:2], "от8", reply=до["id"]))[0], 404)
        eq("после отказов в чате ничего не прибавилось, а фото остались выбранными", (len(await лента()) - было, (await шлю(много[:10], "де"))[0], len(await лента()) - было), (0, 200, 10))
        staff.AWAY["Лев"] = "2026-12-01"; staff._refilter(); tr._STAFF["at"] = 0.0
        eq("тому, кто не работает, — нет", (await шлю(await снимки("олеся", л, 2), "ув", "олеся", л))[0], 409)
        staff.AWAY.clear(); staff._refilter(); tr._STAFF["at"] = 0.0

        # пересылка
        await тихо(); новости.clear()
        for _ in 1, 2:
            await дело("олеся", "forward", room=g, ids=[m["id"] for m in м][::-1], to=[л], nonce="пер")
        к = await лента("лев", л)
        eq("пересланный альбом — альбом: порядок и подпись прежние, ключ свой, повтор копий не плодит",
           (имена(к), разных("album", к), (к[0]["album"] or м[0]["album"]) != м[0]["album"], [m["text"] for m in к], [m["forwarded"] for m in к]),
           ([f"снимок {i}.png" for i in (1, 2, 3, 4)], 1, True, ["Вот так", "", "", ""], [True] * 4))
        eq("и о нём — одна новость", len(новости), 1)
        await дело("олеся", "forward", room=g, ids=[м[1]["id"], н[0]["id"]], to=[л], nonce="два")
        к2 = await лента("лев", л, 4)
        eq("по одному фото из альбома — обычными фото", [("album" in m, m["file"]["name"]) for m in к2], [(False, "снимок 2.png"), (False, "снимок 1.png")])
        eq("в поиске видно, что это фото", [h["file"] for h in (await зови("лев", "search", {"query": "снимок 3"}))[1]["hits"] or []],
           [{"name": "снимок 3.png", "mime": "image/png", "voice": False, "transcript": "", "asr": "off"}])

        # удаление
        eq("чужой альбом не удалить", await код("олеся", "deleteMany", room=g, ids=[m["id"] for m in м]), 403)
        await дело("артём", "delete", room=g, id=м[0]["id"])
        п = {m["id"]: m for m in await лента()}
        eq("удалили одно фото — оно уже не из альбома, остальные на месте", [("album" in (п.get(m["id"]) or {}), (п.get(m["id"]) or {}).get("deleted")) for m in м],
           [(False, True)] + [(True, False)] * 3)
        await дело("артём", "deleteMany", room=g, ids=[m["id"] for m in м[1:]])
        eq("удалили весь — файлов нет, а пересланный альбом жив", ([(await скачай("олеся", x))[0] for x in ф], [(await скачай("лев", m["file"]["id"]))[0] for m in к]),
           ([404] * 4, [200] * 4))
        страница = (await зови("олеся", "history", {"room": g, "before": н[3]["id"]}))[1]["messages"]
        eq("и в прежних сообщениях альбом — альбом", [m["album"] == н[0]["album"] for m in (страница or [])[-3:]], [True] * 3)
        await тихо(0.1)
        БОТ.clear()
        await tc.set_notice(ид("олеся"), None)
        await шлю(await снимки("артём", g, 3), "бот")
        await тихо(0.1)
        eq("приложение закрыто — сообщение бота на альбом одно", [b["text"] for b in БОТ if b["chat"] == 700501], ["Новое сообщение · Фото"])
    finally:
        tr._news = настоящая


# ── сокет ────────────────────────────────────────────────────────────────────
class Сокет:
    def __init__(self, ws):
        self.ws, self.почта = ws, []

    async def жди(self, t, секунд=1.5, где=lambda m: True):
        конец = time.time() + секунд
        while time.time() < конец:
            for i, m in enumerate(self.почта):
                if m.get("t") == t and где(m):
                    return мягко(self.почта.pop(i))
            try:
                msg = await self.ws.receive(timeout=max(0.02, конец - time.time()))
            except asyncio.TimeoutError:
                break
            if msg.type.name != "TEXT":
                break
            self.почта.append(json.loads(msg.data))
        return Пусто()

    async def слей(self, секунд=0.3):
        """Дочитать всё, что ещё в пути, и забыть."""
        await self.жди("", секунд)
        self.почта.clear()

    async def закрой(self):
        await self.ws.close()
        await asyncio.sleep(0.05)


async def открыл(кто, как=""):
    ws = await КЛ[0].ws_connect("/api/call/ws")
    await ws.send_json({"t": "hello", "tma": подпись(кто), "as": как, "env": {"tg": "ios", "w": 402}})
    s = Сокет(ws)
    s.ready = await s.жди("ready")
    return s


async def живое():
    раздел("К. Живые обновления")
    о = await открыл("олеся", "Олеся")
    стр = {r["key"]: r["sid"] for r in о.ready["roster"] or []}
    eq("в списке звонков у каждого человека — его id в чатах, у планшета его нет",
       (стр["drv:Артём"], стр["star:700001"], стр["dev:tablet"]), (ид("артём"), ид("владелец"), {}))
    а = await открыл("артём")
    d = await чат("артём", "direct", user=ид("олеся"))
    await о.слей()
    await пишу("артём", d, "Привет")
    m = await о.жди("team")
    eq("написали — приложение узнаёт сразу, с числом", (m["unread"], m["ring"], set(m) - {"t", "unread", "ring"}), (1, True, set()))
    await а.слей()
    await дело("олеся", "read", room=d, id=(await комната("олеся", d))["messages"][-1]["id"])
    eq("прочитали — число гаснет", (await о.жди("team", где=lambda m: not m["unread"]))["unread"], 0)
    eq("и автору пришло, что прочитано", "unread" in await а.жди("team"), True)
    await а.слей()
    await дело("олеся", "wallpaper", room=d, value="dusk")
    eq("сменили тему чата — собеседник узнаёт сразу", "unread" in await а.жди("team"), True)
    u = next(u for u in (await вид("олеся"))["users"] if u["name"] == "Артём")
    eq("приложение открыто — в сети", (u["online"], u["lastSeen"]), (True, None))
    await дело("артём", "presence", session="s1", online=True, room=d, activity="typing")
    eq("печатает", (await комната("олеся", d))["activity"], {ид("артём"): "typing"})
    eq("сам себе — нет", (await комната("артём", d))["activity"], {})
    await дело("артём", "presence", session="s2", online=True, room=d, activity="recording")
    eq("пишет голосовое — важнее", (await комната("олеся", d))["activity"], {ид("артём"): "recording"})
    eq("в чужом чате печатать нельзя", await код("денис", "presence", session="s", online=True, room=d, activity="typing"), 403)
    await а.закрой()
    u = next(u for u in (await вид("олеся"))["users"] if u["name"] == "Артём")
    eq("закрыл приложение — не в сети и не печатает, время ухода есть", (u["online"], abs((u["lastSeen"] or 0) - tc.now()) < 5000, (await комната("олеся", d))["activity"]), (False, True, {}))
    await db._db.calls.insert_many([
        {"from": "AMBAR", "from_kind": "star", "to": "Олеся", "to_kind": "op", "outcome": "no_answer", "video": False, "at": "2026-12-30T10:00:00+00:00", "talk_sec": 0},
        {"from": "Олеся", "from_kind": "op", "to": "Артём", "to_kind": "drv", "outcome": "hangup", "video": True, "at": "2026-12-30T09:00:00+00:00", "talk_sec": 5}])
    await о.закрой()
    о = await открыл("олеся", "Олеся")
    eq("в журнале звонков собеседник — тем же id, и звонивший из STAR тоже", [(r["sid"], r["video"], r["missed"]) for r in о.ready["recent"]],
       [(ид("владелец"), False, True), (ид("артём"), True, False)])
    await db._db.calls.insert_many([{"from": "Олеся", "from_kind": "op", "to": "Лев", "to_kind": "drv", "outcome": "hangup",
                                     "at": f"2026-12-29T10:{i:02d}:00+00:00", "talk_sec": 1} for i in range(45)])
    await о.закрой()
    о = await открыл("олеся", "Олеся")
    eq("в журнале — сорок последних", len(о.ready["recent"] or []), 40)
    eq("дошло до открытого — бот молчит", БОТ, [])
    а = await открыл("артём")
    await отвязать("Артём", 700801)
    await cr.kick_driver(700801)
    eq("отвязали — сокет закрыт, обновлений больше нет", (await а.жди("denied")).get("t"), "denied")
    await о.закрой()


async def бот():
    раздел("Л. Сообщение бота")
    d = await чат("олеся", "direct", user=ид("артём"))
    await пишу("олеся", d, "Секретный адрес")
    await тихо(0.1)
    eq("приложение закрыто — бот пишет водителю нейтрально", [(b["bot"], b["chat"], b["text"], b["mode"]) for b in БОТ], [(Т_ВОД, 700801, "Новое сообщение", None)])
    eq("кнопка открывает приложение на чатах", БОТ[0]["kb"]["inline_keyboard"][0][0]["web_app"]["url"] if БОТ else "", "https://x.test/driver/?team=1")
    await пишу("олеся", d, "Ещё"); await пишу("олеся", d, "И ещё")
    await тихо(0.1)
    eq("второго сообщения, пока не открыл, нет", len(БОТ), 1)
    а = await открыл("артём")
    await тихо()
    eq("открыл приложение — сообщение бота стёрто", СТЁРТО, [(Т_ВОД, 700801, 9000)])
    await а.закрой()
    БОТ.clear()
    await пишу("олеся", d, "Снова")
    await тихо(0.1)
    eq("закрыл, пришло новое — бот пишет снова", len(БОТ), 1)
    БОТ.clear()
    await пишу("артём", d, "Ответ")
    await тихо(0.1)
    eq("оператору — с именем, но без текста", [(b["bot"], b["chat"], b["text"]) for b in БОТ], [(Т_ОПЕР, 700501, "Новое сообщение · Артём")])
    БОТ.clear()
    g = await чат("олеся", "group", name="Смена", users=[ид("денис"), ид("лев"), ид("владелец")])
    await тихо(0.1)
    eq("приглашение — тоже", [(b["chat"], b["text"]) for b in БОТ], [(700001, "Приглашение в группу · Смена")])
    await тихо(0.1); БОТ.clear()
    await дело("денис", "muteRoom", room=g, active=True)
    await db.panic_set("Лев", True, datetime.now(timezone.utc))
    await дело("владелец", "accept", room=g)
    await tc.set_notice(ид("владелец"), None)                      # прошлое сообщение бота он уже видел
    await db.panic_set("star:700001", True, datetime.now(timezone.utc))
    await пишу("олеся", g, "Всем")
    await тихо(0.1)
    eq("без звука — молчим; скрытый режим у водителя и в STAR — молчим", БОТ, [])
    await db.panic_set("star:700001", False, datetime.now(timezone.utc))
    await пишу("олеся", g, "И ещё раз")
    await тихо(0.1)
    eq("вышел из скрытого режима в STAR — бот пишет", [b["chat"] for b in БОТ], [700001])
    БОТ.clear()
    await db.panic_set("Лев", False, datetime.now(timezone.utc))
    await дело("денис", "muteRoom", room=g, active=False)
    m = await пишу("олеся", g, "Проверка")
    await дело("денис", "read", room=g, id=m["id"])
    await тихо(0.1)
    eq("успел прочитать — писать незачем", [b["chat"] for b in БОТ], [700810])
    БОТ.clear()
    staff.AWAY["Лев"] = "2026-12-01"; staff._refilter(); tr._STAFF["at"] = 0.0
    await tc.set_notice(ид("лев"), None)
    await пишу("олеся", g, "Опять")
    await тихо(0.1)
    eq("уехавшему бот не пишет", [b["chat"] for b in БОТ if b["chat"] == 700810], [])


async def обмен():
    раздел("М. Только изменившееся")
    a = await чат("олеся", "direct", user=ид("артём"))
    b = await чат("олеся", "direct", user=ид("лев"))
    await пишу("олеся", a, "раз"); await пишу("олеся", b, "два")
    s = await вид("олеся")
    have = {r["id"]: r["v"] for r in s["rooms"]}
    eq("ничего не изменилось — так и сказано", (await зови("олеся", "state", {"have": have, "tag": s["tag"]}))[1], {"same": True})
    await пишу("артём", a, "три")
    n = (await зови("олеся", "state", {"have": have, "tag": s["tag"]}))[1]
    eq("сообщения — только у чата, где они новые", {r["id"]: "messages" in r for r in n["rooms"]}, {a: True, b: False})
    eq("без копии у страницы — всё целиком", all("messages" in r for r in (await зови("олеся", "state", {"tag": n["tag"]}))[1]["rooms"]), True)
    have = {r["id"]: r["v"] for r in n["rooms"]}
    await дело("олеся", "clearHistory", room=b, before=(await комната("олеся", b))["messages"][-1]["id"])
    n = (await зови("олеся", "state", {"have": have, "tag": n["tag"]}))[1]
    eq("очистила у себя — чат приходит заново, пустым", [("messages" in r, тексты(r)) for r in n["rooms"] if r["id"] == b], [(True, [])])


async def журнал():
    раздел("Н. Следы")
    всё = json.dumps(ОТВЕТЫ, ensure_ascii=False)
    номера = "|".join(sorted({str(uid) for uid, _ in ЛЮДИ.values()} | {"700503"}))      # целым числом: внутри времени и id — не номер
    eq("номеров телеграма нет ни в одном ответе", sorted(set(re.findall(rf"(?<![0-9a-z])(?:{номера})(?![0-9a-z])", всё))), [])
    eq("ключей звонков — тоже", re.findall(r'"(?:star|drv|op):[^"]*"', всё)[:3], [])
    строки = "\n".join(ЖУРНАЛ.строки)
    eq("в журнале сервера нет переписки, жалоб и своих записей о людях",
       [w for w in ("Привет", "Секретный", "ёлка", "заметка", "Смена", "спам", "после шести", "Тёма", "смотри кружок") if w in строки], [])


async def отмена():
    """Удалил у всех и передумал: несколько секунд подлинник ещё цел."""
    раздел("Т. «Отмена» после «Удалить у всех»")
    лежит = lambda: len(list(tf.DIR.iterdir()))
    звали, сдвиг, часы, настоящая, срок = [], [0], tc.now, tr._let_go, tc.BACK_MS

    async def позже():
        звали.append(1)

    async def стоит(кто, r):
        к = await комната(кто, r)
        return [{**m} for m in к["messages"] or []], [p["id"] for p in к["pins"] or []]

    def пора():                                  # срок вышел, и за байтами зашли
        сдвиг[0] += tc.BACK_MS + 1
    tr._let_go, tc.now, tc.BACK_MS = позже, lambda: часы() + сдвиг[0], 12_000
    try:
        d = await чат("артём", "direct", user=ид("олеся"))
        a = await пишу("олеся", d, "Первое")
        b = await пишу("артём", d, "Второе", reply=a["id"])
        c = await пишу("артём", d, "Третье")
        await дело("артём", "edit", room=d, id=b["id"], text="Второе, поправил")
        await дело("олеся", "react", room=d, id=b["id"], emoji="❤️", active=True)
        for m in (a, b, c):
            await дело("олеся", "pin", room=d, id=m["id"], active=True)
        у_неё, у_него = await стоит("олеся", d), await стоит("артём", d)
        await дело("артём", "delete", room=d, id=b["id"])
        eq("удалил — за удалённым зайдут, когда выйдет срок", len(звали), 1)
        eq("вернуть может только тот, кто удалил", (await код("олеся", "undelete", room=d, ids=[b["id"]]), (await стоит("олеся", d))[1]), (409, [i for i in у_неё[1] if i != b["id"]]))
        eq("вернул", await код("артём", "undelete", room=d, ids=[b["id"]]), 200)
        eq("у собеседника всё, как было: слова, «изменено», ответ, реакция, закреп на своём месте", await стоит("олеся", d), у_неё)
        eq("и у него самого", await стоит("артём", d), у_него)
        eq("повтор — не ошибка, и ничего не меняет", (await код("артём", "undelete", room=d, ids=[b["id"]]), await стоит("олеся", d) == у_неё), (200, True))
        n = (await комната("олеся", d))["unread"]
        await дело("артём", "deleteMany", room=d, ids=[b["id"], c["id"]])
        пусто = (await комната("олеся", d))["unread"]
        await дело("артём", "undelete", room=d, ids=[b["id"], c["id"]])
        eq("несколько сразу: вернулись все, закрепы по порядку, непрочитанное снова числится",
           (await стоит("олеся", d) == у_неё, n - пусто, (await комната("олеся", d))["unread"] == n), (True, 2, True))
        await дело("артём", "delete", room=d, id=c["id"])
        пора()
        eq("срок вышел — вернуть нельзя", (await код("артём", "undelete", room=d, ids=[c["id"]]), (await комната("олеся", d))["messages"][-1]["deleted"]), (409, True))
        e = await пишу("артём", d, "Четвёртое")
        await дело("артём", "delete", room=d, id=e["id"])
        eq("одно вернуть можно, а другое уже нет — не возвращаем ни одного",
           (await код("артём", "undelete", room=d, ids=[c["id"], e["id"]]), [m["deleted"] for m in (await комната("артём", d))["messages"][-2:]]), (409, [True, True]))
        чужой = await чат("денис", "direct", user=ид("лев"))
        eq("из другого чата и не участнику — нет", (await код("лев", "undelete", room=чужой, ids=[e["id"]]), await код("денис", "undelete", room=d, ids=[e["id"]])), (404, 403))

        # закрепов — не больше десяти: пока ждали, освободившееся место заняли
        г = await чат("артём", "group", name="Закрепы", users=[ид("олеся")])
        м = [await пишу("артём", г, f"з{i}") for i in range(11)]
        for m in м[:10]:
            await дело("артём", "pin", room=г, id=m["id"], active=True)
        await дело("артём", "delete", room=г, id=м[3]["id"])
        await дело("артём", "pin", room=г, id=м[10]["id"], active=True)
        await дело("артём", "undelete", room=г, ids=[м[3]["id"]])
        r = await комната("артём", г)
        eq("место закрепа заняли — вернулось без него", (len(r["pins"]), r["messages"][3]["text"], r["messages"][3]["deleted"]), (10, "з3", False))

        # старше последней сотни
        for i in range(101):
            await дело("артём", "send", room=г, text=f"№{i}", nonce=f"т{i}")
        await дело("артём", "delete", room=г, id=м[0]["id"])
        было = (await комната("олеся", г))["historyRev"]
        await дело("артём", "undelete", room=г, ids=[м[0]["id"]])
        r = await комната("олеся", г)
        h = (await зови("олеся", "history", {"room": г, "before": r["messages"][0]["id"]}))[1]["messages"] or []
        eq("старше сотни — страница узнаёт, что перечитать", (было != r["historyRev"], [m["text"] for m in h if m["id"] == м[0]["id"]]), (True, ["з0"]))

        # вложения
        ф = (await файл("артём", d, "схема.png", "image/png", _png()))[1]["id"]
        m = await пишу("артём", d, "смотри", file=ф)
        было = лежит()
        await дело("артём", "delete", room=d, id=m["id"])
        for p in tf.DIR.iterdir():
            os.utime(p, (time.time() - 3 * 3600,) * 2)       # лежит давно: уборка приняла бы за забытое
        await tr._sweep()
        eq("удалённое вложение не открыть, но на диске оно ещё ждёт, и уборка его не трогает", ((await скачай("олеся", ф))[0], лежит() - было), (404, 0))
        await дело("артём", "undelete", room=d, ids=[m["id"]])
        eq("вернул — открывается то же самое", (await скачай("олеся", ф))[:2], (200, _png()))
        await дело("олеся", "forward", room=d, ids=[m["id"]], to=[г], nonce="тк")
        к = (await комната("артём", г))["messages"][-1]
        await дело("артём", "delete", room=d, id=m["id"])
        сдвиг[0] += tc.BACK_MS // 2
        await дело("олеся", "delete", room=г, id=к["id"])
        сдвиг[0] += tc.BACK_MS // 2 + 1                      # первому срок вышел, второму ещё нет
        tr._unlink(await tc.let_go())
        eq("копию ещё могут вернуть — байты целы", (лежит() - было, await код("олеся", "undelete", room=г, ids=[к["id"]]), (await скачай("артём", (к["file"] or {}).get("id")))[1] == _png()), (0, 200, True))
        await дело("олеся", "delete", room=г, id=к["id"])
        пора()
        tr._unlink(await tc.let_go())
        eq("не вернули никто — стёрто и с диска, и из памяти", (было - лежит(), len(tc._BACK)), (1, 0))

        # альбом
        фф = [(await файл("артём", г, f"{i}.png", "image/png", _png()))[1]["id"] for i in range(3)]
        await дело("артём", "send", room=г, text="три", files=фф, nonce="тальбом")
        был = (await комната("олеся", г))["messages"][-3:]
        await дело("артём", "deleteMany", room=г, ids=[m["id"] for m in был])
        await дело("артём", "undelete", room=г, ids=[m["id"] for m in был])
        стал = (await комната("олеся", г))["messages"][-3:]
        eq("альбом вернулся альбомом, снимки открываются", (стал == был, len({json.dumps(m["album"]) for m in стал}) == 1 and bool(стал and стал[0]["album"]), [(await скачай("олеся", x))[0] for x in фф]), (True, True, [200] * 3))

        # голосовое, которое не успели расшифровать
        ДВИЖОК.update(есть=True, ответы=["вернулся и прочли"])
        v = await пишу("артём", d, file=(await файл("артём", d, "v.webm", "audio/webm", звук(1), True, 1))[1]["id"])
        tr._VOICE["wake"] = asyncio.Event()
        await дело("артём", "delete", room=d, id=v["id"])
        читали = await tr._voice_once()
        tr._VOICE["wake"].clear()
        await дело("артём", "undelete", room=d, ids=[v["id"]])
        будят = tr._VOICE["wake"].is_set()
        await tr._voice_once()
        eq("вернул голосовое — его дочитают, и точка «не прослушано» на месте",
           (читали, будят, ((await комната("олеся", d))["messages"][-1]["file"] or {}).get("transcript"), (await комната("олеся", d))["messages"][-1]["heard"]), (False, True, "вернулся и прочли", v["heard"]))
    finally:
        tr._VOICE["wake"] = None
        tr._let_go, tc.now, tc.BACK_MS = настоящая, часы, срок
    tc._BACK.clear()
    ф = (await файл("артём", d, "заметка.txt"))[1]["id"]
    m, было = await пишу("артём", d, file=ф), лежит()
    await дело("артём", "delete", room=d, id=m["id"])
    await тихо()
    eq("срок выходит сам: байты стёрты без уборки", (было - лежит(), len(tc._BACK)), (1, 0))


СЦЕНАРИИ = {"А": вход, "Б": видимость, "В": вдвоём, "Г": группы, "Д": своё, "Е": папки, "Ж": поиск, "З": файлы, "И": голос,
            "П": кружки, "Р": альбомы, "Т": отмена, "К": живое, "Л": бот, "М": обмен}


async def прогон(какие):
    for k in какие:
        закрыть = await мир()
        try:
            await СЦЕНАРИИ[k]()
            if k in "БВГДЕЗПРТКЛ":
                await журнал()
        finally:
            await закрыть()


# ── О. порчи ─────────────────────────────────────────────────────────────────
# (что сломано, файл, было, стало, в какой части ловится). Правило, которое держат
# два места сразу, портится в обоих: было и стало — списками.
Я, Ф, Р, З = "team_core.py", "team_files.py", "team_routes.py", "call_routes.py"
ПОРЧИ = [
    # вход
    ("отвязанному отвечаем просто отказом", Р, "            raise Refused(answer)\n", "            raise Problem(403, CLOSED, \"forbidden\")\n", "А"),
    ("на своём телефоне можно назваться другим", Р, "        if not name:  ", "        if not name or \"X-Team-As\" in request.headers:  ", "А"),
    ("на планшете верим любому имени", Р, "            need(name in cr._operator_names(), 403,", "            need(name, 403,", "А"),
    ("закрытый менеджер входит", Р, "    need(not (await db.is_manager_blocked(uid) or await db.is_access_blocked(uid)), 403, CLOSED, \"blocked\")\n", "", "А"),
    ("в STAR входит кто угодно", Р, "    need(uid in OWNER_IDS or uid in MANAGER_IDS or await db.is_manager(uid), 403, CLOSED, \"forbidden\")\n", "", "А"),
    ("в панель входит кто угодно", Р, "        need(u.get(\"id\") in operator_routes.OPERATOR_IDS, 403, CLOSED, \"forbidden\")\n", "", "А"),
    # кто кого видит
    ("планшет среди людей", Р, " if not r[\"key\"].startswith(\"dev:\")]", "]", "Б"),
    ("водителю видно, кто владелец", Я, "return \"owner\" if who.top and OWNER(key)", "return \"owner\" if OWNER(key)", "Б"),
    ("написать можно и тому, кого не видишь", Я, "    need(d and user in who.sees and ACTIVE(d[\"key\"]), 403,", "    need(d and ACTIVE(d[\"key\"]), 403,", "Б"),
    ("в группу зовём и того, кого не видишь", Я, "        need(d and uid in who.sees and ACTIVE(d[\"key\"]), 403,", "        need(d and ACTIVE(d[\"key\"]), 403,", "Б"),
    ("написавший сам встал в контакты", Я, "        out[\"aside\"] = True ", "        out[\"aside\"] = False ", "Б"),
    ("занятое имя — без объяснения", Я, "        need(not taken, 409, \"Это имя уже занято\")\n", "", "Б"),
    ("имя пользователя — любое", Я, "need(isinstance(value, str) and _NAME.fullmatch(value), 400,", "need(isinstance(value, str), 400,", "Б"),
    ("ключ звонков уходит на страницу", Я, "    out = {\"id\": uid, \"name\":", "    out = {\"id\": uid, \"key\": key, \"name\":", "Б"),
    ("район — словом", Р, "d.get(\"district_code\") or \"\"", "d.get(\"district\") or \"\"", "Б"),
    ("код сотрудника у всех один", Я, "str(100000 + int(d[\"n\"]))", "str(100000)", "Б"),
    # чат на двоих
    ("у каждого из двоих свой чат", Я, "\"|\".join(sorted((who.id, user)))", "\"|\".join((who.id, user))", "В"),
    ("повтор отправки — ошибка вместо «дошло»", Я, "    if old:                                                  # ответ", "    if False:                                                # ответ", "В"),
    ("под тем же ключом проходит другой текст", Я, "        need(old[\"fp\"] == fp, 409, \"Этот идентификатор уже использован\")\n        return\n    _reaches", "        return\n    _reaches", "В"),
    ("правим чужое", Я, "        need(m[\"author\"] == who.id, 403, \"Можно изменить только своё сообщение\")\n", "", "В"),
    ("удаляем чужое", Я, "        need(all(m[\"author\"] == who.id for m in items), 403, \"Можно удалить только свои сообщения\")\n", "", "В"),
    ("правка без пометки", Я, "{\"$set\": {\"edited\": True, \"text\": text,", "{\"$set\": {\"edited\": False, \"text\": text,", "В"),
    ("удалённое отдаёт прежний текст", Я, "\"$set\": {\"deleted\": True, \"text\": \"\", \"s\"", "\"$set\": {\"deleted\": True, \"s\"", "В"),
    ("реакции удваиваются", Я, "        if active == there:\n            return\n", "", "В"),
    ("реакция — любым словом", Я, "        need(_EMOJI.fullmatch(emoji))\n", "", "В"),
    ("непрочитанное считается и автору", Я, " and m[\"author\"] != me[\"u\"] and not m[\"deleted\"])", " and not m[\"deleted\"])", "В"),
    ("непрочитанное — только из последней сотни", Я, "    return n + t.counts[k]\n", "    return n\n", "В"),
    ("автор не видит, что прочитали", Я, "for m in inside},\n             # Чужую", "for m in inside if m[\"u\"] == who.id},\n             # Чужую", "В"),
    ("страница — не сто сообщений", Я, "\nPAGE = 100\n", "\nPAGE = 40\n", "В"),
    ("правка старого не меняет версию истории", Я, "{\"$inc\": {\"arch\": 1}}", "{\"$inc\": {\"arch\": 0}}", "В"),
    ("открыть можно любой чат", Я, ["    r = await _x().team_rooms.find_one({\"_id\": checked(rid), \"members.u\": who.id})\n    need(r, 403,", "    return r, member(r, who.id)\n"],
     ["    r = await _x().team_rooms.find_one({\"_id\": checked(rid)})\n    need(r, 403,", "    return r, member(r, who.id) or _new_member(who.id, 0)\n"], "В"),
    ("уехавшему пишем в пустоту", Я, "        return\n    _reaches(r)\n", "        return\n", "В"),
    ("текст без предела", Я, "\nMAX_TEXT = 4000\n", "\nMAX_TEXT = 40000\n", "В"),
    ("удалённое числится непрочитанным", Я, " and m[\"author\"] != me[\"u\"] and not m[\"deleted\"])", " and m[\"author\"] != me[\"u\"])", "В"),
    ("на удалённое можно ответить", Я, "    if reply is not None:\n        need(not (await _message(r, me, reply)).get(\"deleted\"), 404, \"Исходное сообщение удалено\")\n",
     "    if reply is not None:\n        await _message(r, me, reply)\n", "В"),
    ("страница не узнаёт о новом", Я, "    _stale(room[\"_id\"])\n    fx.room(room)\n    if (room[\"_id\"], author)", "    fx.room(room)\n    if (room[\"_id\"], author)", "В"),
    # группы
    ("старшего ставим в группу молча", Я, "        if PROTECTED(d[\"key\"]):\n", "        if False:\n", "Г"),
    ("приглашённый видит историю до входа", Я, "_new_member(who.id, await _last_id(r[\"_id\"]))", "_new_member(who.id, 0)", "Г"),
    ("вернувшийся видит, что писали без него", Я, "    start = await _last_id(r[\"_id\"])\n", "    start = 0\n", "Г"),
    ("ждущих ответа видят все", Я, "[i[\"u\"] for i in _pending(r)] if own == who.id else []", "[i[\"u\"] for i in _pending(r)]", "Г"),
    ("цитата показывает то, чего при человеке не было", Я, "    if not card and heard is None and not (m[\"reply\"] and m[\"reply\"] not in sees):", "    if not card and heard is None:", "Г"),
    ("составом правит любой", Я, "        need(not r.get(\"pair\") and (op == \"leave\" or owner(r) == who.id), 403,", "        need(not r.get(\"pair\"), 403,", "Г"),
    ("отказался, а приглашение висит", Я, "        r[\"invites\"] = [i for i in r[\"invites\"] if i[\"u\"] != who.id]\n", "", "Г"),
    ("приглашение уехавшего действует", Я, "if own and i[\"from\"] == own and not member", "if own and not member", "Г"),
    ("создатель ушёл — группой никто не правит", Я, "    return next((m[\"u\"] for m in room[\"members\"] if ACTIVE(key_of(m[\"u\"]))), None)\n", "    return None\n", "Г"),
    ("исключённый остаётся в чате", Я, "    r[\"members\"] = [m for m in r[\"members\"] if m[\"u\"] != user]\n", "", "Г"),
    ("уехавший числится в группе", Я, "    return [m for m in room[\"members\"] if m[\"u\"] == uid or ACTIVE(key_of(m[\"u\"]))]\n", "    return room[\"members\"]\n", "Г"),
    ("владельца ставим в группу молча", Р, "(not _ONLY or cr._is_owner(ident) or int(ident) in _ONLY)", "(not _ONLY or int(ident) in _ONLY)", "Г"),
    ("чужое приглашение можно посмотреть", Я, ["{\"_id\": checked(rid), \"invites.u\": who.id})\n    mine", "next((i for i in _pending(r) if i[\"u\"] == who.id), None) if r"],
     ["{\"_id\": checked(rid)})\n    mine", "next(iter(_pending(r)), None) if r"], "Г"),
    ("группа из одного себя", Я, "    need(any(u != who.id for u in ids))\n", "", "Г"),
    ("приглашение в число не входит", Я, "        n += any(i[\"u\"] == uid for i in _pending(r))\n", "        pass\n", "Г"),
    ("удалённое видно в предпросмотре приглашения", Я, "find({\"room\": r[\"_id\"], \"deleted\": False}).sort(\"_id\", -1).limit(15)",
     "find({\"room\": r[\"_id\"]}).sort(\"_id\", -1).limit(15)", "Г"),
    # фото и тема группы, жалоба
    ("фото группы — любая строка", Я, "                r[\"picture\"] = checked_picture(p[\"picture\"])\n", "                r[\"picture\"] = p[\"picture\"]\n", "Г"),
    ("назвали группу заново — фото стёрлось", Я, ["            if \"picture\" in p: ", "                r[\"picture\"] = checked_picture(p[\"picture\"])\n"],
     ["            if True: ", "                r[\"picture\"] = checked_picture(p.get(\"picture\") or \"\")\n"], "Г"),
    ("фото группы участникам не уходит", Я, "            d[\"picture\"] = r.get(\"picture\") or \"\"\n", "            d[\"picture\"] = \"\"\n", "Г"),
    ("фото — в любом формате", Я, "    need(value.startswith(JPEG_URI), 400, \"Нужно фото в формате JPEG\")\n", "", "Г"),
    ("фото — любого размера", Я, "    need(len(value) <= MAX_PICTURE, 413, \"Слишком большое фото\")\n", "", "Г"),
    ("под видом JPEG — что угодно", Я, "         and base64.b64encode(raw).decode(\"ascii\") == payload, 400, \"Некорректное фото\")\n",
     "         or True, 400, \"Некорректное фото\")\n", "Г"),
    ("фото каждый раз едет целиком", Я, "            if h not in has:\n", "            if True:\n", "Г"),
    ("страница не говорит, какие фото у неё есть", Р, "tc.state(who, p.get(\"have\"), p.get(\"pics\"))", "tc.state(who, p.get(\"have\"))", "Г"),
    ("тему группы ставит любой участник", Я, "        need(r.get(\"pair\") or owner(r) == who.id, 403, \"Тему группы может менять только администратор\")\n", "", "Г"),
    ("тема группы — только у создателя", Я, "    return mine if mine != \"default\" else (room.get(\"theme\") or \"default\")\n", "    return mine\n", "Г"),
    ("фото одного — фон всем", Я, "        if p[\"value\"] in (\"photo\", \"photo-day\"): ", "        if False: ", "Г"),
    ("жалуются и на личный чат", Я, "        need(not r.get(\"pair\"), 403, \"Пожаловаться можно только на группу\")\n", "", "Г"),
    ("жалоб сколько угодно", Я, "        need(day < MAX_REPORTS, 429, \"Слишком много жалоб. Повторите позже\")\n", "", "Г"),
    ("жалобы считаем за всё время", Я, "count_documents({\"reporter\": who.id, \"ts\": {\"$gt\": now() - 86_400_000}})", "count_documents({\"reporter\": who.id})", "Г"),
    ("жалобы всех — в один счёт", Я, "count_documents({\"reporter\": who.id, \"ts\": {\"$gt\": now() - 86_400_000}})", "count_documents({\"ts\": {\"$gt\": now() - 86_400_000}})", "Г"),
    ("жалоба никуда не записана", Я, "        await x.team_reports.insert_one({\"room\": rid, \"name\": r.get(\"name\") or \"\", \"reporter\": who.id,\n",
     "        ({\"room\": rid, \"name\": r.get(\"name\") or \"\", \"reporter\": who.id,\n", "Г"),
    ("жалоба — сообщением в чат", Я, "        return {\"ok\": True, \"room\": rid}\n    elif op == \"clearHistory\":",
     "        await _post(fx, r, who.id, \"Жалоба: \" + reason.strip(), nonce=token(), fp=\"\")\n        return {\"ok\": True, \"room\": rid}\n    elif op == \"clearHistory\":", "Г"),
    # своё у каждого
    ("закреплённый — не первым", Я, "    rooms.sort(key=lambda r: (int(member(r, who.id).get(\"pinnedAt\") or 0), ", "    rooms.sort(key=lambda r: (", "Д"),
    ("«без звука» — у всех сразу", Я, "        me[\"muted\" if op == \"muteRoom\" else \"archived\"] = p[\"active\"]\n", "        for k in r[\"members\"]:\n            k[\"muted\" if op == \"muteRoom\" else \"archived\"] = p[\"active\"]\n", "Д"),
    ("чат без звука растит число на кнопке", Я, "        if me.get(\"archived\") or me.get(\"muted\") or me", "        if me.get(\"archived\") or me", "Д"),
    ("чат из архива растит число на кнопке", Я, "        if me.get(\"archived\") or me.get(\"muted\") or me", "        if me.get(\"muted\") or me", "Д"),
    ("«прочитано» из списка — только на вид", Я, "        me[\"seen\"], me[\"manual\"] = max(int(me.get(\"seen\") or 0), through), False\n", "        me[\"manual\"] = False\n", "Д"),
    ("собеседник видит, что я очистил у себя", Я, "low if m[\"u\"] == who.id else int(m.get(\"after\") or 0) for m in inside", "floor(m) for m in inside", "Д"),
    ("до очищенного можно дотянуться", Я, "if mid in Sight(me) else None", "if mid in Sight({**me, \"cleared\": 0}) else None", "Д"),
    ("очищенное остаётся на экране", Я, "    return [_for(uid, m, sees) for m in msgs if m[\"id\"] in sees]\n", "    return [_for(uid, m, sees) for m in msgs if m[\"id\"] not in sees.gone]\n", "Д"),
    ("удалил у себя — пропало у всех", Я, "        await _forget(r, me, p.get(\"ids\"))\n", "        for m in r[\"members\"]:\n            await _forget(r, m, p.get(\"ids\"))\n", "Д"),
    ("удалённое у себя осталось на экране", Я, "    return [_for(uid, m, sees) for m in msgs if m[\"id\"] in sees]\n", "    return [_for(uid, m, sees) for m in msgs if m[\"id\"] > sees.low]\n", "Д"),
    ("удалил у себя, а страница не знает", Я, "\"v\": f\"{t.ver}.{low}.{len(sees.gone)}\"}", "\"v\": f\"{t.ver}.{low}\"}", "Д"),
    ("удалённое у себя числится непрочитанным", Я, "m[\"id\"] > edge and m[\"id\"] in sees and m[\"author\"] != me", "m[\"id\"] > edge and m[\"author\"] != me", "Д"),
    ("удалённое у себя старше сотни числится непрочитанным", Я, "\"_id\": sees.ids(edge, t.msgs[0][\"id\"]),", "\"_id\": {\"$gt\": edge, \"$lt\": t.msgs[0][\"id\"]},", "Д"),
    ("удалил у себя старое, а число прежнее", Я, "    k = (edge, me[\"u\"], len(sees.gone))\n", "    k = (edge, me[\"u\"])\n", "Д"),
    ("удалённое у себя можно процитировать и переслать", Я, "if mid in Sight(me) else None", "if mid > floor(me) else None", "Д"),
    ("цитата удалённого у себя осталась", Я, ["    if not card and heard is None and not (m[\"reply\"] and m[\"reply\"] not in sees):", "    if m[\"reply\"] and m[\"reply\"] not in sees:"],
     ["    if not card and heard is None and not (m[\"reply\"] and m[\"reply\"] <= sees.low):", "    if m[\"reply\"] and m[\"reply\"] <= sees.low:"], "Д"),
    ("удалил у себя — истории выше будто нет", Я, "    if t.full or not any(m[\"id\"] in sees.gone for m in t.msgs):\n", "    if True:\n", "Д"),
    ("удалённое у себя возвращается со старыми страницами", Я, "            q[\"$nin\"] = list(self.gone)\n", "            pass\n", "Д"),
    ("удалил у себя старое, а оно на экране", Я, "        me[\"arch\"] = int(me.get(\"arch\") or 0) + 1\n", "        pass\n", "Д"),
    ("удалил у себя свежее — страница перечитывает всю историю", Я, "    if t.msgs and min(ids) < t.msgs[0][\"id\"]: ", "    if True: ", "Д"),
    ("повтор «удалить у себя» — ошибка", Я, "await _picked(r, {**me, \"gone\": ()}, ids)", "await _picked(r, me, ids)", "Д"),
    ("удалённое у себя не даёт убрать чат", Я, "    later = await _last_id(r[\"_id\"], me, before)\n", "    later = await _last_id(r[\"_id\"], {\"after\": floor(me)}, before)\n", "Д"),
    ("очистил — удалённое у себя помним вечно", Я, "        me[\"gone\"] = [i for i in me[\"gone\"] if i > before]\n", "        pass\n", "Д"),
    ("поиск находит удалённое у себя", Я, "        if m[\"_id\"] in sees[m[\"room\"]]:\n", "        if m[\"_id\"] > sees[m[\"room\"]].low:\n", "Д"),
    ("файл из удалённого у себя открывается", Я, "m[\"_id\"] in Sight(member(r, uid)), 404,", "m[\"_id\"] > floor(member(r, uid)), 404,", "Д"),
    ("новое сообщение не возвращает убранный чат", Я, "            k[\"hidden\"] = False\n", "            pass\n", "Д"),
    ("убрали чат вместе с только что пришедшим", Я, "hidden=not later)", "hidden=True)", "Д"),
    ("фон — любая строка", Я, "need(isinstance(p.get(\"value\"), str) and p[\"value\"] in WALLPAPERS, 400,", "need(isinstance(p.get(\"value\"), str), 400,", "Д"),
    ("тема чата — у каждого своя", Я, "    return mine if mine != \"default\" else (room.get(\"theme\") or \"default\")\n", "    return mine\n", "Д"),
    ("«Любви» в списке тем нет", Я, "\"forest\", \"love\", \"photo\")", "\"forest\", \"photo\")", "Д"),
    ("фото с телефона — фон и собеседнику", Я, "        if p[\"value\"] in (\"photo\", \"photo-day\"): ", "        if False: ", "Д"),
    ("общая тема не снимает свой фон", Я, "            for m in r[\"members\"]:\n                m[\"wallpaper\"] = \"default\"\n",
     "            for m in ():\n                m[\"wallpaper\"] = \"default\"\n", "Д"),
    # своя запись о человеке
    ("свою запись о человеке видят все", Я, "x.team_contacts.find({\"viewer\": who.id})}", "x.team_contacts.find({})}", "Д"),
    ("запись о себе", Я, "    x, target = _x(), checked(p.get(\"user\"))\n    need(target != who.id)\n", "    x, target = _x(), checked(p.get(\"user\"))\n", "Д"),
    ("запись о том, кого не видишь", Я, "    need(seen, 404, \"Нет в команде\")\n", "", "Д"),
    ("исходное имя человека теряется", Я, "            u[\"originalName\"] = u[\"name\"]\n", "            u[\"originalName\"] = \"\"\n", "Д"),
    ("своё имя человека на экран не идёт", Я, "            u[\"name\"] = \" \".join((u[\"contact\"][\"first\"], u[\"contact\"][\"last\"])).strip() or u[\"originalName\"]\n", "", "Д"),
    ("поправили имя — фото стёрлось", Я, "        picture = (old or {}).get(\"picture\") or \"\"\n", "        picture = \"\"\n", "Д"),
    ("пустая запись остаётся", Я, "    if not any((first, last, note, picture)):\n", "    if False:\n", "Д"),
    ("фото контакта — в любом формате", Я, "    need(value.startswith(JPEG_URI), 400, \"Нужно фото в формате JPEG\")\n", "", "Д"),
    ("фото контакта — любого размера", Я, "    need(len(value) <= MAX_PICTURE, 413, \"Слишком большое фото\")\n", "", "Д"),
    ("фото контакта каждый раз едет целиком", Я, "            if h not in has:\n", "            if True:\n", "Д"),
    ("имя в записи — любой длины", Я, "    first = checked(p.get(\"first\"), 64, optional=True)\n", "    first = checked(p.get(\"first\"), 6400, optional=True)\n", "Д"),
    ("один негодный, а остальные уже изменились", Я, "        r, me = await _access(who, rid)\n        if action in", "        r, me = await _access(who, rid)\n        me[\"archived\"] = action == \"archive\"\n        await _save(r, \"members\")\n        if action in", "Д"),
    # папки
    ("устаревший набор папок затирает новый", Я, "    need(asked == version, 409, \"Настройки папок изменились. Обновите список\")\n", "", "Е"),
    ("в папку кладём чужой чат", Я, "                need(set(values) <= visible, 403, \"Один из чатов недоступен\")\n", "                pass\n", "Е"),
    ("цвет папки — любая строка", Я, "        need(color in FOLDER_COLORS)\n", "", "Е"),
    ("папок сколько угодно", Я, "len(raw) <= MAX_FOLDERS, 400, \"Допустимо", "True, 400, \"Допустимо", "Е"),
    ("действие папки — на все чаты", Я, "        if f and kind not in f[\"types\"] and r[\"_id\"] not in f[\"include\"]:\n            continue\n", "", "Е"),
    ("по ссылке видны чужие чаты", Я, "    _keep([f], mine & theirs)\n", "    _keep([f], theirs)\n", "Е"),
    ("код папки лежит в базе открыто", Я, "insert_one({\"_id\": folder_digest(code), \"uid\"", "insert_one({\"_id\": folder_digest(code), \"code\": code, \"uid\"", "Е"),
    ("код папки вечный", Я, "ok = row and row[\"expires\"] > now() and d", "ok = row and d", "Е"),
    ("набор сменился, а код действует", Я, ["    await x.team_shares.delete_many({\"uid\": uid}) ", " and int(d.get(\"fv\") or 0) == row[\"version\"]\n"], ["    pass ", "\n"], "Е"),
    ("чужой папкой можно делиться", Я, "        need(own == who.id, 403, \"Можно поделиться только своей папкой\")\n", "", "Е"),
    ("добавил дважды — папок две", Я, "    if not any(f[\"id\"] == target for f in folders):\n", "    if True:\n", "Е"),
    ("получателю виден чужой номер папки", Я, "    if actor == own:\n        return source\n", "    if True:\n        return source\n", "Е"),
    ("карточку папки можно переслать", Я, "    need(not any(m.get(\"card\") for m in items), 403, \"Карточки папок нельзя пересылать\")\n", "", "Е"),
    ("карточку папки можно поправить", Я, "        need(not m.get(\"card\"), 403, \"Карточку папки нельзя изменить\")\n", "", "Е"),
    # поиск
    ("поиск достаёт историю до входа", Я, "        if m[\"_id\"] in sees[m[\"room\"]]:\n", "        if True:\n", "Ж"),
    ("знаки в запросе — команды", Я, "{\"$regex\": re.escape(term)}", "{\"$regex\": term}", "Ж"),
    ("большие и малые буквы — разные", Я, "    term = checked(query, 160).casefold()\n", "    term = checked(query, 160)\n", "Ж"),
    ("удалённое находится", Я, ["list(sees)}, \"deleted\": False, \"s\"", "\"text\": \"\", \"s\": \"\", \"edited\""], ["list(sees)}, \"s\"", "\"text\": \"\", \"edited\""], "Ж"),
    ("поправили, а ищется по-старому", Я, "{\"$set\": {\"edited\": True, \"text\": text,\n                                                                 \"s\": _words(text, f)}}", "{\"$set\": {\"edited\": True, \"text\": text}}", "Ж"),
    ("поиск в архиве ищет везде", Я, "if not me.get(\"hidden\") and (me.get(\"archived\") or not archived):", "if not me.get(\"hidden\"):", "Ж"),
    ("страница поиска — не сорок", Я, "\nSEARCH_PAGE = 40\n", "\nSEARCH_PAGE = 400\n", "Ж"),
    ("запрос любой длины", Я, "    term = checked(query, 160).casefold()\n", "    term = checked(query, 9999).casefold()\n", "Ж"),
    # файлы
    ("файл открывает посторонний", Я, ["{\"_id\": f[\"room\"], \"members.u\": uid})", "    need(m and m[\"_id\"] in Sight(member(r, uid)), 404,"], ["{\"_id\": f[\"room\"]})", "    need(m, 404,"], "З"),
    ("чужую загрузку можно отправить", Я, "{\"_id\": fid, \"room\": r[\"_id\"], \"author\": who.id, \"msg\": None,", "{\"_id\": fid, \"room\": r[\"_id\"], \"msg\": None,", "З"),
    ("файл прикрепляется к двум сообщениям", Я, ["\"author\": who.id, \"msg\": None,\n", "    need(f and not await _x().team_messages.find_one({\"file\": fid}, {\"_id\": 1}), 409,"], ["\"author\": who.id,\n", "    need(f, 409,"], "З"),
    ("верим типу со слов страницы", Ф, "    need(ok and (not voice", "    need(ok is not None and (not voice", "З"),
    ("принимаем страницы и рисунки с кодом", Ф, "        \"text/plain\": True, **", "        \"text/plain\": True, \"image/svg+xml\": True, \"text/html\": True, **", "З"),
    ("текст не проверяем", Ф, "        need(b\"\\x00\" not in body, 415, NOT_IT)\n        try:\n            body.decode(\"utf-8\")", "        try:\n            body.decode(\"latin-1\")", "З"),
    ("имя файла — с путём", Ф, "    need(not _BAD_NAME.search(name))\n", "", "З"),
    ("размер без предела", Р, ["    need((request.content_length or 1) <= tf.MAX_FILE, 413, tf.TOO_BIG)\n", "                need(size <= tf.MAX_FILE, 413, tf.TOO_BIG)\n"], ["", ""], "З"),
    ("пустой файл принимаем", Р, "        need(size, 413, tf.TOO_BIG)\n", "", "З"),
    ("файл открывается страницей", Р, "\"attachment; filename*", "\"inline; filename*", "З"),
    ("пересланное — без пометки", Я, "file=file, forwarded=True,\n", "file=file, forwarded=False,\n", "З"),
    ("повтор пересылки плодит копии", Я, ["        if old.get(\"done\"):\n            return\n", "once = \"fw_\" + _key(key, rid, m[\"_id\"])"], ["", "once = \"fw_\" + _key(key, rid, m[\"_id\"], token())"], "З"),
    ("размер снимка до ленты не доходит", Я, "        if f.get(\"w\"):\n            out[\"file\"].update(w=f[\"w\"], h=f[\"h\"])\n", "", "З"),
    ("размер снимка не записан", Я, "            **({\"w\": shot[0], \"h\": shot[1]} if shot else {}), **", "            **", "З"),
    ("посланное файлом — без пометки", Я, "        if f.get(\"doc\"):\n            out[\"file\"][\"doc\"] = True\n", "", "З"),
    ("пометка «файлом» не записана", Я, " **({\"doc\": True} if doc else {})})\n", "})\n", "З"),
    ("пометка «файлом» — чему угодно", Р, "p.get(\"doc\") is True and not video and mime.startswith((\"image/\", \"video/\"))", "p.get(\"doc\") is True", "З"),
    ("в найденном пометки «файлом» нет", Я, "for k in (\"round\", \"doc\") if f.get(k)", "for k in (\"round\",) if f.get(k)", "З"),
    ("посланное файлом попадает в альбом", Я, " and not files[name].get(\"doc\"), 415,", ", 415,", "З"),
    ("ещё раз уходит и то, чего не видишь", Я, "        src = await file_for(who.id, again)\n", "        src = await x.team_files.find_one({\"_id\": again})\n        need(src, 404)\n", "З"),
    ("голосовое уходит файлом", Я, "        need(not src.get(\"voice\") and not src.get(\"round\"), 400, \"Отправить можно только файл\")\n", "", "З"),
    ("посланное ещё раз не отличить от другого", Я, "        body.append(\"again:\" + again)\n", "", "З"),
    ("и файл, и прежний — берём оба", Я, "        need(not fid and \"folderCode\" not in p, 400, \"Отправьте файл отдельным сообщением\")\n", "", "З"),
    ("под скрепкой повторы", Я, "shelf.setdefault(f[\"blob\"],", "shelf.setdefault(f[\"_id\"],", "З"),
    ("под скрепкой старое сверху", Я, "find({**plain, **q}).sort(\"ts\", -1)", "find({**plain, **q}).sort(\"ts\", 1)", "З"),
    ("под скрепкой чужие бумаги", Я, "((own, {\"author\": who.id, \"$or\"", "((own, {\"$or\"", "З"),
    ("под скрепкой картинки", Я, "{\"$not\": re.compile(\"^(image|video|audio)/\")}", "{\"$not\": re.compile(\"^(video|audio)/\")}", "З"),
    ("под скрепкой голосовые", Я, "plain = {\"msg\": {\"$ne\": None}, \"voice\": False, ", "plain = {\"msg\": {\"$ne\": None}, ", "З"),
    ("под скрепкой стёртое", Я, " and f[\"msg\"] in sees.get(f[\"room\"], ())", "", "З"),
    ("ширина и высота снимка перепутаны", Р, "p.get(k) for k in \"wh\")", "p.get(k) for k in \"hw\")", "З"),
    ("размер снимка берётся любой", Р, "    if not all(type(n) is int and 0 < n <= 20000 for n in shot):\n        shot = None\n", "", "З"),
    ("негодный размер — и снимок не принят", Р, "for n in shot):\n        shot = None\n", "for n in shot):\n        need(shot == (None, None))\n        shot = None\n", "З"),
    ("размер снимка — не целый", Р, "all(type(n) is int and 0 < n", "all(isinstance(n, (int, float)) and 0 < n", "З"),
    ("размер снимка без предела", Р, "0 < n <= 20000 for n in shot", "0 < n for n in shot", "З"),
    ("удалили исходное — пропала и копия", Я, "        return [b for b in blobs if not await _x().team_files.find_one({\"blob\": b}, {\"_id\": 1})]\n", "        return list(blobs)\n", "З"),
    ("удалённое остаётся на диске", Р, "    _unlink(await tc.let_go())\n\n\ndef _after", "    await tc.let_go()\n\n\ndef _after", "З"),
    ("неотправленное ушедшего остаётся на диске", Р, "    _unlink(fx.unlink)\n", "", "З"),
    ("брошенные загрузки копятся", Я, "find({\"msg\": None, \"ts\": {\"$lt\": now() - DRAFT_MS}})", "find({\"msg\": None, \"ts\": {\"$lt\": now() - DRAFT_MS * 9}})", "З"),
    # голосовые
    ("длительность — со слов страницы", Р, "            tmp, seconds, wave = await tf.accept_voice(tmp, who.id)\n", "            tmp, _s, wave = await tf.accept_voice(tmp, who.id)\n", "И"),
    ("рисунок громкости ровный", Ф, "    return [max(2, round(16 * (v / top) ** 0.62)) for v in out]\n", "    return [9 for v in out]\n", "И"),
    ("голосовое не сводим", Ф, "        inputs, graph, gain = _sound(path, True, MAX_VOICE + 1)\n",
     "        inputs, graph, gain = [\"-i\", str(path)], \"[0:a:0]anull[snd]\", None\n", "И"),
    ("запись с айфона не сводим", Ф, "        inputs, graph, gain = _sound(path, True, MAX_VOICE + 1)\n",
     "        inputs, graph, gain = ([\"-i\", str(path)], \"[0:a:0]anull[snd]\", None) if stream[\"codec_name\"] == \"aac\" else _sound(path, True, MAX_VOICE + 1)\n", "И"),
    ("запись с айфона не принимаем", Ф, "(\"ogg\", \"opus\"), (\"mov\", \"aac\"), ", "(\"ogg\", \"opus\"), ", "И"),
    ("запись после обрезки не принимаем", Ф, ", (\"mov\", \"opus\"), (\"wav\", \"pcm_s16le\"))", ", (\"mov\", \"opus\"))", "И"),
    ("WAV — любой", Ф, "                or (box, stream[\"codec_name\"]) not in _VOICE_KINDS):\n", "                or (box, stream[\"codec_name\"]) not in (*_VOICE_KINDS, (\"wav\", \"pcm_u8\"))):\n", "И"),
    ("рисунок — по звуку до сведения", Ф, "graph + \";[snd]asplit[sndfile][sndpcm]\"", "graph + \";[snd]anull[sndfile];[0:a:0]anull[sndpcm]\"", "И"),
    ("запись длиннее двух минут", Ф, "\nMAX_VOICE = 121 ", "\nMAX_VOICE = 1210 ", "И"),
    ("расшифровываем неотправленное", Я, "find({\"asr\": \"queued\", \"msg\": {\"$ne\": None}, \"next\"", "find({\"asr\": \"queued\", \"next\"", "И"),
    ("в пересланной копии текста нет", Я, "find({\"blob\": blob, \"asr\": \"queued\"}):", "find({\"blob\": blob, \"asr\": \"queued\"}).limit(1):", "И"),
    ("движок занят — бросаем запись", Р, "            if tries <= len(VOICE_PAUSES):\n", "            if False:\n", "И"),
    ("по словам записи не найти", Я, "{\"$set\": {\"s\": _words(m[\"text\"], f)}}", "{\"$set\": {\"s\": _words(m[\"text\"])}}", "И"),
    ("длинная запись — одним куском", Ф, "    while len(pcm) > 60 * _RATE:\n", "    while False:\n", "И"),
    ("удалили запись, а мы её слушаем", Я, "    if file:\n        await x.team_files.delete_one({\"_id\": file[\"_id\"]})\n    await _changed", "    await _changed", "И"),
    # «Отмена» после «Удалить у всех»
    ("вернуть может любой", Я, "k and k[\"by\"] == who.id and k[\"till\"] > now()", "k and k[\"till\"] > now()", "Т"),
    ("вернуть можно и через час", Я, "k and k[\"by\"] == who.id and k[\"till\"] > now()", "k and k[\"by\"] == who.id", "Т"),
    ("повтор возврата — ошибка", Я, "    items = [m for m in await _picked(r, me, ids) if m.get(\"deleted\")]\n", "    items = await _picked(r, me, ids)\n", "Т"),
    ("вернулись одни слова", Я, "{\"$set\": {n: v for n, v in m.items() if n != \"_id\"}})\n        del _BACK", "{\"$set\": {\"text\": m[\"text\"], \"deleted\": False}})\n        del _BACK", "Т"),
    ("вернулось без вложения", Я, "            await x.team_files.insert_one(file)\n            fx.voice |=", "            fx.voice |=", "Т"),
    ("закреп не вернулся", Я, "        if k[\"pin\"] is not None and len(pins) < 10:\n", "        if False:\n", "Т"),
    ("закреп вернулся последним", Я, "            r[\"pins\"] = pins[:k[\"pin\"]] + [m[\"_id\"]] + pins[k[\"pin\"]:]\n", "            r[\"pins\"] = pins + [m[\"_id\"]]\n", "Т"),
    ("закрепов стало одиннадцать", Я, "        if k[\"pin\"] is not None and len(pins) < 10:\n", "        if k[\"pin\"] is not None:\n", "Т"),
    ("вернул старое, а страница не знает", Я, "            await _save(r, \"pins\")\n        await _changed(r, m[\"_id\"])\n", "            await _save(r, \"pins\")\n        _stale(r[\"_id\"])\n", "Т"),
    ("уборка стирает то, что ещё могут вернуть", Я, "    return _kept() | {f[\"blob\"]", "    return {f[\"blob\"]", "Т"),
    ("байты стёрли, а копию ещё могли вернуть", Я, " if k[\"file\"]} - _kept()\n", " if k[\"file\"]}\n", "Т"),
    ("за удалённым никто не зашёл", Я, "    fx.back = True\n", "", "Т"),
    ("возвращённое голосовое не дочитали", Я, "            fx.voice |= file.get(\"asr\") == \"queued\"\n        await x.team_messages", "        await x.team_messages", "Т"),
    ("срок вышел, а память не пустеет", Я, "for k in map(_BACK.pop, late) if", "for k in map(_BACK.get, late) if", "Т"),
    ("точка гаснет, стоит сообщение прочитать", Я, "        await _mark(r, me, False, m[\"_id\"])\n", "        await _mark(r, me, False, m[\"_id\"])\n"
     "        await x.team_messages.update_one({\"_id\": m[\"_id\"]}, {\"$push\": {\"heard\": who.id}})\n        _stale(rid)\n", "И"),
    ("автор гасит точку сам", Я, "        if m[\"author\"] != who.id and who.id not in m.get(\"heard\"", "        if who.id not in m.get(\"heard\"", "И"),
    ("послушали, а точка стоит", Я, "{\"$push\": {\"heard\": who.id}})\n            await _changed(r, m[\"_id\"])\n", "{\"$push\": {\"heard\": who.id}})\n", "И"),
    ("у автора точка гаснет, только когда послушали его самого", Я, "(not heard if m[\"author\"] == uid else uid not in heard)", "(uid not in heard)", "И"),
    ("послушал один — погасла у всех", Я, "(not heard if m[\"author\"] == uid else uid not in heard)", "(not heard)", "И"),
    ("точка у любого вложения", Я, "        if file.get(\"voice\") or file.get(\"round\"):\n            m[\"heard\"]", "        if True:\n            m[\"heard\"]", "И"),
    ("у кружка точки нет", Я, "        if file.get(\"voice\") or file.get(\"round\"):\n            m[\"heard\"]", "        if file.get(\"voice\"):\n            m[\"heard\"]", "И"),
    ("точка и у старых сообщений", Я, "        if m.get(\"heard\") is not None:\n            out[\"_heard\"] = m[\"heard\"]\n", "        out[\"_heard\"] = m.get(\"heard\") or []\n", "И"),
    ("видно, кто слушал", Я, "if k not in (\"_card\", \"_heard\")}", "if k != \"_card\"}", "И"),
    ("две записи разом", "support_stt.py", "    async with _ONE:\n", "    if True:\n", "И"),
    # видеосообщения
    ("кружком считаем всё, что так назвали", Р, "p.get(\"round\") is True", "bool(p.get(\"round\"))", "П"),
    ("голосовое и кружок разом", Р, "    need(not (voice and video))\n", "", "П"),
    ("кружком идёт не видео", Р, "            need(mime in (\"video/webm\", \"video/mp4\", \"video/quicktime\"), 415, \"Для видеосообщения нужен видеофайл\")\n", "", "П"),
    ("длительность кружка — со слов страницы", Р, "            tmp, seconds, mime, name = await tf.accept_round(tmp, who.id)\n", "            tmp, _s, mime, name = await tf.accept_round(tmp, who.id)\n", "П"),
    ("длительность кружка странице не отдаём", Р, "**({\"duration\": seconds} if voice or video else {})", "**({\"duration\": seconds} if voice else {})", "П"),
    ("кружок не расшифровываем", Р, "asr=\"queued\" if (voice or video) and", "asr=\"queued\" if voice and", "П"),
    ("расшифровываем и обычное видео", Р, "asr=\"queued\" if (voice or video) and", "asr=\"queued\" if", "П"),
    ("признак кружка не сохраняется", Я, "\"next\": 0, **({\"round\": True} if video else {}),\n", "\"next\": 0,\n", "П"),
    ("в истории кружок — файлом", Я, "        if f.get(\"round\"):\n            out[\"file\"][\"round\"] = True\n", "", "П"),
    ("в поиске кружок — файлом", Я, "for k in (\"round\", \"doc\") if f.get(k)", "for k in (\"doc\",) if f.get(k)", "П"),
    ("в предпросмотре приглашения кружок — файлом", Я, "\"duration\", \"round\", \"doc\") if k in f}", "\"duration\", \"doc\") if k in f}", "П"),
    ("в предпросмотре приглашения — адрес файла", Я, "(\"name\", \"mime\", \"voice\", \"duration\", \"round\", \"doc\") if k in f}", "(\"id\", \"name\", \"mime\", \"voice\", \"duration\", \"round\", \"doc\") if k in f}", "П"),
    ("пересланный кружок — файлом", Я, "    file = {**src, \"_id\": token(),", "    file = {**{k: v for k, v in src.items() if k != \"round\"}, \"_id\": token(),", "П"),
    ("кружок длиннее минуты", Ф, "\nMAX_ROUND = 60 ", "\nMAX_ROUND = 600 ", "П"),
    ("кружок без запаса на остановку записи", Ф, "    if not 0.3 <= seconds <= MAX_ROUND + 1:\n", "    if not 0.3 <= seconds <= MAX_ROUND:\n", "П"),
    ("кадр кружка любого размера", Ф, "\nROUND_TAKE = 1080 ", "\nROUND_TAKE = 9999 ", "П"),
    ("камеру без малого кадра не принимаем", Ф, "\nROUND_TAKE = 1080 ", "\nROUND_TAKE = 480 ", "П"),
    ("крупный кадр кружка так и лежит крупным", Ф, "\nROUND_SIDE = 480 ", "\nROUND_SIDE = 4800 ", "П"),
    ("крупный кадр с айфона берём как есть", Ф, "v[\"codec_name\"] == \"h264\" and side <= ROUND_SIDE\n", "v[\"codec_name\"] == \"h264\"\n", "П"),
    ("кадр кружка меньше 480", Ф, "\nROUND_SIDE = 480 ", "\nROUND_SIDE = 479 ", "П"),
    ("кадр кружка не квадратный", Ф, "not 0 < side == int(v[\"height\"]) <= ROUND_TAKE", "not 0 < side <= ROUND_TAKE", "П"),
    ("кружок с андроида остаётся WebM", Ф, "    for make in ((mastered, plain) if audio else (plain,)):\n", "    for make in ():\n", "П"),
    ("звук кружка не сводим", Ф, "    for make in ((mastered, plain) if audio else (plain,)):\n", "    for make in (plain,):\n", "П"),
    ("кружок без звука не принимаем", Ф, "    for make in ((mastered, plain) if audio else (plain,)):\n",
     "    if not audio:\n        raise ValueError(\"format\")\n    for make in ((mastered, plain) if audio else (plain,)):\n", "П"),
    # альбомы
    ("альбом из одиннадцати фото", Я, "\nMAX_ALBUM = 10 ", "\nMAX_ALBUM = 11 ", "Р"),
    ("десять фото — уже много", Я, "\nMAX_ALBUM = 10 ", "\nMAX_ALBUM = 9 ", "Р"),
    ("альбом из одного фото", Я, "2 <= len(ids) <= MAX_ALBUM", "1 <= len(ids) <= MAX_ALBUM", "Р"),
    ("одно фото в альбоме дважды", Я, "    need(len(set(ids)) == len(ids), 400, \"Вложения не должны повторяться\")\n", "", "Р"),
    ("альбом вместе с файлом и папкой", Я, "    need(\"file\" not in p and \"folderCode\" not in p, 400, \"Отправьте альбом отдельно\")\n", "", "Р"),
    ("в альбоме — любой файл", Я, "            need(files[name][\"mime\"].startswith(\"image/\") and not files[name].get(\"doc\"), 415,\n                 \"В альбом можно добавить только фотографии\")\n", "", "Р"),
    ("отказ оставляет в чате половину альбома", Я, ["            need(files[name][\"mime\"].startswith(\"image/\") and not files[name].get(\"doc\"), 415,\n                 \"В альбом можно добавить только фотографии\")\n",
                                                    "            n = await _post(fx, r, who.id, \"\" if i else text,"],
     ["", "            need(files[name][\"mime\"].startswith(\"image/\") and not files[name].get(\"doc\"), 415,\n                 \"В альбом можно добавить только фотографии\")\n            n = await _post(fx, r, who.id, \"\" if i else text,"], "Р"),
    ("чужая загрузка — в своём альбоме", Я, "{\"_id\": fid, \"room\": r[\"_id\"], \"author\": who.id, \"msg\": None,", "{\"_id\": fid, \"room\": r[\"_id\"], \"msg\": None,", "Р"),
    ("загрузка из другого чата — в альбоме", Я, "{\"_id\": fid, \"room\": r[\"_id\"], \"author\": who.id, \"msg\": None,", "{\"_id\": fid, \"author\": who.id, \"msg\": None,", "Р"),
    ("у фото альбома нет общего ключа", Я, "file=files[name], album=album, ts=ts)", "file=files[name], ts=ts)", "Р"),
    ("страница не знает, что фото из альбома", Я, "    if m.get(\"album\") and not out[\"deleted\"]:\n        out[\"album\"] = m[\"album\"]\n", "", "Р"),
    ("у фото альбома разное время", Я, "file=files[name], album=album, ts=ts)", "file=files[name], album=album, ts=now() + i)", "Р"),
    ("подпись — у каждого фото", Я, "fx, r, who.id, \"\" if i else text, nonce=name", "fx, r, who.id, text, nonce=name", "Р"),
    ("ответ — у каждого фото", Я, "reply=None if i else reply,", "reply=reply,", "Р"),
    ("ответ альбомом на удалённое", Я, "    if reply is not None and not first:\n        need(not (await _message(r, me, reply)).get(\"deleted\"), 404, \"Исходное сообщение удалено\")\n", "", "Р"),
    ("альбом тому, кто не работает", Я, "    _reaches(r)\n    if reply is not None and not first:\n", "    if reply is not None and not first:\n", "Р"),
    ("повтор альбома — отказ", Я, "        if name not in there:\n", "        if True:\n", "Р"),
    ("повтор альбома плодит копии", Я, ["        if len(there) == len(ids):\n            return first[\"_id\"]\n", "    names = [nonce] + [\"al_\" + _key(r[\"_id\"], who.id, nonce, i) for",
                                       "    need(f and not await _x().team_messages.find_one({\"file\": fid}, {\"_id\": 1}), 409,", "\"author\": who.id, \"msg\": None,\n"],
     ["", "    names = [nonce] + [\"al_\" + _key(r[\"_id\"], who.id, nonce, i, token()) for", "    need(f, 409,", "\"author\": who.id,\n"], "Р"),
    ("оборванный альбом так и остаётся оборванным", Я, "        if len(there) == len(ids):\n", "        if True:\n", "Р"),
    ("дописанные фото — другим временем", Я, "first[\"ts\"] if first else now()", "now()", "Р"),
    ("дописали альбом — страница получает чужой номер", Я, "first[\"_id\"] if first else 0\n", "0\n", "Р"),
    ("под тем же именем — другой альбом", Я, "    if first:\n        need(first[\"fp\"] == fp, 409, \"Этот идентификатор уже использован\")\n", "    if first:\n", "Р"),
    ("имя снимка альбома можно назвать самому", Я, "startswith((\"fw_\", \"al_\"))", "startswith((\"fw_\", \"fw_\"))", "Р"),
    ("на альбом — по новости за каждое фото", Я, "    if (room[\"_id\"], author) not in fx.news: ", "    if True: ", "Р"),
    ("пересланный альбом рассыпается", Я, "            album = _key(key, rid, m[\"album\"])[:24] if albums[m.get(\"album\")] > 1 else \"\"\n", "            album = \"\"\n", "Р"),
    ("одно пересланное фото — альбомом", Я, "if albums[m.get(\"album\")] > 1 else", "if albums[m.get(\"album\")] > 0 else", "Р"),
    ("у пересланного альбома ключ исходного", Я, "album = _key(key, rid, m[\"album\"])[:24] if", "album = m[\"album\"] if", "Р"),
    ("пересланные фото — вразнобой", Я, "    mids = sorted(number(i) for i in ids)\n", "    mids = [number(i) for i in ids]\n", "Р"),
    ("удалённое фото — всё ещё в альбоме", Я, ["\"$unset\": {\"file\": \"\", \"card\": \"\", \"album\": \"\", \"heard\": \"\"}})", "    if m.get(\"album\") and not out[\"deleted\"]:\n"],
     ["\"$unset\": {\"file\": \"\", \"card\": \"\", \"heard\": \"\"}})", "    if m.get(\"album\"):\n"], "Р"),
    ("удаляют и чужой альбом", Я, "        need(all(m[\"author\"] == who.id for m in items), 403, \"Можно удалить только свои сообщения\")\n", "", "Р"),
    ("в поиске фото — просто файл", Я, "hit[\"file\"] = {\"name\": f[\"name\"], \"mime\": f[\"mime\"], ", "hit[\"file\"] = {\"name\": f[\"name\"], ", "Р"),
    ("в поиске не сказано, есть ли расшифровка", Я, "\"transcript\": f.get(\"transcript\") or \"\", \"asr\": f.get(\"asr\") or \"off\"}\n            hit",
     "\"transcript\": f.get(\"transcript\") or \"\"}\n            hit", "РП"),
    # живые обновления
    ("в событии — кто написал", Р, "await p.send(t=\"team\", unread=n,", "await p.send(t=\"team\", who=uid, unread=n,", "К"),
    ("новое сообщение не звякает", Р, "    _poke(uids, ring=True)\n", "    _poke(uids)\n", "К"),
    ("автор не узнаёт, что прочитали", Я, "        await _mark(r, me, False, m[\"_id\"])\n        fx.room(r)\n", "        await _mark(r, me, False, m[\"_id\"])\n", "К"),
    ("открытое приложение — не в сети", Я, "(bool(_fresh(uid, ONLINE_MS)) or bool(LIVE(d[\"key\"])))", "bool(_fresh(uid, ONLINE_MS))", "К"),
    ("видно, как печатаешь сам", Я, "        if m[\"u\"] == me[\"u\"] or not ACTIVE", "        if not ACTIVE", "К"),
    ("запись голосового не важнее печати", Я, "\"recording\" if \"recording\" in does else \"typing\"", "\"typing\"", "К"),
    ("закрыл приложение, а всё печатает", Р, "        tc.drop_presence(uid)\n", "", "К"),
    ("в звонках люди без чатов", Р, "    cr.SID = tc.sid\n", "", "К"),
    ("собеседник не узнаёт о новой теме", Я, "            await _save(r, \"members\", \"theme\")\n            fx.room(r)\n", "            await _save(r, \"members\", \"theme\")\n", "К"),
    ("в журнале не видно, был ли это видеозвонок", З, "                \"video\": bool(c.get(\"video\")),\n", "                \"video\": False,\n", "К"),
    ("звонившего из STAR в журнале не узнать", З, "        ident = next((str(u) for u in sorted(_star_ids()) if _star_name(u) == ident), ident)\n", "        pass\n", "К"),
    ("в журнале — дюжина звонков", З, "async def _recent(peer, limit: int = 40)", "async def _recent(peer, limit: int = 12)", "К"),
    # сообщение бота
    ("водителю — с именем", Р, "        if not key.startswith(\"drv:\"):\n", "        if True:\n", "Л"),
    ("бот пишет на каждое сообщение", Р, "    return not d or bool(d.get(\"notice\")) or not", "    return not d or not", "Л"),
    ("сообщение бота остаётся", Р, "        _spawn(cr._tg_delete(_address(tc.key_of(uid))[0], n[\"chat\"], n[\"mid\"]))\n", "", "Л"),
    ("бот пишет в скрытом режиме", Р, " or await cr.hidden(key):", ":", "Л"),
    ("бот пишет спрятанному в STAR", Р, " or await cr.hidden(key):", " or (key[:5] != \"star:\" and await cr.hidden(key)):", "Л"),
    ("бот пишет из чата без звука", (Я, Р),
     ([" and not m.get(\"muted\") and not m.get(\"archived\")]", "        if me.get(\"archived\") or me.get(\"muted\") or me"],
      "        if not (me.get(\"muted\") or me.get(\"archived\")):\n            t = "),
     ([" and not m.get(\"archived\")]", "        if me.get(\"archived\") or me"], "        if not me.get(\"archived\"):\n            t = "), "Л"),
    ("бот пишет о прочитанном", Р, "        if _busy(uid) or not await tc.badge(uid):\n", "        if _busy(uid):\n", "Л"),
    ("бот пишет уехавшему", Р, [" or not tc.ACTIVE(d[\"key\"]) or tc.online", "        chat = (staff.driver_chats(name) or [0])[0]\n"], [" or tc.online", "        chat = staff.DRIVER_TG.get(name) or 700810\n"], "Л"),
    ("о приглашении бот молчит", Р, "        _spawn(_notify(uid, rid, \"Приглашение в группу\"))\n", "", "Л"),
    ("кнопка бота открывает не чаты", Р, "{\"url\": url + \"/?team=1\"}", "{\"url\": url}", "Л"),
    # обмен и следы
    ("страница каждый раз получает всё", Р, "    if p.get(\"tag\") == tag and not any(", "    if False and not any(", "М"),
    ("сообщения всех чатов — каждый раз", Я, "        if have.get(r[\"_id\"]) != d[\"v\"]:\n", "        if True:\n", "М"),
    ("очистил у себя, а страница не знает", Я, "\"v\": f\"{t.ver}.{low}.{len(sees.gone)}\"}", "\"v\": f\"{t.ver}.{len(sees.gone)}\"}", "М"),
    ("переписка — в журнале сервера", Р, "    out, fx = await tc.act(who, await _body(request, 64 * 1024))\n", "    p = await _body(request, 64 * 1024)\n    log.info(f\"[team] {p}\")\n    out, fx = await tc.act(who, p)\n", "Л"),
]
РАЗОМ = 6


def _заготовка(п) -> tuple:
    """→ ({файл: испорченный текст}, '') или ({}, что не так с самой порчей). Порча двух файлов: имена, «было»
    и «стало» — парами."""
    имя, файл, было, стало, _ = п
    out = {}
    for ф, б, с in ([(файл, было, стало)] if isinstance(файл, str) else zip(файл, было, стало)):
        out[ф], беда = _испортить(ф, б, с)
        if беда:
            return {}, беда
    return out, ""


def _испортить(файл, было, стало) -> tuple:
    src = Path(ROOT, файл).read_text(encoding="utf-8")
    for a, b in zip([было] if isinstance(было, str) else было, [стало] if isinstance(стало, str) else стало):
        if src.count(a) != 1:
            return "", f"образец встречается {src.count(a)} раз: {a[:70]!r}"
        src = src.replace(a, b)
    try:
        compile(src, файл, "exec")
    except SyntaxError as e:
        return "", f"не разбирается: {e}"
    return src, ""


def _испорченный(папка, k, п) -> tuple:
    файлы, беда = _заготовка(п)
    if беда:
        return п[0], None, беда
    d = Path(папка, str(k))
    d.mkdir()
    for файл, src in файлы.items():
        (d / файл).write_text(src, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--итог", "--часть=" + п[4]], capture_output=True, text=True,
                           timeout=120, env={**os.environ, "TEAM_TEST_BROKEN": str(d)})
        итог = json.loads(r.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        return п[0], None, "не уложилась во время"
    except (ValueError, IndexError):
        return п[0], None, "прогон упал: " + r.stderr[-300:]
    return п[0], итог["провалы"], итог["упал"]


def порчи(слово="") -> bool:
    раздел("О. Порчи")
    взять = [п for п in ПОРЧИ if слово in п[0]]
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(РАЗОМ) as ex:
        вышло = list(ex.map(lambda kp: _испорченный(папка, *kp), enumerate(взять)))
    мимо = []
    for имя, провалы, беда in вышло:
        поймана = bool(провалы) and not беда
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (беда or (f"«{провалы[0]}»" + (f" и ещё {len(провалы) - 1}" if len(провалы) > 1 else "")
                                                                            if провалы else "не поймана")))
        if not поймана:
            мимо.append(имя)
    print("\nПОРЧИ:", f"{len(взять)}, все пойманы" if not мимо else f"не пойманы {len(мимо)} из {len(взять)}: {мимо}")
    return not мимо


def main():
    дано = {a.split("=")[0]: a.partition("=")[2] for a in sys.argv[1:]}
    какие = дано.get("--часть") or "".join(СЦЕНАРИИ)
    if "--итог" in дано:                                           # прогон порчи: одной строкой, для старшего процесса
        ТИХО[0], упал = True, ""
        try:
            asyncio.run(прогон(какие))
        except Exception as e:                                     # noqa: BLE001
            упал = f"прогон упал: {type(e).__name__}: {e}"[:300]
        print(json.dumps({"провалы": FAIL, "упал": упал}, ensure_ascii=False))
        return 0
    if "--порча" in дано:
        return 0 if порчи(дано["--порча"]) else 1
    asyncio.run(прогон(какие))
    print("\nИТОГ:", f"все прошли — пунктов {ВСЕГО[0]}" if not FAIL else f"провалено: {FAIL}")
    if FAIL:
        return 1
    if "--без-порч" in дано or "--часть" in дано:
        return 0
    return 0 if порчи() else 1


if __name__ == "__main__":
    sys.exit(main())
