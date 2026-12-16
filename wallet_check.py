"""Сверка кошелька: наши записи криптой против отчёта его держателя.

Владелец, 16 дек 2026: «почему когда я заполняю rp-, мне не предлагаются опции,
откуда это списывать, из наличных или из крипты… вот как ты прибавляешь,
допустим, заказы… мы загружаем отчет и смотрим, сколько по факту поступило на
кошелек, и видим разницу… можно к этой цифре добавить еще вторым значением,
типа поступило на кошелек, потратил или там расход, там rp-… и потом, когда
загружается отчет, смотреть, совпадает ли… нужно сделать все максимально
понятно и максимально правильно… от и до, на всех этапах».

Что здесь.
  • units — записи книги, которые уносят крипту с кошелька: РП− «криптой»,
    вывод в наличные («Доп. РП+ из крипты», со всей комиссией) и забранное из
    ЧП криптой. Депозит, выделенный из расхода, складывается с ним обратно:
    с кошелька они ушли одним переводом. Перевод крипты между РП и ЧП с
    кошелька ничего не уносит.
  • pairs — какая запись какой строке отчёта соответствует. Связь, записанная
    у строки (entry:<id> — запись создал отчёт, dup:<id> — её внёс человек),
    главнее; остальное сводится по сумме и дню, один к одному, ближайшие
    первыми. День у записи и у строки бывает разным (расход вносят через
    день-три), поэтому смотрим неделю в обе стороны: до 16 дек 2026 смотрели
    только тот же день, и 15 дек отчёт завёл второй раз три расхода, внесённые
    рукой другим днём, — крипта РП ушла в минус, и «чем платили» страница
    спрашивать перестала.
  • heal — запись из отчёта, у которой есть такая же, внесённая человеком:
    остаётся запись человека, строка отчёта ссылается на неё.
  • twins / absorb — то же в обратном порядке: расход вносят рукой, а он уже
    пришёл отчётом. Сам сервер не решает — страница спрашивает «это он?».
  • release — запись человека убрали или сказали «платили наличными»: строка
    отчёта снова сама по себе, а запись, которую она создавала, возвращается.
  • lookalikes — расход РП−, у которого не спросили, чем платили, а такая же
    сумма в эти дни стоит в отчёте: платили криптой.
  • standing — остаток на кошельке сейчас: отчёт, приход после него и наши
    записи, которых в нём ещё нет (его же число — «Остаток по отчёту»).
  • recon — сама сверка за месяц: было + поступило − потратили = осталось, у
    приложения и у кошелька, и из чего сложилась разница.
"""
import logging
import secrets
from datetime import date, datetime, timedelta, timezone

import db
import bizday

log = logging.getLogger("wallet_check")

WINDOW = 7            # дней между днём записи и днём строки отчёта
NEAR = 1.0            # «та же сумма», AED (у мелких сумм — двадцатая часть)
# Перевод криптой стоит комиссии сети: внесли 500, с кошелька ушло 503,50.
FEE_DAYS, FEE_FROM, FEE_AED, FEE_PART = 2, 100.0, 4.0, 0.01
LOOK_DAYS = 2         # расход без ответа «чем платили» и строка отчёта
BACK = 31             # на сколько дней раньше нужного читаем строки отчёта
EPS = 0.005


def _r(v) -> float:
    return round(float(v or 0) + 0.0, 2)


def _ms(v) -> int:
    """Время записи в миллисекундах; без пояса — UTC (так его отдаёт база)."""
    if not isinstance(v, datetime):
        return 0
    return int((v if v.tzinfo else v.replace(tzinfo=timezone.utc)).timestamp() * 1000)


def _ord(day) -> int:
    try:
        return date.fromisoformat(str(day or "")[:10]).toordinal()
    except ValueError:
        return 0


def shift(day: str, n: int) -> str:
    return (date.fromisoformat(day) + timedelta(days=n)).isoformat()


def out_aed(r: dict) -> float:
    """Сколько строка отчёта унесла с кошелька (ноль — ничего не унесла)."""
    return max(0.0, -float(r.get("aed") or 0))


# ── Наши записи ─────────────────────────────────────────────────────────────
def gone(e: dict) -> float:
    """Сколько запись унесла с кошелька, в наших дирхамах. Расход — без части,
    покрытой депозитом, который уже лежал у контрагента; вывод в наличные —
    вместе со всей комиссией (наша половина стоит ещё и строкой РП− с fee_of:
    второй раз её не считаем)."""
    a = float(e.get("amount") or 0)
    if e.get("book") == "rp" and e.get("pay") == "crypto" and not e.get("fee_of"):
        import crypto_book
        return crypto_book._spent(e)
    if e.get("book") == "in" and e.get("src") == "crypto":
        return a + float(e.get("fee") or 0)
    if e.get("book") == "np" and e.get("pay") == "crypto":
        return a
    return 0.0


