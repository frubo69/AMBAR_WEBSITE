"""Заявка на перемещение между районами (владелец, 18 сен 2026).

Сканирует тот, кто ОТДАЁТ, а принимает — кому везут (владелец, 18 сен 2026,
вечером: «водитель Алгусеса сканирует товар, который надо переместить с его
района, и отдаёт водителю, который приехал с Тикома»; и следом: «заявка
отобразится у двух сторон; у отдающей она активная — нажать „Начать
перемещение“, потом сканировать; после того как всё отсканировал водитель
отдающей стороны, у принимающего заявка из серой становится активной, и
появляется кнопка „Принял“ / „Принял неровно“ — заметнее „Принял“»).

  • Работа — передача: пара «откуда → куда». Хранится заявка по району-
    ПОЛУЧАТЕЛЮ (tasks.<куда>), строки — с районом «откуда», а у каждой пары
    своя передача: tasks.<куда>.give.<откуда>.
  • Отдающий: «Начать перемещение», потом сканирует каждую бутылку, пока
    передаёт её приехавшему водителю. Скан и есть передача: тем же сканом
    бутылка уходит с остатка отдающего на остаток получателя. Отдавать может
    любой водитель района — кто сканировал последним, тот и видится отдающим.
  • Получатель: пока отдают, карточка серая — смотреть, не нажимать. Всё
    отсканировали — теперь сканирует и он (владелец, 19 сен 2026: «сделай так,
    чтобы принимающая перемещения сторона отныне тоже сканировала товар»):
    каждую бутылку, которую ему отдали; засчитывается только код этой
    передачи. Отсканировал всё — передача принята сама. Чего-то нет —
    «Не всё пришло»: расхождение — то, что отдали, но не отсканировали у
    получателя. Склад его сам не двигает — его видят старший и оператор.
  • Задача района закрывается, когда он принял передачи от всех, заявка —
    когда закрыты все задачи.

Недобора не бывает. Владелец: «водитель приезжает прямо на билдинг и забирает
эти бутылки, ничего на следующий раз не должно оставаться, прям в тот же день».
Поэтому кнопки «отдать не всё» нет, а смену не закрывает ни район, который
отдаёт (пока не отсканировал всё), ни район, который забирает (пока не принял),
см. pending_for_district. Застряло — бутылки на полке нет — снимает старший.

Склад двигается в момент скана, а не в конце: бутылку физически передали, и
остаток обоих районов обязан это показывать сразу. Ядро переезда — общий
stock_routes.move_by_code, тот же, что у старшего.

Счёт строки не уходит за заявку даже при двух сканах в одну секунду (у района
два-три водителя, и отдавать могут двое сразу): место в строке занимается
атомарно ДО переезда (db.move_line_reserve), а если бутылка не переехала —
возвращается.
"""
import asyncio
import json
import logging
import math
from datetime import datetime, timedelta, timezone

from aiohttp import web

import db
import stock_routes as sr
from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES

log = logging.getLogger("ambar.move")
CORS_HEADERS = sr.CORS_HEADERS


def _now():
    return datetime.now(timezone.utc)


def _iso(v) -> str:
    return "" if not v else (v if isinstance(v, str) else v.isoformat())


async def _mid() -> str:
    """MV260918-020134 — по дате, как у заявки магазину. Две заявки в одну
    секунду получили бы один номер: добавляем букву, пока номер занят."""
    base = "MV" + _now().astimezone(sr.DUBAI_TZ).strftime("%y%m%d-%H%M%S")
    mid = base
    for suffix in "abcdefghij":
        if not await db.move_order_get(mid):
            return mid
        mid = base + suffix
    return base + _now().strftime("%f")[:3]


def _line_view(l: dict) -> dict:
    need = float(l.get("qty") or 0)
    got = float(l.get("got") or 0)
    recv = float(l.get("recv") or 0)            # отсканировал получатель
    return {"from": l.get("from"), "from_code": OFFICE_CODES.get(l.get("from"), ""),
            "from_name": OFFICE_NAMES.get(l.get("from"), ""),
            "id": l.get("id"), "name": l.get("name", ""), "unit": int(l.get("unit") or 1),
            "qty": sr._num(need), "got": sr._num(got), "left": sr._num(max(0.0, need - got)),
            "done": got >= need - 1e-9,
            "recv": sr._num(recv), "recv_left": sr._num(max(0.0, got - recv))}


def _pair_status(task: dict, g: dict, need: float, got: float) -> str:
    """Где передача пары «откуда → куда»:
      wait — никто не начал; pause — начали и бросили (отдано не всё, никто не
      отдаёт); live — отдают; given — отсканировано всё, ждёт «Принял»;
      done — принято; diff — принято неровно; cancelled — задачу сняли.
    Принятое до снятия принятым и остаётся: снятие его не возвращает."""
    if g.get("accepted_at"):
        return "done" if g.get("accept_ok", True) else "diff"
    if task.get("cancelled_at"):
        return "cancelled"
    if got >= need - 1e-9:
        return "given"
    if g.get("driver"):
        return "live"
    return "pause" if got > 0 else "wait"


def _senior_of(g: dict) -> str:
    """Кто из STAR взял передачу пары на себя (владелец, 18 сен 2026)."""
    return ((g or {}).get("senior") or {}).get("name") or ""


def _check_view(chk: dict):
    """Проверка отложенного наружу. Числовой id проверявшего не отдаём: в
    интерфейсе его быть не должно ни при каких условиях, а в истории он однажды
    и вылез вместо имени."""
    if not chk:
        return None
    return {"by_name": chk.get("by_name") or "", "at": _iso(chk.get("at")),
            "seen": chk.get("seen"), "got": chk.get("got"),
            "extra": int(chk.get("extra") or 0),
            "missing": chk.get("missing") or [], "ok": bool(chk.get("ok"))}


def _accept_view(g: dict) -> dict:
    # Проверка отложенного (20 сен 2026) — рядом с приёмом, но отдельно: она
    # ничего не решает, только говорит, кто пересчитал сканом и что вышло.
    chk = g.get("check") or None
    return {"accepted_at": _iso(g.get("accepted_at")), "accepted_by": g.get("accepted_by") or "",
            "accept_ok": bool(g.get("accept_ok", True)) if g.get("accepted_at") else None,
            "accept_lines": g.get("accept_lines") or [], "accept_note": g.get("accept_note") or "",
            "check": _check_view(chk)}


def _back_view(g: dict, task: dict) -> dict:
    """Что вернулось отдающему, когда задачу сняли, и что нет: back — единиц,
    back_lines — чего, back_left — по причинам (см. cancel), back_run — ещё
    возвращаем."""
    return {"back": sr._num(g.get("back_q") or 0), "back_lines": g.get("back_lines") or [],
            "back_left": g.get("back_left") or [], "back_run": bool(task.get("back_run"))}


def _sources(lines: list, task: dict) -> list:
    """Строки задачи по районам, откуда их отдают: передача каждой пары."""
    give = task.get("give") or {}
    by_src = {}
    for l in lines:
        s = by_src.setdefault(l["from"], {"district": l["from"], "code": l["from_code"],
                                          "name": l["from_name"], "qty": 0.0, "got": 0.0,
                                          "recv": 0.0, "lines": []})
        s["qty"] += l["qty"]; s["got"] += l["got"]; s["recv"] += l["recv"]; s["lines"].append(l)
    for src, s in by_src.items():
        g = give.get(src) or {}
        s["status"] = _pair_status(task, g, s["qty"], s["got"])
        s["done"] = s["got"] >= s["qty"] - 1e-9          # отсканировано всё
        s["left"] = sr._num(max(0.0, s["qty"] - s["got"]))
        s["recv_left"] = sr._num(max(0.0, s["got"] - s["recv"]))
        s["qty"] = sr._num(s["qty"]); s["got"] = sr._num(s["got"]); s["recv"] = sr._num(s["recv"])
        s["giver"] = g.get("driver") or ""
        s["given_at"] = _iso(g.get("done_at"))
        s["senior"] = _senior_of(g)
        s.update(_accept_view(g))
        s.update(_back_view(g, task))
    return sorted(by_src.values(), key=lambda s: s["code"])


def task_view(mid: str, doc: dict, oid: str, task: dict, me: str = "") -> dict:
    """Задача района-получателя — для STAR и оператора: откуда ему отдают,
    кто отдаёт, что принято."""
    lines = [_line_view(l) for l in (task.get("lines") or [])]
    need = sum(l["qty"] for l in lines)
    got = sum(l["got"] for l in lines)
    sources = _sources(lines, task)
    driver = task.get("driver") or ""
    # «Отдают» — только пока кто-то отдаёт (или бросил на середине). Отдали и
    # приняли у одного, остальные ещё не начинали — это «ждёт отдающих».
    live_ = any(s["status"] in ("live", "pause") for s in sources)
    return {
        "move_id": mid, "day": doc.get("day", ""), "at": _iso(doc.get("at")),
        "by": doc.get("by", ""), "note": doc.get("note", ""),
        "district": oid, "district_code": OFFICE_CODES.get(oid, ""),
        "district_name": OFFICE_NAMES.get(oid, oid),
        "driver": driver, "mine": bool(me) and driver == me,
        "claimed_at": _iso(task.get("claimed_at")), "started_at": _iso(task.get("started_at")),
        "done_at": _iso(task.get("done_at")), "cancelled_at": _iso(task.get("cancelled_at")),
        "need": sr._num(need), "got": sr._num(got), "left": sr._num(max(0.0, need - got)),
        "positions": len(lines), "left_positions": sum(1 for l in lines if not l["done"]),
        "sources": sources,
        "givers": sorted({s["giver"] for s in sources if s["giver"]}),
        # Кто из STAR взял передачи этого района на себя — по районам, откуда везут.
        "seniors": sorted({s["senior"] for s in sources if s["senior"]}),
        # Приняли неровно хотя бы у одного отдающего — старшему решать.
        "diff": any(s["status"] == "diff" for s in sources),
        # Задачу сняли: сколько отсканированного вернулось отдающим, и не идёт
        # ли возврат ещё.
        "back": sr._num(sum(s["back"] for s in sources)), "back_run": bool(task.get("back_run")),
        "lines": lines,
        "status": ("cancelled" if task.get("cancelled_at") else
                   "done" if task.get("done_at") else
                   "given" if lines and got >= need - 1e-9 else
                   "live" if live_ else "free"),
    }


