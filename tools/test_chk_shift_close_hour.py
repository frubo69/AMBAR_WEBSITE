"""Чек-лист STAR, строка «Смена открыта / закрыта»: о закрытии она говорит с 5:00, а красной
становится в 6:00.

Владелец, 20 дек 2026, около 5:50 утра: «а почему в чек листе смены открыты закрыты красным горит».
Строка краснела с 5:00, а районы закрываются около шести (по журналу за две недели операторы —
с 5:50, последний водитель — чаще всего между 6:05 и 6:40): почти час каждое утро она горела, когда
закрывать ещё рано. Предложено: до шести — зелёная с крестиком «закрыто 0 из 5», с шести — красная,
если закрылись не все. Ответ: «Да, с 6:00».

Настоящие ручки STAR на базе в памяти и остановленные часы: GET /api/owner/checklist (без day, как
спрашивает страница) и GET /api/owner/shift-state (плитка «Районов»); значок строки рисует настоящая
chkRow страницы в node, цвет — из стилей страницы. Имена выдуманные, районы настоящие. Тест ничего
никуда не шлёт: ключи ботов и базы обнуляются до загрузки кода.

    python3 tools/test_chk_shift_close_hour.py
"""
import asyncio, json, os, re, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from datetime import datetime, timedelta, timezone                    # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_routes as own, config_staff as staff, owner_auth     # noqa: E402
from config_offices import OFFICE_IDS, OFFICE_CODES as КОД            # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


owner_auth.install_alerter(None)
B1, B2, B3, B4, B5 = OFFICE_IDS
ВОД = {o: f"Тест-водитель {КОД[o]}" for o in OFFICE_IDS}
СМЕНА, УТРО = "2026-12-19", "2026-12-20"


class Часы(datetime):
    """Часы чек-листа стоят там, где их поставили."""
    стоят = None

    @classmethod
    def now(cls, tz=None):
        return cls.стоят.astimezone(tz) if tz else cls.стоят.astimezone(timezone.utc).replace(tzinfo=None)


own.datetime = Часы


def часы(день, чч_мм):
    ч, м = map(int, чч_мм.split(":"))
    Часы.стоят = datetime(*map(int, день.split("-")), ч, м, tzinfo=own.DUBAI_TZ)


async def ручка(h, путь):
    r = make_mocked_request("GET", путь); r["owner_id"] = 1; r["owner_user"] = {"id": 1}
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    return json.loads((await h(r)).text)


async def вид(день, чч_мм):
    """(подпись, состояние), сколько горит всего в счёте значка CHECK, плитка «Районов»."""
    часы(день, чч_мм)
    d = await ручка(own.handle_checklist, "/api/owner/checklist")
    r = next(x for x in d["rows"] if x["id"] == "shift")
    горит = sum(1 for x in d["rows"] if x["state"] in ("late", "now"))
    сч = d["counts"]
    assert (сч.get("late") or 0) + (сч.get("now") or 0) == горит, "счёт значка разошёлся со строками"
    p = await ручка(own.handle_shift_state, "/api/owner/shift-state")
    return {"строка": (r["s"], r["state"]), "n": r["n"], "срок": (r["due"], r["late_min"]), "сутки": d["day"],
            "прочие горят": горит - (r["state"] in ("late", "now")), "горит": горит,
            "плитка": (p["phase"], p["closed"] if p["phase"] == "closing" else p["open"], p["total"]), "r": r}


async def начисто():
    db._db = AsyncMongoMockClient()["chk_close_hour"]
    for o in OFFICE_IDS:
        await db.driver_add(ВОД[o], o, 1)
    await staff.sync(force=True)


async def открыть(*районы):
    t = datetime(2026, 12, 19, 8, 0, tzinfo=timezone.utc)
    for o in районы:
        await db.shift_open(СМЕНА, o, {"opened_at": t, "operator": "Тест", "drivers": {ВОД[o]: True}})
        await db.save_driver_day(СМЕНА, ВОД[o], {"working": True, "shift_open_at": t, "shift_close_at": None})


async def закрыть(*районы, водители=True):
    t = datetime(2026, 12, 20, 1, 53, tzinfo=timezone.utc)
    for o in районы:
        await db.shift_close(СМЕНА, o, {"closed_at": t, "by_name": "Тест"})
        if водители:
            await db.save_driver_day(СМЕНА, ВОД[o], {"shift_close_at": t})


УЗЕЛ = r"""
const fs = require('fs'), src = fs.readFileSync(process.argv[2], 'utf8');
const взять = re => { const m = src.match(re); if(!m) throw new Error('нет на странице: ' + re); return m[0]; };
const код = [/\nfunction escS\(s\)\{[^\n]*\}\n/, /\nconst ICO_CHEV *= *'[^\n]*';\n/, /\nconst CK_ST = \{[\s\S]*?\n\};\n/,
  /\nfunction chkRow\(r, i\)\{[\s\S]*?\n\}\n/, /\nfunction chkRowAct\(r\)\{[\s\S]*?\n\}\n/, /\nfunction cklKey\(r\)\{[^\n]*\}\n/].map(взять).join('\n');
const рисуй = new Function('R', 'let CKL = {};' + код + '; return R.map(r => chkRow(r, 0));');
console.log(JSON.stringify(рисуй(JSON.parse(process.argv[3]))));
"""


