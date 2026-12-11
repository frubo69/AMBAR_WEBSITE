"""Книга крипты: сколько крипты пришло, сколько из неё свободно и сколько лежит
на счету РП.

Владелец, 2 окт 2026: «в ежедневном распределении РП+ сначала считай, сколько у
нас криптой пришло на кошелёк, потом — сколько надо докинуть из налички… в РП−
надо учитывать, чем платили: наличными — вычитаем из наличных, криптой — из
крипты… главное — правильный, логичный подсчёт».

Все суммы — в дирхамах, НАШИХ: USDT × курс, по которому платил клиент (3.5);
разница до рынка — посредника (wallet_routes._rate).

Два счёта:

  свободная крипта = открытие + пришло на кошелёк − распределено в РП+
                     − выведено в наличные из свободной;
  крипта РП        = распределено в РП+ − оплачено из РП криптой
                     − переведено из крипты РП в наличные РП.

Приход считаем по переводам, а не по остатку кошелька. Остаток падает в ту
секунду, когда посредник вывел деньги, а запись в книге появляется позже —
считай мы от остатка, свободная крипта уходила бы в минус на каждом выводе.
Переводы копятся в `crypto_moves` и только дописываются: книга не зависит от
того, отвечает ли сеть в минуту расчёта и сколько истории она отдаёт.

Что двигает счёт РП (всё лежит в обычной книге финансов, своей копии нет):
  • fin_days.collected_cr подтверждённого дня      → +
  • fin_entries book=rp, pay=crypto                → −
  • fin_entries book=in, src=crypto: cr_rp         → − (и столько же в наличные РП)
  • тот же вывод: fee_free                         → + (см. комиссию ниже)
Свободную: тот же collected_cr (−), cr_free вывода (−) и fee_free (−).

Комиссия вывода (владелец, 2 окт 2026: «вывели столько-то наличных, но в USDT
нам отняли комиссию — чтобы было объяснимо, куда деньги ушли лишние; 50% на
посреднике, 50% на нас»). Наличных пришло N, а крипты ушло N + наша половина
комиссии. Половина — расход РП «криптой» (обычная запись РП− с pay=crypto,
связанная с выводом). Берётся она, как и сам вывод, сперва из свободной крипты:
эта часть (fee_free) в ту же секунду ложится на счёт РП и тут же им тратится —
так расход целиком виден в РП−, а счёт РП уменьшается только на то, что взяли
с него самого.

Правило времени: счёт РП не уходит в минус НИ В ОДИН день. Расход криптой днём
D проходит, только если на конец D и каждого следующего дня в РП хватает.

Отчёт владельца кошелька (12 окт 2026, wallet_ledger). Кошелёк — счёт на бирже:
в сети видны лишь переводы на адрес, а траты с баланса биржи и сам остаток —
нет. Поэтому, как только отчёт загружен, остаток берём из него:

  на счёте по книге = остаток по отчёту (последняя строка с «Баланс после»)
                      + пришло по сети после неё (переводы, не вошедшие в отчёт)
                      − потрачено после неё по нашим записям (РП− криптой,
                        выводы в наличные — те, что не из самого отчёта);
  свободная         = на счёте по книге − счёт РП.

Расходы из отчёта ложатся в книгу записями РП− «криптой» с cr_free: крипта
пришла на счёт РП из свободной (cr_in) и тем же днём ушла (exp) — счёт РП не
меняется, статья получает факт. До отчёта — как раньше, по сети и открытию.

Свободная крипта — по заказам и по дням (владелец, 11 дек 2026: «пусть сейчас
считает крипту не по загруженным отчётам, сделаем гораздо проще: вот сколько
по заказам поступило, где у нас же пишет крипта 11350, вот пусть это и
распределяет ровным счётом. Если 9-го поступило 11350, распределил 8к — у
меня осталось 3350, на след. день капнуло ещё 7, я распределил 8к — осталось
на 11 число… и т. д.»). Всё, что выше сказано о приходе по переводам, об
открытии и об отчёте, теперь относится только к числу «на кошельке» (экран
кошелька); свободную («к распределению») ни сеть, ни отчёт больше не двигают:

  остаток дня = остаток прошлого дня + крипта этого дня по заказам
                − положено в РП+ криптой подтверждённого дня
                − выведено тем же днём в наличные из свободной, взято из неё
                  на комиссию вывода и на расходы из отчёта кошелька.

Крипта дня по заказам — то же число, что «Крипта» дня в книге финансов
(cash_math.book_crypto считает и там, и здесь); первый день — start(). Взять
из свободной днём D можно не больше остатка на конец D и каждого дня после
него (free_at): пришедшее позже D в него не входит, и ни один день в минус не
уходит. Что предложить ждущему дню — решает finance_routes.build.
"""
import logging
import time
from datetime import datetime, timezone

