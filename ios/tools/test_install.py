"""Установка одним запуском (ios/install.command) без Xcode и айфона: вместо них — подставные программы.
Запуск: /usr/bin/python3 -I ios/tools/test_install.py"""
import concurrent.futures, datetime, json, os, pathlib, plistlib, shutil, subprocess, tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
APP = "build/Build/Products/Release-iphoneos/STAR.app"
FAKE = r'''#!/usr/bin/python3 -I
import json, os, pathlib, plistlib, sys
box = pathlib.Path(os.environ["BOX"]); me, args = pathlib.Path(sys.argv[0]).name, sys.argv[1:]
plan = json.loads((box / "plan.json").read_text())
with open(box / "calls.txt", "a") as f: f.write(" ".join([me, *args]) + "\n")
def fail(text): sys.stdout.write(text + "\n"); sys.exit(65)
if me == "defaults": sys.stdout.buffer.write(plistlib.dumps({"IDEProvisioningTeamByIdentifier": {"x": plan["teams"]}} if plan["teams"] else {})); sys.exit(0)
if me == "security": sys.stdout.buffer.write((box / "profile").read_bytes()); sys.exit(0)
if me == "xcodebuild":
    if args == ["-version"]: sys.exit(0) if not plan["xcode"] else fail(plan["xcode"])
    if plan["build"]: fail("CompileSwift unlock.swift\n" + plan["build"])
    app = pathlib.Path("build/Build/Products/Release-iphoneos/STAR.app"); app.mkdir(parents=True, exist_ok=True)
    (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "имя.пакета"})); (app / "embedded.mobileprovision").write_text("")
    sys.exit(0)
if args[:3] == ["devicectl", "list", "devices"]:
    n = box / "asked"; k = int(n.read_text()) if n.exists() else 0; n.write_text(str(k + 1))
    shots = plan["phones"]
    pathlib.Path(args[args.index("--json-output") + 1]).write_text(json.dumps({"result": {"devices": shots[min(k, len(shots) - 1)]}})); sys.exit(0)
for word in ("install", "launch"):
    if word in args and plan[word]: fail(plan[word])
'''


def phone(name="Мой", wired=True, paired=True, mode="enabled", tunnel="disconnected", real="physical", kind="iPhone"):
    return {"identifier": f"id-{name}", "hardwareProperties": {"reality": real, "deviceType": kind, "udid": f"udid-{name}", "marketingName": "iPhone"},
            "connectionProperties": {"tunnelState": tunnel, "pairingState": "paired" if paired else "unpaired", **({"transportType": "wired" if wired else "localNetwork"} if tunnel != "unavailable" else {})},
            "deviceProperties": {"name": name, "developerModeStatus": mode}}


TEAM = {"teamID": "ABCDE12345", "isFreeProvisioningTeam": True}
PLAN = {"xcode": "", "teams": [TEAM], "phones": [[phone()]], "build": "", "install": "", "launch": ""}
todo = []


def run(title, *a, **k): todo.append((title, a, k))


def check(title, want=(), no=(), code=0, conf=None, calls=(), no_calls=(), webrtc=0, conf_after=None, **plan):
    with tempfile.TemporaryDirectory() as tmp:
        box = pathlib.Path(tmp); work, fake = box / "ios", box / "bin"
        work.mkdir(); fake.mkdir(); (work / "Config").mkdir()
        shutil.copy(HERE / "install.command", work)
        (work / "webrtc.sh").write_text(f"#!/bin/zsh\nexit {webrtc}\n"); (work / "webrtc.sh").chmod(0o755)
        for name in ("xcodebuild", "xcrun", "defaults", "security", "sleep"):        # ждать в тестах незачем
            (fake / name).write_text(FAKE if name != "sleep" else "#!/bin/sh\n"); (fake / name).chmod(0o755)
        (box / "plan.json").write_text(json.dumps({**PLAN, **plan})); (box / "calls.txt").touch()
        (box / "profile").write_bytes(plistlib.dumps({"ExpirationDate": datetime.datetime(2027, 1, 7, 6, 0)}))
        if conf: (work / "Config/Local.xcconfig").write_text(conf)
        r = subprocess.run(["/bin/zsh", str(work / "install.command")], cwd="/", capture_output=True, text=True, timeout=120,
                           env={"PATH": f"{fake}:/usr/bin:/bin", "BOX": tmp, "HOME": tmp, "LANG": "ru_RU.UTF-8"})
        out, log = r.stdout, (box / "calls.txt").read_text()
        config = (work / "Config/Local.xcconfig").read_text() if (work / "Config/Local.xcconfig").exists() else ""
        miss = [f"нет «{w}»" for w in want if w not in out] + [f"лишнее «{w}»" for w in no if w in out] \
            + [f"не звали «{c}»" for c in calls if c not in log] + [f"звали «{c}»" for c in no_calls if c in log] \
            + ([f"код {r.returncode}"] if r.returncode != code else []) + ([r.stderr] if r.stderr else []) \
            + ([f"настройки: {config}"] if conf_after is not None and not conf_after(config) else [])
        return "; ".join(miss) + "\n" + out if miss else ""


OK = ("«Мой»: STAR стоит, проработает до 7 января",)
run("всё на месте — собрал, поставил, открыл", OK, calls=("-destination id=udid-Мой -destination-timeout 300", "-allowProvisioningUpdates", f"install app --device id-Мой {APP}", "launch --device id-Мой имя.пакета"),
    conf_after=lambda c: "DEVELOPMENT_TEAM = ABCDE12345\n" in c and "STAR_BUNDLE_ID = team.ambar.star.abcde12345\n" in c)
