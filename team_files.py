"""Чаты сотрудников: вложения и голосовые — проверка, хранение, расшифровка.

Имени и типу из запроса не верим: тип сверяется с первыми байтами, голосовое
разбирает ffprobe. Файлы лежат в team_private/ — этого каталога сервер не
раздаёт, вложение отдаёт только ручка с проверкой прав (team_routes).

Голосовое приводится к MP4 (AAC): запись из браузера андроида — WebM, и айфон
играет её не всегда. Длительность и рисунок громкости считаем по звуку, а не по
словам страницы. Запись, которую человек обрезал или дописал, страница шлёт
в WAV — её приводим так же.

Звук любой записи сводится (team_sound): микрофон в браузере отдаёт его как
есть — тихо, с тихой первой фразой, с пиками выше шкалы. Сначала замер хода
громкости, по нему план, потом одна команда ffmpeg: усиление до общей громкости,
шумоподавление, поправка по фразам, ограничитель, AAC. Так идёт каждое
голосовое, в том числе присланное уже в AAC, и звук каждого кружка.

Видеосообщение («кружок») — квадрат не больше 480 точек и не длиннее минуты:
кадр и длительность читаем из самого файла. Его приводим к MP4 (H.264, AAC) по
той же причине, что и голос; не вышло со сведением — переводим как раньше, не
вышло и так — остаётся как прислан.

Расшифровку читает тот же движок, что и у поддержки (support_stt): на нашем
сервере, без сети. Он рассчитан на минуту, а здесь запись до двух — режем её на
части по самому тихому месту.

Файл присылает кто угодно из команды, и маленький он только на вид: в таблице MP4
на 48 КБ помещаются миллионы кадров. Поэтому ffmpeg не берёт больше восьми мегабайт
одним куском, кадров в кружке — не больше, чем бывает, а разбор идёт в своих двух
потоках и по одному на человека: через общие отдаются все страницы сайта.
"""
from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import re
import shutil
import subprocess
import sys
import weakref
from array import array
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import support_stt
import team_sound
from team_core import MAX_FILE, need, token

log = logging.getLogger("team")
DIR = Path(__file__).resolve().parent / "team_private"
FREE_MIN = 3 * 1024 ** 3             # меньше на диске не оставляем: рядом живёт база
MAX_VOICE = 121                      # секунд, с запасом на остановку записи
MAX_ROUND = 60                       # секунд длится видеосообщение
ROUND_SIDE = 480                     # точек: сторона его квадратного кадра
ROUND_TAKE = 1080                    # камера без малого кадра снимает крупнее — примем и уменьшим
ROUND_FRAMES = 4000                  # кадров: минута при шестидесяти в секунду — 3600
BARS = 100
TOO_BIG = "Нужен непустой файл до 10 МБ"
NOT_IT = "Формат файла не поддерживается или не совпадает с содержимым"
_BLOB = re.compile(r"[0-9a-f]{32}")
_BAD_NAME = re.compile(r"[/\\\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")
_ALIAS = {"audio/x-wav": "audio/wav", "audio/x-m4a": "audio/mp4", "audio/mp3": "audio/mpeg",
          "application/x-zip-compressed": "application/zip"}
_OFFICE = {"application/vnd.openxmlformats-officedocument." + k for k in
           ("wordprocessingml.document", "spreadsheetml.sheet", "presentationml.presentation")}


def good_name(name: str) -> str:
    need(not _BAD_NAME.search(name))
    return name


def path_of(blob: str) -> Path | None:
    if not isinstance(blob, str) or not _BLOB.fullmatch(blob):
        return None
    p = DIR / blob
    return p if p.is_file() and not p.is_symlink() else None


def prepare():
    DIR.mkdir(mode=0o700, parents=True, exist_ok=True)


def room_left() -> bool:
    return shutil.disk_usage(DIR).free > FREE_MIN


