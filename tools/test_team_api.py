"""Чаты сотрудников: сервер (пакет «AMBAR Team Messenger», 30 дек 2026).

Настоящее приложение (api_server.build_app) на базе в памяти. Вход — настоящей
подписью телеграма трёх ботов, запросы по HTTP, живые обновления — настоящим
сокетом звонков. Люди выдуманы, телеграм подменён: наружу не уходит ничего.

  А. вход: водитель, оператор, планшет, STAR; отвязан, уехал, закрыт вход, заблокирован;
  Б. кто кого видит — как в звонках; номеров телеграма нет ни в одном ответе;
  В. чат на двоих: один на пару, повтор отправки, правка, реакции, ответы, страницы;
  Г. группы: защищённых только приглашением, история с момента входа, кто управляет;
  Д. своё у каждого: закрепить, без звука, архив, убрать, очистить, фон;
  Е. папки: свои, по ссылке, карточкой в чате;
  Ж. поиск; З. файлы; И. голосовые и расшифровка;
  К. живые обновления и «в сети»; Л. сообщение бота закрытому приложению;
  М. страница получает только то, что изменилось; Н. в журнале нет переписки;
  О. порчи: каждая ломает одно правило сервера. Испорченный файл лежит в своей папке
     и подменяет настоящий в отдельном процессе; поймана — только если провален пункт,
     а не упал сам прогон.

    python3 tools/test_team_api.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, hashlib, hmac, json, os, re, struct, subprocess, sys, tempfile, time, urllib.parse, zlib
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


async def файл(кто, rid, name="заметка.txt", mime="text/plain", data=b"hello", voice=False, duration=0):
    meta = urllib.parse.quote(json.dumps({"room": rid, "name": name, "mime": mime, "voice": voice, "duration": duration}))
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


def _png(w=2, h=2):
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\xd0\xa0\x40" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


_ЗВУК = {}


def звук(сек=2, вид="webm"):
    """Настоящая запись, собранная ffmpeg."""
    if (сек, вид) not in _ЗВУК:
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "v." + вид)
            кодек = ["-c:a", "aac", "-f", "mp4"] if вид == "m4a" else ["-c:a", "libopus"]
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            f"aevalsrc='0.5*sin(440*2*PI*t)*gt(mod(t,1),0.5)':d={сек}", *кодек, "-b:a", "32k", p], check=True)
            _ЗВУК[(сек, вид)] = open(p, "rb").read()
    return _ЗВУК[(сек, вид)]


async def мир():
    """Чистая база и настоящее приложение. → закрывалка."""
    db._db = AsyncMongoMockClient()["ambar_team"]
    for x in (tc._PEOPLE, tc._IDS, tc._PRES, tc._TAIL, tc._VER, tr._DIRTY, tr._WAITING, cr._PEERS, cr._BY_KEY, cr._LAST_SEEN,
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
    app = api_server.build_app()
    app.on_startup.clear(); app.on_cleanup.clear(); app.on_shutdown.clear()
    api_server._rate_limited = lambda *a, **k: False
    api_server.tg_send = _tg_send
    cr._tg_delete = _tg_delete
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
    eq("пустое сообщение — 400, длинное — 400", (await код("артём", "send", room=rid, text="  ", nonce="p"),
                                                 await код("артём", "send", room=rid, text="я" * 4001, nonce="q")), (400, 400))
    for i in range(101):
        await дело("артём", "send", room=rid, text=f"№{i}", nonce=f"м{i}")
    r = await комната("олеся", rid)
    eq("на странице последние сто", (len(r["messages"]), r["unread"]), (100, 101))
    s, h = await зови("олеся", "history", {"room": rid, "before": r["messages"][0]["id"]})
    eq("старше — ещё страница", [m["text"] for m in h["messages"]], ["", "Ответ", "№0"])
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
        eq("уехавшему не напишешь: он не прочтёт", (d["отказ"], d["error"]), (409, "Сотрудник сейчас не работает"))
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
    eq("фон — свой и из списка", (await код("олеся", "wallpaper", room=a, value="lagoon"), await код("олеся", "wallpaper", room=a, value="url(x)"),
                                  (await комната("олеся", a))["wallpaper"], (await комната("артём", a))["wallpaper"]), (200, 400, "lagoon", "default"))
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
    eq("удалили исходное — копия жива", ((await скачай("олеся", f["id"]))[0], (await скачай("лев", к[0]["file"]["id"]))[0]), (404, 200))
    лежит = lambda: sorted(p.name for p in tf.DIR.iterdir())
    было = len(лежит())
    await дело("олеся", "delete", room=d, id=к[0]["id"])
    eq("удалили последнюю — байтов на диске нет", было - len(лежит()), 1)
    eq("каталог наружу не раздаётся",
       [(await КЛ[0].get(п)).status for п in ("/team_private/", "/team_private/" + (лежит() or ["x"])[0])], [404, 404])
    настоящее, tc.now = tc.now, lambda: int(time.time() * 1000) + 40 * 60_000
    await tr._sweep()
    tc.now = настоящее
    eq("неотправленное через полчаса убирается", (await db._db.team_files.count_documents({"msg": None}), len(лежит())), (0, 0))


async def голос():
    раздел("И. Голосовые")
    d = await чат("олеся", "direct", user=ид("артём"))
    s, f = await файл("артём", d, "voice.webm", "audio/webm", звук(2), True, 99)
    eq("длительность — по звуку, а не со слов страницы", (s, round(f["duration"])), (200, 2))
    eq("рисунок — сорок столбиков от 2 до 16, тише там, где тишина", (len(f["waveform"]), min(f["waveform"]), max(f["waveform"])), (40, 2, 16))
    m = await пишу("артём", d, file=f["id"])
    eq("расшифровки на машине нет — так и сказано", (m["file"]["voice"], m["file"]["asr"], m["file"]["mime"]), (True, "off", "audio/mp4"))
    тело = (await скачай("олеся", f["id"]))[1]
    eq("запись с андроида приведена к виду, который играет айфон", тело[4:8], b"ftyp")
    s, f2 = await файл("олеся", d, "voice.m4a", "audio/mp4", звук(1, "m4a"), True, 1)
    m2 = await пишу("олеся", d, file=f2["id"])
    eq("запись с айфона не трогаем", (await скачай("артём", f2["id"]))[1] == звук(1, "m4a"), True)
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
    await пишу("олеся", g, "Всем")
    await тихо(0.1)
    eq("без звука — молчим; скрытый режим — молчим", БОТ, [])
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
    eq("в журнале сервера нет переписки", [w for w in ("Привет", "Секретный", "ёлка", "заметка", "Смена") if w in строки], [])


СЦЕНАРИИ = {"А": вход, "Б": видимость, "В": вдвоём, "Г": группы, "Д": своё, "Е": папки, "Ж": поиск, "З": файлы, "И": голос,
            "К": живое, "Л": бот, "М": обмен}


async def прогон(какие):
    for k in какие:
        закрыть = await мир()
        try:
            await СЦЕНАРИИ[k]()
            if k in "БВГЕЗКЛ":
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
    ("страница не узнаёт о новом", Я, "    _stale(room[\"_id\"])\n    fx.room(room)\n    fx.news", "    fx.room(room)\n    fx.news", "В"),
    # группы
    ("старшего ставим в группу молча", Я, "        if PROTECTED(d[\"key\"]):\n", "        if False:\n", "Г"),
    ("приглашённый видит историю до входа", Я, "_new_member(who.id, await _last_id(r[\"_id\"]))", "_new_member(who.id, 0)", "Г"),
    ("вернувшийся видит, что писали без него", Я, "    start = await _last_id(r[\"_id\"])\n", "    start = 0\n", "Г"),
    ("ждущих ответа видят все", Я, "[i[\"u\"] for i in _pending(r)] if own == who.id else []", "[i[\"u\"] for i in _pending(r)]", "Г"),
    ("цитата показывает то, чего при человеке не было", Я, "    if not card and not (m[\"reply\"] and m[\"reply\"] <= low):", "    if not card:", "Г"),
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
    # своё у каждого
    ("закреплённый — не первым", Я, "    rooms.sort(key=lambda r: (int(member(r, who.id).get(\"pinnedAt\") or 0), ", "    rooms.sort(key=lambda r: (", "Д"),
    ("«без звука» — у всех сразу", Я, "        me[\"muted\" if op == \"muteRoom\" else \"archived\"] = p[\"active\"]\n", "        for k in r[\"members\"]:\n            k[\"muted\" if op == \"muteRoom\" else \"archived\"] = p[\"active\"]\n", "Д"),
    ("чат без звука растит число на кнопке", Я, "        if me.get(\"archived\") or me.get(\"muted\") or me", "        if me.get(\"archived\") or me", "Д"),
    ("чат из архива растит число на кнопке", Я, "        if me.get(\"archived\") or me.get(\"muted\") or me", "        if me.get(\"muted\") or me", "Д"),
    ("«прочитано» из списка — только на вид", Я, "        me[\"seen\"], me[\"manual\"] = max(int(me.get(\"seen\") or 0), through), False\n", "        me[\"manual\"] = False\n", "Д"),
    ("собеседник видит, что я очистил у себя", Я, "low if m[\"u\"] == who.id else int(m.get(\"after\") or 0) for m in inside", "floor(m) for m in inside", "Д"),
    ("до очищенного можно дотянуться", Я, "if mid > floor(me) else None", "if mid > int(me.get(\"after\") or 0) else None", "Д"),
    ("очищенное остаётся на экране", Я, "    return [_for(uid, m, low) for m in msgs if m[\"id\"] > low]\n", "    return [_for(uid, m, low) for m in msgs]\n", "Д"),
    ("новое сообщение не возвращает убранный чат", Я, "            k[\"hidden\"] = False\n", "            pass\n", "Д"),
    ("убрали чат вместе с только что пришедшим", Я, "hidden=not later)", "hidden=True)", "Д"),
    ("фон — любая строка", Я, "need(isinstance(p.get(\"value\"), str) and p[\"value\"] in WALLPAPERS, 400,", "need(isinstance(p.get(\"value\"), str), 400,", "Д"),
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
    ("поиск достаёт историю до входа", Я, "        if m[\"_id\"] > low[m[\"room\"]]:\n", "        if True:\n", "Ж"),
    ("знаки в запросе — команды", Я, "{\"$regex\": re.escape(term)}", "{\"$regex\": term}", "Ж"),
    ("большие и малые буквы — разные", Я, "    term = checked(query, 160).casefold()\n", "    term = checked(query, 160)\n", "Ж"),
    ("удалённое находится", Я, ["low)}, \"deleted\": False, \"s\"", "\"text\": \"\", \"s\": \"\", \"edited\""], ["low)}, \"s\"", "\"text\": \"\", \"edited\""], "Ж"),
    ("поправили, а ищется по-старому", Я, "{\"$set\": {\"edited\": True, \"text\": text,\n                                                                 \"s\": _words(text, f)}}", "{\"$set\": {\"edited\": True, \"text\": text}}", "Ж"),
    ("поиск в архиве ищет везде", Я, "if not me.get(\"hidden\") and (me.get(\"archived\") or not archived):", "if not me.get(\"hidden\"):", "Ж"),
    ("страница поиска — не сорок", Я, "\nSEARCH_PAGE = 40\n", "\nSEARCH_PAGE = 400\n", "Ж"),
    ("запрос любой длины", Я, "    term = checked(query, 160).casefold()\n", "    term = checked(query, 9999).casefold()\n", "Ж"),
    # файлы
    ("файл открывает посторонний", Я, ["{\"_id\": f[\"room\"], \"members.u\": uid})", "    need(m and m[\"_id\"] > floor(member(r, uid)), 404,"], ["{\"_id\": f[\"room\"]})", "    need(m, 404,"], "З"),
    ("чужую загрузку можно отправить", Я, "{\"_id\": fid, \"room\": r[\"_id\"], \"author\": who.id, \"msg\": None,", "{\"_id\": fid, \"room\": r[\"_id\"], \"msg\": None,", "З"),
    ("файл прикрепляется к двум сообщениям", Я, ["\"author\": who.id, \"msg\": None,\n", "        need(file and not await x.team_messages.find_one({\"file\": fid}, {\"_id\": 1}), 409,"], ["\"author\": who.id,\n", "        need(file, 409,"], "З"),
    ("верим типу со слов страницы", Ф, "    need(ok and (not voice", "    need(ok is not None and (not voice", "З"),
    ("принимаем страницы и рисунки с кодом", Ф, "        \"text/plain\": True, **", "        \"text/plain\": True, \"image/svg+xml\": True, \"text/html\": True, **", "З"),
    ("текст не проверяем", Ф, "        need(b\"\\x00\" not in body, 415, NOT_IT)\n        try:\n            body.decode(\"utf-8\")", "        try:\n            body.decode(\"latin-1\")", "З"),
    ("имя файла — с путём", Ф, "    need(not _BAD_NAME.search(name))\n", "", "З"),
    ("размер без предела", Р, ["    need((request.content_length or 1) <= tf.MAX_FILE, 413, tf.TOO_BIG)\n", "                need(size <= tf.MAX_FILE, 413, tf.TOO_BIG)\n"], ["", ""], "З"),
    ("пустой файл принимаем", Р, "        need(size, 413, tf.TOO_BIG)\n", "", "З"),
    ("файл открывается страницей", Р, "\"attachment; filename*", "\"inline; filename*", "З"),
    ("пересланное — без пометки", Я, "file=file, forwarded=True)", "file=file, forwarded=False)", "З"),
    ("повтор пересылки плодит копии", Я, ["        if old.get(\"done\"):\n            return\n", "f\"{key}:{rid}:{m['_id']}\".encode()"], ["", "f\"{key}:{rid}:{m['_id']}:{token()}\".encode()"], "З"),
    ("удалили исходное — пропала и копия", Я, "    if not await x.team_files.find_one({\"blob\": f[\"blob\"]}, {\"_id\": 1}):\n", "    if True:\n", "З"),
    ("удалённое остаётся на диске", Р, "    _unlink(fx.unlink)\n", "", "З"),
    ("брошенные загрузки копятся", Я, "find({\"msg\": None, \"ts\": {\"$lt\": now() - DRAFT_MS}})", "find({\"msg\": None, \"ts\": {\"$lt\": now() - DRAFT_MS * 9}})", "З"),
    # голосовые
    ("длительность — со слов страницы", Р, "            tmp, seconds, wave = await tf.accept_voice(tmp)\n", "            tmp, _s, wave = await tf.accept_voice(tmp)\n", "И"),
    ("рисунок громкости ровный", Ф, "    return [max(2, round(16 * (v / top) ** 0.62)) for v in out]\n", "    return [9 for v in out]\n", "И"),
    ("запись с андроида не приводим", Ф, "    if (box, stream[\"codec_name\"]) != (\"mov\", \"aac\"):\n", "    if False:\n", "И"),
    ("запись с айфона пережимаем", Ф, "    if (box, stream[\"codec_name\"]) != (\"mov\", \"aac\"):\n", "    if True:\n", "И"),
    ("запись длиннее двух минут", Ф, "\nMAX_VOICE = 121 ", "\nMAX_VOICE = 1210 ", "И"),
    ("расшифровываем неотправленное", Я, "find({\"asr\": \"queued\", \"msg\": {\"$ne\": None}, \"next\"", "find({\"asr\": \"queued\", \"next\"", "И"),
    ("в пересланной копии текста нет", Я, "find({\"blob\": blob, \"asr\": \"queued\"}):", "find({\"blob\": blob, \"asr\": \"queued\"}).limit(1):", "И"),
    ("движок занят — бросаем запись", Р, "            if tries <= len(VOICE_PAUSES):\n", "            if False:\n", "И"),
    ("по словам записи не найти", Я, "{\"$set\": {\"s\": _words(m[\"text\"], f)}}", "{\"$set\": {\"s\": _words(m[\"text\"])}}", "И"),
    ("длинная запись — одним куском", Ф, "    while len(pcm) > 60 * _RATE:\n", "    while False:\n", "И"),
    ("удалили запись, а мы её слушаем", Я, "    await _drop_file(fx, m.get(\"file\"))\n    await _changed", "    await _changed", "И"),
    ("две записи разом", "support_stt.py", "    async with _ONE:\n", "    if True:\n", "И"),
    # живые обновления
    ("в событии — кто написал", Р, "await p.send(t=\"team\", unread=n,", "await p.send(t=\"team\", who=uid, unread=n,", "К"),
    ("новое сообщение не звякает", Р, "    _poke(uids, ring=True)\n", "    _poke(uids)\n", "К"),
    ("автор не узнаёт, что прочитали", Я, "        await _mark(r, me, False, m[\"_id\"])\n        fx.room(r)\n", "        await _mark(r, me, False, m[\"_id\"])\n", "К"),
    ("открытое приложение — не в сети", Я, "(bool(_fresh(uid, ONLINE_MS)) or bool(LIVE(d[\"key\"])))", "bool(_fresh(uid, ONLINE_MS))", "К"),
    ("видно, как печатаешь сам", Я, "        if m[\"u\"] == me[\"u\"] or not ACTIVE", "        if not ACTIVE", "К"),
    ("запись голосового не важнее печати", Я, "\"recording\" if \"recording\" in does else \"typing\"", "\"typing\"", "К"),
    ("закрыл приложение, а всё печатает", Р, "        tc.drop_presence(uid)\n", "", "К"),
    ("в звонках люди без чатов", Р, "    cr.SID = tc.sid\n", "", "К"),
    ("в журнале не видно, был ли это видеозвонок", З, "                \"video\": bool(c.get(\"video\")),\n", "                \"video\": False,\n", "К"),
    ("звонившего из STAR в журнале не узнать", З, "        ident = next((str(u) for u in sorted(_star_ids()) if _star_name(u) == ident), ident)\n", "        pass\n", "К"),
    ("в журнале — дюжина звонков", З, "async def _recent(peer, limit: int = 40)", "async def _recent(peer, limit: int = 12)", "К"),
    # сообщение бота
    ("водителю — с именем", Р, "        if not key.startswith(\"drv:\"):\n", "        if True:\n", "Л"),
    ("бот пишет на каждое сообщение", Р, "    return not d or bool(d.get(\"notice\")) or not", "    return not d or not", "Л"),
    ("сообщение бота остаётся", Р, "        _spawn(cr._tg_delete(_address(tc.key_of(uid))[0], n[\"chat\"], n[\"mid\"]))\n", "", "Л"),
    ("бот пишет в скрытом режиме", Р, " or await _hidden(key):", ":", "Л"),
    ("бот пишет из чата без звука", Я, [" and not m.get(\"muted\") and not m.get(\"archived\")]", "        if me.get(\"archived\") or me.get(\"muted\") or me"],
     [" and not m.get(\"archived\")]", "        if me.get(\"archived\") or me"], "Л"),
    ("бот пишет о прочитанном", Р, "        if _busy(uid) or not await tc.badge(uid):\n", "        if _busy(uid):\n", "Л"),
    ("бот пишет уехавшему", Р, [" or not tc.ACTIVE(d[\"key\"]) or tc.online", "        chat = (staff.driver_chats(name) or [0])[0]\n"], [" or tc.online", "        chat = staff.DRIVER_TG.get(name) or 700810\n"], "Л"),
    ("о приглашении бот молчит", Р, "        _spawn(_notify(uid, rid, \"Приглашение в группу\"))\n", "", "Л"),
    ("кнопка бота открывает не чаты", Р, "{\"url\": url + \"/?team=1\"}", "{\"url\": url}", "Л"),
    # обмен и следы
    ("страница каждый раз получает всё", Р, "    if p.get(\"tag\") == tag and not any(", "    if False and not any(", "М"),
    ("сообщения всех чатов — каждый раз", Я, "        if have.get(r[\"_id\"]) != d[\"v\"]:\n", "        if True:\n", "М"),
    ("очистил у себя, а страница не знает", Я, "\"v\": f\"{t.ver}.{low}\"}", "\"v\": f\"{t.ver}\"}", "М"),
    ("переписка — в журнале сервера", Р, "    out, fx = await tc.act(who, await _body(request, 64 * 1024))\n", "    p = await _body(request, 64 * 1024)\n    log.info(f\"[team] {p}\")\n    out, fx = await tc.act(who, p)\n", "Л"),
]
РАЗОМ = 6


def _заготовка(п) -> tuple:
    """→ (испорченный текст, '') или ('', что не так с самой порчей)."""
    имя, файл, было, стало, _ = п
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
    src, беда = _заготовка(п)
    if беда:
        return п[0], None, беда
    d = Path(папка, str(k))
    d.mkdir()
    (d / п[1]).write_text(src, encoding="utf-8")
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
