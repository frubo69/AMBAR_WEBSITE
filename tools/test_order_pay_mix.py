"""Комбинированный заказ в списках STAR виден: под суммой заказа — сколько из неё пришло криптой
(владелец, 11 дек 2026: «когда у нас заказ криптой я это вижу во всех заказах потому что они
помечаются зеленым, а вот комбинированные заказы я не вижу и не понимаю сколько мы в итоге криптой
заработали, потому что они визуально выглядят как заказы просто наличкой»).

Что было. Заказ, оплаченный частью криптой и частью наличными, лежит с раскладкой
pay_parts = {cash, crypto, transfer}; пока наличная часть есть, способ у него «наличные» и «оплачено»
не стоит — наличные ещё брать водителю. Строка заказа в списках STAR («Доставленные заказы», «В
пути», «Ожидают», «Последние заказы» района, заказы водителя) красит сумму зелёным и ставит значок
у номера только заказу, оплаченному криптой целиком, — комбинированный выглядел наличным, и карточка
заказа говорила «Оплата · Наличные». Число «Крипта» в «Способе оплаты» при этом такие заказы
считало — по спискам его было не собрать.

Теперь. У комбинированного сумма остаётся обычной, под ней зелёным со значком стоит крипто-часть;
в карточке «Оплата» называет каждую часть со своей суммой. Заказ криптой целиком, наличный и
остальные — как были.

Настоящие ручки «Обзора» (GET /api/owner/finance) и района (GET /api/owner/office) на базе в
памяти; настоящие функции страницы из owner/index.html в node — строка заказа и ячейка «Оплата»
рисуются по ответам этих ручек, тест читает нарисованное.

  А. Сервер: что приходит странице — у комбинированного способ «наличные», крипто-часть и раскладка;
     крипта дня = заказы криптой целиком + крипто-части.
  Б. Список: наличный — без зелёного; криптой целиком — зелёная сумма и значок у номера, как было;
     комбинированный — обычная сумма и зелёная часть под ней; зелёные числа списка складываются в
     крипту дня; «В пути» и «Последние заказы» района — так же.
  В. Карточка: «Оплата» у комбинированного — «Наличные 2730» и «Крипта 2570», крипта зелёным; у
     остальных — как было; страница зовёт эту ячейку в карточке заказа.

    python3 tools/test_order_pay_mix.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, bizday, owner_routes as orr                                # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
ЗЕЛЁНЫЙ = "#26A17B"
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def ручка(h, path):
    r = make_mocked_request("GET", path)
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}; r["is_owner"] = True
    ответ = await голый(h)(r)
    return ответ.status, json.loads(ответ.text)


async def сервер():
    db._db = AsyncMongoMockClient()["ambar_pay_mix"]
    день = bizday.biz_day()
    начало = orr._biz_day_start(datetime.now(orr.DUBAI_TZ))
    прошло = max(0.5, (datetime.now(orr.DUBAI_TZ) - начало).total_seconds() / 3600)
    район, сосед = list(orr.OFFICE_IDS)[:2]
    n = [0]

    def заказ(total, office=район, status="delivered", **ещё):
        n[0] += 1
        ts = (начало + timedelta(hours=прошло * n[0] / 12)).astimezone(timezone.utc).replace(tzinfo=None)
        o = {"order_id": f"T{n[0]:02d}", "customer_name": f"Клиент {n[0]}", "username": "—", "phone": "—",
             "total": total, "payment_method": "cash", "status": status, "day": день,
             "timestamp": ts.isoformat(), "confirmed_at": (ts + timedelta(minutes=2)).isoformat(),
             "updated_at": (ts + timedelta(minutes=30)).isoformat(), "office_id": office,
             "office_name": orr.OFFICE_NAMES.get(office, office), "driver": "Водитель А", "address": "Дом 1",
             "eta": 40, "items": [{"id": "p1", "name": "Бутылка", "qty": 1, "price": total, "line_total": total}]}
        o.update(ещё)
        return o

    заказы = [
        заказ(450),                                                                        # T01 наличный
        заказ(3000, payment_method="crypto", paid=True, crypto_amount_usdt=817.44),        # T02 криптой целиком
        заказ(5300, pay_parts={"cash": 2730, "crypto": 2570, "transfer": 0}),              # T03 наличные + крипта
        заказ(2500, pay_parts={"cash": 2400, "crypto": 100, "transfer": 0}, source="manual"),   # T04 то же, по телефону
        заказ(800, pay_parts={"cash": 500, "crypto": 0, "transfer": 300}),                 # T05 наличные + перевод
        заказ(1000, payment_method="crypto", paid=True, pay_parts={"cash": 0, "crypto": 600, "transfer": 400}),  # T06 крипта + перевод
        заказ(900, status="approved", pay_parts={"cash": 300, "crypto": 600, "transfer": 0}),   # T07 в пути, комбинированный
        заказ(640, status="declined"),                                                     # T08 отклонён
        заказ(9350, office=сосед, pay_parts={"cash": 5450, "crypto": 3900, "transfer": 0}),     # T09 другой район
        заказ(700, payment_method="transfer", paid=True),                                  # T10 переводом целиком
    ]
    await db._db.orders.insert_many(заказы)
    db._ORDERS_CACHE["docs"] = None
    код_ф, фин = await ручка(orr.handle_finance, "/api/owner/finance?period=today")
    код_р, рай = await ручка(orr.handle_office, f"/api/owner/office?id={район}&period=today")
    return {"код": [код_ф, код_р], "фин": фин, "рай": рай}


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const DATA = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const взять = re => { const m = src.match(re); return m ? m[0] : ''; };
const надо = (re, что) => { const s = взять(re); if(!s) нет.push(что); return s; };
const код = [
  надо(/\nfunction escS\(s\)\{[^\n]*\n/, 'escS'),
  надо(/\nfunction _dtParse\(iso\)\{[^\n]*\n/, '_dtParse'),
  надо(/\nfunction fmtDMY\(iso\)\{[^\n]*\n/, 'fmtDMY'),
  надо(/\nfunction fmtHM\(iso\)\{[^\n]*\n/, 'fmtHM'),
  надо(/\nfunction fmtWhen\(iso\)\{[^\n]*\n/, 'fmtWhen'),
  надо(/\nconst IC_P = \{[\s\S]*?\n\};\n/, 'IC_P'),
  надо(/\nfunction IC\(name, size\)\{[\s\S]*?\n\}\n/, 'IC'),
  надо(/\nconst _ds = d => `[\s\S]*?`;\n/, '_ds'),
  взять(/\nfunction ordCryptoPart\(o\)\{[\s\S]*?\n\}\n/),
  взять(/\nfunction ordPayParts\(o\)\{[\s\S]*?\n\}\n/),
  взять(/\nconst ORD_PAY = \{[^\n]*\n/),
  взять(/\nfunction ordPayCell\(o\)\{[\s\S]*?\n\}\n/),
  надо(/\nconst stColor = \{[^\n]*\n/, 'stColor'),
  надо(/\nconst stLabel = \{[^\n]*\n/, 'stLabel'),
  надо(/\nwindow\.orderRows = \(list\)=>\{[\s\S]*?\n\};\n/, 'orderRows'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }
let page;
try{
  page = new Function('window', код +
    '\nreturn {rows: window.orderRows, cell: typeof ordPayCell === "function" ? ordPayCell : null};')({});
}catch(e){ console.log(JSON.stringify({error: String(e && e.stack || e).slice(0, 500)})); process.exit(0); }

const КРИПТА = '#26A17B';
const число = s => +String(s).replace(/[^0-9]/g, '');
// Строка заказа как её нарисовала страница: номер, значок у номера, сумма и её цвет, зелёная часть под ней.
function разбор(html){
  return html.split('<div class="dt-row" data-detail="order:').slice(1).map(кусок => {
    const id = кусок.slice(0, кусок.indexOf('"'));
    const title = кусок.slice(кусок.indexOf('<div class="dt-row-t">'), кусок.indexOf('<div class="dt-row-s">'));
    const m = кусок.match(/<div class="dt-row-r ([^"]*)" ([^>]*)>([\s\S]*?)<\/div><div class="dt-row-r" style="color:var\(--muted\);font-size:16px/);
    const cls = m ? m[1].trim() : '', attr = m ? m[2] : '', inner = m ? m[3] : '';
    const part = inner.match(/<span class="ord-mix-c">([\s\S]*?)<\/span>$/);
    const total = part ? inner.slice(0, inner.indexOf('<span class="ord-mix-c">')) : inner;
    return {id,
      gem: title.includes('title="оплачено криптой"'),               // значок у номера
      phone: title.includes('ручной заказ'),
      total: число(total.replace(/<[^>]*>/g, '')),
      green: attr.includes(КРИПТА),                                    // сумма зелёная
      mix: cls.split(' ').includes('ord-mix'),
      part: part ? число(part[1].replace(/<[^>]*>/g, '')) : null,     // зелёная часть под суммой
      partIcon: part ? part[1].includes('<svg') : false};
  });
}
const out = {};
try{
  const k = DATA.фин.kpi || {};
  out.delivered = разбор(page.rows(k.delivered_orders || []));
  out.route = разбор(page.rows(k.inroute_orders || []));
  out.declined = разбор(page.rows(k.declined_orders || []));
  out.recent = разбор(page.rows(DATA.рай.recent || []));
  out.empty = page.rows([]).includes('Нет заказов');
  const все = [...(k.delivered_orders || []), ...(k.inroute_orders || []), ...(k.declined_orders || [])];
  out.cells = {};
  for(const o of все){
    if(!page.cell){ out.cells[o.id] = null; continue; }
    const h = page.cell(o);
    out.cells[o.id] = {
      text: h.replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim(),
      mixed: h.includes('class="dt-row-r ord-pay"'),
      greenPart: (h.match(/<span class="ord-pay-p crypto">([\s\S]*?)<\/span>/) || [, ''])[1].replace(/<[^>]*>/g, '').trim(),
      wholeGreen: /<div class="dt-row-r" style="color:#26A17B/.test(h),
      icons: (h.match(/<svg/g) || []).length};
  }
}catch(e){ out.error = String(e && e.stack || e).slice(0, 500); }
console.log(JSON.stringify(out));
"""


