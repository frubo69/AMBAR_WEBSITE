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
JS = ["playback", "presence", "dissolve", "gestures", "row-actions", "account", "invites", "shared", "theme-picker",
      "profile", "group-profile", "tab-lens", "hub", "record", "folders", "folder-editor", "inbox-tools",
      "thread-search", "inbox-search", "call-profile", "chat"]
CSS = ["theme", "playback", "record", "actions", "reply", "hub", "row-actions", "account", "invites", "shared",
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
        ("account.copy", "     if(!allowExternal||!navigator.clipboard?.writeText)error='Копирование доступно в приложении'\n"
                         "     else await navigator.clipboard.writeText(value)\n", "     await copyOut(value)\n", 1),
        # Поясняющих строк в приложениях нет: что не так с именем, говорит ошибка.
        ("account.help", "От 3 до 32 символов. Русские и латинские буквы, цифры и знак _</small>", "</small>", 1),
    ],
    # Телефон даёт начать звук только в самом нажатии, а запись ещё едет с сервера: проигрыватель
    # будим сразу и ему же отдаём запись.
    "playback": [
        ("play.wake", "   const key=generation\n   let data\n   try{data=await service.blob(m.file)}catch{\n",
         "   const key=generation,woken=wakePlayer()\n   let data\n"
         "   try{data=await service.blob(m.file)}catch{\n     woken.pause()\n", 1),
        ("play.wake-use", "   const media=new Audio(typeof data==='string'?data:URL.createObjectURL(data))\n"
                          "   const active=startItem(room,m,media,true)\n",
         "   woken.pause()\n   const media=woken\n"
         "   media.src=typeof data==='string'?data:URL.createObjectURL(data)\n"
         "   const active=startItem(room,m,media,true)\n"
         "   media.defaultPlaybackRate=media.playbackRate\n", 1),
        ("play.wake-drop", "   if(key!==generation||!canPlay(room,m))return\n"
                           "   if(typeof data==='string'&&!/^data:audio\\//i.test(data))return announce('Файл недоступен')\n",
         "   if(key!==generation||!canPlay(room,m)){woken.pause();return}\n"
         "   if(typeof data==='string'&&!/^data:audio\\//i.test(data)){woken.pause();return announce('Файл недоступен')}\n", 1),
    ],
    "shared": [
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
        ("hub.focus", *FOCUS, 3),
        # Кто знаком только по журналу или общему чату, в контактах не стоит и в счёт не идёт.
        ("hub.aside-count", "const count=i?users.filter(u=>u.online).length:users.length",
         "const count=users.filter(u=>!u.aside&&(!i||u.online)).length", 1),
        ("hub.aside", "const people=users.filter(u=>byName(u)&&(", "const people=users.filter(u=>!u.aside&&byName(u)&&(", 1),
        # Район — как на прежней странице контактов телефона.
        ("hub.district", "<small class=\"ell\">'+esc(role(u))+'</small></span>'",
         "<small class=\"ell\">'+esc([role(u),u.district].filter(Boolean).join(' · '))+'</small></span>'", 1),
        # Микрофон ещё не разрешён — строкой над журналом.
        ("hub.mic", " const callTop=document.createElement('div'),callRows=document.createElement('div')\n",
         " const callTop=document.createElement('div'),callRows=document.createElement('div')\n"
         " const micRow=document.createElement('div')\n"
         " micRow.className='micRow';micRow.hidden=true\n"
         " micRow.innerHTML=btn('micAccess','Разрешить микрофон',icon('Mic',20)+'<span>Разрешить микрофон</span>'"
         "+icon('ChevronRight',16),'micAsk glass')\n", 1),
        ("hub.mic-place", "if(isCalls)$('.hubScroll').append(callTop,callRows)",
         "if(isCalls)$('.hubScroll').append(micRow,callTop,callRows)", 1),
        ("hub.mic-show", "     callTop.hidden=callFilter.hidden=!log.length\n",
         "     callTop.hidden=callFilter.hidden=!log.length\n     micRow.hidden=!!search||!host.micNotice?.()\n", 1),
        # Журнал ещё едет — серые строки, а не «Пока нет звонков».
        ("hub.waiting", "     if(!date)html+=empty(", "     if(!log.length&&host.callsReady?.()===false)html+=grayRows(46)\n"
                                                        "     else if(!date)html+=empty(", 1),
    ],
    # Запись. Микрофон отдаёт звук как есть: браузер его не усиливает, не давит шум и не трогает громкость
    # микрофона в системе — усиление браузера включалось посреди записи, и первая фраза выходила на 20 дБ тише
    # остальных (владелец, 31 дек 2026: «ужаснейшее со звуком»). Громкость выравнивает сервер (team_sound).
    "record": [
        # Отключённая кнопка (идёт разговор) в новых вебвью всё равно получает касание — запись бы началась.
        ("record.disabled", "if(!e.isPrimary||e.button!==0||pointer)return\n    ignoreClick=false\n",
         "if(!e.isPrimary||e.button!==0||pointer||button.disabled)return\n    ignoreClick=false\n", 1),
        ("record.mic", "getUserMedia({audio:{channelCount:1},video:video?camera:false})",
         "getUserMedia({audio:{channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,"
         "autoGainControl:false},video:video?camera:false})", 1),
        # Столбики уровня: без усиления браузера речь может идти на −50 дБ, а прежний замер (8 бит) ниже −42
        # видел ноль — запись шла, а столбики стояли. Теперь рост меряется от самого громкого за запись.
        ("record.meter", """      analyser.getByteTimeDomainData(bytes)
      let sum=0
      for(const sample of bytes)sum+=(sample-128)**2
      const rms=Math.sqrt(sum/bytes.length)
      const peak=Math.min(1,.1+rms/58)
""", """      let sum=0,rms
      if(analyser.getFloatTimeDomainData){
        const wave=t.wave||(t.wave=new Float32Array(analyser.fftSize))
        analyser.getFloatTimeDomainData(wave)
        for(const sample of wave)sum+=sample*sample
        rms=Math.sqrt(sum/wave.length)
      }else{
        analyser.getByteTimeDomainData(bytes)
        for(const sample of bytes)sum+=(sample-128)**2
        rms=Math.sqrt(sum/bytes.length)/128
      }
      t.top=Math.max(rms,(t.top||0)*.995,.01)
      const loud=Math.max(0,1+Math.log10(Math.max(rms,1e-6)/t.top)*20/30)
      const peak=.1+.75*loud
""", 1),
        ("record.meter-hold", "button.style.setProperty('--level',Math.min(1,.1+rms/18).toFixed(2))",
         "button.style.setProperty('--level',Math.min(1,.1+.9*loud).toFixed(2))", 1),
        # Голос — 128 кбит/с, как раньше. Кружок целиком обязан уложиться в десять мегабайт (предел
        # nginx): минута при 0,9 Мбит/с картинки и 64 кбит/с звука — около семи.
        ("record.rate", "{mimeType,audioBitsPerSecond:56000}", "{mimeType,audioBitsPerSecond:video?64000:128000}", 1),
        ("record.rate-video", "settings.videoBitsPerSecond=1200000", "settings.videoBitsPerSecond=900000", 1),
        ("record.rate-export", "{audioBitsPerSecond:56000,videoBitsPerSecond:1200000}",
         "{audioBitsPerSecond:64000,videoBitsPerSecond:900000}", 1),
        # Обрезанная или дописанная запись уходит в WAV. 32 кГц вместо 24: полоса речи целиком, две минуты —
        # 7,7 МБ. Края кусков — 5 мс плавно, без щелчка на склейке. Перед 16 битами запись поднимается до
        # полной шкалы: тихая иначе теряла бы точность, а всплеск выше шкалы срезался бы.
        ("record.wav-rate", """    // A one-channel offline decoder keeps even a two-minute WAV below 6 MiB.
    const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext
    const Realtime=window.AudioContext||window.webkitAudioContext
    ctx=video?new Realtime():new Offline(1,1,24000)
""", """    const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext
    const Realtime=window.AudioContext||window.webkitAudioContext
    ctx=video?new Realtime():new Offline(1,1,32000)
""", 1),
        ("record.wav-edges", """      samples.set(pcm.subarray(from,Math.min(to,from+samples.length-offset)),offset)
""", """      const piece=pcm.subarray(from,Math.min(to,from+samples.length-offset))
      samples.set(piece,offset)
      for(let i=0,edge=Math.min(Math.round(rate*.005),piece.length>>1);i<edge;i++){
        samples[offset+i]*=i/edge
        samples[offset+piece.length-1-i]*=i/edge
      }
""", 1),
        ("record.wav-level", """    if(!video){
      const file=wav(samples,rate)
""", """    if(!video){
      let top=0
      for(let i=0;i<samples.length;i++){const a=Math.abs(samples[i]);if(a>top)top=a}
      const gain=top>0?Math.min(1000,.9/top):1
      if(gain!==1)for(let i=0;i<samples.length;i++)samples[i]*=gain
      const file=wav(samples,rate)
""", 1),
        ("record.size-send", "file.size>20*1024*1024)throw Error('size')", "file.size>10*1024*1024)throw Error('size')", 1),
        ("record.size-take", "file.size>20*1024*1024){fail(t,'Видео больше 20 МБ. Запишите более короткий ролик.')",
         "file.size>10*1024*1024){fail(t,'Видео больше 10 МБ. Запишите более короткий ролик.')", 1),
        ("record.size-export", "const maxBytes=20*1024*1024", "const maxBytes=10*1024*1024", 1),
        ("record.size-export-say", "Видео больше 20 МБ. Сократите запись.", "Видео больше 10 МБ. Сократите запись.", 1),
        ("record.none", "Микрофон недоступен. Откройте в браузере по HTTPS или прикрепите аудиофайл.",
         "Микрофон недоступен. Прикрепите аудиофайл.", 1),
        ("record.none-camera", "Камера недоступна. Откройте приложение по HTTPS.", "Камера недоступна.", 1),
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
        ("chat.copy-gate", "if(!text||!navigator.clipboard?.writeText)return", "if(!text)return", 1),
        ("chat.copy-many", "try{await navigator.clipboard.writeText(text)}catch", "try{await copyOut(text)}catch", 1),
        # Ссылку из сообщения открывает телеграм, а не страница приложения поверх себя.
        ("chat.link", "   if(e.target.closest('a.messageLink,.roundSeek,.roundDial'))return\n",
         "   const link=e.target.closest('a.messageLink')\n"
         "   if(link){e.preventDefault();openOut(link.href);return}\n"
         "   if(e.target.closest('.roundSeek,.roundDial'))return\n", 1),
        ("chat.save", "const a=document.createElement('a');a.href=url;a.download=f.name;a.rel='noopener';a.click();return",
         "await saveOut(url,f);return", 1),
        # Поверх переписки экран вызова или раздел закрыт — человек её не читает.
        ("chat.read", "document.hidden||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48",
         "document.hidden||host.isCovered?.()||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48", 1),
        # Раздел закрыт, но жив: звук и запись выключены, беззвучные кружки в ленте тоже стоят.
        ("chat.handle", "refresh:()=>refresh(true),\n",
         "refresh:()=>refresh(true),seen:readLast,\n"
         "   pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()\n"
         "     for(const v of $$('.roundNote video'))v.pause()},\n"
         "   resume(){if(!destroyed)for(const key of $$('.roundNote[data-visible]'))previewRound(key,true)},\n", 1),
        ("chat.round-covered", "if(roundLift?.key!==key&&!reduced()&&!document.hidden&&!rec?.active()&&!host.isCallActive?.())await v.play()",
         "if(roundLift?.key!==key&&!reduced()&&!document.hidden&&!host.isCovered?.()&&!rec?.active()&&!host.isCallActive?.())await v.play()", 1),
    ],
}

# Чего в продукте быть не должно: слова стенда и прямые обращения, которые связка заменила.
LEFT_JS = ("локальном стенде", "document.activeElement", "navigator.clipboard.writeText(value)", "20 МБ",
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
