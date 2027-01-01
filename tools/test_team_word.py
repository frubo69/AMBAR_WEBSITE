#!/usr/bin/env python3
"""«Команда» — одно название тех, кто у нас работает (владелец, 1 янв 2027: «меня раздражает что у нас во
всех страницах сейчас разные названия, где то команда, где то сотрудники, где то еще что то… назови их
команда / не сотрудники не работники не персонал / команда»).

Словарь: раздел и общее название — «Команда», с числом — «Команда · 19»; завести — «Добавить в команду»,
окно — «Новый в команде»; найти — «Поиск по команде»; никого — «В команде никого нет»; человека нет —
«Нет в команде»; имени нет — «Кто-то из команды». Роли (водитель, оператор, старший) — это роли, они
остаются; «человек» — счётное слово («3 человека»), а названием раздела или кнопки не бывает.

А. Старых слов нет ни на одном экране: страницы STAR, оператора и водителя, общие модули, приложение для
   айфона, тексты сервера и служебных ботов. Смотрим то, что видит человек, — строки и разметку; пояснения
   в коде, имена в коде и ключи базы сюда не попадают.
Б. Исключения — поимённо, с причиной, и каждое ещё живо.
В. Проверка не слепая: каждый файл разобран, слово видно в любом месте, где его может увидеть человек, а в
   пояснении — нет.
Г. Новые названия одни и те же там, где делают одно и то же.
П. Порчи: вернули старое слово — пункт упал.

Приложение клиента (index-6.html) и игра в нём сюда не входят: это не про команду.

Запуск:  python3 tools/test_team_word.py [--без-порч] [--порча=слово] [--список]
"""
import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

КОРЕНЬ = Path(__file__).resolve().parent.parent

# Слово целиком, в любой форме. «Персональный» и «сотрудничество» — другие слова.
Б_ = r"(?<![а-яё])"
СЛОВА = {
    "сотрудник": Б_ + r"сотрудни[кц]\w*",
    "работник": Б_ + r"работни[кц]\w*",
    "персонал": Б_ + r"персонал(?:а|у|ом|е)?(?![а-яё])",
    "коллега": Б_ + r"коллег(?:а|и|е|у|ой|ам|ами|ах)?(?![а-яё])",
    "бригада": Б_ + r"бригад\w*",
    "штат": Б_ + r"штат(?:а|е|у|ом)?(?![а-яё])",
    # «Люди» и «человек» — только там, где ими названы те же самые: раздел, вкладка, кнопка, подпись списка.
    "люди": r"^\W*люди\W*$|«люди\b|\bв люди\b|\b(?:по людям|с людей)\b|\b(?:спис(?:ок|ке|ка)|загрузить|поиск|выбрать|добавить) (?:людей|человека)\b|\bнов(?:ый|ого) человека?\b",
}
СЛОВО = {k: re.compile(v, re.I) for k, v in СЛОВА.items()}
ЛЮБОЕ = re.compile("|".join(f"(?:{v})" for v in СЛОВА.values()), re.I)

# Где живут экраны. Новая папка с кодом страниц — повод решить, смотрим ли её: иначе упадёт «А0».
СМОТРИМ = {"": "сервер и боты", "owner": "STAR", "operator": "оператор", "driver": "водитель", "vendor": "общие модули", "widget": "виджет STAR",
           "zvon": "звонок по ссылке", "team_online": "«Связь» в браузере", "ios": "приложение для айфона"}
МИМО = {"tools": "тесты и стенды", "calls_ui": "исходники vendor/ambar-calls-ui.js", "hub_ui": "исходники vendor/ambar-hub.js",
        "support_ui": "исходники vendor/ambar-support.js", "team_ui": "исходники vendor/ambar-team.js", "delivery-run": "игра клиента"}
НЕ_НАШИ = {"index-6.html", "jsQR.js", "qrcode.min.js", "owner/jsQR.js", "driver/jsQR.js", "vendor/leaflet.js", "vendor/telegram-web-app.js"}
ВИДЫ = (".html", ".js", ".mjs", ".swift", ".plist", ".strings", ".xcstrings", ".py")

