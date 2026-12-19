"""STAR → «Сейф», плитка «Сейф и кошелёк» и «Кошелёк»: остаток крипты — одно число на трёх экранах.

Владелец, 14 дек 2026, с двумя снимками STAR — карточка «Сейфа»: «Крипта 1 999 AED ·
571,21 USDT»; «Кошелёк»: «Остаток по отчёту 7 896 AED», «Остаток по 3,5 за USDT
2 255,89 USDT»: «почему остатки по крипте не сходятся / в сейфе одна цифра в кошельке
другая». На вопрос, показывать ли в «Сейфе» тот же остаток, что в «Кошельке», —
«Да, как в кошельке».

Было: «Сейф» и плитка «Финансов» показывали, что лежит на адресе приёма в сети (биржа
держателя уводит деньги с адреса к себе — на нём остаётся только свежий приход), а
«Кошелёк» с 18 окт 2026 — остаток по отчёту держателя с приходом и расходами после него.

Смысл: остаток крипты считает одна функция страницы (walRest) — её число стоит на
«Кошельке», в карточке «Сейфа» и на плитке; запись книги, которая двигает остаток
(расход криптой, вывод крипты в наличные, забранное из ЧП), видна в «Сейфе» сразу:
страница перечитывает кошелёк мимо полуминутного кэша сервера (walStale).

  • сервер (настоящие ручки кошелька и книги, база в памяти, выдуманная сеть): остаток
    по отчёту = последняя строка отчёта + приход по сети после неё − записи криптой
    после неё; то же число несёт книга месяца; ответ кошелька сервер держит полминуты,
    запись криптой этот кэш сбрасывает (16 дек 2026);
  • STAR (настоящие функции owner/index.html в node): «Кошелёк», карточка «Сейфа» и
    плитка показывают одно число теми же знаками — на ответах сервера, на числах со
    снимков владельца, без отчёта, с прежним адресом, мелочью, минусом, нулём, без сети;
  • после записи в книгу страница сама перечитывает кошелёк — один раз, мимо кэша, без
    петли при сбое, не выдёргивая человека из журнала и разбора отчёта.

    python3 tools/test_safe_wallet_same.py
"""
import asyncio, base64, json, os, re, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""                          # до импорта кода проекта: ни в базу, ни в телеграм
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402
from wallet_report_fixture import ОПЕРАЦИИ, отчёт_xlsx                # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


DUBAI = timezone(timedelta(hours=4))
МС = lambda d: int(d.timestamp() * 1000)
СЕГОДНЯ, МЕС = "2026-10-05", "2026-10"
КУРС = 3.5
НА_АДРЕСЕ, НА_СТАРОМ = 571.21, 10.5            # USDT в сети: как на снимке владельца, и прежний адрес
# Второй, отдельный счёт остатка по отчёту: последняя строка отчёта, приход после неё, записи после неё.
ОТЧЁТ_ОСТАТОК = float(ОПЕРАЦИИ[-1][7])           # «Баланс после» последней строки выдуманного отчёта — 6 553
ПОСЛЕ_USDT = 50.0                               # перевод, которого в отчёте ещё нет
РАСХОД, ВЫВОД, В_ЧП, ИЗ_ЧП = 700, 1000, 500, 300


def остаток(*ушло):
    return round(ОТЧЁТ_ОСТАТОК + ПОСЛЕ_USDT * КУРС - sum(ушло), 2)


def т_целое(v):
    """Дирхамы от сотни — целыми, с пробелом тысяч (как пишет «Кошелёк»)."""
    n = int(round(v))
    return ("−" if n < 0 else "") + f"{abs(n):,}".replace(",", " ")


def т_юсдт(v):
    """USDT: два знака через запятую, без «,00»."""
    ц, др = f"{round(v + 1e-9, 2):.2f}".split(".")
    ц = f"{int(ц):,}".replace(",", " ")
    return ц if др == "00" else f"{ц},{др}"


