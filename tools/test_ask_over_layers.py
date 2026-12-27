"""Окно-вопрос STAR стоит над той страницей, с которой его задали.

27 дек 2026: на «Прайсе» («Склад» → «Прайс») кнопки «Принять все» и «Не менять
все» спрашивали подтверждение, а окно рисовалось под страницей — его не видно,
и касание попадало в строку прайса. У страниц .pg-ov слой 150, у окна askDialog
— 130 и 131. До этого так же терялись вопросы из просмотра снимка, из окна чека
и из «Состава каталога»: каждый раз поднимали окно правилом вида
«#слой.show ~ .pin-back.ask», и каждый следующий слой заводили без него.

Здесь — owner/index.html целиком:
  А. У каждой страницы .pg-ov, спрашивает она что-нибудь или пока нет, окно и
     его подложка встают над ней, а окно — над подложкой.
  Б. То же у любого другого слоя выше окна, с которого вопрос задают. С каких —
     тест находит сам: кнопки слоя (в разметке и в том, что в него рисуют) и что
     они вызывают. Слои, с которых не спрашивают, названы строкой ниже.
  В. На чём держится «~»: слой лежит прямо в body, а каждое окно-вопрос
     дописывается в его конец и носит те классы, на которые написаны правила.
  С. Чуткость: каждую порчу ловит провал пункта при целом сценарии.

Слой считается по стилям страницы, как в браузере: важность, вес селектора,
порядок. Что окно и вправду ловит касание, смотрят в браузере — здесь его нет.

    python3 tools/test_ask_over_layers.py              (--без-порч — без «С»)
"""
import os, re, sys
from concurrent.futures import ProcessPoolExecutor
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html")
ДОЛЕЙ = int(os.environ.get("ASK_JOBS") or 6)
W = r"[\w$а-яА-ЯёЁ]"
ПОДЛОЖКА, ОКНО = {"pin-back", "ask"}, {"pin-pop", "crw-ask"}
# уйти в другой раздел — уже не «спросить с этого слоя»
УХОД = {"accOpen", "accBack", "accClose", "qrGo", "qrPick", "navGo", "navTo"}
VOID = set("area base br col embed hr img input link meta param source track wbr".split())


# ── стили ────────────────────────────────────────────────────────────────────
def стили(src):
    """[(селектор, z-index, важное, порядок, условное)] — по одному на селектор списка, условное — внутри @media;
    и все селекторы страницы (по ним видно, каким классом слой показывают)."""
    out, видно, n = [], set(), 0

    def блок(css, условно=False):
        nonlocal n
        i = 0
        while True:
            j = css.find("{", i)
            if j < 0:
                return
            голова, глубина, k = css[i:j].split(";")[-1].strip(), 1, j + 1
            while k < len(css) and глубина:
                глубина += {"{": 1, "}": -1}.get(css[k], 0)
                k += 1
            тело, i = css[j + 1:k - 1], k
            if голова.startswith("@"):
                if not re.match(r"@(-\w+-)?(keyframes|font-face|property)", голова):
                    блок(тело, True)
                continue
            for sel in re.split(r",(?![^(]*\))", голова):
                видно.add(" ".join(sel.split()))
            z = re.search(r"(?:^|;)\s*z-index\s*:\s*(-?\d+)\s*(!important)?", тело)
            if not z:
                continue
            for sel in re.split(r",(?![^(]*\))", голова):
                n += 1
                out.append((" ".join(sel.split()), int(z.group(1)), bool(z.group(2)), n, условно))

    for m in re.finditer(r"<style[^>]*>(.*?)</style>", src, re.S):
        блок(re.sub(r"/\*.*?\*/", " ", m.group(1), flags=re.S))
    return out, видно


def _свой(часть, узел):
    """Простой селектор (тег, #ид, .классы) против узла {id, cls}; с псевдоклассом — None: не умеем."""
    if "::" in часть:
        return False
    if re.search(r"[:\[]", часть):
        return None
    if set(re.findall(r"#([\w-]+)", часть)) - {узел.get("id")} or set(re.findall(r"\.([\w-]+)", часть)) - узел["cls"]:
        return False
    return re.sub(r"[#.][\w-]+", "", часть) in ("", "*", узел.get("tag", "div"))


