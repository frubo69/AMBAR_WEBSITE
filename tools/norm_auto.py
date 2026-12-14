"""Нормы — на расчёт программы: снять ручные числа, чтобы норму каждой клетки
«район × позиция» считал прогноз (stock_forecast) — по продажам района, дню
недели, ритму его завозов и календарю праздников.

Владелец, 14 дек 2026: «заявки слишком уж большие бот предлагает… мы просто
каждый день их уменьшаем в два-три раза» и «хочу… системы умной заявки, которая
понимала бы, сколько конкретно в этот день товара нужно на какой район».

Пока в клетке стоит ручная норма, расчёт программы в заявку не идёт: он только
виден рядом, на странице «Нормы» («расчёт N»). Этот файл снимает ручные нормы
разом — тем же действием, что кнопка «вернуть расчёт» у строки, и с той же
записью в историю норм («было 40 → 51 · вернули расчёт»).

Что делает --apply:
  1. Пишет копию всех ручных норм и правила норм в файл — по нему откат.
  2. Снимает ручную норму у клеток, где она больше нуля. Норма клетки
     становится расчётной и дальше меняется сама, день ото дня.
  3. Ручной ноль не трогает: ноль — решение «в этом районе не держим», а не
     число, которое можно пересчитать. Табак не трогает: его берут не в
     магазине, и ручную норму ему ставят сами.
  4. Правило норм становится «forecast»: страницы перестают подписывать норму
     «запас на 10 дней, потолок листа операторов».

Собранную заявку дня это не меняет (она — снимок); по расчёту соберётся
следующая. Поставить норму руками можно и после: ручная снова сильнее расчёта.

В историю норм ложится по записи на каждую снятую клетку — их сотни, и в
списке «История» они на время закроют прежние записи. --no-history снимает
нормы без этих записей: что было, остаётся в файле копии.

Запуск на сервере из /opt/ambar:
    PYTHONPATH=/opt/ambar venv/bin/python tools/norm_auto.py                    # что изменится
    PYTHONPATH=/opt/ambar venv/bin/python tools/norm_auto.py --only B2,B4       # только эти районы
    PYTHONPATH=/opt/ambar venv/bin/python tools/norm_auto.py --apply --as Имя   # снять ручные нормы
    PYTHONPATH=/opt/ambar venv/bin/python tools/norm_auto.py --rollback <копия.json> --as Имя
"""
import asyncio, json, sys, time
from datetime import datetime, timezone

RULE_NOTE = ("норма — расчёт программы: продажи района за восемь недель, день недели, "
             "ритм завозов и календарь праздников")


def _districts(sr, only) -> list:
    """Районы по кодам или id («B2,B4», «bbay»); пусто — все."""
    if not only:
        return list(sr.OFFICE_IDS)
    want = {str(x).strip().lower() for x in (only.split(",") if isinstance(only, str) else only) if str(x).strip()}
    by_code = {str(sr.OFFICE_CODES.get(o, "")).lower(): o for o in sr.OFFICE_IDS}
    out = [o for o in sr.OFFICE_IDS if o in want or sr.OFFICE_CODES.get(o, "").lower() in want]
    lost = sorted(w for w in want if w not in sr.OFFICE_IDS and w not in by_code)
    if lost:
        raise ValueError(f"нет таких районов: {', '.join(lost)}")
    return out


