"""Пробег и замок смены на случайных цепочках — короткий прогон в общем наборе.

Полный — `python3 tools/fuzz_car.py` (там же, что проверяется). Здесь то же на
постоянных зёрнах, чтобы поломка правила «когда нужно показание» всплывала при
каждом запуске тестов. Плюс проверка самого фаззера: испорченное правило он
обязан ловить.

    python3 tools/test_car_fuzz.py
"""
import asyncio, inspect, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import fuzz_car as F, car_intake as ci, db                        # noqa: E402

FAIL = []
def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)

чистых = sum(1 for k in range(25) if asyncio.run(F.прогон(700 + k, 90)) is True)
eq("25 цепочек по 90 событий: сервер и модель согласны, тупиков нет", (чистых, [(b[0], b[1]) for b in F.БЕДЫ[:2]]), (25, []))

print("── короткое первое показание переспрашиваем ───────────────────")
eq("4 км у машины без истории — переспрос", ci.check_km(4, None), (4, "small"))
eq("109 км — тоже", ci.check_km("109", None)[1], "small")
eq("пятизначное — берём сразу", ci.check_km(84210, None), (84210, ""))
eq("у машины с историей правило прежнее: меньше — «less», переспрос", (ci.check_km(4, {"km": 84210})[1], "less" in ci.ASK), ("less", True))

print("── убыль в журнале: подтверждённая и нет ──────────────────────")
# 27 дек 2026: полный прогон упал на цепочке 279. Меньшее 265213 подтвердили, 265216 сверили уже с
# ним, потом 265213 погасили («переснять») — и рядом остались 265217 и 265216. Приём прав, убыль законна.
def журнал(*ходы):
    """(км, подтвердили) — показание одной машины; число — погасить показание с этим пробегом."""
    m = F.Модель()
    for х in ходы:
        if isinstance(х, tuple):
            m.записать("В1", "А", *х)
        else:
            next(x for x in m.rows if x["km"] == х)["void"] = True
    return m.убыл()
eq("подтверждённое меньшее погасили после следующего показания — не беда",
   журнал((265211, False), (265217, False), (265213, True), (265216, False), 265213), None)
eq("погасили до него — сверять надо было с 265217: беда",
   журнал((265211, False), (265217, False), (265213, True), 265213, (265216, False)), ("А", 265217, 265216))
eq("погасили два подтверждённых подряд — не беда",
   журнал((300, False), (290, True), (280, True), (285, False), 290, 280), None)
eq("меньшее без вопроса — беда", журнал((300, False), (299, False)), ("А", 300, 299))
eq("меньшее подтвердили — не беда", журнал((300, False), (299, True), (299, False)), None)
F.БЕДЫ.clear()
eq("цепочка 279 целиком — сходится", (asyncio.run(F.прогон(279, 120)), [b[1] for b in F.БЕДЫ]), (True, []))

print("── фаззер обязан ловить испорченное правило ───────────────────")
src = open(os.path.join(ROOT, "car_intake.py"), encoding="utf-8").read()
for имя, a, b in (
    ("ремонт перестал снимать требование",
     '    if своя.get("repair"):\n        out.update(car=своя, done=моё, repair=своя.get("repair"))\n        return out\n', ''),
    ("смена машины не требует показания", '        return "car"', '        return ""'),
    ("месяц сравнивается с сегодняшним днём", 'был < day[:7] + "-01"', 'был < day'),
):
    assert src.count(a) == 1, имя
    ns = {}
    exec(compile(src.replace(a, b), "car_intake_mut", "exec"), ns)
    было = (ci.state, ci.why_need)
    ci.state, ci.why_need = ns["state"], ns["why_need"]
    F.БЕДЫ.clear()
    for k in range(20):
        asyncio.run(F.прогон(900 + k, 80))
        if F.БЕДЫ:
            break
    eq(f"пойман: {имя}", bool(F.БЕДЫ), True)
    ci.state, ci.why_need = было

for имя, мод, функция, a, b, беда in (
    ("меньшее число принимают без вопроса", ci, "check_km", "if было and n < было:", "if False:", "пробег машины убыл"),
    ("сверяют и с погашенным показанием", db, "car_intake_last", ', **_CAR_LIVE}', '}',
     "ТУПИК: показание нужно, а сдать его нельзя"),
):
    src = inspect.getsource(getattr(мод, функция))
    assert src.count(a) == 1, имя
    ns = dict(vars(мод))
    exec(compile(src.replace(a, b), функция + "_mut", "exec"), ns)
    было = getattr(мод, функция)
    setattr(мод, функция, ns[функция])
    F.БЕДЫ.clear()
    for k in range(20):
        asyncio.run(F.прогон(900 + k, 80))
        if F.БЕДЫ:
            break
    eq(f"пойман: {имя}", F.БЕДЫ[0][1] if F.БЕДЫ else "", беда)
    setattr(мод, функция, было)
F.БЕДЫ.clear()

print("\nИТОГ:", "все прошли" if not FAIL else f"провалено: {FAIL}")
sys.exit(1 if FAIL else 0)
