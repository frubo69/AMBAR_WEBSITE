"""«Бюджет» → «Аренда машин» и «Аренда офисов» (билдинги): строка депозита под рентом и зданием
снова оформлена (владелец, 14 дек 2026, на вопрос «Чинить строку депозита на страницах «Бюджета»?»:
«Да, чинить»).

С 96faf8b (2 дек 2026) страницы бюджета рисовали строку «РП−» (.rp-deposit-line), а её стили есть
только внутри #ambar-rp-design: на бюджете выходил голый текст «Депозитнет Внести» у левого края
карточки, кнопка без фона и рамки. Теперь у бюджета своя строка fbBudDepRow — вид, какой был до
2 дек, кнопка сплошная; на «РП−» строка прежняя (fbBldDepRow).

  • fbBudDepRow: «Депозит» («Аванс» у группы auto), под ним что с ним: «лежит с …», «вернулся»,
    «сгорел» / «зачтён», «удержан», «нет»; у лежащего справа сумма. Кнопка «Забрать» / «Внести» —
    тот же fbDepGo(…, 'ret' / 'add'), что на «РП−». Депозиты — по id статьи и по названию (прошлые
    месяцы); лежат два — сумма обоих, «лежит с» — с первого дня;
  • статья не из групп депозитов — строки нет;
  • «РП−»: fbBldDepRow даёт ровно то же, что до правки (сверка с прежним текстом функции);
  • fbCarPage(b) — у каждого рента строка бюджета; fbRentPage(b) — у каждого билдинга, у офиса нет;
    строки «РП−» на страницах бюджета нет;
  • CSS: у классов строки бюджета есть правила вне #ambar-rp-design; кнопка непрозрачная, без rgba
    (владелец, 1 дек 2026: без полупрозрачных кнопок).

    python3 tools/test_budget_dep_row.py
"""
import json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAIL = []


def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(re.escape(head) + r".*?\n\}\n", src, re.S)
    return m.group(0) if m else None


def _line(src, head):
    """Объявление в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


# Строка «РП−» до правки 14 дек 2026 — дословно (кроме имени): fbBldDepRow обязана давать то же самое.
OLD_RP_ROW = r"""function oldBldDepRow(b, l){
  if(!l || !FB_DEP_GROUPS.includes(l.group)) return '';
  const deps = fbLineDeps(b, l), open = deps.filter(x => x.open), bal = open.reduce((a, x) => a + (+x.left || 0), 0);
  const since = open.length ? open.map(x => x.day).sort()[0] : '';
  const t = fbDepT(l);
  // закрытый — чем закончился последний: сгорел в оплату, удержан, вернулся
  const last = deps.slice().sort((x, y) => (y.last || y.day).localeCompare(x.last || x.day))[0];
  const was = !last ? 'нет' : last.used ? (l.group === 'auto' ? 'зачтён' : 'сгорел') : last.lost && !last.back ? 'удержан' : 'вернулся';
  return `<div class="rp-deposit-line"><span>${t}<strong>${bal > 0 ? `${fbFmt(bal)} AED · лежит с ${escS(fbDayT(since))}` : was}</strong></span>
    <button type="button" class="rp-action rp-secondary" data-l="${escS(l.id)}" onclick="fbDepGo(this.dataset.l, ${bal > 0 ? "'ret'" : "'add'"})">${bal > 0 ? 'Забрать' : 'Внести'}</button></div>`;
}
"""


def страница(src):
    print("── строка депозита: бюджет и «РП−» ───────────────────────────")
    части = {"группы депозитов": _line(src, "const FB_DEP_GROUPS = "),
             "подпись": _line(src, "function fbDepT(l){"),
             "депозиты статьи": _fn(src, "function fbLineDeps(b, l){"),
             "состояние": _fn(src, "function fbDepState(b, l){"),
             "строка «РП−»": _fn(src, "function fbBldDepRow(b, l){"),
             "строка бюджета": _fn(src, "function fbBudDepRow(b, l){"),
             "«Аренда машин» бюджета": _fn(src, "function fbCarPage(b){"),
             "«Аренда офисов» бюджета": _fn(src, "function fbRentPage(b){")}
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    if нет:
        return
    js = r"""
