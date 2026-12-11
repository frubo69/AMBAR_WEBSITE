"""«РП−»: «Чека нет» и чек к уже внесённому расходу (владелец, 11 дек 2026:
«сделай так чтобы можно было указать что чека нет. просто как бы раздели кнопку
чек надвое справа меньше прм кнопку сделай в той же строке чека нет, и кстати
сделай возможность к любому расходу вернуться чтобы чек прикрепить»).

Смысл: с 9 дек чек у расхода «РП−» по желанию, и запись без снимка не говорила,
почему его нет — не приложили или его не бывает. Теперь в STAR строка чека на
форме статьи и у рента машин — из двух кнопок: слева «Добавить чек/документ»,
справа «Чека нет»; отметка уходит с записью. Расход, внесённый без чека, в
«Истории» получает кнопку «Добавить чек»: снимок сразу ложится к записи.

  • сервер, запись: no_receipt у расхода из РП без снимка ложится в запись и в
    строку книги; со снимком отметки нет; у прихода и выплаты из прибыли поле
    не читается; депозит, рент, аванс человеку — с отметкой;
  • сервер, чек позже (POST book/entry/photo): кадр ложится под fin:<id>, в
    записи photo, кто и когда приложил; «чека нет» снимается; денег не двигает
    и владельцам о правке не пишет; чек уже есть — 409 has_photo, прежний кадр
    цел (и когда второй телефон видел запись ещё без чека); нет записи — 404
    (и когда расход отменили, пока шёл снимок);
    пустой и битый снимок — 400; приход и выплата из прибыли — 400 bad_book;
    кадр не лёг — отметка возвращена как была; отмена расхода уносит кадр;
    без входа — 401;
  • STAR, форма статьи: пара кнопок в одной строке, «Чека нет» справа; нажатие
    ставит и снимает отметку; снимок снимает отметку, «Чека нет» убирает
    снимок; отметка переживает перерисовку и поход в «Историю» статьи; уходит
    с записью полем no_receipt только со своей статьи; в итоге записи —
    «Чек/документ · нет», «Отменить расход» возвращает форму с отметкой;
  • STAR, рент машин: та же пара у строки платежа, отметка по строке; «Оплатил»
    шлёт её; отказ сервера отметку не теряет;
  • STAR, «История»: у расхода без чека — «Добавить чек», с чеком —
    «Открыть фото чека», внесённый с «Чека нет» подписан «без чека»; нажатие
    открывает камеру, снимок уходит к записи, на время отправки кнопка
    «Добавляю…» и заперта; ответ — «Чек добавлен» и строка с чеком;
    отказы сервера — своими словами;
  • камера одна на форму, строку рента и «Историю»: снимок идёт тому, кто
    открывал её последним;
  • что шлёт страница — принимает настоящий сервер.

Следом, тем же днём: на вопрос «Отмечать «Чека нет» и у уже внесённых
расходов?» владелец ответил «Да, добавить». В строке «Истории» у расхода без
чека рядом с «Добавить чек» стоит та же кнопка «Чека нет»: нажали — отметка
стоит, ещё раз — снята.

  • сервер (POST book/entry/no-receipt {id, on}): отметка ставится и снимается
    у любого расхода «РП−» без чека; кто и когда поставил — в записи; повтор
    ничего не меняет; денег не двигает и владельцам не пишет; у расхода с
    чеком — 409 has_photo (и когда чек приложили, пока шёл запрос); нет записи
    — 404; on не «да/нет» — 400; приход и выплата из прибыли — 400 bad_book;
    чек, приложенный позже, снимает отметку вместе с её полями; без входа — 401;
  • STAR, «История»: кнопка в строке расхода без чека, нажатая — у отмеченного;
    у расхода с чеком её нет; строка отзывается сразу, не дожидаясь сервера;
    нажатия по нескольким строкам подряд не теряются и уходят по одному, в
    порядке нажатий; ответ на раннее нажатие не перерисовывает позднее
    по-старому; отказы сервера — своими словами; пока прикладывается чек,
    кнопка заперта; кнопки строки стоят во всю её ширину, под названием и суммой.

    python3 tools/test_rp_no_receipt.py
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                           # до импорта кода проекта: тест не ходит ни в базу, ни в телеграм
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402

FAIL = []
МИНИ = "data:image/jpeg;base64,AAAA"
КАДР2 = base64.b64encode(b"\xff\xd8" + b"p" * 3000).decode()


def eq(name, got, want):
    ok = got == want
    print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def строка(book, eid):
    for d in book["days"]:
        for e in d["expenses"]:
            if e["id"] == eid:
                return e
    return None


def деньги(book):
    """Всё, что в книге про деньги: по дням и итог сейфа."""
    return ([(d["day"], d["expenses_sum"], d["stack_rp"], d["stack_np"], d["stack_b"], d["stack_total"]) for d in book["days"]],
            book["safe"]["total"])


async def _готовь():
    db, fr = await FF._сервер_готовь()
    import owner_auth, backdate
    owner_auth.install_alerter(None)
    ПРАВКИ = []

    async def _правка(day, who, what, detail="", shown=""):
        ПРАВКИ.append((day, what))
    backdate.notify = _правка
    for lid, name, group in (("LG", "Гараж и ТО", ""), ("LO", fr.OTHER_NAME, ""), ("LC", "Тест-рент", "car")):
        await db.fin_budget_set({"_id": lid, "month": FF.МЕС, "name": name, "group": group, "plan": 6000, "due": "", "note": "",
                                 "kind": "pool", "ord": 1, "by": 1})
    return db, fr, ПРАВКИ


async def сервер():
    print("── сервер ─────────────────────────────────────────────────────")
    db, fr, ПРАВКИ = await _готовь()
    СЕГ, МЕС, зови = FF.СЕГОДНЯ, FF.МЕС, FF._зови                     # 2026-09-24, 2026-09
    тело = {"day": СЕГ, "book": "rp", "amount": 120, "line": "LG", "comment": "", "as": "Т"}
    внести = lambda **k: зови(fr.handle_entry_add, "POST", {**тело, **k})
    чек = lambda eid, кадр=None, **k: зови(fr.handle_entry_photo_set, "POST",
                                            {"id": eid, "photo": FF.КАДР if кадр is None else кадр, "thumb": МИНИ, "as": "Старший", **k})
    нетчека = lambda eid, on=True, **k: зови(fr.handle_entry_no_receipt, "POST", {"id": eid, "on": on, "as": "Старший", **k})
    отметка = lambda doc: sorted(k for k in (doc or {}) if k.startswith("no_receipt"))

    # ── «чека нет» при записи ──
    код, отв = await внести(no_receipt=True)
    нет = отв["id"]; doc = await db.fin_entry_get(нет)
    eq("расход с «Чека нет» принят: в записи отметка, снимка нет", (код, doc.get("no_receipt"), doc["photo"]), (200, True, False))
    eq("в строке книги — no_receipt, без photo", (строка(отв["book"], нет)["no_receipt"], строка(отв["book"], нет)["photo"]), (True, False))
    eq("кадра под fin:<id> нет", await db.expense_photo("fin:" + нет), b"")
    код, отв = await внести(amount=121)
    просто = отв["id"]
    eq("без отметки и без снимка — ни того ни другого",
       ("no_receipt" in await db.fin_entry_get(просто), строка(отв["book"], просто)["no_receipt"], строка(отв["book"], просто)["photo"]),
       (False, False, False))
    код, отв = await внести(amount=122, photo=FF.КАДР, thumb=МИНИ, no_receipt=True)
    счеком = отв["id"]; doc = await db.fin_entry_get(счеком)
    eq("снимок и отметка разом — снимок главнее: отметки нет",
       (код, doc["photo"], "no_receipt" in doc, строка(отв["book"], счеком)["no_receipt"]), (200, True, False, False))
    код, отв = await внести(amount=123, no_receipt=False)
    eq("no_receipt = false — как без поля", (код, "no_receipt" in await db.fin_entry_get(отв["id"])), (200, False))
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "in", "amount": 50, "comment": "доп", "no_receipt": True, "as": "Т"})
    приход = отв.get("id")
    eq("у прихода в РП поле не читается", (код, "no_receipt" in await db.fin_entry_get(приход)), (200, False))
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГ, "book": "np", "amount": 60, "who": "Тест", "comment": "", "no_receipt": True, "as": "Т"})
    изчп = отв.get("id")
    eq("у выплаты из прибыли — тоже", (код, "no_receipt" in await db.fin_entry_get(изчп)), (200, False))
    код, отв = await внести(amount=700, deposit=True, comment="залог", no_receipt=True)
    депозит = отв["id"]
    eq("депозит с «Чека нет» — с отметкой", (код, (await db.fin_entry_get(депозит)).get("no_receipt")), (200, True))
    код, отв = await внести(line="LC", amount=900, no_receipt=True)
    рент = отв["id"]
    eq("оплата рента с «Чека нет» — с отметкой", (код, (await db.fin_entry_get(рент)).get("no_receipt")), (200, True))
    код, отв = await внести(line="", kind="advance", who="Тест Тестов", amount=300, no_receipt=True)
    аванс = отв.get("id")
    eq("аванс человеку с «Чека нет» — с отметкой", (код, (await db.fin_entry_get(аванс)).get("no_receipt")), (200, True))

    # ── чек к уже внесённому расходу ──
    до = деньги(await fr.build(МЕС))
    записей = len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30"))
    ПРАВКИ.clear()
    код, отв = await чек(просто)
    doc = await db.fin_entry_get(просто)
    eq("чек к расходу без чека — принят", (код, отв.get("ok"), отв.get("id")), (200, True, просто))
    eq("в записи: photo, кто приложил и когда", (doc["photo"], doc.get("photo_by"), bool(doc.get("photo_at"))), (True, "Старший", True))
    eq("кадр лежит под fin:<id> — тот, что прислали", await db.expense_photo("fin:" + просто) == base64.b64decode(FF.КАДР), True)
    eq("в строке книги ответа — с чеком", (строка(отв["book"], просто)["photo"], строка(отв["book"], просто)["no_receipt"]), (True, False))
    eq("кто внёс расход — прежний", doc["by"], "Т")
    eq("денег не двигает: суммы дней, стопки и сейф прежние", деньги(отв["book"]) == до, True)
    eq("записей в книге столько же", len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30")), записей)
    eq("владельцам о правке не пишем", ПРАВКИ, [])
    код, отв = await чек(нет)
    doc = await db.fin_entry_get(нет)
    eq("чек к расходу с «Чека нет» — принят, отметка снята",
       (код, doc["photo"], "no_receipt" in doc, строка(отв["book"], нет)["no_receipt"], строка(отв["book"], нет)["photo"]),
       (200, True, False, False, True))

    # ── чек уже есть ──
    код, отв = await чек(нет, КАДР2)
    eq("второй раз — 409 has_photo", (код, отв.get("error")), (409, "has_photo"))
    eq("прежний кадр цел", await db.expense_photo("fin:" + нет) == base64.b64decode(FF.КАДР), True)
    код, отв = await чек(счеком, КАДР2)
    eq("у расхода, внесённого со снимком, — тот же отказ", (код, отв.get("error")), (409, "has_photo"))
    eq("и его кадр цел", await db.expense_photo("fin:" + счеком) == base64.b64decode(FF.КАДР), True)
    # второй телефон прочитал запись, пока чека не было: его останавливает сама отметка в базе
    код, отв = await внести(amount=124)
    гонка = отв["id"]
    старое = dict(await db.fin_entry_get(гонка))
    код, отв = await чек(гонка)
    настоящий = db.fin_entry_get

    async def _устарело(eid):
        return dict(старое) if eid == гонка else await настоящий(eid)
    db.fin_entry_get = _устарело
    try:
        код2, отв2 = await чек(гонка, КАДР2, **{"as": "Второй"})
    finally:
        db.fin_entry_get = настоящий
    doc = await db.fin_entry_get(гонка)
    eq("два телефона: первый принят, второй (видел запись без чека) — 409", (код, код2, отв2.get("error")), (200, 409, "has_photo"))
    eq("кадр и подпись — первого", (await db.expense_photo("fin:" + гонка) == base64.b64decode(FF.КАДР), doc.get("photo_by")), (True, "Старший"))
    eq("база: отметка ставится один раз", (await db.fin_entry_photo_on(гонка, "Т"), await db.fin_entry_photo_on("нет-такой", "Т"),
                                            await db.fin_entry_photo_on("", "Т")), (False, False, False))
    # расход отменили, пока шёл снимок: телефон видел запись, а её уже нет
    код, отв = await внести(amount=128)
    ушла = отв["id"]
    старое = dict(await db.fin_entry_get(ушла))
    await зови(fr.handle_entry_del, "DELETE", {"id": ушла, "as": "Т"})
    раз = []

    async def _была(eid):
        if eid == ушла and not раз:
            раз.append(1)
            return dict(старое)
        return await настоящий(eid)
    db.fin_entry_get = _была
    try:
        код, отв = await чек(ушла)
    finally:
        db.fin_entry_get = настоящий
    eq("расход отменили, пока шёл снимок, — 404 not_found, кадр не лёг, запись не воскресла",
       (код, отв.get("error"), await db.expense_photo("fin:" + ушла), await db.fin_entry_get(ушла)), (404, "not_found", b"", None))

    # ── отказы ──
    код, отв = await чек("нет-такой")
    eq("записи нет — 404 not_found", (код, отв.get("error")), (404, "not_found"))
    код, отв = await чек("")
    eq("пустой id — 404", (код, отв.get("error")), (404, "not_found"))
    код, отв = await внести(amount=125, no_receipt=True)
    цел = отв["id"]
    for что, кадр, ошибка in (("пустой снимок", "", "bad_photo"), ("не картинка", "не картинка", "bad_photo"),
                              ("слишком тяжёлый", "Q" * 2_000_001, "photo_big")):
        код, отв = await чек(цел, кадр)
        eq(f"{что} — 400 {ошибка}", (код, отв.get("error")), (400, ошибка))
    код, отв = await зови(fr.handle_entry_photo_set, "POST", {"id": цел, "as": "Т"})
    eq("без поля photo — 400 bad_photo", (код, отв.get("error")), (400, "bad_photo"))
    doc = await db.fin_entry_get(цел)
    eq("отказы запись не тронули: чека нет, отметка на месте, кадра нет",
       (doc["photo"], doc.get("no_receipt"), "photo_by" in doc, await db.expense_photo("fin:" + цел)), (False, True, False, b""))
    код, отв = await чек(приход)
    eq("приход в РП — 400 bad_book", (код, отв.get("error")), (400, "bad_book"))
    код, отв = await чек(изчп)
    eq("выплата из прибыли — 400 bad_book", (код, отв.get("error")), (400, "bad_book"))
    eq("и у них ничего не появилось", ((await db.fin_entry_get(приход)).get("photo"), await db.expense_photo("fin:" + приход)), (False, b""))

    # ── к любому расходу ──
    код, отв = await внести(line="", amount=126, comment="вне плана")
    внеплана = отв["id"]
    код, отв = await внести(day="2026-09-03", amount=127)
    давний = отв["id"]
    код, отв = await внести(line="", kind="salary", who="Тест Тестов", amount=129)
    зарплата = отв.get("id")
    # расход, каким его заводит загрузка отчёта кошелька (wallet_ledger): криптой, без автора-человека
    from datetime import datetime, timezone
    await db.fin_entry_add({"_id": "wal-rp-1", "day": СЕГ, "book": "rp", "amount": 55.0, "comment": "перевод", "who": "", "line": "LG",
                            "kind": "", "by": "отчёт", "at": datetime.now(timezone.utc), "photo": False, "pay": "crypto", "cr_free": 55.0,
                            "src": "wallet", "wal": "k1"})
    import fin_start
    await fin_start.set_day("2026-09-10", "Т")
    try:
        for что, eid in (("депозит", депозит), ("оплата рента", рент), ("аванс человеку", аванс), ("зарплата человеку", зарплата),
                         ("расход вне статей", внеплана), ("расход из отчёта кошелька", "wal-rp-1"), ("расход до начала учёта", давний)):
            # сперва «чека нет» у внесённой записи (у первых трёх отметка стоит с записи — повтор её не трогает), потом чек
            код, отв = await нетчека(eid)
            eq(f"«чека нет» принято: {что}", (код, отв.get("no_receipt"), (await db.fin_entry_get(eid)).get("no_receipt")), (200, True, True))
            код, отв = await чек(eid)
            doc = await db.fin_entry_get(eid)
            eq(f"чек принят: {что}", (код, doc["photo"], отметка(doc), (await db.expense_photo("fin:" + eid))[:2]),
               (200, True, [], b"\xff\xd8"))
        eq("книга месяца записи — в ответе", (отв["book"]["month"], строка(отв["book"], давний)["photo"]), (МЕС, True))
    finally:
        await fin_start.set_day(None, "Т")

    # ── кадр не лёг ──
    положить = db.expense_photo_set

    async def _сбой(*a, **k):
        raise RuntimeError("диск")
    db.expense_photo_set = _сбой
    try:
        код, отв = await чек(цел)
    finally:
        db.expense_photo_set = положить
    doc = await db.fin_entry_get(цел)
    eq("кадр не лёг — 500 photo_failed, запись как была (с отметкой «чека нет»)",
       (код, отв.get("error"), doc["photo"], doc.get("no_receipt"), "photo_by" in doc, "photo_at" in doc),
       (500, "photo_failed", False, True, False, False))
    код, отв = await чек(цел)
    eq("следующая попытка — принята", (код, (await db.fin_entry_get(цел))["photo"]), (200, True))

    # ── «чека нет» у уже внесённого расхода (POST book/entry/no-receipt) ──
    код, отв = await внести(amount=131, comment="без бумажки")
    позже = отв["id"]
    до = деньги(await fr.build(МЕС))
    записей = len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30"))
    ПРАВКИ.clear()
    код, отв = await нетчека(позже)
    doc = await db.fin_entry_get(позже)
    eq("«чека нет» у внесённого расхода — принято", (код, отв.get("ok"), отв.get("id"), отв.get("no_receipt")), (200, True, позже, True))
    eq("в записи: отметка, кто и когда поставил; чека нет",
       (doc.get("no_receipt"), doc.get("no_receipt_by"), bool(doc.get("no_receipt_at")), doc["photo"]), (True, "Старший", True, False))
    eq("в строке книги ответа — no_receipt, без photo", (строка(отв["book"], позже)["no_receipt"], строка(отв["book"], позже)["photo"]), (True, False))
    eq("кто внёс расход — прежний, кадра нет", (doc["by"], await db.expense_photo("fin:" + позже)), ("Т", b""))
    eq("отметка денег не двигает: суммы дней, стопки и сейф прежние", деньги(отв["book"]) == до, True)
    eq("записей в книге столько же", len(await db.fin_entries_get(МЕС + "-01", МЕС + "-30")), записей)
    eq("владельцам об отметке не пишем", ПРАВКИ, [])
    когда = doc["no_receipt_at"]
    код, отв = await нетчека(позже, **{"as": "Второй"})
    doc = await db.fin_entry_get(позже)
    eq("повтор с другого телефона — 200, отметка и её автор прежние",
       (код, отв.get("no_receipt"), doc.get("no_receipt_by"), doc.get("no_receipt_at") == когда), (200, True, "Старший", True))
    код, отв = await нетчека(позже, False)
    doc = await db.fin_entry_get(позже)
    eq("снять — 200: ни отметки, ни её полей; в строке книги её нет",
       (код, отв.get("no_receipt"), отметка(doc), строка(отв["book"], позже)["no_receipt"]), (200, False, [], False))
    код, отв = await нетчека(позже, False)
    eq("снять ещё раз — 200, запись как была", (код, отметка(await db.fin_entry_get(позже)), деньги(отв["book"]) == до), (200, [], True))
    код, отв = await внести(amount=132, no_receipt=True)
    призаписи = отв["id"]
    код, отв = await нетчека(призаписи, False)
    eq("отметку, сказанную при записи расхода, снять тоже можно", (код, отметка(await db.fin_entry_get(призаписи))), (200, []))
    # у расхода с чеком отметке не бывать
    код, отв = await нетчека(счеком)
    eq("у расхода с чеком — 409 has_photo, отметки нет", (код, отв.get("error"), отметка(await db.fin_entry_get(счеком))), (409, "has_photo", []))
    код, отв = await нетчека(счеком, False)
    eq("и снимать у него нечего — тот же отказ", (код, отв.get("error")), (409, "has_photo"))
    # чек приложили с другого телефона, пока шёл запрос: телефон видел запись без чека
    код, отв = await внести(amount=136)
    гонка2 = отв["id"]
    старое = dict(await db.fin_entry_get(гонка2))
    await чек(гонка2)
    раз = []

    async def _безчека(eid):
        if eid == гонка2 and not раз:
            раз.append(1)
            return dict(старое)
        return await настоящий(eid)
    db.fin_entry_get = _безчека
    try:
        код, отв = await нетчека(гонка2)
    finally:
        db.fin_entry_get = настоящий
    doc = await db.fin_entry_get(гонка2)
    eq("чек приложили, пока шёл запрос, — 409 has_photo: чек цел, отметки нет",
       (код, отв.get("error"), doc["photo"], отметка(doc), await db.expense_photo("fin:" + гонка2) == base64.b64decode(FF.КАДР)),
       (409, "has_photo", True, [], True))
    eq("база: отметка не ставится и не снимается у записи с чеком и у записи, которой нет",
       (await db.fin_entry_no_receipt(гонка2, True, "Т"), await db.fin_entry_no_receipt(гонка2, False, "Т"),
        await db.fin_entry_no_receipt("нет-такой", True, "Т"), await db.fin_entry_no_receipt("", True, "Т")), (False, False, False, False))
    # расход отменили, пока шёл запрос
    код, отв = await внести(amount=137)
    ушла2 = отв["id"]
    старое = dict(await db.fin_entry_get(ушла2))
    await зови(fr.handle_entry_del, "DELETE", {"id": ушла2, "as": "Т"})
    раз = []

    async def _была2(eid):
        if eid == ушла2 and not раз:
            раз.append(1)
            return dict(старое)
        return await настоящий(eid)
    db.fin_entry_get = _была2
    try:
        код, отв = await нетчека(ушла2)
    finally:
        db.fin_entry_get = настоящий
    eq("расход отменили, пока шёл запрос, — 404 not_found, запись не воскресла",
       (код, отв.get("error"), await db.fin_entry_get(ушла2)), (404, "not_found", None))
    # отказы
    for что, запрос, ждём in (("записи нет", {"id": "нет-такой", "on": True}, (404, "not_found")),
                              ("пустой id", {"id": "", "on": True}, (404, "not_found")),
                              ("без поля on", {"id": позже}, (400, "bad_request")),
                              ("on строкой", {"id": позже, "on": "1"}, (400, "bad_request")),
                              ("on числом", {"id": позже, "on": 1}, (400, "bad_request")),
                              ("on пустой", {"id": позже, "on": None}, (400, "bad_request")),
                              ("приход в РП", {"id": приход, "on": True}, (400, "bad_book")),
                              ("выплата из прибыли", {"id": изчп, "on": True}, (400, "bad_book"))):
        код, отв = await зови(fr.handle_entry_no_receipt, "POST", {**запрос, "as": "Т"})
        eq(f"отметка, {что} — {ждём[0]} {ждём[1]}", (код, отв.get("error")), ждём)
    eq("отказы ничего не тронули", (отметка(await db.fin_entry_get(позже)), отметка(await db.fin_entry_get(приход)), отметка(await db.fin_entry_get(изчп))),
       ([], [], []))
    # кадр не лёг — отметка, поставленная позже, возвращается вместе с тем, кто и когда её поставил
    await нетчека(позже)
    была = await db.fin_entry_get(позже)
    db.expense_photo_set = _сбой
    try:
        код, отв = await чек(позже)
    finally:
        db.expense_photo_set = положить
    doc = await db.fin_entry_get(позже)
    eq("кадр не лёг — отметка «чека нет» на месте, с автором и временем",
       (код, doc["photo"], doc.get("no_receipt"), doc.get("no_receipt_by"), doc.get("no_receipt_at") == была.get("no_receipt_at"), "photo_by" in doc),
       (500, False, True, "Старший", True, False))
    код, отв = await чек(позже)
    doc = await db.fin_entry_get(позже)
    eq("чек к расходу, отмеченному позже, — принят: отметки и её полей нет", (код, doc["photo"], отметка(doc)), (200, True, []))

    # ── отмена расхода уносит и приложенный позже чек ──
    код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": просто, "as": "Т"})
    eq("расход отменён — кадра под fin:<id> больше нет", (код, await db.fin_entry_get(просто), await db.expense_photo("fin:" + просто)), (200, None, b""))

    # ── вход и ручка ──
    from aiohttp import web
    from aiohttp.test_utils import make_mocked_request
    r = make_mocked_request("POST", "/x", headers={"Authorization": "tma чужой"})

    async def js():
        return {"id": внеплана, "photo": КАДР2, "as": "Чужой"}
    r.json = js
    resp = await fr.handle_entry_photo_set(r)
    eq("без входа — 401, кадр прежний", (resp.status, await db.expense_photo("fin:" + внеплана) == base64.b64decode(FF.КАДР)), (401, True))
    app = web.Application()
    fr.setup(app)
    есть = {(x.method, x.resource.canonical) for x in app.router.routes()}
    eq("ручка смонтирована: POST и OPTIONS /api/owner/finance/book/entry/photo",
       [(m, "/api/owner/finance/book/entry/photo") in есть for m in ("POST", "OPTIONS")], [True, True])
    r = make_mocked_request("POST", "/x", headers={"Authorization": "tma чужой"})

    async def js2():
        return {"id": призаписи, "on": True, "as": "Чужой"}
    r.json = js2
    resp = await fr.handle_entry_no_receipt(r)
    eq("отметка без входа — 401, запись не тронута", (resp.status, отметка(await db.fin_entry_get(призаписи))), (401, []))
    eq("ручка смонтирована: POST и OPTIONS /api/owner/finance/book/entry/no-receipt",
       [(m, "/api/owner/finance/book/entry/no-receipt") in есть for m in ("POST", "OPTIONS")], [True, True])


async def заготовка():
    """Книга для страницы — ответы настоящих ручек: расходы (просто, со снимком, «чека нет» и ещё три без чека —
    a, b, c), ответ на чек и ответ на «чека нет» у уже внесённого расхода."""
    db, fr, _ = await _готовь()
    зови = FF._зови
    тело = {"day": FF.СЕГОДНЯ, "book": "rp", "amount": 120, "line": "LG", "comment": "масло", "as": "Т"}
    ids = {}
    for имя, k in (("plain", {}), ("photo", {"photo": FF.КАДР, "thumb": МИНИ}), ("no", {"no_receipt": True}),
                   ("a", {"amount": 201}), ("b", {"amount": 202}), ("c", {"amount": 203})):
        код, отв = await зови(fr.handle_entry_add, "POST", {**тело, **k})
        ids[имя] = отв["id"]
    book0 = await fr.build(FF.МЕС)
    код, attach = await зови(fr.handle_entry_photo_set, "POST", {"id": ids["plain"], "photo": FF.КАДР, "thumb": МИНИ, "as": "Т"})
    assert код == 200, attach
    код, mark = await зови(fr.handle_entry_no_receipt, "POST", {"id": ids["a"], "on": True, "as": "Т"})
    assert код == 200, mark
    F = json.loads(json.dumps({"month": FF.МЕС, "today": FF.СЕГОДНЯ, "ids": ids, "book0": book0, "attach_res": attach, "mark_res": mark,
                               "kadr": {"A": FF.КАДР, "B": КАДР2}}, default=str))
    return db, fr, F


def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(re.escape(head) + r".*?\n\}\n", src, re.S)
    return m.group(0) if m else None


def _line(src, head):
    """Функция в одну строку."""
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = /*F*/;
const strip = h => String(h == null ? '' : h).replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
const tick = () => new Promise(r => setImmediate(r));
const TOAST = [], SENT = [], ANSWERS = [], NAV = [], TEXT = {}, FDS = [], MOUNTS = [];
let CAM = 0, PAINTS = 0, PAGEPAINT = 0, APPLIED = 0, LOADS = 0, ACC_BACK = null, SCROLL = '', LASTSEND = null, LASTRUN = null, ONPAINT = null, SHOTNAME = 'A';
const EL = {};
const parseAttrs = s => { const a = {}; s.replace(/([\w-]+)(?:="([^"]*)")?/g, (_, k, v) => { a[k] = v === undefined ? '' : v; return ''; }); return a; };
function mk(tag, attrs, inner){
  const cls = new Set(String(attrs.class || '').split(/\s+/).filter(Boolean));
  let html = inner;
  const el = {tag, attrs, id: attrs.id || '', value: attrs.value !== undefined ? attrs.value : (tag === 'textarea' ? inner : ''), dataset: {},
    classList: {toggle: (c, on) => { on ? cls.add(c) : cls.delete(c); }, remove: c => { cls.delete(c); }, add: c => { cls.add(c); }, contains: c => cls.has(c)},
    setAttribute: (k, v) => { attrs[k] = String(v); }, getAttribute: k => attrs[k], focus(){}, blur(){}};
  Object.keys(attrs).forEach(k => { if(k.startsWith('data-')) el.dataset[k.slice(5)] = attrs[k]; });
  Object.defineProperty(el, 'innerHTML', {get(){ return html; }, set(v){ html = v; }});
  Object.defineProperty(el, 'text', {get(){ return strip(html); }});
  return el;
}
// страница легла в ленту: её кнопки и поля с id — в EL. Поля и кнопки, стоящие внутри <form>, — ещё и в FORM:
// в браузере обработчик onclick элемента формы сначала ищет имя среди её полей и кнопок (по id и name) и только
// потом среди функций страницы, так что кнопка с id «как у функции» вместо функции зовёт саму себя
let FORM = {};
function mount(html){
  SCROLL = html || '';
  Object.keys(EL).forEach(k => { if(k !== 'fbCam') delete EL[k]; });
  FORM = {};
  const f0 = SCROLL.indexOf('<form'), f1 = SCROLL.indexOf('</form>');
  const re = /<(button|input|textarea|select)\b([^>]*)>/g; let m;
  while((m = re.exec(SCROLL))){
    const attrs = parseAttrs(m[2]); if(!attrs.id && !attrs.name) continue;
    const rest = SCROLL.slice(re.lastIndex);
    const el = mk(m[1], attrs, m[1] === 'button' ? rest.slice(0, rest.indexOf('</button>')) : m[1] === 'textarea' ? rest.slice(0, rest.indexOf('</textarea>')) : '');
    if(attrs.id) EL[attrs.id] = el;
    if(f0 >= 0 && m.index > f0 && m.index < f1){ if(attrs.id) FORM[attrs.id] = el; if(attrs.name) FORM[attrs.name] = el; }
  }
}
EL.fbCam = {click(){ CAM++; }};
const buttons = html => { const out = [], re = /<button\b([^>]*)>([\s\S]*?)<\/button>/g; let m;
  while((m = re.exec(html))) out.push({attrs: parseAttrs(m[1]), text: strip(m[2])});
  return out; };
// нажатие: onclick кнопки исполняется с её dataset, запертая кнопка не нажимается
const run = (code, ds) => (function(){ return eval(code); }).call({dataset: ds || {}});
const press = b => { if(!b) return 'нет кнопки'; if('disabled' in b.attrs) return 'заперта';
  const ds = {}; Object.keys(b.attrs).forEach(k => { if(k.startsWith('data-')) ds[k.slice(5)] = b.attrs[k]; }); return run(b.attrs.onclick, ds); };
const runForm = (code, ds) => (function(){ with(FORM){ return eval(code); } }).call({dataset: ds || {}});
const PRESSERR = [];
const pressEl = id => { const el = EL[id]; if(!el){ PRESSERR.push('нет кнопки ' + id); return; }
  try{ return (FORM[id] === el ? runForm : run)(el.attrs.onclick, el.dataset); }catch(e){ PRESSERR.push(id + ': ' + e.message); } };
// камера: снимок читается и ужимается сразу; «битый» файл не читается
class Image { constructor(){ this.width = 2560; this.height = 1280; } set src(v){ if(/битый/.test(v)) this.onerror(); else this.onload(); } }
class FileReader { readAsDataURL(f){ this.result = 'data:' + f.name; this.onload(); } }
const document = {getElementById: id => EL[id] || null, body: {}, get activeElement(){ return null; },
  createElement: () => ({width: 0, height: 0, getContext: () => ({drawImage(){}}),
                         toDataURL: (t, q) => q === 0.72 ? 'data:image/jpeg;base64,' + F.kadr[SHOTNAME] : 'data:image/jpeg;base64,МИНИ' + SHOTNAME})};
const shoot = name => { SHOTNAME = name; fbShot({files: [{name}], value: 'x'}); };
const closed = () => { fbShot({files: [], value: ''}); };            // выбор снимка закрыли, ничего не сняв
// окружение страницы
const Telegram = {WebApp: {HapticFeedback: {impactOccurred(){}, notificationOccurred(){}, selectionChanged(){}}}};
const escS = s => String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
const luc = n => '<svg data-i="' + n + '"></svg>';
const fbFmt = v => String(v), walAed = v => String(v), fmtUsdt = v => String(v);
const _toast = t => { TOAST.push(t); }, _meName = () => 'Тест', _setText = (id, t) => { TEXT[id] = t; };
const fbRpDayHtml = () => '<i>лента</i>', fbRpDayBind = () => {}, fbRpDay = () => F.today, fbRpOutDayFit = () => {};
const rpoSummary = () => '<i>сводка</i>', rpoStat = () => '', RPO = {busy: false};
const rpoMount = (page, key, html) => { MOUNTS.push([page, key]); mount(html); }, rpoBusy = on => { RPO.busy = !!on; };
const fbIsTicket = () => false, fbIsOther = l => String((l || {}).name || '').toLowerCase() === 'что-то ещё', FB_CITIES = [];
const fbNeedsWho = () => false, fbNeedsCar = () => false, fbFuelCars = () => {}, fbWhoPage = () => {}, fbSecPage = () => {};
const fbDepChipHtml = () => '', fbLineDepsHtml = () => '', fbLineDock = () => '<i>док</i>', fbLineStep = () => {}, fbActSet = () => {}, fbMonthT = m => 'Месяц ' + m;
const fbHistHtml = () => '<i>история</i>', accFinRP = () => { NAV.push('rp'); }, fbRpOutPage = () => { NAV.push('rpout'); };
const fbLineKeep = () => ({l: FB.lpage, amt: (EL['fbAmt-rp'] || {}).value, cmt: (EL['fbCmt-rp'] || {}).value});
const fbLinePayPaint = () => { PAINTS++; const b = fbBook(FB.month), l = b.budget.lines.find(x => x.id === FB.lpage); if(l) mount(fbLinePayHtml(b, l)); };
const fbPagePaint = () => { PAGEPAINT++; if(ONPAINT) ONPAINT(); };
const accDay = () => F.today, fbAskDay = async () => true, fbAskPay = async () => '', fbLineBal = () => 0;
const fbCrHint = () => {}, fbCrErr = () => '', fbPaint = () => {}, fbApply = book => { FB.months[book.month] = book; APPLIED++; }, fbLoad = async () => { LOADS++; };
const fdOpen = x => { FDS.push(x); FD.x = {page: x.page, id: x.id}; };
const fbDayT = d => 'день ' + d, fbAtT = () => 'ЧЧ:ММ', fdAed = v => v + ' AED';
const fbDepBtnRp = () => '';
const fbDueDays = () => 0, fbLeftT = () => '', askDialog = async () => true, askChoice = async () => 'no', fbPaySum = l => l.plan;
const _fbImg = {};
const ownerApi = {ownerFetch: async (url, o) => { SENT.push({url, method: o.method, body: o.body}); const a = ANSWERS.shift() || {};
  if(a.wait) await a.wait; if(a.fail){ const e = new Error('http'); e.payload = a.fail; throw e; } return a.res || {}; }};
const FB = {month: F.month, months: {[F.month]: F.book0}};
const fbBook = m => FB.months[m] || null;
/*КУСКИ*/
{ const send = fbRcpSend; fbRcpSend = (id, k) => (LASTSEND = send(id, k)); }        // чтобы дождаться отправки
{ const run = fbNoRcpRun; fbNoRcpRun = () => (LASTRUN = run()); }                   // и очереди отметок «чека нет»
const out = {};
const LINE = id => F.book0.budget.lines.find(l => l.id === id);
// что на форме: слева чек, справа «Чека нет»
const st = () => [EL.fbRcp.text, EL.fbRcp.classList.contains('set'), EL.fbRcpNoBtn.text, EL.fbRcpNoBtn.attrs['aria-pressed'], FB.noRcp || '', !!FB.shot];
const fill = (amt, cmt) => { EL['fbAmt-rp'].value = amt; EL['fbCmt-rp'].value = cmt || ''; };
const pick = b => ({no_receipt: b.no_receipt === undefined ? null : b.no_receipt, photo: b.photo ? b.photo.slice(0, 23) : null, thumb: b.thumb || null, line: b.line});
const rowOf = id => { let e = null; fbBook(F.month).days.forEach(d => d.expenses.forEach(x => { if(x.id === id) e = {...x, day: d.day}; })); return e; };
const hist = id => { const h = fbHistRow(rowOf(id));
  return {btns: buttons(h).map(b => [b.text, b.attrs.onclick, 'disabled' in b.attrs]), meta: strip((h.match(/<div class="rp-history-meta">([\s\S]*?)<\/div>/) || [])[1] || '')}; };
const histBtn = id => buttons(fbHistRow(rowOf(id))).find(b => ['Добавить чек', 'Добавляю…', 'Открыть фото чека'].includes(b.text));
(async () => {
  // ═══ форма статьи: пара кнопок ═══
  fbLinePay('LG');
  const rowHtml = (SCROLL.match(/<div class="rp-receipt-row">([\s\S]*?)<\/div><\/form>$/) || [])[1] || '';
  out.pair = {mounted: MOUNTS.slice(-1)[0][0], last: !!rowHtml,
              btns: buttons(rowHtml).map(b => [b.text, b.attrs.class, b.attrs.id, b.attrs.onclick, b.attrs['aria-pressed'] === undefined ? null : b.attrs['aria-pressed'], b.attrs.type])};
  out.form0 = st();
  out.formNames = Object.keys(FORM).sort();
  pressEl('fbRcpNoBtn'); out.formNo = st();
  fbLinePayPaint(); out.formNoRepaint = st();                        // перерисовка формы отметку держит
  pressEl('fbRcpNoBtn'); out.formOff = st();
  pressEl('fbRcpNoBtn'); CAM = 0; pressEl('fbRcp'); out.formCam = [CAM, FB.rcpFor || null, FB.rentPick || null];
  shoot('A'); out.formShot = st();                                   // снимок снимает отметку
  fbLinePayPaint(); out.formShotRepaint = st();
  pressEl('fbRcpNoBtn'); out.formShotNo = st();                         // «Чека нет» убирает снимок
  closed(); out.formClosed = st();                                   // камеру закрыли без снимка — ничего не меняется
  SHOTNAME = 'битый'; TOAST.length = 0; pressEl('fbRcp'); fbShot({files: [{name: 'битый'}], value: 'x'});
  out.formBroken = [st(), TOAST.slice()];
  // другая статья — чистая форма
  fbLinePay('LO'); out.formOther = st();

  // ═══ камера одна: снимок — тому, кто открывал последним ═══
  FB.rentShot = {}; FB.rentNoRcp = {};
  fbRentShotPick('LC'); closed();                                    // у строки рента камеру закрыли без снимка
  fbLinePay('LG'); pressEl('fbRcp'); shoot('A');
  out.staleRent = [!!FB.shot, Object.keys(FB.rentShot).length, FB.rentPick || null];
  fbLinePay('LG'); fbHistRcp(F.ids.plain); closed();                 // у строки «Истории» — тоже
  SENT.length = 0; pressEl('fbRcp'); shoot('A');
  out.staleHist = [!!FB.shot, SENT.length, FB.rcpFor || null];
  fbHistRcp(F.ids.plain); closed(); fbRentShotPick('LC'); shoot('B');   // из «Истории» ушли к ренту
  out.staleToRent = [!!FB.rentShot.LC, SENT.length, FB.rcpFor || null, FB.rentPick || null];
  FB.rentShot = {};

  // ═══ запись расхода ═══
  const add = async prep => { fbLinePay('LG'); prep(); fill('120', 'масло'); SENT.length = 0; FDS.length = 0; TOAST.length = 0;
    ANSWERS.push({res: {id: F.ids.plain, book: F.book0}}); await fbEntryAdd('rp', F.today);
    const fd = FDS[0], rows = fd ? fd.rows(F.book0).filter(Boolean).filter(r => r[0] === 'Чек/документ') : null;
    return {sent: SENT.length, body: SENT[0] ? pick(SENT[0].body) : null, raw: SENT[0] ? SENT[0].body : null, url: SENT[0] ? SENT[0].url : null,
            after: [FB.noRcp || '', !!FB.shot], rows, title: fd ? fd.title : null, fd}; };
  let r = await add(() => { pressEl('fbRcpNoBtn'); });
  out.addNo = {sent: r.sent, body: r.body, url: r.url, after: r.after, rows: r.rows, title: r.title};
  out.sentAddNo = r.raw;
  r.fd.back(); out.addNoBack = st();                                 // «Отменить расход» — форма с отметкой
  r = await add(() => { pressEl('fbRcp'); shoot('A'); });
  out.addShot = {body: r.body, after: r.after, rows: r.rows};
  out.sentAddShot = r.raw;
  r.fd.back(); out.addShotBack = st();
  r = await add(() => {});
  out.addPlain = {body: r.body, after: r.after, rows: r.rows};
  r.fd.back(); out.addPlainBack = st();
  r = await add(() => { pressEl('fbRcpNoBtn'); pressEl('fbRcp'); shoot('A'); });      // передумали: чек нашёлся
  out.addNoThenShot = r.body;
  r = await add(() => { pressEl('fbRcp'); shoot('A'); pressEl('fbRcpNoBtn'); });      // и наоборот
  out.addShotThenNo = r.body;
  // отметка чужой статьи не уходит
  fbLinePay('LO'); FB.noRcp = 'LG'; fill('40', 'слова'); SENT.length = 0; ANSWERS.push({res: {id: 'X', book: F.book0}});
  out.strayForm = st()[3];
  await fbEntryAdd('rp', F.today); out.stray = SENT[0] ? pick(SENT[0].body) : null;
  // сервер отказал — отметка и набранное на месте
  fbLinePay('LG'); pressEl('fbRcpNoBtn'); fill('120', 'масло'); SENT.length = 0; TOAST.length = 0; ANSWERS.push({fail: {error: 'x'}});
  await fbEntryAdd('rp', F.today); out.addFail = [st(), TOAST.slice(), EL['fbAmt-rp'].value];
  out.doneRows = [fbLineDoneRows(F.book0, {id: 'нет', line: 'LG', day: F.today, amount: 1, shot: {thumb: 't'}}).filter(Boolean).filter(x => x[0] === 'Чек/документ'),
                  fbLineDoneRows(F.book0, {id: 'нет', line: 'LG', day: F.today, amount: 1, noRcp: true}).filter(Boolean).filter(x => x[0] === 'Чек/документ'),
                  fbLineDoneRows(F.book0, {id: 'нет', line: 'LG', day: F.today, amount: 1}).filter(Boolean).filter(x => x[0] === 'Чек/документ')];

  // ═══ «История» статьи и обратно ═══
  fbLinePay('LG'); pressEl('fbRcpNoBtn'); fill('55', '');
  fbHistOpen('LG'); out.histGo = [MOUNTS.slice(-1)[0][0], !!EL.fbRcp];
  ACC_BACK(); out.histBackNo = [st(), EL['fbAmt-rp'].value];
  pressEl('fbRcp'); shoot('A'); fbHistOpen('LG'); ACC_BACK(); out.histBackShot = st();

  // ═══ рент машин ═══
  FB.lpage = null; FB.hist = null; FB.rentGrp = 'car'; FB.rentShot = {}; FB.rentNoRcp = {};
  const LC = LINE('LC');
  const rent = () => { const h = fbRentRcp(LC, FB.rentShot.LC); return {wrap: /^<div class="rp-receipt-row">/.test(h) && /<\/button><\/div>$/.test(h),
    btns: buttons(h).map(b => [b.text, b.attrs.class, b.attrs.onclick, b.attrs['data-l'], b.attrs['aria-pressed'] === undefined ? null : b.attrs['aria-pressed']])}; };
  const rentBtn = t => buttons(fbRentRcp(LC, FB.rentShot.LC)).find(b => b.text === t);
  out.rent0 = rent();
  PAGEPAINT = 0; press(rentBtn('Чека нет')); out.rentNo = [rent().btns.map(b => b[4]), PAGEPAINT];
  press(rentBtn('Чека нет')); out.rentOff = rent().btns.map(b => b[4]);
  press(rentBtn('Чека нет')); CAM = 0; press(rentBtn('Добавить чек/документ')); shoot('A');
  out.rentShot = [rent().btns.map(b => [b[0], b[4]]), CAM, !!FB.rentNoRcp.LC];
  press(rentBtn('Чека нет')); out.rentShotNo = [rent().btns.map(b => [b[0], b[4]]), !!FB.rentShot.LC];
  const pay = async () => { SENT.length = 0; TOAST.length = 0; await fbPayOpen('LC'); return SENT[0] ? pick(SENT[0].body) : null; };
  ANSWERS.push({res: {id: 'P1', book: F.book0}}); out.payNo = [await pay(), !!FB.rentNoRcp.LC]; out.sentPayNo = SENT[0].body;
  fbRentShotPick('LC'); shoot('A'); ANSWERS.push({res: {id: 'P2', book: F.book0}}); out.payShot = [await pay(), !!FB.rentShot.LC];
  ANSWERS.push({res: {id: 'P3', book: F.book0}}); out.payPlain = await pay();
  FB.rentNoRcp = {LX: true}; ANSWERS.push({res: {id: 'P4', book: F.book0}}); out.payOtherRow = [await pay(), !!FB.rentNoRcp.LX];
  FB.rentNoRcp = {LC: true}; ANSWERS.push({fail: {error: 'x'}}); out.payFail = [await pay(), !!FB.rentNoRcp.LC, TOAST.slice()];
  FB.rentNoRcp = {}; FB.rentGrp = null;

  // ═══ «История»: строки и чек к внесённому расходу ═══
  FB.hist = {sel: []};
  out.rows0 = {plain: hist(F.ids.plain), photo: hist(F.ids.photo), no: hist(F.ids.no)};
  CAM = 0; SENT.length = 0; TOAST.length = 0; APPLIED = 0; PAGEPAINT = 0;
  press(histBtn(F.ids.plain)); out.histPick = [CAM, FB.rcpFor === F.ids.plain, FB.rentPick || null];
  let release; ANSWERS.push({wait: new Promise(res => { release = res; }), res: F.attach_res});
  shoot('A'); await tick();
  out.histBusy = {busy: FB.rcpBusy === F.ids.plain, mine: hist(F.ids.plain).btns[0], other: hist(F.ids.no).btns[0], cancel: hist(F.ids.plain).btns.slice(-1)[0],
                  second: [press(histBtn(F.ids.no)), (fbHistRcp(F.ids.no), CAM), FB.rcpFor || null], painted: PAGEPAINT > 0, sent: SENT.length};
  const again = fbRcpSend(F.ids.no, {photo: 'p', thumb: 't'}); await again; out.histBusySend = SENT.length;
  release(); await LASTSEND; await tick();
  out.histSent = {url: SENT[0].url, method: SENT[0].method, keys: Object.keys(SENT[0].body).sort(), id: SENT[0].body.id === F.ids.plain, as: SENT[0].body.as,
                  photo: SENT[0].body.photo === 'data:image/jpeg;base64,' + F.kadr.A, thumb: SENT[0].body.thumb};
  out.sentAttach = SENT[0].body;
  out.histDone = {busy: FB.rcpBusy || '', toast: TOAST.slice(), applied: APPLIED, row: hist(F.ids.plain), no: hist(F.ids.no), rcpFor: FB.rcpFor || null};
  // отказы сервера
  out.err = {};
  for(const err of ['not_found', 'has_photo', 'photo_big', 'bad_photo', 'иное']){
    TOAST.length = 0; LOADS = 0; SENT.length = 0;
    press(histBtn(F.ids.no)); ANSWERS.push({fail: {error: err}}); shoot('B'); await LASTSEND;
    out.err[err] = [TOAST.slice(), LOADS, FB.rcpBusy || '', SENT.length, hist(F.ids.no).btns[0]];
  }
  // снимок не прочитался — ничего не ушло
  TOAST.length = 0; SENT.length = 0; press(histBtn(F.ids.no)); fbShot({files: [{name: 'битый'}], value: 'x'});
  out.histBroken = [TOAST.slice(), SENT.length, FB.rcpBusy || ''];

  // ═══ «История»: «Чека нет» у уже внесённого расхода ═══
  FB.months[F.month] = F.book0; FB.rcpBusy = ''; FB.rcpFor = null;
  const A = F.ids.a, B = F.ids.b, C = F.ids.c;
  const noBtn = id => buttons(fbHistRow(rowOf(id))).find(b => b.text === 'Чека нет');
  // кнопка строки: нажата ли, что пошлёт нажатие, заперта ли; и подписана ли строка «без чека»
  const noSt = id => { const b = noBtn(id); return b ? [b.attrs['aria-pressed'], b.attrs['data-on'], 'disabled' in b.attrs, /без чека/.test(hist(id).meta)] : null; };
  // ответ сервера: книга, в которой у названных записей отметка такая
  const withNo = flags => { const b = JSON.parse(JSON.stringify(fbBook(F.month)));
    b.days.forEach(d => d.expenses.forEach(x => { if(x.id in flags) x.no_receipt = flags[x.id]; })); return {ok: true, book: b}; };
  const sentNo = () => SENT.map(x => [x.body.id, x.body.on]);
  const rowA = fbHistRow(rowOf(A));
  out.noRow = {btns: hist(A).btns, st: noSt(A), marked: noSt(F.ids.no), markedBtns: hist(F.ids.no).btns, photo: noSt(F.ids.photo),
    shape: /^<div class="rp-history-row rp-history-exp"><div class="rp-history-copy">[\s\S]*?<\/div><\/div>\s*<div class="rp-history-amount">[\s\S]*?<\/div>\s*<div class="rp-history-actions">[\s\S]*<\/button><\/div><\/div>$/.test(rowA),
    inCopy: /<div class="rp-history-copy">(?:(?!<div class="rp-history-amount">)[\s\S])*<div class="rp-history-actions">/.test(rowA)};
  // нажали — строка отзывается сразу, запрос ушёл, ответа ещё нет
  SENT.length = 0; TOAST.length = 0; APPLIED = 0; PAGEPAINT = 0; LOADS = 0;
  let rel; ANSWERS.push({wait: new Promise(r => { rel = r; }), res: F.mark_res});
  press(noBtn(A)); await tick();
  out.noWait = {st: noSt(A), book: !!rowOf(A).no_receipt, pend: JSON.stringify(FB.noPend), sent: SENT.map(x => [x.url, x.method, x.body]), run: !!FB.noRun,
                painted: PAGEPAINT, applied: APPLIED};
  out.sentMarkOn = SENT[0].body;
  // пока ответа нет, отметили ещё две строки: нажатия не теряются, уходят по одному, в порядке нажатий
  ANSWERS.push({res: withNo({[A]: true, [B]: true})}, {res: withNo({[A]: true, [B]: true, [C]: true})});
  press(noBtn(B)); press(noBtn(C)); await tick();
  out.noQueued = {st: [noSt(A), noSt(B), noSt(C)], sent: SENT.length, q: (FB.noQ || []).map(x => [x.id, x.on])};
  rel(); await LASTRUN; await tick();
  out.noDone = {st: [noSt(A), noSt(B), noSt(C)], sent: sentNo(), pend: JSON.stringify(FB.noPend), q: (FB.noQ || []).length, run: !!FB.noRun,
                applied: APPLIED, toast: TOAST.slice(), loads: LOADS, book: [A, B, C].map(id => !!rowOf(id).no_receipt)};
  // нажатая кнопка снимает отметку: серверу уходит on: false
  SENT.length = 0; ANSWERS.push({res: withNo({[A]: false})});
  press(noBtn(A)); await LASTRUN;
  out.noOff = {sent: sentNo(), st: noSt(A), other: noSt(B)};
  out.sentMarkOff = SENT[0].body;
  // два нажатия подряд по одной строке: уходят оба, по порядку; ответ на первое не перерисовывает строку по-старому
  SENT.length = 0; let rel2; const seen = [];
  ANSWERS.push({wait: new Promise(r => { rel2 = r; }), res: withNo({[B]: false})}, {res: withNo({[B]: true})});
  ONPAINT = () => { seen.push(noSt(B)[0]); };
  press(noBtn(B)); await tick(); press(noBtn(B)); await tick();
  out.noTwice = {sentBefore: SENT.length, q: (FB.noQ || []).map(x => [x.id, x.on])};
  rel2(); await LASTRUN; ONPAINT = null;
  out.noTwiceDone = {sent: sentNo(), st: noSt(B), seen, pend: JSON.stringify(FB.noPend)};
  // отказы сервера и «связи нет»: строка возвращается к книге
  out.noErr = {};
  for(const err of ['not_found', 'has_photo', 'иное', '']){
    TOAST.length = 0; LOADS = 0; SENT.length = 0;
    ANSWERS.push({fail: err ? {error: err} : {}});
    press(noBtn(C)); await LASTRUN;
    out.noErr[err || 'связи нет'] = [TOAST.slice(), LOADS, noSt(C), JSON.stringify(FB.noPend), (FB.noQ || []).length, !!FB.noRun, sentNo()];
  }
  // сервер отказал по одной записи — нажатие по другой, ждавшее своей очереди, уходит
  TOAST.length = 0; SENT.length = 0; let rel3;
  ANSWERS.push({wait: new Promise(r => { rel3 = r; }), fail: {error: 'has_photo'}}, {res: withNo({[A]: true})});
  press(noBtn(C)); await tick(); press(noBtn(A)); await tick(); rel3(); await LASTRUN;
  out.noErrNext = {sent: sentNo(), a: noSt(A), c: noSt(C), toast: TOAST.slice(), pend: JSON.stringify(FB.noPend)};
  // связи нет — ждавшие нажатия не уходят, их строки возвращаются к книге
  TOAST.length = 0; SENT.length = 0; let rel4;
  ANSWERS.push({wait: new Promise(r => { rel4 = r; }), fail: {}});
  press(noBtn(C)); await tick(); press(noBtn(A)); await tick(); const waitA = noSt(A); rel4(); await LASTRUN;
  out.noNetDrop = {sent: sentNo(), waitA, a: noSt(A), pend: JSON.stringify(FB.noPend), q: (FB.noQ || []).length, toast: TOAST.slice(), run: !!FB.noRun};
  // после обрыва очередь жива: следующее нажатие уходит
  SENT.length = 0; ANSWERS.push({res: withNo({[A]: false})}); press(noBtn(A)); await LASTRUN;
  out.noAfterDrop = {sent: sentNo(), a: noSt(A)};
  // пока к расходу прикладывается чек, «Чека нет» заперта у всех строк
  FB.rcpBusy = F.ids.plain; SENT.length = 0;
  out.noBusy = [noSt(B)[2], press(noBtn(B)), (fbHistNoRcp(B, false), SENT.length), JSON.stringify(FB.noPend)];
  FB.rcpBusy = '';
  // у расхода с чеком кнопки нет, что бы ни ждало в очереди
  FB.noPend = {[F.ids.photo]: true}; out.noPhotoPend = [noSt(F.ids.photo), /без чека/.test(hist(F.ids.photo).meta)]; FB.noPend = {};
  out.pressErr = PRESSERR;
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({crash: String(e && e.stack || e)})); });
"""


