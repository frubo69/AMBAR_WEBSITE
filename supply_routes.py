"""Заявка в магазин и приход от него: Excel туда, Excel обратно.

Цикл, ради которого всё:

    1. Программа считает, чего не хватает до нормы  (stock_routes.handle_order)
    2. Выгружаем это в .xlsx и отправляем в магазин  → handle_export
    3. Магазин проставляет, что у него реально есть, и присылает файл назад
    4. Загружаем файл обратно                        → handle_import
    5. Получается поставка: что и сколько мы правда заберём
    6. Водитель видит её у себя и сканирует бутылки при получении

Ключ к 3–4 шагам — колонка с кодом позиции. Магазин правит количества и может
переставить или удалить строки; по названию сопоставлять нельзя, потому что
«Absolut 1 ltr» у них в файле легко станет «ABSOLUT BLUE 1L». Код едет в файле
и возвращается неизменным, а название рядом — чтобы человеку было понятно.

Лист один и сразу по точкам: «сколько всего» — это сумма по строке, и хранить
её отдельным листом значило держать два числа об одном и том же. Заодно из
файла возвращается развозка — какая бутылка в какое здание, а не общий ворох.
"""
import io
import logging
import os
import re
import zipfile
from datetime import datetime, timezone, timedelta

from aiohttp import web

import db
import supply_log
from owner_auth import require_owner, CORS_HEADERS
from config_offices import OFFICE_IDS, OFFICE_NAMES, OFFICE_CODES
from config_stock_order import order_key, own_no, STOCK_ORDER   # порядок обхода полок, как в их таблице

log = logging.getLogger("supply")

# Файл уходит в магазин — он на английском целиком. Заголовки читает их
# сотрудник, и «Подтверждено» ему ничего не говорит.
# Колонка кода из файла УБРАНА (владелец, 27 сен 2026). Прятать её не вышло:
# просмотрщик на айфоне не смотрит ни на hidden, ни на нулевую ширину — код
# всё равно был виден магазину. Вместо неё якорем стал номер позиции «№»:
# он и человеку говорит, где строка в его таблице, и нам раскладывает ответ.
# Имя оставлено, чтобы читать СТАРЫЕ файлы: заявка, отправленная до правки,
# вернётся с колонкой Code, и разбор обязан её принять.
CODE_COL = "Code"          # только для файлов, отправленных до 27 сен 2026
NUM_COL = "№"              # номер позиции — по нему идёт возврат
ITEM_COL = "Item"
TOTAL_COL = "Total"          # считается формулой, а не нами
PRICE_COL = "Price, AED"     # наша закупочная цена за бутылку / коробку 24
AMOUNT_COL = "Amount, AED"   # цена × Total, формулой
# Тысячи НЕ разделяем вовсе (владелец, 27 сен 2026: «можем в заявке в тысячах
# не делить запятой?? просто пробела будет достаточно»).
#
# Пробел оказался недостижим. Просмотрщик на айфоне, которым заявку и смотрят,
# разбирает формат по-своему: проверено пробником из шести вариантов — при
# любом пробеле (экранированном, голом, в кавычках, неразрывном) он рисует
# СВОЮ запятую и вдобавок теряет копейки («2,436» вместо «2 436.00»). Целыми
# доходят ровно два формата: канонический '#,##0.00' и этот, без группировки.
#
# Раз пробела не будет, выбираем меньшее зло: запятой нет, копейки на месте,
# число остаётся числом и формулы считаются. В настоящем Excel у магазина —
# то же самое.
MONEY = '0.00;-0.00;;@'   # деньги с копейками, без разделителя тысяч, ноль — пустая клетка

# Ноль показываем пустой клеткой. В файле все позиции каталога, и лист, залитый
# нулями, читать невозможно: глаз ищет числа, а видит шум.
ZERO_BLANK = "0;\\-0;;@"
# Пустые строки под итогом. Итог — последняя строка листа, и на телефоне
# просмотрщик прижимает её к самому низу экрана: она наполовину уходит под
# край и её приходится выкручивать пальцем. Несколько пустых строк снизу
# ничего не стоят, а итог перестаёт липнуть к краю.
TAIL_ROWS = 8
SHEET_MAIN = "Order"

# Названия точек у нас записаны кириллицей, хотя районы английские.
DIST_EN = {"jvc": "JVC", "bbay": "Business Bay", "silicon": "Silicon Oasis",
           "alguses": "Al Qusais", "tecom": "Tecom"}


def _with_cached_values(raw: bytes, calc: dict) -> bytes:
    """Дописать формулам посчитанный результат.

    Книга, собранная программой, содержит формулу и ничего больше: значение
    появится, когда файл откроют в Excel и он пересчитает. Но открывают его
    сперва не в Excel — в предпросмотре телефона, в телеграме, в почте. Там
    никто ничего не считает, и вся колонка Total показывает нули: файл выглядит
    сломанным раньше, чем до него дойдут руки.

    Поэтому кладём рядом с формулой её результат. Excel всё равно пересчитает
    сам (fullCalcOnLoad), а просмотрщик покажет то, что мы посчитали.
    """
    buf = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as src, \
         zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename.startswith("xl/worksheets/sheet"):
                xml = data.decode("utf-8")

                def put(m):
                    v = calc.get(m.group(2))
                    if v is None:
                        return m.group(0)
                    # Формула вернёт пустоту — её и кладём, иначе просмотрщик
                    # покажет ноль там, где мы ничего не просили.
                    if v == "":
                        tag = m.group(1)
                        if ' t="' not in tag:
                            tag = tag[:-1] + ' t="str">'
                        return f"{tag}{m.group(3)}<v></v></c>"
                    return f"{m.group(1)}{m.group(3)}<v>{v}</v></c>"

                # Пустой <v/> после формулы openpyxl ставит сам — в него и
                # смотрит просмотрщик, показывая ноль.
                xml = re.sub(
                    r'(<c r="([A-Z]+\d+)"[^>]*>)(<f>.*?</f>)(?:<v\s*/>|<v>[^<]*</v>)?</c>',
                    put, xml)
                data = xml.encode("utf-8")
            dst.writestr(item, data)
    return buf.getvalue()


def _catalog_by_id():
    from operator_routes import _catalog_by_id as f
    return f()


def _nums() -> tuple[dict, dict]:
    """{позиция: номер} и обратно. Номер — место в обходе полок: тот же, что
    человек видит в пересчёте, чек-листе и оценке склада, и тот же, что в
    рабочей таблице «отчёт-заявка». Проверено 27 сен 2026: все 126 позиций
    каталога есть в обходе, номера 1…126 без повторов.

    Позиция, заведённая из STAR, в обходе руками не вписана, но место у неё
    своё и постоянное — её собственный номер (config_stock_order.own_no:
    p127 → 127): он не зависит от того, где она стоит в каталоге и что завели
    или убрали рядом, иначе ответ магазина по вчерашнему файлу лёг бы не на ту
    строку.

    Позиции, у которой места нет вовсе, `order_key` отдаёт один и тот же ключ
    на всех — номер такой позиции дали бы одинаковый. Поэтому такие идут
    хвостом, по порядку каталога, мимо занятых номеров."""
    cat = _catalog_by_id()
    прямо, хвост = {}, []
    for pid in cat:
        no = own_no(pid)
        if no is not None:
            прямо[pid] = no
        else:
            хвост.append(pid)
    занято, n = set(прямо.values()), len(STOCK_ORDER)
    for pid in хвост:
        n += 1
        while n in занято:
            n += 1
        прямо[pid] = n
    return прямо, {n: pid for pid, n in прямо.items()}


async def _order_rows(day):
    """Строки заявки — тем же расчётом, что и на экране «Закуп»."""
    import stock_routes
    from aiohttp.test_utils import make_mocked_request
    # Логика заявки живёт в stock_routes и там же должна остаться: два расчёта
    # «сколько докупить» рано или поздно разойдутся, и никто не заметит.
    return await stock_routes.order_rows(day)


def _now_dubai() -> datetime:
    """Сейчас по Дубаю — отдельной функцией, чтобы тест мог подставить час."""
    from bizday import DUBAI_TZ
    return datetime.now(DUBAI_TZ)


async def answer_day(snap: dict = None) -> tuple[str, str]:
    """Каким днём датировать ответ магазина: (день поставки, день документа заявки).

    Магазин отвечает на последний высланный файл; его документ — снимок
    zayavka_last_full (zayavki._id = день закрытой смены). Поставка по ответу
    датируется ДНЁМ ЗАКУПКИ этого документа: buy_day заморозки, у
    незамороженного — следующий за днём документа, как на экране заявки и в
    имени файла. Раньше брались учётные сутки момента загрузки (_biz_day):
    заявку собирают под утро, ответ часто грузят до 10:00, и в этот час
    учётные сутки — ещё вчерашние. 3 ноя 2026 ответ, загруженный в 09:14, лёг
    поставкой на 2 ноября, а правками — на заявку 1 ноября, у которой уже
    была своя поставка. Владелец, 4 ноя 2026: «отработали заявку 3 числа,
    значит и пиши её 3-м числом».

    Границы: не раньше учётных суток сейчас (файл, высланный заново через
    несколько дней, не утянет поставку в прошлое) и не позже календарного дня
    по Дубаю (смена, закрытая после 10:00, не отправит поставку в завтра).
    Снимка нет — учётные сутки, а документ — заявка, по которой закупаемся
    в этот день, как и раньше.
    """
    import stock_routes as _sr
    from bizday import next_day
    now = _now_dubai()
    today = _sr._biz_day(now)
    calendar = now.strftime("%Y-%m-%d")
    if snap is None:
        try:
            snap = await db.zayavka_last_full()
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] снимок заявки не прочитан: {e}")
            snap = {}
    order_day = str((snap or {}).get("_id") or "")
    if not order_day:
        try:
            return today, (await db.zayavka_freeze_for_buy(today)).get("day") or today
        except Exception:                            # noqa: BLE001
            return today, today
    try:
        buy = (await db.zayavka_freeze_get(order_day)).get("buy_day") or ""
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] заморозка заявки {order_day} не прочитана: {e}")
        buy = ""
    if not buy:
        try:
            buy = next_day(order_day)
        except ValueError:                           # _id снимка — не дата
            buy = today
    return min(max(buy, today), calendar), order_day


@require_owner
async def handle_export(request):
    """Заявка файлом по ссылке — для браузера. ?sid= — файл свободной заявки
    Барракуде по её составу."""
    free_sid = str(request.query.get("sid") or "").strip()[:40]
    if free_sid:
        sup, no = await _free_for(free_sid, ("wait", "open"))
        if no:
            return no
        raw, name = await _free_book(sup)
    else:
        raw, name = await _build_book((request.query.get("day") or "").strip())
    return web.Response(
        body=raw,
        headers={**CORS_HEADERS,
                 "Content-Type": "application/vnd.openxmlformats-officedocument."
                                 "spreadsheetml.sheet",
                 "Content-Disposition": f'attachment; filename="{name}"'})


@require_owner
async def handle_send(request):
    """Прислать заявку файлом в телеграм — так её и отправляют дальше.

    В мини-приложении скачать файл некуда: браузера у него нет, а «загрузки» на
    телефоне ещё поискать. Зато переслать документ из своего же чата магазину —
    одно движение, поэтому бот кладёт файл владельцу в переписку."""
    from api_server import _aiohttp
    from owner_routes import OWNER_BOT_TOKEN
    if not OWNER_BOT_TOKEN:
        return web.json_response({"error": "no_bot"}, status=500, headers=CORS_HEADERS)
    try:
        body = await request.json()              # {day, as, sid?}: «as» — подпись в хронологии
    except Exception:                            # noqa: BLE001
        body = {}
    # Свободная заявка Барракуде — своим файлом по её составу (владелец, 8 ноя
    # 2026); снимок заявки дня она не трогает — ответ на неё грузят с тем же
    # sid. Выслать можно, пока магазин не ответил.
    free_sid = str(body.get("sid") or request.query.get("sid") or "").strip()[:40]
    free_sup = None
    if free_sid:
        free_sup, no = await _free_for(free_sid, ("wait",))
        if no:
            return no
        raw, name = await _free_book(free_sup)
        caption = ("Свободная заявка в магазин · "
                   + name.removeprefix("AMBAR-zayavka-extra-").removesuffix(".xlsx"))
    else:
        raw, name = await _build_book((request.query.get("day") or "").strip())
        caption = "Заявка в магазин · " + name.removeprefix("AMBAR-zayavka-").removesuffix(".xlsx")
    form = _aiohttp.FormData()
    form.add_field("chat_id", str(request.get("owner_id") or 0))
    form.add_field("caption", caption)
    form.add_field("document", raw, filename=name,
                   content_type="application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet")
    url = f"https://api.telegram.org/bot{OWNER_BOT_TOKEN}/sendDocument"
    to = _aiohttp.ClientTimeout(total=30)
    try:
        async with _aiohttp.ClientSession(timeout=to) as sess:
            async with sess.post(url, data=form) as r:
                res = await r.json()
    except Exception as e:
        log.error(f"[supply] отправка файла: {e}")
        return web.json_response({"error": "send_failed"}, status=502, headers=CORS_HEADERS)
    if not res.get("ok"):
        log.error(f"[supply] телеграм отказал: {res.get('description')}")
        return web.json_response({"error": "telegram", "detail": res.get("description")},
                                 status=502, headers=CORS_HEADERS)
    # В реестр переписки владельца: файл-заявка — такое же сообщение бота, как
    # любое другое, и по тревоге («тетрис») должен уходить вместе со всеми.
    # Без этой строки заявка на закупку переживала штору и палила работу.
    try:
        from api_server import _remember_owner_msg
        await _remember_owner_msg(OWNER_BOT_TOKEN, request.get("owner_id") or 0, res)
    except Exception as e:
        log.debug(f"[supply] реестр заявки: {e}")
    if free_sup:
        now = datetime.now(timezone.utc)
        who = _owner_name(request, body)
        await db.supply_set(free_sid, {"sent_at": now, "sent_by": who,
                                       "sent_n": int(free_sup.get("sent_n") or 0) + 1},
                            only_open=False)
        await supply_log.add("sent", free_sid, who=who, note=name, at=now)
        log.info(f"[supply] свободная заявка {free_sid}: файл {name} выслан · {who}")
        return web.json_response({"ok": True, "file": name, "supply_id": free_sid}, headers=CORS_HEADERS)
    # Хронология заявки: файл выслан — кем и когда. Под днём заявки, снимок
    # которой только что записал _build_book (zayavka_save → at = сейчас).
    try:
        snap = await db.zayavka_last_full()
        await supply_log.add("sent", day=str(snap.get("_id") or ""),
                             who=_owner_name(request, body), note=name)
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[supply] хронология: отправка файла не записана: {e}")
    return web.json_response({"ok": True, "file": name}, headers=CORS_HEADERS)


async def _build_book(day: str):
    """Заявка в .xlsx — тот файл, который уходит в магазин.

    Вид листа задан владельцем: он один раз разложил его так, как удобно
    человеку в магазине, и дальше файл собирается по этому образцу. Отсюда
    пустая колонка слева, нумерация строк, чёрная шапка и красная полоса с
    просьбой — их видно раньше, чем начинают читать.

    Один лист и сразу в разрезе точек. Отдельная «просто заявка» была лишней:
    магазин всё равно смотрит в неё, а нам потом нужно знать, куда развозить —
    и два списка приходилось сверять глазами.

    С ценами (владелец, 22 сен 2026): сразу после названия — «Price, AED»,
    наша закупочная цена за бутылку или коробку 24 — та же, что оценивает
    склад (stock_value.cost_map: рука владельца → лист config_cost → поставка);
    справа от Total — «Amount, AED» = цена × количество. Под таблицей две
    строки: TOTAL — количества по районам, итог растянут на Total и Amount;
    ровно под ней AMOUNT — сумма каждого района (магазин бьёт закупку на пять
    чеков, по чеку на район) и общий итог. Всё формулами: поправят цену или
    количество — суммы пересчитаются сами.

    Total в строке — формула. Магазин правит числа по точкам, и переписанный
    руками итог разошёлся бы с ними в первый же раз."""
    data = await _order_rows(day)
    # Заявку датируем днём закупки, а не уходящей сменой: файл уходит в
    # магазин под утро, и дата на нём — та, в которую мы приедем. Иначе
    # утром перед тобой лежит документ со вчерашним числом и выглядит
    # старым (владелец, 26 сен 2026).
    buy = data.get("buy_day") or data["day"]
    # В файл едет только то, что просим. Позиция, которой не нужно ни одной
    # бутылки, — это пустая строка среди сотни таких же: магазин листает их
    # глазами, ищет, где же цифры, и однажды пропустит настоящую. Понадобится
    # в следующий раз хоть одна — строка вернётся сама, файл собирается заново
    # каждую смену.
    #
    # Цена решения: раньше магазин мог дописать количество в любую строку
    # каталога и предложить то, чего мы не просили. Теперь такой строки в файле
    # нет — вписывать придётся руками, с кодом.
    src = [r for r in (data.get("all_rows") or data["rows"]) if r["need_total"] > 0]
    # Порядок как в их таблице: заявку собирают, идя вдоль полок, и список,
    # отсортированный по количеству, заставляет бегать по залу кругами.
    rows = sorted(src, key=lambda r: order_key(r["id"]))
    # Выключенный район в файл не едет вовсе: магазину не нужна колонка с
    # нулями, а нам — вопрос «а сюда сколько?» (владелец, 24 сен 2026).
    dist = [d["id"] for d in data["districts"] if not d.get("off")]
    raw, info = await _book_xlsx(rows, dist, f"Purchase order · {buy}")

    # Снимок того, что просили: в файле все позиции каталога, и вернувшийся ноль
    # сам по себе не отличает «магазин отказал» от «мы и не заказывали».
    # Только у заявки дня: файл свободной заявки Барракуде (_free_book) снимка
    # не трогает — иначе её файл подменил бы заявку дня при загрузке ответа.
    try:
        await db.zayavka_save(
            data["day"],
            {r["id"]: r["need_total"] for r in rows if r["need_total"]},
            by={r["id"]: {o: c["need"] for o, c in r["cells"].items() if c["need"]}
                for r in rows if r["need_total"]})
    except Exception as e:
        log.warning(f"[supply] снимок заявки: {e}")

    name = f"AMBAR-zayavka-{buy}.xlsx"
    log.info(f"[supply] выгрузка заявки {data['day']}: {len(rows)} позиций, "
             f"из них с потребностью {sum(1 for r in rows if r['need_total'])}, "
             f"на {info['money']:,.2f} AED, без цены {info['no_price']}")
    return raw, name


async def _free_book(sup: dict):
    """Файл свободной заявки Барракуде — тот же лист, что у заявки дня, по её
    составу: до ответа магазина — текущие строки (их ещё можно править),
    после — снимок ask_by, что просили. Районы — только те, куда что-то
    заказано. Снимок заявки дня не пишется."""
    cat = _catalog_by_id()
    items = sup.get("items") or []
    ask = sup.get("ask_by") or {it["id"]: (it.get("by_district") or {}) for it in items}
    names = {it["id"]: it.get("name") or "" for it in items}
    rows = []
    for pid, by in ask.items():
        cells = {}
        for o, n in (by or {}).items():
            try:
                n = _qn(n)
            except (TypeError, ValueError):
                n = 0
            if o in OFFICE_IDS and n > 0:
                cells[o] = {"need": n}
        if not cells:
            continue
        rows.append({"id": pid, "name": (cat.get(pid) or {}).get("name") or names.get(pid) or pid,
                     "need_total": _qn(sum(c["need"] for c in cells.values())), "cells": cells})
    rows.sort(key=lambda r: order_key(r["id"]))
    dist = [o for o in OFFICE_IDS if any(o in r["cells"] for r in rows)]
    date = _now_dubai().strftime("%Y-%m-%d")
    raw, info = await _book_xlsx(rows, dist, f"Additional purchase order · {date}")
    name = f"AMBAR-zayavka-extra-{date}.xlsx"
    log.info(f"[supply] файл свободной заявки {sup.get('_id') or ''}: {len(rows)} позиций, "
             f"на {info['money']:,.2f} AED, без цены {info['no_price']}")
    return raw, name


async def _book_xlsx(rows: list, dist: list, title: str):
    """Сам лист .xlsx по строкам {id, name, need_total, cells{район: {need}}} и
    районам — один файл и для заявки дня, и для свободной заявки Барракуде
    (владелец, 8 ноя 2026). Снимка заявки здесь нет — его пишет _build_book.
    Возвращает (байты, {money, no_price})."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter
    try:
        import stock_value
        costs = await stock_value.cost_map()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[supply] цены закупки для заявки: {e}")
        costs = {}

    def price_of(pid):
        try:
            v = float(costs.get(pid) or 0)
        except (TypeError, ValueError):
            return None
        return round(v, 2) if v > 0 else None

    wb = Workbook()
    # Excel пересчитывает книгу при открытии: подставленные нами значения —
    # для просмотрщиков, а живая правка чисел по точкам должна менять итог.
    wb.calculation.fullCalcOnLoad = True
    ws = wb.active
    ws.title = SHEET_MAIN
    ws.sheet_view.showGridLines = False        # рамки рисуем сами, сетка мешает

    white = Font(bold=True, size=11, color="FFFFFFFF")
    bold = Font(bold=True, size=11)
    head_fill = PatternFill("solid", fgColor="FF1F2A37")
    num_fill = PatternFill("solid", fgColor="FF000000")     # колонка «№»
    ask = PatternFill("solid", fgColor="FFFFF3CD")          # что правит магазин
    # Каждая вторая строка обесцвечена целиком: глаз ведёт линию через десяток
    # колонок и без полосы соскакивает на соседнюю.
    band = PatternFill("solid", fgColor="FFEEECE1")
    sum_fill = PatternFill("solid", fgColor="FFFFFF00")     # итоги
    warn_fill = PatternFill("solid", fgColor="FFFF0000")    # просьба к магазину
    price_fill = PatternFill("solid", fgColor="FFE8F1FB")   # цена — её не правят
    thin = Side(style="thin")
    med = Side(style="medium")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    mid = Alignment(horizontal="center", vertical="center")
    right = Alignment(horizontal="right", vertical="center")

    # Первая колонка пустая и широкая — поле, за которое лист приятно держать
    # глазами. Всё остальное начинается с B.
    N, I, PR, D0 = 2, 3, 4, 5                  # №, Item, Price, первая точка
    НОМЕР, _ = _nums()                         # постоянный номер позиции
    LAST = D0 + len(dist) - 1                  # последняя точка
    TOT = LAST + 1                             # Total
    AMT = TOT + 1                              # Amount
    PL, TL, AL = get_column_letter(PR), get_column_letter(TOT), get_column_letter(AMT)

    ws.cell(row=1, column=N, value=title)
    ws.cell(row=1, column=N).font = Font(bold=True, size=16)
    ws.cell(row=1, column=N).border = Border(bottom=thin)
    ws.merge_cells(start_row=1, start_column=N, end_row=1, end_column=I)
    ws.row_dimensions[1].height = 21.6

    ws.cell(row=2, column=N,
            value="Please correct the quantities you can supply and send the file back. "
                  "Price is our purchase price per bottle / per case of 24. "
                  "Total and Amount add up by themselves. "
                  # По номеру мы раскладываем ответ обратно: стёрли или
                  # переставили — строка не найдётся.
                  "Do not change the No. and Price columns.")
    ws.merge_cells(start_row=2, start_column=N, end_row=2, end_column=AMT)
    for col in range(N, AMT + 1):
        c = ws.cell(row=2, column=col)
        c.fill = warn_fill; c.font = Font(bold=True, size=12)
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = Border(left=med, right=med, top=med, bottom=med)
    ws.row_dimensions[2].height = 40

    head = [NUM_COL, ITEM_COL, PRICE_COL] + \
           [f"{OFFICE_CODES.get(o,'')} {DIST_EN.get(o, OFFICE_NAMES.get(o,o))}" for o in dist] + \
           [TOTAL_COL, AMOUNT_COL]
    for k, title in enumerate(head):
        c = ws.cell(row=3, column=N + k, value=title)
        c.alignment = mid; c.border = box
        if N + k == N:             c.fill = num_fill;  c.font = white
        elif N + k in (TOT, AMT):  c.fill = sum_fill;  c.font = bold
        else:                      c.fill = head_fill; c.font = white
    ws.row_dimensions[3].height = 15

    first = 4
    calc = {}                      # ссылка ячейки → посчитанный итог
    d_units = [0] * len(dist)
    d_money = [0.0] * len(dist)
    money = 0.0
    for n, r in enumerate(rows, 1):
        i = first + n - 1
        # Номер — постоянный за позицией, а не порядковый по файлу: не берём
        # Absolut — заявка начинается с шестого номера, и магазин по нему
        # находит строку у себя в листе (владелец, 27 сен 2026).
        ws.cell(row=i, column=N, value=НОМЕР.get(r["id"], 0)).alignment = mid
        nm = ws.cell(row=i, column=I, value=r["name"])
        nm.font = bold
        nm.alignment = Alignment(horizontal="left", vertical="center")
        stripe = (n % 2 == 0)          # полоса через строку — вести взгляд вдоль
        price = price_of(r["id"])
        pc = ws.cell(row=i, column=PR, value=price)
        pc.number_format = MONEY; pc.alignment = right; pc.font = bold
        pc.fill = band if stripe else price_fill
        for k, o in enumerate(dist):
            # Ноль не пишем вовсе: на листе из ста двадцати строк колонка нулей
            # мешает увидеть те несколько чисел, ради которых заявку и читают.
            need = (r["cells"].get(o) or {}).get("need", 0) or None
            c = ws.cell(row=i, column=D0 + k, value=need)
            c.fill = band if stripe else ask
            c.alignment = mid; c.number_format = ZERO_BLANK
            d_units[k] += need or 0
            if price and need:
                d_money[k] += price * need
        # Итог строки считает сам файл: магазин правит числа по точкам, и
        # переписанная руками сумма разошлась бы с ними на первой же правке.
        rng = f"{get_column_letter(D0)}{i}:{get_column_letter(LAST)}{i}"
        t = ws.cell(row=i, column=TOT, value=f'=IF(SUM({rng})=0,"",SUM({rng}))')
        calc[f"{TL}{i}"] = r["need_total"] or ""
        t.fill = band if stripe else sum_fill
        t.font = bold
        t.alignment = mid; t.number_format = ZERO_BLANK
        a = ws.cell(row=i, column=AMT, value=f'=IF(OR({PL}{i}="",N({TL}{i})=0),"",{PL}{i}*{TL}{i})')
        amt = round(price * r["need_total"], 2) if (price and r["need_total"]) else ""
        calc[f"{AL}{i}"] = amt
        money += amt or 0
        a.fill = band if stripe else sum_fill
        a.font = bold; a.alignment = right; a.number_format = MONEY
        for col in range(N, AMT + 1):
            c = ws.cell(row=i, column=col)
            c.border = box
            if stripe and col < PR:
                c.fill = band
        ws.row_dimensions[i].height = 17.4

    last = first + len(rows) - 1

    def total_row(i, label, fmt, cells, big):
        """Итоговая строка: подпись под №…Price, числа под районами, итог —
        растянут на Total и Amount."""
        ws.cell(row=i, column=N, value=label)
        ws.merge_cells(start_row=i, start_column=N, end_row=i, end_column=PR)
        for col in range(N, AMT + 1):
            c = ws.cell(row=i, column=col)
            c.fill = sum_fill; c.font = bold; c.border = box; c.alignment = mid
        for k, (f, v) in enumerate(cells):
            c = ws.cell(row=i, column=D0 + k, value=f)
            c.number_format = fmt
            calc[f"{get_column_letter(D0 + k)}{i}"] = v
        f, v = big
        c = ws.cell(row=i, column=TOT, value=f)
        c.number_format = fmt; c.font = Font(bold=True, size=12)
        calc[f"{TL}{i}"] = v
        ws.merge_cells(start_row=i, start_column=TOT, end_row=i, end_column=AMT)
        ws.row_dimensions[i].height = 20

    # Количества — одной строкой; суммы по районам — ровно под ними: сколько
    # стоит каждый из пяти чеков и вся закупка.
    i = last + 1
    col_of = lambda k: get_column_letter(D0 + k)
    total_row(i, "TOTAL", ZERO_BLANK,
              [(f'=IF(SUM({col_of(k)}{first}:{col_of(k)}{last})=0,"",SUM({col_of(k)}{first}:{col_of(k)}{last}))',
                d_units[k] or "") for k in range(len(dist))],
              (f'=IF(SUM({TL}{first}:{TL}{last})=0,"",SUM({TL}{first}:{TL}{last}))',
               sum(r["need_total"] for r in rows) or ""))
    total_row(i + 1, "AMOUNT, AED", MONEY,
              [(f"=SUMPRODUCT(${PL}${first}:${PL}${last},{col_of(k)}{first}:{col_of(k)}{last})",
                round(d_money[k], 2) or "") for k in range(len(dist))],
              (f"=SUM({AL}{first}:{AL}{last})", round(money, 2) or ""))

    _tail(ws, i + 1, N)

    ws.column_dimensions["A"].width = 29.55                 # пустое поле слева
    ws.column_dimensions[get_column_letter(N)].width = 7.11
    ws.column_dimensions[get_column_letter(I)].width = 40
    ws.column_dimensions[PL].width = 13
    for col in range(D0, LAST + 1):
        ws.column_dimensions[get_column_letter(col)].width = 15
    ws.column_dimensions[TL].width = 12
    ws.column_dimensions[AL].width = 16
    # Держим на виду номер, код, название и цену: магазин листает вправо по
    # точкам и без этого перестаёт понимать, в какой он строке.
    ws.freeze_panes = f"{get_column_letter(D0)}{first}"

    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    raw = _with_cached_values(buf.read(), calc)
    return raw, {"money": money, "no_price": sum(1 for r in rows if not price_of(r["id"]))}


def _tail(ws, last_row: int, col: int):
    """Пустые строки под итогом, чтобы он не упирался в край экрана.

    Строку в файле создаёт ячейка, а не высота: пустое значение openpyxl не
    записывает вовсе, и строгий просмотрщик считает строку несуществующей —
    рисует лист ровно до итога. Пустая строка «» даёт настоящую ячейку без
    единого символа внутри: и строка есть, и в ней ничего нет."""
    for r in range(last_row + 1, last_row + 1 + TAIL_ROWS):
        ws.cell(row=r, column=col, value="")
        ws.row_dimensions[r].height = 17.4


def _num(v):
    """Число из ячейки. Магазин пишет «12 шт», «12,0» и просто 12."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).replace(",", ".").strip()
    if s.startswith("="):          # формула, которую Excel не пересчитал
        return None
    digits = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    if not digits:
        return None
    try:
        return int(float(digits))
    except ValueError:
        return None


def _name_key(s) -> str:
    """Название для сравнения: без регистра, пробелов и знаков. «Absolut 1 Ltr.»
    и «absolut 1ltr» — одна и та же бутылка."""
    return "".join(ch for ch in str(s or "").lower().replace("ё", "е") if ch.isalnum())


def _name_index(cat: dict) -> dict:
    out = {}
    for pid, p in cat.items():
        k = _name_key(p.get("name"))
        if k:
            out.setdefault(k, pid)
    # Свои названия магазина для наших позиций (config_store_names). Имя из
    # каталога главнее: если оно совпало с чьим-то прозвищем, верим каталогу.
    try:
        from config_store_names import STORE_NAMES
        for name, pid in STORE_NAMES.items():
            if pid in cat and _name_key(name):
                out.setdefault(_name_key(name), pid)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] названия магазина не прочитаны: {e}")
    return out


