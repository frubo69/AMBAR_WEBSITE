#!/usr/bin/env python3
"""Сборка раздела «Контакты · Звонки · Чаты»: vendor/ambar-team.js — один файл на STAR,
оператора и водителя.

Вид и поведение целиком из пакета «AMBAR · Team Messenger» (владелец, 30 дек 2026): файлы
src/ пакета лежат в team_ui/pkg/ без единой правки руками (контрольные суммы сошлись с
SHA256SUMS пакета). Стенд пакета (demo*, stand*, transport.js, фото людей, образцы) сюда не
взят. Данные даёт связка team_ui/adapter.js: чаты — сервер (team_routes.py), звонки и журнал —
прежний телефон (vendor/ambar-calls-ui.js) и его движок.

Каждая замена в коде пакета названа и обязана найти своё место ровно столько раз, сколько
записано. Пришёл новый пакет, и место уехало — сборка падает с именем замены, а не собирает
молча что-то похожее.

    python3 tools/build_team_ui.py            собрать
    python3 tools/build_team_ui.py --check    собрать в памяти и сверить с vendor/
    python3 tools/build_team_ui.py --manifest записать контрольные суммы пакета
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "team_ui"
PKG = SRC / "pkg"
OUT = ROOT / "vendor" / "ambar-team.js"

# Порядок — как в build.cjs пакета.
JS = ["presence", "dissolve", "gestures", "row-actions", "account", "invites", "shared", "theme-picker", "profile",
      "group-profile", "tab-lens", "hub", "record", "folders", "folder-editor", "inbox-tools", "thread-search",
      "inbox-search", "call-profile", "chat"]
CSS = ["theme", "record", "actions", "reply", "hub", "row-actions", "account", "invites", "shared",
       "profile", "group-profile", "patterns", "theme-picker", "inbox", "inbox-tools", "thread-search", "inbox-search",
       "call-profile", "tab-lens", "folders", "folder-editor"]

HEAD = ("/* AMBAR · раздел «Контакты · Звонки · Чаты» для STAR, оператора и водителя.\n"
        "   Собрано tools/build_team_ui.py из team_ui/pkg (пакет AMBAR-Team-Messenger, как прислан)\n"
        "   и team_ui/adapter.js (связка с сервером и телефоном). Руками не править.\n"
        "   Значки: Lucide (ISC) — лицензия в team_ui/pkg/LUCIDE-LICENSE. */\n")

FOCUS = ("document.activeElement", "focusedNode()")

# файл → [(имя замены, что стоит в пакете, что ставим, сколько раз)]
SWAPS = {
    # Буфер обмена в телеграме бывает закрыт — тогда копируем через поле (copyOut).
    "account": [
        ("account.copy-gate", " if(!allowExternal||!navigator.clipboard?.writeText)return "
                              "notify('Копирование доступно в приложении')\n", "", 1),
        ("account.copy", "await navigator.clipboard.writeText(value)", "await copyOut(value)", 1),
        # Поясняющих строк в приложениях нет: что не так с именем, говорит ошибка.
        ("account.help", "От 3 до 32 символов. Русские и латинские буквы, цифры и знак _</small>", "</small>", 1),
    ],
    "shared": [
        # Телефон даёт начать звук только в самом нажатии, а запись ещё едет с сервера.
        ("shared.wake", "     syncAudio()\n     let src\n",
         "     syncAudio()\n     const woken=wakePlayer()\n     let src\n", 1),
        ("shared.wake-use", "     const a=p.a=new Audio()\n", "     woken.pause()\n     const a=p.a=woken\n", 1),
        ("shared.save", "   const a=document.createElement('a')\n"
                        "   a.href=src;a.download=m.file.name;a.rel='noopener'\n"
                        "   el.append(a);a.click();a.remove()\n",
         "   try{await saveOut(src,m.file)}catch(e){release(src);throw e}\n", 1),
        ("shared.link", "if(ctrl.tagName==='A'&&allowExternal){pause();return}",
         "if(ctrl.tagName==='A'&&allowExternal){e.preventDefault();pause();openOut(ctrl.href);return}", 1),
    ],
    # Знаки тем — рисунком: эмодзи в интерфейсе нет.
    "theme-picker": [
        ("themes.glyphs", "{default:['Сияние','✨'],love:['Любовь','❤️'],forest:['Лес','🌿'],midnight:['Снег','⛄'],"
                          "dusk:['Кристалл','💎'],lagoon:['Лагуна','🐳'],graphite:['Графит','🪐']}",
         "{default:['Сияние',SKY.glow],love:['Любовь',SKY.heart],forest:['Лес',SKY.tree],midnight:['Снег',SKY.snow],"
         "dusk:['Кристалл',SKY.gem],lagoon:['Лагуна',SKY.waves],graphite:['Графит',SKY.orbit]}", 1),
    ],
    "profile": [
        ("profile.focus", *FOCUS, 1),
        # Почему файл не открылся, говорит сама ошибка.
        ("profile.fail", "fail:()=>hint('Не удалось открыть вложение')",
         "fail:e=>hint(/[а-яё]/i.test(e?.message||'')?e.message:'Не удалось открыть вложение')", 1),
        # Поясняющих строк в приложениях нет.
        ("profile.private-note", "    <p>Имя, фото и заметка видны только вам.</p>\n", "", 1),
    ],
    "group-profile": [
        ("group.focus", *FOCUS, 3),
        ("group.shared-note", "'<small aria-hidden=\"true\"></small></label>'+\n"
                              "     '<p>Название и фото видны всем участникам группы.</p></div>')",
         "'<small aria-hidden=\"true\"></small></label></div>')", 1),
    ],
    "inbox-tools": [
        ("tools.focus", *FOCUS, 1),
    ],
    "hub": [
        ("hub.focus", *FOCUS, 4),
        ("hub.quick", "?.role==='star'?host.getQuickCall?.():null", "?.role)?host.getQuickCall?.():null", 1),
        ("hub.quick-who", "const quick=data.users.find(u=>u.id===data.me)", "const quick=isBoss(data.users.find(u=>u.id===data.me)", 1),
        # Кто знаком только по журналу или общему чату, в контактах не стоит и в счёт не идёт.
        ("hub.aside-count", "const count=i?users.filter(u=>u.online).length:users.length",
         "const count=users.filter(u=>!u.aside&&(!i||u.online)).length", 1),
        ("hub.aside", "const people=users.filter(u=>byName(u)&&(", "const people=users.filter(u=>!u.aside&&byName(u)&&(", 1),
        # Район — как на прежней странице контактов телефона.
        ("hub.district", "<small class=\"ell\">'+esc(role(u))+'</small></span>'",
         "<small class=\"ell\">'+esc([role(u),u.district].filter(Boolean).join(' · '))+'</small></span>'", 1),
        # Микрофон ещё не разрешён — строкой над избранным.
        ("hub.mic", " const favorites=document.createElement('section'),callRows=document.createElement('div')\n",
         " const favorites=document.createElement('section'),callRows=document.createElement('div')\n"
         " const micRow=document.createElement('div')\n"
         " micRow.className='micRow';micRow.hidden=true\n"
         " micRow.innerHTML=btn('micAccess','Разрешить микрофон',icon('Mic',20)+'<span>Разрешить микрофон</span>'"
         "+icon('ChevronRight',16),'micAsk glass')\n", 1),
        ("hub.mic-place", "if(isCalls)$('.hubScroll').append(favorites,callFilter,callRows)",
         "if(isCalls)$('.hubScroll').append(micRow,favorites,callFilter,callRows)", 1),
        ("hub.mic-show", "     favorites.hidden=!favoriteRows\n",
         "     favorites.hidden=!favoriteRows\n     micRow.hidden=!!search||!host.micNotice?.()\n", 1),
        # Журнал ещё едет — серые строки, а не «Пока нет звонков».
        ("hub.waiting", "     if(!date)html+=empty(", "     if(!log.length&&host.callsReady?.()===false)html+=grayRows(46)\n"
                                                        "     else if(!date)html+=empty(", 1),
    ],
    # Настройки записи — те, что владелец уже слушал в поддержке (29 дек 2026).
    "record": [
        # Отключённая кнопка (идёт разговор) в новых вебвью всё равно получает касание — запись бы началась.
        ("record.disabled", "if(!e.isPrimary||e.button!==0||pointer)return\n    ignoreClick=false\n",
         "if(!e.isPrimary||e.button!==0||pointer||button.disabled)return\n    ignoreClick=false\n", 1),
        ("record.mic", "getUserMedia({audio:{channelCount:1},video:false})",
         "getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,"
         "autoGainControl:true},video:false})", 1),
        ("record.rate", "audioBitsPerSecond:56000", "audioBitsPerSecond:128000", 1),
        ("record.none", "Микрофон недоступен. Откройте в браузере по HTTPS или прикрепите аудиофайл.",
         "Микрофон недоступен. Прикрепите аудиофайл.", 1),
    ],
    "folders": [
        ("folders.focus", *FOCUS, 2),
        ("folders.share-note", "<p>В копии будут правила папки и общие группы. Личные переписки останутся у вас.</p>", "", 1),
        ("folders.share-term", "make('send','Отправить в чат','Forward','fdPrimary fdSend')+\n"
                               "     '<p>Код действует 7 дней или до изменения папок.</p>')",
         "make('send','Отправить в чат','Forward','fdPrimary fdSend'))", 1),
        ("folders.people", "if(user.id!==me&&!direct.has(user.id))targets.set(",
         "if(user.id!==me&&!user.extra&&!user.aside&&!direct.has(user.id))targets.set(", 1),
    ],
    "call-profile": [
        ("call.focus", *FOCUS, 1),
        ("call.fav", "favorite.hidden=!(self.role==='star'&&host.getFavorites", "favorite.hidden=!(isBoss(self.role)&&!user.aside&&host.getFavorites", 1),
        ("call.quick", "quick.hidden=!(self.role==='star'&&host.getQuickCall", "quick.hidden=!(isBoss(self.role)&&!user.aside&&host.getQuickCall", 1),
        ("call.who", "if(person(s.actor)?.role!=='star')return", "if(!isBoss(person(s.actor)?.role))return", 1),
    ],
    "chat": [
        # Цифра на «Связи» снаружи и на вкладке «Чаты» внутри — одна: приглашение тоже ждёт ответа.
        ("chat.badge-invites", "  hub.update(unread)\n", "  hub.update(unread+db.invites.length)\n", 1),
        ("chat.focus", *FOCUS, 1),
        ("chat.role", "const role=u=>names[u?.role]||'Сотрудник'", "const role=u=>u?.label||names[u?.role]||'Сотрудник'", 1),
        ("chat.start", "hub.showTab('calls',false)", "hub.showTab(host.startTab||'calls',false)", 1),
        # Подпись телеграма живёт сутки: повторный вход в раздел её не обновит, только приложение.
        ("chat.expired", "Сеанс завершён. Откройте раздел заново.", "Закройте приложение и откройте заново", 1),
        ("chat.denied", "root.textContent='Доступ закрыт. Откройте раздел заново.'", "host.onDenied?.(error)", 1),
        # Планшет операторов: из контактов — сразу страница звонка.
        ("chat.device", "if(!fromThread&&hub.page()==='calls')return openCallProfile(uid,origin)",
         "if(!fromThread&&(hub.page()==='calls'||get(uid).device))return openCallProfile(uid,origin)", 1),
        ("chat.device-open", "||profile.active()||hub.page()!=='calls')return", "||profile.active()||hub.page()!=='calls'&&!get(uid).device)return", 1),
        # Поясняющих строк в приложениях нет.
        ("chat.report-note", "'<p>Жалобу видят только модераторы.</p>'+", "", 1),
        ("chat.device-back", "onReturn(){hub.render();host.onChange?.({page:'calls',", "onReturn(){hub.render();host.onChange?.({page:hub.page(),", 1),
        # Меню сообщения держится между верхом и низом телеграма: их отступы стоят полями слоя (host.css).
        ("chat.edges", "   const h=s.height,w=s.width\n",
         "   const edge=getComputedStyle(layer),side0=parseFloat(edge.paddingLeft)||0\n"
         "   const above=Math.max(0,parseFloat(edge.paddingTop)-side0),below=Math.max(0,parseFloat(edge.paddingBottom)-side0)\n"
         "   const h=s.height,w=s.width\n", 1),
        ("chat.edges-lift", "const roomForLift=h-42-e.offsetHeight-(side||paletteOpen?0:Math.min(opt.scrollHeight,h*.61))",
         "const roomForLift=h-above-below-42-e.offsetHeight-(side||paletteOpen?0:Math.min(opt.scrollHeight,(h-above-below)*.61))", 1),
        ("chat.edges-top", "context.style.top=Math.max(10,Math.min(h-context.offsetHeight-10,y))+'px'",
         "context.style.top=Math.max(10+above,Math.min(h-below-context.offsetHeight-10,y))+'px'", 1),
        ("chat.pick", "const list=db.users.filter(u=>u.id!==me&&(staffMatch(", "const list=db.users.filter(u=>u.id!==me&&!u.extra&&!u.aside&&(staffMatch(", 1),
        # Больше десяти мегабайт сервер не примет (nginx, client_max_body_size).
        ("chat.size", "f.size>20*1024*1024){announce('Выберите непустой файл до 20 МБ')", "f.size>10*1024*1024){announce('Выберите непустой файл до 10 МБ')", 1),
        ("chat.stand", "   if(!externalSharing)return announce('Поделиться можно на локальном стенде')\n", "", 1),
        ("chat.copy", "await navigator.clipboard.writeText(m.text||m.file.transcript)", "await copyOut(m.text||m.file.transcript)", 1),
        ("chat.copy-gate", "if(!text||!navigator.clipboard?.writeText)return", "if(!text)return", 1),
        ("chat.copy-many", "try{await navigator.clipboard.writeText(text)}catch", "try{await copyOut(text)}catch", 1),
        ("chat.wake", "    const path=await getUrl(m.file)\n", "    const audio=wakePlayer()\n    let path\n"
                      "    try{path=await getUrl(m.file)}finally{audio.pause()}\n", 1),
        ("chat.wake-use", "const audio=new Audio(path);audio.playbackRate=rate;track=",
         "audio.src=path;audio.defaultPlaybackRate=audio.playbackRate=rate;track=", 1),
        ("chat.save", "const a=document.createElement('a');a.href=url;a.download=f.name;a.rel='noopener';a.click();return",
         "await saveOut(url,f);return", 1),
        # Поверх переписки экран вызова или раздел закрыт — человек её не читает.
        ("chat.read", "document.hidden||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48",
         "document.hidden||host.isCovered?.()||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48", 1),
        ("chat.handle", "refresh:()=>refresh(true),\n",
         "refresh:()=>refresh(true),seen:readLast,\n"
         "   pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()},\n", 1),
    ],
}

# Чего в продукте быть не должно: слова стенда и прямые обращения, которые связка заменила.
LEFT_JS = ("локальном стенде", "document.activeElement", "navigator.clipboard.writeText(value)", "до 20 МБ",
           "Откройте раздел заново", "по HTTPS", "AMBAR_DEMO", "wireDemo", "sample-voice", "people.webp", "peaks.json")
LEFT_CSS = ("data:image/webp", "data:image/png", "position:fixed;inset:0;margin", "--people:url")


class BuildError(Exception):
    pass


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def manifest() -> dict:
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(PKG.iterdir()) if p.is_file()}


def check_manifest() -> None:
    want = {}
    for line in _read(SRC / "pkg.sha256").splitlines():
        if line.strip():
            h, name = line.split()
            want[name] = h
    got = manifest()
    if want != got:
        diff = sorted({n for n, _ in set(want.items()) ^ set(got.items())})
        raise BuildError("файлы пакета не те, что записаны в team_ui/pkg.sha256: " + ", ".join(diff))


def swap(src: str, name: str, old: str, new: str, times: int) -> str:
    n = src.count(old)
    if n != times:
        raise BuildError(f"замена «{name}»: место найдено {n} раз, а не {times}")
    return src.replace(old, new)


def patch(name: str, src: str) -> str:
    for title, old, new, times in SWAPS.get(name, []):
        src = swap(src, title, old, new, times)
    return src


def sections() -> dict:
    """Связка делится пометками //==[имя]: before — перед файлами пакета, after — за ними."""
    out, name = {}, None
    for line in _read(SRC / "adapter.js").split("\n"):
        if line.startswith("//==[") and line.rstrip().endswith("]"):
            name = line.strip()[5:-1]
            out[name] = []
        elif name:
            out[name].append(line)
    for need in ("before", "after"):
        if need not in out:
            raise BuildError(f"в team_ui/adapter.js нет части «{need}»")
    return {k: "\n".join(v) for k, v in out.items()}


