"""Зарплаты — чистая математика, без базы и без сети.

Как считает старший в тетради («З/П», «Штрафы, авансы, долги»):
  начислено  = оклад за месяц (или ставка × дни) — в дирхамах или в долларах
               по курсу месяца;
  минус      = штрафы, авансы и долги — каждый со своим графиком: сколько
               снимать с зарплаты в месяц; не задано — снимаем сразу всё;
  плюс       = премии этого месяца;
  к выплате  = начислено + плюс − минус;
  выплачено  = записи «зарплата» из фонда за месяц;
  остаток    = к выплате − выплачено.

Аванс — те же деньги, что зарплата, только раньше: деньги выданы из фонда
сегодня (запись расхода), а с зарплаты снимутся с того месяца, который
указали: «за следующий месяц наперёд» — значит с следующего, и следующую
зарплату человек не получает.

Владелец, 19 сен 2026: «водители могут попросить зарплату наперёд авансом —
надо понимать, получил он зарплату наперёд или часть авансом; он должен
видеть, сколько получает в этом месяце с учётом премии и сколько в следующем
с учётом того, что часть или всю зарплату уже выплатили; премии настраиваемые
каждому свои». Поэтому у аванса есть смысл (mode): «часть зарплаты» этого
месяца (part), «зарплата наперёд» за следующий (ahead) или своя схема по
частям; математика та же — с какого месяца и по сколько снимать. А у человека,
как оклад, — своя премия в месяц (bonus, в дирхамах): действует с месяца,
в котором вписана, и дальше, пока её не поменяют; 0 — премии больше нет.
Разовые премии — записями «Премия», как и были.

Кто когда на работе (владелец, 21 сен 2026: «весь персонал не круглый год
работает: кто-то уезжает, кто-то приезжает, а зарплата у всех первого
числа; человек не должен приехать 15-го и получить как за целый месяц — он
должен получить половину»; старшие Макар и Стас сменяют друг друга). У
человека — периоды «вышел на работу → уехал»: с какого дня и по какой
включительно; конец пуст — работает сейчас. Оклад в месяц (и премия в
месяц) — за дни на работе: оклад × дни на работе / дни месяца. Вышел 15
сентября — 16 из 30 дней. Ставка в день и так считается по сменам, её
периоды не трогают. Периодов нет — человек на работе весь месяц, как было
до них: оклады, которые уже платят, не меняются.

Уехал «без выплаты» (владелец, 8 дек 2026: «есть люди, которые уехали, и
выплачивать им ничего не надо — пусть при нажатии «в архив уехавших»
спрашивает, с выплатой или без»). Отметка стоит на закрытом периоде работы
(nopay): за дни этого приезда невыплаченный остаток не причитается — ни в
месяце отъезда, ни в прежних месяцах приезда, если они остались неоплаченными.
Уже выплаченное остаётся выплаченным, удержания и долги — как были; дни
другого приезда в том же месяце (уехал и снова вышел) оплачиваются как обычно.
Период открыли заново («Уезжает» → убрать дату) — отметки нет.

Ученик (владелец, 11 дек 2026: «есть водители, а есть ученики… после стажировки
становятся полноценными водителями… надо везде такую категорию добавить, где у
нас учёт команды есть»). Время учеником — период работы с отметкой tr: человек
на месте (в отъезде его нет), но оклад и премия в месяц за эти дни не идут —
ученик получает только питание, 40 в день (trainee.py). Стал водителем —
период ученика закрыт этим днём, обычный открыт с него же: в месяце повышения
оклад считается за дни водителем, а стаж для премии за полгода (tenure.py
берёт последний период) — с дня повышения.
"""
from __future__ import annotations

import calendar
import hashlib
from datetime import date, timedelta

from finance_calc import _n, _i

