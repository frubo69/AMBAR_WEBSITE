"""Поддержка: расшифровка голосового — текстом, на нашем же сервере.

Запись клиента никуда не уходит. Её читает открытая модель распознавания речи
Whisper (движок faster-whisper), которая лежит на этой же машине: сторонних
сервисов, ключей и платы за минуты нет. Язык модель определяет сама.

Движок живёт отдельно от приложения — в своей папке и со своим Python, чтобы
его библиотеки не смешивались с библиотеками сервера. На каждую запись
запускается отдельный процесс (support_stt_run.py): веб-цикл не занят, память
после записи свободна, зависший процесс снимается по сроку. Звук перед этим
раскодирует ffmpeg под теми же пределами, что и при приёме записи
(support_voice.bounded), — движок получает уже голые отсчёты, а не файл из сети.

Движок заперт (_cage): на сервере он запускается в своём сетевом пространстве,
где сети нет вовсе, и от «nobody», без прав сервера. Это не предосторожность на
всякий случай: одна из его библиотек (onnxruntime) умеет слать телеметрию
своему издателю. Она выключена и настройкой, но обещание «запись не покидает
сервер» держится не на настройке чужой библиотеки, а на том, что выйти процессу
некуда. Запереть нечем (Linux без root или без unshare/setpriv) — расшифровки
нет: лучше без текста, чем с дырой наружу.

Папки движка нет — расшифровки нет, голосовые работают как работали.

Ставится движок на сервер один раз: deploy/stt-install.sh. Модель — папка
/opt/ambar-stt/model (ссылка на models/<размер>). Средняя (medium) точнее и
втрое медленнее малой (small): номер заказа и имена малая путает. Сменить —
переставить ссылку, код при этом не трогается.
"""
from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import support_voice

HOME = Path(os.environ.get("SUPPORT_STT_HOME") or "/opt/ambar-stt")
RUNNER = Path(__file__).resolve().with_name("support_stt_run.py")
TIMEOUT = 150                                   # секунд на запись: минута речи укладывается с запасом
THREADS = max(1, min(3, (os.cpu_count() or 2) - 1))    # одно ядро всегда остаётся сайту

# На шуме и тишине Whisper иногда «слышит» подписи из роликов, на которых
# учился. В обращении в поддержку таких слов не бывает — это не речь клиента.
_GHOST_PARTS = ("dimatorzok", "amara.org", "редактор субтитров", "субтитры сделал",
                "субтитры создавал", "субтитры делал", "субтитры подогнал")
_GHOST_WHOLE = {"продолжение следует", "спасибо за просмотр", "подписывайтесь на канал",
                "thanks for watching", "thank you for watching"}


class Busy(RuntimeError):
    """Сейчас не получилось: движок упал или не уложился в срок. Можно повторить."""


# Движок на машине один: голосовые клиентов и чаты сотрудников (team_routes.py)
# читаются по очереди. Два сразу не поместились бы в память.
_ONE = asyncio.Lock()


def _cage() -> list | None:
    """Чем запереть движок: без сети и без прав сервера. None — запереть нечем.

    Не Linux — машина разработчика: там движок слышит только выдуманные записи
    стенда, и запирать его нечем и незачем."""
    if not sys.platform.startswith("linux"):
        return []
    if os.geteuid() != 0 or not (shutil.which("unshare") and shutil.which("setpriv")):
        return None
    try:
        import pwd
        who = pwd.getpwnam("nobody")
    except (ImportError, KeyError):
        return None
    return ["unshare", "--net", "--", "setpriv", f"--reuid={who.pw_uid}", f"--regid={who.pw_gid}",
            "--clear-groups", "--no-new-privs"]


def available() -> bool:
    """Стоит ли на этой машине движок с моделью — и есть ли чем его запереть."""
    return bool((HOME / "venv" / "bin" / "python").is_file() and (HOME / "model" / "model.bin").is_file()
                and RUNNER.is_file() and shutil.which("ffmpeg") and _cage() is not None)


def clean(text) -> str:
    """Текст от модели → то, что покажем людям. Пусто — речи в записи не слышно."""
    t = " ".join(str(text or "").split())
    low = t.lower()
    if any(g in low for g in _GHOST_PARTS):
        return ""
    if re.sub(r"[\W_]+", " ", low).strip() in _GHOST_WHOLE:
        return ""
    return t


async def _exec(cmd: list, *, data: bytes | None = None, timeout: float, env: dict | None = None) -> bytes:
    """Отдельный процесс со сроком. Не уложился или нас отменили — процесс снят."""
    proc = await asyncio.create_subprocess_exec(
        *cmd, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(data), timeout)
    except BaseException:
        with contextlib.suppress(ProcessLookupError):
            proc.kill()
        raise
    if proc.returncode:
        raise subprocess.CalledProcessError(proc.returncode, cmd[0])
    return out


async def _pcm(path: Path) -> bytes:
    """Запись → моно, 16 кГц, 16 бит: то, что читает модель. Пределы — те же, что при
    приёме: бывает файл, который принят только потому, что лишнее в нём отброшено."""
    return await _exec(
        [*support_voice.bounded("ffmpeg"), "-xerror",
         "-i", str(path), "-map", "0:a:0", "-af", "asetpts=N/SR/TB", "-ac", "1", "-ar", "16000",
         "-t", "61", "-f", "s16le", "pipe:1"], timeout=20)


async def _engine(pcm: bytes) -> str:
    cage = _cage()
    if cage is None:
        raise Busy("cage")
    cmd = [str(HOME / "venv" / "bin" / "python"), "-I", str(RUNNER), str(HOME / "model"), str(THREADS)]
    if shutil.which("nice"):
        cmd = ["nice", "-n", "10", *cmd]            # сайт важнее: расшифровка уступает ему процессор
    if shutil.which("choom"):
        cmd = ["choom", "-n", "1000", "--", *cmd]   # кончится память — снимут движок, а не базу и не сайт
    # Окружение — своё, с нуля: ни ключей сервера, ни его настроек движку не видно.
    env = {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "HOME": "/nonexistent", "HF_HUB_OFFLINE": "1",
           "ORT_DISABLE_TELEMETRY": "1", "OMP_NUM_THREADS": str(THREADS)}
    try:
        out = await _exec([*cage, *cmd], data=pcm, timeout=TIMEOUT, env=env)
        return str(json.loads(out)["text"])
    except (subprocess.SubprocessError, asyncio.TimeoutError, OSError, ValueError, KeyError, TypeError) as e:
        raise Busy(type(e).__name__) from e


async def transcribe(path: Path) -> str:
    """Текст записи. Пустая строка — речи не слышно. Busy — попробовать позже;
    ValueError — запись не читается, повтор не поможет."""
    if not available():
        raise Busy("off")
    try:
        pcm = await _pcm(Path(path))
    except asyncio.TimeoutError as e:               # машина занята — запись тут ни при чём
        raise Busy("slow") from e
    except (subprocess.SubprocessError, OSError) as e:
        raise ValueError("audio") from e
    if len(pcm) < 16000 * 2 * 3 // 10:              # короче трети секунды: слушать нечего
        return ""
    return await read(pcm)


async def read(pcm: bytes) -> str:
    """Текст по голым отсчётам (моно, 16 кГц, 16 бит), не длиннее минуты."""
    async with _ONE:
        return clean(await _engine(pcm))
