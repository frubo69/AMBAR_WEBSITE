# -*- coding: utf-8 -*-
"""Недовоз закрытой приёмки принимает водитель района.

Владелец, 29 дек 2026: «смотри вчера был недовоз по заявке у B2, сейчас
сделай пож так чтобы водители могли сейчас этот недовоз принять». Приёмка B2 от
28 декабря: принята без сканирования, досканирована не вся, водитель заявил
недовоз по десяткам позиций, старший подтвердил, район закрылся сам. Внести
довезённое мог только старший из STAR — водителю закрытый район был заперт.

  А. Кто видит: водитель района и его сменщик, водитель другого района, который
     сам принимал эту приёмку; остальным и тест-водителю — ничего.
  Б. Приём настоящими ручками водителя: замок, скан, числа недовоза, склад,
     чек-лист STAR, «убрать», лишняя бутылка, вдвоём, последняя бутылка.
  В. Чего карточка не открывает: обычный скан закрытого района, чужой район,
     открытый район, заявку на другую базу; смену недовоз не держит.
  Г. Старший закрыл недовоз сам (внёс или вернули деньги) — экран водителя узнаёт.
  Д. Хронология заявки: бутылки одной позиции подряд — одной строкой.
  Е. Приложение водителя: карточка «Недовоз», экран, камера, что уходит на сервер.
  Ж. Чуткость: порчи сервера и страницы ловит провал пункта, а не обрыв.

Ручки, вход по подписи телеграма и функции страницы — настоящие; база в памяти.
Наружу ничего не уходит.

    python3 tools/test_short_driver.py [--без-порч]
"""
import asyncio, hashlib, hmac, inspect, json, os, subprocess, sys, tempfile, textwrap, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT)
import test_short_open as T                                        # noqa: E402 — гасит токены и .env до импорта модулей
from aiohttp import web                                            # noqa: E402
from aiohttp.test_utils import TestClient, TestServer              # noqa: E402
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import config_staff as staff, db, driver_routes as DR, stock_routes as SR, supply_log, supply_routes as sr   # noqa: E402

PAGE = os.path.join(ROOT, "driver", "index.html")
TOKEN = "11:TESTDRIVER"
B2, B3 = "bbay", "silicon"
# Кто вошёл: приёмщик B2, его сменщик, водитель B3, водитель B5, тест-водитель.
ПЕРВЫЙ, СМЕНЩИК, СОСЕД, ГОСТЬ, ТЕСТ = 5001, 5002, 5003, 5004, 5005
ЛЮДИ = {ПЕРВЫЙ: {"name": T.DRV[B2], "district": B2}, СМЕНЩИК: {"name": "Сменщик", "district": B2},
        СОСЕД: {"name": T.DRV[B3], "district": B3}, ГОСТЬ: {"name": T.DRV["tecom"], "district": "tecom"},
        ТЕСТ: {"name": "Тест", "district": B2, "test": True}}
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ВСЕГО[0] += not ТИХО[0]
    ок = дали == ждём
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]:
        print("\n" + t)


def подпись(uid):
    p = {"auth_date": str(int(time.time())), "user": json.dumps({"id": uid, "first_name": "x"})}
    ключ = hmac.new(b"WebAppData", TOKEN.encode(), hashlib.sha256).digest()
    строка = "\n".join(f"{k}={v}" for k, v in sorted(p.items()))
    p["hash"] = hmac.new(ключ, строка.encode(), hashlib.sha256).hexdigest()
    return "tma " + urllib.parse.urlencode(p)


C = {}                                                             # клиент настоящего приложения водителя


class Ответ(dict):
    """Ответ ручки: поля нет — пусто, а не обрыв: порча должна провалить пункт."""
    def __missing__(self, k):
        return Ответ()


async def зови(uid, путь, body=None, **q):
    h = {"Authorization": подпись(uid)}
    r = await (C["c"].get("/api/driver" + путь, headers=h, params=q) if body is None
               else C["c"].post("/api/driver" + путь, headers=h, json=body))
    return json.loads(await r.text(), object_hook=Ответ)


async def список(uid):
    return (await зови(uid, "/supply")).get("owed")


def первая(d):
    """Первая карточка недовоза; нет её — пустая."""
    return (d.get("owed") or [Ответ()])[0]


async def карта(uid):
    return первая(await зови(uid, "/supply"))


async def камера(uid, sid, o=B2, on=True, found=True):
    return await зови(uid, f"/supply/{sid}/hold", {"district": o, "on": on, **({"found": True} if found else {})})


async def скан(uid, sid, pid, c, o=B2, found=True, снять=True):
    if снять:
        await T.unhold(sid, o)
    return await зови(uid, f"/supply/{sid}/scan", {"district": o, "product_id": pid, "code": c, "erev": 0,
                                                    **({"found": True} if found else {})})


async def убрать(uid, sid, c, o=B2):
    await T.unhold(sid, o)
    return await зови(uid, f"/supply/{sid}/undo", {"district": o, "code": c})


def числа(x):
    return (x["need"], x["got"], x["left"], {l["id"]: (l["need"], l["got"], l["left"]) for l in x["lines"]})


async def приёмка_b2(sid="S28"):
    """Как на бою 28 декабря: принято без сканирования, досканировано не всё,
    недовоз заявил водитель, старший подтвердил — район закрылся сам."""
    await T.wipe()
    await T.add_supply(sid, {B2: {"p1": 4, "p59": 5, "p75": 2, "p31": 2}})
    await db._db.supplies.update_one({"_id": sid}, {"$set": {
        f"tasks.{B2}.noscan_at": datetime.now(timezone.utc) - timedelta(hours=2), f"tasks.{B2}.noscan_by": T.DRV[B2]}})
    await T.scan_n(sid, B2, "p1", 4)
    await T.scan_n(sid, B2, "p59", 2)
    await T.short_close(sid, B2, {"p59": 3, "p75": 2, "p31": 2})
    await T.unhold(sid, B2)
    t = (await db.supply_get(sid))["tasks"][B2]
    assert t.get("done_at") and sum(g["gap"] for g in t["gaps"]) == 7, t
    return sid


