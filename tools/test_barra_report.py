"""Отчёт Барракуды документом — на плашке «Долг» страницы «Барракуда» (владелец, 27 дек 2026: «сделай на самой
плашке долг сверху… возможность загружать этот отчет документом. И по нему сравнивай его. Автоматически
подтягивай данные с этого документа в текущий долг. Но опять же, добавь возможность согласования. Типа
загрузил, если долг совпадает, значит совпадает. Если нет, крестик, галочка, типа согласовать такой расход,
какой в документе по отчету или нет»).

Числа, номера счетов и люди здесь выдуманы; раскладка листа — как у их отчёта.

  А. Файлы (doc_cells, barra_report.parse). Один и тот же отчёт книгой Excel, старым .xls, CSV, таблицей HTML и
     PDF читается одинаково: счета с датой только у первого за день, оплаты сами по себе, остаток сбоку; даты
     текстом, числом и с переставленными днём и месяцем. Без шапки, без остатка, с итогами внизу, лист на
     месяц. Снимок, пароль, чужая таблица — отказ своим словом, а не выдуманные числа.
  Б. Сверка (barra_report.compare) на случайных книгах: сумма строк расхождения равна разнице; согласовали —
     долг ровно как в отчёте плюс закупки, которых в нём ещё нет; повторная сверка сходится.
  В. Сервер: настоящие ручки на базе в памяти. Загрузка книгу не меняет; галочка — меняет долг и закупку, а
     счета сейфа нет; закупка «Анализа» та же, что у книги; крестик — ничего; отмена — всё как было; чужая
     разница, старый отчёт, «до учёта», тот же файл ещё раз, заявка после согласования, следующий месяц.
     И случайные цепочки тех же нажатий вперемешку с оплатами и заявками — с теми же законами.
  Г. Страница: настоящие функции owner/index.html в node на малом DOM с ответами настоящих ручек.
  Д. Порчи: каждая поймана провалом пункта, а не тем, что прогон упал.

    python3 tools/test_barra_report.py [--без-порч]
"""
import asyncio, base64, csv, io, json, os, random, re, struct, subprocess, sys, tempfile, types, zipfile, zlib
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, КОРЕНЬ); sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
os.environ.setdefault("MONGO_URI", ""); os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging
logging.disable(logging.CRITICAL)

СТРАНИЦА = os.path.join(КОРЕНЬ, "owner", "index.html")
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ВСЕГО[0] += 1
    ок = дали == ждём
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок: FAIL.append(имя)


def раздел(t):
    if not ТИХО[0]: print(t)


# ── Их лист с выдуманными числами ───────────────────────────────────────
МЕСЯЦЫ = "January February March April May June July August September October November December".split()


def лист(о, даты="текст"):
    """о: {месяц: (год, м), first, opening, bills: [(день, номер, сумма)], pays: [(день, вид, сумма)], balance}."""
    г, м = о["месяц"]

    def d(iso, коротко=False):
        x = datetime.strptime(iso, "%Y-%m-%d")
        if даты == "excel": return x
        if даты == "сша": return datetime(x.year, x.day, x.month) if x.day <= 12 else x.strftime("%d/%m/%Y")
        return f"{x.day:02d}-{МЕСЯЦЫ[x.month - 1][:3]}" if коротко else x.strftime("%d/%m/%Y")
    out = [[f"Month : {МЕСЯЦЫ[м - 1]} {г}"], ["`", "Bill No", "Amount", "Date", "Payment", "Total"],
           [d(о["first"]), "balance", о["opening"], None, None, None, "Balance", о["balance"]], []]
    был = None
    for i in range(max(len(о["bills"]), len(о["pays"]))):
        r = [None] * 6
        if i < len(о["bills"]):
            день, номер, s = о["bills"][i]
            r[:3] = [d(день) if день != был else None, номер, float(s)]
            был = день
        if i < len(о["pays"]):
            день, вид, s = о["pays"][i]
            r[3:] = [d(день, i % 2 == 1), вид, float(s)]
        out.append(r)
    return out + [[], []]


def остаток(о):
    return round(о["opening"] + sum(b[2] for b in о["bills"]) - sum(p[2] for p in о["pays"]), 2)


def _т(v):
    return "" if v is None else v.strftime("%d/%m/%Y") if isinstance(v, datetime) else f"{v:,.2f}" if isinstance(v, float) else str(v)


def в_xlsx(*листы, имена=("Sheet1",)):
    from openpyxl import Workbook
    wb = Workbook()
    for i, rows in enumerate(листы):
        ws = wb.active if not i else wb.create_sheet()
        ws.title = имена[i]
        for r in rows: ws.append(r)
    b = io.BytesIO(); wb.save(b)
    return b.getvalue()


def в_csv(rows, d=",", enc="utf-8"):
    f = io.StringIO()
    csv.writer(f, delimiter=d).writerows([[_т(v) for v in r] for r in rows])
    return f.getvalue().encode(enc)


def в_html(rows):
    return ("<html><head><meta charset='utf-8'></head><body><table>" + "".join(
        "<tr>" + "".join(f"<td>{_т(v) or '&nbsp;'}</td>" for v in list(r) + [None] * (8 - len(r))) + "</tr>" for r in rows) + "</table></body></html>").encode()


def в_xls(rows):
    """Книга Excel 97–2003: строки — в общей таблице, разорванной между записями, числа — NUMBER, RK и MULRK,
    даты — число с форматом даты, всё — в хранилище OLE2."""
    зап = lambda t, d=b"": struct.pack("<HH", t, len(d)) + d                       # noqa: E731
    строки, ячейки = [], []
    for y, r in enumerate(rows):
        x = 0
        while x < len(r):
            v = r[x]
            rk = lambda q: isinstance(q, float) and abs(round(q * 100) - q * 100) < 1e-6 and abs(q) < 5e6      # noqa: E731
            if isinstance(v, str):
                строки.append(v); ячейки.append(зап(0x00FD, struct.pack("<HHHI", y, x, 0, len(строки) - 1)))
            elif isinstance(v, datetime):
                ячейки.append(зап(0x0203, struct.pack("<HHHd", y, x, 1, (v - datetime(1899, 12, 30)).days)))
            elif isinstance(v, int) and x + 1 < len(r) and rk(r[x + 1]):             # номер счёта и сумма рядом — одной записью
                код = lambda q: struct.pack("<i", (round(q * 100) << 2) | 3)       # noqa: E731
                ячейки.append(зап(0x00BD, struct.pack("<HHH", y, x, 0) + код(v) + struct.pack("<H", 0) + код(r[x + 1]) + struct.pack("<H", x + 1)))
                x += 1
            elif isinstance(v, (int, float)):
                ячейки.append(зап(0x0203, struct.pack("<HHHd", y, x, 0, v)) if y % 2 else зап(0x027E, struct.pack("<HHHi", y, x, 0, (round(v * 100) << 2) | 3)))
            x += 1
    тело = b"".join(struct.pack("<HB", len(s), 0) + s.encode("latin-1") for s in строки)
    # разрыв посреди третьей строки: продолжение начинается с признака ширины букв
    k = sum(3 + len(s) for s in строки[:2]) + 3 + 3
    sst = зап(0x00FC, struct.pack("<II", len(строки), len(строки)) + тело[:k]) + зап(0x003C, b"\0" + тело[k:])
    xf = зап(0x00E0, struct.pack("<HH", 0, 0) + bytes(16)) + зап(0x00E0, struct.pack("<HH", 0, 14) + bytes(16))
    bof = lambda t: зап(0x0809, struct.pack("<HHHHII", 0x0600, t, 0, 0, 0, 0))       # noqa: E731
    книга = lambda at: bof(5) + xf + зап(0x0085, struct.pack("<IBBBB", at, 0, 0, 6, 0) + b"Sheet1") + sst + зап(10)      # noqa: E731
    поток = книга(len(книга(0))) + bof(16) + b"".join(ячейки) + зап(10)
    поток += bytes(max(0, 4096 - len(поток)))
    секторов = -(-len(поток) // 512)
    fat = [0xFFFFFFFD, 0xFFFFFFFE] + [i + 3 for i in range(секторов - 1)] + [0xFFFFFFFE]
    fat += [0xFFFFFFFF] * (128 - len(fat))
    запись = lambda имя, тип, дитя, старт, размер: (имя.encode("utf-16-le").ljust(64, b"\0") + struct.pack(          # noqa: E731
        "<HBBIII", len(имя) * 2 + 2, тип, 1, 0xFFFFFFFF, 0xFFFFFFFF, дитя) + bytes(36) + struct.pack("<IQ", старт, размер))
    каталог = запись("Root Entry", 5, 1, 0xFFFFFFFE, 0) + запись("Workbook", 2, 0xFFFFFFFF, 2, len(поток))
    шапка = (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + bytes(16) + struct.pack("<HHHHH", 0x3E, 3, 0xFFFE, 9, 6) + bytes(10)
             + struct.pack("<8I", 1, 1, 0, 4096, 0xFFFFFFFE, 0, 0xFFFFFFFE, 0) + struct.pack("<109I", 0, *[0xFFFFFFFF] * 108))
    return шапка + struct.pack("<128I", *fat) + каталог.ljust(512, b"\0") + поток.ljust(секторов * 512, b"\0")


def в_pdf(rows, юникод=False, пусто=False):
    """Лист PDF: каждая ячейка — своим местом. юникод — шрифт с кодами глифов и таблицей ToUnicode, как у Excel и Chrome."""
    x = [40, 110, 170, 240, 310, 400, 460, 520]
    код = lambda s: ("<" + "".join(f"{ord(c) - 29:04X}" for c in s) + ">" if юникод else "(" + s.replace("(", r"\(").replace(")", r"\)") + ")")  # noqa: E731
    ops = [f"BT /F1 9 Tf 1 0 0 1 {x[i]} {800 - 14 * y} Tm {код(_т(v))} Tj ET" for y, r in enumerate(rows) for i, v in enumerate(r) if _т(v)]
    поток = zlib.compress(("40 40 200 100 re f" if пусто else "\n".join(ops)).encode())
    cmap = ("/CIDInit /ProcSet findresource begin begincmap 1 begincodespacerange <0000> <FFFF> endcodespacerange "
            f"1 beginbfrange <0003> <0060> <{32:04X}> endbfrange endcmap").encode()
    об = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
          b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
          b"<</Length %d/Filter/FlateDecode>>stream\n" % len(поток) + поток + b"\nendstream",
          b"<</Type/Font/Subtype/Type0/BaseFont/X/Encoding/Identity-H/DescendantFonts[6 0 R]/ToUnicode 7 0 R>>" if юникод
          else b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>",
          b"<</Type/Font/Subtype/CIDFontType2/BaseFont/X/CIDSystemInfo<</Registry(Adobe)/Ordering(Identity)/Supplement 0>>/DW 500>>",
          b"<</Length %d>>stream\n" % len(cmap) + cmap + b"\nendstream"]
    return b"%PDF-1.7\n" + b"".join(b"%d 0 obj\n%s\nendobj\n" % (i + 1, o) for i, o in enumerate(об)) + b"trailer<</Root 1 0 R/Size 8>>\n%%EOF"


