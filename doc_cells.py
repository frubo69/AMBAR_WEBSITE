"""Документ → листы, лист → строки, строка → ячейки с местом слева направо.

Нужен отчёту Барракуды (barra_report.py): владелец грузит его «документом» (27 дек
2026), а каким — решает их бухгалтер: книгой Excel, старым .xls, таблицей из
программы учёта или PDF. Читаем здесь всё, где есть текст; библиотек для .xls и PDF
на сервере нет, поэтому оба разбираются тут же, ровно настолько, насколько нужно
таблице: значения ячеек и где они стоят.

    sheets(raw) → [Sheet(name, rows)], rows — список строк, строка — [Cell(v, x0, x1)]
        v  — str | float | datetime; пустых ячеек нет;
        x0, x1 — у таблиц номер колонки и номер + 1, у PDF — точки листа.

    Bad(code): photo — картинка, а не документ; locked — PDF под паролем;
               scan — в PDF нет текста (снимок листа); unreadable — остальное.

Чистый код: ни базы, ни сети, ни файлов.
"""
from __future__ import annotations

import csv
import io
import re
import struct
import zipfile
import zlib
from datetime import datetime, timedelta
from html.parser import HTMLParser
from typing import NamedTuple

MAX_ROWS = 6000            # отчёт за год — сотни строк; больше — не наш документ
MAX_COLS = 80
MAX_UNZIP = 100_000_000    # отчёт в распакованном виде — единицы мегабайт


class Bad(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Cell(NamedTuple):
    v: object
    x0: float
    x1: float


class Sheet(NamedTuple):
    name: str
    rows: list


def kind(raw: bytes) -> str:
    """Что за файл — по первым байтам, а не по имени: у присланного из мессенджера
    имя бывает без расширения или с чужим."""
    head = raw[:16]
    if head[:4] == b"PK\x03\x04":
        return "xlsx"
    if b"%PDF-" in raw[:1024]:
        return "pdf"
    if head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
        return "xls"
    if (head[:3] == b"\xff\xd8\xff" or head[:8] == b"\x89PNG\r\n\x1a\n" or head[:4] in (b"GIF8", b"II*\x00", b"MM\x00*")
            or (head[:4] == b"RIFF" and raw[8:12] == b"WEBP")
            or (raw[4:8] == b"ftyp" and raw[8:12] in (b"heic", b"heix", b"hevc", b"heif", b"mif1", b"msf1", b"avif"))):
        return "photo"
    start = raw[:4096].lstrip(b"\xef\xbb\xbf \t\r\n").lower()
    if start[:1] == b"<" and re.search(rb"<(table|html|\?xml|workbook)", start):
        return "html"
    return "text"


def sheets(raw: bytes) -> list:
    k = kind(raw)
    if k == "photo":
        raise Bad("photo")
    try:
        out = {"xlsx": _xlsx, "pdf": _pdf, "xls": _xls, "html": _html, "text": _text}[k](raw)
    except Bad:
        raise
    except Exception as e:                        # noqa: BLE001 — битый файл не должен ронять ручку
        raise Bad("unreadable") from e
    return [s for s in out if s.rows]


def _row(vals) -> list:
    out = []
    for i, v in enumerate(list(vals)[:MAX_COLS]):
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, str):
            v = " ".join(v.replace("\u00a0", " ").replace("\u202f", " ").split())
            if not v:
                continue
        elif isinstance(v, (int, float)):
            v = float(v)
            if v != v:
                continue
        elif not isinstance(v, datetime):
            if hasattr(v, "year") and hasattr(v, "month"):              # date без времени
                v = datetime(v.year, v.month, v.day)
            else:
                v = str(v)
        out.append(Cell(v, float(i), i + 1.0))
    return out


