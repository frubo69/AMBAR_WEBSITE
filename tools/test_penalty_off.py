"""Снять штраф или удержание с человека — из любого места, где они видны; перевод из РП — в «Истории РП−».

Владелец, 21 дек 2026 (шесть снимков STAR: просмотр списания, «Брак / бой / утеря», «История штрафов»,
«Дисциплина», «История РП−», «История» человека в «Зарплатах»):
  «сделай так чтобы в любом из этих мест можно было снимать штраф или удержание с человека / сейчас нет
   такого инструмента»;
  «почему в истории рп- не отображается перевод с рп в барракуду который я сделал? любой перевод из рп
   должен отображаться там в истории, а не только в истории переводов».

Что было. Штраф и свободное удержание снимались только из «Истории штрафов». Удержание по списанию — нигде:
его строка в истории отвечала «меняется в „Списаниях“», а у списания с удержанием кнопки не было. События
«Дисциплины» и карточки истории человека не нажимались. «История РП−» показывала только расходы.

Исполняется настоящее: ручки сервера — через настоящее приложение aiohttp на базе в памяти; функции страницы
из owner/index.html — в node, настоящим клиентом ручек (owner/api.js) против этого же сервера. Ожидаемое —
вторым счётом: из того, что тест сам положил. Имена выдуманные, район настоящий (в выводе — код).

  А. Сервер: запись штрафа и удержания одним видом в «Истории штрафов», на «Дисциплине» и в ленте человека;
     снять удержание по списанию с одного человека (drop) — доли остальных, время, автор и заметка записи
     остаются; повтор ничего не меняет; «Удержание снято» уходит тому, с кого сняли, а не автору списания.
  Б. Страница: перевод из РП — строкой «Истории РП−» и в её счёте, под фильтром — нет; «Отменить» у перевода;
     страница записи из «Истории штрафов», с «Дисциплины» и из ленты человека, назад — туда же и на то же
     место; «Снять удержание» у удержания по списанию, в просмотре списания и крестиком в списке удержаний
     человека; вопрос из просмотра снимка стоит выше просмотра (порядок слоёв — по таблице стилей).
  В. Чуткость: испорченные правила сервера и страницы тест ловит пунктами.

    python3 tools/test_penalty_off.py            (PENALTY_OFF_FAST=1 — без порч)
    AMBAR_PAGE=/путь/к/прежней/owner/index.html python3 tools/test_penalty_off.py
"""
import asyncio, inspect, json, os, re, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import bizday, db, discipline, finance_pay, finance_routes as fr      # noqa: E402
import owner_auth, owner_routes, backdate, rates, fin_start, tron     # noqa: E402
import crypto_book as cb, config_staff as staff, wallet_routes as wr  # noqa: E402
import stock_routes as SR, stock_value as SV, pay_notify              # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES          # noqa: E402

СТРАНИЦА = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
СЕГОДНЯ, СТАРТ, М = "2026-12-21", "2026-11-01", "2026-12"
РАЙОН = next(i for i in OFFICE_IDS if OFFICE_CODES.get(i) == "B3")
ВОД1, ВОД2, ВОД3 = "Тест-водитель 1", "Тест-водитель 2", "Тест-водитель 3"
СТАРШИЙ, STAR = "Тест-старший", "STAR Тест"        # STAR — подпись учётки, человеком команды не является
H = {"Authorization": "tma 1"}

FAIL, ВСЕГО, ТИХО = [], [0], [False]
def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += not ТИХО[0]               # пункты прогонов с порчами не считаются
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)
def раздел(t):
    if not ТИХО[0]:
        print(t)

# ── Ничего наружу: сообщения людям — в список теста ─────────────────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
if hasattr(owner_auth, "install_alerter"):
    owner_auth.install_alerter(None)
ПИСЬМА = []
async def _молча(*a, **k): return None
async def _письмо(кому, текст, *a, **k):
    ПИСЬМА.append((str(кому or ""), str(текст or "").split("\n")[0]))
backdate.notify = _молча
pay_notify.tell_safe = _письмо
fr._pn.tell_safe = _письмо
owner_routes.notify_owners = _молча
owner_routes.tg_edit_caption = _молча
async def _курс(): return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
rates.get_rates = _курс
wr._rate = lambda: 3.5
wr.TRON_RECEIVE_ADDRESS = "TTestWallet00000000000000000000001"
async def _old(): return []
wr.old_addresses = _old
async def _bal(a): return {"usdt": 0, "trx": 0, "unknown": False}
async def _tr(a, limit=200, pages=6, min_ts=0): return []
tron.get_balance, tron.get_transfers = _bal, _tr
async def _собрано(day, *a, **k): return [], []
fr._cash_wait = _собрано
for _m in (fr, SR):
    _m._biz_day = lambda *a, **k: СЕГОДНЯ
bizday.biz_day = lambda *a, **k: СЕГОДНЯ
async def _цены(): return {}
SV.cost_map = _цены
# расписание — не об этом тест: люди — вписанные в «Зарплаты»
staff.SENIOR_OPERATORS = []
staff.operators = lambda: []
staff.operator_names = lambda: []
staff.all_drivers = lambda: []
staff.all_driver_names = lambda: []
staff.roster_rows = lambda: []
staff.AWAY.clear()
staff.sync_away = _молча


# ── Сценарий ─────────────────────────────────────────────────────────────────
def статья(lid, name, group="", kind="", plan=1000):
    return {"_id": lid, "month": М, "name": name, "kind": kind, "plan": plan, "period": 1, "next": "",
            "span": 0, "cur": "AED", "ord": 0, "due": 0, "note": "", "group": group}
СТАТЬИ = [статья("X12", "Хозтовары"), статья("B1_12", "Аренда B1", group="rent", plan=40000)]     # район — кодом

# Списания: (ключ, день, вид, товар, количество, автор, своё, состояние, удержание)
#   удержание — (с кого, сумма, заметка) или список долей [(с кого, сумма), …]
СПИСАНИЯ = [
    ("W1", "2026-12-06", "бой", "Тест-пиво 0.33 can", 0.5, ВОД2, False, "ok", (ВОД1, 58, "уронил")),
    ("W2", "2026-12-12", "потеря", "Тест-виски", 2, STAR, True, "ok", [(ВОД1, 200), (ВОД2, 100)]),
    ("W3", "2026-12-14", "брак", "Тест-вино", 3, STAR, True, "ok", [(ВОД1, 30), (ВОД2, 30), (ВОД3, 30)]),
    ("W4", "2026-12-15", "бой", "Тест-джин", 1, ВОД3, False, "ok", None),
    ("W5", "2026-12-16", "бой", "Тест-ром", 1, ВОД3, False, "pending", None),
    ("W6", "2026-11-20", "бой", "Тест-водка", 1, ВОД1, False, "ok", (ВОД1, 120, "")),
    ("W7", "2026-12-18", "бой", "Тест-текила", 1, ВОД2, False, "ok", (ВОД2, 75, "")),
]
# Штрафы и свободные удержания: (ключ, человек, вид, сумма, день, с какого месяца, причина, заметка)
ШТРАФЫ = [
    ("F1", ВОД1, "fine", 200, "2026-12-19", "this", "Смена не закрыта", ""),
    ("F2", ВОД1, "hold", 300, "2026-12-20", "this", "", "за форму"),
    ("F3", ВОД2, "fine", 150, "2026-11-28", "2026-11", "Опоздание · 20 минут", ""),      # задним числом
    ("F4", ВОД1, "fine", 100, "2026-12-10", "this", "Неправильная парковка", ""),         # будет амнистия
]
# Записи книги: расходы и переводы (ключ, тело запроса)
ЗАПИСИ = [
    ("X1", {"day": "2026-12-05", "book": "rp", "amount": 500, "line": "X12", "pay": "cash", "comment": "мыло"}),
    ("X2", {"day": "2026-12-07", "book": "rp", "amount": 31000, "line": "B1_12", "pay": "cash"}),
    ("T1", {"day": "2026-12-07", "book": "mv", "amount": 9000, "from": "rp", "to": "b", "comment": "за товар"}),
    ("X3", {"day": "2026-12-09", "book": "rp", "amount": 300, "line": "", "pay": "cash", "comment": "Без статьи"}),
    ("T2", {"day": "2026-12-09", "book": "mv", "amount": 4000, "from": "rp", "to": "np"}),
    ("T3", {"day": "2026-12-10", "book": "mv", "amount": 1000, "from": "np", "to": "rp"}),     # в РП — не «из РП»
    ("T4", {"day": "2026-12-11", "book": "mv", "amount": 500, "from": "b", "to": "np"}),       # мимо РП
]
КРИПТА = {"_id": "T5", "day": "2026-12-12", "book": "mv", "amount": 700, "from": "rp", "to": "np", "pay": "crypto",
          "comment": "", "who": "", "line": "", "kind": "", "by": СТАРШИЙ}

_N = [0]


async def база():
    _N[0] += 1
    db._db = AsyncMongoMockClient()[f"penalty_off_{_N[0]}"]
    del ПИСЬМА[:]
    await db.setting_set(cb.KEY, {"start_ts": int(datetime(2026, 10, 1, tzinfo=timezone.utc).timestamp() * 1000),
                                  "open_aed": 0, "rate": 3.5})
    await fin_start.set_day(СТАРТ, "тест")
    await db.fin_month_set("2026-11", {"rp_open": 200000, "safe_b_open": 1000, "budget_carried": True})
    for s in СТАТЬИ:
        await db.fin_budget_set(dict(s))
    for n in (ВОД1, ВОД2, ВОД3):
        await db.fin_person_set(n, {"role": "driver", "manual": True})


class Сервер:
    def __init__(self, cl):
        self.cl = cl

    async def зови(self, метод, путь, body=None, params=None, headers=H):
        r = await self.cl.request(метод, путь, json=body, params=params, headers=headers)
        try:
            j = await r.json()
        except Exception:                             # noqa: BLE001 — ручки нет: 404 текстом, пункт проваливается
            j = {}
        return r.status, json.loads(json.dumps(j, default=str))

    async def книга(self, month=М):
        return (await self.зови("GET", "/api/owner/finance/book", params={"month": month}))[1]

    async def дисциплина(self, days=90):
        return (await self.зови("GET", "/api/owner/finance/discipline", params={"days": str(days)}))[1]

    async def лента(self, name, month=М):
        return (await self.зови("GET", "/api/owner/finance/book/pay/history", params={"name": name, "month": month}))[1]

    async def списания(self):
        return (await self.зови("GET", "/api/owner/stock/writeoffs", params={"days": "30", "day": СЕГОДНЯ}))[1]

    async def удержать(self, wid, body, headers=H):
        return await self.зови("POST", f"/api/owner/stock/writeoff/{wid}/compensate", {"as": СТАРШИЙ, **body}, headers=headers)


