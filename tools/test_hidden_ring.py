# -*- coding: utf-8 -*-
"""Скрытый режим и бот: пока на экране игра, про звонок он не пишет ничего (31 дек 2026).

Что было. Под шторой связи звонков нет, и сервер считал приложение закрытым: слал в телеграм «Входящий звонок · имя»
каждые пять секунд, а потом оставлял «Пропущенный звонок · имя» — поверх игры и в чате.

Сервер здесь настоящий: звонок, штора всех трёх приложений, отправка и удаление. Подставные — ответы телеграма, сокеты
людей, база в памяти и часы: ждать нечего — время сразу перескакивает к ближайшему сроку, поэтому полторы минуты звонка
проходят мгновенно, а секунды в пунктах точные. Люди выдуманы, наружу не уходит ничего.

  А. Без шторы — как раньше: карточка каждые пять секунд, взял или не взял — все стёрты, не взял — след пропущенного.
  Б. Спрятан: от бота ни слова. Звонящий видит ровно то же и в те же секунды, пропущенный лежит в журнале.
  В. Спрятался, пока бот звонит: посланное стёрто за секунду, нового нет, следа нет.
  Г. На стыке: карточка и след, застигнутые в пути; прощание страницы раньше запроса о шторе; вышел посреди звонка;
     база не ответила; телеграм не стирает; айфон не отозвался.
  Д. Сама штора: старший записан раньше, чем чистится чат; быстрый выход оператора не оставляет его спрятанным, а
     повторный — ничего не делает.
     Страница говорит о шторе, пока ей не ответят, и одно нажатие приходит не раз — в том числе всё разом, когда
     вернулась сеть. Сделано оно один раз: чат, прикрытие, тревога. Кого с тех пор вернули или кто вышел сам, того
     запоздалый запрос не прячет, а новое нажатие — прячет. Водитель сам не выходит: его «вышел» — просьба, и снимает
     режим оператор или старший (tools/test_tetris_req.py).
  Е. Чуткость: порчи всего перечисленного. Поймана — только провалом пункта, а не тем, что прогон упал.

Чаты сотрудников спрашивают о шторе той же проверкой — tools/test_team_api.py, часть Л.

    python3 tools/test_hidden_ring.py [--без-порч]
"""
import asyncio, json, logging, os, signal, subprocess, sys, tempfile, types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, КОРЕНЬ)
if os.environ.get("RING_TEST_BROKEN"):                             # испорченный файл — раньше настоящего
    sys.path.insert(0, os.environ["RING_TEST_BROKEN"])
import dotenv, dotenv.main                                         # noqa: E402
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False       # имена и ключи из .env тесту не нужны
for _k in ("AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "AMBAR_TEST_IDS", "AMBAR_TEST_OPERATOR_IDS", "PROMO_BOT_TOKEN",
           "AMBAR_GEO_BOT_TOKEN", "AMBAR_TEST_DRIVER_IDS", "CALL_KEY_ALIASES"):
    os.environ[_k] = ""
Т_ВОД, Т_ОПЕР, Т_STAR = "333:drv", "444:op", "555:own"
os.environ.update(MONGO_URI="", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test", DRIVER_BOT_TOKEN=Т_ВОД,
                  OPERATOR_BOT_TOKEN=Т_ОПЕР, AMBAR_OWNER_BOT_TOKEN=Т_STAR, AMBAR_OWNER_IDS="700001",
                  AMBAR_MANAGER_IDS="700002", AMBAR_STAR_NAMES="700001:AMBAR,700002:Старший",
                  OPERATOR_IDS="700501,700502,700601", AMBAR_OPERATOR_IDS="700501:Олеся,700502:Жанна",
                  AMBAR_DRIVER_IDS="Артём:700801,Денис:700805", DRIVER_WEBAPP_URL="https://x.test/driver",
                  OPERATOR_WEBAPP_URL="https://x.test/operator", OWNER_WEBAPP_URL="https://x.test/owner")
logging.disable(logging.CRITICAL)
import aiohttp                                                     # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import config_staff as staff                                       # noqa: E402
СОСТАВ = [{"district": "d1", "operator": "Олеся", "drivers": ["Артём"]},
          {"district": "d2", "operator": "Жанна", "drivers": ["Денис"]}]
staff.DISTRICT_STAFF[:] = СОСТАВ
staff.SENIOR_OPERATORS[:] = []
staff.DEVICES[:] = [{"id": "tablet", "name": "Планшет операторов", "telegram_id": 700601}]
staff.DEVICE_BY_TG.clear(); staff.DEVICE_BY_TG.update({700601: staff.DEVICES[0]})
import api_server, call_routes as cr, db, driver_routes, operator_routes, owner_routes, owner_sweep       # noqa: E402,F401

FAIL, ВСЕГО, ТИХО = [], [0], "--итог" in sys.argv
# кому звоним: ключ звонков, чат и бот, что знает о нём ручка его шторы
КТО = {"водитель": ("drv:Артём", 700801, Т_ВОД, {"name": "Артём", "district": "d1", "operator": "Олеся"}),
       "оператор": ("op:Олеся", 700501, Т_ОПЕР, {"id": 700501, "first_name": "О"}),
       "старший": ("star:700002", 700002, Т_STAR, 700002),
       "планшет": ("dev:tablet", 700601, Т_ОПЕР, {"id": 700601, "username": "stand_tablet"})}


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    if not ТИХО:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}"[:400] + ("" if ок else f" ≠ {ждём!r}"[:700]))
    if not ок:
        FAIL.append(имя)


# ── часы, телеграм, люди ───────────────────────────────────────────────
class Часы(asyncio.SelectorEventLoop):
    """Делать нечего — время сразу перескакивает к ближайшему сроку. Стоит на месте слишком долго — код крутится
    без передышки: падаем, а не висим."""
    сейчас, кругов = 1000.0, 0

    def time(self):
        return self.сейчас

    def _run_once(self):
        self.кругов += 1
        if not self._ready:
            сроки = [h._when for h in self._scheduled if not h._cancelled]
            if сроки and min(сроки) > self.сейчас:
                self.сейчас, self.кругов = min(сроки), 0
        if self.кругов > 20000:
            raise RuntimeError("время стоит, а код крутится")
        super()._run_once()


