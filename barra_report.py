"""Отчёт Барракуды: что в нём написано и сходится ли он с нашим долгом.

Владелец, 27 дек 2026: «сделай на самой плашке долг сверху… возможность загружать
этот отчет документом. И по нему сравнивай его… если долг совпадает, значит
совпадает. Если нет, крестик, галочка, типа согласовать такой расход, какой в
документе по отчету или нет».

Их лист (числа здесь выдуманы): слева счета, справа — сами по себе — оплаты; дата
стоит у первого счёта дня, остаток на конец — сбоку, в строке остатка на начало.

    Month : October 2026
    `          | Bill No | Amount    | Date       | Payment       | Total
    01/10/2026 | balance | 50,000.00 |            |               |       | Balance | 51930.50
    02/10/2026 | 101     | 1,250.00  | 02/10/2026 | Cash Payment  | 1000
               | 102     | 1,980.50  | 07-Oct     | Sales Return  | 300

parse(raw, today)  — файл → отчёт; чего прочитать нельзя — doc_cells.Bad(code).
compare(…)         — отчёт против нашей книги: разница, из чего она, и что станет
                     с книгой, если отчёт согласовать.

Согласовать — принять их счета закупкой дня вместо заявки в наших ценах, а всё
остальное расхождение (остаток на начало, оплаты, возвраты) — одной поправкой долга
на день отчёта. Долг становится как в отчёте; счетов сейфа это не трогает.

Чистый код: ни базы, ни сети.
"""
from __future__ import annotations

import calendar
import hashlib
import json
import re
from datetime import date, datetime, timedelta

from doc_cells import Bad, sheets

MAX_BYTES = 750_000        # наш адрес пропускает запрос до 1 МБ (nginx), а файл едет в нём base64 — на треть больше

_MON = {k: i // 2 % 12 + 1 for i, k in enumerate(
    "jan янв feb фев mar мар apr апр may мая jun июн jul июл aug авг sep сен oct окт nov ноя dec дек".split())}
_MON["май"] = 5

BILL = re.compile(r"\b(bill|invoice|inv|voucher|vch|ref|doc)\b|сч[её]т|накладн", re.I)
AMOUNT = re.compile(r"amount|value|debit|total|\bsum\b|сумма", re.I)
DATE = re.compile(r"date|дата", re.I)
KIND = re.compile(r"payment|mode|type|particular|descr|detail|оплат|вид", re.I)
PAID = re.compile(r"total|amount|paid|credit|received|\bsum\b|сумма|итог", re.I)
OPEN = re.compile(r"\bbal|open|b\s*/\s*f|brought|previous|остат|сальдо", re.I)
CLOSE = re.compile(r"^\W*(closing|current|net|total|final|grand)?\s*(balance|outstanding|amount due|due|остаток|долг|сальдо)\b", re.I)
SUM = re.compile(r"\btotal\b|итого|всего", re.I)
BACK = re.compile(r"return|credit note|возврат", re.I)


# ── Числа и даты ────────────────────────────────────────────────────────
def _num(v):
    """61,250.00 · 48300 · 1,61,250.00 (так группируют в Индии) · 1.250,50 · (500)."""
    if isinstance(v, float):
        return v
    if not isinstance(v, str):
        return None
    s = re.sub(r"(?i)\baed\b|\bdhs?\b\.?|[\s']", "", v)
    neg = (s[:1] == "(" and s[-1:] == ")") or s[:1] in "-−–" or s[-1:] in "-−–" if s else False
    s = s.strip("()-−–+")
    if re.fullmatch(r"\d+(\.\d+)?|\d{1,3}(,\d{2,3})*,\d{3}(\.\d+)?", s):
        x = float(s.replace(",", ""))
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?|\d+,\d{1,2}", s):
        x = float(s.replace(".", "").replace(",", "."))
    else:
        return None
    return -x if neg else x


def _ok(y, m, d) -> bool:
    return 1 <= m <= 12 and 1 <= d <= calendar.monthrange(y or 2028, m)[1] and (not y or 2000 < y < 2100)


