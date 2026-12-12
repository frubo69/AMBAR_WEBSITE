"""«Распределение» («Касса дня»): предложение Барракуде — круглой суммой.

Владелец, 12 дек 2026, со снимком «Распределение · Вчера, 11 декабря» (По
приложению 25 072 · Барракуда 12 536 · РП криптой 1 900 · РП наличными 6 800 ·
ЧП за день 5 736 · РП+ всего 8 700 · «Не подтверждено»): «сделай так чтобы
распределение округляло барракуду до 500/1000 в большую стооону / допустим если
12340 - то пусть предлагает сразу 12500 / если 12549 - пусть сразу 13000».

Правило: половина выручки дня целыми дирхамами вниз (как было) — и от неё вверх
до пятисот; ровная сумма остаётся; больше самой выручки не предлагается.
Выручка берётся до копейки — тем числом, что стоит в строке дня. Оно записано
дважды — на сервере (finance_routes.bar_offer, из него берёт сборка книги
месяца) и на странице (cdyPreview в owner/index.html: что встанет в опустевшее
поле «Барракуда»), — поэтому сверяется здесь.

Исполняется настоящее: правило по таблице и против второго, отдельного счёта;
книга месяца на базе в памяти; ручки сервера через настоящее приложение aiohttp —
правка поля дня и «Собрал по факту» (POST book/day), подтверждение дня тем
запросом, что шлёт кнопка «Подтвердить» (POST book/day/ok), возврат (POST
book/day/undo); cdyPreview и шкала из owner/index.html в node.

    python3 tools/test_bar_offer_round.py
"""
import asyncio, json, os, random, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone                               # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, finance_calc as calc, owner_auth, backdate, rates   # noqa: E402
import crypto_book as cb, fin_start, tron                             # noqa: E402
import wallet_routes as wr                                            # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-12"
СТАРТ, ДО, ДЕНЬ, ЗАВТРА = "2026-12-08", "2026-12-07", "2026-12-11", "2026-12-13"
НОРМА = 8700
OK, DAY, UNDO = ("/api/owner/finance/book/day/ok", "/api/owner/finance/book/day",
                 "/api/owner/finance/book/day/undo")

FAIL, ВСЕГО = [], [0]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
async def _молча(*a, **k): return None
backdate.notify = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []          # замок сбора — не об этом тест: районы сдали
fr._cash_wait = _собрано
fr._biz_day = lambda *a, **k: СЕГОДНЯ
# Правило сервера. На коде без него (до 12 дек 2026) тест не падает, а идёт дальше:
# пункты о правиле проваливаются, а книга месяца показывает прежнюю половину.
ПРАВИЛО = getattr(fr, "bar_offer", None) or (lambda выручка: float("nan"))


def по_правилу(выручка):
    """Второй, отдельный счёт — шагами, без формулы сервера: выручка до копейки,
    половина целыми дирхамами вниз, дальше по дирхаму вверх до числа, кратного
    пятистам; больше выручки — вся выручка целыми дирхамами."""
    целых = int(round(max(0.0, float(выручка)), 2))
    x = целых // 2
    while x % 500:
        x += 1
    return float(min(x, целых))


