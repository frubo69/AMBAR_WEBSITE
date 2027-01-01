"""Поддержка: одна переписка на клиента, оператора и STAR (владелец, 27 дек 2026:
«опиши чату гпт все состяния поддержки… может есть варианты сделать поддержку в
целом гораздо лучше», затем пакет «AMBAR • Поддержка • Клиент, оператор и STAR»).

Настоящее приложение (api_server.build_app) на базе в памяти, запросы по HTTP,
подписи ролей — слова, телеграм подменён: наружу не уходит ничего.

  А. клиент пишет из приложения → очередь оператора → ответ → «прочитано»;
     повтор отправки не плодит сообщений; частичный ответ оставляет вопрос ждать;
  Б. правка и «удалить из чата»: версии, история только сотрудникам, копия ответа
     в телеграме клиента исправляется;
  В. «Решено» и «Вопрос решён?», просьба перезвонить, взять / принять / передать;
  Г. боты: письмо в бот — та же переписка; ответ уходит в тот же бот, а не дошёл —
     сотрудник это видит и повторяет; «получили» один раз на вопрос; правка в
     телеграме не рождает обращения; ответ на копию по заказу возвращается в заказ;
  Д. фото и голосовые: тип по байтам, чужое вложение не открыть, закрытый каталог
     наружу не раздаётся; файл-ловушка (килобайты на вид, миллионы кадров внутри) не
     занимает память сервера ни при приёме, ни перед расшифровкой, а обычные записи
     под тем же пределом принимаются;
  Е. прежние ручки отвечают в прежнем виде — страницам, открытым до выкладки;
  Ж. STAR только читает; «проверен» и «заблокирован» — два признака клиента для значка
     на аватаре: одни и те же в списке STAR, в очереди оператора и в переписке у обоих,
     из той же пачки записей клиентов; самому клиенту они не уходят;
  З. наружу: клиенту — ни имени оператора, ни заметок, ни служебных строк, ни
     истории правок; номера телеграма нет ни в одном сообщении;
  И. «клиент ждёт 15 минут» — один раз на ожидание; недоделанная рассылка
     доделывается после перезапуска; старые переписки встают в очередь;
  К. расшифровка голосового: очередь, одна запись за раз, повторы через 5 и 30
     секунд, «не удалось» после третьей попытки; меняются только текст, его
     статус и версия сообщения; движок подменён — что он «услышал», задаёт тест;
  Л. номера телеграма нет ни в одном сообщении за весь прогон;
  М. порчи: каждая ломает одно правило и должна быть поймана пунктом.

    python3 tools/test_support_api.py [--без-порч]
"""
import asyncio, inspect, io, json, os, re, resource, shutil, struct, subprocess, sys, tempfile, zlib
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import dotenv                                                      # noqa: E402
dotenv.load_dotenv = lambda *a, **k: False                         # имена и ключи из .env тесту не нужны
for _k in ("OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN", "PROMO_BOT_TOKEN",
           "AMBAR_GEO_BOT_TOKEN", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS", "AMBAR_SENIOR_STAR_IDS",
           "AMBAR_ADMIN_IDS", "OPERATOR_BOT_USERNAME"):
    os.environ.pop(_k, None)
os.environ.update(MONGO_URI="", AMBAR_OWNER_IDS="1", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test",
                  OPERATOR_IDS="501,502", BOT_USERNAME="ambar_bot")
import logging                                                     # noqa: E402
logging.disable(logging.CRITICAL)
import aiohttp                                                     # noqa: E402
from aiohttp.test_utils import TestClient, TestServer              # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, api_server, owner_auth, owner_routes, operator_routes   # noqa: E402
import support_core as sc, support_routes as sr, support_tg as stg  # noqa: E402
import support_inbox, support_stt, support_voice, verify_nag       # noqa: E402

FAIL, ВСЕГО, ТИХО = [], [0], [False]
ГЛАВНЫЙ, ПОДДЕРЖКА = "111:test", "222:test"
МАРК, ЛЕЯ, ТИМ, НИК, АДА = 700001, 700002, 700003, 700004, 700005      # выдуманные клиенты
ЛЮДИ = ["Олеся", "Жанна", "Савва"]                         # выдуманные сотрудники панели
КЛИЕНТЫ = {
    "марк": {"id": МАРК, "first_name": "Марк", "username": "mark_test", "language_code": "ru"},
    "лея":  {"id": ЛЕЯ, "first_name": "Лея", "language_code": "en"},
    "тим":  {"id": ТИМ, "first_name": "Тим", "username": "tim_test"},
    "ник":  {"id": НИК, "first_name": "Ник"},
    "ада":  {"id": АДА, "first_name": "Ада", "username": "ada_test"},
}
ТЕЛЕГРАМ = []            # всё, что ушло бы в телеграм: {token, method, chat, text, kb, photo}
ВСЁ_ТГ = []              # то же, но за весь прогон: ТЕЛЕГРАМ по ходу сценария чистится
ВЛАДЕЛЬЦАМ = []          # (событие, текст)
СБОЙ = set()             # токены, которыми сейчас «не отправляется»
КЛ = [None]
ДВИЖОК = {}              # подменный движок расшифровки: есть ли он, что «услышит», сколько раз его звали


async def _stt_pcm(path):
    """Вместо ffmpeg: запись «раскодирована»."""
    ДВИЖОК["читал"] += 1
    r = ДВИЖОК["звук"]
    if isinstance(r, BaseException):
        raise r
    return r


async def _stt_engine(pcm):
    """Вместо модели: что «услышал» движок — по очереди из ДВИЖОК["ответы"]."""
    ДВИЖОК["слушал"] += 1
    r = ДВИЖОК["ответы"].pop(0) if ДВИЖОК["ответы"] else "Привезите лёд"
    if isinstance(r, BaseException):
        raise r
    return r


class _Журнал(logging.Handler):
    def __init__(self):
        super().__init__()
        self.строки = []

    def emit(self, r):
        self.строки.append(r.getMessage())


def eq(name, got, want):
    ok = got == want
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def раздел(t):
    if not ТИХО[0]: print(t)


async def _tg(token, method, payload=None, photo=None):
    p = payload or {}
    t = {"token": token, "method": method, "chat": int(p.get("chat_id") or 0),
         "text": p.get("text") or p.get("caption") or "", "kb": p.get("reply_markup"),
         "photo": photo is not None, "mid": p.get("message_id"),
         "reply": (p.get("reply_parameters") or {}).get("message_id")}
    ТЕЛЕГРАМ.append(t); ВСЁ_ТГ.append(t)
    if token in СБОЙ:
        return {}
    # Номера сообщений в чате не повторяются — как у настоящего телеграма.
    return {"ok": True, "result": {"message_id": 9000 + len(ВСЁ_ТГ), "username": "ambar_bot"}}


async def _inbox_tg(token, method, payload):
    return await _tg(token, method, payload)


async def _tg_send(token, chat_id, text, parse_mode="Markdown", reply_markup=None, reply_to_message_id=None):
    return await _tg(token, "sendMessage", {"chat_id": chat_id, "text": text})


async def _notify_owners(key, text, **kw):
    ВЛАДЕЛЬЦАМ.append((key, text))
    return []


def _png(w=2, h=2):
    """Маленькая настоящая картинка."""
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    raw = b"".join(b"\x00" + b"\xd0\xa0\x40" * w for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def _голос(сек=2, имя="v.ogg", ключи=("-c:a", "libopus", "-b:a", "24k")):
    """Настоящая запись: тон, собранный ffmpeg. Нет ffmpeg — None."""
    if not support_voice.available():
        return None
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, имя)
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={сек}",
                            *ключи, p], capture_output=True)
        return open(p, "rb").read() if r.returncode == 0 and os.path.exists(p) else None


AAC = ("-c:a", "aac", "-b:a", "128k")
ЧАСТЯМИ = ("-movflags", "empty_moov+default_base_moof+frag_keyframe")     # так MP4 пишет браузер телефона


