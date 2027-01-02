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

# Порядок — как в build.cjs пакета. Рассыпание (dissolve.js) — своё: print.js и dust.js.
JS = ["playback", "presence", "gestures", "row-actions", "account", "invites", "shared", "theme-picker",
      "profile", "group-profile", "tab-lens", "hub", "record", "folders", "folder-editor", "inbox-tools",
      "thread-search", "inbox-search", "call-profile", "chat"]
CSS = ["theme", "playback", "actions", "reply", "hub", "row-actions", "account", "invites", "shared",
       "profile", "group-profile", "patterns", "theme-picker", "inbox", "inbox-tools", "thread-search", "inbox-search",
       "call-profile", "tab-lens", "folders", "folder-editor"]
# Запись голосового и кружка — наша (pen.js, pen.css), а из пакета берём только сборку обрезанного: всё от этой строки и ниже.
FROM = {"record": "// Physical export for edited takes\n"}

# Наши стили — после пакетных, обвязка последней.
OURS = ["menu", "react", "pins", "ask", "paper", "deck", "pen", "host", "voice", "round", "foot", "ref", "list", "pick", "tall", "fold", "reel", "relay", "viewer", "note"]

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
BURST = (SRC / "burst.js").read_text(encoding="utf-8")
# Реакции: все эмодзи со словами для поиска и свои, нарисованные.
EMOJI = (SRC / "emoji.js").read_text(encoding="utf-8")
OWN = (SRC / "own.js").read_text(encoding="utf-8")
# Карточка человека и группы раскрывается из плашки в шапке чата (вместо полёта фото из пакета).
UNFOLD = (SRC / "unfold.js").read_text(encoding="utf-8")
# Файлы рядами: значок, имя, вес и дата — одни и те же в карточке человека и группы; ряды карточки человека — внутри shared.js.
PAPER = (SRC / "paper.js").read_text(encoding="utf-8")
SHELF = (SRC / "shelf.js").read_text(encoding="utf-8")
# Плеер сверху: вид полоски и листание дорожек. Место и ход — в glide.js.
DECK = (SRC / "deck.js").read_text(encoding="utf-8")
# Удалённое сообщение рассыпается: снимок с него и пыль на видеокарте.
DUST = (SRC / "print.js").read_text(encoding="utf-8") + (SRC / "dust.js").read_text(encoding="utf-8")
# Меню сообщения — целиком наше: на месте прежнего в chat.js.
MENU = (SRC / "menu.js").read_text(encoding="utf-8")
# Лист «Ещё реакции», в который раскрывается полоса над сообщением: наборы, поиск, загиб у нижнего края.
MOODS = (SRC / "moods.js").read_text(encoding="utf-8")
# Реакции — тоже целиком наши: ряд под сообщением, полёт из меню, всплеск и лента, которая под них расступается.
REACT = (SRC / "react.js").read_text(encoding="utf-8")

# Голосовое: волна, кнопка, расшифровка, точка «не прослушано» (voice.css). Кружок: в ленте, посреди экрана и маленький в углу (round.css).
VOICE = (SRC / "voice.js").read_text(encoding="utf-8")
ROUND = (SRC / "round.js").read_text(encoding="utf-8")
# Нижний ряд чата: запись уступает место «Отправить» (foot.css).
FOOT = (SRC / "foot.js").read_text(encoding="utf-8")

# Закреплённые: плашка под шапкой, переход к сообщению и подсветка.
PINS = (SRC / "pins.js").read_text(encoding="utf-8")
# Высокая карточка: поднимается снизу, раздел под ней отъезжает вглубь. В ней все закреплённые и лист «Переслать».
TALL = (SRC / "tall.js").read_text(encoding="utf-8")
# Вопрос посреди экрана — «Хотите открепить это сообщение?».
ASK = (SRC / "ask.js").read_text(encoding="utf-8")
# Выбрать сообщения: шапка, галочки, корзина с меню, «удалить у себя» с отменой, «поделиться» (pick.css).
PICK = (SRC / "pick.js").read_text(encoding="utf-8")
# Переслать: лист с чатами и плашка над полем ввода (relay.css). Строка поиска в нём складывается (fold.js).
RELAY = (SRC / "relay.js").read_text(encoding="utf-8")
FOLD = (SRC / "fold.js").read_text(encoding="utf-8")
# Знак на кнопке записи: микрофон перетекает в камеру и обратно, кнопка набухает под пальцем.
KIND = (SRC / "kind.js").read_text(encoding="utf-8")
# Список под прозрачной шапкой: чаты, контакты и звонки — поиск и вкладки едут вместе со строками (reel.css).
REEL = (SRC / "reel.js").read_text(encoding="utf-8")
# Фото во весь экран: сам просмотр, один на чат и на карточку человека (viewer.css), и что с ним делает чат.
VIEWER = (SRC / "viewer.js").read_text(encoding="utf-8")
SHOTS = (SRC / "shots.js").read_text(encoding="utf-8")
ROWS = (SRC / "rows.js").read_text(encoding="utf-8")
# Как сменяются вкладки «Контакты · Звонки · Чаты» — внутри hub.js.
TABS = (SRC / "tabs.js").read_text(encoding="utf-8")

# Что из файла пакета вынуто целиком: (имя, с какой строки, до какой, что вместо). Обе строки в файле по одной; None — до конца.
CUT = {
    # Вид полоски плеера — наш (deck.css); в пакете ниже него лежит вид файлов в переписке, он остаётся.
    # Вид выбора сообщений — наш (pick.css).
    "reply.css": [
        ("reply.cut-pick", "/* Each command lives on its own surface. The conversation remains visible between them. */\n",
         "@container amteam (max-width:365px){\n #amt .batchHead{", ""),
        # Вид голосового, расшифровки и кружка — наш (voice.css, round.css).
        ("reply.cut-speech", "/* Speech opens underneath the existing player and timestamp. The grid\n", None, ""),
    ],
    "theme.css": [
        ("theme.cut-voice", "#amt .bub.voice{width:273px;max-width:calc(100% - 12px);padding:8px 10px 8px 8px}\n",
         "#amt .bub .quote{display:flex;flex-direction:column;", ""),
    ],
    "actions.css": [
        ("actions.cut-pick", "#amt .batch{display:flex;align-items:center;gap:5px;", "#amt .dissolveLayer{position:absolute;overflow:hidden;", ""),
        ("actions.cut-dust", "#amt .dissolveLayer .dustSource,#amt .dissolveLayer .messageDust{position:absolute;", "@keyframes teamChoose{from{transform:translateX(-22px)}}\n", ""),
        # Вид кружка и просмотра фото — наш (round.css, viewer.css).
        ("actions.cut-round", "/* Round video messages use the wallpaper directly, with two compact time labels. */\n", None, ""),
    ],
    "playback.css": [
        ("play.cut-look", "/* One persistent player. Only the visible pane reserves a slot for it.\n",
         "/* A document or a music track uses one control. The date shares the second\n", ""),
        ("play.cut-disc", "/* A single shape can reverse from any intermediate point on a quick second tap.\n",
         "#amt .file[aria-busy=true] .fileDisc::after{\n content:", ""),
    ],
    "playback": [
        ("play.cut-view", " const glyph=d=>'<svg width=\"24\" height=\"24\"", " root.prepend(bar)\n",
         " const presets=[.5,1,1.5,2]\n bar.innerHTML=deckHtml(presets)\n"),
        # Подписи: название и под ним чья запись; пока едет следующая — уже её.
        ("play.cut-caption", " // Navigation also changes the caption while the decoder is paused.\n", " function draw(){\n",
         " // Чат сменили — у записи из группы меняется вторая строка.\n"
         " function refreshCaption(){\n"
         "   const it=item||coming\n"
         "   if(!it)return\n"
         "   const {file,music,room,author}=it,sender=get(author).name,group=groupName(room)\n"
         "   const name=music?deckTitle(file):sender\n"
         "   it.secondary=music?sender:(file.voice||file.round)&&group||mediaKind(file)\n"
         "   const kind=$('.pbKind'),label=name+', '+it.secondary+'. Перейти к сообщению'\n"
         "   deckName($('.pbCaption strong'),name)\n"
         "   if(!scrubbing&&kind.textContent!==it.secondary)kind.textContent=it.secondary\n"
         "   if(info.getAttribute('aria-label')!==label)info.setAttribute('aria-label',label)\n"
         " }\n"),
    ],
    "shared": [
        ("shared.cut-rows", " function linkRow({m,url}){\n", "\n // One temporary URL per consumer. A stale completion", SHELF),
        ("shared.cut-sound", " // The library mirrors the messenger player. Its rows can go away while a track plays.\n", " function syncAudio(){\n", ""),
    ],
    "group-profile": [
        ("group.cut-resource", " function resource(m,urls){\n", " function panels(){\n",
         " const resource=(m,urls)=>paperResource(m,urls,{btn,icon,esc,summary,get})\n"),
    ],
    # Ряд папок нужен и листу «Переслать»: разметка у них одна. Строки чатов — тоже (SWAPS["inbox.css"]).
    "hub": [
        ("hub.cut-glide", " let moving=[],skin,tail\n", " // An immediate gesture always belongs to the real controls, never the motion layer.\n", TABS),
    ],
    "inbox-tools": [
        # Архив уехал под шапку целиком — сворачивается, а строки стоят, где стояли. Ждём, пока список остановится:
        # прокрутка, переставленная на ходу, теряет разгон.
        ("tools.cut-tuck", " on(rows,'scroll',()=>{\n", " // Preserve the outgoing page as a non-interactive visual layer while the\n",
         " let resting=0,isHeld=false\n"
         " const rest=()=>{clearTimeout(resting);if(available&&shown&&!pull&&!isHeld)resting=setTimeout(tuck,140)}\n"
         " function tuck(){\n"
         "   const y=reel.scrollTop,height=available&&shown&&!pull&&!isHeld?rows.querySelector('.archiveSlot')?.offsetHeight:0\n"
         "   if(!height||y<height+FOLD.high)return\n"
         "   rows.classList.add('pulling');hideArchive()\n"
         "   reel.scrollTop=y-height\n"
         "   rows.classList.remove('pulling')\n"
         " }\n"
         " on(reel,'scroll',rest,{passive:true})\n"
         " on(reel,'touchstart',()=>{isHeld=true;clearTimeout(resting)},{passive:true})\n"
         " for(const end of ['touchend','touchcancel'])on(reel,end,e=>{if(!e.touches.length){isHeld=false;rest()}},{passive:true})\n"),
    ],
    "folders": [
        ("folders.cut-tabs", "     const parts=[all,...fs].map(f=>{\n", "     const changed=parts!==signature\n", "     const parts=tabs(rooms)\n"),
    ],
    "chat": [
        ("chat.cut-settle", "// An open chat and its profile share a portrait and a title. Keep the\n",
         "// Edit changes the current profile in place. Keep the portrait, navigation\n", ""),
        ("chat.cut-flight", "function teamProfileMotion(motion,page,room,closing=false){\n",
         "function mountTeam(root,service,host={}){\n", ""),
        ("chat.cut-react-row", " function reactionRow(m){\n", " // Group by the server's batch key, never by date or identical send times.\n", REACT),
        ("chat.cut-play", " function updatePlay(){\n", " function validatePlayback(){\n",
         " function stopTrack(){playback?.stop()}\n"
         " async function play(k,jumpTo){\n"
         "   const m=msg(k)\n"
         "   if(!m?.file||rec?.active())return\n"
         "   if(m.file.round)return toggleRound($('.feed .roundNote[data-note=\"'+k+'\"]'))\n"
         "   await playback.audio(id,m,jumpTo)\n"
         " }\n"),
        ("chat.cut-voice", " const waveCache=new Map(), waveBars=40\n",
         " // One transport drives both the top player and the button in the current room.\n", VOICE + ROUND + FOOT),
        ("chat.cut-controls", " // An exiting menu releases interaction immediately. Only the two controls\n",
         " function closeOverlay(resumeRound=true,dismissMs=200){\n", ""),
        ("chat.cut-heart", " async function heart(mid){\n", " function respond(mid,feedback=true){\n", ""),
        ("chat.cut-pulse", " function pulseReaction(mid,emoji,source){\n", " function renderPins(){\n", ""),
        ("chat.cut-jump", " function jump(mid,pattern){\n", " const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches\n", ""),
        ("chat.cut-confirm", " function confirm(label,action,", " function respond(mid,feedback=true){\n", ""),
        ("chat.cut-pick", " function togglePick(mid){\n", " // Freeze the exact scope shown in the confirmation. A refreshed selection\n",
         PICK + " const externalSharing=true\n" + RELAY),
        ("chat.cut-erase", " // Freeze the exact scope shown in the confirmation. A refreshed selection\n", " function palette(mid,initial){\n", ""),
        ("chat.cut-pins", " function renderPins(){\n", " // ── выбрать сообщения ──\n", TALL + PINS + ASK),
        ("chat.cut-relay-cases", "   case 'forward':showForward(albumIds(+k));break\n", "   case 'eraseMany':askErase();break\n",
         "   case 'forward':openRelay(loadHaul(albumIds(+k)));break\n"
         "   case 'forwardMany':openRelay(loadHaul([...marked]));break\n"
         "   case 'relayTo':await relayTo(k==='u'?personRoom(z)?.id||'u:'+z:k);break\n"
         "   case 'relayKind':kindRelay(k);break\n"
         "   case 'relaySide':sideRelay(+k);break\n"
         "   case 'relayRest':seekRelay(false);break\n"
         "   case 'relayMany':manyRelay();break\n"
         "   case 'relaySend':await sendRelay();break\n"
         "   case 'askHaul':askHaul();break\n"
         "   case 'haulAway':openRelay(haul);break\n"
         "   case 'haulOff':dropHaul();break\n"),
        ("chat.cut-pins-case", "   case 'pins':pinsDialog();break\n", "   case 'pick':togglePick(+k);break\n",
         "   case 'pinned':await toPin();break\n"
         "   case 'pin':case 'unpin':await act('pin',{id:+k,active:a==='pin'});pinAim=null;renderPins();break\n"
         "   case 'pins':openPins();break\n"
         "   case 'pinGo':closeOverlay();await route('jump',k);break\n"
         "   case 'unpinAll':{const ids=pinned(room()).map(p=>p.id);closeOverlay();unpin(ids);break}\n"
         "   case 'pinOff':askUnpin();break\n"
         "   case 'unpinNow':closeOverlay();unpin([+k]);break\n"
         "   case 'undoBack':undoBack();break\n"),
        ("chat.cut-erase-home", "   if(modal==='erase'){\n", "   const restoreClip=attachment?.plus\n", ""),
        ("chat.cut-react-route", "   const fromPalette=a==='react'", "   if(profile.active()&&(\n     (hub.page()==='contacts'",
         "   if(modal==='options'&&!['palette','react','delete','eraseAll','eraseMine'].includes(a)){menuExit=a;closeOverlay()}\n"),
        ("chat.cut-react-case", "   case 'react':{\n", "   case 'options':options(+k);break\n",
         "   case 'react':mood(+k,z,node?.closest('.mmSet,.mmKeys')&&node);break\n"),
        ("chat.cut-menu-home", "   if(modal==='options'){\n     $('.feed .menuSource')",
         "   if(modal==='photos')gallery.reset()\n",
         "   if(modal==='options')shutMenu()\n   const isOver=tall&&gallery.active()\n   if(tall)shutTall()\n   if(modal==='erase')shutErase()\n   dropAsk()\n"
         "   if(isOver)return backToShot()\n"),
        ("chat.cut-menu", " function palette(mid,initial){\n", "\n async function refresh(force=false,restoreCount=0){\n", MENU + MOODS),
    ],
}
# Запись голосового и кружка в браузере и кнопка записи вообще.
PEN = (SRC / "pen.js").read_text(encoding="utf-8")

