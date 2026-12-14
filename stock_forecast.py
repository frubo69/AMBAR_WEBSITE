"""Норма на день: сколько товара держать на полке района, чтобы хватило до
следующего завоза.

Владелец, 14 дек 2026: «заявки слишком уж большие бот предлагает… мы просто
каждый день их уменьшаем в два-три раза» и «хочу… системы умной заявки, которая
понимала бы, сколько конкретно в этот день товара нужно на какой район,
понимала, что скоро Новый год, в какие дни лучше больше купить, какие чуть
меньше».

Здесь только счёт: ни базы, ни сети. Сервер (stock_routes._forecast) собирает
продажи, снимки полок, дни завозов и ответы магазина и зовёт plan(); тем же
plan() расчёт проверен на прошлых неделях — проверено то, что работает.

Из чего складывается норма клетки «район × позиция» на смену day:

  1. СКОРОСТЬ. Сколько позиция уходит в день за последние восемь недель. В счёт
     идут только дни, когда район работал, а товар был на полке: день пустой
     полки — не «никто не хотел», а «нечего было продать». Каждый день в счёте
     весит как его день недели: полка пустеет чаще всего в пятницу и субботу,
     и простое среднее по оставшимся будням занижало бы спрос.

  2. ДЕНЬ НЕДЕЛИ. Пятница и суббота почти вдвое сильнее понедельника. Запас
     считается на те самые дни, на которые он придётся: перед выходными
     программа просит больше, перед началом недели — меньше.

  3. РИТМ ЗАВОЗОВ. В один район возят раз в два-три дня, в другой — раз в
     неделю. Запас держится на тот перерыв, который у района бывает на деле:
     трёх дней району, куда ездят раз в неделю, не хватает — это главная
     причина пустой полки при малой норме.

  4. КАЛЕНДАРЬ. Праздник поднимает спрос своих дней (EVENTS) и входит в норму
     заранее — чтобы купить до него, а не в последний день. Прошёл — норма
     сама возвращается: праздничные дни в обычный спрос не идут — ни в
     скорость, ни в день недели, ни в «крупную покупку»; иначе один Новый год
     держал бы нормы завышенными до весны.

  5. РАЗГОН. Если последние две недели район продаёт заметно больше обычного
     (сезон, реклама), прогноз поднимается следом, не дожидаясь, пока это
     покажет среднее за восемь недель.

  6. МАГАЗИН. Позицию, которую магазин привозит через раз, берём на срок
     подольше: следующего раза может не быть.

  7. ЗАПАС. Сверху — одно отклонение спроса за срок до завоза: чем длиннее
     перерыв и чем крупнее у позиции покупки, тем он больше. Не меньше, чем у
     района уже брали за один день (вторая по величине покупка: одна шальная
     не в счёт); что продаётся — не меньше двух бутылок; редкое — одна;
     дорогое, которого район ни разу не купил, — ноль.

Район, который за восемь недель не продал ничего, не работает — закрыт или ещё
не открыт. Ему расчёт норму не ставит вовсе: «по одной на пробу» во весь
каталог такому району незачем, его полку собирают руками.
"""
import math
from datetime import datetime, timedelta

HIST_DAYS = 56          # скорость и день недели — по восьми неделям
LONG_DAYS = 140         # «брали ли вообще» и размер покупки — по двадцати
RATE_MIN_DAYS = 14      # товар был на полке меньше — скорость считаем как за столько
COVER_MIN, COVER_MAX = 2, 7
COVER_DEFAULT = 4       # ритм района ещё не виден (меньше трёх перерывов)
COVER_Q = 0.75          # перерыв, в который район укладывается в трёх случаях из четырёх
SAFETY_Z = 1.0          # запас: столько отклонений спроса за срок до завоза
LOT_RANK = 2            # разовая покупка: вторая по величине за LONG_DAYS
FLOOR_SELLS = 2         # что продаётся — не меньше двух бутылок
FLOOR_DAYS = 2          # «продаётся» — столько дней с продажей за HIST_DAYS
TRIAL_MAX = 300.0       # дороже — в район, который ни разу не купил, не ставим
PROFILE_MIN = 3         # меньше наблюдений у дня недели — берём значение сети
PROFILE_OWN = 0.5       # доля своего профиля района; остальное — сеть
TREND_DAYS = 14         # разгон: последние две недели против обычного
TREND_FROM = 1.10       # меньше десяти процентов сверху — шум, не разгон
TREND_MAX = 1.40
FILL_MIN = 4            # столько раз просили у магазина — судим, как он возит позицию
FILL_MAX = 1.5          # во сколько раз растянуть срок тому, что магазин возит через раз

