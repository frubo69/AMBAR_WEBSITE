"""Саморевизия по понедельникам (владелец, 20 дек 2026: «каждый понедельник теперь
водители обязаны делать саморевизию. Первый, кто открыл смену на районе, освобождается
от этой ответственности… тот, кто второй, смену открыть не сможет до того, как не
сделает саморевизию… И у второго и у третьего будет смена заблокирована, пока хотя бы
один из них не проведёт эту ревизию… Первый водитель не должен быть от них зависим»;
«давай с этого понедельника… коснётся только водителей на B1 и B3… А со следующей
недели уже всех районов»).

Настоящие ручки водителя и чек-лист STAR, подпись водителя — как у телеграма, база в
памяти, часы — по команде (Дубай):
  А. За какую неделю район её должен: B1 и B3 — с 21 дек, остальные — с 28-го.
  Б. Понедельник: первый открывает свободно; второму и третьему — отказ, пока никто из
     них её не провёл; провёл второй — открыто и третьему, и наоборот.
  В. Остальные требования к открытию — в силе и после неё.
  Г. Что в зачёт не идёт: отменённая, возобновлённая, воскресная, ревизия старшего.
  Д. Не провели в понедельник — держит и во вторник; провели — со вторника о ней ни слова.
  Е. Двое нажали разом; закрыл и открывает снова; тест-водитель; ревизия выключена;
     база не отвечает; на районе нечего считать.
  Ж. Чек-лист STAR, пока она обязательна: «Саморевизия не проведена» — до 12:30 впереди,
     потом красная, пока не проведут; провели — «Проверить саморевизию».

С 21 дек 2026 саморевизия смену не держит (владелец: «срочно делай так чтобы открыть смену
можно было без саморевизии / сам функционал саморевизии оставляй / но это не должно быть
обязательным для открытия смены»): замок выключен одной строкой, driver_routes.AUDIT_HOLDS_SHIFT.
  З. Как выложено (замок выключен): второй и третий открывают смену без неё, пункта на
     экране смены нет; строки «Саморевизия не проведена» в чек-листе нет ни в один день
     (владелец, 27 дек 2026: «сейчас пока саморевизия для открытия смены не обязательно.
     Убери алерт из чек-листа на нее, а то его, получается, никак не снять»); проведённая
     по-прежнему ждёт проверки старшего; сама ревизия водителя и счёт недели — как были;
     остальные требования к открытию — в силе.
Разделы А–Ж идут с включённым замком: он цел, и вернуть его — та же строка.

    python3 tools/test_self_audit.py
"""
import asyncio, hashlib, hmac, json, os, sys, time
from datetime import datetime as _dt, timedelta, timezone
from urllib.parse import urlencode
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["AMBAR_DRIVER_AUDIT"] = "1"
import logging
logging.disable(logging.CRITICAL)
from aiohttp import web                                                  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer, make_mocked_request   # noqa: E402
from mongomock_motor import AsyncMongoMockClient                         # noqa: E402
import db, bizday, stock_routes as SR                                    # noqa: E402
import config_staff as staff                                             # noqa: E402
import driver_routes as DR, owner_auth, driver_audit as DA               # noqa: E402
import owner_routes, op_route, geo_watch, car_intake                     # noqa: E402

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

# ── часы ──
DUBAI = timezone(timedelta(hours=4))
СЕЙЧАС = [_dt(2026, 12, 21, 12, 0, tzinfo=DUBAI)]


class _Любой(type):
    def __instancecheck__(cls, x): return isinstance(x, _dt)


class Часы(_dt, metaclass=_Любой):
    @classmethod
    def now(cls, tz=None): return СЕЙЧАС[0].astimezone(tz) if tz else СЕЙЧАС[0].replace(tzinfo=None)


for _m in (bizday, SR, DR, DA, owner_routes):
    _m.datetime = Часы
def пора(d, h, m=0, месяц=12): СЕЙЧАС[0] = _dt(2026, месяц, d, h, m, tzinfo=DUBAI)

