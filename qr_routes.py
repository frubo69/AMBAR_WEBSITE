"""AMBAR STOCK — реестр бутылок по их собственным кодам.

Коды мы не печатаем: они уже есть на бутылках. Работа сводится к тому, чтобы
переписать их в базу и привязать к позиции каталога: выбрал Absolut, открыл
камеру, отсканировал — бутылка появилась в реестре.

Жизненный цикл записи:
    active    код отсканирован и привязан к позиции — бутылка в остатке
    sold      ушла с заказом
    written   списана: бой, пересорт, недостача
    deleted   убрана из реестра руками; прежний статус лежит в `was`

В остатке — только active. Этот список однажды отстал от кода: статус deleted
появился позже, а в шапке его не было, и четыре сканера подряд считали убранную
бутылку годной. Поэтому проверять надо «статус равен active», а не перечислять
негодные: перечисление устаревает молча.

Главная защита здесь — от повторного скана. Одна и та же бутылка, посчитанная
дважды, даёт лишнюю единицу в остатке, и найти её потом нельзя: в базе она
выглядит точно так же, как настоящая. Поэтому код — это _id: вторая запись с
тем же номером физически невозможна, а не «проверяется».
"""
import asyncio, logging, re, time as _t
from datetime import datetime, timedelta, timezone

from aiohttp import web

import db
from owner_auth import require_owner, CORS_HEADERS

log = logging.getLogger("qr")

MAX_CODE = 120          # длиннее не бывает даже у акцизных марок

# Позиция на точке занимается на время пересчёта. Срок нужен обязательно: без
# него человек, закрывший приложение посреди полки, запер бы Absolut на B2
# навсегда, и никто бы не понял почему. Каждый скан продлевает.
LOCK_MIN = 15


def _lock_key(district: str, product_id: str) -> str:
    return f"{district}:{product_id}"


# ── человекочитаемая метка бутылки ──────────────────────────────────────────
# В коде с этикетки может лежать что угодно — акцизный серийник, ссылка, набор
# цифр поставщика. Работать с этим глазами невозможно, поэтому каждой бутылке
# при записи присваивается своя метка: abs#000042, rus_stan#000007. Она и есть
# наш идентификатор, а исходный код остаётся служебным ключом.
_SIZE = re.compile(r"^\d+([.,]\d+)?$|^(ltr|l|ml|cl|btl|can|pcs|шт)$", re.I)
_TRANS = {"а":"a","б":"b","в":"v","г":"g","д":"d","е":"e","ё":"e","ж":"zh","з":"z",
          "и":"i","й":"y","к":"k","л":"l","м":"m","н":"n","о":"o","п":"p","р":"r",
          "с":"s","т":"t","у":"u","ф":"f","х":"h","ц":"c","ч":"ch","ш":"sh","щ":"sch",
          "ъ":"","ы":"y","ь":"","э":"e","ю":"yu","я":"ya"}


def _words(name: str) -> list:
    """Слова названия: latin/цифры, без пустых. Размеры не выбрасываем здесь —
    они пригодятся, чтобы развести совпавшие метки."""
    out = []
    for w in re.split(r"[^0-9A-Za-zА-Яа-яЁё.,]+", str(name or "")):
        if not w:
            continue
        w = "".join(_TRANS.get(ch, ch) for ch in w.lower())
        w = re.sub(r"[^a-z0-9]", "", w)
        if w:
            out.append(w)
    return out


def _base_slug(name: str) -> tuple:
    """(основа, хвосты) — «Chivas Regal 12Y 1 ltr» → («chi_rega», ['12y'])."""
    ws = _words(name)
    main = [w for w in ws if not _SIZE.match(w)]
    extra = [w for w in ws[len(main[:2]):] if w not in ("ltr", "l", "ml", "cl")
             and not re.fullmatch(r"\d+([.,]\d+)?", w)]
    if not main:
        return "item", extra
    base = main[0][:3] if len(main) == 1 else f"{main[0][:3]}_{main[1][:4]}"
    return base, extra


_SLUGS = {"map": None, "mtime": 0}


def slug_pick(name: str, pid: str, taken: set) -> str:
    """Метка позиции, которой ещё нет среди занятых.

    Разводим по возрастанию: сначала — то, чем позиции реально отличаются
    (18y, honey, bottle). Удлинять первое слово нельзя вперёд этого: chi_rega
    и chiv_rega различаются одной буквой, и перепутать их проще, чем
    совпавшие. Потом удлиняем первое слово, в крайнем случае — номер."""
    base, extra = _base_slug(name)
    ws = [w for w in _words(name) if not _SIZE.match(w)]
    cands = [base]
    cands += [f"{base}_{e[:5]}" for e in extra]
    if ws:
        cands.append(ws[0][:4] + (f"_{ws[1][:4]}" if len(ws) > 1 else ""))
    cands += [f"{base}{i}" for i in range(2, 12)]
    for c in cands:
        if c not in taken:
            return c
    return f"{base}_{pid}"


def _slug_files() -> tuple:
    """Каталог и архив убранных позиций — те же файлы, что правит STAR
    (owner_routes.CATALOG_FILE и архив рядом с ним)."""
    import os
    try:
        from owner_routes import CATALOG_FILE
        path = str(CATALOG_FILE)
    except Exception:                            # noqa: BLE001
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "catalog.json")
    return path, os.path.join(os.path.dirname(path), "catalog_archive.json")


def slug_map() -> dict:
    """id позиции → короткая метка, уникальная по всему каталогу.

    Считается разом, а не по одной позиции: «Beluga» и «Belvedere» дают одну и
    ту же основу, три «Chivas Regal» — тоже. Метка, совпавшая у двух позиций,
    делает весь учёт бессмысленным: по abs#000042 нельзя понять, что за бутылка.

    Порядок обхода каталога стабилен, поэтому у уже записанных бутылок метки не
    разъезжаются — к тому же метка хранится в самой записи и после этого не
    пересчитывается.

    С 26 дек 2026 позиции заводят и убирают из STAR (catalog_edit), и порядок
    обхода стабильным быть перестал: новая позиция встаёт в середину каталога,
    в конец своей категории, убранная — из него исчезает. Чтобы метки прежних
    позиций от этого не менялись, а метка убранной не досталась другой, метка
    заведённой из STAR и убранной в архив позиции записана в ней самой (поле
    slug) и занята заранее, до обхода. Остальные считаются как раньше, по
    порядку каталога, и получают прежние метки: записанная метка в момент
    записи была свободна, то есть ни одной из остальных позиций не досталась,
    а значит и не была первой свободной ни у одной из них."""
    import os
    path, arch = _slug_files()
    mt = []
    for f in (path, arch):
        try:
            mt.append(os.path.getmtime(f))
        except OSError:
            mt.append(0)
    mt = (path, *mt)
    if _SLUGS["map"] is not None and _SLUGS["mtime"] == mt:
        return _SLUGS["map"]

    import json
    with open(path, encoding="utf-8") as f:
        catalog = json.load(f)
    try:
        with open(arch, encoding="utf-8") as f:
            archive = json.load(f)
    except (OSError, ValueError):
        archive = []

    out, taken = {}, set()
    for p in list(catalog) + [a for a in archive if isinstance(a, dict)]:
        pid, slug = p.get("id"), str(p.get("slug") or "")
        if pid and slug and pid not in out and slug not in taken:
            out[pid] = slug; taken.add(slug)
    for p in catalog:
        pid = p.get("id")
        if pid in out:
            continue
        out[pid] = slug_pick(p.get("name", ""), pid, taken); taken.add(out[pid])
    _SLUGS["map"], _SLUGS["mtime"] = out, mt
    return out


def product_slug(product_id: str, name: str = "") -> str:
    return slug_map().get(product_id) or _base_slug(name)[0]


def _clean(code: str) -> str:
    """Код с этикетки как есть, без пробелов и переносов.

    Регистр не трогаем: у части марок он значащий, и приведение к верхнему
    склеило бы разные бутылки в одну."""
    return re.sub(r"\s+", "", str(code or ""))[:MAX_CODE]


async def _scanning(oid: str) -> bool:
    """Заводят ли на точке коды после последнего пересчёта."""
    try:
        cnt = await db.get_last_stock_count(oid, before_day=None)
        since = (cnt or {}).get("counted_at")
        if not since:
            return False
        if isinstance(since, str):
            since = datetime.fromisoformat(since.replace("Z", "+00:00"))
        return bool((await db.qr_added_since(since)).get(oid))
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[qr] сканируют ли на {oid} — не понял: {e}")
        return True                              # не разобрались — не прячем