def секунда():
    return round(asyncio.get_running_loop().time() - 1000.0, 1)


ЧАТЫ, ЛЕНТА, СТОИТ, ОТКАЗ, _НОМЕР = {}, [], {}, {}, [5000]        # СТОИТ: метод → секунд на запрос; ОТКАЗ: метод → сколько раз
КНОПКИ = {}                                                        # номер сообщения → [(подпись, что пришлёт)]


def _кнопки(д):
    под = д.get("reply_markup") or {}                               # кто-то кладёт строкой, кто-то как есть
    ряды = (json.loads(под) if isinstance(под, str) else под).get("inline_keyboard") or []
    return [(b["text"], b.get("callback_data", "")) for ряд in ряды for b in ряд]


class Ответ:
    status = 200

    def __init__(self, д):
        self.д = д

    async def json(self, **_):
        return self.д

    def release(self):
        return None

    def close(self):
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None


async def _телеграм(self, method, url, **k):
    """Вместо сети: чаты в памяти. Функции отправки и удаления — настоящие. Дошёл запрос — сообщение уже в
    чате, даже если ответа никто не дождался: так и у телеграма."""
    assert str(url).startswith("https://api.telegram.org/bot"), url
    бот, дело = str(url).split("/bot", 1)[1].split("/", 1)
    д = k.get("json") if k.get("json") is not None else {f[0]["name"]: f[2] for f in k["data"]._fields}
    чат, ждать = int(д.get("chat_id") or 0), СТОИТ.get(дело, 0.0) / 2
    if ждать:
        await asyncio.shield(asyncio.sleep(ждать))
    if ОТКАЗ.get(дело):
        ОТКАЗ[дело] -= 1
        ЛЕНТА.append((секунда(), "отказ", бот, чат, дело))
        return Ответ({"ok": False, "error_code": 500, "description": "Internal"})
    письма, ответ = ЧАТЫ.setdefault((бот, чат), {}), {"ok": True, "result": True}
    if дело.startswith("send"):
        _НОМЕР[0] += 1
        письма[_НОМЕР[0]], КНОПКИ[_НОМЕР[0]] = str(д.get("text") or д.get("caption")), _кнопки(д)
        ЛЕНТА.append((секунда(), "послал", бот, чат, письма[_НОМЕР[0]]))
        ответ["result"] = {"message_id": _НОМЕР[0]}
    elif дело == "editMessageText":
        if int(д["message_id"]) in письма:
            письма[int(д["message_id"])], КНОПКИ[int(д["message_id"])] = str(д["text"]), _кнопки(д)
            ЛЕНТА.append((секунда(), "поправил", бот, чат, str(д["text"])))
    elif дело.startswith("delete"):
        for i in (д.get("message_ids") or [д.get("message_id")]):
            if письма.pop(int(i), None) is not None:
                ЛЕНТА.append((секунда(), "стёр", бот, чат, int(i)))
    if ждать:
        await asyncio.sleep(ждать)
    return Ответ(ответ)


class Сокет:
    def __init__(self):
        self.пришло = []

    async def send_json(self, m):
        self.пришло.append((секунда(), json.loads(json.dumps(m, ensure_ascii=False))))

    async def close(self, **_):
        return None


class НеСразу:
    """Журнал звонков отвечает не мгновенно, как настоящая база: оборвали ожидание — записи нет."""
    def __init__(self, полка):
        self._полка = полка

    def __getattr__(self, k):
        return getattr(self._полка, k)

    async def insert_one(self, d):
        await asyncio.sleep(0.01)
        return await self._полка.insert_one(d)


class База:
    def __init__(self, настоящая):
        self._б, self.calls = настоящая, НеСразу(настоящая.calls)

    def __getattr__(self, k):
        return getattr(self._б, k)

    def __getitem__(self, k):
        return self._б[k]


class Штора:
    """Запись о шторе — тоже не мгновенно: запросы, пришедшие разом, встречаются посреди дела."""
    def __init__(self, полка):
        self._полка = полка

    def __getattr__(self, k):
        if k == "find":
            return self._полка.find

        async def позже(*a, **kw):
            await asyncio.sleep(0.01)
            return await getattr(self._полка, k)(*a, **kw)
        return позже


class Запрос(dict):
    def __init__(self, on, press=None, **k):
        super().__init__(**k)
        self._тело = {"on": on} if press is None else {"on": on, "press": press}       # без номера — страница прежней версии
        self.headers, self.method, self.query = {}, "POST", {}

    async def json(self):
        return self._тело


def _без_входа(ручка):
    """Сама ручка, без проверки подписи: кто звонит, решают тесты входа."""
    while True:
        внутри = getattr(ручка, "__wrapped__", None) or next(
            (c.cell_contents for c in (ручка.__closure__ or ()) if asyncio.iscoroutinefunction(c.cell_contents)), None)
        if внутри is None:
            return ручка
        ручка = внутри


async def штора(кто, on, press=None):
    """Настоящая ручка скрытого режима того приложения, в котором человек сидит."""
    я = КТО[кто][3]
    if кто == "водитель":
        return await _без_входа(driver_routes.handle_panic)(Запрос(on, press, driver=я))
    if кто == "старший":
        return await _без_входа(owner_routes.handle_owner_panic)(Запрос(on, press, owner_id=я))
    return await _без_входа(operator_routes.handle_op_panic)(Запрос(on, press, op_user=я))


def человек(key, имя, вид, native=False):
    p = cr.Peer("s-" + key + str(len(cr._PEERS)), Сокет(), вид, key, имя)
    p.native = native
    cr._bind(p)
    return p


def звонящий():
    return человек("op:Жанна", "Жанна", "op")


def номер():
    """Номер идущего звонка; кончился — такого, какого нет."""
    return next(iter(cr._CALLS), "нет такого")


