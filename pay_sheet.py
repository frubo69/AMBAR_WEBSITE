"""Из чего сложилась зарплата — расклад человека за месяц строками. Чистая
математика: без базы и без сети.

Владелец, 1 янв 2027: «в зарплатной ведомости есть информация о том, какие у
человека были начисления и списания… а когда он заходит в РП минус — там не
видно, из чего собственно сложилась та сумма, которую он выплачивает». Пакет
AMBAR-SALARY-DETAILS: нажал на человека в «РП−» → «Зарплаты» — страница
«Зарплата»: начислено, удержано, выплачено, итог.

Суммы здесь не считаются заново: человек месяца уже посчитан
(finance_pay.person_month), расклад только раскладывает его числа по строкам.
Правило одно: строки в сумме равны числу в шапке, до дирхама. Копейки
округления берёт на себя «Оклад».

Что с человеком (state):
  due  — «К выплате»: ещё не платили;
  part — «Осталось»: выплачена часть — или всё, а после выплаты начислили ещё;
  paid — «Выплачено»: рассчитались.

Снимок (snap). Вместе с выплатой — в той же записи расхода фонда, одной
вставкой — ложится расклад на этот миг: строки с подписями, курс, дни, части
выплаты. Закрытая выплата дальше показывается по нему: сменили оклад, сумму
штрафа или курс доллара — закрытое не двинется, разница встанет отдельной
строкой в «После выплаты» (after). Что было до закрытия, а что после, видно по
самому снимку, а не по датам: штраф и выплата бывают одним днём.

Снимок живёт, пока на месте все выплаты, из которых он сложен (closing).
Отменили любую — закрытого расчёта больше нет, и месяц снова считается
сегодняшними строками.

Выплаты, записанные до снимков. Их состав не запоминали, поэтому показываем
только то, что сходится: строки, записанные до выплаты, в сумме равны
выплаченному — это они и есть. Не равны — остаются сумма и дни выплаты
(full = False), без догадок и без строки «чтобы сошлось».
"""
from __future__ import annotations

import math
from datetime import datetime, timezone

from finance_calc import _n, _i
from finance_pay import penalty_view

V = 1                                              # версия снимка: сменится состав полей — сменится и она
MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября",
          "ноября", "декабря")
# Что начислено; остальные виды строк — удержания
EARNED = ("salary", "bonus_month", "bonus", "tenure", "over")
REVIEW = ("fine", "hold", "writeoff")              # что пересматривают со страницы «Зарплата»
TITLE = {"salary": "Оклад", "bonus_month": "Премия за месяц", "bonus": "Премия", "tenure": "Премия за стаж",
         "over": "Переплата", "fine": "Штраф", "hold": "Удержание", "writeoff": "Удержание", "advance": "Аванс",
         "loan": "Долг", "nopay": "Без выплаты"}
# Строка была в закрытом расчёте, а теперь её нет: сняли или убрали уже после выплаты
GONE = {"fine": "Амнистия", "hold": "Удержание отменено", "writeoff": "Удержание снято", "advance": "Аванс убран",
        "loan": "Долг убран", "bonus": "Премия убрана", "tenure": "Премия убрана", "bonus_month": "Премия убрана",
        "nopay": "С выплатой"}
TENURE = "Премия за стаж"


class Mismatch(ValueError):
    """Строки не сходятся с числом человека больше, чем на округление: расклад показывать нельзя."""


def whole(v) -> int:
    """Целые дирхамы так же, как округляет страница (Math.round): половина — вверх."""
    return math.floor(round(_n(v), 2) + 0.5)


def num(v) -> str:
    """«4 500», «−429» — в подписи."""
    n = whole(v)
    return ("−" if n < 0 else "") + f"{abs(n):,}".replace(",", " ")


def dec(v) -> str:
    """Число как есть, до сотых: «3,67», «2 500», «62,5»."""
    s = f"{_n(v):,.2f}".replace(",", " ").replace(".", ",")
    return s.rstrip("0").rstrip(",")


def day_t(day: str, month: str = "") -> str:
    """«9 декабря»; год — только когда без него непонятно: день старше месяца на экране на год и больше."""
    day = str(day or "")[:10]
    if len(day) != 10:
        return ""
    far = month and (int(month[:4]) - int(day[:4])) * 12 + int(month[5:7]) - int(day[5:7]) >= 12
    return f"{int(day[8:])} {MONTHS[int(day[5:7]) - 1]}" + (f" {day[:4]}" if far else "")


