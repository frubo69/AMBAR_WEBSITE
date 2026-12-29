"""Экран поддержки: сборка модуля и связка трёх страниц (пакет «AMBAR • Поддержка • Клиент, оператор и
STAR», версия 13, дополнение «Профиль клиента и чаты STAR», 28 дек 2026, и дополнение «Значки на
аватаре клиента», версия 17 → 18, 29 дек 2026).

Экран один на три роли — vendor/ambar-support.js; страницы только открывают его. Что здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы), серверный файл дополнения star_owner.py — без
     правок; vendor/ambar-support.* совпадает со сборкой; сборка разбирается и не зовёт имён, которых нет;
     демо в неё не попало (выдуманные переписки, примеры STAR и профиля, переключатель ролей, стартовые
     хеши); наружу — только ссылка на профиль в телеграме; в память браузера экран не пишет; стили не
     выходят за свой корень; шрифты — файлы, которые лежат в vendor/fonts. У STAR в модуле — только
     ручки чтения. Запись голоса — настоящая функция из сборки в node: каким потоком пишет, что
     просит у микрофона (без эхоподавления — на телефоне это режим звонка), и что минута записи
     проходит предел модуля и предел сервера.
  Б. Страницы. Клиент, оператор и STAR подключают одну сборку одной версии и открывают её своей ролью;
     прежних функций переписки на страницах нет; STAR сам к ручкам поддержки не ходит. Место экрана
     клиента — всегда всё окно: страница под ним не видна и не нажимается, а под клавиатуру сжимается
     экран внутри места, и только пока человек печатает — настоящие функции связки в node: фокус,
     клавиатура поверх окна и сжавшая окно, замер, опоздавший к уходу клавиатуры.
  В. STAR, раздел «Чаты» — настоящие функции owner/index.html в node: вход по плитке, по ключу, по номеру
     заказа; уведомления поддержки (ключ, номер из метки, номер из текста — целиком, без привязки —
     список); «откуда пришли» запоминается один раз; штора; уход со страницы; сбой загрузки модуля и
     повтор; карточка заказа из чата — обычная карточка, а не чат.
  Г. Клиент и оператор — их настоящие функции в node: чем открывается экран, что на странице меняется
     при входе и выходе, значок, сумма заказа, имя оператора, замок панели, сбой загрузки модуля.
  Е. Значок на аватаре клиента у сотрудников: «проверен» — синяя печать, «заблокирован» — красный круг,
     оба признака — один красный. Настоящий значок из сборки в node: только по «да» двух признаков, ни по
     чему другому; клиенту без отметок аватар отдаётся как был. Пять мест, где он рисуется, и ни одной
     галочки у имени. Настоящие функции связки в node: отметки — по номеру аккаунта, а не по имени;
     устаревший ответ свежих не затирает; бан и его снятие доходят до всех переписок клиента, строк
     списка STAR и открытого профиля; клиенту отметки не достаются.
  Д. Чуткость: порчи страниц и связки. Поймана — только провалом пункта, а не тем, что прогон упал.

Чего здесь нет и что смотрели в браузере на стенде: вид, движение, клавиатура, размеры экрана.

    python3 tools/test_support_ui.py
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
import build_support_ui as B                                         # noqa: E402

# Серверный файл дополнения: кладётся как прислан.
STAR_OWNER_SHA = "a3dc9457eeb0660bd330b3edd370002027d7020825690ac30b94862470b3d112"
# Файлы значка на аватаре из дополнения «Значки на аватаре клиента»: кладутся как присланы.
ЗНАЧОК_SHA = {"avatar-status.js": "fd6a67151f2926c12bbb033d7fd064bb49433a2f78141f5b1a96b8edb29da59d",
              "avatar-status.css": "a52a9d7bee42ece75728424cc0e880d25d05fd104ce04413a5573a2bd35dbeef"}
ФАЙЛЫ = {"клиент": "index-6.html", "оператор": os.path.join("operator", "index.html"),
         "star": os.path.join("owner", "index.html"), "связка": os.path.join("support_ui", "adapter.js"),
         "стили": os.path.join("support_ui", "host.css"), "модуль": os.path.join("vendor", "ambar-support.js"),
         "приём": "support_voice.py"}
ДЕМО = ("starExamples", "demoStar", "demoProfile", "function seed(", "const me='Анна'", "location.hash",
        "profile-sample", "voice-example")
ПАМЯТЬ = ("localStorage", "sessionStorage", "indexedDB", "document.cookie")
ОПАСНОЕ = ("document.write", "currentScript", "eval(", "new Function", "console.log")
БЫЛО_У_КЛИЕНТА = ("_autoResizeSupport", "_getMsgText", "_initSwipeReply", "_uploadSupportPhoto", "cancelReply",
                  "closeSupportOptions", "fetchSupportMsgs", "initSupportInput", "onSupportFileSelect",
                  "openSupportOptions", "sendSupportMsg", "setReply", "supportCallSoon")
БЫЛО_У_ОПЕРАТОРА = ("_supRow", "supBack", "supChat", "supGrow", "supKeys", "supList", "supSearch", "supSend")
ЧТЕНИЕ_STAR = {"thread": "/api/owner/support/open", "list": "/api/owner/support-threads",
               "history": "/api/owner/support/history", "photo": "/api/owner/support/photo/",
               "audio": "/api/owner/support/voice/"}

ВСЕГО = [0]


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def сверка(тихо=False):
    """→ (провалы, eq): свой список провалов на каждый прогон — порчи идут разом."""
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        ВСЕГО[0] += not тихо
        if not тихо:
            print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


# ── А. сборка ───────────────────────────────────────────────────────────────
def _селекторы(css):
    """Селекторы правил вне @keyframes и @font-face, каждый отдельно."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, глубина, пропуск, начало, i = [], 0, None, 0, 0
    while i < len(css):
        c = css[i]
        if c == "{":
            голова = css[начало:i].strip()
            if пропуск is None:
                if голова.startswith(("@keyframes", "@font-face", "@property")):
                    пропуск = глубина
                elif not голова.startswith("@"):
                    # запятые внутри :is(...) и :not(...) селекторы не делят
                    часть, скобки = "", 0
                    for ch in голова:
                        if ch == "(":
                            скобки += 1
                        elif ch == ")":
                            скобки -= 1
                        if ch == "," and not скобки:
                            out.append(часть.strip()); часть = ""
                        else:
                            часть += ch
                    out.append(часть.strip())
            глубина += 1
            начало = i + 1
        elif c == "}":
            глубина -= 1
            if пропуск is not None and глубина == пропуск:
                пропуск = None
            начало = i + 1
        elif c == ";":
            начало = i + 1
        i += 1
    return out


def _ручки_star(связка):
    m = re.search(r"\n star:\{(.*?)\}\n\}", связка, re.S)
    return dict(re.findall(r"(\w+):'([^']*)'", m.group(1))) if m else {}


def сборка(eq, связка):
    eq("А1 файлы пакета — те, что записаны в support_ui/pkg.sha256",
       (B.manifest() == B._manifest_file(), len(B.manifest())), (True, 43))
    with open(os.path.join(КОРЕНЬ, "star_owner.py"), "rb") as f:
        eq("А2 серверный файл дополнения star_owner.py — без правок", hashlib.sha256(f.read()).hexdigest(), STAR_OWNER_SHA)
    try:
        js, css = B.build()
        ошибка = ""
    except B.BuildError as e:
        js = css = ""
        ошибка = str(e)
    eq("А3 сборка собирается", ошибка, "")
    eq("А4 vendor/ambar-support.js и .css — ровно сборка, руками не правлены",
       (читать(os.path.join("vendor", "ambar-support.js")) == js, читать(os.path.join("vendor", "ambar-support.css")) == css),
       (True, True))
    try:
        B.node_check(js)
        ошибка = ""
    except B.BuildError as e:
        ошибка = str(e)[:300]
    eq("А5 сборка разбирается", ошибка, "")
    r = subprocess.run([shutil.which("node") or "node", "--expose-internals", os.path.join(КОРЕНЬ, "tools", "js_scope_check.js"),
                        os.path.join(КОРЕНЬ, "vendor", "ambar-support.js")], capture_output=True, text=True, timeout=120)
    if r.returncode == 3:
        print("  …   А6 разбор имён в этой версии node недоступен — пункт пропущен")
    else:
        eq("А6 сборка не зовёт имён, которых нет", (r.returncode, r.stdout.strip()[-200:]), (0, "неизвестных имён нет"))
    eq("А7 демо в сборку не попало", [x for x in ДЕМО if x in js], [])
    eq("А8 в память браузера экран не пишет", [x for x in ПАМЯТЬ if x in js], [])
    eq("А9 ни document.write, ни своего адреса скрипта, ни печати в журнал", [x for x in ОПАСНОЕ if x in js], [])
    eq("А10 адрес наружу один — профиль в телеграме (второе — имя разметки SVG, по нему никто не ходит)",
       sorted(set(re.findall(r"https?://[A-Za-z0-9./_-]*", js + css))), ["http://www.w3.org/2000/svg", "https://t.me/"])
    вне = [s for s in _селекторы(css) if "#as-support" not in s and not s.startswith(".as-host")]
    eq("А11 стили не выходят за свой корень", (вне[:5], len(_селекторы(css)) > 500), ([], True))
    eq("А12 имена анимаций — свои", [k for k in re.findall(r"@keyframes\s+([\w-]+)", css) if not k.startswith("as-")], [])
    адреса = re.findall(r"url\(([^)]*)\)", css)
    eq("А13 в стилях — только свои картинки и шрифты, которые лежат в vendor/fonts",
       ([a[:40] for a in адреса if not a.strip("\"'").startswith("data:") and not
         (a.startswith("fonts/") and os.path.isfile(os.path.join(КОРЕНЬ, "vendor", a)))], "@import" in css), ([], False))
    eq("А14 у STAR в модуле — только ручки чтения", _ручки_star(связка), ЧТЕНИЕ_STAR)
    eq("А15 модуль ставит одно имя на страницу и ничего не делает, пока его не позвали",
       (js.count("window.AmbarSupport="), bool(re.search(r"window\.AmbarSupport=\{mount:function\(host,cfg\)\{", js)),
        js.rstrip().endswith("})();")), (1, True, True))
    # Рабочий адрес режет запрос на 1 МБ: снимок вместе с подписью (до 1000 знаков)
    # и обвязкой формы обязан уложиться, иначе фото не дойдёт вовсе.
    порог = [int(x) for x in re.findall(r"outputLimit = (\d+)", js)]
    eq("А16 снимок сжимается под запрос рабочего адреса: до 1 МБ вместе с подписью",
       (len(порог), bool(порог) and порог[0] + 64 * 1024 < 1024 * 1024), (1, True))
    суммы = {}
    for имя in ЗНАЧОК_SHA:
        with open(os.path.join(КОРЕНЬ, "support_ui", "pkg", имя), "rb") as f:
            суммы[имя] = hashlib.sha256(f.read()).hexdigest()
    eq("А19 два файла значка на аватаре — как присланы в дополнении", суммы, ЗНАЧОК_SHA)
    якорь, печать = _правило(css, "#as-support .as-status-anchor"), _правило(css, "#as-support .as-status-anchor > svg.as-status-seal")
    знак = читать(os.path.join("support_ui", "pkg", "avatar-status.css")).strip()
    до_него = читать(os.path.join("support_ui", "pkg", "star-inbox.css")).strip().splitlines()[-1]
    eq("А20 стили значка — целиком, после всех стилей пакета и до стилей места экрана; значок не перехватывает нажатия, "
       "обёртка аватара ничего не обрезает и своей ширины не задаёт; стилей прежней галочки у имени нет",
       (0 <= css.find(до_него) < css.find(знак) < css.find("\n.as-host{"),
        css.count(знак), печать.get("pointer-events"), печать.get("position"),
        якорь.get("overflow"), [k for k in ("width", "min-width", "padding", "margin") if k in якорь], "as-id-check" in css),
       (True, 1, "none", "absolute", "visible", [], False))


# ── Б. страницы ─────────────────────────────────────────────────────────────
def _вызовы(страница, имена):
    return [n for n in имена if re.search(r"(?<![\w$.])" + re.escape(n) + r"\s*\(", страница)]