import db

log = logging.getLogger("crypto_book")

START_DAY = "2026-10-01"     # первый день, в чьё распределение идёт крипта (нижняя планка)


async def start() -> str:
    """Действующий первый день книги крипты: не раньше START_DAY и не раньше
    дня старта учёта (fin_start). Чистый старт (владелец, 14 окт 2026): всё,
    что пришло на кошелёк до него, — «до учёта», в РП+ не предлагается."""
    import fin_start
    return max(START_DAY, await fin_start.get() or "")


def start_cached() -> str:
    import fin_start
    return max(START_DAY, fin_start.cached() or "")


def _since_ms(day: str) -> int:
    """Начало учётного дня в миллисекундах — граница для переводов сети."""
    import bizday
    return int(bizday.day_start(day).timestamp() * 1000)


async def open_rp(sd: str) -> float:
    """Крипта на счету РП на утро дня старта (владелец, 15 окт 2026: остаток у
    держателя по его отчёту — деньги фонда, в РП+ заново не предлагаются).
    Вписывается в открытие месяца старта полем rp_cr_open; без дня старта — 0."""
    import fin_start
    if not fin_start.cached() and not await fin_start.get():
        return 0.0
    try:
        doc = await db.fin_month_get(sd[:7])
    except Exception:                                        # noqa: BLE001
        return 0.0
    return _r((doc or {}).get("rp_cr_open"))
KEY = "crypto_book"
EPS = 0.005
OVERLAP_MS = 6 * 3600 * 1000  # насколько назад перечитываем сеть при сверке
FEE_OURS = 0.5                # наша доля комиссии вывода; вторая половина — посредника
# Что лежит на кошельках по последнему чтению сети (USDT): предложение в РП+
# не должно быть больше того, что есть на самом деле (владелец, 3 окт 2026:
# «показатель должен совпадать с фактическим в крипте»). Читается в sync().
_BAL: dict = {"usdt": None, "at": 0.0}


def _r(v) -> float:
    return round(float(v or 0) + 0.0, 2)


def rate() -> float:
    import wallet_routes
    return wallet_routes._rate()


async def addresses() -> list:
    import wallet_routes
    return [a for a in [wallet_routes.TRON_RECEIVE_ADDRESS] + await wallet_routes.old_addresses() if a]


async def cfg() -> dict | None:
    c = await db.setting_get(KEY)
    return c if c and c.get("start_ts") else None


async def init() -> dict | None:
    """Завести книгу: открытие = то, что лежит на кошельках сейчас; приход
    считается с этой минуты. None — сеть не ответила, попробуем в другой раз:
    открытие «наугад» испортило бы весь дальнейший счёт."""
    c = await cfg()
    if c:
        return c
    import tron
    адреса = await addresses()
    if not адреса:
        return None
    до = int(time.time() * 1000)
    usdt = 0.0
    for a in адреса:
        b = await tron.get_balance(a)
        if b is None:
            log.warning("[crypto] книга не заведена: сеть не ответила по балансу")
            return None
        usdt += float(b.get("usdt") or 0)
    после = int(time.time() * 1000)
    k = rate()
    c = {"start_ts": после, "read_from": до, "open_usdt": round(usdt, 6),
         "open_aed": _r(usdt * k), "rate": k, "at": datetime.now(timezone.utc)}
    await db.setting_set(KEY, c)
    log.info(f"[crypto] книга заведена: открытие {c['open_usdt']} USDT = {c['open_aed']} AED "
             f"по {k}, приход считаем с {после}")
    return c


