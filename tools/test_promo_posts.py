"""Рекламный бот: два поста с новогодним турниром рядом с прежним постом.

Владелец, 21 дек 2026: «сделай так чтобы в посте бота @ambarpr_bot были вот еще вот эти два поста /
текст одинаковый фотки разные». «Пост бота» — карточки, которые бот отдаёт своим, когда в чате
набирают его имя: выбранная уходит в чат картинкой с текстом и кнопкой. Прежняя карточка остаётся,
две новые стоят следом.

Он же, вечером того же дня: «мне надо, чтобы теперь вот картинка, на которой написано «В погоне за Дом
Периньон», основной текст, выходила, когда нажимаешь «Старт» в боте». С этого на «Start» бот отвечает
первым из новых постов — этой картинкой со своим текстом и той же кнопкой.

И ещё позже: «убери оттуда из поста текст про вино в подарок / и вино к ужину шмпанское к и тд до след
абзауа». Из текста новых постов ушли абзац «Вино к ужину, шампанское к празднику…» и строка «От 1 000
AED — вино в подарок!»; текст у двух постов один, поэтому из обоих. Прежний пост не менялся.

И следом прислал текст заново: «делай вот этот текст» (снимок черновика, где жирным «доставка
алкоголя») и вставкой — «вот это окончательный вариант»: три абзаца, заголовка «Новогодний турнир
AMBAR» в нём уже нет. Со снимка взяты две вещи, которых вставка не несёт: пробел после 🥂 и жирный.

Работают настоящие обработчики promo_bot (on_inline, on_chosen, cmd_start), настоящий сборщик журнала
отчёта «Реклама» (owner_routes._promo_log) и настоящая раздача файлов (api_server.handle_static) — на
базе в памяти, с подставным Telegram: бот-заглушка принимает картинку и выдаёт id по её содержимому,
так что видно, какой файл ушёл в какую карточку. Наружу тест не ходит: соединение не с этим
компьютером проваливает пункт.

В конце — нарочные поломки кода: каждая должна провалить хотя бы один пункт. Поломка, на которой тест
обрывается, пойманной не считается.

    python3 tools/test_promo_posts.py
"""
import asyncio, hashlib, inspect, os, re, socket, sys
from types import SimpleNamespace
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN",
           "PROMO_BOT_TOKEN", "AMBAR_GEO_BOT_TOKEN", "AMBAR_DEVICE_BOT_TOKEN", "FX_RELAY_TOKEN"):
    os.environ[_k] = ""                       # до импорта кода проекта: ни базы, ни телеграма
os.environ["AMBAR_OWNER_IDS"] = "76,77"       # первый владелец бота ни разу не открывал — телеграм ему не пишет
os.environ["AMBAR_POSTER_IDS"] = "78"         # кому ещё можно доставать карточку
os.environ["MAIN_BOT_USERNAME"] = "ShopBot"
os.environ["AMBAR_PUBLIC_ORIGIN"] = "https://shop.test"
os.chdir(ROOT)                                # бот ищет картинки рядом с собой, как на сервере

НАРУЖУ = []
_connect = socket.socket.connect
def _сторож(self, addr):
    хост = addr[0] if isinstance(addr, tuple) else str(addr)
    if хост not in ("127.0.0.1", "::1", "localhost"):
        НАРУЖУ.append(хост)
        raise OSError("тест наружу не ходит")
    return _connect(self, addr)
socket.socket.connect = _сторож

import logging; logging.disable(logging.CRITICAL)
from aiohttp import web                                               # noqa: E402
from aiohttp.test_utils import make_mocked_request                    # noqa: E402
from mongomock_motor import AsyncMongoMockClient                      # noqa: E402
import db, api_server, owner_routes, config_promo as promo, promo_bot  # noqa: E402