async def сервер():
    раздел("А. Кто видит недовоз")
    await T.wipe()
    await T.add_supply("S0", {B2: {"p1": 2}, B3: {"p1": 1}})
    eq("район открыт — недовоза нет, приёмка на месте", ((await зови(ПЕРВЫЙ, "/supply"))["owed"], len((await зови(ПЕРВЫЙ, "/supply"))["mine"])), ([], 1))
    sid = await приёмка_b2()
    d = await зови(ПЕРВЫЙ, "/supply")
    eq("других задач нет — а недовоз виден", (d["mine"], d["free"], d["extra"], len(d["owed"])), ([], [], [], 1))
    eq("числа — про недовоз: 7, а не про всю приёмку", числа(первая(d)),
       (7, 0, 7, {"p31": (2, 0, 2), "p59": (3, 0, 3), "p75": (2, 0, 2)}))
    x = первая(d)
    eq("карточка знает район, заявку и её день", (x["district_code"], x["district_name"], x["supply_id"], x["day"], x["positions"], x["erev"]),
       (sr.OFFICE_CODES[B2], sr.OFFICE_NAMES[B2], sid, T.DAY, 3, 0))
    eq("кто и как решал отчёт, водителю не уходит", sorted(k for k in x if k in ("by", "by_kind", "decided_by", "status", "driver", "done_at"))
       + [k for l in x["lines"] for k in l if k == "refund"], [])
    eq("сменщик того же района видит то же", числа((await карта(СМЕНЩИК))), числа(x))
    eq("водитель другого района — нет", await список(СОСЕД), [])
    eq("тест-водитель — нет", await список(ТЕСТ), [])
    await db._db.supplies.update_one({"_id": sid}, {"$set": {f"tasks.{B2}.driver": T.DRV["tecom"]}})
    eq("водитель B5, который сам принимал B2, — видит", len(await список(ГОСТЬ)), 1)
    eq("водители B2 тоже", (len(await список(ПЕРВЫЙ)), len(await список(СМЕНЩИК))), (1, 1))
    await db._db.supplies.update_one({"_id": sid}, {"$set": {f"tasks.{B2}.driver": T.DRV[B2]}})
    await T.add_supply("S29", {B2: {"p1": 1}, B3: {"p1": 1}}, at=datetime.now(timezone.utc))
    d = await зови(ПЕРВЫЙ, "/supply")
    eq("рядом с новой приёмкой — отдельным списком", (len(d["mine"]), len(d["owed"]), d["mine"][0]["supply_id"]), (1, 1, "S29"))

    раздел("Б. Приём")
    sid = await приёмка_b2()
    до = await T.stock(B2)
    h = await камера(СМЕНЩИК, sid)
    eq("камера у сменщика открывается", (h.get("ok"), h.get("verdict")), (True, None))
    eq("заново «начатой» приёмка не помечена", (await T.kinds(sid)).count("started"), 0)
    r = await скан(СМЕНЩИК, sid, "p59", "W1", снять=False)
    eq("бутылка принята: числа недовоза позиции", [r.get(k) for k in ("ok", "verdict", "need", "got", "left", "found", "finished")],
       [True, "taken", 3, 1, 2, True, False])
    q = await db.qr_get("W1") or {}
    eq("код — приход той же заявки, с именем водителя", [q.get(k) for k in ("src", "supply_id", "district", "status", "short_found", "driver")],
       ["intake", sid, B2, "active", True, "Сменщик"])
    eq("склад B2 вырос на бутылку", (await T.stock(B2))["p59"] - до["p59"], 1.0)
    x = (await карта(ПЕРВЫЙ))
    eq("в списке — внесено 1 из 7", числа(x)[:3], (7, 1, 6))
    eq("у второго водителя — кто вносит сейчас", (x["hold"]["live"], x["hold"]["who"]), (True, "Сменщик"))
    eq("у самого — своё, не «занято»", (await карта(СМЕНЩИК))["hold"]["live"], False)
    r = await скан(ПЕРВЫЙ, sid, "p59", "W2", снять=False)
    eq("двое разом — отказ с именем, код не занят", (r.get("verdict"), r.get("by"), await db.qr_get("W2")), ("busy", "Сменщик", None))
    eq("и камера тоже", (await камера(ПЕРВЫЙ, sid)).get("verdict"), "busy")
    await камера(СМЕНЩИК, sid, on=False)
    eq("закрыл камеру — свободно", (await камера(ПЕРВЫЙ, sid)).get("ok"), True)
    r = await скан(ПЕРВЫЙ, sid, "p59", "W2"); r = await скан(ПЕРВЫЙ, sid, "p59", "W3")
    eq("позиция добрана: 3 из 3", (r["got"], r["left"], r["finished"]), (3, 0, False))
    x = числа((await карта(ПЕРВЫЙ)))
    eq("добранная строка остаётся, счёт не прыгает: 3 из 7", x, (7, 3, 4, {"p31": (2, 0, 2), "p59": (3, 3, 0), "p75": (2, 0, 2)}))
    eq("у старшего в списке — только то, чего ещё ждём", (await T.owed())[(sid, B2)], {"p31": (2, 0, 2), "p75": (2, 0, 2)})
    r = await скан(ПЕРВЫЙ, sid, "p59", "W4")
    eq("лишнюю не берём", (r.get("verdict"), await db.qr_get("W4")), ("full", None))
    r = await скан(ПЕРВЫЙ, sid, "p1", "W5")
    eq("позицию без недовоза — тоже", (r.get("verdict"), await db.qr_get("W5")), ("full", None))
    r = await скан(ПЕРВЫЙ, sid, "p75", "W1")
    eq("код, который уже в реестре, — «известен» и под чем записан", (r.get("verdict"), r.get("ours"), r.get("as_id")), ("known", True, "p59"))
    r = await убрать(СОСЕД, sid, "W3")
    eq("чужой водитель убрать не может", (r.get("ok"), (await db.qr_get("W3") or {}).get("status")), (False, "active"))
    r = await убрать(СМЕНЩИК, sid, "W3")             # приёмку принимал не он, но район его
    eq("«убрать»: недовоз снова открыт на бутылку, код свободен", ([r.get(k) for k in ("ok", "need", "got", "left")], await db.qr_get("W3")),
       ([True, 3, 2, 1], None))
    eq("склад вернулся", (await T.stock(B2))["p59"] - до["p59"], 2.0)
    код = (await db._db.qr_codes.find_one({"supply_id": sid, "product_id": "p1"}))["_id"]
    eq("бутылку, принятую до закрытия, отсюда не убрать", (await убрать(ПЕРВЫЙ, sid, код)).get("verdict"), "closed")
    await скан(ПЕРВЫЙ, sid, "p59", "W3")
    for i in range(3):
        r = await скан(СМЕНЩИК, sid, "p31", f"BEER{i}")
    eq("пиво — по полкоробки: 1,5 из 2", (r["got"], r["left"], (r["unit"] or 0) > 1), (1.5, 0.5, True))
    await скан(СМЕНЩИК, sid, "p31", "BEER3")
    rows, _ = await T.chk()
    eq("чек-лист STAR: осталась Hennessy", [(r_["n"], r_["state"]) for r_ in rows], [(2, "late")])
    await скан(СМЕНЩИК, sid, "p75", "H1")
    r = await скан(СМЕНЩИК, sid, "p75", "H2")
    eq("последняя бутылка: недовоз принят", [r.get(k) for k in ("ok", "finished", "found", "left")], [True, True, True, 0])
    eq("карточка ушла у обоих", (await список(ПЕРВЫЙ), await список(СМЕНЩИК)), ([], []))
    eq("строка чек-листа тоже", (await T.chk())[0], [])
    eq("открытый экран узнаёт, что вносить нечего", [(await зови(ПЕРВЫЙ, f"/supply/{sid}", district=B2, owed="1")).get(k) for k in ("gone", "left")], [True, 0])
    eq("заявки такой нет — «не найдено», а не «внесено»", (await зови(ПЕРВЫЙ, "/supply/НЕТ", district=B2, owed="1")), {"error": "not_found"})
    v = await T.task(sid, B2)
    eq("район принят целиком: 13 из 13", (v["need"], v["got"], v["left"], v["short_left"]), (13, 13, 0, 0))
    eq("в истории приёмок водителя — тоже", [(x["supply_id"], x["got"]) for x in (await зови(ПЕРВЫЙ, "/supply/history"))["rows"]], [(sid, 13)])

    раздел("В. Чего карточка не открывает")
    sid = await приёмка_b2()
    r = await скан(ПЕРВЫЙ, sid, "p59", "X1", found=False)
    eq("обычный скан закрытого района — отказ, как был", (r.get("ok"), await db.qr_get("X1")), (False, None))
    eq("обычная камера — тоже", (await камера(ПЕРВЫЙ, sid, found=False)).get("ok"), False)
    r = await скан(СОСЕД, sid, "p59", "X2")
    eq("водитель другого района — «не ваша»", (r.get("verdict"), await db.qr_get("X2")), ("not_mine", None))
    eq("и камеру не откроет", (await камера(СОСЕД, sid)).get("ok"), False)
    eq("и экран недовоза у него пуст", (await зови(СОСЕД, f"/supply/{sid}", district=B2, owed="1"))["lines"], [])
    x = await зови(ПЕРВЫЙ, f"/supply/{sid}", district=B2, owed="1")
    eq("экран своего недовоза — та же запись, что в списке", x, (await карта(ПЕРВЫЙ)))
    r = await скан(ТЕСТ, sid, "p59", "X3")
    eq("тест-водителю склад закрыт", (r.get("error"), await db.qr_get("X3")), ("test_account", None))
    eq("недовоз цел", числа((await карта(ПЕРВЫЙ)))[:3], (7, 0, 7))
    eq("смену недовоз не держит", await DR._intake_left({"name": T.DRV[B2], "district": B2}), [])
    await T.add_supply("S30", {B2: {"p59": 2}})
    r = await скан(ПЕРВЫЙ, "S30", "p59", "X4")
    eq("в открытую приёмку пометкой недовоза не войти", (r.get("verdict"), await db.qr_get("X4")), ("full", None))
    r = await скан(ПЕРВЫЙ, "S30", "p59", "X5", found=False)
    eq("а обычным сканом она принимается, как раньше", (r.get("verdict"), r.get("found")), ("taken", None))
    await T.add_supply("S31", {B2: {"p59": 2}}, kind="extra", base="Другая база")
    await db._db.supplies.update_one({"_id": "S31"}, {"$set": {f"tasks.{B2}.done_at": datetime.now(timezone.utc), "status": "done",
        f"tasks.{B2}.gaps": [{"id": "p59", "name": T.NAMES["p59"], "need": 2, "got": 0, "gap": 2}]}})
    eq("заявка на другую базу — не недовоз Барракуды", [x["supply_id"] for x in await список(ПЕРВЫЙ)], [sid])
    r = await скан(ПЕРВЫЙ, "S31", "p59", "X6")
    eq("и скан в неё не проходит", (r.get("ok"), await db.qr_get("X6")), (False, None))

    раздел("Г. Старший закрыл недовоз сам")
    sid = await приёмка_b2()
    await T.refund(sid, B2, "p75")
    eq("вернули деньги за Hennessy — водителю её не ждать", числа((await карта(ПЕРВЫЙ))), (5, 0, 5, {"p31": (2, 0, 2), "p59": (3, 0, 3)}))
    r = await скан(ПЕРВЫЙ, sid, "p75", "G1")
    eq("и не принять", (r.get("verdict"), await db.qr_get("G1")), ("full", None))
    await T.own_scan(sid, B2, "p59", "G2")
    eq("внёс старший — у водителя 1 из 5", числа((await карта(ПЕРВЫЙ)))[:3], (5, 1, 4))
    await T.unhold(sid, B2); await T.refund(sid, B2, "p59"); await T.refund(sid, B2, "p31")
    eq("закрыто всё — карточки нет, экран закрывается", (await список(ПЕРВЫЙ), (await зови(ПЕРВЫЙ, f"/supply/{sid}", district=B2, owed="1")).get("gone")), ([], True))

    раздел("Д. Хронология заявки")
    sid = await приёмка_b2()
    for i in range(3):
        await скан(ПЕРВЫЙ, sid, "p59", f"T{i}")
    await скан(ПЕРВЫЙ, sid, "p75", "T3")
    шаги = lambda ev: [(e["who"], e["note"]) for e in ev if e["kind"] == "short_found"]
    eq("бутылки позиции подряд — одной строкой", шаги((await supply_log.timeline(sid))["events"]),
       [(T.DRV[B2], "Tanqueray 1 ltr · 3 из 3"), (T.DRV[B2], "Hennessy VSOP 1 ltr · 1 из 2")])
    await скан(СМЕНЩИК, sid, "p75", "T4")
    eq("другой человек — своей строкой", шаги((await supply_log.timeline(sid))["events"])[1:],
       [(T.DRV[B2], "Hennessy VSOP 1 ltr · 1 из 2"), ("Сменщик", "Hennessy VSOP 1 ltr · 2 из 2")])


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const D = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
const нет = [];
const фн = имя => {
  const m = src.match(new RegExp('\\n(?:async )?function ' + имя + '\\('));
  if(!m){ нет.push(имя); return ''; }
  const с = m.index + 1, конецСтроки = src.indexOf('\n', с), строка = src.slice(с, конецСтроки);
  if(/\}\s*(\/\/.*)?$/.test(строка) && строка.split('{').length === строка.split('}').length) return строка;
  return src.slice(с, src.indexOf('\n}\n', с) + 2);
};
const кус = (re, что) => { const m = src.match(re); if(!m){ нет.push(что); return ''; } return m[0]; };
const код = [
  кус(/\nconst esc = [\s\S]*?;\n/, 'esc'), кус(/\nconst fmt = n => [^\n]*\n/, 'fmt'),
  кус(/\nconst fmtQty = n => \{[\s\S]*?\};\n/, 'fmtQty'), кус(/\nconst _d = iso => \{[\s\S]*?\};\n/, '_d'),
  кус(/\nconst plural = [\s\S]*?\n\};\n/, 'plural'),
  ...['revOk', 'supAdopt', 'supWhen', 'owDay', 'owFrom', 'owOpen', 'owDone', 'supNum', 'supCard', 'renderSupply', 'supBadge', 'supOpen', 'supBack',
      'supPollStart', 'supPollStop', 'supOneQ', 'supPollTick', 'supTaskDiff', 'supTaskApply', 'supRenderTask', 'finReqCan', 'holdSend',
      'holdStop', 'supNext', 'supLineOpen', 'supLineClose', 'supLineSwap', 'camNums', 'supScan', 'supSyncLine', 'camRemove', 'supResync',
      'supRemoveOpen'].map(фн),
  кус(/\nSCANQ\.onDone = \(err, r, job\) => \{[\s\S]*?\n\};\n/, 'onDone'),
].join('\n');
if(нет.length){ console.log(JSON.stringify({error: 'на странице нет: ' + нет.join(', ')})); process.exit(0); }

