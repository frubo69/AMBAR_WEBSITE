# -*- coding: utf-8 -*-
"""Кнопка «Написать в поддержку» на экранах, куда клиент упирается до входа (index-6.html).

С 22 авг по 27 дек 2026 на экранах «Ожидайте подтверждения» и «Верификация отклонена» она звала
openSupportChat(event), а функций с этим именем в странице было две: победила нижняя — чат внутри
приложения. Он открывался под экраном проверки, с заказом «#[object PointerEvent]», и клиент видел
его, как только проверка проходила. Повтор имён ловит tools/test_html_fn_dups.py, здесь — сами кнопки.

  А  обе ссылки ведут в бот поддержки, нажатие зовёт openSupportBot, все функции экрана на месте;
  Б  в телеграме — чат открыт его средствами один раз, сама ссылка не срабатывает;
  В  телеграма нет, старый или отказал — ссылка открывается сама, ошибки нет;
  Г  кнопка бана — туда же;
  Д  чат внутри приложения отсюда не открывается и нигде не получает событие вместо заказа;
  Е  подписи обеих кнопок — на языке клиента.
Код — настоящий, из страницы, исполняется в node. Порчи: каждая должна дать провал пунктом при
целом сценарии (обрыв — не поимка).

    python3 tools/test_support_wall.py
"""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

СТРАНИЦА = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index-6.html")
БОТ = "https://t.me/ambar_support_bot"

СЦЕНАРИЙ = r"""
const {код, кнопки} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
function мир(вид, язык, память){
  const лог = {телеграм: [], окном: [], внутри: []}, узлы = {}, слушают = {};
  const el = id => узлы[id] || (узлы[id] = {id, textContent: '', value: '', placeholder: '', style: {}, addEventListener(т, f){ слушают[id] = f; }});
  const tg = {есть: {openTelegramLink: u => { лог.телеграм.push(u); }}, старый: {}, отказ: {openTelegramLink(){ throw new Error('WebAppTgUrlInvalid'); }}, нет: null}[вид];
  const window = {open: u => { лог.окном.push(u); }}, document = {getElementById: el}, localStorage = {getItem: k => (память || []).includes(k) ? '1' : null};
  const стр = new Function('tg', 'window', 'document', 'localStorage', 'el', 'lang', '_внутри',
    'let _cryptoVerifyCtx = null; const _hideAllVerifySteps = () => {}, _startVerifyPoll = () => {}, _loadVerifyDraft = () => null, _applyVerifyDraft = () => {}, pickVerifySource = () => {};\n'
    + 'function openSupportChat(x){ _внутри.push(String(x)); }\n' + код
    + '\nreturn {нажать(текст, event){ return eval(текст); }, _showBanWall, showVerifyWall};')(tg, window, document, localStorage, el, язык, лог.внутри);
  return {лог, el, слушают, стр};
}
const out = {нажатия: {}, бан: {}, подписи: {}};
for(const вид of ['есть', 'старый', 'отказ', 'нет'])
  кнопки.forEach((к, i) => {
    const м = мир(вид, 'ru'); let отменена = 0, ошибка = '';
    try{ м.стр.нажать(к.onclick, {type: 'click', currentTarget: {href: к.href}, preventDefault(){ отменена++; }, toString(){ return '[object PointerEvent]'; }}); }catch(e){ ошибка = String(e.message || e); }
    out.нажатия[вид + i] = {...м.лог, отменена, ошибка};
  });
for(const вид of ['есть', 'нет']){ const м = мир(вид, 'ru'); м.стр._showBanWall(); м.слушают['ban-support-btn'](); out.бан[вид] = м.лог; }
for(const язык of ['ru', 'en'])
  for(const [шаг, ключ] of [['wait', 'ambar_verify_requested'], ['declined', 'ambar_verify_declined']]){
    const м = мир('есть', язык, [ключ]); м.стр.showVerifyWall(false);
    out.подписи[язык + ' ' + шаг] = [м.el('verify-wall').style.display, м.el('verify-' + шаг).style.display, м.el('verify-' + шаг + '-btn-text').textContent];
  }
process.stdout.write(JSON.stringify(out));
"""


