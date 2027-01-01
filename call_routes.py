"""
AMBAR — голосовая связь водителя с оператором.

Зачем свой звонок, а не телеграмный
-----------------------------------
Бот звонить не умеет — в Bot API такого метода нет вовсе. Телеграмный звонок
живёт в клиенте, на уровне личного аккаунта, и втягивать в рабочую связь чей-то
личный номер значит поставить смену в зависимость от одного аккаунта. Поэтому
голос идёт своим путём: WebRTC между приложением водителя и панелью оператора,
здесь — только сигналинг, то есть обмен служебными пакетами до того, как звук
пойдёт напрямую.

Кто кому звонит
---------------
Три уровня, строгая иерархия, звонки только сверху вниз:

    AMBAR STAR (владелец, старший)  → любому оператору и любому водителю;
    оператор                        → только своим водителям;
    водитель                        → только своему оператору.

Снизу вверх звонит один водитель своему оператору, и всё. Подмен нет: своего
оператора нет на месте — звонок не проходит, а не уходит кому-то ещё.

Районный оператор в этой системе не аккаунт, а имя: своего входа в телеграм у
него нет, он выбирает себя в панели за общим устройством. Значит и звонок
адресуется не человеку, а тому, кто СЕЙЧАС представлен этим именем в открытой
панели, — на планшете, на компьютере, где угодно. Открыто в двух местах —
звенит в обоих, кто первый снял, у второго погасло.

Обратная сторона (оператор набирает водителя) упирается в то, что мини-апп не
умеет будить телефон: пока приложение закрыто, звонить в него некуда. Поэтому
если живого соединения нет, водителю уходит сообщение из его бота с кнопкой
«взять» — открыв приложение, он попадает прямо на входящий, который всё это
время ждал.

Почему подпись приходит первым сообщением, а не в адресе
-------------------------------------------------------
Браузер не даёт задать заголовки вебсокету, и подпись initData просилась бы в
строку запроса — то есть в логи веб-сервера, каждая на сутки живой пропуск.
Поэтому сокет открывается пустым и обязан назваться первым же сообщением;
не назвался за пять секунд — закрываем.
"""
import asyncio
import json
import logging
import os
import secrets
import time
import urllib.parse
from datetime import datetime, timezone

from aiohttp import web, WSMsgType

import db
import config_staff as staff

API = None               # модуль api_server — тот, что запущен (см. setup)

log = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
}

AUTH_GRACE = 5.0          # сколько ждём, пока сокет назовётся
RING_TTL = 90.0           # сколько звоним, прежде чем считать, что не взяли
RING_STEP = 5.0           # как часто перезванивает бот водителю
HUSH_STEP = 1.0           # как часто бот, пока звонит, сверяется со шторой (hidden)
TRACE_WAIT = 3.0          # сколько «Пропущенный звонок» ждёт вести о шторе
RANG_WAIT = 4.0           # сколько ждём, пока приложение на айфоне подтвердит звонок
BACK_WAIT = 20.0          # сколько разговор ждёт айфон, который потерял соединение
SEND_WAIT = 6.0           # сколько ждём того, кто перестал читать, прежде чем оборвать

# TURN. Пока переменных нет, работаем на одном STUN: по замерам с телефона
# внешний адрес виден, значит прямое соединение чаще всего складывается. TURN
# нужен для сетей, где не складывается, и включается без правок кода.
TURN_HOST = os.getenv("AMBAR_TURN_HOST", "").strip()
TURN_SECRET = os.getenv("AMBAR_TURN_SECRET", "").strip()
STUN_URL = os.getenv("AMBAR_STUN_URL", "stun:stun.l.google.com:19302").strip()


# Верхний уровень — AMBAR STAR. Кто именно звонит, водитель и оператор должны
# видеть словом, а не догадываться по номеру: «Старший» и «AMBAR» — разные
# люди с разным весом просьбы. Имена берём отсюда, id — из настроек сервера.
def _star_names() -> dict:
    """«id:имя» через запятую из .env (AMBAR_STAR_NAMES) — в репозитории ни
    номеров, ни имён."""
    out = {}
    for pair in os.getenv("AMBAR_STAR_NAMES", "").split(","):
        i, _, n = pair.partition(":")
        if i.strip().isdigit() and n.strip():
            out[int(i.strip())] = n.strip()
    return out


STAR_NAMES = _star_names()

# Имена тех, кто вошёл, но в списке выше не назван: приложение сообщает их
# при входе. Держим, чтобы собеседник видел человека, а не номер, — и храним в
# базе (db.call_names): в памяти имя жило до перезапуска сервиса, а после него
# человек стоял в контактах безымянной строкой «AMBAR STAR», пока сам не
# откроет приложение (17 ноя 2026: «почему у амбар (владельца) нет меня в
# списке контактов?»).
_STAR_SEEN: dict = {}
_NAMES_LOADED = False


async def _names_load():
    """Имена, увиденные до перезапуска, — из базы, один раз."""
    global _NAMES_LOADED
    if _NAMES_LOADED:
        return
    try:
        for uid, имя in (await db.call_names_get()).items():
            if imya_ok(имя):
                _STAR_SEEN.setdefault(uid, имя)
        _NAMES_LOADED = True
        log.info(f"[call] верхний уровень: {len(_star_ids())}, из них звонит только владелец: "
                 f"{len(_star_ids() - _star_open())}, имён из базы: {len(_STAR_SEEN)}")
    except Exception as e:
        log.warning(f"[call] имена верхнего уровня не прочитаны: {e}")


def _star_ids() -> set:
    """Кто вообще относится к верхнему уровню."""
    try:
        from config import OWNER_IDS, MANAGER_IDS
        return set(OWNER_IDS) | set(MANAGER_IDS) | set(STAR_NAMES)
    except Exception:
        return set(STAR_NAMES)


def _is_owner(uid) -> bool:
    try:
        from config import OWNER_IDS
        return int(uid) in OWNER_IDS
    except Exception:
        return False


def _star_open() -> set:
    """Кому из верхнего уровня может позвонить любой: владельцу и тем, кого
    зовут по имени в настройках (AMBAR_STAR_NAMES — «AMBAR», «Старший»). Это
    люди из цепочки заказов: им звонят водители и операторы.

    Остальные аккаунты верхнего уровня — менеджер без имени в настройках — в
    цепочке не стоят. Звонить им может только владелец: у него они в
    контактах, у старшего, операторов и водителей — нет, и набрать их в обход
    списка сервер не даст (_may_call). Сами они звонят всем, как и раньше.
    (17 ноя 2026: «он должен иметь возможность мне позвонить, но только он».)"""
    try:
        from config import OWNER_IDS
        return set(OWNER_IDS) | set(STAR_NAMES)
    except Exception:
        return set(STAR_NAMES)


def imya_ok(s: str) -> bool:
    return bool(s) and len(s) <= 24


def _star_name(uid: int) -> str:
    return STAR_NAMES.get(uid) or _STAR_SEEN.get(uid) or "AMBAR STAR"


# Человек сменил имя, а журнал звонков остался на прежнем адресе: ключ — это
# адрес, и переписывать его в записях нельзя, иначе «перезвонить» из истории
# позвонит в пустоту. Поэтому меняем только то, что видно: старый ключ
# показывается новым именем. Список живёт в окружении (CALL_KEY_ALIASES вида
# «старое=новое,ещё=новое»), а не в коде: репозиторий открытый, и имена
# сотрудников в нём лежать не обязаны.
KEY_ALIASES = {}
for _p in os.getenv("CALL_KEY_ALIASES", "").split(","):
    _a, _, _b = _p.partition("=")
    if _a.strip() and _b.strip():
        KEY_ALIASES[_a.strip()] = _b.strip()


def _имя_ключа(key: str) -> str:
    """Как назвать человека на экране, зная только его адрес.

    Ключ — это адрес, а не имя. У водителя и оператора он совпадает с именем,
    а у AMBAR STAR это номер телеграма, и показывать его нельзя нигде: ни в
    строке «звоним», ни в списке звонков, ни в кружке с первой буквой. Номер
    ничего не говорит тому, кто смотрит, и знать его посторонним незачем.

    Имя, уже записанное словом, оставляем как есть — так же читаются и старые
    записи журнала, сделанные до этой правки."""
    kind, _, ident = key.partition(":")
    if kind == "star" and str(ident).isdigit():
        return _star_name(int(ident))
    if kind == "dev":
        d = next((x for x in staff.DEVICES if x.get("id") == ident), None)
        return (d or {}).get("name") or "Планшет"
    return KEY_ALIASES.get(ident, ident) or "—"