const escS = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
const fbFmt = v => String(Math.round(v)).replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
const fbDayT = d => 'день ' + d;
const FB = {edit: null};
const fbTile = (t) => '<T ' + t + '>', fbCapT = t => '<CAP ' + t + '>', fbNewRow = k => '<NEW ' + k + '>', _FB_PLUS = '+';
const fbLineRow = (l) => '<ROW ' + l.id + '>', fbBldName = l => l.office ? 'Офис' : l.name;
%s
%s
const L = {
  A: {id: 'LA', name: 'Тест-рент Альфа', group: 'car'}, B: {id: 'LB', name: 'Тест-рент Бета', group: 'car'},
  C: {id: 'LC', name: 'Тест-рент Гамма', group: 'car'}, U: {id: 'LU', name: 'Аренда здание', group: 'rent'},
  S: {id: 'LS', name: 'Страховка', group: 'auto'}, X: {id: 'LX', name: 'Тест-рент Икс', group: 'car'},
  Z: {id: 'LZ', name: 'Тест-рент Зет', group: 'car'}, O: {id: 'LO', name: 'Аренда офис', group: 'rent', office: true},
  F: {id: 'LF', name: 'Бензин'}, Q: {id: 'L"<', name: 'Тест-рент <b>', group: 'car'}};
const deposits = [
  // A: лежат два — этого месяца и прошлого (по названию статьи), «лежит с» — с первого дня
  {id: 'd1', line: 'LA', open: true, left: 3000, amount: 3000, day: '2026-12-02'},
  {id: 'd0', line: 'OLD', line_name: 'Тест-рент Альфа', open: true, left: 2000, amount: 2500, used: 500, day: '2026-11-23'},
  // B: вернули; U: сгорел в оплату; S: аванс зачтён; X: удержали; Z: сначала сгорел, потом новый вернули — по последнему
  {id: 'd2', line: 'LB', open: false, left: 0, amount: 3000, back: 3000, day: '2026-11-03', last: '2026-12-10'},
  {id: 'd3', line: 'LU', open: false, left: 0, amount: 2500, used: 2500, day: '2026-11-18', last: '2026-12-11'},
  {id: 'd4', line: 'LS', open: false, left: 0, amount: 900, used: 900, day: '2026-11-01', last: '2026-11-20'},
  {id: 'd5', line: 'LX', open: false, left: 0, amount: 1000, lost: 1000, day: '2026-10-01', last: '2026-10-30'},
  {id: 'd6', line: 'LZ', open: false, left: 0, amount: 800, used: 800, day: '2026-09-01', last: '2026-09-30'},
  {id: 'd7', line: 'LZ', open: false, left: 0, amount: 600, back: 600, day: '2026-10-05', last: '2026-11-02'},
  {id: 'd8', line: 'L"<', open: true, left: 700, amount: 700, day: '2026-12-01'}];
