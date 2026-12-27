"""STAR → «РП» и «РП−»: расход фонда за месяц — одно число на обеих страницах.

Владелец, 12 дек 2026, с двумя снимками за декабрь — экран «РП»: «РП− 35 895» в
шапке и на плитке; страница «РП−»: «За месяц 129 530»: «данные не совпадают
почему нет синхрона / в рп- правильно же пишет».

Разница — 93 635: расходы 6 декабря, дня до начала учёта (учёт идёт с 8 декабря).
Страница «РП−» их считает с 9 дек 2026 («рп- куда пропал ты еблан бля 6 числом??
оно не должно влиять на сейф просто пусть останется»), а экран «РП» брал одно
safe.rp_out книги — расходы с начала учёта.

Смысл: «РП−» за месяц считает одна функция страницы (fbRpOutMonth) — расходы с
начала учёта и расходы дней до начала учёта, записи как есть, минус покрытое
депозитом. Её число стоит в карточке «За месяц» страницы «РП−», в шапке экрана
«РП» и на его плитке «РП−» — и после перерисовки чисел тоже.

  • сервер (настоящие ручки, база в памяти): расходы до начала учёта лежат
    строками в своём дне, в safe.rp_out и в наличную стопку РП не входят;
  • STAR (настоящие функции owner/index.html в node, на ответе сервера): экран
    «РП» и страница «РП−» показывают одно число — на числах со снимков владельца,
    с депозитом и списанием из него, без дня старта, в пустом месяце;
  • число экрана «РП» не зависит от того, что оставлено на странице «РП−»: режим
    «Дни», выбранный день, фильтр статей; книга обновилась при открытом экране —
    перерисовка чисел ставит новое число;
  • страница «РП−» считает как раньше: день (и день до начала учёта), месяц,
    фильтр по статье и по группе;
  • сейф не тронут: safe.rp_out и наличные РП на странице — числа сервера.

    python3 tools/test_rp_out_sync.py
"""
import asyncio, json, os, re, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
for _k in ("MONGO_URI", "BOT_TOKEN", "SUPPORT_BOT_TOKEN", "OPERATOR_BOT_TOKEN", "AMBAR_OWNER_BOT_TOKEN", "DRIVER_BOT_TOKEN"):
    os.environ[_k] = ""
os.environ.setdefault("AMBAR_OWNER_IDS", "1")
import logging; logging.disable(logging.CRITICAL)
import fuzz_finance as FF                                          # noqa: E402

PAGE = os.environ.get("AMBAR_PAGE") or os.path.join(ROOT, "owner", "index.html")
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


СТАРТ = "2026-09-10"                      # начало учёта в месяце теста (у владельца — 8 декабря)
# (день, сумма, статья, списано из депозита, это взнос депозита)
КАК_НА_СНИМКАХ = [("2026-09-06", 90000, "LG", 0, False), ("2026-09-06", 3635, "LR", 0, False),     # до начала учёта: 93 635
                  ("2026-09-12", 30000, "LG", 0, False), ("2026-09-20", 5895, "LR", 0, False)]     # с начала учёта: 35 895
С_ДЕПОЗИТОМ = [("2026-09-15", 2000, "LG", 0, True), ("2026-09-16", 1500, "LG", 1000, False)]       # фонд отдал 2 000 и 500


def отдал(записи, день=None, с=None, статьи=None):
    """Что фонд отдал по записям — второй, отдельный счёт: сумма минус покрытое депозитом."""
    return sum(a - u for d, a, l, u, _ in записи
               if (день is None or d == день) and (с is None or d >= с) and (статьи is None or l in статьи))


