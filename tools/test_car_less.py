"""Пробег меньше прошлого показания — переспрос, а не отказ (владелец, 27 дек 2026: «он пытается
принять эту машину, у него кто-то предыдущий, кто на ней ездил, указал 99 тысяч пробега / поэтому
сейчас, когда он указывает 54 тысячи, его программа не пропускает / с этим тоже надо что-то делать»).

  А. Сервер, настоящие ручки на базе в памяти, числа владельца: прежний водитель вписал 99 000,
     новый — 54 000. Без подтверждения — 400 less с прошлым числом, и в журнал ничего не легло; с
     подтверждением — машина принята, смена открывается, следующее показание сверяется уже с 54 000;
     владельцу уходит снимок с прошлым числом и разницей. То же у ремонта — у водителя и у старшего.
     Подтверждение не открывает остального: без снимка, нулём и числом больше предела — отказ.
  Б. Страница водителя: первое нажатие — вопрос и «Всё верно, принять», второе с тем же числом уходит
     с confirm; поправил число — кнопка и строка прошлого пробега вернулись, новое число уходит без
     confirm и проверяется заново (опечатка в другую сторону не проскочит); новый снимок — с начала.
     Одно нажатие — один запрос, поле и снимок после вопроса на месте. То же для «намного больше» и
     короткого первого показания, и в сдаче в ремонт.
  В. Окно ремонта в STAR — то же правило.
  Г. Порчи: каждое испорченное правило пункты обязаны поймать, дойдя до конца сценария.

    python3 tools/test_car_less.py [--без-порч]
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                           # noqa: E402,F401
from aiohttp.test_utils import make_mocked_request                # noqa: E402
from mongomock_motor import AsyncMongoMockClient                  # noqa: E402
import db, config_staff as staff, car_intake as ci                # noqa: E402
import driver_routes as dr                                        # noqa: E402
import owner_routes as orr, owner_auth                            # noqa: E402
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
_sync = staff.sync

FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(name, got, want):
    ВСЕГО[0] += 1
    ok = got == want
    if not ТИХО[0]:
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


# ── А. Сервер ───────────────────────────────────────────────────────────────
КАДР = base64.b64encode(b"\xff\xd8" + b"o" * 3000).decode()
ДЕНЬ = "2026-12-27"
БЫЛ, СТАЛ = "Прежний", "Новый"
_я = {"me": None}


async def зови(h, method="GET", body=None, auth="tma 1", path="/x"):
    r = make_mocked_request(method, path, headers={"Authorization": auth})
    if body is not None:
        async def js(): return body
        r.json = js
    await asyncio.sleep(0.003)                       # база в памяти хранит время до миллисекунды
    resp = await h(r)
    return resp.status, (json.loads(resp.text) if resp.content_type == "application/json" else {})


async def сервер():
    db._db = AsyncMongoMockClient()["car_less"]
    ci.FROM_DAY, ci.MONTHLY_FROM, ci.today = "2026-09-29", "2026-10-01", lambda: ДЕНЬ
    dr._valid_init_data = lambda init, token: {"id": 1}
    dr._biz_day = lambda *a, **k: ДЕНЬ
    dr._geo_for = lambda me: asyncio.sleep(0, {"ok": True, "left_min": 60})
    dr.staff.sync = lambda *a, **k: asyncio.sleep(0)
    dr.staff.driver_by_tg = lambda uid: _я["me"]
    письма = []

    async def _письмо(key, cap, img, *a, **k): письма.append([key, cap, len(img or b"") > 2000])
    orr.notify_owners_photo = _письмо
    await db._db.fin_people.insert_many([
        {"_id": БЫЛ, "work": [{"from": "2026-10-01", "to": ""}]},
        {"_id": СТАЛ, "work": [{"from": "2026-10-04", "to": "2026-12-05"}, {"from": ДЕНЬ, "to": ""}]}])
    for n in (БЫЛ, СТАЛ):
        await db.driver_add(n, "silicon", 1)
    await _sync(force=True); await staff.sync_away(ДЕНЬ)
    мазда = await db.car_add("Mazda", "серый", "10203")
    await db.car_set_driver(мазда, БЫЛ)
    Ф = {"код": {}, "тело": {}}

    async def жми(имя, h, body, кто=СТАЛ):
        _я["me"] = {"name": кто, "district": "silicon", "district_code": "B3"}
        Ф["код"][имя], Ф["тело"][имя] = await зови(h, "POST", body)

    await жми("прежний", dr.handle_car_intake_post, {"km": 99000, "photo": КАДР}, БЫЛ)
    await db.car_set_driver(мазда, СТАЛ)
    await db.save_driver_day(ДЕНЬ, СТАЛ, {"working": True})
    письма.clear()
    _я["me"] = {"name": СТАЛ, "district": "silicon", "district_code": "B3"}
    _, Ф["до"] = await зови(dr.handle_car_intake)
    await жми("меньше", dr.handle_car_intake_post, {"km": 54000, "photo": КАДР})
    Ф["после отказа"] = [r["km"] for r in await db.car_intakes_list(50)]
    await жми("смена до", dr.handle_shift_open, {})
    for имя, body in (("ноль", {"km": 0, "photo": КАДР, "confirm": 1}), ("за пределом", {"km": 3_000_000, "photo": КАДР, "confirm": 1}),
                      ("без снимка", {"km": 54000, "confirm": 1})):
        await жми(имя, dr.handle_car_intake_post, body)
    Ф["писем до"] = len(письма)
    await жми("подтвердил", dr.handle_car_intake_post, {"km": 54000, "photo": КАДР, "confirm": 1})
    Ф["письма"] = [list(x) for x in письма]
    r = await db.car_reading_mine(СТАЛ, мазда) or {}
    Ф["запись"] = [r.get("km"), r.get("prev_km"), r.get("prev_driver"), r.get("why"), bool(r.get("photo"))]
    await жми("смена после", dr.handle_shift_open, {})
    Ф["последнее"] = int((await db.car_intake_last(мазда) or {}).get("km") or 0)
    # ремонт у водителя: 54 000 → 53 990 — опять «меньше», 54 120 — без вопросов
    await жми("ремонт меньше", dr.handle_car_repair, {"km": 53990, "photo": КАДР})
    await жми("ремонт подтвердил", dr.handle_car_repair, {"km": 53990, "photo": КАДР, "confirm": 1})
    await жми("из ремонта", dr.handle_car_repair, {"km": 54120, "photo": КАДР, "back": True})
    # старший
    await жми("старший меньше", orr.handle_cars_repair, {"car_id": мазда, "km": 54100, "as": "Старший"})
    await жми("старший подтвердил", orr.handle_cars_repair, {"car_id": мазда, "km": 54100, "as": "Старший", "confirm": 1})
    _, ж = await зови(orr.handle_car_intakes, path="/x?month=2026-12")
    Ф["журнал"] = [(x["driver"], x["km"], x.get("diff")) for x in next(c for c in ж["cars"] if c["id"] == мазда)["rows"]]
    return Ф


def сверка_сервера(Ф):
    к, т = Ф["код"], Ф["тело"]
    ответ = lambda имя: (к[имя], т[имя].get("error"), т[имя].get("last_km"))          # noqa: E731
    eq("прежний водитель вписал 99 000", (к["прежний"], т["прежний"].get("km")), (200, 99000))
    eq("новому нужна приёмка этой машины, прошлое число видно", (Ф["до"]["need"], Ф["до"]["car"]["plate"], Ф["до"]["last_km"]), (True, "10203", 99000))
    eq("54 000 без подтверждения — вопрос с прошлым числом", ответ("меньше"), (400, "less", 99000))
    eq("и в журнал ничего не легло", Ф["после отказа"], [99000])
    eq("смена пока закрыта машиной", ответ("смена до")[:2], (409, "need_car"))
    eq("подтверждение не заменяет числа и снимка", [ответ(x)[:2] for x in ("ноль", "за пределом", "без снимка")],
       [(400, "bad_km"), (400, "bad_km"), (400, "no_photo")])
    eq("до принятого показания владельцу ничего не уходит", Ф["писем до"], 0)
    eq("подтвердил — машина принята", (к["подтвердил"], т["подтвердил"].get("km")), (200, 54000))
    eq("в журнале — число, прошлое, чьё оно, причина и снимок", Ф["запись"], [54000, 99000, БЫЛ, "new", True])
    eq("смена открывается", к["смена после"], 200)
    eq("дальше сверяем с 54 000", Ф["последнее"], 54000)
    п = Ф["письма"]
    eq("владельцу — одно сообщение со снимком", [(x[0], x[2]) for x in п], [("driver.car_intake", True)])
    eq("в нём новое число, прошлое, чьё оно и разница",
       [s in (п[0][1] if п else "") for s in ("<b>54 000</b> км", "Было 99 000 км (27.12, Прежний)", "разница -45 000")], [True] * 3)
    eq("ремонт у водителя: меньше — вопрос, подтвердил — сдана, больше — без вопросов",
       [ответ("ремонт меньше"), к["ремонт подтвердил"], к["из ремонта"]], [(400, "less", 54000), 200, 200])
    eq("у старшего так же", [ответ("старший меньше"), к["старший подтвердил"]], [(400, "less", 54120), 200])
    eq("журнал в STAR: разница со знаком", Ф["журнал"],
       [("Старший", 54100, -20), (СТАЛ, 54120, 130), (СТАЛ, 53990, -10), (СТАЛ, 54000, -45000), (БЫЛ, 99000, None)])


# ── Страницы ────────────────────────────────────────────────────────────────
def кусок(src, имя, async_=None):
    """Функция верхнего уровня по имени, до закрывающей скобки с начала строки."""
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(.*?^\}\n", src, re.S | re.M)
    if not m:
        m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\([^\n]*\}\n", src, re.M)
    if not m: raise SystemExit(f"нет функции {имя}")
    return m.group(0)


УЗЕЛ = r"""
const els = {};
const el = id => els[id] || (els[id] = {id, value: '', textContent: '', disabled: false, hidden: false, src: '', dataset: {}, _c: new Set(),
  focus(){ this.focused = (this.focused || 0) + 1; },
  classList: {add: c => el(id)._c.add(c), remove: c => el(id)._c.delete(c), toggle: (c, on) => on ? el(id)._c.add(c) : el(id)._c.delete(c), contains: c => el(id)._c.has(c)}});