def о_звонке(кто, с=0.0):
    """Что бот писал этому человеку про звонок: секунды карточек и секунды следа."""
    _, чат, бот, _ = КТО[кто]
    мои = [x for x in ЛЕНТА if x[2:4] == (бот, чат) and x[0] >= с]
    return {"карточки": [x[0] for x in мои if x[1] == "послал" and x[4].startswith("Входящий звонок · Жанна\nОсталось ")],
            "след": [x[0] for x in мои if x[1] == "послал" and x[4] == "Пропущенный звонок · Жанна"]}


def в_чате(кто):
    _, чат, бот, _ = КТО[кто]
    return sorted(т.split("\n")[0] for т in ЧАТЫ.get((бот, чат), {}).values() if "звонок" in т)


def видит(p, шире=False):
    """Всё, что сервер прислал звонящему, с секундами. Номер звонка и время в журнале — свои у каждого."""
    вон = {"call", "ice", "roster", "at", "sid"}
    чисто = lambda x: {k: чисто(v) for k, v in x.items() if k not in вон} if isinstance(x, dict) else (       # noqa: E731
        [чисто(v) for v in x] if isinstance(x, list) else x)
    return [(с, чисто(m)) for с, m in p.ws.пришло if m["t"] != "roster" and (шире or m["t"] != "recent")]


async def журнал():
    return [(r["from"], r["to_kind"], r["outcome"]) async for r in db._db.calls.find({})]


async def сцена(дело):
    db._db = База(AsyncMongoMockClient()["ambar_ring"])
    for x in (ЧАТЫ, ЛЕНТА, СТОИТ, ОТКАЗ, cr._PEERS, cr._BY_KEY, cr._CALLS, cr._PENDING, cr._LAST_SEEN, cr._TRACES):
        x.clear()
    cr._NAMES_LOADED = True
    cr._ROSTER_AT = 1e18                                            # состав здесь свой, из базы его не перечитываем
    часы = asyncio.get_running_loop()
    cr.time = types.SimpleNamespace(time=часы.time)
    r = await дело()
    await asyncio.sleep(200)                                        # всё, что заведено, доиграло
    return r


def играть(дело):
    with asyncio.Runner(loop_factory=Часы) as r:
        return r.run(сцена(дело))


# ── сцены ──────────────────────────────────────────────────────────────
ПЯТЬ = [5.0 * i for i in range(18)]                                 # 0, 5 … 85: полторы минуты по пять секунд


async def до_срока(кто, спрятан=False):
    """Набрали и ждём, пока не выйдет срок."""
    if спрятан:
        await штора(кто, True)
    p = звонящий()
    await cr._start_call(p, КТО[кто][0], "")
    await asyncio.sleep(100)
    return {**о_звонке(кто), "в чате": в_чате(кто), "звонящий": видит(p), "журнал": await журнал(),
            "недавние у звонящего": [[x["outcome"] for x in m["recent"]] for _, m in видит(p, True) if m["t"] == "recent"]}


async def посреди(кто):
    p = звонящий()
    await cr._start_call(p, КТО[кто][0], "")
    await asyncio.sleep(12)
    было = len(в_чате(кто))
    await штора(кто, True)
    await asyncio.sleep(1)
    стало = len(в_чате(кто))
    await asyncio.sleep(87)
    return {"было": было, "через секунду": стало, **о_звонке(кто, 12.0), "в чате": в_чате(кто), "звонящий": видит(p),
            "журнал": await журнал()}


async def взял(спрятан=False):
    """Открыл приложение по кнопке бота и ответил."""
    p = звонящий()
    await cr._start_call(p, "drv:Артём", "")
    await asyncio.sleep(7)
    я = человек("drv:Артём", "Артём", "drv")
    await cr._accept(я, номер())
    await asyncio.sleep(20)
    return {**о_звонке("водитель"), "в чате": в_чате("водитель"), "звонящему": [m["t"] for _, m in видит(p)][:2]}


async def карточка_в_пути():
    """Звонящий передумал, пока первая карточка шла в телеграм: четыре секунды туда и обратно."""
    СТОИТ["sendMessage"] = 4.0
    p = звонящий()
    await cr._start_call(p, "drv:Артём", "")
    await asyncio.sleep(1)
    await cr._on_message(p, {"t": "bye", "call": номер()})
    await asyncio.sleep(30)
    return {**о_звонке("водитель"), "в чате": в_чате("водитель")}


async def прощание(со_шторой):
    """Открыл приложение по карточке бота, а потом — штора: страница прощается по открытому соединению, запрос о
    скрытом режиме приходит секундой позже."""
    p = звонящий()
    await cr._start_call(p, "drv:Артём", "")
    await asyncio.sleep(6)
    я = человек("drv:Артём", "Артём", "drv")
    await asyncio.sleep(2)
    await cr._on_message(я, {"t": "bye", "call": номер()})
    cr._unbind(я)
    await asyncio.sleep(1)
    if со_шторой:
        await штора("водитель", True)
    await asyncio.sleep(30)
    return {**о_звонке("водитель"), "в чате": в_чате("водитель"), "звонящему": [(с, m.get("why")) for с, m in видит(p)][1:]}


async def след_в_пути():
    """Штора опустилась, когда «Пропущенный звонок» уже отправлен, а ответа ещё нет."""
    p = звонящий()
    await cr._start_call(p, "op:Олеся", "")
    await asyncio.sleep(1)
    await cr._on_message(p, {"t": "bye", "call": номер()})
    СТОИТ["sendMessage"] = 4.0
    await asyncio.sleep(5)                                          # след ушёл на третьей секунде после отбоя
    await db.panic_set("op:Олеся", True, "", {"chat_id": 700501})   # чат уже вычищен, а сообщение ещё едет
    await asyncio.sleep(30)
    return {**о_звонке("оператор"), "в чате": в_чате("оператор")}


