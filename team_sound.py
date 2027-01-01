"""Сведение звука голосового и кружка: любая запись выходит одной громкости, без провалов и без треска.

Микрофон в браузере отдаёт звук как есть: у одного речь на −25 дБ, у другого на −65, у третьего первая
фраза записана на 20 дБ тише остальных, а всплеск уходит выше полной шкалы. Раньше сервер перекодировал
это без правки — тихую запись кодировщик добивал, и слушать её было нельзя. Теперь перед кодированием:

  замер    один проход ffmpeg: ход громкости записи (M по EBU R128, окно 0,4 с, шаг 0,1 с) — всей полосы
           и отдельно низа до 1,1 кГц: у голоса почти вся громкость внизу, у щелчка и шороха — нет;
           шум — отдельно, окнами по 50 мс: между словами слитной речи окну в 0,4 с не втиснуться,
           оно приняло бы за шум тихие согласные и хвосты слов, и подавитель срезал бы их;
  план     чистый расчёт: обычный уровень речи, ровное усиление до цели, поправка по фразам (тихую фразу
           голосом поднимаем, пока шум позволяет; щелчки и шорох не поднимаем; громкое опускаем),
           потолок на миг, нужно ли давить шум;
  цепочка  срез гула → ровное усиление → шумоподавление (если шум слышен) → кривая поправки →
           ограничитель пиков → AAC с запасом по качеству.

Расчёт не трогает ffmpeg и проверяется сам по себе: `plan(ход, низ) → {pre, dyn, nr, …}`.
Числа подобраны замерами на речи: тихой, шумной, с перегрузом, со всплеском, со сменой уровня.
"""
from __future__ import annotations

import math
import struct
import sys
from array import array

TARGET = -16.0        # LUFS: громкость готовой записи
CEIL = 5.0            # дБ: настолько миг может быть громче цели
GMAX = 50.0           # дБ: больше не усиливаем никогда — дальше один шум
UP = 10.0             # дБ: настолько подтягиваем тихую фразу, о которой мало что известно
UP_FAR = 30.0         # дБ: настолько — длинную чистую фразу голосом (первая фраза записана тише остальных)
REACH = 18.0          # дБ: звук тише обычной речи на столько считаем речью, только если он похож на голос
FAR = 45.0            # дБ: тише обычной речи на столько не ищем ничего
VOICE = 4.0           # дБ: у голоса вся полоса громче низа не больше чем на столько (у шороха — 6–17)
LONG = 10             # отметок: фраза от секунды — уже не случайный звук
SNR_OK = 18.0         # дБ: фраза настолько громче шума рядом с ней — её можно поднимать смело
NOISE_TOP = -36.0     # LUFS: выше этого шум под поднятой фразой не пускаем
KEEP = 6.0            # дБ: в этих пределах разницу между фразами убираем только наполовину — живая речь
HOLD = 3              # отметок: столько усиление фразы держится в паузе рядом с ней
LIMIT = -3.0          # дБ: потолок пиков перед кодированием: на щелчках кодировщик добавляет до 1,7 дБ
STEP = 0.1            # с: шаг хода громкости
RATE = 1000           # отсчётов в секунду в кривой усиления
NR_MAX = 8.0          # дБ: сильнее шум не давим — начнёт страдать речь
NR_FROM = -60.0       # LUFS: шум тише этого после усиления не слышен, не трогаем
NR_OVER = 2.0         # дБ: порог подавителя над шумом: ниже остаток «звенит», выше страдают тихие согласные
NR_LAG = 1200         # отсчётов: на столько шумоподавитель ffmpeg задерживает звук (48 кГц)

HEAD = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=mono,highpass=f=80:poles=2"
_PRINT = "ebur128=metadata=1,ametadata=mode=print:key=lavfi.r128.M:direct=1:file="
_RMS = "lavfi.astats.Overall.RMS_level"
_HUSH = ("asetnsamples=n=2400:p=0,astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,"
         "ametadata=mode=print:key=" + _RMS + ":direct=1:file=")