async def sync() -> dict:
    """Дочитать из сети новые переводы и дописать их в книгу. Сеть молчит —
    ничего не теряем: книга остаётся прежней, дочитаем в следующий раз."""
    c = await init()
    if not c:
        return {"ok": False, "new": 0}
    import tron
    адреса = await addresses()
    свои = set(адреса)
    было = await db.crypto_moves()
    с = max(int(c["start_ts"]), max((int(m.get("ts") or 0) for m in было), default=0) - OVERLAP_MS)
    k = rate()
    новых, ок = 0, True
    for a in адреса:
        переводы = await tron.get_transfers(a, min_ts=с)
        if переводы is None:
            ок = False
            continue
        for t in переводы:
            if int(t.get("ts") or 0) < int(c["start_ts"]) or not t.get("txid"):
                # Перевод в ту секунду, когда читали остаток для открытия: он
                # мог и не попасть в остаток. Сам не решаю — говорю в журнал.
                if int(c.get("read_from") or 0) <= int(t.get("ts") or 0) < int(c["start_ts"]) \
                        and (t.get("peer") or "") not in свои:
                    log.warning(f"[crypto] перевод {str(t.get('txid'))[:12]}… на {t.get('amount')} USDT пришёлся "
                                f"на секунду открытия книги — проверить руками, вошёл ли он в открытие")
                continue
            if (t.get("peer") or "") in свои:
                continue                         # между своими кошельками — не приход и не уход
            куда = "in" if t.get("in") else "out"
            usdt = float(t.get("amount") or 0)
            if usdt <= 0:
                continue
            doc = {"_id": f"{t['txid']}:{куда}:{a[-6:]}:{usdt}", "txid": t["txid"], "dir": куда,
                   "usdt": usdt, "aed": _r(usdt * k), "rate": k, "ts": int(t["ts"]),
                   "wallet": a, "at": datetime.now(timezone.utc)}
            if await db.crypto_move_add(doc):
                новых += 1
                log.info(f"[crypto] {'пришло' if куда == 'in' else 'ушло'} {usdt} USDT = {doc['aed']} AED "
                         f"· {t['txid'][:12]}…")
    # Остаток кошельков — заодно: по нему предложение в РП+ режется до факта.
    # Сеть не ответила по любому адресу — прежнее значение остаётся.
    всего, есть = 0.0, True
    for a in адреса:
        try:
            b = await tron.get_balance(a)
        except Exception:                                    # noqa: BLE001
            b = None
        if not b or b.get("unknown"):
            есть = False
            break
        всего += float(b.get("usdt") or 0)
    if есть:
        _BAL.update(usdt=всего, at=time.time())
    return {"ok": ок, "new": новых}


def wallet_aed() -> float | None:
    """Сколько лежит на кошельках в наших дирхамах по последнему чтению; None —
    ещё не читали."""
    return None if _BAL["usdt"] is None else _r(float(_BAL["usdt"]) * rate())