async def вышел(ответил):
    """Спрятан, ему звонят; на тридцать первой секунде вышел из режима."""
    await штора("старший", True)
    p = звонящий()
    await cr._start_call(p, "star:700002", "")
    await asyncio.sleep(30.5)
    await штора("старший", False)
    ждёт = cr._PENDING.get("star:700002", ("",))[0] == номер()
    if ответил:
        я = человек("star:700002", "Старший", "star")
        await cr._accept(я, номер())
    await asyncio.sleep(70)
    r = о_звонке("старший")
    return {"ждёт": ждёт, "первая": r["карточки"][:1], "сколько": len(r["карточки"]), "след": r["след"], "в чате": в_чате("старший"),
            "звонящему": [(m.get("t"), m.get("why")) for _, m in видит(p)][1:2]}


async def база_молчит():
    """Двадцать секунд база не отвечает на вопрос о шторе."""
    настоящая, часы = db.panic_get, asyncio.get_running_loop()

    async def сбой(who):
        if часы.time() < 1020.0:
            raise RuntimeError("база не ответила")
        return await настоящая(who)
    db.panic_get = сбой
    try:
        p = звонящий()
        await cr._start_call(p, "drv:Артём", "")
        await asyncio.sleep(100)
    finally:
        db.panic_get = настоящая
    r = о_звонке("водитель")
    return {"первая": r["карточки"][:1], "сколько": len(r["карточки"]), "след": r["след"], "звонящий": видит(p)}


async def база_через_раз():
    """Каждый второй вопрос о шторе остаётся без ответа — карточки от этого чаще не идут."""
    настоящая, счёт = db.panic_get, [0]

    async def сбой(who):
        счёт[0] += 1
        if счёт[0] % 2 == 0:
            raise RuntimeError("база не ответила")
        return await настоящая(who)
    db.panic_get = сбой
    try:
        await cr._start_call(звонящий(), "drv:Артём", "")
        await asyncio.sleep(100)
    finally:
        db.panic_get = настоящая
    т = о_звонке("водитель")["карточки"]
    return {"не чаще пяти секунд": all(b - a >= 5 for a, b in zip(т, т[1:])), "зовёт": len(т) >= 10}


async def не_стирает(раз):
    """Спрятался, а телеграм удалять не хочет: ни пачкой, ни по одному."""
    ОТКАЗ.update(deleteMessages=раз, deleteMessage=раз * 3)
    p = звонящий()
    await cr._start_call(p, "drv:Артём", "")
    await asyncio.sleep(12)
    await db.panic_set("Артём", True, "")
    await asyncio.sleep(38)
    середина = len(в_чате("водитель"))
    await asyncio.sleep(60)
    return {"просили": [x[0] for x in ЛЕНТА if x[1] == "отказ" and x[4] == "deleteMessages"], "на 50-й секунде": середина,
            "в чате": в_чате("водитель"), "след": о_звонке("водитель")["след"]}


async def айфон(спрятан):
    """Приложение на айфоне на связи, а звонок не подтвердило: через четыре секунды очередь бота."""
    if спрятан:
        await штора("старший", True)
    человек("star:700002", "Старший", "star", native=True)
    p = звонящий()
    await cr._start_call(p, "star:700002", "")
    await asyncio.sleep(110)
    r = о_звонке("старший")
    return {"первая": r["карточки"][:1], "след": r["след"], "звонящему": видит(p)[-1]}


async def _работа(кто, сколько=3):
    """В чате записанные рабочие сообщения, и телеграм стирает каждое по секунде."""
    _, чат, бот, _ = КТО[кто]
    СТОИТ.update(deleteMessage=1.0)
    for i in range(сколько):
        await api_server.tg_send(бот, чат, f"Работа {i}")


def _чат(кто):
    """Что в чате: рабочие сообщения — как есть, остальное там — прикрытие."""
    _, чат, бот, _ = КТО[кто]
    return [т if т.startswith("Работа") else "игра" for т in ЧАТЫ.get((бот, чат), {}).values()]


async def старший_прячется():
    await _работа("старший")
    дело = asyncio.ensure_future(штора("старший", True))
    await asyncio.sleep(0.4)
    сразу = (await cr.hidden("star:700002"), len(_чат("старший")))
    await дело
    await asyncio.sleep(5)
    чат, спрятан = _чат("старший"), await cr.hidden("star:700002")
    await штора("старший", False)
    await asyncio.sleep(5)
    return {"сразу": сразу, "в чате": чат, "спрятан": спрятан,
            "вышел": await cr.hidden("star:700002"), "после выхода": _чат("старший")}


async def старший_передумал():
    """Вышел, пока чат ещё чистится, и тут же пришло новое рабочее сообщение."""
    await _работа("старший")
    дело = asyncio.ensure_future(штора("старший", True))
    await asyncio.sleep(0.5)
    await штора("старший", False)
    await api_server.tg_send(Т_STAR, 700002, "Работа после выхода")
    await дело
    await asyncio.sleep(20)
    return {"спрятан": await cr.hidden("star:700002"), "в чате": _чат("старший"), "помним прикрытие": await db.get_cover_msg_id(700002)}


async def _с_ответом(дело):
    """Чем кончилась ручка: код ответа, а упала — 500, как скажет веб-сервер."""
    try:
        return (await дело).status
    except Exception:                                               # noqa: BLE001
        return 500


async def старший_без_базы():
    """Запись о шторе не вышла — страница не должна счесть, что сервер знает; повторила — всё сделано."""
    await _работа("старший")
    итог, настоящая = [], db.panic_set

    async def сбой(*_a, **_k):
        raise RuntimeError("база не ответила")
    for on in (True, False):
        db.panic_set = сбой
        try:
            ответ = await _с_ответом(штора("старший", on, "н1" if on else ""))
        finally:
            db.panic_set = настоящая
        снова = await _с_ответом(штора("старший", on, "н1" if on else ""))
        await asyncio.sleep(5)
        итог.append([ответ, снова, await cr.hidden("star:700002"), _чат("старший")])
    return итог


ТРЕВОГА = {"водитель": ("режим тетриса включён", "режим тетриса снят"), "оператор": ("скрытый режим включён", "скрытый режим снят")}