# ── А. Файлы ───────────────────────────────────────────────────────────
СЕГОДНЯ_А = "2026-12-27"
ОТЧЁТ_А = dict(месяц=(2026, 12), first="2026-12-01", opening=40250.5,
               bills=[("2026-12-02", 5103, 1250.0), ("2026-12-02", 5104, 980.5), ("2026-12-05", 5110, 3410.0), ("2026-12-09", 5122, 760.25),
                      ("2026-12-09", 5123, 15000.0), ("2026-12-12", 5131, 2199.99), ("2026-12-19", 5140, 6420.0), ("2026-12-24", 5158, 875.1)],
               pays=[("2026-12-03", "Cash Payment", 5000.0), ("2026-12-10", "Sales Return", 320.0), ("2026-12-11", "Bank Transfer", 12000.0),
                     ("2026-12-26", "Cash Payment", 7000.0)])
ОТЧЁТ_А["balance"] = остаток(ОТЧЁТ_А)


def файлы():
    раздел("── А. Файлы ─────────────────────────────────────────────────────")
    import barra_report as br
    rows = лист(ОТЧЁТ_А)
    верно = {"first": "2026-12-01", "day": "2026-12-26", "opening": 40250.5, "balance": ОТЧЁТ_А["balance"], "calc": ОТЧЁТ_А["balance"],
             "bills": [(d, str(n), s) for d, n, s in ОТЧЁТ_А["bills"]],
             "pays": [(d, "ret" if "Return" in k else "pay", s) for d, k, s in ОТЧЁТ_А["pays"]]}

    def читать(raw):
        try:
            r = br.parse(raw, СЕГОДНЯ_А)
        except br.Bad as e:
            return e.code
        except Exception as e:                    # noqa: BLE001 — упавшее чтение должно стать провалом пункта
            return f"упало: {type(e).__name__}"
        return {**{k: r[k] for k in ("first", "day", "opening", "balance", "calc")}, "bills": [(b["day"], b["no"], b["sum"]) for b in r["bills"]],
                "pays": [(p["day"], p["kind"], p["sum"]) for p in r["pays"]]}
    for имя, raw in (("Excel .xlsx, даты текстом", в_xlsx(rows)), ("Excel .xlsx, даты числом", в_xlsx(лист(ОТЧЁТ_А, "excel"))),
                     ("Excel .xlsx, день и месяц переставлены", в_xlsx(лист(ОТЧЁТ_А, "сша"))), ("старый .xls", в_xls(rows)),
                     ("старый .xls, даты числом", в_xls(лист(ОТЧЁТ_А, "excel"))), ("CSV", в_csv(rows)), ("CSV через точку с запятой, cp1251", в_csv(rows, ";", "cp1251")),
                     ("CSV через табуляцию, utf-16", в_csv(rows, "\t", "utf-16")), ("таблица HTML под именем .xls", в_html(rows)),
                     ("PDF", в_pdf(rows)), ("PDF с кодами глифов", в_pdf(rows, юникод=True))):
        eq(имя + " — тот же отчёт", читать(raw), верно)
    копия = lambda: [list(r) for r in rows]       # noqa: E731
    eq("без шапки месяца", читать(в_xlsx(rows[1:])), верно)
    eq("шапку забыли поменять — месяц по датам", читать(в_xlsx([["Month : November 2026"]] + rows[1:])), верно)
    r = копия(); r[2] = r[2][:6]
    eq("остатка сбоку нет — сложен из строк", читать(в_xlsx(r)), верно)
    r = копия(); r[2][1:3] = [None, None]
    eq("начала нет, конец есть — начало посчитано", читать(в_xlsx(r)), {**верно, "first": "2026-12-02"})
    r = копия(); del r[2]
    eq("нет ни начала, ни конца — отказ, а не долг из воздуха", читать(в_xlsx(r)), "no_balance")
    r = копия()[:-2] + [[None, "Total", sum(b[2] for b in ОТЧЁТ_А["bills"]), None, "Total", sum(p[2] for p in ОТЧЁТ_А["pays"])]]
    eq("строка «Total» — не счёт и не оплата", читать(в_xlsx(r)), верно)
    r = копия()[:-2] + [[None, None, sum(b[2] for b in ОТЧЁТ_А["bills"]), None, None, sum(p[2] for p in ОТЧЁТ_А["pays"])]]
    eq("голые суммы внизу — тоже", читать(в_xlsx(r)), верно)
    r = копия(); r[2][7] = ОТЧЁТ_А["balance"] + 1500
    eq("остаток не равен строкам — оба числа как есть", читать(в_xlsx(r)), {**верно, "balance": ОТЧЁТ_А["balance"] + 1500})
    ноябрь = dict(месяц=(2026, 11), first="2026-11-01", opening=100.0, bills=[("2026-11-04", 4001, 900.0), ("2026-11-28", 4090, 1100.0)], pays=[], balance=2100.0)
    eq("лист на каждый месяц — берём последний", читать(в_xlsx(лист(ноябрь), rows, имена=("Nov 2026", "Dec 2026"))), верно)
    eq("месяцы друг под другом — тоже", читать(в_xlsx(лист(ноябрь) + rows)), верно)
    b = io.BytesIO(в_xlsx(rows))
    with zipfile.ZipFile(b, "a", zipfile.ZIP_DEFLATED, compresslevel=1) as z, z.open("xl/media/x.bin", "w") as f:
        for _ in range(101): f.write(bytes(1_000_000))
    eq("в небольшом файле спрятаны сто мегабайт — не читаем", (len(b.getvalue()) < br.MAX_BYTES, читать(b.getvalue())), (True, "unreadable"))
    from openpyxl import Workbook
    wb = Workbook(); wb.active.append(["Товар", "Цена"]); wb.active.append(["вода", 3]); b = io.BytesIO(); wb.save(b)
    eq("не отчёт и не прочитать — своим словом", [читать(x) for x in (
        b"\xff\xd8\xff\xe0" + bytes(99), b"\x89PNG\r\n\x1a\n" + bytes(99), в_pdf([], пусто=True), b"%PDF-1.4\ntrailer<</Encrypt 9 0 R/Root 1 0 R>>",
        в_xlsx(rows)[:700], b"", bytes(range(256)) * 9, b.getvalue(), "привет, вот отчёт".encode(), в_pdf([["Bill"], ["hello"]]))],
       ["photo", "photo", "scan", "locked", "unreadable", "no_rows", "unreadable", "no_rows", "no_rows", "no_rows"])


# ── Б. Сверка ───────────────────────────────────────────────────────────
def сверка(сколько=1200):
    раздел("── Б. Сверка на случайных книгах ───────────────────────────────")
    import barra_report as br, finance_calc as calc
    r, беды = random.Random(27), {}
    iso = lambda d: d.isoformat()                 # noqa: E731

    def беда(закон, *что): беды.setdefault(закон, что)

    def книга(до, заявки, оплаты, поправка, а, б):
        дни = [iso(а + timedelta(days=i)) for i in range((б - а).days + 1)]
        res = calc.compute([dict(day=d, ordered=заявки.get(d, 0), pay=оплаты.get(d), debt_fix=поправка.get(d, 0)) for d in дни], {"debt_b_open": до})
        return [{"day": x["day"], "ordered": x["ordered"], "pay": x["pay"] or 0, "debt": x["debt_b"]} for x in res["days"]], res

    def законы(c, где):
        if not c["match"] and sum(x["diff"] for x in c["items"]) != c["diff"]: беда("сумма строк = разница", где, c)
        if c["diff"] != c["balance"] - c["ours"] or c["ours"] != c["debt"] - sum(x["sum"] for x in c["wait"]): беда("разница = отчёт − наш долг без ещё не попавших закупок", где, c)
        for x in c["items"]:
            т, о = x["theirs"] or 0, x["ours"] or 0
            надо = {"bill": т - о, "open": т - о, "calc": т - о, "pay": о - т, "ret": -т, "fix": -о}.get(x["kind"])
            if надо is not None and надо != x["diff"]: беда("строка: число = их − наше", где, x)
    n = 0
    for t in range(сколько):
        а, first = date(2026, 12, 8), date(2026, 12, 1)
        б = а + timedelta(days=r.randrange(1, 36))
        все = [first + timedelta(days=i) for i in range((б - first).days + 1)]
        заявки = {iso(d): r.randrange(500, 30000) for d in все if d >= а and r.random() < .6}
        оплаты = {iso(d): r.randrange(5, 300) * 100 for d in все if d >= а and r.random() < .4}
        до = r.randrange(0, 150000)
        начало = round(r.uniform(0, 150000), 2) if r.random() < .5 else float(до)
        счета, их = [], []
        for d, s in заявки.items():
            u = r.random()
            if u < .08: continue                               # счёта нет
            s2 = float(s) if u < .5 else round(s * r.uniform(1, 1.25), 2)
            день = min(max(date.fromisoformat(d) + timedelta(days=r.choice([0, 0, 0, 1, -1]) if r.random() < .3 else 0), first), б)
            k = r.randrange(1, 4)
            for i in range(k):
                x = round(s2 / (k - i), 2); s2 = round(s2 - x, 2); счета.append(dict(day=iso(день), no="", sum=x))
        for d, s in оплаты.items():
            u = r.random()
            if u >= .1: их.append(dict(day=iso(min(max(date.fromisoformat(d) + timedelta(days=r.choice([0, 0, 1, 2, -1])), first), б)), kind="pay", name="", sum=float(s if u < .85 else s + 500)))
        if r.random() < .3: их.append(dict(day=iso(r.choice(все)), kind="ret", name="", sum=float(r.randrange(50, 900))))
        день = max([x["day"] for x in счета + их], default="")
        if день < iso(а): continue
        n += 1
        calc_ = round(начало + sum(x["sum"] for x in счета) - sum(x["sum"] for x in их), 2)
        rep = dict(first=iso(first), day=день, opening=начало, calc=calc_, balance=calc_ if r.random() < .9 else calc_ + r.randrange(-500, 500),
                   bills=sorted(счета, key=lambda x: x["day"]), pays=sorted(их, key=lambda x: x["day"]))
        конец = date.fromisoformat(день)
        дни, _ = книга(до, заявки, оплаты, {}, а, конец)
        c = br.compare(rep, iso(а), до, дни); законы(c, t)
        # согласовали
        новые, ждут = {**заявки, **c["orders"]}, sum(x["sum"] for x in c["wait"])
        дни2, res = книга(до, новые, оплаты, {день: c["fix"]}, а, конец)
        свой = {"orders": c["orders"], "fix": c["fix"], "items": c["parts"]}
        c2 = br.compare(rep, iso(а), до, дни2, own=свой)
        if дни2[-1]["debt"] != c["balance"] + ждут: беда("согласовали — долг как в отчёте", t, дни2[-1]["debt"], c["balance"], ждут)
        if not c2["match"] or c2["diff"] or sum(x["diff"] for x in c["parts"]) != c["fix"]: беда("согласованный отчёт сходится", t, c2["diff"])
        b = res["b"]
        if b["debt_open"] + b["bought"] - b["paid"] + b["fixed"] != b["debt_end"] or b["fixed"] != c["fix"]: беда("на начало + заказали − оплатили + поправка = долг", t, b)
        # после согласования в книге поправили оплату — разница ровно на неё, согласовали снова — опять сходится
        k, add = r.choice(дни2)["day"], r.randrange(1, 90) * 100
        опл2 = {**оплаты, k: оплаты.get(k, 0) + add}
        c3 = br.compare(rep, iso(а), до, книга(до, новые, опл2, {день: c["fix"]}, а, конец)[0], own=свой); законы(c3, t)
        if c3["diff"] != add or c3["match"]: беда("поправили оплату — спросит снова на столько же", t, add, c3["diff"])
        дни4, _ = книга(до, {**новые, **c3["orders"]}, опл2, {день: c3["fix"]}, а, конец)
        if дни4[-1]["debt"] != c["balance"] + sum(x["sum"] for x in c3["wait"]): беда("согласовали ещё раз — снова как в отчёте", t, дни4[-1]["debt"], c["balance"])
    eq(f"{n} случайных книг: законы сверки", беды, {})
    eq("книг хватило", n > сколько * .9, True)

    def случай(до, заявки, оплаты, начало, счета, их, bal=None, день=12):
        д = lambda x: f"2026-12-{x:02d}"          # noqa: E731
        rep = dict(first="2026-12-01", day=д(день), opening=float(начало), bills=[dict(day=д(a), no="", sum=float(s)) for a, s in счета],
                   pays=[dict(day=д(a), kind=k, name="", sum=float(s)) for a, k, s in их])
        rep["calc"] = rep["opening"] + sum(x["sum"] for x in rep["bills"]) - sum(x["sum"] for x in rep["pays"])
        rep["balance"] = rep["calc"] if bal is None else float(bal)
        дни, _ = книга(до, {д(a): s for a, s in заявки}, {д(a): s for a, s in оплаты}, {}, date(2026, 12, 8), date.fromisoformat(rep["day"]))
        c = br.compare(rep, "2026-12-08", до, дни)
        return [c["diff"], c["match"], [(x["kind"], int(x["day"][8:]), x["theirs"], x["ours"], x["diff"]) for x in c["items"]], [(int(x["day"][8:]), x["sum"]) for x in c["wait"]]]
    eq("всё сходится", случай(50000, [(9, 1500), (12, 2000)], [(10, 3000)], 50000, [(9, 1000), (9, 500), (12, 2000)], [(10, "pay", 3000)]), [0, True, [], []])
    eq("счёт дороже заявки", случай(50000, [(9, 1500), (12, 2000)], [], 50000, [(9, 1700), (12, 2000)], []), [200, False, [("bill", 9, 1700, 1500, 200)], []])
    дороже = [200, False, [("bill", 9, 1700, 1500, 200)], []]
    eq("две оплаты одной суммой и позже — те же оплаты", случай(50000, [(9, 1500)], [(10, 3000), (11, 2000)], 50000, [(9, 1700)], [(12, "pay", 5000)]), дороже)
    eq("оплата у них днём позже — та же оплата", случай(50000, [(9, 1500)], [(10, 3000)], 50000, [(9, 1700)], [(11, "pay", 3000)], день=11), дороже)
    eq("нашей оплаты в отчёте нет", случай(50000, [(9, 1500), (12, 2000)], [(10, 3000)], 50000, [(9, 1500), (12, 2000)], []), [3000, False, [("pay", 10, None, 3000, 3000)], []])
    eq("последней заявки в отчёте ещё нет — не расхождение", случай(50000, [(9, 1500), (12, 2000)], [(12, 1000)], 50000, [(9, 1500)], [(12, "pay", 1000)]), [0, True, [], [(12, 2000)]])
    eq("другой долг на начало и возврат", случай(50000, [(9, 1500)], [], 51000, [(9, 1500)], [(12, "ret", 300)]), [700, False, [("open", 8, 51000, 50000, 1000), ("ret", 12, 300, None, -300)], []])
    eq("итог отчёта не равен его строкам", случай(50000, [(9, 1500)], [], 50000, [(9, 1500)], [], 51700, 9), [200, False, [("calc", 9, 51700, 51500, 200)], []])
    eq("заявка с одним днём и счёт со следующим — одна закупка", случай(50000, [(9, 1500), (12, 2000)], [], 50000, [(10, 1600), (12, 2000)], []), [100, False, [("bill", 9, 1600, 1500, 100)], []])
    eq("филсы — не расхождение, сколько бы их ни набежало", случай(50000, [(d, 1500) for d in range(9, 19)], [], 50000, [(d, 1500.45) for d in range(9, 19)], [], день=18), [4, True, [], []])