# hold — «Свободное удержание»: сумма вручную, не штраф по листу и не выданные деньги
KINDS = {'fine': 'Штраф', 'advance': 'Аванс', 'loan': 'Долг', 'bonus': 'Премия', 'hold': 'Удержание'}
CASH_KINDS = ('advance', 'loan')            # деньги выданы на руки — расход фонда
MINUS_KINDS = ('fine', 'advance', 'loan', 'hold')   # снимаются с зарплаты
PENALTY_KINDS = ('fine', 'hold')   # «Штрафы и удержания»: пересматриваются и отменяются без стирания
PAY_KINDS = ('salary', 'advance', 'loan')  # записи фонда, которые считаются зарплатами
# Смысл аванса — для слов старшему и водителю; считается он одинаково.
ADVANCE_MODES = {'part': 'Аванс — часть зарплаты', 'ahead': 'Зарплата наперёд', 'custom': 'Аванс по частям'}
ROLES = ('other', 'senior', 'operator', 'driver', 'trainee')      # руководство первым, как в тетради
ROLE_T = {'other': 'Старшие', 'senior': 'Старший оператор', 'operator': 'Операторы', 'driver': 'Водители',
          'trainee': 'Ученики'}
# Кого можно вписать руками («Новый сотрудник»). Ученика так не заводят: ему нужны день приезда и
# наставник или район — у него своя ручка (trainee.py).
PERSON_ROLES = ('other', 'senior', 'operator', 'driver')
UNITS = ('month', 'day')
CURS = ('AED', 'USD')


def next_month(m: str) -> str:
    y, mm = int(m[:4]), int(m[5:7])
    return f"{y + 1:04d}-01" if mm == 12 else f"{y:04d}-{mm + 1:02d}"


# ── периоды работы ──────────────────────────────────────────────────────────
def month_len(month: str) -> int:
    return calendar.monthrange(int(month[:4]), int(month[5:7]))[1]


def _day(s) -> date | None:
    try:
        return date.fromisoformat(str(s or "")[:10])
    except ValueError:
        return None


def work_clean(work) -> list:
    """Периоды как они лежат у человека: [{from, to}], по порядку. Пустое
    «с» — работал ещё до того, как начали отмечать; пустое «по» — работает.
    У закрытого периода может стоять nopay: True — уехал «без выплаты»."""
    out = []
    for p in work or []:
        a = str((p or {}).get("from") or "")[:10]
        b = str((p or {}).get("to") or "")[:10]
        if (a and not _day(a)) or (b and not _day(b)) or not (a or b):
            continue
        q = {"from": a, "to": b}
        if b and (p or {}).get("nopay"):
            q["nopay"] = True                      # уехал «без выплаты» — см. work_nopay
        if (p or {}).get("tr"):
            q["tr"] = True                         # время учеником: на месте, но без оклада — см. work_in
        out.append(q)
    out.sort(key=lambda p: p["from"])
    return out


def work_error(work: list) -> str:
    """Что не так с периодами: конец раньше начала, периоды налезают друг на
    друга, незакрытый период не последний. Пустая строка — всё в порядке.

    Дата отъезда — день, когда человек уже не работает, поэтому новый период,
    начинающийся ровно в этот день, — не наложение, а пересменка: один уехал,
    второй вышел в тот же день."""
    prev_to = None
    for i, p in enumerate(work):
        a, b = p["from"], p["to"]
        if a and b and b < a:
            return "end_before_start"
        if i and (prev_to == "" or (a and prev_to and a < prev_to) or not a):
            return "overlap"
        prev_to = b
    return ""


def _last_day(to: str) -> str:
    """Последний РАБОЧИЙ день периода по дате отъезда.

    Владелец, 24 сен 2026: «то, что у них показывает 24 сентября, — это значит,
    что он сегодня не выходит на смену, он уезжает». Значит, дата в «Уехал» —
    день отъезда, а не последний рабочий: работал он по день до неё."""
    d = _day(to)
    return (d - timedelta(days=1)).isoformat() if d else ""