def give_view(mid: str, doc: dict, oid: str, task: dict, src: str, me: str = "") -> dict:
    """Передача одной пары «src → oid» — карточка у обеих сторон: у отдающего
    («Отдать в …») и у получателя («Забрать из …»)."""
    lines = [_line_view(l) for l in (task.get("lines") or []) if l.get("from") == src]
    need = sum(l["qty"] for l in lines)
    got = sum(l["got"] for l in lines)
    recv = sum(l["recv"] for l in lines)
    left = max(0.0, need - got)
    g = (task.get("give") or {}).get(src) or {}
    giver = g.get("driver") or ""
    return {
        "move_id": mid, "day": doc.get("day", ""), "at": _iso(doc.get("at")),
        "by": doc.get("by", ""), "note": doc.get("note", ""),
        # district — ключ задачи (район-получатель): им зовут ручки.
        "district": oid, "district_code": OFFICE_CODES.get(oid, ""),
        "district_name": OFFICE_NAMES.get(oid, oid),
        "to_code": OFFICE_CODES.get(oid, ""), "to_name": OFFICE_NAMES.get(oid, oid),
        "from": src, "from_code": OFFICE_CODES.get(src, ""), "from_name": OFFICE_NAMES.get(src, src),
        "giver": giver, "mine": bool(me) and giver == me,
        # Передачу взял на себя старший (тот, кто в AMBAR STAR): забирает он.
        "senior": _senior_of(g),
        # driver — у приложения, открытого до обновления, это «кто едет».
        "driver": task.get("driver") or "",
        "started_at": _iso(g.get("claimed_at") or g.get("started_at")),
        "given_at": _iso(g.get("done_at")),
        **_accept_view(g),
        "need": sr._num(need), "got": sr._num(got), "left": sr._num(left),
        # Сверка получателя: сколько из отданного он уже отсканировал.
        "recv": sr._num(recv), "recv_left": sr._num(max(0.0, got - recv)),
        "positions": len(lines), "left_positions": sum(1 for l in lines if not l["done"]),
        "sources": [], "lines": lines,
        "status": _pair_status(task, g, need, got),
    }


async def pending_qty() -> tuple:
    """Неотданный остаток открытых заявок: (к району едет, из района уйдёт),
    оба — {(район, позиция): количество}.

    Заявка закупки и расчёт перемещений считают полку так, будто открытые
    перемещения уже сделаны: получателю это приход, отдающему — расход. Иначе
    отдающий, у которого забирают до нормы, не попросит купить взамен, а
    расчёт предложит перевезти то же самое второй раз."""
    inc, out = {}, {}
    for doc in await db.move_orders_open():
        for to, t in (doc.get("tasks") or {}).items():
            if t.get("done_at") or t.get("cancelled_at"):
                continue
            for l in t.get("lines") or []:
                left = float(l.get("qty") or 0) - float(l.get("got") or 0)
                if left <= 1e-9:
                    continue
                pid, src = l.get("id"), l.get("from")
                inc[(to, pid)] = inc.get((to, pid), 0.0) + left
                out[(src, pid)] = out.get((src, pid), 0.0) + left
    return inc, out


async def create(rows: list, by: str = "STAR", note: str = "") -> dict:
    """Собрать заявку из строк: [{from, to, id, qty}].

    Строки одного района-получателя ложатся в одну задачу — его водитель
    объезжает все районы, откуда ему отдают, одной ходкой."""
    cat = sr._catalog()
    tasks = {}
    skipped = []
    for r in rows:
        src, dst = str(r.get("from") or ""), str(r.get("to") or "")
        pid = str(r.get("id") or "")
        p = cat.get(pid)
        qty = sr._round_step(r.get("qty") or 0)
        if p and qty > 0:
            # Строка — целым числом кодов: у бутылки код — бутылка, у пива —
            # полкоробки. Половину бутылки отсканировать нечем, и такая строка
            # не закрылась бы никогда, держа смену обоих районов.
            step = sr.code_qty(p)
            qty = max(step, math.floor(qty / step + 0.5) * step)
        if src not in OFFICE_IDS or dst not in OFFICE_IDS or src == dst or not p or qty <= 0:
            skipped.append(r); continue
        t = tasks.setdefault(dst, {"lines": [], "driver": "", "driver_id": 0,
                                   "claimed_at": None, "started_at": None,
                                   "done_at": None, "cancelled_at": None, "give": {}})
        # Одна строка на пару «откуда × позиция»: два одинаковых переезда из
        # одного района — это одна работа, и счёт у неё общий.
        same = next((l for l in t["lines"] if l["from"] == src and l["id"] == pid), None)
        if same:
            same["qty"] = sr._num(float(same["qty"]) + qty)
        else:
            t["lines"].append({"from": src, "id": pid, "name": p.get("name", ""),
                               "unit": sr._unit(p), "qty": sr._num(qty), "got": 0})
    if not tasks:
        return {"ok": False, "error": "empty", "skipped": skipped}
    mid = await _mid()
    doc = {"_id": mid, "at": _now(), "day": sr._biz_day(), "by": str(by or "")[:60],
           "note": str(note or "")[:200], "status": "open", "tasks": tasks}
    await db.move_order_add(doc)
    log.info(f"[move] заявка {mid}: районов {len(tasks)}, строк "
             f"{sum(len(t['lines']) for t in tasks.values())}, создал {by}")
    return {"ok": True, "move_id": mid, "districts": len(tasks),
            "lines": sum(len(t["lines"]) for t in tasks.values()),
            "qty": sr._num(sum(l["qty"] for t in tasks.values() for l in t["lines"])),
            "skipped": skipped}


async def tasks_for_driver(name: str, district: str) -> dict:
    """Что видит водитель района — передачи обеих сторон:
      give — отдать: с его района, пока не отсканировано всё (кнопки: «Начать
             перемещение», потом сканер);
      take — забрать: на его район, пока не принято (серые, пока отдают;
             отдали всё — «Принял» / «Принял неровно»).
    mine / free / taken — пустые: так приложение, открытое до обновления, не
    покажет кнопок старого порядка, где сканировал получатель."""
    give, take = [], []
    for doc in await db.move_orders_open():
        mid = doc["_id"]
        for oid, t in (doc.get("tasks") or {}).items():
            if t.get("done_at") or t.get("cancelled_at"):
                continue
            srcs = sorted({l.get("from") for l in t.get("lines") or []} - {None})
            if oid == district:
                for src in srcs:
                    g = give_view(mid, doc, oid, t, src, name)
                    if g["status"] in ("wait", "pause", "live", "given"):
                        take.append(g)
            elif district in srcs and not _senior_of((t.get("give") or {}).get(district)):
                # Передачу взял на себя старший — отдаёт он сам, водителям
                # отдающего района сканировать нечего, и карточки у них нет.
                g = give_view(mid, doc, oid, t, district, name)
                if g["status"] in ("wait", "pause", "live"):
                    give.append(g)
    # Своё начатое — первым, потом чужое начатое, потом ждущее. У получателя
    # первым — то, что уже можно принять.
    grank = {"live": 0, "pause": 1, "wait": 2}
    give.sort(key=lambda g: (not g["mine"], grank.get(g["status"], 3), g["at"]))
    trank = {"given": 0, "live": 1, "pause": 2, "wait": 3}
    take.sort(key=lambda g: (trank.get(g["status"], 4), g["at"]))
    return {"give": give, "take": take, "mine": [], "free": [], "taken": []}


async def give_start(mid: str, oid: str, name: str, tgid: int, district: str) -> dict:
    """«Начать перемещение» — отдающий берётся передавать: его имя видят
    получатель, старший и соседи по району. Не замок: продолжить может любой
    водитель района (кто сканировал последним — тот и отдающий), а лишнего
    отдать не даст сама строка."""
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or doc.get("status") != "open" or not task or task.get("done_at") \
            or task.get("cancelled_at"):
        return {"ok": False, "error": "gone"}
    if district == oid or not any(l.get("from") == district for l in task.get("lines") or []):
        return {"ok": False, "error": "not_giver"}
    boss = _senior_of((task.get("give") or {}).get(district))
    if boss:
        return {"ok": False, "error": "senior_took", "senior": boss}
    g = give_view(mid, doc, oid, task, district, name)
    if g["status"] not in ("wait", "pause", "live"):
        return {"ok": False, "error": "given", "task": g}
    await db.move_give_start(mid, oid, district, name, tgid, _now())
    doc = await db.move_order_get(mid)
    task = (doc.get("tasks") or {}).get(oid) or {}
    log.info(f"[move] {mid}/{oid}: {name} начал отдавать из {district}")
    return {"ok": True, "task": give_view(mid, doc, oid, task, district, name)}


async def _return_short(mid: str, oid: str, src: str, by: str, tgid: int = 0,
                        keep: dict = None) -> dict:
    """Непринятое возвращаем на район отдающего.

    keep — {позиция: единиц}: пришло, но код не сканируется (получатель
    отметил сам). Эти бутылки лежат у получателя и остаются за ним — назад
    уходит только то, чего правда нет.

    Владелец, 24 сен 2026: «если водитель пишет, что принял неровно и какой-то
    товар не доехал — где логика?». Логики и не было. Бутылка переезжает в
    момент скана ОТДАЮЩЕГО, а «принял неровно» оставалось запиской: недоехавшее
    продолжало числиться за получателем и вылезало недостачей на ЕГО ревизии —
    за чужой товар, которого он не видел.

    Теперь оно возвращается туда, откуда уехало: пока никто не разобрался, за
    непринятое отвечает отдающий район, и недостача, если товар и правда
    пропал, вылезет у него. Возвращаем поимённо — те коды, которых получатель
    не отсканировал; чего не хватило кодами (передачи до 20 сен их не писали),
    добираем числом по позициям."""
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid) or {}
    g = (task.get("give") or {}).get(src) or {}
    нужно: dict = {}
    for l in task.get("lines") or []:
        if l.get("from") != src:
            continue
        d = float(l.get("got") or 0) - float(l.get("recv") or 0)
        if d > 1e-9:
            нужно[l.get("id")] = нужно.get(l.get("id"), 0.0) + d
    for pid, q in (keep or {}).items():
        if pid in нужно:
            нужно[pid] = нужно[pid] - float(q or 0)
    нужно = {pid: q for pid, q in нужно.items() if q > 1e-9}
    if not нужно:
        return {}
    приняты = {str(c) for c in (g.get("recv_codes") or [])}
    коды, числом = [], []
    for c in [str(x) for x in (g.get("codes") or [])]:
        if c in приняты:
            continue
        q = await db.qr_get(c)
        pid = str((q or {}).get("product_id") or "")
        if нужно.get(pid, 0) <= 1e-9:
            continue
        r = await sr.move_by_code(c, src, tgid or 0, by, "move", "", expect_from=oid)
        if not r.get("ok"):
            # Бутылку успели продать, увезти дальше или списать — вернуть
            # нечего. Останется числом: район-то всё равно её не принимал.
            log.info(f"[move] вернуть {c} на {src} не вышло: {r.get('verdict')}")
            continue
        нужно[pid] = нужно.get(pid, 0) - float(r.get("qty") or 1)
        await db.stock_transfer_mark(r.get("transfer_id") or "",
                                     {"move_id": mid, "move_back": True})
        коды.append(c)
    for pid, q in нужно.items():
        if q <= 1e-9:
            continue
        p = sr._catalog().get(pid) or {}
        await db.add_stock_transfer({
            "day": sr._biz_day(), "from": oid, "to": src, "product_id": pid,
            "product_name": p.get("name", ""), "qty": sr._num(q), "src": "move_back",
            "by": tgid or 0, "by_name": str(by or "")[:60], "by_kind": "move",
            "move_id": mid, "at": _now()})
        числом.append({"id": pid, "name": p.get("name", ""), "qty": sr._num(q)})
    sr.base_drop()
    log.info(f"[move] {mid}/{oid}: непринятое вернулось в {src} — "
             f"кодов {len(коды)}, числом {len(числом)}")
    return {"back_codes": коды, "back_qty": числом, "back_at": _now()}