async def _дела(кто):
    """Спрятан ли, что в чате, сколько прикрытий туда клали, сколько раз владельцу сказали «спрятался» и «вышел»."""
    ключ, чат, бот, _ = КТО[кто]
    клали = sum(x[1] == "послал" and x[2:4] == (бот, чат) and not x[4].startswith("Работа") for x in ЛЕНТА)
    return [await cr.hidden(ключ), _чат(кто), клали] + [_заметки(с) for с in ТРЕВОГА.get(кто, ())]


async def повторы(кто):
    """Сеть вернулась, и три запроса об одном нажатии пришли разом; потом ещё два."""
    await _работа(кто)
    db._db.panic = Штора(db._db.panic)
    ответы = await asyncio.gather(*(_с_ответом(штора(кто, True, "н1")) for _ in range(3)))
    for пауза in (10, 60):
        await asyncio.sleep(пауза)
        ответы.append(await _с_ответом(штора(кто, True, "н1")))
    await asyncio.sleep(20)
    return [ответы, await _дела(кто)]


async def вернули(кто):
    """Человека вернули, а запрос о прежнем нажатии пришёл ещё раз; потом он спрятался снова."""
    await _работа(кто)
    await _с_ответом(штора(кто, True, "н1"))
    await asyncio.sleep(20)
    if кто == "водитель":
        await operator_routes.drv_panic("Артём", False, "Олеся")
    else:
        await штора(кто, False)
    await _с_ответом(штора(кто, True, "н1"))
    await asyncio.sleep(20)
    вернулся = await _дела(кто)
    await _с_ответом(штора(кто, True, "н2"))
    await asyncio.sleep(20)
    return [вернулся, await _дела(кто)]


async def опоздал(кто):
    """«Спрятался» застрял в сети, и первым пришёл выход."""
    await _работа(кто)
    await _с_ответом(штора(кто, False, "н1"))
    await _с_ответом(штора(кто, True, "н1"))
    await asyncio.sleep(20)
    return await _дела(кто)


async def без_номера(кто):
    """Страница прежней версии номера не шлёт: каждый её запрос — новый."""
    for _ in range(2):
        await штора(кто, True)
        await asyncio.sleep(20)
    return (await _дела(кто))[3]


def _заметки(слова):
    return sum(x[1] == "послал" and x[3] == 700001 and слова in x[4] for x in ЛЕНТА)


async def оператор_прячется(быстро, раз=1):
    """быстро — вышел, пока чат ещё чистится. раз — сколько раз страница сказала о выходе."""
    СТОИТ.update(deleteMessage=1.0, sendPhoto=1.0)
    for i in range(3):
        await api_server.tg_send(Т_ОПЕР, 700501, f"Заказ {i}")
    дело = asyncio.ensure_future(штора("оператор", True))
    await asyncio.sleep(0.5 if быстро else 20)
    прятался, прикрыт = await cr.hidden("op:Олеся"), len(ЧАТЫ[(Т_ОПЕР, 700501)])
    db._db.panic = Штора(db._db.panic)
    ответы = await asyncio.gather(*(_с_ответом(штора("оператор", False)) for _ in range(раз)))
    await дело
    await asyncio.sleep(20)
    return {"прятался": прятался, "прикрытие": прикрыт if not быстро else None, "спрятан": await cr.hidden("op:Олеся"),
            "в чате": len(ЧАТЫ[(Т_ОПЕР, 700501)]), "владельцу": [_заметки(с) for с in ТРЕВОГА["оператор"]],
            "ответы": ответы}


async def планшет():
    """Планшет прячется под своим аккаунтом, а звонят ему как устройству. Чужая штора его не прячет."""
    await штора("оператор", True)
    чужая = await cr.hidden("dev:tablet")
    await штора("планшет", True)
    своя = await cr.hidden("dev:tablet")
    await штора("планшет", False)
    return [чужая, своя, await cr.hidden("dev:tablet")]


