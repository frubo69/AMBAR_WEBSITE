"""Сканер ревизии, STAR и водитель: пока камера стоит на коде, под окном прицела
видно название этой бутылки и район, на котором она числится (владелец, 10 дек
2026: «сделай еще чтобы во время ревизии я так же видел название и район»).

До 22 дек 2026 это была плашка под рамкой прежней камеры. С 22 дек сканер
ревизии — новый экран (пакет владельца «Сканер V2»): название, район и счёт
позиции стоят в карточке под окном прицела, и появляются они только после
ответа сервера. Тест держит то же требование на новом экране, в обеих
страницах одним сценарием.

Исполняем настоящий код страниц на стенде tools/aud_lens_stand.js: блок
сканера, SCAN (его _loop решает, новый это код, тот же или к нему вернулись),
api.js; камера («что в кадре»), сеть, часы — по команде теста.

  A. До первого кода в карточке «Наведите на код» и район ревизии; кода нет —
     через 3,5 с «Ищу код…», через 7 с «Не вижу код»; сигналов нет.
  B. Навели на бутылку района: пока сервер не ответил — «Проверяю…» и код, без
     названия; ответил — название, район и счёт позиции.
  C. Камеру держат: название стоит, подсказка поверх не ложится.
  D. Код читается не в каждом кадре — название не мигает, запрос один.
  E. Камеру отвели: название держится, пока не прошло SCAN.GAP_MS без кода,
     потом — подсказка.
  F. Навели снова на посчитанную: «Уже посчитана» и её название сразу, без
     запроса; у бутылки с другого района — откуда она.
  G. Не из реестра: «Нет в реестре» красным, названия и района нет.
  H. Ответ пришёл, когда камеру уже отвели: карточка ждала его — сигнал и
     плашка в ленте; отвели давно — плашка и счёт без сигнала. Навели на ту же
     ещё раз — название сразу.
  I. С одной бутылки сразу на бутылку другого района: пока про вторую нет
     ответа, названия первой нет; ответ — её название и её маршрут.
  J. Бутылка посчитана в прошлом подходе: название видно, «Учтена ранее».
  K. Запрос не дошёл: «Не сохранилось», названия нет.
  L. Нет названия позиции — стоит метка.
  M. Новый заход в сканер начинает с чистой памяти.
  P. Название с «&» и «<» не становится разметкой — в карточке, в ленте и в
     окне бутылки; район — своей строкой.
  Q. Списанная — название и район; убранная из реестра — «Нет в реестре».
  T. Остальные сканеры STAR: общие qrIdle и qrFlash на месте, сканер ревизии
     их не трогает.
  O. Вёрстка: карточка одна; полное название — в окне бутылки.

    python3 tools/test_aud_aim_name.py
"""
import json, os, re, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
СТРАНИЦА = {"star": os.environ.get("AMBAR_OWNER_PAGE") or os.path.join(ROOT, "owner", "index.html"),
            "driver": os.environ.get("AMBAR_DRIVER_PAGE") or os.path.join(ROOT, "driver", "index.html")}
FAIL = []


