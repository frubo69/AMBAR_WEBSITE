"""Скан ревизии на сервере: в ревизию, которая не идёт, бутылка не ложится, а
повтор того же скана с телефона — не «уже посчитана» (21 дек 2026, огрехи из
описания скана ревизии для ChatGPT; владелец: «и чини ещё что нашёл»).

Было: STAR принимал скан в завершённую, отменённую и не начатую ревизию и
отвечал «посчитана» — человек у полки верил, что бутылка в счёте, а итог
ревизии был уже записан. Запрос, на который не пришёл ответ, уходил заново и
получал «уже посчитана» — жёлтое на бутылке, которую только что посчитали.

Настоящие ручки STAR и водителя (aiohttp, stock_routes и driver_routes), база в
памяти:
  А. Ревизия старшего: скан и «убрать скан» — только пока она идёт. До «Начать»,
     после «Завершить», после «Отменить» — 409 с причиной и состоянием ревизии,
     в проходе ничего не меняется; после «Возобновить» — снова принимаются.
  Б. Повтор того же скана (метка rid та же) — «новая», счёт не растёт; другая
     метка, метки нет, метки нет у записи — «уже посчитана». Метка чистится.
  В. Водитель: метка доходит до того же ядра; отказ — ответом, не ошибкой.

    python3 tools/test_aud_scan_server.py
"""
import asyncio, hashlib, hmac, json, os, sys, time
from datetime import datetime, timezone
from urllib.parse import urlencode
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["AMBAR_DRIVER_AUDIT"] = "1"
os.environ["OWNER_WEBAPP_URL"] = "https://stand.example/owner/"
import logging
logging.disable(logging.CRITICAL)
from aiohttp import web                                                  # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                         # noqa: E402
import db, stock_routes as SR                                            # noqa: E402
import config_staff as staff                                             # noqa: E402
import driver_routes as DR, owner_auth, driver_audit as DA               # noqa: E402
import owner_routes, op_route, qr_routes                                 # noqa: E402

FAIL = []
def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)

ДЕНЬ = "2026-09-19"
T0 = datetime(2026, 9, 19, 6, 0, tzinfo=timezone.utc)
SR._biz_day = lambda *a, **k: ДЕНЬ
TOKEN = "123456:TEST"
DR.DRIVER_BOT_TOKEN = TOKEN
ROSTER = {101: {"name": "Водитель А", "district": "jvc"}}
async def _nosync(*a, **k): return None
staff.sync = _nosync
staff.driver_by_tg = lambda uid: dict(ROSTER[uid]) if uid in ROSTER else None
staff.test_driver = lambda uid, force=False: None
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _тихо(*a, **k): return None
owner_routes.notify_owners = _тихо                   # сообщения старшему и операторам — не наружу
op_route.send = _тихо


class Ответ(dict):
    """Ответ ручки. Нет поля — пустой ответ, а не обрыв: сломанное ядро обязано
    провалить пункт, а не уронить тест посередине."""
    def __missing__(self, k): return Ответ()


async def _ответ(r):
    return json.loads(await r.text(), object_hook=Ответ) if r.content_type == "application/json" else Ответ()


def init_data(uid):
    pairs = {"auth_date": str(int(time.time())), "query_id": "q",
             "user": json.dumps({"id": uid, "first_name": "x"}, separators=(",", ":"))}
    check = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    pairs["hash"] = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(pairs)


async def посеять():
    """JVC: Absolut 5, из них четыре с кодами."""
    d = db._db
    await db.save_stock_count("jvc", "2026-09-18", {"district": "jvc", "day": "2026-09-18",
        "counted_at": T0.isoformat(), "first_time": True, "counted_by": 0,
        "lines": [{"id": "p1", "name": "p1", "price": 100, "unit": SR._unit(SR._catalog()["p1"]), "actual": 5,
                   "counted": True}]})
    for i in range(4):
        await d.qr_codes.insert_one({"_id": f"a{i}", "status": "active", "product_id": "p1",
            "product_name": "Absolut 1 ltr", "label": f"p1#a{i}", "district": "jvc", "origin": "jvc",
            "src": "cover", "qty": 1, "at": T0})
    SR.base_drop()