# Слова владельца — окончательный вариант. ВСТАВКА — как он прислан, буква в букву. ТЕКСТ — то, что
# уходит: та же вставка и две вещи со снимка его черновика, которых вставка не несёт, — пробел после
# 🥂 и жирный на «доставка алкоголя». Текст в настройке сверяется с ТЕКСТ. УБРАНО — куски первого
# текста, которые он велел убрать: вернуться в пост они не должны.
ВСТАВКА = "\n\n".join([
    "🥂AMBAR — проверенная доставка алкоголя по Дубаю",
    "Каждый день с 12:00 до 06:00, по всем районам. Виски, вино, шампанское, пиво — весь ассортимент с ценами в приложении. Оплата при получении!",
    "🎁 Заказывайте от 300 AED, играйте в приложении и выиграйте бутылочку Dom Pérignon как приятное дополнение на новогодний стол!",
])
ТЕКСТ = ВСТАВКА.replace("🥂AMBAR", "🥂 AMBAR").replace("доставка алкоголя", "<b>доставка алкоголя</b>")
assert ТЕКСТ.count("<b>") == 1 and ТЕКСТ.count("🥂 AMBAR") == 1
УБРАНО = ("Вино к ужину, шампанское к празднику или всё для большой компании — привезём прямо к вашей двери!",
          "🎁 От 1 000 AED — вино в подарок!")
# Прежний пост — как был до новых: просьба убрать подарок относилась к посту с турниром, не к нему.
ПРЕЖНИЙ = ("<b>AMBAR — проверенная доставка алкоголя по Дубаю ✅</b>\n\n"
           "Каждый день с 12:00 до 06:00, по всем районам. Виски, вино, "
           "шампанское, пиво — весь ассортимент с ценами в приложении.\n\n"
           "Оплата при получении.\n\n"
           "🍷🎁 <b>Вино в подарок от 1000 AED заказа</b>")
С_АБЗАЦЕМ = ТЕКСТ.replace("по Дубаю\n\n", "по Дубаю\n\n" + УБРАНО[0] + "\n\n")
С_ПОДАРКОМ = ТЕКСТ + "\n\n" + УБРАНО[1]
assert С_АБЗАЦЕМ != ТЕКСТ and С_ПОДАРКОМ != ТЕКСТ
СТАРАЯ, НОВАЯ1, НОВАЯ2 = "promo_post_ru3.jpg", "promo_post_ny1.jpg", "promo_post_ny2.jpg"
КНОПКА = "Открыть AMBAR"
FAIL, ВСЕГО, ТИХО = [], [0], [False]


def eq(имя, дали, ждём):
    ок = дали == ждём
    ВСЕГО[0] += 1
    if not ТИХО[0]:
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def fid(имя):
    """id, который бот-заглушка выдаёт за файл с таким содержимым."""
    return "fid:" + hashlib.sha1(open(os.path.join(ROOT, имя), "rb").read()).hexdigest()


def jpeg(имя):
    """Что за файл лежит: по заголовкам JPEG, без посторонних библиотек.
    (начало, развёртка, ширина×высота, цветность, EXIF, ICC, конец, меньше 5 МБ)"""
    b = open(os.path.join(ROOT, имя), "rb").read()
    i, кадр, exif, icc = 2, None, False, False
    while i + 4 <= len(b) and b[i] == 0xFF:
        m, n = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
        seg = b[i + 4:i + 2 + n]
        if m in (0xC0, 0xC1, 0xC2):
            кадр = ("обычная" if m == 0xC0 else "прогрессивная" if m == 0xC2 else "другая",
                    (int.from_bytes(seg[3:5], "big"), int.from_bytes(seg[1:3], "big")),
                    "полная" if all(seg[7 + 3 * k] == 0x11 for k in range(seg[5])) else "прорежена")
        exif = exif or (m == 0xE1 and seg[:4] == b"Exif")
        icc = icc or (m == 0xE2 and seg[:11] == b"ICC_PROFILE")
        if m == 0xDA:
            break
        i += 2 + n
    return (b[:2] == b"\xff\xd8",) + (кадр or (None, None, None)) + (exif, icc, b[-2:] == b"\xff\xd9", len(b) < 5 * 1024 * 1024)


class Бот:
    """Telegram понарошку: принимает фото, отдаёт id по содержимому; кому писать нельзя — отказывает."""
    id = 999

    def __init__(self, молчат=(76,)):
        self.молчат, self.загрузки, self.убрано = set(молчат), [], 0

    async def send_photo(self, chat, photo=None, caption=None, **kw):
        if chat in self.молчат:
            raise RuntimeError("chat not found")
        id_ = "fid:" + hashlib.sha1(photo.read()).hexdigest()
        self.загрузки.append((chat, id_))
        бот = self

        class Сообщение:
            photo = [SimpleNamespace(file_id="мелкая"), SimpleNamespace(file_id=id_)]

            async def delete(self):
                бот.убрано += 1
        return Сообщение()


def база(имя):
    db._db = AsyncMongoMockClient()[имя]