def функция(src, имя):
    """Настоящая функция верхнего уровня; при повторе имени — нижняя: в браузере побеждает она."""
    m = list(re.finditer(rf"^function {имя}\(.*?^}}\n", src, re.S | re.M))
    return m[-1].group(0) if m else ""


def проверить(src):
    стена = src[src.index('<div id="verify-wall"'):src.index("<!-- Verification declined -->")] + src[src.index("<!-- Verification declined -->"):][:4000].split("\n</div>\n")[0]
    кнопки = [{"href": re.search(r'href="([^"]*)"', a).group(1), "onclick": (re.search(r'onclick="([^"]*)"', a) or ["", ""])[1], "target": 'target="_blank"' in a,
               "span": re.search(r'<span id="([^"]*)"', a).group(1)} for a in re.findall(r"<a [^>]*>.*?</a>", стена, re.S)]
    код = "".join(функция(src, n) for n in ("openSupportBot", "_showBanWall", "showVerifyWall"))
    r = subprocess.run(["node", "-e", СЦЕНАРИЙ], capture_output=True, text=True, timeout=60, input=json.dumps({"код": код, "кнопки": кнопки}))
    if r.returncode or not r.stdout:
        raise RuntimeError((r.stderr or "нет ответа")[-300:])
    о, пункты = json.loads(r.stdout), []

    def eq(п, дали, ждём):
        пункты.append((п, дали == ждём, дали, ждём))
    eq("А на экране проверки две кнопки поддержки: ожидание и отказ", [к["span"] for к in кнопки], ["verify-wait-btn-text", "verify-declined-btn-text"])
    eq("А обе — ссылки на бот поддержки в новом окне", [(к["href"], к["target"]) for к in кнопки], [(БОТ, True)] * 2)
    зовут = sorted({n for t in re.findall(r'onclick="([^"]*)"', стена) for n in re.findall(r"([A-Za-z_$][\w$]*)\(", t)})
    eq("А каждая функция, которую зовут с экрана проверки, в странице одна", ("openSupportBot" in зовут, [n for n in зовут if len(re.findall(rf"^(?:async )?function {n}\(", src, re.M)) != 1]), (True, []))
    for i, что in enumerate(("ожидание", "отказ")):
        eq(f"Б {что}: в телеграме чат бота открыт один раз, ссылка сама не срабатывает", о["нажатия"][f"есть{i}"], {"телеграм": [БОТ], "окном": [], "внутри": [], "отменена": 1, "ошибка": ""})
        for вид, слово in (("нет", "телеграма нет"), ("старый", "телеграм старый"), ("отказ", "телеграм отказал")):
            eq(f"В {что}: {слово} — ссылка откроется сама", о["нажатия"][f"{вид}{i}"], {"телеграм": [], "окном": [], "внутри": [], "отменена": 0, "ошибка": ""})
    eq("Г кнопка бана: в телеграме — его средствами, без него — окном", (о["бан"]["есть"], о["бан"]["нет"]),
       ({"телеграм": [БОТ], "окном": [], "внутри": []}, {"телеграм": [], "окном": [БОТ], "внутри": []}))
    зовущие = [a.strip() for a in re.findall(r"(?<!function )\bopenSupportChat\(([^)]*)\)", src)]
    eq("Д чату внутри приложения передают заказ или 'general', но не событие", (len(зовущие) >= 4, [a for a in зовущие if re.search(r"\b(event|e|ev)\b", a)]), (True, []))
    for язык, подпись in (("ru", "Написать в поддержку"), ("en", "Contact support")):
        for шаг, что in (("wait", "ожидание"), ("declined", "отказ")):
            eq(f"Е {что}, язык {язык}: экран открыт, подпись кнопки — «{подпись}»", о["подписи"][f"{язык} {шаг}"], ["flex", "flex", подпись])
    return пункты


