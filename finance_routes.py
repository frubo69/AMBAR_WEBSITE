"""Финансы владельца — учёт денег по книге старшего, одним ответом на месяц.

Что приложение знает само и считает на лету (руками не вводится):
  сдали      — наличные доставленных заказов за учётные сутки минус расходы
               водителей (питание и согласованные разовые);
  заказали   — поставки дня в закупочных ценах (stock_value.cost_map);
  продали    — вся выручка дня по способам оплаты;
  дни        — сколько дней человек работал (отметки смен и питания).
Что решает старший (fin_* в db.py):
  день       — сколько отложить базе и в фонд (по умолчанию: базе — по заказу
               дня или по норме, в фонд — по норме бюджета), оплаты базе,
               сдали по факту, заметка;
  записи     — расходы из фонда (со строкой бюджета), приход в фонд,
               выплаты из прибыли, зарплаты и авансы;
  бюджет     — статьи месяца с планом; норма в день = план / дни месяца;
  зарплаты   — ставка, дни, штрафы, авансы, премии — finance_pay.py;
  месяц      — переносы, хранение, пересчёт сейфов, курс доллара.
Математика дня и месяца — finance_calc.compute(), зарплат — finance_pay.
"""
from __future__ import annotations

import calendar
import logging
import math
import asyncio
import secrets
from datetime import datetime, timedelta, timezone

from aiohttp import web

import db
import cash_math
import backdate
import barra_report as br        # отчёт Барракуды документом: разбор и сверка с долгом
import budget_norm as bn          # норма РП+ от остатка месяца и копилка аренды (с декабря 2026)
import finance_calc as calc
import finance_pay as pay
import pay_notify as _pn          # сообщения водителю о его деньгах (штрафы, удержания, зарплата)
import pay_sheet                  # из чего сложилась зарплата: строки расклада и снимок при выплате
from owner_auth import require_owner, CORS_HEADERS

log = logging.getLogger(__name__)

DUBAI_TZ = timezone(timedelta(hours=4))
from bizday import SHIFT_START_HOUR      # граница суток одна на всю систему (bizday)
MAX_AMOUNT = 10_000_000
MAX_SPAN = 31                  # окно платежа: сколько дней после даты им можно платить
USD_FALLBACK = 3.67

# Крипты среди полей дня нет с 12 дек 2026 (владелец: кошелёк — второй карман
# РП, крипту не распределяем, распределяем только наличные): крипта по заказам
# числится за РП сама, в «Кассе дня» делятся наличные. До этого здесь было
# collected_cr — «РП+ криптой»; у дней, подтверждённых раньше, поле осталось в
# базе и ничего не решает.
DAY_FIELDS = ('handed_fact', 'ordered_fact', 'aside', 'collected', 'extra_rp', 'pay')
DIST_FIELDS = ('aside', 'collected')   # раскладка дня — её правки идут в журнал распределения
# Чем платили: расход из РП — наличными или криптой с кошелька (карман РП);
# перевод РП ⇄ ЧП и выплата из ЧП — наличными сейфа или криптой на кошельке.
# Пусто = наличными.
PAY_WAYS = ('', 'cash', 'crypto')
# Крипту на кошельке двигают несколько ручек; проверка «хватает ли» и запись — под
# одним замком, иначе два запроса разом оба увидят остаток и оба его потратят.
_CR_LOCK = asyncio.Lock()
OPEN_FIELDS = ('safe_b_open', 'debt_b_open', 'rp_open', 'np_open',   # стопки сейфа и долг на начало
               'rp_cr_open')                                         # крипта на счету РП (день старта)
# Пересчёт сейфа по стопкам (владелец, 14 окт 2026: «экран „Пересчитал сейф“»):
# что лежит на самом деле, против того, что по книге на тот день.
FACT_FIELDS = ('safe_b_fact', 'safe_rp_fact', 'safe_np_fact')
# Курса доллара среди полей месяца нет с 30 ноя 2026 (владелец: «курс нельзя
# менять и бери его с обменника»): зарплаты считаются по обменнику (_usd).
MONTH_FIELDS = OPEN_FIELDS + ('norm',) + FACT_FIELDS
# 'mv' — перевод между стопками сейфа (владелец, 3 окт 2026: «перевести со
# счёта РП на счёт ЧП»): из from в to, сейф целиком не меняется.
BOOKS = ('rp', 'np', 'in', 'mv')
STACKS = ('b', 'rp', 'np')
STACK_T = {"b": "Барракуда", "rp": "РП", "np": "ЧП"}
ENTRY_KINDS = ('', 'salary', 'advance', 'loan')
# Откуда взято то, чего не хватило в стопке Барракуды на оплату (владелец,
# 3 окт 2026): из ЧП (как было всегда), из РП, или понемногу из обоих.
PAY_SRC = ('', 'np', 'rp', 'mix')
PAY_SRC_T = {"": "из ЧП", "np": "из ЧП", "rp": "из РП", "mix": "из РП и ЧП"}
PAY_FIELDS = ('rate', 'unit', 'cur', 'days', 'note', 'bonus')
# Премию за стаж выплачивают из двух рук сразу — считаем и пишем по очереди.
_TENURE_LOCK = asyncio.Lock()


def _biz_day(ref: datetime = None) -> str:
    ref = ref or datetime.now(DUBAI_TZ)
    anchor = ref.replace(hour=SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return (ref if ref >= anchor else ref - timedelta(days=1)).strftime("%Y-%m-%d")


def _day_start(day: str) -> datetime:
    return datetime.strptime(day, "%Y-%m-%d").replace(hour=SHIFT_START_HOUR, tzinfo=DUBAI_TZ)


def _utc_iso(dt: datetime) -> str:
    # Из базы время приходит без пояса и уже в UTC (pymongo без tz_aware): без пояса —
    # это UTC, а не пояс машины. На сервере (Etc/UTC) одно и то же; в другом поясе
    # pay_at и ok_at уезжали от времени записей (str(at)) — и очередь дня в отчёте ДДС.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "")


def _month_days(month: str) -> list[str]:
    y, m = int(month[:4]), int(month[5:7])
    n = calendar.monthrange(y, m)[1]
    return [f"{y:04d}-{m:02d}-{d:02d}" for d in range(1, n + 1)]


def _prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def _num(v, dec: int = 2):
    """Число из тела запроса; None и пустая строка — «снять значение»."""
    if v is None or v == "":
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        raise ValueError("bad_number")
    if f != f or abs(f) > MAX_AMOUNT:
        raise ValueError("bad_number")
    r = round(f, dec)
    return int(r) if r == int(r) else r


def _is_prepaid(o: dict) -> bool:
    m = str(o.get("payment_method") or "").lower()
    if m in ("crypto", "card", "online", "transfer"):
        return True
    return bool(o.get("paid") or o.get("prepaid") or o.get("crypto_paid"))


# ── Что приложение знает само ────────────────────────────────────────────────
async def _sales(days: list[str]) -> dict:
    """По дням: продали всего и по способам оплаты, чаевые, заказы, наличные
    по районам (для отметок сбора)."""
    import bizday
    # Окно по timestamp с запасом назад: день заказа — смена, в которой его
    # приняли, и созданный до полудня заказ может принадлежать этому дню.
    since, until = bizday.window_utc(days[0], days[-1])
    try:
        orders = await db.orders_between(since, until)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] заказы не прочитаны: {e}")
        orders = []
    out = {d: dict(gross=0, cash=0, crypto=0, card=0, debt=0, free=0, tips=0, tips_cash=0, tea=0, orders=0,
                   cash_by=dict()) for d in days}
    rates = cash_math.tea_rates()
    for o in orders:
        day = bizday.order_day(o)
        s = out.get(day)
        if s is None:
            continue
        total = int(o.get("total") or 0)
        m = str(o.get("payment_method") or "").lower()
        # «Эмуляция»: заказ как крипта, перевода не было — ни в выручку, ни в
        # крипту дня (кошелёк ждал бы денег, которых нет), ни в чай: чая с неё
        # нет нигде (cash_math.order_tea, владелец, 9 дек 2026). До 9 дек чай с
        # неё здесь считался — бутылочный, без клиентского.
        if cash_math.is_crypto_emu(o):
            continue
        # Чай операторов — со всех доставленных заказов дня, как в сборе
        # выручки (owner_routes._cash_amounts): сидит в цене бутылки, водитель
        # отдаёт его отдельной пачкой, в сейф он не едет (владелец, 14 окт 2026;
        # до того книга клала его в сейф — 50–700 AED в день лишних).
        s["tea"] += cash_math.order_tea(o, rates) - int(o.get("tip") or 0)
        # «Без оплаты» — товар уехал, денег нет: в выручку дня такой заказ не
        # входит вовсе, считаем его отдельно (владелец, 12 сен 2026)
        if m == "free":
            s["free"] += total
            continue
        s["gross"] += total
        s["orders"] += 1
        s["tips"] += int(o.get("tip") or 0)
        # Раздельная оплата (владелец, 9 окт 2026): части — по своим столбцам,
        # наличная часть — в наличные района.
        parts = cash_math.pay_parts(o)
        if parts is not None:
            s["cash"] += parts["cash"]
            s["crypto"] += cash_math.book_crypto(o)      # то же число идёт в книгу крипты «к распределению»
            s["card"] += parts["transfer"]
            if parts["cash"]:
                s["tips_cash"] += int(o.get("tip") or 0)
                oid = o.get("office_id") or ""
                s["cash_by"][oid] = s["cash_by"].get(oid, 0) + parts["cash"]
            continue
        if m == "debt":
            s["debt"] += total
        elif m == "crypto" or o.get("crypto_paid"):
            s["crypto"] += cash_math.book_crypto(o)
        elif _is_prepaid(o):
            s["card"] += total
        else:
            s["cash"] += total
            s["tips_cash"] += int(o.get("tip") or 0)
            oid = o.get("office_id") or ""
            s["cash_by"][oid] = s["cash_by"].get(oid, 0) + total
    return out


async def _spend(days: list[str]) -> dict:
    """Расходы водителей по дням: питание по отметке смены плюс согласованные
    разовые (со знаком — «нам вернули» уменьшает расход). Ждущие решения —
    отдельно, в расход не идут. Заодно — рабочие дни каждого водителя (для
    зарплат): ключ 'work' в out['_work'], и питание учеников по людям (для их
    строк в ведомости): out['_tr'].

    Питание ученика — та же запись дня, с отметкой trainee: в расход района,
    записанного в ней самой (config_staff.row_district), а не по реестру."""
    import expense_routes as _exp
    import config_staff as _staff
    try:
        rows = await db.get_driver_days_range(days[0], days[-1])
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] расходы водителей не прочитаны: {e}")
        rows = []
    home = {}
    try:
        for d in _staff.all_drivers():
            home[d.get("name")] = d.get("district") or ""
    except Exception:                             # noqa: BLE001
        pass
    # card — согласованное, оплаченное безналом (18 сен 2026): расход дня,
    # но наличных водителя не тронул, и из выручки дня его не вычитаем.
    out = {d: dict(spend=0, pending=0, card=0, kept=0, spend_by=dict()) for d in days}
    work: dict = {}
    for r in rows:
        s = out.get(r.get("day") or "")
        if s is None:
            continue
        w = r.get("working")
        if w is True and r.get("driver"):
            work[r["driver"]] = work.get(r["driver"], 0) + 1
        meal = _staff.meal_of(r)
        amt = meal
        for e in (r.get("extras") or []):
            st = str(e.get("status") or "approved")
            # Заказ в долг уже посчитан в выручке дня, а деньги по нему у
            # клиента: расходом он не становится (владелец, 20 сен 2026).
            if e.get("nocash") or _exp.is_bottle(e):      # бутылка охране — товар, не деньги
                continue
            # Зарплата, оставленная себе из наличных смены (владелец, 3 окт
            # 2026): из выручки дня вычитается, но расход водителя — не она,
            # расход фонда «зарплата» уже записан (pay=hands).
            if st == "approved" and e.get("salary_of"):
                s["kept"] += _exp._signed(e)
                continue
            if st == "approved":
                amt += _exp._signed(e)
                if _exp.is_card(e):
                    s["card"] += _exp._signed(e)
            elif st == "pending" and not _exp.is_card(e):
                s["pending"] += _exp._signed(e)
        s["spend"] += amt
        oid = _staff.row_district(r, home)
        s["spend_by"][oid] = s["spend_by"].get(oid, 0) + amt
    out["_work"] = work
    try:
        import trainee as _tr
        out["_tr"] = _tr.month_stats(rows)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] питание учеников не сосчитано: {e}")
        out["_tr"] = {}
    return out


def _units(v) -> float:
    """Количество заявки в учётных единицах, до полкоробки (пиво)."""
    try:
        return round(float(v or 0) * 2) / 2
    except (TypeError, ValueError):
        return 0.0


async def _purchases(days: list[str]) -> dict:
    """Поставки по дням в закупочных ценах. Основная — «заказали у базы», с
    других баз — отдельно. Количества заявки и цена закупки — в одних учётных
    единицах: бутылка, у пива коробка (supply_routes._uof, stock_value.cost_map),
    сумма строки = количество × цена. Позиция без цены в сумму не попадает —
    рядом доля единиц, у которых цена известна.

    До 8 ноя 2026 количество делилось на бутылок в единице (24 у пива), как
    если бы заявка считала банками, — пиво шло в закупку в 24 раза дешевле:
    8 коробок Carlsberg по 100 AED ложились как 33 AED вместо 800."""
    import stock_value
    try:
        sups = await db.supplies_between(days[0], days[-1])
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] поставки не прочитаны: {e}")
        sups = []
    try:
        cost = await stock_value.cost_map()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] цены закупки не прочитаны: {e}")
        cost = {}
    out = {d: dict(ordered=0.0, ordered_extra=0.0, bottles=0.0, known=0.0,
                   supplies=[], by_id={}) for d in days}
    for sup in sups:
        if sup.get("cancelled_at"):
            continue
        s = out.get(sup.get("day") or "")
        if s is None:
            continue
        # Свободная заявка Барракуде — деньги в магазине, не на другой базе.
        extra = (sup.get("kind") or "main") == "extra" and not sup.get("free_order")
        buys = sup.get("buys") or {}
        total = 0.0
        for it in (sup.get("items") or []):
            pid = it.get("id")
            qty = _units(it.get("qty")) or _units(it.get("asked"))
            # Чего на другой базе не оказалось — не покупали, и в сумму этой
            # закупки оно не входит.
            if extra:
                qty -= _units(sum(float(((t or {}).get("na") or {}).get(pid) or 0)
                                  for t in (sup.get("tasks") or {}).values()))
            if qty <= 0:
                continue
            b = buys.get(pid) or {}
            if extra and b.get("price"):
                try:
                    total += float(b.get("price") or 0) * float(b.get("qty") or qty)
                    s["bottles"] += qty; s["known"] += qty
                    continue
                except (TypeError, ValueError):
                    pass
            c = float(cost.get(pid) or 0)
            s["bottles"] += qty
            if c > 0:
                total += qty * c
                s["known"] += qty
        if extra:
            s["ordered_extra"] += total
        else:
            s["ordered"] += total
            s["by_id"][str(sup.get("supply_id"))] = total     # какие заявки покрыл согласованный отчёт
        s["supplies"].append({"id": sup.get("supply_id"), "kind": "extra" if extra else "main",
                              "base": ("Барракуда · свободная" if sup.get("free_order")
                                       else sup.get("base") or ""), "aed": round(total),
                              "status": sup.get("status") or "open"})
    for s in out.values():
        s["ordered"] = round(s["ordered"])
        s["ordered_extra"] = round(s["ordered_extra"])
        s["cover"] = round(s["known"] / s["bottles"] * 100) if s["bottles"] else 100
    return out


async def _marks(days: list[str]) -> dict:
    """Отметки «получил» сбора выручки по районам."""
    out = {}
    for d in days:
        try:
            out[d] = await db.checklist_get(d)
        except Exception:                         # noqa: BLE001
            out[d] = {}
    return out


async def _cash_wait(day: str, orders: list | None = None, marks: dict | None = None) -> tuple[list, list]:
    """(ждём, получили) — коды районов, что за день ещё не сдали выручку и что
    сдали: та же проверка, что готовность дня на странице сбора
    (owner_routes.cash_wait). Замок сбора — владелец, 27 ноя 2026: «за
    несобранную смену нельзя давать распределять выручку»."""
    import owner_routes as _own
    return await _own.cash_wait(day, orders, marks)


# ── Бюджет месяца ────────────────────────────────────────────────────────────
def norm_auto(total: float, ndays: int) -> int:
    """План месяца / дни месяца, вверх до сотни: 205 000 / 31 → 6 700."""
    if not total or not ndays:
        return 0
    return int(math.ceil(total / ndays / 100.0 - 1e-9) * 100)


def template_lines() -> list[dict]:
    """Статьи «по образцу» — те, что стоят в бюджете старшего. Зарплат здесь
    нет: зарплатный фонд складывается из людей (см. _pay_plan)."""
    from config_offices import OFFICES
    # «Аренда офисов» — группа: офис отдельно, потом пять зданий (билдинги)
    rows = [dict(name="Аренда офис", group="rent", kind="office")]
    rows += [dict(name=f"Аренда {o['name']}", group="rent") for o in OFFICES]
    # «Расходы на автомобили» и «Бытовые расходы» — группы из подпунктов
    rows += [dict(name=n, group="auto", kind="pool" if n in POOL_NAMES else "") for n in AUTO_NAMES]
    rows += [dict(name=n, group="car") for n in CAR_NAMES]
    rows += [dict(name=n, group="home", kind="pool") for n in HOME_NAMES]
    rows += [dict(name=n, kind="pool") for n in ("Билеты", "Визы")]
    rows += [dict(name=n, group="sim", kind="pool") for n in SIM_NAMES]
    rows += [dict(name="Бензин", kind="pool")]
    rows += [dict(name=n, group="ads") for n in ADS_NAMES]
    rows += [dict(name=OTHER_NAME, kind="pool")]
    return rows


# «Что-то ещё» — расход, которому не нашлось своей статьи (владелец, 30 сен
# 2026: «где все расходы в РП — зарплаты, сим-карты и т. д. — добавь расход
# „что-то ещё“»). Статья без даты; что это было — говорит комментарий, и без
# него запись не принимается. Есть в каждом заполненном бюджете: см. _budget.
OTHER_NAME = "Что-то ещё"
# «Бензин» — заправка, и расход пишется на машину (владелец, 8 дек 2026: «сделай
# так чтобы при заправке сначала нужно было выбрать автомобиль который
# заправляешь», и следом: «я говорил про рп- в star»). В «РП−» плитка «Бензин»
# сначала открывает список машин (book["cars"]), и только с выбранной — форму
# расхода; в записи остаются id машины и её подпись на день заправки: машину
# потом переименуют или уберут из списка, а трата и через месяц должна отвечать,
# что именно заправляли.
FUEL_NAME = "Бензин"
GROUPS = ("", "rent", "auto", "home", "car", "ads", "sim")
AUTO_NAMES = ("Гараж и ТО", "Парковка", "Страховка/Пассинг")
AUTO_LEGACY = ("Авто", "Аренда")  # так статьи назывались до 11 сен 2026
# Аренда машин («Аренда» внутри «Расходов на автомобили»): у кого арендуем —
# строки группы car, каждая с периодом и датой платежа, как здания.
CAR_NAMES = ("Орион Рент", "Алексей Рент", "Другой Рент")
HOME_NAMES = ("Хоз. нужды", "Продукты", "Коммуналка")   # «Бытовые расходы»
# «Реклама»: виды рекламы, каждая с графиком и суммой в AED или $ (по курсу дня)
ADS_NAMES = ("Посты", "Интеграция бота")
# «Sim»: два подрасхода без даты
SIM_NAMES = ("Покупка", "Пополнение")
# Статья без даты платежа (kind="pool"): просто бюджет на месяц, без периода
# и календаря, правится прямо в списке; старые строки — по названию.
POOL_NAMES = ("Гараж и ТО", "Парковка", "Страховка/Пассинг", "Билеты", "Визы", "Sim", "Бензин",
              OTHER_NAME) + HOME_NAMES
MAX_PERIOD = 24


def _add_months(day: str, n: int) -> str:
    """Та же дата через n месяцев; 31-го → последнее число короткого месяца."""
    d = datetime.strptime(day, "%Y-%m-%d")
    y, m = d.year + (d.month - 1 + n) // 12, (d.month - 1 + n) % 12 + 1
    return f"{y:04d}-{m:02d}-{min(d.day, calendar.monthrange(y, m)[1]):02d}"


def _add_days(day: str, n: int) -> str:
    return (datetime.strptime(day, "%Y-%m-%d") + timedelta(days=n)).strftime("%Y-%m-%d")


def _schedule(ln: dict, month: str, today: str, paid: str = "") -> dict:
    """Платёж раз в period месяцев от даты next: когда следующий (первое окно,
    которое ещё не прошло) и попадает ли платёж в этот месяц. Без даты — как
    ежемесячный: план каждый месяц, следующего платежа нет.

    Платёж бывает не днём, а промежутком (рент машин: «со 2 по 5»): span —
    сколько дней он длится после next, окно закрывается по next_to.

    paid — день последней оплаты статьи в этом месяце (владелец, 13 дек 2026:
    «я заплатил сейчас за декабрь, след платеж будет в январе / ноябрь скип
    просто»). Оплата закрывает окно, которое в день оплаты было ближайшим, если
    оно задевает месяц оплаты: заплатили 13-го при сроке 20-го — следующий
    платёж уже 20-го следующего месяца, а не «через неделю». Ближайшее окно уже
    в следующем месяце (срок этого месяца прошёл, заплатили позже) — оплата была
    за этот месяц, следующий платёж — то самое ближайшее. Месяц без оплаты
    ничего не должен: дата просто идёт дальше."""
    try:
        period = max(1, min(MAX_PERIOD, int(ln.get("period") or 1)))
    except (TypeError, ValueError):
        period = 1
    try:
        span = max(0, min(MAX_SPAN, int(ln.get("span") or 0)))
    except (TypeError, ValueError):
        span = 0
    nxt = str(ln.get("next") or "")
    try:
        datetime.strptime(nxt, "%Y-%m-%d")
    except ValueError:
        nxt = ""
    if not nxt:
        return dict(period=period, span=0, next="", next_due="", next_to="", due_in=period == 1, due_day="")
    first, last = month + "-01", _month_days(month)[-1]
    # платёж в этом месяце — любое окно ряда next ± k·period, задевшее месяц
    due_in = False
    due_day = ""                                  # окно этого месяца: с какого дня (пусто — платежа в месяце нет)
    for k in range(-40, 41):
        d = _add_months(nxt, k * period)
        if d <= last and _add_days(d, span) >= first:
            due_in = True
            due_day = d
            break
        if d > last and k >= 0:
            break
    due = nxt
    if paid:
        while _add_days(due, span) < paid:     # окно, ближайшее в день оплаты
            due = _add_months(due, period)
        if due <= last:                        # задевает месяц оплаты — закрыто оно, дальше следующее
            due = _add_months(due, period)
    while _add_days(due, span) < today:        # окно ещё идёт — дата не убегает
        due = _add_months(due, period)
    return dict(period=period, span=span, next=nxt, next_due=due,
                next_to=_add_days(due, span), due_in=due_in, due_day=due_day)


def _is_pool(ln: dict) -> bool:
    return ln.get("kind") == "pool" or (ln.get("name") or "") in POOL_NAMES


def _is_fuel(ln: dict | None) -> bool:
    """Статья «Бензин» — по названию, как «Что-то ещё»: своего вида у неё нет."""
    return bool(ln) and " ".join(str(ln.get("name") or "").split()).lower() == FUEL_NAME.lower()


def car_label(c: dict | None) -> str:
    """«Модель · номер» — так машину называют вслух."""
    c = c or {}
    return " · ".join(x for x in (" ".join(str(c.get("model") or "").split()),
                                   " ".join(str(c.get("plate") or "").split())) if x)[:60]


async def _book_cars() -> list | None:
    """Машины для «РП−»: страница «Бензин» и машины рентов в «Аренде машин».
    Общий список, по модели и номеру, без модели — в конце. Чья машина — тем же
    правилом, что экран «Кто на каком районе» (owner_routes._car_view /
    _fleet_view): у уехавшего и у того, кого в составе нет, машина свободна. rent
    — за каким рентом машина (название статьи, db.car_set_rent). Читаем
    db.cars_all, а не cars_fleet: тот при пустом списке переносит машины из
    записей водителей, а чтению книги писать в базу незачем. Не прочитали —
    None (в книге — пустой список и cars_ok: false): без списка плитка «Бензин»
    открывает форму сразу, как раньше, книга из-за машин не падает, а «Бюджет»
    отличает «автопарк не прочитан» от «машин нет». model и plate — порознь для
    автопарка «Бюджета» (пакет AMBAR-Бюджет v9, 18 дек 2026)."""
    try:
        import config_staff as _staff
        names = {str(r.get("name") or "") for r in _staff.roster_rows()} - set(_staff.AWAY)
        cars = await db.cars_all()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] машины для «Бензина» не прочитаны: {e}")
        return None
    out = []
    for c in cars:
        model = " ".join(str(c.get("model") or "").split())
        d = str(c.get("driver") or "")
        row = {"id": str(c.get("_id") or ""), "t": car_label(c), "model": model,
               "plate": " ".join(str(c.get("plate") or "").split()),
               "color": " ".join(str(c.get("color") or "").split()),
               "driver": d if d in names else "", "rent": str(c.get("rent") or "")}
        if row["id"] and row["t"]:
            out.append((not model, model.lower(), db.car_plate_key(c.get("plate")), row))
    out.sort(key=lambda x: x[:3])
    return [x[3] for x in out]


def _rent_line_ids(lines) -> dict:
    """Рент → его статья в месяце: название статьи «Аренды машин» (группа car) → id
    первой такой статьи в порядке книги. У машины рент — название (db.car_set_rent):
    статьи каждый месяц заводятся заново, со своими id, а название переходит. lines —
    пары (id, название, группа); статья с тем же названием ниже — не рент машин,
    машины держатся первой."""
    out: dict = {}
    for lid, name, group in lines:
        name = str(name or "")
        if group == "car" and name and lid and name not in out:
            out[name] = str(lid)
    return out


def _line_group(ln: dict) -> str:
    """Группа статьи: «rent» — здание в «Аренде офисов», «auto» — подпункт
    «Расходов на автомобили». Старые строки без поля относим по названию,
    чтобы уже заполненный месяц не рассыпался."""
    g = ln.get("group")
    if g in GROUPS and g:
        return g
    name = str(ln.get("name") or "")
    if name in AUTO_NAMES or name in AUTO_LEGACY:
        return "auto"          # просто «Аренда» — машины, а не «Аренда B1»
    if name.startswith("Аренда "):
        return "rent"
    return "home" if name in HOME_NAMES else ""


def _rent_label(ln: dict) -> tuple:
    """Здание в «Аренде офисов»: офис ли это, короткое имя и код района — «Офис»
    или код B1…B5 в золотой таблетке и имя района. Одно на «Бюджете» и в
    «Истории» его оплат."""
    from config_offices import OFFICES, OFFICE_CODES
    name = ln.get("name") or ""
    office = ln.get("kind") == "office" or name == "Аренда офис"
    short = "Офис" if office else (name[7:] if name.startswith("Аренда ") else name)
    oid = next((o["id"] for o in OFFICES if o["name"] == short), "")
    return office, short, OFFICE_CODES.get(oid, "")


def _line_keys(lines: list) -> dict:
    """Статья месяца → её ключ между месяцами (страница «Анализ», 19 дек 2026:
    статьи двух месяцев сравниваются по ключу). Общего id у статьи разных
    месяцев нет — у каждого месяца свои записи, перенос из прошлого месяца
    заводит новые с теми же названиями (_rows_from_prev). Ключ — офис, у
    здания — код района, у остальных — название без регистра и лишних
    пробелов (как депозиты статьи ищутся по названию). Повтор в месяце — с
    номером по порядку статей."""
    import hashlib
    out, seen = {}, {}
    for ln in lines:
        name = " ".join(str(ln.get("name") or "").split()).lower()
        base = "n-" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:16]
        if _line_group(ln) == "rent":
            office, _short, code = _rent_label(ln)
            if office:
                base = "office"
            elif code:
                base = "b-" + code.lower()
        k = seen.get(base, 0) + 1
        seen[base] = k
        out[str(ln.get("_id"))] = base if k == 1 else f"{base}-{k}"
    return out


