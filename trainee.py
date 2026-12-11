"""Ученик — человек команды до того, как стал водителем.

Владелец, 11 дек 2026: «у нас есть водители, а есть ученики, сейчас учёта
учеников нет… приезжают ещё и ученики, которые впоследствии после стажировки
становятся полноценными водителями… ученик закрепляется за каким-то водителем,
который его катает и показывает, что к чему. Своей машины у ученика нет,
только вот 40 дирхам он получает в любом случае каждый день. А потом рано или
поздно он получает повышение и переквалифицируется из ученика в полноценного
водителя со своим авто и питанием 80/40, как у всех… нужно продумать ручку,
чтоб эти 40 можно было ему отключить за какой-то отдельный день… как только
он становится водителем — чтобы одной кнопкой его можно было везде добавлять
и до кучи выдавалась ссылка на приложение, как у всех водителей».

Кто он в данных. Один человек — одна запись и одно имя до и после повышения:

  • человек в «Зарплатах» (fin_people) с ролью trainee и периодом работы с
    отметкой tr (finance_pay): на месте, в отъезде его нет, оклад за эти дни
    не идёт;
  • рядом — trainee: {mentor, district, since}: наставник, район (когда
    наставника нет) и день, с которого ему идёт питание;
  • в реестре водителей (drivers) его нет, пока он ученик. Поэтому его нет в
    сменах, бригадах операторов, заказах, чек-листе, геопозиции, заявках и
    ревизиях — ни одно из этих мест отдельно править не пришлось.

Район ученика — район наставника (решение владельца, 11 дек 2026): переставили
наставника или сменили его — ученик следом; без наставника район выбирают
руками (district_of).

40 в день. Питание ученика — расход района, как питание водителя «дома»
(решение владельца, 11 дек 2026), и лежит так же: запись дня в driver_days —
working False, отметка trainee, район и наставник того дня в самой записи.
Записи заводит sync: на каждый день с дня, когда ученика завели в STAR
(since), по сегодняшний, пока день лежит в периоде ученика; день отъезда и
день повышения в период не входят. Прошлые дни, до since, не досчитываются.
Запись несёт район сама, поэтому прожитые дни не переезжают, когда наставника
переставили или ученик стал водителем в другом районе; сегодняшняя запись идёт
за наставником до конца суток. Выключить день — meal_off на записи
(config_staff.meal_of отдаёт 0), вернуть — снять.

Повышение (promote в trainee_routes) — с дня нажатия: период ученика закрыт
этим днём, обычный открыт с него же; роль trainee снята, человек заведён в
реестр водителей, сегодняшняя запись дня перестаёт быть записью ученика (в ней
остаётся «дома», 40: оператор отметит на смене — станет 80, запись одна, 40 и
80 не сложатся).
"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import date, datetime, timedelta, timezone

import bizday
import db
import config_staff as staff
import finance_pay as pay
from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES

log = logging.getLogger("trainee")

ROLE = "trainee"
MEAL = staff.MEAL_TRAINEE
LOOP_SEC = 60


def today() -> str:
    return bizday.biz_day()


def info(doc: dict | None) -> dict:
    """Что записано у человека про ученичество: наставник, район (когда
    наставника нет), с какого дня идёт питание, когда стал водителем."""
    t = (doc or {}).get("trainee") or {}
    return {"mentor": str(t.get("mentor") or ""), "district": str(t.get("district") or ""),
            "since": str(t.get("since") or "")[:10], "promoted": str(t.get("promoted") or "")[:10]}


def was(doc: dict | None) -> bool:
    """Был ли человек учеником хоть день: роль ученика или период с отметкой."""
    d = doc or {}
    return d.get("role") == ROLE or any(p.get("tr") for p in pay.work_clean(d.get("work")))


def is_now(doc: dict | None, day: str = "") -> bool:
    """Ученик ли он в этот день: не убран из зарплат и день лежит в периоде
    ученика."""
    d = doc or {}
    return not d.get("hidden") and pay.tr_day(d.get("work"), day or today())


def district_of(doc: dict | None, home: dict | None = None) -> str:
    """Район ученика сейчас: район наставника по реестру (с перестановками,
    уехавший наставник район тоже держит); наставника нет или его нет в реестре
    — район, выбранный руками."""
    t = info(doc)
    if home is None:
        home = staff.district_map()
    oid = home.get(t["mentor"]) if t["mentor"] else ""
    if oid in OFFICE_IDS:
        return oid
    return t["district"] if t["district"] in OFFICE_IDS else ""


def name_key(s) -> str:
    return re.sub(r"\s+", " ", str(s or "")).strip().casefold()


def name_taken(name: str, docs: list) -> str:
    """Чьё это имя уже: 'driver', 'operator', 'person' или пусто. Имя — ключ
    человека в деньгах: оклад, штрафы, питание и записи дня лежат под ним.
    Ученик с именем водителя (в том числе уехавшего или убранного из реестра),
    оператора или любого человека ведомости склеил бы деньги двух людей."""
    k = name_key(name)
    if not k:
        return ""
    drivers = {name_key(r.get("name")) for r in staff.roster_rows()} | {name_key(n) for n in staff.all_driver_names()}
    if k in drivers:
        return "driver"
    ops = {name_key(n) for n in staff.operator_names()} | {name_key(s.get("name")) for s in staff.SENIOR_OPERATORS} \
        | {name_key(n) for n in staff.SENIOR_STAR_IDS}
    if k in ops:
        return "operator"
    for d in docs or []:
        key = str(d.get("_id") or "")
        if k in (name_key(key), name_key(key.split(" · ")[0])):
            return "person"
    return ""


def _span(a: str, b: str):
    d, end = date.fromisoformat(a), date.fromisoformat(b)
    while d <= end:
        yield d.isoformat()
        d += timedelta(days=1)


def due_days(doc: dict, day: str, start: str = "") -> list:
    """Дни, за которые ученику положена запись питания: с дня, когда его
    завели (since), не раньше начала учёта (start) и не позже day, — те из
    них, что лежат в периоде ученика."""
    lo = max(info(doc)["since"] or day, start or "")
    if not pay._day(lo) or not pay._day(day) or lo > day:
        return []
    work = doc.get("work")
    return [d for d in _span(lo, day) if pay.tr_day(work, d)]


async def sync(name: str = "", day: str = "", who: str = "") -> dict:
    """Привести записи дня учеников к их периодам.

      1. запись ученика за день, который в период ученика не входит (период
         поправили, ученик уехал), — убрать;
      2. недостающие записи с since по сегодня — завести; существующую запись
         не трогаем: в ней может стоять выключенный день;
      3. сегодняшняя запись идёт за наставником: сменили наставника или его
         переставили — район и наставник в ней новые. Прошлые дни не меняются.

    Без имени — круг (loop): все, у кого роль ученика (ученики сейчас и
    уехавшие, не став водителем). С именем — один человек, и тот, кто уже стал
    водителем: так зовут сразу после каждой правки его периодов. who — кто
    правил: если от правки поменялись деньги прошедших дней, владельцам уходит
    «правка задним числом», как от любой другой.

    Возвращает, что сделано: {added, dropped, moved} парами (имя, день)."""
    day = day or today()
    import fin_start
    try:
        start = await fin_start.get() or ""
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] день старта учёта не прочитан: {e}")
        start = ""
    home = staff.district_map()
    out = {"added": [], "dropped": [], "moved": []}
    for d in await db.fin_people_get():
        nm = str(d.get("_id") or "")
        if not nm or (nm != name if name else d.get("role") != ROLE) or not was(d):
            continue
        have = await db.trainee_days(nm)
        gone = [str(r.get("day") or "") for r in have if not pay.tr_day(d.get("work"), str(r.get("day") or ""))]
        if gone:
            await db.trainee_days_drop(nm, gone)
            out["dropped"] += [(nm, x) for x in gone]
        if d.get("hidden"):
            continue
        t, oid = info(d), district_of(d, home)
        got = {str(r.get("day") or "") for r in have}
        need = [x for x in due_days(d, day, start) if x not in got]
        if need and not oid:
            log.warning(f"[trainee] {nm}: ни наставника, ни района — питание не записано ({len(need)} дн)")
            need = []
        for x in need:
            if await db.trainee_day_add(x, nm, {"working": False, "district": oid, "mentor": t["mentor"],
                                                "auto_at": datetime.now(timezone.utc).isoformat()}):
                out["added"].append((nm, x))
        cur = next((r for r in have if r.get("day") == day and day not in gone), None)
        if cur and oid and (cur.get("district") != oid or str(cur.get("mentor") or "") != t["mentor"]):
            await db.trainee_day_set(day, nm, {"district": oid, "mentor": t["mentor"]})
            out["moved"].append((nm, day))
    if any(out.values()):
        late = sorted(x[1] for x in out["added"] + out["dropped"] if x[1] < day)
        log.info(f"[trainee] записи дня: +{len(out['added'])} −{len(out['dropped'])} ↔{len(out['moved'])}"
                 + (f" · прошедшие дни {late[0]}…{late[-1]}" if late else ""))
        if late and who:
            try:
                import backdate
                n_add = sum(1 for x in out["added"] if x[1] < day)
                n_drop = sum(1 for x in out["dropped"] if x[1] < day)
                what = " · ".join(x for x in (f"добавлено {n_add} дн" if n_add else "", f"убрано {n_drop} дн" if n_drop else "") if x)
                await backdate.notify(late[0], who, "питание ученика", f"{name or 'ученики'} — {what}, по {MEAL} AED")
            except Exception as e:                           # noqa: BLE001
                log.warning(f"[trainee] правка задним числом не сказана: {e}")
    return out


async def sync_safe(name: str = "", who: str = "") -> None:
    """sync, который не роняет ручку: правку периода записали, а записи дня
    догонит круг."""
    try:
        await sync(name, who=who)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[trainee] записи дня не приведены ({name or 'все'}): {e}")


async def loop():
    """Раз в минуту — записи дня учеников: новые сутки начались, наставника
    переставили. Без учеников круг — одно чтение людей."""
    while True:
        await sync_safe()
        await asyncio.sleep(LOOP_SEC)


def view(doc: dict, day: str = "", home: dict | None = None) -> dict:
    """Ученик одной строкой — для команды, виз и страницы ученика."""
    day = day or today()
    t = info(doc)
    oid = district_of(doc, home)
    w = pay.work_now(doc.get("work"), day)
    tr = [p for p in pay.work_clean(doc.get("work")) if p.get("tr")]
    return {"name": str(doc.get("_id") or ""), "mentor": t["mentor"],
            "mentor_away": bool(t["mentor"]) and staff.is_away(t["mentor"]),
            "district": oid, "district_code": OFFICE_CODES.get(oid, ""), "district_name": OFFICE_NAMES.get(oid, ""),
            "own_district": t["district"] if not t["mentor"] else "",
            # приехал — начало последнего периода ученика; since — с какого дня идёт питание
            "arrived": tr[-1]["from"] if tr else "", "since": t["since"],
            "now": is_now(doc, day), "day_n": w.get("day_n") if w.get("tr") else 0,
            "promoted": t["promoted"]}


async def active(day: str = "") -> list:
    """Кто сейчас ученик — по имени, с наставником и районом."""
    day = day or today()
    home = staff.district_map()
    out = [view(d, day, home) for d in await db.fin_people_get() if was(d) and is_now(d, day)]
    out.sort(key=lambda x: x["name"])
    return out


def day_view(r: dict, day: str = "") -> dict:
    """Запись дня ученика строкой страницы: день, идёт ли питание, сколько,
    за каким районом и с каким наставником."""
    oid = str(r.get("district") or "")
    amount = staff.meal_of(r)
    return {"day": str(r.get("day") or ""), "on": not r.get("meal_off"), "amount": amount,
            "district": oid, "district_code": OFFICE_CODES.get(oid, ""), "mentor": str(r.get("mentor") or ""),
            "today": str(r.get("day") or "") == (day or today()),
            "off_by": str(r.get("meal_off_by") or "") if r.get("meal_off") else ""}


async def card(name: str, day: str = "") -> dict | None:
    """Страница ученика: кто он, наставник и район, дни с питанием (новые
    сверху) и итог. None — такого человека нет или он учеником не был."""
    day = day or today()
    doc = next((d for d in await db.fin_people_get() if str(d.get("_id") or "") == name), None)
    if not doc or not was(doc):
        return None
    rows = [day_view(r, day) for r in await db.trainee_days(name)]
    rows.sort(key=lambda r: r["day"], reverse=True)
    away = not pay.work_now(doc.get("work"), day).get("on")
    work = pay.work_clean(doc.get("work"))
    # уехал — последний период закрыт днём не позже сегодняшнего (тот же счёт, что у архива уехавших)
    gone = work[-1]["to"] if work and work[-1]["to"] and work[-1]["to"] <= day else ""
    return {**view(doc, day), "today": day, "meal": MEAL, "away": away, "gone": gone,
            "role": ROLE if doc.get("role") == ROLE else "driver",
            "days": rows, "n_on": sum(1 for r in rows if r["on"]), "n_off": sum(1 for r in rows if not r["on"]),
            "total": sum(r["amount"] for r in rows)}


def month_stats(rows: list) -> dict:
    """{имя: {days, off, sum}} по записям дня учеников — для строки ученика в
    ведомости месяца: сколько дней шло питание, сколько выключено, сумма."""
    out: dict = {}
    for r in rows or []:
        if not r.get("trainee"):
            continue
        s = out.setdefault(str(r.get("driver") or ""), {"days": 0, "off": 0, "sum": 0})
        m = staff.meal_of(r)
        s["sum"] += m
        s["off" if r.get("meal_off") else "days"] += 1
    return out