# Родной кодировщик AAC в обычном режиме на речи ошибается на 10–20 дБ в худших кадрах; в режиме fast
# при 192 кбит/с — не хуже 25–30 дБ (замер на ffmpeg сервера). Запись в две минуты — 2,9 МБ.
AAC = ["-c:a", "aac", "-aac_coder", "fast", "-b:a", "192k", "-ar", "48000", "-ac", "1"]


def meter(voice: bool, src: str = "[0:a:0]") -> str:
    """Граф замера: ход громкости всей полосы и короткие окна — в стандартный вывод ([full], [hush]), низ — в поток ошибок ([low])."""
    return (src + ("asetpts=N/SR/TB," if voice else "") + HEAD + ",asplit=3[snda][sndb][sndc];"
            "[snda]" + _PRINT + "-[full];[sndc]" + _HUSH + "-[hush];"
            "[sndb]lowpass=f=1100:poles=2,lowpass=f=1100:poles=2," + _PRINT + "/dev/stderr[low]")


def levels(text: bytes) -> list:
    """Вывод замера ffmpeg → ход громкости."""
    return [float(line.split(b"=", 1)[1]) for line in text.splitlines() if line.startswith(b"lavfi.r128.M=")]


def hush(text: bytes) -> float | None:
    """Вывод замера ffmpeg → уровень шума: самые тихие окна по 50 мс, без цифровой тишины."""
    key = _RMS.encode() + b"="
    marks = sorted(v for v in (float(line.split(b"=", 1)[1]) for line in text.splitlines() if line.startswith(key)) if v > -100)
    return _pct(marks, .05) if len(marks) >= 10 else None


def gated(marks) -> float | None:
    """Громкость записи целиком по BS.1770 из её хода: пороги −70 и −10 от среднего."""
    e = [10 ** (x / 10) for x in marks if x > -70]
    if not e:
        return None
    rel = sum(e) / len(e) / 10
    e = [v for v in e if v > rel]
    return 10 * math.log10(sum(e) / len(e))


def _smooth(v: list, sigma: float) -> list:
    r = int(3 * sigma) + 1
    w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-r, r + 1)]
    n, out = len(v), []
    for i in range(n):
        a = b = 0.0
        for k in range(-r, r + 1):
            j = min(n - 1, max(0, i + k))
            a += w[k + r] * v[j]
            b += w[k + r]
        out.append(a / b)
    return out


def _phrases(act: list) -> list:
    """Номер фразы у каждой отметки (−1 — пауза). Пауза короче полсекунды фразу не рвёт."""
    n, out, cur, gap = len(act), [-1] * len(act), -1, 99
    for i in range(n):
        if act[i]:
            if gap >= 5:
                cur += 1
            else:
                for j in range(i - gap, i):
                    out[j] = cur
            out[i], gap = cur, 0
        else:
            gap += 1
    return out


def _pct(v: list, q: float) -> float:
    return v[round(q * (len(v) - 1))]


def _keep(need: float) -> float:
    """Сколько из разницы с обычным уровнем убрать: первые KEEP дБ — наполовину, дальше — целиком."""
    a = abs(need)
    return math.copysign(max(0.0, a - KEEP) + min(a, KEEP) / 2, need)


