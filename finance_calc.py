"""Учёт денег по книге старшего — чистая математика, без базы и без сети.

Источник логики — месячный отчёт старшего в Excel (четыре листа):
  «ЧП +»        — чистая прибыль по дням, всего, минус результат фонда РП,
                   итог месяца, итог / 2;
  «РП + и −»    — фонд расходов предприятия: собрал, доп. приход, расходы;
  «ЧП − и ИТОГ» — выплаты из прибыли и сверка сейфа в конце месяца;
  «Баракуда»    — поставщик: заказали, отложили, оплатили, сейф Б, долг Б.

Деньги за день раскладываются на три части:
  сдали  =  отложили (сейф Б → Баракуде)  +  собрал (фонд РП)  +  прибыль дня.
Прибыль дня здесь не вводится руками, а выводится из двух введённых частей —
так день всегда сходится, «хвост» невозможен по построению.

Все функции чистые: на вход дни и переносы, на выход те же числа, что
считала таблица. Тест на июльских данных — tools/test_finance_calc.py.
"""

from __future__ import annotations

DAY_MANUAL = ('handed_fact', 'aside', 'collected', 'extra_rp', 'pay', 'pay_b', 'pay_b_extra',
              'pay_src', 'pay_rp')
MONTH_MANUAL = ('safe_b_open', 'debt_b_open', 'carry_np', 'storage',
                'safe_np_fact', 'safe_b_fact')


