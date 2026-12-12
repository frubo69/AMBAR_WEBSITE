"""«Касса дня», пересчёт при вводе: экран против сервера.

С 1 дек 2026 числа легенды «Барракуда» и «РП наличными» — сами поля, и пока в
поле набрано, но ещё не записано, круг и «ЧП за день» считает приложение
(cdyPreview в owner/index.html) — по тем же правилам, что finance_routes.build:
Барракуде половина выручки вниз до целого, РП наличными — норма минус то, что
закрыла крипта, вверх до целого и не больше остатка, ЧП — остаток. Правила
записаны дважды, поэтому сверяются здесь с настоящей книгой: день собирается на
базе в памяти, набранное отдаётся cdyPreview (node, поля — заглушки), затем те
же числа пишутся настоящей ручкой handle_day_set — и книга после записи обязана
дать ровно то, что экран показывал до неё.

С 12 дек 2026 крипту не распределяют (владелец: кошелёк — второй карман РП,
делим только наличные): поля «РП криптой» нет, строка стоит числом — сколько
нормы дня закрыла крипта (cr_cover: крипта дня по заказам и перенос прошлых
дней); считает сервер, экран берёт число у самого дня. Крипта сверх нормы
переходит в счёт нормы следующих дней (cr_carry). До этого дня крипту вписывали
числом в «РП+ криптой» (collected_cr) и тянули по своей шкале.

Со 2 дек 2026 число ещё и тянут по шкале под ним (cdyDial*): деление — 100 AED,
последнее — ровно максимум, предложение системы — своим делением. Здесь же
сверяются сетка шкалы (cdyDialGrid / cdyDialVal / cdyDialPos) и её пределы на
настоящей книге (cdyDialRange): «Барракуду» тянут до «выручка − РП», РП — до
«выручка − Барракуда»; дотянули до упора — книга после записи даёт ЧП ровно
ноль, а соседнее поле не тронуто.

И сторож на баг 2 дек 2026: поле с числом носило data-day с датой, а по
data-day приложение находит полосы дня и вешает на них листание дней
(bindDayBars) — число уезжало за пальцем и перелистывался день. Проверяется,
что жест вешается только хозяевам дня (общий / ckl / wh / mvh), а поле шкалы
даты в data-day не носит.

    python3 tools/test_cash_day_preview.py
"""
import asyncio, json, os, random, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)

МЕС, СЕГОДНЯ = "2026-09", "2026-09-24"
ДЕНЬ, РАНЬШЕ = "2026-09-20", "2026-09-19"
ПОЛЯ = (("cdBarra", "aside"), ("cdRp", "collected"))
БЕДЫ, ПРОШЛО = [], [0]


def _функция(src, имя):
    i = src.index(f"function {имя}(")
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def _число(текст):
    """Набранное в поле → число, как его читает приложение (fbSave)."""
    t = текст.replace(" ", "").replace(" ", "").replace(",", ".")
    return None if t == "" else round(float(t), 2)


async def _готовь(крипта, крипта_раньше=None):
    from mongomock_motor import AsyncMongoMockClient
    import db, finance_routes as fr, owner_auth, rates, backdate, crypto_book
    db._db = AsyncMongoMockClient()["cdy_prev_%d" % random.randrange(10 ** 9)]
    owner_auth.install_validator(lambda s: {"id": 1, "first_name": "Тест"} if s == "1" else None)
    fr._biz_day = lambda *a, **k: СЕГОДНЯ

    async def _курс():                                   # без сети
        return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
    rates.get_rates = _курс

    async def _молча(*a, **k):
        return None
    backdate.notify = _молча

    async def _книга_крипты():
        # крипта по заказам: `крипта` — этого дня, `крипта_раньше` — дня перед ним; вся сразу в кармане РП
        по_дням = {d: float(v) for d, v in ((РАНЬШЕ, крипта_раньше), (ДЕНЬ, крипта)) if v}
        всего = sum(по_дням.values())
        return {"ready": True, "rate": 3.5, "rp": всего, "np": 0.0, "book": всего, "start_day": "2026-09-01",
                "wallet": всего, "diff": 0.0, "open_rp": 0.0, "orders": всего, "orders_days": dict(по_дням),
                "by_day": dict(по_дням), "np_by_day": {}}
    crypto_book.state = _книга_крипты
    return db, fr


async def _зови(h, body):
    from aiohttp.test_utils import make_mocked_request
    r = make_mocked_request("POST", "/x", headers={"Authorization": "tma 1"})

    async def js():
        return body
    r.json = js
    resp = await h(r)
    return resp.status, json.loads(resp.text)


