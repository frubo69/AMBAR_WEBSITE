"""STAR → «Финансы» → «РП−» → «Реклама» / «Аренда офисов» / «Аренда машин»: карандаш на
сумме строки оплаты, вопрос «Единоразово или постоянно?» и следующий платёж после оплаты.

Владелец, 13 дек 2026: «смотри, сделай так чтобы эта запись легла в декабрь / но сделай
жто праивьно / в том смысле что я заплатил сейчас за декабрь, сдед платеж будет в январе /
ноябрь скип просто / и да сделай карандашик на сумме самой / Мы же по факту чистый бюджет
закладываем но это не значит что мы будем платить ровно ту сумму которую заложили в бюджет
иногда получается чуть больше или чуть меньше и тогда сделай так что вот нажимаю карандашик
редактирую сумму и меня программа спрашивает единоразовую это или постоянно теперь я буду
так платить».

До этого «Оплатил» писал ровно план статьи, а срок статьи про оплату не знал: заплатили
13-го при сроке 20-го — «Следующий платёж» так и стоял на 20-м этого месяца.

  • срок статьи (сервер, _schedule): оплата закрывает окно, ближайшее в день оплаты, если
    оно задевает месяц оплаты, — дальше следующее; месяц без оплаты ничего не должен; без
    оплаты срок считается как раньше — правило по таблице и против второго, отдельного счёта;
  • сервер ручками, база в памяти: оплата двигает срок, отмена возвращает, взнос депозита —
    не оплата; «Постоянно» (onward) ставит план и в следующие месяцы, где бюджет заведён, —
    у статьи с тем же названием в той же группе; прошлые месяцы и чужие статьи не трогает;
  • STAR (настоящие функции owner/index.html в node, нажатия по нарисованным кнопкам, ответы —
    настоящего сервера): карандаш у суммы, сумма становится полем в валюте статьи, вопрос
    «Единоразово или постоянно?», «Единоразово» — сумма только этой оплаты, «Постоянно» —
    новый план; «Оплатил» пишет вписанную сумму; у оплаченной строки — следующий платёж.

    python3 tools/test_pay_sum_edit.py
"""
import asyncio, calendar, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


# ── второй, отдельный счёт срока: окна платежа списком ───────────────────────────
def _мес(day, n):
    d = datetime.strptime(day, "%Y-%m-%d")
    всего = d.year * 12 + d.month - 1 + n
    y, m = divmod(всего, 12)
    return f"{y:04d}-{m + 1:02d}-{min(d.day, calendar.monthrange(y, m + 1)[1]):02d}"


def _дни(day, n):
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def _конец_месяца(month):
    y, m = int(month[:4]), int(month[5:7])
    return f"{month}-{calendar.monthrange(y, m)[1]:02d}"


def ждём_срок(nxt, period, span, month, today, paid=""):
    """Окна — от даты статьи вперёд, каждые period месяцев, по span дней. Оплата закрывает окно,
    ближайшее в день оплаты (первое, что ещё не кончилось), если оно началось не позже конца
    месяца; следующий платёж — первое не закрытое окно, что ещё не кончилось сегодня."""
    окна = [_мес(nxt, k * period) for k in range(0, 400)]
    с = 0
    if paid:
        с = next(i for i, d in enumerate(окна) if _дни(d, span) >= paid)
        if окна[с] <= _конец_месяца(month):
            с += 1
    return next(d for d in окна[с:] if _дни(d, span) >= today)


def как_раньше(nxt, period, span, today):
    """Срок до правки: дата статьи идёт вперёд, пока её окно не дойдёт до сегодня."""
    due = nxt
    while _дни(due, span) < today:
        due = _мес(due, period)
    return due


def срок_сервера(fr, ln, month, today, paid=""):
    """Срок сервера. Сервер до 13 дек 2026 дня оплаты не принимал — тогда срок без него:
    на прежнем коде пункты не сходятся по одному, а не тест падает целиком."""
    try:
        return fr._schedule(ln, month, today, paid)
    except TypeError:
        return fr._schedule(ln, month, today)


def правило(fr):
    print("── срок статьи: правило ───────────────────────────────────────")
    ср = lambda nxt, month, today, paid="", period=1, span=0: срок_сервера(
        fr, {"next": nxt, "period": period, "span": span}, month, today, paid)["next_due"]
    # слова владельца: «я заплатил сейчас за декабрь, след платеж будет в январе»
    eq("срок 5-го, заплатили 13 декабря (срок уже прошёл) — следующий платёж 5 января",
       ср("2026-12-05", "2026-12", "2026-12-13", "2026-12-13"), "2027-01-05")
    eq("срок 20-го, заплатили 13 декабря (до срока) — следующий платёж 20 января, а не 20 декабря",
       (ср("2026-12-20", "2026-12", "2026-12-13"), ср("2026-12-20", "2026-12", "2026-12-13", "2026-12-13")), ("2026-12-20", "2027-01-20"))
    eq("«ноябрь скип»: дата с ноября, ноябрь не платили, заплатили 13 декабря — следующий платёж в январе",
       ср("2026-11-20", "2026-12", "2026-12-13", "2026-12-13"), "2027-01-20")
    eq("заплатили в самый день срока — следующий через месяц", ср("2026-12-13", "2026-12", "2026-12-13", "2026-12-13"), "2027-01-13")
    eq("заплатили на день позже срока — следующий через месяц от срока", ср("2026-12-12", "2026-12", "2026-12-13", "2026-12-13"), "2027-01-12")
    eq("срок в последний день месяца (31-го), заплатили 13 декабря — окно задевает декабрь последним днём: следующий платёж 31 января",
       (ср("2026-12-31", "2026-12", "2026-12-13"), ср("2026-12-31", "2026-12", "2026-12-13", "2026-12-13")), ("2026-12-31", "2027-01-31"))
    eq("срок 1-го следующего месяца, заплатили 13 декабря — это уже не декабрьский платёж: дата та же",
       ср("2027-01-01", "2026-12", "2026-12-13", "2026-12-13"), "2027-01-01")
    eq("оплата прошлым днём с ленты (3-го при сроке 5-го, сегодня 13-е) — январь",
       ср("2026-12-05", "2026-12", "2026-12-13", "2026-12-03"), "2027-01-05")
    eq("окно платежа «28 — 2»: заплатили 13 декабря — закрыто окно 28 декабря, следующее 28 января",
       (ср("2026-11-28", "2026-12", "2026-12-13", "", span=5), ср("2026-11-28", "2026-12", "2026-12-13", "2026-12-13", span=5)),
       ("2026-12-28", "2027-01-28"))
    eq("окно ещё идёт (со 2-го по 5-е), заплатили 3-го — следующее окно через месяц",
       (ср("2026-12-02", "2026-12", "2026-12-03", "", span=3), ср("2026-12-02", "2026-12", "2026-12-03", "2026-12-03", span=3)),
       ("2026-12-02", "2027-01-02"))
    eq("раз в три месяца, срок 20 декабря: заплатили 13-го — следующий 20 марта",
       ср("2026-12-20", "2026-12", "2026-12-13", "2026-12-13", period=3), "2027-03-20")
    eq("раз в три месяца, срок был в ноябре, в декабре платежа нет: оплата в декабре срок не двигает — февраль",
       (ср("2026-11-15", "2026-12", "2026-12-13", "", period=3), ср("2026-11-15", "2026-12", "2026-12-13", "2026-12-13", period=3)),
       ("2027-02-15", "2027-02-15"))
    eq("первый платёж ещё впереди (дата в марте), заплатили в декабре — дата та же",
       ср("2027-03-01", "2026-12", "2026-12-13", "2026-12-13"), "2027-03-01")
    eq("книга прошлого месяца: ноябрь оплачен 30-го, сегодня 13 декабря — следующий платёж считается от сегодня",
       ср("2026-11-05", "2026-11", "2026-12-13", "2026-11-30"), "2027-01-05")
    eq("статья без даты платежа: срока нет — ни без оплаты, ни с ней",
       (ср("", "2026-12", "2026-12-13"), ср("", "2026-12", "2026-12-13", "2026-12-13")), ("", ""))
    x = срок_сервера(fr, {"next": "2026-12-02", "period": 1, "span": 3}, "2026-12", "2026-12-13", "2026-12-13")
    eq("конец окна идёт вместе со сроком; период, окно и дата статьи — как записаны",
       (x["next_due"], x["next_to"], x["period"], x["span"], x["next"]), ("2027-01-02", "2027-01-05", 1, 3, "2026-12-02"))
    # сетка против второго счёта
    мимо, прежнее, попадание, всего = [], [], [], 0
    for nxt in ("2026-08-05", "2026-10-28", "2026-11-01", "2026-11-20", "2026-11-30", "2026-12-05", "2026-12-13", "2026-12-20", "2026-12-31", "2027-01-01", "2027-02-10"):
        for period in (1, 2, 3, 6):
            for span in (0, 3, 7):
                for month, today in (("2026-12", "2026-12-01"), ("2026-12", "2026-12-13"), ("2026-12", "2026-12-31"),
                                     ("2026-11", "2026-12-13"), ("2027-01", "2027-01-04")):
                    ln = {"next": nxt, "period": period, "span": span}
                    без = fr._schedule(ln, month, today)
                    if без["next_due"] != как_раньше(nxt, period, span, today):
                        прежнее.append((nxt, period, span, month, today))
                    дни = [f"{month}-{d:02d}" for d in (1, 3, 5, 13, 20, 28, 30, 31)
                           if d <= calendar.monthrange(int(month[:4]), int(month[5:7]))[1] and f"{month}-{d:02d}" <= today]
                    for paid in [""] + дни:
                        всего += 1
                        с = срок_сервера(fr, ln, month, today, paid)
                        if с["next_due"] != ждём_срок(nxt, period, span, month, today, paid):
                            мимо.append((nxt, period, span, month, today, paid, с["next_due"]))
                        if с["due_in"] != без["due_in"] or с["next_due"] < без["next_due"] or с["next_to"] != _дни(с["next_due"], span):
                            попадание.append((nxt, period, span, month, today, paid))
    eq(f"сетка ({всего} случаев): срок сервера = второй счёт", мимо[:3], [])
    eq("без оплаты срок считается как до правки", прежнее[:3], [])
    eq("оплата срок назад не двигает, «платёж в этом месяце» (due_in) не меняет, конец окна = срок + окно", попадание[:3], [])