def eq(имя, дали, ждём):
    ок = дали == ждём
    print(("  ok  " if ок else "  FAIL") + f" {имя}: {дали!r}" + ("" if ок else f" ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


УЗЕЛ = r"""
const {makeStand} = require(process.argv[2]);
const ROOT = process.argv[3], role = process.argv[4], page = process.argv[5];
const O = {}, СБОЙ = [];
const пункт = async (имя, fn) => { try{ await fn(); }catch(e){ СБОЙ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 3).join(' | ')); } };
const новый = async o => { const S = makeStand({root: ROOT, role, page, ...(o || {})}); if(o && o.до) o.до(S); await S.open(); S.cues(); return S; };
const навести = async (S, c, ms) => { S.show(c); await S.run(ms || 500); const k = S.card(); S.away(); await S.run(1000); return k; };
const только_сканы = S => { S.net.only = c => c.m === 'POST' && c.name === '/scan'; };

(async () => {
  await пункт('A', async () => {
    const S = await новый(); O.A = []; const t0 = S.now();
    for(const t of [500, 2900, 200, 3300, 300, 3000]){ await S.run(t); O.A.push([S.now() - t0, S.card()]); }
    O.A_тихо = [S.cues(), S.sent().length, S.film()];
    S.show('r1'); await S.run(300); O.A_потом = S.card();
  });

  await пункт('B', async () => {
    const S = await новый(); только_сканы(S); S.net.lag = 1500;
    S.show('r1'); await S.run(1000); O.B_до = [S.card(), S.film(), S.cues()];
    await S.run(800); O.B_после = [S.card(), S.film(), S.cues()];
    // C. держат 12 секунд
    S.net.lag = 0; const c = [];
    for(let i = 0; i < 4; i++){ await S.run(3000); c.push(S.card()[1] + ' · ' + S.card()[3]); }
    O.C = [c, S.cues(), S.scans().length, S.document.querySelectorAll('.rs-verdict .rs-result').length];
  });

  await пункт('D', async () => {
    const S = await новый();
    for(let i = 0; i < 20; i++){ if(i % 2) S.away(); else S.show('r1'); await S.run(100); }       // код в каждом втором кадре
    O.D = [S.card(), S.cues(), S.scans().length];
    const вид = new Set();
    for(let i = 0; i < 24; i++){ if(i % 4) S.away(); else S.show('r1'); await S.run(100); вид.add(S.card()[1] + ' · ' + S.card()[3]); }   // в каждом четвёртом
    O.D.push([...вид], S.cues(), S.scans().length);
  });

  await пункт('E', async () => {
    const S = await новый(); S.show('r1'); await S.run(400); S.cues(); S.away();
    O.E = [S.eval('SCAN.GAP_MS')];
    await S.run(800); O.E.push(S.card()); await S.run(300); O.E.push(S.card(), S.cues());
  });

  await пункт('F', async () => {
    const S = await новый(); O.F = {};
    for(const c of ['r1', 'x1', 'w1', 'zz']){
      await навести(S, c); S.cues(); const n = S.sent().length;
      S.show(c); await S.run(200); const k = S.card(); await S.run(300);
      O.F[c] = [k, S.cues(), S.sent().length - n]; S.away(); await S.run(1000); }
  });

  await пункт('G', async () => {
    const S = await новый(); S.show('zz'); await S.run(400);
    O.G = [S.card(), S.one('.rs-verdict .rs-route') ? 'маршрут' : 'нет', S.total(), S.film()];
  });

  await пункт('H', async () => {
    let S = await новый(); только_сканы(S); S.net.lag = 2500;
    S.show('r1'); await S.run(300); S.away(); await S.run(1200); O.H_ждёт = [S.card(), S.film(), S.cues()];
    await S.run(1500); O.H_пришёл = [S.card(), S.film(), S.cues(), S.total()];
    S.net.lag = 0; const n = S.sent().length; S.show('r1'); await S.run(300); O.H_снова = [S.card(), S.cues(), S.sent().length - n];
    S = await новый(); только_сканы(S); S.net.lag = 5000;
    S.show('a1'); await S.run(300); S.away(); await S.run(3800); O.H_давно = [S.card()[1], S.film(), S.total()];
    await S.run(1500); O.H_тихо = [S.card()[1], S.film(), S.total(), S.cues()];
  });

  await пункт('I', async () => {
    const S = await новый(); S.show('r1'); await S.run(400); S.cues();
    только_сканы(S); S.net.lag = 1500; S.show('x1'); await S.run(700); O.I_до = [S.card(), S.cues()];
    await S.run(1200); O.I_после = [S.card(), S.cues()];
  });

  await пункт('J', async () => {
    const S = await новый({до: S => { S.srv.scan({code: 'r1', ses: 'прошлый', rid: 'прошлый'}); S.srv.scan({code: 'x1', ses: 'прошлый', rid: 'прошлый2'}); }});
    O.J = [S.total(), S.film()];
    S.show('r1'); await S.run(400); O.J.push(S.card(), S.cues(), S.scans().length); S.away(); await S.run(1000); S.cues();
    S.show('x1'); await S.run(400); O.J.push(S.card());
  });

  await пункт('K', async () => {
    const S = await новый(); только_сканы(S); S.net.down = 6; S.show('r1'); await S.run(7500);
    O.K = [S.card(), S.film()];
  });

  await пункт('L', async () => {
    const S = await новый(); S.show('n1'); await S.run(400); O.L = [S.card(), S.film()];
    S.pressChip(0, 'd'); O.L.push(S.panel());
  });

  await пункт('M', async () => {
    const S = await новый(); await навести(S, 'r1'); S.press('Вернуться к результату'); await S.run(900);
    S.eval('audScanOpen()'); await S.run(200); S.cues();
    O.M = [S.card(), S.film(), S.eval('SCAN.seen.size')]; const n = S.sent().length;
    S.show('r1'); await S.run(400); O.M.push(S.card(), S.sent().length - n, S.scans().at(-1).ses !== S.scans()[0].ses);
  });

  await пункт('P', async () => {
    const S = await новый({до: S => { S.srv.lines[0].name = 'Tom & <b>Jerry</b> <i>'; }});
    S.show('r1'); await S.run(400);
    const span = S.one('.rs-verdict .rs-line span'), chip = S.one('.rs-film .rs-chip span b'), res = S.one('.rs-verdict .rs-result');
    O.P = [span.innerHTML, span.children.length, S.txt(span), chip.innerHTML, chip.children.length];
    O.P_строки = [res.children.map(c => c.className), S.txt(res.querySelector('.rs-note')), !!res.querySelector('.rs-line .rs-note')];
    S.away(); await S.run(1000); S.pressChip(0, 'd'); const t = S.one('.rs-dialog #rs-title');
    O.P.push(t.innerHTML, t.children.length, S.warnings.length);
    // чужой район с «<» в названии района
    const T = await новый({до: S => { S.srv.homes.d3.name = 'Тре<u>тий'; }});
    T.show('x1'); await T.run(400); const r = T.one('.rs-verdict .rs-route');
    O.P_район = [T.card()[2], r.querySelectorAll('u').length, r.innerHTML.includes('&lt;u&gt;')];
  });

  await пункт('Q', async () => {
    const S = await новый(); O.Q = [await навести(S, 'w1'), await навести(S, 's1')];
    S.srv.reg = () => null;                               // код убрали из реестра
    O.Q.push(await навести(S, 'r9'));
  });

  await пункт('T', async () => {
    const S = makeStand({root: ROOT, role, page});
    O.T = role === 'star' ? ['function qrIdle(', 'function qrFlash(', 'function scanLive('].filter(x => !S.src.includes(x)) : [];
    O.T_сканер = ['qrIdle', 'qrFlash', 'qrTip', 'audHint', 'chk-name', 'scan-tip'].filter(x => S.lensSrc.includes(x));
  });

  console.log(JSON.stringify({O, СБОЙ}));
})().catch(e => { console.error(e); process.exit(1); });
"""


def узел(роль):
    with tempfile.TemporaryDirectory() as d:
        js = os.path.join(d, "s.js")
        open(js, "w", encoding="utf-8").write(УЗЕЛ)
        r = subprocess.run(["node", js, os.path.join(ROOT, "tools", "aud_lens_stand.js"), ROOT, роль, СТРАНИЦА[роль]],
                           capture_output=True, text=True, timeout=180)
    if r.returncode or not r.stdout.strip():
        print(r.stderr[-2500:])
        return None
    return json.loads(r.stdout.strip().splitlines()[-1])


НЕТ = ["neutral", "Наведите на код", "B4 Четвёртый", "Сканер ревизии", ""]
ИЩУ = ["neutral", "Ищу код…", "B4 Четвёртый", "Сканер ревизии", ""]
НЕ_ВИЖУ = ["neutral", "Не вижу код", "B4 Четвёртый", "Сканер ревизии", ""]
RED = "Red Label"
СВОЯ = ["ok", "Посчитана", "B4 Четвёртый", RED, "1 / 3"]
ЗВУК = ["hap:success", "tone:740"]
ПОВТОР = ["hap:light", "tone:523", "tone:523", "hap:light"]
МАРШРУТ = "Числилась B3 Третий → Найдена B4 Четвёртый"


def проверить(роль, R):
    O = R["O"]
    g = O.get
    print(f"\n══ {'STAR' if роль == 'star' else 'водитель'} ══")
    eq("сценарий дошёл до конца, ни один пункт не оборвался", R["СБОЙ"], [])

    eq("A. кода нет: «Наведите на код» с районом ревизии → с 3,5 с «Ищу код…» → с 7 с «Не вижу код»", g("A"),
       [[500, НЕТ], [3400, НЕТ], [3600, ИЩУ], [6900, ИЩУ], [7200, НЕ_ВИЖУ], [10200, НЕ_ВИЖУ]])
    eq("A. подсказки без сигналов, запросов и плашек", g("A_тихо"), [[], 1 if роль == "star" else 2, []])
    eq("A. после долгого поиска бутылка считается как обычно", g("A_потом"), СВОЯ)

    eq("B. сервер ещё не ответил: «Проверяю…» и код — названия нет, плашка без крестика, сигнала нет", g("B_до"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · r1", "В очереди"], [["neutral", "QR · r1", "Проверяю…", False]], []])
    eq("B. ответил: название, район, счёт позиции", g("B_после"), [СВОЯ, [["ok", RED, "Посчитана", True]], ЗВУК])
    eq("C. держат 12 с: название стоит, подсказка поверх не ложится, сигналов и запросов нет, карточка одна", g("C"),
       [["Посчитана · " + RED] * 4, [], 1, 1])
    eq("D. код в каждом втором кадре, потом в каждом четвёртом: название не мигает, запрос и сигнал один", g("D"),
       [СВОЯ, ЗВУК, 1, ["Посчитана · " + RED], [], 1])
    eq("E. отвели: 0,8 с название ещё стоит, после SCAN.GAP_MS — подсказка, без сигнала", g("E"), [900, СВОЯ, НЕТ, []])

    f = g("F") or {}
    eq("F. снова на посчитанную: «Уже посчитана» и название сразу, запроса нет", f.get("r1"),
       [["duplicate", "Уже посчитана", "Счёт не изменён", RED, "1 / 3"], ПОВТОР, 0])
    eq("F. снова на бутылку с другого района: видно, откуда она", f.get("x1"),
       [["duplicate", "Уже посчитана", "Счёт не изменён B3 → B4", RED, "2 / 3"], ПОВТОР, 0])
    eq("F. снова на списанную и на код не из реестра: их слово при них", [f.get("w1"), f.get("zz")],
       [[["duplicate", "Уже посчитана", "Счёт не изменён Была списана", RED, "3 / 3"], ПОВТОР, 0],
        [["duplicate", "Уже посчитана", "Счёт не изменён Нет в реестре", "QR · zz", ""], ПОВТОР, 0]])

    eq("G. не из реестра: красным, вместо названия код, района и маршрута нет, счёт района не тронут", g("G"),
       [["unknown", "Нет в реестре", "Счёт не изменён", "QR · zz", ""], "нет", "0 / 9", [["unknown", "QR · zz", "Нет в реестре", True]]])

    eq("H. отвели до ответа: карточка ждёт его", g("H_ждёт"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · r1", "В очереди"], [["neutral", "QR · r1", "Проверяю…", False]], []])
    eq("H. ответ пришёл: сигнал, плашка с названием, счёт; карточка вернулась к подсказке", g("H_пришёл"),
       [НЕТ, [["ok", RED, "Посчитана", True]], ЗВУК, "1 / 9"])
    eq("H. навели на ту же ещё раз — название сразу, без запроса", g("H_снова"),
       [["duplicate", "Уже посчитана", "Счёт не изменён", RED, "1 / 3"], ПОВТОР, 0])
    eq("H. отвели давно (ответ через 5 с): в карточке уже подсказка", g("H_давно"),
       ["Ищу код…", [["neutral", "QR · a1", "Проверяю…", False]], "0 / 9"])
    eq("H. ответ пришёл: плашка и счёт обновлены, сигнала нет, подсказка на месте", g("H_тихо"),
       ["Ищу код…", [["ok", "Absolut <1 ltr> & Co", "Посчитана", True]], "1 / 9", []])

    eq("I. сразу на вторую: пока про неё нет ответа — её код, названия первой нет, сигнала нет", g("I_до"),
       [["neutral", "Проверяю…", "Жду ответа", "QR · x1", "В очереди"], []])
    eq("I. ответ — её название и её маршрут", g("I_после"),
       [["other", "Другой район", МАРШРУТ, RED, "2 / 3"], ["hap:medium", "tone:784", "tone:1175", "hap:rigid"]])

    eq("J. посчитана в прошлом подходе: счёт загружен, название видно, «Учтена ранее»; запрос ушёл один", (g("J") or [])[:5],
       ["2 / 9", [["other", RED, "С другой точки", False]], ["duplicate", "Уже посчитана", "Учтена ранее", RED, "2 / 3"], ПОВТОР, 1])
    eq("J. бутылка другого района из прошлого подхода: название и откуда она", (g("J") or [None] * 6)[5],
       ["duplicate", "Уже посчитана", "Учтена ранее B3 → B4", RED, "2 / 3"])

    eq("K. запрос не дошёл: «Не сохранилось», названия нет — только код", g("K"),
       [["offline", "Не сохранилось", "Счёт не изменён", "QR · r1", "Повторить"], [["offline", "QR · r1", "Не сохранилось", False]]])
    eq("L. нет названия позиции — метка: в карточке, в ленте, в окне бутылки", g("L"),
       [["ok", "Посчитана", "Позиция целиком", "lbl#7", "1 / 1"], [["ok", "lbl#7", "Посчитана", True]],
        {"title": "lbl#7", "lines": ["Посчитана", "Метка lbl#7", "Код n1"], "buttons": ["Убрать скан"]}])
    eq("M. новый заход: подсказка, лента пуста, память камеры чистая; бутылка прошлого захода уходит запросом, метка захода новая", g("M"),
       [НЕТ, [], 0, ["duplicate", "Уже посчитана", "Учтена ранее", RED, "1 / 3"], 1, True])

    ИМЯ = "Tom &amp; &lt;b&gt;Jerry&lt;/b&gt; &lt;i&gt;"
    eq("P. название с «&» и «<» — текстом: в карточке, в ленте, в окне бутылки", g("P"),
       [ИМЯ, 0, "Tom & <b>Jerry</b> <i>", ИМЯ, 0, ИМЯ, 0, 0])
    eq("P. район — своей строкой между словом и названием", g("P_строки"), [["rs-status", "rs-note", "rs-line"], "B4 Четвёртый", False])
    eq("P. название чужого района с «<» — текстом", g("P_район"), ["Числилась B3 Тре<u>тий → Найдена B4 Четвёртый", 0, True])

    eq("Q. списанная и ушедшая с заказом — название и район; убранная из реестра — «Нет в реестре»", g("Q"),
       [["other", "Была списана", "Посчитана в B4", RED, "1 / 3"], ["other", "Ушла с заказом", "Посчитана в B4", "Absolut <1 ltr> & Co", "1 / 2"],
        ["unknown", "Нет в реестре", "Счёт не изменён", "QR · r9", ""]])
    eq("T. общие qrIdle, qrFlash и scanLive остальных сканеров на месте; сканер ревизии их и прежние плашки не трогает",
       [g("T"), g("T_сканер")], [[], []])


def main():
    for роль in ("star", "driver"):
        R = узел(роль)
        if R is None:
            FAIL.append(f"{роль}: узел не отработал")
            continue
        проверить(роль, R)

    print("\nO. Вёрстка")
    for роль, путь in СТРАНИЦА.items():
        src = open(путь, encoding="utf-8").read()
        eq(f"{роль}: не из реестра — красным", bool(re.search(r"#am-revision \.rs-phone \[data-tone=unknown\][^{]*\{--a:#ff8d8c", src)), True)
        eq(f"{роль}: карточка не гасится прозрачностью", bool(re.search(r"#am-revision \.rs-(?:result|line|status)[^{}]*\{[^}]*opacity", src)), False)
        eq(f"{роль}: полное название — в окне бутылки, с переносом",
           bool(re.search(r"#am-revision \.rs-dhead h2\{[^}]*overflow-wrap:anywhere", src)), True)

    print()
    if FAIL:
        print("НЕ ПРОШЛИ:", len(FAIL))
        for f in FAIL:
            print("  ·", f)
        sys.exit(1)
    print("всё прошло")


if __name__ == "__main__":
    main()
