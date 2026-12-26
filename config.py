import os
from dotenv import load_dotenv
load_dotenv()

BOT_TOKEN = os.getenv("SUPPORT_BOT_TOKEN", "")

ADMIN_IDS = {
    int(x.strip())
    for x in os.getenv("AMBAR_ADMIN_IDS", "").split(",")
    if x.strip().isdigit()
}

# Telegram IDs allowed to access the owner dashboard (/api/owner/*).
# Separate from ADMIN_IDS — admins may have support/mod powers without
# owning the business.
OWNER_IDS = {
    int(x.strip())
    for x in os.getenv("AMBAR_OWNER_IDS", "").split(",")
    if x.strip().isdigit()
}

# Managers get the same /api/owner/* access as owners but cannot mutate the
# managers list themselves (owner-only). All IDs come from env var
# AMBAR_MANAGER_IDS (comma-separated).
MANAGER_IDS = {
    int(x.strip())
    for x in os.getenv("AMBAR_MANAGER_IDS", "").split(",")
    if x.strip().isdigit()
}

# ── Привилегированные клиенты ───────────────────────────────────────────────
# Раньше эти telegram-id лежали числами в api_server.py и operator_bot.py, а
# репозиторий публичный. Теперь только .env (AMBAR_FOUNDER_ID,
# AMBAR_PREMIUM_IDS, AMBAR_WORLDWIDE_IDS, AMBAR_TEST_IDS). Порядок в списках
# ВАЖЕН: номер карточки — это место в списке (N° 01 / 10 и т.д.).
def _id_list(env_name: str) -> list[int]:
    return [int(x.strip()) for x in os.getenv(env_name, "").split(",") if x.strip().isdigit()]


FOUNDER_ID = int(os.getenv("AMBAR_FOUNDER_ID", "0") or 0)
PREMIUM_IDS = _id_list("AMBAR_PREMIUM_IDS")        # ÉLITE, до 10 карточек
WORLDWIDE_IDS = _id_list("AMBAR_WORLDWIDE_IDS")    # WORLDWIDE, до 100 карточек
TEST_ACCOUNT_IDS = set(_id_list("AMBAR_TEST_IDS"))  # заказы этих в статистику не идут

# ── Тест-режим владельца (14 сен 2026) ──────────────────────────────────────
# Заказ с меткой test: True живёт в базе как обычный, но уходит только тест-
# аккаунтам и не считается ни в деньгах, ни на складе, ни в статистике: все
# выборки в db.py по умолчанию его не видят. Так владелец проверяет приложение
# насквозь — клиент → оператор → водитель → доставка, — не отвлекая операторов.
# Списки — в .env; пустой список = владельцы (AMBAR_OWNER_IDS).
#   AMBAR_TEST_ORDER_IDS     — у кого в клиентском приложении флажок «Тестовый заказ»
#   AMBAR_TEST_OPERATOR_IDS  — кто входит в панель оператора как тест-оператор
#   AMBAR_TEST_DRIVER_IDS    — кто входит в приложение водителя как тест-водитель
#   AMBAR_TEST_DRIVER_NAME   — имя тест-водителя в учёте (по умолчанию «Тест-водитель»)
# Аккаунт, который есть и в боевом списке, и в тестовом, остаётся боевым:
# тест-роль никогда не отбирает настоящую работу.
TEST_ORDER_IDS = set(_id_list("AMBAR_TEST_ORDER_IDS")) or set(OWNER_IDS)
TEST_OPERATOR_IDS = set(_id_list("AMBAR_TEST_OPERATOR_IDS")) or set(OWNER_IDS)
# Тест-водитель с 15 сен 2026 привязывается ссылкой через базу (drivers,
# test: true), как и настоящие. Список в .env остался запасным путём: строки
# нет — владельцы; строка есть, но пустая — никого (владелец снят с него).
TEST_DRIVER_IDS = (set(_id_list("AMBAR_TEST_DRIVER_IDS")) if os.getenv("AMBAR_TEST_DRIVER_IDS") is not None
                   else set(OWNER_IDS))
