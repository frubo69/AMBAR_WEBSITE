"""«Районы»: что можно сделать и что при этом запишется.

Страница не присылает новое состояние — она называет действие («выдать
телефон», «поменяться машинами») и то, что человек ввёл. Проверяет, решает и
составляет слова для истории сервер: по одному правилу для всех экранов.

Действие получает всё прочитанное (hub_state.Book) и возвращает Made — список
изменений и строку о них; пишет её hub_core.commit, целиком или никак. Вместе с
запросом страница присылает версии записей, которые она видела (seen): участник
правки с тех пор поменялся — Stale, не пишется ничего, и страница говорит «Уже
поменяли».

Пробег и осмотр при передаче машины старший заполняет по желанию (владелец,
31 дек 2026: «делай с твоими правками»): снимок одометра перед сменой с водителя
по-прежнему спрашивает его приложение (car_intake).

Оплаты аренды здесь нет: сумма и срок — в «Финансах», один платёж на рентакар.
"""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime

import car_intake as ci
import config_offices as offices
import config_staff as staff
import db
import hub_core as core
import hub_state as state
import trainee
from config_offices import OFFICE_CODES
from hub_core import Made, Refuse, Stale
from hub_state import (CAR_DOCS, DOC_DAYS, DRIVER, LEAD, MIN_DAYS, OID, OPERATOR, PERSON_DOCS, STAR, TRAINEE,
                       VISA_DAYS, fold)

log = logging.getLogger("hub")

OPS: dict = {}


def op(name: str):
    def add(f):
        OPS[name] = f
        return f
    return add


@dataclass
class Ask:
    """Один запрос: что прочитано, что прислали и кто."""
    b: state.Book
    a: dict
    who: str
    uid: int = 0
    can_manage: bool = False
    seen: dict = field(default_factory=dict)

    def check(self, *keys) -> None:
        """Участники правки — те же, что видел экран."""
        for k in keys:
            if k and self.seen.get(k) != self.b.ver.get(k):
                raise Stale(k)

    def person(self, pid, *roles) -> dict:
        p = self.b.here(pid)
        if not p or (roles and p["role"] not in roles):
            raise Stale(f"person:{pid}")
        return p

    def car(self, cid) -> dict:
        c = self.b.cars.get(str(cid or ""))
        if not c:
            raise Stale(f"car:{cid}")
        return c


# ── поля запроса ────────────────────────────────────────────────────────────
def text(src: dict, key: str, limit: int, need: bool = False) -> str:
    v = " ".join(str(src.get(key) or "").split())
    if need and not v:
        raise Refuse("empty", at=key, status=400)
    if len(v) > limit:
        raise Refuse("too_long", at=key, status=400)
    return v


def whole(src: dict, key: str, top: int = 9_999_999) -> int | None:
    raw = re.sub(r"\s", "", str("" if src.get(key) is None else src[key]))
    if not raw:
        return None
    if not re.fullmatch(r"[0-9]{1,9}", raw) or int(raw) > top:
        raise Refuse("bad_number", at=key, status=400)
    return int(raw)


def fils(src: dict, key: str) -> int | None:
    """Деньги с копейками — целыми филсами."""
    raw = re.sub(r"\s", "", str("" if src.get(key) is None else src[key])).replace(",", ".")
    if not raw:
        return None
    if not re.fullmatch(r"[0-9]{1,7}(\.[0-9]{1,2})?", raw):
        raise Refuse("bad_number", at=key, status=400)
    a, _, b = raw.partition(".")
    return int(a) * 100 + int((b + "00")[:2])


def day(src: dict, key: str, need: bool = False) -> str:
    v = str(src.get(key) or "").strip()
    if not v and not need:
        return ""
    if not state.is_day(v):
        raise Refuse("bad_date", at=key, status=400)
    return v


def phone_ok(v: str) -> bool:
    return bool(re.fullmatch(r"\+?[0-9 ()\-–]+", v)) and len(state.digits(v)) >= 5


# ── слова ───────────────────────────────────────────────────────────────────
MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
          "ноября", "декабря")


def between(a: str, b: str) -> int:
    f = "%Y-%m-%d"
    return (datetime.strptime(b, f) - datetime.strptime(a, f)).days


def full(d: str) -> str:
    """«31 декабря 2026»."""
    if not d:
        return "—"
    y, m, n = d.split("-")
    return f"{int(n)} {MONTHS[int(m) - 1]} {y}"


def said(d: str, today: str) -> str:
    """«31 декабря»; год — только когда до даты больше года."""
    return full(d) if not d or abs(between(today, d)) > 365 else full(d)[:-5]


def plural(n: int, a: str, b: str, c: str) -> str:
    n = abs(n) % 100
    return c if 11 <= n <= 14 else a if n % 10 == 1 else b if 1 < n % 10 < 5 else c


def days_said(n: int) -> str:
    return f"{n} {plural(n, 'день', 'дня', 'дней')}"


def num(n) -> str:
    return f"{n:,}".replace(",", "\u00a0").replace("-", "−")


def kms(n) -> str:
    return "—" if n is None else num(n) + " км"


