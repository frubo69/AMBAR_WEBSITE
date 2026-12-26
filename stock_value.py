"""Сколько склад стоит: в учётных единицах, в закупке и в продаже.

Единица — бутылка, у пива коробка (0,5 — двенадцать банок, 1 — двадцать
четыре): так ведут лист операторы и так считает владелец, банками — никогда.

Экран склада отвечал на один вопрос — сколько бутылок лежит. Но у владельца
вопросов три, и два из них про деньги: во сколько эти бутылки обошлись и
сколько за них выручим. Причём выручка двойная: цена в приложении и цена по
прайсу — это разные деньги, и разница между ними есть у каждой позиции.

Откуда что берётся
------------------
Остаток по позициям и районам — из основы рабочей таблицы, по которой
собирается заявка в магазин (`_district_base`): последний пересчёт плюс приход
и минус то, что с тех пор продали и разбили. Это единственное место, где
известно, сколько чего лежит В КАЖДОМ районе, а не всего. Берём именно основу,
а не готовые строки заявки: в них позиция без потребности не попадает, а
каталог нужен целиком.

Цены — из каталога, и их там по две на каждую учётную единицу: `price*` берёт
приложение, `price*_full` стоит по прайсу. У пива единица — коробка, поэтому
цены за коробку отдельные, и делить их на 24 нельзя: коробка стоит не как 24
банки.

Закупка — отдельная история. Своей себестоимости у товара в каталоге нет,
там только продажные цены. Настоящий прайс лежит в двух местах, и берём их
по очереди: сначала ручная правка владельца (она главнее всего), потом
`config_cost.py` — прайс магазина, перенесённый с листа, потом цена из
поставки, если её кто-то вносил.

Чего не знаем — не выдумываем: позиция без цены выпадает из суммы закупки, а
рядом с суммой стоит доля склада, которую она покрывает. Подставить продажную
цену вместо себестоимости нельзя — это не оценка, а враньё, неотличимое от
факта.
"""
from __future__ import annotations

import logging
import time as _t

from aiohttp import web

import db
import stock_routes
from owner_auth import require_owner

log = logging.getLogger(__name__)

CORS_HEADERS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, OPTIONS",
}

SUPPLY_LOOKBACK = 40        # по скольким последним поставкам ищем цену закупки
_COST: dict = {"at": 0.0, "map": {}}
COST_TTL = 30 * 60


def _sheet_cost() -> dict:
    """Прайс магазина с листа. Файл может отсутствовать — это не поломка."""
    try:
        import config_cost
        return dict(config_cost.COST)
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[value] прайс не прочитался: {e}")
        return {}


async def cost_map() -> dict:
    """Последняя известная цена закупки по каждой позиции, за учётную единицу.

    Свежая поставка перебивает старую: цена месячной давности хуже вчерашней,
    но лучше, чем ничего."""
    now = _t.monotonic()
    if _COST["map"] and now - _COST["at"] < COST_TTL:
        return _COST["map"]
    # Слоями, от слабого к сильному: поставка → лист → рука владельца.
    out: dict = {}
    src: dict = {}
    try:
        sups = await db.supply_list(limit=SUPPLY_LOOKBACK)
        for sup in reversed(sups or []):            # свежая поставка поверх старой
            # Цены других баз в закупочную цену позиции не идут (владелец,
            # 30 сен 2026: «не вписывай эти цены в учёт»): разовая покупка на
            # стороне — не то, во что нам обходится бутылка. Они живут при
            # своей базе (db.base_prices) и в сумме самой той закупки.
            if (sup.get("kind") or "main") == "extra":
                continue
            for pid, b in (sup.get("buys") or {}).items():
                try:
                    price = float((b or {}).get("price") or 0)
                except (TypeError, ValueError):
                    continue
                if price > 0:
                    out[pid] = price
                    src[pid] = "поставка"
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[value] поставки не прочитались: {e}")
    for pid, v in _sheet_cost().items():
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if v > 0:
            out[pid] = v
            src[pid] = "прайс"
    try:
        for pid, v in (await db.cost_overrides()).items():
            try:
                v = float((v or {}).get("price") or 0)
            except (TypeError, ValueError):
                continue
            if v > 0:
                out[pid] = v
                src[pid] = "вручную"
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[value] ручные цены не прочитались: {e}")
    _COST["map"] = out
    _COST["src"] = src
    _COST["at"] = now
    return out