# Праздники. days — множитель спроса смены (месяц-день), cats — сверх него по
# категориям, ahead — за сколько дней до праздника его спрос входит в норму
# (купить заранее: в последние дни магазин пуст и забит).
#
# Множители Нового года — допущение, а не замер: ни одного Нового года
# приложение ещё не видело. Ориентир — обычные праздники в его продажах, день
# против того же дня недели в соседних неделях (по закупочной цене): Хэллоуин,
# сб 31 окт 2026, — ×1,4 (игристое ×2,3, крепкое ×1,5); 1 и 2 дек — ×1,1 и
# ×1,3, игристое не выше обычного; самый сильный день за всё время — ×1,8
# своего дня недели. Новый год взят сильнее всех их и с запасом (владелец,
# 14 дек 2026: «возьми запас, чтобы мы не проебались к Новому году»): лишнее
# после праздника не пропадает — заявка просто меньше просит, пока его не
# продадут, а пустая полка в новогоднюю ночь — потерянная выручка.
EVENTS = (
    {"name": "Новый год",
     "days": {"12-30": 1.5, "12-31": 2.5, "01-01": 1.5},
     "cats": {"Шампанское": 2.0, "Просекко": 2.0},
     "ahead": 3},
)


def _d(s: str):
    return datetime.strptime(s, "%Y-%m-%d").date()


def _s(d) -> str:
    return d.strftime("%Y-%m-%d")


def _span(first, n: int) -> list:
    return [_s(first + timedelta(days=i)) for i in range(n)]


def step_of(unit) -> float:
    """Шаг нормы: бутылка, у пива — полкоробки."""
    return 0.5 if (unit or 1) > 1 else 1


def _up(x: float, step: float) -> float:
    """Вверх до шага."""
    return math.ceil(x / step - 1e-9) * step


def event_k(day: str, cat: str = "", events=EVENTS) -> tuple:
    """Во сколько раз праздник поднимает спрос смены day у категории cat.
    → (множитель, название, за сколько дней входит в норму); обычный день —
    (1.0, "", 0)."""
    md = day[5:]
    k, name, ahead = 1.0, "", 0
    for e in events or ():
        base = (e.get("days") or {}).get(md)
        if not base:
            continue
        x = float(base) * float((e.get("cats") or {}).get(cat, 1.0))
        if x > k:
            k, name, ahead = x, e.get("name", ""), int(e.get("ahead") or 0)
    return k, name, ahead


def cover_of(trips, day: str) -> tuple:
    """На сколько дней держать запас району: перерыв между завозами, в который
    он укладывается в трёх случаях из четырёх. trips — дни завоза (любые;
    берутся те, что за HIST_DAYS до day). → (дней, [перерывы])."""
    lo = _s(_d(day) - timedelta(days=HIST_DAYS))
    ds = sorted({t for t in (trips or ()) if lo <= t <= day})
    gaps = [(_d(b) - _d(a)).days for a, b in zip(ds, ds[1:])]
    if len(gaps) < 3:
        return COVER_DEFAULT, gaps
    g = sorted(gaps)[max(0, math.ceil(COVER_Q * len(gaps)) - 1)]
    return max(COVER_MIN, min(COVER_MAX, g)), gaps


def _profile(by_wd: dict, net: list = None) -> list:
    """Профиль недели: во сколько раз день недели сильнее среднего (среднее 1).
    by_wd — {день недели: [выручка дня]}. День с малым числом наблюдений берёт
    значение сети (net), а без сети — единицу."""
    mean = {w: sum(v) / len(v) for w, v in by_wd.items() if len(v) >= PROFILE_MIN}
    if not mean:
        return list(net) if net else [1.0] * 7
    avg = sum(mean.values()) / len(mean)
    if avg <= 0:
        return list(net) if net else [1.0] * 7
    out = [(mean[w] / avg) if w in mean else (net[w] if net else 1.0) for w in range(7)]
    s = sum(out) / 7
    return [x / s for x in out]


def _blend(own: list, net: list) -> list:
    """Свой профиль района пополам с сетью: у малого района восемь пятниц —
    слишком мало, чтобы верить им одним. У обоих среднее 1 — и у смеси тоже."""
    return [PROFILE_OWN * a + (1 - PROFILE_OWN) * b for a, b in zip(own, net)]


