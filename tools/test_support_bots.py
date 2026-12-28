"""Поддержка в телеграме: бот поддержки и основной бот пишут в ту же переписку,
что и приложение (пакет «AMBAR • Поддержка», 27 дек 2026).

Настоящие обработчики support_bot и bot на базе в памяти; сообщения телеграма —
подставные объекты, наружу ничего не уходит.

  А. клиент пишет в бот поддержки: запись в переписке, «получили» один раз на
     вопрос и на языке клиента, операторам — карточка без номера телеграма;
  Б. оператор отвечает реплаем: клиенту пишет «поддержка» (свой текст бота, а не
     пересылка сообщения оператора), ответ лежит в переписке с именем оператора;
     файл уходит копией; не дошло — оператор узнаёт сразу;
  В. правки: клиент исправил письмо, оператор исправил ответ — меняется та же
     реплика и её копия, новых обращений не появляется;
  Г. переписка из приложения: ответ из телеграма уходит клиенту в основной бот
     целиком, с кнопкой «Открыть переписку»;
  Д. основной бот: свободный текст — обращение, «получили» один раз, своя
     карточка приглашения обращением не становится, правка не плодит писем;
  Е. порчи.

    python3 tools/test_support_bots.py [--без-порч]
"""
import asyncio, inspect, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace as NS
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import dotenv                                                      # noqa: E402
dotenv.load_dotenv = lambda *a, **k: False
for _k in ("OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN", "PROMO_BOT_TOKEN",
           "AMBAR_OPERATOR_IDS", "AMBAR_SENIOR_STAR_IDS", "OPERATOR_BOT_USERNAME", "SUPPORT_BOT_USERNAME"):
    os.environ.pop(_k, None)
os.environ.update(MONGO_URI="", AMBAR_OWNER_IDS="1", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test",
                  OPERATOR_IDS="501,502", AMBAR_ADMIN_IDS="501,502", BOT_USERNAME="ambar_bot",
                  WEBAPP_URL="https://example.test/")
import logging                                                     # noqa: E402
logging.disable(logging.CRITICAL)
from mongomock_motor import AsyncMongoMockClient                   # noqa: E402
import db, owner_routes                                            # noqa: E402
import support_core as sc, support_tg as stg, support_inbox        # noqa: E402
import support_bot as SB                                           # noqa: E402
import bot as MB                                                   # noqa: E402

FAIL, ВСЕГО, ТИХО = [], [0], [False]
ГЛАВНЫЙ, ПОДДЕРЖКА = "111:test", "222:test"
ТИМ, ЛЕЯ, МАРК = 700003, 700002, 700001                    # выдуманные клиенты
ТГ, ОТВЕТЫ, КАРТОЧКИ, ПЕРЕСЛАНО, КОПИИ, ВЛАДЕЛЬЦАМ, СБОЙ = [], [], [], [], [], [], set()
СЧЁТ = [5000]


def eq(name, got, want):
    ok = got == want
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ok else "  FAIL") + f" {name}: {got!r}" + ("" if ok else f" ≠ {want!r}"))
    if not ok: FAIL.append(name)


def раздел(t):
    if not ТИХО[0]: print(t)


def _номер():
    СЧЁТ[0] += 1
    return СЧЁТ[0]


async def _tg(token, method, payload=None, photo=None):
    p = payload or {}
    ТГ.append({"token": token, "method": method, "chat": int(p.get("chat_id") or 0),
               "text": p.get("text") or p.get("caption") or "", "kb": p.get("reply_markup"),
               "mid": p.get("message_id")})
    if token in СБОЙ:
        return {}
    return {"ok": True, "result": {"message_id": _номер(), "username": "ambar_bot"}}


async def _inbox_tg(token, method, payload):
    return await _tg(token, method, payload)


async def _notify_owners(key, text, **kw):
    ВЛАДЕЛЬЦАМ.append((key, text))
    return []


def человек(uid, имя, ник=None, язык="ru"):
    return NS(id=uid, first_name=имя, last_name=None, username=ник, language_code=язык)