def _half(v) -> float | int:
    """Количество до половины единицы: полкоробки пива — это 0,5, и терять
    её нельзя; целое отдаём целым, чтобы в ответе не было «530.0»."""
    v = round(float(v or 0) * 2) / 2
    return int(v) if v == int(v) else v


def _app_unit_price(p: dict, unit: int) -> int:
    """Цена учётной единицы в приложении. У коробки пива она своя и не равна
    цене банки, умноженной на 24."""
    if unit > 1:
        return int(p.get("price_24") or p.get("price_24_full")
                   or p.get("price_12") or 0)
    return int(p.get("price") or p.get("price_full") or 0)


async def unit_money(pid: str) -> dict:
    """Закупка и продажа одной учётной единицы позиции — те же числа, что на
    экране «Закупочные цены»: за бутылку, у пива за коробку. Закупки нет —
    cost None (не выдумываем); позиции нет в каталоге — пусто."""
    p = stock_routes._catalog().get(pid) if pid else None
    if not p:
        return {}
    unit = stock_routes._unit(p)
    return {"unit": unit, "price": _app_unit_price(p, unit),
            "cost": (await cost_map()).get(pid) or None}


async def build(day: str = "") -> dict:
    """Весь каталог с остатком по районам и деньгами.

    Каталог отдаётся целиком, а не только то, что лежит: пустая полка — тоже
    ответ, и он нужен ровно так же, как непустая. Но «нет» бывает двух родов, и
    путать их нельзя:

      0   — позицию в этом районе считали, и её там нет;
      —   — её туда ни разу не вносили, то есть мы про неё ничего не знаем.

    Отличить одно от другого можно только по листу пересчёта: если позиции нет
    в его строках, значит её и не считали. Район, который не считали вовсе,
    даёт прочерк по всем позициям сразу.
    """
    from config_stock_order import order_key
    # День обязателен строкой: расчёт нормы разбирает его через strptime и на
    # пустой строке падает. Раньше это делала заявка, у которой мы брали
    # строки; теперь основу спрашиваем сами — значит и день готовим сами.
    today = stock_routes._biz_day()
    day = (day or "").strip() or today
    # Прошедший день — склад на начало его смены, сегодня — живая цифра.
    # Раньше день двигал только норму, а остаток всегда был сегодняшний, и
    # листать склад назад было незачем (владелец, 21 сен 2026: «какой толк от
    # сегодня, вчера, если остаток остаётся таким же»).
    past = day < today
    cat = stock_routes._catalog()
    base = await (stock_routes.stock_at(day) if past else stock_routes._district_base(day))
    cost = await cost_map()
    src = _COST.get("src") or {}
    # Остаток — количественный: пересчёт + приход − продажи − списания.
    # С 8 по 16 сен показывалось только внесённое кодами, а всё остальное
    # уходило в красное «QR код не внесён»: после пересчёта по листу 14.09
    # карточка сказала «610 бутылок», а на полках было ~8 000 (владелец,
    # 16 сен 2026: «какого… 610, если у нас по 600 бутылок на район»).
    # Коды — отдельный учёт, и красная строка живёт только там, где
    # сканируют (см. qr_routes.unscanned_by_district).

    ids = list(stock_routes.OFFICE_IDS)
    # На прошедшее утро район без пересчёта — неизвестность, а не ноль: склад
    # заведён пересчётом, и до него остатка просто нет.
    known = {o: (not past) or bool((base.get(o) or {}).get("counted_at")) for o in ids}
    districts = [{"id": o, "code": stock_routes.OFFICE_CODES.get(o, ""),
                  "name": stock_routes.OFFICE_NAMES.get(o, o), "known": known[o]} for o in ids]
    zero = lambda: {"bottles": 0.0, "app": 0.0, "list": 0.0, "cost": 0.0,
                    "cost_bottles": 0.0}
    per = {o: zero() for o in ids}
    total = zero()
    items = []

    for pid, p in cat.items():
        unit = stock_routes._unit(p)
        list_u = float(stock_routes._price(p))
        app_u = float(_app_unit_price(p, unit))
        cost_u = float(cost.get(pid) or 0)
        row = {"id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
               "unit": unit, "price_app": app_u, "price_list": list_u,
               "cost": cost_u or None, "cost_src": src.get(pid, ""),
               "no": order_key(pid) + 1,
               "have": {}, "bottles": 0.0, "known": False}
        for oid in ids:
            b = base.get(oid) or {}
            if not known[oid]:
                row["have"][oid] = None
                continue
            имеет = b.get("have_exact") or b.get("have") or {}
            # Позиции нет ни в пересчёте, ни в приходе — про неё здесь ничего
            # не известно, и это не ноль. Внесённая руками бутылка в приходе
            # есть, и её видно и там, где пересчёта не было.
            if pid not in имеет:
                row["have"][oid] = None
                continue
            row["known"] = True
            # Количество — в учётных единицах, как на листе операторов: у
            # крепкого и вина бутылка, у пива КОРОБКА: 0,5 — двенадцать банок,
            # 1 — двадцать четыре, продаём только по 12 и 24. В банки не
            # переводим (владелец, 16 сен 2026: «мы не считаем в банках, мы
            # считаем в коробках»): карточка говорила «8 710 бутылок», а на
            # листе тех же полок — 2 880 единиц. Полкоробки остаётся половиной.
            have = max(0.0, float(имеет.get(pid) or 0))
            row["have"][oid] = have
            if have <= 0:
                continue
            row["bottles"] += have
            slot = per[oid]
            for box in (slot, total):
                box["bottles"] += have
                box["app"] += have * app_u
                box["list"] += have * list_u
                if cost_u:
                    box["cost"] += have * cost_u
                    box["cost_bottles"] += have
        items.append(row)

    # Порядок как в заявке: ряд на полке идёт как идёт, и «по убыванию
    # остатка» здесь означает прыгать по залу глазами. Человек сверяется со
    # строкой листа, а строка на листе стоит на своём номере.
    items.sort(key=lambda r: r["no"])
    rnd = lambda x: round(x, 2)
    fix = lambda s: {k: (_half(v) if k in ("bottles", "cost_bottles") else rnd(v))
                     for k, v in s.items()}
    covered = (total["cost_bottles"] / total["bottles"] * 100) if total["bottles"] else 0
    с_остатком = sum(1 for r in items if r["bottles"] > 0)
    out = {
        "day": day,
        # Живая цифра или склад на начало смены того дня — и на какой момент.
        "live": not past,
        "at": "" if not past else __import__("bizday").day_start(day).isoformat(),
        "known": any(known.values()),
        "districts": districts,
        "totals": fix(total),
        "by_district": {k: fix(v) for k, v in per.items()},
        "items": [{**r, "bottles": _half(r["bottles"])} for r in items],
        "cost_cover": round(covered),
        "cost_known": sum(1 for r in items if r.get("cost")),
        "items_total": len(items),
        "items_with_stock": с_остатком,
    }
    # Критические остатки — что красить на складе красным. Только у живой
    # цифры: на прошедшее утро «хватит ли на день» — уже не вопрос.
    if not past:
        try:
            import stock_alerts
            out["critical"] = await stock_alerts.ids(day)
        except Exception as e:                      # noqa: BLE001
            log.warning(f"[value] критические остатки не посчитаны: {e}")
    if past and not out["known"]:
        # Раньше первого пересчёта склада не было — скажем, с какого дня он есть.
        try:
            out["since"] = await db.stock_count_first()
        except Exception as e:                      # noqa: BLE001
            log.warning(f"[value] первый пересчёт не нашёлся: {e}")
    log.info(f"[value] {day}{' на начало смены' if past else ''} · "
             f"позиций {len(items)} (с остатком {с_остатком}) · "
             f"единиц {out['totals']['bottles']} (пиво коробками) · "
             f"прайс {out['totals']['list']:.0f} · приложение {out['totals']['app']:.0f} · "
             f"закупка {out['totals']['cost']:.0f} (покрытие {out['cost_cover']}%)")
    return out