# ── кто есть кто ────────────────────────────────────────────────────────────
# Кто на каком районе — меняется в течение дня: старший переставляет водителя,
# и сетка связи обязана поменяться вместе с ним, без перезапуска сервиса.
# Перестановка лежит в базе и накладывается на расписание из кода; держим её
# свежей, но не дёргаем базу на каждый чих — секунд десять она не устареет.
_ROSTER_AT = 0.0
_ROSTER_TTL = 10.0


async def refresh_staff(force: bool = False):
    global _ROSTER_AT
    if not force and time.time() - _ROSTER_AT < _ROSTER_TTL:
        return
    try:
        await staff.sync()
        _ROSTER_AT = time.time()
    except Exception as e:
        log.warning(f"[call] перестановка не прочитана: {e}")


def _senior_name() -> str:
    ppl = staff.SENIOR_OPERATORS or []
    return (ppl[0].get("name") or "").strip() if ppl else ""


def _operator_names() -> set:
    out = {d["operator"].strip() for d in staff.DISTRICT_STAFF if d.get("operator")}
    s = _senior_name()
    if s:
        out.add(s)
    return out | {n for n in staff.NEW_OPERATORS if n in staff.OPERATOR_BY_ID.values() or n in {x["name"] for x in staff.SENIOR_BY_TG.values()}}


def _all_drivers() -> list:
    return sorted({dr for d in staff.DISTRICT_STAFF for dr in (d.get("drivers") or [])})


def _drivers_of_operator(name: str) -> list:
    """Кого этот оператор ведёт — по районам, которые за ним сейчас."""
    out = []
    for d in staff.DISTRICT_STAFF:
        if (d.get("operator") or "").strip() == name:
            out.extend(d.get("drivers") or [])
    return sorted(set(out))


# ── реестр живых соединений ─────────────────────────────────────────────────
# Всё в памяти процесса: переживать перезапуск здесь нечему — звонок и так
# рвётся вместе с сокетом, а сокеты переподключаются сами.
class Peer:
    __slots__ = ("sid", "ws", "kind", "key", "label", "call", "own_op",
                 "account", "device", "dlabel", "keys", "native", "here", "app", "line")

    def __init__(self, sid, ws, kind, key, label, own_op="", account=0):
        self.sid, self.ws, self.kind = sid, ws, kind
        self.key, self.label = key, label
        self.own_op = own_op        # у водителя — его оператор по району
        self.call = None
        # Устройство (владелец, 13 окт 2026: «сделай так, чтобы можно было
        # дозвониться конкретно на планшет»). account — чей телеграм открыл
        # сокет; device — «планшет» / «телефон» / «компьютер»; dlabel — имя с
        # устройством для звонящего («Умар · планшет»); keys — все адреса, под
        # которыми сокет отвечает: своё имя и, у планшета, общий «dev:tablet».
        self.account = int(account or 0)
        self.device = ""
        self.dlabel = label
        self.keys = [key]
        # Приложение на айфоне держит соединение и с погашенным экраном: дозвониться
        # можно, но «в сети» человека нет. here — приложение на экране; у страницы
        # это всегда так: ушла с экрана — нет и соединения. app — с какого телефона
        # вошли (app_routes): закрыли вход — соединение рвётся.
        self.native = False
        self.here = True
        self.app = ""
        self.line = None            # само соединение под сокетом — чтобы оборвать того, кто не отвечает

    async def send(self, **msg):
        """Со сроком: у того, кто перестал читать, буфер полон, и ждали бы его все остальные."""
        try:
            await asyncio.wait_for(self.ws.send_json(msg), SEND_WAIT)
        except asyncio.TimeoutError:
            self.cut()
        except Exception:
            pass

    def cut(self):
        if self.line is not None:
            self.line.abort()

    async def shut(self):
        """Доступа больше нет: сказать и закрыть. Не прощается в ответ — обрываем."""
        await self.send(t="denied")
        try:
            await asyncio.wait_for(self.ws.close(code=4403, message=b"forbidden"), SEND_WAIT)
        except Exception:
            self.cut()


class Call:
    __slots__ = ("cid", "caller", "callee_key", "callee", "order", "started",
                 "answered", "ring_task", "video", "cam_ok", "rang", "lost", "told", "mail")

    def __init__(self, cid, caller, callee_key, order, video=False):
        self.cid, self.caller, self.callee_key = cid, caller, callee_key
        self.callee = None
        self.order = order
        self.started = time.time()
        self.answered = 0.0
        self.ring_task = None
        self.rang = False          # приложение на айфоне подтвердило, что звонит
        self.lost: dict = {}       # sid айфона, пропавшего посреди разговора → срок его ожидания
        self.told: dict = {}       # что сторона сказала о своей камере и микрофоне: (звонивший?, о чём) → да/нет
        self.mail: dict = {True: [], False: []}   # звонивший? → что ему послали, а он мог не получить (_keep)
        self.video = bool(video)   # видеозвонок решается в момент вызова
        # Кому в этом разговоре можно показывать картинку. Ключи, а не флаг:
        # разрешение выдаётся стороне, а не звонку, и снимается так же.
        #
        # Спрашивают разрешения только там, где в разговоре есть оператор. У
        # остальных всё как было: старший и водитель включают камеру сами, и
        # отнимать это заодно было бы тихой поломкой не того, о чём просили.
        self.cam_ok = _cam_default(caller.key, callee_key)


# Чаты сотрудников (team_routes.py) живут на этом же сокете: им важно, что
# человек открыл приложение и что закрыл. Ставит эти три имени их setup().
JOINED: list = []        # async (peer): сокет назвался, списки ещё не отправлены
LEFT: list = []          # (key): закрылся последний сокет человека
SID = lambda key: ""     # id человека в чатах по ключу звонков          # noqa: E731
NOTED: dict = {}         # key → до какого сообщения айфон сам показал уведомления


_PEERS: dict = {}        # sid  → Peer
_BY_KEY: dict = {}       # key  → {sid}
_CALLS: dict = {}        # cid  → Call
_PENDING: dict = {}      # key водителя → (cid, до какого времени ждём)


def _bind(p: Peer):
    _PEERS[p.sid] = p
    for k in (p.keys or [p.key]):
        _BY_KEY.setdefault(k, set()).add(p.sid)


TABLET_KEY = "dev:tablet"


def _device_of(p: Peer, env: dict) -> str:
    """Чем открыт сокет. Общий планшет узнаём по его аккаунту (config_staff.
    DEVICES), любой широкий экран тоже считаем планшетом; телеграм для
    компьютера — компьютером."""
    if p.account and p.account in staff.DEVICE_BY_TG:
        return "планшет"
    tg = str((env or {}).get("tg") or "").lower()
    try:
        w = int((env or {}).get("w") or 0)
    except (TypeError, ValueError):
        w = 0
    if tg in ("web", "weba", "webk", "tdesktop", "macos"):
        return "компьютер"
    return "планшет" if w >= 600 else "телефон"


def _device_bind(p: Peer, env: dict) -> None:
    """Подписать сокет устройством и раздать ему адреса до _bind."""
    p.device = _device_of(p, env)
    if p.kind == "op":
        p.dlabel = f"{p.label} · {p.device}"
        p.keys = [p.key] + ([TABLET_KEY] if p.device == "планшет" else [])
    else:
        p.dlabel = p.label
        p.keys = [p.key]


# Когда человека видели в последний раз. Нужно ровно затем, чтобы вместо
# глухого «не в сети» сказать, давно ли он ушёл: звонить тому, кто вышел минуту
# назад, и тому, кто не заходил третий день, — решения разные. Живёт в памяти:
# после перезапуска отметок нет, и тогда честнее промолчать, чем соврать.
_LAST_SEEN: dict = {}


def _unbind(p: Peer):
    _PEERS.pop(p.sid, None)
    for k in (p.keys or [p.key]):
        s = _BY_KEY.get(k)
        if s:
            s.discard(p.sid)
            if not s:
                _BY_KEY.pop(k, None)
    if p.here:
        _gone(p)


def _gone(p: Peer):
    """Приложение закрыли или убрали с экрана. Больше у человека ничего не
    открыто — значит, ушёл он сам."""
    for k in (p.keys or [p.key]):
        if _present(k):
            continue
        _LAST_SEEN[k] = time.time()
        for fn in LEFT:
            try:
                fn(k)
            except Exception as e:
                log.warning(f"[call] чаты об уходе не узнали: {type(e).__name__}")


async def _came(p: Peer):
    """Приложение открыли — чатам это важно раньше, чем придут списки."""
    for fn in JOINED:
        try:
            await asyncio.wait_for(fn(p), 3)
        except Exception as e:
            log.warning(f"[call] чаты о входе не узнали: {type(e).__name__}")