async def сервер_срок():
    print("── сервер: оплата и срок (настоящие ручки, база в памяти) ──────")
    db, fr = await FF._сервер_готовь()
    # с 27 дек 2026 расход, которого в РП нет, не принимается: в РП здесь есть деньги (сам отказ — tools/test_no_minus.py)
    await db.fin_month_set(FF.МЕС, {"rp_open": 100000})
    import owner_auth
    owner_auth.install_alerter(None)
    М, зови, СЕГ = FF.МЕС, FF._зови, FF.СЕГОДНЯ                       # 2026-09; сегодня — 2026-09-24
    ид = {}
    for name, body in (("Посты", dict(group="ads", cur="USD", plan=440, next="2026-09-05")),
                       ("Интеграция бота", dict(group="ads", plan=300, next="2026-09-28")),
                       ("Аренда офис", dict(group="rent", plan=7000, office=True)),
                       ("Рент Тест", dict(group="car", plan=4200, next="2026-09-02", span=3)),
                       ("Квартал", dict(group="ads", plan=1200, next="2026-08-15", period=3)),
                       ("Бензин", dict(group="auto", plan=5000))):
        код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "name": name, "as": "Т", **body})
        ид[name] = отв.get("id")
    стр = lambda b, name: [x for x in b["budget"]["lines"] if x["name"] == name][0]
    срок = lambda b: {n: стр(b, n)["next_due"] for n in ид}
    b = await fr.build(М)
    eq("до оплат: срок 5-го прошёл — октябрь; 28-е впереди — сентябрь; окно 2–5 прошло — октябрь; раз в три месяца — ноябрь; без даты — пусто",
       срок(b), {"Посты": "2026-10-05", "Интеграция бота": "2026-09-28", "Аренда офис": "", "Рент Тест": "2026-10-02", "Квартал": "2026-11-15", "Бензин": ""})

    async def оплата(name, amount, day=СЕГ, **ещё):
        код, отв = await зови(fr.handle_entry_add, "POST", {"day": day, "book": "rp", "amount": amount, "comment": "", "who": "",
                                                            "line": ид[name], "as": "Т", **ещё})
        return код, отв

    код, отв = await оплата("Интеграция бота", 350)
    l = стр(отв["book"], "Интеграция бота")
    eq("оплата 350 при плане 300 сегодня (срок 28-го): принята, следующий платёж — 28 октября; план прежний, факт 350, осталось −50",
       (код, l["next_due"], l["next_to"], l["plan"], l["fact"], l["left"], l["due_in"]), (200, "2026-10-28", "2026-10-28", 300, 350, -50, True))
    eq("остальные статьи от этой оплаты не сдвинулись", {n: v for n, v in срок(отв["book"]).items() if n != "Интеграция бота"},
       {n: v for n, v in срок(b).items() if n != "Интеграция бота"})
    eid = отв["id"]
    код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": eid, "as": "Т"})
    eq("оплату отменили — срок вернулся на 28 сентября, факт ноль", (код, стр(отв["book"], "Интеграция бота")["next_due"], стр(отв["book"], "Интеграция бота")["fact"]),
       (200, "2026-09-28", 0))
    код, отв = await оплата("Интеграция бота", 2000, deposit=True)
    eq("взнос депозита по статье — не оплата: срок на месте", (код, стр(отв["book"], "Интеграция бота")["next_due"], стр(отв["book"], "Интеграция бота")["fact"]),
       (200, "2026-09-28", 0))
    код, отв = await оплата("Интеграция бота", 300, day="2026-09-10")
    eq("оплата прошлым днём месяца (10-го) — срок тоже уходит на 28 октября", (код, стр(отв["book"], "Интеграция бота")["next_due"]), (200, "2026-10-28"))
    код, отв = await оплата("Посты", 1614.8)
    eq("срок 5-го прошёл, заплатили 24-го: оплата — за этот месяц, следующий платёж — 5 октября", (код, стр(отв["book"], "Посты")["next_due"]), (200, "2026-10-05"))
    код, отв = await оплата("Рент Тест", 4200, day="2026-09-03")
    eq("рент с окном 2–5: заплатили 3-го — следующее окно 2–5 октября", (код, стр(отв["book"], "Рент Тест")["next_due"], стр(отв["book"], "Рент Тест")["next_to"]),
       (200, "2026-10-02", "2026-10-05"))
    код, отв = await оплата("Квартал", 1200)
    eq("платёж раз в три месяца, в сентябре срока нет: оплата срок не двигает — 15 ноября", (код, стр(отв["book"], "Квартал")["next_due"]), (200, "2026-11-15"))
    код, отв = await оплата("Аренда офис", 7000)
    код2, отв2 = await оплата("Бензин", 120)
    eq("статья без даты и статья-копилка: оплата принята, срока как не было", (код, код2, стр(отв2["book"], "Аренда офис")["next_due"], стр(отв2["book"], "Бензин")["next_due"]),
       (200, 200, "", ""))
    сл = await fr.build(FF.СЛЕД)
    eq("в книге следующего месяца оплат нет", sum(len(d["expenses"]) for d in сл["days"]), 0)
    # две оплаты статьи в одном месяце: окно «28 — 2» пришло с августа, 1-го заплатили за него, 10-го — уже за сентябрьское
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "name": "Окно Тест", "as": "Т", "group": "car", "plan": 3000, "next": "2026-08-28", "span": 5})
    ид["Окно Тест"] = отв.get("id")
    до = стр(отв["book"], "Окно Тест")["next_due"]
    код, отв = await оплата("Окно Тест", 3000, day="2026-09-01")
    первая = стр(отв["book"], "Окно Тест")["next_due"]
    код2, отв2 = await оплата("Окно Тест", 3000, day="2026-09-10")
    l = стр(отв2["book"], "Окно Тест")
    eq("две оплаты в месяце: окно «28 — 2» с августа оплатили 1-го (следующее — 28 сентября), 10-го оплатили и его — следующее 28 октября: срок идёт от последней оплаты месяца",
       (до, код, первая, код2, l["next_due"], l["next_to"], l["fact"]), ("2026-09-28", 200, "2026-09-28", 200, "2026-10-28", "2026-11-02", 6000))


async def сервер_постоянно():
    print("── сервер: «Постоянно» (настоящие ручки, база в памяти) ────────")
    db, fr = await FF._сервер_готовь()
    import owner_auth
    owner_auth.install_alerter(None)
    зови = FF._зови
    ПРОШ, М, СЛЕД = "2026-08", FF.МЕС, FF.СЛЕД
    ид = {}

    async def статья(ключ, month, name, **body):
        код, отв = await зови(fr.handle_budget_set, "POST", {"month": month, "name": name, "as": "Т", **body})
        ид[ключ] = отв.get("id")
        return код

    await статья("авг", ПРОШ, "Реклама Тест", group="ads", cur="USD", plan=400, next="2026-08-05")
    await статья("сен", М, "Реклама Тест", group="ads", cur="USD", plan=400, next="2026-09-07", period=2, note="через банк")
    await статья("окт", СЛЕД, "Реклама Тест", group="ads", cur="USD", plan=410, next="2026-10-09")
    await статья("сен-дом", М, "Реклама Тест", group="home", plan=400)              # то же название, другая группа
    await статья("сен-иное", М, "Реклама Другая", group="ads", cur="USD", plan=400)  # та же группа, другое название
    await статья("сен-офис", М, "Аренда офис", group="rent", plan=7000, office=True)
    # старая строка «Зарплаты» (в бюджете её давно не показывают) с тем же названием и группой — её план не трогаем
    await db.fin_budget_set({"_id": "oldsal01", "month": СЛЕД, "name": "Реклама Тест", "plan": 123, "due": 0, "note": "", "kind": "salary", "group": "ads",
                             "cur": "USD", "period": 1, "next": "", "span": 0, "ord": 99, "by": "Т"})
    ид["окт-зп"] = "oldsal01"
    # кого сервер просит пересчитать переносы (db.fin_carry_invalidate): месяц правки и каждый изменённый следующий
    тронуто, сброс = [], db.fin_carry_invalidate

    async def следим(month):
        тронуто.append(month)
        return await сброс(month)
    db.fin_carry_invalidate = следим

    async def как(ключ):
        x = await db.fin_budget_line_get(ид[ключ])
        return (x["plan"], x.get("cur"), x.get("next"), x.get("period"), x.get("note"), x.get("group"), x.get("kind"))

    до = {k: await как(k) for k in ид}
    тронуто.clear()
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "id": ид["авг"], "name": "Реклама Тест", "plan": 455, "due": 0, "onward": True, "as": "Т"})
    eq("«Постоянно» из августа: принято, план встал в сентябре и октябре", (код, отв.get("error"), отв.get("onward")), (200, None, [М, СЛЕД]))
    eq("переносы сброшены у месяца правки и у каждого изменённого следующего — после записи", тронуто, [ПРОШ, М, СЛЕД])
    eq("август: план 455, валюта, дата, период и заметка — как были", await как("авг"), (455, "USD", "2026-08-05", 1, "", "ads", ""))
    eq("сентябрь: план 455, а дата платежа, период и заметка — свои", await как("сен"), (455, "USD", "2026-09-07", 2, "через банк", "ads", ""))
    eq("октябрь: план 455 (стоял 410), дата своя", await как("окт"), (455, "USD", "2026-10-09", 1, "", "ads", ""))
    eq("то же название в другой группе, другое название в той же группе, офис и старая зарплатная строка с тем же названием — не тронуты",
       [await как(k) for k in ("сен-дом", "сен-иное", "сен-офис", "окт-зп")], [до[k] for k in ("сен-дом", "сен-иное", "сен-офис", "окт-зп")])
    b = await fr.build(М)
    eq("книга сентября отдаёт новый план в долларах и в AED по курсу", [(x["plan"], x["cur"], x["plan_aed"]) for x in b["budget"]["lines"] if x["id"] == ид["сен"]],
       [(455, "USD", round(455 * b["budget"]["salary"]["usd"], 2))])
    тронуто.clear()
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "id": ид["авг"], "name": "Реклама Тест", "plan": 455, "due": 0, "onward": True, "as": "Т"})
    eq("тот же план ещё раз: переписывать нечего, следующие месяцы не тронуты", (код, отв.get("onward"), тронуто), (200, [], [ПРОШ]))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "id": ид["сен"], "name": "Реклама Тест", "plan": 470, "due": 0, "as": "Т"})
    eq("правка плана без «Постоянно» (как из «Бюджета»): только этот месяц", (код, отв.get("onward"), (await как("авг"))[0], (await как("сен"))[0], (await как("окт"))[0]),
       (200, [], 455, 470, 455))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "id": ид["сен"], "name": "Реклама Тест", "plan": 480, "due": 0, "onward": True, "as": "Т"})
    eq("«Постоянно» из сентября: октябрь — да, август (прошлый месяц) — нет", (код, отв.get("onward"), (await как("авг"))[0], (await как("сен"))[0], (await как("окт"))[0]),
       (200, [СЛЕД], 455, 480, 480))
    eq("у сентября после «Постоянно» дата, период и заметка целы", await как("сен"), (480, "USD", "2026-09-07", 2, "через банк", "ads", ""))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "id": ид["сен"], "name": "Реклама Тест", "plan": 1700, "cur": "AED", "due": 0, "onward": True, "as": "Т"})
    eq("сменили и валюту: в следующий месяц идут сумма и валюта вместе", (код, (await как("сен"))[:2], (await как("окт"))[:2]), (200, (1700, "AED"), (1700, "AED")))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "name": "Реклама Тест", "group": "ads", "plan": 999, "onward": True, "as": "Т"})
    eq("новая статья с «Постоянно»: заведена в своём месяце, в другие не идёт", (код, отв.get("onward"), (await как("сен"))[0], (await как("окт"))[0]), (200, [], 1700, 1700))
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "id": ид["сен-офис"], "name": "Аренда офис", "plan": 7300, "due": 0, "onward": True, "as": "Т"})
    eq("«Постоянно» у офиса: вид статьи (офис) и группа целы, дальше такой статьи нет — список пуст", (код, отв.get("onward"), await как("сен-офис")),
       (200, [], (7300, "AED", "", 1, "", "rent", "office")))


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _two(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date;
globalThis.Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(F.now); } static now(){ return new RealDate(F.now).getTime(); } };
const sleep = ms => new Promise(r => setTimeout(r, ms));
let HTML = '', FIELD = null, EQ = null, ACTIVE = null, PAINTS = 0;
const CAM = [];
const BODY = {id: '', blur(){}};
const ASKS = [], REQS = [], TOASTS = [], ANS = [];
const attrs = s => { const o = {}; s.replace(/([\w-]+)="([^"]*)"/g, (m, k, v) => { o[k] = v.replace(/&quot;/g, '"').replace(/&amp;/g, '&'); return m; }); return o; };
const dataOf = at => { const d = {}; for(const k in at) if(k.startsWith('data-')) d[k.slice(5)] = at[k]; return d; };
// обработчик из разметки — как его вызвал бы браузер: this — сам узел
const fire = (el, name, ev) => { const code = el.at[name]; if(!code) return undefined; return (function(event){ return eval(code); }).call(el, ev); };
const paintTo = html => {
  const was = FIELD;
  HTML = html; PAINTS++;
  const m = html.match(/<input class="rp-sum-in"([^>]*)>/);
  if(m){ const at = attrs(m[1]);
    FIELD = {id: at.id, value: at.value || '', dataset: dataOf(at), at, selected: false,
             focus(){ ACTIVE = this; }, select(){ this.selected = true; },
             blur(){ if(ACTIVE === this){ ACTIVE = BODY; fire(this, 'onblur'); } }};
  } else FIELD = null;
  const e = html.match(/<span id="fbPaySumEq">([^<]*)<\/span>/);
  EQ = e ? {innerHTML: e[1]} : null;
  if(ACTIVE === was) ACTIVE = BODY;                       // узел с курсором убран со страницы: событий нет
};
const document = {getElementById: id => id === 'fbPaySumFld' ? FIELD : id === 'fbPaySumEq' ? EQ : id === 'fbCam' ? {click(){ CAM.push(FB.rentPick); }} : null,
                  get activeElement(){ return ACTIVE || BODY; }};