async def сервер():
    print("── сервер ─────────────────────────────────────────────────────")
    db, fr = await FF._сервер_готовь()
    # с 27 дек 2026 расход, которого в РП нет, не принимается: в РП здесь есть деньги (сам отказ — tools/test_no_minus.py)
    await db.fin_month_set(FF.МЕС, {"rp_open": 200000})
    import owner_auth, fin_start
    owner_auth.install_alerter(None)
    МЕС, СЛЕД, зови = FF.МЕС, FF.СЛЕД, FF._зови                       # 2026-09, 2026-10; сегодня — 2026-09-24
    for lid, name, group in (("LG", "Гараж и ТО", ""), ("LR", "Тест-офис", "rent")):
        await db.fin_budget_set({"_id": lid, "month": МЕС, "name": name, "group": group, "plan": 200000, "due": "", "note": "",
                                 "kind": "pool", "ord": 1, "by": 1})
    книги = {}

    async def внести(записи):
        for d, a, l, u, dep in записи:
            тело = {"day": d, "book": "rp", "amount": a, "line": l, "comment": "", "as": "Т"}
            if dep: тело["deposit"] = True
            if u: тело["dep_use"] = u
            код, отв = await зови(fr.handle_entry_add, "POST", тело)
            eq(f"расход {a} за {d[8:]}-е{' (депозит)' if dep else ''}{f' (из депозита {u})' if u else ''} — принят", (код, отв.get("error")), (200, None))

    await fin_start.set_day(СТАРТ, "Т")
    try:
        await внести(КАК_НА_СНИМКАХ)
        b = книги["снимки"] = await fr.build(МЕС)
        до = [d for d in b["days"] if d["day"] == "2026-09-06"][0]
        eq("день до начала учёта помечен, расходы лежат в нём строками, а «отдал за день» — ноль",
           (до["before"], sorted(e["amount"] for e in до["expenses"]), до["expenses_sum"]), (True, [3635, 90000], 0))
        eq("в расход фонда (safe.rp_out) идут только расходы с начала учёта", b["safe"]["rp_out"], 35895)
        eq("наличная стопка РП: расходы до начала учёта из неё не уходили", b["safe"]["rp"], 200000 - 35895)
        eq("а в расходах месяца у сервера (аналитика) они стоят", b["totals"]["expenses"], 129530)
        eq("у строки расхода есть статья — по ней страница фильтрует", sorted({e["line"] for d in b["days"] for e in d["expenses"]}), ["LG", "LR"])
        await внести(С_ДЕПОЗИТОМ)
        b = книги["депозит"] = await fr.build(МЕС)
        eq("со взносом депозита и списанием из него: фонд отдал с начала учёта 38 395", b["safe"]["rp_out"], 38395)
        eq("строка расхода несёт, сколько покрыто депозитом",
           sorted((e["amount"], e["dep_use"], e["deposit"]) for d in b["days"] if d["day"] in ("2026-09-15", "2026-09-16") for e in d["expenses"]),
           [(1500, 1000, False), (2000, 0, True)])
        книги["следующий"] = await fr.build(СЛЕД)
        eq("следующий месяц — расходов нет", (книги["следующий"]["safe"]["rp_out"], sum(len(d["expenses"]) for d in книги["следующий"]["days"])), (0, 0))
    finally:
        await fin_start.set_day(None, "Т")
    b = книги["без старта"] = await fr.build(МЕС)
    eq("учёт без дня старта: дней «до учёта» нет, все расходы — расход фонда",
       (sum(1 for d in b["days"] if d["before"]), b["safe"]["rp_out"]), (0, 132030))
    return книги


# ── страница: настоящие функции в node ─────────────────────────────────────────
def _fn(src, head):
    """Функция целиком: от заголовка до первой «}» в начале строки."""
    m = re.search(r"^" + re.escape(head) + r".*?\n\}\n", src, re.S | re.M)
    return m.group(0) if m else None


def _line(src, head):
    m = re.search(r"^" + re.escape(head) + r"[^\n]*\n", src, re.M)
    return m.group(0) if m else None