async def accept(mid: str, oid: str, src: str, name: str, tgid: int, district: str,
                 ok: bool = True, lines: list = None, note: str = "", kept: list = None) -> dict:
    """Получатель принял передачу src → oid. «Принял» — всё сошлось; «Принял
    неровно» — сколько пришло на самом деле по каждой позиции и что не так.

    Принять можно только отданное целиком: пока отдающий сканирует, карточка
    у получателя серая. Расхождение склад не двигает — какой именно бутылки
    нет, неизвестно; его видят старший и оператор.

    С 19 сен 2026 получатель сканирует каждую бутылку (receive): «Принял» —
    только когда отсканировано всё (последний скан и принимает сам); «не всё
    пришло» (ok=False) — расхождение считается по сканам: отдали — пришло то,
    что отсканировал получатель. Числа руками (lines) больше не берутся.

    kept — [{id, qty}]: «пришло, код не сканируется» (с 16 ноя 2026). Наклейка
    бывает затёрта, и до этого у получателя был один выход — «не всё пришло»:
    бутылка возвращалась отдающему по бумагам, лежала у получателя и выходила
    недостачей на ревизии отдающего (5 ноя 2026, B1 → B5: «всё получил, одну
    не сканируется» — Absolut, недостача B1 11 ноя). Отмеченное остаётся за
    получателем: назад уходит только то, чего правда нет. Не больше, чем не
    отсканировано по позиции."""
    if district != oid:
        return {"ok": False, "error": "not_your_district"}
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or doc.get("status") != "open" or not task or task.get("cancelled_at"):
        return {"ok": False, "error": "gone"}
    g = give_view(mid, doc, oid, task, src, name)
    if not g["lines"]:
        return {"ok": False, "error": "gone"}
    if g["status"] in ("done", "diff"):
        return {"ok": True, "already": True, "task": g}
    if g["status"] != "given":
        return {"ok": False, "error": "not_given", "task": g}
    note = str(note or "").strip()[:300]
    if ok and g["recv_left"] > 1e-9:
        # Не всё отсканировано — «Принял» нельзя: досканировать или «не всё пришло».
        return {"ok": False, "error": "scan_all", "task": g}
    diff = []
    оставить: dict = {}
    if not ok:
        хотят: dict = {}
        for x in kept or []:
            try:
                q = float((x or {}).get("qty") or 0)
            except (TypeError, ValueError, AttributeError):
                continue
            if q > 0:
                хотят[str(x.get("id") or "")] = q
        for l in g["lines"]:
            нет = float(l["got"]) - float(l["recv"])
            if abs(нет) > 1e-9:
                row = {"id": l["id"], "name": l["name"], "unit": l["unit"],
                       "sent": l["got"], "got": l["recv"]}
                # Шаг — как у кода позиции: бутылка 1, наклейка пива — полкоробки.
                шаг = 0.5 if int(l["unit"] or 1) > 1 else 1.0
                q = min(max(0.0, нет), int(хотят.get(l["id"], 0) / шаг + 1e-9) * шаг)
                if q > 1e-9:
                    оставить[l["id"]] = q
                    row["kept"] = sr._num(q)
                diff.append(row)
        if not diff and not note:
            # «Неровно», но ничего не поменяли и ничего не написали — сказать нечего.
            return {"ok": False, "error": "diff_empty", "task": g}
    rec = {"accepted_at": _now(), "accepted_by": name, "accepted_by_id": tgid,
           "accept_ok": bool(ok), "accept_lines": diff, "accept_note": note}
    if not await db.move_give_accept(mid, oid, src, rec):
        doc = await db.move_order_get(mid)
        task = (doc.get("tasks") or {}).get(oid) or {}
        return {"ok": True, "already": True, "task": give_view(mid, doc, oid, task, src, name)}
    if not ok:
        # Недоехавшее — обратно отдающему, чтобы недостача не села на того,
        # кто товар не видел (владелец, 24 сен 2026).
        back = await _return_short(mid, oid, src, name, tgid, оставить)
        if back:
            await db.move_give_back(mid, oid, src, back)
    doc = await db.move_order_get(mid)
    task = (doc.get("tasks") or {}).get(oid) or {}
    srcs = {l.get("from") for l in task.get("lines") or []}
    if all(((task.get("give") or {}).get(x) or {}).get("accepted_at") for x in srcs):
        await db.move_task_done(mid, oid, _now())
        await db.move_order_close_if_done(mid, _now())
        doc = await db.move_order_get(mid)
        task = (doc.get("tasks") or {}).get(oid) or {}
    log.info(f"[move] {mid}/{oid}: {name} принял из {src}" + ("" if ok else f" неровно: {diff} «{note}»")
             + (f" · не сканируется, остаётся у получателя: {оставить}" if оставить else ""))
    return {"ok": True, "task": give_view(mid, doc, oid, task, src, name),
            "task_done": bool(task.get("done_at"))}


async def senior_take(src: str, name: str, by: int = 0, to: str = "", mid: str = "") -> dict:
    """Старший берёт на себя то, что надо забрать с района src (владелец,
    18 сен 2026: «сделай возможность старшему взять заявку на перемещение так
    же на себя на какие-то определённые районы»; «чтобы он видел, что должен с
    JVC взять и куда отвезти, как у водителей»). Старший — тот, кто работает в
    AMBAR STAR.

    По районам, куда везут (владелец, 18 сен 2026: «старший взял себе два
    района — остальные остаются видны водителям и свободны»): с to (и mid) —
    одна передача «src → to»; без них — все передачи района src во всех
    открытых заявках (так зовёт приложение, открытое до обновления). Берутся
    только ещё не отданные целиком. Водителям района src взятые передачи
    сканировать нечего; остальные — у них, как обычно. Передача, которую уже
    взял другой старший, остаётся у него."""
    if src not in OFFICE_IDS:
        return {"ok": False, "error": "bad_district"}
    took, others = 0, set()
    for doc in await db.move_orders_open():
        if mid and doc["_id"] != mid:
            continue
        for to_, t in (doc.get("tasks") or {}).items():
            if to and to_ != to:
                continue
            if t.get("done_at") or t.get("cancelled_at"):
                continue
            if not any(l.get("from") == src for l in t.get("lines") or []):
                continue
            g = give_view(doc["_id"], doc, to_, t, src)
            if g["status"] not in ("wait", "pause", "live"):
                continue
            if g["senior"] and g["senior"] != name:
                others.add(g["senior"]); continue
            if await db.move_pair_senior(doc["_id"], to_, src, name, by, _now()):
                took += 1
    if not took:
        return {"ok": False, "error": "taken" if others else "nothing", "senior": ", ".join(sorted(others))}
    log.info(f"[move] старший {name} взял на себя с {src}" + (f" в {to}" if to else "") + f": передач {took}")
    return {"ok": True, "took": took, "others": sorted(others)}


async def senior_drop(src: str, name: str, to: str = "", mid: str = "") -> dict:
    """Вернуть водителям района src то, что взял с него: с to (и mid) — одну
    передачу, без них — все. Дальше отдают водители района, как обычно; что
    старший уже отсканировал, осталось у получателей."""
    n = 0
    for doc in await db.move_orders_open():
        if mid and doc["_id"] != mid:
            continue
        for to_, t in (doc.get("tasks") or {}).items():
            if to and to_ != to:
                continue
            if t.get("done_at") or t.get("cancelled_at"):
                continue
            if _senior_of((t.get("give") or {}).get(src)) != name:
                continue
            # Отданное целиком остаётся за ним — это уже история: снимается
            # только то, что ещё надо отдать.
            if give_view(doc["_id"], doc, to_, t, src)["status"] not in ("wait", "pause", "live"):
                continue
            if await db.move_pair_senior_drop(doc["_id"], to_, src, name):
                n += 1
    log.info(f"[move] старший {name} вернул с {src}" + (f" в {to}" if to else "") + f": передач {n}")
    return {"ok": n > 0, "dropped": n}


# Старый порядок: «Взять» у получателя. Приложение, открытое до обновления,
# ещё может нажать — отвечаем, как раньше, но ни сканер, ни приёмка от этой
# отметки не зависят.
async def claim(mid: str, oid: str, name: str, tgid: int, district: str = None) -> dict:
    if district is not None and oid != district:
        return {"ok": False, "error": "not_your_district"}
    ok, task = await db.move_task_claim(mid, oid, name, tgid, _now())
    doc = await db.move_order_get(mid)
    if not doc or not task:
        return {"ok": False, "error": "gone"}
    v = task_view(mid, doc, oid, task, name)
    if not ok:
        return {"ok": False, "error": "taken", "task": v, "driver": task.get("driver") or ""}
    return {"ok": True, "task": v}


async def release(mid: str, oid: str, name: str, district: str = None) -> dict:
    if district is not None and oid != district:
        return {"ok": False, "error": "not_your_district", "task": None}
    ok = await db.move_task_release(mid, oid, name)
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid) or {}
    return {"ok": ok, "task": task_view(mid, doc, oid, task, name) if doc else None}


def _res(verdict: str, **kw) -> dict:
    return {"ok": verdict == "ok", "verdict": verdict, **kw}