async def сервер():
    print("── сервер ─────────────────────────────────────────────────────")
    db, fr = await FF._сервер_готовь()
    import owner_auth, tron, wallet_routes as W, wallet_ledger as L, crypto_book as cb, pay_notify
    from aiohttp.test_utils import make_mocked_request
    owner_auth.install_alerter(None)
    fr._biz_day = lambda *a, **k: СЕГОДНЯ
    W.TRON_RECEIVE_ADDRESS = "MAIN"
    СТАРЫЕ = ["OLD"]

    async def _old():
        return list(СТАРЫЕ)
    W.old_addresses = _old
    W._rate = lambda: КУРС
    # сеть: четыре прихода из отчёта и один после него; на адресе — только то, что биржа ещё не увела
    ПЕРЕВОДЫ = [
        {"txid": "a" * 64, "amount": 100.0, "in": True, "ts": МС(datetime(2026, 9, 28, 13, 0, 20, tzinfo=DUBAI)), "peer": "TXa"},
        {"txid": "b" * 64, "amount": 80.0, "in": True, "ts": МС(datetime(2026, 10, 2, 0, 56, 10, tzinfo=DUBAI)), "peer": "TXb"},
        {"txid": "c" * 64, "amount": 1000.0, "in": True, "ts": МС(datetime(2026, 10, 4, 6, 57, 5, tzinfo=DUBAI)), "peer": "TXc"},
        {"txid": "d" * 64, "amount": 2000.0, "in": True, "ts": МС(datetime(2026, 10, 4, 7, 0, 30, tzinfo=DUBAI)), "peer": "TXd"},
        {"txid": "e" * 64, "amount": ПОСЛЕ_USDT, "in": True, "ts": МС(datetime(2026, 10, 5, 9, 0, 0, tzinfo=DUBAI)), "peer": "TXe"},
    ]

    async def transfers(addr, limit=200, pages=6, min_ts=0):
        return [dict(t) for t in ПЕРЕВОДЫ if t["ts"] >= min_ts] if addr == "MAIN" else []

    async def balance(addr):
        return {"usdt": НА_АДРЕСЕ if addr == "MAIN" else НА_СТАРОМ, "trx": 9.0}
    tron.get_transfers, tron.get_balance = transfers, balance

    async def _тихо(*a, **k):
        return None
    pay_notify.tell_safe = _тихо
    await db.setting_set(cb.KEY, {"start_ts": МС(datetime(2026, 10, 2, 1, 1, tzinfo=DUBAI)),
                                  "read_from": МС(datetime(2026, 10, 2, 1, 1, tzinfo=DUBAI)),
                                  "open_usdt": 0.0, "open_aed": 0.0, "rate": КУРС})
    await db.setting_set(L.BOOK_KEY, {"on": True})      # остаток по отчёту идёт в книгу (включено владельцем 18 окт 2026)
    зови = FF._зови
    for имя, kind, group in (("Билеты", "pool", ""), ("Бензин", "pool", ""), ("Пополнение", "pool", "sim")):
        await зови(fr.handle_budget_set, "POST", {"month": МЕС, "name": имя, "plan": 0, "due": 0, "kind": kind, "group": group, "as": "Т"})
    # крипта по заказам — чтобы в кармане РП было чем платить
    await db._db.orders.insert_one({"order_id": "K1", "timestamp": "2026-10-04T15:00:00", "status": "delivered", "total": 9000,
                                    "tip": 0, "office_id": "jvc", "payment_method": "crypto", "paid": True})

    async def кошелёк(свежий=False):
        r = make_mocked_request("GET", "/api/owner/wallet" + ("?fresh=1" if свежий else ""), headers={"Authorization": "tma 1"})
        resp = await W.handle_wallet(r)
        return json.loads(resp.text)

    async def книга():
        r = make_mocked_request("GET", f"/api/owner/finance/book?month={МЕС}", headers={"Authorization": "tma 1"})
        resp = await fr.handle_book(r)
        return json.loads(resp.text)

    Ф = {}
    # ── отчёта ещё нет ──
    w = Ф["chain_old"] = await кошелёк(True)
    eq("отчёта нет: остатка по отчёту в ответе нет, книга крипты считает по сети",
       (w["ledger"], w["book"]["src"], w["balance"]["usdt"], w["old"][0]["balance"]["usdt"]), ({}, "chain", НА_АДРЕСЕ, НА_СТАРОМ))
    СТАРЫЕ.clear()
    w = Ф["chain"] = await кошелёк(True)
    eq("отчёта нет, прежних адресов нет: на адресе 571,21 USDT", (w["ledger"], w["old"], w["balance"]["usdt"], w["ours_aed"]),
       ({}, [], НА_АДРЕСЕ, round(НА_АДРЕСЕ * КУРС, 2)))
    СТАРЫЕ.append("OLD")

    # ── отчёт держателя: настоящей ручкой ──
    r = make_mocked_request("POST", "/api/owner/wallet/report"); r["owner_id"] = 1
    r._read_bytes = json.dumps({"name": "crypto_wallet_report.xlsx", "as": "Владелец",
                                "data": base64.b64encode(отчёт_xlsx(ОПЕРАЦИИ)).decode()}).encode()
    h = W.handle_report
    while hasattr(h, "__wrapped__"):
        h = h.__wrapped__
    resp = await h(r)
    j = (json.loads(resp.text).get("ledger") or {})
    eq("отчёт загружен: строки в журнале, остаток — последняя строка", (resp.status, j.get("new"), j.get("balance")), (200, len(ОПЕРАЦИИ), ОТЧЁТ_ОСТАТОК))

    w = Ф["w0"] = await кошелёк(True)
    b = Ф["b0"] = await книга()
    eq("кошелёк: остаток отчёта 6 553, по отчёту с приходом после него — 6 728; на адресе в сети по-прежнему 571,21 USDT",
       (w["ledger"]["balance"], w["book"]["src"], w["book"]["wallet"], w["book"]["report"]["inflow_after"], w["balance"]["usdt"]),
       (ОТЧЁТ_ОСТАТОК, "report", остаток(), ПОСЛЕ_USDT * КУРС, НА_АДРЕСЕ))
    eq("то же число несёт книга месяца (crypto.wallet)", b["crypto"]["wallet"], остаток())
    eq("адрес в сети — другое число: 571,21 USDT = 1 999 AED, прежний адрес в остаток по отчёту не входит",
       (round(w["balance"]["usdt"] * КУРС), w["old"][0]["balance"]["usdt"]), (1999, НА_СТАРОМ))

    # ── расход криптой: книга знает сразу, ответ кошелька сервер держит полминуты ──
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГОДНЯ, "book": "rp", "amount": РАСХОД, "comment": "расход криптой",
                                                       "pay": "crypto", "as": "Т"})
    eq("расход криптой 700 принят", (код, отв.get("error")), (200, None))
    расход_id = отв.get("id")
    b = Ф["b1"] = отв.get("book") or {}
    eq("книга из ответа записи: остаток кошелька уже 6 028", (b.get("crypto") or {}).get("wallet"), остаток(РАСХОД))
    # С 16 дек 2026 запись криптой сбрасывает кэш ответа кошелька. Страница всё
    # равно сверяет остаток книги с кошельком: ответ мог уйти из кэша раньше
    # записи (другой телефон, полминуты) — его и подставляем странице.
    w = await кошелёк()
    eq("запись криптой сбрасывает кэш: обычный запрос кошелька — уже 6 028", (w.get("cached"), w["book"]["wallet"]), (None, остаток(РАСХОД)))
    Ф["w0_кэш"] = Ф["w0"]
    w = Ф["w1"] = await кошелёк(True)
    eq("свежий запрос кошелька — 6 028", (w.get("cached"), w["book"]["wallet"], w["book"]["report"]["spent_after"]), (None, остаток(РАСХОД), float(РАСХОД)))
    eq("после свежего запроса и обычный отдаёт новое число", (await кошелёк())["book"]["wallet"], остаток(РАСХОД))

    # ── вывод крипты в наличные ──
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГОДНЯ, "book": "in", "amount": ВЫВОД, "src": "crypto", "fee_usdt": 0,
                                                       "comment": "из крипты", "as": "Т"})
    eq("вывод крипты в наличные 1 000 принят", (код, отв.get("error")), (200, None))
    Ф["b2"] = отв.get("book") or {}
    w = Ф["w2"] = await кошелёк(True)
    eq("книга и свежий кошелёк: 5 028", ((Ф["b2"].get("crypto") or {}).get("wallet"), w["book"]["wallet"]), (остаток(РАСХОД, ВЫВОД),) * 2)

    # ── расход убрали ──
    код, отв = await зови(fr.handle_entry_del, "DELETE", {"id": расход_id, "as": "Т"})
    eq("расход криптой убран", (код, отв.get("error")), (200, None))
    Ф["b3"] = отв.get("book") or {}
    w = Ф["w3"] = await кошелёк(True)
    eq("книга и свежий кошелёк: остаток вернулся — 5 728", ((Ф["b3"].get("crypto") or {}).get("wallet"), w["book"]["wallet"]), (остаток(ВЫВОД),) * 2)

    # ── перевод крипты РП → ЧП с кошелька ничего не уносит; забранное из ЧП — уносит ──
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГОДНЯ, "book": "mv", "amount": В_ЧП, "from": "rp", "to": "np", "pay": "crypto",
                                                       "comment": "крипта в ЧП", "as": "Т"})
    eq("перевод крипты из РП в ЧП принят", (код, отв.get("error")), (200, None))
    Ф["b4"] = отв.get("book") or {}
    eq("перевод между карманами остаток кошелька не меняет", (Ф["b4"].get("crypto") or {}).get("wallet"), остаток(ВЫВОД))
    код, отв = await зови(fr.handle_entry_add, "POST", {"day": СЕГОДНЯ, "book": "np", "amount": ИЗ_ЧП, "pay": "crypto", "who": "Владелец",
                                                       "comment": "забрал криптой", "as": "Т"})
    eq("забрать из ЧП криптой 300 — принято", (код, отв.get("error")), (200, None))
    Ф["b5"] = отв.get("book") or {}
    w = Ф["w5"] = await кошелёк(True)
    eq("книга и свежий кошелёк: 5 428", ((Ф["b5"].get("crypto") or {}).get("wallet"), w["book"]["wallet"]), (остаток(ВЫВОД, ИЗ_ЧП),) * 2)
    return Ф


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