def _date(v) -> list:
    """Как можно прочесть дату: [(год или 0, месяц, день), …], первым — как написано
    (день/месяц). Второе — день и месяц местами: лист, который открывали в Excel с
    американскими датами, хранит 2 октября как 10 февраля."""
    if isinstance(v, datetime):
        a, b, y = v.day, v.month, v.year
    elif isinstance(v, str):
        s = v.strip()
        if m := re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ].*)?", s):
            y, b, a = map(int, m.groups())
        elif m := re.fullmatch(r"(\d{1,2})([/.\-])(\d{1,2})\2(\d{4}|\d{2})(?:\s+\d.*)?", s):
            a, b, y = int(m.group(1)), int(m.group(3)), int(m.group(4))
            y += 2000 if y < 100 else 0
        else:
            m = re.fullmatch(r"(\d{1,2})[\s\-./]*([^\W\d_]{3,})\.?[\s\-./,']*(\d{4}|\d{2})?", s)
            if m:
                a, name, y = m.groups()
            elif m := re.fullmatch(r"([^\W\d_]{3,})\.?[\s\-./]*(\d{1,2})(?:st|nd|rd|th)?(?:[\s\-./,']+(\d{4}))?", s):
                name, a, y = m.groups()
            else:
                return []
            b, y = _MON.get(name[:3].lower()), int(y or 0)
            y += 2000 if 0 < y < 100 else 0
            return [(y, b, int(a))] if b and _ok(y, b, int(a)) else []
    else:
        return []
    out = [(y, b, a)] + ([(y, a, b)] if a != b else [])
    return [x for x in out if _ok(*x)]


def _title(rows, name: str):
    """Месяц отчёта из ближайшей над таблицей шапки («Month : October 2026») или из
    имени листа."""
    for v in [c.v for r in reversed(rows) if len(r) < 4 for c in r] + [name]:
        if isinstance(v, datetime):
            return v.year, v.month
        m = re.search(r"([^\W\d_]{3,})\.?[\s,\-/']*(\d{4}|\d{2})\b", str(v))
        if m and _MON.get(m.group(1)[:3].lower()):
            y = int(m.group(2))
            return (y + 2000 if y < 100 else y), _MON[m.group(1)[:3].lower()]
    return None


def _calendar(found: list, title, today: str):
    """Даты отчёта → дни. found — прочтения каждой даты (_date). Месяц отчёта — тот,
    в который ложится больше всего дат; дата, что туда не попала, но попадает, если
    поменять местами день и месяц, — переставлена."""
    now = date.fromisoformat(today)
    months = {(y, m) for x in found for y, m, _d in x if y} | ({title} if title else set())
    if not found or not months:
        return None

    def score(M):
        s = 0.0
        for x in found:
            y, m, _d = x[0]
            s += 1.0 if (y or M[0], m) == M else 0.9 if any((a, b) == M for a, b, _c in x[1:]) else 0.0
        first = date(M[0], M[1], 1)
        if first > now:
            s -= 1000
        elif (now - first).days > 105:
            s -= 0.5
        return s + (0.15 if M == title else 0.0), M
    M = max(months, key=score)
    # Месяц, в котором есть и другие числа, — настоящий: в переставленном число
    # у всех одно (номер месяца отчёта).
    real = {(y, m) for x in found for y, m, d in x[:1] if d != M[1]}

    def day(x):
        y, m, d = x[0]
        if (y or M[0], m) != M and (y, m) not in real:
            for a, b, c in x[1:]:
                if (a, b) == M:
                    y, m, d = a, b, c
                    break
        y = y or M[0]
        while _ok(y, m, d) and date(y, m, d) > now + timedelta(days=1) and _ok(y - 1, m, d):
            y -= 1                                 # год не тот: «28-Dec» в январском отчёте
        return min(date(y, m, min(d, calendar.monthrange(y, m)[1])), now).isoformat()
    return day


# ── Лист → отчёт ────────────────────────────────────────────────────────
def _mid(c) -> float:
    return (c.x0 + c.x1) / 2