const el = {};
const узел = id => el[id] || (el[id] = {innerHTML: '', textContent: '', style: {}, className: '', _c: new Set(),
  classList: {add: c => el[id]._c.add(c), remove: c => el[id]._c.delete(c), contains: c => el[id]._c.has(c), toggle(){}}});
const лог = {api: [], push: [], toast: [], load: 0, stop: 0, cam: 0};
let ОТВЕТ = () => ({ok: true});
const ENV = {лог, узел, api: async (путь, o = {}) => { лог.api.push([o.method || 'GET', путь, o.body || o.params || null]); return ОТВЕТ(путь, o); }};
const page = new Function('ENV', `
  const лог = ENV.лог;
  let SUP = null, TASK = null, LREV = {}, LINE = null, SCAN_ROWS = [], RM = false, RM_GONE = new Set(), RM_FREED = '', TASK_UPD = null,
      PRICES_OPEN = false, _supPollT = null, _supPollBusy = false, _holdT = null, _rmBusy = false, TAB = 'supply', MVQ = {}, WO_LOG = [], SUP_HIST = [];
  const SUP_FOLD = new Set(), FIN_REQ_MIN = 0.9;
  const document = {getElementById: id => id === 'camV' && !ENV.камера ? null : ENV.узел(id), hidden: false};
  const window = {}, tg = {HapticFeedback: {notificationOccurred(){}, impactOccurred(){}, selectionChanged(){}}};
  const drvApi = {drvFetch: ENV.api}, SCANQ = {push: j => лог.push.push(j), onDone: null};
  const SCAN = {seen: new Set(), seenAt: new Map(), stop(){ лог.stop++; ENV.камера = false; }, start: async () => { лог.cam++; }, hasTorch: () => false};
  const toast = (m) => лог.toast.push(m), _setText = (id, v) => { ENV.узел(id).textContent = v; };
  const svg = () => '', blank = (a, t) => 'ПУСТО: ' + t, woFoot = () => '', camFlash = () => {}, camFeed = () => {}, camPaint = () => {}, camTorchShow = () => {};
  const supRenderDone = () => { ENV.узел('supMid').innerHTML = 'ЗАКРЫТА'; }, supRenderPrices = () => {}, shLoad = () => {};
  const supRenderCam = () => { ENV.камера = true; }, camRmSet = on => { RM = !!on; }, supIdle = 0, supRepeat = 0, camHold = 0;
  const чистый = h => h.replace(/<[^>]+>/g, '');
  const supLoad = () => { лог.load++; }, hhmm = () => '12:00', setInterval = f => 1, clearInterval = () => {};
  const mvqGiveCard = () => '', mvqTakeCard = () => '', supGiveBack = 0, supUpdOk = 0;
` + код + `
  return {
    дать: s => { SUP = s; }, список: () => { renderSupply(); return ENV.узел('body').innerHTML; }, развернуть: k => SUP_FOLD.add(k),
    открыть: (s, o) => owOpen(s, o), дальше: () => supNext(), скан: c => supScan(c), ответ: (r, j) => SCANQ.onDone(null, r, j),
    опрос: () => supPollTick(), сверить: () => supResync(), убрать: c => camRemove(c), к_списку: () => supLineClose(), назад: () => supBack(), снять: () => supRemoveOpen(),
    задача: () => TASK && JSON.parse(JSON.stringify(TASK)), строка: () => LINE && LINE.id, значок: () => { supBadge(); return ENV.узел('tbSup').style.display; },
    обычная: (s, o, t) => supOpen(s, o, t), счёт: () => чистый(ENV.узел('supV').innerHTML),
  };
`)(ENV);
const чист = h => h.replace(/<svg[\s\S]*?<\/svg>/g, '').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
const экран = () => ({t: узел('supT').textContent, s: узел('supS').textContent, act: узел('supAct').style.display === 'none' ? '' : узел('supAct').textContent,
  mid: чист(узел('supMid').innerHTML), bot: чист(узел('supBot').innerHTML), кнопок: (узел('supBot').innerHTML.match(/<button/g) || []).length,
  открыт: узел('supScr')._c.has('show')});