# ── В. Сервер ───────────────────────────────────────────────────────────
МЕС, СЛЕД, СЕГ = "2026-12", "2027-01", "2026-12-27"
ДОЛГ0 = 84300
ЗАЯВКИ = {9: 8150, 12: 21480, 15: 9900, 19: 24150, 22: 12980, 24: 19700, 25: 27300, 26: 14600}
ОПЛАТЫ = {10: 15000, 19: 18000, 24: 25000}
НОМЕР = [0]


def отчёт(с=9, по=26, *, начало=ДОЛГ0, счета=None, оплаты=None, вид=None, итог=0):
    """Отчёт за декабрь: до 8-го — их жизнь, которой у нас нет (она свернулась в долг на начало учёта), дальше —
    заявки с по и оплаты по этот день; счета, оплаты — поправки {день: сумма или None}."""
    з, о = {**ЗАЯВКИ, **(счета or {})}, {**ОПЛАТЫ, **(оплаты or {})}
    д = lambda x: f"2026-12-{x:02d}"              # noqa: E731
    bills = [(д(2), 700, 6300.0)] + [(д(k), 700 + k, float(s)) for k, s in sorted(з.items()) if с <= k <= по and s]
    pays = [(д(5), "Cash Payment", 2000.0)] + [(д(k), "Cash Payment", float(s)) for k, s in sorted(о.items()) if k <= по and s]
    pays = sorted(pays + [(д(k), "Sales Return", float(s)) for k, s in (вид or {}).items()])
    r = dict(месяц=(2026, 12), first="2026-12-01", opening=начало - 4300.0, bills=bills, pays=pays)
    r["balance"] = остаток(r) + итог
    return r


def кроме(book, *лишнее):
    """Книга без отчёта и без времени: чем она отличается, если отличается."""
    return {k: v for k, v in json.loads(json.dumps(book, default=str)).items() if k not in ("barra", *лишнее)}


def сейф(book):
    return [[d["day"], d["stack_b"], d["stack_rp"], d["stack_np"], d["stack_total"], d["pay_b"], d["pay_rp"], d["pay_b_extra"]] for d in book["days"]]


def на(book, день):
    d = next((x for x in book["days"] if x["day"] == день), {})
    return [d.get("ordered"), d.get("pay"), d.get("debt_fix"), d.get("debt_b")]


def плашка(book):
    r = (book or {}).get("barra")
    return r and [r["state"], r["day"], r["balance"], r["ours"], r["diff"]]


async def жизнь(заявки=ЗАЯВКИ, оплаты=ОПЛАТЫ):
    """Чистая база в памяти с выдуманным декабрём. → (db, fr, уведомления)."""
    import fuzz_finance as FF
    db, fr = await FF._сервер_готовь()
    import backdate, fin_start, owner_auth, stock_value
    owner_auth.install_alerter(None)
    fr._biz_day = lambda *a, **k: СЕГ
    письма = []

    async def _запомнить(*a, **k): письма.append([str(x) for x in a])

    async def _цены(*a, **k): return {"x": 10.0}
    backdate.notify, stock_value.cost_map = _запомнить, _цены
    fin_start._cache.update(day=None, at=0.0, loaded=False)
    await db.fin_month_set(МЕС, {"norm": 8700, "safe_b_open": 95000, "debt_b_open": ДОЛГ0, "rp_open": 60000, "np_open": 30000})
    await fin_start.set_day("2026-12-08", "Т")
    for k, s in заявки.items(): await заявка(db, f"2026-12-{k:02d}", s)
    for k, s in оплаты.items(): await db.fin_day_set(f"2026-12-{k:02d}", {"pay": s, "pay_src": "", "by": "Т"})
    return db, fr, письма


async def заявка(db, день, сумма, **k):
    НОМЕР[0] += 1
    sid = f"s{НОМЕР[0]}"
    await db._db.supplies.insert_one({"_id": sid, "day": день, "kind": "main", "status": "done", "items": [{"id": "x", "qty": сумма / 10}], **k})
    return sid


async def ручки(fr):
    import fuzz_finance as FF

    async def загрузить(о, month=МЕС, raw=None):
        raw = в_xlsx(лист(о)) if raw is None else raw
        return await FF._зови(fr.handle_barra_load, "POST", {"name": "отчёт.xlsx", "data": base64.b64encode(raw).decode(), "month": month, "as": "Т"})

    async def сказать(say, book, month=МЕС, иначе=None):
        r = book.get("barra") or {}
        return await FF._зови(fr.handle_barra_say, "POST", {"id": r.get("id"), "say": say, "diff": r.get("diff"), "month": month, "as": "Т", **(иначе or {})})
    return загрузить, сказать


