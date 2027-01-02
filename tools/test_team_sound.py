"""Звук голосовых и кружков в «Связи»: сведение на сервере и запись без усиления браузера (31 дек 2026).

Владелец: «что то прям ужаснейшее со звуком происходит что в голосовых что в кружках», «как будто
уже только к концу голосового оно только поняло что ему надо записываться начинать». Причина была
в двух местах, оба здесь под сторожем: страница просила у браузера самоусиление микрофона (оно
добавляет громкость уже по ходу записи), а сервер перекодировал звук как есть.

  А. расчёт (team_sound.plan) на придуманных рядах отметок громкости, без ffmpeg: что считать речью,
     что поднимать, что опускать, чего не трогать, где предел;
  Б. кривая поправки, граф ffmpeg и кодировщик: curve, meter, chain, AAC, levels, gated;
  В. настоящий приём (team_files._voice, _round) на записях, собранных тут же ffmpeg: тон с обертонами
     и шум, ничьей речи нет;
  Г. страница: запрос микрофона, сборка WAV из кусков записи и столбики уровня — настоящим кодом
     собранного модуля в node; сборка сходится с vendor/;
  Е. пределы: крошечный файл с миллионами кадров не съедает память, кадров в кружке не больше, чем
     бывает, записи разбираются в своих двух потоках и по одной на человека;
  Д. порчи: каждая ломает одно правило. Испорченный файл лежит в своей папке и подменяет настоящий
     в отдельном процессе; поймана — только если провален пункт, а не упал сам прогон.

    python3 tools/test_team_sound.py [--без-порч] [--часть=АБ] [--порча=слово из названия]
"""
import asyncio, gc, json, math, os, re, resource, shutil, struct, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
if os.environ.get("TEAM_TEST_BROKEN"):                             # испорченные файлы — раньше настоящих
    sys.path.insert(0, os.environ["TEAM_TEST_BROKEN"])
import dotenv, dotenv.main                                         # noqa: E402
dotenv.load_dotenv = dotenv.main.load_dotenv = lambda *a, **k: False       # имена и ключи из .env тесту не нужны
for _k in ("AMBAR_SENIOR_STAR_IDS", "AMBAR_DEVICE_IDS", "AMBAR_TEST_IDS", "AMBAR_TEST_OPERATOR_IDS", "PROMO_BOT_TOKEN",
           "AMBAR_GEO_BOT_TOKEN", "AMBAR_TEST_DRIVER_IDS", "CALL_KEY_ALIASES", "AMBAR_TEAM_INVITE_ONLY"):
    os.environ[_k] = ""
os.environ.update(MONGO_URI="", BOT_TOKEN="111:test", SUPPORT_BOT_TOKEN="222:test", DRIVER_BOT_TOKEN="333:drv",
                  OPERATOR_BOT_TOKEN="444:op", AMBAR_OWNER_BOT_TOKEN="555:own", AMBAR_OWNER_IDS="700001",
                  AMBAR_MANAGER_IDS="", OPERATOR_IDS="", AMBAR_OPERATOR_IDS="", AMBAR_DRIVER_IDS="")
import logging                                                     # noqa: E402
logging.disable(logging.CRITICAL)                                  # сбой расчёта сервер пишет в журнал — здесь он нарочный
import team_sound as S                                             # noqa: E402
import team_files as tf                                            # noqa: E402
import build_team_ui as B                                          # noqa: E402
# Сборщик мог приехать испорченной копией из чужой папки: пакет и связку он берёт настоящие.
B.ROOT = Path(ROOT)
B.SRC, B.OUT = B.ROOT / "team_ui", B.ROOT / "vendor" / "ambar-team.js"
B.PKG = B.SRC / "pkg"

FAIL, ВСЕГО, ТИХО = [], [0], [False]
ПОРЧЕНО = bool(os.environ.get("TEAM_TEST_BROKEN"))


def eq(имя, дали, ждём):
    ок = дали == ждём
    if not ТИХО[0]:
        ВСЕГО[0] += 1
        print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
    if not ок:
        FAIL.append(имя)


def чек(имя, счёт, ждём=True):
    """Пункт, который считается на месте. Обрыв расчёта — провал пункта, а не прогона."""
    try:
        дали = счёт()
    except Exception as e:                                         # noqa: BLE001
        дали = f"обрыв: {type(e).__name__}: {e}"[:200]
    eq(имя, дали, ждём)


def в(x, a, b):
    """Число в пределах — True; иначе само число: в провале видно, что вышло."""
    return True if a <= x <= b else round(x, 2)


def раздел(t):
    if not ТИХО[0]:
        print("\n" + t)


# ── А. расчёт ────────────────────────────────────────────────────────────────
def громкость(отметки):
    """Громкость записи по её ходу — свой счёт по BS.1770 (пороги −70 и −10 от среднего), не из team_sound."""
    e = [10 ** (x / 10) for x in отметки if x > -70]
    порог = sum(e) / len(e) / 10
    e = [v for v in e if v > порог]
    return 10 * math.log10(sum(e) / len(e))


def ряд(*куски):
    """Ход громкости из кусков (отметок, уровень, насколько вся полоса громче низа[, размах]) →
    (ход, низ, границы кусков). У голоса полоса громче низа на полдецибела, у шума и шороха — на 6–15."""
    m, low, где = [], [], []
    for k in куски:
        n, ур, тон = k[:3]
        размах = k[3] if len(k) > 3 else 0.0
        где.append((len(m), len(m) + n))
        for i in range(n):
            x = ур + размах * math.sin(i * 1.7)
            m.append(round(x, 2))
            low.append(round(x - тон, 2))
    return m, low, где


class Случай:
    """Запись из кусков и её план."""
    def __init__(self, *куски, низ=True):
        self.m, self.low, self.где = ряд(*куски)
        try:
            p = S.plan(self.m, self.low if низ else None)
        except Exception as e:                                     # noqa: BLE001
            p = {"why": f"обрыв: {type(e).__name__}"}
        self.p = p if isinstance(p, dict) else {}
        self.pre, self.dyn, self.nr, self.why = (self.p.get(k) for k in ("pre", "dyn", "nr", "why"))

    def d(self, k):
        """Поправка на куске k; нет кривой — нули."""
        a, b = self.где[k]
        return [0.0] * (b - a) if self.dyn is None else list(self.dyn[a:b])

    def вверх(self, k):
        return max(self.d(k))

    def после(self, k):
        """Средний уровень куска после сведения."""
        a, b = self.где[k]
        return sum(self.m[a:b]) / (b - a) + sum(self.d(k)) / (b - a) + self.pre

    def итог(self):
        return громкость([x + self.pre + y for x, y in zip(self.m, self.dyn or [0.0] * len(self.m))])

    def миг(self):
        return max(x + self.pre + y for x, y in zip(self.m, self.dyn or [0.0] * len(self.m)))

    def nr1(self):
        return None if self.nr is None else tuple(round(v, 1) for v in self.nr)


ШУМ = (8, -78.0, 6.2)                # пауза: шум комнаты
РЕЧЬ = (60, -37.0, 0.6, 2.0)
РЕЧЬ2 = (40, -37.0, 0.6, 2.0)