def kind_of(mime, name: str, path: Path, voice: bool) -> str:
    """Тип вложения, если он сходится с содержимым. Активного (html, svg) в
    списке нет: такой файл открылся бы страницей."""
    mime = str(mime or "").split(";")[0].strip().lower()
    if mime in ("", "application/octet-stream"):             # телефон типа не назвал — смотрим по имени
        mime = mimetypes.guess_type(name)[0] or ""
    mime = _ALIAS.get(mime, mime)
    with open(path, "rb") as f:
        d = f.read(16)
    ftyp, brand = d[4:8] == b"ftyp", d[8:12]
    pk = d.startswith(b"PK\x03\x04")
    ok = {
        "image/jpeg": d.startswith(b"\xff\xd8\xff"),
        "image/png": d.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/webp": d.startswith(b"RIFF") and brand == b"WEBP",
        "image/gif": d.startswith((b"GIF87a", b"GIF89a")),
        "image/heic": ftyp and brand in (b"heic", b"heix", b"mif1"),
        "image/heif": ftyp and brand in (b"heic", b"heix", b"mif1"),
        "image/avif": ftyp and brand in (b"avif", b"avis"),
        "audio/ogg": d.startswith(b"OggS"),
        "audio/webm": d.startswith(b"\x1aE\xdf\xa3"),
        "video/webm": d.startswith(b"\x1aE\xdf\xa3"),
        "audio/wav": d.startswith(b"RIFF") and brand == b"WAVE",
        "audio/mpeg": d.startswith((b"ID3", b"\xff\xfb", b"\xff\xf3", b"\xff\xf2")),
        "audio/mp4": ftyp, "video/mp4": ftyp, "video/quicktime": ftyp,
        "application/pdf": d.startswith(b"%PDF-"),
        "application/zip": pk or d.startswith(b"PK\x05\x06"),
        "text/plain": True, **{k: pk for k in _OFFICE},
    }.get(mime)
    need(ok and (not voice or mime.startswith("audio/")), 415, NOT_IT)
    if mime == "text/plain":
        body = path.read_bytes()
        need(b"\x00" not in body, 415, NOT_IT)
        try:
            body.decode("utf-8")
        except UnicodeDecodeError:
            need(False, 415, "Текстовый файл должен быть в UTF-8")
    return mime


# ── голосовое ────────────────────────────────────────────────────────────────
_SAFE = ["-max_alloc", "8000000", "-v", "error", "-protocol_whitelist", "file",
         "-format_whitelist", "mov,ogg,matroska,webm,wav", "-threads", "1"]
_VOICE_KINDS = (("matroska", "opus"), ("ogg", "opus"), ("mov", "aac"), ("mov", "opus"), ("wav", "pcm_s16le"))


_POOL = ThreadPoolExecutor(2, thread_name_prefix="team-media")
_TURN: weakref.WeakValueDictionary = weakref.WeakValueDictionary()        # человек → его очередь


async def _heavy(who: str, work, path: Path):
    turn = _TURN.get(who)
    if turn is None:
        turn = _TURN[who] = asyncio.Lock()
    async with turn:
        return await asyncio.get_running_loop().run_in_executor(_POOL, work, path)


def _run(command: list, timeout: float, errors: bool = False):
    """Вывод команды; с errors — пара (вывод, поток ошибок)."""
    done = subprocess.run(command, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE if errors else subprocess.DEVNULL,
                          stdout=subprocess.PIPE, timeout=timeout, check=True)
    return (done.stdout, done.stderr) if errors else done.stdout


def _sound(path: Path, voice: bool, limit: int) -> tuple[list, str, Path | None]:
    """Замер записи и план сведения → (входы ffmpeg, граф до метки [snd], файл кривой усиления или None)."""
    cut = ["-t", str(limit), "-f", "null", "-"]
    full, low = _run(["ffmpeg", *_SAFE, "-xerror", "-i", str(path), "-filter_complex", team_sound.meter(voice),
                      "-map", "[full]", *cut, "-map", "[hush]", *cut, "-map", "[low]", *cut], 20, errors=True)
    try:
        plan = team_sound.plan(team_sound.levels(full), team_sound.levels(low), team_sound.hush(full))
    except Exception:                                        # ошибка расчёта не должна стоить человеку записи
        log.exception("[team] сведение звука: расчёт не удался, запись идёт без правки громкости")
        plan = {"pre": 0.0, "dyn": None, "nr": None}
    inputs, gain = ["-i", str(path)], None
    if plan["dyn"] is not None:
        gain = path.with_name(path.name + ".gain.wav")
        gain.write_bytes(team_sound.curve(plan["dyn"]))
        inputs += ["-protocol_whitelist", "file", "-format_whitelist", "wav", "-i", str(gain)]
    return inputs, team_sound.chain(plan, voice), gain