def days_t(row: dict) -> tuple:
    """Дни неполного месяца словами ведомости: («17 из 31 дн», «с 15 декабря»). Весь месяц — пусто.
    Ставка в день считается по сменам — у неё доли месяца нет."""
    if row.get("unit") == "day" or not row.get("work_set") or row["work_days"] >= row["month_days"]:
        return "", ""
    spans, when = row.get("work_spans") or [], ""
    if len(spans) == 1:
        a, b = spans[0]
        first, last = a.endswith("-01"), int(b[8:10]) == row["month_days"]
        when = (f"с {day_t(a)}" if last and not first else f"до {day_t(b)}" if first and not last
                else f"{int(a[8:10])} – {day_t(b)}" if not first else "")
    return f"{row['work_days']} из {row['month_days']} дн", when


# ── строки ───────────────────────────────────────────────────────────────────
def key(iid) -> str:
    """Ключ строки — id записи. У удержания по списанию id кончается местом в раскладке (writeoff_holds) и
    сдвигается, когда долю сняли с соседа; ключ — само списание: доля у человека в нём одна."""
    s = str(iid or "")
    return s.rsplit(":", 1)[0] if s.startswith("wo:") else s


def index(items: list, name: str) -> dict:
    """Записи человека — штрафы, удержания, авансы, долги, премии, и отменённые тоже — по ключу строки."""
    return {key(i.get("_id")): i for i in items if i.get("name") == name}


def _join(*parts) -> str:
    return " · ".join(str(p) for p in parts if p)


def _salary(row: dict) -> dict:
    """Строка «Оклад»: сумма точная, до «без выплаты»; подпись и то, из чего её формула (conv) — ставка и
    курс, дни и ставка, доля месяца. Полный оклад в дирхамах расшифровывать нечего."""
    rate, cur, when, usd = row.get("rate"), row.get("cur"), days_t(row), row["usd"]
    line = dict(k="salary", id="salary", t=TITLE["salary"], sub="", day="",
                x=None if rate is None else row["calc"]["accrued"])
    if rate is None:
        return line
    if row.get("unit") == "day":
        line["sub"] = f"{dec(row['days'])} дн × {dec(rate)}" + (f" $ × {dec(usd)}" if cur == "USD" else "")
        if cur != "USD":
            line["conv"] = dict(daily=rate, count=row["days"])
    elif cur == "USD":
        line["sub"] = _join(f"{dec(rate)} $ × {dec(usd)}", *when)
        line["conv"] = dict(usd=rate, fx=usd, days=when[0], when=when[1])
    elif when[0]:
        line["sub"] = _join(dec(rate), *when)
        line["conv"] = dict(monthly=rate, days=when[0], when=when[1])
    return line


def _item(r: dict, raw: dict, month: str) -> dict:
    """Строка записи: штраф, удержание, аванс, долг, премия — доля этого месяца."""
    k = "writeoff" if raw.get("src") == "writeoff" else str(r.get("kind"))
    why, note = str(r.get("reason") or ""), str(r.get("note") or "")
    if k == "bonus" and (raw.get("tenure") or (why or note).startswith(TENURE)):
        # «Премия за стаж · 6 месяцев» — название строки и сколько наработал (tenure.pay_item)
        k = "tenure"
        why, note = [t[len(TENURE):].lstrip(" ·") if t.startswith(TENURE) else t for t in (why, note)]
    due, amount = _n(r.get("due")), _n(r.get("amount"))
    part = f"{num(due)} из {num(amount)}" if due < amount else ""
    line = dict(k=k, id=key(r.get("id")), t=TITLE.get(k, str(r.get("t") or "")), day=str(r.get("day") or "")[:10],
                sub=_join(why, "зарплата наперёд" if r.get("mode") == "ahead" else "", note,
                          day_t(r.get("day"), month), part),
                x=_i(due if k in EARNED else -due),
                # вся запись, её шаг и сколько уже снято прошлыми месяцами
                full=_i(amount), per=_i(_n(r.get("per_month"))), taken=_i(amount - _n(r.get("before"))))
    if raw.get("wid"):
        line["wid"] = str(raw["wid"])
    return line