def слой(правила, узел, раньше=()):
    """z-index узла, лежащего прямо в body после узлов «раньше», — по каскаду. И селекторы, которые к нему
    подходят, но прочесть их здесь нельзя: молча пропущенное правило сделало бы ответ неправдой."""
    лучший, темно = ((False, (-1, -1, -1), -1), None), []
    for sel, z, важно, n, условно in правила:
        части = re.split(r"\s*([~+>])\s*|\s+", sel)
        свой = _свой(части[-1], узел)
        if свой is False or (свой is None and not (set(re.findall(r"\.([\w-]+)", части[-1])) & узел["cls"])):
            continue
        if свой is None:
            темно.append(sel); continue
        if len(части) > 1:
            знак, лево = части[-2], части[-3]
            if знак != "~" or len(части) > 3:
                темно.append(sel); continue
            было = [_свой(лево, у) for у in раньше]
            if None in было:
                темно.append(sel); continue
            if True not in было:
                continue
        if условно:                                  # работает не на всяком экране — на такое не полагаемся
            темно.append("@media " + sel); continue
        вес = (len(re.findall(r"#", sel)), len(re.findall(r"\.|:(?!:)|\[", sel)), len(re.findall(r"(?:^|[\s~+>])[a-z]", sel)))
        лучший = max(лучший, ((важно, вес, n), z), key=lambda x: x[0])
    return лучший[1], темно


# ── слои ─────────────────────────────────────────────────────────────────────
class Разметка(HTMLParser):
    """Прямые дети body: ид, классы, иды внутри, обработчики внутри. И .pg-ov, лежащие не прямо в body."""

    def __init__(я):
        super().__init__()
        я.стек, я.дети, я.глубже = [], [], []

    def handle_starttag(я, t, a):
        d = dict(a)
        cls = set((d.get("class") or "").split())
        if я.стек and я.стек[-1] == "body":
            я.дети.append({"tag": t, "id": d.get("id") or "", "cls": cls, "ids": set(), "on": []})
        elif "pg-ov" in cls:
            я.глубже.append(d.get("id") or "?")
        if я.дети and "body" in я.стек:
            if d.get("id"):
                я.дети[-1]["ids"].add(d["id"])
            я.дети[-1]["on"] += [v for k, v in a if k.startswith("on") and v]
        if t not in VOID:
            я.стек.append(t)

    def handle_endtag(я, t):
        for i in range(len(я.стек) - 1, -1, -1):
            if я.стек[i] == t:
                del я.стек[i:]
                return


# ── что вызывают кнопки ──────────────────────────────────────────────────────
ЗОВ = re.compile(r"(?<![\w$.а-яА-ЯёЁ])(" + W + r"+)\s*\(")
НАЖАЛ = re.compile(r'\bon[a-z]+\s*=\s*\\?"([^"]*)"')
УЗЕЛ = re.compile(r"(?:getElementById|_setText|_cq)\(\s*['\"]([\w-]+)['\"]|querySelector\(\s*['\"]#([\w-]+)")
ЕСТЬ_ВОПРОС = re.compile(r"\bask(?:Dialog|Choice)\(|className\s*=\s*['\"]pin-back ask\b")