def _head(row):
    """Строка заголовков → середины колонок."""
    cells = [c for c in row if isinstance(c.v, str) and len(c.v) < 30]
    for i, b in enumerate(cells):
        if not BILL.search(b.v):
            continue
        amt = next((c for c in cells[i + 1:] if AMOUNT.search(c.v)), None)
        if amt is None:
            continue
        rest = [c for c in cells if c.x0 > amt.x0]
        when = next((c for c in rest if DATE.search(c.v)), None)
        kind = next((c for c in rest if c is not when and KIND.search(c.v) and not PAID.search(c.v)), None)
        paid = next((c for c in rest if c not in (when, kind) and PAID.search(c.v)), None) or kind
        left = next((c for c in rest if c not in (when, kind, paid) and CLOSE.search(c.v)), None)
        return {k: _mid(c) for k, c in (("bill", b), ("amt", amt), ("kind", kind), ("paid", paid), ("left", left)) if c is not None}
    return None


def _near(cells, cols, names):
    """Ячейки → колонки: каждой ячейке ближайшая, каждой колонке — ближайшая из своих."""
    best: dict = {}
    for c, v in cells:
        k = min((n for n in names if n in cols), key=lambda n: abs(_mid(c) - cols[n]), default=None)
        if k is not None and (k not in best or abs(_mid(c) - cols[k]) < best[k][0]):
            best[k] = (abs(_mid(c) - cols[k]), v)
    return {k: v for k, (_d, v) in best.items()}


def _block(rows, cols, title, today: str):
    """Строки под одним заголовком → отчёт (или None: счетов и остатка здесь нет)."""
    opening = closing = None
    bills, pays, first = [], [], []
    cur_b = cur_p = None
    far = max(cols.values())
    pitch = far - sorted(cols.values())[-2]
    for at, row in enumerate(rows):
        row = list(row)
        # «Balance | 48300.00» сбоку от оплат: число — справа от слова или под ним
        for i, c in enumerate(row):
            if isinstance(c.v, str) and _mid(c) > cols["amt"] and CLOSE.search(c.v):
                n = next((x for x in row[i + 1:] if _num(x.v) is not None and not _date(x.v)), None)
                under = None if n else next((x for r in rows[at + 1:at + 3] for x in r if _num(x.v) is not None
                                             and abs(_mid(x) - _mid(c)) < pitch / 2 and _mid(x) > far), None)
                if n or under:
                    closing = _num((n or under).v)
                    row = [x for x in row if x is not c and x is not n]
                    break
        dates = [(c, _date(c.v)) for c in row]
        dl = next((d for c, d in dates if d and _mid(c) < cols["amt"]), None)
        dr = next((d for c, d in dates if d and _mid(c) > cols["amt"]), None)
        rest = [c for c, d in dates if not d]
        nums = _near([(c, _num(c.v)) for c in rest if _num(c.v) is not None and _mid(c) < far + pitch * .75], cols, ("bill", "amt", "paid", "left"))
        text = _near([(c, c.v) for c in rest if _num(c.v) is None and isinstance(c.v, str)], cols, ("bill", "kind"))
        if "left" in nums:
            closing = nums["left"]                 # колонка остатка: верен последний
        cur_b, cur_p = dl or cur_b, dr or cur_p
        a, t = nums.get("amt"), text.get("bill")
        if a is not None:
            if t and OPEN.search(t):
                if opening is None and not bills:
                    opening, first = a, dl or []
                else:
                    closing = a
            elif t and SUM.search(t) or (t is None and "bill" not in nums and dl is None and bills
                                         and abs(a - sum(b["sum"] for b in bills)) < 1):
                pass                               # строка итога, а не счёт
            else:
                bills.append({"when": cur_b, "no": str(t or "" if nums.get("bill") is None else int(nums["bill"])), "sum": a})
        p, k = nums.get("paid"), text.get("kind") or ""
        if p is not None and p != 0:
            if SUM.search(k) or (not k and dr is None and pays and abs(p - sum(x["sum"] for x in pays)) < 1):
                pass
            elif CLOSE.search(k):
                closing = p
            else:
                pays.append({"when": cur_p or cur_b, "kind": "ret" if BACK.search(k) else "pay", "name": k, "sum": p})
    if not bills and not pays and opening is None:
        return None
    if opening is None and closing is None:
        raise Bad("no_balance")
    if pays and all(p["sum"] < 0 for p in pays):   # оплаты записаны со знаком минус
        for p in pays:
            p["sum"] = -p["sum"]
    moved = sum(b["sum"] for b in bills) - sum(p["sum"] for p in pays)
    if opening is None:
        opening = closing - moved
    calc = round(opening + moved, 2)
    day = _calendar([x["when"] for x in bills + pays if x["when"]] + ([first] if first else []), title, today)
    if day is None:
        raise Bad("no_rows")
    known = [day(x["when"]) for x in bills + pays if x["when"]] or [day(first)]
    for x in bills + pays:
        x["day"] = day(x.pop("when")) if x["when"] else min(known)
        x["sum"] = round(x["sum"], 2)
    start = day(first) if first else min(known)
    d = date.fromisoformat(start)
    if start not in known and (d + timedelta(days=1)).day == 1:
        start = (d + timedelta(days=1)).isoformat()     # остаток «на 30/11» — это на утро 1 декабря
    return {"first": start, "day": max(known), "opening": round(opening, 2),
            "balance": calc if closing is None else round(closing, 2), "calc": calc,
            "bills": sorted(bills, key=lambda x: x["day"]), "pays": sorted(pays, key=lambda x: x["day"])}


