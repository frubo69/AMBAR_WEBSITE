#!/usr/bin/env python3
"""Сборка экрана поддержки: vendor/ambar-support.js и vendor/ambar-support.css.

Экран целиком взят из пакета «AMBAR • Поддержка • Клиент, оператор и STAR»
(версия 13) и дополнения к нему «Профиль клиента и чаты STAR» (до версии 17):
их файлы лежат в support_ui/pkg/ без единой правки руками. Здесь из них
убирается только демо — выдуманные переписки, переключатель ролей, имитация
доставки, примеры профиля и списка — и на эти места встаёт связка с настоящим
сервером (support_ui/adapter.js). Вид и движение остаются файлами пакета.

Дополнение «Значки на аватаре клиента» (версия 17 → 18) пришло не полным набором
файлов, а двумя новыми файлами и адресными правками пяти прежних. Новые —
avatar-status.js и avatar-status.css — лежат в support_ui/pkg/ как присланы.
Правки прежних файлов — названные замены ниже, слово в слово по тексту
дополнения: файлы версии 17 остаются теми же, а что именно в них меняет
версия 18, видно здесь.

Каждая замена названа и обязана найти своё место ровно один раз. Пришёл новый
пакет, и место уехало — сборка падает с именем замены, а не собирает молча
что-то похожее. То же с контрольными суммами файлов пакета.

    python3 tools/build_support_ui.py            собрать
    python3 tools/build_support_ui.py --check    собрать в памяти и сверить с vendor/
"""
from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "support_ui"
PKG = SRC / "pkg"
OUT_JS = ROOT / "vendor" / "ambar-support.js"
OUT_CSS = ROOT / "vendor" / "ambar-support.css"

# Порядок — как в _standalone пакета и в руководстве дополнения; voice-example.js
# (выдуманная запись), profile-sample.js (выдуманные контакты) и faces.css
# (шрифты демо) в приложение не идут. profile-staff.js и star-data.js — связки
# дополнения с настоящими ручками: в макете их нет, в приложении они обязательны.
# avatar-status.js — значок на аватаре клиента (версия 18): в общей области экрана
# до первого кадра; его стили — после всех стилей пакета.
JS = ["icons", "sync", "platform", "changes", "model", "record", "voice", "voice-motion",
      "transcript-motion", "media", "avatar-status", "queue", "dialog", "handset", "pages", "interaction",
      "dust", "removal", "send-flight", "photo-flight", "edit-glide",
      "profile-data", "profile-contacts", "profile-staff", "profile", "star-data",
      "star-inbox", "app"]
CSS = ["style", "liquid", "edit", "picker", "voice", "voice-motion", "handset",
       "transcript-motion", "removal", "send-flight", "photo-flight", "edit-glide",
       "profile", "star-inbox", "avatar-status"]


class BuildError(Exception):
    pass


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest() -> dict:
    return {p.name: _sha(p) for p in sorted(PKG.iterdir()) if p.suffix in (".js", ".css")}


def check_manifest() -> None:
    want = _manifest_file()
    got = manifest()
    if want != got:
        diff = sorted(set(want.items()) ^ set(got.items()))
        raise BuildError("файлы пакета не те, что записаны в support_ui/pkg.sha256: "
                         + ", ".join(sorted({n for n, _ in diff})))


def _manifest_file() -> dict:
    out = {}
    for line in _read(SRC / "pkg.sha256").splitlines():
        if line.strip():
            h, name = line.split()
            out[name] = h
    return out


# ── замены ───────────────────────────────────────────────────────────────────
def swap(src: str, name: str, old: str, new: str) -> str:
    n = src.count(old)
    if n != 1:
        raise BuildError(f"замена «{name}»: место найдено {n} раз, а не один")
    return src.replace(old, new)


def cut(src: str, name: str, head: str) -> str:
    """Убрать функцию: от строки-заголовка до первой строки «}» включительно."""
    lines = src.split("\n")
    at = [i for i, s in enumerate(lines) if s == head]
    if len(at) != 1:
        raise BuildError(f"вырезка «{name}»: заголовок найден {len(at)} раз, а не один")
    i = at[0]
    for j in range(i + 1, len(lines)):
        if lines[j] == "}":
            return "\n".join(lines[:i] + lines[j + 1:])
        if lines[j][:1] not in (" ", "\t", ""):
            break
    raise BuildError(f"вырезка «{name}»: не найден конец функции")