def _bars(raw: bytes) -> list:
    """Рисунок громкости: сто столбиков от 2 до 16."""
    s = array("h", raw[:len(raw) // 2 * 2])
    if sys.byteorder == "big":
        s.byteswap()
    n, out = len(s), []
    for i in range(BARS):
        part = s[i * n // BARS:(i + 1) * n // BARS] or s[:1]
        out.append(max(abs(min(part)), abs(max(part))))
    top = max(1024, max(out))
    return [max(2, round(16 * (v / top) ** 0.62)) for v in out]


def _voice(path: Path) -> tuple[Path, float, list]:
    """Разобрать запись → (файл MP4 со сведённым звуком, секунды, столбики). Чужое — ValueError."""
    gain = None
    try:
        meta = json.loads(_run(["ffprobe", *_SAFE, "-show_entries",
                                "format=format_name:stream=codec_type,codec_name,channels", "-of", "json",
                                "-i", str(path)], 8))
        stream, = meta["streams"]
        box = meta["format"]["format_name"].split(",")[0]
        if (stream["codec_type"] != "audio" or stream["channels"] not in (1, 2)
                or (box, stream["codec_name"]) not in _VOICE_KINDS):
            raise ValueError("stream")
        inputs, graph, gain = _sound(path, True, MAX_VOICE + 1)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        raise ValueError("format") from e
    out, cut = path.with_name(path.name + ".m4a"), ["-t", str(MAX_VOICE + 1)]
    try:
        # Одна команда: файл и тот же звук в 8 кГц — длительность и рисунок берём с того, что услышат.
        raw = _run(["ffmpeg", *_SAFE, "-y", *inputs, "-filter_complex", graph + ";[snd]asplit[sndfile][sndpcm]",
                    "-map", "[sndfile]", *team_sound.AAC, *cut, "-movflags", "+faststart", "-map_metadata", "-1",
                    "-f", "mp4", str(out),
                    "-map", "[sndpcm]", "-ac", "1", "-ar", "8000", *cut, "-f", "s16le", "pipe:1"], 90)
        seconds = len(raw) / 16000
        if not 0.3 <= seconds <= MAX_VOICE:
            raise ValueError("duration")
        path.unlink()
        return out, round(seconds, 2), _bars(raw)
    except BaseException:
        out.unlink(missing_ok=True)
        raise
    finally:
        if gain:
            gain.unlink(missing_ok=True)


def can_check() -> bool:
    return bool(shutil.which("ffprobe") and shutil.which("ffmpeg"))


async def accept_voice(path: Path, who: str = "") -> tuple[Path, float, list]:
    need(can_check(), 503, "Голосовые сейчас недоступны")
    try:
        return await _heavy(who, _voice, path)
    except ValueError as e:
        need(False, 400 if str(e) == "duration" else 415,
             "Длительность записи должна быть до двух минут" if str(e) == "duration" else NOT_IT)
    except (OSError, subprocess.SubprocessError):
        need(False, 503, "Не удалось сохранить запись. Повторите ещё раз")


# ── видеосообщение ───────────────────────────────────────────────────────────
_ROUND_VIDEO = ("vp8", "vp9", "h264", "hevc")
_ROUND_AUDIO = ("opus", "aac", "vorbis")


def _round(path: Path) -> tuple[Path, float, str, str]:
    """Проверить кружок → (файл, секунды, тип, имя). Чужое — ValueError."""
    try:
        meta = json.loads(_run(["ffprobe", *_SAFE, "-show_entries",
                                "format=format_name:stream=codec_type,codec_name,width,height,channels",
                                "-of", "json", "-i", str(path)], 8))
        box = meta["format"]["format_name"].split(",")[0]
        video = [s for s in meta["streams"] if s["codec_type"] == "video"]
        audio = [s for s in meta["streams"] if s["codec_type"] == "audio"]
        if box not in ("matroska", "mov") or len(video) != 1 or len(audio) > 1:
            raise ValueError("stream")
        v = video[0]
        side = int(v["width"])
        if (v["codec_name"] not in _ROUND_VIDEO or not 0 < side == int(v["height"]) <= ROUND_TAKE
                or any(a["codec_name"] not in _ROUND_AUDIO or a["channels"] not in (1, 2) for a in audio)):
            raise ValueError("stream")
        # Запись из браузера длительности в заголовке не несёт: считаем по кадрам.
        marks = _run(["ffprobe", *_SAFE, "-select_streams", "v:0", "-show_entries", "packet=pts_time",
                      "-of", "csv=p=0", "-i", str(path)], 15).split()
        times = [float(t.strip(b",")) for t in marks if t.strip(b",") not in (b"", b"N/A")]
        if len(times) > ROUND_FRAMES:
            raise ValueError("frames")
        seconds = max(times) - min(times) if len(times) > 1 else 0.0
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as e:
        raise ValueError("format") from e
    if not 0.3 <= seconds <= MAX_ROUND + 1:
        raise ValueError("duration")
    mime, name = ("video/webm", "round.webm") if box == "matroska" else ("video/mp4", "round.mp4")
    ready = box == "mov" and v["codec_name"] == "h264" and side <= ROUND_SIDE
    side = min(side, ROUND_SIDE) // 2 * 2
    # Опорный кадр — раз в секунду, как пишет приложение: при смене скорости айфон начинает с ближайшего, и ролик прыгал.
    picture = (["-c:v", "copy"] if ready else
               ["-vf", f"scale={side}:{side},setsar=1", "-fps_mode", "vfr", "-c:v", "libx264", "-force_key_frames", "expr:gte(t,n_forced)",
                "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-threads", "2"])
    tail = ["-t", str(MAX_ROUND + 1), "-movflags", "+faststart", "-map_metadata", "-1", "-f", "mp4"]
    out = path.with_name(path.name + ".mp4")

    def mastered():
        """Картинка как есть или в H.264, звук сведён; время звука не трогаем — он идёт в ногу с картинкой."""
        inputs, graph, gain = _sound(path, False, MAX_ROUND + 1)
        try:
            _run(["ffmpeg", *_SAFE, "-y", *inputs, "-filter_complex", graph, "-map", "0:v:0", "-map", "[snd]",
                  *picture, *team_sound.AAC, *tail, str(out)], 90)
        finally:
            if gain:
                gain.unlink(missing_ok=True)

    def plain():
        sound = ["-c:a", "copy"] if ready and all(a["codec_name"] == "aac" for a in audio) else \
                ["-c:a", "aac", "-b:a", "128k", "-ac", "1"]
        _run(["ffmpeg", *_SAFE, "-y", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0?", *picture, *sound,
              *tail, str(out)], 90)

    for make in ((mastered, plain) if audio else (plain,)):
        try:
            make()
            if out.stat().st_size and out.stat().st_size <= MAX_FILE:
                path.unlink()
                return out, round(seconds, 2), "video/mp4", "round.mp4"
        except (OSError, subprocess.SubprocessError):
            pass                                             # не вышло — следующим способом или как прислан
        out.unlink(missing_ok=True)
    return path, round(seconds, 2), mime, name


async def accept_round(path: Path, who: str = "") -> tuple[Path, float, str, str]:
    need(can_check(), 503, "Видеосообщения сейчас недоступны")
    try:
        return await _heavy(who, _round, path)
    except ValueError as e:
        need(False, 400 if str(e) == "duration" else 415,
             "Длительность видеосообщения до 60 секунд" if str(e) == "duration" else NOT_IT)
    except (OSError, subprocess.SubprocessError):
        need(False, 503, "Не удалось сохранить запись. Повторите ещё раз")


def keep(tmp: Path) -> str:
    """Принятое вложение — на постоянное место; имя на диске случайное."""
    blob = token()
    tmp.rename(DIR / blob)
    return blob


# ── расшифровка ──────────────────────────────────────────────────────────────
_RATE = 16000 * 2                    # байт в секунде: 16 кГц, 16 бит, моно


def _cut(pcm: bytes) -> list:
    """Запись длиннее минуты — на части. Режем по самому тихому месту."""
    out = []
    while len(pcm) > 60 * _RATE:
        best, where = None, 58 * _RATE
        for at in range(46 * _RATE, 58 * _RATE, _RATE // 5):
            s = array("h", pcm[at:at + _RATE // 5])
            loud = sum(abs(v) for v in s)
            if best is None or loud < best:
                best, where = loud, at + _RATE // 10
        where -= where % 2
        out.append(pcm[:where])
        pcm = pcm[where:]
    return out + [pcm]


async def _pcm(path: Path) -> bytes:
    return await support_stt._exec(
        ["ffmpeg", *_SAFE, "-xerror", "-i", str(path), "-map", "0:a:0", "-af", "asetpts=N/SR/TB",
         "-ac", "1", "-ar", "16000", "-t", str(MAX_VOICE), "-f", "s16le", "pipe:1"], timeout=30)


async def transcribe(path: Path) -> str:
    """Текст записи; речи не слышно — пусто. support_stt.Busy — повторить позже."""
    if not support_stt.available():
        raise support_stt.Busy("off")
    try:
        pcm = await _pcm(path)
    except asyncio.TimeoutError as e:
        raise support_stt.Busy("slow") from e
    except (subprocess.SubprocessError, OSError) as e:
        raise ValueError("audio") from e
    if len(pcm) < _RATE * 3 // 10:
        return ""
    return " ".join(t for t in [await support_stt.read(p) for p in _cut(pcm)] if t)


__all__ = ["DIR", "MAX_FILE", "MAX_ROUND", "MAX_VOICE", "ROUND_SIDE", "TOO_BIG", "accept_round", "accept_voice",
           "good_name", "keep", "kind_of", "path_of", "prepare", "room_left", "transcribe"]