def _раздуть(mp4, кадров, дорожек=1):
    """Тот же MP4, но таблица дорожки обещает сколько угодно кадров — все из одного места файла, —
    и таких дорожек сколько угодно. Весит это по-прежнему килобайты. Список правки (edts) убираем:
    по нему ffmpeg оставил бы от таблицы настоящие две секунды."""
    таблицы = {b"stts": (1, кадров, 1024), b"stsc": (1, 1, кадров // 500, 1), b"stsz": (1, кадров), b"stco": (500,) + (40,) * 500}

    def ящики(d):
        out = b""
        while d:
            n, вид = struct.unpack(">I4s", d[:8])
            тело, d = d[8:n], d[n:]
            if вид == b"edts":
                continue
            if вид in таблицы:
                тело = struct.pack(f">{len(таблицы[вид]) + 1}I", 0, *таблицы[вид])
            elif вид in (b"moov", b"trak", b"mdia", b"minf", b"stbl"):
                тело = ящики(тело)
            out += (struct.pack(">I4s", len(тело) + 8, вид) + тело) * (дорожек if вид == b"trak" else 1)
        return out
    return ящики(mp4)


def _пик():
    """Больше скольких мегабайт не занимал ни один из завершившихся дочерних процессов."""
    return resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (2 ** 20 if sys.platform == "darwin" else 1024)


def _ушло(было):
    """Насколько пик вырос: в пределах — словами, больше — числом, чтобы в провале было видно сколько."""
    мб = _пик() - было
    return "меньше 150 МБ" if мб < 150 else f"{мб:.0f} МБ"


# ── мир ──────────────────────────────────────────────────────────────────────
async def мир():
    """Чистая база и настоящее приложение. → закрывалка."""
    db._db = AsyncMongoMockClient()["ambar_support_api"]
    ТЕЛЕГРАМ.clear(); ВСЁ_ТГ.clear(); ВЛАДЕЛЬЦАМ.clear(); СБОЙ.clear()
    sr._COUNTS.clear(); sr._CUSTOMERS.update(at=0.0, list=[]); stg._NAMES.clear()
    tmp = tempfile.TemporaryDirectory()
    api_server.UPLOAD_DIR = Path(tmp.name) / "uploads" / "support"
    support_voice.DIR = Path(tmp.name) / "support_private" / "voice"
    app = api_server.build_app()
    app.on_startup.clear(); app.on_cleanup.clear(); app.on_shutdown.clear()
    api_server.validate_init_data = lambda s: КЛИЕНТЫ.get(s)
    api_server._rate_limited = lambda *a, **k: False
    api_server.tg_send = _tg_send
    owner_auth.install_validator(lambda s: {"id": 1, "first_name": "Владелец"} if s == "владелец" else None)
    operator_routes._validate_operator_init_data = lambda s: (
        {"id": 501, "first_name": "Планшет"} if s == "оператор" else None)
    operator_routes.OPERATOR_IDS = [501, 502]
    sr._people = lambda request: list(ЛЮДИ)
    stg.call = _tg
    support_inbox._tg = _inbox_tg
    owner_routes.notify_owners = _notify_owners
    verify_nag._quiet = lambda now=None: False
    # Движка расшифровки в тесте нет: вместо ffmpeg и модели — подмены, а всё,
    # что вокруг них (очередь, сроки, чистка текста), настоящее.
    ДВИЖОК.update(есть=False, ответы=[], звук=b"\0" * 32000, читал=0, слушал=0)
    ДВИЖОК.setdefault("запуск", support_stt._engine)       # настоящий запуск движка — для пунктов о запоре
    ДВИЖОК.setdefault("звук записи", support_stt._pcm)     # настоящее чтение записи — для пунктов о памяти
    support_stt.available = lambda: ДВИЖОК["есть"]
    support_stt._pcm, support_stt._engine = _stt_pcm, _stt_engine
    await sc.ensure_indexes()
    await db.upsert_user(МАРК, first_name="Марк", username="mark_test", phone_verified="+971500000001")
    await db.upsert_user(ЛЕЯ, first_name="Лея", username="—")
    await db.upsert_user(ТИМ, first_name="Тим", username="tim_test")
    await db.upsert_user(НИК, first_name="Ник")
    await db.upsert_user(АДА, first_name="Ада", username="ada_test", phone_verified="+971500000005")
    await db.save_order("AMB-7010", {"order_id": "AMB-7010", "customer_id": АДА, "customer_name": "Ада",
                                     "total": 75, "status": "pending", "office_name": "JVC",
                                     "timestamp": sc.now_iso()})
    await db.save_order("AMB-7001", {"order_id": "AMB-7001", "customer_id": МАРК, "customer_name": "Марк",
                                     "total": 310, "status": "delivering", "office_name": "JVC",
                                     "timestamp": sc.now_iso()})
    await db.save_order("AMB-7002", {"order_id": "AMB-7002", "customer_id": ЛЕЯ, "customer_name": "Лея",
                                     "total": 120, "status": "pending", "office_name": "JVC",
                                     "timestamp": sc.now_iso()})
    cl = TestClient(TestServer(app))
    await cl.start_server()
    КЛ[0] = cl

    async def закрыть():
        await тихо()
        await cl.close()
        tmp.cleanup()
    return закрыть


async def тихо():
    """Дождаться рассылки, пущенной вдогонку ответу."""
    for _ in range(20):
        ждут = [t for t in list(sr._TASKS) if not t.done()]
        if not ждут:
            return
        await asyncio.gather(*ждут, return_exceptions=True)


def _шапка(кто):
    return {"Authorization": "tma " + кто}


async def гет(кто, путь, **q):
    async with КЛ[0].get(путь, params={k: str(v) for k, v in q.items()}, headers=_шапка(кто)) as r:
        ct = r.headers.get("Content-Type", "")
        тело = await r.json() if "json" in ct else await r.read()
        return r.status, тело


async def пост(кто, путь, тело=None, *, в_теле=False):
    """в_теле — как прежняя страница клиента: подпись полем initData, без заголовка."""
    kw = {"json": {**(тело or {}), "initData": кто}} if в_теле else {"json": тело or {}, "headers": _шапка(кто)}
    async with КЛ[0].post(путь, **kw) as r:
        out = r.status, await r.json()
    await тихо()
    return out


async def форма(кто, путь, поля, файл=None, имя="image", *, в_теле=False):
    f = aiohttp.FormData()
    if в_теле:
        f.add_field("initData", кто)
    for k, v in поля.items():
        f.add_field(k, str(v))
    if файл is not None:
        f.add_field(имя, io.BytesIO(файл), filename="x.bin", content_type="application/octet-stream")
    async with КЛ[0].post(путь, data=f, headers={} if в_теле else _шапка(кто)) as r:
        out = r.status, await r.json()
    await тихо()
    return out


def ключи(x, acc=None):
    """Все имена полей в ответе, на любой глубине."""
    acc = set() if acc is None else acc
    if isinstance(x, dict):
        for k, v in x.items():
            acc.add(k); ключи(v, acc)
    elif isinstance(x, list):
        for v in x:
            ключи(v, acc)
    return acc


def кому(token=None, chat=None, method=None):
    return [t for t in ТЕЛЕГРАМ if (token is None or t["token"] == token)
            and (chat is None or t["chat"] == chat) and (method is None or t["method"] == method)]


# Чего клиент получать не должен ни в каком ответе.
ЛИШНЕЕ = {"by", "as", "author", "agent", "assignee", "assignee_id", "assignee_name", "server_now", "tg", "tgm", "through", "notes",
          "hist", "service", "event", "client_hidden_at", "client_hidden_by", "delivery", "jobs", "reqs",
          "digest", "revision_by", "staff", "me"}


# ── сценарий ─────────────────────────────────────────────────────────────────
async def сервер():
    закрыть = await мир()
    try:
        await _сценарий()
    finally:
        await закрыть()


async def _сценарий():
    ОБЩ = f"{МАРК}_general"
    ответы_клиенту = []                     # всё, что сервер отдал клиенту — для раздела З

    async def кгет(кто, путь, **q):
        s, b = await гет(кто, путь, **q)
        ответы_клиенту.append(b)
        return s, b

    async def кпост(кто, путь, тело=None, **kw):
        s, b = await пост(кто, путь, тело, **kw)
        ответы_клиенту.append(b)
        return s, b

    раздел("── А. Клиент пишет, оператор отвечает ───────────────────────────────────")
    s, b = await кгет("марк", "/api/support/threads")
    eq("пока не писал — обращений нет, значка нет", (s, b["threads"], b["unread_total"]), (200, [], 0))
    eq("что включено: фото да, расшифровки нет, звонок — есть подтверждённый номер",
       (b["features"]["photos"], b["features"]["transcript"], b["features"]["callback"]), (True, False, True))
    s, b = await кпост("марк", "/api/support/send", {"text": "Где мой заказ?", "client_msg_id": "n1"})
    м1 = b["message"]
    eq("сообщение записано: своё имя, номер, версия", (s, b["ok"], м1["id"][:1], м1["seq"], м1["version"],
                                                       м1["role"], м1["text"]),
       (200, True, "m", 1, 1, "user", "Где мой заказ?"))
    eq("и его можно править и убрать у себя", (м1["can_edit"], м1["can_hide"], b["duplicate"]), (True, True, False))
    eq("операторам — обоим, ботом поддержки", sorted(t["chat"] for t in кому(ПОДДЕРЖКА)), [501, 502])
    оп = кому(ПОДДЕРЖКА, 501)[0]["text"]
    eq("оператор видит, кто пишет и что", ("Марк" in оп, "@mark_test" in оп, "Где мой заказ?" in оп), (True, True, True))
    eq("владельцы узнали о новом обращении", [k for k, _ in ВЛАДЕЛЬЦАМ], ["support.new"])
    было = len(ТЕЛЕГРАМ)
    s, b = await кпост("марк", "/api/support/send", {"text": "Где мой заказ?", "client_msg_id": "n1"})
    eq("повтор той же отправки — то же сообщение, второго нет", (s, b["duplicate"], b["message"]["id"] == м1["id"]),
       (200, True, True))
    eq("и операторам второй раз не шлём", len(ТЕЛЕГРАМ), было)
    s, b = await кпост("марк", "/api/support/send", {"text": "Другое", "client_msg_id": "n1"})
    eq("тот же номер отправки с другим текстом — отказ", (s, b.get("error")), (409, "client_msg_id"))
    s, b = await кпост("марк", "/api/support/send", {"order_id": "general", "text": "Ау"}, в_теле=True)
    eq("прежняя страница (подпись в теле) пишет туда же", (s, b["ok"], b["message"]["seq"], bool(b["ts"])),
       (200, True, 2, True))
    s, b = await кпост("марк", "/api/support/send", {"text": "  "})
    eq("пустое сообщение не принимаем", (s, b.get("error")), (400, "empty message"))
    s, b = await кпост("марк", "/api/support/send", {"text": "я" * 1001})
    eq("длиннее тысячи знаков — отказ, а не обрезка", (s, b.get("error"), b.get("limit")), (413, "too_long", 1000))
    s, b = await кпост("чужой", "/api/support/send", {"text": "привет"})
    eq("без подписи — отказ", s, 401)

    s, b = await кгет("марк", "/api/support/threads")
    строка = b["threads"][0]
    eq("у клиента одно обращение: общий вопрос, получено, два сообщения",
       (len(b["threads"]), строка["key"], строка["kind"], строка["status"], строка["count"], строка["unread_count"]),
       (1, ОБЩ, "general", "new", 2, 0))
    eq("в строке — последнее сообщение", (строка["preview"]["text"], строка["preview"]["role"]), ("Ау", "user"))

    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Олеся"})
    р = q["rows"][0]
    eq("очередь: одно обращение ждёт ответа", (s, len(q["rows"]), р["key"], р["status"], bool(р["waiting_ms"]),
                                              q["counts"]), (200, 1, ОБЩ, "new", True,
                                                             {"all": 1, "waiting": 1, "mine": 0, "done": 0}))
    eq("клиент в строке — имя, ник и телефон; номера телеграма нет",
       (р["client"]["name"], р["client"]["username"], р["client"]["phone"], "id" in р["client"]),
       ("Марк", "mark_test", "+971500000001", False))
    eq("оператору обращение непрочитано", (р["unread"], q["me"]), (True, {"name": "Олеся"}))
    s, b = await гет("оператор", "/api/operator/support/badge", **{"as": "Олеся"})
    eq("значок на кнопке «Поддержка»", (s, b), (200, {"waiting": 1}))
    s, t = await гет("оператор", "/api/operator/support/open", key=ОБЩ, **{"as": "Олеся"})
    eq("переписка у оператора: оба сообщения, никто не ведёт",
       (s, [m["text"] for m in t["messages"]], t["state"]["status"], t["state"]["assignee"], t["state"]["can_resolve"]),
       (200, ["Где мой заказ?", "Ау"], "new", None, False))
    eq("кому можно передать — остальные двое", [x["name"] for x in t["staff"]], ["Жанна", "Савва"])
    s, b = await пост("оператор", "/api/operator/support/read", {"key": ОБЩ, "through_seq": 2, "as": "Олеся"})
    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Олеся"})
    eq("показано — значит прочитано этим оператором; у другого — нет",
       (q["rows"][0]["unread"],
        (await гет("оператор", "/api/operator/support/queue", **{"as": "Жанна"}))[1]["rows"][0]["unread"]),
       (False, True))

    ТЕЛЕГРАМ.clear()
    s, b = await пост("оператор", "/api/operator/support/send",
                      {"key": ОБЩ, "text": "Курьер уже едет", "as": "Олеся", "responds_through_seq": 1,
                       "client_msg_id": "o1"})
    о1 = b["message"]
    eq("ответ записан от имени Олеси", (s, о1["by"], о1["mine"], о1["can_edit"], о1["seq"]),
       (200, "Олеся", True, True, 3))
    eq("отвечала, видя только первое сообщение, — второе всё ещё ждёт",
       (b["state"]["status"], bool(b["state"]["waiting_ms"]), b["state"]["assignee"]),
       ("in_progress", True, {"name": "Олеся", "me": True}))
    копия = кому(ГЛАВНЫЙ, МАРК)
    eq("клиенту из приложения — копия в основной бот, и она дошла", (len(копия), о1["delivery"]["state"]),
       (1, "accepted"))
    eq("в копии — текст ответа и «Поддержка AMBAR», без имени оператора",
       ("Курьер уже едет" in копия[0]["text"], "Поддержка AMBAR" in копия[0]["text"], "Олеся" in копия[0]["text"]),
       (True, True, False))
    кн = копия[0]["kb"]["inline_keyboard"][0][0]
    eq("под копией кнопка «Открыть переписку» — в приложение, с непрозрачной меткой",
       (кн["text"], кн["url"].startswith("https://t.me/ambar_bot?startapp=sup_"), str(МАРК) in кн["url"]),
       ("Открыть переписку", True, False))
    eq("прежней странице тот же ответ отдан в её виде", (b["msg"]["by"], b["msg"]["text"], b["delivered"]),
       ("Олеся", "Курьер уже едет", True))
    eq("владельцы узнали, что оператор ответил", [k for k, _ in ВЛАДЕЛЬЦАМ][-1], "support.replied")
    s, b = await пост("оператор", "/api/operator/support/send",
                      {"key": ОБЩ, "text": "Курьер уже едет", "as": "Олеся", "responds_through_seq": 1,
                       "client_msg_id": "o1"})
    eq("повтор ответа второго сообщения не даёт и клиенту второй раз не уходит",
       (b["duplicate"], b["message"]["id"] == о1["id"], len(кому(ГЛАВНЫЙ, МАРК))), (True, True, 1))
    s, b = await пост("оператор", "/api/operator/support/send", {"key": ОБЩ, "text": "Будет через 10 минут", "as": "Олеся"})
    eq("ответ на всё — вопрос больше не ждёт", (b["state"]["status"], b["state"]["waiting_ms"], b["state"]["can_resolve"]),
       ("waiting_customer", None, True))
    s, b = await пост("оператор", "/api/operator/support/send", {"key": ОБЩ, "text": "я" * 3001, "as": "Олеся"})
    eq("ответ длиннее трёх тысяч — отказ", (s, b.get("limit")), (413, 3000))

    s, t = await кгет("марк", "/api/support/thread", key=ОБЩ)
    eq("клиент видит оба ответа и значок «2»", ([m["text"] for m in t["messages"]][-2:], t["thread"]["unread_count"],
                                               t["thread"]["status"]),
       (["Курьер уже едет", "Будет через 10 минут"], 2, "waiting_customer"))
    s, b = await кгет("марк", "/api/support/threads")
    eq("тот же счёт — на значке в приложении", b["unread_total"], 2)
    s, b = await кпост("марк", "/api/support/read", {"key": ОБЩ, "through_seq": 3})
    s, b = await кгет("марк", "/api/support/threads")
    eq("прочитал первое — осталось одно", b["unread_total"], 1)
    s, b = await кпост("марк", "/api/support/read", {"key": ОБЩ, "through_seq": 99})
    eq("отметка не уходит дальше последнего сообщения", b["read_seq"], 4)
    s, b = await кпост("марк", "/api/support/read", {"key": ОБЩ, "through_seq": 1})
    s, b = await кгет("марк", "/api/support/threads")
    eq("и назад не двигается", b["unread_total"], 0)
    s, t = await гет("оператор", "/api/operator/support/open", key=ОБЩ, **{"as": "Олеся"})
    eq("оператор видит «Прочитано» у обоих ответов", [m.get("read") for m in t["messages"][-2:]], [True, True])
    s, t = await кгет("марк", "/api/support/thread", key=ОБЩ, after_seq=3)
    eq("опрос «после третьего» отдаёт только новое", ([m["seq"] for m in t["messages"]], t["next_after_seq"]), ([4], 4))
    s, t = await кгет("марк", "/api/support/thread", key=f"{ЛЕЯ}_general")
    eq("чужую переписку не открыть", s, 403)
    s, b = await кпост("марк", "/api/support/send", {"order_id": "AMB-7002", "text": "чужой заказ"})
    eq("и по чужому заказу не написать", (s, b.get("error")), (404, "order"))

    раздел("── Б. Правка и «удалить из чата» ────────────────────────────────────────")
    ТЕЛЕГРАМ.clear()
    s, b = await кпост("марк", "/api/support/edit", {"key": ОБЩ, "message_id": м1["id"], "expected_version": 1,
                                                     "text": "Где мой заказ AMB-7001?", "request_id": "e1"})
    eq("клиент исправил своё сообщение: версия 2, время правки", (s, b["message"]["version"], b["message"]["text"],
                                                                 bool(b["message"]["edited_at"]), b["message"]["seq"]),
       (200, 2, "Где мой заказ AMB-7001?", True, 1))
    eq("операторам в телеграм — новая версия", ["изменил сообщение" in t["text"] and "AMB-7001?" in t["text"]
                                                for t in кому(ПОДДЕРЖКА)], [True, True])
    s, b = await кпост("марк", "/api/support/edit", {"key": ОБЩ, "message_id": м1["id"], "expected_version": 1,
                                                     "text": "Где мой заказ AMB-7001?", "request_id": "e1"})
    eq("повтор той же правки третьей версии не даёт", (s, b["message"]["version"]), (200, 2))
    s, b = await кпост("марк", "/api/support/edit", {"key": ОБЩ, "message_id": м1["id"], "expected_version": 1,
                                                     "text": "Совсем другое"})
    eq("правка по устаревшей версии — отказ с нынешней версией", (s, b.get("error"), b.get("version")), (409, "version", 2))
    s, b = await кпост("марк", "/api/support/edit", {"key": ОБЩ, "message_id": о1["id"], "expected_version": 1, "text": "x"})
    eq("ответ поддержки клиент править не может", (s, b.get("error")), (403, "not_author"))
    s, b = await кпост("лея", "/api/support/edit", {"key": ОБЩ, "message_id": м1["id"], "expected_version": 2, "text": "x"})
    eq("а чужой клиент — и подавно", s, 403)
    s, h = await гет("оператор", "/api/operator/support/history", key=ОБЩ, message_id=м1["id"])
    eq("сотруднику видны обе версии", [v["text"] for v in h["versions"]], ["Где мой заказ?", "Где мой заказ AMB-7001?"])
    s, t = await кгет("марк", "/api/support/thread", key=ОБЩ, after_change=0, after_seq=4)
    eq("клиенту правка приходит событием, с новым текстом",
       ([(c["type"], c["message"]["text"]) for c in t["changes"]], t["change_cursor"] >= 1),
       ([("message_edited", "Где мой заказ AMB-7001?")], True))
    ТЕЛЕГРАМ.clear()
    s, b = await пост("оператор", "/api/operator/support/edit",
                      {"key": ОБЩ, "message_id": о1["id"], "expected_version": 1, "text": "Курьер уже в пути", "as": "Олеся"})
    eq("оператор исправил свой ответ", (s, сбщ(b).get("version"), сбщ(b).get("text"), сбщ(b).get("can_view_history")),
       (200, 2, "Курьер уже в пути", True))
    пр = кому(ГЛАВНЫЙ, МАРК, "editMessageText")
    eq("копия в телеграме клиента исправлена, а не послана заново",
       (len(пр), "Курьер уже в пути" in (пр or [{}])[0].get("text", ""), (пр or [{}])[0].get("mid") == await копия_mid(о1),
        len(кому(ГЛАВНЫЙ, МАРК, "sendMessage"))),
       (1, True, True, 0))
    s, b = await пост("оператор", "/api/operator/support/edit",
                      {"key": ОБЩ, "message_id": о1["id"], "expected_version": 2, "text": "чужая правка", "as": "Жанна"})
    eq("чужой ответ другой оператор не правит", (s, b.get("error")), (403, "not_author"))
    СБОЙ.add(ГЛАВНЫЙ)
    s, b = await пост("оператор", "/api/operator/support/edit",
                      {"key": ОБЩ, "message_id": о1["id"], "expected_version": 2, "text": "Курьер рядом", "as": "Олеся"})
    eq("телеграм правку не принял — оператор видит, что там осталась прежняя версия",
       (s, сбщ(b).get("text"), (сбщ(b).get("delivery") or {}).get("edit_failed")), (200, "Курьер рядом", True))
    СБОЙ.clear()

    s, b = await кпост("марк", "/api/support/send", {"text": "не туда написал", "client_msg_id": "n3"})
    лишнее = b["message"]
    курсор = (await кгет("марк", "/api/support/thread", key=ОБЩ, after_seq=5))[1]["change_cursor"]
    s, b = await кпост("марк", "/api/support/hide", {"key": ОБЩ, "message_id": лишнее["id"]})
    eq("клиент убрал сообщение из своего чата", (s, b["hidden"]), (200, True))
    s, b = await кпост("марк", "/api/support/hide", {"key": ОБЩ, "message_id": лишнее["id"]})
    eq("повтор — тот же ответ", (s, b["hidden"]), (200, True))
    s, t = await кгет("марк", "/api/support/thread", key=ОБЩ)
    eq("у клиента его больше нет", лишнее["id"] in [m["id"] for m in t["messages"]], False)
    s, t = await кгет("марк", "/api/support/thread", key=ОБЩ, after_change=курсор, after_seq=5)
    eq("другому устройству клиента скрытие приходит событием без текста",
       [(c["type"], c["message_id"] == лишнее["id"], "message" in c) for c in t["changes"]], [("message_hidden", True, False)])
    s, t = await гет("оператор", "/api/operator/support/open", key=ОБЩ, **{"as": "Олеся"})
    у_оп = next(m for m in t["messages"] if m["id"] == лишнее["id"])
    eq("у оператора оно целиком, с отметкой «клиент удалил у себя»", (у_оп["text"], bool(у_оп["client_hidden_at"])),
       ("не туда написал", True))
    s, b = await кпост("марк", "/api/support/hide", {"key": ОБЩ, "message_id": о1["id"]})
    eq("ответ поддержки убрать нельзя", s, 403)
    s, b = await кпост("марк", "/api/support/edit", {"key": ОБЩ, "message_id": лишнее["id"], "expected_version": 1, "text": "x"})
    eq("убранное больше не правится", s, 404)
    после_правок = len(ответы_клиенту)

    раздел("── В. Решено, «Вопрос решён?», звонок, кто ведёт ────────────────────────")
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "resolve", "as": "Олеся"})
    eq("пока клиент ждёт ответа, «Решено» нельзя", (s, b.get("error"), b.get("reason")), (409, "cannot_resolve", "waiting"))
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "take", "as": "Жанна"})
    eq("взять чужое обращение нельзя — видно, кто ведёт", (s, b.get("error"), b.get("by")), (409, "taken", "Олеся"))
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "handover", "as": "Жанна"})
    eq("а принять у другого оператора — можно", (s, b["state"]["assignee"]), (200, {"name": "Жанна", "me": True}))
    s, b = await пост("оператор", "/api/operator/support/action",
                      {"key": ОБЩ, "action": "assign", "to": sc.staff_sid(name="Олеся"), "as": "Жанна"})
    eq("и передать обратно", (s, b["state"]["assignee"]), (200, {"name": "Олеся", "me": False}))
    s, b = await пост("оператор", "/api/operator/support/action",
                      {"key": ОБЩ, "action": "assign", "to": sc.staff_sid(name="Некто"), "as": "Жанна"})
    eq("передать можно только человеку из панели", (s, b.get("error")), (400, "bad_assignee"))
    s, b = await пост("оператор", "/api/operator/support/action",
                      {"key": ОБЩ, "action": "note", "text": "Клиент нервничает", "as": "Олеся"})
    eq("заметка для своих", (s, [n["text"] for n in b["notes"]], b["notes"][0]["by"]), (200, ["Клиент нервничает"], "Олеся"))
    s, b = await пост("оператор", "/api/operator/support/send", {"key": ОБЩ, "text": "Разобрались?", "as": "Олеся"})
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "resolve", "as": "Олеся"})
    eq("ответили на всё — «Решено»", (s, b["state"]["status"], bool(b["state"]["resolved_at"])), (200, "resolved", True))
    s, q = await гет("оператор", "/api/operator/support/queue", filter="done", **{"as": "Олеся"})
    eq("обращение — в «Решённых»", ([r["key"] for r in q["rows"]], q["counts"]),
       ([ОБЩ], {"all": 1, "waiting": 0, "mine": 0, "done": 1}))
    s, b = await кгет("марк", "/api/support/threads")
    rid = b["threads"][0].get("resolution_id")
    eq("клиенту — «Решено» и вопрос «Удалось решить?»", (b["threads"][0]["status"], bool(rid)), ("resolved", True))
    ТЕЛЕГРАМ.clear()
    s, b = await кпост("марк", "/api/support/feedback", {"key": ОБЩ, "resolution_id": rid, "helped": False})
    eq("«Не помогло» — обращение снова в работе и ждёт", (s, b["thread"]["status"], "resolution_id" in b["thread"]),
       (200, "in_progress", False))
    eq("операторам — что вопрос не решён", ["вопрос не решён" in t["text"] for t in кому(ПОДДЕРЖКА)], [True, True])
    s, b = await кпост("марк", "/api/support/feedback", {"key": ОБЩ, "resolution_id": rid, "helped": False})
    eq("повтор того же ответа ничего не меняет", (s, len(кому(ПОДДЕРЖКА))), (200, 2))
    s, b = await кпост("марк", "/api/support/feedback", {"key": ОБЩ, "resolution_id": "r-чужой", "helped": True})
    eq("ответ на давно закрытый вопрос — отказ", (s, b.get("error")), (409, "stale"))
    s, q = await гет("оператор", "/api/operator/support/queue", filter="waiting", **{"as": "Олеся"})
    eq("оно снова в «Ждут ответа» и в «Моих» у Олеси", ([r["key"] for r in q["rows"]], q["counts"]["mine"]), ([ОБЩ], 1))

    s, b = await кпост("лея", "/api/support/callback", {"want": True})
    eq("без подтверждённого номера звонок не попросить", (s, b.get("error")), (409, "no_phone"))
    ТЕЛЕГРАМ.clear()
    s, b = await кпост("марк", "/api/support/callback", {"key": ОБЩ, "want": True})
    eq("клиент попросил перезвонить", (s, b["thread"]["callback"]), (200, True))
    eq("операторам — просьба и номер, который клиент подтвердил",
       ["просит перезвонить" in t["text"] and "+971500000001" in t["text"] for t in кому(ПОДДЕРЖКА)], [True, True])
    s, b = await кпост("марк", "/api/support/callback", {"key": ОБЩ, "want": True})
    eq("вторая просьба новой не создаёт", len(кому(ПОДДЕРЖКА)), 2)
    s, b = await пост("оператор", "/api/operator/support/send", {"key": ОБЩ, "text": "Сейчас наберу", "as": "Олеся"})
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "resolve", "as": "Олеся"})
    eq("пока просьба о звонке жива, «Решено» нельзя", (s, b.get("reason")), (409, "call"))
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "callback_missed", "as": "Олеся"})
    eq("не дозвонились — попытка сосчитана, просьба жива", (b["state"]["callback"]["attempts"], b["state"]["callback"]["state"]),
       (1, "requested"))
    s, b = await пост("оператор", "/api/operator/support/action", {"key": ОБЩ, "action": "callback_done", "as": "Олеся"})
    eq("перезвонили — просьбы больше нет", (s, b["state"]["callback"], b["state"]["can_resolve"]), (200, None, True))
    s, t = await гет("оператор", "/api/operator/support/open", key=ОБЩ, **{"as": "Олеся"})
    ход = [m.get("event") for m in t["messages"] if m.get("event")]
    eq("ход обращения записан строками для своих",
       [e for e in ход if e in ("handover", "assigned", "resolve", "not_helped", "callback_requested",
                                "callback_missed", "callback_done")],
       ["handover", "assigned", "resolve", "not_helped", "callback_requested", "callback_missed", "callback_done"])

    раздел("── Г. Боты ──────────────────────────────────────────────────────────────")
    ТЕЛЕГРАМ.clear()
    k, m = await support_inbox.capture(ТИМ, channel="bot", text="Здравствуйте, можно оплатить картой?", tg_mid=55, lang="ru")
    БОТ = f"{ТИМ}_general"
    eq("письмо в бот поддержки — та же переписка, с неё началось ожидание", (k, m["seq"], m["first_in_wait"]), (БОТ, 1, True))
    k, m2 = await support_inbox.capture(ТИМ, channel="bot", text="Ау?", tg_mid=56)
    eq("второе письмо подряд — «получили» уже не пишем", m2["first_in_wait"], False)
    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Жанна"})
    eq("оно в общей очереди панели, канал — бот", [(r["key"], r["channel"]) for r in q["rows"] if r["key"] == БОТ], [(БОТ, "bot")])
    s, b = await пост("оператор", "/api/operator/support/send", {"key": БОТ, "text": "Да, можно", "as": "Жанна"})
    о2 = b["message"]
    в_бот = кому(ПОДДЕРЖКА, ТИМ)
    eq("ответ из панели уходит в тот же бот, полным текстом, без имени оператора",
       (len(в_бот), (в_бот or [{}])[0].get("text"), о2["delivery"]["state"], len(кому(ГЛАВНЫЙ, ТИМ))),
       (1, "💬 Да, можно", "accepted", 0))
    СБОЙ.add(ПОДДЕРЖКА)
    s, b = await пост("оператор", "/api/operator/support/send", {"key": БОТ, "text": "Картой курьеру", "as": "Жанна"})
    о3 = b["message"]
    eq("телеграм не принял — ответ сохранён, но помечен «не удалось отправить»",
       (s, о3["delivery"]["state"], b["state"]["delivery_issue"], b["delivered"], b["msg"].get("delivered")),
       (200, "failed", True, False, False))
    s, q = await гет("оператор", "/api/operator/support/queue", filter="waiting", **{"as": "Жанна"})
    eq("такое обращение остаётся среди срочных", БОТ in [r["key"] for r in q["rows"]], True)
    s, b = await пост("оператор", "/api/operator/support/action", {"key": БОТ, "action": "resolve", "as": "Жанна"})
    eq("и «Решено» ему не поставить", (s, b.get("reason")), (409, "delivery"))
    СБОЙ.clear()
    s, b = await пост("оператор", "/api/operator/support/retry-delivery", {"key": БОТ, "message_id": о3["id"], "as": "Жанна"})
    eq("«Повторить» — дошло, пометка снята, в переписке ответ один",
       (s, b["message"]["delivery"]["state"], b["state"]["delivery_issue"],
        sum(1 for t in (await гет("оператор", "/api/operator/support/open", key=БОТ, **{"as": "Жанна"}))[1]["messages"]
            if t.get("text") == "Картой курьеру")), (200, "accepted", False, 1))
    было = len((await sc.thread_doc(БОТ))["messages"])
    got = await support_inbox.edited(ТИМ, channel="bot", tg_mid=55, text="Здравствуйте, можно оплатить картой Visa?")
    eq("клиент исправил письмо в телеграме — та же реплика, версия 2, нового обращения нет",
       ((got or {}).get("version"), len((await sc.thread_doc(БОТ))["messages"])), (2, было))
    eq("правка неизвестного сообщения ничего не создаёт",
       (await support_inbox.edited(ТИМ, channel="bot", tg_mid=999, text="что-то"),
        await support_inbox.edited(НИК, channel="bot", tg_mid=55, text="что-то"),
        len((await sc.thread_doc(БОТ))["messages"])), (None, None, было))
    ТЕЛЕГРАМ.clear()
    await support_inbox.notify_operators(ТИМ, await db.get_user(ТИМ), "вопрос", "bot", БОТ)
    eq("в шапке обращения из бота — имя и ник, номера телеграма нет",
       [("Тим" in t["text"], "@tim_test" in t["text"], str(ТИМ) in t["text"]) for t in ТЕЛЕГРАМ],
       [(True, True, False), (True, True, False)])
    # ответ в телеграме на копию ответа по заказу
    ЗАК = f"{МАРК}_AMB-7001"
    s, b = await кпост("марк", "/api/support/send", {"order_id": "AMB-7001", "text": "Привезли не то"})
    s, b = await пост("оператор", "/api/operator/support/send", {"key": ЗАК, "text": "Пришлите фото", "as": "Савва"})
    mid = await копия_mid(b["message"])
    k, m = await support_inbox.capture(МАРК, channel="mainbot", text="Вот, смотрите", tg_mid=77, reply_tg_mid=mid)
    eq("клиент ответил в телеграме на копию ответа по заказу — попало в переписку заказа, цитатой",
       (k, ((await гет("оператор", "/api/operator/support/open", key=ЗАК, **{"as": "Савва"}))[1]["messages"][-1]
            .get("quote") or {}).get("text")), (ЗАК, "Пришлите фото"))
    k, m = await support_inbox.capture(МАРК, channel="mainbot", text="И ещё вопрос", tg_mid=78)
    eq("а письмо без ответа на копию — в общий вопрос", k, ОБЩ)
    # сторож верификации
    await db.save_order("AMB-7009", {"order_id": "AMB-7009", "customer_id": НИК, "customer_name": "Ник", "total": 90,
                                     "office_name": "JVC", "status": "pending", "pending_verification": True,
                                     "timestamp": (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()})
    eq("сторож верификации сработал", await verify_nag.once(), 1)
    НК = f"{НИК}_general"
    s, t = await кгет("ник", "/api/support/thread", key=НК)
    eq("служебную строку о напоминании клиент не видит, обращением она не стала",
       (t["messages"], (await кгет("ник", "/api/support/threads"))[1]["threads"]), ([], []))
    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Жанна"})
    eq("и в очереди такой переписки нет", НК in [r["key"] for r in q["rows"]], False)
    s, t = await гет("оператор", "/api/operator/support/open", key=НК, **{"as": "Жанна"})
    eq("оператор, открыв её, видит: клиенту напомнили; ответ уйдёт в основной бот",
       ([(m.get("service"), "напомнили про верификацию" in m["text"]) for m in t["messages"]], t["state"]["channel"]),
       ([(True, True)], "mainbot"))

    раздел("── Д. Фото и голосовые ──────────────────────────────────────────────────")
    s, b = await форма("марк", "/api/support/send-image", {"order_id": "AMB-7001", "caption": "вот что привезли",
                                                           "client_msg_id": "p1", "batch_id": "batch-0001", "batch_index": 0},
                       _png())
    ответы_клиенту.append(b)
    ф = b["message"]
    eq("фото принято: подпись, вложение, место в пачке",
       (s, ф["type"], ф["caption"], ф["attachment_id"][:2], ф["batch_id"], ф["batch_index"]),
       (200, "photo", "вот что привезли", "u-", "batch-0001", 0))
    s, тело = await гет("марк", f"/api/support/photo/{ф['attachment_id']}")
    eq("своё фото клиент открывает", (s, тело[:4]), (200, b"\x89PNG"))
    eq("чужое — нет, и оператор без подписи тоже",
       ((await гет("лея", f"/api/support/photo/{ф['attachment_id']}"))[0],
        (await гет("марк", f"/api/operator/support/photo/{ф['attachment_id']}"))[0]), (404, 401))
    eq("оператор и владелец — открывают",
       ((await гет("оператор", f"/api/operator/support/photo/{ф['attachment_id']}"))[0],
        (await гет("владелец", f"/api/owner/support/photo/{ф['attachment_id']}"))[0]), (200, 200))
    s, b = await форма("марк", "/api/support/send-image", {"order_id": "AMB-7001"}, b"<html><script>1</script></html>")
    eq("не картинка под видом фото — отказ", (s, b.get("error")), (400, "not_an_image"))
    s, b = await форма("марк", "/api/support/send-image", {"order_id": "general", "caption": "по-старому"}, _png(), в_теле=True)
    eq("прежняя страница шлёт фото по-старому — принято, адрес в ответе", (s, b["ok"], b["url"].startswith("/uploads/support/")),
       (200, True, True))
    s, b = await форма("оператор", "/api/operator/support/send-image", {"key": ЗАК, "caption": "такой?", "as": "Савва"}, _png())
    eq("оператор отвечает фото — клиенту оно ушло снимком", (s, b["message"]["type"], кому(ГЛАВНЫЙ, МАРК)[-1]["photo"]),
       (200, "photo", True))
    закрытый = Path(ROOT) / "support_private" / "voice"
    закрытый.mkdir(parents=True, exist_ok=True)
    проба = закрытый / "_probe_test.webm"
    проба.write_bytes(b"x")
    try:
        eq("закрытый каталог записей наружу не раздаётся, а обычная статика — раздаётся",
           (await статус("/support_private/voice/_probe_test.webm") in (403, 404),
            await статус("/vendor/ambar-kb.js")), (True, 200))
    finally:
        проба.unlink(missing_ok=True)
    звук = _голос()
    if звук is None:
        раздел("   ffmpeg не найден — голосовые не проверялись")
        s, b = await форма("марк", "/api/support/send-voice", {"client_msg_id": "v1"}, b"x", "audio")
        eq("без ffmpeg голосовые выключены", (s, b.get("error")), (404, "voice_off"))
    else:
        s, b = await форма("марк", "/api/support/send-voice", {"order_id": "AMB-7001", "client_msg_id": "v1"}, звук, "audio")
        ответы_клиенту.append(b)
        г = b["message"]
        eq("голосовое принято: длительность, 48 полосок, расшифровка выключена",
           (s, г["type"], 1500 <= г["duration_ms"] <= 2600, len(г["waveform"]), г["transcript_status"], г["can_edit"]),
           (200, "voice", True, 48, "off", False))
        s, b = await форма("марк", "/api/support/send-voice", {"order_id": "AMB-7001", "client_msg_id": "v1"}, звук, "audio")
        eq("повтор отправки — та же запись, второго файла нет",
           (b["duplicate"], b["message"]["id"] == г["id"], len(list(support_voice.DIR.glob("*")))), (True, True, 1))
        eq("запись слушают клиент, оператор и владелец; чужой клиент — нет",
           [(await гет(кто, f"{путь}/{г['attachment_id']}"))[0] for кто, путь in
            (("марк", "/api/support/voice"), ("оператор", "/api/operator/support/voice"),
             ("владелец", "/api/owner/support/voice"), ("лея", "/api/support/voice"))], [200, 200, 200, 404])
        s, b = await форма("марк", "/api/support/send-voice", {"client_msg_id": "v2"}, b"not a sound " * 80, "audio")
        eq("не звук — отказ", (s, b.get("error")), (415, "bad_voice"))
        s, b = await форма("марк", "/api/support/send-voice", {"client_msg_id": "v3"}, _голос(0.3) or b"", "audio")
        eq("короче 0,6 секунды — отказ", (s, b.get("reason")), (415, "duration"))
        eq("операторам в телеграм — строка о голосовом, слушать в панели",
           any("Голосовое сообщение" in t["text"] and "в панели" in t["text"] for t in кому(ПОДДЕРЖКА, 501)), True)
        await _память()

    раздел("── Е. Прежние ручки — страницам, открытым до выкладки ───────────────────")
    s, b = await кгет("марк", "/api/support/messages", conv_key=ОБЩ)
    eq("прежнее чтение клиента: список сообщений с ролью, текстом и временем",
       (s, {"role", "type", "text", "ts"} <= set(b["messages"][0]), b["messages"][0]["text"]), (200, True, "Где мой заказ AMB-7001?"))
    eq("без заголовка — отказ, с негодной подписью — пустой список, чужой ключ — отказ",
       (await статус("/api/support/messages", conv_key=ОБЩ),
        (await гет("никто", "/api/support/messages", conv_key=ОБЩ)),
        (await гет("лея", "/api/support/messages", conv_key=ОБЩ))[0]), (401, (200, {"messages": []}), 403))
    s, b = await гет("оператор", "/api/operator/support", **{"as": "Олеся"})
    eq("прежний список оператора: строки с «ждёт» и порядком",
       (s, {"key", "wait", "prio", "client", "last_text", "seen"} <= set(b["threads"][0]), isinstance(b["waiting"], int)),
       (200, True, True))
    s, b = await гет("оператор", "/api/operator/support/thread", key=ОБЩ)
    eq("прежняя переписка оператора: реплики людей, без строк хода",
       (s, {m["role"] for m in b["messages"]}, "others" in b, b["client"]["name"]), (200, {"user", "operator"}, True, "Марк"))
    s, b = await гет("оператор", "/api/operator/support/customers", q="марк")
    eq("прежний поиск клиента", (s, [c["name"] for c in b["customers"]]), (200, ["Марк"]))
    s, b = await гет("владелец", "/api/owner/support-threads")
    eq("прежний список STAR", (s, {"key", "name", "count", "last_text"} <= set(b["threads"][0])), (200, True))
    s, b = await гет("владелец", "/api/owner/support-thread", order="AMB-7001")
    eq("прежняя переписка STAR по номеру заказа", (s, b["key"], b["messages"][0]["text"]), (200, ЗАК, "Привезли не то"))

    раздел("── Ж. STAR только читает ────────────────────────────────────────────────")
    s, b = await гет("владелец", "/api/owner/support/queue")
    eq("очередь STAR", (s, {ОБЩ, ЗАК, БОТ} <= {r["key"] for r in b["rows"]}), (200, True))
    s, t = await гет("владелец", "/api/owner/support/open", key=ОБЩ)
    eq("переписка STAR: кто отвечал, заметки, ничего нельзя править",
       (s, "Олеся" in {m.get("by") for m in t["messages"]}, [n["text"] for n in t["notes"]],
        any(m["can_edit"] or m["mine"] for m in t["messages"]), "me" in t), (200, True, ["Клиент нервничает"], False, False))
    s, h = await гет("владелец", "/api/owner/support/history", key=ОБЩ, message_id=о1["id"])
    eq("история правок ответа — все три версии", [v["text"] for v in h["versions"]],
       ["Курьер уже едет", "Курьер уже в пути", "Курьер рядом"])
    писать = [(r.method, r.resource.canonical) for r in КЛ[0].app.router.routes()
              if r.resource and r.resource.canonical.startswith("/api/owner/support") and r.method not in ("GET", "OPTIONS", "HEAD")]
    eq("ручек записи у STAR нет", писать, [])
    eq("оператор без своей подписи в STAR не входит, клиент — к оператору",
       ((await гет("оператор", "/api/owner/support/queue"))[0] in (401, 403),
        (await гет("марк", "/api/operator/support/queue"))[0] in (401, 403)), (True, True))

    раздел("── Ж2. «Чаты» STAR: кто ведёт, с какого времени ждут, часы сервера ─────")
    АДК = f"{АДА}_general"
    ВРЕМЯ = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z"

    def мс(iso):
        return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000) if iso else None

    def стр(d, ключ):
        return d.get(ключ) or {}

    async def чаты(кто="Савва"):
        sr._COUNTS.clear()
        _, L = await гет("владелец", "/api/owner/support-threads")
        _, q = await гет("оператор", "/api/operator/support/queue", limit=200, **{"as": кто})
        return L, {r["key"]: r for r in L["threads"]}, {r["key"]: r for r in q["rows"]}

    await кпост("ада", "/api/support/send", {"text": "Вы работаете?", "client_msg_id": "x1"})
    await кпост("ада", "/api/support/send", {"text": "Ау?", "client_msg_id": "x2"})
    L, сп, оч = await чаты()
    р = стр(сп, АДК)
    eq("строка списка STAR — только то, что на экране: ни телефона, ни номера, ни служебных полей",
       sorted(set().union(*[set(r) for r in L["threads"]])),
       sorted(["key", "order_id", "name", "username", "verified", "banned", "count", "last_ts", "last_role",
               "last_text", "assignee_name", "waiting_since"]))
    eq("два вопроса подряд, никто не ведёт: так и сказано, ждут с первого — то же число, что в очереди оператора",
       ("assignee_name" in р, р.get("assignee_name"), мс(р.get("waiting_since")) == стр(оч, АДК).get("waiting_ms"),
        (await sc.thread_doc(АДК))["waiting_start_seq"], стр(оч, АДК).get("assignee")), (True, None, True, 1, None))
    сейчас = datetime.now(timezone.utc).timestamp() * 1000
    eq("часы сервера: UTC до миллисекунды, рядом с настоящим временем; ожидание — в том же виде и не из будущего",
       (bool(re.fullmatch(ВРЕМЯ, L.get("server_now") or "")), abs(мс(L["server_now"]) - сейчас) < 5000,
        bool(re.fullmatch(ВРЕМЯ, р.get("waiting_since") or "")), (мс(р.get("waiting_since")) or 10 ** 15) <= мс(L["server_now"])),
       (True, True, True, True))
    до = await sc.thread_doc(АДК)
    s, t = await гет("владелец", "/api/owner/support/open", key=АДК)
    await гет("владелец", "/api/owner/support/open", key=АДК, after_seq=0, after_change=0)
    await гет("владелец", "/api/owner/support-thread", key=АДК)
    await гет("владелец", "/api/owner/support/history", key=АДК, message_id=t["messages"][0]["id"])
    eq("владелец открыл и прочёл: запись та же до буквы — никто не назначен, ничего не прочитано",
       (s, [m["text"] for m in t["messages"]], await sc.thread_doc(АДК) == до), (200, ["Вы работаете?", "Ау?"], True))
    eq("номер аккаунта — только в открытой переписке сотрудника (по нему профиль сверяет человека), в списке его нет",
       ((t.get("client") or {}).get("id"), str(АДА) in json.dumps(без_ключей(L))), (АДА, False))
    L, сп, оч2 = await чаты()
    eq("у оператора обращение по-прежнему новое, непрочитанное и ничьё",
       (стр(оч2, АДК).get("status"), стр(оч2, АДК).get("unread"), стр(оч2, АДК).get("assignee"), стр(оч2, АДК).get("waiting_ms") == стр(оч, АДК).get("waiting_ms")),
       ("new", True, None, True))

    await пост("оператор", "/api/operator/support/action", {"key": АДК, "action": "take", "as": "Олеся"})
    L, сп, оч = await чаты()
    eq("Олеся взяла — в списке STAR её имя, ждут с того же времени",
       (стр(сп, АДК).get("assignee_name"), стр(сп, АДК).get("waiting_since") == р.get("waiting_since")), ("Олеся", True))
    await пост("оператор", "/api/operator/support/action",
               {"key": АДК, "action": "assign", "to": sc.staff_sid(name="Жанна"), "as": "Олеся"})
    L, сп, оч = await чаты()
    eq("передала Жанне — в списке Жанна, как и в очереди", (стр(сп, АДК).get("assignee_name"), (стр(оч, АДК).get("assignee") or {}).get("name")),
       ("Жанна", "Жанна"))
    s, b = await пост("оператор", "/api/operator/support/send", {"key": АДК, "text": "я" * 3001, "as": "Жанна"})
    L, сп, оч = await чаты()
    eq("ответ не принят — ждут дальше, с того же времени", (s, стр(сп, АДК).get("waiting_since") == р.get("waiting_since")), (413, True))
    s, b = await пост("оператор", "/api/operator/support/send",
                      {"key": АДК, "text": "Да, работаем", "as": "Жанна", "responds_through_seq": 1, "client_msg_id": "x1"})
    L, сп, оч = await чаты()
    второе = [m for m in (await sc.thread_doc(АДК))["messages"] if m.get("text") == "Ау?"][0]
    eq("номер отправки у каждого свой: «x1» оператора — новое сообщение, а не повтор «x1» клиента",
       (s, сбщ(b).get("text"), сбщ(b).get("by")), (200, "Да, работаем", "Жанна"))
    eq("ответили, видя только первый вопрос, а второй пришёл следом: ждут со второго — и в STAR, и в очереди",
       (мс(стр(сп, АДК).get("waiting_since")) == стр(оч, АДК).get("waiting_ms") == sc.ms_of(второе["ts"]),
        (await sc.thread_doc(АДК))["waiting_start_seq"] == второе["seq"], стр(сп, АДК).get("assignee_name")), (True, True, "Жанна"))
    await пост("оператор", "/api/operator/support/send", {"key": АДК, "text": "Слушаю вас", "as": "Жанна"})
    L, сп, оч = await чаты()
    _, сж, очж = await чаты("Жанна")
    eq("ответили на всё — ожидания нет, и это сказано явно; ведёт по-прежнему Жанна",
       ("waiting_since" in стр(сп, АДК), стр(сп, АДК).get("waiting_since"), стр(оч, АДК).get("waiting_ms"), стр(сп, АДК).get("assignee_name"),
        стр(сп, АДК).get("last_role")), (True, None, None, "Жанна", "operator"))
    eq("строка очереди помнит, кто ответил последним: ему самому — «мой ответ», другому оператору — имя",
       (стр(очж, АДК).get("last_by"), стр(очж, АДК).get("last_mine"), стр(оч, АДК).get("last_by"), стр(оч, АДК).get("last_mine")),
       ("Жанна", True, "Жанна", False))
    await кпост("ада", "/api/support/send", {"text": "А до скольки?", "client_msg_id": "x3"})
    L, сп, оч = await чаты()
    eq("новый вопрос после ответа — ожидание заново, число то же, что в очереди; последним писал клиент",
       (мс(стр(сп, АДК).get("waiting_since")) == стр(оч, АДК).get("waiting_ms"), (мс(стр(сп, АДК).get("waiting_since")) or 0) >= (мс(р.get("waiting_since")) or 10 ** 15),
        стр(оч, АДК).get("last_by"), стр(оч, АДК).get("last_mine"), стр(сп, АДК).get("last_role")), (True, True, "", False, "user"))
    await пост("оператор", "/api/operator/support/send", {"key": АДК, "text": "До полуночи", "as": "Жанна"})
    s, b = await пост("оператор", "/api/operator/support/action", {"key": АДК, "action": "resolve", "as": "Жанна"})
    L, сп, оч = await чаты()
    eq("решено — ожидания нет", (s, стр(сп, АДК).get("waiting_since"), стр(сп, АДК).get("assignee_name")), (200, None, "Жанна"))
    eq("чата нет — владельцу «не найден»: по ключу, по заказу без переписки, без ничего; с негодным ключом — отказ",
       [(await гет("владелец", "/api/owner/support/open", **kw))[0] for kw in
        ({"key": "799999_general"}, {"order": "AMB-7010"}, {}, {"key": "мусор"})], [404, 404, 404, 400])
    s, t = await гет("владелец", "/api/owner/support/open", order="AMB-7001")
    eq("а по номеру заказа с перепиской — она сама", (s, t.get("key"), t.get("order_id")), (200, f"{МАРК}_AMB-7001", "AMB-7001"))
    АДЗ = f"{АДА}_AMB-7010"
    await кпост("ада", "/api/support/send", {"order_id": "AMB-7010", "text": "Когда привезут?", "client_msg_id": "x4"})
    await пост("оператор", "/api/operator/support/send", {"key": АДЗ, "text": "Через полчаса", "as": "Жанна"})
    await пост("оператор", "/api/operator/support/action", {"key": АДЗ, "action": "resolve", "as": "Жанна"})
    sr._COUNTS.clear()
    _, все_решённые = await гет("оператор", "/api/operator/support/queue", filter="done", limit=200, **{"as": "Олеся"})
    _, с1 = await гет("оператор", "/api/operator/support/queue", filter="done", limit=1, **{"as": "Олеся"})
    _, с2 = await гет("оператор", "/api/operator/support/queue", filter="done", limit=1, before=с1["next"], **{"as": "Олеся"})
    ключи_решённых = [r["key"] for r in все_решённые["rows"]]
    eq("очередь отдаёт столько спокойных обращений, сколько просили, и говорит, откуда продолжать",
       (ключи_решённых[:2], [r["key"] for r in с1["rows"]], bool(с1["next"]), [r["key"] for r in с2["rows"]]),
       ([АДЗ, АДК], [АДЗ], True, [АДК]))
    s, t = await гет("владелец", "/api/owner/support/open", order="AMB-7010")
    eq("появилась переписка по заказу — владелец находит её по номеру", (s, t.get("key")), (200, АДЗ))
    раздел("── Ж3. Значок на аватаре: «проверен» и «заблокирован» ───────────────────")
    ТИК = f"{ТИМ}_general"

    def пара(d):
        return (d or {}).get("verified"), (d or {}).get("banned")

    async def признаки(key):
        """Два признака клиента — отовсюду, откуда их берёт экран сотрудника: строка списка STAR,
        строка очереди оператора, открытая переписка у оператора и у владельца, прежняя ручка STAR."""
        _, сп, оч = await чаты()
        _, оп = await гет("оператор", "/api/operator/support/open", key=key, **{"as": "Савва"})
        _, вл = await гет("владелец", "/api/owner/support/open", key=key)
        _, ст = await гет("владелец", "/api/owner/support-thread", key=key)
        return [пара(стр(сп, key)), пара(стр(оч, key).get("client")), пара(оп.get("client")),
                пара(вл.get("client")), пара(ст.get("client"))]

    async def поле(uid, **поля):
        await db._db.users.update_one({"telegram_id": uid}, {"$set": поля})

    eq("обычный клиент: оба признака — «нет», и это именно «нет», а не пропуск: в списке STAR, в очереди оператора, "
       "в переписке у оператора и у владельца", await признаки(АДК), [(False, False)] * 5)
    await db.verify_user(АДА)
    _, сп, оч = await чаты()
    eq("клиента проверили — «проверен» везде, и в обоих его чатах (общий вопрос и заказ) одно и то же",
       (await признаки(АДК), пара(стр(сп, АДЗ)), пара(стр(оч, АДЗ).get("client"))), ([(True, False)] * 5, (True, False), (True, False)))
    await кгет("ада", "/api/support/threads")
    await кгет("ада", "/api/support/thread", key=АДК)
    await db.ban_user(АДА, "проверка значка", 1)
    eq("проверенного заблокировали — оба признака «да»: какой значок рисовать, решает экран (красный)",
       await признаки(АДК), [(True, True)] * 5)
    await кгет("ада", "/api/support/threads")
    await кгет("ада", "/api/support/thread", key=АДК)
    eq("самому клиенту — ни одного признака: ни пока он проверен, ни когда заблокирован",
       sorted(ключи(ответы_клиенту) & {"verified", "banned", "is_banned", "verify_wait", "verify_declined"}), [])
    await db.unban_user(АДА)
    eq("бан сняли — «заблокирован» снова «нет», «проверен» остался: синий значок возвращается",
       await признаки(АДК), [(True, False)] * 5)
    await db.ban_user(ТИМ, "проверка значка", 1)
    было = await признаки(ТИК)
    await db.unban_user(ТИМ)
    eq("непроверенного заблокировали и разблокировали: после снятия бана «проверен» не появляется",
       (было, await признаки(ТИК)), ([(False, True)] * 5, [(False, False)] * 5))
    await поле(ТИМ, verify_requested=True)
    ждёт = await признаки(ТИК)
    _, оч = (await чаты())[1:]
    await поле(ТИМ, verify_requested=False, verify_declined=True)
    eq("заявка на проверке и отклонённая заявка — не «проверен» и не «заблокирован»; что заявка ждёт, оператор знает отдельно",
       (ждёт, (стр(оч, ТИК).get("client") or {}).get("verify_wait"), await признаки(ТИК)),
       ([(False, False)] * 5, True, [(False, False)] * 5))
    await поле(ТИМ, verify_declined=False)
    await поле(МАРК, banned=True)
    по_старому = await признаки(ОБЩ)
    await db._db.users.update_one({"telegram_id": МАРК}, {"$unset": {"banned": ""}})
    eq("бан, записанный прежним полем, тоже виден", по_старому, [(False, True)] * 5)
    L, сп, оч = await чаты()
    eq("признаки — всегда «да» или «нет», в каждой строке списка STAR и очереди",
       ({type(v) for r in L["threads"] for v in пара(r)}, {type(v) for r in оч.values() for v in пара(r.get("client"))}),
       ({bool}, {bool}))
    счёт = {"пачек": 0, "по_одному": 0}
    пачкой, по_одному = sc.users_brief, db.get_user

    async def _пачкой(ids):
        счёт["пачек"] += 1
        return await пачкой(ids)

    async def _по_одному(uid):
        счёт["по_одному"] += 1
        return await по_одному(uid)
    sc.users_brief, db.get_user = _пачкой, _по_одному
    try:
        _, L = await гет("владелец", "/api/owner/support-threads")
    finally:
        sc.users_brief, db.get_user = пачкой, по_одному
    eq("список STAR читает клиентов одной пачкой, как и до значков: признаки — из неё же, запросов по одному клиенту нет",
       (счёт["пачек"], счёт["по_одному"], len(L["threads"]) > 3), (1, 0, True))
    await поле(АДА, verified=False)
    eq("после проверок клиенты — как были: без признаков", (await признаки(АДК), await признаки(ТИК), await признаки(ОБЩ)),
       ([(False, False)] * 5,) * 3)
    раздел("── З. Что уходит наружу ─────────────────────────────────────────────────")
    все = ключи(ответы_клиенту)
    eq("клиенту не ушло ни одного служебного поля", sorted(все & ЛИШНЕЕ), [])
    текст = json.dumps(ответы_клиенту, ensure_ascii=False)
    eq("ни имени оператора, ни заметки, ни строк хода",
       [x for x in ("Олеся", "Жанна", "Савва", "Клиент нервничает", "Принято от оператора", "Решено: ", "В работе: ", "напомнили")
        if x in текст], [])
    позже = json.dumps(ответы_клиенту[после_правок:], ensure_ascii=False)
    eq("после правки и скрытия — ни прежних версий, ни убранного",
       [x for x in ("Курьер уже едет", "Курьер уже в пути", "Где мой заказ?\"", "не туда написал") if x in позже], [])
    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Олеся"})
    s, f = await гет("оператор", "/api/operator/support/find", q="марк")
    s, t = await гет("оператор", "/api/operator/support/open", key=ОБЩ, **{"as": "Олеся"})
    без_номера = {**t, "client": {k: v for k, v in t["client"].items() if k != "id"},
                  "others": [{**r, "client": {k: v for k, v in r["client"].items() if k != "id"}} for r in t["others"]]}
    eq("номер телеграма клиента у оператора: в очереди и в поиске его нет; в открытой переписке — одним полем "
       "client.id (и у соседних переписок того же человека), больше нигде; поиском по номеру не найти",
       (str(МАРК) in json.dumps(без_ключей([q, f])), t["client"].get("id"),
        {r["client"].get("id") for r in t["others"]} <= {МАРК}, str(МАРК) in json.dumps(без_ключей(без_номера)),
        (await гет("оператор", "/api/operator/support/find", q=str(МАРК)))[1]["customers"]), (False, МАРК, True, False, []))
    eq("поиск: по имени, нику, телефону и номеру заказа",
       [[c["key"] for c in (await гет("оператор", "/api/operator/support/find", q=x))[1]["customers"]]
        for x in ("Лея", "@tim_test", "0000001", "amb-7001")],
       [[f"{ЛЕЯ}_general"], [f"{ТИМ}_general"], [ОБЩ], [ЗАК]])

    раздел("── И. Фон ───────────────────────────────────────────────────────────────")
    await кпост("марк", "/api/support/send", {"order_id": "AMB-7001", "text": "Так что с заказом?"})
    ВЛАДЕЛЬЦАМ.clear()
    c = db._db.support_messages
    давно = datetime.now(timezone.utc) - timedelta(minutes=16)
    await c.update_one({"conv_key": ЗАК}, {"$set": {"waiting_since": давно.isoformat(),
                                                    "waiting_ms": int(давно.timestamp() * 1000)}})
    await sr._noreply_tick(); await sr._noreply_tick()
    eq("клиент ждёт 15 минут — владельцы узнают один раз", [k for k, _ in ВЛАДЕЛЬЦАМ], ["support.noreply"])
    eq("в письме — имя и заказ, без номера телеграма",
       ("Марк" in ВЛАДЕЛЬЦАМ[0][1], "AMB-7001" in ВЛАДЕЛЬЦАМ[0][1], str(МАРК) in ВЛАДЕЛЬЦАМ[0][1]), (True, True, False))
    позавчера = datetime.now(timezone.utc) - timedelta(hours=7)
    await c.update_one({"conv_key": ОБЩ}, {"$set": {"waiting_since": позавчера.isoformat(),
                                                    "waiting_ms": int(позавчера.timestamp() * 1000), "waiting_start_seq": 1}})
    await sr._noreply_tick()
    eq("давнее ожидание не будим", len(ВЛАДЕЛЬЦАМ), 1)
    # недоделанная рассылка
    ТЕЛЕГРАМ.clear()
    await sc.append(f"{ЛЕЯ}_general", {"role": "user", "type": "text", "text": "Hello"}, channel="app",
                          job={"id": "j-old", "kind": "inbound", "who": {"name": "Лея", "username": ""}})
    await c.update_one({"conv_key": f"{ЛЕЯ}_general"},
                       {"$set": {"jobs.0.at": (datetime.now(timezone.utc) - timedelta(minutes=3)).isoformat()}})
    await sr._sweep_jobs(); await тихо(); await sr._sweep_jobs()
    eq("сообщение записали, а разослать не успели (перезапуск) — рассылка доделана, один раз",
       (sorted(t["chat"] for t in кому(ПОДДЕРЖКА)), ((await sc.thread_doc(f"{ЛЕЯ}_general")) or {}).get("jobs")), ([501, 502], []))
    eq("у клиента без ника в шапке нет ни «@—», ни номера", ["@" in t["text"] or str(ЛЕЯ) in t["text"] for t in кому(ПОДДЕРЖКА)],
       [False, False])
    # прежние переписки
    await c.insert_one({"conv_key": "700050_general", "channel": "app", "messages": [
        {"role": "user", "text": "старый вопрос", "ts": "2026-12-20T09:00:00+00:00"},
        {"role": "operator", "text": "старый ответ", "by": "@old_nick", "ts": "2026-12-20T09:05:00+00:00"},
        {"role": "operator", "type": "text", "ts": "2026-12-20T09:06:00+00:00",
         "text": "🤖 Автоматически: клиенту напомнили про верификацию (заказ #A1)"}]})
    await c.insert_one({"conv_key": "700051_AMB-6000", "messages": [
        {"role": "user", "text": "жду ответа", "ts": sc.now_iso()}]})
    eq("прежним перепискам поставлено состояние", await sc.backfill(pause=0) >= 2, True)
    sr._COUNTS.clear()
    s, q = await гет("оператор", "/api/operator/support/queue", **{"as": "Олеся"})
    стр = {r["key"]: r for r in q["rows"]}
    eq("и они в очереди: отвеченная — спокойная, без ответа — ждёт",
       (стр["700050_general"]["status"], стр["700050_general"]["waiting_ms"], стр["700051_AMB-6000"]["status"],
        bool(стр["700051_AMB-6000"]["waiting_ms"])), ("waiting_customer", None, "new", True))
    КЛИЕНТЫ["старый"] = {"id": 700050, "first_name": "Старый"}
    s, b = await кгет("старый", "/api/support/threads")
    eq("старые ответы клиенту значком не считаются", (b["threads"][0]["count"], b["unread_total"]), (2, 0))
    s, t = await кгет("старый", "/api/support/thread", key="700050_general")
    eq("ни ник оператора, ни служебная строка из старой записи клиенту не уходят",
       ("old_nick" in json.dumps(t), "Автоматически" in json.dumps(t, ensure_ascii=False), len(t["messages"])),
       (False, False, 2))
    eq("отметки «прочитано» у прежней переписки нет — прочитанным считается всё, что в ней есть",
       (t["read_seq"] >= t["messages"][-1]["seq"], t["thread"]["unread_count"]), (True, 0))
    eq("очередь: кто ждёт — сверху", [bool(r["waiting_ms"]) for r in q["rows"]],
       sorted([bool(r["waiting_ms"]) for r in q["rows"]], reverse=True))
    # тридцать одновременных отправок
    out = await asyncio.gather(*[пост("лея", "/api/support/send", {"text": f"m{i}", "client_msg_id": f"c{i}"}) for i in range(30)])
    d = await sc.thread_doc(f"{ЛЕЯ}_general")
    eq("тридцать одновременных сообщений: все записаны, номера подряд",
       ([s for s, _ in out] == [200] * 30, sorted(b["message"]["seq"] for _, b in out) == list(range(2, 32)),
        len(d["messages"])), (True, True, 31))

    await _расшифровка(кгет, ответы_клиенту)

    раздел("── Л. Номер телеграма ───────────────────────────────────────────────────")
    номера = [str(x) for x in (МАРК, ЛЕЯ, ТИМ, НИК, АДА, 700050, 700051)]
    eq("за весь прогон номера клиента нет ни в одном сообщении телеграма",
       ([t["text"][:60] for t in ВСЁ_ТГ if any(n in t["text"] or n in " ".join(_надписи(t["kb"])) for n in номера)],
        len(ВСЁ_ТГ) > 40), ([], True))
    eq("и ни в одном письме владельцам", [x[:60] for _, x in ВЛАДЕЛЬЦАМ if any(n in x for n in номера)], [])