const b = {budget: {lines: Object.values(L), car: {plan: 1}, rent: {plan: 1}}, deposits};
const out = {bud: {}, same: {}, rp: {}};
for(const [k, l] of Object.entries(L)){
  out.bud[k] = fbBudDepRow(b, l);
  out.rp[k] = fbBldDepRow(b, l);
  out.same[k] = fbBldDepRow(b, l) === oldBldDepRow(b, l);
}
out.noLine = [fbBudDepRow(b, null), fbBldDepRow(b, null)];
out.noDeps = fbBudDepRow({budget: b.budget}, L.A);
out.car = fbCarPage(b);
out.rentPage = fbRentPage(b);
console.log(JSON.stringify(out));
""" % ("".join(части[k] for k in ("группы депозитов", "подпись", "депозиты статьи", "состояние", "строка «РП−»",
                                  "строка бюджета", "«Аренда машин» бюджета", "«Аренда офисов» бюджета")), OLD_RP_ROW)
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js)
    try:
        r = subprocess.run(["node", f.name], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(f.name)
    if r.returncode != 0:
        eq("узел исполнил код страницы", r.stderr.strip()[-600:], "")
        return
    o = json.loads(r.stdout.strip().splitlines()[-1])

    def разбор(html):
        """Строка бюджета → (подпись, что с ним, сумма или None, кнопка, вызов)."""
        m = re.fullmatch(r'<div class="fb-e fb-depsub"><span class="fb-e-b"><b>(.*?)</b><i>(.*?)</i></span>'
                         r'(?:<b class="fb-e-v">(.*?)<u>AED</u></b>)?\s*'
                         r'<button type="button" class="fb-depgo" data-l="(.*?)" onclick="(.*?)">(.*?)</button></div>', html, re.S)
        return m and (m.group(1), m.group(2), m.group(3), m.group(6), m.group(4), m.group(5))

    eq("лежат два (свой и прошлого месяца по названию): сумма обоих, «лежит с» — с первого дня, «Забрать»",
       разбор(o["bud"]["A"]), ("Депозит", "лежит с день 2026-11-23", "5 000", "Забрать", "LA", "fbDepGo(this.dataset.l, 'ret')"))
    eq("вернули — «вернулся», без суммы, «Внести»",
       разбор(o["bud"]["B"]), ("Депозит", "вернулся", None, "Внести", "LB", "fbDepGo(this.dataset.l, 'add')"))
    eq("ушёл в оплату — «сгорел»", разбор(o["bud"]["U"])[:2], ("Депозит", "сгорел"))
    eq("у группы auto — «Аванс» и «зачтён»", разбор(o["bud"]["S"])[:2], ("Аванс", "зачтён"))
    eq("удержали без возврата — «удержан»", разбор(o["bud"]["X"])[:2], ("Депозит", "удержан"))
    eq("закрытых два — по последнему: вернулся", разбор(o["bud"]["Z"])[:2], ("Депозит", "вернулся"))
    eq("депозита не было — «нет» и «Внести»",
       разбор(o["bud"]["C"]), ("Депозит", "нет", None, "Внести", "LC", "fbDepGo(this.dataset.l, 'add')"))
    eq("книга без списка депозитов — «нет», строка не падает", разбор(o["noDeps"])[1:4], ("нет", None, "Внести"))
    eq("статья не из групп депозитов («Бензин») — строки нет", (o["bud"]["F"], o["rp"]["F"]), ("", ""))
    eq("без статьи — пусто", o["noLine"], ["", ""])
    eq("id статьи в кнопке экранирован", 'data-l="L&quot;&lt;"' in o["bud"]["Q"], True)
    eq("«РП−» (fbBldDepRow) — ровно то же, что до правки, на всех статьях", o["same"], {k: True for k in o["same"]})
    eq("«РП−» — своя строка .rp-deposit-line, не бюджетная",
       (o["rp"]["A"].startswith('<div class="rp-deposit-line">'), "fb-depsub" in o["rp"]["A"]), (True, False))

    car, rent = o["car"], o["rentPage"]
    eq("«Аренда машин» бюджета: у каждого рента строка бюджета сразу под его строкой",
       all(f"<ROW {l}><div class=\"fb-e fb-depsub\">" in car for l in ("LA", "LB", "LC", "LX", "LZ")), True)
    eq("«Аренда машин» бюджета: строки «РП−» нет", "rp-deposit-line" in car, False)
    eq("«Аренда офисов» бюджета: у здания — строка бюджета", '<ROW LU><div class="fb-e fb-depsub">' in rent, True)
    eq("«Аренда офисов» бюджета: у офиса строки нет", ("<ROW LO></div>" in rent, '<ROW LO><div class="fb-e fb-depsub">' in rent), (True, False))
    eq("«Аренда офисов» бюджета: строки «РП−» нет", "rp-deposit-line" in rent, False)


def стили(src):
    print("── стили строки бюджета ───────────────────────────────────────")
    css = "\n".join(re.findall(r"<style[^>]*>(.*?)</style>", src, re.S))
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    правила = []                                         # (селекторы, тело) верхнего уровня и внутри @media
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        правила.append(([s.strip() for s in m.group(1).split(",")], m.group(2)))

    def свои(cls):
        """Правила, где класс стоит в селекторе не под #ambar-rp-design."""
        return [(sel, body) for sels, body in правила for sel in sels
                if re.search(r"\." + re.escape(cls) + r"(?![\w-])", sel) and "#ambar-rp-design" not in sel]

    for cls in ("fb-e", "fb-e-b", "fb-e-v", "fb-depsub", "fb-depgo"):
        eq(f".{cls} оформлен и вне «РП−»", bool(свои(cls)), True)
    кнопка = " ".join(body for sel, body in свои("fb-depgo") if re.fullmatch(r"\.fb-depgo", sel))
    eq("кнопка: своя заливка и рамка", ("background:" in кнопка, "border:" in кнопка), (True, True))
    заливка = re.findall(r"(?:^|;)\s*(background[\w-]*|border[\w-]*|opacity)\s*:([^;]*)", кнопка)
    eq("кнопка непрозрачная: в фоне и рамке ни rgba, ни transparent, прозрачности нет",
       [(k, v) for k, v in заливка if k == "opacity" or re.search(r"rgba|hsla|transparent", v)], [])
    строка = " ".join(body for sel, body in свои("fb-depsub") if re.fullmatch(r"\.fb-depsub", sel))
    eq("строка: отступ слева как у строки статьи (16px)", "padding:6px 12px 8px 16px" in строка, True)


if __name__ == "__main__":
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    страница(src)
    стили(src)
    print()
    if FAIL:
        print(f"НЕ СОШЛОСЬ: {len(FAIL)} — " + "; ".join(FAIL))
        sys.exit(1)
    print("ВСЁ СОШЛОСЬ")
