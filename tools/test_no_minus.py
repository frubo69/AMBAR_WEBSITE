"""«Никаких минусов»: больше, чем лежит на счету сейфа, с него не уходит.

Владелец, 27 дек 2026: «вот так не должно быть, когда ты переводишь с счета, на котором не хватает средств.
Допустим, у меня лежит в РП 20 тысяч, я пытаюсь перевести 25. Как это в минус уйдет? Он должен просто выдавать
ошибку и писать: на счете не хватает средств. Все, никаких минусов. Сколько денег есть, столько мы и
распределяем, столько мы и переводим. Столькими деньгами мы распоряжаемся, никак иначе».

Что проверяется:

  А. Числа владельца на настоящей ручке: 20 000 в РП, перевод 25 000 — отказ с остатком, ничего не записано;
     «всё равно» (force прежней страницы) не помогает; ровно 20 000 уходит, дальше — ни дирхама.
  Б. Каждая дверь, которой деньги уходят со счёта: шесть направлений перевода, «Выдать» из ЧП, расход по статье и
     без ответа «чем платили», аванс, долг, зарплата, «Криптой → Наличными», оплата Барракуде из ЧП, из РП и
     понемногу, оплата прежней ручкой. Сколько лежит — можно, на дирхам больше — 409 с названием счёта и остатком,
     книга цела.
  В. Распределение: больше выручки дня не подтвердить; правка подтверждённого дня забирает со счёта только то,
     что на нём осталось; деньги дня, который ещё не распределён, не потратить; черновик ничего не двигает.
  Г. Дни: запись прошедшим днём — не больше, чем лежало тогда и лежит после; граница месяца; остаток, вписанный
     руками; день до начала учёта; счёт, который в минусе и так, другим не мешает; оплата, из-за которой не
     хватит следующему дню; отмена перевода, деньги которого уже ушли.
  Д. Два запроса разом — деньги одни: проходит один.
  Е. Страница: отказы словами; сколько можно взять; окно «Не хватает в Барракуде», когда взять неоткуда;
     оплата, отказанная сервером; «Чем платили?» с нехваткой наличных; «Подтвердить распределение» заперта, пока
     набрано больше выручки; «Записать всё равно» осталось только у крипты.
  Ж. Порчи сервера и страницы: каждую обязаны поймать пункты, дойдя до конца сценария.

    python3 tools/test_no_minus.py [--без-порч]
"""
import asyncio, inspect, json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
for _k in ("BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN", "PROMO_BOT_TOKEN"):
    os.environ[_k] = ""                                             # до импорта кода проекта: ни в базу, ни в телеграм
import logging
logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402
import test_fin_done_flow as DF                                    # noqa: E402 — вырезать функции страницы

PAGE = os.path.join(ROOT, "owner", "index.html")
СЕГ, МЕС, ПРОШЛЫЙ = "2026-09-24", "2026-09", "2026-08"
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(name, got, want):
    ok = got == want
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def раздел(t):
    if not ТИХО[0]: print(t)


# ── Сервер ─────────────────────────────────────────────────────────────
class Сейф:
    """Чистая база в памяти и настоящие ручки: остатки на начало месяца — как сказано."""
    async def готовь(self, месяц=МЕС, **остатки):
        import crypto_book, fin_start
        self.db, self.fr = await FF._сервер_готовь()
        crypto_book.START_DAY = f"{ПРОШЛЫЙ}-01"
        fin_start._cache.update(day=None, at=0.0, loaded=False)

        async def _собрано(day, orders=None, marks=None): return [], ["JVC"]           # районы выручку сдали
        self.fr._cash_wait = _собрано
        if остатки:
            await self.db.fin_month_set(месяц, остатки)
        self.n = 0
        return self

    async def зови(self, ручка, метод="POST", **body):
        return await FF._зови(getattr(self.fr, ручка), метод, {"as": "Т", **body})

    async def стопки(self, day=СЕГ):
        d = next(x for x in (await self.fr.build(day[:7], light=True))["days"] if x["day"] == day)
        return [d["stack_b"], d["stack_rp"], d["stack_np"]]

    async def всё(self):
        """Всё, что записано о деньгах, — отказ не должен оставить следа."""
        out = {}
        for c in ("fin_days", "fin_entries", "fin_pay_items"):
            out[c] = sorted(json.dumps(x, default=str, sort_keys=True, ensure_ascii=False) for x in await self.db._db[c].find({}).to_list(500))
        return out

    async def заказ(self, day, total, **k):
        self.n += 1
        await self.db._db.orders.insert_one({"order_id": f"N{self.n}", "timestamp": f"{day}T15:{self.n % 60:02d}:00", "status": "delivered",
                                             "total": total, "tip": 0, "office_id": "jvc", **k})

    def перевод(self, amount, откуда="rp", куда="b", day=СЕГ, **k):
        return self.зови("handle_entry_add", day=day, book="mv", amount=amount, comment="", **{"from": откуда, "to": куда}, **k)

    def расход(self, amount, day=СЕГ, **k):
        return self.зови("handle_entry_add", day=day, book="rp", amount=amount, comment="Вода", **k)

    def оплата(self, pay, src="", rp=0, day=СЕГ, **k):
        return self.зови("handle_pay_b", day=day, pay=pay, src=src, rp=rp, **k)

    def поле(self, field, value, day=СЕГ):
        return self.зови("handle_day_set", day=day, field=field, value=value)

    def подтвердить(self, aside, collected, day=СЕГ):
        return self.зови("handle_day_ok", day=day, aside=aside, collected=collected)

    def убрать(self, eid):
        return self.зови("handle_entry_del", "DELETE", id=eid)


def отказ(ответ, *поля):
    код, r = ответ
    return (код, *(r.get(k) for k in ("error", *поля)))


async def владелец():
    раздел("── А. 20 000 в РП, переводим 25 000 ───────────────────────────────────")
    S = await Сейф().готовь(rp_open=20000, np_open=0, safe_b_open=0)
    было = await S.всё()
    eq("25 000 из 20 000 — отказ: счёт, остаток, день", отказ(await S.перевод(25000), "from", "from_t", "have", "day"),
       (409, "not_enough", "rp", "РП", 20000, СЕГ))
    eq("прежняя страница шлёт «Перевести всё равно» — тот же отказ", отказ(await S.перевод(25000, force=True), "from", "have"),
       (409, "not_enough", "rp", 20000))
    eq("не записано ничего, на счетах всё как было", (await S.всё() == было, await S.стопки()), (True, [0, 20000, 0]))
    eq("ровно 20 000 — переводится", ((await S.перевод(20000))[0], await S.стопки()), (200, [20000, 0, 0]))
    eq("дальше — ни дирхама", отказ(await S.перевод(1), "from", "have"), (409, "not_enough", "rp", 0))