async def набор(S):
    """Что лежит в базе до нажатий: списания (записью в базу тем же видом, каким их пишет db.writeoff_add),
    удержания по ним, штрафы, расходы и переводы — настоящими ручками."""
    ID = {}
    t0 = datetime.now(timezone.utc)                              # «Списания» — окно в 30 дней от настоящего «сейчас»
    for i, (k, day, kind, name, qty, by, own, state, comp) in enumerate(СПИСАНИЯ):
        ID[k] = await db.writeoff_add({"day": day, "kind": kind, "name": name, "item": "", "qty": qty, "by": by, "own": own,
                                       "district": РАЙОН, "district_code": "B3", "note": "", "state": state,
                                       "at": t0 - timedelta(days=20 - i)})
        if isinstance(comp, tuple):
            st, _ = await S.удержать(ID[k], {"who": comp[0], "amount": comp[1], "note": comp[2]})
            assert st == 200, (k, st)
        elif comp:
            st, _ = await S.удержать(ID[k], {"who": ", ".join(x[0] for x in comp), "amount": sum(x[1] for x in comp),
                                            "split": [{"who": a, "amount": b} for a, b in comp]})
            assert st == 200, (k, st)
    for k, name, kind, amount, day, frm, reason, note in ШТРАФЫ:
        st, r = await S.зови("POST", "/api/owner/finance/book/pay/item",
                             {"name": name, "kind": kind, "amount": amount, "day": day, "from": frm, "month": М,
                              "reason": reason, "note": note, "as": СТАРШИЙ})
        assert st == 200, (k, st, r)
        ID[k] = r["id"]
    st, _ = await S.зови("DELETE", "/api/owner/finance/book/pay/item", {"id": ID["F4"], "month": М, "as": СТАРШИЙ})
    assert st == 200
    await db._db.fine_pending.insert_many([
        {"_id": f"geo_off:2026-12-17:{ВОД1}", "kind": "geo_off", "name": ВОД1, "day": "2026-12-17", "status": "pending",
         "amount": 200, "times": ["21:05"]},
        {"_id": f"geo_off:2026-12-11:{ВОД1}", "kind": "geo_off", "name": ВОД1, "day": "2026-12-11", "status": "declined",
         "amount": 200, "times": ["20:00"]}])
    for k, body in ЗАПИСИ:
        st, r = await S.зови("POST", "/api/owner/finance/book/entry", {"as": СТАРШИЙ, "comment": "", "who": "", **body})
        assert st == 200, (k, st, r)
        ID[k] = r["id"]
    # перевод криптой из кармана РП — тем же видом, каким его пишет ручка (на кошельке теста крипты нет)
    await db.fin_entry_add({**КРИПТА, "at": datetime.now(timezone.utc)})
    ID["T5"] = "T5"
    del ПИСЬМА[:]
    return ID


async def comp(wid):
    """Удержание в самом списании: (с кого, сумма, доли, заметка, кто записал, когда); нет его — None."""
    c = (await db.writeoff_get(wid) or {}).get("comp") or {}
    if not c:
        return None
    return (c.get("who"), c.get("amount"), [(x["who"], x["amount"]) for x in c.get("split") or []],
            c.get("note"), c.get("by_name"), str(c.get("at")))


def часть(c, a=None, b=None):
    """Срез удержания; удержания нет — срез из «ничего» (пункт провалится, прогон не упадёт)."""
    return (c or (None,) * 6)[a:b]


def событие(disc, iid):
    """Событие «Дисциплины» с записью iid; нет такого — пустое."""
    return next((x for p in disc.get("people") or [] for x in p["rows"] if (x.get("item") or {}).get("id") == iid), {})


def минус(book, name):
    return next((p.get("minus") for p in (book.get("pay") or {}).get("people") or [] if p.get("name") == name), None)


def общее(a, b, поля):
    return {k: (a.get(k), b.get(k)) for k in поля if a.get(k) != b.get(k)}


# ── А. Сервер ────────────────────────────────────────────────────────────────
ПОЛЯ_ЛЕНТЫ = ("id", "kind", "amount", "per_month", "start", "day", "note", "reason", "src", "auto", "cancelled",
              "cancelled_day", "left", "done", "name", "by", "cancelled_by", "was", "wid")


async def сервер(S):
    раздел("── А. Сервер ──────────────────────────────────────────────────")
    ID = await набор(S)
    book, disc, лента1 = await S.книга(), await S.дисциплина(), await S.лента(ВОД1)
    Hi = {h["id"]: h for h in (book.get("pay") or {}).get("history") or []}
    Di = {r["item"]["id"]: r for p in disc.get("people") or [] for r in p["rows"] if r.get("item")}
    Li = {r["id"]: r for r in лента1.get("rows") or [] if r.get("type") == "item"}
    wo = lambda k, i=0: f"wo:{ID[k]}:{i}"                                         # noqa: E731

    раздел("  · одна запись — одним видом на все места")
    eq("в «Истории штрафов» — штрафы, удержания и доли удержаний по списаниям",
       sorted((h["name"], h["kind"], h["amount"], h["src"], "амнистия" if h["cancelled"] else "прощён" if h["declined"] else "") for h in Hi.values()),
       sorted([(ВОД1, "fine", 200, "", ""), (ВОД1, "hold", 300, "", ""), (ВОД2, "fine", 150, "", ""),
               (ВОД1, "fine", 100, "", "амнистия"), (ВОД1, "fine", 200, "", "прощён"),      # прощённое решение — исход без записи
               (ВОД1, "hold", 58, "writeoff", ""), (ВОД1, "hold", 200, "writeoff", ""), (ВОД2, "hold", 100, "writeoff", ""),
               (ВОД1, "hold", 30, "writeoff", ""), (ВОД2, "hold", 30, "writeoff", ""), (ВОД3, "hold", 30, "writeoff", ""),
               (ВОД1, "hold", 120, "writeoff", ""), (ВОД2, "hold", 75, "writeoff", "")]))
    eq("событие «Дисциплины» со штрафом, удержанием или амнистией несёт ту же запись, что «История штрафов»",
       (sorted(Di) == sorted(ID[k] for k in ("F1", "F2", "F3", "F4")), {k: v["item"] == Hi.get(k) for k, v in Di.items()}),
       (True, {ID[k]: True for k in ("F1", "F2", "F3", "F4")}))
    eq("решения без записи в зарплатах (ждёт, прощён) записи не несут",
       sorted((r["state"], "item" in r) for p in disc.get("people") or [] for r in p["rows"] if r["state"] in ("pending", "forgiven")),
       [("forgiven", False), ("pending", False)])
    eq("числа «Дисциплины» прежние: назначено три на 650, ждёт одно, прощено одно; удержаний по списаниям в ней нет",
       (disc.get("totals"), sorted((p["name"], p["fines"], p["sum"], p["amnesty"], p["pending"], p["forgiven"]) for p in disc.get("people") or [])),
       ({"fines": 3, "sum": 650, "pending": 1, "forgiven": 1, "meal": 0}, [(ВОД1, 2, 500, 1, 1, 1), (ВОД2, 1, 150, 0, 0, 0)]))
    мои = [k for k, v in Hi.items() if v["name"] == ВОД1 and not v["declined"] and not v["meal"]]
    eq("лента человека: его штрафы и удержания — теми же полями, что в «Истории штрафов» (чьё, кто записал, кто снял, с какого списания)",
       (sorted(k for k, r in Li.items() if r["kind"] in ("fine", "hold")) == sorted(мои),
        {k: общее(Li[k], Hi[k], ПОЛЯ_ЛЕНТЫ) for k in мои if k in Li and общее(Li[k], Hi[k], ПОЛЯ_ЛЕНТЫ)}), (True, {}))
    eq("удержание по списанию в ленте знает своё списание", (Li.get(wo("W1"), {}).get("wid"), Li.get(wo("W6"), {}).get("wid"), Li.get(wo("W6"), {}).get("start")),
       (ID["W1"], ID["W6"], "2026-11"))

    раздел("  · снять удержание по списанию с одного человека")
    eq("в декабре с первого водителя снимается 200 + 300 + 58 + 200 + 30", минус(book, ВОД1), 788)
    до = await comp(ID["W1"])
    eq("без входа — отказ, удержание на месте", ((await S.удержать(ID["W1"], {"drop": ВОД1}, headers={}))[0], await comp(ID["W1"]) == до), (401, True))
    st, r = await S.удержать(ID["W1"], {"drop": ВОД1})
    book = await S.книга()
    eq("одно удержание: снято, в списании его нет, из истории запись ушла, с зарплаты на 58 меньше",
       (st, r.get("dropped"), r.get("comp"), await comp(ID["W1"]), wo("W1") in {h["id"] for h in book["pay"]["history"]}, минус(book, ВОД1)),
       (200, {"who": ВОД1, "amount": 58}, None, None, False, 730))
    eq("«Удержание снято» — тому, с кого сняли, а не автору списания", ПИСЬМА, [(ВОД1, "✅ Удержание снято")])
    del ПИСЬМА[:]
    до = await comp(ID["W2"])
    st, r = await S.удержать(ID["W2"], {"drop": ВОД1})
    book = await S.книга()
    eq("двое виноватых, сняли с одного: второму его 100 остаются — обычным удержанием, без раскладки",
       (st, r.get("dropped"), await comp(ID["W2"]), sorted((h["name"], h["amount"]) for h in book["pay"]["history"] if h.get("wid") == ID["W2"])),
       (200, {"who": ВОД1, "amount": 200}, (ВОД2, 100, [], *часть(до, 3)), [(ВОД2, 100)]))
    eq("кто записал удержание и когда — как были", (часть(await comp(ID["W2"]), 4), часть(до, 4)[0]), (часть(до, 4), СТАРШИЙ))
    eq("сообщение — одному, с кого сняли", ПИСЬМА, [(ВОД1, "✅ Удержание снято")])
    del ПИСЬМА[:]
    st, r = await S.удержать(ID["W3"], {"drop": ВОД2})
    eq("трое виноватых, сняли с одного: двое остаются со своими долями",
       (st, r.get("dropped"), часть(await comp(ID["W3"]), 0, 3)), (200, {"who": ВОД2, "amount": 30}, (f"{ВОД1}, {ВОД3}", 60, [(ВОД1, 30), (ВОД3, 30)])))
    del ПИСЬМА[:]
    до = await comp(ID["W3"])
    st, r = await S.удержать(ID["W3"], {"drop": ВОД2})
    eq("нажали второй раз — не ошибка и ничего не меняет, сообщения нет", (st, r.get("dropped"), await comp(ID["W3"]) == до, ПИСЬМА), (200, None, True, []))
    st, r = await S.удержать(ID["W4"], {"drop": ВОД3})
    eq("у списания без удержания снимать нечего — тоже не ошибка", (st, r.get("dropped"), await comp(ID["W4"])), (200, None, None))
    st, r = await S.удержать("нет-такого", {"drop": ВОД1})
    st2, r2 = await S.удержать(ID["W5"], {"drop": ВОД3})
    eq("списания нет — 404; ждёт решения — 409", ((st, r.get("error")), (st2, r2.get("error"))), ((404, "not_found"), (409, "not_approved")))

    раздел("  · снять удержание целиком и поставить — сообщения")
    st, _ = await S.удержать(ID["W3"], {"who": "", "amount": 0})
    eq("сняли целиком с двоих — «Удержание снято» каждому, автору списания (учётке STAR) ничего",
       (st, await comp(ID["W3"]), sorted(ПИСЬМА)), (200, None, [(ВОД1, "✅ Удержание снято"), (ВОД3, "✅ Удержание снято")]))
    del ПИСЬМА[:]
    st, _ = await S.удержать(ID["W3"], {"who": "", "amount": 0})
    eq("снимать нечего — никому ничего", (st, ПИСЬМА), (200, []))
    st, _ = await S.удержать(ID["W4"], {"who": ВОД3, "amount": 40})
    eq("поставили удержание — «С вас удержано» человеку, как было", (st, часть(await comp(ID["W4"]), 0, 2), ПИСЬМА), (200, (ВОД3, 40), [(ВОД3, "📎 С вас удержано 40 AED")]))

    раздел("  · амнистия и возврат штрафа видны на «Дисциплине» той же записью")
    st, r = await S.зови("DELETE", "/api/owner/finance/book/pay/item", {"id": ID["F1"], "month": М, "as": СТАРШИЙ})
    d1 = событие(await S.дисциплина(), ID["F1"])
    h1 = next((h for h in ((r.get("book") or {}).get("pay") or {}).get("history") or [] if h["id"] == ID["F1"]), {})
    eq("сняли штраф: в истории амнистия, на «Дисциплине» — амнистия с той же записью",
       (st, h1.get("cancelled"), h1.get("cancelled_by"), d1.get("state"), d1.get("item") == h1), (200, True, СТАРШИЙ, "amnesty", True))
    st, r = await S.зови("POST", "/api/owner/finance/book/pay/item/restore", {"id": ID["F1"], "month": М, "as": СТАРШИЙ})
    d1 = событие(await S.дисциплина(), ID["F1"])
    eq("вернули — снова штраф", (st, d1.get("state"), (d1.get("item") or {}).get("cancelled")), (200, "fine", False))
    return ID