# Исключения: (файл, строка целиком) → почему человек её не видит.
ИСКЛЮЧЕНИЯ = {
    ("owner/data.mjs", "сотрудник вне фонда"): "проверка данных внутри пакета «Бюджет»: слова уходят в ошибку разбора, на экран — нет; файл — байт в байт как в пакете",
    ("team_routes.py", "[team] сотрудников в чатах: "): "строка журнала сервера",
    ("operator_routes.py", "[pos] бригаде не сообщили ("): "строка журнала сервера",
    ("operator_routes.py", "[pos] бригада изменена: "): "строка журнала сервера",
    ("support_routes.py", "[support] список людей панели не прочитан: "): "строка журнала сервера",
    ("trainee_routes.py", "[trainee] штат после повышения не собран: "): "строка журнала сервера",
}

# Строки и разметка страниц — разбором, а не поиском: acorn из самого node.
РАЗБОР = r"""
const fs = require('fs'), acorn = require('internal/deps/acorn/acorn/dist/acorn'), walk = require('internal/deps/acorn/acorn-walk/dist/walk');
const bare = s => s.replace(/<!--[\s\S]*?-->/g, ' ').replace(/\/\*[\s\S]*?\*\//g, ' ');
const out = [];
function js(src, f, base){
  const opt = {ecmaVersion: 'latest', locations: true, allowReturnOutsideFunction: true, allowHashBang: true, allowAwaitOutsideFunction: true};
  let tree, why = '';
  for(const sourceType of ['script', 'module']) try{ tree = acorn.parse(src, {...opt, sourceType}); break; }catch(e){ why = e.message; }
  if(!tree){ out.push({f, l: base + 1, bad: why}); return; }
  walk.full(tree, n => {
    const t = n.type === 'Literal' && typeof n.value === 'string' ? n.value : n.type === 'TemplateElement' ? n.value.cooked ?? n.value.raw : null;
    if(t && /[а-яё]/i.test(t)) out.push({f, l: base + n.loc.start.line, t: bare(t)});
  });
}
for(const [f, path] of JSON.parse(fs.readFileSync(0, 'utf8'))){
  const src = fs.readFileSync(path, 'utf8');
  if(!/\.html$/.test(f)){ js(src, f, 0); continue; }
  const blank = t => t.replace(/[^\n]/g, ' ');
  let s = src.replace(/<script\b[^>]*>([\s\S]*?)<\/script>/gi, (m, body, at) => {
    const head = m.indexOf('>') + 1;
    if(!/type=["']application\/(?:ld\+)?json/.test(m.slice(0, head))) js(body, f, src.slice(0, at + head).split('\n').length - 1);
    return blank(m);
  });
  s = s.replace(/<style\b[^>]*>([\s\S]*?)<\/style>/gi, (m, body, at) => {          // из стилей человек видит только content
    for(const c of bare(body).matchAll(/content\s*:\s*(["'])(.*?)\1/g)) out.push({f, l: src.slice(0, at).split('\n').length, t: c[2]});
    return blank(m);
  }).replace(/<!--[\s\S]*?-->/g, blank);
  // текст и подписи для чтения с экрана; имена полей и ключи поиска (data-…) человек не видит
  s.replace(/<[^>]*>/g, (tag, at) => {
    for(const a of tag.matchAll(/\b(title|placeholder|aria-label|alt|value|label|content)\s*=\s*(["'])([\s\S]*?)\2/gi)) out.push({f, l: s.slice(0, at).split('\n').length, t: a[3]});
    return tag;
  });
  s.replace(/<[^>]*>/g, blank).split('\n').forEach((t, i) => { if(/[а-яё]/i.test(t)) out.push({f, l: i + 1, t: t.trim()}); });
}
process.stdout.write(JSON.stringify(out));
"""

ВСЕГО, FAIL = [0], []


def читать(f):
    return (КОРЕНЬ / f).read_text(encoding="utf-8")


def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
    верно = дали == ждём
    print(f"  ok   {имя}" if верно else f"  FAIL {имя}\n         дали {str(дали)[:900]}\n         ждём {str(ждём)[:300]}", flush=True)
    if not верно:
        FAIL.append(имя)
    return верно