def _разница(a, b):
    """Что в записи переписки изменилось, кроме положенного расшифровке."""
    a, b = a or {}, b or {}
    можно = {"revision", "change_cursor", "changes", "stt", "messages"}
    в_сообщении = {"transcript_status", "transcript", "version", "stt_due", "stt_tries"}
    out = sorted(k for k in set(a) | set(b) if k not in можно and a.get(k) != b.get(k))
    ma, mb = a.get("messages") or [], b.get("messages") or []
    if len(ma) != len(mb):
        out.append("messages.length")
    for i, (x, y) in enumerate(zip(ma, mb)):
        out += [f"messages.{i}.{k}" for k in sorted(set(x) | set(y)) if k not in в_сообщении and x.get(k) != y.get(k)]
    return out


async def _память():
    """Д, продолжение. Память на разбор голосового: файл от клиента не занимает её больше отмеренного."""
    раздел("   память на разбор голосового")

    def с_программами(есть, f):
        """f() на машине, где из программ нашлись только эти."""
        было, support_voice.shutil = support_voice.shutil, SimpleNamespace(which=lambda n: "/usr/bin/" + n if есть(n) else None)
        try:
            return f()
        finally:
            support_voice.shutil = было

    eq("на сервере потолок на весь разбор держит ядро: 150 МБ, стек потока — мегабайт; нет prlimit (мак) — одни ключи ffmpeg",
       (с_программами(lambda n: True, lambda: support_voice.bounded("ffmpeg"))[:4],
        с_программами(lambda n: n != "prlimit", lambda: support_voice.bounded("ffmpeg"))[0]),
       (["prlimit", "--data=150000000", "--stack=1000000", "ffmpeg"], "ffmpeg"))

    async def звук(path):
        try:
            return len(await ДВИЖОК["звук записи"](path)) // 32          # миллисекунд
        except Exception as e:                       # noqa: BLE001 — чужая запись не читается, это не сбой теста
            return type(e).__name__

    async def запись(сек, данные):
        """Принять запись и прочитать её для расшифровки → (контейнер, длина верна, расшифровке достался весь звук)."""
        try:
            r = await support_voice.accept(данные)
        except support_voice.BadVoice as e:
            return f"отказ: {e}"
        мс = await звук(support_voice.path_of(r["attachment_id"])[0])
        support_voice.discard(r["attachment_id"])
        return r["attachment_id"][-1], abs(r["duration_ms"] - сек * 1000) <= 80, isinstance(мс, int) and abs(мс - r["duration_ms"]) <= 10

    # Дальше — одни ключи ffmpeg, без потолка ядра: на маке его и так нет, а на Linux он заслонил бы их собой.
    настоящий, support_voice.shutil = support_voice.shutil, SimpleNamespace(which=lambda n: None if n == "prlimit" else shutil.which(n))
    try:
        mp4 = _голос(2, "v.mp4", AAC)
        на_диске = sorted(support_voice.DIR.glob("*"))
        for i, (что, файл) in enumerate((("двадцать миллионов кадров", _раздуть(mp4, 20_000_000)),
                                         ("сто дорожек по триста тысяч кадров", _раздуть(mp4, 300_000, 100)))):
            было = _пик()
            s, b = await форма("марк", "/api/support/send-voice", {"client_msg_id": f"m{i}"}, файл, "audio")
            eq(f"файл меньше 300 КБ, а в нём {что}, — отказ; память на него не ушла, на диске ничего не осталось",
               (len(файл) < 300_000, s, b.get("error"), _ушло(было), sorted(support_voice.DIR.glob("*")) == на_диске),
               (True, 415, "bad_voice", "меньше 150 МБ", True))
        # Приём отбрасывает раздутую таблицу и видит в файле только настоящие две секунды — такой он пропускает.
        with tempfile.TemporaryDirectory() as d:
            p, было = Path(d, "v.mp4"), _пик()
            p.write_bytes(_раздуть(_голос(2, "v.mp4", AAC + ЧАСТЯМИ), 20_000_000))
            await звук(p)
            eq("раздутая таблица рядом с настоящим звуком — и перед расшифровкой память на неё не уходит", _ушло(было), "меньше 150 МБ")

        OPUS = ("-c:a", "libopus", "-b:a", "128k")
        виды = [(сек, имя, ключи) for сек in (0.7, 59) for имя, ключи in
                (("v.webm", OPUS), ("v.ogg", OPUS), ("v.mp4", AAC), ("v.mp4", AAC + ЧАСТЯМИ))]
        with ThreadPoolExecutor(4) as ex:
            записи = list(ex.map(lambda в: _голос(*в), виды))
        eq("обычные записи под тем же пределом принимаются целиком, и расшифровке достаётся весь звук: "
           "WebM, Ogg, MP4 и MP4 частями, 0,7 секунды и почти минута",
           await asyncio.gather(*(запись(в[0], з) for в, з in zip(виды, записи))), [(c, True, True) for c in "wommwomm"])
    finally:
        support_voice.shutil = настоящий