const FB = {months: {}, month: null}, RPO = {key: null};
let ACC_BACK = null;
const rpoMount = (page, key, content) => { RPO.key = key; paintTo(content); };
const rpoPaint = content => paintTo(content);
const rpoSummary = () => '', rpoStat = () => '', fbRpDayHtml = () => '', fbRpDayBind = () => {}, fbRpOutDayFit = () => {};
const fbActSet = () => {}, _setText = () => {}, fbMonthT = m => m, fbSecPage = () => {}, fbRpOutPage = () => {};
const fbRentRcp = () => '<i data-rcp></i>', fbRentCarsLine = () => '', fbBldDepRow = () => '', fbLineBal = () => 0;
const fbRpDay = () => F.today, fbAskDay = async () => true, fbAskPay = async () => '';
const sp = s => String(s || '').replace(/\s/g, ' ');           // числа страницы — с неразрывным пробелом
const askChoice = async (t, sub, ok, no, okC, noC) => { ASKS.push({kind: 'choice', t, sub: sp(sub), ok, no, okC, noC, focus: !!FIELD && ACTIVE === FIELD}); return ANS.length ? ANS.shift() : null; };
const askDialog = async (t, sub, ok, no) => { ASKS.push({kind: 'dialog', t, sub: sp(sub), ok, no}); return ANS.length ? ANS.shift() : false; };
const _meName = () => 'Т', _toast = t => TOASTS.push(t), fbCrErr = () => '';
const luc = n => `<svg data-i="${n}"></svg>`;
const fbMonthNow = () => F.today.slice(0, 7);
const fbApply = b => { FB.months[b.month] = b; };
const fbPaint = () => {};
const fbPagePaint = () => { if(FB.rentGrp) fbRentPayPaint(); };
const canon = o => JSON.stringify(Object.keys(o).sort().reduce((r, k) => (r[k] = o[k], r), {}));
const ownerApi = {ownerFetch: async (url, o) => {
  const key = `${o.method} ${url} ${canon(o.body)}`; REQS.push(key);
  const r = F.replies[key];
  if(!r){ const e = new Error('unexpected'); e.payload = {error: 'unexpected'}; throw e; }
  return JSON.parse(JSON.stringify(r));
}};
/*КУСКИ*/
const strip = s => String(s || '').replace(/<[^>]+>/g, '').replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&').replace(/\s+/g, ' ').trim();
const rows = () => HTML.split('<div class="rp-payment">').slice(1).map(h => {
  const name = strip((h.match(/<div class="rp-payment-name">([\s\S]*?)<\/div>/) || [])[1]);
  const metaH = (h.match(/<div class="rp-payment-meta">([\s\S]*?)<\/div>/) || [])[1] || '';
  const meta = metaH.replace(/<br>/g, '\n').replace(/<\/span>/g, '\n').split('\n').map(strip).filter(Boolean);
  const tones = [...metaH.matchAll(/<span class="rp-due([^"]*)">([^<]*)<\/span>/g)].map(x => [strip(x[2]), x[1].trim()]);
  const right = (h.match(/<div class="rp-payment-right">([\s\S]*?)<\/div><\/div>/) || [])[1] || '';
  const btns = [...right.matchAll(/<button([^>]*)>([\s\S]*?)<\/button>/g)].map(x => ({at: attrs(x[1]), label: strip(x[2]), inner: x[2]}));
  const money = right.match(/class="rp-money([^"]*)">(?:<span>([^<]*)<\/span><small class="rp-unit">([^<]*)<\/small>|—)/);
  const fld = right.match(/<label class="rp-sum-f"><input class="rp-sum-in"([^>]*)><span class="rp-unit">([^<]*)<\/span><\/label>/);
  const pen = btns.find(x => (x.at.class || '').split(' ').includes('rp-sum-b'));
  return {name, meta, tones, btns,
          sum: money ? (money[2] === undefined ? '—' : money[2].replace(/\s/g, ' ')) : null, unit: money ? (money[3] || '') : null, ok: money ? /\bok\b/.test(money[1]) : false,
          pencil: pen ? {aria: pen.at['aria-label'], icon: /data-i="pencil"/.test(pen.inner), type: pen.at.type, inside: /class="rp-money"/.test(pen.inner)} : null,
          field: fld ? {value: attrs(fld[1]).value, unit: fld[2], mode: attrs(fld[1]).inputmode, id: attrs(fld[1]).id, kbOwn: /data-kb-own/.test(fld[1]), aria: attrs(fld[1])['aria-label']} : null,
          labels: btns.filter(x => x !== pen).map(x => x.label), rcp: /data-rcp/.test(h)};
});
const row = name => rows().find(r => r.name === name);
const tap = async (name, what) => {
  const r = row(name); if(!r) throw new Error('нет строки ' + name);
  const b = what === 'pencil' ? r.btns.find(x => (x.at.class || '').split(' ').includes('rp-sum-b')) : r.btns.find(x => x.label === what);
  if(!b) throw new Error(`в строке «${name}» нет кнопки «${what}»`);
  return await fire({at: b.at, dataset: dataOf(b.at)}, 'onclick');
};
const type = v => { FIELD.value = v; fire(FIELD, 'oninput'); };
const key = k => fire(FIELD, 'onkeydown', {key: k, preventDefault(){}, target: FIELD});
const done = async () => { if(FIELD) FIELD.blur(); await sleep(260); };           // «Готово» над клавиатурой: курсор уходит из поля
const brief = r => r ? {sum: r.sum, unit: r.unit, ok: r.ok, meta: r.meta, labels: r.labels, pencil: !!r.pencil, field: r.field ? [r.field.value, r.field.unit] : null} : null;
const snap = (...names) => ({rows: Object.fromEntries(names.map(n => [n, brief(row(n))])), asks: ASKS.splice(0), reqs: REQS.splice(0), toasts: TOASTS.splice(0),
                             once: {...(FB.paySum || {})}, edit: FB.payEdit ? {id: FB.payEdit.id, v: FB.payEdit.v} : null,
                             focus: !!FIELD && ACTIVE === FIELD, sel: !!(FIELD && FIELD.selected), eq: EQ ? strip(EQ.innerHTML) : null});