async def unscanned_by_district(by_pd: dict = None, detail: dict = None) -> tuple:
    """Сколько бутылок лежит на полке мимо реестра — по каждой точке.

    Это и есть работа, которая осталась: пока позиция не заведена кодами,
    камера её не видит, ревизия ищет её глазами, а проверка бутылки ответить
    про неё не может.

    Ожидаемое берём из количественного учёта (последний пересчёт + приход −
    продажи), кодовое — из реестра, и переводим в бутылки: пиво в пересчёте
    ходит ящиками, а коды — поштучно. Где пересчёта не было вовсе, сравнивать
    не с чем: такую точку в число не считаем и называем отдельно.

    Второе значение — как раз такие точки. Считает и сводка реестра, и пульт
    смены: вопрос один, и ответ должен быть один.

    detail — словарь, который наполняется тем же счётом по позициям:
    {точка: {позиция: бутылок без кодов}}. Только положительные: экран точки
    красит ими строки, которые ждут камеры."""
    unscanned, no_count = {}, []
    try:
        import stock_routes as SR
        if by_pd is None:
            by_pd = await db.qr_by_product_district_all()
        base = await SR._district_base(SR._biz_day())
        cat = SR._catalog()
        for oid in SR.OFFICE_IDS:
            have = (base.get(oid) or {}).get("have_exact") or (base.get(oid) or {}).get("have") or {}
            got = by_pd.get(oid) or {}                    # коды по qty — уже единицы
            bottles = sum(float(q) for pid, q in have.items() if pid in cat and q)
            coded = sum(got.values())
            if not bottles and not coded:
                no_count.append(oid)
                continue
            # Долг считаем по позициям и в учётных единицах — как карточку
            # склада: у крепкого бутылка, у пива коробка (коды — по банке, 24
            # на коробку). Всегда, а не только там, где уже сканируют: после
            # пересчёта по листу 14.09 склад заведён количеством, и эти
            # бутылки ещё предстоит внести кодами (владелец, 16 сен 2026:
            # «им же надо будет вбить этот товар, который мы добавили с
            # таблиц»). Разбор по позициям (detail) — в бутылках: сканируют
            # по одной, и список говорит, сколько ещё поднести к камере.
            # Всё в единицах склада: у пива коробки — на коробке два кода, каждый
            # несёт 0.5, банки никто не сканирует.
            per, units = {}, 0.0
            for pid, q in have.items():
                if pid not in cat or not q:
                    continue
                n = round((float(q) - float(got.get(pid) or 0)) * 2) / 2
                if n > 0:
                    per[pid] = int(n) if n == int(n) else n
                    units += n
            unscanned[oid] = round(units, 2)
            if detail is not None:
                detail[oid] = per
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[qr] не посчитано, сколько без кодов: {e}")
        return {}, []
    return unscanned, no_count


@require_owner
async def handle_stats(request):
    """Сводка реестра: сколько бутылок записано и по каким позициям."""
    _t0 = _t.monotonic()
    # Шесть выборок по одному реестру — разом. По очереди они складывались в
    # шесть задержек до базы подряд, а зависимости между ними нет.
    st, by_product, last, locks, by_district, by_prod_dist = await asyncio.gather(
        db.qr_stats(),
        db.qr_by_product(),
        db.qr_last(limit=20),
        db.qr_locks(datetime.now(timezone.utc)),
        db.qr_by_district(),
        db.qr_by_product_district_all(),
    )
    _t_reg = _t.monotonic() - _t0
    # Позиции — в порядке рабочей таблицы, тем же номером от 1 до 123, что на
    # бумажном листе и в отчётах. Реестр заполняют, стоя у полки, и «по убыванию
    # количества» здесь означает прыгать по залу: ряд идёт как идёт, а глазами
    # человек сверяется со строкой листа.
    from config_stock_order import order_key
    for r in by_product:
        r["no"] = order_key(r.get("product_id") or "") + 1
    by_product.sort(key=lambda r: r["no"])
    # Реестр знает, что бутылку внесли, и не знает, что её увезли: на доставке
    # коды никто не сканирует. Поэтому «продано» и «списано» берём оттуда, где
    # это правда, — из доставленных заказов и журнала списаний, с того дня,
    # когда на точке начали вести реестр. Иначе экран вечно показывает число,
    # которое было верным ровно один день.
    sold = written = 0
    left = {}
    _t1 = _t.monotonic()
    try:
        since = await db.qr_since_by_district()
        used = await db.qr_consumed(since)
        for oid, n in by_district.items():
            u = used.get(oid) or {}
            sold += int(u.get("sold") or 0)
            written += int(u.get("written") or 0)
            left[oid] = max(0, n - int(u.get("sold") or 0) - int(u.get("written") or 0))
    except Exception as e:
        log.warning(f"[qr] расход по реестру не посчитан: {e}")
        left = dict(by_district)
    # Сколько лежит мимо реестра — тем же счётом, что и в пульте смены.
    _t2 = _t.monotonic()
    unscanned_detail = {}
    unscanned, no_count = await unscanned_by_district(by_prod_dist, unscanned_detail)
    # Принятое, но ещё без кодов — принятое без сканирования и остаток района,
    # закрытого с разрешения старшего: на складе его нет (владелец, 12 ноя
    # 2026), в долг реестра оно не попадает, а горит во «Внести QR коды».
    # Карточка «Внести / удалить товар» и шапка её страницы считают его
    # вместе с долгом реестра — одно число везде (12 ноя у хаба стояло
    # «0 бут» при «1 без QR кода» на странице).
    try:
        import supply_routes as _sup
        intake_left = await _sup.nocode_by_district()
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[qr] принятое без кодов не посчитано: {e}")
        intake_left = {}

    # Экран открывают у полки, с телефона, и ждут его молча. Если сборка
    # заняла больше секунды — пусть в журнале останется, на чём именно.
    _all = _t.monotonic() - _t0
    if _all > 1.0:
        log.warning(f"[qr] сводка собиралась {_all:.1f} с: реестр {_t_reg:.1f}, "
                    f"расход {_t2 - _t1:.1f}, без кодов {_t.monotonic() - _t2:.1f}")

    # Сколько внесли за текущую смену — по районам. Рабочие сутки начинаются
    # в полдень по Дубаю, как во всей системе; с новой сменой счёт с нуля.
    try:
        _tz = timezone(timedelta(hours=4))
        _now = datetime.now(_tz)
        _start = _now.replace(hour=__import__("bizday").SHIFT_START_HOUR, minute=0, second=0, microsecond=0)
        if _now < _start:
            _start -= timedelta(days=1)
        added_shift = await db.qr_added_since(_start.astimezone(timezone.utc))
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[qr] внесённое за смену не посчиталось: {e}")
        added_shift = {}

    return web.json_response({
        "locks": locks,
        "unscanned": unscanned,
        "unscanned_by_product": unscanned_detail,
        "unscanned_total": sum(unscanned.values()),
        "intake_left": intake_left,
        "nocode_total": sum(unscanned.values()) + sum(intake_left.values()),
        "no_count": no_count,
        "added_shift": added_shift,
        "by_district": by_district,
        "by_product_district": by_prod_dist,
        "left_by_district": left,
        "slugs": slug_map(),
        "totals": {
            "total":   sum(st.values()),
            "active":  st.get("active", 0),
            "sold":    sold,
            "written": written,
            "left":    max(0, st.get("active", 0) - sold - written),
        },
        "by_product": by_product,
        "last": last,
    }, headers=CORS_HEADERS,
       dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_lock(request):
    """Занять позицию на точке под пересчёт.

    Две пары рук на одной полке — это не удвоенная скорость, а два разных
    числа: каждый считает своё, и потом непонятно, какое верное. Поэтому пока
    один считает Absolut на B2, остальным эта пара недоступна."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = (body.get("district") or "").strip()
    product_id = (body.get("product_id") or "").strip()
    if not district or not product_id:
        return web.json_response({"error": "district_and_product_required"},
                                 status=400, headers=CORS_HEADERS)
    me = request.get("owner_id") or 0
    name = str(body.get("who") or "").strip()[:40]
    now = datetime.now(timezone.utc)
    ok, holder = await db.qr_lock_take(_lock_key(district, product_id), me, name,
                                       now, now + timedelta(minutes=LOCK_MIN))
    if not ok:
        return web.json_response({"error": "busy",
                                  "by": (holder or {}).get("name") or "кто-то из команды",
                                  "since": str((holder or {}).get("at") or "")},
                                 status=409, headers=CORS_HEADERS)
    return web.json_response({"ok": True, "until_min": LOCK_MIN}, headers=CORS_HEADERS)


@require_owner
async def handle_unlock(request):
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    district = (body.get("district") or "").strip()
    product_id = (body.get("product_id") or "").strip()
    ok = await db.qr_lock_free(_lock_key(district, product_id),
                               request.get("owner_id") or 0)
    return web.json_response({"ok": ok}, headers=CORS_HEADERS)


async def _as_name(body: dict, uid) -> str:
    """Кем подписан старший в приёмке: имя с экрана («as»), иначе из базы,
    иначе «старший» — как в решениях по поставке (supply_routes._owner_name).
    Безымянный человек в задаче — это «—» в истории приёмки."""
    имя = str((body or {}).get("as") or "").strip()[:60]
    if not имя:
        try:
            имя = (await _who(uid) or "").strip()
        except Exception:                            # noqa: BLE001
            имя = ""
    return имя if имя and имя != "—" else "старший"


@require_owner
async def handle_scan(request):
    """Записать отсканированную бутылку.

    Повтор — не ошибка ввода, а нормальная ситуация: на полке легко навести
    камеру на ту же крышку дважды. Поэтому отвечаем спокойно и говорим, что
    эта бутылка уже посчитана и когда."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)

    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)

    # Внесли код, который водитель нашёл на мешке, — находка решена сама:
    # отдельной кнопки «я разобрался» не нужно (25 сен 2026).
    try:
        await db.qr_found_close(code, "added", str(body.get("as") or "")[:60])
    except Exception as e:                           # noqa: BLE001
        log.warning(f"[qr] находка {code} не закрыта: {e}")
    product_id = (body.get("product_id") or "").strip()
    from operator_routes import _catalog_by_id
    p = _catalog_by_id().get(product_id)
    if not p:
        return web.json_response({"error": "unknown_product"}, status=400, headers=CORS_HEADERS)

    district = (body.get("district") or "").strip()
    if not district:
        return web.json_response({"error": "district_required"}, status=400,
                                 headers=CORS_HEADERS)
    me = request.get("owner_id") or 0
    now = datetime.now(timezone.utc)
    # Скан продлевает бронь: пока человек считает, позиция остаётся за ним, а
    # отойдя на четверть часа он её отпускает сам.
    ok, holder = await db.qr_lock_take(_lock_key(district, product_id), me, "",
                                       now, now + timedelta(minutes=LOCK_MIN))
    if not ok:
        return web.json_response({"error": "busy",
                                  "by": (holder or {}).get("name") or "кто-то из команды"},
                                 status=409, headers=CORS_HEADERS)
    return web.json_response(await _place(code, product_id, p, district, me, body, now),
                             headers=CORS_HEADERS)