def страницы(eq, кл, оп, st):
    версии = {имя: sorted(set(re.findall(r"/vendor/ambar-support\.(js|css)\?v=(\d+)", стр)))
              for имя, стр in (("клиент", кл), ("оператор", оп), ("star", st))}
    eq("Б1 три страницы подключают стили и скрипт одной версии",
       (len({v for пары in версии.values() for _, v in пары}), [sorted(t for t, _ in пары) for пары in версии.values()]),
       (1, [["css", "js"]] * 3))
    eq("Б2 клиент: место экрана, своя роль, подпись запроса, выход и значок",
       ('<div class="as-host as-host-client" id="support-overlay" hidden></div>' in кл,
        "AmbarSupport.mount(el('support-overlay'),{role:'client',base:AMBAR_API,lang:()=>lang," in кл,
        "headers:()=>({'Authorization':'tma '+(tg?.initData||'')})," in кл,
        "onExit:closeSupportChat," in кл, "onUnread:n=>_supBadge(n)});" in кл), (True,) * 5)
    eq("Б3 клиент: «Поддержка» открывает общий вопрос, заказ — свою переписку",
       ("_supUI.open({order:orderId&&orderId!=='general'?String(orderId):''});" in кл,
        len(re.findall(r"openSupportChat\('general'\)", кл)) >= 2), (True, True))
    eq("Б4 клиент: прежней переписки на странице нет", _вызовы(кл, БЫЛО_У_КЛИЕНТА), [])
    eq("Б5 оператор: место экрана, своя роль, имя оператора, замок панели, выход, карточки заказа и клиента",
       ('<div class="as-host as-host-op" id="supUI"></div>' in оп,
        "AmbarSupport.mount(host, {role:'op', base:opApi.AMBAR_API, lang:()=>'ru'," in оп,
        "me:()=>curOp, headers:supHeaders, backButton:false, authorized:()=>!PANIC," in оп,
        "onState:supState, onExit:supClose," in оп, "onOrder:id=>openOrder(id)," in оп,
        "onClient:key=>{ const cid=parseInt(key,10); if(cid) openCust(cid); }});" in оп), (True,) * 6)
    eq("Б6 оператор: прежних списка и переписки клиентов на странице нет", _вызовы(оп, БЫЛО_У_ОПЕРАТОРА), [])
    eq("Б7 оператор: значок считает сервер, переписка из ленты и из карточки клиента открывается модулем",
       ("opApi.opFetch('/api/operator/support/badge',{params:{as:curOp}})" in оп,
        "function supUiOpen(key){ const ui=supUi(); if(ui) ui.open(key ? {key} : {}); }" in оп,
        "function supStart(cid){ supThread(cid+'_general'); }" in оп), (True, True, True))
    eq("Б8 STAR: страница раздела между шапкой и полосой вкладок, плитка входа в «Настройках»",
       ('<div class="page" id="pg-support"><div class="as-host as-host-star" id="chatsUI"></div></div>' in st,
        "#pg-support.active{position:fixed;top:calc(66px + var(--safe-top));bottom:calc(68px + var(--safe-bottom));left:0;right:0;" in st,
        "html.kb #pg-support.active{bottom:0}" in st,
        bool(re.search(r'<button class="set-tile" onclick="openChats\(\)">[\s\S]{0,700}?<b>Чаты</b>', st))), (True,) * 4)
    eq("Б9 STAR: прежнего окна переписок нет — ни шаблона карточки, ни загрузчика, ни своих запросов к поддержке",
       ("_supportLoad" in st, bool(re.search(r"^\s*support:\s*\w+\s*=>", st, re.M)),
        [x for x in ("/api/owner/support", "/api/operator/support", "support-thread") if x in st]), (False, False, []))
    eq("Б10 STAR: штора закрывает раздел, перезагрузка возвращает на его корень, уход со страницы виден",
       ("try{ chatsClose(); }catch(e){}" in st,
        "else if(!btn && nav.pg === 'support') openChats();" in st,
        "if(!nav || HIDE || GO_AUDIT || GO_FINES) return;" in st,
        "new MutationObserver(chatsWatch).observe(pg, {attributes: true, attributeFilter: ['class']});" in st), (True,) * 4)
    eq("Б11 повтор загрузки модуля — той же версии, что на странице",
       (sorted(set(re.findall(r"'/vendor/ambar-support\.js\?v=(\d+)&r='", st + оп))),
        sorted({v for _, v in версии["star"]})), (sorted({v for _, v in версии["star"]}),) * 2)


def _правило(css, селектор):
    """Объявления правила с ровно таким селектором: {свойство: значение}. Комментарии не в счёт."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    m = re.search(r"(?:^|})\s*" + re.escape(селектор) + r"\s*\{([^{}]*)\}", css)
    if not m:
        return {}
    return {k.strip(): " ".join(v.split()) for k, v in
            (d.split(":", 1) for d in m.group(1).split(";") if ":" in d)}


def низ_экрана(eq, стили, связка, кл):
    """Поле ввода клиента стоит над нижним отступом телефона, а не в самом низу экрана."""
    хост, клава = _правило(стили, ".as-host-client"), _правило(стили, ".as-host-client.as-kb")
    общее, над_клавой = стили.find(".as-host-client{"), стили.find(".as-host-client.as-kb{")
    eq("Б12 клиент: низ экрана поддержки — больший из отступа страницы и замера телеграма; над клавиатурой отступа нет",
       (хост.get("--as-bottom"), клава.get("--as-bottom"), 0 <= общее < над_клавой),
       ("max(var(--safe-bottom,0px),var(--support-bottom,0px))", "0px", True))
    eq("Б13 замер телеграма мост модуля ставит на место экрана клиента — туда же, где правило его читает",
       ("bridge=mountAmbarSupport({container:host," in связка,
        "const names=['--support-height','--support-offset','--support-top','--support-bottom']" in читать(os.path.join("support_ui", "pkg", "platform.js")),
        "const bottom=Math.max(app?.contentSafeAreaInset?.bottom||0,app?.safeAreaInset?.bottom||0)" in читать(os.path.join("support_ui", "pkg", "platform.js")),
        '<div class="as-host as-host-client" id="support-overlay" hidden></div>' in кл), (True,) * 4)
    # Место экрана — всё окно при любой клавиатуре. Пока его высотой был замер видимой части, оно
    # оставалось коротким, когда клавиатуру уже убрали: под ним был виден каталог, и он нажимался.
    eq("Б17 клиент: место экрана поддержки — всегда всё окно, сплошное: своей высоты, сдвига и замера у него нет",
       (хост.get("position"), [хост.get(k) for k in ("top", "right", "bottom", "left")],
        [k for k in ("height", "max-height", "transform", "inset", "--as-h") if k in хост],
        хост.get("background"), хост.get("overflow"), хост.get("z-index")),
       ("fixed", ["0"] * 4, [], "#0f0f1b", "hidden", "300"))
    eq("Б18 клиент: по замеру сжимается и сдвигается экран внутри места — только пока человек печатает "
       "или шторка телеграма не развёрнута; иначе экран — всё место",
       (_правило(стили, ".as-host-client.as-typing,.as-host-client.as-sheet"),
        _правило(стили, ".as-host-client.as-typing #as-support,.as-host-client.as-sheet #as-support"),
        _правило(стили, ".as-host").get("--as-h"),
        читать(os.path.join("vendor", "ambar-support.css")).count("height:var(--as-h,842px)")),
       ({"--as-h": "var(--support-height,100%)"}, {"transform": "translateY(var(--support-offset,0px))"}, "100%", 1))


КЛАВИАТУРА_JS = r"""
const классы = new Set();
const поле = {tagName: 'TEXTAREA', свой: true}, поиск = {tagName: 'INPUT', type: 'text', свой: true};
const кнопка = {tagName: 'BUTTON', свой: true}, галочка = {tagName: 'INPUT', type: 'checkbox', свой: true};
const файл = {tagName: 'INPUT', type: 'file', свой: true}, правка = {tagName: 'DIV', isContentEditable: true, свой: true};
const чужое = {tagName: 'TEXTAREA', свой: false};
const host = {classList: {toggle: (c, on) => { on ? классы.add(c) : классы.delete(c); }}, contains: e => !!e && e.свой === true};
globalThis.document = {activeElement: null};
globalThis.window = {innerWidth: 440, innerHeight: 956, visualViewport: {height: 956, scale: 1}};
/*ФУНКЦИИ*/
const ход = [];
// окно — высота окна, видно — его видимой части; фокус — где он по словам страницы;
// ушёл — событие ухода фокуса и куда он идёт (страница при этом ещё может называть прежнее поле)
function шаг(имя, окно, видно, фокус, o){
  o = o || {};
  window.innerHeight = окно;
  if (o.ширина) window.innerWidth = o.ширина;
  if (window.visualViewport) { window.visualViewport.height = видно; window.visualViewport.scale = o.масштаб || 1; }
  document.activeElement = фокус;
  if ('шторка' in o) globalThis.Telegram = o.шторка === null ? undefined : {WebApp: {isExpanded: o.шторка}};
  keyboard('ушёл' in o ? {type: 'focusout', relatedTarget: o.ушёл} : o.событие);
  ход.push([имя, классы.has('as-kb'), классы.has('as-typing'), классы.has('as-sheet')]);
}
шаг('экран открыт', 956, 956, null);
шаг('нажали в поле, клавиатуры ещё нет', 956, 956, поле, {событие: {type: 'focusin'}});
шаг('клавиатура поверх окна, как в браузере', 956, 620, поле);
шаг('нажали мимо поля: фокус ушёл, видимая часть ещё прежняя', 956, 620, поле, {ушёл: null});
шаг('видимая часть догнала', 956, 956, null);
шаг('снова в поле: клавиатура сжала само окно, как в телеграме', 620, 620, поле);
шаг('нажали мимо поля: фокус ушёл, окно ещё короткое', 620, 620, null, {ушёл: null});
шаг('окно выросло, число телеграма ещё прежнее', 956, 956, null, {событие: {type: 'resize'}});
шаг('окно стало ниже на 80 — это не клавиатура', 876, 876, поле);
шаг('экран повернули', 440, 440, null, {ширина: 956});
шаг('клавиатура на повёрнутом экране', 220, 220, поле);
шаг('экран вернули', 956, 956, null, {ширина: 440});
шаг('страницу увеличили пальцами', 956, 478, поле, {масштаб: 2});
шаг('фокус перешёл из поля в поиск', 956, 956, поле, {ушёл: поиск});
шаг('фокус перешёл из поля на кнопку', 956, 956, поле, {ушёл: кнопка});
шаг('фокус на галочке', 956, 956, галочка);
шаг('фокус на выборе файла', 956, 956, файл);
шаг('правка прямо в строке', 956, 956, правка);
шаг('поле самой страницы, не поддержки', 956, 956, чужое);
шаг('шторка телеграма развёрнута не до конца', 956, 956, null, {шторка: false});
шаг('шторка развёрнута', 956, 956, null, {шторка: true});
шаг('телеграма нет', 956, 956, null, {шторка: null});
window.visualViewport = undefined;
шаг('браузер без замера видимой части: поле в фокусе, окно сжалось', 620, 0, поле);
шаг('фокус ушёл, окно ещё короткое', 620, 0, null, {ушёл: null});
шаг('и вернулось', 956, 0, null);
console.log(JSON.stringify(ход));
"""
# что должно выйти: [отступа под полем нет (as-kb), экран по замеру (as-typing), шторка (as-sheet)]
КЛАВИАТУРА_ХОД = [
    ("экран открыт", 0, 0, 0),
    ("нажали в поле, клавиатуры ещё нет", 0, 1, 0),
    ("клавиатура поверх окна, как в браузере", 1, 1, 0),
    ("нажали мимо поля: фокус ушёл, видимая часть ещё прежняя", 0, 0, 0),
    ("видимая часть догнала", 0, 0, 0),
    ("снова в поле: клавиатура сжала само окно, как в телеграме", 1, 1, 0),
    ("нажали мимо поля: фокус ушёл, окно ещё короткое", 1, 0, 0),
    ("окно выросло, число телеграма ещё прежнее", 0, 0, 0),
    ("окно стало ниже на 80 — это не клавиатура", 0, 1, 0),
    ("экран повернули", 0, 0, 0),
    ("клавиатура на повёрнутом экране", 1, 1, 0),
    ("экран вернули", 0, 0, 0),
    ("страницу увеличили пальцами", 0, 1, 0),
    ("фокус перешёл из поля в поиск", 0, 1, 0),
    ("фокус перешёл из поля на кнопку", 0, 0, 0),
    ("фокус на галочке", 0, 0, 0),
    ("фокус на выборе файла", 0, 0, 0),
    ("правка прямо в строке", 0, 1, 0),
    ("поле самой страницы, не поддержки", 0, 0, 0),
    ("шторка телеграма развёрнута не до конца", 0, 0, 1),
    ("шторка развёрнута", 0, 0, 0),
    ("телеграма нет", 0, 0, 0),
    ("браузер без замера видимой части: поле в фокусе, окно сжалось", 1, 1, 0),
    ("фокус ушёл, окно ещё короткое", 1, 0, 0),
    ("и вернулось", 0, 0, 0),
]


def клавиатура(eq, связка):
    """Клавиатура и фокус — настоящие функции связки в node. Клавиатура видна и поверх окна, и сжавшая
    окно; печатает ли человек — по фокусу, а куда фокус ушёл — по событию; без фокуса опоздавшему
    замеру видимой части модуль не верит."""
    try:
        ход, ошибка = _в_node(КЛАВИАТУРА_JS.replace("/*ФУНКЦИИ*/", _функция(связка, "typing") + "\n" + _функция(связка, "keyboard")))
    except ValueError as e:
        ход, ошибка = None, str(e)
    if ошибка:
        eq("Б14 распознавание клавиатуры исполнилось", ошибка, "")
        return
    вышло = [(x[0], int(x[1]), int(x[2]), int(x[3])) for x in ход]
    eq("Б14 клавиатура видна модулю и поверх окна (браузер), и когда она сжала само окно (телеграм на телефоне); "
       "мелкая смена высоты, поворот экрана и увеличение пальцами за клавиатуру не считаются; фокус ушёл из поля — "
       "опоздавшему замеру модуль не верит, пока окно короткое — отступа под полем по-прежнему нет",
       [(x[0], x[1]) for x in вышло], [(x[0], x[1]) for x in КЛАВИАТУРА_ХОД])
    eq("Б19 печатает ли человек — по фокусу в поле ввода самой поддержки; куда фокус ушёл — по событию, "
       "а не по словам страницы; кнопка, галочка, выбор файла и чужое поле — не печать",
       [(x[0], x[2]) for x in вышло], [(x[0], x[2]) for x in КЛАВИАТУРА_ХОД])
    eq("Б20 шторка телеграма, развёрнутая не до конца, отмечена на месте экрана; без телеграма её нет",
       [(x[0], x[3]) for x in вышло], [(x[0], x[3]) for x in КЛАВИАТУРА_ХОД])
    слушатели = ("window.visualViewport?.addEventListener('resize',keyboard)", "window.addEventListener('resize',keyboard)",
                 "host.addEventListener('focusin',keyboard)", "host.addEventListener('focusout',keyboard)",
                 "globalThis.Telegram?.WebApp?.onEvent?.('viewportChanged',keyboard)",
                 "window.visualViewport?.removeEventListener('resize',keyboard)", "window.removeEventListener('resize',keyboard)",
                 "host.removeEventListener('focusin',keyboard)", "host.removeEventListener('focusout',keyboard)",
                 "globalThis.Telegram?.WebApp?.offEvent?.('viewportChanged',keyboard)")
    eq("Б15 модуль слушает видимую часть окна, само окно, приход и уход фокуса, шторку телеграма; уходя, снимает всех",
       tuple(связка.count(x) for x in слушатели), (1,) * 10)


СТРОКА_ОЧЕРЕДИ_JS = r"""
let serial = 0;
const me = 'Олеся', staff = () => true, msOf = x => Date.parse(x) || 0;
const T = {messages: [], loaded: false, updated: 0};
const threadOf = () => T, applyClient = () => {}, applyOrder = () => {}, applyState = () => {};
/*ФУНКЦИИ*/
const вид = r => { T.messages = []; T.loaded = false; staffRow(r);
  const m = T.messages[0] || {}; return [m.voice ? m.voice.ms : null, m.body || '', m.from || '']; };
