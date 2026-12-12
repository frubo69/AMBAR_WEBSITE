"""Стенд «История прайса»: настоящий STAR поверх настоящих ручек на базе в
памяти — «Склад» → «Прайс» → «История», как на снимке владельца от 12 дек 2026
(«это должно быть было стало почему там прочерк вместо цифры»).

    python3 tools/price_history_stand_server.py [port] [old]     # по умолчанию 8815

STAR: http://127.0.0.1:8815/owner/  →  «Учёт» → «Склад» → плитка «Прайс» → «История»

Что на стенде. Семь закупочных цен, поставленных до появления истории: шесть
принятых цен магазина (20 ноября четыре подряд, 24 и 25 ноября — позиции, цены
«стало» и время из журнала сервера) и одна цена рукой 14 ноября. Сделаны
настоящими ручками (цена рукой, предложение магазина, «принять»), потом в базе
оставлено то, что оставил прежний засев истории: записи без «было». Прайс с
листа — настоящий (config_cost), каталог и районы настоящие.

ВЫДУМАНО: «наша» цена до принятия у Don Julio 1942 (700) и Drostdy Hof (62) —
лист говорит у них ту же цену, что приняли, значит, до неё стояла ручная, а
какая — я не знаю; цена «стало» у Carlsberg (105 — на снимке она обрезана) и
время его правки; люди и всё остальное — как на стенде норм.

Второй аргумент old — показать, как было до правки: «было» не дописывается,
у каждой строки прочерк, как на снимке.

Даты записей настоящие (ноябрь 2026), а история смотрит на 90 дней назад:
с середины февраля 2027 список на стенде будет пустым — тогда сдвинуть даты.

Стенд никому ничего не шлёт: всё гасит стенд норм, на котором он стоит.
"""
import json, os, sys
from datetime import datetime, timedelta, timezone
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
КАК_БЫЛО = len(sys.argv) > 2 and sys.argv[2] == "old"
import norms_stand_server as NS                                     # noqa: E402  (гасит токены до импорта модулей)
from aiohttp.test_utils import make_mocked_request                 # noqa: E402
import db, stock_routes as SR, stock_value as SV                   # noqa: E402

КТО = "STAR"
ДУБАЙ = timezone(timedelta(hours=4))


def когда(день, час, минута, сек=0):
    return datetime(2026, 11, день, час, минута, сек, tzinfo=ДУБАЙ).astimezone(timezone.utc)


# (позиция, цена магазина, когда приняли) — как в журнале сервера
ПРИНЯТО = [("p121", 59, когда(20, 13, 38, 12)), ("p67", 130, когда(20, 13, 38, 13)),
           ("p95", 42, когда(20, 13, 38, 14)), ("p21", 799, когда(20, 13, 38, 15)),
           ("p44", 175, когда(24, 7, 19, 55)), ("p72", 649, когда(25, 13, 49, 2))]
РАННИЕ_РУЧНЫЕ = [("p121", 62), ("p72", 700)]        # выдумано: что стояло рукой до принятия
РУКОЙ = [("p47", 105, когда(14, 16, 5, 0))]         # выдумано: цена и время (на снимке обрезано)


async def _зови(handler, body):
    r = make_mocked_request("POST", "/x")
    r["owner_id"] = 1; r["owner_user"] = {"id": 1}; r["is_owner"] = True
    r._read_bytes = json.dumps(body).encode()
    resp = await NS.голый(handler)(r)
    if resp.status != 200:
        print(f"стенд: {body} — {resp.status} {resp.text[:200]}", flush=True)


async def цены():
    """Настоящими ручками — цены и предложения; потом даты в прошлое и история
    такая, какой её оставил прежний засев (без «было»)."""
    for pid, цена in РАННИЕ_РУЧНЫЕ:
        await _зови(SV.handle_cost_set, {"id": pid, "price": цена, "as": КТО})
    for pid, цена, t in ПРИНЯТО:
        await SV.price_proposals_add(await SV.price_changes({pid: цена}), "stand")
        await _зови(SV.handle_proposal, {"id": pid, "accept": True, "as": КТО})
        await db._db.cost_prices.update_one({"_id": pid}, {"$set": {"at": t}})
        doc = await db.setting_get(SV.PROPOSALS_KEY)
        doc["rows"][pid]["decided_at"] = (t + timedelta(milliseconds=300)).isoformat()
        await db.setting_set(SV.PROPOSALS_KEY, doc)
    for pid, цена, t in РУКОЙ:
        await _зови(SV.handle_cost_set, {"id": pid, "price": цена, "as": КТО})
        await db._db.cost_prices.update_one({"_id": pid}, {"$set": {"at": t}})
    # История — как после прежнего засева (30 ноя 2026): только записи ручных
    # цен, «было» пустое, отметка засева стоит, отметки о «было» нет.
    cat = SR._catalog()
    await db._db.stock_changes.delete_many({"kind": "cost"})
    await db._db.app_settings.delete_many({"_id": {"$in": ["stock_changes_seed", "stock_changes_seed_old"]}})
    for pid, v in (await db.cost_overrides()).items():
        p = cat.get(pid) or {}
        await db._db.stock_changes.insert_one({
            "kind": "cost", "product_id": pid, "name": p.get("name", pid),
            "unit": SR._unit(p) if p else 1, "old": None, "new": (v or {}).get("price"),
            "by": (v or {}).get("by_name") or "старший", "how": "hand",
            "district": "", "field": "", "at": SR._at_of((v or {}).get("at")), "n": 1, "seed": True})
    await db.setting_set("stock_changes_seed", {"at": datetime.now(timezone.utc).isoformat()})
    SV._COST["at"] = 0.0
    if КАК_БЫЛО:
        async def _нет(_app=None): return None
        SR._changes_seed_old = _нет
    print(f"стенд: история прайса — семь закупочных цен до появления истории, "
          f"{'как было до правки: без «было»' if КАК_БЫЛО else '«было» допишет сервер при первом взгляде'}", flush=True)


_засев_норм = NS.seed


async def seed(app):
    await _засев_норм(app)
    await цены()


NS.seed = seed

if __name__ == "__main__":
    NS.main()
