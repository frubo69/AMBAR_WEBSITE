"""STAR → «Выручка» (сбор выручки), карточка района: строка «Расходы за смену»
без числа (владелец, 10 дек 2026: «почему в сборе выручки пишет расходы смены
ноль / пусть не пишет значени цифрой пусит пишет просто расходы смены»).

Было: «Расходы за смену 0» — число записей расхода сегодняшней смены района.
У идущей смены страница расходы дня не показывает вовсе, поэтому там всегда
стоял ноль, хотя внутри строки перечислены расходы перенесённых дней; у
закрытой смены стояло «3» — три записи, а не дирхамы.

Проверяем исполнением настоящего кода страницы: из owner/index.html вынимаются
sdcExpenses и sdcItem.

  A. Смена идёт, район везёт перенос с расходом: в заголовке только слова,
     внутри — расход перенесённого дня.
  B. Смена закрыта, три записи расхода: в заголовке только слова, записи и
     сумма внутри на месте.
  C. Расходы ждут решения: в заголовке «ждут согласования», без числа (владелец,
     11 дек 2026: «пусть вообще не пишет там количество, пусть просто пишет
     расходы ждут согласования»; до того стояло «2 ждут»).
  D. Расходов нет: в заголовке только слова, внутри «Расходов за смену не было».
  E. Заголовок по-прежнему из трёх частей (слова, место под «ждут», стрелка) —
     сетка строки на три колонки; кнопка «Расходы смены» внутри на месте.

    python3 tools/test_collection_exp_title.py
"""
import json, os, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


УЗЕЛ = r"""
const fs = require('fs');
const src = fs.readFileSync(process.argv[2], 'utf8');
const need = (re, what) => { const m = src.match(re);
  if(!m){ console.log(JSON.stringify({error: 'на странице нет: ' + what})); process.exit(0); }
  return m[0]; };
const page = [
  need(/\nfunction escS\(s\)\{[^\n]*\}\n/, 'escS'),
  need(/\nfunction sdcExpenses\(x, carry, pendN\)\{[\s\S]*?\n\}\n/, 'sdcExpenses'),
  need(/\nfunction sdcItem\(e\)\{[\s\S]*?\n\}\n/, 'sdcItem'),
].join('\n');
const api = new Function('fmt', 'pluralize', 'luc', '_dayName', '_hm', page + `
  let CR = {day: '2026-12-10', today: '2026-12-10'}; const CR_OPEN = new Set();
  return {sdcExpenses};`)(
  n => String(Math.round(n || 0)), (n, a, b, c) => (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 10 || n % 100 >= 20) ? b : c),
  (name, cls) => `<i data-lucide="${name}"${cls ? ` class="${cls}"` : ''}></i>`,
  d => ({'2026-12-09': '9 декабря', '2026-12-08': '8 декабря'}[d] || d), t => String(t).slice(11, 16));

const text = h => h.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
// Заголовок строки: содержимое <summary>; его части верхнего уровня.
const head = h => { const s = (h.match(/<summary>([\s\S]*?)<\/summary>/) || [, ''])[1];
  const первая = (s.match(/^<span>([\s\S]*?)<\/span>/) || [, null])[1];
  const вторая = (s.match(/^<span>[\s\S]*?<\/span>(<span[^>]*>[\s\S]*?<\/span>)/) || [, null])[1];
  return {слова: первая === null ? null : text(первая), разметка: первая,
          вторая: вторая === null ? null : text(вторая), вторая_вид: (вторая || '').includes('sc-warning') ? 'sc-warning' : '',
          стрелка: /<i data-lucide="chevron-down" class="sc-disclosure"><\/i>$/.test(s.trim()),
          цифры: /\d/.test(text(s.replace(/<span class="sc-warning">[\s\S]*?<\/span>/, '')))}; };
const body = h => text((h.match(/<div class="sc-expense-body">([\s\S]*)<\/div><\/details>/) || [, ''])[1]);

const meal = who => ({id: '', kind: 'meal', kind_t: 'Питание', who, amount: 80, at: '', status: 'approved', note: 'на смене', photo: false});
const out = {};
// A. смена идёт: страница отдаёт расходам пустой сегодняшний день, перенос — с расходом
let h = api.sdcExpenses({id: 'alguses', items: [], spend: 0, spend_card: 0, spend_pending: 0},
                        [{day: '2026-12-09', spend: 365}, {day: '2026-12-08', spend: 160}], 0);
out.A = head(h); out.A_внутри = body(h);
// B. смена закрыта, три записи
h = api.sdcExpenses({id: 'jvc', spend: 240, spend_card: 0, spend_pending: 0,
  items: [meal('Тест-водитель 1'), meal('Тест-водитель 2'),
          {id: 'e1', kind: 'fuel', kind_t: 'Бензин', who: 'Тест-водитель 1', amount: 80, at: '2026-12-10T21:15:00+04:00',
           status: 'approved', note: '', pay: 'cash', nocash: false, bottle: false, photo: true}]}, [], 0);
out.B = head(h); out.B_внутри = body(h);
// C. два расхода ждут решения
h = api.sdcExpenses({id: 'jvc', spend: 160, spend_card: 0, spend_pending: 150,
  items: [meal('Тест-водитель 1'), meal('Тест-водитель 2'),
          {id: 'e2', kind: 'other', kind_t: 'Что-то ещё', who: 'Тест-водитель 1', amount: 100, at: '2026-12-10T22:00:00+04:00', status: 'pending', note: 'мойка'},
          {id: 'e3', kind: 'other', kind_t: 'Что-то ещё', who: 'Тест-водитель 2', amount: 50, at: '2026-12-10T23:00:00+04:00', status: 'pending', note: 'вода'}]}, [], 2);
out.C = head(h);
// D. расходов нет
h = api.sdcExpenses({id: 'tecom', items: [], spend: 0, spend_card: 0, spend_pending: 0}, [], 0);
out.D = head(h); out.D_внутри = body(h);
console.log(JSON.stringify(out));
"""