def все_файлы():
    """Файлы репозитория; в слепке без .git — всё, что лежит в папке."""
    try:
        r = subprocess.run(["git", "ls-files", "-z"], cwd=КОРЕНЬ, capture_output=True, text=True, timeout=60)
        список = [f for f in r.stdout.split("\0") if f]
        if r.returncode == 0 and "owner/index.html" in список:
            return [f for f in список if (КОРЕНЬ / f).is_file()] + ["tools/" + Path(__file__).name]
    except (OSError, subprocess.SubprocessError):
        pass
    out = []
    for папка, дальше, имена in os.walk(КОРЕНЬ):
        дальше[:] = [d for d in дальше if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
        out += [os.path.relpath(os.path.join(папка, n), КОРЕНЬ).replace(os.sep, "/") for n in имена]
    return out


def наши(файлы):
    return sorted(f for f in set(файлы) if f.endswith(ВИДЫ) and f not in НЕ_НАШИ and (f.split("/")[0] if "/" in f else "") in СМОТРИМ)


# ── что видит человек ──────────────────────────────────────────────────────
def питон(f, src):
    дерево = ast.parse(src)
    пояснения = {id(n.body[0].value) for n in ast.walk(дерево) if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                 and n.body and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    return [{"f": f, "l": n.lineno, "t": n.value} for n in ast.walk(дерево)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in пояснения and re.search("[а-яё]", n.value, re.I)]


def свифт(f, src):
    """Строки Swift без пояснений. Вставка \\(…) — не строка, но строки внутри неё — да."""
    out, i, строка, глубина = [], 0, 1, 0
    стек = []                                            # (конец строки, начало, скобок) — открытые строки и вставки
    текст = ""
    while i < len(src):
        c = src[i]
        if c == "\n":
            строка += 1
        if стек and стек[-1][0] in ('"', '"""'):          # внутри строки
            конец = стек[-1][0]
            if src.startswith("\\(", i):
                out.append({"f": f, "l": строка, "t": текст}); текст = ""
                стек.append(("вставка", строка, 1)); i += 2; continue
            if c == "\\":
                текст += src[i:i + 2]; i += 2; continue
            if src.startswith(конец, i):
                out.append({"f": f, "l": строка, "t": текст}); текст = ""
                стек.pop(); i += len(конец); continue
            текст += c; i += 1; continue
        if src.startswith("//", i):
            i = src.find("\n", i)
            if i < 0:
                break
            continue
        if src.startswith("/*", i):
            глубина, i = 1, i + 2
            while i < len(src) and глубина:
                if src.startswith("/*", i): глубина += 1; i += 2
                elif src.startswith("*/", i): глубина -= 1; i += 2
                else:
                    строка += src[i] == "\n"; i += 1
            continue
        if c == '"':
            конец = '"""' if src.startswith('"""', i) else '"'
            стек.append((конец, строка, 0)); i += len(конец); текст = ""; continue
        if стек:                                          # внутри вставки
            вид, нач, скобок = стек[-1]
            скобок += (c == "(") - (c == ")")
            if скобок == 0: стек.pop()
            else: стек[-1] = (вид, нач, скобок)
        i += 1
    return [x for x in out if re.search("[а-яё]", x["t"], re.I)]


def видно(файлы, где=None):
    """[{f, l, t}] — всё, что видит человек. где: имя → путь к подменённому файлу (порчи)."""
    где, out, в_node = где or {}, [], []
    for f in файлы:
        путь = Path(где.get(f, КОРЕНЬ / f))
        if f.endswith((".html", ".js", ".mjs")):
            в_node.append([f, str(путь)])
            continue
        src = путь.read_text(encoding="utf-8")
        if f.endswith(".py"):
            out += питон(f, src)
        elif f.endswith(".swift"):
            out += свифт(f, src)
        else:
            out += [{"f": f, "l": i, "t": t.strip()} for i, t in enumerate(re.sub(r"<!--.*?-->|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), src, flags=re.S).split("\n"), 1)
                    if re.search("[а-яё]", t, re.I)]
    if в_node:
        r = subprocess.run(["node", "--expose-internals", "-e", РАЗБОР], input=json.dumps(в_node), capture_output=True, text=True, timeout=300)
        if r.returncode:
            raise RuntimeError("страницы не разобраны: нужен node со встроенным acorn (--expose-internals)\n" + r.stderr[-800:])
        out += json.loads(r.stdout)
    return out


def старые(строки):
    """Где осталось старое слово: [(файл, строка, слово, сам текст)], исключения — отдельно."""
    нашлось, взято = [], set()
    for x in строки:
        if "t" not in x:
            continue
        for кусок in x["t"].split("\n"):
            if not ЛЮБОЕ.search(кусок):
                continue
            ключ = (x["f"], кусок)
            if ключ in ИСКЛЮЧЕНИЯ:
                взято.add(ключ)
                continue
            какие = [k for k, р in СЛОВО.items() if р.search(кусок)]
            m = ЛЮБОЕ.search(кусок)
            нашлось.append((f"{x['f']}:{x['l']}", "/".join(какие), кусок[max(0, m.start() - 40):m.end() + 40].strip()))
    return нашлось, взято


# ── В. проверка не слепая ──────────────────────────────────────────────────
ПРИМЕРЫ = {
    "a.js": ("const a = 'Новый сотрудник';", "const b = `В группе ${n} работников`;", "x('Поиск', {label: 'Весь персонал'});", "t = cond ? 'Передать коллеге' : '';", "b = '<b>Бригада</b>';",
             "tabs = ['Люди', 'В сети'];", "add('Добавить человека');", "say('Людей в штате нет');"),
    "b.html": ("<p>Список сотрудников</p>", "<input placeholder=\"Имя сотрудника\">", "<button aria-label='Бригада'></button>", "<script>t('сотрудник')</script>",
               "<style>.x::after{content:'персонал'}</style>", "<option>Люди</option>"),
    "c.py": ("x = 'нет такого сотрудника'", "y = f'работник {n}'", "raise E(403, 'Коллега уже ведёт')"),
    "d.swift": ('let a = "Новый сотрудник"', 'Text("Бригада \\(n)")', 'let s = """\nВесь персонал\n"""', 'f("\\(x ? "сотрудник" : "")")'),
}
ТИХИЕ = {
    "a.js": ("// новый сотрудник", "/* бригада */ f()", "const сотрудник = 1;", "const o = {сотрудник: 1};", "s = '<!-- сотрудник --><b>Команда</b>';", "t = 'Персональный оффер';",
             "n + ' человек'", "t = 'Это разные люди, а имя одно';", "u = 'Другой человек';", "t = 'Сотрудничество с баром';", "t = 'Ждём команду · 3 человека';"),
    "b.html": ("<!-- сотрудник -->", "<style>/* персонал */ .a{color:red}</style>", "<i data-kw=\"люди сотрудники\">Команда</i>", "<p>Персональная скидка</p>"),
    "c.py": ("def f():\n    '''Имя сотрудника.'''\n    return 1", "# бригада", "сотрудник = 1", "x = 'персональный'"),
    "d.swift": ("// сотрудник", "/* бригада /* персонал */ люди */ let a = 1", "/// Код сотрудника\nlet b = 2", 'let u = "https://ambar" // сотрудник'),
}


def примеры(набор):
    """Каждый пример — своим файлом: попало ли в него старое слово."""
    out = {}
    with tempfile.TemporaryDirectory() as d:
        где = {}
        for имя, куски in набор.items():
            for i, кусок in enumerate(куски):
                f = f"{i:02d}-{имя}"
                (Path(d) / f).write_text(кусок, encoding="utf-8")
                где[f] = str(Path(d) / f)
        плохо = {x[0].split(":")[0] for x in старые(видно(list(где), где))[0]}
        for имя, куски in набор.items():
            out[имя] = [f"{i:02d}-{имя}" in плохо for i in range(len(куски))]
    return out


# ── Г. новые названия ──────────────────────────────────────────────────────
def названия():
    star, бюджет, хаб, связь = читать("owner/index.html"), читать("owner/ambar-budget.mjs"), читать("vendor/ambar-hub.js"), читать("vendor/ambar-team.js")
    m = re.search(r"^function fbStaffPill\(n\)\{\n.*?\n\}", star, re.M | re.S)
    r = subprocess.run(["node", "-e", "const IC = () => '<svg></svg>';\n" + (m.group(0) if m else "") + "\nprocess.stdout.write([1, 19].map(n => fbStaffPill(n).replace(/<[^>]*>/g, ' ').replace(/\\s+/g, ' ').trim()).join('|'));"],
                       capture_output=True, text=True, timeout=60)
    eq("Г1 число в шапке «Зарплат» — «Команда · 19»", r.stdout, "Команда · 1|Команда · 19")
    eq("Г2 завести человека — «Добавить в команду»: ведомость, прежняя форма бюджета, «Бюджет», «Районы»",
       (star.count("<span>Добавить в команду</span>"), бюджет.count("'Добавить в команду'"), хаб.count("'Добавить в команду'")), (2, 2, 2))
    eq("Г3 окно — «Новый в команде»: ведомость и «Бюджет»", (star.count(">Новый в команде</h2>"), бюджет.count(">Новый в команде</h2>")), (1, 1))
    eq("Г4 поиск — «Поиск по команде»: штрафы, «Бюджет», «Районы», «Связь»",
       [t.count("Поиск по команде") > 0 for t in (star, бюджет, хаб, связь)], [True] * 4)
    eq("Г5 то же имя второй раз — одними словами", star.count("Такое имя уже есть в команде"), 2)
    eq("Г6 локатор: первая вкладка — «Команда»", читать("vendor/ambar-locator.js").count("['Команда','В сети','Устройства']"), 2)
    опер = читать("operator/index.html")
    eq("Г7 оператор: кто на смене — «Команда»", (опер.count(">Команда</button>"), опер.count("<span>Команда · ${")), (1, 1))
    eq("Г8 чужая бронь без имени — «кто-то из команды»: страница и сервер", (star.count("'кто-то из команды'"), читать("qr_routes.py").count('"кто-то из команды"')), (1, 2))


# ── П. порчи: (что сломали, где, было, стало) ──────────────────────────────
ПОРЧИ = [
    ("пилюля снова считает сотрудников", "owner/index.html", "<i>Команда ·</i><b>${n}</b>", "<b>${n}</b><i>сотрудников</i>"),
    ("окно ведомости", "owner/index.html", ">Новый в команде</h2>", ">Новый сотрудник</h2>"),
    ("подпись кнопки для чтения с экрана", "owner/index.html", 'aria-label="Роль в команде" hidden><option', 'aria-label="Роль сотрудника" hidden><option'),
    ("вкладка «Люди» в локаторе", "vendor/ambar-locator.js", "el,['Команда','В сети'", "el,['Люди','В сети'"),
    ("«Бригада» у оператора", "operator/index.html", ">Команда</button>", ">Бригада</button>"),
    ("«Добавить человека» в «Бюджете»", "owner/ambar-budget.mjs", "pay:'Добавить в команду'", "pay:'Добавить человека'"),
    ("имя уехавшего в «Районах»", "vendor/ambar-hub.js", "'$1Уехавший')", "'$1Сотрудник')"),
    ("человек без имени в «Связи»", "vendor/ambar-team.js", "name:'Кто-то из команды'", "name:'Сотрудник'"),
    ("человек без имени в звонках", "vendor/ambar-calls-ui.js", "name||'Кто-то из команды'", "name||'Сотрудник'"),
    ("обращение передают коллеге", "vendor/ambar-support.js", "['transfer','swap','Передать оператору']", "['transfer','swap','Передать коллеге']"),
    ("отказ сервера «Связи»", "team_core.py", '"Сейчас не в команде"', '"Сотрудник сейчас не работает"'),
    ("чужая бронь", "qr_routes.py", '"кто-то из команды",\n', '"другой сотрудник",\n'),
    ("бот поддержки", "support_bot.py", "обращение ведёт другой оператор", "обращение ведёт другой сотрудник"),
    ("приложение для айфона", "ios/STAR/App/Shell.swift", "import UIKit\n", "import UIKit\nlet плохо = \"Список сотрудников\"\n"),
]


def порча(п):
    имя, f, было, стало = п
    src = читать(f)
    # место берём первое: одинаковых подписей бывает несколько, вернуть старое слово достаточно в одной
    if "${" in было or "<option" in было:
        было = было.replace("<option", "")
        стало = стало.replace("<option", "")
    if было not in src:
        return имя, "НЕ СЛОМАНО: места нет"
    with tempfile.TemporaryDirectory() as d:
        путь = Path(d) / Path(f).name
        путь.write_text(src.replace(было, стало, 1), encoding="utf-8")
        строки = видно([f], {f: str(путь)})
        if any("bad" in x for x in строки):
            return имя, "ОБРЫВ: код не разбирается"
        return имя, "поймана" if старые(строки)[0] else "ПРОПУЩЕНА"


def main():
    арг = {a.split("=")[0]: a.partition("=")[2] for a in sys.argv[1:]}
    файлы = все_файлы()
    смотрим = наши(файлы)
    строки = видно(смотрим)
    нашлось, живые = старые(строки)
    if "--список" in арг:
        for x in нашлось:
            print(*x, sep=" | ")
        print("всего", len(нашлось))
        return 0
    if "--порча" not in арг:
        print("\nА. Старых слов на экранах нет")
        папки = {(f.split("/")[0] if "/" in f else "") for f in файлы if f.endswith((".html", ".js", ".mjs", ".swift")) and not f.split("/")[0].startswith(".")}
        eq("А0 все папки со страницами известны", sorted(папки - set(СМОТРИМ) - set(МИМО)), [])
        for папка, что in СМОТРИМ.items():
            eq(f"А {что}", [x for x in нашлось if (x[0].split("/")[0] if "/" in x[0] else "") == папка], [])
        print("\nБ. Исключения")
        eq("Б1 каждое ещё живо — мёртвых в списке нет", sorted(k for k in ИСКЛЮЧЕНИЯ if k not in живые), [])
        eq("Б2 у каждого есть причина", [k for k, v in ИСКЛЮЧЕНИЯ.items() if len(v) < 15], [])
        print("\nВ. Проверка не слепая")
        eq("В1 всё разобрано", [(x["f"], x["l"], x["bad"]) for x in строки if "bad" in x], [])
        по = {}
        for x in строки:
            if "t" in x:
                по[x["f"]] = по.get(x["f"], 0) + 1
        крупные = ("owner/index.html", "operator/index.html", "driver/index.html", "owner/ambar-budget.mjs", "vendor/ambar-hub.js", "vendor/ambar-team.js", "vendor/ambar-support.js",
                   "vendor/ambar-calls-ui.js", "vendor/ambar-locator.js", "driver_bot.py", "team_core.py")
        eq("В2 в каждой странице и модуле строки нашлись", [f for f in крупные if по.get(f, 0) < 25], [])
        for имя, видит in примеры(ПРИМЕРЫ).items():
            eq(f"В3 {имя[2:]}: старое слово видно в любом месте", [p for p, v in zip(ПРИМЕРЫ[имя], видит) if not v], [])
        for имя, видит in примеры(ТИХИЕ).items():
            eq(f"В4 {имя[2:]}: пояснения, имена в коде и другие слова — не в счёт", [p for p, v in zip(ТИХИЕ[имя], видит) if v], [])
        print("\nГ. Новые названия")
        названия()
    мимо = []
    if "--без-порч" not in арг:
        print("\nП. Порчи")
        взято = [п for п in ПОРЧИ if арг.get("--порча", "").lower() in п[0].lower()]
        with ThreadPoolExecutor(4) as пул:
            for имя, итог in пул.map(порча, взято):
                print(f"  {'ok  ' if итог == 'поймана' else 'FAIL'} {имя}: {итог}", flush=True)
                if итог != "поймана":
                    мимо.append(имя)
        print(f"порч {len(взято)}, поймано {len(взято) - len(мимо)}")
    print(f"\nпунктов {ВСЕГО[0]}, провалено {len(FAIL)}" + (f"; порчи мимо: {', '.join(мимо)}" if мимо else ""))
    return 1 if FAIL or мимо else 0


if __name__ == "__main__":
    sys.exit(main())