def приложение(F):
    print("── STAR ───────────────────────────────────────────────────────")
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    части = {"поля": (_line(src, "function fbAmt(id){") or "") + (_line(src, "function fbTxt(id){") or ""),
             "итог записи": (_line(src, "const FD = {x: null};") or "") + (_line(src, "function fdOn(page){") or ""),
             "слова депозита": (_line(src, "function fbDepT(l){") or "") + (_line(src, "function fbDepFrom(l){") or ""),
             "чек формы": _fn(src, "function fbRcpInner(){"),
             "отметка чека": _fn(src, "function fbShotMark(){"),
             "камера формы": _fn(src, "function fbRcpPick(){"),
             "чека нет": _fn(src, "function fbRcpNo(){"),
             "камера истории": _fn(src, "function fbHistRcp(id){"),
             "отправка чека": _fn(src, "async function fbRcpSend(id, кадр){"),
             "чека нет в истории": _fn(src, "function fbHistNoRcp(id, on){"),
             "очередь отметок": _fn(src, "async function fbNoRcpRun(){"),
             "снимок": _fn(src, "function fbShot(inp){"),
             "чек строки рента": _fn(src, "function fbRentRcp(l, s){"),
             "камера рента": _fn(src, "function fbRentShotPick(id){"),
             "чека нет у рента": _fn(src, "function fbRentRcpNo(id){"),
             "оплата": _fn(src, "async function fbPayOpen(id){"),
             "форма": _fn(src, "function fbLinePayHtml(b, l){"),
             "страница статьи": _fn(src, "function fbLinePay(id, who, car, st){"),
             "история": _fn(src, "function fbHistOpen(line, from){"),
             "запись": _fn(src, "async function fbEntryAdd(book, day){"),
             "строки итога": _fn(src, "function fbLineDoneRows(b, x){"),
             "строка истории": _fn(src, "function fbHistRow(e){")}
    нет = [k for k, v in части.items() if not v]
    eq("нашли в owner/index.html все куски", нет, [])
    if нет:
        return None
    eq("у пары кнопок свои правила вида: строка, «Чека нет» и её нажатый вид",
       [src.count("#ambar-rp-design .rp-receipt-row{"), src.count("#ambar-rp-design .rp-receipt-no{"),
        src.count("#ambar-rp-design .rp-receipt-no[aria-pressed=true]{")], [1, 1, 1])
    вид = re.search(r"#ambar-rp-design \.rp-receipt-no\{([^}]*)\}", src).group(1)
    чек = re.search(r"#ambar-rp-design \.rp-receipt\{([^}]*)\}", src).group(1)
    eq("«Чека нет» — сплошная, той же заливки и высоты, что кнопка чека, по ширине своего слова",
       ["background:var(--rp-raised)" in вид, "background:var(--rp-raised)" in чек, "min-height:56px" in вид, "min-height:56px" in чек,
        "flex:none" in вид, "rgba(" in вид, "opacity" in вид, "border:" in вид], [True, True, True, True, True, False, False, False])
    eq("кнопка чека в паре занимает остальную ширину", "#ambar-rp-design .rp-receipt-row>.rp-receipt{flex:1;min-width:0}" in src, True)
    eq("форма статьи и строка рента больше не открывают камеру мимо fbRcpPick / fbRentShotPick",
       [src.count("""onclick="document.getElementById('fbCam').click()\""""), "onclick=\"fbRcpPick()\"" in части["форма"]], [0, True])
    функции = set(re.findall(r"(?:^|[\s;{}(])(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(", src))
    совпали = []
    for m in re.finditer(r"<form\b", src):
        конец = src.find("</form>", m.start())
        for t in re.finditer(r"<(?:button|input|textarea|select|fieldset|output|object|img)\b([^>]*)>", src[m.start():конец if конец > 0 else m.start()]):
            совпали += [a.group(1) for a in re.finditer(r"""\b(?:id|name)=["']([^"'${}]+)["']""", t.group(1)) if a.group(1) in функции]
    eq("ни в одной форме страницы id или name поля или кнопки не совпадает с именем функции", (src.count("<form") > 0, совпали), (True, []))
    js = УЗЕЛ.replace("/*F*/", json.dumps(F, ensure_ascii=False)).replace("/*КУСКИ*/", "\n".join(части.values()))
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(js); path = f.name
    try:
        p = subprocess.run(["node", path], capture_output=True, text=True, timeout=60)
    finally:
        os.unlink(path)
    if p.returncode or not p.stdout.strip():
        eq("node исполнил куски страницы", (p.returncode, p.stderr[-1500:]), (0, ""))
        return None
    o = json.loads(p.stdout.strip().splitlines()[-1])
    if "crash" in o:
        eq("сценарий страницы дошёл до конца", o["crash"][:1500], "")
        return None
    ids = F["ids"]
    Ч, Д, Н = "Добавить чек/документ", "Чек/документ добавлен", "Чека нет"

    # ── форма статьи ──
    eq("форма статьи: строка чека — последней в форме, в ней две кнопки: слева чек, справа «Чека нет»",
       o["pair"], {"mounted": "article", "last": True,
                   "btns": [[Ч, "rp-receipt", "fbRcp", "fbRcpPick()", None, "button"], [Н, "rp-receipt-no", "fbRcpNoBtn", "fbRcpNo()", "false", "button"]]})
    eq("чистая форма: чека нет, отметка не нажата", o["form0"], [Ч, False, Н, "false", "", False])
    eq("кнопки и поля формы статьи (по id и name) не носят имён функций страницы — иначе onclick внутри формы зовёт кнопку, а не функцию",
       (o["formNames"], [i for i in o["formNames"] if i in функции]), (["fbAmt-rp", "fbCmt-rp", "fbRcp", "fbRcpNoBtn"], []))
    eq("нажатия кнопок формы исполнились без ошибок", o["pressErr"], [])
    eq("нажали «Чека нет» — нажата, отметка за статьёй", o["formNo"], [Ч, False, Н, "true", "LG", False])
    eq("перерисовка формы отметку держит", o["formNoRepaint"], [Ч, False, Н, "true", "LG", False])
    eq("ещё раз — снята", o["formOff"], [Ч, False, Н, "false", "", False])
    eq("кнопка чека открывает камеру для формы", o["formCam"], [1, None, None])
    eq("снимок снимает отметку: «Чек/документ добавлен», «Чека нет» не нажата", o["formShot"], [Д, True, Н, "false", "", True])
    eq("и после перерисовки", o["formShotRepaint"], [Д, True, Н, "false", "", True])
    eq("«Чека нет» при снятом чеке убирает снимок", o["formShotNo"], [Ч, False, Н, "true", "LG", False])
    eq("камеру закрыли без снимка — форма как была", o["formClosed"], [Ч, False, Н, "true", "LG", False])
    eq("снимок не прочитался — форма как была, сказано", o["formBroken"], [[Ч, False, Н, "true", "LG", False], ["Не смогли прочитать снимок"]])
    eq("другая статья открывается чистой", o["formOther"], [Ч, False, Н, "false", "", False])

    # ── камера одна ──
    eq("камеру у строки рента закрыли без снимка — снимок с формы идёт форме", o["staleRent"], [True, 0, None])
    eq("камеру у строки «Истории» закрыли без снимка — снимок с формы идёт форме, к записи ничего не ушло", o["staleHist"], [True, 0, None])
    eq("из «Истории» ушли к ренту — снимок строке рента", o["staleToRent"], [True, 0, None, None])

    # ── запись ──
    eq("«Чека нет» → запись уходит с no_receipt и без снимка; отметка после записи снята; в итоге «Чек/документ · нет»",
       o["addNo"], {"sent": 1, "body": {"no_receipt": True, "photo": None, "thumb": None, "line": "LG"}, "url": "/api/owner/finance/book/entry",
                    "after": ["", False], "rows": [["Чек/документ", "нет"]], "title": "Расход внесён"})
    eq("«Отменить расход» возвращает форму с отметкой", o["addNoBack"], [Ч, False, Н, "true", "LG", False])
    eq("со снимком — уходит снимок, отметки нет; в итоге «добавлен»",
       o["addShot"], {"body": {"no_receipt": None, "photo": "data:image/jpeg;base64,", "thumb": "data:image/jpeg;base64,МИНИA", "line": "LG"},
                      "after": ["", False], "rows": [["Чек/документ", "добавлен"]]})
    eq("«Отменить расход» возвращает форму со снимком", o["addShotBack"], [Д, True, Н, "false", "", True])
    eq("ничего не нажали — ни снимка, ни отметки; строки о чеке в итоге нет",
       o["addPlain"], {"body": {"no_receipt": None, "photo": None, "thumb": None, "line": "LG"}, "after": ["", False], "rows": []})
    eq("и форма после отмены — чистая", o["addPlainBack"], [Ч, False, Н, "false", "", False])
    eq("«Чека нет», потом снимок — уходит снимок", (o["addNoThenShot"]["no_receipt"], o["addNoThenShot"]["photo"]), (None, "data:image/jpeg;base64,"))
    eq("снимок, потом «Чека нет» — уходит отметка", (o["addShotThenNo"]["no_receipt"], o["addShotThenNo"]["photo"]), (True, None))
    eq("отметка, оставшаяся от другой статьи, на форме не нажата и с записью не уходит",
       (o["strayForm"], o["stray"]), ("false", {"no_receipt": None, "photo": None, "thumb": None, "line": "LO"}))
    eq("сервер отказал — отметка и сумма на месте", o["addFail"], [[Ч, False, Н, "true", "LG", False], ["Не удалось внести расход"], "120"])
    eq("строка итога: со снимком «добавлен», с отметкой «нет», без обоих — строки нет",
       o["doneRows"], [[["Чек/документ", "добавлен"]], [["Чек/документ", "нет"]], []])

    # ── «История» статьи и обратно ──
    eq("ушли в «Историю» статьи", o["histGo"], ["history", False])
    eq("вернулись — отметка и сумма на месте", o["histBackNo"], [[Ч, False, Н, "true", "LG", False], "55"])
    eq("со снимком — вернулся снимок, отметки нет", o["histBackShot"], [Д, True, Н, "false", "", True])

    # ── рент ──
    eq("строка чека у рента — та же пара, кнопки знают свою строку",
       o["rent0"], {"wrap": True, "btns": [[Ч, "rp-receipt", "fbRentShotPick(this.dataset.l)", "LC", None],
                                            [Н, "rp-receipt-no", "fbRentRcpNo(this.dataset.l)", "LC", "false"]]})
    eq("«Чека нет» у рента — нажата, страница перерисована", o["rentNo"], [[None, "true"], 1])
    eq("ещё раз — снята", o["rentOff"], [None, "false"])
    eq("снимок строки снимает отметку", o["rentShot"], [[[Д, None], [Н, "false"]], 1, False])
    eq("«Чека нет» убирает снимок строки", o["rentShotNo"], [[[Ч, None], [Н, "true"]], False])
    eq("«Оплатил» с отметкой — уходит no_receipt, отметка строки снята", o["payNo"], [{"no_receipt": True, "photo": None, "thumb": None, "line": "LC"}, False])
    eq("со снимком — уходит снимок, он убран со строки",
       o["payShot"], [{"no_receipt": None, "photo": "data:image/jpeg;base64,", "thumb": "data:image/jpeg;base64,МИНИA", "line": "LC"}, False])
    eq("без того и другого — ни снимка, ни отметки", o["payPlain"], {"no_receipt": None, "photo": None, "thumb": None, "line": "LC"})
    eq("отметка другой строки не уходит и остаётся у неё", o["payOtherRow"], [{"no_receipt": None, "photo": None, "thumb": None, "line": "LC"}, True])
    eq("сервер отказал — отметка строки на месте", o["payFail"], [{"no_receipt": True, "photo": None, "thumb": None, "line": "LC"}, True, ["Не удалось записать"]])

    # ── «История» ──
    отмена = ["Отменить", "fbEntryDel(this.dataset.id, this)", False]
    добавить = ["Добавить чек", "fbHistRcp(this.dataset.id)", False]
    чеканет = ["Чека нет", "fbHistNoRcp(this.dataset.id, this.dataset.on === '1')", False]
    открыть = ["Открыть фото чека", "fbShotOpen(this.dataset.id, this.dataset.n)", False]
    eq("строка расхода без чека: «Добавить чек», «Чека нет» и «Отменить»; пометки «без чека» нет",
       (o["rows0"]["plain"]["btns"], "без чека" in o["rows0"]["plain"]["meta"]), ([добавить, чеканет, отмена], False))
    eq("с чеком: «Открыть фото чека», добавлять и отмечать нечего", (o["rows0"]["photo"]["btns"], "без чека" in o["rows0"]["photo"]["meta"]), ([открыть, отмена], False))
    eq("внесён с «Чека нет»: подписан «без чека», чек добавить можно",
       (o["rows0"]["no"]["btns"], o["rows0"]["no"]["meta"]), ([добавить, чеканет, отмена], "масло · без чека · записал Т"))
    eq("подпись «Добавить чек» не длиннее «Открыть фото чека» — строка с «Депозитом» и «Отменить» не переносится там, где не переносилась строка с чеком",
       len(o["rows0"]["plain"]["btns"][0][0]) <= len(o["rows0"]["photo"]["btns"][0][0]), True)
    eq("«Добавить чек» открывает камеру для этой записи", o["histPick"], [1, True, None])
    eq("пока снимок уходит: кнопка «Добавляю…» заперта, у других строк «Добавить чек» заперта, «Отменить» на месте; второе нажатие никуда не ведёт",
       o["histBusy"], {"busy": True, "mine": ["Добавляю…", "fbHistRcp(this.dataset.id)", True], "other": ["Добавить чек", "fbHistRcp(this.dataset.id)", True],
                       "cancel": отмена, "second": ["заперта", 1, None], "painted": True, "sent": 1})
    eq("вторая отправка, пока идёт первая, не уходит", o["histBusySend"], 1)
    eq("запрос: POST book/entry/photo с id записи, снимком, миниатюрой и именем",
       o["histSent"], {"url": "/api/owner/finance/book/entry/photo", "method": "POST", "keys": ["as", "id", "photo", "thumb"], "id": True,
                       "as": "Тест", "photo": True, "thumb": "data:image/jpeg;base64,МИНИA"})
    eq("ответ сервера: «Чек добавлен», книга новая, у строки «Открыть фото чека»; соседняя строка снова отперта",
       o["histDone"], {"busy": "", "toast": ["Чек добавлен"], "applied": 1, "row": {"btns": [открыть, отмена], "meta": "масло · записал Т"},
                       "no": {"btns": [добавить, чеканет, отмена], "meta": "масло · без чека · записал Т"}, "rcpFor": None})
    слова = {"not_found": ("Записи уже нет", 1), "has_photo": ("Чек уже добавлен", 1), "photo_big": ("Снимок слишком тяжёлый, снимите ещё раз", 0),
             "bad_photo": ("Снимок не открылся, снимите ещё раз", 0), "иное": ("Не удалось добавить чек", 0)}
    eq("отказы сервера — своими словами; «нет записи» и «чек уже есть» перечитывают месяц; кнопка снова отперта",
       o["err"], {k: [[t], n, "", 1, добавить] for k, (t, n) in слова.items()})
    eq("снимок не прочитался — сказано, к записи ничего не ушло", o["histBroken"], [["Не смогли прочитать снимок"], 0, ""])

    # ── «История»: «Чека нет» у уже внесённого расхода ──
    A, B, C = ids["a"], ids["b"], ids["c"]
    не, да = ["false", "1", False, False], ["true", "0", False, True]         # кнопка не нажата / нажата, строка без подписи / «без чека»
    eq("«Чека нет» в строке «Истории»: у расхода без чека не нажата и поставит отметку, у отмеченного нажата и снимет; у расхода с чеком кнопки нет",
       (o["noRow"]["btns"], o["noRow"]["st"], o["noRow"]["markedBtns"], o["noRow"]["marked"], o["noRow"]["photo"]),
       ([добавить, чеканет, отмена], не, [добавить, чеканет, отмена], да, None))
    eq("кнопки строки расхода — отдельным рядом под названием и суммой, во всю ширину строки, а не в колонке слева от суммы",
       (o["noRow"]["shape"], o["noRow"]["inCopy"]), (True, False))
    eq("у нажатой «Чека нет» в строке и у ряда кнопок свои правила вида",
       [src.count("#ambar-rp-design .rp-history-actions button[aria-pressed=true]{background:var(--rp-gold);color:#251c0c}"),
        src.count("#ambar-rp-design .rp-history-row.rp-history-exp{flex-wrap:wrap;row-gap:0}"),
        src.count("#ambar-rp-design .rp-history-exp>.rp-history-actions{flex:0 0 100%;min-width:0}")], [1, 1, 1])
    eq("нажали — строка сразу с отметкой (кнопка нажата, «без чека»), хотя книга ещё прежняя; запрос ушёл: POST book/entry/no-receipt {id, on: true, as}",
       o["noWait"], {"st": да, "book": False, "pend": json.dumps({A: True}, separators=(",", ":")), "run": True, "painted": 1, "applied": 0,
                     "sent": [["/api/owner/finance/book/entry/no-receipt", "POST", {"id": A, "on": True, "as": "Тест"}]]})
    eq("пока ответа нет, отметили ещё две строки: все три с отметкой, второй и третий запросы ждут своей очереди",
       o["noQueued"], {"st": [да, да, да], "sent": 1, "q": [[B, True], [C, True]]})
    eq("ответы пришли: три запроса ушли по одному, в порядке нажатий; книга применена трижды, отметки в книге; очередь пуста, всплывающего нет",
       o["noDone"], {"st": [да, да, да], "sent": [[A, True], [B, True], [C, True]], "pend": "{}", "q": 0, "run": False, "applied": 3, "toast": [],
                     "loads": 0, "book": [True, True, True]})
    eq("нажатая «Чека нет» снимает отметку: уходит on: false, строка без подписи; соседняя как была",
       o["noOff"], {"sent": [[A, False]], "st": не, "other": да})
    eq("два нажатия подряд по одной строке: первый запрос в пути, второй ждёт", o["noTwice"], {"sentBefore": 1, "q": [[B, True]]})
    eq("оба ушли по порядку (снять, поставить); ответ на первое не перерисовал строку по-старому — она всё время показывала последнее нажатие",
       o["noTwiceDone"], {"sent": [[B, False], [B, True]], "st": да, "seen": ["false", "true", "true", "true"], "pend": "{}"})
    слова = {"not_found": ("Записи уже нет", 1), "has_photo": ("Чек уже добавлен", 1), "иное": ("Не удалось отметить", 0), "связи нет": ("Не удалось отметить", 0)}
    eq("отказы — своими словами; «нет записи» и «чек уже есть» перечитывают месяц; строка возвращается к книге, очередь свободна",
       o["noErr"], {k: [[t], n, да, "{}", 0, False, [[C, False]]] for k, (t, n) in слова.items()})
    eq("сервер отказал по одной записи — нажатие по другой, ждавшее своей очереди, ушло и принято",
       o["noErrNext"], {"sent": [[C, False], [A, True]], "a": да, "c": да, "toast": ["Чек уже добавлен"], "pend": "{}"})
    eq("связи нет — ждавшее нажатие не ушло, его строка вернулась к книге; сказано один раз",
       o["noNetDrop"], {"sent": [[C, False]], "waitA": не, "a": да, "pend": "{}", "q": 0, "toast": ["Не удалось отметить"], "run": False})
    eq("после обрыва очередь жива: следующее нажатие ушло", o["noAfterDrop"], {"sent": [[A, False]], "a": не})
    eq("пока к расходу прикладывается чек, «Чека нет» заперта: нажатие никуда не ведёт, запрос не уходит", o["noBusy"], [True, "заперта", 0, "{}"])
    eq("у расхода с чеком кнопки нет и подписи «без чека» нет, что бы ни ждало в очереди", o["noPhotoPend"], [None, False])
    return o


