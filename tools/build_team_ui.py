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
# Переход между списком и чатом — тоже внутри chat.js.
PASSAGE = (SRC / "passage.js").read_text(encoding="utf-8")
# Ход листа — общий у чата и у карточек: стоит перед файлами пакета, как связка.
GLIDE = (SRC / "glide.js").read_text(encoding="utf-8")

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
        # Окно смахнули вниз — оно уходит с того места, где его отпустили.
        ("gestures.drop", "   if(d.mode!=='back'&&d.mode!=='dismiss')return\n",
         "   if(d.mode!=='back'&&d.mode!=='dismiss')return\n"
         "   if(d.mode==='dismiss'&&d.delta>=72){closePanel();if(!d.panel.closest('.overlay'))return}\n", 1),
        ("gestures.feel-back", "     d.delta=clamp(x,d.width)\n     translate(d.room,d.delta)\n",
         "     d.delta=clamp(x,d.width)\n     translate(d.room,d.delta)\n"
         "     feelEdge(d,d.delta,Math.min(106,d.width*.26),haptic)\n", 1),
        # Раздел живёт в теневом дереве: документ под пальцем видит только его оболочку, а не сообщение.
        ("gestures.under", "const row=document.elementFromPoint(", "const row=(SHADOW||document).elementFromPoint(", 1),
        # ── на телефоне чат смахивают вправо откуда угодно, а ведёт его переход (team_ui/passage.js); ответ — только влево ──
        ("gestures.pass", "allowBack,reply,stopEntry,showList,", "allowBack,passage,letGo,mayHold,scrub,reply,stopEntry,showList,", 1),
        ("gestures.pass-where", """   const el=e.target
   if(el.closest('.fdLayer,.chatKinds,.themeStage,.profileScreen,.callMount,.roundDial,input,textarea,a,video,audio,[contenteditable],.mic,.recordArea'))return
""", """   const el=e.target
   const pass=!!el.closest('main.room')&&passage.fits()&&!el.closest('.themeStage,.roundDial,input,textarea,[contenteditable],.mic,.recordArea,.refPhotos')
   if(el.closest('.fdLayer,.chatKinds,.themeStage,.profileScreen,.callMount,.roundDial,input,textarea,a,video,audio,[contenteditable],.mic,.recordArea'))return pass&&{pass}
""", 1),
        ("gestures.pass-hit", "   if(!scroll&&!panel)return\n", "   if(!scroll&&!panel)return pass&&{pass}\n", 1),
        ("gestures.pass-hit-feed", "   return {scroll,panel,pick,b,edge,plain,chat,inbox,",
         "   return {pass,scroll,panel,pick,b,edge,plain,chat,inbox,", 1),
        ("gestures.pass-warm", "   if(Math.max(Math.abs(x),Math.abs(y))<7)return\n",
         "   if(d.pass&&d.scroll&&x>2&&x>1.24*Math.abs(y)&&allowBack())passage.warm()\n   if(Math.max(Math.abs(x),Math.abs(y))<7)return\n", 1),
        ("gestures.pass-start", "     }else if(x>0&&(d.edge||d.plain)&&allowBack()){\n",
         "     }else if(d.pass&&x>0){\n"
         "       d.mode=allowBack()?'pass':'ignore'\n"
         "       if(d.mode==='pass')passage.grab(x)\n"
         "     }else if(x>0&&(d.edge||d.plain)&&allowBack()){\n", 1),
        ("gestures.pass-drag", "   }else if(d.mode==='back'){\n     d.delta=clamp(x,d.width)\n",
         "   }else if(d.mode==='pass'){\n     passage.drag(x)\n   }else if(d.mode==='back'){\n     d.delta=clamp(x,d.width)\n", 1),
        ("gestures.pass-drop", "   if(d.range)d.range.end(true)\n", "   if(d.mode==='pass')passage.back()\n   if(d.range)d.range.end(true)\n", 1),
        ("gestures.pass-free", "   if(d.mode==='folder')return pager().end(d)\n",
         "   if(d.mode==='pass')return passage.free(allowBack())\n   if(d.mode==='folder')return pager().end(d)\n", 1),
        # Рука вместо стрелки нужна только мыши. Пальцу она ни к чему, а стоит дорого: класс меняет вид курсора у каждого элемента
        # страницы, и на телефоне любое смахивание начиналось и кончалось заминкой в несколько кадров.
        ("gestures.touch-light", "      root.classList.add('grabbing')\n", "      if(d.pointer!=='touch')root.classList.add('grabbing')\n", 1),
        # Отпустили — сообщение везёт обратно приложение (letters.js, letGo). Перехватили на полпути — подпись больше не держит.
        ("gestures.let-go", "   const {row,mark}=d\n   row.style.removeProperty('--shift')\n",
         "   const {row,mark}=d\n   if(d.delta&&!reduced()&&letGo(row,mark))return\n   row.style.removeProperty('--shift')\n", 1),
        ("gestures.take-again", "   d.row.querySelector('.pullCue')?.remove()\n",
         "   d.row.querySelector('.pullCue')?.remove()\n   for(const el of d.row.children)el.style.transform=el.style.transition=''\n", 1),
        # Удержание, как в телеграме: сообщение сжимается под пальцем и через 0,32 с раскрывается в меню (adapter.js, squeeze).
        ("gestures.squeeze", """   if(d.b)d.timer=setTimeout(()=>{
     if(drag!==d||!d.b.isConnected)return
     suppress=true;reset();options(d.mid)
   },410)
""", """   if(d.b){
     d.squeeze=mayHold(d.mid)&&squeeze(d.b)
     d.timer=setTimeout(()=>{
       if(drag!==d||!d.b.isConnected)return
       const now=d.squeeze?d.squeeze.take():1
       suppress=true;reset();options(d.mid,now)
     },PRESS.wait+PRESS.ms)
   }
""", 1),
        ("gestures.squeeze-moved", "   clearTimeout(d.timer);clearTap()\n", "   clearTimeout(d.timer);clearTap();if(d.squeeze)d.squeeze.drop()\n", 1),
        ("gestures.squeeze-left", "   clearTimeout(d.timer);clearTimeout(d.wheelTimer)\n",
         "   clearTimeout(d.timer);clearTimeout(d.wheelTimer);if(d.squeeze)d.squeeze.drop()\n", 1),
        # Кнопка, дорожка и цитата внутри сообщения — тоже сообщение: с них его держат и смахивают. Дорожку включённого голосового
        # палец перематывает (letters.js, scrub).
        ("gestures.inside", "   const b=feed&&bubbleAt(el)\n",
         "   const b=feed&&(bubbleAt(el)||el.closest('.bub :is(.play,.letters,.quote)')?.closest('.bub'))\n   const rail=b&&el.closest('.rail')\n", 1),
        ("gestures.inside-hit", "   return {pass,scroll,panel,pick,b,edge,", "   return {pass,rail,scroll,panel,pick,b,edge,", 1),
        ("gestures.scrub", "     if(d.inbox&&pager()?.start(d)){\n",
         "     if(d.rail&&scrub.start(d.mid)){\n       d.mode='scrub'\n     }else if(d.inbox&&pager()?.start(d)){\n", 1),
        ("gestures.scrub-move", "   }else if(d.mode==='pass'){\n     passage.drag(x)\n",
         "   }else if(d.mode==='scrub'){\n     scrub.move(x/d.rail.clientWidth)\n   }else if(d.mode==='pass'){\n     passage.drag(x)\n", 1),
        ("gestures.scrub-drop", "   if(d.mode==='pass')passage.back()\n", "   if(d.mode==='pass')passage.back()\n   if(d.mode==='scrub')scrub.end(false)\n", 1),
        ("gestures.scrub-end", "   if(d.mode==='pass')return passage.free(allowBack())\n",
         "   if(d.mode==='pass')return passage.free(allowBack())\n   if(d.mode==='scrub')return scrub.end(true)\n", 1),
        # Второй палец не отбирает чат у первого.
        ("gestures.pass-second", "   suppress=false\n   stopScroll();stopTransition();pager()?.reset()\n",
         "   if(drag?.mode==='pass'&&!e.isPrimary){e.stopImmediatePropagation();return}\n"
         "   suppress=false\n   stopScroll();stopTransition();pager()?.reset()\n", 1),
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
        # Линза и страница едут вместе — и трогаются вместе (adapter.js, whenSeen).
        ("tab-lens.seen", "return lens.animate([from,pose()],pageAnimation.effect.getTiming())",
         "return whenSeen(lens.animate([from,pose()],pageAnimation.effect.getTiming()))", 1),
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
        ("play.rate-out", "   clearTimeout(hold)\n   menu.hidden=!open\n", "   clearTimeout(hold)\n   if(!open)twinOut(menu,'translateY(-5px) scale(.92)',true)\n   menu.hidden=!open\n", 1),
        # Пауза, скорость и крестик не забирают фокус у поля: клавиатура остаётся. «К сообщению» уводит, может быть, в другой чат.
        ("play.slot", " root.prepend(bar)\n",
         " root.prepend(bar)\n bar.addEventListener('mousedown',e=>{if(e.target.closest('button:not(.pbInfo)'))e.preventDefault()})\n"
         " slotOf(root,bar,signal)\n", 1),
        # Полоска новой записи начинается с нуля, а не убегает к нему от конца прошлой.
        ("play.line", "   revealBar()\n   draw()\n   return active\n",
         "   bar.classList.remove('playing');progress.style.transform='scaleX(0)';progress.offsetWidth\n"
         "   revealBar()\n   draw()\n   return active\n", 1),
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
        # Меню «Ещё», вопрос и подсказка уходят, а не пропадают.
        ("profile.menu-out", "   menu.hidden=true;menu.replaceChildren();layer=''\n", "   clearOut(menu,'scale(.88)')\n   menu.hidden=true;menu.replaceChildren();layer=''\n", 1),
        ("profile.menu-next", "   menu.className='profileShade '+kind\n", "   clearOut(menu,'scale(.88)')\n   menu.className='profileShade '+kind\n", 1),
        ("profile.menu-in", "   motion(box,[{opacity:.35,transform:'scale(.82)'},{opacity:1,transform:'scale(1)'}],225)\n",
         "   motion(box,[{opacity:.35,transform:'scale(.82)'},{opacity:1,transform:'scale(1)'}],225)\n"
         "   motion(menu,[{opacity:0},{opacity:1}],200,{pseudoElement:'::before',easing:'ease-in-out'})\n", 1),
        ("profile.hint-out", "hintTimer=setTimeout(()=>el.hidden=true,2250)", "hintTimer=setTimeout(()=>{twinOut(el,'translateY(7px) scale(.93)');el.hidden=true},2250)", 1),
        # Карточку смахивают вправо откуда угодно, и экран под ней живёт (team_ui/glide.js); движение пакета — рядом со списком.
        ("profile.sheet", "   edge(el)\n", "   edge(el)\n   makeSheet(el,{may:()=>page===el&&!editor&&!layer&&!$('.shViewer'),away(){if(page===el)release(true)}})\n", 1),
        ("profile.sheet-edge", "     if(e.isPrimary&&e.button===0&&!editor&&", "     if(!sheetOf(el)?.fits()&&e.isPrimary&&e.button===0&&!editor&&", 1),
        ("profile.sheet-back", "   if(layer)dismiss()\n   else release(true)\n", "   if(layer)dismiss()\n   else if(!sheetOf(page)?.leave())release(true)\n", 1),
        ("profile.sheet-drop", "settleProfile(old);lib?.destroy();old.remove()\n", "settleProfile(old);putAway(old,()=>lib?.destroy())\n", 1),
        # Чат открывают из карточки: над своим же чатом она уходит, как по «назад», на другой — остаётся под ним, пока он едет.
        ("profile.search-aside", "      return searchThread(r,user,()=>release(true))\n",
         "      return searchThread(r,user,()=>sheetOf(page)?.leave(true)||release(true))\n", 1),
        ("profile.cover", "   release()\n   openThread(id,rid,mid).catch(fail)\n",
         "   openThread(id,rid,mid,isUnder=>{\n"
         "     if(!isUnder)coverWith(page)\n"
         "     if(!isUnder||!sheetOf(page)?.leave())release(isUnder&&!!sheetOf(page)?.fits())\n"
         "   }).catch(fail).finally(()=>uncover())\n", 1),
        ("profile.feel-back", "el.style.transform='translateX('+drag.distance+'px)'}\n",
         "el.style.transform='translateX('+drag.distance+'px)';feelEdge(drag,drag.distance,Math.min(el.clientWidth*.24,104),haptic)}\n", 1),
        ("profile.feel-fail", ".catch(err=>{if(page)hint(", ".catch(err=>{haptic('error');if(page)hint(", 1),
    ],
    "group-profile": [
        ("group.focus", *FOCUS, 3),
        ("group.shared-note", "'<small aria-hidden=\"true\"></small></label>'+\n"
                              "     '<p>Название и фото видны всем участникам группы.</p></div>')",
         "'<small aria-hidden=\"true\"></small></label></div>')", 1),
        ("group.menu-out", "   menu.hidden=true\n   const trigger=", "   twinOut(menu,'scale(.88)')\n   menu.hidden=true\n   const trigger=", 1),
        ("group.sheet", "   edge(page)\n   update()\n",
         "   edge(page)\n   makeSheet(page,{may:()=>current===s&&!editing()&&$('.gpMenu').hidden,away(){if(current===s)release(true)}})\n   update()\n", 1),
        ("group.sheet-edge", "     if(e.isPrimary&&e.button===0&&!e.target", "     if((editing()||!sheetOf(page)?.fits())&&e.isPrimary&&e.button===0&&!e.target", 1),
        ("group.sheet-back", "   else if(!dismissMenu(true))release(true)\n",
         "   else if(!dismissMenu(true)&&!sheetOf(current.page)?.leave())release(true)\n", 1),
        ("group.sheet-drop", "     settleProfile(page)\n     page.remove()\n", "     settleProfile(page)\n     putAway(page)\n", 1),
        ("group.feel-tab", "   s.index=index\n   s.lens.select(index,true)\n",
         "   s.index=index\n   if(!lensUp($('.gpTabs')))haptic()\n   s.lens.select(index,true)\n", 1),
        ("group.feel-back", "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'}\n",
         "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'\n"
         "       feelEdge(drag,drag.distance,Math.min(page.clientWidth*.24,104),haptic)}\n", 1),
    ],
    "inbox-tools": [
        # Архив показался — список тянется дальше, как любой другой, а не упирается.
        ("tools.over", "   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))\n",
         "   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))\n"
         "   const tall=rows.clientHeight,past=pull.closing?0:Math.max(0,pull.amount-90)\n"
         "   rows.style.setProperty('--over',tall*(1-1/(past*.55/tall+1))+'px')\n", 1),
        ("tools.over-end", "   if(commit)closing?dismiss():reveal()\n   rows.style.removeProperty('--pull')\n",
         "   if(commit)closing?dismiss():reveal()\n   rows.style.removeProperty('--pull');rows.style.removeProperty('--over')\n", 1),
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
        # Вкладки сменяются, как в телеграме: прежняя тает поверх новой, и темноты между ними нет (partTabs). Сдвиги пакета
        # остаются там, где таять нечему, — в две колонки.
        ("hub.part", " let moving=[],skin,tail\n function settleSection(){\n", " let moving=[],skin,tail,restTop=0\n"
         " const part=partTabs({layout,inbox,pane,settle(){layout.dataset.view=view;pane.hidden=view==='chats'}})\n"
         " function settleSection(){\n   part.end()\n", 1),
        ("hub.part-take", "     search='';last='';displayed=''\n   }\n   const start=",
         "     search='';last='';displayed=''\n     if(glide)part.take(before,next)\n   }\n   const start=", 1),
        ("hub.part-view", "   view=next\n   layout.dataset.view=view\n", "   view=next\n   if(part.sheet!==inbox)layout.dataset.view=view\n", 1),
        ("hub.part-pane", "   pane.hidden=view==='chats'\n", "   pane.hidden=view==='chats'&&part.sheet!==pane\n", 1),
        ("hub.part-melt", "   if(!dest.clientWidth||displayed==='external')return\n", "   if(!dest.clientWidth||displayed==='external')return part.end()\n", 1),
        ("hub.part-fade", "   const fade=(el,dx,ms,opacity=.18)=>play(el,[\n",
         "   const melt=part.sheet&&play(part.sheet,[{opacity:1},{opacity:0}],100,{easing:'ease-in-out',fill:'both'})\n"
         "   if(melt)melt.onfinish=()=>setTimeout(()=>tidy(melt),300)\n"
         "   const fade=(el,dx,ms,opacity=.18)=>!part.sheet&&play(el,[\n", 1),
        # Список новой вкладки встаёт на своё место сам, а прежний мог ещё докручиваться: палец тут ни при чём.
        ("hub.part-rest", "   render()\n   if(glide)glideSection(", "   render()\n"
         "   restTop=$(view==='chats'?'.rows':'.hubScroll',view==='chats'?inbox:pane)?.scrollTop||0\n   if(glide)glideSection(", 1),
        ("hub.part-calm", " const interrupt=e=>{\n", " const interrupt=e=>{\n"
         "   if(e.type==='scroll'&&(part.sheet?.contains(e.target)||e.target.scrollTop===restTop))return\n", 1),
        # Приложение на телефоне решает, показывать ли уведомление: ему говорят, что сейчас на экране.
        ("hub.view", "   if(glide)glideSection(from,prev<i?1:-1)\n", "   if(glide)glideSection(from,prev<i?1:-1)\n   host.onView?.()\n", 1),
    ],
    # Запись. Микрофон отдаёт звук как есть: браузер его не усиливает, не давит шум и не трогает громкость
    # микрофона в системе — усиление браузера включалось посреди записи, и первая фраза выходила на 20 дБ тише
    # остальных (владелец, 31 дек 2026: «ужаснейшее со звуком»). Громкость выравнивает сервер (team_sound).
    "record": [
        # Отключённая кнопка (идёт разговор) в новых вебвью всё равно получает касание — запись бы началась.
        ("record.disabled", "if(!e.isPrimary||e.button!==0||pointer)return\n    ignoreClick=false\n",
         "if(!e.isPrimary||e.button!==0||pointer||button.disabled)return\n    if(app){app.press();return}\n    ignoreClick=false\n", 1),
        # На айфоне записывает приложение (adapter.js, recorderOf): от страницы — кнопка, её вид, корзина и отправка.
        ("record.app", "haptic=()=>{},icon,onMode=()=>{}}){", "haptic=()=>{},icon,onMode=()=>{},native,choice}){", 1),
        # Микрофон или камера — у каждого чата своё, и выбор переживает уход из чата (letters.js, choiceOf).
        ("record.mode", "destroyed=false, round=false\n", "destroyed=false, round=!!choice?.get()\n", 1),
        ("record.app-wire", "  window.addEventListener('pagehide',reset,options)\n",
         "  window.addEventListener('pagehide',reset,options)\n"
         "  const app=native?.({button,host,video:()=>round,toggle:toggleMode,bin:playBin,onReady,onMode})\n", 1),
        ("record.app-keys", "    if(!activation(e))return\n", "    if(!activation(e)||app)return\n", 1),
        ("record.app-click", "    if(e.detail&&ignoreClick){ignoreClick=false;return}\n",
         "    if(app){app.click();return}\n    if(e.detail&&ignoreClick){ignoreClick=false;return}\n", 1),
        ("record.app-hidden", "    if(!document.hidden)return\n    stopBin()\n", "    if(!document.hidden||app)return\n    stopBin()\n", 1),
        # Свернули приложение или позвонили — запись не пропадает: приложение само ставит её на паузу.
        ("record.app-active", "    active:()=>!!current||!!pointer,\n    cancel:reset,\n",
         "    active:()=>!!current||!!pointer||!!app?.active(),\n    cancel:()=>app?app.cancel():reset(),\n    rest:app&&(()=>{}),\n", 1),
        ("record.app-end", "      stopBin()\n      destroyed=true\n", "      stopBin()\n      app?.destroy()\n      destroyed=true\n", 1),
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
        # Значок кружка — квадратная камера, как в телеграме: такая же в круге записи у приложения.
        ("record.kind-icon", '<circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="4.8" stroke="none" fill="currentColor"/>',
         '<rect x="1.25" y="1.25" width="21.5" height="21.5" rx="6.6"/><circle cx="12" cy="12" r="5.1"/>', 1),
        # Прежний значок сжимается, новый вырастает на его месте.
        ("record.feel-kind", "    round=!round\n    buttonMode('idle')\n    button.firstElementChild?.classList.add('recSwitch')\n    haptic()\n",
         "    round=!round\n    choice?.set(round)\n    const was=button.firstElementChild\n    buttonMode('idle')\n    button.firstElementChild?.classList.add('recSwitch')\n"
         "    if(was&&!matchMedia('(prefers-reduced-motion: reduce)').matches){\n"
         "      was.setAttribute('class','recWas');button.append(was)\n"
         "      const drop=()=>was.remove()\n"
         "      was.animate([{scale:1,opacity:1},{scale:.3,opacity:0}],{duration:130,easing:'ease-in',fill:'both'}).finished.then(drop,drop)\n"
         "    }\n    haptic('light')\n", 1),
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
        ("folders.out", "   overlay?.remove();overlay=null\n",
         "   if(overlay)clearOut(overlay,overlay.matches('.fd-context')?'scale(.78)':'translateY(45px)',{own:true,body:overlay.matches('.fd-editor')?overlay:overlay.firstElementChild})\n"
         "   overlay=null\n", 1),
        ("folders.sheet-in", "   motion(el.firstChild,[{opacity:.5,transform:'translateY(45px)'},{opacity:1,transform:'none'}],265)\n",
         "   motion(el.firstChild,[{opacity:.5,transform:'translateY(45px)'},{opacity:1,transform:'none'}],265)\n"
         "   motion(el,[{opacity:0},{opacity:1}],200,{pseudoElement:'::before',easing:'ease-in-out'})\n", 1),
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
        ("call.sheet", "   edge(s)\n   root.append(el)\n",
         "   edge(s)\n   root.append(el)\n   makeSheet(el,{may:()=>current===s&&!s.closing,away(){if(current===s)back()}})\n", 1),
        ("call.sheet-edge", "     if(e.isPrimary&&e.button===0&&!e.target", "     if(!sheetOf(el)?.fits()&&e.isPrimary&&e.button===0&&!e.target", 1),
        ("call.sheet-back", "   if(s.closing)return true\n   s.closing=true\n",
         "   if(s.closing||sheetOf(s.el)?.leave())return true\n   s.closing=true\n", 1),
        ("call.sheet-drop", "   s.slide?.cancel()\n   s.el.remove()\n", "   s.slide?.cancel()\n   putAway(s.el)\n", 1),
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
        # Ответ сразу поднимает клавиатуру, как в телеграме.
        ("chat.reply-keys", "renderRef();remember();$('.entry').focus({preventScroll:true})\n",
         "renderRef();remember();host.askKeys?.();$('.entry').focus({preventScroll:true})\n", 1),
        # Записывает приложение (adapter.js, recorderOf); звонок и свёрнутое приложение ставят его запись на паузу.
        ("chat.record-app", "haptic,icon,onReady:queueRecording,", "haptic,icon,native:host.recorder,choice:choiceOf(id),onReady:queueRecording,", 1),
        ("chat.record-call", "if(active&&rec?.active())rec.cancel()", "if(active&&rec?.active())(rec.rest||rec.cancel)()", 1),
        ("chat.record-hidden", "else {if(rec?.active())rec.cancel();profile.pause();stopTrack()}",
         "else {if(rec?.active())(rec.rest||rec.cancel)();profile.pause();stopTrack()}", 1),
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
        # Движение видно с первого кадра (adapter.js, whenSeen).
        ("chat.seen", "   if(el&&!reduced())return el.animate(frames,{duration,easing:glide,...extra})\n",
         "   if(el&&!reduced())return whenSeen(el.animate(frames,{duration,easing:glide,...extra}))\n", 1),
        # Меню сообщения: фон размывается и темнеет сам, а не под общей прозрачностью с меню — под ней стекло не размывает
        # ничего, и размытие вставало рывком в конце. Закрывается так же. Сжатое под пальцем расправляется уже в меню.
        # Окна входят и уходят движением, а затемнение под ними — своим; следующее окно встаёт на том же затемнении.
        ("chat.window-over", "   const layer=$('.overlay');modal=name;layer.hidden=false;layer.className='overlay '+(small?'small':'')\n",
         "   const layer=$('.overlay'),shown=!layer.hidden&&!!$('.panel',layer)\n"
         "   if(shown)clearOut(layer,POPPED,{bare:true})\n"
         "   modal=name;layer.hidden=false;layer.className='overlay '+(small?'small':'')\n", 1),
        ("chat.window-in", "   $('.opt button,.panelTop button',layer)?.focus({preventScroll:true})\n",
         "   $('.opt button,.panelTop button',layer)?.focus({preventScroll:true})\n"
         "   const pane=$('.panel',layer)\n"
         "   if(pane)motion(pane,[{opacity:0,transform:POPPED},{opacity:1,transform:'none'}],230,{easing:'ease-out'})\n"
         "   if(pane&&!shown)motion(layer,[{opacity:0},{opacity:1}],200,{pseudoElement:'::before',easing:'ease-in-out'})\n", 1),
        ("chat.window-out", "   const layer=$('.overlay');layer.hidden=true;layer.replaceChildren()\n",
         "   const layer=$('.overlay')\n"
         "   if($('.overlay>.panel'))clearOut(layer)\n"
         "   layer.hidden=true;layer.replaceChildren()\n", 1),
        ("chat.note-out", "notimer=setTimeout(()=>el.hidden=true,3200)",
         "notimer=setTimeout(()=>{twinOut(el,'translate(-50%,7px) scale(.93)');el.hidden=true},3200)", 1),
        ("chat.menu-held", " function options(mid){\n", " function options(mid,held=1){\n", 1),
        ("chat.menu-open", "   anchorMenu(bub,true)\n", "   anchorMenu(bub,true)\n"
         "   motion(layer,[{opacity:0},{opacity:1}],200,{pseudoElement:'::before',easing:'ease-in-out'})\n"
         "   if(held<1)motion(lift.firstElementChild,[{scale:held},{scale:1}],200,{easing:'ease-out'})\n", 1),
        # Меню поверх клавиатуры: фокус у поля заберём, когда меню уже раскрывается. Иначе клавиатура увозила чат раньше его
        # первого кадра, и сообщение подскакивало туда, где его нажали.
        ("chat.menu-seize", "   $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true\n   $('.opt button').focus({preventScroll:true})\n",
         "   const seize=()=>{\n     if(destroyed||modal!=='options'||menuId!==mid)return\n"
         "     $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true\n"
         "     $('.opt button').focus({preventScroll:true})\n   }\n"
         "   if(focusedNode()?.matches?.('input,textarea'))afterSeen(()=>setTimeout(seize,80));else seize()\n", 1),
        ("chat.menu-close", "   const opacity=getComputedStyle(layer).opacity\n", "   const opacity=getComputedStyle(layer,'::before').opacity\n", 1),
        ("chat.menu-ghost", " function dismissControls(lift,returnY,ms){\n", " function dismissControls(lift,returnY,ms,home){\n", 1),
        ("chat.menu-laid", "   const end=()=>ghost.remove()\n",
         "   const row=home&&layDown(ghost,menu,lift,home,ms)\n"
         "   const end=()=>{if(row&&ghost.isConnected)row.classList.remove('menuSource');ghost.remove()}\n", 1),
        ("chat.menu-again", "   $('.reactionAway')?.remove()\n",
         "   $('.reactionAway')?.remove();$('.feed .menuSource')?.classList.remove('menuSource')\n", 1),
        ("chat.menu-home", "     $('.feed .menuSource')?.classList.remove('menuSource')\n     const original=$('.feed [data-mid=\"'+menuId+'\"] .bub'),lift=$('.lifted')\n",
         "     const original=$('.feed [data-mid=\"'+menuId+'\"] .bub'),lift=$('.lifted')\n"
         "     const laid=resumeRound&&!!original&&!!lift&&!reduced()&&!destroyed\n"
         "     if(!laid)$('.feed .menuSource')?.classList.remove('menuSource')\n", 1),
        ("chat.menu-home-pass", "       dismissControls(lift,end.top-lift.getBoundingClientRect().top,dismissMs)\n",
         "       dismissControls(lift,end.top-lift.getBoundingClientRect().top,dismissMs,laid&&(roundLift?.key||original))\n", 1),
        ("chat.menu-home-round", "       if(key.isConnected&&lift&&!reduced())moveRoundLift(", "       if(!laid&&key.isConnected&&lift&&!reduced())moveRoundLift(", 1),
        ("chat.menu-home-text", "     }else if(original&&lift&&!reduced()){\n", "     }else if(!laid&&original&&lift&&!reduced()){\n", 1),
        ("chat.menu-closing", "   motion(ghost,[{opacity},{opacity:0}],ms,{easing:'ease-out'}).finished.then(end,end)\n",
         "   motion(ghost,[{opacity},{opacity:0}],ms,{pseudoElement:'::before',easing:'ease-in-out',fill:'forwards'}).finished.then(end,end)\n", 1),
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
         "   haptic('warning')\n   cancel.focus({preventScroll:true})\n"
         "   motion($('.overlay'),[{opacity:0},{opacity:1}],200,{pseudoElement:'::before',easing:'ease-in-out'})\n", 1),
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
        # ── карточки человека, группы и звонка ездят тем же ходом, что и чат (team_ui/glide.js) ──
        ("chat.sheet-page", "function teamPageMotion(motion,page,closing=false){\n",
         "function teamPageMotion(motion,page,closing=false){\n const own=sheetMotion(page,closing)\n if(own)return own\n", 1),
        ("chat.sheet-profile", " editFades.get(page)?.finish()\n const active=profileFlights.get(page)\n",
         " editFades.get(page)?.finish()\n const own=sheetMotion(page,closing)\n if(own)return own\n const active=profileFlights.get(page)\n", 1),
        # Подпись слоя для приложения — тоже transform: пакет принял бы её за карточку, которую держит палец.
        ("chat.sheet-sign", " const drag=closing&&page.style.transform\n", " const drag=closing&&pulledAside(page)\n", 1),
        ("chat.sheet-sign-back", "closing&&room&&!page.style.transform&&", "closing&&room&&!pulledAside(page)&&", 1),
        ("chat.sheet-land", "{id:'team-page',easing,direction:closing?'reverse':'normal'}",
         "{id:'team-page',easing:closing?GLIDE.home:easing,direction:closing?'reverse':'normal'}", 1),
        # Имя летит из шапки чата в карточку и обратно. Чат бывает светлым, карточка — всегда тёмная: цвет меняется, когда фон
        # под именем наполовину потемнел, и быстро — иначе оно пропадало бы то на светлом, то на сером.
        ("chat.sheet-ink", "     {transform:'none'}],'cubic-bezier(.2,.87,.23,1)')\n",
         "     {transform:'none'}],'cubic-bezier(.2,.87,.23,1)')\n"
         "   const [was,now]=[fromTitle,title].map(el=>getComputedStyle(el).color)\n"
         "   play(title,[{color:was},{color:was,offset:.38},{color:now,offset:.46},{color:now}])\n", 1),
        ("chat.sheet-sign-room", "themeEditing)')||page.style.transform)return", "themeEditing)')||pulledAside(page))return", 1),
        # ── переход между списком и чатом: сам код — team_ui/passage.js ──
        ("chat.passage", " let entrySlide\n function stopEntry(){\n   if(!entrySlide)return\n",
         PASSAGE + " let entrySlide\n function stopEntry(){\n   passage.clear()\n   if(!entrySlide)return\n", 1),
        ("chat.passage-enter", "   if(entering&&el.animate)slideIn(el,placeholder)\n   else reveal?.()\n",
         "   passage.soon()\n   if(entering&&passage.fits())passage.enter()\n   else if(entering&&el.animate)slideIn(el,placeholder)\n   else reveal?.()\n"
         "   uncover()\n", 1),
        # С карточки — и из чата в чат: новый приезжает на неё.
        ("chat.cover", "   const entering=animate&&next&&!id&&!reduced()&&!document.hidden\n",
         "   const isOver=animate&&next&&next!==id&&passage.keep(),entering=animate&&next&&(!id||isOver)&&!reduced()&&!document.hidden\n", 1),
        ("chat.cover-paper", "const reveal=animate&&next&&id&&next!==id?themes", "const reveal=animate&&next&&id&&next!==id&&!isOver?themes", 1),
        ("chat.search-aside", "       await groupProfile.release(true)\n       if(!destroyed&&id===r.id",
         "       if(!sheetOf($('.layout>.groupProfile'))?.leave(true))await groupProfile.release(true)\n       if(!destroyed&&id===r.id", 1),
        ("chat.cover-thread", "    async openThread(user,rid,mid){\n",
         "    async openThread(user,rid,mid,leave){\n      leave(!!rid&&id===rid&&hub.page()==='chats')\n", 1),
        ("chat.passage-leave", "   $('.entry')?.blur()\n   // A quick return may interrupt entry. Continue from the visible position.\n",
         "   if(passage.fits())return passage.leave()\n   $('.entry')?.blur()\n"
         "   // A quick return may interrupt entry. Continue from the visible position.\n", 1),
        ("chat.passage-wire", "   stopEntry,showList:finishBack,", "   passage,letGo,mayHold,scrub,stopEntry,showList:finishBack,", 1),
        # Строку списка можно нажать, пока чат ещё уезжает, а пока приезжает — нельзя.
        ("chat.passage-land", "   if(destroyed||busy||sending||leaving||!db)return\n   const r=room(),m=msg(k)\n",
         "   if(destroyed||busy||sending||!db||passage.bars(node)||leaving&&!(node?.closest('.inbox,.hubDock')&&passage.land()))return\n   const r=room(),m=msg(k)\n", 1),
        ("chat.passage-press", " bind(root,'pointerdown',()=>root.classList.add('pointerInput'))\n",
         " bind(root,'pointerdown',()=>root.classList.add('pointerInput'))\n"
         " bind(root,'pointerdown',passage.press);bind(root,'pointerup',passage.lift)\n", 1),
        ("chat.letters", " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n",
         LETTERS + " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n"
         "  if(!destroyed&&input&&room()&&!editing&&!sending&&(text||fileDraft)&&!fileDraft?.voice&&!fileDraft?.round)return post(input,text)\n", 1),
        # «Отправить», крестик ответа, микрофон, кнопки записей и «назад» не забирают фокус у поля: клавиатура остаётся на месте,
        # а с чатом уезжает вбок.
        ("chat.keep-keys", "   input.onblur=()=>presence.idle()\n",
         "   input.onblur=()=>presence.idle()\n"
         "   for(const part of $$('main>:is(header,footer,.feed)'))part.addEventListener('mousedown',e=>{if(e.target.closest('.send,.ref,.back,.mic,.play,.rate,.letters,.roundNote'))e.preventDefault()})\n", 1),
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
         "     if(m.letter?.state==='error')add('e'+m.id,unsentRow(m.letter))\n"
         "   })\n   if(!list.length)add('empty',older||empty('Сообщений пока нет','MessageCircle'))\n", 1),
        ("chat.lay-landing", "    stopLanding()\n    const awaiting=", "    const awaiting=", 1),
        ("chat.lay", "    oldFeed=html;feed.innerHTML=html\n", "    oldFeed=html;lay(feed,rows,force||locating||threadSearch.active(),arrival)\n", 1),
        ("chat.lay-rounds", "     if(old){\n       // Keep the same decoder",
         "     // Строка прежняя: всё уже привязано, а вынутое и вставленное назад видео встало бы.\n"
         "     if(old===key){if(playingRound===key)updateRound(key);roundObserver?roundObserver.observe(key):previewRound(key,true);continue}\n"
         "     if(old){\n       // Keep the same decoder", 1),
        ("chat.shot-choose", "fileDraft={file:f,voice,duration,round};", "gauge(f);fileDraft={file:f,voice,duration,round};", 1),
        ("chat.lay-photos", "      const f=msg(img.dataset.img)?.file;if(f)getUrl(f)", "      const f=sight(img.dataset.img)?.file;if(f)lendShot(img,f);if(f)getUrl(f)", 1),
        ("chat.still-round", "       }else video.muted=true\n", "       }else{video.muted=true;lendRound(key,video)}\n", 1),
        ("chat.still-first", "&&!host.isCallActive?.())await v.play()\n   }catch{} // Autoplay",
         "&&!host.isCallActive?.()){await v.play();shelveRound(f,v)}\n   }catch{} // Autoplay", 1),
        ("chat.lay-same-photo", "   img.src=url\n }\n function bubble(", "   if(img.getAttribute('src')!==url)img.src=url\n"
         "   if(!box){learnShot(look,url);shotSides(img)}\n   shelve(img,look)\n }\n function bubble(", 1),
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
        ("chat.letters-land", "   const confirmed=reconcileOutbox(state)\n",
         "   landed.clear()\n   const confirmed=reconcileOutbox(state)\n   settle(state,confirmed,seq)\n", 1),
        # Голосовое и кружок, пока едут, — готовые сообщения в ленте (letters.js, spoken).
        ("chat.voice-queue", " function queueRecording(file,seconds,round=false,origin){\n   if(!room()||destroyed)return\n   if(!file.size||",
         " // sketch — рисунок звука или последний кадр кружка. Файла ещё нет (его дописывает приложение) — сообщение стоит\n"
         " // в ленте и ждёт: item.ready(файл).\n"
         " function queueRecording(file,seconds,round=false,origin,sketch){\n   if(!room()||destroyed)return\n   if(file)if(!file.size||", 1),
        ("chat.voice-item", "      file,seconds,state:'waiting',url:round?URL.createObjectURL(file):null}\n",
         "      file,seconds,state:file?'waiting':'making',url:round&&file?URL.createObjectURL(file):null,\n"
         "      ts:Math.max(Date.now(),room().messages.at(-1)?.ts||0),ready:done=>recordReady(item,done)}\n"
         "   item.look=round?roundLook(item.key,file,seconds,sketch||origin?.image?.toDataURL('image/jpeg',.8)):voiceLook(item.key,file,seconds,sketch)\n", 1),
        ("chat.voice-feed", "   const feed=$('.feed'),anchor=feed.lastElementChild\n   const oldBottom=anchor?.getBoundingClientRect().bottom\n   reply=null;remember()",
         "   const feed=$('.feed')\n   reply=null;remember()", 1),
        ("chat.voice-arrive", """   updateOutbox();bottom()
   if(origin?.rect.width&&!document.hidden&&!reduced()&&feed.animate){
     launchRound(item,origin,feed,anchor,oldBottom)
   }else motion(item.el,[{translate:'0 24px',opacity:.25,scale:.94},{translate:'0 0',opacity:1,scale:1}],330,{easing:liftCurve})
   drainOutbox()
 }
""", """   sendOrigin=reduced()||document.hidden?null:Object.assign(origin||{},{voice:true,feed,scroll:feed.scrollTop})
   paint();sendOrigin=null;refreshList()
   bottom()
   drainOutbox()
   return item
 }
""", 1),
        ("chat.voice-row", "     if(item.rid!==id||item.actor!==me)continue\n     let row=item.el\n",
         "     if(item.rid!==id||item.actor!==me)continue\n     if(item.look){if(item.round)showFilm(item);continue}\n     let row=item.el\n", 1),
        ("chat.voice-live", "       const live=()=>!destroyed&&me===item.actor&&outbox.has(item.key)\n       item.state='sending';updateOutbox()\n",
         "       const live=()=>!destroyed&&me===item.actor&&outbox.has(item.key)&&item.state!=='discarding'\n       item.state='sending';showOutbox()\n", 1),
        ("chat.voice-progress", "service.upload(item.rid,item.file,!item.round,item.seconds,item.round)",
         "service.upload(item.rid,item.file,!item.round,item.seconds,item.round,item.push=part=>uploaded(item,part))", 1),
        ("chat.voice-state", "         item.state='error'\n       }\n       updateOutbox()\n", "         item.state='error';haptic('error')\n       }\n       showOutbox()\n", 1),
        ("chat.voice-landed", "       if(id===r.id&&item.el?.isConnected){\n         confirmed.set(accepted.id,item.round?$('video',item.el):null)\n",
         "       if(id===r.id){\n         voiceLanded(item,accepted.id)\n         confirmed.set(accepted.id,null)\n", 1),
        ("chat.round-still", "     `<video muted playsinline loop preload=\"metadata\" aria-hidden=\"true\"></video>\n",
         "     `<video muted playsinline loop preload=\"metadata\" aria-hidden=\"true\"></video>${m.file.shot?'<img class=\"roundStill\" alt=\"\" src=\"'+m.file.shot+'\">':''}\n", 1),
        ("chat.round-ring", "     transcriptButton(m,' roundLetters')+'</div>'\n", "     (m.letter?roundRing(m.letter):transcriptButton(m,' roundLetters'))+'</div>'\n", 1),
        # Строка осталась тем же узлом — и круг в ней тоже: переставь его на то же место, и ролик на миг встанет.
        ("chat.round-same", "       key.replaceWith(old);key=old\n", "       if(old!==key)key.replaceWith(old)\n       key=old\n", 1),
        ("chat.voice-wave", "   const bars=file.waveform\n", "   const bars=ownWaves.get(file.id)||file.waveform\n", 1),
        ("chat.voice-ring", "  const controls=btn('play:'+m.id,live?'Пауза':'Воспроизвести',voiceIcon(live),'play')+",
         "  const controls=(m.letter?ring(m.letter):btn('play:'+m.id,live?'Пауза':'Воспроизвести',voiceIcon(live),'play'))+", 1),
        ("chat.voice-still", "value=\"0\" data-seek=\"${m.id}\">", "value=\"0\" ${m.letter?'disabled':`data-seek=\"${m.id}\"`}>", 1),
        # Касание дорожки включает голосовое, как касание кнопки. Мышь по-прежнему ставит ползунок туда, куда нажали.
        ("chat.voice-rail", """  `<div class="rail"><div class="peaks" aria-hidden="true">""",
         """  `<div class="rail"${m.letter?'':` data-action="play:${m.id}"`}><div class="peaks" aria-hidden="true">""", 1),
        ("chat.voice-rail-mouse", "    const node=e.target.closest('[data-action]')\n    if(!node){\n      if(e.target===$('.overlay')",
         "    const node=e.target.dataset?.seek?null:e.target.closest('[data-action]')\n    if(!node){\n      if(e.target===$('.overlay')", 1),
        ("chat.voice-scrub", "   const part=a.currentTime/sec\n   const key=a.paused", "   const part=scrub.at??a.currentTime/sec\n   const key=a.paused", 1),
        ("chat.voice-scrub-time", "duration(Math.round(Math.max(0,sec-a.currentTime)))\n   const speed", "duration(Math.round(Math.max(0,sec*(1-part))))\n   const speed", 1),
        ("chat.voice-letters", "  transcriptButton(m)\n", "  (m.letter?'<span class=\"letters\" aria-hidden=\"true\">'+voiceTextIcon+icon('ChevronUp',20)+'</span>':transcriptButton(m))\n", 1),
        ("chat.voice-local", "&&row.classList.contains('self')&&\n      $('.words',row)?.textContent===origin.text)",
         "&&row.classList.contains('self')&&\n      (origin.voice||$('.words',row)?.textContent===origin.text))", 1),
        ("chat.voice-fly", "       if(node===local&&sendText(feed,node,bub,origin))continue\n",
         "       if(node===local&&(origin.voice?sendVoice(feed,node,origin,offset):sendText(feed,node,bub,origin)))continue\n", 1),
        ("chat.voice-rise", "],local?400:365,{easing:local?sendRise:riseCurve,id:'history-rise'})",
         "],origin?.voice?flyTime:local?400:365,{easing:origin?.voice?flyY:local?sendRise:riseCurve,id:'history-rise'})", 1),
        ("chat.rise-app", "   for(const node of feed.children){\n     const rect=node.getBoundingClientRect()\n     if(rect.bottom+Math.max(0,offset)<boundary.top",
         "   const led=liftFeed(feed,rows,oldIds,local,offset,origin)\n   if(led&&!prime)return\n"
         "   for(const node of feed.children){\n     const rect=node.getBoundingClientRect()\n     if(rect.bottom+Math.max(0,offset)<boundary.top", 1),
        # Поле складывается одним махом, а стекло, цитату и текст от прежних мест везёт приложение (letters.js, foldField).
        ("chat.fold-ref", "  const follow=gap()<48,start=space.offsetHeight\n", "  const follow=gap()<48,start=space.offsetHeight,fold=foldField(2,row)\n", 1),
        ("chat.fold-ref-end", "  const end=space.offsetHeight\n  if(start!==end){\n    const anim=",
         "  const end=space.offsetHeight,led=start!==end&&fold?.(follow)\n  if(start!==end&&!led){\n    const anim=", 1),
        ("chat.fold-ref-show", "  if(html)motion(row,[{opacity:.15,", "  if(html&&!led)motion(row,[{opacity:.15,", 1),
        ("chat.fold-text", "  const down=gap()<48\n  t.style.height='auto';", "  const down=gap()<48,fold=foldField(3)\n  t.style.height='auto';", 1),
        ("chat.fold-text-end", "  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){",
         "  if(fold?.(down))return\n  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){", 1),
        ("chat.rise-tint", "     if(prime&&node.dataset.mid)primeTint(node,boundary,rect)\n",
         "     if(prime&&node.dataset.mid)primeTint(node,boundary,rect)\n     if(led)continue\n", 1),
        ("chat.voice-stop", "   line.classList.remove('textArriving')\n   for(const a of moves)a.cancel()\n",
         "   line.classList.remove('textArriving','keyArriving','roundLanding')\n   copy?.remove()\n   for(const a of moves)a.cancel()\n", 1),
        ("chat.voice-stop-key", "   const {line,moves}=landing\n", "   const {line,moves,copy}=landing\n", 1),
        ("chat.voice-drop", "   case 'retryRecord':case 'dropRecord':{\n     const item=outbox.get(+k)\n"
         "     if(!item||item.actor!==me||item.rid!==id||item.state!=='error')return\n     if(a==='dropRecord'){\n",
         "   case 'retryRecord':case 'dropRecord':case 'stopRecord':{\n     const item=outbox.get(+k)\n"
         "     if(!item||item.actor!==me||item.rid!==id||(a==='stopRecord'?item.remote||item.state==='discarding':item.state!=='error'))return\n"
         "     if(a!=='retryRecord'){\n       haptic('rigid')\n", 1),
        ("chat.voice-drop-row", "       const row=item.el\n       if(row){\n         row.inert=true\n",
         "       const row=item.el||$('.feed [data-mid=\"v'+item.key+'\"]')\n       if(row){\n         row.inert=true\n", 1),
        ("chat.voice-dropped", "       if(outbox.has(item.key))forgetRecording(item)\n     }\n     else{item.state='waiting';drainOutbox()}\n",
         "       if(outbox.has(item.key))forgetRecording(item)\n       item.push?.stop?.()\n       showOutbox()\n     }\n"
         "     else{haptic('light');item.state='waiting';drainOutbox()}\n", 1),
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
        # Открыли меню сообщения — клавиатура в браузере уходит, и страница становится выше. Закрывать меню из-за этого нельзя:
        # оно закрывалось само, едва открывшись. Повернули телефон — можно.
        ("chat.menu-stays", "   if(lastW===width&&lastH===height)return\n   lastW=width;lastH=height\n",
         "   if(lastW===width&&lastH===height)return\n   const isTurned=lastW!==width\n   lastW=width;lastH=height\n", 1),
        ("chat.menu-turned", "   if(modal==='options')closeOverlay()\n })\n observer.observe(root)\n",
         "   if(modal==='options'&&isTurned)closeOverlay()\n })\n observer.observe(root)\n", 1),
        ("chat.view", "   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');refreshList();return}\n",
         "   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');passage.bare();refreshList();host.onView?.();return}\n", 1),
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
   if(target&&target.id!==id)passage.keep()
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