async def main():
    db._db = AsyncMongoMockClient()["ambar_aud_scan_server"]
    await посеять()
    app = web.Application()
    DR.setup(app); SR.setup(app); qr_routes.setup(app)
    async with TestClient(TestServer(app)) as cl:
        async def own(path, body=None, method="POST", params=None):
            r = await cl.request(method, "/api/owner/stock/audit" + path, json=body, params=params,
                                 headers={"Authorization": "tma 1"})
            return r.status, await _ответ(r)
        async def drv(path, body=None, method="POST"):
            r = await cl.request(method, "/api/driver/audit" + path, json=body,
                                 headers={"Authorization": "tma " + init_data(101)})
            return r.status, await _ответ(r)
        async def проход(ключ):
            """Что лежит в проходе ревизии: коды и их метки — прямо из базы."""
            col = db._db.driver_audit_scans if db.audit_is_driver(ключ) else db._db.audit_scans
            return sorted((s["code"], s.get("rid", "")) for s in await col.find({"district": "jvc", "day": ключ}).to_list(1000))
        async def скан(code, ключ, **k):
            return await own("/scan", {"district": "jvc", "code": code, "day": ключ, "ses": "s1", **k})
        async def убрать(code, ключ):
            return await own("/scan/undo", {"district": "jvc", "code": code, "day": ключ})

        print("── А. ревизия старшего: сканируют, только пока она идёт ───────")
        ключ = ДЕНЬ
        st, r = await скан("a0", ключ)
        eq("до «Начать»: 409 not_started, в ответе состояние «не начата»",
           (st, r["error"], r["audit"]["state"]), (409, "not_started", "idle"))
        st, r = await own("/scan", {"district": "jvc", "code": "a0"})
        eq("…то же, когда ключ ревизии не назван", (st, r["error"]), (409, "not_started"))
        st, r = await убрать("a0", ключ)
        eq("«убрать скан» до «Начать» — тот же отказ", (st, r["error"]), (409, "not_started"))
        eq("в проходе пусто", await проход(ключ), [])

        st, r = await own("/start", {"district": "jvc", "as": "Старший"})
        eq("начали", (st, r["audit"]["state"]), (200, "running"))
        st, r = await скан("a0", ключ, rid="r-1")
        eq("идёт — принят: новая, своя, счёт 1", (st, r["ok"], r["new"], r["verdict"], r["count"], r["total"]),
           (200, True, True, "ok", 1, 1))
        st, r = await скан("a1", ключ)
        eq("вторая бутылка", (st, r["new"], r["total"]), (200, True, 2))
        st, r = await убрать("a1", ключ)
        eq("«убрать скан», пока идёт, — снят", (st, r["ok"], r["total"]), (200, True, 1))

        st, r = await own("/finish", {"district": "jvc", "day": ключ, "as": "Старший"})
        eq("завершили", (st, r["audit"]["state"] in ("pending", "closed")), (200, True))
        было = await проход(ключ)
        st, r = await скан("a2", ключ, rid="r-9")
        eq("после «Завершить»: 409 finished, в ответе состояние завершённой",
           (st, r["error"], r["audit"]["state"] in ("pending", "closed")), (409, "finished", True))
        st, r = await скан("a0", ключ, rid="r-1")
        eq("…и повтор уже записанного скана — тоже отказ", (st, r["error"]), (409, "finished"))
        st, r = await убрать("a0", ключ)
        eq("«убрать скан» из завершённой — отказ", (st, r["error"]), (409, "finished"))
        eq("проход завершённой не изменился", await проход(ключ), было)

        st, r = await own("/reopen", {"district": "jvc", "day": ключ, "as": "Старший"})
        eq("возобновили", (st, r["audit"]["state"]), (200, "running"))
        st, r = await скан("a2", ключ, rid="r-9")
        eq("после «Возобновить» скан снова принят", (st, r["new"], r["total"]), (200, True, 2))

        st, r = await own("/drop", {"district": "jvc", "day": ключ, "as": "Старший"})
        eq("отменили", (st, r["ok"]), (200, True))
        st, r = await скан("a3", ключ)
        eq("после «Отменить»: 409 not_started, состояние «не начата»",
           (st, r["error"], r["audit"]["state"]), (409, "not_started", "idle"))
        st, r = await убрать("a0", ключ)
        eq("«убрать скан» из отменённой — отказ", (st, r["error"]), (409, "not_started"))
        eq("в проход отменённой отказанный скан не лёг (её сканы ушли в архив при отмене)", await проход(ключ), [])

        print("── Б. повтор того же скана ─────────────────────────────────────")
        st, r = await own("/start", {"district": "jvc", "as": "Старший"})
        ключ = (await own("/sheet", method="GET", params={"district": "jvc"}))[1]["day"]
        eq("новый заход после отмены идёт, проход пуст", (r["audit"]["state"], await проход(ключ)), ("running", []))
        st, r = await скан("a0", ключ, rid="r-1")
        eq("скан с меткой — новая", (r["new"], r["count"], r["total"]), (True, 1, 1))
        st, r = await скан("a0", ключ, rid="r-1")
        eq("тот же скан пришёл второй раз (ответ не дошёл, телефон повторил) — снова «новая», счёт тот же",
           (st, r["new"], r["count"], r["total"]), (200, True, 1, 1))
        st, r = await скан("a0", ключ, rid="r-2")
        eq("на бутылку навели ещё раз (метка другая) — «уже посчитана»", (r["new"], r["total"]), (False, 1))
        st, r = await скан("a0", ключ)
        eq("страница, открытая до 21 дек 2026, метку не шлёт — «уже посчитана»", (r["new"], r["total"]), (False, 1))
        st, r = await скан("a1", ключ)
        st, r = await скан("a1", ключ)
        eq("бутылку записали без метки, навели ещё раз без метки — «уже посчитана», как было всегда", (r["new"], r["total"]), (False, 2))
        st, r = await скан("a1", ключ, rid="r-3")
        eq("бутылку записали без метки, повтор с меткой — «уже посчитана»", (r["new"], r["total"]), (False, 2))
        st, r = await скан("a2", ключ, rid=" r 4$/<x>-_" + "z" * 40)
        eq("метка чистится: буквы, цифры, «-» и «_», до 24 знаков",
           await проход(ключ), [("a0", "r-1"), ("a1", ""), ("a2", "r4x-_" + "z" * 19)])
        eq("…и повтор с той же меткой её узнаёт", (await скан("a2", ключ, rid=" r 4$/<x>-_" + "z" * 40))[1]["new"], True)
        eq("пустая метка — не метка", (SR._scan_rid(None), SR._scan_rid(""), SR._scan_rid("  ")), ("", "", ""))

        print("── В. водитель ─────────────────────────────────────────────────")
        st, r = await drv("/scan", {"code": "a0", "rid": "d-1"})
        eq("до «Начать» — отказ ответом (200, ok: false), а не ошибкой", (st, r["ok"], r["error"]), (200, False, "not_started"))
        st, r = await drv("/start", {})
        дключ = r["day"]
        eq("начал: ключ ревизии водителя, идёт", (db.audit_is_driver(дключ), r["audit"]["state"]), (True, "running"))
        st, r = await drv("/scan", {"code": "a0", "day": дключ, "ses": "s1", "rid": "d-1"})
        eq("скан с меткой — новая", (r["ok"], r["new"], r["total"]), (True, True, 1))
        st, r = await drv("/scan", {"code": "a0", "day": дключ, "ses": "s1", "rid": "d-1"})
        eq("тот же скан второй раз — снова «новая», счёт тот же", (r["ok"], r["new"], r["total"]), (True, True, 1))
        st, r = await drv("/scan", {"code": "a0", "day": дключ, "ses": "s1", "rid": "d-2"})
        eq("навели ещё раз — «уже посчитана»", (r["new"], r["total"]), (False, 1))
        eq("метка лежит в проходе ревизии водителя, проход старшего не тронут",
           (await проход(дключ), await проход(ключ)), ([("a0", "d-1")], [("a0", "r-1"), ("a1", ""), ("a2", "r4x-_" + "z" * 19)]))
        st, r = await drv("/finish", {"day": дключ})
        st, r = await drv("/scan", {"code": "a1", "day": дключ, "rid": "d-3"})
        eq("после «Завершить» — отказ ответом", (st, r["ok"], r["error"]), (200, False, "finished"))

    print("\nвсё прошло" if not FAIL else "\nНЕ ПРОШЛИ: " + repr(FAIL))
    sys.exit(1 if FAIL else 0)


if __name__ == "__main__":
    asyncio.run(main())