def прогон():
    aiohttp.ClientSession._request = _телеграм
    signal.alarm(100)                                               # часы свои: зависнуть значит ждать вечно
    обычный = {к: играть(lambda к=к: до_срока(к)) for к in КТО}
    вид = [(0.0, {"t": "calling", "note": "приложение закрыто — звоним в телеграм"}), (90.0, {"t": "end", "why": "no_answer", "say": ""})]
    роль = {"водитель": "drv", "оператор": "op", "старший": "star", "планшет": "dev"}
    имена = {}
    for к, о in обычный.items():
        имена[к] = о["звонящий"][0][1].pop("to", None)
        eq(f"А {к}: карточка каждые пять секунд, потом стёрты, остался след",
           (о["карточки"], о["след"], о["в чате"]), (ПЯТЬ, [93.0], ["Пропущенный звонок · Жанна"]))
        eq(f"А {к}: звонящему — «звоним в телеграм», на девяностой секунде «не ответил»", о["звонящий"], вид)
        eq(f"А {к}: пропущенный в журнале, и список недавних звонящему обновлён",
           (о["журнал"], о["недавние у звонящего"]), ([("Жанна", роль[к], "no_answer")], [["no_answer"]]))
    eq("А взял по кнопке бота: карточки стёрты, следа нет", играть(взял),
       {"карточки": [0.0, 5.0], "след": [], "в чате": [], "звонящему": ["calling", "accepted"]})

    for к in КТО:
        о = играть(lambda к=к: до_срока(к, True))
        имя = о["звонящий"][0][1].pop("to", None)
        eq(f"Б {к} спрятан: от бота ни карточки, ни следа", (о["карточки"], о["след"], о["в чате"]), ([], [], []))
        eq(f"Б {к} спрятан: звонящий видит то же и в те же секунды", (имя, о["звонящий"], о["недавние у звонящего"]),
           (имена[к], обычный[к]["звонящий"], обычный[к]["недавние у звонящего"]))
        eq(f"Б {к} спрятан: пропущенный ждёт в журнале", о["журнал"], обычный[к]["журнал"])

    for к in КТО:
        о = играть(lambda к=к: посреди(к))
        о["звонящий"][0][1].pop("to", None)
        eq(f"В {к} спрятался на двенадцатой секунде: посланное стёрто, больше ни слова",
           {k: о[k] for k in ("было", "через секунду", "карточки", "след", "в чате")},
           {"было": 3, "через секунду": 0, "карточки": [], "след": [], "в чате": []})
        eq(f"В {к}: для звонящего ничего не изменилось, пропущенный в журнале", (о["звонящий"], о["журнал"]),
           (вид, [("Жанна", роль[к], "no_answer")]))

    eq("Г карточка, застигнутая отбоем в пути, стёрта, след остался", играть(карточка_в_пути),
       {"карточки": [2.0], "след": [9.0], "в чате": ["Пропущенный звонок · Жанна"]})
    eq("Г страница попрощалась раньше, чем сервер узнал о шторе: следа нет", играть(lambda: прощание(True)),
       {"карточки": [0.0, 5.0], "след": [], "в чате": [], "звонящему": [(8.0, "cancelled")]})
    eq("Г положил трубку без шторы: след как раньше", играть(lambda: прощание(False)),
       {"карточки": [0.0, 5.0], "след": [11.0], "в чате": ["Пропущенный звонок · Жанна"], "звонящему": [(8.0, "cancelled")]})
    eq("Г след, застигнутый шторой в пути, стёрт", играть(след_в_пути), {"карточки": [0.0], "след": [6.0], "в чате": []})
    eq("Г вышел посреди звонка: бот зовёт, как обычно", играть(lambda: вышел(False)),
       {"ждёт": True, "первая": [31.0], "сколько": 12, "след": [93.0], "в чате": ["Пропущенный звонок · Жанна"],
        "звонящему": [("end", "no_answer")]})
    eq("Г вышел и ответил в приложении: разговор есть, следа нет", играть(lambda: вышел(True)),
       {"ждёт": True, "первая": [], "сколько": 0, "след": [], "в чате": [], "звонящему": [("accepted", None)]})
    о = играть(база_молчит)
    о["звонящий"][0][1].pop("to", None)
    eq("Г база не ответила, спрятан ли: молчим, ответила — зовём", о,
       {"первая": [20.0], "сколько": 14, "след": [93.0], "звонящий": вид})
    eq("Г база отвечает через раз: карточки не чаще раза в пять секунд", играть(база_через_раз), {"не чаще пяти секунд": True, "зовёт": True})
    eq("Г телеграм не стирает: просим снова, но не чаще раза в пять секунд", играть(lambda: не_стирает(3)),
       {"просили": [12.0, 17.0, 22.0], "на 50-й секунде": 0, "в чате": [], "след": []})
    eq("Г айфон не отозвался: бот зовёт через четыре секунды", играть(lambda: айфон(False)),
       {"первая": [4.0], "след": [97.0], "звонящему": (94.0, {"t": "end", "why": "no_answer", "say": ""})})
    eq("Г айфон не отозвался, а человек спрятан: бот молчит", играть(lambda: айфон(True)),
       {"первая": [], "след": [], "звонящему": (94.0, {"t": "end", "why": "no_answer", "say": ""})})

    eq("Д старший: спрятан раньше, чем стёрто первое сообщение; вышел — не спрятан", играть(старший_прячется),
       {"сразу": (True, 3), "в чате": ["игра"], "спрятан": True, "вышел": False, "после выхода": []})
    eq("Д старший вышел, пока чат чистился: прикрытия нет, новое сообщение цело", играть(старший_передумал),
       {"спрятан": False, "в чате": ["Работа после выхода"], "помним прикрытие": None})
    eq("Д старший: запись не вышла — отвечаем ошибкой, а повтор делает всё", играть(старший_без_базы),
       [[500, 200, True, ["игра"]], [500, 200, False, []]])
    eq("Д оператор: спрятался и вышел", играть(lambda: оператор_прячется(False)),
       {"прятался": True, "прикрытие": 1, "спрятан": False, "в чате": 0, "владельцу": [1, 1], "ответы": [200]})
    eq("Д оператор вышел, пока чат чистился: не спрятан, прикрытия нет", играть(lambda: оператор_прячется(True)),
       {"прятался": True, "прикрытие": None, "спрятан": False, "в чате": 0, "владельцу": [1, 1], "ответы": [200]})
    eq("Д оператор сказал о выходе трижды разом: владельцу — один раз", играть(lambda: оператор_прячется(False, 3)),
       {"прятался": True, "прикрытие": 1, "спрятан": False, "в чате": 0, "владельцу": [1, 1], "ответы": [200] * 3})
    eq("Д планшет: чужая штора его не прячет, своя прячет, вышел — нет", играть(планшет), [False, True, False])
    for к, раз, снова in (("водитель", [1, 0], [2, 1]), ("оператор", [1, 0], [2, 1]), ("старший", [], [])):
        eq(f"Д {к}, одно нажатие пять раз, из них три разом: чат, прикрытие и тревога — по одному разу", играть(lambda к=к: повторы(к)),
           [[200] * 5, [True, ["игра"], 1] + раз])
        eq(f"Д {к} вернулся: прежнее нажатие его не прячет, новое — прячет", играть(lambda к=к: вернули(к)),
           [[False, [], 1] + [min(x, 1) for x in снова], [True, ["игра"], 2] + снова])
        eq(f"Д {к} вышел раньше, чем дошло «спрятался»: " + ("сам он не выходит — прячем" if к == "водитель" else "не прячем, чат не трогаем"),
           играть(lambda к=к: опоздал(к)), [True, ["игра"], 1] + раз if к == "водитель" else [False, ["Работа 0", "Работа 1", "Работа 2"], 0] + [0 for _ in раз])
    for к in ТРЕВОГА:
        eq(f"Д {к}, страница прежней версии, без номера: каждый запрос — новый", играть(lambda к=к: без_номера(к)), 2)
    signal.alarm(0)