def work_in(work, month: str) -> dict:
    """Сколько дней человек на работе в месяце. Периодов нет — весь месяц.
    День отъезда не работает и не оплачивается (см. _last_day). Дни учеником
    (период с отметкой tr) сюда не входят: оклад за них не идёт — они в
    work_tr."""
    n = month_len(month)
    work = work_clean(work)
    if not work:
        return dict(days=n, of=n, share=1.0, spans=[], set=False)
    first, last = f"{month}-01", f"{month}-{n:02d}"
    spans, days = [], 0
    for p in work:
        if p.get("tr"):
            continue
        конец = _last_day(p["to"]) if p["to"] else last
        a, b = max(p["from"] or first, first), min(конец, last)
        if a <= b:
            spans.append([a, b])
            days += (_day(b) - _day(a)).days + 1
    return dict(days=days, of=n, share=days / n, spans=spans, set=True)


def work_tr(work, month: str) -> dict:
    """Дни учеником в месяце — тем же счётом, что work_in: {days, spans}.
    День, когда ученик уехал или стал водителем, учеником уже не считается."""
    n = month_len(month)
    first, last = f"{month}-01", f"{month}-{n:02d}"
    spans, days = [], 0
    for p in work_clean(work):
        if not p.get("tr"):
            continue
        конец = _last_day(p["to"]) if p["to"] else last
        a, b = max(p["from"] or first, first), min(конец, last)
        if a <= b:
            spans.append([a, b])
            days += (_day(b) - _day(a)).days + 1
    return dict(days=days, spans=spans)


def tr_day(work, day: str) -> bool:
    """Ученик ли человек в этот день: день лежит в периоде с отметкой tr."""
    return any(p.get("tr") and (not p["from"] or p["from"] <= day) and (not p["to"] or day < p["to"])
               for p in work_clean(work))


def work_nopay(work, month: str) -> int:
    """Сколько дней месяца на работе приходится на приезды, закрытые «без
    выплаты» (nopay). Считается как в work_in: день отъезда не рабочий."""
    n = month_len(month)
    first, last = f"{month}-01", f"{month}-{n:02d}"
    days = 0
    for p in work_clean(work):
        if not p.get("nopay") or p.get("tr"):      # дни учеником и так без оклада — см. work_in
            continue
        a, b = max(p["from"] or first, first), min(_last_day(p["to"]), last)
        if a <= b:
            days += (_day(b) - _day(a)).days + 1
    return days


def work_now(work, day: str) -> dict:
    """На работе ли человек в этот день и с какого числа — для приложения:
    «Работает с …» в профиле водителя, а дальше — приёмка машины в первый
    день и всё, что зависит от того, когда человек вышел. day_n — какой по
    счёту это день на работе (1 — первый); 0 — начало не отмечено. tr — в этот
    день он ученик (на месте, но не водитель)."""
    work = work_clean(work)
    if not work:
        return dict(set=False, on=True, since="", until="", day_n=0, left="", back="", tr=False)
    for p in work:
        a, b = p["from"], p["to"]
        # День отъезда — уже не рабочий: человек в этот день не выходит. Так же у ученика, ставшего
        # водителем: период ученика закрыт этим днём, обычный открыт с него же — в этот день он водитель.
        if (not a or a <= day) and (not b or day < b):
            n = (_day(day) - _day(a)).days + 1 if a else 0
            return dict(set=True, on=True, since=a, until=b, day_n=n, left="", back="", tr=bool(p.get("tr")))
    left = max((p["to"] for p in work if p["to"] and p["to"] <= day), default="")
    back = min((p["from"] for p in work if p["from"] and p["from"] > day), default="")
    return dict(set=True, on=False, since="", until="", day_n=0, left=left, back=back, tr=False)


