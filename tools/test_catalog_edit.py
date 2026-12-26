"""Состав каталога из STAR: «Добавить позицию», «Убрать из каталога», «Вернуть»,
«Удалить совсем», фото и «Чай оператору» — сервер (catalog_edit.py).

Владелец, 26 дек 2026: «чтобы я сам мог добавлять, удалять товар из каталога из
STAR… чтобы при добавлении всё везде правильно заводилось — и эта позиция на
склад, и учёт полный со всем, что необходимо подтянуть», и следом: «и чай
оператору тоже, да, галочку делай».

Настоящие ручки (aiohttp): catalog_edit, прайс (stock_value), «Внести товар»
(qr_routes); склад, нормы, заявка и метки QR — настоящим кодом на базе в
памяти; каталог — копия catalog.json во временной папке. Мир и часы — теста
tools/test_drop_stock.py.

  А. Форма: категории по порядку витрины, пиво, районы, номер, ставка чая.
  Б. Добавить бутылку — «завелось везде»: запись каталога (поля, место в конце
     категории, прежние позиции не тронуты), номер в обходе и в файле заявки,
     метка QR, закупка, нормы, история, прайс, заявка, оператор, остаток 0,
     «Внести товар».
  В. Пиво: коробка, цены за 12 и за 24, код — полкоробки.
  Г. Фото: с добавлением и позже; замена убирает прежний загруженный файл,
     снимки из репозитория не трогает; не картинку не берёт.
  Д. Отказы добавления: каталог не меняется, номер не тратится.
  Е. Тот же запрос второй раз и два разом — одна позиция.
  Ж. «Чай оператору».
  З. «Убрать из каталога»: архив, метка и номер остаются занятыми.
  И. Что держит позицию: остаток, код, заказ в работе, поставка, заявка
     магазину, подарок, приз турнира, оффер, непосчитанный остаток.
  К. «Вернуть» — на прежнее место витрины, в любой очерёдности.
  Л. «Удалить совсем» — только позицию без следов; номер свободен.
  М. «Отменить» у только что добавленной.
  Н. Права: только владелец.
  О. Сбои файлов: битый каталог не переписывается.
  П. Номер в обходе, номера файла заявки, метки прежних позиций.
  Т. Что отдаётся наружу: каталог и загруженный снимок — да; архив убранных,
     прежняя копия каталога и недописанные файлы — нет.
  Р. Случайные истории: состав, номера, метки и прежние позиции.
  С. Чуткость: каждую порчу ловит провал пункта.

    python3 tools/test_catalog_edit.py            (--без-порч — только сценарии)
"""
import asyncio, base64, json, os, random, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import test_drop_stock as T                                      # noqa: E402  мир, часы, действия людей
from test_drop_stock import (Мир, eq, шапка, шаг, ч, B1, B2, B3, B4, B5,           # noqa: E402
                             ВИНО, ВОДКА, ПИВО, FAIL, ПУНКТОВ, ТИХО, УШЛО, ЧАСЫ, ДЕНЬ, Часы, _Дата, U)
from aiohttp import web                                          # noqa: E402
from aiohttp.test_utils import TestClient, TestServer            # noqa: E402
from mongomock_motor import AsyncMongoMockClient                 # noqa: E402
import db, owner_routes, cash_math, offers, dr_gifts             # noqa: E402
import operator_routes as OP, qr_routes as QR, stock_routes as SR, supply_routes as SUP   # noqa: E402
import stock_value as SV, catalog_edit as CE, config_stock_order as CSO                 # noqa: E402

CE.datetime = Часы
offers.datetime = Часы
ИСХОДНЫЙ = Path(ROOT) / "catalog.json"
БАЗА = json.loads(ИСХОДНЫЙ.read_text(encoding="utf-8"))
ДОЛЕЙ = int(os.environ.get("CATALOG_JOBS") or 6)
ВЛАДЕЛЕЦ, СТАРШИЙ, ЧУЖОЙ = "1", "2", "3"
PNG = b"\x89PNG\r\n\x1a\n" + b"png-stand" * 40
JPG = b"\xff\xd8\xff\xe0" + b"jpg-stand" * 40
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"webp-stand" * 40


def снимок(b, вид="png"):
    return f"data:image/{вид};base64," + base64.b64encode(b).decode()


class Ответ(dict):
    """Ответ ручки: поля, которого нет, — None, а не падение: испорченное
    правило должно провалить пункт, а не оборвать сценарий."""
    def __missing__(self, k): return None


def _прежние_метки(catalog):
    """Метки позиций, как их считал код до правки (qr_routes.slug_map на
    7a7a8a4): обходом каталога, первая свободная."""
    out, taken = {}, set()
    for p in catalog:
        pid, name = p.get("id"), p.get("name", "")
        base, extra = QR._base_slug(name)
        ws = [w for w in QR._words(name) if not QR._SIZE.match(w)]
        cands = [base] + [f"{base}_{e[:5]}" for e in extra]
        if ws:
            cands.append(ws[0][:4] + (f"_{ws[1][:4]}" if len(ws) > 1 else ""))
        cands += [f"{base}{i}" for i in range(2, 12)]
        for c in cands:
            if c not in taken:
                out[pid] = c; taken.add(c); break
        else:
            out[pid] = f"{base}_{pid}"; taken.add(out[pid])
    return out


МЕТКИ = _прежние_метки(БАЗА)


class Склад(Мир):
    """Мир теста удаления плюс свой каталог во временной папке и ручки состава."""

    async def __aenter__(self):
        Мир._n += 1
        self.dir = Path(tempfile.mkdtemp(prefix="catalog-test-"))
        shutil.copy(ИСХОДНЫЙ, self.dir / "catalog.json")
        self.cat, self.arch = self.dir / "catalog.json", self.dir / "catalog_archive.json"
        for m, имя in ((owner_routes, "CATALOG_FILE"), (OP, "_CATALOG_FILE"), (cash_math, "CATALOG")):
            setattr(m, имя, self.cat)
        db._db = AsyncMongoMockClient()[f"cat_{os.getpid()}_{Мир._n}"]
        ЧАСЫ[0] = _Дата(2026, 12, 1, 6, 5, tzinfo=U); ДЕНЬ[0] = "2026-12-01"
        SR.base_drop(); SR._BASE_AT.clear(); QR._DROPS.clear(); УШЛО.clear()
        CE._DONE.clear(); SV._COST["at"] = 0.0
        await db._db.owner_managers.insert_one({"telegram_id": int(СТАРШИЙ), "blocked": False})
        app = web.Application(client_max_size=4 * 1024 * 1024)
        CE.setup(app); SV.setup(app); QR.setup(app)
        self.ручки(app)
        self.cl = TestClient(TestServer(app)); await self.cl.start_server()
        self.сид, self.кто = 0, ВЛАДЕЛЕЦ
        return self

    def ручки(self, app):
        """Свои адреса стенда — у теста страницы (tools/test_catalog_edit_page.py)."""

    async def __aexit__(self, *a):
        for st in QR._DROPS.values():
            if st.get("task"): st["task"].cancel()
        await self.cl.close()
        for m, имя in ((owner_routes, "CATALOG_FILE"), (OP, "_CATALOG_FILE"), (cash_math, "CATALOG")):
            setattr(m, имя, ИСХОДНЫЙ)
        shutil.rmtree(self.dir, ignore_errors=True)

    # ── запросы
    async def _post(self, path, body):
        шаг()
        r = await self.cl.post(path, json=body, headers={"Authorization": "tma " + self.кто})
        try:
            return r.status, await r.json()
        except Exception:                                # noqa: BLE001
            return r.status, {}

    async def get(self, path):
        r = await self.cl.get(path, headers={"Authorization": "tma " + self.кто})
        try:
            return Ответ({**(await r.json()), "http": r.status})
        except Exception:                                # noqa: BLE001
            return Ответ({"http": r.status})

    async def api(self, что, **body):
        st, r = await self._post("/api/owner/catalog/edit/" + что, body)
        r = r if isinstance(r, dict) else {}
        if isinstance(r.get("item"), dict):
            r["item"] = Ответ(r["item"])
        return Ответ({**r, "http": st})

    async def добавить(self, name, cat="Водка", **ещё):
        body = {"name": name, "cat": cat, "as": "Тест-владелец", **ещё}
        if cat == "Пиво":
            body.setdefault("price_12", 70); body.setdefault("price_24", 130)
        else:
            body.setdefault("price", 220)
        return await self.api("add", **body)

    async def убрать(self, pid, **ещё): return await self.api("remove", id=pid, **{"as": "Тест-владелец", **ещё})
    async def вернуть_в_каталог(self, pid): return await self.api("restore", id=pid)
    async def удалить_совсем(self, pid): return await self.api("purge", id=pid)
    async def позиция(self, pid): return await self.get("/api/owner/catalog/edit/pos?id=" + pid)

    # ── что лежит на диске и в базе
    def каталог(self): return json.loads(self.cat.read_text(encoding="utf-8"))
    def архив(self): return json.loads(self.arch.read_text(encoding="utf-8")) if self.arch.exists() else []
    def запись(self, pid): return Ответ(next((p for p in self.каталог() if p.get("id") == pid), {}))
    def рядом(self, pid, шаг_, поле="cat"):
        """Поле позиции, стоящей в каталоге на шаг_ мест от pid; такой нет — None."""
        cat = self.каталог(); ids = [p["id"] for p in cat]
        i = ids.index(pid) + шаг_ if pid in ids else -1
        return cat[i].get(поле) if 0 <= i < len(cat) else None
    def копия(self):
        f = self.dir / "catalog.json.prev"
        return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    def в_архиве(self, pid): return Ответ(next((p for p in self.архив() if p.get("id") == pid), {}))
    def ids(self): return [p["id"] for p in self.каталог()]
    def файлы(self):
        d = self.dir / "products"
        return sorted(f.name for f in d.iterdir()) if d.exists() else []
    def прежние_целы(self):
        """126 прежних позиций — те же записи и в том же порядке."""
        return [p for p in self.каталог() if CE._num_of(p["id"]) <= 126] == БАЗА

    async def остаток(self, pid):
        base = await SR._base_calc(ДЕНЬ[0], norms=False)
        return {КОД[o]: ч((base[o]["have_exact"] or {}).get(pid) or 0) for o in (B1, B2, B3, B4, B5)}

    async def прайс(self, pid=None):
        d = await self.get("/api/owner/stock/prices")
        if pid is None:
            return d
        return Ответ(next((r for r in d["rows"] or [] if r["id"] == pid), {}))

    async def история(self, pid):
        return sorted((c["kind"], c.get("district") or "", c.get("field") or "", c["old"], ч(c["new"]), c["how"])
                      for c in await db.stock_changes("", None, 500) if c["product_id"] == pid)

    async def нормы(self, pid):
        row = next((x for x in (await SR.norms_board())["items"] if x["id"] == pid), None)
        return {КОД[o]: ч(n) for o, n in row["norm"].items() if n} if row else None