def _deltas(days: list, entries: list) -> tuple:
    """Движения по дням: счёт РП {день: изменение} и итоги для свободной.

    fee_in — всё, что пришло на счёт РП из свободной мимо распределения: часть
    комиссии вывода и расходы из отчёта кошелька (cr_free у РП− «криптой»):
    те и другие тем же днём тратятся, счёт РП в итоге не меняют."""
    по_дням: dict = {}
    alloc = exp = wd_free = wd_rp = fee_in = 0.0
    def put(day, v):
        по_дням[day] = _r(по_дням.get(day, 0.0) + v)
    for d in days:
        v = float(d.get("collected_cr") or 0)
        if v > 0:
            alloc += v; put(str(d.get("_id") or d.get("day")), v)
    for e in entries:
        day = str(e.get("day") or "")
        if e.get("book") == "rp" and e.get("pay") == "crypto":
            v = float(e.get("amount") or 0)
            exp += v; put(day, -v)
            # расход из отчёта кошелька: крипта пришла из свободной и ушла
            cf = float(e.get("cr_free") or 0)
            if cf:
                fee_in += cf; put(day, cf)
        elif e.get("book") == "in" and e.get("src") == "crypto":
            f, r = float(e.get("cr_free") or 0), float(e.get("cr_rp") or 0)
            wd_free += f; wd_rp += r
            if r:
                put(day, -r)
            # часть нашей комиссии, взятая из свободной: приходит на счёт РП
            # (и тут же тратится записью РП− «криптой»)
            ff = float(e.get("fee_free") or 0)
            if ff:
                fee_in += ff; put(day, ff)
    return по_дням, _r(alloc), _r(exp), _r(wd_free), _r(wd_rp), _r(fee_in)


async def _by_report(entries: list, rp: float) -> dict | None:
    """Остаток по отчёту владельца кошелька и что было после него. None —
    отчёта ещё не загружали."""
    import wallet_ledger
    bal = await wallet_ledger.report_balance(for_book=True)
    if not bal or bal.get("aed") is None:
        return None
    ts0, day0 = int(bal["ts"] or 0), str(bal.get("day") or "")
    k = rate()
    # Пришло по сети после отчёта: переводы, которых в отчёте нет (сошедшиеся
    # с его строками уже сидят в остатке).
    свои = await db.wallet_ledger_txids()
    moves = await db.crypto_moves("in")
    inflow_after = _r(sum(float(m.get("usdt") or 0) * k for m in moves
                          if int(m.get("ts") or 0) > ts0 - 60_000 and m.get("txid") not in свои
                          and int(m.get("ts") or 0) > ts0 - 60_000))
    # Потрачено после отчёта по нашим записям — не из самого отчёта: РП−
    # криптой (кроме строк комиссии: комиссия целиком сидит в выводе) и выводы
    # в наличные вместе с комиссией.
    spent_after = 0.0
    for e in entries:
        if e.get("wal"):
            continue
        day = str(e.get("day") or "")
        at = e.get("at")
        try:
            at_ms = int(at.timestamp() * 1000) if at else 0
        except Exception:                                   # noqa: BLE001
            at_ms = 0
        после = day > day0 or (day == day0 and at_ms > ts0)
        if not после:
            continue
        if e.get("book") == "rp" and e.get("pay") == "crypto" and not e.get("fee_of"):
            spent_after += float(e.get("amount") or 0)
        elif e.get("book") == "in" and e.get("src") == "crypto":
            spent_after += float(e.get("amount") or 0) + float(e.get("fee") or 0)
    total = _r(float(bal["aed"]) + inflow_after - spent_after)
    return {"balance": _r(bal["aed"]), "ts": ts0, "day": day0, "inflow_after": inflow_after,
            "spent_after": _r(spent_after), "total": total, "free": _r(total - rp)}


def rp_min_from(по_дням: dict, day: str) -> float:
    """Наименьший остаток крипты РП на конец дня `day` и каждого дня после
    него — столько из неё можно забрать днём `day`, не уводя счёт в минус ни
    в один день."""
    бег, мин = 0.0, None
    for d in sorted(по_дням):
        if d > day and мин is None:
            мин = бег                            # остаток на конец самого day
        бег = _r(бег + по_дням[d])
        if d >= day:
            мин = бег if мин is None else min(мин, бег)
    if мин is None:
        мин = бег
    return _r(мин)