def patch_js(name: str, s: str) -> str:
    if name == "model":
        s = swap(s, "имя оператора — настоящее",
                 "const me='Анна', limit=6, br=String.fromCharCode(10)",
                 "let me=''\nconst limit=6, br=String.fromCharCode(10)")
        s = cut(s, "выдуманные переписки", "function seed(){")
        s = swap(s, "список переписок пуст до ответа сервера",
                 "let threads=seed()", "let threads=[]")
        s = swap(s, "фото грузится по защищённой ссылке",
                 "const pic=(src,alt='')=>`<img src=\"${src}\" alt=\"${esc(alt)}\" draggable=\"false\">`",
                 "const pic=(src,alt='')=>photoTag(src,alt)")
        s = swap(s, "переписка клиента — любая, что отдал сервер",
                 "const clientThread=id=>[1,2,8,12,13].includes(Number(id))",
                 "const clientThread=id=>role==='client'&&Number(id)>0&&!!get(id)")
        s = swap(s, "состояние неизвестно — под названием пусто",
                 "const status=t=>t.prospect?l('Начать диалог','New chat'):",
                 "const status=t=>unknown(t)?'\\u00a0':t.prospect?l('Начать диалог','New chat'):")
    elif name == "changes":
        s = swap(s, "право на правку подтверждает сервер",
                 "  if(m.client_hidden_at!=null || m.voice || m.type==='voice' || m.delivery!=='ok' || m.from!==role)return false\n",
                 "  if(m.can_edit===false || m.client_hidden_at!=null || m.voice || m.type==='voice' || "
                 "m.delivery!=='ok' || m.from!==role)return false\n")
    elif name == "sync":
        s = swap(s, "очередь: местный отбор под счёт сервера",
                 "function queueFor(threads,filter,owner) {",
                 "function queueLocal(threads,filter,owner) {")
    elif name == "queue":
        s = swap(s, "граница «ждут / остальные» — по строкам на экране",
                 " const split=totals.waiting\n",
                 " const split=q.split??totals.waiting\n")
        s = swap(s, "очередь грузится — заготовки строк, а не «пусто»",
                 " if(broken==='queue')return failure()\n const {rows,count:totals}=q\n",
                 " if(broken==='queue')return failure()\n if(q.wait)return queueGhost()\n"
                 " const {rows,count:totals}=q\n")
        s = swap(s, "подгрузка очереди",
                 "   (split<rows.length?separator(split?'Другие обращения':'Все обращения')"
                 "+rows.slice(split).map(row).join(''):'')\n}",
                 "   (split<rows.length?separator(split?'Другие обращения':'Все обращения')"
                 "+rows.slice(split).map(row).join(''):'')+queueTail()\n}")
        s = swap(s, "подгрузка очереди под фильтром",
                 "   return separator(queueTitles[filter],filter==='waiting'?'':cap(rows.length))"
                 "+rows.map(row).join('')\n",
                 "   return separator(queueTitles[filter],filter==='waiting'?'':cap(rows.length))"
                 "+rows.map(row).join('')+queueTail()\n")
        s = swap(s, "смена фильтра спрашивает сервер",
                 " filter=key\n refreshQueue(true)\n haptic('select')\n",
                 " filter=key\n refreshQueue(true)\n haptic('select')\n queueLoad()\n")
        s = swap(s, "версия 18: значок на аватаре в строке очереди",
                 "   return button('enter:'+esc(t.id),avatar+detail,'as-ticket'+(urgent?' as-wait':'')+"
                 "(selected?' as-marked':'')+(rise?' as-q-in':''),(selected?'aria-current=\"true\"':'')+delay)\n",
                 "   return button('enter:'+esc(t.id),asAvatarStatus.wrap(avatar,t.client)+detail,'as-ticket'+"
                 "(urgent?' as-wait':'')+(selected?' as-marked':'')+(rise?' as-q-in':''),"
                 "(selected?'aria-current=\"true\"':'')+delay)\n")
    elif name == "dialog":
        s = cut(s, "поиск клиента — на сервере", "function results(){")
        s = swap(s, "список переписок клиента",
                 " case 'conversations':return staff()?'':sheet(l('Мои обращения','Conversations'),"
                 "threads.filter(v=>clientThread(v.id)&&(!v.sample||visible(v).length)).map(",
                 " case 'conversations':return staff()?'':sheet(l('Мои обращения','Conversations'),"
                 "threadList().map(")
        if s.count(" case 'demo':") != 1 or s.count(" case 'call':") != 1:
            raise BuildError("замена «сценарии макета»: место не найдено")
        a = s.index(" case 'demo':")
        b = s.index(" case 'call':")
        if a > b:
            raise BuildError("замена «сценарии макета»: порядок веток другой")
        s = s[:a] + s[b:]
        s = swap(s, "действия с обращением: заказ и карточка клиента страницы",
                 "   return book.people.menu(t,more)\n",
                 "   return book.people.menu(t,hostActions(t)+more)\n")
        s = swap(s, "почему нельзя закрыть — словами сервера",
                 "(t.wait!=null||t.deliveryIssue||t.call?'<p>Чтобы закрыть вопрос, сначала "
                 "ответьте клиенту и обработайте активные заявки.</p>':"
                 "action('resolve','circle','Отметить решённым'))",
                 "(t.canResolve===false||t.wait!=null||t.deliveryIssue||t.call?'<p>Чтобы закрыть "
                 "вопрос, сначала ответьте клиенту и обработайте активные заявки.</p>':"
                 "action('resolve','circle','Отметить решённым'))")
        s = swap(s, "передать — настоящим коллегам",
                 " case 'transfer':return sheet('Передать коллеге',action('handover','user',"
                 "'Максим','Станет ответственным за этот диалог'))",
                 " case 'transfer':return sheet('Передать коллеге',staffList(t))")
        # Единые названия (владелец, 1 янв 2027): передают обращение оператору, заметка — для команды.
        s = swap(s, "передать оператору: строка", "['transfer','swap','Передать коллеге']", "['transfer','swap','Передать оператору']")
        s = swap(s, "передать оператору: окно", "sheet('Передать коллеге',", "sheet('Передать оператору',")
        s = swap(s, "принять у оператора: меню", "'Принять у коллеги'", "'Принять у оператора'")
        s = swap(s, "заметка: кому видна", "'<p>Только для сотрудников</p>", "'<p>Клиент её не увидит</p>")
        s = swap(s, "бот поддержки открывается сам",
                 " case 'bot':return sheet(l('Бот поддержки','Support bot'),'<p>'+"
                 "l('В приложении здесь откроется отдельный чат с ботом поддержки в Telegram. "
                 "В макете переход отключён.','The live app opens a separate Telegram chat with "
                 "the support bot. Links are disabled in this demo.')+'</p>')\n", "")
    elif name == "pages":
        s = cut(s, "панель ролей макета", "function navigation(){")
        s = swap(s, "шапка клиента открывает его обращения",
                 "function topbar(title,sub='',left='',right='',mark=''){\n"
                 " return `<header class=\"as-line as-header\">${left}${mark}"
                 "<div class=\"as-grow\"><h2>${title}</h2>${sub?`<small>${sub}</small>`:''}</div>"
                 "${right}</header>`\n}",
                 "function topbar(title,sub='',left='',right='',mark='',tap=''){\n"
                 " const text=`<h2>${title}</h2>${sub?`<small>${sub}</small>`:''}`\n"
                 " return `<header class=\"as-line as-header\">${left}${mark}"
                 "${tap?button(tap,`<span class=\"as-grow\">${text}</span>`+threadsBadge(),'as-grow as-title'):"
                 "`<div class=\"as-grow\">${text}</div>`}${right}</header>`\n}")
        s = swap(s, "строка заказа — настоящий статус",
                 " const line=t.order?(t.past?l('Доставлен','Delivered'):"
                 "l('Собираем','Preparing')):t.channel==='Приложение'?"
                 "l('В приложении','In app'):t.channel\n",
                 " const line=orderLine(t)\n")
        s = swap(s, "строка заказа — настоящие район и сумма",
                 " const more=flex(t.order?`<span>${t.area} · ${t.amount} AED</span>`:"
                 "staff()?t.access||'Обращение без заказа':"
                 "l('Вопрос без привязки к заказу','No order attached'),'','as-info')\n",
                 " const more=flex(orderMore(t),'','as-info')\n")
        s = swap(s, "цитата сообщения вне загруженной страницы",
                 " const m=visible(t).find(v=>v.id===id)\n"
                 " if(!m&&!staff()&&t.messages.some(r=>r.id===id&&r.client_hidden_at!=null))return ''\n",
                 " const m=visible(t).find(v=>v.id===id)||t.stubs?.get(id)\n"
                 " if(!m&&!staff()&&t.messages.some(r=>r.id===id&&r.client_hidden_at!=null))return ''\n")
        s = swap(s, "сбой правки в Telegram",
                 " ${op()&&m.tg?flex('<span>Сбой в Telegram</span>',button('tg:'+m.id,"
                 "'Повторить','as-link'),'as-warning'):''}\n",
                 " ${op()&&m.tg?flex('<span>Сбой в Telegram</span>',button('tg:'+m.id,"
                 "'Повторить','as-link'),'as-warning'):''}${tgStale(m)}\n")
        s = swap(s, "служебные строки и подгрузка в ленте",
                 " let last=''\n return ms.map(m=>{\n",
                 " let last=''\n return olderRow(t)+ms.map(m=>{\n")
        s = swap(s, "служебные строки в ленте",
                 "(marker===m.id?`<div class=\"as-date as-gold\">${l('Новые сообщения',"
                 "'New messages')}</div>`:'')+bubble(t,m)\n",
                 "(marker===m.id?`<div class=\"as-date as-gold\">${l('Новые сообщения',"
                 "'New messages')}</div>`:'')+bubble(t,m)+eventsAfter(t,m)\n")
        s = swap(s, "оценка — пока сервер её ждёт",
                 "(t.phase==='done'&&!staff()?`<div class=\"as-rating\">",
                 "(t.phase==='done'&&!staff()&&(t.rating||t.resolution)?`<div class=\"as-rating\">")
        s = swap(s, "поле оператора: куда уйдёт ответ",
                 "placeholder=\"${images?l('Подпись к фото','Add a caption'):"
                 "l('Сообщение','Message')}\" enterkeyhint=\"enter\">${esc(d.body)}</textarea>",
                 "placeholder=\"${images?l('Подпись к фото','Add a caption'):"
                 "fieldHint(t)}\" enterkeyhint=\"enter\">${esc(d.body)}</textarea>")
        s = swap(s, "имя коллеги — текстом",
                 "flex(`<small>Ведёт ${t.agent}</small>`,", "flex(`<small>Ведёт ${esc(t.agent)}</small>`,")
        s = swap(s, "принять у оператора: под перепиской", "button('take','Принять у коллеги','as-soft')", "button('take','Принять у оператора','as-soft')")
        s = swap(s, "планшет: переписка не выбрана",
                 "function chat(){\n const t=current()\n",
                 "function chat(){\n const t=current()\n if(!t.id)return emptyPane()\n if(broken==='gone')return gonePane()\n")
        s = swap(s, "голосовые — когда сервер их принимает",
                 " ${role==='client'?ib('voiceStart','mic',",
                 " ${role==='client'&&voiceOn()?ib('voiceStart','mic',")
        s = swap(s, "шапка чата: обращения клиента, звонок по номеру",
                 "op()?ib('manage','menu','Действия','as-soft'):ib('call','phone',"
                 "l('Обратный звонок','Request a call'),'as-soft'),staff()?"
                 "`<span class=\"as-avatar\">${t.name[0]}</span>`:"
                 "`<span class=\"as-emblem\">${icon('headset',21)}</span>`)",
                 "op()?ib('manage','menu','Действия','as-soft'):ib('call','phone',"
                 "l('Обратный звонок','Request a call'),'as-soft'),staff()?"
                 "`<span class=\"as-avatar\">${esc(Array.from(t.name||'К')[0].toUpperCase())}</span>`:"
                 "`<span class=\"as-emblem\">${icon('headset',21)}</span>`,staff()?'':'conversations')")
    elif name == "interaction":
        s = swap(s, "история правок — с сервера",
                 " const versions=readVersions(m,role)\n if(versions.length<2)return ''\n",
                 " const versions=versionsOf(t,m)\n if(versions.length<2)return ''\n")
        s = swap(s, "открытие истории правок — запрос",
                 " const previous=auditId\n auditId=id===previous?null:id\n",
                 " const previous=auditId\n auditId=id===previous?null:id\n"
                 " if(auditId)void loadVersions(current(),current().messages.find(x=>x.id===auditId))\n")
        s = cut(s, "сохранение правки — на сервере", "function saveEdit(){")
    elif name == "media":
        # Рабочий адрес пропускает запрос до 1 МБ (у него в nginx нет
        # client_max_body_size). Порог пакета — 3,6 МБ, «для прототипа»: снимок
        # в 1920 точек с мелкими деталями весит больше мегабайта и не дошёл бы.
        # Лестница качества та же, просто следующая ступень берётся раньше.
        s = swap(s, "фото проходит рабочий адрес: запрос до 1 МБ",
                 "side = 1920, outputLimit = 3600000", "side = 1920, outputLimit = 900000")
    elif name == "record":
        # Пакет писал голос потоком 24 кбит/с — под прежний предел запроса в 1 МБ. Предел
        # поднят (nginx 10 МБ, сервер принимает запись до 2 МБ): минута при 128 кбит/с —
        # меньше мегабайта. Сорвать запись число не может: по коду WebKit айфон поток,
        # который ему не подходит, молча заменяет своим (192 кбит/с при 44,1 кГц и выше —
        # минута в 1,44 МБ тоже проходит), Chrome пишет ровно заказанный.
        s = swap(s, "голос пишется полным потоком, а не 24 кбит/с",
                 "const config={audioBitsPerSecond:24000}", "const config={audioBitsPerSecond:128000}")
        # С эхоподавлением телефон пишет голос как в звонке: айфон — через блок обработки
        # речи (VoiceProcessingIO вместо обычного RemoteIO), андроид — в режиме
        # VOICE_COMMUNICATION. В голосовом гасить нечего: динамик молчит. Шумоподавление
        # браузера тоже выключено — оно режет тихие звуки и края слов. Выравнивание
        # громкости названо явно: без эхоподавления Chrome сам выключает и его, а тихая
        # запись не лучше глухой; айфон этого параметра не знает и пропускает.
        s = swap(s, "микрофон без режима звонка",
                 "channelCount:{ideal:1},echoCancellation:true,noiseSuppression:true\n",
                 "channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,autoGainControl:true\n")
    elif name == "voice":
        s = swap(s, "расшифровка выключена — не обещаем",
                 " const note=v.status==='pending'?l('Расшифровываем…','Transcribing…'):"
                 "v.status==='local'?l('В макете без расшифровки','Local preview only'):"
                 "l('Не удалось распознать речь','Could not transcribe')\n",
                 " const note=v.status==='pending'?l('Расшифровываем…','Transcribing…'):"
                 "v.status==='failed'?l('Не удалось распознать речь','Could not transcribe'):''\n")
        s = swap(s, "подпись готовой записи",
                 "c.preview?l('Локальная запись · без отправки на сервер',"
                 "'Local recording · stays on this device'):",
                 "c.preview?l('Запись готова','Recording ready'):")
        s = swap(s, "запись грузится по нажатию",
                 " if(k==='voicePlay'){\n   const p=voicePrepare(id,id?m?.voice:c?.preview)\n",
                 " if(k==='voicePlay'){\n   if(id&&m?.voice&&!m.voice.src)return voiceFetch(id,m)\n"
                 "   const p=voicePrepare(id,id?m?.voice:c?.preview)\n")
        s = swap(s, "проигрыватель, разбуженный нажатием",
                 " const audio=new Audio()\n", " const audio=book.voice.primed||new Audio()\n book.voice.primed=null\n")
        s = swap(s, "кнопка записи: загрузка в ней же",
                 " const action=ib('voicePlay:'+id,playing?'pause':'play',playing?"
                 "l('Пауза','Pause'):l('Слушать','Play'),'as-vplay',20)\n",
                 " const action=ib('voicePlay:'+id,playing?'pause':'play',playing?"
                 "l('Пауза','Pause'):l('Слушать','Play'),'as-vplay'+(v.loading?' as-vload':''),20,"
                 "v.loading?'aria-busy=\"true\"':'')\n")
        s = swap(s, "пример записи из макета",
                 " if(k==='voiceDemo'){\n   if(c?.demo)return voiceDiscard(true,true)\n"
                 "   return demoVoiceDraft()\n }\n", "")
    elif name == "app":
        s = swap(s, "панель ролей макета не рисуется", " navigation()\n", "")
        s = cut(s, "примеры списка STAR", "function starExamples(){")
        s = swap(s, "список STAR — с сервера, часы — серверные",
                 " const inbox=book.starInbox??=createStarInbox({timeZone:"
                 "Intl.DateTimeFormat().resolvedOptions().timeZone})\n",
                 " const inbox=book.starInbox??=createStarInbox({now:starNow})\n")
        s = swap(s, "строки и состояние списка STAR",
                 " if(list||split)inbox.mount(stack,starExamples(),split?tid:null)\n",
                 " if(list||split)inbox.mount(stack,starRows(),split?tid:null,starPhase())\n")
        s = swap(s, "страница сверяется со связкой до кадра",
                 " if(star()&&page==='inbox'&&wide()){page='chat';book.starAuto=true}\n",
                 " if(star()&&page==='inbox'&&wide()){page='chat';book.starAuto=true}\n hostSync()\n")
        s = swap(s, "поворот планшета перерисовывает и очередь",
                 " if(star()||op()&&page==='chat')paint()\n", " if(star()||op())paint()\n")
        s = swap(s, "окно закрылось — отложенный кадр",
                 " modal='';stack.inert=false;over.replaceChildren();viewer=null\n",
                 " modal='';stack.inert=false;over.replaceChildren();viewer=null;hostClosed()\n")
        s = cut(s, "имитация доставки", "function attempt(m,t){")
        s = cut(s, "сценарии макета", "function simulate(v){")
        s = cut(s, "вход в переписку — с сервера", "function enter(id,p='chat'){")
        s = cut(s, "назад — в место входа", "function goBack(){")
        s = swap(s, "свои действия",
                 " switch(k){\n", " if(hostAct(k,arg,t,d,m,j))return\n switch(k){\n")
        s = swap(s, "переключатель ролей",
                 " case 'role':\n   if(role!==arg){\n     const old=tid\n"
                 "     ui.querySelectorAll(':scope > .as-curtain').forEach(el=>el.remove())\n"
                 "     book.starInbox?.reset()\n     if(arg==='star')return demoStar()\n"
                 "     role=arg\n"
                 "     enter(staff()||clientThread(old)?old:1,op()&&!wide()?'queue':'chat')\n"
                 "   }\n   break\n", "")
        s = swap(s, "строка списка STAR открывает переписку с сервера",
                 " case 'starRow':\n   if(star()&&get(id)?.messages.some(v=>v.delivery==='ok')){\n"
                 "     if(page==='chat'&&id===tid){book.starAuto=false;return}\n"
                 "     haptic('select');enter(id)\n   }\n   break\n",
                 " case 'starRow':starPick(id);break\n")
        s = swap(s, "переключатель языка",
                 " case 'lang':lang=lang==='ru'?'en':'ru';paint();break\n", "")
        s = swap(s, "сценарии", " case 'demo':show('demo');break\n case 'sim':simulate(arg);break\n", "")
        s = swap(s, "бот поддержки",
                 " case 'bot':case 'manage':case 'take':case 'transfer':case 'note':show(k);break\n",
                 " case 'bot':close();hostCall('bot');break\n"
                 " case 'manage':case 'take':case 'transfer':case 'note':show(k);break\n")
        s = swap(s, "звонок: нужен подтверждённый номер",
                 " case 'call':if(role==='client'){haptic('light');show('call')}break\n",
                 " case 'call':if(role==='client'&&callReady()){haptic('light');show('call')}break\n")
        s = swap(s, "просьба перезвонить — на сервере",
                 " if(offline)return toast(l('Нет сети','Offline'))\n"
                 " if(k==='called'&&t.agent!==me)return toast('Сначала возьмите обращение')\n"
                 " if(k==='called'?!op():role!=='client')return\n"
                 " t.call=k==='request'\n"
                 " if(t.call){t.prospect=false;if(t.phase==='done')t.phase=t.agent?'work':'new'}\n",
                 " if(arg!=='ok')return void callAsk(k,t)\n")
        s = swap(s, "связь восстановить — опросом",
                 " case 'online':offline=false;if(d.edit)d.edit.issue='';paint();break\n",
                 " case 'online':offline=false;if(d.edit)d.edit.issue='';paint();pollNow();break\n")
        s = swap(s, "повтор загрузки",
                 " case 'retryload':broken='';paint({bottom:true});break\n",
                 " case 'retryload':reload();break\n")
        s = swap(s, "повтор доставки в Telegram",
                 " case 'tg':if(m?.tg&&!offline){m.tg=false;t.deliveryIssue=t.messages.some(x=>x.tg);"
                 "paint();toast('Повтор принят Telegram')}else if(offline)toast('Нет сети');break\n",
                 " case 'tg':void tgRetry(t,m);break\n")
        s = swap(s, "удаление у себя — на сервере",
                 " case 'hideNow':removeFromChat(t,m);break\n",
                 " case 'hideNow':void hideAsk(t,m);break\n")
        s = swap(s, "заметка — на сервере",
                 " case 'saveNote':t.note=$('.as-memo').value.trim();close();"
                 "toast('Заметка сохранена для команды');break\n",
                 " case 'saveNote':void noteSave(t);break\n")
        a = s.index(" case 'claim':case 'handover':case 'resolve':case 'reopen':case 'helped':\n")
        tail = " close(modal!=='manage');paint({bottom:true});break\n }\n}\n"
        b = s.index(tail, a)
        if s.count(tail) != 1:
            raise BuildError("замена «действия с обращением»: хвост найден не один раз")
        s = (s[:a] + " case 'claim':case 'handover':case 'resolve':case 'reopen':case 'helped':"
             "void threadAct(k,t,arg);break\n }\n}\n" + s[b + len(tail):])
        s = swap(s, "поиск клиента",
                 "if(e.target.matches('.as-find input')){query=e.target.value;"
                 "$('.as-results').innerHTML=results()}",
                 "if(e.target.matches('.as-find input')){query=e.target.value;"
                 "$('.as-results').innerHTML=results();findAsk()}")
        s = swap(s, "Enter у оператора с настоящей клавиатурой",
                 "if(e.target===field()&&e.key==='Enter'&&!e.isComposing&&(e.ctrlKey||e.metaKey))"
                 "{e.preventDefault();send()}",
                 "if(e.target===field()&&e.key==='Enter'&&!e.isComposing&&(e.ctrlKey||e.metaKey||"
                 "enterSends(e))){e.preventDefault();send()}")
        s = swap(s, "прочитано — и на сервере",
                 " if(pinned&&!staff())current().unread=0\n",
                 " if(pinned&&!staff())current().unread=0\n seen()\n")
        s = swap(s, "первый кадр рисует связка",
                 "paint({bottom:true})\nif(window.location?.hash==='#voice')demoVoiceDraft()\n", "")
        s = cut(s, "пример профиля", "function demoProfile(open=true){")
        s = cut(s, "пример списка STAR", "function demoStar(){")
        s = swap(s, "стартовые адреса макета: профиль",
                 "if(['#profile','#sergey'].includes(window.location?.hash))"
                 "demoProfile(window.location.hash==='#profile')\n", "")
        s = swap(s, "стартовые адреса макета: STAR",
                 "if(window.location?.hash==='#star'||(!window.location?.hash&&"
                 "document.body?.hasAttribute('data-star-demo')))demoStar()\n", "")
    elif name == "profile":
        s = swap(s, "профиль — только из настоящего источника",
                 "   const view=source?(source.view()||source.begin()):"
                 "typeof demoContacts!=='undefined'?demoContacts.model(t):null\n",
                 "   const view=source?(source.view()||source.begin()):null\n")
        s = swap(s, "подсказка макета про Telegram",
                 "     if(result==='preview')notice(pane,'Демо · Здесь откроется личный чат в Telegram')\n",
                 "")
        s = swap(s, "версия 18: значок на аватаре в шапке чата, его слова — в подписи кнопки",
                 "   const identity=button('person',avatar(t.name)+`<span class=\"as-grow\"><strong>"
                 "<span>${name}</span>${icon('right',14)}</strong><small>${esc(subtitle)}</small></span>`,"
                 "'as-id-trigger','aria-label=\"Профиль клиента · '+name+'\" aria-haspopup=\"dialog\"')\n",
                 "   const flags=t.client\n"
                 "   const status=asAvatarStatus.label(flags)\n"
                 "   const identity=button('person',asAvatarStatus.wrap(avatar(t.name),flags)+`<span class=\"as-grow\"><strong>"
                 "<span>${name}</span>${icon('right',14)}</strong><small>${esc(subtitle)}</small></span>`,"
                 "'as-id-trigger','aria-label=\"Профиль клиента · '+name+(status?' · '+status:'')+'\" "
                 "aria-haspopup=\"dialog\"')\n")
        s = swap(s, "версия 18: значок на миниатюре профиля в меню",
                 "   const profile=button('person',avatar(p.name)+`<span class=\"as-grow\"><b>Профиль клиента</b>"
                 "<small>${esc(p.name)}</small></span>`+icon('right',17),'as-id-row')\n",
                 "   const profile=button('person',asAvatarStatus.wrap(avatar(p.name),p)+`<span class=\"as-grow\">"
                 "<b>Профиль клиента</b><small>${esc(p.name)}</small></span>`+icon('right',17),'as-id-row')\n")
        s = swap(s, "версия 18: жёлтой галочки у имени больше нет",
                 "   const since=date(p.since),label=statusLabel(p),verified=p.verified&&!p.banned\n"
                 "   const badge=verified?`<span class=\"as-id-check\" role=\"img\" aria-label=\"Клиент проверен\">"
                 "${icon('yes',14)}</span>`:''\n",
                 "   const since=date(p.since),label=statusLabel(p),verified=asAvatarStatus.state(p)==='verified'\n")
        s = swap(s, "версия 18: значок на большом аватаре профиля",
                 "     ${avatar(p.name,true)}\n"
                 "     <div class=\"as-grow\"><h2 id=\"as-id-name\"><span>${esc(p.name)}</span>${badge}</h2>\n",
                 "     ${asAvatarStatus.wrap(avatar(p.name,true),p)}\n"
                 "     <div class=\"as-grow\"><h2 id=\"as-id-name\"><span>${esc(p.name)}</span></h2>\n")
        # Свежие отметки клиента при открытом профиле или меню: окно рисуется заново тем же
        # кадром, что после загрузки профиля, — вкладка, фокус и место прокрутки остаются.
        # Для этого хвост загрузки вынесен в свою функцию; сама загрузка зовёт её же.
        s = swap(s, "кадр открытого профиля — своей функцией",
                 "   const history=tab\n   const focused=document.activeElement?.dataset?.act\n",
                 "   return redraw(sheet)\n }\n"
                 " function redraw(sheet=over.querySelector('[role=\"dialog\"]')){\n"
                 "   if(!sheet||leaving||!valid())return\n"
                 "   const history=tab\n   const focused=document.activeElement?.dataset?.act\n")
        # Пока окно ещё раскрывается, его содержимое не подменяют (как и загрузка профиля).
        s = swap(s, "кадр открытого профиля доступен связке",
                 " return {header,menu,html,act,motion,reset,hydrate}\n",
                 " function renew(){\n"
                 "   const run=tracks[0]\n"
                 "   if(run?.playState==='running'&&run.finished)run.finished.then(()=>redraw(),()=>redraw())\n"
                 "   else redraw()\n"
                 " }\n"
                 " return {header,menu,html,act,motion,reset,hydrate,renew}\n")
    elif name == "star-inbox":
        s = swap(s, "версия 18: значок на аватаре в строке списка STAR",
                 "   return button('starRow:'+r.id,avatar+'<span class=\"as-grow\">' +title+context+",
                 "   return button('starRow:'+r.id,asAvatarStatus.wrap(avatar,r)+'<span class=\"as-grow\">' +title+context+")
    elif name == "star-data":
        s = swap(s, "версия 18: строка списка STAR несёт два признака клиента",
                 "          username,order,updated:Number.isFinite(ms)?ms:null,preview,...staffFields(t,serverTime),\n"
                 "          author:t.last_role==='operator'?'op':t.last_role==='user'?'client':''})\n",
                 "          username,order,updated:Number.isFinite(ms)?ms:null,preview,...staffFields(t,serverTime),\n"
                 "          verified:typeof t.verified==='boolean'?t.verified:undefined,\n"
                 "          banned:typeof t.banned==='boolean'?t.banned:undefined,\n"
                 "          author:t.last_role==='operator'?'op':t.last_role==='user'?'client':''})\n")
    return s