УЗЕЛ = r"""
const F = JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'));
const iso = (day, off) => { const d = new Date(day + 'T12:00:00Z'); d.setUTCDate(d.getUTCDate() - off); return d.toISOString().slice(0, 10); };
const offOf = day => Math.round((new Date(F.today + 'T12:00:00Z') - new Date(day + 'T12:00:00Z')) / 86400000);
const _dayIsoFor = off => iso(F.today, off || 0);
const escS = s => String(s == null ? '' : s), luc = () => '';
const fbMonthNow = () => F.today.slice(0, 7), fbMonthT = m => 'Месяц ' + m;
const dayBarLabels = off => ({имя: 'День', дата: iso(F.today, off)});
const fbSelRow = () => '', apMonth = () => '';
const accDay = () => F.today;
let ACC_WAL = null, ACC_VIEW = 'finrp', ACC_BACK = null, HTML = '', ELS = [];
const FB = {months: {}, month: null};
// малый DOM: числа экрана — элементы с data-f, как их ищет fbPaint
const mkEl = (attrs, text, at) => { const ds = {}; attrs.replace(/data-([\w-]+)="([^"]*)"/g, (m, k, v) => { ds[k] = v; return m; });
  return {dataset: ds, innerHTML: text, at, classList: {contains: () => false, add(){}, remove(){}, toggle(){}}, querySelector: () => null}; };
const document = {getElementById: () => null, querySelector: () => null,
                  querySelectorAll: sel => sel === '#accMid [data-f]' ? ELS : []};
const apMount = html => { HTML = html; ELS = [];
  html.replace(/<strong([^>]*\bdata-f="[^"]+"[^>]*)>([^<]*)<\/strong>/g, (m, a, t, at) => { ELS.push(mkEl(a, t, at)); return m; }); };
const fbMonthScreen = async () => fbBook(FB.month);
const fbEntries = () => '', fbNpList = () => '', fbNpRows = () => [], fbAnalysis = () => '', fbPeopleHtml = () => '', fbItems = () => '', fbPays = () => '';
const pluralize = () => '', fbHubPaint = () => {}, cdySync = () => {}, sfySync = () => {};
/*КУСКИ*/
const num = t => t == null ? null : +String(t).replace(/[^0-9−-]/g, '').replace('−', '-');
const after = marker => { const i = HTML.search(marker); return i < 0 ? null : (ELS.find(e => e.at > i) || null); };
const pick = () => { const s = after(/<span>РП−<\/span>/), t = after(/ap-rp-tile-label">РП−<\/span>/);
  return [s ? num(s.innerHTML) : null, t ? num(t.innerHTML) : null]; };
// экран «РП»: число «РП−» в шапке и на плитке — как нарисовано и после перерисовки чисел (fbPaint)
const rpScreen = async () => {
  HTML = ''; ELS = [];
  await accFinRP();
  const drawn = pick();
  let painted = null;
  try { fbPaint(); painted = pick(); } catch(e){ painted = 'fbPaint: ' + String((e && e.message) || e); }
  return {drawn, painted};
};
// страница «РП−»: число карточки периода
const rpOutPage = (mode, sel, day) => {
  FB.rpoMode = mode; FB.rpoSel = sel || []; FB.rpoOff = day ? offOf(day) : 0;
  const h = fbRpOutCard(fbBook(FB.month));
  return num((h.match(/<span data-f="rpo\.sum">([^<]*)<\/span>/) || [])[1]);
};
const out = {};
(async () => {
  for(const [name, b] of Object.entries(F.books)){
    FB.months = {[b.month]: b}; FB.month = b.month;
    const r = {}, want = F.ask[name] || {};
    // приложение только открыли: страницу «РП−» ещё не трогали
    delete FB.rpoMode; delete FB.rpoSel; delete FB.rpoOff; FB.rpOut = false;
    r.fresh = await rpScreen();
    // страница «РП−»: «Месяцы», все расходы — и обратно на «РП»
    r.page = rpOutPage('month', []);
    r.back = await rpScreen();
    // страница «РП−» оставлена на «Днях», на каждом из дней
    r.days = {}; r.afterDay = {};
    for(const d of want.days || []){ r.days[d] = rpOutPage('day', [], d); r.afterDay[d] = await rpScreen(); }
    // страница «РП−» оставлена с фильтром статей: в «Месяцах» и в «Днях»
    r.sel = {}; r.afterSel = {};
    for(const f of want.sels || []){ r.sel[f] = rpOutPage('month', [f]); r.afterSel[f] = await rpScreen(); }
    r.selDay = {};
    for(const [f, d] of want.selDays || []){ r.selDay[f + ' ' + d] = rpOutPage('day', [f], d); }
    r.afterSelDay = (want.selDays || []).length ? await rpScreen() : null;
    // что отдаёт перерисовке fbValues, и сама функция месяца
    FB.rpOut = false;
    const V = fbValues();
    r.V = {month: V['rpo.month'] === undefined ? null : V['rpo.month'], rp_out: V['safe.rp_out'], rp: V['safe.rp']};
    r.fn = typeof fbRpOutMonth === 'function' ? fbRpOutMonth(b) : null;
    FB.rpoMode = 'month'; FB.rpoSel = [];
    r.sum = fbRpOutSum(b);
    out[name] = r;
  }
  // книга обновилась, пока экран «РП» открыт (внесли расход): перерисовка чисел ставит новое число на тот же экран
  if(F.refresh){
    const [a, b] = F.refresh; FB.months = {[F.books[a].month]: F.books[a]}; FB.month = F.books[a].month; FB.rpOut = false;
    const first = (await rpScreen()).drawn;
    FB.months[FB.month] = F.books[b];
    let then; try { fbPaint(); then = pick(); } catch(e){ then = 'fbPaint: ' + String((e && e.message) || e); }
    out._refresh = {first, then};
  }
  console.log(JSON.stringify(out));
})().catch(e => { console.log(JSON.stringify({error: String((e && e.stack) || e)})); });
"""

