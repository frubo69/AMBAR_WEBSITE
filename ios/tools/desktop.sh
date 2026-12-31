#!/bin/zsh
# Положить владельцу на рабочий стол «Поставить STAR на айфон»: двойной щелчок — и установка идёт сама.
# Исходники — рядом с данными программ, а не на столе и не в рабочем дереве: дерево однажды уберут, а к папкам стола
# Терминал каждый раз спрашивал бы доступ. Запускать после каждой правки приложения.
set -e
FROM=${0:a:h:h}
HOUSE="$HOME/Library/Application Support/AMBAR-STAR/ios"
DOOR="$HOME/Desktop/Поставить STAR на айфон.command"

$FROM/webrtc.sh
mkdir -p $HOUSE
rsync -a --delete --exclude /build --exclude /Config/Local.xcconfig --exclude .DS_Store --exclude xcuserdata $FROM/ $HOUSE/
print -r -- '#!/bin/zsh
exec "$HOME/Library/Application Support/AMBAR-STAR/ios/install.command"' > $DOOR
chmod +x $DOOR
print -r -- "Готово: $DOOR"