def _alts(book: str, amt: float, amount: float, fee: float) -> set:
    """Какой суммой вывод мог лечь в отчёт: со всей комиссией, без неё, с
    нашей половиной. У расхода сумма одна."""
    return {_r(amt), _r(amount), _r(amount + fee / 2)} if book == "in" and fee else {_r(amt)}


def units(entries: list) -> list:
    """Записи книги → траты кошелька: [{id, ids, e, n, book, day, amt, alts,
    at, wal, chk}]. Части одного расхода (split_of) — одна трата."""
    по_id = {str(e.get("_id")): e for e in entries}

    def корень(e: dict) -> str:
        было = set()
        while e.get("split_of") and str(e["split_of"]) not in было:
            выше = str(e["split_of"])
            было.add(выше)
            if выше not in по_id:
                return выше                       # сам расход убрали, депозит остался
            e = по_id[выше]
        return str(e.get("_id"))

    группы: dict = {}
    for e in entries:
        if gone(e) > EPS:
            группы.setdefault(корень(e), []).append(e)
    out = []
    for k, части in группы.items():
        e = next((x for x in части if str(x.get("_id")) == k), части[0])
        amt = _r(sum(gone(x) for x in части))
        out.append({"id": str(e.get("_id")), "ids": {k} | {str(x.get("_id")) for x in части}, "e": e, "n": len(части),
                    "book": e.get("book") or "rp", "day": str(e.get("day") or ""), "amt": amt,
                    "alts": _alts(e.get("book") or "", amt, float(e.get("amount") or 0), float(e.get("fee") or 0)),
                    "at": _ms(e.get("at")), "wal": next((str(x["wal"]) for x in части if x.get("wal")), ""),
                    # строки отчёта, про которые человек сказал «это другой расход»
                    "chk": {str(x) for x in (e.get("chk") or [])}})
    return out


# ── Кто чему соответствует ──────────────────────────────────────────────────
def _near(aed: float) -> float:
    return min(NEAR, max(0.05, aed * 0.05)) + EPS


def fit(r: dict, u: dict):
    """Похожа ли запись на строку отчёта: (чем меньше, тем ближе) или None.
    Первое число — насколько уверенно: 0 — та же сумма и тот же вид (снятие
    наличных — вывод, трата — расход), 1 — та же сумма другим видом (вывод
    внесли расходом), 2 — сумма разошлась на комиссию перевода."""
    aed = out_aed(r)
    дней = abs(_ord(r.get("day")) - _ord(u["day"]))
    мимо = min(abs(aed - x) for x in u["alts"])
    свой = u["book"] == "np" or (r.get("kind") == "cash") == (u["book"] == "in")
    if дней <= WINDOW and мимо <= _near(aed):
        return 0 if свой else 1, дней, _r(мимо)
    if свой and дней <= FEE_DAYS and aed >= FEE_FROM and мимо <= max(FEE_AED, aed * FEE_PART) + EPS:
        return 2, дней, _r(мимо)
    return None


def _greedy(cand: list) -> list:
    """Ближайшие первыми, каждый по одному разу: [(мера, левый, правый, …)]."""
    слева, справа, out = set(), set(), []
    for c in sorted(cand, key=lambda x: x[0]):
        if c[1] in слева or c[2] in справа:
            continue
        слева.add(c[1]); справа.add(c[2]); out.append(c)
    return out


def pairs(rows: list, us: list) -> tuple:
    """({ключ строки: трата}, {id траты: строка}) — один к одному."""
    по_id = {i: u for u in us for i in u["ids"]}
    по_ключу = {u["wal"]: u for u in us if u["wal"]}
    строки, записи = {}, {}
    for r in rows:
        b = str(r.get("book") or "")
        u = по_id.get(b.split(":", 1)[1]) if b.startswith(("entry:", "dup:")) else None
        u = u or по_ключу.get(r["_id"])
        if u and u["id"] not in записи:
            строки[r["_id"]], записи[u["id"]] = u, r
    cand = []
    for r in rows:
        if r["_id"] in строки or out_aed(r) <= EPS:
            continue
        for u in us:
            if u["wal"] or u["id"] in записи or r["_id"] in u["chk"]:
                continue
            f = fit(r, u)
            if f:
                cand.append(((*f, abs(int(r.get("ts") or 0) - u["at"]), r["_id"], u["id"]), r["_id"], u["id"], r, u))
    for _, _, _, r, u in _greedy(cand):
        строки[r["_id"]], записи[u["id"]] = u, r
    return строки, записи