TOKEN = "123456:TEST"
DR.DRIVER_BOT_TOKEN = TOKEN
# B1 — трое, B2, B3, B4 — по двое, B5 — один.
ROSTER = {101: ("Водитель А", "jvc"), 102: ("Водитель Б", "jvc"), 103: ("Водитель В", "jvc"),
          201: ("Водитель Г", "bbay"), 202: ("Водитель Д", "bbay"),
          301: ("Водитель Е", "silicon"), 302: ("Водитель Ж", "silicon"),
          401: ("Водитель З", "alguses"), 402: ("Водитель И", "alguses"), 501: ("Водитель К", "tecom")}
ИМЯ = {u: n for u, (n, _) in ROSTER.items()}
async def _nosync(*a, **k): return None
staff.sync = _nosync
staff.is_away = lambda *a, **k: False
staff.here = lambda names: list(names or [])
staff.driver_by_tg = lambda uid: {"name": ROSTER[uid][0], "district": ROSTER[uid][1]} if uid in ROSTER else None
staff.all_drivers = lambda: [{"name": n, "district": d} for n, d in ROSTER.values()]
staff.DISTRICT_DRIVERS = {o: [n for n, d in ROSTER.values() if d == o] for o in ("jvc", "bbay", "silicon", "alguses", "tecom")}
staff.test_driver = lambda uid, force=False: {"name": "Тест", "district": "jvc", "test": True}
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)

ГЕО = {"ok": True}
async def _geo(me, since=None): return {"ok": ГЕО["ok"], "stream": ГЕО["ok"], "watch_ok": ГЕО["ok"], "left_min": 60}
МАШИНА = {"need": False}
async def _car(me): return {"need": МАШИНА["need"], "since": "", "why": "new", "car": None}
async def _ничего(*a, **k): return None
async def _пусто(*a, **k): return []
async def _ссылка(): return ""
DR._geo_for = _geo
car_intake.state = _car
geo_watch.geo_bot_link = _ссылка
DR._in_route = _пусто
DR._late_alert = _ничего
owner_routes.notify_owners = _ничего
op_route.send = _ничего