_N = [0]
async def база(выручка, крипта=0, норма=НОРМА, расход=None, день=ДЕНЬ):
    """Чистая база с одним днём: наличные заказы на `выручка`, крипта по заказам
    на `крипта`, расход водителя наличными `расход`, норма РП+ `норма`."""
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"bar_offer_{_N[0]}"]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    if норма is not None:
        await db.fin_month_set(МЕС, {"norm": норма})
    n = [0]
    async def заказ(сумма, способ="cash", **ещё):
        n[0] += 1
        await db._db.orders.insert_one({"order_id": f"B{_N[0]}-{n[0]}", "timestamp": f"{день}T10:{n[0] % 60:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **ещё})
    for s in (выручка if isinstance(выручка, (list, tuple)) else [выручка]):
        if s:
            await заказ(s)
    if крипта:
        await заказ(крипта, "crypto", paid=True)
    if расход:
        await db.add_driver_expense(день, "Тест-водитель 1", {"id": "e1", "amount": расход, "kind": "fuel",
                                                               "status": "approved", "pay": "cash", "by_driver": "x"})


async def книга(день=ДЕНЬ):
    b = await fr.build(МЕС)
    return b, next(r for r in b["days"] if r["day"] == день)


def раскладка(d):
    """(Барракуда, РП криптой, РП наличными, ЧП за день) дня книги."""
    f = lambda v: None if v is None else round(float(v), 2)
    return (f(d.get("aside")), f(d.get("cr_in")), f(d.get("collected")), f(d.get("np_plus")))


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
const inp = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const dom = f => {
  const els = {};
  for(const id in f) els[id] = {value: f[id].value, dataset: {was: f[id].was}};
  global.document = {getElementById: id => els[id] || null};
};
const пусто = {cdBarra: {value: '', was: ''}, cdRp: {value: '', was: ''}};
// 1. что встанет в опустевшее поле «Барракуда» — для каждой выручки
dom(пусто);
const sug = inp.bases.map(b => cdyPreview({base: b, norm: 8700, cr_in: 0, manual: {}, aside: 0, collected: 0, np_plus: 0}).sugA);
// 2. дни книги: как есть; стёрли свою сумму; набрали свою
const days = inp.days.map(c => {
  dom(c.fields); const p = cdyPreview(c.day);
  dom(c.fields0 || c.fields);
  const r = cdyDialRange(c.day, 'aside');
  return {dirty: p.dirty, aside: p.aside, collected: p.collected, np: p.np, sugA: p.sugA, sugR: p.sugR,
          kSug: r.kSug, kMax: r.kMax, sug: r.sug, onTick: r.kSug === null ? null : cdyDialVal(r, r.kSug).v};
});
process.stdout.write(JSON.stringify({sug, days}));
'''


def страница(данные, src=None):
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    пост = "\n".join(l for l in src.split("\n") if l.startswith("const CDY_STEP = ") or l.startswith("const CDY_DIALS = "))
    assert пост.count("const ") == 2, "постоянные шкалы не найдены"
    js = пост + "\n" + "\n".join(_функция(src, f) for f in ("cdyTyped", "cdyPreview", "cdyDialGrid", "cdyDialVal",
                                                           "cdyDialPos", "cdyDialRange")) + JS
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(данные, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("node упал: " + r.stderr[-800:])
    return json.loads(r.stdout)


ТАБЛИЦА = (
    # выручка дня → предложение Барракуде
    (24680, 12500.0),      # половина 12 340 — пример владельца
    (25098, 13000.0),      # половина 12 549 — пример владельца
    (25072, 13000.0),      # его снимок: стояло 12 536
    (25000, 12500.0),      # ровная половина остаётся
    (26000, 13000.0),
    (25001, 12500.0),      # нечётная выручка: половина 12 500 целыми — уже ровная
    (25002, 13000.0),      # половина 12 501 — на дирхам больше ровной
    (24999, 12500.0),      # половина 12 499
    (16850, 8500.0),       # 9 декабря: стояло 8 425
    (33019, 17000.0),      # половина 16 509
    (1000, 500.0), (1001, 500.0), (1002, 1000.0), (999, 500.0),
    (500, 500.0),          # половина 250 → 500: вся выручка
    (499, 499.0),          # половина 249 → 500 больше выручки: не больше её
    (300, 300.0), (300.5, 300.0), (3, 3.0), (2, 2.0),
    (1, 0.0), (0.5, 0.0), (0, 0.0), (-700, 0.0), (None, 0.0),
    (25001.5, 12500.0),    # «Собрал по факту» с копейками: половина 12 500,75 — целыми 12 500
    (25002.5, 13000.0),
    (25001.994, 12500.0),  # до копейки это 25 001,99
    (25001.999, 13000.0),  # до копейки это 25 002 — так оно и стоит в строке дня
    (999.5, 500.0), (499.5, 499.0),
    (100000, 50000.0), (1234567, 617500.0),
)


async def сервер():
    print("── А. Правило: половина целыми вниз, от неё вверх до пятисот, не больше выручки ──")
    eq("шаг округления — пятьсот", getattr(fr, "BAR_STEP", None), 500)
    eq("по таблице", [ПРАВИЛО(b) for b, _ in ТАБЛИЦА], [ж for _, ж in ТАБЛИЦА])
    eq("таблица сходится со вторым счётом", [по_правилу(b or 0) for b, _ in ТАБЛИЦА], [ж for _, ж in ТАБЛИЦА])
    random.seed(20261212)
    много = list(range(0, 3001)) + [random.randrange(0, 90000) for _ in range(4000)] \
        + [random.randrange(0, 90000) + random.choice((.25, .5, .75, .99)) for _ in range(500)] \
        + [random.randrange(0, 90000) + random.choice((.004, .005, .006, .994, .995, .996, .999999, 1e-9))
           for _ in range(500)] \
        + [k * 1000 + d for k in range(0, 60) for d in (-.006, -.004, 0, .004, .006, 1, 1.994, 1.996, 2)]
    eq("восемь с половиной тысяч выручек против второго счёта — расхождений",
       sum(1 for b in много if ПРАВИЛО(b) != по_правилу(b)), 0)
    коп = lambda b: round(max(0.0, b), 2)                 # выручка до копейки — как в строке дня
    eq("предложение всегда кратно пятистам или равно всей выручке — нарушений",
       sum(1 for b in много if ПРАВИЛО(b) % 500 and ПРАВИЛО(b) != float(int(коп(b)))), 0)
    eq("не меньше половины и не больше выручки — нарушений",
       sum(1 for b in много if not (int(коп(b)) // 2 <= ПРАВИЛО(b) <= коп(b))), 0)
    eq("от половины вверх меньше пятисот — нарушений",
       sum(1 for b in много if not (ПРАВИЛО(b) - int(коп(b)) // 2 < 500)), 0)

    print("── Б. Книга месяца: снимок владельца и его примеры ──")
    await база(25072, крипта=1900)
    b, d = await книга()
    eq("снимок: Барракуда 13 000 (стояло 12 536), РП криптой 1 900, РП наличными 6 800, ЧП за день 5 272 (стояло 5 736)",
       раскладка(d), (13000.0, 1900.0, 6800.0, 5272.0))
    eq("снимок: выручка та же, РП+ всего — норма, день ждёт подтверждения, предложение — программы",
       (d["base"], d["cr_in"] + d["collected"], bool(d["pending"]), bool(d["ok"]), d["aside_src"], d["collected_src"]),
       (25072, 8700.0, True, False, "half", "norm"))
    eq("снимок: Барракуда + РП наличными + ЧП = выручка", d["aside"] + d["collected"] + d["np_plus"], 25072)
    eq("снимок: пока день не подтверждён, в сейфе ничего", tuple(b["safe"][k] for k in ("b", "rp", "np")), (0, 0, 0))
    await база(24680)
    eq("половина 12 340 — предлагает 12 500", раскладка((await книга())[1]), (12500.0, 0.0, 8700.0, 3480.0))
    await база(25098)
    eq("половина 12 549 — предлагает 13 000", раскладка((await книга())[1]), (13000.0, 0.0, 8700.0, 3398.0))
    await база(25000)
    eq("ровные 12 500 остаются", раскладка((await книга())[1]), (12500.0, 0.0, 8700.0, 3800.0))
    await база(25002)
    eq("12 501 — уже 13 000", раскладка((await книга())[1]), (13000.0, 0.0, 8700.0, 3302.0))
    await база(25001)
    eq("нечётная выручка 25 001: половина целыми 12 500 — ровная", раскладка((await книга())[1]), (12500.0, 0.0, 8700.0, 3801.0))
    await база([20000, 13019], расход=12.5)
    b, d = await книга()
    eq("расход водителя из наличных — выручка 33 007: половина 16 503 → 17 000", (d["base"], раскладка(d)),
       (33007, (17000.0, 0.0, 8700.0, 7307.0)))

    print("── В. Мало выручки: округление идёт за счёт РП, потом — вся выручка ──")
    await база(16850)
    eq("16 850 при норме 8 700: Барракуде 8 500, в РП — остаток 8 350, ЧП ноль", раскладка((await книга())[1]),
       (8500.0, 0.0, 8350.0, 0.0))
    await база(16850, крипта=6920)
    eq("9 декабря (16 850 и 6 920 криптой): Барракуде 8 500, наличными 1 780, ЧП 6 570", раскладка((await книга())[1]),
       (8500.0, 6920.0, 1780.0, 6570.0))
    await база(1002)
    eq("1 002: Барракуде 1 000, в РП 2", раскладка((await книга())[1]), (1000.0, 0.0, 2.0, 0.0))
    await база(500)
    eq("500: Барракуде все 500", раскладка((await книга())[1]), (500.0, 0.0, 0.0, 0.0))
    await база(300)
    eq("300: Барракуде 300, а не 500", раскладка((await книга())[1]), (300.0, 0.0, 0.0, 0.0))
    await база(25072, норма=None)
    eq("без нормы: Барракуде 13 000, остальное ЧП", раскладка((await книга())[1]), (13000.0, 0.0, 0.0, 12072.0))
    await база(0, крипта=1900)
    b, d = await книга()
    eq("наличной выручки нет: предложения нет, день не ждёт", (d["aside"], d["aside_src"], bool(d["pending"])), (0, "", False))

    print("── Г. Свои числа главнее, «Собрал по факту», будущее и до начала учёта ──")
    await база(25072, крипта=1900)
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        async def post(p, body):
            r = await cl.post(p, json=body, headers=H); return r.status, await r.json()
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "aside", "value": 12536, "as": "Тест"})
        b, d = await книга()
        eq("свою сумму Барракуде программа не округляет", (st, раскладка(d), d["aside_src"]),
           (200, (12536.0, 1900.0, 6800.0, 5736.0), "manual"))
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "aside", "value": None, "as": "Тест"})
        b, d = await книга()
        eq("стёрли свою сумму — снова предложение 13 000", (st, раскладка(d), d["aside_src"]),
           (200, (13000.0, 1900.0, 6800.0, 5272.0), "half"))
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "collected", "value": 7000, "as": "Тест"})
        eq("своя сумма в РП — Барракуда по-прежнему 13 000", (st, раскладка((await книга())[1])),
           (200, (13000.0, 1900.0, 7000.0, 5072.0)))
        await post(DAY, {"day": ДЕНЬ, "field": "collected", "value": None, "as": "Тест"})
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "handed_fact", "value": 20300, "as": "Тест"})
        b, d = await книга()
        eq("«Собрал по факту» 20 300: половина 10 150 → 10 500", (st, d["base"], раскладка(d)),
           (200, 20300, (10500.0, 1900.0, 6800.0, 3000.0)))
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "handed_fact", "value": 25001.5, "as": "Тест"})
        b, d = await книга()
        eq("«Собрал по факту» 25 001,5: половина 12 500,75 — целыми 12 500, остаётся", (st, d["base"], раскладка(d)),
           (200, 25001.5, (12500.0, 1900.0, 6800.0, 5701.5)))
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "handed_fact", "value": 25002.5, "as": "Тест"})
        b, d = await книга()
        eq("«Собрал по факту» 25 002,5: половина 12 501 → 13 000", (st, d["base"], раскладка(d)),
           (200, 25002.5, (13000.0, 1900.0, 6800.0, 5202.5)))
        await post(DAY, {"day": ДЕНЬ, "field": "handed_fact", "value": None, "as": "Тест"})

        print("── Д. Подтверждение тем запросом, что шлёт кнопка «Подтвердить», и возврат ──")
        b, d = await книга()
        st, отв = await post(OK, {"day": ДЕНЬ, "aside": d["aside"], "collected": d["collected"], "as": "Тест"})
        b, d = await книга()
        eq("подтвердили как предложено: день подтверждён, раскладка та же", (st, bool(d["ok"]), bool(d["pending"]), раскладка(d)),
           (200, True, False, (13000.0, 1900.0, 6800.0, 5272.0)))
        eq("в сейфе: Барракуда 13 000, РП наличными 6 800, ЧП 5 272", tuple(b["safe"][k] for k in ("b", "rp", "np")),
           (13000, 6800, 5272))
        ev = await db._db.dist_events.find_one({"day": ДЕНЬ, "kind": "ok"})
        eq("в журнале распределения — 13 000 Барракуде, 6 800 в РП+, ЧП 5 272, крипта дня 1 900",
           tuple((ev or {}).get(k) for k in ("aside", "collected", "np_plus", "cr_in")), (13000, 6800, 5272, 1900))
        st, _ = await post(DAY, {"day": ДЕНЬ, "field": "aside", "value": 12536, "as": "Тест"})
        b, d = await книга()
        eq("подтверждённому дню вписали 12 536 — стоит 12 536", (st, bool(d["ok"]), раскладка(d)),
           (200, True, (12536.0, 1900.0, 6800.0, 5736.0)))
        st, _ = await post(UNDO, {"day": ДЕНЬ, "as": "Тест"})
        b, d = await книга()
        eq("вернули к распределению: числа дня — черновик владельца, не округляются",
           (st, bool(d["ok"]), bool(d["pending"]), раскладка(d), d["aside_src"]),
           (200, False, True, (12536.0, 1900.0, 6800.0, 5736.0), "manual"))

    await база(25072)
    await db.fin_day_set(ДЕНЬ, {"ok": True, "ok_by": "Тест", "aside": 12536, "collected": 8700})
    b, d = await книга()
    eq("день, подтверждённый раньше с 12 536, не меняется", (bool(d["ok"]), раскладка(d), b["safe"]["b"]),
       (True, (12536.0, 0.0, 8700.0, 3836.0), 12536))
    await база(25072, день=ЗАВТРА)
    b, d = await книга(ЗАВТРА)
    eq("день впереди: предложения нет", (d["aside"], d["aside_src"], bool(d["pending"])), (0, "", False))
    await база(25072, день=ДО)
    b, d = await книга(ДО)
    eq("день до начала учёта: предложения нет", (bool(d["before"]), d["aside"], bool(d["pending"])), (True, 0, False))
    return много


async def дни_страницы():
    """Дни настоящей книги — странице: как есть; своя сумма, которую стёрли; своя, которую набрали."""
    out = []
    async def день(выручка, крипта=0, свои=None, набрано=None, факт=None, **ещё):
        await база(выручка, крипта=крипта, **ещё)
        if факт is not None:
            await db.fin_day_set(ДЕНЬ, {"handed_fact": факт})
        for поле, v in (свои or {}).items():
            await db.fin_day_set(ДЕНЬ, {поле: v})
        _, d = await книга()
        поля = {}
        for id_, поле in (("cdBarra", "aside"), ("cdRp", "collected")):
            было = d["manual"].get(поле)
            как_есть = "" if было is None else str(было).replace(".", ",")
            текст = (набрано or {}).get(поле)
            поля[id_] = {"was": "" if было is None else str(было), "value": как_есть if текст is None else текст}
        # что предложит сервер тому же дню без своих сумм
        for поле in (свои or {}):
            await db._db.fin_days.update_one({"_id": ДЕНЬ}, {"$unset": {поле: ""}})
        _, чисто = await книга()
        out.append({"day": d, "fields": поля, "сервер": раскладка(чисто)})
    await день(25072, крипта=1900)                                        # 0: снимок владельца, ничего не набрано
    await день(25072, крипта=1900, свои={"aside": 12536}, набрано={"aside": ""})   # 1: стёрли свою сумму
    await день(25072, крипта=1900, набрано={"aside": "12536"})            # 2: набрали прежнее число
    await день(16850, свои={"aside": 8425}, набрано={"aside": ""})        # 3: мало выручки — РП по остатку
    await день(300, свои={"aside": 100}, набрано={"aside": ""})           # 4: вся выручка
    await день([20000, 13019], расход=12.5, свои={"aside": 100}, набрано={"aside": ""})   # 5: нечётная выручка
    await день(25072, крипта=1900, набрано={"aside": "13000"})            # 6: набрали ровно предложение
    await день(25072, крипта=1900, факт=25001.5, свои={"aside": 100}, набрано={"aside": ""})   # 7: копейки — остаётся 12 500
    await день(25072, крипта=1900, факт=25002.5, свои={"aside": 100}, набрано={"aside": ""})   # 8: копейки — уже 13 000
    for д in (ЗАВТРА, ДО):                                                # 9: день впереди; 10: день до начала учёта
        await база(25072, день=д)
        _, d = await книга(д)
        out.append({"day": d, "fields": {"cdBarra": {"was": "", "value": ""}, "cdRp": {"was": "", "value": ""}},
                    "сервер": раскладка(d)})
    return out


def экран(много, дни, src=None):
    print("── Е. Страница: что встанет в поле «Барракуда» ──")
    # странице — то число, что уходит ей в строке дня (finance_calc: base=_i(base)), серверу — как есть
    строкой = lambda b: calc._i(calc._n(b))
    r = страница({"bases": [строкой(b) for b, _ in ТАБЛИЦА if b is not None] + [строкой(b) for b in много], "days": дни}, src)
    таб = [ж for b, ж in ТАБЛИЦА if b is not None]
    eq("по таблице — то же, что у сервера", r["sug"][:len(таб)], таб)
    eq("восемь с половиной тысяч выручек: страница против сервера — расхождений",
       sum(1 for b, s in zip(много, r["sug"][len(таб):]) if float(s) != ПРАВИЛО(b)), 0)
    d = r["days"]
    eq("снимок владельца, ничего не набрано: Барракуда 13 000, РП наличными 6 800, ЧП 5 272",
       (d[0]["dirty"], d[0]["aside"], d[0]["collected"], d[0]["np"]), (False, 13000, 6800, 5272))
    eq("стёрли свою сумму — на экране сразу то, что даст сервер",
       (d[1]["dirty"], (float(d[1]["aside"]), 1900.0, float(d[1]["collected"]), float(d[1]["np"]))), (True, дни[1]["сервер"]))
    eq("стёрли свою сумму — 13 000 / 6 800 / 5 272", (d[1]["aside"], d[1]["collected"], d[1]["np"]), (13000, 6800, 5272))
    eq("набрали 12 536 — стоит 12 536, ЧП 5 736", (d[2]["dirty"], d[2]["aside"], d[2]["collected"], d[2]["np"]),
       (True, 12536, 6800, 5736))
    eq("мало выручки: стёрли — 8 500 / 8 350 / 0, как у сервера",
       ((float(d[3]["aside"]), 0.0, float(d[3]["collected"]), float(d[3]["np"])), (d[3]["aside"], d[3]["collected"])),
       (дни[3]["сервер"], (8500, 8350)))
    eq("выручка 300: стёрли — 300, как у сервера", (float(d[4]["aside"]), d[4]["aside"]), (дни[4]["сервер"][0], 300))
    eq("нечётная выручка 33 007: стёрли — 17 000, как у сервера", (float(d[5]["aside"]), d[5]["aside"]), (дни[5]["сервер"][0], 17000))
    eq("«Собрал по факту» 25 001,5: стёрли — 12 500 / 6 800 / 5 701,5, как у сервера",
       ((float(d[7]["aside"]), 1900.0, float(d[7]["collected"]), float(d[7]["np"])), d[7]["aside"]), (дни[7]["сервер"], 12500))
    eq("«Собрал по факту» 25 002,5: стёрли — 13 000 / 6 800 / 5 202,5, как у сервера",
       ((float(d[8]["aside"]), 1900.0, float(d[8]["collected"]), float(d[8]["np"])), d[8]["aside"]), (дни[8]["сервер"], 13000))
    eq("набрали ровно предложение — раскладка та же", (d[6]["aside"], d[6]["collected"], d[6]["np"]), (13000, 6800, 5272))
    eq("день впереди и день до начала учёта (выручка в строке есть): в пустое поле «Барракуда» страница ничего не ставит — как сервер",
       [(дни[i]["day"]["base"], bool(дни[i]["day"].get("future")), bool(дни[i]["day"].get("before")), d[i]["sugA"], d[i]["aside"],
         дни[i]["day"]["aside"]) for i in (9, 10)], [(25072, True, False, 0, 0, 0), (25072, False, True, 0, 0, 0)])
    eq("шкала «Барракуды»: предложение 13 000 стоит на своём делении — 130-м, и на нём ровно 13 000",
       (d[0]["sug"], d[0]["kSug"], d[0]["onTick"]), (13000, 130, 13000))
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    eq("в коде страницы предложение Барракуде считается в одном месте", src.count("Math.floor(base / 2)"), 1)
    eq("прежнего правила «половина вниз» в коде страницы нет",
       src.count("const sugA = live && base > 0 ? Math.floor(base / 2) : 0;"), 0)


async def main():
    много = await сервер()
    дни = await дни_страницы()
    экран(много, дни)
    print(f"\nпунктов: {ВСЕГО[0]}; провалов: {len(FAIL)}")
    for f in FAIL:
        print("  —", f)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