async def load(day: str) -> tuple:
    """Строки отчёта (с запасом назад) и все наши траты кошелька."""
    return await db.wallet_ledger_since(shift(day, -BACK)), units(await db.fin_entries_crypto())


# ── Одна и та же трата дважды ───────────────────────────────────────────────
def _from_report(rows: list, us: list) -> list:
    """Записи, которые завёл отчёт и которые никто не делил: [(строка, трата)]."""
    по_ключу = {r["_id"]: r for r in rows}
    out = []
    for u in us:
        r = по_ключу.get(u["wal"]) if u["wal"] else None
        if r and u["n"] == 1 and str(r.get("book") or "") == "entry:" + u["id"]:
            out.append((r, u))
    return out


async def twins(book: str, day: str, amount: float, fee: float = 0.0) -> list:
    """Расход криптой вносят рукой, а он, может быть, уже пришёл отчётом:
    похожие записи из отчёта, ближайшие первыми — [{id, key, day, ts, amount,
    desc, cash}]."""
    import wallet_ledger
    if not await wallet_ledger.book_enabled():
        return []
    rows, us = await load(day)
    new = {"book": book, "day": day, "alts": _alts(book, amount + (fee if book == "in" else 0), amount, fee)}
    cand = []
    for r, u in _from_report(rows, us):
        f = fit(r, new)
        if f:
            cand.append(((*f, -int(r.get("ts") or 0)), r, u))
    return [{"id": u["id"], "key": r["_id"], "day": r.get("day") or "", "ts": int(r.get("ts") or 0),
             "amount": _r(out_aed(r)), "desc": r.get("desc") or r.get("op") or "", "cash": r.get("kind") == "cash"}
            for _, r, u in sorted(cand, key=lambda x: x[0])]


async def absorb(auto_id: str, hand: dict) -> bool:
    """Запись из отчёта и запись человека — одна трата: остаётся запись
    человека, строка отчёта ссылается на неё. Прежняя лежит у строки (was) и
    вернётся, если запись человека уберут. Чек, приложенный к записи из
    отчёта, переходит к записи человека, если у той своего нет."""
    auto = await db.fin_entry_get(auto_id)
    if not auto or not auto.get("wal"):
        return False
    hid = str(hand["_id"])
    if auto.get("photo") and not hand.get("photo"):
        чек = await db.expense_photo_take("fin:" + auto_id)
        if чек:
            await db.expense_photo_back({**чек, "_id": "fin:" + hid})
            await db.fin_entry_set(hid, {"photo": True, "photo_tag": secrets.token_hex(4), "photo_from": auto_id})
            await db.fin_entry_unset(hid, ["no_receipt", "no_receipt_by", "no_receipt_at"])
    await db.fin_entry_del(auto_id)
    await db.wallet_ledger_set(str(auto["wal"]), {"book": "dup:" + hid, "line": hand.get("line") or "",
                                                  "guessed": True, "was": auto})
    await _touch(auto, hand)
    log.info(f"[check] {auto.get('day')} {auto.get('amount')} из отчёта — та же трата, что внесена рукой "
             f"{hand.get('day')} {hand.get('amount')}: осталась одна запись")
    return True