def parse(raw: bytes, today: str) -> dict:
    """Документ → отчёт: {first, day, opening, balance, calc, bills, pays, digest}.
       first / day — с какого дня и на какой; calc — остаток, сложенный из строк.
    В книге с листом на каждый месяц берётся последний отчёт."""
    found, why = [], "no_rows"
    for sh in sheets(raw):
        heads = [(i, h) for i, h in ((i, _head(r)) for i, r in enumerate(sh.rows)) if h]
        prev = 0
        for n, (i, cols) in enumerate(heads):
            end = heads[n + 1][0] if n + 1 < len(heads) else len(sh.rows)
            try:
                rep = _block(sh.rows[i + 1:end], cols, _title(sh.rows[prev:i], sh.name), today)
            except Bad as e:
                why = e.code
                continue
            finally:
                prev = i + 1
            if rep:
                found.append(rep)
    if not found:
        raise Bad(why)
    rep = max(enumerate(found), key=lambda x: (x[1]["day"], x[0]))[1]
    rep["digest"] = hashlib.sha1(json.dumps(rep, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]
    return rep


# ── Отчёт против книги ──────────────────────────────────────────────────
def _gap(a: str, b: str) -> int:
    return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)


def _match(ours: list, theirs: list) -> list:
    """Наши закупки и их счета — [(день, сумма)] по порядку дней → пары (наша | None,
    их | None). Один и тот же день — одна закупка, какая бы ни была разница; счёт,
    пробитый другим числом, — та же закупка, если суммы близки."""
    INF = 1e9

    def cost(a, b):
        k = _gap(a[0], b[0])
        rel = min(1.0, abs(a[1] - b[1]) / max(abs(a[1]), abs(b[1]), 1))
        if k == 0:
            return 0.5 * rel
        return INF if k > 3 or rel > 0.35 else 0.15 * k + 0.5 * rel
    n, m, gap = len(ours), len(theirs), 0.6
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n, -1, -1):
        for j in range(m, -1, -1):
            if i == n or j == m:
                best[i][j] = gap * (n - i + m - j)
            else:
                best[i][j] = min(best[i + 1][j + 1] + cost(ours[i], theirs[j]), best[i + 1][j] + gap, best[i][j + 1] + gap)
    out, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and abs(best[i][j] - best[i + 1][j + 1] - cost(ours[i], theirs[j])) < 1e-9:
            out.append((ours[i], theirs[j]))
            i, j = i + 1, j + 1
        elif i < n and (j == m or abs(best[i][j] - best[i + 1][j] - gap) < 1e-9):
            out.append((ours[i], None))
            i += 1
        else:
            out.append((None, theirs[j]))
            j += 1
    return out


