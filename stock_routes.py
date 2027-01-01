import math
"""
AMBAR — склад: пересчёт, перемещения, заявка и норма.

Что это заменяет
----------------
Бумажную таблицу «отчёт-заявка». В ней продажи считаются вычитанием
(«было + привезли ± перемещение − осталось»), поэтому бой, пересорт и
воровство молча растворяются в выручке: недостача неотличима от продажи.

Приложение знает продажи ИЗ ЗАКАЗОВ — по факту. Поэтому остаток можно
предсказать заранее:

    ожидается = прошлый пересчёт + приход ± перемещения − продано по заказам

Менеджер вводит фактический остаток, и разница — это недостача, отдельно от
продаж. Важно: недостача бывает и там, где ничего не продавали — бой, пересорт,
унесённая водителем бутылка. Поэтому позиции без продаж не «застывают»: каждая
возвращается на проверку, если её не считали дольше STALE_DAYS.

Дальше из тех же чисел собирается заявка:

    заявка = норма − остаток на руках

А саму норму больше не нужно выдумывать: она выводится из средних продаж за
последние дни, и приложение показывает, где норма завышена и сколько денег
из-за этого заморожено на полке.

Весь модуль под require_owner: доступ только владельцу и менеджерам.
"""
import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone
from functools import wraps

from aiohttp import web

import db
import photos
import backdate
import stock_forecast
from owner_auth import require_owner, CORS_HEADERS
from config_offices import OFFICE_IDS, OFFICE_NAMES, OFFICE_CODES
from config_stock_order import order_key      # порядок обхода полок, как в таблице

log = logging.getLogger("stock")

DUBAI_TZ = timezone(timedelta(hours=4))
from bizday import SHIFT_START_HOUR, next_day   # граница суток одна на всю систему (bizday)
STALE_DAYS = 7              # через сколько дней позицию пора проверить заново
HISTORY_DEPTH = 45          # сколько пересчётов смотреть назад в поисках проверки


# ── сутки ────────────────────────────────────────────────────────────────────
def _biz_day(ref: datetime = None) -> str:
    """Дата рабочих суток. Смена идёт с полудня, поэтому ночной пересчёт
    относится к уходящему дню и не расходится с выручкой."""
    ref = ref or datetime.now(DUBAI_TZ)
    anchor = ref.replace(hour=SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return (ref if ref >= anchor else ref - timedelta(days=1)).strftime("%Y-%m-%d")


def _cal_day(ref: datetime = None) -> str:
    """Календарный день по Дубаю — не учётные сутки: заявку собирают под утро
    и закупают по ней в этот же календарный день (buy_day)."""
    return (ref or datetime.now(DUBAI_TZ)).astimezone(DUBAI_TZ).strftime("%Y-%m-%d")


def _days_between(day_a: str, day_b: str):
    """Сколько дней прошло между двумя рабочими сутками. None — если не считали."""
    if not day_a:
        return None
    try:
        a = datetime.strptime(day_a, "%Y-%m-%d")
        b = datetime.strptime(day_b, "%Y-%m-%d")
    except ValueError:
        return None
    return max(0, (b - a).days)


def _moves_by_pid(moves: list, district: str) -> dict:
    """{product_id: сколько прибавилось району за день перемещениями}.

    Складываем сырые количества и округляем один раз в конце: перемещение
    сканом идёт по бутылке, а у пива в единице учёта их двадцать четыре, и
    построчное округление стёрло бы каждую в ноль."""
    raw = {}
    for m in moves:
        pid = m.get("product_id")
        try:
            q = float(m.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        if not pid or not q:
            continue
        if m.get("from") == district: raw[pid] = raw.get(pid, 0) - q
        if m.get("to")   == district: raw[pid] = raw.get(pid, 0) + q
    return {pid: _round_step(v) for pid, v in raw.items() if _round_step(v)}


async def _last_checked(district: str, day: str) -> dict:
    """{product_id: дата последней РУЧНОЙ проверки}.

    Строка, перенесённая расчётом (counted=False), проверкой не считается:
    её никто не видел, и бой или недостача по ней остались бы незамеченными.
    У старых пересчётов поля нет — там сохраняли только то, что смотрели."""
    out = {}
    for c in await db.get_stock_counts_recent(district, before_day=day, limit=HISTORY_DEPTH):
        d = _day_of(c.get("day"))
        for l in c.get("lines", []):
            pid = l.get("id")
            if pid and l.get("counted", True) and pid not in out:
                out[pid] = d
    return out


def _dt_of(iso: str):
    """Момент из строки, как её пишет пересчёт. Пустая или кривая — None: это
    значит «пересчёта не было», и приход добавлять не к чему."""
    s = str(iso or "").strip()
    if not s:
        return None
    try:
        d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _day_bounds(day: str, days: int = 1):
    """(начало, конец) в UTC-ISO для выборки заказов за N рабочих суток."""
    d = datetime.strptime(day, "%Y-%m-%d").replace(hour=SHIFT_START_HOUR, tzinfo=DUBAI_TZ)
    f = lambda x: x.astimezone(timezone.utc).isoformat().replace("+00:00", "")
    return f(d), f(d + timedelta(days=days))


# ── единица учёта ────────────────────────────────────────────────────────────
# Крепкое и вино считают бутылками, пиво — ящиками. Ящик двадцать четыре, и
# половина ящика — обычное дело: двенадцать банок продали, двенадцать остались.
# Отсюда и остатки вида 9.5 в рабочей таблице. Так что единица пива — ящик, а
# шаг — половина; целыми бутылками пиво на складе никто не считает.
CASE = 24                   # бутылок в ящике
STEP = 0.5                  # мельче половины ящика не бывает


def _unit(p: dict) -> int:
    """Сколько бутылок в одной учётной единице позиции."""
    return CASE if (p.get("price_24_full") or p.get("price_12_full")) else 1


def code_qty(p: dict) -> float:
    """Сколько единиц склада несёт один QR-код позиции. У пива на каждой
    коробке два кода, поэтому любой скан — полкоробки (владелец, 17 сен 2026:
    «каждое сканирование пива это шаг +0.5»); у бутылки код — бутылка.
    Решает сервер, а не приложение: выбирать нечего, и старая версия
    приложения на телефоне не запишет коробку вместо половины."""
    return STEP if _unit(p or {}) > 1 else 1


def code_units(doc: dict, p: dict):
    """Сколько единиц склада несёт ЭТОТ код: то, что записано у него в
    реестре. Это количество складывают счётчики реестра, и оно же должно уйти
    в журнал списаний, когда код списывают или отдают охране: бутылка — одна,
    наклейка пива — полкоробки (владелец, 9 ноя 2026: «один код на пиве -
    всегда полкоробки»). У записи без поля — правило позиции (code_qty)."""
    return _num((doc or {}).get("qty") or code_qty(p or {}))


def _round_step(v) -> float:
    """К ближайшей половине. Считают глазами, дробей мельче не бывает.

    Нечисло — ноль и запись в лог: одна битая строка не должна ронять
    весь пересчёт района."""
    try:
        return round(round(float(v) / STEP) * STEP, 2)
    except (TypeError, ValueError):
        log.warning(f"[stock] в остатке нечисло: {v!r} — считаем нулём")
        return 0.0


def _num(v):
    """9.5 остаётся 9.5, а 9.0 показывается как 9 — лишний ноль только мешает."""
    v = _round_step(v)
    return int(v) if v == int(v) else v


# ── продажи из заказов ───────────────────────────────────────────────────────
def _qty(it: dict) -> int:
    """Бутылок в строке заказа. Пиво идёт пачками: qty=1 при pcs=12 — это
    двенадцать бутылок, и со склада уйдут именно двенадцать."""
    try:
        q = int(it.get("qty") or 0)
    except (TypeError, ValueError):
        return 0
    if q <= 0:
        return 0
    try:
        pcs = int(it.get("pcs") or 0)
    except (TypeError, ValueError):
        pcs = 0
    return q * (pcs if pcs else 1)


def sale_item(it: dict, cat: dict) -> tuple:
    """Строка заказа складскими словами: (позиция, сколько ушло в учётных
    единицах).

    Пачка пива из бота оператора приходит СВОИМ id — «p31_12» (двенадцать
    банок Heineken): у неё своя цена, и в каталоге такой позиции нет. Без
    разбора этого id склад продажу не видел вовсе: списывалось «p31_12»,
    которого на полке нет, а сам Heineken оставался нетронутым (найдено
    ревизией 24 сен 2026 — десять таких продаж с апреля). Пачку раскладываем
    на базовую позицию и число бутылок; мини-аппа для того же шлёт `pcs`.
    """
    pid = it.get("id")
    q = _qty(it)
    # Скидка спецпредложения (offers.py) — строка с минусом, не бутылка.
    if it.get("offer") or pid == "offer" or not pid or not q:
        return "", 0.0
    if pid not in cat and "_" in str(pid):
        base, _, хвост = str(pid).rpartition("_")
        if base in cat and хвост.isdigit() and int(хвост) > 0 and not it.get("pcs"):
            pid, q = base, q * int(хвост)
    return pid, q / _unit(cat.get(pid) or {})


def _stock_office(o: dict) -> str:
    """Район, с полки которого уехал товар заказа.

    Заказ записан на район адреса (office_id), а бутылки везёт водитель со
    своей полки — и это не всегда один район. 17 сен 2026 заказ на Tecom
    развёз водитель JVC винами JVC: списалось с Tecom, где этих вин было
    ноль, то есть ни с кого, а ревизия JVC показала четыре «пропавших»
    бутылки. С 6 окт при отметке «доставлен» заказ получает stock_office —
    район водителя (config_staff.stock_office); у старых заказов его нет,
    там по-прежнему район заказа."""
    return str(o.get("stock_office") or o.get("office_id") or "")


def _left_shelf(o: dict):
    """Когда бутылки заказа ушли с полки: заказ приняли (confirmed_at), а
    доставленный раньше, чем это отметили, — доставка. У старых заказов
    принятия нет — время заказа.

    Не время заказа: заказ из бота висит «ждёт принятия» и полчаса, а бутылка
    всё это время стоит на полке — камера её видит. Отмотка по времени заказа
    оставляла такую продажу ДО скана, и ревизия писала излишек."""
    return min([x for x in (_dt_of(o.get("confirmed_at") or o.get("timestamp") or ""),
                            _dt_of(o.get("delivered_at") or "")) if x] or [None])


async def _registry_was(district: str, day: str) -> dict:
    """Сколько лежит на точке по реестру кодов — на начало пересчитываемых суток.

    Коды заводят поштучно, значит реестр знает количество точно. Из него
    вычитаем то, что с тех пор ушло: проданное по доставленным заказам и
    списанное. Сегодняшние продажи не трогаем — их вычтет сам лист, тем же
    способом, что и после ручного пересчёта."""
    codes = await db.qr_by_product_district(district)
    if not codes:
        return {}
    since = (await db.qr_since_by_district()).get(district)
    if not since:
        return {}
    cat = _catalog()
    start, _ = _day_bounds(day, 1)
    since_iso = since.isoformat() if hasattr(since, "isoformat") else str(since)
    out = {pid: float(n) for pid, n in codes.items()}       # коды уже в единицах (qty)
    for o in await db.sold_since(min(since_iso, start)):
        if _stock_office(o) != district:
            continue
        ts = str(o.get("timestamp") or "")
        if ts < since_iso or ts >= start:
            continue
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if pid in out and q:
                out[pid] -= q
    try:
        # skip_coded: считаем ОТ РЕЕСТРА, а списанная сканом бутылка из него
        # уже вышла — вычитать её ещё раз значит потерять её дважды.
        for pid, n in ((await db.writeoff_since({district: since}, skip_coded=True,
                                                skip_audit=False))
                       .get(district) or {}).items():
            if pid in out:
                out[pid] -= n                            # списания — в единицах
    except Exception as e:
        log.warning(f"[stock] списания в реестре не учтены ({district}): {e}")
    # Переезды сканом реестр показывает сразу: бутылка уже числится на новом
    # офисе. Но лист прибавит их ещё раз, отдельной строкой «перемещения», —
    # поэтому сегодняшние из отправной точки вычитаем. Вчерашние оставляем:
    # они и есть часть того, что лежит на полке к началу суток.
    try:
        for m in await db.get_stock_transfers(day):
            if (m.get("src") or "") != "qr":
                continue
            pid, q = m.get("product_id"), float(m.get("qty") or 0)
            if not pid or not q:
                continue
            if m.get("to")   == district: out[pid] = out.get(pid, 0) - q
            if m.get("from") == district: out[pid] = out.get(pid, 0) + q
    except Exception as e:
        log.warning(f"[stock] переезды сканом в реестре не учтены ({district}): {e}")
    return {pid: max(0, _round_step(v)) for pid, v in out.items() if v > 0}


async def _sold(day: str, district: str | None = None, days: int = 1) -> dict:
    """{product_id: продано в учётных единицах}.

    Заказы знают бутылки, склад считает ящиками — здесь одно переводится в
    другое, иначе проданная пачка пива выглядела бы как пропавшие двенадцать.
    Только доставленные: отменённый заказ товар со склада не уносит."""
    start, end = _day_bounds(day, days)
    orders = await db.get_orders_in_range(start, end)
    cat = _catalog()
    out = {}
    for o in orders:
        if o.get("status") != "delivered":
            continue
        if district and _stock_office(o) != district:
            continue
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if pid and q:
                out[pid] = out.get(pid, 0) + q
    return {k: _round_step(v) for k, v in out.items()}


def _catalog():
    from owner_routes import _read_catalog
    return {p.get("id"): p for p in _read_catalog()}


def _price(p: dict) -> int:
    """Цена одной учётной единицы — полная, без скидки приложения: пропавшее
    стоит столько, сколько за него платят. Для пива это цена ящика, поэтому
    недостача в полящика оценивается в цену двенадцати бутылок сама собой."""
    if p.get("price_24_full"):
        return int(p["price_24_full"])
    return int(p.get("price_full") or p.get("price") or 0)


# ══ норма ═══════════════════════════════════════════════════════════════════
# Норма клетки «район × позиция» — ручная (stock_norms; ноль — тоже норма), а
# где её не задавали — расчёт программы. Расчёт — прогноз stock_forecast
# (владелец, 14 дек 2026: «заявки слишком уж большие бот предлагает… мы просто
# каждый день их уменьшаем в два-три раза» и «хочу… системы умной заявки,
# которая понимала бы, сколько конкретно в этот день товара нужно на какой
# район, понимала, что скоро Новый год, в какие дни лучше больше купить, какие
# чуть меньше»): скорость продаж за восемь недель × день недели × календарь
# праздников — на тот срок, через который району на деле возят, — и запас по
# разбросу. Само правило и его проверка на прошлых неделях — в
# stock_forecast.py; здесь только сбор того, что ему нужно, из базы (_forecast).
#
# До 14 дек 2026 здесь стоял другой расчёт: взвешенное среднее с полураспадом в
# неделю, запас на три дня всем районам и подушка по классам «ходовое / среднее
# / редкое». В заявке магазину он не работал ни в одной клетке (все нормы с
# 18 сен стояли ручные), а на проверке давал полку на 91 тыс. AED и 11–14 %
# выручки, которой не оказалось бы на полке: три дня запаса при завозе раз в
# неделю.
#
# Продажи по дням ниже (_demand) остались от него: ими считаются критические
# остатки (stock_alerts) — «сколько уходит за обычный день». Окно начинается
# там, где дело реально шло (мёртвая полоса в начале отбрасывается, а не
# усредняется), свежие дни весят больше старых — вес падает вдвое каждую неделю.
NORM_HIST_DAYS = 56          # дальше восьми недель не смотрим
NORM_HALF_LIFE = 7           # за столько дней вес дня падает вдвое
NORM_DEAD_SHARE = 0.25       # день ниже этой доли от обычного — дело не шло
NORM_DEAD_RUN = 3            # столько мёртвых дней подряд считаем остановкой
NORM_MIN_ACTIVE = 14         # короче двух недель окно не режем

_DEMAND = {"key": None, "at": 0.0, "data": None}


async def _demand(day: str, days: int = NORM_HIST_DAYS) -> dict:
    """Продажи по дням: {район: {позиция: [шт в день 0..N-1]}} + дни недели.

    Читаем заказы один раз на все районы и держим пять минут: критические
    остатки спрашивают их на каждое открытие заявки и склада, и одинаковые
    выборки за восемь недель — это ровно тот способ, которым база и
    укладывается."""
    import time as _t
    key = f"{day}:{days}"
    if _DEMAND["key"] == key and _t.time() - _DEMAND["at"] < 300:
        return _DEMAND["data"]

    # Окно заканчивается вчерашним днём: сегодняшний ещё идёт, и его неполные
    # продажи занизили бы среднее ровно в тот момент, когда собирают заявку.
    last = datetime.strptime(day, "%Y-%m-%d")
    first = last - timedelta(days=days)
    start, end = _day_bounds(first.strftime("%Y-%m-%d"), days)
    # Без предела и с проекцией: обрезка отрезала бы старые дни окна, и норма
    # просела бы там, где продажи как раз есть. Из заказа нужны четыре поля —
    # остальное по сети не тащим.
    orders = await db.get_orders_in_range(start, end, limit=None,
                                          fields=["timestamp", "office_id",
                                                  "status", "items"])
    cat = _catalog()

    idx = {}                      # 'YYYY-MM-DD' → номер дня в окне
    wd = []
    for i in range(days):
        d = first + timedelta(days=i)
        idx[d.strftime("%Y-%m-%d")] = i
        wd.append(d.weekday())

    per = {}
    for o in orders:
        if o.get("status") != "delivered":
            continue
        try:
            ts = datetime.fromisoformat(str(o.get("timestamp") or "")).replace(
                tzinfo=timezone.utc).astimezone(DUBAI_TZ)
        except (ValueError, TypeError):
            continue
        i = idx.get(_biz_day(ts))
        if i is None:
            continue
        dist = o.get("office_id") or ""
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if not pid or not q:
                continue
            row = per.setdefault(dist, {}).setdefault(pid, [0.0] * days)
            row[i] += q

    data = {"days": days, "wd": wd, "per": per, "from": _active_from(per, days)}
    _DEMAND.update(key=key, at=_t.time(), data=data)
    return data


def _active_from(per: dict, days: int) -> int:
    """С какого дня окна история годится в расчёт.

    В начале истории бизнес разгонялся: продаж почти нет. Если такие дни
    усреднить с рабочими, спрос выйдет вдвое меньше настоящего — и заказ тоже.
    Поэтому мёртвую полосу в начале отрезаем.

    Обычный день — медиана последних двух недель: это заведомо «как сейчас».
    Ниже четверти от него — день, когда не работали. Одиночный такой день
    (выходной, поломка) историю не рубит: нужна полоса подряд."""
    tot = [0.0] * days
    for rows in per.values():
        for ser in rows.values():
            for i, v in enumerate(ser):
                tot[i] += v
    tail = sorted(tot[-14:])
    med = tail[len(tail) // 2] if tail else 0
    if med <= 0:
        return 0
    edge = med * NORM_DEAD_SHARE
    cut, run = 0, 0
    for i in range(days):
        if tot[i] < edge:
            run += 1
        else:
            if run >= NORM_DEAD_RUN:
                cut = i          # окно начинается сразу после мёртвой полосы
            run = 0
    return max(0, min(cut, days - NORM_MIN_ACTIVE))


# ── расчёт нормы ─────────────────────────────────────────────────────────────
_FORECAST = {"key": None, "at": 0.0, "data": None}
# История расчёта кончается вчерашней сменой и за день не меняется; меняется
# только ритм завозов — когда сегодняшнюю поставку приняли. Четверти часа
# хватает, а читать двадцать недель заказов на каждое открытие заявки незачем.
FORECAST_TTL = 15 * 60
# Полки районов на конец смены: день → {район: {позиция: остаток}}. Основа
# собранной заявки пишется один раз и не меняется — каждый день читаем однажды.
_SHELVES: dict = {}
SHELVES_KEEP = 200           # дней в памяти; дальше самые старые забываем


def forecast_drop():
    """Забыть расчёт норм и прочитанные полки — проверкам, между сценариями."""
    _FORECAST.update(key=None, at=0.0, data=None)
    _SHELVES.clear()


def _shelf_of(doc: dict) -> dict:
    """Полки районов из основы собранной заявки: {район: {позиция: остаток}}.

    Район, у которого в снимке нет ни одной позиции с остатком, не отдаётся:
    склад там не считали или снимок неполный (так выглядит первый, 23 окт
    2026: одни числа заявки, остатков нет). Про его полку в этот день мы не
    знаем — а «пусто везде» расчёт принял бы за «товара не было» и выбросил бы
    день из спроса у всех позиций разом."""
    out = {}
    for pid, cells in (doc.get("base") or {}).items():
        if not isinstance(cells, dict):
            continue
        for o, c in cells.items():
            if o not in OFFICE_IDS or not isinstance(c, dict):
                continue
            try:
                out.setdefault(o, {})[pid] = float(c.get("have") or 0)
            except (TypeError, ValueError):
                out.setdefault(o, {})[pid] = 0.0
    dist = doc.get("dist") or {}
    return {o: v for o, v in out.items()
            if any(q > 0 for q in v.values())
            and (dist.get(o) or {}).get("counted", True)}


async def _forecast_calc(day: str) -> dict:
    """Собрать из базы всё, что нужно прогнозу, и посчитать нормы смены day."""
    import bizday
    import stock_value
    import tobacco
    cat = _catalog()
    f = lambda d: d.strftime("%Y-%m-%d")
    today = datetime.strptime(day, "%Y-%m-%d")
    last = today - timedelta(days=1)           # сама смена day ещё идёт
    first_s, last_s = f(last - timedelta(days=stock_forecast.LONG_DAYS - 1)), f(last)

    # Продажи: день заказа — тот, которым он записан в смену (bizday), район —
    # тот, с чьей полки уехал товар (_stock_office), а не район адреса: спрос
    # района — это то, что ушло с его полки.
    start, end = bizday.window_utc(first_s, last_s)
    orders = await db.get_orders_in_range(
        start, end, limit=None,
        fields=["timestamp", "confirmed_at", "day", "office_id", "stock_office",
                "status", "items"])
    sales: dict = {}
    for o in orders:
        if o.get("status") != "delivered":
            continue
        d = bizday.order_day(o)
        if not d or not (first_s <= d <= last_s):
            continue
        oid = _stock_office(o)
        if oid not in OFFICE_IDS:
            continue
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if not q or pid not in cat:
                continue
            ser = sales.setdefault(oid, {}).setdefault(pid, {})
            ser[d] = ser.get(d, 0.0) + q

    costs = await stock_value.cost_map()
    info = {pid: {"unit": _unit(p), "cat": p.get("cat") or "",
                  # Закупочной цены нет — берём цену продажи: она заведомо
                  # выше, и дорогую позицию без цены расчёт пробной не поставит.
                  "cost": float(costs.get(pid) or 0) or float(_price(p)),
                  # Табак берём не в магазине: пробную пачку в район, который
                  # его не покупал, программа сама не ставит.
                  "trial": (p.get("cat") or "") not in tobacco.NON_ALCOHOL}
            for pid, p in cat.items()}

    # Полки на конец смен окна и двух дней перед ним: «товара не было» — это
    # пусто и с вечера, и к утру.
    hist = [f(last - timedelta(days=i)) for i in range(stock_forecast.HIST_DAYS + 2)]
    need = [d for d in hist if d not in _SHELVES]
    if need:
        for d, doc in (await db.zayavka_shelves(need)).items():
            _SHELVES[d] = _shelf_of(doc)
        for d in sorted(_SHELVES)[:-SHELVES_KEEP]:
            del _SHELVES[d]
    shelf = {d: _SHELVES[d] for d in hist if _SHELVES.get(d)}

    # Завозы района и ответы магазина — по основным поставкам за те же восемь
    # недель. Завоз — день закупки поставки, в которой район принял товар;
    # «просили / дал» — по принятым поставкам целиком.
    trips: dict = {}
    asked: dict = {}
    given: dict = {}
    lo = f(today - timedelta(days=stock_forecast.HIST_DAYS))
    for s in await db.supplies_main_span(lo, day):
        done = (s.get("status") or "") == "done"
        for o, t in (s.get("tasks") or {}).items():
            if (o in OFFICE_IDS and isinstance(t, dict) and not t.get("cancelled_at")
                    and (done or t.get("done_at"))):
                trips.setdefault(o, set()).add(str(s.get("day") or ""))
        if not done:
            continue
        for it in (s.get("items") or []):
            pid = (it or {}).get("id")
            try:
                a, q = float(it.get("asked") or 0), float(it.get("qty") or 0)
            except (TypeError, ValueError, AttributeError):
                continue
            if pid and a > 0:
                asked[pid] = asked.get(pid, 0) + 1
                if q > 0:
                    given[pid] = given.get(pid, 0) + 1
        for it in (s.get("dropped") or []):
            pid = (it or {}).get("id") if isinstance(it, dict) else None
            if pid:
                asked[pid] = asked.get(pid, 0) + 1
    fill = {pid: (n, given.get(pid, 0)) for pid, n in asked.items()}

    return stock_forecast.plan(day, sales, info, shelf=shelf,
                               trips={o: sorted(v) for o, v in trips.items()},
                               fill=fill, districts=list(OFFICE_IDS))


async def _forecast(day: str) -> dict:
    """Расчёт норм на смену day по всем районам: {район: {"cover": дней,
    "trend": …, "cells": {позиция: {"norm", "why", "per_day", "expect",
    "safety", …}}}} — как отдаёт stock_forecast.plan.

    Не посчиталось (база не ответила) — отдаём прежний расчёт этого же дня,
    если он есть, и пробуем снова через минуту. Нет и его — ошибка уходит
    наверх: заявка с нормой «ноль» из-за сбоя хуже заявки, которая не
    открылась."""
    import time as _t
    now = _t.monotonic()
    if _FORECAST["key"] == day and now - _FORECAST["at"] < FORECAST_TTL:
        return _FORECAST["data"]
    try:
        data = await _forecast_calc(day)
    except Exception as e:                           # noqa: BLE001
        if _FORECAST["key"] == day and _FORECAST["data"] is not None:
            log.warning(f"[stock] расчёт норм не обновился, держим прежний: {e}")
            _FORECAST["at"] = now - FORECAST_TTL + 60
            return _FORECAST["data"]
        raise
    _FORECAST.update(key=day, at=now, data=data)
    return data


async def _norm_cover(day: str) -> dict:
    """{район: на сколько дней расчёт держит ему запас} — ритм его завозов."""
    fc = await _forecast(day)
    return {o: int((fc.get(o) or {}).get("cover") or stock_forecast.COVER_DEFAULT)
            for o in OFFICE_IDS}


async def _suggested_norms(district: str, day: str, detail: bool = False) -> dict:
    """{позиция: норма} района по расчёту программы; позиции, которым расчёт
    ставит ноль, не отдаются. Число — в учётных единицах, у пива до полкоробки.

    С detail=True отдаёт вместо числа разбор: сколько уходит в день (base),
    сколько ждём продать до следующего завоза (expect), сколько добавили
    запасом (safety) и чем взято число (cls — why из stock_forecast). Это нужно
    экрану норм: править число, не видя, из чего оно сложилось, — то же самое,
    что придумывать его на глаз."""
    cells = ((await _forecast(day)).get(district) or {}).get("cells") or {}
    if not detail:
        return {pid: c["norm"] for pid, c in cells.items() if c.get("norm")}
    return {pid: {"norm": c["norm"], "expect": c.get("expect") or 0,
                  "safety": c.get("safety") or 0, "base": c.get("per_day") or 0,
                  "cls": c.get("why") or ""}
            for pid, c in cells.items() if c.get("norm")}


# ── лист пересчёта ───────────────────────────────────────────────────────────
@require_owner
async def handle_sheet(request):
    """Что проверять в районе и сколько ожидается. ?district=jvc[&day=]"""
    district = (request.query.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = (request.query.get("day") or "").strip() or _biz_day()

    prev = await db.get_last_stock_count(district, before_day=day)
    first_time = prev is None
    prev_lines = {l["id"]: l for l in (prev or {}).get("lines", [])}
    # Реестр как отправная точка.
    #
    # Пересчёта на точке могло не быть ни разу, но если бутылки заводили
    # кодами, приложение прекрасно знает, сколько их лежит: каждая внесена
    # поштучно. Говорить в этом случае «сравнивать не с чем» — неправда, из-за
    # которой человек вбивает руками то, что уже посчитано.
    #
    # Ручной пересчёт остаётся главнее: он про физическую полку, а реестр —
    # про то, что в неё клали. Поэтому из реестра берём, только когда пересчёта
    # не было вовсе.
    from_registry = False
    if first_time:
        try:
            reg = await _registry_was(district, day)
        except Exception as e:
            log.warning(f"[stock] реестр не прочитан ({district}): {e}")
            reg = {}
        if reg:
            prev_lines = {pid: {"id": pid, "actual": q} for pid, q in reg.items()}
            first_time = False
            from_registry = True
    sold = await _sold(day, district)
    moves = await db.get_stock_transfers(day)
    existing = await db.get_stock_count(district, day)
    done = {l["id"]: l for l in (existing or {}).get("lines", [])}
    cat = _catalog()
    # Ревизию проходят камерой: у позиции, бутылки которой заведены кодами,
    # факт берётся из прохода, а не с клавиатуры. Поэтому лист должен знать
    # две вещи про каждую строку — сколько бутылок у неё с кодами и сколько
    # из них сегодня увидела камера. Разница между ними и есть недостача.
    try:
        codes = await db.qr_by_product_district(district)
        scanned = await db.audit_scan_counts(district, day)
        scan_stats = await db.audit_scan_stats(district, day)
    except Exception as e:
        log.warning(f"[stock] проход камерой не прочитан ({district}): {e}")
        codes, scanned, scan_stats = {}, {}, {"total": 0, "odd": 0, "at": ""}

    # Когда каждую позицию последний раз считали руками. Продажи вычитаются
    # сами, но бой и воровство продажами не считаются — позицию, которую давно
    # никто не видел, надо вернуть на проверку, даже если её не заказывали.
    last_checked = await _last_checked(district, day)

    # Перемещения: ушедшее из района вычитаем, пришедшее прибавляем.
    #
    # Округляем сумму, а не каждую строку: бутылку пива возят по одной, а
    # считают ящиками — двадцать четыре отдельных переезда по 1/24 ящика при
    # построчном округлении дали бы двадцать четыре нуля вместо ящика.
    move_by_pid = _moves_by_pid(moves, district)

    rows = []
    for pid, p in cat.items():
        was = _round_step((prev_lines.get(pid) or {}).get("actual") or 0)
        s = _round_step(sold.get(pid) or 0)
        mv = _round_step(move_by_pid.get(pid) or 0)
        ago = _days_between(last_checked.get(pid), day)
        unit = _unit(p)
        rows.append({
            "id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
            "no": order_key(pid) + 1,          # номер строки в рабочей таблице
            "price": _price(p),
            # Пиво считают ящиками по CASE бутылок и половинками ящика — фронт
            # должен знать и шаг, и что вообще стоит за единицей.
            "unit": unit, "step": STEP if unit > 1 else 1,
            "unit_name": "коробка" if unit > 1 else "бутылка",
            "was": _num(was), "sold": _num(s), "moved_qty": _num(mv),
            # На первом пересчёте сравнивать не с чем — вводим как отправную точку.
            "expected": None if first_time else _num(max(0, was + mv - s)),
            "touched": bool(s or mv),
            "checked_day": last_checked.get(pid, ""),
            "days_ago": ago,
            "stale": (not first_time) and (ago is None or ago >= STALE_DAYS),
            "actual": (done.get(pid) or {}).get("actual"),
            # Отметка ревизии: ok — проверено и сошлось, diff — расхождение.
            # Хранится с прошлого захода, иначе ревизию нельзя прервать.
            "mark": (done.get(pid) or {}).get("mark"),
            # Сколько бутылок позиции заведено кодами и сколько из них увидела
            # камера. None — не увидела ни одной: это не ноль, а «до полки ещё
            # не дошли», и путать их нельзя.
            "coded": _num(codes.get(pid, 0) / unit) if codes.get(pid) else 0,
            "scanned": _num(scanned[pid] / unit) if pid in scanned else None,
        })
    # Сначала то, где расхождение видно сразу (двигалось), потом то, что давно
    # не проверяли: именно там прячутся бой и недостача без продаж. А внутри
    # каждой группы — порядок таблицы, то есть порядок полок: считать удобнее
    # подряд, чем прыгать по залу за алфавитом.
    rows.sort(key=lambda r: (not r["touched"], not r["stale"], order_key(r["id"])))

    return web.json_response({
        "district": district,
        "district_name": OFFICE_NAMES.get(district, district),
        "district_code": OFFICE_CODES.get(district, ""),
        "day": day, "first_time": first_time, "from_registry": from_registry,
        "prev_day": (prev or {}).get("day", ""),
        # Проход камерой: сколько бутылок записано, сколько позиций он закрыл и
        # у скольких позиций коды вообще есть. Последнее — потолок скана: то,
        # что кодами не заведено, придётся считать глазами.
        "scan": {**scan_stats, "positions": len(scanned),
                 "coded_positions": sum(1 for pid in codes if codes[pid])},
        "audit": {
            "started_at":  (existing or {}).get("audit_started_at", ""),
            "finished_at": (existing or {}).get("audit_finished_at", ""),
            "marked": sum(1 for r in rows if r["mark"]),
        },
        # Когда последний раз сохраняли — карточка ревизии пишет это словами.
        "counted_at": (existing or {}).get("counted_at", ""),
        "touched_count": sum(1 for r in rows if r["touched"]),
        "stale_count": sum(1 for r in rows if r["stale"] and not r["touched"]),
        "stale_days": STALE_DAYS,
        "total_count": len(rows),
        "saved": bool(existing),
        "rows": rows,
    }, headers=CORS_HEADERS)


@require_owner
async def handle_save(request):
    """Сохранить пересчёт или ревизию.

    body: {district, day?, lines:[{id, actual, income?, auto?, mark?}],
           audit?: bool, finish?: bool}

    Ревизия — это тот же пересчёт, но пройденный целиком и с отметкой на каждой
    позиции: ok — посмотрел, сошлось; diff — не сошлось. Закрыть её можно
    только когда отмечены все, иначе «ревизия проведена» означало бы «часть
    полок посмотрели, а часть посчитали на глаз»."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = str(body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or _biz_day()

    prev = await db.get_last_stock_count(district, before_day=day)
    first_time = prev is None
    prev_lines = {l["id"]: l for l in (prev or {}).get("lines", [])}
    sold = await _sold(day, district)
    moves = await db.get_stock_transfers(day)
    cat = _catalog()

    mv_by = _moves_by_pid(moves, district)

    is_audit = bool(body.get("audit"))
    finish = bool(body.get("finish"))
    lines, short_qty, short_aed, over_qty, counted_qty = [], 0, 0, 0, 0
    marked = matched = mismatched = 0
    for raw in (body.get("lines") or []):
        pid = raw.get("id"); p = cat.get(pid)
        if not p:
            continue
        try:
            actual = max(0.0, _round_step(raw.get("actual") or 0))
        except (TypeError, ValueError):
            continue
        try:
            income = max(0.0, _round_step(raw.get("income") or 0))
        except (TypeError, ValueError):
            income = 0.0
        was = _round_step((prev_lines.get(pid) or {}).get("actual") or 0)
        s   = _round_step(sold.get(pid) or 0)
        mv  = _round_step(mv_by.get(pid) or 0)
        expected = None if first_time else max(0.0, _round_step(was + income + mv - s))
        # Строка, до которой не дошли руки. Она сохраняется расчётным значением
        # — иначе завтра не с чем будет сравнивать и заявка не узнает остаток, —
        # но проверкой не считается: бой и воровство продажами не пахнут и
        # вылезают именно там, где никто не смотрел.
        auto = bool(raw.get("auto")) and expected is not None
        if auto:
            actual = expected
        diff = None if expected is None else _round_step(expected - actual)  # >0 — не хватает
        price = _price(p)
        if diff:
            if diff > 0: short_qty += diff; short_aed += diff * price
            else:        over_qty  += -diff
        if not auto:
            counted_qty += 1
        mark = raw.get("mark") if raw.get("mark") in ("ok", "diff") else None
        if mark:
            marked += 1
            if mark == "ok": matched += 1
            else:            mismatched += 1
        lines.append({"id": pid, "name": p.get("name", ""), "price": price,
                      "unit": _unit(p),
                      "was": was, "income": income, "moved_qty": mv, "sold": s,
                      "expected": expected, "actual": actual, "diff": diff,
                      "counted": not auto, "mark": mark})

    if finish and marked < len(lines):
        return web.json_response(
            {"error": "audit_incomplete", "marked": marked, "total": len(lines)},
            status=409, headers=CORS_HEADERS)

    now_iso = datetime.now(timezone.utc).isoformat()
    prev_doc = await db.get_stock_count(district, day) or {}
    doc = {"district": district, "district_name": OFFICE_NAMES.get(district, district),
           "day": day, "first_time": first_time,
           "counted_by": request["owner_id"],
           "counted_at": now_iso,
           "lines": lines, "short_qty": _num(short_qty), "short_aed": round(short_aed),
           "over_qty": _num(over_qty),
           "counted_qty": counted_qty, "total_qty": len(lines),
           # Заказов в пути и списаний на решении лист в снимок не вписывает;
           # списки ревизии того же дня (_audit_finish) к этому снимку не
           # относятся.
           "fly": [], "wo_wait": {}}
    if is_audit or marked:
        # Чем проходили ревизию — часть её итога. Через месяц «сошлось» от
        # ревизии, пройденной камерой, и от ревизии, отмеченной галочками,
        # стоят разного, и в истории это должно быть видно.
        try:
            doc["scan_qty"] = (await db.audit_scan_stats(district, day)).get("total", 0)
        except Exception as e:
            log.warning(f"[stock] проход камерой не записан ({district}): {e}")
        doc["audit_started_at"] = prev_doc.get("audit_started_at") or now_iso
        doc["marked_qty"] = marked
        doc["matched_qty"] = matched
        doc["mismatch_qty"] = mismatched
        if finish:
            doc["audit_finished_at"] = now_iso
            doc["audit_by"] = request["owner_id"]
    await db.save_stock_count(district, day, doc)
    base_drop()                      # остатки изменились — заявку считать заново
    log.info(f"[stock] {district} {day}: {len(lines)} позиций, "
             f"недостача {short_qty} шт / {short_aed} AED")
    await backdate.notify(day, str(body.get("as") or ""),
                          "ревизия" if is_audit else "пересчёт склада",
                          f"{OFFICE_CODES.get(district, district)} — {len(lines)} позиций"
                          + (f", недостача {short_aed} AED" if short_aed else ""))
    return web.json_response(
        {"ok": True, "day": day, "first_time": first_time,
         "short_qty": _num(short_qty), "short_aed": round(short_aed),
         "over_qty": _num(over_qty),
         "counted_qty": counted_qty, "total_qty": len(lines),
         "audit": bool(is_audit or marked), "finished": bool(finish),
         "scan_qty": int(doc.get("scan_qty") or 0),
         "marked": marked, "matched": matched, "mismatched": mismatched,
         "lines": [l for l in lines if l["diff"]]}, headers=CORS_HEADERS)


# ── перемещения между районами ───────────────────────────────────────────────
@require_owner
async def handle_transfer(request):
    """Перевезти товар из района в район. body: {from, to, product_id, qty, day?}

    Перемещение не меняет общий остаток — только чей он. Поэтому в пересчёте
    оно вычитается у отдающего и прибавляется принимающему, и недостача из-за
    переезда не появляется."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    src, dst = str(body.get("from") or ""), str(body.get("to") or "")
    pid = str(body.get("product_id") or "")
    try:
        qty = _round_step(body.get("qty") or 0)     # полящика переехать тоже может
    except (TypeError, ValueError):
        qty = 0
    if src not in OFFICE_IDS or dst not in OFFICE_IDS or src == dst:
        return web.json_response({"error": "bad_districts"}, status=400, headers=CORS_HEADERS)
    if pid not in _catalog() or qty <= 0:
        return web.json_response({"error": "bad_item"}, status=400, headers=CORS_HEADERS)

    day = str(body.get("day") or "").strip() or _biz_day()
    doc = {"day": day, "from": src, "to": dst, "product_id": pid,
           "product_name": _catalog()[pid].get("name", ""), "qty": _num(qty),
           "by": request["owner_id"],
           "at": datetime.now(timezone.utc).isoformat()}
    await db.add_stock_transfer(doc)
    base_drop()                      # остаток обоих районов изменился сейчас
    log.info(f"[stock] перемещение {qty}×{pid}: {src} → {dst} ({day})")
    await backdate.notify(day, str(body.get("as") or ""), "перемещение между офисами",
                          f"{_catalog()[pid].get('name','')} · {qty} шт · "
                          f"{OFFICE_CODES.get(src, src)} → {OFFICE_CODES.get(dst, dst)}")
    return web.json_response({"ok": True, **doc}, headers=CORS_HEADERS)


# ── перемещение сканом ───────────────────────────────────────────────────────
# Бутылку возят по одной, и в руках у человека не список позиций, а сама
# бутылка. Поэтому позицию не выбирают: код на крышке уже знает, что это за
# товар и на каком офисе он числится, — остаётся сказать, куда переезжает.
# Один скан = одна бутылка.
#
# Пишем в две книги сразу, и обе обязательны:
#   • реестр кодов — там бутылка меняет офис, иначе ревизия на новом месте
#     скажет «числился за B2», а на старом будет вечно её ждать;
#   • перемещения — оттуда пересчёт берёт поправку к ожидаемому остатку,
#     иначе переезд выглядел бы недостачей у одного и излишком у другого.
MOVE_SAY = {
    "unknown":  "нет в реестре",
    "written":  "была списана",
    "sold":     "ушла с заказом",
    "same":     "уже здесь",
    "nohome":   "офис не указан",
    "no_item":  "нет в каталоге",
    "busy":     "её уже перевезли",
    "deleted":  "убрана из реестра",
    "moved":    "числится на другом районе",
}


def _move_reply(verdict: str, **extra):
    return web.json_response(_move_res(verdict, **extra), headers=CORS_HEADERS)


def _move_res(verdict: str, **extra) -> dict:
    return {"ok": verdict == "ok", "verdict": verdict,
            "say": MOVE_SAY.get(verdict, ""), **extra}


async def move_by_code(code: str, dst: str, by, by_name: str = "",
                       by_kind: str = "owner", day: str = "", expect_from: str = "",
                       move_id: str = "") -> dict:
    """Перевезти одну бутылку по коду с крышки — ядро, общее для старшего и
    водителя. Ответ — словарь с вердиктом, не HTTP: кто спрашивал, тот и
    завернёт. Отказ — не ошибка запроса, а ответ про бутылку: списанную и уже
    уехавшую камера ловит так же легко, как обычную, и человеку надо сказать
    словами, что с ней не так, а не показать красный сбой.

    В книге переездов остаётся, кто вёз: by_kind «driver»/«owner» и имя. По
    ним водитель отменяет только своё, а старший видит в истории, чей переезд.

    expect_from — откуда бутылка обязана уехать (передача по заявке: отдающий
    отдаёт только со своего района). Код успел числиться на другом — «moved»,
    и бутылка никуда не едет: иначе она ушла бы из чужого района по чужой строке.

    move_id — заявка на перемещение, по которой едет: снимут её — вернётся
    именно этот переезд, а не последний, какой попадётся (back_plan)."""
    doc = await db.qr_get(code)
    if not doc:
        return _move_res("unknown", code=code)
    name = doc.get("product_name") or ""
    label = doc.get("label") or ""
    # Везти можно только то, что числится в остатке. Список негодных статусов
    # уже однажды отстал от жизни — мимо «убрана из реестра» промахнулись все
    # сканеры сразу. Поэтому разрешаем один статус, а не запрещаем известные.
    st = (doc.get("status") or "active").strip()
    if st != "active":
        return _move_res(st, code=code, name=name, label=label)
    src = (doc.get("district") or "").strip()
    if src == dst:
        return _move_res("same", code=code, name=name, label=label,
                         **{"from": src, "from_code": OFFICE_CODES.get(src, "")})
    if src not in OFFICE_IDS:
        return _move_res("nohome", code=code, name=name, label=label)
    if expect_from and src != expect_from:
        return _move_res("moved", code=code, name=name, label=label,
                         **{"from": src, "from_code": OFFICE_CODES.get(src, "")})
    pid = str(doc.get("product_id") or "")
    p = _catalog().get(pid)
    if not p:
        return _move_res("no_item", code=code, name=name, label=label)

    # Количество — то, что несёт код: бутылка 1, код пива 0.5 (на коробке
    # два кода, банки не сканируют).
    qty = float(doc.get("qty") or 1)
    day = str(day or "").strip() or _biz_day()
    at = datetime.now(timezone.utc).isoformat()
    tid = await db.add_stock_transfer(
        {"day": day, "from": src, "to": dst, "product_id": pid,
         "product_name": p.get("name", ""), "qty": qty, "src": "qr", "code": code,
         "by": by, "by_name": str(by_name or "")[:60], "by_kind": by_kind, "at": at,
         **({"move_id": move_id} if move_id else {})})
    if not await db.qr_move(code, src, dst, tid, by, at):
        # Бутылку успели перевезти между чтением и записью — поправку к остатку
        # оставлять нельзя, иначе она уедет дважды.
        await db.delete_stock_transfer(tid)
        return _move_res("busy", code=code, name=name, label=label)
    base_drop()                      # склад видит переезд сразу, не через пересчёт
    log.info(f"[stock] переезд по коду {code}: {src} → {dst} ({pid}) — {by_kind} {by_name}")
    # qty и unit — чтобы счётчик на камере шагал словами склада: у пива
    # полкоробки на код, у бутылки — бутылка.
    return _move_res("ok", code=code, name=p.get("name", "") or name, label=label,
                     transfer_id=tid, bottles=1, qty=qty, unit=_unit(p), to=dst,
                     to_code=OFFICE_CODES.get(dst, ""),
                     **{"from": src, "from_code": OFFICE_CODES.get(src, "")})


async def move_undo_by_code(code: str, only_driver: str = None) -> tuple:
    """Отменить последний переезд бутылки. (status, payload).

    only_driver — имя водителя: отменить можно только переезд, который сделал
    он сам; чужой (и переезд старшего) — «not_yours», бутылка остаётся."""
    d = await db.qr_get(code)
    last = ((d or {}).get("moves") or [])[-1:]
    if not last:
        return 404, {"error": "not_moved"}
    tid = str(last[0].get("transfer") or "")
    if only_driver is not None:
        tr = await db.get_stock_transfer(tid) if tid else None
        if not tr or tr.get("by_kind") != "driver" or (tr.get("by_name") or "") != only_driver:
            return 403, {"error": "not_yours"}
    last = await db.qr_move_undo(code)
    if not last:
        return 404, {"error": "not_moved"}
    if last.get("transfer"):
        await db.delete_stock_transfer(str(last["transfer"]))
    base_drop()
    log.info(f"[stock] переезд отменён {code}: назад на {last.get('from')}")
    return 200, {"ok": True, "code": code, "to": last.get("from") or ""}


def transfer_way(r: dict) -> str:
    """Как сделан переезд — одним словом (владелец, 10 дек 2026: «надо писать у
    каждого перемещения время и как было это перемещение совершено, типо сканом
    star, сканом водителя такого и такого или по решению по ревизии»).

      audit  — по решению по ревизии: излишек «числится на другом районе»
               внесли на район (handle_audit_over);
      move   — по заявке на перемещение (в истории это пары, а не этот список);
      driver — сканом водителя;
      star   — сканом из STAR;
      hand   — числом из STAR, без скана (прежняя форма, с клиента её сняли)."""
    if r.get("audit"):
        return "audit"
    kind = r.get("by_kind") or "owner"
    if kind in ("move", "driver"):
        return kind
    return "star" if (r.get("src") or "") == "qr" else "hand"


def _at_s(v) -> str:
    """Момент строки переезда — строкой ISO, как он и лежит в базе."""
    return v.isoformat() if hasattr(v, "isoformat") else str(v or "")


def group_transfers(rows: list, days: int = 0) -> list:
    """Переезды сканом — одной строкой на позицию.

    Скан пишет строку на каждую бутылку: это правда учёта, но не то, что
    человек хочет читать. Тридцать одинаковых строк «B1 → B3» — это «перевезли
    тридцать бутылок», и показывать надо так. Кто вёз — в ключе группы:
    переезд водителя и переезд старшего той же позиции тем же путём — разные
    строки, у них разные права на отмену. Там же ревизия, по решению которой
    бутылка переехала: её никто не сканировал как переезд, и со сканом того же
    дня она в одну строку не сливается.

    У каждой строки — way (transfer_way) и отрезок at_from … at_to: первая
    бутылка и последняя."""
    groups, out = {}, []
    cat = _catalog()
    for r in rows:
        r["id"] = str(r.pop("_id", ""))
        # Единица позиции — подписи: у пива qty в коробках (код — полкоробки),
        # у остального в бутылках; bottles — число кодов, не количество.
        r["unit"] = _unit(cat.get(r.get("product_id")) or {})
        r.update(r.pop("pair", None) or {})    # сторона, которую строка не двигает (back_by_code)
        r["from_name"] = OFFICE_NAMES.get(r.get("from"), r.get("from"))
        r["to_name"] = OFFICE_NAMES.get(r.get("to"), r.get("to"))
        r["from_code"] = OFFICE_CODES.get(r.get("from"), "")
        r["to_code"] = OFFICE_CODES.get(r.get("to"), "")
        r["by_kind"] = r.get("by_kind") or "owner"
        r["by_name"] = r.get("by_name") or ""
        r.pop("by", None)                      # числовой id наружу не отдаём
        r["way"] = transfer_way(r)
        at = _at_s(r.get("at"))
        r["at_from"] = r["at_to"] = at
        if (r.get("src") or "") != "qr":
            r["ids"] = [r["id"]]
            r["bottles"] = 0
            out.append(r)
            continue
        key = (r.get("day"), r.get("from"), r.get("to"), r.get("product_id"),
               r["by_kind"], r["by_name"], str(r.get("audit") or ""))
        g = groups.get(key)
        if not g:
            g = dict(r, ids=[], codes=[], bottles=0, qty=0.0, id="")
            groups[key] = g
            out.append(g)
        g["ids"].append(r["id"])
        g["codes"].append(str(r.get("code") or ""))
        g["bottles"] += 1
        g["qty"] = round(g["qty"] + float(r.get("qty") or 0), 4)
        if at:
            g["at_from"] = min(g["at_from"] or at, at)
            g["at_to"] = max(g["at_to"], at)
    for g in out:
        if g.get("bottles"):
            g["qty"] = _num(g["qty"])
    if days > 0:
        out.sort(key=lambda g: (str(g.get("day") or ""), str(g.get("at") or "")), reverse=True)
    return out


@require_owner
async def handle_transfer_scan(request):
    """Перевезти одну бутылку по коду с крышки. body: {code, to, day?, as?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = str(body.get("code") or "").strip()
    dst = str(body.get("to") or "").strip()
    if not code:
        return web.json_response({"error": "no_code"}, status=400, headers=CORS_HEADERS)
    if dst not in OFFICE_IDS:
        return web.json_response({"error": "bad_districts"}, status=400, headers=CORS_HEADERS)
    res = await move_by_code(code, dst, request["owner_id"],
                             str(body.get("as") or "").strip(), "owner",
                             str(body.get("day") or ""))
    return web.json_response(res, headers=CORS_HEADERS)


@require_owner
async def handle_transfer_scan_undo(request):
    """Отменить последний переезд бутылки. body: {code}

    Рука быстрее головы: не ту бутылку поднесли к камере — и это должно
    отменяться там же, где случилось, а не поиском строки в списке. Старший
    отменяет любой переезд — и свой, и водительский."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = str(body.get("code") or "").strip()
    if not code:
        return web.json_response({"error": "no_code"}, status=400, headers=CORS_HEADERS)
    st, payload = await move_undo_by_code(code)
    return web.json_response(payload, status=st, headers=CORS_HEADERS)


@require_owner
async def handle_transfer_delete(request):
    """Убрать перемещение, введённое по ошибке.

    У переезда сканом две записи — поправка к остатку и офис бутылки в
    реестре. Убирать одну и оставлять другую нельзя: бутылка так и осталась бы
    числиться на новом месте, а ожидаемый остаток вернулся бы к старому."""
    tid = (request.match_info.get("tid") or "").strip()
    doc = await db.get_stock_transfer(tid) or {}
    if (doc.get("src") or "") == "qr" and doc.get("code"):
        await db.qr_move_undo(str(doc["code"]), tid)
    ok = await db.delete_stock_transfer(tid)
    if ok:
        base_drop()
    return web.json_response({"ok": ok}, status=200 if ok else 404, headers=CORS_HEADERS)


@require_owner
async def handle_transfers(request):
    """Что сегодня перевозили. Переезды сканом — одной строкой на позицию.

    Скан пишет строку на каждую бутылку: это правда учёта, но не то, что
    человек хочет читать. Тридцать одинаковых строк «B1 → B3» — это «перевезли
    тридцать бутылок», и показывать надо так."""
    day = (request.query.get("day") or "").strip() or _biz_day()
    # История: ?days=N отдаёт последние N дней, сгруппированные так же, но с
    # днём в ключе группы — переезд вторника и переезд среды не сливаются.
    try:
        days = int(request.query.get("days") or 0)
    except ValueError:
        days = 0
    if days > 0:
        since = (datetime.strptime(_biz_day(), "%Y-%m-%d") - timedelta(days=days - 1))
        rows = await db.get_stock_transfers_since(since.strftime("%Y-%m-%d"))
    else:
        rows = await db.get_stock_transfers(day)
    out = group_transfers(rows, days)
    return web.json_response({"day": day, "days": days, "transfers": out},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ── заявка ───────────────────────────────────────────────────────────────────
_BASE = {"key": None, "at": 0.0, "data": None}
BASE_TTL = 60          # секунд
# Склад на начало прошедших смен: день → (когда посчитали, основа). Прошлое
# меняется редко — пересчётом или приёмкой задним числом, — а они и так
# сбрасывают кэш через base_drop.
_BASE_AT: dict = {}
BASE_AT_TTL = 300


def base_drop():
    """Забыть основу заявки: пересчитали склад или приняли товар."""
    _BASE["key"] = None
    _BASE_AT.clear()


# Принятое без сканирования и остаток района, закрытого с разрешения старшего,
# на склад НЕ идут (владелец, 12 ноя 2026: «на склад зачислять можно только
# бутылки, которые уже отсканировали и приёмку завершили. Например, если
# приняли без сканирования — эти бутылки не зачислять на склад»). С 17 сен по
# 12 ноя здесь стояли _noscan_after / _noscan_at: need − got открытых задач с
# noscan_at после пересчёта и остаток закрытых с unscanned_at прибавлялись к
# остатку как «товар на полке без кодов» — и 12 ноя 2026 у B2 все 195 единиц
# числились с минуты «принять без сканирования», а у B5 неотсканированная
# бутылка легла на остаток в минуту разрешения. Теперь бутылка попадает в
# остаток только кодом приёмки (db.intake_since, src intake); принятое и ещё
# не внесённое кодами горит как «QR код не внесён» (supply_routes.nocode_qty:
# заявка, чек-лист, «Внести / удалить товар»).
#
# Ревизия снимок склада строит из того, что числится, и из сканов камеры —
# значит, и в снимке такого товара нет: в «числится» он не входит, а камера
# без кода его не видит. Его код — приход, когда бы район ни пересчитали.
# С 12 по 16 ноя здесь стояло обратное («пересчёт бутылки на полке видит сам —
# и их коды заводятся как cover»): правило осталось от времени, когда товар
# без кодов числился и ревизия уносила его в снимок. Коробка Heineken, B5:
# остаток приёмки 11 ноя, ревизия района кончилась 15 ноя в 13:59, коробку
# внесли в 14:06 — код лёг cover, и на склад она не встала (числилось 6,5
# при 7,5 на полке). Старое правило верно только для пересчёта, сделанного
# ДО этой минуты, — count_holds_nocode.
NOCODE_OFF_AT = datetime(2026, 11, 12, 11, 3, 57, tzinfo=timezone.utc)   # деплой deb2c98


async def count_holds_nocode(oid: str, moment) -> bool:
    """Лежит ли в снимке склада района товар без кодов, принятый в момент
    moment (отметка «без сканирования» или разрешение закрыть с остатком).

    Да — только если район пересчитали после этого момента и до NOCODE_OFF_AT:
    тогда товар без кодов числился, ревизия унесла его в снимок, и каждый
    следующий снимок несёт его дальше как бутылку без кода. Код к такой
    бутылке остаток не растит (src cover), в «QR код не внесён» с приёмки она
    не идёт — она в долге реестра. Во всех остальных случаях товара в снимке
    нет: код — приход."""
    m = _aware(moment)
    if m is None or m >= NOCODE_OFF_AT:
        return False
    for c in await db.get_stock_counts_recent(oid, before_day="2026-11-13"):
        at = _dt_of(c.get("counted_at") or "")
        if at is not None and m <= at < NOCODE_OFF_AT:
            return True
    return False


def _task_miss(task: dict, pid, until=None) -> float:
    """Недовоз по позиции, который старший подтвердил (tasks.<район>.miss).
    until — склад на прошедший момент: решение, принятое позже, тогда ещё не
    действовало."""
    try:
        v = float(((task or {}).get("miss") or {}).get(pid) or 0)
    except (TypeError, ValueError):
        v = 0.0
    if v and until is not None:
        at = _aware(((task or {}).get("short") or {}).get("decided_at"))
        if at is not None and at > until:
            v = 0.0
    # «Нет в наличии» на другой базе — тоже не привезли.
    try:
        v += float(((task or {}).get("na") or {}).get(pid) or 0)
    except (TypeError, ValueError):
        pass
    return max(0.0, v)


def _aware(v):
    """Момент из задачи поставки: datetime из монги (бывает без пояса — это
    UTC) или строка. Ничего — None."""
    if not v:
        return None
    d = v if hasattr(v, "tzinfo") else _dt_of(str(v))
    if d is not None and d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    return d


async def _moved_after(counts: dict, since: dict, until: datetime | None = None, skip=()) -> dict:
    """{район: {позиция: [(момент, ±единиц), …]}} — переезды после пересчёта.
    skip — номера переездов, которые не в счёт (ревизия, _audit_void).

    Переезд после пересчёта района двигает его остаток: минус у отдающего,
    плюс у принимающего, ровно в момент переезда. Переезд до пересчёта в
    остатке уже есть — его не трогаем. Отдельно — задним числом: переезд,
    записанный сегодня за день раньше пересчёта, тоже уже в остатке (район
    считали позже, чем он случился), и по дню он отсеивается.

    Район без пересчёта: принять может (бутылка приехала — её видно, как и
    внесённую руками), отдать — нечего, у него нет остатка."""
    live = [s for s in since.values() if s]
    if not live:
        return {}
    first = min(live).astimezone(timezone.utc).isoformat()
    out = {}
    for m in await db.stock_transfers_after(first):
        pid = m.get("product_id")
        try:
            q = float(m.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        at = _dt_of(m.get("at") or "")
        if not pid or not q or not at:
            continue
        if until is not None and at > until:
            continue                    # склад на прошедший момент: переезд позже
        if skip and str(m.get("_id") or "") in skip:
            continue
        day = str(m.get("day") or "")
        for oid, sign in ((m.get("from"), -1.0), (m.get("to"), 1.0)):
            if oid not in OFFICE_IDS:
                continue
            edge = since.get(oid)
            if edge:
                if at <= edge or (day and day < _day_of((counts.get(oid) or {}).get("day"))):
                    continue
            elif sign < 0:
                continue
            # Излишек ревизии, внесённый на район: у отдающего бутылки в
            # остатке может уже не быть — его пересчитали без неё.
            if sign < 0 and m.get("audit") and await _left_before_count(m, oid, counts.get(oid)):
                continue
            out.setdefault(oid, {}).setdefault(pid, []).append((at, sign * q))
    return out


def _code_home(d: dict) -> tuple:
    """(с какого момента код числится, на каком районе встал, его переезды с
    тех пор). Код убирали и внесли заново (db.qr_readd) — с возврата: до него
    бутылки на складе не было, и прежние переезды уже не про неё."""
    d = d or {}
    moves = d.get("moves") or []
    снова = _aware(d.get("re_at"))
    if снова:
        moves = [m for m in moves if (_aware(m.get("at")) or снова) > снова]
        return снова, (moves[0].get("from") if moves else d.get("district")) or "", moves
    home = d.get("origin") or (moves[0].get("from") if moves else d.get("district")) or ""
    return _aware(d.get("at")), home, moves


async def _left_before_count(m: dict, src: str, cnt: dict | None) -> bool:
    """Переезд излишка ревизии («Внести на район», поле audit): бутылки в
    остатке района-отдающего src уже нет — вычитать её второй раз нельзя.

    Бутылку с кодом района src нашла камера другого района. Когда она уехала
    на самом деле, не знает никто: переезд записан датой той ревизии. Если
    район src после её отъезда пересчитали сканом, его снимок уже без неё —
    камера её не видела, и она вышла там недостачей. Переезд, датированный
    позже такого снимка, вычитал её из остатка второй раз (B4, 28 ноя 2026:
    Don Julio 1942 и Clase Azul — недостача B4 9 ноя, найдены ревизией B3
    19 ноя; после «Внести на район» B4 числил по одной бутылке вместо двух).

    В остатке района бутылка есть, если камера его пересчёта её видела или
    если она встала на район уже после пересчёта (приёмка, внесли руками,
    приехала переездом) — тогда вычитаем, как раньше. Пересчёт по листу, без
    камеры, про отдельную бутылку ничего не знает — тоже как раньше."""
    cnt = cnt or {}
    code, snap_day = str(m.get("code") or ""), str(cnt.get("day") or "")
    edge = _dt_of(str(cnt.get("counted_at") or ""))
    if not code or not snap_day or not edge or not cnt.get("audit_finished_at"):
        return False
    try:
        if await db.audit_scan_seen(src, snap_day, code):
            return False
        d = await db.qr_get(code) or {}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] переезд излишка {code}: реестр не прочитан: {e}")
        return False
    born, home, moves = _code_home(d)
    if home == src and born and born > edge:
        return False                                 # встала на район после пересчёта
    tid = str(m.get("_id") or "")
    for mv in moves:
        if (mv.get("to") or "") != src or str(mv.get("transfer") or "") == tid:
            continue
        mat = _aware(mv.get("at"))
        if mat and mat > edge:
            return False                             # приехала после пересчёта
    return True


# ── удалили и внесли заново ─────────────────────────────────────────────────
# Владелец, 20 дек 2026: «а сейчас почему удалить qr код бутылки не списывает
# бутылку со склада???!!!» — и следом: «а внести товар добавлял на склад, все
# как и должно быть». Правило: «Удалить товар» снимает бутылку со склада района
# в минуту удаления, «Внести товар» ставит её на склад — тем названием и в тот
# район, куда внесли. До 20 дек было наоборот (19 сен, 6 окт): убранный код
# бутылку не снимал — «она остаётся без кода», — а новый код рядом с убранным
# считался переклеенным стикером и не прибавлял. Перепутанные на приёмке
# бутылки при новом правиле тоже сходятся: −1 старым названием, +1 верным.
#
# Снимается только то, что на складе есть. Реестр не знает, какая бутылка
# продана: её код так и стоит активным, и бутылки, которой нет в снимке
# ревизии, нет и в остатке — удалять оттуда нечего, иначе минус лёг бы на
# другую, стоящую на полке. Числится ли бутылка — решает пересчёт района, от
# которого считается склад (_life_book, _life_held).
def _count_eye(c: dict | None) -> dict:
    """Пересчёт района глазами _life_held: день, момент снимка S, когда ревизию
    завершили F (у пересчёта листом нет) и когда начали."""
    c = c or {}
    return {"day": str(c.get("day") or ""), "S": _dt_of(c.get("counted_at") or ""),
            "F": _dt_of(str(c.get("audit_finished_at") or "")),
            "started": _dt_of(str(c.get("audit_started_at") or "")),
            "wait": {str(w) for w in (c.get("wo_wait") or {})}, "spans": None}


async def _life_book(lives: dict, counts: dict) -> dict:
    """Разложить жизни кодов (db.qr_lives) по складу от пересчётов counts
    ({район: пересчёт}). В каждую жизнь кладёт:
      in  — сколько единиц она прибавила своему району (home) в момент start;
      out — {район: единиц}, сколько сняло удаление в момент end.
    Событие старше пересчёта района ничего не двигает: оно уже в снимке.
    Снимает удаление столько, сколько бутылка в остатке занимает: приход — с
    чем пришла (qty: старый код пива — целая коробка), снимок и переезд — её
    саму (unit)."""
    if not lives:
        return lives
    eyes = {o: _count_eye(counts.get(o)) for o in OFFICE_IDS}
    codes = list(lives)
    scans = await db.audit_scans_at([(o, e["day"], c) for o, e in eyes.items()
                                     if e["S"] and e["F"] for c in codes])
    wos = await db.writeoffs_of_codes(codes)
    for code, chain in lives.items():
        prev = None
        for L in chain:
            S = (eyes.get(L["home"]) or {}).get("S")
            L["in"], L["out"] = 0.0, {}
            # Пересчёта не было — внесённое руками видно и без него, приёмка
            # нет (как и у кодов, которые не трогали: _base_calc).
            if L["home"] in eyes and not L["found"] and (S is None or L["start"] > S):
                if not L["back"]:
                    if L["src"] == "new" or (L["src"] == "intake" and S):
                        L["in"] = L["qty"]
                elif L["re_src"] != "cover" or (prev and prev["out"].get(L["home"])):
                    # Кодом к посчитанной бутылке («QR код не внесён») вернули
                    # ту, что удаление только что сняло, — она снова на складе.
                    L["in"] = L["qty"]
            if L["end"]:
                for o, e in eyes.items():
                    if await _life_held(L, o, e, scans.get((o, e["day"], code)), wos.get(code) or ()):
                        L["out"][o] = (L["in"] if o == L["home"] else 0) or L["unit"]
            prev = L
    return lives


async def _life_held(L: dict, o: str, e: dict, scan: dict | None, wos) -> bool:
    """Была ли бутылка в остатке района o, когда её код убрали (L["end"]).

    e — пересчёт района: S — его момент (последний скан), F — когда ревизию
    завершили (у пересчёта листом нет), started — когда начали; scan — что
    камера той ревизии видела по этому коду; wos — списания бутылки сканом."""
    S, F, end = e["S"], e["F"], L["end"]
    # Списание сканом согласовали уже после удаления — бутылку снимает оно.
    if any(w["counted"] and w["decided"] and w["decided"] >= end
           and (not L["next"] or w["decided"] < L["next"]) for w in wos):
        return False
    видела = bool(F and scan and scan["pid"])
    if L["was"] in ("written", "sold"):
        # Со склада её уже сняло списание. Снова в остатке она, только если
        # ревизия после него увидела бутылку на полке (вердикт written / sold).
        return bool(видела and scan["verdict"] in ("written", "sold") and end > F)
    if o != L["at_end"]:
        # Чужая бутылка в снимке: ревизия района видела здесь код, который
        # числится на другом, и «Внести на район» не нажали (_audit_held).
        return bool(видела and scan["verdict"] == "other" and scan["at"] and scan["at"] >= L["start"]
                    and end > F and not any(m["from"] == o and m["at"] and m["at"] > S for m in L["moves"]))
    last = next((m for m in L["moves"][-1:] if m["to"] == o), None)
    if S is None:
        return bool(last or L["in"])                 # не считали: только внесённое и привезённое
    if end <= S:
        return False                                 # пересчитали уже без неё
    приехала = bool(last and last["at"] and last["at"] > S)
    if L["found"] and L["found"].get("district") == o:
        # Наклейка на ревизии: бутылка — в снимке той ревизии, с её завершения.
        её = str(L["found"].get("day") or "")
        if её > e["day"]:
            return False                             # ревизия ещё идёт
        if её == e["day"]:
            return F is None or end > F
    if приехала or L["start"] > S:
        return True                                  # встала на район после пересчёта
    if F is None:
        return True                                  # пересчёт листом: бутылка в его числе
    if end <= F:
        return False                                 # снимок записан уже без неё (_audit_recode)
    if видела:
        return True
    # Камера не видела, а в снимке она есть: встала на район, пока его
    # считали (_audit_drift), или её списание ждало решения (wo_wait).
    встала = last["at"] if last and last["at"] else L["start"]
    if e["started"] and встала > e["started"]:
        if e["spans"] is None:
            e["spans"] = await db.audit_scan_spans(o, e["day"])
        sp = e["spans"].get(L["pid"])
        if встала > (sp[0] if sp else e["started"]):
            return True
    return any(w["wid"] in e["wait"] for w in wos)


def _lives_until(lives: dict, until: datetime) -> dict:
    """Жизни кодов, какими они были к моменту until: внесённого позже ещё нет,
    убранное позже ещё стоит."""
    out = {}
    for code, chain in lives.items():
        ряд = [{**L, "end": None, "was": ""} if L["end"] and L["end"] > until else dict(L)
               for L in chain if L["start"] <= until]
        if ряд:
            out[code] = ряд
    return out


async def counted_since(district: str, at) -> bool:
    """Записали ли снимок района после момента at. Тогда сделанное в тот момент
    уже в снимке, и отмена — это обратное действие сейчас, а не «как не было»."""
    cnt = await db.get_last_stock_count(district, before_day=None) or {}
    записан = _dt_of(str(cnt.get("audit_finished_at") or "")) or _dt_of(str(cnt.get("counted_at") or ""))
    at = _aware(at)
    return bool(записан and at and записан > at)


async def on_stock(district: str, pid: str):
    """Остаток одной позиции района прямо сейчас, мимо минутного кэша: так его
    покажет склад. None — район не наш или остаток не посчитался."""
    if district not in OFFICE_IDS or not pid:
        return None
    try:
        base = await _base_calc(_biz_day(), only=(district,), norms=False)
        return _num((base[district]["have_exact"] or {}).get(pid) or 0)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] остаток {district}/{pid} не посчитан: {e}")
        return None


async def on_stock_many(district: str, pids, skip=(), until: datetime | None = None) -> dict | None:
    """Остатки нескольких позиций района одним расчётом — те же числа, что у
    on_stock. Смена наименования (qr_routes.handle_relabel) показывает сразу
    две позиции, до и после: считать склад четыре раза незачем. None — район
    не наш или остаток не посчитался. skip — номера переездов, без которых
    считать: сколько было бы, не будь их (_back_sold); until — на прошедший
    момент."""
    if district not in OFFICE_IDS:
        return None
    try:
        base = await _base_calc(_biz_day(), until, only=(district,), norms=False, skip=skip)
        have = base[district]["have_exact"] or {}
        return {pid: _num(have.get(pid) or 0) for pid in pids if pid}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] остатки {district}/{list(pids)} не посчитаны: {e}")
        return None


# ── снятое перемещение: бутылки — обратно отдающему ─────────────────────────
# Бутылка уезжает с отдающего района в минуту его скана, поэтому снять начатое
# перемещение — это ещё и вернуть отсканированное. 8 и 31 дек 2026 это делали
# скриптом на сервере: задача снималась, а бутылки оставались за получателем, и
# новая заявка их не принимала — «уже отдали».
async def back_plan(pairs: list, dst: str, mid: str) -> dict:
    """Что будет с бутылками, которые по заявке mid отдали району dst, если её
    снять. pairs — [(откуда, код)], ответ — {(откуда, код): {…}}.

    why — почему бутылка не вернётся ('' — вернётся):
      home    — она уже у отдающего или этим же снятием вернулась к нему
                раньше (back_of): куда её увезли потом, не важно;
      gone    — кода в реестре больше нет;
      written — списана, или списание ждёт решения;
      moved   — увезли дальше (at — где она) или отдали заново, уже не этой
                заявкой;
      sold    — продана с полки получателя (_back_sold).
    plus / minus — нужны ли приход отдающему и расход получателю (_back_sides)."""
    docs = await db.qr_get_all(c for _, c in pairs)
    last = {c: (d.get("moves") or [{}])[-1] or {} for c, d in docs.items()}
    книга = await db.stock_transfers_by_ids({str(m["transfer"]) for d in docs.values()
                                             for m in d.get("moves") or [] if m.get("transfer")})
    ждут = ({c for c, ws in (await db.writeoffs_of_codes(docs)).items() if any(w["pending"] for w in ws)}
            | {e["code"] for e in await db.guard_pending_codes()}) if docs else set()
    cat, out = _catalog(), {}
    for src, code in pairs:
        d, m = docs.get(code) or {}, last.get(code) or {}
        st, at = (d.get("status") or "active").strip(), (d.get("district") or "").strip()
        row = книга.get(str(m.get("transfer") or "")) or {}
        # Последний переезд бутылки — тот самый: отдача по этой заявке и этой
        # парой. У сканов, сделанных до 31 дек 2026, номера заявки в книге нет.
        наш = (m.get("from") == src and m.get("to") == dst and not row.get("move_back")
               and (not row or (row.get("by_kind") == "move" and (row.get("move_id") or mid) == mid)))
        why = ("gone" if not d else "home" if at == src or d.get("back_of") == f"{mid}/{dst}"
               else "gone" if st == "deleted"
               else "written" if st != "active" or code in ждут
               else "moved" if at != dst or not наш else "")
        p = cat.get(d.get("product_id")) or {}
        out[(src, code)] = {"why": why, "at": at, "pid": d.get("product_id") or "",
                            "name": p.get("name") or d.get("product_name") or "", "unit": _unit(p),
                            "qty": float(d.get("qty") or 1), "tid": str(m.get("transfer") or ""),
                            "row": row, "plus": False, "minus": False, "sync": [], "has": ""}
    едут = {k: v for k, v in out.items() if not v["why"]}
    if едут:
        # Вернувшиеся по этой же заявке расходом сейчас: возврат идёт проходами,
        # а оборванный доделывают. Из счёта проданного они не выпадают — они и
        # были целы, — иначе вместо них «уцелела» бы проданная.
        уже = []
        for (_, code), v in out.items():
            moves = (docs.get(code) or {}).get("moves") or []
            for туда, m in zip(moves, moves[1:]):
                r, t = книга.get(str(m.get("transfer") or "")) or {}, _aware(туда.get("at"))
                if r.get("move_back") and r.get("move_id") == mid and r.get("from") == dst:
                    уже.append({**v, "t": t, "tid": str(туда.get("transfer") or ""), "has": "count",
                                "row": книга.get(str(туда.get("transfer") or "")) or {},
                                "again": bool(t and (_aware(docs[code].get("re_at")) or t) > t)})
        await _back_sold(list(едут.values()), dst, await _back_sides(едут, docs, dst), уже)
    return out


async def _back_sold(rows: list, dst: str, S: datetime | None, уже=()) -> None:
    """Проданное с полки получателя не возвращается. Какую именно бутылку
    продали, реестр не знает — известно только сколько: из отданных ранними
    сканами столько и остаётся (why = sold).

    Сколько цело, видно по складу: остаток с этими переездами минус остаток
    без них. Просто остатка мало: завезли после продажи ещё — и он снова больше
    отданного. S — пересчёт получателя; бутылка у него стоит (has):
      row   — своим переездом;
      count — в снимке: цело не больше, чем осталось от снимка;
      miss  — пересчитали уже без неё. Продали её до пересчёта или она не
              доехала — говорит склад в минуту перед ним.
    уже — вернувшиеся раньше (back_plan): из снимка, проданы не они."""
    стоят = [v for v in rows if v["has"] in ("row", "count")]
    можно: dict = {}
    if стоят:
        pids, свои = {v["pid"] for v in стоят}, {v["tid"] for v in стоят if v["has"] == "row"}
        есть = await on_stock_many(dst, pids)
        без = await on_stock_many(dst, pids, skip=свои) if свои else есть
        if есть is None or без is None:
            return                                   # склад не посчитался — судить не по чему
        for pid in pids:
            можно[(pid, "row")], можно[(pid, "count")] = есть[pid] - без[pid], без[pid]
    мимо = [v for v in rows if v["has"] == "miss"]
    if мимо:
        до = S - timedelta(microseconds=1)
        S0 = _dt_of((await _count_at(dst, до) or {}).get("counted_at") or "")
        те = [v for v in [*rows, *уже] if v["has"] in ("miss", "count") and not v["again"]
              and S0 and v["t"] and S0 < v["t"] <= S and v["row"].get("to") == dst]
        мимо = [v for v in те if v["has"] == "miss"]     # раньше прошлого пересчёта — уже не узнать
        pids = {v["pid"] for v in мимо}
        есть = await on_stock_many(dst, pids, until=до) if мимо else {}
        без = await on_stock_many(dst, pids, skip={v["tid"] for v in те}, until=до) if мимо else {}
        if есть is None or без is None:
            return
        for pid in pids:
            можно[(pid, "miss")] = есть[pid] - без[pid] - sum(
                v["qty"] for v in те if v["pid"] == pid and v["has"] == "count")
    for v in reversed(стоят + мимо):
        k = (v["pid"], v["has"])
        if можно[k] + 1e-9 >= v["qty"]:
            можно[k] -= v["qty"]
        else:
            v.update(why="sold", plus=False, minus=False, sync=[])


async def _back_sides(rows: dict, docs: dict, dst: str) -> datetime | None:
    """Как вернуть бутылку на склад — решается у каждого района отдельно.

    Район после переезда не пересчитывали — его сторону просто вычёркиваем:
    остаток станет таким, будто бутылка никуда не ездила. Пересчитали —
    вычёркивать задним числом нечего, снимок записан уже после переезда, и
    дело решает, есть ли бутылка в снимке (_life_held):
      у отдающего есть — лежала отложенной, камера её видела: остаток верный;
                   нет — нужен приход сейчас (plus);
      у получателя есть — нужен расход сейчас (minus);
                    нет — вычитать нечего, минус лёг бы на другую бутылку.
    Ревизия ещё идёт — судит её камера: снимок запишут по ней. У отдающего не
    видела — приход сейчас: вычеркнули бы, и вернувшаяся после счёта бутылка
    вышла бы недостачей. Видела — с полки она не уходила, а скан «числится на
    другом районе» снова становится своим (sync). У получателя видела — расход
    сейчас, иначе бутылка осталась бы в его снимке.
    Код с тех пор убрали и внесли заново — это уже другая жизнь бутылки, и
    прежний переезд не её: едет обратно целиком.

    has — чем бутылка стоит в остатке получателя: своим переездом (row),
    пересчётом (count) или пересчитали без неё (miss); '' — его не считали ни
    разу. Ответ — момент его последнего пересчёта."""
    районы = {dst} | {src for src, _ in rows}
    глаз = {o: _count_eye(await db.get_last_stock_count(o, before_day=None)) for o in районы}
    идут: dict = {}
    for a in await db.audits_open():
        if a.get("district") in районы:
            идут.setdefault(a["district"], []).append(str(a.get("day") or ""))
    сканы = await db.audit_scans_at({(o, day, code) for src, code in rows for o in (src, dst)
                                     for day in [глаз[o]["day"], *идут.get(o, ())] if day})
    now = datetime.now(timezone.utc)
    for (src, code), v in rows.items():
        d = docs[code]
        t, снова = _aware((d.get("moves") or [{}])[-1].get("at")), _aware(d.get("re_at"))
        v.update(t=t, again=bool(снова and t and снова > t))
        if v["again"]:
            v.update(plus=True, minus=True, has="count")
            continue
        L = {**db._qr_life(code, d, None), "end": now, "in": 0.0}
        # Пересчитывали ли район после переезда, стоит ли бутылка в снимке и в
        # каких идущих ревизиях её видела камера.
        снят, держит, видели = {}, {}, {}
        for o in (src, dst):
            S = глаз[o]["S"]
            снят[o] = bool(t and S and t <= S)
            держит[o] = снят[o] and await _life_held(L, o, глаз[o], сканы.get((o, глаз[o]["day"], code)), ())
            видели[o] = [day for day in идут.get(o, ()) if (сканы.get((o, day, code)) or {}).get("pid")]
        v["plus"] = (снят[src] and not держит[src]) or bool(идут.get(src) and not видели[src])
        v["minus"] = держит[dst] or bool(видели[dst])
        v["sync"] = [] if v["plus"] else видели[src]
        # Без единого пересчёта продаж по складу не видно — судить не о чем.
        v["has"] = ("count" if держит[dst] else "miss" if снят[dst] else
                    "row" if глаз[dst]["S"] and v["row"].get("to") == dst else "")
    return глаз[dst]["S"]


async def back_by_code(code: str, src: str, dst: str, v: dict, by, by_name: str, mid: str) -> bool:
    """Вернуть одну бутылку снятой заявки mid: с района dst отдающему src.
    v — что про неё решил back_plan. False — бутылка с тех пор ушла (её
    списали, увезли, вернул кто-то другой) или не удалилась строка книги:
    книгу к реестру приведёт back_tidy."""
    row, обе = v["row"], v["plus"] and v["minus"]
    if not v["plus"] and not v["minus"]:
        if not await db.qr_move_undo(code, v["tid"], back_of=f"{mid}/{dst}"):
            return False
        if row and not await db.delete_stock_transfer(v["tid"]):
            return False
    else:
        # Сейчас двигается только одна сторона — другую вычёркиваем из прежнего
        # переезда. В обеих строках она пустая, а откуда и куда — в pair.
        гасим = "" if обе or not row else "to" if v["plus"] else "from"
        if гасим:
            await db.stock_transfer_mark(v["tid"], {гасим: "", "pair": {"from": src, "to": dst}, "move_id": mid})
        at = datetime.now(timezone.utc).isoformat()
        tid = await db.add_stock_transfer(
            {"day": _biz_day(), "from": dst if v["minus"] else "", "to": src if v["plus"] else "",
             "product_id": v["pid"], "product_name": v["name"], "qty": v["qty"], "src": "qr",
             "code": code, "by": by, "by_name": str(by_name or "")[:60], "by_kind": "move",
             "at": at, "move_id": mid, "move_back": True,
             **({} if обе else {"pair": {"from": dst, "to": src}})})
        if not await db.qr_move(code, dst, src, tid, by, at, back_of=f"{mid}/{dst}"):
            return False
    for day in v["sync"]:
        await db.audit_scan_update(src, day, code, _scan_fields(await db.qr_get(code), src))
    return True


async def back_tidy(mid: str, dst: str) -> int:
    """Привести книгу по снятой задаче района dst к реестру — прежде чем
    возвращать (или довозвращать): запись могла оборваться между ними. Строка,
    которой реестр не знает, остаток двигает, а бутылка по ней не ездила —
    убираем. Сторону погасили (back_by_code), а обратно бутылка так и не
    поехала — возвращаем сторону на место."""
    # Туда — строка на район dst, обратно — с него. У других районов заявки
    # сканируют и сейчас: их строку, которую реестр ещё не догнал, не трогаем.
    свои = [r for r in await db.stock_transfers_of_move(mid) if r.get("code")
            and {**r, **(r.get("pair") or {})}.get("from" if r.get("move_back") else "to") == dst]
    docs, n = await db.qr_get_all({r["code"] for r in свои}), 0
    for r in свои:
        if r["code"] not in docs:
            continue                                 # записи о бутылке больше нет — судить не по чему
        ездила = {str(m.get("transfer") or "") for m in docs[r["code"]].get("moves") or []}
        if str(r["_id"]) not in ездила:
            n += bool(await db.delete_stock_transfer(str(r["_id"])))
        elif r.get("pair") and not r.get("move_back") and not any(
                b.get("move_back") and b["code"] == r["code"] and str(b["_id"]) in ездила for b in свои):
            n += bool(await db.stock_transfer_mark(str(r["_id"]), {**r["pair"], "pair": None}))
    if n:
        base_drop()
        log.warning(f"[stock] {mid}/{dst}: строк книги приведено к реестру: {n}")
    return n


async def _lives_now(since=None, codes=None) -> dict:
    """Жизни кодов от нынешних пересчётов районов (_life_book)."""
    lives = await db.qr_lives(since, codes)
    if not lives:
        return {}
    return await _life_book(lives, {o: await db.get_last_stock_count(o, before_day=None)
                                    for o in OFFICE_IDS})


async def _sold_after(since: dict, until: datetime | None = None) -> dict:
    """{район: {позиция: [(момент, продано в учётных единицах), …]}} после его
    пересчёта, по времени. Район — тот, с чьей полки уехал товар
    (_stock_office), а не район адреса заказа.

    Не суммой, а событиями: продажа списывает то, что лежало на полке в её
    момент, и бутылке, внесённой позже, не достаётся — см. _district_base.

    Читаем один раз от самого старого пересчёта и уже в памяти отсекаем по
    каждому району свой момент: пересчёты у всех разные, а пять выборок вместо
    одной — это пять раз по мегабайту на тарифе, где скорость режется объёмом."""
    live = [s for s in since.values() if s]
    if not live:
        return {}
    first = min(live).astimezone(timezone.utc).isoformat().replace("+00:00", "")
    orders = await db.sold_since(first)
    cat = _catalog()
    out = {}
    for o in orders:
        oid = _stock_office(o)
        edge = since.get(oid)
        if not edge:
            continue
        # Момент продажи — доставка: до неё бутылка стоит на полке и в
        # пересчёт попадает; «вернули в доставку» снимает статус — и она
        # возвращается на склад сама, «доставлен» снова — снова списывается.
        ts = _dt_of(o.get("delivered_at") or o.get("timestamp") or "")
        if not ts or ts <= edge or (until is not None and ts > until):
            continue
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if not pid or not q:
                continue
            out.setdefault(oid, {}).setdefault(pid, []).append((ts, q))
    for rows in out.values():
        for ev in rows.values():
            ev.sort(key=lambda e: e[0])
    return out


async def _district_base(day: str) -> dict:
    """Остатки, приход и продажи после пересчёта, норма — по каждому району.

    Это вся тяжесть заявки: пять чтений склада, пять по приходу и расчёт нормы
    по восьми неделям продаж. От ручных правок ничего из этого не зависит, а
    правку жмут по одному нажатию на клетку — и раньше каждое такое нажатие
    пересчитывало всю заявку с нуля. Держим минуту: пересчёт склада и приёмка
    сбрасывают кэш сами, а больше основе меняться неоткуда."""
    import time as _t
    # Метка доставок: продали — цифра склада меняется сразу, а не через
    # минуту (владелец, 16 сен 2026: «после каждого проданного заказа в
    # складе должна быть только актуальная цифра»). Один дешёвый запрос
    # вместо пересчёта; ловит и доставки из бота оператора — другого процесса.
    try:
        stamp = await db.delivered_stamp(
            (datetime.now(timezone.utc) - timedelta(days=3)).isoformat().replace("+00:00", ""))
    except Exception as e:                           # noqa: BLE001
        log.debug(f"[stock] метка доставок: {e}")
        stamp = None
    if (_BASE["key"] == day and _t.monotonic() - _BASE["at"] < BASE_TTL
            and (stamp is None or stamp == _BASE.get("stamp"))):
        return _BASE["data"]
    out = await _base_calc(day)
    _BASE.update(key=day, at=_t.monotonic(), data=out, stamp=stamp)
    return out


async def _count_at(oid: str, until: datetime) -> dict | None:
    """Пересчёт района, от которого считался склад в момент until: из тех, что
    к тому моменту уже сделали, — свежий по дню, как у живого остатка."""
    for c in await db.get_stock_counts_recent(oid, limit=40):
        at = _dt_of(c.get("counted_at") or "")
        if at is not None and at <= until:
            return c
    return None


async def stock_at(day: str) -> dict:
    """Склад каждого района на начало смены дня day (10:00 Дубай).

    Владелец, 21 сен 2026: «какой толк там от сегодня, вчера, если остаток
    остаётся таким же… очень важно листать и видеть, какой остаток по районам
    был вчера в начале смены». Полоса дня на складе двигала только норму, а
    остаток всегда был сегодняшний.

    Считаем тем же расчётом, что живой остаток, а не откатом от сегодняшнего:
    пересчёт, сделанный до этого момента, плюс приход, минус продажи,
    списания и переезды — только те, что случились до него. Откат назад от
    сегодняшней цифры врал бы там, где продажа упиралась в ноль полки, и не
    знал бы, что пересчёт после того утра всё перечеркнул."""
    import time as _t
    from bizday import day_start
    hit = _BASE_AT.get(day)
    if hit and _t.monotonic() - hit[0] < BASE_AT_TTL:
        return hit[1]
    out = await _base_calc(day, until=day_start(day).astimezone(timezone.utc))
    if len(_BASE_AT) > 40:
        _BASE_AT.clear()
    _BASE_AT[day] = (_t.monotonic(), out)
    return out


async def _base_calc(day: str, until: datetime | None = None, only=None, norms: bool = True,
                     skip=()) -> dict:
    """Основа склада по районам. until — на прошедший момент: пересчёт и все
    события берутся только те, что были к нему; норма тогда не нужна и не
    считается. Без until — сейчас, для заявки и живой цифры склада. only —
    только эти районы, norms=False — без нормы: остаток одной точки, когда
    нужен он один (qr_routes.handle_drop). skip — номера переездов не в счёт."""
    cat = _catalog()
    offices = [o for o in OFFICE_IDS if only is None or o in only]
    # Пересчёт — снимок на момент времени. Пока его не повторили, честный
    # остаток = снимок + приход − продажи. Оба слагаемых обязательны и по
    # одной причине: без прихода программа закажет то, что уже привезли, без
    # продаж — не закажет то, что уже продали. Второе дороже: это пустая полка.
    counts, since = {}, {}
    for oid in offices:
        counts[oid] = (await db.get_last_stock_count(oid, before_day=None) if until is None
                       else await _count_at(oid, until))
        since[oid] = _dt_of((counts[oid] or {}).get("counted_at") or "")
    sold = await _sold_after(since, until)
    try:
        broken = await db.writeoff_since(since, until=until)
    except Exception as e:
        log.warning(f"[stock] списания не учтены: {e}")
        broken = {}
    try:
        moved = await _moved_after(counts, since, until, skip)
    except Exception as e:
        log.warning(f"[stock] переезды не учтены: {e}")
        moved = {}
    # Удалённые и внесённые заново: у каждого своя история, и каждое событие
    # двигает остаток в свою минуту (_life_book). Район без пересчёта помнит
    # внесённое руками за всё время — тогда и жизни кодов нужны все.
    try:
        края = [since[o] for o in offices]
        lives = await db.qr_lives(None if not all(края) else min(края))
        if until is not None:
            lives = _lives_until(lives, until)
        жизни = [L for ряд in (await _life_book(lives, counts)).values() for L in ряд]
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] удалённые и внесённые заново не учтены: {e}")
        жизни = []

    out = {}
    for oid in offices:
        cnt = counts[oid]
        have = {l["id"]: float(l.get("actual") or 0) for l in (cnt or {}).get("lines", [])}
        came, sales = {}, sold.get(oid) or {}
        gone = {pid: sum(q for _, q in ev) for pid, ev in sales.items()}
        moves = moved.get(oid) or {}
        try:
            if since[oid]:
                came = await db.intake_since(oid, since[oid], until=until)
        except Exception as e:
            log.warning(f"[stock] приход после пересчёта не учтён ({oid}): {e}")
        # Приёмка кодом, который с тех пор убирали, — тоже приход, под тем
        # названием, каким приняли; удаление снимет его в свою минуту (drops).
        for L in жизни:
            if L["home"] == oid and L["in"] and not L["back"] and L["src"] == "intake" and L["pid"]:
                came[L["pid"]] = _num((came.get(L["pid"]) or 0) + L["in"])
        for pid, n in came.items():
            # Приёмка — в единицах: коробка пива — два кода по 0.5. Только
            # кодами: принятое без сканирования и остаток, закрытый с
            # разрешения старшего, в остаток не идут, пока их не отсканируют
            # (владелец, 12 ноя 2026) — они горят как «QR код не внесён».
            have[pid] = (have.get(pid) or 0) + n
        # «Внести новый товар» — тоже приход: бутылку завели кодом руками,
        # значит она лежит на полке, и склад обязан её показать — даже там,
        # где пересчёта не было. Коды, которыми лишь закрывали долг «QR не
        # внесён», сюда не идут: те бутылки в пересчёте уже есть.
        manual = {}
        try:
            manual = {pid: ats for pid, ats in (await db.qr_manual_events(oid, since[oid])).items()
                      if pid in cat}
            if until is not None:           # внесённое после того момента тогда не лежало
                manual = {pid: [e for e in ats if e[0] <= until] for pid, ats in manual.items()}
                manual = {pid: ats for pid, ats in manual.items() if ats}
        except Exception as e:
            log.warning(f"[stock] внесённое руками не учтено ({oid}): {e}")
        drops: dict = {}
        for L in жизни:
            if L["pid"] not in cat and L["src"] != "intake":
                continue
            if L["home"] == oid and L["in"] and (L["back"] or L["src"] != "intake"):
                manual.setdefault(L["pid"], []).append((L["start"], L["in"]))
            if L["out"].get(oid):
                drops.setdefault(L["pid"], []).append((L["end"], L["out"][oid]))
        if manual:
            log.info(f"[stock] внесённое руками {oid}: "
                     + ", ".join(f"{pid}×{len(ats)}" for pid, ats in manual.items()))
        # Продажи и ручной приход — по времени, а не суммами. Продажа списывает
        # то, что лежало на полке в её момент, и не глубже нуля; бутылка,
        # внесённая позже, ей не достаётся. Суммами было иначе: пересчёт «0»,
        # три продажи, потом одна внесённая бутылка — 0 + 1 − 3 = 0, и владелец
        # искал на складе бутылку, которую только что завёл. Внёс — видно,
        # при любом раскладе; исчезнуть она может только продажей после.
        # Переезд между районами — такое же событие по времени: у отдающего
        # минус, у принимающего плюс, в тот момент, когда бутылку перевезли.
        # Раньше основа переезды не читала, и коробка, уехавшая из B1 в B3,
        # до следующего пересчёта числилась в B1 (владелец, 16 сен 2026:
        # «перемещение должно происходить мгновенно»).
        # «Удалить товар» — минус в минуту удаления (drops), «Внести товар» того
        # же кода — плюс в минуту внесения, среди прочих внесённых руками.
        # Сверх остатка: списание упёрлось в ноль по учёту — товар ушёл, а
        # числилось меньше. Полка от этого не уходит в минус (внесённая позже
        # бутылка должна быть видна), но и молчать нельзя: так выглядит заказ,
        # записанный не на тот район (списалось «в ноль» и ни с кого), или
        # ошибка пересчёта. Цифру отдаём строкам ревизии и ленте.
        zero: dict = {}
        # И когда именно упёрлось: ревизия отматывает остаток назад к скану
        # позиции, и упёршееся после скана возвращать нельзя — склад его не
        # вычитал (иначе «числится» выше на эту величину, и выходит недостача).
        zero_at: dict = {}
        for pid in set(sales) | set(manual) | set(moves) | set(drops):
            ev = [(ts, -q, True) for ts, q in (sales.get(pid) or [])]
            ev += [(at, q, True) for at, q in (manual.get(pid) or [])]
            ev += [(at, q, True) for at, q in (moves.get(pid) or [])]
            # Удалённый код «сверх остатка» не бывает: полка на нуле — снимать
            # нечего, и это не заказ с чужого района.
            ev += [(at, -q, False) for at, q in (drops.get(pid) or [])]
            ev.sort(key=lambda e: e[0])
            bal = have.get(pid) or 0
            for ts, dq, сверх in ev:
                nb = bal + dq
                if nb < 0 and сверх:
                    zero[pid] = zero.get(pid, 0) - nb
                    zero_at.setdefault(pid, []).append((ts.isoformat(), -nb))
                bal = max(0, nb)
            have[pid] = bal
        # Разбитая бутылка ушла со склада так же честно, как проданная. Без
        # этого вычитания заявка возит на полку то, чего на ней уже нет, а
        # недостача каждый раз выглядит ошибкой пересчёта.
        for pid, n in (broken.get(oid) or {}).items():
            have[pid] = max(0, (have.get(pid) or 0) - n)       # списания — в единицах
        out[oid] = {"have": {k: int(v) for k, v in have.items()},
                    # Точный остаток до половины единицы: полящика пива — это
                    # двенадцать банок, и карточке склада их терять нельзя;
                    # заявке хватает целых.
                    "have_exact": {k: round(float(v) * 2) / 2 for k, v in have.items()},
                    "sug": await _suggested_norms(oid, day) if until is None and norms else {},
                    "came": came,
                    "gone": gone, "lost": broken.get(oid) or {},
                    # Чистый итог переездов по позиции: приехало минус уехало.
                    "moved": {pid: _round_step(sum(q for _, q in ev))
                              for pid, ev in moves.items()
                              if _round_step(sum(q for _, q in ev))},
                    "counted": (cnt or {}).get("day", ""),
                    # Был ли пересчёт к тому моменту: без него остатка нет
                    # вовсе — склад заведён пересчётом, до него пусто не
                    # потому, что ничего не лежало, а потому, что не считали.
                    "counted_at": (cnt or {}).get("counted_at", ""),
                    # Списано сверх остатка (упёрлось в ноль) — по позициям.
                    "zero": {pid: _round_step(v) for pid, v in zero.items() if _round_step(v)},
                    # То же по моментам: {позиция: [(момент, единиц), …]}.
                    "zero_at": zero_at}
    return out


async def order_rows(day: str = "", live: bool = False) -> dict:
    """Заявка на закупку: сколько довезти в каждый район, чтобы вернуться к норме.

    заявка = норма − остаток на руках. Норма берётся сохранённая (ноль — тоже
    норма), а если её не задавали — рассчитанная по продажам. Отдаём и то и
    другое, чтобы владелец видел, где норма расходится с реальным спросом.

    С 16 сен 2026 нормой назначен склад на начало смены того дня (владелец:
    «берём сегодняшнее состояние склада за условную норму, к которой нужно
    стремиться из любого положения»): продали за смену тридцать — заявка
    просит тридцать; не поехали за ними — назавтра она просит за два дня.
    Правка заявки руками живёт один день и норму не трогает: программа всё
    равно смотрит на остаток и тянет его к норме. Остаток и норма — точные,
    до полкоробки пива; сама заявка — в целых единицах, полкоробки округляются
    вверх до коробки: магазин отгружает коробками, и поставка с приёмкой
    считают их целыми.

    Отдельной функцией, потому что этим же расчётом выгружается Excel для
    магазина: держать вторую копию формулы нельзя — разойдутся молча.
    """
    # День не назван — показываем ПОСЛЕДНЮЮ СОБРАННУЮ заявку, а не расчёт на
    # текущий учётный день: собранная утром заявка живёт весь день, и экран
    # обязан показывать её, а не прикид на завтрашнюю смену (владелец,
    # 25 сен 2026). Собранной ещё нет — тогда текущий день, живым расчётом.
    day = (day or "").strip()
    # Заявка этих суток собирается по районам (order_asm): хотя бы один район
    # закрыл смену, а общая ещё не собрана. Тогда это она и есть — её часть по
    # закрытым районам уже правят, остальные районы ждут (владелец, 12 дек
    # 2026: «открывай тогда заявку хотя бы частично на теком, чтобы оператор с
    # текома уже мог редактировать свою часть»). live её не знает: сборка общей
    # заявки (freeze_order) считает от склада все районы, как и раньше.
    asm = {} if live else await order_asm(day)
    if not day:
        if asm:
            day = asm["day"]
        else:
            try:
                _last = await db.zayavka_freeze_last()
            except Exception as e:                       # noqa: BLE001
                log.warning(f"[stock] последняя заявка не прочитана: {e}")
                _last = {}
            day = _last.get("day") or _biz_day()
    # Районы, чья смена ещё идёт: в собираемой заявке их части нет.
    ждут = set(OFFICE_IDS) - set(asm["closed"]) if asm else set()
    cat = _catalog()
    saved_norms = await db.get_stock_norms()
    try:
        norm_rule = await db.stock_norm_rule_get()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] правило норм не прочитано: {e}")
        norm_rule = {}
    edits = await db.zayavka_edits(day)      # ручные правки поверх расчёта
    # Районы, выключенные из заявки руками (владелец, 24 сен 2026: «закупка
    # нужна честно прям именно на один билдинг, дай все остальные вручную
    # отменить»). Расчёт по ним остаётся виден — чтобы было понятно, от чего
    # отказались, — но в заявку, в итоги и в файл магазину они не идут.
    off = set(await db.zayavka_off(day))
    # Кто и когда выключил район: оператор, пока старший спит, или сам старший
    # — STAR подписывает выключенный район этим (владелец, 12 дек 2026).
    try:
        off_by = await db.zayavka_off_by(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] кто выключил район — не прочитано: {e}")
        off_by = {}
    # Что уже едет к району по открытой заявке на перемещение. Это такой же
    # приход, как товар от магазина, только бесплатный: просить его купить —
    # значит купить дважды (владелец, 18 сен 2026). И обратное: что район
    # отдаёт соседу, у него уже не лежит — забрали ниже нормы, значит взамен
    # надо купить. Полка считается так, будто перемещения уже сделаны. Берём
    # неотданный остаток строк: по мере сканирования он тает, а бутылки
    # переходят в have_exact получателя.
    day_asked = day
    # Замороженная заявка дня. Есть снимок — от склада ничего не считаем:
    # числа обязаны быть теми же, что были в момент сборки (владелец, 25 сен
    # 2026: «сформировалась заявка — всё, дальше её могут только вручную
    # редактировать»). Нет снимка — считаем живьём и честно помечаем расчёт
    # предварительным: смену ещё не закрывали.
    try:
        # live — считаем от склада и никаких снимков не читаем. Так зовёт
        # freeze_order: новая заявка обязана родиться из живого расчёта.
        # Без этого она собиралась бы из вчерашнего снимка: под сегодняшним
        # днём его нет, а поиск по дню закупки находит вчерашний документ —
        # и новая заявка выходила копией прежней (найдено 26 сен 2026, до
        # того как это увидел владелец).
        _fr = {} if (live or asm) else await db.zayavka_freeze_get(day)
        # Под этим днём снимка нет — может, это ДЕНЬ ЗАКУПКИ собранной заявки:
        # экран спрашивает «на 25 сентября», а документ лежит под 24-м, днём
        # закрытой смены. Тогда показываем его и дальше живём его днём: правки
        # и выключенные районы принадлежат документу, а не календарю.
        # Собирается по районам — не ищем: под днём закупки лежит заявка
        # ПРОШЛОЙ смены, а на экране должна стоять та, что собирается.
        if not _fr and not live and not asm:
            _fr = await db.zayavka_freeze_for_buy(day)
            if _fr:
                day = _fr.get("day") or day
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] снимок заявки не прочитан: {e}")
        _fr = {}
    frozen_base = _fr.get("base") or None
    _fr_dist = _fr.get("dist") or {}
    if day != day_asked:
        # Экран спросил день закупки, а документ лежит под днём смены: правки и
        # «не везём сюда» — у документа. Иначе ответ магазина и выключенные
        # районы читались с разных дней, и заявка показывала смесь (24 окт 2026).
        edits = await db.zayavka_edits(day)
        off = set(await db.zayavka_off(day))
        try:
            off_by = await db.zayavka_off_by(day)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[stock] кто выключил район — не прочитано: {e}")
            off_by = {}
    # Поставка этой заявки — ответ магазина на НЕЁ, а не любая поставка её
    # дней. Ищем по дню закупки документа (так поставка датируется с 4 ноя
    # 2026) и по дню смены (так ложился ответ, загруженный до 10:00, раньше),
    # но берём только заведённую после сборки этой заявки и до сборки
    # следующей. Раньше под днём смены находилась ВЧЕРАШНЯЯ поставка — её
    # день закупки и есть день этой смены: утром, пока магазин не ответил,
    # заявка писала «Приняли всё» и показывала вчерашние числа вместо того,
    # что просим сегодня, а хаб закупки рисовал её отработанной (владелец,
    # 9 ноя 2026: «раньше же показывалась эта заявка на экране»).
    try:
        if frozen_base:
            _sup = await db.supply_of_order([_fr.get("buy_day") or "", day],
                                            _fr.get("frozen_at"),
                                            await db.zayavka_frozen_after(day))
        elif asm:
            # Собирается по районам: документа ещё нет, и ответа магазина на
            # него быть не может; поставка этих суток — ответ на прошлую заявку.
            _sup = {}
        else:
            # Живой расчёт: документа нет, сверять не с чем — поставка дня.
            _sup = await db.supply_of_day(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] поставка дня не прочитана: {e}")
        _sup = {}
    moving, leaving, waiting, nocode = {}, {}, {}, {}
    if not frozen_base:
        try:
            import move_routes
            moving, leaving = await move_routes.pending_qty()
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[stock] перемещения к заявке не прочитаны: {e}")
        # Заказанное у магазина и ещё не забранное — такой же будущий приход,
        # как перемещение. Не вычесть его значит купить одно и то же дважды
        # (владелец, 26 сен 2026: Силикон не успели забрать, магазин отложил).
        try:
            import supply_routes as _sup_mod
            waiting = await _sup_mod.pending_qty()
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[stock] заказанное и не забранное не прочитано: {e}")
        # Принятое, но ещё без кодов — принятое без сканирования и остаток
        # закрытого с разрешения района: на складе его нет (владелец, 12 ноя
        # 2026), а куплено оно уже, и заявка вычитает его так же, как
        # заказанное и не забранное.
        try:
            import supply_routes as _sup_mod
            nocode = await _sup_mod.nocode_qty()
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[stock] принятое без кодов не прочитано: {e}")
    # Отправлена ли заявка магазину — отметка order_sent чек-листа ДНЯ ЗАКУПКИ:
    # её ставит старший («Отправил в магазин») или кнопка отправки файла в
    # приложении. order_skip — «сегодня не заказываем». Карточка «Закупки»
    # читает их вместе с заявкой, одним ответом (владелец, 28 окт 2026).
    try:
        _marks = await db.checklist_get(_fr.get("buy_day") or next_day(day))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] отметки заявки не прочитаны: {e}")
        _marks = {}
    try:
        import stock_value
        costs = await stock_value.cost_map()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] закупочные цены не прочитаны: {e}")
        costs = {}
    rows, total_aed, total_qty, total_cost, moving_qty = [], 0, 0, 0.0, 0.0
    pending_qty = 0.0                 # заказано у магазина и ждёт водителя
    nocode_qty = 0.0                  # принято, но ещё без кодов — на складе нет
    leaving_qty = 0.0
    frozen_aed = 0          # деньги, стоящие на полке сверх реального спроса

    per_district = {} if frozen_base else await _district_base(day)
    # На сколько дней расчёт держит запас каждому району — ритм его завозов. У
    # собранной заявки не считаем: её числа — снимок, и поднимать расчёт того
    # дня ради подписи, которой у собранной заявки нет, незачем.
    try:
        cover_by = {} if frozen_base else await _norm_cover(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] срок запаса по районам не прочитан: {e}")
        cover_by = {}
    # Отметка «заявку правил оператор» — у правок этого же документа.
    try:
        _op_mark = await db.zayavka_op(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] отметка оператора у заявки не прочитана: {e}")
        _op_mark = {}
    # И по районам: чью часть заявки правил оператор — на карточке района.
    try:
        _op_d = await db.zayavka_op_d(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] отметки операторов по районам не прочитаны: {e}")
        _op_d = {}
    # Согласования районов и числа, поставленные операторами: из них — что
    # оператор сделал со своей частью («согласована / отредактирована / не
    # согласована», см. _review).
    try:
        _rv = await db.zayavka_review(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] согласования районов не прочитаны: {e}")
        _rv = {"ok": {}, "opc": {}, "since": None}
    _opc = _rv.get("opc") or {}
    # Район, который оператор начал править раньше, чем числа операторов стали
    # подписываться (opc_since; у заявки, которой новый код не касался, его
    # нет вовсе), правили ещё без подписи: его ручные числа без автора считаем
    # числами оператора. Это заявка смены 11 дек 2026 — её правили утром 12-го
    # до выкладки состояний районов; без этого район с такой правкой стоял бы
    # «не согласован». У районов, тронутых позже, — только подписанные числа.
    _since = _aware(_rv.get("since"))
    _прежние = set()
    for o, v in (_op_d or {}).items():
        t = _aware((v or {}).get("first_at") or (v or {}).get("at"))
        if t is not None and (_since is None or t < _since):
            _прежние.add(o)
    # Когда район в последний раз закрыл смену: согласование, данное раньше,
    # не считается — район открывали заново. Пока заявка собирается, это знает
    # order_asm; у собранной читаем смены дня — и только если согласования есть.
    _closed = {o: (v or {}).get("at") for o, v in (asm.get("closed") or {}).items()} if asm else {}
    if not asm and not live and (_rv.get("ok") or {}):
        try:
            _closed = {o: (s or {}).get("closed_at") for o, s in (await db.shifts_for_day(day)).items()}
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[stock] смены дня для согласований не прочитаны: {e}")
            _closed = {}

    for pid, p in cat.items():
        price = _price(p)
        cells, item_total = {}, 0
        row_edited = False
        row_leave = 0
        for oid in OFFICE_IDS:
            b = (frozen_base.get(pid) or {}).get(oid) if frozen_base else None
            if b is not None:
                # Замороженный день: берём ровно то, что посчитали при сборке.
                have = _num(b.get("have"))
                sug = _num(b.get("suggested") or 0)
                norm = _num(b.get("norm"))
                везут = _num(b.get("moving"))
                уйдёт = _num(b.get("leaving"))
                ждёт = _num(b.get("pending"))
                без_кода = _num(b.get("nocode"))
                calc = int(b.get("calc") or 0)
                row_leave += int(b.get("leave_need") or 0)
                пришло, ушло = _num(b.get("came")), _num(b.get("gone"))
            elif frozen_base:
                have = sug = norm = везут = уйдёт = ждёт = без_кода = calc = 0
                пришло = ушло = 0
            else:
                d = per_district[oid]
                # Остаток точный: полкоробки пива — это 12 банок, и заявка обязана
                # их просить, а не ждать, пока уйдёт целая коробка.
                have = _num((d.get("have_exact") or {}).get(pid, d["have"].get(pid)) or 0)
                # Расчёт программы — точный, как и ручная норма: у пива до
                # полкоробки (целым он был у прежнего расчёта, до 14 дек 2026).
                sug = _num(d["sug"].get(pid) or 0)
                saved = saved_norms.get(f"{oid}:{pid}")
                norm = _num(saved if saved is not None else sug)
                # Полкоробки недостачи — это коробка в заявке: меньше коробки
                # магазин не отгружает, а приёмка считает коробки целыми.
                везут = _num(moving.get((oid, pid), 0))
                уйдёт = _num(leaving.get((oid, pid), 0))
                ждёт = _num(waiting.get((oid, pid), 0))
                без_кода = _num(nocode.get((oid, pid), 0))
                calc = int(math.ceil(round(max(0.0, norm - (have - уйдёт) - везут - ждёт - без_кода), 6)))
                # Сколько заявка просит из-за того, что район отдаёт соседу:
                # без перемещения этих единиц в клетке не было бы.
                row_leave += calc - int(math.ceil(round(max(0.0, norm - have - везут - ждёт - без_кода), 6)))
                пришло, ушло = _num(d["came"].get(pid) or 0), _num(d["gone"].get(pid) or 0)
            # Правка заменяет расчёт, но не стирает его: рядом остаётся число,
            # которое предлагала программа, иначе непонятно, от чего отступили.
            fix = (edits.get(pid) or {}).get(oid)
            need = max(0, int(round(float(fix)))) if fix is not None else calc
            # Смена района ещё идёт — его части в собираемой заявке нет:
            # продажи не окончательны, и число в клетке ещё поедет.
            ждём = oid in ждут
            if fix is not None and need != calc and not ждём:
                row_edited = True
            рукой = need if fix is not None else None    # ручное число клетки
            # Число оператора, которое отступает от расчёта, — его правка: по
            # таким клеткам часть района «отредактирована» (_review). Смотрим
            # число оператора, а не клетку: ответ магазина переписывает клетки,
            # а что оператор правил до ответа, остаётся видно.
            чьё = (_opc.get(pid) or {}).get(oid)
            опер = not ждём and (
                max(0, int(round(float(чьё)))) != calc if чьё is not None
                # число без автора в районе, который правили до подписей
                else oid in _прежние and fix is not None and need != calc)
            if oid in off or ждём:
                need = 0                             # выключен или ещё не закрыт
            moving_qty += везут
            leaving_qty += уйдёт
            pending_qty += ждёт
            nocode_qty += без_кода
            cells[oid] = {"have": have, "norm": norm, "suggested": sug,
                          "need": need, "calc": calc, "off": oid in off,
                          # Сколько едет к району от соседа по заявке на
                          # перемещение: заявка это уже вычла, и видно почему.
                          "moving": везут,
                          # Сколько район отдаёт соседу по открытой заявке —
                          # на полке этого уже как бы нет.
                          "leaving": уйдёт,
                          # Сколько уже заказано у магазина и ждёт на базе:
                          # заявка это вычла, иначе купили бы дважды.
                          "pending": ждёт,
                          # Сколько принято, но ещё без кодов: на складе этого
                          # нет, а куплено — заявка это тоже вычла.
                          "nocode": без_кода,
                          # Сколько из «есть» приехало уже после пересчёта и
                          # сколько с тех пор продали: владелец должен видеть,
                          # что число не с полки, а посчитанное.
                          "came": пришло,
                          "gone": ушло,
                          # Ручное число клетки, как его поставили (None — не
                          # правили). У выключенного района need — ноль, и
                          # число, добавленное туда руками сверх нулевого
                          # расчёта, иначе не видно никому; а с районом оно
                          # вернётся. «Убрать из заявки» у оператора гасит
                          # позицию и там — по этому полю (12 дек 2026).
                          "fix": рукой,
                          "edited": fix is not None and need != calc}
            if ждём:
                cells[oid]["wait"] = True
            if опер:
                cells[oid]["op"] = True              # правка оператора
            item_total += need
            if sug and norm > sug:
                frozen_aed += (norm - sug) * price
        if item_total:
            total_qty += item_total
            total_aed += item_total * price
            total_cost += item_total * float(costs.get(pid) or 0)
        rows.append({"id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
                     # Закупочная цена рядом с прайсом: заявка — это счёт
                     # магазину, и первым числом должно стоять то, что платим.
                     "cost": float(costs.get(pid) or 0),
                     # Цена — за учётную единицу, а у пива это ящик. Сколько в
                     # нём бутылок, приложение само не знает, поэтому единицу
                     # отдаём рядом с ценой: иначе «цена за бутылку» на экране
                     # оказывается ценой за двадцать четыре.
                     "price": price, "unit": _unit(p), "unit_name": "коробка" if _unit(p) > 1 else "бутылка",
                     "need_total": item_total, "cells": cells,
                     # Расчёт района, чья смена ещё идёт, в итог не идёт:
                     # его части в собираемой заявке нет.
                     "calc_total": sum(c["calc"] for c in cells.values() if not c.get("wait")),
                     "leaving_need": row_leave,
                     "edited": row_edited})

    rows.sort(key=lambda r: (-r["need_total"], r["name"]))
    # Табак считается наравне со всем остальным — норма, остаток, недостача, —
    # но в заявку магазину не идёт: сигареты мы пока берём в другом месте.
    # Поэтому он уходит из общих чисел и из книги для магазина в свой список:
    # сколько докупить, владелец всё равно должен видеть, просто не здесь.
    import tobacco
    smokes = [r for r in rows if r["cat"] in tobacco.NON_ALCOHOL]
    rows = [r for r in rows if r["cat"] not in tobacco.NON_ALCOHOL]
    total_qty = sum(r["need_total"] for r in rows)
    leaving_need = sum(r["leaving_need"] for r in rows)
    total_aed = sum(r["need_total"] * r["price"] for r in rows)
    total_cost = sum(r["need_total"] * r["cost"] for r in rows)
    # Сколько позиций района правил оператор (табак в заявку не идёт).
    _op_n = {o: sum(1 for r in rows if (r["cells"].get(o) or {}).get("op")) for o in OFFICE_IDS}
    return {
        "day": day,
        # Заморожена ли заявка дня и на какой день закупка. Экран обязан это
        # показывать: предварительный расчёт (смену ещё не закрывали) и
        # собранная заявка — разные вещи, и путать их нельзя.
        "frozen": bool(frozen_base),
        # В какой фазе заявка. Она собирается при закрытии смены, а
        # окончательный вид принимает после ответа магазина (владелец, 25 сен
        # 2026): до ответа на экране «просим столько-то», после — «магазин
        # даёт столько, а столько не даёт».
        "phase": _order_phase(frozen_base, _sup),
        "sent": bool((_marks.get("order_sent") or {}).get("done")),
        "skip": bool((_marks.get("order_skip") or {}).get("done")),
        # Что покупаем на самом деле. Пока магазин не ответил — то, что
        # просим; ответил — то, что он даёт (владелец, 25 сен 2026: «тут тоже
        # число, которое дал магазин»). Деньги считаются теми же закупочными
        # ценами, что и вся заявка, — иначе два числа на одном экране.
        "buy": ({"qty": int(_sup.get("total_qty") or 0),
                 "rows": len(_sup.get("items") or []),
                 "cost": round(sum(int(i.get("qty") or 0) * float(costs.get(i.get("id")) or 0)
                                   for i in _sup.get("items") or []))}
                if _sup and (_sup.get("items") or []) else
                {"qty": total_qty, "rows": len([r for r in rows if r["need_total"] > 0]),
                 "cost": round(total_cost)}),
        "supply": ({"supply_id": _sup.get("_id"), "status": _sup.get("status"),
                    "asked_qty": _sup.get("asked_qty") or 0,
                    "give_qty": _sup.get("total_qty") or 0,
                    "gap_qty": _sup.get("gap_qty") or 0,
                    "districts": len(_sup.get("tasks") or {}),
                    "done": sum(1 for t in (_sup.get("tasks") or {}).values()
                                if t.get("done_at")),
                    "cancelled": sum(1 for t in (_sup.get("tasks") or {}).values()
                                     if t.get("cancelled_at"))}
                   if _sup else None),
        "frozen_at": (_fr.get("frozen_at").isoformat()
                      if hasattr(_fr.get("frozen_at"), "isoformat") else (_fr.get("frozen_at") or "")),
        # Правили ли заявку операторы: {at, first_at, by, n} или None — STAR
        # пишет под её состоянием «Отредактирована оператором» (10 дек 2026).
        "op_edit": _op_edit(_op_mark),
        # День закупки. У замороженной заявки он записан, у живой — это
        # следующий день смены: заявку собирают под утро и везут по ней в
        # тот же день, а не в уходящую смену (владелец, 26 сен 2026).
        "buy_day": _fr.get("buy_day") or next_day(day),
        "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""),
                       "name": OFFICE_NAMES.get(o, o),
                       "counted": (_fr_dist.get(o, {}).get("counted") if frozen_base
                                   else per_district[o]["counted"]),
                       # Выключенный район остаётся в списке — его видно и
                       # можно вернуть, — но в заявку и в файл не идёт.
                       "off": o in off,
                       # Кто его выключил и когда: {by, at, op} или None.
                       "off_by": _off_by(off_by.get(o)) if o in off else None,
                       # Правил ли часть заявки этого района оператор:
                       # {at, first_at, by, n} или None.
                       "op_edit": _op_edit(_op_d.get(o)),
                       # Что оператор сделал со своей частью заявки: {state:
                       # agreed | edited | none, by, at, n, ok} — на карточке
                       # района в STAR и в окне оператора. У района, чья смена
                       # идёт, части в заявке нет — None. Нет его и у
                       # предварительного расчёта (ни один район смену не
                       # закрыл — оператору согласовывать ещё нечего), и у
                       # заявок старше правила (REVIEW_FROM).
                       "review": (None if o in ждут or day < REVIEW_FROM or not (frozen_base or asm) else _review(
                           _op_n.get(o, 0), o in off and bool((off_by.get(o) or {}).get("op")),
                           (_rv.get("ok") or {}).get(o), _closed.get(o),
                           _op_d.get(o), off_by.get(o))),
                       # Заявка собирается по районам: wait — смена района ещё
                       # идёт, его части в заявке нет; у закрытого — когда и
                       # кто закрыл смену. У собранной заявки этих полей нет.
                       **({"wait": o in ждут,
                           "closed_at": _iso_of((asm["closed"].get(o) or {}).get("at")),
                           "closed_by": (asm["closed"].get(o) or {}).get("by") or ""} if asm else {}),
                       "came": (_fr_dist.get(o, {}).get("came", 0) if frozen_base
                                else sum(per_district[o]["came"].values()))} for o in OFFICE_IDS],
        "off": sorted(off),
        # Собирается по районам: какие районы закрыли смену (их часть открыта),
        # какие ещё работают. У собранной заявки и у живого расчёта — None.
        "parts": ({"ready": [o for o in OFFICE_IDS if o not in ждут],
                   "wait": [o for o in OFFICE_IDS if o in ждут]} if asm else None),
        "total_qty": total_qty, "total_aed": total_aed,
        "total_cost": round(total_cost), "moving_qty": _num(moving_qty),
        # Сколько уже заказано у магазина и ждёт на базе: заявка это
        # вычла, и на экране стоит строкой — иначе выглядит как сбой.
        "pending_qty": _num(pending_qty),
        "nocode_qty": _num(nocode_qty),
        "leaving_qty": _num(leaving_qty), "leaving_need": leaving_need,
        "edited_count": sum(1 for r in rows if r["edited"]),
        "frozen_aed": int(round(frozen_aed)),
        # Срок запаса у каждого района свой (cover_by); одним числом — самый
        # длинный. У собранной заявки его нет.
        "cover_days": max(cover_by.values()) if cover_by else None,
        "cover_by": cover_by, "window_days": stock_forecast.HIST_DAYS,
        # Откуда нормы: снимок склада на начало смены такого-то дня — или
        # расчёт по продажам, если снимка нет. Экран пишет это словами.
        "norm_rule": norm_rule,
        "rows": [r for r in rows if r["need_total"] > 0],
        # Весь каталог, включая позиции без потребности: в Excel для
        # магазина едут все, чтобы он мог дописать то, чего мы не заказали.
        # Табака здесь нет и быть не должно — он закупается мимо магазина.
        "all_rows": rows,
        "tobacco_rows": [r for r in smokes if r["need_total"] > 0],
        "tobacco_qty": sum(r["need_total"] for r in smokes),
        "tobacco_aed": sum(r["need_total"] * r["price"] for r in smokes),
    }


def _order_phase(frozen, sup: dict) -> str:
    """Фаза заявки одним словом — на ней строится вся подпись на экране.

    draft   — предварительный расчёт: смену ещё не закрывали, снимка нет;
    asked   — собрана, ждём ответ магазина;
    answered— магазин ответил, но за товаром ещё не ездили;
    taking  — идёт приёмка;
    done    — приняли всё, до конца дня только просмотр;
    cancelled — заявку отменили целиком.
    """
    if not frozen:
        return "draft"
    if not sup:
        return "asked"
    st = sup.get("status") or "open"
    if st == "cancelled":
        return "cancelled"
    if st != "open":
        return "done"
    tasks = (sup.get("tasks") or {}).values()
    живые = [t for t in tasks if not t.get("cancelled_at")]
    if живые and all(t.get("done_at") for t in живые):
        return "done"
    if any(t.get("done_at") or t.get("claimed_at") or t.get("noscan_at") for t in tasks):
        return "taking"
    return "answered"


async def freeze_order(day: str = "") -> dict:
    """Собрать заявку дня и заморозить её. Зовётся один раз — при закрытии
    смены (shift_end). Повторный вызов ничего не переписывает: снимок дня
    пишется единожды, иначе «заявка не динамическая» перестаёт быть правдой.

    Замораживаем только то, что считается от склада. Ручные правки и
    выключенные районы остаются живыми: их правят весь день.
    """
    day = (day or "").strip() or _biz_day()
    было = await db.zayavka_freeze_get(day)
    if было:
        log.info(f"[stock] заявка за {day} уже заморожена — не трогаем")
        return {"ok": True, "already": True, "day": day}
    data = await order_rows(day, live=True)      # только от склада, не из вчерашнего снимка
    base = {}
    for r in data.get("all_rows") or []:
        cells = {}
        for oid, c in (r.get("cells") or {}).items():
            if not any((c.get("have"), c.get("norm"), c.get("suggested"), c.get("calc"),
                        c.get("moving"), c.get("leaving"), c.get("pending"),
                        c.get("came"), c.get("gone"))):
                continue            # пустую клетку хранить незачем
            cells[oid] = {"have": c.get("have") or 0, "norm": c.get("norm") or 0,
                          "suggested": c.get("suggested") or 0, "calc": c.get("calc") or 0,
                          "pending": c.get("pending") or 0,
                          "moving": c.get("moving") or 0, "leaving": c.get("leaving") or 0,
                          "came": c.get("came") or 0, "gone": c.get("gone") or 0,
                          # вклад перемещений в строку — чтобы не считать заново
                          "leave_need": 0}
        if cells:
            base[r["id"]] = cells
    # Вклад «район отдаёт соседу» живёт на строке, а не в клетке: раскладываем
    # его на первую клетку строки, чтобы сумма по строке осталась прежней.
    for r in data.get("all_rows") or []:
        ln = int(r.get("leaving_need") or 0)
        if ln and r["id"] in base:
            первая = next(iter(base[r["id"]]))
            base[r["id"]][первая]["leave_need"] = ln
    # День закупки — всегда следующий за днём смены. Смену закрывают под
    # утро (замеряно: 05:50–09:17 по Дубаю), файл уходит тогда же, и везут
    # по нему в этот же день. Считаем от дня смены, а не по стенным часам:
    # закрыли смену вечером того же дня — и день закупки уехал бы назад.
    buy_day = next_day(day)
    dist = {d["id"]: {"counted": bool(d.get("counted")), "came": d.get("came") or 0}
            for d in data.get("districts") or []}
    ok = await db.zayavka_freeze_set(day, base, buy_day, dist)
    log.info(f"[stock] заявка за {day} заморожена: {len(base)} категорий, "
             f"закупка на {buy_day} · записана={ok}")
    return {"ok": ok, "day": day, "buy_day": buy_day, "rows": len(base)}


@require_owner
async def handle_order(request):
    # live=1 — расчёт от склада прямо сейчас, без снимка собранной заявки: так
    # «Заявка по норме» на «Других базах» подставляет, чего не хватает до нормы
    # (владелец, 30 окт 2026). Без live — последняя собранная заявка, как и было.
    live = (request.query.get("live") or "") == "1"
    day = (request.query.get("day") or "").strip()
    data = await order_rows(day or (_biz_day() if live else ""), live=live)
    # Критические остатки — красным прямо в заявке (владелец, 30 сен 2026).
    # Только в ответе экрану: сам расчёт заявки и её файл от этого не зависят.
    try:
        import copy, stock_alerts
        data = await stock_alerts.mark_order(copy.deepcopy(data))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] критические остатки в заявке не помечены: {e}")
    return web.json_response(data, headers=CORS_HEADERS)


async def norm_set(d: str, pid: str, raw, was, who, by_id, how: str = "hand") -> dict | None:
    """Записать ручную норму клетки «район × позиция» и строку в историю норм.

    Путь один на STAR и на панель оператора (operator_routes.handle_op_norm_set):
    правило правки нормы не должно расходиться между приложениями. raw — число
    (запятая вместо точки годится), округляется до половины единицы: полкоробки
    пива — норма. None — район, позиция или число не те; нечисло нулём не
    становится: ноль — это решение «не держим», а не опечатка."""
    if d not in OFFICE_IDS or pid not in _catalog():
        return None
    try:
        val = float(str(raw).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    if not math.isfinite(val):
        return None
    norm = _num(max(0, min(9999, _round_step(val))))
    # Что было — для истории: ручная норма, а если её не было, то число, которое
    # человек видел на экране перед нажатием (расчёт), — оно приходит полем was.
    fix = (await db.get_stock_norms()).get(f"{d}:{pid}")
    try:
        was = _num(max(0, min(9999, _round_step(was)))) if was not in (None, "") else None
    except (TypeError, ValueError):
        was = None
    await db.set_stock_norm(d, pid, norm, by_id)
    base_drop()
    await change_log("norm", pid, fix if fix is not None else was, norm, who, how, district=d)
    return {"ok": True, "district": d, "product_id": pid, "norm": norm}


@require_owner
async def handle_set_norm(request):
    """Задать норму вручную. body: {district, product_id, norm}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    # Число STAR читает, как читал: _round_step, нечисло — ноль (страница шлёт числа).
    res = await norm_set(str(body.get("district") or ""), str(body.get("product_id") or ""),
                         _round_step(body.get("norm") or 0), body.get("was"), body.get("as"),
                         request["owner_id"])
    if not res:
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    return web.json_response(res, headers=CORS_HEADERS)


async def norms_board(day: str = "") -> dict:
    """Нормы всех районов разом и что сейчас на полке — без денег.

    Для панели оператора (владелец, 11 дек 2026: «добавь в операторский миниапп
    нормы, чтобы они могли их видеть на каждом районе, и могли их
    редактировать»). Норма клетки — та же, что на экране «Нормы» в STAR и от
    которой считается заявка: ручная (ноль — тоже норма), а где её не задавали
    — расчёт по продажам. Каталог целиком и в порядке листа: норму ставят и
    там, где сейчас ноль. Остаток — как в «Остатках»: None — позицию в район
    ни разу не вносили. Цен, стоимости полки и самого расчёта здесь нет."""
    day = (day or "").strip() or _biz_day()
    base = await _district_base(day)
    saved = await db.get_stock_norms()
    ids = list(OFFICE_IDS)
    per = {o: 0.0 for o in ids}
    items = []
    for pid, p in _catalog().items():
        norm, have = {}, {}
        for o in ids:
            b = base.get(o) or {}
            fix = saved.get(f"{o}:{pid}")
            sug = _num((b.get("sug") or {}).get(pid) or 0)          # как в заявке и в STAR
            norm[o] = _num(fix if fix is not None else sug)
            per[o] += norm[o]
            полка = b.get("have_exact") or b.get("have") or {}
            have[o] = _num(max(0.0, float(полка.get(pid) or 0))) if pid in полка else None
        items.append({"id": pid, "no": order_key(pid) + 1, "name": p.get("name", ""),
                      "cat": p.get("cat", ""), "unit": _unit(p), "norm": norm, "have": have})
    items.sort(key=lambda r: r["no"])
    return {"day": day,
            "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""),
                           "name": OFFICE_NAMES.get(o, o)} for o in ids],
            "by_district": {o: {"norm": _num(v)} for o, v in per.items()},
            "items": items}


@require_owner
async def handle_norms(request):
    """Нормы района: что предлагает расчёт и что стоит на самом деле.

    Норма — это обещание: столько бутылок мы держим на полке, чтобы хватило
    на дни покрытия. Расчёт делает его из продаж, но последнее слово за
    владельцем: он знает про завоз, праздник и клиента, который завтра купит
    ящик. Поэтому здесь видно оба числа сразу — и во что обходится разница."""
    d = (request.query.get("district") or "").strip() or OFFICE_IDS[0]
    if d not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    day = (request.query.get("day") or "").strip() or _biz_day()
    cat = _catalog()
    base = await _district_base(day)
    saved = await db.get_stock_norms()
    try:
        norm_rule = await db.stock_norm_rule_get()
    except Exception:                                # noqa: BLE001
        norm_rule = {}
    det = await _suggested_norms(d, day, detail=True)
    cover = (await _norm_cover(day)).get(d) or stock_forecast.COVER_DEFAULT
    have = (base.get(d) or {}).get("have_exact") or (base.get(d) or {}).get("have") or {}

    rows, frozen, manual = [], 0, 0
    for pid, p in cat.items():
        info = det.get(pid) or {}
        sug = _num(info.get("norm") or 0)
        fix = saved.get(f"{d}:{pid}")
        norm = _num(fix if fix is not None else sug)
        if fix is not None and norm != sug:
            manual += 1
        # Цена учётной единицы: норма пива — в коробках, и стоимость полки
        # считается коробками, а не банками (делить прайс на 24 значило
        # занизить пиво в двадцать четыре раза и в «заморожено», и в итоге).
        price = _price(p)
        # Замороженное — только то, что стоит сверх расчёта: норма как таковая
        # не убыток, а разница между «решили» и «посчитали» — деньги, которые
        # держит на полке решение, а не спрос.
        if sug and norm > sug:
            frozen += (norm - sug) * price
        if not (sug or norm or have.get(pid)):
            continue
        rows.append({
            "id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
            "price": round(price, 2), "norm": norm, "suggested": sug, "unit": _unit(p),
            "manual": fix is not None, "have": _num(have.get(pid) or 0),
            "expect": info.get("expect", 0), "safety": info.get("safety", 0),
            "per_day": info.get("base", 0), "cls": info.get("cls", ""),
        })
    # Сверху то, где расчёт и решение расходятся сильнее всего: если норму
    # смотрят, то ради этих строк.
    rows.sort(key=lambda r: (-abs(r["norm"] - r["suggested"]), -r["norm"], r["name"]))
    return web.json_response({
        "day": day, "district": d,
        "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""),
                       "name": OFFICE_NAMES.get(o, o)} for o in OFFICE_IDS],
        # Запас этому району — на столько дней: между его завозами обычно
        # проходит не больше (stock_forecast.cover_of).
        "cover_days": cover, "window_days": stock_forecast.HIST_DAYS,
        "norm_rule": norm_rule,
        "manual": manual, "frozen_aed": round(frozen, 2),
        "norm_qty": _num(sum(r["norm"] for r in rows)),
        "norm_aed": round(sum(r["norm"] * r["price"] for r in rows), 2),
        "rows": rows,
    }, headers=CORS_HEADERS)


@require_owner
async def handle_norm_reset(request):
    """Убрать ручную норму: позиция возвращается к расчёту.

    Отдельным действием, а не «поставьте ноль»: ноль — это тоже решение,
    и означает «не держим вовсе»."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    d, pid = str(body.get("district") or ""), str(body.get("product_id") or "")
    if d not in OFFICE_IDS or pid not in _catalog():
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    old = (await db.get_stock_norms()).get(f"{d}:{pid}")
    await db.del_stock_norm(d, pid)
    base_drop()
    # В историю: к какому расчёту вернулись — число с экрана (поле to); без
    # него запись говорит просто «расчёт».
    to = body.get("to")
    try:
        to = _num(max(0, min(9999, _round_step(to)))) if to not in (None, "") else None
    except (TypeError, ValueError):
        to = None
    if old is not None:
        await change_log("norm", pid, old, to, body.get("as"), "reset", district=d)
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


# ── журнал изменений норм и прайса ───────────────────────────────────────────
# «Склад» → «Нормы» / «Прайс» → «История» (владелец, 30 ноя 2026). Сюда пишут
# ручки норм (set / reset), закупочной цены (stock_value: рукой и принятая цена
# магазина) и прайса продажи (owner_routes.handle_catalog_update). Склейку
# серии нажатий и отказ от записи «ничего не изменилось» делает db.
async def change_log(kind: str, pid: str, old, new, who, how: str,
                     district: str = "", field: str = "") -> None:
    """Одна запись журнала; позицию описывает каталог. Не бросает."""
    try:
        p = _catalog().get(pid) or {}
        await db.stock_change_add({
            "kind": kind, "product_id": pid, "name": p.get("name", pid),
            "unit": _unit(p) if p else 1, "old": old, "new": new,
            "by": str(who or "").strip()[:60] or "старший", "how": how,
            "district": district or "", "field": field or ""})
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] журнал изменений: {e}")


def _at_of(v):
    """Дата записи базы: datetime или ISO-строка (ручные нормы хранят строку)."""
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


# ── «Было» у закупочных цен, поставленных до начала истории ──────────────────
# История появилась 30 ноя 2026; цены, стоявшие рукой к тому дню, легли в неё
# засевом — и без «было»: ручная цена хранит только себя (db.cost_prices), что
# стояло до неё, она не помнит. На экране это прочерк: «— → 649» (владелец,
# 12 дек 2026, со снимком «Истории прайса», где так у каждой строки закупки:
# «это должно быть было стало почему там прочерк вместо цифры»).
#
# Что стояло до такой цены, сервер знает из двух мест:
#   • предложение магазина (stock_value: price_proposals). Цена, принятая из
#     файла магазина, ложится той же ручной ценой, а в предложении остаётся
#     «наша» цена на тот момент — это и есть «было», точное. Все шесть правок
#     19–30 ноя 2026 в журнале сервера — именно принятые цены магазина;
#   • прайс магазина с листа (config_cost) — цена, поверх которой легла ручная.
#     Лист не менялся с 25 сен 2026, поэтому для правок после этого дня он тот
#     же, что был в день правки; для более ранних — уже нет, и «было» по нему
#     не ставится.
# Не нашлось ни там, ни там (или лист говорит ту же цену, что стала, — значит,
# до неё стояла другая ручная, а её никто не записал) — «было» остаётся пустым:
# выдумывать цену нельзя.
SEED_OLD_KEY = "stock_changes_seed_old"
SHEET_SINCE = datetime(2026, 9, 26, tzinfo=timezone.utc)   # лист config_cost действует с 25 сен 2026
PROPOSAL_NEAR = timedelta(minutes=2)                        # ручная цена и решение по предложению пишутся подряд


def _pos(v):
    """Цена числом больше нуля или None."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


def _seed_cost_old(pid: str, new, at, props: dict, sheet: dict) -> tuple:
    """(было, откуда) для закупочной цены new, поставленной в at до начала
    истории. Откуда: 'proposal' — «наша» цена из принятого предложения магазина
    (и None, когда нашей цены тогда не было вовсе); 'accepted' — раньше
    принятая цена магазина, поверх которой цену поправили рукой; 'sheet' —
    прайс магазина с листа; '' — узнать неоткуда, было = None."""
    r = props.get(pid) or {}
    dec = _at_of(r.get("decided_at")) if r.get("state") == "accepted" else None
    theirs = _pos(r.get("theirs"))
    if dec and at and theirs:
        if not db._same_val(theirs, new):
            if dec < at:
                return theirs, "accepted"            # приняли цену магазина, потом поправили рукой
        elif abs(dec - at) <= PROPOSAL_NEAR:
            ours = _pos(r.get("ours"))
            if ours is None:
                return None, "proposal"              # своей цены тогда не было
            if not db._same_val(ours, new):
                return ours, "proposal"
        elif dec < at:
            # Ту же цену магазина приняли раньше, потом от неё ушли и вернулись
            # рукой: с какой цены вернулись — не записано нигде.
            return None, ""
    base = _pos(sheet.get(pid))
    if base and at and at >= SHEET_SINCE and not db._same_val(base, new):
        return base, "sheet"
    return None, ""


async def _seed_sources() -> tuple:
    """(предложения магазина по позициям, прайс с листа)."""
    import stock_value                               # он сам тянет этот модуль — берём на месте
    props = ((await db.setting_get(stock_value.PROPOSALS_KEY)) or {}).get("rows") or {}
    return props, stock_value._sheet_cost()


async def _changes_seed() -> None:
    """Первый взгляд в историю: ручные нормы и ручные закупочные цены, какие уже
    стоят, ложатся записями со своей датой — иначе история начиналась бы с
    пустого листа, хотя решения уже приняты. Один раз, отметка в app_settings.
    «Было» закупочной цене дописывает следом _changes_seed_old."""
    if await db.setting_get("stock_changes_seed"):
        return
    now = datetime.now(timezone.utc)
    cat = _catalog()
    try:
        d = db._db_or_none()
        if d is None:
            return
        for r in await d.stock_norms.find({}).to_list(length=5000):
            p = cat.get(r.get("product_id")) or {}
            await d.stock_changes.insert_one({
                "kind": "norm", "product_id": r.get("product_id"),
                "name": p.get("name", r.get("product_id")), "unit": _unit(p) if p else 1,
                "old": None, "new": r.get("norm"), "by": "старший", "how": "hand",
                "district": r.get("district") or "", "field": "",
                "at": _at_of(r.get("at")) or now, "n": 1, "seed": True})
        for pid, v in (await db.cost_overrides()).items():
            p = cat.get(pid) or {}
            await d.stock_changes.insert_one({
                "kind": "cost", "product_id": pid, "name": p.get("name", pid),
                "unit": _unit(p) if p else 1, "old": None, "new": (v or {}).get("price"),
                "by": (v or {}).get("by_name") or "старший", "how": "hand",
                "district": "", "field": "", "at": _at_of((v or {}).get("at")) or now,
                "n": 1, "seed": True})
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] история норм и прайса не засеяна: {e}")
        return
    await db.setting_set("stock_changes_seed", {"at": now.isoformat()})


async def _changes_seed_old(_app=None) -> None:
    """Засев уже сделан прежним кодом, без «было», — дописать его записям
    закупочной цены один раз (отметка в app_settings): при старте сервера и,
    если тогда не вышло, при первом взгляде в историю. Трогает только записи
    засева с пустым «было» и только два поля — old и old_src (откуда взято);
    цена, дата, автор и подпись «вручную» остаются как были. Не бросает."""
    try:
        if await db.setting_get(SEED_OLD_KEY) or not await db.setting_get("stock_changes_seed"):
            return
        d = db._db_or_none()
        if d is None:
            return
        props, sheet = await _seed_sources()
        got = {"proposal": 0, "accepted": 0, "sheet": 0}
        miss, none, total = [], [], 0
        for r in await d.stock_changes.find({"kind": "cost", "seed": True}).to_list(length=5000):
            if r.get("old") is not None:
                continue
            total += 1
            pid = r.get("product_id") or ""
            old, src = _seed_cost_old(pid, r.get("new"), _at_of(r.get("at")), props, sheet)
            if src:
                await d.stock_changes.update_one({"_id": r["_id"]}, {"$set": {"old": old, "old_src": src}})
            if old is not None:
                got[src] += 1
            elif src:
                none.append(pid)                     # знаем: своей цены до неё не было
            else:
                miss.append(pid)                     # узнать неоткуда
        now = datetime.now(timezone.utc)
        await db.setting_set(SEED_OLD_KEY, {"at": now.isoformat(), "total": total, **got,
                                            "none": none, "miss": miss})
        log.info(f"[stock] история прайса: записей до начала истории без «было» — {total}; дописано "
                 f"{sum(got.values())} (из предложений магазина {got['proposal']}, после принятой цены "
                 f"магазина {got['accepted']}, по прайсу магазина {got['sheet']}); цены до правки не было — "
                 f"{len(none)}" + (" (" + ", ".join(none) + ")" if none else "")
                 + f"; не нашлось — {len(miss)}" + (" (" + ", ".join(miss) + ")" if miss else ""))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] «было» в истории прайса не дописано: {e}")


@require_owner
async def handle_changes(request):
    """GET /api/owner/stock/changes?kind=norm|price&days=90&limit=300 — история
    норм или прайса (закупка и продажа), новые сверху. Без kind — только счёт
    за days дней: числа «в месяц» на плитках «Склада»."""
    kind = (request.query.get("kind") or "").strip()
    try:
        days = max(1, min(400, int(request.query.get("days") or 30)))
    except ValueError:
        days = 30
    since = datetime.now(timezone.utc) - timedelta(days=days)
    await _changes_seed()
    await _changes_seed_old()
    if kind not in ("norm", "price"):
        return web.json_response({"days": days, **(await db.stock_changes_count(since))},
                                 headers=CORS_HEADERS)
    try:
        limit = max(1, min(1000, int(request.query.get("limit") or 300)))
    except ValueError:
        limit = 300
    out = []
    for r in await db.stock_changes(kind, since, limit):
        at = _at_of(r.get("at"))
        out.append({"id": r["_id"], "kind": r.get("kind") or "", "at": at.isoformat() if at else "",
                    "by": r.get("by") or "", "how": r.get("how") or "",
                    "district": r.get("district") or "",
                    "district_code": OFFICE_CODES.get(r.get("district") or "", ""),
                    "product_id": r.get("product_id") or "", "name": r.get("name") or "",
                    "unit": int(r.get("unit") or 1), "field": r.get("field") or "",
                    "old": r.get("old"), "new": r.get("new"), "n": int(r.get("n") or 1)})
    return web.json_response({"kind": kind, "days": days, "changes": out}, headers=CORS_HEADERS)


# ── сводка дня ───────────────────────────────────────────────────────────────
@require_owner
async def handle_status(request):
    day = (request.query.get("day") or "").strip() or _biz_day()
    counts = await db.get_stock_counts_for_day(day)
    by_d = {c["district"]: c for c in counts}
    try:
        await audit_sync_pending()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] состояние не сверено: {e}")
    auds = await db.audits_by_day(day)
    # Ревизия привязана ко дню, и начатая вчера сегодня пропадала бы с экрана
    # вместе со всеми сканами (владелец, 23 сен 2026). Говорим о ней здесь же:
    # район покажет её отдельной строкой и откроет ТЕМ ЖЕ днём — считали вчера,
    # значит и сверять надо со вчерашним складом.
    try:
        old = await db.audits_unfinished(day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] незавершённые не прочитаны: {e}")
        old = {}
    scans = {}
    for oid, a in old.items():
        try:
            scans[oid] = (await db.audit_scan_stats(oid, a.get("day", ""))).get("total", 0)
        except Exception:                            # noqa: BLE001
            scans[oid] = 0
    districts = [{
        "id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES.get(oid, oid),
        "done": oid in by_d,
        # Ревизия за этот день: idle / running / pending / closed.
        "audit": _audit_view(auds.get(oid))["state"] if auds.get(oid) else "idle",
        # Незавершённая с прошлых дней — когда начали и сколько уже насчитали.
        **({"audit_open": {"day": old[oid].get("day", ""),
                           "date": audit_date(old[oid]),
                           "started_at": old[oid].get("started_at", ""),
                           "scans": scans.get(oid, 0)}}
           if oid in old and oid not in auds else {}),
        "first_time": bool((by_d.get(oid) or {}).get("first_time")),
        "short_qty": int((by_d.get(oid) or {}).get("short_qty") or 0),
        "short_aed": int((by_d.get(oid) or {}).get("short_aed") or 0),
        "counted_at": (by_d.get(oid) or {}).get("counted_at", ""),
    } for oid in OFFICE_IDS]
    # Сколько списаний ждёт решения — здесь, а не в своём разделе: панель учёта
    # тянет этот ответ и так, а список списаний вместе с превью снимков весит
    # мегабайты и ради одного числа его грузить незачем.
    try:
        pend = len(await db.writeoff_pending(limit=200))
    except Exception as e:
        log.warning(f"[stock] очередь списаний не посчитана: {e}")
        pend = 0
    return web.json_response({
        "day": day,
        "done": sum(1 for d in districts if d["done"]), "total": len(districts),
        "short_aed": sum(d["short_aed"] for d in districts),
        "short_qty": sum(d["short_qty"] for d in districts),
        "writeoff_pending": pend,
        "districts": districts,
    }, headers=CORS_HEADERS)


# ── ревизия сканированием ───────────────────────────────────────────────────
# Ревизия отвечает на вопрос «что лежит на полке», и честнее камеры на него не
# отвечает ничто: галочка означает «посмотрел», а код означает «вот эта самая
# бутылка, и вот она здесь». Поэтому проход камерой идёт по всему району
# подряд, без выбора позиции: каждый код сам находит свою строку, а то, чего
# камера не увидела, остаётся недостачей.
#
# Вердикт считает сервер, а не приложение: правило одно на всех, и подменить
# его с телефона нельзя.
#
#   ok       наша бутылка, заведена на этой точке — так и должно быть
#   other    наша, но числится на другом районе: физически она здесь, значит
#            здесь и считаем, а расхождение по бумагам показываем глазами
#   written  списанная бутылка на полке: либо списали зря, либо не ту
#   sold     ушла с заказом, а лежит здесь — то же самое, вопрос к учёту
#   alien    в реестре нет вовсе: код с чужой наклейки или бутылка, которую
#            не завели. Такую в счёт не берём — приписать её некуда
def _scan_verdict(doc: dict, district: str) -> str:
    if not doc:
        return "alien"
    st = (doc.get("status") or "active").strip()
    # Убранная из реестра — для пересчёта та же чужая: в остатке её нет, и
    # приписать её некуда. Так же на неё смотрит проверка бутылки у оператора.
    if st == "deleted":
        return "alien"
    if st == "written":
        return "written"
    if (doc.get("district") or "").strip() != district:
        return "other"
    return "sold" if st == "sold" else "ok"


def _in_audit(at, a: dict) -> bool:
    """Момент at — внутри идущей ревизии a: после её начала, пока не завершена
    и не отменена. Так узнают код, внесённый руками по ходу ревизии."""
    if not a or not a.get("started_at") or a.get("finished_at") or a.get("dropped_at"):
        return False
    t = at if isinstance(at, datetime) else _dt_of(str(at or ""))
    s = _dt_of(str(a.get("started_at") or ""))
    if not t or not s:
        return False
    if t.tzinfo is None:
        t = t.replace(tzinfo=timezone.utc)
    return t >= s


def _scan_fields(doc: dict | None, district: str) -> dict:
    """Что скан ревизии говорит о коде — по нынешней записи реестра."""
    v = _scan_verdict(doc, district)
    if v == "alien":
        return {"verdict": v, "product_id": "", "product_name": "", "label": "", "home": "", "qty": 1.0}
    doc = doc or {}
    pid = doc.get("product_id") or ""
    return {"verdict": v, "product_id": pid,
            "product_name": doc.get("product_name") or (_catalog().get(pid) or {}).get("name", ""),
            "label": doc.get("label") or "", "home": doc.get("district") or "",
            "qty": float(doc.get("qty") or 1)}


async def _audit_recode(district: str, day: str, codes=None) -> int:
    """Сканы идущей ревизии — вслед за реестром (codes — только эти коды).

    Код удалили — бутылки на складе больше нет: её скан уходит из прохода в
    архив (audit_scans_dropped, причина deleted), иначе ревизия нашла бы
    излишком то, что сняли руками. Код вернули — скан возвращается в свою
    минуту, с тем названием, под которым внесли. Бутылка, которую до удаления
    успели увезти отсюда, под камерой стояла честно — её скан остаётся. Скан,
    сделанный уже после удаления, — код не из реестра, как и был. И код,
    запись которого стёрла отмена (внесли или приняли и тут же отменили), —
    тоже: вернутся к нему — скан снова получит свою позицию."""
    n, now_iso = 0, datetime.now(timezone.utc).isoformat()
    marks = (await db.audit_scan_marks(district, day) if codes is None else
             {k[2]: v for k, v in (await db.audit_scans_at([(district, day, c) for c in codes])).items()})
    уехал = lambda d, с: any((m.get("from") or "") == district and (_aware(m.get("at")) or с) > с
                            for m in d.get("moves") or [])
    убрать = []
    for code, d in (await db.qr_deleted_of(list(marks))).items():
        m, снят = marks[code], _aware(d.get("del_at"))
        if not снят or not m.get("at"):
            continue
        if m["at"] > снят:
            if m.get("verdict") != "alien":          # возврат отменили — код снова не из реестра
                n += bool(await db.audit_scan_update(district, day, code, _scan_fields(None, district)))
        elif (d.get("district") or "") == district or (m.get("verdict") == "other" and not уехал(d, m["at"])):
            убрать.append(code)
    for code in codes or ():
        if code in marks and marks[code].get("verdict") != "alien" and not await db.qr_get(code):
            n += bool(await db.audit_scan_update(district, day, code, _scan_fields(None, district)))
    if убрать:
        n += await db.audit_scans_archive_codes(district, day, убрать, now_iso, "deleted")
        log.info(f"[audit] {district} {day}: код удалён — из прохода убрано сканов: {len(убрать)}")
    for rec in await db.audit_scans_gone(district, day, codes):
        doc = await db.qr_get(str(rec.get("code") or ""))
        if _scan_verdict(doc, district) == "alien":
            continue
        # Здесь бутылка стоит, если её сюда и вернули, — или удаление
        # отменили: жизнь у кода та же, что была под камерой.
        born, at = _code_home(doc)[0], _aware(rec.get("at"))
        if (doc.get("district") or "") == district or (born and at and born <= at):
            n += bool(await db.audit_scan_back(rec, _scan_fields(doc, district)))
    return n


async def audit_code_sync(code: str) -> None:
    """Код удалили, вернули или отменили то и другое — идущие ревизии всех
    районов узнают об этом сразу: скан удалённого уходит из прохода и
    возвращается с ним (_audit_recode), а скан «кода нет в реестре» получает
    свою позицию (_audit_refresh_alien). Завершённых не трогаем: их снимок
    записан, и дальше остаток двигает само событие (_life_book). Реестр к этой
    минуте уже записан, поэтому сбой здесь — строка в журнале, а не отказ:
    лист и завершение ревизии поправят скан сами (_audit_recode)."""
    base_drop()
    try:
        идут = await db.audits_open()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] идущие ревизии не прочитаны, скан {code[:40]} не поправлен: {e}")
        return
    for a in идут:
        где, ключ = str(a.get("district") or ""), str(a.get("day") or "")
        try:
            await _audit_recode(где, ключ, [code])
            await _audit_refresh_alien(где, ключ, a, [code])
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] {где} {ключ}: скан {code[:40]} не поправлен: {e}")
    base_drop()


def _by_hand(doc: dict | None) -> bool:
    """Последний раз код внесли кнопкой «Внести новый товар» — впервые или
    заново, после удаления."""
    doc = doc or {}
    return (doc.get("re_src") if doc.get("re_at") else doc.get("src")) == "new"


async def _back_counted(code: str) -> bool:
    """Код внесли заново, и удаление перед этим сняло бутылку с нынешнего
    остатка. Тогда возврат — обычный плюс, и наклейкой на ревизии (found) он
    быть не может: минус уже вычтен, без плюса бутылка пропала бы."""
    ряд = (await _lives_now(codes=[code])).get(code) or []
    return len(ряд) > 1 and ряд[-1]["back"] and bool(ряд[-2]["out"])


async def _stuck_now(code: str, doc: dict | None, a: dict) -> bool:
    """Наклейка на ревизии: код внесли руками по ходу идущей ревизии a, а
    бутылка — под её камерой (владелец, 4 ноя 2026; audit_found). Внесли на
    другой район и привезли сюда — не наклейка: плюс стоит там, и без него
    переезд снял бы с того района чужую единицу (20 дек 2026)."""
    if not _by_hand(doc) or (doc or {}).get("found"):
        return False
    когда, где, _ = _code_home(doc)
    if not _in_audit(когда, a) or где != (a.get("district") or ""):
        return False
    return not ((doc or {}).get("re_at") and await _back_counted(code))


def _scan_state(district: str, day: str, counts: dict, odd: list,
                stats: dict, cat: dict) -> dict:
    """Состояние прохода — одинаковое и после скана, и при открытии экрана."""
    return {
        "district": district, "day": day, **stats,
        "counts": counts,
        "positions": len(counts),
        "odd": [{"code": o.get("code", ""), "verdict": o.get("verdict", ""),
                 "label": o.get("label", ""),
                 "name": o.get("product_name", "") or
                         (cat.get(o.get("product_id") or "") or {}).get("name", ""),
                 "at": _iso_of(o.get("at"))} for o in odd],
    }


# Сколько бутылок одного чужого района подряд — повод остановить сканер и
# спросить, ту ли полку считают.
AUDIT_FOREIGN_RUN = 5


def _senior_audit(handler):
    """Ручка меняет ревизию старшего. Ревизия водителя — другая запись со своим
    ключом (db.audit_is_driver): склад она не меняет, ведёт её водитель, а
    старший её только смотрит (handle_audit_report, handle_audit_seen). Ключ
    приходит из запроса, поэтому отказ — здесь, до самой ручки."""
    @wraps(handler)
    async def wrapped(request):
        try:
            body = await request.json()
        except Exception:                            # noqa: BLE001  (не разобрался — ответит сама ручка)
            body = None
        if isinstance(body, dict) and db.audit_is_driver(body.get("day")):
            return web.json_response({"error": "driver_audit"}, status=409, headers=CORS_HEADERS)
        return await handler(request)
    return wrapped


def audit_code(raw) -> str:
    """Код с крышки без пробелов и переносов, не длиннее 120 знаков."""
    import re as _re
    return _re.sub(r"\s+", "", str(raw or ""))[:120]


def audit_shut(a: dict | None) -> str:
    """Почему в эту ревизию не сканируют; пусто — сканируют.

    Сканируют от «Начать» до «Завершить» или «Отменить». Скан в завершённую
    ложится мимо её итога: снимок и расхождения уже записаны, а бутылка встаёт
    только подходом (B3, 8 ноя 2026: 158 сканов после завершения). Скан в
    отменённую уйдёт в архив со следующим «Начать», скан в не начатую
    достался бы той ревизии, которую начнут на этом ключе. Сканер при этом
    говорил «посчитана» (21 дек 2026) — человек у полки верил, что бутылка в
    счёте. Отказ один у старшего и у водителя (driver_audit._closed)."""
    a = a or {}
    if a.get("finished_at"):
        return "finished"
    return "" if a.get("started_at") and not a.get("dropped_at") else "not_started"


def _scan_rid(raw) -> str:
    """Метка одного скана с телефона: по ней узнают его повтор (audit_scan)."""
    return re.sub(r"[^A-Za-z0-9_-]", "", str(raw or ""))[:24]


async def audit_scan(district: str, day: str, code: str, by: int, by_name: str = "",
                     ses: str = "", rid: str = "") -> dict:
    """Записать бутылку в проход — одно и то же у старшего в STAR и у водителя
    района (владелец, 19 сен 2026: «можем водителям тоже сделать кнопку
    ревизия»). district уже проверен вызывающим, code — очищен (audit_code).

    rid — метка этого скана. Запрос мог дойти, а ответ — нет: телефон шлёт тот
    же скан ещё раз, с той же меткой. Это не «уже посчитана» — это он и есть,
    и отвечаем как в первый раз (new). Без метки повтор неотличим от второго
    наведения, и человек на плохой связи видел жёлтое на бутылке, которую сам
    только что посчитал."""
    doc = await db.qr_get(code)
    verdict = _scan_verdict(doc, district)
    pid = (doc or {}).get("product_id") or ""
    cat = _catalog()
    p = cat.get(pid) or {}
    rec = {
        "at": datetime.now(timezone.utc), "by": by,
        "product_id": pid if verdict != "alien" else "",
        "product_name": (doc or {}).get("product_name") or p.get("name", ""),
        "label": (doc or {}).get("label") or "",
        "verdict": verdict,
        "home": (doc or {}).get("district") or "",
        # Сколько единиц за этим кодом: бутылка 1, код пива 0.5.
        "qty": float((doc or {}).get("qty") or 1),
    }
    if by_name:
        rec["by_name"] = by_name
    # Подход: один заход в сканер — одна метка (см. db.audit_sessions).
    ses = re.sub(r"[^A-Za-z0-9_-]", "", str(ses or ""))[:24]
    if ses:
        rec["ses"] = ses
    rid = _scan_rid(rid)
    if rid:
        rec["rid"] = rid
    # Код внесли руками уже по ходу этой ревизии, и вот он под камерой:
    # наклейка на ревизии — бутылка в счёте прохода, приходом её не считать
    # (владелец, 4 ноя 2026; см. audit_found).
    if verdict == "ok" and _by_hand(doc) and not (doc or {}).get("found"):
        a = await db.audit_get(district, day) or {}
        if await _stuck_now(code, doc, a) and await db.qr_mark_found(code, district, day, rec["at"]):
            base_drop()
            log.info(f"[audit] {district} {day}: {(doc or {}).get('label') or code[:40]} внесён по ходу "
                     f"ревизии и отсканирован — наклейка на ревизии, не приход")
    fresh = await db.audit_scan_add(district, day, code, rec)
    if not fresh and rid and await db.audit_scan_rid(district, day, code) == rid:
        fresh = True                                 # тот же скан пришёл второй раз
    counts = await db.audit_scan_counts(district, day)
    unit = _unit(p) if p else 1
    if verdict == "alien":
        log.warning(f"[audit] {district}: код не из реестра — {code[:40]}")
    # Бутылки одного чужого района подряд — считают не ту полку (12 ноя 2026
    # полку JVC 25 минут сканировали в ревизии B2: 382 скана, программа
    # молчала). Сколько таких подряд на хвосте прохода — в ответе: сканер
    # старшего по нему останавливается и спрашивает (owner: audForeign).
    хвост = 0
    if verdict == "other" and rec["home"] in OFFICE_IDS:
        try:
            хвост = len(await db.audit_foreign_tail(district, day, rec["home"]))
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] хвост чужих сканов не посчитан ({district}): {e}")
        if хвост == AUDIT_FOREIGN_RUN:
            log.warning(f"[audit] {district} {day}: подряд {хвост} бутылок с "
                        f"{OFFICE_CODES.get(rec['home'], rec['home'])} — похоже, считают не ту полку")
    return {
        "ok": True, "new": fresh, "code": code, "verdict": verdict,
        "product_id": pid, "name": (doc or {}).get("product_name") or p.get("name", ""),
        "label": (doc or {}).get("label") or "",
        "home": (doc or {}).get("district") or "",
        "home_code": OFFICE_CODES.get((doc or {}).get("district") or "", ""),
        "home_name": OFFICE_NAMES.get((doc or {}).get("district") or "", ""),
        "foreign_run": хвост, "foreign_stop": AUDIT_FOREIGN_RUN,
        # Счёт по позиции — в единицах склада: коды несут qty, у пива это
        # коробки и полкоробки.
        "count": _num(counts.get(pid) or 0),
        "unit": unit,
        "total": _num(sum(counts.values())),
        "positions": len(counts),
    }


@require_owner
@_senior_audit
async def handle_audit_scan(request):
    """Записать бутылку в проход. body: {district, code, day?, ses?, rid?}

    Повтор — не ошибка человека, а обычное дело: камера легко ловит ту же
    крышку дважды. Поэтому отвечаем спокойно и говорим, что эта бутылка уже
    посчитана; вставить её вторым разом всё равно нельзя — ключ занят.

    Ревизия не идёт (завершена, отменена, не начата) — 409 с причиной
    (audit_shut): сканер старшего закрывается и говорит почему, а страница,
    открытая до 21 дек 2026, на такой ответ пишет «не сохранилось»."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = str(body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or await audit_now(district)
    code = audit_code(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    a = await db.audit_get(district, day)
    нет = audit_shut(a)
    if нет:
        return web.json_response({"error": нет, "audit": _audit_view(a)}, status=409, headers=CORS_HEADERS)
    return web.json_response(
        await audit_scan(district, day, code, request["owner_id"],
                         str(body.get("as") or "").strip()[:60], str(body.get("ses") or ""),
                         str(body.get("rid") or "")),
        headers=CORS_HEADERS)


async def audit_scan_state(district: str, day: str) -> dict:
    return _scan_state(district, day, await db.audit_scan_counts(district, day),
                       await db.audit_scan_odd(district, day),
                       await db.audit_scan_stats(district, day), _catalog())


@require_owner
async def handle_audit_scan_state(request):
    """Что уже насчитал проход. Экран открывается не с нуля: ревизию прерывают
    и возвращаются к ней, и человек должен видеть, продолжает он счёт или
    начинает заново."""
    district = (request.query.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = (request.query.get("day") or "").strip() or await audit_now(district)
    return web.json_response(await audit_scan_state(district, day), headers=CORS_HEADERS)


async def audit_scan_undo(district: str, day: str, code: str) -> dict:
    ok = await db.audit_scan_del(district, day, code)
    # Скан снят — наклейка на ревизии, если это была она, снова обычный приход:
    # в счёте прохода бутылки больше нет, а на полке она есть.
    if ok and await db.qr_unmark_found(code, district, day):
        base_drop()
    counts = await db.audit_scan_counts(district, day)
    return {"ok": ok, "code": code, "total": sum(counts.values()), "positions": len(counts)}


@require_owner
@_senior_audit
async def handle_audit_scan_undo(request):
    """Убрать бутылку из прохода — ту, которую только что записали зря.

    Убираем конкретный код, а не «последний по базе»: район могут проходить
    вдвоём, и последним окажется чужой скан. Ревизия не идёт — 409, как у
    скана: из завершённой сканы не вынимают, её подходы — часть отчёта."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = str(body.get("district") or "").strip()
    day = str(body.get("day") or "").strip() or await audit_now(district)
    code = audit_code(body.get("code"))
    a = await db.audit_get(district, day)
    нет = audit_shut(a)
    if нет:
        return web.json_response({"error": нет, "audit": _audit_view(a)}, status=409, headers=CORS_HEADERS)
    return web.json_response(await audit_scan_undo(district, day, code), headers=CORS_HEADERS)


async def audit_foreign_drop(district: str, day: str, home: str, by_name: str = "") -> tuple:
    """Считали не ту полку: убрать из прохода хвост — сканы подряд с одного
    чужого района home. (код, ответ)

    Оставлять их нельзя: чужие коды в итоге ревизии — излишек, и «Внести на
    район» перевезло бы сюда по бумагам полку соседнего района. Убираем в
    архив (audit_scans_dropped), не стирая, — как сканы отменённого захода."""
    if home not in OFFICE_IDS or home == district:
        return 400, {"error": "unknown_district"}
    a = await db.audit_get(district, day) or {}
    if a.get("finished_at"):
        return 409, {"error": "finished"}
    codes = await db.audit_foreign_tail(district, day, home)
    n = await db.audit_scans_archive_codes(district, day, codes,
                                           datetime.now(timezone.utc).isoformat(), "foreign")
    counts = await db.audit_scan_counts(district, day)
    log.info(f"[audit] {district} {day}: убран хвост чужой полки — {n} сканов с "
             f"{OFFICE_CODES.get(home, home)} (кем: {by_name})")
    return 200, {"ok": True, "removed": n, "codes": codes,
                 "total": _num(sum(counts.values())), "positions": len(counts)}


@require_owner
@_senior_audit
async def handle_audit_scan_foreign_drop(request):
    """Убрать из прохода сканы чужой полки (audit_foreign_drop).
    body: {district, day?, home, as?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = str(body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or await audit_now(district)
    st, res = await audit_foreign_drop(district, day, str(body.get("home") or "").strip(),
                                       str(body.get("as") or "")[:60])
    return web.json_response(res, status=st, headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_scan_reset(request):
    """Начать проход заново. Нужно редко и всегда по одной причине: посреди
    ревизии выяснилось, что считали не ту полку."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    district = str(body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or await audit_now(district)
    n = await db.audit_scan_clear(district, day)
    m = await db.qr_unfound_audit(district, day)       # наклейки на ревизии — снова приход
    if m:
        base_drop()
    log.info(f"[audit] {district} {day}: проход сброшен, снято {n}, наклеек на ревизии {m}")
    return web.json_response({"ok": True, "removed": n}, headers=CORS_HEADERS)


# ── ревизия: ожидаемое, лист, старт, завершение, решения ────────────────────
# Ревизия отвечает на вопрос «совпадает ли то, что числится, с тем, что
# лежит». Числится — по кодам: склад это внесённое кодами, а бутылки без кодов
# лежат отдельным красным долгом «QR код не внесён» и в ожидаемое не идут —
# камера их всё равно не увидит, и записать их недостачей было бы враньём.
# Лежит — то, что увидела камера: по коду, поштучно.
#
# Жизнь ревизии: начата → идёт проход → завершена (пересчёт записан) →
# закрыта, когда по недостаче решено, кто платит, а излишек внесён на район.
# Пока не закрыта — район горит «ждёт решения», и это намеренно: программа
# ведёт человека по шагам, а не оставляет расхождение висеть молча.
#
# Всё здесь — в бутылках. Остальной склад считает учётными единицами (у пива
# это ящик), но человек у полки сканирует бутылки, и в отчёте «не хватает 3»
# должно значить три бутылки. В пересчёт (stock_counts) итог записывается в
# единицах — тем же документом, что и раньше, чтобы заявка и стоимость склада
# читали его как обычный пересчёт.

def _bottles(units, unit: int) -> int:
    return int(round(float(units or 0) * unit))


async def _moves_since_count(district: str, cnt: dict, cat: dict) -> dict:
    """Перемещения после последнего пересчёта — в бутылках, со знаком.

    Основа заявки переездов не знает; для ревизии они обязательны: бутылка,
    увезённая вчера на B2, — не недостача на B5."""
    if not cnt or not cnt.get("day"):
        return {}
    since_at = str(cnt.get("counted_at") or "")
    out: dict = {}
    for m in await db.get_stock_transfers_since(_day_of(cnt["day"])):
        if since_at and str(m.get("at") or "") <= since_at:
            continue
        pid = m.get("product_id")
        if not pid or pid not in cat:
            continue
        q = float(m.get("qty") or 0)                     # переезды — в единицах
        if not q:
            continue
        if m.get("to") == district:
            out[pid] = out.get(pid, 0) + q
        if m.get("from") == district:
            out[pid] = out.get(pid, 0) - q
    return out


async def _audit_expected(district: str, day: str) -> tuple:
    """({позиция: числится бутылок}, {позиция: из них без кодов}, был ли пересчёт).

    Пересчёт был — от него, как основа заявки и стоимость склада: снимок +
    приход − продажи − списания, плюс переезды после снимка. Числится ВСЁ, что
    лежит, включая бутылки без кодов: владелец (16 сен 2026) — «у нас 16
    бутылок на районе, а не 2». Камера видит только заведённые кодами, поэтому
    рядом — сколько из числящегося без кодов; недостача считается от кодовых
    (см. _audit_lines). Пересчёта не было — от реестра, как лист."""
    cat = _catalog()
    day = _day_of(day)                 # основе склада нужен день, а не ключ ревизии
    base = await _district_base(day)
    b = base.get(district) or {}
    exp: dict = {}
    noqr: dict = {}
    if b.get("counted"):
        # Точный остаток, до полкоробки: `have` режется до целого, и у пива
        # полкоробки (12 банок) пропадали из «числится» — 1333 вместо 1393.
        have = b.get("have_exact") or b.get("have") or {}
        detail: dict = {}
        try:
            import qr_routes
            await qr_routes.unscanned_by_district(None, detail)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] невнесённые не посчитаны ({district}): {e}")
        miss = detail.get(district) or {}
        # Переезды после пересчёта основа уже применила (_moved_after) —
        # прибавлять их здесь второй раз нельзя.
        for pid, p in cat.items():
            n = max(0.0, float(have.get(pid) or 0))
            noqr[pid] = _num(min(n, float(miss.get(pid) or 0)))
            exp[pid] = _num(n)
        return exp, noqr, True
    reg = await _registry_was(district, day)
    sold = await _sold(day, district)
    mv = _moves_by_pid(await db.get_stock_transfers(day), district)
    for pid, p in cat.items():
        v = float(reg.get(pid) or 0) + float(mv.get(pid) or 0) - float(sold.get(pid) or 0)
        exp[pid] = _num(max(0.0, v))
        noqr[pid] = 0
    return exp, noqr, False


async def _audit_lives(district: str, since) -> tuple:
    """(приход, переезды не в счёт) района после момента since — по кодам,
    которые убирали или вносили заново (_life_book), вдобавок к db.income_codes.

    Удаление ревизия назад не отматывает: бутылки нет ни в «числится», ни в
    проходе (_audit_recode) — искать на полке нечего. Поэтому и то, чем она
    сюда попала после since — приход, переезд, — вместе с удалением даёт ноль,
    и отматывать его нельзя: «числится» стало бы меньше на бутылку, которой в
    нём уже нет."""
    приход, мимо = [], set()
    for code, ряд in (await _lives_now(since)).items():
        for L in ряд:
            снята = bool(L["out"].get(district))
            if снята and L["at_end"] == district:
                мимо |= {m["tid"] for m in L["moves"] if m["tid"]}
            if L["home"] == district and L["in"] and not снята and L["start"] > since:
                приход.append({"code": code, "pid": L["pid"], "src": L["src"], "at": L["start"],
                               "qty": L["in"]})
    return приход, мимо


async def _audit_income(district: str, since) -> tuple:
    """(приход кодами района после since — поимённо и по времени, номера
    переездов не в счёт)."""
    приход, мимо = await _audit_lives(district, since)
    return sorted(await db.income_codes(district, since) + приход, key=lambda c: c["at"]), мимо


async def _audit_after(district: str, since_dt, seen: set = None) -> dict:
    """{позиция: [(момент, ±единиц), …]} — всё, что случилось с полкой района
    ПОСЛЕ момента: продажи (−), приёмка по кодам (+), внесённое руками (+),
    переезды (±), списания (−). Удалённые коды — не события: см. _audit_lives.

    Нужно ревизии, чтобы отмотать остаток назад к моменту подсчёта.

    seen — коды, которые камера этой ревизии видела. Приход таким кодом назад
    не отматывается: бутылка под камерой, она в счёте прохода, и в «числится»
    ей место — иначе код, принятый по ходу ревизии и тут же отсканированный,
    выходил излишком."""
    if not since_dt:
        return {}
    ev: dict = {}
    def add(pid, at, dq):
        if pid and at and dq:
            ev.setdefault(pid, []).append((at, float(dq)))
    cat = _catalog()
    try:
        # Момент продажи берём по ПРИНЯТИЮ заказа, а не по отметке «доставлен»:
        # бутылку снимают с полки, когда заказ приняли, а галочку водитель
        # ставит когда придётся — бывает, что через час. Отмотай мы по галочке,
        # и бутылка, уехавшая до подсчёта, вернулась бы в «числится» и стала
        # выдуманной недостачей. Продажа, начатая ДО подсчёта, назад не
        # отматывается (_left_shelf: заказ, ждавший принятия, ещё на полке).
        since_iso = since_dt.astimezone(timezone.utc).isoformat().replace("+00:00", "")
        for o in await db.sold_since(since_iso):
            if _stock_office(o) != district:
                continue
            ts = _left_shelf(o)
            if not ts:
                continue
            for it in (o.get("items") or []):
                pid, q = sale_item(it, cat)
                if pid and q:
                    add(pid, ts, -q)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] продажи после подсчёта не прочитаны ({district}): {e}")
    мимо: set = set()
    try:
        # Приёмка по кодам и внесённое руками — поимённо (_audit_income).
        приход, мимо = await _audit_income(district, since_dt)
        for c in приход:
            if seen and c["code"] in seen:
                continue
            add(c["pid"], c["at"], c["qty"])
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] приход после подсчёта не прочитан ({district}): {e}")
    try:
        counts = {district: await db.get_last_stock_count(district, before_day=None)}
        moved = await _moved_after(counts, {district: since_dt}, skip=мимо)
        for pid, rows in (moved.get(district) or {}).items():
            for at, q in rows:
                add(pid, at, q)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] переезды после подсчёта не прочитаны ({district}): {e}")
    try:
        for pid, rows in (await db.writeoff_events(district, since_dt)).items():
            for at, q in rows:
                add(pid, at, -q)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] списания после подсчёта не прочитаны ({district}): {e}")
    for rows in ev.values():
        rows.sort(key=lambda e: e[0])
    return ev


def _roll_back(now_qty: float, events: list, t) -> float:
    """Сколько числилось в момент t: от сегодняшней цифры отматываем назад всё,
    что случилось после него. Ниже нуля не уходим — столько на полке и не было."""
    v = float(now_qty or 0)
    for at, dq in events or ():
        if at > t:
            v -= dq
    return max(0.0, v)


def _gone_after(events: list, t, until=None) -> float:
    """Сколько единиц УШЛО с полки, пока позицию ещё считали: продажи,
    переезды в другой район, бой между первым и последним её сканом.

    Ушедшее — доказательство, что бутылка на полке была. Владелец, 23 сен 2026:
    «он не успел просто досканировать, спать ушёл… я не сказал, что он
    отсканировал всё, что было на полке». Продали — значит она там стояла,
    даже если камера до неё не дошла, и пропавшей её звать нельзя.

    Но только пока позицию считали. Ревизия JVC 31 окт 2026 простояла
    открытой двое суток, и продажи следующих смен «простили» 7,5 единиц
    недостачи, которую листок владельца подтвердил: камера досканировала
    всё, а бутылки ушли уже с посчитанной полки. Владелец, 3 ноя 2026:
    зачёт — до последнего скана. Продано после того, как камера с этой
    позиции ушла, — продано из посчитанного, и недостачу это не объясняет."""
    return sum(-dq for at, dq in (events or ())
               if at > t and (until is None or at <= until) and dq < 0)


async def _guard_pending(district: str, cat: dict) -> dict:
    """{позиция: [(момент расхода, единиц), …]} — бутылки района, отданные
    охране и ждущие решения старшего. Единиц — сколько несёт код (у пива
    наклейка — полкоробки). Код, который уже ушёл из реестра другим путём,
    не в счёт: его в «числится» и так нет."""
    out: dict = {}
    for e in await db.guard_pending_codes():
        doc = await db.qr_get(e["code"]) or {}
        if (doc.get("status") or "active").strip() != "active":
            continue
        if (doc.get("district") or e.get("district") or "").strip() != district:
            continue
        pid = doc.get("product_id") or e.get("bottle_id") or ""
        p, at = cat.get(pid), _dt_of(e.get("at") or "")
        if not p or not at:
            continue
        out.setdefault(pid, []).append((at, float(code_units(doc, p))))
    return out


async def _audit_unseen_income(district: str, day: str, marks: dict, scanned: set) -> dict:
    """{позиция: единиц} — приход кодами после начала ревизии, которого камера
    не видела, по позициям БЕЗ единого скана: приёмка, «внести новый товар»,
    переезд по коду на район."""
    a = await db.audit_get(district, day) or {}
    started = _aware(a.get("started_at"))
    if not started or a.get("finished_at") or a.get("dropped_at"):
        return {}
    out: dict = {}
    приход, мимо = await _audit_income(district, started)
    for c in приход:
        if c["pid"] in scanned or c["code"] in marks:
            continue
        out[c["pid"]] = out.get(c["pid"], 0.0) + float(c["qty"])
    for m in await db.stock_transfers_after(started.astimezone(timezone.utc).isoformat()):
        pid, code, at = m.get("product_id"), str(m.get("code") or ""), _dt_of(m.get("at") or "")
        if m.get("to") != district or not pid or pid in scanned or not code or code in marks:
            continue
        if str(m.get("_id") or "") in мимо:
            continue
        if not at or at <= started:
            continue
        try:
            out[pid] = out.get(pid, 0.0) + float(m.get("qty") or 0)
        except (TypeError, ValueError):
            continue
    return out


async def _audit_in_transit(district: str) -> list:
    """Заказы в пути с полки района: [(номер, ушли с полки, {позиция: единиц},
    числит ли их склад), …].

    Заказ приняли — бутылки уехали с водителем, а склад вычтет их, только
    когда заказ отметят «доставлен». Пока заказ в пути, камера ревизии бутылку
    не видит, а склад считает её на полке: ревизия звала её недостачей, а
    снимок, записанный без неё, после доставки терял её второй раз (глубокая
    проверка ревизии, 6 дек 2026; владелец: «да, чини»).

    Склад числит заказ, если бутылки ушли после его пересчёта — или если
    пересчёт вписал их сам (fly: ревизия вернула в снимок заказы, которые
    тогда были в пути). Ушли раньше и не вписаны — пересчёт их не видел, и в
    складе их нет. Пересчёта нет — склад от реестра, сюда не смотрим."""
    cnt = await db.get_last_stock_count(district, before_day=None) or {}
    edge = _dt_of(str(cnt.get("counted_at") or ""))
    if not edge:
        return []
    orders = await db.orders_in_transit()
    if not orders:
        return []
    try:
        import config_staff as _staff
    except Exception:                                # noqa: BLE001
        _staff = None
    if _staff is not None:
        try:
            await _staff.sync()            # полка — район водителя по живому реестру
        except Exception as e:                       # noqa: BLE001
            log.debug(f"[audit] реестр водителей не перечитан: {e}")
    fly = {str(x) for x in (cnt.get("fly") or [])}
    cat = _catalog()
    out = []
    for o in orders:
        # Полка — как при отметке «доставлен»: район водителя, который везёт.
        office = str(o.get("stock_office") or (_staff.stock_office(o.get("driver"), o.get("office_id"))
                                              if _staff is not None else "")
                     or o.get("office_id") or "")
        if office != district:
            continue
        ушли = _left_shelf(o)
        if not ушли:
            continue
        items: dict = {}
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if pid and q:
                items[pid] = items.get(pid, 0.0) + q
        if items:
            номер = str(o.get("order_id") or "")
            out.append((номер, ушли, items, ушли > edge or (bool(номер) and номер in fly)))
    return out


def _transit_split(transit: list, spans: dict) -> tuple:
    """Заказы в пути по позициям, относительно её сканов (_zone):
      до     — ушли раньше, чем камера дошла до позиции (или её не
               сканировали), и склад их числит: «числится» без них;
      до_все — то же, числит склад или нет: снимок их вернёт, склад вычтет
               их при доставке;
      пока   — ушли, пока позицию считали: ушло, пока считали.
    Ушли после последнего скана позиции — камера их посчитала, не трогаем."""
    до, до_все, пока = {}, {}, {}
    for _, at, items, числит in transit or ():
        for pid, q in items.items():
            z = _zone(spans, pid, at)
            if z == "":
                до_все[pid] = до_все.get(pid, 0.0) + q
                if числит:
                    до[pid] = до.get(pid, 0.0) + q
            elif z == "A" and числит:
                пока[pid] = пока.get(pid, 0.0) + q
    return до, до_все, пока


async def _audit_waiting(district: str) -> list:
    """Списания района, ждущие решения, которые склад числит на полке:
    [{"wid", "pid", "q", "code", "at", "order"}, …], at — когда бутылка ушла
    с полки.

    Бой, брак, потерю водитель заявляет сразу, а со склада бутылка уходит,
    только когда владелец согласует (db.WRITEOFF_COUNTED). Камера ревизии
    разбитую бутылку не видит, и ревизия звала её недостачей: бутылку
    закрывали дважды — решением по недостаче и согласованием (глубокая
    проверка ревизии, 6 дек 2026; владелец: «да, чини бой»).

    Склад числит бутылку, если она ушла после его пересчёта — или если
    пересчёт держит её сам: ревизия вписала списания, ждавшие тогда решения
    (wo_wait), а у отмены после «На месте» — номер заказа (fly). Ушла раньше
    и не вписана — пересчёт её уже не видел. Пересчёта нет — склад от
    реестра, сюда не смотрим.

    Отмена после «На месте» датирована отменой, а бутылки уехали с полки,
    когда заказ приняли (_left_shelf), — момент берём оттуда."""
    cnt = await db.get_last_stock_count(district, before_day=None) or {}
    edge = _dt_of(str(cnt.get("counted_at") or ""))
    if not edge:
        return []
    rows = await db.writeoff_waiting(district)
    if not rows:
        return []
    держит = {str(x) for x in (cnt.get("wo_wait") or {})}
    fly = {str(x) for x in (cnt.get("fly") or [])}
    # Код бутылки с тех пор удалили — со склада её сняло удаление, ждать от
    # списания нечего (согласуют — снимет оно, а удаление уступит: _life_held).
    снятые = await _lives_now(codes=[r["code"] for r in rows if r["code"]])
    out = []
    for r in rows:
        if r["qty"] <= 0 or any(L["out"].get(district) and L["start"] <= r["at"] <= L["end"]
                                for L in снятые.get(r["code"]) or ()):
            continue
        at, номер = r["at"], (r["order_id"] if r["src"] == "cancel" else "")
        if номер:
            ушли = _left_shelf(await db.get_order(номер) or {})
            if ушли and ушли < at:
                at = ушли
        if at > edge or r["wid"] in держит or (номер and номер in fly):
            out.append({"wid": r["wid"], "pid": r["pid"], "q": float(r["qty"]),
                        "code": r["code"], "at": at, "order": номер})
    return out


def _wait_split(wo: list, spans: dict, marks: dict) -> dict:
    """{позиция: {"пока": [(wid, q)], "до": [...], "видны": [...]}} — списания,
    ждущие решения (_audit_waiting), относительно сканов позиции:
      пока  — бутылка ушла не позже последнего скана позиции, а камера её не
              видела (код не сканировали или списание без кода): ушло, пока
              считали (зачёт); снимок её возвращает (wb, см. _line_fix);
      до    — позицию не сканировали: «числится» без неё, снимок её держит;
      видны — камера её посчитала: код сканировали до списания или списание
              без кода после последнего скана позиции (как и snapshot_late) —
              снимок держит её сам.
    Код, который камера видела после списания, — бутылка стояла на полке;
    код, которого камера не видела, при списании после последнего скана —
    бутылки на полке не было, это недостача. Ни то ни другое не трогаем."""
    out: dict = {}
    for w in wo or ():
        pid, q, code, at = w["pid"], w["q"], w["code"], w["at"]
        sp = spans.get(pid)
        m = marks.get(code) if code else None
        cell = out.setdefault(pid, {"пока": [], "до": [], "видны": []})
        if not sp:
            cell["до"].append((w["wid"], q))
        elif m and m.get("pid"):
            if m.get("at") and m["at"] <= at:
                cell["видны"].append((w["wid"], q))
        elif at <= sp[1]:
            cell["пока"].append((w["wid"], q))
        elif not code:
            cell["видны"].append((w["wid"], q))
    return out


# ── доводка снимка ──────────────────────────────────────────────────────────
# Снимок ревизии — что увидела камера, а его момент один на весь район:
# последний скан ревизии (counted_at). Полку же считают по частям: позицию
# отсканировали в три ночи, ревизию закончили в девять вечера. Склад после
# ревизии = снимок + всё, что случилось ПОСЛЕ counted_at, — и то, что случилось
# с позицией между её сканом и последним сканом ревизии, не попадало никуда:
# в счёте камеры бутылка есть, а событие «до снимка» склад не применяет.
# Продали или списали — бутылка числится дальше и выходит недостачей на
# следующей ревизии; приняли или внесли новым товаром — на склад не встаёт и
# выходит излишком (JVC, 31 окт 2026: позицию считали в 02:51, ревизия кончилась
# в 21:22, заказ в 14:54 — Campo Viejo Gran Reserva 2, недостача 2 на ревизии
# 11 ноя). Поэтому при завершении снимок позиции доводится этими событиями —
# до того, что лежит на полке в момент counted_at.
#
# Правило одно: снимок + то, что склад применит после него сам = полка.
#   • расход после последнего скана позиции и не позже снимка — из снимка
#     вычитается (продажа, списание, переезд; по коду — только если камера
#     видела именно эту бутылку);
#   • расход, пока позицию считали, сверх зачёта «ушло, пока считали»: эти
#     бутылки камера успела посчитать до того, как они ушли, — вычитается;
#   • приход кодом после первого скана позиции и не позже снимка, которого
#     камера не видела, — прибавляется;
#   • приход кодом ПОСЛЕ снимка, который камера видела (наклейку внесли в
#     реестр уже после последнего скана), — вычитается: склад прибавит этот
#     код сам, а в счёте камеры бутылка уже есть (коробка, принятая на приёмке
#     без кода: на копии базы выходило 5 вместо 4).
# Продажа — по принятию заказа (_left_shelf: тогда бутылку сняли с полки), как
# и в отмотке _audit_after. Заказ, довезённый после снимка, склад вычтет сам:
#   • уехал после последнего скана позиции — камера его посчитала, не трогаем;
#   • уехал раньше, чем камера дошла до позиции (или её не сканировали), —
#     камера бутылку не видела, в снимок она возвращается (fix0), иначе склад
#     спишет её второй раз;
#   • уехал, пока позицию считали, — возвращается то, что пошло в зачёт «ушло,
#     пока считали» (wb, см. _line_fix): эти бутылки камера не посчитала.
# Заказ, который к завершению ещё в пути (_audit_in_transit), — так же: склад
# вычтет его при доставке.
def _zone(spans: dict, pid: str, at) -> str:
    """Где событие относительно сканов позиции: 'B' — после последнего скана,
    'A' — пока считали (после первого), '' — до первого или сканов не было."""
    sp = spans.get(pid)
    if not sp or not at:
        return ""
    return "B" if at > sp[1] else "A" if at > sp[0] else ""


async def _audit_drift(district: str, day: str, a: dict, spans: dict, counted_dt,
                       marks: dict = None, transit: list = None) -> dict:
    """{позиция: {"fix0": ±единиц, "wn": единиц, "wb": единиц}} — доводка
    снимка ревизии. fix0 — поправка, не зависящая от зачёта; wn — ушло, пока
    позицию считали, из того, что склад после снимка сам уже не вычтет; wb —
    ушло, пока считали, из того, что склад вычтет сам (заказ довезли после
    снимка или он ещё в пути, см. _line_fix). transit — _audit_in_transit."""
    T = _aware(counted_dt)
    if not T:
        return {}
    marks = marks if marks is not None else await db.audit_scan_marks(district, day)
    seen = {c: m for c, m in marks.items() if m.get("pid")}
    started = _aware((a or {}).get("started_at"))
    края = [sp[0] for sp in spans.values()] + ([started] if started else [])
    if not края:
        return {}
    since = min(края)
    since_iso = since.astimezone(timezone.utc).isoformat()
    cat = _catalog()
    out: dict = {}

    def cell(pid):
        return out.setdefault(pid, {"fix0": 0.0, "wn": 0.0, "wb": 0.0})

    def ушло(pid, at, q, code=""):
        """Расход, который склад после снимка сам не вычтет (момент ≤ T)."""
        z = _zone(spans, pid, at)
        if not z or not q or at > T:
            return
        m = seen.get(code) if code else None
        видели_после = bool(m and m.get("at") and m["at"] > at)
        if z == "B":
            # После последнего скана позиции. По коду — только бутылка, которую
            # камера видела: невиденной в счёте прохода нет, вычитать нечего.
            if code and (not m or видели_после):
                return
            cell(pid)["fix0"] -= q
        elif not (code and видели_после):
            # Пока позицию считали. Бутылка под камерой ПОСЛЕ «расхода» —
            # стоит на полке (списали не ту, переезд не состоялся).
            cell(pid)["wn"] += q

    def пришло(pid, at, q, code="", позже_сам=True):
        """Приход. позже_сам — склад после снимка прибавит его сам (момент > T)."""
        if not q or not at:
            return
        m = seen.get(code) if code else None
        if m:
            # Камера видела: бутылка в счёте прохода. Код, который склад
            # прибавит сам, со снимка снимается — иначе бутылка дважды.
            if at > T and позже_сам:
                cell(m.get("pid") or pid)["fix0"] -= q
            return
        if at > T:
            return
        sp = spans.get(pid)
        if sp:
            # Отмотка к первому скану этот приход из «числится» убрала, камера
            # его не видела — ревизия о нём не судила, на полке он есть. Без
            # кода (переезд числом) во время счёта неизвестно, считала ли его
            # камера, — берём только то, что после её ухода с позиции.
            if at > sp[0] and (code or at > sp[1]):
                cell(pid)["fix0"] += q
        elif started and at > started and code:
            cell(pid)["fix0"] += q

    # Продажи: с полки района, момент — принятие заказа (_left_shelf).
    for o in await db.sold_since(since_iso.replace("+00:00", "")):
        if _stock_office(o) != district:
            continue
        снят = _left_shelf(o)
        учёт = _dt_of(o.get("delivered_at") or "") or _dt_of(o.get("timestamp") or "")
        if not снят or not учёт:
            continue
        for it in (o.get("items") or []):
            pid, q = sale_item(it, cat)
            if not pid or not q:
                continue
            if учёт <= T:
                ушло(pid, снят, q)
                continue
            # Довезли после снимка — склад вычтет сам. Уехал раньше, чем камера
            # дошла до позиции (или её не сканировали), — камера бутылку не
            # видела, в снимок она возвращается; уехал, пока считали, — wb.
            z = _zone(spans, pid, снят)
            if z == "":
                cell(pid)["fix0"] += q
            elif z == "A":
                cell(pid)["wb"] += q
    # Заказы, которые ещё в пути, — склад вычтет их при доставке; так же.
    _, до_все, пока = _transit_split(transit, spans)
    for pid, q in до_все.items():
        cell(pid)["fix0"] += q
    for pid, q in пока.items():
        cell(pid)["wb"] += q
    for w in await db.writeoff_rows(district, since):
        ушло(w["pid"], w["at"], float(w["qty"] or 0), w["code"])
    приход, мимо = await _audit_income(district, since)
    for m in await db.stock_transfers_after(since_iso):
        if str(m.get("_id") or "") in мимо:
            continue                                 # бутылку с тех пор удалили
        pid, at = m.get("product_id"), _dt_of(m.get("at") or "")
        try:
            q = float(m.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        if not pid or not q or not at or at <= since:
            continue
        code = str(m.get("code") or "")
        if m.get("from") == district:
            ушло(pid, at, q, code)
        if m.get("to") == district:
            # Переезд задним числом (день раньше дня пересчёта) склад после
            # снимка не применяет — см. _moved_after.
            пришло(pid, at, q, code, позже_сам=not (m.get("day") and str(m["day"]) < _day_of(day)))
    for c in приход:
        пришло(c["pid"], c["at"], float(c["qty"]), c["code"])
    return {pid: v for pid, v in out.items() if v["fix0"] or v["wn"] or v["wb"]}


def _line_credit(l: dict) -> float:
    """Зачёт «ушло, пока позицию считали» по сохранённой строке ревизии:
    числится кодовых − свои под камерой − разница."""
    c = float(l.get("coded", max(0.0, float(l.get("expected") or 0) - float(l.get("noqr") or 0))))
    свои = float(l.get("actual") or 0) - float(l.get("other") or 0)
    return max(0.0, c - свои - float(l.get("diff") or 0))


def _line_fix(l: dict, зачёт: float = None) -> float:
    """Доводка снимка по строке ревизии, в единицах: fix0 (после последнего
    скана позиции и приход), минус ушедшее, пока позицию считали, сверх зачёта
    (wn − зачёт: эти бутылки камера успела посчитать), плюс расход,
    согласованный задним числом уже после завершения (late, snapshot_late).

    wb — ушло, пока считали, заказами, которые склад вычтет сам (довезли
    после снимка или ещё везут), и списаниями, ждущими решения (wait: их
    снимок отдаёт при согласовании, см. snapshot_late). Зачёт сверх wn — это
    бутылки, которых камера не посчитала; среди них такие возвращаются в
    снимок, иначе склад спишет их второй раз. Посчитанные камерой — уже в
    снимке."""
    wn = float(l.get("wn") or 0)
    wb = float(l.get("wb") or 0)
    z = _line_credit(l) if зачёт is None else float(зачёт or 0)
    return (float(l.get("fix0") or 0) - max(0.0, wn - min(z, wn))
            + min(wb, max(0.0, z - wn)) + float(l.get("late") or 0))


async def snapshot_late(district: str, pid: str, at, qty, code: str = "", why: str = "",
                        wid: str = "", left=None) -> bool:
    """Расход, который лёг в учёт задним числом: списание водителя согласовали
    после ревизии, бутылку охране согласовали после неё же — запись несёт
    момент, когда бутылка ушла с полки, и если он раньше снимка района, склад
    её уже не вычтет. Была ли бутылка в снимке — решается так же, как при
    завершении (_audit_drift): по коду — камера видела её до ухода; без кода —
    расход после последнего скана позиции. Тогда снимок позиции уменьшается.
    Расход без кода, пока позицию ещё считали, не трогаем: считала ли камера
    эту бутылку, неизвестно. True — снимок поправлен.

    wid — номер списания. Ждало решения, когда ревизия завершилась, — снимок
    держит его бутылку (wo_wait, см. _audit_finish) и отдаёт ровно то, что за
    неё вписал. left — когда бутылка ушла с полки, если не в момент записи:
    отмену после «На месте» записывают отменой, а бутылки уехали, когда заказ
    приняли."""
    at = _aware(at)
    left = _aware(left) or at
    try:
        q = float(qty or 0)
    except (TypeError, ValueError):
        q = 0.0
    if not district or not pid or not at or q <= 0:
        return False
    cnt = await db.get_last_stock_count(district, before_day=None)
    T = _dt_of((cnt or {}).get("counted_at") or "")
    if not cnt or not T or at > T:
        return False                               # после снимка — склад вычтет сам
    day = str(cnt.get("day") or "")
    a = await db.audit_get(district, day) or {}
    if not a.get("finished_at") or not a.get("lines"):
        return False                               # снимок не от ревизии камерой
    ждут = {str(k): v for k, v in (cnt.get("wo_wait") or {}).items()}
    как = ждут.pop(str(wid), None) if wid else None
    if как is None:
        sp = (await db.audit_scan_spans(district, day)).get(pid)
        if not sp:
            return False                           # позицию не сканировали — в снимке её нет
        if code:
            m = (await db.audit_scan_marks(district, day)).get(str(code))
            if not m or not m.get("pid") or not m.get("at") or m["at"] > left:
                return False
        elif left <= sp[1]:
            return False
    lines = [dict(l) for l in a.get("lines") or []]
    ln = next((l for l in lines if l.get("id") == pid), None)
    sl = [dict(x) for x in cnt.get("lines") or []]
    sn = next((x for x in sl if x.get("id") == pid), None)
    if ln is None or sn is None:
        return False
    было = _num(sn.get("actual") or 0)
    if как in ("пока", "до"):
        # Бутылку вписала в снимок сама ревизия: ушла, пока позицию считали
        # (wait → wb), или позицию не сканировали (wait0 → fix0). Убираем её из
        # строки — снимок теряет ровно то, что за неё вписали (зачёт мог
        # вписать и меньше: камера посчитала лишнюю бутылку той же позиции).
        до = _line_fix(ln)
        поле = "wait" if как == "пока" else "wait0"
        r = min(q, float(ln.get(поле) or 0))
        ln[поле] = _num(float(ln.get(поле) or 0) - r)
        if как == "пока":
            ln["wb"] = _num(max(0.0, float(ln.get("wb") or 0) - r))
        else:
            ln["fix0"] = _num(float(ln.get("fix0") or 0) - r)
        минус = max(0.0, до - _line_fix(ln))
    else:
        минус = q
    стало = _num(max(0.0, float(было) - минус))
    снято = float(было) - float(стало)
    if как is None and not снято:
        return False
    # Строка и снимок — одной формулой: снимок = факт + без кодов + _line_fix.
    if как in ("пока", "до"):
        ln["late"] = _num(float(ln.get("late") or 0) + (минус - снято))
    else:
        ln["late"] = _num(float(ln.get("late") or 0) - снято)
    sn["actual"] = стало
    sn["fix"] = _num(_line_fix(ln))
    await db.save_stock_count(district, day, {"lines": sl, **({} if как is None else {"wo_wait": ждут})})
    await db.audit_set(district, day, {"lines": lines})
    base_drop()
    try:
        p = _catalog().get(pid) or {}
    except Exception:                                # noqa: BLE001  (бот: каталог не прочитался — пишем id)
        p = {}
    log.info(f"[audit] {district} {day}: снимок доведён — {p.get('name', pid)} {было} → {стало} "
             f"({why or 'расход задним числом'}, ушла {left.isoformat(timespec='minutes')}, "
             f"снимок {T.isoformat(timespec='minutes')}"
             + (f", ждало решения: {как}" if как else "") + ")")
    return снято > 0


async def writeoff_snapshot(doc: dict) -> bool:
    """Списание согласовали — довести снимок ревизии (snapshot_late). Один
    вызов и для STAR, и для бота владельца (owner_bot): с номером записи, по
    которому снимок отдаёт бутылку, державшуюся, пока списание ждало решения,
    и с моментом, когда бутылка ушла с полки (у отмены после «На месте» —
    принятие заказа)."""
    doc = doc or {}
    wid = str(doc.get("_id") or "")
    left = None
    if str(doc.get("src") or "") == "cancel" and doc.get("order_id"):
        try:
            left = _left_shelf(await db.get_order(str(doc["order_id"])) or {})
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[writeoff] {wid}: заказ отмены не прочитан: {e}")
        at = _aware(doc.get("at"))
        if left and at and left > at:
            left = None
    return await snapshot_late(str(doc.get("district") or ""), str(doc.get("item") or ""),
                               doc.get("at"), doc.get("qty"), str(doc.get("code") or ""),
                               f"списание {wid} согласовано после ревизии", wid=wid, left=left)


async def _audit_held(district: str, day: str) -> dict:
    """{код: (позиция, единиц)} — бутылки с кодом другого района, которые уже
    стоят в остатке ЭТОГО района: ревизия, давшая его нынешний снимок, видела
    их здесь камерой и посчитала, а «Внести на район» так и не нажали.

    Снимок ревизии — это полка: чужая бутылка в него входит сразу. В реестре
    же она остаётся за своим районом, пока излишек не внесут. Следующая
    ревизия сравнивала «числится» (с этой бутылкой) со своими кодами (без
    неё) и писала ту же позицию недостачей заново: B3, 25 ноя 2026 — Don
    Julio 1942 и Clase Azul, 3 400 из 4 200 AED недостачи были повтором
    19 ноября; та же пара вышла недостачей трижды (владелец, 7 дек 2026, на
    «Чинить наклейку чужого района: повтор недостачи и двойное вычитание у
    района-хозяина?» — «да»).

    Не держим: код, который с тех пор внесли на район (он уже свой), списали
    или убрали; и бутылку, которую после снимка увезли отсюда переездом —
    склад её уже вычел. day — день идущей ревизии: её собственный снимок
    (после завершения) отправной точкой не служит."""
    cnt = await db.get_last_stock_count(district, before_day=None) or {}
    prev = str(cnt.get("day") or "")
    edge = _dt_of(str(cnt.get("counted_at") or ""))
    if not prev or prev == day or not edge or not cnt.get("audit_finished_at"):
        return {}
    out = {}
    for code, (pid, q) in (await db.audit_scan_others(district, prev)).items():
        d = await db.qr_get(code) or {}
        if _scan_verdict(d, district) != "other" or (d.get("product_id") or pid) != pid:
            continue
        if any((mv.get("from") or "") == district and (_aware(mv.get("at")) or edge) > edge
               for mv in d.get("moves") or []):
            continue
        out[code] = (pid, q)
    return out


async def _audit_lines(district: str, day: str, transit: list = None, wo: list = None) -> tuple:
    """Строки ревизии: ожидается / увидела камера / разница — в бутылках.
    transit — заказы в пути (_audit_in_transit), wo — списания, ждущие
    решения (_audit_waiting), если их уже прочитали.

    Ревизия идёт часами, а иногда и сутками: начали вечером, дописали утром
    (владелец, 23 сен 2026: «он начал ревизию вчера, закончил сегодня… теперь
    программа пишет недостачу, хотя этот товар же уже продали»). Поэтому
    каждую позицию сравниваем не с остатком «сейчас», а с тем, что числилось
    в момент, когда её считали: продажи и поставки после этого момента
    отматываются назад. Иначе ночная продажа даёт излишек, а утренняя
    поставка — недостачу, и обе выдумки стоят денег.

    Позицию, которую не сканировали вовсе, отматывать не от чего — она
    сравнивается с сегодняшним остатком, как и раньше.

    Заказ в пути (принят, не доставлен) склад ещё считает на полке, а камера
    бутылку не видит: уехал раньше, чем камера дошла до позиции, — «числится»
    без него; уехал, пока позицию считали, — ушло, пока считали (зачёт).

    Списание, ждущее решения, — так же: разбили не позже последнего скана
    позиции, а камера бутылку не видела, — ушло, пока считали (зачёт, не
    больше разницы); позицию не сканировали — «числится» без неё
    (_wait_split)."""
    exp, noqr, counted = await _audit_expected(district, day)
    # Списано сверх остатка после пересчёта (упёрлось в ноль): товар ушёл, а
    # числилось меньше — заказ не того района или ошибка пересчёта. В ревизии
    # Tecom 23 сен это были Chateau Perron и Des Laurets: 0 → 0, а два
    # заказанных «с Tecom» вина ушли с полки JVC.
    b = (await _district_base(_day_of(day))).get(district) or {}
    zero = b.get("zero") or {}
    zero_at = b.get("zero_at") or {}
    counts = await db.audit_scan_counts(district, day)
    spans = await db.audit_scan_spans(district, day)
    marks = await db.audit_scan_marks(district, day)
    seen = {c for c, m in marks.items() if m.get("pid")}
    when = {pid: span[0] for pid, span in spans.items()}
    after = await _audit_after(district, min(when.values()), seen) if when else {}
    cat = _catalog()
    await _loss_load()
    # Код другого района под камерой — бутылка здесь, а числится там. Своей она
    # не считается: до 16 ноя 2026 такой скан шёл в общий счёт позиции и молча
    # закрывал дыру от своей пропавшей бутылки — здесь «сошлось», а недостача
    # вылезала у района, где бутылка числится и где её нет (Don Julio 1942 и
    # Clase Azul: стоят на B3, под камерой B3 8 и 11 ноя, списаны недостачей с
    # B4 на 3400 AED). Чужие считаем отдельно: свои сравниваются с «числится»,
    # чужие всегда идут в излишек — их вносят на район переездом.
    #
    # Кроме чужой бутылки, которая уже стоит в снимке района (_audit_held):
    # прошлая ревизия видела её здесь и посчитала, «Внести на район» не
    # нажали. В «числится» она есть — значит и сравнивается наравне со своими,
    # иначе та же бутылка выходила недостачей в каждой следующей ревизии.
    в_снимке: dict = {}
    if counted:
        try:
            в_снимке = await _audit_held(district, day)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] чужие коды прошлого снимка не прочитаны ({district}): {e}")
    держим: dict = {}
    for _pid, _q in в_снимке.values():
        держим[_pid] = держим.get(_pid, 0.0) + float(_q or 1)
    чужие: dict = {}
    откуда: dict = {}
    for code, m in marks.items():
        if m.get("verdict") == "other" and m.get("pid") and code not in в_снимке:
            чужие[m["pid"]] = чужие.get(m["pid"], 0.0) + float(m.get("qty") or 1)
            откуда.setdefault(m["pid"], set()).add(OFFICE_CODES.get(m.get("home") or "", ""))
    # Приехало после начала ревизии и под камеру не попало — позиция, которую
    # не сканировали вовсе, отматывается только на это: приёмка по ходу
    # ревизии — не недостача (у отсканированной позиции то же делает отмотка
    # к её первому скану).
    поздний: dict = {}
    if counted:
        try:
            поздний = await _audit_unseen_income(district, day, marks, set(spans))
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] приход по ходу ревизии не прочитан ({district}): {e}")
    # Отдано охране и ждёт решения старшего: с полки ушло, когда водитель
    # отсканировал код, а из учёта уйдёт только при согласовании
    # (expense_routes._guard_bottle_gone) — до него ни в снимке, ни в
    # списаниях этого нет. Камера между расходом и решением бутылку не видит,
    # и без зачёта ревизия писала её недостачей, а старший закрывал бы одну
    # бутылку дважды: решением по недостаче и тем же согласованием (B4, 9–10
    # ноя 2026: полкоробки Corona). Это ушедшее, пока позицию считали, —
    # расход не позже её последнего скана; позже — бутылка стояла под
    # камерой, и списание после снимка вычтет её само.
    охрана: dict = {}
    try:
        охрана = await _guard_pending(district, cat)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] отданное охране не прочитано ({district}): {e}")
    if transit is None:
        transit = []
        if counted:
            try:
                transit = await _audit_in_transit(district)
            except Exception as e:                   # noqa: BLE001
                log.warning(f"[audit] заказы в пути не прочитаны ({district}): {e}")
    в_пути, _, в_пути_пока = _transit_split(transit, spans)
    # Списано водителем и ждёт решения владельца: со склада ещё не вычтено,
    # а камера разбитую бутылку не видит (_audit_waiting).
    if wo is None:
        wo = []
        if counted:
            try:
                wo = await _audit_waiting(district)
            except Exception as e:                   # noqa: BLE001
                log.warning(f"[audit] списания на решении не прочитаны ({district}): {e}")
    ждут = _wait_split(wo, spans, marks)
    lines = []
    for pid, p in cat.items():
        e = _num(exp.get(pid) or 0)                    # числится всего, единиц
        t = when.get(pid)
        ушло, охр = 0.0, 0.0
        ж = ждут.get(pid) or {}
        ж_пока = _num(sum(q for _, q in ж.get("пока") or ()))
        ж_до = _num(sum(q for _, q in ж.get("до") or ()))
        if t:                                          # считали её в этот момент
            e = _num(_roll_back(e, after.get(pid), t))
            # Продано сверх остатка после скана: склад упёрся в ноль и этого
            # не вычитал — отмотка не возвращает того, чего не вычиталось
            # (иначе «числится» выше на эту величину, и выходит недостача).
            упёрлось = sum(n for at, n in (zero_at.get(pid) or ()) if (_dt_of(at) or t) > t)
            if упёрлось:
                e = _num(max(0.0, e - упёрлось))
            # Зачёт — только за то, что ушло, пока позицию ещё считали: от
            # первого её скана до последнего (владелец, 3 ноя 2026).
            ушло = _num(_gone_after(after.get(pid), t, spans[pid][1]))
            охр = _num(sum(q for at, q in (охрана.get(pid) or ()) if at <= spans[pid][1]))
            ушло = _num(ушло + охр + (в_пути_пока.get(pid) or 0) + ж_пока)
        elif поздний.get(pid):
            e = _num(max(0.0, e - поздний[pid]))
        if в_пути.get(pid):                            # уехало до скана, склад ещё числит
            e = _num(max(0.0, e - в_пути[pid]))
        снято = 0.0                                    # не сканировали, ждёт решения
        if ж_до:
            снято = _num(min(e, ж_до))
            e = _num(e - снято)
        q = _num(noqr.get(pid) or 0)                   # из них без кодов
        # Чужая бутылка из прошлого снимка — с наклейкой: «без кода» считается
        # разницей остатка и своих кодов района и принимает её за бескодовую.
        # Без поправки снимок дописывал бы её второй раз (камера + «без кода»).
        if держим.get(pid):
            q = _num(max(0.0, q - держим[pid]))
        q = _num(min(q, e))                            # без кодов не больше, чем всего
        c = _num(max(0, e - q))                        # видимых камере
        видела = _num(counts.get(pid) or 0)            # увидела камера (коды по qty)
        чуж = _num(min(видела, чужие.get(pid) or 0))   # из них числятся на другом районе
        # Початая коробка пива: на коробке две наклейки по полкоробки, и
        # продажа банками ни одну не гасит. Числится с половиной — значит одна
        # коробка почата, и камера видит на ней обе наклейки: на полкоробки
        # больше, чем в ней лежит. До 16 ноя 2026 это шло излишком +0,5, снимок
        # записывал лишние полкоробки, и следующая ревизия находила −0,5 (B3:
        # Carlsberg, Corona, Amstel). Вторая наклейка початой коробки — не
        # товар: в счёт идёт столько, сколько числится.
        початая = 0
        if _unit(p) > 1 and (c * 2) % 2 == 1 and _num(видела - чуж - c) == STEP:
            початая = STEP
        a = _num(видела - початая)                     # лежит на полке
        свои = _num(a - чуж)
        # Разница — только по кодовым бутылкам: те, что без кодов, камера
        # увидеть не может, и в недостачу они не идут — их вносят кодами.
        #
        # Из разницы вычитаем ушедшее, ПОКА ПОЗИЦИЮ СЧИТАЛИ: продали, увезли в
        # другой район, разбили между первым и последним её сканом. Такая
        # бутылка на полке была — её просто не успели отсканировать, — и
        # пропавшей она не считается. Ушедшее после последнего скана позиции
        # ушло из посчитанного и ничего не объясняет. Зачёт не больше самой
        # разницы: то, что и так посчитали камерой, второй раз не засчитываем,
        # иначе продажа превращалась бы в излишек.
        зачёт = _num(min(ушло, max(0.0, c - свои)))
        d = _num(c - свои - зачёт)
        lines.append({
            "id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
            "no": order_key(pid) + 1, "unit": _unit(p),
            "price": _price(p),                        # прайс за учётную единицу
            # diff>0 — не хватает своих кодовых; diff<0 — своих больше, чем числится
            "expected": e, "coded": c, "actual": a, "diff": d,
            "noqr": q,
            # Из лежащего — с кодами другого района (всегда излишек, см. выше)
            # и на каких районах они числятся.
            "other": чуж, "other_from": ", ".join(sorted(x for x in (откуда.get(pid) or ()) if x)),
            # Вторая наклейка початой коробки пива: камера её видела, в счёт не идёт.
            "open": початая,
            "zero": _num(zero.get(pid) or 0),            # списано сверх остатка после пересчёта
            # Ушло заказами (или переездом, боем), пока позицию считали, и
            # потому в недостачу не пошло.
            "gone": _num(зачёт),
            # Ушло всего, пока считали, — без потолка разницы: по нему поздняя
            # наклейка (_audit_adjust) пересчитывает зачёт заново.
            "went": _num(ушло),
            # Из них отдано охране и ждёт решения старшего (часть went).
            "guard": _num(охр),
            # Списано и ждёт решения владельца: часть went (wait) или убрано
            # из «числится» у несканированной позиции (wait0). Снимок держит
            # эти бутылки до согласования (_audit_finish, snapshot_late).
            "wait": ж_пока, "wait0": снято,
            "loss": _loss_of(pid, d) if d > 0 else 0,  # закупка за пропавшие
            # Недостача удерживается по прайсу (правило владельца): это и
            # есть сумма в отчёте и в окне «Удержать за недостачу».
            "due": _sale_of(pid, d) if d > 0 else 0,
        })
    lines.sort(key=lambda r: r["no"])
    # Каких именно бутылок не видела камера — по строкам с недостачей. Без
    # этого «не хватает 1» не с чем идти к полке (владелец, 24 сен 2026).
    нехватка = [l["id"] for l in lines if l["diff"] > 0]
    if нехватка:
        try:
            кандидаты = await db.audit_unscanned(district, day, нехватка)
            for l in lines:
                if l["id"] in кандидаты:
                    l["missing"] = [{**c, "from_code": OFFICE_CODES.get(c["from"], "")}
                                    for c in кандидаты[l["id"]]]
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[audit] не составить список ненайденных ({district}): {e}")
    return lines, counted


def _line_over(l: dict) -> float:
    """Сколько единиц позиции лишние: с кодами другого района (other) и свои
    сверх числящегося. У строк старых ревизий other нет — там только второе."""
    return _num(float(l.get("other") or 0) + max(0.0, -float(l.get("diff") or 0)))


def _audit_totals(lines: list) -> dict:
    short = [l for l in lines if l["diff"] > 0]
    over = [l for l in lines if _line_over(l) > 0]
    live = [l for l in lines if l["expected"] or l["actual"]]
    return {
        "expected": sum(l["expected"] for l in lines),
        "coded": sum(l.get("coded", max(0, l["expected"] - l.get("noqr", 0))) for l in lines),
        "actual": sum(l["actual"] for l in lines),
        "short_qty": sum(l["diff"] for l in short),
        "short_aed": sum(l["due"] for l in short),      # по прайсу
        "over_qty": sum(_line_over(l) for l in over),
        "noqr": sum(l["noqr"] for l in lines),
        "positions": len(live),
        "matched": sum(1 for l in live if not l["diff"] and not l.get("other")),
        # Позиция с недостачей своих и чужой бутылкой разом — одна позиция.
        "mismatched": sum(1 for l in lines if l["diff"] or l.get("other")),
    }


def audit_date(a: dict | None, day: str = "") -> str:
    """Каким днём ревизия подписана для людей: календарная дата её начала в
    Дубае, с полуночи до полуночи.

    Ключом ревизии остаются учётные сутки (поле day, граница в десять утра):
    на них лежит снимок склада, списания по решению о недостаче, переезды по
    излишку и «одна ревизия района в сутки», и всё это идёт в ногу со сменами
    — сдвинуть ключ значит сдвинуть учёт. Но показывать его человеку нельзя:
    ревизию, начатую в 06:38, он подписывал вчерашним числом (владелец, 18 ноя
    2026: «если он начал ревизию до 10 утра, то она датируется вчерашним
    днём… для ревизий сутки считаются как обычно, с 12 до 12… это путает,
    когда он сделал сегодня, а написано вчера»).

    Не начата — отдаём то, что есть: day или пусто."""
    a = a or {}
    at = _dt_of(a.get("started_at") or "") or _dt_of(a.get("finished_at") or "")
    if at is None:
        return str(day or a.get("day") or "")
    return at.astimezone(DUBAI_TZ).strftime("%Y-%m-%d")


def _audit_view(a: dict | None) -> dict:
    """Состояние ревизии для экрана — одно на лист, отчёт и список районов."""
    a = a or {}
    fin = bool(a.get("finished_at"))
    # Отменённый заход — это «не начата»: район можно считать заново.
    if a.get("dropped_at") and not fin:
        a = {}
    state = ("closed" if a.get("closed_at") else "pending" if fin
             else "running" if a.get("started_at") else "idle")
    return {
        "state": state,
        # Каким днём ревизию подписывать: календарным (audit_date), а не ключом.
        "date": audit_date(a) if a.get("started_at") else "",
        "started_at": a.get("started_at", ""), "started_by": a.get("started_by_name", ""),
        "finished_at": a.get("finished_at", ""), "closed_at": a.get("closed_at", ""),
        # Кто завершил: водитель района или старший в STAR, и что написал.
        "finished_by": a.get("finished_by_name", ""),
        "finished_kind": a.get("finished_kind", ""), "note": a.get("finished_note", ""),
        "short": a.get("short") or None, "over": a.get("over") or None,
        "alien": int(a.get("alien") or 0),
        "result": a.get("result") or None,
    }


def _audit_rows_saved(a: dict) -> list:
    """Строки завершённой ревизии — из сохранённого, с именами из каталога.
    Живой пересчёт после завершения показал бы нули: пересчёт уже записан,
    и ожидаемое сравнялось с фактом."""
    cat = _catalog()
    rows = []
    for l in (a or {}).get("lines") or []:
        p = cat.get(l.get("id")) or {}
        rows.append({**l, "coded": l.get("coded", max(0, int(l.get("expected") or 0) - int(l.get("noqr") or 0))),
                     "name": p.get("name", ""), "cat": p.get("cat", ""),
                     "no": order_key(l.get("id") or "") + 1, "unit": _unit(p),
                     "price": _price(p)})
    rows.sort(key=lambda r: r["no"])
    return rows


def _over_where(over: dict | None, где: dict) -> dict | None:
    """Излишек для экрана: у каждой бутылки с чужого района — сколько единиц
    несёт её код и в каком подходе её сняли (ses). где — из _audit_sessions;
    сканов ревизии уже нет — единицы по позиции, подход не называем."""
    if not over:
        return over
    cat = _catalog()
    lines = []
    for l in over.get("lines") or []:
        unit = code_qty(cat.get(l.get("id")) or {})
        codes = []
        for c in l.get("codes") or []:
            no, q = где.get(str(c.get("code") or "")) or (0, unit)
            codes.append({**c, "qty": _num(q), **({"ses": no} if no else {})})
        lines.append({**l, "codes": codes})
    return {**over, "lines": lines}


async def _audit_report(district: str, day: str, a: dict = None) -> dict:
    a = a if a is not None else (await db.audit_get(district, day) or {})
    a, alien = await _audit_sync(district, day, a)
    sessions, где = await _audit_sessions(district, day, a)
    view = _audit_view(a)
    # Строки с расхождением: своих не хватает или больше, чем числится, либо
    # под камерой бутылка с кодом другого района (other) — она излишек и при
    # нулевой разнице по своим.
    rows = [r for r in _audit_rows_saved(a) if r.get("diff") or r.get("other")]
    rows.sort(key=lambda r: (-abs(r.get("loss") or 0), -abs(r["diff"])))
    return {
        "district": district,
        "district_name": OFFICE_NAMES.get(district, district),
        "district_code": OFFICE_CODES.get(district, ""),
        "day": day, "audit": {**view, "over": _over_where(view["over"], где)}, "rows": rows,
        # Ревизия водителя: только посмотреть — склад она не меняла, решений нет.
        **({"driver": True} if db.audit_is_driver(day) else {}),
        "totals": a.get("result") or {},
        "alien": alien,
        # Подходы — те же, что на листе, пока ревизия шла: в итогах их видно
        # так же (владелец, 10 дек 2026: «в итогах ревизии тоже можно было
        # посмотреть подходы, прям как когда во время проведения ревизии»).
        "sessions": sessions,
    }


def _day_of(key: str) -> str:
    """Учётные сутки ревизии по её ключу — день без номера (db.audit_day)."""
    return db.audit_day(key)


async def audit_now(district: str, day: str = "") -> str:
    """Ключ текущей ревизии района за учётные сутки (не названы — сегодня).

    Каждая новая ревизия — новая запись, а не переделка прежней (владелец,
    7 дек 2026: «мне надо чтобы каждая новая ревизия была новой ревизией а не
    переделкой старой»). Первая за сутки лежит на самом дне, каждая следующая
    — на дне с номером («2026-12-06.02»): у неё свои сканы, свой снимок склада
    и свои решения. Текущая — последняя из них (отменённый заход в хвосте не
    в счёт); ревизий за сутки не было — сам день."""
    day = _day_of(day) or _biz_day()
    a = db.audit_pick(await db.audit_docs(district, day))
    return str((a or {}).get("day") or day)


async def _audit_of(request, body: dict = None) -> tuple:
    """(район, ключ ревизии) запроса. День назван — это ключ как есть: лист и
    отчёт отдают его полем day, экран возвращает его обратно. Не назван —
    текущая ревизия района за сегодня."""
    src = body if body is not None else request.query
    district = str(src.get("district") or "").strip()
    day = str(src.get("day") or "").strip()
    if not day:
        day = await audit_now(district) if district in OFFICE_IDS else _biz_day()
    return district, day


@require_owner
async def handle_audit_sheet(request):
    """Лист ревизии: что числится и что увидела камера. ?district=&day=

    Идёт — считается живьём от каждого скана. Завершена — из сохранённого,
    чтобы страница района и после закрытия показывала, чем ревизия кончилась."""
    district, day = await _audit_of(request)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    return web.json_response(await audit_sheet(district, day), headers=CORS_HEADERS)


async def audit_sheet(district: str, day: str) -> dict:
    """Лист ревизии района — старшему в STAR и водителю района один и тот же."""
    a = await db.audit_get(district, day) or {}
    if a.get("finished_at"):
        rows = _audit_rows_saved(a)
        counted = True
        totals = a.get("result") or _audit_totals(rows)
    else:
        # Наклейка, отсканированная раньше, чем её код внесли в реестр, лежит
        # «чужой» без позиции и до сих пор дочитывалась только при «Завершить»;
        # страница всё это время показывала бутылку недостачей (ревизия JVC
        # 31 окт 2026: Absolut 2, Red Label, Bacardi Black, Corona — на полке
        # есть, камера «не видела»; владелец, 3 ноя 2026: «верни то, чего
        # хватало в той ревизии»). Дочитываем здесь же, тем же путём, что и
        # при завершении: внесли код — бутылка в счёте сразу.
        try:
            await _audit_refresh_alien(district, day, a)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[audit] наклейки не дочитаны ({district} {day}): {e}")
        rows, counted = await _audit_lines(district, day)
        totals = _audit_totals(rows)
    stats = await db.audit_scan_stats(district, day)
    try:
        coded = sum((await db.qr_by_product_district(district)).values())
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[audit] коды района не посчитаны ({district}): {e}")
        coded = 0
    return {
        "district": district,
        "district_name": OFFICE_NAMES.get(district, district),
        "district_code": OFFICE_CODES.get(district, ""),
        "day": day, "counted": counted, "rows": rows, "totals": totals,
        # Сколько бутылок на районе заведено кодами. Ноль — ревизии нечего
        # считать, камера ответит «нет в реестре» на каждую бутылку.
        "coded": int(coded),
        "audit": _audit_view(a), "scan": stats,
        # Подходы: сколько отсканировали за каждый заход в сканер.
        "sessions": (await _audit_sessions(district, day, a))[0],
    }


async def _audit_as_own(district: str, day: str, a: dict) -> set:
    """Коды других районов, которые ревизия считает наравне со своими: они уже
    стоят в снимке района (_audit_held) и в излишек не идут. Завершённая их
    помнит (held), у идущей — по нынешнему снимку."""
    if (a or {}).get("finished_at"):
        return set(a.get("held") or ())
    if not await db.audit_scan_others(district, day):
        return set()
    return set(await _audit_held(district, day))


async def _audit_sessions(district: str, day: str, a: dict) -> tuple:
    """(подходы для экрана, {чужой код: (номер подхода, единиц)}).

    Район пишем только у бутылки с чужого района — home_code у её строки
    (владелец, 20 дек 2026: «если ревизия на B1 проходит, а black label этот
    с B3, так и пиши: числился за B3»). Это те же бутылки, что в излишке
    подписаны другим районом."""
    try:
        rows = await db.audit_sessions(district, day, await _audit_as_own(district, day, a))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] подходы не собраны ({district} {day}): {e}")
        return [], {}
    где: dict = {}
    for r in rows:
        r["from"], r["to"] = _iso_of(r["from"]), _iso_of(r["to"])
        r["qty"] = _num(r["qty"])
        for it in r["items"]:
            it["qty"] = _num(it["qty"])
            if "home" in it:
                где.update({code: (r["no"], q) for code, q in it.pop("codes").items()})
                it["home_code"] = OFFICE_CODES.get(it.pop("home"), "")
        # Чужая — сразу под своими той же позиции, районы по порядку: B3, B4.
        место = {}
        for i, it in enumerate(r["items"]):
            место.setdefault(it["id"], i)
        r["items"].sort(key=lambda x: (место[x["id"]], "home_code" in x, x.get("home_code") or ""))
    return rows, где


async def audit_start(district: str, day: str, by: int, by_name: str) -> tuple:
    """(код, ответ). Повтор — не ошибка: ревизию прерывают и возвращаются к
    ней; начатую другим (старшим или вторым водителем района) продолжают."""
    a = await db.audit_get(district, day) or {}
    if a.get("finished_at"):
        return 409, {"error": "finished", "audit": _audit_view(a)}
    if a.get("dropped_at"):
        # Заход отменили (audit_cancel) и начинают заново в тот же день: его
        # сканы уходят в архив, иначе новая ревизия унаследовала бы чужой счёт.
        n = await db.audit_scans_archive(district, day, str(a.get("dropped_at")))
        await db.audit_unset(district, day, ["dropped_at", "dropped_by", "dropped_by_name",
                                             "started_at", "started_by", "started_by_name"])
        log.info(f"[audit] {district} {day}: новый заход после отмены, в архив ушло сканов: {n}")
        a = {}
    if not a.get("started_at"):
        a = await db.audit_set(district, day, {
            "started_at": datetime.now(timezone.utc).isoformat(),
            "started_by": int(by or 0),
            "started_by_name": str(by_name or "").strip()[:60]})
        log.info(f"[audit] {district} {day}: ревизия начата · {by_name or '—'}")
    return 200, {"ok": True, "audit": _audit_view(a)}


@require_owner
@_senior_audit
async def handle_audit_start(request):
    """Начать ревизию района. body: {district, day?, as?}. Повтор — не ошибка:
    ревизию прерывают и возвращаются к ней."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    st, res = await audit_start(district, day, request["owner_id"], str(body.get("as") or ""))
    return web.json_response(res, status=st, headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_drop(request):
    """Убрать брошенную ревизию с глаз. body: {district, day, as?}

    Район посчитали заново и довели до конца, а прежний заход так и висит
    строкой «не завершена» над карточкой (владелец, 25 сен 2026: «это
    неактуальная ревизия, которая ломает логику»).

    Сканы НЕ стираем: под брошенным заходом их бывают сотни, и часть кодов в
    новую ревизию не попала — такое стирают руками и осознанно, а не кнопкой
    «убрать». Ставим пометку, по которой строка перестаёт показываться;
    снять её — снять поле dropped_at.

    Завершённую не трогаем: она живёт в истории, а не в этой строке.
    """
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    st, res = await audit_cancel(district, day, request["owner_id"],
                                 str(body.get("as") or "").strip()[:60] or "STAR")
    return web.json_response(res, status=st, headers=CORS_HEADERS)


def _q_ru(v) -> str:
    v = float(v or 0)
    return str(int(v)) if v == int(v) else f"{v:g}".replace(".", ",")


async def audit_cancel(district: str, day: str, by: int, by_name: str) -> tuple:
    """Отменить начатую и недоделанную ревизию. (код, ответ).

    Владелец, 1 окт 2026: «сделай, чтобы начатую недоделанную ревизию можно было
    отменить; просто присылай уведомление в AMBAR STAR с результатами
    неоконченной ревизии. Она хочет начать новую, но из-за того, что не
    завершили старую, новую начать не даёт, а если завершить как есть — будет
    куча недостач».

    Пересчёт склада не пишется и недостач не заводит: отмена — не завершение.
    Что успели насчитать, уходит старшему сообщением; сканы не стираются, а
    переносятся в архив (audit_scans_dropped) — район можно считать заново."""
    a = await db.audit_get(district, day)
    if not a or not a.get("started_at"):
        return 404, {"error": "no_audit"}
    if a.get("finished_at"):
        return 409, {"error": "already_finished"}
    if a.get("dropped_at"):
        return 200, {"ok": True, "already": True}
    try:
        sh = await audit_sheet(district, day)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] лист отменяемой ревизии не собран ({district} {day}): {e}")
        sh = {"rows": [], "scan": {}}
    сканов = int((sh.get("scan") or {}).get("total") or 0)
    stamp = datetime.now(timezone.utc).isoformat()
    await db.audit_set(district, day, {
        "dropped_at": stamp, "dropped_by": int(by or 0), "dropped_by_name": by_name,
        "dropped_scans": сканов})
    # Сканы — в архив сразу: лист района после отмены должен быть чистым, а не
    # показывать счёт брошенного захода. Не стираем — переносим.
    в_архив = await db.audit_scans_archive(district, day, stamp)
    # Наклейки на ревизии (found) без пересчёта повисли бы ничьими: бутылка
    # есть, а приходом не считалась. Отменили заход — они снова приход.
    снято = await db.qr_unfound_audit(district, day)
    if снято:
        base_drop()
    log.info(f"[audit] ревизия {district} за {day} отменена · {by_name or '—'}; "
             f"сканов в архив: {в_архив}, наклеек на ревизии освобождено: {снято}")
    try:
        await _audit_cancel_tell(district, day, a, sh, by_name)
    except Exception as e:                           # noqa: BLE001
        log.error(f"[audit] сообщение об отмене не ушло ({district} {day}): {e}")
    return 200, {"ok": True, "scans": сканов}


async def _audit_cancel_tell(district: str, day: str, a: dict, sh: dict, by_name: str) -> None:
    """Старшему — что успели насчитать до отмены. Без денег и без «недостач»:
    недосчитанное здесь — это то, до чего не дошли, а не пропажа."""
    import html as _h
    from owner_routes import notify_owners
    rows = sh.get("rows") or []
    coded = lambda r: float(r.get("coded") if r.get("coded") is not None            # noqa: E731
                            else max(0, (r.get("expected") or 0) - (r.get("noqr") or 0)))
    found = lambda r: float(r.get("actual") or 0)                                   # noqa: E731
    всего_кодов = sum(coded(r) for r in rows)
    нашли = sum(min(found(r), coded(r)) for r in rows)
    не_дошли = [r for r in rows if coded(r) > found(r)]
    не_дошли.sort(key=lambda r: coded(r) - found(r), reverse=True)
    scan = sh.get("scan") or {}
    where = f"{OFFICE_CODES.get(district, '')} {OFFICE_NAMES.get(district, district)}".strip()
    когда = audit_date(a, day)                  # календарный день начала, а не учётный ключ
    dm = f"{когда[8:10]}.{когда[5:7]}" if len(когда) == 10 else когда
    чья = "Саморевизия отменена" if db.audit_is_driver(day) else "Ревизия отменена"
    строки = [f"🚫 <b>{чья} — {_h.escape(where)}</b> · за {dm}",
              f"Отменил: {_h.escape(by_name or '—')}"
              + (f" · начал {_h.escape(str(a.get('started_by_name') or ''))}" if a.get("started_by_name") else ""),
              "",
              f"Отсканировано: <b>{int(scan.get('total') or 0)}</b> "
              f"· найдено {_q_ru(нашли)} из {_q_ru(всего_кодов)} по кодам"]
    странных = int(scan.get("odd") or 0)
    if странных:
        строки.append(f"Из них с вопросом (чужой район, не из реестра): {странных}")
    if не_дошли:
        строки += ["", "Не досчитано (нашли / числится):"]
        for r in не_дошли[:20]:
            строки.append(f"• {_h.escape(str(r.get('name') or r.get('id') or ''))} — "
                          f"{_q_ru(found(r))} / {_q_ru(coded(r))}")
        if len(не_дошли) > 20:
            строки.append(f"… и ещё {len(не_дошли) - 20} поз.")
    строки += ["", "Склад не менялся, недостач не заведено. Район можно считать заново."]
    await notify_owners("stock.audit", "\n".join(строки), parse_mode="HTML")


@require_owner
@_senior_audit
async def handle_audit_alien_drop(request):
    """Убрать код не из реестра из итога ревизии. body: {district, day, code, as?}

    У раздела «QR код не внесён» был один выход — «Внести товар»: бутылка на
    полке есть, в учёте нет, значит заводим. Но код попадает туда и по ошибке:
    наклейка с чужой коробки, случайный штрихкод, пробный код (владелец,
    25 сен 2026: «это код, который по ошибке внесён в систему, убирай его из
    итога ревизии»). Вносить такую «бутылку» в реестр нельзя — она придумана,
    и склад вырастет на пустом месте.

    Поэтому второй выход: выкинуть скан. В счёт он и так не шёл (alien
    приписать некуда), он только держал ревизию незакрытой. Убрали последний —
    ревизия закрывается здесь же, если недостача и излишек уже решены.

    Код, который УЖЕ внесли в реестр, так не убрать: это не ошибка, а решённая
    строка, и трогать её надо разбором реестра, а не итогом ревизии.
    """
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    code = audit_code(body.get("code"))
    if not code:
        return web.json_response({"error": "no_code"}, status=400, headers=CORS_HEADERS)
    a = await db.audit_get(district, day)
    if not a:
        return web.json_response({"error": "no_audit"}, status=404, headers=CORS_HEADERS)
    скан = next((c for c in await db.audit_scan_codes(district, day)
                 if (c.get("code") or "") == code), None)
    if not скан:
        return web.json_response({"error": "no_scan"}, status=404, headers=CORS_HEADERS)
    if (скан.get("verdict") or "") != "alien":
        return web.json_response({"error": "not_alien"}, status=409, headers=CORS_HEADERS)
    doc = await db.qr_get(code)
    if doc and (doc.get("status") or "active") != "deleted":
        return web.json_response({"error": "code_known"}, status=409, headers=CORS_HEADERS)

    await db.audit_scan_del(district, day, code)
    осталось = len([c for c in await db.audit_scan_codes(district, day)
                    if (c.get("verdict") or "") == "alien"])
    fields: dict = {"alien": осталось}
    now_iso = datetime.now(timezone.utc).isoformat()
    if a.get("finished_at") and not a.get("closed_at"):
        _audit_close_if_done({**a, **fields}, fields, now_iso, осталось)
    a = await db.audit_set(district, day, fields)
    log.info(f"[audit] {district} {day}: код {code} убран из итога как ошибочный "
             f"(кем: {str(body.get('as') or '')[:60]}); чужих кодов осталось {осталось}"
             + ("; ревизия закрыта" if a.get("closed_at") else ""))
    return web.json_response({"ok": True, "code": code, "alien_left": осталось,
                              "closed": bool(a.get("closed_at"))}, headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_finish(request):
    """Завершить ревизию: записать пересчёт по камере и разобрать, чего не
    хватает и чего лишнее. body: {district, day?, as?}

    Сошлось — ревизия закрыта сразу. Иначе она ждёт решений: по недостаче —
    кто платит, по излишку — внести на район."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    st, res = await audit_finish(district, day, request["owner_id"],
                                 str(body.get("as") or "").strip()[:60])
    return web.json_response(res, status=st, headers=CORS_HEADERS)


_AUDIT_FIN_LOCKS: dict = {}


def _audit_lock(district: str, day: str) -> asyncio.Lock:
    """Замок ревизии района за сутки: «Завершить», «Возобновить» и «Новая
    ревизия» идут по очереди, второй ждёт первого и читает ревизию заново."""
    return _AUDIT_FIN_LOCKS.setdefault(f"{district}:{day}", asyncio.Lock())


async def audit_finish(district: str, day: str, by: int, who: str, extra: dict = None) -> tuple:
    """(код, отчёт). extra — что дописать в ревизию.

    Под замком: два нажатия в одну секунду (два телефона, повтор запроса)
    записали бы пересчёт и отчёт дважды. Второй ждёт первого и получает «уже
    завершена»."""
    async with _audit_lock(district, day):
        return await _audit_finish(district, day, by, who, extra)


def _stood_at(d: dict, district: str, edge) -> bool:
    """Числилась ли бутылка за районом в момент edge — по реестру: где внесли
    (или вернули после удаления) и куда с тех пор перевозили."""
    born, где, moves = _code_home(d)
    if not d or not born or born > edge:
        return False
    for mv in moves:
        at = _aware(mv.get("at"))
        if at and at <= edge:
            где = mv.get("to") or где
    return где == district


async def _audit_back(district: str, day: str, codes: list) -> dict:
    """{"codes": {код: ключ прежней ревизии}, "date": её день} — свои бутылки,
    которые эта ревизия видела, а прежняя, чей снимок район числит, не нашла.

    Владелец, 7 дек 2026: «после того как закончили какую-то ревизию, там была
    недостача, должно быть так что программа всё равно помнит эти коды, на
    случай если на следующей ревизии эту бутылку всё-таки найдут … пусть пишет
    как излишки, что когда-то этот товар числился на складе, но при последней
    ревизии найден не был, и добавляется всё обратно на склад».

    Код при недостаче из реестра не уходит: бутылка остаётся за районом, и
    камера узнаёт её своей (вердикт ok), а не новой. В «числится» её уже нет —
    прежний снимок записан без неё, — поэтому она выходит излишком и с новым
    снимком возвращается в остаток. Здесь — подпись, откуда излишек: код стоял
    за районом в момент прежнего пересчёта (не приход и не переезд после
    него), а в сканах прежней ревизии его нет. Пересчёт листом кодов не
    знает — после него подписи нет."""
    cnt = await db.get_last_stock_count(district, before_day=None) or {}
    prev = str(cnt.get("day") or "")
    edge = _dt_of(str(cnt.get("counted_at") or ""))
    if not prev or prev == day or not edge or not cnt.get("audit_finished_at"):
        return {}
    видела = {c for c, m in (await db.audit_scan_marks(district, prev)).items() if m.get("pid")}
    out = {}
    for c in codes:
        code = str(c.get("code") or "")
        if not code or code in видела or (c.get("verdict") or "ok") != "ok" or not c.get("product_id"):
            continue
        if _stood_at(await db.qr_get(code) or {}, district, edge):
            out[code] = prev
    if not out:
        return {}
    return {"codes": out, "date": audit_date(await db.audit_get(district, prev) or {}, _day_of(prev))}


def _audit_verdicts(lines: list, codes: list, back: dict = None, held=()) -> tuple:
    """(итоги, недостача, излишек, кодов не в реестре) по строкам ревизии и её
    сканам — одно и то же при завершении и при поздней наклейке
    (_audit_adjust). Строки — с name/unit/price/due/loss, как у _audit_lines.
    back — свои бутылки, которых не нашла прежняя ревизия (_audit_back): в
    излишке они подписаны вердиктом back. held — чужие коды, уже стоящие в
    снимке района (_audit_held): в строках они посчитаны как свои, и в
    излишек второй раз не идут."""
    tot = _audit_totals(lines)
    alien = sum(1 for c in codes if (c.get("verdict") or "") == "alien")
    вернулись = (back or {}).get("codes") or {}
    held = set(held or ())
    by_pid: dict = {}
    for c in codes:
        pid = c.get("product_id") or ""
        if c.get("code") in held:
            continue
        if pid and (c.get("verdict") or "ok") == "ok" and c.get("code") in вернулись:
            by_pid.setdefault(pid, []).append({
                "code": c.get("code", ""), "verdict": "back", "home": "", "home_code": "",
                "label": c.get("label", "")})
        elif pid and (c.get("verdict") or "ok") != "ok":
            by_pid.setdefault(pid, []).append({
                "code": c.get("code", ""), "verdict": c.get("verdict", ""),
                "home": c.get("home", ""), "home_code": OFFICE_CODES.get(c.get("home") or "", "")})
    short_lines = [{"id": l["id"], "name": l["name"], "qty": l["diff"],
                    "loss": l["loss"], "due": l["due"], "price": l["price"], "unit": l["unit"]}
                   for l in lines if l["diff"] > 0]
    over_lines = []
    for l in lines:
        лишние = _line_over(l)
        if лишние <= 0:
            continue
        odd = by_pid.get(l["id"]) or []
        # Своих больше, чем числится, и среди них бутылки из недостачи прежней
        # ревизии — сколько из излишка ими объясняется и каким днём та была.
        своих = max(0.0, -float(l.get("diff") or 0))
        было = min(sum(1 for c in odd if c["verdict"] == "back"), int(-(-своих // 1)))
        over_lines.append({
            "id": l["id"], "name": l["name"], "qty": лишние, "unit": l["unit"],
            **({"back": было, "back_date": (back or {}).get("date") or ""} if было else {}),
            "other": sum(1 for c in odd if c["verdict"] == "other"),
            "written": sum(1 for c in odd if c["verdict"] == "written"),
            "sold": sum(1 for c in odd if c["verdict"] == "sold"),
            "codes": odd})
    short = ({"qty": tot["short_qty"], "aed": tot["short_aed"], "lines": short_lines}
             if short_lines else None)
    over = ({"qty": tot["over_qty"], "lines": over_lines} if over_lines else None)
    return tot, short, over, alien


async def _audit_finish(district: str, day: str, by: int, who: str, extra: dict = None) -> tuple:
    if db.audit_is_driver(day):                      # её завершает driver_audit.finish — без снимка склада
        return 409, {"error": "driver_audit"}
    a = await db.audit_get(district, day) or {}
    if a.get("finished_at"):
        return 409, {"error": "finished", "audit": _audit_view(a)}
    if not a.get("started_at"):
        return 409, {"error": "not_started"}

    await _audit_recode(district, day)
    await _audit_refresh_alien(district, day, a)
    # Заказы в пути — один раз: по ним и «числится», и снимок, и список
    # вписанных в него (fly), всё от одного прочтения.
    try:
        transit = await _audit_in_transit(district)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] {district} {day}: заказы в пути не прочитаны: {e}")
        transit = []
    # Списания, ждущие решения, — так же один раз (_audit_waiting).
    try:
        wo = await _audit_waiting(district)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] {district} {day}: списания на решении не прочитаны: {e}")
        wo = []
    lines, counted = await _audit_lines(district, day, transit, wo)
    stats = await db.audit_scan_stats(district, day)
    # Ни одного скана при непустой кодовой полке — не пересчёт, а пустой
    # заход: снимок лёг бы нулями, склад района показал бы ноль, а решение по
    # недостаче списало бы всё. B3, 6 дек 2026: заход завершили через 25 с
    # после начала, склад четыре минуты стоял на нуле, недостача 368 бут на
    # 85 600 AED; владелец: «на остатке числится ноль бутылок, а когда
    # запускаешь ревизию, ждёт какие-то бутылки». Бросить такой заход —
    # «Отменить ревизию»: пересчёта она не пишет.
    if not int(stats.get("total") or 0) and sum(float(l.get("coded") or 0) for l in lines) > 0:
        return 409, {"error": "no_scans", "audit": _audit_view(a)}
    codes = await db.audit_scan_codes(district, day)
    # До записи снимка: «прежняя» — та ревизия, чей снимок район числит сейчас.
    try:
        back = await _audit_back(district, day, codes)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] {district} {day}: найденные из прежней недостачи не прочитаны: {e}")
        back = {}
    # Чужие коды из прежнего снимка — те же, что учли строки (_audit_lines);
    # тоже до записи своего снимка: после неё «прежним» стал бы он сам.
    try:
        held = sorted(await _audit_held(district, day)) if counted else []
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[audit] {district} {day}: чужие коды прежнего снимка не прочитаны: {e}")
        held = []
    tot, short, over, alien = _audit_verdicts(lines, codes, back, held)

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    who = str(who or "").strip()[:60]
    # Пересчёт ложится временем ПОСЛЕДНЕГО СКАНА, а не нажатия «Завершить»
    # (владелец, 5 окт 2026): полку считали тогда, когда сканировали, и всё
    # проданное после сканов приложение вычтет само. Ревизия Бизнес Бея,
    # отсканированная 22 сен и завершённая 25-го, без этого вернула на склад
    # ~120 проданных за три дня единиц. Сканов нет — временем начала ревизии.
    last_scan = _dt_of(stats.get("at") or "")
    started = _dt_of(a.get("started_at") or "")
    counted_dt = last_scan or started or now
    counted_iso = counted_dt.astimezone(timezone.utc).isoformat()
    # Доводка снимка: что случилось с позицией после её скана и до снимка
    # (см. _audit_drift). Не прочиталось — снимок ложится как увидела камера.
    spans = await db.audit_scan_spans(district, day)
    marks = await db.audit_scan_marks(district, day)
    try:
        drift = await _audit_drift(district, day, a, spans, counted_dt, marks, transit=transit)
    except Exception as e:                           # noqa: BLE001
        log.error(f"[audit] {district} {day}: доводка снимка не посчитана: {e}")
        drift = {}
    for l in lines:
        dr = drift.get(l["id"]) or {}
        # Списание, ждущее решения, снимок держит, пока его не согласуют
        # (snapshot_late по wo_wait): ушло, пока позицию считали, — как заказ
        # в пути (wb); позицию не сканировали — сколько убрали из «числится».
        l["fix0"] = _num((dr.get("fix0") or 0) + (l.get("wait0") or 0))
        l["wn"] = _num(dr.get("wn") or 0)
        l["wb"] = _num((dr.get("wb") or 0) + (l.get("wait") or 0))
        l["late"] = 0
    # Какие списания на решении снимок держит и как (_wait_split): по этому
    # списку согласование отдаёт бутылку, а следующая ревизия знает, что склад
    # её числит, даже если списание старше этого снимка.
    ждут = {wid: как for cell in _wait_split(wo, spans, marks).values()
            for как, rows in cell.items() for wid, _ in rows}
    if ждут:
        log.info(f"[audit] {district} {day}: списаний на решении в снимке {len(ждут)}")
    # Бутылки заказов в пути снимок держит (камера их не видела, склад вычтет
    # их при доставке) — следующая ревизия по этому списку знает, что склад
    # их числит, даже если заказ приняли раньше этого снимка. Отмену после «На
    # месте», которую снимок держит, — тоже: заказ вернут в доставку, запись
    # отмены сотрут, а склад вычтет бутылки при доставке.
    fly = sorted({номер for номер, *_ in transit if номер}
                 | {w["order"] for w in wo if w.get("order") and w["wid"] in ждут})
    if fly:
        log.info(f"[audit] {district} {day}: в пути {len(fly)} заказ(ов): " + ", ".join(fly[:20]))
    доведено = [(l["name"], _num(_line_fix(l, l.get("gone")))) for l in lines
                if _num(_line_fix(l, l.get("gone")))]
    if доведено:
        log.info(f"[audit] {district} {day}: снимок доведён событиями до "
                 f"{counted_dt.isoformat(timespec='minutes')}: "
                 + ", ".join(f"{n} {'+' if v > 0 else ''}{v}" for n, v in доведено[:30]))
    # Пересчёт — обычным документом, в учётных единицах: с него дальше живут
    # заявка и стоимость склада, и ревизия для них — просто свежий снимок.
    doc_lines = _audit_snapshot_lines(lines)
    doc = {"district": district, "district_name": OFFICE_NAMES.get(district, district),
           "day": day, "first_time": False,
           "counted_by": by, "counted_at": counted_iso,
           "lines": doc_lines,
           "short_qty": tot["short_qty"], "short_aed": tot["short_aed"],
           "over_qty": tot["over_qty"],
           "counted_qty": len(doc_lines), "total_qty": len(doc_lines),
           "scan_qty": int(stats.get("total") or 0),
           "audit_started_at": a.get("started_at") or now_iso,
           "audit_finished_at": now_iso, "audit_by": by,
           "marked_qty": len(doc_lines), "matched_qty": tot["matched"],
           "mismatch_qty": tot["mismatched"],
           "fly": fly, "wo_wait": ждут}
    await db.save_stock_count(district, day, doc)
    base_drop()
    fields = {
        "finished_at": now_iso, "finished_by": int(by or 0),
        "finished_by_name": who, "short": short, "over": over, "alien": alien,
        "result": {**tot, "scan_qty": int(stats.get("total") or 0), "counted": counted},
        "lines": [{"id": l["id"], "expected": l["expected"], "coded": l["coded"], "actual": l["actual"],
                   "diff": l["diff"], "noqr": l["noqr"], "loss": l["loss"],
                   "went": l.get("went", 0), "guard": l.get("guard", 0),
                   "wait": l.get("wait", 0), "wait0": l.get("wait0", 0),
                   "other": l.get("other", 0), "other_from": l.get("other_from", ""),
                   "open": l.get("open", 0),
                   "fix0": l.get("fix0", 0), "wn": l.get("wn", 0), "wb": l.get("wb", 0),
                   "late": 0} for l in lines],
        **({"back": back} if back else {}),
        **({"held": held} if held else {}),
        **(extra or {}),
    }
    # Сошлось и чужих кодов нет — закрыта сразу. Чужие коды — это бутылки без
    # места в учёте; ревизия ждёт, пока их внесут (см. _audit_alien).
    if not short and not over and not alien:
        fields["closed_at"] = now_iso
    a = await db.audit_set(district, day, fields)
    log.info(f"[audit] {district} {day}: завершена — не хватает {tot['short_qty']} бут "
             f"/ {tot['short_aed']} AED, излишек {tot['over_qty']}, не в реестре {alien}, "
             f"сканом {stats.get('total', 0)}")
    # «Задним числом» — как и раньше, когда ревизия легла в уже закрытые
    # учётные сутки (решает ключ day). Кроме одного случая: начата сегодня до
    # десяти утра, завершена после десяти — ключ у неё вчерашний, но это та же
    # сегодняшняя ревизия, а не правка закрытого дня (backdate.notify молчит,
    # когда shown — сегодня). В тексте ревизия названа своим календарным днём
    # (audit_date), как и на экранах.
    await backdate.notify(_day_of(day), who, "ревизия",
                          f"{OFFICE_CODES.get(district, district)} — сканом {stats.get('total', 0)}"
                          + (f", недостача {tot['short_aed']} AED" if tot["short_aed"] else ""),
                          shown=audit_date(a, day))
    return 200, await _audit_report(district, day, a)


def _audit_snapshot_lines(lines: list) -> list:
    """Строки снимка склада по итогам ревизии — в учётных единицах.

    Бутылки без кодов камера увидеть не могла — они остаются в снимке как
    были: ревизия судит только о кодовых. Иначе завершённая ревизия района,
    заведённого по листу количеством, обнулила бы его (владелец, 16 сен
    2026: «у нас 16 бутылок на районе, а не 2»)."""
    out = []
    for l in lines:
        u = l["unit"]
        # Камера + без кодов + доводка событиями между сканом позиции и
        # моментом снимка (_audit_drift): снимок — это полка на counted_at.
        fix = _num(_line_fix(l, l.get("gone")))
        e, act = _num(l["expected"]), _num(max(0.0, l["actual"] + l["noqr"] + fix))   # уже в единицах
        row = {"id": l["id"], "name": l["name"], "price": l["price"], "unit": u,
               "was": e, "income": 0, "moved_qty": 0, "sold": 0,
               "expected": e, "actual": act, "diff": _num(e - act),
               "counted": True,
               "mark": "ok" if not l["diff"] and not l.get("other") else "diff"}
        if fix:
            row["fix"] = fix
        out.append(row)
    return out


def _audit_close_if_done(a: dict, fields: dict, now_iso: str, alien_left: int = 0) -> None:
    """Закрыть ревизию, когда решено всё, что требовало решения: недостача,
    излишек и бутылки, чьих кодов не было в реестре."""
    short = fields.get("short", a.get("short"))
    over = fields.get("over", a.get("over"))
    if ((not short or short.get("resolved_at")) and (not over or over.get("resolved_at"))
            and not alien_left):
        if not a.get("closed_at"):
            fields["closed_at"] = now_iso


# ── коды не из реестра ──────────────────────────────────────────────────
# Камера увидела код, которого реестр не знает: бутылка стоит на полке, но
# ни в остатке, ни в пересчёте её нет — приписать её некуда. Такой итог тоже
# должен кончаться решением, а не строкой «кодов не из реестра: N»: бутылку
# вносят как новый товар (приход, src=new), и ревизия закрывается, когда
# внесены все. Решение проверяется по реестру, а не по нажатию кнопки:
# внесли — значит решено.
async def _audit_alien(district: str, day: str) -> dict | None:
    """{qty, left, done, codes:[{code, done, name}]} или None, если чужих кодов не было."""
    codes = [c for c in await db.audit_scan_codes(district, day)
             if (c.get("verdict") or "") == "alien"]
    if not codes:
        return None
    out = []
    for c in codes:
        code = c.get("code") or ""
        doc = await db.qr_get(code) or {}
        done = bool(doc) and (doc.get("status") or "active") != "deleted"
        out.append({"code": code, "done": done,
                    "name": (doc.get("product_name") or "") if done else "",
                    "home_code": OFFICE_CODES.get(doc.get("district") or "", "") if done else ""})
    left = sum(1 for x in out if not x["done"])
    return {"qty": len(out), "left": left, "done": len(out) - left, "codes": out}


async def _audit_refresh_alien(district: str, day: str, a: dict = None, codes=None) -> int:
    """Перед подсчётом: коды, внесённые в реестр после скана, получают
    настоящий вердикт и позицию — иначе возобновлённая ревизия увидела бы
    в них недостачу (в реестре есть, камерой «не видела»). codes — только эти.

    Внесённый руками по ходу идущей ревизии (src=new после её начала) — это
    наклейка на ревизии: бутылка в счёте, приходом не считается (found)."""
    n = 0
    for c in await db.audit_scan_codes(district, day):
        if (c.get("verdict") or "") != "alien" or (codes is not None and c.get("code") not in codes):
            continue
        doc = await db.qr_get(c.get("code") or "")
        if _scan_verdict(doc, district) == "alien":
            continue
        if _by_hand(doc) and not doc.get("found"):
            if a is None:
                a = await db.audit_get(district, day) or {}
            if await _stuck_now(c.get("code") or "", doc, a) and await db.qr_mark_found(
                    c.get("code") or "", district, day, datetime.now(timezone.utc)):
                base_drop()
        # Скан лёг с qty 1 — кода тогда не знали; реестр знает, что это
        # полкоробки (владелец, 3 ноя 2026: Corona и Carlsberg на ревизии
        # JVC — наклейки по 12 банок).
        if await db.audit_scan_update(district, day, c.get("code") or "", _scan_fields(doc, district)):
            n += 1
    return n


async def _audit_adjust(district: str, day: str, a: dict, pid: str, dq: float, why: str = "") -> dict:
    """Завершённая, но не решённая ревизия: засчитать (dq > 0) или снять
    (dq < 0) бутылку позиции pid, которую камера видела, а реестр узнал позже
    (наклейка на ревизии, см. audit_found).

    Пересчитывать строки заново нельзя: пересчёт уже записан, и «числится»
    сравнялось бы с фактом (см. _audit_rows_saved). Поэтому правим
    сохранённое: факт позиции ± dq, разница — по той же формуле, что при
    завершении (зачёт ушедшего, пока позицию считали, не больше разницы), и от
    строк заново — недостача, излишек, итоги и снимок склада."""
    cat = _catalog()
    await _loss_load()
    lines = [dict(l) for l in (a.get("lines") or [])]
    ln = next((l for l in lines if l.get("id") == pid), None)
    if ln is None:
        ln = {"id": pid, "expected": 0, "coded": 0, "actual": 0, "diff": 0, "noqr": 0, "loss": 0}
        lines.append(ln)
    c = _num(ln.get("coded", max(0.0, _num(ln.get("expected") or 0) - _num(ln.get("noqr") or 0))))
    a0, d0 = _num(ln.get("actual") or 0), _num(ln.get("diff") or 0)
    # Разница — по своим кодам: бутылки с кодами другого района лежат в факте,
    # но своими не считаются (см. _audit_lines).
    чуж = _num(ln.get("other") or 0)
    свои0 = _num(max(0.0, a0 - чуж))
    зачёт0 = _num(max(0.0, c - свои0 - d0))
    if "went" in ln:
        ушло = _num(ln.get("went") or 0)
    else:
        # Старые ревизии ушедшего не хранили: оно известно точно, если зачёт
        # был меньше разницы; иначе его хватало на всю разницу — хватит и на
        # меньшую.
        ушло = зачёт0 if зачёт0 + 1e-9 < c - свои0 else float("inf")
    a1 = _num(max(0.0, a0 + dq))
    свои1 = _num(max(0.0, a1 - чуж))
    зачёт1 = _num(min(ушло, max(0.0, c - свои1)))
    d1 = _num(c - свои1 - зачёт1)
    ln["actual"], ln["diff"] = a1, d1
    ln["loss"] = _loss_of(pid, d1) if d1 > 0 else 0
    rows = _audit_rows_saved({"lines": lines})
    for r in rows:
        r["due"] = _sale_of(r["id"], r["diff"]) if r["diff"] > 0 else 0
    codes = await db.audit_scan_codes(district, day)
    tot, short, over, alien = _audit_verdicts(rows, codes, a.get("back"), a.get("held") or ())
    res = {**(a.get("result") or {}), **tot}
    # Снимок склада по итогам ревизии: факт позиции (+ бутылки без кодов) и итоги.
    cnt = await db.get_stock_count(district, day) or {}
    if cnt.get("lines") is not None:
        sl = [dict(l) for l in cnt.get("lines") or []]
        s = next((l for l in sl if l.get("id") == pid), None)
        if s is None:
            p = cat.get(pid) or {}
            s = {"id": pid, "name": p.get("name", ""), "price": _price(p), "unit": _unit(p),
                 "was": 0, "income": 0, "moved_qty": 0, "sold": 0, "expected": 0,
                 "actual": 0, "diff": 0, "counted": True, "mark": "ok"}
            sl.append(s)
        # Факт + без кодов + доводка снимка событиями (зачёт изменился —
        # изменилась и она, см. _line_fix).
        fix = _num(_line_fix(ln, зачёт1))
        s["actual"] = _num(max(0.0, a1 + _num(ln.get("noqr") or 0) + fix))
        s["diff"] = _num(_num(s.get("expected") or 0) - s["actual"])
        s["mark"] = "ok" if not d1 and not чуж else "diff"
        if fix or s.get("fix"):
            s["fix"] = fix
        await db.save_stock_count(district, day, {
            "lines": sl, "short_qty": tot["short_qty"], "short_aed": tot["short_aed"],
            "over_qty": tot["over_qty"], "matched_qty": tot["matched"],
            "mismatch_qty": tot["mismatched"]})
    now_iso = datetime.now(timezone.utc).isoformat()
    fields = {"short": short, "over": over, "alien": alien, "result": res, "lines": lines}
    left = await _audit_alien(district, day) if alien else None
    _audit_close_if_done(a, fields, now_iso, left["left"] if left else 0)
    a = await db.audit_set(district, day, fields)
    if a.get("closed_at") and "closed_at" not in fields and (short or over or (left and left["left"])):
        # Закрылась сама, когда решать было нечего; наклейка дала недостачу
        # или излишек — ревизия снова ждёт решения.
        a = await db.audit_unset(district, day, ["closed_at"]) or {**a, "closed_at": ""}
    base_drop()
    p = cat.get(pid) or {}
    log.info(f"[audit] {district} {day}: {why or 'поправка'} — {p.get('name', pid)} "
             f"{'+' if dq > 0 else ''}{_num(dq)}: факт {a1}, разница {d1}; недостача "
             f"{tot['short_qty']} / {tot['short_aed']} AED, излишек {tot['over_qty']}, "
             f"не в реестре {alien}")
    return a


async def audit_found(code: str, district: str) -> dict | None:
    """«Внести новый товар» для кода, который камера ревизии района уже видела
    «не в реестре», — наклейка на ревизии (владелец, 4 ноя 2026: «те бутылки,
    на которые я доклеивал QR, — это те, которых, по программе, не хватало;
    сделай так, чтобы они компенсировали эти недостачи»).

    Бутылка стояла под камерой — она в счёте той ревизии, а не новый приход:
    код помечается found (qr_manual_events его не видит), скан получает
    настоящий вердикт и позицию. Ревизия идёт — лист покажет бутылку сам.
    Завершена и ждёт решения — результат, недостача, излишек и снимок склада
    поправляются (_audit_adjust); закрывшаяся сама, когда решать было нечего,
    — тоже (камера видела код именно в ней), и с излишком откроется снова.
    Решение по недостаче или излишку уже принято, заход отменён или район с
    тех пор пересчитали — код остаётся обычным приходом, задним числом ничего
    не меняется: прежний снимок складу уже не основа, и бутылка, записанная в
    него, на склад не попала бы.

    Код, который убирали и внесли заново (20 дек 2026), — так же, кроме
    одного: если удаление сняло бутылку с нынешнего остатка, возврат — это
    плюс, а не наклейка (_back_counted). Наклейка этой же идущей ревизии,
    убранная и внесённая снова, остаётся наклейкой.
    {day, state} или None, если ревизии это не касается."""
    doc = await db.qr_get(code) or {}
    if (not _by_hand(doc) or doc.get("status") == "deleted"
            or (doc.get("district") or "") != district):
        return None
    уже = doc.get("found") or {}
    if уже.get("district") == district:              # только что засчитана (audit_code_sync)
        return {"day": str(уже.get("day") or ""), "state": "running"}
    if doc.get("re_at"):
        ряд = (await _lives_now(codes=[code])).get(code) or []
        было = ряд[-2] if len(ряд) > 1 and ряд[-1]["back"] else {}
        if было.get("out"):
            return None
        наклейка = было.get("found") or {}
        день = str(наклейка.get("day") or "")
        if наклейка.get("district") == district and any(
                a.get("district") == district and str(a.get("day") or "") == день
                for a in await db.audits_open()):
            await db.qr_mark_found(code, district, день, datetime.now(timezone.utc))
            base_drop()
            return {"day": день, "state": "running"}
    for s in await db.audit_scans_of_code(district, code):
        if (s.get("verdict") or "") != "alien":
            continue
        day = str(s.get("day") or "")
        a = await db.audit_get(district, day) or {}
        if not a.get("started_at") or a.get("dropped_at"):
            continue
        fin = bool(a.get("finished_at"))
        if fin and ((a.get("short") or {}).get("resolved_at") or (a.get("over") or {}).get("resolved_at")):
            continue
        if fin and str((await db.get_last_stock_count(district, before_day=None) or {}).get("day") or "") != day:
            continue
        await db.qr_mark_found(code, district, day, datetime.now(timezone.utc))
        pid = doc.get("product_id") or ""
        p = _catalog().get(pid) or {}
        qty = float(doc.get("qty") or 1)
        await db.audit_scan_update(district, day, code, _scan_fields(doc, district))
        base_drop()
        метка = doc.get("label") or code[:40]
        if fin:
            await _audit_adjust(district, day, a, pid, qty, f"наклейка {метка} засчитана")
        else:
            log.info(f"[audit] {district} {day}: наклейка {метка} засчитана в идущей "
                     f"ревизии — {p.get('name', pid)}")
        return {"day": day, "state": "pending" if fin else "running"}
    return None


async def audit_unfound(code: str, prev: dict) -> None:
    """Отменили «внести новый товар» у наклейки на ревизии (prev — запись кода
    до отмены): скан снова без позиции, у завершённой нерешённой ревизии
    бутылка снимается с факта."""
    f = (prev or {}).get("found") or {}
    district, day = str(f.get("district") or ""), str(f.get("day") or "")
    if not district or not day:
        return
    doc = await db.qr_get(code)                  # после отмены: нет, убран или прежняя запись
    v = _scan_verdict(doc, district)
    await db.audit_scan_update(district, day, code, _scan_fields(doc, district))
    base_drop()
    a = await db.audit_get(district, day) or {}
    if (not a.get("finished_at") or a.get("dropped_at")
            or (a.get("short") or {}).get("resolved_at") or (a.get("over") or {}).get("resolved_at")):
        return
    метка = prev.get("label") or code[:40]
    a = await _audit_adjust(district, day, a, prev.get("product_id") or "",
                            -float(prev.get("qty") or 1), f"наклейка {метка} снята")
    if v == "ok":
        await _audit_adjust(district, day, a, (doc or {}).get("product_id") or "",
                            float((doc or {}).get("qty") or 1), f"код {метка} остался в реестре")


async def _audit_sync(district: str, day: str, a: dict) -> tuple:
    """(ревизия, коды не из реестра). Завершённая, где всё решено и чужие коды
    уже внесены, закрывается здесь — внесение идёт другим экраном, и момент
    «внесли последнюю» ревизия узнаёт при следующем взгляде на себя.

    Ревизию водителя закрывает только старший — «Проверено» в её отчёте
    (handle_audit_seen): решать в ней нечего, её смотрят, и сошедшуюся тоже."""
    a = a or {}
    alien = await _audit_alien(district, day) if int(a.get("alien") or 0) else None
    if a.get("finished_at") and not a.get("closed_at") and not db.audit_is_driver(day):
        fields: dict = {}
        _audit_close_if_done(a, fields, datetime.now(timezone.utc).isoformat(),
                             alien["left"] if alien else 0)
        if fields:
            a = await db.audit_set(district, day, fields)
            log.info(f"[audit] {district} {day}: закрыта — коды внесены")
    return a, alien


async def audit_sync_pending() -> list:
    """Ревизии, которые всё ещё ждут решения; те, где ждали только внесения
    чужих кодов и коды внесены, закрываются по пути. У каждой — alien_left."""
    out = []
    for a in await db.audits_pending():
        district, day = a.get("district", ""), a.get("day", "")
        a, alien = await _audit_sync(district, day, a)
        if a.get("closed_at"):
            continue
        out.append({**a, "alien_left": alien["left"] if alien else 0})
    return out


@require_owner
@_senior_audit
async def handle_audit_short(request):
    """Решение по недостаче. body: {district, day?, blame: bool, who?, amount?,
    split?: [{who, amount}], note?, as?}

    Недостача записывается списаниями вида «недостача» — по одному на позицию,
    своей рукой владельца, сразу учтёнными. Со склада они ничего не вычитают:
    пересчёт ревизии уже записан без этих бутылок (см. writeoff_since,
    skip_audit). Удержание, если виновный назван, ставится на первое из них —
    тем же удержанием, что у боя: водителю уходит сообщение, в финансах это
    долг."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    a = await db.audit_get(district, day) or {}
    short = a.get("short")
    if not a.get("finished_at") or not short:
        return web.json_response({"error": "no_short"}, status=409, headers=CORS_HEADERS)
    if short.get("resolved_at"):
        return web.json_response({"error": "resolved"}, status=409, headers=CORS_HEADERS)
    # Сначала коды не из реестра. Бутылка с наклейкой, которой реестр не
    # знает, стояла под камерой, но в счёт не пошла: позицию по такому коду не
    # узнать. Чаще всего это и есть «пропавшая» — наклейку переклеили. Пока
    # её не внесли (тогда она засчитывается в эту ревизию, audit_found) или не
    # убрали как ошибочную, недостачу решать рано: её записали бы списанием, а
    # бутылка потом вышла бы излишком (B3, 8 ноя 2026: Merlot 4 и Patron Gold
    # списаны недостачей 11 ноя, внесены 12-го).
    чужие = await _audit_alien(district, day) if int(a.get("alien") or 0) else None
    if чужие and чужие["left"]:
        return web.json_response({"error": "alien_first", "left": чужие["left"]},
                                 status=409, headers=CORS_HEADERS)
    blame = bool(body.get("blame"))
    who = str(body.get("who") or "").strip()[:60]
    note = str(body.get("note") or "").strip()[:200]
    try:
        amount = max(0, int(round(float(body.get("amount") or 0))))
    except (TypeError, ValueError):
        amount = 0
    split = _split_parse(body)
    if split:
        who = ", ".join(x["who"] for x in split)
        amount = sum(x["amount"] for x in split)
    if blame and (not who or not amount):
        return web.json_response({"error": "who_and_amount"}, status=400, headers=CORS_HEADERS)

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    by_name = str(body.get("as") or "").strip()[:60] or "владелец"
    cat = _catalog()
    wids = []
    for l in short.get("lines") or []:
        pid = l.get("id")
        # Количество строки — в учётных единицах, у пива в коробках, и
        # полкоробки обычное дело: int() превращал 0,5 в ноль, и строка
        # ровно в полкоробки решалась отчётом, а списанием не записывалась
        # (на проде 11 ноя 2026: B2 Stella 0,5; B4 Budweiser банка, Corona,
        # Stella по 0,5). Удержание при этом вешается на первое списание —
        # у ревизии из одной такой строки его не было бы вовсе.
        if pid not in cat or not _num(l.get("qty") or 0):
            continue
        wid = await db.writeoff_add({
            "at": now, "day": _day_of(day), "item": pid, "thumb": "",
            "name": cat[pid].get("name", ""), "qty": _num(l["qty"]), "kind": "недостача",
            "note": note, "district": district,
            "district_code": OFFICE_CODES.get(district, ""),
            "by": by_name, "by_id": int(request["owner_id"] or 0),
            "own": True, "state": "ok",
            "decided_at": now, "decided_by": int(request["owner_id"] or 0),
            "decided_by_name": by_name,
            "src": "audit", "audit_day": day,
        }, b"")
        wids.append(wid)
    try:
        await db.writeoff_none_clear(_day_of(day))
    except Exception:                               # noqa: BLE001
        pass
    comp = None
    if blame and wids:
        doc = await db.writeoff_compensate(wids[0], who, amount, note,
                                           request.get("owner_id") or 0, by_name, split)
        if doc:
            comp = _comp_view(doc)
            try:
                await _writeoff_comp_tell(doc)
            except Exception as e:                  # noqa: BLE001
                log.warning(f"[audit] про удержание не сообщили: {e}")
    short = {**short, "resolved_at": now_iso, "blame": blame,
             "who": who if blame else "", "amount": amount if blame else 0,
             "split": split if blame else None, "note": note, "writeoffs": wids,
             "by_name": by_name}
    fields = {"short": short}
    alien = await _audit_alien(district, day) if int(a.get("alien") or 0) else None
    _audit_close_if_done(a, fields, now_iso, alien["left"] if alien else 0)
    a = await db.audit_set(district, day, fields)
    base_drop()
    log.info(f"[audit] {district} {day}: недостача — "
             f"{'удержано %s с %s' % (amount, who) if blame else 'без виновного'}"
             f" · списаний {len(wids)}")
    return web.json_response({**(await _audit_report(district, day, a)), "comp": comp},
                             headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_over(request):
    """Внести излишек на район. body: {district, day?, as?}

    Бутылка с чужой точки переезжает сюда — реестр и книга переездов, как у
    обычного перемещения. Но переезд датируется до пересчёта ревизии: сам
    пересчёт эту бутылку уже видел здесь, и поправка «плюс один» после него
    посчитала бы её дважды. У точки-отправителя поправка работает как надо —
    там пересчёт старше. Списанная или проданная, а на полке живая —
    возвращается в остаток."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    a = await db.audit_get(district, day) or {}
    over = a.get("over")
    if not a.get("finished_at") or not over:
        return web.json_response({"error": "no_over"}, status=409, headers=CORS_HEADERS)
    if over.get("resolved_at"):
        return web.json_response({"error": "resolved"}, status=409, headers=CORS_HEADERS)
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    by_name = str(body.get("as") or "").strip()[:60]
    me = int(request["owner_id"] or 0)
    cat = _catalog()
    # Секундой раньше пересчёта — см. пояснение выше. Пересчёт ревизии с 5 окт
    # 2026 датирован последним сканом, а не нажатием «Завершить» (_audit_finish):
    # «секунда до завершения» при последнем скане за 10 минут до него ложилась
    # ПОСЛЕ пересчёта, и район получал бутылку дважды — в пересчёте и переездом
    # (глубокая проверка 6 дек 2026; на проде так было у B3 19 ноя — две бутылки).
    cnt = await db.get_stock_count(district, day) or {}
    edge = _dt_of(str(cnt.get("counted_at") or "")) or _dt_of(str(a.get("finished_at") or ""))
    before = (edge - timedelta(seconds=1)).isoformat() if edge else now_iso
    moved = restored = 0
    for l in over.get("lines") or []:
        pid = l.get("id")
        p = cat.get(pid) or {}
        for c in l.get("codes") or []:
            code, v = c.get("code") or "", c.get("verdict") or ""
            if not code:
                continue
            if v == "other":
                cdoc = await db.qr_get(code) or {}
                src = cdoc.get("district") or ""
                if src == district:
                    continue
                tid = await db.add_stock_transfer(
                    {"day": _day_of(day), "from": src, "to": district, "product_id": pid,
                     "product_name": p.get("name", ""), "qty": float(cdoc.get("qty") or 1),
                     "src": "qr", "code": code, "by": me, "by_name": by_name,
                     "by_kind": "owner", "audit": day, "at": before})
                if await db.qr_move(code, src, district, tid, me, before):
                    moved += 1
                else:
                    await db.delete_stock_transfer(tid)
            elif v in ("written", "sold"):
                if await db.qr_restore(code, district, me, now_iso):
                    restored += 1
    over = {**over, "resolved_at": now_iso, "moved": moved, "restored": restored,
            "by_name": by_name}
    fields = {"over": over}
    alien = await _audit_alien(district, day) if int(a.get("alien") or 0) else None
    _audit_close_if_done(a, fields, now_iso, alien["left"] if alien else 0)
    a = await db.audit_set(district, day, fields)
    base_drop()
    log.info(f"[audit] {district} {day}: излишек внесён — перевезено {moved}, "
             f"возвращено {restored}")
    return web.json_response(await _audit_report(district, day, a), headers=CORS_HEADERS)


async def _audit_undo_short(a: dict) -> int:
    """Снять решение по недостаче: списания стираются, каждому, с кого
    удерживали, уходит «Удержание снято». Сколько записей стёрто."""
    short = (a or {}).get("short") or {}
    if not short.get("resolved_at"):
        return 0
    n = 0
    for wid in short.get("writeoffs") or []:
        doc = await db.writeoff_get(wid)
        if not doc:
            continue
        comp = doc.get("comp") or {}
        if comp.get("amount"):
            for part in comp.get("split") or [{"who": comp.get("who")}]:
                try:
                    await _writeoff_comp_tell({**doc, "comp": {}, "by": part.get("who") or ""})
                except Exception as e:                      # noqa: BLE001
                    log.warning(f"[audit] о снятом удержании не сообщили: {e}")
        if await db.writeoff_del(wid):
            n += 1
    return n


async def _audit_move_undo(code: str, district: str, day: str) -> bool:
    """Вернуть переезд излишка, который внесла ревизия района за этот день, —
    и только его. True — вернули.

    move_undo_by_code отменяет последний переезд бутылки, чей бы он ни был:
    бутылку после «Внести на район» перевезли дальше — откат возвращал её по
    тому, более позднему переезду, а внесённый ревизией оставался; два
    «Возобновить» разом — второй откатывал прежний, не ревизионный переезд
    (глубокая проверка 6 дек 2026). Отменяем, только если последний переезд
    бутылки записан этой ревизией (audit = день) на этот район."""
    d = await db.qr_get(code)
    last = ((d or {}).get("moves") or [])[-1:]
    tid = str((last[0] if last else {}).get("transfer") or "")
    tr = await db.get_stock_transfer(tid) if tid else None
    if not tr or str(tr.get("audit") or "") != str(day) or (tr.get("to") or "") != district:
        return False
    if not await db.qr_move_undo(code, tid):
        return False
    await db.delete_stock_transfer(tid)
    base_drop()
    log.info(f"[audit] {district} {day}: переезд излишка {(d or {}).get('label') or code[:40]} "
             f"возвращён на {last[0].get('from') or '—'}")
    return True


async def _audit_undo_over(a: dict) -> tuple:
    """Вернуть внесённый излишек: переезды назад, возвращённые в остаток
    бутылки снова помечаются как были. (переездов, возвратов)."""
    over = (a or {}).get("over") or {}
    if not over.get("resolved_at"):
        return 0, 0
    moves = restored = 0
    for l in over.get("lines") or []:
        for c in l.get("codes") or []:
            code, v = c.get("code") or "", c.get("verdict") or ""
            if not code:
                continue
            if v == "other":
                if await _audit_move_undo(code, a.get("district") or "", a.get("day") or ""):
                    moves += 1
            elif v in ("written", "sold"):
                if await db.qr_unrestore(code, v):
                    restored += 1
    return moves, restored


def _fresh(block: dict, keys: tuple) -> dict:
    """Решение снято — от блока остаётся только то, что нашла ревизия."""
    return {k: v for k, v in (block or {}).items() if k in keys}


@require_owner
@_senior_audit
async def handle_audit_short_undo(request):
    """Снять решение по недостаче и выбрать заново. body: {district, day?}
    Ревизия при этом снова «ждёт решения»."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    a = await db.audit_get(district, day) or {}
    short = a.get("short") or {}
    if not a.get("finished_at") or not short.get("resolved_at"):
        return web.json_response({"error": "not_resolved"}, status=409, headers=CORS_HEADERS)
    n = await _audit_undo_short(a)
    await db.audit_set(district, day, {"short": _fresh(short, ("qty", "aed", "lines"))})
    a = await db.audit_unset(district, day, ["closed_at"])
    base_drop()
    log.info(f"[audit] {district} {day}: решение по недостаче снято, списаний стёрто {n}")
    return web.json_response(await _audit_report(district, day, a), headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_over_undo(request):
    """Вернуть внесённый излишек и решить заново. body: {district, day?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    a = await db.audit_get(district, day) or {}
    over = a.get("over") or {}
    if not a.get("finished_at") or not over.get("resolved_at"):
        return web.json_response({"error": "not_resolved"}, status=409, headers=CORS_HEADERS)
    moves, restored = await _audit_undo_over(a)
    await db.audit_set(district, day, {"over": _fresh(over, ("qty", "lines"))})
    a = await db.audit_unset(district, day, ["closed_at"])
    base_drop()
    log.info(f"[audit] {district} {day}: излишек возвращён — переездов {moves}, возвратов {restored}")
    return web.json_response(await _audit_report(district, day, a), headers=CORS_HEADERS)


@require_owner
@_senior_audit
async def handle_audit_reopen(request):
    """Возобновить завершённую ревизию. body: {district, day?, as?}

    Завершить можно рано — забыли полку, спутали район. Всё, что ревизия
    успела записать, откатывается: пересчёт стирается (снимок запишется заново
    при завершении), списания недостачи удаляются, а снятое удержание уходит
    водителю сообщением; переезды излишка возвращаются, бутылки, возвращённые
    в остаток, снова помечаются как были. Сканы остаются — продолжают с того
    места, где остановились."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    st, res = await audit_reopen(district, day, str(body.get("as") or "").strip()[:60])
    return web.json_response(res, status=st, headers=CORS_HEADERS)


async def audit_reopen(district: str, day: str, by_name: str) -> tuple:
    """(код, ответ). Под замком ревизии: два «Возобновить» разом (два телефона,
    повтор запроса) откатывали бы дважды — второй теперь ждёт первого и
    получает «не завершена» (глубокая проверка 6 дек 2026)."""
    if db.audit_is_driver(day):                      # откатывать нечего: driver_audit.reopen
        return 409, {"error": "driver_audit"}
    async with _audit_lock(district, day):
        a = await db.audit_get(district, day) or {}
        if not a.get("finished_at"):
            return 409, {"error": "not_finished"}
        # Возобновить можно только последнюю. После этой район уже считали
        # заново (ревизия теперь не одна на сутки): её снимок — отправная
        # точка следующей, и стереть его значило бы подменить той «числится».
        if await db.audit_newer(district, day):
            return 409, {"error": "not_last"}
        now_iso = datetime.now(timezone.utc).isoformat()
        undone = {"writeoffs": await _audit_undo_short(a)}
        undone["moves"], undone["restored"] = await _audit_undo_over(a)
        await db.delete_stock_count(district, day)
        a = await db.audit_unset(district, day, ["finished_at", "finished_by", "finished_by_name",
                                                "finished_kind", "finished_note",
                                                "closed_at", "short", "over", "alien", "result", "lines",
                                                "back", "held"])
        a = await db.audit_set(district, day, {"reopened_at": now_iso, "reopened_by_name": by_name,
                                              "reopens": int(a.get("reopens") or 0) + 1})
        # Пока ревизия была завершена, коды могли удалить и внести заново.
        await _audit_recode(district, day)
        base_drop()
        log.info(f"[audit] {district} {day}: возобновлена — снято списаний {undone['writeoffs']}, "
                 f"переездов {undone['moves']}, возвратов {undone['restored']}")
        return 200, {"ok": True, "audit": _audit_view(a), "undone": undone}


async def audit_restart(district: str, day: str, by: int, by_name: str) -> tuple:
    """Новая ревизия района в те же учётные сутки — новой записью. (код, ответ).

    Владелец, 7 дек 2026, на окно «Начать новую ревизию? Решения по прежней
    откатятся, её сканы уйдут в архив — счёт начнётся с нуля»: «зачем мне
    высвечивается что все решения откатятся … мне надо чтобы каждая новая
    ревизия была новой ревизией а не переделкой старой … решение принятое по
    самой последней ревизии — самое актуальное, ровно до тех пор пока не будет
    принято решение по новой ревизии».

    С 6 дек новая ревизия в те же сутки была той же записью, начатой с нуля:
    пересчёт прежней стирался, списания недостачи и переезды излишка
    откатывались. Теперь прежняя остаётся как есть — снимок, сканы, отчёт и
    решения; новая ложится на свой ключ (день с номером, audit_now) и
    сравнивает полку с тем, что склад числит сейчас: со снимком прежней и всем,
    что случилось после него. Бутылка, которой прежняя не нашла, а новая
    увидела, выходит излишком и с новым снимком возвращается в остаток
    (_audit_back). Только сегодняшние сутки — в прошлых новая ревизия и так
    своя запись. Отменённый заход в хвосте занимает свой номер заново
    (audit_start уносит его сканы в архив)."""
    if db.audit_is_driver(day):
        return 409, {"error": "driver_audit"}
    today = _biz_day()
    if _day_of(day) != today:
        return 409, {"error": "not_today"}
    async with _audit_lock(district, today):
        rows = await db.audit_docs(district, today)
        a = db.audit_pick(rows) or {}
        if not a.get("finished_at"):
            return 409, {"error": "not_finished", "audit": _audit_view(a)}
        tail = rows[-1]
        if tail.get("dropped_at") and not tail.get("finished_at"):
            key = str(tail.get("day") or "")
        else:
            n = max([1] + [int(k[11:]) for k in (str(r.get("day") or "") for r in rows)
                           if k[10:11] == "." and k[11:].isdigit()])
            key = f"{today}.{n + 1:02d}"
        st, res = await audit_start(district, key, by, by_name)
        if st != 200:
            return st, res
        log.info(f"[audit] {district} {key}: новая ревизия после {a.get('day')} · {by_name or '—'}")
        return 200, {**res, "day": key, "prev": str(a.get("day") or "")}


@require_owner
@_senior_audit
async def handle_audit_restart(request):
    """Начать ревизию района заново в те же сутки. body: {district, day?, as?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = await _audit_of(request, body)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    st, res = await audit_restart(district, day, request["owner_id"],
                                  str(body.get("as") or "").strip()[:60] or "STAR")
    return web.json_response(res, status=st, headers=CORS_HEADERS)


@require_owner
async def handle_audit_report(request):
    """Отчёт ревизии: чем кончилась и что решено. ?district=&day="""
    district, day = await _audit_of(request)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    a = await db.audit_get(district, day)
    if not a or not a.get("finished_at"):
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    return web.json_response(await _audit_report(district, day, a), headers=CORS_HEADERS)


@require_owner
async def handle_audit_seen(request):
    """«Проверено»: старший посмотрел ревизию водителя. body: {district, day, as?}

    Владелец, 20 дек 2026: «она просто должна оповещать старшего, что ревизия
    была проведена, и её нужно просто проверить, посмотреть; на это должен быть
    отдельный алерт в чек-листе». Отметка снимает строку «Проверить саморевизию»
    в чек-листе, больше ничего не меняет. Повтор — не ошибка."""
    try:
        body = await request.json()
    except Exception:                                # noqa: BLE001
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district, day = str(body.get("district") or "").strip(), str(body.get("day") or "").strip()
    if district not in OFFICE_IDS or not db.audit_is_driver(day):
        return web.json_response({"error": "unknown_audit"}, status=400, headers=CORS_HEADERS)
    async with _audit_lock(district, day):
        a = await db.audit_get(district, day) or {}
        # Водитель мог возобновить её, пока отчёт был открыт: смотреть рано.
        if not a.get("finished_at"):
            return web.json_response({"error": "not_finished"}, status=409, headers=CORS_HEADERS)
        if not a.get("closed_at"):
            by_name = str(body.get("as") or "").strip()[:60]
            a = await db.audit_set(district, day, {
                "closed_at": datetime.now(timezone.utc).isoformat(),
                "closed_by": int(request["owner_id"] or 0), "closed_by_name": by_name})
            log.info(f"[audit] {district} {day}: ревизию водителя посмотрели · {by_name or '—'}")
    return web.json_response({"ok": True, "audit": _audit_view(a)}, headers=CORS_HEADERS)


def _minutes_between(a, b):
    """Сколько минут прошло между двумя отметками ISO; не разобрать — None."""
    try:
        t1 = datetime.fromisoformat(str(a).replace("Z", "+00:00").replace(" ", "T"))
        t2 = datetime.fromisoformat(str(b).replace("Z", "+00:00").replace(" ", "T"))
    except (TypeError, ValueError):
        return None
    if t1.tzinfo is None: t1 = t1.replace(tzinfo=timezone.utc)
    if t2.tzinfo is None: t2 = t2.replace(tzinfo=timezone.utc)
    return max(0, int((t2 - t1).total_seconds() // 60))


@require_owner
async def handle_audits(request):
    """История ревизий: что и когда закрывали. Только заголовки — сами позиции
    приходят с /stock/result, когда открывают конкретную."""
    try:
        limit = max(1, min(200, int(request.query.get("limit", "60") or 60)))
    except ValueError:
        limit = 60
    rows = await db.get_finished_audits(limit=limit)
    out = []
    for c in rows:
        a = await db.audit_get(c.get("district", ""), c.get("day", "")) or {}
        v = _audit_view(a)
        short, over = (v["short"] or {}), (v["over"] or {})
        res = v["result"] or {}
        started = c.get("audit_started_at", "")
        finished = c.get("audit_finished_at", "")
        out.append({
            "state": v["state"] if a else "closed",
            "closed_at": v["closed_at"],
            "short_open": bool(short and not short.get("resolved_at")),
            "over_open": bool(over and not over.get("resolved_at")),
            "district": c.get("district", ""),
            "district_code": OFFICE_CODES.get(c.get("district"), ""),
            "district_name": OFFICE_NAMES.get(c.get("district"), c.get("district", "")),
            "day": c.get("day", ""),
            # day — учётный ключ (им открывают отчёт), date — каким днём
            # ревизия подписана на экране: календарным, по её началу.
            "date": audit_date({"started_at": a.get("started_at") or started,
                                "finished_at": a.get("finished_at") or finished}, c.get("day", "")),
            "scan_qty": int(c.get("scan_qty") or 0),
            "started_at": started,
            "finished_at": finished,
            "total": int(c.get("total_qty") or 0),
            "matched": int(c.get("matched_qty") or 0),
            "mismatched": int(c.get("mismatch_qty") or 0),
            "short_qty": c.get("short_qty") or 0,
            "short_aed": int(c.get("short_aed") or 0),
            "over_qty": c.get("over_qty") or 0,
            # Для страницы истории: кто считал и сколько это заняло, чем
            # кончилось решение по недостаче и куда делся излишек.
            "started_by": v["started_by"],
            "finished_by": a.get("finished_by_name", "") or "",
            "minutes": _minutes_between(started, finished),
            "expected": res.get("expected"), "actual": res.get("actual"),
            "positions": res.get("positions"), "alien": v["alien"],
            "short_resolved": bool(short.get("resolved_at")),
            "short_blame": bool(short.get("blame")),
            "short_who": short.get("who", "") or "",
            "short_amount": int(short.get("amount") or 0),
            "over_resolved": bool(over.get("resolved_at")),
            "over_moved": int(over.get("moved") or 0),
            "over_restored": int(over.get("restored") or 0),
            "alien_open": bool(a and v["alien"] and v["state"] == "pending"),
        })
    return web.json_response({"audits": out}, headers=CORS_HEADERS)


@require_owner
async def handle_result(request):
    district = (request.query.get("district") or "").strip()
    day = (request.query.get("day") or "").strip() or _biz_day()
    c = await db.get_stock_count(district, day)
    if not c:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    c.pop("_id", None)
    lines = c.get("lines", [])
    # В отчёте нужны и расхождения, и то, что менеджер отметил крестиком: он мог
    # поправить число до совпадения с ожидаемым, и diff обнулился — но факт,
    # что на полке лежало иначе, из отчёта пропадать не должен.
    c["lines"] = sorted(
        [l for l in lines if l.get("diff") or l.get("mark") == "diff"],
        key=lambda l: -abs((l.get("diff") or 0) * (l.get("price") or 0)))
    c["counted_lines"] = sum(1 for l in lines if l.get("counted"))
    c["district_code"] = OFFICE_CODES.get(c.get("district"), "")
    return web.json_response(c, headers=CORS_HEADERS)


# ── Движения позиции за день ────────────────────────────────────────────────
# Владелец, 4 окт 2026: «каждую позицию можно развернуть и посмотреть, почему
# и за счёт чего менялось состояние склада, куда ушли бутылки и откуда пришли
# — за каждый день отдельно». Лента событий по позиции в районе за учётные
# сутки: продажи (водитель, заказ), приёмка кодами и без сканирования,
# внесённое руками, переезды между районами, списания, пересчёт ревизии.
# Остаток на начало и конец суток — тем же расчётом, что экран склада
# (stock_at / _district_base), поэтому лента и цифры в таблице из одного
# источника. Досканирование принятого без кодов и коды cover остаток не
# меняют — показываются нулём. Удаление кода — минус, внесение заново — плюс
# (владелец, 20 дек 2026; _life_book); код, который на складе не числился,
# удалён нулём.
FLOW_KINDS = ("sale", "intake", "noscan", "manual", "move_in", "move_out", "writeoff", "count", "rescan", "drop", "back", "found")


def _flow_iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat().replace("+00:00", "")


async def _flow_events(day: str, pid: str, start: datetime, end: datetime, cat: dict) -> dict:
    """{район: [события]} за окно [start, end) по позиции pid."""
    out: dict = {o: [] for o in OFFICE_IDS}

    def put(o, **e):
        if o in out:
            out[o].append(e)

    # продажи — по моменту доставки, как в основе склада
    for o in await db.sold_orders_between(_flow_iso(start), _flow_iso(end)):
        oid = _stock_office(o)                    # с чьей полки уехало, не район адреса
        ts = _dt_of(o.get("delivered_at") or o.get("timestamp") or "")
        if oid not in out or not ts or ts < start or ts >= end:
            continue
        # Заказ записан на другой район — в ленте это видно: «заказ B5».
        foreign = (o.get("office_id") or "") not in ("", oid)
        for it in (o.get("items") or []):
            p, q = sale_item(it, cat)
            if p == pid and q:
                put(oid, kind="sale", at=ts, qty=-float(q), who=str(o.get("driver") or ""),
                    ref=str(o.get("order_id") or ""),
                    **({"office": OFFICE_CODES.get(o.get("office_id"), str(o.get("office_id")))} if foreign else {}))
    # Коды, которые убирали и вносили заново: каждая жизнь — своими событиями,
    # под названием, которое у кода тогда было. Сколько событие дало складу,
    # решает пересчёт, действовавший в его минуту, — как в основе склада.
    жизни: list = []
    try:
        from config_staff import display_name as _dn
        пересчёты = {o: await db.get_stock_counts_recent(o, limit=40) for o in OFFICE_IDS}

        def тогда(t):
            """Пересчёты районов, действовавшие в момент t (см. _count_at)."""
            return {o: next((c for c in rows if (_dt_of(c.get("counted_at") or "") or end) <= t), None)
                    for o, rows in пересчёты.items()}
        for code, ряд in _lives_until(await db.qr_lives(start), end).items():
            for i, L in enumerate(ряд):
                if L["pid"] != pid:
                    continue
                for at, чем in ((L["start"], "in"), (L["end"], "out")):
                    if not at or not start <= at < end:
                        continue
                    было = (await _life_book({code: [dict(x) for x in ряд[:i + 1]]}, тогда(at)))[code][-1]
                    if чем == "in" and not L["back"]:
                        жизни.append({**было, "_at": at})     # внесли впервые — вместе с остальными кодами
                        continue
                    who = _dn(L["del_by"] if чем == "out" else L["by"], "")
                    who, ref = "" if who == "—" else who, L["label"] or code
                    if чем == "in":
                        put(L["home"], kind="back", at=at, qty=было["in"], who=who, ref=ref)
                        continue
                    for o in {L["at_end"], *было["out"]}:
                        put(o, kind="drop", at=at, qty=-float(было["out"].get(o) or 0), who=who, ref=ref)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[stock] лента: удалённые и внесённые заново не прочитаны: {e}")
    # коды: приёмка, cover, внесённые руками
    codes = await db.qr_codes_between(pid, start, end)
    codes += [{"_id": L["code"], "at": L["_at"], "qty": L["qty"], "driver": L["driver"], "by": L["by"],
               "supply_id": L["supply_id"], "origin": L["home"], "src": L["src"], "found": L["found"],
               "label": L["label"]} for L in жизни if L["src"] in ("intake", "cover", "new")]
    groups: dict = {}
    for c in codes:
        at = c.get("at")
        at = at if isinstance(at, datetime) else _dt_of(str(at or ""))
        if not at:
            continue
        at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
        oid = str(c.get("origin") or c.get("district") or "")
        if oid not in out:
            continue
        try:
            q = float(c.get("qty") or 1) or 1.0
        except (TypeError, ValueError):
            q = 1.0
        src = c.get("src")
        if src == "new":
            if c.get("found"):
                # Наклейка на ревизии: бутылка посчитана ревизией, прихода нет.
                if start <= at < end:
                    put(oid, kind="found", at=at, qty=0.0, who=str(c.get("driver") or ""),
                        ref=str(c.get("label") or c.get("_id") or ""))
                continue
            key = (oid, "manual", str(c.get("driver") or c.get("by") or ""), at.strftime("%H:%M"))
            g = groups.setdefault(key, {"kind": "manual", "at": at, "to": at, "qty": 0.0, "n": 0,
                                        "who": str(c.get("driver") or ""), "ref": ""})
        else:
            sid = str(c.get("supply_id") or "")
            # Код приёмки — приход, и после «принято без сканирования» тоже: на
            # склад бутылка попадает только кодом (владелец, 12 ноя 2026).
            # cover — код к бутылке, которую пересчёт уже видел: остаток не
            # растёт, это «досканировано».
            neutral = src == "cover"
            kind = "rescan" if neutral else "intake"
            key = (oid, kind, sid, str(c.get("driver") or ""))
            g = groups.setdefault(key, {"kind": kind, "at": at, "to": at, "qty": 0.0, "n": 0,
                                        "who": str(c.get("driver") or ""), "ref": sid})
        g["n"] += 1
        g["at"] = min(g["at"], at); g["to"] = max(g["to"], at)
        if g["kind"] != "rescan":
            g["qty"] += q
    for (oid, *_), g in groups.items():
        put(oid, **g)
    # принято без сканирования: план − недовоз − отсканированное к той минуте.
    # Остаток это не меняет (qty 0): бутылки без кодов на складе не числятся,
    # пока их не отсканируют; сколько их — в n.
    try:
        import bizday as _bz
        since_day = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=5)).strftime("%Y-%m-%d")
        for sup in await db.supplies_since(since_day, limit=60):
            sid = str(sup.get("_id") or "")
            for oid, t in (sup.get("tasks") or {}).items():
                ns = t.get("noscan_at")
                ns = ns if isinstance(ns, datetime) else _dt_of(str(ns or ""))
                if not ns or oid not in out:
                    continue
                ns = ns if ns.tzinfo else ns.replace(tzinfo=timezone.utc)
                if ns < start or ns >= end:
                    continue
                it = next((i for i in (sup.get("items") or []) if i.get("id") == pid), None)
                if not it:
                    continue
                need = float((it.get("by_district") or {}).get(oid) or 0)
                before = await db.supply_codes_until(sid, oid, ns)
                rem = max(0.0, need - _task_miss(t, pid) - float(before.get(pid) or 0))
                if rem > 0:
                    put(oid, kind="noscan", at=ns, qty=0.0, n=rem, who=str(t.get("noscan_by") or t.get("driver") or ""), ref=sid)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[stock] лента: без сканирования не прочитано: {e}")
    # переезды между районами
    for m in await db.stock_transfers_after(_flow_iso(start)):
        if m.get("product_id") != pid:
            continue
        at = _dt_of(m.get("at") or "")
        if not at or at >= end:
            continue
        try:
            q = float(m.get("qty") or 0)
        except (TypeError, ValueError):
            continue
        if not q:
            continue
        who = str(m.get("by_name") or "")
        f, t = m.get("from"), m.get("to")
        путь = {**m, **(m.get("pair") or {})}            # откуда и куда — словами (back_by_code)
        if f in out:
            put(f, kind="move_out", at=at, qty=-q, who=who, ref=OFFICE_CODES.get(путь["to"], путь["to"] or ""))
        if t in out:
            put(t, kind="move_in", at=at, qty=q, who=who, ref=OFFICE_CODES.get(путь["from"], путь["from"] or ""))
    # списания
    for w in await db.writeoffs_between(pid, start, end):
        oid = w.get("district") or ""
        at = w.get("at")
        at = at if isinstance(at, datetime) else _dt_of(str(at or ""))
        if oid not in out or not at:
            continue
        at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
        try:
            q = float(w.get("qty") or 0)
        except (TypeError, ValueError):
            q = 0.0
        if q:
            put(oid, kind="writeoff", at=at, qty=-q, who=str(w.get("by") or ""), ref=str(w.get("kind") or ""))
    # пересчёт (ревизия) в этот день: разница с тем, что числилось
    for oid in OFFICE_IDS:
        try:
            counts = await db.get_stock_counts_recent(oid, limit=6)
        except Exception:                                        # noqa: BLE001
            counts = []
        for c in counts:
            at = _dt_of(c.get("counted_at") or "")
            if not at or at < start or at >= end:
                continue
            ln = next((l for l in (c.get("lines") or []) if l.get("id") == pid), None)
            if not ln:
                continue
            try:
                diff = float(ln.get("diff") or 0); actual = float(ln.get("actual") or 0)
            except (TypeError, ValueError):
                diff, actual = 0.0, 0.0
            put(oid, kind="count", at=at, qty=diff, who=str(c.get("counted_by_name") or ""), ref=_num(actual))
    for ev in out.values():
        ev.sort(key=lambda e: e["at"])
    return out


@require_owner
async def handle_flow(request):
    """GET /api/owner/stock/flow?day=&product=&district= — движения позиции за
    учётные сутки по районам (district пустой — все пять)."""
    import bizday
    day = (request.query.get("day") or "").strip() or _biz_day()
    pid = (request.query.get("product") or "").strip()
    oid = (request.query.get("district") or "").strip()
    cat = _catalog()
    if pid not in cat:
        return web.json_response({"error": "unknown_product"}, status=400, headers=CORS_HEADERS)
    if oid and oid not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    try:
        start = bizday.day_start(day).astimezone(timezone.utc)
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    today = _biz_day()
    live = day >= today
    end = datetime.now(timezone.utc) if live else bizday.day_start(bizday.next_day(day)).astimezone(timezone.utc)
    opening = await stock_at(day)
    closing = await _district_base(today) if live else await stock_at(bizday.next_day(day))
    events = await _flow_events(day, pid, start, end, cat)
    p = cat[pid]
    rows = []
    for o in ([oid] if oid else OFFICE_IDS):
        ob, cb = opening.get(o) or {}, closing.get(o) or {}
        ev = events.get(o) or []
        # Пересчёт — не «разница с тем, что ждала ревизия», а скачок остатка:
        # сколько числилось по ленте к той минуте и сколько насчитали. Иначе
        # ревизия, подтвердившая цифру трёхдневной давности, показывала ноль,
        # а остаток за день менялся на то, чего в ленте не было (владелец,
        # 5 окт 2026, Gold Label в Бизнес Бее: 1 → 8 при приёмке +3).
        bal = float((ob.get("have_exact") or {}).get(pid) or 0) if ob.get("counted") else None
        for e in ev:
            if e["kind"] == "count":
                actual = float(e.get("ref") or 0)
                if bal is not None:
                    e["was"] = _num(bal)
                    e["qty"] = actual - bal
                bal = actual
            elif bal is not None and e["kind"] != "rescan":
                # Как в основе: ниже нуля полка не уходит, а списанное сверх
                # остатка видно у самого события — «сверх остатка N».
                nb = bal + float(e["qty"])
                if nb < 0 and e["kind"] == "drop":
                    e["qty"], nb = -bal, 0.0         # полка на нуле — снимать нечего
                elif nb < 0:
                    e["zero"] = _num(-nb)
                bal = max(0.0, nb)
        rows.append({"id": o, "code": OFFICE_CODES.get(o, ""), "name": OFFICE_NAMES.get(o, o),
                     "open": _num(float((ob.get("have_exact") or {}).get(pid) or 0)) if ob.get("counted") else None,
                     "close": _num(float((cb.get("have_exact") or {}).get(pid) or 0)) if cb.get("counted") else None,
                     "events": [{**e, "at": e["at"].isoformat(), "to": e["to"].isoformat() if isinstance(e.get("to"), datetime) else "",
                                 "qty": _num(e["qty"]), **({"was": e["was"]} if "was" in e else {})} for e in ev],
                     "sum": {k: _num(sum(e["qty"] for e in ev if e["kind"] == k)) for k in FLOW_KINDS}})
    return web.json_response({"day": day, "today": today, "live": live,
                              "product": {"id": pid, "name": p.get("name", ""), "unit": _unit(p)},
                              "districts": rows}, headers=CORS_HEADERS)


async def _order_by(request, body: dict, day: str, districts=()) -> str:
    """Кто правит заявку — подпись для хронологии; правку операторской ещё и
    отмечаем у заявки дня — и у районов, чью часть она затронула (districts):
    каждый оператор отвечает за свой район, и на карточке района в STAR видно,
    кто его правил (владелец, 12 дек 2026).

    Операторы ходят в эти же обработчики (operator_routes снимает охрану и
    кладёт на запрос by_operator — имя оператора). Раньше их правки ложились
    в хронологию словом «старший», а у самой заявки следа не было вовсе, и в
    STAR нельзя было понять, трогали ли её операторы (владелец, 10 дек 2026:
    «я не вижу, редактировали операторы эту заявку или нет … пусть там будет
    надпись „отредактирована оператором“»)."""
    op = str(request.get("by_operator") or "").strip()[:60]
    if not op:
        return str(body.get("as") or "").strip()[:60] or "старший"
    try:
        await db.zayavka_op_touch(day, op, districts)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] отметка «заявку правил оператор» не записана: {e}")
    return op if op == "оператор" else f"{op} · оператор"


def _op_edit(op: dict) -> dict | None:
    """Отметка «заявку правил оператор» для экрана: времена — строками ISO."""
    if not (op or {}).get("at"):
        return None
    iso = lambda v: v.isoformat() if hasattr(v, "isoformat") else str(v or "")
    return {"at": iso(op.get("at")), "first_at": iso(op.get("first_at") or op.get("at")),
            "by": str(op.get("by") or ""), "n": int(op.get("n") or 0)}


# С какой заявки (день смены) у района есть состояние его части. Заявка смены
# 11 дек 2026 — первая, которую операторы правили по районам (выложено 12 дек
# в 06:12 по Дубаю). У заявок раньше отметок по районам нет: на каждой карточке
# стояло бы «Не согласована», хотя правили их без этого правила, — у них
# состояния нет вовсе, карточки как были.
REVIEW_FROM = "2026-12-11"


def _review(n_op: int, off_op: bool, ok: dict, closed_at, op: dict, off_by: dict) -> dict:
    """Что оператор сделал со своей частью заявки — для карточки района.

    Владелец, 12 дек 2026: «на каждом районе по отдельности получается должно
    будет писать — согласовали ли они эту заявку или редактировали —
    согласовали значит оставили ровно в том виде как она была сформирована
    ботом, отредактировали значит вносили изменения; если еще не
    редактировали или не согласовывали тоже должно показывать».

    edited — в части района стоит правка оператора: его число, которое
    отступает от расчёта (n — сколько таких позиций), или район снят
    оператором. agreed — правок оператора нет, и оператор нажал
    «Согласовать». none — ни того, ни другого. Правка сильнее согласования:
    согласуют расчёт, и «согласована» у части с правкой было бы неправдой;
    вернули расчёт — согласование, если оно было, снова в силе.
    Согласование, данное до последнего закрытия смены района (closed_at), не
    считается: район открывали заново, и расчёт с тех пор мог стать другим.

    → {state, by, at, n, ok}: кто и когда (у edited — последняя правка
    оператора, у agreed — согласование); ok — действующее согласование
    {by, at} или None, оно отдаётся и у отредактированной части."""
    iso = lambda v: v.isoformat() if hasattr(v, "isoformat") else str(v or "")
    когда, закрыт = _aware((ok or {}).get("at")), _aware(closed_at)
    согл = ({"by": str(ok.get("by") or ""), "at": iso(ok.get("at"))}
            if когда is not None and (закрыт is None or когда >= закрыт) else None)
    if n_op or off_op:
        кто = op if (op or {}).get("at") else (off_by or {})
        return {"state": "edited", "by": str(кто.get("by") or ""), "at": iso(кто.get("at")),
                "n": int(n_op), "ok": согл}
    if согл:
        return {"state": "agreed", "by": согл["by"], "at": согл["at"], "n": 0, "ok": согл}
    return {"state": "none", "by": "", "at": "", "n": 0, "ok": None}


def _off_by(v: dict) -> dict | None:
    """Кто выключил район из заявки — для экрана: имя, время строкой ISO и
    признак «из операторской»."""
    if not (v or {}).get("at"):
        return None
    at = v.get("at")
    return {"by": str(v.get("by") or ""), "op": bool(v.get("op")),
            "at": at.isoformat() if hasattr(at, "isoformat") else str(at or "")}


async def order_asm(day: str = "") -> dict:
    """Заявка, которая собирается по районам: {day, buy_day, closed} или {}.

    Общая заявка собирается один раз, когда смену закрыл последний район
    (shift_end → freeze_order), — это не менялось. Но ждать последнего незачем
    тому, кто закрылся первым: продажи его района уже окончательны, и его
    часть заявки можно править (владелец, 12 дек 2026: «один район закрыл
    кто-то … открывай тогда заявку хотя бы частично на теком, чтобы оператор
    с текома уже мог редактировать свою часть. Потом бизнес-бэй закрылся, он
    может редактировать свою часть … чтобы не ждать, пока последний район
    закроет смену»).

    Собирается — значит: заявки текущих учётных суток ещё нет, а хотя бы один
    район этих суток смену закрыл. closed — {район: {at, by}}: когда и кто
    закрыл. day — про какие сутки спрашивают: не текущие — ответ пустой.
    Район открыли заново — его часть снова закрыта; правки, которые в ней
    успели сделать, лежат на месте и вернутся с повторным закрытием."""
    biz = _biz_day()
    if day and day != biz:
        return {}
    try:
        if await db.zayavka_freeze_meta(biz):
            return {}
        shifts = await db.shifts_for_day(biz)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] смены районов для заявки не прочитаны: {e}")
        return {}
    closed = {o: {"at": (shifts[o] or {}).get("closed_at"),
                  "by": str((shifts[o] or {}).get("by_name") or "")}
              for o in OFFICE_IDS if o in shifts}
    if not closed:
        return {}
    return {"day": biz, "buy_day": next_day(biz), "closed": closed}


async def order_now() -> dict:
    """Какую заявку правят сейчас: {day, buy_day, live, parts, ready}.

    Собирается по районам (order_asm) — она: parts, а ready — районы, которые
    закрыли смену и чья часть открыта. Иначе — последняя собранная: она
    «живая», пока день закупки по ней не прошёл, и открыта вся.
    Назавтра она отработана: товар по ней забрали вчера, и пока ни один район
    текущей смены не закрылся, править нечего. Панель
    оператора открывала последнюю собранную в любом случае, и 11 дек 2026
    операторы с 05:52 до 06:22 (смену закрыли в 06:24) внесли 38 правок во
    вчерашнюю, уже принятую заявку: в новую из них не попала ни одна, а в
    старой они легли поверх ответа магазина. STAR этим не пользуется: старший
    смотрит и прошлую заявку, и её правку ему никто не закрывал."""
    asm = await order_asm()
    if asm:
        return {"day": asm["day"], "buy_day": asm["buy_day"], "live": True,
                "parts": True, "ready": [o for o in OFFICE_IDS if o in asm["closed"]]}
    try:
        last = await db.zayavka_freeze_last_meta()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[stock] последняя заявка не прочитана: {e}")
        last = {}
    day = last.get("day") or ""
    buy = (last.get("buy_day") or next_day(day)) if day else ""
    return {"day": day, "buy_day": buy, "live": bool(day) and buy >= _cal_day(),
            "parts": False, "ready": list(OFFICE_IDS)}


async def order_agree(day: str, district: str, on: bool, op: str = "") -> tuple:
    """Оператор согласовал часть заявки своего района (on) или снял согласование.

    Владелец, 12 дек 2026: на каждом районе в STAR — «согласовали ли они эту
    заявку или редактировали — согласовали значит оставили ровно в том виде
    как она была сформирована ботом». Поэтому согласовать можно только часть
    без правок оператора: с правкой она «отредактирована», и это уже ответ
    (409 edited). Снятый район согласовывать нечего (409 district_off); район,
    чья смена идёт, — рано (409 shift_open). Повтор ничего не меняет: кто и
    когда согласовал, остаётся прежним. Согласование — не правка: отметку
    «заявку правил оператор» оно не ставит, клеток не трогает.

    Зовёт operator_routes — за той же проверкой, что правка клетки: свой
    район, заявка этих суток, не тест-режим. В STAR такой кнопки нет: старший
    видит состояние района, а согласует его оператор.

    → (ответ, код): {ok, district, on, review} — on: согласование действует;
    review — состояние части района после действия (_review)."""
    if district not in OFFICE_IDS:
        return {"error": "unknown_district"}, 400

    async def район() -> dict:
        data = await order_rows(day)
        return next((x for x in data.get("districts") or [] if x.get("id") == district), None) or {}

    x = await район()
    if x.get("review") is None and not x.get("wait"):
        return {"error": "order_closed"}, 409     # у заявки нет состояний районов
    rv = x.get("review") or {}
    кто = str(op or "").strip()[:60]
    подпись = кто if кто in ("", "оператор") else f"{кто} · оператор"
    import supply_log
    if on:
        if x.get("wait"):
            return {"error": "shift_open"}, 409
        if x.get("off"):
            return {"error": "district_off"}, 409
        if rv.get("state") == "edited":
            return {"error": "edited"}, 409
        if not rv.get("ok"):
            await db.zayavka_ok_set(day, district, "" if кто == "оператор" else кто)
            log.info(f"[stock] заявка {day}: район {district} согласован оператором")
            await supply_log.add("order_ok", day=day, district=district, who=подпись or "оператор")
    else:
        await db.zayavka_ok_set(day, district, None)
        if rv.get("ok"):
            log.info(f"[stock] заявка {day}: согласование района {district} снято")
            await supply_log.add("order_ok_off", day=day, district=district, who=подпись or "оператор")
    rv = (await район()).get("review") or {}
    return {"ok": True, "district": district, "on": bool(rv.get("ok")), "review": rv}, 200


@require_owner
async def handle_order_edit(request):
    """Поправить количество в заявке руками.

    Правится клетка «позиция × точка», а не итог: развозить всё равно по
    точкам, и правка «дай на десять меньше» без указания, где именно меньше,
    не превращается в заявку. Пустое значение снимает правку и возвращает
    расчёт."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)

    day = (body.get("day") or "").strip() or _biz_day()
    pid = (body.get("id") or "").strip()
    if pid not in _catalog():
        return web.json_response({"error": "unknown_product"}, status=400, headers=CORS_HEADERS)
    district = (body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)

    qty = body.get("qty")
    if qty is None or qty == "":
        await db.zayavka_edit_set(day, pid, district, None)
    else:
        try:
            qty = max(0, min(9999, int(round(float(str(qty).replace(",", "."))))))
        except (TypeError, ValueError):
            return web.json_response({"error": "bad_qty"}, status=400, headers=CORS_HEADERS)
        # Чьё число: оператора — тогда часть района в STAR «отредактирована»;
        # старшего — отметка оператора с клетки снимается (db.zayavka_edit_set).
        await db.zayavka_edit_set(day, pid, district, qty,
                                  op=bool(str(request.get("by_operator") or "").strip()))
    # Хронология заявки (supply_log): кто, что и на сколько поправил.
    import supply_log
    await supply_log.add("order_edit", day=day, district=district,
                         who=await _order_by(request, body, day, [district]),
                         note=f"{_catalog().get(pid, {}).get('name') or pid} · "
                              + ("расчёт" if qty is None or qty == "" else str(qty)))

    data = await order_rows(day)
    row = next((r for r in data["all_rows"] if r["id"] == pid), None)
    return web.json_response({"ok": True, "row": row,
                              "total_qty": data["total_qty"], "total_aed": data["total_aed"],
                              "total_cost": data["total_cost"],
                              "edited_count": data["edited_count"],
                              "rows_count": len(data["rows"])},
                             headers=CORS_HEADERS)


@require_owner
async def handle_order_district(request):
    """Выключить район из заявки или вернуть. body: {day?, district, off}

    Владелец, 24 сен 2026: «закупка нужна честно прям именно на один билдинг,
    дай все остальные вручную отменить и отправить на Барракуду». Решение
    живёт один день: назавтра заявка собирается заново."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    day = (body.get("day") or "").strip() or _biz_day()
    district = (body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    off = bool(body.get("off"))
    # Снять можно и последний район: сняты все — магазину сегодня не везём
    # ничего (владелец, 16 дек 2026: «сделай так чтобы операторы могли ве
    # районы отключить в заявке а то им выдает ошибкк типо нельзя выключить
    # все районы»). Запрет «пустая заявка — не заявка» (409 last_district)
    # стоял с 24 сен 2026 и был моим решением, не его.
    # Район снимает и оператор (operator_routes кладёт на запрос by_operator):
    # тогда это его правка заявки — с отметкой у заявки дня, как правка клетки,
    # — а у самого решения записано, что оно из операторской.
    op = str(request.get("by_operator") or "").strip()[:60]
    who = await _order_by(request, body, day, [district])
    # Имя — как его назвали: у оператора без имени (прежняя страница) и у
    # старшего без имени оно пустое, слово «оператор» скажет признак op.
    имя = ("" if op == "оператор" else op) if op else str(body.get("as") or "").strip()[:60]
    await db.zayavka_off_set(day, district, off, by=имя, op=bool(op))
    log.info(f"[stock] заявка {day}: район {district} " + ("выключен" if off else "возвращён")
             + (" оператором" if op else ""))
    import supply_log
    await supply_log.add("order_off" if off else "order_on", day=day, district=district, who=who)
    data = await order_rows(day)
    return web.json_response({"ok": True, "off": data["off"], "districts": data["districts"],
                              "total_qty": data["total_qty"], "total_aed": data["total_aed"],
                              "total_cost": data["total_cost"],
                              "rows_count": len(data["rows"])},
                             headers=CORS_HEADERS)


@require_owner
async def handle_order_reset(request):
    """Снять правки: по одной позиции или по всей заявке."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    day = (body.get("day") or "").strip() or _biz_day()
    pid = (body.get("id") or "").strip()
    # Оператор снимает правки только в своих районах (operator_routes кладёт
    # их на запрос op_districts): чужую часть заявки он не трогает. Старший —
    # во всех, как и было.
    свои = request.get("op_districts")
    сняты = await db.zayavka_edit_clear(day, pid or None,
                                        districts=None if свои is None else sorted(свои))
    import supply_log
    await supply_log.add("order_reset", day=day,
                         who=await _order_by(request, body, day, сняты),
                         note=((_catalog().get(pid, {}).get("name") or pid) if pid else "вся заявка")
                              + ("" if свои is None or set(свои) >= set(OFFICE_IDS) else " · " + ", ".join(
                                  OFFICE_CODES.get(o, o) for o in OFFICE_IDS if o in свои)))
    data = await order_rows(day)
    return web.json_response({"ok": True, "total_qty": data["total_qty"],
                              "total_aed": data["total_aed"],
                              "total_cost": data["total_cost"],
                              "edited_count": data["edited_count"],
                              "rows": data["rows"], "districts": data["districts"]},
                             headers=CORS_HEADERS)


def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


# ── Журнал смен ─────────────────────────────────────────────────────────────
# Открытие и закрытие лежат в разных коллекциях, потому что это разные события,
# но читают их вместе: вопрос всегда один — что было со сменой. Кто открыл, во
# сколько, кто вышел, кто закрыл и с каким итогом.
def shift_log_rows(rows: list, days: dict = None) -> list:
    """days — {(день, водитель): запись driver_days}: когда водитель САМ открыл
    и закрыл смену в своём приложении. Отметка оператора («working») говорит
    только, что его ждали; вышел ли он — отвечает его собственное открытие."""
    from config_offices import OFFICE_CODES as _C, OFFICE_NAMES as _N
    days = days or {}
    out = []
    for r in rows:
        d = r.get("district") or ""
        crew = r.get("drivers") or {}
        day = r.get("day", "")
        def _crew(n, v):
            dd = days.get((day, n)) or {}
            return {"name": n, "working": bool(v),
                    "opened_at": _iso_of(dd.get("shift_open_at")) if dd.get("shift_open_at") else "",
                    "closed_at": _iso_of(dd.get("shift_close_at")) if dd.get("shift_close_at") else ""}
        out.append({
            "kind": r.get("kind"), "day": day, "district": d,
            "code": _C.get(d, ""), "name": _N.get(d, d),
            "at": _iso_of(r.get("at")), "by": r.get("by_name") or "",
            "operator": r.get("operator") or "",
            "crew": [_crew(n, v) for n, v in sorted(crew.items())],
            "orders": int(r.get("orders") or 0), "revenue": int(r.get("revenue") or 0),
            "open": int(r.get("open") or 0),
        })
    return out


@require_owner
async def handle_shift_log(request):
    """История смен: кто открыл, кого отметил, кто закрыл и с каким итогом."""
    try:
        days = max(1, min(90, int(request.query.get("days", "14") or 14)))
    except ValueError:
        days = 14
    today = _biz_day()
    d0 = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    # ?day=ГГГГ-ММ-ДД — один день: экран смен листают полосой дня, а не
    # прокручивают две недели подряд.
    one = (request.query.get("day") or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", one):
        d0 = today = one
        days = 1
    # Открытия смен самими водителями — вторым запросом за тот же отрезок:
    # по ним видно, кто реально вышел, а не кого отметили.
    try:
        dd = {(x.get("day"), x.get("driver")): x
              for x in await db.get_driver_days_range(d0, today)}
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[shifts] дни водителей не прочитаны: {e}")
        dd = {}
    rows = shift_log_rows(await db.shift_journal(d0, today), dd)
    # Группируем по суткам: смену смотрят днями, а не событиями подряд.
    by_day = {}
    for r in rows:
        by_day.setdefault(r["day"], []).append(r)
    days_out = [{"day": k, "rows": rs,
                 "orders": sum(x["orders"] for x in rs if x["kind"] == "close"),
                 "revenue": sum(x["revenue"] for x in rs if x["kind"] == "close"),
                 "opened": sum(1 for x in rs if x["kind"] == "open"),
                 "closed": sum(1 for x in rs if x["kind"] == "close")}
                for k, rs in sorted(by_day.items(), reverse=True)]
    # Все районы по порядку: на экране смен у каждого своя карточка с первой
    # минуты суток — «закрыт», пока не открыли (владелец, 30 ноя 2026:
    # «районы появляются по мере открытия — так не должно быть»).
    districts = [{"district": o, "code": OFFICE_CODES.get(o, ""), "name": OFFICE_NAMES.get(o, o)}
                 for o in OFFICE_IDS]
    return web.json_response({"days": days, "from": d0, "to": today,
                              "list": days_out, "districts": districts}, headers=CORS_HEADERS)


# ── Списания ────────────────────────────────────────────────────────────────
# Закупочные цены держим тем же слоем, что и оценка склада: поставка → прайс →
# рука владельца. Второй источник цены рядом с первым разошёлся бы молча.
_LOSS_CACHE: dict = {}


def _loss_of(pid: str, qty: int) -> int:
    """Во что обошлась потеря: закупка учётной единицы × количество, AED.

    И цена, и количество — в учётных единицах: у пива это коробка, и списывают
    её половинами, а не банками. Поэтому не делим.

    Цены нет — возвращаем ноль, и это честнее выдуманной: сумму тогда впишет
    человек, а не программа наугад."""
    try:
        цена = float(_LOSS_CACHE.get(pid) or 0)
        if not цена:
            return 0
        return int(round(цена * max(0.0, float(qty or 0))))     # цена и qty — за единицу
    except Exception:                                        # noqa: BLE001
        return 0


def _sale_of(pid: str, qty: int) -> int:
    """За сколько это продаём: прайс учётной единицы × количество, AED. И
    прайс, и количество — в учётных единицах (у пива коробка), как в закупке."""
    try:
        p = _catalog().get(pid) or {}
        return int(round(_price(p) * max(0.0, float(qty or 0))))   # прайс за единицу × единицы
    except Exception:                                        # noqa: BLE001
        return 0


# Правило владельца (14 сен 2026): за бой, брак и просрочку удерживают
# закупочную цену — убыток, а не наценку: бутылку разбили, а не украли. За
# утерю и недостачу — полную цену по прайсу: бутылки нет, и продать её уже
# нельзя, а куда она делась, никто не сказал.
_COMP_FULL = ("потеря", "недостача", "отмена")


def _comp_basis(kind: str) -> str:
    return "прайс" if (kind or "").strip() in _COMP_FULL else "закупка"


def _comp_of(pid: str, qty: int, kind: str) -> int:
    """Сколько удержать с виновного по правилу, AED. Цены нет — ноль: сумму
    впишет человек, а не программа наугад."""
    if _comp_basis(kind) == "прайс":
        return _sale_of(pid, qty)
    return _loss_of(pid, qty)


async def _loss_load():
    """Подтянуть цены закупки. Зовётся перед выдачей списаний: строка сама
    ходить в базу не может, а считать без цен — значит показать нули."""
    global _LOSS_CACHE
    try:
        import stock_value
        _LOSS_CACHE = await stock_value.cost_map()
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[writeoff] цены закупки не прочитаны: {e}")


def _wo_row(r: dict, cat: dict) -> dict:
    """Одна строка списания для владельца — и в очереди, и в истории."""
    qty = _num(r.get("qty") or 0)          # у пива бывает полкоробки
    pid = r.get("item") or ""
    # Считаем и деньги: «пять бутылок» и «пять бутылок Хеннесси» — разные
    # новости, а понять это по названию можно, только зная прайс наизусть.
    # Цена продажная: закупочной система не знает, и честнее назвать это
    # «по прайсу», чем выдать выдуманную себестоимость за факт. Прайс и
    # количество — в одних учётных единицах (у пива коробка, списывают её
    # половинами): умножаем, не деля на бутылки. С делением на 24 полкоробки
    # Corona стоили в списке 6 AED вместо 150 (владелец, 9 ноя 2026: «чини»).
    p = cat.get(pid) or {}
    return {
        "id": r.get("_id"), "at": _iso_of(r.get("at")), "day": r.get("day", ""),
        "item": pid, "name": r.get("name", "") or p.get("name", ""),
        "qty": qty, "aed": round(_price(p) * qty, 2),
        # Во что обошлась потеря НАМ — по закупке, а не по прайсу. С водителя
        # удерживают убыток, а не упущенную выручку: он разбил бутылку, а не
        # украл наценку.
        "loss": _loss_of(pid, qty),
        # Сколько удерживать по правилу: бой/брак/просрочка — закупка, утеря и
        # недостача — прайс. Это сумма по умолчанию в окне удержания.
        "due": _comp_of(pid, qty, r.get("kind", "")),
        "due_by": _comp_basis(r.get("kind", "")),
        "kind": r.get("kind", ""), "note": r.get("note", ""),
        "by": r.get("by", ""), "district": r.get("district", ""),
        "district_code": r.get("district_code", ""), "thumb": r.get("thumb", ""),
        # Записано в STAR своей рукой (руками, по коду, ревизией): подпись «by»
        # тогда — учётка STAR, а не тот, кто разбил. Окно удержания такого
        # автора плательщиком не ставит и не предлагает (_comp_star_author).
        "own": bool(r.get("own")),
        # Списания старше согласования поля не имеют вовсе — они были учтены
        # сразу, и показывать их вечно ждущими решения нельзя.
        "state": r.get("state") or "ok",
        "decided_at": _iso_of(r.get("decided_at")) if r.get("decided_at") else "",
        "decided_by_name": r.get("decided_by_name", ""),
        "decided_note": r.get("decided_note", ""),
        # Удержание: с кого и сколько. Пусто — списали за счёт компании.
        "comp": ({"who": (r.get("comp") or {}).get("who", ""),
                  "amount": int((r.get("comp") or {}).get("amount") or 0),
                  "note": (r.get("comp") or {}).get("note", ""),
                  "by_name": (r.get("comp") or {}).get("by_name", "")}
                 if (r.get("comp") or {}).get("amount") else None),
    }


# ── списание руками владельца ────────────────────────────────────────────────
# Водитель записывает бой у себя, но не всё бьётся при водителе: коробку роняют
# на приёмке, бутылку находят разбитой на полке утром, просрочку замечают при
# пересчёте. Раньше такое было некуда записать, и оно уходило в недостачу —
# то есть выглядело воровством.
#
# Фотография обязательна ровно там, где она что-то доказывает: разбитую бутылку
# видно, брак видно, просрочку видно. Утеря — это как раз отсутствие предмета,
# и требовать снимок «того, чего нет» значит требовать пустой кадр.
#
# Своё списание владелец не согласовывает сам с собой: он и есть тот, чьё
# решение требуется, поэтому запись сразу учтённая.
# Пределы общие с чеками: см. photos. Прежние три мегабайта были недостижимы —
# тело запроса резалось раньше, и проверка ниже никогда не срабатывала.
WO_MAX_PHOTO = photos.MAX_PHOTO
WO_MAX_THUMB = photos.MAX_THUMB


@require_owner
async def handle_writeoff_add(request):
    """POST /api/owner/stock/writeoff — списать самому.

    body: {item, qty, kind, district, note?, day?, photo?, thumb?, as?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    cat = _catalog()
    pid = str(body.get("item") or "").strip()
    if pid not in cat:
        return web.json_response({"error": "no_item"}, status=400, headers=CORS_HEADERS)
    try:
        qty = _num(_round_step(float(str(body.get("qty") or 0).replace(",", "."))))
    except (TypeError, ValueError):
        qty = 0
    if not (0.5 <= qty <= 240):
        return web.json_response({"error": "bad_qty"}, status=400, headers=CORS_HEADERS)
    kind = str(body.get("kind") or "").strip()
    if kind not in db.WRITEOFF_KINDS:
        return web.json_response({"error": "bad_kind"}, status=400, headers=CORS_HEADERS)
    district = str(body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)

    raw = str(body.get("photo") or "")
    if "," in raw[:64]:
        raw = raw.split(",", 1)[1]
    if len(raw) > WO_MAX_PHOTO:
        return web.json_response({"error": "photo_big"}, status=400, headers=CORS_HEADERS)
    photo = b""
    if raw:
        try:
            import base64
            photo = base64.b64decode(raw, validate=True)
        except Exception:
            photo = b""
        # Проверяем начало файла, а не длину строки: битая картинка ничего не
        # доказывает, а в истории выглядит так же, как настоящая.
        if len(photo) < 2000 or photo[:2] not in (b"\xff\xd8", b"\x89P"):
            return web.json_response({"error": "bad_photo"}, status=400, headers=CORS_HEADERS)
    if not photo and kind != "потеря":
        return web.json_response({"error": "no_photo"}, status=400, headers=CORS_HEADERS)

    thumb = str(body.get("thumb") or "")
    if not thumb.startswith("data:image/") or len(thumb) > WO_MAX_THUMB:
        thumb = ""

    who = str(body.get("as") or "").strip()[:60] or "владелец"
    day = str(body.get("day") or "").strip() or _biz_day()
    now = datetime.now(timezone.utc)
    # Ключ от двойной отправки: сеть моргнула, кнопку нажали ещё раз — запись
    # одна. Ключ придумывает окно списания при открытии и шлёт с каждой
    # попыткой; вторая попытка получает ту же запись, а не вторую.
    cid = str(body.get("cid") or "").strip()[:48]
    if cid:
        dup = await db.writeoff_by_cid(cid)
        if dup:
            return web.json_response({"ok": True, "id": dup.get("_id"), "dup": True,
                                      "comp": _comp_view(dup)}, headers=CORS_HEADERS)
    wid = await db.writeoff_add({
        "at": now, "day": day, "item": pid, "thumb": thumb, "cid": cid,
        "name": cat[pid].get("name", ""), "qty": qty, "kind": kind,
        "note": str(body.get("note") or "").strip()[:200],
        "district": district, "district_code": OFFICE_CODES.get(district, ""),
        "by": who, "by_id": int(request["owner_id"] or 0),
        "own": True,                       # записал владелец, а не водитель
        "state": "ok",                     # своё решение принимать не у кого
        "decided_at": now, "decided_by": int(request["owner_id"] or 0),
        "decided_by_name": who,
    }, photo)
    # Отметка «ничего не списывали» с этим днём больше не совместима.
    try: await db.writeoff_none_clear(day)
    except Exception: pass
    base_drop()                            # заявка должна узнать сразу
    log.info(f"[writeoff] владелец списал: {kind} · {cat[pid].get('name','')} × {qty} "
             f"· {district} · {day}")
    await backdate.notify(day, who, "списание", 
                          f"{kind} · {cat[pid].get('name','')} × {qty} · "
                          f"{OFFICE_CODES.get(district, district)}")
    # Виновный, если владелец его назвал. Списание, записанное им самим, уже
    # согласовано — значит и удержание ставится сразу, одним действием, а не
    # вторым заходом в историю.
    comp = await _blame_set(wid, body, request, who, note=str(body.get("note") or ""))
    return web.json_response({"ok": True, "id": wid, "comp": comp},
                             headers=CORS_HEADERS)


async def _blame_set(wid: str, body: dict, request, by_name: str, note: str = ""):
    """Поставить удержание на только что записанное списание.

    Виновного называет человек: программа знает, чья бутылка и кто списывал, но
    не знает, кто её уронил. Сумму она посчитать может — по закупке за бутылку —
    и считает, если её не прислали. Присланная своя сильнее: бывает разбитая
    коробка, где половину списывают на компанию.

    Ноль или пустой виновный — удержания нет вовсе. Это не ошибка: списать за
    счёт компании такое же решение, как удержать."""
    кто = str(body.get("who") or "").strip()[:60]
    if not кто:
        return None
    doc = await db.writeoff_get(wid)
    if not doc:
        return None
    сумма = body.get("comp")
    await _loss_load()
    сколько = (int(сумма) if str(сумма or "").strip().lstrip("-").isdigit()
               else _comp_of(doc.get("item") or "", _num(doc.get("qty") or 0), doc.get("kind", "")))
    split = _split_parse(body)
    if split:
        кто = ", ".join(x["who"] for x in split)
        сколько = sum(x["amount"] for x in split)
    if сколько <= 0:
        return None
    обновл = await db.writeoff_compensate(wid, кто, сколько, note[:200],
                                        request.get("owner_id") or 0, by_name, split)
    if not обновл:
        return None
    log.info(f"[writeoff] {wid}: удержано {сколько} с {кто} ({by_name})")
    try:
        await _writeoff_comp_tell(обновл)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[writeoff] про удержание не сообщили: {e}")
    return _comp_view(обновл)


@require_owner
async def handle_writeoff_scan(request):
    """Списать бутылку по коду с крышки. body: {code, kind, photo, note?, day?, as?}

    Позицию, район и количество спрашивать не у кого: код знает, что это за
    бутылка и где она числится, а одна крышка — это одна бутылка; у пива
    наклейка стоит на коробке и несёт полкоробки (code_units). Человеку
    остаётся сказать, что с ней случилось, и показать это.

    Утеря сюда не ходит: чтобы отсканировать бутылку, надо держать её в руках,
    а потерянную не держат. Для неё есть запись руками."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = str(body.get("code") or "").strip()
    kind = str(body.get("kind") or "").strip()
    if not code:
        return web.json_response({"error": "no_code"}, status=400, headers=CORS_HEADERS)
    if kind not in db.WRITEOFF_KINDS or kind == "потеря":
        return web.json_response({"error": "bad_kind"}, status=400, headers=CORS_HEADERS)

    doc = await db.qr_get(code)
    if not doc:
        return _wo_say("unknown", code=code)
    st = (doc.get("status") or "active").strip()
    if st == "written":
        return _wo_say("already", code=code, name=doc.get("product_name") or "")
    # Всё, что не в остатке, списать нельзя: убранной из реестра бутылки для
    # склада не существует, и вычитать её значит потерять одну настоящую.
    if st != "active":
        return _wo_say(st if st in WO_SAY else "gone",
                       code=code, name=doc.get("product_name") or "")
    pid = str(doc.get("product_id") or "")
    p = _catalog().get(pid)
    if not p:
        return _wo_say("no_item", code=code, name=doc.get("product_name") or "")
    district = (doc.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return _wo_say("nohome", code=code, name=p.get("name", ""))

    raw = str(body.get("photo") or "")
    if "," in raw[:64]:
        raw = raw.split(",", 1)[1]
    if len(raw) > WO_MAX_PHOTO:
        return web.json_response({"error": "photo_big"}, status=400, headers=CORS_HEADERS)
    try:
        import base64
        photo = base64.b64decode(raw, validate=True) if raw else b""
    except Exception:
        photo = b""
    if len(photo) < 2000 or photo[:2] not in (b"\xff\xd8", b"\x89P"):
        return web.json_response({"error": "no_photo"}, status=400, headers=CORS_HEADERS)
    thumb = str(body.get("thumb") or "")
    if not thumb.startswith("data:image/") or len(thumb) > WO_MAX_THUMB:
        thumb = ""

    who = str(body.get("as") or "").strip()[:60] or "владелец"
    day = str(body.get("day") or "").strip() or _biz_day()
    now = datetime.now(timezone.utc)
    wid = await db.writeoff_add({
        "at": now, "day": day, "item": pid, "thumb": thumb,
        # Сколько несёт код, а не единица: у пива единица журнала — коробка,
        # и запись «1» снимала с остатка коробку при наклейке на половину.
        "name": p.get("name", ""), "qty": code_units(doc, p), "kind": kind,
        "note": str(body.get("note") or "").strip()[:200],
        "district": district, "district_code": OFFICE_CODES.get(district, ""),
        "by": who, "by_id": int(request["owner_id"] or 0),
        "own": True, "code": code, "label": doc.get("label") or "",
        "state": "ok", "decided_at": now,
        "decided_by": int(request["owner_id"] or 0), "decided_by_name": who,
    }, photo)
    if not await db.qr_write_off(code, wid):
        # Между чтением и записью бутылку успели списать или продать — запись
        # оставлять нельзя, иначе она вычтет со склада вторую такую же.
        await db.writeoff_del(wid)
        return _wo_say("already", code=code, name=p.get("name", ""))
    try: await db.writeoff_none_clear(day)
    except Exception: pass
    base_drop()
    log.info(f"[writeoff] сканом: {kind} · {p.get('name','')} · {district} · {day}")
    await backdate.notify(day, who, "списание сканом",
                          f"{kind} · {p.get('name','')} · {OFFICE_CODES.get(district, district)}")
    return _wo_say("ok", code=code, id=wid, name=p.get("name", ""),
                   label=doc.get("label") or "",
                   district=district, district_code=OFFICE_CODES.get(district, ""))


WO_SAY = {
    "unknown": "нет в реестре",
    "already": "уже списана",
    "sold":    "ушла с заказом",
    "no_item": "нет в каталоге",
    "nohome":  "офис не указан",
    "deleted": "убрана из реестра",
    "gone":    "её нет в остатке",
}


def _wo_say(verdict: str, **extra):
    return web.json_response({"ok": verdict == "ok", "verdict": verdict,
                              "say": WO_SAY.get(verdict, ""), **extra},
                             headers=CORS_HEADERS)


@require_owner
async def handle_writeoff_none(request):
    """POST /api/owner/stock/writeoff/none — «за этот день списаний не было».

    body: {day?, on: bool, as?}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    day = str(body.get("day") or "").strip() or _biz_day()
    who = str(body.get("as") or "").strip()[:60] or "владелец"
    if body.get("on"):
        # Сказать «ничего не было» поверх записанного нельзя: это не отметка, а
        # спор с фактом. Сначала разберитесь со строками, потом отмечайте.
        rows = await db.writeoff_list(day=day, limit=1)
        if rows:
            return web.json_response({"error": "has_rows"}, status=409, headers=CORS_HEADERS)
        await db.writeoff_none_set(day, request["owner_id"], who)
        log.info(f"[writeoff] {day}: отмечено «списаний не было» · {who}")
        await backdate.notify(day, who, "отметка «списаний не было»")
    else:
        await db.writeoff_none_clear(day)
        log.info(f"[writeoff] {day}: отметка «списаний не было» снята · {who}")
    return web.json_response({"ok": True, "none": await db.writeoff_none_get(day)},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_writeoffs(request):
    """История боя и брака. Фотографии — отдельными запросами: тридцать
    снимков в одном ответе это тридцать мегабайт, и открывался бы раздел
    полминуты ради списка из восьми строк.

    Ждущие решения идут отдельным списком и без окна в тридцать дней: пока
    списание не согласовано, товар числится на полке, и забытая заявка
    недельной давности — это расхождение, которое некому объяснить."""
    try:
        days = max(1, min(180, int(request.query.get("days", "30") or 30)))
    except ValueError:
        days = 30
    since = datetime.now(timezone.utc) - timedelta(days=days)
    day = (request.query.get("day") or "").strip() or _biz_day()
    rows = await db.writeoff_list(since=since, limit=400)
    cat = _catalog()
    await _loss_load()
    pend = [_wo_row(r, cat) for r in await db.writeoff_pending(limit=200)]
    out, by_kind, by_driver, by_person = [], {}, {}, {}
    for r in rows:
        if (r.get("state") or "ok") == "pending":
            continue        # висит в очереди сверху, второй раз не показываем
        v = _wo_row(r, cat)
        out.append(v)
        # Отклонённое в деньги не идёт: это не убыток, а недостача, и складывать
        # их в одну сумму значит потерять разницу между «разбили» и «пропало».
        if v["state"] == "no":
            continue
        qty, aed = v["qty"], v["aed"]
        k = by_kind.setdefault(v["kind"] or "—", {"kind": v["kind"] or "—",
                                                  "qty": 0, "aed": 0.0})
        k["qty"] += qty; k["aed"] = round(k["aed"] + aed, 2)
        d = by_driver.setdefault(v["by"] or "—", {"driver": v["by"] or "—",
                                                  "qty": 0, "aed": 0.0, "n": 0})
        d["qty"] += qty; d["aed"] = round(d["aed"] + aed, 2); d["n"] += 1
        # Удержания считаем по тому, С КОГО удержали, а не по тому, кто списал:
        # разбить может один, а отвечать за это — другой.
        c = v.get("comp")
        if c:
            h = by_person.setdefault(c["who"], {"who": c["who"], "amount": 0, "n": 0})
            h["amount"] += int(c["amount"] or 0); h["n"] += 1
    ok_rows = [x for x in out if x["state"] != "no"]
    return web.json_response({
        "days": days, "rows": out, "pending": pend,
        "pending_qty": sum(x["qty"] for x in pend),
        "pending_aed": round(sum(x["aed"] for x in pend), 2),
        "total_qty": sum(x["qty"] for x in ok_rows),
        "total_aed": round(sum(x["aed"] for x in ok_rows), 2),
        "by_kind": sorted(by_kind.values(), key=lambda x: -x["qty"]),
        "by_driver": sorted(by_driver.values(), key=lambda x: -x["qty"]),
        "by_person": sorted(by_person.values(), key=lambda x: -x["amount"]),
        "comp_total": sum(v["amount"] for v in by_person.values()),
        # Отметка «за этот день ничего не списывали» — про конкретный день, а не
        # про тридцать: пустой список за месяц ничего не утверждает.
        "day": day,
        "none": await db.writeoff_none_get(day),
    }, headers=CORS_HEADERS,
       dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_writeoff_decide(request):
    """Согласовать списание или отклонить. body: {ok: bool, note?, as?}

    До решения бутылки со склада не вычтены: списание — это заявление
    водителя, а фотография доказывает, что бутылка разбита, но не то, что она
    была наша и стояла на полке. Согласование и есть та черта, после которой
    заявление становится убытком компании.

    Отклонение ничего не удаляет. Запись остаётся, но в остаток не идёт —
    значит эти бутылки вылезут недостачей в ближайшем пересчёте, у того, у
    кого они пропали. Это и есть весь смысл: отказ не спор о фотографии, а
    возврат вопроса на полку."""
    wid = (request.match_info.get("wid") or "").strip()
    try:
        body = await request.json()
    except Exception:
        body = {}
    ok = bool(body.get("ok"))
    note = str(body.get("note") or "").strip()[:200]
    who = str(body.get("as") or "").strip()[:60]
    # Вина. Три разных ответа, и путать их нельзя:
    #   blame отсутствует — вопрос не задавали, удержания нет;
    #   blame=false       — не виноват, платит компания;
    #   blame=true        — виноват, удерживаем.
    # Сумму при вине можно прислать свою; не прислали — считаем по закупке.
    # Считает сервер, а не страница: цена лежит здесь, и второй счёт на
    # телефоне разошёлся бы с этим молча.
    blame = body.get("blame")
    сумма = body.get("comp")
    # Утерю не отклоняют (владелец, 22 окт 2026: «у потери два варианта —
    # согласовать со списанием или без списания, там нечего отклонять»):
    # бутылки нет, и вопрос только кто платит — компания или виновный. Отказ
    # оставил бы её «на полке» до пересчёта, где она всё равно вылезет утерей.
    if not ok:
        cur = await db.writeoff_get(wid)
        if cur and str(cur.get("kind") or "") == "потеря" and cur.get("state") == "pending":
            return web.json_response({"error": "no_reject", "kind": "потеря"}, status=400,
                                     headers=CORS_HEADERS)
    doc = await db.writeoff_decide(wid, ok, request.get("owner_id") or 0, who, note)
    if not doc:
        cur = await db.writeoff_get(wid)
        if not cur:
            return web.json_response({"error": "not_found"}, status=404,
                                     headers=CORS_HEADERS)
        # Решение уже принято — вторым нажатием его не переписывают. Это не
        # ошибка вызывающего: два владельца видят одну очередь.
        return web.json_response({"error": "already_decided",
                                  "state": cur.get("state") or "ok",
                                  "by": cur.get("decided_by_name", "")},
                                 status=409, headers=CORS_HEADERS)
    if ok:
        base_drop()          # остаток изменился — заявку считать заново
        # Запись несёт момент, когда бутылку разбили, а не момент согласования.
        # Район за это время пересчитали — склад её уже не вычтет, а камера
        # ревизии могла успеть её посчитать: снимок доводится (snapshot_late).
        # Ждало решения во время ревизии — снимок держал бутылку и отдаёт её
        # по номеру записи (wo_wait).
        try:
            await writeoff_snapshot(doc)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[writeoff] {wid}: снимок ревизии не доведён: {e}")
    log.info(f"[writeoff] {wid}: {'согласовано' if ok else 'отклонено'} "
             f"({who or request.get('owner_id')})")

    # Удержание ставим только на согласованном: отклонённое списание не убыток
    # компании, а недостача, и она вылезет пересчётом у того, у кого пропала.
    if ok and blame is not None and bool(blame):
        await _loss_load()
        виновный = (str(body.get("who") or "").strip()[:60]
                    or str(doc.get("by") or "").strip()[:60])
        сколько = (int(сумма) if str(сумма or "").strip().lstrip("-").isdigit()
                   else _comp_of(doc.get("item") or "", _num(doc.get("qty") or 0), doc.get("kind", "")))
        split = _split_parse(body)
        if split:
            виновный = ", ".join(x["who"] for x in split)
            сколько = sum(x["amount"] for x in split)
        if виновный and сколько > 0:
            обновл = await db.writeoff_compensate(
                wid, виновный, сколько, note, request.get("owner_id") or 0, who, split)
            if обновл:
                doc = обновл
                log.info(f"[writeoff] {wid}: удержано {сколько} с {виновный}")
                try:
                    await _writeoff_comp_tell(doc)
                except Exception as e:                       # noqa: BLE001
                    log.warning(f"[writeoff] про удержание не сообщили: {e}")

    await _writeoff_after(doc, ok, who)
    return web.json_response({"ok": True, "id": wid, "state": doc.get("state"),
                              "comp": _comp_view(doc)},
                             headers=CORS_HEADERS)


@require_owner
async def handle_writeoff_compensate(request):
    """Удержать сумму списания с виновного — или снять удержание.

    body: {who: str, amount: int, note?: str, as?: str}. Пустой who или нулевая
    сумма снимают удержание целиком. {drop: имя, as?} — снять его с одного
    человека: в «Истории штрафов» и в истории человека удержание по списанию
    стоит строкой на каждого виноватого, и снимают его там с того, чья строка;
    доли остальных остаются (db.writeoff_comp_drop). В ответе dropped — снятая
    доля; её уже не было (нажали второй раз) — null, и это не ошибка.
    seen — доля на экране нажавшего: стала другой — 409 stale. calc — месяц
    (YYYY-MM) расчёта, из которого сняли («Зарплата» в «РП−»): его успели
    закрыть выплатой — 409 closed.

    Отдельным действием, а не частью согласования: решение «списываем» и
    решение «кто платит» принимают в разное время и иногда разные люди.
    Владелец жмёт «согласовать» в боте под фотографией, ещё не зная, чья это
    смена; виноватого выясняют позже. Свяжи их в один шаг — и согласование
    встанет до выяснения, а бутылки всё это время будут числиться на полке.

    Со склада удержание не меняет ничего: бутылка разбита в любом случае. Оно
    меняет только то, кто за неё заплатит."""
    wid = (request.match_info.get("wid") or "").strip()
    try:
        body = await request.json()
    except Exception:
        body = {}
    who = str(body.get("who") or "").strip()[:60]
    note = str(body.get("note") or "").strip()[:200]
    by_name = str(body.get("as") or "").strip()[:60]
    drop = str(body.get("drop") or "").strip()[:60]
    if drop:
        try:
            seen = int(body["seen"]) if body.get("seen") is not None else None
        except (TypeError, ValueError):
            return web.json_response({"error": "bad_request"}, status=400, headers=CORS_HEADERS)
        if body.get("calc"):
            import finance_routes as fin
            if not await fin.pay_open(str(body["calc"])[:7], drop, f"wo:{wid}:"):
                return web.json_response({"error": "closed"}, status=409, headers=CORS_HEADERS)
        doc, part = await db.writeoff_comp_drop(wid, drop, seen)
        if not doc:
            return await _comp_refused(wid, "busy")
        if part is False:
            return web.json_response({"error": "stale"}, status=409, headers=CORS_HEADERS)
        if part:
            log.info(f"[writeoff] {wid}: удержание {part['amount']} снято с {drop} "
                     f"({by_name or request.get('owner_id')})")
            await _writeoff_comp_gone(doc, [part])
        return web.json_response({"ok": True, "id": wid, "comp": _comp_view(doc), "dropped": part},
                                 headers=CORS_HEADERS)
    try:
        amount = max(0, int(round(float(body.get("amount") or 0))))
    except (TypeError, ValueError):
        amount = 0
    # Несколько виноватых: имена и сумма — из раскладки, а не из полей.
    split = _split_parse(body)
    if split:
        who = ", ".join(x["who"] for x in split)
        amount = sum(x["amount"] for x in split)
    # Удержание снимают: с кого оно было — читаем до записи, после неё имени в
    # списании уже нет, а сказать «снято» надо этому человеку.
    было = []
    if who and amount:
        if await _comp_star_author(await db.writeoff_get(wid),
                                   [x["who"] for x in split] if split else [who]):
            return web.json_response({"error": "own_author"}, status=400,
                                     headers=CORS_HEADERS)
    else:
        было = db.writeoff_comp_parts(await db.writeoff_get(wid))
    doc = await db.writeoff_compensate(wid, who, amount, note,
                                       request.get("owner_id") or 0, by_name, split)
    if not doc:
        # Удерживать по несогласованному нечего — и это не ошибка вызывающего,
        # а состояние, которое он мог не видеть: решение мог принять второй
        # владелец секунду назад.
        return await _comp_refused(wid, "not_approved")
    log.info(f"[writeoff] {wid}: удержание "
             f"{amount} с {who or '—'} ({by_name or request.get('owner_id')})")
    if who and amount:
        try:
            await _writeoff_comp_tell(doc)
        except Exception as e:
            log.warning(f"[writeoff] про удержание не сообщили: {e}")
    else:
        await _writeoff_comp_gone(doc, было)
    return web.json_response({"ok": True, "id": wid, "comp": _comp_view(doc)},
                             headers=CORS_HEADERS)


async def _comp_refused(wid: str, иначе: str):
    """Удержание не записано и не снято: списания нет (404), оно не согласовано
    (409 not_approved с его состоянием) — или, при согласованном, причина иначе:
    запись удержания без согласования не бывает, а снятие с одного человека
    могло трижды подряд столкнуться с правкой второго владельца (busy)."""
    cur = await db.writeoff_get(wid)
    if not cur:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    state = cur.get("state") or "ok"
    return web.json_response({"error": "not_approved" if state != "ok" else иначе, "state": state},
                             status=409, headers=CORS_HEADERS)


async def _writeoff_comp_gone(doc: dict, parts: list):
    """Сказать «Удержание снято» тем, с кого его сняли.

    Раньше сообщение уходило автору списания: имени виноватого в документе
    после снятия уже нет. У заявки водителя это один и тот же человек, у
    списания, внесённого в STAR, — нет: автором там стоит учётка STAR, и
    человек, с которого удержание сняли, об этом не узнавал, хотя «С вас
    удержано» ему приходило. Удержания не было — и говорить некому."""
    for part in parts or []:
        if not part.get("who"):
            continue
        try:
            await _writeoff_comp_tell({**doc, "comp": {}, "by": part["who"]})
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[writeoff] о снятом удержании не сообщили: {e}")


async def _team_names() -> set:
    """Имена людей команды — те, под которыми у человека живут деньги: водители
    реестра (и уехавшие), операторы, старшие, люди «Зарплат». Точные, без
    сведения регистра: удержание ищет строку ведомости по имени буква в букву."""
    import config_staff as _staff
    names: set = set()
    for читать in (_staff.all_driver_names, _staff.operator_names,
                   lambda: [x.get("operator") for x in (_staff.DISTRICT_STAFF or [])],
                   lambda: [x.get("name") for x in (_staff.SENIOR_OPERATORS or [])],
                   lambda: list(_staff.SENIOR_STAR_IDS or {})):
        try:
            names |= {str(n or "").strip() for n in читать()}
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[writeoff] список команды не прочитан: {e}")
    try:
        for d in await db.fin_people_get():
            key = str(d.get("_id") or "").strip()
            names |= {key, key.split(" · ")[0].strip()}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[writeoff] люди «Зарплат» не прочитаны: {e}")
    names.discard("")
    return names


async def _comp_star_author(doc: dict | None, names: list) -> str:
    """Имя из names, с которого по этому списанию удержать нельзя, — или пусто.

    Списание, записанное в STAR своей рукой (own), подписано учёткой STAR. Это
    подпись того, кто вносил, а не человек команды: зарплаты у неё нет. Окно
    удержания ставило автора списания плательщиком по умолчанию — у заявки
    водителя это верно (кто разбил, тот и записал), у своей записи автором
    выходила сама учётка, и стояла она выбранной в конце списка, под
    «Старшими». Нажали водителя — стало двое, сумма легла пополам, а в
    «Зарплатах» появилась строка с именем учётки и удержанием на ней (владелец,
    11 дек 2026: «амбар вообще к этому причастен быть не должен / удержание
    было только с водителя»).

    Страница автора своей записи больше не выбирает и не предлагает (woCompOpen,
    поле own строки списания). Здесь та же граница для страницы, открытой до
    выкладки: с подписи учётки STAR, записавшей это списание, удержания нет.
    Старший, внёсший списание со своей учётки под именем из расписания, —
    человек команды, с него удержать можно."""
    if not doc or not doc.get("own"):
        return ""
    by = str(doc.get("by") or "").strip()
    if not by or by not in {str(n or "").strip() for n in names}:
        return ""
    return "" if by in await _team_names() else by


def _split_parse(body: dict) -> list | None:
    """Раскладка удержания по нескольким людям из тела запроса:
    split: [{who, amount}, …]. Пустые имена и нули выбрасываем; меньше двух
    человек — раскладки нет, это обычное удержание."""
    raw = body.get("split")
    if not isinstance(raw, list):
        return None
    out, seen = [], set()
    for x in raw:
        if not isinstance(x, dict):
            continue
        who = str(x.get("who") or "").strip()[:60]
        try:
            amount = max(0, int(round(float(x.get("amount") or 0))))
        except (TypeError, ValueError):
            amount = 0
        if not who or not amount or who in seen:
            continue
        seen.add(who)
        out.append({"who": who, "amount": amount})
    return out if len(out) > 1 else None


def _comp_view(doc: dict):
    """Удержание для ответа страницей. Дату отдаём строкой: в самом документе
    она объектом, и json на ней падает — падал уже после записи, так что
    страница видела «не удалось» на удавшемся действии."""
    c = (doc or {}).get("comp") or {}
    if not c.get("amount"):
        return None
    return {"who": c.get("who", ""), "amount": int(c.get("amount") or 0),
            "note": c.get("note", ""), "by_name": c.get("by_name", ""),
            "split": c.get("split") or None,
            "at": _iso_of(c.get("at")) if c.get("at") else ""}


async def _writeoff_comp_tell(doc: dict):
    """Сказать водителю, что с него удержали — или что удержание сняли.

    Молча вычесть из зарплаты значит дать человеку узнать о решении в день
    выплаты и поспорить тогда, когда доказывать уже нечем. Сообщение приходит
    в тот же день и тем же путём, что и решение по списанию."""
    # Отправка — через pay_notify: тот же адресат по имени (и тест-водитель),
    # тот же скрытый режим и тот же реестр сообщений, что у штрафов.
    import pay_notify as _pn
    comp = doc.get("comp") or {}
    name = doc.get("name") or doc.get("item") or "товар"
    qty = _num(doc.get("qty") or 0)          # у пива бывает полкоробки
    kind = doc.get("kind") or "списание"
    # Виноватых несколько — каждому его доля, а не общая сумма на всех.
    parts = comp.get("split") or ([{"who": comp.get("who"), "amount": comp.get("amount")}]
                                  if comp.get("amount") else [])
    if not parts:
        # Снятое удержание адресуем тому, с кого его снимали, — имени в
        # документе больше нет, поэтому берём водителя, который списывал.
        await _pn.tell_safe(doc.get("by"), f"✅ Удержание снято\n{name} × {qty} · {kind}", parse_mode=None)
        return
    for part in parts:
        text = (f"📎 С вас удержано {int(part.get('amount') or 0)} AED\n"
                f"{name} × {qty} · {kind}"
                + (f"\n{comp.get('note')}" if comp.get("note") else ""))
        await _pn.tell_safe(part.get("who"), text, parse_mode=None)


async def _writeoff_after(doc: dict, ok: bool, by_name: str = ""):
    """Что происходит после решения, кроме самой записи.

    Первое — снять кнопки в чатах владельцев. Кнопка, которая больше ничего не
    делает, хуже отсутствующей: по ней жмут и получают отказ, не понимая, что
    вопрос давно закрыт.

    Второе — сказать водителю. Он ждёт ответа: от него зависит, зачтён ему бой
    или эти бутылки спросят с него в пересчёте."""
    import writeoff_msg as wm
    try:
        from owner_routes import tg_edit_caption, OWNER_BOT_TOKEN
        cat = _catalog()
        p = cat.get(doc.get("item") or "") or {}
        qty = _num(doc.get("qty") or 0)      # у пива бывает полкоробки
        base = wm.caption(doc.get("name", "") or p.get("name", ""),
                          qty, doc.get("kind", ""),
                          doc.get("by", ""), doc.get("district_code", ""),
                          doc.get("note", ""),
                          round(_price(p) * qty))      # прайс единицы × единицы
        kind = doc.get("kind", "")
        if kind == "отмена":
            base = wm.cancel_text(doc)
        cap = wm.decided_caption(base, ok, by_name, kind)
        for m in (doc.get("msgs") or []):
            if kind == "отмена":
                # Вопрос по отмене уходил текстом, без снимка — правится текст.
                from api_server import tg_edit
                await tg_edit(OWNER_BOT_TOKEN, m.get("chat_id"), m.get("message_id"), cap,
                              reply_markup={"inline_keyboard": []})
            else:
                await tg_edit_caption(OWNER_BOT_TOKEN, m.get("chat_id"),
                                      m.get("message_id"), cap)
    except Exception as e:
        log.warning(f"[writeoff] кнопки не сняты: {e}")
    try:
        import pay_notify as _pn
        await _pn.tell_safe(doc.get("by"),
                            wm.driver_text(doc.get("name", ""), _num(doc.get("qty") or 0),
                                           ok, doc.get("decided_note", ""), doc.get("kind", "")),
                            parse_mode=None)
    except Exception as e:
        log.warning(f"[writeoff] водителю не ушло: {e}")


@require_owner
async def handle_writeoff_photo(request):
    """Сам снимок. Ради него всё и затевалось: строка в списке доказывает
    только то, что кто-то её написал."""
    img = await db.writeoff_photo((request.match_info.get("wid") or "").strip())
    if not img:
        return web.json_response({"error": "no_photo"}, status=404, headers=CORS_HEADERS)
    return web.Response(body=img, content_type="image/jpeg",
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=86400"})


def _iso_of(v) -> str:
    return v.isoformat() if hasattr(v, "isoformat") else str(v or "")


def setup(app):
    r = app.router
    routes = (
        ("/api/owner/stock/sheet",     handle_sheet,     "GET"),
        ("/api/owner/stock/status",    handle_status,    "GET"),
        ("/api/owner/stock/result",    handle_result,    "GET"),
        ("/api/owner/stock/order",     handle_order,     "GET"),
        ("/api/owner/stock/order/edit",  handle_order_edit,  "POST"),
        ("/api/owner/stock/order/district", handle_order_district, "POST"),
        ("/api/owner/stock/order/reset", handle_order_reset, "POST"),
        ("/api/owner/stock/flow",      handle_flow,      "GET"),
        ("/api/owner/stock/transfers", handle_transfers, "GET"),
        ("/api/owner/stock/audits",    handle_audits,    "GET"),
        ("/api/owner/stock/audit/scan",       handle_audit_scan_state, "GET"),
        ("/api/owner/stock/audit/scan",       handle_audit_scan,       "POST"),
        ("/api/owner/stock/audit/scan/undo",  handle_audit_scan_undo,  "POST"),
        ("/api/owner/stock/audit/scan/reset", handle_audit_scan_reset, "POST"),
        ("/api/owner/stock/audit/scan/foreign-drop", handle_audit_scan_foreign_drop, "POST"),
        ("/api/owner/stock/audit/sheet",  handle_audit_sheet,  "GET"),
        ("/api/owner/stock/audit/start",  handle_audit_start,  "POST"),
        ("/api/owner/stock/audit/drop",   handle_audit_drop,   "POST"),
        ("/api/owner/stock/audit/alien/drop", handle_audit_alien_drop, "POST"),
        ("/api/owner/stock/audit/finish", handle_audit_finish, "POST"),
        ("/api/owner/stock/audit/short",  handle_audit_short,  "POST"),
        ("/api/owner/stock/audit/over",   handle_audit_over,   "POST"),
        ("/api/owner/stock/audit/report", handle_audit_report, "GET"),
        ("/api/owner/stock/audit/seen",   handle_audit_seen,   "POST"),
        ("/api/owner/stock/audit/reopen", handle_audit_reopen, "POST"),
        ("/api/owner/stock/audit/restart", handle_audit_restart, "POST"),
        ("/api/owner/stock/audit/short/undo", handle_audit_short_undo, "POST"),
        ("/api/owner/stock/audit/over/undo",  handle_audit_over_undo,  "POST"),
        ("/api/owner/stock/count",     handle_save,      "POST"),
        ("/api/owner/stock/transfer",  handle_transfer,  "POST"),
        ("/api/owner/stock/transfer/scan",      handle_transfer_scan,      "POST"),
        ("/api/owner/stock/transfer/scan/undo", handle_transfer_scan_undo, "POST"),
        ("/api/owner/stock/norm",      handle_set_norm,  "POST"),
        ("/api/owner/stock/norms",      handle_norms,     "GET"),
        ("/api/owner/stock/norm/reset", handle_norm_reset, "POST"),
        ("/api/owner/stock/changes",    handle_changes,   "GET"),
        ("/api/owner/stock/writeoffs",  handle_writeoffs, "GET"),
        ("/api/owner/stock/writeoff",       handle_writeoff_add,  "POST"),
        ("/api/owner/stock/writeoff/none",  handle_writeoff_none, "POST"),
        ("/api/owner/stock/writeoff/scan",  handle_writeoff_scan, "POST"),
        ("/api/owner/stock/shifts",     handle_shift_log, "GET"),
        ("/api/owner/stock/writeoff/{wid}/photo", handle_writeoff_photo, "GET"),
        ("/api/owner/stock/writeoff/{wid}/compensate", handle_writeoff_compensate, "POST"),
        ("/api/owner/stock/writeoff/{wid}/decide", handle_writeoff_decide, "POST"),
        ("/api/owner/stock/transfer/{tid}", handle_transfer_delete, "DELETE"),
    )
    seen = set()
    for path, handler, method in routes:
        if path not in seen:
            r.add_route("OPTIONS", path, _opt); seen.add(path)
        {"GET": r.add_get, "POST": r.add_post, "DELETE": r.add_delete}[method](path, handler)
    # «Было» записям истории прайса, засеянным до 12 дек 2026 без него: один раз,
    # после db.connect (он в on_startup раньше); не вышло — допишет ручка истории.
    app.on_startup.append(_changes_seed_old)
    log.info("[stock] routes mounted")
