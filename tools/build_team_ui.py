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
        "   и team_ui/adapter.js, letters.js (связка с сервером и телефоном). Руками не править.\n"
        "   Значки: Lucide (ISC) — лицензия в team_ui/pkg/LUCIDE-LICENSE. */\n")

FOCUS = ("document.activeElement", "focusedNode()")

# Отправка без ожидания и лента по строкам — наш кусок внутри chat.js пакета.
LETTERS = (SRC / "letters.js").read_text(encoding="utf-8")

# файл → [(имя замены, что стоит в пакете, что ставим, сколько раз)]
#
# Отклик (haptic): пакет зовёт haptic() без слова о том, что случилось. Замены с «feel» в имени называют вид
# удара — selection, light, medium, soft, rigid, success, warning, error; чем и когда бить, решает одна точка
# в связке (feel в team_ui/adapter.js), а страница переводит вид на язык телефона.
SWAPS = {
    # Один удар в тот миг, когда палец перешёл порог, и слабее — когда вернулся; само действие потом молчит.
    "gestures": [
        ("gestures.feel-reply", """     d.mark.classList.add('pulsed')
     haptic?.()
   }
""", """     d.mark.classList.add('pulsed')
   }
   feelEdge(d,d.delta,d.threshold,haptic,'medium')
""", 1),
        ("gestures.feel-dismiss", "     d.delta=clamp(y,240)\n     translate(d.panel,0,d.delta*.82)\n",
         "     d.delta=clamp(y,240)\n     translate(d.panel,0,d.delta*.82)\n     feelEdge(d,d.delta,72,haptic)\n", 1),
        ("gestures.feel-back", "     d.delta=clamp(x,d.width)\n     translate(d.room,d.delta)\n",
         "     d.delta=clamp(x,d.width)\n     translate(d.room,d.delta)\n"
         "     feelEdge(d,d.delta,Math.min(106,d.width*.26),haptic)\n", 1),
        # Раздел живёт в теневом дереве: документ под пальцем видит только его оболочку, а не сообщение.
        ("gestures.under", "const row=document.elementFromPoint(", "const row=(SHADOW||document).elementFromPoint(", 1),
    ],
    "dissolve": [
        # Крупинки берём из снимка размером с экранный: из полного фото телефон не успевал за кадром.
        ("dust.small", "     const width=el.naturalWidth||el.width,height=el.naturalHeight||el.height\n"
         "     return {...area,el,width,height,ratio:Math.min(width/area.w,height/area.h)}\n",
         "     const small=dustSample(el,area,dpr),{width,height}=small\n"
         "     return {...area,el:small,width,height,ratio:Math.min(width/area.w,height/area.h)}\n", 1),
        # Строки, которых не было на экране, едут вместе с соседними — иначе встают поверх них.
        ("dust.rows", "     for(const line of rows){\n       const prev=tops.get(line.dataset.mid?Number(line.dataset.mid):line.textContent)\n"
         "       if(prev===undefined)continue\n       const delta=prev-line.getBoundingClientRect().top\n",
         "     for(const [line,delta] of dustShift(rows,tops)){\n", 1),
    ],
    "row-actions": [
        ("rows.feel-edge", "     a.row.toggleAttribute('data-armed',armed)\n     d.follow=true\n     haptic()\n",
         "     a.row.toggleAttribute('data-armed',armed)\n     d.follow=true\n"
         "     armed?haptic('medium'):haptic('soft',.5)\n", 1),
        ("rows.feel-done", "     if(primary.matches('.swRead,.swArchive'))primary.click()\n",
         "     if(primary.matches('.swRead,.swArchive'))quietly(()=>primary.click())\n", 1),
    ],
    # Линза вкладок: подняли — light, перешла на соседнюю — selection; отпустили — уже сказано.
    "tab-lens": [
        ("lens.feel-lift", "   target(d.index)\n   haptic()\n   follow()\n",
         "   target(d.index)\n   haptic('light')\n   follow()\n", 1),
    ],
    "folder-editor": [
        ("editor.feel-fail", "   problem(e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Не удалось сохранить папку.')\n",
         "   haptic?.('error')\n"
         "   problem(e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Не удалось сохранить папку.')\n", 1),
    ],
    # Буфер обмена в телеграме бывает закрыт — тогда копируем через поле (copyOut).
    "account": [
        ("account.copy", "     if(!allowExternal||!navigator.clipboard?.writeText)error='Копирование доступно в приложении'\n"
                         "     else await navigator.clipboard.writeText(value)\n", "     await copyOut(value)\n", 1),
        # Поясняющих строк в приложениях нет: что не так с именем, говорит ошибка.
        ("account.help", "От 3 до 32 символов. Русские и латинские буквы, цифры и знак _</small>", "</small>", 1),
        ("account.feel-fail", "     problem(err.status===409?'Это имя уже занято'", "     FEEL('error')\n     problem(err.status===409?'Это имя уже занято'", 1),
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
        ("play.feel-hold", "hold=setTimeout(()=>{held=true;haptic();options(true)},420)",
         "hold=setTimeout(()=>{held=true;haptic('medium');options(true)},420)", 1),
        # Ползунок скорости: каждая насечка — свой щелчок.
        ("play.feel-notch", " slider.oninput=()=>setSpeed(+slider.value/10)\n",
         " slider.oninput=()=>{setSpeed(+slider.value/10);haptic()}\n", 1),
        ("play.feel-pick", "{setSpeed(+e.target.value);options(false)}", "{setSpeed(+e.target.value);options(false);haptic()}", 1),
    ],
    "shared": [
        ("shared.save", "   const a=document.createElement('a')\n"
                        "   a.href=src;a.download=m.file.name;a.rel='noopener'\n"
                        "   el.append(a);a.click();a.remove()\n",
         "   try{await saveOut(src,m.file)}catch(e){release(src);throw e}\n", 1),
        ("shared.link", "if(ctrl.tagName==='A'&&allowExternal){pause();return}",
         "if(ctrl.tagName==='A'&&allowExternal){e.preventDefault();pause();openOut(ctrl.href);return}", 1),
        ("shared.feel", "haptic:()=>haptic?.(),initial:0", "haptic:(...a)=>haptic?.(...a),initial:0", 1),
    ],
    "theme-picker": [
        ("themes.open-part", "Math.max(0,feed.offsetTop+feed.clientHeight-tray.offsetTop)",
         "Math.max(0,feed.offsetTop+feed.clientHeight-(parseFloat(getComputedStyle(feed).scrollPaddingBottom)||0)-tray.offsetTop)", 1),
        ("themes.feel-fail", "     }catch{if(token===gen)note('Не удалось сохранить тему. Попробуйте ещё раз.')}\n",
         "     }catch{if(token===gen){haptic('error');note('Не удалось сохранить тему. Попробуйте ещё раз.')}}\n", 1),
    ],
    "profile": [
        ("profile.focus", *FOCUS, 1),
        # Почему файл не открылся, говорит сама ошибка.
        ("profile.fail", "fail:()=>hint('Не удалось открыть вложение')",
         "fail:e=>hint(/[а-яё]/i.test(e?.message||'')?e.message:'Не удалось открыть вложение')", 1),
        # Поясняющих строк в приложениях нет.
        ("profile.private-note", "    <p>Имя, фото и заметка видны только вам.</p>\n", "", 1),
        ("profile.feel-back", "el.style.transform='translateX('+drag.distance+'px)'}\n",
         "el.style.transform='translateX('+drag.distance+'px)';feelEdge(drag,drag.distance,Math.min(el.clientWidth*.24,104),haptic)}\n", 1),
        ("profile.feel-fail", ".catch(err=>{if(page)hint(", ".catch(err=>{haptic('error');if(page)hint(", 1),
    ],
    "group-profile": [
        ("group.focus", *FOCUS, 3),
        ("group.shared-note", "'<small aria-hidden=\"true\"></small></label>'+\n"
                              "     '<p>Название и фото видны всем участникам группы.</p></div>')",
         "'<small aria-hidden=\"true\"></small></label></div>')", 1),
        ("group.feel-tab", "   s.index=index\n   s.lens.select(index,true)\n",
         "   s.index=index\n   if(!lensUp($('.gpTabs')))haptic()\n   s.lens.select(index,true)\n", 1),
        ("group.feel-back", "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'}\n",
         "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'\n"
         "       feelEdge(drag,drag.distance,Math.min(page.clientWidth*.24,104),haptic)}\n", 1),
    ],
    "inbox-tools": [
        ("tools.focus", *FOCUS, 1),
        # Выделение, открытое долгим нажатием, бьёт как меню; дальше каждая галочка — щелчок.
        ("tools.feel-toggle", " function toggle(key){\n", " function toggle(key,feel){\n", 1),
        ("tools.feel-limit", "   else if(picked.size>=200)return announce('Можно выбрать до 200 чатов')\n",
         "   else if(picked.size>=200){haptic('error');return announce('Можно выбрать до 200 чатов')}\n", 1),
        ("tools.feel-pick", "   haptic();refreshList()\n", "   haptic(feel);refreshList()\n", 1),
        ("tools.feel-archive", "rows.classList.add('hasArchive');haptic()\n", "rows.classList.add('hasArchive');haptic('light')\n", 1),
        ("tools.feel-fold", "collapsedEmpty=!visible.length;hideArchive();haptic()\n",
         "collapsedEmpty=!visible.length;hideArchive();haptic('light')\n", 1),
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
        ("hub.feel-tab", "   haptic();showTab(tab)\n", "   if(!lensUp(nav))haptic()\n   showTab(tab)\n", 1),
        ("hub.feel-people", """     onlineOnly=!!i
     contactThumb.select(i,true)
     render()
     $('.hubScroll').scrollTop=0
     haptic()
""", """     onlineOnly=!!i
     if(!lensUp(contactFilter))haptic()
     contactThumb.select(i,true)
     render()
     $('.hubScroll').scrollTop=0
""", 1),
        ("hub.feel-calls", "   missed=next\n   filterThumb.select(Number(missed),true)\n",
         "   missed=next\n   if(!lensUp(callFilter))haptic()\n   filterThumb.select(Number(missed),true)\n", 1),
        # Приложение на телефоне решает, показывать ли уведомление: ему говорят, что сейчас на экране.
        ("hub.view", "   if(glide)glideSection(from,prev<i?1:-1)\n", "   if(glide)glideSection(from,prev<i?1:-1)\n   host.onView?.()\n", 1),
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
        # Удар о начале записи — до того, как откроется микрофон: пока он пишет, телефон отклик глушит.
        ("record.feel-kind", "    button.firstElementChild?.classList.add('recSwitch')\n    haptic()\n",
         "    button.firstElementChild?.classList.add('recSwitch')\n    haptic('light')\n", 1),
        ("record.feel-mode", "    onMode(value,t.video)\n    haptic()\n",
         "    onMode(value,t.video)\n"
         "    const feel={requesting:'medium',preview:'light',exporting:'light'}[value]\n"
         "    if(feel)haptic(feel)\n", 1),
        ("record.feel-cancel", "    release(t)\n    haptic()\n", "    release(t)\n    haptic('warning')\n", 1),
        ("record.feel-camera", "      original.onended=null\n      haptic()\n", "      original.onended=null\n      haptic('light')\n", 1),
        ("record.feel-send", "    reset()\n    haptic()\n    const duration=Number(seconds.toFixed(2))\n",
         "    reset()\n    if(!t.busy)haptic('light')\n    const duration=Number(seconds.toFixed(2))\n", 1),
        ("record.feel-pause", "    onMode(resume?'recording':'paused',t.video)\n    haptic()\n",
         "    onMode(resume?'recording':'paused',t.video)\n    haptic('light')\n", 1),
        ("record.feel-lock", "      $('.recTrash').setAttribute('aria-label','Отменить запись')\n      haptic()\n",
         "      $('.recTrash').setAttribute('aria-label','Отменить запись')\n      if(pointer?.locked)haptic('rigid')\n", 1),
    ],
    "folders": [
        ("folders.focus", *FOCUS, 2),
        # Назад — ровно на шаг: из «Новой папки» на лист, с которого пришли, а не сразу к чатам.
        ("folders.step", "   if(editor){editor.back();return true}\n   return close()\n }\n",
         "   if(editor){editor.back();return true}\n   return leave()\n }\n"
         " let trail=[]\n function leave(){const again=trail.pop();if(!again)return close();again();return true}\n", 1),
        ("folders.step-close", "   release();layout.inert=false\n   if(origin?.isConnected)", "   release();trail=[];layout.inert=false\n   if(origin?.isConnected)", 1),
        ("folders.step-editor", "back:()=>{if(!busy)close()}", "back:()=>{if(!busy)leave()}", 1),
        ("folders.step-from", "   if(key==='create'){edit(fresh(),'create');return}\n",
         "   if(overlay.querySelector('.fdOrder')&&/^(create|import|change:)/.test(key))trail=[manage]\n"
         "   if(key==='create'){edit(fresh(),'create');return}\n", 1),
        ("folders.step-code", "       edit({...data.folder,id:data.folderId},'create')\n",
         "       trail.push(()=>{importer();overlay.querySelector('.fdCode').value=code})\n"
         "       edit({...data.folder,id:data.folderId},'create')\n", 1),
        ("folders.share-note", "<p>В копии будут правила папки и общие группы. Личные переписки останутся у вас.</p>", "", 1),
        ("folders.share-term", "make('send','Отправить в чат','Forward','fdPrimary fdSend')+\n"
                               "     '<p>Код действует 7 дней или до изменения папок.</p>')",
         "make('send','Отправить в чат','Forward','fdPrimary fdSend'))", 1),
        ("folders.people", "if(user.id!==me&&!direct.has(user.id))targets.set(",
         "if(user.id!==me&&!user.extra&&!user.aside&&!direct.has(user.id))targets.set(", 1),
        ("folders.feel-tab", "   selected=id;onlyUnread=filter\n   rails.close();refreshList();haptic()\n",
         "   const lifted=lensUp(rail)\n   selected=id;onlyUnread=filter\n   rails.close();refreshList()\n"
         "   if(!lifted)haptic()\n", 1),
        ("folders.feel-menu", "   haptic()\n }\n function sheet(", "   haptic('medium')\n }\n function sheet(", 1),
        ("folders.feel-lift", "     row.classList.add('held');haptic()\n", "     row.classList.add('held');haptic('medium')\n", 1),
        ("folders.feel-swap", "     if(hit)move(b,hit)\n", "     if(hit){move(b,hit);haptic()}\n", 1),
        ("folders.feel-fail", "     if(hint){hint.hidden=false;hint.textContent=errorText(e)}\n",
         "     haptic('error')\n     if(hint){hint.hidden=false;hint.textContent=errorText(e)}\n", 1),
        # Папку сохранили — success; удалили — удар был на кнопке.
        ("folders.feel-saved", "   if(!saved)return\n   close();choose(select,select===selected&&onlyUnread)\n",
         "   if(!saved)return\n   if(list.length>=base.length)haptic('success')\n"
         "   close();choose(select,select===selected&&onlyUnread)\n", 1),
        ("folders.feel-ask", "   if(key==='remove'){confirmRemoval();return}\n",
         "   if(key==='remove'){haptic('warning');confirmRemoval();return}\n", 1),
        ("folders.feel-remove", "   if(key==='delete')execute(", "   if(key==='delete')haptic('rigid')\n   if(key==='delete')execute(", 1),
        ("folders.feel-all", "       announce(key==='read'?'Все чаты отмечены прочитанными':", "       haptic('light')\n"
                             "       announce(key==='read'?'Все чаты отмечены прочитанными':", 1),
        ("folders.feel-sent", "close();openSent(sent.room);announce('Папка отправлена')\n",
         "haptic('success');close();openSent(sent.room);announce('Папка отправлена')\n", 1),
    ],
    "call-profile": [
        ("call.focus", *FOCUS, 1),
        ("call.fav", "favorite.hidden=!(self.role==='star'&&host.getFavorites", "favorite.hidden=!(isBoss(self.role)&&!user.aside&&host.getFavorites", 1),
        ("call.quick", "quick.hidden=!(self.role==='star'&&host.getQuickCall", "quick.hidden=!(isBoss(self.role)&&!user.aside&&host.getQuickCall", 1),
        ("call.who", "if(person(s.actor)?.role!=='star')return", "if(!isBoss(person(s.actor)?.role))return", 1),
        ("call.feel-mark", "     update()\n     haptic()\n", "     update()\n     haptic('light')\n", 1),
        ("call.feel-fail", "     const note=s.$('.cpNotice')\n", "     haptic('error')\n     const note=s.$('.cpNotice')\n", 1),
        ("call.feel-back", "     if(!reduced())el.style.transform='translateX('+Math.max(0,dx)+'px)'\n",
         "     feelEdge(drag,dx,el.clientWidth*.3,haptic)\n"
         "     if(!reduced())el.style.transform='translateX('+Math.max(0,dx)+'px)'\n", 1),
    ],
    "thread-search": [
        ("find.open-part", "     if(first&&item.offsetHeight>s.feed.clientHeight){\n       const box=s.feed.getBoundingClientRect(),at=",
         "     const box=openPart(s.feed)\n     if(first&&item.offsetHeight>box.height){\n       const at=", 1),
    ],
    "chat": [
        # Цифра на «Связи» снаружи и на вкладке «Чаты» внутри — одна: приглашение тоже ждёт ответа.
        ("chat.badge-invites", "  hub.update(unread)\n", "  hub.update(unread+db.invites.length)\n", 1),
        ("chat.focus", *FOCUS, 5),
        # Лента стоит и под шапкой, и под полем (adapter.js, stretch): высоту низа мерим сразу, а «что видно» — без закрытого.
        ("chat.fit-room", "  if(down)bottom()\n }\n function renderRef(){", "  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){", 1),
        ("chat.open-part-text", "     const box=feed.getBoundingClientRect()\n     const roomAbove=", "     const box=openPart(feed)\n     const roomAbove=", 1),
        ("chat.open-part-jump", "const feed=$('.feed'),box=feed.getBoundingClientRect()\n   let focus=n", "const feed=$('.feed'),box=openPart(feed)\n   let focus=n", 1),
        ("chat.open-part-forward", "const feed=$('.feed'),box=feed.getBoundingClientRect(),item=", "const feed=$('.feed'),box=openPart(feed),item=", 1),
        ("chat.open-part-react", "clip=chip.closest('.feed').getBoundingClientRect()", "clip=openPart(chip.closest('.feed'))", 1),
        ("chat.open-part-photo", "const feed=origin.closest('.feed')?.getBoundingClientRect()||box", "const list=origin.closest('.feed'),feed=list?openPart(list):box", 1),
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
        # Фото уменьшаем сами перед отправкой — ему можно быть тяжелее.
        ("chat.size", "f.size>20*1024*1024){announce('Выберите непустой файл до 20 МБ')",
         "f.size>maxSize(f)*1024*1024){announce('Выберите непустой файл до '+maxSize(f)+' МБ')", 1),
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
        # То же меню у видеосообщения: кружок в нём — по месту между этими отступами.
        ("chat.edges-round", "     const space=h-24-e.offsetHeight-(stacked?20:10)\n",
         "     const space=h-above-below-24-e.offsetHeight-(stacked?20:10)\n", 1),
        # Ширина пузыря дробная: округлённая вниз, она уводила время в меню на вторую строку.
        ("chat.lift-width", "     twin.style.width=bub.offsetWidth+'px'\n", "     twin.style.width=style.width\n", 1),
        ("chat.size-photos", "f.size>20*1024*1024))return announce('Проверьте размер каждого фото. Максимум 20 МБ.')",
         "f.size>maxSize(f)*1024*1024))return announce('Проверьте размер каждого фото. Максимум 60 МБ.')", 1),
        ("chat.size-record", "   if(!file.size||file.size>20*1024*1024)return announce('Запись должна быть до 20 МБ')\n",
         "   if(!file.size||file.size>10*1024*1024)return announce('Запись должна быть до 10 МБ')\n", 1),
        # ── отклик ──
        ("chat.feel", " const haptic=()=>{try{host.haptic?.()}catch{}}\n",
         " const haptic=(kind,force)=>{try{host.haptic?.(kind,force)}catch{}}\n", 1),
        ("chat.feel-reply", "   if(feedback)haptic()\n", "   if(feedback)haptic('light')\n", 1),
        ("chat.feel-menu", "menuId=mid;paletteOpen=false;haptic()\n", "menuId=mid;paletteOpen=false;haptic('medium')\n", 1),
        ("chat.feel-attach", "   attachment={observer,plus,tray}\n   const pop=", "   attachment={observer,plus,tray}\n   haptic('light')\n   const pop=", 1),
        ("chat.feel-attach-drop", "     tray.style.transform='translateY('+(dy<0?dy*.12:dy*.77)+'px)'\n",
         "     tray.style.transform='translateY('+(dy<0?dy*.12:dy*.77)+'px)'\n     feelEdge(drag,dy,52,haptic)\n", 1),
        ("chat.feel-photo-drop", "     }else{drop=Math.max(0,dy);position()}\n",
         "     }else{drop=Math.max(0,dy);position();feelEdge(drag,drop,h/4,FEEL)}\n", 1),
        ("chat.feel-photo-pick", "     if(btn.hasAttribute('data-pv-index'))return show(+btn.dataset.pvIndex)\n",
         "     if(btn.hasAttribute('data-pv-index')){FEEL();return show(+btn.dataset.pvIndex)}\n", 1),
        ("chat.feel-photo-fail", "           feedback.textContent='Не удалось сохранить фото'\n",
         "           FEEL('error')\n           feedback.textContent='Не удалось сохранить фото'\n", 1),
        # Отправка — в самом нажатии, а не когда ответил сервер.
        ("chat.feel-send", "  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()\n",
         "  haptic('light')\n  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()\n", 1),
        ("chat.feel-sent", "    haptic();await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()\n",
         "    await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()\n", 1),
        ("chat.feel-unsent", "  }catch(e){if(e.status===409&&draft){", "  }catch(e){haptic('error');if(e.status===409&&draft){", 1),
        ("chat.feel-act", "   busy=true\n   const actor=me,gen=sceneGeneration\n   try{\n    const res=await service.act({op,room:id,...extra})\n",
         "   busy=true;feelStart(op,extra,haptic)\n   const actor=me,gen=sceneGeneration\n   try{\n    const res=await service.act({op,room:id,...extra})\n", 1),
        ("chat.feel-done", "    haptic()\n    const older=['delete','deleteMany','react'].includes(op)",
         "    feelDone(op,haptic)\n    const older=['delete','deleteMany','react'].includes(op)", 1),
        ("chat.feel-heart", "     await act('react',{id:mid,emoji:'❤️',active:true})\n   }\n",
         "     await act('react',{id:mid,emoji:'❤️',active:true})\n   }else haptic('light')\n", 1),
        ("chat.feel-fail", "    const perform=()=>route(a,k,z,node).catch(fail)\n",
         "    const perform=()=>route(a,k,z,node).catch(e=>{haptic('error');fail(e)})\n", 1),
        ("chat.feel-limit", "   else return announce('Можно выбрать до 20 сообщений')\n",
         "   else{haptic('error');return announce('Можно выбрать до 20 сообщений')}\n", 1),
        ("chat.feel-limit-drag", "             if(!warned)announce('Можно выбрать до 20 сообщений')\n",
         "             if(!warned){haptic('error');announce('Можно выбрать до 20 сообщений')}\n", 1),
        ("chat.feel-limit-chats", "    else return announce('Можно выбрать до 10 чатов')\n",
         "    else{haptic('error');return announce('Можно выбрать до 10 чатов')}\n", 1),
        ("chat.feel-ask-erase", "   cancel.focus({preventScroll:true})\n   motion($('.overlay'),[{opacity:0},{opacity:1}],160)\n",
         "   haptic('warning')\n   cancel.focus({preventScroll:true})\n   motion($('.overlay'),[{opacity:0},{opacity:1}],160)\n", 1),
        ("chat.feel-erase", "   await erase(plan.ids,plan.bulk||plan.ids.length>1)\n",
         "   haptic('rigid')\n   await erase(plan.ids,plan.bulk||plan.ids.length>1)\n", 1),
        ("chat.feel-dust", "   clearPick();dissolve.play(snapshot)\n", "   haptic('soft')\n   clearPick();dissolve.play(snapshot)\n", 1),
        ("chat.feel-confirm", " function confirm(label,action,text='Подтвердить',note='',groupPage=false){\n",
         " function confirm(label,action,text='Подтвердить',note='',groupPage=false){\n"
         "   haptic(action==='copySelected'?'light':'warning')\n", 1),
        ("chat.feel-text", "    setTranscript(node,open,true)\n    break\n", "    setTranscript(node,open,true);haptic()\n    break\n", 1),
        ("chat.feel-hold", "     setEditRooms(true)\n     inboxTools.toggle(rid)\n",
         "     setEditRooms(true)\n     inboxTools.toggle(rid,'medium')\n", 1),
        ("chat.feel-record", "onReady:queueRecording,onError:announce,onMode(mode,video){",
         "onReady:queueRecording,onError(text){haptic('error');announce(text)},onMode(mode,video){", 1),
        # ── отправка без ожидания и лента по строкам: сам код — team_ui/letters.js ──
        ("chat.letters", " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n",
         LETTERS + " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n"
         "  if(!destroyed&&input&&room()&&!editing&&!sending&&(text||fileDraft)&&!fileDraft?.voice&&!fileDraft?.round)return post(input,text)\n", 1),
        # Кнопка «Отправить» и крестик ответа не забирают фокус у поля: клавиатура остаётся на месте.
        ("chat.keep-keys", "   input.onblur=()=>presence.idle()\n",
         "   input.onblur=()=>presence.idle()\n"
         "   $('main>footer').addEventListener('mousedown',e=>{if(e.target.closest('.send,.ref'))e.preventDefault()})\n", 1),
        ("chat.letters-tick", " const tick=(r,m)=>!m||m.author!==me?'':icon(",
         " const tick=(r,m)=>!m||m.author!==me?'':m.letter?(m.letter.state==='error'?'':CLOCK):icon(", 1),
        ("chat.letters-menu", "${ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}",
         "${m.letter?'':ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}", 1),
        ("chat.letters-rows", "   const loaded=messages(r),list=albumRows(loaded.filter(m=>!m.deleted))\n   let html=!service.demo",
         "   const loaded=messages(r),list=albumRows([...arrived(r,loaded),...waiting(r)])\n"
         "   const rows=[],add=(key,part)=>{rows.push([key,part]);html+=part}\n   let html=''\n   const older=!service.demo", 1),
        ("chat.letters-day", "     if(newDay)html+=`<div class=\"day\">${label}</div>`\n     html+=bubble(r,m,newDay?null:prev,next&&day(next.ts)===label?next:null)\n"
         "   })\n   html=html||empty('Сообщений пока нет','MessageCircle')\n",
         "     if(!i&&older)add('older',older)\n"
         "     if(newDay)add('d'+label,`<div class=\"day\">${label}</div>`)\n     add('m'+m.id,bubble(r,m,newDay?null:prev,next&&day(next.ts)===label?next:null))\n"
         "     if(m.letter?.state==='error')add('e'+m.letter.key,unsentRow(m.letter))\n"
         "   })\n   if(!list.length)add('empty',older||empty('Сообщений пока нет','MessageCircle'))\n", 1),
        ("chat.lay-landing", "    stopLanding()\n    const awaiting=", "    const awaiting=", 1),
        ("chat.lay", "    oldFeed=html;feed.innerHTML=html\n", "    oldFeed=html;lay(feed,rows,force||locating||threadSearch.active(),arrival)\n", 1),
        ("chat.lay-rounds", "     if(old){\n       // Keep the same decoder",
         "     // Строка прежняя: всё уже привязано, а вынутое и вставленное назад видео встало бы.\n"
         "     if(old===key){if(playingRound===key)updateRound(key);roundObserver?roundObserver.observe(key):previewRound(key,true);continue}\n"
         "     if(old){\n       // Keep the same decoder", 1),
        ("chat.shot-choose", "fileDraft={file:f,voice,duration,round};", "gauge(f);fileDraft={file:f,voice,duration,round};", 1),
        ("chat.lay-photos", "      const f=msg(img.dataset.img)?.file;if(f)getUrl(f)", "      const f=sight(img.dataset.img)?.file;if(f)getUrl(f)", 1),
        ("chat.lay-same-photo", "   img.src=url\n }\n function bubble(", "   if(img.getAttribute('src')!==url)img.src=url\n"
         "   if(!box){learnShot(look,url);shotSides(img)}\n }\n function bubble(", 1),
        ("chat.ripe-photo", "   const box=img.closest('.mosaic')\n   if(box&&img===",
         "   const box=img.closest('.mosaic'),look=sight(img.dataset.img)?.file\n"
         "   if(look?.pic){const pic=look.pic;look.pic=null;for(const a of img.attributes)pic.setAttribute(a.name,a.value);img.replaceWith(pic);img=pic}\n"
         "   if(box&&img===", 1),
        ("chat.lead-shape", "return '<div class=\"mosaic\" role=", "return '<div class=\"mosaic'+leadShape(photos)+'\" role=", 1),
        # Снимок — в край пузыря, без рамки; без подписи время лежит на нём самом (host.css, letters.js).
        ("chat.shot-frame", "data-img=\"${m.id}\">`,'media')", "data-img=\"${m.id}\">`,'media',shotFrame(f))", 1),
        ("chat.shot-kind", "   const photoOnly=type(m.file)==='image'&&!author&&!mark&&!m.text&&!reacts&&!m.forwarded\n",
         "   const shot=kind==='image'||kind==='video'&&!m.file.round\n", 1),
        ("chat.shot-class", "${photoOnly?' photoOnly':''}", "${shot?m.text||reacts?' snap':' snap over':''}", 1),
        ("chat.open-part-keep", "edge=feed.getBoundingClientRect().top\n", "edge=openPart(feed).top\n", 1),
        ("chat.letters-url", "   const which=id,scene=sceneGeneration\n", "   if(f.local)return f.local\n   const which=id,scene=sceneGeneration\n", 1),
        # Последнее в списке чатов — и то, что ещё едет: с часами, не ушло — с красным знаком.
        ("chat.letters-latest", " const latest=r=>r.messages.findLast(", " const latest=r=>waiting(r).findLast(m=>!m.next)||r.messages.findLast(", 1),
        ("chat.letters-list", "<time>'+tick(r,m)+esc(when)", "<time>'+(m?.letter?.state==='error'?FAILED:tick(r,m))+esc(when)", 1),
        ("chat.letters-land", "   const confirmed=reconcileOutbox(state)\n", "   const confirmed=reconcileOutbox(state)\n   settle(state,confirmed,seq)\n", 1),
        ("chat.letters-gone", "   for(const item of outbox.values())forgetRecording(item)\n   attachment?",
         "   for(const item of outbox.values())forgetRecording(item)\n   for(const item of unsent.values())forgetLetter(item)\n   leaveTray()\n   attachment?", 1),
        ("chat.letters-again", "   case 'dropPhoto':dropPhoto(Number(k));break\n", """   case 'retryText':case 'dropText':{
     const item=unsent.get(+k)
     if(!item||item.actor!==me||item.rid!==id||item.state!=='error')return
     if(a==='retryText'){haptic('light');item.state='waiting';paint();mailAll();break}
     haptic('rigid');forgetLetter(item);paint();refreshList()
     // Набранное не пропадает: поле свободно — текст возвращается в него.
     const input=$('.entry')
     if(item.text&&input&&!input.value&&!editing){input.value=item.text;fit();remember()}
     break
   }
   case 'dropPhoto':dropPhoto(Number(k));break
""", 1),
        # Приложение на айфоне по этому слову открывает медиатеку сразу, без второго меню.
        ("chat.source", "     input.click()\n     break\n", "     host.onPick?.(a)\n     input.click()\n     break\n", 1),
        # Своя шторка приложения на скрепку: выбранное в ней уходит сразу.
        ("chat.tray", "   case 'plus':openAttach();break\n", "   case 'plus':openTray()||openAttach();break\n", 1),
        ("chat.tray-files", "node.value='';choosePhotos(files)}", "node.value='';parcel?sendPicked(files):choosePhotos(files)}", 1),
        ("chat.tray-room", " function showRoom(next,go,animate=true){\n   if(sending||destroyed)return\n",
         " function showRoom(next,go,animate=true){\n   if(sending||destroyed)return\n   leaveTray()\n", 1),
        # ── что на экране и чат по номеру (уведомление на телефоне) ──
        ("chat.view", "   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');refreshList();return}\n",
         "   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');refreshList();host.onView?.();return}\n", 1),
        ("chat.view-room", "   refreshList()\n   const input=$('.entry')\n", "   refreshList();host.onView?.()\n   const input=$('.entry')\n", 1),
        ("chat.open", "openChat:rid=>{callProfile.release();profile.release();showRoom(rid)},",
         "openChat,view:()=>({page:hub.page(),room:id}),", 1),
        ("chat.open-fn", " return {ready,destroy:teardown,back,refreshCalls:callsChanged,", """ // Чат по номеру: с любого места раздела. Чата уже нет — просто «Чаты».
 async function openChat(rid){
   for(let n=0;n<60&&sending&&!destroyed;n++)await new Promise(done=>setTimeout(done,50))
   if(destroyed||!db)return
   const find=()=>db.rooms.find(r=>r.id===rid&&!r.hidden)
   // Наш вопрос серверу мог обогнать другой — тогда его ответ молча пропадает: спрашиваем ещё раз.
   for(let n=0;n<5&&!find()&&!destroyed;n++){
     const mine=sequence+1
     try{await refresh(true)}catch(e){if(!destroyed)fail(e);break}
     if(sequence<=mine)break
   }
   if(destroyed||!db)return
   const target=find()
   // Запись и выбранный файл пропали бы — их сначала закончить; правка сообщения снимается, черновик остаётся.
   if((sending||rec?.active()||fileDraft)&&target?.id!==id)return announce('Сначала завершите запись или отправку сообщения')
   if(editing&&target?.id!==id)cancelReference()
   closeOverlay();folders.close();themes.close();callProfile.release();profile.release();groupProfile.release();threadSearch.close()
   if(marked.size)clearPick()
   if(target&&id===target.id&&hub.page()==='chats'){bottom();readLast();return}
   if(editRooms)setEditRooms(false)
   if(target)showRoom(target.id)
   else{showRoom(null);if(archived)folder(false);hub.showTab('chats')}
   host.onChange?.({page:target?'dialog':'inbox',role:get(me).role})
 }
 return {ready,destroy:teardown,back,refreshCalls:callsChanged,""", 1),
    ],
}

# Чего в продукте быть не должно: слова стенда и прямые обращения, которые связка заменила.
LEFT_JS = ("локальном стенде", "document.activeElement", "document.elementFromPoint", "navigator.clipboard.writeText(value)",
           "20 МБ", "Откройте раздел заново", "по HTTPS", "AMBAR_DEMO", "wireDemo", "sample-voice", "people.webp",
           "peaks.json")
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
            "const STYLES=" + json.dumps(css, ensure_ascii=False) + ";\n"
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