async def набрал(бот, uid, слова):
    """Человек набрал в чате имя бота и слова после него. → (карточки как их получит телеграм, параметры ответа)"""
    ответ = {}

    async def answer(results, **kw):
        ответ.update(карточки=[r.to_dict() for r in results], kw=kw)
    await promo_bot.on_inline(SimpleNamespace(inline_query=SimpleNamespace(
        from_user=SimpleNamespace(id=uid), query=слова, answer=answer)), SimpleNamespace(bot=бот))
    return ответ.get("карточки"), ответ.get("kw") or {}


async def выбрал(rid, слова=""):
    await promo_bot.on_chosen(SimpleNamespace(chosen_inline_result=SimpleNamespace(
        result_id=rid, query=слова, inline_message_id="x",
        from_user=SimpleNamespace(id=77, full_name="Тест Тестов", username="test"))), SimpleNamespace(bot=None))


async def старт(бот, uid, имя):
    """Человек нажал «Start» в самом боте. → чем бот ответил"""
    ответ = {}

    async def reply_photo(**kw):
        ответ.update(фото=kw.get("photo"), текст=kw.get("caption"), разметка=kw.get("parse_mode"),
                     кнопки=[(b.text, b.url) for ряд in kw["reply_markup"].inline_keyboard for b in ряд])

    async def reply_text(*a, **kw):
        ответ.update(фото=None, текст=a[0] if a else kw.get("text"))
    await promo_bot.cmd_start(SimpleNamespace(effective_user=SimpleNamespace(id=uid, first_name=имя),
                                              message=SimpleNamespace(reply_photo=reply_photo, reply_text=reply_text)),
                              SimpleNamespace(bot=бот))
    return ответ


async def файл(путь):
    r = await api_server.handle_static(make_mocked_request("GET", "/" + путь, match_info={"path": путь}))
    if not isinstance(r, web.FileResponse):
        return (r.status, None, None)
    отдан = getattr(r, "_path", None)
    return (r.status, r.headers.get("Content-Type"), bool(отдан) and os.path.samefile(str(отдан), os.path.join(ROOT, путь)))


def ключи(карточки):
    return [c["id"] for c in карточки or []]


