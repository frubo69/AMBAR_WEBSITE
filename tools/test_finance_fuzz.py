"""Деньги на случайных месяцах — короткий прогон в общем наборе тестов.

Полный прогон — `python3 tools/fuzz_finance.py` (см. там же, что проверяется);
здесь тот же код на небольшом числе месяцев и с постоянным зерном, чтобы
поломка в расчёте сейфа, в экранах ДДС или в ручках финансов всплывала при
каждом запуске тестов, а не раз в неделю.

Плюс проверка самого фаззера: испорченное ядро он обязан ловить — и в
наличных, и в крипте на кошельке (карманы РП и ЧП, перенос сверх нормы;
12 дек 2026); а цепочки на настоящих ручках обязаны до крипты доходить —
и принятыми ходами, и отказами.

    python3 tools/test_finance_fuzz.py
"""
import asyncio, importlib.util, os, random, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuzz_finance as F                                          # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

r = random.Random(20261001)
books = []
for i in range(2500):
    days, op = F.месяц(r)
    b = F.проверить_ядро(days, op, f"#{i}"); F.свойства(r, days, op, f"#{i}")
    if b and len(books) < 400:
        books.append(F.для_экрана(b, days, op))
eq("ядро сейфа: 2 500 случайных месяцев сошлись со второй моделью", F.БЕДЫ[:2], [])
плохо, всего = F.экран(books)
eq("экраны ДДС дня, ДДС месяца и Барракуды сходятся с сейфом", (всего, плохо[:2]), (0, []))

снимки = []
for seed in (11, 12, 13, 14):
    снимки += asyncio.run(F.сервер(seed, 25)) or []
eq("настоящая книга и ручки: 4 прогона по 25 ходов", F.БЕДЫ[:2], [])
плохо, всего = F.экран(снимки)
eq("экраны на книгах сервера", (всего, len(снимки) > 10), (0, True))
# до крипты цепочки доходят: что-то из кармана взяли, в чём-то сервер отказал
eq("ходы криптой на настоящих ручках: и приняты, и отказаны",
   (sum(v for (_что, принят), v in F.КРИПТА.items() if принят) > 0, sum(v for (_что, принят), v in F.КРИПТА.items() if not принят) > 0),
   (True, True))
eq("среди принятых — перевод криптой между карманами", F.КРИПТА.get(("перевод криптой", True), 0) > 0, True)

print("── фаззер обязан ловить испорченный расчёт ────────────────────")
src = open(os.path.join(ROOT, "finance_calc.py"), encoding="utf-8").read()
настоящий = F.calc
for имя, a, b in (
    ("минус выручки снова уменьшает сейф", "np_plus = 0.0 if before else max(0.0, base) - aside - collected", "np_plus = 0.0 if before else base - aside - collected"),
    ("неподтверждённый день попал в сейф", "(0.0, 0.0, 0.0) if skip else (aside, collected, np_plus)", "(aside, collected, np_plus)"),
    ("оплата не делится по стопке", "pay_b = min(pay_total, max(0.0, safe_b + aside_c + mv_b))", "pay_b = pay_total"),
    # крипта на кошельке (12 дек 2026)
    ("крипта дня ждёт подтверждения дня", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash - mv_cr",
     "rp_cr = rp_cr + (0.0 if skip else cr_in) - exp_cr - cr_cash - mv_cr"),
    ("перевод криптой в ЧП не уходит из кармана РП", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash - mv_cr", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash"),
    ("перевод криптой не приходит в карман ЧП", "np_cr = np_cr + mv_cr - pay_cr", "np_cr = np_cr - pay_cr"),
    ("забранное криптой уходит и из наличных ЧП", "np_st = np_st + np_c - (pay_sum - pay_cr) - pay_b_extra + mv_np",
     "np_st = np_st + np_c - pay_sum - pay_b_extra + mv_np"),
    ("забранное криптой не уходит из кармана ЧП", "np_cr = np_cr + mv_cr - pay_cr", "np_cr = np_cr + mv_cr"),
    ("перевод криптой лёг в стопки сейфа", "                    cr_to_rp += a\n                continue\n", "                    cr_to_rp += a\n"),
    ("обратный перевод криптой считается как прямой", "elif mv.get('from') == 'np' and mv.get('to') == 'rp':\n                    cr_to_rp += a",
     "elif mv.get('from') == 'np' and mv.get('to') == 'rp':\n                    cr_to_np += a"),
    ("расход криптой уходит и из наличных РП", "rp_st = rp_st + collected_c + extra_rp - (exp_sum - exp_cr - exp_hands) - pay_rp + mv_rp",
     "rp_st = rp_st + collected_c + extra_rp - (exp_sum - exp_hands) - pay_rp + mv_rp"),
    ("вывод крипты в наличные не уходит из кармана РП", "rp_cr = rp_cr + cr_in - exp_cr - cr_cash - mv_cr", "rp_cr = rp_cr + cr_in - exp_cr - mv_cr"),
    ("лишняя крипта не переходит на следующий день", "return round(cover, 2), round(over - taken, 2), round(taken, 2)",
     "return round(cover, 2), 0.0, round(taken, 2)"),
    ("крипта закрывает больше нормы", "cover = min(_n(norm), total)", "cover = total"),
    ("перенос прошлых дней норму не закрывает", "total = max(0.0, _n(carry_in)) + max(0.0, _n(cr_in))", "total = max(0.0, _n(cr_in))"),
    ("перевод в ЧП с переноса не снимается", "taken = min(over, max(0.0, _n(to_np)))", "taken = 0.0"),
    ("перевод в ЧП снимает и закрытую криптой норму", "taken = min(over, max(0.0, _n(to_np)))", "taken = max(0.0, _n(to_np))"),
    ("возврат долга фонда не видит закрытое криптой", "above = max(0.0, collected_c + cr_cover - norm) if norm > 0 else 0.0",
     "above = max(0.0, collected_c - norm) if norm > 0 else 0.0"),
):
    assert src.count(a) == 1, имя
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader("calc_mut", loader=None))
    exec(compile(src.replace(a, b), "calc_mut", "exec"), mod.__dict__)
    F.calc = mod; F.БЕДЫ.clear()
    rr = random.Random(5)
    for _ in range(300):
        days, op = F.месяц(rr)
        F.проверить_ядро(days, op, "m"); F.свойства(rr, days, op, "m")
        if F.БЕДЫ:
            break
    eq(f"пойман: {имя}", bool(F.БЕДЫ), True)
F.calc = настоящий; F.БЕДЫ.clear()

print("\nИТОГ:", "все прошли" if not FAIL else f"провалено: {FAIL}")
sys.exit(1 if FAIL else 0)