# ── Прайс: список позиций с обеими ценами и ручной правкой ───────────────────
@require_owner
async def handle_prices(request):
    """Все позиции с продажной и закупочной ценой и с тем, откуда закупочная
    взялась. Экран цен спрашивает ровно это."""
    cat = stock_routes._catalog()
    cost = await cost_map()
    src = _COST.get("src") or {}
    from config_stock_order import order_key
    rows = []
    for pid, p in cat.items():
        unit = stock_routes._unit(p)
        rows.append({
            "id": pid, "name": p.get("name", ""), "cat": p.get("cat", ""),
            "unit": unit, "unit_name": "коробка" if unit > 1 else "бутылка",
            "price_app": _app_unit_price(p, unit),
            "price_list": stock_routes._price(p),
            "cost": cost.get(pid) or None,
            "cost_src": src.get(pid, ""),
            "no": order_key(pid) + 1,
        })
    rows.sort(key=lambda r: r["no"])
    known = sum(1 for r in rows if r["cost"])
    return web.json_response({
        "rows": rows, "total": len(rows), "cost_known": known,
        "cost_cover": round(known / len(rows) * 100) if rows else 0,
        "proposals": await price_proposals_pending(),
        "catalog": _catalog_edit_state(request),
    }, headers=CORS_HEADERS)


