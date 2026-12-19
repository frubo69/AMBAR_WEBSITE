"""«История сбора» → страница расклада записи «Получил».

Владелец, 13 дек 2026: «сделай так чтобы в истории сбора можно было смотереть
весь расклад чтобы не возвращать выручу обратно / чтобы можно ьыло все
просмотреть сколько кто сдать дллжен был какие расхзоды блыи и тд / а то не оч
удобно» и следом: «НО НЕ НАД ТАМ НИЧЕ захламлять / прилумай как это сделать
миниималистично монт переноси на отдельнуб страниук как то».

Строка «Получил» в «Истории сбора» нажимается целиком и ведёт на отдельную
страницу — расклад района за дни этой записи: сколько сдал каждый водитель,
«сдали по факту», расчёт выручки, расходы. Только просмотр: «Вернуть» остаётся
в истории. Данные — GET /api/owner/cash-round/detail?district=&days=.

Исполняется настоящее. Сервер — ручки STAR на базе в памяти (cash-round,
cash-round/fact, checklist/mark, cash-round/history, cash-round/back и новая
cash-round/detail). Страница — функции из owner/index.html в node на малом DOM:
строка истории, нажатие на неё, страница расклада, водитель и назад, возврат в
историю, опоздавший ответ, сбой загрузки.

Главное, что сверяется: расклад записи — те же числа, что стоят в её строке
истории, и те же, что стояли на карточке района до «Получил» (и встают на неё
после «Вернуть»), — то есть возвращать выручку, чтобы их увидеть, незачем.
Ожидаемые числа посчитаны вторым, отдельным счётом по списку внесённого.

Имена выдуманные, районы настоящие. Тест ничего никуда не шлёт: ключи ботов и
адрес базы обнуляются до загрузки кода.

    python3 tools/test_cash_history_detail.py
    AMBAR_PAGE=/путь/к/другой/owner/index.html python3 tools/test_cash_history_detail.py
"""
import asyncio, copy, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import date, datetime, timedelta                        # noqa: E402
from zoneinfo import ZoneInfo                                         # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, config_staff as staff, owner_auth     # noqa: E402
import shift_recon                                                    # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL, ВСЕГО = [], [0]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def dig(d, *путь):
    """Значение по пути в ответе; чего нет — None (пункт провалится, тест не упадёт)."""
    for k in путь:
        if isinstance(d, dict):
            d = d.get(k)
        elif isinstance(d, list) and isinstance(k, int) and -len(d) <= k < len(d):
            d = d[k]
        else:
            return None
    return d


owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
owner_auth.install_alerter(None)
D1, D2, СЕГОДНЯ = "2026-11-02", "2026-11-03", "2026-11-04"
Д0 = "2026-11-01"           # пустой день переноса: «Получил» целиком метит и его
own.CASH_CARRY_FROM = "2026-11-01"
own._biz_date = lambda *_: date.fromisoformat(СЕГОДНЯ)
А, Б, В, Г, ОПЕР = "Тест-водитель А", "Тест-водитель Б", "Тест-водитель В", "Тест-водитель Г", "Тест-оператор"
B4, B3, B2, B1 = "alguses", "silicon", "bbay", "jvc"
РЕЕСТР = [{"name": А, "district": B4, "operator": ОПЕР}, {"name": Б, "district": B4, "operator": ОПЕР},
          {"name": В, "district": B3, "operator": ОПЕР}, {"name": Г, "district": B2, "operator": ОПЕР}]
staff.drivers = lambda all=False: list(РЕЕСТР)
staff.all_drivers = lambda: list(РЕЕСТР)
staff.is_away = lambda n: False
staff.base_district = lambda n: next((d["district"] for d in РЕЕСТР if d["name"] == n), "")
staff.base_operator = lambda d: ОПЕР
staff.is_test_driver = lambda n: False
staff.test_driver_names = lambda: set()


async def _sync(*a, **k):
    return None


staff.sync = _sync
staff.DISPLAY_NAMES[1] = "Старший"
MEAL = staff.meal_of({"working": True})
КОД = lambda oid: f"{own.OFFICE_CODES[oid]} {own.OFFICE_NAMES[oid]}"
MARK, ROUND, FACT, HIST, BACK, DETAIL, DAYS = (
    "/api/owner/checklist/mark", "/api/owner/cash-round", "/api/owner/cash-round/fact",
    "/api/owner/cash-round/history", "/api/owner/cash-round/back", "/api/owner/cash-round/detail", "/api/owner/cash-round/days")

# ── что внесено: заказы и расходы водителей ────────────────────────────────────
#          номер  день район водитель сумма чаевые [вид: наличными; "usd:100" — отдали 100 долларов; "debt" — в долг]
ЗАКАЗЫ = [("h1", D1, B4, А, 2060, 40), ("h2", D1, B4, А, 1200, 0), ("h3", D1, B4, Б, 1750, 0),
          ("h4", D2, B4, А, 2050, 60), ("h5", D2, B4, Б, 2150, 0),
          ("h6", D2, B3, В, 1450, 0), ("h7", D2, B3, В, 990, 0),
          ("h9", D2, B3, В, 367, 0, "usd:100"), ("h10", D2, B3, В, 300, 0, "debt"),
          ("h8", D2, B2, Г, 800, 0)]
вид_заказа = lambda z: z[6] if len(z) > 6 else ""


def расход(id_, сумма, вид, название, статус, чем, заметка, час, чек=False):
    return {"id": id_, "amount": сумма, "comment": заметка, "kind": вид, "kind_t": название, "status": статус,
            "pay": чем, "photo": чек, "_час": час}


#            (день, водитель): расходы его смены; у В и Г записи дня нет — питания и расходов нет
СМЕНЫ = {(D1, А): [расход("x1", 120, "fuel", "Заправка", "approved", "cash", "ENOC", "07:05", True),
                   расход("x2", 20, "parking", "Парковка", "rejected", "cash", "у Dusit", "09:10")],
         (D1, Б): [расход("x3", 60, "wash", "Мойка", "approved", "card", "", "11:40", True)],
         (D2, А): [],
         (D2, Б): [расход("x4", 150, "fuel", "Заправка", "approved", "cash", "ADNOC", "08:30", True),
                   расход("x5", 35, "other", "Что-то ещё", "pending", "card", "Salik", "12:00")]}


def свой_счёт(день, район, смены=None, заказы=None):
    """Второй, отдельный счёт дня района — по списку внесённого, без кода сервера:
    наличные (валюта — в дирхамах по сумме заказа; заказ в долг — не наличные),
    чаевые, расход за смену (питание и согласованное наличными), безнал, ждущее
    решения наличными, выручка, сколько сдают (без валюты), и сколько сдаёт каждый."""
    смены = СМЕНЫ if смены is None else смены
    все = [z for z in (ЗАКАЗЫ if заказы is None else заказы) if z[1] == день and z[2] == район]
    долг = [z for z in все if вид_заказа(z) == "debt"]
    зак = [z for z in все if вид_заказа(z) != "debt"]
    валютой = [z for z in зак if вид_заказа(z).startswith("usd:")]
    свои = [n for (d, n) in смены if d == день and staff.base_district(n) == район]
    наличные, чаевые = sum(z[4] for z in зак), sum(z[5] for z in все)
    траты = [(n, e) for n in свои for e in смены[(день, n)]]
    нал = lambda e: e["pay"] == "cash"
    согласовано = sum(e["amount"] for _, e in траты if e["status"] == "approved" and нал(e))
    ждёт = sum(e["amount"] for _, e in траты if e["status"] == "pending" and нал(e))
    безнал = sum(e["amount"] for _, e in траты if e["status"] == "approved" and not нал(e))
    расход_ = MEAL * len(свои) + согласовано
    люди = {}
    for n in sorted({z[3] for z in все} | set(свои)):
        взял = sum(z[4] for z in зак if z[3] == n and z not in валютой)
        его = [e for m, e in траты if m == n]
        люди[n] = (взял - (MEAL if n in свои else 0)
                   - sum(e["amount"] for e in его if e["status"] in ("approved", "pending") and нал(e)))
    return {"cash": наличные, "tips": чаевые, "spend": расход_, "spend_card": безнал, "spend_pending": ждёт,
            "net": наличные - чаевые - расход_, "hand": наличные - sum(z[4] for z in валютой) - расход_ - ждёт,
            "orders": len(все), "debt": sum(z[4] for z in долг), "debt_n": len(долг),
            "fx": [("USD", "$", sum(float(вид_заказа(z)[4:]) for z in валютой), float(sum(z[4] for z in валютой)))] if валютой else [],
            "rows": sorted(люди.items()),
            "items": ([("meal", MEAL, "approved") for _ in свои]
                      + [(e["kind"], e["amount"], e["status"]) for _, e in sorted(траты, key=lambda t: t[1]["_час"])])}


async def _все_заказы(since_iso=None, **k):
    """Как db.orders_from: заказы с названного момента (в базе — то же сравнение строк времени)."""
    return {o["order_id"]: o async for o in db._db.orders.find({}, {"_id": 0})
            if since_iso is None or str(o.get("timestamp") or "") >= str(since_iso)}


def _заказ(номер, день, район, водитель, сумма, чаевые, вид=""):
    hm = f"09:{int(номер[1:]):02d}"
    o = {"order_id": номер, "status": "delivered", "driver": водитель, "office_id": район, "payment_method": "cash",
         "items": [], "total": сумма, "tip": чаевые, "day": день, "timestamp": f"{день}T{hm}:00",
         "confirmed_at": f"{день}T{hm}:00", "delivered_at": f"{день}T{hm}:40"}
    if вид == "debt":
        o["payment_method"] = "debt"                     # товар уехал, денег не брали
    elif вид.startswith("usd:"):
        o["settle"] = {"taken": сумма, "fx": {"code": "USD", "amount": float(вид[4:])}}   # как пишет расчёт водителя
    return o


async def расставить():
    db._db = AsyncMongoMockClient()["ambar_cash_history_detail"]
    db.orders_from = _все_заказы
    await db._db.orders.insert_many([_заказ(*z) for z in ЗАКАЗЫ])
    for (день, имя), траты in СМЕНЫ.items():
        await db.save_driver_day(день, имя, {
            "working": True, "shift_open_at": f"{день}T04:00:00+00:00", "shift_close_at": f"{день}T16:00:00+00:00",
            "extras": [{**{k: v for k, v in e.items() if k != "_час"}, "at": f"{день}T{e['_час']}:00+00:00"} for e in траты]})
    # сверка водителя А за D1 сошлась (как пишет его приложение)
    await db.recon_put(D1, А, {"district": B4, "cash": свой_счёт(D1, B4)["rows"][0][1], "ok": [1, 2, 3],
                               "confirmed": True, "confirmed_at": f"{D1}T16:05:00+00:00"})


async def тело(r):
    """Ответ ручки словарём; не JSON (ручки нет — 404 текстом) — пустой: пункты провалятся, тест не упадёт."""
    try:
        d = await r.json()
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


async def слепок():
    """Вся база строкой — чтобы увидеть любую запись, сделанную ручкой."""
    out = {}
    for c in sorted(await db._db.list_collection_names()):
        out[c] = sorted([json.dumps(d, sort_keys=True, default=str, ensure_ascii=False) async for d in db._db[c].find({})])
    return json.dumps(out, sort_keys=True, ensure_ascii=False)


# ── страница: правила расклада вторым счётом (что должно стоять на экране) ──────
МЕСЯЦЫ = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря"]
деньги = lambda v: ("−" if v < 0 else "") + str(abs(int(v)))


def мн(n, один, два, пять):
    m10, m100 = n % 10, n % 100
    return один if m10 == 1 and m100 != 11 else два if 2 <= m10 <= 4 and not 12 <= m100 <= 14 else пять


def день_словом(d):
    return f"{int(d[8:10])} {МЕСЯЦЫ[int(d[5:7]) - 1]}"


def за_дни(дни):
    дни = sorted(set(дни))
    if len(дни) == 1:
        return f"за {день_словом(дни[0])}"
    подряд = all((date.fromisoformat(b) - date.fromisoformat(a)).days == 1 for a, b in zip(дни, дни[1:]))
    if подряд and дни[0][:7] == дни[-1][:7]:
        return f"за {int(дни[0][8:10])}–{день_словом(дни[-1])}"
    if подряд:
        return f"за {день_словом(дни[0])} – {день_словом(дни[-1])}"
    return "за " + ", ".join(день_словом(d) for d in дни)


def когда(at):
    if not at:
        return "", ""
    t = datetime.fromisoformat(at).astimezone(ZoneInfo("Asia/Dubai"))
    return f"{t.day} {МЕСЯЦЫ[t.month - 1]}", f"{t:%H:%M}"


def подпись_водителя(r):
    if r.get("trainee"):
        return " · ".join(x for x in ("ученик", r.get("mentor"), "питание") if x)
    факт, счёт = r.get("op_fact") is not None, r.get("cash") is not None
    d = (r.get("op_gap") or 0) if факт else (r.get("diff") or 0) if счёт else None
    if факт:
        слово = "сошлось" if d == 0 else "оператор подтвердил"
    elif r.get("mismatch"):
        слово = "ждёт оператора"
    elif счёт:
        слово = "сошлось" if d == 0 else f"сверил {r['ok']} из 3" if r.get("ok") else "насчитал"
    else:
        слово = "считает" if r.get("started") else "не сверял"
    n, пр = r.get("orders"), r.get("fix_open") or 0
    return " · ".join(x for x in (
        "" if n is None else f"{n} {мн(n, 'заказ', 'заказа', 'заказов')}", слово,
        f"{пр} {мн(пр, 'правка', 'правки', 'правок')} без ответа" if пр else "",
        "расходы ждут согласования" if r.get("exp_pending") else "") if x)