async def сервер():
    раздел("── В. Сервер ────────────────────────────────────────────────────")
    db, fr, письма = await жизнь()
    загрузить, сказать = await ручки(fr)
    наш = ДОЛГ0 + sum(ЗАЯВКИ.values()) - sum(ОПЛАТЫ.values())
    строки = lambda b: [(x["kind"], int(x["day"][8:]), x["theirs"], x["ours"], x["diff"]) for x in b["barra"]["items"]]        # noqa: E731
    ожидание = lambda b: [(int(x["day"][8:]), x["sum"]) for x in b["barra"]["wait"]]        # noqa: E731

    b0 = await fr.build(МЕС)
    eq("В1 отчёта не было — в книге его нет", b0["barra"], None)
    код, r = await загрузить(отчёт())
    b1 = r.get("book") or {}
    eq("В1 тот же долг — совпадает", (код, плашка(b1), ожидание(b1), b1["barra"]["items"]), (200, ["match", "2026-12-26", наш, наш, 0], [], []))
    eq("В1 загрузка книгу не меняет", кроме(b1) == кроме(b0), True)
    eq("В1 отвечать не на что — 409", [(await сказать(s, b1))[0] for s in ("yes", "no", "undo")], [409] * 3)

    плохой = отчёт(счета={25: 28550}, оплаты={19: None}, вид={22: 600})
    код, r = await загрузить(плохой)
    b2 = r["book"]
    eq("В2 не сошлось — спрашивает и показывает, из чего", (плашка(b2), строки(b2)),
       (["ask", "2026-12-26", наш + 18650, наш, 18650], [("pay", 19, None, 18000, 18000), ("ret", 22, 600, None, -600), ("bill", 25, 28550, 27300, 1250)]))
    eq("В2 до ответа книга прежняя", кроме(b2) == кроме(b0), True)
    _, r = await сказать("no", b2)
    b3 = r["book"]
    eq("В3 крестик — «отклонено», книга прежняя", (b3["barra"]["state"], кроме(b3) == кроме(b0), письма), ("no", True, []))
    await db.fin_day_set("2026-12-10", {"pay": 14000})
    eq("В3 оплату поправили — разница другая, спрашивает снова", плашка(await fr.build(МЕС)), ["ask", "2026-12-26", наш + 18650, наш + 1000, 17650])
    await db.fin_day_set("2026-12-10", {"pay": 15000})
    _, r = await сказать("undo", await fr.build(МЕС))
    eq("В3 отмена крестика — снова вопрос", r["book"]["barra"]["state"], "ask")
    код, r = await сказать("yes", b2, иначе={"diff": 18000})
    eq("В4 смотрели на другую разницу — 409 и свежая книга, записано ничего", (код, r.get("error"), плашка(r.get("book")), кроме(r["book"]) == кроме(b0)),
       (409, "changed", плашка(b2), True))
    eq("В4 чужой отчёт, нет разницы, не тот ответ", [(await сказать("yes", b2, иначе=k))[0] for k in ({"id": "нет"}, {"diff": None}, {"say": "да"}, {"id": ""})], [409, 400, 400, 400])

    код, r = await сказать("yes", b2)
    b5 = r["book"]
    eq("В5 галочка — согласовано, долг как в отчёте", (код, плашка(b5), b5["b"]["debt_end"]), (200, ["agreed", "2026-12-26", наш + 18650, наш + 18650, 0], наш + 18650))
    eq("В5 закупка 25-го — их счёт, остальное — поправкой 26-го", [на(b5, "2026-12-25"), на(b5, "2026-12-26"), [d["ordered_bill"] for d in b5["days"][24:26]], b5["days"][24]["ordered_auto"]],
       [[28550, 0, 0, на(b0, "2026-12-25")[3] + 1250], [14600, 0, 17400, наш + 18650], [True, True], 27300])
    bb = b5["b"]
    eq("В5 месяц: на начало + заказали − оплатили + поправка = долг", [bb["debt_open"], bb["bought"], bb["paid"], bb["fixed"], bb["debt_open"] + bb["bought"] - bb["paid"] + bb["fixed"] == bb["debt_end"]],
       [ДОЛГ0, sum(ЗАЯВКИ.values()) + 1250, sum(ОПЛАТЫ.values()), 17400, True])
    eq("В5 счета сейфа и оплаты — ни на дирхам", сейф(b5), сейф(b0))
    eq("В5 уведомление: с какого долга на какой", письма, [["2026-12-26", "Т", "финансы: отчёт Барракуды", f"долг {наш} → {наш + 18650} AED"]])
    ан = await fr._an_month(МЕС, СЕГ)
    eq("В5 «Анализ» — та же закупка, что у книги", [ан["days"]["ordered"], b5["totals"]["ordered"]], [sum(ЗАЯВКИ.values()) + 1250] * 2)
    долг = await fr._debt_month(МЕС, await db.fin_barra_agreed())
    eq("В5 сверка считает долг тем же счётом, что книга", [[d["day"], d["ordered"], d["pay"] or 0, d["debt_b"]] for d in долг["days"]],
       [[d["day"], d["ordered"], d["pay"] or 0, d["debt_b"]] for d in b5["days"]])
    письма.clear()
    _, r = await загрузить(плохой)
    eq("В6 тот же файл ещё раз — остаётся согласованным", (r["book"]["barra"]["state"], await db._db.fin_barra.count_documents({}), кроме(r["book"]) == кроме(b5)), ("agreed", 2, True))
    _, r = await сказать("undo", r["book"])
    eq("В6 отмена согласия — всё как было, и снова вопрос", (плашка(r["book"]), кроме(r["book"]) == кроме(b0), письма),
       (плашка(b2), True, [["2026-12-26", "Т", "финансы: отчёт Барракуды — согласование отменено", f"долг {наш + 18650} → {наш} AED"]]))
    await сказать("no", r["book"])
    _, r = await загрузить(плохой)
    eq("В6 отклонённый загрузили снова — спрашивает снова", r["book"]["barra"]["state"], "ask")

    # согласовали — а потом за уже согласованный день внесли ещё одну заявку и поправили оплату
    _, r = await сказать("yes", r["book"])
    sid = await заявка(db, "2026-12-25", 500)
    b7 = await fr.build(МЕС)
    eq("В7 новая заявка в согласованном дне — сверх счёта, в разнице только она", (на(b7, "2026-12-25")[0], плашка(b7), строки(b7)),
       (29050, ["ask", "2026-12-26", наш + 18650, наш + 19150, -500], [("bill", 25, 28550, 29050, -500)]))
    _, r = await сказать("yes", b7)
    eq("В7 согласовали ещё раз — долг снова как в отчёте", (плашка(r["book"])[0], r["book"]["b"]["debt_end"], на(r["book"], "2026-12-25")[0]), ("agreed", наш + 18650, 28550))
    await db.fin_day_set("2026-12-24", {"pay": 25700})
    b7 = await fr.build(МЕС)
    eq("В7 поправили оплату — в разнице только она", (плашка(b7)[0], плашка(b7)[4], строки(b7)), ("ask", 700, [("pay", 24, 25000, 25700, 700)]))
    b_ = (await сказать("no", b7))[1]["book"]
    eq("В7 новую разницу отклонили — прежнее согласие в силе", (плашка(b_)[0], b_["days"][24]["ordered_bill"]), ("no", True))
    b_ = (await сказать("undo", b_))[1]["book"]
    eq("В7 отмена снимает последний ответ, а не оба", (плашка(b_)[0], b_["days"][24]["ordered_bill"]), ("ask", True))
    await db.fin_day_set("2026-12-24", {"pay": 25000}); await db.fin_day_set("2026-12-19", {"pay": None})
    b7 = await fr.build(МЕС)
    eq("В7 убрали оплату, из-за которой была поправка, — поправки на неё больше не с чего быть", (плашка(b7)[4], строки(b7)), (-18000, [("fix", 26, None, 18000, -18000)]))
    await db.fin_day_set("2026-12-19", {"pay": 18000})
    _, r = await сказать("undo", b7)
    await db._db.supplies.delete_one({"_id": sid}); await db.fin_day_set("2026-12-24", {"pay": 25000})
    eq("В7 отменили — книга прежняя", кроме(await fr.build(МЕС)) == кроме(b0), True)

    # заявка, счёта по которой в отчёте нет: согласовали — закупки в этот день не было, и второе согласие её не вернёт
    b7 = (await загрузить(отчёт(счета={15: None})))[1]["book"]
    eq("В7 счёта на заявку нет", (плашка(b7)[4], строки(b7)), (-9900, [("bill", 15, None, 9900, -9900)]))
    b7 = (await сказать("yes", b7))[1]["book"]
    await db.fin_day_set("2026-12-24", {"pay": 25700})
    _, r = await сказать("yes", await fr.build(МЕС))
    eq("В7 согласовали дважды — закупки в этот день нет, долг как в отчёте", (на(b7, "2026-12-15")[0], на(r["book"], "2026-12-15")[0], плашка(r["book"])), (0, 0, ["agreed", "2026-12-26", наш - 9900, наш - 9900, 0]))
    await сказать("undo", r["book"]); await db.fin_day_set("2026-12-24", {"pay": 25000})

    # последних закупок в отчёте ещё нет
    старый = отчёт(по=24, счета={24: 19380})
    старый["pays"].append(("2026-12-26", "Cash Payment", 5000.0)); старый["balance"] = остаток(старый)
    await db.fin_day_set("2026-12-26", {"pay": 5000, "pay_src": ""})
    b8 = (await загрузить(старый))[1]["book"]
    eq("В8 закупки после последнего счёта ждут следующего отчёта", (плашка(b8), ожидание(b8), строки(b8)),
       (["ask", "2026-12-26", наш - 5000 - 41900 - 320, наш - 5000 - 41900, -320], [(25, 27300), (26, 14600)], [("bill", 24, 19380, 19700, -320)]))
    _, r = await сказать("yes", b8)
    eq("В8 согласовали — в долге отчёт и эти две закупки", (плашка(r["book"])[0], r["book"]["b"]["debt_end"], ожидание(r["book"])), ("agreed", наш - 5000 - 320, [(25, 27300), (26, 14600)]))
    await db.fin_day_set("2026-12-26", {"pay": None})
    await db._db.fin_barra.delete_many({}); await fr._touch(МЕС)

    # другой долг на начало; итог отчёта не равен его строкам
    b9 = (await загрузить(отчёт(начало=ДОЛГ0 + 5400)))[1]["book"]
    eq("В9 другой долг на начало учёта", (плашка(b9)[4], строки(b9)), (5400, [("open", 8, ДОЛГ0 + 5400, ДОЛГ0, 5400)]))
    b9 = (await загрузить(отчёт(итог=777)))[1]["book"]
    eq("В9 итог не равен строкам", (плашка(b9)[4], строки(b9)), (777, [("calc", 26, наш + 777, наш, 777)]))

    # что не примут
    _, r = await сказать("yes", b9)
    код, r = await загрузить(отчёт(по=19))
    eq("В10 отчёт старше согласованного — 409", (код, r), (409, {"error": "older", "day": "2026-12-19", "agreed": "2026-12-26"}))
    код, r = await загрузить(отчёт(по=5))
    eq("В10 отчёт до начала учёта — 409", (код, r.get("error"), r.get("day"), r.get("from")), (409, "before_start", "2026-12-05", "2026-12-08"))
    eq("В10 снимок, пароль, не таблица, пусто, слишком большой — причиной", [(await загрузить(None, raw=x)) for x in
       (b"\xff\xd8\xff\xe0" + bytes(99), b"%PDF-1.4\ntrailer<</Encrypt 9 0 R/Root 1 0 R>>", "привет".encode(), b"", bytes(3_000_001))],
       [(400, {"error": e}) for e in ("photo", "locked", "no_rows", "no_rows", "too_big")])
    import fuzz_finance as FF
    eq("В10 не base64 — 400", (await FF._зови(fr.handle_barra_load, "POST", {"data": "%%%", "month": МЕС}))[0], 400)
    from aiohttp.test_utils import make_mocked_request
    eq("В10 без входа — не пускает", [(await h(make_mocked_request("POST", "/x"))).status in (401, 403) for h in (fr.handle_barra_load, fr.handle_barra_say)], [True, True])

    # следующий месяц: декабрьский отчёт согласован, пришёл январский
    fr._biz_day = lambda *a, **k: "2027-01-06"
    декабрь = await fr.build(МЕС)
    await заявка(db, "2027-01-03", 7000); await db.fin_day_set("2027-01-04", {"pay": 4000, "pay_src": ""})
    я0 = await fr.build(СЛЕД)
    eq("В11 январь начинается с долга, согласованного в декабре", (я0["b"]["debt_open"], плашка(я0)), (декабрь["b"]["debt_end"], ["agreed", "2026-12-26", наш + 777, наш + 777, 0]))
    _, r = await сказать("undo", я0, СЛЕД)
    eq("В11 отменили декабрьский — и январь начинается с нашего долга", (r["book"]["b"]["debt_open"], плашка(r["book"])[0]), (наш, "ask"))
    _, r = await сказать("yes", r["book"], СЛЕД)
    eq("В11 согласовали снова — снова с долга отчёта", (r["book"]["b"]["debt_open"], кроме(await fr.build(МЕС)) == кроме(декабрь)), (наш + 777, True))
    январь = dict(месяц=(2027, 1), first="2027-01-01", opening=float(наш + 777), bills=[("2027-01-03", 801, 7350.0)], pays=[("2027-01-04", "Cash Payment", 4000.0)])
    январь["balance"] = остаток(январь)
    я1 = (await загрузить(январь, СЛЕД))[1]["book"]
    eq("В11 январский отчёт сверяется с января", (плашка(я1), строки(я1)), (["ask", "2027-01-04", наш + 777 + 3350, наш + 777 + 3000, 350], [("bill", 3, 7350, 7000, 350)]))
    _, r = await сказать("yes", я1, СЛЕД)
    eq("В11 согласовали — январь другой, декабрь прежний", (r["book"]["b"]["debt_end"], кроме(await fr.build(МЕС)) == кроме(декабрь)), (наш + 777 + 3350, True))
    # разошлись ещё в декабре, а открыт январь: сверка идёт через месяц
    await db.fin_day_set("2026-12-19", {"pay": 18900}); await fr._touch(МЕС)
    я2 = await fr.build(СЛЕД)
    eq("В11 оплату декабря поправили — январский отчёт это видит", (плашка(я2)[0], плашка(я2)[4]), ("ask", 900))
    _, r = await сказать("yes", я2, СЛЕД)
    eq("В11 и согласие возвращает долг к отчёту", (плашка(r["book"])[0], r["book"]["b"]["debt_end"]), ("agreed", наш + 777 + 3350))

    # база отчётов не ответила — книга всё равно собирается
    было = db.fin_barra_last

    async def упала(): raise RuntimeError("база")
    db.fin_barra_last = упала
    try:
        eq("В12 отчёт не прочитался — книга на месте", ((await fr.build(СЛЕД))["barra"], (await fr.build(СЛЕД))["b"]["debt_end"]), (None, наш + 777 + 3350))
    finally:
        db.fin_barra_last = было