def main():
    with tempfile.TemporaryDirectory() as t:
        js = os.path.join(t, "run.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, PAGE], capture_output=True, text=True, timeout=60)
    if r.returncode or not r.stdout.strip():
        eq("узел выполнил строку расходов", (r.returncode, r.stderr.strip()[-600:]), (0, ""))
    else:
        v = json.loads(r.stdout.strip().splitlines()[-1])
        if "error" in v:
            eq("строка расходов исполнилась", v["error"][:600], "")
        else:
            g = lambda k: {x: (v.get(k) or {}).get(x) for x in ("слова", "цифры")}
            чисто = {"слова": "Расходы за смену", "цифры": False}
            eq("A. смена идёт, перенос с расходом — в заголовке только слова", g("A"), чисто)
            eq("A. расходы перенесённых дней внутри на месте", v.get("A_внутри"),
               "9 декабря Расход наличными 365 AED 8 декабря Расход наличными 160 AED Расходы смены")
            eq("B. три записи расхода — в заголовке только слова", g("B"), чисто)
            eq("B. в заголовке нет выделенного числа", "<b>" in (v.get("B") or {}).get("разметка", "<b>"), False)
            eq("B. сумма и записи внутри на месте", v.get("B_внутри"),
               "Сегодня Расход наличными 240 AED Питание · Тест-водитель 1 · на смене −80 AED "
               "Питание · Тест-водитель 2 · на смене −80 AED 21:15 · Бензин · Тест-водитель 1 · чек −80 AED Расходы смены")
            eq("C. расходы ждут решения — в заголовке «ждут согласования», без числа",
               {x: (v.get("C") or {}).get(x) for x in ("слова", "вторая", "вторая_вид", "цифры")},
               {"слова": "Расходы за смену", "вторая": "ждут согласования", "вторая_вид": "sc-warning", "цифры": False})
            eq("D. расходов нет — в заголовке только слова", g("D"), чисто)
            eq("D. внутри «Расходов за смену не было»", v.get("D_внутри"), "Расходов за смену не было Расходы смены")
            eq("E. заголовок из трёх частей: слова, место под «ждут», стрелка",
               [(v.get(k) or {}).get("вторая") is not None and (v.get(k) or {}).get("стрелка") for k in "ABCD"], [True] * 4)
    if FAIL:
        print(f"\nПРОВАЛ: {len(FAIL)}"); sys.exit(1)
    print("\nвсё прошло")


if __name__ == "__main__":
    main()