def ждём_день(d):
    """Карточки дня на странице расклада по ответу сервера: [подпись, строки, водители, расходов, «нет расходов»]."""
    rows = d.get("rows") or []
    сдали = d["hand"] if d.get("hand") is not None else sum(r.get("cash_app") or 0 for r in rows)   # счёт сервера, как на карточке района
    факт = []
    if d.get("fact") is not None:
        diff = d["fact"] - сдали
        факт = [["Сдали по факту", f"{деньги(d['fact'])} AED", ""],
                ["Разница", "сошлось", "ok"] if diff == 0 else
                ["Остаток", f"{-diff} AED", "dn"] if diff < 0 else ["Сверх", f"+{diff} AED", "gold"]]
    elif d.get("op") is not None:
        op = d["op"]
        факт = [["Оператор подтвердил", "сошлось" if op == 0 else f"остаток {-op} AED" if op < 0 else f"+{op} AED",
                 "ok" if op == 0 else "dn" if op < 0 else "gold"]]
    карточки = []
    if rows or факт:
        карточки.append(["Водители" + (f" {деньги(сдали)} AED" if rows else ""), факт,
                         [[r["name"], подпись_водителя(r), деньги(r.get("cash_app") or 0)] for r in rows], 0, None])
    n = d.get("orders") or 0
    валюта = (" · " + ", ".join(f"{f['sym']}{int(f['amount'])}" for f in d["fx"]) + " валютой") if d.get("fx") else ""
    расчёт = [[f"Наличные · {n} {мн(n, 'заказ', 'заказа', 'заказов')}{валюта}", f"{деньги(d.get('cash') or 0)} AED", ""],
              ["Чаевые", ("−" if d.get("tips") else "") + f"{d.get('tips') or 0} AED", ""],
              ["Расход за смену", ("−" if d.get("spend") else "") + f"{d.get('spend') or 0} AED", ""],
              ["Выручка", f"{деньги(d.get('net') or 0)} AED", "dn" if (d.get("net") or 0) < 0 else ""]]
    if d.get("spend_card"):
        расчёт.append(["Безналом · не из наличных", f"{d['spend_card']} AED", "none"])
    if d.get("spend_pending"):
        расчёт.append(["Ждут согласования", f"{d['spend_pending']} AED", "warn"])
    if d.get("debt"):
        расчёт.append(["В долг · деньги у клиента", f"{d['debt']} AED", "none"])
    карточки.append(["Расчёт выручки", расчёт, [], 0, None])
    items = d.get("items") or []
    карточки.append(["Расходы", [], [], len(items), None if items else "Расходов за смену не было"])
    return карточки


def ждём_страницу(det, r):
    """Страница расклада района за день целиком — по ответу сервера и строке района на странице дня
    «Истории выручки» (r — строка ответа /cash-round/days с днём)."""
    дни = det.get("days") or []
    итог, чай = det.get("net") or 0, det.get("tips") or 0
    имя = lambda v: v if v not in ("", "—", None) else ""
    if r.get("state") == "got":
        день, час = когда(r.get("at"))
        кто = " · ".join(x for x in ((f"получил {день} · {час}" if r.get("at") else "получено"), имя(r.get("by"))) if x)
    elif r.get("state") == "live":
        кто = "смена идёт"
    elif r.get("back_at"):
        день, час = когда(r.get("back_at"))
        кто = " · ".join(x for x in (f"вернули {день} · {час}", имя(r.get("back_by"))) if x)
    else:
        кто = "ждём"
    return {"title": " ".join(x for x in (r.get("code"), r.get("name")) if x), "sub": день_словом(r["day"]),
            "big": [["Выручка", f"{деньги(итог)} AED", "dn" if итог < 0 else ""], ["Чаевые", f"{чай} AED", "gold"]],
            "who": кто, "heads": [[день_словом(d["day"]), f"{деньги(d['net'])} AED"] for d in дни] if len(дни) > 1 else [],
            "cards": [c for d in дни for c in ждём_день(d)]}


def вид(p):
    """То же самое — из того, что нарисовала страница."""
    if not p:
        return None
    return {"title": p.get("title"), "sub": p.get("sub"), "big": p.get("big"), "who": p.get("who"), "heads": p.get("heads"),
            "cards": [[c.get("cap"), c.get("rows"), [[x.get("name"), x.get("meta"), x.get("sum")] for x in c.get("drivers") or []],
                       len(c.get("items") or []), c.get("none")] for c in p.get("cards") or []]}


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _arr(src, head):
    """Массив в несколько строк: от заголовка до первой строки, что кончается на «];»."""
    m = re.search(r"^" + re.escape(head) + r".*?\];\n", src, re.S | re.M)
    return m.group(0) if m else None