async def _расшифровка(кгет, ответы_клиенту):
    """К. Расшифровка голосового. Часы свои (now), движок подменён."""
    раздел("── К. Расшифровка голосового ────────────────────────────────────────────")
    НК = f"{НИК}_general"
    начало, Т, СЕК = len(ответы_клиенту), sc.now_ms(), 1000
    ТЕКСТ = "Привезите, пожалуйста, лёд"

    async def принять(data):
        """Запись принята без ffmpeg: расшифровке всё равно, чем её проверяли."""
        aid = "v" + os.urandom(10).hex() + "w"
        support_voice.DIR.mkdir(parents=True, exist_ok=True)
        (support_voice.DIR / f"{aid}.webm").write_bytes(data)
        return {"attachment_id": aid, "duration_ms": 4000, "waveform": [9] * 48}

    async def шлёт(cmid, кто="ник"):
        s, b = await форма(кто, "/api/support/send-voice", {"client_msg_id": cmid}, b"\x1aE\xdf\xa3" + cmid.encode(), "audio")
        ответы_клиенту.append(b)
        return сбщ(b)

    async def клиенту(m, кто="ник", key=НК):
        s, t = await кгет(кто, "/api/support/thread", key=key)
        return next((x for x in (t.get("messages") or []) if x.get("id") == m.get("id")), {})

    async def сотруднику(m, кто="оператор"):
        путь, q = ("/api/operator/support/open", {"as": "Олеся"}) if кто == "оператор" else ("/api/owner/support/open", {})
        s, t = await гет(кто, путь, key=НК, **q)
        return next((x for x in (t.get("messages") or []) if x.get("id") == m.get("id")), {})

    def вид(m):
        return m.get("transcript_status"), m.get("transcript"), m.get("version")

    async def очередь():
        return [(k, mid) for k, mid, _due in await sc.stt_queue()]

    async def одна(cmid, ответ=None, звук=None, файл=True):
        """Одно голосовое через фон. → (статус и текст, сколько раз читали запись,
        сколько раз слушал движок, что осталось в очереди)."""
        m = await шлёт(cmid)
        ДВИЖОК.update(ответы=[] if ответ is None else [ответ], звук=b"\0" * 32000 if звук is None else звук,
                      читал=0, слушал=0)
        if not файл:
            for f in support_voice.DIR.glob((m.get("attachment_id") or "нет") + ".*"):
                f.unlink()
        await sr._stt_once(Т)
        return вид(await клиенту(m))[:2], ДВИЖОК["читал"], ДВИЖОК["слушал"], await очередь()

    # Запор движка: на сервере — без сети и без прав сервера; запереть нечем — не запускать.
    def запор(платформа, кто, есть):
        """support_stt._cage() на машине с такой системой, пользователем и набором программ."""
        было = support_stt.sys, support_stt.os, support_stt.shutil
        support_stt.sys = SimpleNamespace(platform=платформа)
        support_stt.os = SimpleNamespace(geteuid=lambda: кто)
        support_stt.shutil = SimpleNamespace(which=lambda n: "/usr/bin/" + n if n in есть else None)
        try:
            return support_stt._cage()
        finally:
            support_stt.sys, support_stt.os, support_stt.shutil = было

    async def запуск(cage):
        """Настоящий _engine с подменённым запором: что и с каким окружением он запустил бы."""
        пуски = []

        async def _exec(cmd, *, data=None, timeout=0, env=None):
            пуски.append((list(cmd), env))
            return b'{"text": "ok", "lang": "ru"}'
        было = support_stt._cage, support_stt._exec, support_stt.shutil
        support_stt._cage, support_stt._exec = (lambda: cage), _exec
        support_stt.shutil = SimpleNamespace(which=lambda n: "/usr/bin/" + n)      # на машине есть всё, как на сервере
        try:
            try:
                итог = await ДВИЖОК["запуск"](b"\0" * 32000)
            except Exception as e:                       # noqa: BLE001
                итог = type(e).__name__
        finally:
            support_stt._cage, support_stt._exec, support_stt.shutil = было
        return итог, пуски

    на_сервере = запор("linux", 0, {"unshare", "setpriv"}) or []
    eq("сервер (Linux, root): движок запускается в пространстве без сети и не от root, без групп и без права вернуть права",
       (на_сервере[:4], [x.split("=")[0] for x in на_сервере[4:]],
        [x for x in на_сервере if x.startswith(("--reuid=", "--regid=")) and x.split("=")[1] in ("0", "root")]),
       (["unshare", "--net", "--", "setpriv"], ["--reuid", "--regid", "--clear-groups", "--no-new-privs"], []))
    eq("запереть нечем — запора нет: Linux не от root, Linux без unshare, без setpriv; машина разработчика — без запора",
       (запор("linux", 1000, {"unshare", "setpriv"}), запор("linux", 0, {"setpriv"}), запор("linux", 0, {"unshare"}),
        запор("darwin", 501, set())), (None, None, None, []))
    итог, пуски = await запуск(None)
    eq("запора нет — движок не запускается вовсе, запись ждёт следующей попытки", (итог, пуски), ("Busy", []))
    итог, пуски = await запуск(["unshare", "--net", "--", "setpriv", "--reuid=65534"])
    cmd, env = пуски[0] if пуски else ([], {})
    eq("с запором: команда начинается с него; окружение своё — ключей и настроек сервера в нём нет, телеметрия "
       "библиотеки выключена, модель берётся только с диска",
       (итог, cmd[:5], "-I" in cmd, sorted(env or ["всё окружение сервера"])),
       ("ok", ["unshare", "--net", "--", "setpriv", "--reuid=65534"], True,
        ["HF_HUB_OFFLINE", "HOME", "LANG", "OMP_NUM_THREADS", "ORT_DISABLE_TELEMETRY", "PATH"]))
    eq("за запором: кончится память — первым снимут движок, а не базу и не сайт; процессор движок уступает сайту",
       cmd[5:12], ["choom", "-n", "1000", "--", "nice", "-n", "10"])

    # Голосовое из раздела Д (оно есть, когда на машине есть ffmpeg) принято без движка.
    раньше = [(d["conv_key"], m["id"]) for d in await db._db.support_messages.find({}).to_list(None)
              for m in sc.messages_of(d) if m["type"] == "voice" and m.get("transcript_status") == "off"]
    настоящие = support_voice.available, support_voice.accept
    support_voice.available, support_voice.accept = (lambda: True), принять
    try:
        s, b = await кгет("ник", "/api/support/threads")
        eq("движка расшифровки нет — страница о расшифровке не знает", (b.get("features") or {}).get("transcript"), False)
        г0 = await шлёт("s0")
        eq("голосовое без движка: текста не ждёт, в очередь не встало, фону делать нечего",
           (вид(г0), await очередь(), await sr._stt_once(Т)), (("off", "", 1), [], False))

        ДВИЖОК["есть"] = True
        s, b = await кгет("ник", "/api/support/threads")
        eq("движок есть — расшифровка включена", (b.get("features") or {}).get("transcript"), True)
        г1 = await шлёт("s1")
        eq("голосовое с движком ждёт текста и стоит в очереди",
           (вид(г1), await очередь()), (("pending", "", 1), [(НК, г1.get("id"))]))

        s, t = await кгет("ник", "/api/support/thread", key=НК)
        курсор = t.get("change_cursor") or 0
        s, t = await гет("оператор", "/api/operator/support/open", key=НК, **{"as": "Олеся"})
        курсор_оп = (t.get("state") or {}).get("change_cursor") or 0
        ДВИЖОК["ответы"] = ["  Привезите,   пожалуйста,\n лёд  "]
        ловец, уровень = _Журнал(), sr.log.level
        sr.log.addHandler(ловец); sr.log.setLevel(logging.INFO); logging.disable(logging.NOTSET)
        до, тг, вл = await sc.thread_doc(НК), len(ВСЁ_ТГ), len(ВЛАДЕЛЬЦАМ)
        try:
            сделал = await sr._stt_once(Т)
        finally:
            logging.disable(logging.CRITICAL); sr.log.removeHandler(ловец); sr.log.setLevel(уровень)
        после = await sc.thread_doc(НК)
        eq("фон взял запись, движок слушал её один раз, очередь пуста", (сделал, ДВИЖОК["слушал"], await очередь()), (True, 1, []))
        eq("расшифровка поменяла только текст, его статус и версию сообщения: время, ожидание, место в очереди, "
           "непрочитанное и последняя строка — прежние", _разница(до, после), [])
        eq("в телеграм и владельцам из-за расшифровки не ушло ничего", (len(ВСЁ_ТГ) - тг, len(ВЛАДЕЛЬЦАМ) - вл), (0, 0))
        eq("в журнале — итог и время, без текста записи и без клиента",
           (len(ловец.строки), [x for x in ловец.строки if "лёд" in x or "Привезите" in x or str(НИК) in x]), (1, []))
        у_кл = await клиенту(г1)
        eq("клиенту: то же сообщение, текст готов, версия 2; лишние пробелы и переводы строк убраны; «изменено» нет",
           (вид(у_кл), у_кл.get("seq") == г1.get("seq"), у_кл.get("edited_at")), (("ready", ТЕКСТ, 2), True, None))
        у_оп, у_вл = await сотруднику(г1), await сотруднику(г1, "владелец")
        eq("оператор и владелец видят текст; «изменено» и истории правок у голосового нет",
           ([вид(x)[:2] for x in (у_оп, у_вл)], [(x.get("edited_at"), x.get("can_view_history")) for x in (у_оп, у_вл)]),
           ([("ready", ТЕКСТ)] * 2, [(None, False)] * 2))
        s, t = await кгет("ник", "/api/support/thread", key=НК, after_change=курсор, after_seq=г1.get("seq") or 0)
        eq("открытой странице клиента текст приходит событием, нового сообщения при этом нет",
           ([(c.get("type"), c.get("message_id") == г1.get("id"), вид(c.get("message") or {})) for c in t.get("changes") or []],
            t.get("messages")), ([("transcript_updated", True, ("ready", ТЕКСТ, 2))], []))
        s, t = await гет("оператор", "/api/operator/support/open", key=НК, after_change=курсор_оп,
                         after_seq=г1.get("seq") or 0, **{"as": "Олеся"})
        eq("и открытой панели оператора — тоже", [(c.get("type"), вид(c.get("message") or {})[:2]) for c in t.get("changes") or []],
           [("transcript_updated", ("ready", ТЕКСТ))])
        eq("опоздавший итог готовый текст не затирает",
           (await sc.stt_publish(НК, г1.get("id"), у_оп.get("attachment_id"), text="другое"), вид(await клиенту(г1))),
           ("", ("ready", ТЕКСТ, 2)))

        г2 = await шлёт("s2")
        eq("итог по другой записи к сообщению не пристаёт",
           (await sc.stt_publish(НК, г2.get("id"), "v" + "0" * 20 + "w", text="чужое"), вид(await клиенту(г2))),
           ("", ("pending", "", 1)))
        ДВИЖОК.update(ответы=[support_stt.Busy("x")] * 3, слушал=0)
        ход = []
        for сдвиг in (0, 1, 5, 6, 35):                 # секунд от первой попытки
            ход.append((await sr._stt_once(Т + сдвиг * СЕК), ДВИЖОК["слушал"], вид(await клиенту(г2))[0]))
        eq("движок не справился: повтор через 5 секунд, потом через 30, после третьей попытки — «не удалось»; "
           "раньше срока запись не берут", ход,
           [(True, 1, "pending"), (False, 1, "pending"), (True, 2, "pending"), (False, 2, "pending"), (True, 3, "failed")])
        eq("после отказа: очередь пуста, текста нет, версия выросла — страница узнает", (await очередь(), вид(await клиенту(г2))),
           ([], ("failed", "", 2)))

        eq("в записи тишина — «не удалось» сразу, без повторов", await одна("s3", "   "), (("failed", ""), 1, 1, []))
        eq("подпись из ролика вместо речи («Субтитры сделал…») — не слова клиента",
           await одна("s4", "Субтитры сделал DimaTorzok"), (("failed", ""), 1, 1, []))
        eq("то же с «Продолжение следует…»", await одна("s5", "Продолжение следует..."), (("failed", ""), 1, 1, []))
        eq("а фраза клиента с такими же словами остаётся", await одна("s6", "Спасибо за просмотр заказа, всё привезли"),
           (("ready", "Спасибо за просмотр заказа, всё привезли"), 1, 1, []))
        eq("запись не раскодировалась — «не удалось» сразу, движок не звали", await одна("s7", звук=OSError("x")),
           (("failed", ""), 1, 0, []))
        eq("запись короче трети секунды — движок не звали", await одна("s8", звук=b"\0" * 3200), (("failed", ""), 1, 0, []))
        eq("файла записи нет — «не удалось», ни чтения, ни движка", await одна("s9", файл=False), (("failed", ""), 0, 0, []))
        eq("длинный текст обрезается до 4000 знаков", len((await одна("s10", "слово " * 2000))[0][1] or ""), 4000)

        г11 = await шлёт("s11")
        взял = await sc.stt_claim(НК, г11.get("id"), now=Т)
        eq("взятую запись второй не берёт, пока её держит первый; срок вышел — берёт, и это вторая попытка",
           ((взял or {}).get("stt_tries"), await sc.stt_claim(НК, г11.get("id"), now=Т + sc.STT_LEASE_MS - 1),
            await sr._stt_once(Т + 60 * СЕК), ((await sc.stt_claim(НК, г11.get("id"), now=Т + sc.STT_LEASE_MS)) or {}).get("stt_tries")),
           (1, None, False, 2))
        eq("итог того, кто держит запись, записывается",
           (await sc.stt_publish(НК, г11.get("id"), г11.get("attachment_id"), text="Жду у подъезда"), вид(await клиенту(г11))),
           ("ready", ("ready", "Жду у подъезда", 2)))

        г12 = await шлёт("s12")
        s, t = await кгет("ник", "/api/support/thread", key=НК)
        курсор = t.get("change_cursor") or 0
        await пост("ник", "/api/support/hide", {"key": НК, "message_id": г12.get("id")})
        ДВИЖОК.update(ответы=["Это было не вам"])
        await sr._stt_once(Т)
        s, t = await кгет("ник", "/api/support/thread", key=НК, after_change=курсор, after_seq=0)
        eq("клиент убрал голосовое до расшифровки: ему текст не приходит ни сообщением, ни событием; сотрудник его видит",
           ("Это было не вам" in json.dumps(t, ensure_ascii=False), [c.get("type") for c in t.get("changes") or []],
            вид(await сотруднику(г12))[:2]), (False, ["message_hidden"], ("ready", "Это было не вам")))

        давно = (datetime.now(timezone.utc) - timedelta(days=9)).isoformat()
        старое = (await sc.append(НК, {"role": "user", "type": "voice", "via": "app", "transcript_status": "off",
                                      "attachment_id": "v" + "1" * 20 + "w", "duration_ms": 3000, "ts": давно},
                                  channel="app")).msg
        неделя = Т - 7 * 86400 * СЕК
        было, встало = await очередь(), await sc.stt_requeue(неделя)
        eq("голосовые, принятые без движка, встают в очередь, когда он появился; старше недели — нет",
           (было, встало, await очередь(), вид(await клиенту(г0)), (await клиенту(старое)).get("transcript_status")),
           ([], len(раньше) + 1, раньше + [(НК, г0.get("id"))], ("pending", "", 1), "off"))
        eq("второй проход никого не добавляет", (await sc.stt_requeue(неделя), await очередь()),
           (0, раньше + [(НК, г0.get("id"))]))
        for _ in раньше:
            await sr._stt_once(Т)

        АК = f"{АДА}_general"
        г13 = await шлёт("s13", "ада")
        ДВИЖОК.update(ответы=["раз", "два"])
        порядок = await очередь()
        await sr._stt_once(Т)
        eq("очередь: раньше отправленное расшифровывается первым",
           (порядок, вид(await клиенту(г0))[:2], вид(await клиенту(г13, "ада", АК))[:2], await очередь()),
           ([(НК, г0.get("id")), (АК, г13.get("id"))], ("ready", "раз"), ("pending", ""), [(АК, г13.get("id"))]))
        eq("фон доделывает очередь до конца", (await sr._stt_once(Т), await sr._stt_once(Т), вид(await клиенту(г13, "ада", АК))[:2]),
           (True, False, ("ready", "два")))

        г14 = await шлёт("s14")
        ДВИЖОК.update(есть=False, читал=0, слушал=0)
        for сдвиг in (0, 5, 35):
            await sr._stt_once(Т + сдвиг * СЕК)
        eq("движок пропал, пока запись ждала: три попытки и «не удалось»; запись при этом никто не читал",
           (вид(await клиенту(г14))[0], ДВИЖОК["читал"], ДВИЖОК["слушал"], await очередь()), ("failed", 0, 0, []))

        # Строка очереди оператора: у голосового — длина записи, та же, что в самой переписке.
        async def строка():
            s, q = await гет("оператор", "/api/operator/support/queue", filter="all", **{"as": "Олеся"})
            return next((r for r in q.get("rows") or [] if r.get("key") == НК), {})

        ДВИЖОК.update(есть=False, читал=0, слушал=0)
        г17 = await шлёт("s17")
        р, в_переписке = await строка(), (await сотруднику(г17)).get("duration_ms")
        eq("последнее слово — голосовое: в строке очереди его длина, та же, что в переписке",
           (р.get("last_type"), р.get("last_text"), р.get("last_duration_ms"), в_переписке),
           ("voice", "Голосовое сообщение", 4000, 4000))
        eq("запись принята, пока движка на машине нет: расшифровки у неё нет, в очереди её нет",
           (вид(await клиенту(г17))[:2], await очередь()), (("off", ""), []))
        # Переписка, записанная до того, как длина попала в сводку: её ставит запуск сервера.
        await db._db.support_messages.update_one({"conv_key": НК}, {"$unset": {"last_voice_ms": ""}})
        было = (await строка()).get("last_duration_ms")
        eq("переписке, записанной раньше, длину голосового ставит запуск сервера — один раз",
           (было, await sc.voice_len_backfill(), (await строка()).get("last_duration_ms"), await sc.voice_len_backfill()),
           (0, 1, 4000, 0))
        s, b = await пост("ник", "/api/support/send", {"text": "И ещё лёд", "client_msg_id": "s18"})
        ответы_клиенту.append(b)
        р = await строка()
        eq("следом пришёл текст — длины голосового в строке уже нет",
           (р.get("last_type"), р.get("last_text"), р.get("last_duration_ms")), ("text", "И ещё лёд", 0))

        служебное = {"stt", "stt_due", "stt_tries", "last_voice_ms"}
        s, t = await гет("оператор", "/api/operator/support/open", key=НК, **{"as": "Олеся"})
        eq("служебные поля расшифровки не уходят ни клиенту, ни оператору",
           (sorted(ключи(ответы_клиенту[начало:]) & (ЛИШНЕЕ | служебное)), sorted(ключи(t) & служебное)), ([], []))

        # Запуск сервера: фон расшифровки стартует вместе с остальным фоном поддержки, сам
        # разбирает очередь и одной строкой говорит в журнал, идёт ли расшифровка.
        async def ждём_очередь(сек):
            for _ in range(int(сек * 100)):
                await asyncio.sleep(0.01)
                if not await очередь():
                    return

        ДВИЖОК.update(есть=True, ответы=["Жду у подъезда", "Записано до запуска"], читал=0, слушал=0)
        г15 = await шлёт("s15")
        ловец, уровень, пауза = _Журнал(), sr.log.level, sr.STT_START_DELAY
        sr.log.addHandler(ловец); sr.log.setLevel(logging.INFO); logging.disable(logging.NOTSET)
        sr.STT_START_DELAY = 0
        сервер = {}
        try:
            await sr._support_bg_start(сервер)
            await ждём_очередь(4)
            фон = сервер.get("support_stt")
            eq("сервер запустился — фон расшифровки идёт сам: без ручного прохода расшифрованы и запись из очереди, "
               "и та, что была принята, пока движка не было",
               (bool(фон) and not фон.done(), sorted([вид(await клиенту(г15))[:2], вид(await клиенту(г17))[:2]]), await очередь()),
               (True, [("ready", "Жду у подъезда"), ("ready", "Записано до запуска")], []))
            eq("при запуске в журнале одна строка: расшифровка включена",
               [x for x in ловец.строки if "расшифровка голосовых" in x], ["[support] расшифровка голосовых: включена"])
            ДВИЖОК["ответы"] = ["Ещё вопрос"]
            г16 = await шлёт("s16")
            await ждём_очередь(3)
            eq("новое голосовое фон берёт сразу, не дожидаясь своей минуты", вид(await клиенту(г16))[:2], ("ready", "Ещё вопрос"))
            await sr._support_bg_stop(сервер)
            await asyncio.sleep(0.05)
            eq("остановка сервера снимает фон расшифровки", bool(фон) and (фон.cancelled() or фон.done()), True)
        finally:
            for задача in сервер.values():
                задача.cancel()
            await asyncio.sleep(0)
            ловец.строки.clear()
            ДВИЖОК["есть"] = False
            try:
                один = asyncio.ensure_future(sr._stt_loop())
                await asyncio.sleep(0.05)
                один.cancel()
                await asyncio.sleep(0)
                eq("движка нет — при запуске в журнале сказано, что расшифровка выключена",
                   [x for x in ловец.строки if "расшифровка голосовых" in x],
                   ["[support] расшифровка голосовых: выключена — движка на машине нет"])
            finally:
                logging.disable(logging.CRITICAL); sr.log.removeHandler(ловец); sr.log.setLevel(уровень)
                sr.STT_START_DELAY = пауза
    finally:
        support_voice.available, support_voice.accept = настоящие
        ДВИЖОК["есть"] = False