КОД = {B1: "B1", B2: "B2", B3: "B3", B4: "B4", B5: "B5"}
ПОЛЯ = ["id", "cat", "catE", "name", "nameE", "price", "stock", "isNew", "img", "desc", "descE", "price_full"]
ПОЛЯ_ПИВА = ПОЛЯ + ["price_12_full", "price_12", "price_24_full", "price_24"]


# ── А ─────────────────────────────────────────────────────────────────────────
async def часть_а():
    шапка("── А. форма ──────────────────────────────────────────────────────")
    async with Склад() as м:
        f = await м.get("/api/owner/catalog/edit/form")
        cats = f["cats"] or []
        порядок = list(dict.fromkeys(p["cat"] for p in БАЗА))
        eq("А категории — как на витрине, по порядку каталога", [c["cat"] for c in cats], порядок)
        eq("А у каждой — английское название из каталога",
           all(c["catE"] == next(p["catE"] for p in БАЗА if p["cat"] == c["cat"]) for c in cats), True)
        eq("А коробкой считается только пиво", [c["cat"] for c in cats if c["beer"]], ["Пиво"])
        eq("А районы — пять, с кодами", [d["code"] for d in f["districts"] or []], ["B1", "B2", "B3", "B4", "B5"])
        eq("А номер новой позиции — следующий за обходом полок", f["no"], 127)
        eq("А ставка чая — та же, что у отмеченных позиций каталога",
           (f["tip_rate"], {p["tip"] for p in БАЗА if p.get("tip")}), (50, {50}))
        eq("А убранных нет", f["archived"], 0)
        eq("А категории каталога идут подряд (место «в конце категории» однозначно)",
           [c for i, c in enumerate(p["cat"] for p in БАЗА) if i == 0 or БАЗА[i - 1]["cat"] != c], порядок)


# ── Б ─────────────────────────────────────────────────────────────────────────
async def часть_б():
    шапка("── Б. добавить бутылку: завелось везде ───────────────────────────")
    async with Склад() as м:
        r = await м.добавить("  Stolichnaya   Elit 1 ltr ", cost=95.5, norms={B1: 4, B5: 2}, tip=True,
                             desc="Водка  премиум", rid="b1")
        it = r["item"] or Ответ()
        eq("Б ответ: позиция № 127, бутылка, цена, чай, без фото",
           (r["http"], it["id"], it["no"], it["name"], it["cat"], it["unit"], it["price"], it["tip"], it["img"], it["stock"]),
           (200, "p127", 127, "Stolichnaya Elit 1 ltr", "Водка", 1, 220, True, "", True))
        eq("Б в ответе — что записано вместе с ней: закупка и нормы", (r["cost"], r["norms"]), (95.5, {B1: 4, B5: 2}))
        z = м.запись("p127")
        eq("Б запись каталога — теми же полями и в том же порядке, что у прежних",
           list(z.keys()), ПОЛЯ + ["tip", "slug", "added"])
        eq("Б поля записи", {k: z[k] for k in ПОЛЯ + ["tip", "added"]},
           {"id": "p127", "cat": "Водка", "catE": "Vodka", "name": "Stolichnaya Elit 1 ltr",
            "nameE": "Stolichnaya Elit 1 ltr", "price": 220, "stock": True, "isNew": False, "img": "",
            "desc": "Водка премиум", "descE": "", "price_full": 220, "tip": 50, "added": "2026-12-01"})
        eq("Б место на витрине — в конце своей категории",
           (м.рядом("p127", -1), м.рядом("p127", 1), len(м.каталог())), ("Водка", "Виски", 127))
        eq("Б прежние 126 позиций — те же записи в том же порядке", м.прежние_целы(), True)
        eq("Б прежний каталог лежит рядом копией", м.копия() == БАЗА, True)
        eq("Б недописанного файла не осталось", sorted(f.name for f in м.dir.iterdir() if f.suffix == ".tmp"), [])
        # номер и метка
        eq("Б место в обходе полок — её же номер", (CSO.own_no("p127"), CSO.order_key("p127")), (127, 126))
        eq("Б номер в файле заявки магазину", (SUP._nums()[0].get("p127"), SUP._nums()[1].get(127)), (127, "p127"))
        метки = QR.slug_map()
        eq("Б метка QR записана в позиции, новая, и метки прежних не сдвинулись",
           (z["slug"], метки.get("p127") == z["slug"], z["slug"] in set(МЕТКИ.values()),
            {k: v for k, v in метки.items() if k != "p127"} == МЕТКИ), ("sto_elit", True, False, True))
        # закупка, нормы, история
        eq("Б закупка — в «Прайсе», вручную", ((await SV.cost_map()).get("p127"),), (95.5,))
        eq("Б нормы — на двух районах, остальные пустые", await м.нормы("p127"), {"B1": 4, "B5": 2})
        eq("Б история: цена, закупка и две нормы — «не было → стало»", await м.история("p127"),
           sorted([("price", "", "price_full", None, 220, "hand"), ("cost", "", "", None, 95.5, "hand"),
                   ("norm", B1, "", None, 4, "hand"), ("norm", B5, "", None, 2, "hand")]))
        # прайс, заявка, оператор, чай, склад
        p = await м.прайс("p127")
        eq("Б строка «Прайса»: номер, единица, продажа, закупка",
           (p["no"], p["name"], p["unit"], p["unit_name"], p["price_list"], p["cost"], p["cost_src"]),
           (127, "Stolichnaya Elit 1 ltr", 1, "бутылка", 220, 95.5, "вручную"))
        d = await м.прайс()
        eq("Б «Прайс»: позиций 127, владельцу состав править можно", (d["total"], d["catalog"]), (127, {"can": True, "archived": 0}))
        o = await SR.order_rows(ДЕНЬ[0])
        строка = next((x for x in (o.get("all_rows") or o.get("rows") or []) if x["id"] == "p127"), {})
        eq("Б заявка магазину видит позицию и просит до нормы",
           {КОД[k]: v["need"] for k, v in (строка.get("cells") or {}).items() if v["need"]}, {"B1": 4, "B5": 2})
        eq("Б оператор видит позицию", [x["name"] for x in OP._load_catalog() if x["id"] == "p127"], ["Stolichnaya Elit 1 ltr"])
        eq("Б чай оператору — по ставке", cash_math.tea_rates().get("p127"), 50)
        eq("Б остаток — ноль на всех пяти районах", await м.остаток("p127"), {"B1": 0, "B2": 0, "B3": 0, "B4": 0, "B5": 0})
        x = await м.внести("NEW-1", "p127", B5)
        eq("Б «Внести товар» ставит бутылку под её меткой", (x.get("ok"), x.get("label"), (await м.остаток("p127"))["B5"]),
           (True, "sto_elit#000001", 1))
        # вторая позиция
        r2 = await м.добавить("Belenkaya 0.5 ltr", cat="Водка", rid="b2")
        eq("Б следующая — № 128, встаёт за первой", ((r2["item"] or Ответ())["id"], м.рядом("p127", 1, "id")), ("p128", "p128"))
        r3 = await м.добавить("Minimal", rid="b3")
        z3 = м.запись("p129")
        eq("Б без закупки, норм, чая и описания: позиция заведена, остальное пусто",
           (r3["http"], r3["cost"], r3["norms"], list(z3.keys()), (await SV.cost_map()).get("p129"), await м.нормы("p129"),
            cash_math.tea_rates().get("p129"), await м.история("p129")),
           (200, None, {}, ПОЛЯ + ["slug", "added"], None, {}, None, [("price", "", "price_full", None, 220, "hand")]))


# ── В ─────────────────────────────────────────────────────────────────────────
async def часть_в():
    шапка("── В. пиво ───────────────────────────────────────────────────────")
    async with Склад() as м:
        r = await м.добавить("Peroni 0.33 bottle", cat="Пиво", price_12=70, price_24=130, cost=61.5, norms={B3: 1.5})
        it, z = r["item"] or Ответ(), м.запись("p127")
        eq("В ответ: коробка, цена за 24 и за 12", (it["unit"], it["price"], it["price_12"]), (24, 130, 70))
        eq("В запись — теми же ценовыми полями, что у прежнего пива",
           (set(z.keys()) - {"slug", "added"} == set(next(p for p in БАЗА if p["id"] == ПИВО).keys()) - {"tip"},
            {k: z[k] for k in ("price", "price_full", "price_12", "price_12_full", "price_24", "price_24_full")}),
           (True, {"price": 70, "price_full": 70, "price_12": 70, "price_12_full": 70, "price_24": 130, "price_24_full": 130}))
        eq("В место — в конце пива", (м.рядом("p127", -1), м.рядом("p127", 1)), ("Пиво", "Ром"))
        eq("В единица учёта — коробка", SR._unit(z), 24)
        p = await м.прайс("p127")
        eq("В «Прайс»: за коробку", (p["unit"], p["unit_name"], p["price_list"], p["cost"]), (24, "коробка", 130, 61.5))
        eq("В история цены — поле цены за 24", [h for h in await м.история("p127") if h[0] == "price"],
           [("price", "", "price_24_full", None, 130, "hand")])
        eq("В норма в полкоробки", await м.нормы("p127"), {"B3": 1.5})
        await м.внести("BEER-1", "p127", B3)
        eq("В код — полкоробки на складе", (await м.остаток("p127"))["B3"], 0.5)
        eq("В пиву нужны обе цены", [(await м.api("add", name="Peroni 0.5", cat="Пиво", price_12=70))["error"],
                                    (await м.api("add", name="Peroni 0.5", cat="Пиво", price_24=130))["error"],
                                    (await м.api("add", name="Peroni 0.5", cat="Пиво", price=130))["error"]],
           ["bad_price_24", "bad_price_12", "bad_price_12"])