async def случай(имя, выручка, норма, крипта=None, крипта_раньше=None, свои=None, набрано=None, подтверждён=False, раньше=None,
                 расход=None, упор=None, ждём=None):
    """выручка — наличные заказы дня; расход — расход водителя наличными (с ним
    выручка дня выходит нечётной: половина — вниз до целого); свои — что уже записано руками до
    правки; набрано — {поле: текст в поле} (пустая строка — стёрли); крипта — крипта
    этого дня по заказам, крипта_раньше — дня перед ним (норму того дня она закрывает
    первой, лишнее переходит этому); раньше — выручка дня перед этим;
    подтверждён — раскладка дня заморожена до правки; упор — пределы шкал до
    правки (cdyDialRange); ждём — что обязана дать книга после записи."""
    db, fr = await _готовь(крипта, крипта_раньше)
    n = [0]

    async def заказы(день, суммы):
        for s in суммы:
            n[0] += 1
            await db._db.orders.insert_one({"order_id": f"T{n[0]}", "timestamp": f"{день}T10:{n[0] % 60:02d}:00",
                                            "status": "delivered", "total": s, "tip": 0, "office_id": "jvc"})
    await заказы(ДЕНЬ, выручка)
    if раньше:
        await заказы(РАНЬШЕ, раньше)
    if расход:
        await db.add_driver_expense(ДЕНЬ, "Тест-водитель 1", {"id": "e1", "amount": расход, "kind": "fuel", "status": "approved",
                                                               "pay": "cash", "by_driver": "x"})
    if норма is not None:
        await db.fin_month_set(МЕС, {"norm": норма})
    for поле, v in (свои or {}).items():
        код, отв = await _зови(fr.handle_day_set, {"day": ДЕНЬ, "field": поле, "value": v, "as": "Тест"})
        assert код == 200, (имя, "свои", поле, код, отв)
    if подтверждён:                                      # то же, что пишет handle_day_ok, мимо замка сбора
        d = next(x for x in (await fr.build(МЕС))["days"] if x["day"] == ДЕНЬ)
        await db.fin_day_set(ДЕНЬ, {"ok": True, "ok_by": "Тест", "aside": d["aside"] or 0, "collected": d["collected"] or 0})
    до = await fr.build(МЕС)
    d0 = next(x for x in до["days"] if x["day"] == ДЕНЬ)
    assert bool(d0["ok"]) == bool(подтверждён), (имя, "подтверждён", d0["ok"])
    m = d0["manual"]
    поля, поля0 = {}, {}
    for id_, поле in ПОЛЯ:
        было = m.get(поле)
        текст = (набрано or {}).get(поле)
        как_есть = "" if было is None else str(было).replace(".", ",")
        поля[id_] = {"was": "" if было is None else str(было), "value": текст if текст is not None else как_есть}
        поля0[id_] = {"was": "" if было is None else str(было), "value": как_есть}       # до правки — для пределов шкалы
    for _id, поле in ПОЛЯ:                                # запись — в том же порядке, в каком человек уходит с полей
        if поле in (набрано or {}):
            код, отв = await _зови(fr.handle_day_set, {"day": ДЕНЬ, "field": поле, "value": _число(набрано[поле]), "as": "Тест"})
            assert код == 200, (имя, "запись", поле, код, отв)
    после = await fr.build(МЕС)
    d1 = next(x for x in после["days"] if x["day"] == ДЕНЬ)
    return {"имя": имя, "day": d0, "book": {"days": до["days"], "crypto": до["crypto"]}, "fields": поля, "fields0": поля0,
            "после": d1, "упор": упор, "ждём": ждём}