def _const(src, head):
    """Стрелочная функция в const: от заголовка до первой «};» в конце строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\};\n", src, re.S | re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
// ── малый DOM ──
const ELS = {};
function mk(id){
  return ELS[id] = {id, textContent: '', dataset: {}, attrs: {}, style: {},
    setAttribute(k, v){ this.attrs[k] = String(v); }, getAttribute(k){ return k in this.attrs ? this.attrs[k] : null; }, removeAttribute(k){ delete this.attrs[k]; },
    classList: {toggle(){}, add(){}, remove(){}, contains(){ return false; }}};
}
let MID = {html: '', foot: '', opts: {}, n: 0};
const document = {
  getElementById: id => ELS[id] || null,
  querySelector: sel => sel === '[data-wal-main]' && /<section[^>]* data-wal-main[ >]/.test(MID.html) ? {} : null,
};
const MONTHS_NOM = ['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
const MONTHS_GEN = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
const luc = () => '';
const TXT = {};
const _setText = (id, t) => { TXT[id] = t; }, _skel = () => {};
const apMount = (html, foot, o) => { MID = {html: String(html), foot: String(foot || ''), opts: o || {}, n: MID.n + 1}; };
const fbMonthNow = () => F.month;
let HUB = [], SYNC = 0;
const fbHubPaint = mb => { HUB.push(tile(mb)); };
const sfySync = () => { SYNC++; sfyWallet(); };
let ACC_WAL = null, ACC_WAL_BUSY = false, ACC_VIEW = 'finance', ACC_BACK = null;
let WAL_CHAIN = false, WAL_KEEP = false, WAL_SEL = -1, WAL_N = 60;
const FB = {month: F.month, months: {}, at: {}, flight: {}, seq: 0, applied: 0};
// ── запросы страницы: отвечает тест ──
let CALLS = [], QUEUE = [], FLY = 0, FLYMAX = 0;
const ownerApi = {ownerFetch(path, o){
  CALLS.push({path, params: (o && o.params) || null});
  if(CALLS.length > 20) return new Promise(() => {});              // петля: дальше не пускаем
  FLY++; FLYMAX = Math.max(FLYMAX, FLY);
  return new Promise((res, rej) => { QUEUE.push({res: v => { FLY--; res(v); }, rej: e => { FLY--; rej(e); }}); });
}};
const window = {ownerApi};
const tick = async () => { for(let i = 0; i < 6; i++) await new Promise(r => setTimeout(r, 0)); };
async function answer(v){ const q = QUEUE.shift(); if(!q) return false; q.res(v); await tick(); return true; }
async function refuse(){ const q = QUEUE.shift(); if(!q) return false; q.rej(new Error('сеть')); await tick(); return true; }

/*КУСКИ*/

// ── что на экране ──
const norm = s => s === undefined || s === null ? null : String(s).replace(/<[^>]*>/g, '').replace(/[  ]/g, ' ').replace(/\s+/g, ' ').trim();
function wallet(){                       // «Кошелёк»: подпись, дирхамы и USDT первой карточки
  return {sub: norm((MID.html.match(/<p class="ap-sub">([^<]*)<\/p>\s*<p class="ap-hero">/) || [])[1]),
          aed: norm((MID.html.match(/<p class="ap-hero">([\s\S]*?) <small class="ap-unit">AED<\/small><\/p>/) || [])[1]),
          usdt: norm((MID.html.match(/<strong class="ap-value">([^<]*) <small class="ap-unit">USDT<\/small><\/strong>/) || [])[1]),
          main: !!document.querySelector('[data-wal-main]'), keep: !!MID.opts.keep, n: MID.n, title: TXT.accTitle};
}
function safe(){                         // карточка «Сейфа»: «Крипта»
  const a = ELS.sfWalletAED, u = ELS.sfWalletUSDT, w = ELS.sfWallet;
  return {aed: norm(a.textContent), usdt: norm(u.textContent), state: a.dataset.valueState, busy: w.attrs['aria-busy']};
}
function tile(mb){                       // плитка «Сейф и кошелёк»: зона «Кошелёк» и подпись для чтения с экрана
  const h = fhSafeTile(mb);
  return {aed: norm((h.match(/<span class="fh-wallet-value">(?:<strong[^>]*>)([\s\S]*?)<\/strong>/) || [])[1]),
          usdt: norm((h.match(/<span class="fh-wallet-equivalent">([\s\S]*?)<\/span>/) || [])[1]),
          label: norm((h.match(/aria-label="([^"]*)"/) || [])[1])};
}
function reset(){
  for(const k of Object.keys(ELS)) delete ELS[k];
  for(const id of ['sfWalletAED', 'sfWalletUSDT', 'sfWallet', 'finBook', 'ambar-safe']) mk(id);
  MID = {html: '', foot: '', opts: {}, n: 0}; HUB = []; SYNC = 0; CALLS = []; QUEUE = []; FLY = 0; FLYMAX = 0;
  ACC_WAL = null; ACC_WAL_BUSY = false; ACC_VIEW = 'finsafe'; WAL_CHAIN = false; WAL_KEEP = false; WAL_SEL = -1;
  FB.months = {}; FB.at = {}; FB.seq = 0; FB.applied = 0; FB.month = F.month;
  try{ WAL_BOOK = null; WAL_SEEN = null; WAL_STALE_BUSY = false; }catch(e){}
}
// Три места на одном ответе кошелька: «Кошелёк» (главный экран), «Сейф», плитка.
function three(w, book){
  reset(); ACC_WAL = w; ACC_VIEW = 'wallet';
  const out = {};
  try{ if(w){ walBody(ACC_WAL); out.wallet = wallet(); } }catch(e){ out.wallet = {error: String((e && e.message) || e)}; }
  try{ sfyWallet(); out.safe = safe(); }catch(e){ out.safe = {error: String((e && e.message) || e)}; }
  try{ out.tile = tile(book || null); }catch(e){ out.tile = {error: String((e && e.message) || e)}; }
  try{ out.rest = typeof walRest === 'function' ? walRest(w) : undefined; }catch(e){ out.rest = {error: String(e)}; }
  return out;
}
const calls = () => CALLS.map(c => c.path + (c.params ? '?' + Object.keys(c.params).map(k => k + '=' + c.params[k]).join('&') : ''));
const book = n => F.s[n];
const put = b => { try{ fbApply(JSON.parse(JSON.stringify(b))); return null; }catch(e){ return String((e && e.message) || e); } };

(async () => {
  const out = {three: {}, flow: {}};
  for(const [k, c] of Object.entries(F.cases)) out.three[k] = three(c.w, c.b);

  // А. книга говорит то же, что кошелёк, — запросов нет
  reset(); ACC_WAL = book('w0');
  out.flow.same = {err: put(book('b0')), calls: calls()};

  // Б. внесли расход криптой: книга свежее кошелька — один запрос мимо кэша, и «Сейф» с плиткой перерисованы
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.expense = {before: safe()};
    f.err = put(book('b1')); f.calls = calls(); f.waiting = safe(); f.busy = ACC_WAL_BUSY;
    await answer(book('w1'));
    f.after = safe(); f.sync = SYNC; f.hub = HUB.slice(-1)[0] || null; f.hubN = HUB.length;
    ACC_VIEW = 'wallet'; walBody(ACC_WAL); f.wallet = wallet();
    f.again = put(book('b1')); f.callsAgain = calls().length; }

  // В. тот же путь, но страница получила бы ответ из кэша сервера: число прежнее
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0');
  { const f = out.flow.cached = {};
    put(book('b1')); f.calls = calls(); await answer(book('w0_кэш'));
    for(let i = 0; i < 6 && QUEUE.length; i++) await answer(book('w0_кэш'));
    f.after = safe(); f.total = calls().length;
    put(book('b1')); put(book('b1')); f.again = calls().length; }

  // Г. сеть не ответила: кошелёк прежний, по кругу запрос не идёт; следующая книга (хоть та же) — ещё одна
  //    попытка, по одной на книгу; ответ пришёл — число на месте, и запросы кончились
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.fail = {};
    const w0 = JSON.stringify(book('w0'));
    put(book('b1')); await refuse();
    for(let i = 0; i < 6 && QUEUE.length; i++) await refuse();
    f.after = safe(); f.calls = calls().length; f.same = JSON.stringify(ACC_WAL) === w0; f.sync = SYNC; f.hubN = HUB.length;
    put(book('b1')); f.repeat = calls().length; f.fly = FLYMAX;
    await refuse();
    for(let i = 0; i < 6 && QUEUE.length; i++) await refuse();
    f.repeat2 = calls().length; f.same2 = JSON.stringify(ACC_WAL) === w0;
    put(book('b1')); f.third = calls().length;
    await answer(book('w1')); f.healed1 = safe();
    put(book('b1')); put(book('b1')); f.calm = calls().length;
    put(book('b2')); f.next = calls().length; await answer(book('w2')); f.healed = safe(); f.total = calls().length; f.max = FLYMAX; }
  // Г2. запрос упал, а книга за это время ушла дальше: новый запрос — уже по новой книге, и он один
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.failmoved = {};
    put(book('b1')); put(book('b2')); f.c0 = calls().length;
    await refuse(); f.c1 = calls().length;
    await answer(book('w2')); f.after = safe(); f.c2 = calls().length;
    put(book('b2')); f.c3 = calls().length; f.max = FLYMAX; }
  // Г3. запрос упал, книга ушла дальше, и второй запрос упал тоже: по кругу не идёт, следующая книга спросит
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.failtwice = {};
    put(book('b1')); put(book('b2'));
    await refuse(); await refuse();
    for(let i = 0; i < 6 && QUEUE.length; i++) await refuse();
    f.c1 = calls().length; f.after = safe();
    put(book('b2')); f.c2 = calls().length; await answer(book('w2')); f.healed = safe(); f.c3 = calls().length; }
  // Г4. запрос упал, книга ушла дальше, а ответ на второй запрос расхождения не снял: третьего запроса нет
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.failstale = {};
    put(book('b1')); put(book('b2'));
    await refuse(); await answer(book('w0_кэш'));
    for(let i = 0; i < 6 && QUEUE.length; i++) await answer(book('w0_кэш'));
    f.c = calls().length; put(book('b2')); f.again = calls().length; }
  // Г5. ответ пришёл пустым — это тот же сбой: кошелёк цел, следующая книга спрашивает ещё раз
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); sfyWallet();
  { const f = out.flow.empty = {};
    put(book('b1')); await answer(null);
    for(let i = 0; i < 6 && QUEUE.length; i++) await answer(null);
    f.c1 = calls().length; f.same = JSON.stringify(ACC_WAL) === JSON.stringify(book('w0')); f.after = safe();
    put(book('b1')); f.c2 = calls().length; await answer(book('w1')); f.healed = safe(); }

  // Д. две записи подряд, пока идёт запрос: запросы по одному, итог — по последней книге
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0');
  { const f = out.flow.twice = {};
    put(book('b1')); put(book('b2')); f.flying = calls().length; f.max1 = FLYMAX;
    await answer(book('w1')); f.second = calls().length; f.mid = safe();
    await answer(book('w2')); f.after = safe(); f.total = calls().length; f.max = FLYMAX; }

  // Е. отчёта нет (кошелёк по сети): книга остаток не двигает — запросов нет
  reset(); ACC_WAL = book('chain');
  out.flow.chain = {err: put(book('b1')), calls: calls()};

  // Ж. кошелёк ещё не загружен; книга без блока крипты; опоздавшая старая книга
  reset();
  out.flow.nowallet = {err: put(book('b1')), calls: calls()};
  reset(); ACC_WAL = book('w0');
  { const b = JSON.parse(JSON.stringify(book('b1'))); delete b.crypto; out.flow.nocrypto = {err: put(b), calls: calls()}; }
  reset(); ACC_WAL = book('w1'); FB.months[F.month] = book('b1');
  { put(book('b1')); let err = null; try{ fbApply(JSON.parse(JSON.stringify(book('b0'))), 0); }catch(e){ err = String(e); }
    out.flow.late = {err, calls: calls(), kept: (FB.months[F.month].crypto || {}).wallet}; }

  // З. открыт главный экран «Кошелька»: перерисован на месте, без прыжка
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); ACC_VIEW = 'wallet'; walBody(ACC_WAL);
  { const f = out.flow.open = {before: wallet()};
    put(book('b1')); await answer(book('w1')); f.after = wallet(); }
  // И. открыт журнал или разбор отчёта (не главный экран): не трогаем
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); ACC_VIEW = 'wallet'; apMount('<section class="ap-card"><h2 class="ap-heading">Все строки</h2></section>', '');
  { const f = out.flow.sub = {n0: MID.n};
    put(book('b1')); await answer(book('w1')); f.n1 = MID.n; f.html = MID.html.includes('Все строки'); f.wal = (ACC_WAL.book || {}).wallet; }
  // К. открыты «Переводы в сети»: не трогаем
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); ACC_VIEW = 'wallet'; WAL_CHAIN = true; walBody(ACC_WAL);
  { const f = out.flow.net = {n0: MID.n, sub: wallet().sub};
    put(book('b1')); await answer(book('w1')); f.n1 = MID.n; }
  // Л. главный экран «Кошелька» остался в разметке, а человек уже на другой странице: не трогаем
  reset(); ACC_WAL = book('w0'); FB.months[F.month] = book('b0'); ACC_VIEW = 'wallet'; walBody(ACC_WAL); ACC_VIEW = 'finrp';
  { const f = out.flow.away = {n0: MID.n};
    put(book('b1')); await answer(book('w1')); f.n1 = MID.n; }
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String((e && e.stack) || e)})); });
"""