ОПЕР = человек(501, "Ирма", "irma_op")
ОПЕР2 = человек(502, "Глеб")
БОТ = NS(id=42)


class Письмо:
    """Сообщение телеграма — ровно то, что читают обработчики."""
    def __init__(self, mid, от, text=None, *, на=None, document=None, via_bot=None, caption=None):
        self.message_id, self.from_user, self.text, self.caption = mid, от, text, caption
        self.reply_to_message, self.document, self.via_bot = на, document, via_bot
        self.photo = self.voice = self.video = self.sticker = self.audio = self.video_note = None

    async def reply_text(self, text, **kw):
        ОТВЕТЫ.append((self.from_user.id, text, kw.get("reply_markup") is not None))
        return NS(message_id=_номер())

    async def forward(self, chat_id):
        m = NS(message_id=_номер())
        ПЕРЕСЛАНО.append((chat_id, self.message_id, m.message_id))
        return m

    async def copy(self, chat_id):
        m = NS(message_id=_номер())
        КОПИИ.append((chat_id, self.message_id))
        return m

    async def delete(self):
        return True


class _Бот:
    id = 42

    async def send_message(self, chat_id, text, **kw):
        m = NS(message_id=_номер())
        КАРТОЧКИ.append((chat_id, text, m.message_id))
        return m


КТХ = NS(bot=_Бот(), user_data={})
_UPD = [0]


def апд(msg=None, edited=None):
    _UPD[0] += 1
    m = msg or edited
    return NS(update_id=_UPD[0], message=msg, edited_message=edited, effective_user=m.from_user if m else None)


async def мир():
    db._db = AsyncMongoMockClient()["ambar_support_bots"]
    for x in (ТГ, ОТВЕТЫ, КАРТОЧКИ, ПЕРЕСЛАНО, КОПИИ, ВЛАДЕЛЬЦАМ):
        x.clear()
    СБОЙ.clear(); SB.MESSAGE_MAP.clear(); SB._SEEN_UPDATES.clear(); stg._NAMES.clear()
    stg.call = _tg
    support_inbox._tg = _inbox_tg
    owner_routes.notify_owners = _notify_owners

    async def _молча(*a, **k):
        return None
    SB._notify_user = _молча
    await sc.ensure_indexes()
    await db.upsert_user(ТИМ, first_name="Тим", username="tim_test")
    await db.upsert_user(ЛЕЯ, first_name="Лея")
    await db.upsert_user(МАРК, first_name="Марк", username="mark_test")


async def переписка(key):
    d = await sc.thread_doc(key)
    return sc.messages_of(d), sc.state_of(d, key)