# ── Г ─────────────────────────────────────────────────────────────────────────
async def часть_г():
    шапка("── Г. фото ───────────────────────────────────────────────────────")
    async with Склад() as м:
        r = await м.добавить("Photo One", photo=снимок(JPG, "jpeg"))
        img = (r["item"] or Ответ())["img"] or ""
        eq("Г снимок с добавлением: файл в products, адрес в записи",
           (img.startswith("/products/p127_") and img.endswith(".jpg"), м.файлы() == [img.rsplit("/", 1)[-1]],
            м.запись("p127")["img"] == img, (м.dir / "products" / img.rsplit("/", 1)[-1]).read_bytes() == JPG if img else None),
           (True, True, True, True))
        r2 = await м.api("photo", id="p127", photo=снимок(PNG))
        eq("Г замена: новый адрес, прежний загруженный файл убран",
           (r2["http"], (r2["img"] or "").endswith(".png"), r2["img"] != img, м.файлы() == [(r2["img"] or "").rsplit("/", 1)[-1]],
            м.запись("p127")["img"] == r2["img"]), (200, True, True, True, True))
        r3 = await м.api("photo", id="p127", photo=снимок(PNG))
        eq("Г тот же снимок ещё раз — тот же файл, не удалён", (r3["img"], м.файлы()), (r2["img"], [(r2["img"] or "").rsplit("/", 1)[-1]]))
        (м.dir / "products" / "p1.webp").write_bytes(WEBP)       # снимок прежней позиции — как в репозитории
        r4 = await м.api("photo", id="p1", photo=снимок(WEBP + b"2", "webp"))
        свой = (r2["img"] or "").rsplit("/", 1)[-1]
        eq("Г прежней позиции: снимок ставится, её файл из репозитория не трогаем",
           (r4["http"], (r4["img"] or "").startswith("/products/p1_"), м.запись("p1")["img"] == r4["img"],
            м.файлы() == sorted(["p1.webp", (r4["img"] or "").rsplit("/", 1)[-1], свой])), (200, True, True, True))
        было = м.cat.read_bytes()
        плохие = {"не картинка": "data:text/plain;base64," + base64.b64encode(b"hello").decode(),
                  "картинка только по заголовку": снимок(b"<html>not an image</html>"),
                  "не base64": "data:image/png;base64,@@@", "пусто": "data:image/png;base64,",
                  "велика": снимок(PNG + b"0" * CE.MAX_PHOTO), "не строка адреса": "/products/p1.webp"}
        eq("Г не картинку не берёт", {k: (await м.api("photo", id="p127", photo=v))["error"] for k, v in плохие.items()},
           {"не картинка": "bad_photo", "картинка только по заголовку": "bad_photo", "не base64": "bad_photo",
            "пусто": "bad_photo", "велика": "photo_big", "не строка адреса": "bad_photo"})
        eq("Г и при добавлении — тоже, позиция не заводится",
           ((await м.добавить("Photo Bad", photo=плохие["не картинка"]))["error"], "p128" in м.ids()), ("bad_photo", False))
        eq("Г каталог и файлы после отказов прежние", (м.cat.read_bytes() == было, len(м.файлы())), (True, 3))
        eq("Г фото позиции, которой нет", (await м.api("photo", id="p999", photo=снимок(PNG)))["http"], 404)
        CE.photo_drop("/products/../catalog.json", "p127"); CE.photo_drop("/products/p1.webp", "p1")
        CE.photo_drop("/products/p127_zz.jpg", "p127"); CE.photo_drop(r4["img"], "p127")
        eq("Г убирается только свой загруженный файл (имя по образцу)", (м.cat.exists(), len(м.файлы())), (True, 3))
        CE.photo_drop(r4["img"], "p1")
        eq("Г свой — убирается", м.файлы(), sorted(["p1.webp", свой]))


# ── Д ─────────────────────────────────────────────────────────────────────────
async def часть_д():
    шапка("── Д. отказы добавления ──────────────────────────────────────────")
    async with Склад() as м:
        было = м.cat.read_bytes()
        имена = {"пусто": "", "один знак": "A", "61 знак": "A" * 61, "кавычка": 'Jack "Honey"', "тег": "Jack <b>",
                 "звёздочка": "Jack*", "подчёркивание": "Jack_Daniels", "одни цифры": "12345", "скобка разметки": "Jack [1]"}
        eq("Д название", {k: (await м.добавить(v))["error"] for k, v in имена.items()}, {k: "bad_name" for k in имена})
        дубли = ["Absolut 1 ltr", "absolut 1 LTR", "  Absolut   1 ltr ", "Gordon\u2019s 1 ltr"]
        eq("Д такое название уже есть (регистр, пробелы, «умный» апостроф)",
           [((r := await м.добавить(v))["http"], r["error"], r["where"], r["id"]) for v in дубли],
           [(409, "exists", "catalog", "p1")] * 3 + [(409, "exists", "catalog", next(p["id"] for p in БАЗА if p["name"] == "Gordon's 1 ltr"))])
        eq("Д категория не из списка", [(await м.добавить("New One", cat=c))["error"] for c in ("Сидр", "", "Vodka")], ["bad_cat"] * 3)
        цены = {"ноль": 0, "минус": -5, "больше ста тысяч": 100001, "не число": "abc", "дробь": "99.5", "нет": None}
        eq("Д цена продажи", {k: (await м.api("add", name="New One", cat="Водка", price=v))["error"] for k, v in цены.items()},
           {k: "bad_price" for k in цены})
        eq("Д закупка", [(await м.добавить("New One", cost=v))["error"] for v in (-1, 0, 100001, "abc")], ["bad_cost"] * 4)
        eq("Д норма", [(await м.добавить("New One", norms=v))["error"] for v in ({B1: -1}, {B1: 10000}, {"zz": 1}, {B1: "abc"})],
           ["bad_norm"] * 4)
        eq("Д описание", [(await м.добавить("New One", desc=v))["error"] for v in ("я" * 301, "текст <script>")], ["bad_desc"] * 2)
        eq("Д не JSON и не объект", [(await м.cl.post("/api/owner/catalog/edit/add", data=b"{", headers={"Authorization": "tma 1"})).status,
                                     (await м.cl.post("/api/owner/catalog/edit/add", json=[1], headers={"Authorization": "tma 1"})).status],
           [400, 400])
        eq("Д после всех отказов каталог байт в байт прежний, архива и снимков нет",
           (м.cat.read_bytes() == было, м.arch.exists(), м.файлы()), (True, False, []))
        eq("Д истории и норм отказы не оставили", (await db._db.stock_changes.count_documents({}), await db._db.stock_norms.count_documents({})), (0, 0))
        r = await м.добавить("New One", cost="61,5", norms={B1: "", B2: None, B3: "2,5"}, price="250")
        eq("Д после отказов номер не израсходован; запятая в числах читается, пустая норма — не норма",
           ((r["item"] or Ответ())["id"], r["cost"], r["norms"], (r["item"] or Ответ())["price"]), ("p127", 61.5, {B3: 2.5}, 250))
        eq("Д апостроф и знаки в названии годятся", (await м.добавить("O'Hara's Stout & Co. (0.5) 5%"))["http"], 200)


# ── Е ─────────────────────────────────────────────────────────────────────────
async def часть_е():
    шапка("── Е. тот же запрос второй раз ───────────────────────────────────")
    async with Склад() as м:
        a = await м.добавить("Twice One", rid="same", cost=50, norms={B1: 3})
        b = await м.добавить("Twice One", rid="same", cost=50, norms={B1: 3})
        eq("Е ответ не дошёл, запрос повторили: позиция одна, ответ тот же",
           (a["http"], b["http"], (b["item"] or Ответ())["id"], [i for i in м.ids() if CE._num_of(i) > 126], b["norms"]),
           (200, 200, "p127", ["p127"], {B1: 3}))
        eq("Е история и нормы — по одному разу", (len(await м.история("p127")), await db._db.stock_norms.count_documents({})), (3, 1))
        c = await м.добавить("Twice One", rid="other")
        eq("Е другой запрос с тем же названием — «уже есть»", (c["http"], c["error"]), (409, "exists"))
        x, y = await asyncio.gather(м.добавить("Twice Two", rid="pair"), м.добавить("Twice Two", rid="pair"))
        eq("Е два одинаковых запроса разом — одна позиция",
           (x["http"], y["http"], (x["item"] or Ответ())["id"], (y["item"] or Ответ())["id"], len(м.каталог())), (200, 200, "p128", "p128", 128))
        x, y = await asyncio.gather(м.добавить("Twice Three", rid="p1"), м.добавить("Twice Four", rid="p2"))
        eq("Е два разных разом — две позиции с разными номерами и метками",
           (sorted([(x["item"] or Ответ())["id"], (y["item"] or Ответ())["id"]]), len(м.каталог()),
            len({м.запись("p129")["slug"], м.запись("p130")["slug"]})), (["p129", "p130"], 130, 2))


# ── Ж ─────────────────────────────────────────────────────────────────────────
async def часть_ж():
    шапка("── Ж. чай оператору ──────────────────────────────────────────────")
    async with Склад() as м:
        без = next(p["id"] for p in БАЗА if not p.get("tip"))
        с = next(p["id"] for p in БАЗА if p.get("tip"))
        r = await м.api("tip", id=без, on=True)
        eq("Ж включили: ставка в каталоге и у расчёта чая", (r["http"], r["tip"], м.запись(без)["tip"], cash_math.tea_rates().get(без)), (200, True, 50, 50))
        eq("Ж на странице позиции — включён", (await м.позиция(без))["tip"], True)
        r = await м.api("tip", id=с, on=False)
        eq("Ж выключили: поля нет, чая за позицию нет", (r["http"], r["tip"], "tip" in м.запись(с), cash_math.tea_rates().get(с)), (200, False, False, None))
        eq("Ж остальное в записях не тронуто",
           [{k: v for k, v in p.items() if k != "tip"} for p in м.каталог()] == [{k: v for k, v in p.items() if k != "tip"} for p in БАЗА], True)
        eq("Ж не «да/нет» и нет позиции", ((await м.api("tip", id=без, on="yes"))["error"], (await м.api("tip", id=без))["error"],
                                          (await м.api("tip", id="p999", on=True))["http"]), ("bad_args", "bad_args", 404))


# ── З ─────────────────────────────────────────────────────────────────────────
async def часть_з():
    шапка("── З. убрать из каталога ─────────────────────────────────────────")
    async with Склад() as м:
        await м.добавить("Stolichnaya Elit 1 ltr", cost=95, norms={B1: 4}, tip=True, photo=снимок(PNG))
        z = м.запись("p127")
        r = await м.убрать("p127")
        eq("З ответ", (r["http"], r["ok"], r["id"], r["name"], r["how"]), (200, True, "p127", "Stolichnaya Elit 1 ltr", "archived"))
        a = м.в_архиве("p127")
        eq("З в архиве — запись целиком, с меткой, когда и кем убрана и где стояла",
           ({k: v for k, v in a.items() if k not in CE.ARCHIVE_ONLY} == dict(z), a["archived_by"],
            (a["archived_at"] or "")[:10], a["before"] == [p["id"] for p in БАЗА if p["cat"] == "Водка"], a["cats_before"]),
           (True, "Тест-владелец", "2026-12-01", True, []))
        eq("З из каталога ушла, прежние позиции целы", ("p127" in м.ids(), м.каталог() == БАЗА), (False, True))
        d = await м.прайс()
        eq("З «Прайс», оператор, нормы, чай и файл заявки её не видят; убранных — одна",
           ((await м.прайс("p127")).get("id"), d["total"], d["catalog"], [x for x in OP._load_catalog() if x["id"] == "p127"],
            await м.нормы("p127"), cash_math.tea_rates().get("p127"), SUP._nums()[0].get("p127")),
           (None, 126, {"can": True, "archived": 1}, [], None, None, None))
        eq("З снимок, закупка и нормы лежат — для «Вернуть»",
           (len(м.файлы()), (await db.cost_overrides()).get("p127") is not None, await db._db.stock_norms.count_documents({"product_id": "p127"})),
           (1, True, 1))
        f = await м.get("/api/owner/catalog/edit/form")
        eq("З номер заново не выдаётся", (f["no"], f["archived"]), (128, 1))
        b = await м.добавить("Stolichnaya Elit 1 ltr")
        eq("З название занято убранной", (b["http"], b["error"], b["where"], b["id"]), (409, "exists", "archive", "p127"))
        c = await м.добавить("Stolichnaya Elit 0.7 ltr")
        eq("З метка убранной другой позиции не достаётся",
           ((c["item"] or Ответ())["id"], м.запись("p128")["slug"] != a["slug"], QR.slug_map().get("p127"), bool(м.запись("p128")["slug"])),
           ("p128", True, a["slug"], True))
        eq("З убрать второй раз и то, чего нет", ((await м.убрать("p127"))["http"], (await м.убрать("p999"))["http"]), (404, 404))
        l = await м.get("/api/owner/catalog/edit/archive")
        ряд = Ответ((l["rows"] or [{}])[0])
        eq("З «Убранные»: строка с номером, названием, категорией, днём", (len(l["rows"] or []), ряд["id"], ряд["no"], ряд["name"], ряд["cat"],
                                                                        (ряд["at"] or "")[:10], ряд["clean"]),
           (1, "p127", 127, "Stolichnaya Elit 1 ltr", "Водка", "2026-12-01", True))
        # прежнюю позицию убрать тоже можно — если ничто не держит
        r = await м.убрать("p5")
        eq("З прежнюю позицию без остатка убрать можно; её метка — прежняя и занята",
           (r["http"], "p5" in м.ids(), м.в_архиве("p5")["slug"], QR.slug_map().get("p5")), (200, False, МЕТКИ["p5"], МЕТКИ["p5"]))
        eq("З метки остальных прежних не сдвинулись", {k: v for k, v in QR.slug_map().items() if CE._num_of(k) <= 126} == МЕТКИ, True)
        eq("З прежнюю совсем удалить нельзя", ((await м.удалить_совсем("p5"))["error"],
                                              ((await м.get("/api/owner/catalog/edit/archive"))["rows"] or [{}])[0].get("clean")),
           ("used", False))