async def _budget(month: str, entries: list, mdoc: dict, ndays: int, salary: dict) -> dict:
    """Статьи месяца с планом и фактом плюс зарплатный фонд (salary — из
    _pay_plan: люди и их оклады). Выплаты, авансы и долги людям идут в факт
    зарплат по виду записи, а не по статье."""
    try:
        lines = await db.fin_budget_get(month)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] бюджет не прочитан: {e}")
        lines = []
    lines = [ln for ln in lines if (ln.get("kind") or "") != "salary"]   # старые строки «Зарплаты»
    # «Что-то ещё» есть в каждом заполненном бюджете: месяц, заполненный до
    # 30 сен 2026 (или из прошлого месяца), статьи не имел — дописываем.
    if lines and not any((ln.get("name") or "") == OTHER_NAME for ln in lines):
        try:
            doc = {"_id": secrets.token_hex(4), "month": month, "name": OTHER_NAME, "plan": 0, "due": 0,
                   "note": "", "kind": "pool", "group": "", "cur": "AED", "period": 1, "next": "",
                   "span": 0, "ord": max([int(ln.get("ord") or 0) for ln in lines] + [len(lines)]) + 1,
                   "by": ""}
            await db.fin_budget_set(doc)
            lines.append(doc)
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fin] статья «{OTHER_NAME}» не добавлена: {e}")
    keys = _line_keys(lines)                      # ключ статьи между месяцами — для «Анализа»
    fact: dict = {}
    paid: dict = {}                               # статья → день последней оплаты в этом месяце (для _schedule)
    off_plan = 0.0
    sal_fact = 0.0
    paid_by: dict = {}                            # кому сколько выплачено в этом месяце — страница «Осталось»
    for e in entries:
        if e.get("book", "rp") != "rp":
            continue
        if e.get("kind") in pay.PAY_KINDS:
            sal_fact += calc._n(e.get("amount"))
            who = str(e.get("who") or "")
            paid_by[who] = paid_by.get(who, 0.0) + calc._n(e.get("amount"))
            continue
        # Внесённый депозит/аванс — не факт статьи: аренда этим не оплачена,
        # деньги лежат у контрагента (владелец, 5 окт 2026). Списание из него
        # в оплату — факт целиком: счёт закрыт, пусть и не наличными.
        if e.get("deposit"):
            continue
        lid = e.get("line") or ""
        if lid:
            fact[lid] = fact.get(lid, 0.0) + calc._n(e.get("amount"))
            paid[lid] = max(paid.get(lid, ""), str(e.get("day") or ""))
        else:
            off_plan += calc._n(e.get("amount"))
    rows, total, fact_sum = [], 0.0, 0.0
    rent = dict(plan=0.0, fact=0.0, n=0)
    autog = dict(plan=0.0, fact=0.0, n=0)     # «Расходы на автомобили»; auto ниже — норма
    home = dict(plan=0.0, fact=0.0, n=0)      # «Бытовые расходы»
    car = dict(plan=0.0, fact=0.0, n=0)       # аренда машин — входит и в «Расходы на автомобили»
    ads = dict(plan=0.0, fact=0.0, n=0)       # «Реклама»
    sim = dict(plan=0.0, fact=0.0, n=0)       # «Sim»
    usd = calc._n(salary.get("usd")) or 3.67  # сумма статьи в $ считается в AED по курсу месяца
    today = _biz_day()
    # С декабря 2026 (budget_norm.NEW_FROM) билдинги — копилкой за месяц до
    # платежа, а норма дня — от «Осталось» этого экрана (владелец, 16 дек 2026;
    # см. budget_norm). total_old — план по прежнему правилу (сумма / период у
    # каждой статьи): по нему норма дней, подтверждённых до этого, остаётся той,
    # что была. У билдинга с датой платежа в плане месяца — платёж, что в нём
    # стоит, всей суммой, и копилка на следующий платёж (save, доля его окна в
    # этом месяце): владелец, 16 дек ~23:55, — норма = («Осталось» − что уже
    # есть в РП) / оставшиеся дни, «и проверь, что … копим за месяц до того,
    # как нужно по факту его оплачивать» — копилка, которой нет в «Плане», в
    # «Осталось» не попала бы и в норму не вошла. secs — «Осталось» по
    # разделам для страницы нормы: план без потраченного, со знаком
    # (перерасход раздела уменьшает «Осталось», как и на этом экране).
    new = bn.on(month)
    total_old = 0.0
    secs: dict = {}
    its: dict = {}                                # раздел → его статьи: что по каждой осталось (страница «Осталось»)
    save_left = prev_sum = 0.0
    for i, ln in enumerate(lines):
        plan = calc._n(ln.get("plan"))
        f = fact.get(ln.get("_id"), 0.0)
        name = ln.get("name") or ""
        group = _line_group(ln)
        # здание в аренде: код района в золотой таблетке и короткое имя — «B1 JVC»
        office, short, code = _rent_label(ln) if group == "rent" else (False, name, "")
        pool = _is_pool(ln)
        sch = dict(period=1, next="", next_due="", due_in=True, due_day="") if pool \
            else _schedule(ln, month, today, paid.get(ln.get("_id"), ""))
        cur = "USD" if ln.get("cur") == "USD" else "AED"
        plan_aed = plan * usd if cur == "USD" else plan
        # платёж раз в N месяцев делится поровну на каждый месяц: доля входит в
        # план месяца и в норму дня, и к дате платежа сумма уже отложена
        # (владелец: «не узнавать сюрпризом»); следующий платёж — рядом
        plan_m = plan_aed / sch["period"]
        total_old += plan_m
        # Билдинг с датой платежа по новому правилу: платёж, что стоит в этом
        # месяце, — всей суммой (год не делится на 12), это plan_m статьи; в
        # план месяца с ним идёт копилка на следующий платёж — save, доля его
        # окна в этом месяце
        rr = bn.rent_month(sch["next"], sch["period"], plan_aed, month) \
            if new and group == "rent" and not pool and sch.get("next") else None
        save = 0.0
        if rr:
            plan_m, save = rr["pay"], rr["save"]
            prev_sum += rr["prev"]
            # оплачено сверх платежа месяца — это уже часть следующего
            save_left += save - max(0.0, f - plan_m)
        # «Осталось» по разделам — во всех месяцах: страница «Осталось» есть у
        # каждого месяца, норма (с декабря 2026) берёт те же разделы
        key, title = ("rent", "Аренда офисов") if group == "rent" else \
            ("auto", "Расходы на автомобили") if group in ("auto", "car") else \
            ("home", "Бытовые расходы") if group == "home" else ("sim", "Sim") if group == "sim" else \
            ("ads", "Реклама") if group == "ads" else ("ln:" + str(ln.get("_id") or ""), name)
        sec = secs.setdefault(key, dict(k=key, t=title, v=0.0,
                                        ord=int(ln.get("ord") if ln.get("ord") is not None else i)))
        sec["v"] += plan_m + save - f
        # Статья внутри раздела — те же деньги: у билдинга с датой платежа в
        # «Аренде офисов» — неоплаченное из платежа этого месяца, в «На аренду
        # …» — его копилка без оплаченного сверх платежа; у остальных — план
        # без потраченного (перерасход — с минусом)
        if rr:
            its.setdefault("rent", []).append(dict(t=short, office=office, code=code, v=max(0.0, plan_m - f),
                                                   day=rr["pay_day"], paid=calc._i(f)))
            its.setdefault("save", []).append(dict(t=short, office=office, code=code,
                                                   v=save - max(0.0, f - plan_m), day=rr["save_for"]))
        elif not key.startswith("ln:"):
            its.setdefault(key, []).append(dict(t=short, office=office, code=code, v=plan_m - f,
                                                paid=calc._i(f), car=group == "car"))
        total += plan_m + save; fact_sum += f
        if group == "rent":
            rent["plan"] += plan_m + save; rent["fact"] += f; rent["n"] += 1
        elif group == "auto":
            autog["plan"] += plan_m; autog["fact"] += f; autog["n"] += 1
        elif group == "home":
            home["plan"] += plan_m; home["fact"] += f; home["n"] += 1
        elif group == "car":
            car["plan"] += plan_m; car["fact"] += f; car["n"] += 1
            autog["plan"] += plan_m; autog["fact"] += f
        elif group == "ads":
            ads["plan"] += plan_m; ads["fact"] += f; ads["n"] += 1
        elif group == "sim":
            sim["plan"] += plan_m; sim["fact"] += f; sim["n"] += 1
        rows.append(dict(id=ln.get("_id"), key=keys.get(str(ln.get("_id")), ""),
                         name=name, plan=calc._i(plan), cur=cur, plan_aed=calc._i(plan_aed), plan_m=calc._i(plan_m),
                         fact=calc._i(f), left=calc._i(plan_m - f), due=int(ln.get("due") or 0),
                         note=ln.get("note") or "", group=group, office=office, code=code, short=short, **sch,
                         kind="pool" if pool else "office" if office else "",
                         ord=int(ln.get("ord") if ln.get("ord") is not None else i),
                         # копилка билдинга: сколько к концу месяца отложить на
                         # следующий платёж и с какого дня копим на ближайший
                         # день платежа этого месяца: у билдинга с копилкой — платёж месяца, у остальных — окно
                         pay_day=(rr["pay_day"] if rr else sch.get("due_day") or ""),
                         save=calc._i(rr["save"]) if rr else 0, save_for=rr["save_for"] if rr else "",
                         save_start=bn.window(sch["next_due"])[0] if rr and sch.get("next_due") else ""))
    # записи без статьи и записи удалённой статьи — «вне плана», но потрачено
    known = {r["id"] for r in rows}
    stray = sum(v for k, v in fact.items() if k not in known)   # строка удалена, записи остались
    off_plan += stray
    salary = dict(salary, fact=calc._i(sal_fact), left=calc._i(calc._n(salary.get("plan")) - sal_fact))
    total += calc._n(salary.get("plan"))
    fact_all = fact_sum + off_plan + sal_fact
    auto = norm_auto(total, ndays)
    norm = mdoc.get("norm")
    prev_has = False
    if not lines:
        try:
            prev_has = bool(await db.fin_budget_get(_prev_month(month)))
        except Exception:                         # noqa: BLE001
            prev_has = False
    rent = dict(plan=calc._i(rent["plan"]), fact=calc._i(rent["fact"]),
                left=calc._i(rent["plan"] - rent["fact"]), n=rent["n"])
    autog = dict(plan=calc._i(autog["plan"]), fact=calc._i(autog["fact"]),
                 left=calc._i(autog["plan"] - autog["fact"]), n=autog["n"])
    home = dict(plan=calc._i(home["plan"]), fact=calc._i(home["fact"]),
                left=calc._i(home["plan"] - home["fact"]), n=home["n"])
    car = dict(plan=calc._i(car["plan"]), fact=calc._i(car["fact"]),
               left=calc._i(car["plan"] - car["fact"]), n=car["n"])
    ads = dict(plan=calc._i(ads["plan"]), fact=calc._i(ads["fact"]),
               left=calc._i(ads["plan"] - ads["fact"]), n=ads["n"])
    sim = dict(plan=calc._i(sim["plan"]), fact=calc._i(sim["fact"]),
               left=calc._i(sim["plan"] - sim["fact"]), n=sim["n"])
    # Норма по прежнему правилу (план / дни, план — сумма / период у каждой
    # статьи): ею живут месяцы до NEW_FROM и дни, подтверждённые до того, как
    # норма стала считаться от остатка (у них своей нормы в дне нет).
    legacy = calc._i(calc._n(norm)) if norm is not None else norm_auto(total_old + calc._n(salary.get("plan")), ndays)
    # «Осталось» по разделам — те же деньги, что «План» − «Фактический
    # расход» этого экрана: зарплаты, разделы и статьи; у «Аренды офисов» с
    # декабря 2026 — платежи этого месяца, что ещё не оплачены, а копилка на
    # платежи следующего — своей строкой «На аренду …»; потраченное вне плана —
    # с минусом. Норма (с декабря 2026) делит их сумму, страница «Осталось»
    # (любого месяца) показывает их с тем, что внутри.
    rank = {"rent": 0, "save": 1, "auto": 2, "home": 3, "sim": 4, "ads": 9}
    if new and "rent" in secs:
        secs["rent"]["v"] -= save_left
        secs["save"] = dict(k="save", t="На аренду", v=save_left, ord=0)
    left_rows = [dict(k="salary", t="Зарплаты", v=calc._n(salary.get("plan")) - sal_fact)] + \
        [dict(k=s["k"], t=s["t"], v=s["v"]) for s in sorted(secs.values(), key=lambda s: (rank.get(s["k"], 5), s["ord"]))] + \
        [dict(k="off", t="Вне плана", v=-off_plan)]
    # целыми дирхамами, в сумме — ровно «Осталось» экрана (оно — целыми,
    # половина вверх); «На аренду …» — то же число на «Аренде офисов»
    fit = _fit([x["v"] for x in left_rows], int(math.floor(calc._n(calc._i(total - fact_all)) + 0.5)))
    left_rows = [dict(x, v=v) for x, v in zip(left_rows, fit)]
    if new:
        rent["save"] = next((x["v"] for x in left_rows if x["k"] == "save"), 0)
        rent["save_month"] = bn.next_month(month)
    # Страница «Осталось» (владелец, 17 дек 2026: «на что бы конкретно у меня
    # ещё остались деньги»): у раздела — люди, здания и статьи, целыми
    # дирхамами, в сумме — ровно число раздела; офис — первым, как на «Аренде
    # офисов», рент машин — первым, как «Аренда» в «Расходах на автомобили»
    its["salary"] = _left_people(salary, paid_by)
    for k in ("rent", "save"):
        its.get(k, []).sort(key=lambda x: not x["office"])
    its.get("auto", []).sort(key=lambda x: not x["car"])
    left_by = [dict(r, items=_left_fit(its.get(r["k"]) or [], r["v"])) for r in left_rows]
    return dict(lines=rows, salary=salary, rent=rent, auto=autog, home=home, car=car, ads=ads, sim=sim, total=calc._i(total), fact=calc._i(fact_all),
                left=calc._i(total - fact_all), off_plan=calc._i(off_plan),
                days=ndays, per_day=calc._i(total / ndays) if ndays and total else 0,
                norm_auto=legacy if new else auto, norm=legacy if new else calc._i(calc._n(norm)) if norm is not None else auto,
                norm_set=norm is not None, norm_legacy=legacy,
                prev_has=prev_has, empty=not lines, left_by=left_by,
                **({"_left": left_rows, "_prev": prev_sum} if new else {}))


# Порядок людей в «Зарплатах» на странице «Осталось» — группами, как на
# странице «Зарплаты»: офис, старший оператор, операторы, водители, ученики
_LEFT_ROLES = pay.ROLES


def _left_people(salary: dict, paid_by: dict) -> list:
    """«Зарплаты» на странице «Осталось»: каждому — его оклад в фонде месяца
    без выплаченного ему в этом месяце (выплаты, авансы и долги из РП — то
    же, что «Выплачено» на «Зарплатах»). Выплаченное тому, кого в фонде месяца
    нет, — его именем с минусом: эти деньги тоже ушли из «Осталось»."""
    rest = dict(paid_by)
    roles = list(_LEFT_ROLES)
    people = sorted(salary.get("people") or [],
                    key=lambda p: roles.index(p.get("role")) if p.get("role") in roles else len(roles))
    out = []
    for p in people:
        got = rest.pop(p.get("name") or "", 0.0)
        out.append(dict(t=p.get("name") or "", v=calc._n(p.get("plan")) - got, paid=calc._i(got)))
    return out + [dict(t=w or "Без имени", v=-got, paid=calc._i(got)) for w, got in rest.items() if got]


def _left_fit(items: list, target: int) -> list:
    """Статьи раздела на странице «Осталось» целыми дирхамами, в сумме — ровно
    число раздела (target — его целое из _fit): как _fit; сложились копейки
    выше target — лишние дирхамы снимаются со статей с самой малой дробью.
    Статьи, где ничего не осталось, не идут."""
    if not items:
        return []
    vals = [calc._n(x["v"]) for x in items]
    fit = _fit(vals, target)
    order = sorted(range(len(vals)), key=lambda i: vals[i] - math.floor(vals[i]))
    for j in range(max(0, sum(fit) - int(target))):
        fit[order[j % len(order)]] -= 1
    return [dict(x, v=v) for x, v in zip(items, fit) if v]


def _rp_offer(norm: float, cr_in: float, base: float, aside) -> float:
    """Предложение РП+ наличными: чего до нормы не хватило после крипты дня
    (крипты не меньше нормы — ноль), не больше выручки без доли Барракуды; до
    целого дирхама вверх: крипта бывает с копейками (USDT × 3.5), а наличные
    копейками не докладывают."""
    return float(min(math.ceil(max(0.0, calc._n(norm) - cr_in) - 1e-9), max(0.0, base - calc._n(aside))))


def _last_norm(book: dict) -> int:
    """Норма последнего распределённого дня месяца — для месяца, где дней к
    распределению уже не осталось; распределённых нет — последнего дня в учёте
    (у дня без выручки норма ни на что не легла)."""
    days = [r for r in book.get("days") or [] if not r.get("before")]
    r = next((r for r in reversed(days) if r.get("ok")), None) or (days[-1] if days else None)
    return calc._i(calc._n(r.get("norm"))) if r else 0


def _fit(vals: list, target: int) -> list:
    """Целые дирхамы строк, что в сумме дают target (то, что на экране): у
    каждой — вниз до целого, недостающие дирхамы — строкам с самой большой
    дробью (по одному). Каждая строка отличается от своего числа меньше чем на
    дирхам, сумма — ровно target."""
    if not vals:
        return []
    base = [math.floor(v) for v in vals]
    d = int(target) - sum(base)
    order = sorted(range(len(vals)), key=lambda i: -(vals[i] - base[i]))
    for j in range(max(0, d)):
        base[order[j % len(order)]] += 1
    return base


async def _norm_need(month: str, days: list, today: str, budget: dict, book: dict, left_days: list) -> dict:
    """Норма РП+ в день — счётом владельца (16 дек 2026, ~23:55 по Дубаю: «по
    плану … 395 тысяч … уже потратили 170 … осталось в бюджете 225 накопить до
    конца месяца … делим на оставшееся количество дней … сейчас 16 декабря …
    16. Учитывая ещё то, что у нас есть 67 тысяч уже … 225 тысяч минус 67 тысяч
    … делим на 16. Вот так вот должно всё считаться»): («Осталось» на «Бюджете»
    − уже есть) / дней до конца месяца, вверх до сотни.

    Осталось — то самое число экрана «Бюджет» (план − фактический расход); в
    плане у билдинга с датой — и копилка на следующий платёж. Строки
    «Осталось» по разделам — те же деньги, целыми дирхамами, в сумме — ровно
    «Осталось» экрана (_budget, _fit).

    Уже есть — РП сейчас, наличными и криптой (те же числа, что на экране
    «РП»), плюс «Барракуде из РП · не вернулось»: его возвращает РП+ сверх
    нормы, норма его не набирает (владелец, 24 окт 2026), — минус крипта
    сегодняшнего дня, пока он не распределён: она уже в РП и войдёт в его РП+.

    Дней — с сегодняшнего по последний день месяца; сегодня уже распределён —
    с завтрашнего. Прошедшие дни, которые ещё ждут распределения, — не в счёте
    (выручку распределяют назавтра: РП+ вчерашнего дня — доля сегодняшнего
    счёта, и норма следующих дней от него не меняется), но предложение РП+ у
    них — по этой норме. Месяц прошёл, а дни ещё ждут распределения (31-е
    распределяют 1-го) — делим на них: что не добрали, берёт их РП+ (крипта
    этих дней — так же, как сегодняшняя). Месяц впереди — РП ещё нет:
    осталось — весь план, есть — отложенное в прошлом месяце на его платежи."""
    first, last = days[0], days[-1]
    mode = "future" if first > today else "past" if last < today else "now"
    r0 = lambda x: int(math.floor(calc._n(x) + 0.5))      # целыми, половина — вверх, как на экране
    need = r0(budget.get("left"))
    rows = [dict(k=r["k"], t=r["t"], v=r["v"]) for r in budget.get("_left") or [] if r["v"]]
    safe = book.get("safe") or {}
    by_day = {r["day"]: r for r in book.get("days") or []}
    rest = [d for d in left_days if d >= today] or list(left_days)
    if mode == "future":
        rp = rp_cr = owed = cr_today = 0
        prev = r0(budget.get("_prev"))
        have = prev
    else:
        rp, rp_cr, owed = r0(safe.get("rp")), r0(safe.get("rp_cr")), r0(safe.get("rp_owed"))
        cr_today = r0(sum(calc._n((by_day.get(d) or {}).get("cr_in")) for d in rest if d <= today))
        prev = 0
        have = rp + rp_cr + owed - cr_today
    k = len(rest)
    return dict(mode=mode, rows=rows, sum=need, rp=rp, rp_cr=rp_cr, owed=owed, cr_today=cr_today,
                prev=prev, have=have, put=max(0, need - have), spare=max(0, have - need),
                days=k, norm=bn.norm(need, have, k),
                left=list(left_days), save_month=bn.next_month(month), prev_month=_prev_month(month))


# ── Зарплаты ─────────────────────────────────────────────────────────────────
async def _usd() -> dict:
    """Курс доллара для зарплат — только обменника. Своего курса месяца
    больше нет (владелец, 30 ноя 2026: «курс нельзя менять и бери его с
    обменника, просто отображай там, но не давай изменить»; накануне в поле
    вместо 3,6655 ушло 36655). Поле usd в документах месяцев осталось с тех
    времён и не читается. usd_auto — курс обменника; None — курса не было ни
    разу, тогда usd = USD_FALLBACK."""
    auto = None
    try:
        import rates
        r = await rates.get_rates()
        row = next((x for x in (r.get("rates") or []) if x.get("code") == "USD"), None)
        if row:
            # Зарплата в долларах — по цене, за которую доллар продаёт обменник
            # (Al Ansari, 19 сен 2026: 3.677): столько стоит купить эти доллары.
            # До 19 сен здесь был курс перевода с витрины (3.6805).
            auto = float(row.get("cash_buy_aed") or row.get("cash_aed") or row.get("aed") or 0) or None
            # Владелец, 23 сен 2026: «в зарплатах до сих пор число до тысячных,
            # надо до сотых». Режем сотые без округления — как в «Курсе валют».
            # Курс не только показывается, но и считает: округли мы его на одном
            # экране, сумма в дирхамах перестала бы сходиться с тем, что видно
            # (2 000 $ по 3.67 — это 7 340, а не 7 354).
            if auto:
                auto = math.floor(round(auto * 10000) / 100) / 100
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] курс доллара не прочитан: {e}")
    return dict(usd=auto or USD_FALLBACK, usd_auto=auto)


ROLE_RU = {"senior": "старший оператор", "operator": "оператор",
           "driver": "водитель", "other": "вписан руками", "trainee": "ученик"}
# Чем уточняем имя оператора, у которого есть тёзка-водитель.
ROLE_KEY = {"senior": "старший", "operator": "оператор"}


def _removed(d: dict) -> bool:
    """Убран из зарплат кнопкой «Убрать из зарплат» (hidden): в ведомости,
    бюджете и листе премий его нет, как и раньше. Уехал ли он — вопрос периодов
    работы: убранный с закрытым периодом стоит в архиве уехавших (_away_rows по
    _people(hidden=True)), и «Вернулся» снимает hidden; убранный без отъезда
    (старые офисные записи без периодов) — нигде. Водителя, который стоит на
    районе, пометка не прячет (_drivers_here)."""
    return bool(d.get("hidden"))


# hidden и след первой версии архива (hidden_from / hidden_at / gone) — снимаются вместе
HIDDEN_MARKS = ["hidden", "hidden_from", "hidden_at", "gone"]


def _drivers_here(by_name: dict) -> set:
    """Водители, которые сейчас стоят на районах: есть в реестре и не в отъезде —
    тот же ответ, что на странице «Кто на каком районе» (уехавших и она узнаёт по
    этим же периодам, config_staff.sync_away). by_name — {имя: запись зарплат}.

    Владелец, 27 дек 2026: «почему не синхронизировано у нас, кто на каком районе,
    вместе с зарплатной ведомостью?» Водителя убрали из зарплат, а уехавшим не
    отметили: на районе он стоял, а ни в ведомости, ни в архиве его не было —
    районы пометку hidden не читают. Теперь кто на районе — тот в ведомости."""
    import config_staff as staff
    try:
        names = {str(d.get("name")) for d in staff.all_drivers() if d.get("name")}
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] водители не прочитаны: {e}")
        return set()
    today = _biz_day()
    return {n for n in names if not _away_of((by_name.get(n) or {}).get("work"), today)}


def _people(docs: list, dupes: list | None = None, hidden: bool = False) -> list[dict]:
    """Кто получает зарплату: люди из расписания плюс вписанные руками.

    Человек здесь — это его имя: и оклад, и штрафы, и авансы лежат под именем.
    Поэтому два РАЗНЫХ человека с одним именем в ведомость не помещаются:
    второй молча исчезал (владелец, 23 сен 2026: «где водитель Парвиз? не
    старший оператор, а водитель» — у нас Парвиз и старший, и водитель на
    Бизнес Бей, и Фарух оператор и водитель на JVC, всё это разные люди).
    Молчать об этом нельзя: пропавший человек — это человек без зарплаты.
    Кого не поместили — складываем в dupes, и STAR говорит о нём красным."""
    import config_staff as staff
    from config_offices import OFFICE_IDS
    docs = sorted(docs, key=lambda d: str(d.get("created") or d.get("at") or ""))
    by_name = {str(d.get("_id")): d for d in docs}
    out, seen = [], {}
    на_районах = _drivers_here(by_name)
    try:
        водители = {str(d.get("name")) for d in staff.all_drivers() if d.get("name")}
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] водители не прочитаны: {e}")
        водители = set()

    def ключ(name, role):
        """Под каким именем человек живёт в ведомости.

        Имя отдаём ВОДИТЕЛЮ: по имени водителя ходит вся автоматика — смены,
        штрафы, урезанное питание, чай, удержания за бой. У оператора и
        старшего автоматики нет, только вписанное руками, поэтому тёзка-
        оператор живёт под уточнённым ключом: «Парвиз · старший». На экране
        он всё равно «Парвиз» — роль и так написана над списком.

        Уже заведённый ключ не меняем, даже если тёзка-водитель уволится:
        иначе оклад и авансы повисли бы в пустоте."""
        if role not in ROLE_KEY or not name:
            return name
        q = f"{name} · {ROLE_KEY[role]}"
        if q in by_name:
            return q
        return q if name in водители else name

    def add(name, role, title=None, roster=False, **kw):
        if not name:
            return
        if name in seen:
            # Жалуемся только на двоих ИЗ РАСПИСАНИЯ: это разные живые люди с
            # одним именем, и второму деньги считать негде. Повтор из карточек
            # (человека вписали руками, а потом он появился в расписании) —
            # тот же самый человек, и говорить не о чем.
            было = seen[name]
            if dupes is not None and roster and было["roster"] \
                    and not any(x["name"] == name and x["lost"] == role for x in dupes):
                dupes.append({"name": name, "kept": было["role"], "lost": role,
                              "kept_ru": ROLE_RU.get(было["role"], было["role"]),
                              "lost_ru": ROLE_RU.get(role, role)})
            return
        d = by_name.get(name) or {}
        seen[name] = {"role": d.get("role") or role, "roster": roster}
        if _removed(d) and not hidden and name not in на_районах:
            return                                # hidden=True — вместе с убранными (архив)
        out.append(dict(name=name, title=title or name, role=d.get("role") or role,
                        manual=bool(d.get("manual")),
                        pnote=d.get("note") or "", work=pay.work_clean(d.get("work")), **kw))
    # Сначала те, кого вписали руками (руководство, старший), в порядке
    # добавления; потом расписание: старшие операторы, операторы, водители.
    # вписанный руками водитель — со своим районом (district, «Бюджет» пакета, 17 дек 2026); района
    # нет — как было, пустой список
    def свой(d):
        x = str(d.get("district") or "")
        return [x] if x and (d.get("role") or "") == "driver" else []
    for d in docs:
        if d.get("manual") and d.get("role") != "trainee":
            add(str(d.get("_id")), d.get("role") or "other", districts=свой(d))
    try:
        for s in staff.SENIOR_OPERATORS:
            add(ключ(s.get("name"), "senior"), "senior", title=s.get("name"),
                roster=True, districts=list(OFFICE_IDS))
        for o in staff.operators():
            if not o.get("senior"):
                add(ключ(o.get("name"), "operator"), "operator", title=o.get("name"),
                    roster=True, districts=list(o.get("districts") or []))
        for d in staff.all_drivers():
            add(d.get("name"), "driver", roster=True, districts=[d.get("district") or ""])
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] расписание не прочитано: {e}")
    for d in docs:
        if d.get("role") == "trainee":
            # Ученик (trainee.py): в реестре водителей его нет, район — по наставнику.
            import trainee as _tr
            add(str(d.get("_id")), "trainee", districts=[_tr.district_of(d)], mentor=_tr.info(d)["mentor"])
            continue
        add(str(d.get("_id")), d.get("role") or "other", districts=свой(d))
    # порядок руками (перетягиванием): у кого ord есть — по нему, остальные
    # остаются в прежнем порядке после них
    ords = {str(d.get("_id")): d.get("ord") for d in docs if d.get("ord") is not None}
    out.sort(key=lambda p: (p["name"] not in ords, ords.get(p["name"], 0)))
    return out


async def _pay_plan(month: str, ndays: int, usd: float, entries: list | None = None) -> dict:
    """Зарплатный фонд месяца — из людей и их окладов: оклад в месяц как есть,
    ставка в день × дни месяца, доллары по курсу. Это и есть статья «Зарплаты»
    бюджета: не число, вписанное отдельно, а список людей.

    Уехал «без выплаты» (pay.work_nopay) — дни этого приезда в фонд не идут:
    платить за них не будут. Что за месяц ему уже выплатили — в фонде остаётся
    (entries — записи месяца, если они уже прочитаны: выплаты без pay_month)."""
    paid_by: dict | None = None

    async def выплачено(name: str) -> float:
        # читаем один раз и только если в месяце есть уехавший «без выплаты»
        nonlocal paid_by
        if paid_by is None:
            paid_by = {}
            try:
                rows = await db.fin_entries_where({"kind": "salary", "pay_month": month})
            except Exception as e:                    # noqa: BLE001
                log.warning(f"[fin] выплаты {month} не прочитаны: {e}")
                rows = []
            seen = {str(e.get("_id")) for e in rows}
            rows += [e for e in entries or [] if e.get("kind") == "salary" and not e.get("pay_month")
                     and str(e.get("_id")) not in seen]
            for e in rows:
                if e.get("who"):
                    paid_by[e["who"]] = paid_by.get(e["who"], 0.0) + calc._n(e.get("amount"))
        return paid_by.get(name, 0.0)

    try:
        docs = await db.fin_people_get()
        mdocs = await db.fin_pay_months_upto(month)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] оклады не прочитаны: {e}")
        docs, mdocs = [], []
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    by_name: dict = {}
    for d in mdocs:
        by_name.setdefault(str(d.get("name")), []).append(d)
    people, total = [], 0.0
    for p in _people(docs):
        eff = pay.effective({**p, "_month": month}, by_name.get(p["name"]) or [])
        rate = calc._n(eff.get("rate"))
        unit = eff.get("unit") if eff.get("unit") in pay.UNITS else "month"
        cur = eff.get("cur") if eff.get("cur") in pay.CURS else "AED"
        rate_aed = rate * (usd if cur == "USD" else 1.0)
        # Оклад в месяц — за дни на работе (периоды «вышел — уехал»); ставка
        # в день — на дни на работе, а без периодов на все дни месяца.
        w = pay.work_in(p.get("work"), month)
        if w["set"] and not w["days"]:
            continue                              # в этом месяце его нет — в архиве, а не в фонде
        plan = rate_aed * w["share"] if unit == "month" else rate_aed * (w["days"] if w["set"] else ndays)
        np_days = pay.work_nopay(p.get("work"), month)
        if np_days:
            void = plan * min(1.0, np_days / w["days"])
            plan = plan - void + min(void, await выплачено(p["name"]))
            if plan <= 0 and np_days >= w["days"]:
                continue                          # уехал без выплаты и за месяц ничего не получал — в фонде его нет
        total += plan
        # водителю — его район: в бюджете водители лежат по районам, как везде; ученику — район
        # наставника (trainee.district_of): в «Бюджете» пакета (17 дек 2026) он среди водителей
        dist = (p.get("districts") or [""])[0] if p["role"] in ("driver", "trainee") else ""
        people.append(dict(name=p["name"], role=p["role"], role_t=pay.ROLE_T.get(p["role"], ""),
                           manual=bool(p.get("manual")),
                           district=dist, district_code=OFFICE_CODES.get(dist, ""),
                           district_name=OFFICE_NAMES.get(dist, ""),
                           rate=None if eff.get("rate") is None else calc._i(rate),
                           unit=unit, cur=cur, rate_aed=calc._i(rate_aed), plan=calc._i(plan),
                           work_set=w["set"], work_days=w["days"], month_days=w["of"],
                           work_spans=w["spans"]))
    # районы по порядку — для «Бюджета» пакета (17 дек 2026): водители по районам и выбор района
    # у нового водителя
    from config_offices import OFFICES
    return dict(plan=calc._i(total), people=people, n=len(people),
                set_n=sum(1 for x in people if x["rate"] is not None), usd=usd,
                districts=[dict(id=o["id"], code=o["code"], name=o["name"]) for o in OFFICES])


def _days_auto(people: list, work: dict, shifts: list) -> dict:
    """Дней по приложению: водитель — отметки «работал», оператор — дни, когда
    открывалась смена его района, старший — дни, когда работал хоть один район."""
    by_d: dict = {}
    all_days: set = set()
    for day, district in shifts:
        by_d.setdefault(district, set()).add(day)
        all_days.add(day)
    out = {}
    for p in people:
        if p["role"] == "driver":
            out[p["name"]] = work.get(p["name"], 0)
        elif p["role"] == "operator":
            ds: set = set()
            for d in p.get("districts") or []:
                ds |= by_d.get(d, set())
            out[p["name"]] = len(ds)
        elif p["role"] == "senior":
            out[p["name"]] = len(all_days)
        else:
            out[p["name"]] = 0
    return out


def _trainee_rows(res: dict, docs: list, stats: dict, today: str) -> None:
    """Ученики в ведомости месяца (trainee.py). Месяц, в котором человек был
    только учеником, — в разделе «Ученики», кем бы он ни стал после; в месяце
    повышения он уже водитель, с окладом за дни водителем. У каждой такой
    строки — trainee: наставник, район, сколько дней шло питание и сумма (не
    начисление: питание — расход района, в «к выплате» его нет)."""
    import trainee as _tr
    import config_staff as staff
    by_doc = {str(d.get("_id")): d for d in docs}
    try:
        home = staff.district_map()
    except Exception:                             # noqa: BLE001
        home = {}
    for r in res["people"]:
        if not (r.get("tr_days") or r.get("role") == "trainee"):
            continue
        if r.get("tr_days") and not r.get("work_days"):
            r["role"] = "trainee"
        v = _tr.view(by_doc.get(r["name"]) or {"_id": r["name"]}, today, home)
        st = (stats or {}).get(r["name"]) or {}
        r["trainee"] = {"mentor": v["mentor"], "mentor_away": v["mentor_away"], "district": v["district"],
                        "district_code": v["district_code"], "now": v["now"], "arrived": v["arrived"],
                        "promoted": v["promoted"], "meal": _tr.MEAL,
                        "meal_days": int(st.get("days") or 0), "meal_off": int(st.get("off") or 0),
                        "meal_sum": int(st.get("sum") or 0)}
    order = {x: i for i, x in enumerate(pay.ROLES)}
    res["people"].sort(key=lambda r: order.get(r["role"], 9))