async def scan(mid: str, oid: str, code: str, name: str, tgid: int, district: str = "",
               senior: bool = False) -> dict:
    """Отдающий сканирует бутылку — она уходит на район-получатель oid.

    district — район того, кто сканирует: отдают только со своего района и
    только свои строки. Проверяем и код, и что он лежит у отдающего, и что
    позиция есть в его строках, — иначе уйдёт не то, а заявка не закроется.

    senior — сканирует старший из STAR, взявший передачу на себя: district
    тогда — район, ОТКУДА он забирает (передачу этого района он и взял);
    водителям этого района её сканировать нечего."""
    code = str(code or "").strip()
    src = str(district or "")
    doc = await db.move_order_get(mid)
    if not doc or doc.get("status") != "open":
        return _res("gone")
    task = (doc.get("tasks") or {}).get(oid)
    if not task or task.get("done_at") or task.get("cancelled_at"):
        return _res("gone")
    lines = task.get("lines") or []
    boss = _senior_of((task.get("give") or {}).get(src))
    if senior:
        if not any(l.get("from") == src for l in lines):
            return _res("not_giver")
        if boss != name:
            return _res("senior_other" if boss else "not_taken", senior=boss)
        if ((task.get("give") or {}).get(src) or {}).get("accepted_at"):
            return _res("gone")
    else:
        if boss:
            # Передачу взял на себя старший — он и сканирует.
            return _res("senior_took", senior=boss)
        if src == oid:
            # Получатель не сканирует: бутылку сканирует тот, кто её отдаёт.
            return _res("giver_scans",
                        from_codes=sorted({OFFICE_CODES.get(l.get("from"), "") for l in lines}))
        if not any(l.get("from") == src for l in lines):
            return _res("not_giver")
        if ((task.get("give") or {}).get(src) or {}).get("accepted_at"):
            return _res("gone")

    qr = await db.qr_get(code)
    if not qr:
        return _res("unknown", code=code)
    pname = qr.get("product_name") or ""
    st = (qr.get("status") or "active").strip()
    if st != "active":
        return _res(st, code=code, name=pname, say=sr.MOVE_SAY.get(st, ""))
    pid = str(qr.get("product_id") or "")
    at = (qr.get("district") or "").strip()
    mine = [i for i, l in enumerate(lines) if l.get("from") == src]
    if at == oid:
        # Бутылка уже числится у получателя. Если последним переездом она
        # ушла от этого же отдающего — это второй скан той же бутылки; иначе
        # это бутылка самого получателя, и отдавать её некому.
        last = (qr.get("moves") or [])[-1:]
        if last and (last[0] or {}).get("from") == src:
            return _res("given", code=code, name=pname, to_code=OFFICE_CODES.get(oid, ""))
        return _res("other_district", code=code, name=pname, from_code=OFFICE_CODES.get(at, ""))
    if at != src:
        return _res("other_district", code=code, name=pname, from_code=OFFICE_CODES.get(at, ""))
    idx = next((i for i in mine if lines[i].get("id") == pid), None)
    if idx is None:
        return _res("not_in_task", code=code, name=pname)
    need = float(lines[idx].get("qty") or 0)
    add = float(qr.get("qty") or 1)
    if float(lines[idx].get("got") or 0) >= need - 1e-9:
        return _res("full", code=code, name=pname)

    # Место в строке — до переезда и атомарно: два отдающих в одну секунду не
    # передадут по строке больше, чем в ней заказано.
    if not await db.move_line_reserve(mid, oid, idx, add, need):
        doc2 = await db.move_order_get(mid)
        t2 = ((doc2 or {}).get("tasks") or {}).get(oid) or {}
        if not doc2 or doc2.get("status") != "open" or t2.get("done_at") or t2.get("cancelled_at"):
            return _res("gone")
        got2 = float(((t2.get("lines") or [])[idx]).get("got") or 0)
        if got2 >= need - 1e-9:
            return _res("full", code=code, name=pname)
        # Остаток строки меньше кода (дробь в старой заявке) — последний код
        # закрывает строку; условие — ровно прежнее значение, без гонки.
        if not await db.move_line_reserve_exact(mid, oid, idx, got2, add):
            return _res("busy", code=code, name=pname)

    r = await sr.move_by_code(code, oid, tgid, name, "move", expect_from=src, move_id=mid)
    if not r.get("ok"):
        await db.move_line_unreserve(mid, oid, idx, add)
        v = r.get("verdict") or "no"
        if v == "same":
            v = "given"
        return _res(v, **{k: x for k, x in r.items() if k not in ("ok", "verdict")})

    now = _now()
    if not await db.move_give_code(mid, oid, src, code, add):     # по нему сверит получатель
        # Задачу сняли, пока бутылка переезжала: снятие её уже не увидело и не
        # вернёт — возвращаем сами, ровно этот переезд.
        if await db.qr_move_undo(code, r["transfer_id"]):
            await db.delete_stock_transfer(r["transfer_id"])
            sr.base_drop()
        await db.move_line_unreserve(mid, oid, idx, add)
        log.info(f"[move] {mid}/{oid}: сняли во время скана — {code} остаётся на {src}")
        return _res("gone")
    await db.move_task_started(mid, oid, now)
    await db.move_give_mark(mid, oid, src, name, tgid, now)
    doc = await db.move_order_get(mid)
    task = (doc.get("tasks") or {}).get(oid) or {}
    g = give_view(mid, doc, oid, task, src, name)
    if g["left"] <= 0:
        # Отдано всё: у получателя карточка становится активной — «Принял».
        await db.move_give_done(mid, oid, src, now)
        doc = await db.move_order_get(mid)
        task = (doc.get("tasks") or {}).get(oid) or {}
        g = give_view(mid, doc, oid, task, src, name)
    line = next(l for l in g["lines"] if l["id"] == pid)
    log.info(f"[move] {mid}/{oid}: {name} отдал {code} ({pid}) из {src} · {g['got']}/{g['need']}")
    return _res("ok", code=code, name=r.get("name") or line["name"], qty=r.get("qty"),
                unit=r.get("unit"), from_code=r.get("from_code"), to_code=r.get("to_code"),
                line=line, task=g,
                # finished — эта передача отсканирована целиком: отдавать больше
                # нечего, дальше «Принял» у получателя.
                finished=g["left"] <= 0)


async def receive(mid: str, oid: str, src: str, code: str, name: str, tgid: int,
                  district: str) -> dict:
    """Получатель сканирует бутылку, которую ему отдали (владелец, 19 сен 2026:
    «сделай так, чтобы принимающая перемещения сторона отныне тоже сканировала
    товар»).

    Склад этот скан не двигает — бутылка переехала ещё сканом отдающего; это
    сверка: пришло ли в руки то, что отдали. Засчитывается только бутылка этой
    передачи — код из тех, что отдающий отсканировал по паре src → oid. У
    передач, отданных до 19 сен (целиком или частью), кода в списке может не
    быть: пока отдано больше, чем записано кодами (codes_q), бутылка годится и
    по старому признаку — числится у получателя и пришла к нему последним
    переездом из src. Отсканировал всё — передача принята сама, как «Принял»."""
    code = str(code or "").strip()
    if district != oid:
        return _res("not_your_district")
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or doc.get("status") != "open" or not task or task.get("cancelled_at"):
        return _res("gone")
    lines = task.get("lines") or []
    if not any(l.get("from") == src for l in lines):
        return _res("gone")
    g = give_view(mid, doc, oid, task, src, name)
    if g["status"] in ("done", "diff"):
        return _res("accepted", task=g)
    if g["status"] != "given":
        # Отдающий ещё не отсканировал всё — принимать рано.
        return _res("not_given", task=g, from_code=g["from_code"])
    gv = (task.get("give") or {}).get(src) or {}
    if code in (gv.get("recv_codes") or []):
        return _res("again", code=code, task=g)
    qr = await db.qr_get(code)
    if not qr:
        return _res("unknown", code=code)
    pname = qr.get("product_name") or ""
    pid = str(qr.get("product_id") or "")
    at = (qr.get("district") or "").strip()
    codes = gv.get("codes") or []
    last = (qr.get("moves") or [])[-1:]
    given_q = sum(float(l.get("got") or 0) for l in lines if l.get("from") == src)
    unrec = given_q - float(gv.get("codes_q") or 0) > 1e-9     # отдано без записи кода (до 19 сен)
    ours = code in codes or (unrec and at == oid and bool(last) and (last[0] or {}).get("from") == src)
    if not ours:
        # Не из этой передачи: ещё у отдающего — он её не сканировал; уже у
        # получателя — своя бутылка района; иначе — чужая.
        if at == src:
            return _res("not_scanned", code=code, name=pname, from_code=g["from_code"])
        if at == oid:
            return _res("not_in_transfer", code=code, name=pname)
        return _res("other_district", code=code, name=pname, from_code=OFFICE_CODES.get(at, ""))
    idx = next((i for i, l in enumerate(lines) if l.get("from") == src and l.get("id") == pid), None)
    if idx is None:
        return _res("not_in_task", code=code, name=pname)
    given = float(lines[idx].get("got") or 0)
    add = float(qr.get("qty") or 1)
    if float(lines[idx].get("recv") or 0) >= given - 1e-9:
        return _res("full", code=code, name=pname)
    if not await db.move_recv_add(mid, oid, src, idx, code, add, given):
        # Два скана в одну секунду или передачу только что приняли — перечитать.
        doc = await db.move_order_get(mid)
        task = ((doc or {}).get("tasks") or {}).get(oid) or {}
        gv = (task.get("give") or {}).get(src) or {}
        if code in (gv.get("recv_codes") or []):
            return _res("again", code=code, task=give_view(mid, doc, oid, task, src, name))
        if not doc or doc.get("status") != "open" or gv.get("accepted_at") or task.get("cancelled_at"):
            return _res("gone")
        return _res("full", code=code, name=pname)
    doc = await db.move_order_get(mid)
    task = (doc.get("tasks") or {}).get(oid) or {}
    g = give_view(mid, doc, oid, task, src, name)
    line = next(l for l in g["lines"] if l["id"] == pid)
    log.info(f"[move] {mid}/{oid}: {name} принял скан {code} ({pid}) из {src} · {g['recv']}/{g['got']}")
    finished, task_done = g["recv_left"] <= 1e-9, False
    if finished:
        # Отсканировано всё, что отдали, — передача принята сама.
        a = await accept(mid, oid, src, name, tgid, district, ok=True)
        g = a.get("task") or g
        task_done = bool(a.get("task_done"))
    return _res("ok", code=code, name=pname or line["name"], qty=sr._num(add), unit=line["unit"],
                line=line, task=g, finished=finished, task_done=task_done)