# ── Б. Страница ──────────────────────────────────────────────────────────────
def _функция(src, имя):
    for заголовок in (f"async function {имя}(", f"function {имя}("):
        i = src.find("\n" + заголовок)
        if i >= 0:
            i += 1
            break
    else:
        raise ValueError(имя)
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def _до_точки(src, начало):
    """«const X = …;» целиком, хоть в одну строку, хоть в несколько."""
    i = src.index("\n" + начало) + 1
    m = re.compile(r";[ \t]*(?://[^\n]*)?\n").search(src, i)          # за «;» может стоять пояснение
    if not m:
        raise ValueError(начало)
    return src[i:m.start() + 1]


ФУНКЦИИ = ("escS", "fbFmt", "fbFmtN", "fbCls", "fbDayT", "fbMonthT", "fbMonthGen", "fbCur", "fbStale", "fbLoad", "fbApply", "fbDropFrom",
           # «История РП−»
           "fbSelHit", "fbSelFit", "fbHistRows", "fbHistHtml", "fbHistRow", "fbHistMvRow", "fbPayWayT", "rpoStat", "rpoSummary",
           "fbEntryInfo", "fbEntryAsk", "fbEntryDel",
           # страница записи
           "fbPenOn", "fbPenExit", "fbPenUi", "fbPenCur", "fbPenGo", "fbPenWhoCard", "fbPenAmtSec", "fbPenCmtSec", "fbPenCatOf",
           "fbPenStale", "fbPenEdit", "fbPenReview", "fbPenFoot", "fbPenNb", "fbPenHistDay", "fbMonthAdd", "fbReread", "navFlow", "pysTick", "pyrBody",
           # «Дисциплина»
           "fbDiscOpen", "fbDiscPaint", "fbDiscToggle", "fbDiscItem", "fbWorkDm", "fbWorkDay", "pluralize",
           # лента человека
           "pyrHistLoad", "pysHistBody", "pyrHistRow", "pysHistItem",
           # просмотр списания
           "_phvPaintWo", "phvWoOff", "_phvE", "_woFind", "woReload", "phvClose", "fmtQty",
           # список удержаний человека (страница «Открыть удержания», подстраница человека в «Зарплатах»)
           "fbItems", "fbItemRows", "fbItemWoDel", "fbItemOn")
СТРОКИ = ("const MONTHS_RU = ", "const MONTHS_GEN = ", "const FB_MV_TO = ", "const FB_MV_T = ", "const FB_PH_ST = ",
          "const PYR_HIST = ", "let DISC = null")
# чего на прежней странице нет — пустышкой: пункты проваливаются, прогон не падает
ПУСТЫШКИ = {"fbPenStale": "function fbPenStale(){}", "fbPenReview": "function fbPenReview(){}",
            "fbDiscItem": "function fbDiscItem(){}", "pysHistItem": "function pysHistItem(){}", "phvWoOff": "async function phvWoOff(){}",
            "fbHistMvRow": "function fbHistMvRow(){ return ''; }", "fbItemWoDel": "async function fbItemWoDel(){}"}

ПРЕЛЮДИЯ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
const NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const N = s => String(s == null ? '' : s).replace(/[\u00a0\u202f]/g, ' ');
const strip = h => N(String(h == null ? '' : h).replace(/<[^>]*>/g, ' ')).replace(/\s+/g, ' ').trim();
const flush = async n => { for(let i = 0; i < (n || 6); i++) await new Promise(r => setImmediate(r)); };
const settle = async () => { for(let i = 0; i < 40; i++){ await new Promise(r => setTimeout(r, 5)); if(!PENDING) break; } await flush(); };
const TOAST = [], TEXT = {}, NAVS = [], SENT = [], ASKS = [];
let ASKANS = [], PENDING = 0, HOLD = null;
let ACC_VIEW = 'finitems', ACC_BACK = null, CREW = {}, ACC_WO = null, SH_TAB = '';
// ── страница: живой DOM (live_dom.js) ──
const {страница} = require(F.dom);
const м = страница({тело: `<div id="accOv" class="show"><div id="accMid"></div><div id="accFoot"></div></div><div id="ambar-salary-mobile"><div class="salary-main"></div></div>
  <div id="phv"><div id="phvCap"></div><div id="phvRej"></div><div id="phvActs"></div><div id="phvSt"></div></div>`});