# ── И ─────────────────────────────────────────────────────────────────────────
async def часть_и():
    шапка("── И. что держит позицию ─────────────────────────────────────────")

    async def держит(м, pid="p127"):
        было = м.cat.read_bytes()
        r = await м.убрать(pid)
        p = await м.позиция(pid)
        итог = (r["http"], r["error"], [tuple(v for k, v in sorted(b.items()) if k not in ("name", "district")) for b in r["blocks"] or []],
                p["blocks"] == r["blocks"], м.cat.read_bytes() == было, м.arch.exists())
        if pid not in м.ids():                       # убрали вопреки причине — ставим обратно, сценарий идёт дальше
            м.cat.write_bytes(было)
            if м.arch.exists(): м.arch.unlink()
        return итог

    async with Склад() as м:
        await м.добавить("Hold One")
        eq("И ничто не держит — на странице позиции причин нет", (await м.позиция("p127"))["blocks"], [])
        await м.лист(B5, {"p127": 3, ВОДКА: 2}); await м.лист(B2, {"p127": 1})
        eq("И остаток на районах: каждый район строкой, с кодом и числом", await держит(м),
           (409, "busy", [("B2", "stock", 1), ("B5", "stock", 3)], True, True, False))
        await м.лист(B5, {"p127": 0, ВОДКА: 2}, день="2026-12-01", at=ЧАСЫ[0]); await м.лист(B2, {"p127": 0}, день="2026-12-01", at=ЧАСЫ[0])
        eq("И пересчитали в ноль — можно", (await м.позиция("p127"))["blocks"], [])
    async with Склад() as м:
        await м.добавить("Hold Two")
        await db._db.qr_codes.insert_one({"_id": "Q-1", "code": "Q-1", "product_id": "p127", "status": "active", "district": ""})
        eq("И код в реестре без места на складе", await держит(м), (409, "busy", [("qr", 1)], True, True, False))
        await db._db.qr_codes.update_one({"_id": "Q-1"}, {"$set": {"status": "removed"}})
        eq("И код убран — не держит", (await м.позиция("p127"))["blocks"], [])
        for i, st in enumerate(("pending", "confirmed", "approved", "delivered", "cancelled", "declined", "rejected")):
            await db._db.orders.insert_one({"order_id": f"O{i}", "status": st, "items": [{"id": "p127", "qty": 1}]})
        eq("И заказы в работе: три из семи (доставленные и отменённые — нет)", await держит(м), (409, "busy", [("orders", 3)], True, True, False))
        await db._db.orders.delete_many({})
        sid = await м.приёмка(B3, "p127")
        eq("И идёт приёмка с этой позицией", await держит(м), (409, "busy", [("supply",)], True, True, False))
        await db._db.supplies.update_one({"_id": sid}, {"$set": {"status": "done"}})
        eq("И приёмка закрыта — не держит", (await м.позиция("p127"))["blocks"], [])
        await db._db.supplies.insert_one({"_id": "S-zero", "status": "open", "items": [{"id": "p127", "name": "x", "qty": 0, "by_district": {B3: 0}, "got": {B3: 0}}]})
        eq("И поставка, где позиция нулевой строкой, — не держит", (await м.позиция("p127"))["blocks"], [])
        await db.zayavka_save(ДЕНЬ[0], {"p127": 6, ВОДКА: 2}, {})
        eq("И позицию просили у магазина, ответа ещё нет", await держит(м), (409, "busy", [("supply",)], True, True, False))
        шаг(CE.ZAYAVKA_LIVE_H * 60 + 5)
        eq("И заявке больше двух суток — не держит", (await м.позиция("p127"))["blocks"], [])
        await db.zayavka_save("2026-12-04", {ВОДКА: 2}, {})
        eq("И в последней заявке её нет — не держит", (await м.позиция("p127"))["blocks"], [])
        await db._db.offers.insert_one(offers.new_doc([{"id": "p127", "qty": 2}], 0, now=ЧАСЫ[0], code="OF1"))
        await db._db.offers.insert_one(offers.new_doc([{"id": ВОДКА, "qty": 1}], 0, {"id": "p127", "qty": 1}, now=ЧАСЫ[0], code="OF2"))
        await db._db.offers.insert_one(offers.new_doc([{"id": "p127", "qty": 2}], 0, now=ЧАСЫ[0] - timedelta(days=30), code="OF3"))
        await db._db.offers.insert_one({**offers.new_doc([{"id": "p127", "qty": 2}], 0, now=ЧАСЫ[0], code="OF4"), "status": "delivered"})
        eq("И действующие офферы (товаром и подарком); истёкший и исполненный — нет", await держит(м),
           (409, "busy", [("offer", 2)], True, True, False))
        await db._db.offers.delete_many({})
        eq("И подарок по акции убрать нельзя", await держит(м, ВИНО), (409, "busy", [("gift",)], True, True, False))
        настоящий = SR._base_calc

        async def сбой(*a, **k): raise RuntimeError("стенд: склад не посчитался")
        SR._base_calc = сбой
        try:
            eq("И остаток не посчитался — вслепую не убираем", await держит(м), (409, "busy", [("unknown",)], True, True, False))
        finally:
            SR._base_calc = настоящий
        eq("И всё снято — позиция убирается", ((await м.убрать("p127"))["http"], "p127" in м.ids()), (200, False))
    async with Склад() as м:
        await м.добавить("Hold Three")
        await м.лист(B1, {"p127": 2}); await db._db.orders.insert_one({"order_id": "O1", "status": "pending", "items": [{"id": "p127", "qty": 1}]})
        await db._db.offers.insert_one(offers.new_doc([{"id": "p127", "qty": 2}], 0, now=ЧАСЫ[0], code="OF1"))
        eq("И причины — все разом, остаток первым", [b["k"] for b in (await м.убрать("p127"))["blocks"] or []], ["stock", "orders", "offer"])

    # приз турнира Delivery Run: победителю его кладут в корзину прямо из каталога
    ПРИЗ1 = "p90"                                        # Dom Perignon — первое место, правило самого турнира
    ИТОГИ = datetime.fromtimestamp(dr_gifts.CLOSE_MS / 1000, timezone.utc)

    async def к(дата):
        шаг((дата - ЧАСЫ[0]).total_seconds() / 60)

    async def причины(м, pid): return [b["k"] for b in (await м.позиция(pid))["blocks"]]
    async with Склад() as м:
        await м.добавить("Prize Two", price=150); await м.добавить("Prize Four", price=150)
        cat = м.каталог(); next(p for p in cat if p["id"] == ПРИЗ1)["stock"] = False; м.cat.write_text(json.dumps(cat, ensure_ascii=False))
        eq("И приз за первое место убрать нельзя — и когда его нет «в наличии»", await держит(м, ПРИЗ1),
           (409, "busy", [("prize",)], True, True, False))
        eq("И остальные позиции турнир не держит", (await причины(м, "p127"), await причины(м, "p91")), ([], []))
        os.environ["DR_PRIZE_2_SKU"] = "p127"
        try:
            eq("И приз за второе место — какой назначен на сервере", (await держит(м), await причины(м, "p128")),
               ((409, "busy", [("prize",)], True, True, False), []))
            await db._db.dr_gifts.insert_one({"_id": "g2", "cup": dr_gifts.CUP, "place": 2, "sku": "p127", "state": "reserved"})
            await к(ИТОГИ + timedelta(days=CE.PRIZE_WAIT_D - 1))
            eq("И итоги были, победителя первого места ещё не записали — ждём его", await причины(м, ПРИЗ1), ["prize"])
            await к(ИТОГИ + timedelta(days=CE.PRIZE_WAIT_D + 1))
            eq("И не записали и за месяц — больше не держит", await причины(м, ПРИЗ1), [])
            eq("И приз записан за победителем и не получен — держит и через месяц", await причины(м, "p127"), ["prize"])
        finally:
            del os.environ["DR_PRIZE_2_SKU"]
        eq("И назначили другой приз, а этот уже за победителем — держит", await причины(м, "p127"), ["prize"])
        await db._db.dr_gifts.update_one({"_id": "g2"}, {"$set": {"state": "redeemed"}})
        eq("И приз получен — не держит", await причины(м, "p127"), [])
        eq("И позиция убирается", ((await м.убрать("p127"))["http"], "p127" in м.ids()), (200, False))
    async with Склад() as м:
        await db._db.dr_gifts.insert_one({"_id": "g1", "cup": dr_gifts.CUP, "place": 1, "state": "review"})
        await к(ИТОГИ + timedelta(days=CE.PRIZE_WAIT_D + 1))
        eq("И победитель записан, приз ему ещё не назначен — держит", await причины(м, ПРИЗ1), ["prize"])
        await db._db.dr_gifts.update_one({"_id": "g1"}, {"$set": {"state": "redeemed", "sku": ПРИЗ1}})
        eq("И первый приз получен — позиция свободна", await причины(м, ПРИЗ1), [])
        настоящий = dr_gifts._product
        dr_gifts._product = None                         # правило турнира сломано или его модуля уже нет
        try:
            eq("И призы не прочитались — страница позиции работает", (await м.позиция("p91"))["http"], 200)
        finally:
            dr_gifts._product = настоящий