async def survey(db, sr, day: str = "", only=None) -> dict:
    """Что изменится, если снять ручные нормы: по клеткам и итогом."""
    import stock_value as sv
    import tobacco
    day = day or sr._biz_day()
    cat = sr._catalog()
    ids = _districts(sr, only)
    costs = await sv.cost_map()
    cost = lambda pid: float(costs.get(pid) or 0) or float(sr._price(cat.get(pid) or {}))
    fc = await sr._forecast(day)
    saved = await db.get_stock_norms()
    drop, zero, smoke, gone = [], [], [], []
    for key, v in sorted(saved.items()):
        o, _, pid = key.partition(":")
        if o not in ids:
            continue
        if pid not in cat:
            gone.append(key)                 # позиции уже нет в каталоге — не наше дело
            continue
        if tobacco.is_tobacco(cat[pid]):
            smoke.append(key)
            continue
        if not float(v or 0):
            zero.append(key)
            continue
        new = (((fc.get(o) or {}).get("cells") or {}).get(pid) or {}).get("norm") or 0
        drop.append((o, pid, sr._num(v), sr._num(new)))
    by = {}
    for o in ids:
        cells = (fc.get(o) or {}).get("cells") or {}
        was = now = was_aed = now_aed = 0.0
        for pid, p in cat.items():
            if tobacco.is_tobacco(p):
                continue
            fix = saved.get(f"{o}:{pid}")
            sug = float((cells.get(pid) or {}).get("norm") or 0)
            a = float(fix) if fix is not None else sug
            b = 0.0 if (fix is not None and not float(fix)) else sug
            was += a; was_aed += a * cost(pid)
            now += b; now_aed += b * cost(pid)
        by[o] = {"was": sr._num(was), "was_aed": round(was_aed), "now": sr._num(now), "now_aed": round(now_aed),
                 "cover": int((fc.get(o) or {}).get("cover") or 0)}
    return {"day": day, "districts": ids, "drop": drop, "zero": zero, "tobacco": smoke, "gone": gone, "by": by}


def _say_survey(sr, s: dict, say) -> None:
    code = lambda o: sr.OFFICE_CODES.get(o, o)
    say(f"расчёт на смену {s['day']}; районы: {', '.join(code(o) for o in s['districts'])}")
    up = sum(1 for _, _, a, b in s["drop"] if b > a)
    dn = sum(1 for _, _, a, b in s["drop"] if b < a)
    say(f"ручных норм снимется: {len(s['drop'])} — у {dn} норма станет меньше, у {up} больше, "
        f"у {len(s['drop']) - up - dn} та же")
    say(f"останутся ручными: нулей {len(s['zero'])}, табака {len(s['tobacco'])}"
        + (f", позиций вне каталога {len(s['gone'])}" if s["gone"] else ""))
    for o in s["districts"]:
        b = s["by"][o]
        say(f"  {code(o)}: норма {b['was']} ед / {b['was_aed']:,} AED → {b['now']} ед / {b['now_aed']:,} AED"
            f" · запас на {b['cover']} дн".replace(",", " "))
    t = lambda k: sum(s["by"][o][k] for o in s["districts"])
    say(f"  всего: {sr._num(t('was'))} ед / {t('was_aed'):,} AED → {sr._num(t('now'))} ед / {t('now_aed'):,} AED"
        .replace(",", " "))