async def сценарий():
    await мир()
    тим = человек(ТИМ, "Тим", "tim_test")
    лея = человек(ЛЕЯ, "Лея", None, "en")
    К = f"{ТИМ}_general"

    раздел("── А. Клиент пишет в бот поддержки ──────────────────────────────────────")
    await SB.handle_user_message(апд(Письмо(10, тим, "Здравствуйте, можно оплатить картой?")), КТХ)
    msgs, st = await переписка(К)
    eq("письмо записано в переписку клиента, канал — бот, вопрос ждёт ответа",
       ([(m["role"], m["text"]) for m in msgs], st["channel"], bool(st["waiting_since"]), st["status"]),
       ([("user", "Здравствуйте, можно оплатить картой?")], "bot", True, "new"))
    eq("клиенту — «получили», по-русски", ОТВЕТЫ, [(ТИМ, "Получили сообщение. Ответим здесь.", False)])
    eq("операторам — карточка и само письмо, обоим", (sorted(c[0] for c in КАРТОЧКИ), sorted(p[0] for p in ПЕРЕСЛАНО)),
       ([501, 502], [501, 502]))
    eq("в карточке имя и ник, номера телеграма нет",
       [("Тим" in c[1], "@tim_test" in c[1], str(ТИМ) in c[1], "ID" in c[1]) for c in КАРТОЧКИ],
       [(True, True, False, False)] * 2)
    await SB.handle_user_message(апд(Письмо(11, тим, "Ау?")), КТХ)
    eq("второе письмо подряд — без второго «получили», но операторам пересылается",
       (len(ОТВЕТЫ), len(ПЕРЕСЛАНО), len((await переписка(К))[0])), (1, 4, 2))
    await SB.handle_user_message(апд(Письмо(12, лея, "Hi, do you deliver to Marina?")), КТХ)
    eq("клиенту с английским телефоном — по-английски", ОТВЕТЫ[-1], (ЛЕЯ, "We got your message. We’ll reply here.", False))
    одно = апд(Письмо(13, тим, "повтор апдейта"))
    await SB.handle_user_message(одно, КТХ); await SB.handle_user_message(одно, КТХ)
    eq("один и тот же апдейт дважды не записывается", len((await переписка(К))[0]), 3)
    await SB.handle_user_message(апд(Письмо(14, ОПЕР, "оператор пишет боту без реплая")), КТХ)
    eq("письмо оператора без реплая обращением не становится", await sc.thread_doc("501_general"), None)

    раздел("── Б. Оператор отвечает реплаем ─────────────────────────────────────────")
    ТГ.clear()
    письмо_оп = NS(message_id=ПЕРЕСЛАНО[0][2], from_user=NS(id=ТИМ))      # пересланное письмо в чате оператора
    await SB.handle_admin_reply(апд(Письмо(100, ОПЕР, "Да, картой можно", на=письмо_оп)), КТХ)
    msgs, st = await переписка(К)
    о = msgs[-1]
    eq("ответ лежит в переписке с именем оператора, обращение ведёт он",
       (о["role"], о["text"], о.get("by"), st["status"], st["waiting_since"], (st["assignee"] or {}).get("name")),
       ("operator", "Да, картой можно", "@irma_op", "waiting_customer", None, "@irma_op"))
    eq("клиенту пишет бот поддержки своим сообщением: текст ответа, без имени и ника оператора",
       ([(t["token"], t["chat"], t["text"]) for t in ТГ], КОПИИ), ([(ПОДДЕРЖКА, ТИМ, "💬 Да, картой можно")], []))
    eq("исход отправки записан у ответа", ((о.get("tg") or {}).get("state"), (о.get("tg") or {}).get("channel"),
                                           bool((о.get("tg") or {}).get("mid"))), ("accepted", "bot", True))
    eq("владельцам — «оператор ответил», без номера клиента",
       [(k, "Тим" in x, str(ТИМ) in x) for k, x in ВЛАДЕЛЬЦАМ], [("support.replied", True, False)])
    карточка = NS(message_id=next(c[2] for c in КАРТОЧКИ if c[0] == 501), from_user=NS(id=42))
    await SB.handle_admin_reply(апд(Письмо(101, ОПЕР, "Курьер примет карту", на=карточка)), КТХ)
    eq("ответ на карточку клиента доходит так же", (ТГ or [{}])[-1].get("text"), "💬 Курьер примет карту")
    await SB.handle_admin_reply(апд(Письмо(102, ОПЕР, None, на=письмо_оп, document=NS(file_id="f"), caption="Меню")), КТХ)
    msgs, st = await переписка(К)
    eq("файл уходит клиенту копией, в переписке — отметка о нём",
       (КОПИИ, msgs[-1]["role"], (msgs[-1].get("tg") or {}).get("state")), ([(ТИМ, 102)], "operator", "accepted"))
    СБОЙ.add(ПОДДЕРЖКА); было = len(ОТВЕТЫ)
    await SB.handle_admin_reply(апд(Письмо(103, ОПЕР, "Не дойдёт", на=письмо_оп)), КТХ)
    msgs, st = await переписка(К)
    eq("телеграм не принял — ответ сохранён, помечен, оператор узнал сразу",
       (msgs[-1]["text"], (msgs[-1].get("tg") or {}).get("state"), bool(st.get("tg_issue")),
        [x[1][:24] for x in ОТВЕТЫ[было:]]), ("Не дойдёт", "failed", True, ["⚠️ Клиенту не доставлено"]))
    СБОЙ.clear()
    чужое = NS(message_id=77777, from_user=NS(id=42))
    было = len(ОТВЕТЫ)
    await SB.handle_admin_reply(апд(Письмо(104, ОПЕР, "Кому это?", на=чужое)), КТХ)
    eq("ответ на сообщение без связи с клиентом — оператору сказано, что он не ушёл",
       ["Не понял, кому этот ответ" in x[1] for x in ОТВЕТЫ[было:]], [True])
    eq("ответ клиента реплаем в ветку оператора не попадает",
       await SB.handle_admin_reply(апд(Письмо(15, тим, "спасибо", на=NS(message_id=1, from_user=NS(id=42)))), КТХ), None)

    раздел("── В. Правки в телеграме ────────────────────────────────────────────────")
    ТГ.clear(); было = len((await переписка(К))[0]); карт = len(КАРТОЧКИ)
    await SB.handle_user_message(апд(edited=Письмо(10, тим, "Здравствуйте, можно оплатить картой Visa?")), КТХ)
    msgs, st = await переписка(К)
    eq("клиент исправил письмо — та же реплика, версия 2, нового сообщения и «получили» нет",
       (msgs[0]["text"], msgs[0]["version"], len(msgs), len(ОТВЕТЫ)),
       ("Здравствуйте, можно оплатить картой Visa?", 2, было, len(ОТВЕТЫ)))
    eq("операторам — новая версия", ["изменил сообщение" in c[1] and "Visa" in c[1] for c in КАРТОЧКИ[карт:]], [True, True])
    await SB.handle_user_message(апд(edited=Письмо(999, тим, "правка неизвестного")), КТХ)
    eq("правка неизвестного письма ничего не создаёт", len((await переписка(К))[0]), было)
    await SB.handle_admin_reply(апд(edited=Письмо(100, ОПЕР, "Да, картой и наличными", на=письмо_оп)), КТХ)
    msgs, st = await переписка(К)
    о = next(m for m in msgs if (m.get("tgm") or {}).get("mid") == 100)
    eq("оператор исправил ответ в телеграме — та же реплика, версия 2",
       (о["text"], о["version"], len(msgs)), ("Да, картой и наличными", 2, было))
    правки = [t for t in ТГ if t["method"] == "editMessageText"]
    eq("и копия у клиента исправлена, а не послана заново",
       ([(t["token"], t["chat"], t["text"], t["mid"] == о["tg"]["mid"]) for t in правки],
        [t for t in ТГ if t["method"] == "sendMessage" and t["chat"] == ТИМ]),
       ([(ПОДДЕРЖКА, ТИМ, "💬 Да, картой и наличными", True)], []))
    hist = await sc.history(К, о["id"])
    eq("прежняя версия осталась в истории", [v["text"] for v in hist], ["Да, картой можно", "Да, картой и наличными"])
    await SB.handle_admin_reply(апд(edited=Письмо(100, ОПЕР2, "чужая правка", на=письмо_оп)), КТХ)
    eq("чужой ответ другой оператор не меняет", (await переписка(К))[0][msgs.index(о)]["text"], "Да, картой и наличными")

    раздел("── Г. Переписка из приложения, ответ из телеграма ───────────────────────")
    ЗАК = f"{МАРК}_AMB-7001"
    await sc.append(ЗАК, {"role": "user", "type": "text", "text": "Привезли не то"}, channel="app", lang="ru")
    await db.save_support_map_entry("8801", {"user_id": МАРК, "conv_key": ЗАК, "order_id": "AMB-7001"})
    ТГ.clear()
    await SB.handle_admin_reply(апд(Письмо(110, ОПЕР, "Сейчас заменим", на=NS(message_id=8801, from_user=NS(id=42)))), КТХ)
    копия = [t for t in ТГ if t["chat"] == МАРК]
    eq("клиенту из приложения ответ уходит в основной бот целиком, а не «откройте приложение»",
       [(t["token"], "Сейчас заменим" in t["text"], "Поддержка AMBAR · #AMB-7001" in t["text"], "irma" in t["text"])
        for t in копия], [(ГЛАВНЫЙ, True, True, False)])
    кн = ((копия or [{}])[0].get("kb") or {}).get("inline_keyboard", [[{}]])[0][0]
    eq("под ним кнопка «Открыть переписку» — без номера клиента в ссылке",
       (кн.get("text"), str(кн.get("url", "")).startswith("https://t.me/ambar_bot?startapp=sup_"), str(МАРК) in str(кн.get("url"))),
       ("Открыть переписку", True, False))

    раздел("── Д. Основной бот ──────────────────────────────────────────────────────")
    ТГ.clear(); ОТВЕТЫ.clear()
    Л = f"{ЛЕЯ}_general"
    до = len((await переписка(Л))[0])
    await MB.fallback(апд(Письмо(20, лея, "Do you have rosé?")), КТХ)
    msgs, st = await переписка(Л)
    eq("свободный текст в основной бот — обращение; ответ пойдёт в основной бот",
       (len(msgs) - до, msgs[-1]["text"], st["channel"]), (1, "Do you have rosé?", "mainbot"))
    eq("операторам — письмо без номера клиента", [(t["chat"], "Лея" in t["text"], str(ЛЕЯ) in t["text"]) for t in ТГ],
       [(501, True, False), (502, True, False)])
    eq("клиент ждал ответа в боте поддержки, а теперь пишет сюда — «получили: ответим здесь» и кнопка приложения",
       [(u, x.split("\n")[0], kb) for u, x, kb in ОТВЕТЫ], [(ЛЕЯ, "We got your message. We’ll reply here.", True)])
    await MB.fallback(апд(Письмо(21, лея, "Great, and champagne?")), КТХ)
    eq("второе письмо подряд — без повтора", len(ОТВЕТЫ), 1)
    await sc.append(Л, {"role": "operator", "type": "text", "text": "Yes"}, author="o:x", claim={"id": "x", "name": "X"})
    await MB.fallback(апд(Письмо(22, лея, "Hello?")), КТХ)
    eq("после ответа новый вопрос — снова «получили»", len(ОТВЕТЫ), 2)
    было = len((await переписка(Л))[0]); тг = len(ТГ)
    await MB.fallback(апд(Письмо(23, лея, "Приглашаю в AMBAR", via_bot=NS(id=42))), КТХ)
    eq("своя карточка приглашения обращением не становится и операторам не уходит",
       (len((await переписка(Л))[0]), len(ТГ), len(ОТВЕТЫ)), (было, тг, 2))
    await MB.fallback(апд(edited=Письмо(21, лея, "Great, and champagne brut?")), КТХ)
    msgs, _ = await переписка(Л)
    eq("правка письма в основном боте — та же реплика, версия 2, операторам новая версия",
       (len(msgs), next(m for m in msgs if (m.get("tgm") or {}).get("mid") == 21)["version"],
        ["изменил сообщение" in t["text"] for t in ТГ[тг:]]), (было, 2, [True, True]))
    await MB.on_media(апд(Письмо(24, лея, None, document=NS(file_id="f"), caption="чек")), КТХ)
    msgs, _ = await переписка(Л)
    eq("файл в основной бот — тоже обращение", (len(msgs), msgs[-1]["text"]), (было + 1, "чек"))

    раздел("── Номер телеграма ──────────────────────────────────────────────────────")
    номера = [str(x) for x in (ТИМ, ЛЕЯ, МАРК)]
    всё = [c[1] for c in КАРТОЧКИ] + [x[1] for x in ОТВЕТЫ] + [x for _, x in ВЛАДЕЛЬЦАМ]
    eq("за прогон номера клиента нет ни в одном сообщении", [x[:50] for x in всё if any(n in x for n in номера)], [])