def rp_before(по_дням: dict, day: str) -> float:
    """Крипта РП на начало дня `day` — открытие месяца."""
    return _r(sum(v for d, v in по_дням.items() if d < day))


async def orders_by_day(sd: str) -> dict:
    """Крипта по заказам по учётным дням, с дня `sd`: {день: AED}. То же
    число, что «Крипта» дня в книге финансов: день заказа — bizday.order_day,
    сумма — cash_math.book_crypto (часть раскладки или весь заказ криптой;
    «эмуляция», «без оплаты» и «в долг» — не крипта)."""
    import bizday
    import cash_math
    out: dict = {}
    for o in await db.orders_crypto_since(bizday.since_utc(sd)):
        day = bizday.order_day(o)
        if not day or day < sd:
            continue
        v = cash_math.book_crypto(o)
        if v:
            out[day] = _r(out.get(day, 0.0) + v)
    return out


def _free_days(заказы: dict, days: list, entries: list) -> dict:
    """Свободная крипта по дням {день: изменение}: пришло по заказам (+);
    положено в РП+ подтверждённого дня (−); выведено в наличные из свободной
    (−); взято из свободной на нашу комиссию вывода и на расходы из отчёта
    кошелька (−). Сумма по всем дням — свободная на сейчас."""
    пул: dict = {}
    def put(day, v):
        if v:
            пул[day] = _r(пул.get(day, 0.0) + v)
    for day, v in заказы.items():
        put(day, float(v or 0))
    for d in days:
        v = float(d.get("collected_cr") or 0)
        if v > 0:
            put(str(d.get("_id") or d.get("day")), -v)
    for e in entries:
        day = str(e.get("day") or "")
        if e.get("book") == "rp" and e.get("pay") == "crypto":
            put(day, -float(e.get("cr_free") or 0))
        elif e.get("book") == "in" and e.get("src") == "crypto":
            put(day, -float(e.get("cr_free") or 0) - float(e.get("fee_free") or 0))
    return пул


def free_at(пул: dict, day: str) -> float:
    """Сколько свободной крипты можно взять днём `day`: меньший из остатков на
    конец этого дня и каждого дня после него, не меньше нуля. Пришедшее позже
    `day` сюда не входит; взятое позже — уже вычтено."""
    return max(0.0, rp_min_from(пул, day))