class Код:
    """Функции верхнего уровня страницы: что вызывают прямо, что — кнопками в разметке, которую рисуют."""

    def __init__(я, src):
        строки = src.split("\n")
        опр = []
        for i, l in enumerate(строки):
            m = (re.match(r"(?:async\s+)?function\s+(" + W + r"+)\s*\(", l)
                 or re.match(r"(?:const|let|var)\s+(" + W + r"+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|" + W + r"+)\s*=>", l))
            if m:
                опр.append((i, m.group(1)))
        я.тело = {}
        for k, (i, имя) in enumerate(опр):
            j = опр[k + 1][0] if k + 1 < len(опр) else len(строки)
            я.тело[имя] = я.тело.get(имя, "") + "\n".join(x for x in строки[i:j] if not re.match(r"\s*(//|\*|/\*)", x)) + "\n"
        я.кнопки, я.зовёт, я.вставляет, я.узлы, я.слушает = {}, {}, {}, {}, {}
        for имя, t in я.тело.items():
            код = НАЖАЛ.sub("", t)
            я.кнопки[имя] = set().union(*[я.имена(h) for h in НАЖАЛ.findall(t)], set()) \
                | ({m for m in re.findall(r"\.on\w+\s*=\s*(" + W + r"+)\s*;", код)} & я.тело.keys())
            я.зовёт[имя] = я.имена(код) - {имя}
            я.узлы[имя] = {a or b for a, b in УЗЕЛ.findall(t)}
            я.вставляет[имя] = я._вставки(t)
            я.слушает[имя] = set().union(*[я.внутри(t, m.end(), "()") for m in re.finditer(r"addEventListener\(", t)], set())
        я.спрашивает = {имя for имя, t in я.тело.items() if ЕСТЬ_ВОПРОС.search(t)} - {"askDialog", "askChoice"}

    def имена(я, t):
        return {m for m in ЗОВ.findall(t) if m in я.тело}

    def внутри(я, t, i, скобки):
        """Функции страницы, названные от места i до закрывающей скобки: вызванные и отданные именем."""
        d, j = 1, i
        while j < len(t) and d:
            d += {скобки[0]: 1, скобки[1]: -1}.get(t[j], 0)
            j += 1
        return set(re.findall(W + "+", t[i:j])) & я.тело.keys()

    def _вставки(я, t):
        """Функции, чей ответ попадает в разметку: внутри ${…}, в innerHTML = f(…), в return f(…)."""
        out = set(re.findall(r"(?:innerHTML\s*\+?=|return)\s+(" + W + r"+)\s*\(", t)) & я.тело.keys()
        return out.union(*[я.внутри(t, m.end(), "{}") for m in re.finditer(r"\$\{", t)])

    def пути(я, ids, on):
        """Как с узлов ids доходят до окна-вопроса: [«кнопка → … → функция с вопросом»]."""
        рисуют = {имя for имя in я.тело if я.узлы[имя] & ids and re.search(r"innerHTML|insertAdjacentHTML", я.тело[имя])}
        ещё = list(рисуют)
        while ещё:
            for y in я.вставляет[ещё.pop()] - рисуют:
                рисуют.add(y); ещё.append(y)
        кнопки = set().union(*[я.имена(h) for h in on], *[я.кнопки[x] for x in рисуют], set())
        # обработчики, поставленные кодом (addEventListener), — у функций, работающих с узлами слоя; и сама такая
        # функция, если вопрос задают прямо в ней
        свои = {имя for имя in я.тело if я.узлы[имя] & ids}
        кнопки |= set().union(*[я.слушает[x] for x in свои], свои & я.спрашивает)
        out = set()
        for h in sorted(кнопки - УХОД):
            путь, ряд = {h: h}, [h]
            for _ in range(4):
                след = []
                for x in ряд:
                    if x in я.спрашивает:
                        out.add(путь[x]); continue
                    for y in sorted(я.зовёт[x] - УХОД - путь.keys()):
                        путь[y] = путь[x] + " → " + y; след.append(y)
                ряд = след
        return sorted(out)