async def цепочки(сколько=10, ходов=14, seed=0):
    """Случайные нажатия вперемешку с оплатами и заявками. Законы — после каждого хода."""
    r, беды, было = random.Random(500 + seed), {}, {}

    def беда(закон, *что): беды.setdefault(закон, [str(x)[:300] for x in что])
    for t in range(сколько):
        дни = sorted(r.sample(range(8, 27), 9))
        db, fr, письма = await жизнь({k: r.randrange(50, 3000) * 10 for k in дни}, {k: r.randrange(5, 200) * 100 for k in r.sample(range(8, 27), 4)})
        загрузить, сказать = await ручки(fr)
        book = await fr.build(МЕС)
        for ход in range(ходов):
            r_, что = book.get("barra") or {}, r.random()
            state, до, сейф_до = r_.get("state"), book, сейф(book)
            согласован_был = bool((await db.fin_barra_last() or {}).get("ok"))
            if что < .3 or not r_:
                имя, по = "отчёт", r.randrange(12, 27)
                д = lambda x: f"2026-12-{x:02d}"              # noqa: E731
                о = dict(месяц=(2026, 12), first="2026-12-01", opening=ДОЛГ0 - 4300.0 + r.choice([0, 0, r.randrange(-3000, 3000)]), bills=[(д(2), 1, 6300.0)], pays=[(д(5), "Cash", 2000.0)])
                for d in до["days"]:
                    k = int(d["day"][8:])
                    if not 8 <= k <= по: continue
                    if d["ordered_auto"] and r.random() > .1: о["bills"].append((d["day"], k, round(d["ordered_auto"] * r.choice([1, 1, 1, 1.07, .98]), 2)))
                    if d["pay"] and r.random() > .15: о["pays"].append((d["day"], "Cash", float(d["pay"])))
                if r.random() < .2: о["pays"] = sorted(о["pays"] + [(д(по), "Sales Return", 150.0)])
                о["balance"] = остаток(о)
                код, res = await загрузить(о)
                if код == 409 and res.get("error") in ("older", "before_start"): continue
            elif что < .55 and state == "ask": имя, (код, res) = "yes", await сказать("yes", book)
            elif что < .65 and state == "ask": имя, (код, res) = "no", await сказать("no", book)
            elif что < .8 and state in ("agreed", "no"): имя, (код, res) = "undo", await сказать("undo", book)
            elif что < .9:
                имя, код = "оплата", 200
                await db.fin_day_set(f"2026-12-{r.randrange(8, 27):02d}", {"pay": r.randrange(5, 200) * 100, "pay_src": ""})
                res = {"book": await fr.build(МЕС)}
            else:
                имя, код = "заявка", 200
                await заявка(db, f"2026-12-{r.randrange(8, 27):02d}", r.randrange(50, 900) * 10)
                res = {"book": await fr.build(МЕС)}
            где = (seed, t, ход, имя)
            if код != 200: беда("ход принят", где, код, res); break
            book = res["book"]; r_ = book.get("barra") or {}
            было[имя] = было.get(имя, 0) + 1
            прежний = ДОЛГ0
            for d in book["days"]:
                if d["day"] < "2026-12-08": continue
                прежний += d["ordered"] - (d["pay"] or 0) + d["debt_fix"]
                if прежний != d["debt_b"]: беда("долг = вчера + закупка − оплата + поправка", где, d["day"], прежний, d["debt_b"]); break
            if имя in ("отчёт", "yes", "no", "undo") and сейф(book) != сейф_до: беда("отчёт не трогает счета сейфа", где)
            if имя in ("отчёт", "no") and кроме(book) != кроме(до): беда("до галочки книга та же", где)
            if имя == "yes":
                d = next(d for d in book["days"] if d["day"] == r_["day"])
                if r_["state"] != "agreed" or r_["diff"] or d["debt_b"] != r_["balance"] + sum(x["sum"] for x in r_["wait"]): беда("галочка — долг как в отчёте", где, r_, d["debt_b"])
                _, u = await сказать("undo", book)
                if not согласован_был and кроме(u["book"]) != кроме(до): беда("отмена галочки — книга прежняя", где)
                _, u = await сказать("yes", u["book"]) if u["book"]["barra"]["state"] == "ask" else (0, u)
                if кроме(u["book"]) != кроме(book): беда("отменили и согласовали снова — то же", где)
                book = u["book"]
            if r_ and r_["state"] == "ask" and (not r_["items"] or sum(x["diff"] for x in r_["items"]) != r_["diff"]): беда("сумма строк = разница", где, r_)
            if r_.get("state") in ("match", "agreed") and abs(r_["diff"]) > 1 and r_["items"]: беда("сошлось — значит, разницы нет", где, r_)
            c = await fr._barra_cmp(await db.fin_barra_last(), await db.fin_barra_agreed()) if r_ else {}
            if r_ and [c[k] for k in ("balance", "debt", "ours", "diff")] != [r_[k] for k in ("balance", "debt", "ours", "diff")]: беда("ответ сверяет то же, что показано", где, c, r_)
            ан = await fr._an_month(МЕС, СЕГ)
            if ан["days"]["ordered"] != book["totals"]["ordered"]: беда("закупка «Анализа» = книге", где)
    return беды, было


# ── Г. Страница ─────────────────────────────────────────────────────────
async def ответы():
    """Книги и ответы настоящих ручек — странице: {имя: книга}, отказы — {имя: тело}."""
    db, fr, _ = await жизнь()
    загрузить, сказать = await ручки(fr)
    к = {"нет": await fr.build(МЕС)}
    к["совпало"] = (await загрузить(отчёт()))[1]["book"]
    к["спор"] = (await загрузить(отчёт(счета={25: 28550}, оплаты={19: None}, вид={22: 600})))[1]["book"]
    к["отклонён"] = (await сказать("no", к["спор"]))[1]["book"]
    await сказать("undo", к["отклонён"])
    к["согласован"] = (await сказать("yes", к["спор"]))[1]["book"]
    старше = (await загрузить(отчёт(по=19)))[1]
    рано = (await загрузить(отчёт(по=5)))[1]
    await сказать("undo", к["согласован"])
    к["меньше"] = (await загрузить(отчёт(счета={24: 19380}, начало=ДОЛГ0 - 700, по=25)))[1]["book"]
    к["итог"] = (await загрузить(отчёт(итог=777)))[1]["book"]
    две = отчёт(по=24, счета={24: 19380}); две["pays"].append(("2026-12-26", "Cash Payment", 10.0)); две["balance"] = остаток(две)
    к["ждут две"] = (await загрузить(две))[1]["book"]
    к["ждут две, стык"] = json.loads(json.dumps(к["ждут две"]))
    for x, d in zip(к["ждут две, стык"]["barra"]["wait"], ("2026-12-31", "2027-01-01")): x["day"] = d
    for k in (20, 21): await заявка(db, f"2026-12-{k}", 1000)
    много = отчёт(по=19); много["pays"].append(("2026-12-26", "Cash Payment", 10.0)); много["balance"] = остаток(много)
    к["ждут шесть"] = (await загрузить(много))[1]["book"]
    к["согласован, ждут"] = (await сказать("yes", к["ждут шесть"]))[1]["book"]
    await сказать("undo", к["согласован, ждут"])
    пусто = отчёт(по=22); пусто["pays"].append(("2026-12-23", "Cash Payment", 500.0)); пусто["balance"] = остаток(пусто)
    к["поправка в пустой день"] = (await сказать("yes", (await загрузить(пусто))[1]["book"]))[1]["book"]
    eq("Г0 состояния собраны", {k: (b.get("barra") or {}).get("state") for k, b in к.items()},
       {"нет": None, "совпало": "match", "спор": "ask", "отклонён": "no", "согласован": "agreed", "меньше": "ask", "итог": "ask", "ждут две": "ask", "ждут две, стык": "ask", "ждут шесть": "ask",
        "согласован, ждут": "agreed", "поправка в пустой день": "agreed"})
    return {"книги": json.loads(json.dumps(к, default=str)), "старше": старше, "рано": рано}