async def _broadcast_roster():
    """Разослать всем свежие списки.

    Зелёная точка «в приложении» должна гаснуть и загораться сама: иначе
    оператор видит водителя доступным через полчаса после того, как тот закрыл
    приложение, и звонит в пустоту, думая, что звонит в трубку."""
    for p in list(_PEERS.values()):
        await p.send(t="roster", roster=_roster(p))


def _sessions(key: str) -> list:
    return [_PEERS[s] for s in _BY_KEY.get(key, set()) if s in _PEERS]


def _present(key: str) -> list:
    """Те, у кого приложение сейчас на экране. Кто дозвонится — _sessions."""
    return [p for p in _sessions(key) if p.here]


async def kick_driver(account: int) -> None:
    """Телефон отвязали или человек уехал: закрыть его живое соединение, иначе
    открытое приложение ещё держало бы список людей и принимало звонки."""
    await asyncio.gather(*(p.shut() for p in list(_PEERS.values()) if p.kind == "drv" and p.account == int(account or 0)))


async def kick_app(dev: str) -> None:
    """Вход с айфона закрыли: приложение держит соединение и в фоне, само не уйдёт."""
    for call in [c for c in _CALLS.values() if dev and dev in {p.app for p in (c.caller, c.callee) if p}]:
        await _end(call, "link")                         # пропавший айфон тоже больше не ждём
    await asyncio.gather(*(p.shut() for p in list(_PEERS.values()) if dev and p.app == dev))


def _free_sessions(key: str) -> list:
    """Свободные — те, кто не в разговоре. Занятому звонить незачем."""
    return [p for p in _sessions(key) if not p.call]


def ice_servers() -> list:
    """Список серверов для браузера. TURN — с логином на десять минут:
    постоянный пароль в открытой странице живёт ровно до первого любопытного."""
    out = [{"urls": STUN_URL}] if STUN_URL else []
    if TURN_HOST and TURN_SECRET:
        import hashlib
        import hmac as _hmac
        import base64
        user = f"{int(time.time()) + 600}:ambar"
        pwd = base64.b64encode(
            _hmac.new(TURN_SECRET.encode(), user.encode(), hashlib.sha1).digest()).decode()
        out.append({"urls": [f"turn:{TURN_HOST}?transport=udp",
                             f"turn:{TURN_HOST}?transport=tcp"],
                    "username": user, "credential": pwd})
    return out


# ── журнал ──────────────────────────────────────────────────────────────────
def _sid_звонка(kind: str, ident: str) -> str:
    """id собеседника в чатах. Звонивший из AMBAR STAR записан в журнале именем,
    а ключ у него — номер: такого находим по имени."""
    ident = KEY_ALIASES.get(str(ident), str(ident))
    if kind == "star" and not ident.isdigit():
        ident = next((str(u) for u in sorted(_star_ids()) if _star_name(u) == ident), ident)
    return SID(f"{kind}:{ident}")


async def _recent(peer, limit: int = 40) -> list:
    """Последние звонки этого человека — и свои, и чужие к нему.

    Список недавних есть в любом телефоне, и не ради красоты: пропущенный
    звонок иначе исчезает бесследно, а перезвонить надо именно тому, кто
    звонил. Отсюда же и повторный набор одним касанием."""
    out = []
    try:
        x = db._db_or_none()
        if x is None:
            return out
        me_kind, _, me_name = peer.key.partition(":")
        cur = x.calls.find(
            {"$or": [{"from": peer.label, "from_kind": me_kind},
                     {"to": me_name, "to_kind": me_kind}]},
            {"_id": 0}).sort("at", -1).limit(limit)
        async for c in cur:
            mine = c.get("from") == peer.label and c.get("from_kind") == me_kind
            other = c.get("to") if mine else c.get("from")
            other_kind = c.get("to_kind") if mine else c.get("from_kind")
            ключ = f"{other_kind}:{other}"
            out.append({
                # Показываем словом, а звоним по ключу: в журнале у AMBAR STAR
                # записан номер, и раньше он же и показывался.
                "who": _имя_ключа(ключ), "key": ключ,
                "dir": "out" if mine else "in",
                "at": c.get("at", ""),
                "talk": int(c.get("talk_sec") or 0),
                # Пропущенный — только входящий, на который не ответили. Свой
                # неотвеченный звонок пропущенным называть незачем.
                "missed": (not mine) and c.get("outcome") in ("no_answer", "rejected"),
                "outcome": c.get("outcome", ""),
                "video": bool(c.get("video")),
                "sid": _sid_звонка(other_kind, other),
            })
    except Exception as e:
        log.warning(f"[call] недавние не прочитаны: {e}")
    return out


async def _push_recent(*peers):
    """Разослать обновлённый список тем, кого звонок касался."""
    for p in peers:
        if p and p.sid in _PEERS:
            await p.send(t="recent", recent=await _recent(p))



async def _log_call(call: Call, outcome: str):
    """Звонок в отличие от переписки не оставляет следа сам по себе. Раз он
    заменяет собой сообщение по заказу, след обязан остаться здесь."""
    try:
        x = db._db_or_none()
        if x is None:
            return
        now = time.time()
        await x.calls.insert_one({
            "from": call.caller.label, "from_kind": call.caller.kind,
            "to": call.callee_key.split(":", 1)[-1],
            "to_kind": call.callee_key.split(":", 1)[0],
            "order_id": call.order or "",
            "outcome": outcome,
            "video": bool(getattr(call, "video", False)),
            "at": datetime.now(timezone.utc).isoformat(),
            "wait_sec": round((call.answered or now) - call.started, 1),
            "talk_sec": round(now - call.answered, 1) if call.answered else 0,
        })
    except Exception as e:
        log.warning(f"[call] журнал не записан: {e}")


async def _end(call: Call, outcome: str, quiet_sid: str = "", say: str = ""):
    """Свернуть звонок с обеих сторон. quiet_sid — тот, кто и так знает.

    say — короткий ответ вместо разговора («перезвоню», «занят»). За рулём
    набирать нечего, а звонящему важно услышать не «отклонён», а причину."""
    _CALLS.pop(call.cid, None)
    # Срок вышел — сюда пришла сама эта задача. Отменять себя ей нельзя: запись в
    # журнал обрывалась бы на полпути, а у спрятавшегося это единственный след звонка.
    if call.ring_task and call.ring_task is not asyncio.current_task():
        call.ring_task.cancel()
    for task in call.lost.values():
        task.cancel()
    for p in (call.caller, call.callee):
        if p and p.call and p.call.cid == call.cid:
            p.call = None
            if p.sid != quiet_sid:
                await p.send(t="end", call=call.cid, why=outcome, say=say)
    # Пока трубку не сняли, callee ещё никто: звонок звенит сразу на всех
    # устройствах этого имени, и ни одно из них в call не записано. Если их
    # тут не позвать, они будут звенеть в пустоту после того, как звонящий уже
    # передумал, — телефон звонит, а на том конце давно никого.
    ringing = _sessions(call.callee_key) if call.callee is None else []
    for p in ringing:
        if p.sid != quiet_sid:
            await p.send(t="cancel", call=call.cid)
    # Звонок мог ждать водителя, поднятого пинком, — снимаем и это.
    pend = _PENDING.get(call.callee_key)
    if pend and pend[0] == call.cid:
        _PENDING.pop(call.callee_key, None)
    await _log_call(call, outcome)
    await _push_recent(call.caller, call.callee, *ringing)


# ── рингтон в боте водителя ─────────────────────────────────────────────────
# Родного экрана входящего у мини-аппа нет и быть не может: его рисует система
# и пускает туда только установленное приложение. Зато телефон звенит на каждое
# сообщение бота — и из этого собирается звонок.
#
# Одно сообщение — один «дзынь», прослушать легко.
#
# Во время звонка НИЧЕГО не стираем, и это главное. Удаление сообщения телеграм
# снимает вместе с ним и уведомление — у всего чата разом. Пока мы стирали
# предыдущую карточку каждую секунду, на заблокированном экране от звонка не
# оставалось ничего: уведомление приходило и тут же гасло. Пробовали и наоборот,
# сначала стереть, потом отправить, — тот же итог.
#
# Поэтому карточки копятся, пока идёт вызов, и стираются все разом, когда он
# кончился. В чате остаётся только след «пропущенный звонок». Раз в пять секунд
# за полторы минуты это восемнадцать карточек — стопка уведомлений на экране
# блокировки, которую и надо не пропустить.
def _drv_token() -> str:
    return os.getenv("DRIVER_BOT_TOKEN", "").strip()


def _drv_app_url() -> str:
    return os.getenv("DRIVER_WEBAPP_URL", "https://ambar-delivery.com/driver/").rstrip("/")


def _ringable(key: str) -> bool:
    """Есть ли куда позвонить телеграмом, когда приложение закрыто."""
    kind, _, name = key.partition(":")
    token, chat, url = _ring_to(kind, name)
    return bool(token and chat and url)


