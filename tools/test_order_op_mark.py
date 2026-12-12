"""Заявку магазину правили операторы — видно в STAR, не правили — горит чек-лист
(владелец, 10 дек 2026: «у нас же операторы с утра не забивают заявку ну точнее
корректируют её вот а у меня в приложении star я не вижу редактировали оператора
эту заявку или нет … пусть пожалуйста там будет надпись отредактированная
оператором если они с утра её нет редактировали то пусть чеклист падает что
операторы заявку не редактировали»).

До правки сервер автора клетки не знал: правка из операторской ложилась в ту же
клетку, что и правка старшего и ответ магазина, а в хронологии подписывалась
словом «старший».

mongomock + настоящие operator_routes, stock_routes, owner_routes; страница —
исполнением её настоящих функций.

  A. Правка старшего из STAR отметки не ставит; правка из операторской ставит:
     когда (первая и последняя), кто, сколько раз; «Вернуть расчёт» оператора —
     тоже; снятие правок старшим отметку не стирает; в клетки заявки отметка
     не попадает; в хронологии правка оператора подписана оператором.
  B. Чек-лист: заявки нет — строки нет; заявка собрана, операторы не правили —
     красная строка «Заявку не редактировали · операторы», ведёт в заявку;
     отправлена без правок — тоже красная, и правка оператора ПОСЛЕ отправки
     её не гасит (в магазин ушла заявка без правок) — подпись говорит, когда
     отправили и когда правили; отправили заново — сделано; «сегодня не
     заказываем» — строки нет; оператор поправил до отправки — сделано, и
     отправка после этого строку не возвращает; собрали новую заявку — строка уже про
     неё, прежняя отметка не считается; про заявки, собранные до того, как
     сервер начал отмечать правки операторов, строка молчит; название строки
     не длиннее самого длинного из прежних (в строке оно в одну линию).
  C. STAR, страница «Заявка»: под состоянием строка «Отредактирована оператором
     в ЧЧ:ММ» (время Дубая), а если первая и последняя правки в разные минуты —
     «с ЧЧ:ММ до ЧЧ:ММ»; отметки нет — строки нет; открытая страница сама
     перерисовывается, когда отметка появилась или сдвинулась.
  D. Операторская шлёт имя оператора с правкой и со сбросом.

С 12 дек 2026 операторы правят только СОБРАННУЮ заявку, пока день закупки по
ней не прошёл по календарю Дубая (до того правилась и вчерашняя — см.
stock_routes.order_now): в A заявка смены собрана, а календарный день стоит на
дне смены; в B он стоит на учётном дне, чей чек-лист читаем, — иначе с полуночи
до десяти утра заявка, по которой закупали вчера, для операторов уже закрыта, и
пункты о правке падали бы по часам, а не по делу.

Тем же днём правка стала по районам: оператор правит свой район, и без имени за
планшетом правка не принимается (чей район — не узнать). Операторы здесь —
выдуманные старшие, им можно любой район; пункт A4 о странице без имени стал
отказом (A4a). Кто какой район правит — tools/test_op_order_parts.py.

    python3 tools/test_order_op_mark.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
os.environ.setdefault("OPERATOR_IDS", "501")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timezone, timedelta
from aiohttp.test_utils import make_mocked_request
from mongomock_motor import AsyncMongoMockClient
import db, operator_routes as OP, stock_routes as SR, owner_routes as orr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


def голый(h):
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return h


async def зови(h, path, body=None, кто="owner"):
    r = make_mocked_request("POST" if body is not None else "GET", path)
    if кто == "owner":
        r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    else:
        r["operator_id"] = 501
    if body is not None:
        r._read_bytes = json.dumps(body).encode()
    resp = await голый(h)(r)
    return resp.status, json.loads(resp.text)


async def заявка_у_старшего():
    return (await зови(SR.handle_order, "/api/owner/stock/order"))[1]


async def строки():
    _, d = await зови(orr.handle_checklist, "/api/owner/checklist")
    return d["rows"]


def сутки(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


async def собери(day, в_часу_utc):
    """Собранная заявка смены day: закупка назавтра, собрана под утро."""
    buy = сутки(day, 1)
    await db.zayavka_freeze_set(day, {"p-тест": {"jvc": {"have": 1, "norm": 3, "calc": 2, "suggested": 3}}}, buy)
    at = datetime.strptime(buy, "%Y-%m-%d").replace(hour=в_часу_utc, minute=3, tzinfo=timezone.utc)
    await db._db.zayavki.update_one({"_id": day}, {"$set": {"frozen_at": at}})
    return buy


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const page = [
  need(/\nfunction _utcDate\(iso\)\{[\s\S]*?\n\}\n/, '_utcDate'),
  need(/\nconst _hm = iso => \{[\s\S]*?\};\n/, '_hm'),
  need(/\nfunction _ordOpMark\(d\)\{[\s\S]*?\n\}\n/, '_ordOpMark'),
].join('\n');
const api = new Function(page + '\nreturn {_ordOpMark};')();
const out = {};
for (const [k, d] of Object.entries(JSON.parse(process.argv[3]))) out[k] = api._ordOpMark(d);
console.log(JSON.stringify(out));
"""