# ── К ─────────────────────────────────────────────────────────────────────────
async def часть_к():
    шапка("── К. вернуть ────────────────────────────────────────────────────")
    async with Склад() as м:
        await м.добавить("Back One", cat="Виски", cost=80, norms={B2: 3}, tip=True, photo=снимок(PNG))
        await м.добавить("Back Two", cat="Виски")
        z = м.запись("p127")
        await м.убрать("p127")
        r = await м.вернуть_в_каталог("p127")
        it = r["item"] or Ответ()
        eq("К ответ — позиция с тем же номером", (r["http"], it["id"], it["no"], it["name"], it["tip"], it["img"] == z["img"]),
           (200, "p127", 127, "Back One", True, True))
        eq("К запись — та же до последнего поля (номер, метка, цены, фото, чай)", dict(м.запись("p127")), dict(z))
        eq("К место — прежнее: перед позицией, заведённой позже, за последним прежним виски",
           (м.рядом("p127", -1, "id"), м.рядом("p127", 1, "id"), м.рядом("p127", 2)),
           ([p["id"] for p in БАЗА if p["cat"] == "Виски"][-1], "p128", "Пиво"))
        eq("К архив пуст, прежние целы, файл снимка на месте", (м.архив(), м.прежние_целы(), len(м.файлы())), ([], True, 1))
        eq("К закупка и нормы — прежние", ((await SV.cost_map()).get("p127"), await м.нормы("p127")), (80, {"B2": 3}))
        d = await м.прайс()
        eq("К «Прайс» снова видит, убранных нет", ((await м.прайс("p127"))["no"], d["total"], d["catalog"]["archived"]), (127, 128, 0))
        eq("К вернуть второй раз и то, чего нет", ((await м.вернуть_в_каталог("p127"))["http"], (await м.вернуть_в_каталог("p5"))["http"]), (404, 404))
        # убрали, а в каталоге тем временем появилась позиция с таким названием
        зап = dict(м.запись("p128"))
        await м.убрать("p128")
        арх = dict(м.в_архиве("p128")) or {**зап, "archived_at": "2026-12-01T06:00:00+00:00", "archived_by": "",
                                            "before": [], "cats_before": []}
        cat = м.каталог(); cat.append({**cat[0], "id": "p400", "name": "back two"}); м.cat.write_text(json.dumps(cat, ensure_ascii=False))
        r = await м.вернуть_в_каталог("p128")
        eq("К такое название уже в каталоге — не возвращаем, запись остаётся в архиве",
           (r["http"], r["error"], r["id"], "p128" in м.ids(), bool(м.в_архиве("p128"))), (409, "exists", "p400", False, True))
        # оборвалось между архивом и каталогом: позиция в обоих — «Вернуть» чинит
        cat = [p for p in м.каталог() if p.get("id") not in ("p400", "p128")]
        cat.append({k: v for k, v in арх.items() if k not in CE.ARCHIVE_ONLY})
        м.cat.write_text(json.dumps(cat, ensure_ascii=False)); м.arch.write_text(json.dumps([арх], ensure_ascii=False))
        r = await м.вернуть_в_каталог("p128")
        eq("К позиция и в каталоге, и в архиве — возврат убирает её из архива, в каталоге одна",
           (r["http"], м.ids().count("p128"), м.архив()), (200, 1, []))
    # прежние позиции: убрали и вернули в любой очерёдности — витрина та же
    водка = [p["id"] for p in БАЗА if p["cat"] == "Водка"]
    вермут = next(p["id"] for p in БАЗА if p["cat"] == "Вермут")
    очереди = {
        "одну из середины": ([водка[3]], [водка[3]]),
        "первую в каталоге": ([водка[0]], [водка[0]]),
        "последнюю в категории": ([водка[-1]], [водка[-1]]),
        "две соседние, вернули в том же порядке": ([водка[3], водка[4]], [водка[3], водка[4]]),
        "две соседние, вернули в обратном": ([водка[3], водка[4]], [водка[4], водка[3]]),
        "сначала заднюю, потом переднюю": ([водка[4], водка[3]], [водка[3], водка[4]]),
        "три подряд вразнобой": ([водка[2], водка[4], водка[3]], [водка[4], водка[2], водка[3]]),
        "первую и вторую": ([водка[1], водка[0]], [водка[1], водка[0]]),
        "всю категорию": (водка[::-1], водка[4:] + водка[:4]),
        "единственную в категории": ([вермут], [вермут]),
        "единственную и соседей по витрине": ([вермут, "p1"] + [p["id"] for p in БАЗА if p["cat"] in ("Ром", "Джин")],
                                               [p["id"] for p in БАЗА if p["cat"] == "Джин"] + [вермут, "p1"]
                                               + [p["id"] for p in БАЗА if p["cat"] == "Ром"]),
    }
    итог = {}
    for имя, (убрать, вернуть) in очереди.items():
        async with Склад() as м:
            for pid in убрать:
                await м.убрать(pid)
            середина = [c["cat"] for c in (await м.get("/api/owner/catalog/edit/form"))["cats"] or []]
            for pid in вернуть:
                await м.вернуть_в_каталог(pid)
            итог[имя] = (середина == list(dict.fromkeys(p["cat"] for p in БАЗА)),
                         [{k: v for k, v in p.items() if k != "slug"} for p in м.каталог()] == БАЗА, м.архив())
    eq("К прежние позиции убрали и вернули в любой очерёдности — витрина та же, категории в форме на местах",
       итог, {k: (True, True, []) for k in очереди})
    async with Склад() as м:
        await м.убрать(вермут)
        eq("К единственную позицию категории убрали — категории на витрине нет, в форме она на своём месте",
           ("Вермут" in [p["cat"] for p in м.каталог()], [c["cat"] for c in (await м.get("/api/owner/catalog/edit/form"))["cats"]][3:6]),
           (False, ["Ром", "Вермут", "Джин"]))
        await м.добавить("Martini Rosso 1 ltr", cat="Вермут")
        eq("К новая позиция в такую категорию встаёт на место категории, а не в хвост каталога",
           (м.рядом("p127", -1), м.рядом("p127", 1)), ("Ром", "Джин"))
        await м.вернуть_в_каталог(вермут)
        eq("К вернули прежнюю — она снова первая в категории, перед новой",
           [p["id"] for p in м.каталог() if p["cat"] == "Вермут"], [вермут, "p127"])
        # новые позиции между собой: порядок заведения
        await м.добавить("Martini Extra Dry 1 ltr", cat="Вермут"); await м.добавить("Martini Fiero 1 ltr", cat="Вермут")
        for pid in ("p128", "p127", вермут): await м.убрать(pid)
        for pid in ("p127", вермут, "p128"): await м.вернуть_в_каталог(pid)
        eq("К и новые возвращаются на свои места", [p["id"] for p in м.каталог() if p["cat"] == "Вермут"], [вермут, "p127", "p128", "p129"])
        # запись архива без памяти о месте (положена руками) — как новая, в конец категории
        await м.убрать("p128")
        arch = м.архив()
        for a in arch: a.pop("before", None); a.pop("cats_before", None)
        м.arch.write_text(json.dumps(arch, ensure_ascii=False))
        await м.вернуть_в_каталог("p128")
        eq("К запись без памяти о месте встаёт в конец категории", [p["id"] for p in м.каталог() if p["cat"] == "Вермут"],
           [вермут, "p127", "p129", "p128"])


# ── Л ─────────────────────────────────────────────────────────────────────────
async def часть_л():
    шапка("── Л. удалить совсем ─────────────────────────────────────────────")
    async with Склад() as м:
        await м.добавить("Gone One", cost=80, norms={B2: 3, B4: 1}, photo=снимок(PNG))
        eq("Л из каталога совсем не удаляют — сначала убрать", ((await м.удалить_совсем("p127"))["http"], "p127" in м.ids()), (404, True))
        await м.убрать("p127")
        r = await м.удалить_совсем("p127")
        eq("Л ответ", (r["http"], r["ok"], r["id"], r["name"], r["how"]), (200, True, "p127", "Gone One", "purged"))
        eq("Л нет ни записи, ни снимка, ни норм, ни закупки, ни истории",
           (м.архив(), м.файлы(), await db._db.stock_norms.count_documents({}), (await db.cost_overrides()).get("p127"),
            await db._db.stock_changes.count_documents({}), м.каталог() == БАЗА), ([], [], 0, None, 0, True))
        r = await м.добавить("Gone Two")
        eq("Л номер свободен: следующая позиция — снова № 127, метка её собственная",
           ((r["item"] or Ответ())["id"], м.запись("p127")["slug"]), ("p127", "gon_two"))
        eq("Л удалить второй раз", (await м.удалить_совсем("p999"))["http"], 404)

    следы = {
        "код в реестре (даже убранный)": lambda: db._db.qr_codes.insert_one({"_id": "Q", "code": "Q", "product_id": "p127", "status": "removed"}),
        "заказ (даже отменённый)": lambda: db._db.orders.insert_one({"order_id": "O", "status": "cancelled", "items": [{"id": "p127", "qty": 1}]}),
        "поставка с числом": lambda: db._db.supplies.insert_one({"_id": "S", "status": "done", "items": [{"id": "p127", "qty": 6, "got": {B1: 6}}]}),
        "заявка магазину": lambda: db._db.zayavki.insert_one({"_id": "2026-11-30", "asked": {"p127": 6}}),
        "число в заявке, поставленное руками": lambda: db.zayavka_edit_set("2026-12-01", "p127", B1, 6),
        "списание": lambda: db._db.writeoffs.insert_one({"item": "p127", "qty": 1}),
        "перемещение": lambda: db._db.stock_transfers.insert_one({"product_id": "p127", "qty": 1}),
        "строка пересчёта с числом": lambda: db._db.stock_counts.insert_one({"district": B1, "day": "2026-11-30", "lines": [{"id": "p127", "actual": 2}]}),
        "строка ревизии с числом": lambda: db._db.stock_audits.insert_one({"district": B1, "lines": [{"id": "p127", "expected": 0, "got": 1}]}),
        "оффер (даже истёкший)": lambda: db._db.offers.insert_one(offers.new_doc([{"id": "p127", "qty": 1}], 0, now=ЧАСЫ[0] - timedelta(days=60), code="X")),
        "подарок в оффере": lambda: db._db.offers.insert_one(offers.new_doc([{"id": ВОДКА, "qty": 1}], 0, {"id": "p127", "qty": 1}, now=ЧАСЫ[0], code="Y")),
    }
    итог = {}
    for имя, след in следы.items():
        async with Склад() as м:
            await м.добавить("Used One", norms={B1: 1})
            await м.убрать("p127")
            await след()
            r = await м.удалить_совсем("p127")
            l = await м.get("/api/owner/catalog/edit/archive")
            итог[имя] = (r["http"], r["error"], bool(м.в_архиве("p127")), (l["rows"] or [{}])[0].get("clean"),
                         await db._db.stock_norms.count_documents({}))
    eq("Л позицию со следом совсем не удалить: остаётся в архиве, нормы целы", итог, {k: (409, "used", True, False, 1) for k in следы})
    async with Склад() as м:
        await м.добавить("Zero Lines")
        await м.убрать("p127")
        await db._db.stock_counts.insert_one({"district": B1, "day": "2026-11-30", "lines": [{"id": "p127", "name": "x", "price": 220, "unit": 1, "actual": 0, "counted": True}]})
        await db._db.supplies.insert_one({"_id": "S", "status": "done", "items": [{"id": "p127", "qty": 0, "got": {B1: 0}}]})
        await db._db.zayavki.insert_one({"_id": "2026-11-30", "asked": {"p127": 0, ВОДКА: 4}})
        eq("Л нулевые строки листа, поставки и заявки — не след", (await м.удалить_совсем("p127"))["http"], 200)


