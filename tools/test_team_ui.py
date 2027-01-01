# -*- coding: utf-8 -*-
"""Раздел «Контакты · Звонки · Чаты»: сборка, страницы, связь с сервером и сам модуль в работе (пакеты
ChatGPT «AMBAR Team Messenger», 30 дек 2026; «AMBAR Team Update», «AMBAR · Мессенджер · Правки
с 00:10» и «Правки с 01:58», 31 дек 2026).

Экраны рисует общий модуль vendor/ambar-team.js; страницы STAR, оператора и водителя дают ему
подпись, прежний телефон и его движок; версия для браузера (team_online/page.html) ставит те же
модули по ссылке. Сервер проверяет tools/test_team_api.py, сведение звука — tools/test_team_sound.py.
Здесь держится:

  А. Сборка. Файлы пакета — те самые (контрольные суммы); модуль совпадает со сборкой и разбирается;
     ходит только на свои ручки, в память телефона не пишет; эмодзи — только реакции и значок в
     имени папки; поясняющих строк пакета нет; правки, без которых раздел врёт или слушает лишнее,
     на месте; отклик стоит у каждого действия; имена модуля не закрывают собой браузерные.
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
     замок, пауза, проверка), уровень при записи, запись после обрезки, верхний плеер, открытие и
     закрытие раздела; отклик — что бьёт, чем и как часто; что слышит приложение о виде экрана;
     чат по номеру из уведомления — откуда угодно и когда его уже нет; альбом, меню скрепки,
     удаление у всех с рассыпанием, запись без ожидания, просмотр фото, папки с середины строки;
     отправка без ожидания — текст и вложения встают в ленту сразу, уходят своими очередями и доезжают
     ровно один раз; большое фото уменьшается до отправки; лента меняется по строкам: что не
     изменилось, то не пересобирается; назад из папок — ровно на шаг; чат во весь экран: сколько
     занимают шапка и поле, что при этом с прокруткой; место под снимок готово до него самого; скрепка
     в приложении на айфоне: что уходит шторке, что возвращается и чем становится выбранное.
  Е. Порчи. Поймана — только провалом пункта, а не тем, что прогон упал: порча оставляет код
     разбираемым, сорванный сценарий — не поимка.

Вид, движение, размеры и клавиатуру смотрели настоящими страницами на стенде; звук на слух здесь
не проверить.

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
# Правка пакета, которой нет, — и вот что тогда выходит. Здесь то, что в node не исполнить (живёт внутри
# экрана чатов); остальные правки часть Д проверяет делом.
НУЖНО = {
    "удалил другой — снимок сделан и показан один раз, когда лента уже новая": "    paint(false,false,confirmed);renderRef();syncUI()\n    if(remote)dissolve.play(remote)\n",
    "вопрос об удалении — лист снизу, а не окно": "if(name==='erase')layer.innerHTML=`<section class=\"eraseSheet\" role=\"alertdialog\"",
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
        "&&!document.hidden&&!host.isCovered?.()&&!rec?.active()&&!host.isCallActive?.()){await v.play();shelveRound(f,v)}",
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
    "несколько сообщений копируются тем же путём, что и одно": "try{await copyOut(text)}catch",
    "запись после обрезки — до десяти мегабайт": "file.size>10*1024*1024)throw Error('size')",
    "обрезанный кружок — тем же потоком, что и записанный": "{audioBitsPerSecond:64000,videoBitsPerSecond:900000}",
    "«Разрешить микрофон» — своя строка с кнопкой": " micRow.innerHTML=btn('micAccess','Разрешить микрофон',",
    "«Разрешить микрофон» стоит на «Звонках» над журналом": "if(isCalls)$('.hubScroll').append(micRow,callTop,callRows)",
    "«Разрешить микрофон» видно, пока доступа нет, и не в поиске": "     micRow.hidden=!!search||!host.micNotice?.()\n",
    "в строке контакта — роль и район": "esc([role(u),u.district].filter(Boolean).join(' · '))",
    "страница звонка планшета открывается и из контактов": "||profile.active()||hub.page()!=='calls'&&!get(uid).device)return",
    "«Отправить», крестик ответа, микрофон, кнопки записей и «назад» не забирают фокус у поля: клавиатура на месте":
        "   for(const part of $$('main>:is(header,footer,.feed)'))part.addEventListener('mousedown',e=>{if(e.target.closest('.send,.ref,.back,.mic,.play,.rate,.letters,.roundNote'))e.preventDefault()})\n",
    "меню сообщения забирает фокус у поля, только когда само раскрывается": "if(focusedNode()?.matches?.('input,textarea'))afterSeen(()=>setTimeout(seize,80));else seize()\n",
    "пауза, скорость и крестик плеера — тоже": " bar.addEventListener('mousedown',e=>{if(e.target.closest('button:not(.pbInfo)'))e.preventDefault()})\n",
    "неотправленное стоит в ленте вместе с остальным, едущий альбом — один раз": "list=albumRows([...arrived(r,loaded),...waiting(r)])\n",
    "под неотправленным — «Повторить» и «Удалить»": "     if(m.letter?.state==='error')add('e'+m.id,unsentRow(m.letter))\n",
    "у неотправленного нет меню сообщения": "${m.letter?'':ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}",
    "ответ сервера сверяется с неотправленным раньше, чем рисуется лента": "   const confirmed=reconcileOutbox(state)\n   settle(state,confirmed,seq)\n",
    "лента меняется по строкам, заново — только при открытии чата, поиске и переходе к сообщению":
        "    oldFeed=html;lay(feed,rows,force||locating||threadSearch.active(),arrival)\n",
    "фото, которое ещё едет, берётся с телефона": "   if(f.local)return f.local\n   const which=id,scene=sceneGeneration\n",
    "то же фото второй раз не загружается": "   if(img.getAttribute('src')!==url)img.src=url\n",
    "кружок в прежней строке не начинается сначала":
        "     if(old===key){if(playingRound===key)updateRound(key);roundObserver?roundObserver.observe(key):previewRound(key,true);continue}\n",
    "не ушло — красный знак у чата в списке": "<time>'+(m?.letter?.state==='error'?FAILED:tick(r,m))+esc(when)",
    "раздел убран — снимки неотправленного не держим": "   for(const item of unsent.values())forgetLetter(item)\n",
    "раздел убран — шторка приложения закрыта": "forgetLetter(item)\n   leaveTray()\n",
    "ушёл из чата — шторка приложения закрыта": "   if(sending||destroyed)return\n   leaveTray()\n",
    "скрепка в приложении открывает его шторку, без него — нашу": "   case 'plus':openTray()||openAttach();break\n",
    "выбранное в шторке приложения уходит сразу": "node.value='';parcel?sendPicked(files):choosePhotos(files)}",
    "сколько занимают шапка и поле, меряем тем же кадром": "  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){",
    "к сообщению — туда, где его видно, а не под шапку": "const feed=$('.feed'),box=openPart(feed)\n   let focus=n",
    "найденное видно, а не под шапкой": "     const box=openPart(s.feed)\n",
    "лента сменилась — строка у самой шапки стоит на месте": "edge=openPart(feed).top\n",
    "размер выбранного файла узнаём сразу": "gauge(f);fileDraft={file:f,voice,duration,round};",
    "место под снимок готово до него": "'media',shotFrame(f))",
    "снимок и ролик — в край пузыря, кружок — сам по себе": "   const shot=kind==='image'||kind==='video'&&!m.file.round\n",
    "без подписи и реакций время лежит на снимке": "${shot?m.text||reacts?' snap':' snap over':''}",
    "чат сам не прокручивается: край снизу за него выступает": "--edge:0 0 0;overflow:clip}",
    "лента — от края до края экрана": "position:absolute;inset:0;grid-area:auto;--send-space:0px;",
    "где размытия нет, под шапкой темнее": "--haze:none;--murk:rgb(var(--edge)/.55);\\n --pane-rim",
    "снимок без рамки: линия в точку": "padding:1px 10px 7px;border-radius:var(--a)",
    "подложка из-под готового снимка не выглядывает": "center/calc(100% - 2px) calc(100% - 2px) no-repeat}",
    "удалённый снимок рассыпается в своём размере": "#amt#amt .dissolveLayer .dustSource>.bub.snap{width:100%;max-width:none;min-width:0}",
    "и под полем ввода, а не поверх": "#amt .room>.dissolveLayer{z-index:0}",
    "рассыпается снимок размером с экранный": "     const small=dustSample(el,area,dpr),{width,height}=small\n",
    "строки, которых не было на экране, едут вместе с соседними": "     for(const [line,delta] of dustShift(rows,tops)){\n",
    "запись — до десяти мегабайт": "   if(file)if(!file.size||file.size>10*1024*1024)return announce('Запись должна быть до 10 МБ')\n",
    "поднятый в меню пузырь — той же ширины, что в ленте, вместе с долями": "     twin.style.width=style.width\n",
    "меню сообщения не заходит под шапку и низ телеграма": "context.style.top=Math.max(10+above,Math.min(h-below-context.offsetHeight-10,y))+'px'",
    "палец над чатом ищем внутри раздела: снаружи его не видно": "const row=(SHADOW||document).elementFromPoint(",
    "приложение знает, какой чат открыт": "   refreshList();host.onView?.()\n   const input=$('.entry')\n",
    "приложение знает, что чата на экране нет": "el.innerHTML=teamPlaceholder(icon,'chats');passage.bare();refreshList();host.onView?.();return}\n",
    "в светлом чате читаются кнопки выбора и закреплённое": " :is(.batchHead,.batch,.pinJump .col){color:var(--tInk)}",
    "в светлом чате читается подпись темы": " .themeScope{color:#4d5568}",
    "приложение знает, какая вкладка": "   if(glide)glideSection(from,prev<i?1:-1)\n   host.onView?.()\n",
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
    "просмотр фото тянут вниз: порог — light": "drop=Math.max(0,dy);position();feelEdge(drag,drop,h/4,FEEL)}\n",
    "строка чата во всю ширину: порог — medium, обратно — мягче": "     armed?haptic('medium'):haptic('soft',.5)\n",
    "строку отпустили за порогом — второй раз не бьёт": "     if(primary.matches('.swRead,.swArchive'))quietly(()=>primary.click())\n",
    "меню сообщения — medium": "menuId=mid;paletteOpen=false;haptic('medium')\n",
    "меню папки — medium": "   haptic('medium')\n }\n function sheet(",
    "удержали строку чата — medium": "     setEditRooms(true)\n     inboxTools.toggle(rid,'medium')\n",
    "отметили чат — selection": "   haptic(feel);refreshList()\n",
    "папку подняли — medium": "     row.classList.add('held');haptic('medium')\n",
    "папка сменила место — selection": "     if(hit){move(b,hit);haptic()}\n",
    "скрепка — light": "   attachment={observer,plus,tray}\n   haptic('light')\n",
    "отправка — light": "   haptic('light');presence.idle()\n   if(!list)sendOrigin=rememberSend(input,text)\n",
    "правка сообщения и запись из черновика — light": "  haptic('light')\n  presence.idle();sending=true;",
    "«Повторить» — light": "     if(a==='retryText'){haptic('light');item.state='waiting';",
    "неотправленное удалить — rigid": "     haptic('rigid');forgetLetter(item);paint();refreshList()\n",
    "сообщение не ушло — error": "         item.state='error';item.lost=!e.status;haptic('error')\n",
    "сердечко двойным касанием — light": "     await act('react',{id:mid,emoji:'❤️',active:true})\n   }else haptic('light')\n",
    "расшифровка — selection": "    setTranscript(node,open,true);haptic()\n",
    "миниатюра в просмотре — selection": "     if(btn.hasAttribute('data-pv-index')){FEEL();return show(+btn.dataset.pvIndex)}\n",
    "избранный и быстрый набор — light": "     update()\n     haptic('light')\n",
    "архив раскрыли — light": "rows.classList.add('hasArchive');haptic('light')\n",
    "архив свернули — light": "collapsedEmpty=!visible.length;hideArchive();haptic('light')\n",
    "вопрос об удалении — warning": "   haptic('warning')\n   cancel.focus({preventScroll:true})\n",
    "другие вопросы — warning": "   haptic(action==='copySelected'?'light':'warning')\n",
    "вопрос об удалении папки — warning": "   if(key==='remove'){haptic('warning');confirmRemoval();return}\n",
    "удалить у всех — rigid": "   haptic('rigid')\n   await erase(plan.ids,",
    "папку удалить — rigid": "   if(key==='delete')haptic('rigid')\n",
    "сообщение рассыпается — soft": "   haptic('soft')\n   clearPick();dissolve.play(snapshot)\n",
    "действие с чатом: начало": "   busy=true;feelStart(op,extra,haptic)\n",
    "действие с чатом: итог": "    feelDone(op,haptic)\n",
    "папка сохранена — success": "   if(list.length>=base.length)haptic('success')\n",
    "папка отправлена — success": "haptic('success');close();openSent(sent.room);",
    "не отправлено — error": "  }catch(e){haptic('error');if(e.status===409&&draft){",
    "не вышло — error": "    const perform=()=>route(a,k,z,node).catch(e=>{haptic('error');fail(e)})\n",
    "сообщений больше двадцати — error": "   else{haptic('error');return announce('Можно выбрать до 20 сообщений')}\n",
    "протяжкой больше двадцати — error": "             if(!warned){haptic('error');announce('Можно выбрать до 20 сообщений')}\n",
    "чатов для пересылки больше десяти — error": "    else{haptic('error');return announce('Можно выбрать до 10 чатов')}\n",
    "чатов больше двухсот — error": "   else if(picked.size>=200){haptic('error');return announce(",
    "запись не вышла — error": "onReady:queueRecording,onError(text){haptic('error');announce(text)},",
    "фото не сохранилось — error": "           FEEL('error')\n           feedback.textContent='Не удалось сохранить фото'\n",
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
    eq("А6а долгую отправку ведёт одна своя функция; в памяти телефона — только чем пишет кнопка в каждом чате",
       [модуль.count("new XMLHttpRequest"), ПАМЯТЬ(модуль), len(re.findall(r"localStorage\b(?!\.(?:get|set)Item\(place[,)])", модуль))], [1, ["ambar_team_round"], 0])
    код = модуль[модуль.index("\nconst icons="):]
    eq("А7 эмодзи — только реакции и значок в имени папки",
       [s.strip()[:60] for s in код.split("\n") if ЭМОДЗИ.search(s)
        and not re.match(r"\s*(const emoji=\[|if\(!m\.reactions|await act\('react'|const target=\$\('\[data-mid|const m=msg\(mid\),box=\$\('\.emoji'\))", s)], [])
    for имя, строка in НУЖНО.items():
        eq(f"А8 {имя}", модуль.count(строка), 1)
    eq("А9 поясняющих строк пакета и слов стенда нет", [w for w in ПОЯСНЕНИЯ if w in модуль], [])
    имена = re.findall(r"^(?:const|let|var|class|(?:async )?function\*?) (\w+)", модуль, re.M)
    eq("А10 имена модуля не закрывают собой браузерные", (len(имена) > 50, sorted(БРАУЗЕР & set(имена))), (True, []))
    for имя, строка in ОТКЛИК.items():
        eq(f"А11 отклик: {имя}", модуль.count(строка), 1)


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
    ResizeObserver: class { observe(){} unobserve(){} disconnect(){} }, outbox: new Map()};
  ctx.window = ctx; ctx.globalThis = ctx;
  vm.createContext(ctx);
  return {ctx, LOG, идти, документ};
}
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

// ── запись: одна кнопка ──────────────────────────────────────────────────
function запись(нач = {}){
  const m = мир(), LOG = m.LOG, button = узел('кнопка'), host = узел('строка');
  button.html = '<svg/>'; button.setAttribute('aria-label', 'Записать голосовое'); host.parentElement = узел('поле');
  const дорожка = вид => ({kind: вид, label: '', стоп: 0, stop(){ this.стоп++; }, getSettings: () => ({facingMode: 'user'})});
  const потоки = [], писари = [];
  let пустить = null;
  if(!нач.безУстройств){
    m.ctx.navigator.mediaDevices = {
      getUserMedia(c){ LOG.push(['доступ', c]);
        const д = [дорожка('audio'), ...(c.video ? [дорожка('video')] : [])];
        const поток = {д, getTracks: () => д, getAudioTracks: () => д.filter(t => t.kind === 'audio'), getVideoTracks: () => д.filter(t => t.kind === 'video')};
        потоки.push(поток);
        if(нач.отказ) return Promise.reject(Object.assign(Error('x'), {name: 'NotAllowedError'}));
        return нач.долго ? new Promise(r => { пустить = () => r(поток); }) : Promise.resolve(поток); },
      enumerateDevices: async () => []};
    m.ctx.MediaRecorder = class { constructor(input, settings){ this.settings = settings; this.mimeType = settings.mimeType || ''; this.state = 'inactive'; писари.push(this); }
      static isTypeSupported(x){ return x === 'audio/webm;codecs=opus' || x === 'video/webm;codecs=vp8,opus'; }
      start(){ this.state = 'recording'; }
      stop(){ this.state = 'inactive'; queueMicrotask(() => { if(this.ondataavailable) this.ondataavailable({data: new Blob(['x'.repeat(нач.вес || 4000)])}); if(this.onstop) this.onstop(); }); } };
  }
  // Микрофон даёт ровный звук заданной силы: что из него выйдет на кнопке, решает код записи.
  if(нач.сила) m.ctx.AudioContext = class { constructor(){ this.state = 'running'; }
    createAnalyser(){ return {fftSize: 0, getFloatTimeDomainData(w){ w.fill(нач.сила.v); }, getByteTimeDomainData(b){ b.fill(128 + Math.round(нач.сила.v * 128)); }}; }
    createMediaStreamSource(){ return {connect(){}}; } resume(){ return Promise.resolve(); } close(){ this.state = 'closed'; return Promise.resolve(); } };
  const {wireRecorder} = взять(m, D.запись, ['wireRecorder']);
  const ушло = [], ошибки = [], отклик = [], режимы = [];
  const rec = wireRecorder({button, host, onReady: (file, сек, круг) => ушло.push([file.name, file.type, сек, круг === true]),
    onError: t => ошибки.push(t), haptic: (...a) => отклик.push(a.join(':')), icon: n => '<svg ' + n + '/>', onMode: м => режимы.push(м)});
  const палец = (t, влево = 0, вверх = 0) => button.шлю(t, {isPrimary: true, button: 0, pointerId: 7, clientX: 100 - влево, clientY: 100 - вверх, detail: 1});
  return {m, button, host, rec, ушло, ошибки, отклик, режимы, писари, палец, пустить: () => пустить && пустить(),
    вид: () => [button.dataset.mode, button.dataset.rec || '', button.getAttribute('aria-label')],
    выключено: () => потоки.map(p => p.д.map(t => t.стоп > 0)),
    доступы: () => LOG.filter(x => x[0] === 'доступ').map(x => x[1]), пределы: () => LOG.filter(x => x[0] === 'таймер' && x[1] >= 30000).map(x => x[1]),
    // касание: нажали, отпустили, следом пришёл click; удержание: нажали и держим
    async касание(){ палец('pointerdown'); await m.идти(90); палец('pointerup'); button.шлю('click', {detail: 1}); await миг(); },
    async удержать(ms = 300){ палец('pointerdown'); await m.идти(ms); },
    async отпустить(влево = 0, вверх = 0){ палец('pointerup', влево, вверх); button.шлю('click', {detail: 1}); await миг(); await миг(); }};
}
const бил = {};                                                            // что почувствовал палец: сценарий → удары
часть('касание', async () => { const s = запись(), шаг = [s.вид()];
  await s.касание(); шаг.push(s.вид()); await s.касание(); шаг.push(s.вид()); бил['касание'] = s.отклик;
  out['касание'] = [шаг, s.доступы().length, s.ушло.length]; });
часть('голосовое', async () => { const s = запись(); await s.удержать(); await s.m.идти(2000);
  const идёт = [s.вид()[1], s.писари.map(p => p.state)];
  await s.отпустить(); бил['удержал и отпустил'] = s.отклик;
  out['голосовое'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), идёт, ушло: s.ушло, ошибки: s.ошибки, выключено: s.выключено(),
    после: s.вид(), предел: s.пределы()}; });
часть('кружок', async () => { const s = запись(); await s.касание(); await s.удержать(); await s.m.идти(2000); await s.отпустить();
  out['кружок'] = {доступ: s.доступы(), поток: s.писари.map(p => p.settings), ушло: s.ушло, ошибки: s.ошибки, выключено: s.выключено(), предел: s.пределы()}; });
часть('кружок велик', async () => { const s = запись({вес: 11 * 1024 * 1024}); await s.касание(); await s.удержать(); await s.m.идти(2000); await s.отпустить();
  out['кружок велик'] = [s.ушло, s.ошибки, s.выключено()]; });
часть('уровень', async () => { const сила = {v: 0.003}, s = запись({сила}); await s.удержать(); await s.m.идти(400);
  const шаг = [s.button.style.props['--level']];
  for(const v of [0.3, 0.15, 0.003]){ сила.v = v; await s.m.идти(65); шаг.push(s.button.style.props['--level']); }
  await s.отпустить();
  out['уровень'] = [шаг, s.ушло.length, s.ошибки]; });
часть('коротко', async () => { const s = запись(); await s.удержать(); await s.m.идти(200); await s.отпустить();
  out['коротко'] = [s.ушло, s.ошибки, s.вид()[1], s.выключено()]; });
часть('влево', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); s.палец('pointermove', 80, 0); await миг();
  const сразу = [s.вид()[1], s.выключено()];
  await s.отпустить(80, 0); бил['отмена влево'] = s.отклик;
  out['влево'] = [сразу, s.ушло, s.ошибки]; });
часть('замок', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); s.палец('pointermove', 0, 60); await миг();
  const замок = [s.host.classList.contains('recLocked'), s.button.getAttribute('aria-label')];
  await s.отпустить(0, 60); await s.m.идти(3000);
  const держит = [s.писари.map(p => p.state), s.ушло.length];
  s.палец('pointerdown'); await s.отпустить(); бил['замок и отправка'] = s.отклик;
  out['замок'] = [замок, держит, s.ушло, s.выключено()]; });
часть('до разрешения', async () => { const s = запись({долго: true}); await s.удержать(); const спросили = s.доступы().length;
  await s.отпустить(); s.пустить(); await миг(); await миг(); бил['отпустил до разрешения'] = s.отклик;
  out['до разрешения'] = [спросили, s.выключено(), s.писари.length, s.ушло, s.ошибки, s.вид()[1]]; });
// Замок → пауза → снова → проверка → отправка из правки; пауза времени не пишет.
часть('пауза и правка', async () => { const s = запись(), $ = q => s.host.querySelector(q), всё = s.host.querySelector;
  s.host.querySelector = q => q === 'canvas' ? null : всё(q);              // ленты кадров у голосового нет
  s.m.ctx.Audio = class { constructor(){ this.paused = true; this.src = ''; this.readyState = 0; } play(){ this.paused = false; return Promise.resolve(); } pause(){ this.paused = true; } removeAttribute(){} load(){} };
  s.m.ctx.URL = {createObjectURL: () => 'blob:x', revokeObjectURL(){}};
  await s.удержать(); await s.m.идти(1000); s.палец('pointermove', 0, 60); await s.отпустить(0, 60);
  const п = s.писари[0]; п.pause = () => { п.state = 'paused'; }; п.resume = () => { п.state = 'recording'; };
  const шаг = []; $('.recPause').onclick(); шаг.push([п.state, s.режимы.at(-1)]); await s.m.идти(5000);
  $('.recPause').onclick(); шаг.push([п.state, s.режимы.at(-1)]); await s.m.идти(500);
  $('.recReview').onclick(); await миг(); await миг(); шаг.push([п.state, s.режимы.at(-1), s.ушло.length, s.выключено()]);
  s.button.шлю('click', {detail: 0}); await миг(); await миг();
  бил['замок, пауза, снова, проверка, отправка'] = s.отклик;
  out['пауза и правка'] = [шаг, s.ушло, s.ошибки, s.режимы.at(-1)]; });
часть('отказ', async () => { const s = запись({отказ: true}); await s.удержать(); await миг(); await миг();
  out['отказ'] = [s.ошибки, s.вид()[1]]; });
часть('нет устройств', async () => { const s = запись({безУстройств: true}); await s.удержать(); await миг(); const голос = s.ошибки.slice();
  await s.отпустить(); await s.касание(); await s.удержать(); await миг();
  out['нет устройств'] = [голос, s.ошибки.slice(голос.length)]; });
часть('выключена', async () => { const s = запись(); s.button.disabled = true;
  s.палец('pointerdown'); await s.m.идти(400); await s.отпустить();
  out['выключена'] = [s.вид()[0], s.доступы().length, s.button.захватов, s.rec.active()]; });
часть('брошена', async () => { const s = запись(); await s.удержать(); await s.m.идти(1000); const шла = s.rec.active(); s.rec.cancel(); await миг();
  out['брошена'] = [шла, s.rec.active(), s.ушло, s.выключено(), s.вид()[1]]; });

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
  const m = мир(), звуки = [], сказано = [], переходы = [], кончено = [], бары = [];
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
  const отклик = [], экран = {чат: null};
  m.ctx.slotOf = () => {};                                                // место под плеер — в проверке движений
  const уходит = []; m.ctx.twinOut = (el, куда, порознь) => { if(!el.hidden) уходит.push([куда, порознь]); };   // и как тает закрытое меню — тоже
  const {wirePlayback} = взять(m, D.связка + '\n' + D.плеер, ['wirePlayback']);
  const p = wirePlayback({root: узел('root'), signal: new AbortController().signal,
    service: {blob: () => нач.долго ? new Promise(r => { дай = r; }) : нач.сбой ? Promise.reject(Error('x')) : Promise.resolve('данные' in нач ? нач.данные : new Blob(['x']))},
    get: id => ({name: {u1: 'Артём', u2: 'Олеся'}[id] || '?'}), groupName: room => room === 'g' ? 'Смена B3' : '',
    duration: s => Math.floor(s / 60) + ':' + String(Math.floor(s % 60)).padStart(2, '0'),
    openRoom: () => экран.чат, canPlay: () => true, haptic: (...a) => отклик.push(a.join(':')), announce: t => сказано.push(t), jump: (room, id) => переходы.push([room, id]), finished: x => кончено.push(x.id),
    queue: () => [], gap: () => 100, bottom(){}});
  const bar = бары[0], $ = s => bar.querySelector(s);
  // Меню скорости — из разметки плеера: закрыто, в нём ползунок и список.
  const список = [...bar.html.matchAll(/<button type="button" value="([^"]+)">([^<]*)<\/button>/g)].map(x => [x[1], x[2]]);
  const кнопки = список.map(([v]) => { const b = узел('button'); b.value = v; b.matches = s => s === 'button'; return b; });
  $('.pbOptions').список.button = кнопки;
  $('.pbOptions').hidden = / class="pbOptions"[^>]* hidden>/.test(bar.html);
  const ползунок = (bar.html.match(/<input type="range" min="(\d+)" max="(\d+)" value="(\d+)" aria-label="Скорость воспроизведения">/) || []).slice(1).map(Number);
  const сообщение = (id, author = 'u1', file = {}) => ({id, author, file: {id: 'f' + id, voice: true, mime: 'audio/mp4', duration: 7, name: 'voice.m4a', ...file}});
  const КРУЖОК = {voice: false, round: true, mime: 'video/mp4', name: 'round.mp4'}, ПЕСНЯ = {voice: false, mime: 'audio/mpeg', name: 'Песня.mp3'};
  return {m, p, bar, $, уходит, отклик, экран, звуки, сказано, переходы, кончено, список, ползунок, кнопки, сообщение, КРУЖОК, ПЕСНЯ, Audio, дай: v => дай(v),
    подпись: () => [$('.pbCaption strong').textContent, $('.pbKind').textContent], линии: () => [$('.pbSeek').hidden, $('.pbTrack').hidden],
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
  out['подписи'] = вид;
  // тот же чат на экране: в личном имя прячется, в группе и у музыки — остаётся; вышли из чата — имя вернулось
  const свой = {}, где = () => [s.подпись(), s.bar.classList.contains('pbLocal')];
  s.экран.чат = 'd'; await s.p.audio('d', s.сообщение(8)); свой['личный'] = где(); s.экран.чат = null; s.p.refreshCaption(); свой['вышли в список'] = где();
  s.экран.чат = 'g'; s.p.refreshCaption(); свой['другой чат'] = где(); await s.p.audio('g', s.сообщение(9, 'u2')); свой['группа'] = где();
  s.экран.чат = 'd'; await s.p.audio('d', s.сообщение(10, 'u2', s.ПЕСНЯ)); свой['музыка'] = где();
  out['плеер и чат на экране'] = свой; });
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
  r['рассыпание не теряется, возврат через порог — да'] = await проба([[0, 'rigid'], [5, 'soft'], [95, 'medium'], [5, 'soft', .5]]);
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
  out['действия'] = Object.fromEntries([...['react', 'pin', 'pinRoom', 'muteRoom', 'archiveRoom', 'markRoom', 'decline', 'hideRoom', 'clearHistory', 'remove', 'leave', 'delete', 'deleteMany', 'direct', 'forward', 'join']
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
      db: {rooms: [{id: 'a'}, {id: 'b'}, {id: 'скрыт', hidden: true}]}, rec: {active: () => !!нач.запись}, marked: new Set(нач.выбраны || []),
      refresh: async () => { L.push('обновить'); const мой = ++c.sequence; if(обгон){ обгон--; c.sequence++; } await миг(); if(нач.сбой) throw Error('x'); if(мой !== c.sequence) return; if(нач.приедет) c.db.rooms.push({id: нач.приедет}); }, fail: зови('сбой'), announce: t => { L.push('«' + t + '»'); },
      cancelReference: зови('правка снята'), clearPick: зови('выбор снят'), setEditRooms: on => { L.push('отбор ' + on); }, closeOverlay: зови('лист'), bottom: зови('вниз'), readLast: зови('прочитано'),
      hub: {page: () => нач.вкладка || 'chats', showTab: t => { L.push('вкладка ' + t); }}, showRoom: x => { L.push('чат ' + x); c.id = x; }, folder: x => { L.push('архив ' + x); },
      host: {onChange: x => { L.push('страница ' + x.page); }}, get: () => ({role: 'owner'}), passage: {keep: зови('карточка')}});
    for(const [имя, дело] of [['folders', 'close'], ['themes', 'close'], ['callProfile', 'release'], ['profile', 'release'], ['groupProfile', 'release'], ['threadSearch', 'close']]) c[имя] = {[дело]: зови('', 'слой')};
    const {openChat} = взять(m, D.чат, ['openChat']), идёт = openChat(rid);
    if(ход) await ход(m, c, L); else await m.идти(100); await m.идти(4000); await идёт; const n = L.filter(x => x === 'слой').length; return [...L.filter(x => x !== 'слой'), n]; };
  r['из списка'] = await проба('b'); r['из другого чата'] = await проба('b', {чат: 'a'}); r['тот же чат'] = await проба('a', {чат: 'a'}); r['тот же, но открыты «Звонки»'] = await проба('a', {чат: 'a', вкладка: 'calls'});
  r['чат новый, на странице его ещё нет'] = await проба('н', {приедет: 'н'}); r['чата нет'] = await проба('х', {чат: 'a'}); r['чат скрыт'] = await проба('скрыт');
  r['чата нет, открыт архив'] = await проба('х', {архив: true}); r['чата нет и связи нет'] = await проба('х', {сбой: true});
  r['идёт запись'] = await проба('b', {чат: 'a', запись: true}); r['выбран файл'] = await проба('b', {чат: 'a', файл: {}}); r['идёт запись, чат тот же'] = await проба('a', {чат: 'a', запись: true});
  r['правка сообщения'] = await проба('b', {чат: 'a', правка: {}}); r['правка, чат тот же'] = await проба('a', {чат: 'a', правка: {}}); r['выбраны сообщения'] = await проба('b', {чат: 'a', выбраны: [1]}); r['отбор чатов'] = await проба('b', {отбор: true});
  r['дождался отправки'] = await проба('b', {чат: 'a', шлёт: true}, async (m, c, L) => { await m.идти(120); L.push('ушло'); c.sending = false; });
  r['раздел убран'] = await проба('b', {убран: true});
  r['ответ обогнали дважды'] = await проба('н', {приедет: 'н', обгон: 2}); r['обгоняют без конца'] = await проба('н', {приедет: 'н', обгон: 99});
  out['чат по номеру'] = r; });

// ── альбом: выбор, отправка, лента ───────────────────────────────────────
часть('альбом', async () => { const r = {}, фото = (n, type = 'image/png', size = 9) => Array.from({length: n}, (_, i) => ({name: 'ф' + (i + 1), type, size}));
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], поле = узел('.entry'), форма = узел('.compose'), чат = {id: 'a', messages: []}; let n = 0; поле.value = нач.текст || '';
    c.URL = {createObjectURL: f => 'blob:' + f.name, revokeObjectURL(){}};
    Object.assign(c, {m, sequence: 1, pendingSync: false, blobUrls: new Map(), paint(){}, refreshList(){}, remember(){}, msg: () => null, btn: () => '', ib: () => '',
      $: s => s === '.entry' ? поле : форма, $$: () => [], fileDraft: null, nonce: '', reply: нач.ответ || null, editing: null, sending: false, busy: false, destroyed: false, me: 'я', id: 'a', sceneGeneration: 1, sendOrigin: null,
      storage: new Map(), history: new Map(), room: () => чат, closeAttach(){}, announce: t => { L.push('«' + t + '»'); }, renderRef(){}, fit(){}, uid: () => 'имя' + ++n, haptic(){}, presence: {idle(){}},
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
    Object.assign(c, {$: s => s === '.entry' ? поле : форма, $$: () => [], root: корень, fileDraft: null, nonce: '', reply: null, editing: null, sending: false, busy: false, destroyed: false, me: 'я', id: 'a', sceneGeneration: 1,
      sendOrigin: null, sequence: 1, pendingSync: false, storage: new Map([['a', {text: 'черновик'}]]), history: new Map(), blobUrls: new Map(), landing: null, stopLanding(){},
      db: {rooms: [{id: 'a', messages: [{id: 5, author: 'он', text: 'было', ts: 1}]}, {id: 'b', messages: []}]}, room: () => c.db.rooms.find(x => x.id === c.id), msg: k => c.room().messages.find(x => x.id === +k),
      renderRef(){}, fit(){}, bottom(){}, paint(){ S.push('лента'); }, refreshList(){ S.push('список'); }, remember(){}, uid: () => 'имя' + ++n, haptic: k => { S.push(k); }, presence: {idle(){}}, rememberSend: () => null,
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
  const стол = (нач = {}) => { const m = мир(), css = {}, L = []; let верх = 100, низ = 65, отступ = 34, мерит = null, видит = null, теней = 0, разметка = '', y = 0;
    const число = k => parseFloat(css[k]) || 0, лента = {clientHeight: ВЫСОТА, get scrollHeight(){ return Math.max(ВЫСОТА, 2000 + число('--head') + число('--foot')); },
      get scrollTop(){ return y; }, set scrollTop(v){ y = Math.trunc(Math.max(0, Math.min(v, this.scrollHeight - ВЫСОТА))); }};
    const mid = {getBoundingClientRect: () => ({top: 10 + верх, bottom: ВЫСОТА - отступ - низ})}, тень = {set innerHTML(v){ разметка = v; }, querySelector: () => mid};
    const чат = {shadowRoot: null, attachShadow(){ теней++; return this.shadowRoot = тень; }, querySelector: () => нач.пусто ? null : лента, getBoundingClientRect: () => ({top: 0, bottom: ВЫСОТА}), style: {setProperty(k, v){ css[k] = v; L.push(k); }}};
    Object.assign(m.ctx, {ResizeObserver: class { constructor(f){ мерит = f; } observe(e){ видит = e; }}, getComputedStyle: () => ({paddingTop: '10px', paddingBottom: отступ + 'px'})});
    const {stretch} = взять(m, D.экран, ['stretch']), fit = stretch(чат);
    return {css, L, лента, чат, fit, stretch, мерит: () => мерит(), следит: () => видит === mid, теней: () => теней, разметка: () => [...разметка.matchAll(/part="(\w+)"|<(slot)>/g)].map(x => x[1] || x[2]),
      конец: () => лента.scrollHeight - ВЫСОТА - лента.scrollTop, верх: v => { верх = v; }, низ: v => { низ = v; }, отступ: v => { отступ = v; }}; };
  { const t = стол(); r['дерево'] = [t.разметка(), t.следит(), t.stretch(t.чат) === undefined, t.теней(), t.stretch(null) === undefined]; }
  { const t = стол(); t.лента.scrollTop = 1e9; t.fit(); const сразу = [t.css['--head'], t.css['--foot'], t.конец()]; t.низ(109); t.мерит(); const строка = [t.css['--foot'], t.конец()]; t.верх(146); t.мерит(); const n = t.L.length; t.мерит(); t.отступ(300); t.мерит(); r['у конца'] = [сразу, строка, [t.css['--head'], t.конец()], t.L.length - n]; }
  { const t = стол(); t.fit(); t.лента.scrollTop = 500; t.верх(146); t.мерит(); const закреп = t.лента.scrollTop; t.низ(109); t.мерит(); const поле = t.лента.scrollTop; for(let i = 1; i <= 10; i++){ t.верх(146 + i * .3); t.мерит(); } const доли = t.лента.scrollTop; for(let i = 9; i >= 0; i--){ t.верх(146 + i * .3); t.мерит(); } r['читают выше'] = [закреп, поле, доли, t.лента.scrollTop]; }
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
    c.URL = {createObjectURL: f => 'blob:' + f.name, revokeObjectURL(){}}; c.Image = function(){ const e = {decode: () => Promise.resolve()}; Object.defineProperty(e, 'src', {set(){ if(!нач.тянет) setImmediate(() => { e.naturalWidth = 3; e.naturalHeight = 4; e.onload(); }); }}); return e; };
    const host = нач.приложение === false ? {} : {tray: {open: (...a) => { S.push(['open', ...JSON.parse(JSON.stringify(a))]); }, place: a => { S.push(['place', {...a}]); }, close: () => { S.push('close'); }}};
    Object.assign(c, {$: s => ({'.plus': плюс, '.entry': поле, '.upload': выбор})[s] || null, $$: () => [], host, modal: нач.окно || '', editing: нач.правка || null, rec: {active: () => !!нач.запись}, id: 'a', me: 'я', destroyed: false, reply: null, nonce: '', fileDraft: null, sendOrigin: null, sending: false, storage: new Map(), blobUrls: new Map(),
      getComputedStyle: () => ({getPropertyValue: k => k === '--pane-solid' ? ' #242328' : '', color: 'rgb(251, 250, 255)'}), fit: () => { S.push('поле'); }, remember: () => { S.push('черновик'); }, announce: t => { S.push('«' + t + '»'); }, haptic(){}, presence: {idle(){}}, renderRef(){}, paint(){}, bottom(){}, refreshList(){}, uid: () => 'имя', type: f => f.mime.split('/')[0],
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
  out['скрепка в приложении'] = r; });

// ── лента по строкам: узлы настоящие ровно настолько, насколько их касается lay ──
class Узел {
  constructor(tag){ this.tag = tag; this.род = null; this.дети = []; this.a = {}; this.движения = []; const a = this.a;
    this.dataset = new Proxy({}, {get: (_, k) => a['data-' + k], set: (_, k, v) => { a['data-' + k] = String(v); return true; }}); }
  get className(){ return this.a.class || ''; } set className(v){ this.a.class = v; }
  get classList(){ const s = () => new Set(this.className.split(/\s+/).filter(Boolean)); return {contains: x => s().has(x), add: x => { this.className = [...s().add(x)].join(' '); }, remove: x => { const t = s(); t.delete(x); this.className = [...t].join(' '); }, toggle: (x, on) => { const t = s(); on ? t.add(x) : t.delete(x); this.className = [...t].join(' '); }}; }
  get children(){ return this.дети.slice(); } get childNodes(){ return this.дети.slice(); } get firstChild(){ return this.дети[0] || null; } get firstElementChild(){ return this.дети[0] || null; }
  get nextSibling(){ const д = this.род && this.род.дети; return д ? д[д.indexOf(this) + 1] || null : null; }
  remove(){ if(this.род){ this.род.дети.splice(this.род.дети.indexOf(this), 1); this.род = null; } }
  insertBefore(n, at){ n.remove(); this.дети.splice(at ? this.дети.indexOf(at) : this.дети.length, 0, n); n.род = this; return n; }
  before(...ns){ for(const n of ns) this.род.insertBefore(n, this); } replaceWith(n){ this.before(n); this.remove(); } append(...ns){ for(const n of ns) this.insertBefore(n, null); }
  getAttribute(k){ return k in this.a ? this.a[k] : null; } setAttribute(k, v){ this.a[k] = String(v); } get attributes(){ return Object.entries(this.a).map(([name, value]) => ({name, value})); } get parentElement(){ return this.род; }
  getAnimations(){ return this.движения.slice(); }
  animate(кадры, как){ const x = движение(как.id, кадры, как); this.движения.push(x); return x; }
  querySelectorAll(s){ const всё = [], идти = n => { for(const d of n.дети){ if(s === 'img[data-img]' ? d.tag === 'img' && 'data-img' in d.a : s[0] === '.' ? d.classList.contains(s.slice(1)) : d.tag === s) всё.push(d); идти(d); } }; идти(this); return всё; }
  querySelector(s){ return this.querySelectorAll(s)[0] || null; }
  set innerHTML(html){ for(const d of this.дети) d.род = null; this.дети = []; let где = this;
    for(const [, конец, tag, attrs] of html.matchAll(/<(\/?)(\w+)([^>]*)>/g)){ if(конец){ где = где.род; continue; }
      const d = new Узел(tag); for(const [, k, v] of attrs.matchAll(/([\w-]+)="([^"]*)"/g)) d.a[k] = v; где.insertBefore(d, null); if(tag !== 'img') где = d; } }
}
const движение = (id, кадры = [], как = {}) => ({id, снято: false, currentTime: 0, finished: new Promise(() => {}), cancel(){ this.снято = true; }, effect: {getKeyframes: () => кадры, getTiming: () => ({duration: как.duration || 400})}, кадры, как});
часть('лента по строкам', async () => { const r = {};
  const стол = () => { const m = мир(), c = m.ctx, S = [], feed = new Узел('div');
    m.документ.createElement = tag => new Узел(tag); c.landing = null;
    Object.assign(c, {$: (s, где) => где.querySelector(s), $$: (s, где) => где.querySelectorAll(s), stopLanding(){ S.push('полёт остановлен'); c.landing = null; }, me: 'я', id: 'a', destroyed: false, motion(){}, host: {rise: {meet: f => { т.встреч += f === feed; }}}});
    const т = {c, S, feed, встреч: 0, ...взять(m, D.письма + ';const несвежая=()=>stale;', ['lay', 'landed', 'aloft', 'несвежая'])}; т.ключи = () => feed.children.map(n => n._key || n.className); return т; };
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
  { const t = стол(); t.lay(t.feed, [строка(7, '', фото(7, 8))], true); const было = t.feed.children[0].querySelectorAll('img[data-img]'); было[1].a.src = 'blob:8'; t.lay(t.feed, [строка(7, 'сердечко', фото(7, 8))], false, false); r['поставили сердечко'] = t.feed.children[0].querySelectorAll('img[data-img]').map((n, i) => [n === было[i], n.a.src || '']); }
  { const t = стол(); t.lay(t.feed, [строка('n5', '', фото('n5', 'n5_1', 'n5_2'))], true); t.feed.children[0].querySelectorAll('img[data-img]').forEach(i => { i.a.src = 'x'; }); t.landed.set('m7', 'mn5'); t.lay(t.feed, [строка(7, '', фото(7, 8))], false, false); r['доехало не столько'] = t.feed.children[0].querySelectorAll('img[data-img]').map(n => n.a.src || ''); }
  { const t = стол(); t.lay(t.feed, [строка(1), строка(2)], true); t.S.length = 0; const a = движение('history-rise'), b = движение('message-arrive'), c = движение('другое'); t.feed.children[0].движения.push(a, c); t.feed.children[1].движения.push(b);
    t.lay(t.feed, [строка(1), строка(2, 'прочитано')], false, false); const тихо = [a.снято, t.S.length]; t.lay(t.feed, [строка(1), строка(2, 'прочитано'), строка(3)], false, true); r['новое появляется — прежнее движение кончено'] = [тихо, a.снято, t.feed.children[1].движения.map(x => x.снято), c.снято, t.S]; }
  { const t = стол(); t.lay(t.feed, [строка(1), строка(2)], true); const [, летит] = t.feed.children; t.aloft.add(летит); t.lay(t.feed, [строка(1, 'прочитано'), строка(2, 'прочитано')], false, false);
    const пока = [t.feed.children[1] === летит, t.несвежая(), t.feed.children[0].a.title, t.feed.children[1].a.title]; t.aloft.delete(летит); t.lay(t.feed, [строка(1, 'прочитано'), строка(2, 'прочитано')], false, false); r['строка в полёте'] = [пока, t.feed.children[1].a.title, t.встреч]; }
  { const круг = (k, ...ещё) => ['m' + k, '<div class="line" data-mid="' + k + '"><div class="bub"><p class="quote"></p><div class="roundBox"><button class="roundNote" data-note="' + k + '" title="' + k + '"><video></video></button>' + ещё.map(x => '<i class="' + x + '"></i>').join('') + '</div><time class="t' + k + '"></time></div></div>'];
    const t = стол(); t.lay(t.feed, [строка(1), круг('v3', 'roundTime', 'tmStop')], true); const ряд = t.feed.children[1], узел = ряд.querySelector('.roundNote'), ролик = ряд.querySelector('video'); ряд.classList.add('roundLanding'); t.landed.set('m70', 'mv3');
    t.lay(t.feed, [строка(1), круг(70, 'letters', 'roundTime')], false, false); const стало = t.feed.children[1], box = стало.querySelector('.roundBox');
    r['кружок доехал'] = [стало === ряд, стало.querySelector('.roundNote') === узел && узел.querySelector('video') === ролик, [узел.a['data-note'], узел.a.title, стало.a['data-mid']], box.children.map(x => x.className), стало.querySelector('.bub').children.map(x => x.className), стало.classList.contains('roundLanding'), t.ключи()];
    t.lay(t.feed, [строка(1), круг(70, 'letters', 'roundTime', 'сердечко')], false, false); r['у кружка сменилась реакция'] = [t.feed.children[1] === ряд, t.feed.children[1].querySelectorAll('.сердечко').length]; }
  out['лента'] = r; });

// ── рассыпание: снимок и сдвиг строк ──
часть('рассыпание', async () => { const m = мир(), холсты = []; m.документ.createElement = tag => { const e = узел(tag); e.getContext = () => ({drawImage: (el, ...a) => { холсты.push([e.width, e.height, a.map(x => Math.round(x))]); }}); return e; };
  const {dustSample, dustShift} = взять(m, D.рассыпание, ['dustSample', 'dustShift']);
  dustSample({naturalWidth: 4000, naturalHeight: 3000}, {w: 100, h: 100}, 2); dustSample({width: 480, height: 480}, {w: 200, h: 200}, 2);
  const ряд = (...xs) => xs.map(([mid, top, text]) => ({dataset: mid ? {mid: String(mid)} : {}, textContent: text || '', getBoundingClientRect: () => ({top})})), сдвиг = (rows, было) => dustShift(rows, new Map(было)).map(x => x[1]);
  out['рассыпание'] = [холсты, сдвиг(ряд([1, 10], [2, 140], [3, 180], [4, 300], [5, 340]), [[2, 100], [4, 300]]), сдвиг(ряд(['', 140, 'Сегодня'], [7, 180]), [['Сегодня', 100], [7, 140]]), сдвиг(ряд([1, 10], [2, 50]), [])]; });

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

// ── удаление у всех и рассыпание ──
часть('удаление', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], S = new Map(); let K = []; for(let i = 1; i <= 12; i++) S.set(i, {id: i, author: i === 9 ? 'он' : 'я', deleted: false});
    const ряд = узел('ряд'), лист = узел('лист');
    Object.assign(c, {id: 'a', me: 'я', modal: '', destroyed: false, sceneGeneration: 1, marked: new Set(нач.выбраны || []), msg: k => S.get(+k), closeOverlay(){ c.modal = ''; L.push('лист закрыт'); }, announce: t => { L.push('«' + t + '»'); },
      btn: (act, label, text, cl) => { K.push([cl, act, label]); return ''; }, dialog: (вид, имя) => { c.modal = вид; L.push(имя); }, haptic: k => { L.push(k); }, focusedNode: () => null, motion(){}, clearPick(){},
      $: s => s.startsWith('.feed [data-mid') ? (нач.альбом ? ряд : null) : лист, $$: () => (нач.альбом || []).map(k => ({dataset: {img: String(k)}})),
      dissolve: {capture: (f, ids) => { L.push('снимок ' + ids); return ids.join(); }, play: x => { L.push('рассыпать ' + x); }},
      act: async (op, x) => { const ids = [...(x.ids || [x.id])]; L.push(op + ' ' + ids + ', своих ' + t.localRemovals.size); if(нач.отказ) return {ok: false}; for(const k of ids) S.get(k).deleted = true; return {ok: true}; }});
    const t = {c, L, S, кнопки: () => K, ...взять(m, D.удаление, ['askErase', 'confirmErase', 'localRemovals'])};
    t.да = () => { const b = узел('b'); b.dataset.action = (K[0] || [])[1]; b.closest = () => лист; return t.confirmErase(b); };
    return t; };
  { const t = стол(); t.askErase(1); r['вопрос'] = [t.L.slice(), t.кнопки()]; await t.да(); r['одно'] = [t.L.slice(2), t.localRemovals.size]; }
  r['сколько'] = [[1], [1, 2, 3], [1, 2, 3, 4, 5]].map(выбраны => { const t = стол({выбраны}); t.askErase(); return t.L[0]; });
  { const t = стол({выбраны: [1, 2, 3]}); t.askErase(); await t.да(); r['несколько'] = t.L.slice(2); }
  { const t = стол({альбом: [4, 5, 6, 7]}); t.askErase(5); await t.да(); r['альбом'] = t.L; }
  { const t = стол({выбраны: [8, 9]}); t.askErase(); t.askErase(9); r['чужое'] = t.L; }
  { const t = стол({отказ: true}); t.askErase(1); await t.да(); r['сервер отказал'] = [t.L.slice(2), t.localRemovals.size]; }
  { const t = стол({выбраны: [1, 2]}); t.askErase(); t.S.get(2).deleted = true; await t.да(); const u = стол(); u.askErase(1); u.c.id = 'b'; await u.да(); r['список сменился'] = [t.L.slice(2), u.L.slice(2)]; }
  const чужое = (нач = {}) => { const m = мир(), L = [], c = m.ctx; m.документ.hidden = !!нач.спрятана;
    Object.assign(c, {room: () => ({}), reset: false, recent: {id: 'a'}, id: 'a', modal: нач.лист || '', leaving: false, profile: {active: () => !!нач.профиль}, themes: {active: () => false}, reduced: () => false, hub: {page: () => нач.вкладка || 'chats'},
      messages: () => [{id: 1, deleted: true}, {id: 2, deleted: true}, {id: 3}, {id: 4, deleted: true}], localRemovals: new Set([2]), $: () => null, $$: () => [1, 2, 3].map(k => ({dataset: {mid: String(k)}})), dissolve: {capture: (f, ids) => { L.push([...ids]); return 'снимок'; }}});
    return [взять(m, 'function чужое(){\n' + D.чужое + '\nreturn remote}', ['чужое']).чужое() || null, L]; };
  r['удалил другой'] = чужое(); r['удалил другой, а чата не видно'] = [чужое({спрятана: true}), чужое({лист: 'media'}), чужое({профиль: true}), чужое({вкладка: 'calls'})].map(x => x[1].length);
  out['удаление'] = r; });

// ── запись без ожидания: голосовое и кружок стоят в ленте раньше, чем загрузятся, а в приложении — раньше, чем записан файл ──
часть('запись без ожидания', async () => { const r = {};
  const стол = (нач = {}) => { const m = мир(), c = m.ctx, L = [], удары = [], лента = узел('.feed'), грузят = [], ряд = узел('ряд'), кольцо = узел('кольцо'); let n = 0, ссылок = 0;
    Object.assign(c, {$: (s, el) => s === '.feed' ? лента : /^\.feed \[data-mid="v\d+"\]$/.test(s) ? ряд : /\.tmRing$/.test(s) ? кольцо : null, $$: () => [], destroyed: false, me: 'я', id: 'a', reply: нач.ответ || null, room: () => комната(c.id), msg: () => null, uid: () => 'имя' + ++n, announce: t => { L.push('«' + t + '»'); },
      roundFlight: null, sendOrigin: null, stopRoundFlight(){}, alignRoundFlight(){}, remember(){}, renderRef(){}, fit(){}, bottom(){}, refreshList(){}, paint(){ t.видели.push([c.sendOrigin ? 'с полётом' : 'тихо', ...вид()]); }, reduced: () => !!нач.тихо, motion(){}, haptic: k => { удары.push(k); },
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

// ── просмотр фото ──
часть('просмотр фото', async () => { const r = {};
  const сцена = (index = 1, нач = {}) => { const m = мир(), c = m.ctx, L = [], грузим = [], сохранил = [], карты = [], stage = узел('stage'), root = узел('root'); let закрыто = 0; stage.clientWidth = 400; stage.clientHeight = 800;
    const лента = stage.querySelector('.pvRail'), deck = stage.querySelector('.pvDeck'), view = stage.querySelector('.pvViewer'); лента.append = x => { лента.children.push(x); }; лента.querySelector = s => лента.children.find(x => String(x.dataset.pvIndex) === s.match(/"(\d+)"/)[1]) || null;
    c.Image = function(){ const i = Object.assign(узел('img'), {naturalWidth: 100, naturalHeight: 100}); карты.push(i); return i; }; c.ResizeObserver = class { observe(){} disconnect(){} }; c.бей = k => { L.push(k || 'selection'); };
    const v = взять(m, D.отклик + '\nFEEL=(...a)=>бей(...a);\n' + D.просмотр, ['wirePhotoViewer']).wirePhotoViewer({root, signal: new AbortController().signal, icon: g => g, esc, motion: () => null, reduced: () => true,
      load: async x => { грузим.push(x.id); return 'blob:' + x.id; }, save: async x => { if(нач.сбой) throw Error('x'); сохранил.push(x.id); }, close: () => { закрыто++; }});
    v.open({stage, index, items: [1, 2, 3, 4].map(id => ({id, file: {name: 'ф' + id}, name: 'Имя' + id, date: 'день ' + id, caption: id === 2 ? 'подпись' : ''}))});
    let время = 0; const палец = async (точки, шаг = 200) => { const e = ([x, y]) => ({button: 0, pointerId: 1, clientX: x, clientY: y, timeStamp: время += шаг});
      deck.шлю('pointerdown', e(точки[0])); for(const p of точки.slice(1)) deck.шлю('pointermove', e(p)); deck.шлю('pointerup', e(точки.at(-1))); await миг(); };
    const $ = s => stage.querySelector(s), нажать = async (pv, i) => { view.шлю('click', {target: {closest: () => ({hasAttribute: k => i !== undefined && k === 'data-pv-index', dataset: i !== undefined ? {pvIndex: String(i)} : {pv}})}}); await миг(); await миг(); };
    return {m, L, грузим, сохранил, deck, $, палец, нажать, карты, лента, закрыто: () => закрыто, счёт: () => $('.pvCount').textContent}; };
  { const s = сцена(); await миг(); await миг(); r['открыли'] = [s.счёт(), s.$('.pvBy strong').textContent, s.$('.pvBy small').textContent, s.$('.pvCaption').textContent, s.$('.pvPrev').hidden, s.$('.pvNext').hidden, s.лента.children.map(x => x.getAttribute('aria-current')), s.грузим.slice().sort()];
    await s.нажать('Save'); await s.нажать('', 3); r['лента и сохранение'] = [s.сохранил, s.счёт(), s.$('.pvNext').hidden, s.L, s.$('.pvCaption').hidden]; await s.нажать('Next'); await s.нажать('Prev'); r['кнопки'] = s.счёт(); }
  { const s = сцена(), ход = []; for(const dx of [-60, -100, 100, 300, 300]){ await s.палец([[200, 400], [200 + dx / 2, 400], [200 + dx, 400]]); ход.push(s.счёт()[0]); } r['свайп вбок'] = [ход, s.закрыто()]; }
  { const s = сцена(); await s.палец([[200, 100], [200, 200], [200, 280]]); const рано = s.закрыто(); await s.палец([[200, 100], [200, 250], [200, 320]]); r['свайп вниз'] = [рано, s.закрыто(), s.L]; }
  { const s = сцена(); s.карты[0].onload(); await s.палец([[200, 400]], 10); await s.палец([[204, 402]], 10); const крупно = s.deck.classList.contains('pvZoomed'); await s.палец([[200, 400], [100, 400], [20, 400]]); const сдвиг = s.счёт(); await s.m.идти(300);
    await s.палец([[200, 400]], 10); await s.палец([[204, 402]], 10); r['двойное касание'] = [крупно, сдвиг, s.deck.classList.contains('pvZoomed')]; }
  { const s = сцена(); await s.палец([[200, 400]], 10); const сразу = !!s.$('.pvChrome').inert; await s.m.идти(300); r['одно касание прячет кнопки'] = [сразу, s.$('.pvChrome').inert]; }
  { const s = сцена(1, {сбой: true}); await s.нажать('Save'); r['не сохранилось'] = [s.$('.pvFeedback').textContent, s.L]; }
  out['просмотр фото'] = r; });

// ── папки листаются с середины строки ──
часть('папки', async () => { const m = мир(), rows = {getBoundingClientRect: () => ({left: 20, width: 400})}, с = (x, chat, папок = 1) => { Object.assign(m.ctx, {rows, ready: () => true, folders: () => Array(папок).fill({id: 'ф'}), clearTurn(){}, rails: {close(){}}, version: () => 1, selected: 'all', turn: null}); return pager.start({scroll: rows, startX: 20 + x, chat}); };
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
    ms = [m.start() for m in re.finditer(r"^" + re.escape(начало), src, re.M)]
    if len(ms) != 1:
        raise ValueError(f"«{начало}» встречается {len(ms)} раз")
    return src[ms[0]:src.index(конец, ms[0]) + len(конец)]


def ПИСЬМА(код):
    """Отправка без ожидания целиком (team_ui/letters.js внутри модуля) и её кнопки."""
    return (код[код.index(" const unsent=new Map()"):код.index(" async function submit(){")] + "async function письмо(a,k){switch(a){\n"
            + кусок(код, "   case 'retryText':case 'dropText':{", "\n   }\n") + "}}\n")


def работа(eq, тексты):
    код, связь = тексты["код"], тексты["связка"]
    try:
        вход = {
            "связка": "\n".join(["let FEEL=()=>{}\n", кусок(связь, "const HUSH=(()=>{", "\n})()\n"), кусок(связь, "function wakePlayer("),
                                 кусок(связь, "async function copyOut("), кусок(связь, "function openOut(")]),
            "ссылки": "\n".join(кусок(код, имя) for имя in ("function* messageURLs(", "function messageLinks(", "function messageText(")),
            "буфер": кусок(код, "function wireClipboard("),
            "запись": кусок(код, "function wireRecorder("),
            "вывоз": кусок(код, "async function exportRecording("),
            "плеер": кусок(код, "function wirePlayback("),
            "раздел": связь[связь.index("let SHADOW=null"):связь.index("// Ссылка на скачивание в телеграме")] + связь[связь.index("//==[after]"):],
            "отклик": связь[связь.index("let FEEL="):связь.index("// Двадцатая доля секунды тишины")],
            "чат": кусок(код, " async function openChat(rid){", "\n }\n"),
            "альбом": "".join(кусок(код, имя, "\n }\n") for имя in (" function choosePhotos(files){", " function dropPhoto(index){", " function choose(f,voice=false,", " function albumRows(visible){",
                                                                " function mosaic(photos){", " async function submit(){")) + ПИСЬМА(код),
            "письма": кусок(код, " async function submit(){", "\n }\n") + ПИСЬМА(код) + кусок(код, " const latest=r=>", "\n") + "const CLOCK='[часы]',FAILED='[не ушло]';\n"
                      + кусок(код, " const tick=(r,m)=>", "\n"),
            "рассыпание": кусок(связь, "function dustSample(", "\n}\n") + кусок(связь, "function dustShift(", "\n}\n"),
            "экран": кусок(связь, "function stretch(") + кусок(связь, "function openPart("),
            "лоток": кусок(связь, "function trayOf("),
            "место": кусок(код, " function placePhoto(img,url){", "\n }\n"),
            "папки": код[код.index(" function release(){\n   session?.abort();session=null;editor=null\n"):код.index(" function layer(type,html='',anchor){")]
                     + кусок(код, " function dispatch(key,b){", "\n }\n") + кусок(код, " function edit(f,mode){", "\n }\n"),
            "скрепка": кусок(код, " function closeAttach(){", "\n") + кусок(код, " function openAttach(){", "\n }\n") + "function пункт(a){switch(a){\n"
                       + кусок(код, "   case 'photos':case 'docs':case 'camera':case 'audioFile':{", "\n   }\n") + "}}\n",
            "удаление": кусок(код, " function albumIds(mid){", "\n }\n") + кусок(код, " let eraseIntent=null", "\n const localRemovals=new Set()\n")
                        + кусок(код, " async function erase(ids,bulk=false){", "\n }\n"),
            "чужое": кусок(код, "    let remote\n", "   validatePlayback()\n").replace("   validatePlayback()\n", ""),
            "очередь": кусок(код, " const outbox=new Map()", "\n   return item\n }\n") + ПИСЬМА(код) + "async function кнопка(a,k){switch(a){\n"
                       + кусок(код, "   case 'retryRecord':case 'dropRecord':case 'stopRecord':{", "\n   }\n") + "}}\n",
            "просмотр": кусок(код, "function wirePhotoViewer("),
            "листание": "const pager={\n" + кусок(код, "   start(d){\n     if(d.scroll!==rows", "\n   },\n") + "}\n",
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
    eq("Д11 короткое касание меняет микрофон и кружок: ничего не пишет и доступ не спрашивает", o["касание"],
       [[["voice", "", ГОЛОС], ["round", "", КРУГ], ["voice", "", ГОЛОС]], 0, 0])
    г = Пусто(o["голосовое"] or {})
    eq("Д12 голосовое по удержанию: микрофон как есть — без самоусиления, шумоподавления и эхоподавления", г["доступ"], [{"audio": звук, "video": False}])
    eq("Д13 голосовое пишется на 128 кбит/с", г["поток"], [{"mimeType": "audio/webm;codecs=opus", "audioBitsPerSecond": 128000}])
    eq("Д14 палец убран — голосовое ушло, микрофон выключен, кнопка прежняя", [г["идёт"], г["ушло"], г["ошибки"], г["выключено"], г["после"]],
       [["recording", ["recording"]], [["voice.webm", "audio/webm", 2.02, False]], [], [[True]], ["voice", "", ГОЛОС]])
    eq("Д15 голосовое — не дольше двух минут", г["предел"], [120000])
    к = Пусто(o["кружок"] or {})
    eq("Д16 кружок по удержанию: камера на себя, квадрат 480, звук — как у голосового", к["доступ"],
       [{"audio": звук, "video": {"facingMode": {"ideal": "user"}, "width": {"ideal": 480}, "height": {"ideal": 480}, "aspectRatio": {"ideal": 1},
                                  "frameRate": {"ideal": 24, "max": 30}}}])
    eq("Д17 кружок: 64 кбит/с звука и 0,9 Мбит/с картинки — минута проходит в десять мегабайт", к["поток"],
       [{"mimeType": "video/webm;codecs=vp8,opus", "audioBitsPerSecond": 64000, "videoBitsPerSecond": 900000}])
    eq("Д18 палец убран — ушёл кружок, камера и микрофон выключены", [к["ушло"], к["ошибки"], к["выключено"]],
       [[["round.webm", "video/webm", 2.02, True]], [], [[True, True]]])
    eq("Д19 кружок — не дольше минуты", к["предел"], [60000])
    eq("Д20 кружок больше десяти мегабайт не уходит: сказано словами, камера выключена", o["кружок велик"],
       [[], ["Видео больше 10 МБ. Запишите более короткий ролик."], [[True, True]]])
    eq("Д21 уровень на кнопке: тихая речь видна, громкое — в полный рост, дальше — от самого громкого за запись", o["уровень"],
       [["0.69", "1.00", "0.82", "0.10"], 1, []])
    eq("Д22 короче трети секунды — ничего не уходит, ошибки нет, микрофон выключен", o["коротко"], [[], [], "", [[True]]])
    eq("Д23 влево — отмена: запись брошена сразу, микрофон выключен", o["влево"], [["", [[True]]], [], []])
    eq("Д24 вверх — замок: палец убран, запись идёт; нажатие отправляет", o["замок"],
       [[True, "Отправить голосовое"], [["recording"], 0], [["voice.webm", "audio/webm", 4.02, False]], [[True]]])
    eq("Д25 палец убрали раньше разрешения — микрофон включённым не остаётся", o["до разрешения"], [1, [[True]], 0, [], [], ""])
    eq("Д26 в доступе отказано — сказано, где разрешить", o["отказ"], [["Разрешите доступ к микрофону в настройках устройства."], ""])
    eq("Д27 нет микрофона и камеры — слова без совета открыть по HTTPS", o["нет устройств"],
       [["Микрофон недоступен. Прикрепите аудиофайл."], ["Камера недоступна."]])
    eq("Д28 кнопка выключена на время разговора: не пишет, режим не меняет, палец не держит", o["выключена"], ["voice", 0, 0, False])
    eq("Д29 раздел закрыли — запись брошена, микрофон выключен", o["брошена"], [True, False, [], [[True]], ""])

    eq("Д51 пауза времени не пишет, «проверка» останавливает и выключает микрофон, отправка из неё уходит", o["пауза и правка"],
       [[["paused", "paused"], ["recording", "recording"], ["inactive", "preview", 0, [[True]]]], [["voice.webm", "audio/webm", 1.52, False]], [], "idle"])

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
    ГОЛОСОВОЕ, свой = ["Артём", "Голосовое сообщение"], o["плеер и чат на экране"] or {}
    eq("Д52 в своём личном чате у плеера только вид записи; в списке, другом чате, группе и у музыки — с именем", свой,
       {"личный": [ГОЛОСОВОЕ, True], "вышли в список": [ГОЛОСОВОЕ, False], "другой чат": [ГОЛОСОВОЕ, False],
        "группа": [["Олеся", "Голосовое сообщение"], False], "музыка": [["Песня", "Олеся"], False]})
    eq("Д39 скорость касанием: 1× → 1.5× → 2× → 1×; следующее голосовое — с выбранной, музыка — с обычной", o["скорость"],
       [["1×", "1.5×", "2×", "1×", "1.5×"], [1.5, 1.5, "1.5×"], 1, 1.5])
    мс = Пусто(o["меню скорости"] or {})
    eq("Д40 удержание скорости открывает меню, и оно остаётся, когда палец убран", мс["шаг"], [True, True, False, False])
    eq("Д41 в меню — ползунок от 0.2× до 2.5× и список «0.5× · Обычная · 1.5× · 2×»", [мс["ползунок"], мс["края"], мс["список"]],
       [[2, 25, 10], ["2.5×", "0.2×"], [["0.5", "0.5×"], ["1", "Обычная"], ["1.5", "1.5×"], ["2", "2×"]]])
    eq("Д42 выбрали скорость в списке — она стоит, отмечена, меню закрыто", мс["выбор"], ["1.5×", True, ["false", "false", "true", "false"]])
    eq("Д42а закрытое меню скорости тает, открытое — нет", мс["уходит"], [["translateY(-5px) scale(.92)", True]])
    eq("Д43 плеер: переход к сообщению, пауза и снова звук; закрыли — звук остановлен, плеера нет", o["управление"],
       [[["d", 1]], True, False, True, True, [1], None])
    eq("Д44 доиграло — плеер закрылся сам: и кружок, вставший в конце, и голосовое", o["доиграло"], [False, True, [4], True, [1]])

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

    # отклик: что почувствовал палец
    бил = Пусто(o["бил"] or {})
    eq("Д53 запись: касание — light; удержал — medium, ушло — light; влево — warning; вверх — rigid", [бил[k] for k in (
        "касание", "удержал и отпустил", "отмена влево", "замок и отправка", "отпустил до разрешения")],
       [["light", "light"], ["medium", "light"], ["medium", "warning"], ["medium", "rigid", "light"], ["medium"]])
    eq("Д54 запись: пауза, снова, проверка и отправка — по одному light", бил["замок, пауза, снова, проверка, отправка"], ["medium", "rigid"] + ["light"] * 4)
    eq("Д55 скорость: касание, насечка ползунка и выбор — selection, меню по удержанию — medium",
       [бил["скорость касанием"], бил["меню скорости: удержал, две насечки, выбрал"]], [[""] * 4, ["medium", "", "", ""]])
    отк = Пусто(o["отклик раздела"] or {})
    eq("Д56 отклик уходит странице видом и силой; без вида — selection", отк["вид и сила"], ["medium @0", "soft:0.5 @50", "selection @100"])
    eq("Д57 не чаще раза в сорок миллисекунд", отк["чаще сорока миллисекунд"], ["light @0", "rigid @40"])
    eq("Д58 успех, отказ и предупреждение не теряются: придут сразу за окном", отк["итог не теряется"],
       ["light @0", "success @41", "rigid @100", "error @141", "light @200", "warning @241"])
    eq("Д59 начало рассыпания тоже не теряется, а мягкий удар обратно через порог — может", отк["рассыпание не теряется, возврат через порог — да"],
       ["rigid @0", "soft @41", "medium @100"])
    eq("Д60 один и тот же вид подряд — один удар; страницы не видно — ни одного", [отк["тот же вид подряд"], отк["страницы не видно"]], [["error @0"], []])
    eq("Д61 чужое сообщение, звонок и конец разговора раздел не бьют; раздел убран — тоже тихо; скопировал — success",
       [отк["чужие события"], отк["раздел убран"], отк["скопировано"]], [0, 0, ["success"]])
    eq("Д62 порог жеста: один удар в миг перехода, обратно — мягче, на самой границе не дребезжит", o["порог"],
       [["60 medium", "56 soft:0.5", "60 medium"], ["72 light"]])
    eq("Д63 действие с чатом: лёгкое бьёт сразу, необратимое — жёстче, остальное — когда сервер подтвердил; удаление бьёт в своём окне", o["действия"],
       {**{к: "сразу light" for к in ("react", "pin", "pinRoom", "muteRoom", "archiveRoom", "markRoom", "decline", "roomsAction: в архив")},
        **{к: "сразу rigid" for к in ("hideRoom", "clearHistory", "remove", "leave", "roomsAction: удалить")},
        **{к: "" for к in ("delete", "deleteMany", "direct")}, "forward": "потом success", "join": "потом success"})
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
    eq("Д90 удаление — вопрос с двумя кнопками, красная названа целиком", у["вопрос"], [["Удалить сообщение у всех", "warning"],
       [["glass eraseDestructive", "removeMsg:1", "Удалить сообщение у всех"], ["glass eraseCancel", "close", "Отмена"]]])
    eq("Д91 на кнопке — сколько и чего", [у["сколько"], (у["альбом"] or [""])[0]],
       [["Удалить сообщение у всех", "Удалить 3 сообщения у всех", "Удалить 5 сообщений у всех"], "Удалить альбом у всех"])
    eq("Д92 подтвердил — снимок, запрос, и рассыпается один раз", [у["одно"], у["несколько"]], [
        [["rigid", "снимок 1", "delete 1, своих 1", "soft", "рассыпать 1"], 0], ["rigid", "снимок 1,2,3", "deleteMany 1,2,3, своих 3", "soft", "рассыпать 1,2,3"]])
    eq("Д93 альбом удаляется весь, с какого фото ни начни", (у["альбом"] or [])[2:], ["rigid", "снимок 4,5,6,7", "deleteMany 4,5,6,7, своих 4", "soft", "рассыпать 4,5,6,7"])
    eq("Д94 чужое не удалить; сервер отказал — ничего не рассыпается", [у["чужое"], у["сервер отказал"]], [[], [["rigid", "снимок 1", "delete 1, своих 1"], 0]])
    eq("Д95 пока думал, список или чат сменился — ничего не удалено, сказано словами", у["список сменился"], [["лист закрыт", "«Список сообщений изменился. Выберите сообщения ещё раз.»"]] * 2)
    eq("Д96 удалил другой — рассыпается то, что было на экране; своё второй раз — нет", у["удалил другой"], ["снимок", [[1]]])
    eq("Д97 чата не видно — рассыпать нечего", у["удалил другой, а чата не видно"], [0] * 4)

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

    # просмотр фото
    ф = Пусто(o["просмотр фото"] or {})
    eq("Д104 просмотр: какое из скольких, автор, день, подпись, лента миниатюр; каждое фото грузится раз", ф["открыли"],
       ["2 из 4", "Имя2", "день 2", "подпись", False, False, ["false", "true", "false", "false"], [1, 2, 3, 4]])
    eq("Д105 сохраняется то, что на экране; миниатюра и кнопки листают; у последнего «дальше» нет", [ф["лента и сохранение"], ф["кнопки"]], [[[2], "4 из 4", True, ["selection"], True], "3 из 4"])
    eq("Д106 вбок листает дальше пятой доли экрана, на краю стоит", ф["свайп вбок"], [["2", "3", "2", "1", "1"], 0])
    eq("Д107 вниз дальше четверти экрана — закрыто, с одним ударом; ближе — на месте", ф["свайп вниз"], [0, 1, ["light"]])
    eq("Д108 двойное касание увеличивает и возвращает; увеличенное двигается, а не листается; одно касание прячет кнопки", [ф["двойное касание"], ф["одно касание прячет кнопки"]], [[True, "2 из 4", False], [False, True]])
    eq("Д109 не сохранилось — сказано словами", ф["не сохранилось"], ["Не удалось сохранить фото", ["error"]])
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
    eq("Д137 сменилась реакция — загруженные фото не мигают; доехало не столько фото — чужих не показываем", [л["поставили сердечко"], л["доехало не столько"]],
       [[[False, ""], [True, "blob:8"]], ["", ""]])
    eq("Д137а строка ещё летит — узел прежний, перемена ждёт; прилетела — сменилась; приложению о ленте сказано каждый раз", л["строка в полёте"], [[True, True, "прочитано", ""], "прочитано", 3])
    eq("Д137б кружок доехал — круг с идущим роликом тот же, вокруг него всё новое, полёт не сбит", л["кружок доехал"],
       [True, True, ["70", "70", "70"], ["roundNote", "letters", "roundTime"], ["quote", "roundBox", "t70"], True, ["m1", "m70"]])
    eq("Д137в у кружка сменилась реакция — строка обычная, новая", л["у кружка сменилась реакция"], [False, 1])
    eq("Д138 пришло новое — прежнее появление кончено, чужое движение не тронуто; просто перемена его не обрывает",
       л["новое появляется — прежнее движение кончено"], [[False, 0], True, [True], False, ["полёт остановлен"]])

    # рассыпание
    eq("Д139 снимок для рассыпания — в размер экранного, по середине; строки без прежнего места едут с соседними", o["рассыпание"],
       [[[200, 200, [500, 0, 3000, 3000, 0, 0, 200, 200]], [400, 400, [0, 0, 480, 480, 0, 0, 400, 400]]], [-40, -40, -40, 0, 0], [-40, -40], [0, 0]])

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
    eq("Д144 распорка и края — в тени чата, раньше шапки и поля; второй раз не заводятся", э["дерево"], [["mid", "haze", "up", "down", "slot"], True, True, 1, True])
    eq("Д145 место шапки и поля — без отступов телеграма и клавиатуры; у конца переписка у конца, что бы ни выросло", э["у конца"],
       [["100px", "65px", 0], ["109px", 0], ["146px", 0], 0])
    eq("Д146 читают выше: сверху прибавилось — строка на месте, снизу — лента не шелохнулась, доли точки не теряются", э["читают выше"], [546, 546, 549, 546])
    eq("Д147 чата на экране нет — мерить нечего; видно то, что между шапкой и полем", [э["ленты нет"], э["что видно"], э["отступов нет"]],
       [0, {"left": 5, "right": 445, "width": 440, "top": 165, "bottom": 857, "height": 692}, [7, 9, 2]])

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
       [[None, None, None], 0, [{"ask": True}, {}], [["attach", {"op": "open", "rect": {"x": 1}, "text": "подпись", "fill": "rgb(1, 2, 3)", "ink": "rgb(4, 5, 6)"}],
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
        ("водитель: отвязан, а в телефоне осталось, с кем переписывался", "водитель", "'ambar_call_seen', 'ambar_team_round']", "'ambar_call_seen']"),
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
        ("отклик: успех, отказ и предупреждение глотает пауза", "связка", "/^(?:success|warning|error)$/.test(kind)||", ""),
        ("отклик: предупреждение глотает пауза", "связка", "(?:success|warning|error)", "(?:success|error)"),
        ("отклик: начало рассыпания глотает пауза", "связка", "||kind==='soft'&&force===undefined)", ")"),
        ("отклик: мягкий удар обратно через порог догоняет жест", "связка", "kind==='soft'&&force===undefined", "kind==='soft'"),
        ("отклик: один отказ бьёт дважды", "связка", "   if(kind!==feltKind&&(", "   if(true&&("),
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
        ("отклик: удаление сообщения бьёт дважды", "связка", "new Set(['delete','deleteMany','direct'])", "new Set(['direct'])"),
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
        ("поясняющая строка пакета вернулась", "модуль", "\nconst icons=", "\nconst NOTE='Жалобу видят только модераторы.';\nconst icons="),
        ("обрезанное видео — «больше 20 МБ», как в пакете", "модуль", *без("record.size-export-say")),
    ] + [(имя, "связка", было, стало) for имя, было, стало in (
        ("рассыпание: берётся полный снимок", " c.width=Math.max(1,Math.ceil(area.w*dpr));c.height=Math.max(1,Math.ceil(area.h*dpr))\n", " c.width=w;c.height=h\n"),
        ("рассыпание: снимок не по середине", "drawImage(el,(w-sw)/2,(h-sh)/2,sw,sh,", "drawImage(el,0,0,sw,sh,"),
        ("рассыпание: строка без прежнего места не едет", "x[1]===null?x[1]=near:near=x[1]", "x[1]===null?x[1]=0:near=x[1]"),
        ("рассыпание: верхние строки не едут", " let near=list.find(x=>x[1]!==null)?.[1]??0\n", " let near=0\n"),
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
        ("экран: за шапкой и полем не следит", "new ResizeObserver(fit).observe(mid)", "new ResizeObserver(fit)"),
        ("экран: закрытое шапкой сочтено видимым", " const top=box.top+(parseFloat(own.scrollPaddingTop)||0),", " const top=box.top,"),
        ("экран: закрытое полем сочтено видимым", "bottom=box.bottom-(parseFloat(own.scrollPaddingBottom)||0)\n", "bottom=box.bottom\n"),
        # скрепка в приложении: слова
        ("скрепка: старое приложение без шторки", " if(!app?.caps?.includes?.('attach'))return null\n", " if(!app?.on)return null\n"),
        ("скрепка: чужие слова — за свои", "if(type==='attach')tray.on?.(data||{})", "tray.on?.(data||{})"),
        ("скрепка: набранное шторке не сказано", "say('open',{rect,text,fill,ink})", "say('open',{rect,fill,ink})"),
        ("связь: размер снимка до сервера не едет", "...(round?{round:true}:{}),w:file.w,h:file.h}", "...(round?{round:true}:{})}"),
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
        # запись: одна кнопка
        ("запись: микрофон с самоусилением браузера, как в пакете", *без("record.mic")),
        ("запись: самоусиление микрофона включено", "autoGainControl:false", "autoGainControl:true"),
        ("запись: шумоподавление браузера включено", "noiseSuppression:false", "noiseSuppression:true"),
        ("запись: эхоподавление браузера включено", "echoCancellation:false", "echoCancellation:true"),
        ("запись: голос на 56 кбит/с, как в пакете", *без("record.rate")),
        ("запись: кружок на 1,2 Мбит/с — минута не проходит в десять мегабайт", *без("record.rate-video")),
        ("запись: «откройте по HTTPS» про микрофон", *без("record.none")),
        ("запись: «откройте по HTTPS» про камеру", *без("record.none-camera")),
        ("запись: выключенная кнопка держит палец", *без("record.disabled")),
        ("запись: кружок до двадцати мегабайт, как в пакете", *без("record.size-take")),
        ("запись: столбики уровня прежним замером — тихая речь на нуле", *без("record.meter", "record.meter-hold")),
        ("запись: уровень меряется не от самого громкого за запись", "      t.top=Math.max(rms,(t.top||0)*.995,.01)\n", "      t.top=Math.max(rms,.01)\n"),
        ("запись: касание режим не меняет", "    clearPointer()\n    if(!t){toggleMode();return}\n", "    clearPointer()\n    if(!t)return\n"),
        ("запись: касание меняет режим дважды", "    if(e.detail&&ignoreClick){ignoreClick=false;return}\n", ""),
        ("запись: кружок пишется голосовым", "      begin(round)\n", "      begin(false)\n"),
        ("запись: кружок уходит голосовым", "    if(t.video)onReady(file,duration,true,origin)\n", "    if(false)onReady(file,duration,true,origin)\n"),
        ("запись: предел вдесятеро больше", "max:(video?60:120)-prefix}", "max:(video?600:1200)-prefix}"),
        ("запись: обрывок короче трети секунды — ошибкой на экран", "      if(performance.now()-t.start<minClip){reset();return}\n", ""),
        ("запись: влево не отменяет", "    if(dx>=78&&dx>=dy){\n", "    if(false){\n"),
        ("запись: вверх не запирает", "    if(dy>=56&&dy>dx){\n", "    if(false){\n"),
        ("запись: палец убрали до разрешения — запись начинается сама", "    // A release during permission capture must never leave the microphone on.\n"
         "    if(t.mode==='requesting'){reset();return}\n", "    // A release during permission capture must never leave the microphone on.\n"),
        ("запись: разрешение пришло после отмены — микрофон остался включён", "      if(current!==t){stream.getTracks().forEach(track=>track.stop());return}\n",
         "      if(current!==t)return\n"),
        ("запись: после записи микрофон остаётся включён", "    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})\n", ""),
        ("запись: отклик — одним видом на всё, как в пакете", *без("record.feel-kind", "record.feel-mode", "record.feel-cancel", "record.feel-send", "record.feel-pause", "record.feel-lock")),
        ("запись: начало записи — молча", "{requesting:'medium',preview:'light'", "{preview:'light'"),
        ("запись: отмена — лёгким", *без("record.feel-cancel")),
        ("запись: замок — лёгким", "if(pointer?.locked)haptic('rigid')", "if(pointer?.locked)haptic('light')"),
        ("запись: пауза — молча", "    onMode(resume?'recording':'paused',t.video)\n    haptic('light')\n", "    onMode(resume?'recording':'paused',t.video)\n"),
        ("запись: пауза идёт в счёт", "        t.start+=performance.now()-t.pausedAt\n", ""),
        ("запись: на паузе страница думает, что запись идёт", "    onMode(resume?'recording':'paused',t.video)\n", "    onMode('recording',t.video)\n"),
        ("запись: проверка отправляет сразу", "$('.recReview').onclick=()=>{t.listen=true;stop(t)}", "$('.recReview').onclick=()=>{t.listen=true;stop(t,true)}"),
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
        ("плеер: о недоехавшей записи молчим", "     if(key===generation)announce('Не удалось загрузить аудио')\n", ""),
        ("плеер: выбранная скорость слетает с началом записи", "   media.defaultPlaybackRate=media.playbackRate\n", ""),
        ("плеер: у кружка линия перемотки", "   seek.hidden=$('.pbTrack').hidden=!!file.round\n", "   seek.hidden=$('.pbTrack').hidden=false\n"),
        ("плеер: в группе нет её названия", "   item.secondary=music?sender:(!local&&(file.voice||file.round)&&group)||type\n", "   item.secondary=music?sender:type\n"),
        ("плеер: в своём личном чате имя не прячется", "   bar.classList.toggle('pbLocal',local&&!group&&!music)\n", ""),
        ("плеер: в группе имя прячется", "'pbLocal',local&&!group&&!music", "'pbLocal',local&&!music"),
        ("плеер: у музыки прячется название", "'pbLocal',local&&!group&&!music", "'pbLocal',local&&!group"),
        ("плеер: вышли из чата, а имени всё нет", "local=room===openRoom()", "local=true"),
        ("плеер: музыка — с расширением файла", "   const name=music?file.name.replace(/\\.[^.]+$/,''):sender\n", "   const name=music?file.name:sender\n"),
        ("плеер: скорость касанием — только 1× и 2×", "   setSpeed(n<1?1:n<1.5?1.5:n<2?2:1)\n", "   setSpeed(n<2?2:1)\n"),
        ("плеер: скорость следующему голосовому не достаётся", "   if(!item.music)speed=n\n", ""),
        ("плеер: музыка играет со скоростью голосовых", "   media.playbackRate=music?1:speed\n", "   media.playbackRate=speed\n"),
        ("плеер: удержание скорости меню не открывает", "   hold=setTimeout(()=>{held=true;haptic('medium');options(true)},420)\n",
         "   hold=setTimeout(()=>{held=true;haptic('medium');options(true)},42000)\n"),
        ("плеер: меню скорости открывается без удара", "{held=true;haptic('medium');options(true)}", "{held=true;options(true)}"),
        ("плеер: насечки ползунка молчат", *без("play.feel-notch")),
        ("плеер: выбор скорости молчит", *без("play.feel-pick")),
        ("плеер: меню скорости пропадает разом", *без("play.rate-out")),
        ("плеер: меню скорости тает без размытия", "'translateY(-5px) scale(.92)',true)", "'translateY(-5px) scale(.92)')"),
        ("плеер: меню скорости закрывается, едва убран палец", "   if(held&&e.detail){held=false;return}\n", ""),
        ("плеер: в списке скоростей нет 0.5×", " const presets=[.5,1,1.5,2]\n", " const presets=[1,1.5,2]\n"),
        ("плеер: ползунок скорости — до 2×", "<input type=\"range\" min=\"2\" max=\"25\" value=\"10\"", "<input type=\"range\" min=\"2\" max=\"20\" value=\"10\""),
        ("плеер: ползунок ставит скорость вдесятеро больше", " slider.oninput=()=>{setSpeed(+slider.value/10);haptic()}\n", " slider.oninput=()=>{setSpeed(+slider.value);haptic()}\n"),
        ("плеер: выбрали скорость, а меню висит", " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);options(false);haptic()}}\n",
         " menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);haptic()}}\n"),
        ("плеер: закрыли, а чат не знает", "   finished(prev)\n", ""),
        ("плеер: закрыли, а звук идёт", "   media.pause()\n   if(media.readyState)media.currentTime=0\n", "   if(media.readyState)media.currentTime=0\n"),
        ("плеер: закрыли, а капсула осталась", "   options(false)\n   bar.hidden=true\n", "   options(false)\n"),
        ("плеер: кружок, вставший в конце, плеер не закрывает", "     on('pause',atEnd)\n", ""),
        ("плеер: доигравшее голосовое плеер не закрывает", "   on('ended',complete)\n", ""),
        # альбом
        ("альбом: уходит одно фото", "item.files.length>1?{files:item.files.map(f=>f.remote.id)}:", "false?{}:"),
        ("альбом: после сбоя всё грузится заново", "       for(const f of item.files||[])if(!f.remote&&live()){\n", "       for(const f of item.files||[])if(live()){\n"),
        ("альбом: после отказа — те же снимки", "{for(const f of item.files)f.remote=null;item.nonce=uid()}", "{item.nonce=uid()}"),
        ("альбом: после отказа — под прежним именем", "{for(const f of item.files)f.remote=null;item.nonce=uid()}", "{for(const f of item.files)f.remote=null}"),
        ("альбом: больше десяти", "   if(files.length>10)return announce('В альбом можно добавить до 10 фото')\n", ""),
        ("альбом: видео среди фото", "   if(files.some(f=>!f.type.startsWith('image/')))return announce('В альбом можно добавить только фотографии. Видео отправьте отдельно.')\n", ""),
        ("альбом: тяжёлое фото", "   if(files.some(f=>!f.size||f.size>maxSize(f)*1024*1024))return announce('Проверьте размер каждого фото. Максимум 60 МБ.')\n", ""),
        ("альбом: из одного фото", "   if(files.length===1)return choose(files[0])\n", ""),
        ("альбом: убрали лишнее, а одно фото — всё ещё альбом", "   if(list.length===1)fileDraft={...list[0],voice:false,duration:0,round:false}\n   else fileDraft.file", "   fileDraft.file"),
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
        ("удаление: без «Отмены»", "+btn('close','Отмена','Отмена','glass eraseCancel'))\n", ")\n"),
        ("удаление: на кнопке не сказано сколько", "     count+' '+({one:'сообщение',few:'сообщения',many:'сообщений'})[noun]\n", "     'сообщения'\n"),
        ("удаление: альбом назван сообщениями", "   const scope=!bulk&&count>1?'альбом':", "   const scope="),
        ("удаление: из альбома уходит одно фото", "ids=bulk?[...marked]:albumIds(mid)\n", "ids=bulk?[...marked]:[mid]\n"),
        ("удаление: предлагает удалить чужое", "   if(!ids.length||!ids.every(key=>msg(key)?.author===me&&!msg(key).deleted))return\n   const count", "   if(!ids.length)return\n   const count"),
        ("удаление: чат сменился, а удаляет", "   if(id!==plan.room||me!==plan.actor||plan.ids.some(", "   if(me!==plan.actor||plan.ids.some("),
        ("удаление: сообщения уже нет, а удаляет", "plan.ids.some(key=>msg(key)?.author!==me||msg(key).deleted||\n", "plan.ids.some(key=>msg(key)?.author!==me||\n"),
        ("рассыпание: и когда сервер отказал", "   if(result?.ok===false||destroyed||gen!==sceneGeneration||ids.some(mid=>{const m=msg(mid);return m&&!m.deleted}))return\n   haptic('soft')\n", "   haptic('soft')\n"),
        ("рассыпание: удалил — и ничего", "   clearPick();dissolve.play(snapshot)\n", "   clearPick()\n"),
        ("рассыпание: своё — и второй раз, как чужое", "   ids.forEach(mid=>localRemovals.add(mid))\n", ""),
        ("рассыпание: своё так и считается своим", "   finally{ids.forEach(mid=>localRemovals.delete(mid))}\n", "   finally{}\n"),
        ("рассыпание: своё не отличает от чужого", "m=>m.deleted&&!localRemovals.has(m.id)", "m=>m.deleted"),
        ("рассыпание: удалил другой — молча пропало", "        if(ids.length)remote=dissolve.capture($('.feed'),ids)\n", ""),
        ("рассыпание: под открытым листом", "recent?.id===id&&!modal&&!leaving&&!profile", "recent?.id===id&&!leaving&&!profile"),
        ("рассыпание: на другой вкладке", "&&!reduced()&&hub.page()==='chats'){\n      const removed", "&&!reduced()){\n      const removed"),
        # запись без ожидания
        ("очередь: записи не видно, пока не дойдёт до неё", "   paint();sendOrigin=null;refreshList()\n   bottom()\n   drainOutbox()\n", "   sendOrigin=null;refreshList()\n   bottom()\n   drainOutbox()\n"),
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
        ("запись приложения: не сохранилась — молчит", "return announce('Не удалось сохранить запись')", "return"),
        ("запись приложения: не сохранилась — висит", "   if(!file){forgetRecording(item);showOutbox()", "   if(!file){showOutbox()"),
        ("запись приложения: опоздавший файл всё равно уходит", "   if(outbox.get(item.key)!==item||destroyed)return\n", "   if(destroyed)return\n"),
        ("запись приложения: волна другая", "bars.map(v=>Math.max(2,Math.round(16*v**.62)))", "bars.map(v=>Math.max(2,Math.round(16*v)))"),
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
        # просмотр фото
        ("просмотр: счётчик врёт", "$('.pvCount').textContent=(index+1)+' из '", "$('.pvCount').textContent=index+' из '"),
        ("просмотр: ленты миниатюр нет", "     filmstrip()\n   }\n   function toggleUI", "   }\n   function toggleUI"),
        ("просмотр: сохраняет первое фото", "         await save(item)\n", "         await save(items[0])\n"),
        ("просмотр: не сохранилось — молчит", "           feedback.textContent='Не удалось сохранить фото'\n", ""),
        ("просмотр: одно фото грузится дважды", "     if(!urls.has(i)){\n       const img=source(i)", "     if(true){\n       const img=source(i)"),
        ("просмотр: вбок не листает", "Math.abs(slide)>w*.22||(fresh", "Math.abs(slide)>w*22||(fresh"),
        ("просмотр: листает от касания", "Math.abs(slide)>w*.22||(fresh", "Math.abs(slide)>w*.02||(fresh"),
        ("просмотр: вниз не закрывает", "       if(drop>h/4||fresh&&d.vy>1&&drop>16)dismiss()\n       else{", "       if(false)dismiss()\n       else{"),
        ("просмотр: закрывается раньше порога", "       if(drop>h/4||fresh", "       if(drop>h/8||fresh"),
        ("просмотр: двойное касание не увеличивает", "         if(c?.ready)zoomAt(z>1?1:", "         if(false)zoomAt(z>1?1:"),
        ("просмотр: увеличенное не возвращается", "zoomAt(z>1?1:Math.min(8", "zoomAt(Math.min(8"),
        ("просмотр: увеличенное листается", "       drag.mode=z>1?'pan':Math.abs", "       drag.mode=Math.abs"),
        ("просмотр: кнопки не прячутся", "         tap={...p,timer:setTimeout(()=>{tap=null;toggleUI()},275)}\n", "         tap={...p,timer:0}\n"),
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
        ("чат по номеру: выбор сообщений переезжает", "   if(marked.size)clearPick()\n   if(target&&", "   if(target&&"),
        ("чат по номеру: отправка обрывается", "   for(let n=0;n<60&&sending&&!destroyed;n++)await new Promise(done=>setTimeout(done,50))\n", ""),
        ("чат по номеру: карточка пропадает до чата", "   if(target&&target.id!==id)passage.keep()\n", ""),
        ("чат по номеру: карточка ждёт и свой же чат", "   if(target&&target.id!==id)passage.keep()\n", "   if(target)passage.keep()\n"),
        ("чат по номеру: лист остаётся поверх чата", "passage.keep()\n   closeOverlay();folders.close();", "passage.keep()\n   folders.close();"),
        # отправка без ожидания
        ("письма: раздел снова ждёт сервер", "&&!fileDraft?.voice&&!fileDraft?.round)return post(input,text)\n", "&&false)return post(input,text)\n"),
        ("письма: правка уходит новым сообщением", "room()&&!editing&&!sending&&(text||fileDraft)&&", "room()&&!sending&&(text||fileDraft)&&"),
        ("письма: текст остаётся в поле", "   input.value='';nonce='';reply=null;fileDraft=null;storage.delete(id);renderRef();fit()\n   if(sendOrigin)sendOrigin", "   nonce='';reply=null;fileDraft=null;storage.delete(id);renderRef();fit()\n   if(sendOrigin)sendOrigin"),
        ("письма: черновик остаётся", "fileDraft=null;storage.delete(id);renderRef();fit()\n   if(sendOrigin)", "fileDraft=null;renderRef();fit()\n   if(sendOrigin)"),
        ("письма: ответ теряется", "nonce:uid(),text,reply,ts:Math.max", "nonce:uid(),text,reply:null,ts:Math.max"),
        ("письма: в ленте не видно, пока не доедет", "   paint();bottom();sendOrigin=null\n   refreshList();mailAll()\n", "   bottom();sendOrigin=null\n   refreshList();mailAll()\n"),
        ("письма: в списке не видно, пока не доедет", "   paint();bottom();sendOrigin=null\n   refreshList();mailAll()\n", "   paint();bottom();sendOrigin=null\n   mailAll()\n"),
        ("письма: стоит, но не уходит", "   refreshList();mailAll()\n }\n const mailAll", "   refreshList()\n }\n const mailAll"),
        ("письма: чужие неотправленные в этом чате", "[...unsent.values()].filter(t=>t.rid===r.id&&t.actor===me).flatMap", "[...unsent.values()].filter(t=>t.actor===me).flatMap"),
        ("письма: вместо часов — галочка", "m.letter?(m.letter.state==='error'?'':CLOCK):icon(", "false?'':icon("),
        ("письма: не ушло, а часы идут", "m.letter?(m.letter.state==='error'?'':CLOCK):icon(", "m.letter?CLOCK:icon("),
        ("письма: уходят наперегонки", "   if(mailing.has(heavy))return\n", ""),
        ("письма: текст ждёт фото", "find(t=>t.state==='waiting'&&!!t.files===heavy)", "find(t=>t.state==='waiting')"),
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
        ("письма: пришедшие части альбома — второй раз", "   return list.filter(m=>!m.deleted&&!(m.file&&ids.has(m.file.id)))\n", "   return list.filter(m=>!m.deleted)\n"),
        ("письма: полальбома — уже доехал", "     if(real.length<(ids?.length||1)&&!(", "     if(!real.length&&!("),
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
        ("размер: измеренное меряем снова", "   if(file.w||!film&&!file.type.startsWith('image/'))return\n", "   if(!film&&!file.type.startsWith('image/'))return\n"),
        ("размер: документ меряем как фото", "   if(file.w||!film&&!file.type.startsWith('image/'))return\n", "   if(file.w)return\n"),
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
        ("шторка: открывается поверх окна", "   if(modal||editing||rec?.active())return true\n   parcel=", "   parcel="),
        ("шторка: цвет скрепки приложению непонятен", "solid(look.getPropertyValue('--pane-solid'))", "look.getPropertyValue('--pane-solid')"),
        ("шторка: под ней вторая скрепка", "   if(!input.matches(':focus'))plus.style.visibility='hidden'\n", ""),
        ("шторка: при клавиатуре скрепка гаснет раньше времени", "   if(!input.matches(':focus'))plus.style.visibility='hidden'\n", "   plus.style.visibility='hidden'\n"),
        ("шторка: клавиатура остаётся", "   input.blur()\n   field.multiple=true", "   field.multiple=true"),
        ("шторка: по одному фото", "   field.multiple=true;field.accept='';field.click()\n   return true\n", "   field.accept='';field.click()\n   return true\n"),
        ("шторка: скрепка не возвращается", "plus.style.visibility=d.on?'hidden':''", "plus.style.visibility='hidden'"),
        ("шторка: где скрепка, не сказано", "   if(d.ask&&plus)host.tray.place(clipAt())\n", ""),
        ("шторка: дописанное пропало", "d.text!==was){input.value=d.text;fit();remember()}\n", "d.text!==was){}\n"),
        ("шторка: дописанное — в чужой чат", "   if(id===rid&&input&&d.text!==was)", "   if(input&&d.text!==was)"),
        ("шторка: чат закрыт, а она стоит", " function leaveTray(){if(parcel){parcel=null;host.tray.close()}}\n", " function leaveTray(){}\n"),
        ("шторка: закрывают то, чего нет", " function leaveTray(){if(parcel){parcel=null;host.tray.close()}}\n", " function leaveTray(){parcel=null;host.tray.close()}\n"),
        ("шторка: подпись потеряна", "   if(d.sent){parcel.text=d.text;return}\n", "   if(d.sent)return\n"),
        ("шторка: подпись у каждого", "     post(input,words);words=''\n", "     post(input,words)\n"),
        ("шторка: фото не альбомом", "   if(photos.length)parts.unshift(photos.slice(0,10))\n", "   parts.unshift(...photos.map(f=>[f]))\n"),
        ("шторка: ролик — в альбом", "photos=good.filter(f=>f.type.startsWith('image/'))\n", "photos=good\n"),
        ("шторка: тяжёлый уходит", "   const fits=f=>f.size&&f.size<=10*1024*1024,", "   const fits=f=>f.size,"),
        ("шторка: о тяжёлом молчим", "   if(good.length<files.length)announce('Файл больше 10 МБ не отправлен')\n", ""),
        ("шторка: ничего не ушло, и подпись пропала", "   if(!good.length){input.value=text;fit();remember();return}\n", "   if(!good.length)return\n"),
        ("шторка: уходит в чужой чат", "   if(destroyed||!input||id!==rid||me!==actor)return\n", "   if(destroyed||!input||me!==actor)return\n"),
        ("шторка: уходит от чужого имени", "   if(destroyed||!input||id!==rid||me!==actor)return\n", "   if(destroyed||!input||id!==rid)return\n"),
        ("шторка: снимок ждём без конца", ",new Promise(done=>setTimeout(done,250))])\n", "])\n"),
        ("шторка: первый кадр пузыря пустой", "   await Promise.race([Promise.all(files.map(f=>ripen(f,left))),new Promise(done=>setTimeout(done,250))])\n", ""),
        ("шторка: готовое фото пережимается", "     for(const f of part)f.ready=true\n", ""),
        ("письма: чужой чат — фото держим", "     if(real.length&&id===r.id){\n", "     if(real.length){\n"),
        ("письма: доехало — строка появляется второй раз", "       landed.set('m'+real[0].id,'mn'+item.key)\n", ""),
        ("письма: доехало — звучит как новое", "     for(const m of real){claimed.add(m.id);confirmed.set(m.id,null)}\n", "     for(const m of real)claimed.add(m.id)\n"),
        ("письма: у альбома в списке нет подписи", "waiting(r).findLast(m=>!m.next)||", "waiting(r).at(-1)||"),
        ("письма: в списке чатов — прежнее", " const latest=r=>waiting(r).findLast(m=>!m.next)||r.messages", " const latest=r=>r.messages"),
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
        ("лента: другой чат — старые строки", "   if(!fresh)for(const n of feed.children)if(n._key)before.set(n._key,n)\n", "   for(const n of feed.children)if(n._key)before.set(n._key,n)\n"),
        ("лента: одна строка на два дня", "     before.delete(old)\n", ""),
        ("лента: порядок прежний", "     else feed.insertBefore(n,at)\n", "     else if(!n.nextSibling)feed.insertBefore(n,at)\n"),
        ("лента: доехало — фото мигнули", "     if(was){was.before(node);carry(was,node);was.remove()}\n", "     if(was){was.before(node);was.remove()}\n"),
        ("лента: доехало — появляется заново", "     const old=before.has(key)?key:landed.get(key),was=before.get(old)\n", "     const old=key,was=before.get(old)\n"),
        ("лента: сменилась реакция — фото перепутаны", "moved?old.length===now.length&&old[i]:old.find(o=>o.dataset.img===img.dataset.img)\n", "old[i]&&old.at(-1-i)\n"),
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
        ("чат по номеру: профиль остаётся поверх чата", "callProfile.release();profile.release();groupProfile.release();threadSearch.close()\n   if(marked", "callProfile.release();groupProfile.release();threadSearch.close()\n   if(marked"),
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