# Те, кто у нас работает, зовутся «Команда» — ни «сотрудник», ни «работник», ни «персонал» (владелец, 1 янв 2027).
# Идут после замен выше: «chat.role» оставляет запасную подпись пакета, меняет её эта.
WORDS = {
    "account": [
        ("account.team-code", "Код сотрудника · '+esc(code)+'</small>'", "Код в команде · '+esc(code)+'</small>'", 1),
        ("account.team-copy", "Скопировать код сотрудника · ", "Скопировать код · ", 1),
    ],
    "profile": [
        ("profile.team-code", "line('staffCode','Код сотрудника',code)", "line('staffCode','Код в команде',code)", 1),
        ("profile.team-label", "'aria-label','Профиль сотрудника'", "'aria-label','Профиль'", 1),
    ],
    "folders": [
        ("folders.team-find", 'placeholder="Чаты и сотрудники" aria-label="Поиск чатов и сотрудников"',
         'placeholder="Чаты и команда" aria-label="Поиск по чатам и команде"', 1),
        ("folders.team-head", "<h3>Сотрудники</h3>", "<h3>Команда</h3>", 1),
    ],
    "chat": [
        ("chat.team-role", "names[u?.role]||'Сотрудник'", "names[u?.role]||'В команде'", 1),
        ("chat.team-name", "{id:u,name:'Сотрудник'}", "{id:u,name:'Кто-то из команды'}", 1),
        ("chat.team-find", 'aria-label="Найти сотрудника"', 'aria-label="Поиск по команде"', 1),
        ("chat.team-all", "'Все сотрудники уже в группе'", "'Вся команда уже в группе'", 1),
    ],
}
for _file, _rows in WORDS.items():
    SWAPS[_file] = SWAPS.get(_file, []) + _rows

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
    body = "\n".join([part["before"], GLIDE] + [patch(n, _read(PKG / f"{n}.js")) for n in JS] + [part["after"]])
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