def build() -> str:
    check_manifest()
    part = sections()
    body = "\n".join([part["before"]] + [patch(n, _read(PKG / f"{n}.js")) for n in JS] + [part["after"]])
    for left in LEFT_JS:
        if left in body.replace("SHADOW?SHADOW.activeElement:document.activeElement", ""):
            raise BuildError(f"в сборке осталось: {left}")
    css = "\n".join(_read(PKG / f"{n}.css") for n in CSS) + "\n" + _read(SRC / "host.css")
    for left in LEFT_CSS:
        if left in css:
            raise BuildError(f"в стилях сборки остался стенд: {left}")
    icons = json.loads(_read(PKG / "icons.json"))
    stamp = hashlib.sha256((body + css).encode("utf-8")).hexdigest()[:12]
    return (HEAD + "(function(){\n\"use strict\";\n"
            "const CSS=" + json.dumps(css, ensure_ascii=False) + ";\n"
            "const icons=" + json.dumps(icons, ensure_ascii=False, separators=(",", ":")) + ";\n"
            + body + "\n"
            "window.AmbarTeamUI={mount:mount,build:'" + stamp + "'};\n"
            "})();\n")


def node_check(js: str) -> None:
    node = shutil.which("node")
    if not node:
        raise BuildError("нет node — синтаксис сборки проверить нечем")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "bundle.js"
        p.write_text(js, encoding="utf-8")
        r = subprocess.run([node, "--check", str(p)], capture_output=True, text=True)
        if r.returncode:
            raise BuildError("сборка не разбирается: " + (r.stderr or r.stdout)[-1500:])


def main(argv: list) -> int:
    try:
        if "--manifest" in argv:
            (SRC / "pkg.sha256").write_text(
                "".join(f"{h}  {n}\n" for n, h in manifest().items()), encoding="utf-8")
            print("team_ui/pkg.sha256 записан:", len(manifest()), "файлов")
            return 0
        js = build()
        node_check(js)
        if "--check" in argv:
            ok = OUT.is_file() and _read(OUT) == js
            print("vendor/ambar-team.js " + ("совпадает со сборкой" if ok else "НЕ совпадает со сборкой"))
            return 0 if ok else 1
        OUT.write_text(js, encoding="utf-8")
        print(f"собрано: {OUT.relative_to(ROOT)} {len(js) // 1024} КБ")
        return 0
    except BuildError as e:
        print("СБОРКА НЕ УДАЛАСЬ:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
