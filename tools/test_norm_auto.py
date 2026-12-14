"""Нормы — на расчёт программы (tools/norm_auto.py): снять ручные нормы разом,
с копией для отката и записью в историю норм.

mongomock + настоящие db.*, stock_routes и сам инструмент; каталог настоящий,
продажи и нормы выдуманы. Проверяем:

  А  пробный прогон: что снимется, что останется (ноль, табак), итоги по районам
     — и в базе не меняется ничего;
  Б  --only: только названные районы; чужое название — отказ;
  В  --apply: копия в файле, ручные нормы больше нуля сняты, ноль и табак на
     месте, правило норм — «forecast», история — «вернули расчёт» с именем;
     заявка и «Нормы» считают от расчёта;
  Г  повторный --apply — снимать нечего;
  Д  откат: нормы и правило из копии; поставленное руками после снятия не
     трогается; история;
  Е  сбой посреди снятия и «снялось не всё» — всё возвращается, как было;
  Ж  --no-history; прежнего правила не было — после отката его снова нет.

    python3 tools/test_norm_auto.py
"""
import asyncio, json, os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS", "AMBAR_DRIVER_IDS", "AMBAR_OPERATOR_IDS",
           "AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
import logging
logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta                             # noqa: E402
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, stock_routes as SR, stock_value                         # noqa: E402
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import norm_auto as M                                               # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


D = "2026-11-16"
async def _цены():
    return {"p1": 60.0}
stock_value.cost_map = _цены
НОРМЫ = {"jvc:p1": 40, "jvc:p2": 1, "bbay:p1": 3, "bbay:p31": 0, "jvc:p124": 5, "silicon:p1": 7,
         "tecom:p30": 2, "jvc:zzz": 4}
ПРАВИЛО = {"kind": "rule", "day": "2026-09-18", "cover": 10, "manual": 393}
СНЯТЬ = [("bbay", "p1", 3, 6), ("jvc", "p1", 40, 12), ("jvc", "p2", 1, 1), ("silicon", "p1", 7, 1), ("tecom", "p30", 2, 0)]


async def база(правило=ПРАВИЛО):
    db._db = AsyncMongoMockClient()["ambar_norm_auto"]
    d = db._db
    docs = []
    for i in range(1, 57):
        t = (datetime(2026, 11, 16) - timedelta(days=i)).strftime("%Y-%m-%dT08:00:00")
        docs.append({"order_id": f"a{i}", "timestamp": t, "office_id": "jvc", "status": "delivered", "items": [{"id": "p1", "qty": 2}]})
        docs.append({"order_id": f"b{i}", "timestamp": t, "office_id": "bbay", "status": "delivered", "items": [{"id": "p1", "qty": 1}]})
        # Силикон работает, но p1 не продавал ни разу — ему пробная; Tecom не продавал ничего — не работает.
        docs.append({"order_id": f"c{i}", "timestamp": t, "office_id": "silicon", "status": "delivered", "items": [{"id": "p2", "qty": 1}]})
    await d.orders.insert_many(docs)
    for key, v in НОРМЫ.items():
        o, _, pid = key.partition(":")
        await db.set_stock_norm(o, pid, v, 7)
    if правило:
        await db.stock_norm_rule_set(dict(правило))
    SR.forecast_drop(); SR.base_drop()
    return d


async def нормы():
    return {k: SR._num(v) for k, v in (await db.get_stock_norms()).items()}