def init_data(uid):
    pairs = {"auth_date": str(int(time.time())), "query_id": "q",
             "user": json.dumps({"id": uid, "first_name": "x"}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


async def чек(day=""):
    """Строки чек-листа STAR: «не проведена» и «проверить»."""
    r = make_mocked_request("GET", "/api/owner/checklist" + (f"?day={day}" if day else ""))
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    h = owner_routes.handle_checklist
    while hasattr(h, "__wrapped__"): h = h.__wrapped__
    rows = json.loads((await h(r)).text)["rows"]
    вид = lambda i: [(x["t"], x["s"], x["state"], x["go"], x["n"]) for x in rows if x["id"] == i]
    return вид("audit_self"), вид("audit_drv"), [x["id"] for x in rows]


async def новая_база():
    db._db = AsyncMongoMockClient()["ambar_self_audit"]
    for oid, код in (("jvc", "a"), ("bbay", "b"), ("silicon", "c"), ("alguses", "d"), ("tecom", "e")):
        await db.save_stock_count(oid, "2026-12-18", {
            "district": oid, "day": "2026-12-18", "counted_at": "2026-12-18T06:00:00+00:00", "first_time": True,
            "counted_by": 0, "lines": [{"id": "p1", "name": "p1", "price": 100, "unit": 1, "actual": 3, "counted": True}]})
        for i in range(3):
            await db._db.qr_codes.insert_one({
                "_id": f"{код}{i}", "status": "active", "product_id": "p1", "product_name": "Absolut 1 ltr",
                "label": f"p1#{код}{i}", "district": oid, "origin": oid, "src": "cover", "qty": 1,
                "at": _dt(2026, 12, 18, 6, 0, tzinfo=timezone.utc)})
    SR.base_drop()


async def смена_районов(day):
    """Оператор открыл смену всех районов и отметил всех водителей на работе."""
    for o in staff.DISTRICT_DRIVERS:
        await db._db.shift_opens.update_one({"day": day, "district": o}, {"$set": {
            "day": day, "district": o, "at": СЕЙЧАС[0].astimezone(timezone.utc),
            "drivers": {n: True for n in staff.DISTRICT_DRIVERS[o]}}}, upsert=True)
        for n in staff.DISTRICT_DRIVERS[o]:
            await db.save_driver_day(day, n, {"working": True})


async def main():
    await новая_база()
    app = web.Application()
    DR.setup(app); SR.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def drv(uid, method, path, body=None, **h):
            r = await cl.request(method, "/api/driver/" + path, json=body,
                                 headers={"Authorization": "tma " + init_data(uid), **h})
            return r.status, (await r.json() if r.content_type == "application/json" else {})
        async def пункт(uid):
            """Что у водителя на экране смены: пункт саморевизии и можно ли открыть."""
            v = (await drv(uid, "GET", "shift"))[1]
            s = v.get("self_audit")
            return ((s["state"], s["need"]) if s else None), v["can_open"]
        async def открыть(uid, **h):
            st, b = await drv(uid, "POST", "shift/open", **h)
            return "открыта" if st == 200 and b.get("opened") else (st, b.get("error"))
        async def ревизия(uid, *что):
            for w in что:
                код = {"jvc": "a0", "bbay": "b0", "silicon": "c0", "alguses": "d0"}[ROSTER[uid][1]]
                st, b = await drv(uid, "POST", "audit/" + w, {"code": код, "ses": "s"} if w == "scan" else {})
                if not b.get("ok"): return w, b.get("error")
            return "ok"
        async def открыта(uid, day):
            return bool((await db.get_driver_day(day, ИМЯ[uid]) or {}).get("shift_open_at"))

        print("── З. с 21 дек 2026 саморевизия смену не держит ────────────────")
        eq("замок выключен — так и выложено", DR.AUDIT_HOLDS_SHIFT, False)
        пн = "2026-12-21"
        пора(21, 12, 0); await смена_районов(пн)
        eq("первый открыл", await открыть(101), "открыта")
        eq("неделя её ждёт, никто не провёл", [(s["state"], s["need"]) for s in [await DA.weekly_state(o, пн) for o in ("jvc", "silicon")]],
           [("idle", True)] * 2)
        eq("у второго и третьего пункта на экране смены нет, открыть можно", [await пункт(u) for u in (102, 103)], [(None, True)] * 2)
        eq("второй открыл смену без саморевизии", await открыть(102), "открыта")
        eq("и третий", await открыть(103), "открыта")
        eq("смены у всех троих открыты", [await открыта(u, пн) for u in (101, 102, 103)], [True] * 3)
        eq("B3: оба открыли без неё", [await открыть(302), await пункт(301), await открыть(301)], ["открыта", (None, True), "открыта"])
        пора(21, 12, 31)
        не, пров, ids = await чек()
        eq("чек-лист STAR: «Саморевизия не проведена» нет, проверять нечего, остальные строки на месте",
           (не, пров, [i for i in ("shift", "audit") if i in ids]), ([], [], ["shift", "audit"]))
        пора(21, 12, 40)
        eq("водитель с открытой сменой проводит её как обычную ревизию", await ревизия(102, "start", "scan", "finish"), "ok")
        s = await DA.weekly_state("jvc", пн)
        eq("неделя её засчитала: кто и когда", (s["state"], s["need"], s["by"], s["at"][:16]), ("done", False, "Водитель Б", "2026-12-21T08:40"))
        не, пров, _ = await чек()
        eq("в чек-листе проведённая ждёт проверки старшего, про B3 — ни слова",
           (не, [(r[0], r[1].split(" · ")[0], r[2], r[3]) for r in пров]),
           ([], [("Проверить саморевизию", "B1 JVC", "late", "audit_drv")]))
        пора(22, 12, 0); await смена_районов("2026-12-22")
        eq("вторник: B3 так и не провёл — оба открывают", [await открыть(301), await пункт(302), await открыть(302)],
           ["открыта", (None, True), "открыта"])
        ни_дня = []
        for d, h, m in ((22, 13, 0), (27, 20, 0), (28, 9, 0), (28, 12, 0), (28, 12, 31), (30, 22, 0)):
            пора(d, h, m); ни_дня += (await чек())[0]
        eq("и дальше её в чек-листе нет: ни во вторник, ни в воскресенье, ни с 28-го, когда срок у всех районов", ни_дня, [])
        eq("в прошедшем дне — тоже", (await чек("2026-12-23"))[0], [])
        await новая_база(); пора(21, 12, 0); await смена_районов(пн)
        await открыть(101)
        await db.save_driver_day(пн, ИМЯ[103], {"working": False})
        eq("остальные требования в силе: выходного не пускает отметка", [await пункт(103), await открыть(103)], [(None, False), (409, "marked_off")])
        ГЕО["ok"] = False
        eq("без трансляции — нет", [(await пункт(102))[1], await открыть(102)], [False, (409, "no_geo")])
        ГЕО["ok"] = True; МАШИНА["need"] = True
        eq("без приёма машины — нет", [(await пункт(102))[1], await открыть(102)], [False, (409, "need_car")])
        МАШИНА["need"] = False
        eq("всё выполнено — открыл, саморевизию никто не проводил", [await открыть(102), (await DA.weekly_state("jvc", пн))["state"]], ["открыта", "idle"])

        # Дальше — сам замок 20 дек: он цел и включается одной строкой.
        DR.AUDIT_HOLDS_SHIFT = True
        await новая_база()
        print("── А. за какую неделю ──────────────────────────────────────────")
        дни = [f"2026-12-{d}" for d in (20, 21, 22, 27, 28, 31)] + ["2027-01-03", "2027-01-04"]
        с21 = ["", "2026-12-21", "2026-12-21", "2026-12-21", "2026-12-28", "2026-12-28", "2026-12-28", "2027-01-04"]
        с28 = ["", "", "", "", "2026-12-28", "2026-12-28", "2026-12-28", "2027-01-04"]
        for o, ждём in (("jvc", с21), ("silicon", с21), ("bbay", с28), ("alguses", с28), ("tecom", с28)):
            eq(f"{DA.OFFICE_CODES[o]}: вс 20 — пн 4 янв", [DA.weekly_due(o, d) for d in дни], ждём)
        eq("неизвестному району — нет", DA.weekly_due("нет такого", "2026-12-28"), "")

        print("── Б. понедельник 21 декабря, B1: трое водителей ───────────────")
        пн = "2026-12-21"
        пора(21, 12, 0); await смена_районов(пн)
        eq("смену ещё никто не открывал — пункта нет ни у кого, открыть можно",
           [await пункт(u) for u in (101, 102, 103)], [(None, True)] * 3)
        eq("первый открыл без саморевизии", await открыть(101), "открыта")
        eq("у него пункта нет", (await пункт(101))[0], None)
        eq("у второго и третьего — не проведена, открыть нельзя",
           [await пункт(u) for u in (102, 103)], [(("idle", True), False)] * 2)
        s = (await drv(102, "GET", "shift"))[1]["self_audit"]
        eq("район — код и название", (s["code"], s["name"], s["by"], s["at"]), ("B1", "JVC", "", ""))
        eq("второму отказ и мимо экрана", await открыть(102), (409, "need_audit"))
        eq("третьему тоже", await открыть(103), (409, "need_audit"))
        eq("смена от отказа не открылась", [await открыта(u, пн) for u in (102, 103)], [False, False])
        пора(21, 12, 20)
        eq("второй начал ревизию", await ревизия(102, "start", "scan"), "ok")
        s = (await drv(103, "GET", "shift"))[1]["self_audit"]
        eq("третий видит, что она идёт и кто её начал", (s["state"], s["need"], s["by"], s["at"][:16]),
           ("running", True, "Водитель Б", "2026-12-21T08:20"))
        eq("пока идёт — обоим нельзя", [await открыть(u) for u in (102, 103)], [(409, "need_audit")] * 2)
        пора(21, 12, 55)
        eq("второй завершил", await ревизия(102, "finish"), "ok")
        s = (await drv(103, "GET", "shift"))[1]["self_audit"]
        eq("у третьего — проведена: кто и когда", (s["state"], s["need"], s["by"], s["at"][:16]),
           ("done", False, "Водитель Б", "2026-12-21T08:55"))
        eq("открыть можно обоим", [(await пункт(u))[1] for u in (102, 103)], [True, True])
        eq("третий открыл, сам не считая", await открыть(103), "открыта")
        eq("и второй", await открыть(102), "открыта")

        print("── Б. другие районы в тот же понедельник ───────────────────────")
        eq("B2: первый и второй — без неё", [await открыть(201), await пункт(202), await открыть(202)],
           ["открыта", (None, True), "открыта"])
        eq("B4: то же", [await открыть(401), await открыть(402)], ["открыта", "открыта"])
        eq("B3: первый — свободно, второй — нет", [await открыть(302), await открыть(301)], ["открыта", (409, "need_audit")])
        eq("ревизия B1 району B3 не засчитана", (await пункт(301))[0], ("idle", True))
        eq("первый может провести и сам — второму откроется", [await ревизия(302, "start", "scan", "finish"), await пункт(301)],
           ["ok", (("done", False), True)])

        print("── Г. что в зачёт не идёт ──────────────────────────────────────")
        eq("возобновили — снова не проведена", [await ревизия(302, "reopen"), await пункт(301), await открыть(301)],
           ["ok", (("running", True), False), (409, "need_audit")])
        eq("отменили — не проведена", [await ревизия(302, "cancel"), await пункт(301), await открыть(301)],
           ["ok", (("idle", True), False), (409, "need_audit")])
        await cl.post("/api/owner/stock/audit/start", json={"district": "silicon", "as": "Старший"}, headers={"Authorization": "tma 1"})
        await cl.post("/api/owner/stock/audit/scan", json={"district": "silicon", "code": "c1"}, headers={"Authorization": "tma 1"})
        r = await cl.post("/api/owner/stock/audit/finish", json={"district": "silicon", "as": "Старший"}, headers={"Authorization": "tma 1"})
        eq("ревизия старшего её не заменяет", (r.status, (await пункт(301))[0], await открыть(301)), (200, ("idle", True), (409, "need_audit")))

        print("── Ж. чек-лист STAR в понедельник ──────────────────────────────")
        пора(21, 12, 29)
        не, пров, ids = await чек()
        eq("до 12:30 — впереди, ведёт в «Смены»; B1 уже проведён, остался B3",
           не, [("Саморевизия не проведена", "B3 Силикон", "soon", "shifts", 1)])
        пора(21, 12, 30)
        eq("с 12:30 — красная", [r[2] for r in (await чек())[0]], ["late"])
        eq("проведённая на B1 ждёт старшего", [(r[0], r[1].split(" · ")[0], r[2], r[3]) for r in пров],
           [("Проверить саморевизию", "B1 JVC", "late", "audit_drv")])
        eq("«не проведена» стоит прямо над «проверить»", ids.index("audit_drv") - ids.index("audit_self"), 1)

        print("── Д. вторник ──────────────────────────────────────────────────")
        вт = "2026-12-22"
        пора(22, 10, 30)
        eq("назавтра красная с утра", (await чек())[0], [("Саморевизия не проведена", "B3 Силикон", "late", "shifts", 1)])
        пора(22, 12, 0); await смена_районов(вт)
        eq("B1 провёл вчера — во вторник о ней ни слова", [await открыть(102), await пункт(101), await открыть(101)],
           ["открыта", (None, True), "открыта"])
        eq("B3 не провёл — первый свободен, хоть вчера был вторым; второму нельзя",
           [await открыть(301), await пункт(302), await открыть(302)],
           ["открыта", (("idle", True), False), (409, "need_audit")])
        пора(22, 13, 0)
        eq("провёл во вторник — открылось", [await ревизия(302, "start", "scan", "finish"), await пункт(302), await открыть(302)],
           ["ok", (("done", False), True), "открыта"])
        eq("строка ушла, осталось проверить обе", [(await чек())[0], sorted(r[1].split(" ")[0] for r in (await чек())[1])], [[], ["B1", "B3"]])

        print("── В. остальные требования в силе ──────────────────────────────")
        await новая_база(); пора(21, 12, 0); await смена_районов(пн)
        await открыть(101)
        await db.save_driver_day(пн, ИМЯ[103], {"working": False})
        eq("выходной, и не проведена — не пускает ни то, ни другое", [(await пункт(103)), await открыть(103)],
           [(("idle", True), False), (409, "marked_off")])
        await ревизия(103, "start", "scan", "finish")
        eq("третий провёл — второму открылось", await пункт(102), (("done", False), True))
        eq("сам третий отмечен выходным — саморевизия этого не отменяет", [(await пункт(103))[1], await открыть(103)], [False, (409, "marked_off")])
        ГЕО["ok"] = False
        eq("без трансляции — тоже", [(await пункт(102))[1], await открыть(102)], [False, (409, "no_geo")])
        ГЕО["ok"] = True; МАШИНА["need"] = True
        eq("без приёма машины — тоже", [(await пункт(102))[1], await открыть(102)], [False, (409, "need_car")])
        МАШИНА["need"] = False
        eq("всё выполнено — открыл", await открыть(102), "открыта")

        print("── Г. часы понедельника ────────────────────────────────────────")
        await новая_база(); пора(21, 5, 30)
        eq("досчитали на воскресной смене, в 5:30", await ревизия(302, "start", "scan", "finish"), "ok")
        пора(21, 12, 0); await смена_районов(пн); await открыть(301)
        eq("за понедельник не идёт", await пункт(302), (("idle", True), False))
        await новая_база(); пора(21, 5, 40); await ревизия(302, "start", "scan")
        пора(21, 6, 10); eq("начали на воскресной, завершили в 6:10", await ревизия(302, "finish"), "ok")
        пора(21, 12, 0); await смена_районов(пн); await открыть(301)
        eq("идёт: понедельник начался", await пункт(302), (("done", False), True))
        пора(28, 9, 0)
        eq("до десяти утра нового понедельника чек-лист — ещё прошлая неделя: B1 за неё не провёл",
           (await чек())[0], [("Саморевизия не проведена", "B1 JVC", "late", "shifts", 1)])

        print("── со следующей недели — все районы ────────────────────────────")
        пн2 = "2026-12-28"
        пора(28, 12, 0); await смена_районов(пн2)
        eq("чек-лист: все, кроме B5 — там водитель один", (await чек())[0],
           [("Саморевизия не проведена", "B1 · B2 · B3 · B4", "soon", "shifts", 4)])
        eq("B2 и B4: второй теперь заперт", [await открыть(201), await открыть(202), await открыть(402), await открыть(401)],
           ["открыта", (409, "need_audit"), "открыта", (409, "need_audit")])
        eq("B3: прошлая неделя не в счёт", [await открыть(302), await открыть(301)], ["открыта", (409, "need_audit")])
        eq("B5: единственный водитель открывает как обычно", [await пункт(501), await открыть(501)], [(None, True), "открыта"])
        eq("чек-лист прошлой недели о нынешней не знает", (await чек("2026-12-23"))[0],
           [("Саморевизия не проведена", "B1 JVC", "late", "shifts", 1)])

        print("── Е. двое разом, закрыл и снова, тест, выключена, сбой ────────")
        await новая_база(); пора(21, 12, 0); await смена_районов(пн)
        быстро = db.save_driver_day                  # база отвечает не сразу: без очереди на район открылись бы все трое
        async def медленно(*a, **k):
            await asyncio.sleep(0.03)
            return await быстро(*a, **k)
        db.save_driver_day = медленно
        rs = await asyncio.gather(*(открыть(u) for u in (302, 302)))
        eq("первый нажал дважды — сам себя не запер", [r for r in rs if r == (409, "need_audit")], [])
        rs = await asyncio.gather(*(открыть(u) for u in (101, 102, 103)))
        db.save_driver_day = быстро
        eq("трое нажали разом — первый один", sorted(map(str, rs)), ["(409, 'need_audit')", "(409, 'need_audit')", "открыта"])
        первый = (101, 102, 103)[rs.index("открыта")] if "открыта" in rs else 101
        await db.save_driver_day(пн, ИМЯ[первый], {"shift_close_at": СЕЙЧАС[0].astimezone(timezone.utc)})
        пора(21, 14, 0); await db._db.shift_opens.update_one({"day": пн, "district": "jvc"}, {"$set": {"at": СЕЙЧАС[0].astimezone(timezone.utc)}})
        второй = next(u for u in (101, 102, 103) if u != первый)
        eq("первый закрыл смену — второй от этого первым не стал", (await пункт(второй))[0], ("idle", True))
        настоящее = DR._after_close
        DR._after_close = _ничего                    # оператор открыл новую смену: запрета «закрыта» нет
        eq("а сам он сегодня уже открывал — открывает снова без неё", [await пункт(первый), await открыть(первый)], [(None, True), "открыта"])
        await ревизия(второй, "start", "scan", "finish"); await открыть(второй)
        await ревизия(второй, "reopen"); await db.save_driver_day(пн, ИМЯ[второй], {"shift_close_at": СЕЙЧАС[0].astimezone(timezone.utc)})
        третий = next(u for u in (101, 102, 103) if u not in (первый, второй))
        eq("второй открыл, потом ревизию возобновили: третьего держит, а его самого, закрывшего и открывающего снова, нет",
           [(await пункт(третий))[0], await пункт(второй), await открыть(второй)], [("running", True), (None, True), "открыта"])
        await ревизия(второй, "cancel"); второй = третий
        DR._after_close = настоящее
        eq("тест-водителю района B1 — без неё", await DR._self_audit({"name": "Тест", "district": "jvc", "test": True}, пн, {}), None)
        eq("водителю без района — тоже", await DR._self_audit({"name": "Ничей", "district": ""}, пн, {}), None)
        os.environ["AMBAR_DRIVER_AUDIT"] = "0"
        eq("ревизия у водителей выключена — не требуем и не напоминаем", [await пункт(второй), (await чек())[0]], [(None, True), []])
        os.environ["AMBAR_DRIVER_AUDIT"] = "1"
        for имя in ("driver_audits_done", "get_driver_days"):
            было = getattr(db, имя)
            async def упала(*a, **k): raise RuntimeError("база")
            setattr(db, имя, упала)
            s = await DR._self_audit({"name": ИМЯ[второй], "district": "jvc"}, пн, {})
            setattr(db, имя, было)
            eq(f"{имя} не ответила — не запираем", s, None)
        db.driver_audits_done, было = упала, db.driver_audits_done
        не, _, ids = await чек(); db.driver_audits_done = было
        eq("и чек-лист открывается, без этой строки", (не, "shift" in ids), ([], True))
        eq("после сбоя — снова заперт", (await пункт(второй)), (("idle", True), False))
        await db._db.qr_codes.update_many({"district": "jvc"}, {"$set": {"status": "written"}})
        eq("на районе ни одной бутылки с кодом — считать нечего, не запираем", (await пункт(второй))[0], None)

    print()
    print("ВСЕ ОК" if not FAIL else f"ПРОВАЛЕНО {len(FAIL)}: " + "; ".join(FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