def расчёт():
    раздел("А. Расчёт: что делать с записью")
    c = Случай(ШУМ, (60, -52.0, 0.6, 2.0), ШУМ, (50, -52.0, 0.6, 2.0), ШУМ)
    eq("тихая речь (−52): сочтена речью, поправка по фразам не нужна", (c.why, c.dyn), ("речь", None))
    чек("…и ровным усилением выходит на −16", lambda: (в(c.итог(), -16.3, -15.7), в(c.pre, 35.0, 36.5)), (True, True))

    # Первая фраза записана на 21 дБ тише остальных — то, на что жаловался владелец.
    п = Случай(ШУМ, (30, -58.0, 0.6, 1.5), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ)
    чек("первая фраза голосом на 21 дБ тише — поднята не меньше чем на 12", lambda: в(min(п.d(1)), 12, 19))
    чек("остальная речь при этом не тронута", lambda: в(max(abs(x) for x in п.d(3) + п.d(5)), 0, 0.5))
    чек("после сведения первая фраза тише остального не больше чем на 4 дБ", lambda: в(п.после(3) - п.после(1), 0, 4))
    чек("подъём держится от первой до последней отметки фразы, плато не короче её самой",
        lambda: (в(п.d(1)[0], 15, 19), в(п.d(1)[-1], 15, 19), в(sum(1 for x in п.dyn if x >= max(п.dyn) - 1), 27, 31)),
        (True, True, True))
    чек("усиление фразы держится в паузе рядом с ней", lambda: в(п.d(2)[0], 13, 19))
    ш = Случай(ШУМ, (30, -58.0, 0.6, 1.5), (20, -78.0, 6.2), РЕЧЬ, ШУМ)
    чек("а в длинной паузе шум не поднят: там меньшее из усилений соседних фраз",
        lambda: в(max(abs(x) for x in ш.d(2)[10:]), 0, 0.5))
    н = Случай(ШУМ, (30, -58.0, 9.0, 1.5), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ)
    чек("та же фраза не голосом (полоса громче низа на 9 дБ) — не поднята", lambda: в(н.вверх(1), -0.5, 0.5))
    ч = Случай(ШУМ, РЕЧЬ, (6, -78.0, 6.2), (15, -50.0, 8.0, 1.0), (10, -78.0, 6.2), РЕЧЬ, ШУМ)
    чек("шорох рядом с речью (1,5 с, на 13 дБ тише) не поднят", lambda: в(ч.вверх(3), -0.5, 0.5))
    ч = Случай(ШУМ, РЕЧЬ, (6, -78.0, 6.2), (3, -52.0, 15.0), (10, -78.0, 6.2), РЕЧЬ, ШУМ)
    чек("щелчок в паузе не поднят", lambda: в(ч.вверх(3), -0.5, 0.5))
    ч = Случай(ШУМ, РЕЧЬ, ШУМ, (2, -52.0, 0.6), (10, -78.0, 6.2), РЕЧЬ, ШУМ)
    чек("звук голосом короче трети секунды — не фраза", lambda: в(ч.вверх(3), -0.5, 0.5))
    к = Случай(ШУМ, (6, -58.0, 0.6), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ)
    чек("тихая фраза голосом короче секунды — не больше UP", lambda: в(к.вверх(1), 5, 10.05))
    к = Случай(ШУМ, (6, -58.0, 0.6), (3, -78.0, 6.2), (6, -58.0, 0.6), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ)
    чек("запинка в 0,3 с фразу не рвёт: обе половины подняты смело", lambda: (в(к.вверх(1), 15, 19), в(к.вверх(3), 15, 19)),
        (True, True))
    к = Случай(ШУМ, (6, -58.0, 0.6), (6, -78.0, 6.2), (6, -58.0, 0.6), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ)
    чек("а пауза в 0,6 с — рвёт: две короткие фразы, не больше UP", lambda: (в(к.вверх(1), 5, 10.05), в(к.вверх(3), 5, 10.05)),
        (True, True))
    к = Случай((8, -70.0, 6.2), (30, -58.0, 0.6, 1.0), (10, -70.0, 6.2), РЕЧЬ, (8, -70.0, 6.2), РЕЧЬ2, (8, -70.0, 6.2))
    чек("тихая фраза в шуме (ближе 18 дБ к нему) — не больше UP", lambda: в(к.вверх(1), 5, 10.05))
    к = Случай((8, -92.0, 6.2), (30, -70.0, 0.6, 1.0), (10, -92.0, 6.2), (60, -30.0, 0.6, 2.0), (8, -92.0, 6.2),
               (40, -30.0, 0.6, 2.0), (8, -92.0, 6.2))
    чек("фраза на 40 дБ тише — не больше UP_FAR", lambda: в(к.вверх(1), 29, 30.05))
    к = Случай((8, -90.0, 6.2), (20, -80.0, 0.6, 0.5), (10, -90.0, 6.2), (60, -30.0, 0.6, 2.0), (8, -90.0, 6.2))
    чек("тише обычной речи на 50 дБ не ищем ничего", lambda: в(к.вверх(1), -0.5, 0.5))
    к = Случай(ШУМ, (30, -52.0, 0.6, 1.5), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ, низ=False)
    к2 = Случай(ШУМ, (30, -58.0, 0.6, 1.5), (10, -78.0, 6.2), РЕЧЬ, ШУМ, РЕЧЬ2, ШУМ, низ=False)
    чек("без замера низа: тише на 15 дБ — не больше UP, тише на 21 — не речь",
        lambda: (в(к.вверх(1), 8, 10.05), в(к2.вверх(1), -0.5, 0.5)), (True, True))
    к = Случай((8, -57.0, 6.2), (30, -47.0, 0.6, 0.5), (10, -57.0, 6.2), (60, -37.0, 0.6, 1.0), (8, -57.0, 6.2),
               (40, -37.0, 0.6, 1.0), (8, -57.0, 6.2))
    чек("в шумной записи тихую фразу подтягиваем меньше: шум иначе «дышит»", lambda: в(к.вверх(1), 3.5, 4.5))
    к = Случай(ШУМ, (50, -37.0, 0.6, 0.2), ШУМ, (50, -41.0, 0.6, 0.2), ШУМ)
    чек("первые 6 дБ разницы убираем наполовину: фраза тише на 4 поднята на 2", lambda: в(к.вверх(3), 1.8, 2.2))
    г = Случай(ШУМ, (60, -37.0, 0.6, 1.0), (10, -78.0, 6.2), (20, -27.0, 0.6, 1.0), (10, -78.0, 6.2), (60, -37.0, 0.6, 1.0), ШУМ)
    чек("громкая фраза (на 10 дБ) опущена, но остаётся громче остального на 2–4 дБ", lambda: в(г.после(3) - г.после(1), 2, 4))
    т = Случай(ШУМ, (100, -58.0, 0.6, 1.5), (10, -78.0, 6.2), РЕЧЬ2, ШУМ)
    чек("с поправкой по фразам запись целиком тоже выходит на −16",
        lambda: (в(п.итог(), -16.3, -15.7), в(г.итог(), -16.3, -15.7), в(т.итог(), -16.3, -15.7)), (True, True, True))

    в1 = Случай(ШУМ, (50, -37.0, 0.6, 2.0), (8, -12.0, 0.6), (50, -37.0, 0.6, 2.0), ШУМ)
    чек("всплеск внутри речи (на 25 дБ громче) опущен", lambda: (в(в1.миг(), -40, -10.95), в(max(в1.d(2)), -30, -15)), (True, True))
    чек("речь в стороне от него не тронута", lambda: в(max(abs(x) for x in в1.d(1)[:20] + в1.d(3)[-20:]), 0, 0.6))
    в2 = Случай(ШУМ, (50, -37.0, 0.6, 2.0), (2, -10.0, 0.6), (50, -37.0, 0.6, 2.0), ШУМ)
    чек("короткий миг (0,2 с) — не громче цели больше чем на 5 дБ", lambda: в(в2.миг(), -40, -10.95))

    ш = Случай((80, -60.0, 6.2, 0.3))
    eq("ровный шум без речи: «шум», не усиливаем и не давим", (ш.why, ш.pre, ш.dyn, ш.nr), ("шум", 0.0, None, None))
    ш = Случай((80, -10.0, 6.2, 0.3))
    чек("громкий ровный шум опускаем до цели", lambda: (ш.why, в(ш.pre, -6.6, -6.0), ш.dyn), ("шум", True, None))
    for имя, m in (("пустой замер", []), ("цифровая тишина", [-120.7] * 50), ("одна живая отметка", [-120.7] * 20 + [-40.0])):
        чек(f"{имя} — «тишина», усиления нет", lambda m=m: tuple(S.plan(m).get(k) for k in ("why", "pre", "dyn", "nr")),
            ("тишина", 0.0, None, None))

    к = Случай((8, -99.0, 6.2), (30, -88.0, 0.6, 1.0), (10, -99.0, 6.2), (60, -70.0, 0.6, 1.0), (8, -99.0, 6.2))
    к2 = Случай((8, -99.0, 6.2), (60, -80.0, 0.6, 1.0), (8, -99.0, 6.2))
    чек("больше GMAX не усиливаем ни в одном месте записи",
        lambda: (в(к.pre + max(к.dyn), 49.5, 50.0001), в(к2.pre, 49.5, 50.0001), к2.dyn), (True, True, None))

    eq("шум после усиления слышен — давим на NR_MAX, порог не ближе 22 дБ к речи",
       (Случай(ШУМ, (60, -52.0, 0.6, 2.0), ШУМ).nr1(), Случай((8, -60.0, 6.2), (60, -40.0, 0.6, 2.0), (8, -60.0, 6.2)).nr1()),
       ((8.0, -40.1), (8.0, -38.0)))
    eq("шум едва слышен — давим на столько, на сколько он выше порога слышимости",
       Случай((8, -69.0, 6.2), (60, -30.0, 0.6, 2.0), (8, -69.0, 6.2)).nr1(), (4.9, -53.1))
    eq("шум после усиления не слышен — не трогаем", Случай((8, -90.0, 6.2), (60, -30.0, 0.6, 2.0), (8, -90.0, 6.2)).nr, None)
    eq("запись короче секунды шумоподавителю не отдаём",
       (Случай((3, -60.0, 6.2), (6, -40.0, 0.6, 1.0)).nr, Случай((3, -60.0, 6.2), (7, -40.0, 0.6, 1.0)).nr1()), (None, (8.0, -38.0)))
    # Слитная речь: пауз длиннее слова нет, и самое тихое место хода — не шум, а тихая речь.
    с = Случай((60, -24.0, 0.6, 5.0))
    чек("слитная речь: шум берём из коротких окон, а не из самого тихого места речи",
        lambda: (с.nr1(), в(S.plan(с.m, с.low, -60.0)["nr"][1], -55, -50), в(S.plan(с.m, с.low, -60.0)["nr"][0], 4, 7),
                 S.plan(с.m, с.low, -75.0)["nr"]), ((8.0, -38.0), True, True, None))
    чек("короткие окна громче самого тихого места — верим месту",
        lambda: S.plan(*ряд(ШУМ, (60, -52.0, 0.6, 2.0), ШУМ)[:2], -50.0)["nr"] == S.plan(*ряд(ШУМ, (60, -52.0, 0.6, 2.0), ШУМ)[:2])["nr"])
    eq("в паузах цифровая тишина — давить нечего", Случай((8, -97.0, 6.2), (60, -62.0, 0.6, 2.0), (8, -97.0, 6.2)).nr, None)

    к = Случай(ШУМ, (50, -37.0, 0.6, 0.2), ШУМ, (50, -37.6, 0.6, 0.2), ШУМ)
    к2 = Случай(ШУМ, (50, -37.0, 0.6, 0.2), ШУМ, (50, -41.0, 0.6, 0.2), ШУМ)
    чек("поправка с размахом меньше 0,5 дБ — одним числом, больше — кривой на каждую отметку",
        lambda: (к.dyn, len(к2.dyn) == len(к2.m), в(max(к2.dyn) - min(к2.dyn), 0.5, 3)), (None, True, True))