НУЖНЫ = {"fmtUsdt": (_fn, "function fmtUsdt(n){"), "fbFmt": (_fn, "function fbFmt(n){"), "walAed": (_line, "function walAed(v){"),
         "fbWal": (_fn, "function fbWal(mb){"), "fbSafeAll": (_fn, "function fbSafeAll(mb){"), "fhNum": (_fn, "function fhNum(v, o){"),
         "fhSafeTile": (_fn, "function fhSafeTile(b){"), "sfyWallet": (_fn, "function sfyWallet(){"),
         "walBlockRender": (_fn, "function walBlockRender(){"), "walBody": (_fn, "function walBody(d){"),
         "walChainBody": (_fn, "function walChainBody(d, поОтчёту){"), "wapRow": (_fn, "function wapRow(name, val, sub, muted){"),
         "wapA": (_line, "function wapA(v, cls, sign){"), "wapU": (_line, "function wapU(v, cls){"), "_walWhen": (_fn, "function _walWhen(ms){"),
         "pluralize": (_fn, "function pluralize(n, one, few, many){"), "fbDayT": (_fn, "function fbDayT(day){"),
         "fbBook": (_line, "function fbBook(month){"), "fbApply": (_fn, "function fbApply(b, seq){"), "escS": (_line, "function escS(s){")}