async def release(e: dict) -> None:
    """Запись человека убрали или сказали, что платили наличными, — строка
    отчёта больше на неё не ссылается: запись, которую строка создавала,
    возвращается как была; не создавала — строка ждёт следующей загрузки. Убрали
    запись, которую завёл сам отчёт, — строка помнит, что её убрал человек."""
    ids = {str(e.get("_id")), str(e.get("split_of") or "") or str(e.get("_id"))}
    остались = [x for x in await db.fin_entries_crypto()
                if str(x.get("_id")) != str(e.get("_id"))
                and (str(x.get("_id")) in ids or str(x.get("split_of") or "") in ids)]
    if остались:
        return                                    # депозит, выделенный из этого расхода, ещё в книге
    if e.get("wal"):
        await db.wallet_ledger_set(str(e["wal"]), {"book": "removed"})
        return
    for i in ids:
        for r in await db.wallet_ledger_linked(i):
            was = r.get("was") or {}
            if was.get("_id") and not await db.fin_entry_get(str(was["_id"])):
                if was.get("photo"):
                    чек = await db.expense_photo_take("fin:" + i) if e.get("photo_from") == was["_id"] else None
                    if чек:
                        await db.expense_photo_back({**чек, "_id": "fin:" + str(was["_id"])})
                    else:
                        was = {**was, "photo": False}
                await db.fin_entry_add(was)
                await db.wallet_ledger_set(r["_id"], {"book": "entry:" + str(was["_id"]), "line": was.get("line") or "",
                                                      "guessed": was.get("wal_guess") is not False})
                await _touch(was)
                log.info(f"[check] запись из отчёта вернулась: {was.get('day')} {was.get('amount')}")
            else:
                await db.wallet_ledger_set(r["_id"], {"book": ""})
            await db.wallet_ledger_unset(r["_id"], ["was"])


async def _touch(*entries) -> None:
    import finance_routes
    for m in {str(e.get("day") or "")[:7] for e in entries if e.get("day")}:
        await finance_routes._touch(m)


async def heal() -> list:
    """Записи из отчёта, у которых уже есть такая же, внесённая человеком, —
    убрать, строку отчёта привязать к записи человека. Только та же сумма в
    пределах недели, только не тронутые руками записи (без статьи от человека
    и без чека) и только там, где человек не сказал «это другой расход».
    Под finance_routes._CR_LOCK у того, кто зовёт. → что слилось."""
    import crypto_book
    import wallet_ledger
    if not await wallet_ledger.book_enabled():
        return []
    rows, us = await load(await crypto_book.start())
    _, записи = pairs(rows, us)
    наши = [u for u in us if not u["wal"] and u["id"] not in записи]
    cand = []
    for r, a in _from_report(rows, us):
        if a["e"].get("by_line") or a["e"].get("photo"):
            continue
        for u in наши:
            f = None if r["_id"] in u["chk"] else fit(r, u)
            if f and f[0] < 2:
                cand.append(((*f, abs(int(r.get("ts") or 0) - u["at"]), r["_id"], u["id"]), r["_id"], u["id"], r, a, u))
    out = []
    for _, _, _, r, a, u in _greedy(cand):
        if await absorb(a["id"], u["e"]):
            out.append({"key": r["_id"], "day": r.get("day") or "", "amount": _r(out_aed(r)),
                        "desc": r.get("desc") or r.get("op") or "", "hand_day": u["day"], "cash": r.get("kind") == "cash"})
    return out


async def lookalikes(rows: list, sd: str) -> dict:
    """{ключ строки: расход РП−}: траты из отчёта, у которых в книге стоит та же
    сумма в эти же дни, а чем платили — не спросили (поля pay нет: записи,
    сделанные, пока страница молча писала «наличными»). Расход, у которого
    человек ответил «наличными», не трогаем."""
    rows = [r for r in rows if r.get("kind") in ("out", "sim") and out_aed(r) > EPS]
    if not rows:
        return {}
    import crypto_book
    дни = sorted(str(r.get("day") or "") for r in rows)
    es = await db.fin_entries_where({"book": "rp", "pay": {"$exists": False},
                                     "day": {"$gte": max(sd, shift(дни[0], -LOOK_DAYS)), "$lte": shift(дни[-1], LOOK_DAYS)}})
    cand = []
    for e in es:
        if e.get("wal") or e.get("fee_of") or e.get("split_of"):
            continue
        for r in rows:
            дней = abs(_ord(r.get("day")) - _ord(e.get("day")))
            мимо = abs(out_aed(r) - crypto_book._spent(e))
            if дней <= LOOK_DAYS and мимо <= _near(out_aed(r)):
                cand.append(((дней, _r(мимо), abs(int(r.get("ts") or 0) - _ms(e.get("at"))), r["_id"], str(e["_id"])),
                             r["_id"], str(e["_id"]), e))
    return {k: e for _, k, _, e in _greedy(cand)}


# ── Остаток и сверка ────────────────────────────────────────────────────────
def after(u: dict, ts0: int, day0: str) -> bool:
    """Запись сделана после последней строки отчёта — в нём её ещё нет."""
    return u["day"] > day0 or (u["day"] == day0 and u["at"] > ts0)