def plan(day: str, sales: dict, info: dict, shelf: dict = None, trips: dict = None,
         fill: dict = None, events=EVENTS, districts=None, cover: dict = None) -> dict:
    """Нормы всех клеток на смену day.

    day    — смена, чью заявку считаем. История — по day−1 включительно (сама
             смена ещё идёт), запас — на day+1 и дальше: заявка смены
             приезжает на следующий день.
    sales  — {район: {позиция: {день: продано}}} в учётных единицах (бутылка,
             у пива — коробка), хотя бы за LONG_DAYS до day.
    info   — {позиция: {"unit": бутылок в единице, "cost": закупка за единицу,
             "cat": категория, "trial": False — пробную не ставим}}; позиции
             вне info не считаются.
    shelf  — {день: {район: {позиция: остаток на конец смены}}} — снимки
             собранных заявок; дня нет — про полку в этот день не знаем.
    trips  — {район: [дни завоза]}.
    fill   — {позиция: (сколько раз просили у магазина, сколько раз дал)}.
    cover  — {район: дней} вместо ритма по trips (для проверок).

    → {район: {"cover": дней, "gaps": [перерывы], "profile": [7], "trend": k,
               "cells": {позиция: {"norm", "why", "per_day", "expect",
                                   "safety", "lot", "event"}}}}
    why: level — спрос за срок и запас; lot — разовая покупка; floor — минимум
    того, что продаётся; rare — в окне не брали, раньше брали; trial — не
    брали ни разу, стоит немного; none — район не покупал, а пробную не
    ставим: дорого или не велено; idle — район за восемь недель не продал
    ничего, норму ему расчёт не ставит.
    """
    shelf, trips, fill = shelf or {}, trips or {}, fill or {}
    districts = list(districts or sales.keys())
    last = _d(day) - timedelta(days=1)
    hist = _span(last - timedelta(days=HIST_DAYS - 1), HIST_DAYS)
    long_ = _span(last - timedelta(days=LONG_DAYS - 1), LONG_DAYS)
    wd = {d: _d(d).weekday() for d in hist}
    ahead_max = max([int(e.get("ahead") or 0) for e in events or ()] + [0])
    # Праздничные дни истории: их продажи — не обычный спрос. В счёт они не
    # идут вовсе, как дни, когда район не работал: делить их на множитель
    # праздника значило бы верить, что он угадан.
    fest = {d for d in long_
            if any(d[5:] in (e.get("days") or {}) for e in events or ())}

    # Выручка района по дням окна (по закупке): из неё — работал ли район,
    # профиль недели и разгон.
    money = {o: {d: 0.0 for d in hist} for o in districts}
    for o in districts:
        for pid, ser in (sales.get(o) or {}).items():
            i = info.get(pid)
            if i is None:
                continue
            v = float(i.get("cost") or 0) or 1.0
            for d in hist:
                q = ser.get(d)
                if q and d not in fest:
                    money[o][d] += q * v
    active = {o: {d for d in hist if money[o][d] > 0} for o in districts}

    net_wd = {}
    for d in hist:
        t = sum(money[o][d] for o in districts if d in active[o])
        if t > 0:
            net_wd.setdefault(wd[d], []).append(t)
    net = _profile(net_wd)

    out = {}
    for o in districts:
        by = {}
        for d in hist:
            if d in active[o]:
                by.setdefault(wd[d], []).append(money[o][d])
        prof = _blend(_profile(by, net), net) if by else list(net)

        # Уровень района — выручка его «среднего дня»: сумма по дням, делённая
        # на сумму весов их дней недели. Разгон — уровень последних двух недель
        # против уровня всех восьми; район, что месяц не работал по пятницам,
        # от этого «разогнавшимся» не выглядит.
        def level(days):
            w = sum(prof[wd[d]] for d in days)
            return (sum(money[o][d] for d in days) / w) if w > 0 else 0.0
        base = level(active[o])
        tail = [d for d in hist[-TREND_DAYS:] if d in active[o]]
        trend = 1.0
        if base > 0 and len(tail) >= TREND_DAYS // 2:
            r = level(tail) / base
            if r > TREND_FROM:
                trend = min(TREND_MAX, r)

        g, gaps = cover_of(trips.get(o), day)
        if cover and o in cover:
            g = int(cover[o])
        horizon = _span(_d(day) + timedelta(days=1), g + ahead_max)
        hwd = [_d(d).weekday() for d in horizon]

        cells = {}
        for pid, i in info.items():
            ser = (sales.get(o) or {}).get(pid) or {}
            unit = int(i.get("unit") or 1)
            step = step_of(unit)
            cat = i.get("cat") or ""

            # Дни в счёт: район работал (праздник — не в счёт), и товар не
            # простоял смену пустой полкой. День весит как его день недели:
            # скорость — это продажи «среднего дня», и суббота, выпавшая из
            # счёта, уносит с собой больше спроса, чем вторник.
            sold, valid, sale_days = 0.0, 0.0, 0
            for d in hist:
                if d not in active[o]:
                    continue
                q = ser.get(d) or 0
                if q > 0:
                    sold += q; valid += prof[wd[d]]; sale_days += 1
                elif not _absent(shelf, o, pid, d, ser):
                    valid += prof[wd[d]]
            lam = (sold / max(valid, RATE_MIN_DAYS)) if sold else 0.0
            ever = any((ser.get(d) or 0) > 0 for d in long_)
            # Покупки обычных дней: праздничная — не довод держать столько всегда.
            lots = sorted((ser.get(d) or 0 for d in long_
                           if (ser.get(d) or 0) > 0 and d not in fest), reverse=True)

            c = {"per_day": round(lam, 3), "expect": 0.0, "safety": 0.0, "lot": 0, "event": ""}
            if lam > 0:
                expect, ev = 0.0, ""
                for n, d in enumerate(horizon):
                    k, name, ahead = event_k(d, cat, events)
                    if n >= g and not (name and n < g + ahead):
                        continue        # за сроком запаса — только близкий праздник
                    expect += lam * trend * prof[hwd[n]] * k
                    if name:
                        ev = name
                asked, given = fill.get(pid) or (0, 0)
                if asked >= FILL_MIN:
                    expect *= min(FILL_MAX, asked / max(1, given))
                # Разброс спроса за срок: покупки идут комками, и чем крупнее
                # комок (φ — средний размер покупки за день, взвешенный самим
                # размером), тем шире разброс при той же скорости.
                phi = max(step, (sum(q * q for q in lots) / sum(lots)) if lots else step)
                safety = SAFETY_Z * math.sqrt(phi * expect)
                v, why = _up(expect + safety, step), "level"
                if len(lots) >= LOT_RANK:
                    lot = _up(lots[LOT_RANK - 1], step)
                    c["lot"] = lot
                    if lot > v:
                        v, why = lot, "lot"
                if unit == 1 and sale_days >= FLOOR_DAYS and v < FLOOR_SELLS:
                    v, why = FLOOR_SELLS, "floor"
                if v < step:
                    v, why = step, "floor"
                c.update(expect=round(expect, 2), safety=round(safety, 2), event=ev)
            elif not active[o]:
                v, why = 0, "idle"      # район не работает — ни редкой, ни пробной
            elif ever:
                v, why = step, "rare"
            elif i.get("trial", True) and float(i.get("cost") or 0) <= TRIAL_MAX:
                v, why = step, "trial"
            else:
                v, why = 0, "none"
            c["norm"] = int(v) if v == int(v) else v
            c["why"] = why
            cells[pid] = c
        out[o] = {"cover": g, "gaps": gaps, "profile": [round(x, 3) for x in prof],
                  "trend": round(trend, 3), "cells": cells}
    return out


def _absent(shelf: dict, o: str, pid: str, d: str, ser: dict) -> bool:
    """Товара не было на полке всю смену d: пусто с вечера и пусто к утру (что в
    сам день продаж нет, проверено до вызова). Снимка нет — не знаем, и день
    остаётся в счёте."""
    cur = shelf.get(d)
    if cur is None or o not in cur:
        return False
    prev_day = _s(_d(d) - timedelta(days=1))
    prev = shelf.get(prev_day)
    if prev is None or o not in prev:
        # Вчерашнего снимка нет: берём позавчерашний, если вчера продаж не было
        # (иначе, что осталось к вечеру, уже не восстановить).
        if (ser.get(prev_day) or 0) > 0:
            return False
        prev = shelf.get(_s(_d(d) - timedelta(days=2)))
        if prev is None or o not in prev:
            return False
    return float(prev[o].get(pid) or 0) <= 0 and float(cur[o].get(pid) or 0) <= 0