async def live(day: str = "") -> dict:
    """Статус по каждому району-получателю — для STAR: кто и сколько отдал,
    что принято, где приняли неровно."""
    day = str(day or "").strip() or sr._biz_day()
    out = []
    # Открытые заявки берём все, а не только сегодняшние: учётные сутки
    # сменяются в десять утра, а незакрытое перемещение живёт, пока его не
    # довезут. Иначе вчерашняя заявка исчезает у старшего, оставаясь у
    # водителей, — и он думает, что её сняли.
    docs = {d["_id"]: d for d in await db.move_orders_since(day)}
    for d0 in await db.move_orders_open():
        docs.setdefault(d0["_id"], d0)
    for mid, d0 in docs.items():
        for oid, t in (d0.get("tasks") or {}).items():
            if await _back_resume(mid, oid, t):
                docs[mid] = await db.move_order_get(mid) or d0
    for doc in sorted(docs.values(), key=lambda x: str(x.get("at") or "")):
        mid = doc["_id"]
        for oid, t in (doc.get("tasks") or {}).items():
            v = task_view(mid, doc, oid, t)
            # Снятую заявку целиком её задачи не переживают: у водителей они уже
            # исчезли (там выборка по status=open), и у старшего не должны
            # висеть свободными — иначе он снимает то, чего нет.
            if doc.get("status") == "cancelled" and v["status"] not in ("done",):
                v["status"] = "cancelled"
            v["by"] = doc.get("by", "")
            out.append(v)
    out.sort(key=lambda v: (v["status"] == "done", v["district_code"]))
    return {"day": day, "tasks": out,
            "open": sum(1 for v in out if v["status"] not in ("done", "cancelled"))}


def _at(v):
    """Время события — datetime или None: в базе оно бывает и строкой."""
    if not v:
        return None
    if isinstance(v, datetime):
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    try:
        d = datetime.fromisoformat(str(v))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


async def history(day: str = "", back: int = 30) -> dict:
    """История перемещений: по дням, по районам и по обеим сторонам скана
    (владелец, 21 сен 2026: «гораздо более информативная история — слайдер по
    датам, чёткое зонирование по районам, когда именно перемещение было
    отсканировано отдающей стороной и когда принимающей»).

    День передачи — день её последнего события, а не день заявки: заявку
    заводят вечером, а везут наутро, и человек ищет тот день, когда товар
    реально поехал.

    В историю попадает только то, что случилось: пара, где не отсканировали ни
    одной бутылки, — это не перемещение, а несделанная задача, ей место в
    активных. Переезды сканом мимо заявок (свободный переезд старшего или
    водителя) идут отдельным списком: у них нет двух сторон, зато их можно
    вернуть тем же крестиком, что и раньше."""
    import bizday as _bizday
    сегодня = sr._biz_day()
    day = str(day or "").strip() or сегодня
    назад = max(1, int(back or 30))
    since = (datetime.strptime(сегодня, "%Y-%m-%d") - timedelta(days=назад - 1)).strftime("%Y-%m-%d")
    пары, дни = [], {}
    for doc in await db.move_orders_since(since):
        mid = doc["_id"]
        for to, t in (doc.get("tasks") or {}).items():
            lines = t.get("lines") or []
            give = t.get("give") or {}
            for src in sorted({l.get("from") for l in lines} - {None}):
                g = give.get(src) or {}
                ls = [_line_view(l) for l in lines if l.get("from") == src]
                need = sum(l["qty"] for l in ls)
                got = sum(l["got"] for l in ls)
                recv = sum(l["recv"] for l in ls)
                if got <= 1e-9:
                    continue                       # не начинали — это не история
                когда = (_at(g.get("accepted_at")) or _at(g.get("recv_at")) or _at(g.get("at"))
                         or _at(g.get("started_at")) or _at(t.get("at")) or _at(doc.get("at")))
                d = _bizday.biz_day(когда) if когда else (doc.get("day") or сегодня)
                chk = g.get("check") or None
                пары.append({
                    "mid": mid, "day": d,
                    "to": to, "to_code": OFFICE_CODES.get(to, ""), "to_name": OFFICE_NAMES.get(to, to),
                    "from": src, "from_code": OFFICE_CODES.get(src, ""),
                    "from_name": OFFICE_NAMES.get(src, src),
                    "status": _pair_status(t, g, need, got),
                    "driver": g.get("driver") or "", "senior": _senior_of(g),
                    # Отдающая сторона: когда поднесла к камере первую бутылку,
                    # когда последнюю и когда закрыла передачу.
                    "give_from": _iso(g.get("started_at")), "give_to": _iso(g.get("at")),
                    "given_at": _iso(g.get("done_at")),
                    # Принимающая: последний скан приёмки и сама отметка «принял».
                    "recv_at": _iso(g.get("recv_at")), "accepted_at": _iso(g.get("accepted_at")),
                    "accepted_by": g.get("accepted_by") or "",
                    "accept_ok": bool(g.get("accept_ok", True)) if g.get("accepted_at") else None,
                    "accept_note": g.get("accept_note") or "",
                    "accept_lines": g.get("accept_lines") or [],
                    # Сколько единиц непринятого уехало обратно к отдающему:
                    # за них с этого момента отвечает его район.
                    "back_n": sr._num(len(g.get("back_codes") or [])
                                      + sum(float(x.get("qty") or 0) for x in (g.get("back_qty") or []))),
                    "check": _check_view(chk),
                    "cancelled_at": _iso(t.get("cancelled_at")),
                    **_back_view(g, t),
                    "qty": sr._num(need), "got": sr._num(got), "recv": sr._num(recv),
                    "codes": len(g.get("codes") or []), "recv_codes": len(g.get("recv_codes") or []),
                    "lines": [l for l in ls if l["got"] > 1e-9 or l["qty"] > 1e-9],
                })
                дни[d] = дни.get(d, 0) + 1
    # Переезды сканом мимо заявок — тем же днём, одной строкой на позицию.
    rows = await db.get_stock_transfers_since(since)
    свободные = [r for r in sr.group_transfers([r for r in rows if r.get("by_kind") != "move"], назад)]
    for r in свободные:
        дни[str(r.get("day") or сегодня)] = дни.get(str(r.get("day") or сегодня), 0) + 1

    по_району: dict = {}
    for p in пары:
        if p["day"] != day:
            continue
        r = по_району.setdefault(p["to"], {"id": p["to"], "code": p["to_code"],
                                           "name": p["to_name"], "pairs": [], "qty": 0.0})
        r["pairs"].append(p)
        # Снятая передача: привезли только то, что не вернулось отдающему; пока
        # возвращают — ничего.
        сняли = p["status"] == "cancelled"
        r["qty"] = sr._num(r["qty"] + p["got"] - (
            p["got"] if сняли and p["back_run"] else p["back"] if сняли else 0))
    for r in по_району.values():
        r["pairs"].sort(key=lambda p: (p["accepted_at"] or p["give_to"] or ""), reverse=True)
        r["from_n"] = len({p["from"] for p in r["pairs"]})
    районы = sorted(по_району.values(), key=lambda r: r["code"])
    вне = [r for r in свободные if str(r.get("day") or "") == day]
    # Переезд по решению по ревизии записан секундой раньше её пересчёта — так
    # нужно счёту (stock_routes.handle_audit_over). Человеку нужен час, когда
    # решение приняли (владелец, 10 дек 2026: «надо писать у каждого перемещения
    # время и как было это перемещение совершено»): его помнит сама ревизия.
    # Ревизии нет или решение в ней не записано — остаётся время строки.
    решено: dict = {}
    for r in вне:
        aud = str(r.get("audit") or "")
        if not aud:
            continue
        ключ = (r.get("to"), aud)
        if ключ not in решено:
            try:
                a = await db.audit_get(r.get("to") or "", aud) or {}
            except Exception as e:                       # noqa: BLE001
                log.warning(f"[move] история: ревизия {aud} не прочитана: {e}")
                a = {}
            решено[ключ] = _iso((a.get("over") or {}).get("resolved_at"))
        if решено[ключ]:
            r["at_from"] = r["at_to"] = решено[ключ]
    вне.sort(key=lambda r: str(r.get("at_to") or r.get("at") or ""), reverse=True)
    return {"day": day, "today": сегодня,
            "days": [{"day": d, "n": n} for d, n in sorted(дни.items(), reverse=True)],
            "districts": районы, "free": вне,
            "n": sum(len(r["pairs"]) for r in районы) + len(вне)}


async def pending_for_district(oid: str) -> list:
    """Незакрытые перемещения района — по ним не даём закрыть смену. Обе
    стороны: отдающий (side=give), пока не отсканировал всё, и получатель
    (side=take), пока не принял. Отдающий без приехавшего не отдаст, получатель
    без отдающего не примет — держит обоих."""
    out = []
    for doc in await db.move_orders_open():
        for to, t in (doc.get("tasks") or {}).items():
            if t.get("done_at") or t.get("cancelled_at"):
                continue
            srcs = sorted({l.get("from") for l in t.get("lines") or []} - {None})
            if to == oid:
                for src in srcs:
                    g = give_view(doc["_id"], doc, to, t, src)
                    if g["status"] in ("wait", "pause", "live", "given"):
                        out.append({**g, "side": "take"})
            elif oid in srcs and not _senior_of((t.get("give") or {}).get(oid)):
                # Взял старший — отдаёт он, смену водителей отдающего не держим.
                g = give_view(doc["_id"], doc, to, t, oid)
                if g["status"] in ("wait", "pause", "live"):
                    out.append({**g, "side": "give"})
    return out