# ── проверка ─────────────────────────────────────────────────────────────────
def проверить(src):
    """([(пункт, сошлось, что вышло)], [строки для чтения])"""
    пункты, рядом = [], []

    def eq(имя, дали, ждём):
        пункты.append((имя, дали == ждём, "" if дали == ждём else f"{дали!r} ≠ {ждём!r}"))

    (правила, селекторы), код, р = стили(src), Код(src), Разметка()
    р.feed(src)
    слои = [у for у in р.дети if у["cls"] and у["tag"] not in ("style", "script")]
    # слои, которых в разметке нет, заводит код: el.className = 'phv'; … document.body.append(el)
    for t in код.тело.values():
        for m in re.finditer(r"document\.body\.append(?:Child)?\(([^)]*)\)", t):
            for v in re.findall(W + "+", m.group(1)):
                к = [k for k in re.finditer(r"(?<![\w$.])" + re.escape(v) + r"\.className\s*=\s*'([\w -]+)'", t[:m.start()])]
                if not к or "pin-" in к[-1].group(1):
                    continue
                кусок = t[t.rfind("createElement", 0, к[-1].start()) + 1:m.start()]
                ид = re.search(r"(?<![\w$.])" + re.escape(v) + r"\.id\s*=\s*'([\w-]+)'", кусок)
                z = re.search(r"(?<![\w$.])" + re.escape(v) + r"\.style\.zIndex\s*=\s*'(\d+)'", кусок)
                слои.append({"tag": "div", "id": ид.group(1) if ид else "", "cls": set(к[-1].group(1).split()),
                             "ids": set(re.findall(r'\bid="([\w-]+)"', кусок)) | ({ид.group(1)} if ид else set()),
                             "on": НАЖАЛ.findall(кусок), "z": int(z.group(1)) if z else None})

    def имя(у):
        return "#" + у["id"] if у["id"] else "." + ".".join(sorted(у["cls"]))

    def над(у):
        """(подложка над слоем, окно над подложкой, непрочитанные правила) и числа — когда слой показан.
        Равные слои — тоже «над»: окно дописывают в конец body, а из равных сверху тот, что ниже по разметке."""
        класс = "show" if any(f".{c}.show" in s for c in у["cls"] for s in селекторы) else "on"
        показан = {**у, "cls": у["cls"] | {класс}}
        сам, т0 = слой(правила, показан)
        сам = у.get("z") or сам or 0
        (п, т1), (о, т2) = (слой(правила, {"cls": c}, [показан]) for c in (ПОДЛОЖКА, ОКНО))
        return (п is not None and п >= сам, None not in (п, о) and о > п, т0 + т1 + т2), (сам, п, о)

    # А. страницы .pg-ov
    страницы = [у for у in слои if "pg-ov" in у["cls"]]
    eq("А страницы .pg-ov найдены, «Прайс» и «Состав каталога» среди них", {"oprOv", "ctgOv"} - {у["id"] for у in страницы}, set())
    for у in страницы:
        итог, числа = над(у)
        eq(f"А {имя(у)}: подложка вопроса над страницей, окно — над подложкой", итог, (True, True, []))
        рядом.append("{}: страница {}, подложка {}, окно {}".format(имя(у), *числа))

    # Б. остальные слои
    голое = слой(правила, {"cls": ПОДЛОЖКА})[0]
    eq("Б разделы и «Склад» — ниже окна и без правил", [имя(у) for у in слои if "stk-ov" in у["cls"] and над(у)[0] != (True, True, [])], [])
    спросили, молчат = {}, []
    for у in слои:
        сам = над(у)[1][0]
        if сам <= голое:
            continue
        пути = код.пути(у["ids"], у["on"])
        if not пути:
            молчат.append(f"{имя(у)} {сам}")
            continue
        спросили[у["id"]] = пути
        if "pg-ov" not in у["cls"]:
            итог, числа = над(у)
            eq(f"Б {имя(у)}: подложка вопроса над слоем, окно — над подложкой", итог, (True, True, []))
            рядом.append("{}: слой {}, подложка {}, окно {}".format(имя(у), *числа))
    eq("Б обход не слеп: видит вопросы «Прайса», «Состава каталога», окна чека и просмотра снимка",
       {"oprOv", "ctgOv", "fbRcpOv", "phv"} - спросили.keys(), set())
    for k, v in sorted(спросили.items()):
        рядом.append(f"спрашивают с #{k}: " + ", ".join(v))
    рядом.append("выше окна, но с них не спрашивают: " + ", ".join(молчат))

    # В. на чём держится «~»
    eq("В страницы .pg-ov лежат прямо в body", р.глубже, [])
    свои = {имя: t for имя, t in код.тело.items() if re.search(r"className\s*=\s*['\"]pin-back ask\b", t)}
    eq("В у askDialog и askChoice — подложка «pin-back ask» и окно «pin-pop crw-ask»",
       [bool(re.search(r"className = 'pin-back ask';", код.тело.get(f, "")) and re.search(r"className = 'pin-pop crw-ask';", код.тело.get(f, "")))
        for f in ("askDialog", "askChoice")], [True, True])
    eq("В каждое окно-вопрос дописывается в конец body, подложка — под окно",
       sorted(имя for имя, t in свои.items() if not re.search(r"document\.body\.append\((?:back|bk), (?:box|pop)\)", t)
              or not re.search(r"className\s*=\s*['\"`]pin-pop crw-ask\b", t)), [])
    return пункты, рядом