def _ring_to(kind: str, name: str):
    """Кому и чем звонить в телеграм, когда приложение закрыто.

    Водителю — его ботом, старшему — своим, оператору — ботом оператора (с
    30 сен 2026: владелец — «убедись, что всем приходят сообщения»; у
    операторов свои аккаунты в AMBAR_OPERATOR_IDS, звонить есть куда)."""
    if kind == "drv":
        return (_drv_token(), staff.DRIVER_IDS.get(name) or 0, _drv_app_url())
    if kind == "op":
        return (os.getenv("OPERATOR_BOT_TOKEN", "").strip(), staff.operator_tg(name) or 0,
                os.getenv("OPERATOR_WEBAPP_URL", "").strip().rstrip("/"))
    if kind == "star":
        uid = int(name) if str(name).isdigit() else 0
        url = os.getenv("OWNER_WEBAPP_URL", "").strip().rstrip("/")
        return (os.getenv("AMBAR_OWNER_BOT_TOKEN", "").strip(), uid, url)
    if kind == "dev":
        # Общий планшет: у него свой аккаунт в телеграме, панель открыта из
        # операторского бота — туда и звоним, когда сокет планшета спит.
        d = next((x for x in staff.DEVICES if x.get("id") == name), None)
        return (os.getenv("OPERATOR_BOT_TOKEN", "").strip(), int((d or {}).get("telegram_id") or 0),
                os.getenv("OPERATOR_WEBAPP_URL", "").strip().rstrip("/"))
    return ("", 0, "")


async def hidden(key: str) -> bool:
    """Человек в скрытом режиме: поверх приложения игра, в телефон смотрят чужие, и
    сообщение бота всплыло бы у них на глазах. Проверка одна — и на звонки, и на
    сообщения чатов (team_routes).

    Прочитать не вышло — считаем спрятавшимся: промолчать дешевле, чем выдать."""
    kind, _, name = key.partition(":")
    try:
        if kind == "op":
            import op_route
            return bool(await db.panic_get(op_route.panic_key(name)))
        if kind == "dev":
            # Планшет спрятан под именем своего аккаунта, а не устройства, — ищем по чату.
            return bool(await db.panic_chat(_ring_to(kind, name)[1]))
        # Водитель записан именем, старший — самим ключом. Прикрытие в чате старшего
        # (get_cover_msg_id) признаком не служит: оно ложится последним, после чистки,
        # телеграм может его не принять, а не дошёл выход — остаётся навсегда.
        return bool(await db.panic_get(name if kind == "drv" else key))
    except Exception as e:
        log.warning(f"[call] скрытый режим {key} не прочитан: {e}")
        return True


async def _tg_ring(token: str, chat_id: int, text: str, kb: dict):
    """Тик рингтона отправляем напрямую, мимо общей tg_send.

    Та по пути записывает каждое сообщение в реестр переписки водителя — он
    нужен, чтобы скрытый режим мог стереть чат целиком. Тики живут по секунде
    и стираются сами; девяносто записей за звонок засорили бы реестр ради
    сообщений, которых уже нет. А вот пропущенный звонок остаётся в чате — и
    отправляется как раз через tg_send, чтобы в реестр попасть."""
    import aiohttp as _a
    try:
        async with _a.ClientSession(timeout=_a.ClientTimeout(total=10)) as s:
            async with s.post(f"https://api.telegram.org/bot{token}/sendMessage",
                              json={"chat_id": chat_id, "text": text,
                                    "reply_markup": kb}) as r:
                return await r.json()
    except Exception as e:
        log.warning(f"[call] тик рингтона не ушёл: {e}")
        return {}


async def _tg_delete(token: str, chat_id: int, mid: int):
    if not mid:
        return
    try:
        import aiohttp as _a
        async with _a.ClientSession() as s:
            await s.post(f"https://api.telegram.org/bot{token}/deleteMessage",
                         json={"chat_id": chat_id, "message_id": mid}, timeout=10)
    except Exception:
        pass


async def _ring_clear(token: str, chat_id: int, ids: list) -> None:
    """Убрать стопку карточек одним запросом. Не вышло — номера остаются: их уберёт
    следующий проход."""
    if not ids:
        return
    from api_server import tg_delete_many
    if await tg_delete_many(token, chat_id, ids) >= len(ids):
        ids.clear()


_TRACES: set = set()     # следы, ждущие своей минуты: без ссылки задачу уберёт сборщик мусора


async def _trace(call: Call, token: str, tg_id: int) -> None:
    """«Пропущенный звонок» в чате — и не сразу: трубку могла положить сама штора.
    Страница прощается по открытому соединению, а о скрытом режиме говорит отдельным
    запросом, и тот приходит позже. Спрятался — следа нет: звонок ждёт в журнале."""
    key = call.callee_key
    await asyncio.sleep(TRACE_WAIT)
    if await hidden(key):
        log.info(f"[call] {key}: скрытый режим, след пропущенного не пишем")
        return
    from api_server import tg_send
    try:
        res = await tg_send(token, tg_id, f"Пропущенный звонок · {call.caller.label}", parse_mode=None)
        log.info(f"[call] {key}: оставлен след пропущенного от {call.caller.label}")
    except Exception as e:
        log.warning(f"[call] след пропущенного не ушёл {key}: {e}")
        return
    # Спрятался, пока сообщение было в пути: чистка чата его уже не застала.
    if await hidden(key):
        await _tg_delete(token, tg_id, ((res or {}).get("result") or {}).get("message_id") or 0)


async def _ring_driver(call: Call, name: str):
    """Звоним сообщениями, пока не возьмёт или пока не выйдет время.

    Кому именно — решает вид собеседника: водителю его ботом, старшему своим.
    Ссылка в кнопке ведёт в то приложение, которым человек и пользуется.

    Спрятавшемуся (hidden) не пишем ничего; спрятался посреди звонка — убираем и
    посланное. Сам звонок идёт до своего срока, как у любого, кто не взял: звонящему
    знать о шторе незачем, а вышел из режима раньше — ещё успеет ответить."""
    key = call.callee_key
    kind = key.partition(":")[0]
    token, tg_id, app_url = _ring_to(kind, name)
    if not tg_id or not token or not app_url:
        log.warning(f"[call] некому звонить: {key} — нет id, токена или адреса")
        return
    log.info(f"[call] {call.caller.label} → {key}: приложение закрыто, звоним в телеграм")
    первый = True

    kb = {"inline_keyboard": [[
        {"text": "Взять звонок",
         "web_app": {"url": app_url + "/?call=" + call.cid}}]]}
    посланные = []

    async def карточка(left: int) -> dict:
        r = await _tg_ring(token, tg_id,
                           f"Входящий звонок · {call.caller.label}\n"
                           f"Осталось {left} сек", kb) or {}
        mid = (r.get("result") or {}).get("message_id") if r.get("ok") else 0
        if mid:
            посланные.append(mid)
        return r

    в_пути = None
    step = RING_STEP
    started = time.time()
    следующая = 0.0
    try:
        while time.time() - started < RING_TTL:
            if _CALLS.get(call.cid) is not call or call.answered:
                break
            if await hidden(key):
                await _ring_clear(token, tg_id, посланные)
                # Стереть не вышло — не спорим с телеграмом, повторяем реже.
                await asyncio.sleep(RING_STEP if посланные else HUSH_STEP)
                continue
            # До следующей карточки ждём по секунде: спрятался — посланное уйдёт сразу.
            wait = следующая - time.time()
            if wait > 0:
                await asyncio.sleep(min(HUSH_STEP, wait))
                continue
            # Отмена звонка карточку на полпути не бросает: телеграм её уже принял, и без
            # номера она осталась бы в чате навсегда.
            в_пути = asyncio.ensure_future(карточка(int(RING_TTL - (time.time() - started))))
            r = await asyncio.shield(в_пути)
            if первый:
                # Первый тик — в журнал: по нему видно, дошёл ли рингтон вообще.
                log.info(f"[call] рингтон {key}: {'ушёл' if r.get('ok') else 'НЕ ушёл: ' + str(r)[:200]}")
                первый = False
            if r.get("ok"):
                step = RING_STEP
            elif r.get("error_code") == 403:
                # Бот заблокирован — звонить некуда, и девяносто попыток этого
                # не изменят. Прекращаем сразу, чтобы звонящий узнал правду.
                log.warning(f"[call] {name} заблокировал бота — рингтон отменён")
                return
            else:
                # Телеграм придержал — не спорим с ним, а замедляемся: иначе
                # он придержит всерьёз и звонок замолчит совсем.
                просят = (r.get("parameters") or {}).get("retry_after")
                step = float(просят) if просят else min(step * 2, 10.0)
                log.warning(f"[call] рингтон {name} придержан, пауза {step}s: {r}")
            следующая = time.time() + step
    except asyncio.CancelledError:
        pass
    finally:
        # Звонок кончился — убираем всю стопку разом. Взял или не взял, карточки
        # с обратным отсчётом в переписке не нужны; не взял — вместо них
        # остаётся след, иначе пропущенный звонок исчезает бесследно.
        if в_пути:
            await asyncio.wait([в_пути])
        await _ring_clear(token, tg_id, посланные)
        # Не взял — след остаётся ВСЕГДА, и когда звонящий сам положил трубку
        # раньше срока. До 30 сен 2026 след писался только по истечении
        # времени: старший набирал водителя, ждал секунд десять, отбивался —
        # тики стирались, и в чате не оставалось ничего («им никаких
        # сообщений не приходило»).
        if call.answered:
            return
        след = asyncio.ensure_future(_trace(call, token, tg_id))
        _TRACES.add(след)
        след.add_done_callback(_TRACES.discard)