def _cell_price(v):
    """Цена из ячейки: 65, «65,5», «AED 65». Формула или пусто — None."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(",", ".").strip()
    if s.startswith("="):
        return None
    digits = "".join(ch for ch in s if ch.isdigit() or ch == ".")
    try:
        return float(digits) if digits else None
    except ValueError:
        return None


def _header_row(ws) -> tuple:
    """(номер строки заголовков, {заголовок: колонка}) — по слову «№» или «Code»,
    а не по номеру строки: магазин мог вставить сверху свою шапку."""
    for row in ws.iter_rows(min_row=1, max_row=15):
        vals = {str(c.value).strip(): c.column for c in row if c.value}
        if NUM_COL in vals or CODE_COL in vals:
            return row[0].row, vals
    return None, {}


def _file_prices(ws, hdr_row: int, cols: dict, cat: dict) -> dict:
    """{позиция: цена} — что магазин написал в колонке «Price, AED». Строку
    узнаём так же, как количества: по коду (старые файлы), названию, номеру."""
    col = cols.get(PRICE_COL)
    if not col or not hdr_row:
        return {}
    _, по_номеру = _nums()
    по_имени = _name_index(cat)
    код_кол, ном_кол, имя_кол = cols.get(CODE_COL), cols.get(NUM_COL), cols.get(ITEM_COL)
    итоги = ("TOTAL", "AMOUNT")
    out = {}
    for row in ws.iter_rows(min_row=hdr_row + 1):
        pid = None
        if код_кол:
            v = row[код_кол - 1].value
            if v and str(v).strip() in cat:
                pid = str(v).strip()
        if not pid:
            номер = row[ном_кол - 1].value if ном_кол else None
            имя = str((row[имя_кол - 1].value if имя_кол else "") or "").strip()
            if str(номер or "").strip().upper().startswith(итоги) or имя.upper().startswith(итоги):
                continue
            pid, _ = match_row(номер, имя, cat, по_номеру, по_имени)
        if not pid or pid in out:
            continue
        price = _cell_price(row[col - 1].value)
        if price and price > 0:
            out[pid] = round(price, 2)
    return out


def _fmt_price(v) -> str:
    if v is None:
        return "—"
    v = float(v)
    return str(int(v)) if v.is_integer() else f"{v:.2f}"


async def _prices_tell(changes: list, sid: str) -> None:
    """Разницы цен — в предложения прайса и владельцам в бот. Принять или
    оставить — в STAR: Учёт → Закупка → Прайс."""
    if not changes:
        return
    import stock_value
    await stock_value.price_proposals_add(changes, sid)
    try:
        from owner_routes import notify_owners_force
        lines = [f"{_md(c['name'])}: {_fmt_price(c.get('ours'))} → {_fmt_price(c['theirs'])}"
                 for c in changes[:12]]
        more = f"\n… и ещё {len(changes) - 12}" if len(changes) > 12 else ""
        n = len(changes)
        text = (f"💰 *Магазин прислал другие цены — {n} {_plural(n, 'позиция', 'позиции', 'позиций')}*\n"
                + "\n".join(lines) + more
                + "\n\nПринять или оставить: STAR → Учёт → Закупка → Прайс")
        await notify_owners_force("supply.prices", text)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] владельцам о ценах не сказали: {e}")


def match_row(num, name, cat: dict, by_num: dict, names: dict | None = None) -> tuple:
    """Чья это строка в ответе магазина: (позиция | None, как узнали).

    НАЗВАНИЕ ГЛАВНЕЕ НОМЕРА. Номер — место в обходе полок, и он у позиции
    постоянный, но магазин, убрав строки, перенумеровывает остаток 1…N
    (29 сен 2026: из 60 строк такого файла 51 легла бы не на тот товар —
    «№ 10 Corona» читалась как Amstel). Название он не трогает: это то, что
    человек там читает глазами. Поэтому:

      1. название совпало с каталогом — это она, какой бы ни стоял номер;
      2. название чуть другое (опечатка, сокращение) — ближайшее в каталоге,
         если оно близко и второе по близости заметно дальше;
      3. названия нет — верим номеру;
      4. название есть, в каталоге такого нет — номеру верим, только если имя
         под этим номером на него похоже; иначе строка чужая: магазин вписал
         своё, и подставлять вместо этого товар по номеру нельзя.

    Как узнали: name | fuzzy | num | None (чужая)."""
    import difflib
    names = names if names is not None else _name_index(cat)
    key = _name_key(name)
    n = _num(num)
    по_номеру = by_num.get(n) if n else None
    if key:
        pid = names.get(key)
        if pid:
            return pid, "name"
        близкие = difflib.get_close_matches(key, list(names), n=2, cutoff=0.86)
        if близкие:
            r1 = difflib.SequenceMatcher(None, key, близкие[0]).ratio()
            r2 = (difflib.SequenceMatcher(None, key, близкие[1]).ratio()
                  if len(близкие) > 1 else 0.0)
            # «0.75» и «0.7» одной марки отличаются одной цифрой — такие пары
            # близки друг к другу, и угадывать между ними нельзя.
            if r1 - r2 >= 0.04 or names[близкие[0]] == по_номеру:
                return names[близкие[0]], "fuzzy"
        if по_номеру:
            своё = _name_key((cat.get(по_номеру) or {}).get("name"))
            if difflib.SequenceMatcher(None, key, своё).ratio() >= 0.72:
                return по_номеру, "num"
        return None, None
    return (по_номеру, "num") if по_номеру else (None, None)


def _district_cols(cols: dict) -> dict:
    """Колонки точек по заголовкам: «B2 Business Bay» → офис.

    По коду, а не по названию: код мы ставим сами и он короткий, а название
    магазин может перевести или сократить."""
    out = {}
    for title, col in cols.items():
        head = str(title).strip()
        for oid in OFFICE_IDS:
            code = OFFICE_CODES.get(oid, "")
            if code and (head == code or head.startswith(code + " ")):
                out[oid] = col
                break
    return out


@require_owner
async def handle_import(request):
    """Ответ магазина: читаем файл и получаем поставку.

    Количество берём суммой по точкам, а не из Total: Total — формула, и если
    магазин правил файл в Google Sheets или в редакторе попроще, в ячейке
    приедет либо старое значение, либо сам текст формулы.

    Строка с нулями — это либо отказ, либо позиция, которую мы и не просили.
    Различаем по снимку заявки: без него пришлось бы либо терять отказы, либо
    записывать в них весь каталог."""
    from openpyxl import load_workbook

    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
        return web.json_response({"error": "file_required"}, status=400, headers=CORS_HEADERS)
    raw = await field.read(decode=False)
    if not raw:
        return web.json_response({"error": "empty_file"}, status=400, headers=CORS_HEADERS)

    try:
        wb = load_workbook(io.BytesIO(raw), data_only=True)
    except Exception as e:
        return web.json_response({"error": "not_xlsx", "detail": str(e)[:120]},
                                 status=400, headers=CORS_HEADERS)
    ws = wb[SHEET_MAIN] if SHEET_MAIN in wb.sheetnames else wb.worksheets[0]

    # Ищем строку заголовков, а не полагаемся на номер строки: магазин мог
    # вставить сверху свою шапку с логотипом, и жёсткая «третья строка»
    # развалилась бы.
    #
    # Годится и «№» (новые файлы), и «Code» (отправленные до 27 сен 2026):
    # заявка живёт у магазина сутками, и та, что ушла вчера в старом виде,
    # обязана вернуться и прочитаться.
    hdr_row, cols = None, {}
    for row in ws.iter_rows(min_row=1, max_row=15):
        vals = {str(c.value).strip(): c.column for c in row if c.value}
        if NUM_COL in vals or CODE_COL in vals:
            hdr_row, cols = row[0].row, vals
            break
    if not hdr_row:
        return web.json_response({"error": "no_key_column", "need": NUM_COL},
                                 status=400, headers=CORS_HEADERS)

    dcols = _district_cols(cols)
    if not dcols:
        return web.json_response({"error": "no_district_columns"},
                                 status=400, headers=CORS_HEADERS)

    # Снимок заявки — последний высланный файл: по нему считается, чего
    # магазин не дал, и он же говорит, на какую заявку пришёл ответ.
    #
    # День поставки — ДЕНЬ ЗАКУПКИ этой заявки (answer_day), а не учётные
    # сутки момента загрузки. Сперва поставка ложилась в день смены, в которую
    # собирали заявку, и чек-лист её не находил — 29 сен 2026 перешли на день
    # загрузки (владелец: «если мы загружаем ответ магазина — это заявка
    # сегодняшняя»). Но ответ грузят и до 10:00, когда учётные сутки — ещё
    # вчерашние: 3 ноя 2026 в 09:14 поставка легла на 2 ноября, а её ответ —
    # правками на заявку 1 ноября. Владелец, 4 ноя 2026: «отработали заявку
    # 3 числа, значит и пиши её 3-м числом».
    asked_map, asked_full, snap = {}, {}, {}
    # Ответ на СВОБОДНУЮ заявку Барракуде (?sid=, владелец, 8 ноя 2026):
    # просили — её собственный состав (ask_by — снимок на момент первого
    # ответа, до него — текущие строки), не снимок заявки дня; поставка — она
    # же, wait → open. Дата — календарный день по Дубаю: отработали сегодня —
    # сегодняшним числом (то же, что answer_day для основной, без дня закупки).
    free_sid = str((getattr(request, "query", None) or {}).get("sid") or "").strip()[:40]
    free_sup, free_ask, order_day = None, {}, ""
    if free_sid:
        free_sup, no = await _free_for(free_sid, ("wait", "open"))
        if no:
            return no
        free_ask = free_sup.get("ask_by") or {it["id"]: dict(it.get("by_district") or {})
                                              for it in free_sup.get("items") or []}
        asked_full = {pid: {o: _qn(n) for o, n in (by or {}).items() if float(n or 0) > 0}
                      for pid, by in free_ask.items()}
        asked_map = {pid: _qn(sum(by.values())) for pid, by in asked_full.items() if by}
        day = _now_dubai().strftime("%Y-%m-%d")
    else:
        try:
            snap = await db.zayavka_last_full()
            asked_map = snap.get("asked") or {}
            asked_full = snap.get("by") or {}
        except Exception as e:
            log.warning(f"[supply] снимок заявки не прочитан: {e}")
        day, order_day = await answer_day(snap)

    cat = _catalog_by_id()
    _, ПО_НОМЕРУ = _nums()
    # Строку узнаём по названию, номер — запас (см. match_row); у старых
    # файлов — по коду.
    ПО_ИМЕНИ = _name_index(cat)
    перенумеровано = [0]                # строк, где номер показывал на другой товар
    код_кол = cols.get(CODE_COL)
    ном_кол = cols.get(NUM_COL)
    имя_кол = cols.get(ITEM_COL)

    # Строки итогов — не товар: у них в первой колонке слово, а не номер.
    ИТОГИ = ("TOTAL", "AMOUNT")

    def _pid_of(row):
        """(позиция, метка). Позиция — по коду (старые файлы), названию или
        номеру. Ключ в строке есть, а позиции нет — отдаём метку: такая
        строка идёт в «чужие», а не пропадает молча. Ключа нет вовсе —
        и метки нет, строку пропускаем."""
        if код_кол:
            v = row[код_кол - 1].value
            if v and str(v).strip():
                s = str(v).strip()
                return (s, None) if s in cat else (None, s)
        номер = row[ном_кол - 1].value if ном_кол else None
        if str(номер or "").strip().upper().startswith(ИТОГИ):
            return None, None
        имя = str((row[имя_кол - 1].value if имя_кол else "") or "").strip()
        if имя.upper().startswith(ИТОГИ):
            return None, None
        pid, как = match_row(номер, имя, cat, ПО_НОМЕРУ, ПО_ИМЕНИ)
        n = _num(номер)
        if pid:
            if n and ПО_НОМЕРУ.get(n) != pid:
                перенумеровано[0] += 1
            return pid, None
        return None, (имя or (f"№ {n}" if n else None))

    # Разница считается здесь и один раз. Считать её потом, на экране, значит
    # пересчитывать при каждом открытии по снимку заявки, который к тому
    # времени уже сменится следующим днём.
    items, unknown, dropped, short, extra = [], [], [], [], []
    видели = set()                       # какие позиции встретились в ответе
    for row in ws.iter_rows(min_row=hdr_row + 1):
        pid, метка = _pid_of(row)
        if not pid:
            # Ключ в строке был, а позиции такой нет — магазин дописал своё.
            # Молча терять такую строку нельзя: владелец должен увидеть.
            if метка:
                unknown.append(метка)
            continue
        if pid in видели:
            # Одна позиция двумя строками — вторую не складываем и не теряем:
            # что из двух верно, решает человек.
            unknown.append(f"повтор: {(cat.get(pid) or {}).get('name') or pid}")
            continue
        видели.add(pid)
        p = cat.get(pid)
        if not p:
            unknown.append(pid); continue
        by_district = {}
        for oid, col in dcols.items():
            n = _num(row[col - 1].value) or 0
            if n > 0:
                by_district[oid] = n
        qty = sum(by_district.values())
        asked = int(asked_map.get(pid) or 0)
        asked_by = {k: int(v) for k, v in (asked_full.get(pid) or {}).items()}
        name = p.get("name", "")
        if qty <= 0:
            # Отказом считаем только то, что правда просили: иначе в отказы
            # попал бы весь каталог, и водитель не нашёл бы в нём смысла.
            if asked:
                dropped.append({"id": pid, "name": name, "asked": asked,
                                "by_district": asked_by})
            continue
        if not asked:
            # Магазин дописал позицию, которую мы не просили. Это не ошибка —
            # так он предлагает то, что у него есть. Но это незапланированные
            # деньги, и увидеть их надо отдельно, а не в общем списке.
            extra.append({"id": pid, "name": name, "qty": qty,
                          "by_district": dict(by_district)})
        elif qty < asked:
            gap_by = {o: max(0, int(v) - int(by_district.get(o) or 0))
                      for o, v in asked_by.items()}
            short.append({"id": pid, "name": name, "asked": asked, "qty": qty,
                          "gap": asked - qty,
                          "by_district": {o: g for o, g in gap_by.items() if g}})
        items.append({"id": pid, "name": name,
                      "asked": asked, "qty": qty, "scanned": 0,
                      "by_district": by_district,
                      # Принято по районам считается отдельно от подтверждённого:
                      # районы забирают разные люди в разное время.
                      "got": {o: 0 for o in by_district}})

    # Строка, которой в ответе нет ВОВСЕ, — такой же отказ, как строка с нулём.
    # Раньше она проваливалась мимо всего: магазин удалял её из файла, и
    # позиция исчезала молча — недобор показывал ноль там, где не дали 180
    # единиц (владелец, 25 сен 2026: «почему магазин дал 511, а просили 691»).
    # Разбор 25.09: 17 таких строк, 691 − 180 = 511, сходилось до единицы, а в
    # «отказах» стоял ноль, и в докупку на другую базу они не попадали.
    for pid, n in asked_map.items():
        n = int(n or 0)
        if n <= 0 or pid in видели:
            continue
        p = cat.get(pid) or {}
        dropped.append({"id": pid, "name": p.get("name", ""), "asked": n,
                        "by_district": {k: int(v) for k, v in (asked_full.get(pid) or {}).items()},
                        # Отличаем от честного нуля: магазин не отказал, он
                        # просто не прислал строку. Спросить с него — разное.
                        "missing": True})

    # Цены магазина из того же файла — сверка с нашими закупочными (владелец,
    # 24 окт 2026: «магазин прислал заявку со скорректированной ценой —
    # программа должна это увидеть»). Считаем до отказа «ничего не дал»:
    # цены он мог поправить и в пустом ответе.
    price_changes = []
    try:
        import stock_value
        price_changes = await stock_value.price_changes(_file_prices(ws, hdr_row, cols, cat))
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] цены из файла не прочитаны: {e}")
    if not items:
        if price_changes:
            await _prices_tell(price_changes, "")
        return web.json_response({"error": "nothing_confirmed", "dropped": len(dropped),
                                  "price_changes": price_changes},
                                 status=400, headers=CORS_HEADERS)

    now = datetime.now(timezone.utc)
    sid = "S" + now.strftime("%y%m%d-%H%M%S")
    # Задача на район появляется сразу и пустой: водитель должен увидеть её в
    # своём приложении в ту же секунду, а не после того, как кто-то нажмёт
    # «отправить водителям». Лишний шаг здесь — это забытый шаг.
    tasks = {}
    for it in items:
        for oid, n in it["by_district"].items():
            t = tasks.setdefault(oid, {"qty": 0, "positions": 0, "scanned": 0,
                                       "driver": "", "driver_id": 0,
                                       "claimed_at": None, "started_at": None,
                                       "done_at": None, "last_at": None,
                                       "undo": 0, "note": "", "gaps": [], "flags": []})
            t["qty"] += n; t["positions"] += 1
    doc = {"_id": sid, "at": now, "status": "open", "day": day,
           "by": request.get("owner_id") or 0,
           "items": items, "dropped": dropped, "short": short, "extra": extra,
           "unknown": unknown, "tasks": tasks, "price_changes": price_changes,
           "total_qty": sum(i["qty"] for i in items),
           "asked_qty": sum(int(v) for v in asked_map.values()),
           "gap_qty": sum(d["asked"] for d in dropped) + sum(s["gap"] for s in short)}
    # Повторная загрузка за тот же день ЗАМЕНЯЕТ поставку, а не заводит вторую
    # (владелец, 30 сен 2026). 29 сен файл залили трижды — у водителей стало по
    # три одинаковые задачи, а «ждёт на базе» показало 1506 вместо 502.
    # Заменяем на месте, под тем же номером: у водителя открыт экран этой
    # задачи, и кто взял район — остаётся при нём. Если по поставке уже что-то
    # приняли, заменять нельзя: принятое записано в неё, и новая заявка стёрла
    # бы его из строк, оставив в реестре.
    заменена, снятые = "", []
    было = free_sup if free_sup else await db.supply_main_open(day)
    if было:
        начато = sorted(OFFICE_CODES.get(o, o) for o, t in (было.get("tasks") or {}).items()
                        if t.get("noscan_at") or t.get("done_at") or int(t.get("scanned") or 0) > 0)
        if начато:
            return web.json_response({"error": "already_started", "supply_id": было["_id"],
                                      "districts": начато}, status=409, headers=CORS_HEADERS)
        старые = было.get("tasks") or {}
        for oid, t in tasks.items():
            st = старые.get(oid) or {}
            if st.get("cancelled_at"):
                continue                      # район отменяли отдельно — новый ответ его возвращает
            if st.get("driver"):
                t.update(driver=st["driver"], driver_id=st.get("driver_id") or 0,
                         claimed_at=st.get("claimed_at"))
            # Версия состава растёт: приложение водителя по ней узнаёт, что
            # заявку обновили, и показывает, что изменилось.
            t["erev"] = int(st.get("erev") or 0) + 1
        снятые = [(t["driver"], o) for o, t in старые.items()
                  if t.get("driver") and o not in tasks and not t.get("cancelled_at")]
        if free_sup:
            # Свободная заявка: документ тот же, что собрали (номер, автор,
            # когда выслан), ответ переписывает состав и открывает её
            # водителям; at — момент ответа, чтобы в списках и у водителей она
            # всплыла тогда, когда по ней есть что принимать. Повторная
            # загрузка — как у основной: заменяет, пока ничего не приняли.
            n_ans = int(было.get("answer_n") or 0) + 1
            doc = {**было, **doc, "_id": было["_id"], "status": "open", "at": now,
                   "by": было.get("by") or 0, "ask_by": free_ask,
                   "answer_at": было.get("answer_at") or now, "answer_n": n_ans,
                   "first_at": было.get("first_at") or было.get("created_at") or было.get("at"),
                   **({"replaced_at": now, "replaced_n": n_ans - 1} if n_ans > 1 else {})}
            if not await db.supply_replace_untouched(doc, list(старые), statuses=("wait", "open")):
                return web.json_response({"error": "already_started", "supply_id": было["_id"],
                                          "districts": []}, status=409, headers=CORS_HEADERS)
            sid = было["_id"]
            заменена = sid if n_ans > 1 else ""
        else:
            doc = {**doc, "_id": было["_id"], "replaced_at": now,
                   "replaced_n": int(было.get("replaced_n") or 0) + 1,
                   "first_at": было.get("first_at") or было.get("at")}
            if not await db.supply_replace_untouched(doc, list(старые)):
                return web.json_response({"error": "already_started", "supply_id": было["_id"],
                                          "districts": []}, status=409, headers=CORS_HEADERS)
            заменена = sid = было["_id"]
        # Черновик докупки прошлой версии — её недобор, а не нынешний: снимаем,
        # ниже соберётся новый. Подтверждённую докупку (её уже везут) не трогаем.
        try:
            for ch in (await db.supplies_children([sid])).get(sid) or []:
                if ch.get("status") == "draft":
                    await db.supply_set(ch.get("_id") or ch.get("supply_id"),
                                        {"status": "cancelled", "cancelled_at": now,
                                         "cancelled_by": "заменена новой загрузкой"},
                                        only_open=False)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] {sid}: прошлый черновик докупки не снят: {e}")
        try:
            import stock_routes
            stock_routes.base_drop()
        except Exception:                            # noqa: BLE001
            pass
        if снятые:
            await _cancel_tell(снятые, whole=False)
        if заменена:
            log.info(f"[supply] поставка {sid} заменена новой загрузкой (раз {doc['replaced_n']})")
        else:
            log.info(f"[supply] свободная заявка {sid}: ответ магазина загружен, открыта водителям")
    else:
        sid = await _save_new(doc, "S", now)
    # Ответ магазина ПИШЕТСЯ В ЗАЯВКУ этого дня (владелец, 29 сен 2026: «всё,
    # что я хотел — чтобы когда я загружал ответ магазина, он писал туда
    # правильные цифры, а после смены там появлялась новая заявка, которая
    # после ответа снова редактировалась согласно ответу»).
    #
    # Пишем правками (zayavka_edits) — тем же механизмом, которым владелец
    # правит заявку руками. Поэтому весь экран показывает одно число: и
    # «Закупаем», и районы, и общий список. Позиции, которых магазин не дал,
    # ставим в ноль: заявка показывает то, что РЕАЛЬНО покупаем.
    #
    # Правки живут днём. Смена кончилась — наступил новый день, правок там нет,
    # и заявка снова считается сама. Тот самый круг.
    # Заявка, которой отвечает магазин, лежит под днём закрытой смены
    # (order_day — документ снимка, см. answer_day), а поставка — под днём
    # закупки. Правки — в документ заявки, иначе они ложились на завтрашний
    # черновик (24 окт 2026) или на вчерашнюю заявку (3 ноя 2026).
    # У свободной заявки Барракуде заявки дня нет — правкам ложиться некуда.
    if not free_sup:
        try:
            await _answer_to_order(order_day, items, asked_full)
        except Exception as e:                           # noqa: BLE001
            log.error(f"[supply] ответ в заявку не записан: {e}")
    # Хронология заявки: ответ загружен (или загружен заново), кем, и на
    # какую заявку он лёг — по этому дню страница находит её шаги.
    await supply_log.add("answer_replaced" if заменена else "answer", sid, day=day,
                         who=str((getattr(request, "query", None) or {}).get("as") or "").strip()[:60] or "старший",
                         note=supply_log.answer_note(doc)
                         + (f" · раз {doc['replaced_n']}" if заменена and int(doc.get("replaced_n") or 0) > 1 else ""),
                         data=({"order_day": order_day} if order_day else None), at=now)
    # Цены магазина: что он написал в «Price, AED» против нашей закупочной.
    try:
        await _prices_tell(price_changes, sid)
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] цены из ответа не сверены: {e}")
    if перенумеровано[0]:
        log.info(f"[supply] поставка {sid}: магазин перенумеровал строки — "
                 f"{перенумеровано[0]} узнаны по названию")
    log.info(f"[supply] поставка {sid}: {len(items)} позиций, "
             f"{doc['total_qty']} бутылок, отказов {len(dropped)}, "
             f"урезано {len(short)}, сверх заказа {len(extra)}")
    # Заявку на другую базу из недобора программа больше не собирает сама
    # (владелец, 30 окт 2026: «не составляй прям автоматом заявку на других
    # базах»). С 25 сен черновик докупки заводился на каждую загрузку ответа,
    # и 29 окт повторная загрузка не того файла родила ложный черновик на 264
    # бутылки. Недобор остаётся у поставки (_shortfall), а заявку на другую
    # базу собирает старший на «Других базах»: по норме или по недобору любой
    # заявки из истории.
    # Свободная заявка основную не подменяет — задачи прошлой основной при ней.
    if not free_sup:
        try:
            await _stale_tell(sid)
        except Exception as e:                           # noqa: BLE001
            log.warning(f"[supply] о снятых прошлых задачах не сказали: {e}")
    return web.json_response({"ok": True, "supply_id": sid, "free_order": bool(free_sup),
                              "replaced": bool(заменена),
                              "items": len(items), "total_qty": doc["total_qty"],
                              "asked_qty": doc["asked_qty"], "gap_qty": doc["gap_qty"],
                              "dropped": dropped, "short": short, "extra": extra,
                              "unknown": unknown, "renumbered": перенумеровано[0],
                              "tasks": [{"district": o, "code": OFFICE_CODES.get(o, ""),
                                         "name": OFFICE_NAMES.get(o, o), **t}
                                        for o, t in tasks.items()]},
                             headers=CORS_HEADERS,
                             # у заменённой поставки в задачах живут даты — кто когда взял
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_free_open(request):
    """Свободная заявка Барракуде — водителям сразу, без ответа магазина
    (владелец, 10 дек 2026: «сделай так чтобы можно было не загружать ответ
    магазина, просто сразу создавалась заявка»).

    Тот же переход wait → open, что делает ответ магазина (handle_import
    ?sid=), только состав — собственный, как собрали: просили = дали, отказов
    и урезанного нет. Снимок «что просили» (ask_by) ложится здесь: ответ
    магазина, если его всё же загрузят потом, сверится с ним и заменит состав,
    пока ничего не приняли, — как у заявки, открытой ответом. Дата —
    календарный день по Дубаю, at — момент открытия: в списках и у водителей
    она всплывает тогда, когда по ней есть что принимать. Район, у которого
    состав выправили в ноль, задачи не получает. Файл магазину — по желанию,
    хоть до, хоть после."""
    try:
        body = await request.json()
    except Exception:                                # noqa: BLE001
        body = {}
    sid = str(body.get("sid") or request.query.get("sid") or "").strip()[:40]
    sup, no = await _free_for(sid, ("wait",))
    if no:
        return no
    now = datetime.now(timezone.utc)
    who = _owner_name(request, body)
    cat = _catalog_by_id()
    ask, items, tasks = {}, [], {}
    for it in sup.get("items") or []:
        pid = str(it.get("id") or "")
        by = {o: _qn(n) for o, n in (it.get("by_district") or {}).items()
              if o in OFFICE_IDS and float(n or 0) > 0}
        if not pid or not by:
            continue
        ask[pid] = dict(by)
        qty = _qn(sum(by.values()))
        items.append({"id": pid, "name": it.get("name") or (cat.get(pid) or {}).get("name", ""),
                      "asked": qty, "qty": qty, "scanned": 0,
                      "by_district": dict(by), "got": {o: 0 for o in by}})
        for oid, n in by.items():
            t = tasks.setdefault(oid, {"qty": 0, "positions": 0, "scanned": 0,
                                       "driver": "", "driver_id": 0,
                                       "claimed_at": None, "started_at": None,
                                       "done_at": None, "last_at": None,
                                       "undo": 0, "note": "", "gaps": [], "flags": []})
            t["qty"] = _qn(t["qty"] + n)
            t["positions"] += 1
    if not items:
        return web.json_response({"error": "nothing"}, status=400, headers=CORS_HEADERS)
    старые = sup.get("tasks") or {}
    for oid, t in tasks.items():
        st = старые.get(oid) or {}
        if st.get("driver"):
            t.update(driver=st["driver"], driver_id=st.get("driver_id") or 0,
                     claimed_at=st.get("claimed_at"))
        t["erev"] = int(st.get("erev") or 0) + 1
    doc = {**sup, "status": "open", "at": now, "day": _now_dubai().strftime("%Y-%m-%d"),
           "items": items, "dropped": [], "short": [], "extra": [], "unknown": [],
           "tasks": tasks, "price_changes": [],
           "total_qty": _qn(sum(i["qty"] for i in items)),
           "asked_qty": _qn(sum(i["qty"] for i in items)), "gap_qty": 0,
           "ask_by": ask,
           "first_at": sup.get("first_at") or sup.get("created_at") or sup.get("at"),
           "opened_at": now, "opened_by": who}
    if not await db.supply_replace_untouched(doc, list(старые), statuses=("wait",)):
        # Между чтением и записью её уже открыли (ответом или этой же кнопкой
        # с другого телефона) или отменили — честный статус в ответе.
        cur = await db.supply_get(sid) or {}
        return web.json_response({"error": "free_status", "status": cur.get("status") or ""},
                                 status=409, headers=CORS_HEADERS)
    try:
        import stock_routes
        stock_routes.base_drop()
    except Exception:                                # noqa: BLE001
        pass
    await supply_log.add("free_opened", sid, who=who, at=now, note=supply_log.what_note(doc))
    log.info(f"[supply] свободная заявка {sid}: {who} открыл без ответа магазина — "
             f"{len(items)} позиций, {doc['total_qty']} бутылок, районов {len(tasks)}")
    return web.json_response({"ok": True, "supply_id": sid, "free_order": True,
                              "items": len(items), "total_qty": doc["total_qty"],
                              "tasks": [{"district": o, "code": OFFICE_CODES.get(o, ""),
                                         "name": OFFICE_NAMES.get(o, o), **t}
                                        for o, t in tasks.items()]},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


async def _stale_tell(new_sid: str) -> list:
    """Пришла новая заявка — задачи прошлой, которые взяли и не начали,
    снимаем с водителей и говорим им об этом.

    Такая задача из приложения пропадает (tasks_for_driver показывает прошлую
    заявку, только если по ней что-то принято), и раньше пропадала молча:
    человек взял район, утром открыл приложение — района нет (найдено
    разбором 29 сен 2026). Сама задача остаётся открытой: товар по ней может
    ждать на базе, и заявка это учитывает (pending_qty). Возвращает, кому
    сказали: [(водитель, район)]."""
    сняты = []
    for sup in await db.supplies_with_open_tasks(limit=12):
        if sup.get("_id") == new_sid or (sup.get("kind") or "main") == "extra":
            continue
        for oid, t in (sup.get("tasks") or {}).items():
            if (not t.get("driver") or t.get("done_at") or t.get("cancelled_at")
                    or t.get("noscan_at") or int(t.get("scanned") or 0) > 0):
                continue
            if await db.supply_task_release(sup["_id"], oid, t["driver"], untouched=True):
                сняты.append((t["driver"], oid))
    if not сняты:
        return []
    import pay_notify as _pn
    by: dict = {}
    for name, oid in сняты:
        by.setdefault(name, []).append(f"{OFFICE_CODES.get(oid, '')} {OFFICE_NAMES.get(oid, oid)}".strip())
    for name, where in by.items():
        try:
            await _pn.tell_safe(name, "📦 Пришла новая заявка. Прошлая приёмка "
                                      f"({', '.join(where)}) с вас снята — её заменила новая. "
                                      "Откройте «Товар» в приложении.", parse_mode=None)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] {name}: о снятой задаче не ушло: {e}")
    log.info(f"[supply] новая заявка {new_sid}: сняты неначатые задачи — "
             + ", ".join(f"{n} {o}" for n, o in сняты))
    return сняты


def _task_units_got(sup: dict, oid: str):
    """Сколько единиц уже принято по району: коды строк → единицы позиций."""
    return _qn(sum(float((it.get("got") or {}).get(oid) or 0) for it in sup.get("items") or []))


def _task_units_need(sup: dict, oid: str, task: dict):
    """Сколько единиц надо принять по району — план минус подтверждённый
    недовоз; хаб пишет «сканируют · 70 из 71» у принятого без сканирования."""
    return _qn(sum(_need_eff(it, oid, task or {}) for it in sup.get("items") or []))


@require_owner
async def handle_list(request):
    """Поставки: что в работе и что уже забрали.

    Экран заявки спрашивает этот список на каждом открытии и берёт из него
    только шапку пути. Возвращать вместе с ней по сотне строк товара на каждую
    из тридцати поставок — это мегабайты ради шести чисел, поэтому список
    короткий. Кому нужны сами строки, тот открывает поставку.

    Задачи остаются: по ним считается, кто поехал и сколько уже принято, — а
    это и есть то, ради чего в список смотрят."""
    # Обычно список короткий, но «Заявка по недобору Барракуды» на «Других
    # базах» выбирает из любой заявки за всю историю (владелец, 30 окт 2026)
    # — ей отдаём до трёхсот.
    try:
        limit = max(1, min(300, int(request.query.get("limit") or 30)))
    except (TypeError, ValueError):
        limit = 30
    rows = await db.supply_list(limit=limit)
    await _costs_refresh()               # деньги в списке — закупочные
    try:
        kids = await db.supplies_children([r.get("supply_id") for r in rows])
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[supply] дочерние заявки не прочитаны: {e}")
        kids = {}
    out = []
    for r in rows:
        brief = _sup_brief(r)
        # Осталось докупить: недобор минус то, что уже ушло в заявки на другие
        # базы. Хаб и список баз показывают это число у каждой заявки.
        short = _cover(_shortfall(r), kids.get(r.get("supply_id")) or [])
        brief["short_qty"] = int(short.get("qty") or 0)
        brief["short_left"] = int(short.get("qty_left") or 0)
        brief["children"] = [{"base": k["base"], "status": k["status"], "qty": k["qty"]}
                             for k in short.get("children") or []]
        # Задачи нужны шапке пути на «Закупе»: она считает по ним принятое и
        # незанятые районы. Оставляем их, но без списков товара внутри.
        brief["tasks"] = {o: {"driver": t.get("driver", ""),
                              "scanned": int(t.get("scanned") or 0),
                              # Принято в единицах склада (пиво коробками) — для
                              # процента на пути «Заявка → Магазин дал → Приняли».
                              "got_units": _task_units_got(r, o),
                              "need_units": _task_units_need(r, o, t),
                              "qty": int(t.get("qty") or 0),
                              "done_at": str(t.get("done_at") or ""),
                              "noscan_at": str(t.get("noscan_at") or ""),
                              "noscan_by": t.get("noscan_by") or "",
                              "noscan_photo": bool(t.get("noscan_photo")),
                              "cancelled_at": str(t.get("cancelled_at") or "")}
                          for o, t in (r.get("tasks") or {}).items()}
        out.append(brief)
    # Новые цены магазина ждут решения — панель учёта и вход в закупку мигают
    # этим числом (владелец, 26 окт 2026: «новые цены — просто мигать кнопка в
    # закупке и алерт в бот»); сам алерт уходит при загрузке ответа.
    try:
        import stock_value
        proposals = len(await stock_value.price_proposals_pending())
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[supply] предложения цен не прочитаны: {e}")
        proposals = 0
    return web.json_response({"supplies": out, "proposals": proposals}, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ════════════════════════════════════════════════════════════════════════════
#  ПРИЁМКА
# ════════════════════════════════════════════════════════════════════════════
# Поставку забирают по районам: у каждого своя машина и свой водитель. Задача =
# «поставка × район», её берут, по ней сканируют, её закрывают.
#
# Что здесь на самом деле защищается
# ----------------------------------
# Приём — единственное место, где остаток растёт со слов человека. Всё
# остальное в системе считается от заказов, а тут водитель says «привёз 23» — и
# склад ему верит. Поэтому:
#
#   • верит не словам, а кодам. Одна бутылка = один код = одна запись, второй
#     раз тот же код не вставить (он _id в реестре);
#   • строка задачи закрывается ровно на подтверждённом количестве. 24-ю
#     бутылку по строке из 23 принять нельзя — не «не нужно», а физически;
#   • недобор — обычный, дешёвый и честный путь. Если сказать «магазин дал 19
#     из 23» проще, чем отсканировать четыре лишних кода, то накрутка теряет
#     смысл. Это главная защита, остальные — вспомогательные;
#   • всё, что нельзя запретить, записывается и показывается старшему: темп
#     сканирования, отмены, коды непохожей формы, окно приёмки.
#
# Чего здесь нет и не будет: координат водителя. Ни при старте, ни при скане.
# Приёмку это не проверяет, а историю передвижений человека создаёт навсегда.

# Быстрее этого бутылки из коробки не достают: рука не успевает. Отдельный
# быстрый скан — случайность (две бутылки рядом), пять и больше — лист кодов.
FAST_MS = 1200
FAST_LIMIT = 5

# Убрать бутылку из приёмки можно любую, пока район не закрыт (владелец,
# 21 сен 2026: «камера цепляет бутылки, которые не надо было вносить, а
# удалить её и сканировать правильную во время сканирования возможности нет»).
# Раньше — только последнюю, полторы минуты и трижды за приёмку: камера ловила
# соседнюю бутылку, строка закрывалась, лента обнулялась на следующей позиции,
# и ошибку было уже не достать. Лазейки это не открывает: убрать бутылку — то
# же самое, что её не сканировать, недобор остаётся недобором с причиной для
# старшего, а каждое «убрано» записано в задачу и попадает в итог приёмки.
# Если убирают много, старшему приходит отдельный сигнал.
UNDO_ALERT = 3


def _sig(code: str) -> str:
    """Форма кода: длина и набор классов символов.

    Коды на бутылках одной позиции приходят из одного источника и выглядят
    одинаково. Код, не похожий ни на один из уже записанных, — повод показать
    его старшему: чаще всего это чужая наклейка или картинка с экрана."""
    c = str(code or "")
    cls = "".join(sorted({("d" if ch.isdigit() else "a" if ch.islower()
                           else "A" if ch.isupper() else "-") for ch in c}))
    return f"{len(c) // 4}:{cls}"


_SIGS = {}          # product_id → (когда, {формы})


async def _known_sigs(pid: str) -> set:
    import time as _t
    hit = _SIGS.get(pid)
    if hit and _t.time() - hit[0] < 300:
        return hit[1]
    rows = await db.qr_list(pid, "", limit=60)
    sigs = {_sig(r.get("code") or "") for r in rows}
    _SIGS[pid] = (_t.time(), sigs)
    return sigs


# Замок сканирования живёт недолго: продлевает его каждый скан и пульс экрана
# камеры раз в десять секунд. Пропала связь или закрыли камеру — через
# полминуты задача снова свободна, и никого не надо просить «отпустить».
HOLD_SEC = 40


def _hold_view(task: dict, me: str, now=None) -> dict:
    """Кто сейчас сканирует задачу — глазами того, кто спрашивает."""
    now = now or datetime.now(timezone.utc)
    h = task.get("hold") or {}
    until = db._dt_aware(h.get("until"))
    live = bool(h) and until is not None and until >= now
    who = h.get("who") or "" if live else ""
    return {"who": who, "kind": (h.get("kind") or "") if live else "",
            "at": str(h.get("at") or "") if live else "",
            "live": bool(live and who != me), "mine": bool(live and who == me)}


# ── закупочные цены заявки на другую базу ────────────────────────────────────
# Цены такой заявки заранее не известны: их узнают на базе. Поэтому водитель
# вписывает их по приезду, до сканирования и до «принять без сканирования»
# (владелец, 14 сен 2026): пока цены не вписаны, сервер приёмку не начинает.
# Цена — за учётную единицу (ящик у пива, бутылка у остального), как в чеке
# базы и как в карточке старшего; хранится в buys заявки и дальше идёт в
# стоимость склада и в финансы (stock_value.cost_map, finance _purchases).
# Приёмка считает коды — по банке, а заявка и склад — учётными единицами:
# бутылка, у пива коробка на 24 кода. Владелец (16 сен 2026): «мы вообще не
# считаем в банках и бутылках, только в ящиках». Поэтому план строки — в
# единицах, сканы переводятся в единицы здесь, и строка пива закрывается на
# 48 банках, а не на двух (раньше «2 коробки» значило «2 скана»).
def _uof(pid: str) -> int:
    """Учётная единица позиции: 1 у бутылки, 24 у коробки пива (для цен)."""
    import stock_routes
    return stock_routes._unit(stock_routes._catalog().get(pid) or {})


def _qn(v):
    """Единицы: целое целым, половина половиной."""
    v = round(float(v or 0) * 2) / 2
    return int(v) if v == int(v) else v


def _plan(it: dict, oid: str):
    """План района по позиции в единицах склада. Не int: у пива в заявке на
    другую базу бывает полкоробки (владелец, 8 ноя 2026: «должно же по
    полкоробки считать») — целое резало бы 2,5 до 2, а 0,5 до нуля."""
    return _qn(((it or {}).get("by_district") or {}).get(oid) or 0)


def _qs(v) -> str:
    """Количество словом для сообщений: «2,5», «7»."""
    return str(_qn(v)).replace(".", ",")


# ── Свободная заявка Барракуде ──────────────────────────────────────────────
# Владелец, 8 ноя 2026: «почему нет свободной заявки в Барракуде?». Заявка вне
# круга «норма → файл → ответ»: состав набирают тем же мастером, что заявку на
# другую базу, база — всегда Барракуда. Документ — kind=extra (отдельная
# заявка, не основная: её не подменяет новая основная, у водителей она
# отдельной строкой с меткой), с признаком free_order и без всего, что у
# других баз про цены: цены берутся из прайса, как у основной. Путь как у
# основной: файл магазину (handle_send ?sid) → ответ файлом (handle_import
# ?sid) → приёмка по районам. До ответа статус wait — водителям не видна.
FREE_BASE = "Барракуда"
FREE_LABEL = "Барракуда · свободная"


def _is_free(sup: dict) -> bool:
    return bool((sup or {}).get("free_order"))


def _base_label(sup: dict) -> str:
    """Подпись заявки: имя базы, у свободной — «Барракуда · свободная»."""
    if _is_free(sup):
        return FREE_LABEL
    return (sup or {}).get("base") or ""


async def _free_for(sid: str, statuses: tuple):
    """Свободная заявка по номеру и в нужном статусе: (поставка, None) или
    (None, ответ-отказ). 404 — нет или не свободная; 409 free_status — не в
    том статусе (ответ уже загружен, отменена, принята)."""
    sup = await db.supply_get(sid)
    if not sup or not _is_free(sup):
        return None, web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    if (sup.get("status") or "") not in statuses:
        return None, web.json_response({"error": "free_status", "status": sup.get("status") or ""},
                                        status=409, headers=CORS_HEADERS)
    return sup, None


def _line_qty(raw, sup: dict, p: dict):
    """Количество строки района из правки старшего: у пива в заявке на базу —
    до полкоробки, иначе целое (магазин полкоробки не отгружает — и свободной
    заявке Барракуде тоже)."""
    try:
        q = max(0.0, min(999.0, float(str(raw or 0).replace(",", "."))))
    except (TypeError, ValueError):
        q = 0.0
    import stock_routes
    if (sup.get("kind") or "main") == "extra" and not _is_free(sup) and stock_routes._unit(p or {}) > 1:
        return _qn(q)
    return int(q + 0.5)


def _left_units(need, got):
    """Сколько осталось в единицах — до полкоробки вверх."""
    import math
    v = max(0.0, math.ceil(round(float(need or 0) - float(got or 0), 6) * 2) / 2)
    return int(v) if v == int(v) else v


def _na(task: dict, pid: str) -> float:
    """«Нет в наличии» на этой базе — сколько единиц водитель снял с района,
    стоя у прилавка (только заявки на другие базы)."""
    try:
        return float(((task or {}).get("na") or {}).get(pid) or 0)
    except (TypeError, ValueError):
        return 0.0


def _found(task: dict, pid: str) -> float:
    """Сколько бутылок недовоза закрытого района по позиции уже нашли и
    внесли в эту же заявку (tasks.<район>.found, см. short_open_tasks)."""
    try:
        return max(0.0, float(((task or {}).get("found") or {}).get(pid) or 0))
    except (TypeError, ValueError):
        return 0.0


def _refunded(task: dict, pid: str) -> float:
    """Сколько единиц недовоза закрытого района по позиции закрыто без
    бутылки: магазин вернул деньги (tasks.<район>.refund, см. short_refund)."""
    try:
        return max(0.0, float(((task or {}).get("refund") or {}).get(pid) or 0))
    except (TypeError, ValueError):
        return 0.0


def _miss(task: dict, pid: str) -> float:
    """Чего по позиции района не будет — в единицах: недовоз, подтверждённый
    старшим, плюс «нет в наличии» на другой базе. Бутылку недовоза нашли и
    внесли — её уже не «не будет»: найденное из недовоза вычитается.
    Возврат денег магазином (_refunded) сюда не входит: бутылка от него не
    приедет, её по-прежнему «не будет»."""
    try:
        miss = float(((task or {}).get("miss") or {}).get(pid) or 0)
    except (TypeError, ValueError):
        miss = 0.0
    return max(0.0, miss - _found(task, pid)) + _na(task, pid)


def _need_eff(it: dict, oid: str, task: dict) -> float:
    """Сколько по позиции ещё надо принять: план района минус недовоз, который
    старший подтвердил (владелец, 21 сен 2026: «магазин обещал всё, приехали —
    половины нет; конечное решение принимаю я через STAR»). Недовоз в заявке
    остаётся — в недобор для магазина он всё равно уйдёт, — но отсканировать
    то, чего не дали, от человека больше не требуют."""
    need = _plan(it, oid)
    return max(0.0, need - _miss(task, it.get("id")))


# ── недовоз закрытого района: что магазин ещё должен ────────────────────────
# Владелец, 11 дек 2026: «с барракуды забрали заявку и 2 бутылок там не
# хватало, водитель нажал отметить что недовезли 2 бутылки и заявка принялась
# с недовозом / но эти 2 бутылки все равно надо найти, потому что нам ее
# получается не дали на барракуде / … мы же по факту за нее заплатили и
# прощать не собираемся / как то надо сделать в чек лист чтобы отображалось /
# недовоз по заявке и видеть какие бутылки нам надо найти».
#
# Район закрыли с недобором (tasks.<район>.gaps: план − принятое − остаток
# без кодов, считается при закрытии) — раньше на этом всё кончалось: недовоз
# жил в карточке района и в «Докупить на доп. складах», о бутылках, за
# которые заплачено по ответу магазина, ничто не напоминало, а внести
# найденную в ту же заявку было нечем (закрытый район сканов не берёт).
# Теперь это долг магазина, пока бутылку не внесли: строка чек-листа
# «Недовоз по заявке» и её страница (short_open_tasks), а найденную бутылку
# старший вносит в ту же заявку и после закрытия района (task_scan): код
# ложится приходом этой поставки с пометкой short_found, по позиции растёт
# tasks.<район>.found, недовоз — на столько же меньше.
#
# Недовоз закрывается и без бутылки — когда магазин вернул деньги (вопрос
# владельцу, 11 дек 2026: «Добавить закрытие недовоза без бутылки — когда
# магазин вернул деньги?» — «Да, добавить»): остаток позиции ложится в
# tasks.<район>.refund, бутылку больше не ждём, строка чек-листа гаснет
# (short_refund); отменить — short_refund_undo, недовоз снова открыт. Денег
# это не двигает: записей в финансы нет. На складе бутылки нет по-прежнему,
# поэтому «Докупить на доп. складах» (_shortfall) возврат не вычитает, а
# заявка по норме заказывает её заново.
#
# Вносит не только старший: недовоз, который магазин довёз, принимает и
# водитель — с «Товара» (владелец, 29 дек 2026: «вчера был недовоз по заявке у
# B2, сейчас сделай пож так чтобы водители могли сейчас этот недовоз
# принять»). Кто именно — _owed_driver; карточка и камера — owed_for_driver.
#
# Только заявки Барракуде (основная и свободная): на другой базе платят у
# прилавка за то, что забрали, а её недобор уходит следующей доп. заявкой.
# Решён ли отчёт о недовозе (подтверждён, отклонён, ждёт) — не важно: бутылки
# нет на складе в любом случае. Счёт — с начала учёта (8 декабря 2026):
# до него всё пересчитано руками.
SHORT_OPEN_FROM = "2026-12-08"


def _owed_supply(sup: dict) -> bool:
    """Заявка Барракуде, не отменённая, с дня начала счёта недовозов."""
    sup = sup or {}
    if sup.get("status") == "cancelled" or str(sup.get("day") or "") < SHORT_OPEN_FROM:
        return False
    return (sup.get("kind") or "main") != "extra" or _is_free(sup)


def _owed_lines(sup: dict, oid: str, task: dict) -> list:
    """Недовоз закрытого района по позициям: [{id, name, unit, need — сколько
    бутылок ещё ждём всего (не довезли минус то, за что магазин вернул
    деньги), got — сколько из них нашли и внесли, left — ещё не внесено,
    refund — за сколько магазин вернул деньги}]. Район не закрыт, отменён
    или заявка не Барракуде — пусто."""
    task = task or {}
    if not task.get("done_at") or task.get("cancelled_at") or not _owed_supply(sup):
        return []
    out = []
    for g in task.get("gaps") or []:
        pid = (g or {}).get("id")
        try:
            gap = float((g or {}).get("gap") or 0)
        except (TypeError, ValueError):
            gap = 0.0
        if not pid or gap <= 0:
            continue
        got = min(gap, _found(task, pid))
        refund = min(max(0.0, gap - got), _refunded(task, pid))
        need = gap - refund
        out.append({"id": pid, "name": g.get("name") or "", "unit": _uof(pid),
                    "need": _qn(need), "got": _qn(got), "left": _left_units(need, got),
                    "refund": _qn(refund)})
    return out


def _owed_line(sup: dict, oid: str, task: dict, pid: str) -> dict | None:
    return next((l for l in _owed_lines(sup, oid, task) if l["id"] == pid), None)


def _owed_driver(task: dict, oid: str, me: str, home: str) -> bool:
    """Водитель, который может принять недовоз закрытого района: он сам на этом
    районе (home — район из реестра водителей) или это он закрытую приёмку и
    принимал. Остальным чужой недовоз не показываем: бутылки едут на полку
    этого района."""
    return bool(me) and (bool(home) and home == oid or (task or {}).get("driver") == me)


def _buy_unit(pid: str) -> dict:
    import stock_routes
    n = stock_routes._unit(stock_routes._catalog().get(pid) or {})
    return {"n": n, "name": "ящик" if n > 1 else "бутылку"}


def _prices_missing(sup: dict, oid: str) -> list:
    """Позиции района без закупочной цены — только у заявок на другие базы;
    свободная заявка Барракуде берётся по прайсу, цен не ждёт."""
    if (sup.get("kind") or "main") != "extra" or _is_free(sup):
        return []
    buys = sup.get("buys") or {}
    task = (sup.get("tasks") or {}).get(oid) or {}
    out = []
    for it in sup.get("items") or []:
        if _plan(it, oid) <= 0:
            continue
        # Нет в наличии — цены на неё не бывает, и приёмку остального она не держит.
        if _na(task, it["id"]) > 0:
            continue
        try:
            price = float((buys.get(it["id"]) or {}).get("price") or 0)
        except (TypeError, ValueError):
            price = 0.0
        if price <= 0:
            out.append(it["id"])
    return out


async def na_set(sid: str, oid: str, pid: str, on: bool, me: str) -> dict:
    """«Нет в наличии» на другой базе (владелец, 30 сен 2026). Водитель стоит
    у прилавка: позиции нет — цены на неё нет, и раньше приёмка не начиналась,
    пока он не впишет выдуманную. Отметка снимает позицию с района целиком:
    цены не требует, сканировать её не надо, а при закрытии района она уходит
    в следующую доп. заявку — на другую базу.

    Только заявка на другую базу, только своя задача, и пока по позиции ничего
    не принято: принял часть — остальное сообщают через «Не всё привезли»."""
    sup = await db.supply_get(sid)
    if not sup or sup.get("status") != "open":
        return {"ok": False, "verdict": "no_supply"}
    # У свободной заявки Барракуде «нет в наличии» не бывает: чего магазин не
    # дал — говорят через «Не всё привезли», как по основной.
    if (sup.get("kind") or "main") != "extra" or _is_free(sup):
        return {"ok": False, "verdict": "not_extra"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    if task.get("driver") != me:
        return {"ok": False, "verdict": "not_mine"}
    if task.get("done_at") or task.get("cancelled_at"):
        return {"ok": False, "verdict": "closed"}
    it = next((i for i in (sup.get("items") or []) if i.get("id") == pid), None)
    plan = _plan(it, oid)
    if not it or plan <= 0:
        return {"ok": False, "verdict": "not_in_supply"}
    if on and float((it.get("got") or {}).get(oid) or 0) > 0:
        return {"ok": False, "verdict": "taken"}
    await db.supply_task_na(sid, oid, pid, plan if on else 0)
    # Цена у позиции, которой нет, — не цена: стираем, чтобы не ушла в итог.
    if on and (sup.get("buys") or {}).get(pid) and \
            _qn(sum(float(v or 0) for v in (it.get("by_district") or {}).values())) == plan:
        await db.supply_buy_set(sid, pid, None)
    try:
        import stock_routes
        stock_routes.base_drop()
    except Exception:                                # noqa: BLE001
        pass
    log.info(f"[supply] {sid}/{oid}: {it.get('name', pid)} — "
             f"{'нет в наличии' if on else 'снова в наличии'} · {me}")
    await supply_log.add("na" if on else "na_off", sid, who=me, district=oid,
                         note=it.get("name") or pid)
    sup = await db.supply_get(sid)
    return {"ok": True, "task": _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, me)}


def _base_key(base: str) -> str:
    return re.sub(r"\s+", " ", str(base or "")).strip().lower()


async def buy_set(sup: dict, pid: str, price: float, qty: int, who: str, by_id: int) -> dict:
    """Записать (price > 0) или стереть (price <= 0) закупочную цену позиции.
    Строка ищется в недоборе основной заявки или в составе заявки на другую
    базу. Одна запись и для старшего, и для водителя."""
    sid = sup.get("_id")
    short = _shortfall(sup)
    row = next((r for r in short["rows"] if r["id"] == pid), None)
    if not row and (sup.get("kind") or "main") == "extra" and not _is_free(sup):
        it = next((i for i in (sup.get("items") or []) if i.get("id") == pid), None)
        if it:
            row = {"id": pid, "name": it.get("name") or "", "gap": int(it.get("qty") or 0)}
    if not row:
        return {"ok": False, "error": "not_in_shortfall"}
    if price < 0 or qty < 0 or price > 100000 or qty > 100000:
        return {"ok": False, "error": "bad_number"}
    if not qty:
        qty = int(row.get("gap") or 0)          # взяли, сколько не хватало
    было = ((sup.get("buys") or {}).get(pid) or {}).get("price")
    now = datetime.now(timezone.utc)
    doc = None if price <= 0 else {
        "price": price, "qty": qty, "name": row.get("name") or "",
        "at": now, "by": int(by_id or 0), "by_name": who,
    }
    if not await db.supply_buy_set(sid, pid, doc):
        return {"ok": False, "error": "not_saved"}
    log.info(f"[supply] закупка {pid}: {price} × {qty} ({sid}) · {who or '—'}")
    await supply_log.add("buy", sid, who=who, at=now,
                         note=f"{row.get('name') or pid} · "
                              + (f"{price:g} AED × {qty}" if price > 0 else "цена снята"))
    # Цена другой базы живёт при этой базе (владелец, 30 сен 2026: «цены, по
    # которым покупаем, сохраняй только по определённым доп. базам… не вписывай
    # их в учёт»). В закупочную цену позиции она не идёт — см. cost_map.
    if (sup.get("kind") or "main") == "extra" and sup.get("base") and not _is_free(sup):
        try:
            await db.base_price_set(_base_key(sup.get("base")), sup.get("base"), pid,
                                    price if price > 0 else 0, row.get("name") or "",
                                    now, who, sid)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] цена базы не записана: {e}")
    _buy_note((sid, int(by_id or 0)), who, sup.get("day") or "",
              {"id": pid, "name": row.get("name") or "", "price": price, "qty": qty,
               "was": было if (было is not None and было != price) else None})
    return {"ok": True}


def _task_view(sid: str, sup: dict, oid: str, task: dict, me: str = "") -> dict:
    """Задача глазами водителя: что забрать и сколько уже принято."""
    lines = []
    extra = (sup.get("kind") or "main") == "extra"
    # Свободная заявка Барракуде — без цен: берём по прайсу, как по основной.
    priced = extra and not _is_free(sup)
    buys = sup.get("buys") or {}
    cost = 0.0
    for it in sup.get("items") or []:
        plan = _plan(it, oid)
        if not plan:
            continue
        # Принятое — сумма qty кодов: бутылка 1, код пива 0.5 — единицы.
        got_u = _qn((it.get("got") or {}).get(oid) or 0)
        # need — то, что надо принять после подтверждённого недовоза; plan —
        # что было в заявке. Без недовоза они совпадают.
        need = _qn(_need_eff(it, oid, task))
        line = {"id": it["id"], "name": it.get("name", ""), "unit": _uof(it["id"]),
                "need": need, "got": got_u, "left": _left_units(need, got_u),
                "plan": plan, "miss": _qn(_miss(task, it["id"]))}
        if priced:
            # Цена за учётную единицу и сколько таких единиц во всей заявке:
            # экран цен у водителя считает по ним «= N AED» и итог. Количества
            # в заявке уже в единицах — делить их на 24 было ошибкой.
            u = _buy_unit(it["id"])
            try:
                price = float((buys.get(it["id"]) or {}).get("price") or 0)
            except (TypeError, ValueError):
                price = 0.0
            total_qty = int(it.get("qty") or 0)
            units = max(1, total_qty)
            na = _na(task, it["id"]) > 0
            line.update(price=price, unit_n=u["n"], unit_name=u["name"],
                        qty_total=total_qty, units=units, na=na)
            if price > 0 and not na:
                cost += price * units
        lines.append(line)
    # Недобранное — вверх: закрытые строки водителю больше не нужны, а искать
    # среди них следующую бутылку он будет каждый раз.
    lines.sort(key=lambda l: (l["left"] == 0, l["name"]))
    need = sum(l["need"] for l in lines)
    got = _qn(sum(l["got"] for l in lines))
    return {
        "supply_id": sid,
        "at": str(sup.get("at") or ""),
        "day": sup.get("day") or "",
        "district": oid,
        "district_code": OFFICE_CODES.get(oid, ""),
        "district_name": OFFICE_NAMES.get(oid, oid),
        "driver": task.get("driver") or "",
        "mine": bool(me and task.get("driver") == me),
        "extra": (sup.get("kind") or "main") == "extra",
        # У свободной заявки Барракуде — её метка: водитель видит, что это не
        # основная и не другая база (владелец, 8 ноя 2026).
        "free_order": _is_free(sup),
        "base": _base_label(sup),
        "claimed_at": str(task.get("claimed_at") or ""),
        "started_at": str(task.get("started_at") or ""),
        "done_at": str(task.get("done_at") or ""),
        # Замок правок: район начали принимать (первый скан или «без
        # сканирования») — состав задачи менять уже нельзя. erev растёт от
        # каждой правки старшего; водитель шлёт его с каждым сканом.
        "locked": bool(task.get("started_at") or task.get("noscan_at") or task.get("done_at")),
        "lock_at": str(task.get("started_at") or task.get("noscan_at") or task.get("done_at") or ""),
        # Почему заперт: сканируют (камера открыта / первая бутылка), приняли
        # без сканирования, закрыли. Старшему это подпись под районом.
        "lock_why": ("done" if task.get("done_at") else "noscan" if task.get("noscan_at")
                     else "scan" if task.get("started_at") else ""),
        "erev": int(task.get("erev") or 0),
        # Версия строк (растёт с каждым сканом и «убрать»): ответы приходят не
        # в том порядке, в каком сервер их обработал, и приложение берёт числа
        # только из более свежего.
        "rev": int(task.get("rev") or 0),
        # Товар забрали без кодов: задача открыта, но бутылки уже на полке.
        # Пока left > 0, это долг — досканировать.
        "noscan_at": str(task.get("noscan_at") or ""),
        "noscan_by": task.get("noscan_by") or "",
        "noscan_photo": bool(task.get("noscan_photo")),
        # Район отменили отдельно от заявки: за ним не едем, принятое стоит.
        "cancelled_at": str(task.get("cancelled_at") or ""),
        "cancelled_by": task.get("cancelled_by") or "",
        "note": task.get("note") or "",
        "gaps": task.get("gaps") or [],
        # Недовоз закрытого района (заявки Барракуде): сколько ещё не внесено
        # и сколько уже нашли и внесли (short_open_tasks).
        "short_left": _qn(sum(l["left"] for l in _owed_lines(sup, oid, task))),
        "short_found": _qn(sum(l["got"] for l in _owed_lines(sup, oid, task))),
        # За сколько из недовоза магазин вернул деньги — всего и по позициям
        # (short_refund): карточка района показывает и даёт отменить.
        "short_refund": _qn(sum(l["refund"] for l in _owed_lines(sup, oid, task))),
        "short_refunds": sorted(({"id": l["id"], "name": l["name"], "qty": l["refund"]}
                                 for l in _owed_lines(sup, oid, task) if l["refund"] > 0),
                                key=lambda l: l["name"]),
        # Отчёт о недовозе: ждёт решения старшего, подтверждён или отклонён.
        "short": _short_view(task.get("short")),
        # Просьба завершить без сканирования остатка и её судьба (владелец,
        # 4 ноя 2026).
        "fin_req": _fin_view(task.get("fin_req")),
        # Район закрыт с разрешения старшего, остаток без кодов: когда, кто
        # просил, кто разрешил и сколько тогда лежало без кодов. По этим полям
        # «Внести / удалить товар» говорит, что за бутылка и откуда она.
        "unscanned_at": str(task.get("unscanned_at") or ""),
        "unscanned_by": task.get("unscanned_by") or "",
        "unscanned_ok_by": task.get("unscanned_ok_by") or "",
        "unscanned_qty": _qn(sum(float(q or 0) for q in (task.get("unscanned") or {}).values())),
        "need": need, "got": got, "left": _qn(sum(l["left"] for l in lines)),
        "positions": len(lines),
        "lines": lines,
        # Кто сканирует прямо сейчас — и что это не мы.
        "hold": _hold_view(task, me),
        # Заявка на другую базу: пока цены не вписаны, приёмка не начинается.
        **({"prices_ok": all(l["price"] > 0 or l.get("na") for l in lines),
            "cost": round(cost)} if priced else {}),
    }


async def tasks_for_driver(me: str, district: str) -> dict:
    """Что водитель может взять и что уже взял.

    Свой район — сверху и всегда: это его товар и его полка. Чужие показываем
    ниже и не прячем: в магазин едет одна машина, и если водитель B1 всё равно
    там, забрать заодно ящик для B3 дешевле второго рейса.

    Заявок бывает несколько разом. Основная — та, что уходила в магазин на
    всю сеть, и она одна: самая свежая. Заявки на другие базы (kind=extra)
    старший собирает руками, и каждая — своя поездка; водителю они показаны
    отдельным списком, все открытые, с названием базы.

    Старьё старше основной по той же точке не показываем: заявку пересобирают
    от того, чего не хватает сейчас, и ехать за августовским заказом в
    сентябре некуда. Исключение одно: если в старую задачу уже приняли
    бутылки, она остаётся — те бутылки записаны в тот документ, и бросить его
    значит потерять приёмку на полпути. Закрыть её должен человек.

    owed — недовоз закрытых районов, который ещё не внесли (owed_for_driver):
    отдельным списком, это не приёмка — район закрыт, и смену он не держит."""
    owed = await owed_for_driver(me, district)
    sups = [s for s in await db.supplies_with_open_tasks(limit=12)
            if any(not t.get("done_at") and not t.get("cancelled_at")
                   for t in (s.get("tasks") or {}).values())]
    if not sups:
        return {"mine": [], "free": [], "extra": [], "taken": [], "owed": owed}
    is_extra = lambda s: (s.get("kind") or "main") == "extra"
    main = next((s for s in sups if not is_extra(s)), None)   # идут от новых к старым
    mine, free, extra, other = [], [], [], []
    for sup in sups:
        sid = sup.get("_id")
        свежее = is_extra(sup) or sup is main
        for oid, task in (sup.get("tasks") or {}).items():
            if task.get("done_at") or task.get("cancelled_at"):
                continue
            v = _task_view(sid, sup, oid, task, me)
            # Принятое без кодов держим и в старой поставке: товар на полке,
            # и досканировать его надо в тот документ, куда он записан.
            if not свежее and not v["got"] and not v["noscan_at"]:
                continue
            # Принятое без сканирования, которое держит старший («Принимаю
            # сам» в STAR), для водителя свободно: товар на его полке, иначе
            # оно висело бы во «взятых другими» и досканировать было бы некому
            # (владелец, 21 окт 2026).
            if v["noscan_at"] and held_by_staff(task):
                v["driver"] = ""; v["mine"] = False
            v["home"] = (oid == district)
            v["stale"] = not свежее             # незакончено с прошлой поставки
            if v["mine"]:
                mine.append(v)
            elif v["driver"]:
                other.append(v)
            elif v["extra"]:
                extra.append(v)
            elif oid == district:
                free.insert(0, v)
            else:
                free.append(v)
    # Свой район первым и в доп. заявках тоже.
    extra.sort(key=lambda v: (not v["home"], v["at"]))
    return {"mine": mine, "free": free, "extra": extra, "taken": other, "owed": owed}


async def owed_for_driver(me: str, home: str) -> list:
    """Недовоз, который этот водитель может принять, — карточки «Недовоз» на
    «Товаре» (владелец, 29 дек 2026). Те же записи, что у страницы STAR
    (short_open_tasks), в форме задачи: числа — про недовоз, а не про весь
    район. Кто и как решал отчёт, водителю не отдаём. Не прочиталось — пусто:
    из-за недовоза не должна пропасть сама приёмка."""
    try:
        rows = await short_open_tasks(me, full=True)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[supply] недовоз для водителя не прочитан: {e}")
        return []
    return [_owed_brief(x) for x in rows
            if _owed_driver({"driver": x.get("driver")}, x["district"], me, home)]


def _owed_brief(x: dict) -> dict:
    """Запись short_open_tasks для приложения водителя."""
    return {**{k: x.get(k) for k in ("owed", "supply_id", "at", "day", "district", "district_code",
                                     "district_name", "free_order", "base", "need", "got", "left",
                                     "positions", "rev", "erev", "hold")},
            "lines": [{k: l.get(k) for k in ("id", "name", "unit", "need", "got", "left")}
                      for l in x.get("lines") or []]}


async def owed_task(sid: str, oid: str, me: str, home: str) -> dict | None:
    """Один недовоз — экран водителя перечитывает его раз в пять секунд, пока
    открыт. Внесли всё (или магазин вернул деньги) — пустая запись с gone:
    экран закрывается. Заявки или района нет — None."""
    sup = await db.supply_get(sid)
    t = ((sup or {}).get("tasks") or {}).get(oid)
    if not t:
        return None
    x = _short_open_row(sup, oid, t, me, full=True) if _owed_driver(t, oid, me, home) else None
    return _owed_brief(x) if x else {"owed": True, "supply_id": sid, "district": oid, "lines": [],
                                     "need": 0, "got": 0, "left": 0, "gone": True}


def held_by_staff(task: dict) -> bool:
    """Район держит не водитель, а старший: «Принимаю сам» в STAR ставит у
    задачи флаг staff (db.supply_task_claim). По имени не угадываем — имя
    водителя, которого нет в реестре, не повод снимать его с района."""
    t = task or {}
    return bool(str(t.get("driver") or "").strip()) and bool(t.get("staff"))


async def task_claim(sid: str, oid: str, me: str, tg_id: int, now) -> tuple:
    """Водитель берёт район. Принятое без сканирования, которое держит
    старший (владелец, 21 окт 2026: «товар приняли без сканирования, а
    водитель не может отсканировать»), сперва отпускается — товар на полке
    района, досканировать его должен водитель района."""
    sup = await db.supply_get(sid) or {}
    task = (sup.get("tasks") or {}).get(oid) or {}
    if task.get("noscan_at") and not task.get("done_at") and held_by_staff(task):
        await db.supply_task_release(sid, oid)
        log.info(f"[supply] {sid}/{oid}: принятое без сканирования отпущено от {task.get('driver')} — берёт {me}")
    ok, task = await db.supply_task_claim(sid, oid, me, tg_id, now)
    if ok:
        await supply_log.add("claimed", sid, who=me, district=oid, at=now)
    return ok, task


def _can_touch(task: dict, me: str, owner: bool) -> bool:
    """Чья это задача. Своя — всегда. Чужая — только старшему и только если
    товар уже принят без кодов (без сканирования или закрыт с разрешения
    старшего без сканирования остатка): тогда сканировать осталось не в
    магазине, а на полке, и делать это может любой, кто до неё дошёл."""
    return task.get("driver") == me or bool(owner and (task.get("noscan_at") or task.get("unscanned_at")))


def _unscanned_rem(sup: dict, oid: str, task: dict) -> float:
    """Сколько единиц по району ещё без кодов: план за вычетом подтверждённого
    недовоза минус принятое, по всем позициям."""
    return sum(max(0.0, _need_eff(i, oid, task) - float((i.get("got") or {}).get(oid) or 0))
               for i in (sup.get("items") or []))


def _unscanned_open(sup: dict, task: dict, oid: str) -> bool:
    """Район закрыт с разрешения старшего без сканирования остатка, и остаток
    ещё не досканирован: такую задачу трогают и после закрытия."""
    return bool(task.get("unscanned_at")) and bool(task.get("done_at")) \
        and _unscanned_rem(sup, oid, task) > 1e-9


def _code_free(doc: dict | None) -> bool:
    """Запись кода убрана из реестра («Удалить товар») и ничем не держится —
    приёмка такой код берёт (db.qr_reuse). Раньше любой код с записью был для
    неё «уже в реестре», хотя проверка бутылок ту же запись зовёт «НЕ НАША,
    нет в реестре» (владелец, 14 ноя 2026: остаток приёмки внесли кнопкой
    «Внести новый товар», увидели, что строка горит, код удалили — и внести
    бутылку в приёмку стало нечем). Не берём запись с переездами и убранную
    списанную или проданную: за ними чужая история."""
    return (bool(doc) and doc.get("status") == "deleted"
            and not (doc.get("moves") or [])
            and (doc.get("was") or "active") == "active")


async def _recoded(code: str) -> None:
    """Убранный код занят приёмкой или снова убран — идущие ревизии узнают
    сразу (stock_routes.audit_code_sync)."""
    try:
        import stock_routes as _st
        await _st.audit_code_sync(code)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[supply] ревизии про код {code[:40]} не узнали: {e}")


async def task_scan(sid: str, oid: str, pid: str, code: str, me: str,
                    tg_id: int, at_dev: str = "", owner: bool = False,
                    erev=None, found: bool = False, home: str = "") -> dict:
    """Принять одну бутылку. Возвращает исход, а не «ок» — их несколько.

    Порядок важен: сначала занимаем место в задаче, потом пишем бутылку в
    реестр. Наоборот — и упавшая на полпути запись оставила бы бутылку в
    остатке, но не в поставке: строка никогда бы не закрылась.

    found — скан со страницы «Недовоз по заявке»: это найденная бутылка
    недовоза закрытого района, а не остаток без кодов (см. SHORT_OPEN_FROM).
    Без него закрытый район сам решает, что это: остаток без кодов по позиции
    ещё есть — остаток, нет — бутылка недовоза.

    home — район водителя из реестра: недовоз закрытого района принимает и
    водитель, но только с карточки «Недовоз» (found) и только свой
    (_owed_driver; владелец, 29 дек 2026)."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    # Район, закрытый с разрешения старшего без сканирования остатка, досканируют
    # с полки уже после закрытия — и сама поставка к тому времени обычно done.
    uns_open = _unscanned_open(sup, task, oid)
    # Район закрыли с недовозом, и бутылку этой позиции ещё не внесли: старший
    # вносит найденную в ту же заявку (владелец, 11 дек 2026), водитель района —
    # со своей карточки «Недовоз» (29 дек 2026). Обычным сканом, без неё,
    # закрытый район водителю по-прежнему закрыт.
    if found and not owner and not _owed_driver(task, oid, me, home):
        return {"ok": False, "verdict": "not_mine", "driver": task.get("driver") or ""}
    owed = _owed_line(sup, oid, task, pid) if owner or found else None
    owed_left = float(owed["left"]) if owed else 0.0
    if found and owed_left <= 0:
        # Со страницы недовоза, а вносить уже нечего: внёс другой или позиции
        # в недовозе нет.
        return {"ok": False, "verdict": "full", "name": (owed or {}).get("name", ""),
                "need": (owed or {}).get("need", 0), "got": (owed or {}).get("got", 0),
                "rev": int(task.get("rev") or 0)}
    late = uns_open or owed_left > 0
    if sup.get("status") != "open" and not (late and sup.get("status") == "done"):
        return {"ok": False, "verdict": "no_supply"}
    if task.get("cancelled_at"):
        return {"ok": False, "verdict": "cancelled"}
    if not _can_touch(task, me, owner) and owed_left <= 0:
        return {"ok": False, "verdict": "not_mine", "driver": task.get("driver") or ""}
    if task.get("done_at") and not late:
        return {"ok": False, "verdict": "closed"}
    # Заявка на другую базу: сперва цены (водитель их узнаёт на базе), потом
    # бутылки. Старший с полки вносит коды без этого — цены он видит у себя.
    if not owner and _prices_missing(sup, oid):
        return {"ok": False, "verdict": "prices_needed",
                "task": _task_view(sid, sup, oid, task, me)}
    # Задачу сейчас сканирует другой — старший с полки или водитель из
    # машины. Двух рук на одной задаче не бывает: бутылку не принимаем и
    # говорим, кто занят.
    hv = _hold_view(task, me)
    if hv["live"]:
        return {"ok": False, "verdict": "busy", "by": hv["who"], "kind": hv["kind"],
                "task": _task_view(sid, sup, oid, task, me)}
    # Водитель сканирует по той версии задачи, которую видит. Старший успел
    # поправить состав — бутылку не принимаем, отдаём свежую задачу: сначала
    # человек видит, что изменилось, потом продолжает.
    if erev is not None and str(erev) != "" and int(erev) != int(task.get("erev") or 0):
        return {"ok": False, "verdict": "outdated",
                "task": _task_view(sid, sup, oid, task, me)}

    item = next((i for i in (sup.get("items") or []) if i["id"] == pid), None)
    if not item:
        return {"ok": False, "verdict": "not_in_supply"}
    need = _plan(item, oid)
    # Код бутылки — 1, код пива — полкоробки (на коробке два кода; qty из
    # приложения не слушаем); строка закрывается, когда принятые единицы
    # дошли до плана.
    import stock_routes as _sr
    qty = _sr.code_qty(_sr._catalog().get(pid) or {})
    got = _qn((item.get("got") or {}).get(oid) or 0)
    # Закрытый район, по позиции есть недовоз. Остаток без кодов лежит на
    # полке и вносится как раньше; его по позиции нет (или скан пришёл со
    # страницы недовоза) — это найденная бутылка недовоза. Числа в ответе
    # тогда про недовоз: сколько не довезли и сколько из них внесли.
    найдена = False
    if task.get("done_at") and owed_left > 0:
        остаток = max(0.0, _need_eff(item, oid, task) - float(got)) if uns_open else 0.0
        найдена = bool(found) or остаток + 1e-9 < qty
    v_need, v_got = (owed["need"], owed["got"]) if найдена else (need, got)

    # Бутылка уже в реестре — её записали раньше. Это не придирка: без такой
    # проверки бутылку с собственной полки можно «принять» второй раз.
    # Проверяем раньше, чем «строка полна»: если это бутылка ЭТОЙ приёмки,
    # записанная под другой позицией (камера поймала её, когда сканировали
    # соседнюю), человеку надо сказать именно это — под чем она записана, —
    # чтобы он убрал её оттуда и внёс сюда.
    old = await db.qr_get(code)
    # Убранная из реестра запись приёмке не мешает: код свободен (_code_free).
    занять = _code_free(old)
    if old and not занять:
        ours = _code_ours(old, sid, oid)
        return {"ok": False, "verdict": "known", "name": item.get("name", ""),
                "label": old.get("label") or "",
                "district": old.get("district") or "",
                "at": str(old.get("at") or ""), "need": v_need, "got": v_got,
                "ours": ours,
                "as_id": (old.get("product_id") or "") if ours else "",
                "as_name": (old.get("product_name") or "") if ours else "",
                "rev": int(task.get("rev") or 0)}
    if got + qty > need:
        return {"ok": False, "verdict": "full", "need": v_need, "got": v_got,
                "name": item.get("name", ""), "rev": int(task.get("rev") or 0)}
    # Найденной вносят не больше, чем не довезли: у пива недовоз в полкоробки
    # целой коробкой не закрыть.
    if найдена and qty > owed_left + 1e-9:
        return {"ok": False, "verdict": "full", "need": v_need, "got": v_got,
                "name": item.get("name", ""), "rev": int(task.get("rev") or 0)}

    now = datetime.now(timezone.utc)
    if not найдена:
        await db.supply_task_start(sid, oid, now)
    if найдена:
        # Тем же запросом — счёт найденного по позиции: не больше недовоза.
        # Не больше недовоза за вычетом возвращённого деньгами — и возврат
        # за это время не вырос.
        upd = await db.supply_take(sid, oid, pid, need - qty, now, qty,
                                   found_room=float(owed["need"]) - qty,
                                   refund_is=_refunded(task, pid))
    else:
        upd = await db.supply_take(sid, oid, pid, need - qty, now, qty)
    if not upd:
        return {"ok": False, "verdict": "full", "need": v_need, "got": v_got,
                "name": item.get("name", "")}

    from qr_routes import product_slug
    seq = await db.qr_next_seq(pid)
    label = f"{product_slug(pid, item.get('name',''))}#{seq:06d}"
    # Код приёмки — приход: товар без кодов на складе не числится (владелец,
    # 12 ноя 2026), и ревизия в снимок его не берёт — камера без кода его не
    # видит. До 16 ноя код к товару, принятому без сканирования раньше, чем
    # район пересчитали, ложился cover («пересчёт его уже видел») и остаток
    # не растил: коробка Heineken, B5, остаток приёмки 11 ноя — ревизия
    # кончилась 15 ноя в 13:59, коробку внесли в 14:06, на склад она не
    # встала. cover остался одному случаю: район пересчитали, пока такой товар
    # ещё числился (stock_routes.count_holds_nocode), — он уже в снимке.
    src = "intake"
    # Найденная бутылка недовоза — всегда приход: на полке её не было, и
    # пересчёт её видеть не мог.
    if not найдена:
        try:
            if await _sr.count_holds_nocode(oid, task.get("noscan_at") or task.get("unscanned_at")):
                src = "cover"
        except Exception as e:                                   # noqa: BLE001
            log.warning(f"[supply] не понял, приход это или cover: {e}")
    extra = {"src": src, "supply_id": sid, "driver": me, "origin": oid,
             "qty": qty, "at_dev": str(at_dev or "")[:32]}
    if найдена:
        extra["short_found"] = True
    if занять:
        added = await db.qr_reuse(code, pid, item.get("name", ""), oid, tg_id, now, label, extra)
    else:
        added = await db.qr_add(code, pid, item.get("name", ""), oid, tg_id, now, label,
                                extra=extra)
    if not added:
        # Код заняли между проверкой и вставкой — место в задаче возвращаем,
        # иначе строка закроется бутылкой, которой у нас нет.
        if найдена:
            await db.supply_untake(sid, oid, pid, qty, found=True)
        else:
            await db.supply_untake(sid, oid, pid, qty)
        return {"ok": False, "verdict": "known", "name": item.get("name", "")}
    # Водитель сперва проверил бутылку свободной проверкой — код ещё не был в
    # реестре и лёг находкой «Нашли на складе». Принят приёмкой — находка
    # решена сама (13 ноя 2026: две бутылки Chivas 18Y, B1, проверены за минуту
    # до приёмки, находки висели открытыми).
    try:
        await db.qr_found_close(code, "added", me)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[supply] находка {code[:40]} не закрыта: {e}")

    # Бутылка встала на полку — заявка про неё ещё не знает.
    try:
        import stock_routes
        stock_routes.base_drop()
    except Exception:
        pass
    if занять:
        await _recoded(code)

    # ── то, что нельзя запретить, но нужно показать ──────────────────────────
    flags = []
    prev = task.get("last_at")
    if prev:
        try:
            ms = (now - prev).total_seconds() * 1000
            if 0 <= ms < FAST_MS:
                await db.supply_task_flag(sid, oid, {"kind": "fast_tick", "at": now})
                was = sum(1 for f in (task.get("flags") or [])
                          if f.get("kind") == "fast_tick")
                if was + 1 == FAST_LIMIT:
                    flags.append("fast")
        except Exception:
            pass
    sigs = await _known_sigs(pid)
    if len(sigs) >= 4 and _sig(code) not in sigs:
        flags.append("shape")
        await db.supply_task_flag(sid, oid, {"kind": "shape", "code": code[:40],
                                             "product": item.get("name", ""), "at": now})

    line = next((i for i in (upd.get("items") or []) if i["id"] == pid), {})
    got = _qn((line.get("got") or {}).get(oid) or got + qty)
    t = (upd.get("tasks") or {}).get(oid) or {}
    # Скан — это присутствие: замок продлевается сам, без отдельного пульса.
    try:
        await db.supply_task_hold(sid, oid, me, "senior" if owner else "driver", tg_id,
                                  now, now + timedelta(seconds=HOLD_SEC), closed_ok=найдена)
    except Exception as e:                                       # noqa: BLE001
        log.warning(f"[supply] замок не продлён: {e}")
    # Принятое без кодов досканировали до последней бутылки — задача закрыта
    # сама, у всех сразу: ждать от человека ещё одного «Завершить» незачем,
    # недобора здесь быть не может.
    finished, supply_done = False, False
    if найдена:
        # Бутылку недовоза нашли и внесли: шаг в хронологии заявки, числа в
        # ответе — про недовоз позиции. Недовоз района внесён до последней
        # бутылки — камера закрывается сама, строка уходит из чек-листа.
        строка = _owed_line(upd, oid, t, pid) or {"need": owed["need"], "got": owed["need"], "left": 0}
        await supply_log.add("short_found", sid, who=me, district=oid, at=now,
                             note=f"{item.get('name', '')} · {supply_log.qstr(строка['got'])} "
                                  f"из {supply_log.qstr(строка['need'])}")
        log.info(f"[supply] {sid}/{oid}: недовоз внесён · {item.get('name', '')} · "
                 f"{строка['got']} из {строка['need']} · {me}")
        if not any(l["left"] > 0 for l in _owed_lines(upd, oid, t)):
            finished = True
            await db.supply_task_unhold(sid, oid, me)
        return {"ok": True, "verdict": "taken", "label": label, "code": code,
                "name": item.get("name", ""), "need": строка["need"], "got": строка["got"],
                "qty": qty, "unit": _uof(pid), "left": строка["left"], "flags": flags,
                "task_got": int(t.get("scanned") or 0), "rev": int(t.get("rev") or 0),
                "finished": finished, "supply_done": False, "found": True}
    if task.get("done_at"):
        # Остаток закрытого района (без сканирования, с разрешения старшего)
        # внесли до последней бутылки: район уходит из «незавершённого приёма»
        # и из чек-листа; закрывать нечего — он закрыт в момент разрешения.
        if _unscanned_rem(upd, oid, task) <= 1e-9:
            if await db.supply_unscanned_clear(sid, oid, now):
                всего = sum(float(q or 0) for q in (task.get("unscanned") or {}).values())
                await supply_log.add("unscanned_done", sid, who=me, district=oid, at=now,
                                     note=f"внесено {supply_log.qstr(всего)}")
                log.info(f"[supply] {sid}/{oid}: остаток без кодов внесён · {me}")
            finished = True
            await db.supply_task_unhold(sid, oid, me)
    elif task.get("noscan_at"):
        осталось = sum(max(0.0, _need_eff(i, oid, task)
                                - float((i.get("got") or {}).get(oid) or 0))
                       for i in (upd.get("items") or []))
        if осталось == 0:
            fin = await task_finish(sid, oid, me, "", owner)
            finished = bool(fin.get("ok")); supply_done = bool(fin.get("supply_done"))
            if finished:
                await db.supply_task_unhold(sid, oid, me)
    return {"ok": True, "verdict": "taken", "label": label, "code": code,
            "name": item.get("name", ""), "need": need, "got": got, "qty": qty,
            "unit": _uof(pid), "left": _left_units(need, got), "flags": flags,
            "task_got": int(t.get("scanned") or 0), "rev": int(t.get("rev") or 0),
            "finished": finished, "supply_done": supply_done}