# файл → [(имя замены, что стоит в пакете, что ставим, сколько раз)]
#
# Отклик (haptic): пакет зовёт haptic() без слова о том, что случилось. Замены с «feel» в имени называют вид
# удара — selection, light, medium, soft, rigid, success, warning, error; чем и когда бить, решает одна точка
# в связке (feel в team_ui/adapter.js), а страница переводит вид на язык телефона.
SWAPS = {
    "inbox.css": [
        ("inbox.relay", "#amt .inbox .swipeRow", "#amt :is(.inbox,.relay) .swipeRow", 14),
        ("inbox.reel", "#amt .inbox>.rows{background:#000}\n", "", 1),
    ],
    # Прокручивается не .rows, а весь список вместе с поиском и вкладками — .reel (reel.css).
    "hub.css": [
        ("hub.reel", "#amt .layout .rows,#amt .hubScroll{padding:", "#amt .layout .reel,#amt .hubScroll{padding:", 1),
        ("hub.reel-low", " #amt .hubScroll,#amt .layout .rows{padding-bottom:70px}\n", " #amt .hubScroll,#amt .layout .reel{padding-bottom:70px}\n", 1),
    ],
    "inbox-tools.css": [
        ("tools.reel", "#amt .inbox.archived:not(.editingRooms) .rows{", "#amt#amt .inbox.archived:not(.editingRooms) .reel{", 1),
    ],
    "folders.css": [
        ("folders.reel", "#amt .inbox>.rows{touch-action:", "#amt .inbox>.reel{touch-action:", 1),
        ("folders.reel-page", "#amt .inbox>.fdAdjacent{", "#amt .reel>.fdAdjacent{", 1),
    ],
    "invites.css": [
        ("invites.reel", "#amt .inbox>.invShelf{", "#amt .reel>.invShelf{", 2),
    ],
    "inbox-search.css": [
        ("search.reel", "#amt .inbox>.find ", "#amt .inbox .find ", 4),
    ],
    # Кружок без пузыря узнаём по классу: :has() пересчитывался бы на каждой перемене внутри.
    "theme.css": [
        ("theme.orb", ":not(.photoOnly):not(:has(.roundNote))", ":not(.photoOnly):not(.orb)", 2),
    ],
    "theme-picker.css": [
        ("picker.orb", ":not(.photoOnly):not(:has(.roundNote))", ":not(.photoOnly):not(.orb)", 3),
        ("picker.voice-night", "#amt .room[data-wallpaper]:not([data-wallpaper$=\"-day\"]) .line:not(.self) .bub.voice .letters:not(.on){background:#ffffff0f;color:#c4cbd7}\n"
         "#amt .room[data-wallpaper]:not([data-wallpaper$=\"-day\"]) .line:not(.self) .peaks{color:#d8e2f5}\n", "", 1),
        ("picker.voice-ink", ",.refClose,.letters,.bubbleActions,", ",.refClose,.bubbleActions,", 1),
        ("picker.voice-day", ":is(.quote strong,.quote,.transcript,.letters,.rail small){", ":is(.quote strong,.quote){", 1),
        ("picker.voice-white", ",.attach,.self .letters){color:white}", ",.attach){color:white}", 1),
        ("picker.voice-key", "#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .audioRow .play{color:#fff;background:var(--tEnd)}\n"
         "#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .rate{background:#e2edff}\n", "", 1),
        ("picker.voice-bub", "#amt .room[data-wallpaper] .line:not(.self) .bub.voice{background:var(--tBubble)}\n"
         "#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .bub.voice{box-shadow:inset 0 0 0 1px #1625500d}\n"
         "#amt .room[data-wallpaper$=\"-day\"] .line:not(.self) .letters{background:#e2edff}\n", "", 1),
    ],
    # Кнопка у музыки — та же, что у голосового (voice.css): знак вырезан в кружке.
    "playback.css": [
        ("play.disc-day", "#amt [data-wallpaper$=\"-day\"] .fileDisc{color:#fff;background:var(--tEnd)}\n"
         "#amt .line.self .fileDisc{color:var(--tStart,#7052ec);background:#fff}\n",
         "#amt [data-wallpaper$=\"-day\"] .documentFile .fileDisc{color:#fff;background:var(--tEnd)}\n"
         "#amt .line.self .documentFile .fileDisc{color:var(--tStart,#7052ec);background:#fff}\n", 1),
        ("play.disc-sign", "#amt .musicFile .fileDisc svg{width:21px;height:21px;fill:currentColor;stroke-width:1}\n", "", 1),
        ("play.disc-move", " #amt .musicFile .fileDisc::before{transition:clip-path .35s cubic-bezier(.22,.74,.24,1)}\n", "", 1),
    ],
    "reply.css": [
        ("reply.pick-narrow", " #amt .batchHead{padding-inline:7px;gap:4px}\n #amt .batchHead>*{font-size:13px;padding-inline:9px}\n", "", 1),
        ("reply.pick-tight", " #amt .batchHead>*{padding-inline:7px;font-size:12px}\n", "", 1),
        ("reply.pick-low", " #amt .batchHead,#amt .selecting>.batch{padding-block:5px}\n", "", 1),
        ("reply.pick-calm", " #amt .batchHead>*,#amt .selecting>.batch>*,#amt .compose .plus svg{", " #amt .compose .plus svg{", 1),
    ],
    "actions.css": [
        ("actions.pick-narrow", " #amt .batch{gap:1px;padding-inline:5px}\n #amt .batch strong{font-size:12px}\n"
         " #amt .batch .forwardMany{padding-inline:10px;font-size:13px;gap:5px}\n #amt .batch .ic{width:42px}\n", "", 1),
        ("actions.pick-come", "#amt .ref:not([hidden]),#amt .batch:not([hidden]){animation:", "#amt .ref:not([hidden]){animation:", 1),
        ("actions.pick-rows", "#amt .selecting .line.isPicked:before{inset-inline:-10px;border-radius:18px}\n", "", 1),
        ("actions.pick-choose", "@keyframes teamChoose{from{transform:translateX(-22px)}}\n", "", 1),
    ],
    # Один удар в тот миг, когда палец перешёл порог, и слабее — когда вернулся; само действие потом молчит.
    "gestures": [
        # В приложении ленту под пальцем останавливает оно само (ChatTouch.swift). В браузере это делает страница: взялись за
        # сообщение, строку или край — этим касанием лента больше не листается.
        ("gestures.hold-feed", " listen(window,'pointermove',move,{passive:true})\n",
         " listen(window,'pointermove',move,{passive:true})\n"
         " const isHeld=e=>drag?.mode?drag.mode!=='ignore':root.querySelector('.msgMenu')&&!e.target.closest('.msgMenu')\n"
         " if(!SLIDE?.isOn)listen(root,'touchmove',e=>{if(e.cancelable&&isHeld(e))e.preventDefault()},{passive:false})\n", 1),
        # Список чатов теперь прокручивается вместе с поиском и вкладками (reel.js); папки листают только по строкам.
        ("gestures.reel-shelf", "   const shelf=el.closest('.inbox>.invShelf')\n", "   const shelf=el.closest('.reel>.invShelf')\n", 1),
        ("gestures.reel", "scroll=shelf?shelf.parentElement.querySelector('.rows'):el.closest('.scroll'),", "scroll=el.closest('.scroll'),", 1),
        ("gestures.reel-hold", "e.target.closest('.inbox>.rows .chatRow[data-action^=\"room:\"]')", "e.target.closest('.inbox .rows .chatRow[data-action^=\"room:\"]')", 1),
        ("gestures.reel-pages", "const inbox=scroll?.matches('.inbox>.rows')&&!el.closest('.swActions,", "const inbox=scroll?.matches('.inbox>.reel')&&!el.closest('.reelBar,.foldSeat,.swActions,", 1),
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
   if(el.closest('.fdLayer,.chatKinds,.themeStage,.profileScreen,.callMount,.roundDial,input,textarea,:is(a,video,audio):not(.feed *),[contenteditable],.mic,.recordArea'))return pass&&{pass}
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
       suppress=true;reset();options(d.mid,now,d.pid)
     },PRESS.wait+PRESS.ms)
   }