async def история(d):
    rows = await d.stock_changes.find({"kind": "norm"}).to_list(100)
    out = [(r.get("district"), r.get("product_id"), r.get("old"), r.get("new"), r.get("how"), r.get("by")) for r in rows]
    return sorted(out, key=lambda t: (t[0], t[1], t[4] != "reset"))       # район, позиция, снятие раньше возврата


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def main():
    тихо = lambda s: None
    папка = tempfile.mkdtemp()
    cat = SR._catalog()

    print("А. пробный прогон")
    d = await база()
    fc = await SR._forecast(D)
    eq("расчёт на выдуманных продажах: JVC 2 в день — 12, Бизнес Бей 1 в день — 6",
       (fc["jvc"]["cells"]["p1"]["norm"], fc["bbay"]["cells"]["p1"]["norm"], fc["silicon"]["cells"]["p1"]["norm"],
        fc["jvc"]["cells"]["p2"]["norm"], fc["tecom"]["cells"]["p30"]["norm"]), (12, 6, 1, 1, 0))
    eq("Силикон p1 не продавал — пробная; Tecom не продал за восемь недель ничего — не работает, расчёт ему норму не ставит",
       (fc["silicon"]["cells"]["p1"]["why"], fc["tecom"]["cells"]["p30"]["why"], sorted({c["why"] for c in fc["tecom"]["cells"].values()}),
        SR._num(sum(c["norm"] for c in fc["tecom"]["cells"].values()))), ("trial", "idle", ["idle"], 0))
    слова = []
    r = await M.run(db, SR, apply=False, backup_dir=папка, day=D, say=слова.append)
    eq("снимется: было → станет", r["drop"], СНЯТЬ)
    eq("останутся: ноль, табак, позиция вне каталога", (r["zero"], r["tobacco"], r["gone"]), (["bbay:p31"], ["jvc:p124"], ["jvc:zzz"]))
    eq("пробный: в базе ничего не изменилось, файла нет", (r.get("dry"), await нормы(), await db.stock_norm_rule_get(), await история(d), os.listdir(папка)),
       (True, НОРМЫ, ПРАВИЛО, [], []))
    сумма = lambda o, без=(): SR._num(sum(c["norm"] for p, c in fc[o]["cells"].items() if cat[p].get("cat") != "Сигареты" and p not in без))
    eq("JVC: норма была на 28 бутылок больше расчёта", (r["by"]["jvc"]["was"], r["by"]["jvc"]["now"]), (сумма("jvc") + 28, сумма("jvc")))
    eq("в деньгах — 28 × закупка 60", r["by"]["jvc"]["was_aed"] - r["by"]["jvc"]["now_aed"], 1680)
    eq("Бизнес Бей: была на 3 меньше; пиво с ручным нулём в норму не идёт ни до, ни после",
       (r["by"]["bbay"]["was"], r["by"]["bbay"]["now"]), (сумма("bbay", ("p31",)) - 3, сумма("bbay", ("p31",))))
    eq("срок запаса района в ответе", [r["by"][o]["cover"] for o in SR.OFFICE_IDS], [4] * 5)
    eq("сказано словами: сколько снимется и что останется", [s for s in слова if "снимется" in s or "останутся" in s],
       ["ручных норм снимется: 5 — у 3 норма станет меньше, у 1 больше, у 1 та же",
        "останутся ручными: нулей 1, табака 1, позиций вне каталога 1"])
    eq("и что прогон пробный", слова[-1], "пробный прогон: ничего не записано (--apply — снять ручные нормы)")

    print("\nБ. только названные районы")
    r = await M.run(db, SR, apply=False, backup_dir=папка, day=D, only="B2", say=тихо)
    eq("--only B2: один район", (r["districts"], r["drop"], r["zero"], r["tobacco"]), (["bbay"], [("bbay", "p1", 3, 6)], ["bbay:p31"], []))
    r = await M.run(db, SR, apply=False, backup_dir=папка, day=D, only="jvc, b5", say=тихо)
    eq("--only jvc, b5: по id и по коду, в рабочем порядке", (r["districts"], [x[:2] for x in r["drop"]]),
       (["jvc", "tecom"], [("jvc", "p1"), ("jvc", "p2"), ("tecom", "p30")]))
    try:
        await M.run(db, SR, apply=True, backup_dir=папка, day=D, only="B2,B9", say=тихо); вышло = "прошло"
    except ValueError as e:
        вышло = str(e)
    eq("чужое название района — отказ, в базе ничего", (вышло, await нормы(), os.listdir(папка)), ("нет таких районов: b9", НОРМЫ, []))
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, only="B2", who="Савва", say=тихо)
    ждём = {k: v for k, v in НОРМЫ.items() if k != "bbay:p1"}
    eq("--apply --only B2: снята одна норма, остальные районы не тронуты", (r["ok"], await нормы()), (True, ждём))
    eq("в правиле записано, какие районы", (await db.stock_norm_rule_get()).get("districts"), ["bbay"])

    print("\nВ. --apply")
    d = await база()
    было_коллекций = {n: await d[n].count_documents({}) for n in ("orders", "supplies", "zayavki")}
    слова = []
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", say=слова.append)
    файлы = [f for f in os.listdir(папка) if f not in ()]
    копия = json.load(open(r["backup"]))
    eq("записано", (r["ok"], r["drop"]), (True, СНЯТЬ))
    eq("копия: все прежние нормы, прежнее правило и список снятого",
       ({k: SR._num(v) for k, v in копия["norms"].items()}, копия["rule"], копия["dropped"], os.path.basename(r["backup"]) in файлы),
       (НОРМЫ, ПРАВИЛО, ["bbay:p1", "jvc:p1", "jvc:p2", "silicon:p1", "tecom:p30"], True))
    eq("в базе остались ноль, табак и позиция вне каталога", await нормы(), {"bbay:p31": 0, "jvc:p124": 5, "jvc:zzz": 4})
    rule = await db.stock_norm_rule_get()
    eq("правило норм — расчёт программы", {k: rule.get(k) for k in ("kind", "day", "districts", "dropped", "kept_zero", "note")},
       {"kind": "forecast", "day": D, "districts": list(SR.OFFICE_IDS), "dropped": 5, "kept_zero": 1, "note": M.RULE_NOTE})
    eq("история норм: «вернули расчёт» с именем; норма, что не изменилась, — не событие", await история(d),
       [("bbay", "p1", 3, 6, "reset", "Савва"), ("jvc", "p1", 40, 12, "reset", "Савва"),
        ("silicon", "p1", 7, 1, "reset", "Савва"), ("tecom", "p30", 2, 0, "reset", "Савва")])
    eq("заказы, поставки и заявки инструмент не трогал", {n: await d[n].count_documents({}) for n in было_коллекций}, было_коллекций)
    eq("сказано, где копия и сколько снято", [s for s in слова if s.startswith("копия") or s.startswith("ручных норм снято")],
       [f"копия прежних норм: {r['backup']}", "ручных норм снято: 5; правило норм — расчёт программы"])
    o = await SR.order_rows(D, live=True)
    rows = {x["id"]: x for x in o["all_rows"]}
    eq("заявка считает от расчёта: JVC 12, Бизнес Бей 6, Силикон 1, Tecom виски 0",
       [rows[p]["cells"][o_]["norm"] for o_, p in (("jvc", "p1"), ("bbay", "p1"), ("silicon", "p1"), ("tecom", "p30"))], [12, 6, 1, 0])
    eq("ручной ноль в заявке — ноль, расчёт рядом", (rows["p31"]["cells"]["bbay"]["norm"], rows["p31"]["cells"]["bbay"]["suggested"]), (0, 0.5))
    eq("табак с ручной нормой — как был", (o["tobacco_qty"], o["norm_rule"].get("kind")), (5, "forecast"))
    req = make_mocked_request("GET", f"/api/owner/stock/norms?district=jvc&day={D}"); req["owner_id"] = 1
    w = json.loads((await голый(SR.handle_norms)(req)).text)
    eq("«Нормы» JVC: вручную — только табак, сверх расчёта ничего", (w["manual"], w["frozen_aed"], w["norm_rule"]["kind"]), (1, 0, "forecast"))

    print("\nГ. повторный --apply")
    n = len(os.listdir(папка))
    r2 = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", say=тихо)
    eq("снимать нечего: ни файла, ни записей", (r2.get("nothing"), r2["drop"], len(os.listdir(папка)) - n, len(await история(d))), (True, [], 0, 4))

    print("\nД. откат")
    await db.set_stock_norm("jvc", "p1", 20, 1)          # после снятия норму поставили руками
    слова = []
    rb = await M.rollback(db, SR, r["backup"], who="Савва", say=слова.append)
    eq("вернулись ручные нормы; поставленная руками после снятия — как стоит",
       (await нормы(), rb["back"], rb["kept"]),
       ({**НОРМЫ, "jvc:p1": 20}, ["bbay:p1", "jvc:p2", "silicon:p1", "tecom:p30"], ["jvc:p1"]))
    eq("правило норм — прежнее", await db.stock_norm_rule_get(), ПРАВИЛО)
    eq("история: снятие и возврат тем же человеком за десять минут гасят друг друга; остальное — как было",
       await история(d), [("jvc", "p1", 40, 12, "reset", "Савва"), ("jvc", "p2", None, 1, "hand", "Савва")])
    eq("сказано словами", слова, ["откат: вернул ручных норм 4 и прежнее правило; 1 клеток уже правили руками после снятия — оставил как стоят"])
    SR.base_drop()
    o = await SR.order_rows(D, live=True)
    rows = {x["id"]: x for x in o["all_rows"]}
    eq("заявка снова от ручных норм", [rows["p1"]["cells"][o_]["norm"] for o_ in ("jvc", "bbay", "silicon")], [20, 3, 7])
    d = await база()
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", say=тихо)
    await M.rollback(db, SR, r["backup"], who="Олеся", say=тихо)
    eq("откат другим человеком: в истории и снятие, и возврат", await история(d),
       [("bbay", "p1", 3, 6, "reset", "Савва"), ("bbay", "p1", None, 3, "hand", "Олеся"),
        ("jvc", "p1", 40, 12, "reset", "Савва"), ("jvc", "p1", None, 40, "hand", "Олеся"),
        ("jvc", "p2", None, 1, "hand", "Олеся"),
        ("silicon", "p1", 7, 1, "reset", "Савва"), ("silicon", "p1", None, 7, "hand", "Олеся"),
        ("tecom", "p30", 2, 0, "reset", "Савва"), ("tecom", "p30", None, 2, "hand", "Олеся")])
    eq("нормы — ровно прежние", await нормы(), НОРМЫ)

    print("\nЕ. сбой")
    d = await база()
    _del = db.del_stock_norm
    n = [0]
    async def падает(o, pid):
        n[0] += 1
        if n[0] == 3:
            raise RuntimeError("база не ответила")
        return await _del(o, pid)
    db.del_stock_norm = падает
    слова = []
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", say=слова.append)
    eq("база упала на третьей клетке: снятое возвращено, правило и история не тронуты",
       (r["ok"], await нормы(), await db.stock_norm_rule_get(), await история(d)), (False, НОРМЫ, ПРАВИЛО, []))
    eq("сказано словами", [s for s in слова if "НЕ ВСЁ" in s], ["СНЯЛОСЬ НЕ ВСЁ (2 из 5): база не ответила — возвращаю"])
    async def молчит(o, pid):
        if (o, pid) == ("silicon", "p1"):
            return None
        return await _del(o, pid)
    db.del_stock_norm = молчит
    слова = []
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", say=слова.append)
    eq("одна норма молча не снялась: всё возвращено, как было",
       (r["ok"], r.get("left"), await нормы(), await db.stock_norm_rule_get(), await история(d)),
       (False, ["silicon:p1"], НОРМЫ, ПРАВИЛО, []))
    db.del_stock_norm = _del

    print("\nЖ. без истории; прежнего правила не было")
    d = await база(правило=None)
    r = await M.run(db, SR, apply=True, backup_dir=папка, day=D, who="Савва", history=False, say=тихо)
    eq("--no-history: нормы сняты, записей в истории нет", (r["ok"], await нормы(), await история(d), (await db.stock_norm_rule_get()).get("kind")),
       (True, {"bbay:p31": 0, "jvc:p124": 5, "jvc:zzz": 4}, [], "forecast"))
    await M.rollback(db, SR, r["backup"], who="Савва", history=False, say=тихо)
    eq("откат: нормы прежние, правила снова нет, история пуста", (await нормы(), await db.stock_norm_rule_get(), await история(d)), (НОРМЫ, {}, []))
    src = open(os.path.join(ROOT, "tools", "norm_auto.py"), encoding="utf-8").read()
    eq("инструмент пишет только нормы, правило норм и историю",
       sorted({w for w in ("set_stock_norm", "del_stock_norm", "stock_norm_rule_set", "change_log", "insert_", "update_", "delete_", ".drop(", "drop_collection") if w in src}),
       ["change_log", "del_stock_norm", "set_stock_norm", "stock_norm_rule_set"])
    eq("ботов и рассылок не касается", [w for w in ("send_message", "bot.", "Bot(", "aiogram", "telegram") if w in src], [])

    print("\nИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
