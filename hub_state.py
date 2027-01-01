"""«Районы»: из чего собирается страница.

Ничего не считает заново там, где ответ уже есть:

  люди        — те же, что в «Зарплатах» (finance_routes._people): кто в
                ведомости, тот и в «Команде», и число одно;
  районы      — расписание с перестановками (config_staff);
  смены       — отметки оператора и открытия водителей (как в чек-листе);
  машины      — общий список (db.cars), ремонты и журнал пробега;
  визы        — staff_visas, те же, что в чек-листе;
  рентакары   — статьи «Аренды машин» месяца из «Бюджета»: сумма, срок и
                оплаты живут там, здесь к ним — контакты и договоры машин.

Своё, чего раньше не было, — в hub_*: телефоны, вещи, сроки документов,
осмотры, договоры. Читается всё разом (load) и отдаётся странице одним куском
(view); правки (hub_ops) решают по тому же прочитанному.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import bizday
import car_intake
import config_offices as offices
import config_staff as staff
import db
import finance_pay as pay
import hub_core as core
import op_access
from config_offices import OFFICE_CODES, OFFICE_IDS, OFFICE_NAMES

log = logging.getLogger("hub")

DRIVER, TRAINEE, OPERATOR, LEAD, STAR, OTHER = \
    "Водитель", "Ученик", "Оператор", "Старший оператор", "Старший", "Офис"
ROLE = {"driver": DRIVER, "trainee": TRAINEE, "operator": OPERATOR, "senior": LEAD}
OID = {code: oid for oid, code in OFFICE_CODES.items()}
BASE = "Офис"                                    # держатель «офис» на странице

VISA_DAYS, DOC_DAYS, MIN_DAYS = 14, 30, 3
PERSON_DOCS = ("Паспорт", "Emirates ID", "Права")
CAR_DOCS = ("Страховка", "Пассинг")
SOON = 7                                         # «к возврату» и «к оплате» — на неделю вперёд


def fold(s) -> str:
    """Имя или название для сравнения: без регистра, лишних пробелов и ё."""
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold().replace("ё", "е")


def digits(s) -> str:
    return re.sub(r"\D", "", str(s or ""))


def number_keep(v) -> str:
    """Номер, как он лежит в настройках сервера: эмиратский — слитно, с плюсом; остальные — как ввели."""
    s = str(v or "").strip()
    m = re.fullmatch(r"(?:00)?(971\d{9})", digits(s))
    return "+" + m.group(1) if m else s


def number_show(v) -> str:
    """Тот же номер для глаз: +971 50 123 4567."""
    s = number_keep(v)
    m = re.fullmatch(r"(\+971)(\d\d)(\d{3})(\d{4})", s)
    return " ".join(m.groups()) if m else s


def plus(day: str, n: int) -> str:
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def is_day(s) -> bool:
    try:
        return datetime.strptime(str(s or ""), "%Y-%m-%d").strftime("%Y-%m-%d") == s
    except ValueError:
        return False


def rent_id(name: str) -> str:
    """Рентакар, о котором известно только название статьи."""
    return "rent_" + hashlib.sha1(fold(name).encode("utf-8")).hexdigest()[:10]


def _ver(*parts) -> str:
    return hashlib.sha1(json.dumps(core.norm(list(parts)), ensure_ascii=False, sort_keys=True, default=str)
                        .encode("utf-8")).hexdigest()[:10]


async def _or(coro, empty, what: str):
    """Прочитать; не вышло — пусто и строка в журнале. Так читается то, без
    чего страница неполна, но не врёт: точки, трекеры, замки."""
    try:
        return await coro
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[hub] {what}: {type(e).__name__}: {e}")
        return empty


@dataclass
class Book:
    """Всё, что нужно «Районам», прочитанное один раз."""
    day: str
    docs: dict = field(default_factory=dict)          # записи «Зарплат» по имени
    people: dict = field(default_factory=dict)        # id → человек для страницы
    areas: dict = field(default_factory=dict)         # код → район для страницы
    roster: dict = field(default_factory=dict)        # реестр водителей по имени
    tests: dict = field(default_factory=dict)         # тест-водители из того же реестра
    moves: dict = field(default_factory=dict)         # район → оператор-перестановка (запись целиком)
    dmoves: dict = field(default_factory=dict)        # водитель → район-перестановка (запись целиком)
    cars: dict = field(default_factory=dict)          # машины как в базе
    off: dict = field(default_factory=dict)           # убранные из списка
    drives: dict = field(default_factory=dict)        # машина → закрытые выдачи, новые сверху
    exams: dict = field(default_factory=dict)         # машина → осмотры, новые сверху
    readings: list = field(default_factory=list)      # журнал пробега, новые сверху
    repairs: list = field(default_factory=list)
    visas: dict = field(default_factory=dict)
    terms: dict = field(default_factory=dict)         # «person:Имя:Паспорт» → срок
    phones: dict = field(default_factory=dict)
    items: dict = field(default_factory=dict)         # holders — [{id, since}]: у жилья их несколько
    rents: dict = field(default_factory=dict)         # id → рентакар (запись или из статьи)
    contracts: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict)         # id линии → {oid, label, number}
    bills: dict = field(default_factory=dict)         # статья «Аренды машин» → срок и сумма
    events: list = field(default_factory=list)
    issued: dict = field(default_factory=dict)        # id человека → когда выдана действующая ссылка на вход
    ver: dict = field(default_factory=dict)

    # ── люди ────────────────────────────────────────────────────────────────
    def person(self, pid: str) -> dict | None:
        return self.people.get(str(pid or ""))

    def here(self, pid: str) -> dict | None:
        p = self.person(pid)
        return p if p and not p["left"] else None

    def name(self, pid: str) -> str:
        p = self.person(pid)
        return p["name"] if p else str(pid or "")

    def row(self, pid: str) -> dict:
        """Запись водителя в реестре — настоящего или тестового."""
        return self.roster.get(pid) or self.tests.get(pid) or {}

    # ── держатели: в базе с видом, на странице — просто строка ──────────────
    def held_by(self, holder: str) -> str:
        """Держатель для страницы."""
        kind, _, rid = str(holder or "").partition(":")
        if kind == "office":
            return BASE
        return OFFICE_CODES.get(rid, rid) if kind == "area" else rid

    def holder(self, key: str) -> str:
        """Держатель со страницы — в вид базы. Не нашли — Refuse."""
        key = str(key or "")
        if key == BASE:
            return "office"
        if key in OID:
            return "area:" + OID[key]
        if self.here(key):
            return "person:" + key
        if key in self.cars:
            return "car:" + key
        raise core.Stale("holder:" + key)

    def holder_name(self, holder: str) -> str:
        """Держатель словами: имя, район, номер машины."""
        kind, _, rid = str(holder or "").partition(":")
        if kind == "person":
            p = self.person(rid)
            return "не вернули" if p and p["left"] else self.name(rid)
        if kind == "car":
            return str((self.cars.get(rid) or self.off.get(rid) or {}).get("plate") or rid)
        return self.held_by(holder)

    def holder_key(self, holder: str) -> str:
        """Ключ истории держателя; у офиса своей страницы нет."""
        kind, _, rid = str(holder or "").partition(":")
        return "" if kind in ("office", "") else f"{kind}:{OFFICE_CODES.get(rid, rid) if kind == 'area' else rid}"

    # ── машины ──────────────────────────────────────────────────────────────
    def cars_of(self, pid: str) -> list:
        """Машины человека; обычно одна. Последняя закреплённая — первой."""
        got = [c for c in self.cars.values() if pid and str(c.get("driver") or "") == pid]
        return sorted(got, key=lambda c: core.when(c.get("at")) or core.now(), reverse=True)

    def last_km(self, cid: str) -> dict | None:
        return next((r for r in self.readings if str(r.get("car_id") or "") == cid and _live(r)
                     and int(r.get("km") or 0) > 0), None)

    def exam_now(self, c: dict) -> dict | None:
        """Осмотр, с которым машину отдали нынешнему водителю. Если её с тех
        пор передали мимо осмотров, он уже не про него."""
        who, at = str(c.get("driver") or ""), core.when(c.get("at"))
        if not who or not at:
            return None
        return next((e for e in self.exams.get(str(c["_id"])) or []
                     if e.get("to") == who and (core.when(e.get("at")) or at) >= at - timedelta(seconds=2)), None)

    def low_km(self, c: dict) -> int:
        """Меньше чего пробег быть не может: последнее показание, осмотр,
        получение по договору, сдача в ремонт."""
        a = self.lease(str(c["_id"]))
        return max(int((self.last_km(str(c["_id"])) or {}).get("km") or 0),
                   *[int(e.get("km") or 0) for e in self.exams.get(str(c["_id"])) or []],
                   int((a or {}).get("baseKm") or 0), int((c.get("repair") or {}).get("km") or 0), 0)

    # ── аренда ──────────────────────────────────────────────────────────────
    def lease(self, cid: str) -> dict | None:
        """Действующий договор машины."""
        return next((a for a in self.contracts.values() if a.get("car") == cid and not a.get("returned")), None)

    def rent_named(self, name: str) -> dict | None:
        key = fold(name)
        return next((r for r in self.rents.values() if key and key in (fold(r["name"]), fold(r["line"]))), None)

    def rent_of(self, c: dict) -> dict | None:
        """У кого машина в аренде. Привязка одна с «Финансами» — поле rent."""
        return self.rent_named(str(c.get("rent") or ""))


def _live(r: dict) -> bool:
    return not r.get("void")


def _by_car(rows: list, key: str = "car") -> dict:
    out: dict = {}
    for r in rows:
        out.setdefault(str(r.get(key) or ""), []).append(r)
    return out


async def _nothing() -> list:
    return []


async def load(events: int = 300, light: bool = False) -> Book:
    """Прочитать всё. Базы нет — core.Down: пустая страница выглядела бы как
    «никого и ничего нет». light — без журналов: чек-листу (check) они не нужны,
    а спрашивает он раз в полминуты."""
    if db._db_or_none() is None:
        raise core.Down()
    await staff.sync(force=True)
    b = Book(day=core.today())
    import geo_watch
    (people, moves, dmoves, cars, off, drives, exams, readings, repairs, visas, terms, phones, items, rents,
     contracts, lines, invites, evs, days, opens, closed, trackers, locks, stars) = await asyncio.gather(
        db.fin_people_get(), core.rows("staff_map"), core.rows("driver_map"), db.cars_all(),
        core.rows("hub_cars_off"),
        _nothing() if light else core.rows("hub_drives", sort=[("end", -1), ("at", -1)], limit=5000),
        _nothing() if light else core.rows("hub_exams", sort=[("at", -1)], limit=5000),
        _nothing() if light else core.rows("car_intakes", sort=[("at", -1)], limit=5000, hide=("thumb", "geo")),
        _nothing() if light else db.car_repairs_list(1000), db.visas_all(), core.rows("hub_docs"), core.rows("hub_phones"),
        core.rows("hub_items"), core.rows("hub_rents"), core.rows("hub_contracts"), core.rows("hub_lines"),
        _or(core.rows("op_access"), [], "вход операторов"),
        _nothing() if light else core.events(events),
        db.get_driver_days(b.day), db.shift_opens_for_day(b.day), db.shifts_for_day(b.day),
        _or(db.trackers_all(), {}, "трекеры"), _or(db.geo_locks_all(), [], "замки"),
        _or(db.get_managers(), [], "доступ в STAR"))
    b.docs = {str(d.get("_id") or ""): d for d in people}
    b.moves = {str(d["_id"]): d for d in moves}
    b.dmoves = {str(d["_id"]): d for d in dmoves}
    b.cars = {str(c["_id"]): c for c in cars}
    b.off = {str(c["_id"]): c for c in off}
    b.drives, b.exams = _by_car(drives), _by_car(exams)
    b.readings, b.repairs = readings, repairs
    b.visas = {str(v["_id"]): v for v in visas}
    b.terms = {str(t["_id"]): t for t in terms}
    b.phones = {str(p["_id"]): p for p in phones}
    b.items = {str(i["_id"]): i for i in items}
    b.contracts = {str(a["_id"]): a for a in contracts}
    for r in staff.roster_rows():
        (b.tests if r.get("test") else b.roster)[str(r.get("name") or "")] = r
    b.events = evs
    b.bills = await _or(_bills(b.day), {}, "статьи аренды")
    _rents(b, rents)
    _lines(b, lines)
    _people(b, people, invites, set(trackers), {str(x["name"]): x for x in locks}, geo_watch.SENIOR_PREFIX,
            {str(m.get("name") or "") for m in stars if not m.get("blocked")} | set(staff.SENIOR_STAR_IDS))
    _areas(b, opens, closed)
    _duty(b, {str(d.get("driver") or ""): d for d in days}, opens, closed)
    _gear(b)
    if not light:
        _versions(b)
    return b


# ── люди ────────────────────────────────────────────────────────────────────
def _role(p: dict, doc: dict) -> str:
    """Роль словом страницы. «Старший» — тот, кто управляет STAR: из .env или
    отмечен так при добавлении (post). «Вписан руками» без этой отметки —
    офис: правами старшего запись в ведомости не наделяет."""
    role, seniors = p["role"], {str(s.get("name") or "") for s in staff.SENIOR_OPERATORS}
    if role in ("other", "senior") and p["title"] not in seniors \
            and (doc.get("post") == "star" or p["title"] in staff.SENIOR_STAR_IDS):
        return STAR
    return ROLE.get(role, OTHER)


def visa_term(v: dict | None) -> dict:
    v = v or {}
    until = str(v.get("until") or "")
    days = v.get("remind")
    return {"date": until if is_day(until) else "",
            "days": days if isinstance(days, int) and MIN_DAYS <= days < VISA_DAYS else VISA_DAYS,
            "outside": bool(v.get("abroad")), "note": str(v.get("note") or "")}


def visa_id(b: Book, p: dict) -> str:
    """Под каким именем лежит виза человека. Старый список виз знает оператора
    по имени, а не по ключу ведомости; тёзка-водитель — другой человек, и его
    виза оператору не достаётся."""
    if p["id"] == p["name"] or p["id"] in b.visas or p["name"] in b.docs or p["name"] in b.roster:
        return p["id"]
    return p["name"]


def term_view(t: dict | None) -> dict:
    t = t or {}
    days = t.get("days")
    return {"date": str(t.get("date") or ""), "outside": False, "note": str(t.get("note") or ""),
            "days": days if isinstance(days, int) and MIN_DAYS <= days <= DOC_DAYS else DOC_DAYS}


def _terms_of(b: Book, key: str, names: tuple) -> dict:
    return {n: term_view(b.terms.get(f"{key}:{n}")) for n in names if f"{key}:{n}" in b.terms}


def _link(p: dict, role: str, row: dict | None, invites: dict, stars: set) -> dict:
    """Вход в приложение: открыт, ссылка выдана (до какого дня) или не выдан."""
    import owner_routes as own
    none = {"kind": "", "state": "none", "until": ""}
    if role == DRIVER:
        if not row:
            return {**none, "kind": "driver"}                # вписан в ведомость руками: заведёт первая ссылка
        until = own._code_until(row)
        return {"kind": "driver", "state": "open" if row.get("telegram_id") else "invited" if until else "none",
                "until": until.astimezone(core.DUBAI).strftime("%Y-%m-%d") if until else ""}
    if role in (OPERATOR, LEAD):
        opened = bool(staff.operator_chats(p["title"])) or any(
            str(s.get("name") or "") == p["title"] and s.get("telegram_id") for s in staff.SENIOR_OPERATORS)
        until = None if opened else op_access.live(invites.get(p["name"]))
        return {"kind": "operator", "state": "open" if opened else "invited" if until else "none",
                "until": until.astimezone(core.DUBAI).strftime("%Y-%m-%d") if until else ""}
    if role == STAR:
        return {"kind": "star", "state": "open" if p["title"] in stars else "none", "until": ""}
    return none


def _people(b: Book, docs: list, invites: list, trackers: set, locks: dict, senior_prefix: str, stars: set) -> None:
    import finance_routes as fin
    import trainee
    shown = {p["name"] for p in fin._people(docs)}
    inv = {str(i["_id"]): i for i in invites}
    home = staff.district_map()
    # Убранный из зарплат, но в деле — водитель реестра, оператор района — в «Команде» есть.
    busy = set(b.roster) | {str(n) for n in staff.DISTRICT_OPERATOR.values() if n}
    for p in fin._people(docs, None, True):
        name, doc = p["name"], b.docs.get(p["name"]) or {}
        gone = fin._away_of(p["work"], b.day)
        if name not in shown and not gone and not {name, p["title"]} & busy:
            continue                                         # убран из зарплат без отъезда — его нет нигде
        role, w = _role(p, doc), pay.work_now(p["work"], b.day)
        row = b.roster.get(name) if role == DRIVER else None
        lock = locks.get(name) if row else None
        v = {"id": name, "name": p["title"], "role": role, "area": "", "base": "", "mentor": "",
             "roster": bool(row), "test": False, "start": w["since"] or gone.get("since", ""), "dayN": w["day_n"],
             "duty": "", "time": "", "closed": "",
             "link": _link(p, role, row, inv, stars),
             "blocked": core.hm(lock.get("locked_at")) if lock else "",
             "tracker": (name in trackers) if row else (senior_prefix + p["title"] in trackers) if role == STAR else False,
             "left": gone.get("gone", ""), "back": gone.get("back", ""),
             "departOn": w["until"] if w["on"] and w["until"] else "",
             "withPay": None,
             "terms": {"Виза": visa_term(b.visas.get(visa_id(b, {"id": name, "name": p["title"]}))),
                       **_terms_of(b, "person:" + name, PERSON_DOCS)}}
        if v["left"] or v["departOn"]:
            last = [x for x in pay.work_clean(p["work"]) if x["to"]]
            v["withPay"] = not (last[-1].get("nopay") if last else False)
        if role == DRIVER:
            now_at = home.get(name) or (p["districts"] or [""])[0]
            v["area"] = OFFICE_CODES.get(now_at, "")
            v["base"] = OFFICE_CODES.get(staff.base_district(name) or now_at, "")
        elif role == TRAINEE:
            t = trainee.view(doc, b.day, home)
            v["area"] = v["base"] = OFFICE_CODES.get(t["district"], "")
            v["mentor"], v["start"] = t["mentor"], t["arrived"] or v["start"]
        b.people[name] = v
        if v["link"]["state"] == "invited":
            b.issued[name] = row.get("code_at") if row else inv[p["name"]].get("until")
    for name, row in b.tests.items():
        if name not in b.people:
            b.people[name] = _tester(name, row, name in trackers)
            if b.people[name]["link"]["state"] == "invited":
                b.issued[name] = row.get("code_at")


def _tester(name: str, row: dict, tracker: bool) -> dict:
    """Тест-водитель (владелец, 17 сен 2026: «должен видеть только в AMBAR STAR»).
    У него есть вход, трекер и машина. Ни района, ни смен, ни сроков нет, и в
    «Команду» он не входит: страница показывает его только в «Тест-районе»."""
    return {"id": name, "name": name, "role": DRIVER, "area": "", "base": "", "mentor": "", "roster": False, "test": True,
            "start": "", "dayN": 0, "duty": "", "time": "", "closed": "", "link": _link({}, DRIVER, row, {}, set()), "blocked": "",
            "tracker": tracker, "left": "", "back": "", "departOn": "", "withPay": None, "terms": {"Виза": visa_term(None)}}


def operator_id(b: Book, name: str) -> str:
    """Оператор расписания → человек ведомости: у тёзки водителя ключ другой."""
    if not name:
        return ""
    got = [p for p in b.people.values() if p["name"] == name and p["role"] in (OPERATOR, LEAD)]
    return got[0]["id"] if got else name


def _areas(b: Book, opens: dict, closed: dict) -> None:
    for oid in OFFICE_IDS:
        o, c = opens.get(oid) or {}, closed.get(oid) or {}
        b.areas[OFFICE_CODES[oid]] = {
            "id": OFFICE_CODES[oid], "name": OFFICE_NAMES.get(oid, ""),
            "op": operator_id(b, staff.DISTRICT_OPERATOR.get(oid) or ""),
            "base": operator_id(b, staff.base_operator(oid)),
            "open": core.hm(o.get("opened_at")), "closed": core.hm(c.get("closed_at")), "late": [], "stay": []}


def _duty(b: Book, days: dict, opens: dict, closed: dict) -> None:
    """Кто на смене. То же правило, что в чек-листе (_chk_shift): отмеченный
    рабочим, но не открывший смену, — «не открыл»; район открыт, когда открыли
    все, и закрыт, когда закрыли все."""
    for p in b.people.values():
        if p["left"] or (p["role"] == DRIVER and not p["roster"]):
            continue                                         # нет в реестре — нет и смен
        if p["role"] == DRIVER:
            d = days.get(p["id"]) or {}
            mark = ((opens.get(OID.get(p["area"], "")) or {}).get("drivers") or {}).get(p["id"])
            p["time"], p["closed"] = core.hm(d.get("shift_open_at")), core.hm(d.get("shift_close_at"))
            if p["closed"]:
                p["duty"] = "closed"
            elif p["time"]:
                p["duty"] = "on"
            elif d.get("working") is False or (mark is False and d.get("working") is not True):
                p["duty"] = "home"
            elif d.get("working") is True or mark:
                p["duty"] = "late"
            else:
                p["duty"] = "none"
        elif p["role"] == OPERATOR:
            mine = [a for a in b.areas.values() if a["op"] == p["id"]]
            opened = sorted(core.when((opens.get(OID[a["id"]]) or {}).get("opened_at")) for a in mine
                            if (opens.get(OID[a["id"]]) or {}).get("opened_at"))
            p["time"] = core.hm(opened[0]) if opened else ""
            shut = [core.when((closed.get(OID[a["id"]]) or {}).get("closed_at")) for a in mine]
            p["closed"] = core.hm(max(shut)) if mine and all(shut) else ""
            p["duty"] = "" if not mine else "closed" if p["closed"] else "on" if opened else "late"
    for a in b.areas.values():
        crew = [p for p in b.people.values() if p["role"] == DRIVER and not p["left"] and p["area"] == a["id"]]
        a["late"] = [p["id"] for p in crew if p["duty"] == "late"] if a["open"] else []
        a["stay"] = [p["id"] for p in crew if p["duty"] == "on"] if a["closed"] else []


# ── телефоны ────────────────────────────────────────────────────────────────
GEAR = "gear_"


def gear_id(name: str) -> str:
    return GEAR + hashlib.sha1(name.encode("utf-8")).hexdigest()[:10]


def _gear(b: Book) -> None:
    """Отметка «наш телефон на руках» из реестра водителей — тоже выданный
    аппарат: о нём известно только, у кого он. Запись появится, когда его
    впервые поправят."""
    held = {p.get("holder") for p in b.phones.values() if not p.get("removed")}
    for name, r in b.roster.items():
        if r.get("ours_phone") and name in b.people and f"person:{name}" not in held:
            pid = gear_id(name)
            if pid not in b.phones:
                b.phones[pid] = {"_id": pid, "virtual": True, "model": "", "number": "", "holder": "person:" + name,
                                 "status": "на руках", "since": core.day_of(r.get("ours_phone_at")), "note": "",
                                 "prev": [], "removed": False}


def _lines(b: Book, over: list) -> None:
    new = {str(x["_id"]): x for x in over}
    known = {oid: list(v) for oid, v in offices.OFFICE_PHONES.items()}
    for oid, got in offices._load_phones(raw=True).items():
        have = {lbl: num for lbl, num in got}
        known[oid] = [(lbl, have.pop(lbl, num)) for lbl, num in known.get(oid, [])] + list(have.items())
    for oid in OFFICE_IDS:
        for label, number in known.get(oid) or []:
            lid = f"{oid}:{label}"
            b.lines[lid] = {"id": lid, "oid": oid, "label": label, "env": number,
                            "number": str((new.get(lid) or {}).get("number") or number), "doc": new.get(lid)}


# ── рентакары ───────────────────────────────────────────────────────────────
async def _bills(day: str) -> dict:
    """Статьи «Аренды машин» нынешнего месяца: {название: сумма, срок, оплачено}.

    Срок считает «Бюджет» (_schedule): оплатили в месяце — дальше следующий.
    Окно этого месяца прошло, а оплаты в нём нет, — просрочено; дальше месяца
    долг не тянется, как и в «Финансах» (13 дек 2026: «ноябрь скип просто»)."""
    import finance_routes as fin
    month = day[:7]
    try:
        await fin._budget_carry(month)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[hub] бюджет {month} не перенесён: {e}")
    rows = [ln for ln in await db.fin_budget_get(month)
            if (ln.get("kind") or "") != "salary" and fin._line_group(ln) == "car" and not fin._is_pool(ln)
            and str(ln.get("name") or "").strip()]
    if not rows:
        return {}
    days = fin._month_days(month)
    paid: dict = {}
    for e in await db.fin_entries_get(days[0], days[-1]):
        if e.get("book", "rp") == "rp" and e.get("line") and not e.get("deposit"):
            paid[str(e["line"])] = max(paid.get(str(e["line"]), ""), str(e.get("day") or ""))
    out: dict = {}
    for ln in rows:
        name, was = str(ln["name"]), paid.get(str(ln["_id"]), "")
        if name in out:
            continue                                         # машины держатся первой статьи с этим названием
        s = fin._schedule(ln, month, day, was)
        late = bool(s["due_day"]) and not was and fin._add_days(s["due_day"], s["span"]) < day
        due = s["due_day"] if late else s["next_due"]
        out[name] = {"line": str(ln["_id"]), "name": name, "amount": fin.calc._i(fin.calc._n(ln.get("plan"))),
                     "cur": "USD" if ln.get("cur") == "USD" else "AED", "period": s["period"],
                     "due": due, "dueTo": fin._add_days(due, s["span"]) if due else "", "late": late,
                     "paid": was, "note": str(ln.get("note") or "")}
    return out


def _rents(b: Book, docs: list) -> None:
    """Рентакары: записи с контактами и статьи, к которым записи ещё нет."""
    by_line = {fold(n): n for n in b.bills}
    taken = set()
    for d in docs:
        if d.get("removed"):
            continue
        line = by_line.get(fold(d.get("line"))) or by_line.get(fold(d.get("name"))) or ""
        name = line or str(d.get("name") or "")
        if line:
            taken.add(line)
        b.rents[str(d["_id"])] = {"id": str(d["_id"]), "name": name, "line": line, "doc": d,
                                  **{k: str(d.get(k) or "") for k in ("contact", "phone", "address", "note")}}
    names = [n for n in b.bills if n not in taken]
    # Машина закреплена за рентом, чьей статьи в этом месяце нет: рент всё равно виден.
    have = {fold(n) for n in names} | {fold(r["name"]) for r in b.rents.values()}
    names += [n for n in dict.fromkeys(str(c.get("rent") or "") for c in b.cars.values()) if n and fold(n) not in have]
    for n in names:
        rid = rent_id(n)
        b.rents.setdefault(rid, {"id": rid, "name": n, "line": n if n in b.bills else "", "doc": None,
                                 "contact": "", "phone": "", "address": "", "note": ""})


# ── версии ──────────────────────────────────────────────────────────────────
def _versions(b: Book) -> None:
    """По ним правка узнаёт, что запись с тех пор поменяли. Только то, что
    решает человек: открытая смена или новое показание правке не мешают."""
    v = b.ver
    for p in b.people.values():
        v["person:" + p["id"]] = _ver(p["name"], p["role"], p["area"], p["base"], p["mentor"], p["link"], b.issued.get(p["id"]), bool(p["blocked"]),
                                      p["tracker"], p["left"], p["departOn"], p["start"])
    for a in b.areas.values():
        v["area:" + a["id"]] = _ver(a["op"], a["base"])
    for cid, c in b.cars.items():
        v["car:" + cid] = _ver(*[c.get(k) for k in ("model", "color", "plate", "driver", "rent", "own")],
                               c.get("at") if c.get("driver") else None, c.get("repair"))
    for pid, t in b.phones.items():
        v["phone:" + pid] = _ver(*[t.get(k) for k in ("model", "number", "holder", "status", "note", "removed")])
    for iid, i in b.items.items():
        v["item:" + iid] = _ver(*[i.get(k) for k in ("group", "name", "address", "note", "holders", "removed")])
    for lid, x in b.lines.items():
        v["line:" + lid] = _ver(x["number"])
    for rid, r in b.rents.items():
        v["rent:" + rid] = _ver(*[r[k] for k in ("name", "contact", "phone", "address", "note")])
    for aid, a in b.contracts.items():
        v["contract:" + aid] = _ver({k: x for k, x in a.items() if k != "_id"})
    for key, t in b.terms.items():
        v["due:" + key] = _ver(term_view(t))
    for p in b.people.values():
        x = b.visas.get(visa_id(b, p))
        if x:
            v["due:person:" + p["id"] + ":Виза"] = _ver(visa_term(x))


# ── страница ────────────────────────────────────────────────────────────────
def exam_view(e: dict | None) -> dict | None:
    if not e:
        return None
    return {**{k: e.get(k) for k in ("from", "to", "day", "time", "by", "baseline", "note")},
            "id": str(e.get("_id") or ""), "km": e.get("km"), "areas": list(e.get("areas") or []),
            "same": bool(e.get("same")), "looked": bool(e.get("looked")),
            "pics": list(e.get("pics") or []), "dial": str(e.get("dial") or "")}


def _need(b: Book, c: dict) -> str:
    """Ждём ли показание от водителя машины и почему — словами журнала. То же
    решает приложение водителя (car_intake.state); здесь — без похода в базу
    за каждой машиной."""
    who = str(c.get("driver") or "")
    p = b.here(who)
    if not p or not p["roster"] or c.get("repair"):
        return ""
    since = staff.work_since(who)
    if b.day < car_intake.MONTHLY_FROM and (not since or since < car_intake.FROM_DAY):
        return ""
    if (b.cars_of(who) or [c])[0] is not c:
        return ""
    mine = [r for r in b.readings if str(r.get("driver") or "") == who and _live(r)]
    here = next((r for r in mine if str(r.get("car_id") or "") == str(c["_id"])), None)
    return car_intake.why_need(since, c, here, b.day, mine[0] if mine else None)


def car_view(b: Book, c: dict) -> dict:
    cid, who = str(c["_id"]), str(c.get("driver") or "")
    last, why, fix = b.last_km(cid), _need(b, c), c.get("repair") or None
    exams = b.exams.get(cid) or []
    active, rent, deal = b.exam_now(c), b.rent_of(c), b.lease(cid)
    return {"id": cid, "plate": str(c.get("plate") or ""), "model": str(c.get("model") or ""),
            "color": str(c.get("color") or ""), "driver": who,
            "since": core.day_of(c.get("at")) if who else "",
            "km": int(last["km"]) if last else None, "kmDate": car_intake.rec_day(last),
            "waiting": bool(why), "waitReason": car_intake.WHY_RU.get(why, ""),
            "repair": {"start": core.day_of(fix.get("at")), "by": str(fix.get("by") or ""), "note": str(fix.get("note") or ""),
                       "km": int(fix.get("km") or 0) or None} if fix else None,
            "prev": [{"driver": str(d.get("driver") or ""), "start": str(d.get("start") or ""), "end": str(d.get("end") or ""),
                      "beforeExam": str(d.get("before") or ""), "afterExam": str(d.get("after") or "")}
                     for d in b.drives.get(cid) or []],
            "exams": [exam_view(e) for e in exams], "activeExam": str(active["_id"]) if active else "",
            "lowKm": b.low_km(c), "rent": rent["id"] if rent else "", "contract": str(deal["_id"]) if deal else "",
            # Чья машина: в аренде, своя или не указано. Нет договора — ещё не значит «своя».
            "own": "rent" if rent or deal else "own" if c.get("own") else "",
            "removed": False, "terms": _terms_of(b, "car:" + cid, CAR_DOCS)}


def repair_view(r: dict) -> dict:
    out_km, back_km = int(r.get("out_km") or 0), int(r.get("back_km") or 0)
    # До «Районов» заметка у ремонта была одна — что с машиной. Что чинили,
    # тогда не записывали, и выдавать одно за другое нельзя.
    done = r.get("done") if "done" in r else ""
    return {"id": str(r.get("_id") or ""), "car": str(r.get("car_id") or ""), "plate": str(r.get("plate") or ""),
            "model": str(r.get("model") or ""), "color": str(r.get("color") or ""), "by": str(r.get("out_by") or ""),
            "backBy": str(r.get("back_by") or ""), "start": core.day_of(r.get("out_at")), "end": core.day_of(r.get("back_at")),
            "problem": str(r.get("note") or ""), "note": str(done or ""), "km": out_km or None, "kmOut": back_km or None,
            "delta": back_km - out_km if out_km and back_km else None}


def _look(b: Book, rec: dict | None) -> dict | None:
    """Осмотр телефона внутри его записи."""
    if not rec:
        return None
    return {**{k: rec.get(k) for k in ("day", "time", "by", "note")}, "same": bool(rec.get("same")),
            "broken": bool(rec.get("broken")), "areas": list(rec.get("areas") or []), "pics": list(rec.get("pics") or [])}


def phone_view(b: Book, t: dict) -> dict:
    return {"id": str(t["_id"]), "model": str(t.get("model") or ""), "number": number_show(t.get("number")),
            "holder": b.held_by(t.get("holder")), "status": str(t.get("status") or "свободен"),
            "since": str(t.get("since") or ""), "note": str(t.get("note") or ""), "removed": bool(t.get("removed")),
            "before": _look(b, t.get("before")),
            "prev": [{"id": b.held_by(h.get("id")), "start": str(h.get("start") or ""), "end": str(h.get("end") or ""),
                      "before": _look(b, h.get("before")), "after": _look(b, h.get("after"))} for h in t.get("prev") or []]}


def item_view(b: Book, i: dict) -> dict:
    key = "Договор" if i.get("group") == "Жильё" else "Срок"
    return {"id": str(i["_id"]), "group": str(i.get("group") or "Другое"), "name": str(i.get("name") or ""),
            "address": str(i.get("address") or ""), "note": str(i.get("note") or ""), "since": str(i.get("since") or ""),
            "holders": [b.held_by(h.get("id")) for h in i.get("holders") or []],
            "joined": {b.held_by(h.get("id")): str(h.get("since") or "") for h in i.get("holders") or []},
            "prev": [{"id": b.held_by(h.get("id")), "start": str(h.get("start") or ""), "end": str(h.get("end") or "")}
                     for h in i.get("prev") or []],
            "removed": bool(i.get("removed")), "terms": _terms_of(b, "item:" + str(i["_id"]), (key,))}


def rent_view(b: Book, r: dict) -> dict:
    bill = b.bills.get(r["line"]) if r["line"] else None
    return {**{k: r[k] for k in ("id", "name", "contact", "phone", "address", "note")}, "linked": bool(r["line"]),
            "bill": {k: bill[k] for k in ("amount", "cur", "period", "due", "dueTo", "late", "paid")} if bill else None}


def contract_view(b: Book, a: dict) -> dict:
    c = b.cars.get(a.get("car")) or b.off.get(a.get("car")) or {}
    rent = b.rents.get(a.get("rent")) or {}
    # В «Финансах» машину могли переставить в другой рентакар: договор остаётся
    # с прежним, и об этом надо сказать, а не молча показать двух хозяев.
    other = b.rent_of(c) if not a.get("returned") and c.get("rent") else None
    return {**{k: a.get(k) for k in ("car", "rent", "name", "start", "end", "limit", "baseKm", "returnKm")},
            # цена лишнего километра хранится в филсах: дробных денег в базе нет
            "extra": a["extra"] / 100 if a.get("extra") is not None else None,
            "id": str(a["_id"]), "note": str(a.get("note") or ""), "returned": str(a.get("returned") or ""),
            "moved": other["name"] if other and other["id"] != rent.get("id") else ""}


def event_view(ev: dict, can: set) -> dict:
    return {"id": str(ev["_id"]), "day": ev.get("day") or "", "time": ev.get("time") or "", "by": ev.get("by") or "",
            "group": ev.get("group") or "", "title": ev.get("title") or "", "text": ev.get("text") or "",
            "keys": ev.get("keys") or [], "can": str(ev["_id"]) in can, "undone": bool(ev.get("undone")),
            "returned": bool(ev.get("undo_of"))}


async def history(month: str, key: str = "") -> dict:
    """Журнал месяца. «Можно вернуть» решаем по всему, что было с его первого
    события до сейчас: поверх могли лечь правки следующих месяцев."""
    evs = await core.events_month(month)
    can: set = set()
    if evs:
        since = await core.events(5000, {"at": {"$gte": evs[-1]["at"]}})
        can = core.undoable(since)
    first = await core.box("hub_events").find_one({}, sort=[("at", 1)])
    return {"month": month, "first": str((first or {}).get("day") or core.today())[:7],
            "list": [event_view(e, can) for e in evs if not key or key in (e.get("keys") or [])]}


def view(b: Book, me: str, can_manage: bool) -> dict:
    """Состояние страницы целиком."""
    can = core.undoable(b.events)
    gone = {str(a.get("car") or "") for a in b.contracts.values()} & set(b.off)
    return {"today": b.day, "now": core.clock(), "me": me, "accessLimited": not can_manage, "soon": SOON,
            "people": list(b.people.values()), "areas": list(b.areas.values()),
            "cars": [car_view(b, c) for c in b.cars.values()]
            + [{**car_view(b, b.off[cid]), "removed": True, "driver": "", "waiting": False} for cid in sorted(gone)],
            "repairs": [repair_view(r) for r in b.repairs if r.get("back_at")],
            "phones": [phone_view(b, t) for t in b.phones.values()],
            "lines": [{"id": x["id"], "label": x["label"], "area": OFFICE_CODES[x["oid"]], "number": number_show(x["number"])}
                      for x in b.lines.values()],
            "items": [item_view(b, i) for i in b.items.values()],
            "rents": [rent_view(b, r) for r in b.rents.values()],
            "contracts": [contract_view(b, a) for a in b.contracts.values()],
            "history": [event_view(e, can) for e in b.events], "ver": b.ver}


# ── сроки и оплаты для CHECK ────────────────────────────────────────────────
def due(b: Book, day: str = "") -> list:
    """Подошедшие сроки: виза, документы, страховка, договор вещи. Отбор тот же,
    что у страницы «Сроки» (records в пакете): дата в пределах своего «напомнить
    за» или уже вышла; уехавшие и «за пределами ОАЭ» не считаются."""
    now, out = datetime.strptime(day or b.day, "%Y-%m-%d"), []

    def put(name: str, terms: dict, keys: tuple) -> None:
        for key in keys:
            t = terms.get(key) or {}
            if is_day(t.get("date")):
                n = (datetime.strptime(t["date"], "%Y-%m-%d") - now).days
                if n <= t["days"]:
                    out.append({"name": name, "key": key, "date": t["date"], "n": n})

    for p in b.people.values():
        if not p["left"] and not p["terms"]["Виза"]["outside"]:
            put(p["name"], p["terms"], ("Виза",) + (PERSON_DOCS if p["role"] == DRIVER else PERSON_DOCS[:2]))
    for c in b.cars.values():
        put(str(c.get("plate") or c.get("model") or ""), _terms_of(b, "car:" + str(c["_id"]), CAR_DOCS), CAR_DOCS)
    for i in b.items.values():
        if not i.get("removed"):
            v = item_view(b, i)
            put(v["name"], v["terms"], tuple(v["terms"]))
    return sorted(out, key=lambda r: (r["n"], fold(r["name"])))


def bills_due(b: Book, day: str = "") -> list:
    """Оплаты аренды: просроченные, сегодняшние и до конца недели вперёд."""
    day = day or b.day
    cars: dict = {}
    for c in b.cars.values():
        r = b.rent_of(c)
        if r:
            cars.setdefault(r["id"], []).append(str(c.get("plate") or ""))
    out = [{"id": r["id"], "name": r["name"], "plates": cars.get(r["id"], []), **bill} for r in b.rents.values()
           for bill in [b.bills.get(r["line"]) if r["line"] else None]
           if bill and bill["due"] and (bill["late"] or bill["due"] <= plus(day, SOON))]
    return sorted(out, key=lambda x: (x["due"], fold(x["name"])))


# ── журнал пробега ──────────────────────────────────────────────────────────
async def mileage(b: Book, month: str) -> dict:
    """Показания месяца по машинам с разницей против прошлого — тот же журнал,
    что у водителей. Снимок открывается по id показания."""
    thumbs = {str(r["_id"]): str(r.get("thumb") or "") for r in await core.rows(
        "car_intakes", {"at": {"$gte": bizday.day_start(month + "-01") - bizday.PAD}}, limit=5000)}
    out: dict = {}
    for cid, got in _by_car(b.readings, "car_id").items():
        last = None
        for r in sorted(got, key=lambda r: core.when(r.get("at")) or core.now()):
            km, day = int(r.get("km") or 0), car_intake.rec_day(r)
            if not _live(r):
                continue
            if day[:7] == month:
                rid = str(r["_id"])
                out.setdefault(cid, []).append({
                    "id": rid, "by": str(r.get("driver") or ""), "day": day, "time": core.hm(r.get("at")),
                    "km": km or None, "delta": km - last if km and last else None,
                    "why": car_intake.WHY_RU.get(str(r.get("why") or ""), ""), "note": str(r.get("note") or ""),
                    "skipped": bool(r.get("skipped")), "senior": bool(r.get("by_senior")), "photo": bool(r.get("photo")),
                    "exam": str(r.get("exam") or ""),
                    "thumb": thumbs.get(rid, "")})
            if km:
                last = km
    for rows in out.values():
        rows.reverse()
    months = sorted({car_intake.rec_day(r)[:7] for r in b.readings if _live(r)} | {b.day[:7]}, reverse=True)
    return {"month": month, "months": [m for m in months if m], "cars": out,
            "fuel": await _or(_fuel(month), {}, "бензин")}


async def _fuel(month: str) -> dict:
    """Бензин месяца по машинам — записи «Финансов», где машину назвали."""
    import finance_routes as fin
    days = fin._month_days(month)
    lines = {str(ln["_id"]) for ln in await db.fin_budget_get(month) if fin._is_fuel(ln)}
    out: dict = {}
    for e in await db.fin_entries_get(days[0], days[-1]):
        if e.get("car") and str(e.get("line") or "") in lines:
            out[str(e["car"])] = out.get(str(e["car"]), 0) + fin.calc._n(e.get("amount"))
    return {cid: fin.calc._i(n) for cid, n in out.items()}


# ── оплаты аренды ───────────────────────────────────────────────────────────
async def payments(b: Book) -> dict:
    """Что уже оплачено рентакарам и какие залоги у них лежат — из книги."""
    import finance_routes as fin
    names = {r["line"]: r["id"] for r in b.rents.values() if r["line"]}
    lines = {str(ln["_id"]): names[str(ln["name"])]
             for ln in await core.rows("fin_budget_lines", {"name": {"$in": list(names)}}) if fin._line_group(ln) == "car"}
    paid = [{"id": str(e["_id"]), "rent": lines[str(e["line"])], "day": str(e.get("day") or ""),
             "amount": fin.calc._i(fin.calc._n(e.get("amount"))), "note": str(e.get("comment") or "")}
            for e in await db.fin_entries_where({"line": {"$in": list(lines)}, "deposit": {"$ne": True}})
            if e.get("book", "rp") == "rp"]
    paid.sort(key=lambda e: e["day"], reverse=True)
    held = [{"id": str(d["id"]), "rent": lines[str(d["line"])], "day": d["day"], "amount": d["amount"], "left": d["left"],
             "back": d["back"], "lost": d["lost"], "used": d["used"], "open": d["open"], "note": d["comment"]}
            for d in await fin._deposits() if str(d["line"]) in lines]
    return {"paid": paid[:300], "deposits": held}
