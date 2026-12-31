#!/bin/zsh
# Библиотека звонков WebRTC, готовая сборка компании LiveKit: скачать, сверить контрольную сумму, распаковать.
# В репозиторий она не кладётся. Запускать можно сколько угодно раз: лежит нужная — ничего не делает.
#
# Адрес и сумма — из описания пакета самой LiveKit (Package.swift выпуска):
# https://github.com/livekit/webrtc-xcframework/blob/150.7871.10/Package.swift
set -e
VERSION=150.7871.10
SUM=8a521ec9ce843b143310c92260077717d3ddb4df82c21f3d99da92c455b7dd60
NAME=LiveKitWebRTC.xcframework
URL=https://github.com/livekit/webrtc-xcframework/releases/download/$VERSION/$NAME.zip

HERE=${0:a:h}
DIR=$HERE/Vendor
MARK=$DIR/.version
[[ -d $DIR/$NAME && "$(cat $MARK 2>/dev/null)" == $SUM ]] && exit 0

mkdir -p $DIR
# Уже скачанный архив можно подсунуть: ios/webrtc.sh путь/к/архиву.zip
ZIP=${1:-$DIR/$NAME.zip}
if [[ -z $1 ]]; then
  echo "Скачиваю библиотеку звонков (687 МБ, один раз)…"
  curl -fL --retry 5 --retry-delay 2 -C - --progress-bar -o $ZIP $URL
fi
if [[ "$(shasum -a 256 $ZIP | cut -d' ' -f1)" != $SUM ]]; then
  [[ -z $1 ]] && rm -f $ZIP
  echo "Контрольная сумма библиотеки не сошлась. Запустите ещё раз." >&2
  exit 1
fi
NEW=$(mktemp -d $DIR/new.XXXXXX)
trap 'rm -rf $NEW' EXIT
# Нужны три среза из девяти: телефон, симулятор и мак (стенд). Отладочные таблицы не нужны.
unzip -q $ZIP "$NAME/Info.plist" "$NAME/LICENSE" "$NAME/ios-arm64/LiveKitWebRTC.framework/*" \
  "$NAME/ios-arm64_x86_64-simulator/LiveKitWebRTC.framework/*" \
  "$NAME/ios-arm64_x86_64-maccatalyst/LiveKitWebRTC.framework/*" -d $NEW
/usr/bin/python3 -I - $NEW/$NAME/Info.plist <<'P'
import plistlib, sys
d = plistlib.load(open(sys.argv[1], "rb"))
keep = ("ios-arm64", "ios-arm64_x86_64-simulator", "ios-arm64_x86_64-maccatalyst")
d["AvailableLibraries"] = [x for x in d["AvailableLibraries"] if x["LibraryIdentifier"] in keep]
for x in d["AvailableLibraries"]:
    x.pop("DebugSymbolsPath", None)
plistlib.dump(d, open(sys.argv[1], "wb"))
P
rm -rf $DIR/$NAME
mv $NEW/$NAME $DIR/$NAME
[[ -z $1 ]] && rm -f $ZIP
print -r -- $SUM > $MARK
echo "Библиотека звонков готова."