# ── Б. кривая, граф, кодировщик ──────────────────────────────────────────────
def граф():
    раздел("Б. Кривая поправки, граф ffmpeg, кодировщик")
    чек("громкость записи по ходу: тихое и паузы в счёт не идут",
        lambda: (round(S.gated([-20.0] * 10), 2), round(S.gated([-20.0] * 10 + [-45.0] * 10 + [-90.0] * 30), 2), S.gated([-80.0] * 5),
                 S.gated([])), (-20.0, -20.0, None, None))
    чек("ход громкости читается из вывода ffmpeg",
        lambda: S.levels(b"frame:0    pts:0\nlavfi.r128.M=-23.5\nframe:1    pts:4800\nlavfi.r128.M=-120.691\nlavfi.r128.I=-70.0\n"),
        [-23.5, -120.691])
    окна = b"".join(b"frame:%d pts:0\nlavfi.r128.M=-20.0\nlavfi.astats.Overall.RMS_level=%s\n" % (i, x)
                    for i, x in enumerate([b"-inf"] * 5 + [b"-180.5"] * 5 + [b"-64.0"] * 6 + [b"-25.0"] * 54))
    чек("шум — по самым тихим коротким окнам, цифровая тишина не в счёт; окон мало — не знаем",
        lambda: (S.hush(окна), S.hush(b"lavfi.astats.Overall.RMS_level=-64.0\n" * 9), S.levels(окна) == [-20.0] * 70), (-64.0, None, True))

    dyn = [0.0, 6.0206, 6.0206, 0.0, -6.0206]
    raw = S.curve(dyn)
    чек("кривая — WAV: один канал, вещественные 32 бита, 1000 отсчётов в секунду",
        lambda: (raw[:4], raw[8:16], struct.unpack("<IHHIIHH", raw[16:36]), raw[36:40], struct.unpack("<I", raw[40:44])[0] == len(raw) - 44,
                 struct.unpack("<I", raw[4:8])[0] == len(raw) - 8), (b"RIFF", b"WAVEfmt ", (16, 3, 1, 1000, 4000, 4, 32), b"data", True, True))
    s = struct.unpack(f"<{(len(raw) - 44) // 4}f", raw[44:]) if len(raw) > 44 else ()
    чек("длина кривой — по отметкам, с запасом на хвост записи", lambda: len(s), (len(dyn) + 11) * 100)
    чек("отметка описывает окно, которое кончается на ней: кривая идёт на отметку раньше, в разах, между отметками — плавно",
        lambda: (round(s[0], 3), round(s[100], 3), round(s[150], 3), round(s[200], 3), round(s[300], 3), round(s[-1], 3)),
        (2.0, 2.0, 1.414, 1.0, 0.5, 0.5))

    m = S.meter(True)
    чек("замер голосового: время записи выправлено, срез гула, вся полоса и низ до 1,1 кГц",
        lambda: (m.startswith("[0:a:0]asetpts=N/SR/TB,aformat="), m.count("asetpts"), m.count("highpass=f=80:poles=2"),
                 m.count("lowpass=f=1100"), m.count("ebur128=metadata=1"), m.count("file=-[full]"), m.count("file=/dev/stderr[low]")),
        (True, 1, 1, 2, 2, 1, 1))
    чек("и короткие окна по 50 мс — той же полосы, туда же, где её ход",
        lambda: (m.count("[sndc]asetnsamples=n=2400:p=0,astats=metadata=1:reset=1:"), m.count("RMS_level:direct=1:file=-[hush]")), (1, 1))
    чек("замер кружка: время звука не трогаем — он идёт в ногу с картинкой",
        lambda: (S.meter(False).count("asetpts"), S.meter(False, "[0:a:1]").startswith("[0:a:1]aformat=")), (0, True))

    план = {"pre": 12.345, "dyn": None, "nr": None}
    виды = {(v, d, n): S.chain({**план, "dyn": [0.0, 1.0] if d else None, "nr": (8.0, -38.0) if n else None}, v)
            for v in (True, False) for d in (True, False) for n in (True, False)}
    чек("граф: срез гула 80 Гц, ровное усиление, ограничитель пиков −3 дБ — в каждом виде, выход один",
        lambda: sorted({(g.count("highpass=f=80:poles=2"), g.count("volume=12.35dB"), g.count("alimiter=limit=0.7079:"),
                         g.endswith("[snd]"), g.count("[snd]")) for g in виды.values()}), [(1, 1, 1, True, 1)])
    чек("время выправляется только у голосового", lambda: sorted({(v, g.count("asetpts=N/SR/TB")) for (v, _, _), g in виды.items()}),
        [(False, 0), (True, 1)])
    чек("кривая умножается на звук, только когда она есть",
        lambda: sorted({(d, g.count("amultiply"), g.count("[1:a]aresample=48000"), g.count("[snd0]")) for (_, d, _), g in виды.items()}),
        [(False, 0, 0, 0), (True, 1, 1, 2)])
    чек("шумоподавитель и срез его задержки — только когда шум давим",
        lambda: sorted({(n, g.count("afftdn=nr=8.0:nf=-38.0:nt=w"), g.count("atrim=start_sample=1200"), g.count("asetpts=PTS-1200/SR/TB"))
                        for (_, _, n), g in виды.items()}), [(False, 0, 0, 0), (True, 1, 1, 1)])
    чек("тишину в конец не добавляем нигде: с ней ffmpeg 8 на кружке зависает",
        lambda: [k for k, g in виды.items() if "apad" in g] + (["замер"] if "apad" in S.meter(True) + S.meter(False) else []), [])
    чек("порядок: усиление → шумоподавление → кривая → ограничитель",
        lambda: [виды[(True, True, True)].index(x) for x in ("volume=", "afftdn=", "amultiply", "alimiter=")] ==
        sorted(виды[(True, True, True)].index(x) for x in ("volume=", "afftdn=", "amultiply", "alimiter=")))
    eq("кодировщик: AAC в точном режиме, 192 кбит/с, 48 кГц, один канал",
       S.AAC, ["-c:a", "aac", "-aac_coder", "fast", "-b:a", "192k", "-ar", "48000", "-ac", "1"])


# ── В. настоящий приём ───────────────────────────────────────────────────────
# «Голос»: тон 130 Гц с обертонами, слоги 3,3 раза в секунду. Почти вся его громкость ниже 1,1 кГц — как у речи.
ГОЛОС = ("0.25*(sin(2*PI*130*t)+sin(2*PI*260*t)/2+sin(2*PI*390*t)/3+sin(2*PI*520*t)/4+sin(2*PI*650*t)/5+sin(2*PI*780*t)/6)"
         "*pow(0.55+0.45*sin(2*PI*3.3*t),2)")
OPUS, AAC = ["-c:a", "libopus", "-b:a", "64k"], ["-c:a", "aac", "-b:a", "96k"]
H264 = ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "15"]
VP8 = ["-c:v", "libvpx", "-b:v", "200k", "-deadline", "realtime", "-cpu-used", "8"]
ТИХО_ГОВОРЯТ = "0.02*(between(t,0.6,3.4)+between(t,4.4,6.4))"          # около −54 LUFS
ПЕРВАЯ_ТИШЕ = "0.5*(0.0891*between(t,0.6,3.6)+between(t,4.6,8.4))"     # первая фраза на 21 дБ тише
# имя → (секунд, уровень от времени, шум, чем кодировать звук, сторона кадра, чем кодировать картинку, частота)
ОБРАЗЦЫ = {
    "тихая.webm": (7, ТИХО_ГОВОРЯТ, 0.0002, OPUS, 0, [], 48000),
    "айфон.m4a": (7, ТИХО_ГОВОРЯТ, 0.0002, AAC + ["-f", "mp4"], 0, [], 48000),
    "первая.webm": (9, ПЕРВАЯ_ТИШЕ, 0.0006, OPUS, 0, [], 48000),
    "перегруз.webm": (5, "3.9*(between(t,0.6,2.4)+between(t,3.0,4.4))", 0.0006, OPUS, 0, [], 48000),
    "обрезка.wav": (4, "0.02*(between(t,0.3,1.6)+between(t,2.0,3.6))", 0.0002, ["-c:a", "pcm_s16le"], 0, [], 32000),
    "кружок.mp4": (4, "0.02*(between(t,0.4,1.6)+between(t,2.0,3.6))", 0.0002, AAC + ["-f", "mp4"], 240, H264, 48000),
    "кружок.webm": (4, "0.02*(between(t,0.4,1.6)+between(t,2.0,3.6))", 0.0002, OPUS, 240, VP8, 48000),
    "кружок-первая.mp4": (9, ПЕРВАЯ_ТИШЕ, 0.0006, AAC + ["-f", "mp4"], 240, H264, 48000),
    "немой.mp4": (3, "", 0, [], 240, H264, 48000),
    "сдвиг.mp4": (4, "0.02", 0, AAC + ["-f", "mp4"], 240, H264, 48000),
    "слитная.m4a": (6, "0.4*gt(mod(t,1),0.1)", 0.001, AAC + ["-f", "mp4"], 0, [], 48000),     # паузы по 0,1 с: окну в 0,4 с не втиснуться
}
# Тихое шипение между слогами, на 35 дБ ниже голоса.
СОГЛАСНЫЕ = "0.012*(random(1)-0.5)*pow(0.55-0.45*sin(2*PI*3.3*t),2)*gt(mod(t,1),0.1)"
СКЛАД = [None]


def _ffmpeg(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True, stdin=subprocess.DEVNULL)