async def _place(code: str, product_id: str, p: dict, district: str, me: int,
                 body: dict, now) -> dict:
    """Поставить код на склад района позицией p — ответ для приложения.

    Одна дорога у «Внести новый товар» и у «Поменять наименование»
    (handle_relabel): остаток приёмки и недовоз района, номер и метка, возврат
    убранного кода, идущие ревизии и наклейка на ревизии. Бронь позиции — дело
    того, кто зовёт: смена наименования её не берёт."""
    # Бутылку этой позиции район ещё ждёт с приёмки — принято без сканирования
    # или район закрыт с остатком без кодов («QR код не внесён») — вносим её в
    # ПРИЁМКУ, какой бы кнопкой ни пришли. Владелец, 14 ноя 2026: остатки B2 и
    # B5 внесли «Внести новый товар» — код лёг приходом src=new мимо приёмки,
    # остаток остался гореть, а заявка считала бутылку дважды. Строка чек-листа
    # «QR код не внесён» ведёт именно на этот экран, и первой на нём стоит эта
    # кнопка. Не про коды по пересчёту (mode cover): там бутылка уже в остатке.
    # То же с недовозом закрытого района (владелец, 11 дек 2026: «эти 2
    # бутылки все равно надо найти… мы же по факту за нее заплатили»): заявка
    # Барракуде эту бутылку всё ещё ждёт — нашли и внесли здесь, значит, в неё
    # же (supply_routes.short_line), иначе строка чек-листа «Недовоз по
    # заявке» осталась бы гореть при бутылке на полке.
    if str(body.get("mode") or "") != "cover":
        цель = None
        try:
            import supply_routes as _sup
            цель = await _sup.nocode_line(district, product_id) \
                or await _sup.short_line(district, product_id)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[qr] остаток приёмки не прочитан ({district}, {product_id}): {e}")
        if цель:
            кто = await _as_name(body, me)
            tr = await _sup.task_scan(цель[0], district, product_id, code, кто,
                                      int(me or 0), owner=True)
            if tr.get("ok"):
                log.info(f"[qr] {tr.get('label') or code[:40]} · {p.get('name','')} · {district} — "
                         f"в приёмку {цель[0]} ({'недовоз' if tr.get('found') else 'остаток без кодов'})")
                return {
                    "ok": True, "new": True, "code": code, "label": tr.get("label") or "",
                    "qty": tr.get("qty") or 0, "product_id": product_id,
                    "product_name": p.get("name", ""),
                    "product_total": await db.qr_count_product(product_id),
                    "found": None, "intake": цель[0]}
            if tr.get("verdict") == "busy":
                # Остаток этой приёмки сейчас вносит другой: двух рук на одной
                # задаче не бывает, а мимо неё — снова второй приход.
                return {"ok": False, "new": False, "error": "busy",
                        "by": tr.get("by") or "", "code": code}
            # «Уже в реестре», «по этой всё» и прочее — обычным путём ниже.
    # Номер берём до вставки: если код окажется занят, потерянный номер не
    # страшен, а вот две бутылки с одним номером — уже беда.
    seq = await db.qr_next_seq(product_id)
    label = f"{product_slug(product_id, p.get('name',''))}#{seq:06d}"
    # «Внести новый товар» — приход на склад (src=new, его считает
    # _district_base); из ревизии по «QR не внесён» — код к бутылке, которая
    # в пересчёте уже есть (src=cover), приходом не считается.
    src = "cover" if str(body.get("mode") or "") == "cover" else "new"
    # Сколько единиц за кодом: бутылка 1, у пива полкоробки — на коробке два
    # кода. qty из приложения не слушаем.
    import stock_routes as _sr
    qty = _sr.code_qty(p)
    # Убранную из реестра бутылку это вернёт (db.qr_readd) — и она снова на
    # складе: тем названием и в том районе, которые выбрали сейчас.
    res = await db.qr_register(code, product_id, p.get("name", ""), district, me, now, label,
                               extra={"src": src, "qty": qty, "origin": district})
    found = None
    if res.get("readd"):
        # Код вернули — идущие ревизии узнают сразу: скан, ушедший вместе с
        # удалённым кодом, снова в проходе (stock_routes.audit_code_sync).
        try:
            await _sr.audit_code_sync(code)
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[qr] ревизии про возврат {code[:40]} не узнали: {e}")
    if res.get("ok") and src == "new":
        try:
            import stock_routes
            stock_routes.base_drop()             # склад должен увидеть бутылку сразу
        except Exception:                        # noqa: BLE001
            pass
        # Камера ревизии уже видела этот код «не в реестре» — наклейка на
        # ревизии: бутылка в её счёте, недостачу закрывает, приходом не
        # считается (владелец, 4 ноя 2026; stock_routes.audit_found).
        try:
            import stock_routes as _sr
            found = await _sr.audit_found(code, district)
        except Exception as e:                   # noqa: BLE001
            log.warning(f"[qr] наклейка на ревизии не засчитана ({code[:40]}): {e}")
    if not res.get("ok"):
        old = res.get("doc") or await db.qr_get(code) or {}
        return {
            "ok": True, "new": False,
            "code": code,
            "label": old.get("label") or "",
            "product_name": old.get("product_name", ""),
            "district": old.get("district") or "",
            "at": str(old.get("at") or ""),
        }

    total = await db.qr_count_product(product_id)
    back = ""
    if res.get("readd"):
        back = " · возвращена в реестр"
        if res.get("renamed"):
            back += f" (была {res.get('was') or '—'})"
    log.info(f"[qr] {label} · {p.get('name','')} · {code[:40]}"
             + (f" · {district}" if district else "") + back)
    return {"ok": True, "new": True, "code": code,
            "label": label, "seq": seq, "qty": qty,
            "product_id": product_id,
            "product_name": p.get("name", ""),
            "product_total": total,
            # Засчитана в ревизии: {day, state} или None.
            "found": found}