def _code_ours(doc: dict, sid: str, oid: str) -> bool:
    """Код принят этой приёмкой в этот район и с тех пор лежит на месте: его
    не продали, не перевезли и не списали. Только такой можно убрать из
    приёмки — всё остальное уже чья-то другая запись."""
    return (bool(doc) and doc.get("supply_id") == sid
            and (doc.get("origin") or doc.get("district")) == oid
            and doc.get("district") == oid
            and doc.get("src") in ("intake", "cover")
            and (doc.get("status") or "active") == "active")


async def task_undo(sid: str, oid: str, code: str, me: str,
                    owner: bool = False, home: str = "") -> dict:
    """Убрать бутылку из приёмки — камера поймала не ту.

    Любую бутылку этой приёмки, пока район не закрыт (см. UNDO_ALERT). Код
    освобождается целиком: бутылку, пойманную под чужой позицией, потом
    вносят под своей, а место в строке снова свободно для правильной."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    if task.get("done_at") and not task.get("cancelled_at") \
            and (owner or _owed_driver(task, oid, me, home)):
        # Найденную бутылку недовоза убирают и из закрытого района — сутки,
        # пока она лежит на месте (scan_undo_after): недовоз снова открыт.
        # Водитель — у недовоза, который принимает сам (_owed_driver).
        doc = await db.qr_get(code)
        if doc and doc.get("short_found") and doc.get("supply_id") == sid \
                and (doc.get("origin") or doc.get("district")) == oid:
            r = await scan_undo_after(code, me)
            if not r.get("ok"):
                return {"ok": False, "by": r.get("by") or "",
                        "verdict": {"busy": "busy", "too_late": "closed"}.get(r.get("why"), "moved")}
            pid = doc.get("product_id") or ""
            sup = await db.supply_get(sid) or {}
            t = (sup.get("tasks") or {}).get(oid) or {}
            строка = _owed_line(sup, oid, t, pid) or {"need": 0, "got": 0, "left": 0}
            return {"ok": True, "code": code, "product_id": pid,
                    "name": doc.get("product_name", ""), "label": doc.get("label") or "",
                    "need": строка["need"], "got": строка["got"], "left": строка["left"],
                    "rev": int(t.get("rev") or 0), "found": True}
    if task.get("done_at") or task.get("cancelled_at") or sup.get("status") != "open":
        return {"ok": False, "verdict": "closed"}
    if not _can_touch(task, me, owner):
        return {"ok": False, "verdict": "not_mine"}
    hv = _hold_view(task, me)
    if hv["live"]:
        return {"ok": False, "verdict": "busy", "by": hv["who"], "kind": hv["kind"]}
    doc = await db.qr_get(code)
    if not doc or doc.get("supply_id") != sid or (doc.get("origin") or doc.get("district")) != oid:
        return {"ok": False, "verdict": "not_ours"}
    if not _code_ours(doc, sid, oid):
        # Из этой приёмки, но с тех пор её продали, перевезли или списали —
        # стирать код значило бы стереть и то, что с бутылкой было дальше.
        return {"ok": False, "verdict": "moved"}
    pid = doc.get("product_id") or ""
    qty = float(doc.get("qty") or 1)
    # Сначала место в строке, потом код: не снялось — код остаётся, и строка
    # с реестром не расходятся.
    if not await db.supply_untake(sid, oid, pid, qty):
        return {"ok": False, "verdict": "not_ours"}
    # Код был из убранных (db.qr_reuse) — он снова убран, как до скана, со всей
    # прежней историей: стереть его значило бы стереть и то, что он был на
    # складе и ушёл с него (20 дек 2026).
    if await db.qr_reuse_undo(code):
        await _recoded(code)
    else:
        await db.qr_remove(code)
    now = datetime.now(timezone.utc)
    await db.supply_task_flag(sid, oid, {"kind": "undo", "code": code[:40],
                                         "product": doc.get("product_name", ""),
                                         "product_id": pid, "by": me, "at": now})
    log.info(f"[supply] {sid}/{oid}: {me} убрал из приёмки {code[:30]} ({doc.get('product_name', '')})")
    await supply_log.add("undo", sid, who=me, district=oid, at=now,
                         note=f"{doc.get('product_name', '')} · {doc.get('label') or code[:30]}")
    # Строка, из которой убрали, — ровно в том виде, в каком её теперь видит
    # сервер: у пива код — полкоробки, и «минус одна» на экране врала бы.
    sup = await db.supply_get(sid) or {}
    item = next((i for i in (sup.get("items") or []) if i.get("id") == pid), {})
    need = _plan(item, oid)
    got = _qn((item.get("got") or {}).get(oid) or 0)
    rev = int((((sup.get("tasks") or {}).get(oid) or {}).get("rev")) or 0)
    return {"ok": True, "code": code, "product_id": pid,
            "name": item.get("name") or doc.get("product_name", ""),
            "label": doc.get("label") or "",
            "need": need, "got": got, "left": _left_units(need, got), "rev": rev}


async def scan_undo_after(code: str, me: str) -> dict:
    """Отменить скан, которым старший внёс бутылку незавершённого приёма —
    остаток закрытого района или принятое без сканирования. Нужна «Внести
    новый товар»: там крестик у строки убирает только что внесённое, а код
    приёмки обычная отмена не берёт (db.qr_scan_undo: why="supply").

    Район ещё открыт — обычное «убрать из приёмки» (task_undo). Закрыт с
    остатком — убираем только код, внесённый ПОСЛЕ закрытия, не старше суток
    и лежащий на месте: место в строке возвращается, район снова в
    незавершённом приёме. Занятую убранную запись (db.qr_reuse) возвращаем
    убранной, как была; новую — стираем."""
    doc = await db.qr_get(code)
    if not doc or doc.get("src") not in ("intake", "cover") or not doc.get("supply_id"):
        return {"ok": False, "why": "supply"}
    sid = doc.get("supply_id")
    oid = doc.get("origin") or doc.get("district") or ""
    sup = await db.supply_get(sid)
    task = ((sup or {}).get("tasks") or {}).get(oid) or {}
    if not sup or not task:
        return {"ok": False, "why": "supply"}
    if not task.get("done_at"):
        r = await task_undo(sid, oid, code, me, owner=True)
        return {"ok": bool(r.get("ok")), "why": "" if r.get("ok") else (r.get("verdict") or "supply")}
    import stock_routes as _st
    # Найденная бутылка недовоза (short_found) внесена после закрытия района;
    # остаток без кодов — после разрешения закрыть без сканирования.
    найдена = bool(doc.get("short_found"))
    закрыт = _st._aware(task.get("done_at") if найдена else task.get("unscanned_at"))
    внесён = _st._aware(doc.get("at"))
    if not закрыт or not внесён or внесён < закрыт or not _code_ours(doc, sid, oid):
        return {"ok": False, "why": "supply"}
    now = datetime.now(timezone.utc)
    if now - внесён > timedelta(hours=24):
        return {"ok": False, "why": "too_late"}
    hv = _hold_view(task, me)
    if hv["live"]:
        return {"ok": False, "why": "busy", "by": hv["who"]}
    pid = doc.get("product_id") or ""
    qty = float(doc.get("qty") or 1)
    снято = await (db.supply_untake(sid, oid, pid, qty, found=True) if найдена
                   else db.supply_untake(sid, oid, pid, qty))
    if not снято:
        return {"ok": False, "why": "supply"}
    if await db.qr_reuse_undo(code):
        await _recoded(code)
    else:
        await db.qr_remove(code)
    if not найдена:
        await db.supply_unscanned_reopen(sid, oid)
    await db.supply_task_flag(sid, oid, {"kind": "undo", "code": code[:40],
                                         "product": doc.get("product_name", ""),
                                         "product_id": pid, "by": me, "at": now})
    log.info(f"[supply] {sid}/{oid}: {me} убрал из {'недовоза' if найдена else 'остатка'} "
             f"{code[:30]} ({doc.get('product_name', '')})")
    await supply_log.add("undo", sid, who=me, district=oid, at=now,
                         note=f"{doc.get('product_name', '')} · {doc.get('label') or code[:30]}")
    try:
        _st.base_drop()
    except Exception:                                # noqa: BLE001
        pass
    return {"ok": True, "why": ""}


async def task_finish(sid: str, oid: str, me: str, note: str = "",
                      owner: bool = False, force: bool = False,
                      unscanned: dict | None = None) -> dict:
    """Закрыть задачу района. Недобор считается сам — по строкам.

    Спрашивать «сколько не хватило» отдельно незачем: разницу между
    подтверждённым и принятым видно и без водителя. У него спрашиваем только
    то, чего в базе нет, — почему.

    unscanned — {позиция: единиц}, что старший разрешил оставить без кодов
    (fin_decide): это не недобор, товар на полке, и в недобор для магазина он
    не идёт."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    # force — закрывает старший своим решением по недовозу: задача не его, но
    # решение за ним (владелец, 21 сен 2026).
    if not force and not _can_touch(task, me, owner):
        return {"ok": False, "verdict": "not_mine"}
    if task.get("done_at"):
        return {"ok": False, "verdict": "closed"}
    # Принятое без сканирования водитель с остатком не закрывает: бутылки уже
    # на полке, и закрыть район — значит молча снять их со склада. Путь один:
    # досканировать или сказать, чего не дали. Старший закрыть может — это его
    # решение, и товар тогда действительно считается отсутствующим.
    if task.get("noscan_at") and not owner and not force:
        осталось = sum(max(0.0, _need_eff(i, oid, task) - float((i.get("got") or {}).get(oid) or 0))
                       for i in (sup.get("items") or []))
        if осталось > 1e-9:
            return {"ok": False, "verdict": "noscan_left", "left": _qn(осталось)}
    # Отчёт о недовозе ещё ждёт решения — район закрыть можно (владелец,
    # 29 сен 2026): иначе молчащий старший держит водителя и на приёмке, и на
    # смене. Решение он примет потом, по закрытому району.
    ждёт = ((task.get("short") or {}).get("status")) == "pending"

    gaps = []
    for it in sup.get("items") or []:
        need = _plan(it, oid)
        if not need:
            continue
        got_u = _qn((it.get("got") or {}).get(oid) or 0)
        # Разрешённый остаток без кодов лежит на полке — из недобора вычитаем.
        left = _left_units(need, got_u + float((unscanned or {}).get(it["id"]) or 0))
        if left > 0:
            gaps.append({"id": it["id"], "name": it.get("name", ""),
                         "need": need, "got": got_u, "gap": left})
    now = datetime.now(timezone.utc)
    doc = await db.supply_task_finish(sid, oid, gaps, str(note or "")[:300], now)
    if not doc:
        return {"ok": False, "verdict": "closed"}
    # Просьба завершить без сканирования ещё ждала, а район закрыли обычным
    # путём (досканировали всё или старший закрыл сам) — просьба снимается:
    # решать по ней больше нечего.
    if ((task.get("fin_req") or {}).get("status")) == "pending" and not unscanned:
        try:
            await db.supply_fin_decide(sid, oid, "void", me, now)
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[supply] {sid}/{oid}: просьба завершить не снята: {e}")
    try:
        import stock_routes
        stock_routes.base_drop()            # задача закрыта — остаток без кодов пересчитать
    except Exception:                       # noqa: BLE001
        pass
    log.info(f"[supply] {sid}/{oid}: приёмка закрыта · {me} · "
             f"{(doc.get('tasks') or {}).get(oid, {}).get('scanned', 0)} шт · "
             f"недобор {sum(g['gap'] for g in gaps)}")
    kind, note = supply_log.done_event(doc, oid, gaps)
    await supply_log.add(kind, sid, who=me, district=oid, note=note, at=now)
    if doc.get("status") == "done":
        await supply_log.add("supply_done", sid, who=me, at=now)
    # На этой базе чего-то не оказалось — собираем следующую доп. заявку, на
    # другую базу (владелец, 30 сен 2026). Черновиком: базу называет человек.
    дальше = None
    # У свободной заявки Барракуде недобор остаётся при ней, как у основной:
    # черновик на другую базу программа не собирает (владелец, 30 окт 2026).
    if gaps and (doc.get("kind") or "main") == "extra" and not _is_free(doc):
        try:
            дальше = await _draft_from_extra(doc, oid, gaps)
        except Exception as e:                       # noqa: BLE001
            log.error(f"[supply] {sid}/{oid}: следующая доп. заявка не собрана: {e}")
    try:
        await _notify_done(sid, doc, oid, me, gaps, note, short_pending=ждёт, next_draft=дальше)
    except Exception as e:
        log.error(f"[supply] уведомление о приёмке: {e}")
    return {"ok": True, "gaps": gaps, "short_pending": ждёт,
            "next_draft": (дальше or {}).get("supply_id") or "",
            "supply_done": doc.get("status") == "done"}