async def state() -> dict:
    """Книга целиком: свободная, на счету РП, из чего сложились. ready=False —
    книга ещё не заведена (сеть не ответила при первом запуске): крипту в
    распределение не предлагаем и не принимаем."""
    c = await cfg()
    sd = await start()
    # Чистый старт позже первого дня книги крипты (fin_start): дни, записи и
    # переводы раньше него — «до учёта». Без дня старта книга считает всё, как
    # раньше: выводы и расходы любого дня.
    late = sd > START_DAY
    days = await db.fin_days_crypto()
    entries_all = await db.fin_entries_crypto()
    entries = entries_all
    if late:
        days = [d for d in days if str(d.get("_id") or d.get("day")) >= sd]
        entries = [e for e in entries_all if str(e.get("day") or "") >= sd]
    по_дням, alloc, exp, wd_free, wd_rp, fee_in = _deltas(days, entries)
    # Открытие счёта РП криптой в день старта: лежит в по_дням тем же днём —
    # остаток по дням, «можно ли снять» и открытие следующих месяцев видят его
    # сами; в свободную не входит.
    rp0 = await open_rp(sd)
    if rp0:
        по_дням[sd] = _r(по_дням.get(sd, 0.0) + rp0)
    if not c:
        return {"ready": False, "rate": rate(), "open": 0.0, "inflow": 0.0, "alloc": alloc,
                "exp": exp, "wd_free": wd_free, "wd_rp": wd_rp, "fee_in": fee_in, "free": 0.0,
                "free_fact": 0.0, "wallet": wallet_aed(),
                "rp": _r(rp0 + alloc + fee_in - exp - wd_rp), "open_rp": rp0, "book": 0.0, "out": 0.0,
                "by_day": по_дням, "start_day": sd, "orders": 0.0, "pool": {}}
    # Свободная («к распределению») — по заказам, по дням (владелец, 11 дек
    # 2026): пришло по заказам с дня старта минус всё, что из неё взято.
    заказы = await orders_by_day(sd)
    пул = _free_days(заказы, days, entries)
    moves = await db.crypto_moves()
    # Чистый старт позже заведения книги: открытие и всё, что пришло до утра
    # дня старта, — «до учёта»; свободная начинается с нуля.
    late_start = late and _since_ms(sd) > int(c["start_ts"])
    if late_start:
        граница = _since_ms(sd)
        moves = [m for m in moves if int(m.get("ts") or 0) >= граница]
    inflow = _r(sum(float(m.get("aed") or 0) for m in moves if m.get("dir") == "in"))
    out = _r(sum(float(m.get("aed") or 0) for m in moves if m.get("dir") == "out"))
    open_ = 0.0 if late_start else _r(c.get("open_aed"))
    # Свободная — остаток по заказам; сверх него ни сеть, ни отчёт ничего не
    # добавляют и не режут (до 11 дек 2026 была «открытие + пришло по сети −
    # взятое», поджатая до того, что лежит на кошельке сверх счёта РП, а с
    # отчётом — «на кошельке по отчёту − счёт РП»).
    free = _r(sum(пул.values()))
    rp = _r(rp0 + alloc + fee_in - exp - wd_rp)
    wallet = wallet_aed()
    chain = wallet
    free_fact = max(0.0, free)
    src = "chain"
    # Отчёт владельца кошелька загружен — «на кошельке» берём из него (владелец,
    # 12 окт 2026): деньги лежат на бирже, адрес в сети показывает лишь то, что
    # биржа ещё не забрала к себе.
    rep = None
    try:
        # Остаток по отчёту — то, что лежит на кошельке на самом деле: всё
        # потраченное криптой после отчёта его уменьшило, даже если это было
        # раньше дня старта учёта. Записи «до учёта» здесь не отсекаются
        # (9 дек 2026: старт перенесли на 8 дек, а расходы РП− криптой 6 дек
        # были уже после отчёта — без них кошелёк и свободная крипта выросли бы
        # на 10 810 AED, и свободную предложило бы в РП+).
        rep = await _by_report(entries_all, rp)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[crypto] остаток по отчёту не посчитан: {e}")
    if rep:
        src = "report"
        wallet = rep["total"]
    return {"ready": True, "rate": float(c.get("rate") or rate()), "open": open_,
            "inflow": inflow, "alloc": alloc, "exp": exp, "wd_free": wd_free, "wd_rp": wd_rp,
            "fee_in": fee_in,
            # orders — пришло по заказам с дня старта; pool — свободная по дням
            # (изменения): по ней free_at считает, сколько можно взять в день
            "orders": _r(sum(заказы.values())), "pool": пул,
            "free": free, "free_fact": free_fact, "wallet": wallet, "rp": rp, "book": _r(free + rp),
            # Ушло с кошелька по сети и записано в книге (РП− криптой + выводы):
            # разница — то, что ушло, а в книгу ещё не внесли (или наоборот).
            "out": out, "out_book": _r(exp + wd_free + wd_rp),
            "src": src, "chain": chain, "report": rep, "open_rp": rp0,
            "by_day": по_дням, "start_day": sd}


async def loop(every: int = 300):
    """Раз в пять минут дочитываем кошелёк: утреннее распределение должно
    видеть ночной приход, даже если экран кошелька никто не открывал."""
    import asyncio
    await asyncio.sleep(20)
    while True:
        try:
            r = await sync()
            if r.get("new"):
                log.info(f"[crypto] сверка: новых переводов {r['new']}")
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[crypto] сверка не прошла: {e}")
        await asyncio.sleep(every)