СЛУЧАИ = [
    dict(имя="Барракуде больше половины", выручка=[33019], норма=8900, набрано={"aside": "20000"}),
    dict(имя="Барракуде почти всё — РП по остатку", выручка=[33019], норма=8900, набрано={"aside": "32500"}),
    dict(имя="Барракуде больше выручки — ЧП в минус", выручка=[33019], норма=8900, набрано={"aside": "40000"}),
    dict(имя="Барракуде ноль", выручка=[33019], норма=8900, набрано={"aside": "0"}),
    dict(имя="своя сумма в РП", выручка=[33019], норма=8900, набрано={"collected": "3 000"}),
    dict(имя="оба поля, с копейками", выручка=[33019], норма=8900, набрано={"aside": "10000", "collected": "5000,25"}),
    dict(имя="стёрли свою сумму Барракуде", выручка=[33019], норма=8900, свои={"aside": 20000}, набрано={"aside": ""}),
    dict(имя="стёрли свою сумму РП", выручка=[33019], норма=8900, свои={"collected": 3000}, набрано={"collected": ""}),
    dict(имя="стёрли Барракуду при своей РП", выручка=[33019], норма=8900, свои={"aside": 20000, "collected": 3000}, набрано={"aside": ""}),
    dict(имя="без нормы", выручка=[23850], норма=None, набрано={"aside": "12000"}),
    dict(имя="нечётная выручка: стёрли Барракуду", выручка=[33019], расход=12.5, норма=8900, свои={"aside": 100}, набрано={"aside": ""}),
    dict(имя="нечётная выручка: РП по остатку", выручка=[33019], расход=12.5, норма=8900, набрано={"aside": "33000"}),
    dict(имя="нечётная выручка и крипта", выручка=[33019], расход=12.5, норма=8900, крипта=7765.73, набрано={"aside": "31900"}),
    dict(имя="крипта: Барракуде больше", выручка=[33019], норма=8900, крипта=7765.73, набрано={"aside": "32500"}),
    dict(имя="крипта: своя сумма наличными — крипта дня та же", выручка=[33019], норма=8900, крипта=7765.73, набрано={"collected": "3 000"},
         ждём={"cr_cover": 7765.73, "cr_carry": 0, "collected": 3000}),
    dict(имя="крипта: наличными ноль", выручка=[33019], норма=8900, крипта=7765.73, набрано={"collected": "0"},
         ждём={"cr_cover": 7765.73, "collected": 0}),
    dict(имя="крипта: стёрли свою сумму наличными — норма минус крипта, вверх до целого", выручка=[33019], норма=8900, крипта=7765.73,
         свои={"collected": 3000}, набрано={"collected": ""}, ждём={"cr_cover": 7765.73, "collected": 1135}),
    dict(имя="крипта больше нормы: наличными ноль, лишнее — в счёт следующих дней", выручка=[33019], норма=8900, крипта=12000,
         набрано={"aside": "20000"}, упор={"collected": 16510}, ждём={"cr_cover": 8900, "cr_carry": 3100, "collected": 0}),
    dict(имя="крипта больше нормы: стёрли свою сумму наличными — ноль", выручка=[33019], норма=8900, крипта=12000,
         свои={"collected": 500}, набрано={"collected": ""}, ждём={"cr_cover": 8900, "cr_carry": 3100, "collected": 0}),
    dict(имя="крипта больше нормы: свою сумму наличными кладут и сверх нормы", выручка=[33019], норма=8900, крипта=12000,
         набрано={"collected": "2 000"}, ждём={"cr_cover": 8900, "cr_carry": 3100, "collected": 2000}),
    dict(имя="перенос: вчера крипта закрыла норму, остаток — этому дню", выручка=[33019], норма=8900, крипта_раньше=12000,
         раньше=[18105], набрано={"aside": "20000"}, ждём={"cr_cover": 3100, "cr_carry": 0, "collected": 5800}),
    dict(имя="перенос и крипта дня вместе", выручка=[33019], норма=8900, крипта=2000.5, крипта_раньше=12000,
         набрано={"aside": "20000"}, ждём={"cr_cover": 5100.5, "cr_carry": 0, "collected": 3800}),
    dict(имя="перенос больше нормы: наличными ноль, остаток — дальше", выручка=[33019], норма=8900, крипта_раньше=20000,
         набрано={"aside": "20000"}, ждём={"cr_cover": 8900, "cr_carry": 2200, "collected": 0}),
    dict(имя="крипта без нормы: закрывать нечего", выручка=[23850], норма=None, крипта=5000, набрано={"aside": "12000"},
         ждём={"cr_cover": 0, "cr_carry": 0, "collected": 0}),
    dict(имя="подтверждённый день: правят Барракуду", выручка=[33019], норма=8900, подтверждён=True, набрано={"aside": "20000"}),
    # шкала дотянута до упора: весь остаток ушёл в поле, сосед не тронут, ЧП — ноль
    dict(имя="шкала: Барракуда до упора", выручка=[33019], норма=8900, набрано={"aside": "24 119"},
         упор={"aside": 24119, "collected": 16510}, ждём={"collected": 8900, "np_plus": 0}),
    dict(имя="шкала: Барракуда до упора при крипте", выручка=[33019], норма=8900, крипта=7765.73, набрано={"aside": "31 884"},
         упор={"aside": 31884, "collected": 16510}, ждём={"cr_cover": 7765.73, "collected": 1135, "np_plus": 0}),
    dict(имя="шкала: Барракуда до упора при своей РП", выручка=[33019], норма=8900, свои={"collected": 3000}, набрано={"aside": "30 019"},
         упор={"aside": 30019, "collected": 16510}, ждём={"collected": 3000, "np_plus": 0}),
    dict(имя="шкала: РП до упора", выручка=[33019], норма=8900, набрано={"collected": "16 510"},
         упор={"aside": 24119, "collected": 16510}, ждём={"aside": 16509, "np_plus": 0}),
    dict(имя="подтверждённый день: стёрли РП", выручка=[33019], норма=8900, подтверждён=True, набрано={"collected": ""}),
]