async def копия_mid(m):
    """Номер копии ответа в телеграме клиента — как его запомнил сервер."""
    for d in await db._db.support_messages.find({}).to_list(None):
        for x in d.get("messages") or []:
            if x.get("id") == (m or {}).get("id"):
                return (x.get("tg") or {}).get("mid")
    return None


def без_ключей(x):
    """Ответ без ключей переписок: в ключе номер клиента есть по построению,
    страница его не показывает."""
    if isinstance(x, dict):
        return {k: без_ключей(v) for k, v in x.items() if k not in ("key", "conv_key")}
    if isinstance(x, list):
        return [без_ключей(v) for v in x]
    return x


def сбщ(b):
    return (b or {}).get("message") or {}


def _надписи(kb):
    """Что человек видит на кнопках и куда они ведут."""
    out = []
    for row in (kb or {}).get("inline_keyboard") or []:
        for b in row:
            out += [str(b.get("text") or ""), str(b.get("url") or "")]
    return out


async def статус(путь, **q):
    """Запрос вовсе без подписи."""
    async with КЛ[0].get(путь, params={k: str(v) for k, v in q.items()}) as r:
        return r.status


# ── М. Порчи ─────────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    """Функция модуля с испорченной строкой."""
    src = inspect.getsource(getattr(mod, имя))
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)