# ── недовоз: отчёт водителя или оператора, решение — за старшим ──────────────
# Владелец, 21 сен 2026: «магазин ответил, что предоставит весь товар, а
# приехали — половины нет, и заявка требует отсканировать всё, даже то, что нам
# не дали»; «конечное решение в обоих случаях, что с водителями, что с
# операторами, принимаю я через AMBAR STAR».
#
# Отчёт задачу не трогает: водители спокойно досканируют то, что привезли.
# Подтверждение записывает недовоз в miss — его больше не требуют отсканировать,
# а в недобор для магазина он уйдёт, когда район закроется. Если к этому
# моменту всё остальное уже принято, район закрывается сразу.
def _short_view(sh):
    if not sh:
        return None
    return {"status": sh.get("status") or "pending", "lines": sh.get("lines") or [],
            "note": sh.get("note") or "", "by": sh.get("by") or "",
            "by_kind": sh.get("by_kind") or "", "at": str(sh.get("at") or ""),
            "decided_at": str(sh.get("decided_at") or ""),
            "decided_by": sh.get("decided_by") or ""}


async def short_report(sid: str, oid: str, me: str, kind: str, lines: list,
                       note: str) -> dict:
    """Отчёт о недовозе: сколько по каким позициям не дали. kind — кто пишет:
    «driver» или «operator». Строки сверяются с задачей: больше, чем осталось
    принять, не бывает недовоза."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid)
    if not task:
        return {"ok": False, "verdict": "no_task"}
    if task.get("done_at") or task.get("cancelled_at"):
        return {"ok": False, "verdict": "closed"}
    if ((task.get("short") or {}).get("status")) == "pending":
        return {"ok": False, "verdict": "pending"}
    по_id = {it["id"]: it for it in sup.get("items") or []}
    # Одна позиция — одна строка: присланная дважды складывается ДО сверки с
    # тем, что осталось принять, иначе две строки по отдельности проходят
    # предел, а вместе — нет.
    сумма = {}
    for l in lines or []:
        if not isinstance(l, dict):
            continue
        try:
            q = float(l.get("qty") or 0)
        except (TypeError, ValueError):
            q = 0.0
        if q > 0:
            pid = str(l.get("id") or "")
            сумма[pid] = сумма.get(pid, 0.0) + q
    итог = []
    for pid, qty in сумма.items():
        it = по_id.get(pid)
        if not it:
            continue
        got = float((it.get("got") or {}).get(oid) or 0)
        можно = max(0.0, _need_eff(it, oid, task) - got)
        qty = _qn(min(max(0.0, qty), можно))
        if qty > 0:
            итог.append({"id": it["id"], "name": it.get("name", ""), "qty": qty})
    if not итог:
        return {"ok": False, "verdict": "empty"}
    rec = {"status": "pending", "lines": итог, "note": str(note or "").strip()[:300],
           "by": str(me or "")[:60], "by_kind": kind, "at": datetime.now(timezone.utc)}
    if not await db.supply_short_set(sid, oid, rec):
        return {"ok": False, "verdict": "pending"}
    что = ", ".join("%s %s" % (x["name"], x["qty"]) for x in итог)
    log.info(f"[supply] {sid}/{oid}: недовоз от {me} ({kind}) — {что}")
    await supply_log.add("short", sid, who=me, district=oid, at=rec["at"],
                         note=f"{supply_log.qstr(sum(float(x['qty']) for x in итог))} ед"
                              + (f" · {rec['note']}" if rec["note"] else ""))
    try:
        await _short_tell(sup, oid, rec)
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[supply] о недовозе не сказали: {e}")
    sup = await db.supply_get(sid)
    return {"ok": True, "task": _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, me)}


async def _short_tell(sup: dict, oid: str, rec: dict):
    """Старшему — что прислали и что решать в STAR."""
    from owner_routes import notify_owners
    where = f"{OFFICE_CODES.get(oid,'')} {OFFICE_NAMES.get(oid, oid)}".strip()
    кто = "водитель" if rec["by_kind"] == "driver" else "оператор"
    всего = sum(float(x["qty"]) for x in rec["lines"])
    lst = "\n".join(f"• {_md(x['name'])} — {_qn(x['qty'])}" for x in rec["lines"][:10])
    more = f"\n…и ещё {len(rec['lines']) - 10}" if len(rec["lines"]) > 10 else ""
    body = (f"📦 *Недовоз — {_md(where)}*\n{_md(rec['by'])} ({кто}) · {_qn(всего)} ед\n\n"
            f"{lst}{more}")
    if rec.get("note"):
        body += f"\n\n_{_md(rec['note'])}_"
    body += "\n\nПодтвердить или отклонить — в STAR, в приёмке района."
    await notify_owners("supply.done", body)


async def short_decide(sid: str, oid: str, ok: bool, who: str) -> dict:
    """Решение старшего по отчёту о недовозе."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    sh = task.get("short") or {}
    if sh.get("status") != "pending":
        return {"ok": False, "verdict": "not_pending"}
    now = datetime.now(timezone.utc)
    miss = None
    # Район уже закрыт — решение записываем как ответ на отчёт, и только:
    # принимать по нему больше нечего, недобор посчитан при закрытии, и менять
    # закрытую приёмку задним числом нельзя.
    закрыт = bool(task.get("done_at") or task.get("cancelled_at"))
    if ok and not закрыт:
        miss = dict(task.get("miss") or {})
        for x in sh.get("lines") or []:
            miss[x["id"]] = _qn(float(miss.get(x["id"]) or 0) + float(x.get("qty") or 0))
    if not await db.supply_short_decide(sid, oid, "ok" if ok else "no", who, now, miss):
        return {"ok": False, "verdict": "not_pending"}
    log.info(f"[supply] {sid}/{oid}: недовоз {'подтверждён' if ok else 'отклонён'} · {who}")
    await supply_log.add("short_ok" if ok else "short_no", sid, who=who, district=oid, at=now,
                         note=f"{supply_log.qstr(sum(float((x or {}).get('qty') or 0) for x in sh.get('lines') or []))} ед")
    # Подтверждённый недовоз на полке не лежит: район «без сканирования» держал
    # его на складе, пока не истечёт кэш основы (найдено фаззером, 1 окт 2026).
    try:
        import stock_routes
        stock_routes.base_drop()
    except Exception:                                # noqa: BLE001
        pass
    finished = False
    if ok and not закрыт:
        sup = await db.supply_get(sid)
        task = (sup.get("tasks") or {}).get(oid) or {}
        осталось = sum(max(0.0, _need_eff(i, oid, task) - float((i.get("got") or {}).get(oid) or 0))
                       for i in (sup.get("items") or []))
        # Всё, что привезли, уже принято — район закрываем сразу: ждать от
        # водителя «Завершить приёмку» ради того, чего не будет, незачем.
        if осталось <= 1e-9 and not task.get("done_at"):
            fin = await task_finish(sid, oid, who,
                                    f"Недовоз подтвердил {who}: {sh.get('note') or 'магазин не дал'}",
                                    owner=True, force=True)
            finished = bool(fin.get("ok"))
    sup = await db.supply_get(sid)
    return {"ok": True, "finished": finished,
            "task": _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, who)}