def _const(src, head):
    """Стрелочная функция в несколько строк: от заголовка до строки, что кончается на «};»."""
    m = re.search(r"^" + re.escape(head) + r".*?\};\n", src, re.S | re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const tick = () => new Promise(r => setImmediate(r));
const settle = async () => { for(let i = 0; i < 8; i++) await tick(); };
const copy = o => o == null ? o : JSON.parse(JSON.stringify(o));
const TOAST = [], SENT = [], ACCS = [];
const unesc = s => String(s).replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&');
// ── маленький DOM: дерево из разметки, выборка «.класс тег.класс», [атрибут] ──
const VOID = new Set(['input', 'br', 'img', 'hr']);
function node(tag, attrs){
  const cls = new Set(String(attrs.class || '').split(/\s+/).filter(Boolean));
  const e = {tag, attrs, kids: [], parent: null, id: attrs.id || '', has: c => cls.has(c), scrollTop: 0, textContent: ''};
  Object.defineProperty(e, 'innerHTML', {set: h => { e.kids = []; build(e, String(h)); }, get: () => ''});
  e.classList = {remove: c => { cls.delete(c); }, add: c => { cls.add(c); }, contains: c => cls.has(c)};
  e.querySelector = sel => qs(e, sel);
  e.closest = sel => { const c = sel.replace(/^\./, ''); for(let p = e; p; p = p.parent) if(p.has && p.has(c)) return p; return null; };
  return e;
}
function build(root, html){
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g;
  let cur = root, m;
  while((m = re.exec(html))){
    if(m[5] !== undefined){ if(m[5].trim()) cur.kids.push(unesc(m[5])); continue; }
    const tag = m[2].toLowerCase();
    if(m[1]){ let p = cur; while(p !== root && p.tag !== tag) p = p.parent; if(p !== root) cur = p.parent; continue; }
    const attrs = {}; (m[3] || '').replace(/([\w:-]+)(?:="([^"]*)")?/g, (_, k, v) => { attrs[k] = v === undefined ? '' : v; return ''; });
    const e = node(tag, attrs); e.parent = cur; cur.kids.push(e);
    if(!VOID.has(tag) && !m[4]) cur = e;
  }
}
const text = e => !e ? null : e.kids.map(k => typeof k === 'string' ? k : text(k)).join(' ').replace(/\s+/g, ' ').trim();
function walk(e, out){ for(const k of e.kids){ if(typeof k === 'string') continue; out.push(k); walk(k, out); } return out; }
function all(root, sel){
  const comps = sel.trim().split(/\s+/).map(p => ({tag: (/^([a-zA-Z][\w-]*)/.exec(p) || [])[1] || '', cls: [...p.matchAll(/\.([\w-]+)/g)].map(x => x[1])}));
  const ok = (e, c) => (!c.tag || e.tag === c.tag) && c.cls.every(x => e.has(x));
  return walk(root, []).filter(e => { if(!ok(e, comps[comps.length - 1])) return false;
    let i = comps.length - 2, p = e.parent; while(i >= 0 && p && p !== root.parent){ if(p.tag && ok(p, comps[i])) i--; p = p.parent; } return i < 0; });
}
function qs(root, sel){
  const m = /^\[([\w-]+)\]$/.exec(sel.trim());
  if(m) return walk(root, []).find(e => m[1] in e.attrs) || null;
  return all(root, sel)[0] || null;
}
const T = (root, sel) => text(all(root, sel)[0] || null);
const A = (root, sel, a) => ((all(root, sel)[0] || {attrs: {}}).attrs[a] || '');
const BODY = node('body', {});
const EL = {};
for(const id of ['accMid', 'accTitle', 'accSub', 'accAct', 'accFoot', 'accOv']) EL[id] = node('div', {id});
EL.accOv.classList.add('sdc');
const document = {getElementById: id => EL[id] || null};
const MID = EL.accMid;
// ── окружение страницы ──
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = (n, cls) => '<svg data-i="' + n + '"' + (cls ? ' class="' + cls + '"' : '') + '></svg>';
const IC = n => '<svg data-ic="' + n + '"></svg>';
const fmt = v => String(Math.round(v || 0));
const _toast = t => { TOAST.push(t); };
const ASK = []; const askYes = async t => { ASK.push(t); return true; };
const loadFail = retry => '<div class="lf"><button type="button" class="lf-btn"' + (retry ? ' onclick="' + retry + '"' : '') + '>Попробовать ещё раз</button></div>';
let CR = F.cr || null, CR_DAY = '', CR_GO = 0, CRD = {open: false}, CKL = 1, FB_CR_AT = 1, ACC_BACK = null;
const SDC = {open: new Set(), days: new Set(), calc: new Set(), stage: 1};
const accDay = () => F.today;
async function accCashRound(){ ACCS.push(1); }
// «Расходы смены», куда ведёт кнопка страницы водителя (crDrvToExp): раздел и полоса дня — заглушками
let DAY_OFFSET = 0; const OPENED = [];
const _dayIsoFor = () => F.today;
const accDaySet = o => { DAY_OFFSET = o; };
const accOpen = id => { OPENED.push(id); EL.accTitle.textContent = 'Расходы смены'; MID.innerHTML = '<div class="exp-page">расходы</div>'; MID.scrollTop = 0; };
let CR_DIRECT = false;
function crDriverRender(){ MID.innerHTML = '<div class="drv-page">' + escS(CRV.name) + '</div>'; }
// сеть: ответы — настоящие ответы сервера из F; запрос расклада и истории можно придержать или уронить
let GATE = null, GATE_H = null, DOWN = false, DETAILS = F.detail || {}, HIST = F.hist || {days: []}, BACK_ANSWER = null;
const ownerApi = {ownerFetch: async (url, o) => {
  o = o || {};
  SENT.push([o.method || 'GET', url, copy(o.params || o.body || null)]);
  if(url === '/api/owner/cash-round/detail'){
    const g = GATE, down = DOWN, src = DETAILS;
    if(g) await g;
    if(down) throw new Error('нет связи');
    const r = src[o.params.district + '|' + o.params.days];
    if(!r) throw new Error('нет ответа ' + o.params.district + '|' + o.params.days);
    return copy(r);
  }
  if(url === '/api/owner/cash-round/days'){ const g = GATE_H, src = HIST; if(g) await g; return copy(src); }
  if(url === '/api/owner/cash-round/driver') return {code: 'B4', name: o.params.name, empty: true};
  if(url === '/api/owner/cash-round/back') return BACK_ANSWER ? copy(BACK_ANSWER) : {ok: true, removed: [], days: copy(HIST).days};
  return {};
}};
/*КУСКИ*/
// ── нажатие как в браузере: обработчик элемента, затем предков (всплытие) ──
function fire(el, code, event){ return eval(code); }
async function click(el){
  if(!el) return 0;
  const ev = {target: el}, ps = [];
  for(let p = el; p; p = p.parent){ const code = p.attrs && p.attrs.onclick; if(code) ps.push(fire(p, unesc(code), ev)); }
  await Promise.all(ps);
  return ps.length;
}
const cls = e => (e && e.attrs.class) || '';
function histView(){
  return {title: EL.accTitle.textContent, sub: EL.accSub.textContent, back: ACC_BACK ? ACC_BACK.name : null, top_at: MID.scrollTop,
    crb: CRB.open, crh: CRH.open, day: CRH.day, marker: !!MID.querySelector('[data-crb]'), page: !!MID.querySelector('[data-rh-day]'),
    list: !!MID.querySelector('[data-rh]') && !MID.querySelector('[data-rh-day]'), cards: all(MID, '.rh-day').length,
    act: text(EL.accAct), foot: text(EL.accFoot),
    rows: all(MID, '.rh-row').map(r => ({id: (/crBrk\('([^']*)'\)/.exec(unesc(r.attrs.onclick || '')) || [])[1] || '', tag: r.tag,
      label: unesc(r.attrs['aria-label'] || ''), onclick: unesc(r.attrs.onclick || ''), code: T(r, '.rh-code'), name: T(r, '.rh-name strong'),
      sub: T(r, '.rh-name span'), sum: T(r, '.rh-money'), st: T(r, '.rh-st'), chevron: all(r, '.rh-more svg').map(s => s.attrs['data-i']),
      text: text(r)}))};
}
function cardView(c){
  return {cap: T(c, '.cdr-cap'), rows: all(c, '.cdr-r').map(r => [T(r, 'span'), T(r, 'b'), cls(all(r, 'b')[0])]),
    drivers: all(c, '.cdr-d').map(d => ({name: T(d, '.cdr-d-b b'), meta: T(d, '.cdr-d-b i'), sum: T(d, '.cdr-d-a'),
      dn: !!(all(d, '.cdr-d-a')[0] || {has: () => false}).has('dn'), warn: d.has('warn'), tag: d.tag, onclick: unesc(d.attrs.onclick || ''),
      chevron: all(d, 'svg').map(s => s.attrs['data-i'])})),
    items: all(c, '.cr-it').map(text), none: T(c, '.cr-noexp')};
}
function pageView(){
  const top = all(MID, '.cdr-top')[0];
  return {title: EL.accTitle.textContent, sub: EL.accSub.textContent, back: ACC_BACK ? ACC_BACK.name : null, top_at: MID.scrollTop,
    crb: CRB.open, crv: CRV.open, marker: !!MID.querySelector('[data-crb]'), sdc: EL.accOv.classList.contains('sdc'),
    act: text(EL.accAct), foot: text(EL.accFoot), loading: T(MID, '.exp-empty'), fail: all(MID, '.lf').length,
    retry: all(MID, '.lf-btn').map(b => unesc(b.attrs.onclick || '')), page: !!MID.querySelector('[data-rh-day]'),
    big: top ? all(top, '.cr-big').map(b => [T(b, 'i'), T(b, 'b'), cls(all(b, 'b')[0])]) : [], who: top ? T(top, '.cr-sub') : null,
    undo: top ? all(top, '.rh-act').map(b => [text(b), unesc(b.attrs.onclick || ''), b.attrs.type || '']) : [],
    heads: all(MID, '.cdr-day').map(h => [T(h, 'span'), T(h, 'i')]),
    cards: all(MID, '.cr-card').filter(c => !c.has('cdr-top')).map(cardView),
    buttons: all(MID, 'button').map(b => b.has('cdr-d') ? 'водитель' : text(b)), inputs: all(MID, 'input').length, text: text(MID)};
}
const sent = () => copy(SENT);
const gate = () => { let go; const p = new Promise(r => { go = r; }); return [p, go]; };
const back = () => { const f = ACC_BACK; if(f) f(); };
const row = id => all(MID, '.rh-row').find(r => unesc(r.attrs.onclick || '').includes("crBrk('" + id + "'"));
// История открыта на странице дня (по умолчанию — 3 ноября), как после нажатия на карточку дня в списке.
function openDay(day){
  CRH = Object.assign(crHistBlank(), {open: true, data: copy(HIST), day: day || F.day, page: F.today});
  CRB = {open: false, ev: null, data: null, pos: 0, at: 0};
  CRV = {open: false, name: '', day: '', page: '', data: null, back: null};
  ACC_BACK = crHistDayBack; ACCS.length = 0; GATE = GATE_H = null; DOWN = false;
  EL.accTitle.textContent = 'было'; EL.accSub.textContent = 'было'; EL.accAct.innerHTML = '<i>было</i>'; EL.accFoot.innerHTML = '<i>было</i>';
  EL.accOv.classList.add('sdc');
  crHistRender(); MID.scrollTop = 0; SENT.length = 0; TOAST.length = 0;
}
(async () => {
  const out = {};
  let p, go;
  // 1. страница дня: районы дня
  HIST = F.hist; DETAILS = F.detail;
  openDay(); out.hist = histView();
  // 2. нажатие на район B4: пока ответ идёт — и когда пришёл
  [p, go] = gate(); GATE = p; MID.scrollTop = 140;
  out.open_n = await click(row(F.b4)); GATE = null;
  out.open_wait = pageView(); out.open_sent = sent();
  go(); await settle();
  out.open = pageView(); out.open_sent2 = sent();
  // 3. водитель со страницы расклада и назад
  MID.scrollTop = 777; SENT.length = 0;
  await click(all(MID, '.cdr-d')[F.drv || 0]); await settle();
  out.drv = {title: EL.accTitle.textContent, sub: EL.accSub.textContent, back: ACC_BACK ? ACC_BACK.name : null,
    crv: {open: CRV.open, name: CRV.name, day: CRV.day}, crb: CRB.open, sent: sent(), text: text(MID), marker: !!MID.querySelector('[data-crb]')};
  SENT.length = 0; [p, go] = gate(); GATE = p;
  back(); GATE = null;
  out.drv_back_wait = pageView(); out.drv_back_sent = sent();
  go(); await settle();
  out.drv_back = pageView();
  // 4. назад — страница дня; ещё назад — список дней; ещё назад — сбор
  SENT.length = 0; back(); await settle();
  out.back = histView(); out.back_sent = sent();
  back(); await settle();
  out.back_list = histView();
  back(); await settle();
  out.back2 = {accs: ACCS.length, crh: CRH.open, crb: CRB.open};
  // 5. другой день записи: 2 ноября — B4 и там, расклад — за 2 ноября
  openDay(F.day1); MID.scrollTop = 55;
  out.day1 = histView();
  await click(row(F.b4)); await settle();
  out.day1_open = pageView(); out.day1_sent = sent();
  back(); await settle();
  out.day1_back = histView();
  // 5а. через «Расходы смены»: расклад → водитель → расходы → назад → водитель → назад → расклад → назад → день
  openDay(); MID.scrollTop = 30;
  await click(row(F.b4)); await settle();
  MID.scrollTop = 333;
  await click(all(MID, '.cdr-d')[1]); await settle();
  crDrvToExp();
  const exp = {opened: OPENED.slice(), off: DAY_OFFSET, crv: CRV.open, crb: CRB.open, text: text(MID)};
  back(); await settle();
  const again = {title: EL.accTitle.textContent, crv: {open: CRV.open, name: CRV.name, day: CRV.day}, off: DAY_OFFSET,
    back: ACC_BACK ? ACC_BACK.name : null, crvBack: CRV.back ? CRV.back.name : null};
  SENT.length = 0;
  back(); await settle();
  out.detour = {exp, again, page: pageView(), sent: sent()};
  back(); await settle();
  out.detour.hist = histView();
  // 5б. водителя открыли с карточки района (расклада нет) — назад ведёт в сбор
  openDay(); CRH.open = false; ACC_BACK = null; ACCS.length = 0; SENT.length = 0;
  await crDriver(F.drv_name, F.day); await settle();
  back(); await settle();
  out.card_drv = {accs: ACCS.length, sent: sent().map(x => x[1]), crb: CRB.open, marker: !!MID.querySelector('[data-crb]')};
  // 5в. расклад числится открытым, а водитель открыт не из него — назад всё равно в сбор
  openDay(); await click(row(F.b4)); await settle();
  ACC_BACK = function other(){}; ACCS.length = 0; SENT.length = 0;
  await crDriver(F.drv_name, F.day); await settle();
  back(); await settle();
  out.stale = {accs: ACCS.length, sent: sent().map(x => x[1]), marker: !!MID.querySelector('[data-crb]')};
  // 6. числа изменились, пока смотрели расклад
  HIST = F.hist; openDay(); DETAILS = F.detail2; HIST = F.hist2; MID.scrollTop = 90;
  await click(row(F.b4)); await settle();
  out.changed_page = pageView();
  SENT.length = 0; [p, go] = gate(); GATE_H = p;
  back(); GATE_H = null;
  out.changed_wait = histView(); out.changed_sent = sent();
  go(); await settle();
  out.changed = histView();
  //    …и тихое перечитывание истории не затирает расклад, открытый снова
  HIST = F.hist; openDay(); DETAILS = F.detail2; HIST = F.hist2;
  await click(row(F.b4)); await settle();
  [p, go] = gate(); GATE_H = p; back(); GATE_H = null;
  await click(row(F.b4)); await settle();
  go(); await settle();
  out.fresh_over = pageView();
  DETAILS = F.detail; HIST = F.hist;
  // 6а. разошлись только чаевые: в шапке — чаевые расклада, история перечитывается
  openDay(); DETAILS = F.detail_tips;
  await click(row(F.b4)); await settle();
  const tp = pageView();
  SENT.length = 0; back(); await settle();
  out.tips_only = {big: tp.big, sent: sent()};
  DETAILS = F.detail;
  // 6б. перечитывание и «Вернуть выручку»: ответ перечитывания, пришедший после ответа возврата, его не подменяет
  const row4 = () => { const r = row(F.b4); return r ? {sum: T(r, '.rh-money'), st: T(r, '.rh-st'), sub: T(r, '.rh-name span')} : null; };
  openDay(); DETAILS = F.detail2; HIST = F.hist2; BACK_ANSWER = F.hist_undone;
  await click(row(F.b4)); await settle();
  [p, go] = gate(); GATE_H = p; back(); GATE_H = null;           // перечитывание ушло и ждёт ответа
  await click(row(F.b4)); await settle();                         // снова расклад
  await click(all(MID, '.rh-act')[0]); await settle();           // «Вернуть выручку»: ответ возврата пришёл раньше
  const undone = row4();
  go(); await settle();                                           // ответ перечитывания — старее ответа возврата
  out.fresh_undo = {undone, after: row4(), title: EL.accTitle.textContent};
  BACK_ANSWER = null; DETAILS = F.detail; HIST = F.hist;
  // 7. «Вернуть выручку» на странице расклада
  openDay(); MID.scrollTop = 20;
  await click(row(F.b4)); await settle();
  SENT.length = 0; TOAST.length = 0; ASK.length = 0; BACK_ANSWER = F.hist_undone;
  out.undo_n = await click(all(MID, '.rh-act')[0]); await settle();
  out.undo = Object.assign(histView(), {sent: sent(), toast: TOAST.slice(), ask: ASK.slice()});
  BACK_ANSWER = null;
  // 8. когда расклад не открывается
  const ign = {};
  const idle = () => ({sent: sent(), crb: CRB.open, marker: !!MID.querySelector('[data-crb]'), title: EL.accTitle.textContent});
  openDay(); crBrk('нет-такого'); await settle(); ign.unknown = idle();
  openDay(); crBrk(F.b1); await settle(); ign.absent = idle();
  openDay(); CRH.busy = true; await click(row(F.b4)); await settle(); ign.busy = idle();
  openDay(); { const r0 = row(F.b4); CRH.day = ''; await click(r0); await settle(); } ign.list = idle();
  openDay(); { const r0 = row(F.b4); CRH.open = false; await click(r0); await settle(); } ign.closed = idle();
  out.ign = ign;
  // 9. ответ опоздал: ушли назад раньше, чем он пришёл
  openDay(); [p, go] = gate(); GATE = p; MID.scrollTop = 60;
  await click(row(F.b4)); GATE = null;
  back(); await settle();
  const before = histView();
  go(); await settle();
  out.late = {before, after: histView()};
  //    …и ответ первого района пришёл, когда открыт другой
  openDay(); [p, go] = gate(); GATE = p;
  await click(row(F.b4)); GATE = null;
  back(); await settle();
  await click(row(F.b3)); await settle();
  go(); await settle();
  out.late2 = pageView();
  // 9а. запрос упал, когда уже ушли назад: страница дня не тронута
  openDay(); [p, go] = gate(); GATE = p; DOWN = true; MID.scrollTop = 45;
  await click(row(F.b4)); GATE = null; DOWN = false;
  back(); await settle();
  go(); await settle();
  out.late_fail = Object.assign(histView(), {fail: all(MID, '.lf').length});
  // 9б. ушли в другой раздел, пока шёл запрос: ни ответ, ни сбой его не трогают
  openDay(); [p, go] = gate(); GATE = p;
  await click(row(F.b4)); GATE = null;
  accOpen('other');
  go(); await settle();
  out.late_other = {text: text(MID), marker: !!MID.querySelector('[data-crb]'), title: EL.accTitle.textContent};
  openDay(); [p, go] = gate(); GATE = p; DOWN = true;
  await click(row(F.b4)); GATE = null; DOWN = false;
  accOpen('other');
  go(); await settle();
  out.late_other_fail = {text: text(MID), fail: all(MID, '.lf').length};
  // 9в. истории под страницей уже нет (закрыта или без данных) — назад ведёт в сбор
  out.no_hist = [];
  for(const lose of [() => { CRH.open = false; }, () => { CRH.data = null; }]){
    openDay(); await click(row(F.b4)); await settle();
    lose(); ACCS.length = 0;
    back(); await settle();
    out.no_hist.push({accs: ACCS.length, crb: CRB.open, title: EL.accTitle.textContent});
  }
  // 10. не загрузилось; повтор; обновление не прошло при показанном раскладе
  openDay(); DOWN = true;
  await click(row(F.b4)); await settle(); DOWN = false;
  out.fail = pageView();
  await click(all(MID, '.lf-btn')[0]); await settle();
  out.fail_retry = pageView();
  MID.scrollTop = 222;
  await click(all(MID, '.cdr-d')[0]); await settle();
  DOWN = true; back(); await settle(); DOWN = false;
  out.fail_cached = pageView();
  // 11. другой район дня (B3); возвращённый район (B2)
  openDay(); await click(row(F.b3)); await settle(); out.one = pageView();
  openDay(); await click(row(F.b2)); await settle(); out.returned = pageView();
  // 11а. выручка в минусе — красным: в шапке, в расчёте и у водителя; прочерк вместо имени не показываем
  HIST = copy(F.hist);
  { const x = HIST.days.find(d => d.day === F.day); const r = x && x.districts.find(k => k.id === F.b4); if(r) r.by = '—'; }
  openDay(); DETAILS = F.detail_neg;
  await click(row(F.b4)); await settle();
  out.neg = Object.assign(pageView(), {heads_dn: all(MID, '.cdr-day i').map(i => i.has('dn'))});
  DETAILS = F.detail; HIST = F.hist;
  // 12. слова сверки водителя — рядом с карточкой района
  out.words = (F.rows || []).map(r => {
    BODY.innerHTML = crBrkRow(r, F.day); const a = all(BODY, '.cdr-d')[0];
    const mine = {meta: T(a, '.cdr-d-b i'), sum: T(a, '.cdr-d-a'), warn: a.has('warn'), dn: all(a, '.cdr-d-a')[0].has('dn'), onclick: unesc(a.attrs.onclick || '')};
    BODY.innerHTML = sdcDriver(r, F.day); const b = all(BODY, '.sc-driver')[0];
    const card = {meta: all(b, '.sc-driver-meta span').map(text), notes: all(b, '.sc-driver-notes span').map(text),
      sum: T(b, '.sc-driver-money strong'), warn: b.has('sc-driver-attention'), onclick: unesc(A(b, '.sc-driver-link', 'onclick'))};
    return {name: r.name, mine, card};
  });
  // 13. «Расчёт выручки» — рядом с расчётом на карточке района
  out.calc = (F.calc_days || []).map(d => {
    BODY.innerHTML = sdcCalc({id: 'x'}, d);
    const card = all(BODY, 'dl div').map(r => [T(r, 'dt'), T(r, 'dd')]);
    BODY.innerHTML = crBrkDay(d, false);
    const c = all(BODY, '.cr-card').find(k => (T(k, '.cdr-cap') || '').startsWith('Расчёт'));
    return {card, mine: c ? all(c, '.cdr-r').map(r => [T(r, 'span'), T(r, 'b')]) : null};
  });
  // 14. «сдали по факту» и подтверждённое оператором — все случаи
  out.fact = (F.fact_days || []).map(d => {
    BODY.innerHTML = crBrkDay(d, false);
    const cs = all(BODY, '.cr-card').map(cardView);
    const v = cs.find(k => (k.cap || '').startsWith('Водители'));
    return {caps: cs.map(k => k.cap), rows: v ? v.rows : null, icon: v ? all(BODY, '.cdr-r svg').map(s => s.attrs['data-ic']) : []};
  });
  out.many = (() => { BODY.innerHTML = crBrkDay((F.calc_days || [{}])[0], true); return all(BODY, '.cdr-day').length; })();
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stdout.write(JSON.stringify({error: String(e && e.stack || e)})); });
"""

КУСКИ = None
НУЖНЫ = [("line", "function escS(s){"), ("fn", "function pluralize(n, one, few, many){"), ("const", "const _dayName = d => {"),
         ("fn", "function _utcDate(iso){"), ("const", "const _hm = iso => {"), ("const", "const _tsMs = x => {"),
         ("line", "const _slDay = "), ("line", "function _setText(id, txt){"), ("line", "function sdcMoney(v){"),
         ("line", "function sdcAed(v, cls){"), ("fn", "function sdcDriver(r, day){"), ("fn", "function sdcCalc(x, dd){"),
         ("arr", "const MONTHS_GEN = "), ("arr", "const ACC_WDF = "), ("fn", "function fbFmt(n){"), ("fn", "function fbDayT(day){"),
         ("fn", "function sfyDayLabel(day){"),
         ("fn", "function crHistBlank(){"), ("line", "let CRH = "), ("fn", "function crHistOn(){"), ("fn", "function crHistBack(){"),
         ("line", "function crHistDay(day){"), ("fn", "function crHistWd(day){"), ("fn", "function crHistHead(){"),
         ("fn", "function crHistRender(){"), ("line", "const RH_MON = "), ("fn", "function crHistDistSt(s){"), ("fn", "function crHistCard(x){"),
         ("fn", "function crHistOpen(day){"), ("fn", "function crHistDayBack(){"), ("line", "function crHistWhen(iso){"),
         ("line", "function crHistWho(v){"), ("fn", "function crHistDays(days){"), ("fn", "function crHistDayHtml(x){"), ("fn", "function crHistDRow(r){"),
         ("fn", "function crHistDistHtml(x){"), ("fn", "async function crHistUndo(){"),
         ("line", "let CRB = "), ("fn", "function crBrk(id){"),
         ("fn", "function crBrkOn(e){"), ("fn", "async function crBrkLoad(){"), ("fn", "function crBrkBack(){"),
         ("fn", "async function crHistFresh(){"), ("fn", "function crBrkDrv(name, day){"), ("fn", "function crBrkRender(){"),
         ("fn", "function crBrkDay(d, many){"), ("fn", "function crBrkRow(r, day){"), ("fn", "function crItem(e){"),
         ("line", "let CRV = "), ("line", "function crDrvDay(day){"), ("fn", "async function crDriver(name, day, back){"),
         ("fn", "function crDriverBack(){"), ("fn", "function crDrvToExp(){")]


def куски():
    global КУСКИ
    if КУСКИ is None:
        src = open(PAGE, encoding="utf-8").read()
        взять = {"line": _line, "fn": _fn, "const": _const, "arr": _arr}
        части = {head: взять[как](src, head) for как, head in НУЖНЫ}
        нет = [k for k, v in части.items() if not v]
        eq("функции истории и страницы расклада найдены на странице", нет, [])
        КУСКИ = "" if нет else "\n".join(части.values())
    return КУСКИ


def страница(**F):
    """Исполнить страницу на настоящих ответах сервера; вернуть всё, что она нарисовала и послала."""
    код = куски()
    if not код:
        return {}
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "page.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", код))
        json.dump(F, open(fx, "w", encoding="utf-8"), ensure_ascii=False, default=str)
        p = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=90)
    try:
        r = json.loads(p.stdout)
    except Exception:
        r = {"error": (p.stderr or p.stdout)[-900:]}
    if r.get("error"):
        eq("страница исполнилась", r.get("error"), None)
        return {}
    return r


def _строка(**kw):
    """Строка водителя, как её отдаёт сервер (cash_driver.rows), с названными отличиями."""
    return {"name": "", "trainee": False, "mentor": "", "cash": None, "cash_app": 0, "diff": None, "ok": 0, "confirmed": False,
            "confirmed_at": "", "op_fact": None, "op_gap": None, "op_fact_by": "", "op_fact_at": "", "fixes": [], "fix_open": 0,
            "mismatch": False, "alert": False, "started": False, "orders": 0, "exp_pending": 0, "shift": "closed", "working": True, **kw}


СТРОКИ = [
    _строка(name="Сошлось сам", cash=500, cash_app=500, diff=0, ok=3, started=True, orders=2),
    _строка(name="Оператор — сошлось", cash=480, cash_app=500, diff=-20, ok=1, started=True, op_fact=500, op_gap=0, orders=1),
    _строка(name="Оператор — с разницей", cash=480, cash_app=500, diff=-20, ok=1, started=True, op_fact=480, op_gap=-20, orders=5),
    _строка(name="Ждёт оператора", cash=450, cash_app=500, diff=-50, ok=1, started=True, mismatch=True, orders=3, fix_open=2),
    _строка(name="Сверил два", cash=450, cash_app=500, diff=-50, ok=2, started=True, orders=11),
    _строка(name="Насчитал", cash=450, cash_app=500, diff=-50, ok=0, started=True, orders=21, fix_open=1),
    _строка(name="Считает", cash_app=500, started=True, orders=4, exp_pending=1),
    _строка(name="Не сверял", cash_app=-120, orders=0),
    _строка(name="Без счёта заказов", cash_app=75, orders=None, fix_open=5),
]
УЧЕНИК = _строка(name="Ученик", trainee=True, mentor="Наставник", cash_app=-40, orders=None)


def _день(**kw):
    return {"day": D2, "net": 420, "tips": 30, "hand": 500, "cash": 530, "spend": 80, "spend_card": 0, "spend_pending": 0,
            "debt": 0, "debt_n": 0, "fx": [], "orders": 2, "items": [], "rows": [_строка(name="Один", cash_app=500, orders=2)],
            "fact": None, "fact_at": "", "op": None, **kw}


ФАКТЫ = [  # (что на входе, какие строки под водителями)
    (_день(fact=500), [["Сдали по факту", "500 AED", ""], ["Разница", "сошлось", "ok"]]),
    (_день(fact=620), [["Сдали по факту", "620 AED", ""], ["Сверх", "+120 AED", "gold"]]),
    (_день(fact=430), [["Сдали по факту", "430 AED", ""], ["Остаток", "70 AED", "dn"]]),
    (_день(op=0), [["Оператор подтвердил", "сошлось", "ok"]]),
    (_день(op=-30), [["Оператор подтвердил", "остаток 30 AED", "dn"]]),
    (_день(op=45), [["Оператор подтвердил", "+45 AED", "gold"]]),
    (_день(fact=430, op=-30), [["Сдали по факту", "430 AED", ""], ["Остаток", "70 AED", "dn"]]),
    (_день(), []),
    (_день(hand=None, fact=480), [["Сдали по факту", "480 AED", ""], ["Остаток", "20 AED", "dn"]]),
    (_день(rows=[], hand=0, fact=100), [["Сдали по факту", "100 AED", ""], ["Сверх", "+100 AED", "gold"]]),
    (_день(fact=0, hand=0, rows=[_строка(name="Ноль", cash_app=0)]), [["Сдали по факту", "0 AED", ""], ["Разница", "сошлось", "ok"]]),
    (_день(hand=510, fact=510), [["Сдали по факту", "510 AED", ""], ["Разница", "сошлось", "ok"]]),   # счёт сервера разошёлся со строками (500)
    (_день(fact=0), [["Сдали по факту", "0 AED", ""], ["Остаток", "500 AED", "dn"]]),
]
БЕЗ_ВОДИТЕЛЕЙ = _день(rows=[], hand=0)


async def main():
    await расставить()
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}

        async def get(p, **q):
            r = await cl.get(p, params=q, headers=H)
            return r.status, await тело(r)

        async def post(p, b):
            r = await cl.post(p, json=b, headers=H)
            return r.status, await тело(r)

        async def история():
            return (await get(HIST, days=30, kind="cash"))[1]

        async def расклад(район, *дни):
            return await get(DETAIL, district=район, days=",".join(дни))

        рн = lambda cr, oid: next((x for x in cr.get("districts") or [] if x["id"] == oid), {"carry": []})
        запись = lambda h, oid, kind="got": next((e for e in h.get("events") or [] if e["district"] == oid and e["kind"] == kind), {})
        числа = lambda d: {k: d.get(k) for k in ("cash", "tips", "spend", "spend_card", "spend_pending", "net", "hand", "orders",
                                                 "debt", "debt_n")}
        с4 = {D1: свой_счёт(D1, B4), D2: свой_счёт(D2, B4)}
        всего4 = (с4[D1]["net"] + с4[D2]["net"], с4[D1]["tips"] + с4[D2]["tips"])

        print("── А. Расклад записи = строка истории = карточка района до «Получил» ──")
        st, _ = await post(FACT, {"day": D2, "district": B4, "fact": с4[D2]["hand"] - 100, "page": СЕГОДНЯ})
        cr1 = (await get(ROUND, day=СЕГОДНЯ))[1]
        карточка = {c["day"]: c for c in рн(cr1, B4)["carry"]}
        eq("до сбора: на карточке B4 два дня к получению, «сдали по факту» вписано ручкой",
           (st, sorted(карточка), dig(карточка, D2, "fact")), (200, [D1, D2], с4[D2]["hand"] - 100))
        коды = [(await post(MARK, {"day": СЕГОДНЯ, "item": f"cash:{oid}", "done": True}))[0] for oid in (B2, B3, B4)]
        eq("«Получил» по трём районам — ручка приняла", коды, [200, 200, 200])
        h1 = await история()
        e4, e3, e2 = запись(h1, B4), запись(h1, B3), запись(h1, B2)
        eq("история: запись «Получил» B4 — оба дня, выручка и чаевые по своему счёту",
           ([d["day"] for d in e4.get("days") or []], e4.get("net"), e4.get("tips"), e4.get("active")), ([D1, D2], *всего4, True))
        eq("свой счёт: 4 690 + 3 830 = 8 520, чаевые 40 + 60 (питание 80)", (MEAL, с4[D1]["net"], с4[D2]["net"], *всего4), (80, 4690, 3830, 8520, 100))
        до_первого = await слепок()
        st, det = await расклад(B4, D1, D2)
        eq("первый же запрос расклада в базу ничего не пишет", await слепок() == до_первого, True)
        дни = {d["day"]: d for d in det.get("days") or []}
        eq("«сдают» по счёту сервера — ровно сумма «Сдал» водителей дня",
           [(d.get("hand"), sum(x["cash_app"] for x in d.get("rows") or [])) for d in det.get("days") or []],
           [(с4[D2]["hand"] , с4[D2]["hand"]), (с4[D1]["hand"], с4[D1]["hand"])])
        eq("расклад: ручка отвечает, район — кодом и названием",
           (st, det.get("district"), det.get("code"), det.get("name")), (200, B4, own.OFFICE_CODES[B4], own.OFFICE_NAMES[B4]))
        eq("расклад: дни — новые первыми", [d["day"] for d in det.get("days") or []], [D2, D1])
        eq("расклад: итог — число строки истории", (det.get("net"), det.get("tips")), (e4.get("net"), e4.get("tips")))
        eq("расклад: итог — по своему счёту", (det.get("net"), det.get("tips")), всего4)
        eq("расклад: по дням те же выручка, чаевые и факт, что в строке истории",
           sorted((d["day"], d["net"], d["tips"], d["fact"]) for d in det.get("days") or []),
           sorted((d["day"], d["net"], d["tips"], d["fact"]) for d in e4.get("days") or []))
        поля = ("net", "tips", "hand", "cash", "spend", "orders", "fact", "fact_at")
        eq("расклад: у каждого дня те же числа, что стояли на карточке района до «Получил»",
           {d: {k: dig(дни, d, k) for k in поля} for d in (D1, D2)}, {d: {k: dig(карточка, d, k) for k in поля} for d in (D1, D2)})
        eq("расклад: водители дня — те же строки, что на карточке района до «Получил»",
           {d: dig(дни, d, "rows") for d in (D1, D2)}, {d: dig(карточка, d, "recon") for d in (D1, D2)})
        for d in (D1, D2):
            eq(f"свой счёт, {день_словом(d)}: наличные, чаевые, расход, безнал, ждут, выручка, сдают, заказов",
               числа(дни.get(d) or {}), {k: с4[d][k] for k in числа({})})
        eq("сколько кто сдал — по своему счёту (А: 3 060 и 1 970, Б: 1 670 и 1 920)",
           {d: [(r["name"], r["cash_app"]) for r in dig(дни, d, "rows") or []] for d in (D1, D2)},
           {D1: [(А, 3060), (Б, 1670)], D2: [(А, 1970), (Б, 1920)]})
        eq("сколько кто сдал — второй счёт сходится с набранным от руки", {d: с4[d]["rows"] for d in (D1, D2)},
           {D1: [(А, 3060), (Б, 1670)], D2: [(А, 1970), (Б, 1920)]})
        eq("каждый день: сумма строк водителей = «сдают» района",
           [sum(r["cash_app"] for r in d["rows"]) for d in det.get("days") or []], [d["hand"] for d in det.get("days") or []])
        eq("каждый день: выручка = наличные − чаевые − расход за смену",
           [d["net"] for d in det.get("days") or []], [d["cash"] - d["tips"] - d["spend"] for d in det.get("days") or []])
        eq("расходы дня строками: питание первым, дальше по времени — со статусом",
           {d: [(i["kind"], i["amount"], i["status"]) for i in dig(дни, d, "items") or []] for d in (D1, D2)},
           {d: с4[d]["items"] for d in (D1, D2)})
        eq("расходы: чем платили и чек — как внесено",
           [(i["id"], i.get("pay"), i["photo"], i["note"]) for d in (D1, D2) for i in dig(дни, d, "items") or [] if i["id"]],
           [("x1", "cash", True, "ENOC"), ("x2", "cash", False, "у Dusit"), ("x3", "card", True, ""),
            ("x4", "cash", True, "ADNOC"), ("x5", "card", False, "Salik")])
        eq("«сдали по факту»: у 3 ноября — вписанное, с временем; у 2 ноября — нет",
           (dig(дни, D2, "fact"), bool(dig(дни, D2, "fact_at")), dig(дни, D1, "fact"), dig(дни, D1, "fact_at")), (3790, True, None, ""))
        eq("ответ: только названные поля — ни id нажавшего, ни чужих отметок",
           (sorted(det), sorted(dig(дни, D2) or {})),
           (["code", "days", "district", "name", "net", "tips"],
            ["cash", "day", "debt", "debt_n", "fact", "fact_at", "fx", "hand", "items", "net", "op", "orders", "rows", "spend",
             "spend_card", "spend_pending", "tips"]))

        print("── Б. Только чтение ─────────────────────────────────────────────")
        было = await слепок()
        for _ in range(3):
            await расклад(B4, D1, D2)
        await расклад(B3, D2); await расклад(B4, СЕГОДНЯ)
        eq("пять запросов расклада — в базе не изменилось ничего", await слепок() == было, True)
        h1b = await история()
        eq("запись истории после просмотра та же: держит оба дня, суммы те же",
           (запись(h1b, B4).get("left"), запись(h1b, B4).get("active"), запись(h1b, B4).get("net")), ([D1, D2], True, e4.get("net")))

        print("── В. «Вернуть»: в перенос района встаёт то же, что показывал расклад ──")
        st, det2 = await расклад(B2, D2)
        b2 = свой_счёт(D2, B2)
        eq("расклад B2 до возврата — по своему счёту (800, питания нет: записи дня у водителя нет)",
           (st, det2.get("net"), числа(dig(det2, "days", 0) or {})), (200, 800, {k: b2[k] for k in числа({})}))
        st, r = await post(BACK, {"district": B2, "page": e2.get("page"), "days": e2.get("left"), "window": 30})
        eq("«Вернуть» B2 — ручка вернула день", (st, r.get("removed")), (200, [D2]))
        h2 = await история()
        e2b = запись(h2, B2)
        eq("история: «Получил» B2 больше не держит день, рядом «Вернул»",
           (e2b.get("active"), e2b.get("left"), bool(запись(h2, B2, "back"))), (False, [], True))
        cr2 = (await get(ROUND, day=СЕГОДНЯ))[1]
        c2 = next((c for c in рн(cr2, B2)["carry"] if c["day"] == D2), {})
        st, det2b = await расклад(B2, D2)
        eq("расклад возвращённой записи открывается и не изменился", (st, det2b), (200, det2))
        eq("после возврата день B2 снова в переносе района на странице сбора — те же числа и те же водители, что в раскладе",
           ({k: c2.get(k) for k in поля}, c2.get("recon")),
           ({k: dig(det2, "days", 0, k) for k in поля}, dig(det2, "days", 0, "rows")))
        st, det3 = await расклад(B3, D2)
        b3 = свой_счёт(D2, B3)
        eq("расклад B3 — один день, четыре заказа одного водителя (два наличными, один долларами, один в долг), расходов нет",
           (st, det3.get("net"), числа(dig(det3, "days", 0) or {}), dig(det3, "days", 0, "items"),
            [(x["name"], x["cash_app"]) for x in dig(det3, "days", 0, "rows") or []]),
           (200, 2807, {k: b3[k] for k in числа({})}, [], [(В, 2440)]))
        eq("свой счёт B3: наличные 2 807 (из них 367 — сто долларов), выручка 2 807, сдают без валюты 2 440, в долг 300 одним заказом",
           (b3["cash"], b3["net"], b3["hand"], b3["debt"], b3["debt_n"], b3["orders"]), (2807, 2807, 2440, 300, 1, 4))
        eq("валюта дня — кодом, знаком, суммой и дирхамами по курсу заказа",
           [(f.get("code"), f.get("sym"), f.get("amount"), f.get("aed")) for f in dig(det3, "days", 0, "fx") or []], b3["fx"])

        print("── Г. Числа «на сейчас», как в истории ──────────────────────────")
        # снимок для страницы: всё собрано, B2 возвращён, расходов после сбора ещё не было
        М1 = {"hist": h2, "detail": {f"{B4}|{D1},{D2}": det, f"{B3}|{D2}": det3, f"{B2}|{D2}": det2b}, "cr": cr2}
        # «История выручки» по дням в тот же момент и расклады района за день — то, что откроет страница дня (с 19 дек 2026)
        _, дн1 = await get(DAYS, days=30)
        _, d42 = await расклад(B4, D2)
        _, d41 = await расклад(B4, D1)
        М1.update(days=дн1, detail_day={f"{B4}|{D2}": d42, f"{B4}|{D1}": d41, f"{B3}|{D2}": det3, f"{B2}|{D2}": det2b})
        по_дню = {x["day"]: x for x in дн1.get("days") or []}
        рн_дня = lambda день, oid: next((r for r in dig(по_дню, день, "districts") or [] if r["id"] == oid), {})
        eq("история по дням: 3 ноября — B2 вернули, B3 и B4 получены (со страницы 4 ноября); 2 ноября — B4 получен тем же нажатием",
           ([(r["id"], r["state"], r["page"], bool(r["at"]), bool(r["back_at"])) for r in dig(по_дню, D2, "districts") or []],
            [(r["id"], r["state"], r["page"]) for r in dig(по_дню, D1, "districts") or []]),
           ([(B2, "wait", "", False, True), (B3, "got", СЕГОДНЯ, True, False), (B4, "got", СЕГОДНЯ, True, False)], [(B4, "got", СЕГОДНЯ)]))
        eq("история по дням: выручка и чаевые района за день — те же, что у его расклада за этот день",
           [(рн_дня(день, oid).get("net"), рн_дня(день, oid).get("tips")) for день, oid in ((D2, B4), (D1, B4), (D2, B3), (D2, B2))],
           [(x.get("net"), x.get("tips")) for x in (d42, d41, det3, det2b)])
        eq("история по дням: день — сумма полученного и неполученного, районы — сколько получено из скольких",
           [(dig(по_дню, день, "net"), dig(по_дню, день, "got"), dig(по_дню, день, "need")) for день in (D2, D1)],
           [(d42["net"] + det3["net"] + det2b["net"], 2, 3), (d41["net"], 1, 1)])
        eq("история по дням: когда и кто — нажатие журнала; у возвращённого — когда и кто вернул",
           (рн_дня(D2, B4).get("by"), рн_дня(D2, B4).get("at") == запись(h2, B4).get("at"), рн_дня(D2, B2).get("back_by"),
            рн_дня(D2, B2).get("back_at") == запись(h2, B2, "back").get("at")), ("Старший", True, "Старший", True))
        # после сбора водитель внёс расход наличными — ждёт согласования
        await db.add_driver_expense(D2, Б, {"id": "p1", "amount": 45, "comment": "", "kind": "parking", "kind_t": "Парковка",
                                            "status": "pending", "pay": "cash", "at": f"{D2}T15:00:00+00:00"})
        позже = {**СМЕНЫ, (D2, Б): СМЕНЫ[(D2, Б)] + [расход("p1", 45, "parking", "Парковка", "pending", "cash", "", "15:00")]}
        п = свой_счёт(D2, B4, позже)
        метка_до = dict((await db.checklist_many([D2])).get(D2, {}).get(f"cashfact:{B4}") or {})
        было = await слепок()
        st, detP = await расклад(B4, D1, D2)
        dP = dig(detP, "days", 0) or {}
        eq("расход ждёт согласования: «ждут» 45, сдают на 45 меньше, выручка та же — по своему счёту",
           (числа(dP), [(x["name"], x["cash_app"], x["exp_pending"]) for x in dP.get("rows") or []]),
           ({k: п[k] for k in числа({})}, [(А, 1970, 0), (Б, 1875, 1)]))
        eq("свой счёт: ждут 45, сдают 3 845, выручка 3 830", (п["spend_pending"], п["hand"], п["net"]), (45, 3845, 3830))
        eq("устаревшую разницу факта расклад не переписывает (её освежает страница сбора) — база не тронута",
           (await слепок() == было, метка_до.get("gap"), dP.get("fact"), dP.get("hand")), (True, -100, 3790, 3845))
        hP = await история()
        eq("в тот же момент строка истории и расклад говорят одно число", (запись(hP, B4).get("net"), запись(hP, B4).get("tips")), (detP.get("net"), detP.get("tips")))
        # расход согласовали
        await db._db.driver_days.update_one({"day": D2, "driver": Б, "extras.id": "p1"}, {"$set": {"extras.$.status": "approved"}})
        согл = {**СМЕНЫ, (D2, Б): СМЕНЫ[(D2, Б)] + [расход("p1", 45, "parking", "Парковка", "approved", "cash", "", "15:00")]}
        с = свой_счёт(D2, B4, согл)
        st, detA = await расклад(B4, D1, D2)
        hA = await история()
        _, днA = await get(DAYS, days=30)
        _, d42a = await расклад(B4, D2)
        М1.update(days_a=днA, det4_2a=d42a)
        eq("расход согласовали: расход за смену +45, выручка −45 — по своему счёту",
           (числа(dig(detA, "days", 0) or {}), detA.get("net")), ({k: с[k] for k in числа({})}, с4[D1]["net"] + с["net"]))
        eq("свой счёт: выручка дня 3 785, итог записи 8 475", (с["net"], с4[D1]["net"] + с["net"]), (3785, 8475))
        eq("и снова строка истории = расклад", (запись(hA, B4).get("net"), запись(hA, B4).get("tips")), (detA.get("net"), detA.get("tips")))
        # оператор подтвердил наличные водителя Б за 2 ноября (у дня нет «сдали по факту»)
        await db.recon_put(D1, Б, {"district": B4, "cash": 1660, "ok": [1], "op_fact": 1650, "op_gap": -20,
                                   "op_fact_by": ОПЕР, "op_fact_at": f"{D1}T17:00:00+00:00"})
        st, detO = await расклад(B4, D1, D2)
        оО = {d["day"]: d for d in detO.get("days") or []}
        звезда = await shift_recon.star_rows(D1, list((await _все_заказы()).values()), (await db.checklist_many([D1])).get(D1) or {})
        eq("оператор подтвердил: разница дня −20 — то же число, что считает страница сбора",
           (dig(оО, D1, "op"), dig(оО, D1, "fact"), dig(звезда, B4, "op_gap"), dig(звезда, B4, "op_n")), (-20, None, -20, 1))
        eq("…а сам водитель насчитал иначе (−10): в разницу дня идёт подтверждённое оператором, не его сверка",
           [(x["name"], x.get("diff"), x.get("op_gap")) for x in dig(оО, D1, "rows") or [] if x["name"] == Б], [(Б, -10, -20)])
        eq("у дня без подтверждений оператора разницы нет", dig(оО, D2, "op"), None)

        print("── Д. Ручка: отказы и края ──────────────────────────────────────")
        r = await cl.get(DETAIL, params={"district": B4, "days": D1})
        eq("без подписи — отказ", r.status in (401, 403), True)
        r = await cl.post(DETAIL, json={"district": B4, "days": D1}, headers=H)
        eq("записью (POST) ручка не отвечает", r.status, 405)
        st, e = await get(DETAIL, district="нет-такого", days=D1)
        eq("чужой район — 400", (st, e.get("error")), (400, "bad_district"))
        st, e = await get(DETAIL, days=D1)
        eq("без района — 400", (st, e.get("error")), (400, "bad_district"))
        st, e = await get(DETAIL, district=B4)
        eq("без дней — 400", (st, e.get("error")), (400, "bad_args"))
        st, e = await get(DETAIL, district=B4, days=" , ")
        eq("одни запятые — 400", (st, e.get("error")), (400, "bad_args"))
        st, e = await get(DETAIL, district=B4, days=f"{D1},вчера")
        eq("кривой день — 400", (st, e.get("error")), (400, "bad_day"))
        st, e = await get(DETAIL, district=B4, days="2026-13-40")
        eq("несуществующая дата — 400", (st, e.get("error")), (400, "bad_day"))
        много = ",".join(f"2026-0{m}-{d:02d}" for m in (8, 9) for d in range(1, 18))
        st, e = await get(DETAIL, district=B4, days=много)
        eq(f"дней больше окна переноса ({own.CASH_CARRY_MAX + 1}) — 400", (len(много.split(",")), st, e.get("error")), (34, 400, "bad_args"))
        больше = ",".join((date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(own.CASH_CARRY_MAX + 2))
        st, e = await get(DETAIL, district=B4, days=больше)
        eq("на день больше окна переноса — 400", (len(больше.split(",")), st, e.get("error")), (33, 400, "bad_args"))
        ровно = ",".join((date(2026, 9, 1) + timedelta(days=i)).isoformat() for i in range(own.CASH_CARRY_MAX + 1))
        st, e = await get(DETAIL, district=B4, days=ровно)
        eq("ровно окно переноса — принято (дней без денег в ответе нет)", (len(ровно.split(",")), st, e.get("days"), e.get("net")), (32, 200, [], 0))
        st, e = await get(DETAIL, district=B4, days=f"{D1},{D1}, {D1}")
        eq("один день трижды — один блок", (st, [d["day"] for d in e.get("days") or []], e.get("net")), (200, [D1], с4[D1]["net"]))
        st, e = await get(DETAIL, district=B4, days=",".join([D1] * 40))
        eq("один день сорок раз — тоже один блок: окно считает разные дни", (st, [d["day"] for d in e.get("days") or []]), (200, [D1]))
        st, e = await get(DETAIL, district=B4, days=D2)
        eq("один день из двух — только его числа", (st, [d["day"] for d in e.get("days") or []], e.get("net"), e.get("tips")), (200, [D2], с["net"], с["tips"]))
        st, e = await get(DETAIL, district=B4, days=f"{СЕГОДНЯ},{D2}")
        eq("день, когда у района ничего не было, в расклад не идёт", (st, [d["day"] for d in e.get("days") or []]), (200, [D2]))
        st, e = await get(DETAIL, district=B4, days=f"{D1},{СЕГОДНЯ}")
        eq("дни не подряд: заказы берутся с самого раннего дня", (st, [d["day"] for d in e.get("days") or []], e.get("net")), (200, [D1], с4[D1]["net"]))
        st, e = await get(DETAIL, district=B1, days=f"{D1},{D2}")
        eq("район без заказов в эти дни — пустой расклад, нули", (st, e.get("days"), e.get("net"), e.get("tips"), e.get("code")), (200, [], 0, 0, own.OFFICE_CODES[B1]))
        eq("чужой район в расклад не попадает: у B3 нет водителей B4", [x["name"] for x in dig(det3, "days", 0, "rows") or []], [В])

    print("── Е. Страница дня «Истории выручки»: районы ──────────────────────")
    дн, днA = М1["days"], М1["days_a"]
    def рд(ответ, день, oid):
        x = next((d for d in ответ.get("days") or [] if d["day"] == день), {})
        r = next((k for k in x.get("districts") or [] if k["id"] == oid), {})
        return {**r, "day": день} if r else {}
    r4, r3, r2, r4_1 = рд(дн, D2, B4), рд(дн, D2, B3), рд(дн, D2, B2), рд(дн, D1, B4)
    det4_2, det4_1 = М1["detail_day"][f"{B4}|{D2}"], М1["detail_day"][f"{B4}|{D1}"]
    calc_days = [dig(det, "days", 0), dig(det, "days", 1), dig(detP, "days", 0),
                 _день(orders=1, cash=100, tips=0, spend=180, net=-80, spend_pending=20, debt=300, debt_n=2, spend_card=15),
                 _день(orders=21, cash=0, tips=0, spend=0, net=0), dig(det3, "days", 0)]
    чай = copy.deepcopy(det4_2); чай["tips"] = (чай.get("tips") or 0) + 15                  # выручка та же, чаевые другие
    if чай.get("days"):
        чай["days"][0]["tips"] += 15
    минус = {"district": B4, "code": own.OFFICE_CODES[B4], "name": own.OFFICE_NAMES[B4], "net": -80, "tips": 0, "days": [
        _день(day=D2, net=-80, tips=0, cash=100, spend=180, hand=-80, orders=1, rows=[_строка(name="Минус", cash_app=-80, orders=1)])]}
    # ответ возврата B4 за 3 ноября — история по дням, где B4 этого дня снова «ждём» (ручку возврата тест зовёт в Л)
    вернули_в = "2026-12-19T01:30:00+00:00"
    снят = copy.deepcopy(днA)
    for x in снят.get("days") or []:
        if x["day"] in (D1, D2):
            for r in x["districts"]:
                if r["id"] == B4:
                    r.update(state="wait", at="", by="", page="", press=[], back_at=вернули_в, back_by="Старший")
            x["got"] -= 1
    снят.update(ok=True, removed=[D1, D2], extra=[Д0, СЕГОДНЯ])
    # «Вернуть выручку» — нажатие «Получил» целиком: оба дня, что оно держит, и whole
    назад4 = {"district": B4, "page": r4.get("page"), "days": [D1, D2], "whole": True, "window": 30, "view": "days"}
    P = страница(today=СЕГОДНЯ, hist=дн, detail=М1["detail_day"], hist2=днA, detail2={f"{B4}|{D2}": М1["det4_2a"]},
                 detail_tips={f"{B4}|{D2}": чай}, detail_neg={f"{B4}|{D2}": минус}, hist_undone=снят,
                 b4=B4, b3=B3, b2=B2, b1=B1, day=D2, day1=D1, drv=0, drv_name=Б,
                 rows=СТРОКИ + [УЧЕНИК], calc_days=calc_days, fact_days=[d for d, _ in ФАКТЫ] + [БЕЗ_ВОДИТЕЛЕЙ])
    h = dig(P, "hist") or {}
    строки = h.get("rows") or []
    по = lambda id_: next((x for x in строки if x.get("id") == id_), {})
    п4, п3, п2 = по(B4), по(B3), по(B2)
    день4, час4 = когда(r4.get("at"))
    деньB, часB = когда(r2.get("back_at"))
    eq("страница 3 ноября: шапка — день и «Вчера», стрелка — к списку дней, шапка раздела и подвал чистые",
       (h.get("title"), h.get("sub"), h.get("back"), h.get("page"), h.get("act"), h.get("foot")), ("3 ноября", "Вчера", "crHistDayBack", True, "", ""))
    eq("районы дня — по порядку районов: B2, B3, B4; нажимается каждый (кнопкой) — его расклад за этот день",
       [(x.get("id"), x.get("tag"), x.get("onclick"), x.get("label"), x.get("chevron")) for x in строки],
       [(oid, "button", f"crBrk('{oid}')", КОД(oid), ["chevron-right"]) for oid in (B2, B3, B4)])
    eq("B4: когда и кто получил, выручка дня по приложению, «получено»",
       (п4.get("code"), п4.get("name"), п4.get("sub"), п4.get("sum"), п4.get("st")),
       (own.OFFICE_CODES[B4], own.OFFICE_NAMES[B4], f"{день4} · {час4} · Старший", "3830 AED", "получено"))
    eq("B3 — получен; B2 — вернули: когда и кто, «ждём»",
       ((п3.get("sum"), п3.get("st")), (п2.get("sub"), п2.get("sum"), п2.get("st"))),
       (("2807 AED", "получено"), (f"вернули {деньB} · {часB} · Старший", "800 AED", "ждём")))
    eq("дни нажатия: B4 получен одним «Получил» за 2 и 3 ноября — у обоих дней оба; B3 — один день; возвращённый B2 — ничего",
       (r4.get("press"), r4_1.get("press"), r3.get("press"), r2.get("press")), ([D1, D2], [D1, D2], [D2], []))
    eq("слов «Получил», «Вернул», «Вернуть», чаевых и «по факту» в строках нет — они на странице района",
       [s for s in ("Получил", "Вернул", "Вернуть", "чаевые", "по факту") if any(s in (x.get("text") or "") for x in строки)], [])

    print("── Ж. Страница расклада района за день ────────────────────────────")
    ж4 = ждём_страницу(det4_2, r4)
    w = dig(P, "open_wait") or {}
    eq("нажатие на район: сработал один обработчик, ушёл один запрос расклада — район и этот день",
       (dig(P, "open_n"), dig(P, "open_sent")), (1, [["GET", DETAIL, {"district": B4, "days": D2}]]))
    eq("пока ответ идёт: шапка — район и день, «Загрузка…», стрелка — назад на день, шапка раздела и подвал чистые",
       (w.get("title"), w.get("sub"), w.get("loading"), w.get("back"), w.get("crb"), w.get("marker"), w.get("sdc"), w.get("act"), w.get("foot"), w.get("top_at")),
       (КОД(B4), "3 ноября", "Загрузка…", "crBrkBack", True, True, False, "", "", 0))
    o = dig(P, "open") or {}
    eq("страница B4 за 3 ноября: шапка, выручка и чаевые дня, кто и когда получил",
       (o.get("title"), o.get("sub"), o.get("big"), o.get("who")),
       (КОД(B4), "3 ноября", [["Выручка", "3830 AED", ""], ["Чаевые", "60 AED", "gold"]], f"получил {день4} · {час4} · Старший"))
    eq("под «получил» — «Вернуть выручку»: одна кнопка, возврат этого района за этот день", o.get("undo"), [["Вернуть выручку", "crHistUndo()", "button"]])
    eq("расклад за один день — заголовков дня нет", o.get("heads"), [])
    карт = (вид(o) or {}).get("cards") or []
    eq("3 ноября, «Водители»: сколько сдал каждый, сумма над списком, «сдали по факту» и остаток — набрано от руки",
       dig(карт, 0), ["Водители 3890 AED", [["Сдали по факту", "3790 AED", ""], ["Остаток", "100 AED", "dn"]],
                      [[А, "1 заказ · не сверял", "1970"], [Б, "1 заказ · не сверял", "1920"]], 0, None])
    eq("3 ноября, «Расчёт выручки» — набрано от руки",
       dig(карт, 1), ["Расчёт выручки", [["Наличные · 2 заказа", "4200 AED", ""], ["Чаевые", "−60 AED", ""],
                                         ["Расход за смену", "−310 AED", ""], ["Выручка", "3830 AED", ""]], [], 0, None])
    eq("страница B4 за 3 ноября целиком — ровно ответ сервера по правилам страницы", вид(o), ж4)
    eq("расходы 3 ноября строками: питание, заправка с чеком, ждущий безнал",
       dig(o, "cards", 2, "items"), [f"— Питание {А} · на смене −80", f"— Питание {Б} · на смене −80", f"12:30 Заправка {Б} · ADNOC · чек −150",
                                     f"16:00 Что-то ещё {Б} · Salik · безналом — не из наличных · ждёт согласования −35"])
    eq("кроме «Вернуть выручку» — только строки водителей, полей ввода нет",
       (sorted(set(o.get("buttons") or [])), o.get("inputs")), (["Вернуть выручку", "водитель"], 0))
    eq("строка водителя — кнопка со стрелкой, открывает его день",
       [(x.get("tag"), x.get("onclick"), x.get("chevron")) for x in dig(o, "cards", 0, "drivers") or []],
       [("button", f"crBrkDrv('{А}', '{D2}')", ["chevron-right"]), ("button", f"crBrkDrv('{Б}', '{D2}')", ["chevron-right"])])
    d1 = dig(P, "day1") or {}
    eq("2 ноября: B4 и там — получен тем же нажатием (со страницы 4 ноября)",
       (d1.get("title"), d1.get("sub"), [x.get("id") for x in d1.get("rows") or []], dig(d1, "rows", 0, "sum"), dig(d1, "rows", 0, "st"),
        dig(d1, "rows", 0, "sub"), r4_1.get("page")),
       ("2 ноября", "Понедельник", [B4], "4690 AED", "получено", f"{день4} · {час4} · Старший", СЕГОДНЯ))
    d1o = dig(P, "day1_open") or {}
    eq("расклад B4 за 2 ноября: запрос — этот день; числа дня; «Вернуть выручку»",
       (dig(P, "day1_sent"), d1o.get("title"), d1o.get("sub"), d1o.get("big"), d1o.get("undo")),
       ([["GET", DETAIL, {"district": B4, "days": D1}]], КОД(B4), "2 ноября", [["Выручка", "4690 AED", ""], ["Чаевые", "40 AED", "gold"]],
        [["Вернуть выручку", "crHistUndo()", "button"]]))
    к1 = (вид(d1o) or {}).get("cards") or []
    eq("2 ноября, «Водители» — набрано от руки (сверка водителя А сошлась)",
       dig(к1, 0), ["Водители 4730 AED", [], [[А, "2 заказа · сошлось", "3060"], [Б, "1 заказ · не сверял", "1670"]], 0, None])
    eq("2 ноября, «Расчёт выручки» — набрано от руки, безнал отдельной строкой",
       dig(к1, 1), ["Расчёт выручки", [["Наличные · 3 заказа", "5010 AED", ""], ["Чаевые", "−40 AED", ""], ["Расход за смену", "−280 AED", ""],
                                       ["Выручка", "4690 AED", ""], ["Безналом · не из наличных", "60 AED", "none"]], [], 0, None])
    eq("расходы 2 ноября строками: отклонённый и безнал видны",
       dig(d1o, "cards", 2, "items"), [f"— Питание {А} · на смене −80", f"— Питание {Б} · на смене −80", f"11:05 Заправка {А} · ENOC · чек −120",
                                       f"13:10 Парковка {А} · у Dusit · отклонён −20", f"15:40 Мойка {Б} · чек · безналом — не из наличных −60"])
    eq("страница B4 за 2 ноября целиком — ответ сервера по правилам страницы", вид(d1o), ждём_страницу(det4_1, r4_1))
    d1b = dig(P, "day1_back") or {}
    eq("назад — 2 ноября на том же месте", (d1b.get("title"), d1b.get("top_at"), d1b.get("back")), ("2 ноября", 55, "crHistDayBack"))
    one = dig(P, "one") or {}
    eq("B3 за 3 ноября: заголовка дня нет, три карточки, «Расходов за смену не было»",
       (one.get("heads"), [c.get("cap") for c in one.get("cards") or []], dig(one, "cards", 2, "none")),
       ([], ["Водители 2440 AED", "Расчёт выручки", "Расходы"], "Расходов за смену не было"))
    eq("B3, набрано от руки: выручка с валютой 2 807, водитель сдал без валюты 2 440, в расчёте — «$100 валютой» и заказ в долг",
       (one.get("big"), [[x.get("name"), x.get("meta"), x.get("sum")] for x in dig(one, "cards", 0, "drivers") or []], dig(one, "cards", 1, "rows")),
       ([["Выручка", "2807 AED", ""], ["Чаевые", "0 AED", "gold"]], [[В, "4 заказа · не сверял", "2440"]],
        [["Наличные · 4 заказа · $100 валютой", "2807 AED", ""], ["Чаевые", "0 AED", ""], ["Расход за смену", "0 AED", ""],
         ["Выручка", "2807 AED", ""], ["В долг · деньги у клиента", "300 AED", "none"]]))
    eq("страница B3 целиком — ответ сервера по правилам страницы", вид(one), ждём_страницу(det3, r3))
    ret = dig(P, "returned") or {}
    eq("возвращённый район (B2): расклад тот же, в подписи «вернули» — когда и кто, «Вернуть выручку» нет",
       (ret.get("title"), ret.get("big"), ret.get("who"), ret.get("undo")),
       (КОД(B2), [["Выручка", "800 AED", ""], ["Чаевые", "0 AED", "gold"]], f"вернули {деньB} · {часB} · Старший", []))
    eq("страница B2 целиком — ответ сервера по правилам страницы", вид(ret), ждём_страницу(det2b, r2))
    eq("заголовок дня ставится, только когда дней несколько", (dig(P, "many"), len(one.get("heads") or [])), (1, 0))

    print("── З. Водитель и назад: каждый шаг — на шаг ─────────────────────")
    v = dig(P, "drv") or {}
    eq("нажали на водителя: открыт его день, стрелка — назад от водителя, запрос — день и имя",
       (v.get("title"), v.get("crv"), v.get("back"), v.get("sent"), v.get("marker")),
       (А, {"open": True, "name": А, "day": D2}, "crDriverBack", [["GET", "/api/owner/cash-round/driver", {"day": D2, "name": А}]], False))
    bw = dig(P, "drv_back_wait") or {}
    eq("назад от водителя: сразу расклад на том же месте, без «Загрузки»; стрелка — на страницу дня",
       (bw.get("title"), bw.get("sub"), bw.get("top_at"), bw.get("loading"), len(bw.get("cards") or []), bw.get("back"), bw.get("crv"), bw.get("marker")),
       (КОД(B4), "3 ноября", 777, None, 3, "crBrkBack", False, True))
    eq("…и один запрос расклада — числа освежаются", dig(P, "drv_back_sent"), [["GET", DETAIL, {"district": B4, "days": D2}]])
    eq("ответ пришёл — место на странице то же, расклад тот же", (dig(P, "drv_back", "top_at"), вид(dig(P, "drv_back"))), (777, ж4))
    b = dig(P, "back") or {}
    eq("назад из расклада: страница дня на том же месте, стрелка — к списку дней, ни одного запроса",
       (b.get("title"), b.get("sub"), b.get("top_at"), b.get("back"), b.get("crb"), b.get("marker"), b.get("page"), len(b.get("rows") or []), dig(P, "back_sent")),
       ("3 ноября", "Вчера", 140, "crHistDayBack", False, False, True, 3, []))
    bl = dig(P, "back_list") or {}
    eq("ещё назад — список дней «История выручки», стрелка — в сбор",
       (bl.get("title"), bl.get("sub"), bl.get("back"), bl.get("list"), bl.get("cards"), bl.get("day")),
       ("История выручки", "с 1 ноября", "crHistBack", True, len(дн.get("days") or []), ""))
    eq("и ещё назад — страница сбора, один раз", dig(P, "back2"), {"accs": 1, "crh": False, "crb": False})
    dt = dig(P, "detour") or {}
    eq("со страницы водителя — в «Расходы смены»: раздел открыт на дне водителя, расклад помнится",
       (dig(dt, "exp", "opened"), dig(dt, "exp", "off"), dig(dt, "exp", "crv"), dig(dt, "exp", "crb"), dig(dt, "exp", "text")),
       (["expenses"], 1, False, True, "расходы"))
    eq("назад из «Расходов смены» — снова страница водителя, день полосы возвращён, её стрелка помнит расклад",
       (dig(dt, "again", "title"), dig(dt, "again", "crv"), dig(dt, "again", "off"), dig(dt, "again", "back"), dig(dt, "again", "crvBack")),
       (Б, {"open": True, "name": Б, "day": D2}, 0, "crDriverBack", "crBrkBack"))
    eq("ещё назад — расклад на том же месте, один запрос расклада",
       (dig(dt, "page", "top_at"), dig(dt, "page", "back"), вид(dig(dt, "page")), dig(dt, "sent")),
       (333, "crBrkBack", ж4, [["GET", DETAIL, {"district": B4, "days": D2}]]))
    eq("и ещё назад — страница дня на своём месте",
       (dig(dt, "hist", "title"), dig(dt, "hist", "top_at"), dig(dt, "hist", "back"), len(dig(dt, "hist", "rows") or [])),
       ("3 ноября", 30, "crHistDayBack", 3))
    eq("водителя открыли с карточки района — назад ведёт в сбор, расклад не запрашивается",
       dig(P, "card_drv"), {"accs": 1, "sent": ["/api/owner/cash-round/driver"], "crb": False, "marker": False})
    eq("расклад числится открытым, а водитель открыт не из него — назад всё равно в сбор",
       dig(P, "stale"), {"accs": 1, "sent": ["/api/owner/cash-round/driver"], "marker": False})

    print("── И. Числа изменились, «Вернуть выручку», опоздавший ответ, сбой ─")
    rA = рд(днA, D2, B4)
    cp = dig(P, "changed_page") or {}
    eq("числа изменились: расклад показывает новые — как сервер сейчас", (cp.get("big"), вид(cp)),
       ([["Выручка", "3785 AED", ""], ["Чаевые", "60 AED", "gold"]], ждём_страницу(М1["det4_2a"], rA)))
    cw, c = dig(P, "changed_wait") or {}, dig(P, "changed") or {}
    сумма4 = lambda hv: next((x.get("sum") for x in hv.get("rows") or [] if x.get("id") == B4), None)
    eq("назад: страница дня сразу на месте с прежним числом, тихо ушёл один запрос истории",
       (cw.get("title"), cw.get("top_at"), сумма4(cw), dig(P, "changed_sent")), ("3 ноября", 90, "3830 AED", [["GET", DAYS, {"days": 30}]]))
    eq("ответ пришёл: у района новое число, место то же", (сумма4(c), c.get("top_at"), c.get("title")), ("3785 AED", 90, "3 ноября"))
    fo = dig(P, "fresh_over") or {}
    eq("тихое перечитывание не затирает расклад, открытый снова", (fo.get("title"), fo.get("page"), fo.get("marker"), fo.get("big")),
       (КОД(B4), False, True, [["Выручка", "3785 AED", ""], ["Чаевые", "60 AED", "gold"]]))
    u = dig(P, "undo") or {}
    дв, чв = когда(вернули_в)
    eq("«Вернуть выручку»: спросили, какие дни и сколько (2 и 3 ноября одним нажатием — 4 690 + 3 830), ушёл один возврат — нажатие целиком",
       (dig(P, "undo_n"), u.get("ask"), u.get("sent")),
       (1, [f"Вернуть выручку {КОД(B4)} за 2–3 ноября — 8520 AED?"], [["POST", BACK, назад4]]))
    eq("…назад на страницу дня на то же место: район — «ждём» и «вернули», сказано «снова к получению»",
       (u.get("title"), u.get("back"), u.get("crb"), u.get("marker"), u.get("page"), u.get("top_at"), сумма4(u),
        next((x.get("st") for x in u.get("rows") or [] if x.get("id") == B4), None),
        next((x.get("sub") for x in u.get("rows") or [] if x.get("id") == B4), None), u.get("toast")),
       ("3 ноября", "crHistDayBack", False, False, True, 20, "3785 AED", "ждём", f"вернули {дв} · {чв} · Старший",
        [f"{КОД(B4)} · вернули за 2–3 ноября — снова к получению"]))
    тихо = lambda k: (dig(P, "ign", k, "sent"), dig(P, "ign", k, "crb"), dig(P, "ign", k, "marker"), dig(P, "ign", k, "title"))
    eq("расклад не открывается: неизвестный район, района нет в этом дне, идёт возврат, открыт список дней, история закрыта",
       [тихо(k) for k in ("unknown", "absent", "busy", "list", "closed")], [([], False, False, "3 ноября")] * 5)
    l0, l1 = dig(P, "late", "before") or {}, dig(P, "late", "after") or {}
    eq("ответ опоздал (ушли назад раньше): страница дня не затёрта, место то же",
       ((l0.get("title"), l0.get("page"), l0.get("top_at")), (l1.get("title"), l1.get("page"), l1.get("marker"), l1.get("top_at"), l1.get("crb"), len(l1.get("rows") or []))),
       (("3 ноября", True, 60), ("3 ноября", True, False, 60, False, 3)))
    lf = dig(P, "late_fail") or {}
    eq("запрос упал, когда уже ушли назад: страница дня не тронута, экрана сбоя нет",
       (lf.get("title"), lf.get("page"), lf.get("marker"), lf.get("top_at"), len(lf.get("rows") or []), lf.get("fail")),
       ("3 ноября", True, False, 45, 3, 0))
    eq("ушли в другой раздел, пока шёл запрос: ни ответ, ни сбой его не трогают",
       (dig(P, "late_other"), dig(P, "late_other_fail")),
       ({"text": "расходы", "marker": False, "title": "Расходы смены"}, {"text": "расходы", "fail": 0}))
    eq("истории под страницей уже нет (закрыта или без данных) — назад ведёт в сбор, пустую историю не рисуем",
       dig(P, "no_hist"), [{"accs": 1, "crb": False, "title": КОД(B4)}] * 2)
    eq("разошлись только чаевые: в шапке — чаевые расклада, история перечитывается",
       dig(P, "tips_only"), {"big": [["Выручка", "3830 AED", ""], ["Чаевые", "75 AED", "gold"]], "sent": [["GET", DAYS, {"days": 30}]]})
    eq("перечитывание истории опоздало к ответу возврата — на экране остаётся возврат",
       dig(P, "fresh_undo"), {"undone": {"sum": "3785 AED", "st": "ждём", "sub": f"вернули {дв} · {чв} · Старший"},
                              "after": {"sum": "3785 AED", "st": "ждём", "sub": f"вернули {дв} · {чв} · Старший"}, "title": "3 ноября"})
    ng = dig(P, "neg") or {}
    eq("выручка в минусе — красным: в шапке, в расчёте и у водителя",
       (ng.get("big"), ng.get("heads"), dig(ng, "cards", 1, "rows", 3), dig(ng, "cards", 0, "drivers", 0, "dn")),
       ([["Выручка", "−80 AED", "dn"], ["Чаевые", "0 AED", "gold"]], [], ["Выручка", "−80 AED", "dn"], True))
    eq("кто нажал, неизвестно (прочерк) — в подписи только когда", ng.get("who"), f"получил {день4} · {час4}")
    l2 = dig(P, "late2") or {}
    eq("ответ первого района пришёл при открытом втором: на экране второй",
       (l2.get("title"), l2.get("big")), (КОД(B3), [["Выручка", "2807 AED", ""], ["Чаевые", "0 AED", "gold"]]))
    fl = dig(P, "fail") or {}
    eq("не загрузилось: экран «Не удалось загрузить» с повтором, шапка страницы, стрелка — на день",
       (fl.get("fail"), fl.get("retry"), fl.get("title"), fl.get("back"), fl.get("marker"), fl.get("loading"), len(fl.get("cards") or [])),
       (1, ["crBrkLoad()"], КОД(B4), "crBrkBack", True, None, 0))
    eq("«Попробовать ещё раз» — расклад на месте", вид(dig(P, "fail_retry")), ж4)
    fc = dig(P, "fail_cached") or {}
    eq("обновление не прошло при показанном раскладе — расклад остаётся, место то же",
       (fc.get("fail"), fc.get("top_at"), вид(fc)), (0, 222, ж4))

    print("── К. Одно состояние — одно слово: как на карточке района ────────")
    слова = dig(P, "words") or []
    обычные = [x for x in слова if x.get("name") != "Ученик"]
    eq("сверка водителя: те же слова, что на карточке района, — все виды",
       [(x["mine"]["meta"] or "").split(" · ") for x in обычные], [[t.lower() for t in x["card"]["meta"] + x["card"]["notes"]] for x in обычные])
    eq("…и они же — по правилу, записанному здесь вторым счётом", [x["mine"]["meta"] for x in обычные], [подпись_водителя(r) for r in СТРОКИ])
    eq("виды сверки набраны от руки",
       [x["mine"]["meta"] for x in обычные],
       ["2 заказа · сошлось", "1 заказ · сошлось", "5 заказов · оператор подтвердил", "3 заказа · ждёт оператора · 2 правки без ответа",
        "11 заказов · сверил 2 из 3", "21 заказ · насчитал · 1 правка без ответа", "4 заказа · считает · расходы ждут согласования",
        "0 заказов · не сверял", "не сверял · 5 правок без ответа"])
    eq("сколько сдал — то же число, что на карточке района; минус красным",
       [(x["mine"]["sum"] + " AED", x["mine"]["dn"]) for x in обычные], [(x["card"]["sum"], r["cash_app"] < 0) for x, r in zip(обычные, СТРОКИ)])
    eq("строка требует внимания там же, где на карточке района", [x["mine"]["warn"] for x in обычные], [x["card"]["warn"] for x in обычные])
    eq("внимание — набрано от руки", [x["mine"]["warn"] for x in обычные], [False, False, True, True, False, True, True, False, True])
    eq("нажатие на водителя — его день, как с карточки района (со страницы расклада — с запоминанием места)",
       [(x["mine"]["onclick"], x["card"]["onclick"]) for x in обычные],
       [(f"crBrkDrv('{r['name']}', '{D2}')", f"crDriver('{r['name']}', '{D2}')") for r in СТРОКИ])
    уч = next((x for x in слова if x.get("name") == "Ученик"), {})
    eq("ученик: наставник и питание, сумма — как на карточке района",
       (dig(уч, "mine", "meta"), dig(уч, "mine", "sum"), dig(уч, "card", "meta"), dig(уч, "card", "sum")),
       ("ученик · Наставник · питание", "−40", ["Ученик · Наставник"], "−40 AED"))
    calc = dig(P, "calc") or []
    по_словам = lambda rows: [sorted(" · ".join(r).split(" · ")) for r in rows or []]
    eq("«Расчёт выручки»: те же строки, слова и числа, что в расчёте на карточке района, — шесть дней",
       [по_словам(x.get("mine")) for x in calc], [по_словам(x.get("card")) for x in calc])
    eq("пять дней без валюты — строка в строку", [x.get("mine") for x in calc[:5]], [x.get("card") for x in calc[:5]])
    eq("день с валютой: «$100 валютой» у нас в подписи строки, на карточке района — после суммы",
       (dig(calc, 5, "mine", 0), dig(calc, 5, "card", 0)),
       (["Наличные · 4 заказа · $100 валютой", "2807 AED"], ["Наличные · 4 заказа", "2807 AED · $100 валютой"]))
    eq("расчёт с долгом, ждущим и безналом — набрано от руки",
       dig(calc, 3, "mine"), [["Наличные · 1 заказ", "100 AED"], ["Чаевые", "0 AED"], ["Расход за смену", "−180 AED"], ["Выручка", "−80 AED"],
                              ["Безналом · не из наличных", "15 AED"], ["Ждут согласования", "20 AED"], ["В долг · деньги у клиента", "300 AED"]])
    eq("расход, что ждёт согласования, на странице — отдельной строкой расчёта (день после сбора)",
       dig(calc, 2, "mine"), [["Наличные · 2 заказа", "4200 AED"], ["Чаевые", "−60 AED"], ["Расход за смену", "−310 AED"],
                              ["Выручка", "3830 AED"], ["Ждут согласования", "45 AED"]])
    факты = dig(P, "fact") or []
    eq("«сдали по факту» и подтверждённое оператором — все случаи, набрано от руки",
       [x.get("rows") for x in факты[:len(ФАКТЫ)]], [ж for _, ж in ФАКТЫ])
    eq("…и по правилу второго счёта", [x.get("rows") for x in факты[:len(ФАКТЫ)]], [(ждём_день(d)[0][1] if (d["rows"] or d["fact"] is not None or d["op"] is not None) else None) for d, _ in ФАКТЫ])
    eq("нет ни водителей, ни факта — карточки «Водители» нет", dig(факты, len(ФАКТЫ), "caps"), ["Расчёт выручки", "Расходы"])
    eq("факт без водителей — «Водители» без суммы над списком", dig(факты, 9, "caps", 0), "Водители")
    eq("над «Водителями» — счёт сервера (с ним сверяется факт), как на карточке района; в ответе без него — сумма строк",
       (dig(факты, 11, "caps", 0), dig(факты, 8, "caps", 0), dig(факты, 0, "caps", 0)), ("Водители 510 AED", "Водители 500 AED", "Водители 500 AED"))

    print("── Л. Текст страницы и ручка возврата ────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    вход = _fn(src, "async function accCashRound(){") or ""
    eq("вход в «Сбор» сбрасывает открытый расклад", "CRB = {open: false" in вход, True)
    код = "".join(_fn(src, h) or "" for h in ("function crBrk(id){", "async function crBrkLoad(){", "function crBrkBack(){",
                                              "function crBrkDrv(name, day){", "function crBrkRender(){", "function crBrkDay(d, many){",
                                              "function crBrkRow(r, day){"))
    код = re.sub(r"(^|\s)//[^\n]*", r"\1", код)                      # без пояснений — только то, что исполняется
    eq("страница расклада сама ничего не пишет: в её коде нет ни записи, ни полей",
       [s for s in ("method:", "POST", "<input", "checklist/mark", "cash-round/back", "cash-round/fact") if s in код], [])
    возврат = re.sub(r"(^|\s)//[^\n]*", r"\1", _fn(src, "async function crHistUndo(){") or "")
    eq("«Вернуть выручку» на ней — одна кнопка, и пишет только crHistUndo: нажатие «Получил» целиком",
       (код.count('onclick="crHistUndo()"'), "Вернуть выручку" in код, re.findall(r"ownerFetch\('([^']+)'", возврат),
        "whole: true" in возврат, src.count("ownerFetch('/api/owner/cash-round/back'")),
       (1, True, ["/api/owner/cash-round/back"], True, 1))
    eq("страница расклада зовёт одну ручку — расклад, и больше ничего",
       (re.findall(r"ownerFetch\('([^']+)'", код), src.count("ownerFetch('/api/owner/cash-round/detail'")),
       (["/api/owner/cash-round/detail"], 1))
    eq("имена новых функций не повторяются", [n for n in ("crBrk", "crBrkOn", "crBrkLoad", "crBrkBack", "crHistFresh", "crBrkDrv", "crBrkRender",
                                                           "crBrkDay", "crBrkRow") if len(re.findall(r"function " + n + r"\(", src)) != 1], [])
    # то, что страница послала по «Вернуть» в строке B4, — настоящей ручке: после возврата расклад записи тот же
    app = web.Application(); own.setup(app)
    async with TestClient(TestServer(app)) as cl:
        H = {"Authorization": "tma 1"}
        посл = dig(P, "undo", "sent", 0, 2) or назад4
        r = await cl.post(BACK, json=посл, headers=H)
        ответ = await тело(r)
        r2_ = await cl.get(DETAIL, params={"district": B4, "days": f"{D1},{D2}"}, headers=H)
        после = await тело(r2_)
        cr3 = await тело(await cl.get(ROUND, params={"day": СЕГОДНЯ}, headers=H))
        к3 = {c["day"]: c for c in next((x for x in cr3.get("districts") or [] if x["id"] == B4), {"carry": []})["carry"]}
        рн_ответа = lambda o, день: next((k for x in o.get("days") or [] if x["day"] == день for k in x.get("districts") or [] if k["id"] == B4), {})
        отметки = (await db.checklist_many([СЕГОДНЯ])).get(СЕГОДНЯ) or {}
        eq("«Вернуть выручку» тем, что послала страница: нажатие целиком — оба дня, с ними отметки пустого 1 ноября и страницы, ответ — история по дням",
           (r.status, ответ.get("removed"), ответ.get("extra"), посл.get("whole"), посл.get("view"),
            [рн_ответа(ответ, d).get("state") for d in (D1, D2)], [bool(рн_ответа(ответ, d).get("back_at")) for d in (D1, D2)],
            bool((отметки.get(f"cash:{B4}") or {}).get("done"))),
           (200, [D1, D2], [Д0, СЕГОДНЯ], True, "days", ["wait", "wait"], [True, True], False))
        поля3 = ("net", "tips", "hand", "cash", "spend", "orders")
        eq("после возврата дни B4 снова в переносе района — те же числа и водители, что показывал расклад",
           ({d: {k: dig(к3, d, k) for k in поля3} for d in (D1, D2)}, {d: dig(к3, d, "recon") for d in (D1, D2)}),
           ({d["day"]: {k: d[k] for k in поля3} for d in после.get("days") or []}, {d["day"]: d["rows"] for d in после.get("days") or []}))
        eq("расклад B4 после возврата — тот же, что до возврата", после, detO)
        r = await cl.post(BACK, json=посл, headers=H)
        eq("повтор того же возврата ничего не снимает", (r.status, (await тело(r)).get("removed")), (200, []))
        # «сдали по факту» ноль — вписанный ноль, а не «не вписано»
        r0 = await cl.post(FACT, json={"day": D1, "district": B4, "fact": 0, "page": СЕГОДНЯ}, headers=H)
        ноль = {d["day"]: d for d in (await тело(await cl.get(DETAIL, params={"district": B4, "days": f"{D1},{D2}"}, headers=H))).get("days") or []}
        eq("вписали «сдали по факту» ноль — расклад отдаёт ноль, а не «не вписано»",
           (r0.status, dig(ноль, D1, "fact"), bool(dig(ноль, D1, "fact_at")), dig(ноль, D1, "hand")), (200, 0, True, с4[D1]["hand"]))
        r0 = await cl.post(FACT, json={"day": D1, "district": B4, "fact": None, "page": СЕГОДНЯ}, headers=H)
        снят = {d["day"]: d for d in (await тело(await cl.get(DETAIL, params={"district": B4, "days": f"{D1},{D2}"}, headers=H))).get("days") or []}
        eq("сняли — у дня снова нет «сдали по факту»", (r0.status, dig(снят, D1, "fact"), dig(снят, D1, "fact_at")), (200, None, ""))

    print(f"\nВСЁ СОШЛОСЬ ({ВСЕГО[0]})" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)} из {ВСЕГО[0]}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