# на странице до правки этих функций нет: тест на ней исполняется и показывает, что было
ЕСЛИ_ЕСТЬ = {"walRest": (_fn, "function walRest(d){"), "WAL_BOOK": (_line, "let WAL_BOOK = null"), "walStale": (_fn, "function walStale(b){"),
             # сверка книги с кошельком на главном экране «Кошелька» (16 дек 2026)
             "walSgn": (_line, "function walSgn(v, plus){"), "walDiffTd": (_fn, "function walDiffTd(v){"),
             "walShiftsHtml": (_fn, "function walShiftsHtml(sh, mon){"), "walReconHtml": (_fn, "function walReconHtml(rc, from){"),
             "walDaysHtml": (_fn, "function walDaysHtml(rc){"),
             # пометка «отчёт загружен …» под заголовком «Кошелька» (19 дек 2026) и время, на котором она стоит
             "walRepMark": (_fn, "function walRepMark(d){"), "walSubMark": (_fn, "function walSubMark(d, прежнее){"),
             "_tsMs": (_const, "const _tsMs = x => {"), "_slDay": (_line, "const _slDay = "),
             "_dayName": (_const, "const _dayName = d => {"), "_utcDate": (_fn, "function _utcDate(iso){"),
             "_hm": (_const, "const _hm = iso => {")}