JS = r'''
const fs = require('fs');
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const dom = (c, f) => {
  const els = {};
  for(const id in f) els[id] = {value: f[id].value, dataset: {was: f[id].was}};
  global.document = {getElementById: id => els[id] || null};
  global.fbBook = () => c.book;
  global.fbCr = () => c.book.crypto || {};
};
const out = cases.map(c => {
  dom(c, c.fields); const p = cdyPreview(c.day);
  dom(c, c.fields0);                                   // пределы шкал — до правки
  p.range = {}; for(const f of ['aside', 'collected']) p.range[f] = cdyDialRange(c.day, f);
  return p;
});
// сетка шкалы: числа на делениях
const grid = (max, sug, more) => {
  const S = Object.assign(cdyDialGrid(max, sug), more || {}), vals = [];
  for(let k = 0; k <= S.kMax; k++){ const v = cdyDialVal(S, k); vals.push([v.v, v.sug ? 1 : 0]); }
  return {kMax: S.kMax, kSug: S.kSug, vals,
          pos: [cdyDialPos(S, sug, true), cdyDialPos(S, max, false), cdyDialPos(S, 12345, false), cdyDialPos(S, 0, false)]};
};
const grids = {a: grid(31884, 16509), b: grid(7765.73, 7765.73), c: grid(16510, 1135), d: grid(24100, 30000), e: grid(0, 0),
               f: grid(50, 20), g: grid(31884, 16509, {k0: 123, v0: 12345})};
// жест листания дня — только хозяевам дня, не строкам и полям с датой
const marked = ['общий', 'ckl', 'wh', 'mvh', '2026-11-29', '2026-12-01'].map(day => ({dataset: {day}}));
const swiped = [], painted = [];
global.dayBarPaint = el => painted.push(el.dataset.day);
global.daySwipe = el => swiped.push(el.dataset.day);
global.dayBarOff = () => 0; global.dayBarStep = () => false;
global.document = {querySelectorAll: () => marked};
bindDayBars();
console.log(JSON.stringify({out, grids, swiped, painted, flagged: marked.filter(e => e.dataset.swipe).map(e => e.dataset.day)}));
'''


def сетка(g):
    """Числа на делениях шкалы — без книги, чистая арифметика."""
    плохо = []
    def жду(что, есть, надо):
        if есть != надо:
            плохо.append(f"{что}: {есть!r}, а надо {надо!r}")
    a = g["a"]; v = a["vals"]
    жду("31 884 / 16 509: делений", a["kMax"], 319); жду("деление предложения", a["kSug"], 165)
    жду("ноль", v[0], [0, 0]); жду("первое деление", v[1], [100, 0]); жду("перед предложением", v[164], [16400, 0])
    жду("предложение", v[165], [16509, 1]); жду("после предложения", v[166], [16600, 0])
    жду("предпоследнее", v[318], [31800, 0]); жду("упор — ровно максимум", v[319], [31884, 0])
    жду("числа не убывают", all(v[i][0] <= v[i + 1][0] for i in range(len(v) - 1)), True)
    жду("шаг не больше двух сотен", max(v[i + 1][0] - v[i][0] for i in range(len(v) - 1)) <= 200, True)
    жду("место: предложение, максимум, своя сумма, ноль", a["pos"], [165, 319, 123.45, 0])
    b = g["b"]
    жду("шкала с копейками 7 765,73: делений", b["kMax"], 78); жду("с копейками: перед упором", b["vals"][77], [7700, 0])
    жду("с копейками: упор — он же предложение", b["vals"][78], [7765.73, 1])
    c = g["c"]
    жду("РП: деление предложения", c["kSug"], 11); жду("РП: предложение", c["vals"][11], [1135, 1])
    жду("РП: упор", c["vals"][166], [16510, 0]); жду("РП: перед упором", c["vals"][165], [16500, 0])
    d = g["d"]
    жду("предложение больше предела — без метки", d["kSug"], None); жду("круглый максимум", [d["kMax"], d["vals"][241]], [241, [24100, 0]])
    жду("пустая шкала", [g["e"]["kMax"], g["e"]["vals"]], [0, [[0, 1]]])
    жду("шкала короче деления", [g["f"]["kMax"], g["f"]["kSug"], g["f"]["vals"]], [1, None, [[0, 0], [50, 0]]])
    o = g["g"]["vals"]
    жду("деление, с которого начали, держит своё число", [o[122], o[123], o[124]], [[12200, 0], [12345, 0], [12400, 0]])
    if плохо:
        БЕДЫ.append(("сетка шкалы", плохо))
    print(f"  {'ok ' if not плохо else 'БЕДА'} сетка шкалы: деления, упор, метка предложения" + ("" if not плохо else "   " + "; ".join(плохо)))