def страница(данные):
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(данные, ensure_ascii=False))
        r = subprocess.run(["node", js, PAGE, data], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-500:]}


def main():
    d = asyncio.run(сервер())
    фин, рай = d["фин"], d["рай"]
    k = фин.get("kpi") or {}
    по = {o["id"]: o for o in (k.get("delivered_orders") or []) + (k.get("inroute_orders") or []) + (k.get("declined_orders") or [])}

    print("── А. сервер ───────────────────────────────────────────────────")
    eq("А0 ручки ответили", d["код"], [200, 200])
    eq("А1 комбинированный приходит наличным: «крипта» нет, часть 2570, раскладка",
       (по["T03"]["crypto"], по["T03"]["crypto_aed"], по["T03"]["pay_parts"]),
       (False, 2570, {"cash": 2730, "crypto": 2570, "transfer": 0}))
    eq("А2 криптой целиком: «крипта» да, часть — вся сумма, раскладки нет",
       (по["T02"]["crypto"], по["T02"]["crypto_aed"], по["T02"]["pay_parts"]), (True, 3000, None))
    eq("А3 наличный: ни «крипты», ни части, ни раскладки",
       (по["T01"]["crypto"], по["T01"]["crypto_aed"], по["T01"]["pay_parts"]), (False, 0, None))
    крипта_дня = ((фин.get("by_method") or {}).get("crypto") or {}).get("aed")
    eq("А4 крипта дня = целиком 3000 + части 2570 + 100 + 600 + 3900", крипта_дня, 3000 + 2570 + 100 + 600 + 3900)
    eq("А5 крипта района в его карточке = 3000 + 2570 + 100 + 600",
       ((рай.get("by_method") or {}).get("crypto") or {}).get("aed"), 3000 + 2570 + 100 + 600)

    out = страница(d)
    eq("страница исполняется", out.get("error"), None)
    стр = lambda список, id: next((r for r in (out.get(список) or []) if r["id"] == id), {})
    вид = lambda r: (r.get("total"), r.get("green"), r.get("gem"), r.get("part"))

    print("── Б. список ───────────────────────────────────────────────────")
    eq("Б1 наличный: сумма обычная, значка нет, части нет", вид(стр("delivered", "T01")), (450, False, False, None))
    eq("Б2 криптой целиком: сумма зелёная, значок у номера, части нет — как было",
       вид(стр("delivered", "T02")), (3000, True, True, None))
    eq("Б3 комбинированный: сумма обычная, под ней зелёным 2570 со значком",
       (вид(стр("delivered", "T03")), стр("delivered", "T03").get("partIcon")), ((5300, False, False, 2570), True))
    eq("Б4 комбинированный по телефону: значок телефона на месте, часть 100",
       (вид(стр("delivered", "T04")), стр("delivered", "T04").get("phone")), ((2500, False, False, 100), True))
    eq("Б5 наличные + перевод, крипты нет — пометки нет", вид(стр("delivered", "T05")), (800, False, False, None))
    eq("Б6 крипта + перевод без наличных: сумма не вся зелёная, зелёным только крипта 600",
       вид(стр("delivered", "T06")), (1000, False, True, 600))
    eq("Б7 переводом целиком — как было, без зелёного", вид(стр("delivered", "T10")), (700, False, False, None))
    зелёные = sum((r["total"] if r["green"] else 0) + (r["part"] or 0) for r in out.get("delivered") or [])
    eq("Б8 зелёные числа «Доставленных» складываются в крипту дня", зелёные, крипта_дня)
    eq("Б9 «В пути»: комбинированный помечен так же", вид(стр("route", "T07")), (900, False, False, 600))
    eq("Б10 отклонённый наличный — без пометок; пустой список — «Нет заказов»",
       (вид(стр("declined", "T08")), out.get("empty")), ((640, False, False, None), True))
    eq("Б11 «Последние заказы» района: те же пометки",
       [(r["id"], r["green"], r["part"]) for r in out.get("recent") or [] if r["green"] or r["part"]],
       [("T07", False, 600), ("T06", False, 600), ("T04", False, 100), ("T03", False, 2570), ("T02", True, None)])

    print("── В. карточка заказа ──────────────────────────────────────────")
    яч = out.get("cells") or {}
    c = яч.get("T03") or {}
    eq("В1 комбинированный: «Наличные 2730» и «Крипта 2570», крипта зелёным, два значка",
       (c.get("text"), c.get("greenPart"), c.get("mixed"), c.get("icons")),
       ("Наличные 2730 Крипта 2570", "Крипта 2570", True, 2))
    c = яч.get("T06") or {}
    eq("В2 крипта + перевод: «Крипта 600» и «Перевод 400»", (c.get("text"), c.get("greenPart")), ("Крипта 600 Перевод 400", "Крипта 600"))
    c = яч.get("T05") or {}
    eq("В3 наличные + перевод: «Наличные 500» и «Перевод 300», зелёного нет",
       (c.get("text"), c.get("greenPart")), ("Наличные 500 Перевод 300", ""))
    c = яч.get("T02") or {}
    eq("В4 криптой целиком — как было: «Крипта · 817.44 USDT · на кошельке», вся зелёная",
       (c.get("text"), c.get("wholeGreen"), c.get("mixed")), ("Крипта · 817.44 USDT · на кошельке", True, False))
    c = яч.get("T01") or {}
    eq("В5 наличный — как было: «Наличные»", (c.get("text"), c.get("wholeGreen"), c.get("mixed")), ("Наличные", False, False))
    src = open(PAGE, encoding="utf-8").read()
    eq("В6 карточка заказа рисует «Оплату» этой ячейкой",
       len(re.findall(r'<div class="dt-row-t">Оплата</div></div>\$\{ordPayCell\(real\)\}</div>', src)), 1)
    eq("В7 «ОПЛАЧЕНО КРИПТОЙ» в шапке карточки — только заказу криптой целиком",
       len(re.findall(r"\$\{real\.crypto && !ordPayParts\(real\) \? '<div [^']*'\+IC\('gem',12\)\+' ОПЛАЧЕНО КРИПТОЙ", src)), 1)

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(main())