async def run(db, sr, apply: bool, backup_dir: str = "/root", who: str = "", only=None,
              day: str = "", history: bool = True, say=print) -> dict:
    s = await survey(db, sr, day, only)
    _say_survey(sr, s, say)
    if not apply:
        say("пробный прогон: ничего не записано (--apply — снять ручные нормы)")
        return {"ok": True, "dry": True, **s}
    if not s["drop"]:
        say("снимать нечего: ручных норм больше нуля в этих районах нет")
        return {"ok": True, "nothing": True, **s}

    old = await db.get_stock_norms()
    rule = await db.stock_norm_rule_get()
    path = f"{backup_dir}/norms_auto_{time.strftime('%Y%m%d-%H%M%S')}.json"
    with open(path, "w") as f:
        json.dump({"norms": old, "rule": rule, "day": s["day"], "districts": s["districts"],
                   "dropped": [f"{o}:{pid}" for o, pid, _, _ in s["drop"]]},
                  f, ensure_ascii=False, default=str)
    say(f"копия прежних норм: {path}")

    done = []
    try:
        for o, pid, was, new in s["drop"]:
            await db.del_stock_norm(o, pid)
            done.append((o, pid, was, new))
    except Exception as e:                           # noqa: BLE001
        say(f"СНЯЛОСЬ НЕ ВСЁ ({len(done)} из {len(s['drop'])}): {e} — возвращаю")
        await _restore(db, sr, {f"{o}:{pid}": old[f"{o}:{pid}"] for o, pid, _, _ in done}, rule)
        return {"ok": False, "backup": path, **s}
    after = await db.get_stock_norms()
    left = [f"{o}:{pid}" for o, pid, _, _ in s["drop"] if f"{o}:{pid}" in after]
    lost = [k for k in old if k not in after and k not in {f"{o}:{pid}" for o, pid, _, _ in s["drop"]}]
    if left or lost:
        say(f"ЗАПИСАЛОСЬ НЕ ТАК (не снято {len(left)}, пропало лишних {len(lost)}) — возвращаю")
        await _restore(db, sr, old, rule)
        return {"ok": False, "backup": path, "left": left, "lost": lost, **s}

    # История норм — после того, как всё снято: запись о том, чего не было, хуже
    # её отсутствия. Тем же словом, что пишет «вернуть расчёт» у строки.
    if history:
        for o, pid, was, new in done:
            await sr.change_log("norm", pid, was, new, who, "reset", district=o)
    await db.stock_norm_rule_set({
        "kind": "forecast", "day": s["day"], "districts": s["districts"],
        "dropped": len(done), "kept_zero": len(s["zero"]), "note": RULE_NOTE,
        "at": datetime.now(timezone.utc).isoformat(), "by": 0})
    sr.base_drop()
    say(f"ручных норм снято: {len(done)}; правило норм — расчёт программы")
    return {"ok": True, "backup": path, **s}


async def _restore(db, sr, norms: dict, rule: dict) -> None:
    for key, v in (norms or {}).items():
        o, _, pid = key.partition(":")
        await db.set_stock_norm(o, pid, v, 0)
    await db.stock_norm_rule_set({k: v for k, v in (rule or {}).items() if k != "_id"})
    sr.base_drop()


async def rollback(db, sr, path: str, who: str = "", history: bool = True, say=print) -> dict:
    """Вернуть ручные нормы из копии. Нормы, поставленные руками после снятия,
    остаются как стоят: это решения новее копии."""
    data = json.load(open(path))
    norms = data.get("norms") or {}
    now = await db.get_stock_norms()
    back = [k for k in (data.get("dropped") or norms) if k in norms and k not in now]
    kept = [k for k in (data.get("dropped") or norms) if k in norms and k in now]
    for key in back:
        o, _, pid = key.partition(":")
        await db.set_stock_norm(o, pid, norms[key], 0)
        if history:
            await sr.change_log("norm", pid, None, sr._num(norms[key]), who, "hand", district=o)
    await db.stock_norm_rule_set({k: v for k, v in (data.get("rule") or {}).items() if k != "_id"})
    sr.base_drop()
    say(f"откат: вернул ручных норм {len(back)} и прежнее правило"
        + (f"; {len(kept)} клеток уже правили руками после снятия — оставил как стоят" if kept else ""))
    return {"ok": True, "back": back, "kept": kept}


def _arg(name: str) -> str:
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv and sys.argv.index(name) + 1 < len(sys.argv) else ""


async def main():
    sys.path.insert(0, "/opt/ambar")
    import db, stock_routes as sr
    await db.connect()
    who, history = _arg("--as"), "--no-history" not in sys.argv
    if "--rollback" in sys.argv:
        await rollback(db, sr, _arg("--rollback"), who=who, history=history)
        return
    res = await run(db, sr, apply="--apply" in sys.argv, who=who, only=_arg("--only") or None,
                    history=history)
    sys.exit(0 if res.get("ok") else 1)


if __name__ == "__main__":
    asyncio.run(main())