TEST_DRIVER_NAME = (os.getenv("AMBAR_TEST_DRIVER_NAME") or "Тест-водитель").strip() or "Тест-водитель"
TEST_PERSON = "Тест"        # «кто за планшетом» у тест-оператора

# ── Карточка заказа виджетом (13 ноя 2026) ──────────────────────────────────
# Кому в клиентском боте карточка заказа и приветствие приходят HTML-виджетом
# (widget_card.py), а не текстом. Владелец: «пока что примени это только к
# моему аккаунту» — строки в .env нет → тест-заказчики (AMBAR_TEST_ORDER_IDS,
# то есть его аккаунты); AMBAR_WIDGET_IDS=* — всем клиентам.
WIDGET_ALL = os.getenv("AMBAR_WIDGET_IDS", "").strip() == "*"
WIDGET_IDS = set(_id_list("AMBAR_WIDGET_IDS")) or set(TEST_ORDER_IDS)

# ── Игра в профиле клиентского приложения (20 дек 2026) ─────────────────────
# У кого внизу профиля кнопка «Игра» (Delivery Run). Владелец: «сделай так чтобы
# я в своем профиле клиентского бота ambar мог играть в мини игру» — строки в
# .env нет → тест-заказчики (AMBAR_TEST_ORDER_IDS, то есть его аккаунты);
# AMBAR_GAME_IDS=* — всем клиентам. Сверх списка — кому включена «Эмуляция»
# (crypto_emu_allowed клиента, api_server.handle_me).
GAME_ALL = os.getenv("AMBAR_GAME_IDS", "").strip() == "*"
GAME_IDS = set(_id_list("AMBAR_GAME_IDS")) or set(TEST_ORDER_IDS)

# ── Турнир Delivery Run: допуск без заказа (26 дек 2026) ────────────────────
# Кому зачётные заезды открыты без заказа от 300 AED. Владелец: «сделай так чтоб
# мой аккаунт тоже в турнире мог учавствовать» и «я заказ на 300 дирхам не делал
# а все равно хочу» — строки в .env нет → тест-заказчики (AMBAR_TEST_ORDER_IDS,
# то есть его аккаунты). Права на приз такой допуск не даёт: оно — только за
# доставленным и оплаченным заказом (dr_ambar_auth.has_fulfilled_order).
DR_FREE_IDS = set(_id_list("AMBAR_DR_FREE_IDS")) or set(TEST_ORDER_IDS)

# Token for @ambar_manage_bot — the bot that launches the owner miniapp.
# Separate from the customer BOT_TOKEN because initData is HMAC'd per-bot:
# a miniapp launched from @ambar_manage_bot produces initData signed with
# THIS token, which is what validate_owner_init_data() checks.
OWNER_BOT_TOKEN = os.getenv("AMBAR_OWNER_BOT_TOKEN", "")

AUTO_REPLIES = {
    "price": "💰 Pricing: https://example.com/pricing",
    "help": "🆘 Please describe your issue, a human will reply shortly.",
    "hello": "👋 Hi! Send us your question anytime."
}

# ── Crypto payments: USDT (TRC-20) on TRON ────────────────────────────────────
# Watch-only by design: the server only READS the chain to credit the matching
# order. No private keys ever live here — funds land directly in the merchant
# wallet at TRON_RECEIVE_ADDRESS. "Real mode" turns on only when BOTH the
# receive address and a TronGrid key are present; until then /api/crypto/*
# reports unavailable and the frontend keeps using its client-side demo.
def _getenv_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "").strip() or default)
    except (TypeError, ValueError):
        return default

def _getenv_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, "").strip() or default)
    except (TypeError, ValueError):
        return default