def lines(row: dict, raws: dict, month: str) -> list:
    """Строки человека сейчас, по порядку: оклад, премии, удержания от старых к новым, «без выплаты».
    x — точная сумма со знаком; целые дирхамы (v) ставит _round."""
    out = [_salary(row)]
    if row["calc"]["bonus"]:
        share = days_t(row)[0]
        out.append(dict(k="bonus_month", id="bonus_month", t=TITLE["bonus_month"], day="", x=row["calc"]["bonus"],
                        sub=_join(num(row["bonus_month"]), share) if share else ""))
    items = []
    for r in row.get("items") or []:
        if _n(r.get("due")):
            raw = raws.get(key(r.get("id"))) or {}
            items.append((_item(r, raw, month), _ts(raw or r)))
    items.sort(key=lambda p: (p[0]["day"], p[1]))
    out += [p for p, _ in items if p["k"] in EARNED] + [p for p, _ in items if p["k"] not in EARNED]
    if _n(row.get("nopay_off")):
        gone = next((w["to"] for w in reversed(row.get("work") or []) if w.get("nopay")), "")
        out.append(dict(k="nopay", id="nopay", t=TITLE["nopay"], day=gone, x=_i(-_n(row["nopay_off"])),
                        sub=f"уехал {day_t(gone, month)}" if gone else ""))
    return out


def _v(x) -> int:
    return whole(x) if x >= 0 else -whole(-x)


def _round(rows: list, total: int | None = None) -> list:
    """Целые дирхамы строкам; задан total — в сумме ровно он. Дирхам-другой разницы (округление) берёт
    «Оклад», а нет его — самая крупная строка. Разница больше округления — Mismatch: сочинять строку
    «чтобы сошлось» нельзя. «Не задан» остаётся без числа."""
    out = [dict(r, v=None if r["x"] is None else _v(r["x"])) for r in rows]
    diff = 0 if total is None else total - sum(r["v"] or 0 for r in out)
    if diff:
        named = [r for r in out if r["v"] is not None]
        who = next((r for r in named if r["k"] == "salary"), None) or max(named, key=lambda r: abs(r["v"]), default=None)
        if who is None or abs(diff) > 2 + len(named) / 2:
            raise Mismatch(f"{sum(r['v'] or 0 for r in out)} вместо {total}")
        who["v"] += diff
    return out


# ── выплаты и снимок ─────────────────────────────────────────────────────────
def _ts(e: dict) -> str:
    """Когда записали — строкой, которую можно сравнивать: в записи лежит datetime, в строке книги он уже
    str(), у списания бывает текст с «T». Времени нет — остаётся сам день."""
    at = e.get("at")
    if isinstance(at, datetime):
        at = (at.astimezone(timezone.utc) if at.tzinfo else at).replace(tzinfo=None).isoformat(" ")
    return (str(at or "").replace("T", " ").split("+")[0].rstrip("Z") or str(e.get("day") or ""))[:26]


def _pays(row: dict) -> list:
    """Выплаты месяца по порядку дней — как их видит и отменяет список (fbSalLast)."""
    return sorted(row.get("payouts") or [], key=lambda e: (str(e.get("day") or ""), _ts(e)))


def closing(payouts: list, snaps: dict, month: str) -> dict | None:
    """Снимок, которым закрыт месяц: самый поздний закрывающий, у которого на месте все его выплаты с теми
    же суммами. Такого нет — None: расчёт открыт (или выплату записали до снимков)."""
    have = {str(e.get("id")): _n(e.get("amount")) for e in payouts}
    for e in sorted(payouts, key=_ts, reverse=True):
        s = snaps.get(str(e.get("id")))
        if isinstance(s, dict) and s.get("v") == V and s.get("month") == month and s.get("closed") and s.get("parts") \
                and all(abs(have.get(str(p.get("id")), -1.0) - _n(p.get("amount"))) < 0.005 for p in s["parts"]):
            return s
    return None


