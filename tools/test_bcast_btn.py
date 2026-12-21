"""Рассылка из STAR: надпись на кнопке под сообщением — своя у русской и у
английской версии, её выбирают перед отправкой (21 дек 2026).

Владелец, 21 дек 2026: «через приложение я могу рассылку делать. А можно,
допустим, выбирать, что будет на кнопке самой написано? Вот перед самой
публикацией. Причем и для английской аудитории рассылка, и для русской, чтобы
можно было выбрать отдельно кому какая кнопка под постом будет».

Было: надпись зашита в сервере — «🔑  Открыть AMBAR» русским и «🔑  Open AMBAR»
остальным. Стало: поля ru_btn / en_btn в пробе себе и в рассылке; пустая —
прежняя; куда ведёт кнопка, не изменилось (web_app, WEBAPP_URL).

Настоящие ручки broadcast_routes (aiohttp), база в памяти. Телеграм подставной:
вместо aiohttp у модуля рассылки стоит сборщик запросов, так что настоящие _tg и
_tg_photo_file исполняются, а в сеть тест не ходит. Страница — настоящие функции
рассылки из owner/index.html в node на малом DOM (tools/mini_dom.js), её запросы
идут в тот же тестовый сервер.

  А. Проба себе: надпись по языку пробы; пустая, из пробелов, из невидимых
     знаков, не строкой — прежняя; перевод строки — пробел, пробелы внутри целы;
     ровно 64 знака проходят, 65 — отказ, и ничего не ушло; с картинкой и с
     пропавшей картинкой надпись та же.
  Б. Рассылка: надпись по языку получателя, как решает _bucket (список «всегда
     по-русски» сильнее языка телеграма); русскому без русского текста —
     английский текст и русская надпись; с картинкой — и первому (файлом), и
     остальным (по file_id); пустые — прежние; длинная — отказ, рассылки нет.
  В. Запись рассылки: надписи, с которыми она ушла, — в базе, в «недавних» и в
     состоянии (и после перезапуска сервера).
  Г. Страница: в полях по умолчанию то же, что сервер ставит на пустую; набранное
     уходит с пробой и с рассылкой; очищенное поле — прежняя; отказ «слишком
     длинная» — словами; строки «Кнопка … добавляется автоматически» нет.
  Д. Чуткость: нарочно испорченные правила сервера и страницы; поймана — только
     провалом пункта, обрыв теста поимкой не считается.

    python3 tools/test_bcast_btn.py            (--без-порч — только сценарий)
"""
import asyncio, inspect, json as _json, os, re, sys, tempfile, types
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN",
           "DRIVER_BOT_TOKEN", "AMBAR_MANAGER_IDS"):
    os.environ[_k] = ""                              # пусто, но задано: .env такое не перекроет
os.environ["AMBAR_OWNER_IDS"] = "1"
os.environ["BROADCAST_RU_IDS"] = "206,207"           # кому всегда по-русски, чем бы ни был подписан телеграм
os.environ["WEBAPP_URL"] = "https://stand.example/app/"
import logging; logging.disable(logging.CRITICAL)
import aiohttp                                                        # noqa: E402
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import TestClient, TestServer                 # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, owner_auth                                                 # noqa: E402
import broadcast_routes as B                                          # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
API_JS = os.path.join(ROOT, "owner", "api.js")
MINI_DOM = os.path.join(ROOT, "tools", "mini_dom.js")
FAIL, ВСЕГО, ТИХО = [], [0], [False]

RU0, EN0 = "🔑  Открыть AMBAR", "🔑  Open AMBAR"       # с этими надписями рассылка уходила до правки
URL = "https://stand.example/app/"
РУС, АНГЛ = [201, 202, 206, 207], [203, 204, 205]      # кому русская версия и кому английская — по _bucket
ТЕКСТ_RU, ТЕКСТ_EN = "Новогодний турнир уже идёт", "The New Year tournament is on"


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"), flush=True)
    if not ок:
        FAIL.append(имя)


def шапка(t):
    if not ТИХО[0]:
        print(t, flush=True)


class Ответ(dict):
    """Ответ ручки. Нет поля — пустой ответ, а не обрыв: сломанное правило обязано провалить пункт, а не
    уронить тест посередине."""
    def __missing__(self, k): return Ответ()


# ── окружение: вход, подставной телеграм, быстрый ход рассылки ───────────────
owner_auth.install_validator(lambda s: {"id": int(s)} if s.isdigit() else None)
owner_auth.install_alerter(None)
TG = []                                              # что получил бы телеграм, по порядку


class _ОтветТелеграма:
    def __init__(self, тело): self._тело = тело
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    async def json(self): return self._тело


class ПодставнойТелеграм:
    """Вместо aiohttp.ClientSession у рассылки: запрос — в список, в сеть — ничего."""
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False

    def post(self, url, json=None, data=None):
        метод = url.rsplit("/", 1)[-1]
        поля = dict(json or {})
        if data is not None:                         # снимок файлом: поля формы
            for опции, _заголовки, значение in getattr(data, "_fields", []):
                имя = опции.get("name")
                поля[имя] = "<файл>" if имя == "photo" else значение
        TG.append({"m": метод, "куда": url.split("/bot", 1)[0], "формой": data is not None, **поля})
        итог = {"message_id": len(TG)}
        if метод == "sendPhoto":
            итог["photo"] = [{"file_id": "мелкая"}, {"file_id": "снимок"}]
        return _ОтветТелеграма({"ok": True, "result": итог})


