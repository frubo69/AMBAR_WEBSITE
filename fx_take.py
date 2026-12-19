"""Наш курс приёма валюты у клиентов (владелец, 19 сен 2026: «для клиентов у
нас другой курс, наш внутренний, он есть у водителей — у раздела курсы добавь
ещё наш внутренний курс, чтобы мы могли его посмотреть и менять»).

По нему водитель называет клиенту сумму в валюте (меню «Валютой» на карточке
заказа), и в момент выбора он замораживается на заказе (driver_routes.handle_fx):
поменяли курс — меняются новые выборы, уже выбранные на заказах остаются как
были. Это не курс обменника (rates.py) — это наша цена, и решает её владелец.

Живёт в базе (fx_take), по умолчанию — числа, что стояли в коде с 15 сен 2026;
каждое изменение — в журнал (fx_take_log): кто, когда, с какого на какое.
Список валют — прежние четыре: ими и платят.
"""
from __future__ import annotations

import asyncio
import logging
import time as _t
from decimal import Decimal, InvalidOperation

import db

log = logging.getLogger(__name__)

DEFAULT = [
    {"code": "USD", "name": "Доллар США", "rate": 3.5},
    {"code": "EUR", "name": "Евро", "rate": 4.0},
    {"code": "GBP", "name": "Фунт стерлингов", "rate": 4.5},
    {"code": "SAR", "name": "Риал", "rate": 1.0},
]
CODES = [r["code"] for r in DEFAULT]
# Дирхамов за единицу: риял — около одного, фунт — около пяти. Выше пятидесяти
# не бывает ни у одной из четырёх — это опечатка (35 вместо 3.5).
RATE_MAX = 50.0
TTL = 30.0                  # список заказов водителя опрашивается раз в 5 с —
                            # база не должна отвечать на каждый опрос

_CACHE: dict = {"at": 0.0, "rows": None}
# Проверка «курс тот же, что был на экране» и запись — одним шагом: два телефона не перепишут друг друга.
_LOCK = asyncio.Lock()
_ANY = object()             # was не прислали (прежняя страница STAR) — пишем без сверки, как раньше


def drop() -> None:
    _CACHE["at"] = 0.0


def _rate_of(saved: dict, code: str) -> float:
    """Действующий курс валюты: вписанный в STAR, иначе — по умолчанию."""
    s = saved.get(code) or {}
    try:
        v = float(s.get("rate") or 0)
    except (TypeError, ValueError):
        v = 0.0
    return v if 0 < v <= RATE_MAX else next(r["rate"] for r in DEFAULT if r["code"] == code)


def _value(rate):
    """Курс, как его набрали («3,55» и «3.55» — одно число), или None: не число, ноль и меньше, больше
    RATE_MAX — и число, которое в базе не встанет таким, как набрано (больше 15 значащих цифр). Не
    округляем: с 19 дек 2026 STAR сверяет записанное с набранным (пакет «Курсы валют»), и округлённое
    до 4 знаков «3.12345» он счёл бы незаписанным."""
    try:
        d = Decimal(str(rate).strip().replace(",", "."))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not d.is_finite():
        return None
    v = float(d)
    if not (0 < v <= RATE_MAX) or Decimal(repr(v)) != d:
        return None
    return v


async def rates() -> list:
    """[{code, name, rate, by_name, at}] — вписанное в STAR поверх умолчаний."""
    now = _t.monotonic()
    if _CACHE["rows"] is not None and now - _CACHE["at"] < TTL:
        return [dict(r) for r in _CACHE["rows"]]
    try:
        saved = await db.fx_take_all()
    except Exception as e:                        # noqa: BLE001
        log.warning(f"[fx_take] курс для клиентов не прочитан, беру по умолчанию: {e}")
        saved = {}
    rows = []
    for r in DEFAULT:
        s = saved.get(r["code"]) or {}
        rows.append({**r, "rate": _rate_of(saved, r["code"]),
                     "by_name": s.get("by_name") or "", "at": s.get("at") or ""})
    _CACHE.update(at=now, rows=rows)
    return [dict(r) for r in rows]


async def set_rate(code: str, rate, who: str = "", was=_ANY) -> tuple:
    """(ok, строка или ошибка). Меняет курс одной валюты и пишет в журнал.

    was — курс, что был на экране у того, кто меняет (STAR с 19 дек 2026): курс уже другой (поменяли с
    другого телефона) — не пишем, "conflict"; уже стоит новый (повтор после оборванного ответа) — второй
    раз не пишем, ответ тот же; курс из базы не прочитан — не пишем, "unavailable"."""
    code = str(code or "").strip().upper()
    if code not in CODES:
        return False, "unknown_code"
    v = _value(rate)
    if v is None:
        return False, "bad_rate"
    async with _LOCK:
        if was is _ANY:
            cur = next((r["rate"] for r in await rates() if r["code"] == code), None)
        else:
            try:
                cur = _rate_of(await db.fx_take_all(), code)
            except Exception as e:                # noqa: BLE001
                log.warning(f"[fx_take] курс для клиентов не прочитан, не пишу: {e}")
                return False, "unavailable"
            if cur == v:
                drop()
                row = next(r for r in await rates() if r["code"] == code)
                return True, {**row, "was": cur}
            if _value(was) != cur:
                return False, "conflict"
        await db.fx_take_put(code, v, who)
        try:
            await db.fx_take_log_add({"code": code, "was": cur, "rate": v, "by_name": who})
        except Exception as e:                    # noqa: BLE001
            log.warning(f"[fx_take] журнал не записан: {e}")
        drop()
    log.info(f"[fx_take] курс для клиентов {code}: {cur} → {v} · {who or '—'}")
    row = next(r for r in await rates() if r["code"] == code)
    return True, {**row, "was": cur}