# ── .xlsx ───────────────────────────────────────────────────────────────
def _xlsx(raw: bytes) -> list:
    from openpyxl import load_workbook
    if sum(i.file_size for i in zipfile.ZipFile(io.BytesIO(raw)).infolist()) > MAX_UNZIP:
        raise Bad("unreadable")
    wb = load_workbook(io.BytesIO(raw), data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        if getattr(ws, "sheet_state", "visible") != "visible" or not hasattr(ws, "iter_rows"):
            continue
        # Чужие программы пишут в файл неверный размер листа — по нему openpyxl
        # отдал бы одну ячейку вместо таблицы.
        if hasattr(ws, "reset_dimensions"):
            ws.reset_dimensions()
        rows = []
        for r in ws.iter_rows(values_only=True):
            rows.append(_row(r))
            if len(rows) >= MAX_ROWS:
                break
        while rows and not rows[-1]:
            rows.pop()
        out.append(Sheet(str(ws.title or ""), rows))
    return out


# ── .csv / .txt ─────────────────────────────────────────────────────────
def _decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw[:400].count(b"\x00") > 20:
        raise Bad("unreadable")                    # двоичный файл, не текст
    for enc in ("utf-8-sig", "cp1251"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1")


def _text(raw: bytes) -> list:
    txt = _decode(raw)
    lines = [ln for ln in txt.splitlines() if ln.strip()][:40]
    if not lines:
        return []
    delim = max(("\t", ";", ",", "|"), key=lambda d: sum(min(ln.count(d), 12) for ln in lines))
    if not any(delim in ln for ln in lines):
        return []
    rows = []
    for r in csv.reader(io.StringIO(txt), delimiter=delim):
        rows.append(_row(r))
        if len(rows) >= MAX_ROWS:
            break
    return [Sheet("", rows)]


# ── Таблица HTML и «XML-таблица 2003» под именем .xls ───────────────────
class _Table(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.rows, self.row, self.buf, self.at = [], None, None, None, 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("table", "worksheet"):
            self.rows = []
            self.out.append(Sheet(str(a.get("ss:name") or ""), self.rows))
        elif tag in ("tr", "row"):
            if self.rows is None:
                self.rows = []
                self.out.append(Sheet("", self.rows))
            self.row, self.at = {}, 0
            self.rows.append(self.row)
        elif tag in ("td", "th", "cell") and self.row is not None:
            if str(a.get("ss:index") or "").isdigit():
                self.at = int(a["ss:index"]) - 1
            self.buf = []
            self.row[self.at] = self.buf
            span = str(a.get("colspan") or a.get("ss:mergeacross") or "")
            self.at += (int(span) if tag != "cell" else int(span) + 1) if span.isdigit() and int(span) < MAX_COLS else 1
        elif tag == "br" and self.buf is not None:
            self.buf.append(" ")

    def handle_endtag(self, tag):
        if tag in ("td", "th", "cell"):
            self.buf = None

    def handle_data(self, data):
        if self.buf is not None:
            self.buf.append(data)


def _html(raw: bytes) -> list:
    p = _Table()
    p.feed(_decode(raw))
    out = []
    for s in p.out:
        rows = []
        for r in s.rows[:MAX_ROWS]:
            width = max(r, default=-1) + 1
            rows.append(_row(["".join(r[i]) if i in r else None for i in range(min(width, MAX_COLS))]))
        out.append(Sheet(s.name, rows))
    return out


# ── .xls (Excel 97–2003): хранилище OLE2, внутри записи BIFF8 ───────────
def _ole(raw: bytes) -> dict:
    """Потоки хранилища по именам."""
    big = 1 << struct.unpack_from("<H", raw, 30)[0]
    small = 1 << struct.unpack_from("<H", raw, 32)[0]
    n_fat, dir0, _, cutoff, mini0, _, difat0, n_difat = struct.unpack_from("<8I", raw, 44)
    sect = lambda i: raw[(i + 1) * big:(i + 2) * big]                          # noqa: E731
    difat = list(struct.unpack_from("<109I", raw, 76))
    nxt = difat0
    for _i in range(min(n_difat, 1000)):
        if nxt >= 0xFFFFFFFC:
            break
        vals = struct.unpack(f"<{big // 4}I", sect(nxt))
        difat += vals[:-1]
        nxt = vals[-1]
    fat: list = []
    for i in [x for x in difat if x < 0xFFFFFFFC][:n_fat]:
        s = sect(i)
        fat += struct.unpack(f"<{len(s) // 4}I", s)

    def chain(i, table, get):
        out, seen = [], 0
        while i < 0xFFFFFFFC and seen <= len(table):
            out.append(get(i))
            i = table[i]
            seen += 1
        return b"".join(out)
    dirs = chain(dir0, fat, sect)
    entries = []
    for o in range(0, len(dirs) - 127, 128):
        n = struct.unpack_from("<H", dirs, o + 64)[0]
        name = dirs[o:o + max(0, n - 2)].decode("utf-16-le", "replace")
        entries.append((name, dirs[o + 66], struct.unpack_from("<I", dirs, o + 116)[0], struct.unpack_from("<I", dirs, o + 120)[0]))
    root = next((e for e in entries if e[1] == 5), None)
    mini = chain(root[2], fat, sect) if root else b""
    mfat_raw = chain(mini0, fat, sect)
    mfat = struct.unpack(f"<{len(mfat_raw) // 4}I", mfat_raw)
    out = {}
    for name, typ, start, size in entries:
        if typ == 2:
            data = chain(start, mfat, lambda i: mini[i * small:(i + 1) * small]) if size < cutoff else chain(start, fat, sect)
            out[name] = data[:size]
    return out


def _sst(parts: list) -> list:
    """Общая таблица строк. Строка, не влезшая в запись, продолжается в следующей,
    и там её первая ячейка — снова признак ширины букв."""
    out, p, o = [], 0, 8
    total = struct.unpack_from("<I", parts[0], 4)[0]
    for _ in range(total):
        if o >= len(parts[p]):
            if p + 1 >= len(parts):
                break
            p, o = p + 1, 0
        cch, flags = struct.unpack_from("<HB", parts[p], o)
        o += 3
        runs = ext = 0
        if flags & 8:
            runs = struct.unpack_from("<H", parts[p], o)[0]
            o += 2
        if flags & 4:
            ext = struct.unpack_from("<I", parts[p], o)[0]
            o += 4
        wide, text = flags & 1, []
        while cch > 0:
            room = len(parts[p]) - o
            take = min(cch, room // 2 if wide else room)
            chunk = parts[p][o:o + take * (2 if wide else 1)]
            text.append(chunk.decode("utf-16-le", "replace") if wide else chunk.decode("latin-1"))
            o += len(chunk)
            cch -= take
            if cch > 0:
                if p + 1 >= len(parts):
                    break
                p, o = p + 1, 1
                wide = parts[p][0] & 1
        skip = runs * 4 + ext
        while skip > 0:
            room = len(parts[p]) - o
            if skip <= room:
                o += skip
                break
            skip -= room
            if p + 1 >= len(parts):
                break
            p, o = p + 1, 0
        out.append("".join(text))
    return out


_DATE_FMT = set(range(14, 23)) | {27, 30, 36, 45, 46, 47, 50, 57}


def _rk(v: int) -> float:
    if v & 2:
        f = float((v >> 2) - (1 << 30) if v & 0x80000000 else v >> 2)
    else:
        f = struct.unpack("<d", b"\0\0\0\0" + struct.pack("<I", v & 0xFFFFFFFC))[0]
    return f / 100 if v & 1 else f


def _xls(raw: bytes) -> list:
    streams = _ole(raw)
    data = next((streams[k] for k in ("Workbook", "Book") if k in streams), None)
    if data is None:
        raise Bad("unreadable")
    recs, o = [], 0
    while o + 4 <= len(data):
        t, n = struct.unpack_from("<HH", data, o)
        recs.append((t, o, data[o + 4:o + 4 + n]))
        o += 4 + n
    if recs and recs[0][0] == 0x0809 and struct.unpack_from("<H", recs[0][2], 0)[0] != 0x0600:
        raise Bad("unreadable")                    # Excel 5/95 — таких файлов уже не присылают
    sst, xf, fmt, names, epoch = [], [], {}, [], datetime(1899, 12, 30)
    for i, (t, at, d) in enumerate(recs):
        if t == 0x002F:
            raise Bad("locked")
        if t == 0x00FC:
            parts = [d]
            for t2, _a, d2 in recs[i + 1:]:
                if t2 != 0x003C:
                    break
                parts.append(d2)
            sst = _sst(parts)
        elif t == 0x00E0:
            xf.append(struct.unpack_from("<H", d, 2)[0])
        elif t == 0x041E:
            idx, cch, fl = struct.unpack_from("<HHB", d, 0)
            fmt[idx] = d[5:5 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[5:5 + cch].decode("latin-1")
        elif t == 0x0022 and struct.unpack_from("<H", d, 0)[0]:
            epoch = datetime(1904, 1, 1)
        elif t == 0x0085:
            pos, vis, typ, cch, fl = struct.unpack_from("<IBBBB", d, 0)
            title = d[8:8 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[8:8 + cch].decode("latin-1")
            if typ == 0 and not vis:
                names.append((pos, title))

    def is_date(x):
        f = xf[x] if x < len(xf) else 0
        if f in _DATE_FMT:
            return True
        s = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.', "", fmt.get(f, "")).lower()
        return bool(re.search(r"[dy]", s)) and "general" not in s

    def num(v, x):
        if is_date(x) and 1 <= v < 200000:
            return epoch + timedelta(days=v)
        return v
    out = []
    for pos, title in names:
        i = next((k for k, r in enumerate(recs) if r[1] == pos), None)
        if i is None:
            continue
        grid: dict = {}
        depth, wait = 0, None
        for t, _a, d in recs[i:]:
            if t == 0x0809:
                depth += 1
            elif t == 0x000A:
                depth -= 1
                if depth <= 0:
                    break
            if depth != 1:
                continue                           # вложенная диаграмма — не ячейки листа
            if t == 0x0207 and wait:
                cch, fl = struct.unpack_from("<HB", d, 0)
                grid.setdefault(wait[0], {})[wait[1]] = d[3:3 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[3:3 + cch].decode("latin-1")
                wait = None
                continue
            if t not in (0x00FD, 0x0203, 0x027E, 0x00BD, 0x0006, 0x0204):
                continue
            r, c, x = struct.unpack_from("<HHH", d, 0)
            line = grid.setdefault(r, {})
            if t == 0x00FD:
                k = struct.unpack_from("<I", d, 6)[0]
                line[c] = sst[k] if k < len(sst) else None
            elif t == 0x0203:
                line[c] = num(struct.unpack_from("<d", d, 6)[0], x)
            elif t == 0x027E:
                line[c] = num(_rk(struct.unpack_from("<I", d, 6)[0]), x)
            elif t == 0x00BD:
                for k in range((len(d) - 6) // 6):
                    x2, v = struct.unpack_from("<HI", d, 4 + k * 6)
                    line[c + k] = num(_rk(v), x2)
            elif t == 0x0204:
                cch, fl = struct.unpack_from("<HB", d, 6)
                line[c] = d[9:9 + cch * 2].decode("utf-16-le", "replace") if fl & 1 else d[9:9 + cch].decode("latin-1")
            elif d[12:14] == b"\xff\xff":           # формула: строка идёт следующей записью, логика и ошибка — мимо
                wait = (r, c) if d[6] == 0 else None
            else:
                line[c] = num(struct.unpack_from("<d", d, 6)[0], x)
        rows = []
        for r in range(min(max(grid, default=-1) + 1, MAX_ROWS)):
            line = grid.get(r) or {}
            rows.append(_row([line.get(c) for c in range(max(line, default=-1) + 1)]))
        out.append(Sheet(title, rows))
    return out


# ── PDF: текст с местами ────────────────────────────────────────────────
class _Ref(NamedTuple):
    n: int


class _Name(str):
    pass


_WS = b" \t\r\n\x0c\x00"
_DELIM = b"()<>[]{}/%"
_TOK = re.compile(rb"[^\s\x00()<>\[\]{}/%]+")
_ESC = {110: 10, 114: 13, 116: 9, 98: 8, 102: 12}


class _Lex:
    """Слова PDF: числа, имена, строки, массивы, словари, операторы."""

    def __init__(self, b: bytes, o: int = 0):
        self.b, self.o = b, o

    def ws(self):
        b, o, n = self.b, self.o, len(self.b)
        while o < n:
            c = b[o]
            if c in _WS:
                o += 1
            elif c == 37:                          # % — пояснение до конца строки
                while o < n and b[o] not in b"\r\n":
                    o += 1
            else:
                break
        self.o = o

    def next(self):
        """→ (вид, значение); вид: v — значение, op — оператор, end."""
        self.ws()
        b, o = self.b, self.o
        if o >= len(b):
            return "end", None
        c = b[o]
        if c == 47:                                # /Имя
            m = _TOK.match(b, o + 1)
            s = m.group() if m else b""
            self.o = o + 1 + len(s)
            return "v", _Name(re.sub(rb"#([0-9A-Fa-f]{2})", lambda x: bytes([int(x.group(1), 16)]), s).decode("latin-1"))
        if c == 40:
            return "v", self._str()
        if c == 60:
            if b[o + 1:o + 2] == b"<":
                self.o = o + 2
                return "v", self._dict()
            e = b.find(b">", o)
            h = re.sub(rb"[^0-9A-Fa-f]", b"", b[o + 1:e if e > 0 else len(b)])
            self.o = (e if e > 0 else len(b)) + 1
            return "v", bytes.fromhex((h + b"0" if len(h) % 2 else h).decode())
        if c == 91:
            self.o = o + 1
            return "v", self._list(b"]")
        if c in b")]}>{":
            self.o = o + (2 if b[o:o + 2] == b">>" else 1)
            return "close", b[o:self.o]
        m = _TOK.match(b, o)
        s = m.group()
        self.o = o + len(s)
        try:
            return "v", (float(s) if b"." in s else int(s))
        except ValueError:
            pass
        if s in (b"true", b"false", b"null"):
            return "v", {b"true": True, b"false": False}.get(s)
        return "op", s

    def _str(self) -> bytes:
        b, o, out, depth = self.b, self.o + 1, bytearray(), 1
        n = len(b)
        while o < n:
            c = b[o]
            if c == 92 and o + 1 < n:
                o += 1
                c = b[o]
                if c in _ESC:
                    out.append(_ESC[c])
                elif 48 <= c <= 55:
                    m = re.match(rb"[0-7]{1,3}", b[o:o + 3])
                    out.append(int(m.group(), 8) & 255)
                    o += len(m.group()) - 1
                elif c == 13:
                    o += b[o + 1:o + 2] == b"\n"
                elif c != 10:
                    out.append(c)
            elif c == 40:
                depth += 1
                out.append(c)
            elif c == 41:
                depth -= 1
                if not depth:
                    o += 1
                    break
                out.append(c)
            else:
                out.append(c)
            o += 1
        self.o = o
        return bytes(out)

    def _list(self, end: bytes) -> list:
        out: list = []
        while True:
            t, v = self.next()
            if t == "end" or (t == "close" and v[:1] == end[:1]):
                return out
            if t == "op" and v == b"R" and len(out) >= 2 and isinstance(out[-2], int):
                out[-2:] = [_Ref(out[-2])]
            elif t == "v":
                out.append(v)

    def _dict(self) -> dict:
        it = self._list(b">>")
        return {k: v for k, v in zip(it[::2], it[1::2]) if isinstance(k, str)}


def _predict(d: bytes, p: dict) -> bytes:
    if (p.get("Predictor") or 1) < 10:
        return d
    w = max(1, (p.get("Columns") or 1) * (p.get("Colors") or 1) * (p.get("BitsPerComponent") or 8) // 8)
    out, prev = bytearray(), bytearray(w)
    for o in range(0, len(d), w + 1):
        f, line = d[o], bytearray(d[o + 1:o + 1 + w])
        for i in range(len(line)):
            a, up = line[i - 1] if i else 0, prev[i]
            line[i] = (line[i] + (0 if f == 0 else a if f == 1 else up if f == 2 else (a + up) // 2 if f == 3 else up)) & 255
        out += line
        prev = line + bytearray(w - len(line))
    return bytes(out)


class _Doc:
    """Объекты PDF. Таблице ссылок не верим: файл просматривается подряд, более
    поздняя запись объекта главнее — так читаются и дописанные, и чуть битые файлы."""

    def __init__(self, raw: bytes):
        self.raw, self.at, self.got = raw, {}, {}
        for m in re.finditer(rb"(?<!\d)(\d{1,7})\s+\d{1,5}\s+obj\b", raw):
            self.at[int(m.group(1))] = m.end()
        self.root = None
        for m in re.finditer(rb"trailer\s*<<", raw):
            t = _Lex(raw, m.end() - 2).next()[1]
            if isinstance(t, dict):
                if "Encrypt" in t:
                    raise Bad("locked")
                self.root = t.get("Root") or self.root
        for n in list(self.at):
            d = self.obj(n)
            s = d[0] if isinstance(d, tuple) and not isinstance(d, _Ref) else None
            if not isinstance(s, dict):
                continue
            if s.get("Type") == "XRef":
                if "Encrypt" in s:
                    raise Bad("locked")
                self.root = s.get("Root") or self.root
            elif s.get("Type") == "ObjStm":
                body, first = self.data(d), self.val(s.get("First")) or 0
                head = [x for x in re.findall(rb"\d+", body[:first])]
                for i in range(0, len(head) - 1, 2):
                    k = int(head[i])
                    if k not in self.at:
                        self.got[k] = _Lex(body, first + int(head[i + 1])).next()[1]

    def obj(self, n: int):
        """Объект по номеру: значение, а у потока — (словарь, где начинаются байты)."""
        if n in self.got:
            return self.got[n]
        o = self.at.get(n)
        if o is None:
            return None
        lx = _Lex(self.raw, o)
        t, v = lx.next()
        if t == "v" and isinstance(v, int):        # «12 0 R» вместо значения
            save = lx.o
            t2, v2 = lx.next()
            if t2 == "v" and lx.next() == ("op", b"R"):
                v = _Ref(v)
            else:
                lx.o = save
        if isinstance(v, dict):
            m = re.compile(rb"\s*stream\r?\n?").match(self.raw, lx.o)
            if m:
                v = (v, m.end())
        self.got[n] = v if t == "v" else None
        return self.got[n]

    def val(self, v):
        for _ in range(20):
            if not isinstance(v, _Ref):
                break
            v = self.obj(v.n)
        return v

    def dic(self, v) -> dict:
        v = self.val(v)
        if isinstance(v, tuple):
            v = v[0]
        return v if isinstance(v, dict) else {}

    def data(self, v) -> bytes:
        v = self.val(v)
        if not isinstance(v, tuple):
            return b""
        d, o = v
        n = self.val(d.get("Length"))
        if not isinstance(n, int) or n < 0 or not re.match(rb"\s*endstream", self.raw[o + n:o + n + 20]):
            e = self.raw.find(b"endstream", o)
            n = (e if e > 0 else len(self.raw)) - o
        b = self.raw[o:o + n]
        fs, ps = self.val(d.get("Filter")), self.val(d.get("DecodeParms"))
        fs = fs if isinstance(fs, list) else [fs] if fs else []
        ps = ps if isinstance(ps, list) else [ps]
        for i, f in enumerate(self.val(x) for x in fs):
            if f in ("FlateDecode", "Fl"):
                z = zlib.decompressobj()
                try:
                    b = z.decompress(b, 60_000_000)
                except zlib.error:
                    b = zlib.decompressobj(-15).decompress(b[2:], 60_000_000)
                b = _predict(b, self.dic(ps[i]) if i < len(ps) else {})
            elif f in ("ASCIIHexDecode", "AHx"):
                h = re.sub(rb"[^0-9A-Fa-f]", b"", b.split(b">")[0])
                b = bytes.fromhex((h + b"0" if len(h) % 2 else h).decode())
            elif f in ("ASCII85Decode", "A85"):
                import base64
                b = base64.a85decode(b.strip().removeprefix(b"<~").split(b"~>")[0], ignorechars=b" \t\n\r\v\x00")
            else:
                return b""                         # картинка или редкое сжатие — текста там нет
        return b


_MARK = {"space": " ", "period": ".", "comma": ",", "hyphen": "-", "minus": "-", "slash": "/", "colon": ":", "semicolon": ";",
         "parenleft": "(", "parenright": ")", "plus": "+", "equal": "=", "percent": "%", "ampersand": "&", "numbersign": "#",
         "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
         "nine": "9", "underscore": "_", "quotesingle": "'", "grave": "`", "quoteleft": "‘", "quoteright": "’", "nbspace": " ",
         "endash": "–", "emdash": "—", "at": "@", "asterisk": "*", "bar": "|", "fi": "fi", "fl": "fl"}


def _glyph(name: str) -> str:
    if len(name) == 1:
        return name
    if name in _MARK:
        return _MARK[name]
    m = re.fullmatch(r"(?:uni|u)([0-9A-Fa-f]{4,6})", name)
    return chr(int(m.group(1), 16)) if m else ""


class _Font:
    def __init__(self, doc: _Doc, f: dict):
        self.two = f.get("Subtype") == "Type0"
        self.map, self.w, self.dw = {}, {}, 0.5
        enc = doc.val(f.get("Encoding"))
        base = enc if isinstance(enc, str) else (doc.dic(enc).get("BaseEncoding") or "")
        self.codec = "mac_roman" if base == "MacRomanEncoding" else "cp1252"
        if isinstance(enc, dict):
            at = 0
            for x in doc.val(enc.get("Differences")) or []:
                if isinstance(x, (int, float)):
                    at = int(x)
                elif isinstance(x, str):
                    g = _glyph(x)
                    if g:
                        self.map[at] = g
                    at += 1
        tu = doc.data(f.get("ToUnicode")) if f.get("ToUnicode") is not None else b""
        if tu:
            self._cmap(tu)
        if self.two:
            k = doc.dic((doc.val(f.get("DescendantFonts")) or [None])[0])
            dw = doc.val(k.get("DW"))
            self.dw = (dw if isinstance(dw, (int, float)) else 1000) / 1000
            it = [doc.val(x) for x in doc.val(k.get("W")) or []]
            i = 0
            while i < len(it) - 1:
                if isinstance(it[i + 1], list):
                    for j, v in enumerate(it[i + 1]):
                        self.w[int(it[i]) + j] = (doc.val(v) or 0) / 1000
                    i += 2
                elif i + 2 < len(it):
                    for c in range(int(it[i]), min(int(it[i + 1]), int(it[i]) + 70000) + 1):
                        self.w[c] = it[i + 2] / 1000
                    i += 3
                else:
                    break
        else:
            k = 1000.0
            if f.get("Subtype") == "Type3":
                m = doc.val(f.get("FontMatrix")) or [0.001]
                k = 1 / (abs(m[0]) or 0.001)
            first = doc.val(f.get("FirstChar")) or 0
            for j, v in enumerate(doc.val(f.get("Widths")) or []):
                v = doc.val(v)
                if isinstance(v, (int, float)):
                    self.w[first + j] = v / k
            if not self.w:                         # четырнадцать встроенных шрифтов ширин не пишут
                mono = "courier" in str(f.get("BaseFont") or "").lower()
                self.dw = 0.6 if mono else 0.5
                if not mono:
                    self.w = {**{c: 0.278 for c in b" ./,:;-'()|!il"}, **{c: 0.556 for c in b"0123456789"}, 32: 0.278}

    def _cmap(self, b: bytes):
        lx, st = _Lex(b), []
        u = lambda s: s.decode("utf-16-be", "replace") if len(s) > 1 else s.decode("latin-1")   # noqa: E731
        n = lambda s: int.from_bytes(s, "big")                                                    # noqa: E731
        while True:
            t, v = lx.next()
            if t == "end":
                return
            if t == "v":
                st.append(v)
                continue
            if v == b"endbfchar":
                for a, c in zip(st[::2], st[1::2]):
                    if isinstance(a, bytes) and isinstance(c, bytes):
                        self.map[n(a)] = u(c)
            elif v == b"endbfrange":
                for a, z, c in zip(st[::3], st[1::3], st[2::3]):
                    if not (isinstance(a, bytes) and isinstance(z, bytes)):
                        continue
                    for i in range(min(n(z) - n(a), 70000) + 1):
                        if isinstance(c, list):
                            if i < len(c) and isinstance(c[i], bytes):
                                self.map[n(a) + i] = u(c[i])
                        elif isinstance(c, bytes) and c:
                            s = u(c)
                            self.map[n(a) + i] = s[:-1] + chr(min(ord(s[-1]) + i, 0x10FFFF))
            st = []

    def chars(self, s: bytes):
        """→ (буква, ширина в долях кегля, это ли код 32)."""
        if self.two:
            for i in range(0, len(s) - 1, 2):
                c = s[i] << 8 | s[i + 1]
                yield self.map.get(c, ""), self.w.get(c, self.dw), False
            return
        for c in s:
            g = self.map.get(c)
            if g is None:
                g = bytes([c]).decode(self.codec, "ignore")
            yield g, self.w.get(c, self.dw), c == 32


def _mul(a, b):
    return (a[0] * b[0] + a[1] * b[2], a[0] * b[1] + a[1] * b[3], a[2] * b[0] + a[3] * b[2], a[2] * b[1] + a[3] * b[3],
            a[4] * b[0] + a[5] * b[2] + b[4], a[4] * b[1] + a[5] * b[3] + b[5])


class _Char(NamedTuple):
    ch: str
    x0: float
    x1: float
    y: float
    size: float
    run: int                                       # номер показа текста: буквы одной ячейки идут одним


def _paint(doc: _Doc, body: bytes, res: dict, ctm, out: list, dirs: dict, fonts: dict, depth: int = 0):
    lx, st, stack = _Lex(body), [], []
    font, size, tc, tw, tz, tl, rise = None, 1.0, 0.0, 0.0, 1.0, 0.0, 0.0
    tm = lm = (1, 0, 0, 1, 0, 0)
    fd, xo = doc.dic(res.get("Font")), doc.dic(res.get("XObject"))

    def show(s):
        nonlocal tm
        if font is None or not isinstance(s, bytes):
            return
        out.append([])
        run = out[-1]
        for ch, w, sp in font.chars(s):
            m = _mul((size * tz, 0, 0, size, 0, rise), _mul(tm, ctm))
            adv = (w * size + tc + (tw if sp else 0)) * tz
            a, b = m[0], m[1]
            ln = (a * a + b * b) ** .5 or 1e-9
            run.append((ch, m[4], m[5], a / ln, b / ln, w * ln, (m[2] ** 2 + m[3] ** 2) ** .5))
            key = (round(a / ln), round(b / ln))
            dirs[key] = dirs.get(key, 0) + 1
            tm = _mul((1, 0, 0, 1, adv, 0), tm)
    while True:
        t, v = lx.next()
        if t == "end":
            return
        if t == "close":
            continue
        if t == "v":
            st.append(v)
            if len(st) > 400:
                del st[:200]
            continue
        a, st = st, []
        nums = [x for x in a if isinstance(x, (int, float)) and not isinstance(x, bool)]
        try:
            if v == b"q":
                stack.append((ctm, font, size, tc, tw, tz, tl, rise))
            elif v == b"Q" and stack:
                ctm, font, size, tc, tw, tz, tl, rise = stack.pop()
            elif v == b"cm" and len(nums) >= 6:
                ctm = _mul(tuple(nums[-6:]), ctm)
            elif v == b"BT":
                tm = lm = (1, 0, 0, 1, 0, 0)
            elif v == b"Tf" and len(a) >= 2:
                r = fd.get(a[-2])
                key = r.n if isinstance(r, _Ref) else id(r)
                if key not in fonts:
                    fonts[key] = _Font(doc, doc.dic(r)) if r is not None else None
                font, size = fonts[key], float(nums[-1])
            elif v in (b"Td", b"TD"):
                if v == b"TD":
                    tl = -nums[-1]
                tm = lm = _mul((1, 0, 0, 1, nums[-2], nums[-1]), lm)
            elif v == b"Tm" and len(nums) >= 6:
                tm = lm = tuple(nums[-6:])
            elif v == b"T*":
                tm = lm = _mul((1, 0, 0, 1, 0, -tl), lm)
            elif v == b"TL":
                tl = nums[-1]
            elif v == b"Tc":
                tc = nums[-1]
            elif v == b"Tw":
                tw = nums[-1]
            elif v == b"Tz":
                tz = nums[-1] / 100
            elif v == b"Ts":
                rise = nums[-1]
            elif v == b"Tj" and a:
                show(a[-1])
            elif v in (b"'", b'"') and a:
                if v == b'"' and len(nums) >= 2:
                    tw, tc = nums[-2], nums[-1]
                tm = lm = _mul((1, 0, 0, 1, 0, -tl), lm)
                show(a[-1])
            elif v == b"TJ" and a and isinstance(a[-1], list):
                for x in a[-1]:
                    if isinstance(x, bytes):
                        show(x)
                    elif isinstance(x, (int, float)):
                        tm = _mul((1, 0, 0, 1, -x / 1000 * size * tz, 0), tm)
            elif v == b"Do" and a and depth < 8:
                x = doc.val(xo.get(a[-1]))
                d = doc.dic(x)
                if d.get("Subtype") == "Form":
                    mt = doc.val(d.get("Matrix")) or (1, 0, 0, 1, 0, 0)
                    _paint(doc, doc.data(x), doc.dic(d.get("Resources")) or res, _mul(tuple(mt), ctm), out, dirs, fonts, depth + 1)
            elif v == b"BI":                       # картинка прямо в тексте страницы
                m = re.compile(rb"[\s]EI(?=[\s])").search(lx.b, lx.o)
                lx.o = m.end() if m else len(lx.b)
        except (IndexError, TypeError, ValueError):
            continue


def _pages(doc: _Doc) -> list:
    """Страницы по порядку: (словарь страницы, унаследованные Resources)."""
    out, seen = [], set()

    def walk(ref, res):
        if isinstance(ref, _Ref):
            if ref.n in seen:
                return
            seen.add(ref.n)
        d = doc.dic(ref)
        res = d.get("Resources") or res
        kids = doc.val(d.get("Kids"))
        if isinstance(kids, list):
            for k in kids:
                walk(k, res)
        elif d:
            out.append((d, res))
    walk(doc.dic(doc.root).get("Pages"), None)
    if not out:                                    # каталог не нашёлся — страницы в порядке файла
        for n in sorted(set(doc.at) | set(doc.got)):
            d = doc.dic(_Ref(n))
            if d.get("Type") == "Page":
                out.append((d, d.get("Resources")))
    return out


def _joins(a: list, b: list) -> bool:
    """Второй кусок строки продолжает первую ячейку? Вплотную — да; через обычный
    пробел — только слово к слову: «Cash Payment» писали словами, а число и дата
    рядом с текстом — соседние ячейки."""
    gap, em = b[0].x0 - a[-1].x1, max(a[-1].size, 0.1)
    if gap < 0.16 * em:
        return gap > -0.7 * em
    if gap > 0.62 * em:
        return False
    s, t = "".join(c.ch for c in a).split()[-1:], "".join(c.ch for c in b).split()[:1]
    if not s or not t:
        return False
    if re.fullmatch(r"\d{1,3}", s[0]) and re.fullmatch(r"\d{3}([.,]\d+)?", t[0]):
        return gap < 0.35 * em                     # «71 561.00» — тысячи через пробел
    return not re.search(r"\d", s[0] + t[0])


def _lines(chars: list) -> list:
    """Буквы страницы → строки ячеек."""
    runs: dict = {}
    for c in chars:
        runs.setdefault(c.run, []).append(c)
    parts = []
    for r in runs.values():                        # один показ текста: два пробела подряд — уже другая ячейка
        cur: list = []
        blank = 0.0
        for c in r:
            if not c.ch.strip():
                blank += c.x1 - c.x0
                if cur and blank < 0.75 * c.size:
                    cur.append(c)
                continue
            if cur and (blank >= 0.75 * c.size or c.x0 - cur[-1].x1 > 1.2 * c.size):
                parts.append(cur)
                cur = []
            blank = 0.0
            cur.append(c)
        if cur:
            parts.append(cur)
    for p in parts:
        while p and not p[-1].ch.strip():
            p.pop()
    parts = sorted((p for p in parts if p), key=lambda p: (-p[0].y, p[0].x0))
    rows: list = []
    for p in parts:
        y, em = p[0].y, p[0].size
        near = [r for r in rows[-3:] if abs(r[0][0].y - y) < 0.45 * max(em, r[0][0].size)]
        row = min(near, key=lambda r: abs(r[0][0].y - y)) if near else None
        if row is None:
            rows.append([p])
        else:
            row.append(p)
    out = []
    for row in rows:
        row.sort(key=lambda p: p[0].x0)
        cells: list = []
        for p in row:
            if cells and abs(cells[-1][0].x0 - p[0].x0) < 0.12 * p[0].size and [c.ch for c in cells[-1]] == [c.ch for c in p]:
                continue                           # жирный рисуют дважды со сдвигом
            if cells and _joins(cells[-1], p):
                if p[0].x0 - cells[-1][-1].x1 >= 0.16 * p[0].size:
                    cells[-1].append(p[0]._replace(ch=" ", x0=cells[-1][-1].x1, x1=p[0].x0))
                cells[-1].extend(p)
            else:
                cells.append(list(p))
        line = []
        for c in cells:
            s = " ".join("".join(x.ch for x in c).replace("\u00a0", " ").replace("\u202f", " ").split())
            if s:
                line.append(Cell(s, c[0].x0, c[-1].x1))
        if line:
            out.append(line)
    return out


def _pdf(raw: bytes) -> list:
    doc = _Doc(raw)
    rows: list = []
    for page, res in _pages(doc)[:200]:
        body = doc.val(page.get("Contents"))
        body = b"\n".join(doc.data(x) for x in (body if isinstance(body, list) else [page.get("Contents")]))
        out: list = []
        dirs: dict = {}
        _paint(doc, body, doc.dic(res), (1, 0, 0, 1, 0, 0), out, dirs, {})
        if not dirs:
            continue
        # Лист мог лечь набок: место считаем вдоль строки текста, а не вдоль бумаги
        dx, dy = max(dirs, key=dirs.get)
        chars = []
        for i, run in enumerate(out):
            for ch, x, y, a, b, w, size in run:
                if (round(a), round(b)) == (dx, dy) and ch:
                    p, q = x * dx + y * dy, y * dx - x * dy
                    chars.append(_Char(ch, p, p + w, q, size, i))
        rows += _lines(chars)
        if len(rows) >= MAX_ROWS:
            break
    if not rows:
        raise Bad("scan")
    return [Sheet("", rows[:MAX_ROWS])]
