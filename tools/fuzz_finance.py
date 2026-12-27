"""Деньги на случайных месяцах: сейф, ДДС, распределение, Барракуда.

Владелец, 1 окт 2026: «что требует глубочайших тестов по миллионам сценариев» —
вторым пунктом выбрал деньги. За день до этого менялся сам расчёт (минус
выручки больше не уменьшает сейф), а ДДС за день и за месяц считает приложение,
не сервер. Здесь три уровня, от быстрого к настоящему:

  1. ЯДРО. finance_calc.compute на случайных месяцах против второй, отдельно
     написанной модели в целых сотых (никаких float) — стопки по дням, итоги,
     сейф, долг Барракуде. Плюс свойства: сумма стопок = сейф; сейф дня =
     сейф вчера + движения; неподтверждённый день в сейф не входит; минус
     выручки сейф не уменьшает; подтверждение дня меняет сейф ровно на выручку.
     С 12 дек 2026 — и крипта на кошельке (владелец: кошелёк — второй карман
     РП, делим только наличные; «надо добавить возможность забирать крипту из
     рп в чп тоже»): карман РП (крипта дня по заказам — сразу, ждёт день или
     нет; расход криптой, вывод в наличные, переводы) и карман ЧП (переводы из
     РП и обратно, забранное криптой). Владелец, тем же днём: «каждый день ВСЯ
     крипта которая у нас естть идет на рп / не важно юольше это еждгнвного рп
     + илм нет / если меньше - докидываем наличкой / но не копим крипту в
     общем» — вся крипта дня есть РП+ своего дня, больше она нормы или нет:
     на следующие дни ничего не переходит, а долг фонда она возвращает как
     наличные сверх нормы; сейф при этом крипты не видит.
  2. ЭКРАН. Те же месяцы отдаются настоящим функциям приложения (вынуты из
     owner/index.html, исполняются в node): отчёт ДДС (с 17 дек 2026 — модуль
     owner/ambar-dds.mjs: переходник книги ddsDay / ddsRaw раскладывает день на
     проводки, owner/ledger.mjs их принимает и сводит остатки) за каждый день и
     за месяц, Барракуда. Ни одна проводка не отвергнута, ни одно «Проверьте
     остатки» (расхождение с остатком книги) появиться не должно.
  3. СЕРВЕР ЦЕЛИКОМ. Настоящая книга (finance_routes.build) на базе в памяти:
     случайные заказы, расходы водителей и действия старшего настоящими
     ручками — подтвердить день, вписать суммы, расход, выплату, приход, оплату
     Барракуде, убрать запись; криптой — расход из РП, вывод в наличные с
     комиссией, перевод РП ⇄ ЧП, выплата из ЧП. После каждого шага — те же
     проверки, экран против сервера и перенос на следующий месяц; карманы
     крипты в минус не уходят ни в один день и сходятся с книгой крипты
     (crypto_book), считающей их отдельно. С 27 дек 2026 — и наличные счета
     (владелец: «Все, никаких минусов. Сколько денег есть, столько мы и
     распределяем, столько мы и переводим»): что бы ни приняла ручка, ни один
     счёт сейфа ни в один день не уходит ниже нуля, а отказывает она, только
     когда ушёл бы, — и force этого не меняет.

    python3 tools/fuzz_finance.py                 # 20 000 месяцев ядра, 2 000 на экран, 12 прогонов сервера
    python3 tools/fuzz_finance.py --core 200000   # глубже
    python3 tools/fuzz_finance.py --seed 7 --quick
"""
import argparse, asyncio, json, os, random, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ["MONGO_URI"] = ""; os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
import finance_calc as calc                                        # noqa: E402

C = lambda v: int(round(float(v or 0) * 100))          # в сотые   # noqa: E731
БЕДЫ = []
# Ходы криптой на настоящих ручках: что принято и в чём отказано — чтобы было видно,
# что цепочки до крипты доходят (tools/test_finance_fuzz.py это проверяет)
КРИПТА = {}
# То же — ходы, которые забирают наличные со счетов сейфа
НАЛИЧНЫЕ = {}


def беда(где, что, **ctx):
    if len(БЕДЫ) < 40:
        БЕДЫ.append((где, что, ctx))


# ── случайный месяц ─────────────────────────────────────────────────────────
def _сумма(r, крупно=False):
    """Суммы, какими они бывают: чаще целые, иногда с копейками, иногда ноль."""
    k = r.random()
    if k < 0.12:
        return 0
    v = r.choice([r.randint(1, 400), r.randint(100, 9000), r.randint(5000, 60000) if крупно else r.randint(1, 3000)])
    if k > 0.9:
        v += r.choice([0.5, 0.25, 0.01, 0.99, 0.1, 0.33])
    return v


