#!/bin/sh
# Движок расшифровки голосовых поддержки (support_stt.py): свой Python и модель,
# отдельно от приложения. Ставится один раз, от root:
#
#     sh /opt/ambar/deploy/stt-install.sh [medium|small]
#
# Что делает: окружение Python в /opt/ambar-stt/venv; пакеты из
# stt-requirements.txt — только готовые сборки с PyPI, версии закреплены; модель
# распознавания речи Whisper с Hugging Face (Systran/faster-whisper-<размер>) в
# /opt/ambar-stt/models/<размер>; ссылку /opt/ambar-stt/model на неё.
#
# Сеть нужна только здесь, при установке. Работающий движок в сеть не ходит и не
# может: приложение запускает его в пространстве без сети (support_stt._cage).
#
# medium точнее (не путает номер заказа и имена), на запись в 10 секунд уходит
# около 17 секунд и до 1,8 ГБ памяти; small — около 7 секунд и 0,7 ГБ. Сменить
# модель — запустить ещё раз с другим размером; перезапуск приложения не нужен.
set -e
SIZE="${1:-medium}"
HERE="$(cd "$(dirname "$0")" && pwd)"
STT="${SUPPORT_STT_HOME:-/opt/ambar-stt}"
mkdir -p "$STT/models"
cd "$STT"
[ -x venv/bin/python ] || python3 -m venv venv
venv/bin/pip install --disable-pip-version-check --only-binary=:all: -r "$HERE/stt-requirements.txt"
HF_HUB_DISABLE_TELEMETRY=1 venv/bin/python -c "
from huggingface_hub import snapshot_download
snapshot_download('Systran/faster-whisper-$SIZE', local_dir='$STT/models/$SIZE')"
ln -sfn "models/$SIZE" "$STT/model"
echo "движок расшифровки: $STT, модель $SIZE"