async def двери():
    раздел("── Б. Каждая дверь: сколько лежит — можно, на дирхам больше — нельзя ──")
    ЕСТЬ = {"b": 5000, "rp": 7000, "np": 3000}
    имя = {"b": "Барракуда", "rp": "РП", "np": "ЧП"}

    async def статья(S, есть):
        await S.зови("handle_budget_set", month=МЕС, name="Хозтовары", plan=9000, group="")
        S.статья = next((l["id"] for l in (await S.fr.build(МЕС))["budget"]["lines"] if l["name"] == "Хозтовары"), "")

    async def криптой(S, есть):
        """Два расхода, записанные криптой: их способ меняют на «Наличными» — деньги уйдут из наличных РП."""
        await S.заказ("2026-09-02", 20000, payment_method="crypto", paid=True)
        S.кр = {v: (await S.расход(v, day="2026-09-03", pay="crypto"))[1].get("id") for v in (есть, есть + 1)}

    готовить = {"расход по статье, «Наличными»": статья, "расход криптой меняют на «Наличными»": криптой}
    двери = [(f"перевод {имя[a]} → {имя[b]}", a, ЕСТЬ[a], lambda S, v, a=a, b=b: S.перевод(v, a, b)) for a in ЕСТЬ for b in ЕСТЬ if a != b] + [
        ("«Выдать» из ЧП", "np", 3000, lambda S, v: S.зови("handle_entry_add", day=СЕГ, book="np", amount=v, who="владелец", comment="")),
        ("расход по статье, «Наличными»", "rp", 7000, lambda S, v: S.расход(v, line=S.статья, pay="cash", ask=1)),
        ("расход со страницы, которая «чем платили» не спрашивает", "rp", 7000, lambda S, v: S.расход(v)),
        ("аванс", "rp", 7000, lambda S, v: S.зови("handle_pay_item_add", name="Проверка", kind="advance", amount=v, day=СЕГ)),
        ("долг", "rp", 7000, lambda S, v: S.зови("handle_pay_item_add", name="Проверка", kind="loan", amount=v, day=СЕГ, per_month=500)),
        ("зарплата", "rp", 7000, lambda S, v: S.зови("handle_pay_out", name="Проверка", amount=v, day=СЕГ)),
        ("расход криптой меняют на «Наличными»", "rp", 7000, lambda S, v: S.зови("handle_entry_pay", id=S.кр[v], pay="cash")),
    ]
    for что, k, есть, шлёт in двери:
        S = await Сейф().готовь(safe_b_open=5000, rp_open=7000, np_open=3000)
        if что in готовить: await готовить[что](S, есть)
        было = await S.всё()
        нет = await шлёт(S, есть + 1)
        цела = await S.всё() == было
        да = (await шлёт(S, есть))[0]
        i = ["b", "rp", "np"].index(k)
        eq(f"{что}: на 1 больше — отказ, книга цела; всё, что есть, — можно, на счету ноль",
           (отказ(нет, "from", "have"), цела, да, (await S.стопки())[i]), ((409, "not_enough", k, есть), True, 200, 0))

    # Оплата Барракуде: 5 000 лежит у неё, недостающее — из выбранного счёта
    async def плати(pay, src, rp=0, **k):
        S = await Сейф().готовь(safe_b_open=5000, rp_open=7000, np_open=3000)
        было = await S.всё()
        код, r = await S.оплата(pay, src, rp, **k)
        return код, r, (await S.стопки() if код == 200 else await S.всё() == было)
    код, r, цела = await плати(8001, "np")
    eq("оплата 8 001 с недостающим из ЧП (3 001 при 3 000) — отказ с остатками всех трёх", (код, *(r.get(k) for k in ("error", "short", "b", "np", "rp")), цела),
       (409, "not_enough", 3001, 5000, 3000, 7000, True))
    eq("оплата 8 000 — вся ЧП до нуля", (await плати(8000, "np"))[::2], (200, [0, 7000, 0]))
    eq("недостающее из РП: 7 001 — отказ", [(await плати(12001, "rp"))[i] for i in (0, 2)], [409, True])
    eq("7 000 — РП до нуля", (await плати(12000, "rp"))[::2], (200, [0, 0, 3000]))
    eq("понемногу, из РП больше, чем там лежит, — отказ", [(await плати(14000, "mix", 7001))[i] for i in (0, 2)], [409, True])
    eq("понемногу, из ЧП больше, чем там лежит, — отказ", [(await плати(14000, "mix", 5999))[i] for i in (0, 2)], [409, True])
    eq("понемногу всё, что есть на трёх, — можно, на счетах нули", (await плати(15000, "mix", 7000))[::2], (200, [0, 0, 0]))
    код, r, цела = await плати(15001, "np", force=True)
    eq("больше, чем на всех трёх вместе, — отказ и с «Записать всё равно» прежней страницы", (код, r.get("error"), цела), (409, "not_enough", True))
    S = await Сейф().готовь(safe_b_open=5000, rp_open=7000, np_open=3000)
    eq("оплата прежней ручкой (без источника): недостающее из ЧП, больше нельзя",
       (отказ(await S.поле("pay", 8001), "from"), (await S.поле("pay", 8000))[0], await S.стопки()), ((409, "not_enough", "np"), 200, [0, 7000, 0]))
    код, r = await S.оплата(8001, "np")
    eq("правка записанной оплаты: взятое на неё же — в остатке (в ЧП ноль, а взять можно 3 000)", (код, *(r.get(k) for k in ("error", "b", "np", "rp"))), (409, "not_enough", 5000, 3000, 7000))
    eq("та же оплата меньше — деньги возвращаются", ((await S.оплата(6000, "np"))[0], await S.стопки()), (200, [0, 7000, 2000]))


async def распределение():
    раздел("── В. Распределение: сколько есть, столько и делим ────────────────────")
    S = await Сейф().готовь(rp_open=0, np_open=0, safe_b_open=0)
    await S.заказ(СЕГ, 10000)
    eq("выручка дня 10 000 ещё не распределена — со счёта её не взять", отказ(await S.перевод(100), "from", "have"), (409, "not_enough", "rp", 0))
    было = await S.всё()
    eq("Барракуде 6 000 и в РП 4 001 — отказ с выручкой дня", (отказ(await S.подтвердить(6000, 4001), "base"), await S.всё() == было), ((409, "over_split", 10000), True))
    eq("черновик больше выручки счетов не двигает и пишется", ((await S.поле("aside", 12000))[0], await S.стопки()), (200, [0, 0, 0]))
    eq("6 000 и 4 000 — всё, что есть; в ЧП ноль", ((await S.подтвердить(6000, 4000))[0], await S.стопки()), (200, [6000, 4000, 0]))
    eq("подтверждённый день: полем больше выручки не вписать", отказ(await S.поле("aside", 6001), "base"), (409, "over_split", 10000))
    eq("теперь из РП уходит 4 000", (отказ(await S.расход(4001), "have"), (await S.расход(3500))[0], await S.стопки()), ((409, "not_enough", 4000), 200, [6000, 500, 0]))
    eq("переподтвердить с меньшим РП: оттуда уже потрачено 3 500 — меньше нельзя", отказ(await S.подтвердить(6000, 3499), "from"), (409, "not_enough", "rp"))
    eq("то же полем", отказ(await S.поле("collected", 3499), "from"), (409, "not_enough", "rp"))
    eq("ровно столько, сколько потрачено, — можно: разница ушла в ЧП", ((await S.подтвердить(6000, 3500))[0], await S.стопки()), (200, [6000, 0, 500]))
    eq("доп. РП+ поднимает РП, убрать его после траты нельзя",
       ((await S.поле("extra_rp", 900))[0], (await S.расход(800))[0], отказ(await S.поле("extra_rp", None), "from"), (await S.поле("extra_rp", 800))[0], await S.стопки()),
       (200, 200, (409, "not_enough", "rp"), 200, [6000, 0, 500]))
    # «Собрал по факту» — не распоряжение, а то, как было: пишется всегда
    eq("«Собрал по факту» меньше распределённого — пишется", (await S.поле("handed_fact", 9000))[0], 200)


