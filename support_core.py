"""Поддержка: одна служба записи и чтения на все переписки.

Писать в поддержку можно из приложения, в бот поддержки и в основной бот;
отвечают из панели оператора и реплаем в телеграме. До этого файла каждый из
входов сам дописывал сообщение в массив переписки, и у сообщения не было ни
номера, ни своего имени — только время. Отсюда росло почти всё, что в поддержке
ломалось: ответ оператора терялся, если клиент отправил своё сообщение в ту же
секунду; «прочитано» и «ждёт ответа» были одним флагом; править и скрывать было
нечего и нечем.

Здесь одно место, через которое переписка меняется:

* у сообщения есть имя (id) и номер в переписке (seq). Номер — это место в
  массиве плюс один: массив только растёт, поэтому номер не меняется и не
  зависит от того, кто дописал сообщение. Старые сообщения имени не имеют —
  им оно выводится из места («o17»), и ничего в базе для этого не трогается;
* любое изменение идёт одним условным обновлением документа: «длина массива
  та же, версия документа та же». Не совпало — перечитали и повторили. Двух
  одинаковых номеров, потерянной правки и двух победителей у «Взять» при этом
  не бывает, и транзакции не нужны;
* состояние переписки (кто ведёт, ждёт ли клиент ответа и с какого сообщения,
  решено ли) лежит рядом с ней и меняется той же операцией, что и сообщение;
* клиенту отдаётся не запись из базы, а собранный заново ответ из разрешённых
  полей (client_message): имени оператора, заметок и служебных строк в нём нет
  по построению, а не потому, что их вырезали.

Здесь нет ни HTTP, ни телеграма: только переписка. Ручки — support_routes.py.
"""
from __future__ import annotations

import asyncio
import hashlib
import re
import secrets
from collections import namedtuple
from datetime import datetime, timezone

from pymongo.errors import DuplicateKeyError

import db

CLIENT_TEXT_MAX = 1000
STAFF_TEXT_MAX = 3000
# Строка, которую verify_nag оставлял в переписке «от оператора». Клиенту она
# не предназначалась никогда; новые служебные записи помечаются явно (service),
# а старые узнаём по этому началу — другого признака у них нет.
SERVICE_PREFIX = "🤖 Автоматически:"

NEW, WORK, ANSWERED, DONE = "new", "in_progress", "waiting_customer", "resolved"
_CHANGES_KEEP = 400      # событий правки и скрытия на переписку
_REQS_KEEP = 40          # последних номеров запросов — для повтора без второго действия
_ID_RE = re.compile(r"^o(\d{1,7})$")


# ── отказы ───────────────────────────────────────────────────────────────────
class SupportError(Exception):
    """Отказ с кодом ответа. Ручка переводит его в json как есть."""
    status = 400
    code = "bad_request"

    def __init__(self, code: str | None = None, **extra):
        super().__init__(code or self.code)
        if code:
            self.code = code
        self.extra = extra


class Unavailable(SupportError):
    status, code = 503, "unavailable"


class Forbidden(SupportError):
    status, code = 403, "forbidden"


class NotFound(SupportError):
    status, code = 404, "not_found"


class Conflict(SupportError):
    status, code = 409, "conflict"


class TooLong(SupportError):
    status, code = 413, "too_long"


# ── мелочи ───────────────────────────────────────────────────────────────────
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def now_ms() -> int:
    return int(datetime.now(timezone.utc).timestamp() * 1000)


def ms_of(ts) -> int:
    """Время сообщения → миллисекунды эпохи. Нечитаемое — ноль, а не падение:
    по этому числу только сортируют и считают «ждёт N минут»."""
    try:
        d = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return int(d.timestamp() * 1000)
    except Exception:                                        # noqa: BLE001
        return 0


def new_id(prefix: str = "m") -> str:
    return prefix + secrets.token_hex(8)


def parts(key: str) -> tuple[int, str]:
    """Ключ переписки → (клиент, заказ). «123», «123_general» — общий вопрос."""
    head, _, tail = (key or "").partition("_")
    uid = int(head) if head.isdigit() else 0
    return uid, ("" if tail in ("", "general") else tail)


def client_principal(uid) -> str:
    return f"c:{int(uid)}"


def staff_sid(*, name: str = "", tg_id: int = 0) -> str:
    """Имя сотрудника в переписках. В панели человек — это имя, выбранное за
    планшетом (один вход на нескольких людей и один человек с двух устройств), в
    телеграме — его аккаунт. Имя непрозрачное и без точек: оно идёт в путь поля
    и на страницу, а номер телеграма на страницу идти не должен."""
    if name and name.strip():
        return "p" + hashlib.sha1(("name:" + name.strip().lower()).encode()).hexdigest()[:12]
    return "t" + hashlib.sha1(f"tg:{int(tg_id or 0)}".encode()).hexdigest()[:12]


def staff_principal(sid) -> str:
    return f"o:{sid}"


def _coll():
    d = db._db_or_none()
    if d is None:
        # Раньше запись при недоступной базе молча ничего не делала, а ручка
        # отвечала «ок»: человек видел своё сообщение отправленным, а его не было.
        raise Unavailable()
    return d.support_messages


def _req_key(*bits) -> str:
    return hashlib.sha1("|".join(str(b) for b in bits).encode()).hexdigest()[:14]


# ── сообщения ────────────────────────────────────────────────────────────────
def _is_service(m: dict) -> bool:
    return bool(m.get("service")) or m.get("role") == "system" or (
        m.get("role") == "operator" and str(m.get("text") or "").startswith(SERVICE_PREFIX))


def messages_of(doc: dict | None) -> list:
    """Сообщения переписки в общем виде: с именем, номером и версией.

    Копии, а не сами записи: вызывающий может править их как угодно."""
    if not doc:
        return []
    uid, _ = parts(doc.get("conv_key") or "")
    out = []
    for i, m in enumerate(doc.get("messages") or []):
        if not isinstance(m, dict):
            m = {}
        x = dict(m)
        x["seq"] = i + 1
        x["id"] = str(m.get("id") or f"o{i + 1}")
        x["type"] = m.get("type") or ("photo" if m.get("url") else "text")
        x["version"] = int(m.get("version") or 1)
        x["ts"] = str(m.get("ts") or "")
        if _is_service(m):
            x["service"] = True
        if not x.get("author") and m.get("role") == "user" and uid:
            # В переписке клиента «user» — это он сам, другого автора там быть
            # не может. У ответов оператора автора так не восстановить: в старых
            # записях есть только подпись, а подпись — не человек.
            x["author"] = client_principal(uid)
        out.append(x)
    return out


def find_msg(msgs: list, mid) -> tuple[int | None, dict | None]:
    mid = str(mid or "")
    if not mid:
        return None, None
    for i, m in enumerate(msgs):
        if m["id"] == mid:
            return i, m
    return None, None


def is_public(m: dict) -> bool:
    """То, что вообще бывает видно клиенту: реплики людей, без служебных строк."""
    return m.get("role") in ("user", "operator") and not _is_service(m) \
        and (m.get("type") or "text") in ("text", "photo", "voice")


def client_sees(m: dict) -> bool:
    return is_public(m) and m.get("client_hidden_at") is None


def preview_of(m: dict | None) -> str:
    """Строка предпросмотра для сотрудников."""
    if not m:
        return ""
    if m.get("type") == "voice":
        return "Голосовое сообщение"
    return (m.get("text") or m.get("caption")
            or ("Фото" if m.get("type") == "photo" else ""))[:120]