def aed(f) -> str:
    return "—" if f is None else num(f // 100) + (f",{f % 100:02d}" if f % 100 else "") + " AED"


def line(*parts) -> str:
    return " · ".join(str(p) for p in parts if p)


def shift(diff: list) -> tuple:
    """[(что, было, стало)] → (строка события, строка возврата)."""
    say = lambda k, x, y: line(k, f"{x or '—'} → {y or '—'}")
    return line(*[say(k, x, y) for k, x, y in diff]), line(*[say(k, y, x) for k, x, y in diff])


# ── сроки ───────────────────────────────────────────────────────────────────
def _due_subject(x: Ask, kind: str, rid: str) -> tuple:
    """Чей срок: (имя, какие сроки у него бывают)."""
    if kind == "person":
        p = x.person(rid)
        return p["name"], ("Виза",) + (PERSON_DOCS if p["role"] == DRIVER else PERSON_DOCS[:2])
    if kind == "car":
        return str(x.car(rid).get("plate") or ""), CAR_DOCS
    if kind == "item":
        i = _thing(x, rid)
        return i["name"], ("Договор",) if i.get("group") == HOME else ("Срок",)
    raise Refuse("bad_key", status=400)


@op("due.set")
async def due_set(x: Ask) -> Made | None:
    """Срок визы или документа: дата, за сколько дней напомнить, заметка.
    Без даты — «срок не записан»."""
    key = str(x.a.get("key") or "")
    at, _, name = key.rpartition(":")
    kind, _, rid = at.partition(":")
    label, allowed = _due_subject(x, kind, rid)
    if name not in allowed:
        raise Refuse("bad_key", status=400)
    x.check("due:" + key)
    visa, today, now = name == "Виза", x.b.day, core.now()
    usual = VISA_DAYS if visa else DOC_DAYS
    vid = state.visa_id(x.b, x.person(rid)) if visa else ""
    doc = x.b.visas.get(vid) if visa else x.b.terms.get(key)
    was = state.visa_term(doc) if visa else state.term_view(doc)
    days = whole(x.a, "days")
    days = was["days"] if days is None else days
    if not MIN_DAYS <= days <= usual:
        raise Refuse("bad_days", at="days", status=400, min=MIN_DAYS, max=usual)
    new = {"date": day(x.a, "date"), "days": days, "outside": visa and bool(x.a.get("outside")),
           "note": text(x.a, "note", 80)}
    # Продлили визу — свой срок напоминания был поставлен под старую, с новой
    # человек напоминает о себе как все (владелец, 30 ноя 2026: «таймер остался
    # — он должен сбрасываться снова до обычных настроек, когда они её обновили»).
    if visa and new["date"] > was["date"] and was["days"] < usual and new["days"] == was["days"]:
        new["days"] = usual
    if new == was:
        return None
    vals = lambda t: line(said(t["date"], today), "за пределами ОАЭ" if t["outside"] else "",
                          "за " + days_said(t["days"]) if was["days"] != new["days"] else "",
                          t["note"] if was["note"] != new["note"] else "")
    if visa:
        remind = None if new["days"] == usual else new["days"]
        fields = {"until": new["date"], "abroad": new["outside"], "note": new["note"], "by": x.who, "at": now}
        if was["days"] != new["days"]:
            fields.update(remind=remind, remind_by=x.who)
        ch = core.edit("staff_visas", vid, doc, **fields) if doc else core.put("staff_visas", vid, None, fields)
    else:
        blank = not new["date"] and not new["note"] and new["days"] == usual
        ch = core.put("hub_docs", key, doc, None if blank else
                      {k: new[k] for k in ("date", "days", "note")} | {"by": x.who, "at": now})
    return Made(name, f"{name}, {label} · {vals(was)} → {vals(new)}", "Сроки", [at], [ch],
                back=f"{name}, {label} · {vals(new)} → {vals(was)}")


# ── снимки и осмотр телефона ────────────────────────────────────────────────
PHONE_AREAS = ("Экран", "Корпус", "Камера", "Другое")
CAR_AREAS = ("Спереди", "Сзади", "Слева", "Справа", "Стёкла", "Салон", "Колёса", "Другое")
MAX_PICS = 10


async def _pics(ids) -> list:
    ids = [str(i) for i in ids or [] if i]
    if len(ids) > MAX_PICS:
        raise Refuse("many_photos", at="pics", status=400, max=MAX_PICS)
    if not await core.photos_known(ids):
        raise Refuse("no_photo", at="pics", status=400)
    return ids


async def _review(x: Ask, base: dict | None) -> dict:
    """Осмотр телефона при выдаче и возврате: цел или что с ним."""
    r = x.a.get("review") if isinstance(x.a.get("review"), dict) else {}
    if r.get("state") not in ("ok", "issue"):
        raise Refuse("no_review", at="review", status=400)
    bad = r["state"] == "issue"
    areas = [z for z in PHONE_AREAS if z in (r.get("areas") or [])] if bad else []
    note, broken = text(r, "note", 160) if bad else "", bad and bool(r.get("broken"))
    pics = await _pics(r.get("pics"))
    if bad and not (areas or note or broken or pics):
        raise Refuse("empty_review", at="review", status=400)
    return {"day": x.b.day, "time": core.clock(), "by": x.who, "same": bool(base) and not bad,
            "areas": areas or (["Другое"] if bad else []), "broken": broken, "note": note, "pics": pics}


def review_label(r: dict | None) -> str:
    return "Нет осмотра" if not r else "Без изменений" if r.get("same") else line(*r.get("areas") or []) or "Без дефектов"


# ── телефоны ────────────────────────────────────────────────────────────────
FREE, HELD, BROKEN, LOST = "свободен", "на руках", "сломан", "потерян"


def _device(x: Ask, pid) -> dict:
    t = x.b.phones.get(str(pid or ""))
    if not t or t.get("removed"):
        raise Stale(f"phone:{pid}")
    x.check(f"phone:{pid}")
    return t


def _model(t: dict) -> str:
    return str(t.get("model") or "") or "модель не записана"


def _whose(x: Ask, holder: str) -> str:
    """Держатель для истории: уехавший — по имени. Общий список его имени не
    покажет — это решает страница, а в карточке должно быть видно, у кого взяли."""
    kind, _, rid = str(holder or "").partition(":")
    return x.b.name(rid) if kind == "person" else x.b.holder_name(holder)


def _phone_word(x: Ask, t: dict) -> str:
    return _whose(x, t["holder"]) if t.get("holder") else str(t.get("status") or FREE)


def _phone_put(x: Ask, t: dict, **new) -> dict | None:
    """Правка аппарата. О выданном до «Районов» известно только, у кого он:
    запись о нём заводит первая же правка."""
    pid, mark = str(t["_id"]), {"by": x.who, "at": core.now()}
    if t.get("virtual"):
        return core.put("hub_phones", pid, None, {**{k: v for k, v in t.items() if k not in ("_id", "virtual")}, **new, **mark})
    return core.edit("hub_phones", pid, t, **new, **mark)


def _flag(x: Ask, holder: str, on: bool) -> dict | None:
    """Отметка «наш телефон» в реестре водителей: по ней о телефоне знают
    другие экраны. Ходит за аппаратом, руками её больше не ставят."""
    kind, _, name = str(holder or "").partition(":")
    row = x.b.roster.get(name) if kind == "person" else None
    if not row or bool(row.get("ours_phone")) == on:
        return None
    return core.edit("drivers", name, row, ours_phone=on or None, ours_phone_at=core.now() if on else None,
                     ours_phone_by=x.uid if on else None)


def _phone_back(x: Ask, t: dict, after: dict | None = None) -> dict:
    """Аппарат больше ни у кого: прошлая выдача уходит в «Кто держал раньше»."""
    if not t.get("holder"):
        return {"since": x.b.day}
    past = {"id": t["holder"], "start": str(t.get("since") or ""), "end": x.b.day, "before": t.get("before"), "after": after}
    return {"holder": "", "since": x.b.day, "before": None, "prev": [past] + list(t.get("prev") or [])}


def _number(x: Ask, src: dict, key: str, skip: str = "") -> str:
    v = text(src, key, 24, need=True)
    if not phone_ok(v):
        raise Refuse("bad_phone", at=key, status=400)
    d = state.digits(v)
    if any(state.digits(t.get("number")) == d for pid, t in x.b.phones.items() if pid != skip and not t.get("removed")) \
            or any(state.digits(l["number"]) == d for lid, l in x.b.lines.items() if lid != skip):
        raise Refuse("dup_number", at=key)
    return state.number_keep(v)


@op("phone.add")
async def phone_add(x: Ask) -> Made:
    model, number, note = text(x.a, "model", 40, need=True), _number(x, x.a, "number"), text(x.a, "note", 80)
    pid = core.new_id("phone")
    doc = {"model": model, "number": number, "holder": "", "status": FREE, "since": x.b.day, "note": note, "before": None,
           "prev": [], "removed": False, "by": x.who, "at": core.now()}
    return Made("Аппарат добавлен", line(model, FREE), "Телефоны", ["phone:" + pid], [core.put("hub_phones", pid, None, doc)],
                back=f"{model} → запись убрана", pairs=[["Модель", model], ["Номер", state.number_show(number)], ["Состояние", FREE]],
                open=["phone", pid])


@op("phone.edit")
async def phone_edit(x: Ask) -> Made | None:
    t = _device(x, x.a.get("id"))
    # Аппараты из прежней пометки «рабочий телефон» пришли без номера: модель
    # записывается и одна. Записанный номер пустым не стереть.
    known = t.get("number") or text(x.a, "number", 24)
    new = {"model": text(x.a, "model", 40, need=True),
           "number": _number(x, x.a, "number", str(t["_id"])) if known else "", "note": text(x.a, "note", 80)}
    show = {"number": state.number_show}
    same = (t.get("model") or "") == new["model"]
    diff = [("", show.get(k, str)(t.get(k) or ""), show.get(k, str)(new[k])) for k in ("number", "note") if (t.get(k) or "") != new[k]]
    if same and not diff:
        return None
    do, undo = shift(diff) if diff else ("", "")
    was = _model(t)
    return Made("Аппарат изменён", line(was if same else f"{was} → {new['model']}", do), "Телефоны", _phone_keys(x, t),
                [_phone_put(x, t, **new)], back=line(was if same else f"{new['model']} → {was}", undo))


def _phone_keys(x: Ask, t: dict, *more) -> list:
    return ["phone:" + str(t["_id"]), x.b.holder_key(t.get("holder")), *more]


@op("phone.remove")
async def phone_remove(x: Ask) -> Made:
    t = _device(x, x.a.get("id"))
    title, was = _model(t), _phone_word(x, t)
    return Made("Запись убрана", f"{title} · {was} → убрано из списка", "Телефоны", _phone_keys(x, t),
                [_phone_put(x, t, **_phone_back(x, t), status=FREE, removed=True), _flag(x, t.get("holder"), False)])


@op("phone.give")
async def phone_give(x: Ask) -> Made:
    """Выдать аппарат: водителю или любому из команды, району или офису."""
    t = _device(x, x.a.get("id"))
    if t.get("holder") or (t.get("status") or FREE) != FREE:
        raise Stale("phone:" + str(t["_id"]))
    to = x.b.holder(x.a.get("to"))
    if to.startswith("car:"):
        raise Refuse("bad_holder", at="to", status=400)
    if to.startswith("person:") and any(p.get("holder") == to and not p.get("removed") for p in x.b.phones.values()):
        raise Stale(to)                                      # телефон ему уже выдали
    rec = await _review(x, None)
    who, title = x.b.holder_name(to), _model(t)
    return Made("Телефон выдан", f"{title} · {FREE} → {who} · {review_label(rec)}", "Телефоны",
                ["phone:" + str(t["_id"]), x.b.holder_key(to)],
                [_phone_put(x, t, holder=to, status=HELD, since=x.b.day, before=rec), _flag(x, to, True)],
                back=f"{title} · {who} → {FREE}", pics=rec["pics"],
                pairs=[["Кому", who], ["Телефон", title], *([["Номер", state.number_show(t["number"])]] if t.get("number") else []),
                       ["При выдаче", review_label(rec)]])


@op("phone.take")
async def phone_take(x: Ask) -> Made:
    t = _device(x, x.a.get("id"))
    if not t.get("holder"):
        raise Stale("phone:" + str(t["_id"]))
    rec = await _review(x, t.get("before"))
    to, who, title = BROKEN if rec["broken"] else FREE, _whose(x, t["holder"]), _model(t)
    new = {**_phone_back(x, t, rec), "status": to}
    if rec["broken"]:
        new["note"] = (rec["note"] or review_label(rec))[:80]
    return Made("Телефон возвращён", f"{title} · {who} → {to} · {review_label(rec)}", "Телефоны", _phone_keys(x, t),
                [_phone_put(x, t, **new), _flag(x, t["holder"], False)], back=f"{title} · {to} → {who}", pics=rec["pics"])


@op("phone.status")
async def phone_status(x: Ask) -> Made:
    """Сломан, потерян или снова свободен. Был у кого-то — больше не у него."""
    t, to = _device(x, x.a.get("id")), str(x.a.get("status") or "")
    if to not in (FREE, BROKEN, LOST):
        raise Refuse("bad_status", status=400)
    if (t.get("status") or FREE) == to and not t.get("holder"):
        raise Stale("phone:" + str(t["_id"]))
    note, was, title = text(x.a, "note", 80), _phone_word(x, t), _model(t)
    return Made("Состояние изменено", line(f"{title} · {was} → {to}", note), "Телефоны", _phone_keys(x, t),
                [_phone_put(x, t, **_phone_back(x, t), status=to, note=note), _flag(x, t.get("holder"), False)],
                back=f"{title} · {to} → {was}")


async def phone_flag_off(name: str, who: str, uid: int = 0) -> None:
    """Отметку «наш телефон» сняли на старой странице команды — аппарат, который
    числился за водителем, тоже свободен: два ответа на один вопрос не нужны."""
    async with core.LOCK:
        b = await state.load()
        t = next((t for t in b.phones.values() if t.get("holder") == "person:" + name and not t.get("removed")
                  and not t.get("virtual")), None)
        if t:
            x = Ask(b, {}, who, uid)
            await core.commit(Made("Телефон возвращён", f"{_model(t)} · {b.name(name)} → {FREE}", "Телефоны", _phone_keys(x, t),
                                   [_phone_put(x, t, **_phone_back(x, t), status=FREE)], locked=True), who, uid)


# ── линии районов ───────────────────────────────────────────────────────────
@op("line.set")
async def line_set(x: Ask) -> Made | None:
    """Номер линии района. В базе — только отличие от настройки сервера."""
    lid = str(x.a.get("id") or "")
    l = x.b.lines.get(lid)
    if not l:
        raise Stale("line:" + lid)
    x.check("line:" + lid)
    v = _number(x, x.a, "number", lid)
    if state.digits(v) == state.digits(l["number"]):
        return None
    now = None if state.digits(v) == state.digits(l["env"]) else {"number": v, "by": x.who, "at": core.now()}
    return Made("Номер изменён", line(OFFICE_CODES[l["oid"]], l["label"], f"{state.number_show(l['number']) or '—'} → {state.number_show(v)}"), "Телефоны",
                ["line:" + lid], [core.put("hub_lines", lid, l["doc"], now)])


async def lines_load() -> None:
    """Номера, поправленные в «Районах», — туда, откуда их берут остальные."""
    offices.LINE_OVER.clear()
    offices.LINE_OVER.update({str(d["_id"]): str(d["number"]) for d in await core.rows("hub_lines") if d.get("number")})


# ── прочее: планшеты, ключи, жильё ──────────────────────────────────────────
HOME = "Жильё"
ITEM_GROUPS = ("Планшеты", "Ключи", HOME, "Другое")


def _thing(x: Ask, iid) -> dict:
    i = x.b.items.get(str(iid or ""))
    if not i or i.get("removed"):
        raise Stale(f"item:{iid}")
    return i


def _item_word(x: Ask, i: dict, skip: str = "") -> str:
    return ", ".join(_whose(x, h["id"]) for h in i.get("holders") or [] if h["id"] != skip) or "свободно"


def _item_keys(x: Ask, i: dict, *more) -> list:
    return ["item:" + str(i["_id"]), *[x.b.holder_key(h["id"]) for h in i.get("holders") or []], *more]


def _item_back(x: Ask, i: dict, holders: list) -> dict:
    """Вещь забрали у holders: их время — в «Кто держал раньше»."""
    gone = [h for h in i.get("holders") or [] if h["id"] in holders]
    left = [h for h in i.get("holders") or [] if h["id"] not in holders]
    past = [{"id": h["id"], "start": str(h.get("since") or i.get("since") or ""), "end": x.b.day} for h in gone]
    return {"holders": left, "prev": past + list(i.get("prev") or []), **({} if left else {"since": x.b.day})}


def _item_edit(x: Ask, i: dict, **new) -> dict | None:
    return core.edit("hub_items", str(i["_id"]), i, **new, by=x.who, at=core.now())


def _group(x: Ask) -> str:
    """Группа вещи; «ключи» и «Ключи» — одна."""
    v = text(x.a, "group", 32, need=True)
    known = list(ITEM_GROUPS) + [str(i.get("group") or "") for i in x.b.items.values()]
    return next((g for g in known if fold(g) == fold(v)), v)


@op("item.add")
async def item_add(x: Ask) -> Made:
    name, group = text(x.a, "name", 40, need=True), _group(x)
    iid = core.new_id("item")
    doc = {"group": group, "name": name, "address": text(x.a, "address", 40), "note": text(x.a, "note", 80), "holders": [],
           "since": x.b.day, "prev": [], "removed": False, "by": x.who, "at": core.now()}
    return Made("Вещь добавлена", line(name, group, "свободно"), "Прочее", ["item:" + iid],
                [core.put("hub_items", iid, None, doc)], back=f"{name} → запись убрана",
                pairs=[["Вещь", name], ["Группа", group], ["Состояние", "свободно"]], open=["item", iid])


@op("item.edit")
async def item_edit(x: Ask) -> Made | None:
    i = _thing(x, x.a.get("id"))
    x.check("item:" + str(i["_id"]))
    new = {"name": text(x.a, "name", 40, need=True), "address": text(x.a, "address", 40), "note": text(x.a, "note", 80)}
    diff = [("", i.get(k), v) for k, v in new.items() if (i.get(k) or "") != v]
    if not diff:
        return None
    do, undo = shift(diff)
    return Made("Вещь изменена", line(new["name"], do), "Прочее", _item_keys(x, i), [_item_edit(x, i, **new)],
                back=line(new["name"], undo))


@op("item.remove")
async def item_remove(x: Ask) -> Made:
    i = _thing(x, x.a.get("id"))
    x.check("item:" + str(i["_id"]))
    return Made("Запись убрана", f"{i['name']} · {_item_word(x, i)} → убрано из списка", "Прочее", _item_keys(x, i),
                [_item_edit(x, i, **_item_back(x, i, [h["id"] for h in i.get("holders") or []]), removed=True)])


@op("item.give")
async def item_give(x: Ask) -> Made:
    """Выдать вещь. У жилья жильцов несколько и это только люди; всё остальное
    — у кого-то одного: человек, район, офис или машина."""
    i = _thing(x, x.a.get("id"))
    x.check("item:" + str(i["_id"]))
    to, home, held = x.b.holder(x.a.get("to")), i.get("group") == HOME, list(i.get("holders") or [])
    if home and not to.startswith("person:"):
        raise Refuse("bad_holder", at="to", status=400)
    if any(h["id"] == to for h in held) or (held and not home):
        raise Stale("item:" + str(i["_id"]))
    who, was = x.b.holder_name(to), _item_word(x, i)
    after = f"{was}, {who}" if held else who
    new = {"holders": held + [{"id": to, "since": x.b.day}], **({} if held else {"since": x.b.day})}
    return Made("Вещь выдана", f"{i['name']} · {was} → {after}", "Прочее", _item_keys(x, i, x.b.holder_key(to)),
                [_item_edit(x, i, **new)],
                pairs=[["Вещь", i["name"]], ["Откуда", was], ["Кому", who], ["С какого дня", said(x.b.day, x.b.day)]])


@op("item.take")
async def item_take(x: Ask) -> Made:
    i = _thing(x, x.a.get("id"))
    x.check("item:" + str(i["_id"]))
    h = next((h for h in i.get("holders") or [] if x.b.held_by(h["id"]) == str(x.a.get("from") or "")), None)
    if not h:
        raise Stale("item:" + str(i["_id"]))
    return Made("Забрали", f"{i['name']} · {_whose(x, h['id'])} → {_item_word(x, i, h['id'])}", "Прочее", _item_keys(x, i),
                [_item_edit(x, i, **_item_back(x, i, [h["id"]]))])


# ── люди ────────────────────────────────────────────────────────────────────
def _move_driver(x: Ask, name: str, oid: str) -> dict | None:
    """Водитель теперь здесь. Вернулся на свой район — перестановки нет."""
    now = None if oid == staff.base_district(name) else {"district": oid, "at": core.now()}
    return core.put("driver_map", name, x.b.dmoves.get(name), now)


def _move_operator(x: Ask, oid: str, name: str) -> dict | None:
    now = None if name == staff.base_operator(oid) else {"operator": name, "at": core.now()}
    return core.put("staff_map", oid, x.b.moves.get(oid), now)


def join_operator(x: Ask, p: dict) -> dict | None:
    """Оператор, вписанный в ведомость руками, встаёт в списки операторов
    (op_access) — первой же перестановкой или ссылкой."""
    doc = x.b.docs.get(p["id"]) or {}
    if p["role"] not in (OPERATOR, LEAD) or not doc.get("manual") or doc.get("hub") or p["id"] != p["name"]:
        return None
    return core.edit("fin_people", p["id"], doc, hub=True)


@op("person.area")
async def person_area(x: Ask) -> Made | None:
    p, code = x.person(x.a.get("id"), DRIVER), str(x.a.get("area") or "")
    x.check("person:" + p["id"])
    if code not in OID or not p["roster"]:
        raise Refuse("bad_area", at="area", status=400)
    if code == p["area"]:
        return None
    return Made("Район изменён", f"{p['name']} · {p['area']} → {code}", "Команда", ["person:" + p["id"]],
                [_move_driver(x, p["id"], OID[code])])


@op("roster")
async def roster(x: Ask) -> Made | None:
    """Перестановки одним сохранением: водители по районам и операторы районов.
    Черновик приходит с тем, что было на экране: разошлось — не меняем ничего."""
    draft = x.a.get("draft") if isinstance(x.a.get("draft"), dict) else {}
    do, back, keys, changes, joined = [], [], [], [], {}
    for key, d in draft.items():
        kind, _, rid = str(key).partition(":")
        d = d if isinstance(d, dict) else {}
        base, nxt = str(d.get("base") or ""), str(d.get("next") or "")
        if kind == "area":
            a = x.b.areas.get(rid)
            if not a or a["op"] != base:
                raise Stale(key)
            if base == nxt:
                continue
            new = x.person(nxt, OPERATOR, LEAD)
            do.append(f"{rid} · оператор · {x.b.name(base) or 'без оператора'} → {new['name']}")
            back.append(f"{rid} · оператор · {new['name']} → {x.b.name(base) or 'без оператора'}")
            keys += [key, "person:" + base if x.b.person(base) else "", "person:" + nxt]
            changes.append(_move_operator(x, OID[rid], new["name"]))
            joined[new["id"]] = join_operator(x, new)
        elif kind == "person":
            p = x.person(rid, DRIVER)
            if p["area"] != base:
                raise Stale(key)
            if nxt not in OID or not p["roster"]:
                raise Refuse("bad_area", at=key, status=400)
            if base == nxt:
                continue
            do.append(f"{p['name']} · {base} → {nxt}")
            back.append(f"{p['name']} · {nxt} → {base}")
            keys.append(key)
            changes.append(_move_driver(x, rid, OID[nxt]))
        else:
            raise Refuse("bad_key", status=400)
    if not do:
        return None
    return Made("Перестановки сохранены", line(*do), "Команда", keys, changes + list(joined.values()), back=line(*back))


ROLES_BY_OWNER = (LEAD, STAR)


def new_driver(x: Ask, name: str, oid: str) -> dict:
    """Водитель встаёт в реестр на район. Входа ещё нет: его даёт ссылка."""
    if any(r.get("name") == name for r in staff.roster_rows()):
        raise Refuse("name_taken", at="name")                # под этим именем в реестре уже есть запись
    return core.put("drivers", name, None, {"telegram_id": None, "code": None, "district": oid, "test": False,
                                            "created_at": core.now(), "created_by": x.uid})


def _new_name(x: Ask, src: dict) -> str:
    """Имя нового человека. По имени ходят оклад, смены и деньги, поэтому
    второго с тем же именем не бывает — ни среди уехавших, ни у убранных."""
    name = text(src, "name", 40, need=True)
    if len(name) < 2:
        raise Refuse("empty", at="name", status=400)
    same = next((p for p in x.b.people.values() if fold(name) in (fold(p["name"]), fold(p["id"]))), None)
    if same and same["left"]:
        raise Refuse("away", at="name", id=same["id"], gone=same["left"])
    if same or trainee.name_taken(name, list(x.b.docs.values())):
        raise Refuse("name_taken", at="name", id=same["id"] if same else "")
    return name


@op("person.add")
async def person_add(x: Ask) -> Made:
    """Новый человек в одной из пяти ролей. Входа в приложение это ещё не даёт:
    ссылку выдают отдельно. Оклад тоже отдельно, в «Зарплатах»."""
    role, now, today = str(x.a.get("role") or ""), core.now(), x.b.day
    if role not in (DRIVER, TRAINEE, OPERATOR, LEAD, STAR):
        raise Refuse("bad_role", at="role", status=400)
    if role in ROLES_BY_OWNER and not x.can_manage:
        raise Refuse("owner_only", at="role", status=403)
    name = _new_name(x, x.a)
    person = {"hidden": False, "by": x.who, "at": now, "created": now, "work": [{"from": today, "to": ""}]}
    keys, changes, note, back, plate, pics, summary = ["person:" + name], [], "", [], "", [], ""
    if role == DRIVER:
        code = str(x.a.get("area") or "")
        if code not in OID:
            raise Refuse("no_area", at="area", status=400)
        changes = [new_driver(x, name, OID[code]), core.put("fin_people", name, None, person)]
        place, more = code, ["Машина", "не закреплена"]
        if x.a.get("car"):
            c = x.car(x.a["car"])
            x.check("car:" + str(c["_id"]))
            if c.get("driver") or c.get("repair"):
                raise Refuse("car_busy", at="car")
            hand = await _hand(x, c, name)
            changes += hand.changes
            plate, pics, summary = str(c.get("plate") or ""), hand.pics, hand.summary
            keys.append("car:" + str(c["_id"]))
            more = ["Машина", plate]
    elif role == TRAINEE:
        mentor = x.b.here(x.a.get("mentor"))
        if not mentor or mentor["role"] != DRIVER or not mentor["roster"]:
            raise Refuse("no_mentor", at="mentor", status=400)
        first = day(x.a, "first") or today
        if first > today:
            raise Refuse("future_day", at="first", status=400)
        place = mentor["area"]
        # Питание — с сегодняшнего дня: прошедшие дни уже собраны (trainee.py).
        changes = [core.put("fin_people", name, None, {
            **person, "role": trainee.ROLE, "work": [{"from": first, "to": "", "tr": True}],
            "trainee": {"mentor": mentor["id"], "district": OID.get(place, ""), "since": today, "by": x.who,
                        "at": now.isoformat()}})]
        keys.append("person:" + mentor["id"])
        more = [["Наставник", mentor["name"]], ["Первый день", full(first)]]
    else:
        kind = {OPERATOR: {"role": "operator"}, LEAD: {"role": "senior"}, STAR: {"role": "other", "post": "star"}}[role]
        # hub — заведён здесь: по этой отметке его видят списки операторов (op_access)
        changes = [core.put("fin_people", name, None, {**person, **kind, "manual": True, "hub": True})]
        place, more = {OPERATOR: "без района", LEAD: "все районы", STAR: "STAR"}[role], ["Доступ", "не выдан"]
        zones = x.a.get("zones") or [] if role == OPERATOR else []
        for z in zones:
            code, was = str((z or {}).get("area") or ""), str((z or {}).get("planned") or "")
            a = x.b.areas.get(code)
            if not a:
                raise Refuse("bad_area", at="zones", status=400)
            if a["op"] != was:
                raise Refuse("zones_changed", at="zones")
            old = x.b.name(was) or "без оператора"
            back.append(f"{code} · {name} → {old}")
            note = ", ".join(filter(None, [note, f"{code} · {old} → {name}"]))
            keys += ["area:" + code, "person:" + was if x.b.person(was) else ""]
            changes.append(_move_operator(x, OID[code], name))
        if zones:
            place = ", ".join(str(z["area"]) for z in zones)
    label = {OPERATOR: "Сегодня", STAR: "Приложение", LEAD: "Районы"}.get(role, "Район")
    return Made(role + " добавлен", line(name, role.lower(), note or place, plate, summary), "Команда", keys, changes,
                back=line(f"{name} → запись убрана", *back), pics=pics, invite=name, open=["person", name],
                pairs=[["Имя", name], [label, place], *(more if isinstance(more[0], list) else [more]),
                       *([["Осмотр · " + plate, summary]] if summary else [])])


# ── осмотр машины ───────────────────────────────────────────────────────────
def km_read(x: Ask, src: dict, c: dict, low: int | None = None) -> int | None:
    """Пробег, вписанный старшим; пусто — не вписали. Меньше прошлого, прыжок
    или слишком короткое число переспрашиваем, как у водителя (car_intake.ASK):
    прошлое показание тоже бывает ошибкой."""
    if not re.sub(r"\s", "", str("" if src.get("km") is None else src["km"])):
        return None
    last = x.b.low_km(c) if low is None else low
    n, why = ci.check_km(src["km"], {"km": last} if last else None)
    if why in ci.ASK and src.get("sure"):
        why = ""
    if why:
        cid = str(c.get("_id") or "")
        raise Refuse("km_ask" if why in ci.ASK else "bad_km", at="km", status=409 if why in ci.ASK else 400,
                     why=why, km=n, last=last, car=cid)
    return n


def reading(x: Ask, c: dict, km: int, why: str, on: str, at: datetime, note: str = "", exam: str = "") -> dict:
    """Показание одометра от старшего — такая же строка журнала, без снимка."""
    cid = str(c["_id"])
    return core.put("car_intakes", f"{x.who}:{cid}:{at.strftime('%Y%m%d%H%M%S%f')}", None, {
        "driver": x.who, "at": at, "car_id": cid, "plate": str(c.get("plate") or ""), "model": str(c.get("model") or ""),
        "color": str(c.get("color") or ""), "km": km, "photo": False, "thumb": "", "why": why, "day": on, "note": note,
        "by_senior": True, **({"exam": exam} if exam else {})})


def exam_label(e: dict | None) -> str:
    if not e or not e.get("looked"):
        return "Нет осмотра"
    return "Без изменений" if e.get("same") else line(*e.get("areas") or []) or "Без повреждений"


@dataclass
class Hand:
    """Машина сменила руки: изменения, осмотр и слова о нём."""
    changes: list
    exam: dict | None = None
    summary: str = ""
    pics: list = field(default_factory=list)


async def _hand(x: Ask, c: dict, to: str, on: str = "", gone: bool = False) -> Hand:
    """Отдать машину водителю to, забрать ("") или передать. Осмотр и пробег —
    сколько заполнили; ничего — значит, без осмотра. gone — машины в списке
    больше не будет, поле водителя править незачем."""
    cid, frm, at, on = str(c["_id"]), str(c.get("driver") or ""), core.now(), on or x.b.day
    got = (x.a.get("exams") or {}).get(cid) if isinstance(x.a.get("exams"), dict) else None
    e = got if isinstance(got, dict) else {}
    base = x.b.exam_now(c) if frm else None
    km, st = km_read(x, e, c), str(e.get("state") or "")
    if st not in ("", "ok", "damage"):
        raise Refuse("bad_state", status=400)
    pics, dial = await _pics(e.get("pics")), (await _pics([e.get("dial")]) or [""])[0]
    marks, note = [z for z in CAR_AREAS if z in (e.get("areas") or [])], text(e, "note", 180)
    if st == "damage" and not (marks or note or pics or (base or {}).get("areas")):
        raise Refuse("empty_review", at="state", status=400, car=cid)
    changes, rec, summary = [], None, ""
    if km is not None or st or pics or dial:
        same = bool(base) and bool(base.get("looked")) and st == "ok"
        rec = {"_id": core.new_id("exam"), "car": cid, "from": frm, "to": to, "day": on, "time": core.clock(at), "by": x.who,
               "baseline": str(base["_id"]) if base else "", "km": km, "same": same, "looked": bool(st),
               "areas": list(base["areas"]) if same else [] if st != "damage" else marks or
               ([] if (base or {}).get("areas") else ["Другое"]),
               "note": base.get("note") or "" if same else note if st == "damage" else "", "pics": pics, "dial": dial, "at": at}
        changes.append(core.put("hub_exams", rec["_id"], None, {k: v for k, v in rec.items() if k != "_id"}))
        if km is not None:
            changes.append(reading(x, c, km, "exam", on, at, exam=rec["_id"]))
        gain = km - int(base["km"]) if base and base.get("km") and km is not None else 0
        summary = line(kms(km) if km is not None else "", f"+{kms(gain)}" if gain > 0 else "", exam_label(rec) if st else "")
    if frm:
        changes.append(core.put("hub_drives", core.new_id("drive"), None, {
            "car": cid, "driver": frm, "start": core.day_of(c.get("at")), "end": on, "at": at,
            "before": str(base["_id"]) if base else "", "after": rec["_id"] if rec else ""}))
    if not gone:
        changes.append(core.edit("cars", cid, c, driver=to, at=at, by=x.uid))
    return Hand(changes, rec, summary, pics + ([dial] if dial else []))


def _with_exams(said_: str, hands: list) -> str:
    """hands — [(номер, Hand)]: у одной машины осмотр дописан строкой, у двух — с номерами."""
    got = [(plate, h.summary) for plate, h in hands if h.summary]
    return line(said_, *([got[0][1]] if len(hands) == 1 and got else [f"{p} {s}" for p, s in got]))


# ── машины ──────────────────────────────────────────────────────────────────
def _plate(c: dict) -> str:
    return str(c.get("plate") or "")


def _drives(x: Ask, c: dict) -> str:
    """У кого машина — словом."""
    who = str(c.get("driver") or "")
    return x.b.name(who) if who else "без водителя" if c.get("repair") else "свободна"


def _car_fields(x: Ask, src: dict, skip: str = "") -> dict:
    """Поля машины. У прежних машин цвет записан не везде: такую правят и без
    него — так же считает страница. Записанный пустым не стереть."""
    old = x.b.cars.get(skip)
    f = {"model": text(src, "model", 40, need=True), "color": text(src, "color", 24, need=not old or bool(old.get("color"))),
         "plate": text(src, "plate", 16, need=True).upper()}
    key = db.car_plate_key(f["plate"])
    if not key:
        raise Refuse("empty", at="plate", status=400)
    if any(db.car_plate_key(c.get("plate")) == key for cid, c in x.b.cars.items() if cid != skip):
        raise Refuse("dup_plate", at="plate")
    return f


def _new_car(x: Ask, f: dict, **more) -> tuple:
    cid, now = "car_" + core.new_id("x")[2:], core.now()
    doc = {**f, "driver": "", "at": now, "by": x.uid, "created_at": now, **more}
    return cid, core.put("cars", cid, None, doc)


@op("car.add")
async def car_add(x: Ask) -> Made:
    f = _car_fields(x, x.a)
    cid, ch = _new_car(x, f, own=True)
    return Made("Машина добавлена", f"{f['plate']} · свободна", "Машины", ["car:" + cid], [ch],
                back=f"{f['plate']} → запись убрана", open=["car", cid],
                pairs=[["Номер", f["plate"]], ["Модель", f["model"]], ["Цвет", f["color"]], ["Состояние", "свободна"]])


@op("car.edit")
async def car_edit(x: Ask) -> Made | None:
    c = x.car(x.a.get("id"))
    cid = str(c["_id"])
    x.check("car:" + cid)
    new = _car_fields(x, x.a, cid)
    diff = [("", c.get(k), new[k]) for k in ("plate", "model", "color") if str(c.get(k) or "") != new[k]]
    if not diff:
        return None
    do, undo = shift(diff)
    lead = "" if new["plate"] != _plate(c) else _plate(c)
    return Made("Машина изменена", line(lead, do), "Машины", ["car:" + cid],
                [core.edit("cars", cid, c, **new, edited_at=core.now(), edited_by=x.uid)], back=line(lead, undo))


@op("car.own")
async def car_own(x: Ask) -> Made:
    """Чья машина. О прежних машинах «своя» или «в аренде» не записано: отметить
    своей можно только ту, что ни за каким рентом не стоит."""
    c = x.car(x.a.get("id"))
    cid = str(c["_id"])
    x.check("car:" + cid)
    if x.b.lease(cid) or c.get("rent"):
        raise Refuse("leased")
    if c.get("own"):
        raise Stale("car:" + cid)
    return Made("Машина изменена", f"{_plate(c)} · не указано → своя", "Машины", ["car:" + cid],
                [core.edit("cars", cid, c, own=True)])


def _off(x: Ask, c: dict, **more) -> list:
    """Машины больше нет в списке. Запись не стирается — уходит в «убранные»,
    и возврат кладёт её на место."""
    cid = str(c["_id"])
    return [core.put("cars", cid, c, None),
            core.put("hub_cars_off", cid, None, {**{k: v for k, v in c.items() if k != "_id"}, "driver": "", "off_at": core.now(),
                                                 "off_by": x.who, **more})]


def _things_in(x: Ask, cid: str) -> list:
    return [i for i in x.b.items.values() if not i.get("removed")
            and any(h["id"] == "car:" + cid for h in i.get("holders") or [])]


@op("car.remove")
async def car_remove(x: Ask) -> Made:
    c = x.car(x.a.get("id"))
    cid, things = str(c["_id"]), _things_in(x, str(c["_id"]))
    x.check("car:" + cid, *["item:" + str(i["_id"]) for i in things])
    if c.get("repair"):
        raise Refuse("in_repair")
    if x.b.lease(cid):
        raise Refuse("leased")
    hand = await _hand(x, c, "", gone=True) if c.get("driver") else Hand([])
    return Made("Машина удалена", _with_exams(f"{_plate(c)} · удалена из списка", [("", hand)]), "Машины",
                ["car:" + cid, "person:" + c["driver"] if c.get("driver") else "", *["item:" + str(i["_id"]) for i in things]],
                hand.changes + [_item_edit(x, i, **_item_back(x, i, ["car:" + cid])) for i in things] + _off(x, c),
                back=f"{_plate(c)} → снова в списке", pics=hand.pics)


@op("car.driver")
async def car_driver(x: Ask) -> Made:
    """Закрепить машину за водителем. Занята — забрать у прежнего (он без
    машины) или поменяться: прежний садится на машину этого."""
    c, p, swap = x.car(x.a.get("id")), x.person(x.a.get("to"), DRIVER), bool(x.a.get("swap"))
    cid, out, mine = str(c["_id"]), str(c.get("driver") or ""), x.b.cars_of(p["id"])
    x.check("car:" + cid, *["car:" + str(y["_id"]) for y in mine])
    if not (p["roster"] or p["test"]) or out == p["id"]:
        raise Stale("car:" + cid)
    if c.get("repair"):
        raise Refuse("in_repair")
    if out and not x.b.here(out):
        raise Refuse("not_returned")                         # сначала забрать у уехавшего
    old = mine[0] if mine else None
    if swap and (not old or old.get("repair") or not out):
        raise Stale("car:" + cid)
    hands = [(_plate(c), await _hand(x, c, p["id"]))]
    facts, back = [f"{p['name']} → {_plate(c)}"], [f"{_plate(c)} → {_drives(x, c)}"]
    if out:
        facts.append(f"{x.b.name(out)} → {_plate(old) if swap else 'без машины'}")
    for y in mine:
        to = out if swap and y is old else ""
        hands.append((_plate(y), await _hand(x, y, to)))
        back.append(f"{_plate(y)} → {p['name']}")
        if not to:
            facts.append(f"{_plate(y)} → {'в ремонте' if y.get('repair') else 'свободна'}")
    return Made("Машины обменяли" if swap else "Водитель изменён" if out else "Водитель назначен",
                _with_exams(line(*facts), hands), "Машины",
                ["car:" + cid, "person:" + p["id"], *["car:" + str(y["_id"]) for y in mine], "person:" + out if out else ""],
                [ch for _, h in hands for ch in h.changes], back=line(*back), pics=[i for _, h in hands for i in h.pics])


@op("car.take")
async def car_take(x: Ask) -> Made:
    c = x.car(x.a.get("id"))
    cid, out = str(c["_id"]), str(c.get("driver") or "")
    x.check("car:" + cid)
    if not out:
        raise Stale("car:" + cid)
    hand, to = await _hand(x, c, ""), "в ремонте" if c.get("repair") else "свободна"
    return Made("Машину забрали", _with_exams(f"{_plate(c)} · {x.b.name(out)} → {to}", [("", hand)]), "Машины",
                ["car:" + cid, "person:" + out], hand.changes, back=f"{_plate(c)} · {to} → {x.b.name(out)}", pics=hand.pics)


@op("car.km_ask")
async def car_km_ask(x: Ask) -> Made:
    """«Переснять»: показание гасится, водитель снимает заново перед сменой."""
    c = x.car(x.a.get("id"))
    cid, who = str(c["_id"]), str(c.get("driver") or "")
    x.check("car:" + cid)
    r = next((r for r in x.b.readings if str(r["_id"]) == str(x.a.get("reading") or "")), None)
    if not r or r.get("void") or str(r.get("car_id") or "") != cid or not who or str(r.get("driver") or "") != who \
            or c.get("repair") or not x.b.here(who):
        raise Stale("reading")
    return Made("Запрошен новый снимок", f"{_plate(c)} · ждём пробег", "Машины", ["car:" + cid, "person:" + who],
                [core.edit("car_intakes", str(r["_id"]), r, void=True, void_by=x.who, void_at=core.now())],
                back=f"{_plate(c)} → {kms(int(r.get('km') or 0) or None)}")


@op("car.km_skip")
async def car_km_skip(x: Ask) -> Made:
    """«Пропустить»: смену водитель откроет без снимка. Строка в журнале всё
    равно остаётся: пропустили — такой же факт, как пробег."""
    c = x.car(x.a.get("id"))
    cid, who, why = str(c["_id"]), str(c.get("driver") or ""), state._need(x.b, c)
    x.check("car:" + cid)
    if not why:
        raise Stale("car:" + cid)
    at = core.now()
    return Made("Показание пропущено", f"{_plate(c)} · показание пропущено", "Машины", ["car:" + cid, "person:" + who],
                [core.put("car_intakes", f"{who}:{cid}:{at.strftime('%Y%m%d%H%M%S%f')}", None, {
                    "driver": who, "at": at, "car_id": cid, "plate": _plate(c), "model": str(c.get("model") or ""),
                    "skipped": True, "skip_by": x.who, "note": "", "why": why, "day": x.b.day,
                    "since": staff.work_since(who) or ""})], back=f"{_plate(c)} · ждём пробег")


@op("car.repair_in")
async def car_repair_in(x: Ask) -> Made:
    c = x.car(x.a.get("id"))
    cid, at = str(c["_id"]), core.now()
    x.check("car:" + cid)
    if c.get("repair"):
        raise Stale("car:" + cid)
    note, km = text(x.a, "note", 200, need=True), km_read(x, x.a, c)
    was, read = "с водителем" if c.get("driver") else "свободна", None
    if km is not None:
        read = reading(x, c, km, "repair", x.b.day, at, note)
    job = {"car_id": cid, "plate": _plate(c), "model": str(c.get("model") or ""), "color": str(c.get("color") or ""),
           "driver": str(c.get("driver") or ""), "out_at": at, "out_by": x.who, "out_km": km or 0,
           "out_reading": read["id"] if read else "", "note": note, "back_at": None}
    return Made("Машина в ремонте", f"{_plate(c)} · {was} → в ремонте", "Машины",
                ["car:" + cid, "person:" + c["driver"] if c.get("driver") else ""],
                [read, core.put("car_repairs", f"{cid}:{at.strftime('%Y%m%d%H%M%S%f')}", None, job),
                 core.edit("cars", cid, c, repair={"at": at.isoformat(), "by": x.who, "km": km or 0, "note": note})],
                pairs=[["Машина", line(_plate(c), c.get("model"))], ["Состояние", "в ремонте"],
                       *([["Водитель", _drives(x, c)]] if c.get("driver") else []), ["Что с машиной", note],
                       ["Пробег при сдаче", kms(km)]])


@op("car.repair_out")
async def car_repair_out(x: Ask) -> Made:
    c = x.car(x.a.get("id"))
    cid, at, fix = str(c["_id"]), core.now(), c.get("repair") or {}
    x.check("car:" + cid)
    if not fix:
        raise Stale("car:" + cid)
    done, km = text(x.a, "note", 200), km_read(x, x.a, c)
    to, read = "с водителем" if c.get("driver") else "свободна", None
    if km is not None:
        read = reading(x, c, km, "repair_back", x.b.day, at, done)
    ends = {"back_at": at, "back_by": x.who, "back_km": km or 0, "back_reading": read["id"] if read else "", "done": done}
    job = next((r for r in x.b.repairs if str(r.get("car_id") or "") == cid and not r.get("back_at")), None)
    if job:
        log_ = core.edit("car_repairs", str(job["_id"]), job, **ends)
    else:                                                    # отметка на машине есть, а строки журнала к ней нет
        log_ = core.put("car_repairs", f"{cid}:{at.strftime('%Y%m%d%H%M%S%f')}", None, {
            "car_id": cid, "plate": _plate(c), "model": str(c.get("model") or ""), "color": str(c.get("color") or ""),
            "driver": str(c.get("driver") or ""), "out_at": core.when(fix.get("at")) or at, "out_by": str(fix.get("by") or ""),
            "out_km": int(fix.get("km") or 0), "out_reading": "", "note": str(fix.get("note") or ""), **ends})
    gain = km - int(fix["km"]) if km is not None and fix.get("km") else None
    return Made("Машину забрали", f"{_plate(c)} · в ремонте → {to}", "Машины",
                ["car:" + cid, "person:" + c["driver"] if c.get("driver") else ""],
                [read, log_, core.edit("cars", cid, c, repair=None)],
                pairs=[["Машина", line(_plate(c), c.get("model"))], ["Состояние", to],
                       *([["Водитель", _drives(x, c)]] if c.get("driver") else []), ["Что чинили", done or "—"],
                       ["Пробег при выдаче", kms(km)],
                       ["Простой", days_said(max(0, between(core.day_of(fix.get("at")) or x.b.day, x.b.day)))],
                       ["В сервисе", "—" if gain is None else "+" + kms(gain)]])


# ── рентакары ───────────────────────────────────────────────────────────────
RENT_FIELDS = (("name", "Название", 40), ("contact", "Контакт", 40), ("phone", "Телефон", 24), ("address", "Адрес", 80),
               ("note", "Условия", 120))


def _rent(x: Ask, rid) -> dict:
    r = x.b.rents.get(str(rid or ""))
    if not r:
        raise Stale(f"rent:{rid}")
    return r


def _rent_fields(x: Ask, src: dict, skip: str = "") -> dict:
    f = {k: text(src, k, n, need=k == "name") for k, _, n in RENT_FIELDS}
    if f["phone"] and not phone_ok(f["phone"]):
        raise Refuse("bad_phone", at="phone", status=400)
    same = x.b.rent_named(f["name"])
    if same and same["id"] != skip:
        raise Refuse("dup_rent", at="name", id=same["id"])
    return f


def _rent_put(x: Ask, r: dict, **new) -> dict | None:
    """Запись рентакара. О том, что пришёл из «Финансов», её ещё нет: заводится
    с названием статьи — по нему они и связаны."""
    mark = {"by": x.who, "at": core.now()}
    if r["doc"]:
        return core.edit("hub_rents", r["id"], r["doc"], **new, **mark) if new else None
    keep = {k: r[k] for k in ("name", "contact", "phone", "address", "note")}
    return core.put("hub_rents", r["id"], None, {**keep, "line": r["line"] or r["name"], **new, **mark})


@op("rent.add")
async def rent_add(x: Ask) -> Made:
    f = _rent_fields(x, x.a)
    rid = core.new_id("rent")
    return Made("Рентакар добавлен", f"{f['name']} · добавлен", "Машины", ["rent:" + rid],
                [core.put("hub_rents", rid, None, {**f, "line": "", "by": x.who, "at": core.now()})],
                back=f"{f['name']} → запись убрана", pairs=[[t, f[k]] for k, t, _ in RENT_FIELDS if f[k]], open=["rent", rid])


@op("rent.edit")
async def rent_edit(x: Ask) -> Made | None:
    r = _rent(x, x.a.get("id"))
    x.check("rent:" + r["id"])
    f = _rent_fields(x, x.a, r["id"])
    if r["line"] and f["name"] != r["name"]:
        raise Refuse("linked_name", at="name")               # название — статья «Финансов», правят его там
    diff = [(t, r[k], f[k]) for k, t, _ in RENT_FIELDS if r[k] != f[k]]
    if not diff:
        return None
    do, undo = shift(diff)
    return Made("Рентакар изменён", line(r["name"], do), "Машины", ["rent:" + r["id"]],
                [_rent_put(x, r, **{k: f[k] for k, _, _ in RENT_FIELDS if r[k] != f[k]})], back=line(f["name"], undo))


async def rent_renamed(was: str, name: str) -> None:
    """Статью аренды переименовали в «Финансах» — рентакар остаётся тем же, с
    контактами и договорами: запись переезжает на новое название."""
    async with core.LOCK:
        for d in await core.rows("hub_rents"):
            if fold(was) in (fold(d.get("line")), fold(d.get("name"))):
                await core.box("hub_rents").update_one({"_id": d["_id"]}, {"$set": {"line": name, "name": name}})


# ── договоры ────────────────────────────────────────────────────────────────
def _deal(x: Ask, aid) -> dict:
    a = x.b.contracts.get(str(aid or ""))
    if not a or a.get("returned"):
        raise Stale(f"contract:{aid}")
    x.check(f"contract:{aid}")
    return a


def _deal_keys(a: dict, aid: str, *more) -> list:
    return ["contract:" + aid, "car:" + a["car"], "rent:" + a["rent"], *more]


def _terms_in(x: Ask, rent: str, skip: str = "") -> dict:
    """Поля договора из формы. Суммы, срока оплаты и залога здесь нет: они у
    рентакара целиком, в «Финансах»."""
    name, today = text(x.a, "name", 32, need=True), x.b.day
    if rent and any(fold(a.get("name")) == fold(name) for aid, a in x.b.contracts.items() if a.get("rent") == rent and aid != skip):
        raise Refuse("dup_contract", at="name")
    start, end = day(x.a, "start", need=True), day(x.a, "end", need=True)
    if start > today:
        raise Refuse("future_start", at="start", status=400)
    if end < start:
        raise Refuse("early_end", at="end", status=400)
    f = {"name": name, "start": start, "end": end, "baseKm": whole(x.a, "baseKm"), "limit": whole(x.a, "limit"),
         "extra": fils(x.a, "extra"), "note": text(x.a, "note", 120)}
    if f["extra"] is not None and f["limit"] is None:
        raise Refuse("empty", at="limit", status=400)
    return f


def _base_km(x: Ask, c: dict, f: dict) -> None:
    """Пробег при получении не больше того, что машина уже показала после."""
    last = x.b.last_km(str(c.get("_id") or ""))
    if f["baseKm"] is not None and last and ci.rec_day(last) >= f["start"] and int(last["km"]) < f["baseKm"]:
        raise Refuse("base_km", at="baseKm", km=int(last["km"]))


def _to_rent(x: Ask, c: dict, rent: str) -> dict | None:
    """Машина — за рентакаром, той же привязкой, что в «Финансах». Стоит за
    другим — сначала спросить: переставить её может и «Бюджет»."""
    was = str(c.get("rent") or "")
    if fold(was) == fold(rent) and was:
        return None
    if was and not x.a.get("confirm"):
        raise Refuse("other_rent", at="rent", rent=was)
    return core.edit("cars", str(c["_id"]), c, rent=rent, rent_at=core.now(), rent_by=x.who, own=None)


@op("contract.add")
async def contract_add(x: Ask) -> Made:
    """Договор аренды. Машину и рентакар можно завести той же записью."""
    new_rent, new_car = x.a.get("rent") == "new", x.a.get("car") == "new"
    changes: list = []
    if new_rent:
        rf = _rent_fields(x, x.a.get("newRent") if isinstance(x.a.get("newRent"), dict) else {})
        rid, company = core.new_id("rent"), rf["name"]
        changes.append(core.put("hub_rents", rid, None, {**rf, "line": "", "by": x.who, "at": core.now()}))
    else:
        r = _rent(x, x.a.get("rent"))
        x.check("rent:" + r["id"])
        rid, company = r["id"], r["name"]
        changes.append(_rent_put(x, r))
    f = _terms_in(x, "" if new_rent else rid)
    if new_car:
        cf = _car_fields(x, x.a.get("newCar") if isinstance(x.a.get("newCar"), dict) else {})
        cid, ch = _new_car(x, cf, rent=company, rent_at=core.now(), rent_by=x.who)
        plate = cf["plate"]
    else:
        c = x.car(x.a.get("car"))
        cid, plate = str(c["_id"]), _plate(c)
        x.check("car:" + cid)
        if x.b.lease(cid):
            raise Refuse("leased", at="car")
        _base_km(x, c, f)
        ch = _to_rent(x, c, company)
    was = "новая машина" if new_car else str(x.b.cars[cid].get("rent") or "") or \
        ("своя" if x.b.cars[cid].get("own") else "не указано")
    aid = core.new_id("deal")
    doc = {"car": cid, "rent": rid, **f, "returned": "", "returnKm": None, "by": x.who, "at": core.now()}
    to = line(company, f["name"])
    return Made("Договор добавлен", f"{plate} · {was} → {to}" if was != company else line(plate, to), "Машины",
                _deal_keys(doc, aid), changes + [ch, core.put("hub_contracts", aid, None, doc)],
                back=f"{plate} · договор {f['name']} → запись убрана", open=["contract", aid],
                pairs=[["Рентакар", company], ["Машина", plate], ["Договор", f["name"]], ["Возврат", said(f["end"], x.b.day)]])


DEAL_SAID = (("name", "Договор", str), ("rent", "Рентакар", None), ("start", "Начало", "day"), ("end", "Возврат", "day"),
             ("baseKm", "При получении", kms), ("limit", "Лимит", kms), ("extra", "Сверх лимита", aed), ("note", "Условия", str))


@op("contract.edit")
async def contract_edit(x: Ask) -> Made | None:
    a = _deal(x, x.a.get("id"))
    aid, c = str(a["_id"]), x.car(a["car"])
    r = _rent(x, x.a.get("rent") or a["rent"])
    x.check("car:" + a["car"])
    f = {**_terms_in(x, r["id"], aid), "rent": r["id"]}
    _base_km(x, c, f)
    word = lambda k, how, v: x.b.rents.get(v, {}).get("name", "—") if k == "rent" else said(v or "", x.b.day) if how == "day" \
        else how(v) if v is not None else "—"
    diff = [(t, word(k, how, a.get(k)), word(k, how, f[k])) for k, t, how in DEAL_SAID if core.norm(a.get(k)) != core.norm(f[k])]
    if not diff:
        return None
    do, undo = shift(diff)
    moved = r["id"] != a["rent"]
    return Made("Договор изменён", line(_plate(c), do), "Машины", _deal_keys(a, aid, "rent:" + r["id"]),
                [_rent_put(x, r) if moved else None, _to_rent(x, c, r["name"]) if moved else None,
                 core.edit("hub_contracts", aid, a, **f, by=x.who, at=core.now())], back=line(_plate(c), undo))


@op("contract.renew")
async def contract_renew(x: Ask) -> Made:
    a = _deal(x, x.a.get("id"))
    aid, end, limit, c = str(a["_id"]), day(x.a, "end", need=True), whole(x.a, "limit"), x.car(a["car"])
    if end <= a["end"] or end < x.b.day:
        raise Refuse("same_end", at="end", status=400, end=a["end"])
    if limit is None and a.get("extra") is not None:
        raise Refuse("empty", at="limit", status=400)
    diff = [("возврат", said(a["end"], x.b.day), said(end, x.b.day))]
    if limit != a.get("limit"):
        diff.append(("лимит", kms(a.get("limit")), kms(limit)))
    do, undo = shift(diff)
    return Made("Договор продлён", line(_plate(c), do), "Машины", _deal_keys(a, aid),
                [core.edit("hub_contracts", aid, a, end=end, limit=limit, by=x.who, at=core.now())], back=line(_plate(c), undo))


@op("contract.return")
async def contract_return(x: Ask) -> Made:
    """Машину вернули рентакару: водитель и вещи от неё свободны, в списке её
    больше нет. Залог сам собой не возвращается — он в «Финансах»."""
    a = _deal(x, x.a.get("id"))
    aid, c = str(a["_id"]), x.car(a["car"])
    cid, on, things, out = str(c["_id"]), day(x.a, "day", need=True), _things_in(x, str(c["_id"])), str(c.get("driver") or "")
    x.check("car:" + cid, *["item:" + str(i["_id"]) for i in things])
    if c.get("repair"):
        raise Refuse("in_repair")
    last, since = x.b.last_km(cid), core.day_of(c.get("at")) if out else ""
    if on > x.b.day or on < max(a["start"], since, ci.rec_day(last)):
        raise Refuse("bad_return", at="day", status=400)
    company, plate = x.b.rents.get(a["rent"], {}).get("name", ""), _plate(c)
    hand, km = await _hand(x, c, "", on, gone=True) if out else Hand([]), None
    if out:
        km = (hand.exam or {}).get("km")
    else:
        km = km_read(x, x.a, c)
        if km is not None:
            hand.changes.append(reading(x, c, km, "exam", on, core.now()))
    gone = f"возвращена {said(on, x.b.day)}"
    return Made("Машина возвращена", _with_exams(f"{plate} · {company} → {gone}", [("", hand)]), "Машины",
                _deal_keys(a, aid, "person:" + out if out else "", *["item:" + str(i["_id"]) for i in things]),
                hand.changes + [_item_edit(x, i, **_item_back(x, i, ["car:" + cid])) for i in things]
                + [core.edit("hub_contracts", aid, a, returned=on, returnKm=km, by=x.who, at=core.now())] + _off(x, c, returned=on),
                back=f"{plate} · {gone} → {company}", pics=hand.pics,
                pairs=[["Рентакар", company], ["Машина", plate],
                       *([["Водитель", f"{x.b.name(out) if x.b.here(out) else 'Не вернули'} → без машины"]] if out else []),
                       *[[i["name"], "свободно"] for i in things], ["Возврат", said(on, x.b.day)], ["Пробег", kms(km)]])


# ── запуск ──────────────────────────────────────────────────────────────────
PEOPLE = {"drivers", "fin_people", "driver_map", "staff_map"}


async def settle(ev: dict, pics: list = ()) -> None:
    """Что следует за правкой: снимки взяты, реестр в памяти новый, питание
    учеников — за наставником, номера линий — поправленные."""
    colls = {c["c"] for c in ev.get("changes") or []}
    await core.photos_take(list(pics))
    if "hub_lines" in colls:
        await lines_load()
    if not colls & PEOPLE:
        return
    for c in ev["changes"]:
        # Ученика убрали возвратом — его питание за сегодня убирается вместе с ним.
        if c["c"] == "fin_people" and c.get("whole") and c["now"] is None and (c["was"] or {}).get("role") == trainee.ROLE:
            await db.trainee_days_drop(c["id"], [str(r.get("day") or "") for r in await db.trainee_days(c["id"])])
    await staff.sync(force=True)
    await trainee.sync_safe()


async def run(name: str, args: dict, *, who: str, uid: int = 0, can_manage: bool = False, seen: dict | None = None,
              op_id: str = "") -> dict:
    """Выполнить действие: проверить и записать разом, под одним замком. Тот же
    op_id второй раз не пишет ничего и получает прежний ответ."""
    f = OPS.get(str(name or ""))
    if not f:
        raise Refuse("unknown_op", status=400)
    async with core.LOCK:
        await core.ready()
        was = await core.op_seen(op_id)
        if was:
            return {"repeat": True, "event": await core.read("hub_events", str(was.get("event") or "")), **(was.get("reply") or {})}
        made = await f(Ask(await state.load(), args or {}, who, int(uid or 0), can_manage, seen or {}))
        if made is None:
            return {"same": True, "event": None}
        ev = await core.commit(made, who, uid)
        reply = {"pairs": made.pairs, "open": made.open, "invite": made.invite}
        await core.op_done(op_id, name, ev["_id"], uid, reply)
        await settle(ev, made.pics)
    return {"event": ev, **reply, **made.extra}


async def _used(ev: dict) -> None:
    """Возврат убрал бы человека, по которому уже что-то записано: смена,
    деньги, оклад остались бы без хозяина."""
    for c in ev.get("changes") or []:
        if c["c"] != "fin_people" or not c.get("whole") or c["was"] is not None:
            continue
        name = c["id"]
        if await core.box("driver_days").count_documents({"driver": name, "trainee": {"$ne": True}}, limit=1) \
                or await core.box("fin_entries").count_documents({"who": name}, limit=1) \
                or await core.box("fin_pay_months").count_documents({"name": name}, limit=1):
            raise Refuse("person_used", id=name)


async def undo(eid: str, *, who: str, uid: int = 0, op_id: str = "") -> dict:
    async with core.LOCK:
        was = await core.op_seen(op_id)
        if was:
            return {"repeat": True, "event": await core.read("hub_events", str(was.get("event") or ""))}
        await _used(await core.read("hub_events", eid) or {})
        ev = await core.undo(eid, who, uid)
        await core.op_done(op_id, "undo", ev["_id"], uid)
        await settle(ev)
    return {"event": ev}