async def _без_паузы(_сек):
    await asyncio.sleep(0)


B.aiohttp = types.SimpleNamespace(ClientSession=ПодставнойТелеграм, FormData=aiohttp.FormData)
# Рассылка держит ~20 сообщений в секунду; тесту этот ход ни к чему — правила те же.
B.asyncio = types.SimpleNamespace(sleep=_без_паузы, ensure_future=asyncio.ensure_future)
B.BOT_TOKEN = "TEST"
КАРТИНКИ = Path(tempfile.mkdtemp(prefix="bcast_btn_"))
(КАРТИНКИ / "uploads" / "broadcast").mkdir(parents=True)
(КАРТИНКИ / "uploads" / "broadcast" / "ru.jpg").write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 64)
B.STATIC_DIR = КАРТИНКИ                              # картинки рассылки — не в рабочее дерево
ЕСТЬ, НЕТ = "/uploads/broadcast/ru.jpg", "/uploads/broadcast/net.jpg"


def кн(z):
    """Кнопки под сообщением: [[[надпись, вид, адрес]]] — и из запроса JSON, и из формы со снимком."""
    rm = z.get("reply_markup")
    if isinstance(rm, str):
        try: rm = _json.loads(rm)
        except ValueError: return "не JSON"
    ряды = rm.get("inline_keyboard") if isinstance(rm, dict) else None
    if not isinstance(ряды, list):
        return None
    out = []
    for ряд in ряды:
        out.append([])
        for b in ряд if isinstance(ряд, list) else []:
            if not isinstance(b, dict): out[-1].append(["не кнопка"]); continue
            вид = sorted(k for k in b if k != "text")
            out[-1].append([b.get("text")] + [x for k in вид for x in (k, b[k].get("url") if isinstance(b[k], dict) else b[k])])
    return out


def КН(надпись):
    """Одна кнопка с этой надписью, и она открывает приложение."""
    return [[[надпись, "web_app", URL]]]


def по_надписям(tg):
    """{надпись: кому ушло} — только у сообщений с одной кнопкой, открывающей приложение."""
    out = {}
    for z in tg:
        k = кн(z)
        ключ = k[0][0][0] if k and k == КН(k[0][0][0] if k[0] and k[0][0] else None) else f"не та кнопка: {k!r}"
        out.setdefault(ключ, []).append(z.get("chat_id"))
    return {k: sorted(v, key=str) for k, v in out.items()}


def тексты(tg):
    return {z.get("chat_id"): z.get("text") if "text" in z else z.get("caption") for z in tg}


async def посеять():
    """Клиенты выдуманы: язык телеграма у каждого свой, двое — в списке «всегда по-русски»."""
    люди = [(201, "ru"), (202, "ru-RU"), (203, "en"), (204, ""), (205, "de"),
            (206, "en"), (207, "")]                  # 206 и 207 — из BROADCAST_RU_IDS
    for i, (tid, язык) in enumerate(люди):
        await db._db.users.insert_one({"telegram_id": tid, "first_name": f"Стенд-клиент {tid}",
                                       "language_code": язык, "first_seen": f"2026-12-{20 - i:02d}T10:00:00"})
    await db._db.users.insert_one({"telegram_id": 208, "first_name": "Стенд-бан", "language_code": "ru",
                                   "is_banned": True, "first_seen": "2026-12-01T10:00:00"})


# ── страница: настоящие функции в node ───────────────────────────────────────
def _fn(src, head):
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def куски(src):
    """Что страница исполняет: лист рассылки (разметка) и его функции."""
    лист = re.search(r'^<div class="cmd-overlay" id="bcastOverlay">.*?\n</div>\n', src, re.S | re.M)
    нужны = [
        ("лист рассылки", лист.group(0) if лист else None),
        ("_bcast", _line(src, "const _bcast = {")), ("_bhaptic", _line(src, "function _bhaptic(k){")),
        ("bcastAlert", _line(src, "function bcastAlert(msg){")),
        ("bcastLoadAudience", _fn(src, "async function bcastLoadAudience(){")),
        ("bcastReachFor", _fn(src, "function bcastReachFor(t){")),
        ("bcastRenderReach", _fn(src, "function bcastRenderReach(){")),
        ("bcastBtnLabels", _fn(src, "function bcastBtnLabels(){")),
        ("bcastTest", _fn(src, "async function bcastTest(){")),
        ("bcastFootDefault", _fn(src, "function bcastFootDefault(){")),
        ("bcastAskSend", _fn(src, "function bcastAskSend(){")),
        ("bcastSend", _fn(src, "async function bcastSend(){")),
    ]
    нет = [k for k, v in нужны if not v]
    return (нужны[0][1] or ""), "".join(v for _, v in нужны[1:] if v), нет