async def дни():
    раздел("── Г. Прошедший день, граница месяца, начало учёта ────────────────────")
    S = await Сейф().готовь(rp_open=1000, np_open=0, safe_b_open=0)
    eq("20-го в РП пришло 19 000", (await S.зови("handle_entry_add", day="2026-09-20", book="in", amount=19000, comment="Пополнение"))[0], 200)
    eq("5-м числом больше тогдашней тысячи не взять, хотя сегодня 20 000", отказ(await S.перевод(1001, day="2026-09-05"), "have", "day"), (409, "not_enough", 1000, "2026-09-05"))
    eq("тысячу — можно", (await S.перевод(1000, day="2026-09-05"))[0], 200)
    S = await Сейф().готовь(rp_open=20000, np_open=0, safe_b_open=0)
    await S.расход(15000, day="2026-09-20")
    eq("10-го лежало 20 000, но 20-го ушло 15 000: 10-м числом — не больше пяти; день в ответе — сегодня",
       (отказ(await S.перевод(5001, day="2026-09-10"), "have", "day"), (await S.перевод(5000, day="2026-09-10"))[0], await S.стопки()),
       ((409, "not_enough", 5000, СЕГ), 200, [5000, 0, 0]))
    # месяц назад: остаток переезжает, и тамошняя запись видит сентябрьские траты
    S = await Сейф().готовь(ПРОШЛЫЙ, rp_open=10000, np_open=0, safe_b_open=0)
    await S.расход(4000, day="2026-09-10")
    eq("31 августа лежало 10 000, в сентябре ушло 4 000: августом — не больше шести",
       (отказ(await S.расход(6001, day="2026-08-31"), "have", "day"), (await S.расход(6000, day="2026-08-31"))[0], await S.стопки()),
       ((409, "not_enough", 6000, СЕГ), 200, [0, 0, 0]))
    # остаток сентября вписан руками — августовская запись его не двигает
    S = await Сейф().готовь(ПРОШЛЫЙ, rp_open=10000, np_open=0, safe_b_open=0)
    await S.db.fin_month_set(МЕС, {"rp_open": 300})
    eq("остаток сентября вписан руками: августом можно всё, что лежало в августе, больше — нельзя",
       (отказ(await S.расход(10001, day="2026-08-31"), "have"), (await S.расход(10000, day="2026-08-31"))[0], await S.стопки()),
       ((409, "not_enough", 10000), 200, [0, 300, 0]))
    # до начала учёта счетов не было
    S = await Сейф().готовь(rp_open=500, np_open=0, safe_b_open=0)
    import fin_start
    await fin_start.set_day("2026-09-22", "Т")
    eq("расход днём до начала учёта ложится только в факт бюджета и пишется; перевод тем днём — нет",
       ((await S.расход(9000, day="2026-09-10"))[0], отказ(await S.перевод(100, day="2026-09-10")), await S.стопки()), (200, (409, "before_start"), [0, 500, 0]))
    eq("с первого дня учёта — сколько есть", (отказ(await S.расход(501, day="2026-09-22"), "have"), (await S.расход(500, day="2026-09-22"))[0]), ((409, "not_enough", 500), 200))
    await fin_start.set_day(None, "Т")
    # счёт, который в минусе и так (вписан с минусом), другим не мешает
    S = await Сейф().готовь(rp_open=5000, np_open=-700, safe_b_open=1000)
    eq("ЧП в минусе с прошлых времён: из него — ничего (остаток — ноль), из РП и на оплату — как обычно",
       (отказ(await S.зови("handle_entry_add", day=СЕГ, book="np", amount=1, who="владелец"), "from", "have"),
        (await S.перевод(2000))[0], (await S.оплата(4000, "rp"))[0], (await S.перевод(1000, "rp", "np"))[0], await S.стопки()),
       ((409, "not_enough", "np", 0), 200, 200, 200, [0, 1000, 300]))
    # оплата прошедшим днём забирает с Барракуды то, чем уже оплачен следующий
    S = await Сейф().готовь(rp_open=0, np_open=500, safe_b_open=3000)
    eq("24-го Барракуде заплачено 3 000 её деньгами", ((await S.оплата(3000))[0], await S.стопки()), (200, [0, 0, 500]))
    eq("20-м числом 1 000 с Барракуды: тогда 24-му не хватит 500 — отказ с днём", отказ(await S.оплата(1000, "np", day="2026-09-20"), "from", "from_t", "day"),
       (409, "later_pay", "np", "ЧП", СЕГ))
    eq("500 — можно: недостающее 24-го взялось из ЧП", ((await S.оплата(500, "np", day="2026-09-20"))[0], await S.стопки()), (200, [0, 0, 0]))
    # отменить можно только то, что ещё лежит
    S = await Сейф().готовь(rp_open=2000, np_open=0, safe_b_open=0)
    _, r = await S.перевод(2000, "rp", "np")
    await S.зови("handle_entry_add", day=СЕГ, book="np", amount=1500, who="владелец")
    было = await S.всё()
    eq("перевод в ЧП, из которого забрали 1 500, не отменить: счёт и остаток", (отказ(await S.убрать(r["id"]), "from", "have"), await S.всё() == было), ((409, "spent", "np", 500), True))
    забрали = next(e["_id"] for e in await S.db.fin_entries_where({"book": "np"}))
    eq("вернули забранное — отменяется", ((await S.убрать(забрали))[0], (await S.убрать(r["id"]))[0], await S.стопки()), (200, 200, [0, 2000, 0]))
    _, r = await S.зови("handle_entry_add", day=СЕГ, book="in", amount=300, comment="Пополнение")
    await S.расход(2200)
    eq("доп. РП+, который уже потрачен, не отменить", отказ(await S.убрать(r["id"]), "from", "have"), (409, "spent", "rp", 100))
    S = await Сейф().готовь(ПРОШЛЫЙ, rp_open=1000, np_open=0, safe_b_open=0)
    _, r = await S.перевод(1000, "rp", "np", day="2026-08-31")
    await S.зови("handle_entry_add", day="2026-09-10", book="np", amount=1000, who="владелец")
    eq("перевод 31 августа, деньги которого ушли в сентябре, не отменить", отказ(await S.убрать(r["id"]), "from", "have"), (409, "spent", "np", 0))