def месяц(r, n=None):
    n = n or r.randint(1, 31)
    opening = {"safe_b_open": r.choice([0, 0, _сумма(r, True)]), "debt_b_open": r.choice([0, _сумма(r, True)]),
               "rp_open": r.choice([0, _сумма(r), -r.randint(1, 500)]), "np_open": r.choice([0, _сумма(r, True), -r.randint(1, 900)]),
               # крипта на счёте РП (со 2 окт 2026): в сейф не входит, считается рядом
               "rp_cr_open": r.choice([0, 0, _сумма(r)]),
               # крипта ЧП на кошельке (12 дек 2026); «крипты сверх нормы» из прошлого месяца нет:
               # вся крипта дня — РП+ своего дня, дальше ничего не переходит
               "np_cr_open": r.choice([0, 0, _сумма(r)])}
    days = []
    for i in range(n):
        cash, spend = _сумма(r, True), _сумма(r)
        d = {"day": f"2026-09-{i + 1:02d}", "gross": cash + _сумма(r), "cash": cash, "spend": spend,
             "tips": _сумма(r), "card": _сумма(r), "crypto": _сумма(r), "ordered": _сумма(r, True),
             "ordered_extra": r.choice([0, _сумма(r)])}
        t = r.random()
        if t < 0.35:
            d["handed"] = cash - spend - r.choice([0, r.randint(0, 300)])      # бывает и в минус
        elif t < 0.45:
            d["handed"] = -r.randint(1, 2000)                                  # расходов больше наличных
        if r.random() < 0.15:
            d["handed_fact"] = r.choice([0, _сумма(r, True)])
        база = d.get("handed_fact", d.get("handed", cash - spend))
        # раскладка: разумная, жадная (больше выручки) или пустая
        k = r.random()
        if k < 0.55 and база > 0:
            d["aside"] = r.choice([int(база // 2), _сумма(r), 0]); d["collected"] = r.choice([_сумма(r), 0, int(база)])
        elif k < 0.7:
            d["aside"] = _сумма(r, True); d["collected"] = _сумма(r, True)     # больше, чем сдали
        if r.random() < 0.2:
            d["extra_rp"] = _сумма(r)
        k = r.random()
        if k < 0.4:
            d["pay"] = r.choice([0, _сумма(r, True), d["ordered"]])
            # откуда недостающее сверх стопки Барракуды (3 окт 2026): ЧП, РП, понемногу
            d["pay_src"] = r.choice(["", "np", "rp", "mix", "mix"])
            if d["pay_src"] == "mix":
                d["pay_rp"] = r.choice([0, _сумма(r), _сумма(r, True)])
        elif k < 0.5:
            d["pay_b"] = _сумма(r); d["pay_b_extra"] = r.choice([0, _сумма(r)])
            if r.random() < 0.5:
                d["pay_rp"] = _сумма(r)
        # норма РП+ дня — по ней считается возврат долга фонда; бывает и без неё
        d["norm"] = r.choice([0, 0, 3900, 9100, 500, 12000.5])
        d["expenses"] = [{"amount": _сумма(r) or 1, **({"pay": r.choice(["crypto", "crypto", "hands"])} if r.random() < 0.3 else {})}
                         for _ in range(r.choice([0, 0, 1, 2, 5]))]
        # зарплата, оставленная водителем из наличных смены (3 окт 2026): в выручке дня её нет
        if r.random() < 0.15:
            d["kept"] = _сумма(r)
        # крипта дня по заказам (12 дек 2026): вся и сразу в кармане РП, ждёт день подтверждения или нет
        if r.random() < 0.4:
            d["cr_in"] = _сумма(r, True)
        # вывод крипты в наличные — перекладка из кармана «на кошельке» в наличную стопку РП
        if d.get("extra_rp") and r.random() < 0.4:
            d["cr_cash"] = min(d["extra_rp"], _сумма(r))
        # выплаты из прибыли: наличными из сейфа или криптой из кармана ЧП
        d["payouts"] = [{"amount": _сумма(r) or 1, **({"pay": "crypto"} if r.random() < 0.25 else {})}
                        for _ in range(r.choice([0, 0, 0, 1, 2]))]
        # переводы между стопками сейфа (3 окт 2026): из какой в какую; криптой — между карманами РП и ЧП
        d["moves"] = []
        for _ in range(r.choice([0, 0, 0, 1, 1, 2])):
            if r.random() < 0.3:
                откуда, куда = r.choice([("rp", "np"), ("rp", "np"), ("np", "rp")])
                d["moves"].append({"amount": _сумма(r) or 1, "from": откуда, "to": куда, "pay": "crypto"})
                continue
            откуда, куда = r.sample(["b", "rp", "np"], 2)
            d["moves"].append({"amount": _сумма(r) or 1, "from": откуда, "to": куда})
        # как на сервере: день «ждёт», если выручка в плюсе и не подтверждён
        d["ok"] = r.random() < 0.6
        d["pending"] = bool(база > 0 and not d["ok"])
        days.append(d)
    # поправка долга по согласованному отчёту Барракуды (27 дек 2026): в любую сторону, сейф не трогает
    for d in days:
        if r.random() < 0.08:
            d["debt_fix"] = r.choice([1, -1]) * _сумма(r, True)
    return days, opening


# ── вторая модель: целые сотые, написана отдельно от finance_calc ───────────
def _наличными_до_нормы(норма, крипта_дня, остаток):
    """Сколько наличных предложено в РП+ дня, в целых сотых — написано отдельно
    от finance_routes.build. Вся крипта дня уже в РП, больше она нормы или нет;
    наличными — то, чего ей до нормы не хватило, вверх до целого дирхама и не
    больше остатка после Барракуды. Вчерашняя крипта сверх нормы в счёт не идёт:
    у функции её и нет."""
    не_хватает = max(0, норма - max(0, крипта_дня))
    return min(-(-не_хватает // 100) * 100, max(0, остаток))


def модель(days, opening):
    b, rp, np_, debt = C(opening.get("safe_b_open")), C(opening.get("rp_open")), C(opening.get("np_open")), C(opening.get("debt_b_open"))
    rp_cr, np_cr = C(opening.get("rp_cr_open")), C(opening.get("np_cr_open"))      # карманы на кошельке
    долг_рп = C(opening.get("rp_owed_open"))          # фонд отдал Барракуде и ещё не вернул
    out = []
    for d in days:
        cash, spend = C(d.get("cash")), C(d.get("spend"))
        handed = C(d["handed"]) if d.get("handed") is not None else cash - spend - C(d.get("kept"))   # зарплата с рук в сейф не доехала
        base = C(d["handed_fact"]) if d.get("handed_fact") is not None else handed
        aside, col, extra = C(d.get("aside")), C(d.get("collected")), C(d.get("extra_rp"))
        exp = sum(C(e["amount"]) for e in d.get("expenses") or [] if e.get("pay") not in ("crypto", "hands"))   # наличными из сейфа
        exp_cr = sum(C(e["amount"]) for e in d.get("expenses") or [] if e.get("pay") == "crypto")
        exp_hands = sum(C(e["amount"]) for e in d.get("expenses") or [] if e.get("pay") == "hands")  # с рук: сейф не трогает
        pays_cr = sum(C(e["amount"]) for e in d.get("payouts") or [] if e.get("pay") == "crypto")   # забрали криптой: из кармана ЧП
        pays = sum(C(e["amount"]) for e in d.get("payouts") or []) - pays_cr                          # наличными из сейфа
        ждёт = bool(d.get("pending"))
        прибыль = max(0, base) - aside - col
        a_c, c_c, n_c = (0, 0, 0) if ждёт else (aside, col, прибыль)
        # переводы: наличными — между стопками сейфа; криптой — между карманами РП и ЧП, сейф не трогают
        mv = {"b": 0, "rp": 0, "np": 0}
        в_чп = в_рп = 0
        for m_ in d.get("moves") or []:
            if m_.get("pay") == "crypto":
                if m_["from"] == "rp":
                    в_чп += C(m_["amount"])
                else:
                    в_рп += C(m_["amount"])
                continue
            mv[m_["from"]] -= C(m_["amount"]); mv[m_["to"]] += C(m_["amount"])
        # крипта: по заказам — сразу в карман РП, ждёт день или нет; из него — расход криптой,
        # вывод в наличные и переводы в ЧП; из кармана ЧП — забранное криптой
        пришло = C(d.get("cr_in"))
        rp_cr += пришло - exp_cr - C(d.get("cr_cash")) - в_чп + в_рп
        np_cr += в_чп - в_рп - pays_cr
        if d.get("pay") is not None:
            всего = C(d["pay"]); из_б = min(всего, max(0, b + a_c + mv["b"])); нехват = всего - из_б
            src = d.get("pay_src") or ""
            из_рп = нехват if src == "rp" else min(нехват, max(0, C(d.get("pay_rp")))) if src == "mix" else 0
            из_чп = нехват - из_рп
        else:
            из_б, из_чп, из_рп = C(d.get("pay_b")), C(d.get("pay_b_extra")), C(d.get("pay_rp"))
        b += a_c + mv["b"] - из_б
        rp += c_c + extra - exp - из_рп + mv["rp"]
        np_ += n_c - pays - из_чп + mv["np"]
        debt += C(d.get("ordered")) - из_б - из_чп - из_рп + C(d.get("debt_fix"))
        # долг фонда: отданное сегодня прибавляется, собранное сверх нормы возвращает — наличные
        # подтверждённого дня и вся крипта дня (она в РП этим же днём, ждёт день или нет)
        норма = C(d.get("norm"))
        долг_рп += из_рп
        сверх = max(0, c_c + пришло - норма) if норма > 0 else 0
        возврат = min(долг_рп, сверх)
        долг_рп -= возврат
        out.append({"b": b, "rp": rp, "np": np_, "debt": debt, "pay_b": из_б, "pay_x": из_чп, "pay_rp": из_рп,
                    "np_plus": прибыль, "base": base, "rp_cr": rp_cr, "owed": долг_рп, "back": возврат, "hands": exp_hands,
                    "np_cr": np_cr, "cr_in": пришло, "to_np": в_чп, "to_rp": в_рп, "pays_cr": pays_cr})
    return out


def проверить_ядро(days, opening, метка):
    book = calc.compute(days, opening)
    m = модель(days, opening)
    prev = C(opening.get("safe_b_open")) + C(opening.get("rp_open")) + C(opening.get("np_open"))
    for i, (d, w, src) in enumerate(zip(book["days"], m, days)):
        got = (C(d["stack_b"]), C(d["stack_rp"]), C(d["stack_np"]), C(d["debt_b"]), C(d["pay_b"]), C(d["pay_b_extra"]), C(d["np_plus"]),
               C(d["stack_rp_cr"]), C(d["pay_rp"]), C(d["rp_owed"]), C(d["rp_back"]),
               C(d["stack_np_cr"]), C(d["cr_in"]), C(d["cr_to_np"]), C(d["cr_to_rp"]), C(d["payouts_cr_sum"]))
        want = (w["b"], w["rp"], w["np"], w["debt"], w["pay_b"], w["pay_x"], w["np_plus"], w["rp_cr"], w["pay_rp"], w["owed"], w["back"],
                w["np_cr"], w["cr_in"], w["to_np"], w["to_rp"], w["pays_cr"])
        if any(abs(g - x) > 1 for g, x in zip(got, want)):
            return беда(метка, "ядро разошлось со второй моделью", день=i, ядро=got, модель=want, вход=src)
        if abs(C(d["stack_total"]) - (w["b"] + w["rp"] + w["np"])) > 1:
            return беда(метка, "сейф ≠ сумма стопок", день=i)
        # фонд РП накопительно с начала месяца — наличная стопка и карман на кошельке вместе, минус начало:
        # вся крипта дня — приход фонда этим днём, больше она нормы или нет
        if abs(C(d["rp"]) - (C(d["stack_rp"]) + C(d["stack_rp_cr"]) - C(opening.get("rp_open")) - C(opening.get("rp_cr_open")))) > 3:
            return беда(метка, "фонд РП накопительно ≠ наличные + крипта − начало", день=i,
                        фонд=d["rp"], наличные=d["stack_rp"], крипта=d["stack_rp_cr"])
        # сейф дня = сейф вчера + движения; неподтверждённая выручка не входит
        ждёт = bool(src.get("pending"))
        # в сейф и из сейфа ходят только наличные: оплаченное криптой, забранное криптой и зарплата с рук его не трогают
        exp = sum(C(e["amount"]) for e in src.get("expenses") or [] if e.get("pay") not in ("crypto", "hands"))
        pays = sum(C(e["amount"]) for e in src.get("payouts") or [] if e.get("pay") != "crypto")
        # «закрыто криптой» и «перенос на следующие дни» у дня больше нет: вся крипта дня — РП+ этого дня
        if "cr_cover" in d or "cr_carry" in d:
            return беда(метка, "у дня остались числа прежней схемы с переносом крипты", день=i)
        движ = (0 if ждёт else max(0, w["base"])) + C(src.get("extra_rp")) - exp - pays - w["pay_b"] - w["pay_x"] - w["pay_rp"]
        if abs(C(d["stack_total"]) - prev - движ) > 1:
            return беда(метка, "сейф дня ≠ вчера + движения", день=i, было=prev, движ=движ, стало=C(d["stack_total"]))
        # оплата одной суммой: из стопки — сколько есть, недостающее — ровно из ЧП и РП
        if src.get("pay") is not None and abs(C(d["pay"]) - C(src["pay"])) > 1:
            return беда(метка, "оплата ≠ стопка + ЧП + РП", день=i)
        if src.get("pay") is not None and (src.get("pay_src") or "") == "mix" and C(d["pay_rp"]) > max(0, C(src.get("pay_rp"))) + 1:
            return беда(метка, "из РП взято больше, чем вписано", день=i)
        if C(d["rp_owed"]) < 0 or C(d["rp_back"]) < 0:
            return беда(метка, "долг фонда или возврат в минусе", день=i)
        if abs(C(d["expenses_hands_sum"]) - w["hands"]) > 1 or (src.get("handed") is None and abs(C(d["handed"]) - (C(src.get("cash")) - C(src.get("spend")) - C(src.get("kept")))) > 1):
            return беда(метка, "зарплата с рук / выручка дня ≠ входу", день=i)
        prev = C(d["stack_total"])
        mv_b = sum(C(x["amount"]) * ((x["to"] == "b") - (x["from"] == "b")) for x in src.get("moves") or [])
        if src.get("pay") is not None and C(d["pay_b"]) > max(0, (m[i - 1]["b"] if i else C(opening.get("safe_b_open"))) + (0 if ждёт else C(src.get("aside"))) + mv_b) + 1:
            return беда(метка, "из стопки Барракуды взято больше, чем в ней было", день=i)
        # переводы: в книге дня те же суммы по стопкам, что во входе
        for k in ("b", "rp", "np"):
            # переводы криптой — не между стопками сейфа: в движениях стопок их нет
            if abs(C(d[f"mv_{k}_in"]) - sum(C(x["amount"]) for x in src.get("moves") or [] if x["to"] == k and x.get("pay") != "crypto")) > 1 \
                    or abs(C(d[f"mv_{k}_out"]) - sum(C(x["amount"]) for x in src.get("moves") or [] if x["from"] == k and x.get("pay") != "crypto")) > 1:
                return беда(метка, "переводы дня ≠ входу", день=i, стопка=k)
    s = book["safe"]
    last = m[-1] if m else {"b": C(opening.get("safe_b_open")), "rp": C(opening.get("rp_open")), "np": C(opening.get("np_open"))}
    if (abs(C(s["b"]) - last["b"]), abs(C(s["rp"]) - last["rp"]), abs(C(s["np"]) - last["np"])) > (1, 1, 1):
        return беда(метка, "сейф месяца ≠ стопки последнего дня")
    for имя, o, i_, u in (("Б", "open_b", "b_in", "b_out"), ("ЧП", "open_np", "np_in", "np_out")):
        ключ = {"Б": "b", "ЧП": "np"}[имя]
        # ЧП — стопка и карман на кошельке вместе: расход ЧП считает и забранное криптой,
        # приход кармана — переводы криптой из РП (и обратно)
        крипта = C(s["open_np_cr"]) + C(s["cr_to_np"]) - C(s["cr_to_rp"]) - C(s["np_cr"]) if ключ == "np" else 0
        if abs(C(s[o]) + C(s[i_]) - C(s[u]) + C(s[f"mv_{ключ}_in"]) - C(s[f"mv_{ключ}_out"]) - C(s[ключ]) + крипта) > len(days) + 1:      # допуск: по сотой на день округления
            return беда(метка, f"стопка {имя}: начало + приход − расход ± переводы ≠ остаток", s=s)
    # РП — фонд целиком, наличные и крипта вместе: РП+ и РП− считают обе части;
    # отданное Барракуде из фонда (rp_b) — отдельной строкой; крипта, ушедшая
    # в карман ЧП (и вернувшаяся из него), — своей
    if abs(C(s["open_rp"]) + C(s["open_rp_cr"]) + C(s["rp_in"]) - C(s["rp_out"]) - C(s["rp_b"]) + C(s["mv_rp_in"]) - C(s["mv_rp_out"])
           - C(s["cr_to_np"]) + C(s["cr_to_rp"]) - C(s["rp"]) - C(s["rp_cr"])) > len(days) + 1:
        return беда(метка, "РП: начало + приход − расход − Барракуде ± переводы ≠ наличные + крипта", s=s)
    if abs(C(book["rp"]["hands"]) - sum(w["hands"] for w in m)) > 1:
        return беда(метка, "зарплата с рук месяца ≠ дням", s=s)
    if abs(C(s["rp_b"]) - sum(w["pay_rp"] for w in m)) > 1 or abs(C(s["rp_back"]) - sum(w["back"] for w in m)) > 1 \
            or abs(C(s["rp_owed"]) - (m[-1]["owed"] if m else C(opening.get("rp_owed_open")))) > 1:
        return беда(метка, "долг фонда месяца ≠ дням", s=s)
    if abs(C(s["rp_cr"]) - (m[-1]["rp_cr"] if m else C(opening.get("rp_cr_open")))) > 1 or abs(C(s["rp_all"]) - C(s["rp"]) - C(s["rp_cr"])) > 1:
        return беда(метка, "крипта РП месяца ≠ последнему дню", s=s)
    if abs(C(s["np_cr"]) - (m[-1]["np_cr"] if m else C(opening.get("np_cr_open")))) > 1 or abs(C(s["np_all"]) - C(s["np"]) - C(s["np_cr"])) > 1:
        return беда(метка, "крипта ЧП месяца ≠ последнему дню", s=s)
    if abs(C(s["cr_to_np"]) - sum(w["to_np"] for w in m)) > 1 or abs(C(s["cr_to_rp"]) - sum(w["to_rp"] for w in m)) > 1 \
            or abs(C(s["np_cr_out"]) - sum(w["pays_cr"] for w in m)) > 1 or "cr_carry" in s \
            or abs(C(book["rp"]["cr_in"]) - sum(w["cr_in"] for w in m)) > len(days) + 1:
        return беда(метка, "крипта месяца (пришло по заказам, переводы, забранное из ЧП) ≠ дням", s=s)
    # сейф — только наличные: крипта карманов в него не входит
    if abs(C(s["total"]) - C(s["b"]) - C(s["rp"]) - C(s["np"])) > 1:
        return беда(метка, "сейф месяца ≠ сумме наличных стопок", s=s)
    return book


def свойства(r, days, opening, метка):
    """Подтверждение одного дня меняет сейф ровно на его выручку (не больше нуля
    — если она в минусе) и ни на что другое; повторный расчёт ничего не меняет."""
    a = calc.compute(days, opening)
    if json.dumps(a, default=str, sort_keys=True) != json.dumps(calc.compute(days, opening), default=str, sort_keys=True):
        return беда(метка, "два расчёта одного месяца дали разное")
    ждут = [i for i, d in enumerate(days) if d.get("pending")]
    if not ждут:
        return
    i = r.choice(ждут)
    d2 = [dict(d) for d in days]; d2[i]["pending"] = False; d2[i]["ok"] = True
    b = calc.compute(d2, opening)
    # pay делится по наличию в стопке, поэтому сравниваем сейф целиком, не стопки
    разница = C(b["safe"]["total"]) - C(a["safe"]["total"])
    база = C(a["days"][i]["base"])
    if abs(разница - max(0, база)) > 1:
        return беда(метка, "подтверждение дня изменило сейф не на его выручку", день=i, выручка=база, разница=разница)


# ── экран: настоящие функции приложения в node ─────────────────────────────
def _функция(src, имя):
    i = src.index(f"function {имя}(")
    j = src.index("{", src.index(")", i)); depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"; depth -= src[k] == "}"
        if depth == 0:
            return src[i:k + 1]
    raise ValueError(имя)


def _константы(src, *имена):
    """Однострочные const страницы (DDS_F, DDS_GRP…) — как есть."""
    out = []
    for имя in имена:
        m = re.search(r"^const " + re.escape(имя) + r" = .*$", src, re.M)
        if not m:
            raise ValueError(имя)
        out.append(m.group(0))
    return "\n".join(out)


def экран(books):
    """books: [{days, opening, safe, month}] в том виде, в каком книгу получает
    приложение. Возвращает список расхождений."""
    import pathlib
    src = open(os.path.join(ROOT, "owner", "index.html"), encoding="utf-8").read()
    ledger = pathlib.Path(ROOT, "owner", "ledger.mjs").resolve().as_uri()
    js = (f"import fs from 'fs';\nimport {{createReportSource, ordinal}} from '{ledger}';\n"
          "const FB_MV_T = {b: 'Барракуда', rp: 'РП', np: 'ЧП'};\n"
          + _константы(src, "DDS_F", "DDS_GRP", "DDS_ACC", "DDS_TO", "DDS_FROM") + "\n"
          + "\n".join(_функция(src, f) for f in ("fbDayOf", "ddsT", "ddsDay", "ddsRaw", "fbBParts")))
    js += r'''
const books = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const bad = [];
const n = v => +v || 0;
// Отчёт за [from, to] — как его строит модуль: снимок переходника → ledger; проводки,
// которые ledger отвергает (знак, группа, пара перевода), — тоже беда.
const ддс = (b, bi, from, to, what) => {
  let raw, r;
  try{ raw = ddsRaw({[b.month]: b}, from, to); }catch(e){ bad.push({book: bi, day: from, what: 'переходник упал', err: String(e)}); return null; }
  if(!raw || raw.status !== 'ready'){ bad.push({book: bi, day: from, what: 'дня нет в книге'}); return null; }
  try{ r = createReportSource(raw, ordinal(from), ordinal(to))(ordinal(from), ordinal(to), 0); }
  catch(e){ bad.push({book: bi, day: from, to, what: 'ДДС отверг проводки: ' + e.message}); return null; }
  if(r.mismatches.length) bad.push({book: bi, day: from, to, what, mismatches: r.mismatches, closing: raw.closing});
  return r;
};
books.forEach((b, bi) => {
  const live = (b.days || []).filter(d => !d.future && !d.before);
  (b.days || []).forEach(d => {
    if(d.future) return;
    if(!d.before){
      ддс(b, bi, d.day, d.day, 'ДДС дня не сходится с сейфом');
      // неподтверждённая выручка в отчёт не идёт (в стопки не легла), зарплата с рук — тоже
      const es = ddsDay(d);
      if(!d.counted && es.some(e => e.id.startsWith('rev:'))) bad.push({book: bi, day: d.day, what: 'неподтверждённая выручка в отчёте'});
      if(es.some(e => (d.expenses || []).some(x => x.pay === 'hands' && e.id === 'rp:' + x.id))) bad.push({book: bi, day: d.day, what: 'зарплата с рук в отчёте'});
    }
    const B = fbBParts(d, b);
    if(B.diff) bad.push({book: bi, day: d.day, what: 'Барракуда дня не сходится со стопкой', end: B.end, stack: d.stack_b});
    // Оплата одной суммой (pay) берёт из стопки не больше, чем в ней есть: день с
    // такой оплатой не может увести стопку ниже нуля (ниже, чем она уже была).
    if(d.manual && d.manual.pay != null && B.end < Math.min(0, B.from + B.aside + B.mvB) - 0.011) bad.push({book: bi, day: d.day, what: 'оплата увела стопку Барракуды в минус', from: B.from, end: B.end});
  });
  if(live.length) ддс(b, bi, live[0].day, live[live.length - 1].day, 'ДДС месяца не сходится с сейфом');
});
const kinds = {}; bad.forEach(x => { kinds[x.what] = (kinds[x.what] || 0) + 1; });
console.log(JSON.stringify({n: books.length, bad: bad.slice(0, 20), total: bad.length, kinds}));
'''
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8").write(js)
        json.dump(books, open(os.path.join(tmp, "b.json"), "w", encoding="utf-8"), default=str)
        r = subprocess.run(["node", os.path.join(tmp, "t.mjs"), os.path.join(tmp, "b.json")], capture_output=True, text=True)
    if r.returncode:
        return [{"what": "node упал", "err": r.stderr[-600:]}], 0
    res = json.loads(r.stdout)
    if res.get("kinds"):
        res["bad"].insert(0, {"по видам": res["kinds"]})
    return res["bad"], res["total"]


def для_экрана(book, days, opening):
    """Достроить книгу ядра до того, что отдаёт сервер (finance_routes.build)."""
    for d, src in zip(book["days"], days):
        # как у сервера: Доп РП+ = вписанное руками + приходы; вывод крипты в наличные — приход
        # из крипты (cr_cash ядра — его часть Доп РП+); у записей — id, как у записей книги;
        # дни — настоящими датами (в ядре бывает и «31 сентября»: октябрь, тот же 31 день)
        вывод = float(src.get("cr_cash") or 0)
        k = d["day"][-2:]
        d.update(day=f"2026-10-{k}", pending=bool(src.get("pending")), future=False,
                 ins=[{"id": f"w{k}", "amount": вывод, "src": "crypto", "comment": "Из крипты"}] if вывод else [],
                 extra_manual=round(float(src.get("extra_rp") or 0) - вывод, 2),
                 expenses=[{**e, "id": f"e{k}-{i}"} for i, e in enumerate(d.get("expenses") or [])],
                 payouts=[{**e, "id": f"p{k}-{i}"} for i, e in enumerate(d.get("payouts") or [])],
                 moves=[{**e, "id": f"m{k}-{i}"} for i, e in enumerate(d.get("moves") or [])],
                 manual={k2: src.get(k2) for k2 in calc.DAY_MANUAL}, supplies=[])
    return {"days": book["days"], "opening": opening, "safe": book["safe"], "month": "2026-10"}


# ── сервер целиком: настоящая книга и настоящие ручки на базе в памяти ──────
МЕС, СЛЕД, СЕГОДНЯ = "2026-09", "2026-10", "2026-09-24"
КАДР = None


async def _сервер_готовь():
    import base64
    from mongomock_motor import AsyncMongoMockClient
    import db, finance_routes as fr, owner_auth, rates, backdate
    global КАДР
    КАДР = base64.b64encode(b"\xff\xd8" + b"o" * 3000).decode()
    db._db = AsyncMongoMockClient()["fuzz_fin_%d" % random.randrange(10 ** 9)]
    owner_auth.install_validator(lambda s: {"id": 1, "first_name": "Фазз"} if s == "1" else None)
    fr._biz_day = lambda *a, **k: СЕГОДНЯ

    async def _курс():                                   # без сети
        return {"rates": [{"code": "USD", "aed": 3.6725, "cash_aed": 3.67}]}
    rates.get_rates = _курс

    async def _молча(*a, **k):
        return None
    backdate.notify = _молча
    return db, fr


async def _зови(h, method, body):
    from aiohttp.test_utils import make_mocked_request
    r = make_mocked_request(method, "/x", headers={"Authorization": "tma 1"})

    async def js():
        return body
    r.json = js
    resp = await h(r)
    try:
        return resp.status, json.loads(resp.text)
    except Exception:                                    # noqa: BLE001
        return resp.status, {}


def _книга_ок(book, метка, шаг):
    """Те же законы, что у ядра, но на готовой книге сервера."""
    o = book["opening"]
    prev = C(o.get("safe_b_open")) + C(o.get("rp_open")) + C(o.get("np_open"))
    долг = C(o.get("debt_b_open"))
    # крипта на кошельке (12 дек 2026): карманы РП и ЧП
    кр = book.get("crypto") or {}
    старт = str(кр.get("start_day") or "")
    рп_к, чп_к = C(o.get("rp_cr_open")), C(o.get("np_cr_open"))
    for d in book["days"]:
        if abs(C(d["stack_total"]) - C(d["stack_b"]) - C(d["stack_rp"]) - C(d["stack_np"])) > 1:
            return беда(метка, "сервер: сейф ≠ сумма стопок", шаг=шаг, день=d["day"])
        ждёт = bool(d.get("pending"))
        # в сейф и из сейфа — только наличные: оплаченное и забранное криптой его не трогают
        движ = (0 if ждёт else max(0, C(d["base"]))) + C(d["extra_rp"]) - C(d["expenses_sum"]) + C(d["expenses_cr_sum"]) + C(d["expenses_hands_sum"]) \
            - C(d["payouts_sum"]) + C(d["payouts_cr_sum"]) - C(d["pay_b"]) - C(d["pay_b_extra"]) - C(d["pay_rp"])
        # карманы: в РП — крипта дня по заказам; из РП — расход криптой, вывод в наличные,
        # перевод в ЧП; из ЧП — перевод обратно и забранное криптой. Ни один день не в минусе.
        рп_к += C(d["cr_in"]) - C(d["expenses_cr_sum"]) - C(d["cr_cash"]) - C(d["cr_to_np"]) + C(d["cr_to_rp"])
        чп_к += C(d["cr_to_np"]) - C(d["cr_to_rp"]) - C(d["payouts_cr_sum"])
        if abs(рп_к - C(d["stack_rp_cr"])) > 1 or abs(чп_к - C(d["stack_np_cr"])) > 1:
            return беда(метка, "сервер: карман крипты ≠ вчера + движения", шаг=шаг, день=d["day"],
                        рп=(рп_к / 100, d["stack_rp_cr"]), чп=(чп_к / 100, d["stack_np_cr"]))
        if рп_к < -1 or чп_к < -1:
            return беда(метка, "сервер: карман крипты ушёл в минус", шаг=шаг, день=d["day"], рп=рп_к / 100, чп=чп_к / 100)
        # «РП криптой» дня — вся крипта дня по заказам (тот же столбец «Крипта» книги), с начала книги
        # крипты; расход криптой, вывод и переводы в ЧП и обратно её не меняют; чисел прежней схемы нет
        в_рп_криптой = C(d["crypto"]) if старт and d["day"] >= старт and not d.get("before") else 0
        if abs(в_рп_криптой - C(d["cr_in"])) > 1 or "cr_cover" in d or "cr_carry" in d:
            return беда(метка, "сервер: «РП криптой» дня ≠ крипте дня по заказам", шаг=шаг, день=d["day"],
                        надо=в_рп_криптой / 100, дано=d["cr_in"])
        # наличными в РП+ — то, чего крипте дня не хватило до нормы; вчерашняя крипта сверх нормы в счёт не идёт
        if d.get("collected_src") == "norm":
            надо = _наличными_до_нормы(C(d["norm"]), в_рп_криптой, C(d["base"]) - C(d["aside"]))
            if abs(надо - C(d["collected"])) > 1:
                return беда(метка, "сервер: РП наличными ≠ норма − крипта дня (вверх до целого, не больше остатка)", шаг=шаг,
                            день=d["day"], надо=надо / 100, дано=d["collected"])
        if abs(C(d["stack_total"]) - prev - движ) > 1:
            return беда(метка, "сервер: сейф дня ≠ вчера + движения", шаг=шаг, день=d["day"],
                        было=prev / 100, движ=движ / 100, стало=d["stack_total"])
        prev = C(d["stack_total"])
        долг += C(d["ordered"]) - C(d["pay_b"]) - C(d["pay_b_extra"]) - C(d["pay_rp"]) + C(d["debt_fix"])
        if abs(долг - C(d["debt_b"])) > 1:
            return беда(метка, "сервер: долг Барракуде ≠ вчера + заявка − оплата + поправка", шаг=шаг, день=d["day"])
        if d.get("future") and (C(d["base"]) or C(d["expenses_sum"]) or d.get("pending")):
            return беда(метка, "сервер: в будущем дне есть деньги", шаг=шаг, день=d["day"])
        if abs(C(d["expenses_sum"]) - sum(C(e["amount"]) for e in d["expenses"])) > 1:
            return беда(метка, "сервер: сумма расходов ≠ записям", шаг=шаг, день=d["day"])
        # выручка дня: наличные минус чай и расходы водителей наличными (или вписанный факт)
        if d["manual"].get("handed_fact") is None and abs(C(d["base"]) - (C(d["cash"]) - C(d["tips_cash"]) - C(d["spend_cash"]) - C(d["kept"]))) > 1:
            return беда(метка, "сервер: выручка ≠ наличные − чай − расходы водителей − зарплата с рук", шаг=шаг, день=d["day"])
    if abs(C(book["safe"]["total"]) - prev) > 1:
        return беда(метка, "сервер: сейф месяца ≠ последнему дню", шаг=шаг)
    s = book["safe"]
    if abs(C(s["rp_cr"]) - рп_к) > 1 or abs(C(s["np_cr"]) - чп_к) > 1 or "cr_carry" in s:
        return беда(метка, "сервер: крипта месяца ≠ последнему дню", шаг=шаг)
    if кр:
        # книга крипты (crypto_book) считает карманы сама, по заказам и записям: в месяце, после
        # которого записей нет, её числа — те же, что у книги финансов
        if abs(C(кр.get("rp")) - C(s["rp_cr"])) > 1 or abs(C(кр.get("np")) - C(s["np_cr"])) > 1 \
                or abs(C(кр.get("book")) - C(кр.get("rp")) - C(кр.get("np"))) > 1:
            return беда(метка, "сервер: карманы книги финансов ≠ книге крипты", шаг=шаг,
                        финансы=(s["rp_cr"], s["np_cr"]), крипта=(кр.get("rp"), кр.get("np"), кр.get("book")))
        # сколько можно взять записью дня — не больше остатка на конец этого дня и каждого после него
        for ключ, поле in (("rp_days", "stack_rp_cr"), ("np_days", "stack_np_cr")):
            for день, можно in (кр.get(ключ) or {}).items():
                есть = max(0, min(C(x[поле]) for x in book["days"] if x["day"] >= день))
                if abs(C(можно) - есть) > 1:
                    return беда(метка, f"сервер: «можно взять» ({ключ}) ≠ наименьшему остатку с этого дня", шаг=шаг,
                                день=день, можно=можно, есть=есть / 100)
    return True


async def сервер(seed, шагов=30):
    """Книга крипты здесь считает с первого дня месяца фаззера (crypto_book.START_DAY
    на время прогона): крипта по заказам — сразу в кармане РП, ходы тратят и
    переводят её настоящими ручками."""
    import crypto_book
    было, crypto_book.START_DAY = crypto_book.START_DAY, f"{МЕС}-01"
    try:
        return await _сервер_ходы(seed, шагов)
    finally:
        crypto_book.START_DAY = было


async def _сервер_ходы(seed, шагов):
    import crypto_book
    r = random.Random(seed)
    db, fr = await _сервер_готовь()
    метка = f"сервер seed={seed}"
    крипто_переводы = {}                                 # id перевода криптой → (день, сумма, куда)

    async def в_кармане(карман, день):
        """Сколько крипты можно взять из кармана записью дня (сотые): не больше
        остатка на конец этого дня и каждого после него — по книге до хода."""
        книга = await fr.build(МЕС, light=True)
        return max(0, min(C(x["stack_rp_cr" if карман == "rp" else "stack_np_cr"]) for x in книга["days"] if x["day"] >= день))

    def сверь_крипту(что, код, отв, нужно, есть, карман):
        """Крипту дают взять ровно тогда, когда она в кармане есть; отказ называет карман и остаток."""
        КРИПТА[(что, код == 200)] = КРИПТА.get((что, код == 200), 0) + 1
        if (код == 200) != (нужно <= есть):
            raise RuntimeError(f"{что}: нужно {нужно / 100}, в кармане {карман} {есть / 100}, а код {код} {str(отв)[:200]}")
        if код != 200 and (код != 409 or отв.get("error") != "no_crypto" or отв.get("pocket") != карман or abs(C(отв.get("have")) - есть) > 1):
            raise RuntimeError(f"{что}: отказ не тот — код {код} {str(отв)[:200]}, в кармане {карман} {есть / 100}")
    дни = [f"{МЕС}-{i:02d}" for i in range(1, 31)]
    прошлые = [d for d in дни if d <= СЕГОДНЯ]
    записи, замороз, снимки, n = [], {}, [], [0]

    async def счета():
        """Наличные на счетах сейфа по дням месяца (сотые): {счёт: {день: сколько}}."""
        книга = await fr.build(МЕС, light=True)
        return {k: {x["day"]: C(x["stack_" + k]) for x in книга["days"]} for k in ("b", "rp", "np")}

    def ниже_нуля(было, стало):
        """Счета, которые ушли в минус: ниже нуля и ниже, чем были (открытие бывает вписано с минусом)."""
        return [(k, d, было[k][d] / 100, v / 100) for k in стало for d, v in стало[k].items() if v < min(0, было[k][d]) - 1]

    async def по_закону(что, код, отв, было, мимо=None):
        """Никаких минусов: принято — ни один счёт ни в один день ниже нуля не ушёл; отказано — ничего не
        записано, а запиши мы это мимо сервера (мимо), счёт ушёл бы ниже нуля: зря сервер не отказывает."""
        НАЛИЧНЫЕ[(что, код == 200)] = НАЛИЧНЫЕ.get((что, код == 200), 0) + 1
        стало = await счета()
        if код == 200:
            if плохо := ниже_нуля(было, стало):
                raise RuntimeError(f"{что}: принято, а счёт ушёл в минус {плохо[:2]} {str(отв)[:200]}")
            return
        if стало != было:
            raise RuntimeError(f"{что}: отказ {код} {str(отв)[:120]}, а счета изменились")
        if мимо:
            день, поля, снять = мимо
            прежний = await db._db.fin_days.find_one({"_id": день})
            await db.fin_day_set(день, поля, unset=снять or None)
            плохо = ниже_нуля(было, await счета())
            await db._db.fin_days.delete_one({"_id": день})
            if прежний:
                await db._db.fin_days.insert_one(прежний)
            if not плохо:
                raise RuntimeError(f"{что}: отказ {код} {str(отв)[:200]}, а денег хватало")

    def сверь_наличные(что, код, отв, нужно, было, счёт, день):
        """Наличные дают взять ровно тогда, когда они на счету есть — в этот день и в каждый следующий;
        отказ называет счёт и сколько на нём."""
        есть = min(v for d, v in было[счёт].items() if d >= день)
        if (код == 200) != (нужно <= есть):
            raise RuntimeError(f"{что}: нужно {нужно / 100}, на счёте {счёт} {есть / 100}, а код {код} {str(отв)[:200]}")
        if код != 200 and (код != 409 or отв.get("error") != "not_enough" or отв.get("from") != счёт
                           or abs(C(отв.get("have")) - max(0, есть)) > 1):
            raise RuntimeError(f"{что}: отказ не тот — код {код} {str(отв)[:200]}, на счёте {счёт} {есть / 100}")

    async def заказ():
        n[0] += 1
        день = r.choice(прошлые)
        способ = r.choice(["", "", "", "crypto", "crypto", "crypto", "debt", "free", "transfer"])
        await db._db.orders.insert_one({
            "order_id": f"F{n[0]}", "timestamp": f"{день}T{r.randint(8, 19):02d}:{r.randint(0, 59):02d}:00",
            "status": r.choice(["delivered"] * 5 + ["cancelled"]), "total": r.choice([150, 200, 320, 1150, 87.5]),
            "tip": r.choice([0, 0, 20, 50]), "office_id": r.choice(["jvc", "tecom"]),
            **({"payment_method": способ, "paid": способ in ("crypto", "transfer")} if способ else {}),
            **({"test": True} if r.random() < 0.05 else {})})

    async def расход_водителя():
        n[0] += 1
        await db.add_driver_expense(r.choice(прошлые), r.choice(["Худоба", "Фарух"]), {
            "id": f"e{n[0]}", "amount": r.choice([40, 86, 120, 760, 12.5]), "kind": r.choice(["fuel", "wash", "other", "we_got"]),
            "status": r.choice(["approved", "approved", "pending", "rejected"]), "pay": r.choice(["cash", "cash", "card"]),
            "by_driver": "x"})

    async def подтвердить():
        день = r.choice(прошлые)
        book = await fr.build(МЕС, light=True)
        d = next(x for x in book["days"] if x["day"] == день)
        a, c = r.choice([d.get("aside") or 0, 0, 500]), r.choice([d.get("collected") or 0, 0, 300])
        было = await счета()
        код, отв = await _зови(fr.handle_day_ok, "POST", {"day": день, "aside": a, "collected": c, "as": "Фазз"})
        if код == 409 and отв.get("error") == "over_split":
            if C(a) + C(c) <= C(max(0, d["base"])):
                raise RuntimeError(f"подтверждение: выручки {d['base']} хватало на {a} и {c}, а отказ {отв}")
        elif код == 200 and C(a) + C(c) > C(max(0, d["base"])) + 1:
            raise RuntimeError(f"подтверждение: принято {a} и {c} при выручке {d['base']}")
        if отв.get("error") != "not_collected":
            # больше выручки не распределить, даже если на ЧП есть чем покрыть, — это проверено строкой выше
            await по_закону("подтверждение", код, отв, было,
                            (день, {"aside": a, "collected": c, "ok": True}, []) if отв.get("error") == "not_enough" else None)
        if код == 200:
            замороз[день] = (a, c)

    async def поле():
        день = r.choice(прошлые)
        f = r.choice(["handed_fact", "aside", "collected", "extra_rp", "pay", "ordered_fact"])
        v = r.choice([None, 0, 100, 2500, 9000, 33.33])
        было = await счета()
        код, отв = await _зови(fr.handle_day_set, "POST", {"day": день, "field": f, "value": v, "as": "Фазз"})
        if f not in ("handed_fact", "ordered_fact"):     # «Собрал по факту» говорит, как было, а не распоряжается
            await по_закону("поле дня", код, отв, было,
                            (день, *(({}, [f]) if v is None else ({f: v}, []))) if отв.get("error") == "not_enough" else None)
        if код == 200 and f in ("aside", "collected") and день in замороз:
            a, c = замороз[день]
            # снятое поле у подтверждённого дня возвращается к предложению — заморозки больше нет
            замороз.pop(день) if v is None else замороз.__setitem__(день, (v, c) if f == "aside" else (a, v))

    async def оплата():
        """Оплата Барракуде с источником недостающего: сервер либо пишет, либо
        отказывает 409 (на счету столько нет) — и force этого не снимает."""
        день = r.choice(прошлые)
        body = {"day": день, "pay": r.choice([None, 0, 500, 2500, 9000, 40000]), "src": r.choice(["", "np", "rp", "mix"]),
                "rp": r.choice([0, 100, 700, 5000]), "force": r.random() < 0.3, "as": "Фазз"}
        было = await счета()
        код, отв = await _зови(fr.handle_pay_b, "POST", body)
        if код not in (200, 400, 409):
            raise RuntimeError(f"оплата: код {код} {отв}")
        if код != 400:
            частью = body["src"] == "mix"
            await по_закону("оплата", код, отв, было, (день, {"pay": body["pay"], "pay_src": body["src"], **({"pay_rp": body["rp"]} if частью else {})},
                                                       [] if частью else ["pay_rp"]))
        if код == 200 and body["pay"] is not None and abs(C(отв["from_b"]) + C(отв["from_np"]) + C(отв["from_rp"]) - C(body["pay"])) > 1:
            raise RuntimeError(f"оплата: части не складываются {отв}")

    async def запись():
        book_ = r.choice(["rp", "np", "in", "rp"])
        body = {"day": r.choice(прошлые), "book": book_, "amount": r.choice([25, 192, 283, 1000, 12.5]),
                "comment": "фазз", "as": "Фазз"}
        крипта = None                                    # (что, карман, сколько крипты уйдёт, сотые)
        if book_ == "rp":
            if r.random() < 0.5:
                body.update(kind=r.choice(["salary", "advance"]), who="Худоба")
            else:
                body.update(photo=КАДР, thumb="")
            if r.random() < 0.35:                        # расход криптой — из кармана РП
                body["pay"] = "crypto"; крипта = ("расход криптой", "rp", C(body["amount"]))
        if book_ == "np":
            body["who"] = "владелец"
            if r.random() < 0.5:                         # забрали криптой — из кармана ЧП (там её немного: суммы мельче)
                body.update(pay="crypto", amount=r.choice([25, 50, 87.5, 150, 1000]))
                крипта = ("выплата из ЧП криптой", "np", C(body["amount"]))
        if book_ == "in" and r.random() < 0.5:           # вывод крипты в наличные; наша половина комиссии — тоже из кармана РП
            body["src"] = "crypto"
            наша = 0
            if r.random() < 0.5:
                body["fee_usdt"] = r.choice([1, 2, 4])
                наша = C(round(round(body["fee_usdt"] * crypto_book.rate(), 2) * crypto_book.FEE_OURS, 2))
            крипта = ("вывод крипты", "rp", C(body["amount"]) + наша)
        есть = await в_кармане(крипта[1], body["day"]) if крипта else 0
        было = await счета()
        if not крипта:
            body["force"] = r.random() < 0.3                 # у наличных не читается («Записать всё равно» осталось только у крипты)
        код, отв = await _зови(fr.handle_entry_add, "POST", body)
        if крипта:
            сверь_крипту(крипта[0], код, отв, крипта[2], есть, крипта[1])
        elif book_ != "in":
            сверь_наличные("расход из РП" if book_ == "rp" else "забрали из ЧП", код, отв, C(body["amount"]), было, book_, body["day"])
        if not крипта:
            await по_закону({"rp": "расход из РП", "np": "забрали из ЧП", "in": "приход в РП"}[book_], код, отв, было)
        if код == 200 and отв.get("id"):
            записи.append(отв["id"])

    async def перевод():
        """Перевод между счетами: сервер пишет, если на счету столько есть этим днём и каждым следующим, иначе 409;
        force этого не снимает."""
        откуда, куда = r.sample(["b", "rp", "np"], 2)
        body = {"day": r.choice(прошлые), "book": "mv", "amount": r.choice([25, 500, 2500, 9000]), "from": откуда, "to": куда,
                "comment": r.choice(["", "фазз"]), "force": r.random() < 0.3, "as": "Фазз"}
        было = await счета()
        код, отв = await _зови(fr.handle_entry_add, "POST", body)
        сверь_наличные("перевод", код, отв, C(body["amount"]), было, откуда, body["day"])
        await по_закону("перевод", код, отв, было)
        if код == 200 and отв.get("id"):
            записи.append(отв["id"])

    async def перевод_криптой():
        """Крипта на кошельке между карманами РП и ЧП: сервер пишет, если в кармане,
        откуда переводят, столько есть (этим днём и каждым следующим), иначе 409
        no_crypto — и force этого не снимает; с Барракудой — 400 bad_move."""
        откуда, куда = r.choice([("rp", "np"), ("rp", "np"), ("rp", "np"), ("np", "rp"), ("np", "rp"), ("b", "rp"), ("np", "b")])
        body = {"day": r.choice(прошлые), "book": "mv", "amount": r.choice([25, 87.5, 150, 320, 500, 2500]), "from": откуда, "to": куда,
                "pay": "crypto", "comment": r.choice(["", "фазз"]), "force": r.random() < 0.3, "as": "Фазз"}
        есть = await в_кармане(откуда, body["day"]) if "b" not in (откуда, куда) else 0
        код, отв = await _зови(fr.handle_entry_add, "POST", body)
        if "b" in (откуда, куда):
            if код != 400 or отв.get("error") != "bad_move":
                raise RuntimeError(f"перевод криптой с Барракудой: код {код} {отв}")
            return
        сверь_крипту("перевод криптой", код, отв, C(body["amount"]), есть, откуда)
        if код == 200 and отв.get("id"):
            записи.append(отв["id"]); крипто_переводы[отв["id"]] = (body["day"], C(body["amount"]), куда)

    async def убрать():
        if not записи:
            return
        eid = записи[r.randrange(len(записи))]
        # перевод криптой убирается, только пока крипта лежит в кармане, куда её перевели
        день, сумма, куда = крипто_переводы.get(eid) or ("", 0, "")
        есть = await в_кармане(куда, день) if куда else 0
        было, прежняя = await счета(), await db.fin_entry_get(eid)
        код, отв = await _зови(fr.handle_entry_del, "DELETE", {"id": eid, "as": "Фазз"})
        await по_закону("отмена", код, отв, было)
        if отв.get("error") == "spent":                      # приход или перевод, деньги которого уже ушли: и правда ушли
            await db.fin_entry_del(eid)
            плохо = ниже_нуля(было, await счета())
            await db.fin_entry_add(прежняя)
            if not плохо:
                raise RuntimeError(f"отмена: отказ {отв}, а деньги на счету лежали")
        if куда:
            КРИПТА[("отмена перевода криптой", код == 200)] = КРИПТА.get(("отмена перевода криптой", код == 200), 0) + 1
        if куда and ((код == 200) != (сумма <= есть) or (код != 200 and (код != 409 or отв.get("error") != "cr_spent"
                                                                      or отв.get("pocket") != куда))):
            raise RuntimeError(f"отмена перевода криптой: в кармане {куда} {есть / 100}, сумма {сумма / 100}, а код {код} {str(отв)[:200]}")
        if код == 200:
            записи.remove(eid); крипто_переводы.pop(eid, None)
        elif not куда and отв.get("error") not in ("spent", "cr_spent"):
            raise RuntimeError(f"отмена: код {код} {str(отв)[:200]}")

    async def норма():
        await _зови(fr.handle_month_set, "POST", {"month": МЕС, "field": "norm", "value": r.choice([None, 0, 500, 3900, 8900]), "as": "Фазз"})

    async def начало():
        await _зови(fr.handle_month_set, "POST", {"month": МЕС, "field": r.choice(["safe_b_open", "rp_open", "np_open", "debt_b_open"]),
                                                  "value": r.choice([None, 0, 5000, 30902, -22]), "as": "Фазз"})

    # норма РП+ дня: наличными в РП+ предлагается то, чего крипте дня до неё не хватило; бывает и без неё
    if r.random() < 0.75:
        await db.fin_month_set(МЕС, {"norm": r.choice([100, 300, 500, 3900])})
    # наличные на счетах на начало месяца — чтобы ходам было что переводить, тратить и чем платить
    await db.fin_month_set(МЕС, {"rp_open": r.choice([0, 1200, 5000, 9000]), "np_open": r.choice([0, 800, 3000, 9000]),
                                 "safe_b_open": r.choice([0, 2500, 9000])})
    # крипта на кошельке с первых дней месяца: несколько оплаченных криптой заказов —
    # чтобы ходам было что тратить, переводить в ЧП и забирать оттуда
    for _ in range(r.choice([0, 2, 4, 6])):
        n[0] += 1
        await db._db.orders.insert_one({"order_id": f"K{n[0]}", "timestamp": f"{r.choice(прошлые[:8])}T12:{n[0] % 60:02d}:00",
                                        "status": "delivered", "total": r.choice([400, 900, 1750.5, 3000]), "tip": 0,
                                        "office_id": "jvc", "payment_method": "crypto", "paid": True})
    ходы = [заказ] * 5 + [расход_водителя] * 2 + [подтвердить] * 3 + [поле] * 3 + [запись] * 4 \
        + [убрать, убрать, начало, норма, оплата, оплата, перевод, перевод, перевод_криптой, перевод_криптой, перевод_криптой]
    for шаг in range(шагов):
        ход = r.choice(ходы)
        try:
            await ход()
        except Exception as e:                           # noqa: BLE001
            return беда(метка, f"ход {ход.__name__} упал: {type(e).__name__}: {e}", шаг=шаг)
        book = await fr.build(МЕС)
        if _книга_ок(book, метка, f"{шаг}:{ход.__name__}") is not True:
            return
        # подтверждённая раскладка заморожена: новые заказы её не двигают
        for день, (a, c) in замороз.items():
            d = next(x for x in book["days"] if x["day"] == день)
            if d["ok"] and (abs(C(d["aside"]) - C(a)) > 1 or abs(C(d["collected"]) - C(c)) > 1):
                return беда(метка, "подтверждённая раскладка поплыла", шаг=шаг, день=день, было=(a, c), стало=(d["aside"], d["collected"]))
        if шаг % 6 == 5 or шаг == шагов - 1:
            снимки.append(json.loads(json.dumps({k: book[k] for k in ("days", "opening", "safe", "month")}, default=str)))
            # перенос: следующий месяц начинается с того, чем кончился этот
            nxt = await fr.build(СЛЕД, light=True)
            s, o = book["safe"], nxt["safe"]
            if (C(o["open_b"]), C(o["open_rp"]), C(o["open_np"])) != (C(s["b"]), C(s["rp"]), C(s["np"])):
                return беда(метка, "перенос на следующий месяц ≠ остатку этого", шаг=шаг,
                            конец=(s["b"], s["rp"], s["np"]), начало=(o["open_b"], o["open_rp"], o["open_np"]))
            # крипта: в следующий месяц переезжают карманы — и только они: «крипты сверх нормы» в открытии нет
            if (C(o["open_rp_cr"]), C(o["open_np_cr"])) != (C(s["rp_cr"]), C(s["np_cr"])) or "cr_carry_open" in nxt["opening"]:
                return беда(метка, "крипта на начало следующего месяца ≠ концу этого", шаг=шаг,
                            конец=(s["rp_cr"], s["np_cr"]), начало=(o["open_rp_cr"], o["open_np_cr"]), открытие=sorted(nxt["opening"]))
    return снимки


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--core", type=int, default=20000); ap.add_argument("--screen", type=int, default=2000)
    ap.add_argument("--server", type=int, default=12); ap.add_argument("--steps", type=int, default=30)
    ap.add_argument("--seed", type=int, default=20261001); ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    if a.quick:
        a.core, a.screen, a.server, a.steps = 1500, 300, 2, 12
    r = random.Random(a.seed)
    books = []
    for i in range(a.core):
        days, op = месяц(r)
        b = проверить_ядро(days, op, f"ядро seed={a.seed} #{i}")
        свойства(r, days, op, f"ядро seed={a.seed} #{i}")
        if b and len(books) < a.screen:
            books.append(для_экрана(b, days, op))
        if len(БЕДЫ) >= 10:
            break
    print(f"ядро: {a.core} месяцев против второй модели — бед {len(БЕДЫ)}")
    плохо, всего = экран(books)
    print(f"экран (отчёт ДДС за день и за месяц, Барракуда): {len(books)} месяцев — расхождений {всего}")
    for x in плохо[:8]:
        print("   ", x)
    было = len(БЕДЫ)
    серверные = []
    for k in range(a.server):
        снимки = asyncio.run(сервер(a.seed + k, a.steps))
        серверные += снимки or []
    print(f"сервер целиком: {a.server} прогонов по {a.steps} ходов — бед {len(БЕДЫ) - было}")
    плохо2, всего2 = экран(серверные) if серверные else ([], 0)
    print(f"экран на книгах сервера: {len(серверные)} снимков — расхождений {всего2}")
    for x in плохо2[:8]:
        print("   ", x)
    for где, что, ctx in БЕДЫ[:12]:
        print(f"\nБЕДА [{где}] {что}")
        for k, v in ctx.items():
            print(f"    {k}: {str(v)[:400]}")
    чисто = not БЕДЫ and not всего and not всего2
    print("\nИТОГ:", "всё сошлось" if чисто else "ЕСТЬ РАСХОЖДЕНИЯ")
    return 0 if чисто else 1


if __name__ == "__main__":
    sys.exit(main())