def snap(row: dict, raws: dict, month: str, entry: dict) -> dict:
    """Снимок расчёта для выплаты entry — той, что сейчас ляжет в книгу. row — человек месяца ДО неё.

    closed — этой выплатой рассчитались. Выплатили больше, чем причиталось, — строка «Переплата»: это не
    подгонка, обе суммы в этот миг известны."""
    parts = [dict(id=str(e.get("id")), day=e.get("day") or "", amount=_i(_n(e.get("amount"))), pay=e.get("pay") or "")
             for e in _pays(row)]
    parts.append(dict(id=str(entry.get("_id")), day=entry.get("day") or "", amount=_i(_n(entry.get("amount"))),
                      pay=entry.get("pay") or ""))
    paid, due = sum(_n(p["amount"]) for p in parts), _n(row["to_pay"])
    # Оклад не задан — рассчитаться не по чему: впишут оклад, и станет видно, сколько осталось
    closed = row.get("rate") is not None and whole(due - paid) <= 0
    over = whole(paid) - whole(due) if closed and whole(due - paid) < 0 else 0
    rows = _round(lines(row, raws, month), whole(paid) - over if closed else whole(due))
    if over:
        rows.insert(sum(1 for r in rows if r["k"] in EARNED),
                    dict(k="over", id="over", t=TITLE["over"], sub="", day="", x=_i(paid - due), v=over))
    return dict(v=V, name=row.get("name") or "", title=row.get("title") or "", month=month, usd=row["usd"],
                rate=row.get("rate"), cur=row.get("cur"), unit=row.get("unit"), days=row.get("days"),
                work_days=row.get("work_days"), month_days=row.get("month_days"), work_spans=row.get("work_spans") or [],
                lines=rows, to_pay=_i(due), paid=_i(paid), left=_i(due - paid), parts=parts, closed=closed)


def _after(now: list, then: list, raws: dict, month: str) -> list:
    """Что изменилось после закрытия: новые записи — как есть (new), снятые и исправленные — разницей.
    Сумма этих строк — ровно то, на сколько сегодняшний расчёт разошёлся с закрытым."""
    was, out = {r["id"]: r for r in then if r["k"] != "over"}, []
    for r in now:
        old = was.pop(r["id"], None)
        if old is None:
            if r["x"] is not None:
                out.append(dict(r, new=True))
            continue
        d = _n(r["x"]) - _n(old["x"])
        if abs(d) >= 0.005:
            # «было» — то же целое число, что стоит этой строкой в закрытом расчёте
            out.append(dict(r, x=_i(d), sub=_join(r["sub"], f"было {num(abs(_n(old['x'] if old.get('v') is None else old['v'])))}")))
    for old in was.values():
        if not _n(old["x"]):
            continue
        raw = raws.get(old["id"]) or {}
        gone = str(raw.get("cancelled_at") or "")[:10]
        # день у снятой строки — день, когда сняли; записи больше нет (аванс убрали, долю списания сняли) —
        # остаётся прежняя подпись
        out.append(dict(k=old["k"], id=old["id"], t=GONE.get(old["k"], old["t"]), day=gone or old["day"],
                        sub=_join(raw.get("reason"), raw.get("note"), day_t(gone, month)) if gone else old["sub"],
                        x=_i(-_n(old["x"]))))
    out.sort(key=lambda r: (r["day"] or "", r["id"]))
    return out