def patch_css(name: str, s: str) -> str:
    if name == "style":
        s = swap(s, "ширина оператора — классом страницы, а не панелью ролей",
                 "#as-support:has(.as-roles [data-act=\"role:op\"][aria-pressed=true]) .as-ui"
                 "{width:100%;max-width:1180px}\n", "")
    elif name == "profile":
        s = swap(s, "версия 18: стили жёлтой галочки у имени убраны",
                 "#as-support .as-id-check{width:18px;height:18px;background:#e9c787;display:grid;"
                 "place-items:center;color:#261f17;border-radius:50%;flex:none}\n"
                 "#as-support .as-id-check svg{stroke-width:3}\n", "")
    return s


SHELL = ('<div id="as-support" lang="ru"><div class="as-stage"><div class="as-ui" '
         'aria-label="Поддержка AMBAR"><div class="as-stack"></div><div class="as-over"></div>'
         '<div class="as-hidden-status" role="status" aria-live="polite"></div>'
         '<div class="as-toast" role="status" aria-live="polite"></div>'
         '<input class="as-files" aria-label="Выбрать фото" type="file" accept="image/*" multiple hidden>'
         '<input class="as-camera" aria-label="Сделать снимок" type="file" accept="image/*" '
         'capture="environment" hidden></div></div></div>')

