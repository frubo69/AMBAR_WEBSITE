"""История распределения вместе со сбором (владелец, 2 дек 2026: «история
должна быть и сбора и распределения»).

mongomock + настоящие ручки (finance_routes: /finance/book/day/ok,
/finance/book/day; owner_routes: /cash-round/history):
  • «Подтвердить распределение» — запись kind ok: раскладка (Барракуда, РП+
    наличными; с 12 дек 2026 крипту в раскладку не вписывают — в записи
    cr_in, вся крипта дня: она вся в РП этим днём), выручка и ЧП дня на тот
    момент, кто — именем; повторное подтверждение — again;
  • отмена подтверждения (/finance/book/day/undo; владелец, 2 дек 2026:
    «сделай так, чтобы распределение можно было отменить»): день снова не
    подтверждён, суммы остались черновиком, запись kind undo с раскладкой;
    у последнего подтверждения active, пока день подтверждён, после отмены —
    undone; отменять нечего — 409; подтвердили заново — активно только новое;
    у подтверждения до журнала отмена дописывает его в журнал временем и
    именем подтверждения;
  • правка поля раскладки уже подтверждённого дня — kind set: поле, было →
    стало; черновик неподтверждённого дня в журнал не идёт;
  • правка поля не из раскладки («сдали по факту») — не в журнале;
  • подтверждения до журнала восстанавливаются из книги (fin_days: ok, ok_at),
    старше окна — нет, то же подтверждение из журнала — не дважды; у дня до
    начала учёта — без ЧП;
  • история — новые первыми, сбор (events) от распределения не меняется;
  • kind=cash — только сбор (dist пуст), kind=dist — только распределение
    (events пуст), без kind и с кривым — обе;
  • сломанный журнал истории не роняет: без него история отдаёт книгу.

    python3 tools/test_dist_history.py
"""
import asyncio, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone, timedelta                    # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, finance_routes as fr, owner_auth      # noqa: E402
import backdate, rates, tron, wallet_routes as wr, config_staff as staff   # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _молча(*a, **k): return None
backdate.notify = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def orders_from(since): return {}
own.db.orders_from = orders_from
staff.drivers = lambda *a, **k: []

TODAY = fr._biz_day()
D = lambda k: (datetime.strptime(TODAY, "%Y-%m-%d") - timedelta(days=k)).strftime("%Y-%m-%d")
OK, DAY, HIST = "/api/owner/finance/book/day/ok", "/api/owner/finance/book/day", "/api/owner/cash-round/history"
UNDO = "/api/owner/finance/book/day/undo"