def plan(m: list, low: list | None = None, noise: float | None = None) -> dict:
    """Ход громкости → что делать с записью.

    m — ход громкости всей полосы, low — низа (без него тихие фразы поднимаются по-старому, не больше UP),
    noise — шум по коротким окнам (без него — самое тихое место хода).
    pre — ровное усиление, дБ; dyn — поправка к нему на каждой отметке, дБ (None — не нужна);
    nr — (на сколько давить шум, уровень шума после усиления) или None; why — чем запись сочтена.
    """
    n = len(m)
    live = sorted(x for x in m if x > -100)                  # без цифровой тишины
    if len(live) < 2:
        return {"pre": 0.0, "dyn": None, "nr": None, "why": "тишина"}
    floor, top = _pct(live, .10), _pct(live, .95)
    if len(live) >= 12 and top - floor < 1.5:                # ровный шум, речи нет: не раздуваем
        return {"pre": min(0.0, TARGET - top), "dyn": None, "nr": None, "why": "шум", "floor": floor}
    loud = [x for x in live if x >= floor + 10]
    if len(loud) < 0.3 * len(live):                          # пауз почти нет: берём верхнюю половину
        loud = live[len(live) // 2:]
    ref = loud[len(loud) // 2]                               # обычный уровень речи; всплеск его не сдвинет
    main = [x for x in loud if x >= ref - 3]                 # если часть записи тише — равняемся на громкую часть
    ref = main[len(main) // 2]
    tone = None
    if low is not None:                                      # насколько вся полоса громче низа: у голоса — около нуля
        tone = [m[i] - low[i] if m[i] > -100 and i < len(low) else 99.0 for i in range(n)]
    gate, far = max(ref - REACH, floor + 6), max(ref - FAR, floor + 8)
    act = [m[i] >= gate or (tone is not None and m[i] >= far and tone[i] <= VOICE + 1) for i in range(n)]
    who, env, sigma = _phrases(act), [None] * n, 8.0
    for i in range(n):
        if who[i] < 0:
            continue
        a = b = 0.0
        for j in range(max(0, i - 24), min(n, i + 25)):      # уровень фразы вокруг отметки: своя фраза, не соседняя
            if act[j] and who[j] == who[i]:
                w = math.exp(-0.5 * ((i - j) / sigma) ** 2)
                a += w * 10 ** (m[j] / 10)
                b += w
        if b >= 3.0:                                         # короче трети секунды — щелчок, не фраза
            env[i] = 10 * math.log10(a / b)
    pre = TARGET - ref
    base = min(UP, max(3.0, 0.5 * (ref - floor - 12)))       # в шуме подтягиваем меньше: иначе он «дышит»
    spans = {}
    for i in range(n):
        if who[i] >= 0:
            spans.setdefault(who[i], []).append(i)
    want = [None] * n
    for idx in spans.values():
        mine = [i for i in idx if act[i]]
        voiced = None if tone is None else _pct(sorted(tone[i] for i in mine), .5) <= VOICE
        near = sorted(x for x in m[max(0, idx[0] - 15):idx[-1] + 16] if x > -100)
        hush = min(floor, _pct(near, .10))                   # шум рядом с фразой
        room = max(base, min(UP_FAR, NOISE_TOP - hush - pre))
        for i in idx:
            if env[i] is None:
                continue
            g = _keep(ref - env[i])
            if g > 0:                                        # вверх — только голос; смело — длинную чистую фразу
                if voiced is None:
                    g = min(g, base)
                elif not voiced:
                    g = 0.0
                else:
                    g = min(g, room if len(mine) >= LONG and env[i] - hush >= SNR_OK else base)
            want[i] = g
    known = [i for i in range(n) if want[i] is not None]
    if not known:
        want = [0.0] * n
    else:                                                    # в паузе — меньшее из усилений соседних фраз
        first, last = known[0], known[-1]
        for i in range(first):
            want[i] = want[first] if first - i <= HOLD else min(want[first], 0.0)
        for i in range(last + 1, n):
            want[i] = want[last] if i - last <= HOLD else min(want[last], 0.0)
        for a, b in zip(known, known[1:]):
            lo = min(want[a], want[b])
            for i in range(a + 1, b):
                want[i] = want[a] if i - a <= HOLD else want[b] if b - i <= HOLD else lo
    flat = _smooth(want, 2.0)

    def cap(pre):
        """Поправка с потолком на миг: громкое место опускаем вместе с его краями, плавно."""
        top = [TARGET + CEIL - x - pre if x > -100 else 99.0 for x in m]
        top = [min(top[max(0, i - 2):i + 3]) for i in range(n)]
        cut = [min(d, t) for d, t in zip(flat, top)]
        return [min(a, b) for a, b in zip(_smooth(cut, 1.5), cut)]

    dyn = cap(pre)
    for _ in range(2):                                       # подогнать громкость целиком к цели
        got = gated([x + pre + d for x, d in zip(m, dyn)])
        if got is None:
            break
        pre += TARGET - got
        dyn = cap(pre)
    pre = min(pre, GMAX - max(dyn))
    out = {"pre": pre, "dyn": dyn, "nr": None, "why": "речь", "floor": floor, "ref": ref, "up": base}
    noise = floor if noise is None else min(floor, noise)
    if noise > -95 and n >= 10:                              # шум настоящий, не цифровая тишина; запись от секунды
        depth = min(NR_MAX, noise + pre - NR_FROM)
        if depth >= 3:
            # Порог чуть выше шума — остаток ровный, без «звона»; но не ближе 22 дБ к речи — её не трогаем.
            out["nr"] = (depth, max(-80.0, min(noise + pre + NR_OVER, TARGET - 22)))
    if max(dyn) - min(dyn) < 0.5:                            # поправка ничего не меняет
        out["pre"], out["dyn"] = pre + sum(dyn) / n, None
    return out


def curve(dyn: list) -> bytes:
    """Кривая поправки файлом WAV: усиление в разах, RATE отсчётов в секунду.

    Отметка k хода громкости описывает окно с серединой на 0,1·(k−1) с; между отметками — прямая в дБ.
    """
    n = len(dyn)
    pts = [dyn[min(n - 1, j + 1)] for j in range(n)] + [dyn[-1]] * 12       # pts[j] — поправка в момент 0,1·j
    per, out = int(RATE * STEP), array("f")
    for j in range(len(pts) - 1):
        a, b = pts[j], pts[j + 1]
        out.extend(10 ** ((a + (b - a) * k / per) / 20) for k in range(per))
    if sys.byteorder == "big":
        out.byteswap()
    raw = out.tobytes()
    return (b"RIFF" + struct.pack("<I", 36 + len(raw)) + b"WAVEfmt "
            + struct.pack("<IHHIIHH", 16, 3, 1, RATE, RATE * 4, 4, 32) + b"data" + struct.pack("<I", len(raw)) + raw)


def chain(p: dict, voice: bool, src: str = "[0:a:0]", gain: str = "[1:a]") -> str:
    """Граф фильтров ffmpeg от дорожки `src` до метки [snd]. `gain` — вход с кривой, когда она есть."""
    a = src + ("asetpts=N/SR/TB," if voice else "") + HEAD + f",volume={p['pre']:.2f}dB"
    if p.get("nr"):
        depth, floor = p["nr"]
        # Фильтр задерживает звук на 25 мс: срезаем столько же в начале и возвращаем время на место.
        # Последние 25 мс записи при этом пропадают; добавлять тишину в конец (apad) нельзя —
        # с кружком, где картинка перекодируется, ffmpeg 8 на такой цепочке зависает.
        a += (f",afftdn=nr={depth:.1f}:nf={floor:.1f}:nt=w,"
              f"atrim=start_sample={NR_LAG},asetpts=PTS-{NR_LAG}/SR/TB")
    tail = f"alimiter=limit={10 ** (LIMIT / 20):.4f}:attack=5:release=80:level=0:latency=1[snd]"
    if p.get("dyn") is None:
        return a + "," + tail
    return (a + "[snd0];" + gain + "aresample=48000,aformat=sample_fmts=fltp:channel_layouts=mono[snd1];"
            "[snd0][snd1]amultiply," + tail)