async def разом():
    раздел("── Д. Два запроса разом — деньги одни ─────────────────────────────────")
    S = await Сейф().готовь(rp_open=20000, np_open=0, safe_b_open=0)
    сборка = S.fr.build

    async def медленная(*a, **k):                       # как у настоящей базы: пока книга собирается, идут другие запросы
        await asyncio.sleep(0.01)
        r = await сборка(*a, **k)
        await asyncio.sleep(0.01)
        return r
    S.fr.build = медленная
    try:
        r = await asyncio.gather(S.перевод(15000), S.расход(15000), S.зови("handle_pay_out", name="Проверка", amount=15000, day=СЕГ), S.перевод(15000, "rp", "np"))
    finally:
        S.fr.build = сборка
    eq("четыре раза по 15 000 из 20 000 одновременно — прошёл один", (sorted(c for c, _ in r), (await S.стопки())[1]), ([200, 409, 409, 409], 5000))


async def сервер():
    await владелец(); await двери(); await распределение(); await дни(); await разом()


# ── Страница ────────────────────────────────────────────────────────────────
ПРЕЛЮДИЯ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const RealDate = Date, NOW = new RealDate(F.today + 'T18:00:00+04:00').getTime();
Date = class extends RealDate { constructor(...a){ if(a.length) super(...a); else super(NOW); } static now(){ return NOW; } };
const N = s => String(s == null ? '' : s).replace(/[\u00a0\u202f]/g, ' ').replace(/\s+/g, ' ').trim();
const tick = () => new Promise(r => setImmediate(r));
// маленький DOM: разметка окна разбирается так, как её написала страница
const camel = k => k.replace(/-(\w)/g, (_, c) => c.toUpperCase());
class El {
  constructor(tag){ this.tagName = tag.toUpperCase(); this.attrs = {}; this.children = []; this.parent = null; this.value = ''; this.disabled = false; this.hidden = false; this.placeholder = ''; this.style = {}; this.dataset = {}; this.lis = {}; }
  get id(){ return this.attrs.id || ''; } set id(v){ this.attrs.id = v; }
  get className(){ return this.attrs.class || ''; } set className(v){ this.attrs.class = v; }
  get classList(){ const e = this, all = () => e.className.split(/\s+/).filter(Boolean), put = a => { e.className = a.join(' '); };
    return {contains: c => all().includes(c), add: (...c) => put([...new Set([...all(), ...c])]), remove: (...c) => put(all().filter(x => !c.includes(x))),
            toggle: (c, on) => { const w = on === undefined ? !all().includes(c) : !!on; put(w ? [...new Set([...all(), c])] : all().filter(x => x !== c)); return w; }}; }
  setAttribute(k, v){ this.attrs[k] = String(v); if(k.startsWith('data-')) this.dataset[camel(k.slice(5))] = String(v); if(k === 'value') this.value = String(v); if(k === 'disabled') this.disabled = true; if(k === 'hidden') this.hidden = true; }
  getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; } removeAttribute(k){ delete this.attrs[k]; }
  get textContent(){ return this.children.map(c => typeof c === 'string' ? c : c.textContent).join(''); } set textContent(v){ this.children = [String(v)]; }
  get innerHTML(){ return this._h || ''; } set innerHTML(v){ this._h = String(v); this.children = []; parse(this._h, this); }
  append(...a){ a.forEach(x => { x.parent = this; this.children.push(x); }); }
  remove(){ if(this.parent){ this.parent.children = this.parent.children.filter(x => x !== this); this.parent = null; } }
  addEventListener(t, f){ (this.lis[t] = this.lis[t] || []).push(f); }
  all(){ return this.children.flatMap(c => typeof c === 'string' ? [] : [c, ...c.all()]); }
  is(one){ const m = one.match(/^([\w*]+)?((?:#[\w-]+|\.[\w-]+|\[[^\]]+\])*)$/); if(!m) throw new Error('селектор ' + one);
    if(m[1] && m[1] !== '*' && m[1].toUpperCase() !== this.tagName) return false;
    return (m[2].match(/#[\w-]+|\.[\w-]+|\[[^\]]+\]/g) || []).every(p => p[0] === '#' ? this.id === p.slice(1) : p[0] === '.' ? this.classList.contains(p.slice(1))
      : (([k, v]) => k in this.attrs && (v === undefined || this.attrs[k] === v.replace(/^"|"$/g, '')))(p.slice(1, -1).split('='))); }
  querySelectorAll(sel){ return sel.split(',').flatMap(q => { const ps = q.replace(/>/g, ' ').trim().split(/\s+/); return this.all().filter(e => { if(!e.is(ps[ps.length - 1])) return false;
      let i = ps.length - 2, up = e.parent; while(i >= 0 && up){ if(up.is(ps[i])) i--; up = up.parent; } return i < 0; }); }); }
  querySelector(sel){ return this.querySelectorAll(sel)[0] || null; }
  focus(){} blur(){}
  contains(e){ for(let x = e; x; x = x.parent) if(x === this) return true; return false; }
  click(){ if(!this.disabled && this.onclick) return this.onclick({}); (this.lis.click || []).forEach(f => f({})); }
}
function parse(html, root){
  let cur = root; const re = /<!--[\s\S]*?-->|<(\/?)([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g; let m;
  while((m = re.exec(html))){
    if(m[5] !== undefined){ cur.children.push(m[5].replace(/&nbsp;/g, '\u00a0')); continue; }
    if(!m[2]) continue;
    if(m[1]){ let up = cur; while(up && up !== root && up.tagName !== m[2].toUpperCase()) up = up.parent; if(up && up !== root) cur = up.parent; continue; }
    const e = new El(m[2]); (m[3].match(/[\w:-]+(?:="[^"]*")?/g) || []).forEach(a => { const i = a.indexOf('='); i < 0 ? e.setAttribute(a, '') : e.setAttribute(a.slice(0, i), a.slice(i + 2, -1)); });
    e.parent = cur; cur.children.push(e);
    if(!m[4] && !/^(input|br|img|hr)$/i.test(m[2])) cur = e;
  }
}
const body = new El('body');
const document = {body, createElement: t => new El(t), activeElement: null, getElementById: id => body.querySelector('#' + id), querySelector: q => body.querySelector(q), querySelectorAll: q => body.querySelectorAll(q)};
const SENT = [], TOAST = [], REPLY = [], LOADS = [], DROPS = [], HAPT = [];
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(x){ HAPT.push(x); }, selectionChanged(){}}}};
const ownerApi = {ownerFetch: async (p, o) => { SENT.push([p.split('/').slice(-2).join('/'), (o || {}).body || null]); await tick(); const r = REPLY.shift() || {ok: true}; if(r.error){ const e = new Error(r.error); e.payload = r; throw e; } return r; }};
const _toast = t => { TOAST.push(N(t)); }, _meName = () => 'Т', luc = n => '<svg data-i="' + n + '"></svg>', escS = s => String(s);
let ACC_VIEW = 'finday', CKL = null, CKL_CNT = null;
const cklRefresh = () => {}, fbDayReload = () => {}, fbRepaint = () => {}, fbPaint = () => {}, fbAskDay = async () => true, fbMonthNow = () => F.today.slice(0, 7), accDay = () => F.today;
const FB = {month: F.today.slice(0, 7), months: {}, mv: null};
const fbBook = m => FB.months[m] || null, fbApply = b => { FB.months[b.month] = b; }, fbLoad = async (m, f) => { LOADS.push([m, !!f]); };
const CRD = {busy: false}, crBookDrop = () => { DROPS.push(1); }, fbHubRepaint = () => {};
const cdyDonut = () => {}, cdyDials = () => {}, cdyDialsFlush = () => {};
const FB_ICO = {np: '<svg></svg>', rp: '<svg></svg>'};
const fdKeep = () => false, rpoMonth = () => '', REPAINT = [], rpoPaint = h => { REPAINT.push(1); document.getElementById('fbPayBody').innerHTML = h; }, fbMoveDock = () => '';
"""

ХОД = r"""
(async () => {
  const out = {}, err = p => N(fbCrErr({payload: p}));
  // слова отказа
  out.words = [err({error: 'not_enough', from: 'rp', from_t: 'РП', have: 20000, day: F.today}), err({error: 'not_enough', from: 'rp', from_t: 'РП', have: 1000, day: '2026-09-05'}),
               err({error: 'spent', from: 'np', from_t: 'ЧП', have: 500, day: F.today}), err({error: 'over_split', base: 10000})];
  // сколько можно взять — против сервера, по всем дням и счетам
  out.low = F.lows.map(x => ['b', 'rp', 'np'].map(k => Object.keys(x.want[k]).map(day => { const l = fbLow(x.book, k, day); return [day, l.have, l.day]; })));
  out.empty = fbLow({days: [], safe: {rp: 77}}, 'rp', F.today);
  // перевод: 20 000 на счету
  const input = (id, v, data) => { let e = document.getElementById(id); if(!e){ e = new El('input'); e.id = id; body.append(e); } e.value = String(v); Object.entries(data || {}).forEach(([k, x]) => e.setAttribute('data-' + k, x)); return e; };
  const lack = (book, v, mv) => { FB.months = {[book.month]: book}; FB.month = book.month; FB.mv = {from: 'rp', to: 'b', ...mv}; input('fbAmt-mv', v); const r = N(fbMoveLack()); FB.mv = null; return r; };
  out.lack = [lack(F.own, 25000), lack(F.own, 20000), lack(F.own, 20001), lack(F.past, 1001, {day: '2026-09-05'}), lack(F.past, 1000, {day: '2026-09-05'})];
  // форма перевода открыта, курсор в сумме, а с сервера пришла книга, где в РП уже 5 000
  out.typing = (() => {
    body.children = []; const box = new El('div'), dock = new El('div'); box.id = 'fbPayBody'; body.append(box, dock); dock.innerHTML = '<button id="fbMvGo"></button>';
    FB.months = {[F.own.month]: F.own}; FB.month = F.own.month; FB.mv = {from: 'rp', to: 'np', amt: '', cmt: '', seen: true}; box.innerHTML = fbMoveHtml(F.own);
    const a = document.getElementById('fbAmt-mv');
    const look = () => [document.getElementById('fbMvGo').disabled, N(document.querySelector('#fbPayBody .rp-transfer-amount > span').textContent), a === document.getElementById('fbAmt-mv'), a.value];
    a.value = '18000'; document.activeElement = a; fbMoveStep(); const was = look();
    const now = JSON.parse(JSON.stringify(F.own)); now.safe.rp = 5000; now.days.forEach(d => { if(d.day >= F.today) d.stack_rp = 5000; });
    FB.months = {[now.month]: now}; REPAINT.length = 0; fbMovePaint(); const after = look();
    const bal = box.querySelectorAll('.rp-account [data-f]').map(e => [e.dataset.f, e.dataset.fc, N(e.textContent)]);
    FB.mv = null; document.activeElement = null; body.children = [];
    return [was, after, REPAINT.length, bal];
  })();
  // оплата Барракуде: 5 000 у неё, 7 000 в РП, 3 000 в ЧП
  const pop = () => document.querySelector('.fb-bsrc');
  const look = () => { const p = pop(); if(!p) return null; const rows = p.querySelectorAll('.crw-ask-r');
    return {main: rows.filter(r => r.classList.contains('main')).map(r => r.dataset.src), off: rows.filter(r => r.classList.contains('off')).map(r => r.dataset.src),
            sub: ['np', 'rp', 'mix'].map(k => N(p.querySelector('[data-sub="' + k + '"]').textContent)), note: N(p.querySelector('#fbBsrcNote').textContent), locked: p.querySelector('#askOk').disabled,
            mix: [N(p.querySelector('#fbMixNp').value), N(p.querySelector('#fbMixRp').value)]}; };
  const until = async f => { for(let i = 0; i < 50 && !f(); i++) await tick(); };
  const pay = async (amount, replies, steps, book) => {
    body.children = []; [SENT, TOAST, REPLY].forEach(a => { a.length = 0; }); REPLY.push(...replies);
    FB.months = {[F.pay.month]: book || F.pay}; const res = fbPayB(F.today, amount); let end; res.then(v => { end = v; }); const seen = [];
    for(const s of steps){ await until(() => pop()); const p = pop(); if(!p){ seen.push(null); break; }
      if(s.type){ const f = p.querySelector(s.type[0]); f.value = s.type[1]; f.oninput(); }
      const was = look(); if(s.rows) p.querySelectorAll('.crw-ask-r').forEach(r => r.click()); seen.push(s.rows ? [was, look()] : was);
      const b = p.querySelector(s.press); if(b) b.click(); if(b && b.disabled) p.querySelector('#askNo').click(); await tick(); }
    await until(() => end !== undefined);
    return {end, seen, sent: SENT.map(x => x[1]), toast: TOAST.slice(), left: !!pop()};
  };
  out.pay = {
    np: await pay(8000, [], [{press: '#askOk'}]), mix: await pay(13000, [], [{press: '#askOk'}]),
    edit: await pay(13000, [], [{type: ['#fbMixNp', '500'], press: '#askOk'}]), edit2: await pay(13000, [], [{type: ['#fbMixNp', '1 000'], press: '#askOk'}]),
    none: await pay(15001, [], [{rows: true, press: '#askOk'}]),
    again: await pay(8000, [{error: 'not_enough', pay: 8000, short: 3000, b: 5000, np: 100, rp: 200, from_np: 3000, from_rp: 0}], [{press: '#askOk'}, {press: '#askOk'}]),
    again2: await pay(8000, [{error: 'not_enough', pay: 8000, short: 3000, b: 5000, np: 100, rp: 7000, from_np: 3000, from_rp: 0}], [{press: '#askOk'}, {press: '#askOk'}]),
    later: await pay(4000, [{error: 'later_pay', from: 'np', from_t: 'ЧП', day: F.today}], []),
  };
  // «Чем платили?»: наличных меньше суммы
  const pick = async (amount, book, day) => { body.children = []; const b = book || F.pay; FB.months = {[b.month]: b}; const r = fbPayPick({month: b.month, amount, day: day || F.today}); r.catch(() => {}); await tick();
    const p = document.querySelector('.crw-pick') || document.querySelector('.pin-pop'), row = p && p.querySelector('[data-pay="cash"]'); const low = row ? /fb-pp-low/.test(row.all().map(e => e.className).join(' ')) : null; closePinPop(); return low; };
  out.pick = [await pick(7000), await pick(7001)];
  out.pick0 = [await pick(9000, F.lows[1].book, '2026-09-10'), await pick(501, F.lows[1].book, '2026-09-22')];
  // «Касса дня»: выручка 10 000
  const D = F.split.days.find(d => d.day === F.today);
  const cash = (a, r) => { body.children = []; const box = new El('div'); box.innerHTML = '<div id="cdLegend"><b id="cdLegendProfit"></b></div><button id="cdConfirm"></button>'; body.append(box);
    input('cdBarra', a, {was: String(D.aside)}); input('cdRp', r, {was: String(D.collected)}); cdyAlloc(D);
    return [document.getElementById('cdConfirm').disabled, document.getElementById('cdLegendProfit').classList.contains('cd-negative')]; };
  out.cash = [cash(6000, 4000), cash(6000, 4001), cash(10001, 0), cash(D.aside, D.collected)];
  // выручка на сервере уже меньше: слова и свежая книга
  const over = async f => { body.children = []; [SENT, TOAST, REPLY, LOADS, DROPS].forEach(a => { a.length = 0; }); FB.months = {[F.split.month]: F.split}; CRD.busy = false; REPLY.push({error: 'over_split', base: 100}); await f(); await tick(); return [TOAST.slice(), LOADS.slice(), DROPS.length]; };
  out.over = [await over(() => fbDayOk(F.today)), await over(() => crDistOk(F.today, 6000, 4000))];
  console.log(JSON.stringify(out));
})().catch(e => { console.error(e && e.stack || e); process.exit(1); });
"""


def куски(src):
    fn, line, const = DF._fn, DF._line, DF._const
    return {
        "MONTHS_GEN": const(src, "const MONTHS_GEN = ["), "SHIFT_START_HOUR": line(src, "const SHIFT_START_HOUR = "),
        "FB_MV_T": line(src, "const FB_MV_T = "), "FB_ICO_MIX": line(src, "const FB_ICO_MIX = "), "FB_MV_I": line(src, "const FB_MV_I = "),
        **{имя: line(src, голова) for имя, голова in (
            ("fbAmt", "function fbAmt(id){"), ("fbFmtN", "function fbFmtN(v, dec){"), ("walAed", "function walAed(v){"), ("fbCr", "function fbCr(month){"),
            ("fbDayOf", "function fbDayOf(book, day){"), ("fbLineDay", "function fbLineDay(b){"), ("crDistBook", "function crDistBook(day){"))},
        **{имя: fn(src, голова) for имя, голова in (
            ("_bizToday", "function _bizToday(){"), ("_dayIsoFor", "function _dayIsoFor(off){"), ("fbFmt", "function fbFmt(n){"), ("fbDayT", "function fbDayT(day){"),
            ("closePinPop", "function closePinPop(){"), ("fbLow", "function fbLow(b, k, day){"), ("fbNoCash", "function fbNoCash(p){"), ("fbCrErr", "function fbCrErr(e){"),
            ("fbCrHave", "function fbCrHave(c, day, pocket){"), ("fbMoveLack", "function fbMoveLack(){"),
            ("fbCls", "function fbCls(v, mode){"), ("rpoStat", "function rpoStat(label, key, v, o){"), ("fbMoveHtml", "function fbMoveHtml(b){"), ("fbMovePaint", "function fbMovePaint(force){"),
            ("fbMoveKeep", "function fbMoveKeep(){"), ("fbMoveStepOf", "function fbMoveStepOf(){"), ("fbMoveStep", "function fbMoveStep(){"), ("fbLackPaint", "function fbLackPaint(cap, inp, lack, name){"),
            ("fbBParts", "function fbBParts(d, b){"),
            ("fbBShort", "function fbBShort(day, amount){"), ("fbAskBSrc", "function fbAskBSrc(info){"), ("fbPayB", "async function fbPayB(day, amount, asked, preset){"),
            ("fbPayPick", "function fbPayPick(x){"), ("cdyFmt", "function cdyFmt(v){"), ("cdyTyped", "function cdyTyped(el){"), ("cdyPreview", "function cdyPreview(d){"),
            ("cdyAlloc", "function cdyAlloc(d){"), ("fbDayOk", "async function fbDayOk(day, quiet){"), ("crDistOk", "async function crDistOk(day, aside, collected, quiet){"))},
    }


async def книги():
    """Книги для страницы — настоящие, с сервера: владельца, прошедшего дня, с началом учёта, для оплаты и для раскладки."""
    F = {"today": СЕГ, "lows": []}
    чистая = lambda b: json.loads(json.dumps({k: v for k, v in b.items() if k != "_rows"}, default=str))      # noqa: E731
    S = await Сейф().готовь(rp_open=20000, np_open=0, safe_b_open=0); F["own"] = чистая(await S.fr.build(МЕС))
    S = await Сейф().готовь(rp_open=1000, np_open=400, safe_b_open=3000)
    await S.зови("handle_entry_add", day="2026-09-20", book="in", amount=19000, comment="Пополнение")
    await S.перевод(5000, "rp", "np", day="2026-09-21"); await S.расход(2500, day="2026-09-22"); await S.оплата(3300, "np", day="2026-09-15")
    b = await S.fr.build(МЕС); F["past"] = чистая(b)
    ждём = lambda fr, b: {k: {d["day"]: list(fr._stack_low([b], d["day"], k)) for d in b["days"] if not d.get("before")} for k in ("b", "rp", "np")}   # noqa: E731
    F["lows"].append({"book": F["past"], "want": ждём(S.fr, b)})
    S = await Сейф().готовь(rp_open=500, np_open=900, safe_b_open=0)
    import fin_start
    await fin_start.set_day("2026-09-22", "Т")
    b = await S.fr.build(МЕС); F["lows"].append({"book": чистая(b), "want": ждём(S.fr, b)})
    await fin_start.set_day(None, "Т")
    S = await Сейф().готовь(safe_b_open=5000, rp_open=7000, np_open=3000); F["pay"] = чистая(await S.fr.build(МЕС))
    S = await Сейф().готовь(safe_b_open=0, rp_open=0, np_open=0); await S.заказ(СЕГ, 10000); F["split"] = чистая(await S.fr.build(МЕС))
    return F


def узел(F, src):
    части = куски(src)
    if not all(части.values()):
        return {}, "нет кусков: " + ", ".join(k for k, v in части.items() if not v)
    with tempfile.TemporaryDirectory() as tmp:
        js, data = os.path.join(tmp, "p.js"), os.path.join(tmp, "d.json")
        open(js, "w", encoding="utf-8").write(ПРЕЛЮДИЯ + "\n".join(части.values()) + ХОД)
        json.dump(F, open(data, "w", encoding="utf-8"), ensure_ascii=False)
        try:
            p = subprocess.run(["node", js, data], capture_output=True, text=True, timeout=40, env={**os.environ, "TZ": "Asia/Dubai"})
        except subprocess.TimeoutExpired:
            return {}, "срок"
    try:
        return json.loads(p.stdout.strip().splitlines()[-1]), ""
    except Exception:                                    # noqa: BLE001
        return {}, (p.stderr or p.stdout)[-900:]


def страница(F, r, сбой, src):
    раздел("── Е. Страница: «На счёте не хватает средств» ─────────────────────────")
    eq("код страницы исполнился", сбой, "")
    if сбой: return
    eq("отказ словами: счёт и остаток; прошедший день; отмена; больше выручки", r["words"],
       ["На счёте РП не хватает средств: есть 20 000 AED", "На счёте РП не хватает средств: 5 сентября было 1 000 AED",
        "Отменить нельзя: на счёте ЧП осталось 500 AED", "Распределено больше выручки"])
    eq("сколько можно взять днём — то же число и тот же день, что у сервера, по всем дням и счетам",
       r["low"], [[[[d, *v] for d, v in x["want"][k].items()] for k in ("b", "rp", "np")] for x in F["lows"]])
    eq("дней ещё нет — остаток сейфа", r["empty"], {"have": 77, "day": ""})
    eq("перевод из РП при 20 000: 25 000 — нет, 20 000 — да, 20 001 — нет; 5-м числом при тогдашней тысяче — день и сумма", r["lack"],
       ["На счёте не хватает средств", "", "На счёте не хватает средств", "5 сентября на счёте было 1 000 AED", ""])
    eq("форма открыта, курсор в сумме, в РП стало 5 000: поле и набранное на месте, без перерисовки, подпись и кнопка — по новому остатку", r["typing"][:3],
       [[False, "Сумма перевода", True, "18000"], [True, "На счёте не хватает средств", True, "18000"], 0])
    eq("остатки у «Откуда» и «Куда» обновляются вместе с книгой, как все числа страницы", r["typing"][3], [["safe.rp", "neg", "20 000 AED"], ["safe.np", "neg", "0 AED"]])
    p = r["pay"]
    eq("оплата 8 000: недостающее 3 000 — из ЧП, записать можно; отправлено без «всё равно»", (p["np"]["seen"][0]["main"], p["np"]["seen"][0]["locked"], p["np"]["sent"], p["np"]["end"]),
       (["np"], False, [{"day": СЕГ, "pay": 8000, "src": "np", "rp": 0, "as": "Т"}], True))
    eq("13 000: поодиночке не хватает — понемногу, 3 000 и 5 000", (p["mix"]["seen"][0]["main"], p["mix"]["seen"][0]["off"], p["mix"]["seen"][0]["mix"], [(x["src"], x["rp"]) for x in p["mix"]["sent"]]),
       (["mix"], ["np", "rp"], ["3 000", "5 000"], [("mix", 5000)]))
    eq("из ЧП вписали 500 — в РП больше 7 000 не становится, вместе 8 000 не выходит, записать нельзя; 1 000 и 7 000 — можно",
       (p["edit"]["seen"][0]["mix"], p["edit"]["seen"][0]["note"], p["edit"]["seen"][0]["locked"], p["edit"]["sent"], p["edit2"]["seen"][0]["mix"], [(x["src"], x["rp"]) for x in p["edit2"]["sent"]]),
       (["500", "7 000"], "Вместе должно быть 8 000 AED", True, [], ["1 000", "7 000"], [("mix", 7000)]))
    пусто = {"main": [], "off": ["np", "rp", "mix"], "sub": ["в ЧП 3 000", "в РП 7 000", "вместе 10 000"], "note": "На счетах не хватает средств", "locked": True, "mix": ["0", "0"]}
    eq("15 001 — взять неоткуда: ничего не выбрано, строки не нажимаются, кнопка заперта, остатки на месте; ничего не отправлено",
       (p["none"]["seen"], p["none"]["sent"], p["none"]["end"]), ([[пусто, пусто]], [], False))
    eq("сервер отказал, взять стало неоткуда — окно снова, с его остатками, и заперто",
       (len(p["again"]["sent"]), p["again"]["seen"][1:] and (p["again"]["seen"][1] or {}).get("sub"), (p["again"]["seen"][-1] or {}).get("locked"), p["again"]["end"], p["again"]["left"]),
       (1, ["в ЧП 100", "в РП 200", "вместе 300"], True, False, False))
    eq("сервер отказал, но вместе хватает — окно снова: 100 из ЧП и 2 900 из РП", ([(x["src"], x["rp"]) for x in p["again2"]["sent"]], p["again2"]["end"]), ([("np", 0), ("mix", 2900)], True))
    eq("на оплату хватает, но тогда не хватит следующему дню — словами", (p["later"]["toast"], p["later"]["end"]), (["На счёте ЧП не хватает средств на оплату за 24 сентября"], False))
    eq("«Чем платили?»: наличных 7 000 — на 7 000 хватает, на 7 001 — число красным", r["pick"], [False, True])
    eq("днём до начала учёта счёт не предел (сервер такой расход примет), с первого дня — предел", r["pick0"], [False, True])
    eq("«Подтвердить распределение» при выручке 10 000: 6 000 и 4 000 — можно; 6 000 и 4 001, 10 001 и 0 — заперта, ЧП красным; предложенное как есть — заперта",
       r["cash"], [[False, False], [True, True], [True, True], [True, False]])
    eq("выручка дня уже меньше: словами и свежая книга — и в «Кассе дня», и со строки «Распределения»", r["over"],
       [[["Распределено больше выручки"], [[МЕС, True]], 0], [["Распределено больше выручки"], [], 1]])
    всё_равно = [i for i, t in enumerate(src.split("\n")) if "'Записать всё равно'" in t or "'Перевести всё равно'" in t]
    крипта = куски_крипты(src)
    eq("«Записать всё равно» в финансах — одно, в вопросе про крипту", (len(всё_равно), "'Записать всё равно'" in (крипта or "")), (1, True))


def куски_крипты(src):
    return DF._fn(src, "async function fbCrSend(path, body, method){")


# ── Ж. Порчи ────────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    """Функция модуля с испорченной строкой; возвращает прежнюю."""
    было = getattr(mod, имя)
    src = inspect.getsource(было)
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)
    return было


ПОРЧИ = (
    ("наличные не проверяются вовсе", "_cash_check", "    books = await _books_from(day)\n", "    return None\n"),
    ("перевод не проверяется", "handle_entry_add", "счёт = mv_from if book == \"mv\" else", "счёт = \"\" if book == \"mv\" else"),
    ("«Выдать» не проверяется", "handle_entry_add", "else book if book == \"np\" or (", "else book if False or ("),
    ("расход из РП не проверяется", "handle_entry_add", "(book == \"rp\" and RP_OUT_STRICT)", "(book == \"rp\" and False)"),
    ("«всё равно» прежней страницы снова пропускает", "handle_entry_add", "if отказ := await _cash_check(day, счёт, amount - dep_use):",
     "if not body.get(\"force\") and (отказ := await _cash_check(day, счёт, amount - dep_use)):"),
    ("проверка и запись не под замком", "handle_entry_add", "    async with _CR_LOCK:\n", "    if True:\n"),
    ("аванс и долг не проверяются", "handle_pay_item_add", "elif RP_OUT_STRICT and (отказ :=", "elif False and (отказ :="),
    ("зарплата не проверяется", "handle_pay_out", "elif not hands and RP_OUT_STRICT and (отказ :=", "elif False and (отказ :="),
    ("«Криптой → Наличными» не проверяется", "handle_entry_pay", "if way == \"cash\" and было == \"crypto\" and RP_OUT_STRICT:", "if False:"),
    ("остаток — только этого дня, дальше не смотрим", "_stack_low", "if x[\"day\"] >= day]", "if x[\"day\"] == day]"),
    ("остаток — только последний", "_stack_low", "r = min(дни, key=lambda x: (calc._n(x[\"stack_\" + k]), x[\"day\"] != today))", "r = дни[-1]"),
    ("вписанный руками остаток месяца связывает прошлый месяц", "_stack_low", "            break\n", "            pass\n"),
    ("день в отказе — не сегодня, хотя сегодня столько же", "_stack_low", "x[\"day\"] != today)", "False)"),
    ("следующие месяцы не смотрим", "_books_from", "last = [], day[:7], max(day, _biz_day())[:7]", "last = [], day[:7], day[:7]"),
    ("день до начала учёта проверяется как обычный", "_cash_check", "if amount <= 0.005 or await _before_start(day):", "if amount <= 0.005:"),
    ("оплата, поля дня и отмена не проверяются", "_after", "if v < -0.005 and v <", "if False and v <"),
    ("счёт, который в минусе и так, запирает остальные", "_after", " and v < calc._n(was[\"stack_\" + k]) - 0.005:", ":"),
    ("отмена и поля не видят следующего месяца", "_after", "    for b in books:\n", "    for b in books[:1]:\n"),
    ("распределить можно больше выручки", "handle_day_ok", "if отказ := _over_split(books, day, раскладка):", "if False:"),
    ("подтверждённый день полем — больше выручки", "handle_day_set", "if m.get(\"ok\") and field in DIST_FIELDS and (отказ := _over_split(books, day, правка)):", "if False:"),
    ("переподтверждение забирает потраченное", "handle_day_ok", "if m.get(\"ok\") and (bad := _after(books, day, раскладка)):", "if False:"),
    ("поле дня забирает потраченное", "handle_day_set", "if bad := _after(books, day, правка):", "if False:"),
    ("потраченный перевод отменяется", "handle_entry_del", "if _after(books, day, без_неё):", "if False:"),
    ("правка оплаты не считает взятое на неё же", "handle_pay_b", "+ calc._n(r[\"pay_b_extra\"])", "+ 0"),
    ("про следующий день не говорим — «не хватает» с остатками, которых хватает", "handle_pay_b", "if from_np > np_have + 0.005 or from_rp > rp_have + 0.005:", "if True:"),
)

ПОРЧИ_СТРАНИЦЫ = (
    ("отказ не говорит о прошедшем дне", "p.day && p.day < _dayIsoFor(0) ? fbDayT(p.day) + ' было' : 'есть'", "'есть'"),
    ("отказ без счёта", "На счёте ${FB_MV_T[p.from] || p.from_t || ''} не хватает", "На счёте не хватает"),
    ("сервер отказал в отмене — «не удалось» вместо остатка", "p.error === 'spent' ? `Отменить нельзя", "p.error === '' ? `Отменить нельзя"),
    ("«больше выручки» без слов", "p.error === 'over_split' ? 'Распределено больше выручки'", "p.error === '' ? 'Распределено больше выручки'"),
    ("сколько можно взять — без следующих дней", "    if(d.day < day) continue;\n    const v = +d['stack_' + k] || 0;", "    if(d.day !== day) continue;\n    const v = +d['stack_' + k] || 0;"),
    ("«Чем платили?» пугает и днём до начала учёта", " && !(fbDayOf(b, day) || {}).before && x.amount >", " && x.amount >"),
    ("перевод: предупреждение только с двойной суммы", "  if(v <= low.have + .005) return '';\n  return mv.day", "  if(v <= low.have * 2) return '';\n  return mv.day"),
    ("форма с курсором не сверяется со свежим остатком", "f.dataset.month === b.month){ fbMoveStep(); return; }", "f.dataset.month === b.month) return;"),
    ("остаток у «Откуда» стоит прежний", ' data-f="safe.${key(k)}" data-fc="neg"', ""),
    ("взять неоткуда, а выбран РП", "canNp ? 'np' : canMix ? 'mix' : canRp ? 'rp' : '';", "canNp ? 'np' : canMix ? 'mix' : 'rp';"),
    ("взять неоткуда, а записать можно", "$('#askOk').disabled = !!note;", "$('#askOk').disabled = !!note && any;"),
    ("строку, где не хватает, можно выбрать", "      if(!can[el.dataset.src]) return;\n", ""),
    ("понемногу — больше, чем лежит", "if(b > rpHave + 0.005){ b = r2(Math.max(0, rpHave)); a = r2(short - b); }", ""),
    ("отказ сервера в оплате — без второго вопроса", "if(p.error === 'not_enough' && info){", "if(false){"),
    ("окно после отказа — с прежними остатками", "np: p.np, rp: p.rp};", "np: info.np, rp: info.rp};"),
    ("про следующий день — «не удалось»", ": p.error === 'later_pay' ?", ": p.error === '' ?"),
    ("«Чем платили?» не видит нехватки наличных", "x.amount > fbLow(b, 'rp', day).have + 0.005;", "false;"),
    ("подтвердить можно и больше выручки", "    || P.np < -.005 || P.aside < 0 || P.collected < 0;", ";"),
    ("«Касса дня» не перечитывает выручку", "if(((e && e.payload) || {}).error === 'over_split') fbLoad(", "if(false) fbLoad("),
    ("строка «Распределения» не перечитывает выручку", "if(((e && e.payload) || {}).error === 'over_split'){ _toast(t); crBookDrop(); return; }", "if(((e && e.payload) || {}).error === 'over_split'){ _toast(t); return; }"),
)


async def _тихо(f):
    """Прогон без печати: (провалов пунктами, упал ли)."""
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


async def поломки(F, src):
    раздел("── Ж. Порчи сервера ───────────────────────────────────────────────────")
    import finance_routes as fr
    for имя, функция, a, b in ПОРЧИ:
        было = _подмена(fr, функция, a, b)
        try:
            поймано, упал = await _тихо(сервер)
        finally:
            setattr(fr, функция, было)
        eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    eq("после возврата правил сценарий снова чистый", await _тихо(сервер), (0, ""))
    раздел("── Ж2. Порчи страницы ─────────────────────────────────────────────────")

    def одна(x):
        имя, a, b = x
        return (имя, src.count(a), *(узел(F, src.replace(a, b)) if src.count(a) == 1 else ({}, "")))
    with ThreadPoolExecutor(4) as ex:
        все = list(ex.map(одна, ПОРЧИ_СТРАНИЦЫ))
    for (имя, раз, r, сбой), (_, a, b) in zip(все, ПОРЧИ_СТРАНИЦЫ):
        if раз != 1:
            eq(f"образец порчи встречается на странице один раз: {имя}", раз, 1); continue

        async def прогон(): страница(F, r, сбой, src.replace(a, b))
        поймано, упал = await _тихо(прогон)
        eq(f"пойман ({поймано}{', сценарий оборван: ' + (сбой or упал)[:120] if сбой or упал else ''}): {имя}", поймано > 0 and not сбой and not упал, True)


async def main():
    src = open(PAGE, encoding="utf-8").read()
    await сервер()
    F = await книги()
    r, сбой = узел(F, src)
    страница(F, r, сбой, src)
    if FAIL or "--без-порч" in sys.argv:
        print("── Ж. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " ──"))
    else:
        await поломки(F, src)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