НУЖНЫ = {"accFinRP": (_fn, "async function accFinRP(){"), "apStat": (_fn, "function apStat(label, v, unit, key, cls){"),
         "fbFmt": (_fn, "function fbFmt(n){"), "fbFmtN": (_line, "function fbFmtN(v, dec){"), "fbCls": (_fn, "function fbCls(v, mode){"),
         "fbBook": (_line, "function fbBook(month){"), "fbDayOf": (_line, "function fbDayOf(book, day){"), "fbCur": (_line, "function fbCur(b){"),
         "fbAn": (_fn, "function fbAn(b){"), "fbItemSums": (_fn, "function fbItemSums(pay){"), "fbWal": (_fn, "function fbWal(mb){"),
         "fbSafeAll": (_fn, "function fbSafeAll(mb){"), "fbValues": (_fn, "function fbValues(){"), "fbPaint": (_fn, "function fbPaint(){"),
         "fbBRepPaint": (_fn, "function fbBRepPaint(){"),
         "fbRpOutDay": (_line, "function fbRpOutDay(){"), "fbRpOutCard": (_fn, "function fbRpOutCard(b){"), "fbRpOutSum": (_fn, "function fbRpOutSum(b){"),
         "fbExpCash": (_line, "function fbExpCash(e){"), "fbSelHit": (_fn, "function fbSelHit(b, e, f){"), "fbSelFit": (_line, "function fbSelFit(b, e, sel){")}
ЕСЛИ_ЕСТЬ = {"fbRpOutMonth": (_fn, "function fbRpOutMonth(b){"),
             # с 14 дек 2026 fbWal отдаёт остаток кошелька одной функцией с экраном «Кошелёк»
             "walRest": (_fn, "function walRest(d){")}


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
        return {"error": (r.stderr or r.stdout)[-900:]}


def _пустая(month, safe, days):
    """Книга месяца, собранная руками: только то, что читают экран «РП» и страница «РП−»."""
    return {"month": month, "today": "2026-12-12", "safe": safe, "days": days, "totals": {}, "rp": {"extra": 12734}, "np": {},
            "b": {"debt_end": 0, "debt_open": 0, "pay_extra": 0, "paid": 0}, "budget": {"lines": []}, "econ": 0}