def _n(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _i(v: float) -> float:
    """Целое там, где оно целое, иначе как есть — чтобы 1482.5 не стало 1482."""
    r = round(v, 2)
    return int(r) if r == int(r) else r


def compute(days: list[dict], opening: dict) -> dict:
    """days — по одному словарю на календарный день месяца (в порядке дат):
         day            'YYYY-MM-DD'
         gross          продали всего (все способы оплаты)
         cash           наличными
         spend          расходы водителей, вычтенные из наличных до сдачи
         handed         сдали всего по приложению (cash − spend − kept, если не задано)
         kept           зарплата, которую водитель оставил себе из наличных смены
                        (владелец, 3 окт 2026): в сейф не доехала, в выручке дня
                        её нет; сама зарплата — записью расхода с pay='hands'
         handed_fact    сдали всего по факту пересчёта (None — как в приложении);
                        раскладка дня идёт от факта, разница с приложением — gap
         tea            чай операторов за «чайные» бутылки (по каталогу): сидит в
                        цене, водитель отдаёт его отдельной пачкой — из выручки
                        вычтен, для прибыли расход (владелец, 14 окт 2026)
         before         день раньше начала учёта (fin_start): стопки, долг,
                        депозиты и «ждут» его не видят (чистый старт, владелец
                        14 окт 2026), но аналитика месяца — вал, закупка,
                        расходы, прибыль по расчёту — считается за весь месяц
                        (владелец, 15 окт 2026: «с какой радости всё по нулям»);
                        движения с начала учёта лежат в итогах ключами *_since
         ordered        заказали у Баракуды (закупочные цены)
         ordered_extra  закупили на других базах (для справки)
         aside          отложили в сейф Б
         collected      собрал в фонд РП — НАЛИЧНЫМИ из выручки
         cr_in          крипта дня по заказам (владелец, 12 дек 2026: кошелёк —
                        второй карман РП, крипту не распределяем, распределяем
                        только наличные): с первого дня книги крипты вся она
                        сразу числится за РП — карман «на кошельке»; в сейф не
                        ложится и подтверждения дня не ждёт
         cr_cover       сколько нормы РП+ дня закрыла крипта (крипта дня и
                        перенос прошлых дней): наличными в РП+ кладут только
                        то, чего не хватило. Считает finance_routes.build
                        (cr_split ниже); здесь по нему видно, сколько в РП+
                        собрано сверх нормы (rp_owed)
         cr_carry       крипта сверх нормы на конец дня — в счёт нормы следующих
                        дней; здесь проходит в строку дня и в закрытие месяца
         extra_rp       доп. приход в фонд РП наличными (не из выручки); вывод
                        крипты в наличные тоже здесь, всей суммой
         cr_cash        вывод крипты в наличные, всей суммой: не новый приход,
                        а перекладка внутри РП — крипта-карман уменьшается на
                        столько же, на сколько выросли наличные
         pay            оплатили Баракуде всего за день: сначала из стопки
                        Баракуды, недостающее — из ЧП и/или РП (делится само
                        по pay_src); если задано, pay_b / pay_b_extra ниже не
                        читаются
         pay_src        откуда взято недостающее сверх стопки Баракуды
                        (владелец, 3 окт 2026): '' или 'np' — из ЧП (как было),
                        'rp' — всё из РП, 'mix' — из РП pay_rp, остальное из ЧП
         pay_rp         при pay_src='mix' — сколько недостающего взято из РП;
                        при явных pay_b / pay_b_extra — оплата из РП своей суммой
         dep_back       вернулось депозитов (владелец, 4 окт 2026): возврат
                        идёт через Доп. РП+ и уже сидит в extra_rp; здесь —
                        сколько из него закрывает открытые депозиты
         dep_lost       удержано при возврате депозита: деньги не вернулись и
                        не вернутся — с этого момента это расход
                        (у записей расхода с отметкой deposit=True сама сумма
                        расходом не считается: она лежит у контрагента)
         norm           норма РП+ дня (из бюджета): по ней видно, сколько в
                        РП+ собрано СВЕРХ нормы — это возврат того, что фонд
                        отдал Баракуде (см. rp_owed)
         pay_b          оплатили Баракуде из сейфа Б
         pay_b_extra    добавили оплату Баракуде из ЧП
         expenses       [{amount, comment, pay, deposit, dep_use}] — расходы
                        предприятия из фонда; pay='crypto' — платили криптой:
                        вычитается из крипта-части РП, наличные сейфа не
                        трогает; pay='hands' — зарплата из наличных на руках у
                        водителя: фонд её получил (приход «с рук») и тут же
                        выдал, сейф не трогается, расход фонда — считается;
                        deposit=True — внесённый депозит/аванс: из фонда ушло,
                        но лежит у контрагента и расходом не считается;
                        dep_use — часть суммы, покрытая депозитом/авансом,
                        который уже лежал у контрагента (владелец, 5 окт
                        2026: «счёт на 3000, платим 2000 — из аванса 1000 он
                        себе забрал»): из фонда уходит только amount − dep_use,
                        расходом для прибыли считается вся сумма, депозит
                        уменьшается на dep_use
         payouts        [{amount, who, comment, pay}] — выплаты из чистой
                        прибыли; pay='crypto' — забрали криптой с кошелька: из
                        крипта-кармана ЧП, наличную стопку ЧП не трогает
         moves          [{amount, from, to, pay}] — переводы между стопками сейфа
                        (владелец, 3 окт 2026: «перевести со счёта РП на счёт
                        ЧП»): from/to ∈ b | rp | np; сейф целиком не меняют,
                        деньги переходят из стопки в стопку; идут до оплаты
                        Баракуде — переложенное в её стопку можно тут же платить.
                        pay='crypto' — перевод крипты на кошельке из кармана РП
                        в карман ЧП или обратно (владелец, 12 дек 2026: «надо
                        добавить возможность забирать крипту из рп в чп тоже /
                        то есть сделать такой вид перевода»): наличные стопки
                        не трогает
         pending        раскладка дня ещё не подтверждена старшим: aside /
                        collected / прибыль дня показываются как предложение,
                        но в стопки, итоги и остатки не входят
       opening — переносы и факты месяца:
         safe_b_open, debt_b_open   — сейф Б и долг Б на начало месяца
         carry_np                   — остаток (перенос) прошлого месяца по ЧП
         storage                    — на хранении
         rp_open, np_open           — стопки РП и ЧП в сейфе на начало месяца
                                      (три стопки сейфа: Баракуда, РП, ЧП)
         rp_cr_open                 — крипта на счету РП на начало месяца
         np_cr_open                 — крипта ЧП на кошельке на начало месяца
         rp_owed_open               — сколько фонд РП отдал Баракуде и ещё не
                                      вернул на начало месяца
         safe_np_fact, safe_b_fact  — пересчитанные сейфы (None — не считали)
    """
    safe_b = _n(opening.get('safe_b_open'))
    debt_b = _n(opening.get('debt_b_open'))
    rp = 0.0          # фонд РП, накопительно с начала месяца
    np_acc = 0.0      # чистая прибыль, накопительно
    # три стопки сейфа: Баракуда (safe_b), РП+ − РП−, ЧП+ − ЧП−; с переносом
    rp_st = _n(opening.get('rp_open'))
    np_st = _n(opening.get('np_open'))
    # Крипта-часть РП: лежит на кошельке, а не в сейфе, но числится за фондом.
    rp_cr = _n(opening.get('rp_cr_open'))
    # Крипта ЧП: то, что перевели из крипты РП в ЧП и ещё не забрали, — тоже на
    # кошельке, а не в сейфе.
    np_cr = _n(opening.get('np_cr_open'))
    cr_carry = 0.0    # крипта сверх нормы на конец последнего дня — закрытие месяца
    # Что фонд отдал Баракуде и ещё не вернул (владелец, 3 окт 2026: «в
    # последующем предлагать собрать больше на следующий день, пока не вернёмся
    # к тому РП, который по состоянию на этот день должен быть»). Возвращается
    # тем, что в РП+ собрано сверх нормы дня.
    owed = _n(opening.get('rp_owed_open'))
    out = []
    t = dict(gross=0.0, cash=0.0, spend=0.0, handed=0.0, ordered=0.0,
             ordered_extra=0.0, aside=0.0, collected=0.0, extra_rp=0.0,
             pay_b=0.0, pay_b_extra=0.0, expenses=0.0, np_plus=0.0,
             payouts=0.0, card=0.0, crypto=0.0, tips=0.0, tea=0.0, base=0.0, gap=0.0, pending=0,
             cr_in=0.0, expenses_cr=0.0, cr_cash=0.0, expenses_hands=0.0, kept=0.0,
             cr_to_np=0.0, cr_to_rp=0.0, payouts_cr=0.0,
             pay_rp=0.0, rp_back=0.0,
             mv_b_in=0.0, mv_b_out=0.0, mv_rp_in=0.0, mv_rp_out=0.0, mv_np_in=0.0, mv_np_out=0.0,
             dep_paid=0.0, dep_back=0.0, dep_lost=0.0, dep_used=0.0,
             # движения с начала учёта (дни «до учёта» не входят): по ним
             # считаются фонд, прибыль в остатке и строка Барракуды
             ordered_since=0.0, expenses_since=0.0, dep_paid_since=0.0, dep_back_since=0.0,
             dep_lost_since=0.0, dep_used_since=0.0)
    # Депозиты (владелец, 4 окт 2026): внесённое из РП лежит у контрагента
    # (ренткар) и вернётся — это наши деньги, не расход. Открытые на начало
    # месяца переезжают из прошлого (dep_open).
    dep = _n(opening.get('dep_open'))
    for d in days:
        # До начала учёта (fin_start): день виден, но денег не двигает — всё,
        # что он бы положил или снял, обнуляется здесь, а не в вызывающем коде,
        # чтобы ни один путь не забыл.
        before = bool(d.get('before'))
        z = (lambda v: 0.0) if before else _n
        cash = _n(d.get('cash'))
        spend = _n(d.get('spend'))
        kept = _n(d.get('kept'))
        tea = _n(d.get('tea'))
        handed = _n(d['handed']) if d.get('handed') is not None else cash - spend - kept - tea
        fact = None if before else d.get('handed_fact')
        base = handed if fact is None else _n(fact)
        gap = handed - base
        aside = z(d.get('aside'))
        collected = z(d.get('collected'))
        extra_rp = z(d.get('extra_rp'))
        pay_b = z(d.get('pay_b'))
        pay_b_extra = z(d.get('pay_b_extra'))
        pay_rp = z(d.get('pay_rp'))
        norm = _n(d.get('norm'))
        ordered = z(d.get('ordered'))
        ordered_extra = z(d.get('ordered_extra'))
        exps_all = d.get('expenses') or []
        exps = [] if before else exps_all
        # Списано из депозита/аванса (владелец, 5 окт 2026): часть суммы расхода,
        # покрытая деньгами, которые уже лежали у контрагента. Из фонда она
        # сегодня не уходит — ушла, когда вносили; расходом для прибыли
        # считается сейчас. У самого взноса (deposit) списания быть не может.
        def _use(e):
            return 0.0 if e.get('deposit') else max(0.0, min(_n(e.get('dep_use')), _n(e.get('amount'))))

        def _cash(e):
            return _n(e.get('amount')) - _use(e)
        dep_use = sum(_use(e) for e in exps)
        exp_full = sum(_n(e.get('amount')) for e in exps)       # расходы целиком, с покрытыми депозитом
        exp_sum = exp_full - dep_use                             # что фонд отдал сегодня
        exp_cr = sum(_cash(e) for e in exps if e.get('pay') == 'crypto')
        exp_hands = sum(_cash(e) for e in exps if e.get('pay') == 'hands')
        dep_paid = sum(_n(e.get('amount')) for e in exps if e.get('deposit'))
        dep_back = z(d.get('dep_back'))
        dep_lost = z(d.get('dep_lost'))
        dep = dep + dep_paid - dep_back - dep_lost - dep_use
        cr_in = z(d.get('cr_in'))
        cr_cover = z(d.get('cr_cover'))
        cr_carry = z(d.get('cr_carry'))
        cr_cash = z(d.get('cr_cash'))
        pays = [] if before else (d.get('payouts') or [])
        pay_sum = sum(_n(e.get('amount')) for e in pays)
        pay_cr = sum(_n(e.get('amount')) for e in pays if e.get('pay') == 'crypto')    # забрали из ЧП криптой
        # переводы между стопками: из какой ушло, в какую пришло
        mv_in = {'b': 0.0, 'rp': 0.0, 'np': 0.0}
        mv_out = {'b': 0.0, 'rp': 0.0, 'np': 0.0}
        cr_to_np = cr_to_rp = 0.0
        for mv in ([] if before else (d.get('moves') or [])):
            a = _n(mv.get('amount'))
            if mv.get('pay') == 'crypto':
                # крипта между карманами РП и ЧП на кошельке: сейф не трогает
                if mv.get('from') == 'rp' and mv.get('to') == 'np':
                    cr_to_np += a
                elif mv.get('from') == 'np' and mv.get('to') == 'rp':
                    cr_to_rp += a
                continue
            if mv.get('from') in mv_out:
                mv_out[mv['from']] += a
            if mv.get('to') in mv_in:
                mv_in[mv['to']] += a
        mv_b, mv_rp, mv_np = (mv_in['b'] - mv_out['b'], mv_in['rp'] - mv_out['rp'], mv_in['np'] - mv_out['np'])
        mv_cr = cr_to_np - cr_to_rp          # крипта, ушедшая за день из кармана РП в карман ЧП
        # Выручка в минусе в сейф не ложится (владелец, 30 сен 2026: «пока там
        # минус — пиши 0… деньги на расходы мы берём не из сейфа»). Минус в
        # окошке выручки значит, что водители потратили больше, чем пока
        # привезли наличными, — это их деньги на руках, а не дыра в сейфе.
        np_plus = 0.0 if before else max(0.0, base) - aside - collected
        pending = bool(d.get('pending')) and not before
        # неподтверждённый день — только предложение: в деньгах его ещё нет;
        # день до начала учёта — тоже мимо стопок
        skip = pending or before
        aside_c, collected_c, np_c = (0.0, 0.0, 0.0) if skip else (aside, collected, np_plus)
        if d.get('pay') is not None and not before:
            # одна сумма оплаты: из стопки Баракуды, сколько в ней есть (с учётом
            # подтверждённой раскладки этого дня); недостающее — из ЧП, из РП
            # или понемногу из обоих, как выбрал старший (pay_src)
            pay_total = _n(d.get('pay'))
            pay_b = min(pay_total, max(0.0, safe_b + aside_c + mv_b))
            short = pay_total - pay_b
            src = d.get('pay_src') or ''
            if src == 'rp':
                pay_rp = short
            elif src == 'mix':
                pay_rp = min(short, max(0.0, pay_rp))
            else:
                pay_rp = 0.0
            pay_b_extra = short - pay_rp
        # книга «Баракуда»: сейф и долг — бегущие остатки
        safe_b = safe_b + aside_c + mv_b - pay_b
        debt_b = debt_b + ordered - pay_b - pay_b_extra - pay_rp
        # Долг фонда: отданное Баракуде сегодня прибавляется, а собранное в РП+
        # сверх нормы (подтверждённого дня) его возвращает — в тот же день или
        # в следующие. Без нормы возврат не распознать: тогда он не считается.
        owed_before = owed + pay_rp
        above = max(0.0, collected_c + cr_cover - norm) if norm > 0 else 0.0
        rp_back = min(owed_before, above)
        owed = owed_before - rp_back
        # Фонд целиком (наличные + крипта): перекладка крипты в наличные его
        # не меняет, поэтому cr_cash вычитается из прихода. Отданное Баракуде
        # из фонда уходит; возврат уже сидит в collected. Крипта дня — приход
        # фонда сразу, ждёт день подтверждения или нет; переведённая в ЧП — ушла.
        rp = rp + collected_c + cr_in + extra_rp - cr_cash + exp_hands - exp_sum - pay_rp + mv_rp - mv_cr
        np_acc = np_acc + np_c - pay_sum
        # Наличная стопка РП — только то, что в сейфе; оплаченное криптой её
        # не трогает. Крипта-часть — рядом, своим счётом.
        rp_st = rp_st + collected_c + extra_rp - (exp_sum - exp_cr - exp_hands) - pay_rp + mv_rp
        rp_cr = rp_cr + cr_in - exp_cr - cr_cash - mv_cr
        # Наличная стопка ЧП: забранное криптой её не трогает — оно из крипты ЧП.
        np_st = np_st + np_c - (pay_sum - pay_cr) - pay_b_extra + mv_np
        np_cr = np_cr + mv_cr - pay_cr
        touched = not before and (any(d.get(k) is not None for k in DAY_MANUAL)
                                  or bool(d.get('expenses')) or bool(d.get('payouts')) or bool(d.get('moves')))
        if pending:
            t['pending'] += 1
        out.append(dict(
            day=d['day'], gross=_i(_n(d.get('gross'))), cash=_i(cash),
            card=_i(_n(d.get('card'))), crypto=_i(_n(d.get('crypto'))),
            tips=_i(_n(d.get('tips'))), tea=_i(tea), spend=_i(spend), handed=_i(handed),
            handed_fact=None if fact is None else _i(_n(fact)), handed_src='' if before else (d.get('handed_src') or ''),
            base=_i(base), gap=_i(gap),
            ordered=_i(ordered), ordered_extra=_i(ordered_extra),
            aside=_i(aside), collected=_i(collected), extra_rp=_i(extra_rp),
            cr_in=_i(cr_in), cr_cover=_i(cr_cover), cr_carry=_i(cr_carry), cr_cash=_i(cr_cash),
            cr_to_np=_i(cr_to_np), cr_to_rp=_i(cr_to_rp),
            expenses_cr_sum=_i(exp_cr), stack_rp_cr=_i(rp_cr), stack_np_cr=_i(np_cr),
            expenses_hands_sum=_i(exp_hands), kept=_i(kept),
            dep_paid=_i(dep_paid), dep_back=_i(dep_back), dep_lost=_i(dep_lost), dep=_i(dep),
            dep_used=_i(dep_use), expenses_full=_i(exp_full),
            pay_b=_i(pay_b), pay_b_extra=_i(pay_b_extra), pay_rp=_i(pay_rp),
            pay_src=d.get('pay_src') or '', norm=_i(norm),
            rp_owed_before=_i(owed_before), rp_back=_i(rp_back), rp_owed=_i(owed),
            expenses=d.get('expenses') or [], expenses_sum=_i(exp_sum),
            payouts=d.get('payouts') or [], payouts_sum=_i(pay_sum), payouts_cr_sum=_i(pay_cr),
            moves=d.get('moves') or [],
            mv_b_in=_i(mv_in['b']), mv_b_out=_i(mv_out['b']), mv_rp_in=_i(mv_in['rp']), mv_rp_out=_i(mv_out['rp']),
            mv_np_in=_i(mv_in['np']), mv_np_out=_i(mv_out['np']),
            np_plus=_i(np_plus), safe_b=_i(safe_b), debt_b=_i(debt_b),
            rp=_i(rp), np_acc=_i(np_acc), touched=touched,
            pay=_i(pay_b + pay_b_extra + pay_rp), ok=bool(d.get('ok')) and not before,
            counted=not skip, before=before,
            stack_b=_i(safe_b), stack_rp=_i(rp_st), stack_np=_i(np_st), stack_total=_i(safe_b + rp_st + np_st),
            manual={k: d.get(k) for k in DAY_MANUAL},
        ))
        # Аналитика месяца — за весь месяц, и за дни до учёта тоже: вал,
        # закупка, расходы фонда, депозиты — из записей как есть.
        dep_use_a = sum(_use(e) for e in exps_all)
        exp_sum_a = sum(_n(e.get('amount')) for e in exps_all) - dep_use_a
        dep_paid_a = sum(_n(e.get('amount')) for e in exps_all if e.get('deposit'))
        t['gross'] += _n(d.get('gross')); t['cash'] += cash; t['spend'] += spend
        t['card'] += _n(d.get('card')); t['crypto'] += _n(d.get('crypto'))
        t['tips'] += _n(d.get('tips')); t['tea'] += tea
        t['handed'] += handed; t['base'] += base; t['gap'] += gap; t['kept'] += kept
        t['ordered'] += _n(d.get('ordered')); t['ordered_extra'] += _n(d.get('ordered_extra'))
        t['expenses'] += exp_sum_a
        t['dep_paid'] += dep_paid_a; t['dep_back'] += _n(d.get('dep_back'))
        t['dep_lost'] += _n(d.get('dep_lost')); t['dep_used'] += dep_use_a
        # Движения с начала учёта — то, что прошло через стопки.
        t['ordered_since'] += ordered; t['expenses_since'] += exp_sum
        t['dep_paid_since'] += dep_paid; t['dep_back_since'] += dep_back
        t['dep_lost_since'] += dep_lost; t['dep_used_since'] += dep_use
        t['aside'] += aside_c
        t['collected'] += collected_c; t['extra_rp'] += extra_rp
        t['cr_in'] += cr_in; t['expenses_cr'] += exp_cr; t['cr_cash'] += cr_cash
        t['cr_to_np'] += cr_to_np; t['cr_to_rp'] += cr_to_rp; t['payouts_cr'] += pay_cr
        t['expenses_hands'] += exp_hands
        t['pay_b'] += pay_b; t['pay_b_extra'] += pay_b_extra; t['pay_rp'] += pay_rp; t['rp_back'] += rp_back
        t['np_plus'] += np_c; t['payouts'] += pay_sum
        for k in ('b', 'rp', 'np'):
            t[f'mv_{k}_in'] += mv_in[k]; t[f'mv_{k}_out'] += mv_out[k]

    # «РП + и −»
    # всего собрал за месяц — наличными и криптой; перекладка крипты в
    # наличные приходом не считается
    # зарплата с рук водителя — приход в фонд мимо сейфа (и тут же расход)
    rp_in = t['collected'] + t['cr_in'] + t['extra_rp'] - t['cr_cash'] + t['expenses_hands']
    rp_result = rp_in - t['expenses_since']         # ИТОГО месяц (фонд) — с начала учёта
    # «ЧП +»
    profit = t['np_plus'] + rp_result               # ИТОГО месяц
    half = profit / 2                               # Итого / 2
    # «ЧП − и ИТОГ»
    np_left = profit - t['payouts']                 # Итого ЧП в остатке
    storage = _n(opening.get('storage'))
    carry_np = _n(opening.get('carry_np'))
    should_be = np_left + storage + carry_np        # Всего должно быть
    safe_np_fact = opening.get('safe_np_fact')
    safe_np_diff = None if safe_np_fact is None else _n(safe_np_fact) - should_be
    # «Баракуда» — итог
    sold = t['gross'] if t['gross'] else t['handed']
    bought = t['ordered']                           # закупка за месяц (аналитика)
    ratio = (bought / (sold / 100.0)) if sold else None
    paid = t['pay_b'] + t['pay_b_extra'] + t['pay_rp']
    safe_b_fact = opening.get('safe_b_fact')
    safe_b_diff = None if safe_b_fact is None else _n(safe_b_fact) - safe_b
    # Прибыль по расчёту, не по кассе: продали − купили у базы − расходы фонда
    # − расходы водителей − чай (владелец, 20 сен 2026: «расходы — вообще все,
    # включая чай, расходы водителей, весь РП−, всё, что оттуда вычитается»).
    # Чай сидит внутри цены и уходит операторам и водителям — значит, расход.
    # Приход в фонд сюда не входит: перевод с крипты уже сидит в «продали», а
    # возвращённый депозит — не доход. Закупки на других базах тоже мимо: их
    # оплату старший записывает расходом из фонда.
    # Депозит — не расход: деньги наши и вернутся (владелец, 4 окт 2026);
    # расходом становится удержанное при возврате и списанное из депозита в
    # оплату (expenses — только то, что фонд отдал; покрытое депозитом — рядом).
    econ = (t['gross'] - t['ordered'] - (t['expenses'] - t['dep_paid'] + t['dep_lost'] + t['dep_used'])
            - t['spend'] - t['tips'] - t['tea'])

    totals = {k: _i(v) for k, v in t.items()}
    safe = dict(open_b=_i(_n(opening.get('safe_b_open'))), open_rp=_i(_n(opening.get('rp_open'))),
                open_np=_i(_n(opening.get('np_open'))),
                b=_i(safe_b), rp=_i(rp_st), np=_i(np_st), total=_i(safe_b + rp_st + np_st),
                b_in=_i(t['aside']), b_out=_i(t['pay_b']),
                rp_in=_i(rp_in), rp_out=_i(t['expenses_since']),
                # крипта-часть РП: не в сейфе (total — только наличные), рядом
                open_rp_cr=_i(_n(opening.get('rp_cr_open'))), rp_cr=_i(rp_cr),
                rp_all=_i(rp_st + rp_cr),
                # крипта ЧП (переведённая из крипты РП и ещё не забранная) — там
                # же, на кошельке; за месяц: из РП в ЧП, обратно и забрано
                open_np_cr=_i(_n(opening.get('np_cr_open'))), np_cr=_i(np_cr),
                np_all=_i(np_st + np_cr),
                cr_to_np=_i(t['cr_to_np']), cr_to_rp=_i(t['cr_to_rp']), np_cr_out=_i(t['payouts_cr']),
                # крипта сверх нормы на конец месяца — в счёт нормы следующего
                cr_carry=_i(cr_carry),
                # отдано Баракуде из фонда за месяц, что из этого уже вернулось
                # собранным сверх нормы, и что фонду ещё должны (на конец)
                rp_b=_i(t['pay_rp']), rp_back=_i(t['rp_back']), rp_owed=_i(owed),
                open_rp_owed=_i(_n(opening.get('rp_owed_open'))),
                np_in=_i(t['np_plus']), np_out=_i(t['payouts'] + t['pay_b_extra']),
                # переводы между стопками за месяц: что в каждую пришло и ушло
                **{k: _i(t[k]) for k in ('mv_b_in', 'mv_b_out', 'mv_rp_in', 'mv_rp_out', 'mv_np_in', 'mv_np_out')},
                # депозиты: лежит у контрагентов на конец месяца, на начало,
                # и за месяц — внесли / вернулось / удержано
                dep=_i(dep), open_dep=_i(_n(opening.get('dep_open'))),
                dep_paid=_i(t['dep_paid_since']), dep_back=_i(t['dep_back_since']),
                dep_lost=_i(t['dep_lost_since']), dep_used=_i(t['dep_used_since']),
                pending=int(t['pending']))
    return dict(
        days=out,
        totals=totals,
        rp=dict(collected=_i(t['collected']), cr_in=_i(t['cr_in']),
                extra=_i(t['extra_rp']), cr_cash=_i(t['cr_cash']),
                rp_in=_i(rp_in), expenses=_i(t['expenses_since']), result=_i(rp_result),
                to_b=_i(t['pay_rp']), back=_i(t['rp_back']), owed=_i(owed), hands=_i(t['expenses_hands']),
                dep_paid=_i(t['dep_paid_since']), dep_back=_i(t['dep_back_since']),
                dep_lost=_i(t['dep_lost_since']), dep_used=_i(t['dep_used_since']), dep=_i(dep)),
        np=dict(days=_i(t['np_plus']), rp_result=_i(rp_result), profit=_i(profit),
                half=_i(half), payouts=_i(t['payouts']), left=_i(np_left),
                storage=_i(storage), carry=_i(carry_np), should_be=_i(should_be),
                safe_fact=None if safe_np_fact is None else _i(_n(safe_np_fact)),
                diff=None if safe_np_diff is None else _i(safe_np_diff)),
        b=dict(safe_open=_i(_n(opening.get('safe_b_open'))),
               debt_open=_i(_n(opening.get('debt_b_open'))),
               # «на начало + заказали − оплатили = долг»: заказали — с начала
               # учёта, как и долг; закупка за весь месяц — в totals.ordered
               sold=_i(sold), bought=_i(t['ordered_since']),
               ratio=None if ratio is None else round(ratio, 1),
               paid=_i(paid), pay_safe=_i(t['pay_b']), pay_extra=_i(t['pay_b_extra']),
               pay_rp=_i(t['pay_rp']),
               aside=_i(t['aside']), debt_end=_i(debt_b), safe_end=_i(safe_b),
               balance=_i(safe_b - debt_b),
               safe_fact=None if safe_b_fact is None else _i(_n(safe_b_fact)),
               diff=None if safe_b_diff is None else _i(safe_b_diff)),
        econ=_i(econ),
        safe=safe,
    )


def carry_from(prev: dict | None) -> dict:
    """Что переезжает в следующий месяц из закрытого: по факту пересчёта,
    а если сейф не считали — по расчёту."""
    if not prev:
        return {}
    np_ = prev.get('np') or {}
    b = prev.get('b') or {}
    safe = prev.get('safe') or {}
    return dict(
        carry_np=np_['safe_fact'] if np_.get('safe_fact') is not None else np_.get('should_be'),
        safe_b_open=b['safe_fact'] if b.get('safe_fact') is not None else b.get('safe_end'),
        debt_b_open=b.get('debt_end'),
        rp_open=safe.get('rp'), np_open=safe.get('np'),
        rp_owed_open=safe.get('rp_owed'),
        dep_open=safe.get('dep'),
        cr_carry_open=safe.get('cr_carry'),
    )


def cr_split(carry_in: float, cr_in: float, norm: float, to_np: float = 0.0) -> tuple:
    """Крипта дня против нормы РП+ дня.

    Владелец, 11 дек 2026: «если 9 поступило 11350, распределил 8к — у меня
    осталось 3350, на след. день капнуло ещё 7, я распределил 8к — осталось на
    11 число…»; 12 дек 2026 — кошелёк стал вторым карманом РП: крипта по
    заказам вся и сразу числится за РП, делятся только наличные. Арифметика та
    же: норму дня сначала закрывает крипта — крипта этого дня и перенос
    прошлых, — наличными в РП+ кладут только остаток; что сверх нормы — в счёт
    нормы следующих дней (перенос). Крипта, переведённая за день из РП в ЧП,
    снимается только с переноса: закрытую криптой норму дня перевод не трогает
    — как и перевод наличных РП → ЧП не меняет, сколько РП+ положено дню.
    Нормы нет — закрывать нечего и переносить нечего.

    Отдаёт (закрыто криптой, перенос на следующий день, снято с переноса переводом в ЧП)."""
    if _n(norm) <= 0:
        return 0.0, 0.0, 0.0
    total = max(0.0, _n(carry_in)) + max(0.0, _n(cr_in))
    cover = min(_n(norm), total)
    over = total - cover
    taken = min(over, max(0.0, _n(to_np)))
    return round(cover, 2), round(over - taken, 2), round(taken, 2)