def work_apply(work, action: str, day: str = "", i: int = -1, a: str = "", b: str = "", tr: bool = False) -> tuple:
    """Правка периодов: (новые периоды, ошибка).
    start — вышел на работу с day (tr — учеником); end — уехал в день day (в
    этот день он уже не работает: владелец, 24 сен 2026);
    set — поправить период i (a — с, b — по, пусто — работает); del — убрать i.
    Отметка ученика (tr) у периода остаётся при end и set."""
    work = work_clean(work)
    if action == "start":
        if not _day(day):
            return work, "bad_day"
        if work and not work[-1]["to"]:
            return work, "already_on"
        work = work + [{"from": day, "to": "", "tr": bool(tr)}]
    elif action == "end":
        if not _day(day):
            return work, "bad_day"
        if not work:                               # работал до того, как начали отмечать
            work = [{"from": "", "to": day}]
        elif work[-1]["to"]:
            return work, "not_on"
        elif work[-1]["from"] and day < work[-1]["from"]:
            return work, "end_before_start"
        else:
            work = work[:-1] + [{"from": work[-1]["from"], "to": day, "tr": bool(work[-1].get("tr"))}]
    elif action == "set":
        if not (0 <= i < len(work)) or (a and not _day(a)) or (b and not _day(b)) or not (a or b):
            return work, "bad_period"
        # отметка «без выплаты» живёт, пока период закрыт: поправили день — она на месте, открыли — её нет
        work = work[:i] + [{"from": a, "to": b, "nopay": bool(b and work[i].get("nopay")),
                            "tr": bool(work[i].get("tr"))}] + work[i + 1:]
    elif action == "del":
        if not (0 <= i < len(work)):
            return work, "bad_period"
        work = work[:i] + work[i + 1:]
    else:
        return work, "bad_action"
    work = work_clean(work)
    return work, work_error(work)


def schedule(item: dict, month: str) -> dict:
    """Сколько удерживаем (или прибавляем) в этом месяце и сколько останется.
    from — месяц, с которого действует; per_month — шаг графика (0 — всё сразу)."""
    amount = _n(item.get('amount'))
    step = _n(item.get('per_month'))
    start = str(item.get('from') or '')[:7] or str(item.get('day') or '')[:7]
    if not start or month < start:
        return dict(due=0, before=_i(amount), after=_i(amount), active=False, done=False)
    left, m = amount, start
    while m < month and left > 0:
        left -= min(step, left) if step > 0 else left
        m = next_month(m)
    due = (min(step, left) if step > 0 else left) if left > 0 else 0.0
    return dict(due=_i(due), before=_i(left), after=_i(left - due),
                active=left > 0, done=left <= 0)


# Поля, по которым видно, что штраф или удержание с тех пор меняли
REV = ('name', 'kind', 'amount', 'per_month', 'from', 'day', 'note', 'cancelled_at', 'revised_at', 'restored_at')


def rev(item: dict) -> str:
    """Версия записи: страница пересмотра возвращает её с правкой или снятием, и сервер видит, что меняют ту
    же запись, которая была на экране, — второй старший мог успеть раньше (finance_routes._pen_guard)."""
    return hashlib.sha1('|'.join(str(item.get(k) or '') for k in REV).encode()).hexdigest()[:12]


def penalty_view(item: dict, month: str) -> dict:
    """Штраф или удержание так, как их читает страница «Пересмотреть» в STAR:
    кто, за что, сколько, кем записан, снят ли (амнистия / отмена) и кем.

    Один вид на все места, откуда штраф открывают: «История штрафов»
    (finance_routes._penalty_history), «Дисциплина» (discipline.build) и
    история человека в «Зарплатах» (finance_routes.pay_history) — иначе одна и
    та же запись на странице пересмотра читалась бы по-разному, смотря откуда
    пришли. month — месяц на экране: по нему график (left, done)."""
    s = schedule(item, month)
    gone = bool(item.get('cancelled_at'))
    return dict(id=str(item.get('_id')), name=item.get('name') or '', kind=item.get('kind'),
                t=KINDS.get(item.get('kind'), ''), amount=_i(_n(item.get('amount'))),
                per_month=_i(_n(item.get('per_month'))), start=str(item.get('from') or '')[:7],
                day=item.get('day') or '', note=item.get('note') or '', reason=item.get('reason') or '',
                by=item.get('by') or '', cancelled=gone, cancelled_by=item.get('cancelled_by') or '',
                cancelled_day=str(item.get('cancelled_at') or '')[:10],
                revised=bool(item.get('revised_at')), revised_by=item.get('revised_by') or '',
                src=item.get('src') or '', wid=item.get('wid') or '',
                was=None if item.get('was') is None else _i(_n(item.get('was'))),
                left=0 if gone else s['after'], done=False if gone else s['done'],
                auto=item.get('auto') or '', declined=False, meal=False, rev=rev(item))