def _pays(ours: list, theirs: list) -> list:
    """Оплаты [(день, сумма)] → что не сошлось: [(день, их | None, наша | None)].
    Одна и та же сумма за соседний день — та же оплата; несколько наших, которые
    они записали одной (или наоборот), — тоже."""
    def by_day(x):
        out: dict = {}
        for d, s in x:
            out[d] = out.get(d, 0) + s
        return {d: s for d, s in out.items() if s}
    o, t = by_day(ours), by_day(theirs)
    for d in [d for d in o if d in t and abs(o[d] - t[d]) <= 1]:
        del o[d], t[d]
    for d in sorted(t):
        near = [x for x in o if abs(o[x] - t[d]) <= 1 and _gap(x, d) <= 7]
        if near:
            del o[min(near, key=lambda x: (_gap(x, d), x))], t[d]
    for one, many in ((t, o), (o, t)):
        for d in sorted(one):
            days = sorted(x for x in many if _gap(x, d) <= 10)
            run = next((days[i:j] for i in range(len(days)) for j in range(i + 2, min(len(days), i + 8) + 1)
                        if abs(sum(many[x] for x in days[i:j]) - one[d]) <= 1), None)
            if run:
                del one[d]
                for x in run:
                    del many[x]
    return [(d, t.get(d), o.get(d)) for d in sorted(set(o) | set(t))]