def образец(имя) -> Path:
    """Запись, собранная ffmpeg; вторично не собирается."""
    p = СКЛАД[0] / имя
    if p.exists():
        return p
    сек, уровень, шум, звук, кадр, картинка, частота = ОБРАЗЦЫ[имя]
    tmp = p.with_name("." + имя)                                   # соседний процесс не должен увидеть недописанное
    вид = ["-f", {".webm": "webm", ".wav": "wav"}.get(p.suffix, "mp4")]
    if имя == "сдвиг.mp4":                                         # звук начинается на 0,8 с позже картинки
        _ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={кадр}x{кадр}:r=15:d={сек}", "-itsoffset", "0.8", "-f", "lavfi", "-i",
                f"aevalsrc='({ГОЛОС})*({уровень})':d={сек - 0.8}:s={частота}", "-map", "0:v", "-map", "1:a", *картинка, *звук, str(tmp))
    elif not уровень:
        _ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={кадр}x{кадр}:r=15:d={сек}", *картинка, *вид, str(tmp))
    else:
        верх = "+" + СОГЛАСНЫЕ if имя == "слитная.m4a" else ""
        входы = ["-f", "lavfi", "-i", f"aevalsrc='({ГОЛОС})*({уровень}){верх}':d={сек}:s={частота}",
                 "-f", "lavfi", "-i", f"anoisesrc=color=pink:amplitude={шум}:d={сек}:r={частота}:seed=7"]
        микс = ["-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0[a]"]
        if кадр:
            _ffmpeg(*входы, "-f", "lavfi", "-i", f"testsrc2=s={кадр}x{кадр}:r=15:d={сек}", *микс, "-map", "2:v", "-map", "[a]",
                    *картинка, *звук, *([] if "-f" in звук else вид), str(tmp))
        else:
            _ffmpeg(*входы, *микс, "-map", "[a]", *звук, *([] if "-f" in звук else вид), str(tmp))
    tmp.replace(p)
    return p


def замер(путь, от=None, до=None, перед=""):
    """(громкость LUFS, пик dBFS) первой звуковой дорожки, целиком или участка."""
    af = (f"atrim=start={от}:end={до}," if от is not None else "") + перед + "ebur128=peak=true:framelog=quiet"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(путь), "-map", "0:a:0", "-af", af, "-f", "null", "-"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    t = r.stderr[r.stderr.rfind("Summary:"):]
    I, P = re.search(r"I:\s+(-?[\d.]+) LUFS", t), re.search(r"Peak:\s+(-?[\d.]+) dBFS", t)
    return float(I.group(1)), float(P.group(1))


def потоки(путь):
    d = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                   "format=format_name:stream=codec_type,codec_name,width,start_time,sample_rate,channels",
                                   "-of", "json", str(путь)], capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout)
    return d["format"]["format_name"].split(",")[0], {s["codec_type"]: s for s in d["streams"]}


def кадры(путь):
    """Отпечаток картинки как она лежит в файле: перекодировали — он другой."""
    return subprocess.run(["ffmpeg", "-v", "error", "-i", str(путь), "-map", "0:v:0", "-c", "copy", "-f", "md5", "-"],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL).stdout.strip()


class Приём:
    """Одна запись через настоящий приём, в своей папке."""
    def __init__(self, имя, кружок=False):
        self.dir = Path(tempfile.mkdtemp(prefix="in_", dir=str(РАБОЧАЯ[0])))
        self.src = образец(имя)
        self.вход = self.dir / ("upload" + self.src.suffix)
        shutil.copy(self.src, self.вход)
        self.out = self.сек = self.bars = self.mime = self.name = None
        self.планы, self.ошибка = [], ""
        прежний = tf._sound

        def шпион(path, voice, limit):                             # что приём отдал ffmpeg
            r = прежний(path, voice, limit)
            self.планы.append({"voice": voice, "graph": r[1], "gain": r[2], "был": bool(r[2] and r[2].exists())})
            return r
        tf._sound = шпион
        try:
            if кружок:
                self.out, self.сек, self.mime, self.name = tf._round(self.вход)
            else:
                self.out, self.сек, self.bars = tf._voice(self.вход)
        except Exception as e:                                     # noqa: BLE001 — порча должна провалить пункт
            self.ошибка = f"{type(e).__name__}: {e}"[:160]
        finally:
            tf._sound = прежний

    def лежит(self):
        return sorted(p.name for p in self.dir.iterdir())

    def готов(self):
        """Что должно остаться в папке после удачного приёма: один готовый файл."""
        return [self.out.name] if self.out else ["приём не удался"]

    def кривые(self):
        return [bool(x["gain"] and x["gain"].exists()) for x in self.планы]

    def звук(self, от=None, до=None):
        return замер(self.out, от, до)

    def сведён(self):
        """Громкость около −16 LUFS, пик не выше −1 дБ; иначе — что вышло."""
        I, P = self.звук()
        return (в(I, -19.0, -14.5), в(P, -60, -1.0))


РАБОЧАЯ = [None]
СВЕДЁН = (True, True)


def приём():
    раздел("В. Настоящий приём: голосовые")
    т = Приём("тихая.webm")
    чек("тихая запись (−54 LUFS) принята", lambda: (т.ошибка, в(замер(т.src)[0], -57, -51)), ("", True))
    чек("после сведения — около −16 LUFS, пик не выше −1 дБ", т.сведён, СВЕДЁН)
    чек("файл — MP4 с AAC, 48 кГц, один канал", lambda: (потоки(т.out)[0], *(потоки(т.out)[1]["audio"][k] for k in
                                                                              ("codec_name", "sample_rate", "channels"))),
        ("mov", "aac", "48000", 1))
    чек("столбики — по сведённому звуку: у тихой записи речь в полный рост, паузы — на дне",
        lambda: (len(т.bars), max(т.bars), min(т.bars), в(sum(1 for b in т.bars if b >= 12), 35, 60)), (100, 16, 2, True))
    а = Приём("айфон.m4a")
    чек("запись уже в AAC (айфон) сводится так же", lambda: (а.ошибка, *а.сведён(), а.out.read_bytes() != а.src.read_bytes()),
        ("", True, True, True))
    п = Приём("первая.webm")
    чек("первая часть записана на 21 дБ тише — после сведения она рядом с остальным",
        lambda: (в(замер(п.src, 4.9, 8.1)[0] - замер(п.src, 0.9, 3.3)[0], 19, 23), в(п.звук(4.9, 8.1)[0] - п.звук(0.9, 3.3)[0], -1, 6),
                 *п.сведён()), (True, True, True, True))
    чек("и на рисунке она не ровная линия", lambda: в(min(max(п.bars[i:i + 3]) for i in range(11, 35, 3)), 9, 16))
    чек("файл кривой после приёма не остаётся, исходник убран",
        lambda: ([x["был"] for x in п.планы], п.кривые(), п.лежит()), ([True], [False], п.готов()))
    с = Приём("слитная.m4a")
    верх = lambda путь: замер(путь, перед="highpass=f=3000:poles=2,highpass=f=3000:poles=2,")[0] - замер(путь)[0]
    чек("слитная речь: тихие согласные остаются на своём месте, шумоподавитель их не срезает",
        lambda: (с.ошибка, в(верх(с.out) - верх(с.src), -1.5, 2.5), *с.сведён()), ("", True, True, True))
    г = Приём("перегруз.webm")
    чек("перегруженная запись (пики выше шкалы) — та же громкость и тот же потолок пиков",
        lambda: (г.ошибка, в(замер(г.src)[1], 0.5, 9), *г.сведён()), ("", True, True, True))
    о = Приём("обрезка.wav")
    чек("запись после обрезки (WAV 32 кГц) принята и сведена", lambda: (о.ошибка, потоки(о.out)[0], *о.сведён()),
        ("", "mov", True, True))
    чек("время голосового выправляется: в графе приёма оно есть", lambda: [(x["voice"], "asetpts=N/SR/TB" in x["graph"]) for x in т.планы],
        [(True, True)])

    # Длительность и рисунок — по тому, что услышат: граф приёма обрезаем до полутора секунд.
    настоящая = S.chain
    S.chain = lambda p, voice, *a: настоящая(p, voice, *a).replace("[snd]", ",atrim=end=1.5[snd]")
    try:
        к = Приём("тихая.webm")
    finally:
        S.chain = настоящая
    чек("длительность и рисунок считаются по сведённому звуку, а не по исходному",
        lambda: (к.ошибка, в(к.сек, 1.4, 1.6), max(к.bars), в(sum(1 for b in к.bars[:10] if b <= 3), 8, 10)), ("", True, 16, True))

    настоящий = S.plan
    S.plan = lambda *a: 1 / 0
    try:
        с = Приём("тихая.webm")
    finally:
        S.plan = настоящий
    чек("ошибка расчёта не срывает приём: запись принята, громкость осталась как была",
        lambda: (с.ошибка, потоки(с.out)[0], в(с.сек, 6.8, 7.1), в(с.звук()[0], -57, -51)), ("", "mov", True, True))
    код = S.AAC
    S.AAC = ["-c:a", "нет-такого-кодировщика"]
    try:
        с = Приём("первая.webm")
    finally:
        S.AAC = код
    чек("сбой кодирования: ни кривой, ни недописанного файла — только исходник для ответа «повторите»",
        lambda: (с.ошибка.split(":")[0], [x["был"] for x in с.планы], с.лежит()), ("CalledProcessError", [True], ["upload.webm"]))
    S.chain = lambda p, voice, *a: настоящая(p, voice, *a).replace("[snd]", ",atrim=end=0.1[snd]")
    try:
        с = Приём("первая.webm")
    finally:
        S.chain = настоящая
    чек("после сведения звука меньше трети секунды — отказ, готовый файл и кривая убраны",
        lambda: (с.ошибка, [x["был"] for x in с.планы], с.лежит()), ("ValueError: duration", [True], ["upload.webm"]))

    раздел("В. Настоящий приём: кружки")
    к = Приём("кружок.mp4", True)
    чек("кружок MP4/H.264: звук сведён, картинка не перекодирована",
        lambda: (к.ошибка, (к.mime, к.name), *к.сведён(), кадры(к.out) == кадры(к.src), в(замер(к.src)[0], -57, -51)),
        ("", ("video/mp4", "round.mp4"), True, True, True, True))
    чек("время звука кружка не выправляется: он идёт в ногу с картинкой",
        lambda: [(x["voice"], "asetpts=N/SR/TB" in x["graph"]) for x in к.планы], [(False, False)])
    w = Приём("кружок.webm", True)
    чек("кружок WebM (VP8, Opus): переведён в MP4 с H.264 и AAC, звук сведён",
        lambda: (w.ошибка, (w.mime, w.name), потоки(w.out)[0], потоки(w.out)[1]["video"]["codec_name"],
                 потоки(w.out)[1]["audio"]["codec_name"], *w.сведён()), ("", ("video/mp4", "round.mp4"), "mov", "h264", "aac", True, True))
    н = Приём("немой.mp4", True)
    чек("кружок без звука принят как есть по картинке", lambda: (н.ошибка, н.mime, sorted(потоки(н.out)[1]), кадры(н.out) == кадры(н.src)),
        ("", "video/mp4", ["video"], True))
    с = Приём("сдвиг.mp4", True)
    чек("звук, который начинается позже картинки, остаётся на своём месте",
        lambda: (с.ошибка, в(float(потоки(с.src)[1]["audio"]["start_time"]), 0.7, 0.9),
                 в(float(потоки(с.out)[1]["audio"]["start_time"]), 0.7, 0.9), в(с.звук()[0], -19.0, -14.5)), ("", True, True, True))
    ф = Приём("кружок-первая.mp4", True)
    чек("кружок с тихой первой частью: поднята и она, кривая после приёма не остаётся",
        lambda: (ф.ошибка, в(ф.звук(4.9, 8.1)[0] - ф.звук(0.9, 3.3)[0], -1, 6), [x["был"] for x in ф.планы], ф.кривые(),
                 ф.лежит(), кадры(ф.out) == кадры(ф.src)), ("", True, [True], [False], ф.готов(), True))

    def сломан(*a, **k):
        raise subprocess.SubprocessError("замер не удался")
    настоящий, tf._sound = tf._sound, сломан
    try:
        б, б2 = Приём("кружок.webm", True), Приём("кружок.mp4", True)
    finally:
        tf._sound = настоящий
    чек("сведение кружка не удалось — прежний перевод: WebM принят в MP4, звук как прислан",
        lambda: (б.ошибка, (б.mime, б.name), потоки(б.out)[1]["video"]["codec_name"], в(б.звук()[0], -57, -51), б.лежит()),
        ("", ("video/mp4", "round.mp4"), "h264", True, б.готов()))
    чек("…и MP4 принят с прежней картинкой", lambda: (б2.ошибка, б2.mime, кадры(б2.out) == кадры(б2.src), в(б2.звук()[0], -57, -51)),
        ("", "video/mp4", True, True))

    запуск = tf._run

    def без_перевода(command, timeout, errors=False):
        if command[0] == "ffmpeg" and "-y" in command:             # перевод начат и брошен на полпути
            Path(command[-1]).write_bytes(b"\0" * 64)
            raise subprocess.CalledProcessError(1, command[:1])
        return запуск(command, timeout, errors)
    tf._run = без_перевода
    try:
        о = Приём("кружок.webm", True)
    finally:
        tf._run = запуск
    чек("ни сведение, ни прежний перевод не удались — кружок остаётся как прислан, брошенных файлов нет",
        lambda: (о.ошибка, (о.mime, о.name), о.out == о.вход, о.лежит(), о.out.read_bytes() == о.src.read_bytes()),
        ("", ("video/webm", "round.webm"), True, ["upload.webm"], True))