def страница(книги):
    print("── STAR ───────────────────────────────────────────────────────")
    src = open(PAGE, encoding="utf-8").read()
    # числа со снимков владельца: расход с начала учёта 35 895, расходы 6 декабря (до начала учёта) — 93 635
    книги = dict(книги)
    книги["декабрь владельца"] = _пустая("2026-12", {"rp_out": 35895, "rp": 45480, "rp_in": 12734, "rp_cr": -6077, "total": 45480},
                                         [{"day": "2026-12-06", "before": True, "expenses_sum": 0,
                                           "expenses": [{"id": "a", "amount": 90000, "line": "", "dep_use": 0}, {"id": "b", "amount": 3635, "line": "", "dep_use": 0}]},
                                          {"day": "2026-12-09", "before": False, "expenses_sum": 35895,
                                           "expenses": [{"id": "c", "amount": 35895, "line": "", "dep_use": 0}]}])
    # до начала учёта: расход, покрытый депозитом, взнос депозита и копейки
    книги["до учёта с депозитом"] = _пустая("2026-12", {"rp_out": 700, "rp": 0, "total": 0},
                                            [{"day": "2026-12-05", "before": True, "expenses_sum": 0,
                                              "expenses": [{"id": "a", "amount": 1000, "dep_use": 400}, {"id": "b", "amount": 2000, "deposit": True, "dep_use": 500},
                                                           {"id": "c", "amount": 0.6}]},
                                             {"day": "2026-12-09", "before": False, "expenses_sum": 700, "expenses": [{"id": "d", "amount": 700}]}])
    спроси = {"снимки": {"days": ["2026-09-06", "2026-09-12", "2026-09-20", "2026-09-24"], "sels": ["l:LG", "g:rent"],
                         "selDays": [["l:LG", "2026-09-06"], ["g:rent", "2026-09-06"]]},
              "депозит": {"days": ["2026-09-15", "2026-09-16"], "sels": ["l:LG"]},
              "без старта": {"days": ["2026-09-06"], "sels": ["g:rent"]},
              "следующий": {"days": [], "sels": []},
              "декабрь владельца": {"days": [], "sels": []},
              "до учёта с депозитом": {"days": [], "sels": []}}
    r = узел(src, {"today": FF.СЕГОДНЯ, "books": книги, "ask": спроси, "refresh": ["снимки", "депозит"]})
    eq("страница исполнилась", r.get("error"), None)
    if r.get("error"):
        return
    ВСЁ = КАК_НА_СНИМКАХ + С_ДЕПОЗИТОМ
    ждём = {"снимки": отдал(КАК_НА_СНИМКАХ), "депозит": отдал(ВСЁ), "без старта": отдал(ВСЁ), "следующий": 0,
            "декабрь владельца": 129530, "до учёта с депозитом": 3301}
    eq("второй счёт: расходы месяца как на снимках — 93 635 до начала учёта и 35 895 после, вместе 129 530",
       (отдал(КАК_НА_СНИМКАХ) - отдал(КАК_НА_СНИМКАХ, с=СТАРТ), отдал(КАК_НА_СНИМКАХ, с=СТАРТ), отдал(КАК_НА_СНИМКАХ)), (93635, 35895, 129530))
    оба = lambda n: {"drawn": [n, n], "painted": [n, n]}

    # ── одно число на обеих страницах ──
    x = r["снимки"]
    eq("страница «РП−», «За месяц», все расходы — на ответе сервера: 129 530", x["page"], 129530)
    eq("экран «РП», только что открытое приложение: «РП−» в шапке и на плитке — то же число, и после перерисовки чисел", x["fresh"], оба(129530))
    eq("и после того, как на странице «РП−» побывали в «Месяцах»", x["back"], оба(129530))
    x = r["декабрь владельца"]
    eq("числа со снимков владельца (расход с начала учёта 35 895, расходы 6 декабря 93 635): страница «РП−» — 129 530", x["page"], 129530)
    eq("и экран «РП» — 129 530 в шапке и на плитке (на снимке стояло 35 895)", (x["fresh"], x["back"]), (оба(129530), оба(129530)))
    for имя in ("депозит", "без старта", "следующий", "до учёта с депозитом"):
        x = r[имя]
        eq(f"«{имя}»: страница «РП−» за месяц — {ждём[имя]}", x["page"], ждём[имя])
        eq(f"«{имя}»: экран «РП» — то же число в шапке и на плитке, и после перерисовки", (x["fresh"], x["back"]), (оба(ждём[имя]), оба(ждём[имя])))
    eq("до начала учёта: покрытое депозитом не считается, взнос депозита — целиком, копейки — до дирхама (600 + 2 000 + 0,6 + 700)",
       (r["до учёта с депозитом"]["fn"], r["до учёта с депозитом"]["V"]["month"]), (3301, 3301))

    eq("экран «РП» открыт, книга обновилась (внесли расход): перерисовка чисел ставит новое число и в шапку, и на плитку",
       r["_refresh"], {"first": [129530, 129530], "then": [ждём["депозит"], ждём["депозит"]]})

    # ── экран «РП» не зависит от того, что оставлено на странице «РП−» ──
    x = r["снимки"]
    eq("страница «РП−» в «Днях»: день до начала учёта — его 93 635, дни после — что фонд отдал, сегодня — ноль", x["days"],
       {d: отдал(КАК_НА_СНИМКАХ, день=d) for d in спроси["снимки"]["days"]})
    eq("а экран «РП» после каждого из этих дней — те же 129 530", x["afterDay"], {d: оба(129530) for d in спроси["снимки"]["days"]})
    eq("страница «РП−» с фильтром: по статье — 120 000, по группе — 9 530", x["sel"],
       {"l:LG": отдал(КАК_НА_СНИМКАХ, статьи={"LG"}), "g:rent": отдал(КАК_НА_СНИМКАХ, статьи={"LR"})})
    eq("а экран «РП» при оставленном фильтре — те же 129 530", x["afterSel"], {f: оба(129530) for f in спроси["снимки"]["sels"]})
    eq("фильтр и день до начала учёта вместе — по записям дня", x["selDay"], {"l:LG 2026-09-06": 90000, "g:rent 2026-09-06": 3635})
    eq("и после этого экран «РП» — 129 530", x["afterSelDay"], оба(129530))
    x = r["депозит"]
    eq("с депозитом: день взноса — 2 000, день расхода со списанием — 500 (фонд отдал)", x["days"], {"2026-09-15": 2000, "2026-09-16": 500})
    eq("экран «РП» после этих дней — число месяца", x["afterDay"], {d: оба(ждём["депозит"]) for d in спроси["депозит"]["days"]})
    eq("с депозитом, фильтр по статье: записи минус покрытое депозитом", (x["sel"], x["afterSel"]),
       ({"l:LG": отдал(ВСЁ, статьи={"LG"})}, {"l:LG": оба(ждём["депозит"])}))
    x = r["без старта"]
    eq("без дня старта: 6-е число — обычный день (93 635), фильтр по группе — 9 530, экран «РП» — число месяца",
       (x["days"], x["sel"], x["afterDay"], x["afterSel"]),
       ({"2026-09-06": 93635}, {"g:rent": 9530}, {"2026-09-06": оба(ждём["без старта"])}, {"g:rent": оба(ждём["без старта"])}))

    # ── одна функция, сейф не тронут ──
    eq("число месяца считает одна функция: её же отдаёт карточка «За месяц» и перерисовка чисел",
       [(r[k]["fn"], r[k]["sum"], r[k]["V"]["month"]) for k in ждём], [(v, v, v) for v in ждём.values()])
    eq("сейф не тронут: расход с начала учёта и наличные РП на странице — числа сервера",
       [(r[k]["V"]["rp_out"], r[k]["V"]["rp"]) for k in ("снимки", "депозит", "без старта")],
       [(книги[k]["safe"]["rp_out"], книги[k]["safe"]["rp"]) for k in ("снимки", "депозит", "без старта")])

    # ── по тексту страницы ──
    код = lambda t: re.sub(r"//[^\n]*", "", t or "")
    экран, сумма, месяц = код(_fn(src, "async function accFinRP(){")), код(_fn(src, "function fbRpOutSum(b){")), код(_fn(src, "function fbRpOutMonth(b){"))
    eq("функция месяца на странице одна", src.count("function fbRpOutMonth("), 1)
    eq("экран «РП» берёт «РП−» из неё один раз и ставит в шапку и на плитку; мимо неё расход книги не читает",
       (экран.count("fbRpOutMonth(b)"), ".rp_out" in экран, len(re.findall(r"(?<![.\w])rpOut\b", экран))), (1, False, 3))
    eq("карточка «За месяц» страницы «РП−» берёт число из неё же, сама расход книги не читает", ("return fbRpOutMonth(b);" in сумма, ".rp_out" in сумма), (True, False))
    eq("расход книги (safe.rp_out) в коде страницы читает только функция месяца",
       (len(re.findall(r"(?<![A-Za-z0-9_])rp_out\b", код(src))), len(re.findall(r"(?<![A-Za-z0-9_])rp_out\b", месяц))), (1, 1))
    eq("перерисовка чисел знает число месяца всегда, а не только на странице «РП−»",
       bool(re.search(r"^\s*V\['rpo\.month'\] = fbRpOutMonth\(mb\);", _fn(src, "function fbValues(){") or "", re.M)), True)


async def main():
    книги = await сервер()
    страница(книги)
    print("\nВСЁ СОШЛОСЬ" if not FAIL else f"\nПРОВАЛЕНО {len(FAIL)}: {FAIL}")
    sys.exit(1 if FAIL else 0)


asyncio.run(main())