async def прогон():
    новые = [c for c in promo.POSTS if c["key"] in ("ny1", "ny2")]

    if not ТИХО[0]: print("── А. Текст и картинки ──")
    eq("А1 карточки по порядку: прежний пост (RU, EN) и два новых следом", [c["key"] for c in promo.POSTS], ["ru", "en", "ny1", "ny2"])
    eq("А2 текст у обоих новых — слова владельца, буква в букву", [c["text"] for c in новые], [ТЕКСТ, ТЕКСТ])
    def разметка(t):
        голый = re.sub(r"</?b>", "", t)
        return (len(голый.encode("utf-16-le")) // 2 <= 1024, re.findall(r"<[^>]*>", t), [ч for ч in "<>&" if ч in голый],
                [с for с in t.split("\n") if с != с.strip()])
    eq("А3 текст влезает в подпись к фото (1024); из разметки в нём один закрытый жирный; пробелов по краям строк нет",
       [разметка(c["text"]) for c in новые], [(True, ["<b>", "</b>"], [], [])] * 2)
    eq("А10 в тексте новых постов нет ни абзаца «Вино к ужину…», ни строки про вино в подарок; абзацев три",
       [([к for к in ("Вино к ужину", "привезём", "в подарок", "1 000", "Новогодний турнир AMBAR") if к in c["text"]], len(c["text"].split("\n\n"))) for c in новые],
       [([], 3)] * 2)
    eq("А12 слова — вставка владельца, буква в букву: от неё текст отличают только пробел после 🥂 и жирный на «доставка алкоголя»",
       [(re.sub(r"</?b>", "", c["text"]).replace("🥂 AMBAR", "🥂AMBAR"), re.findall(r"<b>(.*?)</b>", c["text"])) for c in новые],
       [(ВСТАВКА, ["доставка алкоголя"])] * 2)
    eq("А11 прежний пост не менялся: строка про вино в подарок в нём на месте",
       (promo.POSTS[0]["text"], promo.POST_TEXT["ru"]), (ПРЕЖНИЙ, ПРЕЖНИЙ))
    eq("А4 картинки новых постов: JPEG 1024×1280, обычная развёртка, полная цветность, без EXIF и ICC, файл целый",
       [jpeg(c["img"]) for c in новые], [(True, "обычная", (1024, 1280), "полная", False, False, True, True)] * 2)
    eq("А5 картинки разные, и это не прежняя", len({fid(СТАРАЯ), fid(НОВАЯ1), fid(НОВАЯ2)}), 3)
    eq("А6 размер в настройке — размер самого файла", [c["size"] for c in новые], [jpeg(c["img"])[2] for c in новые])
    eq("А7 превью для пути по ссылке лежат рядом: 320×400",
       [jpeg(c["img"].replace(".jpg", "_thumb.jpg"))[1:3] for c in новые], [("обычная", (320, 400))] * 2)
    eq("А9 картинки те самые, что прислал владелец: первая — «В погоне за Dom Pérignon», вторая — «Доставка алкоголя по Дубаю»",
       [hashlib.md5(open(os.path.join(ROOT, n), "rb").read()).hexdigest() for n in (НОВАЯ1, НОВАЯ2)],
       ["ee267c0c4f8923545c24ab708f94c6b7", "063fda5c546484cd47f46537bff67851"])
    try:
        from PIL import Image
        def целая(имя):
            im = Image.open(os.path.join(ROOT, имя)); im.load(); return im.size
        eq("А8 картинки расшифровываются до последней точки", [целая(НОВАЯ1), целая(НОВАЯ2)], [(1024, 1280)] * 2)
    except ImportError:
        if not ТИХО[0]: print("  --   А8 пропущен: нет Pillow, полную расшифровку картинок проверить нечем")

    if not ТИХО[0]: print("── Б. Своему: набрал имя бота — три карточки ──")
    база("promo_b"); бот = Бот()
    к, kw = await набрал(бот, 77, "Marina JBR")
    к = к or []
    eq("Б1 три карточки: прежний пост и два новых", ключи(к), ["post_ru_marina-jbr", "post_ny1_marina-jbr", "post_ny2_marina-jbr"])
    eq("Б2 прежний пост не тронут: его текст и его картинка",
       [(c.get("caption"), c.get("photo_file_id")) for c in к[:1]], [(promo.POST_TEXT["ru"], fid(СТАРАЯ))])
    eq("Б3 у обоих новых — текст владельца", [c.get("caption") for c in к[1:]], [ТЕКСТ, ТЕКСТ])
    eq("Б4 у каждого нового — своя картинка", [c.get("photo_file_id") for c in к[1:]], [fid(НОВАЯ1), fid(НОВАЯ2)])
    eq("Б5 под каждой одна кнопка — в магазин с меткой площадки",
       [c.get("reply_markup", {}).get("inline_keyboard") for c in к],
       [[[{"text": КНОПКА, "url": "https://t.me/ShopBot?start=post_marina-jbr"}]]] * 3)
    eq("Б6 все три — фото, текст с разметкой HTML", [(c.get("type"), c.get("parse_mode")) for c in к], [("photo", "HTML")] * 3)
    eq("Б7 ответ личный и не кэшируется: метка меняется от запроса к запросу", (kw.get("cache_time"), kw.get("is_personal")), (0, True))
    eq("Б8 картинки ушли в телеграм через своего, служебные сообщения убраны",
       (бот.загрузки, бот.убрано), ([(77, fid(СТАРАЯ)), (77, fid(НОВАЯ1)), (77, fid(НОВАЯ2))], 3))
    к2, _ = await набрал(бот, 77, "")
    eq("Б9 второй раз ничего не грузится: id картинок лежат в базе",
       (len(бот.загрузки), [c.get("photo_file_id") for c in к2 or []]), (3, [fid(СТАРАЯ), fid(НОВАЯ1), fid(НОВАЯ2)]))
    eq("Б10 без слов после имени бота — общая метка", ключи(к2), ["post_ru_all", "post_ny1_all", "post_ny2_all"])
    к3, _ = await набрал(бот, 77, "я" * 40)
    eq("Б11 id карточек разные и влезают в 64 байта даже с длинной русской меткой",
       (len(set(ключи(к3))), [len(i.encode()) <= 64 for i in ключи(к3)]), (3, [True] * 3))
    к4, kw4 = await набрал(бот, 5, "marina")
    eq("Б12 постороннему — ни одной карточки", (к4, len(бот.загрузки)), ([], 3))
    к5, _ = await набрал(бот, 78, "marina")
    eq("Б13 тому, кому разрешено постить, — те же три", ключи(к5), ["post_ru_marina", "post_ny1_marina", "post_ny2_marina"])

    if not ТИХО[0]: print("── В. Загрузить картинку не вышло — карточки по ссылке ──")
    база("promo_v"); бот = Бот(молчат=(76, 77, 78))
    к, _ = await набрал(бот, 77, "marina")
    к = к or []
    eq("В1 те же три карточки, картинка по ссылке на свой файл",
       [(c["id"], c.get("photo_url")) for c in к],
       [("post_ru_marina", "https://shop.test/" + СТАРАЯ), ("post_ny1_marina", "https://shop.test/" + НОВАЯ1),
        ("post_ny2_marina", "https://shop.test/" + НОВАЯ2)])
    eq("В2 у новых — свои размеры (портрет) и своё превью",
       [(c.get("photo_width"), c.get("photo_height"), c.get("thumbnail_url")) for c in к[1:]],
       [(1024, 1280, "https://shop.test/promo_post_ny1_thumb.jpg"), (1024, 1280, "https://shop.test/promo_post_ny2_thumb.jpg")])
    eq("В3 у прежнего — как было", [(c.get("photo_width"), c.get("photo_height"), c.get("thumbnail_url")) for c in к[:1]],
       [(1536, 1024, "https://shop.test/promo_post_ru3_thumb.jpg")])
    eq("В4 текст и кнопка те же", [(c.get("caption"), c.get("reply_markup", {}).get("inline_keyboard")) for c in к[1:]],
       [(ТЕКСТ, [[{"text": КНОПКА, "url": "https://t.me/ShopBot?start=post_marina"}]])] * 2)

    if not ТИХО[0]: print("── Г. Карточку выбрали — запись в журнале публикаций ──")
    база("promo_g")
    for rid in ("post_ny2_marina-jbr", "post_ru_all", "post_ny1_all"):
        await выбрал(rid)
    строки = await db.promo_log("post")
    eq("Г1 в журнале: метка, язык и какая карточка ушла", sorted((r.get("tag"), r.get("lang"), r.get("card") or "—") for r in строки),
       [("all", "ru", "ny1"), ("all", "ru", "ru"), ("marina-jbr", "ru", "ny2")])
    eq("Г2 кто опубликовал — как раньше", sorted({(r.get("by"), r.get("by_name"), r.get("by_user"), r.get("inline_id")) for r in строки}),
       [(77, "Тест Тестов", "test", "x")])
    посты, _ = await owner_routes._promo_log([{"via": "post_marina-jbr", "at": "9999-01-01", "aed": 500},
                                               {"via": "post_all", "at": "9999-01-01", "aed": 300}])
    eq("Г3 отчёт «Реклама»: новый пост стоит строкой с меткой и языком RU, человек по метке привязан к нему",
       sorted((p.get("tag"), p.get("lang"), p.get("users"), p.get("aed")) for p in посты if p.get("tag") == "marina-jbr"),
       [("marina-jbr", "ru", 1, 500)])

    if not ТИХО[0]: print("── Д. «Start» в самом боте ──")
    куда = [(КНОПКА, "https://t.me/ShopBot?start=post_direct")]
    база("promo_d"); бот = Бот()
    о = await старт(бот, 5, "Анна")
    eq("Д1 на «Start» бот отвечает постом с турниром: картинка «В погоне за Dom Pérignon», текст владельца, кнопка в магазин",
       (о.get("фото"), о.get("текст"), о.get("разметка"), о.get("кнопки")), (fid(НОВАЯ1), ТЕКСТ, "HTML", куда))
    eq("Д2 ради постороннего в телеграм грузится только эта картинка", [f for _, f in бот.загрузки], [fid(НОВАЯ1)])
    о = await старт(бот, 6, "John")
    eq("Д3 человеку с английским именем — тот же пост; картинка второй раз не грузится",
       (о.get("фото"), о.get("текст"), о.get("кнопки"), len(бот.загрузки)), (fid(НОВАЯ1), ТЕКСТ, куда, 1))
    база("promo_d2"); бот = Бот()
    о = await старт(бот, 77, "Тест")
    eq("Д4 свой нажал «Start» — тот же пост, и картинки всех трёх карточек уже в телеграме",
       (о.get("фото"), о.get("текст"), [f for _, f in бот.загрузки]), (fid(НОВАЯ1), ТЕКСТ, [fid(СТАРАЯ), fid(НОВАЯ1), fid(НОВАЯ2)]))
    база("promo_d3"); бот = Бот(молчат=(76, 77, 78))
    о = await старт(бот, 5, "Анна")
    eq("Д5 загрузить картинку не вышло — «Start» отдаёт её по ссылке", (о.get("фото"), о.get("текст")), ("https://shop.test/" + НОВАЯ1, ТЕКСТ))
    было = promo.START_POST
    try:
        promo.START_POST = "ru"
        база("promo_d4"); бот = Бот()
        о = await старт(бот, 5, "Анна")
        eq("Д6 какой пост на «Start» — одна строка настройки: поставили прежний — уходит прежний",
           (о.get("фото"), о.get("текст"), о.get("кнопки")), (fid(СТАРАЯ), promo.POST_TEXT["ru"], куда))
        promo.START_POST = "нет-такой"
        база("promo_d5"); бот = Бот()
        о = await старт(бот, 5, "Анна")
        eq("Д7 карточки из настройки нет — «Start» не молчит: уходит прежний пост",
           (о.get("фото"), о.get("текст")), (fid(СТАРАЯ), promo.POST_TEXT["ru"]))
    finally:
        promo.START_POST = было

    if not ТИХО[0]: print("── Е. Раздача файлов магазином (путь по ссылке) ──")
    eq("Е1 новые картинки и их превью отдаются",
       [await файл(n) for n in (НОВАЯ1, "promo_post_ny1_thumb.jpg", НОВАЯ2, "promo_post_ny2_thumb.jpg")], [(200, "image/jpeg", True)] * 4)
    eq("Е2 исходники бота наружу не отдаются", [(await файл(n))[0] for n in ("promo_bot.py", "config_promo.py")], [404, 404])

    if not ТИХО[0]: print("── Я. Сеть ──")
    eq("Я1 наружу тест не ходил", НАРУЖУ, [])