# ── Г. страница ──────────────────────────────────────────────────────────────
МИКРОФОН = ("getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,autoGainControl:false},"
            "video:video?camera:false})")
JS = r"""
const made=[]
class Offline{constructor(ch,len,rate){made.push([ch,len,rate]);this.sampleRate=rate}
  decodeAudioData(pcm){return Promise.resolve({getChannelData:()=>pcm})}}
const window={OfflineAudioContext:Offline,AudioContext:class{}}
const URL={revokeObjectURL(){}}
/*EXPORT*/
function meterOnce(analyser,t,bytes){
/*METER*/
  return {peak,loud}
}
const tone=(sec,rate,amp)=>{const a=new Float32Array(Math.round(sec*rate));for(let i=0;i<a.length;i++)a[i]=amp*Math.sin(2*Math.PI*220*i/rate);return a}
const part=(pcm,start,end,duration)=>({file:{size:pcm.length*4,arrayBuffer:async()=>pcm},start,end,duration})
;(async()=>{
  const out={}
  try{
    // Два куска: середина двухсекундной записи и секунда вдвое тише. Громкость на входе — сотые доли шкалы.
    const f=await exportRecording([part(tone(2,32000,.02),.5,1.5,2),part(tone(1,32000,.01),0,1,1)],{onProgress(){}})
    const buf=Buffer.from(await f.arrayBuffer())
    const n=(buf.length-44)/2,s=i=>buf.readInt16LE(44+2*i)
    let top=0,second=0
    for(let i=0;i<n;i++)top=Math.max(top,Math.abs(s(i)))
    for(let i=40000;i<56000;i++)second=Math.max(second,Math.abs(s(i)))
    out.wav={name:f.name,type:f.type,made,head:buf.toString('latin1',0,4)+buf.toString('latin1',8,16),pcm:buf.readUInt16LE(20),
      channels:buf.readUInt16LE(22),rate:buf.readUInt32LE(24),bits:buf.readUInt16LE(34),samples:n,top,second,
      first:s(0),last:s(n-1),join:[s(31999),s(32000)],ramp:[Math.abs(s(40)),Math.abs(s(120))].map(v=>+(v/top).toFixed(2))}
  }catch(e){out.wav={error:String(e&&e.message||e)}}
  try{
    const fake=(amp,float)=>({fftSize:2048,
      ...(float?{getFloatTimeDomainData(w){for(let i=0;i<w.length;i++)w[i]=amp*Math.SQRT2*Math.sin(i/3)}}:{}),
      getByteTimeDomainData(b){for(let i=0;i<b.length;i++)b[i]=128+Math.round(127*amp*Math.SQRT2*Math.sin(i/3))}})
    const run=(amps,float=true)=>{const t={},bytes=new Uint8Array(2048);return amps.map(a=>+meterOnce(fake(a,float),t,bytes).peak.toFixed(2))}
    out.meter={quiet:run([.00316,.00316,.00316]),silence:run([.00001,.00001]),loud:run([.3,.3]),afterLoud:run([.3,.003,.3]),
      steps:run([.001,.003,.01]),bytes:run([.05,.05,.2],false),bytesQuiet:run([.004,.004],false)}
  }catch(e){out.meter={error:String(e&&e.message||e)}}
  console.log(JSON.stringify(out))
})()
"""


def _функция(src, начало):
    """Функция верхнего уровня целиком: от её первой строки до закрывающей скобки в начале строки."""
    a = src.index("\n" + начало) + 1
    return src[a:src.index("\n}\n", a) + 2]