run("нет Xcode", ("Нужен Xcode",), code=1, xcode="нет такого", no_calls=("defaults",))
run("условия Xcode не приняты", ("примите условия",), code=1, xcode="You have not agreed to the Xcode license agreements")
run("нет учётной записи", ("нет вашей учётной записи Apple",), code=1, teams=[], no_calls=("devicectl",), conf_after=lambda c: c == "")
run("платная команда важнее бесплатной", OK, teams=[TEAM, {"teamID": "PAID000001", "isFreeProvisioningTeam": False}], conf_after=lambda c: "PAID000001" in c)
MINE = "DEVELOPMENT_TEAM = ABCDE12345\nSTAR_BUNDLE_ID = своё.имя\n"
run("своё имя пакета не трогаем", OK, conf=MINE, conf_after=lambda c: c == MINE)
run("учётную запись сменили — настройки новые", OK, conf=MINE, teams=[{"teamID": "NEW0000001"}], conf_after=lambda c: "NEW0000001" in c and "своё" not in c)
run("Xcode список команд не отдал — верим настройкам", OK, conf=MINE, teams=[], conf_after=lambda c: c == MINE)
run("айфона нет", ("Подключите айфон кабелем", "не видит айфон"), code=1, phones=[[]], no_calls=("-project",))
run("айфон подключили позже", ("Подключите айфон кабелем", *OK), phones=[[], [], [], [phone()]])
run("симулятор, айпад и давно отключённый — не в счёт", ("Подключите айфон",), code=1, phones=[[phone(real="simulated"), phone(kind="iPad"), phone(tunnel="unavailable")]])
run("не доверяет, потом доверился", ("нажмите «Доверять» и введите код-пароль", *OK), phones=[[phone(paired=False)], [phone(paired=False)], [phone()]], calls=("manage pair --timeout 90 --device id-Мой",))
run("так и не доверился", ("«Мой»: нажмите на нём «Доверять»",), code=1, phones=[[phone(paired=False)]], no_calls=("-project",))
run("выключен режим разработчика", ("включите режим разработчика",), code=1, phones=[[phone(mode="disabled")]], no_calls=("-project",))
run("есть на кабеле — по вайфаю не ставим", OK, no=("Чужой",), phones=[[phone("Чужой", wired=False), phone()]], no_calls=("udid-Чужой",))
run("оба по вайфаю — ставим на оба", (*OK, "«Второй»: STAR стоит"), phones=[[phone(wired=False), phone("Второй", wired=False)]])
run("один готов, у другого выключен режим", (*OK, "«Второй»: включите режим разработчика"), code=1, phones=[[phone(), phone("Второй", mode="disabled")]])
run("библиотека не скачалась", ("Библиотека звонков не скачалась",), code=1, webrtc=1, no_calls=("-project",))
for text, say in {
    "error: No Account for Team \"X\". Add a new account in Accounts settings": "войдите снова",
    "error: Unable to log in with account 'x'. The login details for account 'x' were rejected.": "войдите снова",
    "x.app: errSecInternalComponent": "Всегда разрешать",
    "error: Communication with Apple failed: The Internet connection appears to be offline.": "Проверьте интернет",
    "error: Failed Registering Bundle Identifier: Your maximum App ID limit has been reached.": "за неделю",
    "error: iOS 27.2 is not installed. Please download and install the platform": "Обновите Xcode",
    "Shell.swift:1:1: error: опечатка": "опечатка",
}.items(): run(f"сборка: {say}", ("не собралось", say), no=("Разблокируйте",), code=1, build=text, no_calls=("install app",))
WAIT = "xcodebuild: error: Timed out waiting for all destinations matching the provided destination specifier to become available\n\tIneligible destinations:\n"
LINE = "\t\t{ platform:iOS, arch:arm64, id:udid-%s, name:%s, error:%s }\n"
run("айфон ещё готовится, а у другого выключен режим", ("не собралось", "ещё готовит айфон"), no=("режим разработчика", "Разблокируйте"), code=1,
    build=WAIT + LINE % ("Чужой", "Чужой", "Developer Mode disabled") + LINE % ("Мой", "Мой", "Мой is busy: Preparing Мой. Xcode will continue when Мой is finished."))
run("свой айфон заблокирован, а другой готовится", ("не собралось", "Айфон заблокирован"), no=("ещё готовит",), code=1,
    build=WAIT + LINE % ("Чужой", "Чужой", "Чужой is busy: Preparing Чужой") + LINE % ("Мой", "Мой", "Unlock Мой to Continue"))
run("свой айфон занят", ("не собралось", "ещё готовит айфон"), code=1, build="xcodebuild: error: Unable to find a destination matching the provided destination specifier:\n\t\t{ id:udid-Мой }")
for text, say in {
    "ERROR: This device has reached the maximum number of installed apps using a free developer profile": "Удалите одно",
    "ERROR: The device was not, or could not be, unlocked.": "Разблокируйте",
    "ERROR: Developer Mode is disabled.": "режим разработчика",
    "ERROR: что-то новое": "что-то новое",
}.items(): run(f"установка: {say}", ("не поставилось", say), no=("STAR стоит",), code=1, install=text, no_calls=("launch",))
run("айфон ещё не доверяет учётной записи", (*OK, "VPN и управление устройством"), launch="its profile has not been explicitly trusted by the user")
run("открыть не вышло", (*OK, "Откройте STAR на айфоне"), no=("управление устройством",), launch="The device was not, or could not be, unlocked")
bad = []
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    for (title, _, _), miss in zip(todo, pool.map(lambda t: check(t[0], *t[1], **t[2]), todo)):
        print(("НЕТ " if miss else "да  ") + title + ("   " + miss if miss else ""))
        if miss: bad.append(title)
print("Установка: сценариев", len(todo), "· провалы:", ", ".join(bad) or "нет")
raise SystemExit(bool(bad))