""", 1),
        ("gestures.squeeze-moved", "   clearTimeout(d.timer);clearTap()\n", "   clearTimeout(d.timer);clearTap();if(d.squeeze)d.squeeze.drop()\n", 1),
        ("gestures.squeeze-left", "   clearTimeout(d.timer);clearTimeout(d.wheelTimer)\n",
         "   clearTimeout(d.timer);clearTimeout(d.wheelTimer);if(d.squeeze)d.squeeze.drop()\n", 1),
        # Кнопка, дорожка и цитата внутри сообщения — тоже сообщение: с них его держат и смахивают. Дорожку включённого голосового
        # палец перематывает (letters.js, scrub).
        ("gestures.inside", "   const b=feed&&bubbleAt(el)\n",
         "   const b=feed&&(bubbleAt(el)||el.closest('.bub :is(.play,.letters,.quote,.file,.folderCard)')?.closest('.bub'))\n   const rail=b&&el.closest('.rail')\n", 1),
        ("gestures.inside-hit", "   return {pass,scroll,panel,pick,b,edge,", "   return {pass,rail,isRow,scroll,panel,pick,b,edge,", 1),
        # Влево, чтобы ответить, тянут за всю строку, как в телеграме: от края до края экрана, а не за одно сообщение. Промежуток
        # и место рядом с датой — от той строки, что ниже. Удержание и два нажатия остаются у самого сообщения.
        ("gestures.row", " function inspect(e){\n", """ function takeRow(d,x){
   if(!d.b&&x<0&&d.isRow){
     const box=el=>el.getBoundingClientRect(),row=[...d.scroll.querySelectorAll('.line[data-mid]')].find(row=>box(row).bottom>d.startY)
     const day=row?.previousElementSibling
     if(row&&box(day?.matches('.day')?day:row).top-12<=d.startY){d.b=row.querySelector('.bub');d.mid=+row.dataset.mid}
   }
   return d.b?.isConnected
 }
 function inspect(e){
""", 1),
        ("gestures.row-hit", "   const edge=feed&&e.clientX-feed.getBoundingClientRect().left<=25\n",
         "   const isRow=feed&&!el.closest('.day,.older')\n   const edge=feed&&e.clientX-feed.getBoundingClientRect().left<=25\n", 1),
        ("gestures.row-start", "     }else if(d.b&&d.b.isConnected&&allowReply(d.mid)){\n", "     }else if(takeRow(d,x)&&allowReply(d.mid)){\n", 1),
        ("gestures.row-wheel", "!hit.b&&!(horizontal<0&&(hit.edge||hit.plain))", "!hit.b&&!(horizontal<0?hit.edge||hit.plain:hit.isRow)", 1),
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
    "row-actions": [
        ("row.reel", "if(e.target.matches?.('.rows')&&", "if(e.target.matches?.('.reel')&&", 1),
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
        ("play.rate-out", "   clearTimeout(hold)\n   menu.hidden=!open\n", "   clearTimeout(hold)\n   if(!open)twinOut(menu,'scale(.3)',true)\n   menu.hidden=!open\n   if(open)deckPop(menu)\n", 1),
        # coming — запись, за которой уже поехали: полоска подписана ею, а звука ещё нет.
        ("play.coming", " let item=null,speed=1,generation=0,hold,held=false,scrubbing=false\n",
         " let item=null,coming=null,spare=null,speed=1,generation=0,hold,held=false,scrubbing=false\n", 1),
        # Запускаем сами — значит, играет: значок не успевает моргнуть стрелкой.
        ("play.starts", "playing=!media.paused&&!media.ended\n", "playing=(!media.paused||!!item.starts)&&!media.ended\n", 1),
        ("play.starts-on", "   const active=item={room,id:m.id,author:m.author,file,media,owned,music,events:new AbortController()}\n",
         "   const active=item={room,id:m.id,author:m.author,file,media,owned,music,starts:owned||!!file.round,events:new AbortController()}\n   coming=null\n", 1),
        # Зазвучало — голосовое и кружок прослушаны; кончились — следом идёт следующее в чате. Музыка ходит своим списком.
        ("play.began", "   const on=(key,fn)=>media.addEventListener(key,fn,{signal:active.events.signal})\n",
         "   const on=(key,fn)=>media.addEventListener(key,fn,{signal:active.events.signal})\n"
         "   let isFresh=!music\n"
         "   on('playing',()=>{active.starts=false;if(isFresh){isFresh=false;began(active)}})\n"
         "   on('pause',()=>{active.starts=false})\n", 1),
        ("play.next", "   const complete=()=>{if(item===active&&!skipBy(1))stop()}\n",
         "   const complete=()=>{\n"
         "     if(item!==active)return\n"
         "     spare=owned?media:null\n"
         "     if(!skipBy(1)&&!next(active))stop()\n"
         "     spare=null\n"
         "   }\n", 1),
        ("play.hooks", ",jump,finished,queue}){\n", ",jump,finished,began,next,wake,orb,queue}){\n", 1),
        ("play.starts-off", "   try{await active.media.play()}catch(e){if(e.name!=='AbortError')error(active)}\n",
         "   try{await active.media.play()}catch(e){if(e.name!=='AbortError')error(active)}\n"
         "   if(active.starts){active.starts=false;if(active===item)draw()}\n", 1),
        # Скорость пишется «1X», а вслух — «1×»; у музыки она есть только у длинной, как в телеграме.
        ("play.rate-text", "   if($('.pbRate span').textContent!==label||!rate.hasAttribute('title')){\n     $('.pbRate span').textContent=label\n",
         "   const isShort=item.music&&!(end>600)\n   if(rate.hidden!==isShort)rate.hidden=isShort\n"
         "   if(rate.dataset.rate!==label){\n     rate.dataset.rate=label\n     $('.pbRate span').textContent=label.replace('×','X')\n", 1),
        ("play.rate-menu", "     $('output').textContent=label\n", "     $('output').textContent=label.replace('×','x')\n", 1),
        # keep: на это место уже едет другая запись — полоска не уходит.
        ("play.keep", " function stop(){\n   generation++\n   const prev=item\n   if(!prev)return\n",
         " function stop(keep){\n   generation++\n   const prev=item\n   coming=null\n   options(false)\n   if(keep!==true)bar.hidden=true\n   if(!prev)return\n", 1),
        ("play.keep-rest", "   scrubbing=false\n   options(false)\n   bar.hidden=true\n", "   scrubbing=false\n", 1),
        ("play.keep-next", "   stop()\n   const key=generation\n",
         "   expect(room,m)\n   const key=generation\n", 1),
        ("play.expect", " async function audio(room,m,fraction){\n",
         " // Запись ещё едет с сервера. Полоска, если уже стоит, подписана ею; закрыли или включили другое — ответ говорит «нет».\n"
         " function expect(room,m){\n"
         "   stop(!bar.hidden)\n"
         "   if(!bar.hidden){\n"
         "     coming={room,id:m.id,author:m.author,file:m.file,music:!m.file.voice&&m.file.mime.startsWith('audio/')}\n"
         "     seek.hidden=$('.pbTrack').hidden=!!m.file.round\n"
         "     bar.classList.remove('playing');progress.style.transform='scaleX(0)'\n"
         "     refreshCaption()\n"
         "   }\n"
         "   const key=generation\n"
         "   return ()=>key===generation\n"
         " }\n"
         " async function audio(room,m,fraction){\n", 1),
        ("play.keep-video", "   if(item?.media===media)return\n   stop()\n", "   if(item?.media===media)return\n   stop(!bar.hidden)\n", 1),
        ("play.out", " return {stop,cycle,audio,video,", " return {stop,cycle,audio,video,expect,orb,", 1),
        ("play.keep-fail", "     if(key===generation)announce('Не удалось загрузить аудио')\n",
         "     if(key===generation){stop();announce('Не удалось загрузить аудио')}\n", 1),
        ("play.turn", " info.onclick=()=>{if(item)jump(item.room,item.id)}\n",
         " const near=step=>{\n"
         "   const list=item?.music?queue(item.room,item.id):[],i=list.findIndex(m=>m.id===item.id)\n"
         "   return i<0?null:list[i+step]||null\n"
         " }\n"
         " const pages=deckPages(bar,{near,turn:skipBy,show(...sides){\n"
         "   sides.forEach((m,i)=>{\n"
         "     const page=$(i?'.pbAfter':'.pbBefore')\n"
         "     deckName(page.querySelector('strong'),m?deckTitle(m.file):'')\n"
         "     page.querySelector(':scope>span').textContent=m?get(m.author).name:''\n"
         "   })\n"
         " }})\n"
         " info.onclick=e=>{if(item&&!pages.wasTurn(e))jump(item.room,item.id)}\n", 1),
        # Пауза, скорость и крестик не забирают фокус у поля: клавиатура остаётся. «К сообщению» уводит, может быть, в другой чат.
        ("play.slot", " root.prepend(bar)\n",
         " root.prepend(bar)\n bar.addEventListener('mousedown',e=>{if(e.target.closest('button:not(.pbInfo)'))e.preventDefault()})\n"
         " slotOf(root,bar,signal)\n", 1),
        # Полоска новой записи начинается с нуля, а не убегает к нему от конца прошлой.
        ("play.line", "   revealBar()\n   draw()\n   return active\n",
         "   bar.classList.remove('playing');progress.style.transform='scaleX(0)';progress.offsetWidth\n"
         "   revealBar()\n   draw()\n   return active\n", 1),
        ("play.wake", "   const key=generation\n   let data\n   try{data=await service.blob(m.file)}catch{\n",
         "   if(!spare&&m.file.voice)wake()\n"
         "   const key=generation,woken=spare||wakePlayer()\n   let data\n"
         "   try{data=await service.blob(m.file)}catch{\n     woken.pause()\n", 1),
        ("play.wake-use", "   const media=new Audio(typeof data==='string'?data:URL.createObjectURL(data))\n"
                          "   const active=startItem(room,m,media,true)\n",
         "   woken.pause()\n   const media=woken\n"
         "   media.src=typeof data==='string'?data:URL.createObjectURL(data)\n"
         "   const active=startItem(room,m,media,true)\n"
         "   media.defaultPlaybackRate=media.playbackRate\n", 1),
        ("play.wake-drop", "   if(key!==generation||!canPlay(room,m))return\n"
                           "   if(typeof data==='string'&&!/^data:audio\\//i.test(data))return announce('Файл недоступен')\n",
         "   if(key!==generation||!canPlay(room,m)){woken.pause();if(key===generation)stop();return}\n"
         "   if(typeof data==='string'&&!/^data:audio\\//i.test(data)){woken.pause();stop();return announce('Файл недоступен')}\n", 1),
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
        # Ряды наши (team_ui/shelf.js): файлы, музыка, голосовые и ссылки — одного вида, по месяцам, с меню по долгому нажатию.
        ("shared.rows-with", "playback,roomId,allowExternal=false}){", "playback,roomId,allowExternal=false,isMe,rowMenu,keyMenu,say}){", 1),
        ("shared.rows-arrow", " const original=id=>action('jump:'+id,'К сообщению',icon('ChevronRight',18),'shJump')\n", "", 1),
        ("shared.rows-months", "const html=list.length?list.map(draw).join(''):",
         "const html=list.length?selected==='media'?list.map(draw).join(''):paperMonths(list,draw,x=>(x.m||x).ts):", 1),
        ("shared.rows-save", "   if(act==='save')return save(m)\n", "   if(act==='save')return control.matches('.paperRow')?fetching(control,()=>save(m)):save(m)\n", 1),
        ("shared.rows-words", "     $('.shTranscript',control.closest('.shClip')).hidden=!expanded\n", "     unroll(control,expanded)\n", 1),
        # Кружки — среди голосовых, как в телеграме: нажали — играет маленьким поверх карточки.
        ("shared.orbs", "     if(m.file)groups[keyOf[type(m.file)]||'files'].push(m)\n", "     if(m.file)groups[m.file.round?'voice':keyOf[type(m.file)]||'files'].push(m)\n", 1),
        ("shared.orbs-play", "   if(!dead&&rid)await playback.audio(rid,m,fraction)\n", "   if(!dead&&rid)await playback[m.file.round?'orb':'audio'](rid,m,fraction)\n", 1),
        # Айфон не рисует у ролика первый кадр, пока его не сдвинули с начала.
        ("shared.frame-time", "node.onloadedmetadata=()=>{if(valid()&&Number.isFinite(node.duration))$('small',cell).textContent=stamp(node.duration)}",
         "node.onloadedmetadata=()=>{\n           if(!valid())return\n           const time=$('small',cell)\n           if(time&&Number.isFinite(node.duration))time.textContent=stamp(node.duration)\n           node.currentTime=.01\n         }", 1),
        ("shared.rows-back", " return {update,destroy,pause,closePreview}\n",
         " return {update,destroy,pause,closePreview(){if(held?.isOpen)held.shut();else if(photos.active())photos.back();else return closePreview();return true}}\n", 1),
        # Фото во весь экран — то же, что в чате (team_ui/viewer.js).
        ("shared.shot-wire", "   root:el,signal:events.signal,icon,esc,motion,\n   reduced:",
         "   signal:events.signal,icon,motion,grow:keyMenu,can:()=>({find:true}),act(name,[mid]){closePreview();jump(mid)},\n"
         "   seat:item=>$('.shTile[data-thumb=\"'+item.id+'\"] img',body),home:()=>body,area:()=>el.closest('.profileScroll'),\n   reduced:", 1),
        ("shared.shot-open", "     current.items=groups.media.filter(item=>type(item.file)==='image').reverse().map(item=>({\n"
         "       id:item.id,file:item.file,name:authorName(item.author),date:describe(item),caption:item.text||''\n"
         "     }))\n"
         "     rail.inert=body.inert=true\n"
         "     el.append(node)\n"
         "     photos.open({stage:node,items:current.items,index:current.items.findIndex(item=>item.id===m.id),from:trigger})\n"
         "     $('.pvBack',node).dataset.shared='close'\n",
         "     const items=pictures()\n"
         "     over.append(node);photos.open({stage:node,items,index:items.findIndex(item=>item.id===m.id)})\n", 1),
        # Просмотр — над шапкой карточки, а не под ней: «Назад» и «Править» закрывали «Закрыть» и «Скачать» у видео.
        ("shared.over", " let held=null                  // открытое меню ряда\n",
         " const over=document.createElement('div')\n over.className='personLibrary shOver';el.closest('.profileScreen').append(over)\n"
         " let held=null                  // открытое меню ряда\n", 1),
        ("shared.over-video", "   el.append(node);$('.shClose',node).focus", "   over.append(node);$('.shClose',node).focus", 1),
        ("shared.over-press", " listen(el,'click',e=>{\n   const ctrl=e.target.closest('[data-shared]')\n",
         " for(const at of [el,over])listen(at,'click',e=>{\n   const ctrl=e.target.closest('[data-shared]')\n", 1),
        ("shared.over-wheel", " listen(el,'wheel',e=>{if(viewer", " listen(over,'wheel',e=>{if(viewer", 1),
        ("shared.over-key", " listen(el,'keydown',e=>{\n   if(viewer&&e.key==='Escape')", " for(const at of [el,over])listen(at,'keydown',e=>{\n   if(viewer&&e.key==='Escape')", 1),
        ("shared.over-gone", "   el.replaceChildren()\n", "   el.replaceChildren();over.remove()\n", 1),
        ("shared.shot-gone", "   if(viewer&&(byId.get(viewer.id)?.file?.id!==viewer.file||viewer.items?.some(item=>byId.get(item.id)?.file?.id!==item.file.id)))closePreview()\n",
         "   if(viewer&&!viewer.urls&&byId.get(viewer.id)?.file?.id!==viewer.file)closePreview()\n", 1),
        ("shared.shot-sync", "   render()\n }\n function select(k){\n", "   render()\n   if(photos.active())photos.sync(pictures())\n }\n function select(k){\n", 1),
        ("shared.shot-wheel", "if(viewer&&!e.ctrlKey)e.preventDefault()", "if(viewer&&!viewer.urls&&!e.ctrlKey)e.preventDefault()", 1),
    ],
    "theme-picker": [
        ("picker.js-orb", ":not(.photoOnly):not(:has(.roundNote))", ":not(.photoOnly):not(.orb)", 1),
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
        # Карточка трогается сразу: чат под ней выключают и включают после полёта, а вкладки с медиа достраивают на ходу
        # (team_ui/unfold.js).
        ("profile.mute", "     covered.inert=true\n", "     covered.inert=!fromThread\n", 1),
        ("profile.unmute", "   if(covered){covered.inert=false;covered=null}\n", "   if(covered){if(!animate||!source)covered.inert=false;covered=null}\n", 1),
        ("profile.fill", "   library=wireShared({el:$('.personLibrary'),", "   const fill=()=>{\n    if(page!==el)return\n    library=wireShared({isMe:id=>id===actor,rowMenu,keyMenu,say:hint,el:$('.personLibrary'),", 1),
        ("profile.rows", "onReturn}){\n let page,uid,actor", "onReturn,rowMenu,keyMenu}){\n let page,uid,actor", 1),
        ("profile.fill-later", "   update()\n   $('.profileBack').focus({preventScroll:true})\n   if(!replacing)teamProfileMotion(motion,el,fromChat?covered:null)\n",
         "    update()\n   }\n   const isFlying=fromChat&&!replacing\n   if(isFlying)renderActions();else fill()\n"
         "   $('.profileBack').focus({preventScroll:true})\n   if(!replacing)teamProfileMotion(motion,el,fromChat?covered:null)\n"
         "   if(isFlying)onTheWay(fill)\n", 1),
        ("profile.fill-wait", " function display(){\n", " function display(){\n   if(!library)return\n", 1),
        ("profile.fill-pause", "library.pause()", "library?.pause()", 3),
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
        # «Ссылки» и «Вложения» группы — теми же рядами, что в карточке человека.
        ("group.rows", "files.reverse().map(m=>resource(m)):records", "files.reverse().map(m=>({m})):records", 1),
        ("group.rows-links", "return urls.length?[resource(m,urls)]:[]", "return urls.length?[{m,urls}]:[]", 1),
        ("group.rows-months", "rows.length?box(rows.join('')):''", "rows.length?paperMonths(rows,({m,urls})=>resource(m,urls),x=>x.m.ts):''", 1),
        ("group.shared-note", "'<small aria-hidden=\"true\"></small></label>'+\n"
                              "     '<p>Название и фото видны всем участникам группы.</p></div>')",
         "'<small aria-hidden=\"true\"></small></label></div>')", 1),
        ("group.menu-out", "   menu.hidden=true\n   const trigger=", "   twinOut(menu,'scale(.88)')\n   menu.hidden=true\n   const trigger=", 1),
        ("group.sheet", "   edge(page)\n   update()\n",
         "   edge(page)\n   makeSheet(page,{may:()=>current===s&&!editing()&&$('.gpMenu').hidden,away(){if(current===s)release(true)}})\n   update()\n", 1),
        ("group.sheet-edge", "     if(e.isPrimary&&e.button===0&&!e.target", "     if((editing()||!sheetOf(page)?.fits())&&e.isPrimary&&e.button===0&&!e.target", 1),
        ("group.sheet-back", "   else if(!dismissMenu(true))release(true)\n",
         "   else if(!dismissMenu(true)&&!sheetOf(current.page)?.leave())release(true)\n", 1),
        ("group.mute", "   base.append(page);main.inert=true\n", "   base.append(page)\n", 1),
        ("group.unmute", "   if(!base.querySelector('.overlay:not([hidden])'))main.inert=false\n",
         "   if(!animate&&!base.querySelector('.overlay:not([hidden])'))main.inert=false\n", 1),
        ("group.sheet-drop", "     settleProfile(page)\n     page.remove()\n", "     settleProfile(page)\n     putAway(page)\n", 1),
        ("group.feel-tab", "   s.index=index\n   s.lens.select(index,true)\n",
         "   s.index=index\n   if(!lensUp($('.gpTabs')))haptic()\n   s.lens.select(index,true)\n", 1),
        ("group.feel-back", "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'}\n",
         "if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'\n"
         "       feelEdge(drag,drag.distance,Math.min(page.clientWidth*.24,104),haptic)}\n", 1),
    ],
    "inbox-tools": [
        ("tools.reel", "const inbox=root.querySelector('.inbox'),rows=inbox.querySelector('.rows')\n",
         "const inbox=root.querySelector('.inbox'),rows=inbox.querySelector('.rows'),reel=inbox.querySelector('.reel')\n", 1),
        ("tools.reel-start", "if(!available||!canPull()||rows.scrollTop>0)return\n", "if(!available||!canPull()||reel.scrollTop>0)return\n", 1),
        ("tools.reel-drag", "||Math.abs(x-pull.x)>dy*.85||rows.scrollTop>0)return settle(false)", "||Math.abs(x-pull.x)>dy*.85||reel.scrollTop>0)return settle(false)", 1),
        ("tools.reel-touch", " on(rows,'touch", " on(reel,'touch", 4),
        ("tools.reel-press", " on(rows,'pointerdown',", " on(reel,'pointerdown',", 1),
        ("tools.reel-wheel", " on(rows,'wheel',e=>{\n   if(e.ctrlKey||e.shiftKey||rows.scrollTop>0||", " on(reel,'wheel',e=>{\n   if(e.ctrlKey||e.shiftKey||reel.scrollTop>0||", 1),
        ("tools.reel-short", "||rows.scrollHeight<=rows.clientHeight)", "||reel.scrollHeight<=reel.clientHeight)", 1),
        ("tools.reel-ghost", "const old=inbox.cloneNode(true),before=rows.scrollTop\n", "const old=inbox.cloneNode(true),before=reel.scrollTop\n", 1),
        ("tools.reel-row", "pull.amount/(pull.closing?76:90)", "pull.amount/(pull.closing?REEL.row:90)", 1),
        ("tools.reel-before", "   old.querySelector('.rows').scrollTop=before\n", "   old.querySelector('.reel').scrollTop=before\n", 1),
        # Архив показался — список тянется дальше, как любой другой, а не упирается.
        ("tools.over", "   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))\n",
         "   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))\n"
         "   const tall=reel.clientHeight,past=pull.closing?0:Math.max(0,pull.amount-90)\n"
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
        # Поиск и вкладки лежат в самом списке (reel.js): в две колонки и на телефоне, у контактов и у звонков.
        ("hub.reel", "<div class=\"hubHead\">${hdr}</div>${'<label class=\"find hubFind\">'", "<div class=\"hubHead\">${hdr}</div><div class=\"scroll hubScroll reel\">${reelTop('<label class=\"find hubFind\">'", 1),
        ("hub.reel-end", "spellcheck=\"false\"></label>'}<div class=\"scroll hubScroll\"></div>`)", "spellcheck=\"false\"></label>')}<div class=\"hubRows\"></div></div>`)", 1),
        ("hub.reel-calls", "if(isCalls)$('.hubScroll').append(callTop,callRows)",
         "if(isCalls){$('.reelBar',pane).prepend(callTop);$('.hubRows',pane).append(micRow,callRows)}", 1),
        ("hub.reel-kinds", " callTop.className='callTop'\n", " callTop.className='callTop reelKinds'\n", 1),
        ("hub.reel-people", "   list.innerHTML=`<div class=\"contactTop\">\n     <div class=\"contactTools\">\n",
         "   $('.hubRows',list).innerHTML='<div class=\"contactRows\"></div>'\n"
         "   $('.reelBar',list).insertAdjacentHTML('afterbegin',`<div class=\"contactTools reelKinds\">\n", 1),
        ("hub.reel-people-end", "     </div></div>\n     <div class=\"contactRows\"></div>`\n", "     </div>`)\n", 1),
        ("hub.reel-people-find", "     $('.contactTop').hidden=!!search\n", "", 1),
        ("hub.reel-wire", "render();$('.hubScroll').scrollTop=0}}\n   }\n", "render();$('.hubScroll').scrollTop=0}}\n     mountReel()\n   }\n", 1),
        ("hub.reel-seat", "   if(selected)markContact()\n }\n function reset(){\n", "   if(selected)markContact()\n   reel?.mark()\n }\n function reset(){\n", 1),
        ("hub.reel-rest", ",resize,page:()=>view}", ",resize,page:()=>view,rest:()=>view!=='chats'&&!!reel?.isSeeking&&(reel.close(),true)}", 1),
        ("hub.reel-up", "{$(view==='chats'?'.rows':'.hubScroll')?.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});return}",
         "{reelUp(view==='chats'?inbox:pane);return}", 1),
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
        # Вкладки сменяются, как в телеграме (tabs.js).
        ("hub.part-from", "   const from=glide&&readRail(before)\n", "", 1),
        ("hub.part-take", "     search='';last='';displayed=''\n   }\n   const start=",
         "     search='';last='';displayed=''\n     if(glide)part.take(before,next)\n   }\n   const start=", 1),
        ("hub.part-view", "   view=next\n   layout.dataset.view=view\n", "   view=next\n   if(part.sheet!==inbox)layout.dataset.view=view\n", 1),
        ("hub.part-pane", "   pane.hidden=view==='chats'\n", "   pane.hidden=view==='chats'&&part.sheet!==pane\n", 1),
        # Список новой вкладки встаёт на своё место сам, а прежний мог ещё докручиваться: палец тут ни при чём.
        ("hub.part-rest", "   render()\n   if(glide)glideSection(", "   render()\n"
         "   restTop=$('.reel',view==='chats'?inbox:pane)?.scrollTop||0\n   if(glide)glideSection(", 1),
        ("hub.part-calm", " const interrupt=e=>{\n", " const interrupt=e=>{\n"
         "   if(e.type==='scroll'&&(part.sheet?.contains(e.target)||e.target.scrollTop===restTop))return\n", 1),
        # Приложение на телефоне решает, показывать ли уведомление: ему говорят, что сейчас на экране.
        ("hub.view", "   if(glide)glideSection(from,prev<i?1:-1)\n", "   if(glide)glideSection(prev<i?1:-1)\n   host.onView?.()\n", 1),
    ],
    "record": [
        # Кружок целиком обязан уложиться в десять мегабайт (предел nginx): минута при 0,9 Мбит/с картинки и 64 кбит/с звука —
        # около семи.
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
        ("record.size-export", "const maxBytes=20*1024*1024", "const maxBytes=10*1024*1024", 1),
        ("record.size-export-say", "Видео больше 20 МБ. Сократите запись.", "Видео больше 10 МБ. Сократите запись.", 1),
    ],
    "folders": [
        ("folders.focus", *FOCUS, 2),
        # Страницы папок лежат в общей прокрутке: соседняя — на той высоте, на какой её прокрутка поставила бы её саму.
        ("folders.reel", "const layout=root.querySelector('.layout'),rows=layout.querySelector('.rows')\n",
         "const layout=root.querySelector('.layout'),rows=layout.querySelector('.rows'),reel=layout.querySelector('.reel')\n", 1),
        ("folders.reel-place", "   layer.style.top=rows.offsetTop+'px'\n   layer.style.height=rows.clientHeight+'px'\n"
         "   layer.style.paddingBottom=getComputedStyle(rows).paddingBottom\n", "   layer.style.top=top+'px'\n", 1),
        ("folders.reel-roll", "   if(!t.layer){t.layer=layer;rows.after(layer)}\n   layer.scrollTop=top\n", "   if(!t.layer){t.layer=layer;rows.after(layer)}\n", 1),
        ("folders.reel-next", "   stage(t,template.content,top,hasArchive)\n",
         "   stage(t,template.content,rows.offsetTop+reel.scrollTop-reelRest(reel.scrollTop,top),hasArchive)\n", 1),
        ("folders.reel-seen", "const copy=document.createDocumentFragment(),top=rows.getBoundingClientRect().top\n",
         "const copy=document.createDocumentFragment(),top=reel.getBoundingClientRect().top\n", 1),
        ("folders.reel-below", "     if(rect.top>=top+rows.clientHeight)break\n", "     if(rect.top>=top+reel.clientHeight)break\n", 1),
        ("folders.reel-flat", "     if(rect.bottom<=top)continue\n", "     if(rect.bottom<=top||!rect.height)continue\n", 1),
        ("folders.reel-left", "     select(t.id,t.filter||false)\n", "     select(t.id,t.filter||false)\n     if(t.layer)t.layer.style.top=reel.scrollTop+'px'\n", 1),
        # Пока рядом едет соседняя папка, шапка — между красками обеих (reel.js, lean).
        ("folders.reel-lean", " function clearTurn(){\n   if(!turn)return\n   const t=turn\n   turn=null\n",
         " const lean=(t,x)=>[...REELS].find(r=>r.roll===reel)?.lean(t?.layer,t&&Math.abs(x)/t.width)\n"
         " function follow(t,from){\n   if(turn!==t)return\n   lean(t,from*(1-(t.anim.effect.getComputedTiming().progress||0)))\n"
         "   requestAnimationFrame(()=>follow(t,from))\n }\n"
         " function clearTurn(){\n   if(!turn)return\n   const t=turn\n   turn=null;lean()\n", 1),
        ("folders.reel-lean-drag", "     if(t.layer)t.layer.style.transform=offset(t.dx-sign*t.width)\n",
         "     if(t.layer)t.layer.style.transform=offset(t.dx-sign*t.width)\n     lean(t,t.dx)\n", 1),
        ("folders.reel-lean-go", "   if(!t.anim)return clearTurn()\n", "   if(!t.anim)return clearTurn()\n   follow(t,from)\n", 1),
        ("folders.reel-start", "     if(d.scroll!==rows||!ready()", "     if(d.scroll!==reel||!ready()", 1),
        ("folders.tabs", " function render(rooms,hidden){\n",
         " const tabs=rooms=>[all,...folders()].map(f=>{\n"
         "   const list=rooms.filter(r=>unread(r)&&inFolder(f,r)),n=list.length,name=esc(f.name)\n"
         "   return '<button type=\"button\" class=\"cursor-interaction fdTab\" data-folder=\"'+esc(f.id)+'\" data-action=\"kind:'+esc(f.id)+'\" aria-haspopup=\"menu\" aria-label=\"'+name+(n?', с непрочитанными · '+n:'')+'\"><span class=\"ell\">'+name+'</span>'+\n"
         "     (n?'<b class=\"'+(list.some(r=>!r.muted)?'':'silent')+'\">'+(n>99?'99+':n)+'</b>':'')+'</button>'\n"
         " }).join('')\n"
         " function render(rooms,hidden){\n", 1),
        ("folders.tabs-old", "   const fs=folders()\n", "", 1),
        ("folders.inside", "turning:()=>!!turn,active:()=>!!overlay}", "turning:()=>!!turn,active:()=>!!overlay,tabs,inside:(key,rooms)=>project(byId(key)||all,rooms)}", 1),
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
        ("chat.clip-sign", "${btn('plus','Прикрепить',icon('Paperclip',23)+icon('X',24),", "${btn('plus','Прикрепить',clipSign+icon('X',24),", 1),
        ("chat.send-sign", "${ib('send','Отправить','ArrowUp','send',24)}", "${btn('send','Отправить',planeSign+icon('Check',24),'ic send')}", 1),
        ("chat.key-row", """  t.style.height='auto';t.style.height=Math.min(116,t.scrollHeight)+'px'
  const have=!!(t.value.trim()||fileDraft||editing)
  const previous=t._sendVisible
  t._sendVisible=have
  $('.mic').disabled=!!host.isCallActive?.();$('.mic').hidden=have
  $('.send').hidden=!have;$('.send').disabled=sending||(!t.value.trim()&&!fileDraft)
""", """  const have=!!(t.value.trim()||fileDraft||editing)
  keyRow(have,!!editing)
  t.style.height='auto';t.style.height=Math.min(tallest(t),t.scrollHeight)+'px'
  $('.mic').disabled=!!host.isCallActive?.()
  $('.send').disabled=sending||(!t.value.trim()&&!fileDraft)
""", 1),
        ("chat.key-switch", """  if(previous!==undefined&&previous!==have&&!rec?.active()){
    const current=$(have?'.send':'.mic')
    for(const node of [$('.send'),$('.mic')]){
      for(const a of node.getAnimations())if(a.id==='compose-switch')a.cancel()
    }
    motion(current,[{scale:.68,opacity:.35},{scale:1.04,opacity:1,offset:.7},{scale:1,opacity:1}],220,{id:'compose-switch',easing:'ease-out'})
  }
""", "", 1),
        ("chat.mic-sign", "${ib('mic','Записать голосовое','Mic','glass mic',22)}", "${btn('mic','Записать голосовое',recSign(0),'ic glass mic')}", 1),
        # Список чатов под прозрачной шапкой (reel.js): поиск, вкладки и приглашения лежат в нём самом.
        ("chat.undo-word", "${btn('roomsUndo','Отменить','Отменить')}", "${btn('roomsUndo','Отмена','Отмена')}", 1),
        ("chat.reel", "    <div class=\"find\" role=\"search\">", "    <div class=\"scroll reel\">${reelTop(`<div class=\"find\" role=\"search\">", 1),
        ("chat.reel-kinds", "</div>\n    <div class=\"chatKinds\" role=\"group\"", "</div>`,`<div class=\"chatKinds reelKinds\" role=\"group\"", 1),
        ("chat.reel-rows", "</button></div>\n    <div class=\"invShelf\" hidden></div>\n    <div class=\"scroll rows\"></div>\n",
         "</button></div>`)}<div class=\"invShelf\" hidden></div><div class=\"rows\"></div></div>\n", 1),
        ("chat.reel-wire", "    if(e.key==='Escape'&&find.value){e.preventDefault();e.stopPropagation();setFilter('')}\n  }\n",
         "    if(e.key==='Escape'&&find.value){e.preventDefault();e.stopPropagation();setFilter('')}\n  }\n"
         "  inboxReel=makeReel({pane:$('.inbox'),icon,signal:events.signal,clean:()=>setFilter(''),\n"
         "    last:()=>archived?null:$$('.reel>.rows>:is(.archiveSlot,.swipeRow:has(>.pinned))').at(-1)})\n", 1),
        ("chat.reel-let", " let activePage\n", " let activePage,inboxReel\n", 1),
        ("chat.reel-filter", "   if(render){refreshList();$('.rows').scrollTop=0}\n", "   if(render){refreshList();inboxReel.roll.scrollTop=0}else inboxReel.drop()\n", 1),
        ("chat.reel-archive", "     setEditRooms(false);$('.rows').scrollTop=0\n", "     setEditRooms(false);inboxReel.roll.scrollTop=0\n", 1),
        # Шапка у папок одна: сложенный поиск остаётся сложенным и в соседней.
        ("chat.reel-page", "   const rows=$('.rows')\n   if(activePage?.cache){\n     const fragment=document.createDocumentFragment(),top=rows.scrollTop\n",
         "   const rows=$('.rows'),top=inboxReel.roll.scrollTop,wasFolder=activePage?.cache\n   if(wasFolder){\n     const fragment=document.createDocumentFragment()\n", 1),
        ("chat.reel-rest", "   return page?.top||0\n }\n function refreshList(){\n",
         "   return wasFolder&&activePage.cache?reelRest(top,page?.top||0):page?.top||0\n }\n function refreshList(){\n", 1),
        ("chat.reel-shelf", " const shelf=$('.inbox>.invShelf')\n", " const shelf=$('.reel>.invShelf')\n", 1),
        ("chat.reel-restore", "  if(restore!==undefined)$('.rows').scrollTop=restore\n", "  if(restore!==undefined)inboxReel.roll.scrollTop=restore\n  inboxReel.soon()\n", 1),
        ("chat.reel-photos", "$$('.inbox>.rows .rowPhoto[data-photo]')", "$$('.inbox .rows .rowPhoto[data-photo]')", 1),
        # Строки, которые не изменились, остаются на месте: раньше за сменившейся заново вставлялись все, что ниже, и Safari терял
        # прокрутку списка.
        ("chat.reel-stay", "    if(old&&old._source===node.outerHTML)node=old\n    else if(node!==hits)node._source=node.outerHTML\n"
         "    const here=target.children[i]\n    if(here!==node)target.insertBefore(node,here||null)\n  })\n"
         "  while(target.childElementCount>next.length)target.lastElementChild.remove()\n",
         "    if(old&&old._source===node.outerHTML)next[i]=old\n    else if(node!==hits)node._source=node.outerHTML\n  })\n"
         "  const {roll}=inboxReel,at=roll.scrollTop\n"
         "  for(const el of Array.from(target.children))if(!next.includes(el))el.remove()\n"
         "  next.forEach((node,i)=>{const here=target.children[i];if(here!==node)target.insertBefore(node,here||null)})\n"
         "  if(samePage&&roll.scrollTop!==at)roll.scrollTop=at\n", 1),
        ("chat.reel-back", "   if(filter&&hub.page()==='chats'){setFilter('');return true}\n",
         "   if(hub.rest())return true\n   if(inboxReel.isSeeking&&hub.page()==='chats'){inboxReel.close();return true}\n", 1),
        # Долгое нажатие на найденный чат: выбирают среди всех, и поиск на этом закончен.
        ("chat.reel-select", "     setEditRooms(true)\n     inboxTools.toggle(rid", "     const wasSeeking=inboxReel.isSeeking\n     if(wasSeeking)inboxReel.close()\n     setEditRooms(true)\n     inboxTools.toggle(rid", 1),
        ("chat.reel-selected", "     if(focused)$$('.rows .chatRow').find(el=>el.dataset.rid===rid)?.focus({preventScroll:true})\n",
         "     const chosen=$$('.rows .chatRow').find(el=>el.dataset.rid===rid)\n     if(wasSeeking)chosen?.scrollIntoView({block:'nearest'})\n     if(focused)chosen?.focus({preventScroll:true})\n", 1),
        ("chat.row-menu", "  profile=wirePerson({root,copyText,", "  profile=wirePerson({rowMenu,keyMenu,root,copyText,", 1),
        # Цифра на «Связи» снаружи и на вкладке «Чаты» внутри — одна: приглашение тоже ждёт ответа.
        ("chat.badge-invites", "  hub.update(unread)\n", "  hub.update(unread+db.invites.length)\n", 1),
        # Ответ сразу поднимает клавиатуру, как в телеграме.
        ("chat.reply-keys", "renderRef();remember();$('.entry').focus({preventScroll:true})\n",
         "renderRef();remember();host.askKeys?.();$('.entry').focus({preventScroll:true})\n", 1),
        # Записывают pen.js и приложение (adapter.js, recorderOf); звонок и свёрнутая страница ставят запись на паузу.
        ("chat.record-app", "haptic,icon,onReady:queueRecording,", "haptic,icon,native:host.recorder,choice:choiceOf(id),onReady:queueRecording,", 1),
        ("chat.record-place", """     $('.compose')?.classList.toggle('recording',is&&mode!=='discarding')
     if($('.recordArea'))$('.recordArea').hidden=!is
""", "", 1),
        ("chat.record-area", '<div class="recordArea" hidden></div>', '<div class="recordArea"></div>', 1),
        ("chat.record-call", "if(active&&rec?.active())rec.cancel()", "if(active&&rec?.active())rec.rest()", 1),
        ("chat.record-hidden", "else {if(rec?.active())rec.cancel();profile.pause();stopTrack()}",
         "else {if(rec?.active())rec.rest();profile.pause();restTrack()}", 1),
        ("chat.play-hidden", "     if(destroyed||root.inert||document.hidden||rec?.active()||host.isCallActive?.())return false\n",
         "     if(destroyed||root.inert||rec?.active()||host.isCallActive?.())return false\n"
         "     if(document.hidden&&type(m?.file||playback.current()?.file)==='video')return false\n", 1),
        ("chat.focus", *FOCUS, 3),
        # Лента стоит и под шапкой, и под полем (adapter.js, stretch): высоту низа мерим сразу, а «что видно» — без закрытого.
        # Стрелка вниз и цитата не перескакивают, а едут: сам код — team_ui/letters.js, travel.
        ("chat.ride-down", "   case 'bottom':bottom();break\n", "   case 'bottom':goDown();break\n", 1),
        ("chat.ride-from", "   case 'jump':{\n     closeOverlay()\n",
         "   case 'jump':{\n     const from=+z||(node?.closest('.pinCard')?standAt():+node?.closest('.feed [data-mid]')?.dataset.mid)||0\n     closeOverlay()\n", 1),
        ("chat.ride-back", "     jump(+k);break\n", "     jump(+k,'',from);break\n", 1),
        ("chat.ride-watch", "   feed.addEventListener('pointerdown',stopLanding,{passive:true})\n",
         "   feed.addEventListener('pointerdown',stopLanding,{passive:true});watchRoll(feed);watchPins(feed)\n", 1),
        # Пока лента едет сама, въехавшие кружки ждут (team_ui/letters.js, lullRounds).
        # Закреплённые (team_ui/pins.js): список — от старого к новому, подсветка переживает новую вёрстку строки.
        ("chat.pins", " const pinned=r=>r?.pins||[]\n", "", 1),
        ("chat.ask", "   if(name==='erase')layer.innerHTML=",
         "   if(name==='ask'||name==='confirm')layer.innerHTML=", 1),
        ("chat.ask-box", '`<section class="eraseSheet" role="alertdialog"', '`<section class="ask" role="alertdialog"', 1),
        # Лента и так у конца или пружинит за ним — запись в прокрутку оборвала бы отскок. И выше: стоит где была — не пишем.
        ("chat.ride-bottom", "if(f)f.scrollTop=f.scrollHeight}", "if(f&&!trip&&gap()>0)f.scrollTop=f.scrollHeight}", 1),
        ("chat.ride-keep", "feed.scrollTop=target?top+(target.getBoundingClientRect().top-offset):top}",
         "const y=target?top+(target.getBoundingClientRect().top-offset):top;if(Math.abs(feed.scrollTop-y)>.5)feed.scrollTop=y}", 1),
        ("chat.ride-key", "'К последним сообщениям','ArrowDown'", "'К последним сообщениям','ChevronDown'", 1),
        ("chat.ride-cut", "   const r=room(),feed=$('.feed');if(!feed||!r)return\n   const down=gap()<95,",
         "   const r=room(),feed=$('.feed');if(!feed||!r)return\n   if(isBusy(feed,confirmed))return\n   const down=gap()<95,", 1),
        ("chat.fit-room", "  if(down)bottom()\n }\n function renderRef(){", "  host.fitRoom?.()\n  if(down)bottom()\n }\n function renderRef(){", 1),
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
        ("chat.menu-drop", "  for(const node of $$('.reactionFlight,.reactionAway'))node.remove()\n",
         "  for(const node of $$('.reactionFlight'))node.remove()\n  for(const scene of $$('.msgMenu'))scene.finish()\n  menu=null\n", 1),
        ("chat.menu-rounds", "rec?.destroy();rec=null;releaseRoundLift(false)\n", "rec?.destroy();rec=null\n", 1),
        ("chat.menu-source", "    // A snapshot can replace the source row while its menu is still open.\n"
         "    if(modal==='options')$('[data-mid=\"'+menuId+'\"]',feed)?.classList.add('menuSource')\n", "", 1),
        ("chat.menu-more", "     paletteOpen=!paletteOpen\n     const bub=$('[data-mid=\"'+menuId+'\"] .bub')\n     if(bub)anchorMenu(bub)\n     haptic();break\n",
         "     growStrip();break\n", 1),
        ("chat.menu-copy", "     if(modal!=='options'||menuId!==+k||!m||m.deleted)return\n"
         "     await copyText(node,m.text||messageTranscript(m.file),announce,()=>{\n"
         "       if(modal==='options'&&menuId===+k&&!paletteOpen)route('close').catch(fail)\n     })\n     break\n",
         "     if(!m||m.deleted)return\n"
         "     try{await copyOut(m.text||messageTranscript(m.file));announce('Текст скопирован')}catch{announce('Не удалось скопировать')}\n     break\n", 1),
        ("chat.menu-aside", "      if(e.target===$('.overlay')||e.target.matches('.context')){closeOverlay();readLast()}\n",
         "      if(offMenu(e)||e.target===$('.overlay')){closeOverlay();readLast()}\n", 1),
        ("chat.pick", "const list=db.users.filter(u=>u.id!==me&&(staffMatch(", "const list=db.users.filter(u=>u.id!==me&&!u.extra&&!u.aside&&(staffMatch(", 1),
        # Больше десяти мегабайт сервер не примет (nginx, client_max_body_size).
        # Фото уменьшаем сами перед отправкой — ему можно быть тяжелее.
        ("chat.size", "f.size>20*1024*1024){announce('Выберите непустой файл до 20 МБ')",
         "f.size>maxSize(f)*1024*1024){announce('Выберите непустой файл до '+maxSize(f)+' МБ')", 1),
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
        ("chat.size-photos", "f.size>20*1024*1024))return announce('Проверьте размер каждого фото. Максимум 20 МБ.')",
         "f.size>maxSize(f)*1024*1024))return announce('Проверьте размер каждого фото. Максимум 60 МБ.')", 1),
        ("chat.size-record", "   if(!file.size||file.size>20*1024*1024)return announce('Запись должна быть до 20 МБ')\n",
         "   if(!file.size||file.size>10*1024*1024)return announce('Запись должна быть до 10 МБ')\n", 1),
        # ── отклик ──
        ("chat.feel", " const haptic=()=>{try{host.haptic?.()}catch{}}\n",
         " const haptic=(kind,force)=>{try{host.haptic?.(kind,force)}catch{}}\n", 1),
        ("chat.feel-reply", "   if(feedback)haptic()\n", "   if(feedback)haptic('light')\n", 1),
        ("chat.feel-attach", "   attachment={observer,plus,tray}\n   const pop=", "   attachment={observer,plus,tray}\n   haptic('light')\n   const pop=", 1),
        ("chat.feel-attach-drop", "     tray.style.transform='translateY('+(dy<0?dy*.12:dy*.77)+'px)'\n",
         "     tray.style.transform='translateY('+(dy<0?dy*.12:dy*.77)+'px)'\n     feelEdge(drag,dy,52,haptic)\n", 1),
        ("chat.room-air", "aria-label=\"Переписка\"></div>${ib('bottom',", "aria-label=\"Переписка\"></div><div class=\"roomAir\"></div>${ib('bottom',", 1),
        # Фото открывается в то же касание, второго нажатия не ждёт; просмотр — наш (team_ui/viewer.js, shots.js).
        ("chat.shot-now", "    if(a==='view')gestures.clicked(e,perform);else perform()\n", "    perform()\n", 1),
        ("chat.shot-open", "     const items=messages(room()).filter(n=>!n.deleted&&type(n.file)==='image').map(n=>({\n"
         "       id:n.id,file:n.file,name:get(n.author).name,date:day(n.ts)+' · '+now(n.ts),caption:n.text||''\n"
         "     }))\n"
         "     const index=items.findIndex(n=>n.id===mid)\n"
         "     if(index<0)return\n"
         "     gestures.reset()\n"
         "     const stage=$('.overlay')\n"
         "     stage.className='overlay';stage.hidden=false;modal='photos'\n"
         "     for(const el of $$('.inbox,main,.hubPane,.hubDock'))el.inert=true\n"
         "     gallery.open({stage,items,index,from:$('.feed [data-img=\"'+mid+'\"]')})\n"
         "     return\n", "     return openShot(mid)\n", 1),
        ("chat.shot-wire", "wirePhotoViewer({root,signal:events.signal,icon,esc,motion,reduced,\n"
         "   load:item=>getUrl(item.file),save:item=>media(item.id,true),\n"
         "   close(){closeOverlay();readLast()}\n })\n", "wireShots()\n", 1),
        ("chat.rows-place", " function applyList(currentFolder,html,samePage){\n", ROWS + " function applyList(currentFolder,html,samePage){\n", 1),
        ("chat.rows-seen", "  if(visible)for(const [key,el] of prev)positions.set(key,el.offsetTop)\n", "  if(visible)for(const [key,el] of prev)positions.set(key,rideAt(el))\n", 1),
        ("chat.rows-ride", "  if(visible&&!filter)for(const row of $$('.swipeRow',target)){\n    const y=positions.get(row.dataset.key)\n"
         "    if(y!=null&&row.offsetTop!==y){\n      const shift=Math.max(-target.clientHeight,Math.min(target.clientHeight,y-row.offsetTop))\n"
         "      motion(row,[{transform:'translateY('+shift+'px)'},{transform:'none'}],325)\n    }\n  }\n",
         "  if(visible&&!filter)rideRows($$('.swipeRow',target),prev,positions)\n", 1),
        ("chat.shot-place", " async function media(mid,save){\n", SHOTS + " async function media(mid,save){\n", 1),
        ("chat.shot-back", "   if(gallery.active()){gallery.dismiss();return true}\n", "   if(gallery.active()&&!tall){gallery.back();return true}\n", 1),
        ("chat.shot-drop", "  dissolve.stop()\n", "  dissolve.stop();gallery.reset()\n", 1),
        # Прислали новый снимок или удалили — открытый просмотр это видит, а тот, на который смотрят, не сходит с места.
        ("chat.shot-gone", "if(modal==='media'||modal==='photos')closeOverlay()}", "if(modal==='media')closeOverlay()}", 1),
        ("chat.shot-sync", "   if(threadSearch.active())threadSearch.update()\n }\n let marks=new Map()\n",
         "   if(threadSearch.active())threadSearch.update()\n   if(gallery.active())gallery.sync(shots())\n }\n let marks=new Map()\n", 1),
        # Отправка — в самом нажатии, а не когда ответил сервер.
        ("chat.feel-send", "  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()\n",
         "  haptic('light')\n  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()\n", 1),
        ("chat.feel-sent", "    haptic();await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()\n",
         "    await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()\n", 1),
        ("chat.feel-unsent", "  }catch(e){if(e.status===409&&draft){", "  }catch(e){haptic('error');if(e.status===409&&draft){", 1),
        ("chat.feel-act", "   busy=true\n   const actor=me,gen=sceneGeneration\n   try{\n    const res=await service.act({op,room:id,...extra})\n",
         "   busy=true;feelStart(op,extra,haptic);if($('.overlay>.ask'))closeOverlay()\n   const actor=me,gen=sceneGeneration\n   try{\n    const res=await service.act({op,room:id,...extra})\n", 1),
        ("chat.feel-done", "    haptic()\n    const older=['delete','deleteMany','react'].includes(op)",
         "    feelDone(op,haptic)\n    const older=['delete','deleteMany','react'].includes(op)", 1),
        ("chat.feel-fail", "    const perform=()=>route(a,k,z,node).catch(fail)\n",
         "    const perform=()=>route(a,k,z,node).catch(e=>{haptic('error');fail(e)})\n", 1),
        ("chat.feel-text", "    setTranscript(node,open,true)\n    break\n", "    setTranscript(node,open,true);haptic()\n    break\n", 1),
        ("chat.feel-hold", "     setEditRooms(true)\n     inboxTools.toggle(rid)\n",
         "     setEditRooms(true)\n     inboxTools.toggle(rid,'medium')\n", 1),
        ("chat.feel-record", "onReady:queueRecording,onError:announce,onMode(mode,video){",
         "onReady:queueRecording,onError(text){haptic('error');announce(text)},onMode(mode,video){", 1),
        # ── отправка без ожидания и лента по строкам: сам код — team_ui/letters.js ──
        # ── карточки человека, группы и звонка ездят тем же ходом, что и чат (team_ui/glide.js) ──
        ("chat.sheet-page", "function teamPageMotion(motion,page,closing=false){\n",
         "function teamPageMotion(motion,page,closing=false){\n const own=sheetMotion(page,closing)\n if(own)return own\n", 1),
        # Подпись слоя для приложения — тоже transform: пакет принял бы её за карточку, которую держит палец.
        ("chat.sheet-sign", " const drag=closing&&page.style.transform\n", " const drag=closing&&pulledAside(page)\n", 1),
        # ── переход между списком и чатом: сам код — team_ui/passage.js ──
        ("chat.passage", " let entrySlide\n function stopEntry(){\n   if(!entrySlide)return\n",
         PASSAGE + " let entrySlide\n function stopEntry(){\n   passage.clear()\n   if(!entrySlide)return\n", 1),
        ("chat.passage-enter", "   if(entering&&el.animate)slideIn(el,placeholder)\n   else reveal?.()\n",
         "   passage.soon();dissolve.soon()\n   if(entering&&passage.fits())passage.enter()\n   else if(entering&&el.animate)slideIn(el,placeholder)\n   else reveal?.()\n"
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
         "   if(destroyed||(busy||sending)&&a!=='undoBack'||!db||passage.bars(node)||leaving&&!(node?.closest('.inbox,.hubDock')&&passage.land()))return\n   const r=room(),m=msg(k)\n", 1),
        ("chat.passage-press", " bind(root,'pointerdown',()=>root.classList.add('pointerInput'))\n",
         " bind(root,'pointerdown',()=>root.classList.add('pointerInput'))\n"
         " bind(root,'pointerdown',passage.press);bind(root,'pointerup',passage.lift)\n", 1),
        ("chat.letters", " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n",
         LETTERS + " async function submit(){\n  const input=$('.entry'),text=input?.value.trim()\n"
         "  if(!destroyed&&input&&room()&&!editing&&!sending&&(text||fileDraft||haul)&&!fileDraft?.voice&&!fileDraft?.round)return post(input,text,{load:haul})\n", 1),
        # «Отправить», крестик ответа, микрофон, кнопки записей и «назад» не забирают фокус у поля: клавиатура остаётся на месте,
        # а с чатом уезжает вбок.
        ("chat.keep-keys", "   input.onblur=()=>presence.idle()\n",
         "   input.onblur=()=>presence.idle()\n"
         "   for(const part of $$('main>:is(header,footer,.feed)'))part.addEventListener('mousedown',e=>{if(!e.target.matches('input')&&e.target.closest('.send,.ref,.back,.mic,.play,.media,.rail,.letters,.roundNote'))e.preventDefault()})\n", 1),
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
         "     if(m.letter?.state==='error'&&!m.more)add('e'+m.id,unsentRow(m.letter))\n"
         "   })\n   if(!list.length)add('empty',older||empty('Сообщений пока нет','MessageCircle'))\n", 1),
        ("chat.lay-landing", "    stopLanding()\n    const awaiting=", "    const awaiting=", 1),
        ("chat.lay", "    oldFeed=html;feed.innerHTML=html\n",
         "    const fresh=force||locating||threadSearch.active(),stir=fresh||arrival?null:stirring(feed,rows)\n"
         "    oldFeed=html;lay(feed,rows,fresh,arrival)\n", 1),
        ("chat.react-heart", "heart:mid=>heart(mid).catch(fail)", "heart", 1),
        ("chat.react-reset", "history.clear();openTexts.clear()", "history.clear();wishes.clear();openTexts.clear()", 1),
        # Тронули сообщение из старых страниц — они перечитываются, а не пропадают у того, кто их листает. Новое вытолкнуло
        # старое из последней сотни — оно переходит к уже прочитанным страницам.
        ("chat.pages-again", "   const nextRoom=state.rooms.find(r=>r.id===recent?.id)\n",
         "   const nextRoom=state.rooms.find(r=>r.id===recent?.id)\n"
         "   if(!restoreCount&&nextRoom&&recent.historyRev!==nextRoom.historyRev)restoreCount=history.get(recent.id)?.length||0\n", 1),
        ("chat.pages-slide", "     if(!old||old.historyRev!==next.historyRev||next.messages.length>=100",
         "     const pages=history.get(next.id),first=next.messages[0]?.id\n"
         "     if(pages&&old?.historyRev===next.historyRev&&old.messages[0]?.id<first&&old.messages.some(m=>m.id===first))\n"
         "       history.set(next.id,[...pages,...old.messages.filter(m=>m.id<first)])\n"
         # Удалил у себя из последней сотни — на её место встают старые: они уже есть в прочитанных страницах.
         "     else if(pages&&old?.historyRev===next.historyRev&&first<old.messages[0]?.id)history.set(next.id,pages.filter(m=>m.id<first))\n"
         "     else if(!old||old.historyRev!==next.historyRev||next.messages.length>=100", 1),
        # Изменились одни реакции — стоит нижний край ленты, а что выше, расступается.
        ("chat.react-hold", "    if(!locating&&(force||down))bottom()\n    else if(pinned)", "    if(stir)stir.hold()\n    else if(!locating&&(force||down))bottom()\n    else if(pinned)", 1),
        ("chat.react-play", "    if(roundFlight)alignRoundFlight()\n", "    stir?.play();relight()\n    if(roundFlight)alignRoundFlight()\n", 1),
        ("chat.shot-choose", "fileDraft={file:f,voice,duration,round};", "gauge(f);fileDraft={file:f,voice,duration,round};", 1),
        ("chat.lay-photos", "      const f=msg(img.dataset.img)?.file;if(f)getUrl(f)", "      const f=sight(img.dataset.img)?.file;if(f)lendShot(img,f);if(f)getUrl(f)", 1),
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
        # Под снимком без подписи и под кружком реакции висят ниже самого пузыря, а время остаётся на нём.
        ("chat.react-out", "   const metadata=inlineStamp?'':reacts?`<div class=\"messageMeta\"><div class=\"reactions\">${reacts}</div>${stamp}</div>`:stamp\n",
         "   const isBare=(kind==='image'||kind==='video')&&!m.text\n"
         "   const metadata=inlineStamp?'':!reacts?stamp:isBare?`${stamp}<div class=\"messageMeta out\"><div class=\"reactions\">${reacts}</div></div>`:\n"
         "     `<div class=\"messageMeta\"><div class=\"reactions\">${reacts}</div>${stamp}</div>`\n", 1),
        ("chat.shot-class", "${photoOnly?' photoOnly':''}", "${shot?m.text?' snap':' snap over':''}${reacts&&isBare?' moodOut':''}", 1),
        ("chat.open-part-keep", "edge=feed.getBoundingClientRect().top\n", "edge=openPart(feed).top\n", 1),
        ("chat.letters-url", "   const which=id,scene=sceneGeneration\n", "   if(f.local)return f.local\n   const which=id,scene=sceneGeneration\n", 1),
        # Последнее в списке чатов — и то, что ещё едет: с часами, не ушло — с красным знаком.
        ("chat.letters-latest", " const latest=r=>r.messages.findLast(", " const latest=r=>waiting(r).findLast(m=>!m.next)||messages(r).findLast(", 1),
        # Удалённое у себя исчезает сразу, хотя сервер о нём ещё не знает (pick.js, eraseMine).
        ("chat.withheld", " const messages=r=>[...(history.get(r.id)||[]),...r.messages]\n",
         " const messages=r=>{const all=[...(history.get(r.id)||[]),...r.messages];return withheld.size?all.filter(m=>!withheld.has(r.id+' '+m.id)):all}\n", 1),
        # Режим выбора держится и без выбранного: о нём говорит picking, а не число отмеченных.
        ("chat.pick-release", "presence.idle();marked.clear();$('main')?.classList.remove('selecting');targets.clear();copyIds=[]\n", "presence.idle();dropPick();haul=null\n", 1),
        # Переслать: лист — relay.js; что пересылают, помнит черновик чата, и стоит оно над полем, пока не отправят.
        ("chat.relay-state", " let targets=new Set(),copyIds=[],copyToken='',paletteOpen=false\n", " let paletteOpen=false\n", 1),
        ("chat.relay-fresh", "   if(modal==='forward'&&(copyIds.some(i=>!msg(i)||msg(i).deleted)||[...targets].some(r=>!db.rooms.some(x=>x.id===r))))closeOverlay()\n", "   freshRelay()\n", 1),
        ("chat.relay-act", "    if(op==='forward'){\n      // Keep the picker over the source until the destination is ready.\n      if(!res||res.ok===false)throw Error('Не удалось переслать сообщения')\n    }else if(", "    if(", 1),
        ("chat.relay-term", " function listContent(currentFolder,hidden,available,limit=0){\n", " function listContent(currentFolder,hidden,available,limit=0,term=filter){\n", 1),
        ("chat.relay-term-rows", "currentFolder.list.filter(r=>!filter||match(title(r),filter)||!group(r)&&staffMatch(peer(r),filter,match))", "currentFolder.list.filter(r=>!term||match(title(r),term)||!group(r)&&staffMatch(peer(r),term,match))", 1),
        ("chat.relay-term-archive", "&&!!hidden.length&&!filter\n", "&&!!hidden.length&&!term\n", 1),
        ("chat.relay-keep", "if(id&&input&&!editing)storage.set(id,{text:input.value,reply})\n", "if(id&&input&&!editing)storage.set(id,{text:input.value,reply,haul})\n", 1),
        ("chat.relay-back-in", "input.value=saved?.text||'';reply=saved?.reply||null\n", "input.value=saved?.text||'';reply=saved?.reply||null;haul=saved?.haul||null\n", 1),
        ("chat.relay-have", "const have=!!(t.value.trim()||fileDraft||editing)\n", "const have=!!(t.value.trim()||fileDraft||editing||haul)\n", 1),
        ("chat.relay-ready", "$('.send').disabled=sending||(!t.value.trim()&&!fileDraft)\n", "$('.send').disabled=sending||(!t.value.trim()&&!fileDraft&&!haul)\n", 1),
        # Взяли сообщение в правку — клавиатура поднимается сама, как у ответа.
        ("chat.edit-keys", "$('.entry').value=m.text;fit();renderRef();$('.entry').focus();break\n",
         "$('.entry').value=m.text;fit();renderRef();host.askKeys?.();$('.entry').focus({preventScroll:true});break\n", 1),
        ("chat.ref-words", "    const title=editing?'Изменить сообщение':m?'Ответ · '+get(m.author).name:'Ответ на сообщение'\n",
         "    const title=editing?'Редактирование':m?'В ответ '+get(m.author).name:'Ответ на сообщение'\n", 1),
        ("chat.ref-look", "      '<strong class=\"ell\">'+esc(title)+'</strong>'+ell(text),'refSource')+\n",
         "      refPic(m?.file)+refTexts(title,text),'refSource'+(m&&!m.text?' isQuiet':''))+\n", 1),
        ("chat.ref-pics", "  row._content=html;row.hidden=!html;row.innerHTML=html\n", "  row._content=html;row.hidden=!html;row.innerHTML=html;drawRefs(row)\n", 1),
        ("chat.relay-line", "  if(fileDraft?.photos){\n    const photos=fileDraft.photos\n    html+=", "  if(haul&&!editing)html+=haulLine()\n  if(fileDraft?.photos){\n    const photos=fileDraft.photos\n    html+=", 1),
        ("chat.relay-back", "   if(modal){closeOverlay();return true}\n", "   if(relay?.isSeeking){seekRelay(false);return true}\n   if(modal){closeOverlay();return true}\n", 1),
        ("chat.pick-arrival", "&&!modal&&!marked.size&&!leaving&&", "&&!modal&&!picking&&!leaving&&!isBack&&", 1),
        # Удаление отменили (pick.js, bringBack): у собеседника сообщение возвращается так же — соседи расступаются.
        ("chat.back-files", "    const ids=new Set(messages(r).map(m=>m.file?.id).filter(Boolean))\n",
         "    const ids=new Set([...heldFiles,...messages(r).map(m=>m.file?.id).filter(Boolean)])\n", 1),
        ("chat.back-older", "    const older=['delete','deleteMany','react'].includes(op)", "    const older=['delete','deleteMany','undelete','react'].includes(op)", 1),
        ("chat.back-lost", "   db=state;me=db.me\n", "   const lost=new Set(room()?messages(room()).filter(m=>m.deleted).map(m=>m.id):[])\n   db=state;me=db.me\n", 1),
        ("chat.back-draw", "    paint(false,false,confirmed);renderRef();syncUI()\n",
         "    const draw=()=>paint(false,false,confirmed)\n    messages(r).some(m=>!m.deleted&&lost.has(m.id))?letBack(draw):draw()\n    renderRef();syncUI()\n", 1),
        ("chat.pick-paint", "    if(marked.size)renderPick()\n", "    if(picking)renderPick()\n", 1),
        ("chat.pick-respond", "||rec?.active()||sending||marked.size)return\n", "||rec?.active()||sending||picking)return\n", 1),
        ("chat.pick-tap", "    if(marked.size&&line&&", "    if(picking&&line&&", 1),
        ("chat.pick-back", "   if(marked.size){clearPick();return true}\n", "   if(picking){clearPick();return true}\n", 1),
        ("chat.pick-swipes", "&&!marked.size&&!", "&&!picking&&!", 2),
        ("chat.pick-share", "   case 'shareMany':await shareSelected();break\n   case 'copySelected':await shareSelected(true);break\n",
         "   case 'shareMany':await sharePicked();break\n   case 'shareReady':closeOverlay();await shareReady();break\n", 1),
        ("chat.pick-erase", "   case 'eraseConfirm':case 'removeMsg':await confirmErase(node);break\n",
         "   case 'eraseAll':await confirmErase();break\n   case 'eraseMine':await confirmErase(true);break\n", 1),
        # Страницу прячут — удаление, которое ещё можно отменить, уходит на сервер сразу: назад могут и не вернуться.
        ("chat.undo-hide", "if(!document.hidden){poll();readLast()}else {", "if(!document.hidden){poll();readLast()}else {flushUndo();", 1),
        ("chat.undo-leave", "   endPreview()\n   for(const item of outbox.values())forgetRecording(item)\n", "   endPreview();flushUndo()\n   for(const item of outbox.values())forgetRecording(item)\n", 1),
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
        # Отправку отменили — кружок, который браузер ещё собирает, дальше не собирают.
        ("chat.voice-quit", " function forgetRecording(item){\n", " function forgetRecording(item){\n   item.quit?.()\n", 1),
        ("chat.voice-feed", "   const feed=$('.feed'),anchor=feed.lastElementChild\n   const oldBottom=anchor?.getBoundingClientRect().bottom\n   reply=null;remember()",
         "   const feed=$('.feed')\n   reply=null;remember()", 1),
        ("chat.voice-arrive", """   updateOutbox();bottom()
   if(origin?.rect.width&&!document.hidden&&!reduced()&&feed.animate){
     launchRound(item,origin,feed,anchor,oldBottom)
   }else motion(item.el,[{translate:'0 24px',opacity:.25,scale:.94},{translate:'0 0',opacity:1,scale:1}],330,{easing:liftCurve})
   drainOutbox()
 }