def _catalog_edit_state(request) -> dict:
    """Состав каталога правит только владелец (catalog_edit): can — рисовать ли
    «Добавить позицию» и вход в позицию, archived — сколько позиций убрано."""
    try:
        import catalog_edit
        can = catalog_edit.may(request["owner_id"])
        return {"can": can, "archived": len(catalog_edit.archive_read()) if can else 0}
    except Exception as e:                          # noqa: BLE001
        log.warning(f"[value] состав каталога не прочитан: {e}")
        return {"can": False, "archived": 0}


@require_owner
async def handle_cost_set(request):
    """Поправить закупочную цену руками. Пустая или ноль — снять правку и
    вернуться к прайсу из файла."""
    try:
        body = await request.json()
    except Exception:                               # noqa: BLE001
        return web.json_response({"error": "bad_json"}, status=400,
                                 headers=CORS_HEADERS)
    pid = str(body.get("id") or "").strip()
    if not pid:
        return web.json_response({"error": "no_id"}, status=400, headers=CORS_HEADERS)
    raw = body.get("price")
    try:
        price = float(raw) if raw not in (None, "") else 0.0
    except (TypeError, ValueError):
        return web.json_response({"error": "bad_price"}, status=400, headers=CORS_HEADERS)
    if price < 0 or price > 100000:
        return web.json_response({"error": "bad_price"}, status=400, headers=CORS_HEADERS)
    who = str(body.get("as") or "").strip()[:40]
    old = (await cost_map()).get(pid) or None
    await db.cost_override_set(pid, price, who)
    _COST["at"] = 0.0                               # пересоберём при следующем спросе
    cost = await cost_map()
    log.info(f"[value] цена закупки {pid} → {price or 'снята'} · {who or '—'}")
    # В историю прайса: что платили и что платим теперь; снятая правка — то, к
    # чему вернулись (прайс с листа или поставка), а не ноль.
    await stock_routes.change_log("cost", pid, old, cost.get(pid) or None, who,
                                  "hand" if price > 0 else "reset")
    return web.json_response({"ok": True, "id": pid,
                              "cost": cost.get(pid) or None,
                              "cost_src": (_COST.get("src") or {}).get(pid, "")},
                             headers=CORS_HEADERS)


# ── Цены магазина: предложения поменять закупочную ──────────────────────────
# Магазин правит «Price, AED» в файле заявки (владелец, 24 окт 2026: «должен
# приходить алерт с предложением в прайсе поменять цену на новую»). Разница
# ложится предложением: принять — закупочная меняется рукой владельца,
# оставить — предложение закрывается, цена остаётся.
PROPOSALS_KEY = "price_proposals"


async def price_changes(file_prices: dict) -> list:
    """Позиции, где цена из файла отличается от нашей закупочной за ту же
    учётную единицу (бутылка / коробка). Нет нашей цены — тоже разница."""
    costs = await cost_map()
    cat = stock_routes._catalog()
    from config_stock_order import order_key
    out = []
    for pid, theirs in (file_prices or {}).items():
        p = cat.get(pid)
        if not p:
            continue
        try:
            theirs = float(theirs)
        except (TypeError, ValueError):
            continue
        ours = float(costs.get(pid) or 0)
        if theirs <= 0 or abs(theirs - ours) < 0.01:
            continue
        out.append({"id": pid, "name": p.get("name", ""), "ours": round(ours, 2) if ours else None,
                    "theirs": round(theirs, 2), "unit": stock_routes._unit(p)})
    out.sort(key=lambda r: order_key(r["id"]))
    return out