# ── М ─────────────────────────────────────────────────────────────────────────
async def часть_м():
    шапка("── М. «Отменить» у только что добавленной ────────────────────────")
    async with Склад() as м:
        await м.добавить("Undo One", cost=70, norms={B1: 2}, photo=снимок(PNG), tip=True)
        r = await м.убрать("p127", purge=True)
        eq("М убрана совсем одним запросом", (r["http"], r["how"], м.каталог() == БАЗА, м.архив(), м.файлы(),
                                              await db._db.stock_norms.count_documents({}), await db._db.stock_changes.count_documents({}),
                                              (await db.cost_overrides()).get("p127")), (200, "purged", True, [], [], 0, 0, None))
        eq("М номер свободен", (await м.get("/api/owner/catalog/edit/form"))["no"], 127)
        await м.добавить("Undo Two")
        await м.внести("U-1", "p127", B1)
        r = await м.убрать("p127", purge=True)
        eq("М её уже внесли на склад — отмены нет, позиция в каталоге", (r["http"], r["error"], "p127" in м.ids()), (409, "busy", True))
        await м.отменить("U-1")
        await db._db.orders.insert_one({"order_id": "O", "status": "delivered", "items": [{"id": "p127", "qty": 1}]})
        r = await м.убрать("p127", purge=True)
        eq("М ею пользовались, но сейчас ничто не держит — уходит в архив, не стирается",
           (r["http"], r["how"], bool(м.в_архиве("p127"))), (200, "archived", True))


# ── Н ─────────────────────────────────────────────────────────────────────────
async def часть_н():
    шапка("── Н. права ──────────────────────────────────────────────────────")
    async with Склад() as м:
        await м.добавить("Rights One")
        await м.добавить("Rights Two"); await м.убрать("p128")
        было, арх = м.cat.read_bytes(), м.arch.read_bytes()
        итог = {}
        for кто, код in ((СТАРШИЙ, 403), (ЧУЖОЙ, 401)):
            м.кто = кто
            итог[кто] = [
                (await м.get("/api/owner/catalog/edit/form"))["http"], (await м.позиция("p127"))["http"],
                (await м.get("/api/owner/catalog/edit/archive"))["http"], (await м.добавить("Rights Three"))["http"],
                (await м.убрать("p127"))["http"], (await м.вернуть_в_каталог("p128"))["http"], (await м.удалить_совсем("p128"))["http"],
                (await м.api("photo", id="p127", photo=снимок(PNG)))["http"], (await м.api("tip", id="p127", on=True))["http"]]
        eq("Н старшему — отказ на всех девяти ручках, чужому — «не пускаем»", итог, {СТАРШИЙ: [403] * 9, ЧУЖОЙ: [401] * 9})
        eq("Н каталог, архив и снимки после этого прежние", (м.cat.read_bytes() == было, м.arch.read_bytes() == арх, м.файлы()), (True, True, []))
        м.кто = СТАРШИЙ
        d = await м.прайс()
        eq("Н «Прайс» старшему: позиции видны, состав править нельзя, числа убранных нет",
           (d["http"], d["total"], d["catalog"]), (200, 127, {"can": False, "archived": 0}))
        eq("Н прежняя правка цены у старшего работает", (await м._post("/api/owner/stock/cost", {"id": "p127", "price": 55, "as": "Старший"}))[0], 200)
        eq("Н у адресов состава есть OPTIONS", [(await м.cl.options("/api/owner/catalog/edit/" + x)).status for x in
                                               ("form", "pos", "archive", "add", "remove", "restore", "purge", "photo", "tip")], [200] * 9)


# ── О ─────────────────────────────────────────────────────────────────────────
async def часть_о():
    шапка("── О. сбои файлов ────────────────────────────────────────────────")
    async with Склад() as м:
        for имя, текст in (("битый", "[{\"id\": \"p1\""), ("пустой список", "[]"), ("не список", "{\"a\": 1}"), ("не записи", "[1, 2]")):
            м.cat.write_text(текст, encoding="utf-8")
            r = await м.api("add", name="Broken One", cat="Водка", price=100)
            eq(f"О каталог {имя}: отказ, файл не переписан", (r["http"], r["error"], м.cat.read_text("utf-8")), (500, "failed", текст))
        shutil.copy(ИСХОДНЫЙ, м.cat)
        м.arch.write_text("{oops", encoding="utf-8")
        r = await м.добавить("Broken Two")
        eq("О архив битый: номер не узнать — позицию не заводим, каталог прежний", (r["http"], r["error"], м.каталог() == БАЗА), (500, "failed", True))
        м.arch.unlink()
        await м.добавить("Broken Three", photo=снимок(PNG))
        eq("О после сбоев всё работает", ("p127" in м.ids(), len(м.файлы())), (True, 1))
        # запись каталога не удалась — снимок, положенный до неё, убирается
        настоящая = CE._save

        def не_пишется(*a, **k): raise OSError("стенд: диск полон")
        CE._save = не_пишется
        try:
            r = await м.добавить("Broken Four", photo=снимок(JPG, "jpeg"), cost=10, norms={B1: 1})
        finally:
            CE._save = настоящая
        eq("О каталог не записался: позиции нет, её снимка, закупки, норм и истории — тоже",
           (r["http"], r["error"], "p128" in м.ids(), len(м.файлы()), (await db.cost_overrides()).get("p128"),
            await db._db.stock_norms.count_documents({"product_id": "p128"}), await db._db.stock_changes.count_documents({"product_id": "p128"})),
           (500, "failed", False, 1, None, 0, 0))
        CE._save = не_пишется
        try:
            r = await м.api("photo", id="p127", photo=снимок(JPG + b"2", "jpeg"))
        finally:
            CE._save = настоящая
        eq("О замена снимка не записалась: прежний снимок на месте, нового файла нет",
           (r["http"], м.файлы() == [м.запись("p127")["img"].rsplit("/", 1)[-1]]), (500, True))
        eq("О состав за одно действие меняется на одну позицию — иначе не пишем",
           [_бросает(lambda: CE._save(БАЗА[:-2], 126)), _бросает(lambda: CE._save([], 1)), _бросает(lambda: CE._save(БАЗА + [БАЗА[0]], 126))],
           [True, True, True])


def _бросает(fn):
    try:
        fn()
    except Exception:                                    # noqa: BLE001
        return True
    return False


# ── П ─────────────────────────────────────────────────────────────────────────
async def часть_п():
    шапка("── П. номер в обходе, файл заявки, метки ─────────────────────────")
    eq("П прежние позиции — на своих местах обхода", [CSO.order_key(p) for p in CSO.STOCK_ORDER], list(range(126)))
    eq("П заведённые из STAR — по своему номеру, чужие id — в конец",
       ([CSO.own_no(x) for x in ("p1", "p126", "p127", "p300", "custom", "", "p5x", "p0", None)],
        [CSO.order_key(x) for x in ("p127", "p300", "custom", "")]),
       ([1, 126, 127, 300, None, None, None, None, None], [126, 299, 126, 126]))
    async with Склад() as м:
        eq("П метки прежних 126 позиций — те же, что до правки", QR.slug_map() == МЕТКИ, True)
        for имя in ("Absolut Citron 1 ltr", "Absolut Vanilla 1 ltr", "Absolut 0.7 ltr", "Chivas Regal 25Y 1 ltr"):
            await м.добавить(имя)
        метки = QR.slug_map()
        новые = [метки[f"p{n}"] for n in range(127, 131)]
        eq("П похожие названия — разные метки, ни одна не совпала с прежней, прежние не сдвинулись",
           (len(set(новые)), set(новые) & set(МЕТКИ.values()), {k: v for k, v in метки.items() if CE._num_of(k) <= 126} == МЕТКИ),
           (4, set(), True))
        eq("П метка — та, что записана в позиции", [м.запись(f"p{n}")["slug"] for n in range(127, 131)], новые)
        прямо, обратно = SUP._nums()
        eq("П номера файла заявки: у всех свои, без повторов, новые — по своему номеру",
           (len(прямо), len(set(прямо.values())), [прямо.get(f"p{n}") for n in range(127, 131)], обратно.get(1)),
           (130, 130, [127, 128, 129, 130], CSO.STOCK_ORDER[0]))
        # позиция с чужим id (заведена руками в файле) — номер в хвосте, чужой не занимает
        cat = м.каталог(); cat.insert(3, {**cat[0], "id": "hand_made", "name": "Hand Made"}); м.cat.write_text(json.dumps(cat, ensure_ascii=False))
        прямо, _ = SUP._nums()
        eq("П позиция с чужим id получает свободный номер за последним", (прямо.get("hand_made"), len(set(прямо.values())) == len(прямо)), (131, True))


async def часть_т():
    шапка("── Т. что отдаётся наружу ───────────────────────────────────────")
    import api_server as A                                   # список того, что сервер отдаёт файлом
    async with Склад() as м:
        r = await м.добавить("Public One 1 ltr", photo=снимок(JPG, "jpeg"))
        img = (м.запись(r["item"]["id"]) or {}).get("img") or ""
        await м.убрать(r["item"]["id"])
        рядом = sorted(f.name for f in м.dir.iterdir() if f.is_file())
    eq("Т рядом с каталогом — только он, его прежняя копия и архив убранных", рядом, ["catalog.json", "catalog.json.prev", CE.ARCHIVE_NAME])
    eq("Т каталог и снимок, загруженный из STAR, клиенту отдаются", [A._is_public_asset(x) for x in ("catalog.json", img.lstrip("/"))], [True, True])
    eq("Т архив убранных, прежняя копия каталога и недописанные файлы наружу не отдаются",
       [A._is_public_asset(x) for x in (CE.ARCHIVE_NAME, "catalog.json.prev", "catalog.json.tmp", CE.ARCHIVE_NAME + ".tmp",
                                        img.lstrip("/") + ".tmp")], [False] * 5)


# ── Р ─────────────────────────────────────────────────────────────────────────
# Прежние позиции для историй: вся водка (соседи по категории), единственный
# вермут и оба арака (категория пропадает с витрины и возвращается).
СТАРЫЕ = [p["id"] for p in БАЗА if p["cat"] in ("Водка", "Вермут", "Арак")]


def _новые_в_хвосте(номера):
    """Заведённые из STAR стоят в категории после прежних и по порядку заведения."""
    новые = [n for n in номера if n > 126]
    return новые == sorted(новые) and номера[len(номера) - len(новые):] == новые