def attachment_of(m: dict) -> str:
    """Имя вложения. У новых оно своё, у старых фото — из имени файла."""
    if m.get("attachment_id"):
        return str(m["attachment_id"])
    url = str(m.get("url") or "")
    mm = re.match(r"^/uploads/support/([0-9a-zA-Z]{6,40})\.([a-z0-9]{2,5})$", url)
    return f"u-{mm.group(1)}-{mm.group(2)}" if mm else ""


# ── состояние переписки ──────────────────────────────────────────────────────
_STATE_KEYS = ("uid", "order_id", "n", "pn", "last_ts", "last_ms", "last_role", "last_text",
               "last_type", "last_voice_ms", "last_hidden", "last_by", "last_author", "last_public_at",
               "status", "assignee",
               "waiting_since", "waiting_ms", "waiting_start_seq", "last_inbound_seq",
               "resolved_at", "resolution_id", "rating", "change_cursor", "callback",
               "tg_issue", "alert_seq", "reopened", "channel")


def _summary(msgs: list) -> dict:
    """Сводка для списков. Считается по репликам людей: служебная строка не
    поднимает переписку в очереди и не становится её последним словом, а
    переписка из одних служебных строк в очередь не попадает вовсе (pn = 0)."""
    pub = [m for m in msgs if is_public(m)]
    last = pub[-1] if pub else None
    return {
        "n": len(msgs),
        "pn": len(pub),
        "last_ts": last["ts"] if last else "",
        "last_ms": ms_of(last["ts"]) if last else 0,
        "last_role": (last or {}).get("role", ""),
        "last_text": preview_of(last),
        "last_type": (last or {}).get("type", ""),
        # Длина записи, если последнее слово — голосовое: строка очереди пишет её ту же,
        # что стоит в самой переписке, а не «0:00».
        "last_voice_ms": int(last.get("duration_ms") or 0) if last and last.get("type") == "voice" else 0,
        "last_hidden": bool(last and last.get("client_hidden_at")),
        # Чьё последнее слово, если оно за сотрудником: строка очереди подписывает
        # его так же, как сама переписка, — «Вы» или имя коллеги.
        "last_by": str((last or {}).get("by") or "") if last and last.get("role") == "operator" else "",
        "last_author": str((last or {}).get("author") or "") if last and last.get("role") == "operator" else "",
        "last_public_at": last["ts"] if last else "",
    }


def _legacy_state(doc: dict | None, key: str) -> dict:
    """Состояние переписки, у которой его ещё нет: выводим из неё самой.

    Правило «ждёт ответа» — прежнее, панельное: последнее слово за клиентом,
    оператор его не открывал, и ему не больше суток. Иначе после выкладки в
    «Ждут» всплыли бы сотни давних «спасибо», а владельцам ушла бы пачка
    напоминаний о них."""
    msgs = messages_of(doc)
    uid, oid = parts(key)
    st = _summary(msgs)
    st.update(uid=uid, order_id=oid, assignee=None, resolved_at=None, resolution_id=None,
              rating=None, change_cursor=0, callback=None, tg_issue=False, reopened=0,
              waiting_since=None, waiting_ms=None, waiting_start_seq=None, alert_seq=None,
              channel=(doc or {}).get("channel") or "")
    people = [m for m in msgs if is_public(m)]
    inbound = [m for m in people if m["role"] == "user"]
    st["last_inbound_seq"] = inbound[-1]["seq"] if inbound else 0
    seen = str((doc or {}).get("seen_operator") or "")
    read_staff = 0
    for m in msgs:
        if seen and m["ts"] <= seen:
            read_staff = m["seq"]
    last = people[-1] if people else None
    now_ms = int(datetime.now(timezone.utc).timestamp() * 1000)
    fresh = bool(last and last["role"] == "user" and last["ts"] > seen)
    if fresh and now_ms - ms_of(last["ts"]) <= 24 * 3600 * 1000:
        # Ждут с первого вопроса после последнего ответа, а не с последнего.
        start = last
        for m in reversed(people):
            if m["role"] != "user":
                break
            start = m
        st.update(status=NEW, waiting_since=start["ts"], waiting_ms=ms_of(start["ts"]),
                  waiting_start_seq=start["seq"],
                  # О том, что уже ждало до выкладки, владельцам не напоминаем.
                  alert_seq=start["seq"])
    elif last and last["role"] == "operator":
        st["status"] = ANSWERED
    else:
        st["status"] = DONE if people else NEW
    # Отметки, поставленные уже новыми ручками, пока переписка ждала состояния.
    old = (doc or {}).get("read")
    st["read"] = {**(old if isinstance(old, dict) else {}), "staff": read_staff}
    return st


def state_of(doc: dict | None, key: str = "") -> dict:
    """Действующее состояние: записанное, а у старой переписки — выведенное."""
    key = key or (doc or {}).get("conv_key") or ""
    if doc and doc.get("v") == 2:
        st = {k: doc.get(k) for k in _STATE_KEYS}
        st["read"] = dict(doc.get("read") or {})
        if st.get("uid") is None:
            st["uid"], st["order_id"] = parts(key)
        st["change_cursor"] = int(st.get("change_cursor") or 0)
        st["n"] = len(doc.get("messages") or []) if "messages" in doc else int(st.get("n") or 0)
        return st
    return _legacy_state(doc, key)


def _flat(st: dict) -> dict:
    """Состояние → поля для $set. read — по листьям: целиком его ставить нельзя,
    рядом в той же операции может меняться отметка другого читателя."""
    out = {"v": 2}
    for k in _STATE_KEYS:
        if k in st:
            out[k] = st[k]
    for who, seq in (st.get("read") or {}).items():
        if isinstance(seq, dict):
            for sub, v in seq.items():
                out[f"read.{who}.{sub}"] = v
        else:
            out[f"read.{who}"] = seq
    return out


async def _mutate(key: str, build, tries: int = 8):
    """Одно изменение переписки: прочитали → решили → записали при условии, что
    за это время переписка не изменилась. Изменилась — повторяем с начала.

    build(doc) возвращает (обновление | None, итог). None — менять нечего
    (повтор запроса, отказ уже выражен исключением)."""
    c = _coll()
    for attempt in range(tries):
        doc = await c.find_one({"conv_key": key}, {"_id": 0})
        upd, result = build(doc)
        if upd is None:
            return result
        n = len((doc or {}).get("messages") or [])
        filt = {"conv_key": key, f"messages.{n}": {"$exists": False}}
        if n:
            filt[f"messages.{n - 1}"] = {"$exists": True}
        rev = (doc or {}).get("revision")
        filt["revision"] = rev if rev is not None else {"$exists": False}
        sets = upd.setdefault("$set", {})
        sets["revision"] = int(rev or 0) + 1
        if not doc or doc.get("v") != 2:
            for k, v in _flat(_legacy_state(doc, key)).items():
                sets.setdefault(k, v)
        try:
            res = await c.update_one(filt, upd, upsert=doc is None)
        except DuplicateKeyError:
            continue
        if res.matched_count or getattr(res, "upserted_id", None) is not None:
            return result
        await asyncio.sleep(0.01 * (attempt + 1))
    raise Conflict("busy")


def _reqs(doc: dict | None, rk: str) -> tuple[bool, list]:
    """Был ли уже такой запрос, и список номеров с ним вместе."""
    old = list((doc or {}).get("reqs") or [])
    if not rk:
        return False, old
    return rk in old, (old + [rk])[-_REQS_KEEP:]