# ── сам звонок ──────────────────────────────────────────────────────────────
async def _start_call(caller: Peer, to_key: str, order: str, video: bool = False):
    if caller.call:
        await caller.send(t="failed", why="busy")
        return

    # Запрет первый. Оператор не звонит по видео и ему по видео не звонят: в
    # его разговоре бывает одна картинка — камера водителя, и та по отдельному
    # разрешению уже внутри звонка. Флаг из пакета для такой пары не читаем
    # вовсе, а не «не показываем кнопку»: кнопку можно дорисовать.
    if video and _audio_only(caller.key, to_key):
        log.info(f"[call] {caller.label} → {to_key}: видео снято, паре положен голос")
        video = False
    # Водитель не звонит по видео никому — ни оператору, ни старшему. Видео по
    # иерархии идёт только сверху вниз: старший набирает водителя с картинкой,
    # оператор разрешает её внутри разговора. Снизу вверх — голос, и точка.
    if video and caller.kind == "drv":
        log.info(f"[call] {caller.label} → {to_key}: видео снято, водитель звонит голосом")
        video = False

    kind, _, name = to_key.partition(":")
    # Свои же сессии из целей вон: звонок самому себе — петля, а не связь.
    sess = [p for p in _sessions(to_key) if p.key != caller.key]
    # Занят не аппарат, а человек. Оператор может держать панель открытой на
    # планшете и на компьютере разом; если он говорит с одного, звонить во
    # второй нельзя — телефон зазвонит у того, кто уже с трубкой у уха.
    busy = any(p.call for p in sess) or _is_lost(to_key)
    targets = [p for p in sess if not p.call]

    # «Занят» — не то же, что «недоступен», и человеку разница важна:
    # занятого ждут, недоступного ищут другим путём.
    if busy:
        await caller.send(t="failed", why="busy_them", peer=_имя_ключа(to_key))
        return

    cid = secrets.token_hex(8)
    call = Call(cid, caller, to_key, order, video)
    caller.call = call
    _CALLS[cid] = call

    if not targets:
        # Приложение закрыто. Если человеку есть куда позвонить телеграмом —
        # держим звонок и звоним; если нет — говорим правду сразу.
        token, chat, url = _ring_to(kind, name)
        if token and chat and url:
            log.info(f"[call] {caller.label} → {to_key}: не в приложении, звоним в телеграм")
            _PENDING[to_key] = (cid, time.time() + RING_TTL)
            call.ring_task = asyncio.create_task(_ring_both(call, name))
            await caller.send(t="calling", call=cid, to=_имя_ключа(to_key),
                              note="приложение закрыто — звоним в телеграм", ice=ice_servers())
            return

        caller.call = None
        _CALLS.pop(cid, None)
        log.warning(f"[call] {caller.label} → {to_key}: не в приложении и звонить в телеграм некуда")
        await caller.send(t="failed", why="offline")
        return

    for p in targets:
        await p.send(t="ring", call=cid, frm=caller.label, kind=caller.kind,
                     order=order, video=call.video, ice=ice_servers())
    # Не хвост ключа: у AMBAR STAR это номер телеграма, и он попадал прямо на
    # экран звонящего, а оттуда в журнал и в список недавних.
    await caller.send(t="calling", call=cid, to=_имя_ключа(to_key), ice=ice_servers())
    if all(p.native for p in targets):
        # Кроме айфона звонить некуда. Проснётся и переподключится — звонок его ждёт.
        _PENDING[to_key] = (cid, time.time() + RING_TTL)
        call.ring_task = asyncio.create_task(_ring_native(call, name))
    else:
        call.ring_task = asyncio.create_task(_ring_timeout(call, RING_TTL))


async def _ring_native(call: Call, name: str):
    """Звоним приложению на айфоне. С погашенным экраном телефон мог его усыпить,
    а соединение с виду ещё живо: не подтвердило за четыре секунды, что звонит, —
    зовём ботом, как того, у кого приложение закрыто."""
    try:
        await asyncio.sleep(RANG_WAIT)
    except asyncio.CancelledError:
        return
    if _CALLS.get(call.cid) is not call or call.answered:
        return
    if call.rang or not _ringable(call.callee_key):
        await _ring_timeout(call, RING_TTL - RANG_WAIT)
        return
    log.info(f"[call] {call.callee_key}: приложение на айфоне не отозвалось, звоним в телеграм")
    await _ring_both(call, name)


async def _ring_both(call: Call, name: str):
    """Рингтон в боте и срок звонка — одной задачей, чтобы отмена снимала оба."""
    try:
        await _ring_driver(call, name)
    finally:
        if _CALLS.get(call.cid) is call and not call.answered:
            await _end(call, "no_answer")


async def _ring_timeout(call: Call, ttl: float):
    try:
        await asyncio.sleep(ttl)
    except asyncio.CancelledError:
        return
    if _CALLS.get(call.cid) is call and not call.answered:
        await _end(call, "no_answer")


async def _accept(p: Peer, cid: str):
    call = _CALLS.get(cid)
    if not call or call.answered or p.call:
        await p.send(t="cancel", call=cid)
        return
    call.callee = p
    call.answered = time.time()
    p.call = call
    if call.ring_task:
        call.ring_task.cancel()
    _PENDING.pop(call.callee_key, None)
    # Остальным устройствам с тем же именем звонок больше не нужен.
    for other in _sessions(call.callee_key):
        if other.sid != p.sid:
            await other.send(t="cancel", call=cid)
    # Звонящему — не только кто, но и с чего взяли: «Умар · планшет» и «Умар ·
    # телефон» для владельца разные вещи (13 окт 2026).
    # Пропуск к ретранслятору живёт десять минут, а соединение с сервером — сутками:
    # свежий едет с каждым звонком. Без него пара «сотовая сеть — сотовая сеть»
    # соединялась бы только первые десять минут после входа (31 дек 2026).
    await call.caller.send(t="accepted", call=cid, by=p.dlabel, ice=ice_servers())
    await p.send(t="joined", call=cid, peer=call.caller.label, ice=ice_servers())
    # Сразу говорим каждой стороне, что ей можно с камерой. Роль собеседника
    # клиент угадывать не должен: он живёт в трёх разных приложениях, а правило
    # одно, и знает его сервер. Заодно панель оператора узнаёт, что кнопка
    # «разрешить камеру» здесь вообще уместна.
    await _cam_state(call)
    log.info(f"[call] {call.caller.label} → {call.callee_key} принят: {p.dlabel}")


def _is_lost(key: str) -> bool:
    return any(p and p.sid in c.lost and key in p.keys for c in _CALLS.values() for p in (c.caller, c.callee))


async def _lost(call: Call, p: Peer):
    """Айфон пропал посреди разговора: вышли из дома, и вайфай сменился сотовой. Голос
    идёт мимо сервера и мог не прерваться — трубку кладём, только если он не вернулся."""
    await asyncio.sleep(BACK_WAIT)
    call.lost.pop(p.sid, None)
    await _end(call, "link", quiet_sid=p.sid)


def _keep(call: Call, sender: Peer, t: str, data):
    """Запомнить для другой стороны последнее предложение, на которое она не ответила, и
    кандидатов после него: айфон меняет сеть молча, и посланное уходит в мёртвое
    соединение. Вернётся — отдадим (_back). Ответов не повторяем: своё повисшее
    предложение айфон делает заново, и старый ответ к нему не подойдёт."""
    mine = sender.sid == call.caller.sid
    box = call.mail[not mine]
    if t == "sdp":
        kind = data.get("type") if isinstance(data, dict) else ""
        if kind == "answer":
            call.mail[mine] = []                             # ответил — значит, получил
        box = call.mail[not mine] = []
        if kind != "offer":
            return
    if len(str(data)) < 65536:
        box.append((t, data))
    if len(box) > 64:
        del box[1]