УЗЕЛ = r"""
const fs = require('fs'), vm = require('vm');
const F = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const {makeDocument} = require(F.dom);
const sleep = ms => new Promise(r => setTimeout(r, ms));
async function until(fn, ms){ const t0 = Date.now(); while(!(await fn())){ if(Date.now() - t0 > (ms || 2500)) return false; await sleep(5); } return true; }
const ALERTS = [], REQ = [], out = {};
const document = makeDocument();
global.document = document;
// Ссылки на знаки (&#x1F511;) браузер раскрывает сам; малый DOM — нет.
document.body.innerHTML = F.лист.replace(/&#x([0-9a-fA-F]+);/g, (m, h) => String.fromCodePoint(parseInt(h, 16)));
const realFetch = global.fetch;
global.fetch = async (url, o) => {
  const u = new URL(url);
  if(o && o.method === 'POST') REQ.push([u.pathname, o.body ? JSON.parse(o.body) : null]);
  return realFetch(url, o);
};
global.window = {location: {search: '', origin: F.base}, Telegram: {WebApp: {initData: '1', showAlert: m => { ALERTS.push(m); },
  HapticFeedback: {impactOccurred(){}, selectionChanged(){}}}}};
global.Telegram = window.Telegram;
global.localStorage = {getItem: () => null};
global.pluralize = (n, a, b, c) => c;
global.bcastShowProgress = () => {};           // ход рассылки рисует своя часть страницы — здесь не о ней
global.bcastPoll = () => {};
const el = id => document.getElementById(id);
const поле = id => { const e = el(id); return e ? [e.value, e.getAttribute('placeholder'), e.getAttribute('maxlength'), e.tagName] : null; };
const положить = (id, v) => { const e = el(id); if(e) e.value = v; };
const взять = async путь => (await realFetch(F.base + путь)).json();
(async () => {
  vm.runInThisContext(fs.readFileSync(F.api, 'utf8'));
  global.ownerApi = window.ownerApi;
  vm.runInThisContext(F.код);
  out.поля = {ru: поле('bcastRuBtnIn'), en: поле('bcastEnBtnIn')};
  const прим = document.querySelector('.bcast-note');
  out.примечание = прим ? прим.textContent : null;
  положить('bcastRuText', F.ru); положить('bcastEnText', F.en);
  await взять('/_tg');

  async function проба(){
    const n = ALERTS.length, b = el('bcastTestBtn');
    REQ.length = 0;
    if(b) b.click();
    await until(() => ALERTS.length > n);
    return {слово: ALERTS[n] || null, tg: (await взять('/_tg')).tg, запросы: REQ.splice(0)};
  }
  async function отправить(){
    const n = ALERTS.length, было = _bcast.jobId;
    REQ.length = 0;
    bcastFootDefault();                          // как при открытии листа: подвал с «Тест себе | Отправить всем»
    const b = el('bcastSendBtn'); if(b) b.click();
    const да = document.querySelector('#bcastFoot .bcast-btn.danger');
    const подтверждение = да ? да.textContent : null;
    if(да) да.click();
    await until(() => ALERTS.length > n || _bcast.jobId !== было);
    const job = _bcast.jobId !== было ? _bcast.jobId : null;
    if(job) await until(async () => ['done', 'error'].includes((await ownerApi.ownerFetch('/api/owner/broadcast/status', {params: {job_id: job}})).state));
    return {подтверждение, слово: ALERTS[n] || null, job, tg: (await взять('/_tg')).tg, запросы: REQ.splice(0),
            записи: (await взять('/_rec')).rec};
  }

  out.умолч = await проба();
  положить('bcastRuBtnIn', F.свояRu); положить('bcastEnBtnIn', F.свояEn);
  out.свои = await проба();
  положить('bcastRuBtnIn', '');
  out.пусто = await проба();
  await bcastLoadAudience();
  положить('bcastRuBtnIn', F.свояRu);
  out.рассылка = await отправить();
  положить('bcastRuBtnIn', F.длинная);
  out.длинная = await отправить();
})().catch(e => { out.ERR = String(e && e.stack || e); }).finally(() => { console.log(JSON.stringify(out)); });
"""


async def страница(src, base):
    """Страница в node на настоящем сервере. Сервер должен жить, пока идёт node: запуск — асинхронный."""
    лист, код, нет = куски(src)
    if нет:
        return {"нет": нет}
    with tempfile.TemporaryDirectory() as d:
        f, js = os.path.join(d, "f.json"), os.path.join(d, "run.js")
        open(f, "w", encoding="utf-8").write(_json.dumps({
            "base": base, "api": API_JS, "dom": MINI_DOM, "лист": лист, "код": код, "ru": ТЕКСТ_RU, "en": ТЕКСТ_EN,
            "свояRu": "Участвовать в турнире", "свояEn": "Join the tournament", "длинная": "Д" * 65}))
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        p = await asyncio.create_subprocess_exec("node", js, f, stdout=asyncio.subprocess.PIPE,
                                                 stderr=asyncio.subprocess.PIPE)
        o, e = await p.communicate()
    try:
        return _json.loads(o.decode(), object_hook=Ответ)
    except ValueError:
        return {"ERR": "node: " + (e.decode()[-600:] or o.decode()[-600:])}


