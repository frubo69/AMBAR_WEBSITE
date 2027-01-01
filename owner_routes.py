"""
Routes for the owner dashboard (mini-app at /owner/).

Endpoints:
    GET /api/owner/ping     — auth-guarded smoke test
    GET /api/owner/finance  — revenue/profit/tips/by-office/trend (Money tab)

Register with:
    from owner_routes import setup as setup_owner_routes
    setup_owner_routes(app)
"""
import time, json, asyncio, math
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aiohttp import web

from owner_auth import require_owner, CORS_HEADERS, install_alerter
from config import OWNER_IDS, MANAGER_IDS, TEST_OPERATOR_IDS
import db
import os, re, logging
import secrets
import geo_watch                 # ключи трекеров: префикс старшего
import drv_gone                  # что остаётся на телефоне бывшего водителя
# Premium card lists live in api_server (single source of truth).
from api_server import _FOUNDER_ID, _PREMIUM_IDS, _WORLDWIDE_IDS, tg_send, tg_delete, BOT_TOKEN

log = logging.getLogger(__name__)
# Owner-bot token used to push notifications to the owner via @ambar_manage_bot.
OWNER_BOT_TOKEN = os.getenv("AMBAR_OWNER_BOT_TOKEN", "")


# ─── constants ──────────────────────────────────────────────────────────
DUBAI_TZ = timezone(timedelta(hours=4))

# Who is allowed to see/operate the "Доступ для менеджеров" section.
# Currently a single owner plus legacy access for the previous account during
# the transition (id в .env: AMBAR_LEGACY_MGR_IDS). Убрать, когда переход
# закончится.
LEGACY_MGR_UI_ACCESS = {int(x.strip()) for x in os.getenv("AMBAR_LEGACY_MGR_IDS", "").split(",")
                        if x.strip().isdigit()}


def _can_manage_users(uid: int) -> bool:
    return uid in OWNER_IDS or uid in LEGACY_MGR_UI_ACCESS

# Estimated profit margin until per-item cost-of-goods is tracked.
# Mock data assumed ~35% (6480/18420). Revisit once catalog has cost field.
MARGIN_PCT = 35

# Statuses that count as realized revenue.
REVENUE_STATUSES = ("delivered",)

# Office IDs (display order matches dashboard).
from config_offices import OFFICE_IDS, OFFICE_NAMES, OFFICE_CODES   # офисы ≡ районы
import config_offices as _offices
import config_staff as staff                                        # кто на каком районе
import bizday as _bizday                                            # день заказа = смена, где его приняли
_order_day = _bizday.order_day

VALID_PERIODS = ("today", "yesterday", "week", "month", "year")


# ─── helpers ────────────────────────────────────────────────────────────
def _now_dubai() -> datetime:
    return datetime.now(DUBAI_TZ)


def _parse_ts(ts: str):
    """Order timestamps are stored as UTC ISO strings without 'Z'.
    Returns Dubai-local datetime, or None on parse failure."""
    if not ts:
        return None
    try:
        dt_utc = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
        return dt_utc.astimezone(DUBAI_TZ)
    except (ValueError, TypeError):
        return None

# ── Сутки бизнеса ≠ календарные ──────────────────────────────────────────────
# Смена работает с 12:00 до 06:00 следующего дня, поэтому заказ, принятый в
# 02:00, относится к вечеру предыдущего дня, а не к новому. Сутки считаем от
# полудня до полудня: всё, что раньше 12:00, — это ещё вчерашний день.
from bizday import SHIFT_START_HOUR      # граница суток одна на всю систему (bizday)


def _biz_day_start(ref: datetime) -> datetime:
    """Начало рабочих суток, которым принадлежит момент `ref` (Дубай)."""
    anchor = ref.replace(hour=SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
    return anchor if ref >= anchor else anchor - timedelta(days=1)


def _biz_date(dt: datetime):
    """Дата, которой подписаны рабочие сутки данного момента."""
    return _biz_day_start(dt).date()


def _tips_for(orders) -> dict:
    """Чаевые операторам за проданные бутылки из «чаевого» списка.

    Ставка живёт в catalog.json полем `tip` у самой позиции: список отмеченных
    товаров и размер выплаты меняются правкой каталога, без выката кода.

    Кому засчитывать: ручной заказ из POS знает своего оператора (created_by),
    у заказа из приложения оператора нет вообще — такие идут в общий котёл,
    владелец делит их сам.

    С заказа «Эмуляцией» чая нет (владелец, 9 дек 2026), как и в
    cash_math.order_tea.

    Возвращает {total, pool, by_operator: {id: сумма}, bottles}.
    """
    cat = {p.get("id"): p for p in _read_catalog()}
    total = pool = bottles = 0
    by_op: dict[str, int] = {}
    for item in orders:
        o = item[1] if isinstance(item, tuple) else item
        if o.get("crypto_emu"):
            continue
        for it in (o.get("items") or []):
            rate = int((cat.get(it.get("id")) or {}).get("tip") or 0)
            if rate <= 0:
                continue
            try:
                qty = int(it.get("qty") or 0)
            except (TypeError, ValueError):
                qty = 0
            if qty <= 0:
                continue
            amount = rate * qty
            total += amount
            bottles += qty
            op = o.get("created_by") if o.get("source") == "manual" else None
            if op:
                # Имя оператора хранится в заказе — в разбивке оно полезнее id.
                key = o.get("created_by_name") or f"ID {op}"
                by_op[key] = by_op.get(key, 0) + amount
            else:
                pool += amount
    return {"total": total, "pool": pool, "bottles": bottles,
            "by_operator": dict(sorted(by_op.items(), key=lambda x: -x[1]))}


def _period_window(period: str, ref: datetime = None):
    """Return (start, end, prev_start, prev_end) for the given period,
    all in Dubai TZ. `end` is exclusive (start of tomorrow for daily-aligned)."""
    ref = ref or _now_dubai()
    today_start = _biz_day_start(ref)
    tomorrow_start = today_start + timedelta(days=1)

    if period == "today":
        start, end = today_start, tomorrow_start
        prev_start, prev_end = start - timedelta(days=1), start
    elif period == "yesterday":
        end = today_start
        start = today_start - timedelta(days=1)
        prev_end, prev_start = start, start - timedelta(days=1)
    elif period == "week":
        end = tomorrow_start
        start = end - timedelta(days=7)
        prev_end = start
        prev_start = prev_end - timedelta(days=7)
    elif period == "month":
        end = tomorrow_start
        start = end - timedelta(days=30)
        prev_end = start
        prev_start = prev_end - timedelta(days=30)
    elif period == "year":
        end = tomorrow_start
        start = end - timedelta(days=365)
        prev_end = start
        prev_start = prev_end - timedelta(days=365)
    else:
        raise ValueError(f"unknown period: {period}")

    return start, end, prev_start, prev_end


def _range_window(frm: str, to: str):
    """Окно по выбранным в календаре датам — теми же учётными сутками.

    Календарь отдаёт две календарные даты, а сутки у нас идут с полудня. День
    «24 августа» — это 24-е с 12:00 по 25-е 11:59, и конец диапазона обязан
    включать выбранный день целиком: иначе «22–24» показывало бы два дня
    вместо трёх.

    Для сравнения берём предыдущий отрезок такой же длины — «на сколько лучше
    или хуже, чем в столько же предыдущих дней».
    """
    d_from = datetime.strptime(frm, "%Y-%m-%d").replace(
        hour=SHIFT_START_HOUR, tzinfo=DUBAI_TZ)
    d_to = datetime.strptime(to, "%Y-%m-%d").replace(
        hour=SHIFT_START_HOUR, tzinfo=DUBAI_TZ) + timedelta(days=1)
    if d_to <= d_from:
        d_from, d_to = d_to - timedelta(days=1), d_from + timedelta(days=1)
    span = d_to - d_from
    return d_from, d_to, d_from - span, d_from

def _open_at(all_orders: dict, end_dt: datetime, statuses, office_id=None) -> list:
    """Заказы, до сих пор висящие в одном из `statuses` и созданные ДО конца окна.

    «Ожидают» и «в пути» — это состояние, а не событие: истории статусов у заказа
    нет, поэтому честно ответить «что висело вчера в 23:00» невозможно. Но заказ,
    созданный ПОСЛЕ конца окна, к этому окну точно не относится — раньше такие
    заказы подмешивались в цифры прошлых дней, и открыв вчера, можно было увидеть
    сегодняшний зависший заказ.

    Ограничения сверху достаточно: на живом дне окно кончается в будущем, поэтому
    видно всё зависшее любой давности (это и нужно оператору), а на прошлом дне —
    только то, что к тому моменту уже существовало и до сих пор не закрыто.
    """
    out = []
    for o in all_orders.values():
        if o.get("status") not in statuses:
            continue
        if office_id is not None and (o.get("office_id") or "") != office_id:
            continue
        dt = _parse_ts(o.get("timestamp"))
        if dt is None or dt >= end_dt:
            continue
        out.append(o)
    out.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
    return out


def _order_day_dt(o: dict):
    """Начало учётных суток заказа (Дубай) — смены, в которой его приняли
    (bizday.order_day). Окна у экранов идут по границам суток, поэтому
    принадлежность окну решает день заказа, а не минута его создания."""
    d = _order_day(o)
    return _bizday.day_start(d) if d else None


def _orders_in_window(all_orders: dict, start_dt: datetime, end_dt: datetime):
    """Yield (dubai_dt, order) pairs for delivered orders inside the window.
    dt — момент создания (для порядка), окно — по дню заказа."""
    out = []
    for o in all_orders.values():
        if o.get("status") not in REVENUE_STATUSES:
            continue
        dt = _parse_ts(o.get("timestamp"))
        ds = _order_day_dt(o)
        if dt is None or ds is None:
            continue
        if start_dt <= ds < end_dt:
            out.append((dt, o))
    return out


def _all_orders_in_window(all_orders: dict, start_dt: datetime, end_dt: datetime):
    """Like _orders_in_window but doesn't filter by status — every order
    whose day falls into the window, regardless of outcome."""
    out = []
    for o in all_orders.values():
        dt = _parse_ts(o.get("timestamp"))
        ds = _order_day_dt(o)
        if dt is None or ds is None:
            continue
        if start_dt <= ds < end_dt:
            out.append((dt, o))
    return out


def _sum_field(orders, field: str) -> int:
    return sum(int(o.get(field, 0) or 0) for _, o in orders)


def _by_office(orders) -> list:
    """Выручка по офисам (районам) — списком, т.к. состав офисов теперь
    настраиваемый. Заказы без определимого района (их единицы) идут отдельной
    строкой «Без района», чтобы сумма сходилась."""
    tot = {}
    for _, o in orders:
        oid = o.get("office_id") or ""
        tot[oid] = tot.get(oid, 0) + int(o.get("total", 0) or 0)
    rows = [{"id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES[oid], "aed": tot.pop(oid, 0)}
            for oid in OFFICE_IDS]
    rest = sum(tot.values())
    if rest:
        rows.append({"id": "legacy", "name": "Без района", "aed": rest})
    return rows


def _bucket_trend(orders, start_dt: datetime, period: str) -> list:
    """Bucket revenue into time slots appropriate for the period:
    today→24 hours, week→7 days, month→30 days, year→12 months."""
    if period in ("today", "yesterday"):
        buckets = [0] * 24
        # Слот 0 — это первый час смены (12:00), а не полночь: считаем смещение от
        # начала суток, тогда график читается в том порядке, в каком шёл день.
        for dt, o in orders:
            idx = int((dt - start_dt).total_seconds() // 3600)
            if 0 <= idx < 24:
                buckets[idx] += int(o.get("total", 0) or 0)
        # Обрезаем по текущему часу только ЖИВЫЕ сутки, чтобы не рисовать пустое
        # будущее; любой завершённый день показывает все 24 часа.
        now = _now_dubai()
        if start_dt == _biz_day_start(now):
            elapsed = int((now - start_dt).total_seconds() // 3600)
            return buckets[:max(0, min(23, elapsed)) + 1] or [0]
        return buckets
    if period == "week":
        buckets = [0] * 7
        for dt, o in orders:
            idx = (_biz_date(dt) - start_dt.date()).days
            if 0 <= idx < 7:
                buckets[idx] += int(o.get("total", 0) or 0)
        return buckets
    if period == "month":
        buckets = [0] * 30
        for dt, o in orders:
            idx = (_biz_date(dt) - start_dt.date()).days
            if 0 <= idx < 30:
                buckets[idx] += int(o.get("total", 0) or 0)
        return buckets
    if period == "year":
        buckets = [0] * 12
        for dt, o in orders:
            bd = _biz_date(dt)
            months_diff = (bd.year - start_dt.year) * 12 + (bd.month - start_dt.month)
            if 0 <= months_diff < 12:
                buckets[months_diff] += int(o.get("total", 0) or 0)
        return buckets
    return []


def _last_7_days(all_orders: dict, ref_day_start: datetime = None) -> list:
    """Столбики выручки за 7 дней. Индекс 6 — просматриваемый день, 0 — за 6 дней
    до него. Раньше всегда упирались в «сегодня», поэтому, отлистав на три дня
    назад, рядом с цифрами того дня продолжали висеть столбики сегодняшней недели."""
    today_start = ref_day_start or _biz_day_start(_now_dubai())
    end = today_start + timedelta(days=1)
    start = end - timedelta(days=7)
    orders = _orders_in_window(all_orders, start, end)
    buckets = [0] * 7
    for dt, o in orders:
        if o.get("crypto_emu"):                    # «Эмуляция» — не выручка
            continue
        idx = (_order_day_dt(o).date() - start.date()).days
        if 0 <= idx < 7:
            buckets[idx] += int(o.get("total", 0) or 0)
    return buckets


# Fallback when an order has no ETA set by the operator.
LATE_THRESHOLD_FALLBACK = 25
# Grace period: delivery up to this many minutes over ETA is still OK.
LATE_GRACE_MIN = 5
# Дольше этого заказ висел неразобранным — реакцию считаем медленной.
RESP_SLOW_SEC = 60


def _delivery_stats(orders) -> dict:
    """Среднее время доставки и число опозданий по доставленным заказам.

    Отсчёт идёт от ПРИНЯТИЯ заказа (confirmed_at), а не от его создания:
    время, пока заказ висел неразобранным, к работе курьера не относится и
    раздувало показатель. Если отметки принятия нет (единичные старые заказы),
    откатываемся на timestamp, иначе заказ выпал бы из статистики совсем.

    Опоздание = фактическое время > ETA заказа + 5 мин запаса; без ETA берём
    норматив LATE_THRESHOLD_FALLBACK."""
    durations = []
    late_count = 0
    for _, o in orders:
        placed_ts = o.get("confirmed_at") or o.get("timestamp")
        delivered_ts = o.get("updated_at") or o.get("delivered_at")
        if not placed_ts or not delivered_ts:
            continue
        try:
            t0 = datetime.fromisoformat(placed_ts).replace(tzinfo=timezone.utc)
            t1 = datetime.fromisoformat(delivered_ts).replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
        diff_min = (t1 - t0).total_seconds() / 60
        if 0 < diff_min < 24 * 60:
            durations.append(diff_min)
            eta = int(o.get("eta") or 0) or LATE_THRESHOLD_FALLBACK
            if int(diff_min) > eta + LATE_GRACE_MIN:
                late_count += 1
    if not durations:
        return {"avg_min": 0, "late_count": 0, "late_pct": 0, "sample": 0}
    avg_min = round(sum(durations) / len(durations))
    late_pct = round(late_count / len(durations) * 100, 1)
    return {
        "avg_min":    avg_min,
        "late_count": late_count,
        "late_pct":   late_pct,
        "sample":     len(durations),
    }


def _delta_pct(curr: int, prev: int) -> float:
    if prev == 0:
        return 100.0 if curr > 0 else 0.0
    return round((curr - prev) / prev * 100, 1)


def _delta_label(pct: float) -> str:
    if pct > 0:
        return f"▲ {pct:.1f}%"
    if pct < 0:
        return f"▼ {abs(pct):.1f}%"
    return "0%"


# ─── handlers ───────────────────────────────────────────────────────────
@require_owner
async def handle_ping(request):
    """Cheap health + identity check. Returns the authenticated owner's id
    plus capability flags so the UI can hide/show owner-only sections."""
    uid = request["owner_id"]
    # Что умеет камера этого телефона: ступени света у фонарика одни телефоны
    # дают, другие нет, и «у меня линейки нет» иначе не проверить. Раз в день
    # строкой в журнал — в базу не ложится и никого, кроме отладки, не касается.
    cam = (request.query.get("cam") or "").strip()
    if cam:
        log.info(f"[owner] камера — {cam[:200]}")
    return web.json_response(
        {
            "ok": True,
            "owner_id":         uid,
            "is_owner":         uid in OWNER_IDS,
            "can_manage_users": _can_manage_users(uid),
            "server_time":      int(time.time()),
        },
        headers=CORS_HEADERS,
    )


def _order_summary(o):
    placed = o.get("timestamp","")
    confirmed = o.get("confirmed_at","")
    delivered = o.get("updated_at","") if o.get("status") == "delivered" else ""
    cancelled_at = o.get("cancelled_at","") or o.get("declined_at","")
    cancelled_by = o.get("cancelled_by","")
    cancel_reason = o.get("cancel_reason","") or o.get("decline_reason","") or o.get("declineReason","")
    actual_min = None
    base = confirmed or placed
    if base and delivered:
        try:
            from datetime import datetime as _dt
            p = _dt.fromisoformat(base.replace("Z","+00:00"))
            d = _dt.fromisoformat(delivered.replace("Z","+00:00"))
            actual_min = max(0, int((d - p).total_seconds() / 60))
        except Exception:
            pass
    return {
        "id": o.get("order_id",""),
        "name": o.get("customer_name","—"),
        "username": o.get("username","—"),
        "customer_id": o.get("customer_id",""),
        "phone": o.get("phone","—"),
        "total": o.get("total", 0),
        "crypto": bool(o.get("payment_method") == "crypto" and o.get("paid")),
        # Раздельная оплата (9 окт 2026): сколько из суммы пришло криптой.
        "crypto_aed": int(round(__import__("cash_math").crypto_part(o))),
        "pay_parts": __import__("cash_math").pay_parts(o),
        # Клиент платил валютой и как рассчитались — отметки водителя.
        "pay_fx": o.get("pay_fx") or None,
        "settle": o.get("settle") or None,
        "crypto_usdt": o.get("crypto_amount_usdt") or 0,
        "manual": bool(o.get("source") == "manual"),
        "created_by_name": o.get("created_by_name", ""),
        "district": o.get("district", ""),
        "dispatch_operator": o.get("dispatch_operator", ""),
        "driver": o.get("driver", ""),
        "status": o.get("status",""),
        "ts": placed,
        "eta": o.get("eta",""),
        "confirmed_at": confirmed,
        "delivered_at": delivered,
        "cancelled_at": cancelled_at,
        "cancelled_by": cancelled_by,
        "cancel_reason": cancel_reason,
        "actual_min": actual_min,
        "office": o.get("office_name",""),
        "address": o.get("address","—"),
        "gmap_link": o.get("gmap_link",""),
        "items_short": ", ".join(f"{it.get('name','')} ×{it.get('qty',1)}" for it in (o.get("items") or [])[:3]),
        "items": [
            {"id": it.get("id",""), "name": it.get("name",""), "qty": it.get("qty",1)}
            for it in (o.get("items") or [])
        ],
        "cancel_comment": o.get("cancel_comment","") or o.get("comment",""),
    }

async def _drivers_spend(start, end) -> dict:
    """Расходы водителей за окно: питание плюс согласованные разовые.

    Считаем ровно то, что уже стало расходом И ушло из наличных. Ждущее
    согласования — ещё не деньги: владелец может отклонить, и вычитать это из
    выручки заранее значит показывать ему убыток, которого может не случиться.
    Оплаченное картой и расход по заказу в долг наличных не трогали — в сумму
    не идут (безнал отдаётся отдельным полем card). Возврат («нам вернули»)
    расход уменьшает: сумма берётся со знаком, как в «Сборе выручки».

    Одна арифметика с `_cash_amounts`: пока здесь стоял модуль суммы и безнал
    вычитался наравне с наличными, «Обзор» за 24.09.26 показывал расход 3 003
    против 953 в «Сборе выручки», и выручка дня выходила на 1 810 меньше той,
    что водители реально сдали.

    Дни здесь учётные, а не календарные: driver_days пишется тем же учётным
    днём, что и заказы, поэтому окно берём по его границам."""
    import config_staff as _staff
    import expense_routes as _exp
    # Окно приходит в часах (12:00 → 12:00), а driver_days подписан учётным
    # днём. Форматировать границы как календарные даты нельзя: сутки лежат на
    # двух датах, и один день считался бы дважды — ровно это и произошло.
    d_from = _biz_day_start(start).strftime("%Y-%m-%d")
    d_to = _biz_day_start(end - timedelta(seconds=1)).strftime("%Y-%m-%d")
    try:
        rows = await db.get_driver_days_range(d_from, d_to)
    except Exception as e:
        log.warning(f"[finance] расходы водителей не прочитаны: {e}")
        return {"total": 0, "meal": 0, "extra": 0, "card": 0, "by_district": {}}
    # Кроме суммы отдаём и её состав: «расход 1 550» без ответа на вопрос
    # «из чего» — повод открыть базу руками, а не показатель.
    meal = extra = card = 0.0
    days_working = days_off = days_trainee = 0
    by_driver: dict = {}
    # И по районам: карточке района нужна своя чистая цифра, а расход
    # водителя — это расход его района.
    home = _staff.district_map()          # с уехавшими: расход прошлого дня — расход его района
    by_district: dict = {}
    items = []
    for r in rows:
        name = (r.get("driver") or "").strip() or "—"
        w = r.get("working")
        m = _staff.meal_of(r)
        if r.get("trainee"):
            # День ученика (trainee.py) — не выходной водителя: считаем отдельно,
            # выключенный день (meal_off) — не день с питанием.
            days_trainee += 1 if m else 0
        elif w is True:
            days_working += 1
        elif w is False:
            days_off += 1
        meal += m
        ex = card_ex = 0.0
        for e in (r.get("extras") or []):
            st = (e.get("status") or "").strip().lower()
            if st and st != "approved":
                continue
            # Заказ в долг — строка расхода у водителя, но наличных он не
            # тронул: товар уехал, денег за него не брали (владелец, 20 сен
            # 2026). Из выручки такой расход не вычитается нигде.
            if e.get("nocash") or _exp.is_bottle(e):      # бутылка охране — товар, не деньги
                continue
            amt = _exp._signed(e)
            # Оплаченное картой из наличных водителя не уходило. «Сбор выручки»
            # его не вычитает, а здесь вычиталось — и два экрана за один и тот
            # же день показывали разные деньги (владелец, 27 сен 2026: «ты уже
            # напал на след»). Держим отдельной строкой, чтобы расход остался
            # объяснимым, но из выручки не вычитаем.
            if _exp.is_card(e):
                card_ex += amt
                continue
            ex += amt
            items.append({"day": r.get("day", ""), "driver": name,
                          "comment": (e.get("comment") or "").strip()[:80],
                          "amount": round(amt)})
        extra += ex
        card += card_ex
        # Район записи: у ученика он в самой записи, у водителя — по реестру.
        oid = _staff.row_district(r, home)
        by_district[oid] = by_district.get(oid, 0.0) + m + ex
        d = by_driver.setdefault(name, {"name": name, "meal": 0.0, "extra": 0.0, "days": 0, "trainee": 0})
        d["meal"] += m
        d["extra"] += ex
        if r.get("trainee"):
            d["trainee"] += 1 if m else 0
        elif w is not None:
            d["days"] += 1

    drivers = sorted(
        ({"name": d["name"], "meal": round(d["meal"]), "extra": round(d["extra"]),
          "total": round(d["meal"] + d["extra"]), "days": d["days"],
          # сколько из дней человек был учеником (питание ученика, trainee.py)
          "trainee_days": d["trainee"]}
         for d in by_driver.values()),
        key=lambda x: -x["total"])
    items.sort(key=lambda x: (x["day"], x["driver"]), reverse=True)
    return {"total": round(meal + extra), "meal": round(meal), "extra": round(extra),
            # Безнал — рядом, но не в сумме: он не из наличных водителя.
            "card": round(card),
            "days_working": days_working, "days_off": days_off, "days_trainee": days_trainee,
            "meal_rates": {"working": _staff.MEAL_WORKING, "off": _staff.MEAL_OFF,
                           "trainee": _staff.MEAL_TRAINEE},
            "by_driver": drivers, "items": items[:60],
            "by_district": {k: round(v) for k, v in by_district.items()}}


@require_owner
async def handle_finance(request):
    """Finance summary powering the hero revenue card and Money tab.

    Query:
        period = today | week | month | year   (default: today)

    Response:
        revenue {current, previous, delta_pct, delta_label}
        profit  {current, margin_pct, estimated}
        tips
        by_office [{id, name, aed}] — офисы ≡ районы, состав настраиваемый
        trend []        — period-aware sparkline data
        bars_7d {values[7], average, total}  — always last 7 days for Money tab
    """
    period = request.query.get("period", "today")
    # Календарь присылает даты, а не название периода. Раньше их некуда было
    # деть, и панель подменяла выбранный отрезок ближайшим пресетом: три дня
    # показывались как неделя, пятнадцать — как месяц. Цифры были честные,
    # только не за тот период, который выбрал человек.
    frm = (request.query.get("from") or "").strip()
    to = (request.query.get("to") or "").strip()
    custom = None
    if frm and to:
        try:
            custom = _range_window(frm, to)
        except ValueError:
            return web.json_response({"error": "bad range (use YYYY-MM-DD)"},
                                     status=400, headers=CORS_HEADERS)
    elif period not in VALID_PERIODS:
        return web.json_response(
            {"error": f"invalid period (use one of: {', '.join(VALID_PERIODS)})"},
            status=400, headers=CORS_HEADERS,
        )

    # day_offset shifts the whole window N days into the past — powers the hero
    # card's day browser (swipe / arrows) without touching the period pills.
    try:
        day_offset = int(request.query.get("day_offset", "0") or 0)
    except ValueError:
        day_offset = 0
    day_offset = max(0, min(365, day_offset))

    ref = (_now_dubai() - timedelta(days=day_offset)) if day_offset else None
    start, end, prev_start, prev_end = custom or _period_window(period, ref)
    # Читаем не всю историю, а окно: текущее, предыдущее (для сравнения) и
    # неделю для полосок, плюс сутки запаса на границы. Незакрытые заказы
    # придут любого возраста. На нашем тарифе Atlas скорость режется по
    # объёму, и лишний мегабайт — это лишние секунды на каждом экране.
    since = min(prev_start, end - timedelta(days=8)) - timedelta(days=1)
    all_orders = await db.orders_from(
        since.astimezone(timezone.utc).isoformat().replace("+00:00", ""))
    curr_orders = _orders_in_window(all_orders, start, end)        # delivered only
    prev_orders = _orders_in_window(all_orders, prev_start, prev_end)
    curr_all    = _all_orders_in_window(all_orders, start, end)    # any status
    prev_all    = _all_orders_in_window(all_orders, prev_start, prev_end)

    # «Без оплаты» — заказ уехал, денег за него нет: в выручку он не входит
    # ни одной строкой, иначе касса показывала бы то, чего в ней не будет.
    def _free(o):
        return o.get("payment_method") == "free"
    free_delivered = [o for _, o in curr_orders if _free(o)]
    free_aed = sum(int(o.get("total", 0) or 0) for o in free_delivered)
    curr_orders = [(k, o) for k, o in curr_orders if not _free(o)]
    prev_orders = [(k, o) for k, o in prev_orders if not _free(o)]
    # «Эмуляция» — заказ как крипта, а денег нет: в выручку не входит, как и
    # «без оплаты», но отдельной строкой не показывается (владелец, 5 дек 2026).
    import cash_math as _cme
    curr_orders = [(k, o) for k, o in curr_orders if not _cme.is_crypto_emu(o)]
    prev_orders = [(k, o) for k, o in prev_orders if not _cme.is_crypto_emu(o)]
    rev_curr = _sum_field(curr_orders, "total")
    rev_prev = _sum_field(prev_orders, "total")
    pct = _delta_pct(rev_curr, rev_prev)

    # Столбики и 7-дневный тренд идут за просматриваемым днём: для «сегодня» это
    # текущая неделя, для отлистанного дня — неделя, кончающаяся на нём.
    _bars_anchor = _biz_day_start(ref) if day_offset else None
    bars = _last_7_days(all_orders, _bars_anchor)
    bars_total = sum(bars)

    # ── KPI section ───────────────────────────────────────────────────
    orders_count_curr = len(curr_all)
    orders_count_prev = len(prev_all)
    orders_delta_count = orders_count_curr - orders_count_prev
    delivered_count   = len(curr_orders)
    declined_count    = sum(1 for _, o in curr_all if o.get("status") in ("declined", "cancelled"))
    open_pending      = _open_at(all_orders, end, ("pending",))
    open_route        = _open_at(all_orders, end, ("approved",))
    pending_count     = len(open_pending)
    in_route_count    = len(open_route)
    avg_check         = (rev_curr // delivered_count) if delivered_count else 0
    done_pct          = round(delivered_count / orders_count_curr * 100, 1) if orders_count_curr else 0
    # Order counts per office (any status, in window)
    orders_by_office = {oid: 0 for oid in OFFICE_IDS}
    for _, o in curr_all:
        oid = o.get("office_id")
        if oid in orders_by_office:
            orders_by_office[oid] += 1
    # Reviews: collect non-null review_score from delivered orders in window
    reviews = [int(o.get("review_score")) for _, o in curr_orders if o.get("review_score")]
    rating_avg   = round(sum(reviews) / len(reviews), 2) if reviews else 0
    rating_count = len(reviews)
    # Star distribution for rating detail
    rating_dist = {1:0, 2:0, 3:0, 4:0, 5:0}
    for r in reviews:
        if 1 <= r <= 5:
            rating_dist[r] += 1

    # Delivery time + late-rate KPIs (current vs previous for delta).
    deliv_curr = _delivery_stats(curr_orders)
    deliv_prev = _delivery_stats(prev_orders)
    avg_delta_min = deliv_curr["avg_min"] - deliv_prev["avg_min"] if deliv_prev["sample"] else 0

    # Last 7 days order count (any status) — for orders detail trend
    today_start = _bars_anchor or _biz_day_start(_now_dubai())
    week_end = today_start + timedelta(days=1)
    week_start = week_end - timedelta(days=7)
    orders_7d = [0] * 7
    for _, o in _all_orders_in_window(all_orders, week_start, week_end):
        idx = (_order_day_dt(o).date() - week_start.date()).days
        if 0 <= idx < 7:
            orders_7d[idx] += 1

    # Когда заказывают. Часы идут в порядке смены — с полудня и до полудня, —
    # иначе вечерний пик разрывается пополам краем суток и его не видно.
    #
    # Приложение и телефон считаются отдельно, и это не косметика. У заказа из
    # приложения timestamp — момент, когда клиент нажал «заказать». У телефонного
    # это момент, когда оператор завёл его в POS, а заводят их пачкой под конец
    # смены. Сложить одно с другим — значит выдать работу оператора с планшетом
    # за спрос: в данных это выглядит как сотня заказов в пять утра.
    # Отменённые тоже считаем: несостоявшийся заказ всё равно был спросом.
    app_hours = [0] * 24
    phone_hours = [0] * 24
    for _, o in curr_all:
        dt = _parse_ts(o.get("timestamp"))
        if dt is None:
            continue
        idx = (dt.astimezone(DUBAI_TZ).hour - SHIFT_START_HOUR) % 24
        (phone_hours if o.get("source") == "manual" else app_hours)[idx] += 1

    def _peak(counts):
        """Самое плотное окно в три часа подряд — один час слишком случаен."""
        best_i, best_v = 0, -1
        for i in range(24):
            v = sum(counts[(i + k) % 24] for k in range(3))
            if v > best_v:
                best_i, best_v = i, v
        h = (best_i + SHIFT_START_HOUR) % 24
        return {"from": h, "to": (h + 3) % 24, "count": max(0, best_v)}

    hours_block = {
        "start_hour": SHIFT_START_HOUR,
        "app": app_hours, "phone": phone_hours,
        "app_total": sum(app_hours), "phone_total": sum(phone_hours),
        "peak_app": _peak(app_hours), "peak_phone": _peak(phone_hours),
    }

    pending_orders = open_pending[:20]
    inroute_orders = open_route[:20]
    delivered_orders_list = sorted(
        [o for _, o in curr_orders],
        key=lambda x: x.get("timestamp",""), reverse=True)[:20]
    declined_orders_list = sorted(
        [o for _, o in curr_all if o.get("status") in ("declined","cancelled")],
        key=lambda x: x.get("timestamp",""), reverse=True)[:20]

    period_lbl_for_rating = {"today":"сегодня","yesterday":"вчера","week":"неделя","month":"месяц","year":"год"}[period]

    # ── Разрез по офисам (страница «Офисы») ──────────────────────────────
    # Только реальные данные: выручка, заказы, среднее время доставки, рейтинг
    # и сколько заказов в работе прямо сейчас. Ничего выдуманного.
    _deliv_by, _all_by, _live_by = {}, {}, {}
    for _dt, _o in curr_orders:
        _deliv_by.setdefault(_o.get("office_id") or "", []).append(_o)
    for _dt, _o in curr_all:
        _all_by.setdefault(_o.get("office_id") or "", []).append(_o)
    for _o in _open_at(all_orders, end, ("pending", "approved")):
        _k = _o.get("office_id") or ""
        _live_by[_k] = _live_by.get(_k, 0) + 1

    await _staff_fresh()
    # Расходы водителей за окно — один раз: и в шапку, и по районам.
    _spend_out = await _drivers_spend(start, end)
    _spend_by = _spend_out.get("by_district") or {}
    offices_block = []
    for _oid in OFFICE_IDS:
        _dl = _deliv_by.get(_oid, [])
        _ds = _delivery_stats([(None, x) for x in _dl])
        _revs = [int(x["review_score"]) for x in _dl if x.get("review_score")]
        # Валовая по району и чаевые его людей: как на главной карточке, чтобы
        # «выручка района» не значила два разных числа на двух экранах. Чистая
        # цифра района — вал минус чай минус расход его водителей (владелец,
        # 10 сен 2026: «мне там тоже нужна чистая цифра»).
        _gross = sum(int(x.get("total", 0) or 0) for x in _dl)
        _tips = _tips_for(_dl)["total"]
        _spend = int(_spend_by.get(_oid) or 0)
        offices_block.append({
            "id":           _oid,
            "code":         OFFICE_CODES.get(_oid, ""),
            "name":         OFFICE_NAMES[_oid],
            "aed":          _gross - _tips - _spend,
            "gross":        _gross,
            "tips":         _tips,
            "spend":        _spend,
            "orders":       len(_all_by.get(_oid, [])),
            "delivered":    len(_dl),
            "avg_min":      _ds["avg_min"],
            "avg_sample":   _ds["sample"],
            "late_count":   _ds["late_count"],
            "rating":       round(sum(_revs) / len(_revs), 2) if _revs else 0,
            "rating_count": len(_revs),
            "active":       _live_by.get(_oid, 0),
            # Кто на районе — видно сразу на плитке, без захода внутрь: чаще
            # всего от списка районов и нужно понять, к кому идти с вопросом.
            "operator":     staff.DISTRICT_OPERATOR.get(_oid, ""),
            "operator_id":  staff._slug(staff.DISTRICT_OPERATOR[_oid])
                            if staff.DISTRICT_OPERATOR.get(_oid) else "",
            "drivers":      list(staff.DISTRICT_DRIVERS.get(_oid, [])),
            # Уехавших из команды не выкидываем — показываем серыми, с датой
            # отъезда (владелец, 24 сен 2026).
            "away":         {n: staff.away_since(n)
                             for n in staff.DISTRICT_DRIVERS.get(_oid, []) if staff.is_away(n)},
            # Телефон точки — там же, где имена: карточку района открывают в
            # том числе чтобы позвонить туда, а не искать номер отдельно.
            "phones":       _offices.phones_for(_oid),
        })
    # Единичные заказы без признаков местоположения (нет района, координат и
    # узнаваемого адреса) — отдельной строкой, чтобы сумма сходилась.
    _legacy_dl = [x for k, v in _deliv_by.items() if k not in OFFICE_IDS for x in v]
    if _legacy_dl:
        _lds = _delivery_stats([(None, x) for x in _legacy_dl])
        offices_block.append({
            "id": "legacy", "name": "Без района", "legacy": True,
            "aed": sum(int(x.get("total", 0) or 0) for x in _legacy_dl),
            "gross": sum(int(x.get("total", 0) or 0) for x in _legacy_dl), "tips": 0,
            "orders": sum(len(v) for k, v in _all_by.items() if k not in OFFICE_IDS),
            "delivered": len(_legacy_dl),
            "avg_min": _lds["avg_min"], "avg_sample": _lds["sample"],
            "late_count": _lds["late_count"], "rating": 0, "rating_count": 0,
            "active": sum(v for k, v in _live_by.items() if k not in OFFICE_IDS),
        })

    # ── Crypto vs cash split ─────────────────────────────────────────
    # Crypto lands on the wallet at PAYMENT time (order placement), cash arrives
    # with the courier at delivery — the owner needs to instantly see which part
    # of the income is already on the wallet and which is physical cash.
    def _is_crypto(o):
        return o.get("payment_method") == "crypto" and o.get("paid")
    def _usdt(o):
        try:
            return float(o.get("crypto_amount_usdt") or 0)
        except (TypeError, ValueError):
            return 0.0
    debt_delivered = [o for _, o in curr_orders if o.get("payment_method") == "debt"]
    debt_aed = sum(int(o.get("total", 0) or 0) for o in debt_delivered)
    # Перевод — свой способ расчёта: денег в кассе нет, как и при оплате
    # криптой, но приходят они на счёт, а не на кошелёк.
    # Раздельная оплата (9 окт 2026): у заказа может быть часть криптой и
    # часть переводом — суммы берём по частям (cash_math), заказ считается в
    # каждом способе, где у него есть часть.
    import cash_math as _cm
    transfer_delivered = [o for _, o in curr_orders if _cm.transfer_part(o) > 0]
    transfer_aed = int(round(sum(_cm.transfer_part(o) for o in transfer_delivered)))
    crypto_delivered = [o for _, o in curr_orders if _is_crypto(o) or _cm.crypto_part(o) > 0]
    crypto_aed  = int(round(sum(_cm.crypto_part(o) for o in crypto_delivered)))
    crypto_usdt = round(sum(_usdt(o) for o in crypto_delivered), 2)
    # Paid on-chain but still in flight — the money is ALREADY on the wallet.
    inflight = [o for _, o in curr_all
                if _is_crypto(o) and not _cm.is_crypto_emu(o)
                and o.get("status") in ("pending", "approved")]

    return web.json_response({
        "period": period,
        "currency": "AED",
        # Authoritative Dubai-local dates for the window — the client labels the
        # hero day from these (its own clock/TZ may differ from the office's).
        "window": {
            "date":       start.strftime("%Y-%m-%d"),
            "today":      _biz_day_start(_now_dubai()).strftime("%Y-%m-%d"),
            "day_offset": day_offset,
        },
        "revenue": {
            "current":     rev_curr,
            "previous":    rev_prev,
            "delta_pct":   pct,
            "delta_label": _delta_label(pct),
        },
        # Чаевые за «чаевые» позиции и выручка за их вычетом — то, что реально
        # остаётся, после того как операторы получат своё.
        # Чаевые и расходы водителей — то, что физически уходит из выручки. В
        # шапке крупным числом стоит остаток, а эти две строки объясняют, из
        # чего он получился: иначе «валовая 25 475» и «в руках 24 725» выглядят
        # как ошибка.
        "tips_out": (lambda t: {**t, "net": rev_curr - t["total"]})(_tips_for(curr_orders)),
        "spend_out": _spend_out,
        "profit": {
            "current":    round(rev_curr * MARGIN_PCT / 100),
            "margin_pct": MARGIN_PCT,
            "estimated":  True,
        },
        "tips":      _sum_field(curr_orders, "tip"),
        "by_method": {
            "crypto": {"aed": crypto_aed, "usdt": crypto_usdt, "count": len(crypto_delivered)},
            # «В долг» — это не наличные: товар уехал, денег в кассе нет. Пока
            # долг сидел в наличных, кассу показывало больше, чем в ней лежит.
            "debt":   {"aed": debt_aed, "count": len(debt_delivered)},
            "transfer": {"aed": transfer_aed, "count": len(transfer_delivered)},
            # Заказы без оплаты показываем отдельной строкой: они есть, но денег
            # по ним нет и в выручке их тоже нет.
            "free": {"aed": free_aed, "count": len(free_delivered)},
            "cash":   {"aed": rev_curr - crypto_aed - debt_aed - transfer_aed,
                       "count": delivered_count - len(crypto_delivered)
                                - len(debt_delivered) - len(transfer_delivered)},
            "crypto_inflight": {
                "aed":   sum(o.get("total", 0) for o in inflight),
                "usdt":  round(sum(_usdt(o) for o in inflight), 2),
                "count": len(inflight),
            },
        },
        # App vs phone (operator POS) channel split — delivered orders in the period.
        "by_channel": (lambda m_aed, m_cnt: {
            "app":   {"aed": rev_curr - m_aed, "count": delivered_count - m_cnt},
            "phone": {"aed": m_aed, "count": m_cnt},
        })(sum(o.get("total", 0) for _, o in curr_orders if o.get("source") == "manual"),
           sum(1 for _, o in curr_orders if o.get("source") == "manual")),
        "by_office": _by_office(curr_orders),
        "offices":   offices_block,
        "trend":     _bucket_trend(curr_orders, start, period),
        "bars_7d": {
            "values":  bars,
            "total":   bars_total,
            "average": bars_total // 7 if bars_total else 0,
        },
        "kpi": {
            "orders":           orders_count_curr,
            "orders_delta":     orders_delta_count,
            "avg_check":        avg_check,
            "done":             delivered_count,
            "done_total":       orders_count_curr,
            "done_pct":         done_pct,
            "in_route":         in_route_count,
            "pending":          pending_count,
            "declined":         declined_count,
            "by_hour":          hours_block,
            "rating":           rating_avg,
            "rating_count":     rating_count,
            "rating_period":    period_lbl_for_rating,
            "rating_dist":      rating_dist,
            # Тем же списком [{id,name,count}], что и by_office: одна форма на оба
            # разреза, иначе фронт приходится учить двум разным.
            "orders_by_office": [{"id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES[oid],
                                  "count": orders_by_office.get(oid, 0)}
                                 for oid in OFFICE_IDS],
            "orders_7d":        orders_7d,
            # Delivery-time + late KPIs (computed from updated_at − timestamp
            # on delivered orders). avg_min = 0 means we have no samples yet.
            "avg_min":          deliv_curr["avg_min"],
            "avg_min_delta":    avg_delta_min,
            "avg_min_sample":   deliv_curr["sample"],
            "late_count":       deliv_curr["late_count"],
            "late_pct":         deliv_curr["late_pct"],
            "late_threshold":   LATE_THRESHOLD_FALLBACK,
            "pending_orders":   [_order_summary(o) for o in pending_orders],
            "inroute_orders":   [_order_summary(o) for o in inroute_orders],
            "delivered_orders": [_order_summary(o) for o in delivered_orders_list],
            "declined_orders":  [_order_summary(o) for o in declined_orders_list],
        },
    }, headers=CORS_HEADERS)


# ─── customers ─────────────────────────────────────────────────────────

def _card_for_user(user: dict) -> dict:
    """Premium card status. VIP = anyone with a card other than 'standard'.
    Mirrors api_server.handle_me logic so owner sees the same designation
    the customer sees in their loyalty card."""
    uid = int(user.get("telegram_id") or 0)
    if uid == _FOUNDER_ID:
        return {"type": "founder", "label": "FOUNDER", "number": 1, "total": 1}
    if uid in _PREMIUM_IDS:
        return {"type": "premium", "label": "ÉLITE", "number": _PREMIUM_IDS.index(uid) + 1, "total": 10}
    if uid in _WORLDWIDE_IDS:
        return {"type": "worldwide", "label": "WORLDWIDE", "number": _WORLDWIDE_IDS.index(uid) + 1, "total": 100}
    return {"type": "standard", "label": "", "number": 0, "total": 0}

def _initials(user: dict) -> str:
    fn = (user.get("first_name") or "")[:1].upper()
    ln = (user.get("last_name") or "")[:1].upper()
    return (fn + ln) or "?"


def _invited_was_new(u: dict):
    """Был ли человек новым, когда перешёл по приглашению.

    None — если сравнить не с чем. Сутки запаса: между первым /start и
    переходом по ссылке проходит время, и дробить это в минуты незачем."""
    inv, first = u.get("invited_at"), u.get("first_seen")
    if not inv or not first:
        return None
    try:
        return (inv - first).total_seconds() < 86400
    except TypeError:
        return None


def _serialize_user(u: dict, orders: list | None = None, stats: dict | None = None,
                    owner: bool = False) -> dict:
    """Convert a user doc into a JSON-safe dict for the owner dashboard.

    stats — доставлено и потрачено по самим заказам (db.customer_delivered_stats):
    в карточке верим им, а не счётчикам на клиенте, которые отставали у всех,
    кому доставку закрывали из приложения. Средний чек — на доставленный
    заказ, а не на все, включая отклонённые."""
    card = _card_for_user(u)
    total_spent = int(u.get("total_spent", 0) or 0)
    orders_total = int(u.get("orders_total", 0) or 0)
    orders_done = int(u.get("orders_done", 0) or 0)
    if stats:
        total_spent = int(stats.get("total_spent") or 0)
        orders_done = int(stats.get("orders_done") or 0)
    avg_check = total_spent // orders_done if orders_done else 0
    phones = u.get("phones", [])
    phone = phones[0] if phones else (u.get("phone") or "")
    # Номера теперь трёх сортов. Подтверждённый живёт на пользователе — его
    # прислал Telegram. Отредактированный и дополнительный принадлежат заказу,
    # поэтому берём их из последнего: именно по ним сейчас возят.
    verified = re.sub(r"\D", "", str(u.get("phone_verified") or ""))
    edited = extra = ""
    if orders:
        last = max(orders, key=lambda o: str(o.get("timestamp") or ""))
        d = re.sub(r"\D", "", str(last.get("phone") or ""))
        if d and d != verified:
            edited = d
        extra = re.sub(r"\D", "", str(last.get("phone_extra") or ""))
        if extra in (verified, edited):
            extra = ""

    out = {
        "telegram_id":   u.get("telegram_id"),
        "first_name":    u.get("first_name", ""),
        "last_name":     u.get("last_name", ""),
        "full_name":     u.get("full_name") or f'{u.get("first_name", "")} {u.get("last_name", "")}'.strip(),
        "username":      u.get("username", ""),
        "phone":         phone,
        "phone_verified": verified,
        "phone_edited":   edited,
        "phone_extra":    extra,
        "initials":      _initials(u),
        "card_type":     card["type"],          # founder | premium | worldwide | standard
        "card_label":    card["label"],         # FOUNDER | ÉLITE | WORLDWIDE | ""
        "card_number":   card["number"],
        "card_total":    card["total"],
        "is_vip":        card["type"] != "standard",
        "verified":      bool(u.get("verified")),
        "is_banned":     bool(u.get("is_banned")),
        # Debt programme (В ДОЛГ): whitelist flag + current balance in AED
        "debt_allowed":  bool(u.get("debt_allowed")),
        "free_allowed":  bool(u.get("free_allowed")),
        "debt":          round(float(u.get("debt") or 0), 2),
        "total_spent":   total_spent,
        "orders_total":  orders_total,
        "orders_done":   orders_done,
        "orders_declined": int(u.get("orders_declined", 0) or 0),
        "avg_check":     avg_check,
        "referral_points": int(u.get("referral_points", 0) or 0),
        "referrals_count": len(u.get("referrals", [])),
        "first_seen":    u.get("first_seen", ""),
        "last_seen":     u.get("last_seen", ""),
        "addresses":     u.get("addresses", []),
        "verify_source": u.get("verify_source", ""),
        "verify_recommender_name":  u.get("verify_recommender_name", ""),
        "verify_recommender_phone": u.get("verify_recommender_phone", ""),
        # Откуда человек пришёл. Приглашение оператора несёт его id и район —
        # так видно, кто и откуда перетащил телефонного клиента в приложение.
        "invited_by_operator": u.get("invited_by_operator"),
        "invited_district":    u.get("invited_district", ""),
        "invited_at":          u.get("invited_at", ""),
        # Приглашение можно отправить и тому, кто в приложении давно. Считать
        # такого приведённым нельзя — иначе «перетащил из офлайна» превращается
        # в рассылку по своей же базе.
        "invited_was_new":     _invited_was_new(u),
        # Канал рекламы: без него карточка показывает «общая ссылка» и там, где
        # человек на самом деле пришёл из конкретного чата или поста.
        "invited_via":         u.get("invited_via", ""),
        "referred_by":         u.get("referred_by"),
    }
    if owner:
        # «Эмуляция» — только владельцу: менеджеры в STAR её не видят вовсе.
        out["crypto_emu_allowed"] = bool(u.get("crypto_emu_allowed"))
    if orders is not None:
        out["recent_orders"] = orders[:20]
    return out


def _json_default(obj):
    """Handle datetime serialization for json_response."""
    from datetime import datetime as _dt
    if isinstance(obj, _dt):
        return obj.isoformat()
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


@require_owner
async def handle_customers_count(request):
    """Размер базы одним числом. Живой счётчик в разделе «Люди» (владелец,
    16 сен 2026) спрашивает его раз в пять секунд, пока раздел на экране, и
    только при изменении перечитывает полный список."""
    return web.json_response({"total": await db.customers_count()}, headers=CORS_HEADERS)


@require_owner
async def handle_customers(request):
    """Return all customers with stats, sorted by total_spent desc."""
    users = await db.get_all_customers()
    result = []
    for u in users:
        result.append(_serialize_user(u, owner=bool(request.get("is_owner"))))
    result.sort(key=lambda c: c["total_spent"], reverse=True)
    return web.json_response(
        {"customers": result, "total": len(result)},
        headers=CORS_HEADERS,
        dumps=lambda o: __import__("json").dumps(o, default=_json_default),
    )


@require_owner
async def handle_where(request):
    """Где водители — для панели владельца: все районы разом.

    Расчёт один и тот же, что у оператора: держать вторую копию нельзя, они
    разойдутся молча, и на двух экранах будут разные машины."""
    import operator_routes as pos
    import config_staff as staff
    from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES
    try:
        await staff.sync()
    except Exception as e:
        log.warning(f"[where] перестановка не прочитана: {e}")
    names, who = [], {}
    for oid in OFFICE_IDS:
        # Уехавшего на карте нет: его телефон молчит не потому, что что-то
        # случилось (владелец, 24 сен 2026).
        for n in staff.here(staff.DISTRICT_DRIVERS.get(oid) or []):
            names.append(n)
            who[n] = {"district": oid, "code": OFFICE_CODES.get(oid, ""),
                      "name": OFFICE_NAMES.get(oid, oid)}
    day = pos._biz_date(datetime.now(pos.DUBAI_TZ))
    want = (request.query.get("track") or "").strip()
    import geo_watch
    seniors = list(staff.SENIOR_STAR_IDS)
    # В локаторе старший подписан STAR — так его и называют; маршрут по нему
    # просят тем же словом, а ключ точки остаётся по имени из .env. Устройства
    # (планшеты из бота устройств) — своей группой в конце списка, под своей
    # меткой: телефон старшего и его планшет — разные точки.
    P, D = geo_watch.SENIOR_PREFIX, geo_watch.DEVICE_PREFIX
    labels = {}                                  # ключ точки → (подпись, код, устройство?)
    for n in seniors:
        labels[P + n] = ("STAR", "STAR", False)
    for lb in staff.DEVICE_IDS:
        labels[D + lb] = (lb, staff.device_code(lb), True)
    want_key = next((k for k, v in labels.items() if v[0] == want), "") if want else ""
    data = await pos.drivers_live(names, day, "" if want_key else want)
    for r in data["drivers"]:
        r.update(who.get(r["driver"]) or {})
    # Старший — той же строкой, что водители, но своей группой и без заказов:
    # он не возит. Точка лежит под своим ключом, чтобы не спутать с тёзкой.
    try:
        sen = await pos.drivers_live(list(labels), day, want_key)
        rows, devs = [], []
        for r in sen["drivers"]:
            label, code, is_dev = labels.get(r["driver"]) or ("STAR", "STAR", False)
            r["driver"] = label
            if is_dev:
                # Планшет и должен лежать на месте: правило «два часа без
                # движения» — про людей.
                r.update({"device": True, "district": "devices", "code": code, "name": "",
                          "gcode": "", "gname": "Устройства", "orders": 0, "done": 0,
                          "lost": False, "still": None,
                          # У планшета бывает и точка из панели без трансляции.
                          "online": bool(r.get("stream") or r.get("live"))})
                devs.append(r)
            else:
                # Старший сидит на базе часами — это работа, а не пропажа.
                # Пропал он, только если телефон два часа не присылает точку.
                # В сети — трансляция или свежая точка из панели: старший
                # работает с открытой панелью и без трансляции.
                r.update({"senior": True, "district": "senior", "code": code,
                          "name": "", "orders": 0, "done": 0, "lost": False,
                          "online": bool(r.get("stream") or r.get("live"))})
                rows.append(r)
        data["drivers"] = rows + data["drivers"] + devs
        if want_key:
            data["track"] = sen.get("track", [])
            data["track_of"] = want
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[where] старший и устройства не прочитаны: {e}")
    # Маршрут смотрят по дням: ?day=ГГГГ-ММ-ДД — трек за тот день, точки и
    # список остаются живыми, сегодняшними.
    q_day = (request.query.get("day") or "").strip()
    today = str(day)
    if want and re.fullmatch(r"\d{4}-\d{2}-\d{2}", q_day) and q_day != today:
        try:
            data["track"] = await db.driver_track(want_key or want, q_day)
            data["track_of"] = want
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[where] маршрут за {q_day} не прочитан: {e}")
            data["track"] = []
    data["track_day"] = q_day if (want and re.fullmatch(r"\d{4}-\d{2}-\d{2}", q_day)) else today
    return web.json_response(data, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_where_route(request):
    """Маршрут человека или устройства за день: линия кусками, остановки с
    подписями и временем, разрывы, итог. ?who=<подпись из локатора>&day=

    who — как в списке: имя водителя, STAR или метка устройства. Заказы для
    подписей — только у водителя: доставленные им в этот день с координатами."""
    import config_staff as staff
    import geo_watch, route_stops
    who = (request.query.get("who") or "").strip()
    day = (request.query.get("day") or "").strip()
    if not who:
        return web.json_response({"error": "who"}, status=400, headers=CORS_HEADERS)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        day = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    seniors = list(staff.SENIOR_STAR_IDS)
    if who == "STAR" and seniors:
        key, orders = geo_watch.SENIOR_PREFIX + seniors[0], []
    elif who in staff.DEVICE_IDS:
        key, orders = geo_watch.DEVICE_PREFIX + who, []
    else:
        key = who
        orders = []
        try:
            for o in (await db.orders_from(_bizday.since_utc(day))).values():
                if (o.get("driver") or "").strip() != who or o.get("status") != "delivered":
                    continue
                if _order_day(o) != day:
                    continue
                if not (o.get("location") or {}).get("lat"):
                    continue
                orders.append({"order_id": o.get("order_id"), "location": o.get("location"),
                               "address": o.get("address", ""),
                               "delivered_at": o.get("delivered_at") or "", "timestamp": o.get("timestamp", "")})
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[where] заказы для маршрута {who}: {e}")
    try:
        pts = await db.driver_track(key, day)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[where] маршрут {who} за {day}: {e}")
        pts = []
    today = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    now = datetime.now(timezone.utc)
    out = route_stops.build(pts, orders, now=now, today=(day == today))
    out.update({"who": who, "day": day, "today": day == today})
    # «Что сейчас» — по геопозиции, а не по возрасту точки (владелец, 19 сен
    # 2026): трансляция идёт — он в сети, давно нет точки — значит стоит (айфон
    # на месте молчит); выключена — так и говорим, с минутой выключения.
    if day == today and isinstance(out.get("end"), dict):
        try:
            import operator_routes as _pos
            r = next(iter(await db.driver_pos_all([key])), None) or {}
            until = _pos._dt_utc(r.get("until"))
            stopped = _pos._dt_utc(r.get("stopped_at"))
            online = bool(until and until > now)
            out["end"]["online"] = online
            out["end"]["off_at"] = (stopped.isoformat() if stopped and not online
                                    and stopped >= _biz_day_start(datetime.now(DUBAI_TZ)).astimezone(timezone.utc)
                                    else "")
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[where] геопозиция для маршрута {who}: {e}")
    return web.json_response(out, headers=CORS_HEADERS)


def _star_who(request) -> str:
    """Кто решил про режим водителя: рабочее имя человека, открывшего панель."""
    u = request.get("owner_user") or {}
    return staff.display_name(request.get("owner_id"),
                              f"{u.get('first_name') or ''} {u.get('last_name') or ''}".strip())


@require_owner
async def handle_where_panic(request):
    """Скрытый режим водителя из локатора владельца.

    Кнопка та же, что на планшете оператора, и механика та же — она вынесена
    в operator_routes.drv_panic и зовётся отсюда. Владелец видит на карте, что
    человек молчит третий час, и решает прямо там, не пересказывая это
    оператору голосом.

    Старший (строка STAR) сюда не попадает: его приложение прячется своим
    жестом на устройстве и серверного флага не спрашивает — снаружи опустить
    ему штору нечем."""
    import operator_routes as pos
    import config_staff as staff_mod
    try:
        body = await request.json()
    except Exception:
        body = {}
    name = str(body.get("driver") or "").strip()
    if name not in set(staff_mod.driver_names()):
        return web.json_response({"error": "unknown_driver"}, status=400,
                                 headers=CORS_HEADERS)
    on = bool(body.get("on"))
    await pos.drv_panic(name, on, _star_who(request), "панели")
    return web.json_response({"ok": True, "driver": name, "panic": on},
                             headers=CORS_HEADERS)


@require_owner
async def handle_tetris(request):
    """POST {id, ok} — ответ на запрос водителя снять режим тетриса."""
    import tetris_req
    try:
        body = await request.json()
    except Exception:
        body = {}
    принято, doc = await tetris_req.decide(str(body.get("id") or ""), bool(body.get("ok")), _star_who(request))
    return web.json_response({"ok": True} if принято else tetris_req.decided(doc),
                             status=200 if принято else 409, headers=CORS_HEADERS)


@require_owner
async def handle_pos_who(request):
    """Спрашивать ли у этого человека геопозицию. Решает сервер, а не панель:
    у владельцев её не спрашивают вовсе — окно с вопросом у них появлялось,
    пока панель проверяла сама."""
    name = staff.senior_star_by_tg(request.get("owner_id"))
    return web.json_response({"senior": bool(name), "name": name}, headers=CORS_HEADERS)


@require_owner
async def handle_pos(request):
    """Точка старшего из панели. Панель спрашивает у телеграма, где телефон,
    и присылает одну точку раз в минуту, пока открыта. Принимаем только от
    старшего: у владельцев геопозицию никто не спрашивает."""
    import operator_routes as pos
    import geo_watch
    name = staff.senior_star_by_tg(request.get("owner_id"))
    if not name:
        return web.json_response({"error": "not_senior"}, status=403, headers=CORS_HEADERS)
    try:
        body = await request.json()
        lat, lon = float(body.get("lat")), float(body.get("lon"))
    except Exception:
        return web.json_response({"error": "bad_coords"}, status=400, headers=CORS_HEADERS)
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return web.json_response({"error": "bad_coords"}, status=400, headers=CORS_HEADERS)
    acc = body.get("acc")
    # Планшет точку из панели не шлёт: устройства транслируют в бот устройств,
    # а панель на планшете лежит на точке и только сбивала бы след телефона.
    # Старая страница может прислать device: tablet — принимаем и не пишем.
    if str(body.get("device") or "").strip().lower() == "tablet":
        return web.json_response({"ok": True, "ignored": "tablet"}, headers=CORS_HEADERS)
    now = datetime.now(timezone.utc)
    day = pos._biz_date(datetime.now(pos.DUBAI_TZ)).isoformat()
    await db.driver_pos_set(geo_watch.SENIOR_PREFIX + name, day, lat, lon, now,
                            acc=acc if isinstance(acc, (int, float)) else None)
    return web.json_response({"ok": True, "at": now.isoformat()}, headers=CORS_HEADERS)


@require_owner
async def handle_promo(request):
    """Эффективность рекламных интеграций — по каналам прихода.

    Вопрос, на который отвечает раздел: за что мы платим. Поэтому считаем не
    показы, а деньги: сколько человек пришло из канала, сколько из них дошло до
    заказа и сколько принесло. Канал без выручки виден сразу, даже если людей
    оттуда много."""
    chats = {str(c["_id"]): c for c in await db.get_promo_chats()}
    users = await db.get_users_by_via()
    # Считает база: раньше сюда вычитывались все заказы целиком ради трёх чисел
    # на клиента — мегабайт по сети и восемь секунд на нашем тарифе.
    by_cust = await db.spend_by_customer()

    def _label(via: str) -> tuple:
        if via.startswith("biz"):
            return ("biz", "Приветствие в личке", "приветствие", "бизнес-аккаунт")
        if via == "chat_direct":
            return (via, "Рекламный бот напрямую", "прочее", "открыли самого бота")
        if via.startswith("post_"):
            tag = via[5:]
            return (via, "Рекламный пост" + ("" if tag == "all" else f" · {tag}"),
                    "посты", "")
        if via.startswith("chat_"):
            key = via[5:]
            c = chats.get(key)
            return (via, (c or {}).get("title") or f"Чат {key}", "автоответы",
                    f"{(c or {}).get('replies', 0)} ответов" if c else "чат не в реестре")
        return (via, via, "прочее", "")

    rows, people = {}, []
    for u in users:
        via = str(u.get("invited_via") or "")
        if not via:
            continue
        key, name, kind, note = _label(via)
        r = rows.setdefault(key, {"id": key, "name": name, "kind": kind, "note": note,
                                  "users": 0, "buyers": 0, "orders": 0, "aed": 0})
        r["users"] += 1
        st = by_cust.get(int(u.get("telegram_id") or 0))
        if st:
            r["buyers"] += 1
            r["orders"] += st["n"]
            r["aed"] += st["aed"]
        # Поимённо: «пришло шесть человек» — это ещё не ответ, владелец хочет
        # видеть, кто именно, и провалиться в карточку.
        people.append({
            "telegram_id": u.get("telegram_id"),
            "name": (u.get("name") or "").strip() or "Без имени",
            "username": u.get("username") or "",
            "source": name, "kind": kind, "via": via,
            "at": u.get("invited_at") or "",
            "orders": (st or {}).get("n", 0), "aed": (st or {}).get("aed", 0),
        })

    # Чаты, где бот отвечал, но никто не пришёл, тоже показываем: пустая строка
    # здесь — это и есть ответ про эффективность.
    for key, c in chats.items():
        via = f"chat_{key}"
        if via not in rows:
            rows[via] = {"id": via, "name": c.get("title") or f"Чат {key}",
                         "kind": "автоответы", "note": f"{c.get('replies', 0)} ответов",
                         "users": 0, "buyers": 0, "orders": 0, "aed": 0}
    out = sorted(rows.values(), key=lambda r: (-r["aed"], -r["users"]))
    tot = {"users": sum(r["users"] for r in out), "buyers": sum(r["buyers"] for r in out),
           "orders": sum(r["orders"] for r in out), "aed": sum(r["aed"] for r in out)}

    # Доли и конверсия. Абсолютные числа не отвечают на вопрос «какая рекламка
    # работает»: канал с сотней зевак и канал с десятью покупателями выглядят
    # одинаково, пока не поделишь.
    def _pct(a, b):
        return round(a * 100 / b, 1) if b else 0.0
    for r in out:
        r["share_users"] = _pct(r["users"], tot["users"])
        r["share_aed"]   = _pct(r["aed"],   tot["aed"])
        r["conv"]        = _pct(r["buyers"], r["users"])
        r["avg"]         = round(r["aed"] / r["buyers"]) if r["buyers"] else 0

    # Сводка по видам интеграций: посты против автоответов — это разные
    # договорённости и разные деньги, их и сравнивают в первую очередь.
    kinds = {}
    for r in out:
        k = kinds.setdefault(r["kind"], {"kind": r["kind"], "sources": 0, "users": 0,
                                         "buyers": 0, "orders": 0, "aed": 0})
        k["sources"] += 1
        for f in ("users", "buyers", "orders", "aed"):
            k[f] += r[f]
    for k in kinds.values():
        k["share_aed"] = _pct(k["aed"], tot["aed"])
        k["conv"] = _pct(k["buyers"], k["users"])

    # Сначала кто принёс деньги, потом кто просто зашёл: в длинном списке
    # платящие иначе теряются среди зевак.
    people.sort(key=lambda p: (-p["aed"], -p["orders"], str(p["at"])), reverse=False)

    posts, replies = await _promo_log(people)
    return web.json_response({
        "sources": out,
        "people": people,
        "posts": posts,
        "replies_log": replies,
        "kinds": sorted(kinds.values(), key=lambda k: -k["aed"]),
        "totals": {**tot, "conv": _pct(tot["buyers"], tot["users"])},
        "replies": sum(int(c.get("replies") or 0) for c in chats.values()),
    }, headers=CORS_HEADERS, dumps=lambda o: __import__("json").dumps(o, default=_json_default))


async def _promo_log(people: list) -> tuple:
    """Журнал публикаций и срабатываний, с людьми, привязанными к событию.

    Человека к конкретному событию привязываем по времени: он пришёл по метке
    этого поста (или из этого чата) и позже него, но раньше следующего такого
    же. Точнее телеграм не даёт — в ссылке едет только метка канала, — но для
    вопроса «из какого разговора этот человек» этого достаточно: два ответа в
    одном чате подряд идут редко, а между ними обычно часы."""
    rows = await db.promo_log(limit=400)
    posts = [dict(r) for r in rows if r.get("kind") == "post"]
    replies = [dict(r) for r in rows if r.get("kind") == "reply"]

    def attach(events, via_of, key_of):
        # События идут от свежих к старым, поэтому «следующее такое же» — это
        # предыдущее в списке.
        until, span = {}, []
        for e in events:
            k = key_of(e)
            span.append((via_of(e), str(e.get("at") or ""), until.get(k, ""), e))
            until[k] = str(e.get("at") or "")
            e["people"] = []
        for p in people:
            at = str(p.get("at") or "")
            for via, since, till, e in span:
                if p["via"] == via and at >= since and (not till or at < till):
                    e["people"].append(p)
                    break
        for e in events:
            e["users"] = len(e["people"])
            e["aed"] = sum(x.get("aed") or 0 for x in e["people"])

    attach(posts, lambda e: f"post_{e.get('tag') or 'all'}", lambda e: e.get("tag") or "all")
    attach(replies, lambda e: f"chat_{e.get('chat_key')}", lambda e: e.get("chat_key"))
    return posts, replies


@require_owner
async def handle_promotions(request):
    """Учёт акции: сколько бутылок отдано бесплатно и что они принесли.

    Вопрос здесь один — окупается ли подарок. Поэтому рядом с числом бутылок
    стоит выручка тех самых заказов: сто отданных бутылок при среднем чеке в
    полторы тысячи и при чеке в тысячу — это разные сто бутылок."""
    import config_gift as gift
    from operator_routes import _catalog_by_id
    cat = _catalog_by_id()
    unit = int((cat.get(gift.ITEM_ID) or {}).get("price_full") or 0)   # во что нам обходится

    days = int(request.query.get("days", 30) or 30)
    since = (datetime.now(DUBAI_TZ) - timedelta(days=days)).astimezone(timezone.utc)

    orders = list((await db.get_all_orders()).values())
    rows, by_day = [], {}
    for o in orders:
        if o.get("test") or o.get("status") in ("cancelled", "declined"):
            continue
        gifts = [i for i in (o.get("items") or []) if i.get("gift")]
        if not gifts:
            continue
        ts = str(o.get("confirmed_at") or o.get("timestamp") or "")
        try:
            when = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
        except Exception:
            when = None
        if when and when < since:
            continue
        qty = sum(int(i.get("qty") or 1) for i in gifts)
        day = (when.astimezone(DUBAI_TZ).strftime("%Y-%m-%d") if when else "—")
        d = by_day.setdefault(day, {"day": day, "bottles": 0, "orders": 0, "aed": 0})
        d["bottles"] += qty; d["orders"] += 1; d["aed"] += int(o.get("total") or 0)
        rows.append({"order_id": o.get("order_id"), "day": day, "qty": qty,
                     "aed": int(o.get("total") or 0),
                     "name": o.get("customer_name") or "—",
                     "delivered": o.get("status") == "delivered"})
    rows.sort(key=lambda r: r["day"], reverse=True)
    bottles = sum(r["qty"] for r in rows)
    aed = sum(r["aed"] for r in rows)
    return web.json_response({
        "gift": {"id": gift.ITEM_ID, "min_aed": gift.MIN_AED,
                 "name": (cat.get(gift.ITEM_ID) or {}).get("name", ""),
                 "unit_aed": unit},
        "days": days,
        "totals": {"bottles": bottles, "orders": len(rows), "aed": aed,
                   # Себестоимость подарка считаем по полной цене каталога: это
                   # то, за сколько бутылка иначе была бы продана.
                   "cost_aed": bottles * unit,
                   "avg_aed": round(aed / len(rows)) if rows else 0},
        "by_day": sorted(by_day.values(), key=lambda d: d["day"], reverse=True),
        "orders_list": rows[:50],
    }, headers=CORS_HEADERS, dumps=lambda o: __import__("json").dumps(o, default=_json_default))


@require_owner
async def handle_customer_detail(request):
    """Return single customer profile + recent orders."""
    raw = request.match_info["telegram_id"]
    try:
        tg_id = int(raw)
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)

    user = await db.get_user(tg_id)
    if not user:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)

    orders = [o for o in await db.get_user_orders(tg_id) if not o.get("test")]
    safe_orders = []
    for o in orders[:20]:
        safe_orders.append({
            "order_id":  o.get("order_id", ""),
            "status":    o.get("status", ""),
            "total":     int(o.get("total", 0) or 0),
            "tip":       int(o.get("tip", 0) or 0),
            "items":     o.get("items", []),
            "timestamp": o.get("timestamp", ""),
            "office_id": o.get("office_id", ""),
            "review_score": o.get("review_score"),
            "review_text":  o.get("review_text", ""),
        })

    return web.json_response(
        _serialize_user(user, safe_orders, await db.customer_delivered_stats(tg_id),
                        owner=bool(request.get("is_owner"))),
        headers=CORS_HEADERS,
        dumps=lambda o: __import__("json").dumps(o, default=_json_default),
    )


# ─── notification preferences ────────────────────────────────────────

@require_owner
async def handle_notif_prefs_get(request):
    """Return the saved notif prefs for the authenticated owner."""
    prefs = await db.get_owner_prefs(request["owner_id"])
    return web.json_response(prefs, headers=CORS_HEADERS)


@require_owner
async def handle_notif_prefs_set(request):
    """Replace notif prefs for the authenticated owner. Body shape:
       {"master": bool, "preset": str, "quiet": {enabled,from,to},
        "prefs": {"orders.new": bool, ...}}"""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid json"}, status=400, headers=CORS_HEADERS)
    if not isinstance(body, dict):
        return web.json_response({"error": "expected object"}, status=400, headers=CORS_HEADERS)

    owner_id = request["owner_id"]
    await db.set_owner_prefs(owner_id, body)

    # If user turned OFF quiet mode — delete the quiet message if it exists
    new_quiet = (body.get("quiet") or {}).get("enabled", False)
    if not new_quiet and OWNER_BOT_TOKEN:
        try:
            msg_id = await db.get_quiet_msg_id(owner_id)
            if msg_id:
                await tg_delete(OWNER_BOT_TOKEN, owner_id, msg_id)
                await db.set_quiet_msg_id(owner_id, None)
        except Exception as e:
            log.error(f"[owner-prefs] quiet msg delete failed for {owner_id}: {e}")

    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_owner
async def handle_notifications(request):
    """Return recent notification events for the authenticated owner."""
    owner_id = request["owner_id"]
    since = request.query.get("since", "").strip()
    try:
        limit = min(int(request.query.get("limit", "30")), 100)
    except (ValueError, TypeError):
        limit = 30
    if since:
        items = await db.get_notifications_since(since, owner_id=owner_id, limit=limit)
    else:
        items = await db.get_recent_notifications(owner_id=owner_id, limit=limit)
    return web.json_response(
        {"items": items, "count": len(items),
         "server_time": datetime.now(timezone.utc).isoformat()},
        headers=CORS_HEADERS,
    )


@require_owner
async def handle_notif_test(request):
    """Send a single test message to the requesting owner via @ambar_manage_bot."""
    if not OWNER_BOT_TOKEN:
        return web.json_response({"error": "owner bot not configured"}, status=503, headers=CORS_HEADERS)
    try:
        await tg_send(
            OWNER_BOT_TOKEN, request["owner_id"],
            "🔔 *Тест уведомлений*\n\nЕсли вы видите это сообщение — связь с @ambar\\_manage\\_bot работает.",
            parse_mode="Markdown",
        )
        return web.json_response({"ok": True}, headers=CORS_HEADERS)
    except Exception as e:
        log.error(f"[owner-notif] test send failed: {e}")
        return web.json_response({"error": str(e)}, status=500, headers=CORS_HEADERS)


# ── операторы ────────────────────────────────────────────────────────────────
def _resp_stats(pairs) -> dict:
    """Сколько заказ ждал принятия: confirmed_at − timestamp.

    Только заказы из приложения: ручной заказ оператор сам же и создаёт уже
    принятым, ждать там нечего, и нули размывали бы картину."""
    secs = []
    for _, o in pairs:
        if o.get("source") == "manual":
            continue
        t0, t1 = o.get("timestamp"), o.get("confirmed_at")
        if not t0 or not t1:
            continue
        try:
            a = datetime.fromisoformat(str(t0)).replace(tzinfo=timezone.utc)
            b = datetime.fromisoformat(str(t1)).replace(tzinfo=timezone.utc)
        except (ValueError, TypeError):
            continue
        d = (b - a).total_seconds()
        if 0 <= d < 6 * 3600:
            secs.append(d)
    if not secs:
        return {"avg_sec": 0, "sample": 0, "slow": 0}
    return {"avg_sec": round(sum(secs) / len(secs)),
            "sample": len(secs),
            "slow": sum(1 for s in secs if s > RESP_SLOW_SEC)}


def _tips_by_driver(pairs) -> tuple:
    """(всего чаевых, бутылок, {водитель: сумма}).

    Ставка — в catalog.json у позиции. Чаевые идут тому, кто вёз: у ручного
    заказа водитель записан явно, у заказа из приложения его никто не назначал —
    такие складываются в «без водителя», и владелец делит их сам. С заказа
    «Эмуляцией» чая нет (владелец, 9 дек 2026)."""
    cat = {p.get("id"): p for p in _read_catalog()}
    total = bottles = 0
    by_driver: dict[str, int] = {}
    for _, o in pairs:
        if o.get("crypto_emu"):
            continue
        amount = qty_sum = 0
        for it in (o.get("items") or []):
            rate = int((cat.get(it.get("id")) or {}).get("tip") or 0)
            if rate <= 0:
                continue
            try:
                q = int(it.get("qty") or 0)
            except (TypeError, ValueError):
                q = 0
            if q > 0:
                amount += rate * q
                qty_sum += q
        if not amount:
            continue
        total += amount
        bottles += qty_sum
        who = (o.get("driver") or "").strip() or "—"
        by_driver[who] = by_driver.get(who, 0) + amount
    return total, bottles, by_driver


async def _staff_fresh():
    """Подтянуть перестановку районов перед тем, как считать по людям.

    Служб несколько, а перестановка одна: держать её в памяти процесса значило
    бы, что владелец поменял оператора, а бот об этом узнает при следующем
    перезапуске. Запрос крошечный — пять строк, — поэтому берём его каждый раз.
    """
    try:
        await staff.sync()
    except Exception as e:
        log.warning(f"[staff] перестановка не прочитана: {e}")


@require_owner
async def handle_staff(request):
    """Кто на каком районе — и кого туда можно поставить."""
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


def _TEST_OFFICE() -> dict:
    from config_offices import TEST_OFFICE
    return dict(TEST_OFFICE)


# ── машины водителей ────────────────────────────────────────────────────────
# Владелец, 18 сен 2026: «за каждым водителем закрепить его автомобиль», и
# следом: «надо же уметь и между водителями перезакреплять машины». Машины —
# общим списком (db.cars), у каждой свой водитель или никто.
async def _fleet() -> list:
    """Машины из базы (пусто — сначала перенос из записей водителей)."""
    return await db.cars_fleet()


def _car_view(c: dict, names: set) -> dict:
    """Машина для экрана. Водитель, которого в реестре нет, — всё равно что
    никто: машина свободна."""
    d = str(c.get("driver") or "")
    return {"id": c["_id"], "model": str(c.get("model") or ""), "color": str(c.get("color") or ""),
            "plate": str(c.get("plate") or ""), "driver": d if d in names else "",
            # В ремонте — видно у машины в «Кто на каком районе».
            "repair": bool(c.get("repair"))}


async def _fleet_view() -> tuple:
    """(все машины, машина по водителю). У водителя машина одна; оказалось две
    (перезакрепление оборвалось посередине) — видна последняя закреплённая."""
    # Уехавший — как и тот, кого нет в реестре: машина на экране свободна. В
    # базе она остаётся за ним и вернётся сама, когда он выйдет на работу.
    names = {str(r.get("name") or "") for r in staff.roster_rows()} - set(staff.AWAY)
    raw = sorted(await _fleet(), key=lambda c: str(c.get("at") or ""))
    cars = [_car_view(c, names) for c in raw]
    by = {c["driver"]: c for c in cars if c["driver"]}
    cars.sort(key=lambda c: (c["model"].lower(), db.car_plate_key(c["plate"])))
    return cars, by


async def _staff_payload() -> dict:
    """Штат целиком: районы, операторы, водители и их телефоны. Одним куском,
    потому что его же отдают ручки перестановок и телефонов после своих
    изменений — без второго прохода через охрану."""
    await _staff_fresh()
    moves = await db.staff_map_get()
    cars, car_by = await _fleet_view()
    # Наш телефон на руках у водителя — такая же выданная вещь, как машина.
    gear = {str(r.get("name") or ""): r for r in staff.roster_rows()}
    # Ученики (trainee.py): в реестре водителей их нет, в команде они стоят
    # под наставником — имя, наставник, район.
    try:
        import trainee as _tr
        ученики = await _tr.active()
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[staff] ученики не прочитаны: {e}")
        ученики = []
    return {
        "trainees": ученики,
        "districts": [{"id": d, "code": OFFICE_CODES.get(d, ""),
                       "name": OFFICE_NAMES.get(d, d),
                       "operator": staff.DISTRICT_OPERATOR.get(d, ""),
                       "base": staff.base_operator(d),
                       "moved": bool(moves.get(d)),
                       # Уехавших в команде нет вовсе — ни в районах, ни в
                       # окнах выбора человека, ни в списке телефонов. Серыми
                       # с датой они простояли с 24 по 29 сен 2026 и путали:
                       # «почему указаны те, кто сейчас не работает». Вернулся
                       # (период в «Зарплатах») — появился сам.
                       "drivers": staff.here(staff.DISTRICT_DRIVERS.get(d, [])),
                       "away": {}}
                      for d in OFFICE_IDS],
        # Тест-район — отдельно от районов: без оператора и без перестановок,
        # в нём тест-водители из базы. Операторам и чек-листу он не виден.
        "test_district": {**_TEST_OFFICE(),
                          "drivers": [str(r.get("name") or "") for r in staff.roster_rows()
                                      if r.get("test")]},
        "operators": staff.operator_names(),
        "seniors": [x["name"] for x in staff.SENIOR_OPERATORS],
        # старший в STAR (менеджер, не оператор из расписания) — только имена,
        # «Штрафы/авансы/долги» ставят его отдельной карточкой наверх
        "stars": list(staff.SENIOR_STAR_IDS),
        # Телефоны водителей: кто привязан, кому выдана ссылка (без id).
        "links": [l for l in _links_view(car_by) if not staff.is_away(l["name"])],
        # Машины: все, у кого какая, свободные — перезакрепляют между водителями.
        "cars": cars,
        # Трекер-приложения: у кого ключ выдан и когда была точка.
        "trackers": await _trackers_view(),
        # Водители тоже переставляются: список тем же видом, что и районы, —
        # у кого где стоит и от чего отступили.
        "drivers": [{"name": n,
                     "district": next((d for d in OFFICE_IDS
                                       if n in staff.DISTRICT_DRIVERS.get(d, [])), ""),
                     "base": staff.base_district(n),
                     "moved": next((d for d in OFFICE_IDS
                                    if n in staff.DISTRICT_DRIVERS.get(d, [])), "")
                              != staff.base_district(n),
                     # Машина водителя — видна под именем (18 сен 2026).
                     "car": car_by.get(n),
                     # Наш телефон у него на руках — и его надо вернуть
                     # (владелец, 24 сен 2026).
                     "ours_phone": bool((gear.get(n) or {}).get("ours_phone")),
                     "ours_phone_at": _iso_dt((gear.get(n) or {}).get("ours_phone_at"))}
                    for n in staff.here(staff.driver_names())],
    }


# ── телефоны водителей: заведение, ссылка для входа, отвязка ────────────────
# Водитель живёт в базе (drivers): имя, район, телефон после привязки. Ссылку
# для входа выдаёт только STAR, код одноразовый и живёт неделю; сработал —
# гаснет. Отвязать — одно нажатие. В ответах ни одного telegram id.
CODE_TTL_DAYS = 7
_CODE_ABC = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"        # без похожих букв и цифр
_DRIVER_BOT = {"username": ""}


def _iso_dt(v) -> str:
    try:
        return v.isoformat() if v else ""
    except Exception:                                    # noqa: BLE001
        return str(v or "")


def _code_until(r: dict):
    at = r.get("code_at")
    if not at or not r.get("code") or r.get("telegram_id"):
        return None
    if getattr(at, "tzinfo", None) is None:
        at = at.replace(tzinfo=timezone.utc)
    until = at + timedelta(days=CODE_TTL_DAYS)
    return until if until > datetime.now(timezone.utc) else None


def _links_view(car_by: dict = None) -> list:
    from config_offices import TEST_OFFICE
    car_by = car_by or {}
    out = []
    for r in staff.roster_rows():
        until = _code_until(r)
        # Тест-водитель живёт в тест-районе, чей бы район ни стоял в записи.
        dist = TEST_OFFICE["id"] if r.get("test") else r.get("district", "")
        out.append({"name": r.get("name", ""), "district": dist,
                    "district_code": TEST_OFFICE["code"] if r.get("test")
                                     else OFFICE_CODES.get(dist, ""),
                    "test": bool(r.get("test")),
                    "linked": bool(r.get("telegram_id")),
                    "tg_name": r.get("tg_name", "") or "", "tg_username": r.get("tg_username", "") or "",
                    "linked_at": _iso_dt(r.get("linked_at")) if r.get("telegram_id") else "",
                    "code_active": bool(until), "code_until": _iso_dt(until) if until else "",
                    "car": car_by.get(r.get("name", ""))})
    return out


async def _driver_bot_username() -> str:
    if _DRIVER_BOT["username"]:
        return _DRIVER_BOT["username"]
    u = (os.getenv("DRIVER_BOT_USERNAME") or "").strip().lstrip("@")
    token = os.getenv("DRIVER_BOT_TOKEN", "")
    if not u and token:
        try:
            import aiohttp as _ah
            async with _ah.ClientSession() as sess:
                async with sess.get(f"https://api.telegram.org/bot{token}/getMe", timeout=10) as r:
                    j = await r.json()
                    u = ((j.get("result") or {}).get("username") or "").strip()
        except Exception as e:                           # noqa: BLE001
            log.warning(f"[staff] бот водителя не назвался: {e}")
    _DRIVER_BOT["username"] = u
    return u


def _invite_link(username: str, code: str) -> str:
    return f"https://t.me/{username}?start=drv_{code}" if username else ""


@require_owner
async def handle_drivers_add(request):
    """POST {name, district, test?} — завести водителя. Телефон появится после
    привязки по ссылке. Водитель с таким именем в архиве уехавших — 409 away:
    район его не показал бы, а на его телефоне была бы одна игра (drv_gone).
    Сначала «Вернулся» в архиве: кто стоял на районе, появится там сам."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = re.sub(r"\s+", " ", str(body.get("name") or "")).strip()[:40]
    district = str(body.get("district") or "").strip()
    if len(name) < 2:
        return web.json_response({"error": "bad_name"}, status=400, headers=CORS_HEADERS)
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)
    import finance_routes as fin
    if not body.get("test") and (уехал := await fin.away_today(name)):
        return web.json_response({"error": "away", "gone": уехал["gone"]}, status=409, headers=CORS_HEADERS)
    await db.driver_add(name, district, request.get("owner_id") or 0, bool(body.get("test")))
    await staff.sync(force=True)
    log.info(f"[staff] заведён водитель {name} · {OFFICE_CODES.get(district)} ({request.get('owner_id')})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


def _car_fields(body: dict) -> dict:
    clean = lambda v, n: re.sub(r"\s+", " ", str(v or "")).strip()[:n]
    return {"model": clean(body.get("model"), 40), "color": clean(body.get("color"), 24),
            "plate": clean(body.get("plate"), 16)}


def _roster_names() -> set:
    return {str(r.get("name") or "") for r in staff.roster_rows()}


async def _cars_body(request):
    """Тело запроса ручек машин; заодно свежий реестр водителей."""
    await _staff_fresh()
    try:
        return await request.json()
    except Exception:
        return None


async def _car_assign(cid: str, driver: str, mode: str = "take", expect: str | None = None, by: int = 0) -> str:
    """Закрепить машину cid за водителем driver ("" — снять, машина свободна).
    Машина была у другого: mode "swap" — тот садится на прежнюю машину
    driver, "take" — остаётся без машины. Прежняя машина driver, если её
    никому не отдали, — в свободные. expect — у кого машина, как её видел
    экран: разошлось — "changed", ничего не меняем. Пусто — получилось."""
    names = _roster_names()
    cars = await _fleet()
    x = next((c for c in cars if c["_id"] == cid), None)
    if not x:
        return "unknown_car"
    if driver and driver not in names:
        return "unknown_driver"
    raw = str(x.get("driver") or "")
    # Кто держит машину — тем же правилом, что и экран (_fleet_view): уехавший
    # водитель машину не держит, она свободна. До 4 окт 2026 здесь считали по
    # всему реестру, с уехавшими: экран показывал машину Фаредуна свободной, а
    # закрепить её за Диловаром не давало — «список обновлён» на каждое нажатие.
    holder = raw if raw in names and not staff.is_away(raw) else ""
    if expect is not None and str(expect or "") != holder:
        return "changed"
    if holder == driver:
        return ""
    if not await db.car_set_driver(cid, driver, by, expect=raw):
        return "changed"
    if driver:
        # Прежняя машина driver (бывает и не одна, если прошлый раз оборвался):
        # тому, у кого забрали, — при обмене; иначе — в свободные.
        give = holder if (mode == "swap" and holder) else ""
        for y in cars:
            if y["_id"] != cid and str(y.get("driver") or "") == driver:
                await db.car_set_driver(y["_id"], give, by)
                give = ""                               # вторая лишняя — в свободные
    return ""


def _car_err(code: str, status: int = 409, **kw):
    return web.json_response({"error": code, **kw}, status=status, headers=CORS_HEADERS)


def _repair_view(r: dict, now) -> dict:
    out_at, back_at = _bizday.parse_ts(r.get("out_at")), _bizday.parse_ts(r.get("back_at"))
    конец = back_at or now
    return {"id": str(r.get("_id") or ""), "car_id": str(r.get("car_id") or ""),
            "plate": r.get("plate") or "", "model": r.get("model") or "", "color": r.get("color") or "",
            "driver": r.get("driver") or "", "note": r.get("note") or "",
            "out_at": _iso_dt(out_at) if out_at else "", "out_by": r.get("out_by") or "",
            "out_km": int(r.get("out_km") or 0), "out_photo": str(r.get("out_reading") or ""),
            "back_at": _iso_dt(back_at) if back_at else "", "back_by": r.get("back_by") or "",
            "back_km": int(r.get("back_km") or 0), "back_photo": str(r.get("back_reading") or ""),
            # Сколько простояла: полные сутки, а в день сдачи — «меньше дня».
            "days": max(0, (конец - out_at).days) if out_at else 0,
            "service_km": (int(r.get("back_km") or 0) - int(r.get("out_km") or 0))
                          if r.get("back_km") and r.get("out_km") else None}


@require_owner
async def handle_cars_repairs(request):
    """GET /api/owner/cars/repairs — ремонты: что в сервисе сейчас, история и
    машины, которые можно сдать (владелец, 1 окт 2026: «добавь старшему и
    сделай ему инструмент для контроля»)."""
    await _staff_fresh()
    now = datetime.now(timezone.utc)
    rows = [_repair_view(r, now) for r in await db.car_repairs_list(300)]
    cars = await db.cars_all()
    люди = {d["name"]: d for d in staff.drivers()}
    сейчас = []
    for c in cars:
        if not c.get("repair"):
            continue
        cid = str(c.get("_id") or "")
        r = next((x for x in rows if x["car_id"] == cid and not x["back_at"]), None)
        if not r:                                    # отметка есть, записи нет — собираем из отметки
            rp = c.get("repair") or {}
            at = _bizday.parse_ts(rp.get("at"))
            r = {"id": "", "car_id": cid, "plate": c.get("plate") or "", "model": c.get("model") or "",
                 "color": c.get("color") or "", "driver": c.get("driver") or "", "note": rp.get("note") or "",
                 "out_at": _iso_dt(at) if at else "", "out_by": rp.get("by") or "", "out_km": int(rp.get("km") or 0),
                 "out_photo": "", "back_at": "", "back_by": "", "back_km": 0, "back_photo": "",
                 "days": max(0, (now - at).days) if at else 0, "service_km": None}
        r["district"] = (люди.get(c.get("driver") or "") or {}).get("district_code") or ""
        сейчас.append(r)
    сейчас.sort(key=lambda r: r["out_at"])
    история = [r for r in rows if r["back_at"]]
    return web.json_response({
        "now": сейчас, "history": история[:60],
        "cars": [{"id": str(c.get("_id") or ""), "plate": c.get("plate") or "", "model": c.get("model") or "",
                  "color": c.get("color") or "", "driver": c.get("driver") or "",
                  "district": (люди.get(c.get("driver") or "") or {}).get("district_code") or ""}
                 for c in sorted(cars, key=lambda c: str(c.get("plate") or "")) if not c.get("repair")],
        "totals": {"now": len(сейчас), "done": len(история),
                   "days": sum(r["days"] for r in история) + sum(r["days"] for r in сейчас)}},
        headers=CORS_HEADERS, dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_cars_repair(request):
    """POST /api/owner/cars/repair {car_id, back?, km?, note?, as?} — старший
    сдаёт машину в ремонт или забирает из него. Снимка не требуем: старший
    чаще не у машины. Пробег — по желанию; меньше прошлого показания этой
    машины — переспрос, как у водителя (car_intake.ASK)."""
    import car_intake as ci
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    cid, back = str(body.get("car_id") or "").strip(), bool(body.get("back"))
    car = next((c for c in await db.cars_all() if str(c.get("_id")) == cid), None)
    if not car:
        return web.json_response({"error": "no_car"}, status=404, headers=CORS_HEADERS)
    if bool(car.get("repair")) != back:
        return web.json_response({"error": "not_in_repair" if back else "in_repair"},
                                 status=409, headers=CORS_HEADERS)
    кто = str(body.get("as") or "").strip()[:60] or _owner_name(request)
    note = " ".join(str(body.get("note") or "").split())[:200]
    km = 0
    if str(body.get("km") or "").strip():
        last = await db.car_intake_last(cid)
        km, беда = ci.check_km(body.get("km"), last)
        if беда in ci.ASK and body.get("confirm"):
            беда = ""
        if беда:
            return web.json_response({"error": беда, "last_km": int((last or {}).get("km") or 0)},
                                     status=400, headers=CORS_HEADERS)
    iid = ""
    if km:
        # Пробег, вписанный старшим, — такое же показание журнала, только без снимка.
        iid = await db.car_reading_add(кто, {
            "car_id": cid, "plate": car.get("plate") or "", "model": car.get("model") or "",
            "color": car.get("color") or "", "km": km, "photo": False, "thumb": "",
            "why": "repair_back" if back else "repair", "day": ci.today(), "note": note, "by_senior": True})
    if back:
        await db.car_repair_set(cid, None)
        await db.car_repair_close(cid, {"back_by": кто, "back_km": km, "back_reading": iid})
    else:
        await db.car_repair_set(cid, {"at": datetime.now(timezone.utc).isoformat(), "by": кто, "km": km, "note": note})
        await db.car_repair_open({"car_id": cid, "plate": car.get("plate") or "", "model": car.get("model") or "",
                                  "color": car.get("color") or "", "driver": car.get("driver") or "", "out_by": кто,
                                  "out_km": km, "out_reading": iid, "note": note, "back_at": None})
    log.info(f"[car] {кто}: {car.get('plate')} — {'забрана из ремонта' if back else 'сдана в ремонт'}"
             + (f" · {km} км" if km else ""))
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_owner
async def handle_cars_assign(request):
    """POST {car, driver, mode, expect} — закрепить машину за водителем, забрать
    у другого или поменяться машинами (mode swap|take); driver пустой — снять
    машину, она уходит в свободные. Отвечает штатом целиком."""
    body = await _cars_body(request)
    if body is None:
        return _car_err("invalid_json", 400)
    cid, driver = str(body.get("car") or ""), str(body.get("driver") or "").strip()
    mode = "swap" if body.get("mode") == "swap" else "take"
    expect = body.get("expect")
    err = await _car_assign(cid, driver, mode, None if expect is None else str(expect),
                            request.get("owner_id") or 0)
    if err:
        return web.json_response({"error": err, "staff": await _staff_payload()},
                                 status=404 if err.startswith("unknown") else 409, headers=CORS_HEADERS)
    log.info(f"[staff] машина {cid} → {driver or 'свободна'} ({mode}) ({request.get('owner_id')})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_cars_save(request):
    """POST {id?, model, color, plate, driver?} — новая машина (без id) или
    правка данных машины. Новая с driver — сразу за ним; его прежняя — в
    свободные. Номер уже есть у другой машины — 409 dup_plate."""
    body = await _cars_body(request)
    if body is None:
        return _car_err("invalid_json", 400)
    f = _car_fields(body)
    if not (f["model"] or f["plate"]):
        return _car_err("empty", 400)
    cid, driver = str(body.get("id") or ""), str(body.get("driver") or "").strip()
    cars = await _fleet()
    if cid and not any(c["_id"] == cid for c in cars):
        return _car_err("unknown_car", 404)
    if driver and driver not in _roster_names():
        return _car_err("unknown_driver", 404)
    key = db.car_plate_key(f["plate"])
    same = next((c for c in cars if key and c["_id"] != cid and db.car_plate_key(c.get("plate")) == key), None)
    if same:
        names = _roster_names()
        return _car_err("dup_plate", car=_car_view(same, names))
    by = request.get("owner_id") or 0
    if cid:
        await db.car_update(cid, f["model"], f["color"], f["plate"], by)
    else:
        cid = await db.car_add(f["model"], f["color"], f["plate"], by)
        if driver:
            await _car_assign(cid, driver, "take", None, by)
    log.info(f"[staff] машина {cid}: {f}" + (f" → {driver}" if driver else "") + f" ({by})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_cars_delete(request):
    """POST {id} — убрать машину из списка (продали, завели по ошибке). Если
    была за водителем — он остаётся без машины."""
    body = await _cars_body(request)
    if body is None:
        return _car_err("invalid_json", 400)
    cid = str(body.get("id") or "")
    if not await db.car_delete(cid):
        return _car_err("unknown_car", 404)
    log.info(f"[staff] машина {cid} удалена из списка ({request.get('owner_id')})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_drivers_car(request):
    """POST {name, model, color, plate} — так машину правил STAR, открытый до
    общего списка машин (18 сен 2026). Поля пустые — машину снять (она
    уходит в свободные); у водителя есть машина — правим её; номер уже в
    списке — эту машину закрепляем за ним; иначе — новая машина за ним."""
    body = await _cars_body(request)
    if body is None:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()
    names = _roster_names()
    if name not in names:
        return web.json_response({"error": "unknown_driver"}, status=404, headers=CORS_HEADERS)
    f, by = _car_fields(body), request.get("owner_id") or 0
    cars = await _fleet()
    mine = [c for c in cars if str(c.get("driver") or "") == name]
    key = db.car_plate_key(f["plate"])
    same = next((c for c in cars if key and db.car_plate_key(c.get("plate")) == key), None)
    if not any(f.values()):
        for c in mine:
            await _car_assign(c["_id"], "", by=by)
    elif same:
        await db.car_update(same["_id"], f["model"], f["color"], f["plate"], by)
        await _car_assign(same["_id"], name, "take", None, by)
    elif mine:
        await db.car_update(mine[-1]["_id"], f["model"], f["color"], f["plate"], by)
    else:
        cid = await db.car_add(f["model"], f["color"], f["plate"], by)
        await _car_assign(cid, name, "take", None, by)
    log.info(f"[staff] машина {name}: {f if any(f.values()) else 'снята'} ({by})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_drivers_code(request):
    """POST {name, force?} — выдать ссылку для входа. Привязанному — только с
    force: это смена телефона, старый теряет доступ сразу."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()
    row = next((r for r in staff.roster_rows() if r.get("name") == name), None)
    if not row:
        return web.json_response({"error": "unknown_driver"}, status=404, headers=CORS_HEADERS)
    if row.get("telegram_id") and not body.get("force"):
        return web.json_response({"error": "linked"}, status=409, headers=CORS_HEADERS)
    code = "".join(secrets.choice(_CODE_ABC) for _ in range(8))
    await db.set_driver_code(name, code, request.get("owner_id") or 0)
    await staff.sync(force=True)
    if row.get("telegram_id"):
        drv_gone.wake()                      # прежний телефон — чистим сразу
    until = datetime.now(timezone.utc) + timedelta(days=CODE_TTL_DAYS)
    link = _invite_link(await _driver_bot_username(), code)
    log.info(f"[staff] ссылка для входа: {name} ({request.get('owner_id')})")
    return web.json_response({"ok": True, "name": name, "code": code, "link": link,
                              "until": until.isoformat()}, headers=CORS_HEADERS)


# ── трекер-приложение на телефоне (15 сен 2026) ─────────────────────────────
# Телеграм в фоне точек не шлёт. Traccar Client / OwnTracks — шлют сами, по
# личному ключу, на /api/track (track_routes). Ключ выдаёт STAR — водителю или
# старшему; текст с настройками уходит человеку в телеграм из панели.
TRACK_HOST = (os.getenv("AMBAR_TRACK_HOST") or "ambar-delivery.com").strip()


def _track_url() -> str:
    return f"https://{TRACK_HOST}/api/track"


def _track_text(name: str, token: str, url: str) -> str:
    return (f"Трекер геопозиции AMBAR — {name}\n\n"
            "1. Установите бесплатное приложение Traccar Client: Android — Play Market, iPhone — App Store.\n"
            "2. В его настройках впишите:\n"
            f"   Device identifier (Идентификатор устройства): {token}\n"
            f"   Server URL (Адрес сервера): {url}\n"
            "   Frequency (Частота): 30\n"
            "   Distance (Расстояние): 0, Angle (Угол): 0\n"
            "   Accuracy (Точность): High (Высокая)\n"
            "3. Включите переключатель Service status (Служба) вверху.\n"
            "4. Разрешения: Android — местоположение «Разрешить в любом режиме» и «Точное», батарея — «Без ограничений». "
            "iPhone — геопозиция «Всегда» и «Точная геопозиция».\n"
            "5. Приложение не закрывайте свайпом — просто сверните. Оно работает само.")


async def _trackers_view() -> dict:
    """Имя → {issued, last_at, batt}: у кого ключ выдан и когда была точка."""
    out = {}
    try:
        for key, t in (await db.trackers_all()).items():
            name = key[len(geo_watch.SENIOR_PREFIX):] if key.startswith(geo_watch.SENIOR_PREFIX) else key
            if staff.is_away(name):
                continue                     # уехавшего в команде нет — и его трекера тоже
            out[name] = {"issued": True, "last_at": _iso_dt(t.get("last_at")) if t.get("last_at") else "",
                         "batt": t.get("batt")}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[staff] трекеры не прочитаны: {e}")
    return out


@require_owner
async def handle_drivers_tracker(request):
    """POST {name, revoke?} — ключ трекер-приложения для водителя или старшего
    STAR: существующий или новый, с адресом и текстом настройки."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()
    if name in staff.SENIOR_STAR_IDS:
        key, label = geo_watch.SENIOR_PREFIX + name, f"{name} (STAR)"
    elif next((r for r in staff.roster_rows() if r.get("name") == name), None):
        key, label = name, name
    else:
        return web.json_response({"error": "unknown_driver"}, status=404, headers=CORS_HEADERS)
    if body.get("revoke"):
        await db.tracker_revoke(key)
        log.info(f"[staff] ключ трекера снят: {name} ({request.get('owner_id')})")
        return web.json_response({"ok": True, "revoked": True, "name": name}, headers=CORS_HEADERS)
    token = await db.tracker_issue(key, label, request.get("owner_id") or 0)
    if not token:
        return web.json_response({"error": "db"}, status=503, headers=CORS_HEADERS)
    url = _track_url()
    log.info(f"[staff] ключ трекера выдан: {name} ({request.get('owner_id')})")
    return web.json_response({"ok": True, "name": name, "id": token, "url": url,
                              "text": _track_text(name, token, url)}, headers=CORS_HEADERS)


@require_owner
async def handle_drivers_unlink(request):
    """POST {name} — отвязать телефон. Запись, история и деньги остаются, а с
    телефона уходит всё, что о них говорило (drv_gone.py)."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()
    if not next((r for r in staff.roster_rows() if r.get("name") == name), None):
        return web.json_response({"error": "unknown_driver"}, status=404, headers=CORS_HEADERS)
    await db.unlink_driver(name)
    await db.tracker_revoke(name)            # приложение-трекер дальше шлёт точки в никуда
    await staff.sync(force=True)
    drv_gone.wake()
    log.info(f"[staff] телефон отвязан: {name} ({request.get('owner_id')})")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_staff_set(request):
    """Переставить оператора на район. Пусто — вернуть того, кто в расписании."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = (body.get("district") or "").strip()
    if district not in OFFICE_IDS:
        return web.json_response({"error": "unknown_district"}, status=400, headers=CORS_HEADERS)

    # Водителя двигаем в другую сторону: у района операторов один, а водителей
    # несколько, и запись «этот теперь здесь» сама убирает его с прошлого.
    drv = (body.get("driver") or "").strip()
    if drv:
        if drv not in staff.driver_names():
            return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
        await db.driver_map_set(drv, district if district != staff.base_district(drv) else "")
        await _staff_fresh()
        log.info(f"[staff] водитель {drv} → {OFFICE_CODES.get(district)}")
        return web.json_response(await _staff_payload(), headers=CORS_HEADERS)

    name = (body.get("operator") or "").strip()
    if name and name not in staff.operator_names():
        return web.json_response({"error": "unknown_operator"}, status=400, headers=CORS_HEADERS)
    # Пустое имя — это не «район без оператора», а «вернуть как в расписании»:
    # район без ответственного означает, что заказ оттуда некому вести.
    await db.staff_map_set(district, name if name != staff.base_operator(district) else "")
    await _staff_fresh()
    log.info(f"[staff] {OFFICE_CODES.get(district)} → {name or staff.base_operator(district)}")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


def _car_row(r: dict) -> dict:
    """Строка журнала пробега для экрана: без байтов снимка и без координат."""
    return {"id": str(r.get("_id") or ""), "at": _iso_dt(r.get("at")) if r.get("at") else "",
            "day": str(r.get("day") or "") or (_bizday.day_of(r.get("at")) or ""),
            "driver": r.get("driver") or "", "km": int(r.get("km") or 0),
            "why": r.get("why") or ("new" if r.get("since") else ""),
            "skipped": bool(r.get("skipped")), "note": r.get("note") or "",
            "by": r.get("skip_by") or "", "void": bool(r.get("void")),
            "photo": bool(r.get("photo")), "thumb": r.get("thumb") or "",
            "car_id": str(r.get("car_id") or ""), "plate": r.get("plate") or ""}


@require_owner
async def handle_car_intakes(request):
    """GET /api/owner/car-intakes[?month=YYYY-MM] — журнал пробега по машинам.

    На машину: кто за ней сейчас, последнее показание, ждём ли новое и почему,
    и все показания месяца с разницей против предыдущего (по этой же машине,
    чьё бы оно ни было). Ждут — видно здесь, а не по звонку «меня не пускает»."""
    import car_intake as ci
    await _staff_fresh()
    сегодня = ci.today()
    month = str(request.query.get("month") or "")[:7]
    if not re.fullmatch(r"\d{4}-\d{2}", month):
        month = сегодня[:7]
    все = [r for r in await db.car_intakes_list(5000)]
    все.sort(key=lambda r: str(_iso_dt(r.get("at")) if r.get("at") else ""))
    люди = {d["name"]: d for d in staff.drivers()}
    cars, занято = [], set()
    for c in sorted(await db.cars_all(), key=lambda c: (not c.get("driver"), str(c.get("plate") or ""))):
        cid, водитель = str(c.get("_id") or ""), c.get("driver") or ""
        занято.add(водитель)
        rows, было = [], None
        for r in все:
            if str(r.get("car_id") or "") != cid:
                continue
            row = _car_row(r)
            if row["km"] and not row["void"]:
                if было:
                    row["diff"] = row["km"] - было["km"]
                    row["prev_day"], row["prev_driver"] = было["day"], было["driver"]
                было = row
            if row["day"][:7] == month:
                rows.append(row)
        ждём = {"need": False, "why": ""}
        if водитель in люди and month == сегодня[:7]:
            st = await ci.state({"name": водитель})
            ждём = {"need": st["need"], "why": st["why"]}
        cars.append({"id": cid, "model": c.get("model") or "", "color": c.get("color") or "",
                     "plate": c.get("plate") or "", "driver": водитель,
                     "away": bool(водитель) and водитель not in люди,
                     "district": (люди.get(водитель) or {}).get("district_code") or "",
                     "km": (было or {}).get("km") or 0, "km_day": (было or {}).get("day") or "",
                     # В ремонте: с какого момента, кто сдал и что с машиной.
                     "repair": ({"at": str((c.get("repair") or {}).get("at") or ""),
                                 "by": (c.get("repair") or {}).get("by") or "",
                                 "note": (c.get("repair") or {}).get("note") or ""} if c.get("repair") else None),
                     **ждём, "rows": rows[::-1]})
    months = sorted({_car_row(r)["day"][:7] for r in все} | {сегодня[:7]}, reverse=True)
    return web.json_response({
        "month": month, "months": [m for m in months if m], "today": сегодня,
        "live": сегодня >= ci.MONTHLY_FROM, "from_day": ci.MONTHLY_FROM, "cars": cars,
        "nocar": [{"driver": n, "district": d.get("district_code") or ""}
                  for n, d in люди.items() if n not in занято and not d.get("test")]},
        headers=CORS_HEADERS, dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_car_intake_photo(request):
    """GET /api/owner/car-intakes/photo?id= — снимок одометра."""
    img = await db.car_intake_photo(str(request.query.get("id") or ""))
    if not img:
        return web.json_response({"error": "no_photo"}, status=404, headers=CORS_HEADERS)
    ctype = "image/png" if img[:2] == b"\x89P" else "image/jpeg"
    return web.Response(body=img, content_type=ctype,
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=3600"})


def _owner_name(request) -> str:
    return (request.get("owner_user") or {}).get("first_name", "") or "владелец"


@require_owner
async def handle_car_intake_skip(request):
    """POST /api/owner/car-intakes/skip {driver, note} — пропустить показание.

    Машина в ремонте, одометр не читается — без этой кнопки одна машина
    останавливает смену целого района, а это дороже любого пробега. Строка в
    журнале всё равно заводится: «пропустили и почему» — такой же факт."""
    import car_intake as ci
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = (body.get("driver") or "").strip()
    if name not in staff.driver_names():
        return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
    await _staff_fresh()
    st = await ci.state({"name": name})
    if not st["need"]:
        return web.json_response({"error": "already" if st["done"] else "not_needed"},
                                 status=409, headers=CORS_HEADERS)
    car = st["car"] or {}
    await db.car_reading_add(name, {
        "car_id": str(car.get("_id") or ""), "plate": car.get("plate") or "",
        "model": car.get("model") or "", "skipped": True, "skip_by": _owner_name(request),
        "note": str(body.get("note") or "")[:200], "why": st["why"], "day": ci.today(),
        "since": st["since"]})
    log.info(f"[car] показание пропущено: {name} · {st['why']}")
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_owner
async def handle_car_intake_void(request):
    """POST /api/owner/car-intakes/void {id} — «переснять»: показание гасится
    (в журнале остаётся зачёркнутым), и водитель снимает заново перед сменой."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    if not await db.car_reading_void(str(body.get("id") or ""), _owner_name(request)):
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_owner
async def handle_staff_gear(request):
    """Наш телефон у водителя. body: {driver, phone: bool}

    Владелец, 24 сен 2026: «отметь у Муина, что у него наш телефон, он его
    должен вернуть». Отметка стоит в реестре и видна там же, где команда."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = (body.get("driver") or "").strip()
    if name not in staff.driver_names():
        return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
    on = bool(body.get("phone"))
    if not await db.driver_gear_set(name, on, request.get("owner_id") or 0):
        return web.json_response({"error": "not_in_roster"}, status=409, headers=CORS_HEADERS)
    # Реестр в памяти обновляем силой: у обычного sync() есть выдержка в пару
    # секунд, и ответ вернулся бы с прежней отметкой.
    await staff.sync(force=True)
    if not on:
        # Аппарат, который числился за ним в «Районах», тоже свободен.
        try:
            import hub_ops
            await hub_ops.phone_flag_off(name, _owner_name(request), request.get("owner_id") or 0)
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[staff] аппарат {name} в «Районах» не освобождён: {e}")
    log.info(f"[staff] {name}: наш телефон " + ("на руках" if on else "вернул"))
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_staff_reset(request):
    """Снять все перестановки разом — вернуть расписание как в коде.

    Перестановки живут неделями и накапливаются: к концу месяца никто уже не
    помнит, что где отступило от расписания. Одна кнопка возвращает всё."""
    await db.staff_map_clear()
    await db.driver_map_clear()
    await _staff_fresh()
    log.info("[staff] перестановки сняты — расписание как в коде")
    return web.json_response(await _staff_payload(), headers=CORS_HEADERS)


@require_owner
async def handle_operators(request):
    """GET /api/owner/operators?period=&day_offset= — статистика по людям.

    Разнесение описано в config_staff: реакция — тому, чьё устройство приняло
    заказ (это только старший оператор, у остальных нет входа в бот), всё
    остальное — району и, значит, его оператору и водителям."""
    period = request.query.get("period", "today")
    if period not in VALID_PERIODS:
        period = "today"
    try:
        day_offset = max(0, min(365, int(request.query.get("day_offset", "0") or 0)))
    except ValueError:
        day_offset = 0

    await _staff_fresh()
    all_orders = await db.get_all_orders()
    ref = (_now_dubai() - timedelta(days=day_offset)) if day_offset else None
    start, end, _ps, _pe = _period_window(period, ref)
    curr     = _orders_in_window(all_orders, start, end)        # доставленные
    curr_all = _all_orders_in_window(all_orders, start, end)    # любой статус

    out = []
    for op in staff.operators():
        if op["senior"]:
            # Старший: его заказы — те, что он принял в боте или создал в POS.
            tg = op["telegram_id"]
            mine = lambda ps: [(dt, o) for dt, o in ps
                               if o.get("operator_id") == tg or o.get("created_by") == tg]
            scope = "все районы"
        else:
            ds = set(op["districts"])
            mine = lambda ps, ds=ds: [(dt, o) for dt, o in ps
                                      if (o.get("office_id") or "") in ds]
            scope = " · ".join(OFFICE_CODES.get(d, "") for d in op["districts"])

        dl, alls = mine(curr), mine(curr_all)
        deliv = _delivery_stats(dl)
        revs = [int(o["review_score"]) for _, o in dl if o.get("review_score")]
        tips_total, tips_bottles, tips_by = _tips_by_driver(dl)
        resp = _resp_stats(alls) if op["senior"] else {"avg_sec": 0, "sample": 0, "slow": 0}
        # Тот же человек может и возить: старший оператор в своём районе ездит
        # как обычный водитель. Эти чаевые уже посчитаны району — здесь они
        # показаны отдельно, как его личный заработок, а не второй раз кассе.
        _own = [(dt, o) for dt, o in curr if (o.get("driver") or "").strip() == op["name"]]
        own_tips, own_bottles, _ = _tips_by_driver(_own)

        # Разбивка по районам — у старшего показывает, где он сегодня работал.
        by_district = []
        for d in op["districts"]:
            _d = [o for _, o in dl if (o.get("office_id") or "") == d]
            if not _d and not op["senior"]:
                by_district.append({"id": d, "code": OFFICE_CODES.get(d, ""),
                                    "name": OFFICE_NAMES.get(d, d), "orders": 0, "aed": 0})
                continue
            if not _d:
                continue
            by_district.append({
                "id": d, "code": OFFICE_CODES.get(d, ""), "name": OFFICE_NAMES.get(d, d),
                "orders": len(_d), "aed": sum(int(x.get("total") or 0) for x in _d
                                              if not x.get("crypto_emu"))})

        out.append({
            "id": op["id"], "name": op["name"], "senior": op["senior"],
            "telegram_id": op["telegram_id"], "scope": scope,
            "districts": [{"id": d, "code": OFFICE_CODES.get(d, ""),
                           "name": OFFICE_NAMES.get(d, d)} for d in op["districts"]],
            "orders": len(alls), "delivered": len(dl),
            "aed": sum(int(o.get("total") or 0) for _, o in dl if not o.get("crypto_emu")),
            "manual": sum(1 for _, o in alls if o.get("source") == "manual"),
            "cancelled": sum(1 for _, o in alls
                             if o.get("status") in ("declined", "cancelled")),
            "resp_sec": resp["avg_sec"], "resp_sample": resp["sample"],
            "resp_slow": resp["slow"],
            "avg_min": deliv["avg_min"], "avg_sample": deliv["sample"],
            "late": deliv["late_count"], "late_pct": deliv["late_pct"],
            "rating": round(sum(revs) / len(revs), 2) if revs else 0,
            "rating_count": len(revs),
            # Чаевые старшему не начисляются: бутылки возят водители районов.
            "upsell": sum(int((o.get("upsell") or {}).get("bonus") or 0) for _, o in dl),
            "tips": 0 if op["senior"] else tips_total,
            "tips_bottles": 0 if op["senior"] else tips_bottles,
            "tips_by_driver": [] if op["senior"] else sorted(
                ({"name": k, "aed": v} for k, v in tips_by.items()),
                key=lambda x: -x["aed"]),
            "own_tips": own_tips, "own_bottles": own_bottles,
            "drives": bool(_own) or op["name"] in {d for s in staff.DISTRICT_STAFF
                                                   for d in s["drivers"]},
            "by_district": by_district,
        })

    # Водители. Их имя стоит в заказе только у телефонных: онлайн-заказу водителя
    # никто не назначает, поэтому у водителя видно ровно ту часть работы, которую
    # он забрал через POS. Врать про остальное нельзя — так и подписано.
    drv_home = {}
    for st_ in staff.DISTRICT_STAFF:
        for name in st_["drivers"]:
            drv_home.setdefault(name, []).append(st_["district"])
    seen_drv = {n: {"name": n, "districts": d, "known": True}
                for n, d in drv_home.items()}
    for _dt, o in curr_all:
        n = (o.get("driver") or "").strip()
        if n and n not in seen_drv:
            seen_drv[n] = {"name": n, "districts": [], "known": False}

    drivers = []
    for n, info in seen_drv.items():
        mine = lambda ps, n=n: [(dt, o) for dt, o in ps
                                if (o.get("driver") or "").strip() == n]
        dl, alls = mine(curr), mine(curr_all)
        dv = _delivery_stats(dl)
        revs = [int(o["review_score"]) for _, o in dl if o.get("review_score")]
        tips, bottles, _ = _tips_by_driver(dl)
        upsell = sum(int((o.get("upsell") or {}).get("bonus") or 0) for _, o in dl)
        drivers.append({
            "id": staff._slug(n), "name": n, "known": info["known"],
            # Бонус за допродажу: 5% от добавленного в пути (по доставленным).
            "upsell": upsell,
            "districts": [{"id": d, "code": OFFICE_CODES.get(d, ""),
                           "name": OFFICE_NAMES.get(d, d)} for d in info["districts"]],
            "operator": staff.DISTRICT_OPERATOR.get(
                info["districts"][0], "") if info["districts"] else "",
            "orders": len(alls), "delivered": len(dl),
            "aed": sum(int(o.get("total") or 0) for _, o in dl if not o.get("crypto_emu")),
            "cancelled": sum(1 for _, o in alls
                             if o.get("status") in ("declined", "cancelled")),
            "avg_min": dv["avg_min"], "avg_sample": dv["sample"],
            "late": dv["late_count"], "late_pct": dv["late_pct"],
            "rating": round(sum(revs) / len(revs), 2) if revs else 0,
            "rating_count": len(revs),
            "tips": tips, "tips_bottles": bottles,
        })
    # Замок сторожа геопозиции: вход в приложение закрыт, пока старший не
    # откроет. Старший смотрит на людей здесь — здесь и открывает.
    try:
        locks = {x["name"]: x for x in await db.geo_locks_all()}
        for d in drivers:
            lk = locks.get(d["name"])
            d["geo_locked"] = (_geo_dt(lk["locked_at"]).isoformat()
                               if lk and _geo_dt(lk["locked_at"]) else "")
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[team] замки не прочитаны: {e}")
    # Флажок с проверки бутылок: у этого водителя за месяц находили бутылки не
    # из реестра. Старший смотрит на людей здесь, значит и знать он должен
    # здесь — а не только внутри раздела проверок.
    try:
        checks = await db.qr_checks(30)
        bad = {}
        for c in checks:
            n = (c.get("driver") or "").strip()
            if n and c.get("bad"):
                b = bad.setdefault(n, {"bad": 0, "at": ""})
                b["bad"] += c.get("bad", 0)
                b["at"] = b["at"] or str(c.get("at") or "")
        for d in drivers:
            f = bad.get(d["name"])
            d["qr_bad"] = f["bad"] if f else 0
            d["qr_bad_at"] = f["at"] if f else ""
    except Exception as e:
        log.warning(f"[people] флажки проверок: {e}")
    drivers.sort(key=lambda d: (-d["aed"], d["name"]))

    # Общие устройства считаем отдельно: планшет — это не человек, статистику
    # по нему дублировать не надо, но и «чужим» он не является.
    # Всё, что не человек и не известное устройство, — повод разобраться.
    known = set(staff.SENIOR_IDS)
    devices: dict[int, dict] = {}
    unknown: dict[int, dict] = {}
    for _dt, o in curr_all:
        for key in ("operator_id", "created_by"):
            v = o.get(key)
            if not isinstance(v, int) or v in known:
                continue
            dev = staff.DEVICE_BY_TG.get(v)
            bucket = devices if dev else unknown
            e = bucket.setdefault(v, {"telegram_id": v, "accepted": 0, "created": 0,
                                      "name": (dev or {}).get("name", ""),
                                      "username": (dev or {}).get("username", "")})
            e["accepted" if key == "operator_id" else "created"] += 1
    for v, e in devices.items():
        _d = [o for _dt, o in curr_all if o.get("created_by") == v]
        e["by_district"] = sorted(
            ({"code": OFFICE_CODES.get(k, ""), "name": OFFICE_NAMES.get(k, k), "orders": n}
             for k, n in {d: sum(1 for x in _d if (x.get("office_id") or "") == d)
                          for d in OFFICE_IDS}.items() if n),
            key=lambda x: -x["orders"])

    return web.json_response({
        "period": period, "day_offset": day_offset,
        "norm_min": LATE_THRESHOLD_FALLBACK,
        "slow_sec": RESP_SLOW_SEC,
        "operators": out,
        "drivers": drivers,
        "devices": sorted(devices.values(), key=lambda x: -(x["accepted"] + x["created"])),
        "unknown_devices": sorted(unknown.values(),
                                  key=lambda x: -(x["accepted"] + x["created"])),
        # Заказы из приложения никому не назначают водителя — их чаевые
        # оседают в «без водителя», и делить их приходится вручную.
        "tips_unassigned": sum(
            d["aed"] for op in out for d in op["tips_by_driver"] if d["name"] == "—"),
    }, headers=CORS_HEADERS)


@require_owner
async def handle_office(request):
    """GET /api/owner/office?id=<office_id>&period=&day_offset= — детальный
    разрез одного района: выручка и динамика, каналы, оплата, скорость,
    рейтинг, водители, топ позиций и последние заказы."""
    oid = request.query.get("id", "").strip()
    if oid not in OFFICE_NAMES:
        return web.json_response({"error": "unknown office"}, status=404, headers=CORS_HEADERS)
    await _staff_fresh()
    period = request.query.get("period", "today")
    if period not in VALID_PERIODS:
        period = "today"
    try:
        day_offset = max(0, min(365, int(request.query.get("day_offset", "0") or 0)))
    except ValueError:
        day_offset = 0
    # Район обязан показывать тот же отрезок, что и главная: и выбранный в
    # календаре, и пролистанный день. Раньше он знал только про период —
    # и, открыв вчерашний день, человек видел карточку за сегодня.
    frm = (request.query.get("from") or "").strip()
    to = (request.query.get("to") or "").strip()
    custom = None
    if frm and to:
        try:
            custom = _range_window(frm, to)
        except ValueError:
            custom = None

    all_orders = await db.get_all_orders()
    ref = (_now_dubai() - timedelta(days=day_offset)) if day_offset else None
    start, end, prev_start, prev_end = custom or _period_window(period, ref)

    mine = lambda pairs: [(dt, o) for dt, o in pairs if (o.get("office_id") or "") == oid]
    curr      = mine(_orders_in_window(all_orders, start, end))          # доставленные
    prev      = mine(_orders_in_window(all_orders, prev_start, prev_end))
    curr_all  = mine(_all_orders_in_window(all_orders, start, end))      # любой статус
    # «Эмуляция» — как на главной: в выручку района не входит
    curr = [(dt, o) for dt, o in curr if not o.get("crypto_emu")]
    prev = [(dt, o) for dt, o in prev if not o.get("crypto_emu")]

    rev = _sum_field(curr, "total")
    rev_prev = _sum_field(prev, "total")
    pct = _delta_pct(rev, rev_prev)

    delivered = len(curr)
    cancelled = sum(1 for _, o in curr_all if o.get("status") in ("declined", "cancelled"))
    live_pending = len(_open_at(all_orders, end, ("pending",), office_id=oid))
    live_route   = len(_open_at(all_orders, end, ("approved",), office_id=oid))

    # каналы и способ оплаты
    _phone = [(dt, o) for dt, o in curr if o.get("source") == "manual"]
    import cash_math as _cm
    _crypto = [(dt, o) for dt, o in curr if _cm.crypto_part(o) > 0]
    _crypto_aed = int(round(sum(_cm.crypto_part(o) for _, o in _crypto)))
    _transfer = [(dt, o) for dt, o in curr if _cm.transfer_part(o) > 0]
    _transfer_aed = int(round(sum(_cm.transfer_part(o) for _, o in _transfer)))
    _phone_aed = _sum_field(_phone, "total")

    # рейтинг
    revs = [int(o["review_score"]) for _, o in curr if o.get("review_score")]
    dist = {i: 0 for i in range(1, 6)}
    for r in revs:
        if 1 <= r <= 5:
            dist[r] += 1

    # топ позиций
    items_agg = {}
    for _, o in curr:
        for it in (o.get("items") or []):
            nm = str(it.get("name", "")).strip() or "—"
            # Группируем по названию, но тащим id: без него строка топа никуда
            # не ведёт, а карточка товара открывается именно по нему.
            e = items_agg.setdefault(nm, {"id": it.get("id") or "", "name": nm, "qty": 0, "aed": 0})
            if not e["id"] and it.get("id"):
                e["id"] = it["id"]
            e["qty"] += int(it.get("qty", 1) or 1)
            e["aed"] += int(it.get("line_total") or (it.get("price", 0) or 0) * (it.get("qty", 1) or 1))
    top_items = sorted(items_agg.values(), key=lambda x: -x["aed"])[:8]

    # водители (по ручным заказам района). Рядом со счётом — сами заказы:
    # владелец, 23 сен 2026: «сделай возможность, нажимая на водителя, смотреть,
    # какие конкретно заказы он за смену доставил». Список тот же, каким район
    # показывает «Последние заказы», — и выглядит он так же.
    drv_agg = {}
    for dt_, o in sorted(curr, key=lambda pr: pr[0], reverse=True):
        nm = (o.get("driver") or "").strip()
        if not nm:
            continue
        e = drv_agg.setdefault(nm, {"name": nm, "orders": 0, "aed": 0, "list": []})
        e["orders"] += 1
        e["aed"] += int(o.get("total", 0) or 0)
        if len(e["list"]) < 60:            # больше шестидесяти за смену не бывает
            e["list"].append(_order_summary(o))
    drivers = sorted(drv_agg.values(), key=lambda x: -x["aed"])

    ds = _delivery_stats(curr)
    recent = sorted([o for _, o in curr_all], key=lambda x: x.get("timestamp", ""), reverse=True)[:15]

    return web.json_response({
        "id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES[oid], "period": period,
        "window": {"date": start.strftime("%Y-%m-%d"),
                   "today": _biz_day_start(_now_dubai()).strftime("%Y-%m-%d"),
                   "day_offset": day_offset},
        "revenue": {"current": rev, "previous": rev_prev,
                    "delta_pct": pct, "delta_label": _delta_label(pct)},
        "orders": {"total": len(curr_all), "delivered": delivered,
                   "cancelled": cancelled, "pending": live_pending, "in_route": live_route},
        "avg_check": (rev // delivered) if delivered else 0,
        "by_channel": {"app":   {"aed": rev - _phone_aed, "count": delivered - len(_phone)},
                       "phone": {"aed": _phone_aed, "count": len(_phone)}},
        "by_method":  {"crypto": {"aed": _crypto_aed, "count": len(_crypto)},
                       "transfer": {"aed": _transfer_aed, "count": len(_transfer)},
                       "cash":   {"aed": rev - _crypto_aed - _transfer_aed,
                                  "count": delivered - len(_crypto) - len(_transfer)}},
        "delivery": {"avg_min": ds["avg_min"], "sample": ds["sample"],
                     "late_count": ds["late_count"], "late_pct": ds["late_pct"],
                     "threshold": LATE_THRESHOLD_FALLBACK},
        "rating": {"avg": round(sum(revs) / len(revs), 2) if revs else 0,
                   "count": len(revs), "dist": dist},
        "trend": _bucket_trend(curr, start, period),
        "top_items": top_items,
        "drivers": drivers,
        # Состав района из расписания, а не из заказов: водитель без доставок
        # за период всё равно на районе, и его отсутствие в списке читалось бы
        # как «его тут нет», а не как «он ничего не отвёз».
        "team": {
            "operator": ({"id": staff._slug(staff.DISTRICT_OPERATOR[oid]),
                          "name": staff.DISTRICT_OPERATOR[oid]}
                         if staff.DISTRICT_OPERATOR.get(oid) else None),
            "seniors": [{"id": x["id"], "name": x["name"]}
                        for x in staff.SENIOR_OPERATORS],
            "drivers": [{"id": staff._slug(n), "name": n,
                         # Есть ли у него вход в приложение водителя: без id он
                         # в системе только именем, и заказ ему не назначить.
                         "has_login": bool(staff.DRIVER_IDS.get(n))}
                        # Уехавшему заказ не назначить — его в выборе нет.
                        for n in staff.here(staff.DISTRICT_DRIVERS.get(oid, []))],
        },
        "recent": [_order_summary(o) for o in recent],
    }, headers=CORS_HEADERS)


# Переписки поддержки для STAR (/api/owner/support…) — в support_routes.py.


# Public helper used by api_server (and operator_bot in future) to push an
# event to all owners subscribed to it. Best-effort; logs failures.
async def _notify_testers(event_key: str, text: str, parse_mode: str = "Markdown") -> list:
    """Событие по тест-заказу: только тестерам (config.TEST_OPERATOR_IDS), с
    пометкой и без записи в архив уведомлений — там ему делать нечего."""
    sent = []
    if not OWNER_BOT_TOKEN:
        return sent
    text = "🧪 ТЕСТ · " + text
    for oid in sorted(TEST_OPERATOR_IDS):
        try:
            result = await _send_md(OWNER_BOT_TOKEN, oid, text, parse_mode=parse_mode)
            if result and result.get("ok"):
                sent.append({"chat_id": oid, "message_id": result["result"]["message_id"]})
        except Exception as e:
            log.error(f"[owner-notif] test {event_key} → {oid} failed: {e}")
    return sent


async def notify_owners(event_key: str, text: str, parse_mode: str = "Markdown",
                        meta: dict | None = None, test: bool = False,
                        reply_markup: dict | None = None) -> list:
    """Send notification to subscribed owners/managers. Returns list of
    {"chat_id": int, "message_id": int} for each successfully sent message
    so callers can delete them later if needed. `meta` is persisted with the
    notification for the owner app (e.g. support conv_key routing).
    test=True — событие по тест-заказу: только тестерам, мимо архива.
    reply_markup — кнопка под сообщением (например, «Открыть отчёт» —
    мини-апп сразу на нужном экране); не принял с кнопкой — уйдёт без неё."""
    if test:
        return await _notify_testers(event_key, text, parse_mode)
    try:
        await db.insert_notification(event_key, text, meta=meta)
    except Exception as e:
        log.error(f"[owner-notif] persist failed for {event_key}: {e}")

    sent = []
    if not OWNER_BOT_TOKEN:
        return sent
    try:
        owner_ids = await db.get_owners_subscribed_to(event_key)
    except Exception as e:
        log.error(f"[owner-notif] subscriber lookup failed for {event_key}: {e}")
        return sent
    log.info(f"[owner-notif] {event_key} → {owner_ids}")
    for oid in owner_ids:
        try:
            result = await _send_md(OWNER_BOT_TOKEN, oid, text, parse_mode=parse_mode,
                                    reply_markup=reply_markup)
            if result and result.get("ok"):
                sent.append({"chat_id": oid, "message_id": result["result"]["message_id"]})
            else:
                log.error(f"[owner-notif] send {event_key} → {oid} TG error: {result}")
        except Exception as e:
            log.error(f"[owner-notif] send {event_key} → {oid} failed: {e}")
    return sent


async def notify_owners_photo(event_key: str, caption: str, photo: bytes,
                              reply_markup: dict | None = None,
                              parse_mode: str = "HTML") -> list:
    """То же, что notify_owners, но снимком.

    Есть события, где фотография и есть сообщение: списание доказывается
    разбитой бутылкой, а не строкой текста. Пересказывать её словами и звать
    владельца в приложение ради картинки — лишний шаг там, где решение
    принимается за секунду.

    Возвращает список {"chat_id", "message_id"} — по нему потом снимают кнопки
    у остальных владельцев, когда кто-то один уже решил."""
    try:
        # В приложении лента уведомлений — просто текст. Разметка подписи там
        # была бы видна тегами, поэтому храним её без них.
        await db.insert_notification(event_key, re.sub(r"<[^>]+>", "", caption))
    except Exception as e:
        log.error(f"[owner-notif] persist failed for {event_key}: {e}")
    sent = []
    if not OWNER_BOT_TOKEN or not photo:
        return sent
    try:
        owner_ids = await db.get_owners_subscribed_to(event_key)
    except Exception as e:
        log.error(f"[owner-notif] subscriber lookup failed for {event_key}: {e}")
        return sent
    log.info(f"[owner-notif] {event_key} (photo) → {owner_ids}")
    for oid in owner_ids:
        try:
            res = await tg_send_photo_bytes(OWNER_BOT_TOKEN, oid, photo, caption,
                                            parse_mode=parse_mode,
                                            reply_markup=reply_markup)
            if res and res.get("ok"):
                sent.append({"chat_id": oid, "message_id": res["result"]["message_id"]})
            else:
                log.error(f"[owner-notif] photo {event_key} → {oid}: {res}")
        except Exception as e:
            log.error(f"[owner-notif] photo {event_key} → {oid} failed: {e}")
    return sent


async def tg_send_photo_bytes(token, chat_id, photo: bytes, caption: str = "",
                              parse_mode: str = "HTML",
                              reply_markup: dict | None = None):
    """Снимок из памяти, а не из файла: фотографии списаний лежат в базе, и
    выкладывать их на диск ради отправки незачем."""
    import aiohttp as _ah
    data = _ah.FormData()
    data.add_field("chat_id", str(chat_id))
    if caption:
        data.add_field("caption", caption[:1024])
        if parse_mode:
            data.add_field("parse_mode", parse_mode)
    if reply_markup:
        data.add_field("reply_markup", json.dumps(reply_markup))
    data.add_field("photo", photo, filename="photo.jpg", content_type="image/jpeg")
    async with _ah.ClientSession() as sess:
        async with sess.post(f"https://api.telegram.org/bot{token}/sendPhoto",
                             data=data) as r:
            res = await r.json()
    from api_server import _remember_owner_msg
    await _remember_owner_msg(token, chat_id, res)
    return res


async def tg_edit_caption(token, chat_id, message_id, caption: str,
                          parse_mode: str = "HTML", reply_markup=None):
    """Переписать подпись у уже отправленного снимка — и убрать кнопки.

    Кнопка, которая больше ничего не делает, хуже отсутствующей: по ней жмут и
    получают отказ, не понимая, что вопрос давно решён."""
    import aiohttp as _ah
    payload = {"chat_id": chat_id, "message_id": message_id,
               "caption": caption[:1024], "parse_mode": parse_mode,
               "reply_markup": json.dumps(reply_markup or {"inline_keyboard": []})}
    try:
        async with _ah.ClientSession() as sess:
            async with sess.post(
                    f"https://api.telegram.org/bot{token}/editMessageCaption",
                    json=payload) as r:
                return await r.json()
    except Exception as e:
        log.debug(f"tg_edit_caption {chat_id}/{message_id}: {e}")
        return None


async def car_intake_tell(me: dict, car: dict, km: int, iid: str, why: str = "",
                          last: dict | None = None, note: str = "") -> None:
    """Водитель снял пробег — владельцу снимком одометра.

    Снимок и есть сообщение: число, вписанное руками, проверяется глазом по
    кадру, а не пересказом. Рядом — прошлый пробег этой машины: нелепая
    разница видна сразу, и ловится она так, а не техникой."""
    import html as _html
    img = await db.car_intake_photo(iid)
    было = int((last or {}).get("km") or 0)
    e = lambda v: _html.escape(str(v or ""))                          # noqa: E731
    кто_был = str((last or {}).get("driver") or "")
    повод = {"new": "вышел на работу", "month": "начало месяца",
             "repair": "СДАЛ В РЕМОНТ", "repair_back": "забрал из ремонта",
             "car": f"сел на машину после {e(кто_был)}" if кто_был and кто_был != me.get("name")
                    else "сел на машину"}.get(why, "")
    значок = "🔧" if why in ("repair", "repair_back") else "🚗"
    строки = [f"{значок} <b>{e(me.get('name'))}</b> · пробег" + (f" · {повод}" if повод else ""),
              f"{e(car.get('model'))} · {e(car.get('plate'))}",
              f"<b>{km:,}</b> км".replace(",", " ")]
    if было:
        день = str((last or {}).get("day") or "") or (_bizday.day_of((last or {}).get("at")) or "")
        строки.append(f"Было {было:,} км".replace(",", " ")
                      + (f" ({день[8:10]}.{день[5:7]}" + (f", {e(кто_был)}" if кто_был else "") + ")" if день else "")
                      + f" — разница {km - было:,}".replace(",", " "))
    if note:
        строки.append(f"Что с машиной: {e(note)}")
    cap = "\n".join(строки)
    if img:
        await notify_owners_photo("driver.car_intake", cap, img)
    else:
        await notify_owners("driver.car_intake", re.sub(r"<[^>]+>", "", cap), parse_mode="")


async def notify_owners_force(event_key: str, text: str, parse_mode: str = "Markdown",
                              test: bool = False, reply_markup=None) -> None:
    """Send to EVERY owner/manager, bypassing prefs + quiet hours — for critical
    alerts (crypto-paid orders, order edits) that must always be seen.
    test=True — событие по тест-заказу: только тестерам, мимо архива.
    reply_markup — кнопка под сообщением (мини-апп на нужном экране)."""
    if test:
        await _notify_testers(event_key, text, parse_mode)
        return
    try:
        await db.insert_notification(event_key, text)
    except Exception as e:
        log.error(f"[owner-notif] persist {event_key} failed: {e}")
    if not OWNER_BOT_TOKEN:
        return
    try:
        ids = await db.get_all_manager_ids()
    except Exception as e:
        log.error(f"[owner-notif] force lookup failed: {e}")
        return
    log.info(f"[owner-notif] FORCE {event_key} → {len(ids)} owners: {ids}")
    for oid in ids:
        try:
            await _send_md(OWNER_BOT_TOKEN, oid, text, parse_mode=parse_mode, reply_markup=reply_markup)
        except Exception as e:
            log.error(f"[owner-notif] force {event_key} → {oid} failed: {e}")


def _md(s) -> str:
    """Escape Telegram legacy-Markdown specials in USER-TYPED text.

    An unmatched _ * ` or [ in a customer's name, address, comment or a product
    name makes Telegram reject the WHOLE message ("can't parse entities") — the
    notification then vanishes silently. Every interpolated user value must go
    through this."""
    out = str(s if s is not None else "")
    for ch in ("_", "*", "`", "["):
        out = out.replace(ch, "\\" + ch)
    return out


async def _send_md(token, chat_id, text, parse_mode="Markdown", reply_markup=None):
    """Send, and if Telegram refuses to parse the entities, resend as PLAIN text.

    Belt-and-braces on top of _md(): a formatting slip must never cost the owner
    an entire notification. Returns the final Telegram response.

    Кнопка — удобство, сообщение — главное: не принял с кнопкой (мини-апп в
    кнопке телеграм пускает не везде) — шлём то же самое без неё."""
    r = await tg_send(token, chat_id, text, parse_mode=parse_mode, reply_markup=reply_markup)
    if r and not r.get("ok") and "parse" in str(r.get("description", "")).lower():
        log.error(f"[owner-notif] parse error → retrying plain: {r.get('description')}")
        plain = text.replace("*", "").replace("`", "").replace("\\", "")
        r = await tg_send(token, chat_id, plain, parse_mode=None, reply_markup=reply_markup)
    if reply_markup and r and not r.get("ok"):
        log.warning(f"[owner-notif] с кнопкой не принял ({r.get('description')}) — шлём без неё")
        return await _send_md(token, chat_id, text, parse_mode=parse_mode)
    return r


async def notify_new_order(oid, total, user_name, phone, address, office,
                           uid, founder_id, premium_ids, worldwide_ids,
                           items=None, prepaid=None, held=False, manual=None, test=False,
                           free=False, offer=None):
    """Send exactly one new-order message per user at their highest matching tier
    (orders.new1000 → orders.new500 → orders.new). VIP notification is independent.
    Crypto-paid orders (prepaid set) ALWAYS reach every owner, bypassing the tier
    filters AND quiet hours. `manual={"operator": name}` marks a phone-in order
    punched in on the operator POS — same tier pipeline, unmistakable 📞 header."""
    # every value below is user-typed → must be escaped or Telegram drops the message
    items_txt = "\n".join(
        f"• {_md(it.get('name',''))} ×{it.get('qty',1)}" for it in (items or [])
    ) or "—"
    _client = _md(user_name or "—") + (f" ({_md(phone)})" if phone and phone != "—" else "")
    base = (f"Сумма: *{total} AED*\n"
            f"Клиент: {_client}\n"
            f"Адрес: {_md(address or '—')}\n"
            f"Район: {_md(office)}\n"
            f"🛒 Позиции:\n{items_txt}")
    if prepaid:
        base += (f"\n\n✅💎 *ОПЛАЧЕНО КРИПТОЙ*\n"
                 f"{prepaid.get('amount_usdt')} USDT · TRC-20 — наличные НЕ брать")
    if free:
        # Заказ без оплаты (владелец, 11 окт 2026): свои, подарок, замена — денег
        # по нему не будет и в выручку он не идёт. Такой заказ обязан быть
        # замечен: тревога всем владельцам, мимо настроек и тихих часов.
        base += (f"\n\n🆓 *БЕЗ ОПЛАТЫ* — денег по заказу не будет, в выручку не идёт"
                 + (" · клиент: Фаундер" if uid and uid == founder_id else ""))
    if offer:
        # Заказ по персональному предложению (offers.py): скидка уже в сумме.
        base += (f"\n\n🏷 *СПЕЦПРЕДЛОЖЕНИЕ* · скидка {int(offer.get('discount') or 0)} AED уже в сумме"
                 + (" · подарок в составе" if offer.get("gift") else "")
                 + f" · код {_md(str(offer.get('code') or ''))}")
    if held:
        base = ("⏳ *ОЖИДАЕТ ВЕРИФИКАЦИИ* — клиент ещё не подтверждён.\n"
                "Оператор получит заказ после заполнения формы.\n\n") + base
    if manual:
        head = (f"📞 *РУЧНОЙ ЗАКАЗ — по телефону*\n"
                f"Принял: {_md(manual.get('operator','—'))}\n")
        if manual.get("district"):
            head += (f"📍 Район: *{_md(manual['district'])}*"
                     f" · оператор {_md(manual.get('dispatch_operator','—'))}\n")
        if manual.get("driver"):
            head += f"🚗 Водитель: *{_md(manual['driver'])}*\n"
        base = head + "\n" + base

    if test:
        # Тест-заказ: одно сообщение тестерам, без ярусов, VIP и архива.
        await _notify_testers("orders.new", f"🆕 *Заказ #{oid}*\n{base}")
        return

    tiers = []
    if total >= 1000:
        tiers.append(("orders.new1000", f"💎 *Очень крупный заказ #{oid}!*\n\n{base}"))
        tiers.append(("orders.new500",  f"💰 *Крупный заказ #{oid}*\n\n{base}"))
    elif total >= 500:
        tiers.append(("orders.new500",  f"💰 *Крупный заказ #{oid}*\n\n{base}"))
    tiers.append(("orders.new", f"🆕 *Новый заказ #{oid}*\n{base}"))

    # Persist all matching events for the dashboard alerts.
    for event_key, text in tiers:
        try:
            await db.insert_notification(event_key, text,
                                         meta={"manual": True} if manual else None)
        except Exception:
            pass
    if free:
        # Своё событие в ленте STAR — красное, чтобы не потерялось среди новых заказов.
        try:
            await db.insert_notification("orders.free", f"🆓 *ЗАКАЗ БЕЗ ОПЛАТЫ #{oid}*\n\n{base}",
                                         meta={"free": True})
        except Exception:
            pass

    if not OWNER_BOT_TOKEN:
        log.warning("[owner-notif] OWNER_BOT_TOKEN empty — skipping new-order notify")
        return

    if prepaid or manual or free:
        # CRYPTO (money already on the wallet), MANUAL phone-in orders and FREE
        # (без оплаты) orders reach EVERY owner/manager, ignoring tier filters +
        # quiet hours — a manual order once slipped past tier prefs unseen; the
        # owner wants 100% visibility on them.
        head = ("💎 Очень крупный заказ" if total >= 1000
                else ("💰 Крупный заказ" if total >= 500 else "🆕 Новый заказ"))
        if free:
            head = "🆓 ЗАКАЗ БЕЗ ОПЛАТЫ"
        tag = " · 💳 КРИПТА" if prepaid else ""
        force_text = f"*{head} #{oid}*{tag}\n\n{base}"
        try:
            recipients = set(await db.get_all_manager_ids())
        except Exception as e:
            log.error(f"[owner-notif] all-manager lookup failed: {e}")
            recipients = set()
        if founder_id:
            recipients.add(founder_id)
        kind = "CRYPTO" if prepaid else ("FREE" if free else "MANUAL")
        log.info(f"[owner-notif] {kind} order #{oid} → force {len(recipients)} owners: {recipients}")
        for uid_sub in recipients:
            try:
                r = await _send_md(OWNER_BOT_TOKEN, uid_sub, force_text)
                if not r or not r.get("ok"):
                    log.error(f"[owner-notif] {kind} new-order → {uid_sub} REJECTED: {r}")
            except Exception as e:
                log.error(f"[owner-notif] {kind} new-order → {uid_sub} failed: {e}")
    else:
        # Normal: one message per user at their highest subscribed tier.
        all_subs = {}
        for event_key, _ in tiers:
            try:
                ids = await db.get_owners_subscribed_to(event_key)
            except Exception as e:
                log.error(f"[owner-notif] subscriber lookup {event_key} failed: {e}")
                ids = []
            for uid_sub in ids:
                if uid_sub not in all_subs:
                    all_subs[uid_sub] = event_key
        log.info(f"[owner-notif] new-order #{oid} total={total} → {len(all_subs)} recipients: {all_subs}")
        tier_text = {ek: txt for ek, txt in tiers}
        for uid_sub, event_key in all_subs.items():
            try:
                r = await _send_md(OWNER_BOT_TOKEN, uid_sub, tier_text[event_key])
                if not r or not r.get("ok"):
                    log.error(f"[owner-notif] new-order {event_key} → {uid_sub} REJECTED: {r}")
            except Exception as e:
                log.error(f"[owner-notif] new-order {event_key} → {uid_sub} failed: {e}")

    # VIP is independent — not an order-tier, never duplicates with the above.
    if uid == founder_id or uid in premium_ids or uid in worldwide_ids:
        tier = "FOUNDER" if uid == founder_id else ("ÉLITE" if uid in premium_ids else "PREMIUM")
        await notify_owners("customers.vip",
            f"💎 *VIP-клиент сделал заказ*\n"
            f"Карта: {tier}\n{base}")


@require_owner
async def handle_customer_ban(request):
    """Ban or unban a customer. POST body: {"reason": "..."} for ban (optional)."""
    raw = request.match_info["telegram_id"]
    try:
        tg_id = int(raw)
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)

    user = await db.get_user(tg_id)
    if not user:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)

    action = request.match_info.get("action", "ban")
    owner_id = request["owner_id"]

    if action == "ban":
        try:
            body = await request.json()
        except Exception:
            body = {}
        reason = (body.get("reason") or "").strip() or "Заблокирован владельцем"
        await db.ban_user(tg_id, reason=reason, by=owner_id)
        # Notify the user via the customer bot. Best-effort — don't fail if Telegram is down.
        if BOT_TOKEN:
            try:
                await tg_send(
                    BOT_TOKEN, tg_id,
                    "🚫 *Ваш аккаунт заблокирован.*\n\nОбратитесь в поддержку для разъяснений.",
                    parse_mode="Markdown",
                )
            except Exception:
                pass
        return web.json_response({"ok": True, "banned": True, "reason": reason}, headers=CORS_HEADERS)

    if action == "unban":
        await db.unban_user(tg_id)
        if BOT_TOKEN:
            try:
                await tg_send(
                    BOT_TOKEN, tg_id,
                    "✅ *Ваш аккаунт разблокирован.*\n\nДобро пожаловать обратно!",
                    parse_mode="Markdown",
                )
            except Exception:
                pass
        return web.json_response({"ok": True, "banned": False}, headers=CORS_HEADERS)

    return web.json_response({"error": "unknown action"}, status=400, headers=CORS_HEADERS)


@require_owner
async def handle_customer_debt(request):
    """Debt programme admin. POST body, any combination of:
      {"debt": 250}          — set the balance to an absolute value (after a cash
                               repayment, correction, etc.). Logged to debt_history.
      {"debt_allowed": true} — enable/disable the В ДОЛГ payment option.
      {"free_allowed": true} — enable/disable «Без оплаты» (заказ без денег).
      {"crypto_emu_allowed": true} — «Эмуляция»: заказ как оплаченный криптой,
                               без перевода; только владелец.
    Returns the updated customer row."""
    raw = request.match_info["telegram_id"]
    try:
        tg_id = int(raw)
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)

    user = await db.get_user(tg_id)
    if not user:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)

    try:
        body = await request.json()
    except Exception:
        body = {}
    owner_id = request["owner_id"]
    changed = {}

    if "debt_allowed" in body:
        allowed = bool(body.get("debt_allowed"))
        await db.set_debt_allowed(tg_id, allowed, by=owner_id)
        changed["debt_allowed"] = allowed
        log.info(f"[debt] owner {owner_id} set debt_allowed={allowed} for {tg_id}")

    if "free_allowed" in body:
        allowed = bool(body.get("free_allowed"))
        await db.set_free_allowed(tg_id, allowed, by=owner_id)
        changed["free_allowed"] = allowed
        log.info(f"[free] owner {owner_id} set free_allowed={allowed} for {tg_id}")

    if "crypto_emu_allowed" in body:
        # Менеджеру — как будто такого поля нет: о способе он знать не должен.
        if not request.get("is_owner"):
            return web.json_response({"error": "nothing to change"}, status=400, headers=CORS_HEADERS)
        allowed = bool(body.get("crypto_emu_allowed"))
        await db.set_crypto_emu_allowed(tg_id, allowed, by=owner_id)
        changed["crypto_emu_allowed"] = allowed
        log.info(f"[emu] owner set crypto_emu_allowed={allowed}")

    if "debt" in body:
        try:
            amount = float(body.get("debt"))
        except (TypeError, ValueError):
            return web.json_response({"error": "invalid debt amount"}, status=400, headers=CORS_HEADERS)
        if amount < 0 or amount > 1_000_000:
            return web.json_response({"error": "debt out of range"}, status=400, headers=CORS_HEADERS)
        note = (body.get("note") or "").strip() or "manual edit"
        res = await db.set_debt(tg_id, amount, by=owner_id, note=note)
        changed["debt"] = res
        log.info(f"[debt] owner {owner_id} set debt {res.get('old')}→{res.get('new')} AED for {tg_id}")

    if not changed:
        return web.json_response({"error": "nothing to change"}, status=400, headers=CORS_HEADERS)

    fresh = await db.get_user(tg_id)
    return web.json_response(
        {"ok": True, "changed": changed,
         "customer": _serialize_user(fresh or {}, owner=bool(request.get("is_owner")))},
        headers=CORS_HEADERS,
        dumps=lambda o: __import__("json").dumps(o, default=_json_default),
    )


# ─── Catalog (stock toggle + price edit) ────────────────────────────────
# catalog.json holds the canonical product list, including `stock` (bool) and
# `price` (int). It's served statically to the customer mini-app, so any
# update here is visible to customers on their next page load.

CATALOG_FILE = Path(__file__).parent / "catalog.json"
_catalog_lock = asyncio.Lock()

# Цены каталога. Прайс (*_full) и цена приложения — на бутылку, на 12 и на 24.
PRICE_FIELDS = ("price", "price_full", "price_12", "price_12_full", "price_24", "price_24_full")
# прайс → (цена приложения, зачёркнутая цена у клиента)
PRICE_MIRROR = {"price_full": ("price", "oldPrice"),
                "price_12_full": ("price_12", "oldPrice_12"),
                "price_24_full": ("price_24", "oldPrice_24")}
# Скидки приложения больше нет (владелец, 16 сен 2026: «эра скидок
# закончилась»): цена приложения равна прайсу, зачёркнутой цены у клиента нет.
# Заказы хранят свои цены, поэтому сделанные до этого считаются как были.
APP_DISCOUNT = 0.0


def app_price_from_full(full: int) -> int:
    """Цена в приложении от прайса: минус пять процентов, округление вверх до
    дирхама — в нашу сторону. 100 → 95, 105 → 100, 199 → 190."""
    import math
    return int(math.ceil(round(int(full) * (1 - APP_DISCOUNT), 6)))


def _read_catalog() -> list:
    try:
        return json.loads(CATALOG_FILE.read_text())
    except Exception as e:
        log.error(f"[catalog] read failed: {e}")
        return []


def _write_catalog(catalog: list) -> None:
    CATALOG_FILE.write_text(json.dumps(catalog, ensure_ascii=False, indent=2))


async def _aggregate_sales(period: str = "month") -> dict:
    """Return {product_id: {sold, rev}} aggregated over the given period."""
    start, end, _, _ = _period_window(period)
    # Период тут — до года. С обрезкой на пятистах заказах «продано за год»
    # означало бы «продано за последние пятьсот заказов», и чем лучше идут
    # дела, тем короче становился бы год.
    orders = await db.get_orders_in_range(
        start.astimezone(timezone.utc).isoformat().replace("+00:00", ""),
        end.astimezone(timezone.utc).isoformat().replace("+00:00", ""),
        limit=None, fields=["status", "items"],
    )
    agg = {}
    for o in orders:
        if o.get("status") not in REVENUE_STATUSES:
            continue
        for it in (o.get("items") or []):
            pid = it.get("id")
            if not pid:
                continue
            # Aggregate all custom items under one "СВОБОДНАЯ ПОЗИЦИЯ" row
            if it.get("is_custom") or str(pid).startswith("custom_"):
                pid = "_custom"
            row = agg.setdefault(pid, {"sold": 0, "rev": 0})
            qty = int(it.get("qty") or 0)
            line = it.get("line_total") or (it.get("price", 0) * qty)
            row["sold"] += qty
            row["rev"] += int(line or 0)
    return agg


async def _sales_by_day(days: int = 7) -> dict:
    """{product_id: [шт за день, ...]} за последние `days` рабочих суток.

    Индекс `days-1` — текущая смена, 0 — самая старая. Дни считаются от полудня
    (_biz_date), как и всё остальное, иначе ночные продажи уезжали бы в
    следующий столбик. Раньше этот график в карточке товара рисовался из
    среднего со сдвигом — то есть был выдуман целиком."""
    today = _biz_day_start(_now_dubai())
    start = today - timedelta(days=days - 1)
    end   = today + timedelta(days=1)
    orders = await db.get_orders_in_range(
        (start - _bizday.PAD).astimezone(timezone.utc).isoformat().replace("+00:00", ""),
        end.astimezone(timezone.utc).isoformat().replace("+00:00", ""),
        limit=None, fields=["status", "items", "timestamp", "confirmed_at", "day"],
    )
    out = {}
    for o in orders:
        if o.get("status") not in REVENUE_STATUSES:
            continue
        ds = _order_day_dt(o)
        if ds is None:
            continue
        idx = (ds.date() - start.date()).days
        if not (0 <= idx < days):
            continue
        for it in (o.get("items") or []):
            pid = it.get("id")
            if not pid:
                continue
            if it.get("is_custom") or str(pid).startswith("custom_"):
                pid = "_custom"
            row = out.setdefault(pid, [0] * days)
            row[idx] += int(it.get("qty") or 0)
    return out


@require_owner
async def handle_catalog_list(request):
    """Return full catalog joined with sold/rev aggregated from delivered orders.

    Query: period = today | week | month | year (default: month)
    """
    period = request.query.get("period", "month")
    if period not in VALID_PERIODS:
        period = "month"

    catalog = await asyncio.to_thread(_read_catalog)
    sales = await _aggregate_sales(period)
    # Реальные продажи по дням и за неделю/месяц — карточка товара рисовала их
    # из среднего, теперь берём из заказов.
    trend  = await _sales_by_day(7)
    week   = await _aggregate_sales("week")
    month  = await _aggregate_sales("month")

    # Номер строки рабочей таблицы. Каталог сам по себе сортируется иначе, но
    # экраны склада должны говорить с человеком номерами с листа.
    from config_stock_order import order_key
    items = []
    for p in catalog:
        pid = p.get("id")
        s = sales.get(pid, {"sold": 0, "rev": 0})
        items.append({
            "no":     order_key(pid) + 1,
            "id":     pid,
            "cat":    p.get("cat") or "—",
            "name":   p.get("name") or "",
            "price":  int(p.get("price") or 0),
            # Цен две: онлайновая (со скидкой 5% за заказ через приложение) и
            # полная — по ней идут телефонные заказы. Отдаём обе, иначе в
            # карточке товара видна только половина правды.
            "price_full": int(p.get("price_full") or p.get("price") or 0),
            "tip":    int(p.get("tip") or 0),      # >0 — позиция приносит чаевые
            "stock":  bool(p.get("stock", True)),
            "img":    p.get("img") or "",
            "desc":   p.get("desc") or "",
            "sold":   s["sold"],
            "rev":    s["rev"],
            "trend7":     trend.get(pid) or [0] * 7,
            "sold_week":  (week.get(pid)  or {}).get("sold", 0),
            "sold_month": (month.get(pid) or {}).get("sold", 0),
        })
    # Append aggregated custom items row if any were sold
    custom_s = sales.get("_custom")
    if custom_s and custom_s["sold"] > 0:
        items.append({
            "id":    "_custom",
            "cat":   "Другое",
            "name":  "СВОБОДНАЯ ПОЗИЦИЯ",
            "price": 0,
            "stock": True,
            "img":   "",
            "desc":  "Товары вне каталога, добавленные оператором",
            "sold":  custom_s["sold"],
            "rev":   custom_s["rev"],
            "trend7":     trend.get("_custom") or [0] * 7,
            "sold_week":  (week.get("_custom")  or {}).get("sold", 0),
            "sold_month": (month.get("_custom") or {}).get("sold", 0),
        })
    return web.json_response({"period": period, "items": items}, headers=CORS_HEADERS)


@require_owner
async def handle_catalog_update(request):
    """Update stock (bool) and/or price (int) for a single product.

    Body: {"stock": bool?, "price": int?}
    Returns the updated product row.
    """
    pid = request.match_info["product_id"]
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid json"}, status=400, headers=CORS_HEADERS)
    if not isinstance(body, dict):
        return web.json_response({"error": "expected object"}, status=400, headers=CORS_HEADERS)

    new_stock = body.get("stock", None)
    # Цены. Две на каждую единицу: прайс (*_full) и цена в приложении. Прайс
    # правят руками; приложение считается от него само — минус пять
    # процентов, округление вверх до дирхама, в нашу сторону. Цену приложения
    # можно прислать и руками — тогда она главнее расчёта. oldPrice — то, что
    # клиент видит зачёркнутым рядом с «−5%», и это всегда прайс.
    prices = {}
    for f in PRICE_FIELDS:
        if body.get(f, None) is None:
            continue
        try:
            v = int(body[f])
        except (ValueError, TypeError):
            return web.json_response({"error": "price must be integer"}, status=400, headers=CORS_HEADERS)
        if v < 0 or v > 100000:
            return web.json_response({"error": "price out of range"}, status=400, headers=CORS_HEADERS)
        prices[f] = v
    new_price = prices.get("price")
    if new_stock is None and not prices:
        return web.json_response({"error": "no fields to update"}, status=400, headers=CORS_HEADERS)
    if new_stock is not None and not isinstance(new_stock, bool):
        return web.json_response({"error": "stock must be bool"}, status=400, headers=CORS_HEADERS)

    async with _catalog_lock:
        catalog = await asyncio.to_thread(_read_catalog)
        target = next((p for p in catalog if p.get("id") == pid), None)
        if target is None:
            return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
        if new_stock is not None:
            target["stock"] = new_stock
        before = {f: target.get(f) for f in prices}       # для истории прайса
        for f, v in prices.items():
            target[f] = v
        for full, (app, old) in PRICE_MIRROR.items():
            if full in prices:
                if APP_DISCOUNT > 0:
                    target[old] = prices[full]
                else:
                    target.pop(old, None)          # без скидки зачёркивать нечего
                if app not in prices:
                    target[app] = app_price_from_full(prices[full])
        await asyncio.to_thread(_write_catalog, catalog)

    log.info(f"[catalog] {request['owner_id']} updated {pid}: stock={new_stock} "
             + " ".join(f"{f}={v}" for f, v in prices.items()))
    # История прайса («Склад» → «Прайс» → «История»): продажная цена, что была и
    # что стала. Цена приложения считается от прайса сама (PRICE_MIRROR): когда
    # прислали обе, в историю идёт только прайс.
    try:
        import stock_routes as _sr
        who = str(body.get("as") or "").strip()[:60]
        for f, v in prices.items():
            if f in ("price", "price_12", "price_24") and f + "_full" in prices:
                continue
            old = before.get(f)
            await _sr.change_log("price", pid, int(old) if old is not None else None,
                                 int(v), who, "hand", field=f)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[catalog] история прайса не записана: {e}")
    if new_stock is False:
        try:
            await notify_owners("stock.out",
                f"⛔ *Товар закончился*\n{target.get('name', pid)}")
        except Exception as e:
            log.error(f"[owner-notif] stock.out failed: {e}")
    out = {"ok": True, "id": pid, "stock": bool(target.get("stock", True)),
           "price": int(target.get("price") or 0)}
    for f in PRICE_FIELDS:
        if target.get(f) is not None:
            out[f] = int(target.get(f) or 0)
    return web.json_response(out, headers=CORS_HEADERS)


@require_owner
async def handle_managers_list(request):
    """Return owners (env, read-only) + managers (env + DB, mutable) with metadata.
    Owner-only (plus LEGACY_MGR_UI_ACCESS) — managers can't see this list."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)

    db_managers = await db.get_managers()
    db_ids = {int(m["telegram_id"]) for m in db_managers}

    async def _identify(tg_id: int) -> dict:
        """Имя и @username для id из .env — там кроме самого id ничего нет.
        Ищем в клиентах, потом в журнале доступа: этого хватает, чтобы в списке
        стояли живые имена, а не «User 123456789», и чтобы работала ссылка на
        профиль."""
        try:
            u = await db.get_user(int(tg_id)) or {}
        except Exception:
            u = {}
        name = (u.get("full_name") or u.get("name")
                or f"{u.get('first_name','')} {u.get('last_name','')}".strip())
        username = u.get("username") or ""
        if not (name and username):
            try:
                a = await db.get_access_attempt(int(tg_id)) or {}
            except Exception:
                a = {}
            name = name or f"{a.get('first_name','')} {a.get('last_name','')}".strip()
            username = username or a.get("username") or ""
        return {"name": name.strip(), "username": username}
    # access_log "blocked" rows let us mark env-managers as blocked too,
    # since they don't have an owner_managers row to flip.
    blocked_in_log = await db.get_blocked_access_ids()

    owners = []
    for oid in sorted(OWNER_IDS):
        who = await _identify(oid)
        owners.append({"telegram_id": int(oid), **who, "source": "owner", "blocked": False})
    managers = []
    # env managers come first. They CAN now be blocked — the block lives in
    # access_log instead of owner_managers since these IDs are sourced from
    # the .env file at startup. Skip IDs that are also owners or already
    # have a DB row, so each user only appears once.
    for mid in sorted(MANAGER_IDS):
        if int(mid) in db_ids or int(mid) in OWNER_IDS:
            continue
        who = await _identify(mid)
        managers.append({
            "telegram_id": int(mid),
            **who,
            "source": "env",
            "blocked": int(mid) in blocked_in_log,
        })
    # DB managers (mutable) — surface the blocked flag so the UI can split
    # them into "active" vs "blocked" sections.
    for m in db_managers:
        managers.append({
            "telegram_id": int(m["telegram_id"]),
            "name":     m.get("name", ""),
            "username": m.get("username", ""),
            "added_at": m.get("added_at", ""),
            "added_by": m.get("added_by", 0),
            "blocked":  bool(m.get("blocked", False)) or int(m["telegram_id"]) in blocked_in_log,
            "blocked_at": m.get("blocked_at", ""),
            "source":   "db",
        })

    return web.json_response({
        "owners":           owners,
        "managers":         managers,
        "current_user":     request["owner_id"],
        # Capability flag for the UI — true for OWNER_IDS and the legacy
        # access set (AMBAR_LEGACY_MGR_IDS). Lets the frontend show block
        # buttons even when the user isn't strictly in OWNER_IDS.
        "can_manage_users": _can_manage_users(request["owner_id"]),
    }, headers=CORS_HEADERS)


@require_owner
async def handle_manager_add(request):
    """Add a DB-stored manager. Owner-only (no manager-promotes-manager).
    Body: {"telegram_id": int, "name": str?, "username": str?}."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid json"}, status=400, headers=CORS_HEADERS)
    try:
        tg_id = int(body.get("telegram_id"))
    except (TypeError, ValueError):
        return web.json_response({"error": "telegram_id must be a number"}, status=400, headers=CORS_HEADERS)
    if tg_id <= 0:
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)
    if tg_id in OWNER_IDS:
        return web.json_response({"error": "already an owner"}, status=409, headers=CORS_HEADERS)

    doc = await db.add_manager(
        telegram_id = tg_id,
        name        = (body.get("name") or "").strip(),
        username    = (body.get("username") or "").strip(),
        added_by    = request["owner_id"],
    )
    log.info(f"[owner] {request['owner_id']} added manager {tg_id} ({doc.get('name','')})")
    return web.json_response({"ok": True, "manager": doc}, headers=CORS_HEADERS)


def _ru_bool(v) -> str:
    return "да" if v else "нет"


def _md_escape(s: str) -> str:
    """Escape Markdown v1 special chars so usernames/names with _ * ` [ don't break parsing."""
    return (s or "").replace("_", "\\_").replace("*", "\\*").replace("`", "\\`").replace("[", "\\[")


def _format_unauthorized_alert(user: dict, meta: dict, log_doc: dict) -> str:
    """Russian Telegram alert for owners. Includes everything we can scrape
    out of Telegram's initData user object + the request that hit us."""
    fn = (user.get("first_name") or "").strip()
    ln = (user.get("last_name") or "").strip()
    full_name = (fn + " " + ln).strip() or "—"
    uname = user.get("username") or ""
    uname_link = f"@{_md_escape(uname)}" if uname else "—"
    tg_id = user.get("id") or "—"
    lang = user.get("language_code") or "—"
    is_premium = user.get("is_premium")
    allows_pm = user.get("allows_write_to_pm")
    photo_url = user.get("photo_url") or ""
    attempts = log_doc.get("attempts") or 1
    first_at = log_doc.get("first_attempt_at") or ""
    # Render first_attempt time in Dubai TZ (UTC+4)
    first_at_lbl = "—"
    try:
        if first_at:
            dt = datetime.fromisoformat(first_at).astimezone(DUBAI_TZ)
            first_at_lbl = dt.strftime("%d.%m.%Y · %H:%M")
    except Exception:
        first_at_lbl = first_at or "—"

    lines = [
        "🚨 *ПОПЫТКА НЕСАНКЦИОНИРОВАННОГО ДОСТУПА*",
        "",
        "Кто-то открыл owner-бота, но его нет в списке доступа.",
        "",
        "👤 *Пользователь*",
        f"• Имя: *{_md_escape(full_name)}*",
        f"• Username: {uname_link}",
        f"• Telegram ID: `{tg_id}`",
        f"• Язык: `{lang}`",
        f"• Premium: {_ru_bool(is_premium)}",
        f"• Разрешил писать в ЛС: {_ru_bool(allows_pm)}",
    ]
    if photo_url:
        lines.append(f"• Фото: [открыть]({photo_url})")
    lines += [
        "",
        "🌐 *Запрос*",
        f"• Endpoint: `{_md_escape(meta.get('path',''))}`",
        f"• Метод: `{meta.get('method','')}`",
        f"• IP: `{_md_escape(meta.get('ip','—') or '—')}`",
        f"• User-Agent: `{_md_escape((meta.get('user_agent','') or '—')[:120])}`",
        "",
        "📊 *История*",
        f"• Попыток всего: *{attempts}*",
        f"• Первая попытка: {first_at_lbl}",
        "",
        "_Открой панель → Доступ для менеджеров → Запросы на доступ, чтобы решить судьбу._",
    ]
    return "\n".join(lines)


# Кому уходит тревога о чужом входе. Владелец — всегда, но смотреть за этим
# должен не только он: в списке доступа сидят люди, и решать по ним надо
# быстро. Дополнительные адресаты живут в AMBAR_SECURITY_IDS — отдельно от
# списка доступа, потому что это разные вещи: одно про то, кому можно внутрь,
# другое про то, кому сообщать о стучащихся.
SECURITY_IDS = set(OWNER_IDS) | {
    int(x.strip()) for x in os.getenv("AMBAR_SECURITY_IDS", "").split(",")
    if x.strip().isdigit()
}


async def _alert_owners_unauthorized(user: dict, meta: dict, log_doc: dict) -> None:
    """Push a security alert to SECURITY_IDS via @ambar_manage_bot.
    Called from owner_auth.require_owner — best-effort, swallows errors."""
    if not OWNER_BOT_TOKEN:
        log.warning("[owner-auth] OWNER_BOT_TOKEN not set — can't send security alert")
        return
    text = _format_unauthorized_alert(user, meta, log_doc)
    # Раньше это жило только в чате: чат чистится, а «кто пытался войти» —
    # ровно то, что должно храниться дольше всего.
    try:
        await db.insert_notification("security.unauthorized", text)
    except Exception as e:
        log.error(f"[owner-auth] persist unauthorized alert failed: {e}")
    for oid in SECURITY_IDS:
        try:
            await _send_md(OWNER_BOT_TOKEN, oid, text)
        except Exception as e:
            log.error(f"[owner-auth] alert send to {oid} failed: {e}")


# Wire the alerter into the auth layer at import time.
install_alerter(_alert_owners_unauthorized)


@require_owner
async def handle_manager_block(request):
    """Block or unblock any manager. Owner-only.
    URL: POST /api/owner/managers/{tg_id}/{action:block|unblock}.

    For DB-managed users the block is stored as `blocked` on their
    owner_managers row. For env-managers (sourced from .env) we can't flip
    a row that doesn't exist, so we upsert a `blocked` entry into access_log
    instead — `require_owner` already checks `is_access_blocked()` before
    the env allow-list, so the next request from that user is denied.

    Owners are never blockable through this endpoint."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)
    try:
        tg_id = int(request.match_info["telegram_id"])
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)
    action = request.match_info.get("action", "")
    if action not in ("block", "unblock"):
        return web.json_response({"error": "invalid action"}, status=400, headers=CORS_HEADERS)
    if tg_id in OWNER_IDS:
        return web.json_response({"error": "cannot block an owner"}, status=409, headers=CORS_HEADERS)

    by = request["owner_id"]
    blocked_target = action == "block"
    is_env  = tg_id in MANAGER_IDS
    is_db   = await db.is_manager(tg_id) or await db.is_manager_blocked(tg_id)

    if blocked_target:
        # On block: flip DB row if it exists, AND mirror into access_log so
        # env-managers (no DB row) are also denied. Both checks run in
        # require_owner so either path is sufficient — we set both for
        # consistency in the UI.
        if is_db:
            await db.set_manager_blocked(tg_id, True, by=by)
        await db.upsert_access_block(tg_id, by=by)
    else:
        # On unblock: clear both DB row + access_log status.
        if is_db:
            await db.set_manager_blocked(tg_id, False, by=by)
        # If there's an access_log row, flip it back to 'pending' so it
        # doesn't block but stays in history. set_access_status is a no-op
        # for users who don't have a row, so calling it is safe.
        await db.set_access_status(tg_id, "pending", by=by)

    if not is_env and not is_db:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)

    log.info(f"[owner] {by} {action}ed user {tg_id} (env={is_env}, db={is_db})")
    return web.json_response({"ok": True, "telegram_id": tg_id, "blocked": blocked_target}, headers=CORS_HEADERS)


@require_owner
async def handle_access_log_list(request):
    """Return the access log. Optional ?status= filter (pending|blocked|approved).
    Owner-only — managers can't see who else tried to get in."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)
    status = request.query.get("status", "").strip()
    rows = await db.get_access_log(status=status if status else "")
    # Don't leak photo_url, ip, ua to anyone except owners — but since this
    # is owner-only already, we pass them through as-is.
    return web.json_response({"items": rows, "count": len(rows)}, headers=CORS_HEADERS)


@require_owner
async def handle_access_log_action(request):
    """Block/unblock/approve a logged user. Owner-only.
    URL: POST /api/owner/access-log/{tg_id}/{action:block|unblock|approve}."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)
    try:
        tg_id = int(request.match_info["telegram_id"])
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)
    action = request.match_info.get("action", "")
    status_map = {"block": "blocked", "unblock": "pending", "approve": "approved"}
    new_status = status_map.get(action)
    if not new_status:
        return web.json_response({"error": "invalid action"}, status=400, headers=CORS_HEADERS)
    if tg_id in OWNER_IDS:
        return web.json_response({"error": "cannot block an owner"}, status=409, headers=CORS_HEADERS)
    ok = await db.set_access_status(tg_id, new_status, by=request["owner_id"])
    if not ok:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    log.info(f"[owner] {request['owner_id']} set access {tg_id} → {new_status}")
    return web.json_response({"ok": True, "telegram_id": tg_id, "status": new_status}, headers=CORS_HEADERS)


@require_owner
async def handle_manager_remove(request):
    """Remove a DB-stored manager. Owner-only. Env-managers can't be removed
    here — they're sourced from AMBAR_MANAGER_IDS which is loaded at startup."""
    if not _can_manage_users(request["owner_id"]):
        return web.json_response({"error": "forbidden"}, status=403, headers=CORS_HEADERS)
    raw = request.match_info["telegram_id"]
    try:
        tg_id = int(raw)
    except (ValueError, TypeError):
        return web.json_response({"error": "invalid telegram_id"}, status=400, headers=CORS_HEADERS)
    if tg_id in MANAGER_IDS:
        return web.json_response(
            {"error": "env-managed", "hint": "remove from AMBAR_MANAGER_IDS env var and restart service"},
            status=409, headers=CORS_HEADERS,
        )
    removed = await db.remove_manager(tg_id)
    if not removed:
        return web.json_response({"error": "not found"}, status=404, headers=CORS_HEADERS)
    log.info(f"[owner] {request['owner_id']} removed manager {tg_id}")
    return web.json_response({"ok": True, "removed": tg_id}, headers=CORS_HEADERS)


_backfill_done = False

async def _backfill_delivery_times():
    """One-time migration: set updated_at on old delivered orders that lack it.

    Uses confirmed_at + eta as the best estimate; falls back to
    timestamp + 35 min when neither exists.  Runs once per process."""
    global _backfill_done
    if _backfill_done:
        return
    _backfill_done = True
    all_orders = await db.get_all_orders()
    patched = 0
    for oid, o in all_orders.items():
        if o.get("status") != "delivered":
            continue
        if o.get("updated_at"):
            continue
        placed = o.get("timestamp")
        if not placed:
            continue
        confirmed = o.get("confirmed_at")
        eta = int(o.get("eta") or 0)
        if confirmed and eta:
            try:
                t = datetime.fromisoformat(confirmed)
                est = t + timedelta(minutes=eta)
            except (ValueError, TypeError):
                est = None
        else:
            est = None
        if est is None:
            try:
                t0 = datetime.fromisoformat(placed)
                est = t0 + timedelta(minutes=max(eta, 35))
            except (ValueError, TypeError):
                continue
        await db.update_order(oid, updated_at=est.isoformat())
        patched += 1
    if patched:
        log.info(f"[owner] backfilled updated_at on {patched} delivered orders")


async def _monitor_quiet_hours():
    """Background loop: send/delete quiet-mode messages based on actual time.
    Runs every 60s. When a user enters their quiet window → send message.
    When they leave it → delete the message."""
    while True:
        await asyncio.sleep(60)
        if not OWNER_BOT_TOKEN:
            continue
        try:
            _db = db._db_or_none()
            if _db is None:   # Motor DB objects raise on bool() — must compare to None
                continue
            now_h = datetime.now(timezone.utc).astimezone(DUBAI_TZ).hour
            cursor = _db.owner_prefs.find(
                {"quiet.enabled": True},
                {"_id": 0, "owner_id": 1, "quiet": 1, "_quiet_msg_id": 1})
            docs = await cursor.to_list(length=200)
            for doc in docs:
                oid = doc.get("owner_id")
                q = doc.get("quiet", {})
                msg_id = doc.get("_quiet_msg_id")
                try:
                    from_h = int(str(q.get("from", "22:00")).split(":")[0])
                    to_h = int(str(q.get("to", "08:00")).split(":")[0])
                except (ValueError, TypeError):
                    continue
                if from_h >= to_h:
                    in_quiet = (now_h >= from_h or now_h < to_h)
                else:
                    in_quiet = (from_h <= now_h < to_h)

                if in_quiet and not msg_id:
                    # Entering quiet hours — send message
                    try:
                        result = await tg_send(OWNER_BOT_TOKEN, oid,
                            f"🔇 *Тихий режим*\n"
                            f"Уведомления отключены до {q.get('to', '08:00')}",
                            parse_mode="Markdown")
                        if result and result.get("ok"):
                            await db.set_quiet_msg_id(oid, result["result"]["message_id"])
                    except Exception as e:
                        log.error(f"[quiet-monitor] send to {oid} failed: {e}")
                elif not in_quiet and msg_id:
                    # Leaving quiet hours — delete message
                    try:
                        await tg_delete(OWNER_BOT_TOKEN, oid, msg_id)
                        await db.set_quiet_msg_id(oid, None)
                    except Exception as e:
                        log.error(f"[quiet-monitor] delete for {oid} failed: {e}")
        except Exception as e:
            log.error(f"[quiet-monitor] check failed: {e}")


async def _monitor_pending_orders():
    """Background loop: fire timing.notAccepted5 for orders pending > 5 min."""
    _alerted = set()
    while True:
        await asyncio.sleep(60)
        try:
            all_orders = await db.get_all_orders()
            now = datetime.now(timezone.utc)
            for oid, o in all_orders.items():
                if o.get("status") != "pending" or oid in _alerted:
                    continue
                # Заказ, застрявший на анкете верификации, «не принят» не
                # потому, что оператор проспал: его операторам и не показали.
                # О таких говорит verify_nag — своим текстом и операторам тоже.
                if o.get("pending_verification"):
                    continue
                ts = o.get("timestamp")
                if not ts:
                    continue
                try:
                    placed = datetime.fromisoformat(ts).replace(tzinfo=timezone.utc)
                except (ValueError, TypeError):
                    continue
                wait_min = (now - placed).total_seconds() / 60
                if wait_min >= 5:
                    _alerted.add(oid)
                    await notify_owners("timing.notAccepted5",
                        f"⏱ *Заказ не принят {int(wait_min)} мин*\n"
                        f"Заказ #{oid}\n"
                        f"Клиент: {o.get('customer_name','—')}\n"
                        f"Сумма: {o.get('total',0)} AED")
            _alerted -= {oid for oid in _alerted if all_orders.get(oid, {}).get("status") != "pending"}
        except Exception as e:
            log.error(f"[monitor] pending check failed: {e}")


# ── Архив важных событий ───────────────────────────────────────────────────
# Переписка с ботом теперь недолговечна: свипер стирает её на 47-м часу, а по
# тревоге не остаётся ничего. Чтобы это не значило «потеряли», важные события
# лежат здесь — с поиском и выгрузкой в файл, который переживёт что угодно.

@require_owner
async def handle_archive(request):
    import owner_archive as oa
    q = request.query
    text = (q.get("q") or "").strip()[:80]
    grp = (q.get("group") or "").strip()
    keys = None
    if grp and grp != "all":
        keys = dict(oa.GROUPS).get(grp) or []
    elif (q.get("scope") or "important") != "all":
        keys = oa.IMPORTANT
    try:
        limit = min(int(q.get("limit", "40")), 200)
        offset = max(int(q.get("offset", "0")), 0)
    except (TypeError, ValueError):
        limit, offset = 40, 0
    rows, total = await db.notifications_search(
        keys=keys, q=text, frm=(q.get("from") or "").strip(),
        to=(q.get("to") or "").strip(), limit=limit, offset=offset)
    for r in rows:
        r["group"] = oa.group_of(r.get("event_key", ""))
        r["title"] = oa.title_of(r.get("event_key", ""))
    return web.json_response(
        {"items": rows, "total": total, "offset": offset,
         "groups": [g for g, _ in oa.GROUPS]},
        headers=CORS_HEADERS)


@require_owner
async def handle_archive_export(request):
    """Одноразовая ссылка на файл. Ссылку открывает браузер, а он про initData
    ничего не знает — поэтому право на выгрузку кладём в короткоживущий токен."""
    import secrets
    try:
        body = await request.json()
    except Exception:
        body = {}
    now = datetime.now(timezone.utc)
    token = secrets.token_urlsafe(24)
    await db.export_token_put(token, {
        "owner_id": request["owner_id"],
        "from": (body.get("from") or "").strip(),
        "to": (body.get("to") or "").strip(),
        "exp": (now + timedelta(minutes=20)).isoformat(),
        "at": now.isoformat(),
    })
    # Отдаём путь, а не адрес: панель знает, с какого хоста она пришла, а
    # угадывать его по переменным окружения — как раз тот случай, когда
    # ссылка однажды уедет на другой домен и молча перестанет открываться.
    path = f"/api/owner/archive/file?t={token}"
    proto = request.headers.get("X-Forwarded-Proto", "https")
    host = request.headers.get("Host", "")
    name = f"AMBAR-arhiv-{now.astimezone(timezone(timedelta(hours=4))).strftime('%Y-%m-%d')}.html"
    log.info(f"[archive] выгрузка для {request['owner_id']}")
    return web.json_response(
        {"path": path, "url": (f"{proto}://{host}{path}" if host else path), "name": name},
        headers=CORS_HEADERS)


async def handle_archive_file(request):
    """Сам файл. Открывается по токену: обычной авторизации у браузера нет."""
    import owner_archive as oa
    token = (request.query.get("t") or "").strip()
    doc = await db.export_token_get(token) if token else None
    if not doc:
        return web.Response(status=404, text="not found")
    try:
        if datetime.fromisoformat(doc["exp"]) < datetime.now(timezone.utc):
            return web.Response(status=410, text="link expired")
    except Exception:
        return web.Response(status=410, text="link expired")

    rows, _ = await db.notifications_search(
        keys=oa.IMPORTANT, frm=doc.get("from", ""), to=doc.get("to", ""),
        limit=5000, offset=0)
    who = ""
    try:
        u = await db.get_user(int(doc.get("owner_id") or 0)) or {}
        who = (u.get("first_name") or "").strip()
    except Exception:
        pass
    html = oa.render_html(rows, frm=doc.get("from", ""), to=doc.get("to", ""),
                          generated_by=who)
    fname = f"AMBAR-arhiv-{datetime.now(timezone(timedelta(hours=4))).strftime('%Y-%m-%d')}.html"
    return web.Response(
        body=html.encode("utf-8"), status=200,
        headers={"Content-Type": "text/html; charset=utf-8",
                 "Content-Disposition": f'attachment; filename="{fname}"',
                 "Cache-Control": "no-store"})


# Прикрытие: сообщение, которое остаётся в пустом чате вместо переписки.
# Пустой чат с ботом сам по себе выглядит странно — «почему тут ничего нет?» —
# а чат с приглашением в игру не выглядит никак. Текст нарочно бытовой, без
# следов фирменного стиля: это не наше приложение, это просто игра.
COVER_TEXT = (
    "🎮 *BLOCK STAR — классический тетрис*\n\n"
    "Тот самый: фигуры падают, ряды исчезают, скорость растёт. "
    "Без регистрации, без интернета, без рекламы.\n\n"
    "Управление одной рукой, партия занимает пару минут — "
    "как раз чтобы скоротать ожидание.\n\n"
    "Рекорд сохраняется. Побейте свой."
)


async def _cover_send(oid: int) -> None:
    """Положить в опустевший чат приглашение в игру."""
    if not OWNER_BOT_TOKEN:
        return
    kb = {"inline_keyboard": [[{
        "text": "▶️ Играть",
        "web_app": {"url": os.getenv("OWNER_WEBAPP_URL", "https://owner.ambar-delivery.com/")},
    }]]}
    img = Path(__file__).parent / "cover_game.jpg"

    async def _try(markup):
        if img.exists():
            return await tg_send_photo_bytes(OWNER_BOT_TOKEN, oid, img.read_bytes(),
                                             COVER_TEXT, parse_mode="Markdown",
                                             reply_markup=markup)
        return await tg_send(OWNER_BOT_TOKEN, oid, COVER_TEXT,
                             parse_mode="Markdown", reply_markup=markup)

    res = None
    try:
        res = await _try(kb)
        # Кнопку с мини-аппом телеграм принимает не в любом окружении. Отказ
        # из-за неё не должен оставлять чат вовсе без прикрытия: тогда шлём
        # то же самое без кнопки.
        if not (res or {}).get("ok"):
            log.warning(f"[owner] прикрытие с кнопкой отклонено: "
                        f"{(res or {}).get('description')}")
            res = await _try(None)
    except Exception as e:
        log.error(f"[owner] прикрытие не отправлено: {e}")
        return
    mid = ((res or {}).get("result") or {}).get("message_id")
    if mid:
        # Из реестра убираем: это сообщение живёт по своим правилам — его
        # снимает выход из режима, а не почасовой чистильщик.
        try:
            await db.owner_msg_drop(int(oid), int(mid))
            await db.set_cover_msg_id(int(oid), int(mid))
        except Exception as e:
            log.error(f"[owner] прикрытие не запомнено: {e}")


async def _cover_drop(oid: int) -> None:
    """Снять приглашение в игру: режим выключен, чат снова рабочий."""
    try:
        mid = await db.get_cover_msg_id(int(oid))
    except Exception:
        mid = None
    if not mid:
        return
    try:
        await tg_delete(OWNER_BOT_TOKEN, oid, mid)
    except Exception as e:
        log.error(f"[owner] прикрытие не снято: {e}")
    try:
        await db.set_cover_msg_id(int(oid), None)
    except Exception:
        pass


@require_owner
async def handle_owner_panic(request):
    """Штора опущена — переписки с ботом больше нет, вместо неё игра.

    Ответ пустой и мгновенный: панель прячется, и никаких «готово» на экране
    появиться не должно. Данные остаются в архиве."""
    import owner_sweep
    oid = request["owner_id"]
    try:
        body = await request.json()
    except Exception:
        body = {}
    on = body.get("on", True) is not False
    # Первым делом — запись, что человек спрятан: чат чистится не мгновенно, а бот
    # с этой минуты не должен ни звонить, ни писать о сообщениях (call_routes.hidden).
    # Не записалось — ответ с ошибкой, и страница скажет ещё раз (hideTell).
    новое = await db.panic_set(f"star:{oid}", on, datetime.now(timezone.utc).isoformat(), {"kind": "star"},
                               str(body.get("press") or "")[:40])
    if on and not новое:                     # повтор: чат уже чистят
        return web.json_response({"ok": True}, headers=CORS_HEADERS)
    if not on:
        await _cover_drop(oid)
        log.info(f"[owner] штора снята у {oid}")
        return web.json_response({"ok": True}, headers=CORS_HEADERS)
    try:
        n = await owner_sweep.wipe_chat(int(oid))
        log.warning(f"[owner] штора у {oid}: убрано сообщений {n}")
    except Exception as e:
        log.error(f"[owner] чат не почищен: {e}")
    await _cover_send(oid)
    # Второй заход — всё, что ниже прикрытия, диапазоном номеров. Это ловит
    # то, чего в реестре не было. Ответ не ждёт: панель уже спряталась.
    try:
        if not await db.panic_get(f"star:{oid}"):
            await _cover_drop(oid)           # вышел раньше, чем чат дочистился: прикрывать уже нечего
        cover = await db.get_cover_msg_id(int(oid))
        if cover:
            async def _below():
                m = await owner_sweep.wipe_below(int(oid), int(cover))
                log.warning(f"[owner] штора у {oid}: диапазоном ещё {m}")
            asyncio.create_task(_below())
    except Exception as e:
        log.error(f"[owner] штора, диапазон: {e}")
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


# ── Чек-лист смены ─────────────────────────────────────────────────────────
# У старшего и у смены разные часы, и в этом вся сложность. Смена операторов и
# водителей идёт с 12:00 до 06:00 — это ровно рабочие сутки системы. Старший
# работает с 06:00 до часу-двух ночи, то есть его день пересекает границу
# суток и делится надвое:
#
#   06:00 → 12:00   хвост вчерашних суток — он их закрывает
#   12:00 → 02:00   начало сегодняшних   — он их открывает и ведёт
#   02:00 → 06:00   смена работает без него
#
# Отсюда три блока, а не два: утренний (закрыть), дневной (открыть) и
# «перед уходом» — то, что нельзя оставлять на ночь, когда решать некому.
#
# Галочка ставится сама везде, где её можно вывести из данных. Руками — только
# то, чего система не видит: деньги на руках, разговор с человеком, решение по
# норме. Иначе чек-лист превращается в форму, которую заполняют не глядя.
#
# Невыполненное не исчезает в полдень: пункт уходящих суток остаётся с пометкой
# «долг». Список, который забывает, — способ забыть.

CHK_MANUAL = {"cash", "order_sent", "norms"}     # эти система знать не может
SHIFT_END_HOUR = 6        # смена операторов и водителей кончается в шесть утра
CHK_NIGHT_HOUR = 22       # с этого часа показываем «перед уходом»


def _chk_item(iid, title, hint, done, *, go="", n=0, manual=False, warn=False):
    return {"id": iid, "t": title, "s": hint, "done": bool(done),
            "manual": manual, "go": go, "n": n, "warn": warn}


async def _chk_shift(day: str):
    """Открытые и закрытые районы за сутки.

    Открытым район считается, только когда его открыл оператор И каждый
    водитель, отмеченный на смене, сам открыл смену в своём приложении
    (владелец, 10 сен 2026): отметка оператора — «его ждут», открытие —
    «он вышел». Отмеченный домашним ничего открывать не должен. Кого ещё
    ждём — в waiting, по районам.

    Закрытым — так же: район закрыл оператор И каждый водитель района,
    открывший свою смену, её закрыл (владелец, 11 дек 2026: «почему в чек
    листе сейчас водители ещё смену не закрыли все, а уже пишет, что все 5
    закрылись районов»). Оператор закрывает район первым, водитель свою
    смену — после; раньше счёт останавливался на операторе, и строка писала
    «все 5 районов закрылись», пока водители ещё закрывались. Район водителя
    — по реестру, как у «Сбора» (_cash_live): там район с незакрытой сменой
    водителя тоже «смена идёт». Кто не закрыл — в left, по районам; у района,
    который оператор ещё не закрыл, водителей не называем: им закрываться
    ещё рано."""
    try:
        closed = await db.shifts_for_day(day)
        opens = await db.shift_opens_for_day(day)
    except Exception as e:
        log.warning(f"[chk] смены за {day}: {e}")
        closed, opens = {}, {}
    try:
        days = {(d.get("driver") or "").strip(): d for d in await db.get_driver_days(day)}
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] дни водителей за {day}: {e}")
        days = {}
    try:
        await staff.sync()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] перестановка не прочитана: {e}")
    total = len(OFFICE_IDS)
    try:
        home = {str(d.get("name") or "").strip(): d.get("district") or "" for d in staff.all_drivers()}
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] районы водителей не прочитаны: {e}")
        home = {}
    left = {}
    for n, d in days.items():
        if d.get("shift_open_at") and not d.get("shift_close_at") and closed.get(home.get(n)):
            left.setdefault(home[n], []).append(n)
    left = {o: sorted(left[o]) for o in OFFICE_IDS if left.get(o)}
    n_closed = sum(1 for o in OFFICE_IDS if closed.get(o) and o not in left)
    n_open, waiting = 0, {}
    for o in OFFICE_IDS:
        op = opens.get(o)
        if not op:
            continue
        # Кого ждём: отмеченные при открытии смены и отмеченные рабочими в
        # дне водителя из состава района. Отмеченный домашним — не ждём.
        need = {n for n, w in (op.get("drivers") or {}).items() if w}
        for n in staff.here(staff.DISTRICT_DRIVERS.get(o) or []):
            if (days.get(n) or {}).get("working") is True:
                need.add(n)
        need = {n for n in need if (days.get(n) or {}).get("working") is not False}
        missing = sorted(n for n in need if not (days.get(n) or {}).get("shift_open_at"))
        if missing:
            waiting[o] = missing
        else:
            n_open += 1
    crew_ok = sum(1 for o in OFFICE_IDS if (opens.get(o) or {}).get("drivers"))
    last_at = max([str((closed.get(o) or {}).get("closed_at") or "")
                   for o in OFFICE_IDS] or [""])
    return {"total": total, "closed": n_closed, "open": n_open,
            "crew": crew_ok, "closed_at": last_at, "waiting": waiting, "left": left}


async def _chk_orders(day_start, day_end):
    """Заказы суток: сколько ещё в пути и сколько просьб водителей без ответа."""
    day = day_start.strftime("%Y-%m-%d")
    try:
        orders = list((await db.orders_from(_bizday.since_utc(day))).values())
    except Exception as e:
        log.warning(f"[chk] заказы за сутки: {e}")
        return {"route": 0, "req": 0}
    route = req = 0
    for o in orders:
        if _order_day(o) != day:
            continue
        if o.get("status") == "approved":
            route += 1
        r = o.get("driver_req") or {}
        if r.get("status") == "open":
            req += 1
    return {"route": route, "req": req}


# ── перенос несобранной выручки ─────────────────────────────────────────────
# Владелец, 19 сен 2026: «пусть в сборе выручки будет кнопка „соберу завтра“, и
# программа аккумулирует всю выручку, что он вчера не забрал, — на следующий
# день он забирает выручку за два дня»; «даже если не нажал, но за всю смену
# не нажал, что забрал, — всё равно на следующий день писать, что надо собрать
# то, что вчера не собрал». Поэтому переносится всё, что не отмечено
# «Получил», — кнопка «Соберу завтра» только говорит, что это решение, а не
# забыли (строка чек-листа за день тогда не горит). Переносится по районам:
# деньги лежат у водителей района. Копится, пока район не отметят «Получил» —
# отметка закрывает и все перенесённые дни (via — день, которым их получили).
# С этой смены: раньше «Получил» почти не отмечали (с 5 по 18 сен — два дня
# из четырнадцати), и перенос с начала времён показал бы две недели выручки,
# давно сданной руками. Выручка в книге «Финансов» остаётся в своём дне.
#
# 27 сен 2026 обнулено по просьбе владельца: «обнули сборы выручки и
# распределение, это теперь будет считаться с сегодняшнего дня, этими
# функциями никто не пользовался». И правда: ни одной отметки «Получил» в
# базе не было, а экран показывал восемь дней накопленного с 19-го.
#
# 2 окт 2026 обнулено ещё раз: владелец внёс сейф по состоянию на 30 сентября
# руками («заполним сейф на положение по 30 сентября… и обнули сбор выручки на
# сейчас») — всё, что копилось в сборе за сентябрь, уже лежит в этих числах.
# Сбор идёт со смены 1 октября.
CASH_CARRY_FROM = "2026-10-01"
CASH_CARRY_MAX = 31


async def _cash_amounts(day: str, orders: list) -> dict:
    """{район: наличные, чай, расход, выручка, …} за учётный день — та же
    арифметика, что в итогах смены водителя (cash_math). orders — доставленные
    заказы хотя бы с начала этого дня."""
    import expense_routes as _exp
    import config_staff as _staff
    import cash_math
    import cash_driver
    # Заказ — в районе, за которым закреплён отвёзший его водитель
    # (cash_driver.homes), а не в районе заказа: деньги у водителя, и сумма
    # района — сумма того, что сдали его водители (владелец, 8 дек 2026: «есть
    # с — общая сумма. она из двух водителей, один сдал а, другой б»). Заказ
    # без водителя или с водителем, ни за каким районом не закреплённым, — в
    # своём районе: район водителю не подбирается.
    home = cash_driver.homes()
    by_o: dict = {o: [] for o in OFFICE_IDS}
    for o in orders:
        if o.get("status") != "delivered":
            continue
        if _order_day(o) != day:
            continue
        oid = home.get(str(o.get("driver") or "").strip()) or o.get("office_id") or ""
        if oid in by_o:
            by_o[oid].append(o)
    try:
        saved = {r.get("driver"): r for r in await db.get_driver_days(day)}
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] расходы за {day}: {e}")
        saved = {}
    out = {}
    for oid in OFFICE_IDS:
        dl = by_o.get(oid, [])
        # Наличные — что водители физически держат (по расчёту, валюта — по
        # курсу заказа), без «без оплаты»; чай — как в «Обзоре», со всех
        # доставленных заказов района (19 сен 2026, та же арифметика, что в
        # итогах смены водителя: cash_math).
        cash_orders = [o for o in dl if cash_math.pays_cash(o)]
        cash = int(round(sum(cash_math.order_money(o)["aed"] for o in cash_orders)))
        # Заказы в долг: товар уехал, денег за них никто не брал. В кассу они
        # не идут, но сумму сбора объясняют — иначе и старший, и водитель
        # считают недостачу (владелец, 21 сен 2026).
        долг = [o for o in dl if str(o.get("payment_method") or "").lower() == "debt"]
        debt = int(round(sum(float(o.get("total") or 0) for o in долг)))
        tips = sum(cash_math.order_tea(o) for o in dl)
        fx: dict = {}
        for o in cash_orders:
            m_ = cash_math.order_money(o)
            if m_["fx"]:
                code, amount = m_["fx"]
                x = fx.setdefault(code, {"code": code, "sym": cash_math.FX_SYM.get(code, code),
                                         "amount": 0.0, "aed": 0.0})
                x["amount"] = round(x["amount"] + amount, 2)
                x["aed"] = round(x["aed"] + m_["aed"], 2)
        # Питание и расходы — только водителей, закреплённых за районом
        # (владелец, 8 дек 2026: «расходы и питание водителя и вобще учет
        # смены считаются ТОЛЬКО за тем районом куда его закрепили программно»).
        team = [d for d in _staff.all_drivers() if d.get("district") == oid]
        # Ученики (trainee.py): запись дня ученика несёт район сама — район
        # наставника в тот день. Она считается в том районе и только там: у
        # водителя, который в тот день ещё был учеником, запись за его
        # нынешним районом не идёт.
        день = [(d["name"], {} if (saved.get(d["name"]) or {}).get("trainee") else (saved.get(d["name"]) or {}))
                for d in team]
        ученики = sorted(str(n or "") for n, r in saved.items()
                         if r.get("trainee") and r.get("district") == oid)
        день += [(n, saved[n]) for n in ученики]
        items, spend, pending, spend_card = [], 0, 0, 0
        for кто, r in день:
            w = r.get("working")
            meal = _staff.meal_of(r)
            # у ученика выключенный день (meal_off) — ни строки, ни расхода
            if w is not None and (meal or not r.get("trainee")):
                spend += meal
                items.append({"id": "", "kind": "meal", "kind_t": "Питание", "who": кто,
                              "amount": meal, "at": "", "status": "approved",
                              "note": "ученик" if r.get("trainee") else ("на смене" if w else "дома"),
                              "photo": False})
            for e in r.get("extras") or []:
                st = str(e.get("status") or "approved")
                amt = _exp._signed(e)
                card = _exp.is_card(e)
                # Заказ в долг — строка видна старшему, но денег не двигает: по
                # такому заказу наличных не брали, а в выручку дня он посчитан
                # (владелец, 20 сен 2026). Поэтому и в «ждут решения» не идёт —
                # сбор выручки из-за него не стоит.
                # Бутылка охране (код с крышки) — списана со склада, наличных не
                # трогала: показываем строкой, из сдачи не вычитаем (3 окт 2026).
                бутылка = _exp.is_bottle(e)
                мимо = bool(e.get("nocash")) or бутылка
                if st == "approved" and not мимо:
                    if card:
                        spend_card += amt
                    else:
                        spend += amt
                elif st == "pending" and not card and not мимо:
                    pending += amt
                items.append({"id": e.get("id") or "", "kind": e.get("kind") or "other",
                              "kind_t": e.get("kind_t") or _exp._kind(e).get("t", "Что-то ещё"),
                              "who": кто, "amount": amt, "at": str(e.get("at") or ""),
                              "status": st, "note": str(e.get("comment") or "")[:80],
                              "pay": "card" if card else ("cash" if e.get("pay") == "cash" else ""),
                              "nocash": мимо, "bottle": бутылка,
                              "photo": bool(e.get("photo") or e.get("thumb") or e.get("car_photo"))})
        # Питание — первой строкой, без времени: это плата за день, а не событие;
        # дальше траты по времени.
        items.sort(key=lambda x: (x["at"] != "", x["at"]))
        fx_aed = sum(v["aed"] for v in fx.values())
        out[oid] = {"orders": len(dl), "cash": cash, "tips": tips, "spend": spend,
                    "debt": debt, "debt_n": len(долг),
                    "spend_card": spend_card, "spend_pending": pending,
                    "fx": sorted(fx.values(), key=lambda v: v["code"]), "items": items,
                    "operator": (team[0].get("operator") if team else "") or "",
                    # Показываем только тех, кто сегодня здесь: уехавший денег
                    # не возит (владелец, 27 сен 2026). На расчёт это не
                    # влияет — team выше остаётся полным, иначе расходы
                    # уехавшего выпали бы из района.
                    "drivers": [d["name"] for d in team
                                if not _staff.is_away(d["name"])],
                    # ученики района в этот день — с питанием; строками идут в cash_driver.rows
                    "trainees": [n for n in ученики if _staff.meal_of(saved[n])],
                    # Выручка — без чая: чай сидит в цене бутылки и сдаётся
                    # отдельной пачкой (владелец, 19 сен 2026: «две пачки —
                    # выручка и чай»).
                    "net": cash - tips - spend,
                    # Сколько водители района сдают за день — обе пачки,
                    # выручка и чай, ровно сумма их «Сдал» (cash_driver.rows:
                    # shift_recon.cash_app — без валюты и своего, ждущий
                    # решения расход уже вычтен). Владелец, 8 дек 2026: «это же
                    # простое а+б». Это число стоит у дня в «Сборе выручки», с
                    # ним сверяется «Сдали по факту».
                    "hand": int(round(cash - fx_aed)) - spend - pending,
                    # Нечего собирать — ни наличных, ни расхода, ни чая.
                    "empty": not cash and not spend and not tips}
    return out


async def _cash_from() -> str:
    """С какого дня считается сбор: не раньше CASH_CARRY_FROM и не раньше дня
    старта учёта (fin_start, владелец 14 окт 2026: чистый старт — несобранное
    до него уже лежит в пересчёте сейфа)."""
    import fin_start
    return max(CASH_CARRY_FROM, await fin_start.get() or "")


def _cash_back_days(day: str, since: str = "") -> list:
    """Дни, откуда может приехать несобранное: вчера, позавчера… не раньше
    начала переноса и не дальше месяца."""
    from datetime import date as _date
    since = max(since or "", CASH_CARRY_FROM)
    try:
        d0 = _date.fromisoformat(day)
    except ValueError:
        return []
    out = []
    for i in range(1, CASH_CARRY_MAX + 1):
        d = (d0 - timedelta(days=i)).isoformat()
        if d < since:
            break
        out.append(d)
    return out


def _cash_chain(day: str, oid: str, back: list, marks: dict) -> list:
    """Дни района, чья выручка едет в этот день: назад от вчера до начала
    переноса, кроме дней, где её уже получили (полученные именно этим днём —
    via — в нём и числятся). Пустые дни отсеет подсчёт.

    Полученный день цепочку не рвёт, а пропускается (владелец, 4 ноя 2026:
    «сделай возможность возвращать выручку назад»). Раньше цепочка
    обрывалась на первом полученном дне, и день старше него, у которого
    отметку сняли, с текущих страниц был не виден: деньги пропадали с
    экрана вместе с ним — так 1 ноя 29 октября пришлось забирать со
    страницы 30-го. Забранный именно за день (solo, 28 сен 2026) не рвал
    её и раньше. Старая отметка на весь день по-прежнему обрывает: до неё
    отметок по районам не было вовсе."""
    out = []
    for d in back:
        mk = marks.get(d) or {}
        m = mk.get(f"cash:{oid}") or {}
        if (mk.get("cash") or {}).get("done") and not m.get("via"):
            break                                            # старая отметка на весь день
        if m.get("done"):
            if m.get("via") == day:
                out.append(d)
            continue
        out.append(d)
    return out


async def _cash_fact(day: str, oid: str, hand: int, marks_all: dict) -> dict:
    """«Сдали по факту» за ОДИН день по району (владелец, 24 окт 2026: «по
    каждому району за каждый день указать, сколько денег реально сдали, и
    видеть остаток»). Отметка cashfact лежит в своём дне, и книга того дня
    берёт её же (shift_recon.book_gaps). Разница с приложением в отметке
    освежается: заказы могли поменяться после того, как число вписали.

    hand — сколько водители района сдают за день по приложению, обе пачки
    (_cash_amounts → hand; с 8 дек 2026, до того — одна выручка без чая):
    вписывают то, что посчитали руками, а руками считают всё, что сдали."""
    m = (marks_all.get(day) or {}).get(f"cashfact:{oid}") or {}
    fact = m.get("fact")
    if fact is None:
        return {"fact": None, "fact_at": ""}
    gap = int(fact) - int(hand)
    if m.get("gap") != gap:
        try:
            await db.checklist_put(day, f"cashfact:{oid}", {**m, "gap": gap})
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] разница факта {day} {oid}: {e}")
    return {"fact": int(fact), "fact_at": str(m.get("at") or "")}


async def _cash_live(day: str) -> dict:
    """{район: [кто ещё на смене]} — районы, чья смена за эти сутки ещё идёт
    (владелец, 4 ноя 2026: «в сборе выручки её можно забрать не только с
    закрытых смен, но и с текущей, это неправильно»; «в начале дня, пока мы в
    минусе на 920 дирхам, оно вычитает из выручки те деньги из закрытых
    смен»). Деньги такой смены не окончательны — водители ещё возят и
    тратят, — поэтому в сбор они не входят и получить их нельзя: придут сюда,
    когда смену закроют.

    Смена района идёт, пока оператор открыл район и не закрыл (shift_opens без
    shift_days) или хоть один водитель района открыл свою смену и не закрыл
    (shift_open_at без shift_close_at — оператор закрывает район первым,
    водитель свою после). Имена даём только во втором случае: район закрыт,
    держит смену один человек — его и назвать; пока район открыт, на смене
    все, и перечислять их незачем.

    Только для сегодняшних суток: прошлые отработаны по определению — после
    десяти утра в старом дне работать нельзя (needs_shift смотрит на
    сегодняшний), а забытое закрытие не должно запереть деньги навсегда."""
    import config_staff as _staff
    try:
        opens = await db.shift_opens_for_day(day)
        closed = await db.shifts_for_day(day)
        days = await db.get_driver_days(day)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] смены за {day}: {e}")
        return {}
    district = {str(d.get("name") or ""): d.get("district") or "" for d in _staff.all_drivers()}
    out = {}
    for oid in OFFICE_IDS:
        on = sorted(str(r.get("driver") or "") for r in days
                    if r.get("shift_open_at") and not r.get("shift_close_at")
                    and district.get(str(r.get("driver") or "")) == oid)
        op_open = oid in opens and oid not in closed
        if op_open or on:
            out[oid] = [] if op_open else on
    return out


def cash_split(amounts: dict, marks: dict) -> tuple[list, list]:
    """Готовность дня к распределению — (ждём, получили): коды районов, где за
    день было что брать (суммы района не empty). Район сдал, когда стоит
    «Получил» по нему (cash:<oid>) или старая отметка на весь день (cash).
    День готов, когда ждать некого.

    Одна проверка на всех (владелец, 27 ноя 2026: «за несобранную смену нельзя
    давать распределять выручку», «сделай замок в обоих»): готовность дней на
    странице сбора (cash_round → days), флаг cash_ready/cash_wait у ждущего дня
    в книге (finance_routes.build) и отказ подтвердить такой день откуда бы то
    ни было (finance_routes.handle_day_ok)."""
    legacy = bool((marks.get("cash") or {}).get("done"))
    wait, got = [], []
    for oid in OFFICE_IDS:
        p = amounts.get(oid) or {}
        if not p or p.get("empty"):
            continue
        ok = legacy or bool((marks.get(f"cash:{oid}") or {}).get("done"))
        (got if ok else wait).append(OFFICE_CODES.get(oid, oid))
    return wait, got


async def cash_wait(day: str, orders: list | None = None, marks: dict | None = None) -> tuple[list, list]:
    """cash_split за один день: суммы районов — _cash_amounts по доставленным
    заказам этих суток, отметки — чек-лист дня. Заказы и отметки можно отдать
    готовыми, если они уже прочитаны."""
    if orders is None:
        since, until = _bizday.window_utc(day, day)
        orders = await db.orders_between(since, until)
    if marks is None:
        marks = (await db.checklist_many([day])).get(day) or {}
    return cash_split(await _cash_amounts(day, orders), marks)


async def cash_round(day: str) -> dict:
    """Сбор денег по районам за учётный день.

    На каждый район — что водители везут в кассу наличными, чай операторов и
    расход за смену (питание и согласованные разовые). Старший забирает две
    пачки: выручку = наличные − чай − расход и чай (19 сен 2026, как в
    «Обзоре»: чай сидит в цене бутылки). Разовые, оплаченные безналом (18 сен
    2026), наличных не тронули и не вычитаются — они отдельно, spend_card. Отметка «собрано» стоит на районе, а не на дне: деньги
    сдают по одному, и старший заходит сюда несколько раз за смену. Задача в
    чек-листе выполнена, когда собраны все районы, где было что собирать.

    Несобранное за прошлые дни (с CASH_CARRY_FROM) едет сюда же — carry по
    району, и «выручка» / «чаевые» района — вместе с ним (net_all, tips_all):
    столько старший и забирает. later — «Соберу завтра».

    Смена района ещё идёт (shift = open, _cash_live) — сегодняшних денег в
    сборе нет: ни в выручке района, ни в итогах, ни в «нужно получить»; район
    везёт только перенос, и «получил» здесь — перенос забран (каждый день
    помечен solo, сегодняшней отметки нет — got). Сегодняшние суммы (net,
    cash, spend, items) у такого района отдаются как есть, но нигде не
    складываются (владелец, 4 ноя 2026)."""
    today = _biz_date(_now_dubai()).isoformat()
    back = _cash_back_days(day, await _cash_from())
    # День раньше начала учёта (fin_start, владелец 16 окт 2026: «сбор выручки
    # как будто начинается с сегодняшнего дня, всё остальное уже собрано»):
    # получать нечего, суммы не показываем — они в открытии сейфа.
    import fin_start
    before = fin_start.before(day, await fin_start.get())
    if before:
        back = []
    try:
        marks_all = await db.checklist_many([day] + back)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] отметки: {e}")
        marks_all = {}
    marks = marks_all.get(day) or {}
    chains = {oid: _cash_chain(day, oid, back, marks_all) for oid in OFFICE_IDS}
    # Дни, забранные ПОИМЕННО (solo) с этого дня (с других дней — на своих
    # экранах, как via): цепочку не рвут, в перенос не идут. Строками на
    # карточке района их с 11 дек 2026 нет — в списке только то, что ещё
    # получать, отметку снимает «История сбора»; по ним got, empty, done_at.
    solo = {oid: [d for d in back
                  if ((marks_all.get(d) or {}).get(f"cash:{oid}") or {}).get("solo") == day]
            for oid in OFFICE_IDS}
    # Дни с начала переноса, чьё распределение в книге ещё не согласовано
    # (владелец, 20 окт 2026: «распределить любые собранные суммы»): забранные
    # «именно за день» с другой страницы иначе не нашлись бы — здесь они
    # готовыми, пока не согласуют; согласованные уходят с экрана.
    try:
        agreed = ({d: bool((r or {}).get("ok")) for d, r in (await db.fin_days_get(min(back), max(back))).items()}
                  if back else {})
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] согласованные дни: {e}")
        agreed = {}
    open_days = {d for d in back if not agreed.get(d)}
    need_days = sorted({d for ch in chains.values() for d in ch}
                       | {d for s in solo.values() for d in s} | open_days)
    since = min(need_days) if need_days else day
    try:
        orders = [] if before else list((await db.orders_from(_bizday.since_utc(since))).values())
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] заказы с {since}: {e}")
        orders = []
    today_amounts = await _cash_amounts(day, orders)
    if before:
        # и расходы водителей того дня (питание, разовые) — тоже до учёта
        for a in today_amounts.values():
            a.update(cash=0, tips=0, spend=0, debt=0, debt_n=0, spend_card=0, spend_pending=0,
                     fx=[], items=[], net=0, hand=0, empty=True)
    past = {d: await _cash_amounts(d, orders) for d in need_days}
    # Чья смена ещё идёт — только у сегодняшних суток (прошлые отработаны).
    live = await _cash_live(day) if day == today and not before else {}
    # Строки водителей — складка «Водители» под КАЖДЫМ днём на карточке
    # (владелец, 30 окт 2026: «раскрыть и посмотреть, какой водитель сколько
    # сдал по факту»; «я должен видеть, сколько кто должен был сдать, на самой
    # странице сбора, просто разворачивая эту инфу» — его снимок: деньги на
    # карточке вчерашние, перенос, а складка считалась только по сегодняшнему
    # дню, где заказов ещё нет). Считаются за дни, что попадут на карточки:
    # день страницы, перенос и забранные поимённо; все, кто работал, со
    # сверкой или без неё (cash_driver.rows). До начала учёта строк нет — там
    # и сумм нет.
    fold_days = set() if before else ({day} | {d for ch in chains.values() for d in ch}
                                       | {d for s in solo.values() for d in s})
    drows: dict = {}
    for d in sorted(fold_days):
        try:
            import cash_driver
            drows[d] = await cash_driver.rows(d, orders)
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] водители за {d}: {e}")
            drows[d] = {}

    def _drv(d: str, oid: str) -> list:
        return (drows.get(d) or {}).get(oid) or []
    legacy = bool((marks.get("cash") or {}).get("done"))     # старая отметка на весь день
    out, done_n, need_n, later_n = [], 0, 0, 0
    net_total = tips_total = cash_total = spend_total = carry_total = 0
    for oid in OFFICE_IDS:
        a = today_amounts[oid]
        carry = []
        for d in chains[oid]:
            p = past[d][oid]
            if p["empty"]:
                continue
            carry.append({"day": d, "net": p["net"], "tips": p["tips"], "hand": p["hand"], "cash": p["cash"],
                          "spend": p["spend"], "orders": p["orders"], "recon": _drv(d, oid),
                          **(await _cash_fact(d, oid, p["hand"], marks_all))})
        # Забранные поимённо: деньги уже в кассе; странице — не строки, а got / empty / done_at.
        taken = []
        for d in solo[oid]:
            p = past[d][oid]
            if p["empty"]:
                continue
            m_ = (marks_all.get(d) or {}).get(f"cash:{oid}") or {}
            taken.append({"day": d, "net": p["net"], "tips": p["tips"], "hand": p["hand"],
                          "at": str(m_.get("at") or ""), "recon": _drv(d, oid),
                          **(await _cash_fact(d, oid, p["hand"], marks_all))})
        c_net = sum(c["net"] for c in carry)
        c_tips = sum(c["tips"] for c in carry)
        m = marks.get(f"cash:{oid}") or {}
        done = bool(m.get("done")) or legacy
        # Забрали только за сегодня — район закрыт не целиком: перенос остался.
        solo_today = bool(m.get("solo"))
        # Смена идёт: сегодняшнее не берут, получить можно только перенос.
        # Перенос весь забран (поимённо, solo) — район получен, got; своя
        # отметка дня при этом не ставится — деньги смены придут, когда её
        # закроют, и получать их будут отдельно. Отметка дня, поставленная до
        # этого правила, остаётся видна (done) и снимается общей кнопкой.
        on = live.get(oid)
        идёт = on is not None
        got = идёт and not done and not carry and bool(taken)
        later = bool(m.get("later")) and not (done or got)
        empty = (not carry and not taken) if идёт else (a["empty"] and not carry)
        if not empty:
            need_n += 1
            if done or got:
                done_n += 1
            elif later:
                later_n += 1
        if идёт:
            net_all, tips_all = c_net, c_tips
        else:
            net_all, tips_all = a["net"] + c_net, a["tips"] + c_tips
        net_total += net_all
        tips_total += tips_all
        cash_total += (0 if идёт else a["cash"]) + sum(c["cash"] for c in carry)
        spend_total += (0 if идёт else a["spend"]) + sum(c["spend"] for c in carry)
        carry_total += c_net
        out.append({"id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES.get(oid, oid),
                    "operator": a["operator"], "drivers": a["drivers"],
                    "shift": "open" if идёт else "closed", "on": on or [], "got": got,
                    "orders": a["orders"], "cash": a["cash"], "tips": a["tips"], "spend": a["spend"],
                    "debt": a["debt"], "debt_n": a["debt_n"],
                    "spend_card": a["spend_card"], "fx": a["fx"],
                    "spend_pending": a["spend_pending"], "net": a["net"], "hand": a["hand"], "items": a["items"],
                    "carry": carry, "carry_net": c_net, "carry_tips": c_tips,
                    "taken": taken,
                    "net_all": net_all, "tips_all": tips_all,
                    "empty": empty, "done": done or got, "solo_today": solo_today,
                    "done_at": str(m.get("at") or "") if done else
                               (max((t["at"] for t in taken), default="") if got else ""),
                    "later": later, "later_at": str(m.get("at") or "") if later else ""})
    # Готовность по дням (владелец, 20 окт 2026: «сделай так, чтобы можно было
    # распределить любые собранные суммы»): день готов к распределению, когда
    # все районы, где за него было что брать, его сдали — целиком, «именно за
    # этот день» (solo) или через перенос (via). Сегодняшний день, пока смена
    # идёт, ждёт — и не держит уже собранные прошлые. Та же проверка
    # (cash_split) запирает подтверждение дня в книге — см. там.
    days_out = []
    for d in sorted(set(need_days) | {day}):
        amounts = today_amounts if d == day else past[d]
        wait, got = cash_split(amounts, marks if d == day else (marks_all.get(d) or {}))
        if not wait and not got:
            continue
        days_out.append({"day": d, "ready": not wait, "wait": wait, "got": got,
                         # Идущая смена в сумму дня не входит — её деньги ещё не те.
                         "net": sum(amounts[o]["net"] for o in OFFICE_IDS
                                    if not amounts[o]["empty"] and not (d == day and o in live))})
    # Сверка смены (shift_recon, владелец, 9 окт 2026): у района — факт
    # («Сдали по факту», вписанный старшим, или подтверждённые оператором
    # наличные водителей), разница с приложением и строки водителей.
    try:
        import shift_recon
        rc = await shift_recon.star_rows(day, orders, marks)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] сверка за {day}: {e}")
        rc = {}
    for x in out:
        r = rc.get(x["id"]) or {}
        fact = r.get("fact")
        if fact is not None:
            gap, src = int(fact) - int(x["hand"]), "fact"
            # Вписали раньше, заказы с тех пор поменялись — разница в отметке
            # освежается: по ней книга дня считает «Собрал по факту».
            if r.get("fact_gap") != gap:
                try:
                    await db.checklist_put(day, f"cashfact:{x['id']}",
                                           {**(marks.get(f"cashfact:{x['id']}") or {}), "gap": gap})
                except Exception as e:                       # noqa: BLE001
                    log.warning(f"[cash] разница факта {x['id']}: {e}")
        elif r.get("op_n"):
            gap, src = int(r.get("op_gap") or 0), "op"
        else:
            gap, src = 0, ""
        x.update({"fact": fact, "fact_at": r.get("fact_at") or "", "gap": gap, "gap_src": src,
                  "recon": _drv(day, x["id"]) or r.get("rows") or []})
    return {"day": day, "today": today, "districts": out, "done": done_n,
            "need": need_n, "all_done": need_n > 0 and done_n >= need_n,
            # Решено по всем: получил или «Соберу завтра» — строка чек-листа
            # за этот день тогда не горит.
            "later": later_n, "settled": need_n > 0 and done_n + later_n >= need_n,
            "net_total": net_total, "tips_total": tips_total,
            "cash_total": cash_total, "spend_total": spend_total,
            "carry_total": carry_total, "before": before, "days": days_out}


async def _cash_log(kind: str, oid: str, page: str, days: list, mode: str, who: str, name: str = "") -> None:
    """Запись в журнал сбора db.cash_events — по ней история (владелец,
    4 ноя 2026). kind: got — «Получил», back — отметку сняли; page — страница
    сбора, с которой нажали; days — какие дни закрыли или вернули; mode: all
    (целиком), solo (за день), live (перенос при идущей смене), hist (из
    истории). Кто — именем: id в журнал не пишется. Никогда не роняет
    отметку: ошибка журнала — предупреждение в лог."""
    if not days:
        return
    try:
        await db.cash_event_add({"kind": kind, "district": oid, "page": page, "days": sorted(set(days)),
                                 "mode": mode, "by": staff.display_name(who, name),
                                 "at": datetime.now(timezone.utc).isoformat()})
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] журнал: {kind} {oid} {page} не записан: {e}")


async def cash_receive(day: str, oid: str, done: bool, who: str, only: str = "", name: str = "") -> str:
    """«Получил» по району — и за все дни, что в него переехали (via = этот
    день); «снять отметку» — возвращает их обратно в перенос.

    Каждое нажатие — запись в журнал (_cash_log): по нему история сбора и
    «Вернуть» из неё; name — как звать нажавшего (владелец, 4 ноя 2026).

    only — забрать ИМЕННО за этот день, остальное оставить в переносе
    (владелец, 28 сен 2026). Такая отметка помечается solo: она закрывает свой
    день, но цепочку переноса не рвёт, и всё, что старше, остаётся на экране.

    Смена района ещё идёт (_cash_live, владелец, 4 ноя 2026): сегодняшнее не
    берут — «забрать за сегодня» отказ shift_open, а «Получил» забирает
    только перенос: каждый его день помечается solo, сегодняшняя отметка не
    ставится. Возвращает код отказа, пустая строка — сделано."""
    идёт = day == _biz_date(_now_dubai()).isoformat() and oid in await _cash_live(day)
    if only:
        if only == day and идёт:
            return "shift_open"
        if done:
            # В solo — день, С КОТОРОГО забрали: по нему строка «получено»
            # и найдётся, чтобы отметку можно было снять. Копить их за все
            # прошлые дни нельзя — экран зарастёт, а счёт полезет к началу
            # переноса.
            await db.checklist_put(only, f"cash:{oid}",
                                   {"done": True, "solo": day, "by": who,
                                    "at": datetime.now(timezone.utc).isoformat()})
            await _cash_log("got", oid, day, [only], "solo", who, name)
        else:
            m = ((await db.checklist_many([only])).get(only) or {}).get(f"cash:{oid}") or {}
            await db.checklist_put(only, f"cash:{oid}", None)
            if m.get("done"):
                await _cash_log("back", oid, day, [only], "solo", who, name)
        return ""
    back = _cash_back_days(day, await _cash_from())
    marks_all = await db.checklist_many(back + [day])
    if done and идёт:
        now = datetime.now(timezone.utc).isoformat()
        got = []
        for d in _cash_chain(day, oid, back, marks_all):
            m = ((marks_all.get(d) or {}).get(f"cash:{oid}") or {})
            if not m.get("done"):
                await db.checklist_put(d, f"cash:{oid}", {"done": True, "solo": day, "by": who, "at": now})
                got.append(d)
        await _cash_log("got", oid, day, got, "live", who, name)
    elif done:
        got = []
        for d in _cash_chain(day, oid, back, marks_all):
            m = ((marks_all.get(d) or {}).get(f"cash:{oid}") or {})
            if not m.get("done"):
                await db.checklist_put(d, f"cash:{oid}", {"done": True, "by": who, "via": day})
                got.append(d)
        await db.checklist_set(day, f"cash:{oid}", True, who)
        await _cash_log("got", oid, day, got + [day], "all", who, name)
    else:
        gone = []
        for d in back:
            m = ((marks_all.get(d) or {}).get(f"cash:{oid}") or {})
            if m.get("via") == day:
                await db.checklist_put(d, f"cash:{oid}", None)
                gone.append(d)
        if ((marks_all.get(day) or {}).get(f"cash:{oid}") or {}).get("done"):
            gone.append(day)
        await db.checklist_set(day, f"cash:{oid}", False, who)
        await _cash_log("back", oid, day, gone, "all", who, name)
    return ""


@require_owner
async def handle_cash_fact(request):
    """POST /api/owner/cash-round/fact {day, district, fact, page?} — «Сдали по
    факту»: сколько старший получил по району на самом деле (null — снять).
    Последнее слово за тем, кто считал деньги руками: это число главнее
    подтверждённого оператором. Разница с приложением уходит в книгу дня
    (shift_recon.book_gaps).

    day — день, ЗА который сдали (строка дня в разбивке района, владелец,
    24 окт 2026: по дням, а не одной суммой за все); page — день открытой
    страницы сбора, его и возвращаем."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    day = str(body.get("day") or "").strip()
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    page = str(body.get("page") or "").strip() or day
    try:
        datetime.strptime(page, "%Y-%m-%d")
    except ValueError:
        page = day
    fact = body.get("fact")
    who = str(request.get("owner_id") or "")
    # Смена района ещё идёт — сдавать нечего, числа дня не окончательны
    # (владелец, 4 ноя 2026).
    if day == _biz_date(_now_dubai()).isoformat() and oid in await _cash_live(day):
        return web.json_response({"error": "shift_open"}, status=409, headers=CORS_HEADERS)
    if fact is None or str(fact).strip() == "":
        await db.checklist_put(day, f"cashfact:{oid}", None)
        log.info(f"[cash] {day} {OFFICE_CODES.get(oid, oid)}: «сдали по факту» снято")
    else:
        try:
            v = int(round(float(fact)))
        except (TypeError, ValueError):
            return web.json_response({"error": "bad_fact"}, status=400, headers=CORS_HEADERS)
        if v < 0 or v > 9_999_999:
            return web.json_response({"error": "bad_fact"}, status=400, headers=CORS_HEADERS)
        await _staff_fresh()
        cr0 = await cash_round(day)
        x = next((d for d in cr0["districts"] if d["id"] == oid), None) or {"hand": 0}
        await db.checklist_put(day, f"cashfact:{oid}", {"fact": v, "gap": v - int(x["hand"]), "by": who})
        log.info(f"[cash] {day} {OFFICE_CODES.get(oid, oid)}: сдали по факту {v} · по приложению {x['hand']}")
    return web.json_response({"ok": True, **(await cash_round(page))}, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


def _cash_holder(m: dict, day: str) -> str:
    """С какой страницы сбора поставлена отметка дня: via — «Получил» целиком
    оттуда, solo — «забрать за день» оттуда, иначе — страница самого дня."""
    return str(m.get("via") or m.get("solo") or day)


def _cash_ts(iso) -> float:
    try:
        return datetime.fromisoformat(str(iso or "").replace(" ", "T").replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0


async def cash_history(days_back: int = 30, kind: str = "all") -> dict:
    """История сбора выручки (владелец, 4 ноя 2026: «в сборе выручки сделай
    историю и сделай возможность возвращать выручку назад»): каждое «Получил»
    и каждое снятие отметки за последние days_back дней, новые первыми.

    Два источника, как у хронологии заявки (supply_log). Журнал
    db.cash_events пишет cash_receive с 4 ноя 2026. До него — сами отметки
    cash:{район} (done, at, by, via / solo), собранные в нажатия: отметка дня —
    «Получил» на странице этого дня, via — тем же нажатием со страницы via,
    solo — «забрать за день» со страницы solo; отметки одного района с одной
    страницы не дальше двух минут друг от друга — одно нажатие. Отметка, у
    которой в журнале есть «Получил» того же района с этим днём в пределах
    двух минут, второй раз не показывается. Отметки, снятые до журнала,
    восстановить не из чего — таких снятий в истории нет.

    У «Получил» — left: дни, которые это нажатие держит до сих пор (отметка
    на месте и поставлена им же: та же страница, то же время), active —
    есть что вернуть. Суммы — по приложению на сейчас, как на странице
    сбора; fact — «сдали по факту» того дня. Кто — именем (display_name), id
    наружу не идёт.

    dist — история распределения, отдельная страница (владелец, 2 дек 2026:
    «история должна быть и сбора и распределения» → «это должны быть две
    разные истории»; kind: cash — только сбор, dist — только распределение,
    all — обе): журнал db.dist_events
    (finance_routes, с 2 дек 2026) — каждое «Подтвердить распределение» с
    раскладкой и выручкой дня на тот момент, каждая правка поля уже
    подтверждённого дня (было → стало) и каждая отмена подтверждения (kind
    undo, finance_routes.handle_day_undo); подтверждения до журнала — из
    книги: у дня есть ok_at (одно на день — последнее, раскладка по книге на
    сейчас, выручка и ЧП — из книги месяца). У подтверждения active — оно
    последнее за день и день до сих пор подтверждён (его можно отменить),
    undone — после него была отмена. Новые первыми."""
    days_back = max(1, min(int(days_back or 30), 92))
    now = datetime.now(timezone.utc)
    since_at = (now - timedelta(days=days_back)).isoformat()
    today = _biz_date(_now_dubai())
    # Отметки: нажатие в окне могло закрыть дни на месяц старше окна.
    first = today - timedelta(days=days_back + CASH_CARRY_MAX)
    if kind == "dist":                                       # история распределения: сбор не считаем
        return {"days": days_back, "since": since_at[:10], "today": today.isoformat(),
                "events": [], "n": 0, "dist": await _dist_history(since_at, first, today)}
    try:
        events = [{**e, "_id": str(e.get("_id"))} for e in await db.cash_events_since(since_at)]
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] журнал: {e}")
        events = []
    day_list = [(first + timedelta(days=i)).isoformat() for i in range((today - first).days + 1)]
    try:
        marks_all = await db.checklist_many(day_list)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] отметки для истории: {e}")
        marks_all = {}

    def _held(oid: str, page: str, d: str, at) -> bool:
        m = (marks_all.get(d) or {}).get(f"cash:{oid}") or {}
        return bool(m.get("done")) and _cash_holder(m, d) == page and abs(_cash_ts(m.get("at")) - _cash_ts(at)) < 120

    entries = []
    for e in events:
        oid = str(e.get("district") or "")
        if oid not in OFFICE_IDS:
            continue
        entries.append({"id": e["_id"], "kind": str(e.get("kind") or "got"), "mode": str(e.get("mode") or "all"),
                        "district": oid, "page": str(e.get("page") or ""), "at": str(e.get("at") or ""),
                        "by": str(e.get("by") or "—"), "days": sorted(str(d) for d in (e.get("days") or []))})
    # Отметки до журнала — в нажатия.
    groups: dict = {}
    for d in day_list:
        mk = marks_all.get(d) or {}
        for oid in OFFICE_IDS:
            m = mk.get(f"cash:{oid}") or {}
            at = str(m.get("at") or "")
            if not m.get("done") or not at or at < since_at:
                continue
            if any(e["kind"] == "got" and e["district"] == oid and d in e["days"]
                   and abs(_cash_ts(e["at"]) - _cash_ts(at)) < 120 for e in entries):
                continue
            page = _cash_holder(m, d)
            groups.setdefault((oid, page, "solo" if m.get("solo") else "all"), []).append((at, d, str(m.get("by") or "")))
    for (oid, page, mode), rows in groups.items():
        rows.sort()
        cur = None
        for at, d, by in rows:
            if cur is None or _cash_ts(at) - _cash_ts(cur["at"]) > 120:
                cur = {"id": f"m:{oid}:{page}:{at[:19]}", "kind": "got", "mode": mode, "district": oid,
                       "page": page, "at": at, "by": staff.display_name(by, ""), "days": []}
                entries.append(cur)
            cur["days"].append(d)
    for e in entries:
        e["days"] = sorted(set(e["days"]))
        e["left"] = [d for d in e["days"] if _held(e["district"], e["page"], d, e["at"])] if e["kind"] == "got" else []
        e["active"] = bool(e["left"])
    entries.sort(key=lambda e: e["at"], reverse=True)
    # Суммы по дням — те же, что на странице сбора.
    need = sorted({d for e in entries for d in e["days"]})
    amounts: dict = {}
    if need:
        await _staff_fresh()
        try:
            orders = list((await db.orders_from(_bizday.since_utc(min(need)))).values())
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] заказы для истории: {e}")
            orders = []
        for d in need:
            amounts[d] = await _cash_amounts(d, orders)
    out = []
    for e in entries:
        oid = e["district"]
        rows = []
        for d in e["days"]:
            a = (amounts.get(d) or {}).get(oid) or {}
            # Пустой день (ни наличных, ни расхода, ни чая) «Получил» тоже
            # помечает — на странице сбора его нет, и здесь он не нужен.
            if a.get("empty"):
                continue
            f = (marks_all.get(d) or {}).get(f"cashfact:{oid}") or {}
            rows.append({"day": d, "net": int(a.get("net") or 0), "tips": int(a.get("tips") or 0),
                         "fact": (int(f["fact"]) if f.get("fact") is not None else None)})
        if not rows:
            continue
        shown = {r["day"] for r in rows}
        e["days"] = rows
        e["left"] = [d for d in e["left"] if d in shown]
        e["active"] = bool(e["left"])
        e["net"] = sum(r["net"] for r in rows)
        e["tips"] = sum(r["tips"] for r in rows)
        e["code"] = OFFICE_CODES.get(oid, "")
        e["name"] = OFFICE_NAMES.get(oid, oid)
        out.append(e)
    return {"days": days_back, "since": since_at[:10], "today": today.isoformat(),
            "events": out, "n": len(out),
            "dist": [] if kind == "cash" else await _dist_history(since_at, first, today)}


async def _dist_history(since_at: str, first, today) -> list:
    """Распределение для истории (cash_history): журнал db.dist_events плюс
    подтверждения до журнала из книги (fin_days: ok, ok_at), новые первыми.
    Восстановленному подтверждению выручка и ЧП дня — из книги месяца
    (finance_routes.build, light); не собралась — без них. active / undone у
    подтверждений — см. cash_history."""
    try:
        events = [{**e, "_id": str(e.get("_id"))} for e in await db.dist_events_since(since_at)]
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] журнал распределения: {e}")
        events = []
    out = []
    for e in events:
        d = str(e.get("day") or "")
        if not d:
            continue
        out.append({"id": e["_id"], "kind": str(e.get("kind") or "ok"), "day": d, "at": str(e.get("at") or ""),
                    "by": str(e.get("by") or "—"), "aside": e.get("aside"), "collected": e.get("collected"),
                    "collected_cr": e.get("collected_cr"), "cr_in": e.get("cr_in"),
                    "np_plus": e.get("np_plus"), "base": e.get("base"),
                    "again": bool(e.get("again")), "field": e.get("field"), "value": e.get("value"),
                    "was": e.get("was")})
    # Книга — с самого раннего дня в журнале: запись в окне могла касаться дня
    # старше окна, а active считается по книге
    lo = min([first.isoformat()] + [x["day"] for x in out])
    try:
        fdays = await db.fin_days_get(lo, today.isoformat())
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] книга для истории: {e}")
        fdays = {}
    restored = []
    for d, m in sorted(fdays.items()):
        at = m.get("ok_at")
        if not m.get("ok") or not at:
            continue
        if isinstance(at, datetime):
            at = (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).isoformat()
        at = str(at)
        if _cash_ts(at) < _cash_ts(since_at):
            continue
        # то же подтверждение уже в журнале — второй раз не показываем
        if any(x["kind"] == "ok" and x["day"] == d and abs(_cash_ts(x["at"]) - _cash_ts(at)) < 120 for x in out):
            continue
        restored.append({"id": f"ok:{d}:{at[:19]}", "kind": "ok", "day": d, "at": at,
                         "by": str(m.get("ok_by") or m.get("by") or "—"), "aside": m.get("aside"),
                         "collected": m.get("collected"), "collected_cr": m.get("collected_cr"),
                         "np_plus": None, "base": None, "again": False, "field": None, "value": None, "was": None})
    if restored:
        try:
            import finance_routes as fr
            for month in sorted({x["day"][:7] for x in restored}):
                rows = {r.get("day"): r for r in ((await fr.build(month, light=True)).get("days") or [])}
                for x in restored:
                    r = rows.get(x["day"])
                    if r is not None:
                        # день до начала учёта: выручка по приложению есть, ЧП книга обнуляет — не показываем
                        x["np_plus"], x["base"] = (None if r.get("before") else r.get("np_plus")), r.get("base")
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] книга месяца для истории: {e}")
    out.extend(restored)
    # Последнее подтверждение дня держит книгу, пока день подтверждён, — его
    # можно отменить (active); отмена гасит подтверждение перед собой (undone).
    cur: dict = {}
    for x in sorted(out, key=lambda x: _cash_ts(x["at"])):
        x["active"] = x["undone"] = False
        if x["kind"] == "ok":
            cur[x["day"]] = x
        elif x["kind"] == "undo" and cur.get(x["day"]):
            cur[x["day"]]["undone"] = True
    for d, x in cur.items():
        x["active"] = bool((fdays.get(d) or {}).get("ok")) and not x["undone"]
    out.sort(key=lambda x: _cash_ts(x["at"]), reverse=True)
    return out


async def cash_days(days_back: int = 30) -> dict:
    """Одна история «Выручки» — по дням, сбор и распределение вместе
    (владелец, 19 дек 2026: «сейчас это две раздельные истории, поэтому
    неудобно, когда нечего распределять, и в историю распределения я тоже не
    могу зайти… придумай, как хитро их объединить в одну историю»; «в самом
    сборе выручки всё очень хорошо выглядит и всё очень понятно. Сделай
    понятнее, интуитивно понятно, сразу прозрачно… не дожидаясь, пока что-то
    нужно будет распределять»). До того — две страницы нажатий (cash_history:
    «Получил» / «Вернул» и подтверждения / правки раскладки), каждая со своего
    этапа, а с этапа «Распределение», запертого без выручки, истории было не
    открыть.

    Учётные дни с начала сбора (_cash_from: не раньше начала учёта) за
    последние days_back дней, новые первыми; у каждого:
      districts — районы, где за день было что собирать (суммы района не
        empty — та же проверка, что прячет пустой район на странице сбора и
        в замке сбора; у сегодняшнего дня — и район, чья смена ещё идёт):
        выручка и чаевые по приложению (_cash_amounts — те же числа, что на
        странице сбора); state: got — получено (отметка cash:<район> или
        старая на весь день), wait — ещё не получено, live — смена ещё идёт
        (только сегодня, денег района в итогах нет, как на странице сбора); у
        полученного — когда и кто (нажатие «Получил» из журнала, без журнала
        — сама отметка; у отметки «via» без времени — время отметки страницы,
        с которой получили), page — страница сбора, чья это отметка, и press
        — дни района в этом ответе, которые держит то же нажатие («Получил»
        целиком — все дни отметок этой страницы; отметки по дням, solo, —
        дни с тем же моментом нажатия: «Получил» при идущей смене — все
        его дни, «забрать за день» — свой один): «Вернуть выручку»
        возвращает нажатие целиком (cash_back, whole); у неполученного,
        которое возвращали, — когда и кто вернул;
      net, tips, need, got, live — выручка и чаевые дня без районов с идущей
        сменой, сколько районов получать и сколько получено, сколько на смене;
      dist — распределение дня по книге (finance_routes.build, light):
        state ok — подтверждено (Барракуда, РП наличными, крипта дня, ЧП, когда
        и кто), wait — ждём выручку (коды районов, что не получены или ещё на
        смене — тот же замок, что cash_split у неподтверждённого дня), ready —
        всё получено и ждёт подтверждения, none — делить нечего, before — до
        начала учёта; base и src — выручка дня в книге и откуда она (manual —
        «Собрал по факту», recon — по сверке, пусто — по приложению); у
        неподтверждённого, которое возвращали, — когда и кто вернул.
    День без районов и без выручки в книге не идёт. Кто — именем, id наружу
    не идёт (display_name)."""
    from datetime import date as _date
    import finance_routes as fr
    days_back = max(1, min(int(days_back or 30), 92))
    today = _biz_date(_now_dubai())
    t = today.isoformat()
    since = max(await _cash_from(), (today - timedelta(days=days_back - 1)).isoformat())
    out = {"days_back": days_back, "today": t, "from": since, "days": []}
    if since > t:
        return out
    d0 = _date.fromisoformat(since)
    day_list = [(d0 + timedelta(days=i)).isoformat() for i in range((today - d0).days + 1)]
    try:
        marks_all = await db.checklist_many(day_list)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] отметки для истории по дням: {e}")
        marks_all = {}
    await _staff_fresh()
    try:
        orders = list((await db.orders_from(_bizday.since_utc(since))).values())
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] заказы для истории по дням: {e}")
        orders = []
    amounts = {}
    for d in day_list:
        amounts[d] = await _cash_amounts(d, orders)
    try:
        live = await _cash_live(t)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] идущие смены для истории: {e}")
        live = {}
    # Нажатия журналов: «Получил» / «Вернул» дня в окне не раньше его начала —
    # с запасом в двое суток на пояс и границу учётного дня.
    since_at = (datetime.now(timezone.utc) - timedelta(days=(today - d0).days + 2)).isoformat()
    try:
        cev = await db.cash_events_since(since_at)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] журнал для истории по дням: {e}")
        cev = []
    try:
        dev = await db.dist_events_since(since_at)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] журнал распределения для истории по дням: {e}")
        dev = []
    cells: dict = {}
    for e in sorted(cev, key=lambda e: _cash_ts(e.get("at"))):
        for d in e.get("days") or []:
            cells.setdefault((str(e.get("district") or ""), str(d)), []).append(e)
    dists: dict = {}
    for e in sorted(dev, key=lambda e: _cash_ts(e.get("at"))):
        dists.setdefault(str(e.get("day") or ""), []).append(e)
    presses: dict = {}       # нажатие «Получил» (район, страница, момент у отметок по дням) → [(день, строка)]
    book: dict = {}
    for month in sorted({d[:7] for d in day_list}):
        try:
            for r in (await fr.build(month, light=True)).get("days") or []:
                book[r.get("day")] = r
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] книга {month} для истории по дням: {e}")
    for d in reversed(day_list):
        mk, am = marks_all.get(d) or {}, amounts.get(d) or {}
        legacy = (mk.get("cash") or {}) if (mk.get("cash") or {}).get("done") else None
        rows = []
        for oid in OFFICE_IDS:
            a = am.get(oid) or {}
            m = mk.get(f"cash:{oid}") or {}
            got = legacy is not None or bool(m.get("done"))
            on = d == t and oid in live and not got
            if (not a or a.get("empty")) and not on:
                continue
            evs = cells.get((oid, d)) or []
            row = {"id": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES.get(oid, oid),
                   "net": int(a.get("net") or 0), "tips": int(a.get("tips") or 0),
                   "state": "got" if got else ("live" if on else "wait"),
                   "at": "", "by": "", "page": "", "press": [], "back_at": "", "back_by": ""}
            if got and legacy is not None and not m.get("done"):
                row["at"], row["by"] = str(legacy.get("at") or ""), staff.display_name(legacy.get("by"), "")
            elif got:
                row["page"] = _cash_holder(m, d)
                m_at = str(m.get("at") or "")
                if not m_at and m.get("via"):
                    m_at = str(((marks_all.get(str(m["via"])) or {}).get(f"cash:{oid}") or {}).get("at") or "")
                g = next((e for e in reversed(evs) if e.get("kind") == "got"), None)
                # нажатие журнала — то, что поставило отметку (или позже неё), а не прежнее, которое вернули
                if g is not None and (not m_at or _cash_ts(g.get("at")) >= _cash_ts(m_at) - 120):
                    row["at"], row["by"] = str(g.get("at") or ""), str(g.get("by") or "—")
                else:
                    row["at"], row["by"] = m_at, staff.display_name(m.get("by"), "")
                # одно нажатие: «Получил» целиком — одно на страницу; отметки по дням
                # (solo: «забрать за день», «Получил» при идущей смене) — одним моментом
                presses.setdefault((oid, row["page"], f"solo {row['at'] or d}" if m.get("solo") else ""), []).append((d, row))
            elif evs and evs[-1].get("kind") == "back":
                row["back_at"], row["back_by"] = str(evs[-1].get("at") or ""), str(evs[-1].get("by") or "—")
            rows.append(row)
        cnt = [r for r in rows if r["state"] != "live"]
        b = book.get(d)
        dist = {"state": "none", "base": None, "src": "", "aside": None, "collected": None, "cr_in": None,
                "np_plus": None, "at": "", "by": "", "wait": [], "undo_at": "", "undo_by": ""}
        if b is not None:
            base = b.get("base")
            dist.update(base=(round(float(base), 2) if base is not None else None),
                        src=str(b.get("handed_src") or ""))
            wait = [r["code"] for r in rows if r["state"] != "got"]
            if b.get("before"):
                dist["state"] = "before"
            elif b.get("ok"):
                dist.update(state="ok", aside=b.get("aside"), collected=b.get("collected"), cr_in=b.get("cr_in"),
                            np_plus=b.get("np_plus"), at=str(b.get("ok_at") or ""), by=str(b.get("ok_by") or ""))
            elif wait:
                dist.update(state="wait", wait=wait)
            elif (base or 0) > 0:
                dist["state"] = "ready"
            if dist["state"] != "ok":
                de = dists.get(d) or []
                if de and de[-1].get("kind") == "undo":
                    dist.update(undo_at=str(de[-1].get("at") or ""), undo_by=str(de[-1].get("by") or "—"))
        if not rows and dist["state"] not in ("ok", "ready"):
            continue
        out["days"].append({"day": d, "today": d == t,
                            "net": sum(r["net"] for r in cnt), "tips": sum(r["tips"] for r in cnt),
                            "need": len(cnt), "got": sum(1 for r in cnt if r["state"] == "got"),
                            "live": len(rows) - len(cnt), "districts": rows, "dist": dist})
    for лист in presses.values():
        дни = sorted(d for d, _ in лист)
        for _, row in лист:
            row["press"] = дни
    return out


async def cash_detail(oid: str, days: list) -> dict:
    """Расклад района за названные дни — страница записи «Истории сбора»
    (владелец, 13 дек 2026: «сделай так чтобы в истории сбора можно было
    смотереть весь расклад чтобы не возвращать выручу обратно / чтобы можно
    ьыло все просмотреть сколько кто сдать дллжен был какие расхзоды блыи и
    тд / а то не оч удобно»; «НО НЕ НАД ТАМ НИЧЕ захламлять / прилумай как это
    сделать миниималистично монт переноси на отдельнуб страниук как то»).
    Собранный район на странице сбора не раскрывается (2 дек 2026), а расклад
    стоял только на его карточке: чтобы посмотреть, выручку возвращали.

    На каждый день — то, что стояло на карточке района до «Получил», теми же
    функциями: суммы дня (_cash_amounts — их же берёт история, поэтому выручка
    и чаевые расклада равны числам строки истории), строки водителей
    (cash_driver.rows — «Сдал» каждого), расходы дня записями, «сдали по
    факту» (отметка cashfact дня) и op — разница подтверждённых оператором
    наличных по этим же строкам водителей (None — никто не подтверждал).
    Пустой день (ни наличных, ни расхода, ни чая) не отдаётся, как и в
    истории. Дни — новые первыми, как на карточке района.

    Только чтение: ни отметок, ни журнала не трогает (разницу факта в отметке
    освежает страница сбора — здесь её не пишем)."""
    days = sorted({str(d) for d in days}, reverse=True)
    await _staff_fresh()
    try:
        orders = list((await db.orders_from(_bizday.since_utc(min(days)))).values()) if days else []
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] заказы для расклада: {e}")
        orders = []
    try:
        marks_all = await db.checklist_many(sorted(days))
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[cash] отметки для расклада: {e}")
        marks_all = {}
    import cash_driver
    out = []
    for d in days:
        a = (await _cash_amounts(d, orders)).get(oid) or {}
        if not a or a.get("empty"):
            continue
        try:
            rows = (await cash_driver.rows(d, orders)).get(oid) or []
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] водители за {d}: {e}")
            rows = []
        m = (marks_all.get(d) or {}).get(f"cashfact:{oid}") or {}
        fact = m.get("fact")
        ops = [r for r in rows if r.get("op_fact") is not None]
        out.append({"day": d, "net": int(a.get("net") or 0), "tips": int(a.get("tips") or 0),
                    "hand": int(a.get("hand") or 0), "cash": int(a.get("cash") or 0),
                    "spend": int(a.get("spend") or 0), "spend_card": int(a.get("spend_card") or 0),
                    "spend_pending": int(a.get("spend_pending") or 0),
                    "debt": int(a.get("debt") or 0), "debt_n": int(a.get("debt_n") or 0),
                    "fx": a.get("fx") or [], "orders": int(a.get("orders") or 0),
                    "items": a.get("items") or [], "rows": rows,
                    "fact": int(fact) if fact is not None else None, "fact_at": str(m.get("at") or ""),
                    "op": sum(int(r.get("op_gap") or 0) for r in ops) if ops else None})
    return {"district": oid, "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES.get(oid, oid),
            "days": out, "net": sum(x["net"] for x in out), "tips": sum(x["tips"] for x in out)}


@require_owner
async def handle_cash_history(request):
    """GET /api/owner/cash-round/history?days=30&kind=cash|dist|all — история
    сбора (нажатия «Получил» и снятия отметок) и/или распределения
    (подтверждения и правки раскладки), новые первыми (cash_history)."""
    try:
        days = int(request.query.get("days") or 30)
    except ValueError:
        days = 30
    kind = str(request.query.get("kind") or "all")
    if kind not in ("all", "cash", "dist"):
        kind = "all"
    return web.json_response(await cash_history(days, kind), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_cash_days(request):
    """GET /api/owner/cash-round/days?days=30 — одна история «Выручки» по
    дням: сбор по районам и распределение дня вместе (cash_days)."""
    try:
        days = int(request.query.get("days") or 30)
    except ValueError:
        days = 30
    return web.json_response(await cash_days(days), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_cash_detail(request):
    """GET /api/owner/cash-round/detail?district=&days=2026-12-10,2026-12-11 —
    расклад района за дни записи «Истории сбора» (cash_detail): водители,
    расчёт и расходы каждого дня. Только чтение."""
    oid = str(request.query.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    days = []
    try:
        for d in str(request.query.get("days") or "").split(","):
            if d.strip():
                days.append(datetime.strptime(d.strip(), "%Y-%m-%d").strftime("%Y-%m-%d"))
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    if not days or len(set(days)) > CASH_CARRY_MAX + 1:
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    return web.json_response(await cash_detail(oid, days), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


async def cash_back(oid: str, page: str, days: list, who: str, name: str = "",
                    whole: bool = False) -> tuple[list, list]:
    """«Вернуть» из «Истории сбора»: снять отметки «получил» у названных дней,
    которые держит нажатие со страницы page (владелец, 4 ноя 2026: «сделай
    возможность возвращать выручку назад»). Отвечает (removed, extra):
    removed — названные дни, чьи отметки сняты; extra — дни без денег, чьи
    отметки сняты вместе с ними. В журнал — одной записью «вернул».

    extra — дыра, найденная 13 дек 2026. «Получил» целиком (cash_receive)
    помечает не только дни с деньгами: ещё день страницы — и когда у района
    своих денег за него нет — и пустые дни переноса (via). История пустые дни
    не показывает, и страница шлёт в «Вернуть» только показанные: отметки
    пустых дней оставались. Отметка дня страницы держала район на этой
    странице сбора «Выручка собрана» при возвращённом дне в переносе — денег
    не видно, «Получил» нажать не на чем, пока не сменятся сутки: на странице
    следующего дня день ехал переносом как положено.

    Отметка дня страницы опасна и сама: смена района открылась позже — и
    выручка этого дня числится полученной, хотя её никто не получал (день
    готов к распределению, в перенос следующих дней не едет).

    Теперь: вернули — и у отметок «Получил целиком» этой страницы (отметка её
    дня и via) не осталось ни одного дня с деньгами — снимаются и они,
    закрывать им больше нечего; район на странице снова показывает перенос и
    «Получил». Остался хоть один день с деньгами (вернули часть дней нажатия)
    — не трогаются: этой страницей район ещё получен. Отметки «за день» (solo
    — «Забрать за …» и «Получил» при идущей смене) стоят каждая на своём дне
    и района не закрывают: лишними они не снимаются. Ничего не вернули —
    ничего и не снимается. День без денег — тот же, что прячут история и
    страница сбора: ни наличных, ни расхода, ни чая (_cash_amounts → empty);
    не сосчитали — отметки остаются.

    whole — вернуть нажатие целиком (страница района за день в «Истории
    выручки», 19 дек 2026: история по дням, «Вернуть выручку» — у района
    одного дня). Названный день держит «Получил» целиком — снимаются и все
    остальные его отметки этой страницы (extra), с деньгами и без: вернуть
    часть дней нажатия значило бы оставить район на странице нажатия
    «Выручка собрана», а возвращённый день — за ней до смены суток.
    Названный день — «забрать за день» (solo) — только он."""
    from datetime import date as _date
    key = f"cash:{oid}"
    want = sorted(set(days))
    # «Получил целиком» метит страницу и дни переноса — не дальше CASH_CARRY_MAX назад.
    try:
        p0 = _date.fromisoformat(page)
        near = [(p0 - timedelta(days=i)).isoformat() for i in range(CASH_CARRY_MAX + 1)]
    except ValueError:
        near = []
    marks_all = await db.checklist_many(sorted(set(want) | set(near)))
    held = {}
    for d, mk in marks_all.items():
        m = (mk or {}).get(key) or {}
        if m.get("done") and _cash_holder(m, d) == page:
            held[d] = m
    removed = [d for d in want if d in held]
    extra = []
    # Что «Получил целиком» этой страницы держит и после возврата.
    rest = sorted(d for d, m in held.items() if d not in removed and not m.get("solo"))
    if whole and rest and any(not held[d].get("solo") for d in removed):
        extra = rest                                         # нажатие целиком
    elif removed and rest:
        try:
            await _staff_fresh()
            orders = list((await db.orders_from(_bizday.since_utc(rest[0]))).values())
            пусто = True
            for d in rest:
                if not ((await _cash_amounts(d, orders)).get(oid) or {}).get("empty"):
                    пусто = False
                    break
        except Exception as e:                               # noqa: BLE001
            log.warning(f"[cash] дни без денег при возврате {oid} {page}: {e}")
            пусто = False
        if пусто:
            extra = rest
    # Сначала лишние: оборвись запись посередине — день с деньгами остался бы
    # помеченным и с «Вернуть» в истории, а не спрятанным без кнопки.
    for d in extra + removed:
        await db.checklist_put(d, key, None)
    if removed:
        await _cash_log("back", oid, page, removed + extra, "hist", who, name)
    return removed, extra


@require_owner
async def handle_cash_back(request):
    """POST /api/owner/cash-round/back {district, page, days: [...], whole?, window?, view?} —
    вернуть выручку (владелец, 4 ноя 2026: «сделай возможность возвращать
    выручку назад»; «Получил» дважды за три дня нажимали случайно): снять
    отметки «получил» у названных дней, которые держит нажатие со страницы
    page (cash_back; removed), а с ними — оставшиеся отметки «Получил целиком»
    этой страницы, когда дней с деньгами они больше не держат (extra — день
    страницы без своих денег и пустые дни переноса: иначе район на этой
    странице так и стоял бы «Выручка собрана» при возвращённом дне в
    переносе). Дни снова едут переносом на текущую страницу сбора —
    _cash_chain их больше не прячет. Книга и «сдали по факту» не трогаются.
    whole: true — нажатие целиком (со страницы района за день в «Истории
    выручки»): с названными днями — все отметки того же «Получил» этой
    страницы (cash_back). Отвечает историей (window — её глубина в днях;
    view: days — историей по дням, cash_days)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    page = str(body.get("page") or "").strip()
    days = [str(d or "").strip() for d in (body.get("days") or [])]
    try:
        datetime.strptime(page, "%Y-%m-%d")
        for d in days:
            datetime.strptime(d, "%Y-%m-%d")
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    if not days or len(days) > CASH_CARRY_MAX + 1:
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    who = str(request.get("owner_id") or "")
    u = request.get("owner_user") or {}
    name = (u.get("full_name") or f'{u.get("first_name", "")} {u.get("last_name", "")}').strip()
    whole = body.get("whole") is True
    removed, extra = await cash_back(oid, page, days, who, name, whole=whole)
    log.info(f"[cash] {OFFICE_CODES.get(oid, oid)}: вернули из истории за {', '.join(removed) or 'ничего'}"
             f"{(' · с ними — остальные дни нажатия: ' if whole else ' · с ними сняты отметки дней без денег: ') + ', '.join(extra) if extra else ''}"
             f" (страница {page}) — {staff.display_name(who, name)}")
    try:
        window = int(body.get("window") or 30)
    except (TypeError, ValueError):
        window = 30
    # view: days — ответ историей по дням (её «Вернуть», 19 дек 2026), иначе — прежней историей нажатий
    hist = await cash_days(window) if str(body.get("view") or "") == "days" else await cash_history(window)
    return web.json_response({"ok": True, "removed": removed, "extra": extra, **hist},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_cash_round(request):
    """GET /api/owner/cash-round?day= — сбор денег по районам."""
    # Реестр — свежий: расход водителя ищется по его району, а водитель,
    # заведённый в базе после запуска службы, до первого обновления в районе
    # не числится, и его расход не вычитался бы ни у кого (найдено 27 сен
    # 2026). Остальные денежные ручки это уже делают.
    await _staff_fresh()
    day = (request.query.get("day") or "").strip() or _biz_date(_now_dubai()).isoformat()
    return web.json_response(await cash_round(day), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_cash_driver(request):
    """GET /api/owner/cash-round/driver?day=&name= — водитель за смену для
    «Сбора выручки» (владелец, 30 окт 2026: «на него можно нажать и
    посмотреть на отдельной странице, сколько за смену он заработал, сколько
    у него расходов, какими они были, есть ли те, что не согласовали или ещё
    не согласованные, сколько он чая наработал»): две пачки той же
    арифметикой, что в его итогах смены, сверка, расходы с решениями, чай по
    людям, своё, заказы — cash_driver.driver_day."""
    await _staff_fresh()
    day = (request.query.get("day") or "").strip() or _biz_date(_now_dubai()).isoformat()
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    name = str(request.query.get("name") or "").strip()[:60]
    if not name:
        return web.json_response({"error": "bad_name"}, status=400, headers=CORS_HEADERS)
    import cash_driver
    return web.json_response(await cash_driver.driver_day(day, name), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


async def _chk_cash(day_start, day_end):
    """Сколько наличных за сутки прошло через руки водителей.

    Считаем по доставленным заказам, где платили не онлайн и не в долг: только
    эти деньги кто-то физически везёт и должен сдать. Сдал или нет — система
    знать не может, это отмечает человек."""
    day = day_start.strftime("%Y-%m-%d")
    try:
        orders = list((await db.orders_from(_bizday.since_utc(day))).values())
    except Exception as e:
        log.warning(f"[chk] наличные за сутки: {e}")
        return 0
    total = 0
    for o in orders:
        if o.get("status") != "delivered":
            continue
        if _order_day(o) != day:
            continue
        if o.get("payment_method") == "debt" or _is_prepaid_order(o):
            continue
        total += int(o.get("total") or 0)
    return total


async def _chk_dist(cr: dict) -> tuple[list, int]:
    """Собранная выручка, которую ещё не распределили (владелец, 16 дек 2026:
    «Сделай отдельный алерт на распределение, потому что сейчас есть только на
    сбор алерт»): (дни по возрастанию, их выручка).

    Дни — те же, что в сводке «К распределению» на этапе «Распределение»
    страницы сбора (crDistState), куда строка и ведёт: дни сбора этого дня
    (cash_round → days), готовые по сбору (сдали все районы, где за день было
    что брать), с выручкой в книге (base > 0) и без подтверждения (ok). Сумма —
    их выручка (base), то же число, что в сводке. День, где районы ещё не
    сдали, — забота строки «Сбор выручки», здесь его нет.

    Подтверждённые отсеиваются по отметкам дней, книгу (finance_routes.build,
    лёгкую) собираем, только если осталось что проверять: открытый чек-лист
    спрашивают раз в полминуты."""
    ready = sorted({x["day"] for x in (cr.get("days") or []) if x.get("ready") and x.get("day")})
    if not ready:
        return [], 0
    marks = await db.fin_days_get(ready[0], ready[-1])
    left = [d for d in ready if not (marks.get(d) or {}).get("ok")]
    if not left:
        return [], 0
    import finance_routes as fr
    rows: dict = {}
    for month in sorted({d[:7] for d in left}):
        rows.update({r.get("day"): r for r in ((await fr.build(month, light=True)).get("days") or [])})
    # «Подтверждён» у книги — та же отметка дня (и не раньше начала учёта):
    # подтверждённые уже отсеяны выше.
    days = [d for d in left if int((rows.get(d) or {}).get("base") or 0) > 0]
    return days, sum(int(rows[d]["base"]) for d in days)


def _is_prepaid_order(o: dict) -> bool:
    """Оплачено мимо водителя: крипта, карта, всё, что уже пришло на счёт."""
    m = str(o.get("payment_method") or "").lower()
    if m in ("crypto", "card", "online", "transfer"):
        return True
    return bool(o.get("paid") or o.get("prepaid") or o.get("crypto_paid"))


CHK_EXP_DAYS = 60     # как далеко назад чек-лист ищет расходы, ждущие решения


async def _chk_expenses(day: str) -> tuple:
    """Разовые траты водителей, ждущие решения владельца, — за любой день, а
    не только за день чек-листа (владелец, 7 ноя 2026: «не важно, за эту они
    смену или за любую другую, мне нужно, чтобы при любом несогласованном
    расходе плашка горела красным»). До этого считался один день: расход за
    вчера висел на экране «Расходы смены», а чек-лист писал «все разобраны».
    Считаем так же, как экран (expense_routes: любой pending, и бутылка
    охране, и безнал), за CHK_EXP_DAYS дней до сегодняшних суток включительно.
    Возвращает (сколько, дни по возрастанию): день нужен строке, чтобы вести
    в ту смену, где расход висит, а не в день чек-листа."""
    today = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    hi = max(day, today)
    lo = (datetime.strptime(hi, "%Y-%m-%d") - timedelta(days=CHK_EXP_DAYS)).strftime("%Y-%m-%d")
    try:
        rows = await db.get_driver_days_range(lo, hi)
    except Exception as e:
        log.warning(f"[chk] расходы {lo}…{hi}: {e}")
        return 0, []
    by_day: dict = {}
    for d in rows:
        n = sum(1 for e in (d.get("extras") or []) if (e.get("status") or "approved") == "pending")
        if n and d.get("day"):
            by_day[d["day"]] = by_day.get(d["day"], 0) + n
    return sum(by_day.values()), sorted(by_day)


def _pl_wait(n: int) -> str:
    n = abs(int(n)) % 100
    return "ждёт" if n % 10 == 1 and n != 11 else "ждут"


def _chk_days_human(days: list) -> str:
    """Дни, где висят расходы: «6 ноября», «5 и 6 ноября», «3, 5 и 6 ноября»;
    больше трёх — «с 3 по 6 ноября». Разные месяцы — каждый с месяцем."""
    days = [d for d in days if d]
    if not days:
        return ""
    try:
        dts = [datetime.strptime(d, "%Y-%m-%d") for d in days]
    except ValueError:
        return ", ".join(days)
    один_месяц = len({(d.year, d.month) for d in dts}) == 1
    if len(days) > 3:
        return (f"с {dts[0].day} по {dts[-1].day} {_MONTHS[dts[-1].month - 1]}" if один_месяц
                else f"с {_day_human(days[0])} по {_day_human(days[-1])}")
    if один_месяц:
        nums = [str(d.day) for d in dts]
        head = ", ".join(nums[:-1])
        return (f"{head} и {nums[-1]}" if head else nums[-1]) + f" {_MONTHS[dts[-1].month - 1]}"
    names = [_day_human(d) for d in days]
    head = ", ".join(names[:-1])
    return f"{head} и {names[-1]}" if head else names[-1]


async def _chk_support():
    """Обращения, которые ждут ответа: клиент написал последним и оператор их
    ещё не открывал. Правило то же, что в панели оператора."""
    try:
        docs = await db.support_threads_brief(400)
    except Exception as e:
        log.warning(f"[chk] поддержка: {e}")
        return 0
    n = 0
    for d in docs:
        msgs = d.get("messages") or []
        if not msgs:
            continue
        last = msgs[-1]
        seen = str(d.get("seen_operator") or "")
        if last.get("role") == "user" and str(last.get("ts") or "") > seen:
            n += 1
    return n


async def _chk_order(day: str, marks: dict) -> dict:
    """О какой заявке магазину говорят строки чек-листа этих суток.

    Заявка собирается при закрытии смены, под утро, — ещё в сутках самой
    смены, а закупают по ней назавтра. Пока её не собрали, сутки смотрят на
    заявку прошлой смены: по ней сегодня закупают, её отметки («Отправил в
    магазин», «Сегодня не заказываем») лежат под этими сутками. Собрали новую —
    строки говорят уже о ней: отметки у неё свои, под днём её закупки.

    До 11 дек 2026 так считала только строка «Заявку не редактировали», а
    «Заявка в магазин» до десяти утра держалась за вчерашнюю: новая собрана и
    не отправлена, а строка стоит с галочкой «магазин ответил · заявки у всех
    районов» (владелец, 11 дек 2026: «смену все закрыли, новая заявка
    составилась … но она никуда не отправлена ещё, а в чек листе пишет
    галочкой»).

    oday — день смены заявки, buy — день её закупки (под ним её отметки),
    fr — когда собрана, marks — её отметки, fresh — собрана в этих сутках."""
    вчера = (datetime.strptime(day, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    try:
        fr = await db.zayavka_freeze_meta(day)
        if fr:
            buy = fr.get("buy_day") or _bizday.next_day(day)
            m = marks if buy == day else await db.checklist_get(buy)
            return {"oday": day, "buy": buy, "fr": fr, "marks": m, "fresh": True}
        return {"oday": вчера, "buy": day, "fr": await db.zayavka_freeze_meta(вчера),
                "marks": marks, "fresh": False}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[chk] заявка суток не прочитана: {e}")
        return {"oday": вчера, "buy": day, "fr": {}, "marks": marks, "fresh": False}


async def _chk_supply(day: str, order: dict = None):
    """Поставка этих суток: пришла ли, роздана ли по водителям, чем кончилась.

    order — заявка, о которой говорит чек-лист (_chk_order). Собрана новая —
    «магазин ответил» спрашивается про ответ на неё, а не про поставку этих
    суток: та — ответ на прошлую заявку. Не закрытая приёмка прошлой заявки
    при этом никуда не девается — она в open_list, своей строкой.

    Плюс открытые приёмки ЛЮБОГО дня — open_list (владелец, 30 окт 2026:
    «приёмка же не закончена, почему нет алерта в чек-листе»). Строка
    «Принятие поставки» жила только в сутках поставки: ответ загрузили 29-го,
    с полудня 30-го чек-лист смотрит на 30-е — и строка исчезла вместе с
    незакрытым районом. Долг не гаснет с полуднем, как и «QR код не внесён»."""
    try:
        rows = await db.supply_list(limit=10)
    except Exception as e:
        log.warning(f"[chk] поставки: {e}")
        rows = []
    try:
        открытые = await db.supply_list(limit=30, status="open")
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] открытые поставки: {e}")
        открытые = []
    open_list = []
    for r in открытые:
        tasks = {o: t for o, t in (r.get("tasks") or {}).items() if not t.get("cancelled_at")}
        left = [o for o, t in tasks.items() if not t.get("done_at")]
        if not left:
            continue
        open_list.append({"supply_id": r.get("supply_id") or "", "day": r.get("day") or "",
                          "kind": r.get("kind") or "main", "base": r.get("base") or "",
                          "free_order": bool(r.get("free_order")),
                          "left": left,
                          "free": sum(1 for o in left if not tasks[o].get("driver"))})
    # Самая старая — первой: у каждой своя строка, порядок — по сроку.
    open_list.sort(key=lambda x: (x["day"], x["supply_id"]))
    # Свободные заявки Барракуде, собранные и ещё без ответа магазина (status
    # wait): не приёмка и не «ответ на заявку дня», но живые документы
    # старшего, и из чек-листа в каждую нужен вход (владелец, 10 ноя 2026:
    # «если несколько активных приёмок/заявок — попасть в любую»).
    try:
        ждут = await db.supplies_free_waiting(limit=12)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] свободные заявки без ответа: {e}")
        ждут = []
    wait_list = [{"supply_id": r.get("_id") or "", "day": r.get("day") or "",
                  "sent_at": r.get("sent_at"), "qty": r.get("total_qty") or 0}
                 for r in ждут if not r.get("cancelled_at")]
    wait_list.sort(key=lambda x: (x["day"], x["supply_id"]))
    # Только основная: заявка на другую базу или свободная заявка Барракуде,
    # собранная в эти же сутки, — не «магазин ответил» на заявку дня.
    if order and order.get("fresh"):
        # Ответ на только что собранную заявку — той же границей, что у
        # страницы заявки (stock_routes.order_rows): поставка, заведённая до
        # её сборки, — ответ на прошлую.
        try:
            sup = await db.supply_of_order(
                [order.get("buy") or "", order.get("oday") or ""],
                (order.get("fr") or {}).get("frozen_at"),
                await db.zayavka_frozen_after(order.get("oday") or ""))
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[chk] ответ на собранную заявку не прочитан: {e}")
            sup = None
        if sup:
            sup = {**sup, "supply_id": sup.get("supply_id") or sup.get("_id") or ""}
    else:
        sup = next((r for r in rows if (r.get("day") or "") == day
                    and (r.get("kind") or "main") != "extra"), None)
    if not sup:
        return {"exists": False, "free": 0, "done": False, "total": 0, "planned": 0,
                "open_list": open_list, "wait_list": wait_list}
    tasks = {o: t for o, t in (sup.get("tasks") or {}).items() if not t.get("cancelled_at")}
    free = sum(1 for t in tasks.values() if not t.get("driver") and not t.get("done_at"))
    # Сколько районов было в заявке (без «не везём сюда»): заявки «появились у
    # всех», когда задача есть у каждого из них (владелец, 11 окт 2026).
    dists = [d for d in (sup.get("districts") or []) if isinstance(d, dict) and not d.get("off")]
    return {"exists": True, "free": free, "supply_id": sup.get("supply_id") or "",
            "done": (sup.get("status") or "open") != "open", "total": len(tasks),
            "planned": len(dists) if dists else len(tasks), "open_list": open_list,
            "wait_list": wait_list}

async def _chk_noscan() -> list:
    """Что принято без кодов и ещё не отсканировано — по всем открытым
    поставкам, не только за эти сутки: долг не гаснет с полуночью."""
    try:
        import supply_routes
        return await supply_routes.noscan_tasks()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] приёмка без кодов не прочитана: {e}")
        return []


# Пульт смены. Не список галочек, а расписание суток: у каждого дела свой час,
# и цвет говорит, где мы относительно него.
#
#   зелёный  — сделано;
#   жёлтый   — пора, время пришло;
#   красный  — опаздывает, срок прошёл;
#   серый    — ещё рано, срок впереди.
#
# Серый нужен ровно за тем же, за чем и остальные: без него всё, что впереди,
# горело бы жёлтым с полудня, и список перестал бы что-либо значить уже к обеду.
#
# Деления на «закрыть смену» и «открыть смену» больше нет. Оно заставляло
# держать в голове, в какой мы фазе, хотя вопрос всегда один: что просрочено,
# что пора делать сейчас. Одни сутки, один список, порядок по времени.
# Порядок здесь — порядок важности, а не времени: список читают сверху вниз и
# первым делают то, что дороже. Сортировать по цвету («опоздавшее наверх») мы
# перестали: тогда одна и та же задача каждый час оказывается в новом месте, и
# найти её глазами нельзя — приходится читать весь список заново.
CHK_PLAN = [
    # id,           час «пора»,  час «поздно», +1 сутки к сроку
    ("shift",       11.5, 12.5, False),   # срок открытия; закрытие — CHK_SHIFT_CLOSE
    ("tetris",      12.0, 12.0, False),   # водитель просит снять режим тетриса — горит с минуты запроса
    ("geo_lock",     6.0,  6.0, True),    # замок ставится к концу смены; ждать нечего
    ("expenses",    12.0, 23.0, False),
    ("writeoffs",   12.0, 23.0, False),
    ("order_ops",   12.0, 12.0, False),   # операторы не правили собранную заявку — горит, пока не правили
    ("order_sent",  12.0, 15.0, False),
    ("supply_in",   12.0, 21.0, False),
    ("free_order",  12.0, 12.0, False),   # свободная заявка без ответа магазина — цвет свой: не выслана «пора», выслана ждём
    ("fin_req",     12.0, 12.0, False),   # просьба завершить без сканирования — горит с минуты просьбы
    ("noscan",      12.0, 12.0, False),   # горит с минуты приёмки; срок — сама приёмка
    ("audit",       12.0, 12.0, False),   # горит с минуты завершения ревизии
    ("audit_self",  12.5, 12.5, False),   # саморевизия недели, пока она обязательна: час — понедельника, красная, пока её не проведут
    ("audit_drv",   12.0, 12.0, False),   # ревизию провёл водитель — горит, пока старший её не посмотрел
    ("unscanned_left", 12.0, 12.0, False),  # остаток без кодов после приёмки — пока он на полке
    ("short_open",  12.0, 12.0, False),   # недовоз по заявке Барракуде — пока бутылки не внесены
    ("unscanned",   12.0, 21.0, False),
    ("cash",         5.0,  6.0, True),
    ("dist",         5.0,  6.0, True),    # распределение — пока есть собранная выручка без подтверждения (_chk_dist); цвет — по дню
    ("wallet_report", 9.0, 9.0, True),    # отчёт кошелька — с 9:00, пока за сегодня не загружен (_wallet_report_wait)
    ("costs",       12.0, 12.0, False),   # позиции без закупочной цены — пока они есть
    ("prices_new",  12.0, 12.0, False),   # новые цены магазина ждут решения — пока они есть
    ("fines",       12.0, 12.0, False),   # штрафы на решение (fines_auto) — пока они есть
]
# Смена — одна задача с двумя половинами. Днём спрашивается «открыты ли», под
# утро — «закрыты ли»: это одно и то же дело в разных концах суток, и держать
# под него две строки значило заставлять человека помнить, в какой он фазе.
# Какая половина сейчас, решает время, а не он.
#   с какого часа спрашиваем «закрыты ли», с какого горит, утро следующих суток
CHK_SHIFT_CLOSE = (5.0, 6.0, True)


def _geo_dt(v):
    """Момент замка из базы — всегда со смещением, иначе его не сравнить с now."""
    if not v:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v).replace("Z", ""))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


# Отчёт кошелька — каждый день (владелец, 15 дек 2026: «Сделай алерт в 9 часов
# утра каждый день, чтобы напоминал в чек-листе, что нужно загрузить отчет по
# криптокошельку в бот. Назови его что-то по типу загрузить отчет крипты… И не
# убирай, пока отчет не загружен»). «В бот» — в STAR: отчёт загружают на экране
# «Кошелёк» кнопкой «Загрузить отчёт» (wallet_routes.handle_report), и каждая
# принятая загрузка ложится в db.wallet_reports со своим временем.
# Строка встаёт в 9:00 по Дубаю и стоит, пока за этот календарный день отчёт не
# загружен. Не загрузили — стоит и назавтра, одна, пока не загрузят: смена
# рабочих суток чек-листа (утром, bizday.SHIFT_START_HOUR) её не гасит. Загрузка
# того же дня до девяти утра считается: отчёт за сегодня уже есть, напоминать
# не о чем.
CHK_WALLET_HOUR = 9


def _wallet_report_wait(now: datetime, last: datetime | None) -> datetime | None:
    """С какой минуты чек-лист ждёт отчёт кошелька; None — не ждёт.

    now — «сейчас» по Дубаю, last — когда принят последний отчёт (None — их не
    было). Ответ — девять утра первого дня, оставшегося без отчёта."""
    alert = now.astimezone(DUBAI_TZ).replace(hour=CHK_WALLET_HOUR, minute=0, second=0, microsecond=0)
    if now < alert:
        alert -= timedelta(days=1)             # до девяти утра идёт вчерашнее напоминание
    if last is None:
        return alert
    last = last.astimezone(DUBAI_TZ)
    if last >= alert.replace(hour=0):
        return None                            # за день напоминания отчёт уже есть
    return (last + timedelta(days=1)).replace(hour=CHK_WALLET_HOUR, minute=0, second=0, microsecond=0)


def _chk_at(day: str, hour: float, next_day: bool = False) -> datetime:
    """Момент срока в дубайском времени. Час дробный: 12.5 — это 12:30."""
    d = datetime.strptime(day, "%Y-%m-%d")
    if next_day:
        d += timedelta(days=1)
    return d.replace(hour=int(hour), minute=int(round((hour % 1) * 60)),
                     tzinfo=DUBAI_TZ)


# С заявки этой смены сервер знает, правили ли её операторы: отметку ставит
# сохранённая из операторской правка, а до 10 дек 2026 следа не было вовсе
# (в хронологии их правки шли словом «старший»). Про более ранние заявки
# строка молчит — иначе все прошлые дни встали бы красными, и 9 дек тоже,
# когда операторы правили заявку всё утро. Заявка смены 9 дек собрана утром
# 10-го; до выкладки операторы её не трогали (журнал nginx), так что её
# «не редактировали» — правда.
CHK_ORDER_OPS_FROM = "2026-12-09"


async def _order_ops_row(day: str, order: dict, now, plan) -> dict | None:
    """Строка «Заявку не редактировали · операторы» (владелец, 10 дек 2026:
    «операторы с утра … корректируют её, а у меня в приложении STAR я не вижу,
    редактировали операторы эту заявку или нет … если они с утра её не
    редактировали, то пусть чек-лист падает, что операторы заявку не
    редактировали»).

    Строка — про последнюю собранную заявку этих суток. Заявка собирается при
    закрытии смены, под утро, ещё в сутках самой смены: с этой минуты строка
    и горит. Пока новую не собрали, сутки смотрят на ту, по которой сегодня
    закупают. Какая это заявка, решает _chk_order — одна на эту строку и на
    «Заявка в магазин» (order). Правил ли её оператор,
    знает отметка у правок заявки (db.zayavka_op): её ставит любая сохранённая
    из операторской правка. «Сегодня не заказываем» строку убирает — править
    нечего. Срока по часам нет: не правили — красная с минуты сборки.

    «С утра» здесь — до отправки в магазин: заявка, ушедшая без правок
    операторов, остаётся красной, даже если оператор тронул её после, — в файл
    магазину эти правки не попали, и подпись говорит, когда отправили и когда
    правили. Отметку отправки сняли или заявку отправили заново — считается
    заново: правка раньше новой отправки строку гасит.

    Название короткое, «операторы» — первым словом подписи: в строке чек-листа
    название в одну строку с отточием, и «Операторы не редактировали заявку»
    на телефоне обрывалось на «…редактировали …» (430 pt: влезает 284 px из
    330). «Заявку не редактировали» — 229 px, как самое длинное из прежних."""
    oday, fr, m = order.get("oday") or "", order.get("fr") or {}, order.get("marks") or {}
    if not fr or oday < CHK_ORDER_OPS_FROM:
        return None
    try:
        op = await db.zayavka_op(oday)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[chk] правки заявки операторами не прочитаны: {e}")
        return None
    if (m.get("order_skip") or {}).get("done"):
        return None
    buy = fr.get("buy_day") or _bizday.next_day(oday)
    sent_mark = m.get("order_sent") or {}
    sent = bool(sent_mark.get("done"))
    sent_at = _geo_dt(sent_mark.get("at")) if sent else None
    first = _geo_dt(op.get("first_at") or op.get("at"))
    hm = lambda v: (_geo_dt(v).astimezone(DUBAI_TZ).strftime("%H:%M") if _geo_dt(v) else "")
    # Правили только после отправки — в магазин ушла заявка без их правок.
    after = bool(first and sent_at and first > sent_at)
    done = bool(op.get("at")) and not after
    if done:
        title, hint = "Заявку отредактировали", " · ".join(filter(None, [
            "операторы", f"на {_day_human(buy)}", f"в {hm(op.get('at'))}" if hm(op.get("at")) else ""]))
    elif after:
        title, hint = "Заявку не редактировали", " · ".join(filter(None, [
            "операторы", f"отправлена в {hm(sent_at)}", f"правили в {hm(first)}"]))
    else:
        title, hint = "Заявку не редактировали", " · ".join(filter(None, [
            "операторы", f"на {_day_human(buy)}",
            "отправлена в магазин" if sent
            else (f"собрана в {hm(fr.get('frozen_at'))}" if hm(fr.get("frozen_at")) else "")]))
    row = _chk_row("order_ops", title, hint, done, now, day, plan, go="order", n=0 if done else 1)
    row.update({"state": "done" if done else ("late" if sent else "now"), "due": "", "late_min": 0,
                "order_day": oday})
    return row


def _order_rows(sup: dict, marks: dict, now, day: str, plan, buy_day: str = "",
                built: bool = False) -> list:
    """Строки «Заявка в магазин», «Принятие поставки» и «Свободная заявка»
    (владелец, 11 окт 2026).

    sup и marks — поставка и отметки той заявки, о которой говорят сутки
    (_chk_order); buy_day — день её закупки, от него считаются сроки строки
    «Заявка в магазин» и приёмки по ней. Заявка, собранная под утро, закупается
    завтра: её «пора с 12:00, поздно в 15:00» — завтрашние, а не «опаздывает»
    по часам прошлой заявки. Без buy_day — сутки чек-листа, как было.

    built — заявка, о которой строка, собрана (_chk_order: fr). Собранная и не
    отправленная красная («пора») с минуты сборки, не дожидаясь полудня дня
    закупки (владелец, 14 дек 2026, по снимку чек-листа в 07:45: «почему
    заявка еще не отправлена а цвет зеленый у алерта»): она ждёт старшего, как
    и не высланная свободная. Отправили — ждём магазин: до полудня зелёная с
    крестиком, дальше по часам. «Поздно» — по-прежнему в 15:00 дня закупки.
    Заявки нет вовсе — строка по часам, как была.

    Отправил ли файл магазину, знает только старший — отметка order_sent; ответ
    магазина виден по поставке; заявки «появились у всех», когда задача есть у
    каждого района заявки. «Сегодня не заказываем» (order_skip) гасит обе
    строки зелёным с подписью «сегодня заявки нет». «Принятие поставки»
    появляется только после ответа магазина с заявками у всех районов — до
    того принимать нечего, и строка только пугала бы красным.

    С 30 окт 2026 «Принятие поставки» горит и по открытой приёмке любого дня
    (sup["open_list"]). С 10 ноя 2026 — по строке на КАЖДУЮ открытую приёмку
    (владелец: «если у нас несколько активных приёмок/заявок, как сделать так,
    чтобы из чек-листа можно было в любую из них попасть» → «по строке»).
    Раньше все открытые склеивались в одну строку, которая вела только в самую
    старую, а цвет был по самой старой: вчерашняя база красила «опаздывает» и
    сегодняшнюю Барракуду. Теперь у каждой свой номер (sid), своя подпись
    (кто, какого дня, какие районы не закрыты) и свой срок — по своему дню;
    самая старая первой. Следом — свободные заявки Барракуде, которые ещё ждут
    ответа магазина (sup["wait_list"]): не высланная красная «пора», высланная
    зелёная «ждём ответ»; каждая ведёт в свою заявку (go free, sid)."""
    skip = bool((marks.get("order_skip") or {}).get("done"))
    sent = bool((marks.get("order_sent") or {}).get("done"))
    answered = bool(sup.get("exists"))
    total, planned = int(sup.get("total") or 0), int(sup.get("planned") or sup.get("total") or 0)
    all_in = answered and total > 0 and total >= planned
    open_list = sup.get("open_list") or []
    wait_list = sup.get("wait_list") or []

    def _open_row(x):
        кто = ("Барракуда · свободная" if x.get("free_order")
               else x["base"] if x["kind"] == "extra" and x["base"] else "Барракуда")
        когда = _day_human(x["day"]) if x["day"] else ""
        коды = [OFFICE_CODES.get(o, o) for o in x["left"]]
        hint = (" ".join(filter(None, [кто, когда]))
                + f" · не закрыт{'ы' if len(коды) > 1 else ''} {', '.join(коды)}"
                + (f" · без водителя {x['free']}" if x["free"] else ""))
        row = _chk_row("supply_in", "Принятие поставки", hint, False, now, day, plan,
                       go="supply", n=len(x["left"]))
        # Срок — по дню самой поставки, а не по дню чек-листа: вчерашняя
        # приёмка сегодня просрочена, а не «пора».
        own = x["day"] or day
        conf = next((p for p in plan if p[0] == "supply_in"), None)
        if conf and own != day:
            since, due = _chk_at(own, conf[1], conf[3]), _chk_at(own, conf[2], conf[3])
            row.update({"state": _chk_state(False, now, since, due),
                        "due": due.strftime("%H:%M"), "due_at": due.isoformat(),
                        "late_min": max(0, int((now - due).total_seconds() // 60))})
        row["sid"] = x["supply_id"]
        return row

    def _wait_row(x):
        когда = _day_human(x["day"]) if x["day"] else ""
        sent_at = _geo_dt(x.get("sent_at"))
        hint = (" ".join(filter(None, ["Барракуда", когда]))
                + (f" · файл выслан {sent_at.astimezone(DUBAI_TZ).strftime('%H:%M')} · ждём ответ магазина"
                   if sent_at else " · файл не выслан"))
        row = _chk_row("free_order", "Свободная заявка", hint, False, now, day, plan, go="free", n=1)
        # Срока у свободной заявки нет: не высланная ждёт старшего — «пора» с
        # минуты сборки; высланная ждёт магазин — зелёная, делать нечего.
        row.update({"state": "soon" if sent_at else "now", "due": "", "late_min": 0,
                    "sid": x["supply_id"]})
        return row

    opens = [_open_row(x) for x in open_list]
    waits = [_wait_row(x) for x in wait_list]
    own = buy_day or day                 # сроки заявки и приёмки по ней — от дня её закупки
    if skip:
        return [_chk_row("order_sent", "Заявка в магазин", "сегодня заявки нет", True, now, own, plan, go="order"),
                *(opens or [_chk_row("supply_in", "Принятие поставки", "сегодня заявки нет", True, now, own, plan,
                                     go="supply")]),
                *waits]
    if answered:
        hint = ("магазин ответил · заявки у всех районов" if all_in
                else f"магазин ответил · заявки у {total} из {planned} районов")
    elif sent:
        hint = "отправлена · ждём ответ магазина"
    else:
        hint = "не отправлена"
    row = _chk_row("order_sent", "Заявка в магазин", hint, all_in, now, own, plan, go="order")
    # Собрана и не отправлена — ждёт старшего: «пора» с минуты сборки, а не с
    # полудня дня закупки (владелец, 14 дек 2026).
    if built and not sent and not answered and row["state"] == "soon":
        row["state"] = "now"
    rows = [row]
    if opens:
        rows += opens
    elif all_in:
        row = _chk_row("supply_in", "Принятие поставки",
                       ("приём закрыт" if sup.get("done")
                        else (f"{sup['free']} районов без водителя" if sup.get("free")
                              else "везут, ни один район не закрыт")),
                       bool(sup.get("done")), now, own, plan, go="supply", n=int(sup.get("free") or 0))
        if sup.get("supply_id"):
            row["sid"] = sup["supply_id"]
        rows.append(row)
    rows += waits
    return rows

def _cash_hot(cr: dict) -> bool:
    """Выручка за прошлые дни не получена — строка горит красным сразу, не
    дожидаясь утреннего окна (владелец, 11 окт 2026: «крестик красный не
    горит» при 0 из 5 и переносе за прошлые дни)."""
    return bool(cr.get("carry_total")) and not (cr.get("all_done") or cr.get("settled"))


def _chk_state(done: bool, now: datetime, since: datetime, due: datetime) -> str:
    """Цвет одного дела. Сделанное зелёное всегда — даже если сделали поздно:
    вопрос «успели ли» относится к прошлому, а список отвечает на «что сейчас»."""
    if done:      return "done"
    if now >= due:  return "late"
    if now >= since: return "now"
    return "soon"


def _chk_price(v) -> str:
    """Цена в подписи строки: 43 или 43,5 — без хвоста нулей."""
    if v is None:
        return "—"
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    return str(int(v)) if v.is_integer() else f"{v:.2f}".rstrip("0").replace(".", ",")


def _pl_positions(n: int) -> str:
    n = abs(int(n)) % 100
    if 11 <= n <= 19: return "позиций"
    n %= 10
    return "позиция" if n == 1 else "позиции" if 2 <= n <= 4 else "позиций"


def _aud_qty(block: dict) -> str:
    """Сколько в разделе ревизии — словами склада. Строки в единицах: у пива
    коробки и полкоробки, поэтому есть пиво — «ед.» (одно слово на две
    единицы соврало бы), нет — бутылки; полкоробки не теряем («5,5», не «5»)."""
    q = float((block or {}).get("qty") or 0)
    s = f"{q:g}".replace(".", ",")
    if any(((l or {}).get("unit") or 1) > 1 for l in (block or {}).get("lines") or []):
        return f"{s} ед."
    return f"{s} {_pl_bottles(int(q))}"


def _pl_bottles(n: int) -> str:
    n = abs(int(n)) % 100
    if 11 <= n <= 19: return "бутылок"
    n %= 10
    return "бутылка" if n == 1 else "бутылки" if 2 <= n <= 4 else "бутылок"


def _chk_row(iid, title, hint, done, now, day, plan, *, go="", n=0):
    conf = next((p for p in plan if p[0] == iid), None)
    since = _chk_at(day, conf[1], conf[3]) if conf else now
    due = _chk_at(day, conf[2], conf[3]) if conf else now
    return {"id": iid, "t": title, "s": hint, "n": int(n or 0), "go": go,
            "state": _chk_state(done, now, since, due),
            "due": due.strftime("%H:%M"),
            "due_at": due.isoformat(),
            # Насколько опоздали — в минутах: «просрочено на 3 часа» и
            # «просрочено на минуту» требуют разной реакции.
            "late_min": max(0, int((now - due).total_seconds() // 60)),
    }


_MONTHS = ["января", "февраля", "марта", "апреля", "мая", "июня", "июля",
           "августа", "сентября", "октября", "ноября", "декабря"]


def _day_human(day: str) -> str:
    try:
        d = datetime.strptime(day, "%Y-%m-%d")
        return f"{d.day} {_MONTHS[d.month - 1]}"
    except (ValueError, IndexError):
        return day


@require_owner
async def handle_checklist(request):
    """Пульт смены: что просрочено, что пора и что ещё впереди.

    Считаем по одним рабочим суткам — тем, что идут прямо сейчас. Закрытие
    смены относится к этим же суткам, просто его срок наступает следующим
    утром: сутки идут с полудня до полудня, и шесть утра — их часть, а не
    начало новых.
    """
    now = datetime.now(DUBAI_TZ)
    day = _biz_day_start(now).date().isoformat()
    # День можно выбрать — чек-лист за вчера отвечает, что не сделали. Сроки
    # считаются от того дня, «сейчас» остаётся настоящим: всё несделанное в
    # прошлом дне — просрочено.
    q = (request.query.get("day") or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", q) and q <= day:
        day = q
    plan = CHK_PLAN

    sh = await _chk_shift(day)
    exp, exp_days = await _chk_expenses(day)
    try:
        wo = len(await db.writeoff_pending(limit=200))
    except Exception:
        wo = 0
    # Бутылки без кодов — тем же счётом, что экран «Внести / удалить товар»:
    # реестр против полки (где пересчёт есть) плюс принятое, но ещё не
    # внесённое кодами (иначе 147 бутылок горели на экране, а чек-лист писал
    # «все в реестре» — владелец, 14 сен 2026). Принятое без кодов — и
    # принятое без сканирования, и остаток района, закрытого с разрешения
    # старшего (владелец, 12 ноя 2026: «в чек-листе должна быть плашка QR код
    # не внесён» — 12 ноя у B2 и B5 по бутылке горели во «Внести», а строка
    # писала «все бутылки в реестре»): на складе их нет, в долг реестра они
    # не попадают, поэтому складываем. Район без пересчёта и без такого
    # приёма пункт закрыть не даёт: «всё в реестре» тут никто не проверял.
    без_кодов, без_пересчёта = 0, []
    try:
        import qr_routes as QR
        import supply_routes as SUP
        по_реестру, без_пересчёта = await QR.unscanned_by_district()
        приём = await SUP.nocode_by_district()
        for oid in OFFICE_IDS:
            # Полкоробки пива без кода — тоже «не внесён»: вверх, не до нуля.
            без_кодов += int(по_реестру.get(oid) or 0) + int(math.ceil(float(приём.get(oid) or 0) - 1e-9))
        без_пересчёта = [o for o in без_пересчёта if not приём.get(o)]
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] бутылки без кодов не посчитаны: {e}")
        без_кодов, без_пересчёта = 0, []

    day_start = _chk_at(day, 12.0)
    day_end = day_start + timedelta(days=1)
    cash = await _chk_cash(day_start, day_end)
    try:
        cr = await cash_round(day)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[chk] сбор денег по районам: {e}")
        cr = {"done": 0, "need": 1 if cash else 0, "all_done": False, "net_total": cash}
    try:
        marks = await db.checklist_get(day)
    except Exception as e:
        log.warning(f"[chk] отметки за {day}: {e}")
        marks = {}
    # Заявка магазину этих суток — одна на строки «Заявка в магазин», «Принятие
    # поставки» и «Заявку не редактировали»: пока новую не собрали — та, по
    # которой сегодня закупают; собрали — уже она, со своими отметками и своим
    # ответом магазина (_chk_order).
    order = await _chk_order(day, marks)
    sup = await _chk_supply(day, order)

    total = sh["total"]
    # Какая половина смены спрашивается сейчас: до пяти утра — «открыты ли»,
    # после — «закрыты ли». Разделение видно внутри, на экране смен: там и
    # написано, кто открылся, а кто закрылся.
    close_since = _chk_at(day, CHK_SHIFT_CLOSE[0], CHK_SHIFT_CLOSE[2])
    closing = now >= close_since
    # Название задачи — то состояние, которого от неё ждут, как у остальных:
    # «Принятие поставки», «Деньги собраны». Днём ждут открытия, под утро —
    # закрытия, и одно слово «Смена» на обе половины не отвечало ни на одну.
    # Одно дело в обеих половинах суток — и одно название через косую, как в
    # оглавлениях разделов. В какой половине мы сейчас, говорит подпись.
    # Днём, пока открыты не все: кого ждём — по именам с кодом района, чтобы
    # старший знал, кому звонить, а не только сколько.
    ждём = [f"{n} {OFFICE_CODES.get(o, '')}".strip()
            for o, ns in (sh.get("waiting") or {}).items() for n in ns]
    # Под утро так же, пока закрыты не все: кто из водителей уже закрытого
    # оператором района свою смену ещё не закрыл — по именам с кодом района.
    держат = [f"{n} {OFFICE_CODES.get(o, '')}".strip()
              for o, ns in (sh.get("left") or {}).items() for n in ns]
    shift_row = _chk_row(
        "shift", "Смена открыта / закрыта",
        (f"закрыто {sh['closed']} из {total}"
         + (f" · не закрыли: {', '.join(держат[:4])}{'…' if len(держат) > 4 else ''}" if держат else "")
         if sh["closed"] < total else f"все {total} районов закрылись") if closing
        else (f"открыто {sh['open']} из {total}"
              + (f" · не открыли: {', '.join(ждём[:4])}{'…' if len(ждём) > 4 else ''}" if ждём else "")
              if sh["open"] < total else f"все {total} районов на смене"),
        (sh["closed"] >= total) if closing else (sh["open"] >= total),
        now, day, plan, go="shifts",
        n=(total - sh["closed"]) if closing else (total - sh["open"]))
    if closing:
        # У закрытия свой срок — раннее утро следующих суток, а не полдень. До
        # срока строка уже говорит, сколько районов закрылось, но не горит:
        # раньше она краснела с пяти, а закрываются около шести, и час каждое
        # утро горела зря (владелец, 20 дек 2026, около 5:50: «а почему в чек
        # листе смены открыты закрыты красным горит» → «Да, с 6:00»).
        due = _chk_at(day, CHK_SHIFT_CLOSE[1], CHK_SHIFT_CLOSE[2])
        shift_row.update({
            "state": _chk_state(sh["closed"] >= total, now, due, due),
            "due": due.strftime("%H:%M"), "due_at": due.isoformat(),
            "late_min": max(0, int((now - due).total_seconds() // 60)),
        })
    rows = [
        shift_row,
        *_order_rows(sup, order["marks"], now, day, plan, buy_day=order["buy"],
                     built=bool(order.get("fr"))),
        _chk_row("expenses", "Расходы водителей",
                 (f"{exp} {_pl_wait(exp)} решения · {_chk_days_human(exp_days)}" if exp else "все разобраны"),
                 exp == 0, now, day, plan, go="expenses", n=exp),
        _chk_row("writeoffs", "Бой, брак и утеря",
                 (f"{wo} ждут решения" if wo else "разобрано"),
                 wo == 0, now, day, plan, go="writeoffs", n=wo),
        # Пока бутылка не заведена кодом, для реестра её нет: ревизия ищет её
        # глазами, а проверка у водителя называет чужой. Поэтому пункт горит,
        # пока такие бутылки на полке есть, и гаснет сам — по мере того, как их
        # заводят сканом.
        _chk_row("unscanned", "QR код не внесён",
                 (f"{без_кодов} {_pl_bottles(без_кодов)} без QR кода" if без_кодов
                  else (f"пересчёта нет · {' '.join(OFFICE_CODES.get(o, o) for o in без_пересчёта)}"
                        if без_пересчёта else "все бутылки в реестре")),
                 без_кодов == 0 and not без_пересчёта, now, day, plan, go="qr", n=без_кодов),
        # Сдал ли водитель наличные, система знать не может: деньги переходят
        # из рук в руки. Поэтому единственная отметка, которую ставит человек,
        # — и сумма рядом, чтобы было с чем сверяться.
        # «собрал 4 из 5 районов», а не «получил 4 из 5» (владелец, 22 ноя
        # 2026: «пусть в чек-листе пишет не просто сбор выручки 4 из 5
        # районов, а собрал 4 из 5 районов»).
        _chk_row("cash", "Сбор выручки",
                 (f"собрал {cr['done']} из {cr['need']} {'района' if cr['need'] == 1 else 'районов'}"
                  + (f" · соберу завтра {cr.get('later', 0)}" if cr.get("later") else "")
                  + f" · выручка {cr['net_total']:,}".replace(",", " ") + " AED"
                  + (f" · из них за прошлые дни {cr.get('carry_total', 0):,}".replace(",", " ")
                     if cr.get("carry_total") else "")
                  if cr["need"] else "наличных за смену не было"),
                 cr["all_done"] or cr.get("settled") or not cr["need"],
                 now, day, plan, go="cash",
                 n=max(0, cr["need"] - cr["done"] - cr.get("later", 0))),
    ]
    if _cash_hot(cr):
        for r in rows:
            if r["id"] == "cash":
                r.update({"state": "late", "due": "", "late_min": 0})
    # «Распределение» (владелец, 16 дек 2026: «Сделай отдельный алерт на
    # распределение, потому что сейчас есть только на сбор алерт») — своей
    # строкой под «Сбором выручки»: собрали, а не распределили — горит, пока
    # не подтвердят все такие дни (_chk_dist), и ведёт сразу на этап
    # «Распределение». Нечего распределять — строки нет. Красная всегда, как
    # расход на решении: за эти сутки — «пора», за прошлые — «опаздывает».
    # Не посчиталось — строки нет, чек-лист отвечает. Название — как у этапа,
    # куда она ведёт: «Распределение выручки» при ширине 360 и 320 обрезалось.
    try:
        dist_days, dist_sum = await _chk_dist(cr)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] распределение не посчитано: {e}")
        dist_days, dist_sum = [], 0
    if dist_days:
        row = _chk_row("dist", "Распределение",
                       f"{_chk_days_human(dist_days)} · {dist_sum:,}".replace(",", " ") + " AED",
                       False, now, day, plan, go="dist", n=len(dist_days))
        row.update({"state": "late" if dist_days[0] < day else "now", "due": "", "late_min": 0,
                    "days": dist_days})
        rows.append(row)
    # Несогласованный расход — красный сразу, в любой час и за любой день
    # (владелец, 7 ноя 2026); окно «с 12:00, к 23:00» из плана остаётся только
    # зелёному «все разобраны». За прошлую смену — «опаздывает», за эту —
    # «пора». Дни уходят клиенту: нажатие ведёт в «Расходы смены» самого
    # старого из них («чтобы, нажимая на плашку, меня переносило конкретно в
    # ту смену, где расход не утверждён»).
    if exp:
        for r in rows:
            if r["id"] == "expenses":
                r.update({"state": "late" if exp_days and exp_days[0] < day else "now",
                          "days": exp_days})
    # Недобор ответа магазина строки в чек-листе больше не даёт (владелец,
    # 5 ноя 2026: «не надо ничего автоматом туда пихать»). Строка «Докупить на
    # базах» зажигалась сама по gap_qty поставки и не гасла до следующих суток,
    # хотя заявку на другую базу с 30 окт никто автоматом не собирает. Заявка
    # на базу, собранная старшим руками, видна здесь как открытая приёмка
    # («Принятие поставки» с именем базы), пока её районы не закрыты.
    # Водитель без входа: сторож геопозиции закрыл ему приложение, и открыть
    # может только старший. Строка есть, пока есть хоть один замок, — и горит
    # красным с той минуты, как он поставлен: человек не может работать.
    try:
        locks = await db.geo_locks_all()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] замки не прочитаны: {e}")
        locks = []
    if locks:
        names = ", ".join(x["name"] for x in locks)
        row = _chk_row("geo_lock", "Водители без входа",
                       f"{names} · геопозиция пропала и не вернулась к концу смены",
                       False, now, day, plan, go="geo_lock", n=len(locks))
        first = min((_geo_dt(x["locked_at"]) for x in locks if _geo_dt(x.get("locked_at"))),
                    default=None)
        row.update({"state": "late",
                    "due": first.astimezone(DUBAI_TZ).strftime("%H:%M") if first else "",
                    "late_min": max(0, int((now - first.astimezone(DUBAI_TZ))
                                           .total_seconds() // 60)) if first else 0,
                    "names": [x["name"] for x in locks]})
        rows.append(row)
    # Водитель просит снять режим тетриса (владелец, 31 дек 2026): сам он выйти не
    # может, и строка горит с минуты запроса. Ответ — на ней же, нажатие ведёт на
    # карточку водителя в локаторе. По строке на запрос: у каждого своё решение.
    try:
        import tetris_req
        просят = await tetris_req.open_list()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] запросы снять режим тетриса не прочитаны: {e}")
        просят = []
    for x in просят:
        at = _geo_dt(x["at"]).astimezone(DUBAI_TZ)
        row = _chk_row("tetris", "Снять режим тетриса",
                       " · ".join(s for s in (x["driver"], x["code"], f"просит с {at.strftime('%H:%M')}") if s),
                       False, now, day, plan, go="tetris", n=1)
        row.update({"due": at.strftime("%H:%M"), "due_at": at.isoformat(), "sid": x["id"], "driver": x["driver"],
                    "late_min": max(0, int((now - at).total_seconds() // 60))})
        rows.append(row)
    # Приёмки без кодов в чек-листе больше нет (владелец, 10 сен 2026: «это
    # убери из чек листа»): о ней напоминает почасовое сообщение в STAR, а в
    # приёмке район и так помечен «без сканирования». _chk_noscan остаётся
    # для напоминания.

    # Просьба водителя завершить приёмку, не отсканировав остаток (владелец,
    # 4 ноя 2026): ждёт решения старшего — строка горит красным с минуты
    # просьбы, водитель стоит с товаром, — и ведёт в приёмку района, где
    # «Разрешить» и «Отказать».
    try:
        import supply_routes as _sup
        просьбы = await _sup.fin_requests()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] просьбы завершить без сканирования не прочитаны: {e}")
        просьбы = []
    # По строке на каждую просьбу (10 ноя 2026, «по строке»): две просьбы из
    # разных районов — два решения, и каждая строка ведёт в свой район; одна
    # общая строка вела только в первый.
    _q = lambda v: f"{float(v or 0):g}"
    for x in просьбы:
        hint = (f"{x['code']} {x['name']}".strip() + f" · {x['by']}"
                + f" · без кодов {_q(x['left'])} {_pl_bottles(x['left'])}"
                + (f" · {x['note']}" if x.get("note") else ""))
        row = _chk_row("fin_req", "Просьба завершить приёмку", hint, False, now, day, plan,
                       go="finreq", n=1)
        at = _geo_dt(x.get("at"))
        row.update({"state": "late",
                    "due": at.astimezone(DUBAI_TZ).strftime("%H:%M") if at else "",
                    "late_min": max(0, int((now - at.astimezone(DUBAI_TZ)).total_seconds() // 60))
                    if at else 0,
                    "tasks": [{"supply_id": x["supply_id"], "district": x["district"],
                               "code": x["code"], "name": x["name"]}]})
        rows.append(row)

    # Товар, оставшийся на полке без кодов после приёмки, которую старший
    # разрешил завершить без сканирования (владелец, 4 ноя 2026: «в чек-лист
    # должно сваливаться предупреждение о том, что на складе после приёмки
    # остался неотсканированный товар»): строка горит красным с минуты
    # разрешения, пока остаток не внесён кодами, и ведёт в «Внести / удалить
    # товар» района — там видно, что за бутылки и откуда они.
    try:
        import supply_routes as _sup
        остаток = await _sup.unscanned_tasks()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] остаток без кодов после приёмки не прочитан: {e}")
        остаток = []
    # По строке на каждый район с остатком (10 ноя 2026, «по строке»): каждая
    # ведёт в «Внести / удалить товар» своего района; одна общая вела в первый.
    _q = lambda v: f"{float(v or 0):g}"
    for x in остаток:
        что = ", ".join(f"{l['name']} {_q(l['left'])}" for l in (x.get("lines") or [])[:3])
        if len(x.get("lines") or []) > 3:
            что += f" · ещё {len(x['lines']) - 3}"
        hint = (f"{x['code']} {x['name']}".strip()
                + f" · {_q(x['left'])} {_pl_bottles(x['left'])}"
                + (f" · {что}" if что else "")
                + (f" · приёмка {_day_human(x['day'])}" if x.get("day") else "")
                + (f" · {x['driver']}" if x.get("driver") else "")
                + (f" · разрешил {x['ok_by']}" if x.get("ok_by") else ""))
        row = _chk_row("unscanned_left", "Остаток без сканирования", hint, False, now, day, plan,
                       go="unscanned_left", n=int(round(float(x.get("left") or 0))))
        at = _geo_dt(x.get("at"))
        row.update({"state": "late",
                    "due": at.astimezone(DUBAI_TZ).strftime("%H:%M") if at else "",
                    "late_min": max(0, int((now - at.astimezone(DUBAI_TZ)).total_seconds() // 60))
                    if at else 0,
                    "tasks": [{"supply_id": x["supply_id"], "district": x["district"],
                               "code": x["code"], "name": x["name"], "day": x.get("day") or ""}]})
        rows.append(row)

    # Район закрыли с недовозом — бутылки, за которые заплачено по ответу
    # магазина, а их не выдали (владелец, 11 дек 2026: «2 бутылок там не
    # хватало, водитель нажал отметить что недовезли… заявка принялась с
    # недовозом / но эти 2 бутылки все равно надо найти… мы же по факту за
    # нее заплатили и прощать не собираемся / как то надо сделать в чек лист
    # чтобы отображалось / недовоз по заявке и видеть какие бутылки нам надо
    # найти»). Строка горит красным с минуты закрытия района, пока недовоз
    # не внесён до последней бутылки, и ведёт на страницу района заявки: что
    # не довезли и кнопка «Сканировать» (supply_routes.short_open_tasks).
    # По строке на район заявки, как у остатка без кодов (10 ноя 2026).
    try:
        import supply_routes as _sup
        недовоз = await _sup.short_open_tasks()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] недовоз по заявкам не прочитан: {e}")
        недовоз = []
    # Полкоробки пива — «0,5», с запятой, как на странице недовоза и в
    # хронологии заявки.
    from supply_log import qstr as _qs
    for x in недовоз:
        # Подпись строки — в одну строку с многоточием: сначала то, что надо
        # найти (район кодом, позиции с количеством), заявка — в хвосте.
        # Общего числа «N бутылок» нет: у пива счёт в коробках.
        что = ", ".join(f"{l['name']} ×{_qs(l['left'])}" for l in (x.get("lines") or [])[:3])
        if len(x.get("lines") or []) > 3:
            что += f" · ещё {len(x['lines']) - 3}"
        hint = " · ".join(v for v in (
            x.get("district_code") or x.get("district_name") or "", что,
            f"заявка от {_day_human(x['day'])}" if x.get("day") else "") if v)
        row = _chk_row("short_open", "Недовоз по заявке", hint, False, now, day, plan,
                       go="short_open", n=int(round(float(x.get("left") or 0))))
        at = _geo_dt(x.get("done_at"))
        row.update({"state": "late",
                    "due": at.astimezone(DUBAI_TZ).strftime("%H:%M") if at else "",
                    "late_min": max(0, int((now - at.astimezone(DUBAI_TZ)).total_seconds() // 60))
                    if at else 0,
                    # Строк может быть несколько: по ключу страница отличает
                    # их одну от другой, когда обновляет чек-лист на месте.
                    "sid": f"{x['supply_id']}:{x['district']}",
                    "tasks": [{"supply_id": x["supply_id"], "district": x["district"],
                               "code": x["district_code"], "name": x["district_name"],
                               "day": x.get("day") or ""}]})
        rows.append(row)

    # Ревизия завершена, а недостача или излишек ждут решения: строка горит
    # красным с минуты завершения и ведёт прямо в отчёт той ревизии. Ревизий
    # не было или все решения приняты — дело сделано.
    try:
        import stock_routes as _sr
        pend = await _sr.audit_sync_pending()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] ревизии не прочитаны: {e}")
        pend = []
    pend.sort(key=lambda a: str(a.get("finished_at") or ""))
    if pend:
        def _what(a):
            sh, ov = a.get("short") or {}, a.get("over") or {}
            parts = []
            if sh and not sh.get("resolved_at"):
                parts.append(f"недостача {_aud_qty(sh)}")
            if ov and not ov.get("resolved_at"):
                parts.append(f"излишки {_aud_qty(ov)}")
            if int(a.get("alien_left") or 0):
                parts.append(f"QR код не внесён {int(a['alien_left'])}")
            return " · ".join(parts)
        if len(pend) == 1:
            a = pend[0]
            hint = f"{OFFICE_CODES.get(a.get('district'), '')} {OFFICE_NAMES.get(a.get('district'), a.get('district', ''))}" \
                   + (f" · {_what(a)}" if _what(a) else "")
        else:
            hint = " · ".join(f"{OFFICE_CODES.get(a.get('district'), '')} {OFFICE_NAMES.get(a.get('district'), '')}".strip()
                              for a in pend)
        row = _chk_row("audit", "Решения по ревизиям", hint, False, now, day, plan,
                       go="audit", n=len(pend))
        first = min((_geo_dt(a.get("finished_at")) for a in pend if _geo_dt(a.get("finished_at"))),
                    default=None)
        row.update({"state": "late",
                    "due": first.astimezone(DUBAI_TZ).strftime("%H:%M") if first else "",
                    "late_min": max(0, int((now - first.astimezone(DUBAI_TZ))
                                           .total_seconds() // 60)) if first else 0,
                    "tasks": [{"district": a.get("district", ""), "day": a.get("day", ""),
                               "code": OFFICE_CODES.get(a.get("district"), ""),
                               "name": OFFICE_NAMES.get(a.get("district"), "")} for a in pend]})
    else:
        try:
            были = await db.audits_by_day(day)
        except Exception:                        # noqa: BLE001
            были = []
        row = _chk_row("audit", "Решения по ревизиям",
                       "все решения приняты" if были else "ревизий не было",
                       True, now, day, plan, go="audit")
    rows.append(row)

    # Саморевизия недели (владелец, 20 дек 2026: «если они этого не делают, то …
    # в чек-листе ещё должен быть алерт, саморевизия не проведена… До момента,
    # пока эту саморевизию они не проведут. Когда провели, всё, там у нас будет
    # алерт проверить саморевизию»). Одна строка на все районы, где её ещё ждут;
    # в понедельник до 12:30 — впереди, дальше красная и назавтра тоже. Района,
    # где водитель один, в ней нет: первый от саморевизии освобождён.
    #
    # Только пока саморевизия обязательна — держит смену (AUDIT_HOLDS_SHIFT). С 21 дек
    # 2026 не держит, водитель её не проводит, и снять строку было нечем (владелец,
    # 27 дек 2026: «сейчас пока саморевизия для открытия смены не обязательно. Убери
    # алерт из чек-листа на нее, а то его, получается, никак не снять»). Вернут
    # замок — вернётся и она.
    try:
        import driver_audit, driver_routes
        ждём_сами = [o for o in OFFICE_IDS if driver_routes.AUDIT_HOLDS_SHIFT and driver_audit.weekly_due(o, day)
                     and len(staff.here(staff.DISTRICT_DRIVERS.get(o) or [])) > 1]
        if ждём_сами:
            провели = await driver_audit.weekly_done(day)
            ждём_сами = [o for o in ждём_сами if o not in провели]
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] саморевизии не прочитаны: {e}")
        ждём_сами = []
    if ждём_сами:
        rows.append(_chk_row(
            "audit_self", "Саморевизия не проведена",
            " · ".join(OFFICE_CODES.get(o, o) for o in ждём_сами) if len(ждём_сами) > 1
            else f"{OFFICE_CODES.get(ждём_сами[0], '')} {OFFICE_NAMES.get(ждём_сами[0], '')}".strip(),
            False, now, driver_audit.weekly_due(ждём_сами[0], day), plan, go="shifts", n=len(ждём_сами)))

    # «Проверить саморевизию» (владелец, 20 дек 2026: «она просто должна оповещать
    # старшего, что ревизия была проведена, и её нужно просто проверить,
    # посмотреть. На это должен быть отдельный алерт в чек-листе»). Склад она не
    # меняет, решать в ней нечего — поэтому не в «Решениях по ревизиям», а своей
    # строкой, по одной на ревизию: красная с минуты, как водитель завершил, и
    # стоит, пока в её отчёте не нажали «Проверено» (stock_routes.handle_audit_seen).
    try:
        от_водителей = await db.driver_audits_unseen()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] ревизии водителей не прочитаны: {e}")
        от_водителей = []
    от_водителей.sort(key=lambda a: str(a.get("finished_at") or ""))
    for a in от_водителей:
        sh, ov, d = a.get("short") or {}, a.get("over") or {}, a.get("district") or ""
        # Только главное: с единицами и именем строка не входит в ширину
        # телефона, а кто провёл и что ещё нашлось — в самом отчёте.
        что = [f"{слово} {float(b.get('qty') or 0):g}".replace(".", ",")
               for слово, b in (("недостача", sh), ("излишки", ov)) if b]
        if not что and int(a.get("alien") or 0):
            что = [f"не из реестра {int(a['alien'])}"]
        hint = " · ".join([f"{OFFICE_CODES.get(d, '')} {OFFICE_NAMES.get(d, d)}".strip(),
                           *(что or ["всё сошлось"])])
        row = _chk_row("audit_drv", "Проверить саморевизию", hint, False, now, day, plan, go="audit_drv", n=1)
        at = _geo_dt(a.get("finished_at"))
        row.update({"state": "late",
                    "due": at.astimezone(DUBAI_TZ).strftime("%H:%M") if at else "",
                    "late_min": max(0, int((now - at.astimezone(DUBAI_TZ)).total_seconds() // 60)) if at else 0,
                    # Строк бывает несколько (районы, вторая за день): по ключу
                    # страница отличает их, когда обновляет чек-лист на месте.
                    "sid": f"{d}:{a.get('day') or ''}",
                    "tasks": [{"district": d, "day": a.get("day") or "",
                               "code": OFFICE_CODES.get(d, ""), "name": OFFICE_NAMES.get(d, "")}]})
        rows.append(row)

    # Закупочные цены. Без них склад не оценить в деньгах, а удержание за бой
    # считается по закупке. Строка есть, пока есть позиции без цены, и ведёт
    # прямо в прайс, где показаны они одни; заполнили все — строка уходит.
    try:
        import stock_value, stock_routes as SR
        cost = await stock_value.cost_map()
        no_cost = [pid for pid in SR._catalog() if not cost.get(pid)]
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] закупочные цены не прочитаны: {e}")
        no_cost = []
    if no_cost:
        n = len(no_cost)
        row = _chk_row("costs", "Не внесены цены в прайс",
                       f"{n} {_pl_positions(n)} без закупочной цены",
                       False, now, day, plan, go="prices", n=n)
        row.update({"state": "late", "due": "", "late_min": 0})
        rows.append(row)

    # Новые цены магазина (владелец, 30 окт 2026: «должно там гореть, пока
    # решение по новым ценам не принято»). При загрузке ответа разница цен
    # уходит в предложения прайса и одним сообщением в бот — сообщение
    # прочли и забыли, а строка не гаснет: есть, пока хоть одна цена ждёт
    # решения, горит красным с минуты загрузки и ведёт в прайс, где по каждой
    # «Принять» или «Оставить».
    try:
        import stock_value
        цены = await stock_value.price_proposals_pending()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] новые цены магазина не прочитаны: {e}")
        цены = []
    if цены:
        n = len(цены)
        hint = " · ".join(f"{p.get('name') or '—'} {_chk_price(p.get('ours'))} → {_chk_price(p.get('theirs'))}"
                          for p in цены[:3]) + (f" · ещё {n - 3}" if n > 3 else "")
        row = _chk_row("prices_new", "Новые цены магазина", hint, False, now, day, plan, go="prices", n=n)
        first = min((_geo_dt(p.get("at")) for p in цены if _geo_dt(p.get("at"))), default=None)
        row.update({"state": "late",
                    "due": first.astimezone(DUBAI_TZ).strftime("%H:%M") if first else "",
                    "late_min": max(0, int((now - first.astimezone(DUBAI_TZ)).total_seconds() // 60))
                    if first else 0})
        rows.append(row)

    # Штрафы, требующие решения (владелец, 22 сен 2026: «в чек-листе
    # обязательно, если требуется внимание на принятие решения по штрафу»):
    # строка есть, пока ждёт хоть один, горит с минуты, как его сформировала
    # программа, и ведёт прямо в окошко «Штрафы, требующие решения».
    try:
        import fines_auto
        wait = await db.fine_pending_list(status="pending")
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] штрафы на решение не прочитаны: {e}")
        wait = []
    if wait:
        what = {"meal": "питание", "fine": "штраф"}
        hint = " · ".join(f"{x.get('name') or '—'} — {what.get(fines_auto.action_of(x.get('kind') or ''), 'штраф')}"
                          for x in wait[:4]) + (f" · ещё {len(wait) - 4}" if len(wait) > 4 else "")
        row = _chk_row("fines", "Решения по штрафам", hint, False, now, day, plan, go="fines", n=len(wait))
        first = min((_geo_dt(x.get("at")) for x in wait if _geo_dt(x.get("at"))), default=None)
        row.update({"state": "late",
                    "due": first.astimezone(DUBAI_TZ).strftime("%H:%M") if first else "",
                    "late_min": max(0, int((now - first.astimezone(DUBAI_TZ)).total_seconds() // 60))
                    if first else 0})
        rows.append(row)

    # Сроки и оплаты аренды (владелец, 31 дек 2026: «хаб в котором можно будет
    # вести учет всего, машин, людей, смен, телефонов виз и всего всего
    # прочего»). «Сроки» — на месте строки «Визы» (6 окт 2026): визы, документы,
    # страховка машин, договоры вещей, у каждого своё «напомнить за». Вышел или
    # три дня — «опаздывает». Набор тот же, что на странице «Сроки» (hub_state).
    # «Отложить до завтра» (владелец, 28 ноя 2026): отметка visas_later на этих
    # рабочих сутках убирает строку до их конца; с новых суток она возвращается
    # сама. Сами сроки и напоминания отметка не трогает.
    # «Оплаты аренды» — платёж у рентакара один, как в «Финансах»; отложить её
    # нельзя, зелёная, пока до срока есть время.
    try:
        import hub_state
        книга = await hub_state.load(light=True)
        сроки = [] if (marks.get("visas_later") or {}).get("done") else hub_state.due(книга, day)
        аренда = hub_state.bills_due(книга, day)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] сроки и оплаты не прочитаны: {type(e).__name__}: {e}")
        сроки, аренда = [], []
    _дм = lambda iso: f"{iso[8:10]}.{iso[5:7]}"                                   # noqa: E731
    if сроки:
        слово = lambda r: r["key"] if r["key"] == "Emirates ID" else r["key"].lower()   # noqa: E731
        hint = " · ".join(f"{r['name']} {слово(r)} {_дм(r['date'])}" for r in сроки[:3]) + (
            f" · ещё {len(сроки) - 3}" if len(сроки) > 3 else "")
        row = _chk_row("visas", f"Сроки · {len(сроки)}", hint, False, now, day, plan, go="visas", n=len(сроки))
        row.update({"state": "late" if сроки[0]["n"] <= 3 else "now", "due": "", "late_min": 0})
        rows.append(row)
    if аренда:
        когда = lambda x: "просрочено" if x["late"] else "сегодня" if x["due"] <= day else _дм(x["due"])   # noqa: E731
        hint = " · ".join(f"{x['name']} {когда(x)}" for x in аренда[:3]) + (
            f" · ещё {len(аренда) - 3}" if len(аренда) > 3 else "")
        row = _chk_row("rents", f"Оплаты аренды · {len(аренда)}", hint, False, now, day, plan, go="rents", n=len(аренда))
        row.update({"state": "late" if any(x["late"] for x in аренда)
                    else "now" if any(x["due"] <= day for x in аренда) else "soon", "due": "", "late_min": 0,
                    # Сами платежи: страница рисует их панелью, по строке на рентакара.
                    "till": hub_state.plus(day, hub_state.SOON), "bills": аренда})
        rows.append(row)

    # Сверка смены (владелец, 9 окт 2026): несовпадения без ответа оператора и
    # правки без ответа — красным; подтверждённые факты с разницей — пока
    # владелец не отметил, что посмотрел (излишек остаётся доходом дня, но
    # горит здесь).
    try:
        import shift_recon
        rc_items = await shift_recon.checklist_items(
            day, list((await db.orders_from(_bizday.since_utc(day))).values()))
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] сверка не прочитана: {e}")
        rc_items = []
    if rc_items:
        seen = bool((marks.get("recon") or {}).get("done"))
        bad = any(x["bad"] for x in rc_items)
        hint = " · ".join(x["text"] for x in rc_items[:4]) + (f" · ещё {len(rc_items) - 4}" if len(rc_items) > 4 else "")
        row = _chk_row("recon", "Сверка смены", hint, seen and not bad, now, day, plan, go="cash", n=len(rc_items))
        row.update({"state": "done" if (seen and not bad) else ("late" if bad else "now"),
                    "due": "", "late_min": 0})
        rows.append(row)

    # Отчёт кошелька (владелец, 15 дек 2026 — см. _wallet_report_wait): строка
    # есть с девяти утра, пока за сегодня отчёт не загружен, красная с первой
    # минуты и ведёт в «Кошелёк», где кнопка «Загрузить отчёт». В подписи — когда
    # загружен последний: видно, насколько цифры кошелька отстали.
    try:
        отчёты = await db.wallet_reports(limit=1)
        последний = _geo_dt((отчёты[0] or {}).get("at")) if отчёты else None
        ждём = _wallet_report_wait(now, последний)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[chk] отчёты кошелька не прочитаны: {e}")
        последний, ждём = None, None
    if ждём:
        if последний:
            когда = последний.astimezone(DUBAI_TZ)
            hint = f"последний загружен {_day_human(когда.date().isoformat())} в {когда.strftime('%H:%M')}"
        else:
            hint = "отчёт ещё не загружали"
        row = _chk_row("wallet_report", "Загрузить отчёт крипты", hint, False, now, day, plan,
                       go="wallet", n=1)
        row.update({"state": "late", "due": ждём.strftime("%H:%M"), "due_at": ждём.isoformat(),
                    "late_min": max(0, int((now - ждём).total_seconds() // 60))})
        rows.append(row)

    ops_row = await _order_ops_row(day, order, now, plan)
    if ops_row:
        rows.append(ops_row)

    # Порядок задан планом и не пляшет по цвету: список должен читаться как
    # один и тот же список, а не пересобираться каждый час.
    rank = {p[0]: i for i, p in enumerate(plan)}
    rows.sort(key=lambda r: rank.get(r["id"], 99))
    counts = {k: sum(1 for r in rows if r["state"] == k)
              for k in ("late", "now", "soon", "done")}
    return web.json_response({
        "now": now.isoformat(), "time": now.strftime("%H:%M"), "day": day,
        "rows": rows, "counts": counts,
        # Состояние заявки для плашек-действий на строке (11 окт 2026) — той
        # заявки, о которой строка. order_mark_day — под каким днём лежат её
        # отметки (день её закупки): туда страница и шлёт «Отправил в магазин»,
        # «Снять отметку» и «Сегодня не заказываем». Под сутки чек-листа они
        # ушли бы на прошлую заявку, а строка новой не шелохнулась бы.
        "order_skip": bool((order["marks"].get("order_skip") or {}).get("done")),
        "order_sent": bool((order["marks"].get("order_sent") or {}).get("done")),
        "order_answered": bool(sup["exists"]),
        "order_mark_day": order["buy"],
    }, headers=CORS_HEADERS)


@require_owner
async def handle_geo_unlock(request):
    """Открыть водителю вход, закрытый сторожем геопозиции.

    То же, что кнопка под сообщением бота, но из панели: старший может
    решать там, где смотрит. Водителю пишет бот; кнопка в чате владельца
    остаётся, второе нажатие по ней замка не найдёт и только уберёт её."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    name = (body.get("name") or "").strip()
    if not name:
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    u = request.get("owner_user") or {}
    full = (u.get("full_name") or f'{u.get("first_name", "")} {u.get("last_name", "")}').strip()
    if not await geo_open(name, staff.display_name(request.get("owner_id"), full)):
        return web.json_response({"error": "not_locked"}, status=409, headers=CORS_HEADERS)
    return web.json_response({"ok": True, "name": name}, headers=CORS_HEADERS)


async def geo_open(name: str, who: str) -> bool:
    """Снять замок и сказать об этом водителю. False — замка не было."""
    if not await db.geo_lock_clear_name(name, who, datetime.now(timezone.utc)):
        return False
    log.info(f"[team] замок снят из панели: {name} — {who}")
    try:
        import geo_watch
        await geo_watch._driver(name, "✅ Доступ в приложение открыт. Включите "
                                      "трансляцию геопозиции и откройте смену.")
        await db.insert_notification("drivers.geo_on",
                                     f"🔓 *{_md(name)}*: доступ открыт — {_md(who)}")
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[team] после снятия замка: {e}")
    return True


@require_owner
async def handle_shift_state(request):
    """Смена по районам одной строкой — для плитки на «Районах»: сколько
    открыто или закрыто из скольких, и какая половина суток сейчас."""
    day = (request.query.get("day") or "").strip()
    now = datetime.now(DUBAI_TZ)
    if not day:
        day = _biz_day_start(now).date().isoformat()
    sh = await _chk_shift(day)
    closing = now >= _chk_at(day, CHK_SHIFT_CLOSE[0], CHK_SHIFT_CLOSE[2])
    out = {"day": day, "total": sh["total"], "open": sh["open"], "closed": sh["closed"],
           "phase": "closing" if closing else "opening", "waiting": sh.get("waiting") or {}}
    return web.json_response(out, headers=CORS_HEADERS)


@require_owner
async def handle_checklist_mark(request):
    """Отметить пункт, который система знать не может."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    day = (body.get("day") or "").strip()
    item = (body.get("item") or "").strip()
    # visas_later — «Отложить до завтра» на карточке виз (28 ноя 2026): та же
    # отметка на рабочих сутках, что и order_skip.
    ok_item = item in CHK_MANUAL | {"recon", "order_skip", "visas_later"} or (
        item.startswith("cash:") and item[5:] in OFFICE_IDS)
    if not day or not ok_item:
        return web.json_response({"error": "bad_args"}, status=400, headers=CORS_HEADERS)
    who = str(request.get("owner_id") or "")
    if item.startswith("cash:"):
        # «Получил» по району закрывает и перенесённые в него дни. С only —
        # забираем ровно за один день, остальное остаётся в переносе.
        only = (body.get("only") or "").strip()
        if only and not (len(only) == 10 and only[4] == only[7] == "-"):
            return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
        if only and only > day:
            return web.json_response({"error": "future"}, status=400, headers=CORS_HEADERS)
        u = request.get("owner_user") or {}
        name = (u.get("full_name") or f'{u.get("first_name", "")} {u.get("last_name", "")}').strip()
        err = await cash_receive(day, item[5:], bool(body.get("done")), who, only, name)
        if err:
            return web.json_response({"error": err}, status=409, headers=CORS_HEADERS)
    else:
        await db.checklist_set(day, item, bool(body.get("done")), who)
    return web.json_response({"ok": True}, headers=CORS_HEADERS)


@require_owner
async def handle_cash_later(request):
    """POST {day, on, districts?} — «Соберу завтра»: районы, где выручку ещё не
    получили, помечаются отложенными (on=false — снять). Без списка — все
    такие районы дня. Переедет выручка на завтра и без этой отметки; отметка
    говорит, что это решение, и строка чек-листа за день не горит."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    day = str(body.get("day") or "").strip()
    try:
        datetime.strptime(day, "%Y-%m-%d")
    except ValueError:
        return web.json_response({"error": "bad_day"}, status=400, headers=CORS_HEADERS)
    on = body.get("on") is not False
    want = [d for d in (body.get("districts") or []) if d in OFFICE_IDS]
    cr = await cash_round(day)
    who = str(request.get("owner_id") or "")
    changed = []
    for x in cr["districts"]:
        if want and x["id"] not in want:
            continue
        if on and not x["done"] and not x["empty"] and not x["later"]:
            await db.checklist_put(day, f"cash:{x['id']}", {"later": True, "by": who})
            changed.append(x["id"])
        elif not on and x["later"]:
            await db.checklist_put(day, f"cash:{x['id']}", None)
            changed.append(x["id"])
    log.info(f"[cash] {day}: «соберу завтра» {'поставлено' if on else 'снято'} — "
             f"{', '.join(OFFICE_CODES.get(o, o) for o in changed) or 'нечего'}")
    return web.json_response({"ok": True, "changed": changed, **(await cash_round(day))},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ── История заказов ────────────────────────────────────────────────────────
# Заказы до сих пор жили кусками: пятнадцать последних в карточке района,
# четыре списка по статусам в шите «Заказы», три строки в карточке клиента.
# На вопрос «что и куда сегодня ехало» ни один из них не отвечал: в общем
# списке не видно района, а в районе видно только хвост.
#
# Здесь один список на всё окно, с разбивкой по районам и фильтрами. Разбивка
# и есть ответ: сначала район со своим итогом, под ним его заказы.

ORD_STATUS = {
    "delivered": ("delivered",),
    "route":     ("approved",),
    "new":       ("pending",),
    "cancelled": ("cancelled", "declined"),
}


@require_owner
async def handle_orders(request):
    """GET /api/owner/orders — все заказы окна, сгруппированные по районам.

    Параметры те же, что у района: period, day_offset, from/to. Плюс свои:
    district (id или пусто — все), status (см. ORD_STATUS), q (поиск по номеру,
    адресу, имени клиента, водителю), limit."""
    await _staff_fresh()
    period = request.query.get("period", "today")
    if period not in VALID_PERIODS:
        period = "today"
    try:
        day_offset = max(0, min(365, int(request.query.get("day_offset", "0") or 0)))
    except ValueError:
        day_offset = 0
    frm = (request.query.get("from") or "").strip()
    to = (request.query.get("to") or "").strip()
    custom = None
    if frm and to:
        try:
            custom = _range_window(frm, to)
        except ValueError:
            custom = None

    district = (request.query.get("district") or "").strip()
    status = (request.query.get("status") or "").strip()
    q = (request.query.get("q") or "").strip().lower().lstrip("#")
    try:
        limit = max(20, min(600, int(request.query.get("limit", "300") or 300)))
    except ValueError:
        limit = 300

    all_orders = await db.get_all_orders()
    ref = (_now_dubai() - timedelta(days=day_offset)) if day_offset else None
    start, end, _ps, _pe = custom or _period_window(period, ref)
    pairs = _all_orders_in_window(all_orders, start, end)

    want = ORD_STATUS.get(status)
    rows = []
    for dt, o in sorted(pairs, key=lambda p: p[0], reverse=True):
        oid = o.get("office_id") or ""
        if district and oid != district:
            continue
        if want and o.get("status") not in want:
            continue
        if q:
            hay = " ".join(str(x or "").lower() for x in (
                o.get("order_id"), o.get("address"), o.get("customer_name"),
                o.get("driver"), o.get("phone")))
            if q not in hay:
                continue
        rows.append((oid, _order_summary(o)))

    # Итог по каждому району считаем по всем найденным строкам, а не по
    # показанным: обрезка списка не должна менять сумму под заголовком.
    by = {}
    for oid, r in rows:
        g = by.setdefault(oid, {"id": oid, "code": OFFICE_CODES.get(oid, ""),
                                "name": OFFICE_NAMES.get(oid, "Без района"),
                                "orders": 0, "delivered": 0, "aed": 0, "rows": []})
        g["orders"] += 1
        if r["status"] == "delivered":
            g["delivered"] += 1
            g["aed"] += int(r["total"] or 0)
    for oid, r in rows[:limit]:
        by[oid]["rows"].append(r)

    order_of = {o: i for i, o in enumerate(OFFICE_IDS)}
    groups = sorted(by.values(), key=lambda g: order_of.get(g["id"], 99))

    return web.json_response({
        "window": {"date": start.strftime("%Y-%m-%d"), "period": period,
                   "day_offset": day_offset,
                   "today": _biz_day_start(_now_dubai()).strftime("%Y-%m-%d")},
        "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""),
                       "name": OFFICE_NAMES.get(o, o)} for o in OFFICE_IDS],
        "total": len(rows), "shown": min(len(rows), limit),
        "delivered": sum(g["delivered"] for g in groups),
        "aed": sum(g["aed"] for g in groups),
        "groups": groups,
    }, headers=CORS_HEADERS)


# ── Визы (владелец, 6 окт 2026: «нужно придумать этому учёт, и чтобы в
# чек-листе было, что скоро у кого-то заканчивается виза») ──────────────────
# У каждого — дата окончания, «за пределами ОАЭ» (виза не считается) и
# заметка. Список — все водители реестра (и уехавшие) и операторы, плюс те,
# кого записали руками. В чек-листе строка «Визы», пока у кого-то срок
# в ближайшие две недели или уже вышел.
VISA_HORIZON_DAYS = 14

# Отложить напоминание по человеку (владелец, 17 ноя 2026: «чтобы можно было
# настраивать отдельно по каждому человеку, как в будильнике в эпл, snooze,
# типа отложить… чтобы из-за этого человека виза в чек-лист всплывала не за 10,
# а за 9 или 8 или 7 или 5, как ему угодно… но не меньше 3 дней можно
# поставить»). У человека свой срок — за сколько дней до конца визы он встаёт
# в строку «Визы» чек-листа: от VISA_REMIND_MIN до общего VISA_HORIZON_DAYS.
# Своего нет — общий. Позже общего напомнить нельзя, раньше трёх дней — тоже:
# три дня и меньше строка уже красная.
VISA_REMIND_MIN = 3


def _visa_remind(v: dict) -> int:
    """За сколько дней до конца визы человек встаёт в чек-лист."""
    try:
        n = int((v or {}).get("remind") or 0)
    except (TypeError, ValueError):
        n = 0
    return n if VISA_REMIND_MIN <= n < VISA_HORIZON_DAYS else VISA_HORIZON_DAYS


def _visa_until(v: dict) -> str:
    """Записанный срок визы ГГГГ-ММ-ДД или пусто (мусор в базе — тоже пусто)."""
    until = str((v or {}).get("until") or "")
    try:
        datetime.strptime(until, "%Y-%m-%d")
    except ValueError:
        return ""
    return until


def _visas_reply(day: str, people: list, **extra) -> dict:
    return {**extra, "today": day, "horizon": VISA_HORIZON_DAYS, "remind_min": VISA_REMIND_MIN,
            "people": people}


def _visa_people() -> list:
    """Кто есть в штате: (имя, роль, код района)."""
    out, seen = [], set()
    for d in staff.all_drivers():
        n = str(d.get("name") or "").strip()
        if n and n not in seen and not d.get("test"):
            seen.add(n); out.append((n, "driver", OFFICE_CODES.get(d.get("district") or "", "")))
    for n in staff.operator_names():
        n = str(n or "").strip()
        if n and n not in seen:
            seen.add(n); out.append((n, "operator", ""))
    return out


async def _visas_view(day: str) -> list:
    rows = {str(v.get("_id") or ""): v for v in await db.visas_all()}
    today = datetime.strptime(day, "%Y-%m-%d").date()
    out = []
    люди = _visa_people()
    # Ученики (trainee.py) — тоже в штате и тоже с визой; в реестре их нет.
    try:
        import trainee as _tr
        есть = {p[0] for p in люди}
        люди += [(t["name"], "trainee", t["district_code"]) for t in await _tr.active(day) if t["name"] not in есть]
    except Exception as e:                               # noqa: BLE001
        log.warning(f"[visa] ученики не прочитаны: {e}")
    for name, role, code in люди + [(n, "", "") for n in rows if n not in {p[0] for p in люди}]:
        v = rows.get(name) or {}
        until = str(v.get("until") or "")
        days = None
        if until:
            try:
                days = (datetime.strptime(until, "%Y-%m-%d").date() - today).days
            except ValueError:
                until, days = "", None
        out.append({"name": name, "role": role, "code": code, "until": until, "days": days,
                    "abroad": bool(v.get("abroad")), "note": str(v.get("note") or ""),
                    "away": staff.is_away(name), "by": str(v.get("by") or ""),
                    # За сколько дней до срока человек встаёт в чек-лист: свой
                    # (отложено) или общий.
                    "remind": _visa_remind(v)})
    # ближайшие сверху; без даты — после; уехавшие и за пределами ОАЭ — в конце
    out.sort(key=lambda x: (x["abroad"] or x["away"], x["days"] is None, x["days"] if x["days"] is not None else 0, x["name"]))
    return out


async def _visas_due(day: str, horizon: int = VISA_HORIZON_DAYS) -> list:
    """Кому пора продлевать: срок в ближайшие horizon дней или уже вышел.
    Уехавшие и «за пределами ОАЭ» не считаются. У кого напоминание отложено
    (свой срок, _visa_remind) — встаёт в список за свои дни, не раньше."""
    out = []
    for v in await _visas_view(day):
        if v["days"] is None or v["abroad"] or v["away"]:
            continue
        if v["days"] <= min(horizon, v["remind"]):
            d = datetime.strptime(v["until"], "%Y-%m-%d")
            out.append({**v, "until_t": d.strftime("%d.%m")})
    out.sort(key=lambda x: x["days"])
    return out


@require_owner
async def handle_visas(request):
    """GET /api/owner/visas — все люди со сроками виз."""
    day = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    return web.json_response(_visas_reply(day, await _visas_view(day)), headers=CORS_HEADERS)


@require_owner
async def handle_visas_set(request):
    """POST /api/owner/visas {name, until, abroad, note, as} — записать срок."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()[:40]
    if not name:
        return web.json_response({"error": "no_name"}, status=400, headers=CORS_HEADERS)
    until = str(body.get("until") or "").strip()[:10]
    if until:
        try:
            datetime.strptime(until, "%Y-%m-%d")
        except ValueError:
            return web.json_response({"error": "bad_date"}, status=400, headers=CORS_HEADERS)
    who = str(body.get("as") or "").strip()[:60] or _owner_name(request)
    fields = {"until": until, "abroad": bool(body.get("abroad")),
              "note": str(body.get("note") or "").strip()[:80], "by": who}
    # Продлили визу — дата позже прежней (или прежней не было): свой срок
    # напоминания был поставлен под старую визу, с новой человек напоминает о
    # себе как все, за общий срок (владелец, 30 ноя 2026: «они продлили визы,
    # даты обновились, а таймер остался — он должен сбрасываться снова до
    # обычных настроек, когда они её обновили»). Та же дата, дата раньше
    # (поправка), «за пределами ОАЭ» и заметка напоминание не трогают.
    old = next((v for v in await db.visas_all() if str(v.get("_id") or "") == name), {})
    renewed = bool(until) and until > _visa_until(old)
    if renewed and _visa_remind(old) < VISA_HORIZON_DAYS:
        fields["remind"] = None
    await db.visa_set(name, fields)
    log.info(f"[visa] {name}: до {until or '—'}{' · за пределами ОАЭ' if body.get('abroad') else ''}"
             + (" · продлена, напоминание снова общее" if "remind" in fields else "") + f" · {who}")
    day = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    return web.json_response(_visas_reply(day, await _visas_view(day), ok=True), headers=CORS_HEADERS)


@require_owner
async def handle_visas_remind(request):
    """POST /api/owner/visas/remind {name, days, as} — за сколько дней до конца
    визы человек встаёт в чек-лист. От VISA_REMIND_MIN до общего срока; общий —
    значит своего срока у человека нет. Срок визы, «за пределами ОАЭ» и
    заметку не трогает."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    name = str(body.get("name") or "").strip()[:40]
    if not name:
        return web.json_response({"error": "no_name"}, status=400, headers=CORS_HEADERS)
    raw = body.get("days")
    # Только целое число дней: 7, «7». Дробное, пустое и «да» — не срок.
    try:
        days = int(str(raw).strip()) if not isinstance(raw, (bool, float)) else None
    except (TypeError, ValueError):
        days = None
    if days is None:
        return web.json_response({"error": "bad_days"}, status=400, headers=CORS_HEADERS)
    if days < VISA_REMIND_MIN:
        return web.json_response({"error": "too_small", "min": VISA_REMIND_MIN}, status=400, headers=CORS_HEADERS)
    if days > VISA_HORIZON_DAYS:
        return web.json_response({"error": "too_big", "max": VISA_HORIZON_DAYS}, status=400, headers=CORS_HEADERS)
    who = str(body.get("as") or "").strip()[:60] or _owner_name(request)
    await db.visa_set(name, {"remind": days if days < VISA_HORIZON_DAYS else None, "remind_by": who})
    log.info(f"[visa] {name}: напомнить за {days} дн"
             + (" (общий срок)" if days >= VISA_HORIZON_DAYS else "") + f" · {who}")
    day = _biz_day_start(datetime.now(DUBAI_TZ)).date().isoformat()
    return web.json_response(_visas_reply(day, await _visas_view(day), ok=True), headers=CORS_HEADERS)


def setup(app):
    """Wire owner routes into the aiohttp app. Called from api_server.main()."""
    app.on_startup.append(lambda _: _backfill_delivery_times())
    async def _start_monitors(_):
        asyncio.ensure_future(_monitor_pending_orders())
        asyncio.ensure_future(_monitor_quiet_hours())
    app.on_startup.append(_start_monitors)
    app.router.add_route("OPTIONS", "/api/owner/ping",    handle_ping)
    app.router.add_get(             "/api/owner/ping",    handle_ping)
    app.router.add_route("OPTIONS", "/api/owner/finance", handle_finance)
    app.router.add_get(             "/api/owner/finance", handle_finance)
    app.router.add_route("OPTIONS", "/api/owner/office",  handle_office)
    app.router.add_get(             "/api/owner/office",  handle_office)
    app.router.add_route("OPTIONS", "/api/owner/operators", handle_operators)
    app.router.add_get(             "/api/owner/operators", handle_operators)
    app.router.add_route("OPTIONS", "/api/owner/staff", handle_staff)
    app.router.add_get(             "/api/owner/staff", handle_staff)
    app.router.add_route("OPTIONS", "/api/owner/staff/set", handle_staff_set)
    app.router.add_post(            "/api/owner/staff/set", handle_staff_set)
    app.router.add_route("OPTIONS", "/api/owner/staff/gear", handle_staff_gear)
    app.router.add_post(            "/api/owner/staff/gear", handle_staff_gear)
    # Приём машины: у каждой ручки своя строка OPTIONS, иначе предполёт 405.
    app.router.add_route("OPTIONS", "/api/owner/car-intakes", handle_car_intakes)
    app.router.add_get(             "/api/owner/car-intakes", handle_car_intakes)
    app.router.add_route("OPTIONS", "/api/owner/car-intakes/skip", handle_car_intake_skip)
    app.router.add_post(            "/api/owner/car-intakes/skip", handle_car_intake_skip)
    app.router.add_route("OPTIONS", "/api/owner/car-intakes/void", handle_car_intake_void)
    app.router.add_post(            "/api/owner/car-intakes/void", handle_car_intake_void)
    app.router.add_route("OPTIONS", "/api/owner/car-intakes/photo", handle_car_intake_photo)
    app.router.add_get(             "/api/owner/car-intakes/photo", handle_car_intake_photo)
    app.router.add_route("OPTIONS", "/api/owner/staff/reset", handle_staff_reset)
    app.router.add_post(            "/api/owner/staff/reset", handle_staff_reset)
    for _p, _h in (("/api/owner/drivers/add", handle_drivers_add),
                   ("/api/owner/drivers/code", handle_drivers_code),
                   ("/api/owner/drivers/unlink", handle_drivers_unlink),
                   ("/api/owner/drivers/tracker", handle_drivers_tracker),
                   ("/api/owner/drivers/car", handle_drivers_car),
                   ("/api/owner/cars/assign", handle_cars_assign),
                   ("/api/owner/cars/repair", handle_cars_repair),
                   ("/api/owner/cars/save", handle_cars_save),
                   ("/api/owner/cars/delete", handle_cars_delete)):
        app.router.add_route("OPTIONS", _p, _h)
        app.router.add_post(_p, _h)
    app.router.add_route("OPTIONS", "/api/owner/cars/repairs", handle_cars_repairs)
    app.router.add_get(             "/api/owner/cars/repairs", handle_cars_repairs)
    app.router.add_route("OPTIONS", "/api/owner/visas", handle_visas)
    app.router.add_get(             "/api/owner/visas", handle_visas)
    app.router.add_post(            "/api/owner/visas", handle_visas_set)
    app.router.add_route("OPTIONS", "/api/owner/visas/remind", handle_visas_remind)
    app.router.add_post(            "/api/owner/visas/remind", handle_visas_remind)
    app.router.add_route("OPTIONS", "/api/owner/promotions", handle_promotions)
    app.router.add_get(             "/api/owner/promotions", handle_promotions)
    app.router.add_route("OPTIONS", "/api/owner/where", handle_where)
    app.router.add_get(             "/api/owner/where", handle_where)
    app.router.add_route("OPTIONS", "/api/owner/where/route", handle_where_route)
    app.router.add_get(             "/api/owner/where/route", handle_where_route)
    app.router.add_route("OPTIONS", "/api/owner/promo",   handle_promo)
    app.router.add_get(             "/api/owner/promo",   handle_promo)
    app.router.add_route("OPTIONS", "/api/owner/customers",              handle_customers)
    app.router.add_get(             "/api/owner/customers",              handle_customers)
    # «count» раньше «{telegram_id}»: иначе слово ушло бы в карточку клиента.
    app.router.add_route("OPTIONS", "/api/owner/customers/count",        handle_customers_count)
    app.router.add_get(             "/api/owner/customers/count",        handle_customers_count)
    app.router.add_route("OPTIONS", "/api/owner/customers/{telegram_id}", handle_customer_detail)
    app.router.add_get(             "/api/owner/customers/{telegram_id}", handle_customer_detail)
    app.router.add_route("OPTIONS", "/api/owner/customers/{telegram_id}/{action:ban|unban}", handle_customer_ban)
    app.router.add_post(            "/api/owner/customers/{telegram_id}/{action:ban|unban}", handle_customer_ban)
    app.router.add_route("OPTIONS", "/api/owner/customers/{telegram_id}/debt", handle_customer_debt)
    app.router.add_post(            "/api/owner/customers/{telegram_id}/debt", handle_customer_debt)
    app.router.add_route("OPTIONS", "/api/owner/archive", handle_archive)
    app.router.add_get(             "/api/owner/archive", handle_archive)
    app.router.add_route("OPTIONS", "/api/owner/archive/export", handle_archive_export)
    app.router.add_post(            "/api/owner/archive/export", handle_archive_export)
    app.router.add_get(             "/api/owner/archive/file", handle_archive_file)
    app.router.add_route("OPTIONS", "/api/owner/where/panic", handle_where_panic)
    app.router.add_post(            "/api/owner/where/panic", handle_where_panic)
    app.router.add_route("OPTIONS", "/api/owner/tetris", handle_tetris)
    app.router.add_post(            "/api/owner/tetris", handle_tetris)
    app.router.add_route("OPTIONS", "/api/owner/panic", handle_owner_panic)
    app.router.add_post(            "/api/owner/panic", handle_owner_panic)
    app.router.add_route("OPTIONS", "/api/owner/notifications", handle_notifications)
    app.router.add_get(             "/api/owner/notifications", handle_notifications)
    app.router.add_route("OPTIONS", "/api/owner/checklist", handle_checklist)
    app.router.add_route("OPTIONS", "/api/owner/orders", handle_orders)
    app.router.add_get(             "/api/owner/orders", handle_orders)
    app.router.add_get(             "/api/owner/checklist", handle_checklist)
    app.router.add_route("OPTIONS", "/api/owner/shift-state", handle_shift_state)
    app.router.add_get(             "/api/owner/shift-state", handle_shift_state)
    app.router.add_route("OPTIONS", "/api/owner/checklist/mark", handle_checklist_mark)
    app.router.add_route("OPTIONS", "/api/owner/cash-round", handle_cash_round)
    app.router.add_get(             "/api/owner/cash-round", handle_cash_round)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/later", handle_cash_later)
    app.router.add_post(            "/api/owner/cash-round/later", handle_cash_later)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/fact", handle_cash_fact)
    app.router.add_post(            "/api/owner/cash-round/fact", handle_cash_fact)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/driver", handle_cash_driver)
    app.router.add_get(             "/api/owner/cash-round/driver", handle_cash_driver)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/history", handle_cash_history)
    app.router.add_get(             "/api/owner/cash-round/history", handle_cash_history)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/days", handle_cash_days)
    app.router.add_get(             "/api/owner/cash-round/days", handle_cash_days)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/detail", handle_cash_detail)
    app.router.add_get(             "/api/owner/cash-round/detail", handle_cash_detail)
    app.router.add_route("OPTIONS", "/api/owner/cash-round/back", handle_cash_back)
    app.router.add_post(            "/api/owner/cash-round/back", handle_cash_back)
    app.router.add_route("OPTIONS", "/api/owner/geo-unlock", handle_geo_unlock)
    app.router.add_post(            "/api/owner/geo-unlock", handle_geo_unlock)
    app.router.add_route("OPTIONS", "/api/owner/pos", handle_pos)
    app.router.add_post(            "/api/owner/pos", handle_pos)
    app.router.add_get(             "/api/owner/pos", handle_pos_who)
    app.router.add_post(            "/api/owner/checklist/mark", handle_checklist_mark)
    app.router.add_route("OPTIONS", "/api/owner/notif-prefs", handle_notif_prefs_get)
    app.router.add_get(             "/api/owner/notif-prefs", handle_notif_prefs_get)
    app.router.add_post(            "/api/owner/notif-prefs", handle_notif_prefs_set)
    app.router.add_route("OPTIONS", "/api/owner/notif-test",  handle_notif_test)
    app.router.add_post(            "/api/owner/notif-test",  handle_notif_test)
    app.router.add_route("OPTIONS", "/api/owner/catalog",                handle_catalog_list)
    app.router.add_get(             "/api/owner/catalog",                handle_catalog_list)
    app.router.add_route("OPTIONS", "/api/owner/catalog/{product_id}",   handle_catalog_update)
    app.router.add_post(            "/api/owner/catalog/{product_id}",   handle_catalog_update)
    app.router.add_route("OPTIONS", "/api/owner/managers",                handle_managers_list)
    app.router.add_get(             "/api/owner/managers",                handle_managers_list)
    app.router.add_post(            "/api/owner/managers",                handle_manager_add)
    app.router.add_route("OPTIONS", "/api/owner/managers/{telegram_id}",  handle_manager_remove)
    app.router.add_delete(          "/api/owner/managers/{telegram_id}",  handle_manager_remove)
    app.router.add_route("OPTIONS", "/api/owner/managers/{telegram_id}/{action:block|unblock}", handle_manager_block)
    app.router.add_post(            "/api/owner/managers/{telegram_id}/{action:block|unblock}", handle_manager_block)
    app.router.add_route("OPTIONS", "/api/owner/access-log",                                    handle_access_log_list)
    app.router.add_get(             "/api/owner/access-log",                                    handle_access_log_list)
    app.router.add_route("OPTIONS", "/api/owner/access-log/{telegram_id}/{action:block|unblock|approve}", handle_access_log_action)
    app.router.add_post(            "/api/owner/access-log/{telegram_id}/{action:block|unblock|approve}", handle_access_log_action)