async def standing(entries: list | None = None, day: str = "") -> dict | None:
    """Что на кошельке сейчас: остаток по отчёту + пришло по сети после него −
    наши траты, которых в нём ещё нет. None — отчёта не загружали (или он в
    книгу не идёт). day — с какого дня нужны строки отчёта (по умолчанию —
    вокруг последней)."""
    import crypto_book
    import wallet_ledger
    bal = await wallet_ledger.report_balance(for_book=True)
    if not bal or bal.get("aed") is None:
        return None
    ts0, day0 = int(bal["ts"] or 0), str(bal.get("day") or "")
    rows = await db.wallet_ledger_since(shift(min(day or day0, day0), -BACK))
    us = units(await db.fin_entries_crypto() if entries is None else entries)
    строки, записи = pairs(rows, us)
    # Пришло по сети после отчёта: переводы, которых в отчёте нет (сошедшиеся
    # с его строками уже сидят в остатке).
    k = crypto_book.rate()
    свои = await db.wallet_ledger_txids()
    приход = [(int(m.get("ts") or 0), float(m.get("usdt") or 0) * k) for m in await db.crypto_moves("in")
              if int(m.get("ts") or 0) > ts0 - 60_000 and m.get("txid") not in свои]
    после = [u for u in us if not u["wal"] and u["id"] not in записи and after(u, ts0, day0)]
    inflow, spent = _r(sum(v for _, v in приход)), _r(sum(u["amt"] for u in после))
    return {"aed": _r(bal["aed"]), "ts": ts0, "day": day0, "rows": rows, "units": us, "by_row": строки, "by_unit": записи,
            "inflow": приход, "after": после, "inflow_after": inflow, "spent_after": spent,
            "total": _r(float(bal["aed"]) + inflow - spent)}


KIND_T = {"salary": "Зарплата", "advance": "Аванс", "loan": "Долг"}


async def _names(us: list) -> dict:
    """{id записи: за что} — статья, а нет её — вид записи."""
    статьи: dict = {}
    for m in {u["day"][:7] for u in us if u["day"]}:
        try:
            for ln in await db.fin_budget_get(m):
                статьи[str(ln.get("_id"))] = ln.get("name") or ""
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[check] статьи {m}: {e}")
    return {u["id"]: ("Вывод в наличные" if u["book"] == "in" else "Забрали из ЧП" if u["book"] == "np"
                      else статьи.get(str(u["e"].get("line") or "")) or KIND_T.get(u["e"].get("kind") or "") or "Вне статей")
            for u in us}