console.log(JSON.stringify([
  вид({key: 'k', last_role: 'user', last_type: 'voice', last_text: 'Голосовое сообщение', last_ts: '2026-12-28T10:00:00Z', last_duration_ms: 9000}),
  вид({key: 'k', last_role: 'user', last_type: 'text', last_text: 'Привезите лёд', last_ts: '2026-12-28T10:01:00Z', last_duration_ms: 0}),
  вид({key: 'k', last_role: 'operator', last_type: 'voice', last_text: 'Голосовое сообщение', last_ts: '2026-12-28T10:02:00Z'}),
]));
"""


def строка_очереди(eq, связка):
    """Последнее слово в строке очереди — настоящие функции связки в node."""
    try:
        куски = "\n".join(_функция(связка, имя) for имя in ("previewStub", "staffRow"))
        вид, ошибка = _в_node(СТРОКА_ОЧЕРЕДИ_JS.replace("/*ФУНКЦИИ*/", куски))
    except ValueError as e:
        вид, ошибка = None, str(e)
    if ошибка:
        eq("Б16 строка очереди исполнилась", ошибка, "")
        return
    eq("Б16 строка очереди: у голосового — длина записи, какую прислал сервер; у текста записи нет; "
       "сервер длину не прислал — ноль, а не поломка",
       вид, [[9000, "Голосовое сообщение", "client"], [None, "Привезите лёд", "client"], [0, "Голосовое сообщение", "op"]])


ЗНАЧОК_JS = r"""
/*ЗНАЧОК*/
const круг = '<span class="as-avatar" aria-hidden="true">А</span>';
const вид = p => {
  const h = asAvatarStatus.wrap(круг, p);
  return [asAvatarStatus.state(p), asAvatarStatus.label(p), h === круг ? 'аватар как был' : [
    (h.match(/<svg /g) || []).length, (/data-status="(\w+)"/.exec(h) || [])[1],
    h.includes('#1D96FA') ? 'синий' : h.includes('#F34651') ? 'красный' : '?',
    h.startsWith('<span class="as-status-anchor">' + круг + '<svg class="as-status-seal"') && h.endsWith('</svg></span>'),
    (/ aria-label="([^"]*)"/.exec(h.replace(круг, '')) || [])[1]].join('|')];
};
console.log(JSON.stringify({
  'проверен': вид({verified: true, banned: false}),
  'заблокирован': вид({verified: false, banned: true}),
  'проверен и заблокирован': вид({verified: true, banned: true}),
  'бан прежним полем': вид({verified: true, is_banned: true}),
  'обычный': вид({verified: false, banned: false}),
  'заявка на проверке': вид({verified: false, banned: false, verify_wait: true}),
  'заявка отклонена': вид({verified: false, banned: false, verify_declined: true}),
  'слова вместо «да»': вид({verified: 'true', banned: 1, is_banned: 'yes'}),
  'текст «Ограничен», заказ, оплата': вид({access: 'Ограничен', phone: '+971500000001', orders_total: 9, verified: false, banned: false}),
  'клиента нет': [вид(null), вид(undefined), вид({})],
}));
"""
ЗНАЧОК_ВИД = {
    "проверен": ["verified", "Клиент проверен", "1|verified|синий|true|Клиент проверен"],
    "заблокирован": ["banned", "Клиент заблокирован", "1|banned|красный|true|Клиент заблокирован"],
    "проверен и заблокирован": ["banned", "Клиент заблокирован", "1|banned|красный|true|Клиент заблокирован"],
    "бан прежним полем": ["banned", "Клиент заблокирован", "1|banned|красный|true|Клиент заблокирован"],
    "обычный": ["", "", "аватар как был"],
    "заявка на проверке": ["", "", "аватар как был"],
    "заявка отклонена": ["", "", "аватар как был"],
    "слова вместо «да»": ["", "", "аватар как был"],
    "текст «Ограничен», заказ, оплата": ["", "", "аватар как был"],
    "клиента нет": [["", "", "аватар как был"]] * 3,
}
# Пять мест, где рисуется аватар клиента у сотрудников, — и слова значка в подписи кнопки шапки.
ЗНАЧОК_МЕСТА = (
    "button('enter:'+esc(t.id),asAvatarStatus.wrap(avatar,t.client)+detail,'as-ticket'",
    "   const flags=t.client\n   const status=asAvatarStatus.label(flags)\n"
    "   const identity=button('person',asAvatarStatus.wrap(avatar(t.name),flags)+",
    "'as-id-trigger','aria-label=\"Профиль клиента · '+name+(status?' · '+status:'')+'\" aria-haspopup=\"dialog\"')",
    "   const profile=button('person',asAvatarStatus.wrap(avatar(p.name),p)+",
    "     ${asAvatarStatus.wrap(avatar(p.name,true),p)}\n"
    "     <div class=\"as-grow\"><h2 id=\"as-id-name\"><span>${esc(p.name)}</span></h2>\n",
    "button('starRow:'+r.id,asAvatarStatus.wrap(avatar,r)+'<span class=\"as-grow\">'",
)
# Кадр открытого профиля: тот же, что после загрузки профиля, и его может позвать связка.
ЗНАЧОК_ПРОФИЛЬ = (
    "   return redraw(sheet)\n }\n function redraw(sheet=over.querySelector('[role=\"dialog\"]')){\n"
    "   if(!sheet||leaving||!valid())return\n   const history=tab\n",
    " function renew(){\n   const run=tracks[0]\n"
    "   if(run?.playState==='running'&&run.finished)run.finished.then(()=>redraw(),()=>redraw())\n"
    "   else redraw()\n }\n return {header,menu,html,act,motion,reset,hydrate,renew}\n",
)
СПИСОК_STAR_JS = r"""
/*ИСТОЧНИК*/
(async () => {
  const строка = (key, name, extra) => ({key, order_id: '', name, username: '', count: 1, last_ts: '2026-12-29T09:59:00Z',
    last_role: 'user', last_text: 'Здравствуйте', ...extra});
  const тело = {server_now: '2026-12-29T10:00:00.000Z', threads: [
    строка('700005_general', 'Ада', {verified: true, banned: false}),
    строка('700009_general', 'Ада', {verified: false, banned: true}),
    строка('700011_general', 'Нил', {}),
    строка('700012_general', 'Ян', {verified: 'yes', banned: 1}),
  ]};
  const src = createStarSource({authorized: () => true, request: async () => тело});
  const rows = await src.list();
  const поле = (r, k) => !(k in r) ? 'нет поля' : r[k] === undefined ? 'неизвестно' : r[k];
  console.log(JSON.stringify(rows.map(r => [r.name, поле(r, 'verified'), поле(r, 'banned')])));
})();
"""
# Отметки клиента в связке — её настоящие функции; сеть, экран и профиль подменены.
ОТМЕТКИ_ФУНКЦИИ = ("address", "call", "threadOf", "previewStub", "applyClient", "markSet", "markSpread", "markShow",
                   "staffRow", "starMap")
ОТМЕТКИ_СТРОКИ = ("const marks=new Map(),sentAt=new WeakMap()", "let markSeq=0,markDue=null", "const uidOf=",
                  "const starBox=", "const accessOf=")
ОТМЕТКИ_JS = r"""
let role = 'op', shown = true, modal = '', page = 'queue', dirty = false, serial = 0;
const me = 'Олеся', msOf = x => Date.parse(x) || 0, BASE = '', CFG = {headers: () => ({})};
globalThis.location = {href: 'http://stand.test/'};
const op = () => role === 'op', star = () => role === 'star', staff = () => op() || star();
let threads = [], cur = {id: 0}, анкета = null, грузится = false;
const tkeys = new Map(), current = () => cur;
const applyOrder = () => {}, applyState = () => {}, starDenied = () => {};
const кадры = [];
const softPaint = () => кадры.push('чат'), refreshQueue = () => кадры.push('очередь'), starShow = () => кадры.push('список STAR');
const book = {staffProfile: {view: () => анкета ? {profile: анкета, phase: грузится ? 'loading' : 'ready'} : null},
              people: {renew: () => кадры.push('профиль')}};
// сеть: каждый запрос ждёт, пока сценарий его отпустит, — ответы приходят в нужном порядке
const почта = [];
globalThis.fetch = () => new Promise(ok => почта.push(тело => ok({ok: true, status: 200, json: async () => тело})));
/*ФУНКЦИИ*/
const тик = () => new Promise(r => setImmediate(r));
const бриф = o => ({name: 'Ада', username: '', phone: '', verified: false, banned: false, verify_wait: false, verify_declined: false, ...o});
const вид = t => t && t.client ? [t.client.verified, t.client.banned, t.access || ''] : null;
const строки = r => r.rows.forEach(row => staffRow(row, sentAt.get(r)));
function ответ(путь, тело){ const p = call(путь); почта.shift()(тело); return p; }
const А = '700005_general', Б = '700005_AMB-7010', ТЁЗКА = '700009_general';
(async () => {
  const итог = {};
  // очередь: три строки, ни одну переписку ещё не открывали; у клиента две переписки, у тёзки — своя
  let r = await ответ('/q', {rows: [{key: А, client: бриф({verified: true})}, {key: Б, client: бриф({verified: true})},
                                    {key: ТЁЗКА, client: бриф()}]});
  строки(r); await тик();
  const [a, b, c] = [А, Б, ТЁЗКА].map(k => threadOf(k));
  итог['очередь'] = [вид(a), вид(b), вид(c), 'id' in a.client, кадры.splice(0)];
  // запрос очереди ушёл раньше, запрос переписки — позже; ответ переписки пришёл первым: клиента заблокировали
  const старый = call('/q'), новый = call('/thread');
  const [пустить_старый, пустить_новый] = почта.splice(0);
  пустить_новый({key: А, client: {id: 700005, ...бриф({verified: true, banned: true})}});
  r = await новый; applyClient(a, r.client, sentAt.get(r)); await тик();
  итог['бан'] = [вид(a), вид(b), вид(c), a.client.id, кадры.splice(0)];
  // а теперь пришла та очередь: её «не заблокирован» устарело
  пустить_старый({rows: [{key: А, client: бриф({verified: true})}, {key: Б, client: бриф({verified: true})}]});
  r = await старый; строки(r); await тик();
  итог['устаревший ответ'] = [вид(a), вид(b), a.client.id, кадры.splice(0)];
  // бан сняли: свежая очередь говорит об этом строкой другой переписки
  r = await ответ('/q', {rows: [{key: Б, client: бриф({verified: true})}]}); строки(r); await тик();
  итог['бан сняли'] = [вид(a), вид(b), вид(c), кадры.splice(0)];
  // тёзку заблокировали и разблокировали: проверки у него нет — синему значку взяться неоткуда
  r = await ответ('/q', {rows: [{key: ТЁЗКА, client: бриф({banned: true})}]}); строки(r); await тик();
  const тёзка_в_бане = [вид(c), вид(a), кадры.splice(0)];
  r = await ответ('/q', {rows: [{key: ТЁЗКА, client: бриф()}]}); строки(r); await тик();
  итог['тёзка'] = [тёзка_в_бане, [вид(c), вид(a), кадры.splice(0)]];
  // открыт профиль клиента: бан доходит до него, окно рисуется заново, страница под ним — когда его закроют
  анкета = {id: '700005', verified: true, banned: false}; modal = 'person'; page = 'chat'; cur = a;
  r = await ответ('/q', {rows: [{key: А, client: бриф({verified: true, banned: true})}]}); строки(r); await тик();
  итог['открытый профиль'] = [анкета.verified, анкета.banned, кадры.splice(0), dirty];
  dirty = false;
  r = await ответ('/q', {rows: [{key: ТЁЗКА, client: бриф({banned: true})}]}); строки(r); await тик();
  итог['отметки сменились у другого клиента'] = [анкета.banned, кадры.splice(0), dirty];
  грузится = true; dirty = false;
  r = await ответ('/q', {rows: [{key: А, client: бриф({verified: true})}]}); строки(r); await тик();
  итог['профиль ещё грузится'] = [анкета.banned, кадры.splice(0), dirty];
  грузится = false; modal = ''; анкета = null; dirty = false;
  // открыт чат без окон, отметки сменились сразу у двоих: экран рисуется один раз
  r = await ответ('/q', {rows: [{key: А, client: бриф({verified: true, banned: true})}, {key: Б, client: бриф({verified: true, banned: true})},
                                {key: ТЁЗКА, client: бриф()}]});
  строки(r); await тик();
  итог['один кадр на ответ'] = [кадры.splice(0), вид(a), вид(c)];
  // поиск: его список сервер держит до минуты — известного он не затирает, а неизвестному клиенту отметки даёт
  applyClient(a, бриф({verified: true}), 0);
  const новичок = threadOf('700011_general', true);
  applyClient(новичок, бриф({name: 'Нил', verified: true}), 0); await тик();
  const после_поиска = [вид(a), вид(новичок), кадры.splice(0)];
  r = await ответ('/q', {rows: [{key: '700011_general', client: бриф({name: 'Нил'})}]}); строки(r); await тик();
  итог['поиск'] = [после_поиска, [вид(новичок), кадры.splice(0)]];
  // прежний сервер отметок не шлёт: ничего не ломается и ничего не появляется
  const прежний = threadOf('700012_general', true);
  applyClient(прежний, {name: 'Ян', username: '', phone: ''}, 99);
  итог['сервер без отметок'] = ['verified' in прежний.client, marks.has('700012'), прежний.name];
  // STAR: отметки приходят строками списка; чат, который ещё не открывали, берёт их для шапки
  role = 'star'; page = 'inbox'; marks.clear(); threads = []; tkeys.clear(); cur = {id: 0};
  starBox.raw = [{id: 1, name: 'Ада', username: '', order: '', verified: true, banned: false},
                 {id: 2, name: 'Ада', username: '', order: 'AMB-7010', verified: true, banned: false},
                 {id: 3, name: 'Ада', username: '', order: '', verified: false, banned: false}];
  starBox.keys = [А, Б, ТЁЗКА];
  const at = ++markSeq;
  starBox.raw.forEach((row, i) => markSet(uidOf(starBox.keys[i]), row, at));
  starMap(); await тик();
  const sa = threadOf(А);
  итог['список STAR'] = [starBox.rows.map(x => [x.verified, x.banned]), sa.client, кадры.splice(0)];
  r = await ответ('/thread', {key: А, client: {id: 700005, ...бриф({verified: true, banned: true})}});
  applyClient(sa, r.client, sentAt.get(r)); await тик();
  итог['бан в STAR'] = [starBox.rows.map(x => [x.verified, x.banned]), вид(threadOf(Б)), кадры.splice(0)];
  // клиент: его переписка ни клиента, ни отметок не держит
  role = 'client'; marks.clear(); threads = []; tkeys.clear();
  const своя = threadOf(А, true);
  applyClient(своя, бриф({verified: true, banned: true}), 5);
  итог['клиент'] = ['client' in своя, marks.size, своя.name];
  console.log(JSON.stringify(итог));
})();
"""
ДА, БАН, НЕТ = [True, False, ""], [True, True, "Ограничен"], [False, False, ""]
ОТМЕТКИ_ИТОГ = {
    "очередь": [ДА, ДА, НЕТ, False, []],
    "бан": [БАН, БАН, НЕТ, 700005, ["очередь"]],
    "устаревший ответ": [БАН, БАН, 700005, []],
    "бан сняли": [ДА, ДА, НЕТ, ["очередь"]],
    "тёзка": [[[False, True, "Ограничен"], ДА, ["очередь"]], [НЕТ, ДА, ["очередь"]]],
    "открытый профиль": [True, True, ["профиль"], True],
    "отметки сменились у другого клиента": [True, [], True],
    "профиль ещё грузится": [False, [], True],
    "один кадр на ответ": [["чат"], БАН, НЕТ],
    "поиск": [[БАН, ДА, []], [НЕТ, ["чат"]]],
    "сервер без отметок": [False, False, "Ян"],
    "список STAR": [[[True, False], [True, False], [False, False]], {"verified": True, "banned": False}, []],
    "бан в STAR": [[[True, True], [True, True], [False, False]], БАН, ["список STAR"]],
    "клиент": [False, 0, "Ада"],
}
# Кто передаёт отметкам давность ответа и где они сбрасываются.
ОТМЕТКИ_ПРОВОДКА = (
    "   const at=sentAt.get(r)\n   const rows=(r.rows||[]).map(row=>staffRow(row,at))\n",       # очередь оператора
    " if(r.client)applyClient(t,r.client,sentAt.get(r))\n",                                      # переписка
    "       applyClient(t,c,0)\n",                                                               # поиск: давнее всего
    "     const at=++markSeq\n     const rows=await starSrc.list()\n",                           # список STAR: счёт до запроса
    "     rows.forEach((r,i)=>markSet(uidOf(starBox.keys[i]),r,at))\n     starMap()\n",          # список STAR
    " book.staffProfile?.drop();card=null;marks.clear()\n",                                      # выход оператора
    "drafts.clear();marks.clear()\n",                                                            # выход из раздела STAR
)


def _кусок(src, начало, конец):
    """Кусок текста от единственного начала до первого конца после него."""
    if src.count(начало) != 1:
        raise ValueError(f"кусок «{начало[:40]}» встречается {src.count(начало)} раз")
    i = src.index(начало)
    return src[i:src.index(конец, i) + len(конец)]


def _строка(src, начало):
    m = re.search(r"^" + re.escape(начало) + r".*$", src, re.M)
    if not m:
        raise ValueError("нет строки " + начало)
    return m.group(0)


def значок(eq, модуль, связка):
    """Значок на аватаре клиента: настоящий значок и настоящий источник списка STAR из сборки,
    настоящие функции связки — в node."""
    try:
        вид, ошибка = _в_node(ЗНАЧОК_JS.replace("/*ЗНАЧОК*/", _кусок(модуль, "const asAvatarStatus = (() => {", "\n})()\n")))
    except ValueError as e:
        вид, ошибка = None, str(e)
    if ошибка:
        eq("Е1 значок исполнился", ошибка, "")
        return
    eq("Е1 значок: «проверен» — синяя печать, «заблокирован» — красный круг, оба признака — один красный; "
       "рисуется только по «да» двух признаков — ни по заявке на проверку, ни по тексту, ни по непустому значению; "
       "клиенту без отметок аватар отдаётся как был, без обёртки и пустого места; значок — сосед аватара в одной обёртке",
       вид, ЗНАЧОК_ВИД)
    внутри, сам, очередь = (модуль.find(x) for x in ("window.AmbarSupport={mount:function(host,cfg){",
                                                     "const asAvatarStatus = (() => {", ЗНАЧОК_МЕСТА[0]))
    eq("Е2 аватар со значком — в пяти местах: строка очереди, шапка чата (со словами значка в подписи кнопки), "
       "миниатюра в меню, большой профиль, строка списка STAR; галочки у имени больше нет; значок объявлен один раз, "
       "внутри экрана поддержки и до первого места, где рисуется",
       (tuple(модуль.count(x) for x in ЗНАЧОК_МЕСТА), модуль.count("asAvatarStatus.wrap("),
        [x for x in ("as-id-check", "${badge}") if x in модуль], 0 <= внутри < сам < очередь),
       ((1,) * 6, 5, [], True))
    eq("Е3 открытый профиль или меню связка может нарисовать заново — тем же кадром, что после загрузки профиля, "
       "и не посреди его раскрытия", tuple(модуль.count(x) for x in ЗНАЧОК_ПРОФИЛЬ), (1, 1))
    try:
        ряды, ошибка = _в_node(СПИСОК_STAR_JS.replace("/*ИСТОЧНИК*/", _кусок(модуль, "const createStarSource=", "\n}\n")))
    except ValueError as e:
        ряды, ошибка = None, str(e)
    if ошибка:
        eq("Е4 источник списка STAR исполнился", ошибка, "")
        return
    eq("Е4 строка списка STAR несёт оба признака, как их прислал сервер; сервер их не прислал или прислал не «да/нет» — "
       "признак неизвестен, значка нет", ряды,
       [["Ада", True, False], ["Ада", False, True], ["Нил", "неизвестно", "неизвестно"], ["Ян", "неизвестно", "неизвестно"]])
    try:
        куски = "\n".join([_строка(связка, x) for x in ОТМЕТКИ_СТРОКИ] + [_функция(связка, x) for x in ОТМЕТКИ_ФУНКЦИИ])
        итог, ошибка = _в_node(ОТМЕТКИ_JS.replace("/*ФУНКЦИИ*/", куски))
    except ValueError as e:
        итог, ошибка = None, str(e)
    if ошибка:
        eq("Е5 отметки клиента в связке исполнились", ошибка, "")
        return

    def часть(*имена):
        return {k: итог.get(k) for k in имена}, {k: ОТМЕТКИ_ИТОГ[k] for k in имена}
    eq("Е5 строка очереди несёт отметки и у переписки, которую не открывали (клиент без номера аккаунта); бан доходит "
       "до всех переписок клиента — по номеру аккаунта: тёзка с тем же именем не тронут; экран рисуется заново",
       *часть("очередь", "бан"))
    eq("Е6 ответ, запрошенный раньше того, чьи отметки уже стоят, их не затирает — и на самой переписке остаются свежие",
       *часть("устаревший ответ"))
    eq("Е7 бан сняли — «не заблокирован» доходит до всех переписок; синий значок возвращается только проверенному",
       *часть("бан сняли", "тёзка"))
    eq("Е8 открытый профиль узнаёт о бане и рисуется заново; страница под ним — когда его закроют; из-за другого "
       "клиента и пока сам грузится — не рисуется", *часть("открытый профиль", "отметки сменились у другого клиента",
                                                           "профиль ещё грузится"))
    eq("Е9 отметки сменились сразу у двоих — экран рисуется один раз; поиск известного не затирает, а первый настоящий "
       "ответ его перекрывает; сервер без отметок ничего не ломает", *часть("один кадр на ответ", "поиск", "сервер без отметок"))
    eq("Е10 STAR: отметки — из строк списка; чат, который ещё не открывали, берёт их для шапки; бан из открытой "
       "переписки доходит до строк этого клиента и только до них", *часть("список STAR", "бан в STAR"))
    eq("Е11 клиенту отметки не достаются: его переписка не держит ни клиента, ни отметок", *часть("клиент"))
    eq("Е12 давность ответа отметкам передают очередь, переписка и список STAR; поиск — как самое давнее; "
       "выход из поддержки и из раздела STAR отметки стирает", tuple(связка.count(x) for x in ОТМЕТКИ_ПРОВОДКА), (1,) * 7)


ЗАПИСЬ_JS = r"""
/*ФУНКЦИИ*/
function мир(виды){
  const было = {остановлено: 0};
  const дорожка = {readyState: 'live', enabled: true, stop(){ было.остановлено++; }, addEventListener(){}, removeEventListener(){}};
  const поток = {getTracks: () => [дорожка], getAudioTracks: () => [дорожка], addEventListener(){}, removeEventListener(){}};
  class Рекордер {
    constructor(звук, настройки){ было.настройки = настройки; this.state = 'inactive'; this.mimeType = настройки.mimeType || ''; }
    static isTypeSupported(вид){ return виды.includes(вид); }
    start(кусок){ this.state = 'recording'; было.кусок = кусок; }
    stop(){ this.state = 'inactive'; }
  }
  Object.defineProperty(globalThis, 'navigator', {configurable: true,
    value: {mediaDevices: {getUserMedia: async просят => { было.просят = просят; return поток; }}}});
  globalThis.MediaRecorder = Рекордер;
  globalThis.document = {hidden: false, addEventListener(){}, removeEventListener(){}};
  return было;
}
async function запись(виды){
  const было = мир(виды), р = createSupportRecorder({});
  const идёт = await р.start();
  р.cancel();
  return [идёт, было.просят, было.настройки, было.кусок, было.остановлено];
}
(async () => {
  const итог = [
    await запись(['audio/webm;codecs=opus', 'audio/webm']),            // Chrome, андроид
    await запись(['audio/mp4;codecs=mp4a.40.2', 'audio/mp4']),         // айфон без webm
    await запись([]),                                                  // вид записи выбирает сам браузер
  ];
  const пределы = createSupportRecorder.toString().match(/const maxMs=(\d+), stopAt=maxMs-200, minMs=\d+, maxBytes=([\d*]+)/);
  console.log(JSON.stringify([итог, пределы ? [Number(пределы[1]), пределы[2].split('*').reduce((a, b) => a * Number(b), 1)] : null]));
})();
"""
МИКРОФОН = {"audio": {"channelCount": {"ideal": 1}, "echoCancellation": False, "noiseSuppression": False,
                      "autoGainControl": True}, "video": False}
ПОТОК = 128000
САМ_АЙФОН = 192000          # поток, который WebKit берёт сам, когда заказанный кодеку не подходит (44,1 кГц и выше)


def запись_голоса(eq, модуль, приём):
    """Чем модуль пишет голосовое: настоящая функция записи из сборки в node, микрофон и рекордер подставные."""
    try:
        (итог, пределы), ошибка = _в_node(ЗАПИСЬ_JS.replace("/*ФУНКЦИИ*/", _функция(модуль, "createSupportRecorder")))
    except (ValueError, TypeError) as e:
        итог, пределы, ошибка = None, None, str(e) or "нет функции записи"
    if ошибка:
        eq("А17 запись голоса исполнилась", ошибка[-300:], "")
        return
    eq("А17 голосовое пишется полным потоком и с чистого микрофона — без эхоподавления (на телефоне это режим звонка) "
       "и без шумоподавления; так и в webm, и в mp4, и когда вид записи выбирает сам браузер; микрофон после записи закрыт",
       итог,
       [[True, МИКРОФОН, {"audioBitsPerSecond": ПОТОК, "mimeType": "audio/webm;codecs=opus"}, 1000, 1],
        [True, МИКРОФОН, {"audioBitsPerSecond": ПОТОК, "mimeType": "audio/mp4;codecs=mp4a.40.2"}, 1000, 1],
        [True, МИКРОФОН, {"audioBitsPerSecond": ПОТОК}, 1000, 1]])
    # Самая длинная запись обязана пройти и предел самого модуля, и предел сервера — с запасом в
    # десятую часть на обёртку файла и на то, что поток гуляет. И при заказанном потоке, и при том,
    # который айфон берёт сам: иначе минутное голосовое с него не дошло бы вовсе.
    сервер = re.search(r"^MAX_BYTES = ([\d *]+)$", приём, re.M)
    длина = re.search(r"^MIN_MS, MAX_MS = \d+, ([\d_]+)$", приём, re.M)
    предел_сервера = eval(сервер.group(1), {"__builtins__": {}}) if сервер else 0      # только числа и «*»
    заказано = (итог[0][2] or {}).get("audioBitsPerSecond", 0)

    def проходит(поток):
        байт = поток // 8 * (пределы or [0])[0] // 1000 * 11 // 10
        return bool(пределы) and 0 < байт < min(пределы[1], предел_сервера)
    eq("А18 самая длинная запись проходит предел модуля и предел сервера с запасом — и при заказанном потоке, "
       "и при том, который айфон берёт сам; длина записи у модуля и у сервера одна",
       (пределы and пределы[0], int(длина.group(1).replace("_", "")) if длина else 0, проходит(заказано), проходит(САМ_АЙФОН)),
       (60000, 60000, True, True))


# ── В. STAR: связка раздела в node ──────────────────────────────────────────
def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m:
        raise ValueError("нет функции " + имя)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    if первая.rstrip().endswith("}"):
        return первая
    return s[:s.index("\n}\n") + 2]


ФУНКЦИИ = ("chatsShown", "chatsUi", "chatsRetry", "chatsEnter", "chatsRoute", "openChats", "chatsClose",
           "chatsLeave", "chatsWatch", "openDetail", "_alertClickTarget")

JS = r"""
globalThis.window = globalThis;
const LOG = [], ИТОГ = {};
const эл = {};
function узел(id, классы){
  const set = new Set(классы || []);
  return эл[id] = {id, innerHTML: '', style: {}, scrollTop: 0, _set: set,
    classList: {contains: c => set.has(c), add: c => set.add(c), remove: c => set.delete(c)}};
}
const СТРАНИЦЫ = ['overview', 'money', 'people', 'more', 'support'].map(p => узел('pg-' + p, ['page']));
эл['pg-overview']._set.add('active');
узел('chatsUI'); узел('dtTitle'); узел('dtBody'); узел('dtFoot'); узел('dtBack');
const dtOv = узел('dtOverlay');
const СКРИПТЫ = [];
const document = {
  getElementById: id => эл[id] || null,
  querySelector: sel => sel === '.page.active' ? (СТРАНИЦЫ.find(p => p._set.has('active')) || null) : null,
  createElement: tag => ({tag}),
  head: {appendChild: s => { СКРИПТЫ.push(s); }},
};
const активная = () => ((СТРАНИЦЫ.find(p => p._set.has('active')) || {}).id || '').slice(3);
function navTo(pg){ LOG.push('navTo:' + pg); СТРАНИЦЫ.forEach(p => p._set.delete('active')); эл['pg-' + pg]._set.add('active'); }
function _navSave(){ LOG.push('navSave'); }
function closeSet(){ LOG.push('closeSet'); }
function closeDetail(){ LOG.push('closeDetail'); dtOv._set.delete('show'); _dtCurrent = null; _dtStack = []; }
function closeAlerts(){ LOG.push('closeAlerts'); }
function switchPage(pg){ LOG.push('switchPage:' + pg); СТРАНИЦЫ.forEach(p => p._set.delete('active')); эл['pg-' + pg]._set.add('active'); }
function loadFail(act){ return '<сбой ' + act + '>'; }
function applyCurrency(){}
function audReportOpen(){ LOG.push('audit'); }
function IC(){ return ''; }
const console = {warn(){ LOG.push('warn'); }, error(){ LOG.push('error'); }, log(){}};
var HIDE = false;
let _dtStack = [], _dtCurrent = null;
const DETAIL = {order: id => ({title: 'Заказ ' + id, body: '', foot: ''}), alert: id => ({title: 'Событие', body: '', foot: ''}),
                customer: id => ({title: 'Клиент', body: '', foot: ''})};
const ownerApi = {AMBAR_API: 'https://api.test'};
globalThis.Telegram = {WebApp: {initData: 'ПОДПИСЬ', HapticFeedback: {selectionChanged(){}, impactOccurred(){}}}};
globalThis._alertDetailMap = {};
const ЭКРАНЫ = [];
function модуль(){
  return {mount(host, cfg){
    const ui = {host, cfg, calls: [],
      open(a){ this.calls.push(a === undefined ? 'open' : 'open:' + JSON.stringify(a)); },
      close(){ this.calls.push('close'); }, back(){ return false; }};
    ЭКРАНЫ.push(ui); return ui; }};
}
globalThis.AmbarSupport = модуль();

/*КУСКИ*/

const ui = () => ЭКРАНЫ[ЭКРАНЫ.length - 1];
const после = f => { const было = LOG.length, прежний = ui(), зв = прежний ? прежний.calls.length : 0; f();
  // экран мог смениться (повторная загрузка модуля): у нового все вызовы — новые
  return {log: LOG.slice(было), calls: ui() ? ui().calls.slice(ui() === прежний ? зв : 0) : [], pg: активная(), from: CHATS.from, want: CHATS.want}; };

// 1. вход по плитке
ИТОГ.плитка = после(() => openChats());
ИТОГ.экранов = ЭКРАНЫ.length;
const cfg = ui().cfg;
ИТОГ.настройка = {role: cfg.role, base: cfg.base, lang: cfg.lang?.(), headers: cfg.headers?.(), back: cfg.backButton,
  host: ui().host === эл.chatsUI, keys: Object.keys(cfg).sort(), allowed: cfg.authorized?.()};
// 2. по ключу и по номеру заказа — уже находясь в разделе
ИТОГ.ключ = после(() => openDetail('support:700001_general'));
ИТОГ.заказ = после(() => openDetail('support:order-AMB48931M1B'));
ИТОГ.список = после(() => openDetail('support:list'));
ИТОГ.стопка = {stack: _dtStack.length, cur: _dtCurrent, show: dtOv._set.has('show'), экранов: ЭКРАНЫ.length};
// 3. карточка заказа из чата — обычная карточка поверх, чат на месте
ИТОГ.карточка = после(() => cfg.onOrder?.('AMB48931M1B'));
ИТОГ.карточка.cur = _dtCurrent; ИТОГ.карточка.show = dtOv._set.has('show');
// 4. открыта карточка — вход в «Чаты» её закрывает
ИТОГ.поверх = после(() => openDetail('support:700002_general'));
ИТОГ.поверх.show = dtOv._set.has('show');
// 5. права: штора и чужая страница
HIDE = true; ИТОГ.штора_права = cfg.authorized?.(); HIDE = false;
// 6. уход: назад туда, откуда пришли; раздел закрыт
ИТОГ.уход = после(() => cfg.onExit?.());
ИТОГ.чужая_права = cfg.authorized?.();
ИТОГ.сторож_ушли = после(() => chatsWatch());
// 7. вход с «Клиентов» → второй вход изнутри «откуда» не трогает → выход на «Клиентов», потом — на «Обзор»
switchPage('people');
ИТОГ.с_клиентов = после(() => openChats());
ИТОГ.изнутри = после(() => openDetail('support:700001_general'));
ИТОГ.сторож_внутри = после(() => chatsWatch());
ИТОГ.выход1 = после(() => chatsLeave());
navTo('support'); CHATS.from = '';
ИТОГ.выход2 = после(() => chatsLeave());
// 8. штора: вход не открывается, закрытие зовёт модуль
HIDE = true;
ИТОГ.штора = после(() => openChats());
ИТОГ.штора_ключ = после(() => openDetail('support:700001_general'));
HIDE = false;
ИТОГ.закрыть = после(() => chatsClose());
// 9. уведомления поддержки
const цель = (n, текст) => после(() => _alertClickTarget(n, текст || n.text || '', '', '')());
ИТОГ.ув_ключ = цель({event_key: 'support.new', text: 'Новое обращение', meta: {conv_key: '700003_AMB48213K7F', order_id: 'AMB48213K7F'}});
ИТОГ.ув_метка = цель({event_key: 'support.reply', text: 'Ответ', meta: {order_id: '#AMB48931M1B'}});
ИТОГ.ув_текст = цель({event_key: 'support.new', text: 'Вопрос по заказу…'}, 'Вопрос по заказу #AMB48931M1B от Сергея');
ИТОГ.ув_пусто = цель({event_key: 'support.noreply', text: 'Клиент ждёт ответа'});
ИТОГ.ув_мусор = цель({event_key: 'support.new', text: 'Вопрос', meta: {order_id: 'не номер'}});
ИТОГ.ув_заказ = после(() => { switchPage('overview'); _alertClickTarget({event_key: 'order.new', text: 'Новый заказ #AMB48213'}, '', '', '')(); });
ИТОГ.ув_заказ.cur = _dtCurrent;
closeDetail();
// 10. модуль не загрузился: картинка сбоя, повтор, после загрузки — туда же, куда шли
CHATS.ui = null; delete globalThis.AmbarSupport; switchPage('overview');
const было = ЭКРАНЫ.length;
ИТОГ.нет_модуля = после(() => openDetail('support:700001_general'));
ИТОГ.нет_модуля.html = эл.chatsUI.innerHTML; ИТОГ.нет_модуля.экранов = ЭКРАНЫ.length - было;
chatsRetry();
const s = СКРИПТЫ[СКРИПТЫ.length - 1];
ИТОГ.повтор = {tag: s.tag, src: String(s.src).replace(/\d+$/, 'N'), onerror: s.onerror === s.onload};
globalThis.AmbarSupport = модуль();
ИТОГ.загрузился = после(() => s.onload());
ИТОГ.загрузился.html = эл.chatsUI.innerHTML; ИТОГ.загрузился.экранов = ЭКРАНЫ.length - было;
// ушли со страницы, пока скрипт ехал: ничего не открывается
CHATS.ui = null; switchPage('money');
ИТОГ.загрузился_мимо = после(() => s.onload());
ИТОГ.загрузился_мимо.экранов = ЭКРАНЫ.length - было;

process.stdout.write(JSON.stringify(ИТОГ));
"""


def исполнить(st):
    """→ (что вышло, ошибка)."""
    try:
        m = re.search(r"^var CHATS = \{.*?\};$", st, re.M)
        if not m:
            raise ValueError("нет CHATS")
        код = JS.replace("/*КУСКИ*/", m.group(0) + "\n" + "\n".join(_функция(st, f) for f in ФУНКЦИИ))
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(код)
        r = subprocess.run(["node", f], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return None, r.stderr[-700:]
    return json.loads(r.stdout), ""


def раздел_star(o, eq):
    eq("В1 плитка: страница «Чаты», место запомнено, модуль открыт списком",
       (o["плитка"]["log"], o["плитка"]["calls"], o["плитка"]["pg"], o["плитка"]["from"], o["экранов"]),
       (["closeSet", "navTo:support", "navSave"], ["open"], "support", "overview", 1))
    н = o["настройка"]
    eq("В2 модуль открыт владельцем: роль STAR, адрес и подпись — как у остальных запросов STAR, кнопкой «назад» телеграма не владеет",
       (н["role"], н["base"], н["lang"], н["headers"], н["back"], н["host"], н["allowed"]),
       ("star", "https://api.test", "ru", {"Authorization": "tma ПОДПИСЬ"}, False, True, True))
    eq("В3 у STAR нет ни имени оператора, ни карточки клиента оператора — только выход, заказ и права",
       н["keys"], ["authorized", "backButton", "base", "headers", "lang", "onExit", "onOrder", "role"])
    eq("В4 «support:<ключ>» — сразу переписка; экран тот же, страница та же, «откуда» прежнее",
       (o["ключ"]["calls"], o["ключ"]["log"], o["ключ"]["from"]), (['open:{"key":"700001_general"}'], ["closeSet"], "overview"))
    eq("В5 «support:order-<номер>» — переписка заказа", o["заказ"]["calls"], ['open:{"order":"AMB48931M1B"}'])
    eq("В6 «support:list» — список", o["список"]["calls"], ["open"])
    eq("В7 поддержка в стопку карточек не попадает", o["стопка"], {"stack": 0, "cur": None, "show": False, "экранов": 1})
    eq("В8 «Открыть заказ» из чата — обычная карточка поверх; модуль не тронут, страница та же",
       (o["карточка"]["cur"], o["карточка"]["show"], o["карточка"]["calls"], o["карточка"]["pg"]),
       ("order:AMB48931M1B", True, [], "support"))
    eq("В9 вход в чат при открытой карточке её закрывает",
       (o["поверх"]["log"], o["поверх"]["show"], o["поверх"]["calls"]),
       (["closeSet", "closeDetail"], False, ['open:{"key":"700002_general"}']))
    eq("В10 под шторой и вне своей страницы модулю запросы запрещены", (o["штора_права"], o["чужая_права"]), (False, False))
    eq("В11 выход из раздела — туда, откуда пришли; ушли — модуль закрыт",
       (o["уход"]["log"], o["уход"]["pg"], o["уход"]["from"], o["сторож_ушли"]["calls"]),
       (["switchPage:overview"], "overview", "", ["close"]))
    eq("В12 «откуда» запоминается один раз на вход: переход внутри раздела его не меняет",
       (o["с_клиентов"]["from"], o["изнутри"]["from"], o["изнутри"]["log"], o["сторож_внутри"]["calls"]),
       ("people", "people", ["closeSet"], []))
    eq("В13 выход — на «Клиентов»; откуда пришли, неизвестно — на «Обзор»",
       (o["выход1"]["log"], o["выход1"]["from"], o["выход2"]["log"]), (["switchPage:people"], "", ["switchPage:overview"]))
    eq("В14 под шторой раздел не открывается ни плиткой, ни по ключу",
       (o["штора"]["log"], o["штора"]["calls"], o["штора"]["pg"], o["штора_ключ"]["log"], o["штора_ключ"]["calls"]),
       ([], [], "overview", [], []))
    eq("В15 закрытие раздела зовёт модуль", o["закрыть"]["calls"], ["close"])
    eq("В16 уведомление с ключом переписки — она сама; лента событий сначала закрывается",
       (o["ув_ключ"]["log"][:1], o["ув_ключ"]["calls"], o["ув_ключ"]["pg"]),
       (["closeAlerts"], ['open:{"key":"700003_AMB48213K7F"}'], "support"))
    eq("В17 прежнее уведомление: номер заказа из метки и из текста — целиком, с буквами; лента событий закрыта",
       (o["ув_метка"]["calls"], o["ув_текст"]["calls"], o["ув_метка"]["log"][:1], o["ув_текст"]["log"][:1]),
       (['open:{"order":"AMB48931M1B"}'], ['open:{"order":"AMB48931M1B"}'], ["closeAlerts"], ["closeAlerts"]))
    eq("В18 привязки нет или в метке не номер — список чатов",
       (o["ув_пусто"]["calls"], o["ув_мусор"]["calls"], o["ув_пусто"]["log"][:1]), (["open"], ["open"], ["closeAlerts"]))
    eq("В19 уведомление не о поддержке идёт прежней дорогой — в карточку",
       (o["ув_заказ"]["cur"], o["ув_заказ"]["calls"], o["ув_заказ"]["pg"]), ("order:AMB48213", [], "overview"))
    eq("В20 модуль не загрузился: картинка «Не удалось загрузить» с повтором, страница открыта, падения нет",
       (o["нет_модуля"]["html"], o["нет_модуля"]["pg"], o["нет_модуля"]["экранов"], o["нет_модуля"]["want"]),
       ("<сбой chatsRetry()>", "support", 0, "700001_general"))
    eq("В21 повтор грузит тот же скрипт заново, мимо памяти браузера; сбой и успех ведут в одно место",
       o["повтор"], {"tag": "script", "src": "/vendor/ambar-support.js?v=5&r=N", "onerror": True})
    eq("В22 загрузился — открылась та переписка, к которой шли; картинки сбоя нет",
       (o["загрузился"]["calls"], o["загрузился"]["html"], o["загрузился"]["экранов"]),
       (['open:{"key":"700001_general"}'], "", 1))
    eq("В23 ушли со страницы, пока скрипт ехал, — ничего не открывается",
       (o["загрузился_мимо"]["calls"], o["загрузился_мимо"]["экранов"], o["загрузился_мимо"]["pg"]), ([], 1, "money"))


# ── Г. клиент и оператор: связка в node ─────────────────────────────────────
ОБЩЕЕ_JS = r"""
globalThis.window = globalThis;
const LOG = [], ИТОГ = {}, узлы = {}, СКРИПТЫ = [], ЭКРАНЫ = [];
function узел(id){
  const set = new Set();
  const u = {id, innerHTML: '', hidden: true, style: {display: 'none'}, _set: set, _слуш: {},
    classList: {add: c => set.add(c), remove: c => set.delete(c), contains: c => set.has(c),
                toggle: (c, on) => { on ? set.add(c) : set.delete(c); }},
    addEventListener(t, f){ u._слуш[t] = f; }};
  return узлы[id] = u;
}
const document = {createElement: tag => ({tag}), head: {appendChild: s => { СКРИПТЫ.push(s); }}};
function модуль(){
  return {mount(host, cfg){
    const ui = {host, cfg, calls: [], open(a){ this.calls.push('open:' + JSON.stringify(a)); },
      close(){ this.calls.push('close'); }, compose(){ this.calls.push('compose'); }, shown(){ return true; }};
    ЭКРАНЫ.push(ui); return ui; }};
}
const ui = () => ЭКРАНЫ[ЭКРАНЫ.length - 1];
const после = f => { const было = LOG.length, прежний = ui(), зв = прежний ? прежний.calls.length : 0; f();
  return {log: LOG.slice(было), calls: ui() ? ui().calls.slice(ui() === прежний ? зв : 0) : [], экранов: ЭКРАНЫ.length}; };
"""

КЛИЕНТ_JS = ОБЩЕЕ_JS + r"""
['support-overlay', 'hdr-support-dot'].forEach(узел);
const el = id => узлы[id] || null;
let tg = {initData: 'ПОДПИСЬ', initDataUnsafe: {user: {id: 700001}}};
const AMBAR_API = 'https://api.test';
let lang = 'ru';
let orders = [{order_id: 'AMB-1', total: 310}], _aobOrders = [{order_id: 'AMB-2', total: 120}];
function showToast(t){ LOG.push('toast:' + t); }
const haptic = {select(){}};
function _bgSupportPoll(){ LOG.push('poll'); }

/*КУСКИ*/

const экран = узлы['support-overlay'], точка = узлы['hdr-support-dot'];
const вид = () => ({hidden: экран.hidden, show: экран._set.has('show')});
ИТОГ.нет_модуля = Object.assign(после(() => openSupportChat('general')), вид());
globalThis.AmbarSupport = модуль();
ИТОГ.общий = Object.assign(после(() => openSupportChat('general')), вид());
ИТОГ.заказ = после(() => openSupportChat('AMB-1'));
ИТОГ.пусто = после(() => openSupportChat());
const cfg = ui().cfg;
ИТОГ.настройка = {role: cfg.role, base: cfg.base, headers: cfg.headers?.(), keys: Object.keys(cfg).sort(), host: ui().host === экран,
  lang: [cfg.lang?.(), (lang = 'en', cfg.lang?.())], суммы: [cfg.order?.('AMB-1'), cfg.order?.('AMB-2'), cfg.order?.('AMB-9')]};
lang = 'ru';
cfg.onUnread?.(2); ИТОГ.значок = [точка.style.display]; cfg.onUnread?.(0); ИТОГ.значок.push(точка.style.display);
ИТОГ.выход = Object.assign(после(() => cfg.onExit?.()), вид());
ИТОГ.выход_ещё = после(() => closeSupportChat());
tg = {initData: '', initDataUnsafe: {}};
ИТОГ.без_телеграма = Object.assign(после(() => openSupportChat('general')), вид());
process.stdout.write(JSON.stringify(ИТОГ));
"""

ОПЕРАТОР_JS = ОБЩЕЕ_JS + r"""
['supUI', 'supOv', 'supBody'].forEach(узел);
const $ = id => узлы[id];
const localStorage = {_v: {}, getItem(k){ return this._v[k] ?? null; }};
globalThis.Telegram = {WebApp: {initData: 'ПОДПИСЬ'}};
const opApi = {AMBAR_API: 'https://api.test'};
let curOp = 'Олеся', PANIC = false;
function supMode(chat){ LOG.push('mode:' + !!chat); }
function supBadge(){ LOG.push('badge:' + SUP.waiting); }
function supOpen(){ LOG.push('supOpen'); $('supOv').classList.add('show'); }
function supTab(t){ LOG.push('tab:' + t); SUP_TAB = t; }
function supClose(){ LOG.push('supClose'); }
function openOrder(id){ LOG.push('order:' + id); }
function openCust(id){ LOG.push('cust:' + id); }
function loadFail(act){ return '<сбой ' + act + '>'; }

/*КУСКИ*/

const место = узлы.supUI;
ИТОГ.нет_модуля = Object.assign(после(() => supUiOpen()), {html: место.innerHTML});
supUiRetry();
const s = СКРИПТЫ[СКРИПТЫ.length - 1];
ИТОГ.повтор = {tag: s.tag, src: String(s.src).replace(/\d+$/, 'N')};
globalThis.AmbarSupport = модуль();
ИТОГ.загрузился_закрыто = Object.assign(после(() => s.onload()), {html: место.innerHTML});
$('supOv').classList.add('show');
ИТОГ.загрузился = Object.assign(после(() => s.onload()), {html: место.innerHTML});
const cfg = ui().cfg;
let остановлено = 0;
место._слуш.focusin && место._слуш.focusin({stopPropagation(){ остановлено++; }});
ИТОГ.настройка = {role: cfg.role, base: cfg.base, lang: cfg.lang?.(), back: cfg.backButton, keys: Object.keys(cfg).sort(),
  host: ui().host === место, фокус: остановлено,
  имя: [cfg.me?.(), (curOp = 'Жанна', cfg.me?.())], замок: [cfg.authorized?.(), (PANIC = true, cfg.authorized?.())],
  headers: [cfg.headers?.(), (localStorage._v.pos_test = '1', cfg.headers?.())]};
PANIC = false;
ИТОГ.телефон_чат = после(() => cfg.onState?.({chat: true, wide: false, counts: {waiting: 3}}));
ИТОГ.планшет_чат = после(() => cfg.onState?.({chat: true, wide: true}));
ИТОГ.список = после(() => cfg.onState?.({chat: false, wide: false, counts: {waiting: 0}}));
ИТОГ.ещё_раз = после(() => supUiOpen());
$('supOv').classList.remove('show'); SUP_TAB = 'drivers';
ИТОГ.из_ленты = после(() => supThread('700001_AMB-1'));
ИТОГ.из_ленты_пусто = после(() => supThread(''));
ИТОГ.из_карточки = после(() => supStart(700002));
ИТОГ.написать = после(() => supNew());
ИТОГ.карточки = после(() => { cfg.onOrder?.('AMB-1'); cfg.onClient?.('700001_general'); cfg.onClient?.('мусор'); });
ИТОГ.выход = после(() => cfg.onExit?.());
ИТОГ.закрыть = после(() => supUiClose());
process.stdout.write(JSON.stringify(ИТОГ));
"""

ФУНКЦИИ_КЛИЕНТА = ("_supMount", "openSupportChat", "closeSupportChat", "_supBadge")
ФУНКЦИИ_ОПЕРАТОРА = ("supHeaders", "supUi", "supUiRetry", "supState", "supUiOpen", "supUiClose", "supThread", "supNew", "supStart")


def _в_node(код):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(код)
        r = subprocess.run(["node", f], capture_output=True, text=True, timeout=60)
    if r.returncode:
        return None, r.stderr[-700:]
    return json.loads(r.stdout), ""


def исполнить_клиента(кл):
    try:
        m = re.search(r"^let _supUI=null,_supOpen=false;$", кл, re.M)
        if not m:
            raise ValueError("нет _supUI")
        куски = m.group(0) + "\n" + "\n".join(_функция(кл, f) for f in ФУНКЦИИ_КЛИЕНТА)
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    return _в_node(КЛИЕНТ_JS.replace("/*КУСКИ*/", куски))


def исполнить_оператора(оп):
    try:
        a = re.search(r"^let SUP=\{waiting:0\}, supTimer=null, _supUI=null;$", оп, re.M)
        b = re.search(r"^let SUP_TAB = 'clients', DRV_CHATS = null, _drvListHtml='';$", оп, re.M)
        if not a or not b:
            raise ValueError("нет SUP")
        куски = a.group(0) + "\n" + b.group(0) + "\n" + "\n".join(_функция(оп, f) for f in ФУНКЦИИ_ОПЕРАТОРА)
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    return _в_node(ОПЕРАТОР_JS.replace("/*КУСКИ*/", куски))


def связка_клиента(o, eq):
    eq("Г1 клиент: модуль не загрузился — сказано словами, экран не открыт",
       (o["нет_модуля"]["log"], o["нет_модуля"]["hidden"], o["нет_модуля"]["show"], o["нет_модуля"]["экранов"]),
       (["toast:Не удалось открыть поддержку"], True, False, 0))
    eq("Г2 клиент: «Поддержка» — экран показан, открыт общий вопрос",
       (o["общий"]["calls"], o["общий"]["hidden"], o["общий"]["show"], o["общий"]["экранов"]),
       (['open:{"order":""}'], False, True, 1))
    eq("Г3 клиент: из заказа — его переписка; без номера — общий вопрос; экран один на всё время",
       (o["заказ"]["calls"], o["пусто"]["calls"], o["пусто"]["экранов"]), (['open:{"order":"AMB-1"}'], ['open:{"order":""}'], 1))
    н = o["настройка"]
    eq("Г4 клиент: своя роль, подпись запроса, язык — тот, что сейчас; сумма заказа — из заказов, которые страница знает",
       (н["role"], н["base"], н["headers"], н["host"], н["lang"], н["суммы"]),
       ("client", "https://api.test", {"Authorization": "tma ПОДПИСЬ"}, True, ["ru", "en"], [{"total": 310}, {"total": 120}, {}]))
    eq("Г5 клиент: ни имени оператора, ни служебных входов модулю не передано",
       н["keys"], ["base", "headers", "lang", "onExit", "onUnread", "order", "role"])
    eq("Г6 клиент: точка на кнопке в шапке — пока есть непрочитанный ответ", o["значок"], ["", "none"])
    eq("Г7 клиент: выход закрывает модуль, прячет экран и сразу сверяет значок; второй раз — ничего",
       (o["выход"]["calls"], o["выход"]["log"], o["выход"]["hidden"], o["выход"]["show"], o["выход_ещё"]["calls"], o["выход_ещё"]["log"]),
       (["close"], ["poll"], True, False, [], []))
    eq("Г8 клиент: без телеграма экран не открывается", (o["без_телеграма"]["log"], o["без_телеграма"]["calls"], o["без_телеграма"]["hidden"]),
       (["toast:No Telegram context"], [], True))


def связка_оператора(o, eq):
    eq("Г9 оператор: модуль не загрузился — картинка сбоя с повтором, а не пустое место",
       (o["нет_модуля"]["html"], o["нет_модуля"]["экранов"], o["повтор"]), ("<сбой supUiRetry()>", 0, {"tag": "script", "src": "/vendor/ambar-support.js?v=5&r=N"}))
    eq("Г10 оператор: загрузился при закрытом окне — картинка убрана, экран не открыт; при открытом — очередь",
       (o["загрузился_закрыто"]["html"], o["загрузился_закрыто"]["экранов"], o["загрузился"]["calls"], o["загрузился"]["экранов"]),
       ("", 0, ["open:{}"], 1))
    н = o["настройка"]
    eq("Г11 оператор: своя роль, кнопкой «назад» телеграма не владеет, поле ответа не двигает страницу под окном",
       (н["role"], н["base"], н["lang"], н["back"], н["host"], н["фокус"]), ("op", "https://api.test", "ru", False, True, 1))
    eq("Г12 оператор: имя — того, кто за панелью сейчас; запертая панель модулю запросы запрещает",
       (н["имя"], н["замок"]), (["Олеся", "Жанна"], [True, False]))
    eq("Г13 оператор: подпись запроса и тестовый режим — как у остальной панели",
       н["headers"], [{"Authorization": "tma ПОДПИСЬ"}, {"Authorization": "tma ПОДПИСЬ", "X-Ambar-Test": "1"}])
    eq("Г14 оператор: модулю переданы очередь, выход, карточки заказа и клиента",
       н["keys"], ["authorized", "backButton", "base", "headers", "lang", "me", "onClient", "onExit", "onOrder", "onState", "role"])
    eq("Г15 оператор: в переписке на телефоне шапка окна прячется, на планшете — нет; число ждущих идёт на значок",
       (o["телефон_чат"]["log"], o["планшет_чат"]["log"], o["список"]["log"]),
       (["mode:true", "badge:3"], ["mode:false"], ["mode:false", "badge:0"]))
    eq("Г16 оператор: экран один — второе открытие его не создаёт заново", (o["ещё_раз"]["экранов"], o["ещё_раз"]["calls"]), (1, ["open:{}"]))
    eq("Г17 оператор: переписка из ленты событий — окно открыто, вкладка «Клиенты», нужный ключ; без ключа — ничего",
       (o["из_ленты"]["log"], o["из_ленты"]["calls"], o["из_ленты_пусто"]["log"], o["из_ленты_пусто"]["calls"]),
       (["supOpen", "tab:clients"], ['open:{"key":"700001_AMB-1"}'], [], []))
    eq("Г18 оператор: «Написать» из карточки клиента — его общий вопрос; «Написать клиенту» — поиск модуля",
       (o["из_карточки"]["calls"], o["написать"]["calls"]), (['open:{"key":"700002_general"}'], ["compose"]))
    eq("Г19 оператор: заказ и клиент из переписки открываются карточками панели; ключ без номера — ничем",
       o["карточки"]["log"], ["order:AMB-1", "cust:700001"])
    eq("Г20 оператор: выход из модуля закрывает окно; закрытие окна закрывает модуль и возвращает шапку",
       (o["выход"]["log"], o["закрыть"]["calls"], o["закрыть"]["log"]), (["supClose"], ["close"], ["mode:false"]))


# ── Д. порчи ────────────────────────────────────────────────────────────────
ПОРЧИ = [
    ("клиент открыт ролью оператора", "клиент", "AmbarSupport.mount(el('support-overlay'),{role:'client',", "AmbarSupport.mount(el('support-overlay'),{role:'op',"),
    ("клиент: заказ открывает общий вопрос", "клиент", "_supUI.open({order:orderId&&orderId!=='general'?String(orderId):''});", "_supUI.open({order:''});"),
    ("клиент: значок с экрана не доходит", "клиент", "onUnread:n=>_supBadge(n)});", "});"),
    ("клиент: скрипт другой версии", "клиент", '<script src="/vendor/ambar-support.js?v=5"></script>', '<script src="/vendor/ambar-support.js?v=6"></script>'),
    ("клиент: выход не прячет экран", "клиент", "  host.classList.remove('show');host.hidden=true;\n  _bgSupportPoll();", "  host.classList.remove('show');\n  _bgSupportPoll();"),
    ("клиент: второй выход снова закрывает модуль", "клиент", "function closeSupportChat(){\n  if(!_supOpen)return;", "function closeSupportChat(){"),
    ("клиент: сумма заказа — только из списка заказов", "клиент", "const o=orders.find(x=>x.order_id===id)||_aobOrders.find(x=>x.order_id===id);return o?{total:o.total}:{};", "const o=orders.find(x=>x.order_id===id);return o?{total:o.total}:{};"),
    ("клиент: модуль не загрузился — молча", "клиент", "  if(!_supMount()){showToast(lang==='ru'?'Не удалось открыть поддержку':'Couldn’t open support','err');return;}", "  if(!_supMount()){return;}"),
    ("клиент: после выхода значок не сверяется", "клиент", "  host.classList.remove('show');host.hidden=true;\n  _bgSupportPoll();", "  host.classList.remove('show');host.hidden=true;"),
    ("клиент: язык застыл на момент открытия", "клиент", "{role:'client',base:AMBAR_API,lang:()=>lang,", "{role:'client',base:AMBAR_API,lang:(l=>()=>l)(lang),"),
    ("клиент: низ экрана — только отступ браузера, в телеграме нулевой", "стили", "--as-bottom:max(var(--safe-bottom,0px),var(--support-bottom,0px))}\n.as-host-client.as-typing", "--as-bottom:var(--safe-bottom,0px)}\n.as-host-client.as-typing"),
    ("клиент: отступ низа остаётся и над клавиатурой", "стили", ".as-host-client.as-kb{--as-bottom:0px}\n", ""),
    ("клиент: замер телеграма ставится не на место экрана", "связка", "bridge=mountAmbarSupport({container:host,", "bridge=mountAmbarSupport({container:document.body,"),
    ("голос снова пишется потоком 24 кбит/с", "модуль",
     "const config={audioBitsPerSecond:128000}", "const config={audioBitsPerSecond:24000}"),
    ("микрофон снова в режиме звонка — эхоподавление включено", "модуль", "echoCancellation:false,", "echoCancellation:true,"),
    ("шумоподавление снова включено", "модуль", "noiseSuppression:false,", "noiseSuppression:true,"),
    ("громкость записи не выравнивается", "модуль", ",autoGainControl:true", ""),
    ("минута записи не проходит предел самого модуля", "модуль", "maxBytes=2*1024*1024", "maxBytes=512*1024"),
    ("минута записи не проходит предел сервера", "приём", "MAX_BYTES = 2 * 1024 * 1024", "MAX_BYTES = 1000 * 1000"),
    ("минута записи на собственном потоке айфона не проходит предел сервера", "приём",
     "MAX_BYTES = 2 * 1024 * 1024", "MAX_BYTES = 1500 * 1000"),
    ("сервер принимает запись длиннее, чем пишет модуль", "приём", "MIN_MS, MAX_MS = 600, 60_000", "MIN_MS, MAX_MS = 600, 90_000"),
    ("строка очереди не передаёт длину голосового — в очереди «0:00»", "связка",
     "by:r.last_by,mine:r.last_mine,duration_ms:r.last_duration_ms})", "by:r.last_by,mine:r.last_mine})"),
    ("клавиатуру, сжавшую само окно, модуль не видит — так в телеграме на телефоне", "связка",
     "host.classList.toggle('as-kb',keyboard.tall-seen>120)", "host.classList.toggle('as-kb',!!v&&window.innerHeight-seen>120)"),
    ("после поворота экрана высота окна меряется от прежней", "связка",
     "if(keyboard.wide!==wide){keyboard.wide=wide;keyboard.tall=0}", "if(keyboard.wide!==wide){keyboard.wide=wide}"),
    ("увеличение страницы пальцами принято за клавиатуру", "связка", " if(v&&Math.abs(v.scale-1)>.01)return\n const wide=", " const wide="),
    ("мелкая смена высоты окна принята за клавиатуру", "связка", "keyboard.tall-seen>120)", "keyboard.tall-seen>60)"),
    ("сжатие самого окна модуль не слушает", "связка", " window.addEventListener('resize',keyboard)\n", ""),
    ("уходя, модуль оставляет слушателя окна", "связка", "   window.removeEventListener('resize',keyboard)\n", ""),
    ("клиент: место экрана снова сжимается под клавиатуру — под ним виден каталог, и он нажимается", "стили",
     ".as-host-client{position:fixed;top:0;right:0;bottom:0;left:0;z-index:300;",
     ".as-host-client{position:fixed;left:0;right:0;top:0;height:var(--support-height,100dvh);z-index:300;"),
    ("клиент: место экрана сдвигается вместе с видимой частью окна — страница видна сверху", "стили",
     "background:#0f0f1b;overflow:hidden;\n --as-pad", "background:#0f0f1b;overflow:hidden;transform:translateY(var(--support-offset,0px));\n --as-pad"),
    ("клиент: место экрана прозрачное — страница видна сквозь него", "стили",
     "z-index:300;background:#0f0f1b;overflow:hidden;", "z-index:300;overflow:hidden;"),
    ("клиент: экран по замеру всегда, а не только пока печатают, — без фокуса он остаётся коротким", "стили",
     ".as-host-client.as-typing,.as-host-client.as-sheet{--as-h:var(--support-height,100%)}", ".as-host-client.as-kb,.as-host-client:not(.as-kb){--as-h:var(--support-height,100%)}"),
    ("клиент: над клавиатурой экран остаётся во всё окно — поле под клавиатурой", "стили",
     ".as-host-client.as-typing,.as-host-client.as-sheet{--as-h:var(--support-height,100%)}\n", ""),
    ("клиент: в недоразвёрнутой шторке экран во всё окно — поле за краем", "стили",
     ".as-host-client.as-typing,.as-host-client.as-sheet{--as-h:", ".as-host-client.as-typing{--as-h:"),
    ("клиент: экран не идёт за видимой частью окна, когда её сдвинула клавиатура", "стили",
     ".as-host-client.as-typing #as-support,.as-host-client.as-sheet #as-support{transform:translateY(var(--support-offset,0px))}\n", ""),
    ("без фокуса модуль верит опоздавшему замеру видимой части", "связка",
     "seen=busy?v?.height||window.innerHeight:Math.max(window.innerHeight,v?.height||0)", "seen=v?.height||window.innerHeight"),
    ("куда ушёл фокус, модуль смотрит по словам страницы, а не по событию", "связка",
     "typing(e?.type==='focusout'?e.relatedTarget:document.activeElement)", "typing(document.activeElement)"),
    ("уход фокуса в другое поле поддержки принят за конец печати", "связка",
     "typing(e?.type==='focusout'?e.relatedTarget:document.activeElement)", "typing(e?.type==='focusout'?null:document.activeElement)"),
    ("место экрана не знает, печатает ли человек", "связка", " host.classList.toggle('as-typing',busy)\n", ""),
    ("недоразвёрнутую шторку телеграма модуль не отмечает", "связка",
     " host.classList.toggle('as-sheet',globalThis.Telegram?.WebApp?.isExpanded===false)\n", ""),
    ("без телеграма модуль считает шторку недоразвёрнутой", "связка", "WebApp?.isExpanded===false)", "WebApp?.isExpanded!==true)"),
    ("фокус в поле самой страницы принят за печать в поддержке", "связка", " return !!a&&host.contains(a)&&(", " return !!a&&("),
    ("кнопка, галочка и выбор файла приняты за поле ввода", "связка",
     "a.tagName==='INPUT'&&!/^(?:button|checkbox|color|file|hidden|image|radio|range|reset|submit)$/i.test(a.type||''))", "a.tagName==='INPUT'||a.tagName==='BUTTON')"),
    ("правка прямо в строке печатью не считается", "связка", "a.tagName==='TEXTAREA'||a.isContentEditable===true||", "a.tagName==='TEXTAREA'||"),
    ("приход фокуса модуль не слушает", "связка", " host.addEventListener('focusin',keyboard)\n", ""),
    ("уход фокуса модуль не слушает", "связка", " host.addEventListener('focusout',keyboard)\n", ""),
    ("уходя, модуль оставляет слушателей фокуса", "связка",
     "   host.removeEventListener('focusin',keyboard)\n   host.removeEventListener('focusout',keyboard)\n", ""),
    ("шторку телеграма модуль не слушает", "связка", " globalThis.Telegram?.WebApp?.onEvent?.('viewportChanged',keyboard)\n", ""),
    ("уходя, модуль оставляет слушателя шторки телеграма", "связка", "   globalThis.Telegram?.WebApp?.offEvent?.('viewportChanged',keyboard)\n", ""),
    ("оператор открыт ролью STAR", "оператор", "AmbarSupport.mount(host, {role:'op',", "AmbarSupport.mount(host, {role:'star',"),
    ("оператор: запертая панель продолжает опрос", "оператор", "authorized:()=>!PANIC,", "authorized:()=>true,"),
    ("оператор: ответ без имени оператора", "оператор", "me:()=>curOp, headers:supHeaders,", "headers:supHeaders,"),
    ("оператор: стили без версии", "оператор", '<link rel="stylesheet" href="/vendor/ambar-support.css?v=5">', '<link rel="stylesheet" href="/vendor/ambar-support.css">'),
    ("оператор: переписка из ленты не открывает окно", "оператор", "  if(!key) return;\n  if(!$('supOv').classList.contains('show')) supOpen();\n", "  if(!key) return;\n"),
    ("оператор: переписка из ленты остаётся на «Водителях»", "оператор", "  if(SUP_TAB !== 'clients') supTab('clients');\n  supUiOpen(key);", "  supUiOpen(key);"),
    ("оператор: число ждущих не доходит до значка", "оператор", "  if(st.counts){ SUP.waiting = st.counts.waiting || 0; supBadge(); }", ""),
    ("оператор: шапка окна остаётся над перепиской на телефоне", "оператор", "  supMode(st.chat && !st.wide);", "  supMode(false);"),
    ("оператор: сбой загрузки модуля — пустое место", "оператор", "  if(!window.AmbarSupport){ host.innerHTML = loadFail('supUiRetry()'); return null; }", "  if(!window.AmbarSupport){ return null; }"),
    ("оператор: повтор открывает экран при закрытом окне", "оператор", "    if(SUP_TAB === 'clients' && $('supOv').classList.contains('show')) supUiOpen(); };", "    supUiOpen(); };"),
    ("оператор: «Написать» из карточки — в переписку без общего вопроса", "оператор", "function supStart(cid){ supThread(cid+'_general'); }", "function supStart(cid){ supThread(String(cid)); }"),
    ("оператор: клавиатура двигает страницу под окном", "оператор", "  host.addEventListener('focusin', e => e.stopPropagation());\n", ""),
    ("оператор: тестовый режим до поддержки не доходит", "оператор", "  try{ if(localStorage.getItem('pos_test') === '1') h['X-Ambar-Test'] = '1'; }catch(e){}\n  return h;\n}\nfunction supUi(){", "  return h;\n}\nfunction supUi(){"),
    ("STAR: поддержка снова идёт карточкой", "star", "  if(String(key).indexOf('support:') === 0){ chatsRoute(String(key).slice(8)); return; }\n", ""),
    ("STAR открыт ролью оператора", "star", "CHATS.ui = AmbarSupport.mount(host, {role: 'star',", "CHATS.ui = AmbarSupport.mount(host, {role: 'op',"),
    ("STAR: под шторой модуль продолжает опрос", "star", "    authorized: () => !HIDE && chatsShown(),", "    authorized: () => chatsShown(),"),
    ("STAR: с чужой страницы модуль продолжает опрос", "star", "    authorized: () => !HIDE && chatsShown(),", "    authorized: () => !HIDE,"),
    ("STAR: раздел открывается под шторой", "star", "function chatsEnter(){\n  if(HIDE) return false;", "function chatsEnter(){"),
    ("STAR: «откуда» затирается при каждом входе", "star", "  if(!chatsShown()){\n    CHATS.from =", "  if(true){\n    CHATS.from ="),
    ("STAR: выход всегда на «Обзор»", "star", "  const to = CHATS.from && CHATS.from !== 'support' && document.getElementById('pg-' + CHATS.from) ? CHATS.from : 'overview';", "  const to = 'overview';"),
    ("STAR: ушли со страницы — модуль не закрыт", "star", "function chatsWatch(){ if(!chatsShown()) chatsClose(); }", "function chatsWatch(){ }"),
    ("STAR: номер заказа открывается как ключ", "star", "  else if(id.indexOf('order-') === 0) ui.open({order: id.slice(6)});\n", ""),
    ("STAR: «Открыть заказ» из чата уходит в чаты", "star", "    onOrder: id => openDetail('order:' + id)});", "    onOrder: id => openDetail('support:order-' + id)});"),
    ("STAR: карточка остаётся поверх чата", "star", "  if(dtOv.classList.contains('show')) closeDetail();\n  if(!chatsShown()){", "  if(!chatsShown()){"),
    ("STAR: уведомление с ключом открывает список", "star", "    if(meta.conv_key) return ()=>{ closeAlerts(); openDetail('support:'+meta.conv_key); };", "    if(false) return ()=>{ closeAlerts(); openDetail('support:'+meta.conv_key); };"),
    ("STAR: номер заказа в уведомлении обрезан до цифр", "star", ": String(fullText || txt).match(/#(AMB[A-Z0-9]+)\\b/i);", ": String(fullText || txt).match(/#(AMB\\d+)/i);"),
    ("STAR: номер из метки не читается", "star", "    const som = /^#?AMB[A-Z0-9]+$/i.test(String(meta.order_id || ''))", "    const som = false"),
    ("STAR: уведомление без привязки — в карточку события", "star", "    return ()=>{ closeAlerts(); openDetail('support:list'); };", "    return ()=>{ closeAlerts(); openDetail('alert:x'); };"),
    ("STAR: лента событий остаётся поверх чата", "star", "    if(som) return ()=>{ closeAlerts(); openDetail('support:order-'+som[1]); };", "    if(som) return ()=>{ openDetail('support:order-'+som[1]); };"),
    ("STAR: сбой загрузки модуля — пустая страница", "star", "  if(!window.AmbarSupport){ host.innerHTML = loadFail('chatsRetry()'); return null; }\n  host.innerHTML = '';", "  if(!window.AmbarSupport){ return null; }\n  host.innerHTML = '';"),
    ("STAR: после повтора — список вместо нужной переписки", "star", "  s.onload = s.onerror = () => { if(chatsShown()) chatsRoute(CHATS.want); };", "  s.onload = s.onerror = () => { if(chatsShown()) chatsRoute('list'); };"),
    ("STAR: повтор открывает раздел, с которого ушли", "star", "  s.onload = s.onerror = () => { if(chatsShown()) chatsRoute(CHATS.want); };", "  s.onload = s.onerror = () => { chatsRoute(CHATS.want); };"),
    ("STAR: штора раздел не закрывает", "star", "  try{ chatsClose(); }catch(e){}", "  try{ }catch(e){}"),
    ("STAR: перезагрузка на раздел не возвращает", "star", "    else if(!btn && nav.pg === 'support') openChats();", "    else if(!btn && nav.pg === 'support') openMore();"),
    ("STAR: страница сама ходит в ручки поддержки", "star", "function chatsClose(){", "function chatsPeek(){ return ownerApi.ownerFetch('/api/owner/support-threads'); }\nfunction chatsClose(){"),
    ("значок в строке очереди не рисуется", "модуль", "asAvatarStatus.wrap(avatar,t.client)+detail", "avatar+detail"),
    ("значок в строке списка STAR не рисуется", "модуль", "asAvatarStatus.wrap(avatar,r)+'<span class=\"as-grow\">'", "avatar+'<span class=\"as-grow\">'"),
    ("значок на миниатюре в меню не рисуется", "модуль", "asAvatarStatus.wrap(avatar(p.name),p)+", "avatar(p.name)+"),
    ("в шапке чата у кнопки профиля нет слов значка", "модуль", "+name+(status?' · '+status:'')+'\" aria-haspopup", "+name+'\" aria-haspopup"),
    ("у имени в профиле снова галочка", "модуль", "<h2 id=\"as-id-name\"><span>${esc(p.name)}</span></h2>",
     "<h2 id=\"as-id-name\"><span>${esc(p.name)}</span><span class=\"as-id-check\"></span></h2>"),
    ("проверенному и заблокированному — синий значок", "модуль", "    if (p?.banned === true || p?.is_banned === true) return 'banned'\n",
     "    if (p?.verified !== true && (p?.banned === true || p?.is_banned === true)) return 'banned'\n"),
    ("значок — по непустому значению, а не по «да»", "модуль", "    return p?.verified === true ? 'verified' : ''\n", "    return p?.verified ? 'verified' : ''\n"),
    ("бан прежним полем значком не виден", "модуль", "    if (p?.banned === true || p?.is_banned === true) return 'banned'\n", "    if (p?.banned === true) return 'banned'\n"),
    ("заявка на проверке рисуется значком «проверен»", "модуль", "    return p?.verified === true ? 'verified' : ''\n",
     "    return p?.verified === true || p?.verify_wait === true ? 'verified' : ''\n"),
    ("клиенту без отметок — пустая обёртка под значок", "модуль", "    if (!s) return circle\n", "    if (!s) return '<span class=\"as-status-anchor\">' + circle + '</span>'\n"),
    ("значок — внутри аватара, а не рядом с ним", "модуль", "    return '<span class=\"as-status-anchor\">' + circle +\n      '<svg class=\"as-status-seal\"",
     "    return '<span class=\"as-status-anchor\"><span>' + circle + '</span>' +\n      '<svg class=\"as-status-seal\""),
    ("открытый профиль связке не перерисовать", "модуль", " return {header,menu,html,act,motion,reset,hydrate,renew}\n", " return {header,menu,html,act,motion,reset,hydrate}\n"),
    ("открытый профиль перерисовывается посреди раскрытия", "модуль",
     "   if(run?.playState==='running'&&run.finished)run.finished.then(()=>redraw(),()=>redraw())\n   else redraw()\n", "   redraw()\n"),
    ("строка списка STAR теряет признак «заблокирован»", "модуль", "          banned:typeof t.banned==='boolean'?t.banned:undefined,\n", ""),
    ("строка списка STAR берёт признак и не из «да/нет»", "модуль", "          verified:typeof t.verified==='boolean'?t.verified:undefined,\n", "          verified:t.verified,\n"),
    ("устаревший ответ затирает свежие отметки", "связка", " if(had&&when<had.at){holder.verified=had.verified;holder.banned=had.banned;return}\n",
     " if(false){holder.verified=had.verified;holder.banned=had.banned;return}\n"),
    ("устаревший ответ отброшен, а его отметки остались на переписке", "связка",
     " if(had&&when<had.at){holder.verified=had.verified;holder.banned=had.banned;return}\n", " if(had&&when<had.at){return}\n"),
    ("давность ответа — по приходу, а не по отправке запроса", "связка", " if(typeof out==='object')sentAt.set(out,at)\n", " if(typeof out==='object')sentAt.set(out,++markSeq)\n"),
    ("смена отметок не доходит до другой переписки клиента", "связка",
     " if(had&&(had.verified!==holder.verified||had.banned!==holder.banned))markSpread(uid)\n", ""),
    ("снятие бана не доходит до другой переписки клиента", "связка", "   t.client.verified=m.verified;t.client.banned=m.banned\n",
     "   t.client.verified=m.verified;if(m.banned)t.client.banned=true\n"),
    ("тёзке ставят чужие отметки — сопоставление по имени", "связка", " for(const t of threads)if(t.client&&uidOf(t.key)===uid){\n",
     " for(const t of threads)if(t.client&&(uidOf(t.key)===uid||t.name===threads.find(x=>uidOf(x.key)===uid)?.name)){\n"),
    ("строка очереди без открытой переписки — без отметок", "связка", "   t.client=c.id!=null?c:{...(t.client||{}),...c}\n",
     "   t.client=c.id!=null?c:t.client?{...t.client,...c}:{name:c.name}\n"),
    ("отметки клиента попадают в экран самого клиента", "связка", " if(staff()){\n   t.client=c.id!=null?c:", " if(true){\n   t.client=c.id!=null?c:"),
    ("открытый профиль не узнаёт о бане", "связка", " if(p&&p.id===uid){p.verified=m.verified;p.banned=m.banned}\n", " if(false){p.verified=m.verified;p.banned=m.banned}\n"),
    ("открытый профиль после бана не рисуется заново", "связка", " if(open&&who.has(open.profile.id)&&open.phase!=='loading')book.people.renew()\n", ""),
    ("открытый профиль рисуется заново из-за чужого клиента", "связка", " if(open&&who.has(open.profile.id)&&open.phase!=='loading')", " if(open&&open.phase!=='loading')"),
    ("профиль рисуется заново, пока сам грузится", "связка", " if(open&&who.has(open.profile.id)&&open.phase!=='loading')", " if(open&&who.has(open.profile.id))"),
    ("страница под открытым профилем рисуется сразу", "связка", " if(modal)dirty=true\n else if(page==='chat'&&current().id)softPaint()\n else if(op())refreshQueue()\n",
     " if(page==='chat'&&current().id)softPaint()\n else if(op())refreshQueue()\n"),
    ("смена отметок у двоих рисует экран дважды", "связка", " if(markDue){markDue.add(uid);return}\n", " if(false){markDue.add(uid);return}\n"),
    ("список STAR не узнаёт о смене отметок", "связка",
     " starBox.raw.forEach((r,i)=>{if(uidOf(starBox.keys[i])===uid){r.verified=m.verified;r.banned=m.banned}})\n", ""),
    ("STAR: чат, который ещё не открывали, — без отметок в шапке", "связка", "   if(m&&!t.client)t.client={verified:m.verified,banned:m.banned}\n", ""),
    ("поиск затирает свежие отметки", "связка", "       applyClient(t,c,0)\n", "       applyClient(t,c,sentAt.get(r))\n"),
    ("очередь не передаёт отметкам давность ответа", "связка", "(r.rows||[]).map(row=>staffRow(row,at))", "(r.rows||[]).map(row=>staffRow(row))"),
    ("список STAR считает давность после ответа, а не до запроса", "связка", "     const at=++markSeq\n     const rows=await starSrc.list()\n",
     "     const rows=await starSrc.list()\n     const at=++markSeq\n"),
    ("выход из поддержки оставляет отметки клиентов в памяти", "связка", " book.staffProfile?.drop();card=null;marks.clear()\n", " book.staffProfile?.drop();card=null\n"),
    ("выход из раздела STAR оставляет отметки клиентов в памяти", "связка", "drafts.clear();marks.clear()\n", "drafts.clear()\n"),
    ("STAR: в модуле есть ручка отправки", "связка", " star:{thread:'/api/owner/support/open',", " star:{send:'/api/operator/support/send',thread:'/api/owner/support/open',"),
    ("STAR: список — из ручки оператора", "связка", "list:'/api/owner/support-threads',", "list:'/api/operator/support/queue',"),
]


def прогон(тексты, тихо=False, со_сборкой=True):
    провалы, eq = сверка(тихо)
    if со_сборкой:
        сборка(eq, тексты["связка"])
    else:
        eq("А14 у STAR в модуле — только ручки чтения", _ручки_star(тексты["связка"]), ЧТЕНИЕ_STAR)
    страницы(eq, тексты["клиент"], тексты["оператор"], тексты["star"])
    низ_экрана(eq, тексты["стили"], тексты["связка"], тексты["клиент"])
    клавиатура(eq, тексты["связка"])
    строка_очереди(eq, тексты["связка"])
    значок(eq, тексты["модуль"], тексты["связка"])
    запись_голоса(eq, тексты["модуль"], тексты["приём"])
    o, ошибка = исполнить(тексты["star"])
    if ошибка:
        eq("В0 связка STAR исполнилась", ошибка, "")
        return провалы, False
    раздел_star(o, eq)
    o, ошибка = исполнить_клиента(тексты["клиент"])
    if ошибка:
        eq("Г0 связка клиента исполнилась", ошибка, "")
        return провалы, False
    связка_клиента(o, eq)
    o, ошибка = исполнить_оператора(тексты["оператор"])
    if ошибка:
        eq("Г0 связка оператора исполнилась", ошибка, "")
        return провалы, False
    связка_оператора(o, eq)
    return провалы, True


def main():
    тексты = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    print("── А–Г. сборка, страницы, связка STAR, клиента и оператора ───────")
    провалы, _ = прогон(тексты)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    print("── Д. чуткость: нарочно испорченные страницы и связка ────────────")
    for имя, где, было, _ in ПОРЧИ:
        assert тексты[где].count(было) == 1, (имя, тексты[где].count(было))

    def порча(п):
        имя, где, было, стало = п
        return прогон({**тексты, где: тексты[где].replace(было, стало)}, True, со_сборкой=False)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    не_пойманы = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"пунктов {len(пр)}" if целая else "связка не исполнилась"))
        if not поймана:
            не_пойманы.append(имя)
    if не_пойманы:
        print(f"\nНЕ ПОЙМАНЫ ({len(не_пойманы)}): {не_пойманы}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