JS = r"""
const {makeDocument, El} = require(process.argv[2]), F = JSON.parse(require('fs').readFileSync(process.argv[3], 'utf8'));
const document = makeDocument(), window = {addEventListener(){}};
document.body.innerHTML = '<div class="show" id="accOv"><div id="accTitle"></div><div id="accSub"></div><div id="accMid"></div><div id="accFoot"></div></div>';
const тихо = async () => { for(let i = 0; i < 40; i++) await null; };
// ── вокруг страницы
let DAY_OFFSET = 0, ACC_VIEW = 'finb', ACC_BACK = null, ОТВЕТЫ = [], ШАГИ = [], отдача = [], прокрутка = [];
const FB = {months: {}, at: {}, flight: {}, seq: 0, applied: 0, month: '2026-12', stackFrom: 'finsafe'}, FB_TTL = 6e7, FB_MV_T = {b: 'Барракуда', rp: 'РП', np: 'ЧП'};
const _dayIsoFor = off => new Date(Date.UTC(2026, 11, 27 - off)).toISOString().slice(0, 10), accDayWord = () => 'день ' + DAY_OFFSET, _meName = () => 'Т';
const luc = n => `<svg data-i="${n}"></svg>`, _setText = (id, t) => { const e = document.getElementById(id); if(e) e.textContent = t; };
const accOpen = v => { ACC_VIEW = v; _setText('accSub', 'чужая'); document.getElementById('accMid').innerHTML = '<p>другая страница</p>'; }, _dayNav = () => '', dayBarPaint = () => {}, bindDayBars = () => {}, requestAnimationFrame = () => 0, fbFillFocus = () => {};
const barSync = () => {}, walStale = () => {}, apKbOut = () => {}, apFoot = () => {}, fbMonthHeld = () => null, fbMonthBind = () => {}, fbMonthNow = () => '2026-12', fbMonthT = m => m;
const loadFail = f => `<i>сбой ${f}</i>`, cdyDatePaint = () => {}, cdyPaint = () => {}, fbPaint = () => fbBRepPaint();
const Telegram = {WebApp: {HapticFeedback: {selectionChanged(){ отдача.push('тик'); }, notificationOccurred(x){ отдача.push(x); }}}};
Object.defineProperty(El.prototype, 'scrollTo', {value(o){ прокрутка.push(o.top); this.scrollTop = o.top; }});
// файл: чтение — как у браузера, отдельным шагом
class FileReader { readAsDataURL(f){ setImmediate(() => f.битый ? this.onerror() : (this.result = 'data:x;base64,' + Buffer.from(f.raw).toString('base64'), this.onload())); } }
// сеть: каждый запрос ждёт, пока его отпустят
const ownerApi = {ownerFetch: (url, o) => { ШАГИ.push([o.method || 'GET', url.replace('/api/owner/finance', ''), o.body || o.params]); return new Promise((ok, no) => ОТВЕТЫ.push([ok, no])); }};
const ответ = async (тело, отказ) => { const [ok, no] = ОТВЕТЫ.shift(); отказ ? no(Object.assign(new Error('http'), {payload: тело})) : ok(тело); await тихо(); };
/*КУСКИ*/
Object.assign(globalThis, {fbBRepToggle, fbBRepPick, fbBRepSay, fbBDebtToggle});        // встроенный onclick видит только общее
const чисто = s => s.replace(/[\u00a0\u202f]/g, ' ').replace(/\s+/g, ' ').trim();
const q = s => document.querySelector(s), т = s => { const e = q(s); return e ? чисто(e.textContent) : null; };
const Р = () => q('#fbBRep');
const кнопки = () => Р().querySelectorAll('.ap-button').map(b => [чисто(b.textContent), b.querySelector('svg').getAttribute('data-i'), b.className.replace('ap-button', '').trim(), b.getAttribute('aria-busy') || '']);
// строка на экране: имя | подписи | число
const строка = r => [т2(r, '.ap-name'), ...r.querySelectorAll('.ap-sub').map(x => чисто(x.textContent)), т2(r, '.ap-value')].filter(Boolean).join(' | ');
const т2 = (r, s) => { const e = r.querySelector(s); return e ? чисто(e.textContent) : ''; };
const строки = (где = '#fbBRep') => q(где).querySelectorAll('.ap-row').map(строка);
const нажать = async имя => { const b = Р().querySelectorAll('button').find(x => чисто(x.textContent).startsWith(имя)); if(!b) return 'нет кнопки'; b.click(); await тихо(); };
const долг = () => т('#finDayCard [data-f="d.debt_b"]');
const файл = async f => { const i = document.body.children.find(x => x.type === 'file'); i.files = [f]; i.onchange(); await тихо(); await new Promise(r => setImmediate(r)); await тихо(); return i; };
async function открыть(имя, off = 0){
  Object.assign(FB, {months: {}, at: {}, flight: {}, bRep: '', bRepErr: '', bRepOpen: false, bDebt: false}); ACC_VIEW = 'finb'; DAY_OFFSET = off; ОТВЕТЫ = []; ШАГИ = []; отдача = []; прокрутка = [];
  const b = structuredClone(F.книги[имя]); FB.months[b.month] = b; FB.at[b.month] = Date.now(); FB.applied = FB.seq;
  await accFinB(); await тихо();
}
(async () => {
  const out = {}; let o;
  // каждое состояние — как на экране
  for(const k of Object.keys(F.книги)){ await открыть(k); o = out['вид ' + k] = {строки: строки(), кнопки: кнопки()}; if(await нажать('Разница') !== 'нет кнопки') o.из_чего = строки('#fbBRepList'); }
  // пока книга не пришла
  FB.months = {}; accFinB(); out.без_книги = [строки(), долг(), ШАГИ.map(x => x[1])];
  // место на плашке: под «Долг», внутри той же карточки
  await открыть('спор'); out.место = [!!q('#finDayCard #fbBRep'), q('#finDayCard').children.map(x => x.id || чисто(x.textContent).slice(0, 5)), q('#finDayCard > button').getAttribute('onclick')];
  // загрузка
  await открыть('нет'); await нажать('Загрузить'); const i = document.body.children.find(x => x.type === 'file');
  o = out.загрузка = {выбор: [i.type, /\.xlsx/.test(i.accept) && /\.xls,/.test(i.accept) && /\.pdf/.test(i.accept) && /\.csv/.test(i.accept), /image/.test(i.accept)], запросов: ШАГИ.length};
  i.value = 'x'; const f0 = {name: 'Отчёт дек.xlsx', size: 7, raw: 'отчёт'}; await файл(f0);
  o.ушло = ШАГИ.slice(); o.читаю = кнопки(); await нажать('Читаю'); await файл(f0); o.второй_раз = ШАГИ.length;
  await ответ({ok: true, book: F.книги.спор}); o.итог = [строки()[1], кнопки().map(b => b[0]), долг(), отдача, прокрутка]; o.поле = i.value; o.один = document.body.children.filter(x => x.type === 'file').length;
  await нажать('Загрузить'); o.поле_одно = document.body.children.filter(x => x.type === 'file').length;
  // галочка
  await открыть('спор'); FB.months['2026-11'] = {month: '2026-11', days: []}; q('#apScroll').scrollTop = 160; o = out.галочка = {до: долг()};
  await нажать('Согласовать'); o.ушло = ШАГИ.map(x => [x[0], x[1], {...x[2], id: x[2].id === F.книги.спор.barra.id}]); o.едет = кнопки(); await нажать('Отклонить'); await нажать('Согласовать'); await нажать('Загрузить'); o.запросов = ШАГИ.length;
  await ответ({ok: true, book: F.книги.согласован}); o.после = [строки()[1], кнопки().map(b => b[0]), долг()]; o.видно = [q('#finDayCard [data-f="d.debt_b"]').classList.contains('ap-bump'), прокрутка, отдача.slice()]; o.месяцы = Object.keys(FB.months);
  // отмена
  await нажать('Отменить'); o = out.отмена = {ушло: ШАГИ.slice(-1)[0][2].say, едет: кнопки()}; await ответ({ok: true, book: F.книги.спор}); o.после = [кнопки().map(b => b[0]), долг()];
  // крестик: долг тот же — прыгать нечему
  await открыть('спор'); await нажать('Отклонить'); o = out.крестик = {ушло: ШАГИ[0][2].say, едет: кнопки()}; await ответ({ok: true, book: F.книги.отклонён});
  o.после = [строки()[1], кнопки().map(b => b[0]), долг(), q('#finDayCard [data-f="d.debt_b"]').classList.contains('ap-bump')];
  // отказы
  out.отказы = {};
  for(const [k, p] of Object.entries({photo: {error: 'photo'}, scan: {error: 'scan'}, locked: {error: 'locked'}, unreadable: {error: 'unreadable'}, no_rows: {error: 'no_rows'}, no_balance: {error: 'no_balance'}, старше: F.старше, рано: F.рано, сеть: null})){
    await открыть('совпало'); await нажать('Загрузить'); await файл(f0); await ответ(p, true); out.отказы[k] = [т('#fbBRep [role=alert]'), строки()[1], кнопки().map(b => b[0]), отдача];
  }
  await открыть('нет'); await нажать('Загрузить'); await файл({name: 'б', size: 750001, raw: ''}); out.большой = [т('#fbBRep [role=alert]'), ШАГИ.length, кнопки().map(b => b[3])];
  await файл({name: 'б', size: 5, битый: 1}); out.битый = [т('#fbBRep [role=alert]'), ШАГИ.length];
  await файл(f0); out.снова = [т('#fbBRep [role=alert]'), ШАГИ.length]; await ответ({ok: true, book: F.книги.совпало});
  await открыть('нет'); await нажать('Загрузить'); await файл(f0); await ответ({error: 'photo'}, true); accFinB(); await тихо(); out.зашли_снова = т('#fbBRep [role=alert]');
  // пока смотрел, числа изменились: свежая книга и слова, ответ не записан
  await открыть('спор'); await нажать('Согласовать'); await ответ({error: 'changed', book: F.книги.меньше}, true); out.изменилось = [т('#fbBRep [role=alert]'), строки()[3], долг(), кнопки().map(b => b[0])];
  await открыть('спор'); await нажать('Согласовать'); await ответ(null, true); out.сеть_ответ = [т('#fbBRep [role=alert]'), кнопки().map(b => b[0]), долг()];
  // ушли раньше ответа — чужую страницу не трогает, книга в памяти новая
  await открыть('спор'); await нажать('Согласовать'); accOpen('finsafe'); await ответ({ok: true, book: F.книги.согласован}); out.ушли = [q('#accMid').textContent, т('#accSub'), FB.months['2026-12'].barra.state, FB.bRep, прокрутка];
  // листнули день, пока ехало: строка дня — та, что открыта
  await открыть('спор', 1); await нажать('Согласовать'); DAY_OFFSET = 2; await ответ({ok: true, book: F.книги.согласован}); out.листнули = долг();
  // свежая книга пришла сама (fbPaint) — плашка по ней
  await открыть('спор'); FB.months['2026-12'] = structuredClone(F.книги.согласован); fbPaint(); out.сама = кнопки().map(b => b[0]);
  // дни и месяц после согласования
  await открыть('согласован', 2); out.день25 = строки('#finDayBody').filter(s => /Счёт|Заявка|Поправка|Долг после/.test(s));
  await открыть('согласован', 1); out.день26 = строки('#finDayBody').filter(s => /Счёт|Заявка|Поправка|Долг после/.test(s));
  await открыть('спор', 2); out.день25_до = строки('#finDayBody').filter(s => /Счёт|Заявка|Поправка|Долг после/.test(s));
  FB.bDebt = false; const m = document.createElement('div'); m.id = 'm1'; document.body.appendChild(m);
  m.innerHTML = fbBDebtHtml(F.книги.согласован); out.месяц = строки('#m1'); m.innerHTML = fbBDebtHtml(F.книги.спор); out.месяц_до = строки('#m1').slice(0, 5);
  m.innerHTML = fbBDebtHtml(F.книги['поправка в пустой день']); out.пустой_день = строки('#m1').filter(s => /^23/.test(s));
  out.имя = [fbBRepHtml({barra: {...F.книги.спор.barra, state: 'ask', items: []}}).includes('undefined'), fbBRepHtml(null).includes('Загрузить')];
  process.stdout.write(JSON.stringify(out));
})().catch(e => { process.stderr.write(String(e && e.stack || e)); process.exit(3); });
"""

ФУНКЦИИ = ("escS", "pluralize", "fbFmt", "fbDayT", "fbBook", "fbDayOf", "fbApply", "fbDropFrom", "fbStale", "fbLoad", "accDay", "apAmt", "apRow", "apEmpty", "apMount", "accFinB", "fbDayReload",
           "fbBCardInner", "fbBRepErr", "fbBRepDay", "fbBRepItem", "fbBRepHtml", "fbBRepPaint", "fbBRepToggle", "fbBRepPick", "fbBRepSend", "fbBRepSay", "fbBRepGo",
           "fbBDebtToggle", "fbBParts", "fbBMvOf", "fbBBodyHtml", "fbBDebtHtml", "fbBDays")


