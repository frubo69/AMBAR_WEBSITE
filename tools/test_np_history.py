"""STAR → «Финансы» → «ЧП»: общая история счёта — распределения дней рядом с записями.

Владелец, 15 дек 2026, со снимком «ЧП · Декабрь 2026» в 23:57 по Дубаю («Доступно
сейчас 14 069 AED», «Перевести», «Забрать», карточка «Операции — Операций в этом
месяце нет»): «в чп сделай лбщую историю чтобы еще и распределения были видны все
а то не понятно … когда сколько добавляли».

Было: карточка «Операции» показывала только «Забрали» и переводы. Из чего сложилось
«Доступно сейчас» — доля ЧП каждого подтверждённого дня, оплата Барракуде сверх её
стопки, остаток на начало — со страницы было не видно.

Стало: карточка «История» — всё, что меняет счёт ЧП за месяц, новые сверху:
  • «Распределение» каждого подтверждённого дня: сколько из выручки дня легло в ЧП
    (ноль тоже строка: день распределён, в ЧП ничего);
  • «Выдали…» и переводы — как были, с крестиком отмены (до 27 дек 2026 — «Забрали…»);
  • «Барракуде из ЧП» — что из оплаты Барракуде взято из ЧП;
  • «На начало учёта» / «На начало месяца» — с чем начали; записи до начала учёта
    стоят под этой строкой серыми и в счёт не идут.
Строки наличных в сумме дают «Доступно сейчас», строки «криптой» — «Крипта на
кошельке»; счёт в заголовке — число строк на экране.

Исполняется настоящее: ручки сервера через приложение aiohttp на базе в памяти («Учёт
с», остаток на начало, подтверждение и возврат дня, поле дня, оплата Барракуде, запись
и отмена записи книги, книга месяца GET) и функции страницы fbNpRows / fbNpList /
fbNpHtml из owner/index.html в node — на ответах этих ручек. Ожидаемое записано вторым,
отдельным счётом: руками, по тому, что тест сам внёс.

    python3 tools/test_np_history.py
    AMBAR_PAGE=путь/к/другой/owner/index.html — та же проверка на другой странице
"""
import asyncio, json, os, re, subprocess, sys, tempfile, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
# Время оплаты Барракуде сервер отдаёт через часы машины (_utc_iso от времени базы без пояса) — тест
# идёт по часам UTC, как сервер, чтобы порядок строк одного дня не зависел от пояса машины.
os.environ["TZ"] = "UTC"; time.tzset()
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, finance_routes as fr, owner_auth, backdate, rates          # noqa: E402
import crypto_book as cb, fin_start, tron                             # noqa: E402
import wallet_routes as wr                                            # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
МЕС, СЕГОДНЯ = "2026-12", "2026-12-14"
Д6, Д7, Д8, Д9, Д10, Д11, Д12, Д13, Д14, Д15 = (f"2026-12-{n:02d}" for n in range(6, 16))
НОРМА = 8700
КТО = "Тест Старший"
BOOK, ENTRY, OK, UNDO, DAY, PAY, START, MONTH = (
    "/api/owner/finance/book", "/api/owner/finance/book/entry", "/api/owner/finance/book/day/ok",
    "/api/owner/finance/book/day/undo", "/api/owner/finance/book/day", "/api/owner/finance/book/day/pay",
    "/api/owner/finance/book/start", "/api/owner/finance/book/month")

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

def раздел(заголовок):
    if not ТИХО[0]:
        print(заголовок)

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


def n2(v):
    return round(float(v or 0), 2)

def копия(x):
    return json.loads(json.dumps(x, default=str))

def записей(n):
    """«N записей» — своим счётом, не функцией страницы."""
    if n == 0:
        return ""
    слово = "запись" if n % 10 == 1 and n % 100 != 11 else \
        "записи" if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else "записей"
    return f"{n} {слово}"

def час_дубая(at):
    """Время записи, как его должна показать страница: по Дубаю."""
    s = str(at or "").replace(" ", "T")[:19]
    return (datetime.strptime(s, "%Y-%m-%dT%H:%M:%S") + timedelta(hours=4)).strftime("%H:%M")


async def база(имя, крипта_10):
    """Чистая база: норма 8 700; наличная выручка 6–14 декабря, 10-го ещё и крипта по заказам.
    «Учёт с» и остаток на начало ставит сам сценарий — ручками."""
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    db._db = AsyncMongoMockClient()[имя]
    fin_start._cache.update(day=None, at=0.0, loaded=False)
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 11, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await db.fin_month_set(МЕС, {"norm": НОРМА})
    заказы = ((Д6, 9000, "cash"), (Д7, 12000, "cash"), (Д8, 22000, "cash"), (Д9, 17400, "cash"),
              (Д10, 25072, "cash"), (Д10, крипта_10, "crypto"), (Д11, 24680, "cash"), (Д12, 21000, "cash"),
              (Д13, 19000, "cash"), (Д14, 5000, "cash"))
    for i, (день, сумма, способ) in enumerate(заказы):
        await db._db.orders.insert_one({"order_id": f"{имя}-{i}", "timestamp": f"{день}T10:{i:02d}:00",
                                        "status": "delivered", "total": сумма, "tip": 0, "office_id": "jvc",
                                        "payment_method": способ, **({"paid": True} if способ == "crypto" else {})})