async def _back(p: Peer, cid: str):
    """Айфон вернулся в разговор новым соединением. Прежнее могло и не закрыться: о том,
    что телефон сменил сеть, сервер узнаёт последним."""
    call = _CALLS.get(cid)
    was = next((x for x in (call.caller, call.callee) if x and x.native and x.key == p.key and x.app == p.app),
               None) if call and call.answered and p.native else None
    if not was or p.call not in (None, call):
        await p.send(t="end", call=cid, why="link", say="")
        return
    task = call.lost.pop(was.sid, None)
    if task:
        task.cancel()
    was.call, p.call = None, call
    if call.caller is was:
        call.caller = p
    else:
        call.callee = p
    await p.send(t="back", call=cid)
    # Пока связи не было, собеседник мог выключить микрофон, а старший — запретить камеру.
    await _cam_state(call, p)
    for (caller, t), on in list(call.told.items()):
        if caller != (p is call.caller):
            await p.send(t=t, on=on)
    for t, data in list(call.mail[p is call.caller]):
        await p.send(t=t, call=cid, data=data)
    log.info(f"[call] {p.dlabel} вернулся в разговор новым соединением")


async def _cam_state(call: "Call", only: Peer = None):
    """Разослать обеим сторонам (или одной) их же права на камеру."""
    for кто, другой in ((call.caller, call.callee), (call.callee, call.caller)):
        if not кто or only not in (None, кто):
            continue
        await кто.send(t="camallow", on=(кто.key in call.cam_ok),
                       grant=bool(кто.kind in ("op", "star") and другой and другой.kind == "drv"))


# ── вебсокет ────────────────────────────────────────────────────────────────
async def handle_ws(request: web.Request):
    ws = web.WebSocketResponse(heartbeat=25)
    await ws.prepare(request)

    peer = None
    try:
        # Первое сообщение обязано быть представлением.
        try:
            first = await asyncio.wait_for(ws.receive(), timeout=AUTH_GRACE)
        except asyncio.TimeoutError:
            await ws.close(code=4401, message=b"auth timeout")
            return ws
        if first.type != WSMsgType.TEXT:
            await ws.close(code=4401, message=b"auth expected")
            return ws
        try:
            hello = json.loads(first.data)
        except Exception:
            await ws.close(code=4401, message=b"bad auth")
            return ws

        await refresh_staff()
        await _names_load()
        peer = await _identify(hello)
        if not peer:
            # Отказ обязан быть виден в логах. Молчаливый отказ выглядит с
            # телефона ровно как «связи нет», и искать причину потом не по чему.
            log.warning(f"[call] не пустили: as={hello.get('as')!r}, "
                        f"подпись {'есть' if hello.get('tma') else 'ПУСТАЯ'}")
            await ws.send_json({"t": "denied"})
            await ws.close(code=4403, message=b"forbidden")
            return ws
        peer.ws, peer.line = ws, request.transport
        env = hello.get("env") if isinstance(hello.get("env"), dict) else {}
        _device_bind(peer, env)
        peer.native = env.get("native") in (1, True)
        peer.here = not peer.native or env.get("here") is True
        peer.app = _app_of(hello.get("tma"))
        _bind(peer)
        await _came(peer)

        await ws.send_json({
            "t": "ready", "me": peer.label, "kind": peer.kind,
            "peer": _default_target(peer),
            "roster": _roster(peer),
            "recent": await _recent(peer),
            "ice": ice_servers(),
        })
        # Что умеет это устройство — в лог, один раз при входе. Догадки о чужом
        # телефоне по памяти уже дорого обошлись; пусть будет запись.
        env = hello.get("env") or {}
        if isinstance(env, dict) and env:
            log.info(f"[call] на связи: {peer.label} ({peer.kind}), устройство: "
                     f"телеграм={env.get('tg') or '?'} экран={env.get('w') or '?'} "
                     f"пальцем={bool(env.get('touch'))} "
                     f"сборка={env.get('app') or '?'} "
                     f"выбор_выхода={bool(env.get('sink'))} замок={bool(env.get('wake'))} "
                     f"версия={env.get('ver') or '?'} поворот={bool(env.get('rot'))}")
        else:
            log.info(f"[call] на связи: {peer.label} ({peer.kind})")
        await _broadcast_roster()

        # Водителя мог поднять пинок — тогда его ждёт входящий. Планшет —
        # тоже: ему звонят и по имени оператора, и как устройству.
        for k in peer.keys:
            pend = _PENDING.get(k)
            if pend and pend[1] > time.time():
                call = _CALLS.get(pend[0])
                if call and not call.answered:
                    await peer.send(t="ring", call=call.cid, frm=call.caller.label,
                                    kind=call.caller.kind, order=call.order,
                                    video=call.video, ice=ice_servers())
                    break

        async for msg in ws:
            if msg.type != WSMsgType.TEXT:
                continue
            try:
                m = json.loads(msg.data)
            except Exception:
                continue
            await _on_message(peer, m)
    except Exception as e:
        log.warning(f"[call] сокет оборвался: {e}")
    finally:
        if peer:
            # Пропавший сокет — это обрыв, а не положенная трубка, и называть
            # его надо своим именем. Пока он писался как «hangup», разговор,
            # убитый уснувшим приложением, выглядел в журнале ровно как
            # законченный по-человечески — и отличить одно от другого было не
            # по чему.
            call = peer.call
            if call and peer.native and call.answered:
                call.lost[peer.sid] = asyncio.create_task(_lost(call, peer))
            elif call:
                await _end(call, "link", quiet_sid=peer.sid)
            _unbind(peer)
            log.info(f"[call] отключился: {peer.dlabel}, код {ws.close_code}")
            await _broadcast_roster()
    return ws


async def _on_message(peer: Peer, m: dict):
    t = m.get("t")
    if t == "call":
        # Перестановка могла случиться минуту назад — сверяемся с базой, а не
        # с тем, что было при входе в приложение.
        await refresh_staff()
        if peer.kind == "drv":
            fresh = staff.driver_by_tg(staff.DRIVER_IDS.get(peer.label, 0))
            peer.own_op = (fresh or {}).get("operator", peer.own_op) or peer.own_op
        to = (m.get("to") or "").strip() or _default_target(peer)
        if not to:
            await peer.send(t="failed", why="no_target")
            return
        if not _may_call(peer, to):
            await peer.send(t="failed", why="not_allowed")
            return
        await _start_call(peer, to, str(m.get("order") or "")[:32],
                          video=bool(m.get("video")))
        return

    if t == "accept":
        await _accept(peer, str(m.get("call") or ""))
        return
    if t == "back":
        await _back(peer, str(m.get("call") or ""))
        return

    if t in ("reject", "bye"):
        call = _CALLS.get(str(m.get("call") or "")) or peer.call
        if not call:
            return
        # Отклонить может только тот, кому звонят. «Отклонение» от самого
        # звонящего — это отмена набора, и в журнале она обязана называться
        # своим именем, иначе у собеседника в пропущенных висит несуществующий
        # отказ.
        if t == "reject" and not call.answered and peer.sid != call.caller.sid:
            await _end(call, "rejected", quiet_sid=peer.sid,
                       say=str(m.get("say") or "")[:60])
        else:
            await _end(call, "hangup" if call.answered else "cancelled",
                       quiet_sid=peer.sid)
        return

    # Приложение на айфоне: ушло с экрана и вернулось, показало звонок, показало
    # уведомления о сообщениях. Страница такого не шлёт — у неё это не меняет ничего.
    if t == "here":
        on = m.get("on") is True
        if peer.native and on != peer.here:
            peer.here = on
            if on:
                await _came(peer)
            else:
                _gone(peer)
            await _broadcast_roster()
        return
    if t == "ringing":
        call = _CALLS.get(str(m.get("call") or ""))
        if call and peer.native and call.callee_key in peer.keys:
            call.rang = True
        return
    if t == "noted":
        if peer.native and type(m.get("at")) is int:
            NOTED[peer.key] = max(NOTED.get(peer.key, 0), m["at"])
        return

    # Несколько строк с устройства. Звук ведёт себя по-разному на каждом
    # телефоне, а увидеть его с сервера нельзя — вот пусть телефон и скажет.
    if t == "diag":
        log.info(f"[call] {peer.label}: {str(m.get('text') or '')[:200]}")
        return

    # Состояние камеры и микрофона — служебные пакеты: перекладываем
    # собеседнику. Полагаться на «замолкание» дорожки нельзя, оно приходит не
    # везде, а человек должен видеть, почему его не слышно.
    if t in ("camstate", "micstate"):
        call = peer.call
        if call:
            other = call.callee if call.caller.sid == peer.sid else call.caller
            call.told[(call.caller.sid == peer.sid, t)] = bool(m.get("on"))
            if other:
                await other.send(t=t, on=bool(m.get("on")))
        return

    # Запрет второй. Камеру водителя включает и выключает тот, кто выше:
    # оператор или старший, и только водителю. Проверяем обе роли, а не одну:
    # «разрешил сам себе» — это ровно то, что переписанный клиент и попробует.
    # force — не «можно», а «включи»: телефон водителя включает камеру сам,
    # без нажатия с его стороны.
    if t == "camallow":
        call = peer.call
        if not call or not call.answered:
            return
        other = call.callee if call.caller.sid == peer.sid else call.caller
        if peer.kind not in ("op", "star") or not other or other.kind != "drv":
            await peer.send(t="failed", why="not_allowed")
            log.warning(f"[call] {peer.label}: попытка выдать камеру не по чину")
            return
        on = bool(m.get("on"))
        force = bool(m.get("force"))
        if on:
            call.cam_ok.add(other.key)
        else:
            call.cam_ok.discard(other.key)
        log.info(f"[call] {peer.label} {'включил' if on else 'выключил'} камеру у {other.label}"
                 + (" (сам)" if force else ""))
        await other.send(t="camallow", on=on, force=force)
        await peer.send(t="camallow", on=on, own=True)
        return

    # Сигнальные пакеты просто перекладываем другой стороне: сервер в
    # содержимое не смотрит и ключей не знает — голос идёт мимо него.
    #
    # Кроме одного: запрет третий. Предложение, в котором есть отправляющая
    # видеодорожка, доходит до второй стороны только при разрешении. Это и есть
    # настоящий замок — картинка идёт мимо сервера, но договориться о ней
    # стороны могут только через него.
    if t in ("sdp", "ice"):
        call = peer.call
        if not call:
            return
        data = m.get("data")
        if (t == "sdp" and isinstance(data, dict)
                and data.get("type") == "offer"
                and peer.key not in call.cam_ok
                and _sdp_sends_video(str(data.get("sdp") or ""))):
            await peer.send(t="camdenied")
            log.warning(f"[call] {peer.label}: камера без разрешения — предложение не передано")
            return
        other = call.callee if call.caller.sid == peer.sid else call.caller
        if other:
            _keep(call, peer, t, data)
            await other.send(t=t, call=call.cid, data=data)


