#!/bin/zsh
# Все тесты приложения одной командой, прямо на маке: ни телефона, ни симулятора не нужно.
cd ${0:a:h}
mkdir -p build
./webrtc.sh || exit 1
/usr/bin/python3 -I tools/test_install.py || BAD=1
LOG=build/test.log
xcodebuild test -project STAR.xcodeproj -scheme Stand -destination 'platform=macOS,variant=Mac Catalyst' -derivedDataPath build > $LOG 2>&1 || BAD=1
grep -E "^/.*error:|✘|Test run with" $LOG | sort -u
[[ -z $BAD ]] || { print "Не прошло. Весь журнал: $PWD/$LOG"; exit 1 }