# ── Е. Порчи ─────────────────────────────────────────────────────────────────
def _подмена(mod, имя, a, b):
    src = inspect.getsource(getattr(mod, имя))
    assert src.count(a) == 1, (имя, a, src.count(a))
    exec(compile(src.replace(a, b), имя + "_mut", "exec"), mod.__dict__)


ПОРЧИ = (
    ("в карточке клиента — номер телеграма", SB, "format_user_info", "f\"Language: {lang}\\n\\n\"", "f\"User ID: {user.id}\\n\\n\""),
    ("«получили» на каждое письмо", SB, "handle_user_message", "    if first:\n", "    if True:\n"),
    ("правка письма клиента становится новым обращением", SB, "handle_user_message", "if update.edited_message is not None:\n        return await _user_edited(update, context)", "msg = update.message or update.edited_message\n    update = __import__('types').SimpleNamespace(update_id=update.update_id, message=msg, edited_message=None, effective_user=update.effective_user)"),
    ("ответ оператора — пересылкой его сообщения", SB, "handle_admin_reply", "if saved and plain:", "if False:"),
    ("ответ оператора без имени в переписке", SB, "handle_admin_reply", "new = {\"role\": \"operator\", \"by\": me[\"name\"],", "new = {\"role\": \"operator\","),
    ("сбой отправки оператору не показан", SB, "handle_admin_reply", "        if not ok:\n", "        if False:\n"),
    ("правка ответа оператора не доходит до клиента", SB, "_admin_edited", "if got[\"version\"] > m[\"version\"] and await support_tg.sync_edit(key, m[\"id\"]) is False:", "if False:"),
    ("своя карточка приглашения — обращение", MB, "_own_card", "return bool(via and via.id == ctx.bot.id)", "return False"),
    ("основной бот: «получили» на каждое письмо", MB, "fallback", "if saved.get(\"first_in_wait\", True):", "if True:"),
    ("основной бот: правка — новое письмо", MB, "_support_edit", "got = await support_inbox.edited(uid, channel=support_inbox.CHANNEL_MAIN,\n                                         tg_mid=msg.message_id, text=body)", "got = (await support_inbox.capture(uid, channel=support_inbox.CHANNEL_MAIN, text=body))[1]"),
    ("в письме операторам — номер телеграма", support_inbox, "notify_operators", "f\"👤 {name}\" + (f\" (@{uname})\" if uname else \"\") + \"\\n\"", "f\"👤 {name} ID: {uid}\\n\""),
)