# ── С. порчи ─────────────────────────────────────────────────────────────────
ПРАЙС = "#oprOv.show ~ .pin-back.ask{z-index:211}\n#oprOv.show ~ .pin-pop.crw-ask{z-index:212}\n"
КАТАЛОГ, ЧЕК, СНИМОК = (ПРАЙС.replace("#oprOv", s) for s in ("#ctgOv", ".rcp-ov", ".phv"))
ПОРЧИ = [
    ("у «Прайса» правила нет, как до 27 дек", ПРАЙС, ""),
    ("у «Прайса» поднята только подложка", ПРАЙС, ПРАЙС.split("\n")[0] + "\n"),
    ("у «Прайса» поднято только окно", ПРАЙС, ПРАЙС.split("\n")[1] + "\n"),
    ("окно «Прайса» под своей подложкой", ПРАЙС, ПРАЙС.replace("212", "210")),
    ("правило «Прайса» ниже самой страницы", ПРАЙС, ПРАЙС.replace("211", "141").replace("212", "142")),
    ("правило написано на класс, которого у «Прайса» нет", ПРАЙС, ПРАЙС.replace(".show", ".open")),
    ("правило ждёт окно внутри «Прайса», а не после него", ПРАЙС, ПРАЙС.replace(" ~ ", " ")),
    ("у «Состава каталога» правила нет", КАТАЛОГ, ""),
    ("у окна чека правила нет", ЧЕК, ""),
    ("у просмотра снимка правила нет", СНИМОК, ""),
    ("страницы .pg-ov подняли выше окна", ".pg-ov{position:fixed;inset:0;z-index:150;", ".pg-ov{position:fixed;inset:0;z-index:250;"),
    ("разделы подняли выше окна", ".stk-ov{position:fixed;inset:0;z-index:120;", ".stk-ov{position:fixed;inset:0;z-index:140;"),
    ("строка ниже по файлу перебила правила", ПРАЙС, ПРАЙС + ".pin-pop.crw-ask{z-index:131!important}\n"),
    ("новая страница .pg-ov без правила", '<div class="pg-ov" id="ctgOv">', '<div class="pg-ov" id="zzzOv"></div>\n<div class="pg-ov" id="ctgOv">'),
    ("«Прайс» завёрнут в другой узел", '<div class="pg-ov" id="oprOv">', '<div><div class="pg-ov" id="oprOv">'),
    ("вопрос с окна своего списания", "async function woAddSave(){\n", "async function woAddSave(){\n  if(!await askDialog('Записать?')) return;\n"),
    ("вопрос с окна завершения приёмки — через другую функцию", "async function rcvFinSend(){\n", "async function rcvFinSend(){\n  await supCancel('');\n"),
    ("вопрос с окна рассылки — из обработчика, поставленного кодом", "  const ov=document.getElementById('bcastOverlay'); if(!ov) return;\n",
     "  const ov=document.getElementById('bcastOverlay'); if(!ov) return;\n  ov.addEventListener('click', () => supCancel(''));\n"),
    ("ещё одно окно-вопрос кладут в начало body", "async function oprPropDecide(id, accept){\n",
     "async function oprPropDecide(id, accept){\n  { const back = document.createElement('div'); back.className = 'pin-back ask'; document.body.prepend(back); }\n"),
    ("вопрос с окна причины, лежащего над просмотром снимка", 'id="phvAskBtn" onclick="phvAskGo()"', 'id="phvAskBtn" onclick="phvWoOff()"'),
    ("правило «Прайса» — только на широком экране", ПРАЙС, "@media (min-width:500px){" + ПРАЙС + "}\n"),
    ("askDialog кладёт окно в начало body", "    document.body.append(back, box);\n    box.querySelector('#askOk').onclick = () => { closePinPop(); resolve(true); };",
     "    document.body.prepend(back, box);\n    box.querySelector('#askOk').onclick = () => { closePinPop(); resolve(true); };"),
    ("у askDialog другой класс подложки", "function askDialog(t, sub, okLabel, cancelLabel, okClass){\n  return new Promise(resolve => {\n    closePinPop();\n"
     "    const back = document.createElement('div');\n    back.className = 'pin-back ask';",
     "function askDialog(t, sub, okLabel, cancelLabel, okClass){\n  return new Promise(resolve => {\n    closePinPop();\n"
     "    const back = document.createElement('div');\n    back.className = 'pin-back';"),
]


def порча(i):
    """(поймана пунктом, чем) — испорченная страница; сценарий при этом должен дойти до конца."""
    имя, было, стало = ПОРЧИ[i]
    src = open(СТРАНИЦА, encoding="utf-8").read()
    if src.count(было) != 1:
        return False, f"место порчи на странице не одно: {src.count(было)}"
    try:
        пункты, _ = проверить(src.replace(было, стало))
    except Exception as e:                                       # noqa: BLE001
        return False, f"сценарий оборвался: {type(e).__name__}: {e}"
    плохие = [n for n, ok, _ in пункты if not ok]
    return bool(плохие), плохие[0] if плохие else "ни один пункт не провалился"


def main():
    fail, всего = [], 0
    пункты, рядом = проверить(open(СТРАНИЦА, encoding="utf-8").read())
    for имя, ok, что in пункты:
        всего += 1
        print(("  ok  " if ok else "  FAIL") + f" {имя}" + ("" if ok else f": {что}"))
        if not ok:
            fail.append(имя)
    for s in рядом:
        print("       " + s)
    if "--без-порч" not in sys.argv and not fail:
        print("С. чуткость")
        with ProcessPoolExecutor(ДОЛЕЙ) as pool:
            for (имя, *_), (ok, чем) in zip(ПОРЧИ, pool.map(порча, range(len(ПОРЧИ)))):
                всего += 1
                print(("  ok  " if ok else "  FAIL") + f" С {имя}" + (f" — {чем[:90]}" if ok else f": НЕ ПОЙМАНА ({чем})"))
                if not ok:
                    fail.append(имя)
    print("\n" + (f"ВСЁ ВЕРНО — пунктов {всего}" if not fail else f"НЕ СОШЛОСЬ {len(fail)}: " + "; ".join(fail)))
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
