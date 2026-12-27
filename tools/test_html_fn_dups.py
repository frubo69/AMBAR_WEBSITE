"""Одно имя — одна функция на странице приложения.

8 дек 2026 в owner/index.html появилась вторая функция fbCarPage (список машин
«Бензина»). Объявленная ниже по файлу, она молча заняла место первой — страницы
рентов в «Бюджете», — и «Бюджет» → «Расходы на автомобили» → «Аренда» сутки
показывала одно слово «undefined». Ни ошибки в консоли, ни падения: в одном
скрипте вторая function с тем же именем просто побеждает.

Здесь — имена функций, объявленных с начала строки (так в страницах пишут всё
верхнего уровня), в каждой странице приложения: повтор — провал.

    python3 tools/test_html_fn_dups.py
"""
import os, re, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGES = ("owner/index.html", "driver/index.html", "operator/index.html", "index-6.html")
FN = re.compile(r"^(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(", re.M)

FAIL = []
for page in PAGES:
    path = os.path.join(ROOT, page)
    if not os.path.exists(path):
        continue
    src = open(path, encoding="utf-8").read()
    where = defaultdict(list)
    for m in FN.finditer(src):
        where[m.group(1)].append(src.count("\n", 0, m.start()) + 1)
    dups = {k: v for k, v in where.items() if len(v) > 1}
    print(("  ok  " if not dups else "  FAIL") + f" {page}: функций {len(where)}, повторов {len(dups)}"
          + "".join(f"\n        {k}: строки {', '.join(map(str, v))}" for k, v in sorted(dups.items())))
    if dups:
        FAIL.append(page)
    if page == "owner/index.html":
        # страница рентов в «Бюджете» — та самая, что пропадала
        ok = len(where.get("fbCarPage", [])) == 1 and "html: fbCarPage(b)}" in src and "function fbCarPage(b){" in src
        print(("  ok  " if ok else "  FAIL") + " «Аренда машин» в «Бюджете» рисует fbCarPage(b), и она одна")
        if not ok:
            FAIL.append("fbCarPage")

print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else "НЕ СОШЛОСЬ: " + ", ".join(FAIL)))
sys.exit(1 if FAIL else 0)