# ── завершить без сканирования остатка: просьба водителя, решение старшего ──
# Владелец, 4 ноя 2026: «надо давать водителям возможность запросить
# разрешение закончить приёмку, даже если какое-то количество позиций они не
# отсканировали; разрешать или запрещать будет старший; если такую приёмку
# разрешили завершить, то в чек-лист должно сваливаться предупреждение о том,
# что на складе после приёмки остался неотсканированный товар; так же он
# должен светиться во „внести товар“ как неотсканированная бутылка; должно
# быть понятно, что это за бутылка и откуда она взялась».
#
# Просьба задачу не трогает: водитель может досканировать дальше, пока ждёт.
# Разрешение закрывает район тем, что принято, а остаток записывает в
# unscanned — он на полке, в недобор для магазина не идёт, на складе его НЕТ,
# пока не отсканируют (владелец, 12 ноя 2026: «на склад зачислять можно
# только бутылки, которые уже отсканировали»; заявка вычитает его как
# купленное — nocode_qty), и «Внести / удалить товар» показывает его с
# подписью, откуда он: день заявки, район, водитель, кто разрешил.
# Досканировать остаток можно и после закрытия — тем же task_scan, с полки.
def _fin_view(fr):
    if not fr:
        return None
    return {"status": fr.get("status") or "pending", "lines": fr.get("lines") or [],
            "note": fr.get("note") or "", "by": fr.get("by") or "", "at": str(fr.get("at") or ""),
            "decided_at": str(fr.get("decided_at") or ""),
            "decided_by": fr.get("decided_by") or ""}


FIN_REQ_MIN = 0.9      # доля отсканированного, после которой можно просить (строго больше)


async def fin_request(sid: str, oid: str, me: str, note: str = "",
                      owner: bool = False) -> dict:
    """Водитель просит закрыть район, не отсканировав остаток. note — почему.
    Просить можно, когда отсканировано больше FIN_REQ_MIN (90 %) от нужного."""
    sup = await db.supply_get(sid)
    if not sup or sup.get("status") != "open":
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid)
    if not task:
        return {"ok": False, "verdict": "no_task"}
    if task.get("cancelled_at"):
        return {"ok": False, "verdict": "cancelled"}
    if task.get("driver") != me and not owner:
        return {"ok": False, "verdict": "not_mine", "driver": task.get("driver") or ""}
    if task.get("done_at"):
        return {"ok": False, "verdict": "closed"}
    if ((task.get("fin_req") or {}).get("status")) == "pending":
        return {"ok": False, "verdict": "pending"}
    v = _task_view(sid, sup, oid, task, me)
    lines = [{"id": l["id"], "name": l["name"], "qty": l["left"]} for l in v["lines"] if l["left"] > 0]
    if not lines:
        return {"ok": False, "verdict": "nothing_left"}
    # Ничего не отсканировано и товар не принят без сканирования — просить
    # нечего: это «Принять без сканирования» (с чеком базы) или «Вернуть».
    if v["got"] <= 0 and not task.get("noscan_at"):
        return {"ok": False, "verdict": "nothing_scanned"}
    # Просить можно, когда отсканировано больше 90 % (владелец, 4 ноя 2026:
    # «запросить завершить без сканирования они могут, если уже
    # отсканировали больше 70 % бутылок» → «даже 90%») — ровно 90 % ещё мало.
    if v["got"] <= v["need"] * FIN_REQ_MIN + 1e-9:
        return {"ok": False, "verdict": "too_few", "got": v["got"], "need": v["need"], "min": FIN_REQ_MIN}
    rec = {"status": "pending", "lines": lines, "note": str(note or "").strip()[:300],
           "by": str(me or "")[:60], "at": datetime.now(timezone.utc)}
    if not await db.supply_fin_set(sid, oid, rec):
        return {"ok": False, "verdict": "pending"}
    всего = _qn(sum(float(x["qty"]) for x in lines))
    log.info(f"[supply] {sid}/{oid}: {me} просит завершить без сканирования — {всего} ед · {rec['note']}")
    await supply_log.add("fin_req", sid, who=me, district=oid, at=rec["at"],
                         note=f"без кодов {supply_log.qstr(всего)}"
                              + (f" · {rec['note']}" if rec["note"] else ""))
    try:
        await _fin_tell(sid, sup, oid, rec, v)
    except Exception as e:                                   # noqa: BLE001
        log.error(f"[supply] о просьбе завершить не сказали: {e}")
    sup = await db.supply_get(sid)
    return {"ok": True, "task": _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, me)}


def _star_button(text: str, go: str) -> dict:
    """Кнопка под сообщением: мини-апп сразу на нужном экране (?go=…), как у
    напоминания о приёмке без кодов (supply_nag)."""
    from urllib.parse import quote
    url = os.getenv("OWNER_WEBAPP_URL", "https://owner.ambar-delivery.com/")
    url += ("&" if "?" in url else "?") + "go=" + quote(go, safe="")
    return {"inline_keyboard": [[{"text": text, "web_app": {"url": url}}]]}


async def _fin_tell(sid: str, sup: dict, oid: str, rec: dict, v: dict):
    """Старшему — что просят, сколько без кодов и что решать в STAR."""
    from owner_routes import notify_owners_force
    where = f"{OFFICE_CODES.get(oid,'')} {OFFICE_NAMES.get(oid, oid)}".strip()
    base = f" · {_md(sup.get('base'))}" if sup.get("kind") == "extra" and sup.get("base") else ""
    всего = _qn(sum(float(x["qty"]) for x in rec["lines"]))
    n = len(rec["lines"])
    lst = "\n".join(f"• {_md(x['name'])} — {_qn(x['qty'])}" for x in rec["lines"][:10])
    more = f"\n…и ещё {n - 10}" if n > 10 else ""
    body = (f"📦 *Просьба завершить приёмку без сканирования — {_md(where)}{base}*\n"
            f"{_md(rec['by'])} · отсканировано {v['got']} из {v['need']} · "
            f"без кодов {всего} {_plural(всего, 'бутылка', 'бутылки', 'бутылок')} · "
            f"{n} {_plural(n, 'позиция', 'позиции', 'позиций')}\n\n{lst}{more}")
    if rec.get("note"):
        body += f"\n\n_{_md(rec['note'])}_"
    body += "\n\nРазрешить или отказать — в STAR, в приёмке района."
    await notify_owners_force("supply.finreq", body,
                              reply_markup=_star_button("Открыть приёмку", f"supply:{sid}:{oid}"))


async def _fin_tell_driver(name: str, oid: str, ok: bool, lines: list):
    """Водителю — решение: он стоит с товаром и ждёт, можно ли ехать."""
    import pay_notify as _pn
    where = f"{OFFICE_CODES.get(oid, oid)} {OFFICE_NAMES.get(oid, '')}".strip()
    if ok:
        всего = _qn(sum(float(x.get("qty") or 0) for x in lines))
        что = ", ".join(f"{x.get('name')} {_qn(x.get('qty'))}" for x in lines[:6])
        text = (f"✅ Старший разрешил завершить приёмку {where} без сканирования. "
                f"Приёмка закрыта; без кодов осталось {всего} "
                f"{_plural(всего, 'бутылка', 'бутылки', 'бутылок')}" + (f": {что}." if что else "."))
    else:
        text = (f"🚫 Старший не разрешил завершить приёмку {where} без сканирования — "
                f"отсканируйте остальное.")
    await _pn.tell_safe(name, text, parse_mode=None)


async def fin_decide(sid: str, oid: str, ok: bool, who: str) -> dict:
    """Решение старшего по просьбе завершить без сканирования.

    Разрешил — район закрывается тем, что принято; остаток (то, что ещё без
    кодов НА МОМЕНТ РЕШЕНИЯ, — водитель мог досканировать часть, пока ждал)
    записывается как лежащий на полке без кодов. Отказал — просьба закрыта,
    водитель досканирует; попросить снова можно."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    fr = task.get("fin_req") or {}
    if fr.get("status") != "pending":
        return {"ok": False, "verdict": "not_pending"}
    now = datetime.now(timezone.utc)
    if task.get("done_at") or task.get("cancelled_at"):
        # Район закрыли или отменили, пока просьба ждала, — решать нечего.
        await db.supply_fin_decide(sid, oid, "void", who, now)
        return {"ok": False, "verdict": "closed"}
    # Недовоз ещё ждёт решения: сперва он. Подтверждённый недовоз уменьшает
    # то, что надо отсканировать, и остаток без кодов считался бы с тем,
    # чего магазин не дал.
    if ok and ((task.get("short") or {}).get("status")) == "pending":
        return {"ok": False, "verdict": "short_pending"}
    v = _task_view(sid, sup, oid, task, who)
    left = [{"id": l["id"], "name": l["name"], "qty": l["left"]} for l in v["lines"] if l["left"] > 0]
    finished = False
    if ok:
        uns = {l["id"]: l["qty"] for l in left}
        if not await db.supply_fin_decide(sid, oid, "ok", who, now, uns,
                                          asked_by=fr.get("by") or task.get("driver") or ""):
            return {"ok": False, "verdict": "not_pending"}
        всего = _qn(sum(uns.values()))
        log.info(f"[supply] {sid}/{oid}: завершить без сканирования разрешил {who} · без кодов {всего}")
        await supply_log.add("fin_ok", sid, who=who, district=oid, at=now,
                             note=f"без кодов {supply_log.qstr(всего)}")
        fin = await task_finish(sid, oid, who, fr.get("note") or "", owner=True, force=True,
                                unscanned=uns)
        finished = bool(fin.get("ok"))
        if not finished:
            log.error(f"[supply] {sid}/{oid}: разрешено, но район не закрылся: {fin.get('verdict')}")
    else:
        if not await db.supply_fin_decide(sid, oid, "no", who, now):
            return {"ok": False, "verdict": "not_pending"}
        log.info(f"[supply] {sid}/{oid}: завершить без сканирования не разрешил {who}")
        await supply_log.add("fin_no", sid, who=who, district=oid, at=now,
                             note=f"без кодов {supply_log.qstr(sum(float(x['qty']) for x in left))}")
    try:
        await _fin_tell_driver(fr.get("by") or task.get("driver") or "", oid, ok, left)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[supply] водителю о решении не ушло: {e}")
    sup = await db.supply_get(sid)
    return {"ok": True, "finished": finished,
            "task": _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, who)}


async def unscanned_short(sid: str, oid: str, pid: str, who: str) -> dict:
    """Остаток закрытого района, которого на полке нет: магазин не дал.

    Владелец, 14 ноя 2026: водитель попросил завершить без сканирования с
    пометкой «нету на баракуда», район закрыли с остатком, и Hennessy VSOP,
    которой никто не привозил, осталась гореть «QR код не внесён» — в чек-листе,
    во «Внести товар» и в заявке, которая её из-за этого не дозаказывала.
    Записать недовоз после закрытия было нечем (short_report: closed).

    Решение старшего, как у обычного недовоза: остаток позиции (pid пустой —
    всего района) уходит в miss — сканировать его больше не просят, — в gaps
    (недобор для магазина) и в short района со статусом ok — карточка района
    пишет «Недовоз подтверждён». Остаток кончился — район уходит из
    незавершённого приёма."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    if not _unscanned_open(sup, task, oid):
        return {"ok": False, "verdict": "no_remainder"}
    sh = task.get("short") or {}
    if sh.get("status") == "pending":
        return {"ok": False, "verdict": "short_pending"}
    hv = _hold_view(task, who)
    if hv["live"]:
        return {"ok": False, "verdict": "busy", "by": hv["who"], "kind": hv["kind"]}
    lines = []
    for it in sup.get("items") or []:
        if pid and it.get("id") != pid:
            continue
        got = _qn((it.get("got") or {}).get(oid) or 0)
        left = _left_units(_need_eff(it, oid, task), got)
        if left > 0:
            lines.append({"id": it["id"], "name": it.get("name", ""), "qty": left,
                          "plan": _plan(it, oid), "got": got})
    if not lines:
        return {"ok": False, "verdict": "empty"}
    miss = dict(task.get("miss") or {})
    gaps = [dict(g) for g in task.get("gaps") or []]
    uns = dict(task.get("unscanned") or {})
    for l in lines:
        miss[l["id"]] = _qn(float(miss.get(l["id"]) or 0) + float(l["qty"]))
        g = next((g for g in gaps if g.get("id") == l["id"]), None)
        if g:
            g["gap"] = _qn(float(g.get("gap") or 0) + float(l["qty"]))
        else:
            gaps.append({"id": l["id"], "name": l["name"], "need": l["plan"],
                         "got": l["got"], "gap": l["qty"]})
        rest = _qn(max(0.0, float(uns.get(l["id"]) or 0) - float(l["qty"])))
        if rest > 0:
            uns[l["id"]] = rest
        else:
            uns.pop(l["id"], None)
    now = datetime.now(timezone.utc)
    что = [{"id": l["id"], "name": l["name"], "qty": l["qty"]} for l in lines]
    # Прежний подтверждённый недовоз района остаётся строками выше: карточка
    # показывает один блок «Недовоз подтверждён» со всем, чего не дали.
    прежние = list(sh.get("lines") or []) if sh.get("status") == "ok" else []
    short = {"status": "ok", "lines": прежние + что,
             "note": sh.get("note") or "" if sh.get("status") == "ok" else "",
             "by": (sh.get("by") if sh.get("status") == "ok" else "") or str(who or "")[:60],
             "by_kind": (sh.get("by_kind") if sh.get("status") == "ok" else "") or "owner",
             "at": (sh.get("at") if sh.get("status") == "ok" else None) or now,
             "decided_at": now, "decided_by": str(who or "")[:60]}
    rec = {"lines": что, "by": str(who or "")[:60], "at": now}
    if not await db.supply_unscanned_short(sid, oid, miss, gaps, uns, short, rec):
        return {"ok": False, "verdict": "no_remainder"}
    всего = _qn(sum(float(l["qty"]) for l in lines))
    log.info(f"[supply] {sid}/{oid}: остаток без кодов записан недовозом · {who} · "
             + ", ".join(f"{l['name']} {l['qty']}" for l in lines))
    await supply_log.add("short_ok", sid, who=who, district=oid, at=now,
                         note=f"{supply_log.qstr(всего)} ед · остаток без кодов")
    try:
        import stock_routes
        stock_routes.base_drop()
    except Exception:                                # noqa: BLE001
        pass
    sup = await db.supply_get(sid)
    task = (sup.get("tasks") or {}).get(oid) or {}
    cleared = False
    if _unscanned_rem(sup, oid, task) <= 1e-9:
        cleared = await db.supply_unscanned_clear(sid, oid, now)
        sup = await db.supply_get(sid)
        task = (sup.get("tasks") or {}).get(oid) or {}
    return {"ok": True, "cleared": cleared, "qty": всего,
            "task": _task_view(sid, sup, oid, task, who)}


async def fin_requests() -> list:
    """Просьбы завершить без сканирования, которые ждут решения, — по всем
    открытым поставкам. Этим живёт строка чек-листа."""
    out = []
    for sup in await db.supplies_with_open_tasks(limit=12):
        sid = sup.get("_id")
        for oid, t in (sup.get("tasks") or {}).items():
            fr = t.get("fin_req") or {}
            if oid not in OFFICE_IDS or fr.get("status") != "pending" \
                    or t.get("done_at") or t.get("cancelled_at"):
                continue
            v = _task_view(sid, sup, oid, t)
            out.append({"supply_id": sid, "district": oid,
                        "code": v["district_code"], "name": v["district_name"],
                        "by": fr.get("by") or v["driver"], "at": fr.get("at"),
                        "note": fr.get("note") or "",
                        "left": v["left"], "need": v["need"], "got": v["got"],
                        "lines": [{"id": l["id"], "name": l["name"], "qty": l["left"]}
                                  for l in v["lines"] if l["left"] > 0],
                        "extra": v["extra"], "base": v["base"]})
    out.sort(key=lambda x: str(x["at"] or ""))
    return out


async def unscanned_tasks() -> list:
    """Районы, закрытые с разрешения старшего без сканирования остатка, где
    остаток ещё не внесён кодами, — с тем, откуда он: день заявки, водитель,
    кто просил и кто разрешил. Этим живут чек-лист и «Внести / удалить
    товар»."""
    out = []
    for sup in await db.supplies_unscanned(limit=20):
        sid = sup.get("_id")
        for oid in sup.get("unscanned_open") or []:
            t = (sup.get("tasks") or {}).get(oid) or {}
            if oid not in OFFICE_IDS or not t.get("unscanned_at") or t.get("cancelled_at"):
                continue
            v = _task_view(sid, sup, oid, t)
            if v["left"] <= 0:
                continue
            out.append({"supply_id": sid, "district": oid,
                        "code": v["district_code"], "name": v["district_name"],
                        "day": v["day"], "driver": v["driver"],
                        "by": v["unscanned_by"] or v["driver"], "ok_by": v["unscanned_ok_by"],
                        "at": t.get("unscanned_at"), "qty": v["unscanned_qty"],
                        "left": v["left"], "need": v["need"], "got": v["got"],
                        "lines": [{"id": l["id"], "name": l["name"], "left": l["left"]}
                                  for l in v["lines"] if l["left"] > 0],
                        "extra": v["extra"], "base": v["base"]})
    out.sort(key=lambda x: str(x["at"] or ""))
    return out


def _short_open_row(sup: dict, oid: str, t: dict, me: str = "", full: bool = False) -> dict | None:
    """Невнесённый недовоз одного района одной заявки или None, когда вносить
    нечего (см. short_open_tasks)."""
    if oid not in OFFICE_IDS or not isinstance(t, dict):
        return None
    lines = _owed_lines(sup, oid, t)
    if not any(l["left"] > 0 for l in lines):
        return None
    lines = [l for l in lines if l["left"] > 0 or full and l["need"] > 0]
    lines.sort(key=lambda l: l["name"])
    sh = _short_view(t.get("short")) or {}
    need = _qn(sum(l["need"] for l in lines))
    got = _qn(sum(l["got"] for l in lines))
    return {
        "owed": True,
        "supply_id": sup.get("_id"), "at": str(sup.get("at") or ""), "day": sup.get("day") or "",
        "district": oid, "district_code": OFFICE_CODES.get(oid, ""),
        "district_name": OFFICE_NAMES.get(oid, oid),
        "free_order": _is_free(sup), "base": _base_label(sup),
        "driver": t.get("driver") or "",
        # Когда район закрыли с недовозом — с этой минуты он долг.
        "done_at": t.get("done_at"),
        # Отчёт о недовозе: чей и чем решён (ok / no / pending); района
        # без отчёта (закрыл старший) — пусто.
        "status": sh.get("status") or "", "by": sh.get("by") or "",
        "by_kind": sh.get("by_kind") or "", "decided_by": sh.get("decided_by") or "",
        "need": need, "got": got, "left": _qn(sum(l["left"] for l in lines)),
        "positions": len(lines), "lines": lines,
        "rev": int(t.get("rev") or 0), "erev": int(t.get("erev") or 0),
        "hold": _hold_view(t, me)}


async def short_open_tasks(me: str = "", full: bool = False) -> list:
    """Недовоз по заявкам Барракуды, который ещё не внесён, — по району
    заявки: какие бутылки не довезли, сколько из них уже нашли, чей отчёт и
    чем он решён. Самые давние первыми. Этим живут строка чек-листа «Недовоз
    по заявке» и её страница (см. SHORT_OPEN_FROM).

    Строки — в числах недовоза (need — не довезли, got — внесено, left —
    осталось), и вся запись — в форме задачи приёмки: страница отдаёт её
    камере приёмки как есть.

    full — со строками, которые уже внесли целиком: водитель принимает десятки
    позиций подряд, и «внесено 3 из 131» не должно превращаться в «0 из 128»,
    когда позиция добрана (владелец, 29 дек 2026)."""
    out = []
    for sup in await db.supplies_short_closed(SHORT_OPEN_FROM, list(OFFICE_IDS)):
        for oid, t in (sup.get("tasks") or {}).items():
            x = _short_open_row(sup, oid, t, me, full)
            if x:
                out.append(x)
    out.sort(key=lambda x: str(x["done_at"] or ""))
    return out


async def short_line(oid: str, pid: str) -> tuple | None:
    """(поставка, район) — самая давняя заявка, по которой этому району не
    довезли эту позицию и бутылку ещё не внесли, или None.

    «Внести новый товар» спрашивает сюда вслед за nocode_line: бутылку,
    которую заявка всё ещё ждёт, вносят в заявку, какой бы кнопкой ни пришли
    (правило владельца 14 ноя 2026) — иначе недовоз остался бы гореть, а
    бутылка легла бы вторым приходом."""
    for x in await short_open_tasks():
        if x["district"] == oid and any(l["id"] == pid and l["left"] > 0 for l in x["lines"]):
            return (x["supply_id"], oid)
    return None


async def short_refund(sid: str, oid: str, pid: str, who: str) -> dict:
    """Недовоз позиции закрытого района закрыт без бутылки: магазин вернул
    деньги (вопрос владельцу, 11 дек 2026: «Добавить закрытие недовоза без
    бутылки — когда магазин вернул деньги?» — «Да, добавить»).

    Закрывается весь остаток позиции, который ещё не внесён: бутылку больше
    не ждём, строка чек-листа «Недовоз по заявке» гаснет. Найденную до этого
    бутылку возврат не трогает. Решение старшего, из STAR; кто-то вносит
    найденную прямо сейчас — отказ с его именем, чтобы не закрыть то, что он
    сканирует."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    line = _owed_line(sup, oid, task, pid)
    if not line or float(line["left"]) <= 0:
        return {"ok": False, "verdict": "empty"}
    hv = _hold_view(task, who)
    if hv["live"]:
        return {"ok": False, "verdict": "busy", "by": hv["who"], "kind": hv["kind"]}
    qty = float(line["left"])
    now = datetime.now(timezone.utc)
    # Тем же запросом — «за это время не внесли найденную и не закрыли
    # возвратом ещё раз»: иначе закрытое и внесённое вместе перелезли бы
    # через недовоз.
    if not await db.supply_short_refund(sid, oid, pid, qty, _found(task, pid),
                                        _refunded(task, pid)):
        return {"ok": False, "verdict": "moved"}
    log.info(f"[supply] {sid}/{oid}: недовоз закрыт возвратом денег · {line['name']} · "
             f"{_qn(qty)} · {who}")
    await supply_log.add("short_refund", sid, who=who, district=oid, at=now,
                         note=f"{line['name']} · {supply_log.qstr(qty)}")
    sup = await db.supply_get(sid) or {}
    task = (sup.get("tasks") or {}).get(oid) or {}
    left = _qn(sum(float(l["left"]) for l in _owed_lines(sup, oid, task)))
    return {"ok": True, "product_id": pid, "name": line["name"], "qty": _qn(qty),
            "left": left, "cleared": left <= 0,
            "task": _task_view(sid, sup, oid, task, who)}


async def short_refund_undo(sid: str, oid: str, pid: str, who: str) -> dict:
    """Возврат денег по позиции отменён: недовоз снова открыт на столько же,
    строка чек-листа возвращается."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    line = _owed_line(sup, oid, task, pid)
    if not line or float(line["refund"]) <= 0:
        return {"ok": False, "verdict": "empty"}
    now = datetime.now(timezone.utc)
    if not await db.supply_short_refund_undo(sid, oid, pid, _refunded(task, pid)):
        return {"ok": False, "verdict": "moved"}
    log.info(f"[supply] {sid}/{oid}: возврат денег отменён · {line['name']} · "
             f"{line['refund']} · {who}")
    await supply_log.add("short_refund_undo", sid, who=who, district=oid, at=now,
                         note=f"{line['name']} · {supply_log.qstr(line['refund'])}")
    sup = await db.supply_get(sid) or {}
    task = (sup.get("tasks") or {}).get(oid) or {}
    return {"ok": True, "product_id": pid, "name": line["name"], "qty": line["refund"],
            "left": _qn(sum(float(l["left"]) for l in _owed_lines(sup, oid, task))),
            "task": _task_view(sid, sup, oid, task, who)}


async def open_tasks_all() -> list:
    """Открытые задачи всех районов — для отчёта о недовозе у операторов."""
    out = []
    for sup in await db.supplies_with_open_tasks(limit=12):
        for oid, t in (sup.get("tasks") or {}).items():
            if oid not in OFFICE_IDS or t.get("done_at") or t.get("cancelled_at"):
                continue
            out.append(_task_view(sup["_id"], sup, oid, t))
    out.sort(key=lambda v: (v["district_code"], v["at"]))
    return out


# ── приёмка без сканирования ─────────────────────────────────────────────────
# Бывает, что читать коды у машины некогда: ящики забрали, поехали. Раньше на
# это был один ответ — «завершить с недобором», и он врал: бутылки есть, их
# просто не отсканировали. Теперь есть честное состояние между «взял» и
# «закрыл»: товар принят, коды не читали. Задача при этом НЕ закрывается —
# ни у неё нет done_at, ни у поставки статуса done, — а старшему это висит в
# чек-листе и раз в час приходит напоминанием, пока не досканируют всё.
#
# Досканировать может кто угодно: тот же водитель из своего списка или старший
# из приёмки. Бутылка ставится в реестр тем же task_scan — второго пути нет.
async def task_noscan(sid: str, oid: str, me: str, owner: bool = False,
                      short: dict | None = None, photo: bytes = b"", thumb: str = "") -> dict:
    """short — {lines, note}: чего не дали, одним запросом с самой отметкой
    (29 сен 2026). Двумя запросами подряд это рвалось на связи: отчёт ушёл,
    отметка нет — район не принят, а повторить нельзя, прошлый отчёт «ждёт».
    Отчёт, который уже ждёт решения, приёмке не мешает.

    photo — снимок чека базы (владелец, 30 сен 2026: «если водитель нажимает
    принять без сканирования, пусть фотографирует чек с Барракуды»). Без него
    водителю не принять; старшему из STAR — можно, он и так видит заявку."""
    sup = await db.supply_get(sid)
    if not sup or sup.get("status") != "open":
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    if task.get("cancelled_at"):
        return {"ok": False, "verdict": "cancelled"}
    if task.get("driver") != me and not owner:
        return {"ok": False, "verdict": "not_mine", "driver": task.get("driver") or ""}
    if task.get("done_at"):
        return {"ok": False, "verdict": "closed"}
    if task.get("noscan_at"):
        return {"ok": False, "verdict": "already"}
    if not owner and _prices_missing(sup, oid):
        return {"ok": False, "verdict": "prices_needed",
                "task": _task_view(sid, sup, oid, task, me)}
    if not owner and not photo:
        return {"ok": False, "verdict": "photo_needed"}
    if short and (short.get("lines") or []):
        r = await short_report(sid, oid, me, "driver" if not owner else "senior",
                               short.get("lines") or [], str(short.get("note") or ""))
        if not r.get("ok") and r.get("verdict") != "pending":
            return {"ok": False, "verdict": "short_" + str(r.get("verdict") or "")}
    now = datetime.now(timezone.utc)
    await db.supply_task_start(sid, oid, now)
    doc = await db.supply_task_noscan(sid, oid, me, now)
    if not doc:
        return {"ok": False, "verdict": "closed"}
    # Старший принял без сканирования — район остаётся районом: если он сам
    # держал задачу («Принимаю сам»), отпускаем, чтобы водитель района увидел
    # её свободной и досканировал (владелец, 21 окт 2026: товар «исчез у
    # водителя»). Своего водителя с задачи не снимаем.
    if owner and held_by_staff((doc.get("tasks") or {}).get(oid) or {}):
        await db.supply_task_release(sid, oid)
        doc = await db.supply_get(sid) or doc
    if photo:
        await db.supply_noscan_photo_set(sid, oid, photo, thumb)
        doc = await db.supply_get(sid) or doc
    try:
        import stock_routes
        stock_routes.base_drop()            # товар на полке — склад видит сразу
    except Exception:                       # noqa: BLE001
        pass
    v = _task_view(sid, doc, oid, (doc.get("tasks") or {}).get(oid) or {}, me)
    log.info(f"[supply] {sid}/{oid}: принято без сканирования · {me} · "
             f"{v['left']} шт не отсканировано")
    await supply_log.add("noscan", sid, who=me, district=oid, at=now,
                         note=f"не отсканировано {supply_log.qstr(v['left'])}")
    try:
        from owner_routes import notify_owners_force
        where = f"{OFFICE_CODES.get(oid,'')} {OFFICE_NAMES.get(oid, oid)}".strip()
        base = f" · {_md(_base_label(doc))}" if doc.get("kind") == "extra" and _base_label(doc) else ""
        text = (f"📦 *Принято без сканирования — {_md(where)}{base}*\n"
                f"{_md(me)} · {v['left']} {_plural(v['left'], 'бутылка', 'бутылки', 'бутылок')}"
                f" · {v['positions']} {_plural(v['positions'], 'позиция', 'позиции', 'позиций')}")
        if photo:
            # Чек базы и есть сообщение: по нему сверяют, что привезли.
            from owner_routes import notify_owners_photo
            import html as _html
            await notify_owners_photo("supply.noscan", "📦 <b>Принято без сканирования — "
                                      f"{_html.escape(where)}</b>{_html.escape(base)}\n"
                                      f"{_html.escape(me)} · {v['left']} "
                                      f"{_plural(v['left'], 'бутылка', 'бутылки', 'бутылок')} · чек базы",
                                      photo)
        else:
            await notify_owners_force("supply.noscan", text)
    except Exception as e:
        log.error(f"[supply] уведомление о приёмке без кодов: {e}")
    return {"ok": True, **v}


