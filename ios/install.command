#!/bin/zsh
# Поставить STAR на айфоны, подключённые к этому маку: двойной щелчок — и дальше он сам скажет, чего не хватает.
# Бесплатная подпись Apple живёт семь дней, потом запустить ещё раз: вход и всё остальное на айфоне сохранится.
cd ${0:a:h}
CONF=Config/Local.xcconfig
LOG=build/install.log
LIST=build/devices.json
APP=build/Build/Products/Release-iphoneos/STAR.app
mkdir -p build

say()  { print -r -- $'\n'"$1" }
stop() { say "$1"; exit 1 }

# Что пошло не так — словами. Узнаём по ответу Xcode или айфона.
explain() {
  # Xcode: только строки ошибок и без чужих айфонов — он перечисляет все, какие помнит, и у каждого своя беда.
  local text="$(grep -E "error:|errSec" $LOG | awk -v me="$udid" '!/ id:/ || index($0, me)')"
  [[ -n $text ]] || text="$(<$LOG)"                                    # айфон: весь ответ
  case ${text:l} in
    *"maximum number of installed apps"*|*"maximum number of apps"*)
      print "На айфоне уже три приложения с бесплатной подписью, больше Apple не разрешает. Удалите одно из них и запустите этот файл снова." ;;
    *"maximum app id limit"*)
      print "Apple не даёт бесплатной учётной записи больше десяти новых приложений за неделю. Попробуйте через несколько дней." ;;
    *"no account"*|*"unable to log in"*|*"session has expired"*|*"sign in to your account"*|*"requires a development team"*)
      print "Xcode вышел из учётной записи Apple. Откройте Xcode → Settings → Apple Accounts, войдите снова и запустите этот файл ещё раз." ;;
    *"errsecinternalcomponent"*|*"user interaction is not allowed"*|*"user canceled"*)
      print "Мак не дал подписать приложение. Запустите этот файл снова, на вопрос о связке ключей введите пароль от мака и нажмите «Всегда разрешать»." ;;
    *"developer mode"*)
      print "На айфоне выключен режим разработчика: Настройки → Конфиденциальность и безопасность → Режим разработчика. Включите — айфон перезагрузится — и запустите этот файл снова." ;;
    *"unlock"*|*"is locked"*|*"passcode"*)
      print "Айфон заблокирован. Разблокируйте его и запустите этот файл снова." ;;
    *"is not installed. please download"*|*"developer disk image"*|*"not supported by this version of xcode"*)
      print "Xcode старше, чем система айфона. Обновите Xcode и запустите этот файл снова." ;;
    *"preparing"*|*"is busy"*|*"waiting for all destinations"*|*"unable to find a destination"*)
      print "Xcode ещё готовит айфон — так бывает при первом подключении. Не отключайте кабель, держите айфон разблокированным и запустите этот файл снова через пару минут." ;;
    *"could not resolve host"*|*"internet connection appears to be offline"*|*"communication with apple failed"*)
      print "Не получилось связаться с Apple. Проверьте интернет и запустите этот файл снова." ;;
    *)
      print -r -- $text | tail -4
      print "Весь журнал: $PWD/$LOG" ;;
  esac
}

# ── Xcode ──────────────────────────────────────────────────────────────────
if ! xcodebuild -version &>/dev/null; then
  export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer      # стоит, но выбран не он: своё — только на этот запуск
  if ! OUT="$(xcodebuild -version 2>&1)"; then
    [[ $OUT == *license* ]] && stop "Откройте Xcode один раз, примите условия и запустите этот файл снова."
    stop "Нужен Xcode. Поставьте его из App Store, откройте один раз и запустите этот файл снова."
  fi
fi