""", """   endTrip(true)
   const far=gap()>LONG
   sendOrigin=reduced()||document.hidden?null:Object.assign(origin||{},{voice:true,feed,scroll:feed.scrollTop})
   paint();sendOrigin=null;refreshList()
   far?travel(Infinity):bottom()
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
        # Касание дорожки включает голосовое, как касание кнопки (voice.js). Мышь по-прежнему ставит ползунок туда, куда нажали.
        ("chat.voice-rail-mouse", "    const node=e.target.closest('[data-action]')\n    if(!node){\n      if(offMenu(e)",
         "    const node=e.target.dataset?.seek?null:e.target.closest('[data-action]')\n    if(!node){\n      if(offMenu(e)", 1),
        ("chat.voice-local", "&&row.classList.contains('self')&&\n      $('.words',row)?.textContent===origin.text)",
         "&&row.classList.contains('self')&&\n      (origin.voice||$('.words',row)?.textContent===origin.text))", 1),
        ("chat.voice-fly", "       if(node===local&&sendText(feed,node,bub,origin))continue\n",
         "       if(node===local&&(origin.voice?sendVoice(feed,node,origin,offset):sendText(feed,node,bub,origin)))continue\n", 1),
        ("chat.voice-rise", "       motion(node,[{translate:'0px '+offset+'px'},{translate:'0px 0px'}],local?400:365,{easing:local?sendRise:riseCurve,id:'history-rise'})\n",
         "       local?motion(node,[{translate:'0px '+offset+'px'},{translate:'0px 0px'}],origin.voice?flyTime:400,{easing:origin.voice?flyY:sendRise,id:'history-rise'})\n"
         "         :motion(node,stages(SETTLE,k=>({translate:'0px '+offset*(1-k)+'px'})),400,{easing:'linear',id:'history-rise'})\n", 1),
        ("chat.rise-curve", " const liftCurve='cubic-bezier(.17,.8,.24,1)'\n const riseCurve=globalThis.CSS?.supports('animation-timing-function','linear(0,1)')\n"
         "   ?'linear(0,.075 5%,.239 10%,.426 15%,.6 20%,.742 25%,.85 30%,.925 35%,.973 40%,1 45%,1.021 55%,1.015 65%,1 100%)'\n   :liftCurve\n", "", 1),
        # Пришедшее поднимается снизу на всю свою высоту, вместе со всей перепиской, той же пружиной и проступает.
        ("chat.came-rise", "       const shift=Math.min(48,Math.max(12,rect.height*.62))\n       motion(node,[{translate:'0px '+shift+'px',opacity:0},{translate:'0px 0px',opacity:1}],365,{easing:riseCurve,id:'message-arrive'})\n",
         "       const way=offset>1&&offset<boundary.height?offset:Math.min(rect.height,boundary.height/2)\n"
         "       motion(node,stages(SETTLE,k=>({translate:'0px '+way*(1-k)+'px',opacity:k})),400,{easing:'linear',id:'message-arrive'})\n", 1),
        ("chat.rise-app", "   for(const node of feed.children){\n     const rect=node.getBoundingClientRect()\n     if(rect.bottom+Math.max(0,offset)<boundary.top",
         "   const led=liftFeed(feed,rows,oldIds,local,offset,origin)\n   if(led&&!prime)return\n"
         "   for(const node of feed.children){\n     const rect=node.getBoundingClientRect()\n     if(rect.bottom+Math.max(0,offset)<boundary.top", 1),
        # Поле складывается одним махом, а стекло, цитату и текст от прежних мест везёт приложение (letters.js, foldField).
        ("chat.fold-ref", "  const follow=gap()<48,start=space.offsetHeight\n", "  const follow=gap()<48,start=space.offsetHeight,fold=foldField(2,row)\n", 1),
        ("chat.fold-ref-end", "  const end=space.offsetHeight\n  if(start!==end){\n    const anim=",
         "  const end=space.offsetHeight,led=start!==end&&fold?.(follow)\n  if(start!==end&&!led){\n    const anim=", 1),
        ("chat.fold-ref-caret", "    if(anim&&follow){\n", "    if(anim)anim.finished.then(seatCaret,()=>{})\n    else requestAnimationFrame(seatCaret)\n    if(anim&&follow){\n", 1),
        ("chat.fold-ref-show", "  if(html)motion(row,[{opacity:.15,", "  if(html&&!led)motion(row,[{opacity:.15,", 1),
        ("chat.fold-text", "  const down=gap()<48\n  const have=", "  const down=gap()<48,fold=foldField(3)\n  const have=", 1),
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
        # ── голосовое и кружок (voice.js, round.js) ──
        ("chat.play-over", "      if(playingRound&&$('video',playingRound)===prev.media)resetRound()\n      if(track?.audio===prev.media)updatePlay()\n    }\n",
         "      if(prev.media===film)roundOver()\n    },\n"
         "    began(item){hear(item.room,item.id)},\n"
         "    next:playNext,wake:wakeFilm,orb:tapRound\n", 1),
        ("chat.play-follow", "    track=item?.file.voice?{room:item.room,id:item.id,audio:item.media}:null\n"
         "    if(track){rate=track.audio.playbackRate;updatePlay()}\n"
         "    if(playingRound?.isConnected)updateRound(playingRound)\n",
         "    followTrack(item)\n", 1),
        ("chat.play-stay", "  if(keepMedia){\n    playGeneration++\n    if(playingRound){keepVideo($('video',playingRound));playingRound=null}\n  }else stopTrack()\n",
         "  if(!keepMedia)stopTrack()\n", 1),
        ("chat.play-rate", "   case 'rate':\n"
         "     if(track?.room===id&&track.id===+k&&!track.audio.paused){\n"
         "      playback.cycle()\n"
         "      motion(node,[{transform:'scale(.86)'},{transform:'scale(1.07)',offset:.55},{transform:'scale(1)'}],190)\n"
         "     }\n"
         "     break\n", "", 1),
        ("chat.play-tone", "   if(!b||b.matches('.photoOnly,:has(.roundNote)'))return\n", "   if(!b||b.matches('.photoOnly,.orb'))return\n", 1),
        ("chat.play-disc", "   const glyphs=music?voiceIcon(false)+voiceIcon(true):icon(", "   const glyphs=music?voiceIcon:icon(", 1),
        # Строку собрали заново, а музыка в ней играет — знак стоит, а не поворачивается снова.
        ("chat.play-music", "     playingFile.classList.remove('filePlaying')\n     playingFile.setAttribute('aria-label','Воспроизвести '+playingFile.title)\n   }\n"
         "   playingFile=active\n   if(active){\n     active.classList.add('filePlaying')\n",
         "     playingFile.classList.remove('filePlaying')\n     playingFile.setAttribute('aria-label','Воспроизвести '+playingFile.title)\n"
         "     turnKey($('.fileDisc',playingFile),false)\n   }\n"
         "   if(active){\n     turnKey($('.fileDisc',active),true,playingFile?.dataset.action===active.dataset.action)\n     active.classList.add('filePlaying')\n", 1),
        ("chat.play-music-end", "     active.setAttribute('aria-label','Пауза · '+active.title)\n   }\n", "     active.setAttribute('aria-label','Пауза · '+active.title)\n   }\n   playingFile=active\n", 1),
        # Текст стоит над временем, а не под ним: последняя строка делит место с ним.
        ("chat.voice-bubble", "${reacts&&isBare?' moodOut':''}\">${author?", "${reacts&&isBare?' moodOut':''}${m.file?.round?' orb':''}${isUnheard(m)?' isFresh':''}\"${voiceWidth(m.file)}>${author?", 1),
        ("chat.voice-text", "${txt}${metadata}${transcriptRegion(m)}", "${txt}${transcriptRegion(m)}${metadata}", 1),
        ("chat.voice-await", "    const awaiting=new Set($$('.speech[aria-hidden=\"false\"] .asrStatus',feed).map(el=>el.closest('[data-mid]').dataset.mid))\n",
         "    const awaiting=new Set($$('.letters.isBusy',feed).map(el=>el.closest('[data-mid]').dataset.mid)),spelled=[]\n", 1),
        ("chat.voice-spelled", "        setTranscript(button,true)\n        if(awaiting.has(row.dataset.mid)&&!$('.asrStatus',row))speechMotion.open(button.closest('.bub'))\n",
         "        awaiting.has(row.dataset.mid)&&$('.speech',row)?spelled.push(button):setTranscript(button,true)\n", 1),
        ("chat.voice-draw", "    syncMusicFile(playback.current())\n    for(const doc of", "    drawWaves(feed)\n    syncMusicFile(playback.current())\n    for(const doc of", 1),
        ("chat.voice-follow", "    updatePlay()\n    if(stir)stir.hold()", "    followTrack(playback.current())\n    if(stir)stir.hold()", 1),
        # Речь распознали, пока текст ждали раскрытым, — он раскрывается на глазах.
        ("chat.voice-spell", "    if(!locating&&(force||down))readLast()\n", "    if(!locating&&(force||down))readLast()\n    for(const button of spelled)setTranscript(button,true,true)\n", 1),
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
        # Снимок или ролик, посланный файлом, — документ.
        ("chat.doc", "f.voice?'voice':f.mime?.startsWith('image/')", "f.voice?'voice':f.doc?'file':f.mime?.startsWith('image/')", 1),
        ("chat.doc-row", "canPreviewPhoto=f=>f?.mime?.startsWith('image/')&&", "canPreviewPhoto=f=>type(f)==='image'&&", 1),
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
   clearPick()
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