async def история(зерно):
    """Случайная череда действий; после каждого — состав, номера и метки сходятся."""
    rng = random.Random(зерно)
    беды = []
    async with Склад() as м:
        выдано, стёрто, имён = [], set(), 0
        for ход in range(rng.randint(10, 22)):
            живые = [i for i in м.ids() if CE._num_of(i) > 126]
            убранные = [a["id"] for a in м.архив()]
            что = rng.choice(["add", "add", "add", "remove", "restore", "purge", "tip", "photo", "old", "old", "old"])
            if что == "add":
                имён += 1
                cat = rng.choice(["Водка", "Пиво", "Вермут", "Арак", "Сигареты"])
                ждём = f"p{max([CE._num_of(i) for i in м.ids()] + [CE._num_of(i) for i in убранные] + [126]) + 1}"
                r = await м.добавить(f"Rnd {rng.choice(['Alpha', 'Beta', 'Gamma'])} {зерно} {имён}", cat=cat,
                                     tip=rng.random() < .3, **({"photo": снимок(PNG + bytes([имён % 250]))} if rng.random() < .4 else {}))
                if (r["item"] or {}).get("id") != ждём:
                    беды.append(f"ход {ход}: номер {(r['item'] or {}).get('id')} ≠ {ждём}")
                выдано.append(ждём)
            elif что == "remove" and живые:
                await м.убрать(rng.choice(живые))
            elif что == "restore" and убранные:
                await м.вернуть_в_каталог(rng.choice(убранные))
            elif что == "purge" and убранные:
                pid = rng.choice(убранные)
                if (await м.удалить_совсем(pid))["http"] == 200:
                    стёрто.add(pid)
            elif что == "tip" and живые:
                await м.api("tip", id=rng.choice(живые), on=rng.random() < .5)
            elif что == "photo" and живые:
                await м.api("photo", id=rng.choice(живые), photo=снимок(JPG + bytes([ход]), "jpeg"))
            elif что == "old":
                pid = rng.choice(СТАРЫЕ)
                await (м.убрать(pid) if pid in м.ids() else м.вернуть_в_каталог(pid))
            cat, arch = м.каталог(), м.архив()
            ids, aids = [p["id"] for p in cat], [a["id"] for a in arch]
            метки = QR.slug_map()
            cats = [p["cat"] for p in cat]
            ждём_файлы = sorted(p["img"].rsplit("/", 1)[-1] for p in cat + arch if "_" in p.get("img", "").rsplit("/", 1)[-1])
            for имя, ок in (
                ("id без повторов", len(set(ids + aids)) == len(ids + aids)),
                ("состав = прежние + выданные − стёртые", set(ids + aids) == {p["id"] for p in БАЗА} | (set(выдано) - стёрто)),
                ("прежние записи целы и стоят в прежнем порядке", [{k: v for k, v in p.items() if k != "slug"} for p in cat
                                                                  if CE._num_of(p["id"]) <= 126] == [p for p in БАЗА if p["id"] in ids]),
                ("новые в категории — за прежними и по порядку заведения",
                 all(_новые_в_хвосте([CE._num_of(p["id"]) for p in cat if p["cat"] == c]) for c in set(cats))),
                ("категории идут подряд", [c for i, c in enumerate(cats) if i == 0 or cats[i - 1] != c] == list(dict.fromkeys(cats))),
                ("метки без повторов и у прежних — прежние", len(set(метки.values())) == len(метки)
                 and all(метки.get(k, v) == v for k, v in МЕТКИ.items())),
                ("номера файла заявки без повторов", len(set(SUP._nums()[0].values())) == len(ids)),
                ("снимки на диске — ровно те, что в записях", м.файлы() == ждём_файлы),
            ):
                if not ок:
                    беды.append(f"ход {ход} ({что}): {имя}")
    return беды


async def часть_р(зёрна=None):
    зёрна = range(int(os.environ.get("CATALOG_SEEDS") or 40)) if зёрна is None else зёрна
    шапка(f"── Р. случайные истории: {len(зёрна)} ─────────────────────────────────────")
    беды = []
    for з in зёрна:
        беды += [f"зерно {з}: {b}" for b in await история(з)]
    eq(f"Р состав, номера, метки и прежние позиции сошлись во всех историях ({len(зёрна)})", беды[:6], [])


ЧАСТИ = (часть_а, часть_б, часть_в, часть_г, часть_д, часть_е, часть_ж, часть_з, часть_и, часть_к, часть_л, часть_м,
         часть_н, часть_о, часть_п, часть_т)


async def сценарии():
    for часть in ЧАСТИ:
        try:
            await часть()
        except Exception as e:                               # noqa: BLE001
            import traceback
            if not ТИХО[0]: traceback.print_exc()
            FAIL.append(f"упал: {часть.__name__}: {type(e).__name__}: {e}")


def _процесс(**env):
    r = subprocess.run([sys.executable, os.path.abspath(__file__)], capture_output=True, text=True, timeout=900,
                       env={**os.environ, **env})
    try:
        return json.loads(r.stdout.splitlines()[-1])
    except (IndexError, ValueError):
        return {"пунктов": 0, "провалы": [f"упал: процесс кончился без ответа: {(r.stderr or r.stdout)[-300:]}"]}


