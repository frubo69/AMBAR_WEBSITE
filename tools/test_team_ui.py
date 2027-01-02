# -*- coding: utf-8 -*-
"""Раздел «Контакты · Звонки · Чаты»: сборка, страницы, связь с сервером и сам модуль в работе (пакеты
ChatGPT «AMBAR Team Messenger», 30 дек 2026; «AMBAR Team Update», «AMBAR · Мессенджер · Правки
с 00:10» и «Правки с 01:58», 31 дек 2026), поверх них — наши куски team_ui/*.js.

Экраны рисует общий модуль vendor/ambar-team.js; страницы STAR, оператора и водителя дают ему
подпись, прежний телефон и его движок; версия для браузера (team_online/page.html) ставит те же
модули по ссылке. Сервер проверяет tools/test_team_api.py, сведение звука — tools/test_team_sound.py.
Здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы); модуль совпадает со сборкой и разбирается;
     ходит только на свои ручки, в памяти телефона держит лишь, чем пишет кнопка в каждом чате и
     какие реакции ставят чаще; эмодзи — только реакции и значок в имени папки; поясняющих строк
     пакета нет; правки, без которых раздел врёт или слушает лишнее, на месте; отклик стоит у
     каждого действия; имена модуля не закрывают собой браузерные.
  Б. Страницы по тексту. Одна версия модуля после телефона; слой — над листами и под вызовом, а
     свёрнутый звонок при открытом разделе — над ним; скрытый режим убирает раздел раньше игры; у
     отвязанного водителя стирается всё, что модуль и телефон кладут в память; приложение клиента
     раздела не знает. Версия для браузера: экран вызова поверх раздела, строка свёрнутого звонка
     не ложится на его шапку.
  В. Страницы в работе — их настоящие функции в node, раздел, телефон и движок подставные: «Связь»
     открывает раздел, а без него — прежний телефон; события уходят обоим; цифра на кнопке —
     пропущенные плюс непрочитанное, и скрытый режим её не теряет; вход по кнопке бота — сразу в чаты
     и один раз; смена оператора; водитель: смена закрыта — не звонит, больше не работает — игра,
     ещё не вышел — закрытый вход; страница под разделом стоит.
  Г. Связь с сервером — настоящая makeWire в node, сеть подставная: что просит, что помнит, когда
     повторяет сама, какими словами отказывает, что делает закрытый раздел; фото контакта и группы
     едет один раз, дальше — меткой; кружок уходит кружком.
  Д. Модуль в работе — настоящий код пакета и связки в node; страница, часы, микрофон, камера и звук
     подставные: ссылки в сообщениях, копирование, одна кнопка записи (касание, удержание, отмена,
     замок, пауза, проверка), уровень при записи и рисунок знака на ней, запись после обрезки;
     плеер сверху — что на полоске, что играет следом, дорожки листают пальцем; открытие и
     закрытие раздела; отклик — что бьёт, чем и как часто; что слышит приложение о виде экрана;
     чат по номеру из уведомления — откуда угодно и когда его уже нет; альбом, меню скрепки,
     запись без ожидания, просмотр фото, папки с середины строки; отправка без ожидания — текст и
     вложения встают в ленту сразу, уходят своими очередями и доезжают ровно один раз; большое фото
     уменьшается до отправки; лента меняется по строкам: что не изменилось, то не пересобирается, а
     реакция меняется в той же строке; назад из папок — ровно на шаг; чат во весь экран: сколько
     занимают шапка и поле, что при этом с прокруткой; место под снимок готово до него самого; скрепка
     в приложении на айфоне: что уходит шторке, что возвращается и чем становится выбранное;
     «Выбрать»: предел, отметки пальцем, поделиться, удалить у всех и у себя с «Отмена»; рассыпание —
     что снято, когда трогается пыль и что без видеокарты; пересылка — плашка над полем, несколько
     чатов, копии сменяются настоящими; голосовое — точка «не прослушано», волна, знак, что играет
     дальше; кружок — где его видно, маленький в углу, перемотка по кольцу; какие реакции под рукой;
     конец поля ввода и его рост; список под шапкой и поиск, который складывается.
  Е. Порчи. Поймана — только провалом пункта, а не тем, что прогон упал: порча оставляет код
     разбираемым, сорванный сценарий — не поимка.

Вид, движение, размеры и клавиатуру смотрели настоящими страницами на стенде; звук на слух и саму
пыль (её считает видеокарта) здесь не проверить.

    python3 tools/test_team_ui.py [--без-порч] [--порча=слово]
"""
import json, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

КОРЕНЬ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(КОРЕНЬ, "tools"))
import build_team_ui as B                                            # noqa: E402
import test_calls_ui as Т                                            # noqa: E402

ФАЙЛЫ = {"star": os.path.join("owner", "index.html"), "оператор": os.path.join("operator", "index.html"),
         "водитель": os.path.join("driver", "index.html"), "связка": os.path.join("team_ui", "adapter.js"),
         "модуль": os.path.join("vendor", "ambar-team.js"), "клиент": "index-6.html",
         "браузер": os.path.join("team_online", "page.html")}
СТРАНИЦЫ = ("star", "оператор", "водитель")
РУЧКИ = ["/api/team/action", "/api/team/file/", "/api/team/history", "/api/team/search", "/api/team/state", "/api/team/upload"]
НЕЛЬЗЯ = ("WebSocket", "sendBeacon", "EventSource", "importScripts", "eval(", "new Function", "document.write",
          "document.cookie", "console.log", "sessionStorage", "tel:", "tg://")
ЭМОДЗИ = re.compile("[\U0001f000-\U0001faff\u2600-\u27bf\u2b50]")
# Где эмодзи — содержание, а не украшение: весь набор реакций, его полки, мультик вокруг реакции, значок папки, двойное касание.
НАБОРЫ = (r"\nconst EMOJI=\{\n.*?\n\}\n", r"\n const FIRST_MOODS='[^'\n]*'", r"\n const POPULAR='[^'\n]*'", r"\n const FEELINGS=\[\n.*?\n \]\n",
          r"\n const MOVES=\{\n.*?\n \}\n", r"\nconst MOOD_CAST=\(\(\)=>\{\n.*?\n\}\)\(\)\n", r"\[what,tint\]=name\.startsWith\('kiss'\)\?\['💋'",
          r"MOOD_CAST\[emoji\]\|\|MOOD_CAST\['✨'\]", r"\n const emoji=\['[^\n]*'\]", r"\n   mood\(mid,'❤️'\)\n")
# Правка пакета, которой нет, — и вот что тогда выходит. Здесь то, что в node не исполнить (живёт внутри
# экрана чатов); остальные правки часть Д проверяет делом.
НУЖНО = {
    "плашка раскрылась — курсор встаёт за полем и без движения": "    if(anim)anim.finished.then(seatCaret,()=>{})\n    else requestAnimationFrame(seatCaret)\n",
    "удалил другой — снимок сделан и показан один раз, когда лента уже новая": "    const draw=()=>paint(false,false,confirmed)\n    messages(r).some(m=>!m.deleted&&lost.has(m.id))?letBack(draw):draw()\n    renderRef();syncUI()\n    if(remote)dissolve.play(remote)\n",
    "цифра на «Чатах» — та же, что на кнопке: с приглашениями": "hub.update(unread+db.invites.length)",
    "файл — до десяти мегабайт, как пропускает сервер; фото уменьшаем сами, ему можно быть тяжелее":
        "f.size>maxSize(f)*1024*1024){announce('Выберите непустой файл до '+maxSize(f)+' МБ')",
    "избранные и быстрый набор — только STAR": "favorite.hidden=!(isBoss(self.role)&&!user.aside&&",
    "планшету операторов не пишут: из контактов — сразу страница звонка":
        "if(!fromThread&&(hub.page()==='calls'||get(uid).device))return openCallProfile(uid,origin)",
    "знакомый только по журналу в контактах не стоит": "const people=users.filter(u=>!u.aside&&byName(u)&&(",
    "знакомый только по журналу в счёт «Все / В сети» не идёт": "const count=users.filter(u=>!u.aside&&(!i||u.online)).length",
    "под экраном вызова и в закрытом разделе — не прочитано": "document.hidden||host.isCovered?.()||leaving",
    "под экраном вызова и в закрытом разделе кружок в ленте не играет":
        "     if(isTold&&$('.still',note)||reduced()||document.hidden||host.isCovered?.()||rec?.active()||host.isCallActive?.())return v.pause()\n",
    "закрыли раздел — запись и звук выключены, кружки в ленте стоят":
        "   pause(){if(destroyed)return;if(rec?.active())rec.cancel();presence.idle();profile.pause();stopTrack()\n"
        "     for(const v of $$('.roundNote video'))v.pause()},\n",
    "открыли раздел снова — кружки на экране идут дальше":
        "   resume(){if(!destroyed)for(const key of $$('.roundNote[data-visible]'))previewRound(key,true)},\n",
    "отказ в доступе решает страница": "host.onDenied?.(error)",
    "ссылку в сообщении открывает телеграм, меню сообщения при этом не всплывает":
        "   if(link){e.preventDefault();openOut(link.href);return}\n",
    "ссылку в «Ссылках» профиля открывает телеграм":
        "if(ctrl.tagName==='A'&&allowExternal){e.preventDefault();pause();openOut(ctrl.href);return}",
    "сообщение копируется и там, где буфер телеграма закрыт": "     try{await copyOut(m.text||messageTranscript(m.file));announce('Текст скопирован')}catch{",
    "запись, собранная после обрезки, — тоже до десяти мегабайт": "   const isBig=file?.size>10*1024*1024\n   if(!file||isBig){",
    "обрезанный кружок — тем же потоком, что и записанный": "{audioBitsPerSecond:64000,videoBitsPerSecond:900000}",
    "«Разрешить микрофон» — своя строка с кнопкой": " micRow.innerHTML=btn('micAccess','Разрешить микрофон',",
    "«Разрешить микрофон» стоит на «Звонках» над журналом": "$('.hubRows',pane).append(micRow,callRows)}",
    "«Разрешить микрофон» видно, пока доступа нет, и не в поиске": "     micRow.hidden=!!search||!host.micNotice?.()\n",
    "в строке контакта — роль и район": "esc([role(u),u.district].filter(Boolean).join(' · '))",
    "страница звонка планшета открывается и из контактов": "||profile.active()||hub.page()!=='calls'&&!get(uid).device)return",
    "«Отправить», крестик ответа, микрофон, кнопки записей и «назад» не забирают фокус у поля: клавиатура на месте":
        "   for(const part of $$('main>:is(header,footer,.feed)'))part.addEventListener('mousedown',e=>{if(!e.target.matches('input')&&e.target.closest('.send,.ref,.back,.mic,.play,.media,.rail,.letters,.roundNote'))e.preventDefault()})\n",
    "меню сообщения забирает фокус у поля, только когда само раскрывается":
        "   afterSeen(()=>setTimeout(()=>{if(!destroyed&&menu===mine)$('.mmRow',scene).focus({preventScroll:true})},typing?80:0))\n",
    "пауза, скорость и крестик плеера — тоже": " bar.addEventListener('mousedown',e=>{if(e.target.closest('button:not(.pbInfo)'))e.preventDefault()})\n",
    "неотправленное стоит в ленте вместе с остальным, едущий альбом — один раз": "list=albumRows([...arrived(r,loaded),...waiting(r)])\n",
    "под неотправленным — «Повторить» и «Удалить», под пересланным вместе — один раз": "     if(m.letter?.state==='error'&&!m.more)add('e'+m.id,unsentRow(m.letter))\n",
    "у неотправленного нет меню сообщения": "${m.letter?'':ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}",
    "ответ сервера сверяется с неотправленным раньше, чем рисуется лента": "   const confirmed=reconcileOutbox(state)\n   settle(state,confirmed,seq)\n",
    "лента меняется по строкам, заново — только при открытии чата, поиске и переходе к сообщению":
        "    const fresh=force||locating||threadSearch.active(),stir=fresh||arrival?null:stirring(feed,rows)\n    oldFeed=html;lay(feed,rows,fresh,arrival)\n",
    "фото, которое ещё едет, берётся с телефона": "   if(f.local)return f.local\n   const which=id,scene=sceneGeneration\n",
    "то же фото второй раз не загружается": "   if(img.getAttribute('src')!==url)img.src=url\n",
    "кружок в прежней строке не начинается сначала": "     if(old&&old!==note){note.replaceWith(old);note=old}\n",
    "не ушло — красный знак у чата в списке": "<time>'+(m?.letter?.state==='error'?FAILED:tick(r,m))+esc(when)",
    "раздел убран — снимки неотправленного не держим": "   for(const item of unsent.values())forgetLetter(item)\n",
    "раздел убран — шторка приложения закрыта": "forgetLetter(item)\n   leaveTray()\n",
    "ушёл из чата — шторка приложения закрыта": "   if(sending||destroyed)return\n   leaveTray()\n",
    "скрепка в приложении открывает его шторку, без него — нашу": "   case 'plus':openTray()||openAttach();break\n",
    "выбранное в шторке приложения уходит сразу": "node.value='';parcel?sendPicked(files):choosePhotos(files)}",
    "сколько занимают шапка и поле, меряем тем же кадром": "  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){",
    "к сообщению — в середину видимого, а не под шапку":
        "     return feed.scrollTop+item.top-box.top-8-Math.max(0,Math.floor((free-item.height)/2))\n",
    "найденное видно, а не под шапкой": "     const box=openPart(s.feed)\n",
    "лента сменилась — строка у самой шапки стоит на месте": "edge=openPart(feed).top\n",
    "размер выбранного файла узнаём сразу": "gauge(f);fileDraft={file:f,voice,duration,round};",
    "место под снимок готово до него": "'media',shotFrame(f))",
    "снимок и ролик — в край пузыря, кружок — сам по себе": "   const shot=kind==='image'||kind==='video'&&!m.file.round\n",
    "без подписи время лежит на снимке, реакции его не сдвигают": "${shot?m.text?' snap':' snap over':''}",
    "чат сам не прокручивается: край снизу за него выступает": "--edge:0 0 0;overflow:clip}",
    "лента — от края до края экрана": "position:absolute;inset:0;grid-area:auto;--send-space:0px;",
    "где размытия нет, под шапкой темнее": "--pane-rim:var(--rim-night);--haze:none;--murk:rgb(var(--edge)/.55)}",
    "снимок без рамки: линия в точку": "padding:1px 10px 7px;border-radius:var(--a)",
    "подложка из-под готового снимка не выглядывает": "center/calc(100% - 2px) calc(100% - 2px) no-repeat}",
    "и под полем ввода, а не поверх": "#amt .roomAir>.dissolveLayer{z-index:0}",
    "удалённое на той стороне вернули — соседи расступаются, как у того, кто вернул": "   const lost=new Set(room()?messages(room()).filter(m=>m.deleted).map(m=>m.id):[])\n   db=state;me=db.me\n",
    "пока висит «Отмена», картинки удалённого остаются у нас": "    const ids=new Set([...heldFiles,...messages(r).map(m=>m.file?.id).filter(Boolean)])\n",
    "фото открывается в то же касание: второго нажатия ждать нечего": "    const perform=()=>route(a,k,z,node).catch(e=>{haptic('error');fail(e)})\n    perform()\n",
    "просмотр открыт, а снимков стало больше или меньше — он это видит": "   if(gallery.active())gallery.sync(shots())\n",
    "чат сменили — просмотра нет": "  dissolve.stop();gallery.reset()\n",
    "«назад» в просмотре закрывает его, а не чат": "   if(gallery.active()&&!tall){gallery.back();return true}\n",
    "пыль готова раньше, чем собеседник что-нибудь удалит": "   passage.soon();dissolve.soon()\n",
    "«Отмена» — не приход нового: ничего не поднимается снизу": "&&!modal&&!picking&&!leaving&&!isBack&&",
    "рассыпается снимок размером с экранный": "sheet:printOf(bub,box,sharp())",
    "строки, которых не было на экране, едут вместе с соседними": "  for(const [row,by] of dustShift(feed.querySelectorAll('.line[data-mid],.day'),tops)){\n",
    "запись — до десяти мегабайт": "   if(file)if(!file.size||file.size>10*1024*1024)return announce('Запись должна быть до 10 МБ')\n",
    "поднятый в меню пузырь — той же ширины, что в ленте, вместе с долями":
        "       Object.assign(bub.style,{left:left+'px',top:top+'px',width:box.width+'px',color,backgroundColor:tone,overflow})\n",
    "меню сообщения знает, где шапка и низ телеграма": "top:Math.max(8,parseFloat(pads.paddingTop)||0),bottom:parseFloat(pads.paddingBottom)||0",
    "палец над чатом ищем внутри раздела: снаружи его не видно": "const row=(SHADOW||document).elementFromPoint(",
    "приложение знает, какой чат открыт": "   refreshList();host.onView?.()\n   const input=$('.entry')\n",
    "приложение знает, что чата на экране нет": "el.innerHTML=teamPlaceholder(icon,'chats');passage.bare();refreshList();host.onView?.();return}\n",
    "в светлом чате читаются кнопки выбора и закреплённое": " :is(.batchHead,.batch,.pinJump .col){color:var(--tInk)}",
    "в светлом чате читается подпись темы": " .themeScope{color:#4d5568}",
    "светлая плашка — только над светлым чатом: над карточкой человека, группы и звонка она тёмная":
        " .undoNote,.layout.inside:not(:has(>.groupProfile),:has(~:is(.profileScreen,.callProfile)))>main[data-wallpaper$=",
    "вся светлая волна — только у чужого непрослушанного; у своего сразу видно, сколько проиграно":
        "#amt .peaks .waveOn,#amt .line:not(.self) .isFresh .peaks svg{opacity:1}",
    "время голосового и расшифровки стоит выше хвостика": "#amt#amt .bub:is(.voice,.told)>time{position:relative;float:none;",
    "голосовое ещё не ушло, галочки нет — время всё равно не заходит за хвостик": "#amt#amt .self .bub:is(.voice,.told)>time:not(:has(svg)){margin-right:0}",
    "приложение знает, какая вкладка": "   if(glide)glideSection(prev<i?1:-1)\n   host.onView?.()\n",
}
# Отклик: действие → строка модуля, где он стоит. Что из этого выходит на деле — часть Д; здесь то, что живёт внутри экранов.
ОТКЛИК = {
    "вкладка — selection": "   if(!lensUp(nav))haptic()\n   showTab(tab)\n",
    "«Все / В сети» — selection": "     onlineOnly=!!i\n     if(!lensUp(contactFilter))haptic()\n",
    "«Все / Пропущенные» — selection": "   missed=next\n   if(!lensUp(callFilter))haptic()\n",
    "папка — selection": "   rails.close();refreshList()\n   if(!lifted)haptic()\n",
    "вкладка группы — selection": "   if(!lensUp($('.gpTabs')))haptic()\n",
    "линзу подняли — light": "   target(d.index)\n   haptic('light')\n   follow()\n",
    "ответ жестом: порог — medium": "   feelEdge(d,d.delta,d.threshold,haptic,'medium')\n",
    "лист вниз: порог — light": "     translate(d.panel,0,d.delta*.82)\n     feelEdge(d,d.delta,72,haptic)\n",
    "«назад» с края чата: порог — light": "     feelEdge(d,d.delta,Math.min(106,d.width*.26),haptic)\n",
    "«назад» с края профиля: порог — light": "feelEdge(drag,drag.distance,Math.min(el.clientWidth*.24,104),haptic)}\n",
    "«назад» с края группы: порог — light": "       feelEdge(drag,drag.distance,Math.min(page.clientWidth*.24,104),haptic)}\n",
    "«назад» с края страницы звонка: порог — light": "     feelEdge(drag,dx,el.clientWidth*.3,haptic)\n",
    "меню скрепки тянут вниз: порог — light": "     feelEdge(drag,dy,52,haptic)\n",
    "строка чата во всю ширину: порог — medium, обратно — мягче": "     armed?haptic('medium'):haptic('soft',.5)\n",
    "строку отпустили за порогом — второй раз не бьёт": "     if(primary.matches('.swRead,.swArchive'))quietly(()=>primary.click())\n",
    "меню сообщения — medium": "   gestures.reset();menuId=mid;paletteOpen=false;modal='options';haptic('medium')\n",
    "меню папки — medium": "   haptic('medium')\n }\n function sheet(",
    "удержали строку чата — medium": "     setEditRooms(true)\n     inboxTools.toggle(rid,'medium')\n",
    "отметили чат — selection": "   haptic(feel);refreshList()\n",
    "папку подняли — medium": "     row.classList.add('held');haptic('medium')\n",
    "папка сменила место — selection": "     if(hit){move(b,hit);haptic()}\n",
    "скрепка — light": "   attachment={observer,plus,tray}\n   haptic('light')\n",
    "отправка — light": "   haptic('light');presence.idle()\n   endTrip(true)\n",
    "правка сообщения и запись из черновика — light": "  haptic('light')\n  presence.idle();sending=true;",
    "«Повторить» — light": "     if(a==='retryText'){haptic('light');item.state='waiting';",
    "неотправленное удалить — rigid": "     haptic('rigid');forgetLetter(item);paint();refreshList()\n",
    "сообщение не ушло — error": "         item.state='error';item.lost=!e.status;haptic('error')\n",
    "реакция поставлена — selection": "   if(on&&!cue.from)haptic()\n",
    "реакция из меню — selection, когда долетела": "   setTimeout(()=>{if(!destroyed)haptic()},300)\n",
    "реакция не поставилась — error": "     haptic('error');fail(error)\n",
    "расшифровка — selection": "    setTranscript(node,open,true);haptic()\n",
    "избранный и быстрый набор — light": "     update()\n     haptic('light')\n",
    "архив раскрыли — light": "rows.classList.add('hasArchive');haptic('light')\n",
    "архив свернули — light": "collapsedEmpty=!visible.length;hideArchive();haptic('light')\n",
    "корзина раскрылась в меню — light": "   haptic('light')\n   scene.className='msgMenu eraseMenu'",
    "другие вопросы — warning": "   haptic('warning')\n   ask({title,text,name:'confirm',",
    "палец перешёл на другую кнопку вопроса — selection": "     if(key&&key!==on)haptic()\n",
    "вопрос об удалении папки — warning": "   if(key==='remove'){haptic('warning');confirmRemoval();return}\n",
    "удалить — rigid": "   eraseIntent=null;haptic('rigid')\n",
    "папку удалить — rigid": "   if(key==='delete')haptic('rigid')\n",
    "действие с чатом: начало": "   busy=true;feelStart(op,extra,haptic);if($('.overlay>.ask'))closeOverlay()\n",
    "действие с чатом: итог": "    feelDone(op,haptic)\n",
    "папка сохранена — success": "   if(list.length>=base.length)haptic('success')\n",
    "папка отправлена — success": "haptic('success');close();openSent(sent.room);",
    "не отправлено — error": "  }catch(e){haptic('error');if(e.status===409&&draft){",
    "не вышло — error": "    const perform=()=>route(a,k,z,node).catch(e=>{haptic('error');fail(e)})\n",
    "сообщений больше двадцати — error": "   else{haptic('error');return announce('Можно выбрать до 20 сообщений')}\n",
    "протяжкой больше двадцати — error": "             if(!warned){haptic('error');announce('Можно выбрать до 20 сообщений')}\n",
    "чатов для пересылки больше десяти — error": "   else{haptic('error');return announce('Можно выбрать до 10 чатов')}\n",
    "переслано сразу в несколько чатов — success": "   haptic('success')\n",
    "чатов больше двухсот — error": "   else if(picked.size>=200){haptic('error');return announce(",
    "запись не вышла — error": "onReady:queueRecording,onError(text){haptic('error');announce(text)},",
    "фото не сохранилось — error": "if(session===life){FEEL('error');say(",
    "тема не сохранилась — error": "{haptic('error');note('Не удалось сохранить тему. Попробуйте ещё раз.')}",
    "папка не сохранилась — error": "     haptic('error')\n     if(hint){hint.hidden=false;hint.textContent=errorText(e)}\n",
    "окно папки: не сохранилось — error": "   haptic?.('error')\n   problem(e instanceof TypeError?",
    "имя занято — error": "     FEEL('error')\n     problem(err.status===409?",
    "профиль не сохранился — error": ".catch(err=>{haptic('error');if(page)hint(",
    "избранный не поставился — error": "     haptic('error')\n     const note=s.$('.cpNotice')\n",
}
# Именами браузера пользуется и пакет: имя модуля, совпавшее с таким, закрывает его собой (было с CSS — рвалась каждая отправка).
БРАУЗЕР = set("CSS URL File Blob Audio Image Option Event Node Element Text Range Selection Animation Notification Request Response Headers "
              "MediaStream MediaRecorder AudioContext OfflineAudioContext ResizeObserver IntersectionObserver MutationObserver DOMMatrixReadOnly "
              "AbortController DOMException Worker WebSocket Map Set Promise performance navigator document window location history screen fetch "
              "crypto indexedDB caches matchMedia getComputedStyle requestAnimationFrame cancelAnimationFrame setTimeout clearTimeout setInterval "
              "clearInterval queueMicrotask addEventListener removeEventListener structuredClone".split())
# Строки пакета, которых в приложениях нет: пояснения под формами и слова стенда.
ПОЯСНЕНИЯ = ("От 3 до 32 символов", "видны только вам", "видны всем участникам группы", "Личные переписки останутся у вас",
             "Код действует 7 дней", "Жалобу видят только модераторы", "локальном стенде", "по HTTPS", "20 МБ")
# Правила слоёв, общие для страниц приложений и версии для браузера.
ОТКРЫТ = "html.team-open #ambarCalls[data-mode=off],html.team-open #ambarCalls[data-mode=bar]"
ОКОШКО = "html.team-open #ambarCalls{--bar:calc(82px + max(10px,var(--safe-bottom)))}"
СТРОКА = "#ambarCalls[data-mode=bar]~#ambarTeam{--safe-top:max(44px,env(safe-area-inset-top,0px))}"
ВСЕГО = [0]


def ПАМЯТЬ(модуль):
    """Под какими именами раздел что-то держит в памяти телефона."""
    return sorted(set(re.findall(r"'(ambar_[a-z_]+)'", модуль)))


def читать(путь):
    with open(os.path.join(КОРЕНЬ, путь), encoding="utf-8") as f:
        return f.read()


def сверка(тихо=False):
    провалы = []

    def eq(имя, дали, ждём):
        ок = дали == ждём
        if not тихо:
            ВСЕГО[0] += 1
            print(("  ok  " if ок else "  FAIL") + f" {имя}" + ("" if ок else f": {дали!r} ≠ {ждём!r}"))
        if not ок:
            провалы.append(имя)
    return провалы, eq


# ── А. сборка ──────────────────────────────────────────────────────────
def сборка(eq, модуль):
    суммы = dict(reversed(s.split(None, 1)) for s in (B.SRC / "pkg.sha256").read_text(encoding="utf-8").splitlines() if s.strip())
    eq("А1 файлы пакета — как присланы", B.manifest(), {k.strip().lstrip("*"): v for k, v in суммы.items()})
    eq("А2 модуль совпадает со сборкой", модуль == B.build(), True)
    try:
        B.node_check(модуль)
        беда = ""
    except Exception as e:                                           # noqa: BLE001
        беда = str(e)[:300]
    eq("А3 модуль разбирается", беда, "")


def правила(eq, модуль):
    eq("А4 ходит только на свои ручки", sorted(set(re.findall(r"/api/[a-z]+/[a-z]+/?", модуль))), РУЧКИ)
    eq("А5 чужих адресов нет", sorted(set(re.findall(r"https?://[\w.-]*", модуль))), ["http://www.w3.org"])       # имя разметки SVG
    eq("А6 ничего лишнего: ни другой сети, ни памяти телефона, ни номеров", [w for w in НЕЛЬЗЯ if w in модуль], [])
    eq("А6а долгую отправку ведёт одна своя функция; в памяти телефона — только чем пишет кнопка в каждом чате и какие реакции ставят чаще",
       [модуль.count("new XMLHttpRequest"), ПАМЯТЬ(модуль), len(re.findall(r"localStorage\b(?!\.(?:get|set)Item\((?:place|HABIT)[,)])", модуль))],
       [1, ["ambar_team_moods", "ambar_team_round"], 0])
    код, мест = модуль[модуль.index("\nconst icons="):], []
    for набор in НАБОРЫ:
        код, n = re.subn(набор, "", код, flags=re.S)
        мест.append(n)
    eq("А7 эмодзи — только в наборах реакций, в мультике вокруг реакции и в имени папки",
       [мест, [s.strip()[:60] for s in код.split("\n") if ЭМОДЗИ.search(s)]], [[1] * len(НАБОРЫ), []])
    for имя, строка in НУЖНО.items():
        eq(f"А8 {имя}", модуль.count(строка), 1)
    eq("А9 поясняющих строк пакета и слов стенда нет", [w for w in ПОЯСНЕНИЯ if w in модуль], [])
    имена = re.findall(r"^(?:const|let|var|class|(?:async )?function\*?) (\w+)", модуль, re.M)
    eq("А10 имена модуля не закрывают собой браузерные", (len(имена) > 50, sorted(БРАУЗЕР & set(имена))), (True, []))
    for имя, строка in ОТКЛИК.items():
        eq(f"А11 отклик: {имя}", модуль.count(строка), 1)
    свои = [п for п in (модуль[модуль.rfind("}", 0, м.start()) + 1:модуль.index("}", м.end())].strip() for м in re.finditer(r"\.toBottom\b", модуль)) if "--pane:" in п and ":is(" not in п]
    eq("А12 стрелка вниз — то же стекло, что у остальных островков: своего оттенка у неё нет", свои, [])
    слой = lambda что: int((re.findall(re.escape(что) + r"\{[^}]*?z-index:(\d+)", модуль) or [0])[-1])
    eq("А13 маленький кружок — поверх всего: открытого фото, листа над ним и карточки человека", слой("#amt>.roundMini") > max(слой("#amt .pvStage"), слой("#amt .tallSheet.isOver"), слой("#amt .profileScreen")) > 0, True)


# ── Б. страницы ────────────────────────────────────────────────────────
JS_МОСТ = r"""
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), L = [];
const страница = мост => new Function('window', 'AmbarNative', D['код'] + ';return feel')(мост ? {AmbarNative: мост} : {}, мост);
const есть = страница({v: 1, send: (...a) => L.push(a)}); есть('rigid'); есть('soft', .5); let без = 'тихо'; try{ страница()('light'); }catch(e){ без = 'сбой'; }
console.log(JSON.stringify({'мост': [L, без]}));
"""


def страницы(eq, тексты):
    версии = set()
    for кто in СТРАНИЦЫ:
        t = тексты[кто]
        в = re.findall(r'<script src="/vendor/ambar-team\.js\?v=(\d+)"></script>', t)
        версии.add(tuple(в))
        eq(f"Б1 {кто}: модуль подключён один раз, после телефона",
           (len(в), 0 <= t.find('<script src="/vendor/ambar-calls-ui.js?v=') < t.find('<script src="/vendor/ambar-team.js?v=')), (1, True))
        eq(f"Б2 {кто}: раздел ставится в одном месте", t.count("AmbarTeamUI.mount("), 1)
        тело = Т._тело(t, "paintHide" if кто == "star" else "paintPanic")
        закрыл, игра = тело.find("try{ if(TEAM){ TEAM.destroy(); TEAM = null; } }catch(e){}"), max(тело.rfind(x) for x in ("hidPlay();", "pncSync();", "AmbarPlay.sync("))
        eq(f"Б3 {кто}: скрытый режим убирает раздел раньше, чем заводит игру", 0 <= закрыл < игра, True)
        eq(f"Б4 {кто}: «тап по шапке — наверх» раздел пропускает", t.count(",#ambarCalls,#ambarTeam,'"), 1)
    eq("Б5 версия модуля одна на трёх страницах", len(версии), 1)

    слой = lambda t, что: int((re.search(r"^" + re.escape(что) + r"\{[^}]*?z-index:(\d+)", t, re.M) or [0, "0"])[1])
    st, оп, вд = тексты["star"], тексты["оператор"], тексты["водитель"]
    вход, игра = "#ambarPlay", "html.hid-boot #ambarPlay"            # один слой: экран входа, а включили режим — игра
    eq("Б6 STAR: раздел над панелью вкладок и свёрнутым звонком, под вызовом и игрой",
       0 < слой(st, ".tabbar") < 150 < слой(st, "#ambarTeam") < слой(st, "#ambarCalls[data-mode=call]") <= слой(st, игра), True)
    eq("Б7 оператор: раздел над листами и свёрнутым звонком, под вызовом и скрытым режимом",
       0 < max(слой(оп, x) for x in (".ov", ".fd-ov", ".sup-ov")) < 150 < слой(оп, "#ambarTeam") < слой(оп, вход)
       < слой(оп, "#ambarCalls[data-mode=call]") < слой(оп, игра), True)
    eq("Б8 водитель: раздел над листами, под новым заказом, вызовом и скрытым режимом",
       0 < слой(вд, ".sheet") < 150 < слой(вд, "#ambarTeam") < слой(вд, ".inc")
       < слой(вд, "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]") < слой(вд, вход) < слой(вд, игра), True)
    eq("Б8а STAR: тень спрятанной шторки «Бутылка» на открытый раздел не ложится", st.count("\nhtml.team-open .scan-info:not(.on){box-shadow:none}\n"), 1)
    eq("Б9 оператор: открытый раздел — открытое окно для панели", '#ambarTeam[data-open="1"]' in Т._тело(оп, "_busy"), True)

    бывший = Т._тело(вд, "goneSet")
    стёрто = set(re.findall(r"'(ambar_[a-z_]+)'", "".join(re.findall(r"\[[^\]]*\]\.forEach\(k => localStorage\.removeItem\(k\)\)", бывший))))
    eq("Б10 отвязан — стёрто всё, что телефон и раздел держали в памяти", sorted({*Т.КЛЮЧИ, *ПАМЯТЬ(тексты["модуль"])} - стёрто), [])
    eq("Б11 и фон чатов", sorted(set(re.findall(r"indexedDB\.open\('([^']+)'", тексты["модуль"]))
                                  - set(re.findall(r"indexedDB\.deleteDatabase\('([^']+)'\)", бывший))), [])
    eq("Б12 чужого в памяти телеграма не трогаем", "localStorage.clear" in вд, False)
    eq("Б13 приложение клиента раздела не знает", [w for w in ("ambar-team", "AmbarTeamUI", "/api/team/") if w in тексты["клиент"]], [])
    for кто, вызов in (("star", "#ambarCalls[data-mode=call]"), ("оператор", "#ambarCalls[data-mode=call]"),
                       ("водитель", "#ambarCalls[data-mode=page],#ambarCalls[data-mode=call]")):
        t = тексты[кто]
        eq(f"Б14 {кто}: при открытом разделе свёрнутый звонок и его сообщения — над разделом, под экраном вызова",
           0 < слой(t, "#ambarTeam") < слой(t, ОТКРЫТ) < слой(t, вызов), True)

    # Версия для браузера: те же модули по ссылке. Порядка слоёв у неё не было — экран вызова вставал под раздел.
    бр = тексты["браузер"]
    места = [бр.find('<script src="/vendor/%s.js?v={{v}}"></script>' % имя) for имя in ("ambar-fail", "ambar-call", "ambar-calls-ui", "ambar-team")]
    eq("Б15 браузер: модуль подключён один раз — после картинки сбоя, движка и телефона",
       (бр.count("/vendor/ambar-team.js"), 0 <= места[0] and места == sorted(места)), (1, True))
    eq("Б16 браузер: экран вызова — поверх раздела: на звонок есть чем ответить",
       0 < слой(бр, "#ambarTeam") < слой(бр, "#ambarCalls[data-mode=call]"), True)
    eq("Б17 браузер: при открытом разделе свёрнутый звонок и его сообщения — над разделом, под экраном вызова",
       0 < слой(бр, "#ambarTeam") < слой(бр, ОТКРЫТ) < слой(бр, "#ambarCalls[data-mode=call]"), True)
    eq("Б18 браузер: окошко свёрнутого звонка — над панелью вкладок раздела, как в приложениях", (бр.count(ОКОШКО), st.count(ОКОШКО)), (1, 1))
    eq("Б19 браузер: строка свёрнутого звонка не ложится на шапку раздела — телефон стоит на странице раньше раздела",
       (бр.count(СТРОКА), бр.count("  mountCalls(); mountTeam();\n")), (1, 1))
    try:
        o, ошибка = _node(JS_МОСТ, {"код": Т._строка(бр, "const APP = ") + "\n" + Т._строка(бр, "const feel = ")})
    except ValueError as e:
        o, ошибка = None, str(e)
    eq("Б20 браузер: отклик уходит приложению видом и силой, без приложения — ничего и без ошибки", ошибка or o["мост"],
       [[["haptic", {"k": "rigid"}], ["haptic", {"k": "soft", "i": 0.5}]], "тихо"])
    eq("Б21 браузер: отклик один у звонков и раздела", len(re.findall(r"^ +haptic: +feel,$", бр, re.M)), 2)


# ── В. страницы в работе ───────────────────────────────────────────────
ОБЩЕЕ = (("строка", "let TEAM = null;"), ("функция", "teamUi"), ("строка", "let CALL_MISS = 0, TEAM_NEW = 0;"), ("функция", "callBadge"),
         ("функция", "callMark"), ("функция", "_hap"), ("строка", "const CALL_HAP = "), ("функция", "callsUi"), ("функция", "callInit"),
         ("функция", "callEvent"), ("функция", "callOpen"), ("строка", "let CALL = null;"), ("строка", "let CALLS = null;"),
         ("строка", "const CALL_SAYS = "))
ЗАМОК = (("функция", "caSync"), ("строка", "let CA_SCROLL = 0;"), ("функция", "caLock"))
КУСКИ = {
    "star": (*ОБЩЕЕ, *ЗАМОК, ("строка", "const _cq = id =>"), ("строка", "var HUB = {")),
    "оператор": (*ОБЩЕЕ, ("строка", "let _callAs = '';"), ("строка", "let _callWanted = false;"), ("строка", "let _teamWanted = false;"),
                 ("строка", "try{ _teamWanted = ")),
    "водитель": (*ОБЩЕЕ, *ЗАМОК, ("строка", "const cel = id =>"), ("строка", "let _callWanted = false;"), ("строка", "let _buzzT = null;"),
                 ("функция", "callBuzz"), ("функция", "callShift"), ("строка", "let _teamWanted = false;"), ("строка", "try{ _teamWanted = "),
                 ("строка", "const errCode = "), ("строка", "const isEarly = "), ("строка", "const isLockOut = "), ("строка", "const isGone = ")),
}
# Откуда страница открывает чаты, когда её подняла кнопка бота.
ВХОД = {"star": r"^try\{\n  if\(new URLSearchParams\(location\.search\)\.get\('team'\) === '1'\)\n.*\n\}catch\(e\)\{\}$",
        "оператор": None, "водитель": r"^  try\{ if\(_teamWanted\)\{.*\}catch\(e\)\{\}$"}

JS = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const РЯД = [['ready', {}], ['team', {unread: 2, ring: true}], ['roster', {}], ['recent', {}], ['ring', {}], ['ended', {}]];

function мир(нач){
  нач = нач || {};
  const LOG = [], ОКНО = {};
  const cls = () => { const s = new Set(); return {
    add(x){ s.add(x); }, remove(x){ s.delete(x); },
    toggle(x, on){ if(on === undefined) on = !s.has(x); if(on) s.add(x); else s.delete(x); return on; },
    contains: x => s.has(x), list: () => [...s].sort()}; };
  const эл = {};
  for(const id of ['callBtn', 'callLbl', 'callBtnBadge', 'hdrCall', 'hdrCallN', 'hdrCallDot'])
    эл[id] = {id, textContent: '', style: {}, classList: cls()};
  const body = {classList: cls(), style: {}}, scroller = {scrollTop: 0}, слой = {is: 'off'};
  const document = {getElementById: id => эл[id] || null, body, scrollingElement: scroller};
  let опции = null, открыт = false, поставлен = 0;
  const раздел = {
    open(где){ LOG.push(['раздел.open', где === undefined ? null : где]); открыт = true; опции.hooks.cover?.(true); },
    close(){ открыт = false; опции.hooks.cover?.(false); },
    event(t, d){ LOG.push(['раздел', t, d]); if(t === 'team') опции.hooks.badge(d.unread); },
    state(s){ LOG.push(['раздел.state', s.pick]); }, reset(){ LOG.push(['раздел.reset']); опции.hooks.badge(0); },
    destroy(){ LOG.push(['раздел.destroy']); открыт = false; }, isOpen: () => открыт};
  const телефон = {event(t, d){ LOG.push(['телефон', t, d]); }, open(){ LOG.push(['телефон.open']); }, close(){}, state(){},
                   reset(){ LOG.push(['телефон.reset']); }, mode: () => слой.is};
  let хукиТелефона = null;
  class AmbarCall { constructor(o){ this.o = o; } connect(){ LOG.push(['связь', this.o.as || '']); } close(){ LOG.push(['связь.close', this.o.as || '']); } }
  const ctx = {
    document, URLSearchParams, encodeURIComponent, console: {warn(...a){ LOG.push(['warn', a.map(String).join(' ')]); }, log(){}},
    tg: {initData: 'ПОДПИСЬ', initDataUnsafe: {}, HapticFeedback: {selectionChanged(){ LOG.push(['отдача', 'sel']); },
      notificationOccurred(x){ LOG.push(['отдача', x]); }, impactOccurred(x){ LOG.push(['отдача', x]); }}},
    Telegram: {WebApp: {initData: 'ПОДПИСЬ'}}, location: {search: нач.search || ''}, navigator: {vibrate(){ return true; }},
    setInterval: () => 1, clearInterval(){}, setTimeout(f){ f(); return 1; },
    addEventListener(t, f){ (ОКНО[t] = ОКНО[t] || []).push(f); },
    toast(t){ LOG.push(['toast', t]); }, _toast(t){ LOG.push(['toast', t]); },
    AmbarCall, AmbarCallsUI: {mount(o){ хукиТелефона = o.hooks; return телефон; }},
    AmbarTeamUI: нач.безРаздела ? undefined : {mount(o){ поставлен++; опции = o; LOG.push(['раздел.mount']); return раздел; }},
    opApi: {AMBAR_API: 'API оператора'}, drvApi: {AMBAR_API: 'API водителя'}, ownerApi: {AMBAR_API: 'API STAR'},
    _meName: () => 'Старший', $: id => document.getElementById(id), curOp: 'curOp' in нач ? нач.curOp : 'Олеся',
    SH: 'SH' in нач ? нач.SH : {opened: true, closed: false}, _ac: null, PANIC: false, HIDE: false, GONE: false,
    goneSet(){ LOG.push(['goneSet']); }, lockOut(e){ LOG.push(['lockOut', e.payload.error]); },
  };
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  vm.runInContext(D.куски + '\n;globalThis.__в = () => ({CALL, CALLS, TEAM, CALL_MISS, TEAM_NEW}); globalThis.__нет = () => { TEAM.destroy(); TEAM = null; };', ctx);
  return {ctx, LOG, ОКНО, эл, body, scroller, слой, раздел, взять: () => ctx.__в(), опции: () => опции, поставлен: () => поставлен,
          телефон: () => хукиТелефона, спрятать(on){ ctx[D.кто === 'star' ? 'HIDE' : 'PANIC'] = on; if(on) ctx.__нет(); },
          войти(){ vm.runInContext(D.вход, ctx); }, что: виды => LOG.filter(x => виды.includes(x[0]))};
}
const число = m => D.кто === 'оператор' ? [m.эл.callLbl.textContent, m.эл.callBtn.classList.contains('has-missed')]
  : [m.эл[D.кто === 'star' ? 'callBtnBadge' : 'hdrCallN'].textContent, m.эл[D.кто === 'star' ? 'callBtnBadge' : 'hdrCallN'].style.display];

let m = мир(); m.ctx.callOpen(); m.ctx.callOpen({tab: 'chats'}); m.ctx.callOpen({chat: 'c1'});
out['«Связь» открывает раздел, там, где просили'] = m.что(['раздел.open', 'телефон.open', 'toast']);
out['раздел на странице один'] = m.поставлен();
out['адрес и подпись'] = [m.опции().api(), m.опции().headers()];
out['телефон и движок — страницы'] = [m.опции().engine() === m.взять().CALL && !!m.взять().CALL, m.опции().calls() === m.взять().CALLS && !!m.взять().CALLS];
m = мир({безРаздела: true}); m.ctx.callOpen(); m.ctx.callEvent('ready', {}); m.ctx.callBadge(2);
out['раздел не загрузился — открывается прежний телефон'] = [m.что(['раздел.open', 'телефон.open', 'toast']), число(m)];

m = мир(); m.ctx.callInit(); for(const [t, d] of РЯД) m.ctx.callEvent(t, d);
{ const т = m.что(['телефон']), р = m.что(['раздел']);
  out['события — и телефону, и разделу, по одному и по порядку'] = [т.map(x => x[1]), р.map(x => x[1]), р.every((x, i) => x[2] === РЯД[i][1])]; }

m = мир(); m.ctx.callInit(); m.ctx.callOpen(); { const шаг = [];
  m.ctx.callBadge(3); шаг.push(число(m)); m.опции().hooks.badge(4); шаг.push(число(m)); m.ctx.callBadge(0); шаг.push(число(m));
  m.опции().hooks.badge(12); шаг.push(число(m)); m.опции().hooks.badge(0); шаг.push(число(m));
  out['цифра — пропущенные плюс непрочитанное'] = шаг; }

m = мир(); m.ctx.callInit(); m.ctx.callEvent('team', {unread: 5}); { const до = число(m);
  m.спрятать(true); const ставили = m.поставлен();
  m.ctx.callEvent('ring', {}); m.ctx.callEvent('team', {unread: 6}); m.ctx.callEvent('ended', {});
  const под = [m.взять().TEAM === null, m.поставлен() - ставили];
  m.спрятать(false); const после = число(m); m.ctx.callOpen({tab: 'chats'});
  out['скрытый режим: раздела нет, а число не теряется'] = [до, под, после, m.что(['раздел.open']).length, m.что(['warn'])]; }

{ m = мир(); m.ctx.callOpen(); const h = m.опции().hooks, отд = k => { const n = m.LOG.length; h.haptic(k); return m.LOG.slice(n).map(x => x[1]).join('+'); };
  out['отдача'] = Object.fromEntries(['selection', 'light', 'medium', 'heavy', 'soft', 'rigid', 'success', 'warning', 'error', 'неизвестная'].map(k => [k, отд(k)])); }

if(D.кто !== 'оператор'){
  m = мир(); m.ctx.callInit(); m.scroller.scrollTop = 240; const шаг = [], вид = () => [m.body.classList.contains('ca-lock'), m.scroller.scrollTop];
  m.ctx.callOpen(); m.scroller.scrollTop = 0; шаг.push([...вид(), m.body.style.top]);
  m.слой.is = 'call'; m.телефон().cover('call'); шаг.push(вид());
  m.раздел.close(); шаг.push(вид());                       // раздел закрыли, а разговор ещё на экране
  m.слой.is = 'off'; m.телефон().cover('off'); шаг.push(вид());
  out['страница под разделом стоит и возвращается на место'] = шаг;
}else{
  out['страница под разделом стоит и возвращается на место'] = 'cover' in (m = мир(), m.ctx.callOpen(), m.опции().hooks);
}

{ const r = {};
  for(const [имя, search] of [['с кнопки бота', '?team=1'], ['обычный вход', '']]){
    m = мир({search, curOp: ''}); m.ctx.callInit();
    const рано = m.что(['раздел.open']).length;
    if(D.кто === 'оператор'){ m.ctx.curOp = 'Олеся'; m.ctx.callInit(); m.ctx.curOp = 'Жанна'; m.ctx.callInit(); }
    else if(D.кто === 'водитель'){ m.войти(); m.войти(); }
    else { m.войти(); (m.ОКНО.load || []).forEach(f => f()); }
    r[имя] = [рано, m.что(['раздел.open'])];
  }
  if(D.кто === 'star'){ m = мир({search: '?team=1'}); m.войти(); m.ctx.HIDE = true; m.ОКНО.load.forEach(f => f()); r['под скрытым режимом'] = m.что(['раздел.open', 'телефон.open', 'toast']).length; }
  out['вход с кнопки бота'] = r; }

if(D.кто === 'оператор'){
  m = мир({curOp: ''}); m.ctx.callInit();
  const ключ = () => m.опции().headers()['X-Team-As'];
  const рано = [m.опции().pick, ключ(), m.что(['связь'])];
  m.ctx.curOp = 'Олеся'; m.ctx.callInit(); const одна = [(m.что(['раздел.state']).slice(-1)[0] || [])[1], ключ(), m.что(['раздел.reset']).length];
  m.ctx.callEvent('team', {unread: 4});
  m.ctx.curOp = 'Жанна'; m.ctx.callInit();
  out['смена оператора'] = [рано, одна, [ключ(), m.что(['раздел.reset']).length, число(m)[0], m.что(['связь', 'связь.close'])]];
}
if(D.кто === 'водитель'){
  const можно = SH => { const m = мир({SH}); m.ctx.callOpen(); return m.опции().hooks.mayCall(); };
  out['звонить — только при открытой смене'] = [можно({opened: true, closed: false}), можно({opened: false, closed: false}), можно({opened: true, closed: true}), можно(null)];
  const отказ = (код, payload) => { const m = мир(); m.ctx.callOpen(); const r = m.опции().hooks.denied(код, payload && Object.assign(Error('x'), {payload}));
    return [r, m.что(['goneSet', 'lockOut'])]; };
  out['сервер не пустил'] = {
    'отвязан': отказ('gone', {error: 'gone'}), 'уехал': отказ('away', {error: 'away', since: '2026-12-01'}), 'ещё не вышел': отказ('away', {error: 'away', since: ''}),
    'закрыт геозамком': отказ('geo_locked', {error: 'geo_locked'}), 'прочее': отказ('forbidden', {error: 'Доступ закрыт', code: 'forbidden'}), 'ответа не разобрать': отказ('', null)};
}
console.log(JSON.stringify(out));
"""


class Пусто(dict):
    """Чего прогон не дал — пусто: порча проваливает пункт, а не обрывает проверку."""
    def __missing__(self, k):
        return None


def _node(js, вход):
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, "t.js")
        with open(f, "w", encoding="utf-8") as h:
            h.write(js)
        try:
            r = subprocess.run(["node", f], input=json.dumps(вход), capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired:
            return None, "не кончился за минуту"
    if r.returncode or not r.stdout.strip():
        return None, r.stderr[-700:] or "кончился молча"
    try:
        return Пусто(json.loads(r.stdout.strip().splitlines()[-1])), ""
    except ValueError:
        return None, "ответ не разобрать: " + r.stdout[-300:]


def исполнить(кто, src):
    try:
        части = [Т._строка(src, имя) if вид == "строка" else Т._функция(src, имя) for вид, имя in КУСКИ[кто]]
        вход = ""
        if ВХОД[кто]:
            ms = re.findall(ВХОД[кто], src, re.M)
            if len(ms) != 1:
                raise ValueError(f"вход с кнопки бота встречается {len(ms)} раз")
            вход = ms[0]
    except ValueError as e:
        return None, f"куски страницы не найдены: {e}"
    return _node(JS, {"кто": кто, "куски": "\n".join(части), "вход": вход})


def связка(eq, кто, o):
    п = f"В {кто}: "
    СВЯЗЬ = lambda n, пропущен=False: [f"Связь · {n}" if n else "Связь", пропущен] if кто == "оператор" else ["9+" if n > 9 else str(n), "flex" if n else "none"]
    eq(п + "«Связь» открывает раздел, там, где просили", o["«Связь» открывает раздел, там, где просили"],
       [["раздел.open", None], ["раздел.open", {"tab": "chats"}], ["раздел.open", {"chat": "c1"}]])
    eq(п + "раздел на странице один", o["раздел на странице один"], 1)
    подпись = {"Authorization": "tma ПОДПИСЬ"}
    if кто == "оператор":
        подпись["X-Team-As"] = "%D0%9E%D0%BB%D0%B5%D1%81%D1%8F"
    eq(п + "адрес и подпись — свои", o["адрес и подпись"], [Т.API[кто], подпись])
    eq(п + "телефон и движок — те, что на странице", o["телефон и движок — страницы"], [True, True])
    eq(п + "раздел не загрузился — открывается прежний телефон, пропущенные считаются",
       o["раздел не загрузился — открывается прежний телефон"], [[["телефон.open"]], СВЯЗЬ(2, True)])
    ряд = ["ready", "team", "roster", "recent", "ring", "ended"]
    eq(п + "события — и телефону, и разделу, по одному и по порядку", o["события — и телефону, и разделу, по одному и по порядку"], [ряд, ряд, True])
    eq(п + "цифра — пропущенные плюс непрочитанное", o["цифра — пропущенные плюс непрочитанное"],
       [СВЯЗЬ(3, True), СВЯЗЬ(7, True), СВЯЗЬ(4), СВЯЗЬ(12), СВЯЗЬ(0)])
    eq(п + "скрытый режим: раздела нет и сам не встаёт, а число дождалось", o["скрытый режим: раздела нет, а число не теряется"],
       [СВЯЗЬ(5), [True, 0], СВЯЗЬ(6), 1, []])
    eq(п + "отклик: девять видов — своими словами телеграма, незнакомый — лёгким", o["отдача"],
       {"selection": "sel", "неизвестная": "light", **{к: к for к in ("light", "medium", "heavy", "soft", "rigid", "success", "warning", "error")}})
    eq(п + ("страница под разделом стоит и возвращается на место" if кто != "оператор" else "страница не прокручивается, держать её незачем"),
       o["страница под разделом стоит и возвращается на место"],
       [[True, 0, "-240px"], [True, 0], [True, 0], [False, 240]] if кто != "оператор" else False)
    ждём = {"с кнопки бота": [0, [["раздел.open", {"tab": "chats"}]]], "обычный вход": [0, []]}
    if кто == "star":
        ждём["под скрытым режимом"] = 0
    eq(п + "кнопка бота открывает чаты, один раз" + (" и только когда оператор выбран" if кто == "оператор" else ""), o["вход с кнопки бота"], ждём)
    if кто == "оператор":
        eq(п + "не выбран — раздел знает; сменился — прежний уходит вместе с числом", o["смена оператора"],
           [[True, "", []], [False, "%D0%9E%D0%BB%D0%B5%D1%81%D1%8F", 0],
            ["%D0%96%D0%B0%D0%BD%D0%BD%D0%B0", 1, "Связь", [["связь", "Олеся"], ["связь.close", "Олеся"], ["связь", "Жанна"]]]])
    if кто == "водитель":
        eq(п + "звонить — только при открытой смене; о смене ещё не знаем — можно", o["звонить — только при открытой смене"], [True, False, False, True])
        eq(п + "отвязан и уехал — игра; ещё не вышел и геозамок — закрытый вход; прочее решает раздел", o["сервер не пустил"],
           {"отвязан": [True, [["goneSet"]]], "уехал": [True, [["goneSet"]]], "ещё не вышел": [True, [["lockOut", "away"]]],
            "закрыт геозамком": [True, [["lockOut", "geo_locked"]]], "прочее": [False, []], "ответа не разобрать": [False, []]})


# ── Г. связь с сервером ────────────────────────────────────────────────
JS_СЕТЬ = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {};
const ответ = (тело, status = 200) => ({ok: status < 400, status, json: async () => { if(тело === undefined) throw Error('не json'); return JSON.parse(JSON.stringify(тело)); },
  blob: async () => тело});
const обрыв = () => Object.assign(Error('нет сети'), {name: 'TypeError'});
function провод(очередь, нач = {}){
  const LOG = [], ПАУЗЫ = [], ЖДУТ = [];
  const ctx = {AbortController, DOMException, console,
    setTimeout: (f, ms) => { if(ms >= 16000){ ЖДУТ.push(ms); return 0; } ПАУЗЫ.push(ms); setImmediate(f); return 1; }, clearTimeout(){},
    fetch: async (url, o) => { LOG.push({url, ...o, body: typeof o.body === 'string' ? JSON.parse(o.body) : o.body});
      let r = очередь.length ? очередь.shift() : ответ({error: 'лишний запрос'}, 500); if(typeof r === 'function') r = await r(o); if(r instanceof Error) throw r; return r; }};
  if(нач.XHR) Object.assign(ctx, {XMLHttpRequest: нач.XHR, Response});
  vm.createContext(ctx); vm.runInContext(D.провод + '\n;globalThis.__m = makeWire;', ctx);
  const w = ctx.__m({api: () => 'https://сервер', headers: () => ({Authorization: 'tma ПОДПИСЬ'}), awake: нач.awake || (() => true), dress: u => u});
  return {w, s: w.service, LOG, ПАУЗЫ, ЖДУТ};
}
const снимок = (tag, rooms) => ({me: 'я', users: [{id: 'я'}], invites: [], tag, rooms});
const полный = (id, v, ...ids) => ({id, v, messages: ids.map(id => ({id})), pins: []});
const беда = async p => { try{ await p; return null; }catch(e){ return [e.status || 0, e.name === 'AbortError' ? e.name : e.code ?? e.name, e.message, e.payload === undefined ? 'нет' : e.payload]; } };
const ids = r => r && r.rooms.map(x => [x.id, x.messages.map(m => m.id)]);

// Сорвалась одна часть — её пункты пусты и провалены, остальные идут своим чередом.
const ЧАСТИ = [];
const часть = f => ЧАСТИ.push(f);
{
  часть(async () => { const {w, s, LOG} = провод([ответ(снимок('т1', [полный('a', '1', 7)])), ответ({same: true}), ответ(снимок('т2', [{id: 'a', v: '1'}, полный('b', '4', 8)])),
      ответ(снимок('т3', [{id: 'a', v: '1'}, {id: 'b', v: '4'}])), ответ(снимок('т4', [{id: 'b', v: '4'}])), ответ(снимок('т5', [{id: 'b', v: '4'}, {id: 'c', v: '1'}])),
      ответ(снимок('т6', [полный('b', '4', 8), полный('c', '1', 9)])), ответ({same: true})]);
    const первый = await s.state(), второй = await s.state(), третий = await s.state(), было = ids(третий);
    третий.rooms[0].messages.push({id: 99});                      // страница дописывает к своей копии
    const четвёртый = await s.state(); await s.state(); const шестой = await s.state(); await s.state();
    out['первый запрос'] = [LOG[0].url, LOG[0].method, LOG[0].headers.Authorization, LOG[0].headers['Content-Type'], LOG[0].cache, LOG[0].body, 'tag' in первый];
    out['дальше — только изменившееся'] = [LOG[1].body, второй, было, LOG[2].body.tag];
    out['память не портится'] = ids(четвёртый);
    out['ушедший чат забыт'] = LOG[5].body.have;
    out['незнакомый чат без сообщений — просим всё'] = [LOG[6].body, ids(шестой), LOG[7].body.have]; });

  часть(async () => { const {s, LOG, ПАУЗЫ} = провод([обрыв, ответ(undefined, 503), ответ(снимок('т', [])), обрыв]);
    await s.state(); const n = LOG.length, паузы = ПАУЗЫ.slice();
    out['первый сорвался — повторяет сама, дальше — нет'] = [n, паузы, await беда(s.state()), LOG.length, ПАУЗЫ.length]; });
  часть(async () => { const {s, LOG} = провод([ответ({error: 'gone'}, 403)]);
    out['отказ в доступе не повторяет'] = [await беда(s.state()), LOG.length]; });
  часть(async () => { out['слова отказа'] = {};
  for(const [имя, тело, код] of [['словами сервера', {error: 'Слишком часто. Повторите через минуту', code: ''}, 429], ['кодом', {error: 'away', since: '2026-12-01'}, 403],
      ['код отдельно', {error: 'Выберите оператора', code: 'no_person'}, 403], ['подпись устарела', undefined, 401], ['сервер упал', undefined, 502]])
    out['слова отказа'][имя] = await беда(провод([ответ(тело, код)]).s.act({op: 'x'})); });

  часть(async () => { let дай; const долгий = new Promise(r => дай = r);
    const {w, s} = провод([() => долгий, ответ(снимок('новый', [полный('b', '1', 2)]))]);
    const первый = s.state(), второй = s.state(); await второй; дай(ответ(снимок('старый', [полный('a', '1', 1)]))); await первый;
    out['опоздавший ответ не затирает новый'] = ids(w.last()); });

  часть(async () => { let открыт = true; const {s, LOG} = провод([ответ(снимок('т', [])), ответ({}), ответ({})], {awake: () => открыт});
    await s.state(); открыт = false;
    const r = [await s.state(), await s.act({op: 'presence', online: true, session: 's'}), LOG.length];
    await s.act({op: 'presence', online: false, session: 's'});
    out['закрытый раздел молчит, но говорит, что ушёл'] = [r, LOG.length, LOG[1].body, LOG[1].keepalive];
    await s.act({op: 'send', room: 'a', text: 'т', attachment: {name: 'x'}}); out['лишнего на сервер не шлёт'] = LOG[2].body; });

  часть(async () => { const {s, LOG} = провод([ответ({messages: [{id: 1}]}), ответ({hits: [], next: null})]);
    const h = await s.history('a', 50); await s.searchMessages('ёлка', 9, true);
    out['история и поиск'] = [h, LOG[0].url, LOG[0].body, LOG[1].url, LOG[1].body]; });

  часть(async () => { const МБ = 1024 * 1024, {s, LOG} = провод([обрыв, ...'12345'.split('').map(() => ответ({size: 20 * МБ}))]);
    const сбой = await беда(s.blob({id: 'ф1'}));
    await s.blob({id: 'ф1'}); await s.blob({id: 'ф1'}); const раз = LOG.length;
    await s.blob({id: 'ф2'}); await s.blob({id: 'ф3'}); await new Promise(r => setImmediate(r)); await s.blob({id: 'ф3'}); const три = LOG.length; await s.blob({id: 'ф1'});
    out['файл — один раз, пока помещается в память'] = [сбой[2], раз, три, LOG.length, LOG[1].url, LOG[1].method, (await беда(s.blob(null)))[2]]; });

  часть(async () => { const {s, LOG, ЖДУТ} = провод([ответ({id: 'f'}), ответ({id: 'f'}), ответ({id: 'f'})]), файл = {name: 'сх/ема\u202e.png', type: 'image/png', w: 1200, h: 800};
    await s.upload('a', файл, false); await s.upload('a', {name: 'я'.repeat(300) + '.webm', type: ''}, true, 3.5);
    await s.upload('a', {name: 'round.webm', type: 'video/webm'}, false, 7.4, true);
    const h = i => JSON.parse(decodeURIComponent(LOG[i].headers['X-Team-File']));
    out['загрузка'] = [LOG[0].url, LOG[0].method, LOG[0].body === файл, LOG[0].headers['Content-Type'], LOG[0].headers.Authorization, h(0), h(1).name.length, h(1).name.slice(-5), h(1).voice, h(1).duration];
    out['кружок'] = [h(2), ['round', 'w', 'h'].some(k => k in h(1)), ЖДУТ.slice()]; });

  // Запись: сколько ушло, видно на кольце, крестик обрывает.
  часть(async () => { const ЗАПРОСЫ = [], тик = () => new Promise(r => setImmediate(r)), файл = {name: 'voice.m4a', type: 'audio/mp4'};
    class XHR { constructor(){ this.h = {}; this.upload = {onprogress(){}}; ЗАПРОСЫ.push(this); } open(m, u){ this.куда = [m, u]; } setRequestHeader(k, v){ this.h[k] = v; } send(b){ this.тело = b; } abort(){ this.оборван = true; this.onabort(); }
      ответ(status, t){ this.status = status; this.responseText = t; this.onload(); } }
    const {s, LOG} = провод([], {XHR}), ход = [], шлю = (push = x => { ход.push(x); }) => { const p = s.upload('a', файл, true, 2, false, push); return [p, push]; };
    const [первая] = шлю(); await тик(); const x = ЗАПРОСЫ[0]; x.upload.onprogress({lengthComputable: true, loaded: 1, total: 4}); x.upload.onprogress({lengthComputable: false}); x.ответ(200, '{"id":"ф"}'); const принято = await первая;
    const [вторая, push] = шлю(), итог = беда(вторая); await тик(); push.stop(); await тик(); const оборван = ЗАПРОСЫ[1].оборван === true; if(!оборван) ЗАПРОСЫ[1].onerror(); const отменена = await итог;
    const [третья] = шлю(), отказ = беда(третья); await тик(); ЗАПРОСЫ[2].ответ(413, '{"error":"Запись слишком большая"}'); const [четвёртая] = шлю(), сеть = беда(четвёртая); await тик(); ЗАПРОСЫ[3].onerror();
    out['запись по сети'] = [x.куда, x.тело === файл, x.h.Authorization, ход, принято, LOG.length, [оборван, отменена[1]], (await отказ).slice(0, 3), (await сеть)[1]]; });

  // Фото контакта и группы: первый раз — картинкой, дальше сервер называет его меткой «#…».
  часть(async () => { const Ф = 'data:image/jpeg;base64,', люди = (...ещё) => [{id: 'я'}, {id: 'u', contact: {first: 'Тёма', picture: '#м2'}}, ...ещё];
    const {s, LOG} = провод([
      ответ({...снимок('т1', [{...полный('g', '1', 1), picture: '#м1'}, полный('d', '1', 2)]), users: люди({id: 'k', contact: {first: 'Без фото', picture: ''}}), pictures: {'м1': Ф + '1', 'м2': Ф + '2'}}),
      ответ({...снимок('т2', [{id: 'g', v: '1', picture: '#м1'}, {id: 'd', v: '1'}]), users: люди()}),
      ответ({...снимок('т3', [{id: 'g', v: '1', picture: ''}, {id: 'd', v: '1'}]), users: люди()}),
      ответ({same: true})]);
    const вид = r => r && [r.rooms.map(x => 'picture' in x ? x.picture : null), r.users.map(u => u.contact ? u.contact.picture : null), 'pictures' in r];
    const метки = i => LOG[i] ? (LOG[i].body.pics || ['не названы']).slice().sort() : null;
    const первый = вид(await s.state()), второй = вид(await s.state()), третий = вид(await s.state()); await s.state();
    out['фото'] = [первый, метки(1), второй, метки(2), третий, метки(3)]; });

  часть(async () => { let сигнал; const {w, s, LOG} = провод([o => { сигнал = o.signal; return new Promise((_, no) => o.signal.addEventListener('abort', () => no(new DOMException('x', 'AbortError')))); }]);
    const висит = беда(s.state()); await new Promise(r => setImmediate(r)); s.dispose();
    const r = [(await Promise.race([висит, new Promise(f => setTimeout(() => f([0, 'всё ещё ждёт']), 60))]))[1], сигнал.aborted, w.last(), (await беда(s.act({op: 'x'})))[1], LOG.length];
    out['раздел убран — запросы оборваны, новых нет'] = r; });
}
(async () => {
  for(const f of ЧАСТИ) try{ await f(); }catch(e){ console.error(e.stack); }
  console.log(JSON.stringify(out));
})();
"""


def сеть(eq, src):
    try:
        куски = [Т._строка(src, "const REOPEN="), Т._функция(src, "makeWire")]
    except ValueError as e:
        eq("Г0 связь нашлась в связке", str(e), "")
        return False
    o, ошибка = _node(JS_СЕТЬ, {"провод": "\n".join(куски)})
    if ошибка:
        eq("Г0 связь исполнилась", ошибка, "")
        return False
    СБОЙ, ЗАНОВО = "Сервер не ответил. Повторите попытку", "Закройте приложение и откройте заново"
    eq("Г1 первый запрос: своя подпись, без кэша, чатов ещё нет", o["первый запрос"],
       ["https://сервер/api/team/state", "POST", "tma ПОДПИСЬ", "application/json", "no-store", {"have": {}, "open": True, "pics": []}, False])
    eq("Г2 дальше говорит, что у неё уже есть, и получает только изменившееся", o["дальше — только изменившееся"],
       [{"have": {"a": "1"}, "open": True, "pics": [], "tag": "т1"}, None, [["a", [7]], ["b", [8]]], "т1"])
    eq("Г3 своя копия сообщений от правок на экране не портится", o["память не портится"], [["a", [7]], ["b", [8]]])
    eq("Г4 чат, которого больше нет, забыт", o["ушедший чат забыт"], {"b": "4"})
    eq("Г5 незнакомый чат без сообщений — просит всё заново", o["незнакомый чат без сообщений — просим всё"],
       [{"have": {}, "open": True, "pics": []}, [["b", [8]], ["c", [9]]], {"b": "4", "c": "1"}])
    eq("Г6 первый раз сорвалось — повторяет сама дважды; потом решает экран", o["первый сорвался — повторяет сама, дальше — нет"],
       [3, [1600, 3200], [0, "TypeError", "нет сети", "нет"], 4, 2])
    eq("Г7 отказ в доступе не повторяет и отдаёт странице целиком", o["отказ в доступе не повторяет"], [[403, "gone", "Доступ закрыт", {"error": "gone"}], 1])
    eq("Г8 слова отказа — понятные, код — отдельно", o["слова отказа"], {
        "словами сервера": [429, "", "Слишком часто. Повторите через минуту", {"error": "Слишком часто. Повторите через минуту", "code": ""}],
        "кодом": [403, "away", "Доступ закрыт", {"error": "away", "since": "2026-12-01"}],
        "код отдельно": [403, "no_person", "Выберите оператора", {"error": "Выберите оператора", "code": "no_person"}],
        "подпись устарела": [401, "", ЗАНОВО, None], "сервер упал": [502, "", СБОЙ, None]})
    eq("Г9 опоздавший ответ не затирает новый", o["опоздавший ответ не затирает новый"], [["b", [2]]])
    eq("Г10 закрытый раздел молчит, но говорит, что ушёл", o["закрытый раздел молчит, но говорит, что ушёл"],
       [[None, {}, 1], 2, {"op": "presence", "online": False, "session": "s"}, True])
    eq("Г11 лишнего на сервер не шлёт", o["лишнего на сервер не шлёт"], {"op": "send", "room": "a", "text": "т"})
    eq("Г12 история и поиск — своими ручками", o["история и поиск"],
       [[{"id": 1}], "https://сервер/api/team/history", {"room": "a", "before": 50}, "https://сервер/api/team/search",
        {"query": "ёлка", "before": 9, "archivedOnly": True}])
    eq("Г13 файл едет один раз, пока помещается в память; сбой не запоминается", o["файл — один раз, пока помещается в память"],
       ["нет сети", 2, 4, 5, "https://сервер/api/team/file/%D1%841", "GET", "Файл недоступен"])
    eq("Г14 загрузка: байты — телом, имя без путей и обмана, конец имени цел; размер снимка едет вместе с ним", o["загрузка"],
       ["https://сервер/api/team/upload", "POST", True, "application/octet-stream", "tma ПОДПИСЬ",
        {"room": "a", "name": "сх_ема_.png", "mime": "image/png", "duration": 0, "voice": False, "w": 1200, "h": 800}, 120, ".webm", True, 3.5])
    eq("Г15 раздел убран — запросы оборваны, новых нет", o["раздел убран — запросы оборваны, новых нет"], ["AbortError", True, None, "AbortError", 1])
    eq("Г16 кружок уходит кружком, голосовое — без этого признака; на большой файл ждём две с половиной минуты", o["кружок"],
       [{"room": "a", "name": "round.webm", "mime": "video/webm", "duration": 7.4, "voice": False, "round": True}, False, [150000] * 3])
    eq("Г17 запись уходит с ходом загрузки; крестик обрывает её; отказ сервера — его словами, обрыв связи — как обрыв", o["запись по сети"],
       [["POST", "https://сервер/api/team/upload"], True, "tma ПОДПИСЬ", [0.25], {"id": "ф"}, 0, [True, "AbortError"], [413, "", "Запись слишком большая"], "TypeError"])
    Ф, ф = "data:image/jpeg;base64,", o["фото"] or [None] * 6
    eq("Г17 фото контакта и группы приезжает один раз: дальше страница достаёт его из памяти по метке и говорит серверу, что у неё есть",
       ф[:3], [[[Ф + "1", None], [None, Ф + "2", ""], False], ["м1", "м2"], [[Ф + "1", None], [None, Ф + "2"], False]])
    eq("Г18 фото сняли — оно ушло с экрана, метка забыта и серверу больше не называется", ф[3:], [["м1", "м2"], [["", None], [None, Ф + "2"], False], ["м2"]])
    return True


# ── Д. модуль в работе ─────────────────────────────────────────────────
JS_МОДУЛЬ = r"""
const vm = require('vm');
const D = JSON.parse(require('fs').readFileSync(0, 'utf8')), out = {}, БЕДЫ = [];
process.on('unhandledRejection', e => { БЕДЫ.push('обещание: ' + (e && e.message || e)); });
process.on('uncaughtException', e => { БЕДЫ.push('сбой: ' + (e && e.message || e)); });
// Порча обязана оставить код разбираемым: что не разбирается — не поимка, а сорванный прогон.
for(const [имя, код] of Object.entries(D)){
  try{ new vm.Script(код); }
  catch(e){ console.log(JSON.stringify({__разбор: имя + ': ' + e.message})); process.exit(0); }
}
const миг = () => new Promise(r => setImmediate(r));
const набор = () => { const s = new Set(); return {add(...a){ a.forEach(x => s.add(x)); }, remove(...a){ a.forEach(x => s.delete(x)); },
  toggle(x, on){ if(on === undefined) on = !s.has(x); if(on) s.add(x); else s.delete(x); return on; }, contains: x => s.has(x)}; };

// Узел страницы: что у него спросили — то и есть; потомок по одному и тому же запросу — один и тот же.
function узел(имя){
  const дети = new Map(), слуш = {}, attrs = {};
  const e = {имя, hidden: false, disabled: false, inert: false, isConnected: true, textContent: '', value: '', title: '', className: '', html: '',
    dataset: {}, classList: набор(), clientWidth: 200, childElementCount: 0, children: [], videoWidth: 480, videoHeight: 480,
    paused: true, readyState: 4, захватов: 0, убран: false, список: {},
    style: {props: {}, setProperty(k, v){ this.props[k] = String(v); }, removeProperty(k){ delete this.props[k]; }},
    setAttribute(k, v){ attrs[k] = String(v); }, getAttribute: k => k in attrs ? attrs[k] : null, hasAttribute: k => k in attrs,
    removeAttribute(k){ delete attrs[k]; },
    querySelector(s){ if(!дети.has(s)) дети.set(s, узел(s)); return дети.get(s); },
    querySelectorAll: s => e.список[s] || [],
    addEventListener(t, f, o){ (слуш[t] = слуш[t] || []).push(f);
      if(o && o.signal) o.signal.addEventListener('abort', () => { слуш[t] = (слуш[t] || []).filter(x => x !== f); }); },
    removeEventListener(t, f){ слуш[t] = (слуш[t] || []).filter(x => x !== f); },
    шлю(t, ev){ const x = {type: t, target: e, preventDefault(){}, stopPropagation(){}, ...ev}; for(const f of [...(слуш[t] || [])]) f(x); },
    append(){}, prepend(){}, remove(){ e.убран = true; }, replaceChildren(){}, replaceWith(){}, insertAdjacentHTML(){}, contains: () => false, getAnimations: () => [],
    closest: () => null, matches: () => false, focus(){}, blur(){}, select(){}, setSelectionRange(){}, click(){ e.onclick && e.onclick({detail: 0}); },
    animate: () => ({cancel(){}, finished: Promise.resolve(), effect: {getComputedTiming: () => ({progress: null})}}),
    getBoundingClientRect: () => ({left: 0, top: 0, right: 100, bottom: 40, width: 100, height: 40}),
    setPointerCapture(){ e.захватов++; }, play(){ e.paused = false; return Promise.resolve(); }, pause(){ e.paused = true; }, load(){},
    get innerHTML(){ return e.html; }, set innerHTML(v){ e.html = String(v); }, shadowRoot: null, attachShadow(){ return e.shadowRoot = узел('тень'); },
    get firstElementChild(){ return e.querySelector(':первый'); }, get firstChild(){ return e.querySelector(':первый'); }};
  return e;
}

// Часы подставные: время идёт, только когда его двигают.
function мир(){
  let сейчас = 1000, номер = 0;
  const ждут = new Map(), LOG = [];
  const завести = (f, ms, повтор) => { ждут.set(++номер, {f, когда: сейчас + (ms || 0), ms: ms || 0, повтор}); LOG.push(['таймер', ms || 0]); return номер; };
  const снять = id => { ждут.delete(id); };
  async function идти(ms){
    const до = сейчас + ms;
    for(;;){
      let ближний = null;
      for(const [id, t] of ждут) if(t.когда <= до && (!ближний || t.когда < ближний[1].когда)) ближний = [id, t];
      if(!ближний) break;
      const [id, t] = ближний;
      сейчас = t.когда;
      if(t.повтор) t.когда += Math.max(1, t.ms); else ждут.delete(id);
      t.f();
      if(!t.повтор) await миг();
    }
    сейчас = до; await миг();
  }
  const документ = {hidden: false, createElement: tag => узел(tag), addEventListener(){}, removeEventListener(){}, execCommand: () => false,
    activeElement: null, body: узел('body'), documentElement: узел('html')};
  const ctx = {document: документ, navigator: {}, console, URL, Blob, File, AbortController, DOMException, btoa,
    performance: {now: () => сейчас}, setTimeout: (f, ms) => завести(f, ms, false), clearTimeout: снять,
    setInterval: (f, ms) => завести(f, ms, true), clearInterval: снять, matchMedia: () => ({matches: true}), queueMicrotask,
    requestAnimationFrame: () => 0, cancelAnimationFrame(){}, getComputedStyle: () => ({}),
    addEventListener(){}, removeEventListener(){}, open(...a){ LOG.push(['окно', ...a]); }, innerHeight: 800, innerWidth: 400,
    ResizeObserver: class { observe(){} unobserve(){} disconnect(){} }, whenSeen: a => a, outbox: new Map()};
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  return {ctx, LOG, идти, документ};
}
// Чего в сценарии отправки нет: ничего не пересылают, лента стоит внизу, движений не просили.
const ТИХО = () => ({haul: null, gap: () => 0, reduced: () => true, host: {}, localRemovals: new Set(), messages: r => r.messages, settleMoods(){}});
const взять = (m, код, имена) => { vm.runInContext(код + '\n;globalThis.__взять = {' + имена.map(n => n + ':' + n).join(',') + '};', m.ctx); return m.ctx.__взять; };
const ЧАСТИ = [];
const часть = (имя, f) => ЧАСТИ.push([имя, f]);

// ── ссылки ───────────────────────────────────────────────────────────────
const esc = s => String(s).replace(/[<>"'&]/g, k => ({'<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;', '&': '&amp;'}[k]));
часть('ссылки в тексте', async () => {
  const {messageText, messageLinks} = взять(мир(), D.ссылки, ['messageText', 'messageLinks']);
  const якоря = t => [...messageText(t, esc).matchAll(/<a class="messageLink cursor-interaction" href="([^"]*)" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">([^<]*)<\/a>/g)].map(x => [x[1], x[2]]);
  out['ссылка'] = якоря('Смотри https://example.org/a?b=1&c=2, и ещё HTTP://example.org/x.');
  out['текст вокруг'] = messageText('<b>жирно</b> http://example.org "x"', esc);
  out['не ссылки'] = ['javascript:alert(1)', 'ftp://example.org/a', 'tg://resolve?domain=x', 'https://user:pass@example.org/', 'словоhttps://example.org', 'http://']
    .filter(t => messageText(t, esc).includes('<a '));
  out['без выхода наружу'] = messageText('https://example.org', esc, false);
  out['ссылки сообщения'] = messageLinks({text: 'a https://example.org/1 b', caption: 'https://example.org/1', file: {caption: 'http://example.org/2'}}).map(u => u.href);
});
часть('переход по ссылке', async () => {
  const открыть = тг => { const m = мир(), звали = [];
    if(тг) m.ctx.Telegram = {WebApp: {openLink: тг === 'сбой' ? () => { throw Error('x'); } : u => звали.push(u)}};
    взять(m, D.связка, ['openOut']).openOut('https://example.org/a');
    return [звали, m.LOG.filter(x => x[0] === 'окно').map(x => x.slice(1))]; };
  out['переход'] = {'в телеграме': открыть('есть'), 'в браузере': открыть(''), 'телеграм отказал': открыть('сбой')};
});

// ── копирование ──────────────────────────────────────────────────────────
часть('копирование', async () => {
  const проба = async (буфер, поле, значение = 'текст') => {
    const m = мир(), в_буфере = [], сказано = [], готово = [], поля = [], статусы = [];
    if(буфер !== 'нет') m.ctx.navigator.clipboard = {writeText: async t => { if(буфер === 'закрыт') throw Error('x'); в_буфере.push(t); }};
    m.документ.createElement = tag => { const e = узел(tag); if(tag === 'textarea') поля.push(e); if(tag === 'span') статусы.push(e); return e; };
    m.документ.execCommand = k => { if(k === 'copy' && поле){ в_буфере.push(поля.at(-1).value); return true; } return false; };
    const {wireClipboard} = взять(m, D.связка + '\n' + D.буфер, ['wireClipboard']);
    const root = узел('root'); root.contains = () => true;
    const copyText = wireClipboard({root, signal: new AbortController().signal, allowExternal: true, announce: t => сказано.push(t)});
    const кнопка = узел('кнопка'), знак = кнопка.querySelector('.copyGlyph'), статус = () => (статусы.at(-1) || {});
    await copyText(кнопка, значение, t => сказано.push(t), () => готово.push(1));
    const сразу = [знак.classList.contains('copied'), статус().textContent || ''];
    await m.идти(1100); const секунду = знак.classList.contains('copied');
    await m.идти(200);
    return {в_буфере, сказано, сразу, секунду, потом: [знак.classList.contains('copied'), статус().убран === true, готово.length], поля: поля.map(p => p.убран)};
  };
  out['копирование'] = {'буфер открыт': await проба('есть', false), 'буфер закрыт': await проба('закрыт', true), 'буфера нет': await проба('нет', true),
    'не вышло': await проба('закрыт', false), 'нечего': await проба('есть', false, '')};
});

// ── кружок снимают в браузере: «Другая камера» и вспышка ──
часть('кнопки камеры', async () => { const r = {};
  const стол = ({камер = 2, телефон = true}) => { const m = мир(), c = m.ctx, ходы = []; c.ходы = ходы; const круг = () => { const e = узел('круг'); e.querySelector('.penHaze').getContext = () => ({drawImage(){}, fillRect(){}}); return e; };
    c.matchMedia = q => ({matches: q.includes('coarse') && телефон, addEventListener(){}}); c.navigator.mediaDevices = {enumerateDevices: async () => [...Array(камер).fill({kind: 'videoinput'}), {kind: 'audioinput'}]}; c.getComputedStyle = () => ({paddingTop: '0px'}); c.document.createElement = tag => tag === 'div' ? {firstElementChild: круг()} : {getContext: () => ({drawImage(){}})};
    const {penDisc, penKey} = взять(m, D.запись + ";penGo=(el,что,к)=>{if(el.кнопка&&что==='opacity')ходы.push(el.кнопка+' '+к)};", ['penDisc', 'penKey']);
    const снять = сзади => { const кнопка = имя => Object.assign(узел(имя), {кнопка: имя}), [a, b] = [кнопка('камера'), кнопка('вспышка')], eye = {film: {}, canvas: {}, isFront: true, hasLight: true, light(){}, async flip(){ eye.isFront = !eye.isFront; eye.hasLight = eye.isFront || !!сзади; }};
      const disc = penDisc(Object.assign(узел('чат'), {append(){}}), {eye, feel(){}, onPlay(){}, flip: penKey(a), light: penKey(b)}); return {disc, повернуть: () => a.onclick(), ход: () => ходы.splice(0)}; };
    return снять; };
  for(const [имя, как] of [['телефон', {}], ['компьютер', {камер: 1, телефон: false}], ['телефон с одной камерой', {камер: 1}]]){ const снять = стол(как), шаги = []; for(let i = 0; i < 2; i++){ const s = снять(); s.disc.appear(); шаги.push(s.ход()); await s.disc.see(); шаги.push(s.ход()); } r[имя] = шаги; }
  { const s = стол({})(false); s.disc.appear(); await s.disc.see(); s.ход(); await s.повернуть(); const сзади = s.ход(); await s.повернуть(); r['сзади без фонарика'] = [сзади, s.ход()]; }
  out['кнопки камеры'] = r; });

// ── запись в браузере: одна кнопка (team_ui/pen.js) ──────────────────────
// Круг, волну, замок и полосу проверки смотрят снимками. Здесь вместо них доска: помнит, что ей сказали, и отдаёт, что выбрал палец.
const ПОДМЕНА = `;penStage=доска;penEye=()=>({canvas:{},open:async поток=>поток,close(){}});penPictures=async()=>{};
  penSound=файл=>голос('звук '+файл.name);penReel=куски=>голос('ролик '+куски.length);`;
function запись(нач = {}){
  const m = мир(), LOG = m.LOG, c = m.ctx, button = узел('кнопка'), compose = узел('поле'), host = узел('строка'), сцены = [], голоса = [], собрано = [];
  button.setAttribute('aria-label', 'Записать голосовое'); host.parentElement = compose;
  c.requestAnimationFrame = f => c.setTimeout(() => f(c.performance.now()), 16); c.cancelAnimationFrame = id => c.clearTimeout(id);
  const дорожка = вид => ({kind: вид, стоп: 0, stop(){ this.стоп++; }}), потоки = [], писари = [];
  let пустить = null;
  if(!нач.безУстройств){
    c.navigator.mediaDevices = {getUserMedia(x){ LOG.push(['доступ', x]);
      if(нач.отказ) return Promise.reject(Object.assign(Error('x'), {name: 'NotAllowedError'}));
      const д = [дорожка('audio'), ...(x.video ? [дорожка('video')] : [])], поток = {д, getTracks: () => д};
      потоки.push(поток); return нач.долго ? new Promise(r => { пустить = () => r(поток); }) : Promise.resolve(поток); }};
    c.MediaRecorder = class { constructor(input, settings){ this.settings = settings; this.mimeType = settings.mimeType || ''; this.state = 'inactive'; писари.push(this); }
      static isTypeSupported(x){ return x === 'audio/webm;codecs=opus' || x === 'video/webm;codecs=vp8,opus'; }
      start(){ this.state = 'recording'; }
      stop(){ this.state = 'inactive'; if(!нач.молчит) queueMicrotask(() => { this.ondataavailable({data: new Blob(['x'.repeat(4000)], {type: this.mimeType})}); this.onstop(); }); } };
  }
  if(нач.доступ) c.navigator.permissions = {query: async ({name}) => ({state: нач.доступ[name] || 'granted'})};
  // Микрофон даёт ровный звук заданной силы: что из него выйдет на экране, решает код записи.
  const сила = нач.сила || {v: .1};
  c.AudioContext = class { createAnalyser(){ return {fftSize: 0, getFloatTimeDomainData(w){ w.fill(сила.v); }}; } createMediaStreamSource(){ return {connect(){}}; } resume(){ return Promise.resolve(); } close(){ return Promise.resolve(); } };
  c.exportRecording = async (куски, {video} = {}) => { собрано.push(куски.map(x => [круг2(x.start), круг2(x.end)])); return new File(['wav'], video ? 'round.webm' : 'voice.wav', {type: video ? 'video/webm' : 'audio/wav'}); };
  c.голос = имя => { const г = {имя, time: 0, isPlaying: false, isOver: false, play(){ г.isPlaying = true; }, pause(){ г.isPlaying = false; }, close(){ г.закрыт = true; г.isPlaying = false; }}; голоса.push(г); return г; };
  c.доска = ({take, on}) => { const был = [], пиши = x => был.push(x), s = {take, on, был, время: 0, уровни: [], spot: null, cut: {isWhole: true, part: [0, 0], show: (сек, идёт) => { s.полоса = [круг2(сек), идёт]; }}, disc: {films: {}, see(){ пиши('камера видна'); }, show(){ пиши('ролик'); }, hush(x){ пиши('тихо ' + x); }},
      appear(){ пиши('появилась'); }, tick(t, сек, уровень){ s.время = сек; s.уровни.push(круг2(уровень)); }, follow(slip){ s.увёл = slip.left; }, lock(){ пиши('замок'); }, still(){ пиши('пауза'); s.cut.part = [0, take.seconds]; }, resume(){ пиши('дальше'); }, origin: () => 'круг', leave(как){ пиши('ушла: ' + как); return false; }}; сцены.push(s); return s; };
  const {wireRecorder} = взять(m, D.запись + ПОДМЕНА, ['wireRecorder']);
  const ушло = [], ошибки = [], отклик = [], режимы = [];
  const rec = wireRecorder({button, host, onReady: (файл, сек, круг, откуда, волна) => { const i = {сек, круг, откуда, волна, пришло: файл ? 'сразу' : 'ждём', ready(f){ i.пришло = f && [f.name, f.type]; }}; ушло.push(i); return i; },
    onError: t => ошибки.push(t), haptic: (...a) => отклик.push(a.join(':')), onMode: м => режимы.push(м)});
  const палец = (t, влево = 0, вверх = 0, ещё = {}) => button.шлю(t, {isPrimary: true, button: 0, pointerId: 7, clientX: 100 - влево, clientY: 100 - вверх, detail: 1, target: button, ...ещё});
  const s = {m, button, compose, rec, ушло, ошибки, отклик, режимы, писари, палец, сцены, голоса, собрано, пустить: () => пустить && пустить(), сцена: () => сцены.at(-1), письма: () => ушло.map(x => [x.сек, x.круг, x.пришло]),
    вид: () => [button.dataset.mode, button.getAttribute('aria-label')], спрятано: () => compose.classList.contains('taken'), выключено: () => потоки.map(p => p.д.map(t => t.стоп > 0)), доступы: () => LOG.filter(x => x[0] === 'доступ').map(x => x[1]),
    async миги(){ for(let i = 0; i < 12; i++) await миг(); },
    // касание: нажали, отпустили, следом пришёл click; удержание: нажали и держим
    async касание(){ палец('pointerdown'); await m.идти(90); палец('pointerup'); button.шлю('click', {detail: 1}); await миг(); },
    async удержать(ms = 300){ палец('pointerdown'); await s.миги(); await m.идти(ms); await s.миги(); },
    async вести(влево, вверх, шагов = 8){ for(let i = 1; i <= шагов; i++){ await m.идти(30); палец('pointermove', влево * i / шагов, вверх * i / шагов); } await миг(); },
    async отпустить(влево = 0, вверх = 0){ палец('pointerup', влево, вверх); button.шлю('click', {detail: 1}); await s.миги(); },
    async запереть(){ await s.вести(0, 120); await s.отпустить(0, 120); }};
  return s;
}
const круг2 = x => Math.round(x * 100) / 100;
const бил = {};                                                            // что почувствовал палец: сценарий → удары
часть('касание', async () => { const s = запись(), шаг = [s.вид()];
  await s.касание(); шаг.push(s.вид()); await s.касание(); шаг.push(s.вид()); await s.m.идти(400); await s.касание(); шаг.push(s.вид()); бил['касание'] = s.отклик.slice(); await s.m.идти(400);
  s.палец('pointerdown'); await s.m.идти(90); await s.отпустить(30, 0); const мимо = s.вид()[0]; s.button.шлю('click', {detail: 0}); out['касание'] = [шаг, s.доступы().length, s.ушло.length, мимо, s.вид()[0]]; });
часть('голосовое', async () => { const s = запись(); await s.удержать(); const идёт = [s.писари.map(p => p.state), s.спрятано(), s.rec.active(), s.режимы.slice()]; await s.m.идти(2000);
  s.палец('pointerup'); const сразу = [...s.письма(), s.спрятано(), s.rec.active()]; await s.миги(); бил['удержал и отпустил'] = s.отклик;
  out['голосовое'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), идёт, сразу, ушло: s.письма(), волна: [s.ушло[0].волна.length, Math.max(...s.ушло[0].волна)], ошибки: s.ошибки, выключено: s.выключено(), сцена: s.сцена().был, собирали: s.собрано.length}; });
часть('кружок', async () => { const s = запись(); await s.касание(); await s.удержать(); await s.m.идти(2000); await s.отпустить();
  out['кружок'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), ушло: s.письма(), волна: s.ушло[0].волна ?? null, ошибки: s.ошибки, выключено: s.выключено(), сцена: s.сцена().был}; });
часть('предел', async () => { const o = {}; for(const кружок of [false, true]){ const s = запись(); if(кружок) await s.касание(); await s.удержать(); await s.запереть(); await s.m.идти(кружок ? 61000 : 122000); await s.миги(); o[кружок ? 'кружок' : 'голосовое'] = [круг2(s.сцена().take.seconds), s.сцена().был.slice(-2), s.режимы.at(-1), s.ушло.length, s.выключено().flat().every(Boolean)]; } out['предел'] = o; });
часть('уровень', async () => { const сила = {v: .003}, s = запись({сила}); await s.удержать(); await s.m.идти(400); const шаг = [s.сцена().уровни.at(-1)];
  for(const v of [.3, .15, .003]){ сила.v = v; await s.m.идти(48); шаг.push(s.сцена().уровни.at(-1)); } await s.отпустить(); out['уровень'] = шаг; });
часть('коротко', async () => { const o = {}; for(const [имя, кружок, ms] of [['голосовое', false, 500], ['кружок', true, 1000], ['голосовое подлиннее', false, 800]]){ const s = запись(); if(кружок) await s.касание(); await s.удержать(ms); await s.отпустить(); o[имя] = [s.письма(), s.ошибки, s.выключено().flat().every(Boolean), s.спрятано(), s.сцена().был.at(-1)]; бил['коротко: ' + имя] = s.отклик.slice(кружок); } out['коротко'] = o; });
часть('влево', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); await s.вести(140, 0); const ведёт = [s.rec.active(), круг2(s.сцена().увёл)]; await s.вести(155, 0, 1); const сразу = [s.rec.active(), s.выключено(), s.спрятано()]; await s.отпустить(155, 0); бил['отмена влево'] = s.отклик;
  out['влево'] = [ведёт, сразу, s.ушло.length, s.ошибки, s.сцена().был.at(-1)]; });
// Отпустили на полпути: решает сторона, в которую увели дальше, а короткий бросок стоит длинного пути.
часть('куда отпустили', async () => { const o = {}; for(const [имя, влево, вверх, ждём = 0] of [['чуть влево', 60, 0, 300], ['далеко влево', 120, 0, 300], ['бросил влево', 60, 0], ['чуть вверх', 0, 40, 300], ['высоко', 0, 80, 300], ['бросил вверх', 0, 40], ['наискось, выше', 70, 80, 300]]){ const s = запись(); await s.удержать(); await s.m.идти(1000); await s.вести(влево, вверх, ждём ? 8 : 2); await s.m.идти(ждём); await s.отпустить(влево, вверх); o[имя] = s.сцена().был.at(-1); } out['куда отпустили'] = o; });
часть('замок', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); await s.вести(0, 112); const заперто = s.сцена().был.at(-1); await s.отпустить(0, 112); await s.m.идти(3000);
  const держит = [s.писари.map(p => p.state), s.ушло.length, s.rec.active()]; s.сцена().on.send(); await s.миги(); бил['замок и отправка'] = s.отклик; out['замок'] = [заперто, держит, s.письма(), s.выключено()]; });
часть('до разрешения', async () => { const s = запись({долго: true}); await s.удержать(); const спросили = s.доступы().length; await s.отпустить(); s.пустить(); await s.миги(); бил['отпустил до разрешения'] = s.отклик;
  out['до разрешения'] = [спросили, s.выключено(), s.писари.length, s.ушло.length, s.ошибки, s.rec.active()]; });
// Замок → пауза → дальше → пауза → обрезали → отправили: пауза времени не пишет, вырезанное не уходит.
часть('пауза и правка', async () => { const s = запись(); await s.удержать(); await s.m.идти(740); await s.запереть(); const к = s.сцена(), шаг = [], д = () => [круг2(к.take.seconds), s.режимы.at(-1), s.писари.map(p => p.state).at(-1), s.выключено().map(x => x[0])];
  к.on.pause(); await s.миги(); шаг.push(д()); await s.m.идти(5000); шаг.push(д()); const звук = s.голоса.at(-1) || {}; к.on.play(); await s.m.идти(40); const слышно = [звук.имя, звук.isPlaying, к.полоса]; звук.time = круг2(к.take.seconds); await s.m.идти(40); слышно.push(звук.isPlaying, звук.time);
  к.on.more(); await s.миги(); шаг.push([...д(), звук.закрыт]); await s.m.идти(1000); к.on.pause(); await s.миги(); шаг.push(д()); к.cut.isWhole = false; к.cut.part = [.5, 1.5]; s.собрано.length = 0; к.on.send(); await s.миги();
  бил['замок, пауза, слушать, дальше, пауза, отправка'] = s.отклик; out['пауза и правка'] = [шаг, слышно, s.письма(), s.собрано, s.режимы.at(-1), к.был]; });
часть('удалил', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); await s.запереть(); s.сцена().on.pause(); await s.миги(); s.сцена().on.bin(); await s.миги(); бил['удалил записанное'] = s.отклик.slice(-1); out['удалил'] = [s.ушло.length, s.rec.active(), s.спрятано(), s.сцена().был.at(-1), s.режимы.at(-1)]; });
часть('доступ', async () => { const o = {}; { const s = запись({отказ: true}); await s.удержать(); o['не дали'] = [s.ошибки, s.rec.active(), s.спрятано(), s.сцена().был.at(-1)]; бил['в доступе отказали'] = s.отклик; }
  { const s = запись({доступ: {microphone: 'denied'}}); await s.удержать(); o['запрещён давно'] = [s.ошибки, s.доступы().length, s.сцены.length]; }
  { const s = запись({доступ: {microphone: 'prompt'}}); await s.удержать(); const спросил = [s.доступы().length, s.сцены.length, s.выключено()]; await s.отпустить(); await s.m.идти(500); await s.удержать(); o['спросят впервые'] = [спросил, s.ошибки, s.сцены.length, s.rec.active()]; }
  { const s = запись({доступ: {microphone: 'granted', camera: 'denied'}}); await s.удержать(); const пишет = s.rec.active(); await s.отпустить(); await s.m.идти(500); await s.касание(); await s.удержать(); o['камеру запретили'] = [пишет, s.ошибки]; } out['доступ'] = o; });
часть('нет устройств', async () => { const s = запись({безУстройств: true}); await s.удержать(); const голос = s.ошибки.slice(); await s.отпустить(); await s.m.идти(500); await s.касание(); await s.удержать(); out['нет устройств'] = [голос, s.ошибки.slice(голос.length)]; });
часть('выключена', async () => { const s = запись(); s.button.disabled = true; s.палец('pointerdown'); await s.m.идти(400); await s.отпустить(); out['выключена'] = [s.вид()[0], s.доступы().length, s.button.захватов, s.rec.active()]; });
// Чат закрыли — записи нет; позвонили или ушли со страницы — записанное ждёт на паузе; палец отняла система — запись заперлась.
часть('прервали', async () => { const o = {}; { const s = запись(); await s.удержать(); await s.m.идти(1000); s.rec.cancel(); await s.миги(); o['чат закрыли'] = [s.rec.active(), s.ушло.length, s.выключено(), s.сцена().был.at(-1)]; }
  { const s = запись(); await s.удержать(); await s.m.идти(1000); s.rec.rest(); await s.миги(); o['позвонили'] = [s.rec.active(), s.режимы.at(-1), s.выключено(), круг2(s.сцена().take.seconds) > 1]; }
  { const s = запись(); await s.удержать(); await s.m.идти(1000); s.палец('pointercancel'); await s.m.идти(1000); o['палец отняли'] = [s.rec.active(), s.сцена().был.at(-1), s.писари[0].state]; }
  { const s = запись({долго: true}); await s.удержать(); s.палец('pointercancel'); s.пустить(); await s.миги(); o['отняли, пока спрашивал доступ'] = [s.rec.active(), s.выключено()]; }
  { const s = запись({молчит: true}); await s.удержать(); await s.m.идти(1000); await s.отпустить(); const ждём = s.письма(); await s.m.идти(4100); await s.миги(); o['браузер записи не отдал'] = [ждём, s.письма(), s.выключено()]; }
  { const s = запись(); s.палец('pointerdown', 0, 0, {pointerId: 1}); await s.m.идти(100); s.палец('pointerdown', 0, 0, {pointerId: 2}); await s.m.идти(200); s.палец('pointerup', 0, 0, {pointerId: 2}); await s.миги(); o['второй палец'] = [s.rec.active(), s.сцены.length, s.ушло.length]; } out['прервали'] = o; });
// С клавиатуры: пробел держат — запись, стрелка вверх — замок.
часть('клавишей', async () => { const s = запись(), ключ = (t, key, ещё) => s.button.шлю(t, {key, ...ещё}); ключ('keydown', ' '); await s.m.идти(300); ключ('keydown', ' ', {repeat: true}); const пишет = s.сцены.length; ключ('keydown', 'ArrowUp'); ключ('keyup', ' '); await s.m.идти(1000); const заперто = [s.rec.active(), s.сцена().был.at(-1)]; s.сцена().on.send(); await s.миги(); out['клавишей'] = [пишет, заперто, s.ушло.length]; });
// Запись из кусков: что выбрано, насколько громко и какой файл уйдёт.
часть('куски', async () => { const s = запись(), {penTake} = взять(s.m, '', ['penTake']), сила = {v: 0}; s.m.ctx.AudioContext.prototype.createAnalyser = () => ({fftSize: 0, getFloatTimeDomainData(w){ w.fill(сила.v); }});
  const t = penTake(false), писать = async (сек, v) => { сила.v = v; await t.open(); for(let i = 0; i < сек * 50; i++){ await s.m.идти(20); t.hear(); } await t.close(); await s.миги(); }; await писать(1, .1); await писать(1, .4); const выбор = (a, b) => t.select([a, b]).map(x => [круг2(x.start), круг2(x.end)]);
  const o = {всего: круг2(t.seconds), серединка: выбор(.5, 1.5), первый: выбор(0, 1), ничего: выбор(3, 4), волна: t.peaks(4, [0, 2]).map(круг2), 'волна первого': t.peaks(2, [0, 1]).map(круг2)};
  const рисунок = async (...части) => { const t = penTake(false); await t.open(); for(const v of части)for(let i = 0; i < 25; i++){ сила.v = i < 24 ? v : 0; await s.m.идти(20); t.hear(); } await t.close(); await s.миги(); return t.bars(части.length).map(круг2); };
  o.рисунки = {ровно: await рисунок(.2, .2, .2, .2), тихо: await рисунок(.0045, .0045, .0045, .0045), хлопок: await рисунок(.05, .05, .9, .05), тишина: await рисунок(0, 0, 0, 0)};
  const сохранить = async что => { try{ await t.save(что); return ''; }catch(e){ return e.message; } }; s.собрано.length = 0; await сохранить([0, t.seconds]); await сохранить([0, 1]); o.собирали = s.собрано.slice(); t.cut([.25, .75]); o.обрезали = [круг2(t.seconds), выбор(0, 1)]; o.пусто = await сохранить([5, 6]); out['куски'] = o; });

// ── запись после обрезки: настоящая сборка WAV, декодер подставной ───────
часть('обрезка', async () => {
  const m = мир(), декодеры = [], ЗВУК = new Map();
  m.ctx.OfflineAudioContext = class { constructor(каналов, длина, частота){ this.sampleRate = частота; декодеры.push([каналов, частота]); }
    async decodeAudioData(bytes){ const pcm = ЗВУК.get(new Uint8Array(bytes)[0]); return {getChannelData: () => pcm}; } };
  const {exportRecording} = взять(m, D.вывоз, ['exportRecording']);
  const тон = (метка, сек, сила) => { ЗВУК.set(метка, new Float32Array(Math.round(сек * 48000)).fill(сила)); return new File([new Uint8Array([метка])], 'voice.webm', {type: 'audio/webm'}); };
  // из первой записи — секунда из середины, из второй — вся; вторая вдвое тише и с обратным знаком
  const file = await exportRecording([{file: тон(1, 2, 0.01), start: 0.5, end: 1.5, duration: 2}, {file: тон(2, 1, -0.005), start: 0, end: 1, duration: 1}], {});
  const b = Buffer.from(await file.arrayBuffer()), n = (b.length - 44) / 2, s = i => i < n ? b.readInt16LE(44 + 2 * i) : null, r = b.readUInt32LE(24), к = Math.round(r * .005);
  out['обрезка'] = {файл: [file.name, file.type], вид: [b.toString('latin1', 0, 4), b.toString('latin1', 8, 16), b.readUInt16LE(20), b.readUInt16LE(22), r, b.readUInt16LE(34)],
    длина: n, декодер: декодеры.slice(), начало: [s(0), s(к / 2), s(к)], середина: s(r / 2), стык: [s(r - 1 - к / 2), s(r - 1), s(r), s(r + к / 2)], вторая: s(r + r / 2), конец: s(n - 1)};
  ЗВУК.set(0, new Float32Array(48000).fill(0.01));
  let отказ = null;
  try{ await exportRecording([{file: {size: 11 * 1024 * 1024, arrayBuffer: async () => new ArrayBuffer(1)}, start: 0, end: 1, duration: 1}], {}); }catch(e){ отказ = e.message; }
  out['обрезка: больше десяти мегабайт'] = отказ;
});

// ── плеер ────────────────────────────────────────────────────────────────
function плеер(нач = {}){
  const m = мир(), звуки = [], сказано = [], переходы = [], кончено = [], начато = [], спросили = [], бары = [], кружку = [];
  class Audio { constructor(src){ this.src = src || ''; this.paused = true; this.ended = false; this.playbackRate = 1; this.defaultPlaybackRate = 1;
      this.readyState = 4; this.currentTime = 0; this.duration = NaN; this.seeking = false; this.L = {}; this.игр = 0; this.пауз = 0; звуки.push(this); }
    play(){ this.игр++; this.paused = false; this.шлю('play'); return Promise.resolve(); }
    pause(){ this.пауз++; const был = this.paused; this.paused = true; if(!был) this.шлю('pause'); }
    addEventListener(t, f, o){ (this.L[t] = this.L[t] || []).push(f);
      if(o && o.signal) o.signal.addEventListener('abort', () => { this.L[t] = (this.L[t] || []).filter(x => x !== f); }); }
    шлю(t){ for(const f of [...(this.L[t] || [])]) f({type: t, target: this}); }
    removeAttribute(k){ if(k === 'src') this.src = ''; } load(){} }
  m.ctx.Audio = Audio;
  let адрес = 0, дай = null;
  m.ctx.URL = {createObjectURL: () => 'blob:запись' + (++адрес), revokeObjectURL(){}};
  m.документ.createElement = tag => { const e = узел(tag); бары.push(e); return e; };
  const отклик = [];
  m.ctx.slotOf = () => {}; m.ctx.isCalm = () => true; m.ctx.whenSeen = a => a;   // место под плеер и ход меню — в проверке движений
  const уходит = []; m.ctx.twinOut = (el, куда, порознь) => { if(!el.hidden) уходит.push([куда, порознь]); };   // и как тает закрытое меню — тоже
  const {wirePlayback} = взять(m, D.связка + '\n' + D.плеер, ['wirePlayback']);
  const p = wirePlayback({root: узел('root'), signal: new AbortController().signal,
    service: {blob: () => нач.долго ? new Promise(r => { дай = r; }) : нач.сбой ? Promise.reject(Error('x')) : Promise.resolve('данные' in нач ? нач.данные : new Blob(['x']))},
    get: id => ({name: {u1: 'Артём', u2: 'Олеся'}[id] || '?'}), groupName: room => room === 'g' ? 'Смена B3' : '',
    duration: s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0'),
    openRoom: () => null, canPlay: () => true, haptic: (...a) => отклик.push(a.join(':')), announce: t => сказано.push(t), jump: (room, id) => переходы.push([room, id]), finished: x => кончено.push(x.id),
    began: x => начато.push(x.id), next: x => { спросили.push(x.id); return !!нач.дальше && нач.дальше(x.id, p); }, wake: () => кружку.push(звуки.length), queue: () => нач.дорожки || []});
  const bar = бары[0], $ = s => bar.querySelector(s);
  // Меню скорости — из разметки плеера: закрыто, в нём ползунок и список.
  const список = [...bar.html.matchAll(/<button type="button" value="([^"]+)">([^<]*)<\/button>/g)].map(x => [x[1], x[2]]);
  const кнопки = список.map(([v]) => { const b = узел('button'); b.value = v; b.matches = s => s === 'button'; return b; });
  $('.pbOptions').список.button = кнопки;
  $('.pbOptions').hidden = / class="pbOptions"[^>]* hidden>/.test(bar.html);
  const ползунок = (bar.html.match(/<input type="range" min="(\d+)" max="(\d+)" value="(\d+)" aria-label="Скорость воспроизведения">/) || []).slice(1).map(Number);
  const сообщение = (id, author = 'u1', file = {}) => ({id, author, file: {id: 'f' + id, voice: true, mime: 'audio/mp4', duration: 7, name: 'voice.m4a', ...file}});
  const КРУЖОК = {voice: false, round: true, mime: 'video/mp4', name: 'round.mp4'}, ПЕСНЯ = {voice: false, mime: 'audio/mpeg', name: 'Песня.mp3'};
  return {m, p, bar, $, уходит, отклик, звуки, сказано, переходы, кончено, начато, спросили, кружку, список, ползунок, кнопки, сообщение, КРУЖОК, ПЕСНЯ, Audio, дай: v => дай(v),
    подпись: () => [$('.pbCaption strong').dataset.name, $('.pbKind').textContent], линии: () => [$('.pbSeek').hidden, $('.pbTrack').hidden],
    скорость: () => $('.pbRate span').textContent};
}
часть('разбужен', async () => { const s = плеер({долго: true}), идёт = s.p.audio('d', s.сообщение(5)), з = s.звуки[0] || {src: ''};
  const сразу = [s.звуки.length, з.src.startsWith('data:audio/wav;base64,'), з.игр, s.bar.hidden];
  s.дай(new Blob(['x'])); await идёт; await миг();
  out['разбужен'] = [сразу, s.звуки.length, з.src, з.paused, s.bar.hidden, s.сказано]; });
часть('не доехала', async () => { const s = плеер({сбой: true}); await s.p.audio('d', s.сообщение(5)); await миг();
  out['не доехала'] = [s.звуки.map(a => [a.paused, a.пауз > 0]), s.сказано, s.bar.hidden]; });
часть('уже не нужна', async () => { const s = плеер({долго: true}), идёт = s.p.audio('d', s.сообщение(5)), з = s.звуки[0] || {};
  s.p.stop();                                                              // плеер закрыли, пока запись ехала
  s.дай(new Blob(['x'])); await идёт; await миг();
  const т = плеер({данные: 'data:text/html,x'}); await т.p.audio('d', т.сообщение(5)); await миг();
  out['уже не нужна'] = [[s.звуки.length, з.paused, s.bar.hidden, s.сказано], [т.звуки.map(a => a.paused), т.bar.hidden, т.сказано]]; });
часть('подписи', async () => { const s = плеер(), вид = {};
  await s.p.audio('d', s.сообщение(1)); вид['голосовое'] = [s.подпись(), s.линии()];
  await s.p.audio('g', s.сообщение(2, 'u2')); вид['голосовое в группе'] = [s.подпись(), s.линии()];
  await s.p.audio('d', s.сообщение(3, 'u2', s.ПЕСНЯ)); вид['музыка'] = [s.подпись(), s.линии()];
  s.p.video('d', s.сообщение(4, 'u1', s.КРУЖОК), new s.Audio('blob:к')); вид['кружок'] = [s.подпись(), s.линии()];
  s.p.video('g', s.сообщение(6, 'u1', s.КРУЖОК), new s.Audio('blob:к')); вид['кружок в группе'] = [s.подпись(), s.линии()];
  s.p.video('d', s.сообщение(7, 'u1', {voice: false, mime: 'video/mp4', name: 'video.mp4'}), new s.Audio('blob:в')); вид['видео'] = [s.подпись(), s.линии()];
  out['подписи'] = вид; });
// Нажали следующую, пока полоска стоит: она не мигает, а сразу подписана новой записью. Не доехала — уходит и полоска.
часть('следующая едет', async () => { const ход = {}, s = плеер({долго: true}); let идёт = s.p.audio('d', s.сообщение(1)); s.дай(new Blob(['x'])); await идёт; await миг();
  идёт = s.p.audio('g', s.сообщение(2, 'u2')); ход['едет'] = [s.bar.hidden, s.подпись(), s.p.current(), s.звуки[0].paused];
  s.дай(new Blob(['x'])); await идёт; await миг(); ход['приехала'] = [s.bar.hidden, s.p.current().id, s.звуки.at(-1).paused];
  const ждёт = s.p.expect('d', s.сообщение(3, 'u1', s.КРУЖОК)); ход['кружок едет'] = [s.bar.hidden, s.подпись(), s.линии(), ждёт()];
  s.$('.pbClose').onclick(); ход['закрыли, пока ехал'] = [s.bar.hidden, ждёт()];
  const т = плеер({долго: true}); идёт = т.p.audio('d', т.сообщение(1)); т.дай(new Blob(['x'])); await идёт; await миг();
  идёт = т.p.audio('d', т.сообщение(2)); т.дай(Promise.reject(Error('x'))); await идёт; await миг(); ход['не доехала'] = [т.bar.hidden, т.сказано];
  out['следующая едет'] = ход; });
часть('скорость', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const шаги = [s.скорость()];
  for(let i = 0; i < 4; i++){ s.$('.pbRate').onclick({detail: 1}); шаги.push(s.скорость()); }
  бил['скорость касанием'] = s.отклик.slice();
  await s.p.audio('d', s.сообщение(2)); const второе = [s.звуки.at(-1).playbackRate, s.звуки.at(-1).defaultPlaybackRate, s.скорость()];
  await s.p.audio('d', s.сообщение(3, 'u2', s.ПЕСНЯ)); const музыка = s.звуки.at(-1).playbackRate;
  await s.p.audio('d', s.сообщение(4));
  out['скорость'] = [шаги, второе, музыка, s.звуки.at(-1).playbackRate]; });
часть('меню скорости', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const меню = s.$('.pbOptions'), rate = s.$('.pbRate'), ход = s.$('.pbOptions input');
  const шаг = [меню.hidden];
  rate.onpointerdown({button: 0}); await s.m.идти(300); шаг.push(меню.hidden); await s.m.идти(200); шаг.push(меню.hidden);
  rate.onclick({detail: 1}); шаг.push(меню.hidden);                        // палец убрали после удержания: меню остаётся
  ход.value = '25'; ход.oninput(); const верх = s.скорость(); ход.value = '2'; ход.oninput(); const низ = s.скорость();
  меню.onclick({target: s.кнопки[2] || {matches: () => false}}); бил['меню скорости: удержал, две насечки, выбрал'] = s.отклик;
  out['меню скорости'] = {шаг, уходит: s.уходит, края: [верх, низ], выбор: [s.скорость(), меню.hidden, s.кнопки.map(b => b.getAttribute('aria-pressed'))], список: s.список, ползунок: s.ползунок}; });
часть('управление', async () => { const s = плеер(); await s.p.audio('d', s.сообщение(1)); const з = s.звуки.at(-1);
  s.$('.pbInfo').onclick(); s.$('.pbToggle').onclick(); const пауза = з.paused; s.$('.pbToggle').onclick(); const снова = з.paused;
  s.$('.pbClose').onclick();
  out['управление'] = [s.переходы, пауза, снова, s.bar.hidden, з.paused, s.кончено, s.p.current()]; });
часть('доиграло', async () => { const s = плеер(), к = new s.Audio('blob:к'); к.paused = false; к.duration = 5;
  s.p.video('d', s.сообщение(4, 'u1', s.КРУЖОК), к);
  const шёл = s.bar.hidden; к.currentTime = 5; к.pause();                   // вебвью: в конце — пауза, а не ended
  const г = плеер(); await г.p.audio('d', г.сообщение(1)); const з = г.звуки.at(-1); з.ended = true; з.шлю('ended');
  out['доиграло'] = [шёл, s.bar.hidden, s.кончено, г.bar.hidden, г.кончено]; });
// Доиграло — спрашивает чат, что дальше. Следующее играет тот же разбуженный проигрыватель: новому телефон звука не даст.
часть('подряд', async () => { const s = плеер({дальше: (id, p) => id < 3 && (p.audio('d', s.сообщение(id + 1)), true)});
  await s.p.audio('d', s.сообщение(1)); const з = s.звуки.at(-1), ряд = [];
  for(let i = 0; i < 3; i++){ з.шлю('playing'); з.шлю('playing'); з.ended = true; з.шлю('ended'); з.ended = false; await миг(); await миг(); ряд.push([s.p.current() && s.p.current().id, s.bar.hidden, s.звуки.length]); }
  const м = плеер(); await м.p.audio('d', м.сообщение(4, 'u2', м.ПЕСНЯ)); м.звуки.at(-1).шлю('playing');
  out['подряд'] = {ряд, спросили: s.спросили, начато: s.начато, музыка: м.начато, кружку: [s.кружку, м.кружку]}; });

// ── раздел: настоящая связка, пакет подставной ───────────────────────────
часть('раздел', async () => {
  const m = мир(), LOG = m.LOG, хуки = [], узлы = [];
  let хост = null, слой = 'off';
  const ui = {ready: Promise.resolve(), pause(){ LOG.push(['ui', 'pause']); }, resume(){ LOG.push(['ui', 'resume']); }, seen(){ LOG.push(['ui', 'seen']); },
    refreshCalls(){}, back: () => false, destroy(){ LOG.push(['ui', 'destroy']); }, openTab: async () => {}, openChat: async () => {}, openUser: async () => {}, refresh: async () => {},
    view: () => ({page: 'calls', room: null})};
  const было = () => { const r = LOG.filter(x => x[0] === 'ui').map(x => x[1]); LOG.length = 0; return r; };
  m.ctx.mountTeam = (root, service, host) => { хост = host; return {...ui, ready: service.state().then(() => {}, () => {})}; };
  m.ctx.STYLES = ''; m.ctx.icons = {};
  m.ctx.fetch = async () => ({ok: true, status: 200, json: async () => ({me: 'я', users: [], invites: [], rooms: [], tag: 'т'})});
  let тень = null;
  m.документ.createElement = tag => { const e = узел(tag); e.attachShadow = () => (тень = узел('тень')); узлы.push(e); return e; };
  const {mount} = взять(m, D.раздел, ['mount']);
  const раздел = mount({api: () => 'https://сервер', headers: () => ({}), engine: () => null, calls: () => ({mode: () => слой, log: () => [], unread: () => 0}),
    hooks: {cover: on => хуки.push(on), badge(){}, haptic(){}}});
  const el = узлы[0], корень = m.документ.documentElement, вид = () => [el.dataset.open, el.inert, корень.classList.contains('team-open'), раздел.isOpen()];
  const закрыт = вид();
  раздел.open();
  const шапка = тень.querySelector('.tmBox').querySelector(':первый').querySelector('.hubPane').html;
  out['стрелка выхода'] = (шапка.match(/<button class="([^"]*)" type="button" aria-label="([^"]*)" data-action="([^"]*)"><svg width="(\d+)"/) || []).slice(1);
  await миг(); await миг();
  out['раздел открыт'] = [el.id, закрыт, вид(), хуки.slice(), хост.isCovered(), typeof хост.leaveSection];
  слой = 'call'; const подВызовом = хост.isCovered(); слой = 'off'; было();
  хост.leaveSection();
  out['раздел закрыт стрелкой'] = [подВызовом, вид(), хост.isCovered(), было(), хуки.slice()];
  раздел.open(); await миг();
  out['раздел открыт снова'] = [вид(), было()];
  раздел.event('ended', {}); const сразу = было(); await m.идти(700);
  out['звонок кончился'] = [сразу, было()];
  раздел.destroy();
  out['раздел убран'] = [вид(), el.убран, было()];
});

// ── что слышат приложение и палец ────────────────────────────────────────
function живой(нач = {}){
  const m = мир(), узлы = [], виды = [], удары = [], чаты = [], прочее = [], экран = {page: 'calls', room: null};
  let хост = null, дай = null;
  const ui = {pause(){}, resume(){}, seen(){}, refreshCalls(){}, back: () => false, destroy(){}, openTab: async t => { прочее.push('вкладка ' + t); },
    openChat: async id => { чаты.push(id); экран.page = 'chats'; экран.room = id; хост.onView(); }, openUser: async () => {}, refresh: async () => {}, view: () => ({...экран})};
  m.ctx.mountTeam = (root, service, host) => { хост = host; экран.page = host.startTab; экран.room = null; return {...ui, ready: service.state().then(() => {}, () => {})}; };
  m.ctx.STYLES = ''; m.ctx.icons = {};
  const ответ = () => ({ok: true, status: 200, json: async () => ({me: 'я', users: [], invites: [], rooms: [], tag: 'т'})});
  m.ctx.fetch = () => нач.долго ? new Promise(r => { дай = () => r(ответ()); }) : Promise.resolve(ответ());
  m.документ.createElement = tag => { const e = узел(tag); e.attachShadow = () => узел('тень'); узлы.push(e); return e; };
  const {mount, copyOut} = взять(m, D.раздел, ['mount', 'copyOut']);
  const р = mount({api: () => 'https://сервер', headers: () => ({}), engine: () => null, calls: () => ({mode: () => 'off', log: () => [], unread: () => 0}),
    hooks: {cover(){}, badge(){}, view: v => виды.push([v.open, v.page, v.room]), pick: вид => прочее.push('выбор ' + вид), denied: () => !!нач.войдёт, haptic: (...a) => удары.push([a.join(':'), m.ctx.performance.now()])}});
  const ждать = async () => { for(let i = 0; i < 6; i++) await миг(); };
  return {m, р, виды, удары, чаты, прочее, экран, copyOut, хост: () => хост, дай: () => дай && дай(), ждать, новое: () => виды.splice(0)};
}
часть('вид', async () => { const s = живой(), шаг = {'до открытия': s.новое()};
  s.р.open(); await s.ждать(); шаг['открыли'] = s.новое();
  s.хост().onView(); s.хост().onView(); await s.ждать(); шаг['ничего не сменилось'] = s.новое();
  s.экран.page = 'chats'; s.хост().onView(); s.экран.room = 'r1'; s.хост().onView(); await s.ждать(); шаг['вкладка и чат разом'] = s.новое();
  s.экран.room = null; s.хост().onView(); await s.ждать(); шаг['вышли из чата'] = s.новое();
  s.р.event('team', {unread: 3}); await s.ждать(); шаг['пришло чужое сообщение'] = s.новое();
  s.р.close(); шаг['закрыли'] = s.новое(); s.р.close(); шаг['закрыли ещё раз'] = s.новое();
  s.р.open(); await s.ждать(); s.новое(); s.р.reset(); шаг['сменился человек'] = s.новое();
  await s.ждать(); s.новое(); s.р.destroy(); шаг['раздел убран'] = s.новое();
  { const s = живой(); s.р.open(); await s.ждать(); s.хост().onPick?.('photos'); s.хост().onPick?.('docs'); шаг['что выбирают'] = s.прочее.filter(x => x.startsWith('выбор')); }
  out['вид'] = шаг; });
часть('чат из уведомления', async () => { const r = {};
  { const s = живой({долго: true}); s.р.open({chat: 'r1'}); await s.ждать(); const рано = s.чаты.slice(); s.дай(); await s.ждать(); r['данных ещё нет'] = [рано, s.чаты, s.виды.at(-1)]; }
  { const s = живой({долго: true}); s.р.open({tab: 'chats'}); await s.ждать(); s.р.open({chat: 'r1'}); await s.ждать(); const рано = s.чаты.slice(); s.дай(); await s.ждать(); r['раздел открыт, данные едут'] = [рано, s.чаты, s.виды.at(-1)]; }
  { const s = живой(); s.р.open(); await s.ждать(); s.р.open({chat: 'r1'}); await s.ждать(); s.р.open({chat: 'r2'}); await s.ждать(); s.р.open(); await s.ждать(); r['раздел открыт'] = [s.чаты, s.виды.at(-1)]; }
  { const s = живой(); s.р.open({chat: 'r1'}); await s.ждать(); s.р.close(); s.р.open({chat: 'r2'}); await s.ждать(); r['раздел закрыт'] = [s.чаты, s.виды.at(-1)]; }
  { const s = живой({долго: true}); s.р.open({chat: 'r1'}); await s.ждать(); s.р.close(); s.дай(); await s.ждать(); s.р.open(); await s.ждать(); r['закрыли, не дождавшись'] = s.чаты; }
  { const s = живой({войдёт: true}); s.р.open({chat: 'r1'}); const х = s.хост(); х.onDenied(Object.assign(Error('x'), {status: 401, code: 'unauthorized'})); await s.ждать(); const до = s.чаты.slice();
    s.р.open(); await s.ждать(); r['подпись устарела, вошли заново'] = [до, s.чаты]; }
  out['чат из уведомления'] = r; });
часть('отклик раздела', async () => { const r = {}, проба = async (шаги, до) => { const s = живой(); s.р.open(); await s.ждать(); s.удары.length = 0; const h = s.хост().haptic, t0 = s.m.ctx.performance.now();
    if(до) await до(s); for(const [через, ...a] of шаги){ await s.m.идти(через); h(...a); } await s.m.идти(200); return s.удары.map(([k, t]) => k + ' @' + (t - t0)); };
  r['вид и сила'] = await проба([[0, 'medium'], [50, 'soft', .5], [50]]);
  r['чаще сорока миллисекунд'] = await проба([[0, 'light'], [10, 'selection'], [10, 'light'], [19, 'medium'], [1, 'rigid']]);
  r['итог не теряется'] = await проба([[0, 'light'], [5, 'success'], [95, 'rigid'], [5, 'error'], [95, 'light'], [5, 'warning']]);
  r['возврат через порог'] = await проба([[0, 'medium'], [5, 'soft', .5], [95, 'soft', .5]]);
  r['тот же вид подряд'] = await проба([[0, 'error'], [5, 'error']]);
  r['страницы не видно'] = await проба([[0, 'light'], [100, 'success']], s => { s.m.документ.hidden = true; });
  { const s = живой(); s.р.open(); await s.ждать(); s.удары.length = 0; for(const x of [['team', {unread: 1, ring: true}], ['recent', {}], ['ring', {}], ['ended', {}]]) s.р.event(...x); await s.m.идти(800); r['чужие события'] = s.удары.length;
    const копия = () => s.copyOut('т').catch(() => s.удары.push(['не скопировано']));
    s.m.ctx.navigator.clipboard = {writeText: async () => {}}; await копия(); r['скопировано'] = s.удары.map(x => x[0]); s.удары.length = 0;
    await s.m.идти(100); s.р.destroy(); await копия(); r['раздел убран'] = s.удары.length; }
  out['отклик раздела'] = r; });
часть('пороги', async () => {
  const {feelEdge, feelStart, feelDone, quietly, lensUp} = взять(мир(), D.отклик, ['feelEdge', 'feelStart', 'feelDone', 'quietly', 'lensUp']);
  const ход = (ряд, порог, вид) => { const d = {}, L = []; for(const v of ряд) feelEdge(d, v, порог, (...a) => L.push(v + ' ' + a.join(':')), вид); return L; };
  out['порог'] = [ход([0, 30, 59, 60, 61, 80, 59, 57, 56, 40, 60, 90], 60, 'medium'), ход([71, 72, 100], 72)];
  const итог = (op, x = {}) => { const L = []; feelStart(op, x, k => L.push('сразу ' + k)); feelDone(op, k => L.push('потом ' + k)); return L.join(', '); };
  out['действия'] = Object.fromEntries([...['react', 'pin', 'pinRoom', 'muteRoom', 'archiveRoom', 'markRoom', 'decline', 'hideRoom', 'clearHistory', 'remove', 'leave', 'delete', 'deleteMany', 'undelete', 'direct', 'forward', 'join']
    .map(op => [op, итог(op)]), ['roomsAction: в архив', итог('roomsAction', {action: 'archive'})], ['roomsAction: удалить', итог('roomsAction', {action: 'hide'})]]);
  const L = []; quietly(() => feelStart('archiveRoom', {}, k => L.push(k))); const тихо = L.length; feelStart('archiveRoom', {}, k => L.push(k));
  try{ quietly(() => { throw Error('x'); }); }catch{} feelStart('archiveRoom', {}, k => L.push(k));
  out['свайп ударил на пороге — нажатие молчит'] = [тихо, L];
  out['линза'] = [lensUp({classList: {contains: x => x === 'isLifting'}}), lensUp({classList: {contains: () => false}}), lensUp(null)];
});

// ── чат по номеру: настоящая openChat модуля, экран вокруг неё подставной ─
часть('чат по номеру', async () => { const r = {};
  const проба = async (rid, нач = {}, ход) => { const m = мир(), L = [], c = m.ctx, зови = (имя, слово) => () => { L.push(слово || имя); };
    let обгон = нач.обгон || 0;
    Object.assign(c, {sequence: 0, sending: !!нач.шлёт, destroyed: !!нач.убран, id: нач.чат || null, fileDraft: нач.файл || null, editing: нач.правка || null, editRooms: !!нач.отбор, archived: !!нач.архив, me: 'я',
      db: {rooms: [{id: 'a'}, {id: 'b'}, {id: 'скрыт', hidden: true}]}, rec: {active: () => !!нач.запись},
      refresh: async () => { L.push('обновить'); const мой = ++c.sequence; if(обгон){ обгон--; c.sequence++; } await миг(); if(нач.сбой) throw Error('x'); if(мой !== c.sequence) return; if(нач.приедет) c.db.rooms.push({id: нач.приедет}); }, fail: зови('сбой'), announce: t => { L.push('«' + t + '»'); },
      cancelReference: зови('правка снята'), clearPick: () => { if(нач.выбирают) L.push('выбор снят'); }, setEditRooms: on => { L.push('отбор ' + on); }, closeOverlay: зови('лист'), bottom: зови('вниз'), readLast: зови('прочитано'),
      hub: {page: () => нач.вкладка || 'chats', showTab: t => { L.push('вкладка ' + t); }}, showRoom: x => { L.push('чат ' + x); c.id = x; }, folder: x => { L.push('архив ' + x); },
      host: {onChange: x => { L.push('страница ' + x.page); }}, get: () => ({role: 'owner'}), passage: {keep: зови('карточка')}});
    for(const [имя, дело] of [['folders', 'close'], ['themes', 'close'], ['callProfile', 'release'], ['profile', 'release'], ['groupProfile', 'release'], ['threadSearch', 'close']]) c[имя] = {[дело]: зови('', 'слой')};
    const {openChat} = взять(m, D.чат, ['openChat']), идёт = openChat(rid);
    if(ход) await ход(m, c, L); else await m.идти(100); await m.идти(4000); await идёт; const n = L.filter(x => x === 'слой').length; return [...L.filter(x => x !== 'слой'), n]; };
  r['из списка'] = await проба('b'); r['из другого чата'] = await проба('b', {чат: 'a'}); r['тот же чат'] = await проба('a', {чат: 'a'}); r['тот же, но открыты «Звонки»'] = await проба('a', {чат: 'a', вкладка: 'calls'});
  r['чат новый, на странице его ещё нет'] = await проба('н', {приедет: 'н'}); r['чата нет'] = await проба('х', {чат: 'a'}); r['чат скрыт'] = await проба('скрыт');
  r['чата нет, открыт архив'] = await проба('х', {архив: true}); r['чата нет и связи нет'] = await проба('х', {сбой: true});
  r['идёт запись'] = await проба('b', {чат: 'a', запись: true}); r['выбран файл'] = await проба('b', {чат: 'a', файл: {}}); r['идёт запись, чат тот же'] = await проба('a', {чат: 'a', запись: true});
  r['правка сообщения'] = await проба('b', {чат: 'a', правка: {}}); r['правка, чат тот же'] = await проба('a', {чат: 'a', правка: {}}); r['выбраны сообщения'] = await проба('b', {чат: 'a', выбирают: true}); r['отбор чатов'] = await проба('b', {отбор: true});
  r['дождался отправки'] = await проба('b', {чат: 'a', шлёт: true}, async (m, c, L) => { await m.идти(120); L.push('ушло'); c.sending = false; });
  r['раздел убран'] = await проба('b', {убран: true});
  r['ответ обогнали дважды'] = await проба('н', {приедет: 'н', обгон: 2}); r['обгоняют без конца'] = await проба('н', {приедет: 'н', обгон: 99});
  out['чат по номеру'] = r; });

// ── альбом: выбор, отправка, лента ───────────────────────────────────────
часть('альбом', async () => { const r = {}, фото = (n, type = 'image/png', size = 9) => Array.from({length: n}, (_, i) => ({name: 'ф' + (i + 1), type, size}));
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], поле = узел('.entry'), форма = узел('.compose'), чат = {id: 'a', messages: []}; let n = 0; поле.value = нач.текст || '';
    c.URL = {createObjectURL: f => 'blob:' + f.name, revokeObjectURL(){}};
    Object.assign(c, ТИХО(), {m, sequence: 1, pendingSync: false, blobUrls: new Map(), paint(){}, refreshList(){}, remember(){}, msg: () => null, btn: () => '', ib: () => '',
      $: s => s === '.entry' ? поле : форма, $$: () => [], fileDraft: null, nonce: '', reply: нач.ответ || null, editing: null, sending: false, busy: false, destroyed: false, me: 'я', id: 'a', sceneGeneration: 1, sendOrigin: null,
      storage: new Map(), history: new Map(), room: () => чат, closeAttach(){}, announce: t => { L.push('«' + t + '»'); }, renderRef(){}, fit(){}, holdRow(){}, uid: () => 'имя' + ++n, haptic(){}, presence: {idle(){}},
      refresh: async () => {}, bottom(){}, syncPending(){}, fail: e => { L.push('сбой: ' + e.message); }, rememberSend: () => null, type: f => f && f.mime ? 'image' : 'file', fileHtml: m => '<' + m.id + '>',
      service: {upload: async (rid, f) => { L.push(f.name); if(нач.сбой === f.name){ нач.сбой = ''; throw Error('нет сети'); } return {id: 'id-' + f.name}; },
        act: async x => { L.push(JSON.parse(JSON.stringify(x))); if(нач.отказ){ const e = Object.assign(Error('занято'), {status: нач.отказ}); нач.отказ = 0; throw e; } }}});
    return {c, L, поле, идти: m.идти, ...взять(m, D.альбом, ['choosePhotos', 'dropPhoto', 'submit', 'albumRows', 'mosaic', 'письмо', 'unsent'])}; };
  { const t = стол({текст: 'подпись', ответ: 7}); t.choosePhotos(фото(3)); await t.submit(); const сразу = [t.c.fileDraft, t.поле.value, t.c.reply]; await t.идти(0); r['отправка'] = [t.L, ...сразу]; }
  { const t = стол({сбой: 'ф2'}); t.choosePhotos(фото(3)); await t.submit(); await t.идти(0); const сразу = t.L.length; await t.идти(1500); r['сбой посреди загрузки'] = [сразу, t.L]; }
  { const t = стол({отказ: 409}); t.choosePhotos(фото(2)); await t.submit(); await t.идти(0); await t.письмо('retryText', [...t.unsent.keys()][0]); await t.идти(0); r['сервер отказал'] = t.L; }
  const выбор = files => { const t = стол(); t.choosePhotos(files); const d = t.c.fileDraft; return [t.L, d && (d.photos ? d.photos.length : d.file.name)]; };
  r['сколько и чего'] = [выбор(фото(10)), выбор(фото(11)), выбор([...фото(1), ...фото(1, 'video/mp4')]), выбор([...фото(1), ...фото(1, 'image/png', 60 * 1024 * 1024)]), выбор([...фото(1), ...фото(1, 'image/png', 60 * 1024 * 1024 + 1)]), выбор(фото(1))];
  { const t = стол(); t.choosePhotos(фото(3)); t.dropPhoto(0); const два = [t.c.fileDraft.photos.length, t.c.fileDraft.file.name]; t.dropPhoto(1); r['убрали лишнее'] = [два, 'photos' in t.c.fileDraft, t.c.fileDraft.file.name]; }
  { const t = стол(), f = {mime: 'image/png'}, ряд = xs => t.albumRows(xs).map(x => x.photos ? x.photos.map(p => p.id) : x.id);
    r['лента'] = [ряд([{id: 1, album: 'k', author: 'я', file: f}, {id: 2, album: 'k', author: 'я', file: f}, {id: 3, album: 'k', author: 'он', file: f}, {id: 4, author: 'он', file: f}, {id: 5, album: 'н', author: 'он', file: f}, {id: 6, album: 'н', author: 'он', file: f}]),
      ряд(Array.from({length: 12}, (_, i) => ({id: i, album: 'k', author: 'я', file: f}))).map(x => x.length)];
    r['плитка'] = [2, 3, 4, 5, 6, 7, 8, 9, 10].map(n => { const h = t.mosaic(Array.from({length: n}, (_, i) => ({id: i, file: {id: 'ф' + i}}))); const span = [...h.matchAll(/span (\d)/g)].map(x => +x[1]); return [span.length === n, span.reduce((a, b) => a + b, 0) / 6 === +h.match(/--rows:(\d+)/)[1], +h.match(/data-count="(\d+)"/)[1] === n].every(Boolean); }); }
  out['альбом'] = r; });

// ── отправка без ожидания: текст и вложения встают в ленту сразу ─────────
часть('письма', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], S = [], слова = [], поле = узел('.entry'), форма = узел('.compose'), корень = узел('root'), ждут = [], держим = new Set(), размеры = []; let n = 0;
    c.URL = {createObjectURL: f => { let u = 'blob:' + f.name; while(держим.has(u)) u += '+'; держим.add(u); return u; }, revokeObjectURL: u => { держим.delete(u); }};
    Object.assign(c, ТИХО(), {$: s => s === '.entry' ? поле : форма, $$: () => [], root: корень, fileDraft: null, nonce: '', reply: null, editing: null, sending: false, busy: false, destroyed: false, me: 'я', id: 'a', sceneGeneration: 1,
      sendOrigin: null, sequence: 1, pendingSync: false, storage: new Map([['a', {text: 'черновик'}]]), history: new Map(), blobUrls: new Map(), landing: null, stopLanding(){},
      db: {rooms: [{id: 'a', messages: [{id: 5, author: 'он', text: 'было', ts: 1}]}, {id: 'b', messages: []}]}, room: () => c.db.rooms.find(x => x.id === c.id), msg: k => c.room().messages.find(x => x.id === +k),
      renderRef(){}, fit(){}, holdRow(){}, bottom(){}, paint(){ S.push('лента'); }, refreshList(){ S.push('список'); }, remember(){}, uid: () => 'имя' + ++n, haptic: k => { S.push(k); }, presence: {idle(){}}, rememberSend: () => null,
      syncPending(){ S.push('спросить сервер'); }, fail: e => { слова.push(e.message); }, btn: (a, l, t) => '[' + a + ' ' + t + ']', ib: a => '[' + a + ']', icon: x => '[' + x + ']', esc, others: () => [], group: () => false, peer: () => 'он',
      service: {upload: (rid, f) => { L.push('файл ' + f.name); размеры.push([f.w || 0, f.h || 0]); return нач.файлы ? new Promise((да, нет) => { ждут.push({да: () => да({id: 'id-' + f.name}), нет}); }) : Promise.resolve({id: 'id-' + f.name}); },
        act: x => { L.push([c.performance.now() - 1000, x.room, x.text, x.nonce, x.file || x.files || null]); return нач.сам ? нач.сам(x) : new Promise((да, нет) => { ждут.push({да, нет}); }); }}});
    const т = {m, c, L, S, слова, поле, ждут, размеры, держим: () => [...держим], корень, идти: m.идти, ...взять(m, D.письма, ['submit', 'письмо', 'settle', 'waiting', 'arrived', 'latest', 'tick', 'unsent', 'landed', 'unsentRow', 'slim', 'maxSize', 'shotSizes'])};
    т.написать = async text => { поле.value = text; т.submit(); await миг(); };
    т.да = i => { if(т.ждут[i]) т.ждут[i].да({}); };
    т.файл = async (имена, text = '') => { const f = имена.map(name => ({file: {name, type: 'image/png', size: 9}})); c.fileDraft = f.length > 1 ? {photos: f, file: f[0].file} : f[0]; await т.написать(text); await миг(); };
    т.письма = () => [...т.unsent.values()].map(x => [x.key, x.state]);
    т.сошлось = (messages, seq = 9, ещё = {}) => { const да = new Map(); т.settle({me: 'я', rooms: [{id: 'a', messages}], ...ещё}, да, seq); return [т.письма().map(x => x[0]), [...да.keys()], [...т.landed]]; };
    return т; };
  const обрыв = () => Promise.reject(Error('нет сети')), отказ = status => () => Promise.reject(Object.assign(Error('Доступ закрыт'), {status}));
  const моё = (id, text, ещё = {}) => ({id, author: 'я', text, ts: 1, ...ещё});
  { const t = стол(); await t.написать('Привет'); const w = t.waiting(t.c.room());
    r['сразу'] = [t.поле.value, t.c.storage.has('a'), w.map(m => [m.id, m.author, m.text]), t.tick({members: ['я', 'он'], read: {}}, w[0]), t.c.sending, !!t.поле.readOnly, t.L.length, t.S.slice(0, 3)];
    t.да(0); await t.идти(0); r['сервер принял'] = [t.письма(), t.c.pendingSync, t.S.at(-1)]; }
  { const t = стол(); await t.написать('раз'); await t.написать('два'); const до = t.L.map(x => x[2]); t.да(0); await t.идти(0); r['по очереди'] = [до, t.L.map(x => x[2]), t.waiting(t.c.room()).map(m => m.text)]; }
  { const t = стол({файлы: true}); await t.файл(['ф1']); await t.написать('текст'); r['текст не ждёт файла'] = t.L.map(x => Array.isArray(x) ? x[2] : x); }
  { const t = стол({сам: обрыв}); await t.написать('в лифте'); await t.идти(20000); r['связь пропала'] = [t.L.map(x => [x[0], x[3]]), t.письма(), t.слова, t.S.filter(x => x === 'error').length, t.tick({members: ['я', 'он'], read: {}}, t.waiting(t.c.room())[0]), [...t.unsent.values()].map(x => t.unsentRow(x).replace(/<[^>]*>/g, '')).join()]; }
  { const t = стол({сам: обрыв}); await t.написать('в лифте'); t.c.id = 'b'; await t.идти(20000); r['ушёл в другой чат'] = [t.слова, (t.L.at(-1) || [])[1], t.waiting(t.c.room()).length]; }
  { const t = стол({сам: отказ(403)}); await t.написать('нельзя'); await t.идти(20000); r['сервер отказал'] = [t.L.length, t.письма(), t.слова]; }
  { const t = стол({сам: отказ(502)}); await t.написать('сервер перезапускается'); await t.идти(20000); r['сервер лежит'] = t.L.length; }
  { let жив = false; const t = стол({сам: () => жив ? Promise.resolve({}) : обрыв()}); await t.написать('ещё раз'); await t.идти(20000); const до = t.L.length; жив = true; await t.письмо('retryText', '1'); await t.идти(0); r['повторить'] = [t.L.length - до, (t.L.at(-1) || [])[3], t.письма()]; }
  { const t = стол({сам: обрыв}); await t.написать('первое'); await t.написать('второе'); await t.идти(40000); await t.письмо('dropText', '1'); const вернулось = t.поле.value; await t.письмо('dropText', '2'); r['удалить'] = [вернулось, t.поле.value, t.письма()]; }
  { const t = стол(); await t.написать('едет'); await t.письмо('dropText', '1'); r['едущее не удалить'] = t.письма(); }
  { const t = стол({сам: обрыв}); await t.файл(['ф1']); await t.идти(20000); const k = [...t.unsent.keys()][0]; await t.письмо('dropText', String(k)); r['удалить фото'] = [t.письма(), t.поле.value, t.держим()]; }
  { const t = стол({сам: обрыв}); await t.написать('само'); await t.идти(20000); const до = t.L.length; t.сошлось([]); await t.идти(0); const тихо = t.L.length - до; t.корень.classList.add('offline'); t.сошлось([]); await t.идти(0); r['связь вернулась'] = [тихо, t.L.length - до]; }
  { const t = стол({сам: отказ(403)}); await t.написать('нельзя'); await t.идти(0); t.корень.classList.add('offline'); t.сошлось([]); await t.идти(0); r['отказ сам не повторяется'] = t.L.length; }
  { const t = стол(); await t.написать('Привет'); r['доехало'] = t.сошлось([моё(5, 'Привет'), моё(6, 'Привет')]); }
  { const t = стол(); await t.написать('Привет'); r['не оно'] = [моё(6, 'Другое'), {...моё(6, 'Привет'), author: 'он'}, моё(5, 'Привет'), моё(6, 'Привет', {reply: 3}), моё(6, 'Привет', {deleted: true}), моё(6, 'Привет', {file: {id: 'x'}})].map(x => t.сошлось([x], 1)[0].length); }
  { const t = стол(); await t.написать('ок'); await t.написать('ок'); r['одинаковые подряд'] = [t.сошлось([моё(6, 'ок')]), t.сошлось([моё(6, 'ок')]), t.сошлось([моё(6, 'ок'), моё(7, 'ок')])].map(x => x[0]); }
  { const t = стол(); await t.написать('  '); await t.написать('Привет'); t.да(0); await t.идти(0); r['сервер записал иначе'] = [t.сошлось([моё(6, 'привет')], 1)[0], t.сошлось([моё(6, 'привет')], 2)[0]]; }
  { const t = стол(); await t.написать('Привет'); const a = t.сошлось([], 1, {rooms: [{id: 'a', since: {я: 7}, messages: []}]}); await t.написать('Привет'); const b = t.сошлось([], 1, {rooms: []}); await t.написать('Привет'); const c = t.сошлось([], 1, {me: 'другой'}); r['чат очищен, пропал, вошёл другой'] = [a, b, c].map(x => x[0]); }
  { const t = стол(); await t.файл(['ф1', 'ф2', 'ф3'], 'подпись'); await t.идти(0); const снимок = (id, f) => моё(id, id === 6 ? 'подпись' : '', {file: {id: 'id-' + f}, album: 'k'}), два = [снимок(6, 'ф1'), снимок(7, 'ф2')];
    const рано = t.сошлось(два), видно = t.arrived({id: 'a'}, [моё(5, 'x'), ...два]).map(m => m.id), w = t.waiting(t.c.room()).map(m => [m.text, m.file.local, !!m.album, m.next]);
    const всё = t.сошлось([...два, снимок(8, 'ф3')]); r['альбом'] = [рано[0].length, видно, w, всё[0].length, всё[1], всё[2].length, [...t.c.blobUrls], t.держим()]; }
  { const t = стол(); await t.файл(['ф1', 'ф2']); await t.идти(0); t.c.id = 'b'; const x = t.сошлось([моё(6, '', {file: {id: 'id-ф1'}}), моё(7, '', {file: {id: 'id-ф2'}})]); r['альбом в другом чате'] = [...x, t.держим()]; }
  { const t = стол(); const чат = t.c.room(), до = t.latest(чат).text; await t.написать('последнее'); const после = t.latest(чат).text; await t.файл(['ф1', 'ф2'], 'альбом'); r['в списке чатов'] = [до, после, t.latest(чат).text]; }
  { const t = стол(); t.c.editing = 5; t.c.reply = null; t.c.refresh = async () => {}; t.поле.value = 'правка'; t.submit(); await миг(); r['правка — прежним путём'] = [t.письма(), t.c.sending]; }
  const камера = (t, нач = {}) => { const c = t.c, холсты = []; c.File = File; c.Blob = Blob;
    c.Image = class { decode(){ if(нач.битый) return Promise.reject(Error('x')); this.naturalWidth = нач.w || 5712; this.naturalHeight = нач.h || 4284; return Promise.resolve(); }
      set src(_){ setImmediate(() => { if(this.onload) this.decode().then(() => this.onload(), () => this.onerror()); }); } };
    t.m.документ.createElement = tag => { const e = узел(tag); e.getContext = () => ({fillRect(){}, drawImage: (_, x, y, w, h) => { холсты.push([w, h]); }}); e.toBlob = f => f(new Blob(['x'.repeat(нач.вышло || 1000)])); return e; }; return холсты; };
  { const t = стол(); камера(t); t.c.fileDraft = {file: {name: 'IMG_1.HEIC', type: 'image/jpeg', size: 5e6}}; await t.написать(''); for(let i = 0; i < 6; i++) await t.идти(0); r['большое фото'] = [t.L[0], t.письма().map(x => x[1]), t.размеры]; }
  { const t = стол(); t.c.fileDraft = {file: {name: 'ф1', type: 'image/png', size: 9, w: 30, h: 40, pic: {src: 'blob:готов'}}}; await t.написать(''); const w = {...(t.waiting(t.c.room())[0] || {}).file}; for(let i = 0; i < 6; i++) await t.идти(0); t.сошлось([моё(6, '', {file: {id: 'id-ф1'}})]);
    r['размер и раскрытый снимок'] = [w.w, w.h, w.local, !!w.pic, t.shotSizes.get('id-ф1') || null, [...t.c.blobUrls]]; }
  const снимок = (type, size, нач = {}) => { const t = стол(), холсты = камера(t, нач);
    return t.slim({name: 'IMG_1.HEIC', type, size, ready: нач.готов}).then(f => [f.name, f.type, f.size, холсты], e => [e.message, e.status]); };
  r['снимки'] = {'мелкий — как есть': await снимок('image/jpeg', 700 * 1024 - 1), 'большой — уменьшен': await снимок('image/jpeg', 5e6), 'небольшой, но тяжёлый — только пережат': await снимок('image/png', 5e6, {w: 1000, h: 2000}), 'HEIC — всегда в JPEG': await снимок('image/heic', 9000),
    'из шторки приложения — как есть': await снимок('image/jpeg', 9e6, {готов: true}), 'GIF — как есть': await снимок('image/gif', 5e6), 'вышло тяжелее — как был': await снимок('image/jpeg', 8e5, {вышло: 9e5}), 'не читается — как был': await снимок('image/jpeg', 5e6, {битый: true}), 'не читается и тяжёл': await снимок('image/jpeg', 2e7, {битый: true}),
    'JPEG уже в размер — как есть': await снимок('image/jpeg', 2e6, {w: 2560, h: 1920}), 'в размер, но тяжёлый — пережат': await снимок('image/jpeg', 5e6, {w: 2560, h: 1920}), 'PNG в размер — в JPEG': await снимок('image/png', 2e6, {w: 2560, h: 1920}), 'JPEG чуть больше размера — уменьшен': await снимок('image/jpeg', 2e6, {w: 2600, h: 1950})};
  { const t = стол(); r['потолок'] = ['image/jpeg', 'image/heic', 'image/gif', 'video/mp4', 'application/pdf'].map(type => t.maxSize({type})); }
  out['письма'] = r; });

// ── чат во весь экран: лента стоит и под шапкой, и под полем ─────────────
часть('во весь экран', async () => { const r = {}, ВЫСОТА = 900;
  const стол = (нач = {}) => { const m = мир(), css = {}, L = []; let верх = 100, низ = 65, отступ = 34, мерит = null, видит = [], теней = 0, разметка = '', y = 0;
    const число = k => parseFloat(css[k]) || 0, лента = {clientHeight: ВЫСОТА, get scrollHeight(){ return Math.max(ВЫСОТА, 2000 + число('--head') + число('--foot')); },
      get scrollTop(){ return y; }, set scrollTop(v){ y = Math.trunc(Math.max(0, Math.min(v, this.scrollHeight - ВЫСОТА))); }};
    const поехали = [], строка = {offsetHeight: 40, getBoundingClientRect: () => ({top: 10 + число('--head') - y}), animate: (кадры, как) => { поехали.push([кадры[0].translate, как.duration]); }};
    лента.children = [{offsetHeight: 0}, строка];
    const mid = {getBoundingClientRect: () => ({top: 10 + верх, bottom: ВЫСОТА - отступ - низ})}, тень = {set innerHTML(v){ разметка = v; }, querySelector: () => mid};
    const чат = {shadowRoot: null, attachShadow(){ теней++; return this.shadowRoot = тень; }, querySelector: () => нач.пусто ? null : лента, getBoundingClientRect: () => ({top: 0, bottom: ВЫСОТА}), style: {setProperty(k, v){ css[k] = v; L.push(k); }}};
    Object.assign(m.ctx, {isCalm: () => !!нач.тихо, DECK: {ms: 400, ease: 'ease'}, ResizeObserver: class { constructor(f){ мерит = f; } observe(e){ видит.push(e === mid); } unobserve(){ видит.push('снят'); }}, getComputedStyle: () => ({paddingTop: '10px', paddingBottom: отступ + 'px'})});
    const {stretch} = взять(m, D.экран, ['stretch']), fit = stretch(чат);
    return {css, L, лента, чат, fit, stretch, поехали, мерит: () => мерит(), следит: () => видит.splice(0), теней: () => теней, разметка: () => [...разметка.matchAll(/part="(\w+)"|<(slot)>/g)].map(x => x[1] || x[2]),
      конец: () => лента.scrollHeight - ВЫСОТА - лента.scrollTop, верх: v => { верх = v; }, низ: v => { низ = v; }, отступ: v => { отступ = v; }}; };
  { const t = стол(); r['дерево'] = [t.разметка(), t.следит(), t.stretch(t.чат) === undefined, t.теней(), t.stretch(null) === undefined]; }
  { const t = стол(); t.лента.scrollTop = 1e9; t.fit(); const сразу = [t.css['--head'], t.css['--foot'], t.конец()]; t.низ(109); t.мерит(); const строка = [t.css['--foot'], t.конец()]; t.верх(146); t.мерит(); const n = t.L.length; t.мерит(); t.отступ(300); t.мерит(); r['у конца'] = [сразу, строка, [t.css['--head'], t.конец()], t.L.length - n]; }
  { const t = стол(); t.fit(); t.лента.scrollTop = 500; t.верх(146); t.мерит(); const закреп = t.лента.scrollTop; t.низ(109); t.мерит(); const поле = t.лента.scrollTop; for(let i = 1; i <= 10; i++){ t.верх(146 + i * .3); t.мерит(); } const доли = t.лента.scrollTop; for(let i = 9; i >= 0; i--){ t.верх(146 + i * .3); t.мерит(); } r['читают выше'] = [закреп, поле, доли, t.лента.scrollTop]; }
  r['начало чата'] = [{}, {тихо: true}].map(нач => { const t = стол(нач); t.верх(146); t.fit(); t.верх(100); t.мерит(); t.низ(109); t.мерит(); return [t.лента.scrollTop, t.поехали]; });
  { const t = стол(); t.следит(); t.fit(); r['померили сами'] = t.следит(); }
  { const t = стол({пусто: true}); t.fit(); r['ленты нет'] = t.L.length; }
  { const m = мир(); m.ctx.getComputedStyle = () => ({scrollPaddingTop: '165px', scrollPaddingBottom: '99px'}); r['что видно'] = взять(m, D.экран, ['openPart']).openPart({getBoundingClientRect: () => ({left: 5, right: 445, width: 440, top: 0, bottom: 956})}); }
  { const m = мир(); m.ctx.getComputedStyle = () => ({scrollPaddingTop: 'auto', scrollPaddingBottom: 'auto'}); const x = взять(m, D.экран, ['openPart']).openPart({getBoundingClientRect: () => ({left: 0, right: 1, width: 1, top: 7, bottom: 9})}); r['отступов нет'] = [x.top, x.bottom, x.height]; }
  out['во весь экран'] = r; });

// ── снимок в пузыре: место под него готово раньше, чем он загрузился ─────
часть('снимок в пузыре', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, открыты = [], забыты = [], S = []; let n = 0; const размер = нач.размер || [1200, 1600];
    const вид = {}, грузит = (e, ролик, дело) => Object.defineProperty(e, 'src', {get(){ return e._src; }, set(v){ e._src = v; S.push('грузим ' + v); if(нач.молчит) return; setImmediate(() => нач.битый || (вид[v] === 'video/mp4') !== ролик ? e.onerror && e.onerror(Error('x')) : (дело(), e.onload && e.onload(), e.onloadedmetadata && e.onloadedmetadata())); }});
    c.URL = {createObjectURL: f => { const u = 'blob:' + f.name + '#' + ++n; открыты.push(u); вид[u] = f.type; return u; }, revokeObjectURL: u => { забыты.push(u); }};
    c.Image = function(){ const e = {decode: () => { S.push('раскрыт'); return нач.нераскрыть ? Promise.reject(Error('x')) : Promise.resolve(); }}; грузит(e, false, () => { [e.naturalWidth, e.naturalHeight] = размер; }); return e; };
    m.документ.createElement = tag => { const e = узел(tag); if(tag === 'video') грузит(e, true, () => { [e.videoWidth, e.videoHeight] = размер; }); return e; };
    Object.assign(c, {type: f => f.mime.split('/')[0], destroyed: false, room: () => нач.чата === false ? null : {}, paint(){ S.push('лента'); }, $: () => null, $$: () => []});
    const т = {m, c, S, открыты, забыты, держим: () => открыты.filter(u => !забыты.includes(u)), ...взять(m, D.письма, ['shotFrame', 'shotSizes', 'gauge', 'ripen', 'leadShape', 'learnShot'])}; return т; };
  const файл = (type, ещё = {}) => ({name: 'ф', type, size: 9, ...ещё}), подождать = async () => { for(let i = 0; i < 6; i++) await миг(); };
  { const t = стол(), рама = (w, h, mime = 'image/jpeg') => { const [, a, b] = /^style="--w:(\d+);--h:(\d+)"$/.exec(t.shotFrame({id: 'x', mime, w, h})) || []; return [+a, +b]; };
    r['рама'] = {'стоймя': рама(1200, 1600), 'вширь': рама(1600, 1200), 'мелкий': рама(100, 100), 'значок': рама(20, 20), 'полоса вширь': рама(4000, 400), 'полоса стоймя': рама(500, 3000), 'ролик': рама(1920, 1080, 'video/mp4'), 'размера нет': рама(), 'и у ролика': рама(undefined, undefined, 'video/mp4')};
    t.shotSizes.set('x', [1600, 1200]); r['размер запомнен'] = [рама(), рама(100, 100)]; }
  { const t = стол(), вид = (w, h, n = 3) => t.leadShape(Array.from({length: n}, (_, i) => ({file: {id: 'f' + i, w: i ? 1 : w, h: i ? 1 : h}}))); r['плитка'] = [вид(83, 100), вид(84, 100), вид(172, 100), вид(173, 100), вид(50, 100, 5), вид(undefined, undefined)]; }
  { const итог = async (f, нач) => { const t = стол(нач); let готово = false; t.gauge(f).then(() => { готово = true; }); await подождать(); const сразу = готово; await t.m.идти(1999); const рано = готово; await t.m.идти(1); await подождать(); return [f.w || 0, f.h || 0, t.открыты.length, t.держим().length, сразу, рано, готово]; };
    r['размер файла'] = {'фото': await итог(файл('image/jpeg')), 'ролик': await итог(файл('video/mp4'), {размер: [1920, 1080]}), 'документ': await итог(файл('application/pdf')), 'уже известен': await итог(файл('image/jpeg', {w: 5, h: 6})), 'не читается': await итог(файл('image/jpeg'), {битый: true}), 'пустой': await итог(файл('image/jpeg'), {размер: [0, 0]}), 'не дождались': await итог(файл('image/jpeg'), {молчит: true})}; }
  { const t = стол({размер: [4000, 3000]}), left = {dots: 25e6}, list = [файл('image/jpeg'), файл('image/jpeg'), файл('image/jpeg')]; for(const f of list) await t.ripen(f, left); r['раскрыли заранее'] = [list.map(f => [f.w, f.h, f.pic && f.pic.src]), t.S.filter(x => x === 'раскрыт').length, t.держим().length]; }
  { const f = файл('image/jpeg'), t = стол(), идёт = t.ripen(f, {dots: 25e6}); f.gone = true; await идёт; const g = файл('image/jpeg'), b = стол({битый: true}); await b.ripen(g, {dots: 25e6}); const h = файл('image/jpeg'), d = стол({нераскрыть: true}); await d.ripen(h, {dots: 25e6}); const v = файл('video/mp4'), q = стол({размер: [1920, 1080]}); await q.ripen(v, {dots: 25e6});
    r['не вышло раскрыть'] = {'уже ушёл в ленту': ['pic' in f, t.держим().length], 'не читается': ['pic' in g, b.держим().length], 'не раскрылся': ['pic' in h, h.w, d.держим().length], 'ролик': ['pic' in v, v.w, v.h, q.держим().length]}; }
  { const проба = async (f, нач, ход) => { const t = стол(нач); if(ход) ход(t); t.learnShot(f, 'blob:x'); await подождать(); await t.m.идти(0); return [t.shotSizes.get('x') || null, t.S]; }, x = {id: 'x', mime: 'image/jpeg'};
    r['узнали размер'] = {'другой': await проба(x, {размер: [1600, 1200]}), 'такой и ждали': await проба(x, {размер: [1200, 1600]}), 'прислал сервер': await проба({...x, w: 5, h: 5}, {}), 'уже знаем': await проба(x, {}, t => t.shotSizes.set('x', [7, 7])), 'не читается': await проба(x, {битый: true}), 'чат закрыли': await проба(x, {размер: [1600, 1200], чата: false}), 'файла нет': await проба(undefined, {})};
    const t = стол({размер: [1600, 1200]}); await Promise.all(['a', 'b', 'c'].map(id => t.learnShot({id, mime: 'image/jpeg'}, 'u'))); await t.m.идти(0); r['трое сразу — лента один раз'] = t.S.filter(x => x === 'лента').length;
    for(let i = 0; i < 600; i++) t.shotSizes.set('z' + i, [1, 1]); await t.learnShot({id: 'новый', mime: 'image/jpeg'}, 'u'); r['помним не больше пятисот'] = [t.shotSizes.size, t.shotSizes.has('новый'), t.shotSizes.has('a')]; }
  { const проба = (нач = {}) => { const m = мир(), холсты = [], L = []; m.документ.createElement = tag => { const e = узел(tag); e.getContext = () => ({drawImage: (_, x, y, w, h) => L.push([x, y, w, h])}); холсты.push(e); return e; };
      const стоит = [], пузырь = {matches: () => нач.snap !== false}, media = {parentElement: пузырь, style: {getPropertyValue: () => String(нач.w || 214)}, prepend: e => { стоит.push(e); }};
      Object.assign(m.ctx, {$: () => нач.естьУже || стоит.length ? {} : null, $$: () => нач.подпись ? [{}] : []});
      const слуш = [], img = {parentElement: media, complete: !нач.едет, naturalWidth: нач.едет ? 0 : 900, naturalHeight: нач.h || 1600, addEventListener: (t, f, o) => { слуш.push([t, f, o]); }};
      const {shotSides} = взять(m, D.письма, ['shotSides']); shotSides(img); const сразу = стоит.length; if(слуш.length){ img.naturalWidth = 900; if(нач.увели) img.parentElement = null; слуш.forEach(x => x[1]()); слуш.forEach(x => x[1]()); }
      return [сразу, стоит.length, стоит[0] ? [стоит[0].width, стоит[0].height] : null, L.length, слуш.map(x => [x[0], x[2].once])]; };
    r['бока'] = {'есть подпись': проба({подпись: true}), 'уже пузыря': проба({w: 120}), 'во весь пузырь': проба(), 'не снимок': проба({snap: false, подпись: true}), 'уже стоят': проба({подпись: true, естьУже: true}), 'фото ещё едет': проба({подпись: true, едет: true}), 'строку заменили, пока ехало': проба({подпись: true, едет: true, увели: true}), 'очень высокое': проба({подпись: true, h: 9000}), 'очень широкое': проба({подпись: true, h: 20})}; }
  { const проба = (плитка, pic) => { const m = мир(), S = [], look = pic ? {pic: {src: 'blob:1', a: {}, setAttribute(k, v){ this.a[k] = v; }, getAttribute(k){ return k === 'src' ? this.src : this.a[k]; }}} : {}, img = {dataset: {img: 'n1'}, _src: '', get src(){ return this._src; }, set src(v){ this._src = v; S.push('src ' + v); }, getAttribute(k){ return k === 'src' ? this._src : null; }, attributes: [{name: 'data-img', value: 'n1'}, {name: 'alt', value: 'Фото'}],
        closest: () => плитка ? {querySelector: () => null, dataset: {count: '3'}} : null, replaceWith: e => { S.push(['на место', e.a]); }};
      Object.assign(m.ctx, {sight: () => ({file: look}), learnShot: (f, u) => { S.push('узнать ' + u); }, shotSides: e => { S.push(e === img ? 'бока' : 'бока готового'); }, shelve: (e, f) => { S.push(f === look ? 'на полку' : 'не тот'); }}); взять(m, D.место, ['placePhoto']).placePhoto(img, 'blob:1'); return [S, !!look.pic]; };
    r['на место'] = [проба(false, true), проба(true, true), проба(false, false)]; }
  out['снимок в пузыре'] = r; });

// ── скрепка в приложении на айфоне: шторку показывает оно ────────────────
часть('скрепка в приложении', async () => { const r = {};
  { const m = мир(), {trayOf} = взять(m, D.лоток, ['trayOf']), слова = [], уши = [], app = caps => ({caps, send: (...a) => слова.push(a), on: f => { уши.push(f); }}); const без = [trayOf(undefined), trayOf({}), trayOf(app(['kb', 'pick']))], ушей = уши.length, tray = trayOf(app(['kb', 'attach'])), слышу = [];
    уши[0]('attach', {on: true}); tray.on = d => { слышу.push(d); }; уши[0]('kb', {h: 300}); уши[0]('attach', {ask: true}); уши[0]('attach'); tray.open({x: 1}, 'подпись', 'rgb(1, 2, 3)', 'rgb(4, 5, 6)'); tray.place({x: 2}); tray.close(); r['слова'] = [без, ушей, слышу, слова]; }
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, S = [], плюс = узел('.plus'), поле = узел('.entry'), выбор = узел('.upload'), ушло = []; поле.value = нач.текст || ''; плюс.getBoundingClientRect = () => ({left: 12, top: 862, width: 46, height: 46}); поле.matches = () => !!нач.клавиатура; поле.blur = () => { S.push('клавиатура вниз'); }; выбор.click = () => { S.push('выбор'); };
    c.File = class { constructor([из], name, {type}){ Object.assign(this, {name, type, size: из.size}); } }; c.URL = {createObjectURL: f => 'blob:' + f.name, revokeObjectURL(){}}; c.Image = function(){ const e = {decode: () => Promise.resolve()}; Object.defineProperty(e, 'src', {set(){ if(!нач.тянет) setImmediate(() => { e.naturalWidth = 3; e.naturalHeight = 4; e.onload(); }); }}); return e; };
    const host = нач.приложение === false ? {} : {tray: {open: (...a) => { S.push(['open', ...JSON.parse(JSON.stringify(a))]); }, place: a => { S.push(['place', {...a}]); }, close: () => { S.push('close'); }}};
    Object.assign(c, ТИХО(), {$: s => ({'.plus': плюс, '.entry': поле, '.upload': выбор})[s] || null, $$: () => [], host, modal: нач.окно || '', editing: нач.правка || null, rec: {active: () => !!нач.запись}, id: 'a', me: 'я', destroyed: false, reply: null, nonce: '', fileDraft: null, sendOrigin: null, sending: false, storage: new Map(), blobUrls: new Map(),
      getComputedStyle: () => ({getPropertyValue: k => k === '--pane-solid' ? ' #242328' : '', color: 'rgb(251, 250, 255)'}), fit: () => { S.push('поле'); }, remember: () => { S.push('черновик'); }, announce: t => { S.push('«' + t + '»'); }, haptic(){}, presence: {idle(){}}, renderRef(){}, holdRow(){}, paint(){}, bottom(){}, refreshList(){}, uid: () => 'имя', type: f => f.mime.split('/')[0],
      room: () => ({id: c.id, messages: []}), service: {upload: () => new Promise(() => {}), act: () => new Promise(() => {})}});
    const т = {m, c, S, плюс, поле, выбор, host, ...взять(m, D.письма + ';const взято=()=>parcel&&{...parcel};', ['openTray', 'trayed', 'leaveTray', 'sendPicked', 'unsent', 'взято'])};
    т.было = () => S.splice(0); т.ушло = () => [...т.unsent.values()].map(x => [x.text, x.files.map(f => [f.file.name, !!f.file.ready, f.look.w || 0, !!f.look.pic])]); return т; };
  const файл = (name, type = 'image/jpeg', size = 9) => ({name, type, size});
  { const t = стол({приложение: false}); r['не в приложении'] = [t.openTray(), t.было(), t.взято()]; }
  r['не время'] = [{окно: 'options'}, {правка: 5}, {запись: true}].map(x => { const t = стол(x); return [t.openTray(), t.было()]; });
  { const t = стол({текст: 'начал'}); r['нажал'] = [t.openTray(), t.было(), [t.выбор.multiple, t.выбор.accept], t.плюс.style.visibility]; t.trayed({on: true}); const видна = t.плюс.style.visibility; t.trayed({ask: true}); const место = t.было(); t.trayed({on: false}); r['шторка говорит'] = [видна, место, t.плюс.style.visibility, !!t.взято()]; }
  { const t = стол({клавиатура: true}); t.openTray(); const едет = t.плюс.style.visibility || ''; t.trayed({on: true}); r['при клавиатуре'] = [едет, t.плюс.style.visibility]; }
  { const проба = (text, ход) => { const t = стол({текст: 'начал'}); t.openTray(); t.было(); if(ход) ход(t); t.trayed({text, sent: false}); return [t.поле.value, t.было(), t.взято()]; }; r['закрыл, не отправив'] = {'дописал': проба('начал и дописал'), 'не трогал': проба('начал'), 'чат уже другой': проба('дописал', t => { t.c.id = 'b'; })}; }
  { const t = стол(); t.trayed({text: 'чужое', sent: true}); r['слово без нажатия'] = [t.поле.value, t.было(), t.взято()]; }
  { const t = стол(); t.leaveTray(); const тихо = t.было(); t.openTray(); t.было(); t.leaveTray(); r['ушёл из чата'] = [тихо, t.было(), t.взято()]; }
  const послать = async (files, текст = '', нач = {}, ход) => { const t = стол(нач); t.openTray(); t.trayed({text: текст, sent: true}); t.было(); t.поле.value = ''; t.sendPicked(files); if(ход) ход(t); const ещё = async () => { for(let i = 0; i < 8; i++) await миг(); }; await ещё(); const рано = t.unsent.size; await t.m.идти(249); const ждём = t.unsent.size; await t.m.идти(1); await ещё(); return {ушло: t.ушло(), сказано: t.было(), поле: t.поле.value, когда: [рано, ждём, t.unsent.size]}; };
  r['отправил'] = {'три фото с подписью': await послать([файл('1'), файл('2'), файл('3')], ' море '), 'фото, ролик и файл': await послать([файл('ролик', 'video/mp4'), файл('1'), файл('дог', 'application/pdf'), файл('2')], 'всё'), 'одно фото': await послать([файл('1')]),
    'один тяжёлый': await послать([файл('1'), файл('т', 'image/jpeg', 10 * 1024 * 1024 + 1), файл('пусто', 'image/jpeg', 0)], 'п'), 'все тяжёлые': await послать([файл('т', 'video/mp4', 11 * 1024 * 1024)], 'подпись цела'), 'чат сменился': await послать([файл('1')], 'п', {}, t => { t.c.id = 'b'; }), 'вошёл другой': await послать([файл('1')], 'п', {}, t => { t.c.me = 'другой'; }), 'снимок тянет': await послать([файл('1')], '', {тянет: true})};
  const слово = async (files, сказала) => { const t = стол({текст: 'начал'}), ещё = async () => { for(let i = 0; i < 8; i++) await миг(); }; t.host.tray.files = x => { t.S.push(['недавнее', x.files.map(f => f.id), x.audio.map(f => f.id)]); };
    t.c.service.act = x => x.op === 'myFiles' ? Promise.resolve({files: [{id: 'ф1', name: 'акт', mime: 'application/pdf', size: 5}], audio: [{id: 'м1', name: 'песня', mime: 'audio/mpeg', size: 6}]}) : new Promise(() => {});
    t.openTray(); await ещё(); const недавнее = t.было().filter(x => x[0] === 'недавнее'); t.поле.value = ''; t.trayed({text: 'море', sent: true, ...сказала}); if(files) t.sendPicked(files); await ещё(); return [[...t.unsent.values()].map(x => [x.text, x.files.map(f => [f.look.name, !!f.look.doc, !!f.file])]), t.поле.value, недавнее]; };
  r['как послали'] = {'файлом': await слово([файл('1'), файл('2')], {docs: true}), 'без подписи': await слово([файл('1')], {bare: true}), 'ещё раз': await слово(null, {again: ['м1', 'ф1', 'чужой']}),
    'имена словами': (await слово([файл('0', ''), файл('1', ''), файл('2', 'image/png')], {names: [{name: 'акт.pdf', type: 'application/pdf'}, {name: 'вид.jpg', type: 'image/jpeg'}]}))[0]};
  out['скрепка в приложении'] = r; });

// ── лента по строкам: узлы настоящие ровно настолько, насколько их касается lay ──
class Узел {
  constructor(tag){ this.tag = tag; this.род = null; this.дети = []; this.a = {}; this.движения = []; this.html = ''; this.offsetHeight = 26; const a = this.a;
    this.style = {props: {}, setProperty(k, v){ this.props[k] = v; }, removeProperty(k){ delete this.props[k]; }};
    this.dataset = new Proxy({}, {get: (_, k) => a['data-' + k], set: (_, k, v) => { a['data-' + k] = String(v); return true; }}); }
  get className(){ return this.a.class || ''; } set className(v){ this.a.class = v; }
  get classList(){ const s = () => new Set(this.className.split(/\s+/).filter(Boolean)); return {contains: x => s().has(x), add: x => { this.className = [...s().add(x)].join(' '); }, remove: x => { const t = s(); t.delete(x); this.className = [...t].join(' '); }, toggle: (x, on) => { const t = s(); on ? t.add(x) : t.delete(x); this.className = [...t].join(' '); }}; }
  get children(){ return this.дети.slice(); } get childNodes(){ return this.дети.slice(); } get firstChild(){ return this.дети[0] || null; } get firstElementChild(){ return this.дети[0] || null; }
  get nextSibling(){ const д = this.род && this.род.дети; return д ? д[д.indexOf(this) + 1] || null : null; } get nextElementSibling(){ return this.nextSibling; } get lastElementChild(){ return this.дети.at(-1) || null; }
  get innerHTML(){ return this.html; } get outerHTML(){ return '<' + this.tag + Object.entries(this.a).map(([k, v]) => ' ' + k + '="' + v + '"').join('') + '>' + this.html + '</' + this.tag + '>'; }
  get textContent(){ return this.html.replace(/<[^>]*>/g, ''); } set textContent(v){ this.html = v; } cloneNode(){ const n = new Узел(this.tag); Object.assign(n.a, this.a); return n; }
  matches(s){ return s[0] === '.' ? this.classList.contains(s.slice(1)) : this.tag === s; }
  remove(){ if(this.род){ this.род.дети.splice(this.род.дети.indexOf(this), 1); this.род = null; } }
  insertBefore(n, at){ n.remove(); this.дети.splice(at ? this.дети.indexOf(at) : this.дети.length, 0, n); n.род = this; return n; }
  before(...ns){ for(const n of ns) this.род.insertBefore(n, this); } replaceWith(n){ this.before(n); this.remove(); } append(...ns){ for(const n of ns) this.insertBefore(n, null); }
  getAttribute(k){ return k in this.a ? this.a[k] : null; } setAttribute(k, v){ this.a[k] = String(v); } get attributes(){ return Object.entries(this.a).map(([name, value]) => ({name, value})); } get parentElement(){ return this.род; }
  getAnimations(){ return this.движения.slice(); }
  animate(кадры, как){ const x = движение(как.id, кадры, как); this.движения.push(x); return x; }
  querySelectorAll(s){ if(s.startsWith(':scope>.')) return this.дети.filter(d => d.classList.contains(s.slice(8))); const всё = [], идти = n => { for(const d of n.дети){ if(s === 'img[data-img]' ? d.tag === 'img' && 'data-img' in d.a : s[0] === '.' ? d.classList.contains(s.slice(1)) : d.tag === s) всё.push(d); идти(d); } }; идти(this); return всё; }
  querySelector(s){ return this.querySelectorAll(s)[0] || null; }
  set innerHTML(html){ for(const d of this.дети) d.род = null; this.дети = []; this.html = html; let где = this;
    for(const {0: всё, 1: конец, 2: tag, 3: attrs, index} of html.matchAll(/<(\/?)(\w+)([^>]*)>/g)){ if(конец){ где.html = html.slice(где.от, index); где = где.род; continue; }
      const d = new Узел(tag); for(const [, k, v] of attrs.matchAll(/([\w-]+)="([^"]*)"/g)) d.a[k] = v; где.insertBefore(d, null); d.от = index + всё.length; if(tag !== 'img') где = d; } }
}
const движение = (id, кадры = [], как = {}) => ({id, снято: false, currentTime: 0, finished: new Promise(() => {}), cancel(){ this.снято = true; }, effect: {getKeyframes: () => кадры, getTiming: () => ({duration: как.duration || 400})}, кадры, как});
часть('лента по строкам', async () => { const r = {};
  const стол = () => { const m = мир(), c = m.ctx, S = [], feed = new Узел('div');
    m.документ.createElement = tag => new Узел(tag); c.landing = null;
    Object.assign(c, {$: (s, где) => где.querySelector(s), $$: (s, где) => где.querySelectorAll(s), stopLanding(){ S.push('полёт остановлен'); c.landing = null; }, me: 'я', id: 'a', destroyed: false, motion(){}, bounce(){}, CALM: 'ease', CLEAR: [], localRemovals: new Set(), host: {rise: {meet: f => { т.встреч += f === feed; }}}});
    const т = {c, S, feed, встреч: 0, ...взять(m, D.письма + D.строка + ';const несвежая=()=>stale;', ['lay', 'landed', 'aloft', 'несвежая'])}, {lay} = т; т.lay = (...x) => { try{ lay(...x); }catch(e){ S.push('сбой'); } }; т.ключи = () => feed.children.map(n => n._key || n.className); return т; };
  const строка = (k, что = '', внутри = '') => ['m' + k, '<div class="line" data-mid="' + k + '" title="' + что + '"><div class="bub">' + внутри + '<time></time></div></div>'];
  const фото = (...ids) => '<div class="mosaic">' + ids.map(i => '<img data-img="' + i + '">').join('') + '</div>';
  { const t = стол(), ряды = [['dСегодня', '<div class="day"></div>'], строка(1), строка(2), строка(3)]; t.lay(t.feed, ряды, true); const были = t.feed.children;
    t.lay(t.feed, [...ряды, строка(4)], false, false); const стали = t.feed.children; r['пришло новое'] = [t.ключи(), были.map((n, i) => n === стали[i])];
    t.lay(t.feed, [ряды[0], ряды[1], строка(2, 'прочитано'), ряды[3], строка(4)], false, false); const потом = t.feed.children; r['одна сменилась'] = [t.ключи(), потом.map((n, i) => n === стали[i]), потом[2].a.title];
    t.lay(t.feed, [ряды[0], ряды[1], ряды[3], строка(4)], false, false); r['одну удалили'] = [t.ключи(), t.feed.children.map(n => потом.includes(n))];
    t.lay(t.feed, [ряды[0], ряды[3], ряды[1], строка(4)], false, false); r['порядок сменился'] = t.ключи();
    t.lay(t.feed, [ряды[0], ряды[1]], true); r['чат открыт заново'] = [t.ключи(), t.feed.children.some(n => потом.includes(n))]; }
  { const t = стол(), запись = new Узел('div'); запись.className = 'queuedRecord'; t.lay(t.feed, [строка(1)], true); t.feed.insertBefore(запись, null); t.lay(t.feed, [строка(1), строка(2)], false, false); const до = t.ключи(), та = t.feed.children[2] === запись;
    t.lay(t.feed, [строка(1), строка(2)], true); r['запись в очереди — внизу, при открытии чата её ставит очередь'] = [до, та, t.ключи()]; }
  { const t = стол(); t.lay(t.feed, [['dВчера', '<div class="day"></div>'], строка(1), ['dСегодня', '<div class="day"></div>'], строка(2)], true); t.lay(t.feed, [['dВчера', '<div class="day"></div>'], строка(1), ['dСегодня', '<div class="day"></div>'], строка(2), ['dВчера', '<div class="day"></div>'], строка(3)], false, false); r['день повторился'] = t.ключи(); }
  { const t = стол(); t.lay(t.feed, [строка(1), строка('n5', '', фото('n5', 'n5_1')), строка('n8')], true); const [, было] = t.feed.children, снимки = было.querySelectorAll('img[data-img]'), x = движение('send-x'), y = движение('send-y'), h = движение('history-rise'), чужое = движение('другое');
    снимки.forEach(i => { i.a.src = 'blob:' + i.a['data-img']; }); было.querySelector('.mosaic').className = 'mosaic portraitLead'; x.currentTime = y.currentTime = 120; h.currentTime = 60; было.движения.push(h, чужое); было.querySelector('.bub').движения.push(x, y);
    const полёт = t.c.landing = {line: было, moves: [x, y]}; t.landed.set('m7', 'mn5'); t.lay(t.feed, [строка(1), строка(7, '', фото(7, 8)), строка('n8')], false, false);
    const стало = t.feed.children[1], новые = стало.querySelectorAll('img[data-img]'), ход = стало.querySelector('.bub').движения;
    r['доехало'] = [t.ключи(), стало !== было, новые.map((n, i) => [n === снимки[i], n.a['data-img'], n.a.src]), стало.querySelector('.mosaic').className, ход.map(a => [a.id, a.currentTime]), стало.движения.map(a => [a.id, a.currentTime]), полёт.moves[0] === ход[0] && полёт.moves[1] === ход[1], полёт.line === стало, стало.classList.contains('textArriving'), t.S]; }
  { const t = стол(); t.lay(t.feed, [строка(7, '', фото(7, 8))], true); const было = t.feed.children[0].querySelectorAll('img[data-img]'); было[1].a.src = 'blob:8'; t.lay(t.feed, [строка(7, 'подпись', фото(7, 8))], false, false); r['поправили подпись'] = t.feed.children[0].querySelectorAll('img[data-img]').map((n, i) => [n === было[i], n.a.src || '']); }
  { const t = стол(); t.lay(t.feed, [строка('n5', '', фото('n5', 'n5_1', 'n5_2'))], true); t.feed.children[0].querySelectorAll('img[data-img]').forEach(i => { i.a.src = 'x'; }); t.landed.set('m7', 'mn5'); t.lay(t.feed, [строка(7, '', фото(7, 8))], false, false); r['доехало не столько'] = t.feed.children[0].querySelectorAll('img[data-img]').map(n => n.a.src || ''); }
  { const t = стол(); t.lay(t.feed, [строка(1), строка(2)], true); t.S.length = 0; const a = движение('history-rise'), b = движение('message-arrive'), c = движение('другое'); t.feed.children[0].движения.push(a, c); t.feed.children[1].движения.push(b);
    t.lay(t.feed, [строка(1), строка(2, 'прочитано')], false, false); const тихо = [a.снято, t.S.length]; t.lay(t.feed, [строка(1), строка(2, 'прочитано'), строка(3)], false, true); r['новое появляется — прежнее движение кончено'] = [тихо, a.снято, t.feed.children[1].движения.map(x => x.снято), c.снято, t.S]; }
  { const t = стол(); t.lay(t.feed, [строка(1), строка(2)], true); const [, летит] = t.feed.children; t.aloft.add(летит); t.lay(t.feed, [строка(1, 'прочитано'), строка(2, 'прочитано')], false, false);
    const пока = [t.feed.children[1] === летит, t.несвежая(), t.feed.children[0].a.title, t.feed.children[1].a.title]; t.lay(t.feed, [строка(1, 'прочитано'), строка(2, 'прочитано')], true); пока.push(t.feed.children[1] === летит, t.feed.children.length); t.aloft.delete(летит); t.lay(t.feed, [строка(1, 'прочитано'), строка(2, 'прочитано')], false, false); r['строка в полёте'] = [пока, t.feed.children[1].a.title, t.встреч]; }
  { const круг = (k, ...ещё) => ['m' + k, '<div class="line" data-mid="' + k + '"><div class="bub"><p class="quote"></p><div class="roundBox"><button class="roundNote" data-note="' + k + '" title="' + k + '"><video></video></button>' + ещё.map(x => '<i class="' + x + '"></i>').join('') + '</div><time class="t' + k + '"></time></div></div>'];
    const t = стол(); t.lay(t.feed, [строка(1), круг('v3', 'roundTime', 'tmStop')], true); const ряд = t.feed.children[1], узел = ряд.querySelector('.roundNote'), ролик = ряд.querySelector('video'); ряд.classList.add('roundLanding'); t.landed.set('m70', 'mv3');
    t.lay(t.feed, [строка(1), круг(70, 'letters', 'roundTime')], false, false); const стало = t.feed.children[1], box = стало.querySelector('.roundBox');
    r['кружок доехал'] = [стало === ряд, стало.querySelector('.roundNote') === узел && узел.querySelector('video') === ролик, [узел.a['data-note'], узел.a.title, стало.a['data-mid']], box.children.map(x => x.className), стало.querySelector('.bub').children.map(x => x.className), стало.classList.contains('roundLanding'), t.ключи()];
    t.lay(t.feed, [строка(1), круг(70, 'letters', 'roundTime', 'пометка')], false, false); r['у кружка сменилось другое'] = [t.feed.children[1] === ряд, t.feed.children[1].querySelectorAll('.пометка').length]; }
  { const плашка = (что, моя, ...лица) => '<button class="react' + (моя ? ' mine' : '') + '" data-action="react:2:' + что + '" aria-pressed="' + !!моя + '" aria-description="' + лица.join() + '">' + лица.map(x => '<i class="ava" title="' + x + '"></i>').join('') + '</button>';
    const ряд = (час, ...плашки) => ['m2', '<div class="line" data-mid="2"><div class="bub"><p class="words"></p>' + (плашки.length ? '<div class="messageMeta"><div class="reactions">' + плашки.join('') + '</div><time>' + час + '</time></div>' : '<time>' + час + '</time>') + '</div></div>'];
    const t = стол(), шаг = {}, вид = () => { const row = t.feed.children[1], bub = row.querySelector('.bub'), time = row.querySelector('time');
      return [row === строка2, time === час && time.innerHTML, bub.children.map(x => x.className || x.tag), row.querySelectorAll('.react').map(x => [x.a['data-action'].slice(8), x.a['aria-pressed'], x.classList.contains('mine'), x.querySelectorAll('.ava').map(a => a.a.title).join()])]; };
    t.lay(t.feed, [строка(1), ряд('12:00')], true); const строка2 = t.feed.children[1], час = строка2.querySelector('time'), ставим = (...x) => { t.lay(t.feed, [строка(1), ряд(...x)], false, false); return вид(); };
    шаг['поставили'] = ставим('12:00', плашка('да', false, 'он')); const да = строка2.querySelector('.react'); шаг['и моя, и ещё одна'] = ставим('12:00', плашка('да', true, 'я', 'он'), плашка('нет', false, 'она')); шаг['плашка та же'] = строка2.querySelectorAll('.react').indexOf(да);
    шаг['поменялись местами'] = ставим('12:00', плашка('нет', false, 'она'), плашка('да', false, 'он')); шаг['первую сняли'] = ставим('12:01', плашка('да', false, 'он')); шаг['и это та же'] = строка2.querySelector('.react') === да; шаг['сняли всё'] = ставим('12:02'); r['реакция на месте'] = шаг; }
  { const висит = n => ['m2', '<div class="line" data-mid="2"><div class="bub' + (n ? ' moodOut' : '') + '"><img data-img="2"><time>12:00</time>' + (n ? '<div class="messageMeta out"><div class="reactions">' + Array.from({length: n}, (_, i) => '<button class="react" data-action="react:2:' + i + '"></button>').join('') + '</div></div>' : '') + '</div></div>'];
    const t = стол(); t.lay(t.feed, [висит(0)], true); const был = t.feed.children[0]; r['реакции под снимком'] = [2, 3, 0].map(n => { t.lay(t.feed, [висит(n)], false, false); const bub = t.feed.children[0].querySelector('.bub'); return [t.feed.children[0] === был, bub.classList.contains('moodOut'), bub.style.props['--hang'] || '', bub.children.map(x => x.className || x.tag)]; }); }
  out['лента'] = r; });

// ── рассыпание: пыль считает видеокарта, здесь — снимки, места, разговор с ней и запасной путь ──
часть('рассыпание', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, ход = [], слова = [], сняли = []; let поток = null, строки = [], день = null;
    const кусочек = tag => { const e = узел(tag); e.внутри = []; e.append = (...x) => { e.внутри.push(...x); }; e.getContext = () => null; e.querySelectorAll = () => [];
      e.animate = (кадры, как) => { const a = {кто: e.чей, с: кадры[0].transform || кадры[0].opacity, мс: как.duration}; a.finished = new Promise(да => { a.кончить = да; }); ход.push(a); return a; };
      e.transferControlToOffscreen = () => ({}); return e; };
    m.документ.createElement = кусочек; m.документ.addEventListener = (t, f) => { if(t === 'visibilitychange'){ m.видимость = f; m.свернуть = () => { m.документ.hidden = true; f(); }; } };
    Object.assign(c, {whenSeen: a => a, afterSeen: f => { f(); }, devicePixelRatio: 3, createImageBitmap: async x => ({чей: x.чей}), URL: {createObjectURL: () => 'blob:п', revokeObjectURL(){}},
      printOf: (el, box, k) => { const x = кусочек('canvas'); x.чей = el.чей; сняли.push([el.чей, box.left, box.top, box.width, box.height, k]); return x; },
      Worker: class { constructor(){ if(нач.безПотока) throw Error('нет'); поток = this; } postMessage(x){ слова.push(x); } terminate(){ слова.push('конец'); }}});
    const стена = (e, верх, высота, левый = 20, ширина = 200) => { e.верх = верх; e.getBoundingClientRect = () => ({left: левый, right: левый + ширина, width: ширина, top: e.верх, bottom: e.верх + высота, height: высота}); return e; };
    const строка = (mid, верх, высота = 40) => { const row = стена(кусочек('div'), верх, высота), bub = стена(кусочек('div'), верх, высота); row.чей = bub.чей = mid; row.dataset.mid = mid; row.querySelector = () => bub; row.bub = bub; return row; };
    const комната = стена(кусочек('main'), 0, 900, 0, 440), воздух = стена(кусочек('div'), 0, 900, 0, 440), лента = стена(кусочек('div'), 0, 900, 0, 440); лента.parentElement = комната; комната.querySelector = s => s === ':scope>.roomAir' ? воздух : null; день = стена(кусочек('div'), 60, 20); день.textContent = день.чей = 'Сегодня'; день.dataset = {};
    лента.querySelectorAll = s => s === '.day' ? [день] : s === '.line[data-mid]' ? строки : [день, ...строки]; лента.querySelector = () => null;
    const конец = new AbortController(), {wireDissolve, dustShift} = взять(m, D.пыль, ['wireDissolve', 'dustShift']), пыль = wireDissolve({signal: конец.signal, reduced: () => !!нач.тихо});
    const т = {m, c, ход, слова, сняли, лента, комната, пыль, dustShift, строка, поставить: x => { строки = x; }, скажет: x => поток.onmessage({data: x}), сломался: () => поток.onerror({preventDefault(){}}), слой: () => воздух.внутри.filter(x => !x.убран)[0] || null, показать: () => { m.документ.hidden = false; m.видимость(); }, конец,
      удалить(ids, стало, held){ const shot = пыль.capture(лента, ids, held); for(const row of строки) if(ids.map(String).includes(row.dataset.mid)) row.bub.isConnected = false; стало(); пыль.play(shot); return shot; }, день}; return т; };
  // Две строки из четырёх: верхняя съезжает вниз, нижняя стоит.
  const две = (нач = {}) => { const t = стол(нач), [a, b, c, d] = [t.строка('1', 100), t.строка('2', 140), t.строка('3', 180), t.строка('4', 220)]; t.поставить([a, b, c, d]);
    t.удалить([2, 3], () => { a.верх = 180; t.день.верх = 140; t.поставить([a, d]); }); return t; };
  const листы = t => t.слой() && t.слой().внутри.slice(1).filter(x => !x.убран).map(x => x.чей), лёг = x => typeof x === 'string' ? x : x.put ? ['снимок', x.put.id, x.put.shot.чей, x.put.left, x.put.top] : x.go ? ['пуск', x.go, x.lead] : x.size ? ['холст', x.size, x.scale] : x.stop ? 'бросить' : x.canvas ? 'сцена' : x;
  { const t = стол(), ряд = (...x) => x.map(([mid, верх]) => t.строка(mid, верх)), сдвиг = (rows, было) => t.dustShift(rows, new Map(было)).map(x => x[1]);
    const день = t.день; день.верх = 90; r['сдвиг'] = [сдвиг([день, ...ряд(['1', 140], ['2', 180], ['нов', 220])], [['Сегодня', 50], ['1', 110], ['2', 180]]), сдвиг(ряд(['5', 50], ['6', 90]), [['6', 50]]), сдвиг(ряд(['5', 50]), [])]; }
  { const t = две(), сняли = t.сняли, едут = t.ход.map(a => [a.кто, a.с, a.мс]), сразу = [листы(t), t.слова.map(лёг)]; await миг(); await миг(); const пуск = t.слова.map(лёг).slice(сразу[1].length);
    t.скажет({shown: 1}); const одна = листы(t); t.скажет({shown: 2}); const обе = [листы(t), !!t.слой()]; t.скажет({gone: 1}); const ещё = !!t.слой(); t.скажет({gone: 2}); await t.m.идти(2000); r['две из четырёх'] = {сняли, едут, сразу, пуск, 'пыль пошла': [одна, обе, ещё, !!t.слой()], 'сверх того': t.ход.length - едут.length}; }
  { const t = две(); await миг(); await миг(); await t.m.идти(699); const ждём = t.ход.length; await t.m.идти(1); const гаснут = t.ход.slice(ждём); гаснут.forEach(a => a.кончить()); await миг(); await миг(); r['сцена молчит'] = [гаснут.map(a => [a.кто, a.с, a.мс]), !!t.слой()]; }
  const погасли = async t => { await миг(); await миг(); const x = t.ход.filter(a => a.с === 1); const было = листы(t); x.forEach(a => a.кончить()); await миг(); await миг(); return [x.map(a => [a.кто, a.мс]), было, !!t.слой()]; };
  r['видеокарты нет'] = await погасли(две({безПотока: true}));
  { const t = две(); await миг(); await миг(); t.сломался(); r['поток сломался посреди дела'] = [t.слова.includes('конец'), ...await погасли(t)]; }
  const ничего = (нач, до) => { const t = стол(нач), a = t.строка('1', 100), b = t.строка('2', 140); let снято = 0; t.поставить([a, b]); if(до) до(t, a, b); try{ t.удалить([2], () => { a.верх = 140; t.поставить([a]); }, нач.held && {row: b, body: b.bub, clear(){ снято++; }, fly: () => null}); }catch(e){ return 'сбой'; } return [t.сняли.length, t.ход.length, !!t.слой(), снято]; };
  r['движений не просили'] = ничего({тихо: true, held: true}); r['страницы не видно'] = ничего({held: true}, t => { t.m.документ.hidden = true; });
  { const t = стол(), a = t.строка('1', -1950, 1900), b = t.строка('2', -50, 1900), c = t.строка('3', -60, 40), d = t.строка('4', 850, 40); t.поставить([a, c, b, d]); t.удалить([1, 2, 3, 4], () => t.поставить([])); r['выше полутора экранов и то, чего не видно'] = [t.сняли.map(x => x[0]), листы(t)]; }
  { const t = две(); await миг(); if(t.m.свернуть) t.m.свернуть(); r['свернули посреди дела'] = [!!t.слой(), t.слова.map(лёг).at(-1)]; }
  { const сцен = t => t.слова.filter(x => x.canvas).length, заранее = async (до, нач) => { const t = стол(нач); await (до || (() => {}))(t); return t; }, ряд = async (t, ...ms) => { const o = [сцен(t)]; for(const x of ms){ await t.m.идти(x); o.push(сцен(t)); } return o; };
    { const t = await заранее(t => t.пыль.soon()); r['готова заранее'] = await ряд(t, 1199, 1, 5000); t.пыль.soon(); r['готова заранее'].push(...await ряд(t, 2000)); }
    { const t = await заранее(t => { t.пыль.soon(); t.m.документ.hidden = true; }); const спит = await ряд(t, 3000); t.показать(); r['готова заранее: вернулись в приложение'] = [спит, await ряд(t, 1200)]; }
    r['готова заранее: незачем'] = [await ряд(await заранее(t => t.пыль.soon(), {тихо: true}), 3000), await ряд(await заранее(t => { t.пыль.soon(); t.конец.abort(); }), 3000)];
    { const t = две(); await миг(); await миг(); t.скажет({lost: true}); const сразу = [!!t.слой(), t.слова.at(-1)]; r['видеокарту забрали'] = [...сразу, await ряд(t, 1200)]; }
    { const t = две(); await миг(); await миг(); t.скажет({shown: 1}); t.скажет({shown: 2}); const было = t.ход.length, слой = t.слой(); t.пыль.melt(); const тает = t.ход.slice(было).map(a => [a.с, a.мс]); const видна = !!t.слой(); t.ход.at(-1).кончить(); await миг(); await миг(); r['вернули'] = [тает, видна, !!t.слой(), t.слова.map(лёг).at(-1)]; }
    { const t = стол(); t.пыль.melt(); r['вернули'].push(t.ход.length); } }
  out['рассыпание'] = r; });
// Снимок сообщения рисуем сами: узлы простые, вид и место им заданы, холст записывает, что на нём рисовали.
часть('снимок сообщения', async () => { const m = мир(), c = m.ctx, след = [];
  const ВИД = {display: 'block', visibility: 'visible', opacity: '1', scale: 'none', rotate: 'none', transform: 'none', backgroundColor: 'rgba(0, 0, 0, 0)', backgroundImage: 'none', boxShadow: 'none', clipPath: 'none', overflowX: 'visible', borderTopLeftRadius: '0px', borderTopRightRadius: '0px',
    borderBottomRightRadius: '0px', borderBottomLeftRadius: '0px', borderLeftWidth: '0px', borderTopWidth: '0px', content: 'none', color: 'белый', fontStyle: 'normal', fontWeight: '400', fontSize: '17px', fontFamily: 'шрифт', letterSpacing: 'normal', fontVariantNumeric: 'normal', textDecorationLine: 'none', objectFit: 'cover'};
  class Матрица { constructor(){ Object.assign(this, {a: 1, b: 0, c: 0, d: 1, e: 0, f: 0}); } get isIdentity(){ return this.a === 1 && this.d === 1; } rotateSelf(){ return this; } scaleSelf(x, y){ this.a *= x; this.d *= y; return this; } multiplySelf(t){ this.a *= t.a; this.d *= t.d; return this; } static fromMatrix(t){ return Object.assign(new Матрица(), t); } }
  c.DOMMatrix = Матрица; c.Path2D = class { roundRect(...x){ this.где = x; } rect(...x){ this.где = x; } addPath(){} arc(){} }; c.getComputedStyle = (el, часть) => ({...ВИД, ...(часть ? el[часть] : el.вид)});
  const слово = (text, left, top, влезает) => ({nodeType: 3, data: text, left, top, влезает});                    // буква — десять точек, строка — двадцать
  m.документ.createRange = () => { let n, a, b; const куски = () => { const out = []; for(let i = Math.floor(a / n.влезает); i * n.влезает < b; i++){ const с = Math.max(a, i * n.влезает), по = Math.min(b, (i + 1) * n.влезает); if(по > с) out.push({left: n.left + (с - i * n.влезает) * 10, top: n.top + i * 20, bottom: n.top + i * 20 + 20, width: (по - с) * 10, height: 20}); } return out; };
    return {setStart(x, i){ n = x; a = i; }, setEnd(x, i){ b = i; }, selectNodeContents(x){ n = x; a = 0; b = x.data.length; }, getClientRects: куски, getBoundingClientRect: () => куски()[0] || {width: 0}}; };
  const эл = (tag, [left, top, width, height], вид = {}, дети = [], ещё = {}) => ({nodeType: 1, tagName: tag, вид, childNodes: дети, getBoundingClientRect: () => ({left, top, width, height, right: left + width, bottom: top + height}), ...ещё});
  const холст = {globalAlpha: 1, save(){}, restore(){}, scale(x, y){ след.push(['крупность', x]); }, translate(x, y){ след.push(['место', x, y]); }, transform(){}, clip(){}, measureText: () => ({fontBoundingBoxAscent: 12, fontBoundingBoxDescent: 4}), fill(p){ след.push(['подложка', this.fillStyle, p.где]); }, fillText(t, x, y){ след.push(['текст', this.fillStyle, t, x, y]); }, fillRect(){}, stroke(){}, drawImage(el, ...x){ след.push(['фото', ...x]); }};
  m.документ.createElement = tag => { const e = узел(tag); e.getContext = () => холст; return e; };
  const фото = эл('IMG', [30, 210, 100, 100], {}, [], {naturalWidth: 400, naturalHeight: 200, complete: true}), едет = эл('IMG', [140, 210, 100, 100], {}, [], {naturalWidth: 0, naturalHeight: 0, complete: false});
  const bub = эл('DIV', [20, 200, 240, 160], {backgroundColor: 'синий', borderTopLeftRadius: '18px'}, [фото, едет, эл('P', [30, 320, 60, 40], {color: 'жёлтый'}, [слово('привет всем', 30, 320, 7)]), эл('B', [0, 0, 9, 9], {display: 'none'}, [слово('спрятано', 0, 0, 9)])],
    {'::after': {content: '""', width: '12px', height: '16px', position: 'absolute', left: '230px', top: '144px', backgroundColor: 'хвостик'}});
  const {printOf} = взять(m, D.снимок, ['printOf']), лист = printOf(bub, {left: 12, top: 198, width: 256.4, height: 170}, 3);
  out['снимок сообщения'] = {размер: [лист.width, лист.height], начало: след.slice(0, 2), подложка: след.filter(x => x[0] === 'подложка').map(x => x.slice(1)), фото: след.filter(x => x[0] === 'фото').map(x => x.slice(1)), текст: след.filter(x => x[0] === 'текст').map(x => x.slice(1))}; });

// ── папки: назад ровно на шаг ──
часть('папки: шаг назад', async () => { const r = {};
  const стол = () => { const m = мир(), c = m.ctx, L = [], ушло = [], лист = (имя, есть) => { const e = узел(имя); e.matches = s => s === (имя === 'меню' ? '.fd-context' : имя === 'редактор' ? '.fd-editor' : '.fd-sheet'); e.querySelector = s => есть[s] || null; return e; }, встал = (имя, есть = {}) => { L.push(имя); c.editor = null; c.session = {signal: null, abort(){}}; return c.overlay = лист(имя, есть); };
    Object.assign(c, {overlay: null, editor: null, session: null, busy: false, base: [], origin: null, owner: null, layout: {set inert(v){ L.push('закрыто'); }}, focusId: 'all', active: () => [], byId: () => ({id: 'п', types: [], include: [], exclude: []}),
      fresh: () => ({types: [], include: [], exclude: []}), manage: () => встал('папки', {'.fdOrder': {}}), importer: () => встал('код', {'.fdCode': {value: ''}}), layer: () => { const e = встал('редактор'); L.pop(); return e; },
      motion(){}, commit(){}, title(){}, face(){}, icon(){}, haptic(){}, esc, openFolderEditor: o => { L.push('редактор ' + o.mode); return {back: o.back}; }, execute: f => f(), errorText(){}, refresh: async () => {},
      request: async () => ({folder: {types: [], include: [], exclude: []}, folderId: 'н'}), clearOut: (e, куда, {own, body}) => ушло.push([куда, own, body === e ? 'весь слой' : body === e.firstElementChild ? 'лист' : '?'])});
    return {c, L, ушло, встал, ...взять(m, D.папки, ['back', 'dispatch', 'close'])}; };
  const ход = f => { const t = стол(); f(t); return t.L; };
  r['новая'] = ход(t => { t.c.manage(); t.dispatch('create'); t.back(); t.back(); });
  r['правка'] = ход(t => { t.c.manage(); t.dispatch('change:п'); t.back(); t.back(); });
  r['по коду'] = ход(t => { t.c.manage(); t.dispatch('import'); t.back(); t.back(); });
  { const t = стол(); t.c.manage(); t.dispatch('import'); t.c.overlay.querySelector('.fdCode').value = 'КОД'; t.c.byId = () => null; t.dispatch('preview'); await миг(); await миг(); t.back(); const поле = t.c.overlay && t.c.overlay.querySelector('.fdCode'); t.back(); t.back(); r['по коду, посмотрел папку'] = [t.L, поле && поле.value]; }
  r['из меню вкладки'] = ход(t => { t.встал('меню'); t.dispatch('create'); t.back(); });
  r['закрыли — путь забыт'] = ход(t => { t.c.manage(); t.dispatch('create'); t.close(); t.встал('меню'); t.dispatch('create'); t.back(); });
  r['идёт сохранение'] = ход(t => { t.c.manage(); t.dispatch('create'); t.c.busy = true; t.back(); t.c.editor.back(); });
  r['уходят'] = ['меню', 'папки', 'редактор'].map(имя => { const t = стол(); t.встал(имя); t.close(); return [...t.ушло, t.c.overlay]; });
  out['шаг назад'] = r; });

// ── меню скрепки ──
часть('скрепка', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], K = [], узлы = new Map(); const $ = s => { if(!узлы.has(s)) узлы.set(s, узел(s)); return узлы.get(s); };
    for(const s of ['.upload', '.camera']) $(s).click = () => { L.push(s); };
    Object.assign(c, {$, $$: () => [узел('b')], modal: нач.лист || '', editing: null, rec: {active: () => !!нач.запись}, attachment: null, ResizeObserver: class { observe(){} disconnect(){} }, icon: g => g, motion: () => null, focusedNode: () => null,
      btn: (act, label) => { K.push([act, label]); return ''; }, dialog: (вид, имя) => { c.modal = вид; L.push(вид + ' «' + имя + '»'); }, closeOverlay(){ c.modal = ''; L.push('закрыто'); }, haptic: (k, i) => { L.push(i ? k + ':' + i : k); }, host: {onPick: вид => { L.push('сейчас ' + вид); }}});
    $('.plus').closest = () => узел('footer');
    return {c, L, K, $, ...взять(m, D.отклик + D.скрепка, ['openAttach', 'пункт'])}; };
  { const t = стол(); t.openAttach(); r['меню'] = [t.L, t.K]; t.openAttach(); r['второй раз'] = t.L.length; }
  { const t = стол({запись: true}); t.openAttach(); r['идёт запись'] = t.L; }
  r['пункты'] = ['photos', 'camera', 'docs', 'audioFile'].map(a => { const t = стол({лист: 'attachment'}); t.пункт(a); const i = t.$(t.L.at(-1)); return [...t.L, i.multiple, i.accept]; });
  { const t = стол({лист: 'другой'}); t.пункт('photos'); r['меню уже закрыто'] = t.L; }
  const тянем = (...ys) => { const t = стол(); t.openAttach(); t.L.length = 0; const g = t.$('.attachGrip'), e = (y, i, type) => ({pointerId: 1, isPrimary: true, button: 0, clientY: y, timeStamp: i * 400, type});
    g.onpointerdown(e(0, 0)); ys.forEach((y, i) => g.onpointermove(e(y, i + 1))); g.onpointerup(e(ys.at(-1), ys.length, 'pointerup')); return t.L; };
  r['ручка'] = [тянем(20, 40), тянем(30, 60), тянем(60, 30)];
  out['скрепка'] = r; });

// ── выбрать сообщения, удалить у всех и у себя, поделиться ──
часть('удаление', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], S = new Map(), узлы = new Map(), ходы = [], создано = [], U = s => { if(!узлы.has(s)) узлы.set(s, узел(s)); return узлы.get(s); };
    for(let i = 1; i <= 30; i++) S.set(i, {id: i, author: i === 9 ? 'он' : 'я', ts: 0, text: 'т' + i, ...(i === 12 ? {folder: {}} : {})});
    const ряды = [...S.keys()].map(k => { const row = узел('ряд'); row.dataset.mid = String(k); row.insertAdjacentHTML = () => { row.метка = узел('метка'); row.метка.remove = () => { row.метка = null; }; }; return row; }), цифра = узел('i');
    m.документ.createElement = tag => { const e = узел(tag); e.lastElementChild = узел('знак'); создано.push(e); return e; }; U('.batchHead').hidden = U('.batch').hidden = true;
    const видно = () => t.messages({id: 'a', messages: [...S.values()]}).filter(x => !x.deleted && !t.localRemovals.has(x.id)), пробелы = () => { const есть = видно().map(x => x.id); return [...S.keys()].filter(k => !есть.includes(k)).join(); };
    Object.assign(c, {id: 'a', me: 'я', modal: '', busy: false, sending: false, rec: null, editing: null, reply: null, nonce: '', fileDraft: null, menu: нач.меню ? {scene: {isConnected: true}} : null, menuExit: '', destroyed: false, sceneGeneration: 1, marked: new Set(нач.выбраны || []), history: new Map(), storage: new Map(), root: {clientHeight: 800},
      room: () => ({id: c.id, messages: [...S.values()], since: {я: 0}}), get: id => ({name: id}), now: () => '', summary: x => x.text || '', reduced: () => !нач.движение, CALM: 'плавно', CLEAR: [{opacity: 0}, {opacity: 1}], blend: (a, b, k) => a + (b - a) * k, calmAt: x => x,
      $: (s, el) => s === '.pickMark' ? el.метка || null : s === '.batchHead .pinNum>span' ? {get textContent(){ return цифра.textContent; }, firstElementChild: цифра} : /^\.feed \[data-mid/.test(s) ? ((нач.альбом || []).includes(+s.match(/\d+/)[0]) ? 'альбом' : null) : U(s),
      $$: (s, el) => s === '.feed>.line' ? ряды : s === '.mosaic [data-img]' ? нач.альбом.map(k => ({dataset: {img: String(k)}})) : s === '[data-action=shareMany],[data-action=forwardMany]' ? [U('поделиться'), U('переслать')] : s === '.line[data-mid],.day' ? нач.лента ? нач.лента(t) : [] : [],
      btn: (act, label) => '[' + act + '|' + label + ']', rollNum: (el, n) => { цифра.textContent = n; }, motion: (el, frames, ms) => { ходы.push([el.имя, frames, ms]); return {finished: Promise.resolve(), cancel(){}}; }, soft: () => ({finished: Promise.resolve()}), seeOut: () => { L.push('плашка ушла'); }, afterSeen: f => { f(); }, wireMenu(){}, gestures: {reset(){}},
      closeAttach(){}, presence: {idle(){}}, haptic: k => { L.push(k || 'щелчок'); }, announce: x => { L.push('«' + x + '»'); }, fail: e => { L.push('ошибка: ' + e.message); }, paint: () => { L.push('лента без ' + пробелы()); }, refreshList(){}, renderRef(){}, fit(){}, holdRow(){}, remember(){}, swapRows: html => { L.push('меню: ' + html); }, корзина: html => { L.push('корзина: ' + html); }, повернуть: on => { L.push(on ? 'режим' : 'режим кончился'); },
      closeOverlay(){ c.modal = ''; L.push('лист закрыт'); }, farewell: () => { c.поднято = true; return 'поднятое'; }, gallery: {active: () => !!нач.фото}, dissolve: {warm(){}, soon(){}, melt(){ L.push('пыль тает'); }, capture: (f, ids, held) => { L.push('снимок ' + ids + (held ? ', ' + held : '')); return ids.join(); }, play: x => { L.push('рассыпать ' + x); }},
      confirm: (...x) => { L.push(x.slice(0, 2).join(' — ')); }, ask: x => { L.push('вопрос: ' + x.text + ' ' + x.keys.map(k => k[0])); }, getUrl: async f => 'u:' + f.name, fetch: async u => ({blob: async () => new Blob([u])}), shareOut: async (files, text) => { L.push(['делимся', files.map(f => f.name), text]); return (нач.поделились || []).shift(); },
      act: async (op, x) => { if(c.busy) return; const ids = x.ids || (x.id ? [x.id] : []); L.push(op + ' ' + (x.room && x.room !== c.id ? 'в ' + x.room + ': ' : '') + (ids.length ? ids + ', своих ' + t.localRemovals.size : x.before)); if(нач.ждёт) await нач.ждёт; if(нач.отказ || op === 'undelete' && нач.поздно) throw Error('нет'); for(const k of ids) S.get(k).deleted = op !== 'undelete'; if(op === 'undelete') c.paint(); if(op === 'clearHistory'){ c.sceneGeneration++; c.room = () => ({id: 'a', messages: [], since: {я: x.before}}); U('.entry').value = ''; } return {ok: true}; },
      service: {act: async x => { L.push(x.op + ' ' + x.room + ' ' + x.ids); if(нач.отказ) throw Error('нет'); }}});
    const t = {m, c, L, S, U, ряды, ходы, создано, пробелы, отмечены: () => [...c.marked].join(), ...взять(m, D.выбор + '\nfunction turnPick(on){повернуть(on)}\nconst режим=()=>picking,мимо=()=>pickMoves;' + (нач.корзина ? '' : '\nfunction openErase(html){корзина(html)}'),
      ['askErase', 'confirmErase', 'localRemovals', 'heldFiles', 'messages', 'undoBack', 'flushUndo', 'togglePick', 'selectRange', 'renderPick', 'clearPick', 'dropPick', 'режим', 'sharePicked', 'shareReady', 'askClearHistory', 'clearHistory', 'shutErase', 'letBack', 'keyMenu'])};
    t.кнопки = () => ['[data-action=eraseMany]', 'поделиться', 'переслать'].map(s => !U(s).disabled); t.да = async у_меня => { await t.confirmErase(у_меня).catch(e => { L.push('сбой: ' + e.message); }); }; t.плашка = () => (создано.at(-1)?.innerHTML || 'нет').replace(/<svg.*<\/svg>/, ''); return t; };
  // удаление
  { const t = стол(); t.askErase(1); t.askErase(9); t.S.get(3).deleted = true; t.askErase(3); const u = стол({выбраны: [1, 2]}); u.askErase(); u.c.marked.add(9); u.askErase(); u.c.marked.clear(); u.askErase(); r['вопрос'] = [t.L, u.L]; }
  { const t = стол(); t.askErase(1); t.L.length = 0; const идёт = t.да(); const сразу = t.L.slice(); await идёт; r['у всех'] = [сразу, t.L.slice(сразу.length), t.localRemovals.size]; }
  { const t = стол({выбраны: [1, 2, 3]}); t.askErase(); await t.да(); const u = стол({альбом: [4, 5, 6, 7], меню: true}); u.askErase(5); u.L.length = 0; await u.да(); r['несколько и альбом'] = [t.L.find(x => /^deleteMany/.test(x)), t.отмечены(), u.L, u.c.menuExit]; }
  { const t = стол({отказ: true}); t.askErase(1); await t.да(); r['сервер отказал'] = [t.L.slice(-4), t.localRemovals.size]; }
  { const t = стол({выбраны: [1, 2]}); t.askErase(); t.S.get(2).deleted = true; await t.да(); const u = стол({меню: true}); u.askErase(1); u.c.id = 'b'; await u.да(true); const в = стол(); в.askErase(9); await в.да(); r['список сменился'] = [t, u, в].map(x => x.L.slice(1)); }
  { const t = стол({выбраны: [1, 2]}); t.askErase(); await t.да(true); const сразу = t.L.splice(0).slice(1), плашка = t.плашка(); await t.m.идти(4999); const рано = t.L.length; await t.m.идти(1); await миг(); r['у себя'] = [сразу, плашка, рано, t.L, t.пробелы()]; }
  { const t = стол(), счёт = async (...ids) => { ids.forEach(k => t.c.marked.add(k)); t.askErase(); await t.да(true); return t.плашка().replace(/.*<span>(.*?)<\/span>.*/, '$1'); }; r['счёт'] = [await счёт(1), await счёт(2, 3, 4, 5, 6)]; }
  { const t = стол(); t.askErase(1); await t.да(true); t.L.length = 0; t.undoBack(); await t.m.идти(9000); r['у себя, но передумал'] = [t.L, t.пробелы()]; }
  { const t = стол({отказ: true}); t.askErase(1); await t.да(true); t.L.length = 0; await t.m.идти(5000); await миг(); r['у себя, а сервер отказал'] = [t.L, t.пробелы()]; }
  { const t = стол(); t.askErase(1); await t.да(true); t.askErase(2); t.L.length = 0; await t.да(true); await миг(); r['удаляет дальше, не дожидаясь'] = [t.L.filter(x => /deleteMine|плашка/.test(x)), t.пробелы()]; }
  { let встало = false; const строка = (mid, было, стало) => ({имя: 'ряд ' + mid, dataset: {mid}, getBoundingClientRect: () => { const top = встало ? стало : было; return {top, bottom: top + 40}; }});
    const t = стол({лента: () => встало ? [строка('1', 0, 100), строка('2', 0, 140), строка('3', 140, 180)] : [строка('1', 100, 100), строка('3', 140, 180)]}); t.c.paint = () => { встало = true; }; t.letBack(); r['вернулось на место'] = t.ходы.map(([кто, [с], мс]) => [кто, с.transform ?? с.opacity, мс]); const тает = t.L.splice(0); t.letBack(); r['пыль под вернувшимся'] = [тает, t.L]; }
  { const t = стол({выбраны: [1], корзина: true, движение: true}), место = (s, left, top, width, height) => { t.U(s).getBoundingClientRect = () => ({left, top, width, height}); }; место('.roomAir', 0, 0, 440, 900); место('.batch [data-action=eraseMany]', 16, 840, 44, 44); t.U('.batch [data-action=eraseMany]').offsetWidth = 44; Object.assign(t.U('.mmRows'), {offsetWidth: 250, offsetHeight: 96, getAnimations: () => []});
    const края = ([кто, кадры, мс]) => [кто, ...[кадры[0], кадры.at(-1)].map(k => [k.left, k.top, k.width, k.height]), мс]; t.askErase(); const туда = края(t.ходы[0]), лист = t.c.modal; место('.pkPlate', 16, 788, 250, 96); t.ходы.length = 0; const видна = () => t.U('.batch [data-action=eraseMany]').style.visibility, спрятана = видна(); t.shutErase(); await миг(); r['корзина'] = [туда, лист, края(t.ходы.find(x => x[0] === '.pkPlate')), спрятана, видна()]; }
  { const t = стол({движение: true}), key = t.U('ключ'), stage = t.U('.pvStage'), меню = []; key.isConnected = true; key.getBoundingClientRect = () => ({left: 380, top: 20, width: 44, height: 44}); stage.getBoundingClientRect = () => ({left: 0, top: 0, width: 440, height: 900}); Object.assign(t.U('.mmRows'), {offsetWidth: 250, offsetHeight: 96, getAnimations: () => []});
    const раскрыть = () => { const выбрали = [], it = t.keyMenu({pick: x => { выбрали.push(x); }, key, stage, label: 'Ещё', sign: '', rows: ''}); return [it, выбрали]; }, тык = (it, row, мимо) => it.scene.шлю('click', {target: {closest: s => s === '[data-row]' ? (row ? {dataset: {row}} : null) : мимо ? null : узел('плашка')}}), место = k => [k.left, k.top, k.width, k.height];
    const [it, выбрали] = раскрыть(), растёт = [место(t.ходы[0][1][0]), место(t.ходы[0][1].at(-1))]; тык(it, 'find'); тык(it, 'save'); const [ещё, мимо] = раскрыть(); тык(ещё, '', false); const открыто = ещё.isOpen; тык(ещё, '', true); r['меню у фото'] = [растёт, выбрали, it.isDone, открыто, ещё.isOpen, ещё.isDone, мимо]; }
  // «Отмена» после «у всех»
  { const t = стол(); t.S.get(1).file = {id: 'ф1'}; t.askErase(1); await t.да(); const плашка = t.плашка(), держим = [...t.heldFiles]; t.L.length = 0; t.undoBack(); await миг(); await миг(); const вернулось = [t.L.slice(), t.пробелы(), [...t.heldFiles]]; await t.m.идти(9000); r['у всех, но передумал'] = [плашка, держим, ...вернулось, t.L.length - вернулось[0].length]; }
  { const t = стол(); t.S.get(1).file = {id: 'ф1'}; t.askErase(1); await t.да(); t.L.length = 0; await t.m.идти(4999); const рано = t.L.length; await t.m.идти(1); await миг(); r['у всех, срок вышел'] = [рано, t.L, t.пробелы(), [...t.heldFiles]]; }
  { let ответить; const t = стол({ждёт: new Promise(да => { ответить = да; })}); t.askErase(1); const идёт = t.да(); await миг(); t.L.length = 0; t.undoBack(); await миг(); const ждём = t.L.slice(); ответить(); await идёт; await миг(); await миг(); r['передумал раньше ответа'] = [ждём, t.L, t.пробелы()]; }
  { const t = стол({поздно: true}); t.askErase(1); await t.да(); t.L.length = 0; t.undoBack(); await миг(); await миг(); await миг(); r['передумал, а уже поздно'] = [t.L, t.пробелы()]; }
  { const t = стол(); t.askErase(1); await t.да(); t.L.length = 0; t.c.id = 'b'; t.undoBack(); await миг(); await миг(); r['передумал в другом чате'] = t.L; }
  { const t = стол(); t.askErase(1); await t.да(); t.askErase(2); t.L.length = 0; await t.да(); await t.m.идти(5000); r['у всех, одно за другим'] = [t.L.filter(x => /delete|плашка/.test(x)), t.пробелы()]; }
  { const t = стол(); t.c.busy = true; t.askErase(1); t.L.length = 0; const идёт = t.да(); await миг(); const занят = t.L.filter(x => /delete/.test(x)).length; await t.m.идти(200); t.c.busy = false; await t.m.идти(50); await идёт; r['чат был занят'] = [занят, t.L.filter(x => /delete/.test(x)), t.пробелы()]; }
  { const t = стол({фото: true}), куда = []; for(const s of ['.pvStage', '.roomAir']) t.U(s).append = () => { куда.push(s); }; t.askErase(1); await t.да(); const u = стол(); for(const s of ['.pvStage', '.roomAir']) u.U(s).append = () => { куда.push(s); }; u.askErase(1); await u.да(); r['плашка над фото'] = куда; }
  // выбор
  { const t = стол({альбом: [21, 22, 23]}); for(let i = 1; i <= 19; i++) t.togglePick(i); t.L.length = 0; t.togglePick(22); const альбом = [t.c.marked.size, t.L.slice()]; t.togglePick(20); t.togglePick(24); const край = [t.c.marked.size, t.L.slice(-2)]; for(let i = 1; i <= 3; i++) t.togglePick(i); t.togglePick(23); const вошёл = [t.c.marked.size, t.c.marked.has(21)]; t.togglePick(21); r['не больше двадцати'] = [альбом, край, вошёл, t.c.marked.size]; }
  { const t = стол(); t.togglePick(1); const один = [t.режим(), t.кнопки()]; t.togglePick(1); const пусто = [t.режим(), t.кнопки(), t.отмечены()]; t.togglePick(12); const папка = t.кнопки(); t.togglePick(2); t.S.get(2).deleted = true; t.renderPick(); const ушло = t.отмечены(); t.clearPick(); r['режим'] = [один, пусто, папка, ушло, t.режим(), t.отмечены(), t.L]; }
  { const t = стол(); t.togglePick(5); const метка = !!t.ряды[4].метка, ряд = t.ряды[4].classList.contains('isPicked'); t.dropPick(); r['чат сменили'] = [метка, ряд, t.режим(), !!t.ряды[4].метка, t.ряды[4].classList.contains('isPicked'), t.U('.batchHead').hidden]; r['чат сменили: выбрано'] = t.отмечены(); }
  { const t = стол(); t.togglePick(5); t.L.length = 0; const ведут = t.selectRange(6), видны = () => t.ряды.filter(x => x.classList.contains('isPicked')).map(x => +x.dataset.mid).join(); ведут.move(6); ведут.move(9); const вниз = [видны(), t.отмечены()]; ведут.move(7); const назад = видны(); ведут.end(); const стало = t.отмечены();
    const снимают = t.selectRange(5); снимают.move(7); const снято = видны(); снимают.end(true); const оборвали = [снято, t.отмечены(), видны()], много = t.selectRange(8); t.L.length = 0; много.move(29); много.move(30); много.end(); r['палец ведут'] = [вниз, назад, стало, оборвали, [t.c.marked.size, t.L]]; }
  { const t = стол({выбраны: [2, 1], поделились: ['again', undefined]}); t.S.get(1).file = {name: 'ф1', mime: 'image/jpeg'}; await t.sharePicked(); const раз = [...t.L, 'выбрано ' + t.отмечены()]; t.L.length = 0; await t.shareReady(); await t.shareReady(); const u = стол({выбраны: [1, 12]}); await u.sharePicked(); r['поделиться'] = [раз, t.L, u.L]; }
  { const t = стол(); t.togglePick(1); t.U('.entry').value = 'набрано'; t.L.length = 0; t.askClearHistory(); t.c.modal = 'confirm'; await t.clearHistory(30); r['очистить чат'] = [t.L, t.U('.entry').value, t.режим()]; }
  // удалил другой
  const чужое = (нач = {}) => { const m = мир(), L = [], c = m.ctx; m.документ.hidden = !!нач.спрятана;
    Object.assign(c, {room: () => ({}), reset: false, recent: {id: 'a'}, id: 'a', modal: нач.лист || '', leaving: false, profile: {active: () => !!нач.профиль}, themes: {active: () => false}, reduced: () => false, hub: {page: () => нач.вкладка || 'chats'},
      messages: () => [{id: 1, deleted: true}, {id: 2, deleted: true}, {id: 3}, {id: 4, deleted: true}], localRemovals: new Set([2]), $: () => null, $$: () => [1, 2, 3].map(k => ({dataset: {mid: String(k)}})), dissolve: {capture: (f, ids) => { L.push([...ids]); return 'снимок'; }}});
    return [взять(m, 'function чужое(){\n' + D.чужое + '\nreturn remote}', ['чужое']).чужое() || null, L]; };
  r['удалил другой'] = чужое(); r['удалил другой, а чата не видно'] = [чужое({спрятана: true}), чужое({лист: 'media'}), чужое({профиль: true}), чужое({вкладка: 'calls'})].map(x => x[1].length);
  out['удаление'] = r; });

// ── страницу свернули, раздел закрыли, открыли другой чат ──
часть('ушли', async () => { const r = {};
  const стол = (запись, играет) => { const m = мир(), L = [], слово = x => () => { L.push(x); }, пусто = () => {}, дела = {};
    Object.assign(m.ctx, {type: f => f ? f.voice ? 'voice' : f.mime.split('/')[0] : '', me: 'я', messages: r => r.messages, db: {rooms: [{id: 'a', messages: [{id: 1, file: {id: 'ф'}}]}]},
      playback: {current: () => играет ? {file: играет, media: {matches: s => s === 'video' && !играет.voice && играет.mime.startsWith('video'), pause: слово('картинка встала')}} : null}, bind: (где, что, f) => { дела[что] = f; }, poll: слово('спросить'), readLast: слово('прочитано'), flushUndo: слово('удалённое — на сервер'), profile: {pause: слово('профиль встал')}, stopTrack: слово('звук встал'),
      rec: запись && {active: () => true, cancel: слово('запись брошена'), rest: слово('запись отложена')}, destroyed: false, endPreview: пусто, unsent: new Map(), forgetRecording: пусто, forgetLetter: пусто, leaveTray: пусто,
      attachment: null, leaving: null, host: {}, sequence: 0, unsub: null, service: {dispose: слово('связь закрыта')}, reloadTimer: 0, notimer: 0, release: пусто, resetPages: пусто, storage: new Map(), history: new Map(), events: new AbortController(), root: узел('root'),
      pinShown: 1, pinAim: 1, trail: [1], pinQuiet: false, quickKey: пусто, $: () => null});
    const {teardown, watchPins, можно} = взять(m, D.ушли, ['teardown', 'watchPins', 'можно']), было = () => L.splice(0);
    return {можно: (file, on) => { m.документ.hidden = !on; return можно.canPlay('a', file && {id: 1, file: {id: 'ф', ...file}}); }, закрыть: () => { teardown(); return было(); }, открыть: () => { watchPins({addEventListener(){}}); return было(); }, видна: on => { m.документ.hidden = !on; дела.visibilitychange(); return было(); }}; };
  { const t = стол(); r['свернули'] = [t.видна(false), t.видна(true), стол(true).видна(false)]; }
  { const РОЛИК = {mime: 'video/mp4'}, ЗВУК = {mime: 'audio/mpeg'}, ГОЛОС = {mime: 'video/mp4', voice: true}; r['и в фоне'] = [[РОЛИК, ЗВУК, ГОЛОС].map(f => стол(null, f).видна(false).at(-1)), [РОЛИК, ЗВУК, ГОЛОС].map(f => [стол().можно(f, false), стол().можно(f, true)]), [РОЛИК, ГОЛОС, null].map(f => стол(null, f).можно(null, false))]; }
  { const t = стол(); r['закрыли раздел'] = [t.закрыть(), t.закрыть()]; }
  r['открыли другой чат'] = стол().открыть();
  out['ушли'] = r; });

// ── переслать: плашка над полем, сперва написанное, за ним пересланное; несколько чатов сразу ──
часть('пересылка', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], узлы = new Map(), создано = [], U = s => { if(!узлы.has(s)) узлы.set(s, узел(s)); return узлы.get(s); }, письмо = (id, author, text, ещё = {}) => ({id, author, text, ts: id, ...ещё}), чат = (id, messages = []) => ({id, messages, members: ['я', 'к' + id], since: {я: 0}}), фото = id => ({id, name: id, mime: 'image/jpeg'});
    m.документ.createElement = tag => { const e = узел(tag); e.getContext = () => ({drawImage(){}}); создано.push(e); return e; };
    Object.assign(c, ТИХО(), {id: 'a', me: 'я', db: {rooms: [чат('a', [письмо(1, 'я', 'раз'), письмо(2, 'он', 'два'), письмо(3, 'я', '', {file: фото('ф3'), album: 'к'}), письмо(4, 'я', '', {file: фото('ф4'), album: 'к'}), письмо(5, 'он', 'чужие слова', {forwarded: true, from: 'третий'}), письмо(6, 'он', '', {folder: {}}), письмо(7, 'я', '', {deleted: true})]), чат('b'), ...Array.from({length: 11}, (_, i) => чат('ч' + i))], users: []},
      room: () => c.db.rooms.find(x => x.id === c.id), history: new Map(), storage: new Map([['a', {text: 'черновик а'}], ['b', {text: 'черновик б', reply: 9}]]), get: id => ({name: 'Имя-' + id}), title: x => 'чат ' + x.id, type: f => f ? 'image' : '', summary: x => x.text || 'Фото', icon: x => '(' + x + ')', esc, ell: x => '<small>' + x + '</small>', btn: (a, l, t) => '[' + a + '|' + l + '|' + t + ']', ib: (a, l) => '[' + a + '|' + l + ']', group: () => false,
      modal: '', menu: null, busy: false, sending: false, editing: null, reply: null, nonce: '', fileDraft: null, destroyed: false, sceneGeneration: 1, sequence: 1, pendingSync: false, sendOrigin: null, blobUrls: new Map([['ф4', 'blob:было']]), rec: null, marked: new Set(), presence: {idle(){}}, rememberSend: () => null, root: узел('root'), URL: {createObjectURL: b => 'blob:' + b.имя, revokeObjectURL(){}},
      $: s => U(s), $$: () => [], CALM: '', CLEAR: [], motion: () => null, seeOut(){}, afterSeen: f => f(), requestAnimationFrame: f => { f(); return 1; }, closeOverlay(){ L.push('лист закрыт'); }, showRoom: rid => { L.push('открыт ' + rid); c.id = rid; }, renderRef(){}, fit(){}, holdRow(){}, paint(){}, bottom(){}, refreshList(){}, remember: () => { L.push('черновик'); }, syncPending(){}, haptic: k => { L.push(k || 'щелчок'); }, announce: t => { L.push('«' + t + '»'); }, ask: x => { L.push([x.title, x.text, x.keys.map(k => k.slice(0, 2).join('|'))]); }, uid: () => 'имя' + ++t.n, fail: e => { L.push('ошибка ' + e.message); },
      refresh: async () => { c.db.rooms.push(чат('новый')); }, gallery: {active: () => !!нач.фото, dismiss: x => { if(нач.фото) L.push('фото ' + (x.isAway ? 'уезжает' : 'улетает в пузырь')); }}, service: {blob: async f => Object.assign(new Blob(['x']), {имя: f.id}), act: async x => { L.push(x.op === 'direct' ? ['direct', x.user] : x.op === 'forward' ? [x.op, x.room, x.ids, x.to, x.nonce] : [x.op, x.room, x.text]); const e = (нач.ответы || []).shift(); if(e) throw Object.assign(Error('нет'), {status: e}); return {room: 'новый'}; }}});
    const t = {m, c, L, U, n: 0, создано, ждать: async () => { for(let i = 0; i < 12; i++) await миг(); }, ...взять(m, D.пересылка + '\nfunction turnPick(){}\nconst лист=(load,isMany)=>{relay={load,card:узел_листа,isMany:!!isMany,chosen:new Map()}},груз=x=>{if(x!==undefined)haul=x;return haul},выбор=()=>picking;'.replace('узел_листа', '{}'),
      ['loadHaul', 'haulLine', 'askHaul', 'dropHaul', 'relayTo', 'sendRelay', 'лист', 'груз', 'submit', 'waiting', 'arrived', 'settle', 'unsent', 'landed', 'stills', 'keepStill'])}; return t; };
  { const t = стол(), груз = ids => { const x = t.loadHaul(ids); return x && [x.from, x.ids, x.title, x.text, x.looks.map(l => l.from)]; }; r['что пересылают'] = [груз([2, 1]), груз([1]), груз([5]), груз([1, 2, 3, 4, 5]), груз([1, 7]), груз([6]), груз([])]; }
  { const t = стол(); t.груз(t.loadHaul([2, 1])); const строка = t.haulLine(); t.askHaul(); t.dropHaul(); r['плашка'] = [строка, t.L, t.груз()]; }
  { const t = стол(), load = t.loadHaul([1, 2]); t.c.marked.add(1); t.лист(load); await t.relayTo('a'); const тут = [t.груз() === load, t.c.id, t.c.marked.size]; t.лист(load); await t.relayTo('b'); const там = t.c.storage.get('b'); r['кому'] = [тут, [t.груз(), там.text, там.reply, там.haul === load, t.c.id], t.L];
    const u = стол(); u.лист(u.loadHaul([1])); await u.relayTo('u:к'); r['чата ещё нет'] = [u.L, u.c.id]; const ф = стол({фото: true}); ф.лист(ф.loadHaul([3])); await ф.relayTo('u:к'); r['из фото'] = ф.L; }
  { const t = стол(), load = t.loadHaul([1, 3, 4]); await миг(); t.stills.set('ф3', {width: 3, height: 4}); t.c.id = 'b'; t.груз(load); t.U('.entry').value = 'мои слова'; await t.submit(); const видно = t.waiting(t.c.room()).map(x => [x.id, x.text, !!x.forwarded, x.more, x.album || '', x.file ? x.file.local : '']); await t.ждать(); r['отправил'] = [видно, t.L.filter(Array.isArray), t.груз(), t.U('.entry').value];
    const копия = (id, text, ещё) => ({id, author: 'я', text, ts: 1, forwarded: true, ...ещё}), дошли = [копия(21, 'раз'), копия(22, '', {file: {id: 'н3'}, album: 'к2'}), копия(23, '', {file: {id: 'н4'}, album: 'к2'})], чужое = {id: 20, author: 'я', text: 'мои слова', ts: 1}, другое = {id: 24, author: 'я', text: 'с другого телефона', ts: 1}; const сошлось = list => { const да = new Map(); t.settle({me: 'я', rooms: [{id: 'b', since: {я: 0}, messages: list}]}, да, 1); return [[...t.unsent.keys()].length, [...да.keys()], t.arrived({id: 'b'}, list).map(x => x.id)]; };
    r['доехало'] = [сошлось([чужое, ...дошли.slice(0, 2), другое]), сошлось([чужое, ...дошли]), [...t.landed], [...t.c.blobUrls], !!t.stills.get('н3')]; }
  { const t = стол(); t.груз(t.loadHaul([1])); await t.submit(); await t.ждать(); const u = стол({ответы: [502, 502]}); u.груз(u.loadHaul([1])); await u.submit(); await u.ждать(); await u.m.идти(1500); await u.ждать(); await u.m.идти(4000); await u.ждать(); const в = стол({ответы: [403]}); в.груз(в.loadHaul([1])); await в.submit(); await в.ждать(); r['без слов и без связи'] = [t, u, в].map(x => [x.L.filter(Array.isArray), [...x.unsent.values()].map(y => y.state)]); }
  { const t = стол(); t.лист(t.loadHaul([2, 1]), true); for(let i = 0; i < 11; i++) await t.relayTo('ч' + i); const край = t.L.slice(-3); await t.relayTo('ч9'); t.L.length = 0; for(let i = 2; i < 9; i++) await t.relayTo('ч' + i); await t.relayTo('b'); t.L.length = 0; t.U('.rlText').value = ' от меня '; const идёт = t.sendRelay(); await t.ждать(); await t.m.идти(0); await идёт; await t.ждать(); r['в несколько чатов'] = [край, t.L, t.создано.at(-1).innerHTML.replace(/<svg.*<\/svg>/, '')]; }
  out['пересылка'] = r; });

// ── запись без ожидания: голосовое и кружок стоят в ленте раньше, чем загрузятся, а в приложении — раньше, чем записан файл ──
часть('запись без ожидания', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], удары = [], лента = узел('.feed'), грузят = [], ряд = узел('ряд'), кольцо = узел('кольцо'); let n = 0, ссылок = 0;
    Object.assign(c, ТИХО(), {$: (s, el) => s === '.feed' ? лента : /^\.feed \[data-mid="v\d+"\]$/.test(s) ? ряд : /\.tmRing$/.test(s) ? кольцо : null, $$: () => [], destroyed: false, me: 'я', id: 'a', reply: нач.ответ || null, room: () => комната(c.id), msg: () => null, uid: () => 'имя' + ++n, announce: t => { L.push('«' + t + '»'); },
      roundFlight: null, sendOrigin: null, stopRoundFlight(){}, alignRoundFlight(){}, remember(){}, renderRef(){}, fit(){}, holdRow(){}, bottom(){}, refreshList(){}, paint(){ t.видели.push([c.sendOrigin ? 'с полётом' : 'тихо', ...вид()]); }, reduced: () => !!нач.тихо, motion(){}, haptic: k => { удары.push(k); },
      btn: (a, l, t) => '[' + a + '|' + t + ']', ib: (a, l) => '[' + a + '|' + l + ']', pendingSync: false, syncPending(){}, blobUrls: new Map(), rec: null, host: {}, localStorage: нач.память, URL: {createObjectURL: f => 'blob:' + f.name + ++ссылок, revokeObjectURL: u => { L.push('забыт ' + u); }},
      service: {upload: (rid, f, voice, sec, round, push) => { L.push(['грузим', f.name, voice, sec, round]); return new Promise((да, нет) => { грузят.push(e => e ? нет(e) : да({id: 'id-' + f.name})); push.stop = () => { L.push('отменена ' + f.name); нет(Object.assign(Error('x'), {name: 'AbortError'})); }; t.push = push; }); },
        act: async x => { L.push([x.room, x.file, x.nonce, x.reply]); const e = (нач.ответы || []).shift(); if(e) throw Object.assign(Error('x'), {status: e}); }}});
    const комната = id => ({id, since: {я: 1}, messages: [{id: 1, ts: 5}]}), ждать = async () => { for(let i = 0; i < 8; i++) await миг(); }, вид = (id = 'a') => t.waiting(комната(id)).map(x => x.letter.state), t = {видели: []};
    return Object.assign(t, {c, L, удары, ряд, кольцо, ждать, вид, дай: async e => { const f = грузят.shift(); if(f) f(e); await ждать(); }, низ: () => t.waiting(комната('a')).map(x => t.unsentRow(x.letter)).join(''), вид_в: () => t.waiting(комната('a')).map(x => ({...x.file})),
      нажал: async (a, k = 1) => { await t.кнопка(a, String(k)); await ждать(); }, ...взять(m, D.очередь, ['queueRecording', 'reconcileOutbox', 'outbox', 'кнопка', 'waiting', 'unsentRow', 'uploaded', 'landed', 'ownWaves', 'choiceOf'])}); };
  let t; const звук = (имя, size = 5) => ({name: имя, size}), лента = (...ids) => ({me: 'я', rooms: [{id: 'a', since: {я: 1}, messages: ids.map((x, i) => ({id: 70 + i, author: 'я', file: {id: x}}))}]});
  t = стол({ответ: 5}); t.queueRecording(звук('з1'), 2); const сразу = [t.вид(), t.c.reply, t.видели[0]]; t.queueRecording(звук('з2'), 3); await t.ждать(); const вторая = [t.вид(), t.L.slice()];
  t.c.id = 'b'; await t.дай(); await t.дай(); r['две подряд, а сам ушёл в другой чат'] = [сразу, вторая, t.L.slice(1), t.вид(), t.вид('b')];
  { const дошло = t.reconcileOutbox(лента('id-з1')); r['сервер прислал её в ленте'] = [[...t.outbox.values()].map(y => y.file.name), [...дошло.keys()]];
    t.reconcileOutbox({me: 'другой', rooms: [{id: 'a', since: {я: 1}, messages: []}]}); r['сменился человек'] = t.outbox.size; }
  t = стол(); t.queueRecording(звук('з1'), 2); await t.дай(Error('нет сети')); const сбой = [t.вид(), t.низ(), t.удары.slice()]; await t.нажал('retryRecord'); await t.нажал('retryRecord'); await t.дай(); r['связь пропала при загрузке'] = [сбой, t.L];
  t = стол({ответы: [500]}); t.queueRecording(звук('з1'), 2); await t.дай(); await t.нажал('retryRecord'); r['связь пропала при отправке'] = [t.L, t.вид()];
  t = стол({ответы: [409]}); t.queueRecording(звук('з1'), 2); await t.дай(); await t.нажал('retryRecord'); await t.дай(); r['сервер просит заново'] = t.L;
  t = стол(); t.queueRecording(звук('з1'), 2); await t.нажал('dropRecord'); const рано = t.outbox.size; await t.дай(Error('нет сети')); t.c.id = 'b'; await t.нажал('dropRecord'); const чужой = t.outbox.size; t.c.id = 'a'; await t.нажал('dropRecord'); r['удалил неотправленное'] = [рано, чужой, t.outbox.size, t.ряд.inert, t.L.length, t.удары, t.видели.length];
  t = стол({ответы: [403]}); t.queueRecording(звук('з1'), 2); await t.дай(); r['чат закрыт'] = [t.outbox.size, t.вид()];
  t = стол(); t.queueRecording(звук('з1', 0), 2); t.queueRecording(звук('з1', 11 * 1024 * 1024), 2); r['пустая и тяжёлая'] = [t.L, t.вид(), t.видели.length];
  { const t = стол(), x = t.queueRecording(null, 2.4, false, {rides: true}, [0, .5, 1]), до = [t.вид(), t.вид_в()[0].waveform, t.L.length, t.видели[0]]; await t.ждать(); x.ready(звук('з1', 900)); await t.ждать(); const едет = [t.вид(), t.L.slice()]; await t.дай(); const дошло = t.reconcileOutbox(лента('id-з1'));
    r['приложение: сообщение раньше файла'] = [до, едет, t.L.slice(1), [...дошло.keys()], t.landed.get('m70'), t.ownWaves.get('id-з1'), t.outbox.size]; }
  { const t = стол(), x = t.queueRecording(null, 2, false, undefined, [1]); x.ready(null); r['приложение: запись не сохранилась'] = [t.outbox.size, t.L, t.удары]; x.ready(звук('з1')); await t.ждать(); r['файл опоздал'] = [t.outbox.size, t.L.length]; }
  { const t = стол(); t.queueRecording(звук('з1'), 2); t.queueRecording(звук('з2'), 2); await t.ждать(); await t.нажал('stopRecord'); const сразу = [t.вид(), t.L.slice(), t.удары.slice(), t.ряд.inert]; await t.дай(); await t.дай(); await t.нажал('stopRecord', 2); r['крестик на кольце'] = [сразу, t.L.slice(3), t.вид()]; }
  { const t = стол(), x = t.queueRecording(null, 2, false, undefined, [1]); await t.нажал('stopRecord'); x.ready(звук('з1')); x.ready(null); await t.ждать(); r['крестик раньше файла'] = [t.outbox.size, t.L, t.удары]; }
  { const t = стол(); t.queueRecording(звук('з1'), 2); await t.ждать(); t.push(.12345); r['кольцо'] = t.кольцо.style.props; }
  { const t = стол(); t.queueRecording(звук('к1'), 3, true, {image: {toDataURL: (...a) => a.join(' ')}}); await t.ждать(); const [f] = t.вид_в(); await t.дай(); t.reconcileOutbox(лента('id-к1')); r['кружок'] = [[f.round, !!f.voice, f.shot, f.duration], t.L[0], t.landed.get('m70'), [...t.c.blobUrls]]; }
  { const t = стол({тихо: true}); t.queueRecording(звук('з1'), 2); r['движение выключено'] = t.видели[0]; }
  { const память = {в: {}, getItem(k){ return this.в[k] ?? null; }, setItem(k, v){ this.в[k] = v; }}, t = стол({память}), а = t.choiceOf('a'), б = t.choiceOf('b'), ход = [а.get()], проба = f => { try{ return f(); }catch(e){ return 'сбой'; } }; а.set(true); ход.push(а.get(), б.get(), стол({память}).choiceOf('a').get()); б.set(true); а.set(true); а.set(false); ход.push(а.get(), б.get(), {...память.в});
    for(let i = 0; i < 250; i++) t.choiceOf('ч' + i).set(true); const помним = JSON.parse(память.в.ambar_team_round || '[]').length; память.в.ambar_team_round = '{'; const битое = проба(() => а.get()), нет = стол({память: {getItem(){ throw Error('x'); }, setItem(){ throw Error('x'); }}}).choiceOf('a'); r['чем пишет кнопка'] = [ход, помним, битое, проба(() => нет.set(true)) || проба(() => нет.get())]; }
  out['запись без ожидания'] = r; });

// ── голосовое в ленте: точка «не прослушано», следующее само, ширина, волна и знак на кнопке ──
часть('голосовое в ленте', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], запись = (id, author, ещё = {}) => ({id, author, file: {id: 'ф' + id, voice: true, duration: 5}, ...ещё}), круг = {file: {id: 'к', round: true, duration: 5}};
    Object.assign(c, {root: узел('root'), id: 'a', me: 'я', destroyed: false, withheld: new Set(), history: new Map(), ownWaves: new Map(), db: {rooms: [{id: 'a', messages: [запись(1, 'он', {unheard: true}), {id: 2, author: 'он', text: 'x', unheard: true}, запись(3, 'он', {...круг, unheard: true}), запись(4, 'он', {deleted: true}), запись(5, 'я', {unheard: true}), запись(6, 'он'), {id: 7, author: 'он', file: {id: 'ф7'}}]}]},
      $: (s, el) => el && el.querySelector ? el.querySelector(s) : null, $$: () => [], paint: () => { L.push('лента'); }, motion: (el, frames, ms, how) => { L.push([frames, ms, how.id]); }, playRound: (rid, x, сам) => { L.push(['кружок', rid, x.id, сам]); }, playback: {audio: (rid, x) => { L.push(['голосовое', rid, x.id]); }},
      service: {act: async x => { L.push([x.op, x.room, x.id]); const e = (нач.ответы || []).shift(); if(e !== undefined) throw Object.assign(Error('нет'), e ? {status: e} : {}); }}});
    return {m, c, L, письма: c.db.rooms[0].messages, ...взять(m, D.голос, ['isUnheard', 'hear', 'playNext', 'railHtml', 'voiceWidth', 'turnKey', 'KEY', 'spread', 'waveform', 'runWave', 'dropWave'])}; };
  { const t = стол(), точки = () => t.письма.filter(t.isUnheard).map(x => x.id), до = точки(); await t.hear('a', 1); await t.hear('a', 1); await t.hear('a', 5); await t.hear('a', 6); const после = [точки(), t.L.slice()]; t.c.id = 'b'; await t.hear('a', 3);
    r['точка'] = [до, после, t.L.slice(после[1].length), [{file: {voice: true}, letter: {look: {}}}, {file: {voice: true}, letter: {}}].map(t.isUnheard)]; }
  const спросил = async ответы => { const t = стол({ответы}), ждём = t.hear('a', 1), раз = []; for(const ms of [1999, 1, 8000, 30000, 60000]){ await t.m.идти(ms); раз.push(t.L.filter(Array.isArray).length); } await ждём; return раз; };
  r['сервер узнаёт'] = [await спросил([0]), await спросил([0, 0, 0, 0, 0]), await спросил([403])];
  { const t = стол(), дальше = (id, file = {voice: true}, room = 'a') => t.playNext({room, id, file}); r['дослушал'] = [дальше(1), дальше(3, {round: true}), дальше(6), дальше(1, {}), дальше(1, {voice: true}, 'нет'), t.L]; }
  { const t = стол(); r['ширина'] = [[0, 2, 16, 30, 90].map(duration => t.voiceWidth({voice: true, duration})), t.voiceWidth({round: true, duration: 9}), t.voiceWidth({duration: 9}), t.voiceWidth(undefined)]; r['рельс'] = [t.railHtml({id: 1}, '+'), t.railHtml({id: 'v1', letter: {}})]; }
  { const t = стол(), ф = (waveform, id = 'x') => t.waveform({id, waveform}); t.c.ownWaves.set('моё', [5, 6]); r['столбики'] = [t.spread([2, 2, 16, 2, 2, 2, 3, 2], 4), t.spread([2, 16], 4), ф([0, 9, 40]), ф(Array(201).fill(3)), ф([NaN]), ф([1], 'моё')].map(x => x === undefined ? null : x); }
  { const t = стол(), key = узел('.play'), {shape} = t.KEY, вид = x => typeof x === 'string' ? x : [x[0][0].rotate, x[0][0].clipPath === shape(0, true) ? 'играть' : x[0][0].clipPath === shape(1, true) ? 'пауза' : '?', x[0].at(-1).rotate, x[0].at(-1).clipPath === shape(0, true) ? 'играть' : x[0].at(-1).clipPath === shape(1, true) ? 'пауза' : '?', x[1], x[0].every((f, i) => !i || f.offset > x[0][i - 1].offset)];
    t.turnKey(key, true); t.turnKey(key, true); t.turnKey(key, false); const ход = t.L.splice(0).map(вид); t.turnKey(key, true, true); const сразу = [key.dataset.key, t.L.length]; t.m.документ.hidden = true; t.turnKey(key, false); r['знак'] = [ход, сразу, [key.dataset.key, t.L.length]]; }
  { const t = стол(), ходы = [], box = узел('.peaks'); box.querySelector('.waveOn').animate = (f, how) => { const a = {playState: 'running', currentTime: 0, playbackRate: 1, переставлен: 0, срок: how.duration, cancel(){ this.playState = 'снят'; }, pause(){ this.playState = 'paused'; }, play(){ this.playState = 'running'; this.переставлен++; }}; ходы.push(a); return a; };
    const снимок = () => { const a = ходы.at(-1); return [a.playState, a.currentTime, a.playbackRate, a.переставлен]; }, шаги = []; t.runWave(box, 1, 10, 1, true); шаги.push(снимок()); ходы[0].currentTime = 2050; t.runWave(box, 2, 10, 1.5, true); шаги.push(снимок()); ходы[0].currentTime = 3200; t.runWave(box, 3, 10, 1.5, true); шаги.push(снимок()); t.runWave(box, 4, 10, 1.5, false); шаги.push(снимок()); t.dropWave(box); r['волна'] = [шаги, ходы.length, ходы[0].срок, снимок()[0], box._run]; }
  out['голосовое в ленте'] = r; });

// ── кружок: где его видно, маленький в углу, перемотка по кольцу, подложка расшифровки ──
часть('кружок в ленте', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], рамка = узел('рамка'), пузырь = узел('.bub'), note = узел('.roundNote'), накрыто = {вкладка: 'chats', раскрыт: false}, ходы = [];
    note.parentElement = рамка; note.offsetWidth = 236; note.closest = s => s === '.told' ? (накрыто.раскрыт ? {} : null) : пузырь; note.querySelector('.roundHush').before = e => { e.parentElement = note; };
    m.документ.createElement = tag => { const e = узел(tag); e.внутри = []; e.append = (...x) => { e.внутри.push(...x); }; e.lastChild = узел('рисунок'); e.querySelector(':первый').getContext = () => ({drawImage(){}}); e.offsetWidth = 140; e.load = () => {}; e.removeAttribute = k => { if(k === 'src') e.src = ''; }; e.play = () => { L.push('звучит ' + e.src); if(нач.неДают) return Promise.reject(Error('нет')); e.paused = false; return Promise.resolve(); }; const убрать = e.remove; e.remove = () => { убрать(); e.parentElement = null; }; return e; };
    const film = Object.assign(узел('film'), {duration: 10, currentTime: 0, seeking: false, readyState: 0, play(){ L.push('пошёл с ' + film.currentTime.toFixed(2)); film.paused = false; return Promise.resolve(); }, pause(){ L.push('встал'); film.paused = true; }});
    Object.assign(c, {root: Object.assign(узел('root'), {getBoundingClientRect: () => ({left: 0, top: 0, right: 440, bottom: 900, width: 440, height: 900})}), id: 'a', destroyed: false, picking: !!нач.выбирают, CALM: '', CLEAR: [], SLIDE: нач.приложение ? {} : null, HUSH: 'тишина', moodStage: [], still: (x, y) => x + 'px ' + y + 'px', stopper: x => x, devicePixelRatio: 3,
      $: (s, el) => s.startsWith('.feed .roundNote') ? (нач.строкиНет ? null : note) : s === ':scope>.orbSkin' ? null : (el || note).querySelector(s), $$: () => [], hub: {page: () => накрыто.вкладка}, profile: {active: () => false}, callProfile: {active: () => false}, folders: {active: () => false}, groupProfile: null, host: {isCallActive: () => !!нач.звонок}, rec: нач.запись ? {active: () => true} : null,
      resettle: (row, как) => { как(); return null; }, motion: (el, frames, ms) => { ходы.push([el, frames, ms]); return null; }, haptic: k => { L.push(k || 'щелчок'); }, announce: t => { L.push('«' + t + '»'); }, stopTrack: () => { L.push('выключен'); }, duration: s => s + ' с', msg: () => null, getComputedStyle: el => el.вид || {translate: el.style.translate || 'none'},
      service: {blob: async () => { if(нач.сбой) throw Error('нет'); return 'blob:кружок'; }}, playback: {expect: () => () => !нач.включилиДругое, video: (rid, x, el) => { L.push('плеер ' + x.id); t.играет = el; }, current: () => ({media: t.играет}), stop(){}}});
    const t = {m, c, L, film, note, рамка, пузырь, накрыто, ходы, ...взять(m, D.кружок + '\nconst пуск=(x,f)=>{if(x!==undefined)live=x;if(f)film=f;return live};', ['пуск', 'seatRound', 'syncRound', 'dropMini', 'wireMini', 'wireDial', 'skinOf', 'skinRide', 'playRound', 'wakeFilm', 'filmOf', 'corner', 'tapRound'])}; return t; };
  const идёт = (ещё = {}) => ({mid: 5, rid: 'a', file: {duration: 10}, at: 0, dim: {x: 0, v: 0, to: 0}, go: {x: 0, v: 0, to: 0}, blink: 0, held: null, big: null, small: null, isSeen: true, isOn: false, isAway: false, ...ещё});
  { const t = стол(), it = t.пуск(идёт(), t.film), шаги = {}, где = имя => { t.seatRound(); шаги[имя] = [!!it.big, !!it.small]; }; где('на экране'); it.isSeen = false; где('ушёл с экрана'); it.isSeen = true; где('вернулись'); t.накрыто.вкладка = 'calls'; где('другая вкладка'); t.накрыто.вкладка = 'chats'; где('снова чат'); t.накрыто.раскрыт = true; где('раскрыли текст');
    t.накрыто.раскрыт = false; где('свернули'); t.m.документ.hidden = true; it.isSeen = false; где('страницы не видно'); r['где видно'] = шаги; }
  const мини = (x, y, сдвиг = [0, 0]) => { const el = узел('мини'); Object.assign(el.dataset, {x, y}); el.style.translate = сдвиг[0] + 'px ' + сдвиг[1] + 'px'; el.getBoundingClientRect = () => { const [dx, dy] = (el.style.translate || '0 0').split(' ').map(parseFloat), left = (el.dataset.x === 'left' ? 12 : 288) + dx, top = (el.dataset.y === 'top' ? 100 : 700) + dy; return {left, top, width: 140, height: 140, right: left + 140, bottom: top + 140}; }; return el; };
  const бросок = (x, y, vx, vy, сдвиг) => { const t = стол(), el = мини(x, y, сдвиг); t.dropMini(el, vx, vy); return t.L.includes('выключен') ? 'закрыт' : el.dataset.x + ' ' + el.dataset.y; }, КУДА = {'влево': [-900, 0], 'вправо': [900, 0], 'вверх': [0, -900], 'вниз': [0, 900]};
  r['бросили'] = Object.fromEntries([['right', 'top'], ['left', 'top'], ['right', 'bottom'], ['left', 'bottom']].map(([x, y]) => [x + ' ' + y, [...Object.values(КУДА), [x === 'left' ? 900 : -900, y === 'top' ? 900 : -900]].map(v => бросок(x, y, ...v))]));
  r['отпустили'] = [бросок('right', 'top', 0, 0), бросок('right', 'top', -300, 300, [-200, 20]), бросок('right', 'top', 0, 0, [-20, 400]), бросок('right', 'top', 0, 0, [-200, 400])];
  { const t = стол(), it = t.пуск(идёт({isSeen: false}), t.film); t.seatRound(); const el = it.small?.el || узел('нет'), место = [el.dataset.x, el.dataset.y]; el.getBoundingClientRect = мини('left', 'bottom').getBoundingClientRect; t.dropMini(el, 0, 0); it.small = null; t.seatRound(); r['угол помним'] = [место, [it.small?.el.dataset.x, it.small?.el.dataset.y]]; }
  { const t = стол(), el = мини('right', 'top'), e = (x, y, timeStamp) => ({isPrimary: true, button: 0, pointerId: 1, clientX: x, clientY: y, timeStamp, preventDefault(){}}); el.style.translate = ''; t.film.paused = false; t.пуск(идёт(), t.film); t.wireMini(el); el.onpointerdown(e(300, 150, 0)); el.onpointermove(e(303, 152, 20)); el.onpointerup(e(303, 152, 40)); const нажали = [t.L.splice(0), el.style.translate];
    el.onpointerdown(e(300, 150, 100)); el.onpointermove(e(200, 150, 120)); const ведут = el.style.translate; el.onpointerup(e(100, 150, 140)); r['маленький под пальцем'] = [нажали, ведут, el.dataset.x]; }
  const кольцо = (нач, ход) => { const t = стол(нач), dial = t.рамка.querySelector('.roundDial'); dial.getBoundingClientRect = () => ({left: 0, top: 0, width: 200, height: 200}); if(нач.сам !== false) t.пуск(идёт({blink: 0}), t.film); t.film.paused = true; t.wireDial(t.рамка); const e = (type, [x, y]) => ({type, isPrimary: true, button: 0, pointerId: 1, clientX: x, clientY: y, preventDefault(){}});
    const время = []; dial.onpointerdown(e('pointerdown', ход[0])); for(const p of ход.slice(1)){ dial.onpointermove(e('pointermove', p)); время.push(+t.film.currentTime.toFixed(2)); } dial[нач.сорвали ? 'onpointercancel' : 'onpointerup'](e(нач.сорвали ? 'pointercancel' : 'pointerup', ход.at(-1))); return [время, t.L, +t.film.currentTime.toFixed(2), dial.захватов]; };
  r['перемотка'] = {'коснулись': кольцо({}, [[200, 100]]), 'повели': кольцо({}, [[200, 100], [199, 104], [100, 200], [0, 100]]), 'через начало': кольцо({}, [[0, 100], [90, 1], [110, 1]]), 'сорвалось': кольцо({сорвали: true}, [[200, 100], [100, 200]]), 'выбирают сообщения': кольцо({выбирают: true}, [[200, 100]]), 'не играет': кольцо({сам: false}, [[200, 100]])};
  { const t = стол(), it = t.пуск(идёт({isOn: true}), t.film), шаг = (paused, currentTime, ended = false) => { Object.assign(t.film, {paused, currentTime, ended}); t.syncRound(); return [t.пузырь.classList.contains('isPaused'), it.dim.to, it.go.to]; }, ход = {'играет': шаг(false, 3), 'остановили': шаг(true, 3)};
    it.held = {part: .3}; ход['мотают'] = шаг(true, 3); it.held = null; ход['пошёл'] = шаг(false, 3); const вид = () => [t.пузырь.classList.contains('isPaused'), it.dim.to, it.go.to]; ход['у самого конца'] = шаг(true, 9.95); await t.m.идти(199); ход['миг спустя'] = вид(); await t.m.идти(1); ход['так и стоит'] = вид(); ход['снова пошёл'] = шаг(false, 9.95); ход['опять у конца'] = шаг(true, 9.98); ход['доиграл'] = шаг(true, 10, true); await t.m.идти(300); ход['и дальше'] = вид(); const u = стол(); u.пуск(идёт(), u.film); u.film.paused = true; u.syncRound(); ход['ещё едет'] = u.пузырь.classList.contains('isPaused'); r['на паузе'] = ход; }
  { const t = стол(), {пузырь: bub} = t, место = (left, top, width, height) => ({left, top, width, height, right: left + width, bottom: top + height}); t.note.getBoundingClientRect = () => место(20, 100, 236, 236); bub.getBoundingClientRect = () => место(20, 200, 300, 136); bub.вид = {borderTopLeftRadius: '18px', borderTopRightRadius: '18px', borderBottomRightRadius: '18px', borderBottomLeftRadius: '6px', backgroundColor: 'синий'};
    const круг = t.skinOf(bub, t.note); bub.matches = s => s === '.told'; const лист = t.skinOf(bub, t.note); let слой = null; bub.prepend = x => { слой = x; }; t.skinRide(bub, круг, лист, 'синий'); const вид = i => t.ходы.map(([el, frames]) => { const [x, y] = frames[i].translate.split(' ').map(parseFloat), [kx, ky] = frames[i].scale.split(' ').map(Number), w = parseFloat(el.style.width) * kx, h = parseFloat(el.style.height) * ky; return [x, y, x + w, y + h].map(v => Math.round(v * 10) / 10); });
    const края = all => [Math.min(...all.map(b => b[0])), Math.min(...all.map(b => b[1])), Math.max(...all.map(b => b[2])), Math.max(...all.map(b => b[3]))]; r['подложка'] = [круг.round, лист.round, слой.внутри.length, края(вид(0)), края(вид(1)), [0, 3, 6, 9].map(i => вид(1)[i][2] - вид(1)[i][0]), t.ходы[0][2]]; }
  const включить = async (нач = {}) => { const t = стол(нач); await t.playRound('a', {id: 5, file: {round: true, duration: 10}}, нач.сам); await миг(); return [t.L, !!t.пуск(), t.играет ? [t.играет.muted, t.играет.loop] : null]; };
  r['включают'] = {'нажали': await включить(), 'следующий сам': await включить({сам: true}), 'включили другое, пока ехал': await включить({включилиДругое: true}), 'не загрузился': await включить({сбой: true}), 'идёт запись': await включить({запись: true}), 'идёт звонок': await включить({звонок: true})};
  { const запись = {id: 5, file: {round: true, duration: 10}}, ряд = async (rid, part, пауза) => { const t = стол(); t.пуск(идёт(), t.film); t.film.paused = !!пауза; t.film.currentTime = 2; await t.tapRound(rid, запись, part); await миг(); return [t.L, t.film.currentTime]; };
    const t = стол(); await t.tapRound('a', запись); await миг(); r['из карточки'] = {'не играл': t.L, 'играет': await ряд('a'), 'стоит': await ряд('a', undefined, true), 'потянули': await ряд('a', .6), 'потянули на паузе': await ряд('a', .6, true), 'другой чат': (await ряд('b'))[0][0]}; }
  const заранее = async (нач, живой) => { const t = стол(нач); if(живой) t.пуск(идёт()); t.wakeFilm(); await миг(); const было = t.L.splice(0), src = t.filmOf().src || ''; t.wakeFilm(); await миг(); return [было, src, t.L.splice(0), t]; };
  { const [было, src, снова, t] = await заранее({}); await t.playRound('a', {id: 5, file: {round: true, duration: 10}}, true); await миг(); r['заранее'] = {'с голосовым': [было, src, снова, t.L], 'не дали': (await заранее({неДают: true})).slice(0, 3), 'в приложении': (await заранее({приложение: true})).slice(0, 3), 'уже играет': (await заранее({}, true)).slice(0, 3)}; }
  out['кружок в ленте'] = r; });

// ── реакции, которые ставят сами, конец поля ввода, знак записи ──
часть('любимые реакции', async () => { const r = {}, ДЕНЬ = 864e5;
  const стол = (память = {}) => { const m = мир(), t = {время: 1e12, в: память}; Object.assign(m.ctx, {Date: {now: () => t.время}, localStorage: {getItem: k => t.в[k] ?? null, setItem: (k, v) => { t.в[k] = v; }}}); return Object.assign(t, {c: m.ctx}, взять(m, D.любимые, ['learnMood', 'topMoods', 'recentMoods', 'FIRST_MOODS', 'HABIT'])); };
  { const t = стол(), вид = () => { const top = t.topMoods(); return [top.indexOf('🐸'), top.length, t.recentMoods(top)]; }, ход = [вид()]; for(let i = 0; i < 3; i++){ t.learnMood('🐸'); ход.push(вид()); if(!i) t.время += 14 * ДЕНЬ; } t.время += 14 * ДЕНЬ; ход.push(вид()); t.время += 14 * ДЕНЬ; ход.push(вид()); t.learnMood('🦊'); t.время++; t.learnMood('🐻'); r['впереди'] = [ход, t.recentMoods(t.topMoods())]; }
  { const t = стол(); t.learnMood(t.FIRST_MOODS[3]); t.learnMood(t.FIRST_MOODS[3]); const top = t.topMoods(); r['из первых'] = [top[0] === t.FIRST_MOODS[3], new Set(top).size]; }
  { const t = стол(); for(let i = 0; i < 70; i++){ t.время++; t.learnMood('р' + i); } const все = Object.keys(JSON.parse(t.в[t.HABIT])), проба = f => { try{ return f(); }catch(e){ return 'сбой'; } }, битая = стол({[t.HABIT]: '{'}), закрыта = стол(); закрыта.c.localStorage = {getItem(){ throw Error('x'); }, setItem(){ throw Error('x'); }};
    r['память'] = [все.length, все.includes('р69'), все.includes('р9'), [битая, закрыта].map(x => проба(() => { x.learnMood('🐸'); return x.topMoods().length; }))]; }
  out['любимые реакции'] = r; });
часть('конец поля', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, узлы = {}, L = []; for(const s of ['.compose', '.mic', '.send', '.write', '.feed']) узлы[s] = узел(s); узлы['.refGone'] = нач.гаснет ? Object.assign(узел('.refGone'), {offsetWidth: 310, offsetLeft: 10, animate: (f, how) => { L.push([...f.map(x => x.width), how.duration]); return {cancel(){ L.push('прежний ход снят'); }}; }}) : null;
    узлы['.write'].offsetWidth = 320; узлы['.write'].offsetHeight = 44; const классы = узлы['.compose'].classList, add = классы.add; классы.add = (...x) => { L.push('+' + x); add(...x); }; Object.assign(c, {$: s => узлы[s], CALM: '', openPart: () => ({height: нач.место || 0}), getComputedStyle: () => ({lineHeight: нач.строка || '22px'})});
    return {L, узлы, вид: () => [!узлы['.mic'].hidden, !узлы['.send'].hidden, классы.contains('isFull'), классы.contains('isEdit'), классы.contains('isStill')], ...взять(m, D.поле, ['keyRow', 'tallest'])}; };
  { const t = стол(), ход = []; for(const x of [[false, false], [true, false], [true, true], [false, false]]){ t.keyRow(...x); ход.push([t.вид(), t.L.splice(0)]); } r['что стоит'] = ход; }
  { const t = стол({гаснет: true}); t.keyRow(false, false); t.keyRow(true, false); r['плашка гаснет'] = t.L.filter(x => x !== '+isStill'); }
  r['растёт'] = [[2000], [300], [60], [20], [2000, 'normal'], [300, '30px']].map(([место, строка]) => { const t = стол({место, строка}); return t.tallest({}); });
  out['конец поля'] = r; });
часть('знак записи', async () => { const r = {};
  const стол = тихо => { const m = мир(), t = {кадр: null, ходы: [], доля: 0}; Object.assign(m.ctx, {whenSeen: a => a, matchMedia: () => ({matches: !!тихо}), requestAnimationFrame: f => { t.кадр = f; return 1; }, cancelAnimationFrame: () => { t.кадр = null; }}); t.масштаб = '1'; m.ctx.getComputedStyle = () => ({scale: t.масштаб});
    const движется = (f, how) => { t.ходы.push([f.map(x => x.scale ?? x.opacity), how.duration, how.fill || '']); return {cancel(){}, effect: {getComputedTiming: () => ({progress: t.доля})}}; }; let знак = null; t.кнопка = узел('.mic'); t.кнопка.animate = движется; t.кнопка.querySelector = () => знак;
    Object.defineProperty(t.кнопка, 'innerHTML', {set(v){ знак = узел('svg'); знак.animate = движется; знак.было = v; }}); Object.defineProperty(t.кнопка, 'firstChild', {get: () => знак}); t.знак = () => знак; t.кадры = доля => { t.доля = доля; const f = t.кадр; t.кадр = null; if(f) f(); return +(+знак._p).toFixed(3); }; return Object.assign(t, взять(m, D.запись, ['recLines', 'turnSign', 'armKey'])); };
  { const t = стол(), края = p => { const s = t.recLines(p), [дужка, капсула, ножка] = s.split('M').slice(1), ч = x => x.match(/-?[\d.]+/g).map(Number), к = ч(капсула), н = ч(ножка); return {'конец дужки': ч(дужка).slice(0, 2), 'капсула': [-к[0], +(к.at(-1) - к[1]).toFixed(2)], 'ножка': +(н[2] - н[1]).toFixed(2)}; };
    let шаг = 0, битых = 0, было = null; for(let i = 0; i <= 200; i++){ const s = t.recLines(i / 200), [x, y] = s.match(/^M(-?[\d.]+) (-?[\d.]+)/).slice(1).map(Number); if(/NaN|Inf/.test(s)) битых++; if(было) шаг = Math.max(шаг, Math.hypot(x - было[0], y - было[1])); было = [x, y]; } r['рисунок'] = [края(0), края(1), битых, шаг < .1]; }
  { const t = стол(), ход = []; t.turnSign(t.кнопка, false); ход.push([t.знак()._p, t.ходы.length]); t.turnSign(t.кнопка, true); ход.push(t.кадры(.4)); t.turnSign(t.кнопка, false); t.доля = 0; ход.push(t.кадры(.5), t.кадры(null), !!t.кадр); const тихо = стол(true); тихо.turnSign(тихо.кнопка, true); тихо.turnSign(тихо.кнопка, false); r['перетекает'] = [ход, t.ходы.length, t.ходы[0][1], [тихо.знак()._p, тихо.ходы.length], t.знак().firstChild.getAttribute('d') === t.recLines(0)]; }
  { const t = стол(); t.armKey(t.кнопка, true); t.armKey(t.кнопка, true); t.масштаб = '1.2'; t.armKey(t.кнопка, false); const тихо = стол(true); тихо.armKey(тихо.кнопка, true); r['под пальцем'] = [t.ходы.map(([f, ...x]) => [f.map(y => +y.toFixed(3)), ...x]), t.кнопка.classList.contains('recArming'), [тихо.ходы.length, тихо.кнопка.classList.contains('recArming')]]; }
  out['знак записи'] = r; });

// ── плеер сверху, складывание поиска и список под прозрачной шапкой ──
// ── карточка человека: что под какой вкладкой, что играет ──
часть('карточка', async () => { const r = {};
  const ВСЁ = [{id: 1, file: {id: 'f1', mime: 'image/jpeg', name: 'a.jpg'}}, {id: 2, file: {id: 'f2', mime: 'video/mp4', name: 'b.mp4'}}, {id: 3, file: {id: 'f3', mime: 'application/pdf', name: 'Накладная.pdf', size: 2048}}, {id: 4, file: {id: 'f4', mime: 'audio/mpeg', name: 'Песня.mp3', size: 4096, duration: 180}},
    {id: 5, author: 'я', file: {id: 'f5', mime: 'audio/mp4', name: 'voice.m4a', voice: true, duration: 12}}, {id: 6, author: 'она', file: {id: 'f6', mime: 'video/mp4', name: 'round.mp4', round: true, duration: 9.4, transcript: 'слова'}}, {id: 7, author: 'она', text: 'вот https://example.com/a'}, {id: 8, deleted: true, file: {id: 'f8', mime: 'audio/mp4', voice: true}}].map(x => ({ts: 1767340000000, ...x}));
  const стол = async () => { const m = мир(), c = m.ctx, L = [], el = узел('карточка'); let видно = null, слышно = null;
    const ряды = {}, ряд = id => { if(!ряды[id]){ const e = ряды[id] = Object.assign(узел('ряд' + id), {dataset: {aid: String(id)}, toggleAttribute(){}}); e.querySelector('.paperRow').setAttribute('aria-label', 'Воспроизвести · запись'); } return ряды[id]; }, кнопки = ['media', 'files', 'music', 'voice', 'links'].map(k => Object.assign(узел(k), {dataset: {shared: 'tab:' + k}}));
    const рельс = el.querySelector('.shTabs'), тело = el.querySelector('.shBody'), взятьИз = тело.querySelector; рельс.querySelectorAll = () => кнопки; рельс.contains = тело.contains = () => true;
    тело.querySelector = s => { const id = /data-aid="(\d+)"/.exec(s)?.[1]; return id ? (тело.html.includes('data-aid="' + id + '"') ? ряд(id) : null) : взятьИз(s); };
    const ячейка = id => { const e = узел('ячейка' + id), есть = new RegExp('<i class="[^"]*isFilm" data-thumb="' + id + '"').test(тело.html), время = узел('small'); e.dataset.thumb = String(id); e.время = время; e.querySelector = s => s === 'small' ? (есть ? null : время) : null; e.prepend = x => { e.внутри = x; }; return e; };
    Object.assign(c, {IntersectionObserver: class { constructor(f){ видно = f; } observe(){} disconnect(){} }, wireTabLens: () => ({select(){}}), wirePhotoViewer: o => { t.о = o; return {reset(){ t.открыто = null; }, open(x){ t.открыто = [x.items.map(i => i.id), x.index]; }, active: () => !!t.открыто, sync(x){ L.push('сверено ' + x.map(i => i.id)); }, back(){ L.push('фото назад'); }}; }, isCalm: () => true, saveOut: async (u, f) => { L.push(['скачать', f.name]); }, openOut(){}, copyOut: async () => {}, voiceTextIcon: '', squeeze: () => ({take(){}, drop(){}}), PRESS: {wait: 120, ms: 200}});
    c.URL = Object.assign(function(...x){ return new URL(...x); }, {createObjectURL: b => 'blob:' + b.id, revokeObjectURL(){}});
    m.документ.createElement = tag => Object.assign(узел(tag), {getContext: () => ({measureText: () => ({width: 20})})});
    const звучит = {room: 'a', id: 0, media: {paused: false, currentTime: 3, duration: 9.4}}; let играет = null;
    el.closest = () => узел('.profileScreen'); const t = {m, L, el}; Object.assign(t, взять(m, D.карточка, ['wireShared'])); const свои = t.wireShared({el, motion(){}, authorName: a => a === 'она' ? 'Жанна' : '', service: {blob: async f => ({id: f.id})}, icon: n => '[' + n + ']', esc: x => String(x), day: () => 'день', now: () => 'время', bytes: n => n / 1024 + ' КБ', duration: n => Math.floor(n / 60) + ':' + String(n % 60).padStart(2, '0'),
      type: f => f.voice ? 'voice' : f.mime.startsWith('image/') ? 'image' : f.mime.startsWith('video/') ? 'video' : f.mime.startsWith('audio/') ? 'audio' : 'file', jump: id => { L.push('к сообщению ' + id); }, fail: e => { L.push('сбой ' + e.message); }, haptic(){}, roomId: () => 'a', isMe: a => a === 'я',
      playback: {listen: f => { слышно = f; return () => {}; }, current: () => играет, audio: async (rid, x, part) => { L.push(['звук', rid, x.id, part]); }, orb: async (rid, x, part) => { L.push(['кружок', rid, x.id, part]); }, detach(){}}});
    свои.update(ВСЁ); const нажать = async what => { el.шлю('click', {target: {closest: () => Object.assign(узел('кнопка'), {dataset: {shared: what}, tagName: 'BUTTON'})}}); await миг(); await миг(); };
    return Object.assign(t, {свои, тело, нажать, ячейка, ряд, двигать: async (id, на) => { el.шлю('input', {target: {dataset: {shared: 'seek:' + id}, valueAsNumber: на}}); await миг(); }, показать: async id => { const e = ячейка(id); видно([{target: e, isIntersecting: true}]); await миг(); await миг(); return e; }, играть: id => { играет = id ? {...звучит, id, file: ВСЁ[id - 1].file} : null; слышно(); }}); };
  { const t = await стол(), где = {}; for(const k of ['media', 'files', 'music', 'voice', 'links']){ await t.нажать('tab:' + k); где[k] = [...new Set([...t.тело.html.matchAll(/data-shared="(?:view|save|play|link):(\d+)"/g)].map(x => +x[1]))]; } r['под вкладками'] = где;
    await t.нажать('tab:voice'); r['ряды'] = [...t.тело.html.matchAll(/data-aid="(\d+)".*?<i class="([^"]*)"( data-thumb="\d+")?.*?<b class="paperName">([^<]*)<.*?paperTime">([^<]*)</g)].map(x => [+x[1], x[2], !!x[3], x[4], x[5]]); }
  { const t = await стол(); await t.нажать('tab:voice'); await t.нажать('play:5'); await t.нажать('play:6'); await t.двигать(6, 600); await t.двигать(5, 250); await t.нажать('tab:music'); await t.нажать('play:4'); r['играют'] = t.L; }
  { const t = await стол(); await t.нажать('tab:voice'); t.играть(6); const ряд = t.ряд(6), слова = () => [ряд.classList.contains('isOn'), ряд.querySelector('.paperTime').textContent, ряд.querySelector('input').value]; const идёт = слова(); t.играть(0); r['место в записи'] = [идёт, слова()]; }
  { const t = await стол(); await t.нажать('tab:voice'); const готов = (e, duration) => { Object.assign(e.внутри, {duration, currentTime: 0}); try{ e.внутри.onloadedmetadata(); }catch{ t.L.push('сбой'); } }, кружок = await t.показать(6); готов(кружок, 9.4); await t.нажать('tab:media'); const ролик = await t.показать(2); готов(ролик, 65);
    r['первый кадр'] = [[кружок.внутри.имя, кружок.внутри.src, кружок.внутри.muted, кружок.внутри.currentTime], [ролик.внутри.currentTime, ролик.время.textContent], t.L]; }
  { const t = await стол(), ещё = {id: 9, ts: 1767340000001, author: 'она', text: 'подпись', file: {id: 'f9', mime: 'image/jpeg', name: 'c.jpg'}}; t.свои.update([...ВСЁ, ещё]); await t.нажать('tab:media'); await t.нажать('view:9'); const открыто = t.открыто, снимок = x => [x.find, x.reply, x.forward, x.erase]; t.свои.update(ВСЁ); const назад = t.свои.closePreview(); t.о.act('find', [1]);
    r['фото'] = [открыто, снимок(t.о.can({id: 1})), t.L, назад, t.открыто, t.свои.closePreview()]; }
  out['карточка'] = r; });

часть('полоска плеера', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), t = {L: []}; Object.assign(m.ctx, {isCalm: () => !!нач.тихо, whenSeen: a => a}); return Object.assign(t, {m, c: m.ctx}, взять(m, D.полоска, ['deckHtml', 'deckName', 'deckPages'])); };
  { const html = стол().deckHtml([.5, 1, 1.5, 2]); r['что в ней'] = [[...html.matchAll(/class="(pb\w+)" aria-label="([^"]*)"/g)].map(x => x.slice(1)), [...html.matchAll(/<button type="button" value="([^"]*)">([^<]*)</g)].map(x => x.slice(1)), /<span>1X<\/span>/.test(html)]; }
  { const t = стол(), имя = text => { const el = узел('strong'); let раз = 0; el.replaceChildren = (...x) => { раз++; el.части = x.map(y => y.textContent); }; t.deckName(el, text); t.deckName(el, text); return [el.части, раз]; }; r['длинное название'] = [имя('Запись утренней планёрки'), имя('Кот'), имя('Голос за все дни'), имя('')]; }
  const листать = (ход, нач = {}) => { const t = стол(нач), bar = узел('bar'), zone = bar.querySelector('.pbInfo'), reel = bar.querySelector('.pbReel'), L = [], ходы = []; reel.animate = (f, how) => { const a = {cancel(){}, кадры: f.map(x => x.translate), мс: Math.round(how.duration)}; ходы.push(a); return a; };
    const {wasTurn} = t.deckPages(bar, {near: way => (нач.есть || [-1, 1]).includes(way) ? 'сосед' + way : null, show: (a, b) => { L.push([a, b]); }, turn: way => { L.push(way); }}), e = (x, timeStamp) => ({button: 0, pointerId: 1, clientX: x, timeStamp}); zone.шлю('pointerdown', e(0, 0)); let где = ''; for(const [x, at] of ход){ zone.шлю('pointermove', e(x, at)); где = reel.style.translate || ''; }
    const [x, at] = ход.at(-1) || [0, 10]; zone.шлю(нач.сорвали ? 'pointercancel' : 'pointerup', e(x, нач.пауза ? at + 500 : at)); const летит = bar.classList.contains('turning'); if(нач.перехватили) zone.шлю('pointerdown', e(0, 9000)); else ходы.forEach(a => a.onfinish()); const чисто = x => x && Math.round(parseFloat(x)); return [чисто(где), ходы.map(a => a.кадры.map(чисто)), L, [летит, bar.classList.contains('turning')], wasTurn({detail: 1}), zone.захватов]; };
  r['листают'] = {'дальше половины': листать([[-20, 100], [-130, 400]], {пауза: true}), 'чуть': листать([[-20, 100], [-50, 400]], {пауза: true}), 'броском': листать([[-20, 20], [-50, 40]]), 'назад': листать([[20, 100], [130, 400]], {пауза: true}), 'дальше нет': листать([[-20, 100], [-210, 400]], {есть: [-1], пауза: true}), 'сорвалось': листать([[-20, 100], [-130, 400]], {сорвали: true}), 'дрогнул': листать([[-6, 100]]), 'соседей нет': листать([[-130, 100]], {есть: []}), 'схватили на ходу': листать([[-20, 100], [-130, 400]], {перехватили: true, пауза: true})};
  out['полоска плеера'] = r; });
часть('список', async () => { const r = {};
  { const стол = (нач = {}) => { const m = мир(), roll = узел('roll'), find = узел('find'), L = []; roll.scrollTop = 0; roll.scrollTo = ({top, behavior}) => { L.push([top, behavior]); roll.scrollTop = top; }; m.ctx.matchMedia = () => ({matches: !!нач.тихо}); взять(m, D.складка, ['makeFold']).makeFold({roll, find, isOff: () => !!нач.ищут}); return {m, L, едет: y => { roll.scrollTop = y; roll.шлю('scroll'); }, палец: x => roll.шлю(x), вид: () => [+find.style.props['--fold'], find.classList.contains('isFolded')]}; };
    const доедет = async (y, нач) => { const t = стол(нач); t.едет(y); const вид = t.вид(); await t.m.идти(119); const рано = t.L.length; await t.m.идти(1); return [вид, рано, t.L]; }; const под = стол(); под.палец('touchstart'); под.едет(20); await под.m.идти(500); const держат = под.L.length; под.палец('touchend'); const бросок = стол(); бросок.палец('touchstart'); бросок.едет(0); await бросок.m.идти(10); бросок.едет(30); бросок.палец('touchend'); const сразу = бросок.L.length; await бросок.m.идти(120);
    r['складывается'] = {'чуть сложен': await доедет(20), 'почти сложен': await доедет(40), 'сложен': await доедет(54), 'уехал дальше': await доедет(300), 'движений не просили': await доедет(20, {тихо: true}), 'ищут': await доедет(20, {ищут: true}), 'под пальцем': [держат, под.L], 'бросили': [сразу, бросок.L]}; }
  const стол = (нач = {}) => { const m = мир(), L = [], pane = узел('pane'), roll = узел('roll'), find = узел('find'), input = узел('input'), bar = узел('bar'), deck = Object.assign(узел('deck'), {offsetWidth: 400, parentElement: {clientWidth: 440}, toggleAttribute(k, on){ deck[k] = on; }}), конец = new AbortController(); deck.style.getPropertyValue = k => deck.style.props[k] || ''; deck.hidden = !нач.играет;
    const вкладки = Object.assign(узел('вкладки'), {offsetHeight: 40}); Object.assign(roll, {scrollTop: 0, offsetWidth: 440, scrollTo: x => { L.push(['к началу', x.top]); }}); roll.querySelector(':первый').offsetHeight = 100; bar.offsetHeight = 40; bar.список['.reelKinds'] = [вкладки]; input.blur = () => { L.push('клавиатура вниз'); }; find.querySelector = () => input;
    roll.querySelector = (q => s => s === '.find' ? find : s === '.reelBar' ? bar : q(s))(roll.querySelector); pane.querySelector = s => s === '.reel' ? roll : узел(s); pane.closest = () => ({querySelector: () => deck}); pane.contains = x => x === roll; let крестик; pane.append = x => { крестик = x; };
    Object.assign(m.ctx, {icon: x => x, isCalm: () => true, whenSeen: a => a, playerTwin: () => { L.push('двойник'); return {el: узел('двойник'), drop(){ L.push('настоящий'); }}; }});
    const из = взять(m, D.список, ['makeReel', 'reelUp', 'reelRest']), reel = из.makeReel({pane, icon: x => x, signal: конец.signal, last: () => нач.закреплено ? {offsetHeight: 80, offsetParent: roll, offsetTop: 200} : null, clean: () => { L.push('всё как до поиска'); }}); return {m, L, pane, roll, find, input, bar, deck, крестик, reel, ...из, вид: () => [reel.isSeeking, pane.classList.contains('isSeeking'), find.classList.contains('isOpen'), !!reel.tabs(), input.value]}; };
  { const t = стол(); t.roll.scrollTop = 300; t.input.шлю('focus'); t.input.value = 'кто'; const ищет = [t.вид(), t.roll.scrollTop]; t.крестик.шлю('click'); const закрыл = [t.вид(), t.L.splice(0)]; t.input.шлю('keydown', {key: 'Escape'}); const мимо = t.L.length; t.input.шлю('focus'); t.input.шлю('keydown', {key: 'Escape'}); const клавишей = [t.вид()[0], t.L.splice(0).length]; t.input.шлю('focus'); t.reelUp(t.pane); const вкладкой = [t.вид()[0], t.L.splice(0).length]; t.reelUp(t.pane); const наверх = t.L.splice(0); t.input.шлю('focus'); t.reel.drop(); r['поиск'] = [ищет, закрыл, мимо, клавишей, вкладкой, наверх, [t.вид()[0], t.L]]; }
  { const цвет = (y, нач) => { const t = стол(нач); t.roll.scrollTop = y; t.reel.mark(); return t.roll.style.props['--tone']; }; r['цвет шапки'] = [цвет(0, {закреплено: true}), цвет(183, {закреплено: true}), цвет(280, {закреплено: true}), цвет(0)]; }
  { const t = стол({играет: true}); t.roll.шлю('scroll'); const едет = [t.L.slice(), t.deck.classList.contains('isLent')]; await t.m.идти(100); t.roll.шлю('scroll'); await t.m.идти(100); const ещё = t.deck.classList.contains('isLent'); await t.m.идти(60); const встал = [t.deck.classList.contains('isLent'), t.L.slice()]; t.roll.шлю('touchstart', {touches: [1]}); await t.m.идти(5000); r['плеер едет с ним'] = [едет, ещё, встал, t.deck.classList.contains('isLent'), t.deck.style.props['--seat']]; }
  { const t = стол(); r['соседняя папка'] = [[0, 300], [60, 300], [0, 0], [60, 0], [60, 54]].map(x => t.reelRest(...x)); }
  out['список'] = r; });

// ── фото переписки: какие листают и что с ними можно ──
часть('снимки', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], фото = (id, ещё = {}) => ({id, author: 'я', ts: id, file: {id: 'ф' + id, mime: 'image/jpeg'}, ...ещё}), картинка = узел('картинка'), сцена = узел('.pvStage'), U = {'.layout': Object.assign(узел('.layout'), {after: x => { L.push('сцена'); t.сцена = x; }}), '.pvStage': сцена, '.feed': узел('.feed'), '.roomAir': узел('.roomAir'), '.feed img[data-img="1"]': картинка};
    сцена.inert = true; сцена.querySelector('.pvViewer').focus = () => { L.push('клавиши у фото'); }; Object.assign(картинка, {naturalWidth: 30, naturalHeight: 40});
    const письма = [фото(1, {text: 'подпись', album: 'к'}), фото(2, {album: 'к'}), {id: 3, author: 'он', ts: 3, text: 'слова'}, фото(4, {author: 'он', album: 'к'}), фото(5, {deleted: true}), {id: 6, author: 'он', ts: 6, file: {id: 'ф6', mime: 'image/png', doc: true}}, фото(7, {author: 'он'})];
    Object.assign(c, ТИХО(), {id: 'a', me: 'я', db: {rooms: [{id: 'a', messages: письма}], users: [{id: 'я', name: 'Я'}, {id: 'он', name: 'Он'}]}, history: new Map(), withheld: new Map(), room: () => c.db.rooms[0], get: u => c.db.users.find(x => x.id === u), type: f => !f ? '' : f.doc ? 'file' : 'image', modal: нач.лист || '', sending: !!нач.шлют, rec: нач.пишут ? {active: () => true} : null, events: new AbortController(), icon: x => x, motion(){}, reduced: () => false, keyMenu(){},
      $: (s, el) => el ? el.querySelector(s) : U[s] || null, gestures: {reset(){ L.push('палец отпущен'); }}, closeAttach(){ L.push('скрепка закрыта'); }, getUrl: async f => 'u:' + f.id, media: async (id, save) => { L.push(['сохранить', id, save]); }, keepStill: (...a) => { L.push(['кадр', a[0], a[2], a[3]]); }, lend: f => 'кадр ' + f.id, openRelay: x => { L.push(['кому', x]); }, loadHaul: ids => ids.join(),
      jump: id => { L.push('к сообщению ' + id); }, respond: id => { L.push('ответ ' + id); }, haptic: k => { L.push(k); }, erase: async ids => { L.push('у всех ' + ids); if(нач.сбой) throw Error('нет'); }, eraseMine: ids => { L.push('у меня ' + ids); }, fail: e => { L.push('сбой: ' + e.message); }, readLast(){ L.push('прочитано'); },
      wirePhotoViewer: o => { t.о = o; return {open: x => { L.push(['открыто', x.items.map(i => i.id), x.index]); t.x = x; }, dismiss: x => { L.push('фото ' + (x.isAway ? 'уезжает' : 'в пузырь')); }}; }});
    const t = {c, L, U, сцена, картинка}; Object.assign(t, взять(m, D.снимки + '\nconst gallery=wireShots();', ['openShot', 'shots', 'backToShot', 'gallery', 'localRemovals'])); return t; };
  { const t = стол(); t.openShot(4); r['открыли'] = [t.L, t.c.modal, t.x.items.map(i => [i.id, i.name, i.ts, i.caption, i.album]), !!t.x.stage && t.x.stage === t.сцена && t.сцена !== t.U['.pvStage']]; const u = стол(); for(const id of [3, 5, 6, 99]) u.openShot(id); r['не снимок'] = [u.L, u.c.modal]; }
  { const t = стол(), {о} = t, можно = (id, нач) => { const x = (нач ? стол(нач) : t).о.can({id}); return [x.find, x.reply, x.forward, (x.erase || []).map(e => e[0])]; }; t.c.db.rooms[0].messages[6].folder = {}; r['что можно'] = {своё: можно(1), чужое: можно(4), 'ещё уходит': можно(7), 'шлют другое': можно(1, {шлют: true}), 'пишут голосовое': можно(1, {пишут: true}), 'уже нет': можно(99)};
    await о.save({id: 2}); r['откуда'] = [о.seat({id: 1}) === t.картинка, о.seat({id: 2}), о.home() === t.U['.roomAir'], о.area() === t.U['.feed'], о.behind() === t.U['.feed'], о.draft({id: 1, file: {id: 'ф1'}}), await о.load({file: {id: 'ф1'}}), t.L]; }
  const дело = async (имя, ids, нач) => { const t = стол(нач); t.о.act(имя, ids); await миг(); return t.L; }; r['дела'] = {переслать: await дело('forward', [1, 2]), 'показать в чате': await дело('find', [4]), ответить: await дело('reply', [4]), 'у всех': await дело('eraseAll', [1, 2]), 'у меня': await дело('eraseMine', [4]), 'не вышло': await дело('eraseAll', [1], {сбой: true})};
  { const уходит = (что, лист) => { const t = стол({лист}), сцена = узел('сцена'); t.о[что](сцена); return [t.c.modal, t.L, сцена.убран]; }; r['закрыли'] = [уходит('leave', 'photos'), уходит('leave', 'tall'), уходит('close', 'photos'), уходит('close', 'tall')]; const t = стол({лист: 'tall'}); t.backToShot(); r['лист над фото ушёл'] = [t.c.modal, t.сцена.inert, t.L]; }
  out['снимки'] = r; });

// ── папки листаются с середины строки ──
часть('папки', async () => { const m = мир(), rows = {getBoundingClientRect: () => ({left: 20, width: 400})}, reel = {}, с = (x, chat, папок = 1) => { Object.assign(m.ctx, {rows, reel, ready: () => true, folders: () => Array(папок).fill({id: 'ф'}), clearTurn(){}, rails: {close(){}}, version: () => 1, selected: 'all', turn: null}); return pager.start({scroll: reel, startX: 20 + x, chat}); };
  const {pager} = взять(m, D.листание, ['pager']);
  out['папки'] = [[10, 100, 108, 200, 292, 300, 390].map(x => с(x, {})), [10, 200, 390].map(x => с(x, null)), с(200, {}, 0)]; });

(async () => {
  for(const [имя, f] of ЧАСТИ){ try{ await f(); }catch(e){ БЕДЫ.push(имя + ': ' + String(e && e.stack || e).split('\n').slice(0, 2).join(' | ')); } }
  await миг();
  out['бил'] = бил;
  out.__беды = БЕДЫ;
  console.log(JSON.stringify(out));
})();
"""


def кусок(src, начало, конец="\n}\n"):
    """От строки, что начинается с «начало», до первого «конец»; такая строка в тексте одна."""
    первой = src.startswith(начало)
    n = src.count("\n" + начало) + первой                     # не выражением: текст большой, а берут из него раз пятьдесят на каждую порчу
    if n != 1:
        raise ValueError(f"«{начало}» встречается {n} раз")
    i = 0 if первой else src.index("\n" + начало) + 1
    return src[i:src.index(конец, i) + len(конец)]


def НАШ(код, имя, до):
    """Свой файл (team_ui/имя.js) внутри модуля целиком: от его первой строки до первой строки файла «до» или до строки пакета, что стоит следом."""
    первая = lambda x: (B.SRC / f"{x}.js").read_text(encoding="utf-8").split("\n", 1)[0] if (B.SRC / f"{x}.js").exists() else x
    начало = код.index("\n" + первая(имя) + "\n") + 1
    return код[начало:код.index("\n" + первая(до), начало) + 1]


def ПИСЬМА(код):
    """Отправка без ожидания целиком (team_ui/letters.js внутри модуля) и её кнопки."""
    return (код[код.index(" const unsent=new Map()"):код.index(" async function submit(){")] + "async function письмо(a,k){switch(a){\n"
            + кусок(код, "   case 'retryText':case 'dropText':{", "\n   }\n") + "}}\n")


def работа(eq, тексты):
    код, связь = тексты["код"], тексты["связка"]
    try:
        пружины = связь[связь.index("// ── пружины ──"):связь.index("// ── сообщение под пальцем ──")]
        вход = {
            "связка": "\n".join(["let FEEL=()=>{}\n", кусок(связь, "const HUSH=(()=>{", "\n})()\n"), кусок(связь, "function wakePlayer("),
                                 кусок(связь, "async function copyOut("), кусок(связь, "function openOut(")]),
            "ссылки": "\n".join(кусок(код, имя) for имя in ("function* messageURLs(", "function messageLinks(", "function messageText(")),
            "буфер": кусок(код, "function wireClipboard("),
            "запись": НАШ(код, "kind", "// The transport lives"),
            "вывоз": кусок(код, "async function exportRecording("),
            "плеер": НАШ(код, "deck", "print") + кусок(код, "function wirePlayback("),
            "раздел": кусок(код, "const reelTop=", "\n") + связь[связь.index("let SHADOW=null"):связь.index("// Ссылка на скачивание в телеграме")]
                      + связь[связь.index("//==[after]"):],
            "отклик": связь[связь.index("let FEEL="):связь.index("// Двадцатая доля секунды тишины")],
            "чат": кусок(код, " async function openChat(rid){", "\n }\n"),
            "альбом": "".join(кусок(код, имя, "\n }\n") for имя in (" function choosePhotos(files){", " function dropPhoto(index){", " function choose(f,voice=false,", " function albumRows(visible){",
                                                                " function mosaic(photos){", " async function submit(){")) + ПИСЬМА(код),
            "письма": кусок(код, " async function submit(){", "\n }\n") + ПИСЬМА(код) + кусок(код, " const latest=r=>", "\n") + "const CLOCK='[часы]',FAILED='[не ушло]';\n"
                      + кусок(код, " const tick=(r,m)=>", "\n"),
            "строка": код[код.index(" // ── строка на месте ──\n"):код.index(" // ── лента расступается ──\n")],
            "пыль": пружины + НАШ(код, "dust", "fold"),
            "снимок": НАШ(код, "print", "dust"),
            "экран": кусок(связь, "function stretch(") + кусок(связь, "function openPart("),
            "лоток": кусок(связь, "function trayOf("),
            "место": кусок(код, " function placePhoto(img,url){", "\n }\n"),
            "папки": код[код.index(" function release(){\n   session?.abort();session=null;editor=null\n"):код.index(" function layer(type,html='',anchor){")]
                     + кусок(код, " function dispatch(key,b){", "\n }\n") + кусок(код, " function edit(f,mode){", "\n }\n"),
            "скрепка": кусок(код, " function closeAttach(){", "\n") + кусок(код, " function openAttach(){", "\n }\n") + "function пункт(a){switch(a){\n"
                       + кусок(код, "   case 'photos':case 'docs':case 'camera':case 'audioFile':{", "\n   }\n") + "}}\n",
            "ушли": "const можно={" + кусок(код, "    canPlay(rid,m){", "\n    },\n") + "}\n" + кусок(код, " function restTrack(){", "\n }\n") + кусок(код, " bind(document,'visibilitychange',()=>{if(!document.hidden){poll()", "\n") + кусок(код, " function teardown(){", "\n }\n") + кусок(код, " function watchPins(feed){", "\n }\n"),
            "выбор": пружины + кусок(код, " const messages=r=>", "\n") + кусок(код, " const msg=k=>", "\n") + кусок(код, " function albumIds(mid){", "\n }\n") + НАШ(код, "pick", "relay"),
            "пересылка": "".join(кусок(код, имя, "\n") for имя in (" const messages=r=>", " const msg=k=>")) + кусок(код, " function albumIds(mid){", "\n }\n") + НАШ(код, "pick", "relay") + НАШ(код, "relay", "menu")
                         + ПИСЬМА(код) + кусок(код, " async function submit(){", "\n }\n") + "const CLOCK='',FAILED='';\n",
            "голос": кусок(код, " const messages=r=>", "\n") + НАШ(код, "voice", "round"),
            "кружок": НАШ(код, "round", "foot"),
            "любимые": кусок(код, " const FIRST_MOODS=", "\n") + код[код.index(" const HABIT="):код.index(" function moodSets(){")],
            "поле": НАШ(код, "foot", " // One transport drives both the top player"),
            "полоска": НАШ(код, "deck", "print"),
            "карточка": "".join(кусок(код, имя) for имя in ("function* messageURLs(", "function messageLinks(", "function wireShared(")) + НАШ(код, "paper", "deck") + НАШ(код, "deck", "print"),
            "складка": НАШ(код, "fold", "reel"),
            "список": НАШ(код, "fold", "reel") + НАШ(код, "reel", "kind"),
            "чужое": кусок(код, "    let remote\n", "   validatePlayback()\n").replace("   validatePlayback()\n", ""),
            "очередь": кусок(код, " const outbox=new Map()", "\n   return item\n }\n") + ПИСЬМА(код) + "async function кнопка(a,k){switch(a){\n"
                       + кусок(код, "   case 'retryRecord':case 'dropRecord':case 'stopRecord':{", "\n   }\n") + "}}\n",
            "снимки": кусок(код, " const messages=r=>", "\n") + кусок(код, " const msg=k=>", "\n") + НАШ(код, "shots", " async function media(mid,save){"),
            "листание": "const pager={\n" + кусок(код, "   start(d){\n     if(d.scroll!==reel", "\n   },\n") + "}\n",
        }
    except ValueError as e:
        eq("Д0 куски модуля и связки нашлись", str(e), "")
        return False
    o, ошибка = _node(JS_МОДУЛЬ, вход)
    if not ошибка and o["__разбор"]:
        ошибка = "код не разбирается — " + o["__разбор"]
    if not ошибка and o["__беды"]:
        ошибка = "сценарий сорвался — " + "; ".join(o["__беды"])[:600]
    if ошибка:
        eq("Д0 модуль исполнился", ошибка, "")
        return False

    # ссылки
    адрес = "https://example.org/a?b=1&amp;c=2"
    eq("Д1 ссылка в сообщении: адрес целиком, написание — как у человека, запятая и точка после неё — уже текст", o["ссылка"],
       [[адрес, адрес], ["http://example.org/x", "HTTP://example.org/x"]])
    eq("Д2 вокруг ссылки — текст, а не разметка; открытая страница нашу не видит", o["текст вокруг"],
       '&lt;b&gt;жирно&lt;/b&gt; <a class="messageLink cursor-interaction" href="http://example.org/" target="_blank" rel="noopener noreferrer" '
       'referrerpolicy="no-referrer">http://example.org</a> &quot;x&quot;')
    eq("Д3 не ссылки: другие схемы, адрес с именем и паролем, середина слова", o["не ссылки"], [])
    eq("Д4 где наружу нельзя — подчёркнуто, но не открывается", o["без выхода наружу"], '<span class="messageLink">https://example.org</span>')
    eq("Д5 ссылки сообщения — из текста и подписей, без повторов", o["ссылки сообщения"], ["https://example.org/1", "http://example.org/2"])
    вкладка = [[], [["https://example.org/a", "_blank", "noopener"]]]
    eq("Д6 ссылку открывает телеграм; в браузере и при его отказе — новая вкладка без доступа к нашей странице", o["переход"],
       {"в телеграме": [["https://example.org/a"], []], "в браузере": вкладка, "телеграм отказал": вкладка})

    # копирование
    коп = Пусто(o["копирование"] or {})
    вышло = {"в_буфере": ["текст"], "сказано": [], "сразу": [True, "Скопировано"], "секунду": True, "потом": [False, True, 1]}
    eq("Д7 скопировано: текст в буфере, значок на секунду сменился галочкой и вернулся", коп["буфер открыт"], {**вышло, "поля": []})
    eq("Д8 буфер телеграма закрыт или его нет — копируем через поле и убираем его", [коп["буфер закрыт"], коп["буфера нет"]], [{**вышло, "поля": [True]}] * 2)
    eq("Д9 не скопировалось — сказано словами, галочки нет", коп["не вышло"],
       {"в_буфере": [], "сказано": ["Не удалось скопировать"], "сразу": [False, ""], "секунду": False, "потом": [False, True, 0], "поля": [True]})
    eq("Д10 копировать нечего — ничего и не происходит", коп["нечего"],
       {"в_буфере": [], "сказано": [], "сразу": [False, ""], "секунду": False, "потом": [False, False, 0], "поля": []})

    # запись: одна кнопка
    ГОЛОС, КРУГ = "Записать голосовое", "Записать видеосообщение"
    звук = {"channelCount": {"ideal": 1}, "echoCancellation": False, "noiseSuppression": False, "autoGainControl": False}
    eq("Д11 короткое касание меняет микрофон и кружок: ничего не пишет и доступ не спрашивает; дрогнул и нажал дважды — один раз, увёл палец — ни разу, щелчок без пальца — меняет", o["касание"],
       [[["voice", ГОЛОС], ["round", КРУГ], ["round", КРУГ], ["voice", ГОЛОС]], 0, 0, "voice", "round"])
    г = Пусто(o["голосовое"] or {})
    eq("Д12 голосовое по удержанию: микрофон как есть — без самоусиления, шумоподавления и эхоподавления", г["доступ"], [{"audio": звук, "video": False}])
    eq("Д13 голосовое пишется на 128 кбит/с", г["поток"], [{"mimeType": "audio/webm;codecs=opus", "audioBitsPerSecond": 128000}])
    eq("Д14 палец убран — сообщение уже в ленте, с волной из ста столбиков, а файл догоняет; поле на месте, микрофон выключен, нетронутую запись не пересобираем",
       [г["идёт"], г["сразу"], г["ушло"], г["волна"], г["ошибки"], г["выключено"], г["сцена"], г["собирали"]],
       [[["recording"], True, True, ["recording"]], [[2.11, False, "ждём"], False, False], [[2.11, False, ["voice.webm", "audio/webm"]]], [100, 1], [], [[True]], ["появилась", "ушла: sent"], 0])
    eq("Д15 голосовое — не дольше двух минут, кружок — минуты: дальше сам встаёт на паузу, записанное цело, микрофон выключен", o["предел"],
       {"голосовое": [120, ["замок", "пауза"], "paused", 0, True], "кружок": [59.5, ["пауза", "ролик"], "paused", 0, True]})
    к = Пусто(o["кружок"] or {})
    eq("Д16 кружок по удержанию: камера на себя, квадрат 480, звук — как у голосового", к["доступ"],
       [{"audio": звук, "video": {"facingMode": {"ideal": "user"}, "width": {"ideal": 480}, "height": {"ideal": 480}, "aspectRatio": {"ideal": 1},
                                  "frameRate": {"ideal": 30, "max": 30}}}])
    eq("Д17 кружок: 64 кбит/с звука и 0,9 Мбит/с картинки — минута проходит в десять мегабайт", к["поток"],
       [{"mimeType": "video/webm;codecs=vp8,opus", "audioBitsPerSecond": 64000, "videoBitsPerSecond": 900000}])
    eq("Д18 палец убран — ушёл кружок, волны у него нет, камера и микрофон выключены", [к["ушло"], к["волна"], к["ошибки"], к["выключено"], к["сцена"]],
       [[[2.11, True, ["round.webm", "video/webm"]]], None, [], [[True, True]], ["появилась", "камера видна", "ушла: sent"]])
    eq("Д19 отпустили: далеко влево или бросили — отмена, высоко вверх или бросили — замок, чуть — отправка; решает сторона, в которую увели дальше", o["куда отпустили"],
       {"чуть влево": "ушла: sent", "далеко влево": "ушла: cancelled", "бросил влево": "ушла: cancelled", "чуть вверх": "ушла: sent", "высоко": "замок", "бросил вверх": "замок", "наискось, выше": "замок"})
    ку = Пусто(o["куски"] or {})
    eq("Д20 запись из кусков: выбранное — по всем кускам, волна — от самого громкого места в выбранном, собирают заново только обрезанное и дописанное", {k: ку[k] for k in ("всего", "серединка", "первый", "ничего", "волна", "волна первого", "собирали", "обрезали", "пусто")},
       {"всего": 2, "серединка": [[0.5, 1], [0, 0.5]], "первый": [[0, 1]], "ничего": [], "волна": [0.25, 0.25, 1, 1], "волна первого": [1, 1], "собирали": [[[0, 1], [0, 1]]], "обрезали": [0.5, [[0.25, 0.75]]], "пусто": "Записи нет"})
    eq("Д206 рисунок на паузе: ровная и тихая речь видна, один хлопок не прижимает остальное к полу, в тишине столбики лежат", ку["рисунки"],
       {"ровно": [0.56] * 4, "тихо": [0.45] * 4, "хлопок": [0.11, 0.11, 1, 0.11], "тишина": [0] * 4})
    eq("Д21 уровень: тихая речь видна, громкое — в полный рост, дальше — от самого громкого за последние секунды", o["уровень"], [0.21, 0.7, 0.35, 0.01])
    eq("Д22 голосовое короче полсекунды и кружок короче секунды не уходят, ошибки нет, микрофон выключен", o["коротко"],
       {"голосовое": [[], [], True, False, "ушла: dropped"], "кружок": [[], [], True, False, "ушла: dropped"], "голосовое подлиннее": [[[0.61, False, ["voice.webm", "audio/webm"]]], [], True, False, "ушла: sent"]})
    eq("Д23 влево дальше ста пятидесяти — отмена, отпускать не надо: микрофон выключен, поле на месте", o["влево"], [[True, 140], [False, [[True]], False], 0, [], "ушла: cancelled"])
    eq("Д24 вверх — замок: палец убран, запись идёт; отправляет кнопка", o["замок"], ["замок", [["recording"], 0, True], [[4.35, False, ["voice.webm", "audio/webm"]]], [[True]]])
    eq("Д25 палец убрали раньше разрешения — микрофон включённым не остаётся", o["до разрешения"], [1, [[True]], 0, 0, [], False])
    д = Пусто(o["доступ"] or {})
    НЕ_ДАЛИ = "Разрешите доступ к микрофону в настройках устройства."
    eq("Д26 в доступе отказано — сказано, где разрешить; запрещён давно — не спрашиваем; спросят впервые — запись начнётся со следующего раза", [д["не дали"], д["запрещён давно"], д["спросят впервые"], д["камеру запретили"]],
       [[[НЕ_ДАЛИ], False, False, "ушла: dropped"], [[НЕ_ДАЛИ], 0, 0], [[1, 0, [[True]]], [], 1, True], [True, ["Разрешите доступ к камере и микрофону в настройках устройства."]]])
    eq("Д27 нет микрофона и камеры — слова без совета открыть по HTTPS", o["нет устройств"],
       [["Микрофон недоступен. Прикрепите аудиофайл."], ["Камера недоступна."]])
    eq("Д28 кнопка выключена на время разговора: не пишет, режим не меняет, палец не держит", o["выключена"], ["voice", 0, 0, False])
    п = Пусто(o["прервали"] or {})
    eq("Д29 чат закрыли — запись брошена; позвонили — ждёт на паузе; палец отняла система — заперлась; микрофон при этом не остаётся включённым", [п["чат закрыли"], п["позвонили"], п["палец отняли"], п["отняли, пока спрашивал доступ"], п["второй палец"]],
       [[False, 0, [[True]], "ушла: cancelled"], [True, "paused", [[True]], True], [True, "замок", "recording"], [False, [[True]]], [True, 1, 0]])
    eq("Д29а браузер записи так и не отдал — через четыре секунды сообщению сказано, что файла не будет", п["браузер записи не отдал"], [[[1.11, False, "ждём"]], [[1.11, False, None]], [[True]]])
    eq("Д51 пауза времени не пишет и выключает микрофон, её слушают; «дальше» дописывает, обрезанное собирается из кусков", o["пауза и правка"],
       [[[1.09, "paused", "inactive", [True]], [1.09, "paused", "inactive", [True]], [1.09, "recording", "recording", [True, False], True], [2.09, "paused", "inactive", [True, True]]],
        ["звук voice.wav", True, [0, True], False, 0], [[1, False, ["voice.wav", "audio/wav"]]], [[[0.5, 1.09], [0, 0.41]]], "idle", ["появилась", "замок", "пауза", "дальше", "пауза", "ушла: sent"]])
    eq("Д52а записанное удалили — ничего не уходит, поле на месте", o["удалил"], [0, False, False, "ушла: deleted", "idle"])
    eq("Д52б с клавиатуры: пробел держат — запись, стрелка вверх — замок, отпустили — пишет дальше", o["клавишей"], [1, [True, "замок"], 1])

    # запись после обрезки
    об = Пусто(o["обрезка"] or {})
    eq("Д30 запись после обрезки — WAV: один канал, 32 кГц, 16 бит, ровно выбранные куски", [об["файл"], об["вид"], об["длина"], об["декодер"]],
       [["voice.wav", "audio/wav"], ["RIFF", "WAVEfmt ", 1, 1, 32000, 16], 64000, [[1, 32000]]])
    eq("Д31 края кусков — плавно: на склейке ноль, щелчка нет", [об["начало"], об["стык"], об["конец"]], [[0, 14746, 29491], [14746, 0, 0, -7373], 0])
    eq("Д32 тихая запись перед 16 битами поднята до полной шкалы, куски — в прежнем отношении", [об["середина"], об["вторая"]], [29491, -14746])
    eq("Д33 запись больше десяти мегабайт в обработку не идёт", o["обрезка: больше десяти мегабайт"], "Не удалось обработать запись в этом браузере.")

    # верхний плеер
    eq("Д34 проигрыватель разбужен в самом нажатии и играет запись сам: второго не заводим", o["разбужен"],
       [[1, True, 1, True], 1, "blob:запись1", False, False, []])
    eq("Д35 запись не доехала — проигрыватель остановлен, сказано словами", o["не доехала"], [[[True, True]], ["Не удалось загрузить аудио"], True])
    eq("Д36 запись приехала, когда плеер уже закрыли, или это не звук — разбуженный проигрыватель остановлен", o["уже не нужна"],
       [[1, True, True, []], [[True], True, ["Файл недоступен"]]])
    под = o["подписи"] or {}
    eq("Д37 плеер: имя и вид записи, в группе — её название, у музыки — название и отправитель", {k: v[0] for k, v in под.items()},
       {"голосовое": ["Артём", "Голосовое сообщение"], "голосовое в группе": ["Олеся", "Смена B3"], "музыка": ["Песня", "Олеся"],
        "кружок": ["Артём", "Видеосообщение"], "кружок в группе": ["Артём", "Смена B3"], "видео": ["Артём", "Видео"]})
    eq("Д38 линия перемотки — у голосовых, музыки и видео; у кружка её нет", {k: v[1] for k, v in под.items()},
       {"голосовое": [False, False], "голосовое в группе": [False, False], "музыка": [False, False], "кружок": [True, True],
        "кружок в группе": [True, True], "видео": [False, False]})
    едет = Пусто(o["следующая едет"] or {})
    eq("Д52 следующая запись едет, а полоска стоит и подписана ею; у кружка без линии; закрыли — ответа не ждут", [едет[k] for k in (
        "едет", "приехала", "кружок едет", "закрыли, пока ехал")],
       [[False, ["Олеся", "Смена B3"], None, True], [False, 2, False], [False, ["Артём", "Видеосообщение"], [True, True], True], [True, False]])
    eq("Д52а следующая не доехала — полоски нет, сказано словами", едет["не доехала"], [True, ["Не удалось загрузить аудио"]])
    eq("Д39 скорость касанием: 1× → 1.5× → 2× → 1×; следующее голосовое — с выбранной, музыка — с обычной", o["скорость"],
       [["1X", "1.5X", "2X", "1X", "1.5X"], [1.5, 1.5, "1.5X"], 1, 1.5])
    мс = Пусто(o["меню скорости"] or {})
    eq("Д40 удержание скорости открывает меню, и оно остаётся, когда палец убран", мс["шаг"], [True, True, False, False])
    eq("Д41 в меню — ползунок от 0.2 до 2.5 и список «0.5x · Обычная · 1.5x · 2x»", [мс["ползунок"], мс["края"], мс["список"]],
       [[2, 25, 10], ["2.5X", "0.2X"], [["0.5", "0.5x"], ["1", "Обычная"], ["1.5", "1.5x"], ["2", "2x"]]])
    eq("Д42 выбрали скорость в списке — она стоит, отмечена, меню закрыто", мс["выбор"], ["1.5X", True, ["false", "false", "true", "false"]])
    eq("Д42а закрытое меню скорости тает в кнопку, открытое — нет", мс["уходит"], [["scale(.3)", True]])
    eq("Д43 плеер: переход к сообщению, пауза и снова звук; закрыли — звук остановлен, плеера нет", o["управление"],
       [[["d", 1]], True, False, True, True, [1], None])
    eq("Д44 доиграло, а дальше нечего — плеер закрылся сам: и кружок, вставший в конце, и голосовое", o["доиграло"], [False, True, [4], True, [1]])
    под = Пусто(o["подряд"] or {})
    eq("Д44а доиграло, а дальше есть — играет следующее, и тем же проигрывателем: полоска стоит до последнего", [под["ряд"], под["спросили"]],
       [[[2, False, 1], [3, False, 1], [None, True, 1]], [1, 2, 3]])
    eq("Д44б запись пошла — чату сказано один раз; о музыке не говорит", [под["начато"], под["музыка"]], [[1, 2, 3], []])

    # раздел на странице
    eq("Д45 пока едут данные, стрелка выхода — та же, что рисует пакет", [o["стрелка выхода"], код.count(
        "btn('leaveSection','Вернуться в AMBAR',icon('ChevronLeft',23),'ic glass exitTeam'")],
       [["cursor-interaction ic glass exitTeam hubClose", "Вернуться в AMBAR", "hubClose", "23"], 1])
    eq("Д46 раздел закрыт — невидим и нажатий не берёт; открыт — виден, страница об этом знает, выход отдан пакету", o["раздел открыт"],
       ["ambarTeam", ["0", True, False, False], ["1", False, True, True], [True], False, "function"])
    eq("Д47 стрелка пакета закрывает раздел: запись, звук и кружки выключены, страница отпущена; под экраном вызова раздел не на виду",
       o["раздел закрыт стрелкой"], [True, ["0", True, False, False], True, ["pause"], [True, False]])
    eq("Д48 открыли снова — прочитано, кружки идут дальше", o["раздел открыт снова"], [["1", False, True, True], ["seen", "resume"]])
    eq("Д49 разговор кончился — через полсекунды прочитано, кружки идут дальше", o["звонок кончился"], [[], ["seen", "resume"]])
    eq("Д50 раздел убран — пакет остановлен и снят со страницы", o["раздел убран"], [["0", True, False, False], True, ["pause", "destroy"]])

    кк = Пусто(o["кнопки камеры"] or {})
    eq("Д29б «Другая камера» и вспышка выходят один раз и не мигают; камера одна — кнопки нет, и второй раз она не мелькает", [кк["телефон"], кк["компьютер"], кк["телефон с одной камерой"]],
       [[["камера 1", "вспышка 1"], []] * 2, [["вспышка 1"], []] * 2, [["камера 1", "вспышка 1"], ["камера 0"], ["вспышка 1"], []]])
    eq("Д29в сзади фонарика нет — вспышка ушла; повернули обратно — вернулась", кк["сзади без фонарика"], [["вспышка 0"], ["вспышка 1"]])
    # отклик: что почувствовал палец
    бил = Пусто(o["бил"] or {})
    eq("Д53 запись: касание и начало — light, ушло — selection, замок — rigid, слишком коротко и отказ — error, отмена — без удара", [бил[k] for k in (
        "касание", "удержал и отпустил", "отмена влево", "замок и отправка", "отпустил до разрешения", "коротко: голосовое", "в доступе отказали", "удалил записанное")],
       [["light"] * 2, ["light", "selection"], ["light"], ["light", "rigid", "selection"], ["light", "error"], ["light", "error"], ["light", "error"], ["light"]])
    eq("Д54 запись: пауза, слушать, дальше — по одному light", бил["замок, пауза, слушать, дальше, пауза, отправка"], ["light", "rigid"] + ["light"] * 4 + ["selection"])
    eq("Д55 скорость: касание, насечка ползунка и выбор — selection, меню по удержанию — medium",
       [бил["скорость касанием"], бил["меню скорости: удержал, две насечки, выбрал"]], [[""] * 4, ["medium", "", "", ""]])
    отк = Пусто(o["отклик раздела"] or {})
    eq("Д56 отклик уходит странице видом и силой; без вида — selection", отк["вид и сила"], ["medium @0", "soft:0.5 @50", "selection @100"])
    eq("Д57 не чаще раза в сорок миллисекунд", отк["чаще сорока миллисекунд"], ["light @0", "rigid @40"])
    eq("Д58 успех, отказ и предупреждение не теряются: придут сразу за окном", отк["итог не теряется"],
       ["light @0", "success @41", "rigid @100", "error @141", "light @200", "warning @241"])
    eq("Д59 мягкий удар обратно через порог вдогонку не бьёт: он или вовремя, или никак", отк["возврат через порог"], ["medium @0", "soft:0.5 @100"])
    eq("Д60 один и тот же вид подряд — один удар; страницы не видно — ни одного", [отк["тот же вид подряд"], отк["страницы не видно"]], [["error @0"], []])
    eq("Д61 чужое сообщение, звонок и конец разговора раздел не бьют; раздел убран — тоже тихо; скопировал — success",
       [отк["чужие события"], отк["раздел убран"], отк["скопировано"]], [0, 0, ["success"]])
    eq("Д62 порог жеста: один удар в миг перехода, обратно — мягче, на самой границе не дребезжит", o["порог"],
       [["60 medium", "56 soft:0.5", "60 medium"], ["72 light"]])
    eq("Д63 действие с чатом: лёгкое бьёт сразу, необратимое — жёстче, остальное — когда сервер подтвердил; удаление бьёт в своём окне", o["действия"],
       {**{к: "сразу light" for к in ("react", "pin", "pinRoom", "muteRoom", "archiveRoom", "markRoom", "decline", "roomsAction: в архив")},
        **{к: "сразу rigid" for к in ("hideRoom", "clearHistory", "remove", "leave", "roomsAction: удалить")},
        **{к: "" for к in ("delete", "deleteMany", "undelete", "direct")}, "forward": "потом success", "join": "потом success"})
    eq("Д64 свайп ударил на пороге — нажатие, которым он исполнен, молчит; следующее бьёт снова", o["свайп ударил на пороге — нажатие молчит"], [0, ["light", "light"]])
    eq("Д65 вкладку подняла линза — выбор на отпускании молчит", o["линза"], [True, False, False])

    # что знает приложение и куда ведёт уведомление
    вид, НЕТ = Пусто(o["вид"] or {}), [False, None, None]
    eq("Д66 приложение знает раздел, вкладку и чат — и слышит только о перемене", [вид[k] for k in (
        "до открытия", "открыли", "ничего не сменилось", "вкладка и чат разом", "вышли из чата", "пришло чужое сообщение")],
       [[], [[True, "calls", None]], [], [[True, "chats", "r1"]], [[True, "chats", None]], []])
    eq("Д66а что сейчас выберут, приложение слышит от раздела", вид["что выбирают"], ["выбор photos", "выбор docs"])
    eq("Д67 закрыли, сменили человека, убрали раздел — приложение знает, что на экране ничего нет", [вид[k] for k in (
        "закрыли", "закрыли ещё раз", "сменился человек", "раздел убран")], [[НЕТ], [], [НЕТ, [True, "calls", None]], [НЕТ]])
    ув = Пусто(o["чат из уведомления"] or {})
    eq("Д68 чат из уведомления открывается, как только приехали данные, — один раз; и если раздел уже был открыт", [ув["данных ещё нет"], ув["раздел открыт, данные едут"]],
       [[[], ["r1"], [True, "chats", "r1"]]] * 2)
    eq("Д69 и при открытом разделе, и после закрытого; простое открытие в чат не возвращает", [ув["раздел открыт"], ув["раздел закрыт"]],
       [[["r1", "r2"], [True, "chats", "r2"]]] * 2)
    eq("Д70 закрыли, не дождавшись, — сам потом не откроется; подпись устарела — откроется после нового входа",
       [ув["закрыли, не дождавшись"], ув["подпись устарела, вошли заново"]], [[], [[], ["r1"]]])
    ч = Пусто(o["чат по номеру"] or {})
    В_ЧАТ, ЧАТЫ = ["чат b", "страница dialog", 6], ["лист", "чат null", "вкладка chats", "страница inbox", 6]
    СПЕРВА = ["«Сначала завершите запись или отправку сообщения»", 0]
    eq("Д71 чат по номеру — из списка, другого чата и «Звонков»; листы, профили и поиск закрыты, а чужая карточка ждёт, пока чат на неё наедет", [ч[k] for k in (
        "из списка", "из другого чата", "тот же, но открыты «Звонки»")], [["карточка", "лист", *В_ЧАТ]] * 2 + [["лист", "чат a", "страница dialog", 6]])
    eq("Д72 тот же чат заново не собирается: вниз и прочитано", ч["тот же чат"], ["лист", "вниз", "прочитано", 6])
    eq("Д73 чата на странице ещё нет — спросили сервер и открыли", ч["чат новый, на странице его ещё нет"], ["обновить", "карточка", "лист", "чат н", "страница dialog", 6])
    eq("Д74 чата уже нет — просто «Чаты», без ошибки; из архива выходим", [ч["чата нет"], ч["чат скрыт"], ч["чата нет, открыт архив"]],
       [["обновить", *ЧАТЫ]] * 2 + [["обновить", "лист", "чат null", "архив false", *ЧАТЫ[2:]]])
    eq("Д75 чата нет и связи нет — «Чаты», о связи сказано", ч["чата нет и связи нет"], ["обновить", "сбой", *ЧАТЫ])
    eq("Д75а наш вопрос обогнал другой — спрашиваем ещё, а не говорим, что чата нет; но не без конца", [ч["ответ обогнали дважды"], ч["обгоняют без конца"]],
       [["обновить"] * 3 + ["карточка", "лист", "чат н", "страница dialog", 6], ["обновить"] * 5 + ЧАТЫ])
    eq("Д76 запись и выбранный файл не бросаем: сказано словами; свой чат — открыт", [ч["идёт запись"], ч["выбран файл"], ч["идёт запись, чат тот же"]],
       [СПЕРВА, СПЕРВА, ["лист", "вниз", "прочитано", 6]])
    eq("Д77 правка и выбор сообщений в другой чат не переезжают", [ч["правка сообщения"], ч["правка, чат тот же"], ч["выбраны сообщения"], ч["отбор чатов"]],
       [["правка снята", "карточка", "лист", *В_ЧАТ], ["лист", "вниз", "прочитано", 6], ["карточка", "лист", "выбор снят", *В_ЧАТ], ["карточка", "лист", "отбор false", *В_ЧАТ]])
    eq("Д78 идёт отправка — дожидаемся её; раздел убран — ничего", [ч["дождался отправки"], ч["раздел убран"]], [["ушло", "карточка", "лист", *В_ЧАТ], [0]])

    # альбом
    а = Пусто(o["альбом"] or {})
    посылка = lambda n, имя="имя1", текст="", ответ=None: {"op": "send", "room": "a", "text": текст, "nonce": имя, "reply": ответ, "files": [f"id-ф{i + 1}" for i in range(n)]}
    eq("Д79 альбом: фото грузятся по порядку и уходят одной отправкой, с подписью и ответом; поле свободно", а["отправка"],
       [["ф1", "ф2", "ф3", посылка(3, текст="подпись", ответ=7)], None, "", None])
    eq("Д80 связь пропала посреди загрузки — догружает недостающее и шлёт под тем же именем", а["сбой посреди загрузки"], [2, ["ф1", "ф2", "ф2", "ф3", посылка(3)]])
    eq("Д81 сервер просит заново — снимки загружены снова, имя новое", а["сервер отказал"], ["ф1", "ф2", посылка(2), "сбой: занято", "ф1", "ф2", посылка(2, "имя2")])
    eq("Д82 до десяти фото; больше, видео среди фото и тяжёлое фото — сказано словами; одно — обычное фото", а["сколько и чего"], [
        [[], 10], [["«В альбом можно добавить до 10 фото»"], None], [["«В альбом можно добавить только фотографии. Видео отправьте отдельно.»"], None],
        [[], 2], [["«Проверьте размер каждого фото. Максимум 60 МБ.»"], None], [[], "ф1"]])
    eq("Д83 лишнее фото убирается до отправки; осталось одно — обычное фото", а["убрали лишнее"], [[2, "ф2"], False, "ф2"])
    eq("Д84 в ленте альбом — одной плиткой: ключ и автор общие, не больше десяти; фото без ключа — отдельно", а["лента"], [[[1, 2], [3], 4, [5, 6]], [10, 2]])
    eq("Д85 плитка от двух до десяти фото: все на месте, ряды полные", а["плитка"], [True] * 9)

    # меню скрепки
    к = Пусто(o["скрепка"] or {})
    eq("Д86 меню скрепки: фото и видео, камера, файл, аудио", к["меню"], [["attachment «Прикрепить»", "light"],
       [["photos", "Фото и видео"], ["camera", "Камера"], ["docs", "Файл"], ["audioFile", "Аудио"]]])
    eq("Д87 второй раз, поверх записи и из закрытого меню не открывается", [к["второй раз"], к["идёт запись"], к["меню уже закрыто"]], [2, [], []])
    eq("Д88 каждый пункт — своё: фото — сразу несколько, камера — камера, файл и аудио — свои виды; что выбирают, сказано раньше", к["пункты"], [
        ["закрыто", "сейчас photos", ".upload", True, "image/*,video/*"], ["закрыто", "сейчас camera", ".camera", False, "image/*"],
        ["закрыто", "сейчас docs", ".upload", False, ".pdf,.docx,.xlsx,.pptx,.zip,.txt,audio/*"], ["закрыто", "сейчас audioFile", ".upload", False, "audio/*"]])
    eq("Д89 меню за ручку: недотянул — на месте, перешёл порог — закрыто, вернул — нет", к["ручка"], [[], ["light", "закрыто"], ["light", "soft:0.5"]])

    # удаление у всех и рассыпание
    у = Пусто(o["удаление"] or {})
    У_ВСЕХ, У_МЕНЯ, СПИСОК = "[eraseAll|Удалить у всех]", "[eraseMine|Удалить у меня]", ["rigid", "лист закрыт", "«Список сообщений изменился. Выберите сообщения ещё раз.»"]
    eq("Д90 своё удаляют у всех или у себя, чужое — только у себя; одно — строками меню, выбранные — из корзины; удалённое и пустое не спрашивают", у["вопрос"],
       [["меню: " + У_ВСЕХ + У_МЕНЯ, "меню: " + У_МЕНЯ], ["корзина: " + У_ВСЕХ + У_МЕНЯ, "корзина: " + У_МЕНЯ]])
    eq("Д91 корзина раскрывается в меню из самой кнопки, левый нижний угол общий; передумали — той же дорогой обратно", у["корзина"],
       [[".pkPlate", ["16px", "840px", "44px", "44px"], ["16px", "788px", "250px", "96px"], 500], "erase", [".pkPlate", ["16px", "788px", "250px", "96px"], ["16px", "840px", "44px", "44px"], 317], "hidden", ""])
    eq("Д92 у всех: рассыпается сразу, не дожидаясь сервера, и своё второй раз не рассыплется", у["у всех"],
       [["rigid", "лист закрыт", "снимок 1", "лента без 1", "рассыпать 1"], ["delete 1, своих 1", "лента без 1"], 0])
    eq("Д93 выбранные уходят одной просьбой, выбор снят; альбом — весь, с какого фото ни начни; поднятое в меню рассыпается само", у["несколько и альбом"],
       ["deleteMany 1,2,3, своих 3", "", ["rigid", "лист закрыт", "снимок 4,5,6,7, поднятое", "лента без 4,5,6,7", "рассыпать 4,5,6,7", "deleteMany 4,5,6,7, своих 4", "лента без 4,5,6,7"], "erase"])
    eq("Д94 сервер отказал — сообщение вернулось: соседи расступаются, само проступает на своём месте", [у["сервер отказал"], у["вернулось на место"]],
       [[["delete 1, своих 1", "лента без ", "плашка ушла", "сбой: нет"], 0], [["ряд 2", 0, 200], ["ряд 3", "translateY(-40px)", 400]]])
    eq("Д94а вернулось, пока ещё сыплется, — пыль тает; возвращать нечего — не трогаем", у["пыль под вернувшимся"], [["пыль тает"], []])
    eq("Д94б меню кнопки у фото растёт от неё внутрь экрана; выбрали — один раз; нажали мимо — закрылось без выбора", у["меню у фото"],
       [[["380px", "20px", "44px", "44px"], ["174px", "20px", "250px", "96px"]], ["find"], True, True, False, False, []])
    eq("Д95 пока думал, сообщения не стало, сменился чат или оно чужое — ничего не удалено, сказано словами", у["список сменился"], [СПИСОК] * 3)
    eq("Д96 у себя: пропадает сразу, на плашке сколько и «Отмена», сервер узнаёт через пять секунд", [у["у себя"], у["счёт"]],
       [[["rigid", "лист закрыт", "снимок 1,2", "лента без 1,2", "рассыпать 1,2"], "<span>2 сообщения удалены</span>[undoBack|Отмена]", 0, ["плашка ушла", "deleteMine a 1,2"], "1,2"], ["1 сообщение удалено", "5 сообщений удалено"]])
    eq("Д96а передумал — вернулось, сервер ничего не узнал; сервер отказал — тоже вернулось, и сказано", [у["у себя, но передумал"], у["у себя, а сервер отказал"]],
       [[["плашка ушла", "лента без "], ""], [["плашка ушла", "deleteMine a 1", "лента без ", "ошибка: нет"], ""]])
    eq("Д207 «Отмена» есть и после «у всех»: нажали — вернулось обеим сторонам, и снимок заново не качается; не нажали — через пять секунд плашки нет", [у["у всех, но передумал"], у["у всех, срок вышел"]],
       [["<span>1 сообщение удалено</span>[undoBack|Отмена]", ["ф1"], ["плашка ушла", "undelete 1, своих 0", "лента без 1", "лента без "], "", [], 0], [0, ["плашка ушла"], "1", []]])
    eq("Д208 передумал раньше, чем сервер ответил, — сперва дождались удаления, потом вернули; чат был занят — удаление ждёт его, а не теряется", [у["передумал раньше ответа"], у["чат был занят"]],
       [[["плашка ушла"], ["плашка ушла", "лента без 1", "undelete 1, своих 0", "лента без 1", "лента без "], ""], [0, ["delete 1, своих 1"], "1"]])
    eq("Д209 вернуть уже нельзя — сказано, и сообщения нет; успел открыть другой чат — вернулось в тот, где удалял", [у["передумал, а уже поздно"], у["передумал в другом чате"]],
       [[["плашка ушла", "undelete 1, своих 0", "ошибка: нет", "лента без 1"], "1"], ["плашка ушла", "undelete в a: 1, своих 0", "лента без 1"]])
    eq("Д210 удаляет у всех одно за другим — плашка одна, последняя; удалил с открытого фото — она поверх фото", [у["у всех, одно за другим"], у["плашка над фото"]], [[["плашка ушла", "delete 2, своих 1", "плашка ушла"], "1,2"], [".pvStage", ".roomAir"]])
    eq("Д96б удаляет дальше, не дожидаясь, — прежнее уходит на сервер тут же", у["удаляет дальше, не дожидаясь"], [["плашка ушла", "deleteMine a 1"], "1,2"])
    СРАЗУ, встало = "удалённое — на сервер", ["профиль встал"]
    в_фоне = (o["ушли"] or {}).pop("и в фоне", None)
    eq("Д96в свернули, закрыли раздел или открыли другой чат — отложенное удаление уходит на сервер тут же; идущая запись отложена", o["ушли"],
       {"свернули": [[СРАЗУ, *встало], ["спросить", "прочитано"], [СРАЗУ, "запись отложена", *встало]], "закрыли раздел": [[СРАЗУ, "связь закрыта"], []], "открыли другой чат": [СРАЗУ]})
    eq("Д97 удалил другой — рассыпается то, что было на экране; своё второй раз — нет; чата не видно — рассыпать нечего", [у["удалил другой"], у["удалил другой, а чата не видно"]], [["снимок", [[1]]], [0] * 4])
    МНОГО = ["error", "«Можно выбрать до 20 сообщений»"]
    eq("Д160 выбирают до двадцати, дальше — отказ словами; альбом отмечается и снимается целиком", у["не больше двадцати"], [[19, МНОГО], [20, МНОГО], [20, True], 17])
    eq("Д161 сняли последнюю отметку — режим держится до «Отмена», кнопки внизу гаснут; папку можно только удалить; удалённое из выбора уходит", у["режим"],
       [[True, [True] * 3], [True, [False] * 3, ""], [True, False, False], "12", False, "", ["щелчок", "режим", "щелчок", "щелчок", "щелчок", "режим кончился"]])
    eq("Д162 чат сменили — выбора и отметок нет сразу", [у["чат сменили"], у["чат сменили: выбрано"]], [[True, True, False, False, False, True], ""])
    eq("Д163 палец ведут по отметкам: отмечается всё подряд, повёл назад — возвращается, оборвали — как было; больше двадцати не набрать, сказано раз", у["палец ведут"],
       [["5,6,7,8,9", "5"], "5,6,7", "5,6,7", ["", "5,6,7", "5,6,7"], [20, МНОГО + ["щелчок"]]])
    eq("Д164 поделиться: файлы и слова вместе, режим уходит сразу; телефон просит нажать ещё раз — файлы уже готовы; папкой не делятся", у["поделиться"],
       [["light", ["делимся", ["ф1"], "т1\n\nт2"], "вопрос: Файлы готовы shareReady,close", "выбрано "], [["делимся", ["ф1"], "т1\n\nт2"]], []])
    eq("Д165 очистить чат — только у себя; набранное в поле остаётся", у["очистить чат"],
       [["Очистить историю? — clearHistoryConfirm:30", "clearHistory 30", "режим кончился", "«История очищена только у вас»"], "набрано", False])

    # переслать
    п = Пусто(o["пересылка"] or {})
    ушло = lambda имя, ids=(1,), куда="a": ["forward", "a", [*ids], [куда], имя]
    eq("Д166 пересылают по порядку ленты; на плашке — сколько и от кого; у пересланного раньше автор прежний; удалённое и папку не пересылают", п["что пересылают"],
       [["a", [1, 2], "Переслать 2 сообщения", "От: Вы, Имя-он", ["я", "он"]], ["a", [1], "Переслать сообщение", "Вы: раз", ["я"]], ["a", [5], "Переслать сообщение", "Имя-он: чужие слова", ["третий"]],
        ["a", [1, 2, 3, 4, 5], "Переслать 5 сообщений", "От: Вы, Имя-он", ["я", "он", "я", "я", "третий"]], None, None, None])
    eq("Д167 плашка над полем: нажали — сменить получателя или отменить; отменили — её нет", п["плашка"],
       ['<div class="refLine">[askHaul|Переслать 2 сообщения · От: Вы, Имя-он|<strong class="ell">Переслать 2 сообщения</strong><small>От: Вы, Имя-он</small>][askHaul|Отменить пересылку]</div>',
        [["2 сообщения", "Вы выбрали 2 сообщения из чата «чат a».", ["haulAway|Изменить получателя", "haulOff|Отменить пересылку"]], "лист закрыт", "черновик"], None])
    eq("Д168 нажал на этот же чат — плашка здесь, выбор снят; на другой — там, при своём черновике, а здесь её больше нет; чата ещё нет — он появляется", [п["кому"], п["чата ещё нет"]],
       [[[True, "a", 0], [None, "черновик б", 9, True, "b"], ["light", "лист закрыт", "черновик", "light", "открыт b"]], [["light", ["direct", "к"], "открыт новый"], "новый"]])
    eq("Д213 переслал из открытого фото — оно уезжает, когда чат уже есть, и дальше его чат", п["из фото"], ["light", ["direct", "к"], "фото уезжает", "открыт новый"])
    eq("Д169 «Отправить»: сперва написанное, за ним пересланное одной просьбой; копии в ленте сразу, альбом вместе, картинки свои; поле и плашка свободны", п["отправил"],
       [[["n1", "мои слова", False, None, "", ""], ["n2", "раз", True, True, "", ""], ["n2_1", "", True, True, "n2к", "blob:ф3"], ["n2_2", "", True, False, "n2к", "blob:ф4"]],
        [["send", "b", "мои слова"], ушло("имя2", (1, 3, 4), "b")], None, ""])
    eq("Д170 доехало не всё — в ленте стоит своё; всё — копии сменились настоящими на тех же местах, картинки и готовый кадр при них", п["доехало"],
       [[1, [20], [20, 24]], [0, [21, 22, 23], [20, 21, 22, 23]], [["m20", "mn1"], ["m21", "mn2"], ["m22", "mn2_1"], ["m23", "mn2_2"]], [["ф4", "blob:было"], ["н3", "blob:ф3"], ["н4", "blob:ф4"]], True])
    eq("Д171 плашка без слов — тоже отправка; связь моргнула — та же просьба под тем же именем; отказ — ошибка, сама не повторяется", п["без слов и без связи"],
       [[[ушло("имя1")], ["sent"]], [[ушло("имя1")] * 3, ["sent"]], [[ушло("имя1")], ["error"]]])
    eq("Д172 несколько чатов — до десяти, дальше отказ словами; в каждый сперва слова, за ними пересланное; внизу — куда ушло", п["в несколько чатов"],
       [["щелчок", "error", "«Можно выбрать до 10 чатов»"], ["light", "лист закрыт", ["send", "ч0", "от меня"], "success", ушло("имя2", (1, 2), "ч0"), ["send", "ч1", "от меня"], ушло("имя4", (1, 2), "ч1"), ["send", "b", "от меня"], ушло("имя6", (1, 2), "b")],
        "<span>Сообщения пересланы в чат <b>чат ч0</b> и ещё 2.</span>"])

    # голосовое в ленте
    г = Пусто(o["голосовое в ленте"] or {})
    eq("Д173 точка «не прослушано» — у чужих голосовых и кружков и у своих, пока их не включили; у текста и у сорвавшейся записи её нет", [г["точка"][0], г["точка"][3]] if г["точка"] else None, [[1, 3, 5], [True, False]])
    eq("Д174 включил чужое — точка гаснет сразу, сервер узнаёт один раз; своё никого не извещает; чат не на экране — лента стоит", г["точка"][1:3] if г["точка"] else None,
       [[[3, 5], ["лента", ["heard", "a", 1]]], [["heard", "a", 3]]])
    eq("Д175 сервер не узнал из-за связи — говорим ещё: через две, восемь и тридцать секунд; отказал — не повторяем", г["сервер узнаёт"], [[1, 1, 2, 2, 2], [1, 1, 2, 3, 4], [1] * 5])
    eq("Д176 дослушал — следующая запись чата идёт сама, голосовое или кружок; дальше нет, играла музыка или чата не стало — тишина", г["дослушал"],
       [True, True, False, False, False, [["кружок", "a", 3, True], ["голосовое", "a", 5]]])
    eq("Д177 чем дольше запись, тем шире пузырь: от двух секунд до тридцати; волну нажимают, пока запись не едет", [г["ширина"], г["рельс"]],
       [[[f' style="--k:{k}"' for k in ("0.000", "0.000", "0.500", "1.000", "1.000")], ' style="--k:0.250"', "", ""],
        ['<div class="rail" data-action="play:1"><div class="peaks" data-wave="1" aria-hidden="true"></div>+</div>', '<div class="rail"><div class="peaks" data-wave="v1" aria-hidden="true"></div></div>']])
    eq("Д178 столбиков — сколько влезло, громкое среди них не теряется; негодный рисунок волны не берём, своё голосовое держит свой", г["столбики"],
       [[2, 16, 2, 3], [2, 5.5, 12.5, 16], [2, 9, 16], None, None, [5, 6]])
    eq("Д179 знак на кнопке поворачивается из треугольника в паузу и обратно; строку собрали заново или её не видно — стоит сразу", г["знак"],
       [[["0deg", "играть", "90deg", "пауза", 283, True], ["90deg", "пауза", "0deg", "играть", 267, True]], ["pause", 0], ["play", 0]])
    eq("Д180 светлая волна идёт сама; от звука отстала заметно — переставлена, чуть — не дёргается; пауза — стоит, где остановили", г["волна"],
       [[["running", 1000, 1, 1], ["running", 2050, 1.5, 1], ["running", 3000, 1.5, 2], ["paused", 4000, 1.5, 2]], 1, 10000, "снят", None])

    # кружок в ленте
    к, ЗДЕСЬ, В_УГЛУ = Пусто(o["кружок в ленте"] or {}), [True, False], [True, True]
    eq("Д181 сообщение на экране — кружок играет в нём; ушло целиком или открыли другую вкладку — в углу; раскрыли его текст — только в углу; вернулись — снова в сообщении", к["где видно"],
       {"на экране": ЗДЕСЬ, "ушёл с экрана": В_УГЛУ, "вернулись": ЗДЕСЬ, "другая вкладка": В_УГЛУ, "снова чат": ЗДЕСЬ, "раскрыли текст": [False, True], "свернули": ЗДЕСЬ, "страницы не видно": ЗДЕСЬ})
    eq("Д182 маленький, брошенный влево, вправо, вверх, вниз и наискось, летит в тот угол; мимо углов — закрыт; отпустили — садится в ближний; угол помним", [к["бросили"], к["отпустили"], к["угол помним"]],
       [{"right top": ["left top", "закрыт", "закрыт", "right bottom", "left bottom"], "left top": ["закрыт", "right top", "закрыт", "left bottom", "right bottom"],
         "right bottom": ["left bottom", "закрыт", "right top", "закрыт", "left top"], "left bottom": ["закрыт", "right bottom", "left top", "закрыт", "right top"]},
        ["right top", "left top", "right bottom", "left bottom"], [["right", "top"], ["left", "bottom"]]])
    eq("Д183 маленький: нажали — пауза, хоть палец и дрогнул; повели — идёт за пальцем", к["маленький под пальцем"], [[["встал"], ""], "-100px 0px", "left"])
    eq("Д184 остановленный кружок мотают по кольцу: коснулись — пошёл оттуда, повели — кадр за пальцем, через начало — с отметкой; сорвалось — стоит; выбирают сообщения или он не играет — не мотается", к["перемотка"],
       {"коснулись": [[], ["пошёл с 2.50"], 2.5, 1], "повели": [[0, 5, 7.5], ["пошёл с 7.50"], 7.5, 1], "через начало": [[9.84, 0.16], ["light", "пошёл с 0.16"], 0.16, 1],
        "сорвалось": [[5], [], 5, 1], "выбирают сообщения": [[], [], 0, 0], "не играет": [[], [], 0, 0]})
    стиль = тексты["код"].split(".roundDial{")
    КОЛЬЦО = [[до.rsplit("#amt", 1)[-1].strip(), *re.findall(r"pointer-events:(\w+)", после.split("}", 1)[0])] for до, после in zip(стиль, стиль[1:])]
    eq("Д184а кольцо ловит палец, только когда кружок остановили, хоть бы и за миг до конца: играет, доиграл сам или ещё едет — палец листает ленту, и знака паузы нет", [к["на паузе"], КОЛЬЦО],
       [{"играет": [False, 0, 0], "остановили": [True, 1, 1], "мотают": [True, 1, 0], "пошёл": [False, 0, 0], "у самого конца": [False, 0, 0], "миг спустя": [False, 0, 0], "так и стоит": [True, 1, 1],
         "снова пошёл": [False, 0, 0], "опять у конца": [False, 0, 0], "доиграл": [False, 0, 0], "и дальше": [False, 0, 0], "ещё едет": False},
        [[".roundSeek:focus-visible+"], ["", "none"], [".orb.isLive.isPaused", "auto"]]])
    eq("Д185 раскрыли расшифровку — подложка вытягивается из круга в пузырь с его же углами, без зазоров", к["подложка"],
       [[118] * 4, [18, 18, 18, 6], 12, [20, 100, 256, 336], [20, 200, 320, 336], [36, 36, 36, 12], 400])
    eq("Д186 кружок включают: звук заводится прямо в нажатии; пока ехал, включили другое — молчит; не загрузился — сказано; идёт запись или звонок — нельзя", к["включают"],
       {"нажали": [["звучит тишина", "плеер 5", "звучит blob:кружок"], True, [False, False]], "следующий сам": [["плеер 5", "звучит blob:кружок"], True, [False, False]], "включили другое, пока ехал": [["звучит тишина"], False, None],
        "не загрузился": [["звучит тишина", "выключен", "«Не удалось воспроизвести видеосообщение»"], False, None], "идёт запись": [[], False, None], "идёт звонок": [[], False, None]})
    eq("Д186а включили голосовое — тем же нажатием разбужен и кружок: следом он пойдёт сам; не дали — будим в другой раз; приложение обходится без этого, играющий не трогаем", [под["кружку"], к["заранее"]],
       [[[0], []], {"с голосовым": [["звучит тишина"], "тишина", [], ["плеер 5", "звучит blob:кружок"]], "не дали": [["звучит тишина"], "", ["звучит тишина"]], "в приложении": [[], "", []], "уже играет": [[], "", []]}])

    eq("Д186б нажали на кружок в карточке: не играл — пошёл, играет — встал, стоит — дальше; потянули место — кадр там же, ход не меняется; тот же номер в другом чате — другой кружок", к["из карточки"],
       {"не играл": ["звучит тишина", "плеер 5", "звучит blob:кружок"], "играет": [["встал"], 2], "стоит": [["пошёл с 2.00"], 2], "потянули": [[], 6], "потянули на паузе": [[], 6], "другой чат": "плеер 5"})

    # реакции, которые ставят сами, конец поля, знак записи
    л, пл, зн = Пусто(o["любимые реакции"] or {}), Пусто(o["конец поля"] or {}), Пусто(o["знак записи"] or {})
    eq("Д187 вперёд выходят реакции, которые ставят сами: хотя бы дважды, и чем это давнее, тем меньше весит; поставленное раз — среди недавних, новое первым", [л["впереди"], л["из первых"]],
       [[[[-1, 16, []], [-1, 16, ["🐸"]], [0, 16, []], [0, 16, []], [0, 16, []], [-1, 16, ["🐸"]]], ["🐻", "🦊", "🐸"]], [True, 16]])
    eq("Д188 помним шестьдесят последних реакций; память закрыта или испорчена — обычный набор, без сбоя", л["память"], [60, True, False, [16, 16]])
    eq("Д189 конец поля: пусто — запись, есть что отправить — «Отправить», правка — галочка; чат открыли — стоит сразу, дальше перетекает", пл["что стоит"],
       [[[True, False, False, False, False], ["+isStill"]], [[False, True, True, False, False], []], [[False, True, True, True, False], []], [[True, False, False, False, False], []]])
    eq("Д190 поле растёт до двенадцати строк, но не выше свободного места и не ниже строки; плашку убрали — гаснет, не вылезая за край стекла", [пл["растёт"], пл["плашка гаснет"]],
       [[264, 264, 44, 22, 264, 300], [["310px", "264px", 400], "прежний ход снят"]])
    eq("Д191 микрофон и камера — один рисунок: дужка смыкается в рамку, капсула — в круглый объектив, ножка прячется; по дороге без разрывов", зн["рисунок"],
       [{"конец дужки": [-8.5, -0.91], "капсула": [4.5, 5.7], "ножка": 4.15}, {"конец дужки": [0, -11], "капсула": [5, 0], "ножка": 0}, 0, True])
    eq("Д192 чат открыли — знак стоит сразу, сменили — перетекает от того, что видно; под пальцем кнопка набухает и садится с того размера, что застали; движений не просили — без этого", [зн["перетекает"], зн["под пальцем"]],
       [[[[0, 0], 0.4, 0.2, 0, False], 2, 170, [0, 0], True], [[[[1, 1.37], 115, "forwards"], [[1.2, 0.946, 1.014, 1], 570, ""]], False, [0, True]]])

    # полоска плеера, складывание поиска, список
    д, сп = Пусто(o["полоска плеера"] or {}), Пусто(o["список"] or {})
    eq("Д193 на полоске плеера по порядку: сообщение, назад, пауза, вперёд, скорость, крестик, перемотка; скорости названы", д["что в ней"],
       [[["pbInfo", "Перейти к сообщению"], ["pbPrev", "Предыдущий трек"], ["pbToggle", "Воспроизвести"], ["pbNext", "Следующий трек"], ["pbRate", "Скорость воспроизведения"], ["pbClose", "Закрыть плеер"], ["pbSeek", "Перемотка"]],
        [["0.5", "0.5x"], ["1", "Обычная"], ["1.5", "1.5x"], ["2", "2x"]], True])
    eq("Д194 длинное название теряет середину, а не хвост; то же имя заново не рисуем", д["длинное название"], [[["Запись утрен", "ней планёрки"], 1], [["Ко", "т"], 1], [["Голос за ", "все дни"], 1], [["", ""], 1]])
    СОСЕДИ, ДОЕХАЛО = ["сосед-1", "сосед1"], [True, False]
    eq("Д195 дорожки листают пальцем: дальше половины или броском — соседняя, чуть или сорвалось — назад, за последней тянется туже; нажатие без движения — не листание", д["листают"],
       {"дальше половины": [-120, [[-120, -200]], [СОСЕДИ, 1], ДОЕХАЛО, True, 1], "чуть": [-40, [[-40, 0]], [СОСЕДИ], ДОЕХАЛО, True, 1], "броском": [-40, [[-40, -200]], [СОСЕДИ, 1], ДОЕХАЛО, True, 1],
        "назад": [120, [[120, 200]], [СОСЕДИ, -1], ДОЕХАЛО, True, 1], "дальше нет": [-71, [[-71, 0]], [["сосед-1", None]], ДОЕХАЛО, True, 1], "сорвалось": [-120, [[-120, 0]], [СОСЕДИ], ДОЕХАЛО, True, 1],
        "дрогнул": ["", [], [], [False, False], False, 1], "соседей нет": ["", [], [], [False, False], False, 0], "схватили на ходу": [-120, [[-120, -200]], [СОСЕДИ, 1], ДОЕХАЛО, False, 2]})
    eq("Д196 поиск складывается вместе со списком; встал на полпути — сам доезжает, куда ближе, но не под пальцем, не с разгона и не пока ищут", сп["складывается"],
       {"чуть сложен": [[0.37, True], 0, [[0, "smooth"]]], "почти сложен": [[0.741, True], 0, [[54, "smooth"]]], "сложен": [[1, True], 0, []], "уехал дальше": [[1, True], 0, []],
        "движений не просили": [[0.37, True], 0, [[0, "instant"]]], "ищут": [[0, False], 0, []], "под пальцем": [0, [[0, "smooth"]]], "бросили": [0, [[54, "smooth"]]]})
    eq("Д197 нажали на поиск — список с начала, вкладок нет; крестик, Escape и та же вкладка ещё раз заканчивают его и всё возвращают; не ищут — вкладка везёт наверх; чат открыли — поиск снят молча", сп["поиск"],
       [[[True, True, True, False, "кто"], 0], [[False, False, False, True, ""], ["клавиатура вниз", "всё как до поиска"]], 0, [False, 2], [False, 2], [["к началу", 0]], [False, ["клавиатура вниз"]]])
    eq("Д198 шапка — цвета закреплённых, пока они под ней, и чернеет, когда ушли; закреплённых нет — чёрная", сп["цвет шапки"], ["26 25 28", "13 13 14", "0 0 0", "0 0 0"])
    eq("Д199 список катится — плеер едет в нём двойником, встал — снова настоящий; под пальцем держится двойник", сп["плеер едет с ним"], [[["двойник"], True], True, [False, ["двойник", "настоящий"]], True, "40px"])
    eq("Д200 листнули папку — сложенный поиск остаётся сложенным, раскрытый — раскрытым", сп["соседняя папка"], [0, 300, 0, 54, 54])

    eq("Д96г свернули приложение — голосовое и музыка идут дальше и следующее заводится само, а кружок и видео ждут на своём месте", в_фоне,
       [["картинка встала", "профиль встал", "профиль встал"], [[False, True], [True, True], [True, True]], [False, True, True]])

    # карточка человека
    кч = Пусто(o["карточка"] or {})
    eq("Д201 в карточке фото и видео — в «Медиа», документы — в «Файлах», песни — в «Музыке», а голосовые и кружки — вместе; удалённого нет", кч["под вкладками"],
       {"media": [2, 1], "files": [3], "music": [4], "voice": [6, 5], "links": [7]})
    eq("Д202 ряд голосового и кружка — чьё и сколько длится; в круге у кружка — его первый кадр", кч["ряды"],
       [[6, "docIcon play isFilm", True, "Жанна", "0:09"], [5, "docIcon play", False, "Вы", "0:12"]])
    eq("Д203 нажали на ряд — кружок играет кружком, остальное — звуком; потянули место — оттуда", кч["играют"],
       [["звук", "a", 5, None], ["кружок", "a", 6, None], ["кружок", "a", 6, 0.6], ["звук", "a", 5, 0.25], ["звук", "a", 4, None]])
    eq("Д204 пока играет — в ряду место в записи, кончил — снова длина", кч["место в записи"], [[True, "0:03", 319], [False, "0:09", 0]])
    eq("Д214 фото в карточке человека открывается тем же просмотром, среди её снимков по порядку; там — показать в чате и сохранить; «назад» закрывает фото, а не карточку", кч["фото"],
       [[[1, 9], 1], [True, None, None, None], ["сверено 1", "фото назад", "к сообщению 1"], True, None, False])
    eq("Д205 первый кадр виден и на айфоне: ролик сдвинут на сотую секунды; у видео ещё и длина", кч["первый кадр"], [["video", "blob:f6", True, 0.01], [0.01, "1:05"], []])

    # запись без ожидания
    з, грузим = Пусто(o["запись без ожидания"] or {}), lambda имя, сек=2: ["грузим", имя, True, сек, False]
    eq("Д98 запись в ленте сразу, поле свободно; вторая ждёт первую; обе — в тот чат, где записаны, ответ — у первой", з["две подряд, а сам ушёл в другой чат"],
       [[["sending"], None, ["с полётом", "waiting"]], [["sending", "waiting"], [грузим("з1")]], [["a", "id-з1", "имя1", 5], грузим("з2", 3), ["a", "id-з2", "имя2", None]], ["sent", "sent"], []])
    eq("Д99 сервер прислал её в ленте — черновик снят; сменился человек — чужих черновиков нет", [з["сервер прислал её в ленте"], з["сменился человек"]], [[["з2"], []], 0])
    eq("Д100 связь пропала — «Не отправлено», повторить или удалить; повтор грузит и шлёт под тем же именем", з["связь пропала при загрузке"], [
        [["error"], '<div class="queuedRecord self" data-state="error"><div class="queuedStatus" role="status"><span>Не отправлено</span>'
         "[retryRecord:1|Повторить][dropRecord:1|Удалить неотправленное сообщение]</div></div>", ["error"]], [грузим("з1"), грузим("з1"), ["a", "id-з1", "имя1", None]]])
    eq("Д101 загружена, а отправка сорвалась — второй раз не грузит; сервер просит заново — грузит и под новым именем", [з["связь пропала при отправке"], з["сервер просит заново"]], [
        [[грузим("з1"), ["a", "id-з1", "имя1", None], ["a", "id-з1", "имя1", None]], ["sent"]], [грузим("з1"), ["a", "id-з1", "имя1", None], грузим("з1"), ["a", "id-з1", "имя2", None]]])
    eq("Д102 неотправленное удаляется, но не посреди отправки и не из другого чата", з["удалил неотправленное"], [1, 1, 0, True, 2, ["error", "rigid"], 4])
    eq("Д103 чата больше нет — черновик снят; пустая и тяжёлая запись — сказано словами, в ленте её нет", [з["чат закрыт"], з["пустая и тяжёлая"]], [[0, []], [["«Запись должна быть до 10 МБ»"] * 2, [], 0]])
    eq("Д103а приложение: палец отпустили — голосовое в ленте со своей волной, файл приходит следом и уходит; доехало — волна прежняя", з["приложение: сообщение раньше файла"],
       [[["making"], [2, 10, 16], 0, ["с полётом", "making"]], [["sending"], [["грузим", "з1", True, 2.4, False]]], [["a", "id-з1", "имя1", None]], [70], "mv1", [2, 10, 16], 0])
    eq("Д103б приложение: запись не сохранилась — убрана и сказано словами; опоздавший файл ничего не шлёт", [з["приложение: запись не сохранилась"], з["файл опоздал"]],
       [[0, ["«Не удалось сохранить запись»"], ["error"]], [0, 1]])
    eq("Д103в крестик на кольце обрывает загрузку, следующая уходит сразу; загруженную и ту, чьего файла ещё нет, — по своим правилам", [з["крестик на кольце"], з["крестик раньше файла"]],
       [[[["sending"], [грузим("з1"), "отменена з1", грузим("з2")], ["rigid"], True], [["a", "id-з2", "имя2", None]], ["sent"]], [0, [], ["rigid"]]])
    eq("Д103г кольцо идёт за загрузкой", з["кольцо"], {"--p": "0.123"})
    eq("Д103д кружок в ленте — с последним кадром камеры, уходит кружком; доехал — ролик на месте уже есть", з["кружок"],
       [[True, False, "image/jpeg 0.8", 3], ["грузим", "к1", False, 3, True], "mv1", [["id-к1", "blob:к11"]]])
    eq("Д103е движение выключено — без полёта", з["движение выключено"], ["тихо", "waiting"])
    eq("Д103ж чем пишет кнопка, у каждого чата своё и помнится; чатов — не больше двухсот; память закрыта или испорчена — голос, без сбоя", з["чем пишет кнопка"],
       [[False, True, False, True, False, True, {"ambar_team_round": '["b"]'}], 200, False, False])

    # фото переписки во весь экран: сам просмотр — в tools/test_team_motion.py
    ф = Пусто(o["снимки"] or {})
    eq("Д104 нажали на фото — палец отпущен, скрепка закрыта, открыты снимки переписки с этого места; удалённого, файлов и слов среди них нет", ф["открыли"],
       [["палец отпущен", "скрепка закрыта", "сцена", ["открыто", [1, 2, 4, 7], 2]], "photos", [[1, "Я", 1, "подпись", "я к"], [2, "Я", 2, "", "я к"], [4, "Он", 4, "", "он к"], [7, "Он", 7, "", None]], True])
    eq("Д105 не снимок — не открывается ничего", ф["не снимок"], [[], ""])
    ВСЁ_МОЖНО, СЕБЕ = ["eraseAll", "eraseMine"], ["eraseMine"]
    eq("Д106 своё удаляют у всех или у себя, чужое — у себя; пока что-то шлют или пишут, не отвечают; неотправленное не пересылают; чего уже нет — нельзя ничего", ф["что можно"],
       {"своё": [True, True, True, ВСЁ_МОЖНО], "чужое": [True, True, True, СЕБЕ], "ещё уходит": [True, True, False, СЕБЕ], "шлют другое": [True, False, True, ВСЁ_МОЖНО], "пишут голосовое": [True, False, True, ВСЁ_МОЖНО], "уже нет": [None, None, None, []]})
    eq("Д107 снимок вылетает из своего пузыря и берёт оттуда готовую картинку; чужого места ему не дают", ф["откуда"], [True, None, True, True, True, "кадр ф1", "u:ф1", [["сохранить", 2, True], ["кадр", "ф1", 30, 40]]])
    eq("Д108 «Переслать» спрашивает, кому, и фото остаётся; остальное — фото уезжает, дальше дело в чате; не вышло — сказано", ф["дела"],
       {"переслать": [["кому", "1,2"]], "показать в чате": ["фото уезжает", "к сообщению 4"], "ответить": ["фото уезжает", "ответ 4"], "у всех": ["фото уезжает", "rigid", "у всех 1,2"], "у меня": ["фото уезжает", "rigid", "у меня 4"], "не вышло": ["фото уезжает", "rigid", "у всех 1", "сбой: нет"]})
    eq("Д109 фото закрыли — чат снова прочитан, сцены нет; закрыли чужой лист — он на месте; лист над фото ушёл — снова фото", [ф["закрыли"], ф["лист над фото ушёл"]],
       [[["", ["прочитано"], False], ["tall", [], False], ["", [], True], ["tall", [], True]], ["photos", False, ["клавиши у фото"]]])
    eq("Д110 папки листаются с середины строки, у краёв строка открывает свои действия; мимо строк — откуда угодно", o["папки"],
       [[False, False, True, True, True, False, False], [True] * 3, False])

    # отправка без ожидания
    п = Пусто(o["письма"] or {})
    eq("Д111 отправил — в ленте и в списке сразу, с часами; поле и черновик свободны, раздел ничего не ждёт", п["сразу"],
       ["", False, [["n1", "я", "Привет"]], "[часы]", False, False, 1, ["light", "лента", "список"]])
    eq("Д112 сервер принял — спрашиваем его, что вышло; тексты уходят по одному и по порядку", [п["сервер принял"], п["по очереди"]],
       [[[[1, "sent"]], True, "спросить сервер"], [["раз"], ["раз", "два"], ["раз", "два"]]])
    eq("Д113 текст не ждёт, пока едет фото", п["текст не ждёт файла"], ["файл ф1", "текст"])
    eq("Д114 связь пропала — четыре попытки под одним именем, потом «Не отправлено» без часов, один удар и без слов поверх", п["связь пропала"],
       [[[0, "имя1"], [1500, "имя1"], [5500, "имя1"], [13500, "имя1"]], [[1, "error"]], [], 1, "", "Не отправлено[retryText:1 Повторить][dropText:1]"])
    eq("Д115 не ушло из другого чата — сказано словами; уходит в свой чат, а не в тот, что на экране", п["ушёл в другой чат"], [["нет сети"], "a", 0])
    eq("Д116 сервер отказал — не повторяем и говорим, что он сказал; сервер лежит — повторяем", [п["сервер отказал"], п["сервер лежит"]],
       [[1, [[1, "error"]], ["Доступ закрыт"]], 4])
    eq("Д117 «Повторить» — под прежним именем: второй раз сервер его не запишет", п["повторить"], [1, "имя1", [[1, "sent"]]])
    eq("Д118 «Удалить» возвращает текст в пустое поле, занятое не трогает; снимок не держим; пока едет — не удалить",
       [п["удалить"], п["удалить фото"], п["едущее не удалить"]], [["первое", "первое", []], [[], "", []], [[1, "sending"]]])
    eq("Д119 связь вернулась — уходит само; что сервер отклонил, само не повторяется", [п["связь вернулась"], п["отказ сам не повторяется"]], [[0, 1], 1])
    eq("Д120 доехало — вместо нашего строка сервера, старое такое же сообщение не в счёт", п["доехало"], [[], [6], [["m6", "mn1"]]])
    eq("Д121 чужое, старое, с другим ответом, удалённое и файл — не оно", п["не оно"], [1] * 6)
    eq("Д122 два одинаковых подряд — два, а не одно", п["одинаковые подряд"], [[2], [2], []])
    eq("Д123 сервер записал текст иначе — наш убирается после ответа, который новее отправки", п["сервер записал иначе"], [[1], []])
    eq("Д124 чат очищен или пропал, вошёл другой человек — неотправленного не остаётся", п["чат очищен, пропал, вошёл другой"], [[], [], []])
    eq("Д125 альбом: пока дошёл не весь, стоит наш, а пришедшие части не показаны; весь — фото остаются на экране",
       п["альбом"], [1, [5], [["подпись", "blob:ф1", True, 0], ["", "blob:ф2", True, 1], ["", "blob:ф3", True, 2]], 0, [6, 7, 8], 1,
                     [["id-ф1", "blob:ф1"], ["id-ф2", "blob:ф2"], ["id-ф3", "blob:ф3"]], ["blob:ф1", "blob:ф2", "blob:ф3"]])
    eq("Д126 доехало в чат, которого нет на экране, — снимок не держим", п["альбом в другом чате"], [[], [6, 7], [], []])
    eq("Д127 в списке чатов последнее — неотправленное, у альбома — с подписью", п["в списке чатов"], ["было", "последнее", "альбом"])
    eq("Д128 правка сообщения идёт прежним путём: ждёт сервер", п["правка — прежним путём"], [[], True])
    eq("Д129 фото тяжелее 700 КБ и снимок айфона — в JPEG до 2560 точек; остальное — как есть; неподъёмное — словами", п["снимки"], {
        "мелкий — как есть": ["IMG_1.HEIC", "image/jpeg", 716799, []], "большой — уменьшен": ["IMG_1.jpg", "image/jpeg", 1000, [[2560, 1920]]],
        "небольшой, но тяжёлый — только пережат": ["IMG_1.jpg", "image/jpeg", 1000, [[1000, 2000]]], "HEIC — всегда в JPEG": ["IMG_1.jpg", "image/jpeg", 1000, [[2560, 1920]]],
        "из шторки приложения — как есть": ["IMG_1.HEIC", "image/jpeg", 9000000, []], "GIF — как есть": ["IMG_1.HEIC", "image/gif", 5000000, []], "вышло тяжелее — как был": ["IMG_1.HEIC", "image/jpeg", 800000, [[2560, 1920]]],
        "не читается — как был": ["IMG_1.HEIC", "image/jpeg", 5000000, []], "не читается и тяжёл": ["Фото слишком тяжёлое", 413],
        "JPEG уже в размер — как есть": ["IMG_1.HEIC", "image/jpeg", 2000000, []], "в размер, но тяжёлый — пережат": ["IMG_1.jpg", "image/jpeg", 1000, [[2560, 1920]]],
        "PNG в размер — в JPEG": ["IMG_1.jpg", "image/jpeg", 1000, [[2560, 1920]]], "JPEG чуть больше размера — уменьшен": ["IMG_1.jpg", "image/jpeg", 1000, [[2560, 1920]]]})
    eq("Д129а уменьшенным и уходит, а с ним его размер", п["большое фото"], ["файл IMG_1.jpg", ["sending"], [[5712, 4284]]])
    eq("Д129б размер известен с первого кадра и помнится, когда доехало; раскрытый заранее снимок — тот же", п["размер и раскрытый снимок"],
       [30, 40, "blob:готов", True, [30, 40], [["id-ф1", "blob:готов"]]])
    eq("Д130 фото — до 60 мегабайт, остальное — до 10, как пропускает сервер", п["потолок"], [60, 60, 10, 10, 10])

    # лента по строкам
    л = Пусто(o["лента"] or {})
    eq("Д131 пришло новое — прежние строки те же самые", л["пришло новое"], [["dСегодня", "m1", "m2", "m3", "m4"], [True] * 4])
    eq("Д132 сменилась одна — пересобрана одна, на своём месте", л["одна сменилась"], [["dСегодня", "m1", "m2", "m3", "m4"], [True, True, False, True, True], "прочитано"])
    eq("Д133 удалили, порядок сменился, день повторился — каждая строка на месте и одна", [л["одну удалили"], л["порядок сменился"], л["день повторился"]],
       [[["dСегодня", "m1", "m3", "m4"], [True] * 4], ["dСегодня", "m3", "m1", "m4"], ["dВчера", "m1", "dСегодня", "m2", "dВчера", "m3"]])
    eq("Д134 чат открыт заново — лента новая", л["чат открыт заново"], [["dСегодня", "m1"], False])
    eq("Д135 запись, что ещё едет, остаётся внизу", л["запись в очереди — внизу, при открытии чата её ставит очередь"], [["m1", "m2", "queuedRecord"], True, ["m1", "m2"]])
    eq("Д136 доехало посреди полёта: фото те же, плитка та же, движение с того же места", л["доехало"],
       [["m1", "m7", "mn8"], True, [[True, "7", "blob:n5"], [True, "8", "blob:n5_1"]], "mosaic portraitLead", [["send-x", 120], ["send-y", 120]],
        [["history-rise", 60]], True, True, True, ["полёт остановлен"]])
    eq("Д137 сменилась подпись — загруженные фото не мигают; доехало не столько фото — чужих не показываем", [л["поправили подпись"], л["доехало не столько"]],
       [[[False, ""], [True, "blob:8"]], ["", ""]])
    eq("Д137а строка ещё летит — узел прежний, даже если лента собрана целиком: перемена ждёт; прилетела — сменилась; приложению о ленте сказано каждый раз",
       л["строка в полёте"], [[True, True, "прочитано", "", True, 2], "прочитано", 4])
    eq("Д137б кружок доехал — круг с идущим роликом тот же, вокруг него всё новое, полёт не сбит", л["кружок доехал"],
       [True, True, ["70", "70", "70"], ["roundNote", "letters", "roundTime"], ["quote", "roundBox", "t70"], True, ["m1", "m70"]])
    eq("Д137в в строке кружка сменилось что-то, кроме реакций, — строка новая", л["у кружка сменилось другое"], [False, 1])
    на = Пусто(л["реакция на месте"] or {})
    eq("Д137г реакция меняется в той же строке: ряд встаёт под текст, время переезжает в него и обратно", [на["поставили"], на["первую сняли"], на["сняли всё"]],
       [[True, "12:00", ["words", "messageMeta"], [["да", "false", False, "он"]]], [True, "12:01", ["words", "messageMeta"], [["да", "false", False, "он"]]],
        [True, "12:02", ["words", "time"], []]])
    eq("Д137д плашка реакции остаётся той же: меняются нажатость и лица, переставляют её, а не собирают", [на[k] for k in ("и моя, и ещё одна", "плашка та же", "поменялись местами", "и это та же")],
       [[True, "12:00", ["words", "messageMeta"], [["да", "true", True, "я,он"], ["нет", "false", False, "она"]]], 0,
        [True, "12:00", ["words", "messageMeta"], [["нет", "false", False, "она"], ["да", "false", False, "он"]]], True])
    eq("Д137е под снимком реакции висят ниже пузыря: место под них, когда их больше двух; сняли — места нет", л["реакции под снимком"],
       [[True, True, "", ["img", "time", "messageMeta out"]], [True, True, "30px", ["img", "time", "messageMeta out"]], [True, False, "", ["img", "time"]]])
    eq("Д138 пришло новое — прежнее появление кончено, чужое движение не тронуто; просто перемена его не обрывает",
       л["новое появляется — прежнее движение кончено"], [[False, 0], True, [True], False, ["полёт остановлен"]])

    # рассыпание
    п, с = Пусто(o["рассыпание"] or {}), Пусто(o["снимок сообщения"] or {})
    два, ГАСНУТ = Пусто(п["две из четырёх"] or {}), [[["2", 250], ["3", 250]], ["2", "3"], False]
    eq("Д139 соседи съезжаются от прежних мест; кого на экране не было, едет вместе с соседними", п["сдвиг"], [[-40, -30, 0, 0], [-40, -40], [0]])
    eq("Д139а снято удаляемое — с запасом по краям и в точках экрана; снимки стоят, где стояли сообщения, соседи съезжаются", [два["сняли"], два["едут"], два["сразу"]],
       [[["2", 12, 138, 216, 44, 3], ["3", 12, 178, 216, 44, 3]], [["Сегодня", "translateY(-80px)", 400], ["1", "translateY(-80px)", 400]], [["2", "3"], ["сцена", ["холст", [440, 900], 3]]]])
    eq("Д139б пыль трогается, когда снимок уже на сцене; показалась — снимок убран; погасла последняя искра — слоя нет", [два["пуск"], два["пыль пошла"], два["сверх того"]],
       [[["снимок", 1, "2", 12, 138], ["пуск", [1], 0], ["снимок", 2, "3", 12, 178], ["пуск", [2], 0]], [["3"], [[], True], True, False], 0])
    eq("Д139в сцена молчит семь десятых секунды — снимки просто гаснут", п["сцена молчит"], [[["2", 1, 250], ["3", 1, 250]], False])
    eq("Д139г видеокарты нет или поток сломался посреди дела — снимки гаснут за четверть секунды", [п["видеокарты нет"], п["поток сломался посреди дела"]], [ГАСНУТ, [True, *ГАСНУТ]])
    eq("Д139д движений не просили, страницы не видно — ничего не снимаем, поднятое в меню отпускаем; свернули посреди дела — всё бросаем",
       [п["движений не просили"], п["страницы не видно"], п["свернули посреди дела"]], [[0, 0, False, 1], [0, 0, False, 1], [False, "бросить"]])
    eq("Д139е не рассыпаются сообщение выше 1800 точек и то, чего на экране нет", п["выше полутора экранов и то, чего не видно"], [["4"], ["4"]])
    eq("Д211 чат открыт — через 1,2 с сцена уже собрана, и первое же удаление рассыпается; второй раз не собирается; вернулись в приложение или забрали видеокарту — собирается снова", [п[k] for k in ("готова заранее", "готова заранее: вернулись в приложение", "видеокарту забрали")],
       [[0, 0, 1, 1, 1, 1], [[0, 0], [0, 1]], [False, "конец", [1, 2]]])
    eq("Д212 движений не просили или раздел закрыли — сцена не нужна; удалённое вернули — пыль тает за 0,2 с, а нет её — нечему", [п["готова заранее: незачем"], п["вернули"]], [[[0, 0], [0, 0]], [[[1, 200]], True, False, "бросить", 0]])
    eq("Д139ж снимок сообщения: подложка, хвостик, текст по строкам, фото обрезано, как на экране; спрятанного и недоехавшего нет",
       [с[k] for k in ("размер", "начало", "подложка", "фото", "текст")],
       [[769, 510], [["крупность", 3], ["место", -12, -198]], [["синий", [-120, -80, 240, 160, [18, 0, 0, 0]]], ["хвостик", [-6, -8, 12, 16, [0, 0, 0, 0]]]],
        [[100, 0, 200, 200, -50, -50, 100, 100]], [["жёлтый", "привет", 30, 334], ["жёлтый", "всем", 30, 354]]])

    # папки: шаг назад
    ш = Пусто(o["шаг назад"] or {})
    eq("Д140 из новой папки, правки и кода — на лист, с которого пришли, оттуда — к чатам", [ш[k] for k in ("новая", "правка", "по коду")],
       [["папки", "редактор create", "папки", "закрыто"], ["папки", "редактор edit", "папки", "закрыто"], ["папки", "код", "папки", "закрыто"]])
    eq("Д141 папку по коду посмотрел — назад к коду, и он на месте", ш["по коду, посмотрел папку"], [["папки", "код", "редактор create", "код", "папки", "закрыто"], "КОД"])
    eq("Д142 из меню вкладки — сразу к чатам; закрыл — прежний путь забыт", [ш["из меню вкладки"], ш["закрыли — путь забыт"]],
       [["меню", "редактор create", "закрыто"], ["папки", "редактор create", "закрыто", "меню", "редактор create", "закрыто"]])
    eq("Д143 папка сохраняется — назад не уводит", ш["идёт сохранение"], ["папки", "редактор create"])
    eq("Д143а меню и лист папок тают, страница папки уходит вниз целиком, а раздел свободен сразу", ш["уходят"],
       [[["scale(.78)", True, "лист"], None], [["translateY(45px)", True, "лист"], None], [["translateY(45px)", True, "весь слой"], None]])

    # чат во весь экран
    э = Пусто(o["во весь экран"] or {})
    eq("Д144 распорка и края — в тени чата, раньше шапки и поля; второй раз не заводятся", э["дерево"], [["mid", "haze", "up", "down", "slot"], [True], True, 1, True])
    eq("Д145 место шапки и поля — без отступов телеграма и клавиатуры; у конца переписка у конца, что бы ни выросло", э["у конца"],
       [["100px", "65px", 0], ["109px", 0], ["146px", 0], 0])
    eq("Д146 читают выше: сверху прибавилось — строка на месте, снизу — лента не шелохнулась, доли точки не теряются", э["читают выше"], [546, 546, 549, 546])
    eq("Д147 чата на экране нет — мерить нечего; видно то, что между шапкой и полем", [э["ленты нет"], э["что видно"], э["отступов нет"]],
       [0, {"left": 5, "right": 445, "width": 440, "top": 165, "bottom": 857, "height": 692}, [7, 9, 2]])
    eq("Д147а в начале чата прокрутить нечем: плеер убрали — строки доезжают вместе с шапкой, а без движения сразу на месте", э["начало чата"], [[0, [["0px 46px", 400]]], [0, []]])
    eq("Д147б померили сами — за шапкой и полем следим заново: вернулась прежняя высота, а она уже другая", э["померили сами"], ["снят", True])

    # снимок в пузыре
    н = Пусто(o["снимок в пузыре"] or {})
    eq("Д148 место под снимок: целиком, не больше 300×380 точек; мелкий — с палец, полоса — не тоньше строки; размера нет — как у обычного", н["рама"], {
        "стоймя": [285, 380], "вширь": [300, 225], "мелкий": [170, 170], "значок": [170, 170], "полоса вширь": [300, 74], "полоса стоймя": [63, 380],
        "ролик": [300, 169], "размера нет": [285, 380], "и у ролика": [300, 169]})
    eq("Д149 узнанный размер помним, присланный сервером — старше; плитка альбома сразу по первому фото", [н["размер запомнен"], н["плитка"]],
       [[[300, 225], [170, 170]], [" portraitLead", "", "", " wideLead", "", ""]])
    eq("Д150 размер файла: фото и ролик, без лишних ссылок в памяти; не вышло — через две секунды обходимся без него", н["размер файла"], {
        "фото": [1200, 1600, 1, 0, True, True, True], "ролик": [1920, 1080, 1, 0, True, True, True], "документ": [0, 0, 0, 0, True, True, True],
        "уже известен": [5, 6, 0, 0, True, True, True], "не читается": [0, 0, 1, 0, True, True, True], "пустой": [0, 0, 1, 0, True, True, True],
        "не дождались": [0, 0, 1, 0, False, False, True]})
    eq("Д151 снимок раскрыт до того, как встал в ленту, но не больше ста мегабайт на посылку; не вышло — не держим", [н["раскрыли заранее"], н["не вышло раскрыть"]],
       [[[[4000, 3000, "blob:ф#1"], [4000, 3000, "blob:ф#2"], [4000, 3000, "blob:ф#3"]], 2, 3],
        {"уже ушёл в ленту": [False, 0], "не читается": [False, 0], "не раскрылся": [False, 1200, 0], "ролик": [False, 1920, 1080, 0]}])
    eq("Д152 размера не прислали — узнали сами; лента пересобрана, только если место другое, и один раз на всех", [н["узнали размер"], н["трое сразу — лента один раз"], н["помним не больше пятисот"]], [{
        "другой": [[1600, 1200], ["грузим blob:x", "лента"]], "такой и ждали": [[1200, 1600], ["грузим blob:x"]], "прислал сервер": [None, []], "уже знаем": [[7, 7], []],
        "не читается": [None, ["грузим blob:x"]], "чат закрыли": [[1600, 1200], ["грузим blob:x"]], "файла нет": [None, []]}, 1, [500, True, False]])
    eq("Д153 пузырь шире снимка — по бокам он же, крошечный и растянутый; больше нигде и один раз", н["бока"], {
        "есть подпись": [1, 1, [16, 28], 1, []], "уже пузыря": [1, 1, [16, 28], 1, []], "во весь пузырь": [0, 0, None, 0, []], "не снимок": [0, 0, None, 0, []],
        "уже стоят": [0, 0, None, 0, []], "фото ещё едет": [0, 1, [16, 28], 1, [["load", True]]], "строку заменили, пока ехало": [0, 0, None, 0, [["load", True]]],
        "очень высокое": [1, 1, [16, 48], 1, []], "очень широкое": [1, 1, [16, 1], 1, []]})
    свой = {"data-img": "n1", "alt": "Фото"}
    eq("Д154 раскрытый снимок встаёт на место пустого, со всеми его приметами; в альбоме боков нет", н["на место"],
       [[[["на место", свой], "узнать blob:1", "бока готового", "на полку"], False], [[["на место", свой], "на полку"], False], [["src blob:1", "узнать blob:1", "бока", "на полку"], False]])

    # скрепка в приложении на айфоне
    ш = Пусто(o["скрепка в приложении"] or {})
    eq("Д155 шторка есть — только если приложение так и сказало; чужих слов не слушаем", ш["слова"],
       [[None, None, None], 0, [{"ask": True}, {}], [["attach", {"op": "open", "rect": {"x": 1}, "text": "подпись", "fill": "rgb(1, 2, 3)", "ink": "rgb(4, 5, 6)", "names": True}],
                                                      ["attach", {"op": "place", "rect": {"x": 2}}], ["attach", {"op": "close"}]]])
    eq("Д156 не в приложении — прежнее меню; поверх окна, правки и записи не открывается", [ш["не в приложении"], ш["не время"]], [[False, [], None], [[True, []]] * 3])
    место = {"x": 12, "y": 862, "w": 46, "h": 46}
    eq("Д157 нажал: приложению — место, набранное и цвета скрепки; второй скрепки под шторкой нет, при клавиатуре она ждёт слова", [ш["нажал"], ш["шторка говорит"], ш["при клавиатуре"]],
       [[True, [["open", место, "начал", "rgb(36, 35, 40)", "rgb(251, 250, 255)"], "клавиатура вниз", "выбор"], [True, ""], "hidden"], ["hidden", [["place", место]], "", True], ["", "hidden"]])
    eq("Д158 закрыл, не отправив, — дописанное в поле того же чата; ушёл из чата — шторка закрыта", [ш["закрыл, не отправив"], ш["слово без нажатия"], ш["ушёл из чата"]],
       [{"дописал": ["начал и дописал", ["поле", "черновик"], None], "не трогал": ["начал", [], None], "чат уже другой": ["начал", [], None]}, ["", [], None], [[], ["close"], None]])
    фото, тяжёлый = lambda *имена: [[x, True, 3, True] for x in имена], "«Файл больше 10 МБ не отправлен»"
    eq("Д159 отправил: фото — альбомом, ролик и файл — следом, подпись одна; снимков ждём не дольше четверти секунды; что не ушло — сказано, подпись цела", ш["отправил"], {
        "три фото с подписью": {"ушло": [["море", фото("1", "2", "3")]], "сказано": ["поле"], "поле": "", "когда": [1, 1, 1]},
        "фото, ролик и файл": {"ушло": [["всё", фото("1", "2")], ["", [["ролик", True, 0, False]]], ["", [["дог", True, 0, False]]]], "сказано": ["поле"] * 3, "поле": "", "когда": [0, 0, 3]},
        "одно фото": {"ушло": [["", фото("1")]], "сказано": ["поле"], "поле": "", "когда": [1, 1, 1]},
        "один тяжёлый": {"ушло": [["п", фото("1")]], "сказано": [тяжёлый, "поле"], "поле": "", "когда": [1, 1, 1]},
        "все тяжёлые": {"ушло": [], "сказано": [тяжёлый, "поле", "черновик"], "поле": "подпись цела", "когда": [0, 0, 0]},
        "чат сменился": {"ушло": [], "сказано": [], "поле": "", "когда": [0, 0, 0]}, "вошёл другой": {"ушло": [], "сказано": [], "поле": "", "когда": [0, 0, 0]},
        "снимок тянет": {"ушло": [["", [["1", True, 0, False]]]], "сказано": ["поле"], "поле": "", "когда": [0, 0, 1]}})
    НЕДАВНЕЕ = [["недавнее", ["ф1"], ["м1"]]]
    eq("Д159б файлы пришли без имён — имя и вид у них те, что назвало приложение; о ком промолчало — как есть", ш["как послали"].pop("имена словами"),
       [["море", [["вид.jpg", False, True], ["2", False, True]]], ["", [["акт.pdf", False, True]]]])
    eq("Д159а послали файлом — каждый своим документом; без подписи — набранное осталось в поле; недавнее шлём ещё раз, не загружая", ш["как послали"],
       {"файлом": [[["море", [["1", True, True]]], ["", [["2", True, True]]]], "", НЕДАВНЕЕ], "без подписи": [[["", [["1", False, True]]]], "море", НЕДАВНЕЕ],
        "ещё раз": [[["море", [["песня", False, False]]], ["", [["акт", False, False]]]], "", НЕДАВНЕЕ]})
    return True


# ── Е. порчи ───────────────────────────────────────────────────────────
def порчи(тексты):
    замены = {имя: (new, old) for ряд in B.SWAPS.values() for имя, old, new, _ in ряд}

    def без(*имена):
        """Сборка без наших замен: на их месте снова код пакета."""
        return [замены[имя][0] for имя in имена], [замены[имя][1] for имя in имена]

    НА_ТРЁХ = (
        ("«Связь» открывает прежний телефон", "  if(раздел) return раздел.open(где);\n", ""),
        ("раздел не знает, где открыться", "  if(раздел) return раздел.open(где);\n", "  if(раздел) return раздел.open();\n"),
        ("события до раздела не доходят", "  if(раздел) раздел.event(t, d);\n", "  if(раздел && t !== 'recent') раздел.event(t, d);\n"),
        ("скрытый режим теряет число", "  else if(t === 'team'){ TEAM_NEW = Number(d.unread) || 0; callMark(); }", "  else if(t === 'team'){ }"),
        ("цифра — только пропущенные", "  const n = CALL_MISS + TEAM_NEW;\n", "  const n = CALL_MISS;\n"),
        ("цифра — только непрочитанное", "  const n = CALL_MISS + TEAM_NEW;\n", "  const n = TEAM_NEW;\n"),
        ("скрытый режим оставляет раздел на экране", "    try{ if(TEAM){ TEAM.destroy(); TEAM = null; } }catch(e){}\n", ""),
        ("тап по шапке раздела увозит страницу под ним", ",#ambarCalls,#ambarTeam,'", ",#ambarCalls,'"),
        ("версия модуля разошлась", re.search(r"ambar-team\.js\?v=\d+", тексты["star"]).group(0), "ambar-team.js?v=99"),
        ("при открытом разделе свёрнутый звонок — под ним", re.search(re.escape(ОТКРЫТ) + r"\{z-index:\d+\}", тексты["star"]).group(0), ОТКРЫТ + "{z-index:149}"),
    )
    вышло = []
    for кто in СТРАНИЦЫ:
        for имя, было, стало in НА_ТРЁХ:
            if кто == "star" and было.startswith("    try{ if(TEAM)"):
                было = было[2:]
            if было.startswith(ОТКРЫТ):
                было = re.search(re.escape(ОТКРЫТ) + r"\{z-index:\d+\}", тексты[кто]).group(0)
            вышло.append((f"{кто}: {имя}", кто, было, стало))
        вышло += [(f"{кто}: предупреждение не доходит до телеграма", кто, "warning: 'warn', ", ""),
                  (f"{кто}: предупреждение звучит отказом", кто, "{ok: 'success', warn: 'warning', err: 'error'}[вид]", "вид === 'ok' ? 'success' : 'error'"),
                  (f"{кто}: жёсткий удар — лёгким", кто, "rigid: 'rigid', success: 'ok'", "rigid: 'light', success: 'ok'")]
        с_подписью = re.search(r"TEAM = AmbarTeamUI\.mount\(\{\n(?:.*\n){1,3}? +headers: \(\) => \(\{'Authorization'", тексты[кто]).group(0)
        вышло.append((f"{кто}: раздел без подписи", кто, с_подписью, с_подписью.replace("'Authorization'", "'X-Auth'")))
    return вышло + [
        ("STAR: в скрытом режиме раздел встаёт сам", "star", "  if(HIDE) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("оператор: в скрытом режиме раздел встаёт сам", "оператор", "  if(PANIC) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("водитель: в скрытом режиме раздел встаёт сам", "водитель", "  if(PANIC || GONE) return null;\n  if(TEAM ||", "  if(TEAM ||"),
        ("водитель: отвязан, а в телефоне осталось, с кем переписывался", "водитель", "'ambar_call_seen', 'ambar_team_round', ", "'ambar_call_seen', "),
        ("водитель: отвязан, а в телефоне осталось, какие реакции ставил", "водитель", ", 'ambar_team_moods']", "]"),
        ("STAR: раздел поверх экрана вызова", "star", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:401}"),
        ("STAR: раздел под панелью вкладок", "star", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:40}"),
        ("STAR: кнопка бота открывает не чаты", "star", "if(!HIDE) callOpen({tab: 'chats'});", "if(!HIDE) callOpen();"),
        ("STAR: кнопка бота открывает чаты и под скрытым режимом", "star", "if(!HIDE) callOpen({tab: 'chats'});", "callOpen({tab: 'chats'});"),
        ("STAR: страница под разделом едет", "star", " || !!(TEAM && TEAM.isOpen()));", ");"),
        ("STAR: раздел закрыли — страница отпущена посреди разговора", "star", "  caLock(слой === 'page' || слой === 'call' || ", "  caLock("),
        ("оператор: раздел поверх скрытого режима", "оператор", "#ambarTeam{z-index:160}", "#ambarTeam{z-index:410}"),
        ("оператор: раздел под листами", "оператор", "#ambarTeam{z-index:160}", "#ambarTeam{z-index:130}"),
        ("оператор: открытый раздел панель окном не считает", "оператор", ",#ambarTeam[data-open=\"1\"]')) return true;", "')) return true;"),
        ("оператор: раздел не знает, кто выбран", "оператор", "'X-Team-As': encodeURIComponent(curOp || '')", "'X-Team-As': ''"),
        ("оператор: раздел не знает, что никто не выбран", "оператор", "  if(раздел) раздел.state({pick: !curOp});\n", ""),
        ("оператор: сменился человек, а чаты прежнего на экране", "оператор", " if(раздел) раздел.reset(); }", " }"),
        ("оператор: кнопка бота открывает чаты на каждой смене", "оператор", "  if(_teamWanted){ _teamWanted = false; callOpen", "  if(_teamWanted){ callOpen"),
        ("оператор: мигает о звонке, когда непрочитано сообщение", "оператор", "classList.toggle('has-missed', !!CALL_MISS);", "classList.toggle('has-missed', !!n);"),
        ("водитель: раздел поверх нового заказа", "водитель", "#ambarTeam{z-index:190}", "#ambarTeam{z-index:205}"),
        ("водитель: звонит и при закрытой смене", "водитель", "return !SH || !!(SH.opened && !SH.closed);", "return true;"),
        ("водитель: уехавшему — «Вы не на работе» вместо игры", "водитель", "{payload: (ошибка && ошибка.payload) || {error: код}}", "{payload: {error: код}}"),
        ("водитель: отвязан, а раздел просто закрыт", "водитель", "          if(isGone(e)) goneSet(); else if(isLockOut(e))", "          if(isLockOut(e))"),
        ("водитель: любой отказ — «закрыт вход»", "водитель", " else if(isLockOut(e)) lockOut(e); else return false;", " else lockOut(e);"),
        ("водитель: у отвязанного остаются избранные", "водитель", "    ['ambar_call_fav', 'ambar_call_quick', ", "    ['ambar_call_quick', "),
        ("водитель: у отвязанного остаётся фон чатов", "водитель", "  try{ indexedDB.deleteDatabase('ambar-chat-backgrounds'); }catch(e){}", "  "),
        ("водитель: кнопка бота открывает чаты дважды", "водитель", "if(_teamWanted){ _teamWanted = false; callOpen({tab: 'chats'}); } }", "if(_teamWanted){ callOpen({tab: 'chats'}); } }"),
        ("водитель: страница под разделом едет", "водитель", "        cover:  caSync,\n        // Смена", "        // Смена"),
        # связь с сервером
        ("запись: сколько ушло, не видно", "связка", "x.upload.onprogress=e=>{if(e.lengthComputable)seen(e.loaded/e.total)}", "x.upload.onprogress=()=>{}"),
        ("запись: крестик не обрывает загрузку", "связка", "  signal.addEventListener('abort',()=>x.abort())\n", ""),
        ("запись: уходит без подписи", "связка", "  for(const [name,value] of Object.entries(headers))x.setRequestHeader(name,value)\n", ""),
        ("запись: отказ сервера — за успех", "связка", "new Response(x.responseText,{status:x.status})", "new Response(x.responseText)"),
        ("запись: отмены у отправки нет", "связка", "  if(seen)seen.stop=()=>stop.abort()      // отправку отменили\n", "  if(seen)seen.stop=()=>{}\n"),
        ("связь: каждый раз просит всё", "связка", "  for(const [id,c] of rooms)have[id]=c.v\n", ""),
        ("связь: страница портит свою же память", "связка", "messages:c.messages.slice(),pins:c.pins.slice()}", "messages:c.messages,pins:c.pins.slice()}"),
        ("связь: незнакомый чат остаётся пустым", "связка", "  if(a.rooms.some(r=>!r.messages&&!rooms.has(r.id)))a=await ask({have:{},open:true,pics:[...pics.keys()]})\n",
         "  a.rooms=a.rooms.filter(r=>r.messages||rooms.has(r.id))\n"),
        ("связь: ушедшие чаты копятся", "связка", "   for(const id of rooms.keys())if(!live.has(id))rooms.delete(id)\n", ""),
        ("связь: первый сбой — сразу картинка", "связка", "  for(const ms of last?[]:[1600,3200]){", "  for(const ms of []){"),
        ("связь: стучится и после отказа в доступе", "связка", "catch(e){if(dead||e.status&&e.status<500)throw e}", "catch(e){if(dead)throw e}"),
        ("связь: страница не знает, почему отказали", "связка", ",{status:res.status,code,payload:a})", ",{status:res.status,code})"),
        ("связь: код отказа теряется", "связка", "code=String(a?.code||'')||(/^[a-z_]+$/.test(word)?word:'')", "code=String(a?.code||'')"),
        ("связь: человеку показываем код вместо слов", "связка", "const say=/[а-яё]/i.test(word)?word:", "const say=word?word:"),
        ("связь: опоздавший ответ затирает новый", "связка", "  if(my===turn){\n", "  if(true){\n"),
        ("связь: закрытый раздел опрашивает сервер", "связка", "  if(last&&!awake())return null\n", ""),
        ("связь: закрытый раздел говорит «в сети»", "связка", "   if(body.op==='presence'&&!gone&&!awake())return Promise.resolve({})\n", ""),
        ("связь: «ушёл» теряется вместе со страницей", "связка", "{body,keepalive:gone}", "{body}"),
        ("связь: имя вложения уходит лишним", "связка", "  act({attachment,...body}){", "  act(body){"),
        ("связь: один файл едет дважды", "связка", "  if(old){files.delete(f.id);files.set(f.id,old);return old}\n", ""),
        ("связь: сбой файла запоминается навсегда", "связка", "  },()=>{if(files.get(f.id)===get)files.delete(f.id)})", "  },()=>{})"),
        ("связь: файлы забивают память", "связка", "    files.delete(id);filesSize-=p.size\n", ""),
        ("связь: имя файла — как есть", "связка", "{room,name:goodName(file.name),", "{room,name:String(file.name),"),
        ("связь: у длинного имени отрезан тип", "связка", "return s.slice(0,120-tail.length)+tail", "return s.slice(0,120)"),
        ("связь: убранный раздел дожидается ответов", "связка", "for(const c of flying)c.abort();", ""),
        ("связь: убранный раздел шлёт новое", "связка", "  if(dead)throw new DOMException('closed','AbortError')\n", ""),
        # связь с сервером: фото и кружок
        ("связь: серверу не говорим, какие фото уже есть", "связка", "  let a=await ask({have,open:true,pics:[...pics.keys()],...(!force&&tag?{tag}:{})})\n",
         "  let a=await ask({have,open:true,...(!force&&tag?{tag}:{})})\n"),
        ("связь: фото по метке из памяти не достаём", "связка", "   return pics.get(v.slice(1))||''\n", "   return ''\n"),
        ("связь: приехавшее фото не запоминаем", "связка", "  for(const [mark,data] of Object.entries(a.pictures||{}))pics.set(mark,data)\n", ""),
        ("связь: метка уходит на экран вместо фото", "связка", "   if(typeof v!=='string'||v[0]!=='#')return v||''\n", "   if(true)return v||''\n"),
        ("связь: снятые фото копятся в памяти", "связка", "   for(const mark of pics.keys())if(!used.has(mark))pics.delete(mark)\n", ""),
        ("связь: все фото разом уходят странице при каждом ответе", "связка", "  delete now.tag;delete now.pictures\n", "  delete now.tag\n"),
        ("связь: кружок уходит обычным видео", "связка", "...(round?{round:true}:{}),", ""),
        ("связь: кружком уходит всё подряд", "связка", "...(round?{round:true}:{})", "round:true"),
        ("связь: большой файл обрывается через шестнадцать секунд", "связка", "{raw:file,wait:150000,", "{raw:file,wait:16000,"),
        # связка в работе: ссылки, копирование, проигрыватель, раздел
        ("связка: ссылка открывается с доступом к нашей странице", "связка", "window.open(url,'_blank','noopener')", "window.open(url,'_blank')"),
        ("связка: ссылку открывает страница, а не телеграм", "связка",
         " try{if(window.Telegram?.WebApp?.openLink){window.Telegram.WebApp.openLink(url);return}}catch{}\n",
         " try{if(false){window.Telegram.WebApp.openLink(url);return}}catch{}\n"),
        ("связка: ссылка открывается дважды", "связка", "{window.Telegram.WebApp.openLink(url);return}}catch{}\n", "{window.Telegram.WebApp.openLink(url)}}catch{}\n"),
        ("связка: буфер закрыт — копирование молча не выходит", "связка", "try{t.setSelectionRange(0,text.length);ok=document.execCommand('copy')}catch{}",
         "try{t.setSelectionRange(0,text.length);document.execCommand('copy')}catch{}"),
        ("связка: поле для копирования остаётся на странице", "связка", " t.remove()\n FEEL(ok?'success':'error')\n",
         " FEEL(ok?'success':'error')\n"),
        ("связка: скопировали, а следом — «не удалось»", "связка", " try{await navigator.clipboard.writeText(text);FEEL('success');return}catch{}\n",
         " try{await navigator.clipboard.writeText(text);FEEL('success')}catch{}\n"),
        ("связка: не скопировалось, а на экране галочка", "связка", " if(!ok)throw Error('Не удалось скопировать')\n", ""),
        ("связка: проигрыватель в нажатии не разбужен", "связка", " a.play().catch(()=>{})\n", ""),
        ("связка: будим проигрыватель без звука тишины", "связка", " a.src=HUSH\n", ""),
        ("связка: страница не знает, что раздел открыт", "связка", "   document.documentElement.classList.add('team-open')\n", ""),
        ("связка: раздел закрыт, а страница считает его открытым", "связка", "  document.documentElement.classList.remove('team-open')\n", ""),
        ("связка: закрытый раздел пишет и играет дальше", "связка", "  ui?.pause()\n", ""),
        ("связка: приложение не слышит, что сейчас выберут", "связка", "  onPick:kind=>tell('pick',kind),\n", ""),
        ("связка: стрелка выхода пакета ничего не закрывает", "связка", "  leaveSection:()=>close(),\n", "  leaveSection:()=>{},\n"),
        ("связка: под экраном вызова раздел считается на виду", "связка", " const covered=()=>!shown||phone()?.mode?.()==='call'\n", " const covered=()=>!shown\n"),
        ("связка: закрытый раздел считается на виду", "связка", " const covered=()=>!shown||phone()?.mode?.()==='call'\n",
         " const covered=()=>phone()?.mode?.()==='call'\n"),
        ("связка: открыли снова — кружки стоят", "связка", "go();sync();ui.seen();ui.resume()}\n", "go();sync();ui.seen()}\n"),
        ("связка: открыли снова — не прочитано", "связка", "go();sync();ui.seen();ui.resume()}\n", "go();sync();ui.resume()}\n"),
        ("связка: разговор кончился — кружки стоят", "связка", "setTimeout(()=>{ui?.seen();ui?.resume();journal()},600)", "setTimeout(()=>{ui?.seen();journal()},600)"),
        ("связка: закрытый раздел берёт нажатия", "связка", "  shadow.activeElement?.blur()\n  hostEl.dataset.open='0';hostEl.inert=true\n",
         "  shadow.activeElement?.blur()\n  hostEl.dataset.open='0'\n"),
        ("связка: на экране загрузки стрелка выхода — не та, что рисует пакет", "связка", "ic glass exitTeam hubClose\" type=\"button\"", "ic glass hubClose\" type=\"button\""),
        # связка в работе: отклик
        ("отклик: без паузы между ударами", "связка", "  if(gap<40){\n", "  if(gap<0){\n"),
        ("отклик: успех, отказ и предупреждение глотает пауза", "связка", "if(kind!==feltKind&&/^(?:success|warning|error)$/.test(kind))", "if(false)"),
        ("отклик: предупреждение глотает пауза", "связка", "(?:success|warning|error)", "(?:success|error)"),
        ("отклик: мягкий удар обратно через порог догоняет жест", "связка", "(?:success|warning|error)", "(?:success|warning|error|soft)"),
        ("отклик: один отказ бьёт дважды", "связка", "   if(kind!==feltKind&&/", "   if(true&&/"),
        ("отклик: телефон бьёт, когда страницы не видно", "связка", "  if(document.hidden)return\n  const gap=", "  const gap="),
        ("отклик: сила до телефона не доходит", "связка", "tell('haptic',kind,force)", "tell('haptic',kind)"),
        ("отклик: убранный раздел бьёт дальше", "связка", "SHADOW=null;FEEL=()=>{};made=null", "SHADOW=null;made=null"),
        ("отклик: чужое сообщение бьёт", "связка", "   tell('badge',unread)\n   if(shown)sync()\n", "   tell('badge',unread);feel('light')\n   if(shown)sync()\n"),
        ("отклик: скопировал — молча", "связка", "await navigator.clipboard.writeText(text);FEEL('success');return", "await navigator.clipboard.writeText(text);return"),
        ("отклик: порог бьёт на каждом движении", "связка", " if(over===!!d.felt)return\n", ""),
        ("отклик: порог дребезжит на границе", "связка", "d.felt?value>edge-4:value>=edge", "value>=edge"),
        ("отклик: обратно через порог — так же сильно", "связка", "haptic?.('soft',.5)", "haptic?.(kind)"),
        ("отклик: удалить чат — лёгким", "связка", " if(CUT_OPS.has(op)||op==='roomsAction'&&x.action==='hide')haptic('rigid')\n else if(TAP_OPS.has(op))haptic('light')\n",
         " if(CUT_OPS.has(op)||TAP_OPS.has(op))haptic('light')\n"),
        ("отклик: удалить несколько чатов — лёгким", "связка", "CUT_OPS.has(op)||op==='roomsAction'&&x.action==='hide'", "CUT_OPS.has(op)"),
        ("отклик: лёгкое действие бьёт и по ответу сервера", "связка", "if(!TAP_OPS.has(op)&&!CUT_OPS.has(op)", "if(!CUT_OPS.has(op)"),
        ("отклик: удаление сообщения бьёт дважды", "связка", "new Set(['delete','deleteMany','undelete','direct'])", "new Set(['direct'])"),
        ("отклик: «Отмена» бьёт", "связка", "new Set(['delete','deleteMany','undelete','direct'])", "new Set(['delete','deleteMany','direct'])"),
        ("отклик: свайп строки бьёт и на пороге, и на отпускании", "связка", " if(FELT)return\n", ""),
        ("отклик: после сбоя в свайпе действия молчат", "связка", "{FELT=true;try{run()}finally{FELT=false}}", "{FELT=true;run();FELT=false}"),
        ("отклик: линза и нажатие бьют вдвоём", "связка", "const lensUp=el=>!!el?.classList.contains('isLifting')", "const lensUp=el=>false"),
        # связка в работе: что знает приложение
        ("вид: приложение слышит об одном и том же", "связка", "  if(now.open===seen.open&&now.page===seen.page&&now.room===seen.room)return\n", ""),
        ("вид: чат не назван", "связка", "room:v&&v.room||null}", "room:null}"),
        ("вид: раздел закрыт, а приложение думает, что чат на экране", "связка", "backShown(false);tell('cover',false);look()", "backShown(false);tell('cover',false)"),
        ("вид: человек сменился, а приложение помнит прежний чат", "связка", "tell('badge',0);look(true)", "tell('badge',0)"),
        ("вид: раздел открыли, а приложение не знает", "связка", "  journal();look()\n", "  journal()\n"),
        ("вид: вкладка и чат — двумя вестями", "связка", "{looking=true;queueMicrotask(()=>{looking=false;look()})}", "{look()}"),
        ("уведомление: просьба забыта, пока ехали данные", "связка", "  if(!ui||!wire?.last())return\n  const to=want\n", "  if(!ui)return\n  const to=want\n"),
        ("уведомление: чат открывается снова и снова", "связка", "  const to=want\n  want={}\n", "  const to=want\n"),
        ("уведомление: закрыли, не дождавшись, а чат потом открылся", "связка", "  shown=false;want={}\n", "  shown=false\n"),
        ("уведомление: после нового входа чат забыт", "связка", "{close();want=to;return}", "{close();return}"),
        # версия для браузера
        ("браузер: экран вызова под разделом", "браузер", "#ambarCalls[data-mode=call]{z-index:400}", "#ambarCalls[data-mode=call]{z-index:199}"),
        ("браузер: раздел поверх экрана вызова", "браузер", "#ambarTeam{z-index:200}", "#ambarTeam{z-index:401}"),
        ("браузер: при открытом разделе свёрнутый звонок — под ним", "браузер", ОТКРЫТ + "{z-index:201}", ОТКРЫТ + "{z-index:199}"),
        ("браузер: окошко свёрнутого звонка ложится на панель вкладок раздела", "браузер", ОКОШКО + "\n", ""),
        ("браузер: строка свёрнутого звонка — поверх кнопок шапки", "браузер", СТРОКА + "\n", ""),
        ("браузер: раздел стоит на странице раньше телефона", "браузер", "  mountCalls(); mountTeam();\n", "  mountTeam(); mountCalls();\n"),
        ("браузер: картинки сбоя на странице нет", "браузер", "<script src=\"/vendor/ambar-fail.js?v={{v}}\"></script>\n", ""),
        ("браузер: модуль подключён раньше телефона", "браузер",
         "<script src=\"/vendor/ambar-calls-ui.js?v={{v}}\"></script>\n<script src=\"/vendor/ambar-team.js?v={{v}}\"></script>\n",
         "<script src=\"/vendor/ambar-team.js?v={{v}}\"></script>\n<script src=\"/vendor/ambar-calls-ui.js?v={{v}}\"></script>\n"),
        ("STAR: тень спрятанной шторки ложится на чат", "star", "\nhtml.team-open .scan-info:not(.on){box-shadow:none}\n", "\n"),
        ("браузер: отклик приложению не уходит", "браузер", "APP.send('haptic', ", "APP.send('tap', "),
        ("браузер: сила отклика теряется", "браузер", "i === undefined ? {k} : {k, i}", "{k}"),
        ("браузер: без приложения отклик рвёт нажатие", "браузер", "{ if(APP) APP.send('haptic'", "{ APP.send('haptic'"),
    ] + [(f"сборка без правки: {имя}", "модуль", строка, "/*-*/") for имя, строка in НУЖНО.items()] + [
         (f"сборка без отклика: {имя}", "модуль", строка, "/*-*/") for имя, строка in ОТКЛИК.items()] + [
        ("модуль ходит на чужой адрес", "модуль", "/api/team/search'", "/api/driver/search'"),
        ("модуль пишет в память телефона", "модуль", "\nconst icons=", "\nlocalStorage.x=1;\nconst icons="),
        ("эмодзи в интерфейсе", "модуль", "const styles={default:'Сияние',", "const styles={default:'✨ Сияние',"),
        ("имя модуля закрывает собой CSS браузера", "модуль", "\nconst STYLES=", "\nconst CSS='',STYLES="),
        ("кружок: открыли фото — маленького не видно", "модуль", "position:absolute;z-index:26;display:block;width:150px", "position:absolute;z-index:15;display:block;width:150px"),
        ("стрелка вниз: темнее остальных островков", "модуль", "#amt#amt .room>.toBottom{--pop:", "#amt#amt .room>.toBottom{--pane:#000;--pop:"),
        ("поясняющая строка пакета вернулась", "модуль", "\nconst icons=", "\nconst NOTE='Жалобу видят только модераторы.';\nconst icons="),
        ("обрезанное видео — «больше 20 МБ», как в пакете", "модуль", *без("record.size-export-say")),
    ] + [(имя, "связка", было, стало) for имя, было, стало in (
        # чат во весь экран
        ("экран: распорка заводится второй раз", " if(!room||room.shadowRoot)return\n", " if(!room)return\n"),
        ("экран: края — поверх шапки и поля", ".join('')+'<slot></slot>'\n", ".join('').replace(/^/,'<slot></slot>')\n"),
        ("экран: у конца переписка уходит под поле", "  if(end)feed.scrollTop=feed.scrollHeight\n  else if(by)", "  if(by)"),
        ("экран: читают выше, а строка уехала под шапку", "  else if(by){rest+=by;", "  else if(false){rest+=by;"),
        ("экран: выросло поле — строка уехала", "by=head===undefined?0:up-head\n", "by=head===undefined?0:up-head+low-foot\n"),
        ("экран: доли точки теряются", "{rest+=by;const step=Math.trunc(rest);feed.scrollTop+=step;rest-=step}", "{feed.scrollTop+=by}"),
        ("экран: клавиатура сочтена полем", "low=px(all.bottom-free.bottom-parseFloat(own.paddingBottom))", "low=px(all.bottom-free.bottom)"),
        ("экран: отступ телеграма — дважды", "up=px(free.top-all.top-parseFloat(own.paddingTop))", "up=px(free.top-all.top)"),
        ("экран: пишет стили без нужды", "  if(up===head&&low===foot)return\n", ""),
        ("экран: за шапкой и полем не следит", " const eye=new ResizeObserver(fit)\n eye.observe(mid)\n", " const eye=new ResizeObserver(fit)\n"),
        ("экран: прежнюю высоту после своего замера проспали", "{fit();eye.unobserve(mid);eye.observe(mid)}", "{fit()}"),
        ("экран: в начале чата строки прыгают за шапкой", "  if(Math.abs(slip)>1&&!isCalm()", "  if(false&&!isCalm()"),
        ("экран: строки едут и там, где движений не просили", "  if(Math.abs(slip)>1&&!isCalm()", "  if(Math.abs(slip)>1"),
        ("экран: закрытое шапкой сочтено видимым", " const top=box.top+(parseFloat(own.scrollPaddingTop)||0),", " const top=box.top,"),
        ("экран: закрытое полем сочтено видимым", "bottom=box.bottom-(parseFloat(own.scrollPaddingBottom)||0)\n", "bottom=box.bottom\n"),
        # скрепка в приложении: слова
        ("скрепка: старое приложение без шторки", " if(!app?.caps?.includes?.('attach'))return null\n", " if(!app?.on)return null\n"),
        ("скрепка: чужие слова — за свои", "if(type==='attach')tray.on?.(data||{})", "tray.on?.(data||{})"),
        ("скрепка: набранное шторке не сказано", "say('open',{rect,text,fill,ink,names:true})", "say('open',{rect,fill,ink,names:true})"),
        ("шторка: приложению не сказано, что файлы назовёт страница", "fill,ink,names:true})", "fill,ink})"),
        ("связь: размер снимка до сервера не едет", "...(file.doc?{doc:true}:{}),w:file.w,h:file.h}", "...(file.doc?{doc:true}:{})}"),
    )] + [(имя, "код", было, стало) for имя, было, стало in (
        # ссылки
        ("ссылки: ссылкой становится середина слова", "   if(hit.index&&/[\\p{L}\\p{N}_]/u.test(text[hit.index-1]))continue\n", ""),
        ("ссылки: точка и запятая после адреса попадают в ссылку", "     else if(!/[.,!?:;…]/.test(c))break\n", "     else break\n"),
        ("ссылки: текст перед ссылкой — разметкой", "   html+=esc(text.slice(cursor,start))\n", "   html+=text.slice(cursor,start)\n"),
        ("ссылки: текст после ссылки — разметкой", " return html+esc(text.slice(cursor))\n", " return html+text.slice(cursor)\n"),
        ("ссылки: адрес в разметке — как пришёл", "'<a class=\"messageLink cursor-interaction\" href=\"'+esc(url.href)+'\"",
         "'<a class=\"messageLink cursor-interaction\" href=\"'+url.href+'\""),
        ("ссылки: открытая страница видит нашу", " rel=\"noopener noreferrer\" referrerpolicy=\"no-referrer\">'+esc(label)+'</a>'",
         " referrerpolicy=\"no-referrer\">'+esc(label)+'</a>'"),
        ("ссылки: где наружу нельзя, ссылка всё равно открывается", "   html+=allowExternal?\n", "   html+=true?\n"),
        ("ссылки: из подписей ссылки не берём", " for(const text of [m.text,m.caption,m.file?.caption]){\n", " for(const text of [m.text]){\n"),
        # копирование
        ("копирование: без нашей замены — буфера нет, и копировать «можно только в приложении»", *без("account.copy")),
        ("копирование: галочки нет", "   mark.classList.add('copied')\n", ""),
        ("копирование: галочка висит две минуты", "     if(visible)done?.()\n   },1200)", "     if(visible)done?.()\n   },120000)"),
        ("копирование: галочка остаётся навсегда", "     mark.classList.remove('copied')\n", ""),
        ("копирование: «Скопировано» не объявлено", "   status.textContent='Скопировано'\n", ""),
        ("копирование: о сбое молчим", "   if(error){reset();notify(error);return}\n", "   if(error){reset();return}\n"),
        # запись в браузере: одна кнопка
        ("запись: самоусиление микрофона включено", "autoGainControl:false", "autoGainControl:true"),
        ("запись: шумоподавление браузера включено", "noiseSuppression:false", "noiseSuppression:true"),
        ("запись: эхоподавление браузера включено", "echoCancellation:false", "echoCancellation:true"),
        ("запись: голос на 56 кбит/с", "audioBitsPerSecond:round?64000:128000", "audioBitsPerSecond:round?64000:56000"),
        ("запись: кружок на 1,2 Мбит/с — минута не проходит в десять мегабайт", "...(round&&{videoBitsPerSecond:900000})", "...(round&&{videoBitsPerSecond:1200000})"),
        ("запись: нет микрофона — молчит", "return onError(round?'Камера недоступна.':'Микрофон недоступен. Прикрепите аудиофайл.')", "return"),
        ("запись: выключенная кнопка держит палец", "if(e.isPrimary&&!e.button&&!button.disabled)pen.press(e)", "if(e.isPrimary&&!e.button)pen.press(e)"),
        ("запись: уровень — как есть, тихая речь не видна", "level=.7*peak/loud", "level=.7*peak"),
        ("запись: уровень меряется не от самого громкого", "loud=Math.max(peak,loud*.998,.01)", "loud=Math.max(peak,.01)"),
        ("запись: касание режим не меняет", "   lastTap=now()\n   toggle()\n", "   lastTap=now()\n"),
        ("запись: дрогнул палец — режим сменился дважды", "||now()-lastTap<PEN_TWICE)return", ")return"),
        ("запись: палец увели, а режим сменился", "if(isLost||far>=24||", "if(isLost||"),
        ("запись: щелчок вдогонку меняет режим ещё раз", "if(!e.detail&&step==='idle')toggle()", "if(step==='idle')toggle()"),
        ("запись: щелчок без пальца ничего не меняет", "click(e){if(!e.detail&&step==='idle')toggle()}", "click(e){}"),
        ("запись: кружок пишется голосовым", "  take=penTake(round)\n", "  take=penTake(false)\n"),
        ("запись: предел вдесятеро больше", "most=round?59.5:120", "most=round?595:1200"),
        ("запись: обрывок уходит сообщением", "  if(own.seconds<own.least){haptic('error');return close('dropped')}\n", ""),
        ("запись: влево не отменяет", "if(slip.now==='cancel')close('cancelled')", "if(false)close('cancelled')"),
        ("запись: вверх не запирает", "else if(slip.now==='lock')lock()", "else if(false)lock()"),
        ("запись: отпустили далеко слева — всё равно ушло", "left>100||vx<-400?'cancel'", "vx<-400?'cancel'"),
        ("запись: бросок влево не отменяет", "left>100||vx<-400?'cancel'", "left>100?'cancel'"),
        ("запись: бросок вверх не запирает", "up>60||up>0&&vy<-400?'lock'", "up>60?'lock'"),
        ("запись: бросок меряют по всему пути", "start=finger.trail.find(p=>end[0]-p[0]<80)||end", "start=finger.trail[0]"),
        ("запись: наискось решает не та сторона", "=>left>up?(left>100", "=>left>0?(left>100"),
        ("запись: разрешение пришло после отмены — микрофон остался включён", "  if(mine!==turn)return penDrop(stream)\n", "  if(mine!==turn)return\n"),
        ("запись: после записи микрофон остаётся включён", "  penDrop(job.stream)\n", ""),
        ("запись: начало записи — молча", "  haptic('light')\n  // Телефон ещё не спрашивал", "  // Телефон ещё не спрашивал"),
        ("запись: замок — лёгким", "  isLocked=true\n  haptic('rigid')\n", "  isLocked=true\n  haptic('light')\n"),
        ("запись: пауза — молча", "  free()\n  haptic('light')\n  const closing", "  free()\n  const closing"),
        ("запись: ушло — молча", "  haptic('selection')\n  curtain.show()\n", "  curtain.show()\n"),
        ("запись: на паузе записанное пропало", "  if(job.at)clips.push(clip)\n", ""),
        ("запись: на паузе страница думает, что запись идёт", "  onMode('paused',own.round)\n", "  onMode('recording',own.round)\n"),
        ("запись: вырезанное всё равно уходит", "const part=step==='still'&&!stage.cut.isWhole?stage.cut.part:null", "const part=null"),
        ("запись: «дальше» — прежний звук играет поверх новой записи", "  const own=take,part=stage.cut.isWhole?null:stage.cut.part\n  hush()\n", "  const own=take,part=stage.cut.isWhole?null:stage.cut.part\n"),
        ("запись: прослушали до конца, а звук идёт дальше", "if(tone.isPlaying&&(tone.isOver||tone.time>=end-.015))ended()", "if(tone.isPlaying&&tone.isOver)ended()"),
        ("запись: файла не будет, а сообщение ждёт его вечно", ".then(file=>item.ready(file),()=>item.ready(null))", ".then(file=>item.ready(file),()=>{})"),
        ("запись: браузер не отдал файл — ждём вечно", "const wait=setTimeout(end,4000)", "const wait=0"),
        ("запись: нетронутую собирают заново", "  if(some.length===1&&one.start<1e-6&&one.end>one.duration-1e-3)return one.file\n", ""),
        ("запись: сейчас спросят про микрофон, а запись уже идёт", "  if(allowed==='prompt'){free();return ask(round)}\n", ""),
        ("запись: микрофон запрещён давно, а мы спрашиваем", "if(allowed==='denied'){", "if(false){"),
        ("запись: камеру запретили — молчит и микрофон", "(round?['microphone','camera']:['microphone'])", "['microphone','camera']"),
        ("запись: в доступе отказали — молчит", "   onError(penWhy(error,own.round))\n", ""),
        ("запись: позвонили — записанное пропало", "else if(step==='running')take.isOpen||take.seconds?pause():close('dropped')", "else if(step==='running')close('dropped')"),
        ("запись: палец отняла система — сообщение ушло", "if(isLost)take.isOpen?lock():close('dropped')", "if(isLost)finish()"),
        ("запись: чат закрыли, а микрофон слушает", "  cancel:()=>close(step==='still'?'deleted':'cancelled'),\n", "  cancel(){},\n"),
        ("запись: чужой палец отпускает кнопку", "on('pointerup',e=>{if(finger?.id===e.pointerId){", "on('pointerup',e=>{if(finger){"),
        ("запись: клавишей не запереть", "if(finger?.id==='key'&&e.key==='ArrowUp')", "if(false)"),
        ("запись: кружку пририсовали волну", "round?undefined:own.peaks(100,[from,to])", "own.peaks(100,[from,to])"),
        ("запись: на паузе хлопок прижимает остальное к полу", "full=Math.max(.01,1.8*all.reduce((a,b)=>a+b,0)/count)", "full=Math.max(.01,...all)"),
        ("запись: волна обрезанного — от всей записи", "   const all=tops(count,part),full=Math.max(.01,...all)\n", "   const all=tops(count,[0,own.seconds]),full=Math.max(.01,...all)\n"),
        ("запись: выбранное — только из первого куска", "   offset+=clip.end-clip.start\n  }\n  return some\n", "   offset+=clip.end-clip.start\n   break\n  }\n  return some\n"),
        ("запись: отправили, а поле не вернулось", "  curtain.show()\n  onMode('idle',round)\n  const item=", "  onMode('idle',round)\n  const item="),
        ("запись: удалили, а поле не вернулось", "  take.close()\n  curtain.show()\n", "  take.close()\n"),
        # запись после обрезки
        ("обрезка: WAV на 24 кГц, как в пакете", *без("record.wav-rate")),
        ("обрезка: куски встык, со щелчком", *без("record.wav-edges")),
        ("обрезка: тихая запись уходит в 16 бит как есть", *без("record.wav-level")),
        ("обрезка: в обработку идёт и двадцать мегабайт", *без("record.size-export")),
        # верхний плеер
        ("плеер: проигрыватель заводим, когда запись уже приехала, — телефон молчит", *без("play.wake", "play.wake-use", "play.wake-drop")),
        ("плеер: запись не доехала, а разбуженный проигрыватель играет", "   try{data=await service.blob(m.file)}catch{\n     woken.pause()\n",
         "   try{data=await service.blob(m.file)}catch{\n"),
        ("плеер: запись уже не нужна, а разбуженный проигрыватель играет тишину дальше", *без("play.wake-drop")),
        ("плеер: о недоехавшей записи молчим", "     if(key===generation){stop();announce('Не удалось загрузить аудио')}\n", "     if(key===generation)stop()\n"),
        ("плеер: выбранная скорость слетает с началом записи", "   media.defaultPlaybackRate=media.playbackRate\n", ""),
        ("плеер: у кружка линия перемотки", "   seek.hidden=$('.pbTrack').hidden=!!file.round\n", "   seek.hidden=$('.pbTrack').hidden=false\n"),
        ("плеер: в группе нет её названия", "   it.secondary=music?sender:(file.voice||file.round)&&group||mediaKind(file)\n", "   it.secondary=music?sender:mediaKind(file)\n"),
        ("плеер: музыка — с расширением файла", "const deckTitle=file=>file.name.replace(/\\.[^.]+$/,'')", "const deckTitle=file=>file.name"),
        ("плеер: скорость касанием — только 1× и 2×", "   setSpeed(n<1?1:n<1.5?1.5:n<2?2:1)\n", "   setSpeed(n<2?2:1)\n"),
        ("плеер: скорость следующему голосовому не достаётся", "   if(!item.music)speed=n\n", ""),
        ("плеер: музыка играет со скоростью голосовых", "   media.playbackRate=music?1:speed\n", "   media.playbackRate=speed\n"),
        ("плеер: удержание скорости меню не открывает", "   hold=setTimeout(()=>{held=true;haptic('medium');options(true)},420)\n",
         "   hold=setTimeout(()=>{held=true;haptic('medium');options(true)},42000)\n"),
        ("плеер: меню скорости открывается без удара", "{held=true;haptic('medium');options(true)}", "{held=true;options(true)}"),
        ("плеер: насечки ползунка молчат", *без("play.feel-notch")),
        ("плеер: выбор скорости молчит", *без("play.feel-pick")),
        ("плеер: меню скорости пропадает разом", *без("play.rate-out")),
        ("плеер: меню скорости тает без размытия", "   if(!open)twinOut(menu,'scale(.3)',true)\n", "   if(!open)twinOut(menu,'scale(.3)')\n"),
        ("плеер: меню скорости закрывается, едва убран палец", "   if(held&&e.detail){held=false;return}\n", ""),
        ("плеер: в списке скоростей нет 0.5×", " const presets=[.5,1,1.5,2]\n", " const presets=[1,1.5,2]\n"),
        ("плеер: ползунок скорости — до 2×", "<input type=\"range\" min=\"2\" max=\"25\" value=\"10\"", "<input type=\"range\" min=\"2\" max=\"20\" value=\"10\""),
        ("плеер: ползунок ставит скорость вдесятеро больше", " slider.oninput=()=>{setSpeed(+slider.value/10);haptic()}\n", " slider.oninput=()=>{setSpeed(+slider.value);haptic()}\n"),
        ("плеер: выбрали скорость, а меню висит", " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);options(false);haptic()}}\n",
         " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);haptic()}}\n"),
        ("плеер: закрыли, а чат не знает", "   finished(prev)\n", ""),
        ("плеер: закрыли, а звук идёт", "   media.pause()\n   if(media.readyState)media.currentTime=0\n", "   if(media.readyState)media.currentTime=0\n"),
        ("плеер: закрыли, а капсула осталась", "   if(keep!==true)bar.hidden=true\n", ""),
        ("плеер: следующая запись едет, а полоски нет", "   stop(!bar.hidden)\n   if(!bar.hidden){\n     coming=", "   stop()\n   if(!bar.hidden){\n     coming="),
        ("плеер: запись едет, а полоска подписана прежней", "     refreshCaption()\n   }\n   const key=generation\n", "   }\n   const key=generation\n"),
        ("плеер: у кружка на полоске дорожка, пока он едет", "     seek.hidden=$('.pbTrack').hidden=!!m.file.round\n", ""),
        ("плеер: закрыли, а запись всё равно заиграла", "   return ()=>key===generation\n", "   return ()=>true\n"),
        ("плеер: после записи ничего дальше", "     if(!skipBy(1)&&!next(active))stop()\n", "     if(!skipBy(1))stop()\n"),
        ("плеер: у следующей записи новый проигрыватель — айфон её не заиграет", "woken=spare||wakePlayer()", "woken=wakePlayer()"),
        ("плеер: кружок после голосового молчит", "   if(!spare&&m.file.voice)wake()\n", ""),
        ("плеер: кружок будят и с музыкой", "   if(!spare&&m.file.voice)wake()\n", "   if(!spare)wake()\n"),
        ("плеер: кружок будят, когда нажатия уже нет", "   if(!spare&&m.file.voice)wake()\n", "   if(m.file.voice)wake()\n"),
        ("плеер: музыка — «прослушано»", "   let isFresh=!music\n", "   let isFresh=true\n"),
        ("плеер: о каждом продолжении — снова «прослушано»", "if(isFresh){isFresh=false;began(active)}", "if(isFresh){began(active)}"),
        ("плеер: кружок, вставший в конце, плеер не закрывает", "     on('pause',atEnd)\n", ""),
        ("плеер: доигравшее голосовое плеер не закрывает", "   on('ended',complete)\n", ""),
        # альбом
        ("альбом: уходит одно фото", "item.files.length>1?{files:item.files.map(f=>f.remote.id)}:", "false?{}:"),
        ("альбом: после сбоя всё грузится заново", "       for(const f of item.again?[]:item.files||[])if(!f.remote&&live()){\n", "       for(const f of item.again?[]:item.files||[])if(live()){\n"),
        ("альбом: после отказа — те же снимки", "{for(const f of item.files)f.remote=null;item.nonce=uid()}", "{item.nonce=uid()}"),
        ("альбом: после отказа — под прежним именем", "{for(const f of item.files)f.remote=null;item.nonce=uid()}", "{for(const f of item.files)f.remote=null}"),
        ("альбом: больше десяти", "   if(files.length>10)return announce('В альбом можно добавить до 10 фото')\n", ""),
        ("альбом: видео среди фото", "   if(files.some(f=>!f.type.startsWith('image/')))return announce('В альбом можно добавить только фотографии. Видео отправьте отдельно.')\n", ""),
        ("альбом: тяжёлое фото", "   if(files.some(f=>!f.size||f.size>maxSize(f)*1024*1024))return announce('Проверьте размер каждого фото. Максимум 60 МБ.')\n", ""),
        ("альбом: из одного фото", "   if(files.length===1)return choose(files[0])\n", ""),
        ("альбом: убрали лишнее, а одно фото — всё ещё альбом", "   if(list.length===1)fileDraft={...list[0],voice:false,duration:0,round:false}\n   else fileDraft.file", "   fileDraft.file"),
        ("фото чата: листается и удалённое", "messages(room()).filter(m=>!m.deleted&&type(m.file)==='image')", "messages(room()).filter(m=>type(m.file)==='image')"),
        ("фото чата: открылось не то", "index=items.findIndex(item=>item.id===mid),stage=", "index=0,stage="),
        ("фото чата: чужое предлагает удалить у всех", "erase:[...(m.author===me?[['eraseAll','Удалить у всех']]:[]),", "erase:[['eraseAll','Удалить у всех'],"),
        ("фото чата: пишут голосовое, а «Ответить» есть", "reply:!sending&&!rec?.active(),forward:!m.folder", "reply:true,forward:!m.folder"),
        ("фото чата: «Переслать» закрывает фото, не спросив кому", "       if(name==='forward')return openRelay(loadHaul(ids))\n       gallery.dismiss({isAway:true})\n", "       gallery.dismiss({isAway:true})\n       if(name==='forward')return openRelay(loadHaul(ids))\n"),
        ("фото чата: удалили — летит обратно в пузырь", "       gallery.dismiss({isAway:true})\n       if(name==='find')", "       gallery.dismiss({})\n       if(name==='find')"),
        ("фото чата: закрыли, а чат не прочитан", "leave(){if(modal==='photos'){modal='';readLast()}}", "leave(){if(modal==='photos')modal=''}"),
        ("фото чата: закрыли, а чат заперт", "close(stage){stage.remove();if(modal==='photos')modal=''}", "close(stage){stage.remove()}"),
        ("фото чата: лист над фото ушёл — клавиши мимо", "modal='photos';stage.inert=false;$('.pvViewer',stage).focus({preventScroll:true})", "modal='photos';stage.inert=false"),
        ("пересылка: из фото — чат открылся под ним", "   gallery.dismiss({isAway:true})\n   const isMoved", "   const isMoved"),
        ("карточка: прислали фото, а листаются прежние", "   if(photos.active())photos.sync(pictures())\n", ""),
        ("карточка: «назад» с фото — сразу из просмотра без полёта", "else if(photos.active())photos.back();else return closePreview()", "else return closePreview()"),
        ("карточка: снимки задом наперёд", "groups.media.filter(m=>type(m.file)==='image').reverse().map(m=>({", "groups.media.filter(m=>type(m.file)==='image').map(m=>({"),
        ("альбом: в ленте фото по одному", "     if(key&&prev?.album===key&&prev.author===m.author&&prev.photos?.length<10){\n", "     if(false){\n"),
        ("альбом: фото двоих — одной плиткой", "&&prev.author===m.author&&prev.photos", "&&prev.photos"),
        ("альбом: плитка больше десяти", "prev.photos?.length<10){\n", "prev.photos){\n"),
        ("альбом: плитка теряет фото", "[3,3],[2,2,3],[2,3,3]", "[3,3],[2,2,2],[2,3,3]"),
        # меню скрепки
        ("скрепка: нет пункта", ",['audioFile','Music','Аудио']]\n", "]\n"),
        ("скрепка: «Аудио» и «Файл» переставлены", "['docs','FileText','Файл'],['audioFile','Music','Аудио']]", "['audioFile','Music','Аудио'],['docs','FileText','Файл']]"),
        ("скрепка: фото — по одному", "     input.multiple=a==='photos'\n", "     input.multiple=false\n"),
        ("скрепка: вместо камеры — выбор файла", "$(a==='camera'?'.camera':'.upload')", "$('.upload')"),
        ("скрепка: что выбирают, не сказано", "     host.onPick?.(a)\n     input.click()\n", "     input.click()\n"),
        ("скрепка: что выбирают, сказано после", "     host.onPick?.(a)\n     input.click()\n", "     input.click()\n     host.onPick?.(a)\n"),
        ("скрепка: «Аудио» предлагает всё подряд", "audioFile:'audio/*'})[a]", "audioFile:'*/*'})[a]"),
        ("скрепка: открывается поверх записи", "   if(modal||editing||rec?.active())return\n   const plus", "   if(modal||editing)return\n   const plus"),
        ("скрепка: открывается второй раз", "   if(modal||editing||rec?.active())return\n   const plus", "   if(editing||rec?.active())return\n   const plus"),
        ("скрепка: ручку потянули, а меню на месте", "     if(e.type==='pointerup'&&(dy>52||dy>16&&dy>dt*.5))return closeAttach()\n", ""),
        ("скрепка: меню закрывается от касания ручки", "(dy>52||dy>16&&dy>dt*.5))return closeAttach()", "dy>12)return closeAttach()"),
        # удаление у всех и рассыпание
        ("отмена: после «у всех» её нет", "const offer=offerBack(ERASED,erasedText(ids.length),()=>gone.then(()=>bringBack(rid,ids),()=>{}).finally(letFiles),letFiles)\n", "const offer=null\n"),
        ("отмена: нажали, а у всех так и стёрто", "await act('undelete',{room:rid,ids})", "0"),
        ("отмена: вернулось не в тот чат", "await act('undelete',{room:rid,ids})", "await act('undelete',{room:id,ids})"),
        ("отмена: вернувшееся просто появляется", "   for(const key of keys)withheld.add(key)      // пока сервер", "   // пока сервер"),
        ("отмена: вернувшийся снимок качается заново", "   for(const key of files)heldFiles.add(key)\n", ""),
        ("отмена: снимки удалённого так и лежат в памяти", "bringBack(rid,ids),()=>{}).finally(letFiles),letFiles)", "bringBack(rid,ids),()=>{}),letFiles)"),
        ("отмена: чат был занят — удаление пропало", "const gone=whenFree().then(()=>act(", "const gone=Promise.resolve().then(()=>act("),
        ("отмена: плашки копятся", "   flushUndo()\n   const note=document.createElement('div')\n", "   const note=document.createElement('div')\n"),
        ("отмена: с открытого фото её не видно", "$(gallery.active()?'.pvStage':'.roomAir').append(note)", "$('.roomAir').append(note)"),
        ("отмена: сервер отказал, а плашка висит", "     if(!isGone&&undo===offer)dropUndo()\n", ""),
        ("отмена: вернуть нельзя — и молча", "   catch(e){if(!destroyed)fail(e)}\n   finally{for(const key of keys)withheld", "   catch(e){}\n   finally{for(const key of keys)withheld"),
        ("отмена: вернулось, а пыль сыплется поверх", "   if(rows().some(row=>row.dataset.mid&&!was.has(key(row))))dissolve.melt()\n", ""),
        ("удаление: из альбома уходит одно фото", "ids=isBulk?[...marked]:albumIds(mid)\n", "ids=isBulk?[...marked]:[mid]\n"),
        ("удаление: чужое предлагает удалить у всех", "   if(ids.every(key=>msg(key).author===me))rows.unshift(['eraseAll','Удалить у всех'])\n", "   rows.unshift(['eraseAll','Удалить у всех'])\n"),
        ("удаление: чат сменился, а удаляет", "const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted&&(isMine||msg(key).author===me))\n", "const isSame=plan&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted&&(isMine||msg(key).author===me))\n"),
        ("удаление: сообщения уже нет, а удаляет", "const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted&&(isMine||msg(key).author===me))\n", "const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&(isMine||msg(key).author===me))\n"),
        ("удаление: чужое уходит у всех", "const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted&&(isMine||msg(key).author===me))\n", "const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted)\n"),
        ("удаление: удалённое снова спрашивает, удалять ли", "   if(!ids.length||ids.some(key=>!msg(key)||msg(key).deleted))return\n   const rows=", "   if(!ids.length)return\n   const rows="),
        ("удаление: из меню — ещё и корзина", "   isBulk?openErase(html):swapRows(html)\n", "   openErase(html)\n"),
        ("удаление: меню уходит так, будто передумали", "   if(it&&isSame)menuExit='erase'\n", ""),
        ("удаление: поднятое в меню возвращается в ленту и рассыпается уже там", "   const held=it?.scene.isConnected?farewell(it):undefined\n", "   const held=undefined\n"),
        ("удаление: у себя — с чатом прямо сейчас, без «Отмены»", "   isMine?eraseMine(plan.ids,held):await erase(plan.ids,held)\n", "   await erase(plan.ids,held)\n"),
        ("удаление: своё исчезает, только когда ответит сервер", "   for(const mid of ids)localRemovals.add(mid)\n", ""),
        ("удаление: сервер отказал, а сообщения нет", "     for(const mid of ids)localRemovals.delete(mid)\n", ""),
        ("удаление: сервер отказал, а лента об этом не знает", "     if(!destroyed)letBack()\n", ""),
        ("удаление: исчезает без следа", "   clearPick();paint();dissolve.play(dust)\n", "   clearPick();paint()\n"),
        ("удаление: удалили выбранное, а режим остался", "   clearPick();paint();dissolve.play(dust)\n", "   paint();dissolve.play(dust)\n"),
        ("удаление: вернувшиеся сообщения просто появляются", "if(bottom>0&&top<tall)motion(row,CLEAR,200,{easing:'linear'})", ""),
        ("удаление: соседи перед вернувшимся расступаются рывком", "     else if(Math.abs(from-top)>.5&&Math.min(from,top)<tall", "     else if(false&&Math.min(from,top)<tall"),
        ("удаление: у себя — только когда ответит сервер", "   for(const key of keys)withheld.add(key)\n", ""),
        ("удаление: у себя — рассыпается дважды", "   clearPick();paint();refreshList();dissolve.play(dust)\n", "   clearPick();paint();refreshList();dissolve.play(dust);dissolve.play(dust)\n"),
        ("удаление: у себя, сервер отказал — сообщение пропало", "}catch(e){back();if(!destroyed)fail(e)}", "}catch(e){if(!destroyed)fail(e)}"),
        ("удаление: у себя, сервер отказал — и молча", "}catch(e){back();if(!destroyed)fail(e)}", "}catch(e){back()}"),
        ("удаление: «5 сообщения удалены»", "new Intl.PluralRules('ru').select(n)]||'сообщений удалено')", "n===1?'one':'few']||'сообщений удалено')"),
        ("отмена: первое удаление забыто, как только удалили второе", "   flushUndo()\n   const note=", "   dropUndo()\n   const note="),
        ("отмена: через пять секунд сервер так и не узнал", "timer:setTimeout(flushUndo,5000)", "timer:setTimeout(dropUndo,5000)"),
        ("отмена: вернул, а сервер всё равно удалил", " const undoBack=()=>dropUndo()?.back()", " const undoBack=()=>undo?.back()"),
        ("отмена: нажал — и ничего не вернулось", " const undoBack=()=>dropUndo()?.back()", " const undoBack=()=>dropUndo()"),
        ("отмена: плашка без кнопки", "+(back?btn('undoBack','Отмена','Отмена'):'')\n", "+''\n"),
        ("в фоне: голосовое обрывается", "rec.rest();profile.pause();restTrack()}})\n", "rec.rest();profile.pause();playback?.current()?.media.pause()}})\n"),
        ("в фоне: кружок играет, хоть его и не видно", "   if(media?.matches('video'))media.pause()\n", ""),
        ("в фоне: следующее голосовое не заводится", "if(document.hidden&&type(m?.file||playback.current()?.file)==='video')return false", "if(document.hidden)return false"),
        ("в фоне: заводится и ролик", "     if(document.hidden&&type(m?.file||playback.current()?.file)==='video')return false\n", ""),
        ("в фоне: продолжить можно и ролик", "type(m?.file||playback.current()?.file)==='video'", "type(m?.file)==='video'"),
        ("отмена: свернули приложение — удаление забыто", "else {flushUndo();if(rec?.active())rec.rest();", "else {if(rec?.active())rec.rest();"),
        ("отмена: закрыли раздел — удаление забыто", "   endPreview();flushUndo()\n", "   endPreview()\n"),
        ("отмена: открыли другой чат, а «Отмена» висит над ним", " function watchPins(feed){\n   flushUndo()\n", " function watchPins(feed){\n"),
        ("запись: свернули приложение — микрофон слушает дальше", "if(rec?.active())rec.rest();profile.pause()", "profile.pause()"),
        ("запись: свернули приложение — записанное пропало", "if(rec?.active())rec.rest();profile.pause()", "if(rec?.active())rec.cancel();profile.pause()"),
        ("рассыпание: своё не отличает от чужого", "m=>m.deleted&&!localRemovals.has(m.id)", "m=>m.deleted"),
        ("рассыпание: удалил другой — молча пропало", "        if(ids.length)remote=dissolve.capture($('.feed'),ids)\n", ""),
        ("рассыпание: под открытым листом", "recent?.id===id&&!modal&&!leaving&&!profile", "recent?.id===id&&!leaving&&!profile"),
        ("рассыпание: на другой вкладке", "&&!reduced()&&hub.page()==='chats'){\n      const removed", "&&!reduced()){\n      const removed"),
        # рассыпание: пыль и снимок
        ("рассыпание: строка без прежнего места не едет", "x[1]===null?x[1]=near:near=x[1]", "x[1]===null?x[1]=0:near=x[1]"),
        ("рассыпание: верхние строки не едут", " let near=list.find(x=>x[1]!==null)?.[1]??0\n", " let near=0\n"),
        ("рассыпание: дата стоит, где стояла", "  const was=tops.get(row.dataset.mid||row.textContent)\n", "  const was=tops.get(row.dataset.mid)\n"),
        ("рассыпание: снимок без запаса — края обрезаны", "-8,width=Math.ceil(edge('max','right')+x-frame.left)+8-left\n", ",width=Math.ceil(edge('max','right')+x-frame.left)-left\n"),
        ("рассыпание: снимок в точках страницы, а не экрана", " const sharp=()=>Math.min(3,Math.max(1,Math.round(devicePixelRatio||1)))\n", " const sharp=()=>1\n"),
        ("рассыпание: пыль раньше, чем снимок на сцене", "   if(run.lead!==undefined)go([run],run.lead)\n", ""),
        ("рассыпание: сцена молчит, а снимки так и стоят", "   if(!run.isShown)run.timer||=setTimeout(()=>{if(!run.isShown)fade(run)},700)", "   if(false)run.timer||=setTimeout(()=>{if(!run.isShown)fade(run)},700)"),
        ("рассыпание: снимок остаётся под пылью", "  run.isShown=true;clearTimeout(run.timer);run.sheet.remove()\n", "  run.isShown=true;clearTimeout(run.timer)\n"),
        ("рассыпание: слой остаётся поверх чата", "  if(!runs.size){layer?.remove();layer=null}\n", ""),
        ("рассыпание: слой снят, а вторая ещё сыплется", "  if(!runs.size){layer?.remove();layer=null}\n", "  layer?.remove();layer=null\n"),
        ("рассыпание: видеокарты нет — снимки так и стоят", "  if(stage.isBlind)for(const run of list)fade(run)\n  else if", "  if"),
        ("рассыпание: поток сломался — снимки так и стоят", "worker.onerror=e=>{e.preventDefault();hear({none:true})}\n", "worker.onerror=e=>{e.preventDefault()}\n"),
        ("рассыпание: гаснут рывком", "{duration:250,easing:'ease-out',fill:'both'}).finished.then(over,over)\n", "{duration:0,easing:'ease-out',fill:'both'}).finished.then(over,over)\n"),
        ("рассыпание: движений не просили, а сыплется", "  if(!feed?.isConnected||signal.aborted||reduced()||document.hidden)return void held?.clear()\n", "  if(!feed?.isConnected||signal.aborted||document.hidden)return void held?.clear()\n"),
        ("рассыпание: страницы не видно, а сыплется", "  if(!feed?.isConnected||signal.aborted||reduced()||document.hidden)return void held?.clear()\n", "  if(!feed?.isConnected||signal.aborted||reduced())return void held?.clear()\n"),
        ("рассыпание: не сыплется, а поднятое так и висит", "  if(!feed?.isConnected||signal.aborted||reduced()||document.hidden)return void held?.clear()\n", "  if(!feed?.isConnected||signal.aborted||reduced()||document.hidden)return\n"),
        ("рассыпание: свернули посреди дела — слой остался", "()=>document.hidden?stop():soon(),{signal})", "()=>document.hidden||soon(),{signal})"),
        ("рассыпание: вернулись в приложение — первое удаление без пыли", "()=>document.hidden?stop():soon(),{signal})", "()=>{if(document.hidden)stop()},{signal})"),
        ("рассыпание: первое удаление — без пыли", "if(!stage)wait=setTimeout(()=>{if(!document.hidden)warm()},1200)", ""),
        ("рассыпание: сцена собирается под свёрнутым приложением", "{if(!document.hidden)warm()},1200)", "{warm()},1200)"),
        ("рассыпание: сообщение вернули, а пыль сыплется дальше", " function melt(){\n  const it=layer\n", " function melt(){\n  const it=null\n"),
        ("рассыпание: забрали видеокарту — пыли больше нет", "stop();it.end();stage=null;soon()}", "stop();it.end()}"),
        ("рассыпание: сыплется и сообщение во много экранов", "  if(width>0&&height>0&&all[0].height<=DUST.far)return", "  if(width>0&&height>0)return"),
        ("рассыпание: сыплется и то, чего на экране нет", "  const item=(isSeen||isHeld)&&shoot(", "  const item=shoot("),
        ("рассыпание: соседи прыгают", "   if(Math.abs(by)>.5&&Math.min(top,top+by)<frame.bottom&&", "   if(false&&Math.min(top,top+by)<frame.bottom&&"),
        ("снимок сообщения: и то, что спрятано", "  if(s.display==='none'||s.visibility==='hidden'||+s.opacity===0)return\n  const own=turnOf(s)\n", "  const own=turnOf(s)\n"),
        ("снимок сообщения: без хвостика", "   extra(g,el,'::after',at,s,turn)\n", ""),
        ("снимок сообщения: фото растянуто", "  if(fit!=='cover'&&fit!=='contain')return g.drawImage(el,-w/2,-h/2,w,h)\n", "  return g.drawImage(el,-w/2,-h/2,w,h)\n"),
        ("снимок сообщения: текст одной строкой", "   if(isIn(text.length))return draw(from,text.length)\n", "   return draw(from,text.length)\n"),
        ("снимок сообщения: на месте недоехавшего фото — мусор", "  if(!iw||!ih||el.tagName==='IMG'&&!el.complete||el.tagName==='VIDEO'&&el.readyState<2)return\n", ""),
        # выбрать сообщения
        ("выбор: больше двадцати", "   else if(marked.size+ids.length<=PICK.most)ids.forEach(k=>marked.add(k))\n", "   else if(true)ids.forEach(k=>marked.add(k))\n"),
        ("выбор: альбом отмечается по одному фото", "   const ids=albumIds(mid)\n   if(marked.has(mid))", "   const ids=[mid]\n   if(marked.has(mid))"),
        ("выбор: с альбома снимается одно фото", "   if(marked.has(mid))ids.forEach(k=>marked.delete(k))\n", "   if(marked.has(mid))marked.delete(mid)\n"),
        ("выбор: снял последнее — режим закрылся", "   haptic();picking?renderPick():startPick()\n", "   haptic();if(!marked.size)return clearPick()\n   picking?renderPick():startPick()\n"),
        ("выбор: удалённое другим остаётся выбранным", "   for(const k of marked)if(!msg(k)||msg(k).deleted)marked.delete(k)\n", ""),
        ("выбор: удалять нечего, а корзина горит", "   $('[data-action=eraseMany]',tray).disabled=!n\n", ""),
        ("выбор: карточку папки можно переслать", "key.disabled=!n||isFixed\n", "key.disabled=!n\n"),
        ("выбор: ушёл из чата, а режим остался", " function dropPick(){marked.clear();picking=false;settlePick()}\n", " function dropPick(){marked.clear();settlePick()}\n"),
        ("выбор: ушёл из чата, а выбор остался", " function dropPick(){marked.clear();picking=false;settlePick()}\n", " function dropPick(){picking=false;settlePick()}\n"),
        ("выбор: ушёл из чата, а кнопки режима на месте", " function dropPick(){marked.clear();picking=false;settlePick()}\n", " function dropPick(){marked.clear();picking=false}\n"),
        ("выбор: палец повёл назад, а отмеченное осталось", "       const next=new Set(base)\n", "       const next=new Set(preview)\n"),
        ("выбор: палец сорвался, а отметилось", "       if(!isCut&&!busy&&!sending&&!modal", "       if(!busy&&!sending&&!modal"),
        ("выбор: пальцем можно набрать больше двадцати", "           if(next.size+album.length>PICK.most){\n", "           if(false){\n"),
        ("выбор: о пределе говорит на каждой строке", "             if(!warned){haptic('error');announce('Можно выбрать до 20 сообщений')}\n", "             haptic('error');announce('Можно выбрать до 20 сообщений')\n"),
        ("выбор: пальцем отмечает и то, что снимали", "         if(!adding)album.forEach(k=>next.delete(k))\n", "         if(!adding)album.forEach(k=>next.add(k))\n"),
        ("выбор: стук на каждое движение пальца, даже если выбор тот же", "       if(next.size===preview.size&&[...next].every(k=>preview.has(k)))return\n", ""),
        ("корзина: меню выше кнопки, а не над ней", "const to={x:from.x+right*(W-from.w)/2,y:from.y+down*(H-from.h)/2,w:W,h:H}", "const to={x:from.x+right*(W-from.w)/2,y:from.y+down*H/2,w:W,h:H}"),
        ("корзина: меню стоит по середине кнопки", "const to={x:from.x+right*(W-from.w)/2,y:from.y+down*(H-from.h)/2,w:W,h:H}", "const to={x:from.x,y:from.y+down*(H-from.h)/2,w:W,h:H}"),
        ("корзина: меню у правого края растёт за экран", "const right=from.x<base.width/2?1:-1,", "const right=1,"),
        ("корзина: меню у верхнего края растёт за экран", ",down=from.y<base.height/2?1:-1 ", ",down=-1 "),
        ("корзина: меню у фото выбирает дважды", "     if(!it.isOpen)return\n     it.isOpen=false;it.isDone=!!act\n", "     it.isOpen=false;it.isDone=!!act\n"),
        ("корзина: меню у фото не закрыть мимо", "     if(row||!e.target.closest('.pkPlate'))it.shut(row?.dataset.row)\n", "     if(row)it.shut(row.dataset.row)\n"),
        ("корзина: меню уходит мимо кнопки", "name,from[name]+(is[name]-from[name])*ways[name][i]]))", "name,(is[name]-from[name])*ways[name][i]]))"),
        ("корзина: кнопка так и осталась спрятанной", "scene.finish=()=>{scene.remove();key.style.visibility=''}\n", "scene.finish=()=>{scene.remove()}\n"),
        ("поделиться: уходит и карточка папки", "   if(!items.length||items.some(m=>m.folder))return\n   const files=", "   if(!items.length)return\n   const files="),
        ("поделиться: режим остался", "   haptic('light');clearPick()\n   for(const f of files){", "   haptic('light')\n   for(const f of files){"),
        ("поделиться: файлы ехали долго — и ничего", "   if(await go()==='again')ask(", "   if(await go()==='нет')ask("),
        ("поделиться: поделились, а файлы держим", "   else readyShare=null\n", ""),
        ("история: очистил — и набранное пропало", "   if(!$('.entry').value||editing)$('.entry').value=draft\n", ""),
        # переслать
        ("пересылка: порядок — в каком отмечали", "   const list=ids.slice().sort((a,b)=>a-b).map(msg),n=list.length\n", "   const list=ids.slice().map(msg),n=list.length\n"),
        ("пересылка: уходит и карточка папки", "   if(!n||list.some(m=>!m||m.deleted||m.folder))return null\n", "   if(!n||list.some(m=>!m||m.deleted))return null\n"),
        ("пересылка: пересланное ещё раз — от того, кто переслал", "from:m.forwarded?m.from:m.author}))", "from:m.author}))"),
        ("пересылка: отменил, а плашка осталась", " function dropHaul(){haul=null;closeOverlay();", " function dropHaul(){closeOverlay();"),
        ("пересылка: сменил получателя, а в прежнем чате плашка осталась", "   if(isMoved)haul=null\n", ""),
        ("пересылка: набранное в том чате стёрто", "   storage.set(rid,{text:draft?.text||'',reply:draft?.reply||null,haul:it.load})\n", "   storage.set(rid,{text:'',reply:null,haul:it.load})\n"),
        ("пересылка: в тот же чат — режим остался", "{haul=it.load;nonce='';closeOverlay();dropPick();renderRef()", "{haul=it.load;nonce='';closeOverlay();renderRef()"),
        ("пересылка: больше десяти чатов", "   else if(chosen.size<RELAY.most)chosen.set(", "   else if(true)chosen.set("),
        ("пересылка: пересланное раньше написанного", "     if(words)jot(r,words)\n     ship(r,it.load)\n", "     ship(r,it.load)\n     if(words)jot(r,words)\n"),
        ("пересылка: нового чата ещё нет, а пишем в него", "   await refresh(true)\n   return rid\n", "   return rid\n"),
        ("пересылка: отправил, а плашка осталась", "   if(load){ship(r,load);haul=null}\n", "   if(load)ship(r,load)\n"),
        ("пересылка: у каждого из письма свои время и галочка", "   more:i<t.looks.length-1,...", "   more:false,..."),
        ("пересылка: альбом рассыпался", "...(look.album?{album:'n'+t.key+look.album}:{})}))", "}))"),
        ("пересылка: копии с сервера — рядом с нашими", "&&!(m.forwarded&&m.author===me&&m.id>since&&!claimed.has(m.id)))\n", ")\n"),
        ("пересылка: доехало — появляется заново", "       landed.set('m'+m.id,'mn'+item.key+(i?'_'+i:''))\n", ""),
        ("пересылка: доехало — фото грузится заново", "       if(f?.local&&m.file&&!blobUrls.has(m.file.id)){blobUrls.set(m.file.id,f.local);f.local=''}\n", ""),
        ("пересылка: доехало — кадр пропал", "       if(still&&m.file)keepStill(m.file.id,still,still.width,still.height)", "       if(false&&m.file)keepStill(m.file.id,still,still.width,still.height)"),
        ("пересылка: первая из копий — и письмо доехало", "most=looks?.length||ids?.length||1\n", "most=ids?.length||1\n"),
        ("пересылка: обычное сообщение принято за копию", "const same=m=>looks?m.forwarded:copy", "const same=m=>looks?true:copy"),
        # голосовое в ленте
        ("точка: и у обычного сообщения", "const isUnheard=m=>!!(m.file?.voice||m.file?.round)&&", "const isUnheard=m=>"),
        ("точка: у своего в очереди её нет, доехало — появилась", "(m.letter?!!m.letter.look:!!m.unheard&&", "(m.letter?false:!!m.unheard&&"),
        ("точка: включил, а она горит, пока не ответит сервер", "!!m.unheard&&!heard.has(m.id+' '+id))\n", "!!m.unheard)\n"),
        ("точка: своё послушал — и погасло у всех", "   if(!m?.unheard||m.author===me||heard.has(key))return\n", "   if(!m?.unheard||heard.has(key))return\n"),
        ("точка: серверу — на каждое включение", "   if(!m?.unheard||m.author===me||heard.has(key))return\n", "   if(!m?.unheard||m.author===me)return\n"),
        ("точка: погасла, но в ленте этого не видно", "   heard.add(key)\n   if(rid===id)paint()\n", "   heard.add(key)\n"),
        ("точка: связи не было — серверу так и не сказано", "     catch(error){if(error.status||!wait)return}", "     catch(error){return}"),
        ("точка: сервер отказал, а мы повторяем", "     catch(error){if(error.status||!wait)return}", "     catch(error){if(!wait)return}"),
        ("дальше: играет удалённое", "messages(r).find(m=>m.id>mid&&!m.deleted&&(", "messages(r).find(m=>m.id>mid&&("),
        ("дальше: после музыки — голосовое", "m=r&&(file.voice||file.round)&&messages(r).find(", "m=r&&messages(r).find("),
        ("дальше: кружок играет без кружка", "   m.file.round?playRound(rid,m,true):playback.audio(rid,m)\n", "   playback.audio(rid,m)\n"),
        ("голосовое: длинная запись шире чата", "((Math.max(2,Math.min(30,f.duration||0))-2)/28)", "((Math.max(2,f.duration||0)-2)/28)"),
        ("голосовое: короче двух секунд — уже самого узкого", "((Math.max(2,Math.min(30,f.duration||0))-2)/28)", "((Math.min(30,f.duration||0)-2)/28)"),
        ("голосовое: своё в очереди можно нажать", "'<div class=\"rail\"'+(m.letter?'':' data-action=\"play:'+m.id+'\"')+", "'<div class=\"rail\"'+(' data-action=\"play:'+m.id+'\"')+"),
        ("голосовое: в столбике последний замер, а не самый громкий", "out[at]=Math.max(out[at],h)", "out[at]=h"),
        ("голосовое: доехало — волна перерисовалась", "   const bars=ownWaves.get(file.id)||file.waveform\n", "   const bars=file.waveform\n"),
        ("голосовое: рисует сколько ни пришли", "bars.length>0&&bars.length<=200&&", "bars.length>0&&"),
        ("голосовое: знак поворачивается на каждый звук", "   if(!face||(key.dataset.key||'play')===now)return\n", "   if(!face)return\n"),
        ("голосовое: знак поворачивается и на строке, которую только что поставили", "   if(isCalm||document.hidden)return\n   const {ms,frames}=", "   if(document.hidden)return\n   const {ms,frames}="),
        ("голосовое: волна дёргается на каждый отсчёт", "Math.abs(move.currentTime-now)>60)", "Math.abs(move.currentTime-now)>0)"),
        ("голосовое: быстрее играет только звук, не волна", "   if(move.playbackRate!==pace)move.playbackRate=pace\n", ""),
        # кружок в ленте
        ("кружок: ушёл с экрана, а в углу пусто", "   isOrb&&it.isSeen&&!it.isAway?leaveMini(it):showMini(it)\n", "   isOrb&&!it.isAway?leaveMini(it):showMini(it)\n"),
        ("кружок: чат накрыли, а в углу пусто", "   isOrb&&it.isSeen&&!it.isAway?leaveMini(it):showMini(it)\n", "   isOrb&&it.isSeen?leaveMini(it):showMini(it)\n"),
        ("кружок: раскрыли расшифровку, а в углу пусто", "   isOrb&&it.isSeen&&!it.isAway?leaveMini(it):showMini(it)\n", "   it.isSeen&&!it.isAway?leaveMini(it):showMini(it)\n"),
        ("кружок: страницы не видно, а маленький влетает", "   if(it.small||document.hidden)return\n", "   if(it.small)return\n"),
        ("кружок: брошенный садится в ближний угол", "   if(Math.hypot(vx,vy)>=500){\n", "   if(false){\n"),
        ("кружок: отпустили — летит, как брошенный", "   if(Math.hypot(vx,vy)>=500){\n", "   if(true){\n"),
        ("кружок: слева снизу вверх не закинуть", "   'left bottom':[[60,150,'left top'],", "   'left bottom':[[160,170,'left top'],"),
        ("кружок: выбросили за край, а он играет", "at.top-home.top);stopTrack();return}\n", "at.top-home.top);return}\n"),
        ("кружок: в другой раз снова в прежнем углу", "   Object.assign(corner,{x:(to||side).split(' ')[0],y:(to||level).split(' ').at(-1)})\n", ""),
        ("кружок: палец дрогнул — и это уже не нажатие", "hand.from[0],e.clientY-hand.from[1])>6\n", "hand.from[0],e.clientY-hand.from[1])>0\n"),
        ("кружок: нажали на маленький — ничего", "     else{el.style.translate='';turnRound()}\n", "     else el.style.translate=''\n"),
        ("кружок: мотается и в режиме «Выбрать»", "     if(!e.isPrimary||e.button>0||picking||!live||noteOf(live)", "     if(!e.isPrimary||e.button>0||!live||noteOf(live)"),
        ("кружок: мотается и на ходу — палец не листает ленту", ".orb.isLive.isPaused .roundDial{pointer-events:auto", ".orb.isLive .roundDial{pointer-events:auto"),
        ("кружок: доиграл — а его будто остановили", "const isOff=isStill&&(!isLast||it.isHalted),", "const isOff=isStill,"),
        ("кружок: остановили за миг до конца — стоит без знака", "else if(isLast&&!it.isHalted)it.doubt=setTimeout(", "else if(false)it.doubt=setTimeout("),
        ("кружок: пошёл дальше, а у конца опять мигает знак паузы", "if(!isStill)it.isHalted=false", "if(false)it.isHalted=false"),
        ("кружок: мотают, а посередине всё ещё треугольник", "it.go.to=isOff&&!it.held?1:0\n", "it.go.to=isOff?1:0\n"),
        ("кружок: коснулись — и уже мотает", "       if(Math.hypot(e.clientX-hand.x,e.clientY-hand.y)<6)return\n", ""),
        ("кружок: через начало — без отметки", "     if(Math.abs(by)>.5){live.blink=by<0?1:-1;haptic('light')}\n", ""),
        ("кружок: сорвалось, а он заиграл", "     if(e.type==='pointerup')turnRound();else syncRound()\n", "     turnRound()\n"),
        ("кружок: отпустили, а он стоит", "     if(e.type==='pointerup')turnRound();else syncRound()\n", "     syncRound()\n"),
        ("кружок: расшифровка растёт из углов не по порядку", "const cornersOf=look=>['TopLeft','TopRight','BottomRight','BottomLeft']", "const cornersOf=look=>['TopLeft','TopRight','BottomLeft','BottomRight']"),
        ("кружок: расшифровка растёт из квадрата", "cornersOf(look):Array(4).fill(width/2)", "cornersOf(look):Array(4).fill(0)"),
        ("кружок: закрыли, пока ехал, — а он заиграл", "   if(destroyed||!isWanted())return\n   if(!data)", "   if(destroyed)return\n   if(!data)"),
        ("кружок: браузер не даёт ему звука", "   if(!isNext)wakeFilm()\n", ""),
        ("кружок: будят и того, кто идёт сам", "   if(!isNext)wakeFilm()\n", "   wakeFilm()\n"),
        ("кружок: будят и в приложении", "   if(SLIDE)return\n   const el=filmOf()\n", "   const el=filmOf()\n"),
        ("кружок: тишина обрывает играющий", "   if(live||el.src)return\n", "   if(el.src)return\n"),
        ("кружок: будят каждым голосовым", "   if(live||el.src)return\n", "   if(live)return\n"),
        ("кружок: отказали раз — больше не будим", "el.play().catch(()=>{if(el.src===HUSH)el.removeAttribute('src')})", "el.play().catch(()=>{})"),
        ("кружок: не доехал — и молча", "   if(!data){stopTrack();announce('Не удалось воспроизвести видеосообщение');return}\n", "   if(!data){stopTrack();return}\n"),
        ("кружок: играет поверх записи", "   if(!file?.round||rec?.active()||host.isCallActive?.())return\n   const isWanted", "   if(!file?.round||host.isCallActive?.())return\n   const isWanted"),
        ("кружок: играет поверх звонка", "   if(!file?.round||rec?.active()||host.isCallActive?.())return\n   const isWanted", "   if(!file?.round||rec?.active())return\n   const isWanted"),
        # реакции, которые ставят сами, конец поля, знак записи
        ("реакции: вперёд выходит и поставленное раз", "filter(([,weight])=>weight>1.4)", "filter(([,weight])=>weight>.4)"),
        ("реакции: любимое полгода назад — впереди навсегда", "times*.5**((now-at)/12096e5)]", "times]"),
        ("реакции: своя из первых — дважды", "   return [...new Set([...loved.sort(([,a],[,b])=>b-a).map(([emoji])=>emoji),...FIRST_MOODS])].slice(0,16)\n", "   return [...loved.sort(([,a],[,b])=>b-a).map(([emoji])=>emoji),...FIRST_MOODS].slice(0,16)\n"),
        ("реакции: среди недавних — и те, что уже впереди", ".filter(([emoji])=>!top.includes(emoji)).sort(", ".sort("),
        ("реакции: среди недавних новое — последним", "!top.includes(emoji)).sort(([,a],[,b])=>b[1]-a[1])", "!top.includes(emoji)).sort(([,a],[,b])=>a[1]-b[1])"),
        ("реакции: память растёт без конца", "sort(([,a],[,b])=>b[1]-a[1]).slice(0,60)))\n", "sort(([,a],[,b])=>b[1]-a[1])))\n"),
        ("реакции: память испорчена — реакций нет", "const habits=()=>{try{return JSON.parse(localStorage.getItem(HABIT))||{}}catch{return {}}}\n", "const habits=()=>JSON.parse(localStorage.getItem(HABIT))||{}\n"),
        ("реакции: память закрыта — реакцию не поставить", "const keepHabits=all=>{try{localStorage.setItem(HABIT,JSON.stringify(all))}catch{}}\n", "const keepHabits=all=>localStorage.setItem(HABIT,JSON.stringify(all))\n"),
        ("поле: есть что отправить, а кнопка — запись", "   $('.mic').hidden=isFull;$('.send').hidden=!isFull\n", "   $('.mic').hidden=false;$('.send').hidden=true\n"),
        ("поле: в правке самолётик вместо галочки", "compose.classList.toggle('isEdit',isEdit)\n", "compose.classList.toggle('isEdit',false)\n"),
        ("поле: чат открыли — кнопки переезжают на глазах", "   compose.classList.add('isStill');void compose.offsetWidth;compose.classList.remove('isStill')\n", ""),
        ("поле: первый раз — каждый раз", "   if(!isNew)return\n   compose._set=true\n", "   compose._set=true\n"),
        ("поле: убранная плашка вылезает за край стекла", "   if(from!==to)gone._trim=gone.animate(", "   if(false)gone._trim=gone.animate("),
        ("поле: убранная плашка едет двумя ходами сразу", "   gone._trim?.cancel()\n", ""),
        ("поле: растёт на весь экран", "Math.max(1,Math.min(12,Math.floor((free-44)/line)))", "Math.max(1,Math.floor((free-44)/line))"),
        ("поле: выше свободного места", "Math.max(1,Math.min(12,Math.floor((free-44)/line)))", "12"),
        ("поле: места нет — и поля нет", "Math.max(1,Math.min(12,Math.floor((free-44)/line)))", "Math.min(12,Math.floor((free-44)/line))"),
        ("знак записи: у камеры торчит ножка", "  'M0 '+n(low)+'V'+n(12.05-1.05*p)\n", "  'M0 '+n(low)+'V'+n(12.05+1.05*p)\n"),
        ("знак записи: рамка камеры не смыкается", "left=13*(1-p**1.25)", "left=2+11*(1-p**1.25)"),
        ("знак записи: по дороге прыгает", "const isTop=past<0,isBent=past<3.6*Math.PI", "const isTop=past<4,isBent=past<3.6*Math.PI"),
        ("знак записи: чат открыли — переворачивается на глазах", "button.innerHTML=recSign(to);button.firstChild._p=to;return}\n", "button.innerHTML=recSign(1-to);button.firstChild._p=1-to;return turnSign(button,isVideo)}\n"),
        ("знак записи: передумали на полпути — прыгнул", "  draw(at===null?to:from+(to-from)*at)\n", "  draw(at===null?to:1-to+(2*to-1)*at)\n"),
        ("знак записи: движений не просили, а он перетекает", " if(from===undefined||recCalm())return draw(to)\n", " if(from===undefined)return draw(to)\n"),
        ("знак записи: под пальцем набухает снова и снова", " if(button.classList.contains('recArming')===isOn)return\n", ""),
        ("знак записи: отпустили — садится рывком", "  button.animate([{scale:now,easing:", "  button.animate([{scale:1.37,easing:"),
        # карточка человека
        ("карточка: кружки — среди видео", "groups[m.file.round?'voice':keyOf[type(m.file)]||'files']", "groups[keyOf[type(m.file)]||'files']"),
        ("карточка: кружок играет одним звуком", "playback[m.file.round?'orb':'audio'](rid,m,fraction)", "playback.audio(rid,m,fraction)"),
        ("карточка: у кружка имя файла вместо имени", "isVoice=f.voice||f.round,title=", "isVoice=f.voice,title="),
        ("карточка: у кружка нет места под кадр", "(f.round?' isFilm\" data-thumb=\"'+id:'')", "''"),
        ("карточка: на айфоне кадр пуст", "           node.currentTime=.01\n", ""),
        ("карточка: кружок без подписи роняет показ", "           if(time&&Number.isFinite(node.duration))time.textContent=", "           if(Number.isFinite(node.duration))time.textContent="),
        ("кружок из карточки: нажали ещё раз — сначала", "   if(live?.mid!==m.id||live.rid!==rid)return playRound(rid,m)\n", "   return playRound(rid,m)\n"),
        ("кружок из карточки: чужой чат с тем же номером", "   if(live?.mid!==m.id||live.rid!==rid)return playRound(rid,m)\n", "   if(live?.mid!==m.id)return playRound(rid,m)\n"),
        ("кружок из карточки: потянули — а он встал", "   if(part===undefined)turnRound()\n   else film.currentTime=part*filmLong()\n", "   turnRound()\n"),
        # полоска плеера, складывание поиска, список
        ("полоска: скорость «1x» вместо «Обычная»", "(n===1?'Обычная':n+'x')", "(n+'x')"),
        ("полоска: длинное название теряет хвост", " let cut=letters.length-Math.min(12,letters.length>>1)\n", " let cut=letters.length\n"),
        ("полоска: пробел на месте разреза", " while(letters[cut]===' ')cut++\n el.replaceChildren(", " el.replaceChildren("),
        ("полоска: то же название рисует заново", " if(el.dataset.name===name)return\n el.dataset.name=name\n", " el.dataset.name=name\n"),
        ("дорожки: чуть сдвинул — и уже другая", "goal>d.wide/2&&d.before?-1:goal<-d.wide/2&&d.after?1:0", "goal>0&&d.before?-1:goal<0&&d.after?1:0"),
        ("дорожки: броском не перелистнуть", "goal=d.at+pace*DECK.page\n", "goal=d.at\n"),
        ("дорожки: сорвалось — и перелистнул", "const step=e.type!=='pointerup'?0:goal>", "const step=goal>"),
        ("дорожки: за последней лист уезжает, как обычный", "   d.at=over<=0?x:", "   d.at=true?x:"),
        ("дорожки: рука дрогнула — уже листает", "     if(Math.abs(by)<DECK.slip)return\n", ""),
        ("дорожки: листнул — и перешёл к сообщению", " return {wasTurn:e=>isMoved&&!!e?.detail}\n", " return {wasTurn:e=>false}\n"),
        ("дорожки: схватили на ходу — выбранная пропала", "   ride?.land()\n", ""),
        ("дорожки: доехало, а скорость так и не вернулась", "     bar.classList.remove('turning')\n", ""),
        ("поиск: встал на полпути — так и стоит", "draw();clearTimeout(timer);timer=setTimeout(rest,120)\n", "draw()\n"),
        ("поиск: доезжает из-под пальца", "   if(isHeld||isOff()||y<=0||y>=FOLD.high)return\n", "   if(isOff()||y<=0||y>=FOLD.high)return\n"),
        ("поиск: доезжает не туда, куда ближе", "top:y<FOLD.high/2?0:FOLD.high", "top:0"),
        ("поиск: складывается, пока в нём ищут", "   const k=isOff()?0:Math.round(", "   const k=Math.round("),
        ("поиск: бросили — а он сел посреди разгона", "performance.now()-last.at>90||Math.abs(speed)<=FOLD.slow?rest():0}", "rest()}"),
        ("список: нажал на поиск, а список посреди чатов", "   roll.scrollTop=0;mark()\n", "   mark()\n"),
        ("список: закончил поиск, а слово осталось", "   if(!isOn){input.value='';input.blur()}\n", "   if(!isOn)input.blur()\n"),
        ("список: закончил поиск, а клавиатура осталась", "   if(!isOn){input.value='';input.blur()}\n", "   if(!isOn)input.value=''\n"),
        ("список: ищут, а вкладки на месте", " const tabs=()=>isSeeking?null:", " const tabs=()=>"),
        ("список: Escape не заканчивает поиск", "   e.preventDefault();e.stopPropagation();close()\n },{signal})\n", "   e.preventDefault();e.stopPropagation()\n },{signal})\n"),
        ("список: вкладка ещё раз — поиск так и открыт", " if(reel?.isSeeking)reel.close()\n else reel", " reel"),
        ("список: ушёл в чат — и будто закончил поиск сам", "drop:()=>seek(false,undefined,true)", "drop:()=>seek(false,clean,true)"),
        ("список: шапка чёрная и над закреплёнными", "const own=low?share((low-roll.scrollTop)/high)*full:0,", "const own=0,"),
        ("список: закреплённые ушли, а шапка их цвета", "const own=low?share((low-roll.scrollTop)/high)*full:0,", "const own=low?full:0,"),
        ("список: плеер отстаёт от строк", "   bar.append(lent.el);deck.classList.add('isLent')\n", "   bar.append(lent.el)\n"),
        ("список: встал, а плеер так и двойник", "   if(!isHeld)idle=setTimeout(home,160)\n", ""),
        ("список: под пальцем плеер меняется туда и обратно", "   if(!isHeld)idle=setTimeout(home,160)\n", "   idle=setTimeout(home,160)\n"),
        ("список: листнул папку — сложенный поиск раскрылся", " return isShut(now)===isShut(saved)?saved:isShut(now)?FOLD.high:0\n", " return saved\n"),
        # запись без ожидания
        ("очередь: записи не видно, пока не дойдёт до неё", "   paint();sendOrigin=null;refreshList()\n   far?travel(Infinity):bottom()\n   drainOutbox()\n", "   sendOrigin=null;refreshList()\n   far?travel(Infinity):bottom()\n   drainOutbox()\n"),
        ("очередь: две грузятся разом", "   if(dispatching)return\n   dispatching=true\n", "   dispatching=true\n"),
        ("очередь: уходит в чат, что на экране", "await service.act({op:'send',room:item.rid,nonce:item.nonce", "await service.act({op:'send',room:id,nonce:item.nonce"),
        ("очередь: ответ потерян", "since:room().since?.[me],nonce:uid(),reply,round,\n", "since:room().since?.[me],nonce:uid(),round,\n"),
        ("очередь: ответ остаётся в поле", "   reply=null;remember();renderRef();fit()\n   outbox", "   remember();renderRef();fit()\n   outbox"),
        ("очередь: загруженное грузится снова", "         if(!item.remote)item.remote=await service.upload(item.rid", "         item.remote=await service.upload(item.rid"),
        ("очередь: повтор — под новым именем", "op:'send',room:item.rid,nonce:item.nonce,", "op:'send',room:item.rid,nonce:uid(),"),
        ("очередь: сервер просит заново, а шлём то же", "         if(error.status===409){item.remote=null;item.nonce=uid()}\n", ""),
        ("очередь: «Повторить» ничего не делает", "     else{haptic('light');item.state='waiting';drainOutbox()}\n", "     else{haptic('light');item.state='waiting'}\n"),
        ("очередь: «Удалить» не удаляет", "       if(outbox.has(item.key))forgetRecording(item)\n", ""),
        ("очередь: удаляет посреди отправки", "item.remote||item.state==='discarding':item.state!=='error'))return\n", "item.remote||item.state==='discarding':false))return\n"),
        ("очередь: удаляет из другого чата", "     const item=outbox.get(+k)\n     if(!item||item.actor!==me||item.rid!==id||", "     const item=outbox.get(+k)\n     if(!item||item.actor!==me||"),
        ("очередь: чата нет, а черновик висит", "         if(error.status===403||error.status===404){forgetRecording(item);pendingSync=true;syncPending();continue}\n", ""),
        ("очередь: не отправлено, а сказано «отправлено»", "         item.state='error';haptic('error')\n", "         item.state='sent';haptic('error')\n"),
        ("очередь: сообщение пришло, а черновик остался", "     if(accepted){\n", "     if(false){\n"),
        ("очередь: черновик прежнего человека", "     if(item.actor!==state.me||!r||r.since?.[state.me]!==item.since){\n", "     if(!r){\n"),
        ("очередь: запись любого размера", "   if(file)if(!file.size||file.size>10*1024*1024)return announce('Запись должна быть до 10 МБ')\n", ""),
        ("запись приложения: уходит без файла", "state:file?'waiting':'making'", "state:'waiting'"),
        ("запись приложения: файл пришёл, а не ушёл", "   drainOutbox()\n }\n function uploaded(", "   }\n function uploaded("),
        ("запись приложения: не сохранилась — молчит", "return announce(isBig?'Запись должна быть до 10 МБ':'Не удалось сохранить запись')", "return"),
        ("запись приложения: не сохранилась — висит", "   if(!file||isBig){forgetRecording(item);showOutbox()", "   if(!file||isBig){showOutbox()"),
        ("запись приложения: опоздавший файл всё равно уходит", "   if(outbox.get(item.key)!==item||destroyed)return\n", "   if(destroyed)return\n"),
        ("запись приложения: волна другая", "bars.map(v=>Math.max(2,Math.round(16*v**.62)))", "bars.map(v=>Math.max(2,Math.round(16*v)))"),
        ("запись: одна камера, а кнопка мелькает", " flip.isFit=(penEyes??(matchMedia('(pointer:coarse)').matches?2:1))>1\n", ""),
        ("запись: одна камера, а кнопка осталась", "   flip.fit(penEyes>1,isAwake)\n", ""),
        ("запись: вспышка ушла и не вернулась", "key.isFit=yes;key.pop(yes&&isOn)", "key.isFit=yes;if(!yes)key.pop(false)"),
        ("запись: летит и при выключенном движении", "   sendOrigin=reduced()||document.hidden?null:", "   sendOrigin=document.hidden?null:"),
        ("крестик на кольце: загрузка идёт дальше", "       item.push?.stop?.()\n", ""),
        ("крестик на кольце: снимает и загруженную", "(a==='stopRecord'?item.remote||item.state", "(a==='stopRecord'?item.state"),
        ("кольцо стоит", "?.style.setProperty('--p',part.toFixed(3))}", "?.style.setProperty('--p','0')}"),
        ("волна своего голосового дёргается", "   if(item.look.waveform)ownWaves.set(item.remote.id,item.look.waveform)\n", ""),
        ("доехавшая запись встаёт новой строкой", "   landed.set('m'+mid,'mv'+item.key)\n", ""),
        ("кружок едет без кадра", "sketch||origin?.image?.toDataURL('image/jpeg',.8)", "sketch"),
        ("кружок доехал, а ролик грузится снова", "         blobUrls.set(item.remote.id,item.url)\n", ""),
        ("чем пишет кнопка: одно на все чаты", "get:()=>all().includes(id)", "get:()=>all().length>0"),
        ("чем пишет кнопка: не помнит", "     try{localStorage.setItem(place,", "     try{void(place,"),
        ("чем пишет кнопка: копит без счёта", "...(on?[id]:[])].slice(-200)", "...(on?[id]:[])]"),
        ("чем пишет кнопка: закрытая память роняет чат", "try{return JSON.parse(localStorage.getItem(place))||[]}catch{return []}", "return JSON.parse(localStorage.getItem(place))||[]"),
        ("строка в полёте: меняется на ходу", "     if(aloft.has(was)){stale=true;return was}\n", ""),
        ("строка в полёте: перемена забыта", "     if(aloft.has(was)){stale=true;return was}\n", "     if(aloft.has(was))return was\n"),
        ("приложению не сказано, что лента новая", "   host.rise?.meet(feed)\n", ""),
        ("кружок доехал, а круг собран заново", "     if(was&&old!==key&&keepRound(was,node)){was._key=key;was._html=html;return was}\n", ""),
        ("кружок доехал, а вокруг — прежнее", "   for(const el of [...box.children])if(el!==note)el.remove()\n", ""),
        ("кружок доехал посреди полёта — мелькнул", "   was.classList.toggle('roundLanding',flying)\n", ""),
        ("кружок: номер у круга прежний", "   for(const {name,value} of [...next.attributes])note.setAttribute(name,value)\n", ""),
        ("снимок не попадает на полку готовых", "   shelve(img,look)\n", ""),
        # папки
        ("папки: листаются и с краёв строки", "     if(d.chat&&(at<.26||at>.74))return false\n", ""),
        ("папки: не листаются и мимо строк", "     if(d.chat&&(at<.26||at>.74))return false\n", "     if(at<.26||at>.74)return false\n"),
        ("папки: с середины не листаются", "(at<.26||at>.74)", "(at>.26||at>.74)"),
        # чат по номеру
        ("чат по номеру: чата нет — экран остаётся как был", "   else{showRoom(null);if(archived)folder(false);hub.showTab('chats')}\n", ""),
        ("чат по номеру: чата нет — остаёмся в архиве", "   else{showRoom(null);if(archived)folder(false);hub.showTab('chats')}\n", "   else{showRoom(null);hub.showTab('chats')}\n"),
        ("чат по номеру: нового чата не ищем", "   for(let n=0;n<5&&!find()&&!destroyed;n++){\n", "   for(let n=0;false;n++){\n"),
        ("чат по номеру: обогнали — чата будто нет", "     if(sequence<=mine)break\n", "     break\n"),
        ("чат по номеру: чата нет — спрашиваем пять раз", "     if(sequence<=mine)break\n", ""),
        ("чат по номеру: о пропавшей связи молчим", "     try{await refresh(true)}catch(e){if(!destroyed)fail(e);break}\n", "     try{await refresh(true)}catch(e){break}\n"),
        ("чат по номеру: скрытый чат открывается", "db.rooms.find(r=>r.id===rid&&!r.hidden)\n", "db.rooms.find(r=>r.id===rid)\n"),
        ("чат по номеру: запись и файл брошены", "   if((sending||rec?.active()||fileDraft)&&target?.id!==id)return announce('Сначала завершите запись или отправку сообщения')\n", ""),
        ("чат по номеру: запись не пускает и в свой чат", "||fileDraft)&&target?.id!==id)return announce(", "||fileDraft))return announce("),
        ("чат по номеру: правка уезжает в другой чат", "   if(editing&&target?.id!==id)cancelReference()\n", ""),
        ("чат по номеру: правка своего чата слетает", "   if(editing&&target?.id!==id)cancelReference()\n", "   if(editing)cancelReference()\n"),
        ("чат по номеру: тот же чат собирается заново", "   if(target&&id===target.id&&hub.page()==='chats'){bottom();readLast();return}\n", ""),
        ("чат по номеру: со «Звонков» в свой же чат не попасть", "id===target.id&&hub.page()==='chats'){bottom()", "id===target.id){bottom()"),
        ("чат по номеру: выбор сообщений переезжает", "   clearPick()\n   if(target&&", "   if(target&&"),
        ("чат по номеру: отправка обрывается", "   for(let n=0;n<60&&sending&&!destroyed;n++)await new Promise(done=>setTimeout(done,50))\n", ""),
        ("чат по номеру: карточка пропадает до чата", "   if(target&&target.id!==id)passage.keep()\n", ""),
        ("чат по номеру: карточка ждёт и свой же чат", "   if(target&&target.id!==id)passage.keep()\n", "   if(target)passage.keep()\n"),
        ("чат по номеру: лист остаётся поверх чата", "passage.keep()\n   closeOverlay();folders.close();", "passage.keep()\n   folders.close();"),
        # отправка без ожидания
        ("письма: раздел снова ждёт сервер", "&&!fileDraft?.voice&&!fileDraft?.round)return post(input,text,{load:haul})\n", "&&false)return post(input,text,{load:haul})\n"),
        ("письма: правка уходит новым сообщением", "room()&&!editing&&!sending&&(text||fileDraft||haul)&&", "room()&&!sending&&(text||fileDraft||haul)&&"),
        ("письма: текст остаётся в поле", "   input.value=rest;nonce='';reply=null;fileDraft=null;rest||haul?remember():storage.delete(id);renderRef();fit();holdRow()\n", "   nonce='';reply=null;fileDraft=null;rest||haul?remember():storage.delete(id);renderRef();fit();holdRow()\n"),
        ("письма: черновик остаётся", "   input.value=rest;nonce='';reply=null;fileDraft=null;rest||haul?remember():storage.delete(id);renderRef();fit();holdRow()\n", "   input.value=rest;nonce='';reply=null;fileDraft=null;renderRef();fit();holdRow()\n"),
        ("письма: ответ теряется", "   if(list||text)letterTo(r,{text,reply,again:again?.id,files})\n", "   if(list||text)letterTo(r,{text,again:again?.id,files})\n"),
        ("письма: в ленте не видно, пока не доедет", "   paint();far?travel(Infinity):bottom();sendOrigin=null\n   refreshList();mailAll()\n", "   far?travel(Infinity):bottom();sendOrigin=null\n   refreshList();mailAll()\n"),
        ("письма: в списке не видно, пока не доедет", "   paint();far?travel(Infinity):bottom();sendOrigin=null\n   refreshList();mailAll()\n", "   paint();far?travel(Infinity):bottom();sendOrigin=null\n   mailAll()\n"),
        ("письма: стоит, но не уходит", "   paint();far?travel(Infinity):bottom();sendOrigin=null\n   refreshList();mailAll()\n", "   paint();far?travel(Infinity):bottom();sendOrigin=null\n   refreshList()\n"),
        ("письма: чужие неотправленные в этом чате", "[...unsent.values()].filter(t=>t.rid===r.id&&t.actor===me).flatMap", "[...unsent.values()].filter(t=>t.actor===me).flatMap"),
        ("письма: вместо часов — галочка", "m.letter?(m.letter.state==='error'?'':CLOCK):icon(", "false?'':icon("),
        ("письма: не ушло, а часы идут", "m.letter?(m.letter.state==='error'?'':CLOCK):icon(", "m.letter?CLOCK:icon("),
        ("письма: уходят наперегонки", "   if(mailing.has(heavy))return\n", ""),
        ("письма: текст ждёт фото", "t.state==='waiting'&&(!!t.files&&!t.again)===heavy", "t.state==='waiting'"),
        ("письма: после отправки сервер не спрошен", "         item.state='sent';item.seen=sequence\n         pendingSync=true;syncPending()\n", "         item.state='sent';item.seen=sequence\n"),
        ("письма: одна попытка", "   for(const wait of [1500,4000,8000,0]){\n", "   for(const wait of [0]){\n"),
        ("письма: отказ сервера повторяется", "       if(e.status&&e.status<500||!wait||!live())throw e\n", "       if(!wait||!live())throw e\n"),
        ("письма: сервер лежит — не повторяем", "       if(e.status&&e.status<500||!wait||!live())throw e\n", "       if(e.status||!wait||!live())throw e\n"),
        ("письма: повтор под новым именем", "{op:'send',room:item.rid,text:item.text,nonce:item.nonce,", "{op:'send',room:item.rid,text:item.text,nonce:uid(),"),
        ("письма: уходит в чат, что на экране", "{op:'send',room:item.rid,text:item.text,", "{op:'send',room:id,text:item.text,"),
        ("письма: об отказе сервера молчим", "         if(e.status||item.rid!==id)fail(e)\n", "         if(item.rid!==id)fail(e)\n"),
        ("письма: не ушло из другого чата — молчим", "         if(e.status||item.rid!==id)fail(e)\n", "         if(e.status)fail(e)\n"),
        ("письма: пропала связь — окно поверх", "         if(e.status||item.rid!==id)fail(e)\n", "         fail(e)\n"),
        ("письма: «Повторить» не отправляет", "item.state='waiting';paint();mailAll();break}\n", "item.state='waiting';paint();break}\n"),
        ("письма: удаляется то, что едет", "     const item=unsent.get(+k)\n     if(!item||item.actor!==me||item.rid!==id||item.state!=='error')return\n", "     const item=unsent.get(+k)\n     if(!item||item.actor!==me||item.rid!==id)return\n"),
        ("письма: удалённое не удаляется", "     haptic('rigid');forgetLetter(item);paint();refreshList()\n", "     haptic('rigid');paint();refreshList()\n"),
        ("письма: удалил — текст пропал", "     if(item.text&&input&&!input.value&&!editing){input.value=item.text;fit();remember()}\n", ""),
        ("письма: удалил — набранное затёрто", "     if(item.text&&input&&!input.value&&!editing){", "     if(item.text&&input&&!editing){"),
        ("письма: снимок удалённого держим", "   for(const f of item.files||[])if(f.look.local)URL.revokeObjectURL(f.look.local)\n", ""),
        ("письма: связь вернулась, а оно лежит", "if(item.lost&&item.state==='error'&&root.classList.contains('offline')){item.state='waiting';again=true}", "if(false){item.state='waiting';again=true}"),
        ("письма: повторяется само без конца", "if(item.lost&&item.state==='error'&&root.classList.contains('offline')){", "if(item.lost&&item.state==='error'){"),
        ("письма: отклонённое уходит снова само", "if(item.lost&&item.state==='error'&&root", "if(item.state==='error'&&root"),
        ("письма: прежнее такое же сообщение — за новое", "r.messages.filter(m=>m.id>item.after&&m.author", "r.messages.filter(m=>m.author"),
        ("письма: чужое такое же — за своё", "m.id>item.after&&m.author===item.actor&&!m.deleted", "m.id>item.after&&!m.deleted"),
        ("письма: удалённое — за своё", "m.author===item.actor&&!m.deleted&&!claimed.has(m.id)", "m.author===item.actor&&!claimed.has(m.id)"),
        ("письма: два одинаковых сходятся в одно", "&&!m.deleted&&!claimed.has(m.id)&&same(m)", "&&!m.deleted&&same(m)"),
        ("письма: другой текст — за своё", "!m.file&&!m.folder&&m.text===item.text&&(m.reply", "!m.file&&!m.folder&&(m.reply"),
        ("письма: другой ответ — за своё", "m.text===item.text&&(m.reply||null)===(item.reply||null)\n", "m.text===item.text\n"),
        ("письма: файл с тем же текстом — за своё", ":!m.file&&!m.folder&&m.text===item.text", ":m.text===item.text"),
        ("письма: сервер записал иначе — стоят оба", "&&!(item.state==='sent'&&seq>item.seen)){\n", "){\n"),
        ("письма: убирается по ответу, что старше отправки", "item.state==='sent'&&seq>item.seen)){", "item.state==='sent')){"),
        ("письма: чат очищен, а неотправленное стоит", "     if(item.actor!==state.me||!r||r.since?.[state.me]!==item.since){forgetLetter(item);continue}\n", "     if(item.actor!==state.me||!r){forgetLetter(item);continue}\n"),
        ("письма: вошёл другой, а неотправленное стоит", "     if(item.actor!==state.me||!r||r.since?.[state.me]!==item.since){forgetLetter(item);continue}\n", "     if(!r||r.since?.[state.me]!==item.since){forgetLetter(item);continue}\n"),
        ("письма: пришедшие части альбома — второй раз", "&&!(m.file&&ids.has(m.file.id))&&!(m.forwarded&&", "&&!(m.forwarded&&"),
        ("письма: полальбома — уже доехал", "     if(real.length<most&&!(", "     if(!real.length&&!("),
        ("письма: доехало — фото грузится заново", "blobUrls.set(f.remote.id,f.look.local);f.look.local=''}", "f.look.local=''}"),
        ("письма: доехало — фото погасло", "blobUrls.set(f.remote.id,f.look.local);f.look.local=''}", "blobUrls.set(f.remote.id,f.look.local)}"),
        ("письма: размер снимка потерян", "size:file.size,w:file.w,h:file.h,pic:file.pic,", "size:file.size,pic:file.pic,"),
        ("письма: раскрытый снимок не при деле", "size:file.size,w:file.w,h:file.h,pic:file.pic,", "size:file.size,w:file.w,h:file.h,"),
        ("письма: раскрытый снимок берётся с диска второй раз", "local:file.pic?.src||(file.type", "local:(file.type"),
        ("письма: доехало — размер забыт", "         if(f.look.w&&f.remote)shotSizes.set(f.remote.id,[f.look.w,f.look.h])\n", ""),
        ("письма: уходит без размера", "         await gauge(f.file)\n", ""),
        ("письма: фото из шторки пережимается второй раз", "   if(file.ready||!slims(file)", "   if(!slims(file)"),
        # снимок в пузыре
        ("снимок: мелкий — точкой", "Math.min(300/w,380/h,Math.max(.5,170/w))", "Math.min(300/w,380/h,.5)"),
        ("снимок: шире пузыря", "Math.min(300/w,380/h,Math.max(.5,170/w))", "Math.min(380/h,Math.max(.5,170/w))"),
        ("снимок: выше экрана", "Math.min(300/w,380/h,Math.max(.5,170/w))", "Math.min(300/w,Math.max(.5,170/w))"),
        ("снимок: полоса тоньше строки", "Math.max(74,Math.round(h*k))", "Math.round(h*k)"),
        ("снимок: размер с сервера не в счёт", "   const [w,h]=f.w&&f.h?[f.w,f.h]:shotSizes.get(f.id)||(type(f)", "   const [w,h]=shotSizes.get(f.id)||(type(f)"),
        ("снимок: узнанный размер забыт", ":shotSizes.get(f.id)||(type(f)==='video'", ":(type(f)==='video'"),
        ("снимок: место под ролик — как под фото", "(type(f)==='video'?[1280,720]:[1200,1600])", "[1200,1600]"),
        ("снимок: плитка меняется, когда фото приедет", "w/h<.84?' portraitLead':w/h>1.72?' wideLead':''", "''"),
        ("снимок: пять фото — плиткой на троих", "   return photos.length>4?'':w/h<.84", "   return w/h<.84"),
        ("размер: ролик меряем как фото", "(film?filmSize:pictureSize)(url)", "pictureSize(url)"),
        ("размер: ссылка на файл не отпущена", "setTimeout(fail,2000))])}catch{}\n   URL.revokeObjectURL(url)\n", "setTimeout(fail,2000))])}catch{}\n"),
        ("размер: ждём без конца", ",new Promise((_,fail)=>setTimeout(fail,2000))])}catch{}", "])}catch{}"),
        ("размер: измеренное меряем снова", "   if(file.doc||file.w||!film&&!file.type.startsWith('image/'))return\n", "   if(file.doc||!film&&!file.type.startsWith('image/'))return\n"),
        ("размер: документ меряем как фото", "   if(file.doc||file.w||!film&&!file.type.startsWith('image/'))return\n", "   if(file.w)return\n"),
        ("раскрытие: памяти без предела", "if(dots<=left.dots){left.dots-=dots;await pic.decode()}", "await pic.decode()"),
        ("раскрытие: память не считаем", "{left.dots-=dots;await pic.decode()}", "{await pic.decode()}"),
        ("раскрытие: снимок не раскрыт", "{left.dots-=dots;await pic.decode()}", "{left.dots-=dots}"),
        ("раскрытие: опоздавший снимок держим", "     if(!file.gone)return file.pic=pic\n", "     return file.pic=pic\n"),
        ("раскрытие: ролик — как фото", "   if(!file.type.startsWith('image/'))return gauge(file)\n", ""),
        ("узнали размер: лента прежняя", "   reframing=setTimeout(()=>{reframing=0;if(!destroyed&&room())paint()},0)\n", ""),
        ("узнали размер: лента пересобрана зря", "   if(shotFrame(f)===before||reframing)return\n", "   if(reframing)return\n"),
        ("узнали размер: трое — трижды лента", "   if(shotFrame(f)===before||reframing)return\n", "   if(shotFrame(f)===before)return\n"),
        ("узнали размер: помним всё подряд", "   for(const old of shotSizes.keys()){if(shotSizes.size<=500)break;shotSizes.delete(old)}\n", ""),
        ("узнали размер: присланный сервером — снова", "   if(!f||f.w||shotSizes.has(f.id))return\n", "   if(!f||shotSizes.has(f.id))return\n"),
        ("узнали размер: чат закрыли, а лента рисуется", "{reframing=0;if(!destroyed&&room())paint()}", "{reframing=0;paint()}"),
        ("бока: их нет", "     media.prepend(blur)\n", ""),
        ("бока: у каждого снимка", "',bub).length&&+media.style.getPropertyValue('--w')>=170)return\n", "',bub).length&&false)return\n"),
        ("бока: узкому снимку без подписи не достались", "',bub).length&&+media.style.getPropertyValue('--w')>=170)return\n", "',bub).length)return\n"),
        ("бока: второй раз", ["   if(!bub?.matches('.snap')||sidesOf(media))return\n", "img.parentElement!==media||sidesOf(media))return\n"], ["   if(!bub?.matches('.snap'))return\n", "img.parentElement!==media)return\n"]),
        ("бока: у того, что не снимок", "   if(!bub?.matches('.snap')||sidesOf(media))return\n", "   if(sidesOf(media))return\n"),
        ("бока: фото не дождались", "{if(img.complete&&img.naturalWidth)then();else img.addEventListener('load',then,{once:true})}", "{then()}"),
        ("бока: строку заменили, а рисуем", "     if(!w||img.parentElement!==media||", "     if(!w||"),
        ("бока: тяжелее самого снимка", "Math.max(1,Math.min(48,Math.round(16*h/w)))", "Math.round(16*h/w)"),
        ("на место: раскрытый снимок не при деле", "   if(look?.pic){const pic=look.pic;", "   if(false){const pic=look.pic;"),
        ("на место: раскрытый снимок без примет", "for(const a of img.attributes)pic.setAttribute(a.name,a.value);", ""),
        ("на место: раскрытый снимок держим", "look.pic=null;for(const a of img.attributes)", "for(const a of img.attributes)"),
        ("на место: у альбома — бока", "   if(!box){learnShot(look,url);shotSides(img)}\n", "   learnShot(look,url);shotSides(img)\n"),
        # скрепка в приложении на айфоне
        ("шторка: без приложения скрепка молчит", "   if(!host.tray||!field)return false\n", "   if(!host.tray||!field)return true\n"),
        ("шторка: открывается поверх окна", "   if(modal||editing||rec?.active())return true\n   const mine=parcel=", "   const mine=parcel="),
        ("шторка: цвет скрепки приложению непонятен", "solid(look.getPropertyValue('--pane-solid'))", "look.getPropertyValue('--pane-solid')"),
        ("шторка: под ней вторая скрепка", "   if(!input.matches(':focus'))plus.style.visibility='hidden'\n", ""),
        ("шторка: при клавиатуре скрепка гаснет раньше времени", "   if(!input.matches(':focus'))plus.style.visibility='hidden'\n", "   plus.style.visibility='hidden'\n"),
        ("шторка: клавиатура остаётся", "   input.blur()\n   field.multiple=true", "   field.multiple=true"),
        ("шторка: по одному фото", "   field.multiple=true;field.accept='';field.click()\n   showPapers(mine)\n", "   field.accept='';field.click()\n   showPapers(mine)\n"),
        ("шторка: скрепка не возвращается", "plus.style.visibility=d.on?'hidden':''", "plus.style.visibility='hidden'"),
        ("шторка: где скрепка, не сказано", "   if(d.ask&&plus)host.tray.place(clipAt())\n", ""),
        ("шторка: дописанное пропало", "d.text!==was){input.value=d.text;fit();remember()}\n", "d.text!==was){}\n"),
        ("шторка: дописанное — в чужой чат", "   if(id!==rid||!input)return\n", "   if(!input)return\n"),
        ("шторка: чат закрыт, а она стоит", " function leaveTray(){if(parcel){parcel=null;host.tray.close()}}\n", " function leaveTray(){}\n"),
        ("шторка: закрывают то, чего нет", " function leaveTray(){if(parcel){parcel=null;host.tray.close()}}\n", " function leaveTray(){parcel=null;host.tray.close()}\n"),
        ("шторка: подпись потеряна", "     Object.assign(parcel,{text:d.bare?'':d.text,rest:d.bare?d.text:'',docs:d.docs,names:d.names})\n", "     Object.assign(parcel,{text:'',rest:d.bare?d.text:'',docs:d.docs,names:d.names})\n"),
        ("шторка: подпись у каждого", "     post(input,words,{rest});words=''\n", "     post(input,words,{rest})\n"),
        ("шторка: фото не альбомом", "   if(photos.length)parts.unshift(photos.slice(0,10))\n", "   parts.unshift(...photos.map(f=>[f]))\n"),
        ("шторка: ролик — в альбом", "photos=good.filter(f=>f.type.startsWith('image/')&&!f.doc)\n", "photos=good.filter(f=>!f.doc)\n"),
        ("шторка: выбранное файлом — в альбом", "photos=good.filter(f=>f.type.startsWith('image/')&&!f.doc)\n", "photos=good.filter(f=>f.type.startsWith('image/'))\n"),
        ("шторка: имена файлов потеряны", "   if(names)files=files.map((f,i)=>names[i]?new File([f],names[i].name,{type:names[i].type}):f)\n", ""),
        ("шторка: о виде файла забыли", "new File([f],names[i].name,{type:names[i].type})", "new File([f],names[i].name,{type:f.type})"),
        ("шторка: без имени — пропал", "names[i]?new File([f],names[i].name,{type:names[i].type}):f)", "new File([f],names[i]?.name,{type:names[i]?.type||''}))"),
        ("шторка: просили без подписи, а она ушла", "{text:d.bare?'':d.text,rest:d.bare?d.text:'',docs:d.docs,names:d.names}", "{text:d.text,rest:'',docs:d.docs,names:d.names}"),
        ("шторка: послали файлом, а встало снимком", "   if(docs)for(const f of files)f.doc=f.ready=true\n", "   if(docs)for(const f of files)f.ready=true\n"),
        ("шторка: посланное ещё раз — подпись у каждого", "{again,rest:d.bare?d.text:''});words=''}\n", "{again,rest:d.bare?d.text:''})}\n"),
        ("шторка: недавнее не показывает", "     if(parcel===mine&&me===actor)host.tray.files(papers)\n", ""),
        ("шторка: тяжёлый уходит", "   const fits=f=>f.size&&f.size<=10*1024*1024,", "   const fits=f=>f.size,"),
        ("шторка: о тяжёлом молчим", "   if(good.length<files.length)announce('Файл больше 10 МБ не отправлен')\n", ""),
        ("шторка: ничего не ушло, и подпись пропала", "   if(!good.length){input.value=text||rest;fit();remember();return}\n", "   if(!good.length)return\n"),
        ("шторка: уходит в чужой чат", "   if(destroyed||!input||id!==rid||me!==actor)return\n", "   if(destroyed||!input||me!==actor)return\n"),
        ("шторка: уходит от чужого имени", "   if(destroyed||!input||id!==rid||me!==actor)return\n", "   if(destroyed||!input||id!==rid)return\n"),
        ("шторка: снимок ждём без конца", ",new Promise(done=>setTimeout(done,250))])\n", "])\n"),
        ("шторка: первый кадр пузыря пустой", "   else await Promise.race([Promise.all(files.map(f=>ripen(f,left))),new Promise(done=>setTimeout(done,250))])\n", ""),
        ("шторка: готовое фото пережимается", "     for(const f of part)f.ready=true\n", ""),
        ("письма: чужой чат — фото держим", "     else if(real.length&&id===r.id){\n", "     else if(real.length){\n"),
        ("письма: доехало — строка появляется второй раз", "       landed.set('m'+real[0].id,'mn'+item.key)\n", ""),
        ("письма: доехало — звучит как новое", "     for(const m of real){claimed.add(m.id);confirmed.set(m.id,null)}\n", "     for(const m of real)claimed.add(m.id)\n"),
        ("письма: у альбома в списке нет подписи", "waiting(r).findLast(m=>!m.next)||", "waiting(r).at(-1)||"),
        ("письма: в списке чатов — прежнее", " const latest=r=>waiting(r).findLast(m=>!m.next)||", " const latest=r=>"),
        ("снимки: уходят как есть", "         f.file=await slim(f.file)\n", ""),
        ("снимки: мелкие тоже пережаты", "   if(file.ready||!slims(file)||file.size<700*1024&&!/hei[cf]$/.test(file.type))return file\n", "   if(file.ready||!slims(file))return file\n"),
        ("снимки: снимок айфона уходит как есть", "file.size<700*1024&&!/hei[cf]$/.test(file.type))return file\n", "file.size<700*1024)return file\n"),
        ("снимки: большой не уменьшен", "k=Math.min(1,2560/Math.max(w,h))\n", "k=1\n"),
        ("снимки: небольшой растянут", "k=Math.min(1,2560/Math.max(w,h))\n", "k=2560/Math.max(w,h)\n"),
        ("снимки: пережатый тяжелее, а уходит он", "     if(out&&out.size<file.size)file=", "     if(out)file="),
        ("снимки: неподъёмное уходит на сервер", "   if(file.size>10*1024*1024)throw Object.assign(Error('Фото слишком тяжёлое'),{status:413})\n", ""),
        ("снимки: уже уменьшенный пережат ещё раз", "     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file\n", ""),
        ("снимки: в размер, но тяжёлый — как есть", "     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file\n", "     if(k===1&&file.type==='image/jpeg')return file\n"),
        ("снимки: PNG в размер — как есть", "     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file\n", "     if(k===1&&file.size<4*1024*1024)return file\n"),
        ("снимки: чуть больше размера — как есть", "     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file\n", "     if(k>.9&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file\n"),
        ("снимки: потолок фото — как у файла", " const maxSize=f=>slims(f)?60:10\n", " const maxSize=f=>10\n"),
        # лента по строкам
        ("лента: пересобирается вся", "     if(was?._html===html)return was\n", ""),
        ("лента: перемена не видна", "     if(was?._html===html)return was\n", "     if(was)return was\n"),
        ("лента: удалённая строка остаётся", "   for(const n of [...feed.childNodes])if(!stay.has(n)&&(fresh||n._key||!n.classList?.contains('queuedRecord')))n.remove()\n", ""),
        ("лента: запись в очереди пропадает", "(fresh||n._key||!n.classList?.contains('queuedRecord'))", "true"),
        ("лента: другой чат — старые строки", "if(n._key&&(!fresh||aloft.has(n)))before.set(n._key,n)\n", "if(n._key)before.set(n._key,n)\n"),
        ("лента: одна строка на два дня", "     before.delete(old)\n", ""),
        ("лента: порядок прежний", "     else{feed.insertBefore(n,at);const low=$('.moodOut',n);if(low)hang(low)}\n", "     else{if(!n.nextSibling)feed.insertBefore(n,at);const low=$('.moodOut',n);if(low)hang(low)}\n"),
        ("лента: поставили реакцию — строка собрана заново", "     if(was&&old===key&&bareRow(was._html)===bareRow(html)){retouch(was,html);return was}\n", ""),
        ("лента: реакция та же, а время прежнее", "   if(time.innerHTML!==stamp.innerHTML)time.innerHTML=stamp.innerHTML\n", ""),
        ("лента: снятая реакция остаётся", "     for(const el of old.values())el.remove()\n", ""),
        ("лента: реакций нет, а место под них пустует", "   if(!want)meta?.remove()\n", ""),
        ("лента: на плашке реакции прежние лица", "       if(was)remake(was,el)\n", ""),
        ("лента: плашка реакции собирается заново", "       else box.insertBefore(was||el,at)\n", "       else box.insertBefore(el,at)\n"),
        ("лента: реакции под снимком наезжают на следующую строку", "   if(meta&&$('.reactions',meta).children.length>2)bub.style", "   if(false&&$('.reactions',meta).children.length>2)bub.style"),
        ("лента: реакции сняли, а место под снимком осталось", "   else bub.style.removeProperty('--hang')\n", ""),
        ("лента: доехало — фото мигнули", "     if(was){was.before(node);carry(was,node);was.remove()}\n", "     if(was){was.before(node);was.remove()}\n"),
        ("лента: доехало — появляется заново", "     const old=before.has(key)?key:landed.get(key),was=before.get(old)\n", "     const old=key,was=before.get(old)\n"),
        ("лента: сменилась подпись — фото перепутаны", "moved?old.length===now.length&&old[i]:old.find(o=>o.dataset.img===img.dataset.img)\n", "old[i]&&old.at(-1-i)\n"),
        ("лента: доехало не столько — показаны чужие", "moved?old.length===now.length&&old[i]:", "moved?old[i]:"),
        ("лента: незагруженное фото так и останется пустым", "     if(!seen||!seen.getAttribute('src'))return\n", "     if(!seen)return\n"),
        ("лента: плитка перестроилась", "   if(wall&&next&&old.length===now.length)next.className=wall.className\n", ""),
        ("лента: полёт начинается сначала", "       go.currentTime=move.currentTime\n", ""),
        ("лента: полёт обрывается", "       landing.moves[at]=go\n", ""),
        ("лента: чужое движение повторяется", "       if(at<0&&move.id!=='history-rise'&&move.id!=='message-arrive')continue\n", ""),
        ("лента: полёт потерял строку", "   if(landing?.line===was){landing.line=node;node.classList.add(landing.name||'textArriving')}\n", ""),
        ("лента: пришло новое — прежнее всё ещё едет", "if(a.id==='history-rise'||a.id==='message-arrive')a.cancel()", "{}"),
        ("лента: пришло новое — обрывает всё подряд", "if(a.id==='history-rise'||a.id==='message-arrive')a.cancel()", "a.cancel()"),
        ("лента: перемена обрывает полёт", "   if(fresh||arrival)stopLanding()\n", "   stopLanding()\n"),
        # папки: шаг назад
        ("папки: окно пропадает разом", *без("folders.out")),
        ("папки: меню уезжает, как лист", "overlay.matches('.fd-context')?'scale(.78)':'translateY(45px)'", "'translateY(45px)'"),
        ("папки: страница папки тает изнутри", "body:overlay.matches('.fd-editor')?overlay:overlay.firstElementChild", "body:overlay.firstElementChild"),
        ("папки: от листа остался слой", "{own:true,body:overlay", "{body:overlay"),
        ("папки: назад — сразу к чатам", "   if(overlay.querySelector('.fdOrder')&&/^(create|import|change:)/.test(key))trail=[manage]\n", ""),
        ("папки: из правки — сразу к чатам", "/^(create|import|change:)/.test(key))trail", "/^(create|import)/.test(key))trail"),
        ("папки: из меню вкладки — на лист, где не были", "   if(overlay.querySelector('.fdOrder')&&/^(create|import|change:)/", "   if(/^(create|import|change:)/"),
        ("папки: закрыл, а путь помнится", "   release();trail=[];layout.inert=false\n", "   release();layout.inert=false\n"),
        ("папки: код набирать заново", "       trail.push(()=>{importer();overlay.querySelector('.fdCode').value=code})\n", "       trail.push(()=>{importer()})\n"),
        ("папки: из папки по коду — мимо кода", "       trail.push(()=>{importer();overlay.querySelector('.fdCode').value=code})\n", ""),
        ("папки: крестик уводит посреди сохранения", "back:()=>{if(!busy)leave()}", "back:()=>{leave()}"),
        ("чат по номеру: профиль остаётся поверх чата", "callProfile.release();profile.release();groupProfile.release();threadSearch.close()\n   clearPick()\n   if(target", "callProfile.release();groupProfile.release();threadSearch.close()\n   clearPick()\n   if(target"),
    )]


def прогон(тексты, порчен=""):
    """порчен — какой из текстов испорчен: проверяем то, что от него зависит, остальное уже сошлось."""
    провалы, eq = сверка(bool(порчен))
    if not порчен:
        сборка(eq, тексты["модуль"])
    if порчен in ("", "модуль"):
        правила(eq, тексты["модуль"])
    if порчен not in ("связка", "код"):
        страницы(eq, тексты)
    целая = True
    for кто in СТРАНИЦЫ:
        if порчен not in ("", кто):
            continue
        o, ошибка = исполнить(кто, тексты[кто])
        if ошибка:
            eq(f"В0 связка страницы «{кто}» исполнилась", ошибка, "")
            целая = False
        else:
            связка(eq, кто, o)
    if порчен in ("", "связка"):
        целая = сеть(eq, тексты["связка"]) and целая
    if порчен in ("", "связка", "код"):
        целая = работа(eq, тексты) and целая
    return провалы, целая


def ряд(x):
    return list(x) if isinstance(x, (list, tuple)) else [x]


def main():
    тексты = {имя: читать(путь) for имя, путь in ФАЙЛЫ.items()}
    тексты["код"] = тексты["модуль"]              # тот же модуль, когда его не читают, а исполняют (часть Д)
    print("── А–Д. сборка, страницы, связь с сервером, модуль в работе ──────")
    провалы, _ = прогон(тексты)
    if провалы:
        print(f"\nПРОВАЛЫ ({len(провалы)}): {провалы}")
        return 1
    if "--без-порч" in sys.argv:
        print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов (порчи не прогонялись)")
        return 0
    print("── Е. порчи ──────────────────────────────────────────────────────")
    слово = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--порча=")), "")
    ПОРЧИ = [п for п in порчи(тексты) if слово in п[0]]
    assert len({п[0] for п in ПОРЧИ}) == len(ПОРЧИ), "имена порч повторяются"
    for имя, где, было, стало in ПОРЧИ:
        assert len(ряд(было)) == len(ряд(стало)), имя
        for б in ряд(было):
            assert тексты[где].count(б) == 1, (имя, тексты[где].count(б), б[:60])

    def порча(п):
        имя, где, было, стало = п
        текст = тексты[где]
        for б, с in zip(ряд(было), ряд(стало)):
            текст = текст.replace(б, с)
        return прогон({**тексты, где: текст}, где)

    with ThreadPoolExecutor(6) as ex:
        вышло = list(ex.map(порча, ПОРЧИ))
    мимо = []
    for (имя, *_), (пр, целая) in zip(ПОРЧИ, вышло):
        поймана = bool(пр) and целая
        print(("  ok  " if поймана else "  FAIL") + f" {имя}: " + ((f"«{пр[0]}»" + (f" и ещё {len(пр) - 1}" if len(пр) > 1 else "") if пр else "не поймана")
                                                                        if целая else "прогон упал: " + str(пр)))
        if not поймана:
            мимо.append(имя)
    print(f"\nВСЁ СОШЛОСЬ: {ВСЕГО[0]} пунктов, порч {len(ПОРЧИ)}, все пойманы" if not мимо else f"\nНЕ ПОЙМАНЫ ({len(мимо)} из {len(ПОРЧИ)}): {мимо}")
    return 1 if мимо else 0


if __name__ == "__main__":
    sys.exit(main())