def _функция(src, имя):
    m = re.search(r"^(?:async )?function " + re.escape(имя) + r"\(", src, re.M)
    if not m: raise ValueError("нет функции " + имя)
    s = src[m.start():]
    первая = s.split("\n", 1)[0]
    return первая if re.search(r"\}\s*(//.*)?$", первая) and первая.count("{") == первая.count("}") else s[:s.index("\n}\n") + 2]


def страница(данные, src):
    """→ (что вышло, ошибка)."""
    try:
        куски = [re.search(r"^const MONTHS_GEN = \[.*?\];\n", src, re.S | re.M).group(0), re.search(r"^const FB_BREP_ERR = \{.*?\};\n", src, re.S | re.M).group(0),
                 re.search(r"^let _fbBRepIn = .*$", src, re.M).group(0)] + [_функция(src, f) for f in ФУНКЦИИ]
    except (ValueError, AttributeError) as e:
        return None, f"куски страницы не найдены: {e}"
    with tempfile.TemporaryDirectory() as tmp:
        f, d = os.path.join(tmp, "t.js"), os.path.join(tmp, "d.json")
        open(f, "w", encoding="utf-8").write(JS.replace("/*КУСКИ*/", "\n".join(куски)))
        json.dump(данные, open(d, "w", encoding="utf-8"))
        r = subprocess.run(["node", f, os.path.join(КОРЕНЬ, "tools", "mini_dom.js"), d], capture_output=True, text=True, timeout=60)
    return (json.loads(r.stdout), "") if not r.returncode else (None, r.stderr[-900:])


def сверка_страницы(o):
    раздел("── Г. Страница ──────────────────────────────────────────────────")
    шапка = "Отчёт Барракуды"
    ЗАГРУЗИТЬ, ОТМЕНИТЬ = ["Загрузить", "upload", "", ""], ["Отменить", "rotate-ccw", "", ""]
    НЕТ, ДА = ["Отклонить", "x", "ap-danger", ""], ["Согласовать", "check", "ap-primary", ""]
    вид = lambda k: (o["вид " + k]["строки"][1:], o["вид " + k]["кнопки"], o["вид " + k].get("из_чего"))        # noqa: E731
    eq("Г1 отчёта не было — одна строка и «Загрузить»", (o["вид нет"]["строки"],) + вид("нет")[1:], ([шапка], [ЗАГРУЗИТЬ], None))
    eq("Г1 на плашке «Долг», под ним", o["место"], [True, ["", "Долг ", "fbBRep"], "fbBDebtToggle()"])
    eq("Г1 книги ещё нет — плашка на месте", o["без_книги"], [[шапка], "—", ["/book"]])
    eq("Г2 совпало", вид("совпало"), (["По отчёту на 26 декабря | Совпадает | 164 560 AED"], [ЗАГРУЗИТЬ], None))
    eq("Г2 не сошлось: их, наш, разница, крестик и галочка; разница раскрывается — из чего", вид("спор"),
       (["По отчёту на 26 декабря | 183 210 AED", "У нас на 26 декабря | 164 560 AED", "Разница | +18 650 AED"], [ЗАГРУЗИТЬ, НЕТ, ДА],
        ["Оплата · 19 декабря | в отчёте нет · у нас 18 000 | +18 000 AED", "Возврат · 22 декабря | в отчёте 600 · у нас нет | −600 AED",
         "Счёт · 25 декабря | в отчёте 28 550 · у нас 27 300 | +1 250 AED"]))
    eq("Г2 долг меньше нашего — с минусом", (вид("меньше")[0][2], вид("меньше")[2]), ("Разница | −1 020 AED",
       ["Долг на начало 8 декабря | в отчёте 83 600 · у нас 84 300 | −700 AED", "Счёт · 24 декабря | в отчёте 19 380 · у нас 19 700 | −320 AED"]))
    eq("Г2 итог отчёта не равен строкам", вид("итог")[2], ["Итог отчёта | написано 165 337 · по строкам 164 560 | +777 AED"])
    eq("Г2 закупок ещё нет в отчёте: сколько и с какого дня", (вид("ждут шесть")[0][1], вид("согласован, ждут")[0]),
       ("У нас на 26 декабря | без 6 заявок с 20 декабря · 76 580 | 89 980 AED", ["По отчёту на 26 декабря | Согласовано | без 6 заявок с 20 декабря · 76 580 | 114 970 AED"]))
    eq("Г2 ждут две — днями; месяц один — назван один раз", [вид(k)[0][1].split(" | ")[1] for k in ("ждут две", "ждут две, стык")],
       ["без заявок 25 и 26 декабря · 41 900", "без заявок 31 декабря и 1 января · 41 900"])
    eq("Г2 согласован", вид("согласован"), (["По отчёту на 26 декабря | Согласовано | 183 210 AED"], [ЗАГРУЗИТЬ, ОТМЕНИТЬ], None))
    eq("Г2 отклонён", вид("отклонён"), (["По отчёту на 26 декабря | Отклонено · разница +18 650 | 183 210 AED"], [ЗАГРУЗИТЬ, ОТМЕНИТЬ], None))
    eq("Г2 дыр в тексте нет", o["имя"], [False, True])
    з = o["загрузка"]
    eq("Г3 выбор файла: документы, а не снимки; ничего не ушло", (з["выбор"], з["запросов"]), (["file", True, False], 0))
    eq("Г3 файл ушёл как есть, за открытый месяц", з["ушло"], [["POST", "/barra", {"name": "Отчёт дек.xlsx", "data": base64.b64encode("отчёт".encode()).decode(), "month": МЕС, "as": "Т"}]])
    eq("Г3 «Читаю…», второй раз не уходит", (з["читаю"], з["второй_раз"]), ([["Читаю…", "loader-circle", "", "true"]], 1))
    eq("Г3 пришло — на плашке их число и вопрос, страница не прыгает", з["итог"], ["По отчёту на 26 декабря | 183 210 AED", ["Загрузить", "Отклонить", "Согласовать"], "164 560", ["success"], []])
    eq("Г3 поле пустеет — тот же файл можно выбрать ещё раз; поле одно", (з["поле"], з["один"], з["поле_одно"]), ("", 1, 1))
    г = o["галочка"]
    eq("Г4 галочка: ответ с разницей, на которую смотрели; одно нажатие — один запрос", (г["ушло"], г["запросов"]),
       ([["POST", "/barra/say", {"id": True, "say": "yes", "diff": 18650, "month": МЕС, "as": "Т"}]], 1))
    eq("Г4 крутится нажатая кнопка", г["едет"], [ЗАГРУЗИТЬ, НЕТ, ["Согласовать", "loader-circle", "ap-primary", "true"]])
    eq("Г4 долг на плашке — как в отчёте, и его видно", (г["до"], г["после"], г["видно"]),
       ("164 560", ["По отчёту на 26 декабря | Согласовано | 183 210 AED", ["Загрузить", "Отменить"], "183 210"], [True, [0], ["success"]]))
    eq("Г4 остальные месяцы из памяти выброшены", г["месяцы"], [МЕС])
    eq("Г4 отмена — долг прежний, снова вопрос", o["отмена"], {"ушло": "undo", "едет": [ЗАГРУЗИТЬ, ["Отменить", "loader-circle", "", "true"]], "после": [["Загрузить", "Отклонить", "Согласовать"], "164 560"]})
    eq("Г5 крестик — долг прежний", o["крестик"], {"ушло": "no", "едет": [ЗАГРУЗИТЬ, ["Отклонить", "loader-circle", "ap-danger", "true"], ДА],
       "после": ["По отчёту на 26 декабря | Отклонено · разница +18 650 | 183 210 AED", ["Загрузить", "Отменить"], "164 560", False]})
    прежний = ["По отчёту на 26 декабря | Совпадает | 164 560 AED", ["Загрузить"], ["error"]]
    eq("Г6 не прочитали — причина словами, прежний отчёт на месте", o["отказы"], {k: [t] + прежний for k, t in {
        "photo": "Это снимок — нужен документ, Excel или PDF", "scan": "В PDF только снимок — нужна таблица", "locked": "Файл под паролем", "unreadable": "Не удалось прочитать файл",
        "no_rows": "В файле нет таблицы со счетами", "no_balance": "В файле нет остатка долга", "старше": "Уже согласован отчёт на 26 декабря",
        "рано": "Отчёт на 5 декабря, а учёт — с 8 декабря", "сеть": "Не удалось загрузить отчёт"}.items()})
    eq("Г6 большой и битый файл — без запроса; следующий стирает отказ", (o["большой"], o["битый"], o["снова"]), (["Файл больше 750 КБ", 0, [""]], ["Не удалось прочитать файл", 0], [None, 1]))
    import barra_report as br
    предел = int(re.search(r"file\.size > (\d+)\)", open(СТРАНИЦА, encoding="utf-8").read()).group(1))
    eq("Г6 предел один на странице и на сервере, и такой файл проходит в запрос на 1 МБ", (предел, len(base64.b64encode(bytes(предел))) + 2000 < 1024 ** 2), (br.MAX_BYTES, True))
    eq("Г6 зашли на страницу снова — отказа нет", o["зашли_снова"], None)
    eq("Г6 числа изменились — свежие и слова", o["изменилось"], ["Числа изменились — проверьте ещё раз", "Разница | −1 020 AED", "164 560", ["Загрузить", "Отклонить", "Согласовать"]])
    eq("Г6 ответ не дошёл — вопрос на месте", o["сеть_ответ"], ["Не удалось записать", ["Загрузить", "Отклонить", "Согласовать"], "164 560"])
    eq("Г7 ушли раньше ответа — чужая страница цела, книга новая", o["ушли"], ["другая страница", "чужая", "agreed", "", []])
    eq("Г7 листнули день — долг открытого дня; книга обновилась сама — плашка по ней", (o["листнули"], o["сама"]), ("151 210", ["Загрузить", "Отменить"]))
    eq("Г8 день по счёту: «Счёт Барракуды» и сколько было по заявке", (o["день25"], o["день25_до"]),
       (["Счёт Барракуды | по заявке 27 300 | 28 550 AED", "Долг после дня | долг вырос на 28 550 | 151 210 AED"], ["Заявка Барракуде | 27 300 AED", "Долг после дня | долг вырос на 27 300 | 149 960 AED"]))
    eq("Г8 день отчёта: поправка строкой, движение долга — с ней", o["день26"], ["Счёт Барракуды | 14 600 AED", "Поправка по отчёту | +17 400 AED", "Долг после дня | долг вырос на 32 000 | 183 210 AED"])
    eq("Г8 месяц: строки сходятся в долг; без согласия поправки нет", (o["месяц"][:7], o["месяц_до"]),
       (["На начало месяца | 84 300 AED", "Заказали за месяц | +139 510 AED", "Оплатили за месяц | −58 000 AED", "Поправка по отчёту | +17 400 AED", "Должны сейчас | 183 210 AED",
         "26 декабря | заказали 14 600 · поправка +17 400 | 183 210 AED", "25 декабря | заказали 28 550 | 151 210 AED"],
        ["На начало месяца | 84 300 AED", "Заказали за месяц | +138 260 AED", "Оплатили за месяц | −58 000 AED", "Должны сейчас | 164 560 AED", "26 декабря | заказали 14 600 | 164 560 AED"]))
    eq("Г8 день, где была только поправка, в списке есть", o["пустой_день"], ["23 декабря | поправка −500 | 127 460 AED"])