def страница(сцены):
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ); путь = f.name
    try:
        r = subprocess.run(["node", путь, os.path.join(ROOT, "owner", "index.html"),
                            json.dumps(сцены, ensure_ascii=False)], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(путь)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        return {"error": (r.stderr or r.stdout or "узел ничего не ответил")[-300:]}


async def main():
    db._db = AsyncMongoMockClient()["ambar_order_op_mark"]
    ДЕНЬ = "2026-09-20"
    SR._biz_day = lambda *a, **k: ДЕНЬ
    SR._cal_day = lambda *a, **k: ДЕНЬ       # закупка по заявке смены — завтра: её и правят
    SR.base_drop()
    await SR.freeze_order(ДЕНЬ)
    pid = next(iter(SR._catalog()))
    # За планшетом — выдуманные старшие операторы: настоящих имён в тесте нет.
    OP._people_for = lambda request, districts: [
        {"name": имя, "senior": True, "districts": [d["id"] for d in districts]}
        for имя in ("Тест-оператор 1", "Тест-оператор 2")]

    print("── A. отметка «правил оператор» ───────────────────────────────")
    eq("A1 заявку никто не трогал — отметки нет", (await заявка_у_старшего()).get("op_edit", "нет поля"), None)
    st, _ = await зови(SR.handle_order_edit, "/api/owner/stock/order/edit",
                       {"day": ДЕНЬ, "id": pid, "district": "jvc", "qty": "5", "as": "Тест-старший"})
    eq("A2 правка старшего из STAR принята, отметки оператора нет",
       (st, (await заявка_у_старшего()).get("op_edit", "нет поля")), (200, None))
    st, _ = await зови(OP.handle_op_order_edit, "/api/operator/stock/order/edit",
                       {"day": ДЕНЬ, "id": pid, "district": "jvc", "qty": "7", "as": "Тест-оператор 1"}, кто="op")
    m = (await заявка_у_старшего()).get("op_edit") or {}
    eq("A3 правка из операторской принята и оставила отметку: кто и сколько раз",
       (st, m.get("by"), m.get("n"), bool(m.get("at")), m.get("first_at") == m.get("at")),
       (200, "Тест-оператор 1", 1, True, True))
    первая = m.get("first_at")
    await asyncio.sleep(0.02)
    st, _ = await зови(OP.handle_op_order_edit, "/api/operator/stock/order/edit",
                       {"day": ДЕНЬ, "id": pid, "district": "jvc", "qty": "8", "as": "Тест-оператор 1"}, кто="op")
    m = (await заявка_у_старшего()).get("op_edit") or {}
    eq("A4 вторая правка: счёт растёт, первая минута на месте, последняя позже",
       (st, m.get("by"), m.get("n"), m.get("first_at") == первая, (m.get("at") or "") > (первая or "~")),
       (200, "Тест-оператор 1", 2, True, True))
    st, r = await зови(OP.handle_op_order_edit, "/api/operator/stock/order/edit",
                       {"day": ДЕНЬ, "id": pid, "district": "jvc", "qty": "9"}, кто="op")
    eq("A4a страница без имени: чей район — не узнать, отказ, отметка не сдвинулась",
       (st, r.get("error"), ((await заявка_у_старшего()).get("op_edit") or {}).get("n"),
        (await db.zayavka_edits(ДЕНЬ)).get(pid, {}).get("jvc")), (403, "not_yours", 2, 8))
    st, _ = await зови(OP.handle_op_order_reset, "/api/operator/stock/order/reset",
                       {"day": ДЕНЬ, "id": pid, "as": "Тест-оператор 2"}, кто="op")
    m = (await заявка_у_старшего()).get("op_edit") or {}
    eq("A5 «Вернуть расчёт» из операторской — тоже правка оператора", (st, m.get("by"), m.get("n")),
       (200, "Тест-оператор 2", 3))
    st, _ = await зови(SR.handle_order_reset, "/api/owner/stock/order/reset", {"day": ДЕНЬ, "as": "Тест-старший"})
    m = (await заявка_у_старшего()).get("op_edit") or {}
    eq("A6 старший снял все правки — отметка оператора осталась", (st, m.get("n")), (200, 3))
    eq("A7 в клетки заявки отметка не попала", await db.zayavka_edits(ДЕНЬ), {})
    кто = [x.get("who") for x in await db._db.supply_events.find(
        {"day": ДЕНЬ, "kind": {"$in": ["order_edit", "order_reset"]}}).sort("at", 1).to_list(length=20)]
    eq("A8 хронология: старший своим именем, оператор — оператором",
       кто, ["Тест-старший", "Тест-оператор 1 · оператор", "Тест-оператор 1 · оператор", "Тест-оператор 2 · оператор",
             "Тест-старший"])
    _, у_оп = await зови(OP.handle_op_order, "/api/operator/stock/order", кто="op")
    eq("A9 оператор читает ту же заявку", (у_оп.get("day"), (у_оп.get("op_edit") or {}).get("n")), (ДЕНЬ, 3))

    print("── B. строка чек-листа ────────────────────────────────────────")
    await db._db.zayavki.delete_many({}); await db._db.zayavka_edits.delete_many({})
    now = datetime.now(orr.DUBAI_TZ)
    day = orr._biz_day_start(now).date().isoformat()
    вчера, завтра = сутки(day, -1), сутки(day, 1)
    SR._cal_day = lambda *a, **k: day        # день закупки заявки смены «вчера» ещё идёт
    есть = lambda rows: next((r for r in rows if r["id"] == "order_ops"), None)
    eq("B1 заявку ещё не собирали — строки нет", есть(await строки()), None)
    # День без собранной заявки: документ есть, основы нет — это не заявка.
    await db._db.zayavki.insert_one({"_id": вчера, "buy_day": day, "base": {}})
    eq("B1a документ дня без самой заявки — строки нет", есть(await строки()), None)
    await db._db.zayavki.delete_many({})

    await собери(вчера, 2)          # закупка сегодня, собрана в 06:03 по Дубаю
    rows = await строки(); r = есть(rows) or {}
    eq("B2 собрана, операторы не правили — красная строка, ведёт в заявку",
       (r.get("t"), r.get("state"), r.get("go"), r.get("n"), r.get("order_day")),
       ("Заявку не редактировали", "now", "order", 1, вчера))
    eq("B3 подпись: кто, на какой день и когда собрана", r.get("s"),
       f"операторы · на {orr._day_human(day)} · собрана в 06:03")
    ids = [x["id"] for x in rows]
    eq("B4 стоит прямо перед «Заявка в магазин»",
       ids.index("order_ops") + 1 == ids.index("order_sent") if "order_ops" in ids else None, True)

    await db.checklist_set(day, "order_sent", True, "1")
    r = есть(await строки()) or {}
    eq("B5 отправили в магазин без правок операторов — строка красная и говорит об этом",
       (r.get("state"), r.get("s")), ("late", f"операторы · на {orr._day_human(day)} · отправлена в магазин"))
    # Правка оператора уже после отправки: в магазин ушла заявка без неё.
    await asyncio.sleep(0.03)
    await зови(OP.handle_op_order_edit, "/api/operator/stock/order/edit",
               {"day": вчера, "id": pid, "district": "jvc", "qty": "3", "as": "Тест-оператор 1"}, кто="op")
    r = есть(await строки()) or {}
    eq("B5a оператор правил только после отправки — строка остаётся красной",
       (r.get("state"), r.get("t"), r.get("n")), ("late", "Заявку не редактировали", 1))
    eq("B5b подпись: когда отправлена и когда правили",
       bool(re.fullmatch(r"операторы · отправлена в \d\d:\d\d · правили в \d\d:\d\d", r.get("s") or "")), True)
    await asyncio.sleep(0.03)
    await db.checklist_set(day, "order_sent", True, "1")
    eq("B5c отправили заново, уже с правками, — сделано", (есть(await строки()) or {}).get("state"), "done")
    await db.checklist_set(day, "order_sent", False, "1")
    eq("B5d отметку отправки сняли — правка есть, сделано", (есть(await строки()) or {}).get("state"), "done")
    await db._db.zayavka_edits.delete_many({})

    await db.checklist_set(day, "order_skip", True, "1")
    eq("B6 «сегодня не заказываем» — строки нет", есть(await строки()), None)
    await db.checklist_set(day, "order_skip", False, "1")

    await зови(OP.handle_op_order_edit, "/api/operator/stock/order/edit",
               {"day": вчера, "id": pid, "district": "jvc", "qty": "4", "as": "Тест-оператор 1"}, кто="op")
    r = есть(await строки()) or {}
    eq("B7 оператор поправил — сделано", (r.get("state"), r.get("t"), r.get("n")),
       ("done", "Заявку отредактировали", 0))
    await asyncio.sleep(0.03)
    await db.checklist_set(day, "order_sent", True, "1")
    eq("B7a отправили после правок оператора — по-прежнему сделано", (есть(await строки()) or {}).get("state"), "done")
    await db.checklist_set(day, "order_sent", False, "1")
    eq("B8 в счёте чек-листа строка сделанная, красной её нет",
       (r.get("state") in ("now", "late"),
        (r.get("s") or "").startswith(f"операторы · на {orr._day_human(day)} · в ")), (False, True))

    await собери(day, 2)            # под утро собрали новую: закупка завтра
    r = есть(await строки()) or {}
    eq("B9 собрана новая заявка — строка про неё, прежняя отметка не в счёт",
       (r.get("state"), r.get("order_day"), r.get("s")),
       ("now", day, f"операторы · на {orr._day_human(завтра)} · собрана в 06:03"))
    await db.checklist_set(завтра, "order_skip", True, "1")
    eq("B10 по новой «не заказываем» (отметка дня закупки) — строки нет", есть(await строки()), None)
    await db.checklist_set(завтра, "order_skip", False, "1")
    await зови(SR.handle_order_edit, "/api/owner/stock/order/edit",
               {"day": day, "id": pid, "district": "jvc", "qty": "2", "as": "Тест-старший"})
    eq("B11 правка старшего строку не гасит", (есть(await строки()) or {}).get("state"), "now")
    await зови(OP.handle_op_order_reset, "/api/operator/stock/order/reset",
               {"day": day, "as": "Тест-оператор 2"}, кто="op")
    eq("B12 оператор тронул новую — сделано", (есть(await строки()) or {}).get("state"), "done")
    # Заявки, собранные до отметок: про них сервер не знает, правили или нет.
    было = getattr(orr, "CHK_ORDER_OPS_FROM", None)      # на прежнем коде отсчёта нет — пункты упадут, а не тест
    await db._db.zayavka_edits.delete_many({})
    try:
        orr.CHK_ORDER_OPS_FROM = сутки(day, 1)
        eq("B13 заявка собрана до начала отметок — строки нет", есть(await строки()), None)
        orr.CHK_ORDER_OPS_FROM = day
        eq("B14 с заявки дня отсчёта строка есть", (есть(await строки()) or {}).get("state"), "now")
    finally:
        orr.CHK_ORDER_OPS_FROM = было
    eq("B15 отсчёт — с заявки смены 9 декабря", было, "2026-12-09")
    длина = max(len(t) for t in ("Смена открыта / закрыта", "Не внесены цены в прайс", "Бутылки без QR — остаток"))
    eq("B16 название не длиннее самого длинного из прежних (одна линия с отточием)",
       [t for t in ("Заявку не редактировали", "Заявку отредактировали") if len(t) > длина], [])

    print("── C. STAR: надпись на странице «Заявка» ──────────────────────")
    out = страница({"есть": {"op_edit": {"at": "2026-12-10T02:59:12.345000", "by": "Тест-оператор 1", "n": 4}},
                    "одна_минута": {"op_edit": {"at": "2026-12-10T02:59:48", "first_at": "2026-12-10T02:59:02", "n": 2}},
                    "утро": {"op_edit": {"at": "2026-12-10T02:59:12", "first_at": "2026-12-10T02:17:40", "n": 174}},
                    "нет": {"op_edit": None}, "старый_сервер": {}, "без_времени": {"op_edit": {"at": ""}}})
    eq("C1 страница исполняется", out.get("error"), None)
    eq("C2 правили — строка со временем Дубая", out.get("есть"),
       '<p class="oc-op">Отредактирована оператором в 06:59</p>')
    eq("C2a первая и последняя правки в одну минуту — одно время", out.get("одна_минута"),
       '<p class="oc-op">Отредактирована оператором в 06:59</p>')
    eq("C2b правили всё утро — с первой правки до последней", out.get("утро"),
       '<p class="oc-op">Отредактирована оператором с 06:17 до 06:59</p>')
    eq("C3 не правили — строки нет", (out.get("нет"), out.get("старый_сервер"), out.get("без_времени")), ("", "", ""))
    html = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    блок = re.search(r'<div class="oc-phase">.*?</div></div>', html, re.S)
    eq("C4 строка стоит в блоке состояния заявки, после его подписи",
       bool(блок and re.search(r"ph\.s \? `<p>\$\{escS\(ph\.s\)\}</p>` : ''\}(?:\$\{общий \? '' : _ordPartsChips\(d\)\})?"
                               r"\$\{_ordOpMark\(d\)\}</div></div>", блок.group(0))), True)
    eq("C5 у строки свой цвет", "#ambar-order-completed .oc-phase p.oc-op{color:var(--oc-gold)}" in html, True)
    тик = re.search(r"async function ordLiveTick\(\)\{[\s\S]*?\n\}\n", html)
    eq("C6 открытая страница перечитывает заявку и замечает новую отметку оператора",
       bool(тик and re.search(r"const sig = x => JSON\.stringify\(\[[^;]*\(x\.op_edit \|\| \{\}\)\.at", тик.group(0))), True)

    print("── D. операторская шлёт имя оператора ─────────────────────────")
    js = open(os.path.join(ROOT, "operator", "order.js"), encoding="utf-8").read()
    eq("D1 имя берётся из выбранного оператора", bool(re.search(r"const me = \(\) => \{ try\{ return curOp \|\| ''; \}", js)), True)
    eq("D2 едет с правкой клетки", bool(re.search(r"/stock/order/edit'[\s\S]{0,200}qty: String\(val\), as: me\(\)\}", js)), True)
    eq("D3 едет со сбросом", bool(re.search(r"/stock/order/reset'[\s\S]{0,120}body: \{day, id: pid, as: me\(\)\}", js)), True)
    eq("D3a и с районом («Не везём сюда»)",
       bool(re.search(r"/stock/order/district'[\s\S]{0,120}body: \{day, district: x\.id, off, as: me\(\)\}", js)), True)
    стр = open(os.path.join(ROOT, "operator", "index.html"), encoding="utf-8").read()
    v = re.search(r'<script src="order\.js\?v=(\d+)"', стр)
    eq("D4 страница оператора подключает новый файл заявки, а не тот, что остался в телефоне",
       bool(v and int(v.group(1)) >= 7), True)

    print("ИТОГ:", "все прошли" if not FAIL else f"провалено {len(FAIL)}: {FAIL}")
    return 1 if FAIL else 0


sys.exit(asyncio.run(main()))