# ── нарочные поломки ──────────────────────────────────────────────────────────
def код(mod, имя, было, стало):
    """Подменить кусок настоящего кода функции. → как вернуть"""
    прежняя = getattr(mod, имя)
    src = inspect.getsource(прежняя)
    assert src.count(было) == 1, f"порча «{имя}»: текст для подмены найден {src.count(было)} раз"
    exec(compile(src.replace(было, стало), f"<порча {имя}>", "exec"), mod.__dict__)
    return lambda: setattr(mod, имя, прежняя)


def поле(i, ключ, значение):
    было = promo.POSTS[i][ключ]
    promo.POSTS[i][ключ] = значение
    return lambda: promo.POSTS[i].__setitem__(ключ, было)


def закрыть_файлы():
    было = api_server.PUBLIC_ROOT_FILES
    api_server.PUBLIC_ROOT_FILES = {n for n in было if not n.startswith("promo_post_ny")}
    return lambda: setattr(api_server, "PUBLIC_ROOT_FILES", было)


def настройка(имя, значение):
    было = getattr(promo, имя)
    setattr(promo, имя, значение)
    return lambda: setattr(promo, имя, было)


def без_новых():
    было = promo.POSTS[:]
    del promo.POSTS[2:]
    return lambda: promo.POSTS.__setitem__(slice(None), было)