class Сервер:
    """Настоящее приложение aiohttp с ручками финансов."""
    def __init__(self, cl):
        self.cl, self.H = cl, {"Authorization": "tma 1"}

    async def зови(self, метод, путь, тело=None, **q):
        r = await self.cl.request(метод, путь, json=тело, params=q or None, headers=self.H)
        await asyncio.sleep(0.004)                       # у каждой записи — своя миллисекунда
        return r.status, await r.json()

    async def post(self, путь, **тело):
        return await self.зови("POST", путь, {**тело, "as": КТО})

    async def книга(self, мес=МЕС):
        st, b = await self.зови("GET", BOOK, month=мес)
        assert st == 200, (st, b)
        return копия(b)

    async def подтвердить(self, день, барракуде, в_рп):
        st, r = await self.post(OK, day=день, aside=барракуде, collected=в_рп)
        return st, (r.get("ok") or r.get("error"))

    async def запись(self, **тело):
        st, r = await self.post(ENTRY, **тело)
        return st, r.get("id") or r.get("error")


async def сценарий():
    """Что отдал сервер на каждом шаге: книги месяца — на них исполняется страница."""
    Ф = {"books": {}, "now": МЕС, "шаги": {}, "id": {}}
    К, Ш, ID = Ф["books"], Ф["шаги"], Ф["id"]

    # ── Снимок владельца: учёт с 8 декабря, дни распределены, записей по ЧП нет ──
    await база("ambar_np_hist_snap", 1900)
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        С = Сервер(cl)
        Ш["снимок: учёт с 8 декабря"] = (await С.post(START, day=Д8))[0]
        Ш["снимок: на начало 417"] = (await С.post(MONTH, month=МЕС, field="np_open", value=417))[0]
        for день, б, рп in ((Д8, 11000, 8700), (Д9, 8700, 8700), (Д10, 13000, 6800), (Д11, 12500, 8700),
                            (Д12, 10500, 8700), (Д13, 9500, 8700)):
            Ш[f"снимок: подтверждён {день}"] = await С.подтвердить(день, б, рп)
        К["снимок"] = await С.книга()
        Ш["снимок: перевод"], ID["снимок: перевод"] = await С.запись(day=Д14, book="mv", amount=1000, **{"from": "np", "to": "rp"})
        К["снимок+перевод"] = await С.книга()

    # ── Главный сценарий ──
    await база("ambar_np_hist_main", 7000)
    app = web.Application(); fr.setup(app)
    async with TestClient(TestServer(app)) as cl:
        С = Сервер(cl)
        # учёт ещё не начат: записи 6 и 7 декабря ложатся в счёт. Записаны они были, когда в ЧП было 700, а начало
        # потом поправили: сверх того, что лежит, ручки с 27 дек 2026 не пишут
        Ш["до учёта: в ЧП 700"] = (await С.post(MONTH, month=МЕС, field="np_open", value=700))[0]
        Ш["до учёта: забрали"], ID["до: забрали"] = await С.запись(day=Д7, book="np", amount=300, who="Тест Первый", comment="старое")
        Ш["до учёта: перевод"], ID["до: перевод"] = await С.запись(day=Д6, book="mv", amount=400, **{"from": "np", "to": "rp"})
        Ш["до учёта: на начало пусто"] = (await С.post(MONTH, month=МЕС, field="np_open", value=None))[0]
        К["учёта нет"] = await С.книга()
        Ш["учёт с 8 декабря"] = (await С.post(START, day=Д8))[0]
        Ш["на начало 1 500"] = (await С.post(MONTH, month=МЕС, field="np_open", value=1500))[0]
        К["старт"] = await С.книга()
        for день, б, рп in ((Д8, 11000, 8700), (Д9, 8700, 8700), (Д10, 13000, 1700), (Д11, 12500, 8700), (Д13, 9500, 8700)):
            Ш[f"подтверждён {день}"] = await С.подтвердить(день, б, рп)
        К["дни"] = await С.книга()
        Ш["забрали 11-го"], ID["забрали"] = await С.запись(day=Д11, book="np", amount=1000, who="Тест Первый", comment="на дом <b>")
        Ш["в РП 13-го"], ID["в РП"] = await С.запись(day=Д13, book="mv", amount=2000, comment="в фонд", **{"from": "np", "to": "rp"})
        Ш["из РП 12-го"], ID["из РП"] = await С.запись(day=Д12, book="mv", amount=500, **{"from": "rp", "to": "np"})
        Ш["из Барракуды 13-го"], ID["из Б"] = await С.запись(day=Д13, book="mv", amount=700, **{"from": "b", "to": "np"})
        Ш["криптой из РП 13-го"], ID["криптой"] = await С.запись(day=Д13, book="mv", amount=3000, pay="crypto", **{"from": "rp", "to": "np"})
        st, r = await С.post(PAY, day=Д13, pay=55500, src="np")
        Ш["оплата Барракуде 13-го"] = (st, r.get("from_b"), r.get("from_np"), r.get("from_rp"))
        Ш["забрали криптой 14-го"], ID["забрали криптой"] = await С.запись(day=Д14, book="np", amount=1200, who="Тест Второй", pay="crypto")
        К["всё"] = await С.книга()
        # день 12 декабря подтверждён — в стопке Барракуды хватает на всю оплату 13-го, из ЧП ничего
        Ш["подтверждён 12-го"] = await С.подтвердить(Д12, 10500, 8700)
        К["12-е подтверждено"] = await С.книга()
        st, r = await С.post(UNDO, day=Д12)
        Ш["12-е возвращено"] = (st, r.get("ok") or r.get("error"))
        К["12-е возвращено"] = await С.книга()
        # 9 декабря подтвердить заново, отдав Барракуде и в РП больше выручки дня, нельзя (27 дек 2026);
        # дни, разложенные так раньше, в книге есть — страница показывает их как есть
        Ш["9-е заново, в минус"] = await С.подтвердить(Д9, 9000, 8700)
        await db.fin_day_set(Д9, {"aside": 9000, "collected": 8700})
        К["9-е в минус"] = await С.книга()
        Ш["9-е как было"] = await С.подтвердить(Д9, 8700, 8700)
        st, r = await С.зови("DELETE", ENTRY, {"id": ID["забрали"], "as": КТО})
        Ш["запись «забрали» отменена"] = (st, r.get("ok") or r.get("error"))
        К["без «забрали»"] = await С.книга()
        # следующий день: выручки ещё нет, а Барракуде вписано руками
        fr._biz_day = lambda *a, **k: Д15
        st, r = await С.post(DAY, day=Д15, field="aside", value=200)
        Ш["15-го вписано Барракуде"] = (st, r.get("ok") or r.get("error"))
        К["15-е руками"] = await С.книга()
        st, r = await С.post(DAY, day=Д15, field="aside", value=None)
        Ш["15-го стёрто"] = (st, r.get("ok") or r.get("error"))
        # январь и ноябрь
        fr._biz_day = lambda *a, **k: "2027-01-03"
        К["декабрь из января"] = await С.книга()
        К["январь"] = await С.книга("2027-01")
        К["ноябрь"] = await С.книга("2026-11")
    return Ф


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
const FB = {delBusy: ''};
const LUC = inp.luc;
function fbMonthNow(){ return inp.now; }
const sp = s => String(s === undefined || s === null ? '' : s).replace(/[\u00A0\u202F]/g, ' ');
const strip = h => sp(String(h || '').replace(/<svg[\s\S]*?<\/svg>/g, '').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const ROW = '<div class="ap-row">';
function parse(html){
  return html.split(ROW).slice(1).map(part => {
    const val = part.match(/<span class="ap-value([^"]*)">([\s\S]*?)<small class="ap-unit">([^<]*)<\/small><\/span>/) || [];
    const btn = part.match(/<button type="button" class="ap-iconbutton" data-id="([^"]*)" onclick="([^"]*)" aria-label="([^"]*)"( disabled)?>/);
    return {name: sp((part.match(/<p class="ap-name">([\s\S]*?)<\/p>/) || [])[1]), sub: sp((part.match(/<p class="ap-sub">([\s\S]*?)<\/p>/) || [])[1]),
            cls: (val[1] || '').trim(), amt: sp(val[2]).trim(), unit: val[3] || '',
            btn: btn ? {id: btn[1], act: btn[2], aria: btn[3], dis: !!btn[4]} : null,
            gap: /<span class="ap-rowgap" aria-hidden="true"><\/span>/.test(part), svg: (part.match(/<svg/g) || []).length};
  });
}
const out = {};
for(const key of Object.keys(inp.books)){
  const b = inp.books[key];
  try{
    const rows = fbNpRows(b), lh = fbNpList(b), html = fbNpHtml(b);
    const head = html.match(/<h2 class="ap-heading">([^<]*)<small id="fbNpCnt">([^<]*)<\/small><\/h2>/) || [];
    const empty = lh.match(/^<div class="ap-empty">(<svg[\s\S]*?<\/svg>)<p>([^<]*)<\/p><\/div>$/);
    out[key] = {
      rows: rows.map(r => ({k: r.k || '', day: r.day, t: r.t, v: r.v, cr: !!r.cr, off: !!r.off, id: r.id || ''})),
      list: parse(lh), n: lh.split(ROW).length - 1,
      empty: empty ? empty[2] : '',
      head: [sp(head[1]).trim(), sp(head[2]).trim()],
      inCard: html.includes('<div id="fbList-npm">' + lh + '</div></section>'),
      hero: strip((html.match(/<p class="ap-hero[^"]*" id="fbNpHero">([\s\S]*?)<\/p>/) || [])[1]),
      crRow: /id="fbNpCr" hidden/.test(html) ? null : strip((html.match(/id="fbNpCr">([\s\S]*?)<\/div>/) || [])[1]),
      btns: [...((html.match(/<div class="ap-buttons ap-np-acts">([\s\S]*?)<\/div>/) || [])[1] || '').matchAll(/<button type="button" class="([^"]*)" onclick="([^"]*)"><svg class="lucide lucide-([a-z-]+)"[^>]*>([\s\S]*?)<\/svg>([^<]*)<\/button>/g)]
        .map(m => [m[5], m[3], m[2], m[1], !!m[4]]),
      emoji: /[\u{1F300}-\u{1FAFF}\u2600-\u27BF]/u.test(lh + html),
    };
  }catch(e){ out[key] = {err: String(e && e.stack || e).slice(0, 400)}; }
}
process.stdout.write(JSON.stringify(out));
'''

ФУНКЦИИ = ("escS", "luc", "pluralize", "fbFmt", "fbFmtN", "fbDayT", "fbAtT", "_hmDubai", "fbMonthT", "apAmt", "apMonth",
           "fbNpHtml", "fbNpRows", "fbNpList")


def страница(данные, src=None):
    """Функции страницы на книгах сервера. Отдаёт (что вышло, текст страницы)."""
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    try:
        пост = [re.search(r"^const MONTHS_GEN = \[[\s\S]*?\];", src, re.M).group(0),
                re.search(r"^const MONTHS_RU = \[.*?\];", src, re.M).group(0),
                re.search(r"^const FB_MV_T = \{.*?\};", src, re.M).group(0)]
        # значки — из набора самой страницы: имени, которого в нём нет, на экране соответствует пустое место
        набор = dict(re.findall(r"^  '?([a-z0-9-]+)'?: +'(<[^']*)',?$", re.search(r"^const LUC = \{\n[\s\S]*?^\};", src, re.M).group(0), re.M))
        js = "\n".join(пост) + "\n" + "\n".join(_функция(src, f) for f in ФУНКЦИИ) + JS
    except (ValueError, AttributeError) as e:
        eq("куски страницы найдены", repr(e), "")
        return None, src
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.js"), "w", encoding="utf-8").write(js)
        json.dump({"books": данные["books"], "now": данные["now"], "luc": набор}, open(os.path.join(tmp, "c.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.js"), os.path.join(tmp, "c.json")], capture_output=True, text=True)
    if r.returncode:
        eq("страница исполнилась", r.stderr[-600:], "")
        return None, src
    return json.loads(r.stdout), src


# ── Ожидаемое — вторым счётом, руками ────────────────────────────────────────
ЗАП, ПЕР, МИМО, НЕТ = "Отменить запись", "Отменить перевод", "отступ", ""
def Р(день, сумма):                          # распределение дня: день и сколько легло в ЧП — и только
    return ("Распределение", f"{день} декабря", сумма)

ЗАПИСАЛ = f"записал {КТО}"
ДО = [("Выдали · Тест Первый", f"7 декабря, ЧЧ:ММ · старое · {ЗАПИСАЛ} · до начала учёта", "300", "ap-muted", ЗАП),
      ("Перевод в РП", f"6 декабря, ЧЧ:ММ · {ЗАПИСАЛ} · до начала учёта", "400", "ap-muted", ПЕР)]
НАЧАЛО = ("На начало учёта", "8 декабря", "1 500", "", МИМО)
ЗАБРАЛИ = ("Выдали · Тест Первый", f"11 декабря, ЧЧ:ММ · на дом &lt;b&gt; · {ЗАПИСАЛ}", "−1 000", "", ЗАП)
ВЕРХ = [("Выдали криптой · Тест Второй", f"14 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "−1 200", "", ЗАП),
        Р(13, "+800") + ("ap-good", МИМО)]
ТРИ = [("Перевод из РП · криптой", f"13 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "+3 000", "ap-good", ПЕР),
       ("Перевод из Барракуда", f"13 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "+700", "ap-good", ПЕР),
       ("Перевод в РП", f"13 декабря, ЧЧ:ММ · в фонд · {ЗАПИСАЛ}", "−2 000", "", ПЕР)]
ИЗ_РП = ("Перевод из РП", f"12 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "+500", "ap-good", ПЕР)
def барракуде(сумма):
    return ("Барракуде из ЧП", "13 декабря · из оплаты 55 500", сумма, "", МИМО)
def низ(девятое=("0", "ap-muted"), забрали=True):
    return ([Р(11, "+3 480") + ("ap-good", МИМО)] + ([ЗАБРАЛИ] if забрали else [])
            + [Р(10, "+10 372") + ("ap-good", МИМО), Р(9, девятое[0]) + (девятое[1], МИМО),
               Р(8, "+2 300") + ("ap-good", МИМО), НАЧАЛО] + ДО)

ЖДЁМ = {
    # имя книги: (строки сверху вниз, «Доступно сейчас», «Крипта на кошельке»)
    "снимок": ([Р(13, "+800") + ("ap-good", НЕТ), Р(12, "+1 800") + ("ap-good", НЕТ), Р(11, "+3 480") + ("ap-good", НЕТ),
                Р(10, "+5 272") + ("ap-good", НЕТ), Р(9, "0") + ("ap-muted", НЕТ), Р(8, "+2 300") + ("ap-good", НЕТ),
                ("На начало учёта", "8 декабря", "417", "", НЕТ)], 14069.0, 0.0),
    "снимок+перевод": ([("Перевод в РП", f"14 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "−1 000", "", ПЕР),
                        Р(13, "+800") + ("ap-good", МИМО), Р(12, "+1 800") + ("ap-good", МИМО), Р(11, "+3 480") + ("ap-good", МИМО),
                        Р(10, "+5 272") + ("ap-good", МИМО), Р(9, "0") + ("ap-muted", МИМО), Р(8, "+2 300") + ("ap-good", МИМО),
                        ("На начало учёта", "8 декабря", "417", "", МИМО)], 13069.0, 0.0),
    "учёта нет": ([("Выдали · Тест Первый", f"7 декабря, ЧЧ:ММ · старое · {ЗАПИСАЛ}", "−300", "", ЗАП),
                   ("Перевод в РП", f"6 декабря, ЧЧ:ММ · {ЗАПИСАЛ}", "−400", "", ПЕР)], -700.0, 0.0),
    "старт": ([НАЧАЛО] + ДО, 1500.0, 0.0),
    "дни": ([Р(13, "+800") + ("ap-good", МИМО), Р(11, "+3 480") + ("ap-good", МИМО), Р(10, "+10 372") + ("ap-good", МИМО),
             Р(9, "0") + ("ap-muted", МИМО), Р(8, "+2 300") + ("ap-good", МИМО), НАЧАЛО] + ДО, 18452.0, 0.0),
    "всё": (ВЕРХ + [барракуде("−1 500")] + ТРИ + [ИЗ_РП] + низ(), 15152.0, 1800.0),
    "12-е подтверждено": (ВЕРХ + ТРИ + [Р(12, "+1 800") + ("ap-good", МИМО), ИЗ_РП] + низ(), 18452.0, 1800.0),
    "12-е возвращено": (ВЕРХ + [барракуде("−1 500")] + ТРИ + [ИЗ_РП] + низ(), 15152.0, 1800.0),
    "9-е в минус": (ВЕРХ + [барракуде("−1 200")] + ТРИ + [ИЗ_РП] + низ(девятое=("−300", "")), 15152.0, 1800.0),
    "без «забрали»": (ВЕРХ + [барракуде("−1 500")] + ТРИ + [ИЗ_РП] + низ(забрали=False), 16152.0, 1800.0),
    "15-е руками": ([Р(15, "−200") + ("", МИМО)] + ВЕРХ + [барракуде("−1 500")] + ТРИ + [ИЗ_РП] + низ(забрали=False), 15952.0, 1800.0),
    "декабрь из января": (ВЕРХ + [барракуде("−1 500")] + ТРИ + [ИЗ_РП] + низ(забрали=False), 16152.0, 1800.0),
    "январь": ([("На начало месяца", "1 января", "16 152", "", НЕТ), ("На начало месяца · криптой", "1 января", "1 800", "", НЕТ)], 16152.0, 1800.0),
    "ноябрь": ([], 0.0, 0.0),
}
ШАГИ = {
    "снимок: учёт с 8 декабря": 200, "снимок: на начало 417": 200,
    **{f"снимок: подтверждён {d}": (200, True) for d in (Д8, Д9, Д10, Д11, Д12, Д13)},
    "снимок: перевод": 200,
    "до учёта: в ЧП 700": 200, "до учёта: на начало пусто": 200,
    "до учёта: забрали": 200, "до учёта: перевод": 200, "учёт с 8 декабря": 200, "на начало 1 500": 200,
    **{f"подтверждён {d}": (200, True) for d in (Д8, Д9, Д10, Д11, Д13)},
    "забрали 11-го": 200, "в РП 13-го": 200, "из РП 12-го": 200, "из Барракуды 13-го": 200, "криптой из РП 13-го": 200,
    "оплата Барракуде 13-го": (200, 54000, 1500, 0), "забрали криптой 14-го": 200,
    "подтверждён 12-го": (200, True), "12-е возвращено": (200, True), "9-е заново, в минус": (409, "over_split"),
    "9-е как было": (200, True), "запись «забрали» отменена": (200, True),
    "15-го вписано Барракуде": (200, True), "15-го стёрто": (200, True),
}


def крест(x):
    if x["btn"]:
        return x["btn"]["aria"]
    return МИМО if x["gap"] else НЕТ

def без_времени(sub):
    return re.sub(r", \d\d:\d\d", ", ЧЧ:ММ", sub or "")


def сверка_книги(имя, r, b):
    ждём, наличные, крипта = ЖДЁМ[имя]
    if r.get("err"):
        eq(f"«{имя}»: страница исполнилась", r["err"], "")
        return
    eq(f"«{имя}»: строки истории сверху вниз — что, когда, сколько, цвет, крестик",
       [(x["name"], без_времени(x["sub"]), x["amt"], x["cls"], крест(x)) for x in r["list"]], ждём)
    sf = b["safe"]
    eq(f"«{имя}»: строки наличных в сумме — «Доступно сейчас», оно же число сервера и свой счёт",
       (n2(sum(x["v"] for x in r["rows"] if not x["off"] and not x["cr"])), n2(sf["np"])), (наличные, наличные))
    eq(f"«{имя}»: строки «криптой» в сумме — «Крипта на кошельке»",
       (n2(sum(x["v"] for x in r["rows"] if not x["off"] and x["cr"])), n2(sf["np_cr"])), (крипта, крипта))
    eq(f"«{имя}»: заголовок «История», счёт — число строк на экране",
       (r["head"], r["n"], len(r["rows"])), (["История", записей(len(ждём))], len(ждём), len(ждём)))
    eq(f"«{имя}»: список стоит в карточке, валюта у каждой суммы, значок только у крестика, без эмодзи",
       (r["inCard"], {x["unit"] for x in r["list"]} - {"AED"}, [x["svg"] for x in r["list"]] == [1 if x["btn"] else 0 for x in r["list"]], r["emoji"]),
       (True, set(), True, False))
    # крестик знает свою запись; время в строке — время записи по Дубаю
    записи = {e["id"]: e for d in b["days"] for e in (d.get("payouts") or []) + (d.get("moves") or [])}
    свои = [x for x in r["rows"] if x["k"] in ("take", "mv")]
    кнопки = [x["btn"] for x in r["list"] if x["btn"]]
    eq(f"«{имя}»: крестик только у записей книги, знает запись и зовёт её отмену",
       ([k["id"] for k in кнопки], {k["act"] for k in кнопки} - {"fbEntryDel(this.dataset.id, this)"}, [k["dis"] for k in кнопки if k["dis"]]),
       ([x["id"] for x in свои], set(), []))
    показано, должно = [], []
    for x, строка in zip(r["rows"], r["list"]):
        t = re.search(r", (\d\d:\d\d)", строка["sub"] or "")
        if x["k"] in ("take", "mv"):
            показано.append(t and t.group(1)); должно.append(час_дубая(записи[x["id"]]["at"]))
        else:
            показано.append(t and t.group(1)); должно.append(None)
    eq(f"«{имя}»: час — только у записей книги, по Дубаю; у распределения, оплаты Барракуде и остатка на начало — только день",
       показано, должно)


def сверка(r, src, данные):
    К = данные["books"]
    раздел("── А. Снимок владельца: «Доступно сейчас 14 069», записей по ЧП нет ──────────")
    сн = r.get("снимок") or {}
    eq("на снимке владельца теперь видно, когда и сколько добавляли: шесть распределений и остаток на начало",
       [(x["name"], x["sub"], x["amt"]) for x in сн.get("list") or []], [x[:3] for x in ЖДЁМ["снимок"][0]])
    eq("«Доступно сейчас» — 14 069; пустого «…в этом месяце нет» больше нет", (сн.get("hero"), сн.get("empty")), ("14 069 AED", ""))
    сверка_книги("снимок", сн, К["снимок"])
    eq("под остатком — «Перевести между счетами» со стрелками влево-вправо и «Выдать» со стрелкой наружу; строки крипты нет", (сн.get("btns"), сн.get("crRow")),
       ([["Перевести между счетами", "arrow-left-right", "fbNpAct('mv')", "ap-button ap-primary", True],
         ["Выдать", "arrow-up-from-line", "fbNpAct('take')", "ap-button", True]], None))
    eq("стоят друг под другом, обе во всю ширину карточки", src.count("[data-safe-pages] .ap-hero-card .ap-np-acts{grid-template-columns:minmax(0,1fr)}"), 1)
    раздел("── Б. Перевод с того же экрана: строка с крестиком, у остальных — отступ ────")
    сверка_книги("снимок+перевод", r.get("снимок+перевод") or {}, К["снимок+перевод"])
    eq("«Доступно сейчас» после перевода — 13 069", (r.get("снимок+перевод") or {}).get("hero"), "13 069 AED")

    раздел("── В. Что принял сервер ────────────────────────────────────────────────────")
    eq("каждый шаг сценария принят ручкой",
       {k: v if isinstance(v, int) else v[0] if isinstance(ШАГИ.get(k), int) else tuple(v) for k, v in данные["шаги"].items()}, ШАГИ)

    раздел("── Г. Учёт не начат и день старта ──────────────────────────────────────────")
    сверка_книги("учёта нет", r.get("учёта нет") or {}, К["учёта нет"])
    сверка_книги("старт", r.get("старт") or {}, К["старт"])

    раздел("── Д. Дни подтверждены: распределения в истории ───────────────────────────")
    сверка_книги("дни", r.get("дни") or {}, К["дни"])
    дни = {d["day"]: d for d in К["дни"]["days"]}
    eq("12 декабря ждёт подтверждения, 14-е — сегодня: предложение есть (ЧП 1 800 и 0), в истории их нет",
       ([(bool(дни[d]["pending"]), bool(дни[d]["ok"]), n2(дни[d]["np_plus"])) for d in (Д12, Д14)],
        [x["sub"] for x in (r.get("дни") or {}).get("list") or [] if x["sub"].startswith(("12 декабря", "14 декабря"))]),
       ([(True, False, 1800.0), (True, False, 0.0)], []))

    раздел("── Е. Записи, оплата Барракуде и крипта — все строки вместе ───────────────")
    сверка_книги("всё", r.get("всё") or {}, К["всё"])
    всё = r.get("всё") or {}
    eq("«Доступно сейчас» 15 152, строка «Крипта на кошельке» 1 800", (всё.get("hero"), всё.get("crRow")), ("15 152 AED", "Крипта на кошельке 1 800 AED"))
    eq("комментарий записи — текстом, а не разметкой", [x["sub"] for x in всё.get("list") or [] if "<b>" in (x["sub"] or "")], [])

    раздел("── Ж. Книга меняется — история следует за ней ──────────────────────────────")
    for имя in ("12-е подтверждено", "12-е возвращено", "9-е в минус", "без «забрали»", "15-е руками"):
        сверка_книги(имя, r.get(имя) or {}, К[имя])

    раздел("── З. Другие месяцы ────────────────────────────────────────────────────────")
    сверка_книги("декабрь из января", r.get("декабрь из января") or {}, К["декабрь из января"])
    сверка_книги("январь", r.get("январь") or {}, К["январь"])
    eq("январь начинается с того, чем кончился декабрь", (n2(К["январь"]["safe"]["open_np"]), n2(К["январь"]["safe"]["open_np_cr"])),
       (n2(К["декабрь из января"]["safe"]["np"]), n2(К["декабрь из января"]["safe"]["np_cr"])))
    сверка_книги("ноябрь", r.get("ноябрь") or {}, К["ноябрь"])
    eq("ноябрь до учёта без записей: «Записей в этом месяце нет», счёта в заголовке нет",
       ((r.get("ноябрь") or {}).get("empty"), (r.get("ноябрь") or {}).get("head")), ("Записей в этом месяце нет", ["История", ""]))

    раздел("── И. По тексту страницы ───────────────────────────────────────────────────")
    eq("функции истории объявлены по одному разу",
       [len(re.findall(rf"^function {f}\(", src, re.M)) for f in ("fbNpRows", "fbNpList", "fbNpHtml")], [1, 1, 1])
    eq("перерисовка (fbPaint) берёт список и счёт из тех же функций",
       (src.count("put('fbList-npm', fbNpList(mb));"),
        src.count("if(nc){ const n = fbNpRows(mb).length; nc.textContent = n ? `${n} ${pluralize(n, 'запись', 'записи', 'записей')}` : ''; }")),
       (1, 1))
    eq("прежних слов «Операции» / «Операций в этом месяце нет» в коде страницы «ЧП» нет",
       [w for w in ("Операции <small", "Операций в этом месяце нет") if w in _функция(src, "fbNpHtml") + _функция(src, "fbNpList")], [])


# ── Порчи: каждое испорченное правило страницы пункты обязаны поймать ───────────
ПОРЧИ = (
    ("распределений в истории нет, как раньше",
     "if(!off && !d.future && d.counted && (d.ok || n(d.np_plus))) rows.push({k: 'dist'", "if(false) rows.push({k: 'dist'"),
    ("в историю идёт и день, что ждёт подтверждения",
     "if(!off && !d.future && d.counted && (d.ok || n(d.np_plus)))", "if(!off && !d.future && (d.ok || n(d.np_plus)))"),
    ("день, распределённый с нулём в ЧП, не показан",
     "d.counted && (d.ok || n(d.np_plus))) rows.push", "d.counted && n(d.np_plus)) rows.push"),
    ("день без подтверждения, но со своей суммой в счёте, не показан",
     "d.counted && (d.ok || n(d.np_plus))) rows.push", "d.counted && d.ok) rows.push"),
    ("распределение показывает долю Барракуды, а не ЧП",
     "t: 'Распределение', v: n(d.np_plus)", "t: 'Распределение', v: n(d.aside)"),
    ("распределение показывает всю выручку дня",
     "t: 'Распределение', v: n(d.np_plus)", "t: 'Распределение', v: n(d.base)"),
    ("распределение названо по-другому",
     "t: 'Распределение', v: n(d.np_plus)", "t: 'ЧП за день', v: n(d.np_plus)"),
    ("оплаты Барракуде из ЧП в истории нет",
     "if(!off && n(d.pay_b_extra) > 0) rows.push", "if(false) rows.push"),
    ("оплата Барракуде из ЧП — плюсом",
     "v: -n(d.pay_b_extra), paid", "v: n(d.pay_b_extra), paid"),
    ("оплата Барракуде — всей суммой оплаты, а не взятым из ЧП",
     "v: -n(d.pay_b_extra), paid", "v: -n(d.pay), paid"),
    ("у оплаты Барракуде нет «из оплаты»",
     "e.k === 'bar' ? `из оплаты ${fbFmt(e.paid)}` : ''", "''"),
    ("остатка на начало в истории нет",
     "if(n(s.open_np)) rows.push({k: 'open'", "if(false) rows.push({k: 'open'"),
    ("остатка крипты на начало в истории нет",
     "if(n(s.open_np_cr)) rows.push({k: 'open'", "if(false) rows.push({k: 'open'"),
    ("остаток на начало — всегда «На начало месяца»",
     "openT = startIn ? 'На начало учёта' : 'На начало месяца'", "openT = 'На начало месяца'"),
    ("остаток на начало учёта — первым числом месяца, под записями до учёта",
     "openDay = startIn ? b.start_day : (b.first || '')", "openDay = (b.first || '')"),
    ("остаток крипты на начало не помечен «криптой»",
     "t: `${openT} · криптой`, v: n(s.open_np_cr)", "t: openT, v: n(s.open_np_cr)"),
    ("остаток крипты на начало считается наличными",
     "rows.push({k: 'open', cr: true, day: openDay", "rows.push({k: 'open', day: openDay"),
    ("остаток на начало — зелёным плюсом, как приход",
     "      : e.k === 'open' ? apAmt(e.v, e.v < 0 ? {cls: 'ap-bad'} : {})\n", ""),
    ("старые сверху",
     "rows.sort((x, y) => x.day !== y.day ? (x.day < y.day ? 1 : -1)", "rows.sort((x, y) => x.day !== y.day ? (x.day < y.day ? -1 : 1)"),
    ("распределение дня — под записями дня",
     "const rank = r => r.k === 'dist' ? 0 : r.k === 'open' ? 2 : 1", "const rank = r => r.k === 'dist' ? 1 : r.k === 'open' ? 2 : 1"),
    ("остаток на начало — над записями своего дня",
     "const rank = r => r.k === 'dist' ? 0 : r.k === 'open' ? 2 : 1", "const rank = r => r.k === 'dist' ? 1 : r.k === 'open' ? 0 : 1"),
    ("записи одного дня — старые сверху",
     ": at(x) === at(y) ? 0 : at(x) < at(y) ? 1 : -1);", ": at(x) === at(y) ? 0 : at(x) < at(y) ? -1 : 1);"),
    ("записи до начала учёта идут в счёт, как обычные",
     "const off = !!d.before;", "const off = false;"),
    ("у записи до начала учёта нет пометки",
     "e.off ? 'до начала учёта' : ''", "''"),
    ("запись до начала учёта — со знаком, как обычная",
     "const amt = e.off || !e.v ? apAmt(", "const amt = !e.v ? apAmt("),
    ("ноль в ЧП — зелёным «+0»",
     "const amt = e.off || !e.v ? apAmt(", "const amt = e.off ? apAmt("),
    ("суммы без знака",
     "apAmt(Math.abs(e.v), {sign: e.v < 0 ? '−' : '+', cls: e.v < 0 ? '' : 'ap-good'})", "apAmt(Math.abs(e.v), {sign: '', cls: e.v < 0 ? '' : 'ap-good'})"),
    ("приход не зелёный",
     "{sign: e.v < 0 ? '−' : '+', cls: e.v < 0 ? '' : 'ap-good'})", "{sign: e.v < 0 ? '−' : '+', cls: ''})"),
    ("крестик у каждой строки, и у распределения",
     "const isOwn = e => e.k === 'take' || e.k === 'mv';", "const isOwn = e => true;"),
    ("у переводов нет крестика",
     "const isOwn = e => e.k === 'take' || e.k === 'mv';", "const isOwn = e => e.k === 'take';"),
    ("у «Выдали» нет крестика",
     "const isOwn = e => e.k === 'take' || e.k === 'mv';", "const isOwn = e => e.k === 'mv';"),
    ("кнопка перевода — прежняя «Перевести»", "${luc('arrow-left-right')}Перевести между счетами</button>", "${luc('arrow-left-right')}Перевести</button>"),
    ("у перевода прежняя стрелка вверх-вправо", "${luc('arrow-left-right')}Перевести между счетами", "${luc('arrow-up-right')}Перевести между счетами"),
    ("вторая кнопка — прежняя «Забрать»", "${luc('arrow-up-from-line')}Выдать</button>", "${luc('arrow-up-from-line')}Забрать</button>"),
    ("у «Выдать» прежняя стрелка внутрь", "${luc('arrow-up-from-line')}Выдать</button>", "${luc('download')}Выдать</button>"),
    ("значка вывода нет в наборе страницы — пустое место", "  'arrow-up-from-line': '<path", "  'arrow-up-from-lin': '<path"),
    ("кнопки снова рядом, длинная подпись в две-три строки", ".ap-hero-card .ap-np-acts{grid-template-columns:minmax(0,1fr)}", ".ap-hero-card .ap-np-acts{grid-template-columns:repeat(2,minmax(0,1fr))}"),
    ("в истории прежнее «Забрали»", "t: `Выдали${e.pay", "t: `Забрали${e.pay"),
    ("отступ на месте крестика стоит всегда, и когда крестиков нет",
     "const gap = rows.some(isOwn) ? '<span class=\"ap-rowgap\" aria-hidden=\"true\"></span>' : '';",
     "const gap = '<span class=\"ap-rowgap\" aria-hidden=\"true\"></span>';"),
    ("отступа на месте крестика нет — суммы не в один столбец",
     "const gap = rows.some(isOwn) ? '<span class=\"ap-rowgap\" aria-hidden=\"true\"></span>' : '';", "const gap = '';"),
    ("у записи книги нет слова «записал»",
     "own && e.by ? 'записал ' + escS(e.by) : ''", "own && e.by ? escS(e.by) : ''"),
    ("у записи книги не видно, кто записал",
     "own && e.by ? 'записал ' + escS(e.by) : ''", "''"),
    ("у распределения стоит час, которого нет",
     "(own && e.at ? ', ' + fbAtT(e.at) : '')", "(', ' + (fbAtT(e.at) || '00:00'))"),
    ("у оплаты Барракуде стоит час: строка длиннее дня и «из оплаты»",
     "(own && e.at ? ', ' + fbAtT(e.at) : '')", "(e.at ? ', ' + fbAtT(e.at) : '')"),
    ("у записи книги нет часа",
     "(own && e.at ? ', ' + fbAtT(e.at) : '')", "''"),
    ("комментарий записи не показан",
     "own && e.comment ? escS(e.comment) : ''", "''"),
    ("комментарий записи уходит разметкой",
     "own && e.comment ? escS(e.comment) : ''", "own && e.comment ? e.comment : ''"),
    ("забранное криптой считается наличными",
     "k: 'take', off, cr: e.pay === 'crypto', day: d.day", "k: 'take', off, cr: false, day: d.day"),
    ("перевод криптой в ЧП считается наличными",
     "else if(e.to === 'np') rows.push({...e, k: 'mv', off, cr: e.pay === 'crypto'", "else if(e.to === 'np') rows.push({...e, k: 'mv', off, cr: false"),
    ("переводы криптой не подписаны",
     "const cr = e.pay === 'crypto' ? ' · криптой' : '';\n      if(e.from === 'np')", "const cr = '';\n      if(e.from === 'np')"),
    ("перевод в ЧП — минусом",
     "t: `Перевод из ${FB_MV_T[e.from] || '?'}${cr}`, v: +e.amount || 0}", "t: `Перевод из ${FB_MV_T[e.from] || '?'}${cr}`, v: -(+e.amount || 0)}"),
    ("заголовок карточки — прежний «Операции»",
     '<h2 class="ap-heading">История <small id="fbNpCnt">', '<h2 class="ap-heading">Операции <small id="fbNpCnt">'),
    ("счёт в заголовке — только записи с крестиком, как раньше",
     "const s = b.safe || {}, rows = fbNpRows(b);\n  return `${apMonth(b.month)}",
     "const s = b.safe || {}, rows = fbNpRows(b).filter(e => e.k === 'take' || e.k === 'mv');\n  return `${apMonth(b.month)}"),
    ("счёта в заголовке нет",
     "<small id=\"fbNpCnt\">${rows.length ? `${rows.length} ${pluralize(rows.length, 'запись', 'записи', 'записей')}` : ''}</small></h2>",
     "<small id=\"fbNpCnt\"></small></h2>"),
    ("пустой месяц — прежними словами",
     "<p>Записей в этом месяце нет</p>", "<p>Операций в этом месяце нет</p>"),
    ("пустой месяц — пустая карточка без слов",
     "if(!rows.length) return `<div class=\"ap-empty\">${luc('receipt-text')}<p>Записей в этом месяце нет</p></div>`;", "if(!rows.length) return '';"),
    ("перерисовка списка после записи убрана",
     "put('fbList-npm', fbNpList(mb));", ""),
    ("счёт после записи не пересчитывается",
     "if(nc){ const n = fbNpRows(mb).length; nc.textContent", "if(false){ const n = fbNpRows(mb).length; nc.textContent"),
)


def порчи(данные):
    раздел("── К. Испорченное правило страницы пункты ловят ─────────────────────────────")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        до = len(FAIL)
        ТИХО[0] = True
        try:
            r, src = страница(данные, чистая.replace(a, b))
            if r:
                сверка(r, src, данные)
            поймано = len(FAIL) - до
        finally:
            del FAIL[до:]
            ТИХО[0] = False
        eq(f"пойман ({поймано}): {имя}", поймано > 0, True)


async def main():
    данные = await сценарий()
    r, src = страница(данные)
    if r:
        сверка(r, src, данные)
    if not FAIL and "--без-порч" not in sys.argv:
        порчи(данные)
    elif FAIL:
        print("── К. порчи не гонялись: сценарий не прошёл ──")
    print(f"\n{'ВСЁ СОШЛОСЬ' if not FAIL else 'ПРОВАЛЫ (' + str(len(FAIL)) + '): ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