async def _pay_rows(month: str, days: list[str], today: str, entries: list, work: dict, usd: float) -> dict:
    """Зарплаты месяца посчитанными — и то, из чего они сложились: res — ведомость (люди и итоги), docs —
    записи людей, items — удержания и премии, snaps — снимки выплат, dupes — тёзки, people — кого считали."""
    try:
        docs = await db.fin_people_get()
        mdocs = await db.fin_pay_months_upto(month)
        # Удержания по списаниям — в ту же ведомость, что штрафы: иначе «к
        # выплате» у старшего и у водителя врало бы на сумму боя.
        items = list(await db.fin_pay_items_get()) + await writeoff_holds()
        shifts = await db.shift_days_worked(days[0], min(days[-1], today))
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] зарплаты не прочитаны: {e}")
        docs, mdocs, items, shifts = [], [], [], []
    dupes: list = []
    people = _people(docs, dupes)
    by_name: dict = {}
    for d in mdocs:
        by_name.setdefault(str(d.get("name")), []).append(d)
    # выплата относится к месяцу, за который платят (pay_month), а не к дню,
    # когда деньги вышли из фонда: зарплату за август платят в сентябре
    try:
        paid_rows = await db.fin_entries_where({"kind": "salary", "pay_month": month})
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] выплаты не прочитаны: {e}")
        paid_rows = []
    seen_ids = {str(e.get("_id")) for e in paid_rows}
    paid_rows += [e for e in entries if e.get("kind") == "salary" and not e.get("pay_month")
                  and str(e.get("_id")) not in seen_ids]
    payouts: dict = {}
    for e in paid_rows:
        if e.get("who"):
            payouts.setdefault(e["who"], []).append(_entry_view(e, {}))
    # Снимок расчёта лежит в самой записи выплаты (pay_sheet). Рассчитались — доллар у человека остаётся по
    # тому курсу, по которому ему выплатили: сегодняшний курс закрытую зарплату не двигает.
    snaps = {str(e.get("_id")): e["sheet"] for e in paid_rows if isinstance(e.get("sheet"), dict)}
    fx = {}
    for name, es in payouts.items():
        shut = pay_sheet.closing(es, snaps, month) if snaps else None
        if shut and pay._n(shut.get("usd")) > 0:
            fx[name] = pay._n(shut["usd"])
    # люди, которых нет в расписании, но у кого есть выплаты или удержания —
    # тоже в списке, чтобы деньги не пропали из виду
    known = {p["name"] for p in people}
    hidden = {str(d.get("_id")) for d in docs if _removed(d)}
    for name in list(payouts) + [it.get("name") for it in items]:
        if name and name not in known and name not in hidden:
            known.add(name)
            people.append(dict(name=name, role="other", manual=True, pnote="", districts=[]))
    res = pay.payroll(people, month, by_name, _days_auto(people, work, shifts), items, payouts, usd, fx)
    return dict(res=res, docs=docs, items=items, snaps=snaps, dupes=dupes, people=people)


def _pay_sheet_of(r: dict, got: dict, month: str) -> dict:
    """Расклад человека строками для «РП−» → «Зарплаты». Не сошёлся — страница покажет сумму без строк, а
    книга от этого не падает."""
    try:
        return pay_sheet.build(r, pay_sheet.index(got["items"], r["name"]), got["snaps"], month)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] расклад зарплаты {r.get('name')} за {month} не собран: {e}")
        return pay_sheet.bare(r)


async def _payroll(month: str, days: list[str], today: str, entries: list,
                   work: dict, usd: float, tr: dict | None = None) -> dict:
    got = await _pay_rows(month, days, today, entries, work, usd)
    res, docs, items, dupes, people = got["res"], got["docs"], got["items"], got["dupes"], got["people"]
    # Уехавший (или ещё не вышедший) — в архиве, а не в ведомости: в месяце без
    # единого дня на работе и без движения денег его строки нет; месяцы, где он
    # работал или получал, остаются как были (владелец, 30 ноя 2026: «суть была
    # в том, что те, кто в отъезде / уволены, — в архиве», а не «в отъезде · 0»).
    res["people"] = [r for r in res["people"] if not _idle_row(r, today)]
    for r in res["people"]:
        p = next((x for x in people if x["name"] == r["name"]), {})
        r["pnote"] = p.get("pnote", "")
        r["sheet"] = _pay_sheet_of(r, got, month)
    try:
        _trainee_rows(res, docs, tr or {}, today)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] ученики в ведомости не разобраны: {e}")
    # Штрафы, которые сформировала программа (fines_auto): ждущие — в окошко
    # «Штрафы, требующие решения», не назначенные — в историю с исходом.
    import fines_auto
    # Одно имя на двоих — красной строкой в ведомости: человек, которого в ней
    # нет, зарплату не получит, а штраф однофамильца упадёт на чужую строку.
    res["dupes"] = dupes
    # Сколько человек в отъезде — счёт на входе в архив с ведомости.
    res["archived"] = len(_away_rows(_people(docs, None, True), today))
    res["pending"] = await fines_auto.pending()
    res["history"] = _penalty_history(items, month, decided=await fines_auto.decided())
    # Правила штрафов — те же, что на экране «Правила»: лист берёт нарушения
    # и суммы отсюда, а не из кода приложения.
    import fine_rules
    res["rules"] = await fine_rules.get()
    return res


async def writeoff_holds(name: str = "") -> list:
    """Удержания по списаниям — теми же записями, что штрафы и удержания из
    «Финансов», но считаются с самих списаний (writeoffs.comp), а не хранятся
    второй раз: одно событие — одно место (владелец, 14 сен 2026: «удержания
    тоже минусуй водителям зарплату»). Снял удержание в списании — запись
    исчезает и отсюда. Всё сразу в месяц списания, без графика."""
    try:
        rows = await db.writeoff_comps(name)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] удержания по списаниям не прочитаны: {e}")
        return []
    out = []
    for r in rows:
        c = r.get("comp") or {}
        if not int(c.get("amount") or 0):
            continue
        day = str(r.get("day") or "")[:10] or str(r.get("at") or "")[:10]
        kind = str(r.get("kind") or "списание").strip()
        what = (f"{kind[:1].upper()}{kind[1:]} · {r.get('name') or r.get('item') or 'товар'}"
                f" × {int(r.get('qty') or 0)}")
        parts = c.get("split") or [{"who": c.get("who") or "", "amount": c.get("amount")}]
        for i, part in enumerate(parts):
            who = str(part.get("who") or "").strip()
            amount = int(part.get("amount") or 0)
            if not who or amount <= 0 or (name and who != name):
                continue
            out.append({"_id": f"wo:{r.get('_id')}:{i}", "name": who, "kind": "hold",
                        "amount": amount, "per_month": 0, "from": day[:7], "day": day,
                        "note": c.get("note") or "", "reason": what,
                        "by": c.get("by_name") or "", "at": c.get("at") or r.get("at"),
                        "src": "writeoff", "wid": r.get("_id")})
    return out


async def _month_read(month: str) -> tuple:
    """Что нужно ведомости месяца без всей книги (выручки, поставок, сейфа): дни, записи, смены, питание
    учеников, курс доллара."""
    days = _month_days(month)
    try:
        entries = await db.fin_entries_get(days[0], days[-1])
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] записи {month} не прочитаны: {e}")
        entries = []
    try:
        sp = await _spend(days)
        work, tr = sp.get("_work", {}), sp.get("_tr", {})
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] дни работы {month} не прочитаны: {e}")
        work, tr = {}, {}
    return days, entries, work, tr, (await _usd())["usd"]


async def pay_month(month: str) -> dict:
    """Ведомость одного месяца без всей книги: для «следующего месяца» в профиле водителя — сколько он
    получит, если часть или всю зарплату уже выдали наперёд."""
    days, entries, work, tr, usd = await _month_read(month)
    return await _payroll(month, days, _biz_day(), entries, work, usd, tr)


async def _pay_one(month: str, name: str) -> tuple:
    """Один человек месяца на этот миг: (строка ведомости или None, всё посчитанное — _pay_rows)."""
    days, entries, work, _, usd = await _month_read(month)
    got = await _pay_rows(month, days, _biz_day(), entries, work, usd)
    return next((r for r in got["res"]["people"] if r["name"] == name), None), got


async def _pay_snap(month: str, doc: dict) -> dict:
    """Снимок расчёта для выплаты doc — ложится в неё же, одной записью: {"sheet": …} или пусто. Не собрался —
    деньги всё равно записываются: выплата без снимка читается как сделанные до него."""
    try:
        r, got = await _pay_one(month, doc["who"])
        if r:
            return {"sheet": pay_sheet.snap(r, pay_sheet.index(got["items"], r["name"]), month, doc)}
        log.warning(f"[fin] снимок выплаты {doc['who']} за {month}: человека нет в ведомости")
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] снимок выплаты {doc.get('who')} за {month} не собран: {e}")
    return {}


async def pay_open(month: str, name: str, iid: str) -> bool:
    """Ещё можно пересмотреть запись со страницы «Зарплата»? Со времени, как её открыли, человеку могли
    выплатить — в закрытом расчёте записи уже не меняют."""
    r, got = await _pay_one(month, name)
    return bool(r) and pay_sheet.open_rec(_pay_sheet_of(r, got, month), iid)


async def person_card(name: str, month: str) -> dict:
    """Зарплата и списания одного человека за месяц — для профиля в приложении
    водителя. Отдаём только его: чужие суммы туда не попадают."""
    book = await build(month)
    pay_ = book.get("pay") or {}
    p = next((x for x in (pay_.get("people") or []) if x.get("name") == name), None)
    try:
        raw = [i for i in await db.fin_pay_items_get() if str(i.get("name") or "") == name]
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] удержания {name} не прочитаны: {e}")
        raw = []
    raw += await writeoff_holds(name)              # удержания по бою, браку, утере
    items, fines, holds, cnt = [], 0.0, 0.0, 0
    for it in sorted(raw, key=lambda x: str(x.get("at") or x.get("day") or ""), reverse=True):
        if it.get("kind") == "bonus":
            continue
        sch = pay.schedule(it, month)
        gone = bool(it.get("cancelled_at"))
        due = 0.0 if gone else sch["due"]
        if due > 0:
            cnt += 1
            if it.get("kind") == "fine":
                fines += due
            else:
                holds += due
        items.append(dict(id=str(it.get("_id")), kind=it.get("kind"), t=pay.KINDS.get(it.get("kind"), ""),
                          amount=pay._i(pay._n(it.get("amount"))), per_month=pay._i(pay._n(it.get("per_month"))),
                          day=it.get("day") or "", at=str(it.get("at") or ""),  # время — в историю списаний
                          start=str(it.get("from") or "")[:7],
                          reason=it.get("reason") or "", note=it.get("note") or "",
                          due=pay._i(due), left=0 if gone else sch["after"], done=False if gone else sch["done"],
                          cancelled=gone, src=it.get("src") or "", wid=it.get("wid") or "",
                          **({"auto": it["auto"], "text": it.get("reason") or ""} if it.get("auto") else {})))
    # Решения по тому, что сформировала программа: прощённое и урезанное
    # питание — строками в той же истории (из зарплаты они не вычитаются).
    import fines_auto
    items = sorted(items + await fines_auto.for_person(name), key=lambda x: str(x.get("at") or x.get("day") or ""),
                   reverse=True)
    out = dict(month=month, name=name, fines=pay._i(fines), holds=pay._i(holds),
               month_total=pay._i(fines + holds), month_count=cnt, items=items,
               usd=pay_.get("usd"), found=bool(p))
    # Премия за стаж — человеку в его же приложении: сколько он наработал,
    # что уже получил и когда будет следующая (владелец, 23 сен 2026: «это всё
    # ещё надо подвязать к водителям, чтобы они видели, когда у них какая
    # премия»). Чужого здесь нет: только он сам.
    try:
        import tenure
        if p and (p.get("role") or "") in tenure.ROLES:
            out["tenure"] = tenure.driver_view(tenure.state(p, raw, _biz_day()))
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] премия за стаж {name} не посчитана: {e}")
    for k in ("role", "rate", "rate_aed", "unit", "cur", "days", "days_auto", "days_set",
              "accrued", "plus", "minus", "to_pay", "paid", "left", "debt", "payouts",
              "bonus_month", "bonus_due", "bonus_once", "advance", "loan",
              "work_set", "work_days", "month_days", "work_spans"):
        out[k] = (p or {}).get(k)
    # На работе ли сейчас и с какого числа — «Работает с …» в профиле; дальше
    # к этому привяжется всё, что зависит от выхода на работу.
    out["work_now"] = pay.work_now((p or {}).get("work"), _biz_day())
    # Авансы месяца — строками: «зарплата наперёд» или «часть зарплаты», когда
    # выдан и сколько снимается в этом месяце.
    out["advances"] = [dict(id=r.get("id"), t=r.get("t"), mode=r.get("mode") or "", amount=r.get("amount"),
                            due=r.get("due"), day=r.get("day") or "", start=r.get("start") or "",
                            after=r.get("after"))
                       for r in ((p or {}).get("items") or []) if r.get("kind") == "advance" and r.get("due")]
    # Следующий месяц: оклад, премия и что уже выдано наперёд (владелец, 19 сен
    # 2026: «сколько в следующем с учётом того, что часть или всю зарплату
    # выплатили уже в прошлом месяце»).
    nxt = pay.next_month(month)
    try:
        q = next((x for x in ((await pay_month(nxt)).get("people") or []) if x.get("name") == name), None)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] следующий месяц {name}: {e}")
        q = None
    out["next"] = None if not q else dict(
        month=nxt, accrued=q.get("accrued"), plus=q.get("plus"), bonus_month=q.get("bonus_month"),
        advance=q.get("advance"), fines=q.get("fines"), holds=(q.get("holds") or 0) + (q.get("loan") or 0),
        to_pay=q.get("to_pay"), unit=q.get("unit"),
        advances=[dict(t=r.get("t"), mode=r.get("mode") or "", due=r.get("due"), day=r.get("day") or "")
                  for r in (q.get("items") or []) if r.get("kind") == "advance" and r.get("due")])
    out["role_t"] = {"driver": "Водитель", "operator": "Оператор",
                     "senior": "Старший оператор", "other": "Старший"}.get((p or {}).get("role") or "", "")
    return out


def _penalty_history(items: list, month: str, limit: int = 60, decided: list | None = None) -> list:
    """История штрафов и удержаний для «Штрафов/авансов/долгов»: последние
    сверху, отменённые и пересмотренные — с пометкой. От людей не зависит: кого
    убрали из зарплат, того штрафы тоже видно. decided — решения по тому, что
    сформировала программа (fines_auto), у которых нет записи в зарплатах:
    «не назначать / не урезать» (declined) и «урезать питание» (meal) — в
    истории они с исходом."""
    import fines_auto
    out = []
    # решение стоит в истории по времени решения, как штраф — по времени записи
    dec = [dict(d, _dec=True, at=d.get("decided_at") or d.get("at")) for d in (decided or [])]
    for it in sorted(list(items) + dec, key=lambda x: str(x.get("at") or x.get("day") or ""), reverse=True):
        if it.get("_dec"):
            meal = fines_auto.action_of(it.get("kind") or "") == "meal"
            out.append(dict(id="auto:" + str(it.get("_id")), name=it.get("name") or "", kind="fine",
                            t=pay.KINDS["fine"], per_month=0, start="", day=it.get("day") or "",
                            amount=(fines_auto.MEAL_FROM - fines_auto.MEAL_TO) if meal
                            else pay._i(pay._n(it.get("amount"))),
                            note="", reason=fines_auto.full_text(it),
                            by=it.get("decided_by") or "", cancelled=False, cancelled_by="",
                            cancelled_day="", revised=False, revised_by="", src="", wid="", was=None,
                            left=0, done=False, auto=it.get("kind") or "",
                            declined=it.get("status") == "declined", meal=meal))
            if len(out) >= limit:
                break
            continue
        if it.get("kind") not in pay.PENALTY_KINDS:
            continue
        out.append(pay.penalty_view(it, month))
        if len(out) >= limit:
            break
    return out


# ── Месяц целиком ────────────────────────────────────────────────────────────
async def _opening(month: str, depth: int = 0) -> dict:
    """Переносы месяца: что вписано руками — главнее; остальное берём из
    закрытия прошлого месяца, если он вообще вёлся."""
    doc = await db.fin_month_get(month)
    explicit = {k: doc.get(k) for k in OPEN_FIELDS if doc.get(k) is not None}
    carried: dict = {}
    if depth < 6:
        prev = _prev_month(month)
        prev_doc = await db.fin_month_get(prev)
        cache = prev_doc.get("carry_cache")
        if isinstance(cache, dict) and "np_open" in cache:
            # закрытый месяц уже считали: его закрытие лежит в его же документе
            # и стирается любой правкой этого или более раннего месяца (_touch)
            carried = dict(cache)
        else:
            days = _month_days(prev)
            touched = bool(prev_doc) or bool(await db.fin_days_get(days[0], days[-1])) \
                or bool(await db.fin_entries_get(days[0], days[-1]))
            if touched:
                book = await build(prev, depth + 1, light=True)
                carried = calc.carry_from(book)
                if prev < _biz_day()[:7]:
                    try:
                        await db.fin_month_set(prev, {"carry_cache": carried})
                    except Exception as e:            # noqa: BLE001
                        log.warning(f"[fin] кэш переноса {prev} не записан: {e}")
    opening = {**{k: v for k, v in carried.items() if v is not None}, **explicit}
    if opening.get("np_open") is None and (doc.get("carry_np") is not None or doc.get("storage") is not None):
        opening["np_open"] = calc._n(doc.get("carry_np")) + calc._n(doc.get("storage"))   # старые поля
    # Вписанное руками главнее переноса целиком: если ЧП на начало вписали,
    # перенос прошлого месяца («должно быть») — это оно же, а не хвост месяца,
    # который не вели (14 окт 2026: сентябрь без прихода с четырьмя зарплатами
    # давал октябрю −60 200 при вписанном ЧП 0).
    if "np_open" in explicit:
        opening["carry_np"] = calc._n(explicit["np_open"])
    import fin_start
    start = await fin_start.get()
    return {"opening": opening, "explicit": explicit, "carried": carried,
            "note": doc.get("note") or "", "doc": doc, "start": start}


def _entry_view(e: dict, line_names: dict) -> dict:
    lid = e.get("line") or ""
    return {"id": e.get("_id"), "amount": e.get("amount"), "comment": e.get("comment") or "",
            "who": e.get("who") or "", "line": lid, "line_name": line_names.get(lid, ""),
            "kind": e.get("kind") or "", "kind_t": {"salary": "Зарплата", "advance": "Аванс",
                                                    "loan": "Долг"}.get(e.get("kind") or "", ""),
            "item": e.get("item") or "", "by": e.get("by") or "", "at": str(e.get("at") or ""),
            "day": e.get("day") or "", "pay_month": e.get("pay_month") or "", "photo": bool(e.get("photo")),
            # метка снимка чека: у каждого приложенного позже снимка своя (у чека, снятого при записи
            # расхода, пустая). Чек можно убрать и приложить другой — по метке страница не покажет прежний
            "photo_tag": str(e.get("photo_tag") or "") if e.get("photo") else "",
            # «чека нет» — сказано при записи расхода из РП; приложенный позже чек отметку снимает
            "no_receipt": bool(e.get("no_receipt")) and not e.get("photo"),
            "route_from": e.get("route_from") or "", "route_to": e.get("route_to") or "",
            # заправка: какую машину заправили — id и подпись на день записи
            "car": e.get("car") or "", "car_t": e.get("car_t") or "",
            "src": e.get("src") or "",
            # перевод между стопками: откуда и куда
            "from": e.get("from") or "", "to": e.get("to") or "",
            # чем платили: расход из РП, перевод РП ⇄ ЧП, выплата из ЧП —
            # наличными или криптой с кошелька
            "pay": e.get("pay") or "",
            # из отчёта владельца кошелька (wallet_ledger): ключ строки журнала;
            # статья угадана по словам и ещё не подтверждена — wal_guess=False
            "wal": e.get("wal") or "", "wal_guess": e.get("wal_guess") is not False,
            # зарплата из наличных на руках у водителя: за какую смену и какой
            # записью расхода водителя она вычтена
            "hands_day": e.get("hands_day") or "", "hands_extra": e.get("hands_extra") or "",
            # комиссия вывода: вся (в USDT и дирхамах), наша половина; у строки
            # расхода — к какому выводу
            "fee_usdt": e.get("fee_usdt") or 0, "fee": e.get("fee") or 0,
            "fee_ours": e.get("fee_ours") or 0,
            "fee_entry": e.get("fee_entry") or "", "fee_of": e.get("fee_of") or "",
            # депозит (владелец, 4 окт 2026): у расхода — отметка; у прихода —
            # какой депозит возвращён и сколько при этом удержали
            "deposit": bool(e.get("deposit")), "dep_of": e.get("dep_of") or "", "lost": e.get("lost") or 0,
            # сколько из суммы покрыто депозитом/авансом, который уже лежал у контрагента
            "dep_use": e.get("dep_use") or 0}


async def _deposits() -> list:
    """Все депозиты книги (владелец, 4 окт 2026): внесено расходом РП с отметкой
    «депозит», возвращено записями Доп. РП+ (src=deposit, dep_of). За все
    месяцы: депозит ренткара живёт дольше месяца. Открытые — сверху."""
    try:
        paid = await db.fin_entries_where({"book": "rp", "deposit": True})
        back = await db.fin_entries_where({"book": "in", "src": "deposit"})
        # списано в оплату (владелец, 5 окт 2026): расходы, покрытые депозитом —
        # у каждого записано, из каких депозитов и сколько (dep_uses)
        spent = await db.fin_entries_where({"book": "rp", "dep_uses": {"$exists": True}})
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] депозиты не прочитаны: {e}")
        return []
    by: dict = {}
    for r in back:
        b = by.setdefault(str(r.get("dep_of") or ""), {"back": 0.0, "lost": 0.0, "used": 0.0, "last": ""})
        b["back"] += calc._n(r.get("amount")); b["lost"] += calc._n(r.get("lost"))
        b["last"] = max(b["last"], str(r.get("day") or ""))
    for r in spent:
        for u in (r.get("dep_uses") or []):
            b = by.setdefault(str(u.get("of") or ""), {"back": 0.0, "lost": 0.0, "used": 0.0, "last": ""})
            b["used"] += calc._n(u.get("amount"))
            b["last"] = max(b["last"], str(r.get("day") or ""))
    out = []
    for e in paid:
        b = by.get(str(e.get("_id")), {"back": 0.0, "lost": 0.0, "used": 0.0, "last": ""})
        amount = calc._n(e.get("amount"))
        left = max(0.0, amount - b["back"] - b["lost"] - b["used"])
        ln = await db.fin_budget_line_get(str(e.get("line"))) if e.get("line") else None
        out.append({"id": e.get("_id"), "day": e.get("day") or "", "at": str(e.get("at") or ""),
                    "amount": calc._i(amount),
                    "comment": e.get("comment") or "", "who": e.get("who") or "",
                    "line": e.get("line") or "", "line_name": (ln or {}).get("name") or "",
                    "group": _line_group(ln) if ln else "",
                    "back": calc._i(b["back"]), "lost": calc._i(b["lost"]), "used": calc._i(b["used"]),
                    "left": calc._i(left), "last": b["last"], "open": left > 0.005})
    out.sort(key=lambda x: x["day"], reverse=True)
    out.sort(key=lambda x: not x["open"])
    return out


async def _line_deposits(ln: dict) -> list:
    """Открытые депозиты/авансы статьи — за все месяцы, старые первыми. Статья
    живёт по месяцам своим id, поэтому сшиваем по id и по названию (депозит
    ренткару внесли в сентябре — списывают в октябре)."""
    name = str((ln or {}).get("name") or "")
    lid = str((ln or {}).get("_id") or "")
    rows = [x for x in await _deposits() if x["open"] and (x["line"] == lid or (name and x["line_name"] == name))]
    rows.sort(key=lambda x: (x["day"], x.get("at") or "", x["id"]))      # старые первыми: день, затем время записи
    return rows


def _dep_allocate(amount: float, rows: list) -> list:
    """Разложить списание по открытым депозитам статьи — старые первыми:
    [{of: id депозита, amount}]. Больше остатка не раскладывается."""
    out, rest = [], float(amount)
    for x in rows:
        if rest <= 0.005:
            break
        take = min(rest, calc._n(x.get("left")))
        if take > 0.005:
            out.append({"of": x["id"], "amount": calc._i(take)})
            rest -= take
    return out


# Предложение Барракуде — круглой суммой (владелец, 12 дек 2026: «сделай так
# чтобы распределение округляло барракуду до 500/1000 в большую стооону /
# допустим если 12340 - то пусть предлагает сразу 12500 / если 12549 - пусть
# сразу 13000»). Половина выручки дня целыми дирхамами вниз, как и раньше, — и
# от неё вверх до BAR_STEP; ровные 12 500 остаются 12 500. Больше самой выручки
# не предлагается: у дня в 300 AED предложение — 300, а не 500. Выручка
# берётся до копейки — тем числом, что уходит странице в строке дня
# (calc._i): страница считает то же правило от него (cdyPreview в
# owner/index.html), и расходиться им не с чего. Сверено тестами
# tools/test_bar_offer_round.py и tools/test_cash_day_preview.py.
BAR_STEP = 500