const out = {};
(async () => {
  const I = F.ids;
  FB.months = {[F.book.month]: JSON.parse(JSON.stringify(F.book))}; FB.month = F.book.month;

  // ── «Реклама» ──
  fbRentPay('ads');
  out.ads0 = {all: rows(), key: RPO.key, edit: FB.payEdit || null};
  // карандаш у «Интеграции бота» (AED): сумма стала полем
  await tap('Интеграция бота', 'pencil');
  out.i_open = {...snap('Интеграция бота', 'Посты', 'Квартал'), full: row('Интеграция бота')};
  // набрали 350, «Готово» — вопрос, ответ «Единоразово»
  type('350'); ANS.push('ok'); await done();
  out.i_once = snap('Интеграция бота', 'Посты');
  // то же число ещё раз — вопроса нет
  await tap('Интеграция бота', 'pencil'); out.i_reopen = snap('Интеграция бота');
  await done(); out.i_same = snap('Интеграция бота');
  // книга дочиталась фоном, пока в поле стоит курсор: страница не перерисовывается — клавиатура и набранное на месте
  await tap('Интеграция бота', 'pencil'); type('35');
  { const p0 = PAINTS; fbPagePaint(); out.bg = {painted: PAINTS > p0, focus: ACTIVE === FIELD, val: FIELD ? FIELD.value : null, kept: FB.payEdit ? FB.payEdit.v : null}; }
  type('350'); await done(); out.bg.after = snap('Интеграция бота');
  // стёрли число — разовая сумма снята, без вопроса; потом снова 350
  await tap('Интеграция бота', 'pencil'); type(''); await done(); out.i_clear = snap('Интеграция бота');
  await tap('Интеграция бота', 'pencil'); type('350'); ANS.push('ok'); await done(); out.i_again = snap('Интеграция бота');
  // вернули в поле план — разовая сумма снята, без вопроса; и снова 350 — уже с запятой и пробелом
  await tap('Интеграция бота', 'pencil'); type('300'); await done(); out.i_plan = snap('Интеграция бота');
  await tap('Интеграция бота', 'pencil'); type(' 350,00 '); ANS.push('ok'); await done(); out.i_comma = snap('Интеграция бота');
  // Enter в поле = «Готово»; Escape — правка брошена
  await tap('Интеграция бота', 'pencil'); type('360'); ANS.push(null); key('Enter'); await sleep(260); out.i_enter = snap('Интеграция бота');
  await tap('Интеграция бота', 'pencil'); type('999'); key('Escape'); await sleep(260); out.i_esc = snap('Интеграция бота');
  // открыто поле «Квартала» с другим числом, нажали карандаш «Постов»: вопрос про «Квартал», поле «Постов» не открылось
  await tap('Квартал', 'pencil'); type('1300'); ANS.push(null); FIELD.blur(); await tap('Посты', 'pencil'); await sleep(260);
  out.q_other = snap('Квартал', 'Посты');
  // то же, на вопрос ответили «Единоразово»: сумма «Квартала» стала разовой, а поле «Постов» всё равно не открылось — нажатие ушло на вопрос
  await tap('Квартал', 'pencil'); type('1300'); ANS.push('ok'); FIELD.blur(); await tap('Посты', 'pencil'); await sleep(260);
  out.q_other_ok = snap('Квартал', 'Посты');
  await tap('Квартал', 'pencil'); type(''); await done(); out.q_other_clear = snap('Квартал');
  // открыто поле «Квартала» без правки, нажали карандаш «Постов»: вопроса нет, открылось поле «Постов» — в долларах
  await tap('Квартал', 'pencil'); FIELD.blur(); await tap('Посты', 'pencil'); await sleep(260);
  out.p_open = {...snap('Квартал', 'Посты'), full: row('Посты')};
  // набираем 485: под названием на ходу — сколько это в AED
  type('485'); out.p_typed = snap('Посты');
  // «Готово» с 470 — вопрос, ответ «Единоразово»: разовая сумма в долларах, в строке — AED по курсу месяца
  type('470'); ANS.push('ok'); await done();
  out.p_once = snap('Посты');
  // карандаш снова — в поле разовая сумма; 485 и «Готово» — вопрос, ответ «Постоянно»: запрос плана, строка с новым планом, разовой суммы не осталось
  await tap('Посты', 'pencil'); out.p_reopen = snap('Посты');
  type('485'); ANS.push('no'); await done();
  out.p_perm = snap('Посты', 'Интеграция бота');
  // «Оплатил» у «Постов»: срок этого месяца прошёл — вопроса «До платежа осталось» нет
  await tap('Посты', 'Оплатил');
  out.p_paid = {...snap('Посты', 'Интеграция бота'), full: row('Посты')};
  // «Оплатил» у «Интеграции бота»: до срока 4 дня — вопрос, «Вернуться назад»; ещё раз — «Оплатил»
  ANS.push(false); await tap('Интеграция бота', 'Оплатил'); out.i_guard_no = snap('Интеграция бота');
  ANS.push(true); await tap('Интеграция бота', 'Оплатил');
  out.i_paid = {...snap('Интеграция бота'), full: row('Интеграция бота')};
  // «Квартал»: в этом месяце платежа нет, до срока далеко — вопрос остался; отказ — оплаты нет
  ANS.push(false); await tap('Квартал', 'Оплатил'); out.q_guard = snap('Квартал');
  // открыто поле «Квартала» с другим числом, нажали «Оплатил» у другой строки нельзя (обе оплачены) — у самого «Квартала»:
  // вопрос закрыли без ответа — оплаты нет, сумма как была
  await tap('Квартал', 'pencil'); type('1250'); await tap('Квартал', 'Оплатил'); await sleep(260);
  out.q_dismiss = snap('Квартал');
  // то же, «Оплатил» нажали дважды подряд: вопрос один — второе нажатие ждёт тот же ответ
  await tap('Квартал', 'pencil'); type('1250'); ANS.push(null);
  { const p1 = tap('Квартал', 'Оплатил'), p2 = tap('Квартал', 'Оплатил'); await p1; await p2; await sleep(260); }
  out.q_twice = snap('Квартал');
  // в поле «Квартала» набрано другое число, нажали «Отменить» у оплаченных «Постов»: сперва вопрос о сумме (его закрыли) — окна отмены нет
  await tap('Квартал', 'pencil'); type('1250'); ANS.push(null); FIELD.blur(); await tap('Посты', 'Отменить'); await sleep(260);
  out.u_busy = snap('Квартал', 'Посты');
  // поле «Квартала» открыто без правки — «Отменить» спрашивает своё, ответ «Вернуться назад»
  await tap('Квартал', 'pencil'); FIELD.blur(); ANS.push(false); await tap('Посты', 'Отменить'); await sleep(260);
  out.u_free = snap('Квартал', 'Посты');

  // ── «Аренда офисов» ──
  fbRentPay('rent');
  out.rent0 = {all: rows(), key: RPO.key};
  // поле открыто, набрали 9100 и сразу «Оплатил» (поле не закрывали): вопрос → «Единоразово» → оплата одним ходом
  await tap('B1JVC', 'pencil'); type('9100'); ANS.push('ok'); await tap('B1JVC', 'Оплатил'); await sleep(260);
  out.j_paid = {...snap('B1JVC', 'Офис'), full: row('B1JVC')};
  // офис: поле открыли и закрыли без правки — вопроса нет; «Оплатил» — план
  await tap('Офис', 'pencil'); out.o_open = snap('Офис'); await done(); out.o_same = snap('Офис');
  await tap('Офис', 'Оплатил');
  out.o_paid = {...snap('Офис'), full: row('Офис')};

  // ── «Аренда машин» ──
  fbRentPay('car');
  out.car0 = {all: rows(), key: RPO.key};
  // «Постоянно» не сохранилось (сервер ответил отказом) — сумма как была, сообщение
  await tap('Рент Тест', 'pencil'); type('4321'); ANS.push('no'); await done(); out.r_fail = snap('Рент Тест');
  // ушли со страницы с открытым полем и вернулись — поля нет
  await tap('Рент Тест', 'pencil'); type('4300'); fbRentPay('rent'); await sleep(260); fbRentPay('car'); out.r_leave = snap('Рент Тест');
  // смена страницы «РП−» при открытом поле (настоящая rpoMount зовёт fbPaySumDrop): курсор снимает сама страница, правка брошена
  await tap('Рент Тест', 'pencil'); type('4300');
  { const had = ACTIVE === FIELD; fbPaySumDrop(); out.r_drop = {had, blurred: ACTIVE === BODY, edit: FB.payEdit || null}; }
  await sleep(260); fbRentPay('car'); out.r_drop.after = snap('Рент Тест');
  // поле открыто, число то же, курсор в поле; «Чека нет»: правка закрыта без вопроса, переключатель сработал, страница перерисована
  const rcp = () => ({no: {...(FB.rentNoRcp || {})}, shot: Object.keys(FB.rentShot || {}), cam: CAM.splice(0)});
  await tap('Рент Тест', 'pencil');
  { const p0 = PAINTS, had = ACTIVE === FIELD; fbRentRcpNo(I['Рент Тест']); out.n_same = {had, painted: PAINTS > p0, ...rcp(), ...snap('Рент Тест')}; }
  // поле открыто, набрано другое число, курсор в поле; «Чека нет» (снимаем): вопрос о сумме сразу, переключатель сработал тем же нажатием
  await tap('Рент Тест', 'pencil'); type('4300'); ANS.push('ok');
  { const p0 = PAINTS, had = ACTIVE === FIELD; fbRentRcpNo(I['Рент Тест']); const now = {had, painted: PAINTS > p0, blurred: ACTIVE !== FIELD, no: {...(FB.rentNoRcp || {})}};
    await sleep(260); out.n_ask = {...now, ...rcp(), ...snap('Рент Тест')}; }
  // «Добавить чек» при открытом поле с тем же числом: правка закрыта, окно снимка открыто для этой строки
  await tap('Рент Тест', 'pencil'); fbRentShotPick(I['Рент Тест']); out.c_same = {...rcp(), pick: FB.rentPick || null, ...snap('Рент Тест')};
  FB.rentPick = null;
  // «Добавить чек» при открытом поле с другим числом: сперва вопрос о сумме (закрыли без ответа) — окно снимка не открыто
  await tap('Рент Тест', 'pencil'); type('4400'); ANS.push(null); fbRentShotPick(I['Рент Тест']); await sleep(260);
  out.c_ask = {...rcp(), pick: FB.rentPick || null, ...snap('Рент Тест')};
  // разовую сумму 4 300 снимаем — дальше оплата планом
  await tap('Рент Тест', 'pencil'); type(''); await done(); out.c_clear = snap('Рент Тест');
  await tap('Рент Тест', 'Оплатил');
  out.r_paid = {...snap('Рент Тест'), full: row('Рент Тест')};

  // ── книга обновилась, пока в поле стоял курсор (страница под курсором не перерисовывается): строку оплатили с другого входа ──
  { const orig = FB.months[FB.month], ext = JSON.parse(JSON.stringify(orig)), was = JSON.parse(JSON.stringify(orig));
    const d = ext.days.find(x => x.day === F.today) || ext.days[0];
    (d.expenses = d.expenses || []).push({id: 'ext-1', line: I['Квартал'], amount: 1200, book: 'rp'});
    was.days.forEach(x => { x.expenses = (x.expenses || []).filter(e => e.line !== I['Посты']); });      // «Посты» ещё не оплачены
    // правили эту самую строку, число то же: на экране ещё поле и «Оплатил» — нажали
    fbApply(orig); fbRentPay('ads');
    await tap('Квартал', 'pencil'); fbApply(ext); fbPagePaint();
    const stale = brief(row('Квартал'));
    await tap('Квартал', 'Оплатил'); await sleep(260);
    out.x_same = {stale, ...snap('Квартал')};
    // правили эту самую строку, набрано другое число
    fbApply(orig); fbRentPay('ads');
    await tap('Квартал', 'pencil'); type('1250'); fbApply(ext); fbPagePaint();
    await tap('Квартал', 'Оплатил'); await sleep(260);
    out.x_ask = snap('Квартал');
    // набрано другое число, поле закрыли («Готово») — о сумме оплаченной строки не спрашиваем
    fbApply(orig); fbRentPay('ads');
    await tap('Квартал', 'pencil'); type('1250'); fbApply(ext); fbPagePaint(); await done();
    out.x_done = snap('Квартал');
    // правили «Квартал» (число то же), а оплатили тем временем «Посты»: «Оплатил» у «Постов» со старого экрана
    fbApply(was); fbRentPay('ads');
    const before = brief(row('Посты'));
    await tap('Квартал', 'pencil'); fbApply(orig); fbPagePaint();
    await tap('Посты', 'Оплатил'); await sleep(260);
    out.x_other = {before, ...snap('Квартал', 'Посты')};
    // то же, а у «Постов» со старого экрана нажали карандаш: строка уже оплачена — править нечего
    fbApply(was); fbRentPay('ads');
    await tap('Квартал', 'pencil'); fbApply(orig); fbPagePaint();
    const pen = brief(row('Посты'));
    await tap('Посты', 'pencil'); await sleep(260);
    out.x_pen = {before: pen, ...snap('Квартал', 'Посты')};
    fbApply(orig); fbRentPay('ads');
  }
  // ── прошлый месяц: у оплаченной строки следующего платежа не пишем ──
  FB.months = {[F.past.month]: JSON.parse(JSON.stringify(F.past))}; FB.month = F.past.month;
  fbRentPay('ads');
  out.past = {all: rows().map(brief)};
  // ── «Бюджет»: срок оплаченной статьи — тем же числом сервера ──
  out.sub = Object.fromEntries(F.final.budget.lines.map(l => [l.name, strip(fbLineSub(l))]));
  // ── помощники ──
  out.num = ['485', '1 236,79', ' 12.5 ', '0', '', 'abc', '-5', '1 000', '10,005'].map(fbPayNum);
  out.same = [fbPaySame(440, 440.004), fbPaySame(440, 440.01), fbPaySame(0, 0)];
  out.rate = [fbPayRate(F.book), fbPayRate({}), fbPayRate(null)];
  out.sumT = [7000, 7200.5, 7200.05, 1779.95, 485, 0.5, 7200.999, 1234567.8].map(fbPayT).map(t => t.replace(/[\u00a0\u202f]/g, ' '));
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String((e && e.stack) || e), out})); });
"""

НУЖНЫ = {"fbRentPay": (_fn, "function fbRentPay(grp){"), "fbRootBack": (_line, "function fbRootBack(key, f){"), "FB_PAY_T": (_line, "const FB_PAY_T = "), "FB_PAY_RCP": (_line, "const FB_PAY_RCP = "),
         "fbRentPayPaint": (_fn, "function fbRentPayPaint(force){"), "fbRentPayHtml": (_fn, "function fbRentPayHtml(b){"),
         "fbRpDue": (_fn, "function fbRpDue(l){"), "fbDueDays": (_fn, "function fbDueDays(ymd){"), "fbDueHtml": (_fn, "function fbDueHtml(ymd, to){"),
         "fbLineSub": (_fn, "function fbLineSub(l){"), "fbLeftT": (_fn, "function fbLeftT(n){"), "pluralize": (_fn, "function pluralize(n, one, few, many){"),
         "fbPayCur": (_line, "function fbPayCur(l){"), "fbPayNum": (_line, "function fbPayNum(raw){"), "fbPaySame": (_line, "function fbPaySame(a, b){"),
         "fbPayT": (_fn, "function fbPayT(v){"),
         "fbCrSend": (_fn, "async function fbCrSend(path, body, method){"), "walAed": (_line, "function walAed(v){"), "fmtUsdt": (_fn, "function fmtUsdt(n){"),
         "fbPayRate": (_line, "function fbPayRate(b){"), "fbPayOnce": (_line, "function fbPayOnce(l){"), "fbPayOwn": (_line, "function fbPayOwn(l){"),
         "fbPayAmt": (_fn, "function fbPayAmt(b, l){"), "fbPayEqT": (_line, "function fbPayEqT(b, raw){"), "fbPaySumSet": (_line, "function fbPaySumSet(id, v){"),
         "fbPayOn": (_line, "function fbPayOn(){"), "fbPaySumOff": (_line, "function fbPaySumOff(){"),
         "fbPaySumDrop": (_line, "function fbPaySumDrop(){"), "fbPaySumBusy": (_fn, "function fbPaySumBusy(){"),
         "fbRentShotPick": (_fn, "function fbRentShotPick(id){"), "fbRentRcpNo": (_fn, "function fbRentRcpNo(id){"), "fbPaySumEdit": (_fn, "async function fbPaySumEdit(id){"),
         "fbPaySumIn": (_fn, "function fbPaySumIn(el){"), "fbPaySumKey": (_fn, "function fbPaySumKey(ev){"), "fbPaySumBlur": (_fn, "function fbPaySumBlur(id){"),
         "fbPaySumDone": (_fn, "function fbPaySumDone(id){"), "fbPayRow": (_fn, "function fbPayRow(b, l){"), "fbPayOpen": (_fn, "async function fbPayOpen(id){"),
         "fbPayUndo": (_fn, "async function fbPayUndo(eid){"),
         "fbPaySum": (_line, "function fbPaySum(l){"), "fbPaidOf": (_fn, "function fbPaidOf(id){"), "fbPayRcpNeed": (_line, "function fbPayRcpNeed(l){"),
         "fbBook": (_line, "function fbBook(month){"), "fbFmt": (_fn, "function fbFmt(n){"), "fbFmtN": (_line, "function fbFmtN(v, dec){"),
         "fbInFmt": (_line, "function fbInFmt(v, dec){"), "fbDayT": (_fn, "function fbDayT(day){"), "MONTHS_GEN": (_two, "const MONTHS_GEN = "),
         "rpoMoney": (_line, "function rpoMoney(v, cls){"), "fbDepT": (_line, "function fbDepT(l){"), "escS": (_line, "function escS(s){")}


def узел(src, данные):
    куски = {k: f(src, h) for k, (f, h) in НУЖНЫ.items()}
    нет = [k for k, v in куски.items() if not v]
    if нет:
        return {"error": "на странице нет: " + ", ".join(нет)}
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "p.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "\n".join(куски.values())))
        json.dump(данные, open(fx, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=180)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                                 # noqa: BLE001
        return {"error": (r.stderr or r.stdout)[-1500:]}


def ключ(method, url, body):
    return f"{method} {url} " + json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


БЮДЖЕТ, ЗАПИСЬ = "/api/owner/finance/book/budget", "/api/owner/finance/book/entry"


async def страница():
    print("── STAR: сервер для страницы (настоящие ручки, база в памяти) ──")
    db, fr = await FF._сервер_готовь()
    # с 27 дек 2026 расход, которого в РП нет, не принимается: в РП здесь есть деньги (сам отказ — tools/test_no_minus.py)
    await db.fin_month_set("2026-08", {"rp_open": 100000})
    import owner_auth
    owner_auth.install_alerter(None)
    М, зови, СЕГ = FF.МЕС, FF._зови, FF.СЕГОДНЯ
    ПРОШ = "2026-08"
    ид = {}
    for name, body in (("Посты", dict(group="ads", cur="USD", plan=440, next="2026-09-05")),
                       ("Интеграция бота", dict(group="ads", plan=300, next="2026-09-28")),
                       ("Квартал", dict(group="ads", plan=1200, next="2026-08-15", period=3)),
                       ("Аренда JVC", dict(group="rent", plan=9000, next="2026-09-20", note="до 20-го")),
                       ("Аренда офис", dict(group="rent", plan=7000, office=True)),
                       ("Рент Тест", dict(group="car", plan=4200, next="2026-09-02", span=3))):
        код, отв = await зови(fr.handle_budget_set, "POST", {"month": М, "name": name, "as": "Т", **body})
        ид[name] = отв.get("id")
    # прошлый месяц: одна оплаченная и одна неоплаченная строка рекламы
    код, отв = await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "name": "Посты", "group": "ads", "cur": "USD", "plan": 440, "next": "2026-08-05", "as": "Т"})
    ид["авг"] = отв["id"]
    await зови(fr.handle_budget_set, "POST", {"month": ПРОШ, "name": "Интеграция бота", "group": "ads", "plan": 300, "next": "2026-08-28", "as": "Т"})
    await зови(fr.handle_entry_add, "POST", {"day": "2026-08-31", "book": "rp", "amount": 1614.8, "comment": "", "who": "", "line": ид["авг"], "as": "Т"})
    книга0 = await fr.build(М)
    курс = книга0["budget"]["salary"]["usd"]
    eq("курс месяца у сервера — 3,67; сегодня у сервера — 24 сентября", (курс, книга0["today"]), (3.67, СЕГ))
    # запросы, которые должна прислать страница, — по порядку; ответы — настоящих ручек
    сумма_постов = round(485 * курс, 2)                              # второй счёт: 485 $ по курсу месяца
    жду = [("POST", БЮДЖЕТ, {"month": М, "id": ид["Посты"], "name": "Посты", "plan": 485, "due": 0, "onward": True, "as": "Т"}, fr.handle_budget_set),
           ("POST", ЗАПИСЬ, {"day": СЕГ, "book": "rp", "amount": сумма_постов, "comment": "", "who": "", "line": ид["Посты"], "as": "Т", "ask": 1}, fr.handle_entry_add),
           ("POST", ЗАПИСЬ, {"day": СЕГ, "book": "rp", "amount": 350, "comment": "", "who": "", "line": ид["Интеграция бота"], "as": "Т", "ask": 1}, fr.handle_entry_add),
           ("POST", ЗАПИСЬ, {"day": СЕГ, "book": "rp", "amount": 9100, "comment": "", "who": "", "line": ид["Аренда JVC"], "as": "Т", "ask": 1}, fr.handle_entry_add),
           ("POST", ЗАПИСЬ, {"day": СЕГ, "book": "rp", "amount": 7000, "comment": "", "who": "", "line": ид["Аренда офис"], "as": "Т", "ask": 1}, fr.handle_entry_add),
           ("POST", ЗАПИСЬ, {"day": СЕГ, "book": "rp", "amount": 4200, "comment": "", "who": "", "line": ид["Рент Тест"], "as": "Т", "ask": 1}, fr.handle_entry_add)]
    ответы, коды = {}, []
    for method, url, body, ручка in жду:
        код, отв = await зови(ручка, method, body)
        коды.append((код, отв.get("error")))
        ответы[ключ(method, url, body)] = отв
    eq("сервер принял все шесть запросов страницы", коды, [(200, None)] * 6)
    итог = await fr.build(М)
    прош = await fr.build(ПРОШ)
    стр = lambda b, name: [x for x in b["budget"]["lines"] if x["name"] == name][0]
    eq("сервер после этих запросов: план «Постов» 485 $, факт по статьям — что вписано карандашом",
       [(стр(итог, n)["plan"], стр(итог, n)["fact"]) for n in ("Посты", "Интеграция бота", "Аренда JVC", "Аренда офис", "Рент Тест", "Квартал")],
       [(485, сумма_постов), (300, 350), (9000, 9100), (7000, 7000), (4200, 4200), (1200, 0)])
    eq("в книге дня — пять оплат с этими суммами и статьями",
       sorted((e["amount"], e["line"]) for d in итог["days"] if d["day"] == СЕГ for e in d["expenses"]),
       sorted([(сумма_постов, ид["Посты"]), (350, ид["Интеграция бота"]), (9100, ид["Аренда JVC"]), (7000, ид["Аренда офис"]), (4200, ид["Рент Тест"])]))

    print("── STAR: страница (настоящие функции, нажатия по разметке) ─────")
    src = open(PAGE, encoding="utf-8").read()
    r = узел(src, {"today": СЕГ, "now": СЕГ + "T12:00:00", "book": книга0, "past": прош, "final": итог, "ids": ид, "replies": ответы})
    eq("страница исполнилась", r.get("error"), None)
    if r.get("error"):
        return
    запросы = lambda *i: [ключ(*жду[k][:3]) for k in i]
    ВОПРОС = lambda sub, focus=False: {"kind": "choice", "t": "Единоразово или постоянно?", "sub": sub, "ok": "Единоразово", "no": "Постоянно",
                                      "okC": "go", "noC": "go", "focus": focus}

    # ── вид строки ──
    a = {x["name"]: x for x in r["ads0"]["all"]}
    eq("«Реклама»: три строки, страница открыта своим ключом, поля суммы нет", (sorted(a), r["ads0"]["key"], r["ads0"]["edit"]),
       (["Интеграция бота", "Квартал", "Посты"], "pay:ads", None))
    eq("у каждой неоплаченной строки сумма — кнопка с карандашом («Изменить сумму»), число внутри неё; рядом «Оплатил»",
       [(a[n]["pencil"], a[n]["labels"], a[n]["field"]) for n in sorted(a)],
       [({"aria": "Изменить сумму", "icon": True, "type": "button", "inside": True}, ["Оплатил"], None)] * 3)
    eq("числа строк — план: 300 AED; 1 200 AED; у долларовой — 1 615 AED и «440 $» под названием",
       [(a[n]["sum"], a[n]["unit"], a[n]["meta"]) for n in ("Интеграция бота", "Квартал", "Посты")],
       [("300", "AED", ["Следующий платёж: 28.09.2026"]), ("1 200", "AED", ["раз в 3 мес · в месяц 400", "Следующий платёж: 15.11.2026"]),
        ("1 615", "AED", ["440 $", "Следующий платёж: 5.10.2026"])])
    eq("тон срока: через 4 дня — золотым, дальше — зелёным", [a[n]["tones"] for n in ("Интеграция бота", "Посты")],
       [[["Следующий платёж: 28.09.2026", "rp-soon"]], [["Следующий платёж: 5.10.2026", ""]]])

    # ── карандаш: сумма становится полем ──
    x = r["i_open"]
    eq("карандаш у «Интеграции бота»: число стало полем на своём месте — «300» и AED, курсор в нём, число выделено; «Оплатил» на месте",
       (x["rows"]["Интеграция бота"], x["edit"], x["focus"], x["sel"]),
       ({"sum": None, "unit": None, "ok": False, "meta": ["Следующий платёж: 28.09.2026"], "labels": ["Оплатил"], "pencil": False, "field": ["300", "AED"]},
        {"id": ид["Интеграция бота"], "v": "300"}, True, True))
    eq("поле — числовая клавиатура, своей кнопки над клавиатурой нет (значит, будет общая «Готово»), подпись для чтения с экрана; id поля — не имя функции",
       (x["full"]["field"]["mode"], x["full"]["field"]["kbOwn"], x["full"]["field"]["aria"], x["full"]["field"]["id"], "function fbPaySumFld" in src),
       ("decimal", False, "Сумма, AED", "fbPaySumFld", False))
    eq("остальные строки при этом — как были, вопросов и запросов нет", (x["rows"]["Посты"]["pencil"], x["rows"]["Квартал"]["pencil"], x["asks"], x["reqs"]), (True, True, [], []))

    # ── «Единоразово» ──
    x = r["i_once"]
    eq("набрали 350, «Готово»: вопрос «Единоразово или постоянно?» с суммами «было → стало», две кнопки одного вида; клавиатура к вопросу уже убрана",
       x["asks"], [ВОПРОС("Интеграция бота · 300 AED → 350 AED")])
    eq("ответ «Единоразово»: в строке 350 AED и «Единоразово · план 300 AED», снова карандаш; на сервер ничего не ушло",
       (x["rows"]["Интеграция бота"], x["reqs"], x["edit"], list(x["once"].values())),
       ({"sum": "350", "unit": "AED", "ok": False, "meta": ["Единоразово · план 300 AED", "Следующий платёж: 28.09.2026"], "labels": ["Оплатил"], "pencil": True, "field": None},
        [], None, [350]))
    eq("карандаш ещё раз: в поле стоит вписанная сумма", (r["i_reopen"]["rows"]["Интеграция бота"]["field"], r["i_reopen"]["asks"]), (["350", "AED"], []))
    eq("закрыли без правки — вопроса нет, сумма та же", (r["i_same"]["asks"], r["i_same"]["rows"]["Интеграция бота"]["sum"], list(r["i_same"]["once"].values())), ([], "350", [350]))
    x = r["bg"]
    eq("книга обновилась фоном, пока в поле стоит курсор: страница под курсором не перерисовывается, набранное («35») и курсор на месте; "
       "дописали до 350 и закрыли — вопроса нет, сумма 350",
       (x["painted"], x["focus"], x["val"], x["kept"], x["after"]["asks"], x["after"]["rows"]["Интеграция бота"]["sum"]), (False, True, "35", "35", [], "350"))
    eq("стёрли число — разовая сумма снята без вопроса, в строке снова план", (r["i_clear"]["asks"], r["i_clear"]["rows"]["Интеграция бота"]["sum"],
       r["i_clear"]["rows"]["Интеграция бота"]["meta"], r["i_clear"]["once"]), ([], "300", ["Следующий платёж: 28.09.2026"], {}))
    eq("вернули в поле план (300) — разовая сумма снята без вопроса", (list(r["i_again"]["once"].values()), r["i_plan"]["asks"], r["i_plan"]["rows"]["Интеграция бота"]["sum"], r["i_plan"]["once"]),
       ([350], [], "300", {}))
    eq("число с пробелами и запятой («350,00») понято как 350", (r["i_comma"]["asks"], r["i_comma"]["rows"]["Интеграция бота"]["sum"], list(r["i_comma"]["once"].values())),
       ([ВОПРОС("Интеграция бота · 300 AED → 350 AED")], "350", [350]))
    eq("Enter в поле = «Готово»: вопрос (план 300 → 360); закрыли мимо кнопок — сумма как была (350), запросов нет",
       (r["i_enter"]["asks"], r["i_enter"]["rows"]["Интеграция бота"]["sum"], list(r["i_enter"]["once"].values()), r["i_enter"]["reqs"], r["i_enter"]["edit"]),
       ([ВОПРОС("Интеграция бота · 300 AED → 360 AED")], "350", [350], [], None))
    eq("Escape — правка брошена без вопроса", (r["i_esc"]["asks"], r["i_esc"]["rows"]["Интеграция бота"]["sum"], r["i_esc"]["rows"]["Интеграция бота"]["field"], r["i_esc"]["edit"]),
       ([], "350", None, None))

    # ── две строки ──
    x = r["q_other"]
    eq("в «Квартале» набрано 1 300, нажали карандаш «Постов»: вопрос про «Квартал» (закрыт без ответа) — сумма «Квартала» как была, поле «Постов» не открылось",
       (x["asks"], x["rows"]["Квартал"]["sum"], x["rows"]["Квартал"]["field"], x["rows"]["Посты"]["field"], x["edit"], x["once"] == r["i_esc"]["once"]),
       ([ВОПРОС("Квартал · 1 200 AED → 1 300 AED")], "1 200", None, None, None, True))
    x = r["q_other_ok"]
    eq("то же, на вопрос ответили «Единоразово»: сумма «Квартала» стала разовой (1 300), а поле «Постов» не открылось — нажатие ушло на вопрос; разовую сумму потом сняли без вопроса",
       (x["asks"], x["rows"]["Квартал"]["sum"], "Единоразово · план 1 200 AED" in x["rows"]["Квартал"]["meta"], x["rows"]["Квартал"]["field"], x["rows"]["Посты"]["field"], x["edit"],
        x["once"].get(ид["Квартал"]), r["q_other_clear"]["asks"], r["q_other_clear"]["rows"]["Квартал"]["sum"], r["q_other_clear"]["once"] == r["i_esc"]["once"]),
       ([ВОПРОС("Квартал · 1 200 AED → 1 300 AED")], "1 300", True, None, None, None, 1300, [], "1 200", True))
    x = r["p_open"]
    eq("в «Квартале» поле без правки, нажали карандаш «Постов»: вопроса нет, поле «Квартала» закрылось, открылось поле «Постов»",
       (x["asks"], x["rows"]["Квартал"]["field"], x["rows"]["Квартал"]["pencil"], x["edit"]["id"] if x["edit"] else None), ([], None, True, ид["Посты"]))

    # ── доллары ──
    eq("у статьи в долларах поле — в долларах: «440» и $, а под названием — сколько это в AED",
       (x["rows"]["Посты"]["field"], x["full"]["field"]["aria"], x["rows"]["Посты"]["meta"], x["eq"]),
       (["440", "$"], "Сумма, $", ["= 1 615 AED", "Следующий платёж: 5.10.2026"], "= 1 615 AED"))
    x = r["p_typed"]
    eq("набирают 485 — пересчёт в AED идёт на ходу (485 × 3,67 = 1 779,95)", (x["eq"], x["edit"]["v"], x["asks"], x["reqs"]), ("= 1 780 AED", "485", [], []))

    x = r["p_once"]
    eq("«Готово» с 470 — вопрос в долларах, ответ «Единоразово»: в строке 1 725 AED по курсу месяца (470 × 3,67), «470 $» и «Единоразово · план 440 $»; на сервер ничего не ушло",
       (x["asks"], x["reqs"], x["rows"]["Посты"], x["once"].get(ид["Посты"])),
       ([ВОПРОС("Посты · 440 $ → 470 $")], [],
        {"sum": "1 725", "unit": "AED", "ok": False, "meta": ["470 $", "Единоразово · план 440 $", "Следующий платёж: 5.10.2026"], "labels": ["Оплатил"], "pencil": True, "field": None}, 470))
    x = r["p_reopen"]
    eq("карандаш снова — в поле разовая сумма в долларах, под названием её AED; вопросов нет", (x["rows"]["Посты"]["field"], x["eq"], x["asks"]), (["470", "$"], "= 1 725 AED", []))

    # ── «Постоянно» ──
    x = r["p_perm"]
    eq("485 и «Готово» — вопрос в долларах, от плана (440 $ → 485 $); ответ «Постоянно»: на сервер ушёл новый план статьи (этот месяц и дальше), и только он",
       (x["asks"], x["reqs"]), ([ВОПРОС("Посты · 440 $ → 485 $")], запросы(0)))
    eq("строка — с новым планом от сервера: 1 780 AED и «485 $», пометки «Единоразово» нет — разовая сумма этой строки (470 $) снята; разовая сумма другой строки цела",
       (x["rows"]["Посты"], x["edit"], list(x["once"].values()), x["rows"]["Интеграция бота"]["sum"]),
       ({"sum": "1 780", "unit": "AED", "ok": False, "meta": ["485 $", "Следующий платёж: 5.10.2026"], "labels": ["Оплатил"], "pencil": True, "field": None}, None, [350], "350"))

    # ── «Оплатил» ──
    x = r["p_paid"]
    eq("«Оплатил» у «Постов» (срок 5-го прошёл, платят за этот месяц): вопроса «До платежа осталось» нет; ушла оплата на 1 779,95 — новый план по курсу",
       (x["asks"], x["reqs"], x["toasts"]), ([], запросы(1), []))
    eq("строка оплачена: сумма зелёным, «Оплачено 24 сентября», под ним «Следующий платёж: 5.10.2026», «Отменить», карандаша нет",
       (x["rows"]["Посты"], x["full"]["tones"]),
       ({"sum": "1 780", "unit": "AED", "ok": True, "meta": ["Оплачено 24 сентября", "Следующий платёж: 5.10.2026"], "labels": ["Отменить"], "pencil": False, "field": None},
        [["Оплачено 24 сентября", ""], ["Следующий платёж: 5.10.2026", ""]]))
    x = r["i_guard_no"]
    eq("«Оплатил» у «Интеграции бота» за 4 дня до срока: вопрос остался; «Вернуться назад» — оплаты нет, вписанная сумма цела",
       (x["asks"], x["reqs"], x["rows"]["Интеграция бота"]["sum"], list(x["once"].values())),
       ([{"kind": "dialog", "t": "Вы уверены?", "sub": "До платежа осталось 4 дня", "ok": "Оплатил", "no": "Вернуться назад"}], [], "350", [350]))
    x = r["i_paid"]
    eq("ещё раз, «Оплатил» в вопросе: ушла оплата на 350 — вписанная карандашом сумма, а не план 300", (len(x["asks"]), x["reqs"]), (1, запросы(2)))
    eq("строка оплачена на 350; следующий платёж — уже 28 октября (сервер считает от оплаты); разовая сумма ушла в оплату",
       (x["rows"]["Интеграция бота"], x["once"]),
       ({"sum": "350", "unit": "AED", "ok": True, "meta": ["Оплачено 24 сентября", "Следующий платёж: 28.10.2026"], "labels": ["Отменить"], "pencil": False, "field": None}, {}))
    x = r["q_guard"]
    eq("«Квартал»: в этом месяце платежа нет, до срока 7 недель — вопрос «До платежа осталось» на месте; отказ — оплаты нет",
       (x["asks"], x["reqs"]), ([{"kind": "dialog", "t": "Вы уверены?", "sub": "До платежа осталось 7 недель", "ok": "Оплатил", "no": "Вернуться назад"}], []))
    x = r["q_dismiss"]
    eq("в поле набрано 1 250 и сразу «Оплатил»: сперва вопрос о сумме; закрыли без ответа — оплаты нет, сумма как была",
       (x["asks"], x["reqs"], x["rows"]["Квартал"]["sum"], x["rows"]["Квартал"]["field"], x["edit"]),
       ([ВОПРОС("Квартал · 1 200 AED → 1 250 AED")], [], "1 200", None, None))
    x = r["q_twice"]
    eq("то же, «Оплатил» нажали дважды подряд: вопрос о сумме один (второе нажатие ждёт тот же ответ), оплаты нет",
       (x["asks"], x["reqs"], x["rows"]["Квартал"]["sum"], x["rows"]["Квартал"]["field"], x["edit"]),
       ([ВОПРОС("Квартал · 1 200 AED → 1 250 AED")], [], "1 200", None, None))
    x = r["u_busy"]
    eq("в поле «Квартала» набрано 1 250, нажали «Отменить» у оплаченных «Постов»: сперва вопрос о сумме — окна «Отменить оплату?» нет, запроса нет, "
       "оплата «Постов» на месте; вопрос закрыли — сумма «Квартала» как была",
       (x["asks"], x["reqs"], x["rows"]["Посты"]["labels"], x["rows"]["Посты"]["ok"], x["rows"]["Квартал"]["sum"], x["rows"]["Квартал"]["field"], x["edit"]),
       ([ВОПРОС("Квартал · 1 200 AED → 1 250 AED")], [], ["Отменить"], True, "1 200", None, None))
    x = r["u_free"]
    eq("поле «Квартала» открыто без правки — «Отменить» спрашивает своё; «Вернуться назад» — оплата на месте, поле закрыто без вопроса о сумме",
       (x["asks"], x["reqs"], x["rows"]["Посты"]["labels"], x["rows"]["Квартал"]["field"], x["edit"]),
       ([{"kind": "dialog", "t": "Отменить оплату?", "sub": "Расход уйдёт из фактического, строка вернётся к «Оплатил».", "ok": "Отменить оплату", "no": "Вернуться назад"}],
        [], ["Отменить"], None, None))

    # ── «Аренда офисов» ──
    a = {x["name"]: x for x in r["rent0"]["all"]}
    eq("«Аренда офисов»: здание с кодом района и офис — у обоих карандаш", (r["rent0"]["key"], {n: (v["sum"], bool(v["pencil"]), v["meta"]) for n, v in a.items()}),
       ("pay:rent", {"B1JVC": ("9 000", True, ["до 20-го", "Следующий платёж: 20.10.2026"]), "Офис": ("7 000", True, [])}))
    x = r["j_paid"]
    eq("набрали 9 100 и сразу «Оплатил», не закрывая поле: вопрос (к нему курсор из поля уже убран — клавиатура не закрывает окно), ответ «Единоразово» — и следом "
       "оплата на 9 100 одним ходом; срок 20-го прошёл — второго вопроса нет",
       (x["asks"], x["reqs"]), ([ВОПРОС("B1 JVC · 9 000 AED → 9 100 AED")], запросы(3)))
    eq("строка оплачена на 9 100, следующий платёж 20 октября; план здания у сервера прежний — 9 000",
       (x["rows"]["B1JVC"], стр(итог, "Аренда JVC")["plan"]),
       ({"sum": "9 100", "unit": "AED", "ok": True, "meta": ["до 20-го", "Оплачено 24 сентября", "Следующий платёж: 20.10.2026"], "labels": ["Отменить"], "pencil": False, "field": None}, 9000))
    eq("офис: поле открыли («7000») и закрыли без правки — вопроса нет", (r["o_open"]["rows"]["Офис"]["field"], r["o_same"]["asks"], r["o_same"]["rows"]["Офис"]["sum"], r["o_same"]["once"]),
       (["7000", "AED"], [], "7 000", {}))
    x = r["o_paid"]
    eq("«Оплатил» без правки — план, как и раньше (7 000); у статьи без даты платежа срока нет и после оплаты",
       (x["asks"], x["reqs"], x["rows"]["Офис"]), ([], запросы(4),
        {"sum": "7 000", "unit": "AED", "ok": True, "meta": ["Оплачено 24 сентября"], "labels": ["Отменить"], "pencil": False, "field": None}))

    # ── «Аренда машин» ──
    a = r["car0"]["all"][0]
    eq("«Аренда машин»: карандаш у рента, срок — окном, строка чека на месте", (r["car0"]["key"], a["name"], a["sum"], bool(a["pencil"]), a["meta"], a["rcp"]),
       ("pay:car", "Рент Тест", "4 200", True, ["Платёж: 2.10 — 5.10.2026"], True))
    x = r["r_fail"]
    eq("«Постоянно», а сервер план не принял: «Не удалось сохранить», сумма как была, разовой суммы нет",
       (x["asks"], len(x["reqs"]), x["toasts"], x["rows"]["Рент Тест"]["sum"], x["rows"]["Рент Тест"]["field"], x["once"], x["edit"]),
       ([ВОПРОС("Рент Тест · 4 200 AED → 4 321 AED")], 1, ["Не удалось сохранить"], "4 200", None, {}, None))
    x = r["r_leave"]
    eq("ушли со страницы с открытым полем и вернулись: поля нет, вопроса не было, сумма — план", (x["asks"], x["reqs"], x["rows"]["Рент Тест"]["field"], x["rows"]["Рент Тест"]["sum"], x["edit"], x["once"]),
       ([], [], None, "4 200", None, {}))
    x = r["r_drop"]
    eq("смена страницы при открытом поле: курсор из поля убирает сама страница (убранное со страницы поле «фокус ушёл» не говорит), правка брошена, "
       "вопроса нет; вернулись — сумма план",
       (x["had"], x["blurred"], x["edit"], x["after"]["asks"], x["after"]["reqs"], x["after"]["rows"]["Рент Тест"]["field"], x["after"]["rows"]["Рент Тест"]["sum"], x["after"]["once"]),
       (True, True, None, [], [], None, "4 200", {}))
    x = r["n_same"]
    eq("поле суммы открыто без правки, курсор в нём (на айфоне нажатие на кнопку его не убирает); «Чека нет»: правка закрыта без вопроса, "
       "переключатель сработал, страница перерисована",
       (x["had"], x["painted"], x["no"], x["asks"], x["rows"]["Рент Тест"]["field"], x["edit"], x["focus"]),
       (True, True, {ид["Рент Тест"]: True}, [], None, None, False))
    x = r["n_ask"]
    eq("в поле набрано 4 300, курсор в нём; «Чека нет» ещё раз: отметка снята тем же нажатием и страница перерисована, курсор из поля убран, "
       "вопрос о сумме задан сразу; «Единоразово» — в строке 4 300",
       (x["had"], x["painted"], x["blurred"], x["no"], x["asks"], x["reqs"], x["rows"]["Рент Тест"]["sum"], x["rows"]["Рент Тест"]["field"], x["once"], x["edit"]),
       (True, True, True, {}, [ВОПРОС("Рент Тест · 4 200 AED → 4 300 AED")], [], "4 300", None, {ид["Рент Тест"]: 4300}, None))
    x = r["c_same"]
    eq("«Добавить чек» при открытом поле без правки: поле закрыто без вопроса, окно снимка открыто для этой строки",
       (x["cam"], x["pick"], x["asks"], x["rows"]["Рент Тест"]["field"], x["edit"]), ([ид["Рент Тест"]], ид["Рент Тест"], [], None, None))
    x = r["c_ask"]
    eq("«Добавить чек» при открытом поле с другим числом (4 400): сперва вопрос о сумме — окно снимка поверх него не открывается; вопрос закрыли — сумма прежняя (4 300)",
       (x["cam"], x["pick"], x["asks"], x["reqs"], x["rows"]["Рент Тест"]["sum"], x["rows"]["Рент Тест"]["field"], x["edit"]),
       ([], None, [ВОПРОС("Рент Тест · 4 200 AED → 4 400 AED")], [], "4 300", None, None))
    eq("стёрли разовую сумму рента — снова план 4 200, без вопроса", (r["c_clear"]["asks"], r["c_clear"]["rows"]["Рент Тест"]["sum"], r["c_clear"]["once"]), ([], "4 200", {}))
    x = r["r_paid"]
    eq("«Оплатил» у рента: план 4 200; оплачено, следующее окно 2–5 октября",
       (x["reqs"], x["rows"]["Рент Тест"]),
       (запросы(5), {"sum": "4 200", "unit": "AED", "ok": True, "meta": ["Оплачено 24 сентября", "Платёж: 2.10 — 5.10.2026"], "labels": ["Отменить"], "pencil": False, "field": None}))

    # ── книга обновилась под открытым полем ──
    оплачена = lambda z, имя: [z["rows"][имя][k] for k in ("sum", "ok", "labels", "pencil", "field")]
    x = r["x_same"]
    eq("в строке правили сумму, а её тем временем оплатили с другого входа (книга обновилась, страница под курсором не перерисована): на экране ещё поле и «Оплатил»; "
       "нажали «Оплатил» — ни вопросов, ни второй оплаты, строка стала «Оплачено» с «Отменить»",
       (x["stale"]["field"], x["stale"]["labels"], x["asks"], x["reqs"], оплачена(x, "Квартал"), x["edit"], x["focus"]),
       (["1200", "AED"], ["Оплатил"], [], [], ["1 200", True, ["Отменить"], False, None], None, False))
    x = r["x_ask"]
    eq("то же, когда в поле набрано другое число: о сумме оплаченной строки не спрашиваем, оплаты нет, разовой суммы не осталось",
       (x["asks"], x["reqs"], оплачена(x, "Квартал"), x["edit"], x["once"]), ([], [], ["1 200", True, ["Отменить"], False, None], None, {}))
    x = r["x_done"]
    eq("набрали другое число и закрыли поле («Готово»), а строка уже оплачена: вопроса нет, строка — «Оплачено»",
       (x["asks"], x["reqs"], оплачена(x, "Квартал"), x["edit"], x["once"]), ([], [], ["1 200", True, ["Отменить"], False, None], None, {}))
    x = r["x_other"]
    eq("правили одну строку, а оплатили тем временем другую: «Оплатил» у той со старого экрана — ни вопросов, ни второй оплаты; "
       "правка первой закрыта без вопроса, вторая стала «Оплачено»",
       (x["before"]["labels"], x["before"]["ok"], x["asks"], x["reqs"], x["rows"]["Посты"]["ok"], x["rows"]["Посты"]["labels"], x["rows"]["Квартал"]["field"], x["rows"]["Квартал"]["labels"], x["edit"]),
       (["Оплатил"], False, [], [], True, ["Отменить"], None, ["Оплатил"], None))
    x = r["x_pen"]
    eq("то же, а у оплаченной тем временем строки со старого экрана нажали карандаш (он ещё на экране): поле не открывается — у оплаченной строки править нечего; "
       "вопросов и запросов нет, правка первой закрыта, открытой правки не осталось, вторая стала «Оплачено»",
       (x["before"]["pencil"], x["before"]["ok"], x["asks"], x["reqs"], x["rows"]["Посты"]["ok"], x["rows"]["Посты"]["labels"], x["rows"]["Посты"]["field"], x["rows"]["Квартал"]["field"], x["edit"], x["focus"]),
       (True, False, [], [], True, ["Отменить"], None, None, None, False))

    # ── прошлый месяц, «Бюджет», помощники ──
    eq("прошлый месяц: у оплаченной строки — «Оплачено 31 августа» без следующего платежа; у неоплаченной — карандаш и срок, как раньше",
       sorted((x["sum"], x["ok"], x["meta"], x["labels"], x["pencil"]) for x in r["past"]["all"]),
       sorted([("1 615", True, ["Оплачено 31 августа"], ["Отменить"], False), ("300", False, ["Следующий платёж: 28.09.2026"], ["Оплатил"], True)]))
    eq("«Бюджет» (строка статьи) берёт тот же срок сервера: у оплаченной «Интеграции бота» — 28.10.2026",
       (r["sub"]["Интеграция бота"], r["sub"]["Посты"], r["sub"]["Рент Тест"]), ("Следующий платёж: 28.10.2026", "Следующий платёж: 5.10.2026", "Платёж: 2.10 — 5.10.2026"))
    eq("число из поля: пробелы, запятая, точка, пусто, буквы, минус, неразрывный пробел, лишние знаки", r["num"], [485, 1236.79, 12.5, 0, 0, 0, -5, 1000, 10.01])
    eq("«то же число» — до полкопейки; курс — из книги, без книги 3,67", (r["same"], r["rate"]), ([True, False, True], [3.67, 3.67, 3.67]))
    eq("сумма словами: целая — с пробелом тысяч, с копейками — как вписана (7 200,5), лишний ноль не пишется, 7 200,999 — уже 7 201",
       r["sumT"], ["7 000", "7 200,5", "7 200,05", "1 779,95", "485", "0,5", "7 201", "1 234 567,8"])
    eq("страница прислала ровно эти запросы и в этом порядке: план «Постов», пять оплат (одна попытка плана рента сервером не принята)",
       [k for k in sum((r[n]["reqs"] for n in ("i_open", "i_once", "i_enter", "q_other", "q_other_ok", "q_other_clear", "p_typed", "p_once", "p_reopen", "p_perm", "p_paid", "i_guard_no", "i_paid", "q_guard", "q_dismiss", "q_twice", "u_busy", "u_free",
                                              "j_paid", "o_same", "o_paid", "r_leave", "n_same", "n_ask", "c_same", "c_ask", "c_clear", "r_paid", "x_same", "x_ask", "x_done", "x_other", "x_pen")), [])], запросы(0, 1, 2, 3, 4, 5))

    # ── по тексту ──
    код = lambda t: re.sub(r"//[^\n]*", "", t or "")
    раньше = lambda t, a, b: 0 <= t.find(a) < t.find(b)
    строка, оплата, готово = код(_fn(src, "function fbPayRow(b, l){")), код(_fn(src, "async function fbPayOpen(id){")), код(_fn(src, "function fbPaySumDone(id){"))
    eq("строка платежа и «Оплатил» на странице — по одной функции", (src.count("function fbPayRow("), src.count("function fbPayOpen("), src.count("function fbPaySumDone(")), (1, 1, 1))
    eq("сумму оплаты «Оплатил» и строка берут из одного места (fbPayAmt), мимо него план не читают",
       (оплата.count("fbPayAmt(b, l)"), "fbPaySum(l)" in оплата, строка.count("fbPayAmt(b, l)"), "fbPaySum(l)" in строка), (1, False, 1, False))
    eq("слово одно — «Единоразово»: в вопросе и в строке; «Разово» в строке и вопросе нет",
       (готово.count("'Единоразово'"), строка.count("Единоразово"), len(re.findall(r"(?<![а-яё])Разово", строка + готово + оплата))), (1, 2, 0))
    шапка, вход, отмена = код(_fn(src, "function rpoMount(page, key, content, dock, dockCls){")), код(_fn(src, "function fbRentPay(grp){")), код(_fn(src, "async function fbPayUndo(eid){"))
    eq("смена страницы «РП−» и вход на страницу оплат бросают открытую правку (fbPaySumDrop, курсор снимается до перерисовки); «Отменить» сначала закрывает правку — до своего окна",
       (шапка.count("fbPaySumDrop()"), раньше(шапка, "fbPaySumDrop()", "body.innerHTML = content"), вход.count("fbPaySumDrop()"), "FB.payEdit = null" in вход,
        отмена.count("fbPaySumBusy()"), раньше(отмена, "fbPaySumBusy()", "askDialog(")), (1, True, 1, False, 1, True))
    снимок, чеканет = код(_fn(src, "function fbRentShotPick(id){")), код(_fn(src, "function fbRentRcpNo(id){"))
    eq("«Добавить чек» и «Чека нет» у строки рента сначала закрывают открытую правку суммы — до окна снимка и до перерисовки",
       (снимок.count("fbPaySumBusy()"), раньше(снимок, "fbPaySumBusy()", ".click()"), чеканет.count("fbPaySumBusy()"), раньше(чеканет, "fbPaySumBusy()", "fbPagePaint()")),
       (1, True, 1, True))
    eq("вопрос — своим окном страницы, а не окном телеграма", ("askChoice(" in готово, "askYes(" in готово, "confirm(" in готово), (True, False, False))
    сервер = open(os.path.join(ROOT, "finance_routes.py"), encoding="utf-8").read()
    eq("сервер отдаёт сроку день оплаты статьи; срок считает одна функция",
       (len(re.findall(r"_schedule\(ln, month, today, paid\.get\(", сервер)), сервер.count("def _schedule("), len(re.findall(r"(?<![\w.])_schedule\(", сервер))), (1, 1, 2))


async def main():
    import finance_routes as fr
    правило(fr)
    await сервер_срок()
    await сервер_постоянно()
    await страница()
    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