# ── сценарий ──────────────────────────────────────────────────────────────────
async def сценарий(src):
    db._db = AsyncMongoMockClient()["ambar_bcast_btn"]
    await посеять()
    B._JOBS.clear()
    del TG[:]
    app = web.Application()
    B.setup(app)

    async def h_tg(request):                                   # для страницы в node: что ушло — и забыть
        ушло = list(TG); del TG[:]
        return web.json_response({"tg": ушло})

    async def h_rec(request):
        return web.json_response({"rec": await db._db.broadcasts.find({}, {"_id": 0}).sort("created_at", -1).to_list(50)})

    app.router.add_get("/_tg", h_tg)
    app.router.add_get("/_rec", h_rec)
    async with TestClient(TestServer(app)) as cl:
        async def зов(путь, тело=None, метод="POST", params=None):
            r = await cl.request(метод, "/api/owner/broadcast" + путь, json=тело, params=params,
                                 headers={"Authorization": "tma 1"})
            try:
                j = _json.loads(await r.text(), object_hook=Ответ)
            except ValueError:
                j = Ответ()
            return r.status, j if isinstance(j, dict) else Ответ()

        async def проба(**поля):
            """Проба себе. → (код, ответ, что ушло)"""
            del TG[:]
            тело = {"bucket": "ru", "ru_text": ТЕКСТ_RU, "en_text": ТЕКСТ_EN, **поля}
            st, j = await зов("/test", тело)
            return st, j, list(TG)

        async def надпись(**поля):
            """Надпись, с которой ушла проба, — или что вышло вместо неё."""
            st, j, tg = await проба(**поля)
            k = кн(tg[0]) if len(tg) == 1 else None
            return k[0][0][0] if st == 200 and k and k == КН(k[0][0][0] if k[0] and k[0][0] else None) else (st, j.get("error"), k)

        async def ждать(job_id):
            if not job_id:
                return Ответ()
            for _ in range(600):
                st, j = await зов("/status", метод="GET", params={"job_id": job_id})
                if j.get("state") in ("done", "error"):
                    return j
                await asyncio.sleep(0.005)
            return Ответ()

        async def рассылка(**поля):
            """Запустить и дождаться конца. → (код, ответ, что ушло, состояние)"""
            del TG[:]
            тело = {"target": "all", "ru_text": ТЕКСТ_RU, "en_text": ТЕКСТ_EN, **поля}
            st, j = await зов("/send", тело)
            итог = await ждать(j.get("job_id")) if st == 200 else Ответ()
            return st, j, list(TG), итог

        шапка("── А. Проба себе ────────────────────────────────────────────────")
        st, j, tg = await проба(ru_btn="В турнир", en_btn="Join")
        eq("А1 русская проба — с русской надписью: одно сообщение себе, текст русский, кнопка открывает приложение",
           (st, j["ok"], [(z["m"], z["куда"], z.get("chat_id"), z.get("text"), кн(z)) for z in tg]),
           (200, True, [("sendMessage", "https://api.telegram.org", 1, ТЕКСТ_RU, КН("В турнир"))]))
        st, j, tg = await проба(bucket="en", ru_btn="В турнир", en_btn="Join")
        eq("А2 английская проба — с английской надписью",
           (st, [(z.get("text"), кн(z)) for z in tg]), (200, [(ТЕКСТ_EN, КН("Join"))]))
        eq("А3 русская надпись пустая — прежняя «🔑  Открыть AMBAR», английская при этом своя",
           [await надпись(ru_btn="", en_btn="Join"), await надпись(bucket="en", ru_btn="", en_btn="Join")], [RU0, "Join"])
        eq("А4 надписей в запросе нет (страница, открытая до выкладки) — обе прежние",
           [await надпись(), await надпись(bucket="en")], [RU0, EN0])
        eq("А5 из пробелов, из невидимых знаков, из переводов строк, не строкой — прежняя",
           [await надпись(ru_btn=v) for v in ("   ", "\u200b\u200d\ufeff", "\n\t", None, 5, ["x"], {"a": 1})], [RU0] * 7)
        eq("А6 края обрезаны, перевод строки и табуляция — пробел, пробелы внутри целы (в прежней их два подряд)",
           [await надпись(ru_btn=v) for v in ("  Купить  ", "Строка\nдве\tтри", RU0, "Два  пробела", "🍾")],
           ["Купить", "Строка две три", RU0, "Два  пробела", "🍾"])
        eq("А7 ровно 64 знака — уходит целиком: и кириллицей, и значками",
           [await надпись(ru_btn="Я" * 64), await надпись(bucket="en", en_btn="🍾" * 64)], ["Я" * 64, "🍾" * 64])
        st, j, tg = await проба(ru_btn="Я" * 65)
        st2, j2, tg2 = await проба(bucket="en", en_btn="x" * 65)
        eq("А8 65 знаков — отказ с пределом, и ничего не ушло",
           [(st, j["error"], j["max"], tg), (st2, j2["error"], j2["max"], tg2)], [(400, "btn_too_long", 64, [])] * 2)
        st, j, tg = await проба(ru_btn="В турнир", ru_image=ЕСТЬ)
        eq("А9 с картинкой — снимок файлом, подпись и та же надпись",
           (st, [(z["m"], z["формой"], z.get("photo"), z.get("caption"), кн(z)) for z in tg]),
           (200, [("sendPhoto", True, "<файл>", ТЕКСТ_RU, КН("В турнир"))]))
        st, j, tg = await проба(ru_btn="В турнир", ru_image=НЕТ)
        eq("А10 картинка пропала с диска — уходит текст, надпись та же",
           (st, [(z["m"], z.get("text"), кн(z)) for z in tg]), (200, [("sendMessage", ТЕКСТ_RU, КН("В турнир"))]))

        шапка("── Б. Рассылка ──────────────────────────────────────────────────")
        st, j, tg, итог = await рассылка(ru_btn="В турнир", en_btn="Join")
        job1 = j.get("job_id")
        eq("Б1 каждому — надпись его языка: русским (и тем, кому всегда по-русски) русская, остальным английская; в бане — ничего",
           (st, итог["state"], итог["sent"], итог["by_ru"], итог["by_en"], по_надписям(tg)),
           (200, "done", 7, 4, 3, {"В турнир": РУС, "Join": АНГЛ}))
        eq("Б2 текст у каждого — тоже его языка",
           тексты(tg), {**{t: ТЕКСТ_RU for t in РУС}, **{t: ТЕКСТ_EN for t in АНГЛ}})
        st, j, tg, итог = await рассылка(target="nolang", ru_text="", ru_btn="В турнир", en_btn="Join")
        eq("Б3 русскому без русского текста — английский текст и русская надпись",
           (st, итог["state"], по_надписям(tg), тексты(tg)),
           (200, "done", {"В турнир": [207], "Join": [204]}, {204: ТЕКСТ_EN, 207: ТЕКСТ_EN}))
        st, j, tg, итог = await рассылка()
        job4 = j.get("job_id")
        eq("Б4 надписей нет — обе прежние, каждому своя",
           (st, итог["state"], по_надписям(tg)), (200, "done", {RU0: РУС, EN0: АНГЛ}))
        st, j, tg, итог = await рассылка(ru_btn="В турнир", en_btn="  ")
        eq("Б5 выбрана только русская — английская прежняя",
           (st, итог["state"], по_надписям(tg)), (200, "done", {"В турнир": РУС, EN0: АНГЛ}))
        st, j, tg, итог = await рассылка(target="ru", ru_image=ЕСТЬ, ru_btn="В турнир", en_btn="Join")
        eq("Б6 с картинкой: первому снимок файлом, остальным по file_id — надпись у всех четверых",
           (st, итог["state"], [(z["m"], z["формой"], z.get("photo"), кн(z)) for z in tg]),
           (200, "done", [("sendPhoto", True, "<файл>", КН("В турнир"))]
            + [("sendPhoto", False, "снимок", КН("В турнир"))] * 3))
        записей = await db._db.broadcasts.count_documents({})
        задач = len(B._JOBS)
        st, j, tg, итог = await рассылка(ru_btn="В турнир", en_btn="x" * 65)
        eq("Б7 длинная надпись — отказ: рассылка не начата, записи нет, ничего не ушло",
           (st, j["error"], j["max"], tg, len(B._JOBS) - задач, await db._db.broadcasts.count_documents({}) - записей),
           (400, "btn_too_long", 64, [], 0, 0))
        st, j, tg, итог = await рассылка(ru_btn="Я" * 64, en_btn="Join")
        eq("Б8 ровно 64 знака — рассылка идёт, надпись целиком",
           (st, итог["state"], по_надписям(tg)), (200, "done", {"Я" * 64: РУС, "Join": АНГЛ}))

        шапка("── В. Запись рассылки ───────────────────────────────────────────")
        async def запись(job_id):
            d = await db._db.broadcasts.find_one({"job_id": job_id or "—"}, {"_id": 0}) or {}
            return d.get("state"), d.get("ru_btn"), d.get("en_btn")
        eq("В1 в базе — надписи, с которыми ушла: выбранные и прежние",
           [await запись(job1), await запись(job4)], [("done", "В турнир", "Join"), ("done", RU0, EN0)])
        st, j = await зов("/recent", метод="GET")
        недавние = {d.get("job_id"): (d.get("ru_btn"), d.get("en_btn")) for d in j["items"] or []}
        eq("В2 в «недавних» — те же надписи", (st, недавние.get(job1), недавние.get(job4)),
           (200, ("В турнир", "Join"), (RU0, EN0)))
        st, j = await зов("/status", метод="GET", params={"job_id": job1 or "—"})
        B._JOBS.clear()                                          # сервер перезапустили: остаётся запись в базе
        st2, j2 = await зов("/status", метод="GET", params={"job_id": job1 or "—"})
        eq("В3 в состоянии рассылки — и пока сервер её помнит, и после перезапуска",
           [(st, j["ru_btn"], j["en_btn"]), (st2, j2["ru_btn"], j2["en_btn"])], [(200, "В турнир", "Join")] * 2)

        шапка("── Г. Страница ──────────────────────────────────────────────────")
        del TG[:]
        с = await страница(src, str(cl.make_url("/")).rstrip("/"))
        eq("Г0 на странице есть всё нужное, и она исполняется", (с.get("нет"), с.get("ERR")), (None, None))
        с = Ответ(с)
        eq("Г1 в полях по умолчанию — то же, что сервер ставит на пустую; подсказка та же; длина поля — предел сервера",
           (с["поля"]["ru"], с["поля"]["en"], B.BTN_MAX),
           ([RU0, RU0, "64", "INPUT"], [EN0, EN0, "64", "INPUT"], 64))
        пары = lambda шаг: [(z.get("text"), кн(z)) for z in шаг["tg"] or []]
        eq("Г2 «Тест себе», поля не трогали — обе версии с прежними надписями",
           ((с["умолч"]["слово"] or "")[:22], пары(с["умолч"])),
           ("Тест отправлен вам (2)", [(ТЕКСТ_RU, КН(RU0)), (ТЕКСТ_EN, КН(EN0))]))
        eq("Г3 набрали свои — проба уходит с ними: русская версия с русской, английская с английской",
           пары(с["свои"]), [(ТЕКСТ_RU, КН("Участвовать в турнире")), (ТЕКСТ_EN, КН("Join the tournament"))])
        eq("Г4 русское поле очистили — прежняя надпись, английская осталась своей",
           пары(с["пусто"]), [(ТЕКСТ_RU, КН(RU0)), (ТЕКСТ_EN, КН("Join the tournament"))])
        р = с["рассылка"]
        отправлено = [t for p, t in р["запросы"] or [] if p == "/api/owner/broadcast/send"]
        eq("Г5 «Отправить всем» → «Отправить 7»: надписи в запросе, каждому получателю — своя, в записи — обе",
           (р["подтверждение"], [((t or {}).get("ru_btn"), (t or {}).get("en_btn")) for t in отправлено], по_надписям(р["tg"] or []),
            [(d.get("ru_btn"), d.get("en_btn")) for d in (р["записи"] or [])[:1]]),
           ("Отправить 7", [("Участвовать в турнире", "Join the tournament")],
            {"Участвовать в турнире": РУС, "Join the tournament": АНГЛ}, [("Участвовать в турнире", "Join the tournament")]))
        д = с["длинная"]
        eq("Г6 сервер отказал «слишком длинная» — сказано словами, рассылка не начата, ничего не ушло",
           (д["слово"], д["job"], д["tg"]), ("Надпись на кнопке слишком длинная", None, []))
        прим = с["примечание"] if isinstance(с["примечание"], str) else ""
        eq("Г7 строки «Кнопка «Открыть AMBAR» добавляется автоматически» на экране нет",
           [x for x in ("автоматически", "Открыть AMBAR") if x in прим], [])

        шапка("── Я. Сеть ──────────────────────────────────────────────────────")
        eq("Я1 всё, что шло в телеграм, шло в подставной — настоящих сессий модуль рассылки не открывал",
           (B.aiohttp.ClientSession is ПодставнойТелеграм, B.BOT_TOKEN), (True, "TEST"))