def _push_change(doc: dict | None, sets: dict, event: dict) -> dict:
    """Событие в журнал правок. Возвращает кусок обновления."""
    old = list((doc or {}).get("changes") or [])
    if len(old) >= _CHANGES_KEEP:
        sets["changes"] = (old + [event])[-_CHANGES_KEEP // 2:]
        return {}
    return {"$push": {"changes": event}}


# ── запись сообщения ─────────────────────────────────────────────────────────
def _same(a: dict, b: dict) -> bool:
    if (a.get("type") or "text") != (b.get("type") or "text"):
        return False
    if a.get("digest") or b.get("digest"):
        return a.get("digest") == b.get("digest")
    return (a.get("text") or a.get("caption") or "").strip() == \
           (b.get("text") or b.get("caption") or "").strip()


def _first_inbound_after(msgs: list, seq: int) -> dict | None:
    for m in msgs:
        if m["seq"] > seq and m.get("role") == "user" and is_public(m):
            return m
    return None


# Итог записи: само сообщение, создано ли оно этим вызовом, состояние переписки
# после него и все её сообщения (чтобы собрать ответ, не читая базу второй раз).
Appended = namedtuple("Appended", "msg created state msgs")


async def append(key: str, msg: dict, *, author: str = "", cmid: str = "",
                 reply_to_id: str = "", reply_to_ts: str = "", through: int | None = None,
                 claim: dict | None = None, job: dict | None = None,
                 channel: str = "", lang: str = "") -> Appended:
    """Дописать сообщение.

    Сюда приходят все входы: приложение, оба бота, панель, напоминания. Повтор
    с тем же cmid от того же автора нового сообщения не создаёт — возвращается
    прежнее; с тем же cmid, но другим содержимым — отказ.

    through — по какое сообщение клиента оператор видел переписку, когда
    отвечал. Если клиент успел дописать, вопрос остаётся ждать ответа.
    claim — {id, name} оператора: отвечающий становится ведущим, если ведущего нет.
    job — задание на рассылку, кладётся той же операцией, что и сообщение."""
    uid, _oid = parts(key)
    if not uid:
        raise SupportError("bad_key")
    role = msg.get("role") or "user"
    cmid = str(cmid or msg.get("client_msg_id") or "")[:128]
    author = author or msg.get("author") or (client_principal(uid) if role == "user" else "")

    def build(doc):
        msgs = messages_of(doc)
        st = state_of(doc, key)
        if cmid:
            for m in msgs:
                if m.get("client_msg_id") == cmid and m.get("author") == author:
                    if _same(m, msg):
                        return None, Appended(m, False, st, msgs)
                    raise Conflict("client_msg_id")
        n = len(msgs)
        seq = n + 1
        new = {k: v for k, v in msg.items() if v is not None}
        new.update(id=new_id(), seq=seq, role=role, version=1,
                   ts=str(msg.get("ts") or now_iso()))
        new["type"] = msg.get("type") or ("photo" if msg.get("url") else "text")
        if author:
            new["author"] = author
        if cmid:
            new["client_msg_id"] = cmid
        # Цитата: только по сообщению из этой же переписки, которое пишущему видно.
        target = None
        if reply_to_id:
            _i, target = find_msg(msgs, reply_to_id)
        elif reply_to_ts:
            target = next((m for m in msgs if m["ts"] == reply_to_ts), None)
        if target is not None:
            ok = client_sees(target) if role == "user" else is_public(target)
            if ok:
                new["reply_to_id"] = target["id"]
                # Цитата теперь — ссылка на сообщение; текстовая копия не нужна.
                new.pop("reply_to_text", None)
                new.pop("reply_to_role", None)
        elif reply_to_id:
            raise SupportError("bad_reply")
        service = _is_service(new)
        sets = {}
        st = dict(st)
        st["read"] = dict(st.get("read") or {})
        if role == "user" and not service:
            st["last_inbound_seq"] = seq
            if not st.get("waiting_since"):
                st.update(waiting_since=new["ts"], waiting_ms=ms_of(new["ts"]),
                          waiting_start_seq=seq)
            if st.get("status") == DONE:
                st["reopened"] = int(st.get("reopened") or 0) + 1
                st.update(resolved_at=None, resolution_id=None, rating=None)
            st["status"] = WORK if st.get("assignee") else NEW
        elif role == "operator" and not service:
            if claim and not st.get("assignee"):
                st["assignee"] = {"id": str(claim["id"]), "name": str(claim.get("name") or "")}
            thr = st.get("last_inbound_seq") or 0 if through is None else max(0, min(int(through), n))
            new["through"] = thr
            if thr >= int(st.get("last_inbound_seq") or 0):
                st.update(waiting_since=None, waiting_ms=None, waiting_start_seq=None,
                          status=ANSWERED)
            else:
                nxt = _first_inbound_after(msgs, thr)
                if nxt:
                    st.update(waiting_since=nxt["ts"], waiting_ms=ms_of(nxt["ts"]),
                              waiting_start_seq=nxt["seq"])
                st["status"] = WORK if st.get("assignee") else NEW
            if st.get("status") == ANSWERED and st.get("resolved_at"):
                st.update(resolved_at=None, resolution_id=None, rating=None)
            # Клиенту «непрочитанное» считается с первого ответа после выкладки:
            # всё, что было до него, он уже видел или увидит без значка.
            if "client" not in st["read"]:
                st["read"]["client"] = n
                sets["read.client"] = n
        if channel:
            st["channel"] = channel
        st.update(_summary(msgs + [new]))
        for k in _STATE_KEYS:
            if k != "channel" or channel:
                sets[k] = st.get(k)
        sets["v"] = 2
        if lang in ("ru", "en"):
            sets["lang"] = lang
        upd = {"$push": {"messages": new}, "$set": sets}
        if job:
            upd["$push"]["jobs"] = {**job, "mid": new["id"], "at": new["ts"]}
        if new["type"] == "voice" and new.get("transcript_status") == "pending":
            upd["$push"]["stt"] = new["id"]
        shown = dict(new)
        if service:
            shown["service"] = True
        return upd, Appended(shown, True, st, msgs + [shown])

    return await _mutate(key, build)


# ── правка ───────────────────────────────────────────────────────────────────
async def edit(key: str, mid: str, *, principal: str, text: str, expected_version,
               request_id: str = "", staff_id: str = "", limit: int = 0) -> tuple[dict, dict]:
    """Изменить текст своего сообщения (у фото — подпись). → (сообщение, состояние).

    Прежний текст уходит в историю той же операцией, что и новый встаёт на место:
    правки без следа не бывает. Время, номер, ожидание, непрочитанное и место в
    очереди правка не трогает."""
    staff = principal.startswith("o:")
    # limit — только для правок, пришедших из телеграма: там сообщение длиннее.
    limit = limit or (STAFF_TEXT_MAX if staff else CLIENT_TEXT_MAX)
    body = (text or "").strip() if isinstance(text, str) else None
    rk = _req_key(principal, "edit", mid, request_id) if request_id else ""

    def build(doc):
        if not doc:
            raise NotFound()
        msgs = messages_of(doc)
        st = state_of(doc, key)
        i, m = find_msg(msgs, mid)
        if m is None or not is_public(m) or (not staff and not client_sees(m)):
            raise NotFound()
        if m.get("author") != principal:
            raise Forbidden("not_author")
        seen, reqs = _reqs(doc, rk)
        if seen:
            return None, (m, st)
        if m["type"] == "voice":
            raise Forbidden("voice")
        if staff and str((st.get("assignee") or {}).get("id") or "") != str(staff_id):
            raise Forbidden("not_assignee")
        try:
            want = int(expected_version)
        except (TypeError, ValueError):
            raise SupportError("bad_version")
        if want != m["version"]:
            raise Conflict("version", version=m["version"])
        if body is None:
            raise SupportError("empty")
        field = "caption" if m["type"] == "photo" else "text"
        if not body and field == "text":
            raise SupportError("empty")
        if len(body) > limit:
            raise TooLong(limit=limit)
        before = str(m.get(field) or "")
        if body == before.strip():
            return None, (m, st)
        now = now_iso()
        cc = int(st.get("change_cursor") or 0) + 1
        sets = {f"messages.{i}.{field}": body, f"messages.{i}.version": m["version"] + 1,
                f"messages.{i}.edited_at": now, "change_cursor": cc, "reqs": reqs}
        new = dict(m)
        new.update({field: body, "version": m["version"] + 1, "edited_at": now})
        pub = [x for x in msgs if is_public(x)]
        if pub and pub[-1]["id"] == m["id"]:
            sets["last_text"] = preview_of(new)
        upd = {"$set": sets,
               "$push": {"hist": {"mid": m["id"], "v": m["version"], "text": before,
                                  "at": m.get("edited_at") or m["ts"]}}}
        more = _push_change(doc, sets, {"type": "message_edited", "message_id": m["id"],
                                        "cursor": cc, "at": now})
        upd["$push"].update(more.get("$push") or {})
        st = dict(st, change_cursor=cc)
        return upd, (new, st)

    return await _mutate(key, build)


async def history(key: str, mid: str) -> list:
    """Версии сообщения, от исходной к нынешней. Только для сотрудников."""
    doc = await _coll().find_one({"conv_key": key}, {"_id": 0, "messages": 1, "hist": 1,
                                                    "conv_key": 1})
    msgs = messages_of(doc)
    _i, m = find_msg(msgs, mid)
    if m is None or not is_public(m):
        raise NotFound()
    field = "caption" if m["type"] == "photo" else "text"
    out = [{"version": int(h.get("v") or 0), "text": str(h.get("text") or ""),
            "at": str(h.get("at") or "")}
           for h in (doc.get("hist") or []) if str(h.get("mid")) == m["id"]]
    out.sort(key=lambda v: v["version"])
    out.append({"version": m["version"], "text": str(m.get(field) or ""),
                "at": m.get("edited_at") or m["ts"]})
    return out


# ── «Удалить из чата» ────────────────────────────────────────────────────────
def can_hide(m: dict, principal: str) -> bool:
    return (m.get("client_hidden_at") is None and m.get("role") == "user"
            and is_public(m) and m.get("author") == principal)


async def hide(key: str, mid: str, *, principal: str) -> dict:
    """Клиент убирает своё сообщение из своего чата. У сотрудников оно остаётся
    целиком, с отметкой и временем. Повтор — тот же ответ."""
    def build(doc):
        if not doc:
            raise Forbidden()
        msgs = messages_of(doc)
        st = state_of(doc, key)
        i, m = find_msg(msgs, mid)
        # Чужое, служебное и несуществующее — один и тот же отказ: по ответу
        # нельзя узнать, есть ли такое сообщение.
        if m is None or m.get("role") != "user" or not is_public(m) or m.get("author") != principal:
            raise Forbidden()
        if m.get("client_hidden_at") is not None:
            return None, {"ok": True, "message_id": m["id"], "hidden": True}
        now = now_iso()
        cc = int(st.get("change_cursor") or 0) + 1
        sets = {f"messages.{i}.client_hidden_at": now,
                f"messages.{i}.client_hidden_by": principal, "change_cursor": cc}
        pub = [x for x in msgs if is_public(x)]
        if pub and pub[-1]["id"] == m["id"]:
            sets["last_hidden"] = True
        upd = {"$set": sets}
        upd.update(_push_change(doc, sets, {"type": "message_hidden", "message_id": m["id"],
                                            "cursor": cc, "at": now}))
        return upd, {"ok": True, "message_id": m["id"], "hidden": True}

    return await _mutate(key, build)


# ── прочитано ────────────────────────────────────────────────────────────────
async def mark_read(key: str, who: str, through_seq) -> int:
    """Отметка «показано по такое-то сообщение». Назад не двигается.

    who — «client» или «ops.<id оператора>»."""
    try:
        seq = int(through_seq)
    except (TypeError, ValueError):
        raise SupportError("bad_seq")
    c = _coll()
    doc = await c.find_one({"conv_key": key}, {"_id": 0, "messages.id": 1})
    if not doc:
        return 0
    seq = max(0, min(seq, len(doc.get("messages") or [])))
    await c.update_one({"conv_key": key}, {"$max": {f"read.{who}": seq}})
    return seq


def unread_for_client(msgs: list, st: dict) -> int:
    cur = (st.get("read") or {}).get("client")
    if cur is None:
        return 0
    return sum(1 for m in msgs if m["seq"] > int(cur) and m.get("role") == "operator"
               and client_sees(m))


def staff_cursor(st: dict, sid) -> int:
    read = st.get("read") or {}
    mine = (read.get("ops") or {}).get(str(sid))
    return int(mine if mine is not None else read.get("staff") or 0)


# ── действия оператора ───────────────────────────────────────────────────────
def can_resolve(st: dict) -> str:
    """Почему «Решено» сейчас нельзя; пусто — можно."""
    if st.get("status") == DONE:
        return "done"
    if st.get("waiting_since"):
        return "waiting"
    if (st.get("callback") or {}).get("state") == "requested":
        return "call"
    if st.get("tg_issue"):
        return "delivery"
    if not st.get("pn"):
        return "empty"
    return ""


async def action(key: str, act: str, *, op: dict, expected_revision=None,
                 request_id: str = "", text: str = "", to: dict | None = None) -> dict:
    """Действие над обращением: взять, принять у коллеги, передать, решить,
    возобновить, заметка, итог звонка. → состояние после."""
    me = {"id": str(op["id"]), "name": str(op.get("name") or "")}
    rk = _req_key(staff_principal(me["id"]), act, request_id) if request_id else ""

    def build(doc):
        st = state_of(doc, key)
        st["read"] = dict(st.get("read") or {})
        before = dict(st)
        seen, reqs = _reqs(doc, rk)
        if seen:
            return None, {**st, "revision": int((doc or {}).get("revision") or 0)}
        rev = int((doc or {}).get("revision") or 0)
        if act in ("resolve", "assign") and expected_revision is not None:
            try:
                if int(expected_revision) != rev:
                    raise Conflict("stale", revision=rev)
            except (TypeError, ValueError):
                raise SupportError("bad_revision")
        sets = {"reqs": reqs}
        push = {}
        cur = st.get("assignee") or {}
        now = now_iso()
        if act == "take":
            if cur.get("id") and str(cur["id"]) != me["id"]:
                raise Conflict("taken", by=cur.get("name") or "")
            st["assignee"] = me
            if st.get("status") == NEW:
                st["status"] = WORK
        elif act == "handover":
            st["assignee"] = me
            if st.get("status") == NEW:
                st["status"] = WORK
        elif act == "assign":
            if not to or not to.get("id"):
                raise SupportError("bad_assignee")
            st["assignee"] = {"id": str(to["id"]), "name": str(to.get("name") or "")}
            if st.get("status") == NEW:
                st["status"] = WORK
        elif act == "resolve":
            why = can_resolve(st)
            if why:
                raise Conflict("cannot_resolve", reason=why)
            st.update(status=DONE, resolved_at=now, resolution_id=new_id("r"), rating=None)
        elif act == "reopen":
            if st.get("status") == DONE:
                st.update(status=WORK, resolved_at=None, resolution_id=None, rating=None,
                          reopened=int(st.get("reopened") or 0) + 1)
            if not st.get("assignee"):
                st["assignee"] = me
        elif act == "note":
            body = (text or "").strip()
            if not body:
                raise SupportError("empty")
            if len(body) > STAFF_TEXT_MAX:
                raise TooLong(limit=STAFF_TEXT_MAX)
            push["notes"] = {"id": new_id("n"), "at": now, "by": me["name"],
                             "by_id": me["id"], "text": body}
        elif act in ("callback_done", "callback_missed"):
            cb = dict(st.get("callback") or {})
            if cb.get("state") != "requested":
                raise Conflict("no_call")
            if act == "callback_done":
                cb.update(state="done", done_at=now, by=me["name"], by_id=me["id"])
            else:
                cb.update(attempts=int(cb.get("attempts") or 0) + 1, missed_at=now,
                          by=me["name"], by_id=me["id"])
            st["callback"] = cb
        else:
            raise SupportError("bad_action")
        # Пишем только то, что это действие изменило: остальное могло за это
        # время поменяться рядом (канал ответа), и старым значением его не затираем.
        for k in _STATE_KEYS:
            if k != "read" and st.get(k) != before.get(k):
                sets[k] = st.get(k)
        upd = {"$set": sets}
        if push:
            upd["$push"] = push
        return upd, {**st, "revision": rev + 1}

    return await _mutate(key, build)


# ── обратный звонок и «Вопрос решён?» — действия клиента ─────────────────────
async def callback(key: str, *, want: bool) -> tuple[dict, bool]:
    """Клиент просит перезвонить или отменяет просьбу. Одна живая просьба на
    переписку: повторная ничего не создаёт. → (состояние, изменилось ли)."""
    def build(doc):
        st = state_of(doc, key)
        cb = dict(st.get("callback") or {})
        live = cb.get("state") == "requested"
        if want == live:
            return None, (st, False)
        now = now_iso()
        if want:
            cb = {"id": new_id("c"), "state": "requested", "at": now, "attempts": 0}
            if st.get("status") in (ANSWERED, DONE):
                if st.get("status") == DONE:
                    st.update(resolved_at=None, resolution_id=None, rating=None,
                              reopened=int(st.get("reopened") or 0) + 1)
                st["status"] = WORK if st.get("assignee") else NEW
        else:
            cb.update(state="cancelled", cancelled_at=now)
        st["callback"] = cb
        sets = {"callback": cb, "status": st.get("status"), "resolved_at": st.get("resolved_at"),
                "resolution_id": st.get("resolution_id"), "rating": st.get("rating"),
                "reopened": st.get("reopened")}
        return {"$set": sets}, (st, True)

    return await _mutate(key, build)


async def feedback(key: str, *, resolution_id: str, helped: bool) -> tuple[dict, bool]:
    """Ответ клиента на «Вопрос решён?». «Нет» возвращает обращение в работу, и
    оно снова ждёт ответа — с этой минуты. → (состояние, изменилось ли)."""
    def build(doc):
        st = state_of(doc, key)
        if st.get("status") != DONE or not st.get("resolution_id") \
                or st.get("resolution_id") != resolution_id:
            if (st.get("rating") or {}).get("resolution_id") == resolution_id:
                return None, (st, False)             # повтор того же ответа
            raise Conflict("stale")
        if (st.get("rating") or {}).get("resolution_id") == resolution_id:
            return None, (st, False)                 # на этот вопрос уже ответил
        now = now_iso()
        st["rating"] = {"helped": bool(helped), "at": now, "resolution_id": resolution_id}
        if not helped:
            st.update(status=WORK if st.get("assignee") else NEW, resolved_at=None,
                      resolution_id=None, waiting_since=now, waiting_ms=ms_of(now),
                      waiting_start_seq=int(st.get("last_inbound_seq") or 0) or 1,
                      reopened=int(st.get("reopened") or 0) + 1)
        sets = {k: st.get(k) for k in ("rating", "status", "resolved_at", "resolution_id",
                                       "waiting_since", "waiting_ms", "waiting_start_seq",
                                       "reopened")}
        return {"$set": sets}, (st, True)

    return await _mutate(key, build)


# ── доставка в телеграм, задания рассылки ────────────────────────────────────
async def set_delivery(key: str, mid: str, tg: dict, *, issue: bool | None = None) -> None:
    """Судьба копии сообщения в телеграме: принято или нет, и где она лежит —
    чтобы после правки можно было исправить и её."""
    def build(doc):
        msgs = messages_of(doc)
        i, m = find_msg(msgs, mid)
        if m is None:
            return None, None
        st = state_of(doc, key)
        cc = int(st.get("change_cursor") or 0) + 1
        sets = {f"messages.{i}.tg": tg, "change_cursor": cc}
        if issue is not None:
            bad = bool(issue) or any(
                (x.get("tg") or {}).get("state") == "failed" and (x.get("tg") or {}).get("must")
                for x in msgs if x["id"] != m["id"])
            sets["tg_issue"] = bad
        upd = {"$set": sets}
        upd.update(_push_change(doc, sets, {"type": "delivery", "message_id": m["id"],
                                            "cursor": cc, "at": now_iso()}))
        return upd, None

    await _mutate(key, build)


async def patch_message(key: str, mid: str, fields: dict) -> None:
    """Дописать служебные поля сообщения (следы телеграма, итог расшифровки)."""
    def build(doc):
        i, m = find_msg(messages_of(doc), mid)
        if m is None:
            return None, None
        return {"$set": {f"messages.{i}.{k}": v for k, v in fields.items()}}, None

    await _mutate(key, build)


async def job_done(key: str, job_id: str) -> None:
    await _coll().update_one({"conv_key": key}, {"$pull": {"jobs": {"id": job_id}}})


async def jobs_pending(limit: int = 20) -> list:
    """Задания рассылки, которые остались несделанными (перезапуск посреди)."""
    out = []
    cur = _coll().find({"jobs.0": {"$exists": True}}, {"_id": 0, "conv_key": 1, "jobs": 1})
    async for d in cur:
        for j in d.get("jobs") or []:
            out.append((d["conv_key"], j))
            if len(out) >= limit:
                return out
    return out


# ── расшифровка голосового ───────────────────────────────────────────────────
# Очередь — сами сообщения: голосовое со статусом «pending» ждёт текста, а его
# имя лежит в списке stt у переписки, чтобы ждущие находились без перебора всех
# сообщений. Отдельной таблицы заданий нет: второй рассказ о том же сообщении
# рано или поздно с ним разойдётся.
STT_TRIES = 3              # попыток на запись
STT_LEASE_MS = 180_000     # на столько запись занята тем, кто её взял
STT_TEXT_MAX = 4000


async def stt_queue() -> list:
    """Что ждёт расшифровки: [(ключ, имя сообщения, с какого времени можно
    брать — мс)], раньше отправленное — первым."""
    rows = []
    cur = _coll().find({"stt.0": {"$exists": True}},
                       {"_id": 0, "conv_key": 1, "stt": 1, "messages": 1})
    async for d in cur:
        by_id = {m["id"]: m for m in messages_of(d)}
        for mid in d.get("stt") or []:
            m = by_id.get(str(mid)) or {}
            rows.append((ms_of(m.get("ts")), d["conv_key"], str(mid), int(m.get("stt_due") or 0)))
    rows.sort()
    return [(key, mid, due) for _ts, key, mid, due in rows]


async def stt_claim(key: str, mid: str, now: int | None = None) -> dict | None:
    """Взять запись в работу. → сообщение, либо None: текст уже есть, запись
    занята другим или её время ещё не пришло.

    Взявший держит запись STT_LEASE_MS: упал посреди — через этот срок её
    возьмут снова, и попытка при этом уже посчитана."""
    def build(doc):
        t = now_ms() if now is None else int(now)
        i, m = find_msg(messages_of(doc), mid)
        if m is None or m["type"] != "voice" or m.get("transcript_status") != "pending":
            # Отметка в очереди осталась, а ждать уже нечего — снимаем её.
            stale = str(mid) in [str(x) for x in (doc or {}).get("stt") or []]
            return ({"$pull": {"stt": str(mid)}} if stale else None), None
        if int(m.get("stt_due") or 0) > t:
            return None, None
        tries = int(m.get("stt_tries") or 0) + 1
        return ({"$set": {f"messages.{i}.stt_due": t + STT_LEASE_MS,
                          f"messages.{i}.stt_tries": tries}}, dict(m, stt_tries=tries))

    return await _mutate(key, build)


async def stt_publish(key: str, mid: str, aid: str, *, text: str = "", retry_ms: int = 0,
                      now: int | None = None) -> str:
    """Итог попытки. → "ready" | "failed" | "pending" (попробуем ещё) | "" (не наша).

    Меняются только текст, его статус и версия сообщения. Время, место в
    очереди, «ждёт ответа», непрочитанное и телеграм расшифровка не трогает:
    нового сообщения не появилось. «Не наша» — запись, у которой итог уже есть,
    или другая запись под тем же именем: опоздавший ответ готовый текст не
    затирает. retry_ms — сбой был временный: повторить через столько, пока
    попытки не кончились."""
    body = " ".join(str(text or "").split())[:STT_TEXT_MAX]

    def build(doc):
        t = now_ms() if now is None else int(now)
        i, m = find_msg(messages_of(doc), mid)
        if (m is None or m["type"] != "voice" or m.get("transcript_status") != "pending"
                or attachment_of(m) != str(aid)):
            return None, ""
        if retry_ms and int(m.get("stt_tries") or 0) < STT_TRIES:
            return {"$set": {f"messages.{i}.stt_due": t + int(retry_ms)}}, "pending"
        status = "ready" if body and not retry_ms else "failed"
        cc = int(state_of(doc, key).get("change_cursor") or 0) + 1
        sets = {f"messages.{i}.transcript_status": status,
                f"messages.{i}.transcript": body if status == "ready" else "",
                f"messages.{i}.version": m["version"] + 1, "change_cursor": cc}
        upd = {"$set": sets, "$pull": {"stt": m["id"]}}
        upd.update(_push_change(doc, sets, {"type": "transcript_updated", "message_id": m["id"],
                                            "cursor": cc, "at": now_iso()}))
        return upd, status

    return await _mutate(key, build)


async def stt_requeue(since_ms: int = 0) -> int:
    """Голосовым, принятым, пока расшифровки не было, — встать в очередь.
    → сколько встало. Старше since_ms не трогаем."""
    cur = _coll().find({"messages": {"$elemMatch": {"type": "voice", "transcript_status": "off"}}},
                       {"_id": 0, "conv_key": 1})
    total = 0
    for key in [d["conv_key"] async for d in cur]:
        def build(doc):
            sets, ids = {}, []
            for i, m in enumerate(messages_of(doc)):
                if (m["type"] == "voice" and m.get("transcript_status") == "off"
                        and ms_of(m["ts"]) >= since_ms):
                    sets[f"messages.{i}.transcript_status"] = "pending"
                    ids.append(m["id"])
            if not ids:
                return None, 0
            return {"$set": sets, "$push": {"stt": {"$each": ids}}}, len(ids)

        total += await _mutate(key, build)
    return total


# ── что отдаём клиенту ───────────────────────────────────────────────────────
def _base_public(m: dict) -> dict:
    out = {"id": m["id"], "seq": m["seq"], "ts": m["ts"], "role": m["role"],
           "type": m["type"], "version": m["version"]}
    if m.get("edited_at"):
        out["edited_at"] = m["edited_at"]
    if m["type"] == "voice":
        out.update(attachment_id=attachment_of(m), duration_ms=int(m.get("duration_ms") or 0),
                   transcript_status=m.get("transcript_status") or "off",
                   transcript=m.get("transcript") if m.get("transcript_status") == "ready" else "")
        if isinstance(m.get("waveform"), list):
            out["waveform"] = m["waveform"]
        return out
    field = "caption" if m["type"] == "photo" else "text"
    out[field] = m.get(field) if isinstance(m.get(field), str) else ""
    if m["type"] == "photo":
        aid = attachment_of(m)
        if aid:
            out["attachment_id"] = aid
        # Старые фото лежат по открытой ссылке, и прежняя страница клиента
        # показывает их только так. Новые по ссылке не открываются вовсе.
        if m.get("url"):
            out["url"] = m["url"]
    return out


def _quote(target: dict) -> dict:
    q = {"id": target["id"], "role": target["role"], "type": target["type"]}
    if target["type"] == "voice":
        q["duration_ms"] = int(target.get("duration_ms") or 0)
        q["text"] = ""
    else:
        q["text"] = str(target.get("text") or target.get("caption") or "")[:300]
        if target["type"] == "photo":
            q["attachment_id"] = attachment_of(target)
    return q


def client_message(m: dict, msgs: list, principal: str) -> dict | None:
    """Сообщение в том виде, в каком его получает клиент. Собирается из
    разрешённых полей: чего здесь не названо, того клиент не получит."""
    if not client_sees(m):
        return None
    out = _base_public(m)
    own = m["role"] == "user" and m.get("author") == principal
    if own:
        if m.get("client_msg_id"):
            out["client_msg_id"] = m["client_msg_id"]
        out["can_hide"] = can_hide(m, principal)
        out["can_edit"] = m["type"] != "voice"
    if m.get("batch_id") and isinstance(m.get("batch_index"), int):
        out.update(batch_id=m["batch_id"], batch_index=m["batch_index"])
    if m.get("reply_to_id"):
        _i, target = find_msg(msgs, m["reply_to_id"])
        if target is not None and client_sees(target):
            q = _quote(target)
            out.update(reply_to_id=target["id"], quote=q, reply_to_role=q["role"],
                       reply_to_text=q["text"])
    elif m.get("reply_to_text"):
        # Цитата старого образца: текстом, без ссылки на сообщение.
        out.update(reply_to_text=str(m["reply_to_text"])[:300],
                   reply_to_role=m.get("reply_to_role") if m.get("reply_to_role") in ("user", "operator") else "")
    return out


def client_status(st: dict) -> str:
    return (st.get("status") or NEW) if st.get("pn") else "empty"


def client_thread(doc: dict | None, key: str, principal: str) -> dict:
    """Строка переписки для списка клиента."""
    msgs = messages_of(doc)
    st = state_of(doc, key)
    seen = [m for m in msgs if client_sees(m)]
    last = seen[-1] if seen else None
    _uid, oid = parts(key)
    row = {"key": key, "order_id": oid, "kind": "order" if oid else "general",
           "status": client_status({**st, "pn": len(seen)}),
           "unread_count": unread_for_client(msgs, st),
           "last_public_at": last["ts"] if last else "",
           "count": len(seen)}
    if last:
        p = {"role": last["role"], "type": last["type"], "ts": last["ts"]}
        if last["type"] == "voice":
            p["duration_ms"] = int(last.get("duration_ms") or 0)
        else:
            p["text"] = str(last.get("text") or last.get("caption") or "")[:120]
        row["preview"] = p
    cb = st.get("callback") or {}
    row["callback"] = cb.get("state") == "requested"
    if st.get("status") == DONE and st.get("resolution_id") and not st.get("rating"):
        row["resolution_id"] = st["resolution_id"]
    return row


def client_changes(doc: dict | None, msgs: list, principal: str, after: int) -> tuple[list, bool]:
    """События правки и скрытия после отметки. Второе значение — «отметка
    старше журнала, перечитайте переписку целиком»."""
    events = (doc or {}).get("changes") or []
    if not events:
        return [], False
    oldest = int(events[0].get("cursor") or 0)
    resync = after and after < oldest - 1
    out = []
    for e in events:
        if int(e.get("cursor") or 0) <= after:
            continue
        _i, m = find_msg(msgs, e.get("message_id"))
        if m is None:
            continue
        kind = e.get("type")
        if m.get("client_hidden_at") is not None:
            if kind == "message_hidden":
                out.append({"type": kind, "message_id": m["id"], "cursor": e["cursor"]})
            continue
        if kind in ("message_edited", "transcript_updated"):
            item = client_message(m, msgs, principal)
            if item:
                out.append({"type": kind, "message_id": m["id"], "cursor": e["cursor"],
                            "message": item})
    return out, bool(resync)


# ── что отдаём сотрудникам ───────────────────────────────────────────────────
def staff_message(m: dict, msgs: list, st: dict, *, viewer: str = "", can_write: bool = False) -> dict:
    out = {k: m[k] for k in ("id", "seq", "ts", "role", "type", "version")}
    for k in ("text", "caption", "via", "by", "edited_at", "client_hidden_at", "batch_id",
              "batch_index", "duration_ms", "waveform", "through", "event"):
        if m.get(k) is not None:
            out[k] = m[k]
    if m.get("service"):
        out["service"] = True
    if m["type"] in ("photo", "voice"):
        out["attachment_id"] = attachment_of(m)
    if m["type"] == "voice":
        out["transcript_status"] = m.get("transcript_status") or "off"
        out["transcript"] = m.get("transcript") if out["transcript_status"] == "ready" else ""
    if m.get("reply_to_id"):
        _i, target = find_msg(msgs, m["reply_to_id"])
        if target is not None and is_public(target):
            out.update(reply_to_id=target["id"], quote=_quote(target))
    elif m.get("reply_to_text"):
        out.update(reply_to_text=str(m["reply_to_text"])[:300],
                   reply_to_role=m.get("reply_to_role") or "")
    mine = bool(viewer) and m.get("author") == viewer
    out["mine"] = mine
    # Свой номер отправки — только автору: по нему панель узнаёт собственную
    # реплику, если ответ на отправку потерялся, и не рисует её второй раз.
    if mine and m.get("client_msg_id"):
        out["client_msg_id"] = m["client_msg_id"]
    out["can_edit"] = bool(
        can_write and mine and m["role"] == "operator" and not m.get("service")
        and m["type"] != "voice"
        and staff_principal((st.get("assignee") or {}).get("id") or 0) == viewer)
    # У голосового версия растёт, когда приходит расшифровка; правок у него нет.
    out["can_view_history"] = m["version"] > 1 and m["type"] != "voice"
    if m["role"] == "operator" and not m.get("service"):
        tg = m.get("tg") or {}
        # «Сохранено» — запись есть; «Принято Telegram» — копия ушла клиенту;
        # «Не удалось отправить» — клиент писал в бот, и ответ до него не дошёл.
        # Клиенту из приложения ответ виден и без телеграма: там не дошёл лишь
        # звонок в дверь, и это «Сохранено», а не сбой.
        state = tg.get("state")
        if state == "failed" and not tg.get("must"):
            state = "saved"
        if state is None and m.get("delivered") is False:
            state = "failed"
        out["delivery"] = {"state": state or "saved"}
        if tg.get("edit") == "failed":
            out["delivery"]["edit_failed"] = True
        cur = (st.get("read") or {}).get("client")
        if cur is not None and int(cur) >= m["seq"]:
            out["read"] = True
    return out


def staff_changes(doc: dict | None, msgs: list, st: dict, after: int, *, viewer: str = "",
                  can_write: bool = False) -> list:
    out = []
    for e in (doc or {}).get("changes") or []:
        if int(e.get("cursor") or 0) <= after:
            continue
        _i, m = find_msg(msgs, e.get("message_id"))
        if m is None:
            continue
        out.append({"type": e.get("type"), "message_id": m["id"], "cursor": e["cursor"],
                    "message": staff_message(m, msgs, st, viewer=viewer, can_write=can_write)})
    return out


def staff_state(st: dict, *, op_id: str = "", revision: int = 0) -> dict:
    """Состояние обращения для панели и STAR."""
    a = st.get("assignee") or None
    cb = st.get("callback") or None
    out = {
        "status": st.get("status") or NEW,
        "assignee": {"name": a.get("name") or "", "me": bool(op_id) and str(a.get("id") or "") == str(op_id)} if a else None,
        "waiting_since": st.get("waiting_since"),
        "waiting_ms": st.get("waiting_ms"),
        "last_inbound_seq": int(st.get("last_inbound_seq") or 0),
        "delivery_issue": bool(st.get("tg_issue")),
        "callback": ({"state": cb.get("state"), "at": cb.get("at"),
                      "attempts": int(cb.get("attempts") or 0)}
                     if cb and cb.get("state") == "requested" else None),
        "rating": st.get("rating"),
        "resolved_at": st.get("resolved_at"),
        "channel": st.get("channel") or "",
        "revision": int(revision or 0),
        "change_cursor": int(st.get("change_cursor") or 0),
        "can_resolve": not can_resolve(st),
        "client_read_seq": int((st.get("read") or {}).get("client") or 0),
        "count": int(st.get("pn") or 0),
    }
    if op_id:
        out["read_seq"] = staff_cursor(st, op_id)
    return out


_ROW_FIELDS = {"_id": 0, "messages": 0, "changes": 0, "hist": 0, "notes": 0, "reqs": 0, "jobs": 0}

# В списках — переписки, где есть хоть одна реплика человека, и те, где клиент
# просит перезвонить, ещё ничего не написав.
_LISTED = {"v": 2, "$or": [{"pn": {"$gt": 0}}, {"callback.state": "requested"}]}
# Срочное: ждут ответа, просят звонка или ответ не дошёл до клиента.
_URGENT = {"$or": [{"waiting_ms": {"$gt": 0}}, {"callback.state": "requested"},
                   {"tg_issue": True}]}
_CALM = {"waiting_ms": None, "callback.state": {"$ne": "requested"}, "tg_issue": {"$ne": True}}


def queue_filter(name: str, op_id: str, *more) -> dict:
    conds = [_LISTED, *more]
    if name == "waiting":
        conds.append(_URGENT)
    elif name == "mine":
        conds.append({"assignee.id": str(op_id), "status": {"$ne": DONE}})
    elif name == "done":
        conds.append({"status": DONE})
    return {"$and": conds}


async def queue_counts(op_id: str) -> dict:
    c = _coll()
    names = ("all", "waiting", "mine", "done")
    got = await asyncio.gather(*[c.count_documents(queue_filter(k, op_id)) for k in names])
    return dict(zip(names, got))


async def queue_page(name: str, op_id: str, *, before_ms: int = 0, limit: int = 60) -> tuple[list, int]:
    """Страница очереди: сначала все, кто ждёт (давние выше), затем остальные
    от свежих к старым. → (строки состояния, отметка следующей страницы | 0)."""
    c = _coll()
    limit = max(1, min(int(limit or 60), 200))
    rows = []
    if not before_ms and name in ("all", "waiting", "mine"):
        f = queue_filter(name, op_id) if name == "waiting" else queue_filter(name, op_id, _URGENT)
        cur = c.find(f, _ROW_FIELDS).sort([("waiting_ms", 1), ("last_ms", -1)]).limit(500)
        rows = [d async for d in cur]
        # Кто ждёт дольше — выше; звонки и сбои доставки без вопроса — следом.
        rows.sort(key=lambda d: (d.get("waiting_ms") or 10 ** 15, -(d.get("last_ms") or 0)))
        if name == "waiting":
            return rows, 0
    more = [_CALM] if name in ("all", "mine") else []
    if before_ms:
        more.append({"last_ms": {"$lt": int(before_ms)}})
    cur = c.find(queue_filter(name, op_id, *more), _ROW_FIELDS) \
        .sort([("last_ms", -1), ("conv_key", 1)]).limit(limit + 1)
    rest = [d async for d in cur]
    has_more = len(rest) > limit
    rest = rest[:limit]
    nxt = int(rest[-1].get("last_ms") or 0) if has_more and rest else 0
    return rows + rest, nxt


async def waiting_rows(limit: int = 60) -> list:
    """Кто ждёт ответа, давние выше — для ленты «нужно внимание» в панели."""
    cur = _coll().find({"$and": [_LISTED, {"waiting_ms": {"$gt": 0}}]}, _ROW_FIELDS) \
        .sort([("waiting_ms", 1)]).limit(max(1, min(int(limit or 60), 200)))
    return [d async for d in cur]


async def recent_rows(*, before_ms: int = 0, limit: int = 60) -> tuple[list, int]:
    """Все переписки от свежих к старым — список STAR."""
    c = _coll()
    limit = max(1, min(int(limit or 60), 200))
    f = {"$and": [_LISTED] + ([{"last_ms": {"$lt": int(before_ms)}}] if before_ms else [])}
    cur = c.find(f, _ROW_FIELDS).sort([("last_ms", -1), ("conv_key", 1)]).limit(limit + 1)
    rows = [d async for d in cur]
    more = len(rows) > limit
    rows = rows[:limit]
    return rows, (int(rows[-1].get("last_ms") or 0) if more and rows else 0)


async def thread_doc(key: str) -> dict | None:
    return await _coll().find_one({"conv_key": key}, {"_id": 0})


async def client_rows(uid: int) -> list:
    """Строки состояния всех переписок клиента — без самих сообщений."""
    cur = _coll().find({"$and": [{"conv_key": {"$regex": f"^{int(uid)}(_|$)"}}, _LISTED]}, _ROW_FIELDS)
    rows = [d async for d in cur]
    rows.sort(key=lambda d: -(d.get("last_ms") or 0))
    return rows


async def thread_link(key: str) -> str:
    """Имя переписки для кнопки «Открыть переписку» в телеграме: случайное, по
    нему нельзя узнать ни клиента, ни заказ. Заводится при первой надобности."""
    c = _coll()
    d = await c.find_one({"conv_key": key}, {"_id": 0, "link": 1})
    if d and d.get("link"):
        return d["link"]
    await c.update_one({"conv_key": key, "link": {"$exists": False}},
                       {"$set": {"link": secrets.token_urlsafe(9)}})
    d = await c.find_one({"conv_key": key}, {"_id": 0, "link": 1})
    return (d or {}).get("link") or ""


# ── люди и заказы для списков: только нужные поля ────────────────────────────
_USER_FIELDS = {"_id": 0, "telegram_id": 1, "first_name": 1, "name": 1, "full_name": 1,
                "username": 1, "phone_verified": 1, "verified": 1, "banned": 1, "is_banned": 1,
                "verify_requested": 1, "verify_declined": 1, "orders_total": 1, "orders_done": 1,
                "custom_name": 1, "last_seen": 1, "first_seen": 1}
_ORDER_FIELDS = {"_id": 0, "order_id": 1, "status": 1, "total": 1, "address": 1,
                 "customer_id": 1, "office_id": 1}


async def users_brief(ids) -> dict:
    d = db._db_or_none()
    want = sorted({int(i) for i in ids if i})
    if d is None or not want:
        return {}
    cur = d.users.find({"telegram_id": {"$in": want}}, _USER_FIELDS)
    return {int(u.get("telegram_id") or 0): u async for u in cur}


async def orders_brief(ids) -> dict:
    d = db._db_or_none()
    want = sorted({str(i) for i in ids if i})
    if d is None or not want:
        return {}
    cur = d.orders.find({"order_id": {"$in": want}}, _ORDER_FIELDS)
    return {str(o.get("order_id")): o async for o in cur}


async def customers_brief() -> list:
    d = db._db_or_none()
    if d is None:
        return []
    return [u async for u in d.users.find(getattr(db, "CUSTOMER_Q", {}), _USER_FIELDS)]


async def client_docs(uid: int) -> list:
    """Все переписки клиента. Ключ начинается с его номера: «123» и «123_…»,
    но не «1234_…»."""
    cur = _coll().find({"conv_key": {"$regex": f"^{int(uid)}(_|$)"}}, {"_id": 0})
    return [d async for d in cur]


async def key_for_order(order_id: str) -> str:
    """Переписка по номеру заказа — для входа из карточки заказа в STAR."""
    oid = str(order_id or "").strip().lstrip("#")
    if not oid:
        return ""
    c = _coll()
    d = await c.find_one({"order_id": oid, "pn": {"$gt": 0}}, {"_id": 0, "conv_key": 1})
    if not d:
        d = await c.find_one({"conv_key": {"$regex": "_" + re.escape(oid) + "$"}},
                             {"_id": 0, "conv_key": 1})
    return (d or {}).get("conv_key", "")


# ── подготовка базы ──────────────────────────────────────────────────────────
async def ensure_indexes() -> None:
    d = db._db_or_none()
    if d is None:
        return
    c = d.support_messages
    for spec in ("waiting_ms", "last_ms", "status", "assignee.id", "order_id"):
        try:
            await c.create_index(spec)
        except Exception:                                    # noqa: BLE001
            pass


async def voice_len_backfill() -> int:
    """Перепискам, чьё последнее слово — голосовое, записанное до того, как длина записи
    попала в сводку: ставим её. Переписку, которую за это время изменили, пропускаем — ей
    длину поставит сама запись. Возвращает, скольким поставлено."""
    c = _coll()
    done = 0
    keys = [d["conv_key"] async for d in c.find({"last_type": "voice", "last_voice_ms": {"$exists": False}},
                                                {"_id": 0, "conv_key": 1}) if d.get("conv_key")]
    for key in keys:
        try:
            doc = await c.find_one({"conv_key": key}, {"_id": 0, "conv_key": 1, "messages": 1, "revision": 1})
            if not doc:
                continue
            ms = _summary(messages_of(doc))["last_voice_ms"]
            r = await c.update_one({"conv_key": key, "last_voice_ms": {"$exists": False},
                                    "revision": doc.get("revision")}, {"$set": {"last_voice_ms": ms}})
            done += int(bool(r.modified_count))
        except Exception:                                    # noqa: BLE001
            pass
    return done


async def backfill(pause: float = 0.03) -> int:
    """Старым перепискам — состояние и сводка, чтобы очередь искалась базой, а
    не перебором. Ничего не стирает и сообщений не трогает; переписку, которую
    за это время успели изменить, пропускает — ей состояние поставит сама запись.
    Возвращает, скольким поставлено."""
    c = _coll()
    done = 0
    # Свежие — первыми: очередь оператора наполняется с тех, кто пишет сейчас.
    heads = [d async for d in c.find({"v": {"$exists": False}},
                                     {"_id": 0, "conv_key": 1, "messages": {"$slice": -1}})]
    heads.sort(key=lambda d: str(((d.get("messages") or [{}])[-1] or {}).get("ts") or ""),
               reverse=True)
    for key in [d["conv_key"] for d in heads if d.get("conv_key")]:
        try:
            doc = await c.find_one({"conv_key": key}, {"_id": 0})
            if not doc or doc.get("v") == 2:
                continue
            n = len(doc.get("messages") or [])
            filt = {"conv_key": key, "v": {"$exists": False}, "revision": {"$exists": False},
                    f"messages.{n}": {"$exists": False}}
            if n:
                filt[f"messages.{n - 1}"] = {"$exists": True}
            sets = _flat(_legacy_state(doc, key))
            sets["revision"] = 0
            r = await c.update_one(filt, {"$set": sets})
            done += int(bool(r.modified_count))
        except Exception:                                    # noqa: BLE001
            pass
        if pause:
            await asyncio.sleep(pause)
    return done