async def обратно(db, fr, F, o):
    print("── что шлёт страница — принимает сервер ───────────────────────")
    зови = FF._зови
    код, отв = await зови(fr.handle_entry_add, "POST", o["sentAddNo"])
    doc = await db.fin_entry_get(отв.get("id") or "")
    eq("запись формы с «Чека нет»: принята, отметка в записи, статья и день те же",
       (код, (doc or {}).get("no_receipt"), (doc or {}).get("photo"), (doc or {}).get("line"), (doc or {}).get("day"), (doc or {}).get("by")),
       (200, True, False, "LG", F["today"], "Тест"))
    код, отв = await зови(fr.handle_entry_add, "POST", o["sentAddShot"])
    doc = await db.fin_entry_get(отв.get("id") or "")
    eq("запись формы со снимком: принята, кадр лёг, отметки нет",
       (код, (doc or {}).get("photo"), "no_receipt" in (doc or {}), await db.expense_photo("fin:" + (отв.get("id") or "-")) == base64.b64decode(FF.КАДР)),
       (200, True, False, True))
    код, отв = await зови(fr.handle_entry_add, "POST", o["sentPayNo"])
    doc = await db.fin_entry_get(отв.get("id") or "")
    eq("«Оплатил» рента с «Чека нет»: принята, отметка в записи",
       (код, (doc or {}).get("no_receipt"), (doc or {}).get("line"), (doc or {}).get("amount")), (200, True, "LC", 6000))
    # чек к записи: страница слала его к расходу, которому заготовка уже приложила чек, — шлём то же к расходу с «чека нет»
    код, отв = await зови(fr.handle_entry_photo_set, "POST", {**o["sentAttach"], "id": F["ids"]["no"]})
    doc = await db.fin_entry_get(F["ids"]["no"])
    eq("чек из «Истории»: принят, кадр — тот, что сняла страница, миниатюра сохранена, отметка снята",
       (код, doc.get("photo"), "no_receipt" in doc, doc.get("photo_by"),
        await db.expense_photo("fin:" + F["ids"]["no"]) == base64.b64decode(FF.КАДР),
        ((await db._db.expense_photos.find_one({"_id": "fin:" + F["ids"]["no"]})) or {}).get("thumb")),
       (200, True, False, "Тест", True, "data:image/jpeg;base64,МИНИA"))
    код, отв = await зови(fr.handle_entry_photo_set, "POST", o["sentAttach"])
    eq("тот же запрос к расходу, где чек уже есть, — 409 has_photo (страница скажет «Чек уже добавлен»)", (код, отв.get("error")), (409, "has_photo"))
    # «Чека нет» из «Истории»: страница слала его к расходу a — шлём то же к расходу c, которого заготовка не трогала
    код, отв = await зови(fr.handle_entry_no_receipt, "POST", {**o["sentMarkOn"], "id": F["ids"]["c"]})
    doc = await db.fin_entry_get(F["ids"]["c"])
    eq("«Чека нет» из «Истории»: принято, отметка в записи, подписана именем со страницы; в строке книги ответа она есть",
       (код, doc.get("no_receipt"), doc.get("no_receipt_by"), строка(отв["book"], F["ids"]["c"])["no_receipt"]), (200, True, "Тест", True))
    код, отв = await зови(fr.handle_entry_no_receipt, "POST", {**o["sentMarkOff"], "id": F["ids"]["c"]})
    eq("снятие из «Истории»: принято, отметки и её полей в записи нет",
       (код, sorted(k for k in (await db.fin_entry_get(F["ids"]["c"])) if k.startswith("no_receipt"))), (200, []))
    код, отв = await зови(fr.handle_entry_no_receipt, "POST", {**o["sentMarkOn"], "id": F["ids"]["photo"]})
    eq("тот же запрос к расходу с чеком — 409 has_photo (страница скажет «Чек уже добавлен»)", (код, отв.get("error")), (409, "has_photo"))


async def main():
    await сервер()
    db, fr, F = await заготовка()
    o = приложение(F)
    if o:
        await обратно(db, fr, F, o)


if __name__ == "__main__":
    asyncio.run(main())
    print("\n" + ("ВСЁ СОШЛОСЬ" if not FAIL else f"НЕ СОШЛОСЬ: {len(FAIL)}"))
    for f in FAIL:
        print("  ·", f)
    sys.exit(1 if FAIL else 0)