async def recon(month: str = "") -> dict:
    """Сверка за месяц (с первого дня учёта, если учёт начат в нём).

    Приложение: было + заказы криптой + пополнения − траты криптой по книге.
    Кошелёк: было + пришло от клиентов + пополнения − траты по отчёту; после
    последней строки отчёта — то, что видно по сети, и наши записи. «Было» — с
    кошелька у обоих: сверяется движение. Трата, найденная в отчёте, стоит днём
    отчёта — и у нас тоже, иначе расход, внесённый через три дня, дал бы
    разницу в двух днях. Пополнения и возвраты держателя есть только в отчёте —
    они одинаковы с обеих сторон; так же — траты, про которые сказано «не наш
    расход» (skip): с кошелька ушли, в книгу не идут.

    Разница трат раскладывается по записям без остатка: no_report — внесли, а в
    отчёте нет; no_book — есть в отчёте, а в книге нет; other — сумма другая.
    Пустой ответ — отчёта не было или месяц до начала учёта."""
    import crypto_book
    import finance_routes
    import wallet_ledger
    сегодня = finance_routes._biz_day()
    дни_м = finance_routes._month_days(month or сегодня[:7])
    sd = await crypto_book.start()
    с, по = max(дни_м[0], sd), min(дни_м[-1], сегодня)
    if с > по:
        return {}
    st = await standing(day=с)
    if not st:
        return {}
    сейчас = дни_м[0] <= сегодня <= дни_м[-1]
    свой = lambda d: bool(d) and d >= с and (сейчас or d <= по)

    async def на_утро(day: str) -> float:
        t = crypto_book._since_ms(day)
        if t > st["ts"]:
            return _r(st["aed"] + sum(v for ts, v in st["inflow"] if ts < t)
                      - sum(u["amt"] for u in st["after"] if u["day"] < day))
        до = await db.wallet_ledger_tail(t)
        if до:
            return _r(wallet_ledger.last_of(до)["balance"])
        первая = await db.wallet_ledger_first()
        return _r(float(первая["balance"]) - float(первая.get("aed") or 0)) if первая else 0.0

    было = await на_утро(с)
    осталось = st["total"] if сейчас else await на_утро(shift(по, 1))
    по_дням: dict = {}

    def put(day: str, поле: str, v: float) -> None:
        x = по_дням.setdefault(day, {"day": day, "in_app": 0.0, "in_wal": 0.0, "out_app": 0.0, "out_wal": 0.0})
        x[поле] += v

    for d, v in (await crypto_book.orders_by_day(с)).items():
        if свой(d):
            put(d, "in_app", v)
    пополнения, не_наши = 0.0, 0.0
    нет_в_книге, другая = [], []
    for r in st["rows"]:
        d, aed = str(r.get("day") or ""), float(r.get("aed") or 0)
        if not свой(d):
            continue
        if aed > 0:
            if r.get("kind") == "in":
                put(d, "in_wal", aed)
            else:
                пополнения += aed
            continue
        if out_aed(r) <= EPS:
            continue
        u = st["by_row"].get(r["_id"])
        if not u and r.get("book") == "skip":
            не_наши += -aed
            continue
        put(d, "out_wal", -aed)
        if not u:
            нет_в_книге.append(r)
            continue
        put(d, "out_app", u["amt"])
        if abs(-aed - u["amt"]) >= 0.01:
            другая.append((r, u))
    for ts, v in st["inflow"]:
        d = bizday.biz_day(datetime.fromtimestamp(ts / 1000, timezone.utc))
        if свой(d):
            put(d, "in_wal", v)
    после = {u["id"] for u in st["after"]}
    нет_в_отчёте = []
    for u in st["units"]:
        if u["id"] in st["by_unit"] or not свой(u["day"]):
            continue
        put(u["day"], "out_app", u["amt"])
        if u["id"] in после:
            put(u["day"], "out_wal", u["amt"])
        else:
            нет_в_отчёте.append(u)
    дни = [{k: (_r(v) if isinstance(v, float) else v) for k, v in по_дням[d].items()} for d in sorted(по_дням, reverse=True)]
    сумма = lambda поле: _r(sum(x[поле] for x in дни))
    in_app, in_wal, out_app, out_wal = (сумма(k) for k in ("in_app", "in_wal", "out_app", "out_wal"))
    пополнения, не_наши = _r(пополнения), _r(не_наши)
    # Отчёт не сошёлся сам с собой: остаток изменился без строки.
    без_строки = _r(осталось - (было + in_wal + пополнения - не_наши - out_wal))
    должно = _r(было + in_app + пополнения - не_наши - out_app)
    имена = await _names(нет_в_отчёте + [u for _, u in другая])
    запись = lambda u: {"id": u["id"], "day": u["day"], "amount": u["amt"], "t": имена.get(u["id"], ""),
                        "comment": u["e"].get("comment") or "", "who": u["e"].get("who") or "", "book": u["book"]}
    строка = lambda r: {"key": r["_id"], "day": r.get("day") or "", "ts": int(r.get("ts") or 0), "amount": _r(out_aed(r)),
                        "desc": r.get("desc") or r.get("op") or "", "cash": r.get("kind") == "cash",
                        # внести можно трату; возвраты и пополнения решает человек
                        "can": r.get("kind") in ("cash", "sim", "out")}
    return {"month": дни_м[0][:7], "from": с, "to": по, "now": сейчас, "ts": st["ts"],
            "open": было, "extra": пополнения, "skip": не_наши, "gap": без_строки if abs(без_строки) >= 0.01 else 0.0,
            "in": {"app": in_app, "wal": in_wal, "diff": _r(in_wal - in_app)},
            "out": {"app": out_app, "wal": out_wal, "diff": _r(out_wal - out_app)},
            "rest": {"app": должно, "wal": осталось, "diff": _r(осталось - должно)},
            "ok": abs(_r(осталось - должно)) < 1 and abs(_r(in_wal - in_app)) < 1 and abs(_r(out_wal - out_app)) < 1,
            "no_report": [запись(u) for u in sorted(нет_в_отчёте, key=lambda u: (u["day"], u["at"]), reverse=True)],
            "no_book": [строка(r) for r in sorted(нет_в_книге, key=lambda r: int(r.get("ts") or 0), reverse=True)],
            "other": [{**запись(u), "key": r["_id"], "row_day": r.get("day") or "", "wal": _r(out_aed(r)),
                       "diff": _r(out_aed(r) - u["amt"])} for r, u in sorted(другая, key=lambda x: int(x[0].get("ts") or 0), reverse=True)],
            "days": дни}