const document = {getElementById: el};
const setTimeout = f => 0;
const fmt = v => String(Math.round(+v || 0)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
const odmN = fmt;
const _setText = (id, t) => { el(id).textContent = t; };
const tg = {HapticFeedback: {notificationOccurred(){}, selectionChanged(){}}};
const Telegram = {WebApp: tg};
const toasts = [], sent = [];
const toast = t => toasts.push(t), _toast = toast, _meName = () => 'Старший';
let SH = {car_why: 'car'}, answers = [], CREW = 1;
const shLoad = async () => {}, load = async () => {}, profPaint = () => {}, closePinPop = () => toasts.push('окно закрыто'), repsLoad = async () => {};
const net = async (url, o) => { sent.push({url, ...o.body, photo: o.body.photo ? 'снимок' : ''}); const a = answers.shift();
  if(a && a.error){ const e = new Error(a.error); e.payload = a; throw e; } return a || {ok: true, km: o.body.km}; };
const drvApi = {drvFetch: net}, ownerApi = {ownerFetch: net};
let ODO = {photo: '', thumb: '', car: null, last: 0, confirm: ''};
/*КУСКИ*/
const экран = () => [el('odoNote').textContent, el('odoGo').textContent, el('odoNote')._c.has('err'), el('odoGo').disabled];
const печатай = v => { el('odoKm').value = v; odoEdit(); };
const отправил = () => { const s = sent.splice(0); return s.map(x => [x.url.split('/').pop(), x.km, x.confirm || 0]); };
(async () => {
  const R = {};
  const открой = (mode, last, why) => { SH.car_why = why || 'car'; ODO = {photo: '', thumb: '', car: {id: 'c1', plate: '10203'}, last, confirm: '', mode}; odoAsk('снимок', ''); };
  // 1. меньше: вопрос → то же число ещё раз
  открой('', 99000);
  R.начало = экран();
  печатай('54 000'); answers = [{error: 'less', last_km: 99000}]; await odoSend();
  R.вопрос = экран(); R.вопрос_ушло = отправил(); R.поле = [el('odoKm').value, ODO.photo, el('odoScr')._c.has('show')];
  answers = [{ok: true, km: 54000}]; await odoSend();
  R.второе = [отправил(), el('odoScr')._c.has('show'), toasts.splice(0)];
  // 2. после вопроса поправил число: опечатка в другую сторону снова спрашивается
  открой('', 99000);
  печатай('5400'); answers = [{error: 'less', last_km: 99000}]; await odoSend();
  печатай('540000'); R.поправил = экран();
  answers = [{error: 'jump', last_km: 99000}]; await odoSend();
  R.прыжок = [экран(), отправил()];
  печатай('99100'); answers = [{ok: true, km: 99100}]; await odoSend();
  R.верное = [отправил(), toasts.splice(0)];
  // 3. правка туда и обратно — число то же, но спросят заново
  открой('', 99000);
  печатай('54000'); answers = [{error: 'less', last_km: 99000}]; await odoSend();
  печатай('540'); печатай('54000'); answers = [{error: 'less', last_km: 99000}]; await odoSend();
  R.туда_обратно = отправил();
  // 3а. число сменилось без события (подсказка клавиатуры, вставка) — подтверждение всё равно только про своё
  открой('', 99000);
  печатай('54000'); answers = [{error: 'less', last_km: 99000}]; await odoSend();
  el('odoKm').value = '5400'; answers = [{error: 'less', last_km: 99000}]; await odoSend();
  R.мимо_события = отправил();
  // 4. новый снимок — с начала, хотя про это же число уже спрашивали
  открой('', 99000);
  печатай('54000'); answers = [{error: 'less', last_km: 99000}]; await odoSend(); sent.splice(0);
  odoAsk('снимок2', ''); el('odoKm').value = '54000'; answers = [{error: 'less', last_km: 99000}]; await odoSend();
  R.новый_снимок = [отправил(), экран()[1]];
  // 5. короткое первое показание: вопрос прежний
  открой('', 0, 'new'); R.без_прошлого = экран();
  печатай('320'); answers = [{error: 'small', last_km: 0}]; await odoSend(); const q5 = экран();
  answers = [{ok: true, km: 320}]; await odoSend();
  R.короткое = [q5, отправил()]; toasts.splice(0);
  // 6. ремонт: туда и обратно
  открой('repair', 54000);
  печатай('53990'); answers = [{error: 'less', last_km: 54000}]; await odoSend(); const q6 = экран();
  печатай('53991'); const p6 = экран()[1];
  answers = [{error: 'less', last_km: 54000}]; await odoSend();
  answers = [{ok: true, km: 53991}]; await odoSend();
  R.ремонт = [q6, p6, отправил(), toasts.splice(0)];
  // 7. другие отказы вопроса не заводят
  открой('', 99000);
  печатай('0'); answers = [{error: 'bad_km'}]; await odoSend(); const e7 = экран();
  await (answers = [{error: 'bad_km'}], odoSend()); R.прочее = [e7, отправил()];
  печатай(''); await odoSend(); R.пусто = [экран()[0], отправил()];
  // 8. окно ремонта у старшего
  const b = el('repGo');
  el('repKm').value = '54 100'; el('repNote').value = 'ТО'; b.dataset = {}; toasts.splice(0);
  answers = [{error: 'less', last_km: 54120}]; await repsSend('c1', false); const s8 = [el('repErr').textContent, b.disabled];
  el('repKm').value = '541000'; answers = [{error: 'jump', last_km: 54120}]; await repsSend('c1', false); const j8 = el('repErr').textContent;
  el('repKm').value = '54100'; answers = [{error: 'less', last_km: 54120}]; await repsSend('c1', false);
  answers = [{ok: true}]; await repsSend('c1', false);
  R.старший = [s8, j8, отправил(), toasts.splice(0)];
  el('repKm').value = ''; b.dataset = {}; answers = [{ok: true}]; await repsSend('c1', false);
  R.старший_без_числа = отправил();
  console.log('ГОТОВО' + JSON.stringify(R));
})().catch(e => { console.log('СБОЙ ' + (e && e.stack || e)); });
"""
ВОД = ["odoFW", "odoW", "odoAsk", "odoBack", "_odoSay", "_odoLast", "_odoSure", "odoEdit", "odoSend"]
СТАР = ["repsSend"]


def страницы(vod, star):
    куски = "".join(кусок(vod, n) for n in ВОД) + "".join(кусок(star, n) for n in СТАР)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(УЗЕЛ.replace("/*КУСКИ*/", куски))
    try:
        p = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=40)
    finally:
        os.unlink(f.name)
    s = next((x for x in p.stdout.splitlines() if x.startswith("ГОТОВО")), "")
    return (json.loads(s[6:]) if s else None), (p.stdout + p.stderr)[-900:]


ВОПРОС = "Это меньше прошлого приёма (99 000 км). Если верно — нажмите ещё раз"


def сверка_страниц(R):
    eq("под полем — прошлое число, кнопка обычная", R["начало"], ["В прошлый раз было 99 000 км", "Принять машину", False, False])
    eq("меньше — вопрос красной строкой, кнопка «Всё верно, принять», жать можно", R["вопрос"], [ВОПРОС, "Всё верно, принять", True, False])
    eq("первое нажатие ушло без подтверждения", R["вопрос_ушло"], [["car", 54000, 0]])
    eq("число, снимок и экран на месте", R["поле"], ["54 000", "снимок", True])
    eq("второе — с подтверждением, экран закрыт, итог виден", R["второе"], [[["car", 54000, 1]], False, ["Машина принята · 54 000 км"]])
    eq("поправил число — экран как до вопроса", R["поправил"], ["В прошлый раз было 99 000 км", "Принять машину", False, False])
    eq("поправленное уходит без подтверждения и спрашивается заново", R["прыжок"],
       [["Это намного больше прошлого приёма (99 000 км). Если верно — нажмите ещё раз", "Всё верно, принять", True, False],
        [["car", 5400, 0], ["car", 540000, 0]]])
    eq("верное — без вопроса", R["верное"], [[["car", 99100, 0]], ["Машина принята · 99 100 км"]])
    eq("правил и вернул то же число — спросят ещё раз", R["туда_обратно"], [["car", 54000, 0], ["car", 54000, 0]])
    eq("число сменилось мимо события — подтверждение не про него", R["мимо_события"], [["car", 54000, 0], ["car", 5400, 0]])
    eq("новый снимок — с начала", R["новый_снимок"], [[["car", 54000, 0]], "Всё верно, принять"])
    eq("прошлого нет — строка пуста", R["без_прошлого"], ["", "Принять машину", False, False])
    eq("короткое первое показание — прежний вопрос", R["короткое"],
       [["Это весь пробег? На одометре обычно пять–шесть цифр. Если верно — нажмите ещё раз", "Всё верно, отправить", True, False],
        [["car", 320, 0], ["car", 320, 1]]])
    eq("сдача в ремонт — то же правило, слова кнопки возвращаются свои", R["ремонт"],
       [["Это меньше прошлого приёма (54 000 км). Если верно — нажмите ещё раз", "Всё верно, принять", True, False], "Сдать в ремонт",
        [["repair", 53990, 0], ["repair", 53991, 0], ["repair", 53991, 1]], ["Машина сдана в ремонт · 53 991 км"]])
    eq("другие отказы второго нажатия не ждут", R["прочее"],
       [["Непохоже на пробег — проверьте число", "Принять машину", True, False], [["car", 0, 0], ["car", 0, 0]]])
    eq("пустое поле никуда не уходит", R["пусто"], ["Впишите пробег — число с одометра", []])
    eq("STAR: меньше — вопрос, другое число — свой вопрос, то же второй раз — принято", R["старший"],
       [["Меньше прошлого (54 120 км). Верно — нажмите ещё раз", False], "Намного больше прошлого (54 120 км). Верно — нажмите ещё раз",
        [["repair", "54100", 0], ["repair", "541000", 0], ["repair", "54100", 0], ["repair", "54100", 1]],
        ["окно закрыто", "Машина сдана в ремонт"]])
    eq("STAR: без числа — без подтверждения", R["старший_без_числа"], [["repair", "", 0]])


# ── Г. Порчи ────────────────────────────────────────────────────────────────
ПОРЧИ_СТРАНИЦ = [
    ("водитель", "меньше — снова тупик", "_odoSure(km, `Это меньше прошлого", "_odoSay(`Это меньше прошлого"),
    ("водитель", "подтверждение не про число", "const sure = ODO.confirm === km;", "const sure = !!ODO.confirm;"),
    ("водитель", "правка числа вопроса не снимает", "  ODO.confirm = '';\n  document.getElementById('odoGo').textContent = odoFW().go;\n  _odoLast();\n", ""),
    ("водитель", "кнопка после правки осталась «Всё верно»", "  document.getElementById('odoGo').textContent = odoFW().go;\n  _odoLast();\n", "  _odoLast();\n"),
    ("водитель", "строка прошлого числа не вернулась", "odoFW().go;\n  _odoLast();\n}", "odoFW().go;\n}"),
    ("водитель", "вопрос не запомнил числа", "  ODO.confirm = km;\n", ""),
    ("водитель", "кнопка вопроса прежняя", "  document.getElementById('odoGo').textContent = go;\n}", "}"),
    ("водитель", "вопрос не красный", "  _odoSay(t, true);\n  document", "  _odoSay(t, false);\n  document"),
    ("водитель", "новый снимок помнит прежнее подтверждение", "ODO.thumb = thumb; ODO.confirm = '';", "ODO.thumb = thumb;"),
    ("водитель", "приём уходит без подтверждения", "km: +km, photo: ODO.photo, thumb: ODO.thumb,\n      ...(sure ? {confirm: 1} : {})}});", "km: +km, photo: ODO.photo, thumb: ODO.thumb}});"),
    ("водитель", "ремонт уходит без подтверждения", "        ...(sure ? {confirm: 1} : {})}});\n      odoBack(); ODO.mode = '';", "        }});\n      odoBack(); ODO.mode = '';"),
    ("водитель", "прошлое число в вопросе потерялось", "Это меньше прошлого приёма (${fmt(p.last_km)} км)", "Это меньше прошлого приёма (${fmt(ODO.x)} км)"),
    ("старший", "у старшего меньше — тупик", "if(p.error === 'less') return sure(", "if(p.error === 'less') return void (err.textContent = "),
    ("старший", "подтверждение у старшего не про число", "km && b.dataset.sure === km", "b.dataset.sure"),
    ("старший", "у старшего вопрос не запомнил числа", "b.dataset.sure = km; err", "err"),
]
ПОРЧИ_СЕРВЕРА = [
    ("driver_routes.py", "приём: меньше не подтвердить", 'if беда in car_intake.ASK and body.get("confirm"):\n        беда = ""                 ',
     'if беда in ("jump", "small") and body.get("confirm"):\n        беда = ""                 ', "handle_car_intake_post"),
    ("driver_routes.py", "приём: меньше берут молча", 'if беда in car_intake.ASK and body.get("confirm"):\n        беда = ""                 ',
     'if беда in car_intake.ASK:\n        беда = ""                 ', "handle_car_intake_post"),
    ("driver_routes.py", "ремонт: меньше не подтвердить", 'if беда in car_intake.ASK and body.get("confirm"):\n        беда = ""\n',
     'if беда in ("jump", "small") and body.get("confirm"):\n        беда = ""\n', "handle_car_repair"),
    ("owner_routes.py", "старший: меньше не подтвердить", 'if беда in ci.ASK and body.get("confirm"):', 'if беда in ("jump", "small") and body.get("confirm"):', "handle_cars_repair"),
    ("driver_routes.py", "подтверждение пропускает любое число", 'if беда in car_intake.ASK and body.get("confirm"):\n        беда = ""                 ',
     'if body.get("confirm"):\n        беда = ""                 ', "handle_car_intake_post"),
]


def испорчена_ручка(файл, стало, было, имя):
    """Та же ручка из испорченного исходника — в настоящем модуле, на время прогона."""
    mod = dr if файл == "driver_routes.py" else orr
    src = open(os.path.join(ROOT, файл), encoding="utf-8").read()
    if src.count(было) != 1: raise SystemExit(f"порча не нашла места: {имя} — {src.count(было)}")
    src = src.replace(было, стало)
    m = re.search(r"^((?:@[^\n]+\n)*)async def " + имя + r"\(.*?(?=^(?:@|async def |def |[A-Z_]+ ?=|# ──))", src, re.S | re.M)
    ns = mod.__dict__
    прежняя = ns[имя]
    exec(compile(m.group(0), f"{имя}_mut", "exec"), ns)
    return lambda: ns.__setitem__(имя, прежняя)


def main():
    порчи = "--без-порч" not in sys.argv[1:]
    vod = open(os.path.join(ROOT, "driver", "index.html"), encoding="utf-8").read()
    star = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    print("── А. Сервер ──────────────────────────────────────────────────────────────")
    сверка_сервера(asyncio.run(сервер()))
    print("── Б, В. Страницы ─────────────────────────────────────────────────────────")
    eq("правка числа доходит до страницы (oninput у поля)", 'id="odoKm" type="text" inputmode="numeric"\n      autocomplete="off" placeholder="км" oninput="odoEdit()">' in vod, True)
    R, лог = страницы(vod, star)
    if R is None:
        print(лог); FAIL.append("сценарий страниц не дошёл до конца")
    else:
        сверка_страниц(R)
    if порчи and not FAIL:
        print("── Г. Порчи ───────────────────────────────────────────────────────────────")
        свои = FAIL[:]
        for где, имя, было, стало in ПОРЧИ_СТРАНИЦ:
            src = vod if где == "водитель" else star
            if src.count(было) != 1: свои.append(f"порча не нашла места: {имя} ({src.count(было)})"); continue
            v, s = (src.replace(было, стало), star) if где == "водитель" else (vod, src.replace(было, стало))
            FAIL.clear(); ТИХО[0] = True
            R, лог = страницы(v, s)
            дошёл = R is not None
            if дошёл: сверка_страниц(R)
            ТИХО[0] = False
            поймана = дошёл and bool(FAIL)
            if not поймана: свои.append(f"не поймана: {имя}" + ("" if дошёл else " (сценарий оборвался)"))
            print(("  ok  " if поймана else "  FAIL") + f" поймана: {имя} ({len(FAIL)})" + ("" if дошёл else "\n" + лог))
            ВСЕГО[0] += 1
        for файл, имя, было, стало, ручка in ПОРЧИ_СЕРВЕРА:
            вернуть = испорчена_ручка(файл, стало, было, ручка)
            FAIL.clear(); ТИХО[0] = True
            try:
                Ф = asyncio.run(сервер()); дошёл = True
                сверка_сервера(Ф)
            except Exception as e:                    # noqa: BLE001
                дошёл = False; print("   сценарий оборвался:", repr(e)[:200])
            finally:
                вернуть(); ТИХО[0] = False
            поймана = дошёл and bool(FAIL)
            if not поймана: свои.append(f"не поймана: {имя}")
            print(("  ok  " if поймана else "  FAIL") + f" поймана: {имя} ({len(FAIL)})")
            ВСЕГО[0] += 1
        FAIL[:] = свои
    print(f"\nпунктов {ВСЕГО[0]}. " + ("ПРОВАЛЫ: " + "; ".join(FAIL) if FAIL else "ИТОГ: все прошли"))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