@require_owner
async def handle_undo(request):
    """Отменить последний скан — тот, что человек только что сделал зря.

    Убираем не «последний по базе», а конкретный код: пока один считает полку,
    второй может сканировать в другом районе, и «последний» окажется чужим."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    res = await _scan_undo(code, int(request.get("owner_id") or 0), body)
    return web.json_response({"ok": bool(res.get("ok")), "code": code,
                              "restored": bool(res.get("restored")),
                              "why": res.get("why") or ""}, headers=CORS_HEADERS)


async def _scan_undo(code: str, me: int, body: dict) -> dict:
    """Отменить скан «Внести новый товар». Одна дорога у крестика в ленте
    (handle_undo) и у возврата наименования (handle_relabel_undo)."""
    # Новую запись отмена стирает; бутылку, которую скан вернул из убранных, —
    # возвращает в убранные, с прежним названием и приходом (db.qr_scan_undo).
    # Район с тех пор пересчитали — бутылка уже в снимке, и отмена удаляет её,
    # как «Удалить товар»: со склада она уходит при любом раскладе.
    import stock_routes as _st
    prev = await db.qr_get(code) or {}
    позже = await _st.counted_since(prev.get("district") or "", prev.get("re_at") or prev.get("at"))
    res = await db.qr_scan_undo(code, drop_by=me if позже else None)
    if not res.get("ok") and res.get("why") == "supply":
        # Скан ушёл в приёмку (остаток без кодов, см. handle_scan) — убирает
        # его приёмка: место в строке возвращается, остаток снова горит.
        try:
            import supply_routes as _sup
            кто = await _as_name(body, me)
            res = await _sup.scan_undo_after(code, кто)
        except Exception as e:                       # noqa: BLE001
            log.warning(f"[qr] скан приёмки {code[:40]} не отменён: {e}")
            res = {"ok": False, "why": "supply"}
    if res.get("ok"):
        log.info(f"[qr] отменён скан {code}"
                 + (" — бутылка снова убрана, как до скана" if res.get("restored") else "")
                 + (" — район пересчитали, удалена со склада" if позже else ""))
        await _st.audit_code_sync(code)
        if prev.get("found") and not позже:
            # Это была наклейка на ревизии — ревизия узнаёт, что бутылки в
            # её счёте больше нет (stock_routes.audit_unfound).
            try:
                import stock_routes as _sr
                await _sr.audit_unfound(code, prev)
            except Exception as e:               # noqa: BLE001
                log.warning(f"[qr] наклейка на ревизии не снята ({code[:40]}): {e}")
    elif res.get("why") not in (None, "unknown"):
        log.warning(f"[qr] скан {code[:40]} не отменён: {res.get('why')}")
    return res


@require_owner
async def handle_history(request):
    """История внесений: по рабочим дням, внутри дня — позиция на точке, кто и
    как внёс (приёмка заявки или вручную), сколько бутылок; убранное — тем же
    списком со знаком минус. Коды в ответ не идут — их сотни, и истории они
    не нужны."""
    try:
        days = max(1, min(180, int(request.query.get("days", "30") or 30)))
    except ValueError:
        days = 30
    since = datetime.now(timezone.utc) - timedelta(days=days)
    added, removed = await db.qr_history(since)
    import stock_routes as SR
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    names = {}
    async def who(uid):
        uid = int(uid or 0)
        if uid not in names:
            names[uid] = await _who(uid) if uid else ""
        return names[uid]
    def aware(v):
        if not isinstance(v, datetime): return None
        return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
    groups = {}
    async def put(doc, kind, when, name, было=""):
        at = aware(when)
        if not at: return
        day = SR._biz_day(at.astimezone(SR.DUBAI_TZ))
        oid = doc.get("district") or ""
        key = (oid, doc.get("product_id") or "", name, kind, было)
        g = groups.setdefault(day, {})
        r = g.get(key)
        if not r:
            r = g[key] = {"district": oid, "code": OFFICE_CODES.get(oid, ""),
                          "district_name": OFFICE_NAMES.get(oid, oid),
                          "product_id": doc.get("product_id") or "",
                          "name": doc.get("product_name") or "", "who": name,
                          "kind": kind, "n": 0, "at": at}
            if было:
                r["from_name"] = было
        r["n"] += 1
        if at > r["at"]: r["at"] = at
    for d in added:
        kind = "intake" if d.get("src") == "intake" else "manual"
        m = _relabel_mark(d) if kind == "manual" else {}
        if m:
            # У внесённой руками смена наименования переписала и момент записи
            # (db.qr_readd): строкой «вручную» сегодня она была бы вторым
            # приходом. Внесли бутылку тогда, когда внесли (first_at), — туда
            # её строка и идёт, если тот день ещё в окне; сама смена — ниже.
            when = aware(m.get("first_at"))
            if when and when >= since:
                await put(d, kind, when, await who(m.get("first_by") or d.get("by")))
            continue
        name = d.get("driver") or await who(d.get("by")) if kind == "intake" else await who(d.get("by"))
        await put(d, kind, d.get("at"), name)
    for d in removed:
        await put(d, "removed", d.get("del_at"), await who(d.get("del_by")))
    # Возвращённые в реестр — отдельной строкой и не в счёт внесённых: новой
    # бутылки не прибавилось, её убрали и вернули (часто — под верным названием).
    for d in await db.qr_readded_since(since):
        # Смена наименования («Поменять наименование») — тот же возврат, но
        # строка говорит, что было и что стало: «Moët → Absolut». У кода,
        # вставшего в остаток приёмки, возврата нет — момент берём из отметки.
        m = _relabel_mark(d)
        try:
            when = datetime.fromisoformat(str(d.get("re_at") or m.get("at") or "").replace("Z", "+00:00"))
        except ValueError:
            continue
        if m:
            await put(d, "relabel", when, await who(d.get("re_by") or m.get("by")),
                      str(m.get("from_name") or d.get("re_from") or "—"))
        else:
            await put(d, "readd", when, await who(d.get("re_by")))
    out = []
    for day in sorted(groups, reverse=True):
        rows = sorted(groups[day].values(), key=lambda r: r["at"], reverse=True)
        for r in rows: r["at"] = r["at"].isoformat()
        out.append({"day": day, "n": sum(r["n"] for r in rows if r["kind"] not in ("removed", "readd", "relabel")),
                    "removed": sum(r["n"] for r in rows if r["kind"] == "removed"), "rows": rows})
    return web.json_response({"days": days, "groups": out}, headers=CORS_HEADERS)


async def _who(uid) -> str:
    """Имя человека по его записи в базе. Номера телеграма в ответе не бывает."""
    try:
        u = await db.get_user(int(uid or 0)) or {}
    except Exception:
        u = {}
    имя = (u.get("full_name") or u.get("name")
           or f"{u.get('first_name','')} {u.get('last_name','')}".strip())
    # Рабочее имя старше того, что стоит в телеграме и в карточке клиента.
    import config_staff as staff
    return staff.display_name(uid, имя)


async def _story(doc: dict) -> list:
    """Что было с этой бутылкой — от первой записи до последнего касания.

    Собираем из четырёх мест сразу: сама запись реестра (когда завели, куда
    переезжала, списывали ли), проверки у водителей и ревизия проходом. Порознь
    ни одно из них не отвечает на вопрос «что с ней вообще происходило», а
    спрашивают именно его — перед тем, как убрать бутылку из реестра."""
    code = doc.get("code") or ""
    out = []
    if doc.get("at"):
        out.append({"at": _iso(doc.get("at")), "what": "заведена",
                    "who": await _who(doc.get("by")),
                    "where": doc.get("district") or ""})
    if doc.get("re_at"):
        # Убрали и внесли заново (db.qr_readd): у бутылки с поставки «заведена»
        # остаётся приходом, а возврат — отдельной строкой.
        out.append({"at": _iso(doc.get("re_at")),
                    "what": ("смена наименования" if _relabel_mark(doc) else "внесена заново")
                            + (f" · была {doc['re_from']}" if doc.get("re_from") else ""),
                    "who": await _who(doc.get("re_by")),
                    "where": doc.get("district") or ""})
    for m in (doc.get("moves") or []):
        out.append({"at": _iso(m.get("at")), "what": "переезд",
                    "who": await _who(m.get("by")),
                    "where": f"{m.get('from') or ''} → {m.get('to') or ''}"})
    if doc.get("written_at"):
        w = {}
        try:
            w = await db.writeoff_get(doc.get("writeoff") or "") or {}
        except Exception:
            w = {}
        out.append({"at": _iso(doc.get("written_at")), "what": "списана",
                    "who": w.get("by") or "",
                    "where": " · ".join(x for x in (w.get("kind") or "",
                                                    w.get("note") or "") if x)})
    try:
        # Свободная проверка — не «у водителя»: водителя в ней нет, зато есть
        # тот, кто сканировал. Чем бутылка была в момент проверки — словами:
        # «не было в реестре» объясняет, откуда у неё потом взялась запись.
        словом = {"alien": "не было в реестре", "written": "была списана",
                  "other_district": "числилась на другом районе", "sold": "ушла с заказом"}
        for c in await db.qr_seen_in_checks(code):
            чем = словом.get(c.get("verdict") or "", "")
            out.append({"at": _iso(c.get("at")),
                        "what": ("проверка у водителя" if c.get("driver") else "свободная проверка")
                                + (f" · {чем}" if чем else ""),
                        "who": c.get("driver") or _checker(c),
                        "where": c.get("district") or ""})
        for a in await db.qr_seen_in_audits(code):
            out.append({"at": _iso(a.get("at")) if a.get("at") else str(a.get("day") or ""),
                        "what": "ревизия", "who": "", "where": a.get("district") or ""})
    except Exception as e:                       # noqa: BLE001
        log.warning(f"[qr] история кода собрана не вся: {e}")
    if doc.get("del_at"):
        out.append({"at": _iso(doc.get("del_at")), "what": "убрана из реестра",
                    "who": await _who(doc.get("del_by")), "where": ""})
    out.sort(key=lambda r: r["at"])
    return out


# ── сообщение владельцу об убранных бутылках ────────────────────────────────
# Бутылка, вычеркнутая из реестра, — это минус в остатке, сделанный руками и
# без бумаги. Владелец должен об этом узнать, как и о правке закрытого дня.
#
# Но не по сообщению на каждый скан: полку чистят подряд, и десяток бутылок
# превратился бы в десяток сообщений — а первое из них ушло бы раньше, чем
# человек успел нажать крестик и вернуть бутылку назад. Поэтому копим и шлём
# одним письмом через полминуты тишины; возврат за это время просто вынимает
# строку из письма.
DROP_QUIET = 25                       # секунд тишины до отправки
_DROPS: dict = {}                     # кто убирал → накопленное


def _plural(n, one, few, many) -> str:
    n = abs(int(n or 0)) % 100
    d = n % 10
    if 10 < n < 20: return many
    if 1 < d < 5:   return few
    if d == 1:      return one
    return many


async def _drop_send(me: int) -> None:
    try:
        await asyncio.sleep(DROP_QUIET)
    except asyncio.CancelledError:
        return
    st = _DROPS.pop(me, None)
    if not st or not st["items"]:
        return
    try:
        from owner_routes import notify_owners_force, _md
    except Exception as e:                       # noqa: BLE001
        log.error(f"[qr] сообщение об удалении не отправлено: {e}")
        return
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    n = len(st["items"])
    строки = [
        "✂️ *Убрано из реестра*",
        f"{_md(st['who'])} убрал {n} "
        + _plural(n, "бутылку", "бутылки", "бутылок"),
        "",
    ]
    for it in st["items"][:30]:
        d = it.get("district") or ""
        где = f"{OFFICE_CODES.get(d, '')} {OFFICE_NAMES.get(d, '')}".strip() or d
        часть = [it.get("product_name") or "позиция не указана"]
        if it.get("label"): часть.append(it["label"])
        if где: часть.append(где)
        if it.get("was") == "written": часть.append("была списана")
        снято = it.get("off")
        if снято is not None:
            часть.append(f"со склада −{снято:g}".replace(".", ",") if снято else "на складе не числилась")
        строки.append("• " + _md(" · ".join(часть)))
    if n > 30:
        строки.append(f"…и ещё {n - 30}")
    try:
        await notify_owners_force("qr.dropped", "\n".join(строки))
    except Exception as e:                       # noqa: BLE001
        log.error(f"[qr] сообщение об удалении не ушло: {e}")


def _drop_note(me: int, who: str, item: dict) -> None:
    st = _DROPS.setdefault(me, {"who": "—", "items": [], "task": None})
    if who:
        st["who"] = who
    st["items"].append(item)
    if st["task"]:
        st["task"].cancel()
    st["task"] = asyncio.create_task(_drop_send(me))


def _drop_forget(me: int, code: str) -> None:
    """Бутылку вернули — вычёркиваем её из ещё не ушедшего письма."""
    st = _DROPS.get(me)
    if not st:
        return
    st["items"] = [x for x in st["items"] if x.get("code") != code]
    if not st["items"]:
        if st["task"]:
            st["task"].cancel()
        _DROPS.pop(me, None)


@require_owner
async def handle_drop(request):
    """Удалить товар: бутылка уходит из реестра и со склада района.

    Владелец, 20 дек 2026: «почему удалить qr код бутылки не списывает бутылку
    со склада». В ответе — остаток позиции до и после (stock): человек сразу
    видит, что снялось. Числа равны — снимать было нечего: бутылки на складе не
    числилось, последняя ревизия района её на полке не видела
    (stock_routes._life_held).

    Не стираем: запись остаётся со статусом «удалена», и потому решение
    отменяемо, а история бутылки не пропадает вместе с ней."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    import stock_routes as _st
    есть = await db.qr_get(code) or {}
    было = None
    if есть and есть.get("status") != "deleted":
        было = await _st.on_stock(есть.get("district") or "", есть.get("product_id") or "")
    doc = await db.qr_drop(code, request.get("owner_id") or 0,
                           datetime.now(timezone.utc))
    if not doc:
        old = await db.qr_get(code)
        return web.json_response(
            {"error": "already_deleted" if old else "unknown_code", "code": code},
            status=404, headers=CORS_HEADERS)
    район, pid = doc.get("district") or "", doc.get("product_id") or ""
    await _st.audit_code_sync(code)
    стало = None if было is None else await _st.on_stock(район, pid)
    склад = None
    if стало is not None:
        from config_offices import OFFICE_CODES
        склад = {"code": OFFICE_CODES.get(район, ""), "was": было, "now": стало}
    log.info(f"[qr] убрана из реестра {doc.get('label') or code}"
             + (f" · склад {район}: {было:g} → {стало:g}" if склад else ""))
    # Имя приходит от приложения; если его нет — берём из базы. «—» вместо
    # человека в таком сообщении обесценивает его целиком.
    кто = str(body.get("as") or "").strip()[:40]
    if not кто:
        кто = await _who(request.get("owner_id") or 0)
    _drop_note(request.get("owner_id") or 0, кто,
               {"code": code, "label": doc.get("label") or "",
                "product_name": doc.get("product_name") or "",
                "district": район,
                "was": doc.get("status") or "",
                "off": round(было - стало, 2) if склад else None})
    return web.json_response({
        "ok": True, "code": code,
        "label": doc.get("label") or "",
        "product_id": pid,
        "product_name": doc.get("product_name") or "",
        "district": район,
        "was": doc.get("status") or "active",
        "stock": склад,
        "at": str(doc.get("at") or ""),
        "story": await _story(doc),
    }, headers=CORS_HEADERS,
       dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_drop_undo(request):
    """Вернуть бутылку в реестр и на склад — тем же статусом, с каким убирали.

    Район с тех пор пересчитали — снимок записан без неё, и отменить удаление
    задним числом нельзя: бутылка встаёт на склад сейчас, как внесённая."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    ok = await _drop_undo(code, request.get("owner_id") or 0)
    return web.json_response({"ok": ok, "code": code}, headers=CORS_HEADERS)


async def _drop_undo(code: str, me: int) -> bool:
    """Отменить «Удалить товар». Одна дорога у крестика в ленте
    (handle_drop_undo) и у возврата наименования (handle_relabel_undo)."""
    import stock_routes as _st
    old = await db.qr_get(code) or {}
    район = old.get("district") or ""
    if (old.get("status") == "deleted" and (old.get("was") or "active") == "active"
            and await _st.counted_since(район, old.get("del_at"))):
        ok = bool((await db.qr_readd(
            code, old.get("product_id") or "", old.get("product_name") or "", район, me,
            datetime.now(timezone.utc), old.get("label") or "",
            {"src": "new", "qty": old.get("qty") or 1, "origin": район})).get("ok"))
    else:
        ok = await db.qr_drop_undo(code)
    if ok:
        log.info(f"[qr] удаление отменено {code}")
        _drop_forget(me, code)
        await _st.audit_code_sync(code)
    return ok


# ── смена наименования ──────────────────────────────────────────────────────
# Владелец, 22 дек 2026: «во внести удалить товар ещё опцию поменять
# наименование… чтобы когда я сканировал товар, он предлагал выбрать, что это на
# самом деле за товар, и вносил под правильным наименованием», и следом: «она
# должна сразу менять позицию на складе… если на абсолюте стоит от любого
# шампанского QR-код… со склада должно одно шампанское убраться, а один абсолют
# прибавится».
#
# Это «Удалить товар» и «Внести новый товар» одним сканом, на том же районе, где
# код числится: удаление снимает бутылку прежним названием — сколько её на
# складе числилось (stock_routes._life_held), — внесение ставит её выбранным, той
# же дорогой, что у кнопки (_place: и остаток приёмки, и идущие ревизии). Своей
# арифметики склада здесь нет, поэтому итог не может разойтись с двумя кнопками
# (tools/test_qr_relabel.py сверяет их на случайных историях). Ревизии района,
# «не наш район», решения — не про эту кнопку: район — тот, что записан у кода.
#
# «Вернуть как было» — тоже две прежние дороги: отмена внесения (_scan_undo) и
# отмена удаления (_drop_undo), ровно то, что делают крестики двух кнопок: запись
# кода становится прежней, будто смены не было. Район с тех пор пересчитали или
# бутылку уже трогали — «как не было» не сделать, и возврат — это обратная смена
# сейчас (так же отмена удаления после пересчёта вносит бутылку заново).
#
# Менять можно только бутылку, которая в остатке (active): у убранной, списанной
# и проданной менять на складе нечего — ей сначала вернуться в реестр.
_RELABELS: dict = {}                  # кто менял → накопленное для письма владельцу
_RELABEL_LOCKS: dict = {}             # код → [замок, сколько ждут]: два запроса про одну бутылку — по очереди


def _relabel_life(doc: dict) -> str:
    """Чем нынешняя жизнь кода отличается от прежних: момент возврата в реестр,
    а у кода, который не возвращали, — момент записи."""
    return str((doc or {}).get("re_at") or (doc or {}).get("at") or "")


def _relabel_mark(doc: dict) -> dict:
    """Отметка смены наименования у НЫНЕШНЕЙ жизни кода (db.qr_relabel_mark) или
    {}: убрали и внесли с тех пор — отметка осталась от прежней жизни."""
    m = (doc or {}).get("relabel") or {}
    return m if m and str(m.get("life") or "") == _relabel_life(doc) else {}


def _relabel_shut(doc: dict | None) -> str:
    """Почему наименование у этого кода не сменить, или ''."""
    if not doc:
        return "unknown_code"
    st = (doc.get("status") or "active").strip()
    if st != "active":
        return st if st in ("deleted", "written", "sold") else "unavailable"
    from config_offices import OFFICE_IDS
    if (doc.get("district") or "") not in OFFICE_IDS:
        return "no_district"
    return ""


def _relabel_view(code: str, doc: dict) -> dict:
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    район = doc.get("district") or ""
    return {"ok": True, "code": code, "label": doc.get("label") or "",
            "district": район, "district_code": OFFICE_CODES.get(район, ""),
            "district_name": OFFICE_NAMES.get(район, ""),
            "from": {"id": doc.get("product_id") or "", "name": doc.get("product_name") or ""}}


def _relabel_units(doc: dict) -> dict:
    """Единицы для экрана выбора: сколько несёт этот код сейчас (qty) и у каких
    позиций код — полкоробки (halves, пиво); у остальных код — бутылка."""
    import stock_routes as _st
    from operator_routes import _catalog_by_id
    кат = _catalog_by_id()
    return {"qty": _st.code_units(doc, кат.get(doc.get("product_id") or "") or {}),
            "halves": sorted(pid for pid, p in кат.items() if _st.code_qty(p) != 1)}


def _relabel_no(code: str, error: str, **more) -> dict:
    return {"ok": False, "error": error, "code": code, **more}


def _relabel_out(d: dict):
    """Ответ приложению: отказ — с причиной и кодом HTTP по ней."""
    e = "" if d.get("ok") else str(d.get("error") or "unavailable")
    status = 200 if not e else 404 if e == "unknown_code" else 400 if e in (
        "empty_code", "invalid_json", "invalid_product") else 409
    return web.json_response(d, status=status, headers=CORS_HEADERS)


async def _relabel_locked(code: str, job):
    """Два запроса про одну бутылку — по очереди: второй увидит уже сделанное."""
    замок = _RELABEL_LOCKS.setdefault(code, [asyncio.Lock(), 0])
    замок[1] += 1
    try:
        async with замок[0]:
            return await job()
    finally:
        замок[1] -= 1
        if not замок[1]:
            _RELABEL_LOCKS.pop(code, None)


def _relabel_op(body: dict) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", str(body.get("op") or ""))[:96]


@require_owner
async def handle_relabel_preview(request):
    """Что за бутылка по этому коду — первый шаг смены наименования: под чем
    она записана и на каком районе. Ничего не меняет."""
    try:
        body = await request.json()
    except Exception:
        return _relabel_out(_relabel_no("", "invalid_json"))
    code = _clean(body.get("code"))
    if not code:
        return _relabel_out(_relabel_no("", "empty_code"))
    doc = await db.qr_get(code)
    нет = _relabel_shut(doc)
    return _relabel_out(_relabel_no(code, нет) if нет else {**_relabel_view(code, doc), **_relabel_units(doc)})


@require_owner
async def handle_relabel(request):
    """Поменять наименование: бутылка с этим кодом — на самом деле позиция to_id.

    На районе, где код числится, сразу: прежняя позиция −1 (если бутылка на
    складе числилась), выбранная +1. В ответе — остатки обеих до и после
    (stock): человек видит, что снялось и что встало.

    from_id — под чем код был записан, когда человек выбирал: записали иначе,
    пока он выбирал, — «stale», пусть сканирует заново. op — метка запроса от
    приложения: тот же запрос, пришедший второй раз (ответ не дошёл), вторую
    смену не делает и получает прежний ответ."""
    try:
        body = await request.json()
    except Exception:
        return _relabel_out(_relabel_no("", "invalid_json"))
    code = _clean(body.get("code"))
    if not code:
        return _relabel_out(_relabel_no("", "empty_code"))
    to_id = str(body.get("to_id") or "").strip()
    from_id = str(body.get("from_id") or "").strip()
    from operator_routes import _catalog_by_id
    p = _catalog_by_id().get(to_id)
    if not p:
        return _relabel_out(_relabel_no(code, "invalid_product"))
    me = request.get("owner_id") or 0
    return _relabel_out(await _relabel_locked(
        code, lambda: _relabel(code, to_id, p, from_id, _relabel_op(body), me, body)))


async def _relabel(code: str, to_id: str, p: dict, from_id: str, op: str, me: int, body: dict) -> dict:
    import stock_routes as _st
    doc = await db.qr_get(code)
    нет = _relabel_shut(doc)
    if нет:
        return _relabel_no(code, нет)
    pid, район = doc.get("product_id") or "", doc.get("district") or ""
    метка = _relabel_mark(doc)
    if op and метка.get("op") == op and pid == to_id:
        # Тот же запрос второй раз: смена уже сделана — отвечаем тем же.
        return {**_relabel_view(code, doc), "again": True, "op": op,
                "from": {"id": метка.get("from_id") or "", "name": метка.get("from_name") or ""},
                "to": {"id": pid, "name": doc.get("product_name") or ""},
                "stock": метка.get("stock"), "intake": метка.get("intake") or "",
                "found": метка.get("found")}
    if pid == to_id:
        return _relabel_no(code, "same_product")
    if from_id and from_id != pid:
        return _relabel_no(code, "stale", **{"from": _relabel_view(code, doc)["from"]})
    было = await _st.on_stock_many(район, (pid, to_id))
    now = datetime.now(timezone.utc)
    prev = await db.qr_drop(code, me, now)
    if not prev:
        return _relabel_no(code, "busy")              # код убрали, пока мы читали
    await _st.audit_code_sync(code)
    placed, сбой = {}, ""
    if (prev.get("product_id") or "") != pid or (prev.get("status") or "active") != "active":
        сбой = "stale"                                # запись сменили между чтением и удалением
    else:
        try:
            placed = await _place(code, to_id, p, район, me, {"as": body.get("as")}, now)
        except Exception as e:                        # noqa: BLE001
            log.error(f"[qr] смена наименования {code[:40]}: внести не вышло: {e}")
        if not (placed.get("ok") and placed.get("new")):
            сбой = "busy" if placed.get("error") == "busy" else "unavailable"
    if сбой:
        # Не встала под новым названием — возвращаем, как было: бутылка не
        # должна пропасть со склада на полпути.
        вернули = await db.qr_drop_undo(code)
        await _st.audit_code_sync(code)
        log.warning(f"[qr] смена наименования {prev.get('label') or code[:40]} не сделана ({сбой})"
                    + ("" if вернули else " — запись прежней не вернулась"))
        return _relabel_no(code, сбой, **({"by": placed.get("by") or ""} if сбой == "busy" else {}))
    стало = await _st.on_stock_many(район, (pid, to_id))
    склад = None
    if было is not None and стало is not None:
        склад = {"from": {"was": было.get(pid, 0), "now": стало.get(pid, 0)},
                 "to": {"was": было.get(to_id, 0), "now": стало.get(to_id, 0)}}
    doc2 = await db.qr_get(code) or {}
    старое, новое = prev.get("product_name") or "", p.get("name", "")
    прежняя = _relabel_mark(prev)                     # меняют второй раз подряд — первое внесение то же
    await db.qr_relabel_mark(code, {
        "life": _relabel_life(doc2), "op": op, "at": now.isoformat(), "by": me,
        "first_at": прежняя.get("first_at") or prev.get("at"),
        "first_by": прежняя.get("first_by") or prev.get("by") or 0,
        "from_id": pid, "from_name": старое, "stock": склад, "intake": placed.get("intake") or "",
        "found": placed.get("found") or None})
    log.info(f"[qr] смена наименования {prev.get('label') or code[:40]} · {район}: {старое} → {новое}"
             + _relabel_stock_log(склад)
             + (f" · в приёмку {placed['intake']}" if placed.get("intake") else ""))
    _relabel_note(me, await _relabel_who(body, me),
                  _relabel_item(code, район, pid, to_id, старое, новое, склад, bool(placed.get("found"))))
    return {**_relabel_view(code, doc2), "label": placed.get("label") or doc2.get("label") or "",
            "from": {"id": pid, "name": старое}, "to": {"id": to_id, "name": новое},
            "stock": склад, "intake": placed.get("intake") or "", "found": placed.get("found"),
            "op": op}


@require_owner
async def handle_relabel_undo(request):
    """Вернуть наименование, как было до смены.

    op — метка той смены, которую возвращают; from_id — под чем код записан
    сейчас, to_id — под чем был до смены. Этой смены у кода уже нет, а записан
    он как просят, — возврат сделан раньше (ответ не дошёл): отвечаем «уже»."""
    try:
        body = await request.json()
    except Exception:
        return _relabel_out(_relabel_no("", "invalid_json"))
    code = _clean(body.get("code"))
    if not code:
        return _relabel_out(_relabel_no("", "empty_code"))
    me = request.get("owner_id") or 0
    return _relabel_out(await _relabel_locked(code, lambda: _relabel_undo(
        code, _relabel_op(body), str(body.get("to_id") or "").strip(), me, body)))


async def _relabel_undo(code: str, op: str, to_id: str, me: int, body: dict) -> dict:
    import stock_routes as _st
    doc = await db.qr_get(code)
    if not doc:
        return _relabel_no(code, "unknown_code")
    pid, район = doc.get("product_id") or "", doc.get("district") or ""
    метка = _relabel_mark(doc)
    if not (op and метка.get("op") == op):
        if (doc.get("status") or "active") == "active" and to_id and pid == to_id:
            return {**_relabel_view(code, doc), "again": True, "undone": "done", "op": op,
                    "to": {"id": pid, "name": doc.get("product_name") or ""}}
        return _relabel_no(code, "stale", **{"from": _relabel_view(code, doc)["from"]})
    нет = _relabel_shut(doc)
    if нет:
        return _relabel_no(code, нет)
    старый, старое, новое = метка.get("from_id") or "", метка.get("from_name") or "", doc.get("product_name") or ""
    было = await _st.on_stock_many(район, (pid, старый))
    как = ""
    if not await _st.counted_since(район, doc.get("re_at") or doc.get("at")):
        шаг = await _scan_undo(code, int(me or 0), body)   # запись снова убрана, как сразу после удаления
        if шаг.get("ok"):
            if not await _drop_undo(code, me):             # …и снова в остатке, какой была до смены
                log.error(f"[qr] возврат наименования {code[:40]}: внесение отменено, удаление — нет")
                return _relabel_no(code, "unavailable")
            как = "exact"
        elif шаг.get("why") == "busy":
            return _relabel_no(code, "busy", by=шаг.get("by") or "")
    if not как:
        # Район пересчитали или бутылку с тех пор трогали — обратная смена сейчас.
        from operator_routes import _catalog_by_id
        p = _catalog_by_id().get(старый)
        if not p:
            return _relabel_no(code, "invalid_product")
        r = await _relabel(code, старый, p, pid, (op + "-r")[:96], me, body)
        return {**r, "undone": "reverse"} if r.get("ok") else r
    стало = await _st.on_stock_many(район, (pid, старый))
    склад = None
    if было is not None and стало is not None:
        склад = {"from": {"was": было.get(pid, 0), "now": стало.get(pid, 0)},
                 "to": {"was": было.get(старый, 0), "now": стало.get(старый, 0)}}
    doc2 = await db.qr_get(code) or {}
    log.info(f"[qr] наименование возвращено {doc2.get('label') or code[:40]} · {район}: {новое} → {старое}"
             + _relabel_stock_log(склад))
    _relabel_note(me, await _relabel_who(body, me), _relabel_item(code, район, pid, старый, новое, старое, склад))
    return {**_relabel_view(code, doc2), "from": {"id": pid, "name": новое},
            "to": {"id": старый, "name": старое}, "stock": склад, "undone": "exact", "op": op}


def _relabel_stock_log(склад: dict | None) -> str:
    return (f" · склад {склад['from']['was']:g} → {склад['from']['now']:g} и "
            f"{склад['to']['was']:g} → {склад['to']['now']:g}") if склад else ""


async def _relabel_who(body: dict, me: int) -> str:
    return str(body.get("as") or "").strip()[:40] or await _who(me)


def _relabel_item(code: str, район: str, from_id: str, to_id: str, было: str, стало: str,
                  склад: dict | None, found: bool = False) -> dict:
    """Строка письма. found — бутылка встала наклейкой на ревизии (_place): в
    остатке её пока нет, её посчитает ревизия."""
    return {"code": code, "district": район, "from_id": from_id, "to_id": to_id,
            "from_name": было, "to_name": стало, "found": found,
            "off": round(склад["from"]["was"] - склад["from"]["now"], 2) if склад else None,
            "on": round(склад["to"]["now"] - склад["to"]["was"], 2) if склад else None}


# Письмо владельцу — как об убранных бутылках и по той же причине: смена
# наименования — это минус одной позиции и плюс другой, сделанные руками. Без
# письма ею можно было бы снять со склада дорогую бутылку, записав её дешёвой, —
# и об этом никто бы не узнал, хотя «Удалить товар» о том же самом пишет. Копим
# так же, полминуты тишины; смену, которую тут же вернули обратно, из письма
# вынимаем.
async def _relabel_send(me: int) -> None:
    try:
        await asyncio.sleep(DROP_QUIET)
    except asyncio.CancelledError:
        return
    st = _RELABELS.pop(me, None)
    if not st or not st["items"]:
        return
    try:
        from owner_routes import notify_owners_force, _md
    except Exception as e:                       # noqa: BLE001
        log.error(f"[qr] сообщение о смене наименования не отправлено: {e}")
        return
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    n = len(st["items"])
    строки = [
        "🔁 *Смена наименования*",
        f"{_md(st['who'])} сменил наименование у {n} "
        + _plural(n, "бутылки", "бутылок", "бутылок"),
        "",
    ]
    for it in st["items"][:30]:
        d = it.get("district") or ""
        где = f"{OFFICE_CODES.get(d, '')} {OFFICE_NAMES.get(d, '')}".strip() or d
        часть = [f"{it.get('from_name') or '—'} → {it.get('to_name') or '—'}"]
        if где: часть.append(где)
        снято, встало = it.get("off"), it.get("on")
        if снято is not None:
            часть.append(f"со склада −{снято:g}".replace(".", ",") if снято else "на складе не числилась")
        if встало is not None:
            часть.append(f"на склад +{встало:g}".replace(".", ",") if встало
                         else "наклейка на ревизии" if it.get("found") else "остаток прежний")
        строки.append("• " + _md(" · ".join(часть)))
    if n > 30:
        строки.append(f"…и ещё {n - 30}")
    try:
        await notify_owners_force("qr.relabel", "\n".join(строки))
    except Exception as e:                       # noqa: BLE001
        log.error(f"[qr] сообщение о смене наименования не ушло: {e}")


def _relabel_note(me: int, who: str, item: dict) -> None:
    st = _RELABELS.setdefault(me, {"who": "—", "items": [], "task": None})
    if who:
        st["who"] = who
    # Вернули обратно то, о чём ещё не написали, — в письме не будет ни того, ни другого.
    назад = next((x for x in st["items"] if x.get("code") == item.get("code")
                  and x.get("from_id") == item.get("to_id") and x.get("to_id") == item.get("from_id")), None)
    if назад:
        st["items"].remove(назад)
    else:
        st["items"].append(item)
    if st["task"]:
        st["task"].cancel()
    if not st["items"]:
        _RELABELS.pop(me, None)
        return
    st["task"] = asyncio.create_task(_relabel_send(me))


@require_owner
async def handle_list(request):
    """Что уже записано по позиции на точке.

    Экран сканирования открывается не с нуля: если полку считали вчера, эти
    бутылки надо видеть — иначе человек не понимает, продолжает он счёт или
    начинает заново."""
    pid = (request.query.get("product_id") or "").strip()
    district = (request.query.get("district") or "").strip()
    if not pid:
        return web.json_response({"error": "product_required"}, status=400,
                                 headers=CORS_HEADERS)
    rows = await db.qr_list(pid, district)
    return web.json_response({"items": rows, "total": len(rows)},
                             headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


@require_owner
async def handle_found_list(request):
    """Коды, которые водители нашли на мешках, а в реестре их нет.

    Решение за владельцем: оставить как есть или зачислить на склад позицией
    (25 сен 2026). Сам водитель позицию выбрать не может — он видит мешок, а
    не то, чем его считать."""
    from config_offices import OFFICE_CODES, OFFICE_NAMES
    rows = []
    for r in await db.qr_found_list("open"):
        # Код с тех пор попал в реестр другим путём — приёмкой, например:
        # водитель проверил бутылку за минуту до того, как её принять
        # (13 ноя 2026, две Chivas 18Y на B1). Находка решена, показывать нечего.
        doc = await db.qr_get(r.get("code") or "")
        if doc and (doc.get("status") or "active") != "deleted":
            try:
                await db.qr_found_close(r.get("code") or "", "added", "")
            except Exception as e:                   # noqa: BLE001
                log.warning(f"[qr] находка {r.get('code')} не закрыта: {e}")
            continue
        rows.append(r)
    return web.json_response({"rows": [{
        "code": r.get("code"), "driver": r.get("driver") or "",
        "district": r.get("district") or "",
        "district_code": OFFICE_CODES.get(r.get("district") or "", ""),
        "district_name": OFFICE_NAMES.get(r.get("district") or "", ""),
        "at": str(r.get("at") or ""),
    } for r in rows]}, headers=CORS_HEADERS)


@require_owner
async def handle_found_skip(request):
    """«Ничего с ним не делать»: находка уходит с экрана, код в учёт не идёт."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    ok = await db.qr_found_close(code, "ignored", str(body.get("as") or "")[:60])
    log.info(f"[qr] найденный код {code} оставлен без учёта: {ok}")
    return web.json_response({"ok": True, "closed": ok}, headers=CORS_HEADERS)


@require_owner
async def handle_lookup(request):
    """Что это за бутылка. Сюда же ляжет её история операций."""
    code = _clean(request.match_info.get("code"))
    doc = await db.qr_get(code)
    if not doc:
        return web.json_response({"error": "unknown_code", "code": code},
                                 status=404, headers=CORS_HEADERS)
    doc["story"] = await _story(doc)
    return web.json_response(doc, headers=CORS_HEADERS,
                             dumps=lambda o: __import__("json").dumps(o, default=str))


# ── проверка бутылок ────────────────────────────────────────────────────────
# Подошли к машине водителя и просканировали, что он в ней возит. Это не
# ревизия склада, а проверка человека: главный ответ — «наша бутылка или нет».
#
# Вердикт считает сервер, а не приложение: правило одно на всех, и подменить
# его с телефона нельзя.
#
#   ok             наша, в остатке — зелёная
#   sold           наша, ушла с заказом: водитель её и везёт — зелёная
#   written        наша, но списана — жёлтая: списанное ездить не должно
#   other_district наша, но заведена на другом районе — жёлтая: так бывает,
#                  когда перекидывают товар, но знать об этом надо
#   alien          в реестре нет — красная, это и есть повод для флажка
VERDICTS = ("ok", "sold", "written", "other_district", "alien")


def _verdict(doc: dict, driver_district: str) -> str:
    if not doc:
        return "alien"
    st = (doc.get("status") or "active").strip()
    # Убранная из реестра бутылка — для проверки та же чужая: в остатке её нет.
    if st == "deleted":
        return "alien"
    if st == "written":
        return "written"
    d = (doc.get("district") or "").strip()
    if driver_district and d and d != driver_district:
        return "other_district"
    return "sold" if st == "sold" else "ok"


def _driver_district(name: str) -> str:
    if not name:
        return ""
    import config_staff as staff
    return staff.district_map().get(name, "")      # с уехавшими: бутылка прошлого дня — его района


@require_owner
async def handle_check_start(request):
    """Начать проверку. Водитель необязателен: бывает и свободная проверка."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    driver = str(body.get("driver") or "").strip()
    if driver:
        import config_staff as staff
        await _staff_fresh()
        if driver not in staff.all_driver_names():
            return web.json_response({"error": "unknown_driver"}, status=400,
                                     headers=CORS_HEADERS)
    me = request.get("owner_id") or 0
    who = str(body.get("as") or "").strip()
    cid = await db.qr_check_start(driver, _driver_district(driver), me, who)
    log.info(f"[qr] проверка начата · {driver or 'свободная'} · {who or me}")
    return web.json_response({"ok": True, "check_id": cid, "driver": driver},
                             headers=CORS_HEADERS)


@require_owner
async def handle_check_scan(request):
    """Проверить одну бутылку и записать её в проверку."""
    try:
        body = await request.json()
    except Exception:
        return web.json_response({"error": "invalid_json"}, status=400, headers=CORS_HEADERS)
    code = _clean(body.get("code"))
    if not code:
        return web.json_response({"error": "empty_code"}, status=400, headers=CORS_HEADERS)
    cid = str(body.get("check_id") or "").strip()
    chk = await db.qr_check_get(cid) if cid else None
    if not chk:
        return web.json_response({"error": "no_check"}, status=400, headers=CORS_HEADERS)

    doc = await db.qr_get(code)
    verdict = _verdict(doc, chk.get("district") or "")
    item = {
        "code": code,
        "at": datetime.now(timezone.utc),
        "verdict": verdict,
        "label": (doc or {}).get("label") or "",
        "product_id": (doc or {}).get("product_id") or "",
        "product_name": (doc or {}).get("product_name") or "",
        "district": (doc or {}).get("district") or "",
        "status": (doc or {}).get("status") or "",
        "added_at": str((doc or {}).get("at") or ""),
    }
    fresh = await db.qr_check_add(cid, item)
    if verdict == "alien":
        log.warning(f"[qr] чужая бутылка при проверке {chk.get('driver') or 'свободной'}: {code[:40]}")
    # Закупка и продажа — в карточку бутылки (владелец, 19 сен 2026: «когда
    # проверку бутылки по скану делаешь, там внизу, где вся информация, ещё
    # писать закупочную цену и продажную»). В проверку не пишем: цена живёт
    # в каталоге, и проверка не должна её замораживать.
    money = {}
    try:
        import stock_value
        money = await stock_value.unit_money(item["product_id"])
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[qr] цены для проверки не прочитались: {e}")
    return web.json_response({"ok": True, "new": fresh, **item, **money,
                              "at": item["at"].isoformat()}, headers=CORS_HEADERS)


@require_owner
async def handle_check_end(request):
    """Закрыть проверку. Про чужие бутылки владелец узнаёт разом, по итогу:
    сообщение на каждую превратило бы проверку в очередь уведомлений."""
    try:
        body = await request.json()
    except Exception:
        body = {}
    cid = str(body.get("check_id") or "").strip()
    chk = await db.qr_check_end(cid)
    if not chk:
        return web.json_response({"error": "no_check"}, status=404, headers=CORS_HEADERS)
    bad, warn = chk.get("bad", 0), chk.get("warn", 0)
    who = chk.get("driver") or "свободная проверка"
    log.info(f"[qr] проверка закрыта · {who} · {chk.get('total',0)} шт · чужих {bad}")
    if bad:
        try:
            from owner_routes import notify_owners_force
            alien = [i for i in chk.get("items", []) if i.get("verdict") == "alien"]
            await notify_owners_force(
                "qr.alien",
                f"🚩 *Проверка бутылок — {_md(who)}*\n"
                f"Проверено: {chk.get('total', 0)}\n"
                f"*Не наших: {bad}*" + (f" · вопросов: {warn}" if warn else "") + "\n"
                + "\n".join(f"`{str(i.get('code',''))[:28]}`" for i in alien[:5]))
        except Exception as e:
            log.error(f"[qr] уведомление о чужих: {e}")
    return web.json_response({"ok": True, **_check_view(chk)}, headers=CORS_HEADERS)


def _md(s: str) -> str:
    return str(s or "").replace("*", "").replace("_", "").replace("`", "")


def _iso(v) -> str:
    """Момент для клиента — всегда с поясом. Монга отдаёт datetime без tzinfo,
    хотя писали UTC: str() такого времени («2026-11-07 11:13:58») телефон читал
    как местное, и проверка, сделанная в 15:13 по Дубаю, на главном экране
    стояла как 11:13, а в истории — как 15:13 (владелец, 8 ноя 2026: «история
    проверки бутылки не понятная»)."""
    if isinstance(v, datetime):
        if v.tzinfo is None:
            v = v.replace(tzinfo=timezone.utc)
        return v.isoformat()
    return str(v or "")


def _checker(c: dict) -> str:
    """Кто проверял — рабочим именем: старший из AMBAR_SENIOR_STAR_IDS или из
    таблицы имён, иначе так, как назвался телеграм («STAR», «Am Bar»)."""
    import config_staff as staff
    try:
        tid = int(c.get("by") or 0)
    except (TypeError, ValueError):
        tid = 0
    return (staff.senior_star_by_tg(tid) or staff.DISPLAY_NAMES.get(tid)
            or str(c.get("by_name") or "").strip())


def _check_view(c: dict) -> dict:
    who = _checker(c)
    return {
        "id": c.get("id") or "",
        "driver": c.get("driver") or "",
        "district": c.get("district") or "",
        "by_name": who,
        "who": who,
        "at": _iso(c.get("at")),
        "open": bool(c.get("open")),
        "total": c.get("total", 0),
        "bad": c.get("bad", 0),
        "warn": c.get("warn", 0),
        "items": [{**i, "at": _iso(i.get("at"))} for i in (c.get("items") or [])],
    }


@require_owner
async def handle_checks(request):
    """История проверок и флажки по водителям.

    Флажок — не наказание, а повод спросить: у этого водителя за период
    находили бутылки не из реестра.
    """
    try:
        days = max(1, min(180, int(request.query.get("days", "30") or 30)))
    except ValueError:
        days = 30
    rows = await db.qr_checks(days)
    # Проверка, в которой ничего не отсканировали, — нажатая и брошенная
    # кнопка, а не проверка: ни в истории, ни в счёте, ни во флажках её нет
    # (на 8 ноя 2026 таких было 6 из 29, две из них «у Худобы»).
    rows = [c for c in rows if c.get("total")]
    by_driver = {}
    for c in rows:
        n = c.get("driver") or ""
        if not n:
            continue
        d = by_driver.setdefault(n, {"driver": n, "checks": 0, "bottles": 0,
                                     "bad": 0, "warn": 0, "last": ""})
        d["checks"] += 1
        d["bottles"] += c.get("total", 0)
        d["bad"] += c.get("bad", 0)
        d["warn"] += c.get("warn", 0)
        d["last"] = d["last"] or str(c.get("at") or "")
    return web.json_response({
        "days": days,
        "checks": [_check_view(c) for c in rows],
        "drivers": sorted(by_driver.values(), key=lambda x: (-x["bad"], -x["checks"])),
        "totals": {"checks": len(rows),
                   "bottles": sum(c.get("total", 0) for c in rows),
                   "bad": sum(c.get("bad", 0) for c in rows)},
    }, headers=CORS_HEADERS)


async def _staff_fresh():
    import config_staff as staff
    try:
        await staff.sync()
    except Exception as e:
        log.warning(f"[qr] перестановка не прочитана: {e}")


@require_owner
async def handle_drivers(request):
    """Кого можно проверить: водители по районам, как их видит владелец."""
    await _staff_fresh()
    import config_staff as staff
    from config_offices import OFFICE_IDS, OFFICE_CODES, OFFICE_NAMES
    return web.json_response({
        "districts": [{"id": d, "code": OFFICE_CODES.get(d, ""),
                       "name": OFFICE_NAMES.get(d, d),
                       # Проверять машину уехавшего незачем — его тут нет.
                       "drivers": staff.here(staff.DISTRICT_DRIVERS.get(d, []))}
                      for d in OFFICE_IDS],
    }, headers=CORS_HEADERS)


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


def setup(app):
    r = app.router
    routes = (
        ("/api/owner/qr",             handle_stats,  "GET"),
        ("/api/owner/qr/list",        handle_list,   "GET"),
        ("/api/owner/qr/history",     handle_history, "GET"),
        ("/api/owner/qr/scan",        handle_scan,   "POST"),
        ("/api/owner/qr/lock",        handle_lock,   "POST"),
        ("/api/owner/qr/unlock",      handle_unlock, "POST"),
        ("/api/owner/qr/undo",        handle_undo,   "POST"),
        ("/api/owner/qr/drop",        handle_drop,   "POST"),
        ("/api/owner/qr/drop/undo",   handle_drop_undo, "POST"),
        ("/api/owner/qr/relabel/preview", handle_relabel_preview, "POST"),
        ("/api/owner/qr/relabel",     handle_relabel, "POST"),
        ("/api/owner/qr/relabel/undo", handle_relabel_undo, "POST"),
        ("/api/owner/qr/code/{code}", handle_lookup, "GET"),
        ("/api/owner/qr/found",       handle_found_list, "GET"),
        ("/api/owner/qr/found/skip",  handle_found_skip, "POST"),
        ("/api/owner/qr/drivers",     handle_drivers, "GET"),
        ("/api/owner/qr/checks",      handle_checks,  "GET"),
        ("/api/owner/qr/check/start", handle_check_start, "POST"),
        ("/api/owner/qr/check/scan",  handle_check_scan,  "POST"),
        ("/api/owner/qr/check/end",   handle_check_end,   "POST"),
    )
    seen = set()
    for path, handler, method in routes:
        if path not in seen:
            r.add_route("OPTIONS", path, _opt); seen.add(path)
        r.add_route(method, path, handler)   # любой метод: словарь из двух ронял петлю на DELETE
    log.info("[qr] routes mounted")