# ── порчи ──────────────────────────────────────────────────────────────
З, Б, В, О, С = "call_routes.py", "db.py", "driver_routes.py", "operator_routes.py", "owner_routes.py"
ПРОВЕРКА = '''            if await hidden(key):
                await _ring_clear(token, tg_id, посланные)
                # Стереть не вышло — не спорим с телеграмом, повторяем реже.
                await asyncio.sleep(RING_STEP if посланные else HUSH_STEP)
                continue
'''
ЗАПИСЬ = '''    новое = await db.panic_set(f"star:{oid}", on, datetime.now(timezone.utc).isoformat(), {"kind": "star"},
                               str(body.get("press") or "")[:40])
'''
ВЫШЕЛ = '''        if not await db.panic_get(f"star:{oid}"):
            await _cover_drop(oid)           # вышел раньше, чем чат дочистился: прикрывать уже нечего
'''
СВЕРКА = '''    try:
        await db.panic.update_one(
            {"_id": driver, **({"press": {"$ne": press}} if press else {}), **({"on": {"$ne": True}} if fresh else {})},
'''
ОПЕР = '''    if not await db.panic_set(op_route.panic_key(name), on, now.isoformat(), мета,
                              str(body.get("press") or "")[:40]):
'''
ПОРЧИ = [
    ("бот звонит спрятавшемуся", З, "    try:\n        if kind == \"op\":\n            import op_route\n", "    return False\n    try:\n        if kind == \"op\":\n            import op_route\n"),
    ("звонок спрятавшемуся кончается сразу", З, ПРОВЕРКА, ПРОВЕРКА.replace("                continue\n", "                break\n")),
    ("спрятался — посланное остаётся", З, ПРОВЕРКА, ПРОВЕРКА.replace("                await _ring_clear(token, tg_id, посланные)\n", "")),
    ("стереть не вышло — просим без передышки", З, "RING_STEP if посланные else HUSH_STEP", "HUSH_STEP"),
    ("стереть не вышло — забыли", З, "    if await tg_delete_many(token, chat_id, ids) >= len(ids):\n        ids.clear()",
     "    await tg_delete_many(token, chat_id, ids)\n    ids.clear()"),
    ("штору замечаем только к следующей карточке", З, "await asyncio.sleep(min(HUSH_STEP, wait))", "await asyncio.sleep(wait)"),
    ("пауза между карточками пропала", З, "            следующая = time.time() + step\n", "            await asyncio.sleep(HUSH_STEP)\n"),
    ("след остаётся и спрятавшемуся", З, "    await asyncio.sleep(TRACE_WAIT)\n    if await hidden(key):\n", "    await asyncio.sleep(TRACE_WAIT)\n    if False:\n"),
    ("след не ждёт вестей о шторе", З, "    await asyncio.sleep(TRACE_WAIT)\n", ""),
    ("след, посланный на пороге шторы, остаётся", З, "    if await hidden(key):\n        await _tg_delete(token, tg_id, ((res", "    if False:\n        await _tg_delete(token, tg_id, ((res"),
    ("следа нет ни у кого", З, "        след = asyncio.ensure_future(_trace(call, token, tg_id))\n        _TRACES.add(след)\n        след.add_done_callback(_TRACES.discard)\n", ""),
    ("взял трубку, а след остался", З, "        if call.answered:\n            return\n        след", "        след"),
    ("карточку в пути бросаем", З, "await asyncio.shield(в_пути)", "await в_пути"),
    ("карточку в пути не дожидаемся", З, "        if в_пути:\n            await asyncio.wait([в_пути])\n", ""),
    ("кончился звонок — карточки остались", З, "            await asyncio.wait([в_пути])\n        await _ring_clear(token, tg_id, посланные)\n", "            await asyncio.wait([в_пути])\n"),
    ("не прочитали — звоним", З, "не прочитан: {e}\")\n        return True", "не прочитан: {e}\")\n        return False"),
    ("не прочитали — звонок падает", З, "    except Exception as e:\n        log.warning(f\"[call] скрытый режим", "    except KeyError as e:\n        log.warning(f\"[call] скрытый режим"),
    ("оператора ищем под именем водителя", З, "db.panic_get(op_route.panic_key(name))", "db.panic_get(name)"),
    ("старшего не проверяем", З, "db.panic_get(name if kind == \"drv\" else key)", "db.panic_get(name)"),
    ("водителя ищем по ключу звонков", З, "db.panic_get(name if kind == \"drv\" else key)", "db.panic_get(key)"),
    ("планшет не проверяем", З, "        if kind == \"dev\":\n", "        if kind == \"нет\":\n"),
    ("срок звонка отменяет сам себя: в журнале пусто", З, "    if call.ring_task and call.ring_task is not asyncio.current_task():\n", "    if call.ring_task:\n"),
    ("звонящему сказали, что человек спрятан", З, "note=\"приложение закрыто — звоним в телеграм\"", "note=\"скрытый режим\" if await hidden(to_key) else \"приложение закрыто — звоним в телеграм\""),
    ("звонящему сразу «недоступен»", З, "        if token and chat and url:\n            log.info(f\"[call] {caller.label}", "        if token and chat and url and not await hidden(to_key):\n            log.info(f\"[call] {caller.label}"),
    ("база: штора чата — и снятая тоже", Б, "find_one({\"on\": True, \"chat_id\": int(chat_id)})", "find_one({\"chat_id\": int(chat_id)})"),
    ("база: штора чата — чья угодно", Б, "find_one({\"on\": True, \"chat_id\": int(chat_id)})", "find_one({\"on\": True})"),
    ("база: прикрытие ложится и вышедшему", Б, "update_one({\"_id\": who, \"on\": True}, {\"$set\": {\"cover_msg\"", "update_one({\"_id\": who}, {\"$set\": {\"cover_msg\""),
    ("база: номер нажатия не сверяем", Б, "{\"press\": {\"$ne\": press}} if press else {}", "{}"),
    ("база: сверяем номер отдельно от записи", Б, СВЕРКА, "    if press and ((await db.panic.find_one({\"_id\": driver})) or {}).get(\"press\") == press:\n        return False\n"
     "    try:\n        await db.panic.update_one(\n            {\"_id\": driver, **({\"on\": {\"$ne\": True}} if fresh else {})},\n"),
    ("база: номер не записываем", Б, "**(meta or {}), **номер}", "**(meta or {})}"),
    ("база: повтор — сбой, а не «уже знаю»", Б, "    except DuplicateKeyError:      # запись есть", "    except KeyError:      # запись есть"),
    ("база: повтор — новость", Б, "или человек уже спрятан\n        return False", "или человек уже спрятан\n        return True"),
    ("база: выход номера не помнит", Б, "\"off_at\": at, **номер}", "\"off_at\": at}"),
    ("база: вышел раньше, чем спрятался, — не помним", Б, "upsert=bool(press) and not pid)", "upsert=False)"),
    ("база: любой выход — новость", Б, "    return bool((было or {}).get(\"on\"))".replace("    return", "        return", 1), "        return True"),
    ("старший не записан", С, ЗАПИСЬ, "    новое = True\n"),
    ("старший записан, а выход — нет", С, ЗАПИСЬ, "    новое = not on or " + ЗАПИСЬ.split(" = ", 1)[1]),
    ("старший: номер не читаем", С, ЗАПИСЬ, ЗАПИСЬ.replace("str(body.get(\"press\") or \"\")[:40]", "\"\"")),
    ("старший: повтор — всё заново", С, "    if on and not новое:                     # повтор", "    if False:                     # повтор"),
    ("старший: запись не вышла, а ответили «готово»", С, ЗАПИСЬ, "    try:\n    " + ЗАПИСЬ.replace("\n  ", "\n      ") + "    except Exception:\n        новое = True\n"),
    ("старший: прикрытие вышедшего остаётся", С, ВЫШЕЛ, ""),
    ("старший: вышедшему стираем новое", С, ВЫШЕЛ + "        cover = await db.get_cover_msg_id(int(oid))\n", "        cover = await db.get_cover_msg_id(int(oid))\n" + ВЫШЕЛ),
    ("старший записан после чистки", С, "        n = await owner_sweep.wipe_chat(int(oid))\n        log.warning(f\"[owner] штора",
     "        await db.panic_set(f\"star:{oid}\", False, '')\n        n = await owner_sweep.wipe_chat(int(oid))\n        await db.panic_set(f\"star:{oid}\", True, '')\n        log.warning(f\"[owner] штора"),
    ("оператор: прикрытие снова прячет вышедшего", О, "if mid and not await db.panic_cover(op_route.panic_key(name), mid):",
     "if mid and await db.panic_set(op_route.panic_key(name), True, now.isoformat(), {**мета, \"cover_msg\": mid}):"),
    ("оператор: прикрытие вышедшего остаётся", О, "                await tg_delete(OPERATOR_BOT_TOKEN, chat, mid)\n", "                pass\n"),
    ("оператор: номер прикрытия не запомнили", О, "not await db.panic_cover(op_route.panic_key(name), mid)", "not await db.panic_get(op_route.panic_key(name))"),
    ("оператор: повторный выход — снова владельцу", О, ОПЕР, ОПЕР.replace("if not await", "if on > await")),
    ("оператор: повтор «спрятался» — всё заново", О, ОПЕР, ОПЕР.replace("if not await", "if not on and not await").replace("):\n", "):\n")),
    ("оператор: спрятаться нельзя", О, ОПЕР, ОПЕР.replace("if not await", "if on or not await")),
    ("оператор: номер не читаем", О, ОПЕР, ОПЕР.replace("str(body.get(\"press\") or \"\")[:40]", "\"\"")),
    ("водитель: штора не записана", В, "    новое = await db.panic_set(me[\"name\"], True, now.isoformat(),", "    новое = await db.panic_set(\"_\" + me[\"name\"], True, now.isoformat(),"),
    ("водитель: номер не читаем", В, "    press = str(body.get(\"press\") or \"\")[:40]\n", "    press = \"\"\n"),
    ("водитель: повтор — снова тревога", В, "    if not новое:\n        # Повтор", "    if False:\n        # Повтор"),
]