TRON_RECEIVE_ADDRESS = os.getenv("AMBAR_TRON_RECEIVE_ADDRESS", "").strip()
# Прежние кошельки приёма. Новые счета выставляются только на TRON_RECEIVE_ADDRESS,
# но старые деньги никуда не делись: их баланс и переводы показываются в
# «Финансах» как «Старый кошелёк», а сверка и выгрузка берут переводы отовсюду.
# Список дополняется сам адресами из уже выставленных счетов (см. wallet_routes).
TRON_OLD_ADDRESSES = [a.strip() for a in os.getenv("AMBAR_TRON_OLD_ADDRESSES", "").split(",")
                      if a.strip() and a.strip() != TRON_RECEIVE_ADDRESS]
TRONGRID_API_KEY     = os.getenv("TRONGRID_API_KEY", "").strip()
TRONGRID_BASE_URL    = os.getenv("TRONGRID_BASE_URL", "https://api.trongrid.io").rstrip("/")
# USDT TRC-20 contract. Mainnet default; override for Nile/Shasta testnet.
USDT_TRC20_CONTRACT  = os.getenv("AMBAR_USDT_CONTRACT", "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t").strip()

# How many USDT per 1 AED. AED is USD-pegged, so ≈ 1/3.6725. Server-authoritative
# price — the client's number is never trusted for crediting.
CRYPTO_USDT_PER_AED  = _getenv_float("AMBAR_CRYPTO_USDT_PER_AED", 1.0 / 3.6725)
# Surcharge on crypto orders to cover network + conversion fees. The customer pays
# goods_total × (1 + CRYPTO_FEE_PCT/100), converted to USDT. The order's AED total
# stays the goods value — this is purely the payment-method fee.
CRYPTO_FEE_PCT       = _getenv_float("AMBAR_CRYPTO_FEE_PCT", 10.0)  # legacy; superseded by the fixed rate below
# Fixed merchant rate: AED per 1 USDT. The crypto total = goods_AED ÷ this rate.
# The rate already bakes in the network/conversion margin, so there is NO separate
# % fee. 3.50 vs the ~3.6725 USD peg ≈ a 4.9% margin. Single formula for every tx.
CRYPTO_AED_PER_USDT  = _getenv_float("AMBAR_CRYPTO_AED_PER_USDT", 3.50)
# Admin/owner TEST override (USDT). When > 0, accounts in the admin/owner/founder
# set are charged this tiny fixed amount instead of the real order total — so the
# whole on-chain pay → detect → confirm flow can be tested for cents. Real
# customers are NEVER affected (allowlist-gated). Leave unset (0) in production.
CRYPTO_TEST_USDT     = _getenv_float("AMBAR_CRYPTO_TEST_USDT", 0.0)
# Required confirmations before crediting. TronGrid's only_confirmed already
# returns irreversible (solidified) transfers; this is a display/extra guard.
CRYPTO_REQUIRED_CONF = _getenv_int("AMBAR_CRYPTO_REQUIRED_CONF", 19)
CRYPTO_TTL_MIN       = _getenv_int("AMBAR_CRYPTO_TTL_MIN", 15)
# Step used to nudge each open invoice to a unique total so one incoming
# transfer maps to exactly one order (e.g. 70.80 vs 70.81).
CRYPTO_AMOUNT_STEP   = _getenv_float("AMBAR_CRYPTO_AMOUNT_STEP", 0.01)
# How often the background watcher polls TronGrid for incoming transfers.
CRYPTO_WATCH_INTERVAL_SEC = _getenv_int("AMBAR_CRYPTO_WATCH_SEC", 12)
# Safety switch: when on, the watcher detects + confirms invoices and logs what
# it WOULD do, but never promotes to a real order or sends any message. Lets us
# smoke-test the live chain path without notifying customers/operators.
CRYPTO_WATCH_DRYRUN  = os.getenv("AMBAR_CRYPTO_WATCH_DRYRUN", "").strip().lower() in ("1", "true", "yes", "on")

CRYPTO_REAL_MODE = bool(TRON_RECEIVE_ADDRESS and TRONGRID_API_KEY)