# ── Д. чуткость ───────────────────────────────────────────────────────────────
def _подмена(имя, a, b):
    """Функция модуля рассылки с одной испорченной строкой; возвращает прежнюю."""
    было = getattr(B, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), f"{имя}_порча", "exec"), B.__dict__)
    return было


# (что сломано, функция, было, стало) — либо (что сломано, имя настройки, значение)
ПОРЧИ_СЕРВЕРА = (
    ("выбранная надпись не ставится — всегда прежняя", "_btn",
     'label = label or BTN_DEFAULT["ru" if bucket == "ru" else "en"]', 'label = BTN_DEFAULT["ru" if bucket == "ru" else "en"]'),
    ("пустая русская надпись заменяется английской прежней", "_btn_text",
     'return BTN_DEFAULT["ru" if bucket == "ru" else "en"]', 'return BTN_DEFAULT["en"]'),
    ("кнопка — обычная ссылка, а не вход в приложение", "_btn",
     '"web_app": {"url": WEBAPP_URL}', '"url": WEBAPP_URL'),
    ("под сообщением две кнопки", "_btn",
     'return {"inline_keyboard": [[{"text": label, "web_app": {"url": WEBAPP_URL}}]]}',
     'return {"inline_keyboard": [[{"text": label, "web_app": {"url": WEBAPP_URL}}], [{"text": label, "web_app": {"url": WEBAPP_URL}}]]}'),
    ("прежняя русская надпись — без ключа", "BTN_DEFAULT", {"ru": "Открыть AMBAR", "en": "🔑  Open AMBAR"}),
    ("прежняя английская надпись — другая", "BTN_DEFAULT", {"ru": "🔑  Открыть AMBAR", "en": "🔑 Open AMBAR"}),
    ("надпись из невидимых знаков уходит как есть", "_btn_text",
     'if all(unicodedata.category(ch)[0] == "Z" or unicodedata.category(ch) in ("Cc", "Cf") for ch in s):', "if not s:"),
    ("перевод строки в надписи остаётся", "_btn_text",
     '"".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in s).strip()', "s.strip()"),
    ("пробелы внутри надписи схлопываются", "_btn_text",
     '"".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in s).strip()',
     '" ".join("".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in s).split())'),
    ("края надписи не обрезаются", "_btn_text",
     '"".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in s).strip()',
     '"".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in s)'),
    ("надпись не строкой роняет ручку", "_btn_text", 's = raw if isinstance(raw, str) else ""', 's = raw or ""'),
    ("длина надписи не проверяется", "_btn_pair", "any(len(v) > BTN_MAX for v in pair.values())", "False"),
    ("64 знака — уже отказ", "_btn_pair", "len(v) > BTN_MAX", "len(v) >= BTN_MAX"),
    ("длина считается байтами", "_btn_pair", "len(v) > BTN_MAX", "len(v.encode()) > BTN_MAX"),
    ("предел длины — 640", "BTN_MAX", 640),
    ("надпись до отправки не доходит", "_send_one", "kb = _btn(bucket, label)", "kb = _btn(bucket)"),
    ("со снимком файлом кнопки нет", "_tg_photo_file", '    data.add_field("reply_markup", json.dumps(kb))\n', ""),
    ("со снимком по file_id кнопки нет", "_send_one",
     '"caption": text[:1024], "reply_markup": kb})', '"caption": text[:1024]})'),
    ("картинка пропала — текст уходит с прежней кнопкой", "_send_one",
     'r = await _tg(sess, "sendMessage", {"chat_id": chat_id, "text": text or "AMBAR",\n                                                    "reply_markup": kb})',
     'r = await _tg(sess, "sendMessage", {"chat_id": chat_id, "text": text or "AMBAR",\n                                                    "reply_markup": _btn(bucket)})'),
    ("в рассылке всем английская надпись", "_run_job",
     'label = job.get("ru_btn" if bucket == "ru" else "en_btn") or ""', 'label = job.get("en_btn") or ""'),
    ("в рассылке надписи перепутаны", "_run_job",
     'label = job.get("ru_btn" if bucket == "ru" else "en_btn") or ""', 'label = job.get("en_btn" if bucket == "ru" else "ru_btn") or ""'),
    ("в рассылке надпись — по тексту, который достался, а не по языку получателя", "_run_job",
     'label = job.get("ru_btn" if bucket == "ru" else "en_btn") or ""',
     'label = job.get("ru_btn" if bucket == "ru" and job["ru_text"] else "en_btn") or ""'),
    ("рассылка уходит с прежними надписями, проба — с выбранными", "_run_job",
     "await _send_one(sess, tid, text, img, file_ids, bucket, label)", "await _send_one(sess, tid, text, img, file_ids, bucket)"),
    ("проба уходит с русской надписью при любом языке", "handle_bcast_test",
     "await _send_one(sess, owner_id, text, img, {}, bucket, btn[bucket])", 'await _send_one(sess, owner_id, text, img, {}, bucket, btn["ru"])'),
    ("проба уходит с прежней надписью", "handle_bcast_test",
     "await _send_one(sess, owner_id, text, img, {}, bucket, btn[bucket])", "await _send_one(sess, owner_id, text, img, {}, bucket)"),
    ("проба не отказывает длинной надписи", "handle_bcast_test", "    if long_btn:\n", "    if False:\n"),
    ("рассылка не отказывает длинной надписи", "handle_bcast_send", "    if long_btn:\n", "    if False:\n"),
    ("рассылка не запоминает выбранные надписи", "handle_bcast_send",
     '        "ru_btn": btn["ru"], "en_btn": btn["en"],\n', ""),
    ("рассылка запоминает надписи наоборот", "handle_bcast_send",
     '"ru_btn": btn["ru"], "en_btn": btn["en"],', '"ru_btn": btn["en"], "en_btn": btn["ru"],'),
    ("в запись рассылки надписи не кладутся", "_persist", '            "ru_btn", "en_btn")', '            )'),
    ("в запись кладётся только русская надпись", "_persist", '"ru_btn", "en_btn")', '"ru_btn")'),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("проба уходит без надписей", "en_image:_bcast.en_image,...bcastBtnLabels()};\n  const btn=document.getElementById('bcastTestBtn');",
     "en_image:_bcast.en_image};\n  const btn=document.getElementById('bcastTestBtn');"),
    ("рассылка уходит без надписей", "const body={target:_bcast.target,ru_text:ru,en_text:en,ru_image:_bcast.ru_image,en_image:_bcast.en_image,...bcastBtnLabels()};",
     "const body={target:_bcast.target,ru_text:ru,en_text:en,ru_image:_bcast.ru_image,en_image:_bcast.en_image};"),
    ("надписи взяты из чужих полей", "return {ru_btn:v('bcastRuBtnIn'),en_btn:v('bcastEnBtnIn')};",
     "return {ru_btn:v('bcastEnBtnIn'),en_btn:v('bcastRuBtnIn')};"),
    ("русская надпись уходит обеим версиям", "return {ru_btn:v('bcastRuBtnIn'),en_btn:v('bcastEnBtnIn')};",
     "return {ru_btn:v('bcastRuBtnIn'),en_btn:v('bcastRuBtnIn')};"),
    ("в русском поле по умолчанию надпись без ключа", 'value="&#x1F511;  Открыть AMBAR" placeholder', 'value="Открыть AMBAR" placeholder'),
    ("в английском поле по умолчанию русская надпись", 'value="&#x1F511;  Open AMBAR" placeholder', 'value="&#x1F511;  Открыть AMBAR" placeholder'),
    ("в прежней надписи поля один пробел вместо двух", 'value="&#x1F511;  Открыть AMBAR" placeholder', 'value="&#x1F511; Открыть AMBAR" placeholder'),
    ("подсказка пустого русского поля — не та надпись", 'placeholder="&#x1F511;  Открыть AMBAR" enterkeyhint', 'placeholder="Надпись" enterkeyhint'),
    ("подсказка пустого английского поля — не та надпись", 'placeholder="&#x1F511;  Open AMBAR" enterkeyhint', 'placeholder="Open" enterkeyhint'),
    ("русское поле пускает 640 знаков", 'id="bcastRuBtnIn" type="text" maxlength="64"', 'id="bcastRuBtnIn" type="text" maxlength="640"'),
    ("английское поле без предела длины", 'id="bcastEnBtnIn" type="text" maxlength="64"', 'id="bcastEnBtnIn" type="text"'),
    ("русского поля надписи нет", 'id="bcastRuBtnIn" type="text"', 'id="bcastRuBtnOff" type="text"'),
    ("отказ «слишком длинная» — кодом, а не словами", "err==='btn_too_long'?'Надпись на кнопке слишком длинная':", ""),
    ("строка «добавляется автоматически» вернулась", '<div class="bcast-note">Если картинка добавлена',
     '<div class="bcast-note">Кнопка «Открыть AMBAR» добавляется автоматически. Если картинка добавлена'),
)