def effective(person: dict, month_docs: list) -> dict:
    """Ставка человека на месяц: последняя вписанная не позже этого месяца.
    Дни и заметка — только из записи самого месяца."""
    eff = dict(rate=None, unit='month', cur='AED', days=None, note='', rate_month='', bonus=None)
    for d in month_docs:                       # отсортированы по месяцу
        for k in ('rate', 'unit', 'cur', 'bonus'):
            if d.get(k) is not None and d.get(k) != '':
                eff[k] = d[k]
                if k == 'rate':
                    eff['rate_month'] = d.get('month') or ''
    last = month_docs[-1] if month_docs else {}
    eff['days'] = last.get('days') if last.get('month') == person.get('_month') else None
    eff['note'] = (last.get('note') or '') if last.get('month') == person.get('_month') else ''
    return eff


def person_month(p: dict, month: str, eff: dict, days_auto, items: list,
                 payouts: list, usd: float) -> dict:
    rate = _n(eff.get('rate'))
    unit = eff.get('unit') if eff.get('unit') in UNITS else 'month'
    cur = eff.get('cur') if eff.get('cur') in CURS else 'AED'
    rate_aed = rate * (usd if cur == 'USD' else 1.0)
    days = eff.get('days') if eff.get('days') is not None else days_auto
    # Оклад в месяц — за дни на работе в этом месяце (периоды «вышел —
    # уехал»); ставка в день и так считается по сменам.
    w = work_in(p.get('work'), month)
    tr = work_tr(p.get('work'), month)
    accrued = rate_aed * w['share'] if unit == 'month' else rate_aed * _n(days)
    # Своя премия в месяц — как оклад: с месяца, где вписана, и дальше; за
    # неполный месяц — та же доля.
    bonus_month = max(0.0, _n(eff.get('bonus')))
    bonus_due = bonus_month * w['share']
    rows, plus, minus, debt = [], bonus_due, 0.0, 0.0
    parts = dict(bonus_once=0.0, fines=0.0, holds=0.0, advance=0.0, loan=0.0)
    for it in items:
        if it.get('cancelled_at'):             # отменённый штраф — только в истории
            continue
        s = schedule(it, month)
        k = it.get('kind')
        if k == 'bonus':
            plus += s['due']
            parts['bonus_once'] += s['due']
        else:
            minus += s['due']
            debt += s['after']
            parts['fines' if k == 'fine' else 'holds' if k == 'hold' else 'advance' if k == 'advance' else 'loan'] += s['due']
        rows.append(dict(id=it.get('_id'), kind=it.get('kind'),
                         t=(ADVANCE_MODES.get(it.get('mode') or '') if it.get('kind') == 'advance' else '')
                           or KINDS.get(it.get('kind'), ''), mode=it.get('mode') or '',
                         amount=_i(_n(it.get('amount'))), per_month=_i(_n(it.get('per_month'))),
                         start=str(it.get('from') or '')[:7], day=it.get('day') or '',
                         note=it.get('note') or '', reason=it.get('reason') or '',
                         entry=it.get('entry') or '', src=it.get('src') or '', **s))
    to_pay = accrued + plus - minus
    paid = sum(_n(e.get('amount')) for e in payouts)
    # Уехал «без выплаты»: невыплаченный остаток за дни этого приезда не причитается. Дни другого
    # приезда в том же месяце — его оклад и премия в месяц, как обычно (keep). Что уже выплачено,
    # остаётся: «к выплате» опускается до выплаченного, ниже — нет (переплата и долг как были).
    np_days = work_nopay(p.get('work'), month)
    np_all = bool(np_days) and np_days >= w['days']
    off = 0.0
    keep = (0.0 if np_all else (accrued + bonus_due) * (1.0 - np_days / w['days'])) if np_days else None
    # Слагаемые как есть, до «без выплаты»: из них расклад по строкам (pay_sheet), а страница пересмотра
    # считает, сколько станет после амнистии или правки
    calc = dict(accrued=_i(accrued), bonus=_i(bonus_due), plus=_i(accrued + plus), minus=_i(minus),
                keep=None if keep is None else _i(keep))
    if np_days and to_pay > paid:
        off = max(0.0, (to_pay - paid) - keep)
    if off > 0:
        cut = min(accrued, off)
        accrued -= cut
        plus = max(0.0, plus - (off - cut))
        to_pay -= off
    if np_all and not paid and abs(to_pay) < 0.005:
        # Весь месяц на работе — приезд «без выплаты», ничего не платили и платить нечего: строка
        # пустая. Начисление и удержания этого месяца закрыли друг друга, показывать нечего — в
        # ведомости такой строки нет (_idle_row). Долг по графику, если остался, — в debt, он виден.
        accrued = plus = minus = to_pay = 0.0
        bonus_due = 0.0
        parts = {k: 0.0 for k in parts}
    return dict(
        name=p.get('name'),
        # Как звать на экране. Обычно то же имя; у оператора с тёзкой-водителем
        # ключ уточнён («Парвиз · старший»), а зовут его по-прежнему Парвизом.
        title=p.get('title') or p.get('name'),
        role=p.get('role') or 'other', manual=bool(p.get('manual')),
        rate=None if eff.get('rate') is None else _i(rate), unit=unit, cur=cur,
        rate_month=eff.get('rate_month') or '', rate_aed=_i(rate_aed),
        days=_i(_n(days)), days_auto=_i(_n(days_auto)), days_set=eff.get('days') is not None,
        note=eff.get('note') or '', accrued=_i(accrued), plus=_i(plus), minus=_i(minus),
        bonus_month=_i(bonus_month), bonus_due=_i(bonus_due), bonus_set=eff.get('bonus') is not None,
        work=work_clean(p.get('work')), work_set=w['set'], work_days=w['days'],
        month_days=w['of'], work_spans=w['spans'],
        # дни учеником в этом месяце: оклад за них не идёт, только питание (trainee.py)
        tr_days=tr['days'], tr_spans=tr['spans'],
        **{k: _i(v) for k, v in parts.items()},
        minus_other=_i(parts['fines'] + parts['holds'] + parts['loan']),
        to_pay=_i(to_pay), paid=_i(paid), left=_i(to_pay - paid), debt=_i(debt),
        # «без выплаты»: дней месяца в таких приездах, весь ли месяц на работе — они, и сколько не причитается
        nopay_days=np_days, nopay_all=np_all, nopay_off=_i(off),
        usd=usd, calc=calc, items=rows, payouts=payouts)