async def task_hold(sid: str, oid: str, me: str, tg_id: int, on: bool,
                    owner: bool = False, found: bool = False, home: str = "") -> dict:
    """Занять задачу под сканирование (on) или отпустить (off).

    Экран камеры шлёт это при открытии и раз в десять секунд, а при выходе —
    отпускает. Ответ «busy» значит, что задачу уже сканирует другой: экран
    показывает, кто и сколько уже внёс, а камеру не открывает."""
    sup = await db.supply_get(sid)
    if not sup:
        return {"ok": False, "verdict": "no_supply"}
    task = (sup.get("tasks") or {}).get(oid) or {}
    # Закрытый без сканирования остатка район досканируют и после закрытия.
    uns_open = _unscanned_open(sup, task, oid)
    # Район закрыт с недовозом, который ещё не внесён: старший вносит
    # найденную бутылку (task_scan) — камеру открывает и после закрытия;
    # водитель района — со своей карточки «Недовоз» (found).
    owed_open = (bool(owner) or bool(found) and _owed_driver(task, oid, me, home)) \
        and any(l["left"] > 0 for l in _owed_lines(sup, oid, task))
    late = uns_open or owed_open
    if sup.get("status") != "open" and not (late and sup.get("status") == "done"):
        return {"ok": False, "verdict": "no_supply"}
    now = datetime.now(timezone.utc)
    if not on:
        await db.supply_task_unhold(sid, oid, me)
        return {"ok": True, "hold": _hold_view({}, me, now)}
    if not _can_touch(task, me, owner) and not owed_open:
        return {"ok": False, "verdict": "not_mine", "driver": task.get("driver") or ""}
    if task.get("done_at") and not late:
        return {"ok": False, "verdict": "closed"}
    kind = "senior" if owner else "driver"
    ok, h = await db.supply_task_hold(sid, oid, me, kind, tg_id, now,
                                      now + timedelta(seconds=HOLD_SEC), closed_ok=owed_open)
    if not ok:
        return {"ok": False, "verdict": "busy", "by": (h or {}).get("who") or "",
                "kind": (h or {}).get("kind") or ""}
    # Камера открыта — район начали принимать. С этой секунды состав района
    # старшему не поправить (владелец, 16 сен 2026: «когда водитель нажал
    # «Начать сканирование», изменение заявки на его район блокируется»);
    # раньше замок ставил только первый скан, и правка успевала проскочить
    # между кнопкой и первой бутылкой. Остальные районы правятся, пока их
    # не начали. Ставится один раз; отпустить камеру замок не снимает. Район,
    # закрытый с недовозом, не «начинают»: в него вносят найденную бутылку.
    if not task.get("started_at") and not (task.get("done_at") and not uns_open):
        try:
            await db.supply_task_start(sid, oid, now)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] {sid} {oid}: начало приёмки не записано: {e}")
        await supply_log.add("started", sid, who=me, district=oid, at=now)
    return {"ok": True, "sec": HOLD_SEC,
            "hold": {"who": me, "kind": kind, "at": str(now), "live": False, "mine": True}}


async def _nocode_tasks(me: str = "") -> list:
    """[(sid, sup, oid, задача, её вид)] — принято, но ещё без кодов: район,
    принятый без сканирования и не закрытый, и район, закрытый с разрешения
    старшего с остатком без кодов (владелец, 4 ноя 2026). Только с остатком;
    в виде — строки с остатком, finished — закрыт ли. Отсюда сектор «внести
    QR коды с незавершённого приёма», заявка и чек-лист «QR код не внесён»."""
    sups = await db.supplies_with_open_tasks(limit=12)
    seen = {s.get("_id") for s in sups}
    sups += [s for s in await db.supplies_unscanned(limit=20) if s.get("_id") not in seen]
    out = []
    for sup in sups:
        sid = sup.get("_id")
        for oid, t in (sup.get("tasks") or {}).items():
            if oid not in OFFICE_IDS or t.get("cancelled_at"):
                continue
            uns = bool(t.get("unscanned_at")) and bool(t.get("done_at"))
            if not ((t.get("noscan_at") and not t.get("done_at")) or uns):
                continue
            v = _task_view(sid, sup, oid, t, me)
            if v["left"] <= 0:
                continue
            v["lines"] = [l for l in v["lines"] if l["left"] > 0]
            v["finished"] = uns
            out.append((sid, sup, oid, t, v))
    return out


async def intake_by_district(me: str = "") -> dict:
    """Что принято без кодов и ещё не отсканировано — по районам, с задачами
    и их строками. Этим живёт сектор «внести QR коды с незавершённого приёма»:
    район без такого товара там серый, с товаром — число и кто сканирует."""
    out = {oid: {"id": oid, "code": OFFICE_CODES.get(oid, ""),
                 "name": OFFICE_NAMES.get(oid, oid), "left": 0, "need": 0, "got": 0,
                 "tasks": [], "hold": {"who": "", "kind": "", "live": False, "mine": False}}
           for oid in OFFICE_IDS}
    for _sid, _sup, oid, _t, v in await _nocode_tasks(me):
        d = out[oid]
        d["tasks"].append(v)
        d["left"] += v["left"]; d["need"] += v["need"]; d["got"] += v["got"]
        if v["hold"]["live"] or v["hold"]["mine"]:
            d["hold"] = v["hold"]
    return {"districts": [out[o] for o in OFFICE_IDS],
            "now": datetime.now(timezone.utc).isoformat()}


async def nocode_qty() -> dict:
    """{(район, позиция): единиц} — принято, но ещё не внесено кодами:
    принятое без сканирования и остаток района, закрытого с разрешения
    старшего. На складе этого нет (владелец, 12 ноя 2026: «на склад зачислять
    можно только бутылки, которые уже отсканировали и приёмку завершили…
    если приняли без сканирования — эти бутылки не зачислять на склад»), а у
    магазина оно уже куплено: заявка по норме вычитает его, как заказанное
    и не забранное, — иначе купили бы дважды. Тот же список, что во «Внести
    QR коды» (_nocode_tasks).

    Пересчёт района этого не меняет: в снимок ревизии товар без кодов не
    входит, он ждёт кода здесь, пока его не внесут или не запишут недовозом.
    До 16 ноя 2026 пересчитанный район отсюда выпадал — остаток не был ни на
    складе, ни в «QR код не внесён», и заявка заказала бы его второй раз.
    Не идут сюда только бутылки, которые пересчёт унёс в снимок, пока товар
    без кодов ещё числился (stock_routes.count_holds_nocode): они в остатке и
    в долге реестра (qr_routes.unscanned_by_district), их коды — cover."""
    import stock_routes as _st
    out = {}
    for _sid, _sup, oid, t, v in await _nocode_tasks():
        if await _st.count_holds_nocode(oid, t.get("noscan_at") or t.get("unscanned_at")):
            continue
        for l in v["lines"]:
            out[(oid, l["id"])] = out.get((oid, l["id"]), 0.0) + float(l["left"])
    return out


async def nocode_line(oid: str, pid: str) -> tuple | None:
    """(поставка, район) — самая старая приёмка района, где по этой позиции
    ещё лежит товар без кодов (_nocode_tasks), или None.

    «Внести новый товар» спрашивает сюда: бутылку, которую программа и так
    ждёт с приёмки, вносят в приёмку, какой бы кнопкой ни пришли (владелец,
    14 ноя 2026: внесли «новым товаром» — остаток приёмки остался гореть, а
    бутылка легла вторым приходом). Какая бутылка первой закроет остаток —
    неважно: и остаток, и «новая» в сумме дают те же бутылки на полке."""
    best = None
    for sid, sup, o, _t, v in await _nocode_tasks():
        if o != oid or not any(l["id"] == pid and l["left"] > 0 for l in v["lines"]):
            continue
        at = str(sup.get("first_at") or sup.get("at") or "")
        if best is None or at < best[0]:
            best = (at, sid)
    return (best[1], oid) if best else None


async def nocode_by_district() -> dict:
    """{район: единиц} — то же, что nocode_qty, суммой по району: чек-лист
    «QR код не внесён», карточка «Внести / удалить товар», шапка её страницы."""
    out = {}
    for (oid, _pid), n in (await nocode_qty()).items():
        out[oid] = out.get(oid, 0.0) + n
    return {o: _qn(n) for o, n in out.items()}


async def intake_live() -> list:
    """Приёмки «без сканирования»: те, что досканируют сейчас, и закрытые с
    начала учётных суток — карточка статуса у старшего (владелец, 17 сен
    2026: «чтобы я видел статус именно этой конкретной заявки, которую он
    сейчас будет выполнять»). Закрытая не пропадает сразу: «завершено» —
    тоже статус. Если задачу открывали заново под пересканирование (поле
    rescan), в ней только те строки; иначе — все строки задачи.

    status: wait — сканов ещё нет; live — камера открыта (замок живой);
    pause — сканы были, сейчас никто не сканирует; done — закрыта.

    Район, закрытый с разрешения старшего с остатком без кодов (4 ноя 2026),
    сюда не идёт: с 4 по 12 ноя он висел тут «идущей приёмкой», пока остаток
    не отсканируют, и на «Обзоре» стояли карточки «закрыта без сканирования»
    у районов, где не хватало одного кода из двухсот (владелец, 12 ноя 2026:
    «не выноси приёмки вот сюда в обзор»). Его остаток живёт там, где и
    задано 4 ноя: в чек-листе («Остаток без сканирования») и во «Внести QR
    коды» (intake_by_district)."""
    import bizday
    start = bizday.day_start(bizday.biz_day())
    sups = await db.supplies_with_open_tasks(limit=12)
    sups += await db.supplies_since((start - timedelta(days=3)).strftime("%Y-%m-%d"), limit=40)
    iso = lambda v: v.isoformat() if v else ""
    seen, out = set(), []
    for sup in sups:
        sid = sup.get("_id")
        for oid, t in (sup.get("tasks") or {}).items():
            ns = db._dt_aware(t.get("noscan_at"))
            if (sid, oid) in seen or oid not in OFFICE_IDS or not ns or t.get("cancelled_at"):
                continue
            done = db._dt_aware(t.get("done_at"))
            if done and done < start:
                continue
            seen.add((sid, oid))
            v = _task_view(sid, sup, oid, t)
            only = set(t.get("rescan") or [])
            lines = [l for l in v["lines"] if not only or l["id"] in only]
            lines.sort(key=lambda l: l["name"])
            last = db._dt_aware(t.get("last_at"))
            if last and last < ns:
                last = None                      # скан из прежней приёмки — не этот
            got = sum(l["got"] for l in lines)
            status = ("done" if done else "live" if v["hold"]["live"]
                      else "pause" if got > 0 else "wait")
            out.append({"supply_id": sid, "district": oid, "day": v["day"],
                        "district_code": v["district_code"], "district_name": v["district_name"],
                        "driver": v["driver"], "who": v["hold"]["who"], "status": status,
                        "rescan": bool(only), "noscan_at": iso(ns), "last_at": iso(last),
                        "done_at": iso(done), "lines": lines})
    out.sort(key=lambda x: (x["status"] == "done", x["noscan_at"]))
    return out


async def pending_qty() -> dict:
    """{(район, позиция): единиц} — заказано у магазина и ещё не забрано.

    Товар уже собран на базе и ждёт водителя. Просить его второй раз — значит
    купить дважды: ровно то же правило, по которому заявка вычитает открытые
    перемещения (move_routes.pending_qty). Повод — 25 сен 2026: водители не
    успели забрать Силикон, магазин его отложил и пробил слип, а заявка
    следующего дня собиралась попросить те же 86 единиц заново.

    Принятое БЕЗ СКАНИРОВАНИЯ сюда не идёт: те бутылки уже забрали, они на
    полке. На складе их нет, пока не отсканируют (с 12 ноя 2026), и заявка
    вычитает их отдельным слагаемым — nocode_qty; считать их ещё и здесь
    значит вычесть дважды."""
    out = {}
    sups = list(await db.supplies_with_open_tasks(limit=12))
    # Свободная заявка Барракуде, высланная и ещё без ответа (владелец, 8 ноя
    # 2026): товар у магазина уже попрошен, и заявка по норме не должна просить
    # его второй раз — иначе он приедет дважды. Откажет магазин — недобор
    # останется при свободной заявке, а норма доберёт своё следующей заявкой.
    try:
        sups += await db.supplies_free_waiting()
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] свободные заявки без ответа не прочитаны: {e}")
    for sup in sups:
        for oid, t in (sup.get("tasks") or {}).items():
            if t.get("done_at") or t.get("cancelled_at") or t.get("noscan_at"):
                continue
            for it in sup.get("items") or []:
                need = float((it.get("by_district") or {}).get(oid) or 0)
                if need <= 0:
                    continue
                # Подтверждённый недовоз на базе не ждёт: его не дали. Считать
                # его «заказанным и не забранным» — значит не попросить этот
                # товар в завтрашней заявке (найдено прогоном 29 сен 2026).
                left = _need_eff(it, oid, t) - float((it.get("got") or {}).get(oid) or 0)
                if left > 1e-9:
                    out[(oid, it["id"])] = out.get((oid, it["id"]), 0.0) + left
    return out


async def _answer_to_order(day: str, items: list, asked_full: dict) -> None:
    """Переписать заявку дня по ответу магазина.

    items — что магазин даёт, по районам. asked_full — что просили: по нему
    находим позиции, которые он не дал вовсе, и ставим им ноль. Иначе они
    остались бы в заявке прежними числами, и экран показывал бы смесь
    «что просили» и «что дают»."""
    дают = {it["id"]: (it.get("by_district") or {}) for it in items}
    районы = set()
    for by in list(дают.values()) + list((asked_full or {}).values()):
        районы |= {str(k) for k in (by or {})}
    трогали = 0
    for pid in set(дают) | set(asked_full or {}):
        по_районам = дают.get(pid) or {}
        for oid in районы:
            было = float(((asked_full or {}).get(pid) or {}).get(oid) or 0)
            стало = float(по_районам.get(oid) or 0)
            if было == 0 and стало == 0:
                continue
            await db.zayavka_edit_set(day, pid, oid, стало)
            трогали += 1
    log.info(f"[supply] заявка {day} переписана по ответу магазина: {трогали} клеток")


async def noscan_tasks() -> list:
    """Что принято без кодов и ещё не отсканировано — по всем открытым
    поставкам. Этим живут чек-лист и почасовое напоминание."""
    out = []
    for sup in await db.supplies_with_open_tasks(limit=12):
        sid = sup.get("_id")
        for oid, t in (sup.get("tasks") or {}).items():
            if not t.get("noscan_at") or t.get("done_at"):
                continue
            v = _task_view(sid, sup, oid, t)
            if v["left"] <= 0:
                continue
            out.append({"supply_id": sid, "district": oid,
                        "code": v["district_code"], "name": v["district_name"],
                        "by": v["noscan_by"] or v["driver"], "at": t.get("noscan_at"),
                        "left": v["left"], "need": v["need"], "got": v["got"],
                        "positions": v["positions"],
                        "extra": v["extra"], "base": v["base"]})
    out.sort(key=lambda x: str(x["at"] or ""))
    return out


def _md(s: str) -> str:
    return str(s or "").replace("*", "").replace("_", "").replace("`", "")


async def _notify_done(sid: str, doc: dict, oid: str, me: str,
                       gaps: list, note: str, short_pending: bool = False,
                       next_draft: dict | None = None):
    """Старшему — итог приёмки. Одно сообщение на район, а не на бутылку."""
    from owner_routes import notify_owners, notify_owners_force
    task = (doc.get("tasks") or {}).get(oid) or {}
    took = int(task.get("scanned") or 0)
    uns = _qn(sum(float(q or 0) for q in (task.get("unscanned") or {}).values()))
    need = took + sum(g["gap"] for g in gaps) + uns
    where = f"{OFFICE_CODES.get(oid,'')} {OFFICE_NAMES.get(oid, oid)}".strip()
    mins = ""
    try:
        if task.get("started_at"):
            mins = f" · {int((task['done_at'] - task['started_at']).total_seconds() // 60)} мин"
    except Exception:
        pass
    base = f" · {_md(_base_label(doc))}" if doc.get("kind") == "extra" and _base_label(doc) else ""
    head = f"📥 *Приёмка — {_md(where)}{base}*\n{_md(me)} · принято {took} из {need}{mins}"
    if uns:
        # Закрыт с разрешения старшего без сканирования остатка: остаток на
        # полке без кодов, внести его — из «Внести / удалить товар».
        head += (f"\nЗавершена без сканирования: {uns} {_plural(uns, 'бутылка', 'бутылки', 'бутылок')} "
                 f"на полке без кодов · просил {_md(task.get('unscanned_by') or '')} · "
                 f"разрешил {_md(task.get('unscanned_ok_by') or me)}")
    elif task.get("noscan_at"):
        head += "\nБыло принято без сканирования — теперь коды на месте"
    # Что убирали из приёмки — в самой сводке: это обычная правка (камера
    # поймала не ту бутылку), но старший должен видеть, что именно убрали.
    убрано = {}
    for f in task.get("flags") or []:
        if f.get("kind") == "undo":
            n = f.get("product") or "—"
            убрано[n] = убрано.get(n, 0) + 1
    if убрано:
        head += "\nУбрано из приёмки: " + ", ".join(
            f"{_md(n)}{' ×' + str(k) if k > 1 else ''}" for n, k in убрано.items())
    if gaps:
        lst = "\n".join(f"• {_md(g['name'])} — {g['got']} из {g['need']}" for g in gaps[:8])
        more = f"\n…и ещё {len(gaps) - 8}" if len(gaps) > 8 else ""
        body = f"{head}\n\n*Недобор {sum(g['gap'] for g in gaps)} бутылок:*\n{lst}{more}"
        if note:
            body += f"\n\n_{_md(note)}_"
        if short_pending:
            body += "\n\nРайон закрыт, недовоз ждёт вашего решения в STAR."
        if next_draft:
            body += ("\n\nЧего не было на этой базе — в новой доп. заявке "
                     f"({next_draft['total_qty']} ед). Назовите базу в STAR: «Другие базы».")
        await notify_owners("supply.done", body)
    else:
        await notify_owners("supply.done", head + "\n\nВзято полностью.")

    # Странности идут отдельным сообщением и мимо настроек: это не сводка, а
    # повод посмотреть записи приёмки своими глазами.
    fl = task.get("flags") or []
    fast = sum(1 for f in fl if f.get("kind") == "fast_tick")
    shape = [f for f in fl if f.get("kind") == "shape"]
    undo = sum(1 for f in fl if f.get("kind") == "undo")
    parts = []
    if fast >= FAST_LIMIT:
        parts.append(f"• {fast} сканов подряд быстрее {FAST_MS/1000:g} с")
    if shape:
        parts.append(f"• {len(shape)} кодов не похожи на остальные по этой позиции")
    if undo >= UNDO_ALERT:
        parts.append(f"• убрано из приёмки: {undo} {_plural(undo, 'бутылка', 'бутылки', 'бутылок')}")
    if parts:
        await notify_owners_force(
            "supply.flag",
            f"🔍 *Приёмка требует взгляда — {_md(where)}*\n{_md(me)}\n" + "\n".join(parts))


# ── чего не хватает: то, что придётся брать не здесь ────────────────────────
# Три разные вещи с одним следствием. Магазин отказал совсем; магазин урезал;
# магазин подтвердил, но при отгрузке не дал. Для полки это одно и то же —
# бутылок нет, — но разговор с магазином по ним разный, поэтому причина едет
# рядом со строкой, а не растворяется в общей сумме.
SHORT_WHY = {"dropped": "магазин отказал", "short": "магазин урезал",
             "gap": "не выдал при отгрузке"}


async def _unmarked(sup: dict, short: dict) -> dict:
    """Немаркированные бутылки по районам: {район: {надо, внесли, осталось}}.

    Недобор едут закрывать на доп. склады. Купленное там приезжает на точку
    физически, но в базе его нет: кодов на этих бутылках наших ещё нет, и
    заводят их потом, поштучно, через «Внести товар». Между этими двумя
    моментами на полке стоит товар, которого система не видит, — и именно это
    число здесь.

    Считаем разницей, а не отдельным журналом: сколько не хватило (это уже
    посчитано) минус сколько с тех пор внесли руками. Пока внесли не всё —
    число тает само, от десяти к нулю, и ничего отмечать не надо."""
    need = {}
    for r in short.get("rows") or []:
        for oid, n in (r.get("by_district") or {}).items():
            need[oid] = need.get(oid, 0) + int(n or 0)
    if not need:
        return {}
    try:
        marked = await db.qr_marked_since(sup.get("at"), list(need.keys()))
    except Exception as e:
        log.warning(f"[supply] внесённые коды не прочитаны: {e}")
        marked = {}
    out = {}
    for oid, n in need.items():
        got = int(marked.get(oid) or 0)
        out[oid] = {"need": n, "marked": min(got, n), "left": max(0, n - got)}
    return out


async def _save_new(doc: dict, prefix: str, now) -> str:
    """Записать новую поставку под свободным номером и вернуть его.

    Номер — буква и время до секунды, а запись раньше шла заменой по номеру:
    две заявки, собранные в одну секунду (два района закрыли разом; черновик
    докупки собрался в ту же секунду, что и заявка руками), получали один
    номер, и вторая молча стирала первую (найдено фаззером приёмки, 1 окт
    2026). Теперь новая только вставляется; номер занят — добавляем букву."""
    основа = prefix + now.strftime("%y%m%d-%H%M%S")
    for хвост in [""] + list("bcdefghijklmnopqrstuvwxyz"):
        doc["_id"] = основа + хвост
        if await db.supply_insert(doc):
            return doc["_id"]
    doc["_id"] = основа + "-" + os.urandom(3).hex()
    await db.supply_save(doc)
    return doc["_id"]


async def _draft_from_extra(sup: dict, oid: str, gaps: list) -> dict | None:
    """Следующая доп. заявка из того, чего не оказалось на другой базе.

    Район доп. заявки закрыли с недобором — недостающее переходит в черновик
    новой доп. заявки. Один черновик на заявку-родителя: закрылся второй район
    — его строки ложатся в тот же черновик, пока его не отправили водителям.
    Отправили — для следующего района собирается новый. `tried_bases` — где
    уже искали: старшему не надо вспоминать, на какой базе этого не было."""
    строки = [(g["id"], g.get("name", ""), int(float(g.get("gap") or 0) + 0.5)) for g in gaps or []]
    строки = [x for x in строки if x[2] > 0]
    if not строки:
        return None
    sid = sup.get("_id") or ""
    now = datetime.now(timezone.utc)
    пробовали = list(dict.fromkeys(list(sup.get("tried_bases") or []) + [sup.get("base") or ""]))
    пробовали = [b for b in пробовали if b]
    живой = next((c for c in (await db.supplies_children([sid])).get(sid) or []
                  if c.get("status") == "draft"), None)
    doc = (await db.supply_get(живой["supply_id"])) if живой else None
    новый = not doc
    if новый:
        doc = {"at": now, "status": "draft",
               "day": sup.get("day") or "", "kind": "extra", "base": "", "source": "shortfall",
               "from_supply": sid, "tried_bases": пробовали,
               "by": sup.get("by") or 0, "by_name": "",
               "items": [], "dropped": [], "short": [], "extra": [], "unknown": [], "tasks": {}}
    items = {i["id"]: i for i in doc.get("items") or []}
    for pid, name, n in строки:
        it = items.setdefault(pid, {"id": pid, "name": name, "asked": 0, "qty": 0, "scanned": 0,
                                    "by_district": {}, "got": {}})
        it["by_district"][oid] = n                   # район закрывается один раз — не складываем
        it["got"].setdefault(oid, 0)
    tasks = {}
    for it in items.values():
        it["qty"] = it["asked"] = sum(int(v or 0) for v in it["by_district"].values())
        for o, n in it["by_district"].items():
            t = tasks.setdefault(o, {"qty": 0, "positions": 0, "scanned": 0,
                                     "driver": "", "driver_id": 0,
                                     "claimed_at": None, "started_at": None,
                                     "done_at": None, "last_at": None,
                                     "undo": 0, "note": "", "gaps": [], "flags": []})
            t["qty"] += n; t["positions"] += 1
    doc.update(items=list(items.values()), tasks=tasks, tried_bases=пробовали,
               total_qty=sum(i["qty"] for i in items.values()),
               asked_qty=sum(i["qty"] for i in items.values()), gap_qty=0)
    if новый:
        await _save_new(doc, "X", now)
        await supply_log.add("draft", doc["_id"], at=now,
                             note=f"{supply_log.what_note(doc)} · из недобора {sid}")
    else:
        await db.supply_save(doc)
    log.info(f"[supply] следующая доп. заявка {doc['_id']} из недобора {sid}/{oid}: "
             f"{len(items)} позиций, {doc['total_qty']} единиц; уже искали: {', '.join(пробовали) or '—'}")
    return {"supply_id": doc["_id"], "total_qty": doc["total_qty"], "items": len(items)}


def _shortfall(sup: dict) -> dict:
    rows = {}

    def put(pid, name, why, total, by=None):
        """total — сколько не хватает, by — куда именно, если это известно.

        Разбивка по районам есть не всегда: у заявок, выгруженных до появления
        снимка по точкам, её взять неоткуда. Терять из-за этого саму строку
        нельзя — «не хватает семи бутылок» полезно и без адреса."""
        r = rows.setdefault(pid, {"id": pid, "name": name, "why": why,
                                  "by_district": {}, "gap": 0})
        r["gap"] += max(0, int(total or 0))
        for oid, n in (by or {}).items():
            n = int(n or 0)
            if n > 0:
                r["by_district"][oid] = r["by_district"].get(oid, 0) + n
        # Позиция может недобрать дважды: магазин урезал, а остаток ещё и не
        # выдал. Причину показываем последнюю — она ближе к делу.
        if why in ("gap", "cancelled"):
            r["why"] = why

    for d in sup.get("dropped") or []:
        put(d["id"], d.get("name", ""), "dropped", d.get("asked") or 0,
            d.get("by_district"))
    for s in sup.get("short") or []:
        put(s["id"], s.get("name", ""), "short", s.get("gap") or 0,
            s.get("by_district"))
    for oid, t in (sup.get("tasks") or {}).items():
        for g in t.get("gaps") or []:
            # Бутылку недовоза нашли и внесли в эту же заявку (tasks.<район>.
            # found) — докупать её уже не надо.
            gap = _left_units(g.get("gap") or 0, _found(t, g.get("id")))
            if gap > 0:
                put(g["id"], g.get("name", ""), "gap", gap, {oid: gap})
        # Район отменили — за ним не поехали, а товар нужен по-прежнему: всё,
        # что не успели принять, идёт в недобор, как и «не выдали».
        if t.get("cancelled_at"):
            for it in sup.get("items") or []:
                need = _plan(it, oid)
                left = _left_units(need, (it.get("got") or {}).get(oid) or 0)
                if left > 0:
                    put(it["id"], it.get("name", ""), "cancelled", left, {oid: left})

    out = [r for r in rows.values() if r["gap"] > 0]
    out.sort(key=lambda r: (-r["gap"], r["name"]))
    return {"rows": out, "qty": sum(r["gap"] for r in out)}


def _cover(short: dict, children: list) -> dict:
    """Сколько из недобора уже ушло в заявки на другие базы — по цепочке
    «из какой заявки». Одну бутылку нельзя заказать дважды: мастер новой
    заявки подставляет только остаток (left), а список недобора пишет, куда
    что уже уехало. Отменённые заявки и отменённые районы в них не покрывают."""
    cov: dict = {}
    bases: dict = {}
    kids = []
    # Ребёнок покрывает всё, что просил, — и то, что в нём потом отменили или
    # не выдали: это уже ЕГО недобор, и следующая база собирается с его
    # экрана. Иначе одни и те же бутылки просили бы оба экрана разом.
    for ch in children or []:
        # Черновик, который отменили, не отправив водителям, не покрывает
        # ничего: за этим товаром никто не поехал, и своего экрана недобора у
        # него нет. Узнаём его по базе: её называют при отправке, у
        # неотправленного она пуста. Раньше он считался покрытием, и недобор
        # пропадал с экрана — «в заявке на базу», которой нет (найдено
        # фаззером приёмки, 1 окт 2026).
        if ch.get("status") == "cancelled" and not (ch.get("base") or "").strip():
            continue
        qty = 0
        for it in ch.get("items") or []:
            for oid, n in (it.get("by_district") or {}).items():
                n = int(n or 0)
                if n <= 0:
                    continue
                cov.setdefault(it["id"], {})
                cov[it["id"]][oid] = cov[it["id"]].get(oid, 0) + n
                bases.setdefault(it["id"], set()).add(ch.get("base") or "")
                qty += n
        kids.append({"supply_id": ch.get("supply_id") or ch.get("_id") or "",
                     "base": ch.get("base") or "", "status": ch.get("status") or "open",
                     "qty": qty, "at": str(ch.get("at") or "")})
    left_total = 0
    for r in short.get("rows") or []:
        c = cov.get(r["id"]) or {}
        by = r.get("by_district") or {}
        covered_by, left_by = {}, {}
        for oid, n in by.items():
            k = min(int(n or 0), int(c.get(oid) or 0))
            if k:
                covered_by[oid] = k
            if int(n or 0) - k > 0:
                left_by[oid] = int(n or 0) - k
        # В мастере товар могли переложить на другой район: остаток покрытия
        # ребёнка гасит недобор любого района, а не только своего.
        spare = sum(c.values()) - sum(covered_by.values())
        for oid in list(left_by):
            if spare <= 0:
                break
            k = min(left_by[oid], spare)
            covered_by[oid] = covered_by.get(oid, 0) + k
            left_by[oid] -= k
            spare -= k
            if not left_by[oid]:
                del left_by[oid]
        # Без разбивки по районам считаем по сумме.
        covered = sum(covered_by.values()) if by else min(r["gap"], sum(c.values()))
        r["covered"] = covered
        r["covered_by"] = covered_by
        r["left_by"] = left_by
        r["left"] = max(0, r["gap"] - covered)
        r["bases"] = sorted(b for b in bases.get(r["id"], set()) if b)
        left_total += r["left"]
    short["qty_left"] = left_total
    short["children"] = sorted(kids, key=lambda k: k["at"])
    return short


