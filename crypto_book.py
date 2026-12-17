"""Книга крипты: чья крипта лежит на кошельке — кармана РП или кармана ЧП.

Владелец, 12 дек 2026: с наличными распределение понятно, а «крипта ломает всю
логику… хочется использовать рп в крипте но не выводить все сразу в наличку а
продолжать пользоваться ей с кошелька»; на предложенное «кошелёк — второй
карман РП, и больше ничей; крипту не распределяем, распределяем только
наличные» ответил: «ну тогда надо добавить возможность забирать крипту из рп в
чп тоже / то есть сделать такой вид перевода».

Все суммы — в дирхамах, НАШИХ: USDT × курс, по которому платил клиент (3.5);
разница до рынка — посредника (wallet_routes._rate).

Правило. Крипта по заказам (то же число, что «Крипта» дня в книге финансов:
cash_math.book_crypto считает и там, и здесь) с первого дня книги — start() —
вся и сразу числится за РП: карман «на кошельке» рядом с наличной стопкой РП в
сейфе. День для этого подтверждать не надо, выбирать сумму не надо, «свободной
крипты к распределению» больше нет. В «Кассе дня» делятся только наличные.

  крипта РП = открытие в день старта (rp_cr_open месяца старта)
              + крипта по заказам с дня старта
              − оплачено из РП криптой (РП− «криптой», наша половина комиссии
                вывода — такая же запись РП−)
              − выведено в наличные (Доп. РП+ «из крипты»: вся сумма — перекладка
                из кармана «на кошельке» в наличную стопку РП, приходом РП не
                считается)
              − переведено криптой в ЧП + переведено криптой из ЧП;
  крипта ЧП = переведено криптой из РП в ЧП − переведено обратно
              − забрано из ЧП криптой.

Что двигает карманы (всё лежит в обычной книге финансов, своей копии нет):
  • заказы с криптой, с дня start()                    → РП +
  • fin_entries book=rp, pay=crypto                    → РП −
  • fin_entries book=in, src=crypto                    → РП − (и столько же в наличные РП)
  • fin_entries book=mv, pay=crypto, rp → np           → РП −, ЧП +
  • fin_entries book=mv, pay=crypto, np → rp           → ЧП −, РП +
  • fin_entries book=np, pay=crypto                    → ЧП −
Прежние записи (до 12 дек 2026) читаются тем же правилом: fin_days.collected_cr
подтверждённых дней ничего не решает — крипта тех дней и так вся в РП по
заказам; cr_free / cr_rp / fee_free у выводов и расходов не читаются — вывод
уменьшает карман РП на всю сумму, расход «криптой» — на всю сумму.

Комиссия вывода (владелец, 2 окт 2026: «вывели столько-то наличных, но в USDT
нам отняли комиссию — чтобы было объяснимо, куда деньги ушли лишние; 50% на
посреднике, 50% на нас»). Наличных пришло N, а крипты ушло N + наша половина
комиссии. Половина — расход РП «криптой» (обычная запись РП− с pay=crypto,
связанная с выводом).

Правило времени: на конец дня D и каждого следующего дня в кармане должно
хватать (rp_min_from). Не хватает — перевод между РП и ЧП не проходит, а
расход, вывод и забранное из ЧП сервер сначала переспрашивает (409 no_crypto):
деньги с кошелька уже ушли, и запись «всё равно» (force) принимается — не
записать её значило бы, что кошелёк с книгой не сойдётся (16 дек 2026).

Крипта дня вся идёт в РП+ этого дня, больше она нормы или нет; сколько
наличных докладывать до нормы — решает finance_routes.build. На следующие дни
ничего не откладывается; книга крипты знает только остатки карманов.

«На кошельке» — отдельное число, для сверки (экран кошелька): приход по
переводам сети копится в `crypto_moves` и только дописывается; открытие —
остаток кошельков в минуту заведения книги. Отчёт владельца кошелька (12 окт
2026, wallet_ledger): кошелёк — счёт на бирже, в сети видны лишь переводы на
адрес, а траты с баланса биржи и сам остаток — нет. Поэтому, как только отчёт
загружен, остаток берём из него:

  на кошельке = остаток по отчёту (последняя строка с «Баланс после»)
                + пришло по сети после неё (переводы, не вошедшие в отчёт)
                − ушло после неё по нашим записям (РП− криптой, выводы в
                  наличные со всей комиссией, забранное из ЧП криптой — те,
                  которых в отчёте ещё нет: wallet_check).

Карманы от этого числа не зависят; сходится ли книга с кошельком и из чего
сложилась разница — wallet_check.recon (экран «Кошелёк» → «Сверка»).
"""
import logging
import time
from datetime import datetime, timezone

import db

log = logging.getLogger("crypto_book")

START_DAY = "2026-10-01"     # первый день, чья крипта по заказам числится за РП (нижняя планка)