ПОРЧИ = [
    ("новых постов в выдаче нет", без_новых),
    ("у обоих новых постов одна и та же картинка", lambda: поле(3, "img", НОВАЯ1)),
    ("у нового поста прежняя картинка", lambda: поле(2, "img", СТАРАЯ)),
    ("в тексте не та сумма заказа", lambda: поле(2, "text", ТЕКСТ.replace("от 300 AED", "от 500 AED"))),
    ("в тексте первого нового поста жирный не закрыт — такую подпись телеграм не примет", lambda: поле(2, "text", ТЕКСТ.replace("</b>", ""))),
    ("у второго нового поста текст без жирного", lambda: поле(3, "text", ТЕКСТ.replace("<b>", "").replace("</b>", ""))),
    ("в тексте первого нового поста «бутылку» вместо «бутылочку»", lambda: поле(2, "text", ТЕКСТ.replace("бутылочку", "бутылку"))),
    ("в текст первого нового поста вернулась строка про вино в подарок", lambda: поле(2, "text", С_ПОДАРКОМ)),
    ("в текст второго нового поста вернулся абзац «Вино к ужину…»", lambda: поле(3, "text", С_АБЗАЦЕМ)),
    ("строку про вино в подарок убрали и из прежнего поста",
     lambda: поле(0, "text", promo.POSTS[0]["text"].replace("\n\n🍷🎁 <b>Вино в подарок от 1000 AED заказа</b>", ""))),
    ("у второго нового поста прежний текст", lambda: поле(3, "text", promo.POST_TEXT["ru"])),
    ("размеры новой картинки для пути по ссылке — альбомные, как у прежней", lambda: поле(2, "size", (1536, 1024))),
    ("выдача берёт текст по языку, а не у карточки",
     lambda: код(promo_bot, "on_inline", 'caption=card["text"], parse_mode="HTML",\n                reply_markup=kb))\n        else:',
                 'caption=promo.POST_TEXT[card["lang"]], parse_mode="HTML",\n                reply_markup=kb))\n        else:')),
    ("id карточки собран по языку — у трёх русских он один",
     lambda: код(promo_bot, "on_inline", "rid = f\"post_{card['key']}_{tag}\"", "rid = f\"post_{card['lang']}_{tag}\"")),
    ("путь по ссылке отдаёт всем размеры прежней картинки",
     lambda: код(promo_bot, "on_inline", "photo_width=w, photo_height=h,", "photo_width=1536, photo_height=1024,")),
    ("карточки отдаются любому, кто набрал имя бота",
     lambda: код(promo_bot, "on_inline", "if uid not in set(OWNER_IDS) | set(promo.POSTER_IDS):", "if False:")),
    ("в журнал вместо языка пишется имя карточки",
     lambda: код(promo_bot, "on_chosen", "lang = promo.POST_LANG.get(key, key)", "lang = key")),
    ("в журнал не пишется, какая карточка ушла",
     lambda: код(promo_bot, "on_chosen", '"lang": lang, "card": key,', '"lang": lang,')),
    ("на «Start» по-прежнему уходит прежний пост",
     lambda: код(promo_bot, "cmd_start", 'for k in (promo.START_POST, lang, "ru", "en")', 'for k in (lang, "ru", "en")')),
    ("на «Start» уходит вторая картинка, а не «В погоне за Dom Pérignon»", lambda: настройка("START_POST", "ny2")),
    ("на «Start» у картинки с турниром текст прежнего поста",
     lambda: код(promo_bot, "cmd_start", 'caption=card["text"], parse_mode="HTML",', 'caption=promo.POST_TEXT[card["lang"]], parse_mode="HTML",')),
    ("на «Start» кнопка ведёт с меткой площадки, а не post_direct",
     lambda: код(promo_bot, "cmd_start", "?start=post_direct", "?start=post_all")),
    ("на «Start» своему заранее грузится только прежняя картинка",
     lambda: код(promo_bot, "cmd_start", "for card in promo.POSTS:", "for card in promo.POSTS[:1]:")),
    ("магазин не отдаёт новые картинки по ссылке", закрыть_файлы),
]