def узел(src, данные):
    куски = {k: f(src, h) for k, (f, h) in НУЖНЫ.items()}
    нет = [k for k, v in куски.items() if not v]
    if нет:
        return {"error": "на странице нет: " + ", ".join(нет)}
    куски.update({k: (f(src, h) or "") for k, (f, h) in ЕСЛИ_ЕСТЬ.items()})
    with tempfile.TemporaryDirectory() as tmp:
        js, fx = os.path.join(tmp, "p.js"), os.path.join(tmp, "f.json")
        open(js, "w", encoding="utf-8").write(УЗЕЛ.replace("/*КУСКИ*/", "\n".join(куски.values())))
        json.dump(данные, open(fx, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["node", js, fx], capture_output=True, text=True, timeout=120)
    try:
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:                                                 # noqa: BLE001
        return {"error": (r.stderr or r.stdout)[-1200:]}


def ответ(usdt=НА_АДРЕСЕ, **ещё):
    """Ответ кошелька, собранный руками: адрес в сети и что сверху."""
    w = {"address": "TXxxxx…xxxx", "balance": {"usdt": usdt, "trx": 9.0}, "ours_aed": round(usdt * КУРС, 2), "offline": False,
         "transfers": [], "totals": {"n": 0, "in": 0, "out": 0, "direct": 0, "linked": 0}, "old": [], "rate": КУРС,
         "paid": {}, "orders": {}, "book": {}, "ledger": {}, "shifts": {}, "at": 1797220000000}
    w.update(ещё)
    return w


def по_отчёту(остаток_отчёта, на_кошельке, usdt=НА_АДРЕСЕ, src="report", **ещё):
    return ответ(usdt, ledger={"balance": остаток_отчёта, "balance_ts": 1796171160000, "month": "2026-12", "month_in": 0, "month_out": 0,
                               "rows_n": 645, "unassigned_n": 0},
                 book={"ready": True, "src": src, "wallet": на_кошельке, "rp": 6099.0, "np": 0.0, "book": 6099.0}, **ещё)


def страница(Ф):
    print("\n── страница STAR ──────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    СНИМОК = по_отчёту(3498.58, 7895.6)                          # числа владельца: на адресе 571,21 USDT, по отчёту 7 895,60
    случаи = {
        "снимок": {"w": СНИМОК, "b": None},
        "сервер": {"w": Ф["w0"], "b": Ф["b0"]},
        "после расхода": {"w": Ф["w1"], "b": Ф["b1"]},
        "после вывода": {"w": Ф["w2"], "b": Ф["b2"]},
        "после забранного из ЧП": {"w": Ф["w5"], "b": Ф["b5"]},
        "без отчёта": {"w": Ф["chain"], "b": Ф["b0"]},
        "без отчёта, прежний адрес": {"w": Ф["chain_old"], "b": Ф["b0"]},
        "без отчёта, мелочь": {"w": ответ(13.0), "b": None},
        "книга крипты не прочиталась": {"w": dict(СНИМОК, book={}), "b": None},
        "остаток в книгу не идёт": {"w": по_отчёту(3498.58, 1999.24, src="chain"), "b": None},
        "мелочь": {"w": по_отчёту(40.0, 45.5), "b": None},
        "минус": {"w": по_отчёту(100.0, -266.12), "b": None},
        "ноль": {"w": по_отчёту(0.0, 0.0), "b": None},
        "отчёт с нулём, книга не прочиталась": {"w": dict(по_отчёту(0.0, 0.0), book={}), "b": None},
        "сеть молчит": {"w": dict(СНИМОК, balance={"usdt": 0.0, "trx": 0.0, "unknown": True}, ours_aed=0.0, offline=True), "b": None},
        "сети нет совсем": {"w": {k: v for k, v in СНИМОК.items() if k != "balance"}, "b": None},
        "прежний адрес при отчёте": {"w": dict(СНИМОК, old=[{"balance": {"usdt": 10.5}, "ours_aed": 36.75, "label": "Старый кошелёк"}]), "b": None},
        "другой курс": {"w": dict(по_отчёту(1000.0, 7340.0), rate=3.67), "b": None},
        "не загружен": {"w": None, "b": Ф["b0"]},
    }
    r = узел(src, {"month": МЕС, "cases": случаи, "s": Ф})
    if r.get("error"):
        eq("страница исполняется", r["error"], None)
        return
    T, P = r["three"], r["flow"]

    def три(имя):
        x = T[имя]
        return ((x["wallet"].get("aed"), x["wallet"].get("usdt")), (x["safe"].get("aed"), x["safe"].get("usdt")), (x["tile"].get("aed"), x["tile"].get("usdt")))

    print("  · снимки владельца")
    eq("«Кошелёк» — «Остаток по отчёту» 7 896 AED и 2 255,89 USDT, как на его снимке",
       (T["снимок"]["wallet"].get("sub"), T["снимок"]["wallet"].get("aed"), T["снимок"]["wallet"].get("usdt")), ("Остаток по отчёту", "7 896", "2 255,89"))
    eq("«Сейф» → «Крипта» — те же 7 896 AED и 2 255,89 USDT, а не 1 999 и 571,21 с адреса", (T["снимок"]["safe"]["aed"], T["снимок"]["safe"]["usdt"]), ("7 896", "2 255,89"))
    eq("плитка «Сейф и кошелёк» — те же 7 896 AED и 2 255,89 USDT", (T["снимок"]["tile"]["aed"], T["снимок"]["tile"]["usdt"]), ("7 896", "2 255,89 USDT"))
    eq("подпись плитки для чтения с экрана — то же число", T["снимок"]["tile"]["label"], "Сейф и кошелёк. Кошелёк 7 896 AED, 2 255,89 USDT")
    eq("число «Сейфа» стоит как известное, занятость снята", (T["снимок"]["safe"]["state"], T["снимок"]["safe"]["busy"]), ("value", "false"))

    print("  · ответы настоящего сервера")
    for имя, ушло in (("сервер", ()), ("после расхода", (РАСХОД,)), ("после вывода", (РАСХОД, ВЫВОД)), ("после забранного из ЧП", (ВЫВОД, ИЗ_ЧП))):
        ждём = (т_целое(остаток(*ушло)), т_юсдт(остаток(*ушло) / КУРС))
        eq(f"{имя}: «Кошелёк», «Сейф» и плитка — {ждём[0]} AED и {ждём[1]} USDT", три(имя), (ждём, ждём, (ждём[0], ждём[1] + " USDT")))
    eq("с адреса в сети (571,21 USDT = 1 999 AED) при отчёте не берёт ни один экран",
       [("1 999" in str(v) or "571,21" in str(v)) for имя in ("сервер", "после расхода") for v in три(имя)], [False] * 6)

    print("  · отчёта нет — как раньше, по сети")
    eq("без отчёта: «Кошелёк» — «На адресе» 1 999 AED и 571,21 USDT, «Сейф» и плитка — то же", (T["без отчёта"]["wallet"].get("sub"),) + три("без отчёта"),
       ("На адресе", ("1 999", "571,21"), ("1 999", "571,21"), ("1 999", "571,21 USDT")))
    eq("без отчёта с прежним адресом: «Сейф» и плитка — оба адреса вместе, 581,71 USDT = 2 036 AED; «Кошелёк» показывает адреса по одному",
       три("без отчёта, прежний адрес"), (("1 999", "571,21"), ("2 036", "581,71"), ("2 036", "581,71 USDT")))
    eq("без отчёта, 13 USDT: мелочь с копейками на всех трёх — 45,50", три("без отчёта, мелочь"), (("45,50", "13"), ("45,50", "13"), ("45,50", "13 USDT")))

    print("  · края")
    eq("книга крипты не прочиталась — остаток самого отчёта на всех трёх: 3 499 AED = 999,59 USDT", три("книга крипты не прочиталась"),
       (("3 499", "999,59"), ("3 499", "999,59"), ("3 499", "999,59 USDT")))
    eq("остаток по отчёту в книгу не идёт (выключатель) — тоже остаток самого отчёта, а не число сети", три("остаток в книгу не идёт"),
       (("3 499", "999,59"), ("3 499", "999,59"), ("3 499", "999,59 USDT")))
    eq("мелочь 45,5 AED — с копейками на всех трёх", три("мелочь"), (("45,50", "13"), ("45,50", "13"), ("45,50", "13 USDT")))
    eq("минус −266,12 AED — тем же числом на всех трёх", три("минус"), (("−266", "-76,03"), ("−266", "-76,03"), ("−266", "-76,03 USDT")))
    eq("ноль — ноль на всех трёх, а не прочерк и не число сети", три("ноль"), (("0", "0"), ("0", "0"), ("0", "0 USDT")))
    eq("отчёт с нулевым остатком, книга не прочиталась — ноль", три("отчёт с нулём, книга не прочиталась"), (("0", "0"), ("0", "0"), ("0", "0 USDT")))
    eq("сеть молчит (адрес неизвестен) — остаток по отчёту на месте", три("сеть молчит"), (("7 896", "2 255,89"),) * 2 + (("7 896", "2 255,89 USDT"),))
    eq("остатка адреса в ответе нет совсем — остаток по отчёту на месте", три("сети нет совсем"), (("7 896", "2 255,89"),) * 2 + (("7 896", "2 255,89 USDT"),))
    eq("прежний адрес к остатку по отчёту не прибавляется", три("прежний адрес при отчёте"), (("7 896", "2 255,89"),) * 2 + (("7 896", "2 255,89 USDT"),))
    eq("курс — из ответа сервера: 7 340 AED по 3,67 — 2 000 USDT", три("другой курс"), (("7 340", "2 000"),) * 2 + (("7 340", "2 000 USDT"),))
    eq("кошелёк не загружен — прочерки в «Сейфе» и на плитке, число неизвестно",
       (T["не загружен"]["safe"]["aed"], T["не загружен"]["safe"]["usdt"], T["не загружен"]["safe"]["state"], T["не загружен"]["tile"]["aed"], T["не загружен"]["tile"]["usdt"]),
       ("—", "—", "unknown", "—", "—"))
    eq("плитка без кошелька в подписи о нём молчит", "Кошелёк" in (T["не загружен"]["tile"]["label"] or "").replace("Сейф и кошелёк", ""), False)

    print("  · запись в книгу — кошелёк перечитывается")
    путь = "/api/owner/wallet?fresh=1"
    было, стало = (т_целое(остаток()), т_юсдт(остаток() / КУРС)), (т_целое(остаток(РАСХОД)), т_юсдт(остаток(РАСХОД) / КУРС))
    eq("книга говорит то же, что кошелёк, — запроса нет", (P["same"]["err"], P["same"]["calls"]), (None, []))
    f = P["expense"]
    eq("внесли расход криптой — один запрос кошелька, мимо кэша сервера", (f["err"], f["calls"]), (None, [путь]))
    eq("пока идёт запрос — в «Сейфе» прежнее число, занятости нет", ((f["before"]["aed"], f["before"]["usdt"]), (f["waiting"]["aed"], f["waiting"]["usdt"]), f["busy"]), (было, было, False))
    eq("ответ пришёл — «Сейф» перерисован: 6 028 AED", ((f["after"]["aed"], f["after"]["usdt"]), f["sync"] >= 1), (стало, True))
    eq("плитка «Финансов» перерисована тем же числом", (f["hubN"] >= 1, (f["hub"] or {}).get("aed"), (f["hub"] or {}).get("usdt")), (True, стало[0], стало[1] + " USDT"))
    eq("и «Кошелёк» показывает его же", (f["wallet"]["aed"], f["wallet"]["usdt"]), стало)
    eq("та же книга ещё раз — запросов больше нет", (f["again"], f["callsAgain"]), (None, 1))
    f = P["cached"]
    eq("ответ, который не снял расхождение (как из кэша), по кругу запрос не гоняет", (f["calls"], f["total"], (f["after"]["aed"], f["after"]["usdt"])), ([путь], 1, было))
    eq("и та же книга после такого ответа запрос не повторяет", f.get("again"), 1)
    f = P["fail"]
    дальше = (т_целое(остаток(РАСХОД, ВЫВОД)), т_юсдт(остаток(РАСХОД, ВЫВОД) / КУРС))
    eq("сеть не ответила — число прежнее, кошелёк в памяти цел, запрос один, по кругу не идёт", ((f["after"]["aed"], f["after"]["usdt"]), f["same"], f["calls"]), (было, True, 1))
    eq("сеть не ответила — «Сейф» и плитка не перерисовываются: рисовать нечего", (f.get("sync"), f.get("hubN")), (0, 0))
    eq("следующая книга после сбоя (хоть та же) — ещё одна попытка, одна", (f.get("repeat"), f.get("fly")), (2, 1))
    eq("снова без сети — снова не по кругу, кошелёк цел; третья книга — третья попытка", (f.get("repeat2"), f.get("same2"), f.get("third")), (2, True, 3))
    eq("ответ пришёл — число встало на место, и та же книга запросов больше не шлёт", ((f.get("healed1") or {}).get("aed"), (f.get("healed1") or {}).get("usdt"), f.get("calm")), стало + (3,))
    eq("следующая запись — один новый запрос, число по ней; одновременно запрос всегда один",
       (f["next"], (f["healed"]["aed"], f["healed"]["usdt"]), f.get("total"), f.get("max")), (4, дальше, 4, 1))
    f = P.get("failmoved") or {}
    eq("запрос упал, а книга ушла дальше — следом один запрос уже по новой книге, число по ней, больше запросов нет",
       (f.get("c0"), f.get("c1"), ((f.get("after") or {}).get("aed"), (f.get("after") or {}).get("usdt")), f.get("c2"), f.get("c3"), f.get("max")), (1, 2, дальше, 2, 2, 1))
    f = P.get("failstale") or {}
    eq("запрос упал, книга ушла дальше, а ответ на второй расхождения не снял — третьего запроса нет, и та же книга его не шлёт", (f.get("c"), f.get("again")), (2, 2))
    f = P.get("empty") or {}
    eq("пустой ответ — тот же сбой: кошелёк цел, число прежнее, по кругу не идёт; следующая книга спрашивает, и число встаёт",
       (f.get("c1"), f.get("same"), ((f.get("after") or {}).get("aed"), (f.get("after") or {}).get("usdt")), f.get("c2"), ((f.get("healed") or {}).get("aed"), (f.get("healed") or {}).get("usdt"))),
       (1, True, было, 2, стало))
    f = P.get("failtwice") or {}
    eq("упали оба запроса — по кругу не идёт, число прежнее; следующая книга спрашивает ещё раз, и число встаёт",
       (f.get("c1"), ((f.get("after") or {}).get("aed"), (f.get("after") or {}).get("usdt")), f.get("c2"), ((f.get("healed") or {}).get("aed"), (f.get("healed") or {}).get("usdt")), f.get("c3")),
       (2, было, 3, дальше, 3))
    f = P["twice"]
    eq("две записи подряд — запросы по одному, второй после первого", (f["flying"], f["max1"], f["second"], f["total"], f["max"]), (1, 1, 2, 2, 1))
    eq("итог — по последней книге: 5 028 AED", ((f["mid"]["aed"], f["mid"]["usdt"]), (f["after"]["aed"], f["after"]["usdt"])),
       (стало, (т_целое(остаток(РАСХОД, ВЫВОД)), т_юсдт(остаток(РАСХОД, ВЫВОД) / КУРС))))
    eq("отчёта нет — книга число «Сейфа» не двигает, запросов нет", (P["chain"]["err"], P["chain"]["calls"]), (None, []))
    eq("кошелёк ещё не загружен — запросов нет, ошибки нет", (P["nowallet"]["err"], P["nowallet"]["calls"]), (None, []))
    eq("книга без блока крипты — запросов нет, ошибки нет", (P["nocrypto"]["err"], P["nocrypto"]["calls"]), (None, []))
    eq("опоздавшая старая книга не применяется и кошелёк не дёргает", (P["late"]["err"], P["late"]["calls"], P["late"]["kept"]), (None, [], остаток(РАСХОД)))

    print("  · открытый «Кошелёк»")
    f = P["open"]
    eq("главный экран «Кошелька» открыт — перерисован на месте новым числом, без прыжка наверх",
       ((f["before"]["aed"], f["before"]["main"]), (f["after"]["aed"], f["after"]["usdt"], f["after"]["main"], f["after"]["keep"]), f["after"]["n"] - f["before"]["n"]),
       ((было[0], True), стало + (True, True), 1))
    f = P["sub"]
    eq("открыт журнал или разбор отчёта — экран не тронут, кошелёк в памяти свежий", (f["n1"] - f["n0"], f["html"], f["wal"]), (0, True, остаток(РАСХОД)))
    f = P["net"]
    eq("открыты «Переводы в сети» — экран не тронут", (f["sub"], f["n1"] - f["n0"]), ("На адресе", 0))
    f = P["away"]
    eq("человек уже на другой странице — «Кошелёк» поверх неё не рисуется", f["n1"] - f["n0"], 0)

    print("  · по тексту страницы")
    eq("остаток считает одна функция — walRest объявлена один раз", len(re.findall(r"^function walRest\(", src, re.M)), 1)
    тело = lambda head: _fn(src, head) or ""
    eq("«Кошелёк» берёт остаток из неё и сам отчёт с книгой не читает",
       ("walRest(d)" in тело("function walBody(d){"), "k.wallet" in тело("function walBody(d){"), "wapU(rest.usdt)" in тело("function walBody(d){")), (True, False, True))
    eq("карточка «Сейфа» и плитка берут её же (через fbWal) и остаток адреса сами не читают",
       ("walRest(ACC_WAL)" in тело("function fbWal(mb){"), "fbWal(" in тело("function sfyWallet(){"), "fbWal(" in тело("function fhSafeTile(b){"),
        ".balance" in тело("function sfyWallet(){") + тело("function fhSafeTile(b){") + тело("function fbWal(mb){")), (True, True, True, False))
    eq("число для перерисовки «Сейфа» (safe.wal) — оттуда же", "const wal = fbWal(mb);\n    V['safe.wal'] = wal ? wal.aed : null;" in src, True)
    eq("свежую книгу страница сверяет с кошельком в одном месте — в fbApply", (src.count("walStale(b);"), "walStale(b);" in тело("function fbApply(b, seq){")), (1, True))
    eq("метка главного экрана «Кошелька» стоит на нём одном", (src.count("data-wal-main>"), "data-wal-main>" in тело("function walBody(d){")), (1, True))


async def main():
    Ф = await сервер()
    страница(Ф)
    print(f"\n{'ВСЁ ВЕРНО' if not FAIL else 'ПРОВАЛЫ (' + str(len(FAIL)) + '): ' + ', '.join(FAIL)}")
    sys.exit(1 if FAIL else 0)

asyncio.run(main())