def _раз(s, было, стало, раз=1):
    assert s.count(было) == раз, f"место порчи встречается {s.count(было)} раз: {было[:60]}"
    return s.replace(было, стало, 1)


СТРОКА = "    if(tg&&tg.openTelegramLink){tg.openTelegramLink(e.currentTarget.href);e.preventDefault();}\n"
ПОРЧИ = (
    ("кнопка ожидания снова зовёт чат внутри приложения", lambda s: _раз(s, 'onclick="openSupportBot(event)"', 'onclick="openSupportChat(event)"', 2)),
    ("обе функции снова зовутся одинаково", lambda s: s.replace("openSupportBot", "openSupportChat")),
    ("ссылка не отменяется — чат откроется дважды", lambda s: _раз(s, СТРОКА, СТРОКА.replace("e.preventDefault();", ""))),
    ("ссылка отменена раньше, чем телеграм открыл чат", lambda s: _раз(s, СТРОКА, "    if(tg&&tg.openTelegramLink){e.preventDefault();tg.openTelegramLink(e.currentTarget.href);}\n")),
    ("ссылка отменяется и без телеграма", lambda s: _раз(s, СТРОКА, "    e.preventDefault();if(tg&&tg.openTelegramLink)tg.openTelegramLink(e.currentTarget.href);\n")),
    ("телеграм ищут в window.tg, а его там нет", lambda s: _раз(s, СТРОКА, СТРОКА.replace("if(tg&&", "if(window.tg&&"))),
    ("отказ телеграма роняет нажатие", lambda s: _раз(s, "  try{\n" + СТРОКА + "  }catch(x){}\n", СТРОКА)),
    ("подпись кнопки ожидания не переводится", lambda s: _раз(s, "  el('verify-wait-btn-text').textContent=ru?'Написать в поддержку':'Contact support';\n", "")),
    ("одна из ссылок ведёт не в тот бот", lambda s: _раз(s, f'<a id="verify-declined-btn" href="{БОТ}"', '<a id="verify-declined-btn" href="https://t.me/ambar_bot"')),
    ("кнопка бана телеграма не видит", lambda s: _раз(s, f"    if(tg&&tg.openTelegramLink) tg.openTelegramLink('{БОТ}');", f"    if(window.tg&&tg.openTelegramLink) tg.openTelegramLink('{БОТ}');")),
    # «Общий вопрос» открывают два места — кнопка в шапке и строка профиля (с 28 дек 2026 сразу, без шторки).
    ("«Общий вопрос» получает событие вместо заказа", lambda s: _раз(s, "openSupportChat('general')", "openSupportChat(event)", 2)),
)


def main():
    src = open(СТРАНИЦА, encoding="utf-8").read()
    пункты, плохо = проверить(src), 0
    for имя, ok, дали, ждём in пункты:
        print(("  ok   " if ok else "  ПРОВАЛ ") + имя + ("" if ok else f": {дали!r} ≠ {ждём!r}"))
        плохо += not ok

    def одна(порча):
        try:
            return порча[0], [п for п, ok, _, _ in проверить(порча[1](src)) if not ok], None
        except Exception as e:
            return порча[0], [], str(e)[:200]
    with ThreadPoolExecutor(4) as x:
        for имя, упали, сбой in x.map(одна, ПОРЧИ):
            if сбой or not упали:
                print(f"  ПРОВАЛ порча «{имя}» " + (f"оборвала сценарий — это не поимка: {сбой}" if сбой else "не поймана")); плохо += 1
            else:
                print(f"  ok   порча «{имя}» поймана ({len(упали)}): {упали[0]}")
    print()
    print(f"ПРОВАЛОВ: {плохо}" if плохо else f"ВСЁ ВЕРНО — пунктов {len(пункты)}, порч поймано {len(ПОРЧИ)} из {len(ПОРЧИ)}")
    return 1 if плохо else 0


if __name__ == "__main__":
    sys.exit(main())