def страница():
    раздел("Г. Страница: запись без усиления браузера")
    try:
        js, беда = B.build(), ""
    except Exception as e:                                         # noqa: BLE001
        js, беда = "", f"{type(e).__name__}: {e}"[:200]
    eq("модуль собирается", беда, "")
    eq("микрофон запрашивается без самоусиления, шумоподавления и эхоподавления — в одном месте", js.count(МИКРОФОН), 1)
    eq("включённой обработки звука браузером в модуле нет нигде",
       (re.findall(r"(?:autoGainControl|noiseSuppression|echoCancellation)\s*:\s*(?!false\b)[\w!]+", js),
        [js.count(k + ":false") for k in ("autoGainControl", "noiseSuppression", "echoCancellation")]), ([], [1, 1, 1]))
    eq("других запросов звука нет: второй запрос — только камера", (js.count(".getUserMedia("), js.count(".getUserMedia({audio:false,video:{")), (2, 1))
    eq("поток записи: голос 128 кбит/с, кружок 64 и картинка 900",
       (js.count("{mimeType,audioBitsPerSecond:video?64000:128000}"), js.count("settings.videoBitsPerSecond=900000"),
        js.count("{audioBitsPerSecond:64000,videoBitsPerSecond:900000}")), (1, 1, 1))
    eq("уровень на кнопке удержания — тот же замер, что у столбиков",
       js.count("button.style.setProperty('--level',Math.min(1,.1+.9*loud).toFixed(2))"), 1)
    out = {}
    try:
        a = js.index("      let sum=0,rms\n")
        код = JS.replace("/*EXPORT*/", _функция(js, "async function exportRecording(")).replace(
            "/*METER*/", js[a:js.index("      t.peaks.push(peak)\n", a)])
        with tempfile.TemporaryDirectory() as d:
            Path(d, "t.js").write_text(код, encoding="utf-8")
            r = subprocess.run(["node", str(Path(d, "t.js"))], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except Exception as e:                                         # noqa: BLE001
        out = {"wav": {"error": f"{type(e).__name__}: {e}"[:200]}, "meter": {"error": "не запущено"}}
    w, u = out.get("wav") or {}, out.get("meter") or {}
    eq("обрезанная запись собирается в WAV: 32 кГц, один канал, 16 бит",
       (w.get("error"), w.get("name"), w.get("type"), w.get("made"), w.get("head"), w.get("pcm"), w.get("channels"), w.get("rate"),
        w.get("bits"), w.get("samples")), (None, "voice.wav", "audio/wav", [[1, 1, 32000]], "RIFFWAVEfmt ", 1, 1, 32000, 16, 64000))
    eq("тихая запись перед 16 битами поднята до девяти десятых шкалы, соотношение кусков прежнее",
       (w.get("top"), в((w.get("second") or 0) / (w.get("top") or 1), 0.49, 0.51)), (29491, True))
    eq("края кусков — плавно, 5 мс: на стыке и по концам ноль, без щелчка",
       (w.get("first"), w.get("last"), w.get("join"), [в(x, a, b) for x, (a, b) in zip(w.get("ramp") or [9, 9], ((0.1, 0.4), (0.6, 0.9)))]),
       (0, 0, [0, 0], [True, True]))
    eq("столбики при записи живые и на тихой речи (−50 дБ), в тишине лежат",
       (u.get("error"), u.get("quiet"), u.get("silence")), (None, [0.6, 0.6, 0.6], [0.1, 0.1]))
    eq("рост столбиков меряется от самого громкого за запись", (u.get("loud"), u.get("afterLoud"), u.get("steps")),
       ([0.85, 0.85], [0.85, 0.1, 0.85], [0.35, 0.59, 0.85]))
    eq("старый вебвью без точного замера — тот же счёт по байтам, в тех же единицах",
       (u.get("bytes"), u.get("bytesQuiet")), ([0.85, 0.85, 0.85], [0.72, 0.72]))
    if not ПОРЧЕНО:                                                # в прогоне порчи сборщик чужой — сверять его с vendor/ незачем
        eq("vendor/ambar-team.js — ровно эта сборка", B.OUT.read_text(encoding="utf-8") == js, True)
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_team_ui.py"), "--check"], capture_output=True, text=True)
        eq("python3 tools/build_team_ui.py --check сходится", (r.returncode, r.stdout.strip()), (0, "vendor/ambar-team.js совпадает со сборкой"))


# ── Е ────────────────────────────────────────────────────────────────────────
def ящик(вид, *части, полный=None):
    d = (b"" if полный is None else struct.pack(">I", полный)) + b"".join(части)
    return struct.pack(">I", 8 + len(d)) + вид + d


def внутри(d, путь):
    """Содержимое вложенного ящика MP4."""
    for имя in путь:
        p = 0
        while d[p + 4:p + 8] != имя:
            p += struct.unpack(">I", d[p:p + 4])[0]
        d = d[p + 8:p + struct.unpack(">I", d[p:p + 4])[0]]
    return d


def с_кадрами(кадров, кусков, секунд=50) -> bytes:
    """MP4 (H.264, 240 точек), где один и тот же десяток килобайт описан как сколько угодно кадров."""
    зерно = Path(tempfile.mkdtemp(dir=str(РАБОЧАЯ[0])), "зерно.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=240x240:r=10:d=0.1", "-frames:v", "1",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(зерно)], check=True)
    stsd = внутри(зерно.read_bytes(), [b"moov", b"trak", b"mdia", b"minf", b"stbl", b"stsd"])
    ряд = кадров // кусков
    всего, ход = ряд * кусков, max(1, ряд * кусков // секунд)
    ftyp = ящик(b"ftyp", b"isom", struct.pack(">I", 512), b"isomiso2avc1mp41")
    mdat, m9 = ящик(b"mdat", b"\0" * ряд), struct.pack(">9I", 0x10000, 0, 0, 0, 0x10000, 0, 0, 0, 0x40000000)
    stbl = ящик(b"stbl", ящик(b"stsd", stsd), ящик(b"stts", struct.pack(">III", 1, всего, 1), полный=0),
                ящик(b"stsc", struct.pack(">IIII", 1, 1, ряд, 1), полный=0), ящик(b"stsz", struct.pack(">II", 1, всего), полный=0),
                ящик(b"stco", struct.pack(">I", кусков), struct.pack(">I", len(ftyp) + 8) * кусков, полный=0))
    minf = ящик(b"minf", ящик(b"vmhd", b"\0" * 8, полный=1),
                ящик(b"dinf", ящик(b"dref", struct.pack(">I", 1), ящик(b"url ", полный=1), полный=0)), stbl)
    mdia = ящик(b"mdia", ящик(b"mdhd", struct.pack(">IIIIHH", 0, 0, ход, всего, 0x55C4, 0), полный=0),
                ящик(b"hdlr", b"\0" * 4, b"vide", b"\0" * 12, b"v\0", полный=0), minf)
    tkhd = ящик(b"tkhd", struct.pack(">IIIII", 0, 0, 1, 0, секунд * 1000), b"\0" * 16, m9, struct.pack(">II", 240 << 16, 240 << 16), полный=3)
    mvhd = ящик(b"mvhd", struct.pack(">IIII", 0, 0, 1000, секунд * 1000), struct.pack(">IH", 0x10000, 0x100), b"\0" * 10, m9, b"\0" * 24,
                struct.pack(">I", 2), полный=0)
    return ftyp + mdat + ящик(b"moov", mvhd, ящик(b"trak", tkhd, mdia))


def кружок_с(кадров, кусков, секунд=50) -> tuple:
    """→ (что ответил приём, сколько весит файл, на сколько МБ вырос пик памяти у ffmpeg и ffprobe)."""
    путь = Path(tempfile.mkdtemp(dir=str(РАБОЧАЯ[0])), "round")
    путь.write_bytes(с_кадрами(кадров, кусков, секунд))
    вес, пик = путь.stat().st_size, lambda: resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (2 ** 20 if sys.platform == "darwin" else 1024)
    был = пик()
    try:
        ответ = tf._round(путь)[2]
    except Exception as e:                                         # noqa: BLE001
        ответ = f"{type(e).__name__}: {e}"[:80]
    return ответ, вес, пик() - был


def пределы():
    раздел("Е. Пределы разбора")
    ответ, вес, память = кружок_с(20_000_000, 2000)
    чек("файл в двадцать килобайт, где записано двадцать миллионов кадров, — отказ, и память на него не уходит",
        lambda: (вес < 30_000, ответ.startswith("ValueError"), память < 150), (True, True, True))
    чек("кадров больше, чем бывает за минуту, — отказ", lambda: кружок_с(5000, 10)[0], "ValueError: format")
    чек("минута при шестидесяти кадрах в секунду — принимаем", lambda: кружок_с(3540, 10, 59)[0], "video/mp4")

    идут, больше, потоки_, замок = [], {"всего": 0, "у одного": 0}, set(), threading.Lock()

    def долго(path):
        with замок:
            идут.append(path.name)
            больше["всего"] = max(больше["всего"], len(идут))
            больше["у одного"] = max(больше["у одного"], идут.count(path.name))
            потоки_.add(threading.current_thread().name.rsplit("_", 1)[0])
        time.sleep(0.03)
        with замок:
            идут.remove(path.name)
        return path, 1.0, [], ""

    async def толпа():
        await asyncio.gather(*(f(Path(кто), кто) for кто in "абв" for f in (tf.accept_voice, tf.accept_round) for _ in range(3)))
        await asyncio.gather(*(tf.accept_round(Path("г"), "г") for _ in range(3)))
    настоящие, tf._voice, tf._round = (tf._voice, tf._round), долго, долго
    try:
        asyncio.run(толпа())
    finally:
        tf._voice, tf._round = настоящие
    gc.collect()
    чек("разом разбираются две записи, у одного человека — одна", lambda: (больше["всего"], больше["у одного"]), (2, 1))
    чек("в своих потоках: через общие отдаются страницы", lambda: потоки_, {"team-media"})
    чек("очередей после них не остаётся", lambda: len(tf._TURN), 0)


ЧАСТИ = {"А": расчёт, "Б": граф, "В": приём, "Г": страница, "Е": пределы}


def прогон(какие):
    with tempfile.TemporaryDirectory(prefix="team_sound_") as d:
        РАБОЧАЯ[0] = Path(d, "приём")
        РАБОЧАЯ[0].mkdir()
        общий = os.environ.get("TEAM_TEST_SOUND_DIR")              # в прогоне порчи записи уже собраны старшим
        СКЛАД[0] = Path(общий) if общий else Path(d, "записи")
        СКЛАД[0].mkdir(exist_ok=True)
        for k in какие:
            ЧАСТИ[k]()


# ── Д. порчи ─────────────────────────────────────────────────────────────────
# (что сломано, файл, было, стало, в какой части ловится)
С, Ф, СБ = "team_sound.py", "team_files.py", "tools/build_team_ui.py"
ПОРЧИ = [
    # расчёт
    ("цель — не −16", С, "TARGET = -16.0 ", "TARGET = -23.0 ", "А"),
    ("тихую первую фразу поднимаем как любую", С, "g = min(g, room if len(mine) >= LONG and env[i] - hush >= SNR_OK else base)", "g = min(g, base)", "А"),
    ("короткую фразу поднимаем смело", С, "room if len(mine) >= LONG and env[i]", "room if env[i]", "А"),
    ("фразу в шуме поднимаем смело", С, "and env[i] - hush >= SNR_OK else base)", "else base)", "А"),
    ("дальний подъём без предела", С, "UP_FAR = 30.0 ", "UP_FAR = 60.0 ", "А"),
    ("поднимаем и не голос", С, "                elif not voiced:\n                    g = 0.0\n", "                elif False:\n                    g = 0.0\n", "А"),
    ("голосом считаем любой звук", С, "VOICE = 4.0 ", "VOICE = 40.0 ", "А"),
    ("без замера низа поднимаем без меры", С, "                if voiced is None:\n                    g = min(g, base)\n", "                if voiced is None:\n                    pass\n", "А"),
    ("речью считаем всё, что громче шума", С, "REACH = 18.0 ", "REACH = 60.0 ", "А"),
    ("ищем речь на любой глубине", С, "FAR = 45.0 ", "FAR = 90.0 ", "А"),
    ("щелчок считаем фразой", С, "        if b >= 3.0: ", "        if b >= 0.0: ", "А"),
    ("запинка рвёт фразу", С, "            if gap >= 5:\n", "            if gap >= 1:\n", "А"),
    ("пауза фразу не рвёт никогда", С, "            if gap >= 5:\n", "            if gap >= 50:\n", "А"),
    ("в шуме подтягиваем как в тишине", С, "    base = min(UP, max(3.0, 0.5 * (ref - floor - 12))) ", "    base = UP ", "А"),
    ("разницу между фразами убираем целиком", С, "    return math.copysign(max(0.0, a - KEEP) + min(a, KEEP) / 2, need)\n", "    return need\n", "А"),
    ("громкое не опускаем", С, "            g = _keep(ref - env[i])\n", "            g = max(0.0, _keep(ref - env[i]))\n", "А"),
    ("потолка на миг нет", С, "        cut = [min(d, t) for d, t in zip(flat, top)]\n", "        cut = list(flat)\n", "А"),
    ("потолок съедает подъём", С, "        cut = [min(d, t) for d, t in zip(flat, top)]\n",
     "        cut = [min(d, t) for d, t in zip(flat, top)]\n        cut = [min(cut[max(0, i - 2):i + 3]) for i in range(n)]\n", "А"),
    ("в паузе — большее из соседних усилений", С, "            lo = min(want[a], want[b])\n", "            lo = max(want[a], want[b])\n", "А"),
    ("усиление фразы рядом с ней не держится", С, "want[i] = want[a] if i - a <= HOLD else want[b] if b - i <= HOLD else lo", "want[i] = lo", "А"),
    ("ровный шум раздуваем", С, "    if len(live) >= 12 and top - floor < 1.5: ", "    if False: ", "А"),
    ("тишину считаем речью", С, "    if len(live) < 2:\n", "    if len(live) < 0:\n", "А"),
    ("усиление без предела", С, "    pre = min(pre, GMAX - max(dyn))\n", "", "А"),
    ("к цели запись целиком не подгоняем", С, "    for _ in range(2): ", "    for _ in range(0): ", "А"),
    ("шумоподавление всегда", С, "        if depth >= 3:\n", "        if depth >= -99:\n", "А"),
    ("шум давим без меры", С, "        depth = min(NR_MAX, noise + pre - NR_FROM)\n", "        depth = noise + pre - NR_FROM\n", "А"),
    ("шумоподавление на записи короче секунды", С, "    if noise > -95 and n >= 10: ", "    if noise > -95 and n >= 1: ", "А"),
    ("шумоподавление на цифровой тишине", С, "    if noise > -95 and n >= 10: ", "    if n >= 10: ", "А"),
    ("порог шумоподавителя вплотную к речи", С, "min(noise + pre + NR_OVER, TARGET - 22)", "noise + pre + NR_OVER", "А"),
    ("порог шумоподавителя высоко над шумом", С, "NR_OVER = 2.0 ", "NR_OVER = 9.0 ", "А"),
    ("давим и неслышный шум", С, "NR_FROM = -60.0 ", "NR_FROM = -80.0 ", "А"),
    ("шум берём из самого тихого места речи", С, "    noise = floor if noise is None else min(floor, noise)\n", "    noise = floor\n", "АВ"),
    ("коротким окнам верим всегда", С, "    noise = floor if noise is None else min(floor, noise)\n", "    noise = floor if noise is None else noise\n", "А"),
    ("шум — по средним окнам, а не по тихим", С, "    return _pct(marks, .05) if len(marks) >= 10 else None\n", "    return _pct(marks, .5) if len(marks) >= 10 else None\n", "Б"),
    ("цифровая тишина — тоже шум", С, "if line.startswith(key)) if v > -100)", "if line.startswith(key)))", "Б"),
    ("окна замера шума — длинные", С, "_HUSH = (\"asetnsamples=n=2400:p=0,", "_HUSH = (\"asetnsamples=n=19200:p=0,", "БВ"),
    ("поправка всегда кривой", С, "    if max(dyn) - min(dyn) < 0.5: ", "    if False: ", "А"),
    # кривая, граф, кодировщик
    ("порог −10 от среднего в громкости не действует", С, "    e = [v for v in e if v > rel]\n", "", "Б"),
    ("в ход громкости попадают чужие строки", С, "if line.startswith(b\"lavfi.r128.M=\")]", "if line.startswith(b\"lavfi.r128.\")]", "Б"),
    ("кривая сдвинута на отметку", С, "pts = [dyn[min(n - 1, j + 1)] for j in range(n)]", "pts = [dyn[min(n - 1, j)] for j in range(n)]", "Б"),
    ("кривая без запаса на хвост", С, " + [dyn[-1]] * 12 ", " + [dyn[-1]] * 1 ", "Б"),
    ("кривая ступеньками", С, "10 ** ((a + (b - a) * k / per) / 20)", "10 ** (a / 20)", "Б"),
    ("кривая записана целыми числами", С, "struct.pack(\"<IHHIIHH\", 16, 3, 1, RATE, RATE * 4, 4, 32)", "struct.pack(\"<IHHIIHH\", 16, 1, 1, RATE, RATE * 4, 4, 32)", "Б"),
    ("в замере время голосового не выправлено", С, "    return (src + (\"asetpts=N/SR/TB,\" if voice else \"\") + HEAD + \",asplit", "    return (src + HEAD + \",asplit", "Б"),
    ("низ меряем до 4 кГц", С, "\"[sndb]lowpass=f=1100:poles=2,lowpass=f=1100:poles=2,\"", "\"[sndb]lowpass=f=4000:poles=2,lowpass=f=4000:poles=2,\"", "Б"),
    ("время кружка сбиваем", С, "    a = src + (\"asetpts=N/SR/TB,\" if voice else \"\") + HEAD + f\",volume", "    a = src + \"asetpts=N/SR/TB,\" + HEAD + f\",volume", "БВ"),
    ("срез гула убран", С, ",highpass=f=80:poles=2\"\n", "\"\n", "Б"),
    ("ограничителя пиков нет", С, "    tail = f\"alimiter=limit={10 ** (LIMIT / 20):.4f}:attack=5:release=80:level=0:latency=1[snd]\"\n",
     "    tail = \"anull[snd]\"\n", "БВ"),
    ("потолок пиков у самой шкалы", С, "LIMIT = -3.0 ", "LIMIT = -0.1 ", "БВ"),
    ("в конец записи добавляем тишину", С, "              f\"atrim=start_sample={NR_LAG},asetpts=PTS-{NR_LAG}/SR/TB\")",
     "              f\"apad=pad_len={NR_LAG},atrim=start_sample={NR_LAG},asetpts=PTS-{NR_LAG}/SR/TB\")", "Б"),
    ("задержку шумоподавителя не срезаем", С, "              f\"atrim=start_sample={NR_LAG},asetpts=PTS-{NR_LAG}/SR/TB\")", "              \"anull\")", "Б"),
    ("кривая — мимо ограничителя", С, "            \"[snd0][snd1]amultiply,\" + tail)", "            \"[snd0]\" + tail)", "Б"),
    ("кодировщик в обычном режиме", С, "AAC = [\"-c:a\", \"aac\", \"-aac_coder\", \"fast\", ", "AAC = [\"-c:a\", \"aac\", ", "Б"),
    ("кодировщик на 64 кбит/с", С, "\"-b:a\", \"192k\", \"-ar\"", "\"-b:a\", \"64k\", \"-ar\"", "Б"),
    # настоящий приём
    ("голосовое не сводим", Ф, "        inputs, graph, gain = _sound(path, True, MAX_VOICE + 1)\n",
     "        inputs, graph, gain = [\"-i\", str(path)], \"[0:a:0]anull[snd]\", None\n", "В"),
    ("план сведения — пустой", Ф, "        plan = team_sound.plan(team_sound.levels(full), team_sound.levels(low), team_sound.hush(full))\n",
     "        plan = {\"pre\": 0.0, \"dyn\": None, \"nr\": None}\n", "В"),
    ("расчёт без замера низа", Ф, "        plan = team_sound.plan(team_sound.levels(full), team_sound.levels(low), team_sound.hush(full))\n",
     "        plan = team_sound.plan(team_sound.levels(full))\n", "В"),
    ("короткие окна до расчёта не доходят", Ф, "team_sound.levels(low), team_sound.hush(full))\n", "team_sound.levels(low))\n", "В"),
    ("поправку по фразам выбрасываем", Ф, "    inputs, gain = [\"-i\", str(path)], None\n", "    inputs, gain = [\"-i\", str(path)], None\n    plan[\"dyn\"] = None\n", "В"),
    ("ошибка расчёта срывает приём", Ф, "    except Exception:                                        # ошибка расчёта", "    except KeyError:                                         # ошибка расчёта", "В"),
    ("кривая голосового остаётся на диске", Ф, "\n    finally:\n        if gain:\n            gain.unlink(missing_ok=True)\n", "\n    finally:\n        pass\n", "В"),
    ("кривая кружка остаётся на диске", Ф, "        finally:\n            if gain:\n                gain.unlink(missing_ok=True)\n", "        finally:\n            pass\n", "В"),
    ("недописанный файл остаётся на диске", Ф, "    except BaseException:\n        out.unlink(missing_ok=True)\n        raise\n    finally:", "    except BaseException:\n        raise\n    finally:", "В"),
    ("длительность и рисунок — по исходному звуку", Ф, "graph + \";[snd]asplit[sndfile][sndpcm]\"", "graph + \";[snd]anull[sndfile];[0:a:0]anull[sndpcm]\"", "В"),
    ("голосовое кодируем как раньше", Ф, "\"-map\", \"[sndfile]\", *team_sound.AAC, *cut,", "\"-map\", \"[sndfile]\", \"-c:a\", \"aac\", \"-b:a\", \"48k\", \"-ar\", \"24000\", \"-ac\", \"1\", *cut,", "В"),
    ("время голосового не выправляем", Ф, "        inputs, graph, gain = _sound(path, True, MAX_VOICE + 1)\n", "        inputs, graph, gain = _sound(path, False, MAX_VOICE + 1)\n", "В"),
    ("запись после обрезки не принимаем", Ф, ", (\"mov\", \"opus\"), (\"wav\", \"pcm_s16le\"))", ", (\"mov\", \"opus\"))", "В"),
    ("запись в AAC не принимаем", Ф, "(\"ogg\", \"opus\"), (\"mov\", \"aac\"), ", "(\"ogg\", \"opus\"), ", "В"),
    ("звук кружка не сводим", Ф, "    for make in ((mastered, plain) if audio else (plain,)):\n", "    for make in (plain,):\n", "В"),
    ("сведение кружка не удалось — кружок не переводим", Ф, "    for make in ((mastered, plain) if audio else (plain,)):\n", "    for make in ((mastered,) if audio else (plain,)):\n", "В"),
    ("время звука кружка выправляем", Ф, "        inputs, graph, gain = _sound(path, False, MAX_ROUND + 1)\n", "        inputs, graph, gain = _sound(path, True, MAX_ROUND + 1)\n", "В"),
    ("готовую картинку кружка перекодируем", Ф, "    ready = box == \"mov\" and v[\"codec_name\"] == \"h264\" and side <= ROUND_SIDE\n", "    ready = False\n", "В"),
    ("кружок WebM остаётся как прислан", Ф, "            if out.stat().st_size and out.stat().st_size <= MAX_FILE:\n", "            if False:\n", "В"),
    ("брошенный перевод кружка остаётся на диске", Ф, "        out.unlink(missing_ok=True)\n    return path, round(seconds, 2), mime, name\n",
     "    return path, round(seconds, 2), mime, name\n", "В"),
    ("рисунок голосового — от полной шкалы", Ф, "    top = max(1024, max(out))\n", "    top = 32768\n", "В"),
    ("память на разбор — без предела", Ф, '_SAFE = ["-max_alloc", "8000000", ', "_SAFE = [", "Е"),
    ("кадров в кружке — сколько угодно", Ф, "        if len(times) > ROUND_FRAMES:\n", "        if False:\n", "Е"),
    ("быструю камеру не принимаем", Ф, "ROUND_FRAMES = 4000 ", "ROUND_FRAMES = 2000 ", "Е"),
    ("записи разбираются в общих потоках", Ф, "run_in_executor(_POOL, work, path)", "run_in_executor(None, work, path)", "Е"),
    ("у одного — сколько угодно разом", Ф, "    async with turn:\n        return", "    if turn:\n        return", "Е"),
    ("очереди копятся", Ф, "_TURN: weakref.WeakValueDictionary = weakref.WeakValueDictionary()", "_TURN: dict = {}", "Е"),
    ("кружок кодируем старым звуком", Ф, "\"-map\", \"0:v:0\", \"-map\", \"[snd]\",\n                  *picture, *team_sound.AAC, *tail, str(out)], 90)",
     "\"-map\", \"0:v:0\", \"-map\", \"0:a:0\",\n                  *picture, *team_sound.AAC, *tail, str(out)], 90)", "В"),
    # страница
    ("браузер снова усиливает микрофон", СБ, "         \"autoGainControl:false},video:video?camera:false})\", 1),", "         \"autoGainControl:true},video:video?camera:false})\", 1),", "Г"),
    ("браузер снова давит шум", СБ, "echoCancellation:false,noiseSuppression:false,\"\n", "echoCancellation:false,noiseSuppression:true,\"\n", "Г"),
    ("браузер снова давит эхо", СБ, "echoCancellation:false,noiseSuppression:false,\"\n", "echoCancellation:true,noiseSuppression:false,\"\n", "Г"),
    ("запрос микрофона — как в пакете", СБ, "        (\"record.mic\", \"getUserMedia({audio:{channelCount:1},video:video?camera:false})\",\n"
     "         \"getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,\"\n"
     "         \"autoGainControl:false},video:video?camera:false})\", 1),\n", "", "Г"),
    ("голос пишем на 56 кбит/с", СБ, "\"{mimeType,audioBitsPerSecond:video?64000:128000}\", 1),", "\"{mimeType,audioBitsPerSecond:56000}\", 1),", "Г"),
    ("запись после обрезки — 24 кГц", СБ, "    ctx=video?new Realtime():new Offline(1,1,32000)\n", "    ctx=video?new Realtime():new Offline(1,1,24000)\n", "Г"),
    ("края кусков — со щелчком", СБ, "        samples[offset+i]*=i/edge\n        samples[offset+piece.length-1-i]*=i/edge\n", "", "Г"),
    ("начало куска — со щелчком", СБ, "        samples[offset+i]*=i/edge\n", "", "Г"),
    ("края кусков — в один отсчёт", СБ, "edge=Math.min(Math.round(rate*.005),piece.length>>1)", "edge=Math.min(1,piece.length>>1)", "Г"),
    ("тихая запись уходит в WAV как есть", СБ, "      const gain=top>0?Math.min(1000,.9/top):1\n", "      const gain=1\n", "Г"),
    ("столбики меряются от полной шкалы", СБ, "      t.top=Math.max(rms,(t.top||0)*.995,.01)\n", "      t.top=1\n", "Г"),
    ("самое громкое за запись не помним", СБ, "      t.top=Math.max(rms,(t.top||0)*.995,.01)\n", "      t.top=Math.max(rms,.01)\n", "Г"),
    ("столбики по-старому: от восьми бит", СБ, "      const peak=.1+.75*loud\n\"\"\", 1),", "      const peak=Math.min(1,.1+rms/58)\n\"\"\", 1),", "Г"),
    ("старый вебвью меряет в чужих единицах", СБ, "        rms=Math.sqrt(sum/bytes.length)/128\n", "        rms=Math.sqrt(sum/bytes.length)\n", "Г"),
    ("уровень на кнопке — по старому замеру", СБ, "         \"button.style.setProperty('--level',Math.min(1,.1+.9*loud).toFixed(2))\", 1),",
     "         \"button.style.setProperty('--level',Math.min(1,.1+rms/18).toFixed(2))\", 1),", "Г"),
]
РАЗОМ = 6


def _заготовка(п) -> tuple:
    """→ (испорченный текст, '') или ('', что не так с самой порчей)."""
    имя, файл, было, стало, _ = п
    src = Path(ROOT, файл).read_text(encoding="utf-8")
    if src.count(было) != 1:
        return "", f"образец встречается {src.count(было)} раз: {было[:70]!r}"
    src = src.replace(было, стало)
    try:
        compile(src, файл, "exec")
    except SyntaxError as e:
        return "", f"не разбирается: {e}"
    return src, ""


def _испорченный(папка, k, п, склад) -> tuple:
    src, беда = _заготовка(п)
    if беда:
        return п[0], None, беда
    d = Path(папка, str(k))
    d.mkdir()
    (d / Path(п[1]).name).write_text(src, encoding="utf-8")
    try:
        r = subprocess.run([sys.executable, os.path.abspath(__file__), "--итог", "--часть=" + п[4]], capture_output=True, text=True,
                           timeout=180, env={**os.environ, "TEAM_TEST_BROKEN": str(d), "TEAM_TEST_SOUND_DIR": склад})
        итог = json.loads(r.stdout.strip().splitlines()[-1])
    except subprocess.TimeoutExpired:
        return п[0], None, "не уложилась во время"
    except (ValueError, IndexError):
        return п[0], None, "прогон упал: " + r.stderr[-300:]
    return п[0], итог["провалы"], итог["упал"]


def порчи(слово="") -> bool:
    раздел("Д. Порчи")
    взять = [п for п in ПОРЧИ if слово in п[0]]
    with tempfile.TemporaryDirectory() as папка, tempfile.TemporaryDirectory(prefix="team_sound_") as склад:
        if any("В" in п[4] for п in взять):                        # записи собираем один раз, до порч и настоящим кодом
            СКЛАД[0] = Path(склад)
            for имя in ОБРАЗЦЫ:
                образец(имя)
        # Испорченный сборщик лежит в папка/<номер>/ и letters.js читает сразу, при загрузке, — из team_ui рядом с собой.
        Path(папка, "team_ui").symlink_to(Path(ROOT, "team_ui"), target_is_directory=True)
        with ThreadPoolExecutor(РАЗОМ) as ex:
            вышло = list(ex.map(lambda kp: _испорченный(папка, *kp, склад), enumerate(взять)))
    мимо = []
    for имя, провалы, беда in вышло:
        поймана = bool(провалы) and not беда
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + (беда or (f"«{провалы[0]}»" + (f" и ещё {len(провалы) - 1}" if len(провалы) > 1 else "")
                                                                            if провалы else "не поймана")))
        if not поймана:
            мимо.append(имя)
    print("\nПОРЧИ:", f"{len(взять)}, все пойманы" if not мимо else f"не пойманы {len(мимо)} из {len(взять)}: {мимо}")
    return not мимо


def main():
    дано = {a.split("=")[0]: a.partition("=")[2] for a in sys.argv[1:]}
    какие = дано.get("--часть") or "".join(ЧАСТИ)
    if "--итог" in дано:                                           # прогон порчи: одной строкой, для старшего процесса
        ТИХО[0], упал = True, ""
        try:
            прогон(какие)
        except Exception as e:                                     # noqa: BLE001
            упал = f"прогон упал: {type(e).__name__}: {e}"[:300]
        print(json.dumps({"провалы": FAIL, "упал": упал}, ensure_ascii=False))
        return 0
    if "--порча" in дано:
        return 0 if порчи(дано["--порча"]) else 1
    прогон(какие)
    print("\nИТОГ:", f"все прошли — пунктов {ВСЕГО[0]}" if not FAIL else f"провалено: {FAIL}")
    if FAIL:
        return 1
    if "--без-порч" in дано or "--часть" in дано:
        return 0
    return 0 if порчи() else 1


if __name__ == "__main__":
    sys.exit(main())