def payroll(people: list, month: str, month_docs: dict, days_auto: dict,
            items: list, payouts: dict, usd: float, fx: dict | None = None) -> dict:
    """people — [{name, role, manual}], month_docs — имя → записи месяцев (по
    порядку), days_auto — имя → дней по приложению, items — все удержания,
    payouts — имя → выплаты этого месяца, fx — имя → курс доллара, по которому
    с человеком рассчитались (снимок выплаты, pay_sheet): обменник сменит курс,
    а закрытая зарплата в долларах не станет «к выплате 15»."""
    rows, t = [], dict(accrued=0.0, plus=0.0, minus=0.0, to_pay=0.0, paid=0.0, left=0.0, debt=0.0)
    for p in people:
        docs = month_docs.get(p['name']) or []
        eff = effective({**p, '_month': month}, docs)
        its = [it for it in items if it.get('name') == p['name']]
        r = person_month(p, month, eff, days_auto.get(p['name'], 0), its,
                         payouts.get(p['name']) or [], (fx or {}).get(p['name']) or usd)
        rows.append(r)
        for k in t:
            t[k] += _n(r[k])
    order = {r: i for i, r in enumerate(ROLES)}
    rows.sort(key=lambda r: (order.get(r['role'], 9), ))
    return dict(people=rows, totals={k: _i(v) for k, v in t.items()}, usd=usd,
                n=len(rows), roles=[dict(id=r, t=ROLE_T[r]) for r in ROLES])