ПОРЧИ = (
    ("повтор отправки плодит сообщения", sc, "append", "if m.get(\"client_msg_id\") == cmid and m.get(\"author\") == author:", "if False:"),
    ("ответ на часть вопросов снимает ожидание целиком", sc, "append", "if thr >= int(st.get(\"last_inbound_seq\") or 0):", "if True:"),
    ("клиенту уходит имя оператора", sc, "client_message", "out = _base_public(m)", "out = _base_public(m); out['by'] = m.get('by', '')"),
    ("клиент видит убранное им сообщение", sc, "client_sees", "m.get(\"client_hidden_at\") is None", "True"),
    ("клиент видит служебные строки", sc, "is_public", "and not _is_service(m)", ""),
    ("правка без проверки версии", sc, "edit", "if want != m[\"version\"]:", "if False:"),
    ("править можно чужое", sc, "edit", "if m.get(\"author\") != principal:", "if False:"),
    ("правка не оставляет прежней версии", sc, "edit", "\"$push\": {\"hist\": {\"mid\": m[\"id\"], \"v\": m[\"version\"], \"text\": before,", "\"$push\": {\"hist_off\": {\"mid\": m[\"id\"], \"v\": m[\"version\"], \"text\": before,"),
    ("убрать можно ответ поддержки", sc, "hide", "if m is None or m.get(\"role\") != \"user\" or not is_public(m) or m.get(\"author\") != principal:", "if m is None:"),
    ("«Решено» при ждущем вопросе", sc, "can_resolve", "if st.get(\"waiting_since\"):", "if False:"),
    ("«Решено» при живой просьбе о звонке", sc, "can_resolve", "if (st.get(\"callback\") or {}).get(\"state\") == \"requested\":", "if False:"),
    ("«Решено» при недоставленном ответе", sc, "can_resolve", "if st.get(\"tg_issue\"):", "if False:"),
    ("взять можно и чужое", sc, "action", "if cur.get(\"id\") and str(cur[\"id\"]) != me[\"id\"]:", "if False:"),
    ("«Не помогло» оставляет обращение решённым", sc, "feedback", "if not helped:", "if False:"),
    ("отметка «прочитано» двигается назад", sc, "mark_read", "{\"$max\": {f\"read.{who}\": seq}}", "{\"$set\": {f\"read.{who}\": seq}}"),
    ("чужую переписку можно открыть", sr, "_client_key", "if key != str(uid) and not key.startswith(f\"{uid}_\"):", "if False:"),
    ("по чужому заказу можно написать", sr, "_client_key", "if not o or str(o.get(\"customer_id\")) != str(uid):", "if not o:"),
    ("чужое вложение открывается", sr, "_client_may", "return sc.client_sees(m)", "return True\n    return True"),
    ("длинное сообщение клиента принимается", sr, "c_send", "if len(text) > sc.CLIENT_TEXT_MAX:", "if False:"),
    ("тип фото — по названию, а не по байтам", sr, "_save_photo", "ext = API._sniff_image_ext(data)", "ext = API._sniff_image_ext(data) or '.jpg'"),
    ("ответ в бот уходит в основной", stg, "compose", "token = support_token() if channel == CHANNEL_SUPPORT else main_token()", "token = main_token()"),
    ("в копии ответа — имя оператора", stg, "compose", "return token, (\"💬 \" + body).strip(), None, True, channel", "return token, (\"💬 \" + str(m.get('by')) + ': ' + body).strip(), None, True, channel"),
    ("сбой отправки в бот не помечается", stg, "deliver", "await sc.set_delivery(key, m[\"id\"], tg, issue=must and not ok)", "await sc.set_delivery(key, m[\"id\"], tg, issue=False)"),
    ("в шапке обращения — номер телеграма", stg, "head", "line = f\"👤 {name}\"", "line = f\"👤 {name} ID: {uid}\""),
    ("кнопка «Открыть переписку» несёт номер клиента", stg, "compose", "\"url\": f\"https://t.me/{name}?startapp=sup_{link}\"", "\"url\": f\"https://t.me/{name}?startapp=sup_{key}\""),
    ("«клиент ждёт» — на каждом проходе", sr, "_noreply_tick", "if not r.modified_count:", "if False:"),
    ("давнее ожидание будим", sr, "_noreply_tick", "\"$gt\": now - 6 * 3600 * 1000, ", ""),
    ("ответ на копию по заказу уходит в общий вопрос", support_inbox, "capture", "k, quote = await _replied_to(uid, channel, reply_tg_mid)", "k, quote = \"\", \"\""),
    ("«получили» на каждое письмо", support_inbox, "capture", "first = res.state.get(\"waiting_start_seq\") == res.msg.get(\"seq\")", "first = True"),
    ("правка в телеграме рождает новое сообщение", support_inbox, "edited", "if m.get(\"role\") != \"user\" or t.get(\"bot\") != channel or t.get(\"mid\") != int(tg_mid):", "if m.get(\"role\") != \"user\":"),
    ("в списке STAR — не тот, кто ведёт", sr, "_star_states", "names[aid] = str(a.get(\"name\") or \"\")", "names[aid] = \"Савва\""),
    ("в списке STAR ждут с другого времени, чем в очереди", sr, "_star_states", "row.update(waiting_since=datetime.fromtimestamp(ms / 1000, timezone.utc),", "row.update(waiting_since=datetime.fromtimestamp(ms / 1000 - 90, timezone.utc),"),
    ("в списке STAR признака «проверен» нет", sr, "ow_threads_old", "\"verified\": r[\"client\"][\"verified\"], ", ""),
    ("в списке STAR «заблокирован» — всегда «нет»", sr, "ow_threads_old", "\"banned\": r[\"client\"][\"banned\"],", "\"banned\": False,"),
    ("в списке STAR вместо «проверен» — «заблокирован»", sr, "ow_threads_old",
     "\"verified\": r[\"client\"][\"verified\"],", "\"verified\": r[\"client\"][\"banned\"],"),
    ("признаки для списка STAR читаются запросом на каждого клиента, а не одной пачкой", sr, "ow_threads_old",
     "\"verified\": r[\"client\"][\"verified\"],",
     "\"verified\": bool(((await sc.users_brief([sc.parts(r[\"key\"])[0]])).get(sc.parts(r[\"key\"])[0]) or {}).get(\"verified\")),"),
    ("прежняя переписка STAR не несёт признаков клиента", sr, "ow_thread_old",
     "\"username\": b[\"username\"],\n                          \"verified\": b[\"verified\"], \"banned\": b[\"banned\"]},",
     "\"username\": b[\"username\"]},"),
    ("бан, записанный настоящим полем, сотруднику не виден", sr, "_brief",
     "\"banned\": bool(u.get(\"banned\") or u.get(\"is_banned\")),", "\"banned\": bool(u.get(\"banned\")),"),
    ("бан, записанный прежним полем, сотруднику не виден", sr, "_brief",
     "\"banned\": bool(u.get(\"banned\") or u.get(\"is_banned\")),", "\"banned\": bool(u.get(\"is_banned\")),"),
    ("заявка на проверке принята за проверку", sr, "_brief",
     "\"verified\": bool(u.get(\"verified\")),", "\"verified\": bool(u.get(\"verified\") or u.get(\"verify_requested\")),"),
    ("отклонённая заявка принята за бан", sr, "_brief",
     "\"banned\": bool(u.get(\"banned\") or u.get(\"is_banned\")),",
     "\"banned\": bool(u.get(\"banned\") or u.get(\"is_banned\") or u.get(\"verify_declined\")),"),
    ("признаки клиента уходят самому клиенту", sr, "c_threads",
     "\"features\": _features(phone=bool(u.get(\"phone_verified\")))})",
     "\"features\": _features(phone=bool(u.get(\"phone_verified\"))), \"client\": _brief(u)})"),
    ("в строке списка STAR — телефон", sr, "ow_threads_old", "\"last_text\": r[\"last_text\"][:80]} for r in rows]", "\"last_text\": r[\"last_text\"][:80], \"phone\": r[\"client\"][\"phone\"]} for r in rows]"),
    ("владелец, открыв чат, отмечает его прочитанным", sr, "ow_open", "    return _j(await _thread_out(await _owner_key(request), request.query, me=None, must_exist=True))", "    key = await _owner_key(request)\n    await sc.mark_read(key, \"ops.star\", 99)\n    return _j(await _thread_out(key, request.query, me=None, must_exist=True))"),
    ("владельцу вместо «чат не найден» — пустая переписка", sr, "ow_open", "must_exist=True", "must_exist=False"),
    ("номер аккаунта клиента — в каждой строке очереди", sr, "_rows", "\"client\": _brief(users.get(uid)),", "\"client\": {**_brief(users.get(uid)), \"id\": uid},"),
    ("очередь не слушает, сколько строк просили", sr, "op_queue", "limit=_int(request.query.get(\"limit\"), 60))", "limit=60)"),
    ("прежняя переписка клиента — вся «новая»", sr, "c_thread", "int(seen if seen is not None else (msgs[-1][\"seq\"] if msgs else 0))", "int(seen or 0)"),
    ("строка очереди не знает, чей последний ответ", sr, "_rows", "and st.get(\"last_author\") == sc.staff_principal(sid),", "and False,"),
    ("голосовое с движком не встаёт в очередь расшифровки", sc, "append", "if new[\"type\"] == \"voice\" and new.get(\"transcript_status\") == \"pending\":", "if False:"),
    ("расшифровка не поднимает версию сообщения", sc, "stt_publish", "f\"messages.{i}.version\": m[\"version\"] + 1, \"change_cursor\": cc}", "f\"messages.{i}.version\": m[\"version\"], \"change_cursor\": cc}"),
    ("расшифровка не оставляет события открытым страницам", sc, "stt_publish", "{\"type\": \"transcript_updated\", \"message_id\": m[\"id\"],", "{\"type\": \"transcript_off\", \"message_id\": m[\"id\"],"),
    ("опоздавший итог затирает готовый текст", sc, "stt_publish", " or m.get(\"transcript_status\") != \"pending\"", ""),
    ("итог по другой записи пристаёт к сообщению", sc, "stt_publish", "\n                or attachment_of(m) != str(aid)", ""),
    ("сбой движка повторяется без конца", sc, "stt_publish", "if retry_ms and int(m.get(\"stt_tries\") or 0) < STT_TRIES:", "if retry_ms:"),
    ("тишина записывается готовым пустым текстом", sc, "stt_publish", "status = \"ready\" if body and not retry_ms else \"failed\"", "status = \"ready\""),
    ("расшифрованное остаётся в очереди", sc, "stt_publish", "\"$pull\": {\"stt\": m[\"id\"]}", "\"$pull\": {\"stt_off\": m[\"id\"]}"),
    ("расшифровка помечает голосовое изменённым", sc, "stt_publish", "f\"messages.{i}.version\": m[\"version\"] + 1, \"change_cursor\": cc}", "f\"messages.{i}.version\": m[\"version\"] + 1, \"change_cursor\": cc,\n                f\"messages.{i}.edited_at\": now_iso()}"),
    ("расшифровка поднимает переписку в очереди", sc, "stt_publish", "f\"messages.{i}.version\": m[\"version\"] + 1, \"change_cursor\": cc}", "f\"messages.{i}.version\": m[\"version\"] + 1, \"change_cursor\": cc, \"last_ms\": t}"),
    ("длинная расшифровка не обрезается", sc, "stt_publish", "[:STT_TEXT_MAX]", ""),
    ("взятую запись берёт и второй", sc, "stt_claim", "f\"messages.{i}.stt_due\": t + STT_LEASE_MS,", "f\"messages.{i}.stt_due\": t,"),
    ("запись берут раньше срока", sc, "stt_claim", "if int(m.get(\"stt_due\") or 0) > t:", "if False:"),
    ("попытки расшифровки не считаются", sc, "stt_claim", "tries = int(m.get(\"stt_tries\") or 0) + 1", "tries = 1"),
    ("в очередь встают и давние голосовые", sc, "stt_requeue", "\n                        and ms_of(m[\"ts\"]) >= since_ms", ""),
    ("очередь расшифровки — с конца", sc, "stt_queue", "rows.sort()", "rows.sort(reverse=True)"),
    ("у голосового с расшифровкой — «история правок»", sc, "staff_message", "out[\"can_view_history\"] = m[\"version\"] > 1 and m[\"type\"] != \"voice\"", "out[\"can_view_history\"] = m[\"version\"] > 1"),
    ("страница не узнаёт, что расшифровка включена", sr, "_features", "\"transcript\": support_stt.available()", "\"transcript\": False"),
    ("голосовое с движком принимается без ожидания текста", sr, "c_send_voice", "stt = \"pending\" if support_stt.available() else \"off\"", "stt = \"off\""),
    ("голосовое без движка вечно ждёт текста", sr, "c_send_voice", "stt = \"pending\" if support_stt.available() else \"off\"", "stt = \"pending\""),
    ("сбой движка — сразу «не удалось», без повторов", sr, "_stt_once", "retry = STT_RETRY_MS[min(int(job[\"stt_tries\"]), len(STT_RETRY_MS)) - 1]", "retry = 0"),
    ("нечитаемую запись пробуют снова", sr, "_stt_once", "except support_stt.Busy:", "except Exception:"),
    ("текст записи попадает в журнал", sr, "_stt_once", "с записи за {time.monotonic() - began:.1f} с\")", "с записи за {time.monotonic() - began:.1f} с: {text}\")"),
    ("подпись из ролика принимается за слова клиента", support_stt, "clean", "if any(g in low for g in _GHOST_PARTS):", "if False:"),
    ("«Продолжение следует» принимается за слова клиента", support_stt, "clean", "if re.sub(r\"[\\W_]+\", \" \", low).strip() in _GHOST_WHOLE:", "if False:"),
    ("обрывок записи уходит в движок", support_stt, "transcribe", "if len(pcm) < 16000 * 2 * 3 // 10:", "if False:"),
    ("движка нет, а запись читают", support_stt, "transcribe", "if not available():", "if False:"),
    ("память на разбор голосового — без предела", support_voice, "bounded", "\"-max_alloc\", \"8000000\", ", ""),
    ("дорожек в голосовом — сколько угодно", support_voice, "bounded", "\"-max_streams\", \"1\", ", ""),
    ("формат голосового читается без предела", support_voice, "probe", "*bounded(\"ffprobe\")", "\"ffprobe\", \"-v\", \"error\""),
    ("звук голосового при приёме читается без предела", support_voice, "probe", "*bounded(\"ffmpeg\")", "\"ffmpeg\", \"-v\", \"error\""),
    ("перед расшифровкой запись читается без предела", support_stt, "_pcm", "*support_voice.bounded(\"ffmpeg\")", "\"ffmpeg\", \"-v\", \"error\""),
    ("на сервере разбор идёт без потолка ядра", support_voice, "bounded", "if shutil.which(\"prlimit\") else []", "if False else []"),
    ("потолок ядра занимают стеки потоков", support_voice, "bounded", ", \"--stack=1000000\"", ""),
    ("предел теснее обычной записи", support_voice, "bounded", "\"8000000\"", "\"300000\""),
    ("движок на сервере запускается с сетью", support_stt, "_cage", "return [\"unshare\", \"--net\", \"--\", \"setpriv\",", "return [\"setpriv\","),
    ("движок на сервере запускается от root", support_stt, "_cage", "f\"--reuid={who.pw_uid}\", ", ""),
    ("не root на Linux считается запертым", support_stt, "_cage", "if os.geteuid() != 0 or not (", "if not ("),
    ("запереть нечем — движок запускается без запора", support_stt, "_engine", "if cage is None:\n        raise Busy(\"cage\")", "if cage is None:\n        cage = []"),
    ("движку видно окружение сервера", support_stt, "_engine", "timeout=TIMEOUT, env=env)", "timeout=TIMEOUT, env=None)"),
    ("телеметрия библиотеки движка не выключена", support_stt, "_engine", "\"ORT_DISABLE_TELEMETRY\": \"1\", ", ""),
    ("при нехватке памяти движок — не первый под нож", support_stt, "_engine", "cmd = [\"choom\", \"-n\", \"1000\", \"--\", *cmd]", "pass"),
    ("движок не уступает сайту процессор", support_stt, "_engine", "cmd = [\"nice\", \"-n\", \"10\", *cmd]", "pass"),
    ("в сводку переписки длина голосового не попадает", sc, "_summary",
     "int(last.get(\"duration_ms\") or 0) if last and last.get(\"type\") == \"voice\" else 0", "0"),
    ("длина голосового остаётся в сводке и после текста", sc, "_summary",
     "int(last.get(\"duration_ms\") or 0) if last and last.get(\"type\") == \"voice\" else 0",
     "int((last or {}).get(\"duration_ms\") or 4000)"),
    ("строка очереди не отдаёт длину голосового", sr, "_rows", "\"last_duration_ms\": int(st.get(\"last_voice_ms\") or 0),", ""),
    ("запуск сервера не ставит длину прежним перепискам", sc, "voice_len_backfill", "{\"$set\": {\"last_voice_ms\": ms}}", "{\"$set\": {\"last_voice_at\": ms}}"),
    ("запуск сервера не берёт записи, принятые без движка", sr, "_stt_loop",
     "n = await sc.stt_requeue(sc.now_ms() - STT_REQUEUE_DAYS * 86400 * 1000)", "n = 0"),
    ("фон расшифровки не стартует вместе с сервером", sr, "_support_bg_start", "app[\"support_stt\"] = asyncio.create_task(_stt_loop())", "pass"),
    ("остановка сервера не снимает фон расшифровки", sr, "_support_bg_stop", "for name in (\"support_bg\", \"support_stt\"):", "for name in (\"support_bg\",):"),
    ("новое голосовое не будит фон расшифровки", sr, "c_send_voice", "        _stt_kick()\n", ""),
    ("в журнале расшифровка названа включённой и без движка", sr, "_stt_loop", "(\"включена\" if on else \"выключена — движка на машине нет\")", "\"включена\""),
    ("сторож верификации пишет ответом поддержки", verify_nag, "_tell_operators", "\"role\": \"system\", \"type\": \"event\", \"service\": True, \"event\": \"verify_nag\",", "\"role\": \"operator\", \"type\": \"text\","),
)


async def _тихо(f):
    """Прогон без печати: (провалов пунктами, упал ли)."""
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def одна_порча(i):
    имя, mod, функция, a, b = ПОРЧИ[i]
    _подмена(mod, функция, a, b)
    print("ПОРЧА " + json.dumps(await _тихо(сервер), ensure_ascii=False))


def в_процессе(i):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--порча", str(i)], capture_output=True, text=True,
                       timeout=300, cwd=ROOT)
    for l in r.stdout.splitlines():
        if l.startswith("ПОРЧА "):
            return json.loads(l[6:])
    return 0, (r.stdout + r.stderr)[-300:] or "пусто"


async def main():
    if "--порча" in sys.argv:
        await одна_порча(int(sys.argv[sys.argv.index("--порча") + 1]))
        return 0
    await сервер()
    if FAIL or "--без-порч" in sys.argv:
        print("── М. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " ──"))
    else:
        раздел("── М. Порчи ─────────────────────────────────────────────────────────────")
        with ThreadPoolExecutor(6) as ex:
            итоги = list(ex.map(в_процессе, range(len(ПОРЧИ))))
        for (имя, *_), (поймано, упал) in zip(ПОРЧИ, итоги):
            eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