# ── страница ─────────────────────────────────────────────────────────────────
def build(row: dict, raws: dict, snaps: dict, month: str) -> dict:
    """Расклад человека для «РП−» → «Зарплаты»: и строке списка, и странице «Зарплата» — из одного места.

    row — человек месяца (finance_pay.person_month), raws — его записи (index), snaps — снимки выплат
    (id выплаты → снимок).

    head — число строки и страницы; None — оклад не задан и считать нечего. earned и withheld — блоки,
    paid — выплаты, after — что появилось после закрытия. rec у строки — запись для страницы пересмотра:
    есть только у того, что ещё можно пересмотреть. full=False — старая выплата: её состав не сохранён и по
    книге не сходится — строк нет, сумма и дни есть."""
    pays, paid, left = _pays(row), _n(row["paid"]), whole(row["left"])
    now = lines(row, raws, month)
    # locked — расчёт закрыт: его строки не меняются и не пересматриваются; frozen — они взяты из снимка
    base, after, state, locked, frozen, full = now, [], "due", False, False, True
    if pays:
        last, s, state = max(pays, key=_ts), closing(pays, snaps, month), "part"
        mute = not isinstance(snaps.get(str(last.get("id"))), dict)            # у последней выплаты снимка нет
        covers = bool(s) and {str(p["id"]) for p in s["parts"]} == {str(e.get("id")) for e in pays}
        fresh = _after(now, s["lines"], raws, month) if s else []
        if s and (covers or left >= 0 or fresh and not mute):
            locked = True
            if left == 0 and not covers:
                state = "paid"                     # доплатили после закрытия и рассчитались — всё одним расчётом
            else:
                state = "paid" if covers and left <= 0 else "part"
                # осталось доплатить — «Переплата» закрытого расчёта уже зачтена в остатке
                base, frozen = [r for r in s["lines"] if state == "paid" or r["k"] != "over"], True
                after = fresh
        elif left == 0:
            state, locked = "paid", True           # рассчитались ровно — в том числе уехал «без выплаты»
        elif row.get("rate") is None or mute or s:
            # Последнюю выплату записали до снимков (или без оклада, или сверх закрытого расчёта): что в неё
            # вошло, а что появилось позже, — по порядку записи
            t = _ts(last)
            late = [r for r in now if r["id"] in raws and _ts(raws[r["id"]]) > t]
            old = [r for r in now if r not in late]
            diff = paid - sum(_n(r["x"]) for r in old)
            exact = abs(diff) < 0.5
            if diff > -0.5 and (left <= 0 or exact):        # за ним тогда ничего не оставалось — рассчитались
                state, locked, full = "paid" if left <= 0 else "part", True, exact
                base, after = old if exact else [], [dict(r, new=True) for r in late]
    sent = whole(paid)
    parts = [dict(id=str(e.get("id")), day=e.get("day") or "", v=_v(_n(e.get("amount")))) for e in pays]
    if parts:
        parts[-1]["v"] += sent - sum(p["v"] for p in parts)        # копейки — последней выплате
    head = sent if state == "paid" else left
    if state == "due" and row.get("rate") is None and len(now) == 1:
        head = None
    if frozen and state == "paid" and sum(r["v"] or 0 for r in base) != sent:
        raise Mismatch(f"снимок: {sum(r['v'] or 0 for r in base)} вместо {sent}")
    if not frozen and base:
        base = _round(base, sent if locked else (head or 0) + sent)
    # Закрыто и осталось доплатить — остаток из того, что появилось после; рассчитались — сумма его не ждёт
    after = [r for r in _round(after, head - sum(r["v"] or 0 for r in base) + sent if locked and state == "part" else None) if r["v"]]

    def show(r: dict, mine: bool) -> dict:
        out = {k: v for k, v in r.items() if k not in ("x", "new")}
        if mine and r["k"] in REVIEW and r["id"] in raws:
            out["rec"] = penalty_view(raws[r["id"]], month)
        return out
    base = [show(r, not locked) for r in base]
    return dict(state=state, head=head, day=(pays[-1].get("day") or "") if pays else "", full=full,
                share=days_t(row)[0], earned=[r for r in base if r["k"] in EARNED],
                withheld=[r for r in base if r["k"] not in EARNED], paid=parts,
                after=[show(r, bool(r.get("new"))) for r in after])


def bare(row: dict) -> dict:
    """Расклад без строк — когда их не собрать (Mismatch): число и выплаты книги остаются."""
    pays, left, paid = _pays(row), whole(row["left"]), _n(row["paid"])
    state = "due" if not pays else "paid" if left <= 0 else "part"
    return dict(state=state, head=whole(paid) if state == "paid" else left, full=False, share=days_t(row)[0],
                day=(pays[-1].get("day") or "") if pays else "", earned=[], withheld=[], after=[],
                paid=[dict(id=str(e.get("id")), day=e.get("day") or "", v=_v(_n(e.get("amount")))) for e in pays])


def open_rec(sheet: dict, iid: str) -> bool:
    """Можно ли ещё пересмотреть запись со страницы «Зарплата»: расчёт не закрыт или запись появилась после."""
    return any(key((r.get("rec") or {}).get("id")) == key(iid)
               for r in (sheet.get("withheld") or []) + (sheet.get("after") or []) if r.get("rec"))