def bar_offer(base) -> float:
    """Сколько программа предлагает отложить Барракуде из выручки дня."""
    base = round(max(0.0, calc._n(base)), 2)
    half = int(base // 2)
    return float(min(-(-half // BAR_STEP) * BAR_STEP, int(base)))


async def build(month: str, depth: int = 0, light: bool = False) -> dict:
    days = _month_days(month)
    today = _biz_day()
    if depth == 0:
        try:
            await _budget_carry(month)
        except Exception as e:                        # noqa: BLE001
            log.warning(f"[fin] бюджет {month} не перенесён: {e}")
    sales, spend, purch, manual, entries, opening = (
        await _sales(days), await _spend(days), await _purchases(days),
        await db.fin_days_get(days[0], days[-1]),
        await db.fin_entries_get(days[0], days[-1]),
        await _opening(month, depth))
    agreed = await db.fin_barra_agreed()
    bills, fixes = br.orders_of(agreed), br.fix_of(agreed)
    work = spend.pop("_work", {})
    tr_meals = spend.pop("_tr", {})
    mdoc = opening["doc"]
    fx = await _usd()
    budget = await _budget(month, entries, mdoc, len(days), await _pay_plan(month, len(days), fx["usd"], entries))
    line_names = {ln["id"]: ln["name"] for ln in budget["lines"]}
    by_day_entries: dict = {}
    for e in entries:
        bk = e.get("book") if e.get("book") in BOOKS else "rp"
        by_day_entries.setdefault(e.get("day"), {"rp": [], "np": [], "in": [], "mv": []})[bk].append(
            _entry_view(e, line_names))
    # Книга крипты (crypto_book). Владелец, 12 дек 2026: кошелёк — второй
    # карман РП, и больше ничей; крипту не распределяем, распределяем только
    # наличные. Крипта по заказам вся и сразу числится за РП (карман «на
    # кошельке»), «свободной крипты к распределению» нет. Вся крипта дня — РП+
    # этого же дня, больше она нормы или нет (владелец, тем же днём: «каждый
    # день ВСЯ крипта которая у нас естть идет на рп / не важно юольше это
    # еждгнвного рп + илм нет / если меньше - докидываем наличкой / но не копим
    # крипту в общем»): крипты меньше нормы — наличными в РП+ идёт остаток до
    # нормы; крипты хватает или больше — наличных в РП+ по предложению ноль, и
    # на следующие дни ничего не откладывается: назавтра счёт с нуля.
    # До 12 дек крипта дня ждала подтверждения дня и вписывалась в «РП+
    # криптой» числом; неподтверждённая висела «к распределению», а расход
    # криптой в такие дни уводил крипта-счёт РП в минус.
    import crypto_book
    cb = await crypto_book.state()
    # Крипта карманов на начало месяца — по книге крипты (движения РП уже
    # держат открытие в день старта); в месяце старта — само открытие (дни до
    # него обнулены, счёт начинается с него), у ЧП там ноль.
    sd = cb.get("start_day") or ""
    if sd and days[0] <= sd <= days[-1]:
        opening["opening"]["rp_cr_open"] = cb.get("open_rp") or 0.0
        opening["opening"]["np_cr_open"] = 0.0
    else:
        opening["opening"]["rp_cr_open"] = crypto_book.rp_before(cb["by_day"], days[0])
        opening["opening"]["np_cr_open"] = crypto_book.rp_before(cb["np_by_day"], days[0])
    # Крипта по заказам, по дням; и каждая оплата дня с моментом заказа — по ним
    # отчёт ДДС ставит криптооплаты в очередь дня (17 дек 2026).
    cr_days = cb.get("orders_days") or {}
    cr_at_days = cb.get("orders_at") or {}
    # Сверка смены (shift_recon, владелец, 9 окт 2026): разница по факту —
    # подтверждённая оператором у водителя или вписанная старшим в «Сборе
    # выручки» — встаёт в «Собрал по факту», пока число не вписано руками здесь.
    try:
        import shift_recon
        recon_gaps = await shift_recon.book_gaps(days[0], days[-1])
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] сверка {month}: {e}")
        recon_gaps = {}
    import fin_start
    start = opening.get("start")
    rows, meta = [], {}
    # Норма дня (с NEW_FROM, владелец 16 дек 2026). Подтверждённый день живёт
    # с нормой, что была на минуту подтверждения (поле norm дня); подтверждённый
    # раньше — нормой по прежнему правилу (norm_legacy), как и показывал. Дни,
    # что ещё дадут РП+ («к распределению»: сегодня, будущие и прошедшие с
    # выручкой без подтверждения), получают норму от «Осталось» бюджета и того,
    # что уже есть в РП, на дни до конца месяца (_norm_need): сначала книга
    # считается без них — сколько в РП сейчас, — потом с найденной нормой.
    new = bn.on(month)
    left_days: list = []
    for d in days:
        s, sp, pu, m = sales[d], spend[d], purch[d], manual.get(d) or {}
        en = by_day_entries.get(d) or {"rp": [], "np": [], "in": [], "mv": []}
        # выручка дня — то, что старший собирает наличными: наличные заказов
        # минус чай клиента (он водителя) минус чай операторов (по каталогу,
        # отдельной пачкой) минус расходы водителей наличными; как в сборе
        # выручки. Оплаченное безналом наличных не тронуло — не вычитаем.
        handed = s["cash"] - s["tips_cash"] - s["tea"] - (sp["spend"] - sp["card"]) - sp["kept"]
        # До начала учёта (fin_start): день показывается, но ничего не
        # предлагает и в деньги не входит — compute() его обнулит.
        before = fin_start.before(d, start)
        past = d <= today and not before
        fact = None if before else m.get("handed_fact")
        fact_src = "manual" if fact is not None else ""
        if fact is None and past and recon_gaps.get(d):
            fact, fact_src = handed + recon_gaps[d], "recon"
        base = handed if fact is None else calc._n(fact)
        ordered = br.day_order(bills.get(d), pu["by_id"], m.get("ordered_fact"), pu["ordered"])
        # предложение раскладки (владелец, 12 сен 2026): Барракуде — половина
        # выручки (с 12 дек 2026 — вверх до пятисот, bar_offer), в РП+ — норма
        # дня из бюджета, остаток — ЧП+; старший подтверждает или правит,
        # вписанное руками главнее
        aside, aside_src = m.get("aside"), "manual"
        if aside is None:
            aside_src = ""
            if past and base > 0:
                aside, aside_src = bar_offer(base), "half"
        # Крипта дня (владелец, 2 окт 2026: «сначала считай, сколько криптой
        # пришло…, потом — сколько докинуть из налички»; 12 дек 2026: крипта
        # по заказам — сразу за РП, вся — этим же днём). cr_in — крипта дня по
        # заказам: она и есть «РП криптой» дня, сколько бы её ни было. День
        # ждёт подтверждения или подтверждён — крипте всё равно: от
        # подтверждения зависят только наличные. Переводы крипты между РП и
        # ЧП — отдельные движения карманов, РП+ дня они не меняют (как и
        # перевод наличных между стопками).
        cr_on = bool(sd) and d >= sd and not before
        cr_in = calc._n(cr_days.get(d)) if cr_on else 0.0
        ok_d = bool(m.get("ok")) and not before
        is_left = new and not before and not ok_d and (d >= today or base > 0)
        if not new:
            norm_d = budget["norm"]
        elif is_left:
            norm_d = bn.BIG              # первый проход: от этих дней РП+ ещё нет
            left_days.append(d)
        elif ok_d and m.get("norm") is not None:
            norm_d = calc._n(m.get("norm"))
        else:
            norm_d = budget["norm_legacy"]
        collected, collected_src = m.get("collected"), "manual"
        if collected is None:
            collected_src = ""
            if past and base > 0 and norm_d and not is_left:
                collected, collected_src = _rp_offer(norm_d, cr_in, base, aside), "norm"
        extra_in = sum(calc._n(x.get("amount")) for x in en["in"])
        # вывод крипты в наличные — всей суммой перекладка из кармана «на
        # кошельке» в наличную стопку РП (до 12 дек 2026 перекладкой была только
        # часть «с крипта-счёта РП», остальное шло приходом из свободной)
        cr_cash = sum(calc._n(x.get("amount")) for x in en["in"] if x.get("src") == "crypto")
        # возврат депозита (владелец, 4 окт 2026): пришёл в фонд через Доп. РП+
        # (он уже в extra_in); удержанное контрагентом — отдельным числом
        dep_back = sum(calc._n(x.get("amount")) for x in en["in"] if x.get("src") == "deposit")
        dep_lost = sum(calc._n(x.get("lost")) for x in en["in"] if x.get("src") == "deposit")
        rows.append(dict(
            day=d, gross=s["gross"], cash=s["cash"], card=s["card"], crypto=s["crypto"],
            debt=s["debt"], tips=s["tips"], tea=s["tea"], spend=sp["spend"], handed=handed, before=before,
            handed_fact=fact, handed_src=fact_src, ordered=ordered, ordered_extra=pu["ordered_extra"], kept=sp["kept"],
            debt_fix=fixes.get(d, 0),
            aside=aside, collected=collected, cr_in=cr_in, cr_cash=cr_cash,
            extra_rp=calc._n(m.get("extra_rp")) + extra_in,
            dep_back=dep_back, dep_lost=dep_lost,
            pay=m.get("pay"), pay_b=m.get("pay_b"), pay_b_extra=m.get("pay_b_extra"),
            pay_src=m.get("pay_src") or "", pay_rp=m.get("pay_rp"), norm=norm_d,
            ok=bool(m.get("ok")) and not before, pending=past and base > 0 and not m.get("ok"),
            expenses=en["rp"], payouts=en["np"], moves=en["mv"]))
        meta[d] = dict(aside_src=aside_src, collected_src=collected_src, ins=en["in"],
                       extra_manual=m.get("extra_rp"), ok_by=m.get("ok_by") or "",
                       tips_cash=s["tips_cash"], base=base, past=past,
                       cr_at=sorted(cr_at_days.get(d) or [], key=lambda x: str(x[0])) if cr_on else [])
    book = calc.compute(rows, opening["opening"])
    if new:
        nb = await _norm_need(month, days, today, budget, book, left_days) if not light else None
        if nb is not None:
            # второй проход: дни к распределению — с найденной нормой (или с
            # вписанной руками, она главнее), предложение РП+ — по ней
            use = calc._i(calc._n(mdoc["norm"])) if mdoc.get("norm") is not None else nb["norm"]
            for r in rows:
                if r["day"] not in nb["left"]:
                    continue
                r["norm"] = use
                mt = meta[r["day"]]
                if (manual.get(r["day"]) or {}).get("collected") is None:
                    r["collected"], mt["collected_src"] = None, ""
                    if mt["past"] and mt["base"] > 0 and use:
                        r["collected"] = _rp_offer(use, calc._n(r["cr_in"]), mt["base"], r["aside"])
                        mt["collected_src"] = "norm"
            book = calc.compute(rows, opening["opening"])
            budget["norm"] = use if nb["days"] else _last_norm(book)
            budget["norm_auto"] = nb["norm"]
            budget["need"] = nb
        for k in ("_left", "_prev"):
            budget.pop(k, None)
    # Долг фонда (то, что фонд отдал Барракуде сверх её стопки) в предложение
    # РП+ НЕ добавляется (владелец, 24 окт 2026: «нам только 8 900 надо, что
    # является ежедневной нормой, а остальное всё ЧП»). До 24 окт ждущий день
    # предлагал норму + весь долг в пределах выручки, и при нескольких
    # неподтверждённых днях каждый из них забирал в РП+ всё, а ЧП получал ноль.
    # Долг остаётся на виду («Барракуде из РП · не вернулось») и возвращается
    # тем, что подтвердят в РП+ сверх нормы руками, или переводом.
    marks = {} if light else await _marks([d for d in days if d <= today])
    for i, d in enumerate(days):
        r, s, sp, pu, m = book["days"][i], sales[d], spend[d], purch[d], manual.get(d) or {}
        r.update(orders=s["orders"], debt=s["debt"], spend_pending=sp["pending"],
                 spend_cash=calc._i(sp["spend"] - sp["card"]), spend_card=calc._i(sp["card"]),
                 ordered_auto=pu["ordered"], ordered_fact=m.get("ordered_fact"), ordered_bill=d in bills,
                 ordered_cover=pu["cover"], supplies=pu["supplies"],
                 note=m.get("note") or "", future=d > today, today=d == today,
                 aside_src=meta[d]["aside_src"], collected_src=meta[d]["collected_src"],
                 ins=meta[d]["ins"], extra_manual=meta[d]["extra_manual"],
                 ok_by=meta[d]["ok_by"], tips_cash=meta[d]["tips_cash"],
                 pay_by=m.get("pay_by") or "",
                 pay_at=_utc_iso(m["pay_at"]) if isinstance(m.get("pay_at"), datetime) else str(m.get("pay_at") or ""),
                 # отчёт ДДС: когда подтвердили распределение (выручка легла в стопки) и
                 # каждая криптооплата дня с моментом заказа — по ним очередь дня
                 ok_at=_utc_iso(m["ok_at"]) if isinstance(m.get("ok_at"), datetime) and r["ok"] else "",
                 cr_at=meta[d]["cr_at"],
                 pending=bool(d <= today and r["base"] > 0 and not r["ok"] and not r.get("before")),
                 salary_sum=calc._i(sum(calc._n(e["amount"]) for e in r["expenses"]
                                        if e.get("kind") in ("salary", "advance", "loan"))))
        r["manual"] = {k: m.get(k) for k in calc.DAY_MANUAL}
        # Сколько из РП+ дня — возврат долга фонда: у подтверждённого дня
        # считает ядро, у ждущего — по предложению (или вписанному руками).
        if r["pending"] and calc._n(r["norm"]) > 0:
            r["rp_back_plan"] = calc._i(min(calc._n(r["rp_owed_before"]),
                                            max(0.0, calc._n(r["collected"]) + calc._n(r["cr_in"])
                                                - calc._n(r["norm"]))))
        else:
            r["rp_back_plan"] = r["rp_back"]
        if not light:
            mk = marks.get(d) or {}
            need = set(s["cash_by"]) | set(k for k, v in sp["spend_by"].items() if v)
            need.discard("")
            legacy = bool((mk.get("cash") or {}).get("done"))
            got = sum(1 for oid in need if legacy or (mk.get(f"cash:{oid}") or {}).get("done"))
            r.update(cash_need=len(need), cash_got=got)
            # Замок сбора (владелец, 27 ноя 2026: «за несобранную смену нельзя
            # давать распределять выручку», «сделай замок в обоих»): у ждущего
            # дня — готов ли он, той же проверкой, что готовность дня на
            # странице сбора (суммы районов и отметки «Получил»). cash_wait —
            # коды районов, что ещё не сдали, cash_ready — ждать некого; по
            # ним «Сейф», «Касса дня» и этап «Распределение» прячут
            # «Подтвердить», а handle_day_ok такой день не принимает. Счёт
            # «Получил по районам» у такого дня — по той же проверке.
            # Подтверждённому дню флаг не нужен. Не сосчитали — флага нет:
            # экран замка не покажет, сервер всё равно проверит.
            if r["pending"] and depth == 0:
                try:
                    wait, got_codes = await _cash_wait(d, None, mk)
                    r.update(cash_wait=wait, cash_ready=not wait,
                             cash_need=len(wait) + len(got_codes), cash_got=len(got_codes))
                except Exception as e:                # noqa: BLE001
                    log.warning(f"[fin] готовность сбора {d}: {e}")
    book.update(month=month, today=today, first=days[0], last=days[-1],
                opening=opening["opening"], opening_explicit=opening["explicit"],
                opening_carried=opening["carried"], month_note=opening["note"],
                # учёт с какого дня (fin_start) и пересчёт сейфа по стопкам
                start_day=start, safe_fact=_safe_fact(mdoc, book["days"]),
                prev_month=_prev_month(month), budget=budget,
                # крипта сейчас: карман РП и карман ЧП на кошельке — экранам,
                # которые спрашивают, чем платили, выводят крипту в наличные и
                # переводят её между РП и ЧП; крипта дня, вся ушедшая в РП+, —
                # у самого дня (cr_in). rp_days / np_days — сколько из
                # кармана можно взять записью этого дня (и задним числом): не
                # больше остатка на конец дня и каждого дня после него
                crypto={**{k: cb[k] for k in ("ready", "rate", "rp", "np", "book", "start_day")},
                        "wallet": cb.get("wallet"), "diff": cb.get("diff"),
                        "rp_days": {d: max(0.0, crypto_book.rp_min_from(cb["by_day"], d))
                                    for d in days if sd <= d <= today},
                        "np_days": {d: max(0.0, crypto_book.rp_min_from(cb["np_by_day"], d))
                                    for d in days if sd <= d <= today}},
                # депозиты за все месяцы: что лежит у контрагентов и что вернулось
                deposits=await _deposits())
    if light:
        # строки дней, из которых книга сосчитана, — проверке «что станет со счетами»
        # (_after); наружу лёгкая книга не уходит
        book["_rows"] = rows
    if not light and depth == 0:
        book["barra"] = await _barra_view(book, agreed)
    if not light:
        book["pay"] = await _payroll(month, days, today, entries, work, fx["usd"], tr_meals)
        book["pay"].update(fx)
        # машины — «РП−»: заправку пишут на машину, у рента — его машины. line — статья
        # рента в этом месяце (первая статья «Аренды машин» с названием рента машины, в
        # порядке книги; рента в месяце нет — пусто): по ней «Бюджет» кладёт машину в
        # ренткар (пакет AMBAR-Бюджет v9, 18 дек 2026). cars_ok — список прочитан.
        cars = await _book_cars()
        rl = _rent_line_ids((r.get("id"), r.get("name"), r.get("group")) for r in budget.get("lines") or [])
        for c in cars or []:
            c["line"] = rl.get(c.get("rent") or "", "")
        book["cars"] = cars or []
        book["cars_ok"] = cars is not None
    return book


# ── Отчёт Барракуды ──────────────────────────────────────────────────────────
# Владелец, 27 дек 2026: «сделай на самой плашке долг сверху… возможность загружать
# этот отчет документом. И по нему сравнивай его. Автоматически подтягивай данные с
# этого документа в текущий долг… если долг совпадает, значит совпадает. Если нет,
# крестик, галочка, типа согласовать такой расход, какой в документе по отчету или
# нет». Разбор файла и сверка — barra_report; здесь — наша сторона сверки, ответ
# «галочка / крестик» и что из него выходит в книгу (br.day_order и debt_fix в build).
async def _debt_month(month: str, agreed: list) -> dict:
    """Долг Барракуде по дням месяца тем же счётом, что у книги, но без выручки и
    счетов сейфа: сверке, чей день отчёта лежит не в открытом месяце."""
    import fin_start
    days = _month_days(month)
    op = await _opening(month)
    purch, manual = await _purchases(days), await db.fin_days_get(days[0], days[-1])
    bills, fixes = br.orders_of(agreed), br.fix_of(agreed)
    rows = []
    for d in days:
        m, pu = manual.get(d) or {}, purch[d]
        rows.append(dict(day=d, before=fin_start.before(d, op["start"]), debt_fix=fixes.get(d, 0),
                         ordered=br.day_order(bills.get(d), pu["by_id"], m.get("ordered_fact"), pu["ordered"]),
                         **{k: m.get(k) for k in ("pay", "pay_src", "pay_b", "pay_b_extra", "pay_rp")}))
    return {"month": month, **calc.compute(rows, {"debt_b_open": op["opening"].get("debt_b_open")})}


async def _barra_cmp(doc: dict, agreed: list, book: dict | None = None) -> dict:
    """Отчёт против книги, какая она сейчас: с начала учёта (или с первого дня
    отчёта, если он позже) по день отчёта. book — уже собранный месяц."""
    import fin_start
    w = max(await fin_start.get() or "", doc["first"])
    days, before, month = [], 0.0, w[:7]
    while month <= doc["day"][:7]:
        bk = book if book is not None and book.get("month") == month else await _debt_month(month, agreed)
        if month == w[:7]:
            before = calc._n(bk["b"]["debt_open"])
        for r in bk["days"]:
            if r["day"] < w:
                before = calc._n(r["debt_b"])
            elif r["day"] <= doc["day"]:
                days.append({"day": r["day"], "ordered": calc._n(r["ordered"]), "pay": calc._n(r["pay"]), "debt": calc._n(r["debt_b"])})
        month = _add_months(month + "-01", 1)[:7]
    ok_day = max((x["day"] for x in agreed if x["_id"] != doc["_id"] and x["day"] <= doc["day"]), default="")
    ok_debt = next((r["debt"] for r in days if r["day"] == ok_day), before)
    return {"from": w, **br.compare(doc, w, before, days, ok_day, ok_debt, doc.get("ok"))}


async def _barra_view(book: dict, agreed: list) -> dict | None:
    """Последний загруженный отчёт — плашке «Долг»: match — сошлось, ask — нет и
    ждёт ответа, agreed — согласован, no — отклонён. Сверка живая: поправили
    оплату или приехала закупка задним числом — разница другая, и спросим снова."""
    try:
        doc = await db.fin_barra_last()
        if not doc:
            return None
        c = await _barra_cmp(doc, agreed, book)
    except Exception as e:                        # noqa: BLE001 — без сверки книга всё равно нужна
        log.error(f"[fin] отчёт Барракуды не сверен: {e!r}")
        return None
    ok, no = doc.get("ok"), doc.get("no")
    state = ("agreed" if ok else "match") if c["match"] else "no" if no and no.get("diff") == c["diff"] else "ask"
    return {"id": doc["_id"], "state": state,
            **{k: c[k] for k in ("day", "balance", "debt", "ours", "wait", "diff", "items")}}


# ── Ручки ────────────────────────────────────────────────────────────────────
async def _touch(month: str) -> None:
    """Любая запись в месяц меняет его закрытие и переносы всех следующих."""
    try:
        await db.fin_carry_invalidate(month)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] кэш переносов не сброшен: {e}")


def _json(data, status=200):
    import json
    return web.json_response(data, status=status, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


def _month_arg(s: str) -> str:
    s = (s or "").strip()
    if len(s) == 7 and s[4] == "-":
        int(s[:4]); m = int(s[5:7])
        if 1 <= m <= 12:
            return s
    raise ValueError("bad_month")


def _day_arg(s: str) -> str:
    s = (s or "").strip()
    datetime.strptime(s, "%Y-%m-%d")
    return s


def _who(body: dict) -> str:
    return str(body.get("as") or "").strip()[:40]


@require_owner
async def handle_book(request):
    """GET /api/owner/finance/book?month=YYYY-MM — весь месяц одним ответом."""
    try:
        month = _month_arg(request.query.get("month") or _biz_day()[:7])
    except ValueError:
        return _json({"error": "bad_month"}, 400)
    book = await build(month)
    try:
        book["months"] = await db.fin_months_list()
    except Exception:                             # noqa: BLE001
        book["months"] = []
    return _json(book)


# ── «Анализ»: вал, расходы и прибыль по месяцам ──────────────────────────────
# Страница «Анализ» (пакет «Анализ и динамика рентабельности», 19 дек 2026)
# сравнивает месяцы целиком и «с 1-го по N-е» каждого месяца (N — сегодняшний
# рабочий день). Книга месяца (build) срезов по дням не даёт: дни до начала
# учёта в ней обнулены, а вал, закупка и расходы прошлых месяцев по одним
# записям РП не восстановить. Здесь — те же числа тем же счётом: строки дней с
# теми же значениями, что build кладёт в расчёт (вал, чай, расходы водителей,
# закупка — счета согласованного отчёта Барракуды или вписанная руками главнее,
# записи РП, удержанное из депозитов), и
# calc.compute — по всем дням месяца и по первым N; «Аналитика месяца» любого
# месяца — те же totals и econ, что у его книги. Только чтение: бюджет месяца
# берётся как есть (_budget не зовём — он дописывает «Что-то ещё»).
AN_MONTHS = 36                  # история — не длиннее трёх лет от текущего месяца


def _fils(v) -> int:
    return int(round(calc._n(v) * 100))


def _an_rows(exps: list, keys: dict, info: dict) -> list:
    """Расходы из РП окна по статьям, как «Фактический расход» книги: выплаты
    людям — «Зарплаты», внесённый депозит — не расход статьи, статья месяца —
    своей строкой, без статьи или статьи нет — «Вне плана». Суммы — в филсах,
    вся сумма записи (с покрытым депозитом, как у статьи в «Бюджете»)."""
    acc: dict = {}
    for e in exps:
        if e.get("kind") in pay.PAY_KINDS:
            k = "salary"
        elif e.get("deposit"):
            continue
        else:
            k = keys.get(str(e.get("line") or "")) or "outside"
        acc[k] = acc.get(k, 0) + _fils(e.get("amount"))
    out = []
    for k, v in acc.items():
        row = dict(key=k, fils=v)
        row.update(info.get(k) or {"kind": k})
        out.append(row)
    return out


def _an_view(res: dict, exps: list, keys: dict, info: dict) -> dict:
    t = res["totals"]
    return dict(gross=t["gross"], ordered=t["ordered"], expenses=t["expenses"],
                dep_paid=t["dep_paid"], dep_lost=t["dep_lost"], dep_used=t["dep_used"],
                spend=t["spend"], tips=t["tips"], tea=t["tea"], econ=res["econ"],
                rows=_an_rows(exps, keys, info))


async def _an_month(month: str, today: str) -> dict:
    days = _month_days(month)
    n = int(today[8:10])
    sales, spend, purch, manual, entries = (
        await _sales(days), await _spend(days), await _purchases(days),
        await db.fin_days_get(days[0], days[-1]),
        await db.fin_entries_get(days[0], days[-1]))
    spend.pop("_work", None)
    spend.pop("_tr", None)
    try:
        lines = [ln for ln in await db.fin_budget_get(month) if (ln.get("kind") or "") != "salary"]
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] анализ {month}: бюджет не прочитан: {e}")
        lines = []
    keys = _line_keys(lines)
    info: dict = {}
    for ln in lines:
        k = keys[str(ln.get("_id"))]
        group = _line_group(ln)
        office, short, code = _rent_label(ln) if group == "rent" else (False, ln.get("name") or "", "")
        info[k] = dict(kind="line", name=ln.get("name") or "", group=group, office=office,
                       code=code, short=short, pool=_is_pool(ln))
    line_names = {ln.get("_id"): ln.get("name") or "" for ln in lines}
    bills = br.orders_of(await db.fin_barra_agreed())
    by_day: dict = {}
    for e in entries:
        bk = e.get("book") if e.get("book") in BOOKS else "rp"
        by_day.setdefault(e.get("day"), {"rp": [], "np": [], "in": [], "mv": []})[bk].append(
            _entry_view(e, line_names))
    rows, exps = [], []
    for d in days:
        s, sp, pu, m = sales[d], spend[d], purch[d], manual.get(d) or {}
        en = by_day.get(d) or {"rp": [], "np": [], "in": [], "mv": []}
        ordered = br.day_order(bills.get(d), pu["by_id"], m.get("ordered_fact"), pu["ordered"])
        dep_lost = sum(calc._n(x.get("lost")) for x in en["in"] if x.get("src") == "deposit")
        # в аналитику месяца compute берёт эти поля как есть, у любого дня; before —
        # чтобы стопки сейфа (здесь не нужные) ничего не считали
        rows.append(dict(day=d, gross=s["gross"], cash=s["cash"], card=s["card"], crypto=s["crypto"],
                         tips=s["tips"], tea=s["tea"], spend=sp["spend"], kept=sp["kept"],
                         ordered=ordered, ordered_extra=pu["ordered_extra"],
                         dep_lost=dep_lost, expenses=en["rp"], before=True))
        exps.append(en["rp"])
    flat = lambda k: [e for day in exps[:k] for e in day]          # noqa: E731
    out = dict(ym=month, through=n if n <= len(days) else None, full=None, days=None)
    if month < today[:7]:
        out["full"] = _an_view(calc.compute(rows, {}), flat(len(days)), keys, info)
    if n <= len(days):
        out["days"] = _an_view(calc.compute(rows[:n], {}), flat(n), keys, info)
    return out


@require_owner
async def handle_analysis(request):
    """GET /api/owner/finance/analysis — история для страницы «Анализ»: каждый
    месяц от первого месяца книги финансов (не дальше AN_MONTHS) до текущего —
    целиком (прошедшие) и с 1-го по N-е, N — сегодняшний рабочий день.
    Только чтение."""
    today = _biz_day()
    cur = today[:7]
    try:
        have = [m for m in await db.fin_months_list() if len(m) == 7 and m <= cur]
    except Exception:                             # noqa: BLE001
        have = []
    floor = cur
    for _ in range(AN_MONTHS - 1):
        floor = _prev_month(floor)
    first = max(min(have + [cur]), floor)
    months, m = [], first
    while m <= cur:
        months.append(m)
        m = _add_months(m + "-01", 1)[:7]
    try:
        out = [await _an_month(m, today) for m in months]
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] анализ не собран: {e}")
        return _json({"error": "unavailable"}, 503)
    return _json({"as_of": today, "first": first, "months": out})


# ── Наличные счета сейфа: больше, чем лежит, не уходит ───────────────────────
# Владелец, 27 дек 2026: «у меня лежит в РП 20 тысяч, я пытаюсь перевести 25.
# Как это в минус уйдет? Он должен просто выдавать ошибку и писать: на счете не
# хватает средств. Все, никаких минусов. Сколько денег есть, столько мы и
# распределяем, столько мы и переводим. Столькими деньгами мы распоряжаемся,
# никак иначе». До этого дня перевод и оплата Барракуде после вопроса «всё равно»
# уводили счёт в минус, а «Забрать» из ЧП, расход из РП наличными и распределение
# больше выручки — и без вопроса. Теперь сервер такой записи не принимает ни от
# какой страницы; force у наличных не читается. Проверка и запись — под одним
# замком (_CR_LOCK), как у крипты: иначе два запроса разом оба увидят остаток.
#
# Мимо правила — то, что говорит, как было, а не распоряжается деньгами: «Собрал
# по факту», остатки на начало, «Вернуть» выручку к распределению (день тут же
# подтверждают заново) и траты криптой (кошелёк — настоящий, _cr_gate).
RP_OUT_STRICT = True          # и расход из РП наличными: по статье, аванс, долг, зарплата


async def _books_from(day: str) -> list:
    """Лёгкие книги с месяца дня day по сегодняшний, по порядку. Под _CR_LOCK у
    того, кто зовёт: сборка книги этот замок не берёт."""
    out, month, last = [], day[:7], max(day, _biz_day())[:7]
    while month <= last:
        out.append(await build(month, light=True))
        month = _add_months(month + "-01", 1)[:7]
    return out


def _stack_low(books: list, day: str, k: str) -> tuple:
    """Сколько наличных можно взять со счёта k записью дня day: не больше, чем на
    нём лежит в этот день и в каждый следующий, — иначе он ушёл бы в минус задним
    числом. Месяц, где остаток этого счёта на начало вписан руками, и месяцы после
    него не в счёт: запись раньше их не двигает.
    → (сколько, день, когда столько лежало; сегодня, если сегодня столько же)."""
    today, дни = _biz_day(), []
    for i, b in enumerate(books):
        if i and ("safe_b_open" if k == "b" else k + "_open") in b["opening_explicit"]:
            break
        дни += [x for x in b["days"] if x["day"] >= day]
    r = min(дни, key=lambda x: (calc._n(x["stack_" + k]), x["day"] != today))
    return calc._n(r["stack_" + k]), r["day"]


def _after(books: list, day: str, change) -> dict:
    """Какие счета сейфа уйдут в минус, если строку дня day поправить: change меняет
    её копию тем, что собираются записать, дальше считает то же ядро. Месяцы после —
    с переносом из поправленного (вписанные руками остатки главнее, как в _opening).
    → {счёт: первый день, когда ему не хватит}; пусто — хватает всем. В минус — это
    меньше нуля и меньше, чем было: счёт, который в минусе и так, записям мимо него
    не мешает."""
    bad: dict = {}
    carry = None
    for b in books:
        opening, rows = dict(b["opening"]), b["_rows"]
        if carry is None:
            rows = [dict(r) for r in rows]
            for r in rows:
                if r["day"] == day:
                    change(r)
        else:
            opening.update({k: v for k, v in carry.items() if k not in b["opening_explicit"]})
        res = calc.compute(rows, opening)
        for was, now in zip(b["days"], res["days"]):
            if now["day"] < day:
                continue
            for k in STACKS:
                v = calc._n(now["stack_" + k])
                if v < -0.005 and v < calc._n(was["stack_" + k]) - 0.005:
                    bad.setdefault(k, now["day"])
        end = calc.carry_from(res)
        carry = {k: end[k] for k in ("safe_b_open", "rp_open", "np_open")}
    return bad


def _not_enough(books: list, day: str, k: str, error: str = "not_enough") -> dict:
    """Тело отказа: какой счёт, сколько на нём есть и в какой день столько."""
    have, when = _stack_low(books, day, k)
    return {"error": error, "from": k, "from_t": STACK_T[k], "have": calc._i(max(0.0, have)), "day": when}


async def _cash_check(day: str, k: str, amount: float) -> dict | None:
    """Наличные уходят со счёта k записью дня day: перевод, «Забрать», расход из РП.
    Хватает — None, иначе — тело отказа (409). День до начала учёта счетов не
    трогает: расход по статье там ложится только в факт бюджета."""
    if amount <= 0.005 or await _before_start(day):
        return None
    books = await _books_from(day)
    return _not_enough(books, day, k) if amount > _stack_low(books, day, k)[0] + 0.005 else None


# ── Крипта на кошельке: проверка перед записью ───────────────────────────────
# Под _CR_LOCK у того, кто зовёт. None — можно, иначе тело отказа (409).
async def _cr_spend_check(day: str, amount: float, pocket: str = "rp") -> dict | None:
    """Крипта уходит из кармана на кошельке (rp — РП, np — ЧП) записью дня day:
    расход криптой, вывод в наличные, перевод в другой карман, выплата из ЧП.
    В кармане должно хватать и в этот день, и в каждый следующий — иначе он
    ушёл бы в минус задним числом. Отказ — no_crypto {have, pocket}."""
    import crypto_book
    st = await crypto_book.state()
    have = max(0.0, crypto_book.rp_min_from(st["np_by_day" if pocket == "np" else "by_day"], day))
    if amount > have + crypto_book.EPS:
        return {"error": "no_crypto", "have": have, "pocket": pocket}
    return None


async def _cr_gate(body: dict, book: str, day: str, amount: float, *, fee: float = 0.0,
                   need: float | None = None, pocket: str = "rp") -> tuple:
    """Что спросить, прежде чем записать трату криптой (под _CR_LOCK).
    → (отказ 409 | None, запись из отчёта, которую эта заменит | None, строки
    отчёта, про которые сказано «это другой расход»).

    Владелец, 16 дек 2026: «нужно сделать все максимально понятно и
    максимально правильно… на всех этапах». Два вопроса, оба задаёт страница:
    • такая трата уже пришла отчётом кошелька — in_report {twin}: «это он»
      (twin = id той записи) — останется эта, «другой» (twin = "no") — запишем
      отдельно. Молча не решаем: записать — задвоить, слить — потерять.
      Страница, открытая до выкладки, поля ask не шлёт — её не спрашиваем,
      ответить ей нечем;
    • крипты в кармане меньше — no_crypto {have, pocket}: деньги с кошелька уже
      ушли, и с force запись принимается. До 16 дек 2026 не принималась вовсе."""
    import wallet_check
    ответ, двойник, другой = str(body.get("twin") or ""), None, []
    if ответ or body.get("ask"):
        похожие = await wallet_check.twins(book, day, amount, fee)
        if ответ == "no":
            другой = [x["key"] for x in похожие]
        else:
            двойник = next((x for x in похожие if x["id"] == ответ), None)
            if похожие and not двойник:
                return {"error": "in_report", "twin": похожие[0]}, None, []
    if not двойник and not body.get("force"):
        отказ = await _cr_spend_check(day, amount if need is None else need, pocket)
        if отказ:
            return отказ, None, []
    return None, двойник, другой


async def _cr_done(doc: dict, двойник: dict | None) -> None:
    """После записи траты криптой: запись из отчёта, которую она заменила, —
    убрать; ответ экрана «Кошелёк» из кэша больше не верен."""
    import wallet_check
    import wallet_routes
    if двойник:
        await wallet_check.absorb(двойник["id"], doc)
    wallet_routes._drop_cache()


async def _cr_gone(e: dict | None) -> None:
    """Запись убрали или сказали, что платили наличными (под _CR_LOCK): если
    она уносила крипту с кошелька, строка отчёта, в которой её узнали, снова
    сама по себе (wallet_check.release)."""
    if not e or (e.get("pay") != "crypto" and e.get("src") != "crypto"):
        return
    import wallet_check
    import wallet_routes
    if e.get("book") != "mv":
        await wallet_check.release(e)
    wallet_routes._drop_cache()


def _day_change(field: str, value, m: dict):
    """Правка одного поля дня в строке книги — для _after: ставит туда то же, что
    build поставит из базы; пустое значение поля распределения — предложение."""
    def change(r):
        if field == "pay":
            r.update(pay=value, pay_src="", pay_rp=None)
        elif field == "extra_rp":
            r["extra_rp"] = calc._n(r["extra_rp"]) - calc._n(m.get("extra_rp")) + calc._n(value)
        elif value is not None:
            r[field] = value
        else:
            base = calc._n(r["handed"] if r.get("handed_fact") is None else r["handed_fact"])
            r[field] = (0.0 if base <= 0 else bar_offer(base) if field == "aside"
                        else _rp_offer(r["norm"], calc._n(r["cr_in"]), base, r["aside"]))
    return change


def _over_split(books: list, day: str, change) -> dict | None:
    """Барракуде и в РП+ вместе — не больше выручки дня («сколько денег есть,
    столько мы и распределяем»): остаток, ЧП за день, меньше нуля не бывает."""
    r = dict(next(x for x in books[0]["_rows"] if x["day"] == day))
    change(r)
    base = calc._n(next(x for x in books[0]["days"] if x["day"] == day)["base"])
    if calc._n(r["aside"]) + calc._n(r["collected"]) > max(0.0, base) + 0.005:
        return {"error": "over_split", "base": calc._i(max(0.0, base))}
    return None


@require_owner
async def handle_day_set(request):
    """POST {day, field, value, as} — одно ручное поле дня. value пустое —
    снять (вернуть значение по умолчанию). Прошедший день уходит владельцам в
    бот (backdate)."""
    try:
        body = await request.json()
        day = _day_arg(body.get("day"))
        field = str(body.get("field") or "")
        if field not in DAY_FIELDS and field != "note":
            return _json({"error": "bad_field"}, 400)
        if field == "note":
            value = str(body.get("value") or "").strip()[:200]
        else:
            value = _num(body.get("value"))
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if field != "note" and (отказ := await _before_start(day)):
        return _json(отказ, 409)
    who = _who(body)
    async with _CR_LOCK:
        # День как он был — для журнала распределения (что было в поле) и для проверки счетов
        m = (await db.fin_days_get(day, day)).get(day) or {}
        if field in DIST_FIELDS + ("extra_rp", "pay"):
            # правка поля двигает счета — в минус она их не уводит
            books = await _books_from(day)
            правка = _day_change(field, value, m)
            if m.get("ok") and field in DIST_FIELDS and (отказ := _over_split(books, day, правка)):
                return _json(отказ, 409)
            if bad := _after(books, day, правка):
                return _json(_not_enough(books, day, min(bad, key=bad.get)), 409)
        # Оплата этим путём — без источника: недостающее из ЧП, как было до
        # 3 окт 2026 (STAR теперь пишет оплату через /book/day/pay).
        src_fields = ["pay_src", "pay_rp", "pay_at", "pay_by"] if field == "pay" else []
        if value is None or value == "":
            await db.fin_day_set(day, {"by": who}, unset=[field] + src_fields)
        else:
            await db.fin_day_set(day, {field: value, "by": who}, unset=src_fields or None)
    await _touch(day[:7])
    log.info(f"[fin] {day} {field} → {value!r} · {who or '—'}")
    # Правка раскладки уже подтверждённого дня — в журнал распределения
    # (история на «Выручке»); черновик неподтверждённого дня туда не идёт —
    # его запишет подтверждение.
    if field in DIST_FIELDS and m.get("ok"):
        await _dist_log("set", day, who, field=field, value=value, was=m.get(field))
    await backdate.notify(day, who, "финансы: " + FIELD_T.get(field, field),
                          "" if value in (None, "") else (value if field == "note" else f"{value} AED"))
    return _json({"ok": True, "day": day, "field": field, "value": value,
                  "book": await build(day[:7])})


@require_owner
async def handle_pay_b(request):
    """POST {day, pay, src, rp, as} — оплата Барракуде за день одной
    суммой и откуда взято то, чего не хватило в её стопке (владелец, 3 окт
    2026: «пусть программа предлагает взять или из РП, или из ЧП, или понемногу
    отовсюду»): src 'np' — из ЧП, 'rp' — из РП, 'mix' — из РП rp, остальное из
    ЧП. pay пустое — снять оплату. Больше, чем лежит в ЧП или в РП по книге,
    не взять — 409 not_enough с остатками; «записать всё равно» нет с 27 дек
    2026 (владелец: «никаких минусов»). Взятое с Барракуды оставит без денег
    оплату следующего дня — 409 later_pay {from, day}."""
    try:
        body = await request.json()
        day = _day_arg(body.get("day"))
        pay = _num(body.get("pay"))
        src = str(body.get("src") or "")
        rp_part = _num(body.get("rp")) or 0
        if src not in PAY_SRC or (pay is not None and pay < 0) or rp_part < 0:
            return _json({"error": "bad_request"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if day > _biz_day():
        return _json({"error": "future"}, 400)
    if отказ := await _before_start(day):
        return _json(отказ, 409)
    who = _who(body)
    month = day[:7]
    from_b = from_np = from_rp = 0.0
    async with _CR_LOCK:
        if pay is None:
            await db.fin_day_set(day, {"by": who}, unset=["pay", "pay_src", "pay_rp", "pay_at", "pay_by"])
        else:
            books = await _books_from(day)
            r = next(x for x in books[0]["days"] if x["day"] == day)
            # Барракуда без сегодняшней оплаты — что лежало на её счету, когда платили
            b_have = calc._n(r["stack_b"]) + calc._n(r["pay_b"])
            from_b = min(pay, max(0.0, b_have))
            short = round(pay - from_b, 2)
            if src == "rp":
                from_rp = short
            elif src == "mix":
                if rp_part > short + 0.005:
                    return _json({"error": "bad_split", "short": short}, 400)
                from_rp = round(rp_part, 2)
            from_np = round(short - from_rp, 2)
            mix = src == "mix" and short > 0
            if bad := _after(books, day, lambda x: x.update(
                    pay=pay, pay_src=src if short > 0 else "", pay_rp=round(from_rp, 2) if mix else None)):
                # сколько можно взять на эту оплату с ЧП и с РП — без прежней оплаты этого же дня
                np_have = max(0.0, _stack_low(books, day, "np")[0] + calc._n(r["pay_b_extra"]))
                rp_have = max(0.0, _stack_low(books, day, "rp")[0] + calc._n(r["pay_rp"]))
                if from_np > np_have + 0.005 or from_rp > rp_have + 0.005:
                    return _json({"error": "not_enough", "pay": pay, "short": short, "b": calc._i(b_have),
                                  "np": calc._i(np_have), "rp": calc._i(rp_have),
                                  "from_np": calc._i(from_np), "from_rp": calc._i(from_rp)}, 409)
                # На эту хватает, но её деньгами с Барракуды уже оплачен один из следующих
                # дней — и ему взять будет неоткуда
                k = min(bad, key=bad.get)
                return _json({"error": "later_pay", "from": k, "from_t": STACK_T[k], "day": bad[k]}, 409)
            fields = {"pay": pay, "pay_src": src if short > 0 else "", "pay_at": datetime.now(timezone.utc),
                      "pay_by": who, "by": who}
            unset = []
            if mix:
                fields["pay_rp"] = round(from_rp, 2)
            else:
                unset.append("pay_rp")
            await db.fin_day_set(day, fields, unset=unset or None)
    await _touch(month)
    откуда = (f" · из Барракуды {calc._i(from_b)}" + (f", из ЧП {calc._i(from_np)}" if from_np else "")
              + (f", из РП {calc._i(from_rp)}" if from_rp else "")) if pay is not None else " снята"
    log.info(f"[fin] {day} оплата Барракуде {pay!r}{откуда} · {who or '—'}")
    await backdate.notify(day, who, "финансы: оплата Барракуде",
                          "" if pay is None else f"{pay} AED{откуда}")
    return _json({"ok": True, "day": day, "pay": pay, "from_b": calc._i(from_b), "from_np": calc._i(from_np),
                  "from_rp": calc._i(from_rp), "book": await build(month)})


@require_owner
async def handle_barra_load(request):
    """POST {name, data: base64, month, as} — отчёт Барракуды документом: прочитать
    и сверить с долгом. Книга от загрузки не меняется — меняет ответ
    (handle_barra_say). Не прочитали — 400 с причиной: photo (это снимок), scan
    (снимок внутри PDF), locked, unreadable, no_rows (нет таблицы со счетами),
    no_balance (нет остатка), too_big. 409 before_start — отчёт кончается раньше
    начала учёта; older — уже согласован отчёт на более поздний день."""
    import base64
    try:
        body = await request.json()
        raw = base64.b64decode(str(body.get("data") or ""), validate=True)
        month = _month_arg(body.get("month") or _biz_day()[:7])
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who, name = _who(body), str(body.get("name") or "").strip()[:120]
    if len(raw) > br.MAX_BYTES:
        return _json({"error": "too_big"}, 400)
    try:
        rep = await asyncio.to_thread(br.parse, raw, _biz_day())
    except br.Bad as e:
        log.info(f"[fin] отчёт Барракуды не прочитан: {e.code} · {len(raw)} байт · {who or '—'}")
        return _json({"error": e.code}, 400)
    if отказ := await _before_start(rep["day"]):
        return _json({**отказ, "day": rep["day"]}, 409)
    async with _CR_LOCK:
        last_ok = max((x["day"] for x in await db.fin_barra_agreed()), default="")
        if rep["day"] < last_ok:
            return _json({"error": "older", "day": rep["day"], "agreed": last_ok}, 409)
        now, last = datetime.now(timezone.utc), await db.fin_barra_last()
        if last and last.get("digest") == rep["digest"]:
            # Тот же документ ещё раз: согласованный так и остаётся согласованным,
            # об отклонённом спрашиваем снова.
            await db.fin_barra_set(last["_id"], {"at": now, "by": who, "name": name}, unset=["no"])
        else:
            await db.fin_barra_add({"_id": secrets.token_hex(8), "at": now, "by": who, "name": name, **rep})
    log.info(f"[fin] отчёт Барракуды на {rep['day']}: остаток {rep['balance']} · счетов {len(rep['bills'])},"
             f" оплат {len(rep['pays'])} · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_barra_say(request):
    """POST {id, say: 'yes' | 'no' | 'undo', diff, month, as} — ответ на разницу с
    отчётом. yes — согласовать: закупка сверенных дней — по счетам отчёта,
    остальное расхождение — поправкой долга на его день, долг становится как в
    отчёте. no — оставить наш. undo — снять последний ответ. diff — разница, на
    которую человек смотрел: пока смотрел, она могла стать другой — тогда 409
    changed и свежая книга."""
    try:
        body = await request.json()
        rid, say, diff = str(body.get("id") or ""), str(body.get("say") or ""), _num(body.get("diff"))
        month = _month_arg(body.get("month") or _biz_day()[:7])
        if say not in ("yes", "no", "undo") or not rid or (diff is None and say != "undo"):
            return _json({"error": "bad_request"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who, now = _who(body), datetime.now(timezone.utc)
    async with _CR_LOCK:
        doc = await db.fin_barra_last()
        c = await _barra_cmp(doc, await db.fin_barra_agreed()) if doc and doc["_id"] == rid else None
        drop = say == "undo" and c and next((k for k in ("no", "ok") if doc.get(k)), None)
        if c is None or (say == "undo" and not drop) or (say != "undo" and (c["match"] or c["diff"] != diff)):
            return _json({"error": "changed", "book": await build(month)}, 409)
        since = (doc.get("ok") or {}).get("from") or c["from"]
        if say == "yes":
            first = datetime.strptime(c["from"], "%Y-%m-%d")
            n = (datetime.strptime(doc["day"], "%Y-%m-%d") - first).days + 1
            purch = await _purchases([(first + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(n)])
            orders = {d: {"sum": v, "ids": list(purch[d]["by_id"])} for d, v in c["orders"].items()}
            await db.fin_barra_set(rid, {"ok": {"orders": orders, "fix": c["fix"], "items": c["parts"], "diff": c["diff"],
                                                "from": c["from"], "at": now, "by": who}}, unset=["no"])
        elif say == "no":
            await db.fin_barra_set(rid, {"no": {"diff": c["diff"], "at": now, "by": who}})
        else:
            await db.fin_barra_set(rid, unset=[drop])
        moved = say == "yes" or drop == "ok"
        if moved:
            await _touch(min(since, c["from"])[:7])
            after = (await _barra_cmp(await db.fin_barra_last(), await db.fin_barra_agreed()))["debt"]
    log.info(f"[fin] отчёт Барракуды на {doc['day']}: {say} · разница {c['diff']} · {who or '—'}")
    if moved:
        await backdate.notify(doc["day"], who, "финансы: отчёт Барракуды" + ("" if say == "yes" else " — согласование отменено"),
                              f"долг {c['debt']} → {after} AED")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_day_ok(request):
    """POST {day, aside, collected, as} — старший подтвердил раскладку дня:
    суммы Барракуде и в РП+ замораживаются, день помечен подтверждённым
    (остаток — ЧП+ — считается сам). 409 not_collected {wait: [коды]} — за
    день ещё не сдал район: сначала сбор; over_split {base} — Барракуде и в РП+
    вместе больше выручки дня; not_enough — день уже был подтверждён, и деньги,
    которые новая раскладка забирает со счёта, с него уже ушли."""
    try:
        body = await request.json()
        day = _day_arg(body.get("day"))
        aside = _num(body.get("aside")) or 0
        collected = _num(body.get("collected")) or 0
        if aside < 0 or collected < 0:
            return _json({"error": "bad_number"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if day > _biz_day():
        return _json({"error": "future"}, 400)
    if отказ := await _before_start(day):
        return _json(отказ, 409)
    who = _who(body)
    # Норма дня на минуту подтверждения (с декабря 2026, budget_norm): дальше
    # день живёт с ней — сколько из его РП+ вернуло долг фонда, не меняется,
    # что бы потом ни стало с бюджетом и остатком РП.
    keep_norm = None
    if bn.on(day[:7]):
        try:
            row0 = next((r for r in (await build(day[:7])).get("days") or [] if r.get("day") == day), None)
            if row0 is not None and not row0.get("ok"):
                keep_norm = calc._i(calc._n(row0.get("norm")))
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fin] {day}: норма дня перед подтверждением не посчитана: {e}")
    async with _CR_LOCK:
        m = (await db.fin_days_get(day, day)).get(day) or {}
        # Замок сбора (владелец, 27 ноя 2026: «за несобранную смену нельзя
        # давать распределять выручку»): пока хоть один район не сдал деньги
        # за этот день, подтверждения нет — ни из «Сейфа», ни из «Кассы дня»,
        # ни со страницы сбора; проверка та же, что готовность дня там
        # (owner_routes.cash_split). Уже подтверждённый день правят свободно.
        if not m.get("ok"):
            wait, _got = await _cash_wait(day)
            if wait:
                return _json({"error": "not_collected", "wait": wait}, 409)
        books = await _books_from(day)
        раскладка = lambda r: r.update(aside=aside, collected=collected)      # noqa: E731
        if отказ := _over_split(books, day, раскладка):
            return _json(отказ, 409)
        if m.get("ok") and (bad := _after(books, day, раскладка)):
            return _json(_not_enough(books, day, min(bad, key=bad.get)), 409)
        # Крипты в раскладке нет (владелец, 12 дек 2026): делятся наличные.
        # Крипта дня вся в РП+ и без подтверждения (cr_in) — в журнал
        # распределения она идёт числом на минуту подтверждения.
        fields = {"aside": aside, "collected": collected, "ok": True, "ok_at": datetime.now(timezone.utc),
                  "ok_by": who, "by": who}
        if not m.get("ok") and keep_norm is not None:
            fields["norm"] = keep_norm
        await db.fin_day_set(day, fields)
    await _touch(day[:7])
    log.info(f"[fin] {day} раскладка подтверждена: Барракуде {aside}, РП+ наличными {collected}"
             + (f", норма {fields['norm']}" if "norm" in fields else "") + f" · {who or '—'}")
    book = await build(day[:7])
    row = next((r for r in (book.get("days") or []) if r.get("day") == day), {})
    await _dist_log("ok", day, who, aside=calc._i(calc._n(aside)), collected=calc._i(calc._n(collected)),
                    cr_in=row.get("cr_in"), np_plus=row.get("np_plus"), base=row.get("base"),
                    again=bool(m.get("ok")))
    return _json({"ok": True, "day": day, "book": book})


@require_owner
async def handle_day_undo(request):
    """POST {day, as, window?} — вернуть выручку дня к распределению, сняв
    подтверждение раскладки (владелец, 2 дек 2026: «сделай так, чтобы
    распределение можно было отменить» → «ну как бы вернуть»: в интерфейсе и
    в боте — «вернуть», тем же словом, что у сбора). День
    снова не подтверждён: Барракуда, РП+ и ЧП дня уходят из стопок, деньги
    снова «к распределению»; вписанные суммы остаются в дне черновиком —
    поправить и подтвердить заново. Крипту дня отмена не трогает: она числится
    за РП по заказам, подтверждён день или нет (до 12 дек 2026 крипта дня
    освобождалась, а потраченная не давала отменить — 409 cr_spent).
    Не подтверждён — 409 not_confirmed; до начала учёта —
    409 before_start. В журнал распределения — запись undo с раскладкой, что
    была; подтверждение до журнала (в дне ok_at, в журнале его нет) перед этим
    дописывается в журнал временем подтверждения, чтобы в истории осталось и
    оно (_dist_backfill). Прошедший день уходит владельцам в бот (backdate).
    Ответ — книга месяца и история распределения (window — её глубина в
    днях), чтобы странице истории не перечитывать."""
    try:
        body = await request.json()
        day = _day_arg(body.get("day"))
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if отказ := await _before_start(day):
        return _json(отказ, 409)
    who = _who(body)
    # Выручка и ЧП дня — пока он ещё подтверждён: в запись отмены, как в подтверждение
    row = next((r for r in ((await build(day[:7])).get("days") or []) if r.get("day") == day), {})
    async with _CR_LOCK:
        m = (await db.fin_days_get(day, day)).get(day) or {}
        if not m.get("ok"):
            return _json({"error": "not_confirmed"}, 409)
        split = {"aside": calc._i(calc._n(m.get("aside"))), "collected": calc._i(calc._n(m.get("collected"))),
                 "cr_in": row.get("cr_in"), "np_plus": row.get("np_plus"), "base": row.get("base")}
        await _dist_backfill(day, m, split)
        # норма подтверждения уходит вместе с ним: день снова к распределению
        await db.fin_day_set(day, {"by": who}, unset=["ok", "ok_at", "ok_by", "norm"])
    await _touch(day[:7])
    log.info(f"[fin] {day} выручка возвращена к распределению (было: Барракуде {split['aside']}, "
             f"РП+ наличными {split['collected']}) · {who or '—'}")
    await _dist_log("undo", day, who, **split)
    await backdate.notify(day, who, "финансы: выручка возвращена к распределению",
                          f"было: Барракуде {split['aside']}, в РП {split['collected']} AED")
    try:
        window = int(body.get("window") or 30)
    except (TypeError, ValueError):
        window = 30
    import owner_routes as _own
    # view: days — ответ историей «Выручки» по дням (её «Вернуть», 19 дек 2026), иначе — прежней историей распределения
    hist = await _own.cash_days(window) if str(body.get("view") or "") == "days" else await _own.cash_history(window, "dist")
    return _json({"ok": True, "day": day, "book": await build(day[:7]), **hist})


async def _dist_backfill(day: str, m: dict, split: dict) -> None:
    """Подтверждение до журнала (в дне ok_at, в журнале записи ok рядом с ним
    нет) перед отменой дописать в журнал временем и именем подтверждения:
    после отмены ok_at снят, из книги его больше не восстановить, и в истории
    осталась бы одна отмена без подтверждения. Журнал не прочитался — ничего
    не дописываем (лучше без строки, чем вторая такая же)."""
    at = m.get("ok_at")
    if not at:
        return
    if isinstance(at, datetime):
        at = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).isoformat()
    at = str(at)

    def ts(s) -> float:
        try:
            return datetime.fromisoformat(str(s or "").replace(" ", "T").replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    try:
        had = [e for e in await db.dist_events_day(day) if e.get("kind") == "ok" and abs(ts(e.get("at")) - ts(at)) < 120]
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[fin] журнал распределения: {day} не прочитан: {e}")
        return
    if not had:
        await _dist_log("ok", day, str(m.get("ok_by") or m.get("by") or ""), at=at, **split)


async def _dist_log(kind: str, day: str, who: str, at: str | None = None, **fields) -> None:
    """Запись в журнал распределения db.dist_events — по ней история на
    странице «Выручка» (владелец, 2 дек 2026: «история должна быть и сбора и
    распределения»). kind: ok — «Подтвердить распределение» (раскладка и
    выручка дня на момент подтверждения), set — правка поля уже подтверждённого
    дня (field, value, was), undo — подтверждение отменено (раскладка, что
    была). at — время записи, если не сейчас (подтверждение до журнала,
    дописанное при отмене). Кто — именем, как дал клиент (as); id в журнал не
    пишется. Никогда не роняет запись в книгу: ошибка журнала — предупреждение
    в лог."""
    try:
        await db.dist_event_add({"kind": kind, "day": day, "by": (who or "").strip() or "—",
                                 "at": at or datetime.now(timezone.utc).isoformat(), **fields})
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[fin] журнал распределения: {kind} {day} не записан: {e}")


async def _before_start(day: str) -> dict | None:
    """День раньше начала учёта — деньгами не двигать (владелец, 14 окт 2026)."""
    import fin_start
    start = await fin_start.get()
    if fin_start.before(day, start):
        return {"error": "before_start", "from": start}
    return None


def _safe_fact(mdoc: dict, days: list) -> dict | None:
    """Пересчёт сейфа по стопкам против книги на день пересчёта: разница по
    каждой стопке. None — не считали."""
    vals = {k[5:-5]: mdoc.get(k) for k in FACT_FIELDS if mdoc.get(k) is not None}
    if not vals:
        return None
    day = str(mdoc.get("safe_fact_day") or "")
    row = next((r for r in days if r["day"] == day), None) or (days[-1] if days else {})
    out = {"day": day, "by": mdoc.get("safe_fact_by") or ""}
    for k in ("b", "rp", "np"):
        v = vals.get(k)
        book = calc._n(row.get(f"stack_{k}"))
        out[k] = None if v is None else calc._i(calc._n(v))
        out[f"book_{k}"] = calc._i(book)
        out[f"diff_{k}"] = None if v is None else calc._i(calc._n(v) - book)
    return out


@require_owner
async def handle_start_set(request):
    """POST {day, as} — «Учёт с»: день, с которого ведётся книга (fin_start).
    Пустой day — снять. Всё раньше — «до учёта»."""
    import fin_start
    try:
        body = await request.json()
        raw = str(body.get("day") or "").strip()
        day = _day_arg(raw) if raw else ""
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    # Старт назначают и накануне вечером — на смену, что откроется утром:
    # завтрашний учётный день можно, дальше — нет.
    if day and day > (datetime.strptime(_biz_day(), "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d"):
        return _json({"error": "future"}, 400)
    who = _who(body)
    was = await fin_start.get()
    await fin_start.set_day(day or None, who)
    for m in {(day or was or _biz_day())[:7], (was or day or _biz_day())[:7]}:
        await _touch(m)
    log.info(f"[fin] учёт с {day or '—'} (было {was or '—'}) · {who or '—'}")
    return _json({"ok": True, "day": day or None, "book": await build((day or _biz_day())[:7])})


async def _line_get(month: str, lid: str):
    """Статья расхода: (документ, годится ли). Пустой id — расход вне плана."""
    if not lid:
        return None, True
    ln = await db.fin_budget_line_get(lid)
    return ln, bool(ln) and ln.get("month") == month


@require_owner
async def handle_entry_add(request):
    """POST {day, book: rp|np|in|mv, amount, comment, who, line, kind, pay, as} —
    строка расхода из фонда (rp, со строкой бюджета), выплаты из прибыли (np),
    прихода в фонд (in) или перевода между счетами (mv: from, to).

    pay = crypto — деньги с кошелька, а не из сейфа: расход из РП — из кармана
    РП; перевод — крипта из кармана РП в карман ЧП или обратно (владелец,
    12 дек 2026: «надо добавить возможность забирать крипту из рп в чп тоже /
    то есть сделать такой вид перевода»), другие пары счетов — 400 bad_move;
    выплата из прибыли — из кармана ЧП. В кармане не хватает (этим днём или
    любым следующим) — 409 no_crypto {have, pocket}: перевод так и не пройдёт,
    а расход, вывод в наличные и выплата пройдут с force — деньги уже ушли.
    Такая трата уже пришла отчётом кошелька — 409 in_report (_cr_gate).

    Наличные уходят только в пределах того, что на счету лежит, — этим днём и
    каждым следующим: 409 not_enough {from, from_t, have, day}, force не читается
    (владелец, 27 дек 2026: «никаких минусов»)."""
    try:
        body = await request.json()
        day = _day_arg(body.get("day"))
        book = str(body.get("book") or "rp")
        if book not in BOOKS:
            return _json({"error": "bad_book"}, 400)
        amount = _num(body.get("amount"))
        # Возврат депозита, удержанный целиком (владелец, 4 окт 2026): в РП
        # приходит ноль, но запись нужна — она закрывает депозит удержанием.
        нулевой_возврат = (book == "in" and str(body.get("src") or "") == "deposit"
                           and (_num(body.get("lost")) or 0) > 0 and amount is not None and amount == 0)
        if amount is None or amount < 0 or (amount <= 0 and not нулевой_возврат):
            return _json({"error": "bad_amount"}, 400)
        kind = str(body.get("kind") or "")
        if kind not in ENTRY_KINDS or (kind and book != "rp"):
            return _json({"error": "bad_kind"}, 400)
        line = str(body.get("line") or "")[:24] if book == "rp" else ""
        ln, ok = await _line_get(day[:7], line)
        if not ok:
            return _json({"error": "bad_line"}, 400)
        who = str(body.get("who") or "").strip()[:60]
        # билет: откуда и куда летит — для учёта, кому что покупали
        route_from = str(body.get("route_from") or "").strip()[:40] if book == "rp" else ""
        route_to = str(body.get("route_to") or "").strip()[:40] if book == "rp" else ""
        if kind and not who:
            return _json({"error": "who_required"}, 400)
        # Перевод между стопками (владелец, 3 окт 2026): откуда и куда — разные
        # стопки сейфа; комментарий по желанию, дата — день записи.
        mv_from = str(body.get("from") or "") if book == "mv" else ""
        mv_to = str(body.get("to") or "") if book == "mv" else ""
        if book == "mv" and (mv_from not in STACKS or mv_to not in STACKS or mv_from == mv_to):
            return _json({"error": "bad_move"}, 400)
        # Доп. РП+ «из крипты» (владелец, 30 сен 2026): вывели USDT наличными в
        # фонд. Отметка нужна, чтобы потом знать, сколько крипты уже забрали.
        src = str(body.get("src") or "") if book == "in" else ""
        if src not in ("", "crypto", "deposit"):
            return _json({"error": "bad_src"}, 400)
        # Депозит (владелец, 4 окт 2026: «там же, где указываем, за что
        # оплатили, доп. графа депозит»): деньги ушли из РП, но они наши и
        # вернутся через Доп. РП+. Только у расхода из фонда без вида.
        deposit = bool(body.get("deposit")) and book == "rp" and not kind
        dep_of = str(body.get("dep_of") or "")[:24] if src == "deposit" else ""
        lost = (_num(body.get("lost")) or 0) if src == "deposit" else 0
        if src == "deposit" and (not dep_of or lost < 0):
            return _json({"error": "bad_deposit"}, 400)
        # Списать из депозита/аванса (владелец, 5 окт 2026: «счёт на 3000, платим
        # 2000 — из аванса 1000 он себе забрал»; у здания при «Оплатил» — «депозит
        # сгорел»): часть суммы покрывается тем, что уже лежит у контрагента.
        # Только у расхода по статье без вида; у взноса депозита списания нет.
        dep_use = (_num(body.get("dep_use")) or 0) if book == "rp" and not kind and not deposit else 0
        if dep_use < 0 or dep_use > amount + 0.005 or (dep_use > 0 and not line):
            return _json({"error": "bad_dep_use"}, 400)
        # Чем платили расход из РП (владелец, 2 окт 2026): наличными — из
        # наличных РП, криптой — с кошелька, из кармана РП. С 12 дек 2026
        # «криптой» бывают ещё перевод РП ⇄ ЧП и выплата из ЧП.
        pay_way = str(body.get("pay") or "") if book in ("rp", "mv", "np") else ""
        if pay_way not in PAY_WAYS:
            return _json({"error": "bad_pay"}, 400)
        # Крипта на кошельке — только у РП и ЧП: у Барракуды кармана нет.
        if book == "mv" and pay_way == "crypto" and {mv_from, mv_to} != {"rp", "np"}:
            return _json({"error": "bad_move"}, 400)
        # Комиссия вывода крипты — в USDT, как её сняли (владелец, 2 окт 2026).
        fee_usdt = (_num(body.get("fee_usdt"), 6) or 0) if src == "crypto" else 0
        if fee_usdt < 0:
            return _json({"error": "bad_fee"}, 400)
        import photos
        photo, bad = photos.decode(body.get("photo"))
        if bad:
            return _json({"error": bad}, 400)
        thumb = photos.thumb(body.get("thumb")) if photo else ""
        # «Чека нет» (владелец, 11 дек 2026: «сделай так чтобы можно было указать
        # что чека нет»): чек у расхода из РП по желанию, и запись без снимка не
        # говорила, почему его нет — не приложили или его не бывает. Отметка —
        # только у расхода из РП и только без снимка: со снимком она ни к чему.
        no_receipt = bool(body.get("no_receipt")) and book == "rp" and not photo
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    # Чек у расхода из РП — по желанию (владелец, 9 дек 2026: «Сделать так, чтобы
    # расходы РП− можно было вносить без обязательной загрузки чека»). До этого
    # дня расход без снимка не принимался (400 no_photo; владелец: «все
    # обязательно с чеками»), кроме аренды офисов и рекламы (12 сен: «нажал
    # кнопку — оплатил, расход засчитан»); у рента машин чек был обязателен с
    # 29 сен («чтобы вместе с оплатой нужно было и чеки загружать»). Теперь без
    # снимка принимается любой расход, а приложенный снимок сохраняется, как и
    # прежде (photo в записи, сам кадр — под fin:<id>).
    # До начала учёта (fin_start): расход по статье записать можно — он ляжет в
    # факт бюджета, стопки не тронет (compute обнуляет день). Всё, что двигает
    # деньги между счетами или депозиты, — только с дня старта.
    if book != "rp" or deposit or src or pay_way == "crypto":
        if отказ := await _before_start(day):
            return _json(отказ, 409)
    # «Что-то ещё» без слов — просто сумма в никуда: за что, обязательно.
    if ln and (ln.get("name") or "") == OTHER_NAME and not str(body.get("comment") or "").strip():
        return _json({"error": "no_comment"}, 400)
    # Заправка — на машину. Страница «Бензин» шлёт поле car, и без машины из
    # общего списка расход не примем (пустое поле, машина, которую уже убрали).
    # Страница, открытая до обновления, поля не знает — её запись уйдёт без
    # машины, как все до этого дня; так же без машины ложатся пополнения
    # топливной карты из отчёта кошелька (wallet_ledger). У других статей поле
    # не читается вовсе.
    машина = None
    if book == "rp" and not kind and _is_fuel(ln) and "car" in body:
        cid = str(body.get("car") or "").strip()
        машина = next((c for c in await db.cars_all() if str(c.get("_id") or "") == cid), None) if cid else None
        if not машина or not car_label(машина):
            return _json({"error": "car_required"}, 400)
    by = _who(body)
    doc = {"_id": secrets.token_hex(6), "day": day, "book": book, "amount": amount,
           "comment": str(body.get("comment") or "").strip()[:120],
           "who": who, "line": line, "kind": kind, "by": by, "at": datetime.now(timezone.utc),
           "photo": bool(photo)}
    if no_receipt:
        doc["no_receipt"] = True
    if route_from or route_to:
        doc["route_from"], doc["route_to"] = route_from, route_to
    if машина:
        doc["car"], doc["car_t"] = str(машина.get("_id") or ""), car_label(машина)
    if src:
        doc["src"] = src
    if deposit:
        doc["deposit"] = True
    if src == "deposit":
        # Возврат — к конкретному депозиту и не больше, чем там ещё лежит
        # (с учётом удержанного); раньше дня внесения вернуться не могло.
        dep = await db.fin_entry_get(dep_of)
        if not dep or dep.get("book") != "rp" or not dep.get("deposit"):
            return _json({"error": "no_deposit"}, 404)
        if day < str(dep.get("day") or ""):
            return _json({"error": "before_paid"}, 400)
        было = await db.fin_entries_where({"book": "in", "src": "deposit", "dep_of": dep_of})
        left = calc._n(dep.get("amount")) - sum(calc._n(x.get("amount")) + calc._n(x.get("lost")) for x in было)
        # списанное в оплату (dep_uses у расходов) тоже уже не лежит
        for r in await db.fin_entries_where({"book": "rp", "dep_uses.of": dep_of}):
            left -= sum(calc._n(u.get("amount")) for u in (r.get("dep_uses") or []) if str(u.get("of")) == dep_of)
        if amount + lost > left + 0.005:
            return _json({"error": "too_much", "have": calc._i(max(0.0, left))}, 409)
        doc["dep_of"] = dep_of
        if lost > 0:
            doc["lost"] = lost
    if dep_use > 0:
        # Покрыть можно только тем, что лежит у контрагента по этой статье
        # (за все месяцы, по id и названию); раскладывается по депозитам —
        # старые первыми, у каждого потом видно, сколько из него списано.
        rows = await _line_deposits(ln)
        have = sum(calc._n(x.get("left")) for x in rows)
        if dep_use > have + 0.005:
            return _json({"error": "no_balance", "have": calc._i(max(0.0, have))}, 409)
        doc["dep_use"] = calc._i(dep_use)
        doc["dep_uses"] = _dep_allocate(dep_use, rows)
    if book == "mv":
        doc["from"], doc["to"] = mv_from, mv_to
    if book == "rp" and pay_way == "cash":
        # «Наличными» — тоже ответ и лежит в записи: расход без поля pay — тот,
        # у которого чем платили не спросили (wallet_check.lookalikes)
        doc["pay"] = "cash"
    async with _CR_LOCK:
        двойник, другой = None, []
        # Наличные уходят со счёта сейфа — не больше, чем на нём лежит
        счёт = mv_from if book == "mv" else book if book == "np" or (book == "rp" and RP_OUT_STRICT) else ""
        if счёт and pay_way != "crypto":
            if отказ := await _cash_check(day, счёт, amount - dep_use):
                return _json(отказ, 409)
        if pay_way == "crypto":
            отказ = None
            if book == "mv":
                # перевод — из кармана, откуда переводят
                отказ = await _cr_spend_check(day, amount, mv_from)
            elif amount - dep_use > 0.005:
                # криптой уходит только то, что не покрыто депозитом; выплата из
                # прибыли — из кармана ЧП
                отказ, двойник, другой = await _cr_gate(body, book, day, amount - dep_use,
                                                        pocket="np" if book == "np" else "rp")
            if отказ:
                return _json(отказ, 409)
            doc["pay"] = "crypto"
        комиссия = None
        if src == "crypto":
            # Вывод крипты в наличные: из кармана РП «на кошельке» в наличную
            # стопку РП, всей суммой. Наличных пришло amount, а крипты ушло
            # amount + наша половина комиссии — столько и должно лежать в кармане.
            import crypto_book
            курс = crypto_book.rate()
            fee = round(float(fee_usdt) * курс, 2)                 # вся комиссия, в наших дирхамах
            наша = round(fee * crypto_book.FEE_OURS, 2)            # половина — на нас
            отказ, двойник, другой = await _cr_gate(body, book, day, amount, fee=fee, need=round(amount + наша, 2))
            if отказ:
                return _json(отказ, 409)
            if наша > 0:
                # Наша половина — расход РП «криптой», своей строкой в РП−:
                # по ней видно, куда ушла разница между наличными и USDT.
                комиссия = {"_id": secrets.token_hex(6), "day": day, "book": "rp", "amount": наша,
                            "comment": "Комиссия за вывод крипты", "who": "", "line": "", "kind": "",
                            "by": by, "at": datetime.now(timezone.utc), "photo": False, "pay": "crypto",
                            "fee_of": doc["_id"], "fee_usdt": fee_usdt, "fee": fee}
                doc.update(fee_usdt=fee_usdt, fee=fee, fee_ours=наша,
                           fee_entry=комиссия["_id"], fee_rate=курс)
        if другой:
            doc["chk"] = другой
        if photo:
            await db.expense_photo_set("fin:" + doc["_id"], photo, thumb)
        await db.fin_entry_add(doc)
        if комиссия:
            await db.fin_entry_add(комиссия)
        if pay_way == "crypto" or src == "crypto":
            await _cr_done(doc, двойник)
    await _touch(day[:7])
    log.info(f"[fin] {day} {book} +{amount} «{doc['comment']}» {who} · {by or '—'}"
             + (f" · машина {doc['car_t']}" if doc.get("car_t") else "")
             + (f" · {STACK_T[mv_from]} → {STACK_T[mv_to]}" if book == "mv" else "")
             + (" · криптой" if pay_way == "crypto" else " · наличными" if pay_way == "cash" and book == "rp" else "")
             + (" · запись из отчёта заменена" if двойник else " · не та, что в отчёте" if другой else "")
             + (" · депозит" if deposit else "")
             + (" · чек" if photo else " · чека нет" if no_receipt else "")
             + (f" · из депозита {doc['dep_use']}" if doc.get("dep_use") else "")
             + (" · вывод крипты в наличные" if src == "crypto" else "")
             + (f" · комиссия {doc['fee_usdt']} USDT = {doc['fee']} AED, наша половина {doc['fee_ours']}"
                if doc.get("fee_ours") else ""))
    await backdate.notify(day, by, "финансы: " + (f"перевод {STACK_T[mv_from]} → {STACK_T[mv_to]}" if book == "mv"
                                                 else BOOK_T.get(book, book))
                          + (" криптой" if pay_way == "crypto" and book != "rp" else ""),
                          f"{amount} AED {who} {doc['comment']}".strip()
                          + (f" · {doc['car_t']}" if doc.get("car_t") else ""))
    return _json({"ok": True, "id": doc["_id"], "fee": doc.get("fee"), "fee_ours": doc.get("fee_ours"),
                  "fee_id": doc.get("fee_entry") or "", "in_report": bool(двойник),
                  "book": await build(day[:7])})


@require_owner
async def handle_entry_photo(request):
    """GET /api/owner/finance/book/photo/{id} — чек к расходу из РП."""
    eid = (request.match_info.get("id") or "").strip()
    img = await db.expense_photo("fin:" + eid) if eid else b""
    if not img:
        return _json({"error": "no_photo"}, 404)
    return web.Response(body=img, content_type="image/jpeg",
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=86400"})


@require_owner
async def handle_entry_photo_set(request):
    """POST {id, photo, thumb, as} — чек к уже внесённому расходу из РП
    (владелец, 11 дек 2026: «сделай возможность к любому расходу вернуться
    чтобы чек прикрепить»). С 9 дек расход принимается и без снимка; чек,
    который нашёлся позже, прикладывают к той же записи: кадр ложится под
    fin:<id>, как при записи со снимком, отметка «чека нет» снимается, в
    записи остаётся, кто и когда приложил (photo_by, photo_at).

    Денег не двигает — день, сумма и счета записи прежние, — поэтому можно и
    у прошедшего дня, и до начала учёта, а владельцам о правке задним числом
    не пишем. Расход — любая запись книги «РП−»: по статье, вне статей,
    зарплата, из отчёта кошелька. Чек у записи уже есть — отказ 409 has_photo:
    чужой снимок молча не заменяем. Пустой или битый снимок — 400, как при
    записи расхода."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
        import photos
        photo, bad = photos.decode(body.get("photo"))
        if bad or not photo:
            return _json({"error": bad or "bad_photo"}, 400)
        thumb = photos.thumb(body.get("thumb"))
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_entry_get(eid) if eid else None
    if not old:
        return _json({"error": "not_found"}, 404)
    if (old.get("book") if old.get("book") in BOOKS else "rp") != "rp":
        return _json({"error": "bad_book"}, 400)
    by = _who(body)
    # отметка — первой и с условием «чека ещё нет»: кадр кладёт только тот, кто её поставил.
    # У снимка своя метка (photo_tag): чек можно убрать и приложить другой, и по метке страница
    # берёт новый снимок, а не прежний, который уже показывала.
    if old.get("photo") or not await db.fin_entry_photo_on(eid, by, secrets.token_hex(4)):
        # отметка не встала: чек уже приложил другой — или запись отменили, пока шёл снимок
        if not old.get("photo") and not await db.fin_entry_get(eid):
            return _json({"error": "not_found"}, 404)
        return _json({"error": "has_photo"}, 409)
    try:
        await db.expense_photo_set("fin:" + eid, photo, thumb)
    except Exception as e:                        # noqa: BLE001
        # кадр не лёг — отметку возвращаем как была: запись «с чеком» без самого
        # чека хуже, чем запись без него
        log.warning(f"[fin] чек к записи {eid} не сохранён: {e}")
        await db.fin_entry_set(eid, {"photo": False, **{k: old[k] for k in ("no_receipt", "no_receipt_by", "no_receipt_at")
                                                         if old.get("no_receipt") and old.get(k) is not None}})
        await db.fin_entry_unset(eid, ["photo_by", "photo_at", "photo_tag"])
        return _json({"error": "photo_failed"}, 500)
    log.info(f"[fin] {old.get('day')} rp {old.get('amount')} «{old.get('comment') or ''}» чек приложен · {by or '—'}")
    return _json({"ok": True, "id": eid,
                  "book": await build(str(old.get("day") or "")[:7] or _biz_day()[:7])})


@require_owner
async def handle_entry_photo_del(request):
    """DELETE {id, v, as} — убрать чек, приложенный к расходу из РП. Владелец,
    11 дек 2026, на вопрос «Дать убрать приложенный к расходу чек?» — «Да,
    добавить»: приложили не тот снимок — до этого оставалось отменить расход и
    внести его заново. Запись остаётся как была, только без чека: к ней снова
    можно приложить чек или сказать «чека нет».

    v — метка снимка, который человек видел (photo_tag из книги; у чека,
    снятого при записи расхода, пустая). У записи уже другой снимок — отказ
    409 photo_changed: не виденный снимок молча не убираем. Чека у записи уже
    нет — 409 photo_gone.

    Денег не двигает, поэтому, как и чек к записи (handle_entry_photo_set),
    можно у прошедшего дня и до начала учёта, и владельцам о правке задним
    числом не пишем. Кадр убирается совсем, как при отмене расхода; в записи
    остаётся, кто и когда убрал (photo_off_by, photo_off_at)."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
        v = str(body.get("v") or "")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_entry_get(eid) if eid else None
    if not old:
        return _json({"error": "not_found"}, 404)
    if (old.get("book") if old.get("book") in BOOKS else "rp") != "rp":
        return _json({"error": "bad_book"}, 400)
    if not old.get("photo"):
        return _json({"error": "photo_gone"}, 409)
    if v != str(old.get("photo_tag") or ""):
        return _json({"error": "photo_changed"}, 409)
    by = _who(body)
    # кадр вынимаем первым: пока отметка стоит, другой снимок к записи не приложить.
    # Отметку снимаем с той же меткой снимка: чек, который успели убрать и приложить
    # заново, пока шёл этот запрос, останется на месте (кадр вернём ниже)
    kept = await db.expense_photo_take("fin:" + eid)
    try:
        ok = await db.fin_entry_photo_off(eid, by, v)
    except Exception as e:                        # noqa: BLE001
        # отметка не снялась — кадр кладём обратно: запись «с чеком» без самого
        # чека хуже, чем чек, который не убрали
        log.warning(f"[fin] чек у записи {eid} не убран: {e}")
        await db.expense_photo_back(kept)
        return _json({"error": "photo_failed"}, 500)
    if not ok:
        cur = await db.fin_entry_get(eid)
        if not cur:
            # расход отменили, пока шёл запрос, — кадр ушёл вместе с ним
            return _json({"error": "not_found"}, 404)
        if cur.get("photo"):
            # отметка стоит — кадр на место (если там не лежит уже другой)
            await db.expense_photo_back(kept)
            if v != str(cur.get("photo_tag") or ""):
                # чек успели убрать и приложить другой: его человек не видел
                return _json({"error": "photo_changed"}, 409)
            return _json({"error": "photo_failed"}, 500)
        # чек успели убрать с другого телефона
        return _json({"error": "photo_gone"}, 409)
    log.info(f"[fin] {old.get('day')} rp {old.get('amount')} «{old.get('comment') or ''}» чек убран · {by or '—'}")
    return _json({"ok": True, "id": eid,
                  "book": await build(str(old.get("day") or "")[:7] or _biz_day()[:7])})


@require_owner
async def handle_entry_no_receipt(request):
    """POST {id, on, as} — «чека нет» у уже внесённого расхода из РП: поставить
    (on: true) или снять (on: false). Владелец, 11 дек 2026, на вопрос «Отмечать
    «Чека нет» и у уже внесённых расходов?» — «Да, добавить»: до этого отметку
    можно было сказать только при записи расхода, а расход, внесённый без неё,
    так и стоял без чека и без слова, почему его нет.

    Страница шлёт то состояние, какое хочет видеть, а не «переключи»: два
    нажатия с двух телефонов не съедают друг друга, повтор ничего не меняет.
    Денег не двигает, поэтому, как и чек к записи (handle_entry_photo_set),
    можно у прошедшего дня и до начала учёта, и владельцам о правке задним
    числом не пишем. У записи есть чек — отказ 409 has_photo: с чеком отметка
    ни к чему. Кто и когда поставил — в записи (no_receipt_by, no_receipt_at)."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
        on = body.get("on")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not isinstance(on, bool):
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_entry_get(eid) if eid else None
    if not old:
        return _json({"error": "not_found"}, 404)
    if (old.get("book") if old.get("book") in BOOKS else "rp") != "rp":
        return _json({"error": "bad_book"}, 400)
    if old.get("photo"):
        return _json({"error": "has_photo"}, 409)
    by = _who(body)
    if bool(old.get("no_receipt")) != on:
        if not await db.fin_entry_no_receipt(eid, on, by):
            # не встала: запись отменили — или к ней успели приложить чек, пока шёл запрос
            if not await db.fin_entry_get(eid):
                return _json({"error": "not_found"}, 404)
            return _json({"error": "has_photo"}, 409)
        log.info(f"[fin] {old.get('day')} rp {old.get('amount')} «{old.get('comment') or ''}» "
                 f"{'чека нет' if on else 'отметка «чека нет» снята'} · {by or '—'}")
    return _json({"ok": True, "id": eid, "no_receipt": on,
                  "book": await build(str(old.get("day") or "")[:7] or _biz_day()[:7])})


@require_owner
async def handle_entry_pay(request):
    """POST {id, pay: cash | crypto, ask, twin, force, as} — чем на самом деле
    оплатили уже внесённый расход из РП. Владелец, 16 дек 2026: «почему когда я
    заполняю rp-, мне не предлагаются опции, откуда это списывать… почему ты
    просто из РП берешь»: расходы, записанные, пока страница не спрашивала,
    стоят наличными, и поправить их можно было только отменив и внеся заново.

    Деньги переезжают между наличной стопкой РП и кошельком тем же днём, каким
    стоит расход. Депозит, выделенный из расхода, меняется вместе с ним — с
    кошелька (или из сейфа) они ушли одним разом. Криптой — только с первого
    дня учёта и теми же вопросами, что при записи (_cr_gate). Наличными — строка
    отчёта, в которой этот расход узнали, снова сама по себе; наличных в РП
    столько нет — 409 not_enough.

    Не меняется: из выручки на руках у водителя, комиссия вывода (400
    no_switch) и расход из отчёта кошелька (409 from_report): там сказано, что
    деньги ушли с кошелька."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
        way = str(body.get("pay") or "")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if way not in ("cash", "crypto"):
        return _json({"error": "bad_pay"}, 400)
    import crypto_book
    by = _who(body)
    двойник = None
    async with _CR_LOCK:
        old = await db.fin_entry_get(eid) if eid else None
        if not old:
            return _json({"error": "not_found"}, 404)
        if (old.get("book") if old.get("book") in BOOKS else "rp") != "rp":
            return _json({"error": "bad_book"}, 400)
        if old.get("pay") == "hands" or old.get("fee_of"):
            return _json({"error": "no_switch"}, 400)
        if old.get("wal"):
            return _json({"error": "from_report"}, 409)
        day = str(old.get("day") or "")
        root = str(old.get("split_of") or eid)
        parts = await db.fin_entries_where({"$or": [{"_id": root}, {"split_of": root}]}) or [old]
        сумма = calc._i(sum(crypto_book._spent(x) for x in parts))
        было = "crypto" if old.get("pay") == "crypto" else "cash"
        fields = {"pay": way, "pay_at": datetime.now(timezone.utc), "pay_by": by}
        if way == "crypto" and было != "crypto":
            if отказ := await _before_start(day):
                return _json(отказ, 409)
            другой = []
            if сумма > 0.005:
                отказ, двойник, другой = await _cr_gate(body, "rp", day, сумма)
                if отказ:
                    return _json(отказ, 409)
            if другой:
                fields["chk"] = другой
        if way == "cash" and было == "crypto" and RP_OUT_STRICT:
            if отказ := await _cash_check(day, "rp", сумма):
                return _json(отказ, 409)
        for x in parts:
            await db.fin_entry_set(str(x["_id"]), fields)
        if way != было:
            if way == "crypto":
                await _cr_done(next((x for x in parts if str(x["_id"]) == root), old), двойник)
            else:
                for x in parts:
                    await _cr_gone(x)
    if way != было:
        await _touch(day[:7])
        слово = {"cash": "наличными", "crypto": "криптой"}
        log.info(f"[fin] {day} rp {сумма} «{old.get('comment') or ''}» оплачено {слово[way]} (было {слово[было]})"
                 f"{' · запись из отчёта заменена' if двойник else ''} · {by or '—'}")
        await backdate.notify(day, by, f"финансы: расход из РП оплачен {слово[way]}, а не {слово[было]}",
                              f"{сумма} AED {old.get('who') or ''} {old.get('comment') or ''}".strip())
    return _json({"ok": True, "id": eid, "pay": way, "was": было, "in_report": bool(двойник),
                  "book": await build(day[:7])})


@require_owner
async def handle_entry_del(request):
    """DELETE {id, as} — убрать строку; аванс тянет за собой своё удержание.
    Перевод криптой между карманами РП и ЧП убирается, только пока крипта лежит
    в кармане, куда её перевели: уже потрачена или забрана — 409 cr_spent
    {have, pocket}. Так же и наличные: перевод и приход в РП убираются, пока эти
    деньги не потратили и счёт не уйдёт в минус, — иначе 409 spent {from, have}."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_entry_get(eid)
    if not old:
        return _json({"error": "not_found"}, 404)
    if old.get("deposit"):
        # По депозиту уже записан возврат или списание в оплату — сперва убрать
        # их, иначе возврат повиснет без того, что возвращали.
        used = await db.fin_entries_where({"book": "in", "src": "deposit", "dep_of": eid})
        used += await db.fin_entries_where({"book": "rp", "dep_uses.of": eid})
        if used:
            return _json({"error": "dep_used", "n": len(used)}, 409)
    day = str(old.get("day") or "")
    async with _CR_LOCK:
        if old.get("book") == "mv" and old.get("pay") == "crypto":
            # перевод вернётся в карман, откуда ушёл, — значит, уйдёт из того,
            # куда пришёл: там должно хватать этим днём и каждым следующим
            отказ = await _cr_spend_check(day, calc._n(old.get("amount")),
                                          "np" if old.get("to") == "np" else "rp")
            if отказ:
                return _json({**отказ, "error": "cr_spent"}, 409)
        elif old.get("book") in ("mv", "in") and not await _before_start(day):
            def без_неё(r):
                r["moves"] = [x for x in r["moves"] if x.get("id") != eid]
                if old["book"] == "in":
                    r["extra_rp"] = calc._n(r["extra_rp"]) - calc._n(old.get("amount"))
            books = await _books_from(day)
            if _after(books, day, без_неё):
                # называем счёт, куда эти деньги пришли: с него их уже нет
                return _json(_not_enough(books, day, str(old.get("to") or "rp"), "spent"), 409)
        await db.fin_entry_del(eid)
        if old.get("split_of"):
            # Депозит, выделенный из расхода (handle_entry_split): убрали его —
            # сумма возвращается в тот расход, деньги-то ушли одним переводом.
            parent = await db.fin_entry_get(str(old["split_of"]))
            if parent:
                back = {"amount": calc._i(calc._n(parent.get("amount")) + calc._n(old.get("amount")))}
                if old.get("cr_free") or parent.get("cr_free"):
                    back["cr_free"] = calc._i(calc._n(parent.get("cr_free")) + calc._n(old.get("cr_free")))
                await db.fin_entry_set(str(old["split_of"]), back)
        if old.get("hands_extra"):
            await _hands_extra_drop(old)
        # Вывод крипты убрали — его комиссия уходит вместе с ним. Убрали одну
        # комиссию — вывод остаётся, но уже без неё (и без её части из
        # свободной крипты).
        if old.get("fee_entry"):
            await db.fin_entry_del(str(old["fee_entry"]))
        if old.get("fee_of"):
            await db.fin_entry_unset(str(old["fee_of"]),
                                     ["fee_usdt", "fee", "fee_ours", "fee_free", "fee_entry", "fee_rate"])
        else:
            await _cr_gone(old)
    if old.get("photo"):
        await db.expense_photo_del("fin:" + eid)
    if old.get("item"):
        await db.fin_pay_item_del(str(old["item"]))
    await _touch(str(old.get("day") or "")[:7] or _biz_day()[:7])
    who = _who(body)
    log.info(f"[fin] {old.get('day')} {old.get('book')} −{old.get('amount')} убрано · {who or '—'}")
    await backdate.notify(str(old.get("day") or ""), who, "финансы: строка убрана",
                          f"{old.get('amount')} AED {old.get('comment') or ''}".strip())
    return _json({"ok": True, "book": await build(str(old.get("day") or "")[:7])})


@require_owner
async def handle_entry_split(request):
    """POST {id, amount, as} — выделить из расхода депозит (владелец, 20 окт
    2026: рентакару ушло 7 400 одним переводом — 6 400 аренда и 1 000 депозит;
    из отчёта кошелька строка легла в книгу одной записью, депозит в ней не
    отмечен, а вписать депозит рукой поверх — задвоить сумму).

    Расход становится меньше на часть, часть — отдельной записью «депозит» тем
    же днём, статьёй, оплатой, временем и связью с журналом кошелька; крипта
    «из свободной» делится так же. Денег не прибавляется и не убавляется.
    Убрали депозит — сумма вернётся в расход (handle_entry_del)."""
    try:
        body = await request.json()
        eid = str(body.get("id") or "")
        part = _num(body.get("amount"))
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if part is None or part <= 0:
        return _json({"error": "bad_amount"}, 400)
    old = await db.fin_entry_get(eid)
    if not old:
        return _json({"error": "not_found"}, 404)
    # делится только обычный расход по статье: не зарплата, не сам депозит,
    # не возврат/вывод, без списания из депозита и без комиссий
    if (old.get("book") != "rp" or old.get("kind") or old.get("deposit") or old.get("src") == "deposit"
            or old.get("dep_use") or old.get("fee_of") or old.get("fee_entry") or old.get("hands_extra")
            or old.get("pay") == "hands"):
        return _json({"error": "no_split"}, 400)
    total = calc._n(old.get("amount"))
    if part >= total - 0.005:
        return _json({"error": "too_much", "have": calc._i(total)}, 400)
    day = str(old.get("day") or "")
    if отказ := await _before_start(day):
        return _json(отказ, 409)
    by = _who(body)
    new_id = secrets.token_hex(6)
    doc = {"_id": new_id, "day": day, "book": "rp", "amount": calc._i(part),
           "comment": str(old.get("comment") or "")[:120], "who": old.get("who") or "",
           "line": old.get("line") or "", "kind": "", "by": by,
           "at": old.get("at") or datetime.now(timezone.utc), "photo": False,
           "deposit": True, "split_of": eid}
    for k in ("pay", "src", "wal"):
        if old.get(k):
            doc[k] = old[k]
    fields = {"amount": calc._i(total - part)}
    cf = calc._n(old.get("cr_free"))
    if cf > 0:
        take = min(cf, part)
        doc["cr_free"] = calc._i(take)
        fields["cr_free"] = calc._i(cf - take)
    async with _CR_LOCK:
        await db.fin_entry_add(doc)
        await db.fin_entry_set(eid, fields)
    await _touch(day[:7])
    log.info(f"[fin] {day} из расхода {calc._i(total)} выделен депозит {calc._i(part)} «{doc['comment']}» · {by or '—'}")
    await backdate.notify(day, by, "финансы: из расхода выделен депозит",
                          f"{calc._i(part)} AED из {calc._i(total)} {doc['comment']}".strip())
    return _json({"ok": True, "id": new_id, "book": await build(day[:7])})


@require_owner
async def handle_month_set(request):
    """POST {month, field, value, as} — перенос, хранение, пересчёт сейфа,
    норма в день (в фонд / базе), заметка. Курса доллара здесь нет с 30 ноя
    2026 — он только обменника (_usd)."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month"))
        field = str(body.get("field") or "")
        if field not in MONTH_FIELDS and field != "note":
            return _json({"error": "bad_field"}, 400)
        value = (str(body.get("value") or "").strip()[:200] if field == "note"
                 else _num(body.get("value")))
        if field == "norm" and value is not None and value < 0:
            return _json({"error": "bad_number"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    extra = {"safe_fact_day": _biz_day(), "safe_fact_by": who} if field in FACT_FIELDS else {}
    if value is None or value == "":
        await db.fin_month_set(month, {"by": who, **extra}, unset=[field])
    else:
        await db.fin_month_set(month, {field: value, "by": who, **extra})
    await _touch(month)
    log.info(f"[fin] {month} {field} → {value!r} · {who or '—'}")
    return _json({"ok": True, "month": month, "field": field, "value": value,
                  "book": await build(month)})


# ── Бюджет ──────────────────────────────────────────────────────────────────
@require_owner
async def handle_budget_set(request):
    """POST {month, id?, name, plan, due, note, kind, onward?, as} — статья бюджета:
    новая или правка.

    onward — «Постоянно» у суммы в строке оплаты (владелец, 13 дек 2026: «нажимаю
    карандашик редактирую сумму и меня программа спрашивает единоразовую это или
    постоянно теперь я буду так платить»): новый план встаёт в этом месяце и во
    всех следующих, где бюджет уже заведён, — у статьи с тем же названием в той
    же группе. Месяцы, которых ещё нет, получат его переносом бюджета."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month"))
        name = str(body.get("name") or "").strip()[:40]
        if not name:
            return _json({"error": "name_required"}, 400)
        plan = _num(body.get("plan")) or 0
        if plan < 0:
            return _json({"error": "bad_number"}, 400)
        due = int(_num(body.get("due")) or 0)
        if not 0 <= due <= 31:
            return _json({"error": "bad_due"}, 400)
        lid = str(body.get("id") or "")[:24]
        group = str(body.get("group") or "")
        if group not in GROUPS:
            return _json({"error": "bad_group"}, 400)
        kind = "office" if body.get("office") and group == "rent" else ""
        note = None if body.get("note") is None else str(body.get("note")).strip()[:80]
        cur = str(body.get("cur") or "").upper()
        if cur not in ("", "AED", "USD"):
            return _json({"error": "bad_cur"}, 400)
        period = int(_num(body.get("period")) or 1)
        if not 1 <= period <= MAX_PERIOD:
            return _json({"error": "bad_period"}, 400)
        nxt = str(body.get("next") or "").strip()
        if nxt:
            nxt = _day_arg(nxt)
        span = int(_num(body.get("span")) or 0)
        if not 0 <= span <= MAX_SPAN:
            return _json({"error": "bad_span"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    old = None
    if lid:
        old = await db.fin_budget_line_get(lid)
        if not old or old.get("month") != month:
            return _json({"error": "not_found"}, 404)
        ordv = old.get("ord")
        if "group" not in body:
            group = _line_group(old)
        if "office" not in body:
            kind = "office" if old.get("kind") == "office" else ""
        if "period" not in body:
            period = int(old.get("period") or 1)
        if "next" not in body:
            nxt = str(old.get("next") or "")
        if "span" not in body:
            span = int(old.get("span") or 0)
        if note is None:
            note = str(old.get("note") or "")
        if "cur" not in body:
            cur = "USD" if old.get("cur") == "USD" else "AED"
        if _is_pool(old):
            kind = "pool"
    else:
        lid = secrets.token_hex(4)
        ordv = len(await db.fin_budget_get(month))
    if kind != "office" and name in POOL_NAMES:
        kind = "pool"
    if kind == "pool":
        period, nxt, span = 1, "", 0              # без даты платежа: только бюджет на месяц
    if not nxt:
        span = 0
    doc = {"_id": lid, "month": month, "name": name, "plan": plan, "due": due,
           "note": note or "", "kind": kind, "group": group, "cur": cur or "AED",
           "period": period, "next": nxt, "span": span,
           "ord": ordv if ordv is not None else 0, "by": who}
    await db.fin_budget_set(doc)
    await _touch(month)
    log.info(f"[fin] бюджет {month}: {name} {plan} · {who or '—'}")
    # Рент переименовали — его машины (db.car_set_rent) переезжают на новое
    # название. Только в нынешнем месяце: правка прошлого месяца — это правка
    # истории, машины сегодня от неё не меняют рент.
    was = str((old or {}).get("name") or "")
    if old and group == "car" and _line_group(old) == "car" and was and was != name and month == _biz_day()[:7]:
        try:
            n = await db.cars_rent_rename(was, name)
            if n:
                log.info(f"[fin] рент «{was}» → «{name}»: машин {n}")
            import hub_ops
            await hub_ops.rent_renamed(was, name)     # контакты и договоры рентакара в «Районах»
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fin] машины рента не переименованы: {e}")
    onward = []
    if old and body.get("onward"):
        onward = await _plan_onward(month, name, group, plan, cur or "AED", who)
    return _json({"ok": True, "id": lid, "onward": onward, "book": await build(month)})


async def _plan_onward(month: str, name: str, group: str, plan: float, cur: str, who: str) -> list:
    """План статьи — в месяцы после month, в которых бюджет уже заведён: у статьи
    с тем же названием в той же группе. Меняются только сумма и валюта; период,
    дата платежа и заметка там свои. В каких месяцах поменяли. Не бросает:
    этот месяц уже записан, ответ ручки от следующих не зависит."""
    out = []
    try:
        months = [m for m in await db.fin_budget_months() if isinstance(m, str) and m > month]
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] месяцы бюджета не прочитаны: {e}")
        return out
    for m in months:
        hit = False
        try:
            for x in await db.fin_budget_get(m):
                if (x.get("kind") or "") == "salary" or (x.get("name") or "") != name or _line_group(x) != group:
                    continue
                if calc._n(x.get("plan")) == plan and ("USD" if x.get("cur") == "USD" else "AED") == cur:
                    continue
                await db.fin_budget_set({**{k: v for k, v in x.items() if k != "at"}, "plan": plan, "cur": cur, "by": who})
                hit = True
                log.info(f"[fin] бюджет {m}: {name} {plan} · {who or '—'} · постоянно с {month}")
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fin] бюджет {m}: план «постоянно» не записан: {e}")
        if hit:
            await _touch(m)
            out.append(m)
    return out


@require_owner
async def handle_budget_del(request):
    """DELETE {id, as} — убрать статью; записи с ней остаются «вне плана»."""
    try:
        body = await request.json()
        lid = str(body.get("id") or "")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_budget_line_get(lid)
    if not old:
        return _json({"error": "not_found"}, 404)
    # Рент, за которым стоят машины, не убирается (пакет AMBAR-Бюджет v9, 18 дек 2026):
    # сначала их перенести или открепить. У машины рент — название статьи; машины держатся
    # первой статьи с этим названием, и, пока в месяце есть другая такая, они переходят к ней.
    # Только нынешний месяц: прошлый — история, машины сегодня от него не зависят.
    name = str(old.get("name") or "")
    month = str(old.get("month") or "")
    if name and _line_group(old) == "car" and month == _biz_day()[:7]:
        twin = any(str(ln.get("_id")) != lid and str(ln.get("name") or "") == name and _line_group(ln) == "car"
                   and (ln.get("kind") or "") != "salary" for ln in await db.fin_budget_get(month))
        if not twin and any(str(c.get("rent") or "") == name for c in await db.cars_all()):
            return _json({"error": "rent_has_cars"}, 409)
    await db.fin_budget_del(lid)
    await _touch(str(old.get("month")))
    log.info(f"[fin] бюджет {old.get('month')}: убрана «{old.get('name')}» · {_who(body) or '—'}")
    return _json({"ok": True, "book": await build(str(old.get("month")))})


@require_owner
async def handle_car_rent(request):
    """POST {month, car, rent, as} — машину закрепить за рентом или снять с него
    (rent пустой). Владелец, 9 дек 2026: «в рп- надо учитывать какие тачки в
    каких рент карах мы арендуем, там где оплата рент кар / нужно закреплять
    какие то машины из тех что у нас в компании за этими рент карами».

    Рент — статья «Аренды машин» (группа car) того месяца, который открыт на
    странице, по названию; машина — из общего списка (тот же, что в «Команде» и
    в «Бензине»). Машина за другим рентом переезжает сюда: у машины один рент.
    Деньги это не трогает — ни план, ни факт."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month") or _biz_day()[:7])
        cid = str(body.get("car") or "").strip()[:40]
        rent = str(body.get("rent") or "").strip()[:40]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if rent and rent not in {str(ln.get("name") or "") for ln in await db.fin_budget_get(month)
                             if _line_group(ln) == "car"}:
        return _json({"error": "no_rent"}, 400)
    car = next((c for c in await db.cars_all() if str(c.get("_id") or "") == cid), None) if cid else None
    if not car or not car_label(car):
        return _json({"error": "no_car"}, 404)
    who = _who(body)
    was = str(car.get("rent") or "")
    if was != rent:
        await db.car_set_rent(cid, rent, who)
        log.info(f"[fin] машина {car_label(car)}: рент «{was or '—'}» → «{rent or '—'}» · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


# Машины между рентами из «Бюджета» — пакетом (пакет AMBAR-Бюджет v9, 18 дек 2026):
# весь пакет проверяется до записи и пишется целиком или никак. Повтор запроса с тем
# же request_id второй раз не пишет — журнал db.car_rent_log (id запроса, месяц, кто,
# какие машины откуда куда) отвечает и «было ли уже», и «кто когда переставлял».
_CAR_LOCK = asyncio.Lock()


@require_owner
async def handle_car_assign(request):
    """POST {month, request_id, changes: [{car, from, to}], as} — машины в ренткары
    одним пакетом. car — id машины из общего списка (тот же, что в «Команде», в
    «Бензине» и на «РП−» → «Аренда машин»); from и to — id статьи «Аренды машин»
    этого месяца или пусто («Без ренткара»). from — где машина сейчас по книге,
    которую видел экран: не сходится — 409 conflict, ничего не записано (кто-то
    успел раньше). Только нынешний месяц: прошлые «Бюджет» показывает без машин,
    на чтение. Деньги это не трогает — ни план, ни платежи, ни депозиты."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month"))
        rid = str(body.get("request_id") or "")
        raw = body.get("changes")
        if not (8 <= len(rid) <= 64 and all(ch.isascii() and (ch.isalnum() or ch in "-_") for ch in rid)):
            return _json({"error": "bad_request"}, 400)
        if not isinstance(raw, list) or not 0 < len(raw) <= 500:
            return _json({"error": "bad_request"}, 400)
        changes = []
        for ch in raw:
            if not isinstance(ch, dict):
                return _json({"error": "bad_request"}, 400)
            car = str(ch.get("car") or "").strip()[:60]
            fr = "" if ch.get("from") is None else str(ch.get("from")).strip()[:60]
            to = "" if ch.get("to") is None else str(ch.get("to")).strip()[:60]
            if not car or fr == to:
                return _json({"error": "bad_request"}, 400)
            changes.append((car, fr, to))
        if len({c for c, _, _ in changes}) != len(changes):
            return _json({"error": "bad_request"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if month != _biz_day()[:7]:
        return _json({"error": "not_current"}, 409)
    who = _who(body)
    async with _CAR_LOCK:
        done = await db.car_rent_log_get(rid)
        if done:
            same = str(done.get("month") or "") == month and \
                [(str(x.get("car") or ""), str(x.get("from_line") or ""), str(x.get("to_line") or ""))
                 for x in done.get("changes") or []] == changes
            if not same:
                return _json({"error": "request_reused"}, 409)
            return _json({"ok": True, "repeat": True, "book": await build(month)})
        lines = [ln for ln in await db.fin_budget_get(month) if (ln.get("kind") or "") != "salary"]
        by_name = _rent_line_ids((ln.get("_id"), ln.get("name"), _line_group(ln)) for ln in lines)
        name_of = {lid: name for name, lid in by_name.items()}
        cars = {str(c.get("_id") or ""): c for c in await db.cars_all()}
        plan = []
        for car, fr, to in changes:
            c = cars.get(car)
            if not c or not car_label(c):
                return _json({"error": "no_car"}, 409)
            was = str(c.get("rent") or "")
            if by_name.get(was, "") != fr or (to and to not in name_of):
                return _json({"error": "conflict"}, 409)
            plan.append((car, was, name_of.get(to, ""), fr, to, c))
        wrote = []
        for car, was, rent, fr, to, c in plan:
            if not await db.car_set_rent_if(car, was, rent, who):
                for car2, was2, rent2 in reversed(wrote):        # назад, что успели
                    await db.car_set_rent_if(car2, rent2, was2, who)
                return _json({"error": "conflict"}, 409)
            wrote.append((car, was, rent))
        await db.car_rent_log_add({"_id": rid, "month": month, "by": who,
                                   "changes": [{"car": car, "from_line": fr, "to_line": to, "from": was, "to": rent}
                                               for car, was, rent, fr, to, c in plan]})
        for car, was, rent, fr, to, c in plan:
            log.info(f"[fin] машина {car_label(c)}: рент «{was or '—'}» → «{rent or '—'}» · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


def _rows_from_prev(prev: list) -> list:
    """Статьи прошлого месяца — как статьи нового: те же названия, суммы, сроки
    и расписания. Старые строки «Зарплаты» не берём — фонд считается из людей.

    Расписание — целиком, с днями платежа (span): до 9 дек 2026 они при переносе
    терялись, и у рента, которому платят «с 15 по 20», с октября оставалось
    одно 15-е."""
    return [dict(name=ln.get("name"), plan=ln.get("plan") or 0, due=ln.get("due") or 0,
                 note=ln.get("note") or "", kind="pool" if _is_pool(ln) else "office" if ln.get("kind") == "office" else "",
                 group=_line_group(ln), cur="USD" if ln.get("cur") == "USD" else "AED",
                 period=int(ln.get("period") or 1), next=str(ln.get("next") or ""),
                 span=_span_of(ln)) for ln in prev
            if (ln.get("kind") or "") != "salary"]


def _span_of(ln: dict) -> int:
    """Дни платежа статьи: только у статьи с датой и не больше MAX_SPAN."""
    if _is_pool(ln) or not str(ln.get("next") or ""):
        return 0
    try:
        return max(0, min(MAX_SPAN, int(ln.get("span") or 0)))
    except (TypeError, ValueError):
        return 0


_BUD_LOCK = asyncio.Lock()


async def _budget_carry(month: str) -> int:
    """Бюджет нового месяца сам переезжает из прошлого (владелец, 2 окт 2026:
    «у нас каждый месяц бюджет одинаковый»). Раньше новый месяц начинался
    пустым, и заполнять его надо было кнопкой — нажали «По образцу» вместо «Из
    прошлого месяца», и октябрь остался без единой суммы.

    Только текущий месяц и только один раз (отметка budget_carried): бюджет,
    который потом вычистили руками, заново не появляется. Месяц, в котором
    статьи уже есть, не трогаем. Сколько статей перенесли."""
    if month != _biz_day()[:7]:
        return 0
    async with _BUD_LOCK:
        mdoc = await db.fin_month_get(month)
        if mdoc.get("budget_carried") or await db.fin_budget_get(month):
            return 0
        rows = _rows_from_prev(await db.fin_budget_get(_prev_month(month)))
        if not rows:
            return 0
        # Сначала отметка, потом статьи: упади мы посередине, второй перенос
        # не задвоит то, что уже легло.
        await db.fin_month_set(month, {"budget_carried": True})
        for i, r in enumerate(rows):
            await db.fin_budget_set({"_id": secrets.token_hex(4), "month": month, "ord": i,
                                     "by": "перенос из прошлого месяца", **r})
        await _touch(month)
        log.info(f"[fin] бюджет {month} перенесён из {_prev_month(month)}: {len(rows)} статей, "
                 f"план {sum(calc._n(r['plan']) for r in rows):.0f}")
        return len(rows)


@require_owner
async def handle_budget_fill(request):
    """POST {month, from: prev|template, as} — заполнить пустой бюджет: из
    прошлого месяца (с планами) или по образцу (без сумм)."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month"))
        src = str(body.get("from") or "prev")
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if await db.fin_budget_get(month):
        return _json({"error": "not_empty"}, 409)
    if src == "prev":
        prev = await db.fin_budget_get(_prev_month(month))
        if not prev:
            return _json({"error": "no_prev"}, 404)
        rows = _rows_from_prev(prev)
    else:
        rows = [dict(name=r["name"], plan=0, due=0, note="", kind=r.get("kind") or "", group=r.get("group") or "", cur="AED")
                for r in template_lines()]
    who = _who(body)
    for i, r in enumerate(rows):
        await db.fin_budget_set({"_id": secrets.token_hex(4), "month": month, "ord": i, "by": who, **r})
    await _touch(month)
    log.info(f"[fin] бюджет {month} заполнен ({src}, {len(rows)}) · {who or '—'}")
    return _json({"ok": True, "n": len(rows), "book": await build(month)})


# ── Зарплаты ─────────────────────────────────────────────────────────────────
@require_owner
async def handle_pay_person(request):
    """POST {name, role, note, hidden, as} — человек в зарплатах: новый (не из
    расписания), роль, заметка, скрыть."""
    try:
        body = await request.json()
        name = str(body.get("name") or "").strip()[:40]
        if not name:
            return _json({"error": "name_required"}, 400)
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
        fields = {"by": _who(body)}
        if "role" in body:
            role = str(body.get("role") or "other")
            if role not in pay.PERSON_ROLES:      # ученика заводит своя ручка (trainee_routes)
                return _json({"error": "bad_role"}, 400)
            fields["role"] = role
        if "note" in body:
            fields["note"] = str(body.get("note") or "").strip()[:80]
        if "hidden" in body:
            fields["hidden"] = bool(body.get("hidden"))
        if "district" in body:
            # район водителя, вписанного руками («Бюджет» пакета, 17 дек 2026); пусто — без района
            from config_offices import OFFICE_IDS
            district = str(body.get("district") or "")
            if district and district not in OFFICE_IDS:
                return _json({"error": "bad_district"}, 400)
            fields["district"] = district
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    import config_staff as staff
    if fields.get("hidden") and name in _drivers_here({str(d.get("_id")): d for d in await db.fin_people_get()}):
        # Стоит на районе: из ведомости он пропал бы, а на районе остался. Уезжает — «В архив уехавших».
        from config_offices import OFFICE_CODES
        oid = next((d.get("district") for d in staff.all_drivers() if d.get("name") == name), "")
        return _json({"error": "on_district", "code": OFFICE_CODES.get(oid, "")}, 409)
    known = set(staff.all_driver_names()) | set(staff.operator_names())
    fields["manual"] = name not in known
    if "hidden" not in fields:
        fields["hidden"] = False                  # добавили заново — снова в списке
    await db.fin_person_set(name, fields)
    log.info(f"[fin] зарплаты: {name} {fields.get('role', '')}{' скрыт' if fields['hidden'] else ''} · {_who(body) or '—'}")
    return _json({"ok": True, "book": await build(month)})


# ── Архив уехавших ─────────────────────────────────────────────────────────
# Владелец, 30 ноя 2026: «создай архив уехавших водителей с очень удобным
# интуитивно понятным управлением, чтобы убрать из зп ведомости и премий тех,
# кто уехал, а из архива возвращать тех, кто вернулся»; на первый вариант с
# отдельной отметкой: «не понял, почему всё ещё пишутся водители 0 зп, потому
# что в отъезде… суть была в том, что те, кто в отъезде / уволены, — в архиве».
# Архив — это и есть «в отъезде»: у человека закрыт последний период работы и
# день отъезда не позже сегодняшнего. Отдельно ничего не отмечаем: «В архив» на
# карточке и «Уезжает» в окладе — одна и та же дата, «Вернулся» в архиве и в
# окладе — один и тот же новый приезд; районы, бот и стаж узнают об отъезде тем
# же путём, что и раньше (config_staff.sync_away). В ведомости уехавший
# остаётся только в месяцах, где работал или получал деньги (_idle_row); в
# листе премий уехавших нет. «Убрать из зарплат» (hidden) прячет из ведомости,
# бюджета и листа премий, как и прежде; убранный, который уехал по периодам, —
# в архиве (так на проде убраны уехавшие водители), «Вернулся» снимает hidden;
# убранный без отъезда (старые офисные записи без периодов) — нигде.
def _away_of(work, day: str) -> dict:
    """В отъезде ли человек в этот день: {gone, since, back, nopay} или пусто.
    gone — день отъезда, since — с какого дня работал в тот приезд, back —
    день выхода, если новый приезд уже отмечен наперёд, nopay — уехал «без
    выплаты» (отметка на периоде этого приезда, см. finance_pay)."""
    w = pay.work_now(work, day)
    if not w.get("set") or w.get("on"):
        return {}
    clean = pay.work_clean(work)
    last = next((p for p in reversed(clean) if p["to"] and p["to"] <= day), {})
    return {"gone": str(w.get("left") or ""), "since": last.get("from", ""), "back": str(w.get("back") or ""),
            "nopay": bool(last.get("nopay"))}


def _idle_row(r: dict, today: str = "") -> bool:
    """Строка ведомости без дела: периоды отмечены, дней в месяце нет, денег
    не было — ни начислений, ни удержаний, ни выплат, ни долга. Так же без
    дела строка уехавшего «без выплаты», если все его дни месяца — тот приезд
    (nopay_all) и денег нет: платить ему не будут, в ведомости он не стоит —
    он в архиве. Пока он ещё на работе («уезжает» наперёд), строка остаётся:
    иначе его не было бы ни в ведомости, ни в архиве."""
    if not r.get("work_set") or any(r.get(k) for k in ("accrued", "plus", "minus", "paid", "left", "debt")):
        return False
    if r.get("tr_days"):
        return False                              # в этом месяце он ученик: на месте, строка в «Учениках»
    if not r.get("work_days"):
        return True
    return bool(r.get("nopay_all")) and bool(_away_of(r.get("work"), today or _biz_day()))


async def away_today(name: str) -> dict:
    """Уехал ли человек и день выхода ещё не назначен — его строка архива
    ({gone, since, …}) или пусто. Спрашивает «Кто на каком районе», когда водителя
    заводят на район (owner_routes.handle_drivers_add)."""
    d = next((x for x in await db.fin_people_get() if str(x.get("_id") or "") == name), {})
    a = _away_of(d.get("work"), _biz_day())
    return a if a.get("gone") and not a.get("back") else {}


def _away_rows(people: list, day: str) -> list:
    """Кто в отъезде — строки архива: имя, роль, район, когда уехал, с какого
    дня работал, когда выйдет (если приезд уже отмечен), уехал ли «без выплаты».
    Свежие отъезды сверху."""
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    out = []
    for p in people:
        a = _away_of(p.get("work"), day)
        if not a:
            continue
        role = p.get("role") or "other"
        oid = (p.get("districts") or [""])[0] if role in ("driver", "trainee") else ""
        out.append({"name": p["name"], "title": p.get("title") or p["name"], "role": role,
                    "role_ru": ROLE_RU.get(role, role), "district": oid,
                    "district_code": OFFICE_CODES.get(oid, ""), "district_name": OFFICE_NAMES.get(oid, ""),
                    "gone": a["gone"], "since": a["since"], "back": a["back"], "nopay": a["nopay"]})
    out.sort(key=lambda r: (r["gone"], r["title"]), reverse=True)
    return out


async def _archive_list(day: str = "") -> list:
    try:
        docs = await db.fin_people_get()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] архив не прочитан: {e}")
        docs = []
    return _away_rows(_people(docs, None, True), day or _biz_day())


@require_owner
async def handle_pay_archive_list(request):
    """GET — архив уехавших: кто в отъезде и с какого дня."""
    rows = await _archive_list()
    return _json({"ok": True, "people": rows, "n": len(rows)})


async def _arch_body(request) -> tuple:
    """Имя, месяц и день из тела — одинаково для «в архив» и «вернулся»."""
    body = await request.json()
    name = str(body.get("name") or "").strip()[:40]
    month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
    day = str(body.get("day") or "")[:10] or _biz_day()
    return body, name, month, day


@require_owner
async def handle_pay_archive(request):
    """POST {name, day, month, nopay, as} — уехал в день day: закрыть период работы
    (в этот день он уже не работает), как «Уезжает» в окладе. Ещё на работе, а
    отъезд уже назначен наперёд — уезжает в выбранный день, раньше он назначенного
    или позже (владелец, 8 дек 2026: «в какую дату его в архив уехавших отправили
    в такую он и уехал»; до этого более поздний день молча не записывался). Уже
    в отъезде — день отъезда прежний: ему этим запросом меняют только отметку.

    nopay (владелец, 8 дек 2026: «есть люди, которые уехали, и выплачивать им
    ничего не надо — пусть при нажатии «в архив уехавших» спрашивает, с
    выплатой или без»): true — уехал «без выплаты», отметка ложится на закрытый
    период, и невыплаченный остаток за этот приезд больше не причитается
    (finance_pay.person_month); false — «с выплатой», отметка снимается; ключа
    нет (прежний клиент) — отметка как была."""
    try:
        body, name, month, day = await _arch_body(request)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not name:
        return _json({"error": "name_required"}, 400)
    if not pay._day(day):
        return _json({"error": "bad_day"}, 400)
    docs = await db.fin_people_get()
    by_name = {str(d.get("_id")): d for d in docs}
    work, err = pay.work_clean((by_name.get(name) or {}).get("work")), ""
    if name not in {p["name"] for p in _people(docs)}:
        # убранного кнопкой «в архив» не отправить: он либо уже уехал, либо убран. Но тому, кто уже в
        # архиве (и убранному тоже — он там есть), отметку «с выплатой / без» поменять можно: день прежний.
        listed = name in {p["name"] for p in _people(docs, None, True)}
        if not ("nopay" in body and listed and _away_of(work, _biz_day())):
            return _json({"error": "unknown_person"}, 404)
    if work and work[-1]["to"] and work[-1]["to"] <= min(day, _biz_day()):
        pass                                      # уже уехал — день отъезда прежний
    elif work and work[-1]["to"]:
        # отъезд назначен (наперёд — на любой день, уехавшему — только раньше прежнего): уезжает в выбранный день
        work, err = pay.work_apply(work, "set", i=len(work) - 1, a=work[-1]["from"], b=day)
    else:
        work, err = pay.work_apply(work, "end", day)
    if err:
        return _json({"error": err}, 400)
    if "nopay" in body and work and work[-1]["to"]:
        if body.get("nopay"):
            work[-1]["nopay"] = True
        else:
            work[-1].pop("nopay", None)
    who = _who(body)
    await db.fin_person_set(name, {"work": work, "by": who}, unset=_unhide(by_name, name, work))
    await _away_sync()
    await _trainee_sync(name, who)
    log.info(f"[fin] архив: {name} уехал {work[-1]['to']}"
             f"{' без выплаты' if work[-1].get('nopay') else ''} · {who or '—'}")
    return _json({"ok": True, "book": await build(month), "archive": await _archive_list()})


@require_owner
async def handle_pay_return(request):
    """POST {name, day, month, as} — вернулся из архива: новый период работы с
    этого дня (прошлые приезды остаются), снова в ведомости и в премиях."""
    try:
        body, name, month, day = await _arch_body(request)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not name:
        return _json({"error": "name_required"}, 400)
    if not pay._day(day):
        return _json({"error": "bad_day"}, 400)
    docs = await db.fin_people_get()
    p = next((x for x in _people(docs, None, True) if x["name"] == name), None)
    if not p or not _away_of(p.get("work"), _biz_day()):
        return _json({"error": "not_archived"}, 409)
    # Уехал учеником — учеником и вернулся (trainee.py): новый период с той же отметкой, питание
    # идёт с дня возврата, но не раньше сегодняшнего — прошедшие дни не досчитываются.
    ученик = p.get("role") == "trainee"
    work, err = pay.work_apply(p.get("work"), "start", day, tr=ученик)
    if err:
        return _json({"error": err}, 400)
    who = _who(body)
    fields = {"work": work, "back": day, "by": who}
    if ученик:
        d0 = next((d for d in docs if str(d.get("_id")) == name), {})
        fields["trainee"] = {**(d0.get("trainee") or {}), "since": max(day, _biz_day())}
    # hidden — убран кнопкой «Убрать из зарплат» (на проде так убраны уехавшие водители)
    await db.fin_person_set(name, fields, unset=HIDDEN_MARKS)
    await _away_sync()
    await _trainee_sync(name, who)
    log.info(f"[fin] архив: {name} вернулся {day} · {who or '—'}")
    return _json({"ok": True, "book": await build(month), "archive": await _archive_list()})


def _unhide(by_name: dict, name: str, work: list) -> list | None:
    """Периоды водителя правят, а на нём старая пометка hidden: стоял на районе или
    встаёт на него этой правкой — пометка снимается. Иначе с отъездом она снова
    спрятала бы его из месяцев, где он работал и где ему ещё должны."""
    d = by_name.get(name) or {}
    if not _removed(d):
        return None
    after = {**by_name, name: {**d, "work": work}}
    return HIDDEN_MARKS if name in _drivers_here(by_name) | _drivers_here(after) else None


async def _trainee_sync(name: str, who: str = "") -> None:
    """Периоды человека поправили — записи дня ученика приводятся к ним сразу
    (trainee.sync): у того, кто учеником не был, делать нечего."""
    try:
        import trainee as _tr
        await _tr.sync_safe(name, who)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] записи дня ученика не приведены: {e}")


async def _away_sync():
    """Кто уехал — одним ответом на всю систему (config_staff.AWAY): период
    закрыли или открыли — пересчитать сразу, не ждать круга реестра."""
    try:
        import config_staff as staff
        await staff.sync_away()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] уехавшие не пересчитаны: {e}")


@require_owner
async def handle_pay_work(request):
    """POST {name, action, day, i, from, to, month, as} — когда человек вышел на
    работу и когда уехал (владелец, 21 сен 2026: «кто-то уезжает, кто-то
    приезжает, а зарплата у всех первого числа; приехал 15-го — получает пол
    зарплаты»). action: start — вышел с day; end — уехал, day — последний
    день; set — поправить период i (from/to, пустое «to» — работает); del —
    убрать период i. Оклад в месяц считается по дням на работе."""
    try:
        body = await request.json()
        name = str(body.get("name") or "").strip()[:40]
        action = str(body.get("action") or "")
        if not name:
            return _json({"error": "name_required"}, 400)
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
        day = str(body.get("day") or "")[:10]
        i = int(body.get("i")) if str(body.get("i", "")).lstrip("-").isdigit() else -1
        a, b = str(body.get("from") or "")[:10], str(body.get("to") or "")[:10]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    docs = {str(d.get("_id")): d for d in await db.fin_people_get()}
    work, err = pay.work_apply((docs.get(name) or {}).get("work"), action, day, i, a, b,
                               tr=(docs.get(name) or {}).get("role") == "trainee")
    if err:
        return _json({"error": err}, 400)
    who = _who(body)
    await db.fin_person_set(name, {"work": work, "by": who}, unset=_unhide(docs, name, work))
    await _trainee_sync(name, who)
    log.info(f"[fin] на работе: {name} {action} {day or f'{a}…{b}'} → "
             f"{', '.join((w['from'] or '…') + '–' + (w['to'] or 'сейчас') for w in work) or 'без периодов'}"
             f" · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_order(request):
    """POST {names: [...], month, as} — порядок людей в зарплатах: как
    перетянули, так и лежат (ord по номеру в списке)."""
    try:
        body = await request.json()
        names = [str(n or "").strip()[:40] for n in (body.get("names") or [])]
        names = [n for n in names if n]
        if not names or len(names) > 200:
            return _json({"error": "bad_names"}, 400)
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    for i, n in enumerate(names):
        await db.fin_person_set(n, {"ord": i, "by": who})
    log.info(f"[fin] зарплаты: порядок {', '.join(names)} · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_month_set(request):
    """POST {month, name, field, value, as} — ставка (rate / unit / cur) с этого
    месяца и дальше, дни и заметка — только за месяц."""
    try:
        body = await request.json()
        month = _month_arg(body.get("month"))
        name = str(body.get("name") or "").strip()[:40]
        field = str(body.get("field") or "")
        if not name or field not in PAY_FIELDS:
            return _json({"error": "bad_field"}, 400)
        raw = body.get("value")
        if field in ("rate", "days"):
            value = _num(raw)
            if value is not None and value < 0:
                return _json({"error": "bad_number"}, 400)
        elif field == "bonus":
            # Премия в месяц — с этого месяца и дальше. Пусто — 0, а не «как
            # раньше»: стёрли — значит с этого месяца премии нет.
            value = _num(raw) or 0
            if value < 0:
                return _json({"error": "bad_number"}, 400)
        elif field == "unit":
            value = str(raw or "") or None
            if value is not None and value not in pay.UNITS:
                return _json({"error": "bad_unit"}, 400)
        elif field == "cur":
            value = str(raw or "") or None
            if value is not None and value not in pay.CURS:
                return _json({"error": "bad_cur"}, 400)
        else:
            value = str(raw or "").strip()[:80]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    fields: dict = {"by": who}
    # валюта оклада приходит вместе со ставкой — одной записью, чтобы книга
    # не пересчитывалась дважды и не показывала доллары по дирхамовой ставке
    cur = body.get("cur")
    if field == "rate" and cur in pay.CURS:
        fields["cur"] = cur
    if (value is None or value == "") and field != "bonus":
        await db.fin_pay_month_set(month, name, fields, unset=[field])
    else:
        await db.fin_pay_month_set(month, name, {**fields, field: value})
    log.info(f"[fin] зарплаты {month} {name}: {field} → {value!r}{' ' + cur if fields.get('cur') else ''} · {who or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_item_add(request):
    """POST {name, kind, amount, per_month, from: this|next|YYYY-MM, day, note, reason, as}
    — штраф, аванс, долг, премия или удержание. Аванс и долг — деньги выданы из
    фонда: запись расхода в тот же день. reason — за что по штрафному листу
    («Превышение скорости · 20 – 30 км/ч»), note — комментарий.

    Штраф и удержание задним числом (владелец, 1 дек 2026: «человек получил в
    ноябре, а я забыл добавить; сейчас декабрь — надо, чтобы удерживалось из
    ноябрьской зарплаты, а не декабрьской»): day — день самого штрафа, from —
    его месяц (YYYY-MM), month — месяц книги, которую вернуть на экран. Запись
    ложится в зарплату того месяца, владельцам — след о правке задним числом."""
    try:
        body = await request.json()
        name = str(body.get("name") or "").strip()[:40]
        kind = str(body.get("kind") or "")
        if not name or kind not in pay.KINDS:
            return _json({"error": "bad_kind"}, 400)
        amount = _num(body.get("amount"))
        if amount is None or amount <= 0:
            return _json({"error": "bad_amount"}, 400)
        per_month = _num(body.get("per_month")) or 0
        if per_month < 0:
            return _json({"error": "bad_number"}, 400)
        day = _day_arg(body.get("day") or _biz_day())
        month = _month_arg(body.get("month")) if body.get("month") else day[:7]
        frm = str(body.get("from") or "this")
        mode = str(body.get("mode") or "") if kind == "advance" else ""
        if mode and mode not in pay.ADVANCE_MODES:
            return _json({"error": "bad_mode"}, 400)
        # «Часть зарплаты» — с этого месяца разом; «наперёд» — со следующего
        # разом; «по частям» — как задали (владелец, 19 сен 2026).
        if mode == "part":
            frm, per_month = "this", 0
        elif mode == "ahead":
            frm, per_month = "next", 0
        start = month if frm == "this" else pay.next_month(month) if frm == "next" else _month_arg(frm)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    note = str(body.get("note") or "").strip()[:80]
    reason = str(body.get("reason") or "").strip()[:80]
    iid = secrets.token_hex(5)
    entry_id = ""
    pay_way = str(body.get("pay") or "")
    if pay_way not in PAY_WAYS:
        return _json({"error": "bad_pay"}, 400)
    if kind in pay.CASH_KINDS:
        entry_id = secrets.token_hex(6)
        async with _CR_LOCK:
            двойник, другой = None, []
            if pay_way == "crypto":
                отказ, двойник, другой = await _cr_gate(body, "rp", day, amount)
                if отказ:
                    return _json(отказ, 409)
            elif RP_OUT_STRICT and (отказ := await _cash_check(day, "rp", amount)):
                return _json(отказ, 409)
            doc = {"_id": entry_id, "day": day, "book": "rp", "amount": amount,
                   "comment": note or pay.KINDS[kind], "who": name,
                   "line": "", "kind": kind, "item": iid,
                   **({"pay": pay_way} if pay_way else {}), **({"chk": другой} if другой else {}),
                   "by": who, "at": datetime.now(timezone.utc)}
            await db.fin_entry_add(doc)
            if pay_way == "crypto":
                await _cr_done(doc, двойник)
    item = {"_id": iid, "name": name, "kind": kind, "amount": amount,
            "per_month": per_month, "from": start, "day": day, "note": note,
            **({"mode": mode} if mode else {}),
            **({"reason": reason} if reason else {}),
            "entry": entry_id, "by": who, "at": datetime.now(timezone.utc)}
    await db.fin_pay_item_add(item)
    await _touch(min(month, day[:7]))
    # Водителю — тем же днём, в его бот: что назначили, за что и как удерживается.
    await _pn.tell_safe(name, _pn.added(item, who))
    log.info(f"[fin] зарплаты: {name} {pay.KINDS[kind]}{f' ({reason})' if reason else ''} {amount} с {start}"
             f"{f' по {per_month}/мес' if per_month else ''} · {who or '—'}")
    # Прошедшим днём — след владельцам, как у любой правки задним числом: аванс и
    # долг меняют расход фонда того дня, штраф и удержание — зарплату того месяца.
    if kind in pay.CASH_KINDS or kind in pay.PENALTY_KINDS:
        await backdate.notify(day, who, f"финансы: {pay.KINDS[kind].lower()} {name}", f"{amount} AED")
    return _json({"ok": True, "id": iid, "book": await build(month)})


async def _tenure_list(today: str = "") -> dict:
    """Лист премий за стаж: кто сколько наработал и кому сколько причитается."""
    import tenure
    try:
        docs = await db.fin_people_get()
        items = await db.fin_pay_items_get()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] лист премий не прочитан: {e}")
        docs, items = [], []
    day = today or _biz_day()
    # уехавших в листе премий нет — они в архиве; вернулся — стаж пойдёт с нового приезда
    rows = tenure.list_for([p for p in _people(docs) if not _away_of(p.get("work"), day)], items, day)
    return {"people": rows, "step_aed": tenure.STEP_AED, "step_months": tenure.STEP_MONTHS,
            "due": sum(r["due"] for r in rows),
            "ready": sum(1 for r in rows if r["due"] > 0)}


@require_owner
async def handle_tenure(request):
    """Лист премий — список людей, стаж и что кому причитается."""
    return _json(await _tenure_list())


@require_owner
async def handle_tenure_pay(request):
    """POST {name, as} — выплатить премию за стаж.

    Сумму считаем сами: столько, сколько человек наработал и ещё не получил.
    Нажали дважды (или вдвоём) — второй получит 409: премия уже выплачена, и
    вторая тысяча из воздуха не возьмётся."""
    import tenure
    try:
        body = await request.json()
        name = str(body.get("name") or "").strip()[:60]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not name:
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    day = _biz_day()
    async with _TENURE_LOCK:
        лист = await _tenure_list(day)
        st = next((r for r in лист["people"] if r["name"] == name), None)
        if not st:
            return _json({"error": "unknown_person"}, 404)
        if st["due"] <= 0:
            return _json({"error": "not_yet", "bonus": лист}, 409)
        iid = secrets.token_hex(5)
        item = {"_id": iid, **tenure.pay_item(st, day, who), "at": datetime.now(timezone.utc)}
        await db.fin_pay_item_add(item)
    await _touch(day[:7])
    # Водителю — поздравление в его бот тем же днём (владелец, 23 сен 2026:
    # «обязательно чтобы приходило сообщение — поздравляем, вам начислена
    # премия»). В приложении он увидит её в своей истории начислений.
    await _pn.tell_safe(name, _pn.added(item, who))
    log.info(f"[fin] премия за стаж: {name} {item['amount']} AED "
             f"({st['months']} мес) · {who or '—'}")
    return _json({"ok": True, "id": iid, "bonus": await _tenure_list(day),
                  "book": await build(day[:7])})


@require_owner
async def handle_discipline(request):
    """GET ?days=30|90|365 — карточки дисциплины: что на каждом человеке."""
    import discipline
    try:
        days = max(7, min(365, int(request.query.get("days") or 90)))
    except ValueError:
        days = 90
    return _json({"ok": True, **(await discipline.build(days))})


@require_owner
async def handle_fine_rules(request):
    """GET — правила штрафов; POST {cats, as} — сохранить их целиком (экран
    «Правила» в STAR). Ответ — правила в том виде, в каком легли."""
    import fine_rules
    if request.method == "GET":
        return _json({"ok": True, "rules": await fine_rules.get()})
    try:
        body = await request.json()
        cats = body.get("cats")
        if not isinstance(cats, list):
            return _json({"error": "bad_request"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    return _json({"ok": True, "rules": await fine_rules.save(cats, _who(body))})


@require_owner
async def handle_fine_decide(request):
    """POST {id, decision: assign|skip, amount, month, as} — решение по тому,
    что сформировала программа (fines_auto.py). У штрафа «Назначить» — обычный
    штраф в зарплатах: с этого месяца, разом, день — день нарушения; водителю —
    то же сообщение, что о любом штрафе. У питания «Урезать» (тот же assign) —
    питание за тот день 40 вместо 80 и сообщение водителю. «Не назначать / не
    урезать» — только исход в истории. Решают один раз: второе нажатие или
    второй старший получают 409 и свежую книгу, где этого среди ждущих нет."""
    import fines_auto
    try:
        body = await request.json()
        pid = str(body.get("id") or "").strip()
        decision = str(body.get("decision") or "")
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
        if not pid or decision not in ("assign", "skip"):
            return _json({"error": "bad_request"}, 400)
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    cur = await db.fine_pending_get(pid)
    if not cur or cur.get("status") != "pending":
        return _json({"error": "decided", "book": await build(month)}, 409)
    meal = fines_auto.action_of(cur.get("kind") or "") == "meal"
    amount = None
    if decision == "assign" and not meal:
        amount = _num(body.get("amount"))
        if amount is None or amount <= 0:
            return _json({"error": "bad_amount"}, 400)
    who = _who(body)
    now = datetime.now(timezone.utc)
    if decision == "assign" and meal:
        doc = await db.fine_pending_decide(pid, {"status": "assigned", "decided_by": who, "decided_at": now})
        if not doc:
            return _json({"error": "decided", "book": await build(month)}, 409)
        day = str(doc.get("day") or "")[:10] or _biz_day()
        try:
            # Та же отметка, что у отпуска раньше конца смены: meal_of её и читает.
            await db.save_driver_day(day, doc.get("name") or "", {"meal_rate": fines_auto.MEAL_TO, "meal_cut": pid})
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fin] питание {pid}: не урезано, возвращаю в ждущие: {e}")
            await db.fine_pending_undo(pid, {"decided_by": "", "decided_at": ""})
            return _json({"error": "save_failed"}, 500)
        await _touch(day[:7])
        await _pn.tell_safe(doc.get("name") or "", fines_auto.meal_cut_text(doc, who))
        log.info(f"[fin] решение: {doc.get('name')} — {doc.get('reason')} {day}: питание "
                 f"{fines_auto.MEAL_TO} вместо {fines_auto.MEAL_FROM} · {who or '—'}")
        return _json({"ok": True, "book": await build(month)})
    if decision == "skip":
        doc = await db.fine_pending_decide(pid, {"status": "declined", "decided_by": who, "decided_at": now})
        if not doc:
            return _json({"error": "decided", "book": await build(month)}, 409)
        log.info(f"[fin] решение: {doc.get('name')} — {doc.get('reason')} {doc.get('day')}: "
                 f"{'не урезано' if meal else 'не назначен'} · {who or '—'}")
        return _json({"ok": True, "book": await build(month)})
    iid = secrets.token_hex(5)
    doc = await db.fine_pending_decide(pid, {"status": "assigned", "decided_by": who, "decided_at": now,
                                             "amount": amount, "item": iid})
    if not doc:
        return _json({"error": "decided", "book": await build(month)}, 409)
    day = str(doc.get("day") or "")[:10] or _biz_day()
    start = max(_biz_day()[:7], day[:7])              # снимается с зарплаты этого месяца
    # За что — одной официальной фразой: её увидят и старший, и водитель, и бот.
    item = {"_id": iid, "name": doc.get("name") or "", "kind": "fine", "amount": amount,
            "per_month": 0, "from": start, "day": day, "note": "",
            "reason": fines_auto.full_text(doc), "entry": "", "by": who, "at": now,
            "auto": doc.get("kind") or "", "pending": pid}
    try:
        await db.fin_pay_item_add(item)
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] штраф на решение {pid}: не записан, возвращаю в ждущие: {e}")
        await db.fine_pending_undo(pid, {"decided_by": "", "decided_at": "", "item": ""})
        return _json({"error": "save_failed"}, 500)
    await _touch(min(start, day[:7]))
    # Водителю — тем же днём, в его бот: как о любом штрафе.
    await _pn.tell_safe(item["name"], _pn.added(item, who))
    log.info(f"[fin] штраф на решение: {item['name']} — {item['reason']} {day} назначен {amount} "
             f"с {start} · {who or '—'}")
    return _json({"ok": True, "id": iid, "book": await build(month)})


async def _pen_guard(old: dict, body: dict, month: str):
    """Ту ли запись меняют. Страница пересмотра присылает её версию (rev): второй старший успел раньше или
    нажали дважды — 409 stale. Открыта из расчёта (calc) — а его тем временем закрыли выплатой, — 409
    closed. В ответе свежая книга: страница показывает, как есть. Без rev — как прежде, без проверки."""
    if body.get("rev") and str(body["rev"]) != pay.rev(old):
        return _json({"error": "stale", "book": await build(month)}, 409)
    if body.get("calc") and not await pay_open(month, str(old.get("name") or ""), str(old.get("_id"))):
        return _json({"error": "closed", "book": await build(month)}, 409)
    return None


async def _pen_set(old: dict, fields: dict, body: dict) -> bool:
    """Записать пересмотр. С версией — только поверх той записи, которую прочитали: двое нажали разом —
    вторая запись не проходит, а не затирает первую."""
    if body.get("rev"):
        return await db.fin_pay_item_swap(old, fields, pay.REV)
    await db.fin_pay_item_set(str(old["_id"]), fields)
    return True


@require_owner
async def handle_pay_item_del(request):
    """DELETE {id, month, as, rev?, calc?} — убрать удержание; выданные деньги уходят из
    расходов вместе с ним. rev и calc — _pen_guard."""
    try:
        body = await request.json()
        iid = str(body.get("id") or "")
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_pay_item_get(iid)
    if not old:
        return _json({"error": "not_found"}, 404)
    if old.get("kind") in pay.PENALTY_KINDS:
        # штраф и удержание не стираются: отменённый остаётся в истории
        if отказ := await _pen_guard(old, body, month):
            return отказ
        if not old.get("cancelled_at"):
            if not await _pen_set(old, {"cancelled_at": datetime.now(timezone.utc), "cancelled_by": _who(body)}, body):
                return _json({"error": "stale", "book": await build(month)}, 409)
            await _pn.tell_safe(old.get("name"), _pn.cancelled(old, _who(body)))
    else:
        await db.fin_pay_item_del(iid)
        if old.get("entry"):
            async with _CR_LOCK:
                расход = await db.fin_entry_get(str(old["entry"]))
                await db.fin_entry_del(str(old["entry"]))
                await _cr_gone(расход)
        await _pn.tell_safe(old.get("name"), _pn.removed(old, _who(body)))
    await _touch(min(month, str(old.get("from") or old.get("day") or month)[:7]))
    log.info(f"[fin] зарплаты: {old.get('name')} {old.get('kind')} {old.get('amount')} "
             f"{'отменено' if old.get('kind') in pay.PENALTY_KINDS else 'убрано'} · {_who(body) or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_item_edit(request):
    """POST {id, amount, per_month, note, month, as, rev?, calc?} — пересмотреть штраф или
    удержание: сумма, график, комментарий. Аванс и долг так не правятся — за ними
    запись расхода фонда. Первая сумма запоминается в was — в истории «было».
    rev и calc — _pen_guard."""
    try:
        body = await request.json()
        iid = str(body.get("id") or "")
        amount = _num(body.get("amount"))
        if amount is None or amount <= 0:
            return _json({"error": "bad_amount"}, 400)
        per_month = _num(body.get("per_month")) or 0
        if per_month < 0:
            return _json({"error": "bad_number"}, 400)
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_pay_item_get(iid)
    if not old:
        return _json({"error": "not_found"}, 404)
    if old.get("kind") not in pay.PENALTY_KINDS:
        return _json({"error": "not_penalty"}, 400)
    if отказ := await _pen_guard(old, body, month):
        return отказ
    if old.get("cancelled_at"):
        return _json({"error": "cancelled"}, 409)
    note = body.get("note")
    fields = {"amount": amount, "per_month": per_month if per_month < amount else 0,
              "note": str(old.get("note") or "" if note is None else note).strip()[:80],
              "revised_at": datetime.now(timezone.utc), "revised_by": _who(body)}
    if _num(old.get("amount")) != amount and old.get("was") is None:
        fields["was"] = old.get("amount")
    if not await _pen_set(old, fields, body):
        return _json({"error": "stale", "book": await build(month)}, 409)
    await _touch(min(month, str(old.get("from") or old.get("day") or month)[:7]))
    await _pn.tell_safe(old.get("name"), _pn.edited(old, {**old, **fields}, _who(body)))
    parts = f" по {fields['per_month']}/мес" if fields["per_month"] else ""
    log.info(f"[fin] зарплаты: {old.get('name')} {pay.KINDS.get(old.get('kind'), '')} пересмотрен "
             f"{old.get('amount')} → {amount}{parts} · {_who(body) or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_item_restore(request):
    """POST {id, month, as, rev?} — вернуть отменённый штраф или удержание: снова
    снимается с зарплаты, пометка об отмене уходит. rev — _pen_guard."""
    try:
        body = await request.json()
        iid = str(body.get("id") or "")
        month = _month_arg(body.get("month")) if body.get("month") else _biz_day()[:7]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    old = await db.fin_pay_item_get(iid)
    if not old:
        return _json({"error": "not_found"}, 404)
    if old.get("kind") not in pay.PENALTY_KINDS:
        return _json({"error": "not_penalty"}, 400)
    if отказ := await _pen_guard(old, body, month):
        return отказ
    if old.get("cancelled_at"):
        if not await _pen_set(old, {"cancelled_at": None, "cancelled_by": "",
                                    "restored_at": datetime.now(timezone.utc), "restored_by": _who(body)}, body):
            return _json({"error": "stale", "book": await build(month)}, 409)
        await _touch(min(month, str(old.get("from") or old.get("day") or month)[:7]))
        await _pn.tell_safe(old.get("name"), _pn.restored(old, _who(body)))
        log.info(f"[fin] зарплаты: {old.get('name')} {pay.KINDS.get(old.get('kind'), '')} {old.get('amount')} возвращён · {_who(body) or '—'}")
    return _json({"ok": True, "book": await build(month)})


@require_owner
async def handle_pay_out(request):
    """POST {name, amount, day, month, note, as} — выплата зарплаты из фонда:
    деньги выходят днём day, зарплата — за месяц month (по умолчанию месяц дня)."""
    try:
        body = await request.json()
        name = str(body.get("name") or "").strip()[:40]
        amount = _num(body.get("amount"))
        if not name or amount is None or amount <= 0:
            return _json({"error": "bad_amount"}, 400)
        day = _day_arg(body.get("day") or _biz_day())
        month = _month_arg(body.get("month")) if body.get("month") else day[:7]
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    who = _who(body)
    pay_way = str(body.get("pay") or "")
    if pay_way not in PAY_WAYS:
        return _json({"error": "bad_pay"}, 400)
    # Откуда деньги (владелец, 3 окт 2026): из стопки РП — как было; «с рук» —
    # водитель оставил себе из наличных смены hands_day. Тогда сейф не
    # трогается: из выручки той смены сумма вычитается записью расхода
    # водителя, а зарплата записывается расходом фонда с pay=hands.
    src = str(body.get("src") or "")
    if src not in ("", "rp", "hands"):
        return _json({"error": "bad_src"}, 400)
    hands = None
    if src == "hands":
        try:
            hands_day = _day_arg(body.get("hands_day") or day)
        except Exception:                         # noqa: BLE001
            return _json({"error": "bad_request"}, 400)
        hands, отказ = await _hands_check(name, hands_day, amount, str(body.get("req") or ""))
        if отказ:
            return _json(отказ, 409 if отказ.get("error") in ("collected", "no_cash", "req_taken") else 400)
        pay_way = ""
    doc = {"_id": secrets.token_hex(6), "day": day, "book": "rp", "amount": amount,
           "comment": str(body.get("note") or "").strip()[:120] or "Зарплата",
           "who": name, "line": "", "kind": "salary", "pay_month": month,
           **({"pay": pay_way} if pay_way else {}),
           **({"pay": "hands", "src": "hands", "hands_day": hands["day"]} if hands else {}),
           "by": who, "at": datetime.now(timezone.utc)}
    async with _CR_LOCK:
        двойник, другой = None, []
        if pay_way == "crypto":
            отказ, двойник, другой = await _cr_gate(body, "rp", day, amount)
            if отказ:
                return _json(отказ, 409)
        elif not hands and RP_OUT_STRICT and (отказ := await _cash_check(day, "rp", amount)):
            return _json(отказ, 409)
        if другой:
            doc["chk"] = другой
        if hands:
            doc["hands_extra"] = await _hands_extra_put(hands, doc, who)
        # Из чего сложилась эта выплата — в неё же, одной записью (pay_sheet)
        doc.update(await _pay_snap(month, doc))
        await db.fin_entry_add(doc)
        if pay_way == "crypto":
            await _cr_done(doc, двойник)
    await _touch(min(month, day[:7], (hands or {}).get("day", day)[:7]))
    await _pn.tell_safe(name, _pn.payout(amount, day, month, doc["comment"], who,
                                        hands_day=(hands or {}).get("day", "")))
    log.info(f"[fin] зарплата {name} {amount} за {month} ({day})"
             + (f" · из наличных на руках за {hands['day']}" if hands else "")
             + (" · криптой" if pay_way == "crypto" else "") + f" · {who or '—'}")
    await backdate.notify(day, who, f"финансы: зарплата {name}",
                          f"{amount} AED" + (f" · из выручки на руках за {hands['day']}" if hands else ""))
    return _json({"ok": True, "id": doc["_id"], "hands": hands and {"day": hands["day"], "extra": doc.get("hands_extra")},
                  "book": await build(month)})


async def _hands_info(name: str, day: str) -> dict:
    """Сколько наличных у водителя на руках за смену day — той же
    арифметикой, что сбор выручки (cash_math): наличные заказов − чай −
    согласованные расходы наличными − уже оставленная зарплата. Плюс: сдана ли
    выручка его района за этот день и что он прислал на согласование."""
    import bizday, cash_math
    import config_staff as _staff
    import expense_routes as _exp
    drv = next((d for d in _staff.all_drivers() if d.get("name") == name), None)
    oid = (drv or {}).get("district") or ""
    try:
        orders = list((await db.orders_from(bizday.since_utc(day))).values())
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] заказы за {day}: {e}")
        orders = []
    mine = [o for o in orders if o.get("status") == "delivered" and bizday.order_day(o) == day
            and (o.get("driver") or "").strip() == name]
    cash_orders = [o for o in mine if cash_math.pays_cash(o)]
    cash = int(round(sum(cash_math.order_money(o)["aed"] for o in cash_orders)))
    tips = sum(cash_math.order_tea(o) for o in mine)
    row = await db.get_driver_day(day, name) or {}
    spend = _staff.meal_of(row) if row.get("working") is not None else 0
    kept, requests = 0, []
    for e in row.get("extras") or []:
        st = str(e.get("status") or "approved")
        if st == "approved" and not _exp.is_card(e) and not _exp.is_bottle(e):
            if e.get("salary_of"):
                kept += _exp._signed(e)
            else:
                spend += _exp._signed(e)
        elif st == "pending":
            requests.append({"id": e.get("id") or "", "kind": e.get("kind") or "other",
                             "kind_t": _exp._kind(e).get("t", ""), "amount": _exp._amount(e.get("amount")),
                             "comment": e.get("comment") or "", "at": str(e.get("at") or "")})
    marks = await db.checklist_get(day) or {}
    collected = bool(((marks.get(f"cash:{oid}") or {}).get("done")) or ((marks.get("cash") or {}).get("done")))
    have = cash - tips - spend - kept
    return {"name": name, "day": day, "district": oid, "driver": bool(drv), "cash": cash, "tips": tips,
            "spend": spend, "kept": kept, "have": have, "collected": collected, "requests": requests}


async def _hands_check(name: str, day: str, amount: float, req: str):
    """Можно ли выдать зарплату из наличных на руках за эту смену."""
    if day > _biz_day():
        return None, {"error": "future"}
    if day < _add_days(_biz_day(), -31):
        return None, {"error": "too_old"}
    info = await _hands_info(name, day)
    if not info["driver"]:
        return None, {"error": "not_driver"}
    if info["collected"]:
        return None, {"error": "collected", **{k: info[k] for k in ("have", "day")}}
    if amount > info["have"] + 0.005:
        return None, {"error": "no_cash", **{k: info[k] for k in ("have", "cash", "tips", "spend", "kept", "day")}}
    if req and not any(r["id"] == req for r in info["requests"]):
        return None, {"error": "req_taken"}
    info["req"] = req
    return info, None


async def _hands_extra_put(hands: dict, doc: dict, who: str) -> str:
    """Вычет из наличных смены — записью расхода водителя (согласованной):
    так его видят и сбор выручки, и итоги смены водителя, и книга. Запрос,
    который водитель прислал сам, — подхватываем: он и становится этим
    вычетом, а не одобряется как обычный расход. Прежние поля запоминаем в
    prev — убрали выплату, запрос вернётся на согласование как был."""
    import config_staff as _staff
    text = f"Зарплата за {pay_month_t(doc['pay_month'])}"
    now = datetime.now(timezone.utc)
    if hands.get("req"):
        row = await db.get_driver_day(hands["day"], hands["name"]) or {}
        e = next((x for x in row.get("extras") or [] if x.get("id") == hands["req"]), None) or {}
        prev = {k: e.get(k) for k in ("kind", "status", "amount", "comment", "pay")}
        await db.set_driver_expense_fields(hands["day"], hands["name"], hands["req"], {
            "kind": "other", "status": "approved", "amount": int(round(float(doc["amount"]))), "comment": text,
            "pay": "cash", "salary_of": doc["_id"], "prev": prev, "decided_by": who,
            "decided_at": now.isoformat(), "decided_note": "", "photo_ok": "ok", "car_ok": "ok"})
        return hands["req"]
    iid = secrets.token_hex(5)
    drv = next((d for d in _staff.all_drivers() if d.get("name") == hands["name"]), None) or {}
    await db.add_driver_expense(hands["day"], hands["name"], {
        "id": iid, "amount": int(round(float(doc["amount"]))), "kind": "other", "comment": text, "pay": "cash",
        "status": "approved", "salary_of": doc["_id"], "by": who, "at": now.isoformat(),
        "district": drv.get("district") or "", "decided_by": who, "decided_at": now.isoformat()})
    return iid


async def _hands_extra_drop(old: dict) -> None:
    """Выплату убрали — вычет из наличных смены уходит: свой — стирается,
    подхваченный запрос водителя — возвращается на согласование как был."""
    day, name, xid = str(old.get("hands_day") or ""), str(old.get("who") or ""), str(old.get("hands_extra") or "")
    if not (day and name and xid):
        return
    row = await db.get_driver_day(day, name) or {}
    e = next((x for x in row.get("extras") or [] if x.get("id") == xid), None)
    if not e:
        return
    prev = e.get("prev")
    if isinstance(prev, dict):
        await db.set_driver_expense_fields(day, name, xid, {**{k: v for k, v in prev.items()}, "salary_of": "",
                                                            "prev": "", "status": prev.get("status") or "pending"})
    else:
        await db.del_driver_expense(day, name, xid)
    try:
        await _touch(day[:7])
    except Exception:                             # noqa: BLE001
        pass


def pay_month_t(month: str) -> str:
    import pay_notify as _p
    try:
        return _p.month_t(month)
    except Exception:                             # noqa: BLE001
        return month


@require_owner
async def handle_pay_hands(request):
    """GET /api/owner/finance/book/pay/hands?name=&day= — наличные на руках у
    водителя за смену: можно ли выдать из них зарплату и что он прислал."""
    name = str(request.query.get("name") or "").strip()[:40]
    try:
        day = _day_arg(request.query.get("day") or _biz_day())
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not name:
        return _json({"error": "bad_request"}, 400)
    info = await _hands_info(name, day)
    info["today"] = _biz_day()
    return _json(info)


def _hist_key(x: dict) -> str:
    """Порядок строк истории: день записи, затем время (datetime или строка ISO)."""
    at = x.get("at")
    if isinstance(at, datetime):
        at = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()
    return f"{str(x.get('day') or '')[:10]}|{at or ''}"


async def pay_history(name: str, month: str) -> dict:
    """Вся история денег человека для его карточки в «Зарплатах» (владелец,
    6 дек 2026, снимок карточки «Аванс / Удержания и премии / Выплаты / Итог»:
    «это все очень сложно … чтобы нажимая на человека там было именно
    отображение общей информации / из чего сложилась его текущая зарплата /
    должна быть общая история его премий штрафов всех удержаний и тд»).

    Строки за все месяцы, свежие сверху: премии (и за стаж), штрафы, удержания
    (и по списаниям), авансы, долги — отменённые остаются с пометкой; выплаты
    зарплаты — записи фонда kind=salary. Аванс и долг стоят своей строкой
    удержания, их расход фонда второй раз не показываем. month — месяц на
    экране: по нему график («снимается N, останется M», «с января»)."""
    raw = [i for i in await db.fin_pay_items_get() if str(i.get("name") or "") == name]
    raw += await writeoff_holds(name)
    paid = await db.fin_entries_where({"kind": "salary", "who": name})
    rows = []
    for it in raw:
        k = str(it.get("kind") or "")
        s = pay.schedule(it, month)
        gone = bool(it.get("cancelled_at"))
        row = dict(
            type="item", id=str(it.get("_id")), kind=k,
            t=(pay.ADVANCE_MODES.get(it.get("mode") or "") if k == "advance" else "") or pay.KINDS.get(k, ""),
            mode=it.get("mode") or "", amount=pay._i(pay._n(it.get("amount"))),
            per_month=pay._i(pay._n(it.get("per_month"))), start=str(it.get("from") or "")[:7],
            day=str(it.get("day") or "")[:10] or str(it.get("at") or "")[:10], at=it.get("at"),
            reason=it.get("reason") or "", note=it.get("note") or "", src=it.get("src") or "",
            tenure=bool(it.get("tenure")), auto=it.get("auto") or "",
            cancelled=gone, cancelled_day=str(it.get("cancelled_at") or "")[:10],
            due=0 if gone else s["due"], left=0 if gone else s["after"], done=False if gone else s["done"])
        if k in pay.PENALTY_KINDS:
            # Штраф и удержание открываются из этой ленты страницей «Пересмотреть» (владелец, 21 дек
            # 2026: снимать их «в любом из этих мест») — ей нужно то же, что в «Истории штрафов»:
            # чья запись, кто записал, кто снял, какой была сумма, с какого списания удержание.
            v = pay.penalty_view(it, month)
            row.update(name=v["name"], by=v["by"], cancelled_by=v["cancelled_by"], was=v["was"], wid=v["wid"],
                       rev=v["rev"])
        rows.append(row)
    for e in paid:
        v = _entry_view(e, {})
        day = str(v.get("day") or "")[:10]
        rows.append(dict(type="pay", id=str(v.get("id")), kind="salary", t="Зарплата",
                         amount=pay._i(pay._n(v.get("amount"))), day=day, at=e.get("at"),
                         pay_month=v.get("pay_month") or day[:7], comment=v.get("comment") or "",
                         pay=v.get("pay") or "", hands_day=v.get("hands_day") or "", src=v.get("src") or ""))
    rows.sort(key=_hist_key, reverse=True)
    for r in rows:
        r["at"] = str(r.get("at") or "")
    return {"name": name, "month": month, "rows": rows}


@require_owner
async def handle_pay_history(request):
    """GET /api/owner/finance/book/pay/history?name=&month= — история денег
    человека для его карточки в «Зарплатах» (pay_history)."""
    name = str(request.query.get("name") or "").strip()[:60]
    try:
        month = _month_arg(request.query.get("month") or _biz_day()[:7])
    except Exception:                             # noqa: BLE001
        return _json({"error": "bad_request"}, 400)
    if not name:
        return _json({"error": "bad_request"}, 400)
    try:
        return _json(await pay_history(name, month))
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] история денег {name} не прочитана: {e}")
        return _json({"error": "unavailable"}, 503)


async def rent_history() -> list:
    """Оплаты аренды офиса и билдингов за все месяцы, свежие сверху — для
    страницы «История» на «Бюджет» → «Аренда офисов» (владелец, 17 дек 2026:
    «наверху аренды офисов сделай историю, чтобы я видел, когда за какие
    билдинги платили»). Оплата — расход из РП по статье здания, как и в факте
    «Бюджета»: взнос депозита оплатой не считается (деньги лежат у
    контрагента), оплата из депозита — считается целиком. У статей бюджета в
    каждом месяце свои id: здание узнаём по статье своего месяца, имя и код —
    те же, что на «Бюджете» (_rent_label). Запись удалённой статьи — без
    здания, в историю не идёт."""
    blds: dict = {}
    for m in await db.fin_budget_months():
        for ln in await db.fin_budget_get(m):
            if _line_group(ln) == "rent":
                blds[str(ln.get("_id"))] = _rent_label(ln)
    if not blds:
        return []
    rows = []
    for e in await db.fin_entries_where({"line": {"$in": list(blds)}}):
        if e.get("book", "rp") != "rp" or e.get("deposit") or e.get("kind") in pay.PAY_KINDS:
            continue
        office, short, code = blds[str(e.get("line"))]
        rows.append(dict(id=str(e.get("_id")), day=str(e.get("day") or ""), amount=calc._i(calc._n(e.get("amount"))),
                         pay=e.get("pay") or "", hands_day=e.get("hands_day") or "", wal=bool(e.get("wal")),
                         dep_use=calc._i(calc._n(e.get("dep_use"))), office=office, short=short, code=code,
                         _at=str(e.get("at") or "")))
    rows.sort(key=lambda r: (r["day"], r["_at"]), reverse=True)
    return [{k: v for k, v in r.items() if k != "_at"} for r in rows]


@require_owner
async def handle_rent_history(request):
    """GET /api/owner/finance/book/rent/history — оплаты аренды офиса и
    билдингов за все месяцы (rent_history)."""
    try:
        return _json({"rows": await rent_history()})
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fin] история аренды не прочитана: {e}")
        return _json({"error": "unavailable"}, 503)


FIELD_T = {
    "handed_fact": "сдали по факту", "ordered_fact": "заказали по счёту",
    "aside": "отложили Барракуде", "collected": "отложили в РП", "pay": "оплата Барракуде",
    "extra_rp": "приход в фонд", "pay_b": "оплата Барракуде из отложенного",
    "pay_b_extra": "оплата Барракуде сверх отложенного", "note": "заметка дня",
}
BOOK_T = {"rp": "расход из фонда", "np": "выплата из прибыли", "in": "приход в фонд", "mv": "перевод между счетами"}


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


def setup(app):
    r = app.router
    routes = (
        ("/api/owner/finance/book", handle_book, "GET"),
        ("/api/owner/finance/analysis", handle_analysis, "GET"),
        ("/api/owner/finance/book/day", handle_day_set, "POST"),
        ("/api/owner/finance/book/day/ok", handle_day_ok, "POST"),
        ("/api/owner/finance/book/day/undo", handle_day_undo, "POST"),
        ("/api/owner/finance/book/day/pay", handle_pay_b, "POST"),
        ("/api/owner/finance/barra", handle_barra_load, "POST"),
        ("/api/owner/finance/barra/say", handle_barra_say, "POST"),
        ("/api/owner/finance/book/photo/{id}", handle_entry_photo, "GET"),
        ("/api/owner/finance/book/entry", handle_entry_add, "POST"),
        ("/api/owner/finance/book/entry", handle_entry_del, "DELETE"),
        ("/api/owner/finance/book/entry/split", handle_entry_split, "POST"),
        ("/api/owner/finance/book/entry/photo", handle_entry_photo_set, "POST"),
        ("/api/owner/finance/book/entry/photo", handle_entry_photo_del, "DELETE"),
        ("/api/owner/finance/book/entry/no-receipt", handle_entry_no_receipt, "POST"),
        ("/api/owner/finance/book/entry/pay", handle_entry_pay, "POST"),
        ("/api/owner/finance/book/month", handle_month_set, "POST"),
        ("/api/owner/finance/book/start", handle_start_set, "POST"),
        ("/api/owner/finance/book/budget", handle_budget_set, "POST"),
        ("/api/owner/finance/book/budget", handle_budget_del, "DELETE"),
        ("/api/owner/finance/book/budget/fill", handle_budget_fill, "POST"),
        ("/api/owner/finance/book/car/rent", handle_car_rent, "POST"),
        ("/api/owner/finance/book/car/assign", handle_car_assign, "POST"),
        ("/api/owner/finance/book/pay/person", handle_pay_person, "POST"),
        ("/api/owner/finance/book/pay/month", handle_pay_month_set, "POST"),
        ("/api/owner/finance/book/pay/order", handle_pay_order, "POST"),
        ("/api/owner/finance/book/pay/work", handle_pay_work, "POST"),
        ("/api/owner/finance/book/pay/archive", handle_pay_archive_list, "GET"),
        ("/api/owner/finance/book/pay/archive", handle_pay_archive, "POST"),
        ("/api/owner/finance/book/pay/archive/return", handle_pay_return, "POST"),
        ("/api/owner/finance/book/pay/item", handle_pay_item_add, "POST"),
        ("/api/owner/finance/book/pay/item", handle_pay_item_del, "DELETE"),
        ("/api/owner/finance/book/pay/item/edit", handle_pay_item_edit, "POST"),
        ("/api/owner/finance/book/pay/item/restore", handle_pay_item_restore, "POST"),
        ("/api/owner/finance/fines/decide", handle_fine_decide, "POST"),
        ("/api/owner/finance/discipline", handle_discipline, "GET"),
        ("/api/owner/finance/fines/rules", handle_fine_rules, "GET"),
        ("/api/owner/finance/fines/rules", handle_fine_rules, "POST"),
        ("/api/owner/finance/bonus",        handle_tenure,     "GET"),
        ("/api/owner/finance/bonus/pay",    handle_tenure_pay, "POST"),
        ("/api/owner/finance/book/pay/out", handle_pay_out, "POST"),
        ("/api/owner/finance/book/pay/hands", handle_pay_hands, "GET"),
        ("/api/owner/finance/book/pay/history", handle_pay_history, "GET"),
        ("/api/owner/finance/book/rent/history", handle_rent_history, "GET"),
    )
    seen = set()
    for path, handler, method in routes:
        if path not in seen:
            r.add_route("OPTIONS", path, _opt)
            seen.add(path)
        r.add_route(method, path, handler)
    log.info("[fin] routes mounted")