const document = м.doc, matchMedia = () => ({matches: true});
const EL = {}; ['accOv', 'accMid', 'accFoot', 'phv', 'phvActs', 'phvSt'].forEach(id => { EL[id] = document.getElementById(id); });
const SALMAIN = document.querySelector('.salary-main');
// кнопки разметки и нажатие: onclick исполняется с dataset кнопки, запертая не нажимается
function attrsOf(s){ const a = {}; String(s).replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { a[k] = v === undefined ? '' : v.replace(/&quot;/g, '"').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&amp;/g, '&'); return ''; }); return a; }
// элементы разметки по имени тега и классу — с вложенными: конец ищем по глубине своего тега
function tags(html, names, cls){
  const out = [], re = new RegExp('<(' + names + ')\\b((?:"[^"]*"|[^>"])*)>', 'g'); let m;
  while((m = re.exec(html))){
    const attrs = attrsOf(m[2]);
    if(cls && !String(attrs.class || '').split(/\s+/).includes(cls)) continue;
    const inner = new RegExp('<(/?)' + m[1] + '\\b(?:"[^"]*"|[^>"])*>', 'g'); inner.lastIndex = re.lastIndex;
    let depth = 1, k, end = html.length;
    while((k = inner.exec(html))){ depth += k[1] ? -1 : 1; if(!depth){ end = k.index; break; } }
    const body = html.slice(re.lastIndex, end);
    out.push({tag: m[1], attrs, text: strip(body), html: body});
  }
  return out;
}
const buttons = html => tags(html, 'button');
function press(b){
  if(!b) return 'нет кнопки'; if('disabled' in b.attrs) return 'заперта'; if(!b.attrs.onclick) return 'не нажимается';
  const ds = {}; Object.keys(b.attrs).forEach(k => { if(k.startsWith('data-')) ds[k.slice(5)] = b.attrs[k]; });
  const el = {dataset: ds, disabled: false, closest: () => null};
  return (function(){ return eval(b.attrs.onclick); }).call(el);
}
// настоящий клиент ручек (owner/api.js) — к живому серверу теста
const window = {location: {search: '', origin: F.api}, Telegram: {WebApp: {initData: '1'}}};
const localStorage = {getItem: () => null};
eval(require('fs').readFileSync(F.apijs, 'utf8'));
const ownerApi = window.ownerApi;
{ const of = ownerApi.ownerFetch; ownerApi.ownerFetch = (p, o) => {
    SENT.push([(o && o.method) || 'GET', p.replace(/^\/api\/owner\//, ''), (o && o.body) || null]);
    PENDING++;
    const go = () => of(p, o).finally(() => { PENDING--; });
    return HOLD ? HOLD(go) : go(); }; }
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const luc = (n, c) => '<svg data-i="' + n + '"' + (c ? ' class="' + c + '"' : '') + '></svg>';
const IC = n => '<svg data-ic="' + n + '"></svg>', _SC_CHEV = '<svg data-i="chev"></svg>', FB_PEN_AVA = '<svg data-i="ava"></svg>';
const _toast = t => { TOAST.push(N(t)); }, _meName = () => 'Тест-владелец', _setText = (id, t) => { TEXT[id] = N(t); };
const askDialog = async (...a) => { ASKS.push(a.map(N)); return ASKANS.length ? ASKANS.shift() : true; };
const loadFail = go => '<fail data-retry="' + go + '"></fail>';
const _dayIsoFor = () => F.today, fbMonthNow = () => F.month, accDay = () => F.today;
const FB_TTL = 60000, walStale = () => {};
const FB = {month: F.month, months: {}, at: {}, flight: {}, seq: 0, applied: 0, hist: null, pen: null, delBusy: '', person: '', personSub: null};
const fbBook = m => FB.months[m] || null;
const fbPaint = () => {}, fbPagePaint = () => {}, fbBudRepaint = () => {}, fbCrErr = () => '';
const accOpen = id => { NAVS.push(id); if(id !== 'finperson') EL.accMid.innerHTML = '<view data-v="' + id + '"></view>'; ACC_BACK = null; };
const NAV = {inGo: false, under: []}, GO = [], PYS = {histTop: 0, off: []};
const navGo = (dir, fn) => { GO.push(dir); NAV.inGo = true; try{ fn(); }finally{ NAV.inGo = false; } };
const pysUnmount = () => {}, rpoKbOut = () => {}, fbRepaint = () => {}, fbSalCalcBack = () => {};
const fbPenList = () => [], fbPenSubOf = () => '', crewLoad = async () => {}, fbAmt = () => 0, fbTxt = () => '';
const fbPenHowCard = () => '<div class="fb-pen-card fb-pen-how">Способ удержания</div>';
const rpoMonth = m => '<month>' + m + '</month>', fbSelRow = () => '<filter></filter>', fbDepBtnRp = () => '', fbPayBtn = () => '';
const _woSub = r => [r.kind, r.by].filter(Boolean).join(' · '), fmt = v => fbFmt(v);
const woKindBody = () => {}, shCounts = () => {}, fbItemPersonPaint = () => {};
let PHV = {list: [], i: 0, ctx: null};
"""

ХОД = r"""
const out = {};
// что на экране «Истории РП−»: сводка и карточки дней со строками
function histView(){
  const h = fbHistHtml(fbBook(F.month));
  const stat = k => { const m = h.match(new RegExp('data-f="' + k.replace('.', '\\.') + '"[^>]*>([^<]*)<')); return m ? N(m[1]) : null; };
  const cards = [...h.matchAll(/<section class="rp-panel"><div class="rp-section-head"><h3>([^<]*)<\/h3><span>([^<]*)<\/span><\/div>([\s\S]*?)<\/section>/g)]
    .map(m => ({day: m[1], sum: N(m[2]), rows: [...m[3].matchAll(/<div class="rp-history-name">([\s\S]*?)<\/div>(?:<div class="rp-history-meta">([\s\S]*?)<\/div>)?<\/div>\s*<div class="rp-history-amount">([\s\S]*?)<\/div>\s*<div class="rp-history-actions">([\s\S]*?)<\/div><\/div>/g)]
      .map(r => ({name: strip(r[1]), meta: strip(r[2] || ''), amount: strip(r[3]), btns: buttons(r[4])}))}));
  return {sum: stat('hist.sum'), n: stat('hist.n'), days: stat('hist.days'), cards,
          lines: cards.map(c => [c.day, c.sum, c.rows.map(r => [r.name, r.meta, r.amount, r.btns.map(b => b.text + (b.attrs['aria-label'] ? ' (' + b.attrs['aria-label'] + ')' : ''))])]),
          emoji: /[\u{1F300}-\u{1FAFF}\u{2600}-\u{27BF}]/u.test(h)};
}
const brief = v => ({sum: v.sum, n: v.n, days: v.days, lines: v.lines.map(c => [c[0], c[1], c[2].map(r => r[0] + ' ' + r[2])])});
// страница записи: заголовок, текст, кнопки подвала, есть ли карандаш и поля
const words = el => { const o = [], go = n => { if(n.nodeType === 3) o.push(n.textContent); else if(n.tagName !== 'SVG' && !n.hidden){ o.push(' '); n.childNodes.forEach(go); o.push(' '); } }; if(el) go(el); return N(o.join('')).replace(/\s+/g, ' ').trim(); };
const foot = () => [...document.querySelectorAll('#accMid .zpd-record-foot button')];
const cmd = k => document.querySelector('#accMid [data-cmd="' + k + '"]');
const tap = async el => { if(!el || el.disabled) return 'не нажимается'; м.тап(el); await settle(); };
const page = () => ({on: fbPenOn(), title: TEXT.accTitle || '', who: TEXT.accSub || '', text: words(document.querySelector('#accMid .zpd-source')), pay: words(document.querySelector('#accMid .zpd-effect')),
                     foot: foot().map(b => [words(b), b.dataset.cmd]), pencil: !!cmd('edit'), fields: !!document.querySelector('#accMid input'),
                     ui: EL.accOv.classList.contains('zpd'), top: EL.accMid.scrollTop});
const question = () => words(document.querySelector('#accMid .zpd-decision'));
const histItems = () => (fbCur(fbBook(F.month)).history || []);
const minus = n => ((fbCur(fbBook(F.month)).people || []).find(p => p.name === n) || {}).minus;
const discRows = () => tags(EL.accMid.innerHTML, 'button|div', 'dsc-evr').map(r => ({tag: r.tag, text: r.text, go: r.attrs.onclick || '', chev: /data-i="chev"/.test(r.html), r}));
const cards = html => tags(html, 'button|article', 'salary-history-record').map(r => ({tag: r.tag, text: r.text, id: r.attrs['data-id'] || '', go: r.attrs.onclick || '', chev: /salary-history-go/.test(r.html), off: /\bis-off\b/.test(r.attrs.class), r}));
const viewer = () => ({acts: buttons(EL.phvActs.innerHTML).map(b => [b.text, b.attrs.onclick, b.attrs.class, 'disabled' in b.attrs]), st: N(EL.phvSt.textContent), show: EL.phv.classList.contains('show')});
const sent = from => SENT.slice(from).filter(s => s[0] !== 'GET');

(async () => {
  await fbLoad(F.month, true);
  out.safe = {rp_out: (fbBook(F.month).safe || {}).rp_out};

  // ── 1. «История РП−» ──
  FB.hist = {sel: []};
  out.h_all = histView();
  FB.hist = {sel: ['l:X12']};
  out.h_line = brief(histView());
  FB.hist = {sel: ['g:rent']};
  out.h_rent = brief(histView());
  FB.hist = {sel: []};
  // «Отменить» у перевода в Барракуду: сначала «Вернуться назад», потом — да
  const mvBtn = () => { for(const c of histView().cards) for(const r of c.rows) if(r.name === 'Перевод в Барракуду') return r.btns.find(b => b.text === 'Отменить'); return null; };
  let s0 = SENT.length;
  ASKANS = [false];
  await press(mvBtn()); await settle();
  out.mv_no = {ask: ASKS.slice(-1)[0], sent: sent(s0), toast: TOAST.slice()};
  s0 = SENT.length; TOAST.length = 0;
  await press(mvBtn()); await settle();
  out.mv_yes = {sent: sent(s0), toast: TOAST.slice(), after: brief(histView())};

  // ── 1б. Список удержаний человека: крестик у удержания по списанию ──
  const pOf = n => (fbCur(fbBook(F.month)).people || []).find(p => p.name === n);
  const itemRows = n => { const p = pOf(n); return p ? tags(fbItems(p, F.month), 'div', 'fb-e').map(r => [r.text, buttons(r.html).map(b => [b.attrs['aria-label'], b.attrs.onclick, 'disabled' in b.attrs])]) : null; };
  const woX = n => { const p = pOf(n); return p ? buttons(fbItems(p, F.month)).find(b => b.attrs['aria-label'] === 'Снять удержание') : null; };
  out.items1 = itemRows(F.v1); out.items3 = itemRows(F.v3);
  TOAST.length = 0; s0 = SENT.length; ASKANS = [false]; ASKS.length = 0;
  await press(woX(F.v3)); await settle();
  out.items_no = {ask: ASKS[0], sent: sent(s0)};
  s0 = SENT.length; ACC_WO = {rows: [], pending: [], old: true};      // список списаний уже прочитан раньше и лежит в памяти страницы
  await press(woX(F.v3)); await settle();
  out.items_yes = {sent: sent(s0), toast: TOAST.slice(), rows: itemRows(F.v3), busy: FB.woDel || '', reads: SENT.slice(s0).filter(s => s[0] === 'GET').map(s => s[1]), wo: ACC_WO};

  // ── 2. «История штрафов»: удержание по списанию ──
  ACC_VIEW = 'finhist'; TOAST.length = 0; NAVS.length = 0;
  const W = k => 'wo:' + F.ids[k] + ':';
  const woOf = (k, name) => histItems().find(h => h.id.startsWith(W(k)) && h.name === name);
  out.before = {minus1: minus(F.v1), w1: !!woOf('W1', F.v1), w2: histItems().filter(h => h.id.startsWith(W('W2'))).map(h => [h.name, h.amount]).sort()};
  fbPenEdit(woOf('W1', F.v1).id, 'finhist');
  out.wo_page = {...page(), toast: TOAST.slice(), from: FB.penFrom};
  s0 = SENT.length;
  await tap(cmd('forgive')); const ask = question(); await tap(cmd('decline'));
  out.wo_no = {ask, sent: sent(s0), on: fbPenOn(), foot: page().foot};
  s0 = SENT.length; FB.months['2026-11'] = {month: '2026-11', stale: true}; ACC_WO = {rows: [], pending: [], old: true};
  await tap(cmd('forgive')); await tap(cmd('approve'));
  out.wo_yes = {sent: sent(s0), toast: TOAST.slice(), navs: NAVS.slice(), go: GO.slice(), on: fbPenOn(), pen: FB.pen, foot: EL.accFoot.innerHTML, wo: ACC_WO,
                gone: !woOf('W1', F.v1), minus1: minus(F.v1), nov: !!FB.months['2026-11'], reads: SENT.slice(s0).filter(s => s[0] === 'GET').map(s => s[1])};
  // доля одного из двоих
  TOAST.length = 0; NAVS.length = 0; s0 = SENT.length;
  fbPenEdit(woOf('W2', F.v1).id, 'finhist');
  out.wo2_page = {title: TEXT.accTitle, text: page().text};
  await tap(cmd('forgive')); await tap(cmd('approve'));
  out.wo2_yes = {sent: sent(s0), toast: TOAST.slice(), navs: NAVS.slice(), left: histItems().filter(h => h.id.startsWith(W('W2'))).map(h => [h.name, h.amount]).sort()};
  // обычный штраф из истории — как было
  TOAST.length = 0;
  fbPenEdit(F.ids.F3, 'finhist');
  out.fine_page = {...page(), from: FB.penFrom};
  ACC_BACK(); 
  out.fine_back = {navs: NAVS.slice(-1), on: fbPenOn()};

  // ── 3. «Дисциплина» ──
  ACC_VIEW = 'finitems'; NAVS.length = 0; TOAST.length = 0;
  await fbDiscOpen(); await settle();
  DISC_OPEN = F.v1; fbDiscPaint();
  out.disc_rows = discRows().map(r => [r.tag, r.text, r.go, r.chev]);
  EL.accMid.scrollTop = 333;
  const f1 = discRows().find(r => /Смена не закрыта/.test(r.text));
  press(f1.r);
  out.disc_page = {...page(), from: FB.penFrom, penTop: FB.penTop};
  // назад без действия — на «Дисциплину», на то же место, тот же человек раскрыт
  s0 = SENT.length;
  ACC_BACK();
  out.disc_back = {title: TEXT.accTitle, on: fbPenOn(), top: EL.accMid.scrollTop, open: discRows().length, navs: NAVS.slice()};
  await settle();
  out.disc_back2 = {top: EL.accMid.scrollTop, open: discRows().length, reads: SENT.slice(s0).map(s => s[1])};
  // амнистия со страницы записи
  EL.accMid.scrollTop = 333;
  press(discRows().find(r => /Смена не закрыта/.test(r.text)).r);
  s0 = SENT.length;
  await tap(cmd('forgive')); const askD = question(); await tap(cmd('approve'));
  out.disc_amn = {ask: askD, sent: sent(s0), toast: TOAST.slice(), title: TEXT.accTitle, top: EL.accMid.scrollTop, navs: NAVS.slice(),
                  row: (discRows().find(r => /Смена не закрыта/.test(r.text)) || {}).text, hist: (histItems().find(h => h.id === F.ids.F1) || {}).cancelled};
  // амнистия открывается — и возвращается
  TOAST.length = 0;
  press(discRows().find(r => /Смена не закрыта/.test(r.text)).r);
  out.disc_off_page = page();
  ACC_BACK(); await settle();
  // ответ «Дисциплины» в пути, а со страницы ушли: чужой экран он не трогает
  let release;
  HOLD = go => new Promise(r => { release = () => r(go()); });
  const p = fbDiscOpen(30);
  HOLD = null;
  ACC_BACK();
  const afterBack = EL.accMid.innerHTML;
  release(); await p; await settle();
  out.disc_late = {same: EL.accMid.innerHTML === afterBack, view: afterBack, disc: DISC};

  // ── 4. Лента человека ──
  ACC_VIEW = 'finperson'; FB.person = F.v1; FB.personSub = 'hist'; NAVS.length = 0; TOAST.length = 0;
  const feed = async () => { await pyrHistLoad(F.v1, F.month); await settle(); return cards(pysHistBody(PYR_HIST[F.v1 + '|' + F.month], F.month)); };
  let L = await feed();
  out.feed = L.map(c => [c.tag, c.text, c.go, c.chev, c.off]);
  SALMAIN.scrollTop = 420;
  GO.length = 0;
  press(L.find(c => /Удержание/.test(c.text) && /за форму/.test(c.text)).r);
  out.feed_page = {...page(), from: FB.penFrom, penTop: FB.penTop, go: GO.slice(), name: FB.pen && FB.pen.item.name};
  s0 = SENT.length;
  await tap(cmd('forgive')); const askF = question(); await tap(cmd('approve'));
  out.feed_off = {ask: askF, sent: sent(s0), toast: TOAST.slice(), navs: NAVS.slice(), go: GO.slice(), sub: FB.personSub, histTop: PYS.histTop, on: fbPenOn()};
  // удержание по ноябрьскому списанию — из той же ленты
  PYS.histTop = 0; NAVS.length = 0; TOAST.length = 0;
  L = await feed();
  out.feed2 = L.filter(c => /за форму/.test(c.text)).map(c => [c.tag, c.off]);
  FB.months['2026-11'] = {month: '2026-11', stale: true};
  SALMAIN.scrollTop = 77;
  press(L.find(c => /Тест-водка/.test(c.text)).r);
  out.feed_wo_page = {...page(), from: FB.penFrom};
  s0 = SENT.length;
  await tap(cmd('forgive')); const askW = question(); await tap(cmd('approve'));
  L = await feed();
  out.feed_wo_off = {ask: askW, sent: sent(s0), toast: TOAST.slice(), navs: NAVS.slice(), histTop: PYS.histTop, nov: !!FB.months['2026-11'],
                     gone: !L.some(c => /Тест-водка/.test(c.text))};

  // ── 5. Просмотр списания ──
  TOAST.length = 0;
  await woReload();
  PHV.ctx = {kind: 'wo', id: F.ids.W7}; EL.phv.classList.add('show');
  _phvPaintWo();
  out.phv = viewer();
  PHV.ctx = {kind: 'wo', id: F.ids.W4};
  _phvPaintWo();
  out.phv_plain = viewer();
  PHV.ctx = {kind: 'wo', id: F.ids.W5};
  _phvPaintWo();
  out.phv_pend = viewer().acts.map(a => a[0]);
  PHV.ctx = {kind: 'wo', id: F.ids.W7};
  _phvPaintWo();
  s0 = SENT.length; ASKANS = [false]; ASKS.length = 0;
  await press(buttons(EL.phvActs.innerHTML)[0]); await settle();
  out.phv_no = {ask: ASKS[0], sent: sent(s0), ...viewer()};
  s0 = SENT.length; FB.at['2026-12'] = 123; FB.at['2026-11'] = 123;
  await press(buttons(EL.phvActs.innerHTML)[0]); await settle();
  out.phv_yes = {sent: sent(s0), toast: TOAST.slice(), ...viewer(), stale: [FB.at['2026-11'], FB.at['2026-12']], book: !!fbBook(F.month)};
  out.errors = м.ошибки;
  process.stdout.write(JSON.stringify(out) + '\n', () => process.exit(0));
})().catch(e => { process.stdout.write(JSON.stringify({crash: String(e && e.stack || e), дошли: Object.keys(out), экран: EL.accMid.innerHTML.slice(0, 1200)}) + '\n', () => process.exit(0)); });
"""


def сборка(src):
    части, нет = [], []
    for s in СТРОКИ:
        try:
            части.append(_до_точки(src, s))
        except ValueError:
            нет.append(s)
            части.append(s.replace("let DISC = null", "let DISC = null, DISC_DAYS = 90, DISC_OPEN = '', DISC_SEQ = 0") + ("" if "DISC" in s else "{}") + ";")
    for f in re.findall(r"^(?:const|let) (ZPD\w*) = ", src, re.M):                    # вид и слова страницы записи
        части.append(_до_точки(src, next(k + f + " = " for k in ("const ", "let ") if "\n" + k + f + " = " in src)))
    for f in (*ФУНКЦИИ, *re.findall(r"^(?:async )?function (zpd\w+)\(", src, re.M)):
        try:
            части.append(_функция(src, f))
        except ValueError:
            нет.append(f)
            части.append(ПУСТЫШКИ.get(f) or f"function {f}(){{ return ''; }}")
    if "DISC_SEQ" not in "\n".join(части[:len(СТРОКИ)]):
        части.insert(0, "let DISC_SEQ = 0;")                       # прежняя страница: сторожа нет
    return ПРЕЛЮДИЯ + "\n".join(части) + "\n" + ХОД, нет


async def узел(src, F):
    js, нет = сборка(src)
    with tempfile.TemporaryDirectory() as tmp:
        pjs, data = os.path.join(tmp, "page.js"), os.path.join(tmp, "data.json")
        open(pjs, "w", encoding="utf-8").write(js)
        json.dump(F, open(data, "w", encoding="utf-8"), ensure_ascii=False)
        p = await asyncio.create_subprocess_exec("node", pjs, data, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                                 env={**os.environ, "TZ": "Asia/Dubai"})
        try:
            so, se = await asyncio.wait_for(p.communicate(), 120)
        except asyncio.TimeoutError:
            p.kill(); so, se = b"", b"timeout"
    try:
        П = json.loads(so.decode().strip().splitlines()[-1])
    except Exception:                                         # noqa: BLE001
        П = {"crash": (se.decode() or so.decode())[-1500:]}
    return П, нет


def fmt(n):
    return f"{n:,}".replace(",", " ")


def слой(src, sel):
    """z-index правила таблицы стилей страницы с таким селектором (с начала строки); нет правила — None."""
    m = re.search(r"\n" + re.escape(sel) + r"\{[^}]*?z-index:(\d+)", src)
    return int(m.group(1)) if m else None


async def страница(S, api, src=None):
    раздел("── Б. Страница ────────────────────────────────────────────────")
    src = src if src is not None else open(СТРАНИЦА, encoding="utf-8").read()
    ID = await набор(S)
    П, нет = await узел(src, {"api": api, "apijs": os.path.join(ROOT, "owner", "api.js"), "dom": os.path.join(ROOT, "tools", "live_dom.js"), "today": СЕГОДНЯ, "month": М,
                              "ids": ID, "v1": ВОД1, "v2": ВОД2, "v3": ВОД3})
    eq("нашли в owner/index.html все куски", нет, [])
    if "crash" in П:
        eq("страница отработала без падения", (П["crash"][:600], П.get("дошли"), П.get("экран")), ("", None, None))
        return
    g = lambda k, d=None: П.get(k) if П.get(k) is not None else (d if d is not None else {})     # noqa: E731
    без = lambda где: [[x[0], x[1], {k: v for k, v in x[2].items() if k != "rev"}] for x in где or []]     # noqa: E731
    версии = lambda где: [bool(re.fullmatch(r"[0-9a-f]{12}", str(x[2].get("rev")))) for x in где or []]     # noqa: E731
    eq("обработчики страницы не падали", П.get("errors"), [])

    раздел("  · «История РП−»: перевод из РП — строкой и в счёте")
    всё = g("h_all")
    eq("в ленте — расходы и переводы из РП (в Барракуду, в ЧП; наличными и криптой), свежие сверху; перевода в РП и мимо РП нет",
       всё.get("lines"),
       [["12 декабря", "700 AED", [["Перевод в ЧП", f"криптой · записал {СТАРШИЙ}", "700 AED", ["Отменить (Отменить перевод)"]]]],
        ["9 декабря", "4 300 AED", [["Перевод в ЧП", f"наличными · записал {СТАРШИЙ}", "4 000 AED", ["Отменить (Отменить перевод)"]],
                                    ["Без статьи", f"наличными · записал {СТАРШИЙ}", "300 AED", ["Добавить чек", "Чека нет", "Отменить (Отменить расход)"]]]],
        ["7 декабря", "40 000 AED", [["Перевод в Барракуду", f"наличными · за товар · записал {СТАРШИЙ}", "9 000 AED", ["Отменить (Отменить перевод)"]],
                                     ["Аренда B1", f"наличными · записал {СТАРШИЙ}", "31 000 AED", ["Добавить чек", "Чека нет", "Отменить (Отменить расход)"]]]],
        ["5 декабря", "500 AED", [["Хозтовары", f"наличными · мыло · записал {СТАРШИЙ}", "500 AED", ["Добавить чек", "Чека нет", "Отменить (Отменить расход)"]]]]])
    расходы = sum(b["amount"] for k, b in ЗАПИСИ if b["book"] == "rp")
    из_рп = sum(b["amount"] for k, b in ЗАПИСИ if b["book"] == "mv" and b["from"] == "rp") + КРИПТА["amount"]
    eq("счёт над списком — то, что в списке: «Всего» с переводами, записей шесть, дней четыре",
       (всё.get("sum"), всё.get("n"), всё.get("days")), (fmt(расходы + из_рп), "6", "4"))
    eq("плитка «РП−» (расходы месяца) переводов не считает — как было", g("safe").get("rp_out"), расходы)
    eq("выбрали статью — только её расходы, переводов нет; счёт — по ним",
       g("h_line"), {"sum": "500", "n": "1", "days": "1", "lines": [["5 декабря", "500 AED", ["Хозтовары 500 AED"]]]})
    eq("выбрали «Аренду офисов» — то же", g("h_rent"),
       {"sum": "31 000", "n": "1", "days": "1", "lines": [["7 декабря", "31 000 AED", ["Аренда B1 31 000 AED"]]]})
    eq("без значков-эмодзи", всё.get("emoji"), False)
    нет_ = g("mv_no")
    eq("«Отменить» у перевода: вопрос называет перевод; «Вернуться назад» — ничего не отправлено",
       ((нет_.get("ask") or [None] * 3)[:3], нет_.get("sent"), нет_.get("toast")),
       (["Отменить перевод?", "РП → Барракуда · 9 000 AED от 7 декабря. Деньги вернутся в РП.", "Отменить перевод"], [], []))
    да = g("mv_yes")
    eq("подтвердили: один запрос отмены, «Перевод отменён», строки нет, счёт меньше на 9 000",
       (да.get("sent"), да.get("toast"), (да.get("after") or {}).get("sum"), (да.get("after") or {}).get("n"),
        [x for c in (да.get("after") or {}).get("lines") or [] for x in c[2]]),
       ([["DELETE", "finance/book/entry", {"id": ID["T1"], "as": "Тест-владелец"}]], ["Перевод отменён"], fmt(расходы + из_рп - 9000), "5",
        ["Перевод в ЧП 700 AED", "Перевод в ЧП 4 000 AED", "Без статьи 300 AED", "Аренда B1 31 000 AED", "Хозтовары 500 AED"]))
    eq("в базе перевода в Барракуду больше нет, остальные на месте",
       sorted(str(e["_id"]) for e in await db.fin_entries_where({"book": "mv"})), sorted([ID["T2"], ID["T3"], ID["T4"], "T5"]))

    раздел("  · список удержаний человека: крестик у удержания по списанию")
    крест = lambda rows: [b for r in rows or [] for b in r[1]]                                     # noqa: E731
    eq("у штрафа и свободного удержания крестик «Убрать» — как было; у удержаний по списанию — свой, «Снять удержание»",
       sorted(крест(g("items1", []))),
       sorted([["Убрать", f"fbItemDel('{ID['F1']}')", False], ["Убрать", f"fbItemDel('{ID['F2']}')", False],
               ["Снять удержание", f"fbItemWoDel('wo:{ID['W1']}:0')", False], ["Снять удержание", f"fbItemWoDel('wo:{ID['W2']}:0')", False],
               ["Снять удержание", f"fbItemWoDel('wo:{ID['W3']}:0')", False]]))
    eq("строка удержания по списанию подписана «по списанию»",
       [(("по списанию" in r[0]), крест([r])) for r in g("items3", [])], [(True, [["Снять удержание", f"fbItemWoDel('wo:{ID['W3']}:2')", False]])])
    н = g("items_no")
    eq("крестик: вопрос называет человека и сумму; «Вернуться назад» — ничего не отправлено",
       ((н.get("ask") or [None] * 3)[:3], н.get("sent")),
       (["Снять удержание?", f"{ВОД3} · 30 AED. С зарплаты сниматься не будет, запись из истории уйдёт.", "Снять удержание"], []))
    д = g("items_yes")
    eq("подтвердили: один запрос — снять с этого человека, книга перечитана, строки больше нет, итог виден",
       (д.get("sent"), д.get("reads"), д.get("rows"), д.get("toast"), д.get("busy")),
       ([["POST", f"stock/writeoff/{ID['W3']}/compensate", {"drop": ВОД3, "as": "Тест-владелец"}]], ["finance/book"], [],
        [f"Удержание снято · {ВОД3} · 30 AED"], ""))
    eq("в базе у списания остались доли двух других", часть(await comp(ID["W3"]), 0, 3), (f"{ВОД1}, {ВОД2}", 60, [(ВОД1, 30), (ВОД2, 30)]))
    eq("прочитанный раньше список списаний из памяти страницы убран: «Брак / бой / утеря» прочтёт заново, а не покажет прежнее «Удержано»", д.get("wo", "остался"), None)

    раздел("  · «История штрафов»: удержание по списанию открывается и снимается")
    стр = g("wo_page")
    eq("строка удержания по списанию открывает страницу записи (раньше — «меняется в „Списаниях“» и всё)",
       (стр.get("on"), стр.get("toast"), стр.get("title"), стр.get("from"), стр.get("ui")), (True, [], "Удержание по списанию", "finhist", True))
    eq("на странице — за что, с кого, сумма, заметка и кто записал; карандаша и полей нет",
       (стр.get("who"), стр.get("text"), стр.get("pencil"), стр.get("fields")),
       (ВОД1, f"Бой Тест-пиво 0.33 can × 0 Списание 6 декабря 58 AED уронил записал {СТАРШИЙ}", False, False))
    eq("ниже — зарплата этого месяца с этой строкой: остальных удержаний у него на 730", стр.get("pay"),
       "Зарплата Декабрь 2026 Начислено — Списание −58 Другие удержания −730 К выплате −788 AED После отмены −730 AED")
    eq("кнопка одна: «Снять удержание»", стр.get("foot"), [["Снять удержание", "forgive"]])
    нет_ = g("wo_no")
    eq("вопрос — на месте кнопки, называет человека и сумму; «Назад» — ничего не отправлено, снова кнопка",
       (нет_.get("ask"), нет_.get("sent"), нет_.get("on"), нет_.get("foot")),
       (f"Снять удержание? {ВОД1} · 58 AED Назад Снять", [], True, [["Снять удержание", "forgive"]]))
    да = g("wo_yes")
    eq("подтвердили: один запрос — снять с этого человека; книга перечитана",
       (да.get("sent"), да.get("reads")),
       ([["POST", f"stock/writeoff/{ID['W1']}/compensate", {"drop": ВОД1, "seen": 58, "as": "Тест-владелец"}]], ["finance/book"]))
    eq("итог виден: «Удержание снято · имя · сумма», назад — в «Историю штрафов» тем же сдвигом, страница записи закрыта",
       (да.get("toast"), да.get("navs"), да.get("go"), да.get("on"), да.get("pen"), да.get("foot")),
       ([f"Удержание снято · {ВОД1} · 58 AED"], ["finhist"], [1, -1], False, None, ""))
    eq("запись из истории ушла, с зарплаты снимается на 58 меньше; книги других месяцев из памяти выброшены",
       (g("before").get("w1"), да.get("gone"), g("before").get("minus1"), да.get("minus1"), да.get("nov")), (True, True, 788, 730, False))
    eq("и прочитанный раньше список списаний из памяти страницы убран — в «Браке / бое / утере» не останется прежнее «Удержано»", да.get("wo", "остался"), None)
    д2 = g("wo2_yes")
    eq("двое виноватых: сняли с первого — запрос только о нём, второму его 100 остаются",
       (д2.get("sent"), д2.get("toast"), д2.get("navs"), g("before").get("w2"), д2.get("left")),
       ([["POST", f"stock/writeoff/{ID['W2']}/compensate", {"drop": ВОД1, "seen": 200, "as": "Тест-владелец"}]], [f"Удержание снято · {ВОД1} · 200 AED"],
        ["finhist"], [[ВОД1, 200], [ВОД2, 100]], [[ВОД2, 100]]))
    eq("в базе: первое списание без удержания, во втором — только второй водитель",
       (await comp(ID["W1"]), часть(await comp(ID["W2"]), 0, 3)), (None, (ВОД2, 100, [])))
    ш = g("fine_page")
    eq("обычный штраф из истории: «Пересмотреть штраф», карандаш, «Амнистия на штраф»; назад — в историю",
       (ш.get("title"), ш.get("text"), ш.get("pencil"), ш.get("fields"), ш.get("foot"), ш.get("from"), g("fine_back").get("navs"), g("fine_back").get("on")),
       ("Пересмотреть штраф", f"Опоздание 20 минут Штраф 28 ноября 150 AED записал {СТАРШИЙ}", True, False, [["Амнистия на штраф", "forgive"]], "finhist", ["finhist"], False))

    раздел("  · «Дисциплина»: событие открывает запись")
    eq("события человека: со штрафом, удержанием и амнистией — кнопки со стрелкой; «ждёт» и «прощён» — нет",
       g("disc_rows", []),
       [["button", "20.12 Удержание штраф 300", "fbDiscItem(this)", True], ["button", "19.12 Смена не закрыта штраф 200", "fbDiscItem(this)", True],
        ["div", "17.12 Отключение геолокации ждёт решения 200", "", False], ["div", "11.12 Отключение геолокации прощён 200", "", False],
        ["button", "10.12 Неправильная парковка амнистия 100", "fbDiscItem(this)", True]])
    д = g("disc_page")
    eq("нажали штраф — страница «Пересмотреть штраф» с «Амнистией на штраф»",
       (д.get("on"), д.get("title"), д.get("foot"), д.get("from"), д.get("penTop")),
       (True, "Пересмотреть штраф", [["Амнистия на штраф", "forgive"]], "disc", 333))
    н = g("disc_back")
    eq("назад — на «Дисциплину», сразу на то же место и с тем же раскрытым человеком; раздел не менялся",
       (н.get("title"), н.get("on"), н.get("top"), н.get("open"), н.get("navs"), g("disc_back2").get("top"), g("disc_back2").get("open"), g("disc_back2").get("reads")),
       ("Дисциплина", False, 333, 5, [], 333, 5, ["finance/discipline"]))
    а = g("disc_amn")
    eq("«Амнистия на штраф»: вопрос называет человека и сумму, один запрос — с версией записи",
       (а.get("ask"), без(а.get("sent")), версии(а.get("sent"))),
       (f"Амнистия на штраф? {ВОД1} · 200 AED Назад Амнистия", [["DELETE", "finance/book/pay/item", {"id": ID["F1"], "month": М, "as": "Тест-владелец"}]], [True]))
    eq("итог виден: «Амнистия · имя», снова «Дисциплина» на том же месте, событие стало амнистией — и в «Истории штрафов» тоже",
       (а.get("toast"), а.get("title"), а.get("top"), а.get("navs"), а.get("row"), а.get("hist")),
       ([f"Амнистия · {ВОД1}"], "Дисциплина", 333, [], "19.12 Смена не закрыта амнистия 200", True))
    eq("амнистия открывается: «Амнистия на штраф» с «Вернуть штраф» — путь назад",
       (g("disc_off_page").get("title"), g("disc_off_page").get("foot"), g("disc_off_page").get("pencil")), ("Амнистия на штраф", [["Вернуть штраф", "restore"]], False))
    eq("со страницы ушли, а ответ «Дисциплины» ещё ехал — приехав, чужой экран не тронул",
       (g("disc_late").get("same"), g("disc_late").get("view"), g("disc_late").get("disc")), (True, '<view data-v="finitems"></view>', None))

    раздел("  · лента человека в «Зарплатах»: штраф и удержание открывают запись")
    лента = g("feed", [])
    eq("штрафы и удержания (и по списаниям, и амнистия) — кнопки со стрелкой",
       sorted((c[1].split(" −")[0], c[2], c[3], c[4]) for c in лента if c[0] == "button"),
       sorted([("Удержание за форму 20 декабря", "pysHistItem(this.dataset.id)", True, False),
               ("Штраф · Смена не закрыта 19 декабря", "pysHistItem(this.dataset.id)", True, True),
               ("Удержание · Брак Тест-вино × 3 · по списанию 14 декабря", "pysHistItem(this.dataset.id)", True, False),
               ("Штраф · Неправильная парковка 10 декабря", "pysHistItem(this.dataset.id)", True, True),
               ("Удержание · Бой Тест-водка × 1 · по списанию 20 ноября", "pysHistItem(this.dataset.id)", True, False)]))
    п = g("feed_page")
    eq("нажали свободное удержание — страница «Пересмотреть удержание» этого человека, одним сдвигом вперёд",
       (п.get("on"), п.get("title"), п.get("foot"), п.get("from"), п.get("penTop"), п.get("go"), п.get("name")),
       (True, "Пересмотреть удержание", [["Отменить удержание", "forgive"]], "personhist", 420, [1], ВОД1))
    о = g("feed_off")
    eq("отменили: запрос один, «Удержание отменено · имя», назад — в ленту этого человека, на то же место",
       (о.get("ask"), без(о.get("sent")), версии(о.get("sent")), о.get("toast"), о.get("navs"), о.get("go"), о.get("sub"), о.get("histTop"), о.get("on")),
       (f"Отменить удержание? {ВОД1} · 300 AED Назад Отменить", [["DELETE", "finance/book/pay/item", {"id": ID["F2"], "month": М, "as": "Тест-владелец"}]], [True],
        [f"Удержание отменено · {ВОД1}"], ["finperson"], [1, -1], "hist", 420, False))
    eq("в ленте оно осталось — отменённым, и открывается (вернуть)", g("feed2", []), [["button", True]])
    в = g("feed_wo_page")
    eq("удержание по ноябрьскому списанию из той же ленты — «Удержание по списанию», «Снять удержание»",
       (в.get("title"), в.get("foot"), в.get("from")), ("Удержание по списанию", [["Снять удержание", "forgive"]], "personhist"))
    с = g("feed_wo_off")
    eq("сняли: запрос — с этого человека, итог виден, назад — в ленту на то же место, записи в ней нет; ноябрьская книга из памяти выброшена",
       (с.get("ask"), с.get("sent"), с.get("toast"), с.get("navs"), с.get("histTop"), с.get("gone"), с.get("nov")),
       (f"Снять удержание? {ВОД1} · 120 AED Назад Снять",
        [["POST", f"stock/writeoff/{ID['W6']}/compensate", {"drop": ВОД1, "seen": 120, "as": "Тест-владелец"}]],
        [f"Удержание снято · {ВОД1} · 120 AED"], ["finperson"], 77, True, False))
    eq("в базе: свободное удержание отменено, ноябрьское списание без удержания",
       (bool((await db.fin_pay_item_get(ID["F2"]) or {}).get("cancelled_at")), bool((await db.fin_pay_item_get(ID["F1"]) or {}).get("cancelled_at")),
        await comp(ID["W6"])), (True, True, None))

    раздел("  · просмотр списания: «Снять удержание»")
    v = g("phv")
    eq("у списания с удержанием под снимком — сплошная тёмная кнопка «Снять удержание» и «Удержано … · имя»",
       (v.get("acts"), v.get("st")), ([["Снять удержание", "phvWoOff()", "phv-no", False]], f"Удержано 75 AED · {ВОД2}"))
    eq("у списания без удержания — «Удержать с виновного», у ждущего решения — решение: как было",
       ([a[:2] for a in g("phv_plain").get("acts") or []], g("phv_pend", [])), ([["Удержать с виновного", "phvWoHold()"]], ["Отклонить", "Согласовать"]))
    н = g("phv_no")
    eq("вопрос называет, с кого, сколько и за что; «Вернуться назад» — ничего не отправлено",
       ((н.get("ask") or [None] * 3)[:3], н.get("sent"), н.get("st")),
       (["Снять удержание?", f"{ВОД2} · 75 AED · Тест-текила × 1. С зарплаты сниматься не будет.", "Снять удержание"], [], f"Удержано 75 AED · {ВОД2}"))
    д = g("phv_yes")
    eq("подтвердили: один запрос, «Удержание снято · имя · сумма»; просмотр остался на записи и показывает «Списано» и «Удержать с виновного»",
       (д.get("sent"), д.get("toast"), [a[:2] for a in д.get("acts") or []], (д.get("st") or "")[:7], д.get("show")),
       ([["POST", f"stock/writeoff/{ID['W7']}/compensate", {"who": "", "amount": 0, "as": "Тест-владелец"}]], [f"Удержание снято · {ВОД2} · 75 AED"],
        [["Удержать с виновного", "phvWoHold()"]], "Списано", True))
    eq("книги месяца списания в памяти помечены несвежими, но не выброшены", (д.get("stale"), д.get("book")), ([123, 0], True))
    eq("в базе удержания нет; «Удержание снято» ушло тому, с кого сняли", (await comp(ID["W7"]), (ВОД2, "✅ Удержание снято") in ПИСЬМА), (None, True))
    сл = (слой(src, ".phv"), слой(src, ".phv.show ~ .pin-back.ask"), слой(src, ".phv.show ~ .pin-pop.crw-ask"), слой(src, ".pin-pop"))
    eq("вопрос, заданный из просмотра, стоит выше него: слой просмотра < подложки вопроса < окна вопроса (без правила окно — под просмотром)",
       (None not in сл and сл[0] < сл[1] < сл[2], None not in сл and сл[3] < сл[0]), (True, True))
    eq("за весь проход людям ушло: снятые удержания, амнистия и отмена — и ничего автору списаний",
       (sorted(set(k for k, t in ПИСЬМА)), [t for k, t in ПИСЬМА if k == STAR]), ([ВОД1, ВОД2, ВОД3], []))


# ── В. Чуткость ──────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("снять с одного — снимается со всех", db, "writeoff_comp_drop", "        if rest:\n", "        if False:\n"),
    ("доли остальных теряют время, автора и заметку", db, "writeoff_comp_drop", 'new = {k: v for k, v in comp.items() if k != "split"}', "new = {}"),
    ("остался один — а раскладка осталась", db, "writeoff_comp_drop", "if len(rest) > 1:", "if len(rest) > 0:"),
    ("повтор — отказ", db, "writeoff_comp_drop", "            return doc, None\n", "            return None, None\n"),
    ("сняли с одного — сообщение остальным", SR, "handle_writeoff_compensate", "await _writeoff_comp_gone(doc, [part])", "await _writeoff_comp_tell(doc)"),
    ("сняли целиком — сообщение автору списания, как раньше", SR, "handle_writeoff_compensate", "await _writeoff_comp_gone(doc, было)", "await _writeoff_comp_tell(doc)"),
    ("снимать можно и по несогласованному", SR, "_comp_refused", '"not_approved" if state != "ok" else иначе', "иначе"),
    ("событие «Дисциплины» без записи", discipline, "build", 'add(p, day, what, amount, "fine", view)', 'add(p, day, what, amount, "fine")'),
    ("амнистия на «Дисциплине» без записи", discipline, "build", 'add(p, day, what, amount, "amnesty", view)', 'add(p, day, what, amount, "amnesty")'),
    ("лента человека не знает списания удержания", fr, "pay_history", 'wid=v["wid"]', 'wid=""'),
    ("лента человека не знает, чья запись", fr, "pay_history", 'name=v["name"]', 'name=""'),
    ("запись без источника: удержание по списанию — как свободное", finance_pay, "penalty_view", "src=item.get('src') or ''", "src=''"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("переводов в «Истории РП−» нет", "    if(!sel.length) (d.moves || []).forEach(e => { if(e.from === 'rp') rows.push({...e, day: d.day, mv: true}); });\n", ""),
    ("в ленте переводы любых направлений", "(d.moves || []).forEach(e => { if(e.from === 'rp') rows.push(", "(d.moves || []).forEach(e => { if(true) rows.push("),
    ("переводы видны и под фильтром статьи", "    if(!sel.length) (d.moves || []).forEach(e => {", "    (d.moves || []).forEach(e => {"),
    ("перевод назван расходом без имени", "<div class=\"rp-history-name\">Перевод в ${FB_MV_TO[e.to] || '?'}</div>", "<div class=\"rp-history-name\">Расход</div>"),
    ("у перевода нет «Отменить»",
     "\n    <div class=\"rp-history-actions\"><button type=\"button\" data-id=\"${escS(e.id)}\" onclick=\"fbEntryDel(this.dataset.id, this)\" aria-label=\"Отменить перевод\"${FB.delBusy === e.id ? ' disabled' : ''}>",
     "\n    <div class=\"rp-history-actions\"><button type=\"button\" data-id=\"${escS(e.id)}\" onclick=\"fbEntryDel(this.dataset.id, this)\" aria-label=\"Отменить перевод\" disabled>"),
    ("перевод криптой подписан «наличными»", "const sub = [e.pay === 'crypto' ? 'криптой' : 'наличными', e.comment ? escS(e.comment) : '',", "const sub = ['наличными', e.comment ? escS(e.comment) : '',"),
    ("удержание по списанию из истории не открывается", "  const h = (fbCur(b).history || []).find(x => x.id === id); if(!h) return;\n  const main = pyrBody();",
     "  const h = (fbCur(b).history || []).find(x => x.id === id); if(!h) return;\n  if(h.src === 'writeoff'){ _toast('Удержание по списанию — меняется в «Списаниях»'); return; }\n  const main = pyrBody();"),
    ("у удержания по списанию — карандаш", "    wo || h.cancelled ? '' : `<button type=\"button\" class=\"zpd-pencil\"", "    h.cancelled ? '' : `<button type=\"button\" class=\"zpd-pencil\""),
    ("у удержания по списанию — «Отменить удержание»", "function zpdAct(h){ return h.src === 'writeoff' ?", "function zpdAct(h){ return false ?"),
    ("снимает удержание целиком, а не с человека", "{drop: h.name, seen: h.amount, as: _meName(),", "{who: '', amount: 0, as: _meName(),"),
    ("после снятия книга не перечитана", "fbApply(res.book); done(true); } else done(await reread());", "fbApply(res.book); done(true); } else done(true);"),
    ("после снятия нет итога", "    _toast(zpdDone(kind, P));\n", "    ;\n"),
    ("вопрос о снятии не называет человека", "<span>${escS(P.title)} · ${zpdFix(fbFmt(h.amount) + ' AED')}</span>", "<span></span>"),
    ("с «Дисциплины» назад — в «Штрафы / авансы / долги»", "  if(to === 'disc'){ document.getElementById('accOv').classList.remove('zpd'); fbDiscOpen(0, top); return; }\n", ""),
    ("на «Дисциплину» — в начало списка", "  else if(top !== undefined){ fbDiscPaint(); mid.scrollTop = top; }", "  else if(top !== undefined){ fbDiscPaint(); }"),
    ("из записи назад — на страницу человека, а не в ленту", "  if(to === 'personhist'){ FB.personSub = 'hist'; PYS.histTop = top; accOpen('finperson'); return; }\n", ""),
    ("в ленту — в её начало", "  if(to === 'personhist'){ FB.personSub = 'hist'; PYS.histTop = top; accOpen('finperson'); return; }", "  if(to === 'personhist'){ FB.personSub = 'hist'; accOpen('finperson'); return; }"),
    ("события «Дисциплины» не нажимаются", "          return r.item ? `<button type=\"button\" class=\"dsc-evr", "          return false ? `<button type=\"button\" class=\"dsc-evr"),
    ("нажимаются и события без записи", "          return r.item ? `<button type=\"button\" class=\"dsc-evr", "          return true ? `<button type=\"button\" class=\"dsc-evr"),
    ("запоздалый ответ «Дисциплины» рисует поверх", "  if(seq !== DISC_SEQ) return;\n  DISC = d;", "  DISC = d;"),
    ("карточки ленты не нажимаются", "  return r.type === 'item' && (r.kind === 'fine' || r.kind === 'hold')\n    ? `<button", "  return false\n    ? `<button"),
    ("нажимаются только штрафы", "  return r.type === 'item' && (r.kind === 'fine' || r.kind === 'hold')\n    ? `<button", "  return r.type === 'item' && (r.kind === 'fine')\n    ? `<button"),
    ("из ленты запись открывается без имени человека", "fbPenReview({...r, name: r.name || FB.person}, 'personhist', top));", "fbPenReview({...r, name: ''}, 'personhist', top));"),
    ("из ленты запись открывается без сдвига", "  navGo(1, () => fbPenReview({...r, name: r.name || FB.person}, 'personhist', top));", "  fbPenReview({...r, name: r.name || FB.person}, 'personhist', top);"),
    ("после действия книги других месяцев остаются в памяти", "function fbPenStale(){ fbDropFrom('', FB.month); }", "function fbPenStale(){}"),
    ("в списке удержаний у удержания по списанию нет крестика", "      ${!del ? '' : wo ? `<button class=\"fb-e-x\" onclick=\"fbItemWoDel(", "      ${!del || wo ? '' : false ? `<button class=\"fb-e-x\" onclick=\"fbItemWoDel("),
    ("крестик снимает удержание целиком, а не с человека", "{method: 'POST', body: {drop: who, as: _meName()}});", "{method: 'POST', body: {who: '', amount: 0, as: _meName()}});"),
    ("после крестика книга не перечитана", "  try{ await fbLoad(FB.month, true); }catch(e){}\n  FB.woDel = '';", "  FB.woDel = '';"),
    ("после крестика нет итога", "  _toast(ok ? `Удержание снято\\u00a0· ${who}\\u00a0· ${fbFmt(it.amount)}\\u00a0AED` : gone ? 'Списания уже нет' : 'Не удалось снять');", "  if(!ok) _toast(gone ? 'Списания уже нет' : 'Не удалось снять');"),
    ("вопрос из просмотра — под просмотром, как раньше", ".phv.show ~ .pin-back.ask{z-index:211}\n.phv.show ~ .pin-pop.crw-ask{z-index:212}\n", ""),
    ("после снятия со страницы записи список списаний в памяти прежний", "    fbPenStale(); if(kind === 'drop') ACC_WO = null;            // список", "    fbPenStale();            // список"),
    ("после крестика список списаний в памяти прежний", "\n  ACC_WO = null;                                                     // и список списаний", "\n  // и список списаний"),
    ("в просмотре списания нет «Снять удержание»", "    : (!no && r.comp)\n      ? `<button class=\"phv-no\" onclick=\"phvWoOff()\"", "    : false\n      ? `<button class=\"phv-no\" onclick=\"phvWoOff()\""),
    ("«Снять удержание» у списания без удержания", "    : (!no && !r.comp)\n      ? `<button class=\"phv-ok\" onclick=\"phvWoHold()\">Удержать с виновного</button>`\n",
     "    : false\n      ? `<button class=\"phv-ok\" onclick=\"phvWoHold()\">Удержать с виновного</button>`\n"),
    ("просмотр после снятия закрывается", "  if(здесь()){ if(_woFind(c.id)) _phvPaintWo(); else phvClose(); }", "  phvClose();"),
    ("в просмотре вопрос не называет человека", "`${who} · ${fmt(amount)} AED · ${r.name} × ${fmtQty(r.qty)}. С зарплаты сниматься не будет.`", "`С зарплаты сниматься не будет.`"),
)


async def _тихо(f):
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def прогон(что, src=None):
    """Чистая база, новое приложение (ручки берутся из модулей заново — и испорченные тоже), один раздел."""
    await база()
    app = web.Application(); fr.setup(app); SR.setup(app)
    async with TestClient(TestServer(app)) as cl:
        S = Сервер(cl)
        if что == "сервер":
            await сервер(S)
        else:
            await страница(S, str(cl.make_url("")).rstrip("/"), src)


async def поломки():
    раздел("── В. Порчи сервера: каждую ловят пункты ──")
    for имя, мод, функция, a, b in ПОРЧИ:
        было = _подмена(мод, функция, a, b)
        try:
            поймано, упал = await _тихо(lambda: прогон("сервер"))
        finally:
            setattr(мод, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    поймано, упал = await _тихо(lambda: прогон("сервер"))
    eq("после возврата правил сервер снова чистый", (поймано, упал), (0, ""))
    раздел("── В2. Порчи страницы: каждую ловят пункты ──")
    чистая = open(СТРАНИЦА, encoding="utf-8").read()
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if чистая.count(a) != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", чистая.count(a), 1)
            continue
        поймано, упал = await _тихо(lambda: прогон("страница", чистая.replace(a, b)))
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)


async def main():
    await прогон("сервер")
    await прогон("страница")
    if FAIL or os.environ.get("PENALTY_OFF_FAST"):
        print("── В. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " (PENALTY_OFF_FAST) ──"))
    else:
        await поломки()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