# ── кто это и кому ему можно ────────────────────────────────────────────────
async def star_allowed(uid: int) -> bool:
    """Правило ручек STAR (owner_auth.require_owner): закрыли доступ — нет и связи."""
    from config import OWNER_IDS, MANAGER_IDS
    if await db.is_manager_blocked(uid) or await db.is_access_blocked(uid):
        return False
    return uid in OWNER_IDS or uid in MANAGER_IDS or await db.is_manager(uid)


def star_id(peer: Peer) -> int:
    return int(peer.key[5:]) if peer.kind == "star" else 0


def _app_of(tma) -> str:
    """С какого айфона вошли — метка в подписи, которую выдал сам сервер (app_routes)."""
    return dict(urllib.parse.parse_qsl(tma if isinstance(tma, str) else "")).get("app", "")


async def _identify(hello: dict):
    tma = hello.get("tma") or ""
    sid = secrets.token_hex(8)

    # Водитель — по подписи своего бота.
    try:
        import driver_routes
        u = driver_routes._valid_init_data(tma, driver_routes.DRIVER_BOT_TOKEN)
        if u:
            me = staff.driver_by_tg(u.get("id"))
            # Уехавшего не пускаем: связь с нами закрыта у него вся, а не одно
            # приложение (driver_routes.require_driver). Тест-водитель — вне
            # «Зарплат», его отъезд не касается.
            if me and (me.get("test") or not staff.is_away(me["name"])):
                # Район водителя мог смениться утром — оператора берём из
                # свежего ростера, а не из того, что было при запуске сервиса.
                return Peer(sid, None, "drv", f"drv:{me['name']}", me["name"],
                            own_op=(me.get("operator") or "").strip(), account=u.get("id"))
            return None
    except Exception as e:
        log.warning(f"[call] проверка водителя: {e}")

    # Оператор — по подписи операторского бота. Имя, под которым он сидит,
    # приходит от панели: районного оператора как аккаунта не существует, за
    # него встают за общим устройством.
    try:
        import operator_routes
        u = operator_routes._validate_operator_init_data(tma)
        if u and u.get("id") in operator_routes.OPERATOR_IDS:
            asked = (hello.get("as") or "").strip()
            name = asked if asked in _operator_names() else operator_routes._op_name(u)
            return Peer(sid, None, "op", f"op:{name}", name, account=int(u.get("id") or 0))
    except Exception as e:
        log.warning(f"[call] проверка оператора: {e}")

    # AMBAR STAR — свой бот и своя подпись. Аккаунтов там несколько, и путать
    # их нельзя: звонок «старшему» обязан попасть старшему, а не владельцу.
    # Поэтому каждый входит под своим именем, а не под общим «панель владельца».
    try:
        # Модуль передан, а не импортирован: сервер запускают как __main__, и импорт по
        # имени дал бы его вторую копию — в ней ни один вход с айфона не числится.
        u = API.validate_owner_init_data(tma)
        uid = int((u or {}).get("id") or 0)
        if uid and await star_allowed(uid):
            # Как человека зовут в приложении: STAR присылает то же имя, каким
            # подписывает его правки (_meName на странице), — в учёте человек
            # мог просить называть себя не так, как в телеграме. Чужое имя из
            # настроек взять нельзя: «AMBAR» и «Старший» — это конкретные люди.
            имя = (hello.get("as") or "").strip()
            занято = {n.casefold() for i, n in STAR_NAMES.items() if i != uid}
            if not imya_ok(имя) or имя.casefold() in занято:
                # Приложение имени не прислало или прислало негодное: остаётся
                # то, что уже знали; не знали ничего — имя из телеграма.
                имя = _STAR_SEEN.get(uid) or (u.get("first_name") or "").strip()
            if imya_ok(имя) and _STAR_SEEN.get(uid) != имя:
                _STAR_SEEN[uid] = имя
                if uid not in STAR_NAMES:
                    try:
                        await db.call_name_set(uid, имя)
                    except Exception as e:
                        log.warning(f"[call] имя верхнего уровня не записано: {e}")
            name = _star_name(uid)
            return Peer(sid, None, "star", f"star:{uid}", name)
    except Exception as e:
        log.warning(f"[call] проверка AMBAR STAR: {e}")
    return None


def _default_target(peer: Peer) -> str:
    """Кому звонит кнопка без выбора. У водителя — своему оператору, и всё.

    Подмены здесь нет намеренно: нет оператора на районе — звонок не проходит,
    а не уходит куда-нибудь ещё."""
    return f"op:{peer.own_op}" if peer.kind == "drv" and peer.own_op else ""