def _short_book(sup: dict, short: dict):
    """Недобор одним листом — его несут в другой магазин.

    Тот же вид, что и у заявки, но без просьбы править: это уже не переговоры,
    а список на закупку. Причина стоит колонкой — в другом магазине спросят,
    почему берём именно это."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
    from openpyxl.utils import get_column_letter

    dist = [o for o in OFFICE_IDS
            if any(r["by_district"].get(o) for r in short["rows"])]
    wb = Workbook(); ws = wb.active; ws.title = "Shortfall"
    ws.sheet_view.showGridLines = False
    white = Font(bold=True, size=11, color="FFFFFFFF"); bold = Font(bold=True, size=11)
    head_fill = PatternFill("solid", fgColor="FF1F2A37")
    num_fill = PatternFill("solid", fgColor="FF000000")
    band = PatternFill("solid", fgColor="FFEEECE1")
    sum_fill = PatternFill("solid", fgColor="FFFFFF00")
    thin = Side(style="thin"); box = Border(left=thin, right=thin, top=thin, bottom=thin)
    mid = Alignment(horizontal="center", vertical="center")

    N, I, W, D0 = 2, 3, 4, 5                   # как в заявке: кода в файле нет
    НОМЕР, _ = _nums()
    LAST = D0 + len(dist) - 1; TOT = LAST + 1
    ws.cell(row=1, column=N, value=f"Shortfall · {sup.get('day') or ''}")
    ws.cell(row=1, column=N).font = Font(bold=True, size=16)
    ws.merge_cells(start_row=1, start_column=N, end_row=1, end_column=I)
    ws.row_dimensions[1].height = 21.6

    head = [NUM_COL, ITEM_COL, "Reason"] + \
           [f"{OFFICE_CODES.get(o,'')} {DIST_EN.get(o, OFFICE_NAMES.get(o,o))}" for o in dist] + \
           [TOTAL_COL]
    for i, title in enumerate(head):
        c = ws.cell(row=3, column=N + i, value=title)
        c.alignment = mid; c.border = box
        if N + i == N:      c.fill = num_fill;  c.font = white
        elif N + i == TOT:  c.fill = sum_fill;  c.font = bold
        else:               c.fill = head_fill; c.font = white

    for n, r in enumerate(short["rows"], 1):
        i = 3 + n
        stripe = (n % 2 == 0)
        ws.cell(row=i, column=N, value=НОМЕР.get(r["id"], 0)).alignment = mid
        nm = ws.cell(row=i, column=I, value=r["name"]); nm.font = bold
        ws.cell(row=i, column=W, value=SHORT_WHY.get(r["why"], ""))
        for k, o in enumerate(dist):
            v = r["by_district"].get(o) or None
            c = ws.cell(row=i, column=D0 + k, value=v)
            c.alignment = mid; c.number_format = ZERO_BLANK
        t = ws.cell(row=i, column=TOT, value=r["gap"])
        t.font = bold; t.alignment = mid; t.fill = sum_fill
        for col in range(N, TOT + 1):
            c = ws.cell(row=i, column=col); c.border = box
            if stripe and col != TOT:
                c.fill = band
        ws.row_dimensions[i].height = 17.4

    i = 4 + len(short["rows"])
    ws.cell(row=i, column=N, value="TOTAL")
    ws.merge_cells(start_row=i, start_column=N, end_row=i, end_column=W)
    for col in range(N, TOT + 1):
        c = ws.cell(row=i, column=col)
        if col >= D0:
            o = dist[col - D0] if col <= LAST else None
            c.value = (sum(r["by_district"].get(o, 0) for r in short["rows"]) if o
                       else short["qty"]) or None
            c.number_format = ZERO_BLANK
        c.fill = sum_fill; c.font = bold; c.alignment = mid; c.border = box

    _tail(ws, i, N)

    ws.column_dimensions["A"].width = 29.55
    ws.column_dimensions[get_column_letter(N)].width = 7.11
    ws.column_dimensions[get_column_letter(I)].width = 40
    ws.column_dimensions[get_column_letter(W)].width = 22
    for col in range(D0, LAST + 1):
        ws.column_dimensions[get_column_letter(col)].width = 15
    ws.column_dimensions[get_column_letter(TOT)].width = 18.44
    ws.freeze_panes = f"{get_column_letter(D0)}4"

    buf = io.BytesIO(); wb.save(buf); buf.seek(0)
    return buf.read(), f"AMBAR-shortfall-{sup.get('day') or sup['_id']}.xlsx"


# ── деньги закупа ───────────────────────────────────────────────────────────
# Три числа поставки — просили, дали, приняли — считаются в бутылках, и по ним
# нельзя понять, дорого вышло или дёшево: пятьдесят бутылок пива и пятьдесят
# бутылок виски это разные закупы. Поэтому рядом всегда идёт цена.
#
# Цена продажная, по прайсу. Закупочной система не знает, и выдавать за неё
# выдуманную себестоимость — врать в единственной цифре, ради которой карточку
# и открывают. «По прайсу» — честная мера: она одинаковая для всех строк и
# позволяет сравнивать закупы между собой.
# Деньги заявки — ЗАКУПОЧНЫЕ, а не прайс продажи (владелец, 25 сен 2026:
# «запомни раз и навсегда: в заявке мы пишем сумму, за которую покупаем; нахуя
# мне в заявке продажная стоимость»). Раньше здесь стоял прайс, да ещё делился
# на 24 и умножался на ящики — число не значило ничего.
#
# Цена берётся за УЧЁТНУЮ ЕДИНИЦУ: у пива это ящик, и количества в поставке
# тоже в ящиках. Тот же cost_map, что считает «Закупаем» на экране заявки, —
# чтобы две цифры на соседних экранах сходились.
_COSTS: dict = {}


async def _costs_refresh() -> dict:
    global _COSTS
    try:
        import stock_value
        _COSTS = await stock_value.cost_map() or {}
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[supply] закупочные цены не прочитаны: {e}")
    return _COSTS


def _money(sup: dict) -> dict:
    c = _COSTS
    asked = confirmed = took = 0.0
    for it in (sup.get("items") or []):
        pr = float(c.get(it.get("id")) or 0)
        asked += pr * int(it.get("asked") or 0)
        confirmed += pr * int(it.get("qty") or 0)
        took += pr * sum(int(v or 0) for v in (it.get("got") or {}).values())
    # Отказы просили тоже — без них «просили» окажется меньше, чем было на
    # самом деле, и недобор в деньгах не сойдётся.
    for d in (sup.get("dropped") or []):
        asked += float(c.get(d.get("id")) or 0) * int(d.get("asked") or 0)
    return {"asked": round(asked), "confirmed": round(confirmed), "took": round(took)}


def _sup_brief(sup: dict) -> dict:
    """Строка закупа в истории. Без items и без задач целиком: список читают
    ради «когда, на сколько и чем кончилось», а весит поставка сотни строк."""
    all_tasks = sup.get("tasks") or {}
    # Отменённые районы — не в счёт: «N районов», «свободных», «принято»
    # считаются по тем, за которыми едут.
    tasks = {o: t for o, t in all_tasks.items() if not t.get("cancelled_at")}
    # Только ключи районов: в got лежат районы, а не служебные поля.
    took = _qn(sum(sum(float(v or 0) for o, v in (it.get("got") or {}).items() if o in OFFICE_IDS)
                   for it in (sup.get("items") or [])))
    return {
        "supply_id": sup.get("_id") or sup.get("supply_id") or "",
        "cancelled": len(all_tasks) - len(tasks),
        "at": str(sup.get("at") or ""), "day": sup.get("day") or "",
        "status": sup.get("status") or "open",
        "kind": sup.get("kind") or "main", "base": sup.get("base") or "",
        # Свободная заявка Барракуде: без цен, с файлом магазину и его ответом.
        "free_order": _is_free(sup),
        "sent_at": str(sup.get("sent_at") or ""), "sent_n": int(sup.get("sent_n") or 0),
        "answer_at": str(sup.get("answer_at") or ""),
        # Открыта без ответа магазина (10 дек 2026) — когда и кем.
        "opened_at": str(sup.get("opened_at") or ""),
        "by_name": sup.get("by_name") or "",
        "source": sup.get("source") or "", "from_supply": sup.get("from_supply") or "",
        # Где этот товар уже искали и не нашли — у доп. заявки, собранной из
        # недобора другой доп. заявки.
        "tried_bases": list(sup.get("tried_bases") or []),
        "cancelled_at": str(sup.get("cancelled_at") or ""),
        "asked_qty": _qn(sup.get("asked_qty") or 0),
        "total_qty": _qn(sup.get("total_qty") or 0),
        "gap_qty": _qn(sup.get("gap_qty") or 0),
        "took": took,
        "positions": len(sup.get("items") or []),
        "districts": len(tasks),
        # Сколько районов ещё можно отменить — по тому же правилу, что и сама
        # отмена: принятый и принятый без сканирования не отменяют, товар уже
        # на полке. Кнопка «Отменить заявку» смотрит сюда, а не на статус:
        # раньше она висела, пока поставка открыта, и на принятой заявке вела
        # в экран, где отменять нечего (владелец, 25 сен 2026).
        "can_cancel": sum(1 for t in tasks.values()
                          if not t.get("done_at") and not t.get("noscan_at")),
        "done": sum(1 for t in tasks.values() if t.get("done_at")),
        "free": sum(1 for t in tasks.values() if not t.get("driver") and not t.get("done_at")),
        "drivers": sorted({(t.get("driver") or "") for t in tasks.values() if t.get("driver")}),
        "money": _money(sup),
    }


async def _supply_view(sup: dict) -> dict:
    await _costs_refresh()
    sid = sup.get("_id")
    tasks = []
    for oid, t in (sup.get("tasks") or {}).items():
        v = _task_view(sid, sup, oid, t)
        fl = t.get("flags") or []
        v["flags"] = {
            "fast": sum(1 for f in fl if f.get("kind") == "fast_tick"),
            "shape": sum(1 for f in fl if f.get("kind") == "shape"),
            "undo": sum(1 for f in fl if f.get("kind") == "undo"),
        }
        v.pop("mine", None)
        tasks.append(v)
    tasks.sort(key=lambda t: OFFICE_IDS.index(t["district"])
               if t["district"] in OFFICE_IDS else 99)
    short = _shortfall(sup)
    try:
        _cover(short, (await db.supplies_children([sid])).get(sid) or [])
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[supply] дочерние заявки {sid} не прочитаны: {e}")
        _cover(short, [])
    # Откуда состав: из недобора магазина или такой-то базы.
    from_base = ""
    if sup.get("from_supply"):
        try:
            parent = await db.supply_get(sup["from_supply"]) or {}
            from_base = parent.get("base") or ("магазина" if parent else "")
        except Exception:                        # noqa: BLE001
            from_base = ""
    return {
        "supply_id": sid, "at": str(sup.get("at") or ""), "day": sup.get("day") or "",
        "from_base": from_base,
        "unmarked": await _unmarked(sup, short),
        "status": sup.get("status") or "open",
        "kind": sup.get("kind") or "main", "base": sup.get("base") or "",
        # Свободная заявка Барракуде: без цен, с файлом магазину и его ответом.
        "free_order": _is_free(sup),
        "sent_at": str(sup.get("sent_at") or ""), "sent_n": int(sup.get("sent_n") or 0),
        "answer_at": str(sup.get("answer_at") or ""),
        # Открыта без ответа магазина (10 дек 2026) — когда и кем.
        "opened_at": str(sup.get("opened_at") or ""),
        "by_name": sup.get("by_name") or "",
        "source": sup.get("source") or "", "from_supply": sup.get("from_supply") or "",
        "tried_bases": list(sup.get("tried_bases") or []),
        "closed_at": str(sup.get("closed_at") or ""),
        "created_at": str(sup.get("created_at") or ""),
        "sent_by": sup.get("sent_by") or "", "answer_n": int(sup.get("answer_n") or 0),
        "cancelled_at": str(sup.get("cancelled_at") or ""),
        "cancelled_by": sup.get("cancelled_by") or "",
        "positions": len(sup.get("items") or []),
        "money": _money(sup),
        "total_qty": sup.get("total_qty", 0), "asked_qty": sup.get("asked_qty", 0),
        "took": sum(t["got"] for t in tasks),
        "dropped": sup.get("dropped") or [], "short": sup.get("short") or [],
        "extra": sup.get("extra") or [], "unknown": sup.get("unknown") or [],
        "shortfall": short, "tasks": tasks,
        "buys": sup.get("buys") or {},
        "districts": {o: {"code": OFFICE_CODES.get(o, ""),
                          "name": OFFICE_NAMES.get(o, o)} for o in OFFICE_IDS},
    }


@require_owner
@require_owner
async def handle_own_lines(request):
    """Сразу несколько строк одного района: {district, lines:[{product_id, qty}], as}.

    Старший правит район как черновик и сохраняет одной кнопкой — водителю
    уходит одно сообщение, а не по одному на каждую цифру. Строки ложатся по
    очереди под тем же замком; район заперли посреди списка — 409 с задачей и
    числом уже лёгших строк: дальше не идём, а что легло — легло честно."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    import stock_routes
    cat = stock_routes._catalog()
    lines = []
    for raw in (body.get("lines") or [])[:200]:
        pid = str((raw or {}).get("product_id") or "").strip()
        if pid not in cat:
            return web.json_response({"error": "no_item", "product_id": pid},
                                     status=400, headers=CORS_HEADERS)
        try:
            qty = float(str((raw or {}).get("qty") or 0).replace(",", "."))
        except (TypeError, ValueError):
            return web.json_response({"error": "bad_qty"}, status=400, headers=CORS_HEADERS)
        lines.append((pid, qty))
    if not lines:
        return web.json_response({"error": "empty"}, status=400, headers=CORS_HEADERS)
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    task = (sup.get("tasks") or {}).get(oid)
    if task is None:
        return web.json_response({"error": "no_task"}, status=404, headers=CORS_HEADERS)
    who = str(body.get("as") or "").strip()[:60] or "старший"
    now = datetime.now(timezone.utc)
    # Целое или до полкоробки — зависит от заявки и товара, см. _line_qty.
    lines = [(pid, _line_qty(q, sup, cat[pid])) for pid, q in lines]
    doc, done = None, 0
    for pid, qty in lines:
        doc = await db.supply_line_set(sid, oid, pid, qty, cat[pid].get("name", ""), now)
        if not doc:
            break
        done += 1
        log.info(f"[supply] {sid} {oid}: {who} поставил {cat[pid].get('name','')} = {qty}")
    if done:
        await supply_log.add("line_edit", sid, who=who, district=oid, at=now,
                             note=", ".join(f"{cat[p].get('name', '')} {q}" for p, q in lines[:done][:3])
                                  + (" …" if done > 3 else ""))
    if done < len(lines):
        cur = await db.supply_get(sid) or sup
        t = (cur.get("tasks") or {}).get(oid) or task
        return web.json_response({"error": "district_locked", "applied": done,
                                  "task": _task_view(sid, cur, oid, t)},
                                 status=409, headers=CORS_HEADERS,
                                 dumps=lambda o: __import__("json").dumps(o, default=str))
    drv = (doc.get("tasks") or {}).get(oid, {}).get("driver")
    if drv:
        try:
            from operator_routes import tell_driver
            await tell_driver(drv, f"✏️ Заявку по {OFFICE_CODES.get(oid, oid)} обновили — "
                                   f"откройте задачу и проверьте список перед сканированием.")
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] водителю о правке не ушло: {e}")
    return web.json_response(await _supply_view(doc), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_line(request):
    """Поправить строку района: {district, product_id, qty, as}.

    До первого скана в районе состав можно менять: старший видит, что магазин
    дал, и перекладывает между районами. Начали принимать — замок, и это
    409 district_locked с текущей задачей, чтобы экран сразу показал правду."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    pid = str(body.get("product_id") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    import stock_routes
    cat = stock_routes._catalog()
    if pid not in cat:
        return web.json_response({"error": "no_item"}, status=400, headers=CORS_HEADERS)
    try:
        qty = float(str(body.get("qty") or 0).replace(",", "."))
    except (TypeError, ValueError):
        return web.json_response({"error": "bad_qty"}, status=400, headers=CORS_HEADERS)
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    task = (sup.get("tasks") or {}).get(oid)
    if task is None:
        return web.json_response({"error": "no_task"}, status=404, headers=CORS_HEADERS)
    now = datetime.now(timezone.utc)
    qty = _line_qty(qty, sup, cat[pid])
    doc = await db.supply_line_set(sid, oid, pid, qty, cat[pid].get("name", ""), now)
    if not doc:
        cur = await db.supply_get(sid) or sup
        t = (cur.get("tasks") or {}).get(oid) or task
        return web.json_response({"error": "district_locked",
                                  "task": _task_view(sid, cur, oid, t)},
                                 status=409, headers=CORS_HEADERS,
                                 dumps=lambda o: __import__("json").dumps(o, default=str))
    who = str(body.get("as") or "").strip()[:60] or "старший"
    log.info(f"[supply] {sid} {oid}: {who} поставил {cat[pid].get('name','')} = {qty}")
    await supply_log.add("line_edit", sid, who=who, district=oid, at=now,
                         note=f"{cat[pid].get('name', '')} {qty}")
    # Водитель уже взял район, но ещё не начал — скажем ему сразу, не дожидаясь
    # опроса: задача у него на экране, и лучше пусть узнает от бота, чем от
    # отказа на первом скане.
    drv = (doc.get("tasks") or {}).get(oid, {}).get("driver")
    if drv:
        try:
            from operator_routes import tell_driver
            await tell_driver(drv, f"✏️ Заявку по {OFFICE_CODES.get(oid, oid)} обновили — "
                                   f"откройте задачу и проверьте список перед сканированием.")
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[supply] водителю о правке не ушло: {e}")
    return web.json_response(await _supply_view(doc), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_one(request):
    """Одна поставка целиком. Единственная ручка набора, которая стояла без
    проверки прав: соседний список её имел, а эта — нет, и полный документ
    закупа (состав, цены, районы, имена водителей) отдавался кому угодно."""
    sup = await db.supply_get(request.match_info.get("sid") or "")
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    return web.json_response(await _supply_view(sup), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ── закупка на доп. складах ─────────────────────────────────────────────────
# Магазин дал не всё, остальное добирают на стороне — и там своя цена, каждый
# раз другая. Прайс тут не поможет: он про то, почём мы это обычно берём, а не
# почём взяли сегодня в чужом складе на другом конце города.
#
# Поэтому цена записывается руками, по строке недобора, и правится в любой
# момент: съездили, взяли дешевле, чем договаривались, — поправили. Каждая
# такая запись уходит владельцу: это деньги, потраченные вне заявки.
BUY_QUIET = 25                        # секунд тишины до письма
_BUYS: dict = {}


def _plural(n, one, few, many) -> str:
    n = abs(int(n or 0)) % 100
    d = n % 10
    if 10 < n < 20: return many
    if 1 < d < 5:   return few
    if d == 1:      return one
    return many


async def _buy_send(key) -> None:
    import asyncio
    try:
        await asyncio.sleep(BUY_QUIET)
    except asyncio.CancelledError:
        return
    st = _BUYS.pop(key, None)
    if not st or not st["items"]:
        return
    try:
        from owner_routes import notify_owners_force
    except Exception as e:                       # noqa: BLE001
        log.error(f"[supply] письмо о закупке не отправлено: {e}")
        return
    import stock_routes as SR
    день = st["day"]
    когда = "" if день == SR._biz_day() else f" за {день}"
    строки = [f"💵 *Закупка на доп. складе{_md(когда)}*", _md(st["who"]), ""]
    for it in st["items"][:30]:
        if it["price"] <= 0:
            строки.append(f"• {_md(it['name'])} — цена убрана")
            continue
        сумма = round(it["price"] * max(1, it["qty"]))
        строка = (f"• {_md(it['name'])} — {it['qty']} "
                  f"{_plural(it['qty'], 'бутылка', 'бутылки', 'бутылок')}"
                  f" × {_money_str(it['price'])} = {_money_str(сумма)} AED")
        if it.get("was") is not None:
            строка += f" (было {_money_str(it['was'])})"
        строки.append(строка)
    if len(st["items"]) > 30:
        строки.append(f"…и ещё {len(st['items']) - 30}")
    итого = sum(round(i["price"] * max(1, i["qty"])) for i in st["items"] if i["price"] > 0)
    if итого:
        строки += ["", f"*Итого {_money_str(итого)} AED*"]
    try:
        await notify_owners_force("supply.buy", "\n".join(строки))
    except Exception as e:                       # noqa: BLE001
        log.error(f"[supply] письмо о закупке не ушло: {e}")


def _money_str(v) -> str:
    v = float(v or 0)
    return str(int(v)) if abs(v - int(v)) < 0.005 else f"{v:.2f}".rstrip("0").rstrip(".")


def _buy_note(key, who: str, day: str, item: dict) -> None:
    import asyncio
    st = _BUYS.setdefault(key, {"who": who or "—", "day": day, "items": [], "task": None})
    if who:
        st["who"] = who
    # Одну и ту же позицию правят по два раза подряд, подбирая число: в письме
    # должна остаться последняя цена, а не обе.
    st["items"] = [x for x in st["items"] if x["id"] != item["id"]] + [item]
    if st["task"]:
        st["task"].cancel()
    st["task"] = asyncio.create_task(_buy_send(key))


@require_owner
async def handle_buy(request):
    """Записать или поправить закупочную цену позиции, взятой на доп. складе.

    Пустая цена стирает запись: человек ошибся строкой, и «ноль AED» — это не
    то же самое, что «не покупали»."""
    sid = request.match_info.get("sid") or ""
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    pid = str(body.get("product_id") or "").strip()
    try:
        price = round(float(body.get("price") or 0), 2)
    except (TypeError, ValueError):
        price = 0.0
    try:
        qty = int(body.get("qty") or 0)
    except (TypeError, ValueError):
        qty = 0
    who = str(body.get("as") or "").strip()[:40]
    # Та же запись, что у водителя по приезду на базу (buy_set): у доп.
    # заявки цена вписывается на каждую позицию состава и уходит в стоимость
    # склада (stock_value.cost_map читает buys всех поставок).
    r = await buy_set(sup, pid, price, qty, who, int(request.get("owner_id") or 0))
    if not r["ok"]:
        return web.json_response({"error": r["error"]},
                                 status=500 if r["error"] == "not_saved" else 400, headers=CORS_HEADERS)
    sup = await db.supply_get(sid)
    return web.json_response({"ok": True, "buys": (sup or {}).get("buys") or {}},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_release(request):
    """Снять задачу с водителя: взял и не поехал.

    Не удаляем принятое — только освобождаем задачу. Бутылки, которые он уже
    отсканировал, физически существуют и в остатке остаются."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    был = (((await db.supply_get(sid)) or {}).get("tasks") or {}).get(oid) or {}
    ok = await db.supply_task_release(sid, oid)
    if ok:
        log.info(f"[supply] {sid}/{oid}: задача снята владельцем")
        await supply_log.add("released", sid, who=был.get("driver") or "", district=oid,
                             note=f"снял {_owner_name(request, body)}")
        # Задача, пропавшая из приложения без слова, выглядит как сбой. Тому,
        # с кого сняли, говорим — и что принятое им осталось на месте.
        if был.get("driver"):
            try:
                import pay_notify as _pn
                где = f"{OFFICE_CODES.get(oid, '')} {OFFICE_NAMES.get(oid, oid)}".strip()
                n = int(был.get("scanned") or 0)
                await _pn.tell_safe(был["driver"], f"📦 Приёмку {где} с вас снял старший."
                                    + (f" Принятое вами ({n}) остаётся в приёмке." if n else ""),
                                    parse_mode=None)
            except Exception as e:                       # noqa: BLE001
                log.warning(f"[supply] о снятой задаче не сказали: {e}")
    return web.json_response({"ok": ok}, headers=CORS_HEADERS)


@require_owner
async def handle_draft_confirm(request):
    """Подтвердить черновик докупки: назвать базу и отправить водителям.

    body: {base, as?}. Черновик до этого момента живёт только в панели —
    водителям видны лишь открытые поставки. Подтверждение переводит его в
    open, и задачи по районам появляются в приложении в ту же секунду.

    Базу спрашиваем обязательно: «докупить на другой базе» без имени базы
    водителю ничего не говорит, а в истории через неделю не отличить одну
    поездку от другой.
    """
    sid = request.match_info.get("sid") or ""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    if (sup.get("status") or "") != "draft":
        return web.json_response({"error": "not_draft", "status": sup.get("status")},
                                 status=409, headers=CORS_HEADERS)
    base = str(body.get("base") or "").strip()[:60]
    if not base:
        return web.json_response({"error": "no_base"}, status=400, headers=CORS_HEADERS)
    if not (sup.get("items") or []):
        return web.json_response({"error": "nothing"}, status=400, headers=CORS_HEADERS)
    who = _owner_name(request, body)
    await db.supply_set(sid, {"status": "open", "base": base, "by_name": who,
                              "confirmed_at": datetime.now(timezone.utc)},
                        only_open=False)
    log.info(f"[supply] черновик докупки {sid} подтверждён: база «{base}», {who}")
    await supply_log.add("confirmed", sid, who=who, note=base)
    try:
        from owner_routes import notify_owners
        where = " · ".join(f"{OFFICE_CODES.get(o, o)} {t['qty']}"
                           for o, t in (sup.get("tasks") or {}).items())
        await notify_owners("supply.done",
                            f"🏬 *Докупка на другой базе — {_md(base)}*\n{_md(who)} · "
                            f"{sup.get('total_qty', 0)} единиц, {len(sup.get('items') or [])} категорий"
                            f"\n{_md(where)}")
    except Exception as e:
        log.error(f"[supply] уведомление о подтверждении докупки: {e}")
    return web.json_response({"ok": True, "supply_id": sid, "base": base},
                             headers=CORS_HEADERS)


@require_owner
async def handle_base_set(request):
    """POST /api/owner/supply/{sid}/base {base, as?} — назвать базу по факту.

    Заявку на другую базу собирают, ещё не зная, где купят (владелец, 1 ноя
    2026: пресеты «Не знаем» / «Где найдём» вместо названия), а где купили на
    самом деле — вписывают потом, хоть после приёмки, и это не обязательно.
    Только kind=extra, кроме отменённой. Цены, записанные при старом имени
    базы (db.base_prices), переезжают под новое; у следующей доп. заявки из
    её недобора «где уже искали» тоже переписывается.
    """
    sid = request.match_info.get("sid") or ""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    if (sup.get("kind") or "main") != "extra":
        return web.json_response({"error": "not_extra"}, status=403, headers=CORS_HEADERS)
    # Свободная заявка — всегда Барракуде: переименовать её в другую базу
    # значило бы потерять ответ магазина и прайс.
    if _is_free(sup):
        return web.json_response({"error": "free_order"}, status=403, headers=CORS_HEADERS)
    if (sup.get("status") or "") == "cancelled":
        return web.json_response({"error": "cancelled"}, status=409, headers=CORS_HEADERS)
    base = re.sub(r"\s+", " ", str(body.get("base") or "")).strip()[:60]
    if not base:
        return web.json_response({"error": "no_base"}, status=400, headers=CORS_HEADERS)
    old = sup.get("base") or ""
    if base != old:
        await db.supply_base_rename(sid, old, base)
        if _base_key(old) != _base_key(base):
            try:
                await db.base_price_rekey(_base_key(old), _base_key(base), base, sid)
            except Exception as e:                       # noqa: BLE001
                log.warning(f"[supply] цены базы не переехали: {e}")
        log.info(f"[supply] база заявки {sid}: «{old}» → «{base}» · {_owner_name(request, body)}")
        await supply_log.add("base", sid, who=_owner_name(request, body), note=f"{old or '—'} → {base}")
    return web.json_response({"ok": True, "supply_id": sid, "base": base}, headers=CORS_HEADERS)


@require_owner
async def handle_cancel(request):
    """Отменить заявку: магазин не привёз, поехали в другой, передумали.

    Отмена не удаляет поставку и ничего не отматывает назад. Она снимает её с
    водителей — задачи из отменённой заявки в приложении не показываются, — и
    оставляет запись в истории: «была, отменили тогда-то». Удалять было бы
    удобнее ровно один раз, а через месяц на вопрос «куда делся тот день»
    ответить стало бы нечем.

    Принятое остаётся принятым. Бутылка, которую водитель уже отсканировал,
    физически стоит на полке, и снимать её с остатка задним числом значит
    создать недостачу там, где всё в порядке. Поэтому если по заявке уже
    что-то приняли, отмена требует подтверждения: body {force: true}."""
    sid = request.match_info.get("sid") or ""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404,
                                 headers=CORS_HEADERS)
    st = sup.get("status") or "open"
    # Черновик докупки отменяется целиком и без разговоров: водителям он не
    # показывался, принимать по нему нечего.
    # Свободная заявка Барракуде до ответа магазина (wait) — так же: водителям
    # её не показывали, принимать по ней нечего (владелец, 8 ноя 2026).
    if st in ("draft", "wait"):
        await db.supply_set(sid, {"status": "cancelled",
                                  "cancelled_at": datetime.now(timezone.utc),
                                  "cancelled_by": _owner_name(request, body)},
                            only_open=False)
        log.info(f"[supply] {'черновик докупки' if st == 'draft' else 'свободная заявка без ответа'} {sid} — отмена")
        await supply_log.add("supply_cancelled", sid, who=_owner_name(request, body),
                             note="черновик" if st == "draft" else "до ответа магазина")
        return web.json_response({"ok": True, "cancelled": st}, headers=CORS_HEADERS)
    if st != "open":
        # Уже закрыта или уже отменена — второе нажатие ничего не меняет.
        return web.json_response({"error": "not_open", "status": st},
                                 status=409, headers=CORS_HEADERS)
    tasks = sup.get("tasks") or {}
    # Отменить можно и часть заявки — районы, за которыми не едем: body
    # {districts: [...]}. Без списка — вся заявка. Принятый район отменить
    # нельзя: он уже на полке; уже отменённый — второй раз нечего.
    asked = [str(o) for o in (body.get("districts") or [])]
    want = [o for o in asked if o in tasks]
    partial = bool(asked)
    if partial and not want:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    # Принятый район не отменяют, принятый без сканирования — тоже: товар
    # уже на полке, ему осталось только досканироваться.
    targets = [o for o in (want if partial else list(tasks))
               if not tasks[o].get("done_at") and not tasks[o].get("cancelled_at")
               and not tasks[o].get("noscan_at")]
    if not targets:
        return web.json_response({"error": "nothing_to_cancel"}, status=409,
                                 headers=CORS_HEADERS)
    # Единицами, не целыми: принятые полкоробки пива — тоже принятое. Раньше
    # int(0.5) давал ноль, и район с одним кодом пива отменялся без вопроса
    # (найдено фаззером приёмки, 1 окт 2026).
    took = _qn(sum(sum(float(v or 0) for o, v in (it.get("got") or {}).items() if o in targets)
                   for it in (sup.get("items") or [])))
    if took and not body.get("force"):
        return web.json_response({"error": "already_taken", "took": took},
                                 status=409, headers=CORS_HEADERS)
    now = datetime.now(timezone.utc).isoformat()
    who = str(body.get("as") or "")[:60]
    # Задачи освобождаем: водитель не должен увидеть в списке отменённое, а
    # если он держал её взятой — она просто исчезнет, и это правильно. Пишем
    # по одному району и точечно: соседний район могут сканировать в эту же
    # секунду, и переписывать документ целиком значило бы откатить их скан.
    told, done_now = [], []
    for o in targets:
        if not await db.supply_task_cancel(sid, o, who, now):
            continue                             # успели принять или отменить раньше
        done_now.append(o)
        if tasks[o].get("driver"):
            told.append((tasks[o]["driver"], o))
        await supply_log.add("cancelled", sid, who=who or "старший", district=o)
    targets = done_now
    if not targets:
        return web.json_response({"error": "nothing_to_cancel"}, status=409,
                                 headers=CORS_HEADERS)
    try:
        import stock_routes
        stock_routes.base_drop()            # отменённый район — его товар со склада уходит сразу
    except Exception:                       # noqa: BLE001
        pass
    sup = await db.supply_get(sid) or sup
    tasks = sup.get("tasks") or {}
    left = [o for o, t in tasks.items() if not t.get("done_at") and not t.get("cancelled_at")]
    if not left:
        # Ехать больше некуда. Если что-то принято — приём закончен, иначе
        # заявка отменена целиком: это разные записи в истории.
        if any(t.get("done_at") for t in tasks.values()):
            sup["status"] = "done"
            await db.supply_set(sid, {"status": "done", "done_at": now})
            await supply_log.add("supply_done", sid, who=who or "старший", note="остальные районы отменены")
        else:
            sup["status"] = "cancelled"
            await db.supply_set(sid, {"status": "cancelled", "cancelled_at": now,
                                      "cancelled_by": who})
            await supply_log.add("supply_cancelled", sid, who=who or "старший")
    # Задача, исчезнувшая из приложения без слова, — это повод приехать в
    # магазин и не понять, что происходит. Кто держал её взятой, узнаёт первым.
    await _cancel_tell(told, whole=not partial)
    log.info(f"[supply] {sid}: отменено {'всё' if not partial else ', '.join(targets)} "
             f"({who or '—'}), принято до отмены: {took}, статус {sup['status']}")
    return web.json_response({"ok": True, "supply_id": sid, "status": sup["status"],
                              "cancelled": targets, "took": took},
                             headers=CORS_HEADERS)