async def price_proposals_add(changes: list, sid: str = "") -> None:
    if not changes:
        return
    from datetime import datetime, timezone
    doc = await db.setting_get(PROPOSALS_KEY) or {}
    rows = doc.get("rows") or {}
    now = datetime.now(timezone.utc).isoformat()
    for c in changes:
        rows[c["id"]] = {**c, "at": now, "sid": sid or "", "state": "pending"}
    await db.setting_set(PROPOSALS_KEY, {"rows": rows, "at": now})


async def price_proposals_pending() -> list:
    doc = await db.setting_get(PROPOSALS_KEY) or {}
    from config_stock_order import order_key
    rows = [r for r in (doc.get("rows") or {}).values() if r.get("state") == "pending"]
    rows.sort(key=lambda r: order_key(r["id"]))
    return rows


async def price_proposal_decide(pid: str, accept: bool, who: str = "") -> dict | None:
    from datetime import datetime, timezone
    doc = await db.setting_get(PROPOSALS_KEY) or {}
    rows = doc.get("rows") or {}
    r = rows.get(pid)
    if not r or r.get("state") != "pending":
        return None
    if accept:
        old = (await cost_map()).get(pid) or None
        await db.cost_override_set(pid, float(r["theirs"]), who)
        _COST["at"] = 0.0
        await stock_routes.change_log("cost", pid, old, float(r["theirs"]), who, "file")
    r = {**r, "state": "accepted" if accept else "kept",
         "decided_at": datetime.now(timezone.utc).isoformat(), "by": who}
    rows[pid] = r
    await db.setting_set(PROPOSALS_KEY, {**doc, "rows": rows})
    log.info(f"[value] цена магазина {pid}: {'принята ' + str(r['theirs']) if accept else 'оставлена'} · {who or '—'}")
    return r


@require_owner
async def handle_proposal(request):
    """POST {id, accept, as} или {all: true, accept, as} — решение по
    предложению цены: принять (закупочная = цена магазина) или оставить."""
    try:
        body = await request.json()
    except Exception:                               # noqa: BLE001
        return web.json_response({"error": "bad_json"}, status=400, headers=CORS_HEADERS)
    accept = bool(body.get("accept"))
    who = str(body.get("as") or "").strip()[:40]
    if body.get("all"):
        for r in await price_proposals_pending():
            await price_proposal_decide(r["id"], accept, who)
    else:
        pid = str(body.get("id") or "").strip()
        if not pid:
            return web.json_response({"error": "no_id"}, status=400, headers=CORS_HEADERS)
        if not await price_proposal_decide(pid, accept, who):
            return web.json_response({"error": "not_found"}, status=404, headers=CORS_HEADERS)
    cost = await cost_map()
    return web.json_response({"ok": True, "proposals": await price_proposals_pending(),
                              "cost": {k: v for k, v in cost.items()},
                              "cost_src": dict(_COST.get("src") or {})},
                             headers=CORS_HEADERS)


@require_owner
async def handle_value(request):
    return web.json_response(await build(request.query.get("day") or ""),
                             headers=CORS_HEADERS)


async def _opt(request):
    return web.Response(status=200, headers=CORS_HEADERS)


def setup(app):
    app.router.add_route("OPTIONS", "/api/owner/stock/value", _opt)
    app.router.add_get("/api/owner/stock/value", handle_value)
    app.router.add_route("OPTIONS", "/api/owner/stock/prices", _opt)
    app.router.add_get("/api/owner/stock/prices", handle_prices)
    app.router.add_route("OPTIONS", "/api/owner/stock/cost", _opt)
    app.router.add_post("/api/owner/stock/cost", handle_cost_set)
    app.router.add_route("OPTIONS", "/api/owner/stock/prices/proposal", _opt)
    app.router.add_post("/api/owner/stock/prices/proposal", handle_proposal)
    log.info("[value] routes mounted")
