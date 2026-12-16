"""Норма РП+ в день — от того, что ещё нужно до конца месяца, и аренда
билдингов — копилкой за месяц до платежа.

Владелец, 16 дек 2026, со снимком «Бюджет · Декабрь 2026» («План 375 710 ·
РП+ ежедневная норма 12 200 в день»): «сейчас бюджет высчитывается как …
план на месяц … делится на 31 день … бывает он отложил чуть меньше в РП, а
бывает чуть больше, а бывает мы по ходу меняем бюджет … в середине месяца
добавили новый расход … он взял и поделил эту сумму на 31, а не на то
количество дней, которое осталось до конца декабря … плюс не учитывается то,
что у нас уже есть в РП на данный момент … мы не с нуля копим. Нужно
правильно посчитать, сколько нам нужно в день откладывать, чтобы до конца
месяца нам в конечном итоге хватило денег». И про аренду: «оплата Building —
офис и все здания на районах — теперь читалась по-другому: не так, как
сейчас — всю сумму, что платим за год, распределяем по месяцам, — а если в
следующем месяце оплата, начинаем копить за месяц: 5 декабря нужно оплатить
аренду за офис — значит, за месяц до этого начинаем копить, и это
автоматически прибавляется в ежедневный плюс».

Тем же днём, ~23:55, — как именно считать: «по плану … 395 тысяч … уже
потратили 170 … осталось в бюджете 225 накопить до конца месяца … делим на
оставшееся количество дней … сейчас 16 декабря … 16. Учитывая ещё то, что у нас
есть 67 тысяч уже … 225 тысяч минус 67 тысяч … делим на 16». И: «проверь, что у
нас аренда офисов считается правильно, что мы копим за месяц до того, как
нужно по факту его оплачивать». Норма = («Осталось» на «Бюджете» − уже есть в
РП) / дней до конца месяца; копилка на платёж следующего месяца входит в план
месяца (иначе в «Осталось» её не было бы).

Здесь только правила без базы: окно копилки платежа, доля окна в месяце и
норма из «осталось» и «уже есть». Что осталось и что есть, собирает
finance_routes.build — у него книга месяца.

С какого месяца так считается — NEW_FROM: месяцы до него остаются как были
(план — сумма / период, норма — план / дни), их цифры после выкладки не
меняются."""
from __future__ import annotations

import calendar
import math
from datetime import date, datetime, timedelta

NEW_FROM = "2026-12"
BIG = 1e12           # норма «бесконечность»: дни без нормы в первом проходе книги ничего не возвращают


def on(month: str) -> bool:
    """Считается ли месяц по новому правилу."""
    return str(month or "") >= NEW_FROM


def _d(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def add_months(day: str, n: int) -> str:
    """Та же дата через n месяцев; 31-го → последнее число короткого месяца
    (как finance_routes._add_months)."""
    d = _d(day)
    y, m = d.year + (d.month - 1 + n) // 12, (d.month - 1 + n) % 12 + 1
    return f"{y:04d}-{m:02d}-{min(d.day, calendar.monthrange(y, m)[1]):02d}"


def month_last(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{month}-{calendar.monthrange(y, m)[1]:02d}"


def prev_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y - 1:04d}-12" if m == 1 else f"{y:04d}-{m - 1:02d}"


def next_month(month: str) -> str:
    y, m = int(month[:4]), int(month[5:7])
    return f"{y + 1:04d}-01" if m == 12 else f"{y:04d}-{m + 1:02d}"


def window(pay_day: str) -> tuple[str, int]:
    """Окно копилки платежа: с той же даты месяцем раньше по день до платежа
    (платёж 5 января — копим с 5 декабря по 4 января, 31 день). → (с какого
    дня, сколько дней)."""
    start = add_months(pay_day, -1)
    return start, (_d(pay_day) - _d(start)).days


def share(pay_day: str, amount: float, first: str, last: str) -> float:
    """Сколько из платежа должно быть отложено за дни окна, что попали в
    [first, last]: поровну на каждый день окна."""
    start, n = window(pay_day)
    lo = max(_d(start), _d(first))
    hi = min(_d(pay_day) - timedelta(days=1), _d(last))
    k = (hi - lo).days + 1
    return amount * k / n if k > 0 and n > 0 else 0.0


def rent_month(anchor: str, period: int, amount: float, month: str) -> dict:
    """Билдинг с датой платежа в месяце month. Платежи — anchor ± k·period
    месяцев. pay — сумма платежей, что стоят в этом месяце (обычно один или
    ни одного): это план месяца по статье; pay_day — его дата. save — доля
    окна следующего платежа ПОСЛЕ месяца, что приходится на этот месяц:
    столько к концу месяца должно лежать на него (save_for — дата того
    платежа, save_from — с какого дня копим). prev — доля окна платежа этого
    месяца, пришедшаяся на прошлый месяц: её отложили до начала месяца."""
    first, last = month + "-01", month_last(month)
    period = max(1, int(period or 1))
    pays, after = [], ""
    a = _d(anchor)
    k0 = ((int(month[:4]) * 12 + int(month[5:7])) - (a.year * 12 + a.month)) // period - 1
    for k in range(k0, k0 + 40):
        d = add_months(anchor, k * period)
        if d < first:
            continue
        if d <= last:
            pays.append(d)
            continue
        after = d
        break
    pm = prev_month(month)
    prev = sum(share(p, amount, pm + "-01", month_last(pm)) for p in pays)
    save = share(after, amount, first, last) if after else 0.0
    return dict(pay=amount * len(pays), pay_day=pays[0] if pays else "",
                save=save, save_for=after if save > 0 else "",
                save_from=window(after)[0] if save > 0 else "", prev=prev)


def ceil100(x: float) -> int:
    """Вверх до сотни, как прежняя норма: 10 577,6 → 10 600."""
    return int(math.ceil(x / 100.0 - 1e-9) * 100) if x > 0 else 0


def norm(need: float, have: float, days: int) -> int:
    """Норма в день: (осталось − уже есть) / дней до конца месяца, вверх до
    сотни; хватает или дней не осталось — ноль."""
    if days <= 0:
        return 0
    return ceil100((need - have) / days)