def _испорченный(папка, i, п, тест=os.path.abspath(__file__)):
    имя, файл, было, стало = п
    with open(os.path.join(КОРЕНЬ, файл), encoding="utf-8") as f:
        src = f.read()
    if src.count(было) != 1 or было == стало:
        return имя, None, f"строка в {файл} встречается {src.count(было)} раз"
    src = src.replace(было, стало)
    try:
        compile(src, файл, "exec")
    except SyntaxError as e:
        return имя, None, f"порча не разбирается: {e}"
    d = os.path.join(папка, str(i))
    os.mkdir(d)
    with open(os.path.join(d, файл), "w", encoding="utf-8") as f:
        f.write(src)
    try:
        r = subprocess.run([sys.executable, тест, "--итог"], capture_output=True, text=True, timeout=150,
                           env={**os.environ, "RING_TEST_BROKEN": d})
        итог = json.loads(r.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        return имя, None, "не уложилась во время"
    except (ValueError, IndexError):
        return имя, None, "прогон упал: " + r.stderr[-300:]
    return имя, итог["провалы"], итог["упал"]


def main():
    if ТИХО:                                                        # один прогон — итог одной строкой для порчи
        упал = ""
        try:
            прогон()
        except BaseException as e:                                  # noqa: BLE001
            упал = f"{type(e).__name__}: {e}"
        print(json.dumps({"провалы": FAIL, "упал": упал}, ensure_ascii=False))
        return 0
    print("── Скрытый режим: что бот пишет о звонке ─────────────────────────")
    прогон()
    if FAIL:
        print(f"\nПРОВАЛЫ ({len(FAIL)}): {FAIL}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Е. чуткость: нарочно испорченный сервер ───────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(lambda kp: _испорченный(папка, *kp), enumerate(ПОРЧИ)))
    мимо = []
    for имя, провалы, беда in вышло:
        поймана = bool(провалы) and not беда
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (беда or (f"пунктов {len(провалы)} — «{провалы[0]}»" if провалы else "не поймана")))
        if not поймана:
            мимо.append(имя)
    if мимо:
        print(f"\nНЕ ПОЙМАНЫ ({len(мимо)}): {мимо}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