def сверить(c, p):
    d = c["после"]
    n = lambda v: float(v or 0)
    пары = (("Барракуда", p["aside"], n(d["aside"])), ("РП наличными", p["collected"], n(d["collected"])),
            ("РП криптой", p["cr"], n(d["cr_cover"])), ("ЧП за день", p["np"], n(d["np_plus"])))
    плохо = [(что, экран, книга) for что, экран, книга in пары if abs(экран - книга) > 0.005]
    if not p["dirty"]:
        плохо.append(("в поле набрано, а экран считает, что нет", 0, 0))
    for поле, надо in (c.get("упор") or {}).items():          # пределы шкал до правки
        есть = p["range"][поле]["max"]
        if abs(есть - надо) > 0.005:
            плохо.append((f"упор шкалы {поле}", есть, надо))
    for поле, надо in (c.get("ждём") or {}).items():          # что дала книга после записи
        if abs(n(d[поле]) - надо) > 0.005:
            плохо.append((f"книга после записи: {поле}", n(d[поле]), надо))
    if плохо:
        БЕДЫ.append((c["имя"], плохо))
    else:
        ПРОШЛО[0] += 1
    знак = "ok " if not плохо else "БЕДА"
    print(f"  {знак} {c['имя']}: выручка {float(c['day']['base']):.10g} → Барракуда {p['aside']:.10g} · крипта {p['cr']:.10g} · РП {p['collected']:.10g} · ЧП {p['np']:.10g}"
          + ("" if not плохо else "   ≠ книга: " + "; ".join(f"{ч} {э:.10g} / {к:.10g}" for ч, э, к in плохо)))


def main():
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    # постоянные шкалы — теми же строками, что в приложении: поменяют деление — тест пойдёт с новым
    пост = "\n".join(l for l in src.split("\n") if l.startswith("const CDY_STEP = ") or l.startswith("const CDY_DIALS = "))
    assert пост.count("const ") == 2, "постоянные шкалы не найдены"
    js = пост + "\n" + "\n".join(_функция(src, f) for f in ("cdyTyped", "cdyPreview", "cdyDialGrid", "cdyDialVal", "cdyDialPos", "cdyDialRange", "bindDayBars")) + JS
    собрано = [asyncio.run(случай(**c)) for c in СЛУЧАИ]
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(собрано, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True)
    if r.returncode:
        print("node упал:", r.stderr[-800:]); return 1
    ответ = json.loads(r.stdout)
    for c, p in zip(собрано, ответ["out"]):
        сверить(c, p)
    сетка(ответ["grids"])
    # листание дней: только хозяевам дня; поле шкалы — без data-day
    хозяева = ["общий", "ckl", "wh", "mvh"]
    поле = _функция(src, "cdyNum")
    плохо = []
    if ответ["swiped"] != хозяева or ответ["painted"] != хозяева or ответ["flagged"] != хозяева:
        плохо.append(f"жест листания дня повешен на {ответ['swiped']}, перекрашены {ответ['painted']}")
    if "data-day=" in поле or "data-cday=" not in поле:
        плохо.append("поле шкалы снова носит data-day")
    if плохо:
        БЕДЫ.append(("листание дня", плохо))
    print(f"  {'ok ' if not плохо else 'БЕДА'} листание дня: только хозяевам дня, поле шкалы без data-day" + ("" if not плохо else "   " + "; ".join(плохо)))
    print(f"\nИТОГ: {'все прошли' if not БЕДЫ else 'ЕСТЬ РАСХОЖДЕНИЯ'} — {ПРОШЛО[0]} из {len(СЛУЧАИ)}")
    return 1 if БЕДЫ else 0


if __name__ == "__main__":
    sys.exit(main())