async def main():
    db._db = AsyncMongoMockClient()["ambar_dist_history"]
    import fin_start
    await fin_start.set_day(D(8), "тест")
    app = web.Application(); fr.setup(app); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def get(p, **q):
            r = await cl.get(p, params=q, headers=H); return await r.json()
        async def post(p, b):
            r = await cl.post(p, json=b, headers=H); return r.status, await r.json()

        print("── Подтверждение — запись в журнале ─────────────────────────────")
        h = await get(HIST, days=30)
        eq("история пуста: ни сбора, ни распределения", (h["n"], h["events"], h["dist"]), (0, [], []))
        st, r = await post(OK, {"day": D(2), "aside": 100, "collected": 50, "as": "Старший"})
        eq("выручки у дня нет — раскладывать нечего: 409, в журнале пусто (27 дек 2026)",
           (st, r.get("error"), r.get("base"), (await get(HIST, days=30))["dist"]), (409, "over_split", 0, []))
        for k, v in ((2, 1000), (1, 500)): await db.fin_day_set(D(k), {"handed_fact": v})          # выручка — «собрал по факту»
        st, r = await post(OK, {"day": D(2), "aside": 100, "collected": 50, "as": "Старший"})
        eq("подтвердили D-2", (st, r.get("ok")), (200, True))
        h = await get(HIST, days=30); e = h["dist"][0]
        eq("одна запись: подтверждено, раскладка, кто", (len(h["dist"]), e["kind"], e["day"], e["aside"], e["collected"], e["by"], e["again"]),
           (1, "ok", D(2), 100, 50, "Старший", False))
        # с 12 дек 2026 крипту в раскладку не вписывают: в записи — вся крипта дня, она вся в РП этим днём (здесь её нет)
        eq("в записи — крипта дня; «РП+ криптой» числом и «закрыто криптой» в ней нет", (e["cr_in"], e["collected_cr"], "cr_cover" in e), (0, None, False))
        eq("выручка и ЧП дня на момент подтверждения — из книги", (e["base"], e["np_plus"] is not None, isinstance(e["id"], str) and not e["id"].startswith("ok:")), (1000, True, True))
        eq("сбор не тронут", (h["n"], h["events"]), (0, []))

        print("── Правка раскладки подтверждённого дня ─────────────────────────")
        st, r = await post(DAY, {"day": D(2), "field": "aside", "value": 120, "as": "Старший"})
        eq("поправили Барракуду", st, 200)
        h = await get(HIST, days=30); e = h["dist"][0]
        eq("запись: изменено, было → стало, кто", (len(h["dist"]), e["kind"], e["day"], e["field"], e["was"], e["value"], e["by"]),
           (2, "set", D(2), "aside", 100, 120, "Старший"))
        st, r = await post(DAY, {"day": D(2), "field": "collected_cr", "value": 0, "as": "Старший"})
        h = await get(HIST, days=30)
        eq("крипту в раскладку дня больше не вписать: отказ, журнал тот же", (st, r.get("error"), len(h["dist"]), h["dist"][0]["field"]), (400, "bad_field", 2, "aside"))
        st, r = await post(DAY, {"day": D(2), "field": "handed_fact", "value": 999, "as": "Старший"})
        h = await get(HIST, days=30)
        eq("«сдали по факту» — не раскладка, не в журнале", (st, len(h["dist"])), (200, 2))

        print("── Черновик неподтверждённого дня — не в журнале ────────────────")
        st, r = await post(DAY, {"day": D(1), "field": "aside", "value": 70, "as": "Старший"})
        h = await get(HIST, days=30)
        eq("черновик D-1 записан в книгу, журнал тот же", (st, len(h["dist"])), (200, 2))
        st, r = await post(OK, {"day": D(1), "aside": 70, "collected": 10, "collected_cr": 0, "as": "Старший"})
        h = await get(HIST, days=30); e = h["dist"][0]
        eq("подтверждение D-1 — запись с черновиком", (st, len(h["dist"]), e["kind"], e["day"], e["aside"], e["collected"]), (200, 3, "ok", D(1), 70, 10))
        eq("«РП+ криптой», присланное прежней страницей, в день не легло",
           ((await db.fin_days_get(D(1), D(1))).get(D(1)) or {}).get("collected_cr"), None)

        print("── Повторное подтверждение ──────────────────────────────────────")
        st, r = await post(OK, {"day": D(2), "aside": 120, "collected": 60, "as": "Старший"})
        h = await get(HIST, days=30); e = h["dist"][0]
        eq("подтверждено заново", (st, len(h["dist"]), e["kind"], e["again"], e["aside"], e["collected"]), (200, 4, "ok", True, 120, 60))
        eq("новые первыми", [x["at"] for x in h["dist"]] == sorted([x["at"] for x in h["dist"]], reverse=True), True)

        print("── Отмена подтверждения ─────────────────────────────────────────")
        act = lambda h, day: [(x["active"], x["undone"]) for x in h["dist"] if x["kind"] == "ok" and x["day"] == day]
        h = await get(HIST, days=30, kind="dist")
        eq("активно только последнее подтверждение D-2; D-1 активно", (act(h, D(2)), act(h, D(1))), ([(True, False), (False, False)], [(True, False)]))
        st, r = await post(UNDO, {"day": D(2), "as": "Старший", "window": 30})
        e = r["dist"][0]
        eq("отменили D-2: запись undo с раскладкой, в ответе история распределения и книга",
           (st, r.get("ok"), e["kind"], e["day"], e["aside"], e["collected"], e["by"], r["events"], "book" in r),
           (200, True, "undo", D(2), 120, 60, "Старший", [], True))
        m = (await db.fin_days_get(D(2), D(2))).get(D(2)) or {}
        eq("день снова не подтверждён, суммы остались черновиком", (m.get("ok"), m.get("ok_at"), m.get("ok_by"), m.get("aside"), m.get("collected")), (None, None, None, 120, 60))
        eq("в книге день без раскладки — снова к распределению", bool(next(d for d in r["book"]["days"] if d["day"] == D(2))["ok"]), False)
        eq("подтверждения D-2 не активны, последнее — отменено; D-1 активно", (act(r, D(2)), act(r, D(1))), ([(False, True), (False, False)], [(True, False)]))
        st, r = await post(UNDO, {"day": D(2), "as": "Старший"})
        eq("отменять нечего — 409 not_confirmed", (st, r.get("error")), (409, "not_confirmed"))
        st, r = await post(OK, {"day": D(2), "aside": 130, "collected": 70, "as": "Старший"})
        h = await get(HIST, days=30, kind="dist")
        eq("подтвердили заново — активно только новое, оно не «заново»", (st, act(h, D(2)), h["dist"][0]["again"]), (200, [(True, False), (False, True), (False, False)], False))

        print("── Подтверждения до журнала — из книги ──────────────────────────")
        now = datetime.now(timezone.utc)
        await db.fin_day_set(D(3), {"ok": True, "ok_by": "Старый старший", "ok_at": (now - timedelta(hours=5)).replace(tzinfo=None),
                                    "aside": 10, "collected": 5, "collected_cr": 0})
        await db.fin_day_set(D(4), {"ok": True, "ok_by": "Старый старший", "ok_at": now - timedelta(days=40),
                                    "aside": 11, "collected": 6, "collected_cr": 0})
        await db.fin_day_set(D(5), {"ok": True, "ok_by": "Старый старший", "aside": 12, "collected": 7})
        h = await get(HIST, days=30)
        rest = [x for x in h["dist"] if x["id"].startswith("ok:")]
        eq("восстановлено одно: D-3 (D-4 старше окна, D-5 без времени)", [(x["day"], x["kind"], x["by"], x["aside"], x["collected"]) for x in rest],
           [(D(3), "ok", "Старый старший", 10, 5)])
        eq("выручка и ЧП восстановленного — из книги месяца", (rest[0]["base"], rest[0]["np_plus"] is not None), (0, True))
        eq("подтверждения из журнала не удвоились (D-2: три, D-1: одно)",
           (sum(1 for x in h["dist"] if x["kind"] == "ok" and x["day"] == D(2)), sum(1 for x in h["dist"] if x["kind"] == "ok" and x["day"] == D(1))), (3, 1))
        eq("лента по времени, восстановленное на своём месте", h["dist"][-1]["id"].startswith("ok:"), True)
        eq("восстановленное подтверждение активно — его можно отменить", (rest[0]["active"], rest[0]["undone"]), (True, False))
        st, r = await post(UNDO, {"day": D(3), "as": "Старший", "window": 30})
        d3 = [(x["kind"], x["by"], x["id"].startswith("ok:"), x["active"], x["undone"]) for x in r["dist"] if x["day"] == D(3)]
        eq("отмена подтверждения до журнала: оно дописано в журнал (не из книги) и отменено, сверху — отмена",
           (st, d3), (200, [("undo", "Старший", False, False, False), ("ok", "Старый старший", False, False, True)]))
        eq("дописанное — временем подтверждения, последним в ленте", (r["dist"][-1]["day"], r["dist"][-1]["at"][:16]), (D(3), (now - timedelta(hours=5)).isoformat()[:16]))
        eq("день D-3 в книге больше не подтверждён", ((await db.fin_days_get(D(3), D(3))).get(D(3)) or {}).get("ok"), None)
        await db.fin_day_set(D(9), {"ok": True, "ok_by": "Старый старший", "ok_at": now - timedelta(hours=3),
                                    "aside": 1, "collected": 1, "collected_cr": 0})
        h = await get(HIST, days=30)
        old_ = next(x for x in h["dist"] if x["day"] == D(9))
        eq("подтверждение дня до начала учёта: есть, выручка есть, ЧП нет", (old_["kind"], old_["aside"], old_["base"] is not None, old_["np_plus"]), ("ok", 1, True, None))

        print("── Две истории: kind ────────────────────────────────────────────")
        всё = await get(HIST, days=30)
        c = await get(HIST, days=30, kind="cash"); d = await get(HIST, days=30, kind="dist"); x = await get(HIST, days=30, kind="хм")
        eq("kind=cash — распределения нет", (c["dist"], c["n"]), ([], всё["n"]))
        eq("kind=dist — сбора нет, распределение то же", (d["events"], d["n"], [e["id"] for e in d["dist"]]), ([], 0, [e["id"] for e in всё["dist"]]))
        eq("кривой kind — обе", ([e["id"] for e in x["dist"]] == [e["id"] for e in всё["dist"]], x["n"]), (True, всё["n"]))

        print("── Сломанный журнал истории не роняет ───────────────────────────")
        orig = db.dist_events_since
        async def _bad(at): raise RuntimeError("журнал недоступен")
        db.dist_events_since = _bad
        h = await get(HIST, days=30)
        eq("без журнала — только книга (D-3 отменён — его нет)", ([x["day"] for x in h["dist"]], h["n"]), ([D(2), D(1), D(9)], 0))
        db.dist_events_since = orig

    print("\nИТОГ: " + ("все прошли" if not FAIL else "ПРОВАЛЫ: " + ", ".join(FAIL)))
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