const ждать = мс => new Promise(r => setTimeout(r, мс)), копия = x => JSON.parse(JSON.stringify(x));
(async () => {
  const out = {};
  const лист = owed => ({mine: [], free: [], extra: [], taken: [], owed});
  try{
    page.дать({mine: [], free: [], extra: [], taken: []}); out.пусто = чист(page.список());
    page.дать({mine: [], free: [], extra: [], taken: [], owed: []}); out.пусто2 = чист(page.список());
    page.дать(лист([D.owed]));
    const h = page.список();
    out.карточка = чист(h); out.кнопка = (h.match(/class="dc-btn[^"]*" onclick="([^"]+)"/) || [])[1]; out.взять = /supClaim/.test(h);
    out.значок = page.значок();
    page.развернуть(D.owed.supply_id + '/' + D.owed.district); out.развёрнута = чист(page.список());
    page.дать(лист([D.half])); out.начатая = чист(page.список());
    page.дать(лист([D.busy])); out.занятая = чист(page.список());
    page.дать({...лист([D.owed]), mine: [D.mine]}); out.рядом = чист(page.список());
    page.дать(лист([D.owed]));
    // экран
    page.открыть('НЕТ', D.owed.district); out.чужая = page.задача();
    ОТВЕТ = () => копия(D.owed);
    page.открыть(D.owed.supply_id, D.owed.district);
    out.экран = экран(); out.открыли = лог.api.slice(); await ждать(2);
    лог.api.length = 0; ОТВЕТ = () => ({ok: true});
    await page.дальше(); await ждать(2);
    out.камера = {n: лог.cam, api: лог.api.slice(), line: page.строка()};
    page.скан('CODE-1');
    out.скан = лог.push.map(j => ({path: j.path, found: j.body.found, pid: j.body.product_id, erev: j.body.erev}));
    page.ответ(копия(D.ans1), лог.push[0]);
    out.после = [page.задача().got, page.задача().left, page.задача().lines.find(l => l.id === 'p31'), page.счёт()];
    лог.api.length = 0; ОТВЕТ = () => копия(D.half2);
    await page.опрос(); out.опрос = {api: лог.api.slice(), got: page.задача().got, need: page.задача().need};
    лог.api.length = 0; await page.сверить(); out.сверка = лог.api.slice();
    page.к_списку(); out.экран2 = экран();
    лог.api.length = 0; ОТВЕТ = () => ({ok: true, sec: 40});
    await page.снять(); out.снять = лог.api.slice(); page.к_списку();
    // последняя бутылка
    page.к_списку(); page.назад(); page.дать(лист([D.last])); ОТВЕТ = () => копия(D.last);
    page.открыть(D.last.supply_id, D.last.district); await ждать(2); ОТВЕТ = () => ({ok: true});
    await page.дальше(); await ждать(2); page.скан('CODE-2'); лог.toast.length = 0; лог.load = 0;
    page.ответ(копия(D.ansLast), лог.push[лог.push.length - 1]);
    ОТВЕТ = () => копия(D.gone); await page.опрос();                 // опрос пришёл раньше, чем камера закрылась сама
    await ждать(760);
    out.конец = {toast: лог.toast.slice(), задача: page.задача(), открыт: экран().открыт, load: лог.load};
    // внесли без нас: опрос отвечает «нечего»
    page.дать(лист([D.owed])); ОТВЕТ = () => копия(D.owed);
    page.открыть(D.owed.supply_id, D.owed.district); await ждать(2); лог.toast.length = 0; ОТВЕТ = () => копия(D.gone);
    await page.опрос(); out.безНас = {toast: лог.toast.slice(), задача: page.задача(), открыт: экран().открыт};
    // сервер отказал скану: вносит другой (замок перехвачен) — и состав правили
    ОТВЕТ = () => копия(D.owed); page.открыть(D.owed.supply_id, D.owed.district); await ждать(2); ОТВЕТ = () => ({ok: true});
    await page.дальше(); await ждать(2); page.скан('CODE-4');
    page.ответ(копия(D.ansBusy), лог.push[лог.push.length - 1]); await ждать(640);
    out.перехват = {...экран(), задача: !!(page.задача() || {}).owed, строка: page.строка()};
    ОТВЕТ = () => ({ok: true}); await page.дальше(); await ждать(2); page.скан('CODE-5'); лог.api.length = 0; ОТВЕТ = () => копия(D.half);
    page.ответ({ok: false, verdict: 'outdated', task: копия(D.closed)}, лог.push[лог.push.length - 1]); await ждать(2);
    out.правили = {api: лог.api.slice(), owed: !!(page.задача() || {}).owed, got: (page.задача() || {}).got};
    page.к_списку(); page.назад();
    // вносит другой
    page.дать(лист([D.busy])); ОТВЕТ = () => копия(D.busy); page.открыть(D.busy.supply_id, D.busy.district); out.экранЗанят = экран(); await ждать(2); page.назад();
    // обычная приёмка — как была
    лог.api.length = 0; лог.push.length = 0; ОТВЕТ = () => ({ok: true});
    await page.обычная(D.mine.supply_id, D.mine.district, копия(D.mine));
    out.обычный = экран();
    await page.дальше(); await ждать(2); page.скан('CODE-3');
    out.обычныйСкан = {found: 'found' in лог.push[0].body, hold: лог.api.map(x => x[2])};
    page.к_списку(); лог.api.length = 0; ОТВЕТ = () => копия(D.mine); await page.опрос(); out.обычныйОпрос = лог.api.slice();
  }catch(e){ out.error = String(e && e.stack || e).slice(0, 700); }
  console.log(JSON.stringify(out));
  process.exit(0);
})();
"""


def узел(D, src):
    with tempfile.TemporaryDirectory() as tmp:
        js, data, html = (os.path.join(tmp, n) for n in ("page.js", "data.json", "page.html"))
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        open(data, "w", encoding="utf-8").write(json.dumps(D, ensure_ascii=False, default=str))
        open(html, "w", encoding="utf-8").write(src)
        try:
            r = subprocess.run(["node", js, html, data], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return {}, "узел завис"
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                # noqa: BLE001
        return {}, (r.stderr or r.stdout or "узел ничего не ответил")[-400:]
    return out, out.pop("error", "")


async def ответы():
    """Настоящие ответы сервера — для страницы."""
    sid = await приёмка_b2()
    D = {"owed": (await список(ПЕРВЫЙ))[0]}
    D["ans1"] = await скан(ПЕРВЫЙ, sid, "p31", "PG0")
    D["half"] = (await список(ПЕРВЫЙ))[0]
    D["busy"] = (await список(СМЕНЩИК))[0]           # замок держит первый
    D["ansBusy"] = await скан(СМЕНЩИК, sid, "p31", "PG9", снять=False)
    D["closed"] = await T.task(sid, B2)
    await скан(ПЕРВЫЙ, sid, "p31", "PG1")
    D["half2"] = await зови(ПЕРВЫЙ, f"/supply/{sid}", district=B2, owed="1")
    остальное = ["p31", "p31", "p59", "p59", "p59", "p75", "p75"]
    for i, p in enumerate(остальное):
        if i == len(остальное) - 1:
            await T.unhold(sid, B2)
            D["last"] = (await список(ПЕРВЫЙ))[0]
        D["ansLast"] = await скан(ПЕРВЫЙ, sid, p, f"PL{i}")
    D["gone"] = await зови(ПЕРВЫЙ, f"/supply/{sid}", district=B2, owed="1")
    await T.add_supply("S29", {B2: {"p1": 3}}, at=datetime.now(timezone.utc))
    D["mine"] = (await зови(ПЕРВЫЙ, "/supply"))["mine"][0]
    return D


def страница(D, r, сбой, src=None):
    раздел("Е. Приложение водителя")
    eq("страница собралась", сбой, "")
    код, имя = sr.OFFICE_CODES[B2], sr.OFFICE_NAMES[B2]
    g = lambda k, *по: (lambda v: v if not по else [v.get(x) if isinstance(v, dict) else None for x in по])(r.get(k) or {})
    eq("нет ни приёмки, ни недовоза — «Принимать нечего», и со старым ответом сервера тоже", (r.get("пусто"), r.get("пусто2")),
       ("ПУСТО: Принимать нечего",) * 2)
    eq("карточка: раздел, район, заявка какого дня, сколько ждём, одна кнопка", r.get("карточка"),
       f"Недовоз {код} {имя} заявка от 10 декабря 7 бут. 3 позиции Сканировать")
    eq("кнопка открывает недовоз, а не «Взять»", (r.get("кнопка"), r.get("взять")), (f"owOpen('{D['owed']['supply_id']}','{B2}')", False))
    eq("значок на вкладке из-за недовоза не горит", r.get("значок"), "none")
    eq("разворачивается в список позиций", r.get("развёрнута"),
       f"Недовоз {код} {имя} заявка от 10 декабря 7 бут. 3 позиции Heineken 0.33 can 2 Hennessy VSOP 1 ltr 2 Tanqueray 1 ltr 3 Сканировать")
    eq("начали — внесено из сколько и остаток", r.get("начатая"), f"Недовоз {код} {имя} заявка от 10 декабря 0,5 / 7 3 позиции · осталось 6,5 "
       "Heineken 0.33 can 0,5 /2 Hennessy VSOP 1 ltr 2 Tanqueray 1 ltr 3 Сканировать")
    eq("вносит другой — его имя и «Смотреть»", (f"{T.DRV[B2]} вносит сейчас" in r.get("занятая", ""), r.get("занятая", "").endswith("Смотреть")), (True, True))
    eq("рядом с приёмкой — после неё, своим разделом", ("Моя приёмка" in r.get("рядом", ""), r.get("рядом", "").find("Моя приёмка") < r.get("рядом", "").find("Недовоз")), (True, True))
    eq("недовоза в списке уже нет — экран не открывается", r.get("чужая"), None)
    eq("экран: район, «Недовоз · заявка от…», без «Вернуть задачу»", g("экран", "t", "s", "act", "открыт"), [f"{код} · {имя}", "Недовоз · заявка от 10 декабря", "", True])
    eq("сверху — сколько позиций и бутылок, ниже позиции", g("экран", "mid"),
       ["недовоз 0 из 3 позиций добрано 0 из 7 бутылок Heineken 0.33 can 2 Hennessy VSOP 1 ltr 2 Tanqueray 1 ltr 3"])
    eq("внизу остаток и одна кнопка", g("экран", "bot", "кнопок"), ["Осталось принять 7 из 7 Начать сканирование", 1])
    eq("открылся из списка — и тут же сверился с сервером", r.get("открыли"), [["GET", f"/api/driver/supply/{D['owed']['supply_id']}", {"district": B2, "owed": 1}]])
    eq("камера: сперва замок с пометкой недовоза, первая позиция", r.get("камера"),
       {"n": 1, "api": [["POST", f"/api/driver/supply/{D['owed']['supply_id']}/hold", {"district": B2, "on": True, "found": True}]], "line": "p31"})
    eq("скан уходит в ту же заявку с пометкой недовоза", r.get("скан"),
       [{"path": f"/api/driver/supply/{D['owed']['supply_id']}/scan", "found": True, "pid": "p31", "erev": 0}])
    eq("ответ сервера — в строке, в общем счёте и у камеры", r.get("после"),
       [0.5, 6.5, {"id": "p31", "name": "Heineken 0.33 can", "unit": D["owed"]["lines"][0]["unit"], "need": 2, "got": 0.5, "left": 1.5}, "0,5 / 2"])
    запрос = [["GET", f"/api/driver/supply/{D['owed']['supply_id']}", {"district": B2, "owed": 1}]]
    eq("открытый экран перечитывает недовоз, а не всю приёмку", (g("опрос", "api"), g("опрос", "got", "need")), ([запрос], [1, 7]))
    eq("и сверка чисел тоже", r.get("сверка"), запрос)
    eq("после первых бутылок — «Убрать бутылку» и «Продолжить сканирование»", g("экран2", "act", "bot", "кнопок"),
       ["Убрать бутылку", "Осталось принять 6 из 7 Продолжить сканирование", 1])
    eq("«Убрать бутылку» берёт тот же замок", (r.get("снять") or [None])[0],
       ["POST", f"/api/driver/supply/{D['owed']['supply_id']}/hold", {"district": B2, "on": True, "found": True}])
    eq("последняя бутылка — «Недовоз принят» один раз, экран закрыт, список перечитан", r.get("конец"),
       {"toast": ["Недовоз принят"], "задача": None, "открыт": False, "load": 1})
    eq("закрыли без нас — «Недовоз закрыт», экран уходит сам", r.get("безНас"), {"toast": ["Недовоз закрыт"], "задача": None, "открыт": False})
    mid = lambda k: (g(k, "mid")[0] or "")
    eq("замок перехватил другой — остаёмся на недовозе: кто вносит, кнопок нет",
       (g("перехват", "s", "кнопок", "задача", "строка"), f"{T.DRV[B2]} вносит сейчас" in mid("перехват")), (["Недовоз · заявка от 10 декабря", 0, True, None], True))
    eq("состав правили — перечитываем недовоз, а не показываем закрытую приёмку", r.get("правили"),
       {"api": [["GET", f"/api/driver/supply/{D['owed']['supply_id']}", {"district": B2, "owed": 1}]], "owed": True, "got": 0.5})
    eq("вносит другой: кто и сколько, кнопок нет", (g("экранЗанят", "кнопок"), f"{T.DRV[B2]} вносит сейчас 0,5 из 7" in mid("экранЗанят"), "Коды с полки" in mid("экранЗанят")),
       ([0], True, False))
    eq("обычная приёмка: «Вернуть задачу» и её кнопки на месте", (g("обычный", "act", "кнопок"), "Принять без сканирования" in (g("обычный", "bot")[0] or "")), (["Вернуть задачу", 3], True))
    eq("её скан и замок — без пометки недовоза", r.get("обычныйСкан"), {"found": False, "hold": [{"district": B2, "on": True}]})
    eq("и опрос — задачи района", r.get("обычныйОпрос"), [["GET", "/api/driver/supply/S29", {"district": B2}]])


def _подмена(модуль, имя, a, b):
    f = getattr(модуль, имя)
    s = textwrap.dedent(inspect.getsource(f))
    assert s.count(a) == 1, f"образец порчи не один в {имя}: {a!r} × {s.count(a)}"
    exec(compile(s.replace(a, b), модуль.__file__, "exec"), модуль.__dict__)
    return f


ПОРЧИ = (
    (sr, "недовоз видит любой водитель", "_owed_driver", "return bool(me) and (", "return bool(me) and (True or "),
    (sr, "только район, без приёмщика", "_owed_driver", ' or (task or {}).get("driver") == me', ""),
    (sr, "только приёмщик, без района", "_owed_driver", "bool(home) and home == oid or ", ""),
    (sr, "без задач списка нет", "tasks_for_driver", '"taken": [], "owed": owed}', '"taken": [], "owed": []}'),
    (sr, "рядом с приёмкой списка нет", "tasks_for_driver", '"taken": other, "owed": owed}', '"taken": other, "owed": []}'),
    (sr, "добранная строка пропадает", "owed_for_driver", "full=True", "full=False"),
    (sr, "водителю уходит, кто решил отчёт", "_owed_brief", '"rev", "erev", "hold")', '"rev", "erev", "hold", "decided_by")'),
    (sr, "скан недовоза берёт любой", "task_scan", "if found and not owner and not _owed_driver(task, oid, me, home):", "if False:"),
    (sr, "водителю закрытый район закрыт, как раньше", "task_scan", "if owner or found else None", "if owner else None"),
    (sr, "закрытый район открыт и обычному скану", "task_scan", "if owner or found else None", "if True else None"),
    (sr, "убрать может только старший", "task_undo", "and (owner or _owed_driver(task, oid, me, home))", "and owner"),
    (sr, "убрать может любой", "task_undo", "and (owner or _owed_driver(task, oid, me, home))", "and True"),
    (sr, "камера недовоза водителю не открывается", "task_hold", "(bool(owner) or bool(found) and _owed_driver(task, oid, me, home))", "bool(owner)"),
    (sr, "камера недовоза открывается любому", "task_hold", "bool(found) and _owed_driver(task, oid, me, home)", "bool(found)"),
    (sr, "камера закрытого района открывается и без карточки", "task_hold", "bool(found) and _owed_driver", "_owed_driver"),
    (sr, "экран не узнаёт, что вносить нечего", "owed_task", '"gone": True', '"gone": False'),
    (supply_log, "в хронологии строка на каждую бутылку", "_found_runs", 'if e["kind"] == "short_found" and out and чьё(out[-1]) == чьё(e):', "if False:"),
    (supply_log, "«последний скан» рвёт пачку", "timeline", 'out = _found_runs(sorted(jl, key=lambda e: (e["at"], e["seq"])))\n', "out = list(jl)\n"),
    (supply_log, "чужие бутылки в одной строке", "_found_runs", 'e["who"], ', ""),
)
ПОРЧИ_РУЧЕК = (
    ("скан без пометки до сервера", "handle_supply_scan", 'found=bool(body.get("found"))', "found=False"),
    ("скан не знает район водителя", "handle_supply_scan", 'home=me.get("district") or "")', 'home="")'),
    ("«убрать» не знает район водителя", "handle_supply_undo", 'home=me.get("district") or "")', 'home="")'),
    ("замок не знает район водителя", "handle_supply_hold", 'home=me.get("district") or "")', 'home="")'),
    ("экран получает всю приёмку", "handle_supply_task", 'if request.query.get("owed"):', "if False:"),
)
ПОРЧИ_СТРАНИЦЫ = (
    ("раздела «Недовоз» нет", "h += OW.map(supCard).join('');", ""),
    ("при одном недовозе — «Принимать нечего»", " && !мвВсего && !OW.length){", " && !мвВсего){"),
    ("кнопка — «Взять»", "    ${t.owed\n      ? `<button", "    ${false\n      ? `<button"),
    ("на экране — «Вернуть задачу»", "else if(t.got === 0 && !ns && !t.owed){", "else if(t.got === 0 && !ns){"),
    ("скан без пометки", "erev: TASK.erev,\n                    ...(TASK.owed ? {found: true} : {})}", "erev: TASK.erev}"),
    ("замок без пометки", "on: !!on, ...(TASK.owed ? {found: true} : {})}", "on: !!on}"),
    ("пометка у любой приёмки", "on: !!on, ...(TASK.owed ? {found: true} : {})}", "on: !!on, found: true}"),
    ("экран перечитывает всю приёмку", "return t.owed ? {district: t.district, owed: 1} : {district: t.district};", "return {district: t.district};"),
    ("экран не уходит, когда вносить нечего", "if(TASK.owed && r.gone) return owDone();", ""),
    ("после последней бутылки — «Приёмка завершена»", "if(r.found){ setTimeout(owDone, 700); return; }", ""),
    ("закрыли без нас — «принят»", "toast(сами ? 'Недовоз принят' : 'Недовоз закрыт');", "toast('Недовоз принят');"),
    ("открыли — и не сверились", "  supPollTick();                 // карточка", "  // карточка"),
    ("замок перехватили — показывает закрытую приёмку", "if(TASK && TASK.owed) TASK.hold = {live: true, who: r.by || 'старший'};\n    else if(r.task)", "if(r.task)"),
    ("состав правили — показывает закрытую приёмку", "if(TASK && TASK.owed) supResync();\n    else if(r.task)", "if(r.task)"),
    ("половинка пива — «0 5»", "function supNum(n){ return TASK && TASK.owed ? fmtQty(n) : fmt(n); }", "function supNum(n){ return fmt(n); }"),
    ("кнопки обычной приёмки на недовозе", "${held || t.owed && all ? '' : t.owed\n", "${held || t.owed && all ? '' : false\n"),
    ("день заявки не назван", "    : t.owed ? esc(owFrom(t))\n", ""),
    ("подсказка про старшего при другом водителе", "${t.owed ? '' : '<div class=\"dupd-s\">", "${false ? '' : '<div class=\"dupd-s\">"),
)


async def _тихо(f):
    """Прогон без печати: (провалов пунктами, упал ли)."""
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


async def поднять():
    app = web.Application()
    DR.setup(app)
    app.on_startup.clear(); app.on_cleanup.clear()
    C["c"] = TestClient(TestServer(app))
    await C["c"].start_server()


async def поломки(D, src):
    раздел("Ж. Порчи сервера")
    for модуль, имя, функция, a, b in ПОРЧИ:
        было = _подмена(модуль, функция, a, b)
        try:
            поймано, упал = await _тихо(сервер)
        finally:
            setattr(модуль, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    for имя, функция, a, b in ПОРЧИ_РУЧЕК:           # ручки смонтированы — приложение поднимаем заново
        было = getattr(DR, функция)
        s = open(DR.__file__, encoding="utf-8").read()
        i = s.index(f"async def {функция}(")
        тело = s[i:s.index("\n\n\n", i)]
        assert тело.count(a) == 1, (функция, a, тело.count(a))
        обёртки = "@require_driver\n@_no_test\n"
        exec(compile(обёртки + тело.replace(a, b), DR.__file__, "exec"), DR.__dict__)
        await C["c"].close(); await поднять()
        try:
            поймано, упал = await _тихо(сервер)
        finally:
            setattr(DR, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    await C["c"].close(); await поднять()
    eq("после возврата правил сценарий снова чистый", await _тихо(сервер), (0, ""))
    раздел("Ж2. Порчи страницы")

    def одна(x):
        _, a, b = x
        return (src.count(a), *(узел(D, src.replace(a, b)) if src.count(a) == 1 else ({}, "")))
    with ThreadPoolExecutor(4) as ex:
        все = list(ex.map(одна, ПОРЧИ_СТРАНИЦЫ))
    for (раз, r, сбой), (имя, a, b) in zip(все, ПОРЧИ_СТРАНИЦЫ):
        if раз != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", раз, 1); continue

        async def прогон(): страница(D, r, сбой)
        поймано, упал = await _тихо(прогон)
        eq(f"пойман ({поймано}{', сценарий оборван: ' + (сбой or упал)[:160] if сбой or упал else ''}): {имя}", поймано > 0 and not сбой and not упал, True)


async def main():
    db._db = AsyncMongoMockClient()["ambar_short_driver"]
    db.supply_take, db.supply_untake = T._take, T._untake
    cat = SR._catalog()
    SR._biz_day = lambda *a, **k: T.DAY

    async def нет(*a, **k): return None
    async def пусто(*a, **k): return []
    import owner_auth, owner_routes, backdate, pay_notify
    owner_routes.notify_owners = owner_routes.notify_owners_force = owner_routes.notify_owners_photo = пусто
    backdate.notify = пусто; pay_notify.tell_safe = нет
    owner_auth.install_alerter(None)
    DR.DRIVER_BOT_TOKEN = TOKEN
    staff.sync = нет
    staff.driver_by_tg = lambda uid, *a, **k: ЛЮДИ.get(uid)
    staff.is_gone = staff.is_away = lambda *a, **k: False
    for o in T.COUNT:
        await db.save_stock_count(o, "2026-12-09", {
            "district": o, "day": "2026-12-09", "counted_at": T.T0.isoformat(), "first_time": False, "counted_by": 0,
            "lines": [{"id": p, "name": T.NAMES[p], "price": 100, "unit": SR._unit(cat[p]), "actual": q, "counted": True}
                      for p, q in T.COUNT[o].items()]})
    await поднять()
    src = open(PAGE, encoding="utf-8").read()
    try:
        await сервер()
        D = await ответы()
        r, сбой = узел(D, src)
        страница(D, r, сбой)
        if FAIL or "--без-порч" in sys.argv:
            print("\nЖ. порчи не гонялись" + (": сценарий не прошёл" if FAIL else ""))
        else:
            await поломки(D, src)
    finally:
        await C["c"].close()
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