def cut(src: str, name: str, start: str, end: str, put: str) -> str:
    for mark in (start, end or start):
        if src.count(mark) != 1:
            raise BuildError(f"вырезка «{name}»: строка найдена {src.count(mark)} раз: {mark.strip()[:60]}")
    a, b = src.index(start), src.index(end) if end else len(src)
    if a > b:
        raise BuildError(f"вырезка «{name}»: конец раньше начала")
    return src[:a] + put + src[b:]


def patch(name: str, src: str) -> str:
    if name in FROM:
        src = src[src.index(FROM[name]):]
    for title, start, end, put in CUT.get(name, []):
        src = cut(src, title, start, end, put)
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
    body = "\n".join([part["before"], GLIDE, UNFOLD, EMOJI, OWN, BURST, PAPER, DECK, DUST, FOLD, REEL, KIND, PEN, VIEWER] + [patch(n, _read(PKG / f"{n}.js")) for n in JS] + [part["after"]])
    for left in LEFT_JS:
        if left in body.replace("SHADOW?SHADOW.activeElement:document.activeElement", ""):
            raise BuildError(f"в сборке осталось: {left}")
    css = "\n".join([patch(f"{n}.css", _read(PKG / f"{n}.css")) for n in CSS] + [_read(SRC / f"{n}.css") for n in OURS])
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
