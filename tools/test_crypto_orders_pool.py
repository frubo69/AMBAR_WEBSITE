"""Крипта в распределении — по заказам, остаток переходит на следующий день.

Владелец, 11 дек 2026: «пусть сейчас считает крипту не по загруженным отчётам,
сделаем гораздо проще: вот сколько по заказам поступило, где у нас же пишет
крипта 11350, вот пусть это и распределяет ровным счётом. Если 9-го поступило
11350, распределил 8к — у меня осталось 3350, на след. день капнуло ещё 7, я
распределил 8к — осталось на 11 число… и т. д.»

До этого свободную крипту книга брала из отчёта держателя кошелька (а без
отчёта — из переводов сети) и целиком отдавала первому ждущему дню: 8 декабря
получало всё, 9-му и 10-му не доставалось ничего, и поля крипты у них не было.

Здесь — настоящие ручки книги на базе в памяти (книга месяца, подтверждение
дня, правка поля, возврат к распределению, вывод крипты в наличные) и
настоящие функции «Кассы дня» из owner/index.html в node. Числа первого и
второго дня — из примера владельца, норма дня 8 000 («8к»):

  • крипта дня в книге крипты — то же число, что «Крипта» дня в книге
    финансов: заказ криптой целиком, крипто-часть комбинированного, отметка
    crypto_paid; «эмуляция», «без оплаты», «в долг» и заказы до начала учёта —
    не в счёт;
  • ждущему дню — остаток прошлых дней плюс его крипта; в РП+ из них до нормы,
    остальное переходит дальше: 11 350 → 8 000, осталось 3 350; + 7 000 →
    8 000, осталось 2 350; дальше 2 350 целиком и наличными до нормы;
  • переводы сети и отчёт держателя этих чисел не меняют — по ним только
    «на кошельке»;
  • больше остатка дня не положить; крипту следующего дня днём раньше не взять;
  • дни подтверждают в любом порядке: взятое позже уменьшает то, что можно
    взять раньше, и ни один день в минус не уходит;
  • своя сумма (черновик), её снятие, возврат дня к распределению;
  • вывод крипты в наличные берёт из свободной того дня, остальное — со счёта РП;
  • экран: пустое поле крипты показывает предложение книги, шкала — до всего
    остатка дня.

    python3 tools/test_crypto_orders_pool.py
    AMBAR_PAGE=путь/к/прежней/owner/index.html — та же проверка на другой странице
"""
import asyncio, json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, owner_auth, backdate, rates          # noqa: E402
import crypto_book as cb, fin_start, wallet_ledger, tron              # noqa: E402
import wallet_routes as wr                                            # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-11"
Д7, Д8, Д9, Д10, Д11 = (f"2026-12-{n:02d}" for n in (7, 8, 9, 10, 11))
НОРМА = 8000
OK, DAY, UNDO, ENTRY = ("/api/owner/finance/book/day/ok", "/api/owner/finance/book/day",
                        "/api/owner/finance/book/day/undo", "/api/owner/finance/book/entry")

FAIL, ВСЕГО = [], [0]
def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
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
fr._biz_day = lambda *a, **k: СЕГОДНЯ
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест: районы сдали
fr._cash_wait = _собрано


async def приход(с_дня):
    """Крипта по заказам по дням — как её считает книга крипты (на прежнем коде такой функции нет)."""
    f = getattr(cb, "orders_by_day", None)
    return await f(с_дня) if f else None


def utc(день, час=12):
    return datetime.strptime(день, "%Y-%m-%d").replace(hour=час, tzinfo=timezone.utc)


def _функция(src, имя):
    i = src.index(f"function {имя}(")
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