# ── С. чуткость ───────────────────────────────────────────────────────────────
# (имя, файл, что, на что) — испорченное правило. Поймана — только провалом пункта.
C, Q, O, S = "catalog_edit.py", "qr_routes.py", "config_stock_order.py", "supply_routes.py"
ПОРЧИ = (
    ("номер считается только по каталогу (убранные забыты)", C,
     "top = max([_num_of(p.get(\"id\")) for p in list(catalog) + list(archive)] + [len(STOCK_ORDER)])",
     "top = max([_num_of(p.get(\"id\")) for p in list(catalog)] + [len(STOCK_ORDER)])"),
    ("новая позиция встаёт в хвост каталога", C,
     "out.insert(_cat_start(catalog, list(archive), item[\"cat\"]) if at is None else at + 1, item)", "out.insert(len(out), item)"),
    ("новая позиция в категорию без позиций встаёт в хвост каталога", C,
     "out.insert(_cat_start(catalog, list(archive), item[\"cat\"]) if at is None else at + 1, item)",
     "out.insert(len(out) if at is None else at + 1, item)"),
    ("новая позиция встаёт в начало категории", C,
     "at = max((i for i, p in enumerate(catalog) if p.get(\"cat\") == item[\"cat\"]), default=None)",
     "at = min((i - 1 for i, p in enumerate(catalog) if p.get(\"cat\") == item[\"cat\"]), default=None)"),
    ("метка не записывается в позицию", C, "    item[\"slug\"] = slug\n", "    pass\n"),
    ("метка берётся без оглядки на занятые", C,
     "slug = qr_routes.slug_pick(spec[\"name\"], pid, set(qr_routes.slug_map().values()))",
     "slug = qr_routes.slug_pick(spec[\"name\"], pid, set())"),
    ("закупка не пишется", C, "            await db.cost_override_set(pid, spec[\"cost\"], who)\n", "            pass\n"),
    ("нормы не пишутся", C, "            res = await stock_routes.norm_set(o, pid, n, None, who, by_id)",
     "            res = {\"norm\": n}"),
    ("цена в историю не идёт", C,
     "    await stock_routes.change_log(\"price\", pid, None, spec[\"full\"][box], who, \"hand\", field=box)\n", ""),
    ("у пива в историю идёт цена за 12", C, "box = \"price_24_full\" if spec[\"beer\"] else \"price_full\"", "box = \"price_full\""),
    ("чай при добавлении не ставится", C, "    if spec[\"tip\"]:\n        item[\"tip\"] = TIP_RATE\n", ""),
    ("у пива не пишется цена за 24", C,
     "\"price_24_full\": _price(body.get(\"price_24\"), \"bad_price_24\")}", "}"),
    ("дубль названия ищется только в каталоге", C,
     "for where, rows in ((\"catalog\", catalog), (\"archive\", archive)):", "for where, rows in ((\"catalog\", catalog),):"),
    ("дубль названия сравнивается с регистром", C,
     "return re.sub(r\"\\s+\", \" \", re.sub(\"[\\u2018\\u2019\\u02bc`]\", \"'\", str(name or \"\"))).strip().casefold()",
     "return re.sub(r\"\\s+\", \" \", re.sub(\"[\\u2018\\u2019\\u02bc`]\", \"'\", str(name or \"\"))).strip()"),
    ("в названии можно кавычку и тег", C, "    if not NAME_RE.fullmatch(name) or not re.search", "    if not re.search"),
    ("цена без верхней границы", C, "    if v < 1 or v > 100000:\n        raise Bad(code)", "    if v < 1:\n        raise Bad(code)"),
    ("описание с тегом проходит", C, "if len(desc) > DESC_MAX or re.search(r\"[<>]\", desc):", "if len(desc) > DESC_MAX:"),
    ("снимок не проверяется по первым байтам", C, "    raise Bad(\"bad_photo\")\n\n\ndef photo_save", "    return b, \"png\"\n\n\ndef photo_save"),
    ("прежний загруженный снимок не убирается", C, "        if old != item[\"img\"]:\n            photo_drop(old, pid)\n", ""),
    ("убирается любой прежний снимок, и из репозитория", C,
     "    m = re.fullmatch(rf\"/products/({re.escape(pid)}_[0-9a-f]{{10}}\\.(?:jpg|png|webp))\", str(img or \"\"))",
     "    m = re.fullmatch(r\"/products/([\\w.]+)\", str(img or \"\"))"),
    ("повтор запроса заводит вторую позицию", C, "        if rid and rid in _DONE:\n            return _DONE[rid]\n", ""),
    ("остаток не держит позицию", C, "            if q > 0:\n                out.append({\"k\": \"stock\"", "            if q < 0:\n                out.append({\"k\": \"stock\""),
    ("заказ в работе не держит", C, "    if n:\n        out.append({\"k\": \"orders\", \"n\": int(n)})\n", ""),
    ("держат и доставленные заказы", C, "LIVE_ORDER = (\"pending\", \"confirmed\", \"approved\")", "LIVE_ORDER = (\"pending\", \"confirmed\", \"approved\", \"delivered\")"),
    ("идущая поставка не держит", C, "    if n or await _asked_lately(d, pid):\n        out.append({\"k\": \"supply\"})\n", ""),
    ("заявка магазину не держит", C, "    if n or await _asked_lately(d, pid):", "    if n:"),
    ("старая заявка держит вечно", C, "    return (datetime.now(timezone.utc) - at).total_seconds() < ZAYAVKA_LIVE_H * 3600", "    return True"),
    ("подарок по акции можно убрать", C, "        if config_gift.ITEM_ID == pid:\n            out.append({\"k\": \"gift\"})\n", ""),
    ("приз турнира можно убрать", C, "        if await _prize(d, pid):\n", "        if False:\n"),
    ("приз держит только до итогов", C, "dr_gifts.CLOSE_MS + PRIZE_WAIT_D * 86_400_000", "dr_gifts.CLOSE_MS"),
    ("приз без победителя держит вечно", C, "        elif datetime.now(timezone.utc).timestamp() * 1000 < dr_gifts.CLOSE_MS + PRIZE_WAIT_D * 86_400_000:", "        else:"),
    ("полученный приз держит", C, "            if g.get(\"state\") != \"redeemed\":\n                return True\n        elif", "            return True\n        elif"),
    ("полученный приз держит по записи о победителе", C, "{\"sku\": pid, \"state\": {\"$ne\": \"redeemed\"}}", "{\"sku\": pid}"),
    ("приз за победителем держит, только пока он назначен на сервере", C,
     "    if await d.dr_gifts.find_one({\"sku\": pid, \"state\": {\"$ne\": \"redeemed\"}}, {\"_id\": 1}):\n        return True\n", ""),
    ("приза нет «в наличии» — не держит", C, "{pid: {**item, \"stock\": True}}", "{pid: item}"),
    ("призом считается одно первое место", C, "    for place in (1, 2, 3):", "    for place in (1,):"),
    ("сбой призов роняет страницу позиции", C, "        log.warning(f\"[catalog] призы турнира не прочитаны: {e}\")", "        raise"),
    ("оффер не держит", C, "    if n:\n        out.append({\"k\": \"offer\", \"n\": n})\n", ""),
    ("истёкший оффер держит", C, "            if offers.state(doc) == \"active\":\n                n += 1", "            n += 1"),
    ("непосчитанный остаток — будто ноль", C, "    if base is None:\n        out.append({\"k\": \"unknown\"})\n    else:", "    if base is not None:"),
    ("код в реестре не держит", C, "        if n:\n            out.append({\"k\": \"qr\", \"n\": int(n)})\n", ""),
    ("убрать можно и то, что держат", C, "        if why:\n            raise Bad(\"busy\", 409, blocks=why)\n", ""),
    ("убранная стирается, а не уходит в архив", C,
     "                                [a for a in archive if a.get(\"id\") != pid] + [rec])", "                                [a for a in archive if a.get(\"id\") != pid])"),
    ("в архив не пишется метка", C, "rec = {**item, \"slug\": item.get(\"slug\") or qr_routes.slug_map().get(pid) or \"\",", "rec = {**item,"),
    ("возврат ставит позицию в хвост каталога", C, "put_back(catalog, archive, rec, item), len(catalog))", "catalog + [item], len(catalog))"),
    ("возврат ставит позицию в конец категории, а не на прежнее место", C,
     "put_back(catalog, archive, rec, item), len(catalog))", "insert(catalog, item, archive), len(catalog))"),
    ("место на витрине не запоминается", C, "\"before\": line[:line.index(pid)],", "\"before\": [],"),
    ("место категории не запоминается", C, "\"cats_before\": cl[:cl.index(str(item.get(\"cat\") or \"\"))]}", "\"cats_before\": []}"),
    ("место считается без убранных соседей", C,
     "line, cl = lineup(catalog, archive, item.get(\"cat\")), cat_lineup(catalog, archive)",
     "line, cl = lineup(catalog, [], item.get(\"cat\")), cat_lineup(catalog, archive)"),
    ("место категории считается без убранных категорий", C,
     "line, cl = lineup(catalog, archive, item.get(\"cat\")), cat_lineup(catalog, archive)",
     "line, cl = lineup(catalog, archive, item.get(\"cat\")), cat_lineup(catalog, [])"),
    ("возвращённая встаёт перед теми, за кем стояла", C, "        at = max(hit) + 1\n", "        at = min(hit)\n"),
    ("первая в категории возвращается последней", C, "        at = min(pos.values())\n", "        at = max(pos.values()) + 1\n"),
    ("категория возвращается в хвост каталога", C, "    for c in order[order.index(cat) + 1:]:", "    for c in []:"),
    ("память о месте уходит в запись каталога", C,
     "ARCHIVE_ONLY = (\"archived_at\", \"archived_by\", \"before\", \"cats_before\")", "ARCHIVE_ONLY = (\"archived_at\", \"archived_by\")"),
    ("категории формы — без оставшихся только в архиве на местах", C,
     "        order.insert(_spot(order, a[\"cats_before\"]) if isinstance(a.get(\"cats_before\"), list)\n                     else len(order), c)",
     "        order.insert(len(order), c)"),
    ("при замене снимка новый файл остаётся, когда каталог не записался", C,
     "            if old != item[\"img\"]:\n                photo_drop(item[\"img\"], pid)\n            raise", "            raise"),
    ("число в заявке руками — не след", C,
     "    if await d.zayavka_edits.find_one({f\"by.{pid}\": {\"$exists\": True}}, {\"_id\": 1}):\n        return False                                 # число в заявке ставили руками\n", ""),
    ("возврат не смотрит, занято ли название", C, "            if hit:\n                raise Bad(\"exists\", 409, where=\"catalog\", id=hit.get(\"id\"))\n            await asyncio.to_thread(_save, put_back(", "            await asyncio.to_thread(_save, put_back("),
    ("после возврата запись остаётся и в архиве", C, "        await asyncio.to_thread(_dump, _arch_file(), [a for a in archive if a.get(\"id\") != pid])\n    log.info(f\"[catalog] {by_id} вернул", "    log.info(f\"[catalog] {by_id} вернул"),
    ("совсем удаляется и прежняя позиция", C, "    if _num_of(pid) <= len(STOCK_ORDER):\n        return False                                 # прежние позиции — только в архив\n", ""),
    ("совсем удаляется позиция с кодом в реестре", C, "    if await d.qr_codes.find_one({\"product_id\": pid}, {\"_id\": 1}):\n        return False\n", ""),
    ("совсем удаляется позиция с заказом", C, "    if await d.orders.find_one({\"items.id\": pid}, {\"_id\": 1}):\n        return False\n", ""),
    ("совсем удаляется позиция со списанием", C, "    if await d.writeoffs.find_one({\"item\": pid}, {\"_id\": 1}):\n        return False\n", ""),
    ("совсем удаляется позиция с перемещением", C, "    if await d.stock_transfers.find_one({\"product_id\": pid}, {\"_id\": 1}):\n        return False\n", ""),
    ("совсем удаляется позиция из заявки магазину", C, "    if await d.zayavki.find_one({f\"asked.{pid}\": {\"$gt\": 0}}, {\"_id\": 1}):\n        return False\n", ""),
    ("нулевая строка листа считается следом", C, "    return isinstance(doc, (int, float)) and not isinstance(doc, bool) and doc > 0", "    return isinstance(doc, (int, float)) and not isinstance(doc, bool)"),
    ("при удалении совсем нормы остаются", C, "            await d.stock_norms.delete_many({\"product_id\": pid})\n", ""),
    ("при удалении совсем снимок остаётся", C, "        photo_drop(rec.get(\"img\"), pid)\n    # Вместе с записью", "    # Вместе с записью"),
    ("чай не снимается", C, "            item.pop(\"tip\", None)", "            pass"),
    ("состав правит и старший", C, "        if not _may(request):\n            return _err(\"forbidden\", 403)\n", ""),
    ("битый каталог читается пустым и переписывается", C,
     "    data = json.loads(_cat_file().read_text(encoding=\"utf-8\"))\n    if not isinstance(data, list) or not data or not all(isinstance(p, dict) for p in data):\n        raise ValueError(\"catalog.json не список позиций\")\n    return data",
     "    try:\n        data = json.loads(_cat_file().read_text(encoding=\"utf-8\"))\n    except ValueError:\n        data = []\n    return data if isinstance(data, list) else []"),
    ("битый архив читается пустым", C, "    data = json.loads(f.read_text(encoding=\"utf-8\"))\n    if not isinstance(data, list):\n        raise ValueError(f\"{ARCHIVE_NAME} не список\")",
     "    try:\n        data = json.loads(f.read_text(encoding=\"utf-8\"))\n    except ValueError:\n        data = []"),
    ("снимок остаётся, когда каталог не записался", C, "        except Exception:\n            photo_drop(img, pid)\n            raise", "        except Exception:\n            raise"),
    ("копия прежнего каталога не делается", C, "        shutil.copy2(_cat_file(), _cat_file().with_name(_cat_file().name + \".prev\"))", "        pass"),
    ("«Прайс» разрешает состав всем", "stock_value.py", "        can = catalog_edit.may(request[\"owner_id\"])", "        can = True"),
    ("номер в обходе — только из списка", O, "    if m and int(m.group(1)) > len(STOCK_ORDER):\n        return int(m.group(1))\n", ""),
    ("номера файла заявки — подряд по каталогу", S, "        no = own_no(pid)\n        if no is not None:", "        no = None\n        if no is not None:"),
    ("записанная метка не занимается заранее", Q, "        if pid and slug and pid not in out and slug not in taken:\n            out[pid] = slug; taken.add(slug)", "        if False:\n            pass"),
    ("метки не видят архив", Q, "    for p in list(catalog) + [a for a in archive if isinstance(a, dict)]:", "    for p in list(catalog):"),
)


def _испорченный(папка, порча):
    имя, файл, было, стало = порча
    txt = open(os.path.join(ROOT, файл), encoding="utf-8").read()
    if txt.count(было) != 1:
        return имя, None, f"образец встречается {txt.count(было)} раз"
    txt = txt.replace(было, стало)
    где = tempfile.mkdtemp(dir=папка)
    with open(os.path.join(где, файл), "w", encoding="utf-8") as f: f.write(txt)
    try:
        compile(txt, файл, "exec")
    except SyntaxError as e:
        return имя, None, f"испорченный код не разбирается: {e}"
    os.symlink(os.path.join(ROOT, "catalog.json"), os.path.join(где, "catalog.json"))
    return имя, _процесс(CATALOG_QUIET="1", DROP_PATCH=где), ""


def порчи():
    шапка(f"── С. чуткость: {len(ПОРЧИ)} порч, долями по {ДОЛЕЙ} ──────────────────────")
    with tempfile.TemporaryDirectory() as папка, ThreadPoolExecutor(ДОЛЕЙ) as ex:
        for имя, о, беда in ex.map(lambda p: _испорченный(папка, p), ПОРЧИ):
            if о is None:
                eq(f"С порча годится: {имя}", беда, "")
                continue
            пунктом = [f for f in о["провалы"] if not f.startswith("упал")]
            упал = [f for f in о["провалы"] if f.startswith("упал")]
            eq(f"С поймана ({len(пунктом)}): {имя}", bool(пунктом) or о["провалы"][:2], True)
            eq(f"С сценарий при порче цел: {имя}", упал[:1], [])
    о = _процесс(CATALOG_QUIET="1")
    eq("С без порчи — чисто", о["провалы"], [])


async def main():
    if os.environ.get("CATALOG_QUIET"):                      # прогон испорченной копии
        ТИХО[0] = True
        await сценарии()
        if not FAIL:
            await часть_р(range(8))
        print(json.dumps({"пунктов": ПУНКТОВ[0], "провалы": FAIL}, ensure_ascii=False))
        return 1 if FAIL else 0
    await сценарии()
    await часть_р()
    if "--без-порч" not in sys.argv[1:] and not FAIL:
        порчи()
    print(f"\nИТОГ: {'все прошли' if not FAIL else f'провалено {len(FAIL)}: {FAIL[:12]}'} — пунктов {ПУНКТОВ[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
