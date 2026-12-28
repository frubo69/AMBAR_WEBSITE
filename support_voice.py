"""Поддержка: голосовое сообщение клиента — проверка и хранение записи.

Клиент записывает до минуты прямо в чате. Сюда приходят байты из формы; верить в
них нельзя ничему — ни названию, ни заявленному типу. Запись разбирает ffprobe,
а длительность и рисунок громкости считаются по тому, что на самом деле
раскодировал ffmpeg: в WebM из браузера длительности в заголовке обычно нет
вовсе. Оба запускаются отдельным процессом с коротким сроком и только с
локальным файлом — веб-цикл на это время не занят.

Файлы лежат вне каталогов, которые сервер раздаёт: по ссылке запись не
открывается, её отдаёт только ручка с проверкой прав.

Расшифровка — не здесь, а в support_stt.py: текст встаёт у сообщения позже,
отдельной операцией. Пока на машине нет движка расшифровки, сообщение хранится
со статусом «off» и текста не имеет.
"""
from __future__ import annotations

import asyncio
import json
import re
import secrets
import shutil
import subprocess
import sys
from array import array
from pathlib import Path

MAX_BYTES = 2 * 1024 * 1024
MIN_MS, MAX_MS = 600, 60_000
DIR = Path(__file__).resolve().parent / "support_private" / "voice"

# Последняя буква имени вложения — контейнер: путь к файлу выводится из имени,
# и отдельный указатель «имя → файл» не нужен.
_EXT = {"w": ("webm", "audio/webm"), "o": ("ogg", "audio/ogg"), "m": ("mp4", "audio/mp4")}
_LETTER = {ext: letter for letter, (ext, _mime) in _EXT.items()}
_AID = re.compile(r"^v[A-Za-z0-9]{20}[wom]$")


class BadVoice(ValueError):
    """Запись не принята. args[0] — причина: size | format | duration."""


def available() -> bool:
    """Есть ли на этой машине чем проверять записи. Нет — голосовые выключены:
    принимать звук, который некому проверить, нельзя."""
    return bool(shutil.which("ffprobe") and shutil.which("ffmpeg"))


def _run(command: list) -> bytes:
    return subprocess.run(command, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, timeout=8, check=True).stdout


def probe(path: Path) -> tuple[str, int, list]:
    """Что это за запись на самом деле → (контейнер, миллисекунды, 48 столбиков 0…255)."""
    common = ["-v", "error", "-protocol_whitelist", "file",
              "-format_whitelist", "mov,ogg,matroska,webm", "-threads", "1"]
    try:
        meta = json.loads(_run(["ffprobe", *common, "-show_entries",
                                "format=format_name:stream=codec_type,codec_name,channels,sample_rate",
                                "-of", "json", "-i", str(path)]))
        stream, = meta["streams"]
        ext = {("matroska", "opus"): "webm", ("ogg", "opus"): "ogg",
               ("mov", "aac"): "mp4"}[(meta["format"]["format_name"].split(",")[0],
                                      stream["codec_name"])]
        if (stream["codec_type"] != "audio" or stream["channels"] not in (1, 2)
                or not 8000 <= int(stream["sample_rate"]) <= 96000):
            raise ValueError("stream")
        # Моно, 8 кГц, 16 бит. Потолок чуть выше минуты — чтобы увидеть выход за него.
        raw = _run(["ffmpeg", *common, "-xerror", "-i", str(path), "-map", "0:a:0",
                    "-af", "asetpts=N/SR/TB", "-ac", "1", "-ar", "8000",
                    "-t", "60.1", "-f", "s16le", "pipe:1"])
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError) as exc:
        raise BadVoice("format") from exc
    if not MIN_MS * 16 <= len(raw) <= MAX_MS * 16:
        raise BadVoice("duration")
    samples = array("h", raw[:len(raw) // 2 * 2])
    if sys.byteorder == "big":
        samples.byteswap()
    count = len(samples)
    heights = []
    for i in range(48):
        span = samples[i * count // 48:(i + 1) * count // 48] or samples[:1]
        heights.append(max(abs(min(span)), abs(max(span))))
    peak = max(1024, max(heights))
    bars = [round(255 * (h / peak) ** 0.62) for h in heights]
    return ext, (len(raw) + 15) // 16, bars


async def accept(data: bytes) -> dict:
    """Проверить запись и положить её в закрытый каталог.

    → {attachment_id, duration_ms, waveform}. Отказ — BadVoice, файла не остаётся."""
    if not 0 < len(data) <= MAX_BYTES:
        raise BadVoice("size")
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = DIR / f".in-{secrets.token_hex(8)}"
    try:
        tmp.write_bytes(data)
        ext, ms, bars = await asyncio.to_thread(probe, tmp)
        aid = "v" + secrets.token_hex(10) + _LETTER[ext]
        tmp.rename(DIR / f"{aid}.{ext}")
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    return {"attachment_id": aid, "duration_ms": ms, "waveform": bars}


def path_of(aid: str) -> tuple[Path, str] | None:
    """Файл и тип записи по имени вложения; чужое или битое имя — None."""
    if not isinstance(aid, str) or not _AID.fullmatch(aid):
        return None
    ext, mime = _EXT[aid[-1]]
    p = DIR / f"{aid}.{ext}"
    return (p, mime) if p.is_file() and not p.is_symlink() else None


def discard(aid: str) -> None:
    """Убрать запись попытки, которая не стала сообщением (повтор, отказ)."""
    found = path_of(aid)
    if found:
        found[0].unlink(missing_ok=True)