def compare(rep: dict, w: str, before: float, days: list, ok_day: str = "", ok_debt: float = 0.0, own: dict | None = None) -> dict:
    """Отчёт против книги с дня w по день отчёта.

       before   — наш долг на конец дня перед w
       days     — наши дни с w по rep.day: {day, ordered, pay, debt}
       ok_day   — день прошлого согласованного отчёта (и наш долг на его конец —
                  ok_debt): что было до него, уже сверено, оплаты сверяем после
       own      — этот же отчёт уже согласован: {orders — закупка по нему, fix — его
                  поправка, items — из чего она}; всё это уже в долге, и показываем
                  только то, что с тех пор изменилось

    → balance  долг по отчёту
      debt     наш долг на конец дня отчёта
      wait     закупки, которых в отчёте ещё нет (после последнего его счёта)
      ours     наш долг без них — то, что сравнивается
      diff     balance − ours;  match — сошлось
      items    из чего разница: [{kind, day, their_day, theirs, ours, diff}], сумма diff = diff;
               kind: open — долг на начало дня day, bill — счёт, pay — оплата, ret —
               возврат, calc — итог отчёта не равен его же строкам, fix — прошлая
               поправка: часть, которой больше не с чего быть, round — округление
      orders   закупка по дням, какой она станет, если согласовать
      fix      поправка долга на день отчёта, если согласовать, и parts — из чего она

    Всё — в целых дирхамах: счета округлены по нарастающей, чтобы их сумма
    сходилась с остатком отчёта, а не расползалась на филсах."""
    run, start = rep["opening"], None
    tb: dict = {}
    tp, tr = [], []
    ev = [(b["day"], 0, b["sum"], "bill") for b in rep["bills"]] + [(p["day"], 1, -p["sum"], p["kind"]) for p in rep["pays"]]
    for day, _k, s, kind in sorted(ev, key=lambda x: x[:2]):
        if day >= w and start is None:
            start = round(run)
        r = round(run + s) - round(run)
        run += s
        if day < w:
            continue
        if kind == "bill":
            tb[day] = tb.get(day, 0) + r
        else:
            (tr if kind == "ret" else tp).append((day, -r))
    calc = round(run)
    balance = calc if abs(rep["balance"] - run) < 1 else round(rep["balance"])
    debt = round(days[-1]["debt"]) if days else round(before)
    last_bill = max((b["day"] for b in rep["bills"]), default="")

    items, parts, wait, orders = [], [], [], {}
    noise = billed = 0
    for o, t in _match([(d["day"], round(d["ordered"])) for d in days if round(d["ordered"])],
                       sorted((d, s) for d, s in tb.items() if s)):
        day = (o or t)[0]
        if t is None and day >= last_bill:
            wait.append({"day": day, "sum": o[1]})
            continue
        d = (t[1] if t else 0) - (o[1] if o else 0)
        billed += d
        orders[day] = orders.get(day, 0) + (t[1] if t else 0)
        if o and t and abs(d) <= 1:
            noise += d
        else:
            items.append({"kind": "bill", "day": day, "their_day": t[0] if o and t and t[0] != day else "",
                          "theirs": t[1] if t else None, "ours": o[1] if o else None, "diff": d})
    # Дни прошлого согласования, которым сейчас сверять не с чем (счёта нет и закупка
    # уже ноль, или их счёт ближе к другой заявке), остаются как согласованы.
    now = {d["day"]: round(d["ordered"]) for d in days}
    for day in (own or {}).get("orders") or {}:
        if day in now:
            orders.setdefault(day, now[day])
    ours = debt - sum(x["sum"] for x in wait)
    diff = balance - ours
    for day, t, o in _pays([(d["day"], round(d["pay"])) for d in days if d["day"] > ok_day], [x for x in tp if x[0] > ok_day]):
        parts.append({"kind": "pay", "day": day, "their_day": "", "theirs": t, "ours": o, "diff": (o or 0) - (t or 0)})
    for day, s in tr:
        if day > ok_day and s:
            parts.append({"kind": "ret", "day": day, "their_day": "", "theirs": s, "ours": None, "diff": -s})
    if balance != calc:
        parts.append({"kind": "calc", "day": rep["day"], "their_day": "", "theirs": balance, "ours": calc, "diff": balance - calc})
    fix = round((own or {}).get("fix") or 0) + diff - billed
    rest = fix - sum(x["diff"] for x in parts)
    if rest:
        was, since = (round(ok_debt), (date.fromisoformat(ok_day) + timedelta(days=1)).isoformat()) if ok_day >= w else (round(before), w)
        parts.append({"kind": "open", "day": since, "their_day": "", "theirs": was + rest, "ours": was, "diff": rest})
    said = list((own or {}).get("items") or [])
    for x in parts:
        if x in said:
            said.remove(x)
        else:
            items.append(x)
    gone = sum(x["diff"] for x in said)
    if gone:
        items.append({"kind": "fix", "day": rep["day"], "their_day": "", "theirs": None, "ours": gone, "diff": -gone})
    items.sort(key=lambda x: ({"open": 0, "calc": 2, "fix": 3}.get(x["kind"], 1), x["day"]))
    match = abs(diff) <= 1 or not items
    if noise and items:
        items.append({"kind": "round", "day": rep["day"], "their_day": "", "theirs": None, "ours": None, "diff": noise})
    return {"day": rep["day"], "balance": balance, "debt": debt, "ours": ours, "wait": wait, "diff": diff, "match": match,
            "items": [] if match else items, "orders": orders, "fix": fix, "parts": parts}


# ── Согласованные отчёты в книге ────────────────────────────────────────
def orders_of(agreed: list) -> dict:
    """Закупка по дням из согласованных отчётов: {день: {sum, ids}}; у дня, который
    есть в двух, верен согласованный позже. agreed — по порядку согласования."""
    out: dict = {}
    for doc in agreed:
        out.update((doc.get("ok") or {}).get("orders") or {})
    return out


def fix_of(agreed: list) -> dict:
    """Поправки долга по дням: {день отчёта: сумма}."""
    out: dict = {}
    for doc in agreed:
        out[doc["day"]] = out.get(doc["day"], 0) + ((doc.get("ok") or {}).get("fix") or 0)
    return {k: v for k, v in out.items() if v}


def day_order(bill: dict | None, by_id: dict, fact, auto):
    """Сколько заказали у Барракуды за день. Согласован отчёт — их счёт, и сверх
    него поставки, которых в отчёте не было (внесли или съездили позже); иначе —
    вписанное по счёту; иначе — заявка в наших закупочных ценах."""
    if bill is not None:
        return bill["sum"] + round(sum(v for k, v in by_id.items() if k not in (bill.get("ids") or [])))
    return fact if fact is not None else auto