HEAD = "/* Экран поддержки AMBAR. Собран tools/build_support_ui.py из support_ui/ — руками не править. */\n"


def build() -> tuple[str, str]:
    check_manifest()
    parts = [patch_js(n, _read(PKG / f"{n}.js")) for n in JS]
    parts.append(_read(SRC / "adapter.js"))
    body = "\n;\n".join(parts)
    for left in ("voiceExample", "demoVoiceDraft", "demoTranscriptReady", "simulate(", "seed()",
                 "navigation()", "sim:", "role:op", "Сценарии макета", "В макете",
                 "demoContacts", "starExamples", "demoStar", "demoProfile", "data-star-demo",
                 "Демо ·"):
        if left in body:
            raise BuildError(f"в сборке остался демо-код пакета: {left}")
    js = (HEAD + "(function(){'use strict';\n"
          "const SHELL=" + _js_str(SHELL) + ";\n"
          "let made=null;\n"
          "window.AmbarSupport={mount:function(host,cfg){\n"
          "if(made)return made;\n"
          "host.innerHTML=SHELL;\n"
          "const root=host.querySelector('#as-support');\n"
          + body + "\n"
          "return made=API;\n"
          "}};\n})();\n")
    css = HEAD + "\n".join(patch_css(n, _read(PKG / f"{n}.css")) for n in CSS) + "\n" + _read(SRC / "host.css")
    return js, css


def _js_str(s: str) -> str:
    return "'" + s.replace("\\", "\\\\").replace("'", "\\'") + "'"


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
            print("support_ui/pkg.sha256 записан:", len(manifest()), "файлов")
            return 0
        js, css = build()
        node_check(js)
        if "--check" in argv:
            ok = (OUT_JS.is_file() and OUT_CSS.is_file()
                  and _read(OUT_JS) == js and _read(OUT_CSS) == css)
            print("vendor/ambar-support.* " + ("совпадает со сборкой" if ok else "НЕ совпадает со сборкой"))
            return 0 if ok else 1
        OUT_JS.write_text(js, encoding="utf-8")
        OUT_CSS.write_text(css, encoding="utf-8")
        print(f"собрано: {OUT_JS.relative_to(ROOT)} {len(js) // 1024} КБ, "
              f"{OUT_CSS.relative_to(ROOT)} {len(css) // 1024} КБ")
        return 0
    except BuildError as e:
        print("СБОРКА НЕ УДАЛАСЬ:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
