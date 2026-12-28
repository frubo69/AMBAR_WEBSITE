"""Расшифровка одной записи. Запускается отдельным процессом из support_stt.py.

Работает не в окружении сервера, а в своём (/opt/ambar-stt/venv): в нём
faster-whisper. Аргументы: папка модели и число потоков. Звук — в stdin: моно,
16 кГц, 16 бит. Ответ — одна строка JSON в stdout: {"text": …, "lang": …}.

В сеть не ходит: модель берётся только с диска, телеметрия библиотек выключена,
а на сервере у процесса сети нет вовсе (см. support_stt._cage). Ничего не пишет
на диск и ничего не печатает, кроме ответа.
"""
import json
import os
import sys


def main() -> int:
    model_dir, threads = sys.argv[1], max(1, int(sys.argv[2]))
    pcm = sys.stdin.buffer.read()
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["ORT_DISABLE_TELEMETRY"] = "1"
    import numpy as np
    try:                                    # onnxruntime (им ищут речь в записи) умеет слать телеметрию
        import onnxruntime
        onnxruntime.disable_telemetry_events()
    except Exception:                       # noqa: BLE001 — версия без такой ручки: сети у процесса всё равно нет
        pass
    from faster_whisper import WhisperModel

    audio = np.frombuffer(pcm[:len(pcm) // 2 * 2], dtype="<i2").astype("float32") / 32768.0
    model = WhisperModel(model_dir, device="cpu", compute_type="int8", cpu_threads=threads,
                         num_workers=1, local_files_only=True)
    # vad_filter: тишину и шум до модели не доводим — на них она выдумывает слова.
    # condition_on_previous_text=False: ошибка в начале записи не тянется до конца.
    segments, info = model.transcribe(audio, beam_size=5, vad_filter=True,
                                      condition_on_previous_text=False)
    text = " ".join(s.text.strip() for s in segments if s.text and s.text.strip())
    # ensure_ascii: ответ читается одинаково при любой локали процесса.
    sys.stdout.write(json.dumps({"text": text, "lang": info.language or ""}, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
