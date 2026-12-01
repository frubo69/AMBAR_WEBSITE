"""«Касса дня», пересчёт при вводе: экран против сервера.

С 1 дек 2026 числа легенды «Барракуда», «РП криптой», «РП наличными» — сами
поля, и пока в поле набрано, но ещё не записано, круг и «ЧП за день» считает
приложение (cdyPreview в owner/index.html) — по тем же правилам, что
finance_routes.build: Барракуде половина выручки вниз до целого, крипта — вся
свободная, РП наличными — норма минус крипта вверх до целого и не больше
остатка, ЧП — остаток. Правила записаны дважды, поэтому сверяются здесь с
настоящей книгой: день собирается на базе в памяти, набранное отдаётся
cdyPreview (node, поля — заглушки), затем те же числа пишутся настоящей ручкой
handle_day_set — и книга после записи обязана дать ровно то, что экран
показывал до неё.

    python3 tools/test_cash_day_preview.py
"""
import asyncio, json, os, random, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)

МЕС, СЕГОДНЯ = "2026-09", "2026-09-24"
ДЕНЬ, РАНЬШЕ = "2026-09-20", "2026-09-18"
ПОЛЯ = (("cdBarra", "aside"), ("cdCrypto", "collected_cr"), ("cdRp", "collected"))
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


async def _готовь(крипта):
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

    async def _книга_крипты():                           # кошелёк прочитан, свободной — сколько задано
        return {"ready": крипта is not None, "rate": 3.5, "rp": 0.0, "book": float(крипта or 0), "start_day": "2026-09-01",
                "free": float(крипта or 0), "free_fact": float(крипта or 0), "wallet": float(крипта or 0), "open_rp": 0.0,
                "by_day": {}}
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


async def случай(имя, выручка, норма, крипта=None, свои=None, набрано=None, подтверждён=False, раньше=None, расход=None):
    """выручка — наличные заказы дня; расход — расход водителя наличными (с ним
    выручка дня выходит нечётной: половина — вниз до целого); свои — что уже записано руками до
    правки; набрано — {поле: текст в поле} (пустая строка — стёрли); раньше —
    выручка ждущего дня раньше этого (он первым забирает свободную крипту);
    подтверждён — раскладка дня заморожена до правки."""
    db, fr = await _готовь(крипта)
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
        await db.fin_day_set(ДЕНЬ, {"ok": True, "ok_by": "Тест", "aside": d["aside"] or 0, "collected": d["collected"] or 0,
                                    "collected_cr": d["collected_cr"] or 0})
    до = await fr.build(МЕС)
    d0 = next(x for x in до["days"] if x["day"] == ДЕНЬ)
    assert bool(d0["ok"]) == bool(подтверждён), (имя, "подтверждён", d0["ok"])
    m = d0["manual"]
    поля = {}
    for id_, поле in ПОЛЯ:
        было = m.get(поле)
        текст = (набрано or {}).get(поле)
        поля[id_] = {"was": "" if было is None else str(было),
                     "value": текст if текст is not None else ("" if было is None else str(было).replace(".", ","))}
    for _id, поле in ПОЛЯ:                                # запись — в том же порядке, в каком человек уходит с полей
        if поле in (набрано or {}):
            код, отв = await _зови(fr.handle_day_set, {"day": ДЕНЬ, "field": поле, "value": _число(набрано[поле]), "as": "Тест"})
            assert код == 200, (имя, "запись", поле, код, отв)
    после = await fr.build(МЕС)
    d1 = next(x for x in после["days"] if x["day"] == ДЕНЬ)
    return {"имя": имя, "day": d0, "book": {"days": до["days"], "crypto": до["crypto"]}, "fields": поля, "после": d1}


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
    dict(имя="крипта: своя сумма криптой", выручка=[33019], норма=8900, крипта=7765.73, набрано={"collected_cr": "5000,5"}),
    dict(имя="крипта: криптой ноль", выручка=[33019], норма=8900, крипта=7765.73, набрано={"collected_cr": "0"}),
    dict(имя="крипта: стёрли свою сумму криптой", выручка=[33019], норма=8900, крипта=7765.73, свои={"collected_cr": 3000}, набрано={"collected_cr": ""}),
    dict(имя="крипта больше нормы", выручка=[33019], норма=8900, крипта=12000, набрано={"aside": "20000"}),
    dict(имя="крипта: её забрал ждущий день раньше", выручка=[33019], норма=8900, крипта=7765.73, раньше=[18105],
         свои={"collected_cr": 0}, набрано={"collected_cr": ""}),
    dict(имя="подтверждённый день: правят Барракуду", выручка=[33019], норма=8900, подтверждён=True, набрано={"aside": "20000"}),
    dict(имя="подтверждённый день: стёрли РП", выручка=[33019], норма=8900, подтверждён=True, набрано={"collected": ""}),
]

JS = r'''
const fs = require('fs');
const cases = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const out = cases.map(c => {
  const els = {};
  for(const id in c.fields) els[id] = {value: c.fields[id].value, dataset: {was: c.fields[id].was}};
  global.document = {getElementById: id => els[id] || null};
  global.fbBook = () => c.book;
  global.fbCr = () => c.book.crypto || {};
  return cdyPreview(c.day);
});
console.log(JSON.stringify(out));
'''


def сверить(c, p):
    d = c["после"]
    n = lambda v: float(v or 0)
    пары = (("Барракуда", p["aside"], n(d["aside"])), ("РП наличными", p["collected"], n(d["collected"])),
            ("РП криптой", p["cr"], n(d["collected_cr"])), ("ЧП за день", p["np"], n(d["np_plus"])))
    плохо = [(что, экран, книга) for что, экран, книга in пары if abs(экран - книга) > 0.005]
    if not p["dirty"]:
        плохо.append(("в поле набрано, а экран считает, что нет", 0, 0))
    if плохо:
        БЕДЫ.append((c["имя"], плохо))
    else:
        ПРОШЛО[0] += 1
    знак = "ok " if not плохо else "БЕДА"
    print(f"  {знак} {c['имя']}: выручка {float(c['day']['base']):.10g} → Барракуда {p['aside']:.10g} · крипта {p['cr']:.10g} · РП {p['collected']:.10g} · ЧП {p['np']:.10g}"
          + ("" if not плохо else "   ≠ книга: " + "; ".join(f"{ч} {э:.10g} / {к:.10g}" for ч, э, к in плохо)))


def main():
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    js = "\n".join(_функция(src, f) for f in ("cdyTyped", "cdyPreview")) + JS
    собрано = [asyncio.run(случай(**c)) for c in СЛУЧАИ]
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump(собрано, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True)
    if r.returncode:
        print("node упал:", r.stderr[-800:]); return 1
    for c, p in zip(собрано, json.loads(r.stdout)):
        сверить(c, p)
    print(f"\nИТОГ: {'все прошли' if not БЕДЫ else 'ЕСТЬ РАСХОЖДЕНИЯ'} — {ПРОШЛО[0]} из {len(СЛУЧАИ)}")
    return 1 if БЕДЫ else 0


if __name__ == "__main__":
    sys.exit(main())