def на_экране(*строки):
    """Что увидят: (класс строки, крестик или галочка, цвет квадрата из стилей)."""
    src = open(PAGE, encoding="utf-8").read()
    p = subprocess.run(["node", "-e", УЗЕЛ.replace("process.argv[2]", "process.argv[1]").replace("process.argv[3]", "process.argv[2]"),
                        PAGE, json.dumps(строки)], capture_output=True, text=True, timeout=60)
    if p.returncode:
        return [("страница не нарисовала", p.stderr[-200:])] * len(строки)
    out = []
    for h in json.loads(p.stdout):
        кл = re.search(r'class="ck-r (\w+)', h).group(1)
        цвет = re.search(r"\.ck-r\.%s \.ck-dot[^{]*\{color:var\(--(\w+)\)" % кл, src)
        out.append((кл, "крестик" if "M6 6l12 12" in h else "галочка", {"dn": "красный", "up": "зелёный"}.get(цвет and цвет.group(1))))
    return out


async def main():
    print("── все районы на смене, никто не закрылся: часы идут с пяти утра ─")
    await начисто(); await открыть(*OFFICE_IDS)
    v = await вид(УТРО, "04:59")
    eq("4:59 — ещё спрашиваем «открыты ли», всё зелёное", v["строка"], ("все 5 районов на смене", "done"))
    рано = {h: await вид(УТРО, h) for h in ("05:00", "05:30", "05:50", "05:59")}
    eq("с 5:00 до 5:59 — «закрыто 0 из 5», не горит", {v["строка"] for v in рано.values()}, {("закрыто 0 из 5", "soon")})
    eq("строка всё это время говорит о сутках смены", {v["сутки"] for v in рано.values()}, {СМЕНА})
    поздно = {h: await вид(УТРО, h) for h in ("06:00", "06:01", "07:30", "09:59")}
    eq("с 6:00 — красная, пока закрылись не все", {v["строка"] for v in поздно.values()}, {("закрыто 0 из 5", "late")})
    eq("срок строки прежний — 6:00, опоздание считается от него",
       [рано["05:50"]["срок"], поздно["06:00"]["срок"], поздно["07:30"]["срок"]], [("06:00", 0), ("06:00", 0), ("06:00", 90)])
    eq("значок CHECK: до шести строка смены его не зажигает, с шести — зажигает",
       [рано["05:59"]["горит"] - рано["05:59"]["прочие горят"], поздно["06:00"]["горит"] - поздно["06:00"]["прочие горят"]], [0, 1])
    eq("остальные строки от этого не изменились: горит столько же", рано["05:59"]["прочие горят"], поздно["06:00"]["прочие горят"])
    eq("плитка «Районов» о закрытии говорит с тех же 5:00 и тем же числом",
       [(await вид(УТРО, h))["плитка"] for h in ("04:59", "05:00", "05:59", "06:00")],
       [("opening", 5, 5), ("closing", 0, 5), ("closing", 0, 5), ("closing", 0, 5)])

    print("── что видно на экране ──────────────────────────────────────────")
    eq("5:50 — зелёный крестик, 6:00 — красный крестик", на_экране(рано["05:50"]["r"], поздно["06:00"]["r"]),
       [("soon", "крестик", "зелёный"), ("late", "крестик", "красный")])

    print("── районы закрываются ───────────────────────────────────────────")
    await закрыть(B1, B2)
    await закрыть(B3, водители=False)
    ждём = f"закрыто 2 из 5 · не закрыли: {ВОД[B3]} {КОД[B3]}"
    eq("5:55, закрылись двое, у третьего держит водитель — подпись говорит, но не горит", (await вид(УТРО, "05:55"))["строка"], (ждём, "soon"))
    v = await вид(УТРО, "06:00")
    eq("6:00, то же самое — горит", (v["строка"], v["n"]), ((ждём, "late"), 3))
    await закрыть(B3, B4, B5)
    v = {h: await вид(УТРО, h) for h in ("05:57", "06:00", "06:30")}
    eq("закрылись все — зелёная с галочкой и до шести, и после", {x["строка"] for x in v.values()}, {("все 5 районов закрылись", "done")})
    eq("и на экране галочка", на_экране(v["05:57"]["r"]), [("done", "галочка", "зелёный")])

    print("── открытие смены — как было ────────────────────────────────────")
    await начисто(); await открыть(B1, B2, B3, B4)
    eq("открылись четверо: до 11:30 рано, с 11:30 пора, с 12:30 опаздывает",
       [(await вид(СМЕНА, h))["строка"] for h in ("11:29", "11:30", "12:29", "12:30", "23:00")],
       [("открыто 4 из 5", s) for s in ("soon", "now", "now", "late", "late")])
    eq("не открывшийся район горит всю ночь до пяти", (await вид(УТРО, "04:59"))["строка"], ("открыто 4 из 5", "late"))
    eq("в 5:00 вопрос меняется на закрытие — и до шести не горит", (await вид(УТРО, "05:00"))["строка"], ("закрыто 0 из 5", "soon"))
    eq("с 10:00 — новые сутки, снова об открытии", (await вид(УТРО, "10:00"))["сутки"], УТРО)

    print(f"\nИТОГ: {'все прошли' if not FAIL else 'НЕ прошли: ' + '; '.join(FAIL)}")


asyncio.run(main())
sys.exit(1 if FAIL else 0)