async def plan(day: str = "") -> dict:
    """Что стоит перевезти прямо сейчас: излишек одного района закрывает дыру
    другого. Это тот же расчёт, по которому считается заявка магазину, только
    до неё: сначала смотрим, нет ли нужного у соседа, и лишь потом покупаем.

    Берём только излишек НАД собственной нормой отдающего — район отдаёт то,
    что ему самому не нужно, и его полка не проседает.

    Бутылка может лежать на полке, но не числиться в реестре кодов («QR код не
    внесён») — такую сканером не взять. Строку из-за этого НЕ режем: порядок дня
    у нас обратный — сначала район досканирует свой долг по кодам, и только
    потом едут за перемещением (владелец, 18 сен 2026). Но рядом со строкой
    едет no_codes: сколько из неё пока без кодов, чтобы было видно, где сперва
    надо внести товар.

    Открытые заявки на перемещение расчёт считает сделанными: у получателя
    уже есть то, что к нему едет, у отдающего уже нет того, что он отдаёт, и
    коды, обещанные заявке, второй раз не обещаются. Иначе, пока бутылки не
    переехали, расчёт предлагал бы перевезти то же самое второй раз."""
    import stock_value as sv
    day = str(day or "").strip() or sr._biz_day()
    cat = sr._catalog()
    cost = await sv.cost_map()
    base = await sr._district_base(day)
    norms = await db.get_stock_norms()
    inc, out = await pending_qty()
    # {район: {позиция: сколько числится кодами} } — это и есть потолок скана.
    try:
        reg = await db.qr_by_product_district_all()
    except Exception as e:                            # noqa: BLE001
        log.warning(f"[move] реестр кодов не прочитан: {e}")
        reg = {}
    for (oid, pid), n in out.items():
        per = reg.setdefault(oid, {})
        per[pid] = max(0.0, float(per.get(pid) or 0) - n)
    stock, norm = {}, {}
    for oid in OFFICE_IDS:
        have = (base.get(oid) or {}).get("have_exact") or {}
        for pid in cat:
            key = f"{oid}:{pid}"
            if key not in norms:
                continue
            stock[(oid, pid)] = (float(have.get(pid) or 0) + inc.get((oid, pid), 0.0)
                                 - out.get((oid, pid), 0.0))
            norm[(oid, pid)] = float(norms[key])
    rows = []
    for pid in {p for (_, p) in norm}:
        step = 0.5 if sr._unit(cat.get(pid) or {}) > 1 else 1
        need = [[o, norm[(o, pid)] - stock[(o, pid)]] for o in OFFICE_IDS
                if (o, pid) in norm and norm[(o, pid)] - stock[(o, pid)] > 0]
        surp = [[o, stock[(o, pid)] - norm[(o, pid)]] for o in OFFICE_IDS
                if (o, pid) in norm and stock[(o, pid)] - norm[(o, pid)] >= 1]
        for n in need:
            for s in surp:
                if n[1] <= 0 or s[1] <= 0:
                    continue
                можно = float((reg.get(s[0]) or {}).get(pid) or 0)
                x = math.floor(min(n[1], s[1]) / step) * step
                if x <= 0:
                    continue
                n[1] -= x; s[1] -= x
                # Сколько из этой строки сканером пока не взять: столько район
                # должен сперва внести по пересчёту. Счёт кодов уменьшаем, чтобы
                # один и тот же код не зачёлся двум строкам.
                без = max(0.0, x - можно)
                reg.setdefault(s[0], {})[pid] = max(0.0, можно - x)
                rows.append({"no_codes": sr._num(без),
                             "from": s[0], "from_code": OFFICE_CODES.get(s[0], ""),
                             "to": n[0], "to_code": OFFICE_CODES.get(n[0], ""),
                             "id": pid, "name": (cat.get(pid) or {}).get("name", ""),
                             "unit": sr._unit(cat.get(pid) or {}), "qty": sr._num(x),
                             "aed": round(x * float(cost.get(pid) or 0)),
                             # Чтобы владелец видел, почему строка тут: сколько
                             # у отдающего остаётся и что у получателя пусто.
                             "from_left": sr._num(stock[(s[0], pid)] - x),
                             "to_have": sr._num(stock[(n[0], pid)]),
                             "to_norm": sr._num(norm[(n[0], pid)])})
    rows.sort(key=lambda r: (-r["aed"], r["name"]))
    return {"day": day, "rows": rows,
            # Сколько во всей заявке пока без кодов: это работа «внести товар»,
            # которую район делает до того, как за перемещением приедут.
            "no_codes": sr._num(sum(r["no_codes"] for r in rows)),
            "qty": sr._num(sum(r["qty"] for r in rows)),
            "aed": sum(r["aed"] for r in rows),
            "districts": sorted({r["to_code"] for r in rows})}


# ── Заявка от оператора (владелец, 18 сен 2026) ──────────────────────────────
# «Сделай так, чтобы операторы могли создавать заявку на перемещение — ровно
# такую, как сегодня водители видят», и следом: «это должна быть не умная
# заявка — операторы должны уметь собирать её вручную». Заявка та же самая
# (create), водители видят её так же; оператор сам выбирает, откуда и куда, что
# и сколько. Здесь ничего не подсказывается и не считается — только остатки и
# коды по районам, чтобы было видно, что где лежит.
async def board(scope: set) -> dict:
    """Позиции, которые где-то лежат, и по каждой — сколько её в каждом районе,
    сколько там кодов (столько сканером и отдадут) и сколько из этого уже
    уходит по открытым заявкам."""
    day = sr._biz_day()
    cat = sr._catalog()
    base = await sr._district_base(day)
    _, out = await pending_qty()
    try:
        reg = await db.qr_by_product_district_all()
    except Exception as e:                            # noqa: BLE001
        log.warning(f"[move] реестр кодов не прочитан: {e}")
        reg = {}
    products = []
    for pid, p in cat.items():
        have = {oid: sr._num(((base.get(oid) or {}).get("have_exact") or {}).get(pid) or 0) for oid in OFFICE_IDS}
        if not any(have.values()):
            continue                                  # нигде не лежит — везти нечего
        codes = {oid: sr._num((reg.get(oid) or {}).get(pid) or 0) for oid in OFFICE_IDS}
        # Сколько из лежащего уже отдают по открытым заявкам: те же бутылки
        # второй раз не обещают — оператор видит это рядом с остатком.
        gone = {oid: sr._num(out[(oid, pid)]) for oid in OFFICE_IDS if out.get((oid, pid), 0) > 1e-9}
        products.append({"id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
                         "img": p.get("img", ""), "unit": sr._unit(p),
                         "have": have, "codes": codes, "out": gone})
    return {"day": day,
            "districts": [{"id": o, "code": OFFICE_CODES.get(o, ""), "name": OFFICE_NAMES.get(o, o),
                           "mine": o in scope} for o in OFFICE_IDS],
            "products": products}


async def create_by_operator(who: str, to: str, lines: list, note: str, scope: set) -> dict:
    """Заявка оператора: всё в один район, откуда — по строкам. Хотя бы одна
    сторона своя: везут к нему — или всё, что везут, забирают у него. Чужие
    районы между собой оператор не двигает."""
    rows = [{"from": str(l.get("from") or ""), "to": to, "id": str(l.get("id") or ""),
             "qty": l.get("qty")} for l in (lines or []) if isinstance(l, dict)]
    if to not in scope and not (rows and all(r["from"] in scope for r in rows)):
        return {"ok": False, "error": "not_yours"}
    r = await create(rows, by=f"{who} · оператор", note=note)
    return r


async def live_for(scope: set) -> dict:
    """Перемещения, которые касаются районов оператора: везут к ним или от них."""
    lv = await live()
    out = []
    for v in lv["tasks"]:
        into = v["district"] in scope
        away = any(l.get("from") in scope for l in v["lines"])
        if not (into or away):
            continue
        out.append({**v, "side": "in" if into else "out"})
    return {"day": lv["day"], "tasks": out,
            "open": sum(1 for v in out if v["status"] not in ("done", "cancelled"))}


async def cancel_by_operator(mid: str, district: str, scope: set) -> dict:
    """Снять неначатую задачу своего района. Начатую — нельзя: часть бутылок
    уже передана и лежит у получателя, снимать поздно; это решает владелец в
    STAR."""
    if district not in scope:
        return {"ok": False, "error": "not_yours"}
    doc = await db.move_order_get(mid)
    # Заявку владельца (STAR) оператор не снимает: её собирали и проверяли там,
    # и решение снять — тоже там. Своё и других операторов — можно.
    if not str((doc or {}).get("by") or "").endswith("· оператор"):
        return {"ok": False, "error": "owner_order"}
    t = ((doc or {}).get("tasks") or {}).get(district)
    if not t or t.get("done_at") or t.get("cancelled_at"):
        return {"ok": False, "error": "gone"}
    if any(float(l.get("got") or 0) > 0 for l in (t.get("lines") or [])):
        givers = sorted({(g or {}).get("driver") or "" for g in (t.get("give") or {}).values()} - {""})
        return {"ok": False, "error": "started", "driver": ", ".join(givers) or t.get("driver") or ""}
    # fresh — скан, успевший после проверки выше, снять уже не даст: иначе его
    # бутылка осталась бы за получателем.
    ok = await db.move_order_cancel(mid, district, _now(), fresh=True)
    if ok:
        log.info(f"[move] {mid}/{district}: оператор снял задачу")
    return {"ok": bool(ok)}


# ── Снять из STAR ────────────────────────────────────────────────────────────
# Снять можно и начатое: отсканированное возвращается району, который отдавал.
# Бутылка уезжает с его остатка в минуту скана, и прежнее снятие, которое
# только помечало задачу, оставляло её за получателем: на полке лежит у одних,
# числится у других, а новая заявка её не принимает — «уже отдали» (31 дек
# 2026, B1 → B5, 16 бутылок; до того 8 дек). Оба раза возвращали скриптом.
#
# Принятое получателем не возвращается: он сверил его сканом, оно у него. Что
# ещё не вернётся и почему — stock_routes.back_plan.
BACK_WAIT = 60          # секунд: столько возврат идёт сам, дальше его считают оборванным


def _back_sum(items: list) -> dict:
    """Бутылки — по позициям, с единицей: на экране их пишут словами склада."""
    by: dict = {}
    for v in items:
        l = by.setdefault(v["pid"], {"id": v["pid"], "name": v["name"], "unit": v["unit"], "qty": 0.0})
        l["qty"] += v["qty"]
    for l in by.values():
        l["qty"] = sr._num(l["qty"])
    return {"qty": sr._num(sum(l["qty"] for l in by.values())),
            "lines": sorted(by.values(), key=lambda l: l["name"])}


def _taken(task: dict, src: str) -> list:
    """Что из отданного районом src получатель принял — ответом того же вида,
    что причины back_plan: [{why: recv, qty, lines}] или пусто. Приняли ровно —
    всё отданное; неровно — отсканированное и то, что пришло без скана
    (kept), остальное ушло назад ещё при приёме (_return_short)."""
    g = (task.get("give") or {}).get(src) or {}
    ровно = bool(g.get("accepted_at")) and g.get("accept_ok", True)
    без = {l.get("id"): float(l.get("kept") or 0) for l in g.get("accept_lines") or []}
    есть = []
    for l in task.get("lines") or []:
        if l.get("from") != src:
            continue
        q = float(l.get("got") or 0) if ровно else float(l.get("recv") or 0) + без.get(l.get("id"), 0.0)
        if q > 1e-9:
            есть.append({"pid": l.get("id"), "name": l.get("name", ""), "unit": int(l.get("unit") or 1), "qty": q})
    return [{"why": "recv", **_back_sum(есть)}] if есть else []


async def _back_state(mid: str, oid: str, task: dict) -> dict:
    """Что станет с отсканированным, если задачу снять (или уже стало):
    {откуда: {"plan": {код: …}, "back": …, "left": [{why, …}]}}.

      back — будет у отдающего (вернётся сейчас или уже там); left — нет, по
      причинам: recv — принял получатель, остальное из back_plan."""
    give = task.get("give") or {}
    пары, out = [], {}
    for src in sorted({l.get("from") for l in task.get("lines") or []} - {None}):
        g = give.get(src) or {}
        out[src] = {"plan": {}, "left": _taken(task, src)}
        if not g.get("accepted_at"):
            принято = {str(c) for c in g.get("recv_codes") or []}
            пары += [(src, str(c)) for c in g.get("codes") or [] if str(c) not in принято]
    for (src, code), v in (await sr.back_plan(пары, oid, mid) if пары else {}).items():
        out[src]["plan"][code] = v
    for s in out.values():
        почему: dict = {}
        for v in s["plan"].values():
            if v["why"] not in ("", "home"):
                почему.setdefault((v["why"], v["at"] if v["why"] == "moved" else ""), []).append(v)
        s["back"] = _back_sum([v for v in s["plan"].values() if v["why"] in ("", "home")])
        s["left"] += [{"why": why, **({"at": OFFICE_CODES.get(at, "")} if at and at != oid else {}),
                       **_back_sum(items)} for (why, at), items in sorted(почему.items())]
    return out