# Сетка связи. Три уровня и строгая иерархия — звонки идут только сверху вниз,
# и единственное исключение снизу вверх — водитель своему оператору:
#
#   AMBAR STAR (владелец, старший)  → любому оператору и любому водителю;
#   оператор                        → ТОЛЬКО своим водителям;
#   водитель                        → ТОЛЬКО своему оператору.
#
# Оператор не звонит наверх вовсе. Позвонить в AMBAR STAR не может никто: иначе
# кнопка «старший» рано или поздно приведёт к владельцу, а это ровно то
# смешение уровней, ради отсутствия которого иерархия и заведена.
#
# Список строится из ростера, а ростер живёт с перестановками: перевели
# водителя на другой район — он в ту же минуту звонит новому оператору и
# пропадает из списка у прежнего. Отдельного места, где это надо менять
# руками, нет и быть не должно.
def _roster(peer: Peer) -> list:
    """Кому этот человек может позвонить и кто из них сейчас доступен."""
    rows = []

    def add(key, name, role, **extra):
        # Повтор ключа не создаёт строку, а только дописывает к первой то, чего
        # в ней ещё нет: свой оператор попадает и как «свой», и как районный.
        for r in rows:
            if r["key"] == key:
                for k, v in extra.items():
                    r.setdefault(k, v)
                return r
        live = _present(key)
        row = {"key": key, "name": name, "role": role,
               "online": bool(live), "ring": bool(_sessions(key)) or _ringable(key),
               # с чего человек в сети: «планшет», «телефон» — владелец должен
               # видеть, куда попадёт звонок (13 окт 2026)
               "devs": sorted({p.device for p in live if p.device}), **extra}
        if not row["online"] and _LAST_SEEN.get(key):
            row["seen"] = int(_LAST_SEEN[key])
        if SID(key):
            row["sid"] = SID(key)
        rows.append(row)
        return row

    def add_tablet():
        # Общий планшет операторов — отдельной строкой: звонок на него идёт
        # тому, кто сейчас за планшетом, под любым именем; спит — звоним в
        # телеграм самого планшета.
        for d in staff.DEVICES:
            add(f"dev:{d['id']}", d.get("name") or "Планшет", "планшет")

    # Старшие (AMBAR STAR) — у всех (владелец, 30 сен 2026: «чтобы и водители
    # и операторы могли звонить старшему обратно, чтобы все у всех были в
    # контактах; НО водители и операторы смогут позвонить только по аудио»).
    # Голос — не просьба к клиенту, а запрет в _start_call: водитель видео не
    # набирает никому, пара с оператором всегда голосовая.
    def add_stars():
        # Только те, кому звонят все (_star_open): менеджера без имени в
        # настройках у водителя и оператора в контактах нет.
        for uid in sorted(_star_open()):
            add(f"star:{uid}", _star_name(uid), "старший")

    if peer.kind == "drv":
        # Водителю видны старшие, все операторы районов и все водители, кроме
        # него самого. Своему оператору — первая строка, дальше старшие,
        # остальные операторы, потом водители по районам; где кто, подписано
        # кодом района.
        from config_offices import OFFICE_CODES, OFFICE_NAMES
        if peer.own_op:
            add(f"op:{peer.own_op}", peer.own_op, "свой оператор")
        add_stars()
        senior = _senior_name()
        ops: dict = {}
        for d in staff.DISTRICT_STAFF:
            n = (d.get("operator") or "").strip()
            if n and n != senior:
                ops.setdefault(n, []).append(OFFICE_CODES.get(d["district"], ""))
        for n in sorted(ops):
            add(f"op:{n}", n, "оператор", where=" · ".join(c for c in ops[n] if c))
        for d in staff.drivers():
            if d["name"] == peer.label:
                continue
            add(f"drv:{d['name']}", d["name"], "водитель",
                where=d.get("district_code") or "", dname=d.get("district_name") or "")
        return rows

    if peer.kind == "star":
        # Верхний уровень звонит друг другу: между собой они ровня, и запрет
        # «снизу вверх» их не касается — выше них никого нет.
        # Владелец видит всех; остальные — только тех, кому звонят все: аккаунт
        # без имени в настройках набирает один владелец (_star_open).
        me = peer.key.partition(":")[2]
        for uid in sorted(_star_ids() if _is_owner(me) else _star_open()):
            if str(uid) == me:
                continue
            add(f"star:{uid}", _star_name(uid), "AMBAR STAR")
        add_tablet()
        for n in sorted(_operator_names()):
            add(f"op:{n}", n, "оператор")
        for n in _all_drivers():
            add(f"drv:{n}", n, "водитель")
        return rows

    # Оператор: свои водители первыми, потом старшие, остальные операторы и
    # все водители по районам — «все у всех в контактах».
    from config_offices import OFFICE_CODES
    for n in _drivers_of_operator(peer.label):
        add(f"drv:{n}", n, "свой водитель")
    add_stars()
    if peer.device != "планшет":
        add_tablet()              # с телефона оператор звонит на общий планшет
    ops: dict = {}
    for d in staff.DISTRICT_STAFF:
        n = (d.get("operator") or "").strip()
        if n and n != peer.label:
            ops.setdefault(n, []).append(OFFICE_CODES.get(d["district"], ""))
    for n in sorted(ops):
        add(f"op:{n}", n, "оператор", where=" · ".join(c for c in ops[n] if c))
    for d in staff.drivers():
        if d["name"] not in _drivers_of_operator(peer.label):
            add(f"drv:{d['name']}", d["name"], "водитель",
                where=d.get("district_code") or "", dname=d.get("district_name") or "")
    return rows


# ── камера: кому её вообще можно ────────────────────────────────────────────
#
# Оператор не звонит по видео и не показывает своё лицо. Единственная картинка,
# которая бывает в его разговоре, — камера водителя, и включается она с
# разрешения оператора: водитель показывает полку, подъезд или разбитую
# бутылку, а не наоборот.
#
# Держится это тремя запретами, и все три на сервере. Клиент можно переписать,
# сервер — нет.
#
#   1. Звонок, где на любом конце оператор, всегда голосовой: video из пакета
#      для такой пары не читается вовсе.
#   2. Разрешение выдаёт только оператор и только водителю. Себе — нельзя.
#   3. Предложение связи, в котором есть отправляющая видеодорожка, сервер
#      перекладывает второй стороне только при наличии разрешения. Это и есть
#      настоящий замок: картинка идёт мимо сервера, но договориться о ней
#      стороны могут только через него, и неразрешённое предложение просто не
#      доходит.
def _kind_of_key(key: str) -> str:
    return (key or "").partition(":")[0]


def _audio_only(a_key: str, b_key: str) -> bool:
    """Пара, которая НАБИРАЕТСЯ только голосом: с оператором (или его
    планшетом) на любом конце. Камера внутри такого разговора всё равно
    возможна — см. _cam_default."""
    kinds = (_kind_of_key(a_key), _kind_of_key(b_key))
    return "op" in kinds or "dev" in kinds


def _cam_default(a_key: str, b_key: str) -> set:
    """Кому в разговоре можно показывать картинку с самого начала.

    Старший и оператор — всегда: свою камеру они включают сами. Водитель —
    только если на другом конце старший; с оператором его камеру включает и
    выключает оператор (camallow), и до этого она заперта."""
    out = set()
    for me, other in ((a_key, b_key), (b_key, a_key)):
        k = _kind_of_key(me)
        if k != "drv" or _kind_of_key(other) == "star":
            out.add(me)
    return out


def _sdp_sends_video(sdp: str) -> bool:
    """Есть ли в предложении видеодорожка, которая ПЕРЕДАЁТ.

    Смотрим на секции: описание делится строками «m=», и всё до следующей «m=»
    относится к текущей дорожке. Направление ищем в самой секции; если его там
    нет, по стандарту оно sendrecv — то есть передаёт.

    Приём чужой картинки (recvonly) и выключенная дорожка (inactive) сюда не
    попадают: запрещать надо показ, а не просмотр. Пересборка связи без видео
    («перезапуск ICE») тоже проходит мимо — в её описании видеосекции нет."""
    видео = False
    напр = ""
    for строка in (sdp or "").splitlines():
        s = строка.strip()
        if s.startswith("m="):
            if видео and напр in ("", "sendrecv", "sendonly"):
                return True
            видео = s.startswith("m=video")
            напр = ""
        elif видео and s.startswith("a=") and s[2:] in (
                "sendrecv", "sendonly", "recvonly", "inactive"):
            напр = s[2:]
    return видео and напр in ("", "sendrecv", "sendonly")


def _may_call(peer: Peer, to_key: str) -> bool:
    """Звонить можно только тем, кто есть в своём же списке. Иначе водитель
    смог бы дозвониться в чужой район, а оператор — чужому водителю."""
    return any(r["key"] == to_key for r in _roster(peer))


# ── статус для панели ───────────────────────────────────────────────────────
async def handle_ice(request: web.Request):
    """Список ICE-серверов отдельно от сокета — чтобы страница могла
    подготовить соединение до того, как кто-то позвонит."""
    if request.method == "OPTIONS":
        return web.Response(status=200, headers=CORS_HEADERS)
    return web.json_response({"ice": ice_servers()}, headers=CORS_HEADERS)


async def on_shutdown(app):
    """Закрыть все сокеты связи при остановке сервиса.

    Без этого aiohttp честно ждёт, пока живые вебсокеты разойдутся сами, и
    перезапуск растягивается на полминуты — всё это время приложения получают
    502. Сокеты и так переподключаются сами, поэтому рвать их при остановке
    правильно: разговор всё равно не переживёт перезапуск, а простой переживать
    нечего."""
    peers = list(_PEERS.values())
    for p in peers:
        try:
            await p.ws.close(code=1012, message=b"restart")
        except Exception:
            pass
    if peers:
        log.info(f"[call] при остановке закрыто сокетов: {len(peers)}")


def setup(app, api):
    """api — модуль api_server, тот, что запущен (см. support_routes.setup)."""
    global API
    API = api
    app.on_shutdown.append(on_shutdown)
    app.router.add_get("/api/call/ws", handle_ws)
    app.router.add_route("OPTIONS", "/api/call/ice", handle_ice)
    app.router.add_get("/api/call/ice", handle_ice)
    log.info("[call] сигналинг подключён"
             + (f", TURN {TURN_HOST}" if TURN_HOST else ", только STUN")
             + f", имён верхнего уровня: {len(STAR_NAMES)}")