async def start() -> str:
    """Действующий первый день книги крипты: не раньше START_DAY и не раньше
    дня старта учёта (fin_start). Чистый старт (владелец, 14 окт 2026): всё,
    что пришло на кошелёк до него, — «до учёта», за РП не числится."""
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
# Что лежит на кошельках по последнему чтению сети (USDT) — для сверки с
# карманами (владелец, 3 окт 2026: «показатель должен совпадать с фактическим
# в крипте»). Читается в sync().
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
    # Остаток кошельков — заодно: с ним сверяются карманы РП и ЧП.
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


def _spent(e: dict) -> float:
    """Сколько крипты ушло расходом РП−: сумма без части, покрытой депозитом,
    который уже лежал у контрагента (как finance_calc: amount − dep_use)."""
    a = float(e.get("amount") or 0)
    if e.get("deposit"):
        return a
    return a - max(0.0, min(float(e.get("dep_use") or 0), a))


def _deltas(заказы: dict, entries: list) -> tuple:
    """Движения по дням: карман РП {день: изменение}, карман ЧП {день:
    изменение} и итоги. Крипта по заказам — в РП сразу, своим днём; расход
    «криптой» и вывод в наличные — из РП всей суммой; перевод криптой — из
    кармана в карман; забранное из ЧП криптой — из ЧП."""
    рп: dict = {}
    чп: dict = {}
    итог = dict(exp=0.0, wd=0.0, to_np=0.0, to_rp=0.0, np_out=0.0)
    def put(куда, day, v):
        if v:
            куда[day] = _r(куда.get(day, 0.0) + v)
    for day, v in заказы.items():
        put(рп, day, float(v or 0))
    for e in entries:
        day, book = str(e.get("day") or ""), e.get("book")
        a = float(e.get("amount") or 0)
        if book == "rp" and e.get("pay") == "crypto":
            v = _spent(e)
            итог["exp"] += v; put(рп, day, -v)
        elif book == "in" and e.get("src") == "crypto":
            итог["wd"] += a; put(рп, day, -a)
        elif book == "mv" and e.get("pay") == "crypto":
            if e.get("from") == "rp" and e.get("to") == "np":
                итог["to_np"] += a; put(рп, day, -a); put(чп, day, a)
            elif e.get("from") == "np" and e.get("to") == "rp":
                итог["to_rp"] += a; put(чп, day, -a); put(рп, day, a)
        elif book == "np" and e.get("pay") == "crypto":
            итог["np_out"] += a; put(чп, day, -a)
    return рп, чп, {k: _r(v) for k, v in итог.items()}


async def _by_report(entries: list, book: float) -> dict | None:
    """Остаток по отчёту владельца кошелька и что было после него. None —
    отчёта ещё не загружали. Какие наши записи в отчёте уже есть, решает
    wallet_check: та же трата в пределах недели, а не только «день позже» —
    расход, внесённый через два дня после того, как его оплатили, в остатке
    уже сидит и второй раз его не уменьшает."""
    import wallet_check
    st = await wallet_check.standing(entries)
    if not st:
        return None
    return {"balance": st["aed"], "ts": st["ts"], "day": st["day"], "inflow_after": st["inflow_after"],
            "spent_after": st["spent_after"], "total": st["total"], "diff": _r(st["total"] - book)}


def rp_min_from(по_дням: dict, day: str) -> float:
    """Наименьший остаток кармана (движения по дням — РП или ЧП) на конец дня
    `day` и каждого дня после него — столько из него можно забрать днём `day`,
    не уводя карман в минус ни в один день."""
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
    """Крипта кармана на начало дня `day` — открытие месяца."""
    return _r(sum(v for d, v in по_дням.items() if d < day))


def _order_ts(o: dict) -> str:
    """Момент заказа (bizday.order_at: принят, иначе создан) строкой UTC без
    пояса, как pay_at и ok_at книги финансов; не разобрался — как есть."""
    import bizday
    t = bizday.order_at(o)
    if isinstance(t, datetime):
        dt = t
    else:
        try:
            dt = datetime.fromisoformat(str(t or "").strip().replace("Z", "+00:00"))
        except ValueError:
            return str(t or "")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "")


async def orders_by_day(sd: str, at: dict | None = None) -> dict:
    """Крипта по заказам по учётным дням, с дня `sd`: {день: AED}. То же
    число, что «Крипта» дня в книге финансов: день заказа — bizday.order_day,
    сумма — cash_math.book_crypto (часть раскладки или весь заказ криптой;
    «эмуляция», «без оплаты» и «в долг» — не крипта). at — словарь, куда
    сложить каждую оплату дня отдельно: {день: [[момент заказа, AED], …]} —
    по ним отчёт ДДС ставит криптооплаты в очередь дня (17 дек 2026)."""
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
            if at is not None:
                at.setdefault(day, []).append([_order_ts(o), v])
    return out