async def _тихо(f):
    до = len(FAIL); ТИХО[0] = True
    упал = ""
    try:
        try:
            await f()
        except Exception as e:                       # noqa: BLE001 — упавший прогон поимкой не считается
            упал = f"{type(e).__name__}: {e}"[:160]
        return len(FAIL) - до, упал
    finally:
        del FAIL[до:]; ТИХО[0] = False


def в_процессе(i):
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "--порча", str(i)], capture_output=True, text=True,
                       timeout=300, cwd=ROOT)
    for l in r.stdout.splitlines():
        if l.startswith("ПОРЧА "):
            return json.loads(l[6:])
    return 0, (r.stdout + r.stderr)[-300:] or "пусто"


async def main():
    if "--порча" in sys.argv:
        имя, mod, функция, a, b = ПОРЧИ[int(sys.argv[sys.argv.index("--порча") + 1])]
        _подмена(mod, функция, a, b)
        print("ПОРЧА " + json.dumps(await _тихо(сценарий), ensure_ascii=False))
        return 0
    await сценарий()
    if FAIL or "--без-порч" in sys.argv:
        print("── Е. порчи не гонялись" + (": сценарий не прошёл ──" if FAIL else " ──"))
    else:
        раздел("── Е. Порчи ─────────────────────────────────────────────────────────────")
        with ThreadPoolExecutor(6) as ex:
            итоги = list(ex.map(в_процессе, range(len(ПОРЧИ))))
        for (имя, *_), (поймано, упал) in zip(ПОРЧИ, итоги):
            eq(f"пойман ({поймано}{', упал: ' + упал if упал else ''}): {имя}", поймано > 0 and not упал, True)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ: ' + '; '.join(FAIL)} — пунктов {ВСЕГО[0]}")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