JS = r'''
const fs = require('fs');
const days = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const dom = f => {
  const els = {};
  for(const id of ['cdBarra', 'cdCrypto', 'cdRp']) els[id] = {value: (f && f[id]) != null ? f[id] : '', dataset: {was: ''}};
  global.document = {getElementById: id => els[id] || null};
};
// книга месяца странице здесь не дана: всё о крипте дня она обязана брать у самого дня
global.fbBook = () => null; global.fbCr = () => ({});
console.log(JSON.stringify(days.map(d => {
  dom(null); const p = cdyPreview(d), r = cdyDialRange(d, 'collected_cr');
  dom({cdCrypto: String(d.cr_max).replace('.', ',')}); const q = cdyPreview(d);    // дотянули шкалу до упора
  return {day: d.day, sugC: p.sugC, cr: p.cr, max: r.max, kSug: r.kSug, kMax: r.kMax,
          upCr: q.cr, upRp: q.collected, upNp: q.np};
})));
'''


def экран(дни):
    """cdyPreview и cdyDialRange настоящей страницы по дням настоящей книги."""
    src = open(СТРАНИЦА, encoding="utf-8").read()
    пост = "\n".join(l for l in src.split("\n") if l.startswith("const CDY_STEP = ") or l.startswith("const CDY_DIALS = "))
    js = пост + "\n" + "\n".join(_функция(src, f) for f in ("cdyTyped", "cdyPreview", "cdyDialGrid", "cdyDialVal",
                                                           "cdyDialPos", "cdyDialRange")) + JS
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(дни, open(os.path.join(tmp, "d.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "d.json")], capture_output=True, text=True)
    if r.returncode:
        print("node упал:", r.stderr[-600:])
        return {}
    return {x["day"]: x for x in json.loads(r.stdout)}


JS_ВЫВОД = r'''
const [crypto, asks] = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
global.fbCr = () => crypto;
global.walAed = v => String(Math.round(v * 100) / 100); global.fmtUsdt = global.walAed;
console.log(JSON.stringify(asks.map(([day, amount]) => fbCrHintHtml(day, amount, 0).replace(/<[^>]+>/g, ' '))));
'''


def подсказка(crypto, спросить):
    """Подсказка вывода крипты в наличные настоящей страницы: откуда возьмётся сумма."""
    src = open(СТРАНИЦА, encoding="utf-8").read()
    части = []
    for f in ("fbCrFree", "fbCrHintHtml"):
        try:
            части.append(_функция(src, f))
        except ValueError:                        # на прежней странице fbCrFree нет
            pass
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write("\n".join(части) + JS_ВЫВОД)
        json.dump([crypto, спросить], open(os.path.join(tmp, "d.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "d.json")], capture_output=True, text=True)
    if r.returncode:
        print("node упал:", r.stderr[-600:])
        return [""] * len(спросить)
    return json.loads(r.stdout)


async def main():
    db._db = AsyncMongoMockClient()["ambar_crypto_orders_pool"]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Д8, "тест")
    await db.fin_month_set(МЕС, {"norm": НОРМА})

    n = [0]
    async def заказ(день, сумма, способ="cash", **ещё):
        n[0] += 1
        await db._db.orders.insert_one({"order_id": f"T{n[0]}", "timestamp": f"{день}T10:{n[0] % 60:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **ещё})
    # до начала учёта — крипта была, в счёт не идёт
    await заказ(Д7, 6000); await заказ(Д7, 5000, "crypto", paid=True)
    # первый день примера: 7 450 целиком + 3 900 частью комбинированного = 11 350
    await заказ(Д8, 20000)
    await заказ(Д8, 7450, "crypto", paid=True)
    await заказ(Д8, 9350, "cash", pay_parts={"cash": 5450, "crypto": 3900, "transfer": 0})
    await заказ(Д8, 999, "crypto", paid=True, crypto_emu=True)           # «эмуляция» — не деньги
    await заказ(Д8, 777, "free", crypto_paid=True)                        # «без оплаты»
    await заказ(Д8, 555, "debt", crypto_paid=True)                        # в долг
    await заказ(Д8, 1200, "transfer", paid=True)                          # перевод — не крипта
    # второй день: 4 430 целиком (способ с заглавной) + 2 570 частью = 7 000
    await заказ(Д9, 18000)
    await заказ(Д9, 4430, "Crypto", paid=True)
    await заказ(Д9, 5300, "cash", pay_parts={"cash": 2730, "crypto": 2570})
    # третий день — без крипты; сегодня — 400 по отметке crypto_paid
    await заказ(Д10, 16000)
    await заказ(Д11, 3000)
    await заказ(Д11, 400, "online", crypto_paid=True)

    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def post(p, b):
            r = await cl.post(p, json=b, headers=H); return r.status, await r.json()
        async def книга():
            b = await fr.build(МЕС)
            return b, {r["day"]: r for r in b["days"]}
        def крипта(d):
            return tuple(round(float(d.get(k) or 0), 2) for k in ("crypto", "cr_max", "cr_sug", "collected_cr", "cr_left"))

        print("── Крипта дня — по заказам ─────────────────────────────────────")
        b, дни = await книга()
        s = await cb.state()
        eq("«Крипта» дня в книге финансов: 8, 9, 10, 11 декабря", [дни[d]["crypto"] for d in (Д8, Д9, Д10, Д11)], [11350, 7000, 0, 400])
        eq("книга крипты считает приход теми же числами", await приход(Д8), {Д8: 11350.0, Д9: 7000.0, Д11: 400.0})
        eq("день до начала учёта в приход не идёт", (дни[Д7]["crypto"], дни[Д7].get("before"), Д7 in (s.get("pool") or {})), (5000, True, False))
        eq("пришло по заказам с начала учёта, свободная — столько же", (s.get("orders"), s["free"], s["free_fact"]), (18750.0, 18750.0, 18750.0))
        eq("книга месяца: свободная крипта", (b["crypto"]["free"], b["crypto"]["rp"]), (18750.0, 0.0))

        print("── Пример владельца: 11 350 → 8к → 3 350; + 7 000 → 8к → 2 350 ──")
        # (крипта дня, можно положить, предложение, в РП+ криптой, остаток на завтра)
        eq("8 декабря", крипта(дни[Д8]), (11350.0, 11350.0, 8000.0, 8000.0, 3350.0))
        eq("9 декабря", крипта(дни[Д9]), (7000.0, 10350.0, 8000.0, 8000.0, 2350.0))
        eq("10 декабря: остаток 2 350 целиком", крипта(дни[Д10]), (0.0, 2350.0, 2350.0, 2350.0, 0.0))
        eq("сегодня: только своя крипта", крипта(дни[Д11]), (400.0, 400.0, 400.0, 400.0, 0.0))
        eq("предложение — не правка", [дни[d]["cr_src"] for d in (Д8, Д9, Д10, Д11)], ["free"] * 4)
        eq("наличными в РП+ — чего не хватило до нормы после крипты",
           [дни[d]["collected"] for d in (Д8, Д9, Д10, Д11)], [0, 0, НОРМА - 2350, 1500])
        eq("все четыре дня ждут распределения", [bool(дни[d]["pending"]) for d in (Д8, Д9, Д10, Д11)], [True] * 4)

        print("── Сеть и отчёт держателя этих чисел не меняют ─────────────────")
        await db._db.crypto_moves.insert_one({"_id": "x:in", "txid": "x", "dir": "in", "usdt": 20000.0, "aed": 70000.0,
                                              "rate": 3.5, "ts": int(utc(Д9).timestamp() * 1000), "wallet": "w"})
        ОТЧЁТ = {"aed": 1234.5, "ts": int(utc(Д8, 3).timestamp() * 1000), "day": "2026-12-07"}
        async def _rb(for_book=False): return dict(ОТЧЁТ)
        было_rb, wallet_ledger.report_balance = wallet_ledger.report_balance, _rb
        s = await cb.state()
        _, дни2 = await книга()
        eq("на кошельке — по отчёту с приходом по сети после него", (s["src"], s["wallet"]), ("report", 71234.5))
        eq("свободная — та же, по заказам", (s["free"], s["free_fact"]), (18750.0, 18750.0))
        eq("раскладка дней та же", [крипта(дни2[d]) for d in (Д8, Д9, Д10, Д11)], [крипта(дни[d]) for d in (Д8, Д9, Д10, Д11)])
        wallet_ledger.report_balance = было_rb
        await db._db.crypto_moves.delete_many({})

        print("── Экран «Касса дня»: предложение и шкала — по дню ─────────────")
        э = экран([дни[d] for d in (Д8, Д9, Д10, Д11)])
        eq("пустое поле крипты показывает предложение книги", [э.get(d, {}).get("sugC") for d in (Д8, Д9, Д10, Д11)], [8000, 8000, 2350, 400])
        eq("шкала крипты — до всего остатка дня", [э.get(d, {}).get("max") for d in (Д8, Д9, Д10, Д11)], [11350, 10350, 2350, 400])
        eq("8 декабря: предложение на своём делении, упор дальше", (э.get(Д8, {}).get("kSug"), э.get(Д8, {}).get("kMax")), (80, 114))
        eq("8 декабря, шкала до упора: криптой 11 350, наличными ноль", (э.get(Д8, {}).get("upCr"), э.get(Д8, {}).get("upRp")), (11350, 0))

        print("── Вывод в наличные задним числом: свободная — того дня ─────────")
        eq("книга: свободной записью дня — 11 350 / 18 350 / 18 350 / 18 750, всего 18 750",
           ((b["crypto"].get("free_days") or {}), b["crypto"]["free"]), ({Д8: 11350.0, Д9: 18350.0, Д10: 18350.0, Д11: 18750.0}, 18750.0))
        т8, т11 = подсказка(b["crypto"], [[Д8, 15000], [Д11, 15000]])
        eq("подсказка 8 декабря: 15 000 не вывести, можно до 11 350", ("можно вывести до 11350" in т8, "из свободной" in т8), (True, False))
        eq("подсказка сегодня: 15 000 целиком из свободной", "из свободной  15000" in т11 or "из свободной 15000" in т11, True)
        st, r = await post(ENTRY, {"day": Д8, "book": "in", "amount": 15000, "src": "crypto", "comment": "вывод задним числом", "as": "Старший"})
        eq("сервер 8 декабря отвечает тем же: свободной 11 350, на счёте РП ноль", (st, r.get("error"), r.get("free"), r.get("rp")), (409, "no_crypto", 11350.0, 0.0))

        print("── Больше остатка дня не положить ───────────────────────────────")
        st, r = await post(OK, {"day": Д8, "aside": 12725, "collected": 0, "collected_cr": 11351, "as": "Старший"})
        eq("8 декабря криптой 11 351 — отказ: свободной 11 350", (st, r.get("error"), r.get("free"), r.get("max")), (409, "no_free", 11350.0, 11350.0))
        st, r = await post(DAY, {"day": Д8, "field": "collected_cr", "value": 18350, "as": "Старший"})
        eq("крипту 9 декабря в 8-е не взять", (st, r.get("error"), r.get("free")), (409, "no_free", 11350.0))
        st, r = await post(OK, {"day": Д8, "aside": 12725, "collected": 0, "collected_cr": 8000, "as": "Старший"})
        eq("8 декабря подтверждено: криптой 8 000", (st, r.get("ok")), (200, True))
        s = await cb.state(); _, дни = await книга()
        eq("в РП криптой 8 000, свободной 10 750", (s["rp"], s["free"], s["alloc"]), (8000.0, 10750.0, 8000.0))
        eq("8 декабря: в дне 8 000, доложить можно до 11 350, остаток 3 350", крипта(дни[Д8]), (11350.0, 11350.0, 0.0, 8000.0, 3350.0))
        eq("9 декабря — как было", крипта(дни[Д9]), (7000.0, 10350.0, 8000.0, 8000.0, 2350.0))
        st, r = await post(DAY, {"day": Д8, "field": "collected_cr", "value": 11351, "as": "Старший"})
        eq("подтверждённому 8-му больше 11 350 не вписать", (st, r.get("error"), r.get("free"), r.get("max")), (409, "no_free", 3350.0, 11350.0))

        print("── Своя сумма у ждущего дня ────────────────────────────────────")
        st, r = await post(DAY, {"day": Д9, "field": "collected_cr", "value": 9000, "as": "Старший"})
        _, дни = await книга()
        eq("9 декабря: своя сумма 9 000, предложение прежнее, на завтра 1 350", (st, дни[Д9]["cr_src"], крипта(дни[Д9])),
           (200, "manual", (7000.0, 10350.0, 8000.0, 9000.0, 1350.0)))
        eq("10 декабря достаётся 1 350, наличными остальное", (крипта(дни[Д10]), дни[Д10]["collected"]),
           ((0.0, 1350.0, 1350.0, 1350.0, 0.0), НОРМА - 1350))
        st, r = await post(DAY, {"day": Д9, "field": "collected_cr", "value": 10351, "as": "Старший"})
        eq("9 декабря больше 10 350 — отказ", (st, r.get("error"), r.get("free")), (409, "no_free", 10350.0))
        st, r = await post(DAY, {"day": Д9, "field": "collected_cr", "value": "", "as": "Старший"})
        _, дни = await книга()
        eq("сняли свою сумму — снова предложение", (st, дни[Д9]["cr_src"], крипта(дни[Д9])), (200, "free", (7000.0, 10350.0, 8000.0, 8000.0, 2350.0)))

        print("── Дни подтверждают в любом порядке ─────────────────────────────")
        st, r = await post(OK, {"day": Д10, "aside": 8000, "collected": 6000, "collected_cr": 2000, "as": "Старший"})
        eq("10 декабря подтверждено раньше 9-го: криптой 2 000", (st, r.get("ok")), (200, True))
        _, дни = await книга()
        eq("9 декабря: можно 8 350 — 2 000 уже взяты днём позже", крипта(дни[Д9]), (7000.0, 8350.0, 8000.0, 8000.0, 2350.0))
        st, r = await post(OK, {"day": Д9, "aside": 9000, "collected": 0, "collected_cr": 8351, "as": "Старший"})
        eq("9 декабря криптой 8 351 — отказ: свободной 8 350", (st, r.get("error"), r.get("free")), (409, "no_free", 8350.0))
        st, r = await post(OK, {"day": Д9, "aside": 9000, "collected": 0, "collected_cr": 8000, "as": "Старший"})
        eq("9 декабря подтверждено: криптой 8 000", (st, r.get("ok")), (200, True))
        s = await cb.state(); _, дни = await книга()
        eq("в РП криптой 18 000, свободной 750", (s["rp"], s["free"]), (18000.0, 750.0))
        eq("остаток по дням: 3 350 → 2 350 → 350 → сегодня 750 в РП+", [дни[d].get("cr_left") for d in (Д8, Д9, Д10, Д11)], [3350.0, 2350.0, 350.0, 0.0])
        eq("сегодня: остаток 350 и свои 400", крипта(дни[Д11]), (400.0, 750.0, 750.0, 750.0, 0.0))
        eq("ни один день не в минусе", min(cb.rp_min_from(s.get("pool") or {"нет": -1.0}, d) for d in (Д8, Д9, Д10, Д11)) >= 0, True)

        print("── Вернуть день к распределению ────────────────────────────────")
        st, r = await post(UNDO, {"day": Д10, "as": "Старший"})
        s = await cb.state(); _, дни = await книга()
        eq("10 декабря возвращено: крипта снова свободна", (st, bool(дни[Д10]["ok"]), s["rp"], s["free"]), (200, False, 16000.0, 2750.0))
        eq("его 2 000 остались своей суммой, можно до 2 350", (дни[Д10]["cr_src"], крипта(дни[Д10])), ("manual", (0.0, 2350.0, 2350.0, 2000.0, 350.0)))

        print("── Вывод крипты в наличные ─────────────────────────────────────")
        st, r = await post(ENTRY, {"day": Д11, "book": "in", "amount": 500, "src": "crypto", "comment": "вывод", "as": "Старший"})
        eq("сегодня 500: всё из свободной", (st, r.get("cr_free"), r.get("cr_rp")), (200, 500.0, 0.0))
        s = await cb.state()
        eq("свободной 2 250", (s["free"], s["rp"]), (2250.0, 16000.0))
        st, r = await post(ENTRY, {"day": Д8, "book": "in", "amount": 4000, "src": "crypto", "comment": "вывод задним числом", "as": "Старший"})
        eq("8 декабря 4 000: из свободной 2 250 (больше не взять — её забрали дни после), с РП 1 750",
           (st, r.get("cr_free"), r.get("cr_rp")), (200, 2250.0, 1750.0))
        s = await cb.state(); _, дни = await книга()
        eq("свободной ноль, в РП криптой 14 250", (s["free"], s["rp"]), (0.0, 14250.0))
        eq("ни один день не в минусе", min(cb.rp_min_from(s.get("pool") or {"нет": -1.0}, d) for d in (Д8, Д9, Д10, Д11)) >= 0, True)
        eq("ждущим дням класть нечего: своя сумма 10-го поджата до нуля, сегодня наличными до остатка выручки",
           ([крипта(дни[d])[1:4] for d in (Д10, Д11)], дни[Д10]["cr_src"], дни[Д11]["collected"]),
           ([(0.0, 0.0, 0.0), (0.0, 0.0, 0.0)], "manual", 1500))
        st, r = await post(ENTRY, {"day": Д11, "book": "in", "amount": 14251, "src": "crypto", "comment": "вывод", "as": "Старший"})
        eq("больше, чем есть, не вывести", (st, r.get("error"), r.get("free"), r.get("rp")), (409, "no_crypto", 0.0, 14250.0))

        print("── Новый заказ криптой — сразу к распределению ─────────────────")
        await заказ(Д10, 3000, "crypto", paid=True)
        s = await cb.state(); _, дни = await книга()
        # на конец 10-го свободной 3 100 (100 осталось с 8–9-го), но сегодняшний вывод 500 при своих 400 берёт из них 100:
        # положить 10-го можно 3 000, а не 3 100
        eq("10 декабря: «Крипта» 3 000, можно 3 000, своя сумма 2 000 снова проходит, на конец дня 1 100", (s["free"], крипта(дни[Д10])),
           (3000.0, (3000.0, 3000.0, 3000.0, 2000.0, 1100.0)))
        eq("сегодня: 1 100 + свои 400 − вывод 500 = 1 000", крипта(дни[Д11]), (400.0, 1000.0, 1000.0, 1000.0, 0.0))

    await цепочки()
    await поломки()
    print(f"\nИТОГ: {'все прошли' if not FAIL else 'провалено: ' + '; '.join(FAIL)} — {ВСЕГО[0] - len(FAIL)} из {ВСЕГО[0]}")
    return 1 if FAIL else 0


def _можно(по_дням, день):
    """Сколько можно взять днём `день`, чтобы остаток не ушёл в минус ни в этот
    день, ни в один после него, — своим счётом, не функцией книги."""
    бег, мин = 0.0, None
    for k in sorted(set(по_дням) | {день}):
        бег += по_дням.get(k, 0.0)
        if k >= день:
            мин = бег if мин is None else min(мин, бег)
    return max(0.0, round(мин, 2))


async def цепочки(шагов=150, зерно=20261211, тихо=False):
    """Случайные цепочки настоящих ручек: подтверждение дня с криптой, правка
    поля, возврат к распределению, вывод в наличные с комиссией, расход РП−
    криптой, удаление записи. После каждого шага: сервер согласился или отказал
    ровно так, как выходит по своему счёту теста; свободная и счёт РП не уходят
    в минус ни в один день; свободная = пришло по заказам − положено в РП+ −
    выведено из свободной − взято на комиссию; предложение ждущему дню — не
    больше остатка дня."""
    import random
    rnd = random.Random(зерно)
    if not тихо:
        print("── Случайные цепочки: ни один дирхам не потерян, ни один день не в минусе ──")
    db._db = AsyncMongoMockClient()["ambar_crypto_orders_pool_fuzz"]
    await db.setting_set(cb.KEY, {"start_ts": int(utc("2026-11-01").timestamp() * 1000), "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(Д8, "тест")
    await db.fin_month_set(МЕС, {"norm": НОРМА})
    ДНИ = [Д8, Д9, Д10, Д11]
    for i, d in enumerate(ДНИ):
        await db._db.orders.insert_one({"order_id": f"F{i}", "timestamp": f"{d}T10:00:00", "status": "delivered", "total": 30000,
                                        "tip": 0, "office_id": "jvc", "payment_method": "cash"})
        for j, сумма in enumerate(rnd.choice([[], [2500], [9000, 3100], [12000], [700, 650, 4000]])):
            await db._db.orders.insert_one({"order_id": f"F{i}c{j}", "timestamp": f"{d}T11:{j:02d}:00", "status": "delivered",
                                            "total": сумма, "tip": 0, "office_id": "jvc", "payment_method": "crypto", "paid": True})
    курс, EPS = cb.rate(), 0.005
    app = web.Application(); fr.setup(app)
    не_так, отказов, записи, было_шагов = [], 0, [], {"ok": 0, "set": 0, "undo": 0, "wd": 0, "spend": 0, "del": 0}
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def зови(метод, p, b):
            r = await cl.request(метод, p, json=b, headers=H); return r.status, await r.json()
        for шаг in range(шагов):
            s = await cb.state()
            дни_книги = {r["day"]: r for r in (await fr.build(МЕС, light=True))["days"]}
            d = rnd.choice(ДНИ); ряд = дни_книги[d]
            было = float(ряд["collected_cr"] or 0) if ряд["ok"] else 0.0
            свободно, в_рп = _можно(s.get("pool") or {}, d), _можно(s["by_day"], d)
            оп = rnd.choice(["ok", "ok", "set", "set", "undo", "wd", "wd", "spend", "del"])
            было_шагов[оп] += 1
            сумма = lambda верх: rnd.choice([0, 1, 250, верх, верх + 1, round(rnd.uniform(0, верх * 1.4 + 500), 2), round(верх / 2, 2)])
            if оп in ("ok", "set"):
                x = сумма(было + свободно)
                ждём = 200 if (x - было <= свободно + EPS and было - x <= в_рп + EPS) else 409
                if оп == "ok":
                    код, отв = await зови("POST", OK, {"day": d, "aside": 15000, "collected": 0, "collected_cr": x, "as": "Старший"})
                else:
                    код, отв = await зови("POST", DAY, {"day": d, "field": "collected_cr", "value": x, "as": "Старший"})
                что = f"{оп} {d} криптой {x} (в дне {было}, свободно {свободно}, в РП {в_рп})"
            elif оп == "undo":
                ждём = 409 if not ряд["ok"] else (200 if было <= в_рп + EPS else 409)
                код, отв = await зови("POST", UNDO, {"day": d, "as": "Старший"})
                что = f"вернуть {d} (в дне {было}, в РП {в_рп})"
            elif оп == "wd":
                y, usdt = max(1, сумма(свободно + в_рп)), rnd.choice([0, 0, 1, 2.5])
                наша = round(round(usdt * курс, 2) * cb.FEE_OURS, 2)
                ждём = 200 if round(y + наша, 2) <= свободно + в_рп + EPS else 409
                код, отв = await зови("POST", ENTRY, {"day": d, "book": "in", "amount": y, "src": "crypto", "fee_usdt": usdt,
                                                    "comment": "вывод", "as": "Старший"})
                if код == 200:
                    записи.append(отв["id"])
                что = f"вывод {d} {y} + комиссия {наша} (свободно {свободно}, в РП {в_рп})"
            elif оп == "spend":
                z = max(1, сумма(в_рп))
                ждём = 200 if z <= в_рп + EPS else 409
                код, отв = await зови("POST", ENTRY, {"day": d, "book": "rp", "amount": z, "pay": "crypto", "comment": "расход", "as": "Старший"})
                if код == 200:
                    записи.append(отв["id"])
                что = f"расход криптой {d} {z} (в РП {в_рп})"
            else:
                if not записи:
                    continue
                код, отв = await зови("DELETE", ENTRY, {"id": записи.pop(rnd.randrange(len(записи))), "as": "Старший"})
                ждём = 200
                что = "удалить запись"
            отказов += код == 409
            if код != ждём:
                не_так.append(f"шаг {шаг}: {что} → {код} {отв.get('error')}, а по счёту теста {ждём}")
            s = await cb.state()
            for имя, по_дням in (("свободная", s.get("pool") or {}), ("счёт РП", s["by_day"])):
                бег = 0.0
                for k in sorted(по_дням):
                    бег = round(бег + по_дням[k], 2)
                    if бег < -EPS:
                        не_так.append(f"шаг {шаг}: {что} → {имя} на конец {k} = {бег}")
            if abs(s["free"] - ((s.get("orders") or 0) - s["alloc"] - s["wd_free"] - s["fee_in"])) > 0.011:
                не_так.append(f"шаг {шаг}: {что} → свободная {s['free']} ≠ {s.get('orders')} − {s['alloc']} − {s['wd_free']} − {s['fee_in']}")
            for r in (await fr.build(МЕС, light=True))["days"]:
                if r["day"] in ДНИ and (float(r["collected_cr"] or 0) > float(r.get("cr_max") or 0) + EPS or float(r.get("cr_left") or 0) < -EPS):
                    не_так.append(f"шаг {шаг}: {что} → {r['day']}: криптой {r['collected_cr']} при пределе {r.get('cr_max')}, остаток {r.get('cr_left')}")
    if тихо:
        return len(не_так)
    for x in не_так[:6]:
        print("       …", x)
    eq(f"{шагов} шагов: сервер и счёт теста согласны, свободная и счёт РП не в минусе, дирхамы сходятся", len(не_так), 0)
    eq("в цепочке были и согласия, и отказы, и каждое действие", (отказов > 10, отказов < шагов - 10, all(v > 0 for v in было_шагов.values())), (True, True, True))


def _подмена(mod, имя, a, b):
    """Функция модуля с одной испорченной строкой; возвращает прежнюю."""
    import inspect
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a)
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


async def поломки():
    """Цепочки обязаны ловить испорченное правило — иначе их «всё сошлось» ничего не стоит."""
    print("── Цепочки ловят испорченное правило ──────────────────────────")
    if not hasattr(cb, "free_at"):
        eq("правила «крипта по заказам» в коде есть", False, True)
        return
    for имя, mod, функция, a, b in (
        ("в РП+ кладут больше, чем свободно этим днём", fr, "_cr_alloc_check",
         "if delta > free + crypto_book.EPS:", "if False:"),
        ("день берёт крипту дней после него", cb, "free_at",
         "return max(0.0, rp_min_from(пул, day))", "return max(0.0, sum(пул.values()))"),
        ("положенное в РП+ остаётся в свободной", cb, "_free_days",
         'put(str(d.get("_id") or d.get("day")), -v)', "pass"),
        ("вывод в наличные берёт всё с крипта-счёта РП, минуя свободную", fr, "_cr_withdraw_split",
         'free = crypto_book.free_at(st["pool"], day)', "free = 0.0"),
    ):
        было = _подмена(mod, функция, a, b)
        try:
            пойман = False
            for зерно in range(7001, 7009):
                if await цепочки(60, зерно, тихо=True):
                    пойман = True
                    break
        finally:
            setattr(mod, функция, было)
        eq(f"пойман: {имя}", пойман, True)
    eq("после возврата правил цепочка снова чистая", await цепочки(60, 7001, тихо=True), 0)


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