def _stamp():
    """Сейчас — каким его вернёт база: в ней миллисекунды."""
    t = _now()
    return t.replace(microsecond=t.microsecond // 1000 * 1000)


async def _give_back(mid: str, oid: str, взяли) -> None:
    """Вернуть отсканированное по снятой задаче и записать, что вышло. Зовут и
    повторно — после обрыва: вернувшееся back_plan видит у отдающего и второй
    раз не везёт.

    взяли — отметка back_run, с которой возврат наш. По ходу она обновляется:
    база отвечает медленно — это не обрыв, и доделывать никто не возьмётся.
    Всё-таки взялся другой — дальше его дело."""
    сошлось = False
    for попытка in range(4):
        if not сошлось:
            await sr.back_tidy(mid, oid)
        сошлось = True
        task = (await db.move_order_get(mid))["tasks"][oid]
        кто = task.get("cancelled_by") or {}
        s = await _back_state(mid, oid, task)
        везти = [(src, code, v) for src, x in s.items() for code, v in x["plan"].items() if not v["why"]]
        if not везти:
            break
        for i in range(0, len(везти), 10):
            сейчас = _stamp()
            if not await db.move_back_take(mid, oid, взяли, сейчас):
                return
            взяли = сейчас
            сошлось &= all(await asyncio.gather(*(
                sr.back_by_code(code, src, oid, v, кто.get("id") or 0, кто.get("name") or "", mid)
                for src, code, v in везти[i:i + 10])))
        sr.base_drop()
    else:
        # Не вернулись и с четвёртого раза — итог не пишем: back_run остаётся,
        # и возврат доделает _back_resume.
        log.warning(f"[move] {mid}/{oid}: сняли, но вернулось не всё — повторим")
        return
    now = _now()
    if not await db.move_back_done(mid, oid, {src: {
        "back_codes": [c for c, v in x["plan"].items() if v["why"] == "home"],
        "back_q": x["back"]["qty"], "back_lines": x["back"]["lines"], "back_left": x["left"], "back_at": now,
    } for src, x in s.items() if x["plan"]}, now, взяли):
        return
    log.info(f"[move] {mid}/{oid}: сняли — " + ("; ".join(
        f"вернулось в {src} {x['back']['qty']}"
        + "".join(f", {l['why']} {l['qty']}" for l in x["left"]) for src, x in s.items() if x["plan"])
        or "возвращать нечего"))


async def _back_resume(mid: str, oid: str, task: dict) -> bool:
    """Возврат оборвался на середине (сервер перезапустили, база не ответила) —
    доделать. Сам себя он закончить не может, а кнопки у снятой задачи нет."""
    was = task.get("back_run")
    if not was or (_now() - _at(was)).total_seconds() < BACK_WAIT:
        return False
    сейчас = _stamp()
    if not await db.move_back_take(mid, oid, was, сейчас):
        return False                                   # взялся другой запрос
    log.warning(f"[move] {mid}/{oid}: возврат снятой задачи оборвался — доделываю")
    await _give_back(mid, oid, сейчас)
    return True


async def cancel(mid: str, oid: str, by: str, tgid: int = 0, dry: bool = False) -> dict:
    """Снять задачу района oid и вернуть отсканированное отдающим.

    Порядок важен: сначала задача закрыта для сканов (db.move_order_cancel),
    потом возврат. Скан, попавший в ту же секунду, либо успел записаться — и
    возврат его видит, — либо отменяет свой переезд сам (scan).

    dry — ничего не менять, только ответить, что вернётся и что нет: это число
    стоит в окне «Снять перемещение?». Повтор уже снятой отвечает тем, чем
    снятие кончилось."""
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not task or doc.get("status") == "cancelled":
        return {"ok": False, "error": "gone"}
    if not task.get("cancelled_at"):
        if task.get("done_at"):
            return {"ok": False, "error": "done"}
        if dry:
            return {"ok": True, "dry": True, **_cancel_view(oid, await _back_state(mid, oid, task))}
        srcs = sorted({l.get("from") for l in task.get("lines") or []} - {None})
        now = _stamp()
        взяли = await db.move_order_cancel(
            mid, oid, now, {"cancelled_by": {"name": by, "id": int(tgid or 0)}, "back_run": now}, srcs=srcs)
        if взяли:
            await _give_back(mid, oid, now)
        task = (await db.move_order_get(mid))["tasks"][oid]
        if not взяли and not task.get("cancelled_at"):
            return {"ok": False, "error": "done"}      # последнюю пару приняли в эту же секунду
    elif dry:
        return {"ok": False, "error": "cancelled"}
    # Записанное, а не посчитанное заново: вернувшуюся бутылку с тех пор могли
    # продать или отдать по другой заявке.
    s = {}
    for src in sorted({l.get("from") for l in task.get("lines") or []} - {None}):
        g = (task.get("give") or {}).get(src) or {}
        снята = g.get("back_at") and not g.get("accepted_at")
        s[src] = {"back": {"qty": g.get("back_q") or 0, "lines": g.get("back_lines") or []} if снята
                  else _back_sum([]), "left": (g.get("back_left") or []) if снята else _taken(task, src)}
    return {"ok": True, "back_run": bool(task.get("back_run")), **_cancel_view(oid, s)}


def _cancel_view(oid: str, s: dict) -> dict:
    """Ответ экрану: по каждому отдающему — сколько вернулось (или вернётся) и
    что нет; поля те же, что у снятой передачи в списке и истории (_back_view)."""
    return {"to": oid, "to_code": OFFICE_CODES.get(oid, ""),
            "sources": [{"from": src, "code": OFFICE_CODES.get(src, ""), "back": x["back"]["qty"],
                         "back_lines": x["back"]["lines"], "back_left": x["left"]}
                        for src, x in sorted(s.items(), key=lambda e: OFFICE_CODES.get(e[0], ""))]}


# ── Ручки ────────────────────────────────────────────────────────────────────
async def handle_drv_list(request):
    me = request["driver"]
    return web.json_response(await tasks_for_driver(me["name"], me.get("district") or ""),
                             headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def _body(request) -> dict:
    try:
        return await request.json()
    except Exception:                                  # noqa: BLE001
        return {}


async def handle_drv_claim(request):
    me, b = request["driver"], await _body(request)
    r = await claim(request.match_info.get("mid") or "", str(b.get("district") or ""),
                    me["name"], request["tg"].get("id") or 0, me.get("district") or "")
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_drv_release(request):
    me, b = request["driver"], await _body(request)
    r = await release(request.match_info.get("mid") or "", str(b.get("district") or ""), me["name"],
                      me.get("district") or "")
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_drv_scan(request):
    me, b = request["driver"], await _body(request)
    # district в запросе — район-получатель (ключ задачи); отдаёт водитель со
    # своего района, и его район берём из подписи, а не из запроса.
    r = await scan(request.match_info.get("mid") or "", str(b.get("district") or ""),
                   str(b.get("code") or ""), me["name"], request["tg"].get("id") or 0,
                   me.get("district") or "")
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_drv_start(request):
    """POST {district} — «Начать перемещение»: district — район-получатель."""
    me, b = request["driver"], await _body(request)
    r = await give_start(request.match_info.get("mid") or "", str(b.get("district") or ""),
                         me["name"], request["tg"].get("id") or 0, me.get("district") or "")
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_drv_receive(request):
    """POST {district, from, code} — получатель сканирует бутылку передачи
    from → district (district — его район, сверяется с подписью)."""
    me, b = request["driver"], await _body(request)
    r = await receive(request.match_info.get("mid") or "", str(b.get("district") or ""),
                      str(b.get("from") or ""), str(b.get("code") or ""), me["name"],
                      request["tg"].get("id") or 0, me.get("district") or "")
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_drv_accept(request):
    """POST {district, from, ok, note} — «Принял» (только когда отсканировано
    всё) / «Не всё пришло» (ok=false: расхождение — по сканам получателя;
    lines из старого приложения не берутся)."""
    me, b = request["driver"], await _body(request)
    r = await accept(request.match_info.get("mid") or "", str(b.get("district") or ""),
                     str(b.get("from") or ""), me["name"], request["tg"].get("id") or 0,
                     me.get("district") or "", ok=b.get("ok") is not False,
                     lines=b.get("lines") if isinstance(b.get("lines"), list) else [],
                     note=str(b.get("note") or ""),
                     kept=b.get("kept") if isinstance(b.get("kept"), list) else [])
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


def _own_name(request, b) -> str:
    """Кем подписан старший — полем «as», как во всех решениях из STAR."""
    return str((b or {}).get("as") or "").strip()[:60] or "старший"


async def _send_back_again(mid: str, oid: str, src: str, g: dict, by: str, tgid: int) -> dict:
    """Вернуть получателю то, что ушло обратно отдающему при «принял неровно».

    Зеркало `_return_short`: раз товар всё-таки приехал, бутылки снова
    переезжают к получателю — теми же кодами, а что возвращалось числом,
    возвращается числом."""
    коды = [str(c) for c in (g.get("back_codes") or [])]
    числом = list(g.get("back_qty") or [])
    if not коды and not числом:
        return {}
    ушло = []
    for c in коды:
        r = await sr.move_by_code(c, oid, tgid or 0, by, "move", "", expect_from=src)
        if r.get("ok"):
            await db.stock_transfer_mark(r.get("transfer_id") or "",
                                         {"move_id": mid, "move_back_undo": True})
            ушло.append(c)
        else:
            log.info(f"[move] вернуть {c} получателю не вышло: {r.get('verdict')}")
    for x in числом:
        p = sr._catalog().get(x.get("id")) or {}
        await db.add_stock_transfer({
            "day": sr._biz_day(), "from": src, "to": oid, "product_id": x.get("id"),
            "product_name": p.get("name", "") or x.get("name", ""), "qty": x.get("qty"),
            "src": "move_back_undo", "by": tgid or 0, "by_name": str(by or "")[:60],
            "by_kind": "move", "move_id": mid, "at": _now()})
    sr.base_drop()
    log.info(f"[move] {mid}/{oid}: возврат отменён — кодов {len(ушло)}, числом {len(числом)}")
    return {"codes": ушло, "qty": числом, "at": _now()}


async def accept_even(mid: str, oid: str, src: str, by: str, tgid: int = 0) -> dict:
    """«Приняли неровно» оказалось ошибкой приёма: товар пришёл весь.

    Владелец, 24 сен 2026: «при перемещении приняли весь товар, то что здесь
    написано это ошибка». Так и было: четыре бутылки той передачи получатель
    просто не поднёс к камере, а через два дня отсканировал их же на своей
    ревизии — значит, они у него.

    Склад это не двигает и двигать не должно: бутылка переезжает в тот момент,
    когда её сканирует ОТДАЮЩИЙ, — расхождение жило только записью в истории и
    красной плашкой. Прежние цифры кладём рядом (`accept_lines_was`): что приём
    шёл неровно, из истории не стираем, снимаем только вывод."""
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or not task:
        return {"ok": False, "error": "gone"}
    g = (task.get("give") or {}).get(src) or {}
    if not g.get("accepted_at"):
        return {"ok": False, "error": "not_accepted"}
    if g.get("accept_ok", True):
        return {"ok": False, "error": "not_diff"}
    # Непринятое мы вернули отдающему — раз пришло всё, отправляем обратно тем
    # же путём: сначала поимённо кодами, потом числом. Иначе «расхождения нет»
    # оставило бы товар на чужом районе.
    вернулось = await _send_back_again(mid, oid, src, g, by, tgid)
    lines = [dict(l) for l in (task.get("lines") or [])]
    for l in lines:
        if l.get("from") == src:
            l["recv"] = l.get("got") or 0
    sets = {"accept_ok": True, "accept_lines": [],
            "back_codes": [], "back_qty": [], "back_at": None,
            "back_undone": вернулось or None,
            "accept_lines_was": g.get("accept_lines") or [],
            "recv_codes": list(g.get("codes") or []),
            "evened_by": str(by or "")[:60], "evened_by_id": int(tgid or 0),
            "evened_at": _now()}
    if not await db.move_accept_even(mid, oid, src, lines, sets):
        return {"ok": False, "error": "not_diff"}
    log.info(f"[move] {by}: расхождение снято, принято ровно · {src} → {oid} ({mid})")
    doc = await db.move_order_get(mid)
    task = (doc.get("tasks") or {}).get(oid) or {}
    return {"ok": True, "task": give_view(mid, doc, oid, task, src, by)}


async def handle_own_accept_even(request):
    """POST {move_id, to, from, as} — снять расхождение: приняли всё."""
    b = await _body(request)
    r = await accept_even(str(b.get("move_id") or ""), str(b.get("to") or ""),
                          str(b.get("from") or ""), _own_name(request, b),
                          int(request.get("owner_id") or 0))
    return web.json_response(r, status=200 if r.get("ok") else 409, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


async def handle_own_take(request):
    """POST {from, to?, move_id?, as} — старший берёт на себя передачу
    «from → to» (или все с района from, если to не задан)."""
    b = await _body(request)
    r = await senior_take(str(b.get("from") or ""), _own_name(request, b), int(request.get("owner_id") or 0),
                          str(b.get("to") or ""), str(b.get("move_id") or ""))
    return web.json_response(r, status=200 if r.get("ok") else 409, headers=CORS_HEADERS,
                             dumps=lambda o: json.dumps(o, default=str))


async def handle_own_drop(request):
    """POST {from, to?, move_id?, as} — вернуть водителям передачу «from → to»
    (или всё, что взял с района from, если to не задан)."""
    b = await _body(request)
    r = await senior_drop(str(b.get("from") or ""), _own_name(request, b),
                          str(b.get("to") or ""), str(b.get("move_id") or ""))
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_scan(request):
    """POST {district, from, code, as} — старший сканирует бутылку в передачу
    «from → district», которую взял на себя."""
    b = await _body(request)
    r = await scan(request.match_info.get("mid") or "", str(b.get("district") or ""),
                   str(b.get("code") or ""), _own_name(request, b),
                   int(request.get("owner_id") or 0), str(b.get("from") or ""), senior=True)
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def check_code(mid: str, oid: str, src: str, code: str) -> dict:
    """Проверка сканом: та ли бутылка лежит в отложенном (владелец, 20 сен 2026:
    «водители подготовили товар на своём районе, отсканировали и отложили; но
    приехал старший и хочет проверить, что они всё правильно отсканировали»).

    Ничего не меняет — ни склад, ни строки, ни статусы: это сверка глазами
    сканера. Отвечает одно из трёх: бутылка в этой отдаче, бутылка есть, но не
    отсюда (и где она числится), кода нет в реестре."""
    code = str(code or "").strip()
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or not task or task.get("cancelled_at"):
        return _res("gone")
    lines = task.get("lines") or []
    if not any(l.get("from") == src for l in lines):
        return _res("gone")
    g = give_view(mid, doc, oid, task, src)
    пара = {"got": g["got"], "qty": g["need"], "status": g["status"], "from_code": g["from_code"],
            "lines": [{"id": l["id"], "name": l["name"], "unit": l["unit"],
                       "qty": l["qty"], "got": l["got"]} for l in g["lines"]]}
    if not code:
        return _res("empty", pair=пара)
    gv = (task.get("give") or {}).get(src) or {}
    codes = gv.get("codes") or []
    qr = await db.qr_get(code)
    if not qr:
        return _res("unknown", code=code, pair=пара)
    pid = str(qr.get("product_id") or "")
    pname = qr.get("product_name") or ""
    line = next((l for l in g["lines"] if l["id"] == pid), None)
    if code in codes:
        return _res("ok", code=code, name=pname, id=pid,
                    qty=sr._num(float(qr.get("qty") or 1)),
                    unit=(line or {}).get("unit") or 1, line=line, pair=пара)
    # Не в этой отдаче. Говорим, где она сейчас: у отдающего (значит, её просто
    # не отсканировали), у получателя или на третьем районе.
    at = (qr.get("district") or "").strip()
    return _res("not_here", code=code, name=pname, id=pid,
                at=at, at_code=OFFICE_CODES.get(at, ""),
                in_task=bool(line), pair=пара)


async def check_done(mid: str, oid: str, src: str, name: str, by: int,
                     seen, extra: int, missing: list) -> dict:
    """Проверка закончена — записываем, кто проверял и что вышло."""
    doc = await db.move_order_get(mid)
    task = ((doc or {}).get("tasks") or {}).get(oid)
    if not doc or not task:
        return {"ok": False, "error": "gone"}
    g = give_view(mid, doc, oid, task, src)
    await db.move_give_check(mid, oid, src, {
        "by": int(by or 0), "by_name": str(name or "")[:60], "at": _now(),
        "seen": sr._num(float(seen or 0)), "got": g["got"],
        "extra": int(extra or 0),
        "missing": [{"id": str(m.get("id") or ""), "name": str(m.get("name") or "")[:60],
                     "qty": sr._num(float(m.get("qty") or 0))} for m in (missing or [])][:40],
        "ok": abs(float(seen or 0) - float(g["got"] or 0)) < 1e-9 and not extra,
    })
    log.info(f"[move] {mid}/{oid}: {name} проверил отдачу из {src} — "
             f"{seen} из {g['got']}, лишних {extra}")
    return {"ok": True, "task": g}


async def handle_own_check(request):
    """POST {district, from, code, as} — проверочный скан из STAR."""
    b = await _body(request)
    r = await check_code(request.match_info.get("mid") or "", str(b.get("district") or ""),
                         str(b.get("from") or ""), str(b.get("code") or ""))
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_check_done(request):
    """POST {district, from, seen, extra, missing, as} — закрыть проверку."""
    b = await _body(request)
    r = await check_done(request.match_info.get("mid") or "", str(b.get("district") or ""),
                         str(b.get("from") or ""), _own_name(request, b),
                         int(request.get("owner_id") or 0), b.get("seen") or 0,
                         int(b.get("extra") or 0),
                         b.get("missing") if isinstance(b.get("missing"), list) else [])
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_receive(request):
    """POST {district, from, code, as} — старший принимает сканом то, что ему
    отдали (владелец, 20 сен 2026: «почему из АМБАР СТАР нельзя отсканировать
    товар, который я принимаю? у нас же и принимающая, и отдающая сторона
    сканирует»). district — район-получатель: старший принимает за него, своего
    района у него нет. Правила те же, что у водителя: засчитывается только
    бутылка этой передачи, последний скан принимает её сам."""
    b = await _body(request)
    oid = str(b.get("district") or "")
    r = await receive(request.match_info.get("mid") or "", oid, str(b.get("from") or ""),
                      str(b.get("code") or ""), _own_name(request, b),
                      int(request.get("owner_id") or 0), oid)
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_accept(request):
    """POST {district, from, ok, note, as} — «Принял» (когда отсканировано всё)
    или «Не всё пришло» из STAR, за район-получатель."""
    b = await _body(request)
    oid = str(b.get("district") or "")
    r = await accept(request.match_info.get("mid") or "", oid, str(b.get("from") or ""),
                     _own_name(request, b), int(request.get("owner_id") or 0), oid,
                     ok=b.get("ok") is not False, lines=[], note=str(b.get("note") or ""),
                     kept=b.get("kept") if isinstance(b.get("kept"), list) else [])
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_plan(request):
    return web.json_response(await plan(request.query.get("day") or ""),
                             headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_create(request):
    b = await _body(request)
    rows = b.get("rows")
    if not isinstance(rows, list) or not rows:
        p = await plan()
        rows = p["rows"]
    r = await create(rows, by=str(b.get("by") or "STAR"), note=str(b.get("note") or ""))
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_live(request):
    return web.json_response(await live(request.query.get("day") or ""),
                             headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_history(request):
    try:
        back = int(request.query.get("days") or 30)
    except ValueError:
        back = 30
    return web.json_response(await history(request.query.get("day") or "", back),
                             headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


async def handle_own_cancel(request):
    """POST {district, as} — снять задачу района district, вернув отсканированное.
    GET ?district= (…/cancel/plan) — только ответить, что вернётся: своим
    адресом, чтобы сервер, который его ещё не знает, не снял вместо ответа. Без
    district — все живые задачи заявки."""
    dry, mid = request.method == "GET", request.match_info.get("mid") or ""
    b = request.query if dry else await _body(request)
    район, by, tgid = str(b.get("district") or ""), _own_name(request, b), int(request.get("owner_id") or 0)
    if район:
        r = await cancel(mid, район, by, tgid, dry=dry)
    else:
        tasks = ((await db.move_order_get(mid)) or {}).get("tasks") or {}
        все = [await cancel(mid, oid, by, tgid, dry=dry) for oid, t in tasks.items()
               if not t.get("done_at") and not t.get("cancelled_at")]
        r = {"ok": any(x["ok"] for x in все), "tasks": все}
    return web.json_response(r, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))