# ── Д. Порчи ─────────────────────────────────────────────────────────────
# (что испортили, где, было, стало); где: page — owner/index.html, иначе — модуль сервера.
ПОРЧИ = [
    ("день и месяц местами не переставляем", "barra_report", "                if (a, b) == M:\n", "                if False:\n"),
    ("нет остатка — считаем нулём", "barra_report", '        raise Bad("no_balance")\n', "        closing = 0.0\n"),
    ("строка «Total» — счёт", "barra_report", 'SUM = re.compile(r"\\btotal\\b|итого|всего", re.I)', 'SUM = re.compile("нет такого")'),
    ("голые суммы внизу — счета", "barra_report", 'and abs(a - sum(b["sum"] for b in bills)) < 1)', "and False)"),
    ("из книги берём первый отчёт", "barra_report", 'rep = max(enumerate(found), key=lambda x: (x[1]["day"], x[0]))[1]', "rep = found[0]"),
    ("«на 30 ноября» — не утро 1 декабря", "barra_report", 'CLOSE.search(c.v):\n                n = next(', 'CLOSE.search(c.v) and False:\n                n = next('),
    (".xls: сотые доли RK", "doc_cells", "return f / 100 if v & 1 else f", "return f"),
    (".xls: строка через границу записи", "doc_cells", "                p, o = p + 1, 1\n", "                p, o = p + 1, 0\n"),
    ("PDF под паролем читаем", "doc_cells", '                if "Encrypt" in t:\n                    raise Bad("locked")\n                self.root = t.get("Root")', '                self.root = t.get("Root")'),
    ("распакованное не меряем", "doc_cells", ".infolist()) > MAX_UNZIP:\n", ".infolist()) < 0:\n"),
    ("закупки после последнего счёта — расхождение", "barra_report", "if t is None and day >= last_bill:", "if False:"),
    ("оплату другим днём не узнаём", "barra_report", "_gap(x, d) <= 7]", "_gap(x, d) <= 0]"),
    ("две оплаты одной суммой не узнаём", "barra_report", "            if run:\n", "            if False:\n"),
    ("счёт другим днём — другая закупка", "barra_report", "k > 3 or rel > 0.35", "k > 0 or rel > 0.35"),
    ("поправка вместе со счетами", "barra_report", '.get("fix") or 0) + diff - billed', '.get("fix") or 0) + diff'),
    ("округление каждого счёта само по себе", "barra_report", "r = round(run + s) - round(run)", "r = round(s)"),
    ("второе согласие забывает нулевые дни", "barra_report", "            orders.setdefault(day, now[day])\n", "            pass\n"),
    ("согласованное показываем снова", "barra_report", "        if x in said:\n", "        if False:\n"),
    ("поправка не идёт в долг", "finance_calc", "pay_b_extra - pay_rp + debt_fix", "pay_b_extra - pay_rp"),
    ("месяц без поправки", "finance_calc", "fixed=_i(t['debt_fix'])", "fixed=0"),
    ("закупка дня — мимо счёта", "finance_routes", 'ordered=ordered, ordered_extra=pu["ordered_extra"], kept', 'ordered=pu["ordered"], ordered_extra=pu["ordered_extra"], kept'),
    ("«Анализ» — мимо счёта", "finance_routes", "    bills = br.orders_of(await db.fin_barra_agreed())\n", "    bills = {}\n"),
    ("сверка — мимо счёта", "finance_routes", 'debt_fix=fixes.get(d, 0),\n                         ordered=br.day_order(bills.get(d)', 'debt_fix=fixes.get(d, 0),\n                         ordered=br.day_order(None'),
    ("счёт не помечен", "finance_routes", "ordered_bill=d in bills", "ordered_bill=False"),
    ("отклонено — навсегда", "finance_routes", 'no.get("diff") == c["diff"] else "ask"', 'True else "ask"'),
    ("тот же файл — новый отчёт", "finance_routes", 'if last and last.get("digest") == rep["digest"]:', "if False:"),
    ("загрузка снова не спрашивает", "finance_routes", '{"at": now, "by": who, "name": name}, unset=["no"])', '{"at": now, "by": who, "name": name})'),
    ("старый отчёт принят", "finance_routes", 'if rep["day"] < last_ok:', "if False:"),
    ("отчёт до учёта принят", "finance_routes", 'if отказ := await _before_start(rep["day"]):\n        return _json({**отказ, "day": rep["day"]}, 409)', "if отказ := None:\n        return _json({}, 409)"),
    ("разницу не сверяем", "finance_routes", 'c["match"] or c["diff"] != diff', 'c["match"]'),
    ("заявки дня не запомнены", "finance_routes", '"ids": list(purch[d]["by_id"])', '"ids": []'),
    ("отмена снимает согласие, а не крестик", "finance_routes", 'for k in ("no", "ok") if doc.get(k)', 'for k in ("ok", "no") if doc.get(k)'),
    ("следующий месяц не пересчитан", "finance_routes", '            await _touch(min(since, c["from"])[:7])\n', ""),
    ("отмена молча", "finance_routes", '    if moved:\n        await backdate.notify(doc["day"]', '    if say == "yes":\n        await backdate.notify(doc["day"]'),
    ("большой файл читаем", "finance_routes", "    if len(raw) > br.MAX_BYTES:\n", "    if False:\n"),
    ("второе нажатие уходит", "page", "  if(FB.bRep) return;\n  FB.bRep = what;", "  FB.bRep = what;"),
    ("ушли — а страница трогает чужую", "page", "  if(ACC_VIEW !== 'finb' || !document.getElementById('fbBRep')) return;\n", ""),
    ("старые месяцы остаются", "page", "fbApply(book); fbDropFrom('', book.month); }", "fbApply(book); }"),
    ("долг подпрыгивает и без перемены", "page", "if(now && was && now.text !== was.text)", "if(now)"),
    ("изменившийся долг не показан", "page", "    if(box && box.scrollTop) box.scrollTo({top: 0, behavior: 'smooth'});\n", ""),
    ("большой файл уходит", "page", "    if(file.size > 750000) throw {payload: {error: 'too_big'}};\n", ""),
    ("отказ висит после входа", "page", "FB.edit = null; FB.bRepErr = '';", "FB.edit = null;"),
    ("отказ висит после следующего файла", "page", "FB.bRep = what; FB.bRepErr = ''; fbBRepPaint();", "FB.bRep = what; fbBRepPaint();"),
    ("поле файла не очищено", "page", ".finally(() => { _fbBRepIn.value = ''; })", ""),
    ("движение дня без поправки", "page", "move: n(d.ordered) - pay + n(d.debt_fix)", "move: n(d.ordered) - pay"),
    ("день по счёту назван заявкой", "page", "${d.ordered_bill ? 'Счёт Барракуды' : 'Заявка Барракуде'}", "Заявка Барракуде"),
    ("день с одной поправкой пропал", "page", "(x.ordered || x.pay || x.debt_fix)", "(x.ordered || x.pay)"),
    ("причина отказа не названа", "page", "FB_BREP_ERR[p.error] || otherwise", "otherwise"),
    ("закупки, которых ещё нет, не названы", "page", "{sub: less})", "{})"),
    ("стык месяцев назван одним", "page", "рядом = k > 1 && wait[0].day.slice(0, 7) === wait[1].day.slice(0, 7);", "рядом = k > 1;"),
    ("разница без знака", "page", "apAmt(r.diff, {sign: plus,", "apAmt(r.diff, {sign: '',"),
    ("чужая разница в ответе", "page", "({id: r.id, say, diff: r.diff})", "({id: r.id, say, diff: 0})"),
    ("отчёт не перерисован со свежей книгой", "page", "function fbBRepPaint(){\n", "function fbBRepPaint(){\n  if(!FB.bRep && !FB.bRepErr && !FB.bRepOpen) return;\n"),
]


def подменить(модуль, было, стало):
    """Модуль сервера с порчей — раньше, чем его возьмут остальные."""
    путь = os.path.join(КОРЕНЬ, модуль + ".py")
    src = open(путь, encoding="utf-8").read()
    if src.count(было) != 1:
        raise SystemExit(f"порча не ложится: {src.count(было)} раз — {было[:60]!r}")
    m = types.ModuleType(модуль)
    m.__file__ = путь; sys.modules[модуль] = m
    exec(compile(src.replace(было, стало), путь, "exec"), m.__dict__)


def сервер_целиком(быстро=False):
    файлы(); сверка(250 if быстро else 1200); asyncio.run(сервер())
    беды, было = asyncio.run(цепочки(2 if быстро else 24))
    eq("В13 случайные цепочки: законы", беды, {})
    if not быстро: eq("В13 ходы были всякие", all(было.get(k, 0) > 8 for k in ("отчёт", "yes", "no", "undo", "оплата", "заявка")), True)


def порчи(данные):
    раздел("── Д. Порчи ─────────────────────────────────────────────────────")
    src = open(СТРАНИЦА, encoding="utf-8").read()

    def проверить(i):
        """→ (провалы, упала ли)."""
        имя, где, было, стало = ПОРЧИ[i]
        if где != "page":
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--порча", str(i)], capture_output=True, text=True, timeout=300)
            return (json.loads(r.stdout.splitlines()[-1]), "") if not r.returncode else ([], (r.stderr or r.stdout)[-300:])
        if src.count(было) != 1: return [], f"не ложится: {src.count(было)} раз"
        o, e = страница(данные, src.replace(было, стало))
        return ([], e) if e else (o, "")
    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(проверить, range(len(ПОРЧИ))))
    не_пойманы = []
    for (имя, где, *_), (r, e) in zip(ПОРЧИ, вышло):
        if где == "page" and not e:
            ТИХО[0], было = True, FAIL[:]
            FAIL.clear()
            try: сверка_страницы(r)
            except Exception as x: e = repr(x)        # noqa: BLE001
            r = FAIL[:]; FAIL[:] = было; ТИХО[0] = False
        поймана = bool(r) and not e
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (f"упало, а не поймано — {e}" if e else "; ".join(r)[:150] or "не заметили"))
        if not поймана: не_пойманы.append(имя)
    return не_пойманы


def main():
    if "--порча" in sys.argv:
        ТИХО[0] = True
        _, модуль, было, стало = ПОРЧИ[int(sys.argv[sys.argv.index("--порча") + 1])]
        подменить(модуль, было, стало)
        сервер_целиком(быстро=True)
        print(json.dumps(FAIL, ensure_ascii=False))
        return 0
    сервер_целиком()
    данные = asyncio.run(ответы())
    o, e = страница(данные, open(СТРАНИЦА, encoding="utf-8").read())
    eq("Г0 страница исполнилась", e, "")
    if o: сверка_страницы(o)
    пунктов = ВСЕГО[0]
    if FAIL:
        print(f"\nНЕ СОШЛОСЬ: {len(FAIL)} из {пунктов} — {FAIL}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {пунктов} пунктов (без порч)")
        return 0
    if мимо := порчи(данные):
        print(f"\nНЕ ПОЙМАНЫ ({len(мимо)}): {мимо}")
        return 1
    print(f"\nВСЁ СОШЛОСЬ: {пунктов} пунктов, порч {len(ПОРЧИ)}, все пойманы")
    return 0


if __name__ == "__main__":
    sys.exit(main())