async def _cancel_tell(drivers: list, whole: bool = True):
    """Сказать водителям, что заявку (или их район) отменили.
    drivers — пары (имя, район)."""
    if not drivers:
        return
    try:
        import config_staff as _staff
        from api_server import tg_send
        token = os.getenv("DRIVER_BOT_TOKEN", "")
        if not token:
            return
        by: dict = {}
        for name, oid in drivers:
            by.setdefault(name, []).append(OFFICE_NAMES.get(oid, oid))
        for name, where in sorted(by.items()):
            tid = _staff.DRIVER_IDS.get(name)
            if not tid:
                continue
            text = ("Заявка на сегодня отменена — в магазин не едем.\n"
                    "Задача пропала из приложения, это не сбой." if whole else
                    f"Приёмка на {', '.join(where)} отменена — за этим районом не "
                    "едем.\nЗадача пропала из приложения, это не сбой.")
            await tg_send(token, tid, text, parse_mode=None)
    except Exception as e:
        log.warning(f"[supply] про отмену водителям не ушло: {e}")


@require_owner
async def handle_short_export(request):
    sup = await db.supply_get(request.match_info.get("sid") or "")
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    short = _shortfall(sup)
    if not short["rows"]:
        return web.json_response({"error": "nothing_missing"}, status=400,
                                 headers=CORS_HEADERS)
    raw, name = _short_book(sup, short)
    return web.Response(body=raw, headers={
        **CORS_HEADERS,
        "Content-Type": "application/vnd.openxmlformats-officedocument."
                        "spreadsheetml.sheet",
        "Content-Disposition": f'attachment; filename="{name}"'})


@require_owner
async def handle_short_send(request):
    sup = await db.supply_get(request.match_info.get("sid") or "")
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    short = _shortfall(sup)
    if not short["rows"]:
        return web.json_response({"error": "nothing_missing"}, status=400,
                                 headers=CORS_HEADERS)
    raw, name = _short_book(sup, short)
    ok, err = await _send_doc(request.get("owner_id") or 0, raw, name,
                              f"Заказать на доп. складах · {short['qty']} бутылок")
    if not ok:
        return web.json_response({"error": err}, status=502, headers=CORS_HEADERS)
    return web.json_response({"ok": True, "file": name, "qty": short["qty"]},
                             headers=CORS_HEADERS)


async def _send_doc(chat_id: int, raw: bytes, name: str, caption: str):
    """Файл владельцу в переписку — оттуда его пересылают дальше."""
    from api_server import _aiohttp
    from owner_routes import OWNER_BOT_TOKEN
    if not OWNER_BOT_TOKEN:
        return False, "no_bot"
    form = _aiohttp.FormData()
    form.add_field("chat_id", str(chat_id))
    form.add_field("caption", caption)
    form.add_field("document", raw, filename=name,
                   content_type="application/vnd.openxmlformats-officedocument."
                                "spreadsheetml.sheet")
    url = f"https://api.telegram.org/bot{OWNER_BOT_TOKEN}/sendDocument"
    try:
        async with _aiohttp.ClientSession(
                timeout=_aiohttp.ClientTimeout(total=30)) as sess:
            async with sess.post(url, data=form) as r:
                res = await r.json()
    except Exception as e:
        log.error(f"[supply] отправка файла: {e}")
        return False, "send_failed"
    if not res.get("ok"):
        log.error(f"[supply] телеграм отказал: {res.get('description')}")
        return False, "telegram"
    # Тот же реестр: файл лёг владельцу в переписку — значит, штора должна его
    # убрать. Иначе документ с заявкой оставался бы в чате после «тетриса».
    try:
        from api_server import _remember_owner_msg
        await _remember_owner_msg(OWNER_BOT_TOKEN, chat_id, res)
    except Exception as e:
        log.debug(f"[supply] реестр файла: {e}")
    return True, ""


# ── приёмка руками старшего ──────────────────────────────────────────────────
#
# Забрать заказ из магазина может не только водитель. Бывает, что везти некому:
# смена не открыта, район без человека, или старший всё равно едет мимо. Раньше
# этого пути не было вовсе — взять район, отсканировать и закрыть умел только
# водитель, и всё это стояло за проверкой «ты водитель».
#
# Здесь тот же путь и та же работа: суть лежит в task_scan / task_undo /
# task_finish, и им всё равно, чьё имя пришло. Разница только в том, кто
# спрашивает. Второй реализации приёмки не появилось — появился второй вход.
#
# Водители видят такую задачу занятой, с именем старшего: иначе двое поедут за
# одним ящиком.
def _owner_name(request, body: dict) -> str:
    """Кем подписан старший. Имя приходит с экрана — тем же полем «as», что и
    во всех решениях владельца; без него человек в задаче остался бы безымянным
    и водитель не понял бы, кто её забрал."""
    return str((body or {}).get("as") or "").strip()[:60] or "старший"


@require_owner
async def handle_own_tasks(request):
    """Все районы одной поставки глазами старшего: кто взял, сколько принято."""
    sid = request.match_info.get("sid") or ""
    sup = await db.supply_get(sid)
    if not sup:
        return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    я = str(request.query.get("as") or "").strip()[:60] or "старший"
    строки = [_task_view(sid, sup, oid, task, я)
              for oid, task in (sup.get("tasks") or {}).items()]
    строки.sort(key=lambda t: (bool(t.get("done_at")), t.get("district_code") or ""))
    return web.json_response({"supply_id": sid, "status": sup.get("status") or "",
                              "tasks": строки}, headers=CORS_HEADERS)


@require_owner
async def handle_own_claim(request):
    """Взять район на себя. Достаётся одному — кто нажал первым."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    я = _owner_name(request, body)
    ok, task = await db.supply_task_claim(sid, oid, я,
                                          int(request.get("owner_id") or 0),
                                          datetime.now(timezone.utc), staff=True)
    if not ok:
        return web.json_response({"ok": False, "error": "taken",
                                  "driver": (task or {}).get("driver") or ""},
                                 status=409, headers=CORS_HEADERS)
    log.info(f"[supply] {я} взял приёмку {sid}/{oid} на себя")
    await supply_log.add("claimed", sid, who=я, district=oid, note="сам")
    sup = await db.supply_get(sid)
    return web.json_response(
        _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, я),
        headers=CORS_HEADERS)


@require_owner
async def handle_own_assign(request):
    """Назначить район водителю: {district, driver, as}.

    Тот же захват, что «взять на себя», только имя — водителя из штата: у него
    задача появится в «Моей приёмке», как если бы он взял её сам. Занятый
    район не переназначаем молча — 409 с именем, сперва «Снять с водителя».
    Водителю уходит сообщение в бот."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    name = str(body.get("driver") or "").strip()[:60]
    import config_staff as _staff
    if name not in set(_staff.driver_names()):
        return web.json_response({"error": "unknown_driver"}, status=400, headers=CORS_HEADERS)
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    ok, task = await db.supply_task_claim(sid, oid, name, int(_staff.DRIVER_IDS.get(name) or 0),
                                          datetime.now(timezone.utc))
    if not ok:
        return web.json_response({"ok": False, "error": "taken",
                                  "driver": (task or {}).get("driver") or ""},
                                 status=409, headers=CORS_HEADERS)
    кто = _owner_name(request, body)
    log.info(f"[supply] {кто} назначил {name} на приёмку {sid}/{oid}")
    await supply_log.add("assigned", sid, who=name, district=oid, note=f"назначил {кто}")
    sup = await db.supply_get(sid) or {}
    try:
        # Тем же путём, что штрафы: скрытый режим, реестр сообщений, тест-водитель.
        import pay_notify as _pn
        base = f" · {sup.get('base')}" if (sup.get("kind") or "main") == "extra" and sup.get("base") else ""
        await _pn.tell_safe(name, f"📦 Вам назначили приёмку: {OFFICE_CODES.get(oid, oid)} "
                                  f"{OFFICE_NAMES.get(oid, '')}{base}. Откройте «Товар» в приложении.",
                            parse_mode=None)
    except Exception as e:                                   # noqa: BLE001
        log.warning(f"[supply] водителю о назначении не ушло: {e}")
    return web.json_response(
        _task_view(sid, sup, oid, (sup.get("tasks") or {}).get(oid) or {}, кто),
        headers=CORS_HEADERS, dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_release(request):
    """Отдать район обратно: не еду."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    sid = request.match_info.get("sid") or ""
    oid = str(body.get("district") or "").strip()
    ok = await db.supply_task_release(sid, oid, _owner_name(request, body))
    if ok:
        await supply_log.add("released", sid, who=_owner_name(request, body), district=oid)
    return web.json_response({"ok": ok}, headers=CORS_HEADERS)


@require_owner
async def handle_own_scan(request):
    """Одна бутылка в приёмку."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = re.sub(r"\s+", "", str(body.get("code") or ""))[:120]
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    res = await task_scan(request.match_info.get("sid") or "",
                          str(body.get("district") or "").strip(),
                          str(body.get("product_id") or "").strip(),
                          code, _owner_name(request, body),
                          int(request.get("owner_id") or 0),
                          str(body.get("at_dev") or ""), owner=True,
                          found=bool(body.get("found")))
    return web.json_response(res, headers=CORS_HEADERS)


@require_owner
async def handle_own_undo(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = await task_undo(request.match_info.get("sid") or "",
                          str(body.get("district") or "").strip(),
                          re.sub(r"\s+", "", str(body.get("code") or ""))[:120],
                          _owner_name(request, body), owner=True)
    return web.json_response(res, headers=CORS_HEADERS)


@require_owner
async def handle_own_finish(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = await task_finish(request.match_info.get("sid") or "",
                            str(body.get("district") or "").strip(),
                            _owner_name(request, body),
                            str(body.get("note") or ""), owner=True)
    return web.json_response(res, headers=CORS_HEADERS)


@require_owner
async def handle_own_short(request):
    """POST {district, ok, as} — решение по отчёту о недовозе."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = await short_decide(request.match_info.get("sid") or "",
                             str(body.get("district") or "").strip(),
                             bool(body.get("ok")), _owner_name(request, body))
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_finreq(request):
    """POST {district, ok, as} — решение по просьбе завершить приёмку без
    сканирования остатка (владелец, 4 ноя 2026)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    res = await fin_decide(request.match_info.get("sid") or "", oid,
                           bool(body.get("ok")), _owner_name(request, body))
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_unscanned_short(request):
    """POST {district, product_id?, as} — остаток закрытого района магазин не
    дал: недовоз вместо «QR код не внесён» (владелец, 14 ноя 2026)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    res = await unscanned_short(request.match_info.get("sid") or "", oid,
                                str(body.get("product_id") or "").strip(),
                                _owner_name(request, body))
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_prices_file(request):
    """POST /api/owner/supply/prices (multipart file) — файл магазина только
    ради цен: что он написал в «Price, AED» против нашей закупочной. Поставку
    не трогает — для файла, который уже загружали как ответ."""
    from openpyxl import load_workbook
    reader = await request.multipart()
    field = await reader.next()
    if field is None or field.name != "file":
        return web.json_response({"error": "file_required"}, status=400, headers=CORS_HEADERS)
    raw = await field.read(decode=False)
    if not raw:
        return web.json_response({"error": "empty_file"}, status=400, headers=CORS_HEADERS)
    try:
        wb = load_workbook(io.BytesIO(raw), data_only=True)
    except Exception as e:                           # noqa: BLE001
        return web.json_response({"error": "not_xlsx", "detail": str(e)[:120]},
                                 status=400, headers=CORS_HEADERS)
    ws = wb[SHEET_MAIN] if SHEET_MAIN in wb.sheetnames else wb.worksheets[0]
    hdr_row, cols = _header_row(ws)
    if not hdr_row:
        return web.json_response({"error": "no_key_column", "need": NUM_COL},
                                 status=400, headers=CORS_HEADERS)
    if PRICE_COL not in cols:
        return web.json_response({"error": "no_price_column"}, status=400, headers=CORS_HEADERS)
    import stock_value
    prices = _file_prices(ws, hdr_row, cols, _catalog_by_id())
    changes = await stock_value.price_changes(prices)
    await stock_value.price_proposals_add(changes, "")
    log.info(f"[supply] цены из файла: строк {len(prices)}, отличий {len(changes)}")
    return web.json_response({"ok": True, "rows": len(prices), "changes": changes,
                              "proposals": await stock_value.price_proposals_pending()},
                             headers=CORS_HEADERS)


@require_owner
async def handle_own_noscan(request):
    """Товар забрали, коды не читали — задача остаётся открытой."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = await task_noscan(request.match_info.get("sid") or "",
                            str(body.get("district") or "").strip(),
                            _owner_name(request, body), owner=True)
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_noscan_photo(request):
    """GET /api/owner/supply/{sid}/noscan-photo?district= — чек базы, снятый
    водителем при приёмке без сканирования."""
    img = await db.supply_noscan_photo(request.match_info.get("sid") or "",
                                       str(request.query.get("district") or "").strip())
    if not img:
        return web.json_response({"error": "no_photo"}, status=404, headers=CORS_HEADERS)
    ctype = "image/png" if img[:2] == b"\x89P" else "image/jpeg"
    return web.Response(body=img, content_type=ctype,
                        headers={**CORS_HEADERS, "Cache-Control": "private, max-age=3600"})


@require_owner
async def handle_own_hold(request):
    """Занять задачу под сканирование или отпустить: {district, on, as}."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    res = await task_hold(request.match_info.get("sid") or "",
                          str(body.get("district") or "").strip(),
                          _owner_name(request, body), int(request.get("owner_id") or 0),
                          bool(body.get("on", True)), owner=True)
    return web.json_response(res, headers=CORS_HEADERS)


@require_owner
async def handle_own_intake_live(request):
    """Статус приёмок «без сканирования» — карточка на «Обзоре» и её страница."""
    return web.json_response({"tasks": await intake_live(),
                              "now": datetime.now(timezone.utc).isoformat()},
                             headers=CORS_HEADERS)


@require_owner
async def handle_own_short_open(request):
    """GET /api/owner/supply/short-open — недовоз по заявкам, который ещё не
    внесён: страница строки чек-листа «Недовоз по заявке»."""
    me = str(request.query.get("as") or "").strip()[:60] or "старший"
    return web.json_response({"tasks": await short_open_tasks(me),
                              "now": datetime.now(timezone.utc).isoformat()},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_short_refund(request):
    """POST {district, product_id, undo?, as} — недовоз позиции закрытого
    района закрыт без бутылки: магазин вернул деньги; undo — отмена
    (вопрос владельцу и его «Да, добавить», 11 дек 2026)."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    oid = str(body.get("district") or "").strip()
    if oid not in OFFICE_IDS:
        return web.json_response({"error": "bad_district"}, status=400, headers=CORS_HEADERS)
    fn = short_refund_undo if body.get("undo") else short_refund
    res = await fn(request.match_info.get("sid") or "", oid,
                   str(body.get("product_id") or "").strip(), _owner_name(request, body))
    return web.json_response(res, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_own_intake(request):
    """Незавершённый приём по районам — для «Внести / удалить товар»."""
    me = str(request.query.get("as") or "").strip()[:60] or "старший"
    return web.json_response(await intake_by_district(me), headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ── закупка на других базах ─────────────────────────────────────────────────
# Магазин дал не всё — за остальным едут на другую базу. Заявку туда старший
# собирает сам, без файла: назвал базу, отметил, что и куда. Дальше это
# обычная поставка с теми же задачами по районам: район берёт водитель или
# сам старший, бутылки принимают сканером, недобор считается сам. Отличие
# одно — kind=extra: водителю такая заявка показана отдельным списком, а
# основной путь закупки на хабе её не считает своей.
@require_owner
async def handle_extra_create(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    # Свободная заявка Барракуде (владелец, 8 ноя 2026): {free: true} — тот же
    # мастер и тот же документ, что у заявки на другую базу, но база — всегда
    # Барракуда, количества целые (магазин полкоробки не отгружает), цен нет —
    # берём по прайсу, как по основной. Рождается в статусе wait: водителям
    # не видна, пока магазин не ответит файлом (handle_import ?sid=).
    free = bool(body.get("free"))
    base = FREE_BASE if free else re.sub(r"\s+", " ", str(body.get("base") or "")).strip()[:60]
    if not base:
        return web.json_response({"error": "no_base"}, status=400, headers=CORS_HEADERS)
    cat = _catalog_by_id()
    import stock_routes as SR
    items, tasks = [], {}
    for row in body.get("items") or []:
        if not isinstance(row, dict):
            continue
        pid = str(row.get("id") or "").strip()
        p = cat.get(pid)
        if not p or any(i["id"] == pid for i in items):
            continue
        by = {}
        # Пиво — коробками до половины (на коробке два кода, каждый —
        # полкоробки; владелец, 8 ноя 2026), остальное — целыми бутылками.
        # Магазину — только целыми: полкоробки он не отгружает.
        half = SR._unit(p) > 1 and not free
        for oid, n in (row.get("by_district") or {}).items():
            try:
                n = float(str(n).replace(",", "."))
            except (TypeError, ValueError):
                n = 0.0
            n = _qn(n) if half else int(n + 0.5) if n > 0 else 0
            if oid in OFFICE_IDS and n > 0:
                by[oid] = min(n, 9999)
        if not by:
            continue
        qty = _qn(sum(by.values()))
        items.append({"id": pid, "name": p.get("name", ""),
                      "asked": qty, "qty": qty, "scanned": 0,
                      "by_district": by, "got": {o: 0 for o in by}})
        for oid, n in by.items():
            t = tasks.setdefault(oid, {"qty": 0, "positions": 0, "scanned": 0,
                                       "driver": "", "driver_id": 0,
                                       "claimed_at": None, "started_at": None,
                                       "done_at": None, "last_at": None,
                                       "undo": 0, "note": "", "gaps": [], "flags": []})
            t["qty"] = _qn(t["qty"] + n)
            t["positions"] += 1
    if not items:
        return web.json_response({"error": "nothing"}, status=400, headers=CORS_HEADERS)
    now = datetime.now(timezone.utc)
    who = _owner_name(request, body)
    # Откуда взялся состав: «shortfall» — подставлен из недобора заявки
    # магазину (магазин дал не всё), «norm» — из расчёта «чего не хватает до
    # нормы» (кнопка «Заявка по норме», 30 окт 2026), «manual» — набран
    # руками. На экране заявки это подпись рядом со временем и автором.
    _src = str(body.get("source") or "")
    source = _src if _src in ("shortfall", "norm") else "manual"
    from_supply = str(body.get("from_supply") or "").strip()[:40]
    # День смены, а не календарный: смена идёт с полудня, и заявка, собранная
    # ночью, относится к уходящей смене — как основная, у которой день берётся
    # из снимка склада. По календарю она попадала в следующий день и пропадала
    # с хаба той смены, в которую её собрали.
    doc = {"at": now, "status": "wait" if free else "open", "day": SR._biz_day(),
           "kind": "extra", "base": base, "source": source, "from_supply": from_supply,
           "by": request.get("owner_id") or 0, "by_name": who,
           "items": items, "dropped": [], "short": [], "extra": [], "unknown": [],
           "tasks": tasks,
           "total_qty": _qn(sum(i["qty"] for i in items)),
           "asked_qty": _qn(sum(i["qty"] for i in items)), "gap_qty": 0}
    if free:
        # created_at — когда собрали: at станет моментом ответа магазина.
        # ask_by (что просили) ложится при первом ответе: до него состав ещё
        # правится на странице заявки.
        doc.update(free_order=True, created_at=now, first_at=now,
                   sent_at=None, sent_by="", sent_n=0, answer_at=None, answer_n=0)
        sid = await _save_new(doc, "F", now)
        log.info(f"[supply] свободная заявка Барракуде {sid}: {who} · {len(items)} позиций, "
                 f"{doc['total_qty']} бутылок, районов {len(tasks)}")
        await supply_log.add("free_created", sid, who=who, at=now, note=supply_log.what_note(doc))
        return web.json_response({"ok": True, **_sup_brief(doc)}, headers=CORS_HEADERS,
                                 dumps=lambda o: __import__("json").dumps(o, default=str))
    sid = await _save_new(doc, "X", now)
    log.info(f"[supply] заявка на базу «{base}» {sid}: {who} · {len(items)} позиций, "
             f"{doc['total_qty']} бутылок, районов {len(tasks)}")
    await supply_log.add("created", sid, who=who, at=now, note=f"{base} · {supply_log.what_note(doc)}")
    # Это деньги мимо магазина — владелец узнаёт сразу, а не по итогу приёмки.
    try:
        from owner_routes import notify_owners
        where = " · ".join(f"{OFFICE_CODES.get(o, o)} {_qs(t['qty'])}" for o, t in tasks.items())
        await notify_owners("supply.done",
                            f"🏬 *Закупка на другой базе — {_md(base)}*\n{_md(who)} · "
                            f"{_qs(doc['total_qty'])} бутылок, {len(items)} позиций\n{_md(where)}")
    except Exception as e:
        log.error(f"[supply] уведомление о заявке на базу: {e}")
    await _costs_refresh()
    return web.json_response({"ok": True, **_sup_brief(doc)}, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


# ── Перемещения между районами (STAR) ────────────────────────────────────────
@require_owner
async def handle_move_plan(request):
    import move_routes
    return await move_routes.handle_own_plan(request)


@require_owner
async def handle_move_live(request):
    import move_routes
    return await move_routes.handle_own_live(request)


@require_owner
async def handle_move_history(request):
    """GET /api/owner/move/history?day=&days= — что и когда перевозили."""
    import move_routes
    return await move_routes.handle_own_history(request)


@require_owner
async def handle_move_board(request):
    """Что где лежит — для ручной заявки на перемещение в STAR (владелец,
    18 сен 2026: «две опции — свободное перемещение или создать заявку, как у
    операторов»). Районы все: у STAR своего и чужого нет."""
    import json
    import move_routes
    from config_offices import OFFICE_IDS as _ALL
    res = await move_routes.board(set(_ALL))
    return web.json_response(res, headers=CORS_HEADERS, dumps=lambda o: json.dumps(o, default=str))


@require_owner
async def handle_move_create(request):
    import move_routes
    return await move_routes.handle_own_create(request)


@require_owner
async def handle_move_take(request):
    import move_routes
    return await move_routes.handle_own_take(request)


@require_owner
async def handle_move_drop(request):
    import move_routes
    return await move_routes.handle_own_drop(request)


@require_owner
async def handle_move_accept_even(request):
    """Расхождение при приёме — ошибка: товар пришёл весь (владелец, 24 сен 2026)."""
    import move_routes
    return await move_routes.handle_own_accept_even(request)


@require_owner
async def handle_move_scan(request):
    import move_routes
    return await move_routes.handle_own_scan(request)


@require_owner
async def handle_move_check(request):
    import move_routes
    return await move_routes.handle_own_check(request)


@require_owner
async def handle_move_check_done(request):
    import move_routes
    return await move_routes.handle_own_check_done(request)


@require_owner
async def handle_move_receive(request):
    import move_routes
    return await move_routes.handle_own_receive(request)


@require_owner
async def handle_move_accept(request):
    import move_routes
    return await move_routes.handle_own_accept(request)


@require_owner
async def handle_move_cancel(request):
    import move_routes
    return await move_routes.handle_own_cancel(request)


# ── история приёмок ─────────────────────────────────────────────────────────
# Владелец, 4 окт 2026: «историю приёмок в STAR — кто, что, сколько и когда
# принимал». Строка истории — задача «поставка × район», по которой что-то
# было: приняли, принимают, приняли без сканирования или взяли и ещё едут.
# Район, которого никто не брал, и отменённый без единой бутылки — не
# приёмка, их здесь нет. Кто сканировал — по именам из самих кодов (район мог
# начать водитель, а дочитать старший); сколько — в единицах склада (пиво
# коробками); когда — взял / начал / закрыл. Снимков и телефонов здесь нет.
def _iso(v) -> str:
    d = db._dt_aware(v)
    return d.isoformat() if d else ""


def _intake_row(sid: str, sup: dict, oid: str, t: dict, who: list) -> dict | None:
    v = _task_view(sid, sup, oid, t)
    got = v["got"]
    cancelled = bool(t.get("cancelled_at"))
    if not (got > 0 or t.get("noscan_at") or t.get("done_at") or (t.get("driver") and not cancelled)):
        return None
    plan = sum(int(l.get("plan") or 0) for l in v["lines"])
    miss = _qn(sum(float(l.get("miss") or 0) for l in v["lines"]))
    status = ("cancelled" if cancelled
              # Закрыт без сканирования остатка и остаток ещё без кодов.
              else "unscanned" if t.get("done_at") and t.get("unscanned_at") and v["left"] > 0
              else "done" if t.get("done_at") and not v["left"] and not miss
              else "short" if t.get("done_at")
              else "noscan" if t.get("noscan_at")
              else "live" if got > 0 else "taken")
    fl = t.get("flags") or []
    undo = max(sum(1 for f in fl if f.get("kind") == "undo"), int(t.get("undo") or 0))
    return {
        "supply_id": sid, "kind": sup.get("kind") or "main", "base": sup.get("base") or "",
        "day": sup.get("day") or "", "district": oid,
        "code": OFFICE_CODES.get(oid, ""), "name": OFFICE_NAMES.get(oid, oid),
        "driver": t.get("driver") or "", "noscan_by": t.get("noscan_by") or "",
        "status": status,
        "claimed_at": _iso(t.get("claimed_at")), "started_at": _iso(t.get("started_at")),
        "last_at": _iso(t.get("last_at")), "noscan_at": _iso(t.get("noscan_at")),
        "done_at": _iso(t.get("done_at")), "cancelled_at": _iso(t.get("cancelled_at")),
        "plan": plan, "need": v["need"], "got": got, "left": v["left"], "miss": miss,
        "codes": int(t.get("scanned") or 0), "undo": undo, "positions": len(v["lines"]),
        "note": t.get("note") or "",
        "short": v["short"],
        "fin_req": v["fin_req"],
        "unscanned_at": _iso(t.get("unscanned_at")), "unscanned_by": v["unscanned_by"],
        "unscanned_ok_by": v["unscanned_ok_by"], "unscanned_qty": v["unscanned_qty"],
        "unscanned_done_at": _iso(t.get("unscanned_done_at")),
        "lines": sorted(({"id": l["id"], "name": l["name"], "unit": l["unit"], "plan": l["plan"],
                          "need": l["need"], "got": l["got"], "miss": l["miss"]} for l in v["lines"]),
                        key=lambda l: l["name"]),
        "scanners": [{"who": w["who"], "n": w["n"], "units": w["units"],
                      "first": _iso(w["first"]), "last": _iso(w["last"])} for w in who],
    }


@require_owner
async def handle_intake_history(request):
    """GET /api/owner/supply/intake/history?days=60 — приёмки за последние
    дни смен, новые сверху."""
    try:
        days = max(1, min(int(request.query.get("days") or 60), 180))
    except (TypeError, ValueError):
        days = 60
    import stock_routes as SR
    today = SR._biz_day()
    since = (datetime.strptime(today, "%Y-%m-%d") - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    sups = await db.supplies_since(since, limit=400)
    who = await db.intake_scanners([s.get("_id") for s in sups])
    rows = []
    for sup in sups:
        sid = sup.get("_id") or ""
        for oid, t in (sup.get("tasks") or {}).items():
            if oid not in OFFICE_IDS or not isinstance(t, dict):
                continue
            row = _intake_row(sid, sup, oid, t, who.get((sid, oid)) or [])
            if row:
                rows.append(row)
    rows.sort(key=lambda r: (r["day"], r["done_at"] or r["noscan_at"] or r["last_at"]
                             or r["started_at"] or r["claimed_at"]), reverse=True)
    return web.json_response({"today": today, "since": since, "days": days, "rows": rows},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


def setup(app):
    r = app.router
    # Точные пути раньше шаблонных: aiohttp разбирает их в порядке добавления,
    # и «/supply/export» иначе попал бы в «/supply/{sid}» с sid=export.
    for path, handler, method in (
        ("/api/owner/supply/export", handle_export, "GET"),
        ("/api/owner/supply/send",   handle_send,   "POST"),
        ("/api/owner/supply/import", handle_import, "POST"),
        ("/api/owner/supply/open",   handle_free_open, "POST"),
        ("/api/owner/supply/prices", handle_prices_file, "POST"),
        ("/api/owner/supply/extra",  handle_extra_create, "POST"),
        ("/api/owner/supply/intake/history", handle_intake_history, "GET"),
        ("/api/owner/supply/intake/live", handle_own_intake_live, "GET"),
        ("/api/owner/supply/intake", handle_own_intake, "GET"),
        ("/api/owner/supply/short-open", handle_own_short_open, "GET"),
        ("/api/owner/supply",        handle_list,   "GET"),
        ("/api/owner/supply/{sid}",                 handle_one,          "GET"),
        ("/api/owner/supply/{sid}/log",             supply_log.handle_log, "GET"),
        ("/api/owner/supply/{sid}/buy",             handle_buy,          "POST"),
        ("/api/owner/supply/{sid}/release",         handle_release,      "POST"),
        ("/api/owner/supply/{sid}/cancel",          handle_cancel,       "POST"),
        ("/api/owner/supply/{sid}/confirm",         handle_draft_confirm, "POST"),
        ("/api/owner/supply/{sid}/base",            handle_base_set,     "POST"),
        ("/api/owner/supply/{sid}/shortfall",       handle_short_export, "GET"),
        ("/api/owner/supply/{sid}/shortfall/send",  handle_short_send,   "POST"),
        # Приёмка руками старшего. Под своим «/task/», а не рядом: «/release»
        # выше уже занят и означает совсем другое — освободить позицию, а не
        # отдать район.
        ("/api/owner/supply/{sid}/tasks",           handle_own_tasks,    "GET"),
        ("/api/owner/supply/{sid}/noscan-photo",    handle_own_noscan_photo, "GET"),
        ("/api/owner/supply/{sid}/task/claim",      handle_own_claim,    "POST"),
        ("/api/owner/supply/{sid}/task/assign",     handle_own_assign,   "POST"),
        ("/api/owner/supply/{sid}/task/release",    handle_own_release,  "POST"),
        ("/api/owner/supply/{sid}/task/scan",       handle_own_scan,     "POST"),
        ("/api/owner/supply/{sid}/task/undo",       handle_own_undo,     "POST"),
        ("/api/owner/supply/{sid}/task/finish",     handle_own_finish,   "POST"),
        ("/api/owner/supply/{sid}/task/noscan",     handle_own_noscan,   "POST"),
        ("/api/owner/supply/{sid}/task/short",      handle_own_short,    "POST"),
        ("/api/owner/supply/{sid}/task/finreq",     handle_own_finreq,   "POST"),
        ("/api/owner/supply/{sid}/task/unscanned-short", handle_own_unscanned_short, "POST"),
        ("/api/owner/supply/{sid}/task/short-refund", handle_own_short_refund, "POST"),
        ("/api/owner/supply/{sid}/task/hold",       handle_own_hold,     "POST"),
        ("/api/owner/supply/{sid}/task/line",       handle_own_line,     "POST"),
        ("/api/owner/supply/{sid}/task/lines",      handle_own_lines,    "POST"),
        # Перемещения между районами: расчёт, создание заявки и живой статус.
        ("/api/owner/move/plan",                    handle_move_plan,    "GET"),
        ("/api/owner/move/board",                   handle_move_board,   "GET"),
        ("/api/owner/move/live",                    handle_move_live,    "GET"),
        ("/api/owner/move/history",                 handle_move_history, "GET"),
        ("/api/owner/move/create",                  handle_move_create,  "POST"),
        ("/api/owner/move/{mid}/cancel",            handle_move_cancel,  "POST"),
        # Что вернётся, если снять: ничего не меняет (31 дек 2026).
        ("/api/owner/move/{mid}/cancel/plan",       handle_move_cancel,  "GET"),
        # Старший берёт на себя то, что надо забрать с района, и сканирует
        # сам — по каждому району, куда везёт (18 сен 2026).
        ("/api/owner/move/take",                    handle_move_take,    "POST"),
        ("/api/owner/move/drop",                    handle_move_drop,    "POST"),
        ("/api/owner/move/accept-even",             handle_move_accept_even, "POST"),
        ("/api/owner/move/{mid}/scan",              handle_move_scan,    "POST"),
        # Принимающая сторона тоже сканирует — и из STAR тоже (20 сен 2026).
        ("/api/owner/move/{mid}/receive",           handle_move_receive, "POST"),
        # Проверка отложенного сканом: ничего не меняет (20 сен 2026).
        ("/api/owner/move/{mid}/check",             handle_move_check,   "POST"),
        ("/api/owner/move/{mid}/check/done",        handle_move_check_done, "POST"),
        ("/api/owner/move/{mid}/accept",            handle_move_accept,  "POST"),
    ):
        r.add_route("OPTIONS", path, _opt)
        r.add_route(method, path, handler)   # любой метод: словарь из двух ронял петлю на DELETE
    log.info("[supply] routes mounted")