async def state() -> dict:
    """Книга целиком: сколько крипты в кармане РП и в кармане ЧП, из чего это
    сложилось, и сколько лежит на кошельке на самом деле. Карманы считаются по
    заказам и записям книги финансов — от сети и от отчёта не зависят; ready —
    всегда да (ключ остался для страниц, открытых до выкладки)."""
    c = await cfg()
    sd = await start()
    # Чистый старт позже первого дня книги крипты (fin_start): записи и
    # переводы раньше него — «до учёта». Без дня старта книга считает все
    # записи, как раньше: выводы и расходы любого дня.
    late = sd > START_DAY
    entries_all = await db.fin_entries_crypto()
    entries = [e for e in entries_all if str(e.get("day") or "") >= sd] if late else entries_all
    # Крипта по заказам с дня старта — вся за РП, своим днём (владелец, 12 дек 2026).
    # Каждая оплата со своим моментом — для очереди дня в отчёте ДДС.
    оплаты: dict = {}
    заказы = await orders_by_day(sd, оплаты)
    рп_дни, чп_дни, итог = _deltas(заказы, entries)
    # Открытие кармана РП в день старта: лежит в движениях тем же днём —
    # остаток по дням, «можно ли снять» и открытие следующих месяцев видят его сами.
    rp0 = await open_rp(sd)
    if rp0:
        рп_дни[sd] = _r(рп_дни.get(sd, 0.0) + rp0)
    rp = _r(sum(рп_дни.values()))
    np_ = _r(sum(чп_дни.values()))
    book = _r(rp + np_)
    # «На кошельке» — для сверки: по сети, а с отчётом держателя — по отчёту.
    inflow = out = open_ = 0.0
    if c:
        moves = await db.crypto_moves()
        # Чистый старт позже заведения книги: открытие и всё, что пришло до утра
        # дня старта, — «до учёта».
        late_start = late and _since_ms(sd) > int(c["start_ts"])
        if late_start:
            граница = _since_ms(sd)
            moves = [m for m in moves if int(m.get("ts") or 0) >= граница]
        inflow = _r(sum(float(m.get("aed") or 0) for m in moves if m.get("dir") == "in"))
        out = _r(sum(float(m.get("aed") or 0) for m in moves if m.get("dir") == "out"))
        open_ = 0.0 if late_start else _r(c.get("open_aed"))
    wallet = wallet_aed()
    chain = wallet
    src = "chain"
    # Отчёт владельца кошелька загружен — «на кошельке» берём из него (владелец,
    # 12 окт 2026): деньги лежат на бирже, адрес в сети показывает лишь то, что
    # биржа ещё не забрала к себе.
    rep = None
    try:
        # Остаток по отчёту — то, что лежит на кошельке на самом деле: всё
        # ушедшее криптой после отчёта его уменьшило, даже если это было
        # раньше дня старта учёта. Записи «до учёта» здесь не отсекаются
        # (9 дек 2026: старт перенесли на 8 дек, а расходы РП− криптой 6 дек
        # были уже после отчёта — без них кошелёк вырос бы на 10 810 AED).
        rep = await _by_report(entries_all, book)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[crypto] остаток по отчёту не посчитан: {e}")
    if rep:
        src = "report"
        wallet = rep["total"]
    return {"ready": True, "rate": float((c or {}).get("rate") or rate()), "start_day": sd,
            # orders — пришло по заказам с дня старта (и по дням); open_rp — открытие РП
            "orders": _r(sum(заказы.values())), "orders_days": заказы, "orders_at": оплаты, "open_rp": rp0,
            # из кармана РП: расходы криптой, выводы в наличные, переводы в ЧП; в него — из ЧП
            "exp": итог["exp"], "wd": итог["wd"], "to_np": итог["to_np"], "to_rp": итог["to_rp"],
            # из кармана ЧП забрано криптой
            "np_out": итог["np_out"],
            "rp": rp, "np": np_, "book": book,
            # движения карманов по дням: по ним rp_min_from считает, сколько можно снять в день
            "by_day": рп_дни, "np_by_day": чп_дни,
            "wallet": wallet, "src": src, "chain": chain, "report": rep,
            # на кошельке против карманов: плюс — пришло мимо книги, минус — ушло мимо неё
            "diff": None if wallet is None else _r(wallet - book),
            "open": open_, "inflow": inflow,
            # Ушло с кошелька по сети и записано в книге (РП− криптой, выводы, забранное из ЧП)
            "out": out, "out_book": _r(итог["exp"] + итог["wd"] + итог["np_out"])}


async def loop(every: int = 300):
    """Раз в пять минут дочитываем кошелёк: утреннее распределение должно
    видеть ночной приход, даже если экран кошелька никто не открывал."""
    import asyncio
    await asyncio.sleep(20)
    try:
        # Расходы, записанные дважды — отчётом и рукой другим днём (до 16 дек
        # 2026 отчёт сверялся с записями только того же дня), — одной записью.
        # Второй запуск ничего не находит.
        import finance_routes
        import wallet_check
        async with finance_routes._CR_LOCK:
            слито = await wallet_check.heal()
        if слито:
            log.info(f"[crypto] записей, задвоенных отчётом, убрано {len(слито)}: "
                     + ", ".join(f"{x['amount']} ({x['day']} — внесено {x['hand_day']})" for x in слито))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[crypto] задвоенные записи не проверены: {e}")
    while True:
        try:
            r = await sync()
            if r.get("new"):
                log.info(f"[crypto] сверка: новых переводов {r['new']}")
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[crypto] сверка не прошла: {e}")
        await asyncio.sleep(every)