async def прогон(src):
    """Весь сценарий; провалы — список имён."""
    до = len(FAIL)
    try:
        await сценарий(src)
    except Exception as e:                                   # noqa: BLE001
        FAIL.append(f"упал: {type(e).__name__}: {e}")
    провалы = FAIL[до:]
    del FAIL[до:]
    return провалы


async def main():
    src = open(PAGE, encoding="utf-8").read()
    провалы = await прогон(src)
    if провалы:
        print(f"\nПРОВАЛЕНО {len(провалы)} из {ВСЕГО[0]}: {провалы}")
        return 1
    пунктов = ВСЕГО[0]
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ — {пунктов} из {пунктов}")
        return 0
    шапка("── Д. Чуткость: нарочно испорченные правила ───────────────────────")
    не_пойманы, упали = [], []

    def итог(где, имя, п):
        упал = [x for x in п if x.startswith("упал") or x.startswith("Г0 ")]
        ТИХО[0] = False
        print(("  ok  " if п and not упал else "  FAIL") + f" {где}: {имя} — провалов {len(п)}"
              + (f" ({п[0].split()[0]}…)" if п and not упал else "") + (f" (упал: {упал[0][:160]})" if упал else ""), flush=True)
        ТИХО[0] = True
        (упали if упал else не_пойманы if not п else []).append(имя)

    ТИХО[0] = True
    for имя, что, *как in ПОРЧИ_СЕРВЕРА:
        if len(как) == 1:                                    # настройка модуля
            было = getattr(B, что)
            setattr(B, что, как[0])
        else:
            было = _подмена(что, *как)
        try:
            п = await прогон(src)
        finally:
            setattr(B, что, было)
        итог("сервер", имя, п)
    for имя, a, b in ПОРЧИ_СТРАНИЦЫ:
        if src.count(a) != 1:
            ТИХО[0] = False
            print(f"  FAIL страница: {имя} — образец встречается {src.count(a)} раз", flush=True)
            ТИХО[0] = True
            не_пойманы.append(имя)
            continue
        итог("страница", имя, await прогон(src.replace(a, b)))
    п = await прогон(src)
    ТИХО[0] = False
    всего = len(ПОРЧИ_СЕРВЕРА) + len(ПОРЧИ_СТРАНИЦЫ)
    eq(f"Д все {всего} порч пойманы провалом пункта", не_пойманы, [])
    eq("Д ни одна порча не уронила прогон", упали, [])
    eq("Д после возврата правил сценарий снова чистый", п, [])
    if FAIL:
        print(f"\nПРОВАЛЕНО: {FAIL}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ — {пунктов} пунктов, порч {всего} (сервер {len(ПОРЧИ_СЕРВЕРА)}, страница {len(ПОРЧИ_СТРАНИЦЫ)}), все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