# ── учётная запись Apple: годится обычный Apple ID ─────────────────────────
TEAMS=(${(f)"$(defaults export com.apple.dt.Xcode - 2>/dev/null | /usr/bin/python3 -I -c '
import plistlib, sys
try: d = plistlib.loads(sys.stdin.buffer.read())
except Exception: d = {}
teams = {t["teamID"]: bool(t.get("isFreeProvisioningTeam")) for l in d.get("IDEProvisioningTeamByIdentifier", {}).values() for t in l}
print(*sorted(teams, key=teams.get), sep="\n")')"})
TEAM=$(sed -n 's/^DEVELOPMENT_TEAM *= *//p' $CONF 2>/dev/null)
if [[ -z $TEAM ]] || { (( $#TEAMS )) && (( ! $TEAMS[(Ie)$TEAM] )) }; then
  (( $#TEAMS )) || stop "В Xcode нет вашей учётной записи Apple. Откройте Xcode → Settings → Apple Accounts, нажмите «+» и войдите своим Apple ID — платный не нужен. Потом запустите этот файл снова."
  TEAM=$TEAMS[1]
  print -r -- "// Личное, в репозиторий не попадает: команда Apple и имя пакета. Можно поправить руками.
DEVELOPMENT_TEAM = $TEAM
STAR_BUNDLE_ID = team.ambar.star.${TEAM:l}" > $CONF
fi

# ── айфоны: на кабеле, а если таких нет — в той же сети вайфай ─────────────
phones() {
  xcrun devicectl list devices --json-output $LIST &>/dev/null
  /usr/bin/python3 -I - $LIST <<'P'
import json, sys
try: found = json.load(open(sys.argv[1]))["result"]["devices"]
except Exception: found = []
rows = []
for d in found:
    h, c, p = (d.get(k) or {} for k in ("hardwareProperties", "connectionProperties", "deviceProperties"))
    if h.get("reality") == "simulated" or h.get("deviceType") != "iPhone": continue
    wired, paired = c.get("transportType") == "wired", c.get("pairingState") == "paired"
    if not wired and (not paired or c.get("tunnelState") == "unavailable"): continue
    state = "trust" if not paired else "mode" if p.get("developerModeStatus") == "disabled" else "ok"
    rows.append((wired, state, d["identifier"], h.get("udid") or "", p.get("name") or h.get("marketingName") or "айфон"))
if any(r[0] for r in rows): rows = [r for r in rows if r[0]]
for r in rows: print("|".join(r[1:]))
P
}
FOUND="$(phones)"
if [[ -z $FOUND ]]; then
  say "Подключите айфон кабелем, разблокируйте его и нажмите «Доверять»."
  for i in {1..90}; do sleep 2; FOUND="$(phones)"; [[ -n $FOUND ]] && break; done
  [[ -n $FOUND ]] || stop "Мак не видит айфон. Попробуйте другой кабель и запустите этот файл снова."
fi
if [[ $'\n'$FOUND == *$'\n'trust\|* ]]; then
  say "Разблокируйте айфон, нажмите «Доверять» и введите код-пароль."
  for row in ${(f)FOUND}; do [[ $row == trust\|* ]] && xcrun devicectl manage pair --timeout 90 --device ${${(s:|:)row}[2]} &>/dev/null; done
  for i in {1..60}; do FOUND="$(phones)"; [[ $'\n'$FOUND != *$'\n'trust\|* ]] && break; sleep 2; done
fi

# ── собрать и поставить ────────────────────────────────────────────────────
./webrtc.sh || stop "Библиотека звонков не скачалась. Проверьте интернет и запустите этот файл снова."

DONE=0 FAILED=0
for row in ${(f)FOUND}; do
  part=("${(@s:|:)row}")
  state=$part[1] id=$part[2] udid=$part[3] name=$part[4]
  case $state in
    trust) say "«$name»: нажмите на нём «Доверять» и запустите этот файл снова."; FAILED=1; continue ;;
    mode)  say "«$name»: включите режим разработчика — Настройки → Конфиденциальность и безопасность → Режим разработчика. Айфон перезагрузится. Потом запустите этот файл снова."; FAILED=1; continue ;;
  esac

  say "«$name»: собираю приложение, это минута-две. Спросят доступ к связке ключей — введите пароль от мака и нажмите «Всегда разрешать»."
  if ! xcodebuild -project STAR.xcodeproj -scheme STAR -configuration Release -destination "id=$udid" -destination-timeout 300 -derivedDataPath build \
       -allowProvisioningUpdates -allowProvisioningDeviceRegistration build > $LOG 2>&1; then
    say "«$name»: не собралось."; explain; FAILED=1; continue
  fi
  if ! xcrun devicectl device install app --device $id $APP > $LOG 2>&1; then
    say "«$name»: не поставилось."; explain; FAILED=1; continue
  fi
  DONE=1
  day="$(security cms -D -i $APP/embedded.mobileprovision 2>/dev/null | /usr/bin/python3 -I -c '
import plistlib, sys
d = plistlib.loads(sys.stdin.buffer.read())["ExpirationDate"]
print(d.day, "января февраля марта апреля мая июня июля августа сентября октября ноября декабря".split()[d.month - 1])' 2>/dev/null)"
  say "«$name»: STAR стоит${day:+, проработает до $day. Потом запустите этот файл ещё раз — вход сохранится}."
  bundle=$(/usr/libexec/PlistBuddy -c "Print CFBundleIdentifier" $APP/Info.plist)
  if ! xcrun devicectl device process launch --device $id $bundle > $LOG 2>&1; then
    text="$(<$LOG)"
    if [[ ${text:l} == *trust* ]]; then
      print "Осталось на айфоне: Настройки → Основные → VPN и управление устройством → ваша учётная запись → «Доверять». Потом откройте STAR."
    else
      print "Откройте STAR на айфоне."
    fi
  fi
done
(( DONE && ! FAILED ))