async def всё():
    await прогон()
    пунктов = ВСЕГО[0]
    if FAIL:
        return пунктов, 0
    print("── К. Нарочные поломки ──")
    ТИХО[0] = True
    пойманы = 0
    for имя, порча in ПОРЧИ:
        del FAIL[:]
        вернуть = порча()
        try:
            await прогон()
            упало, обрыв = list(FAIL), None
        except Exception as e:                                       # обрыв — не поимка
            упало, обрыв = [], f"{type(e).__name__}: {e}"
        finally:
            вернуть()
        ок = bool(упало) and not обрыв
        пойманы += ок
        print(("  ok  " if ок else "  FAIL") + f" порча «{имя}»: " +
              (f"оборвала тест — {обрыв}" if обрыв else f"провалено пунктов {len(упало)}" + (f" ({упало[0].split()[0]}…)" if упало else "")))
    del FAIL[:]
    if пойманы != len(ПОРЧИ):
        FAIL.append("не все порчи пойманы")
    ТИХО[0] = False
    await прогон()                                                    # после порч код снова цел
    return пунктов, пойманы


пунктов, пойманы = asyncio.run(всё())
print()
if FAIL:
    print(f"ПРОВАЛЕНО — {len(FAIL)}: " + "; ".join(FAIL)); sys.exit(1)
print(f"ВСЁ СОШЛОСЬ — пунктов {пунктов}, порч {пойманы} из {len(ПОРЧИ)}, все пойманы")
