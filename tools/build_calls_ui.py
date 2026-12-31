#!/usr/bin/env python3
"""Сборка экрана звонков: vendor/ambar-calls-ui.js — один файл на STAR, оператора и водителя.

Вид целиком взят из пакета «AMBAR · Calls UI» и его «Дополнения 02» (владелец,
29 дек 2026): файлы эталона лежат в calls_ui/pkg/ без единой правки руками —
в том виде, какой даёт rebuild.py дополнения (контрольные суммы сошлись). Здесь из них убирается только
стенд — выдуманные люди и журнал, сценарии, рамка телефона, звуки, имитация
соединения, фото — и на эти места встаёт связка с настоящим движком звонков
vendor/ambar-call.js (calls_ui/adapter.js). Вёрстка, значки, шрифт, сфера, жесты
и анимации остаются файлами пакета.

Каждая замена названа и обязана найти своё место ровно один раз. Пришёл новый
пакет, и место уехало — сборка падает с именем замены, а не собирает молча
что-то похожее. То же с контрольными суммами файлов пакета.

В сборку не идут: ui/actions.js, start.js (стенд), tones.js (рингтоны: трель у
движка одна), people.webp и supply.webp (постановочные фото), sound/ (звуки стенда), shell.html,
а из ui/inline.js — вопрос «Включить камеру?» (в приложении камеру водителя
включает оператор или старший, вопроса и ответа на него в действующей связи нет).
Из ui/data.js берутся только названные строки (значки, кнопки, подписи) — см. DATA.
Выбор, куда идёт голос (ui/routes.js), работает только в приложении STAR на айфоне: в
телеграме и в браузере список устройств пуст, и кнопки нет.

    python3 tools/build_calls_ui.py            собрать
    python3 tools/build_calls_ui.py --check    собрать в памяти и сверить с vendor/
    python3 tools/build_calls_ui.py --manifest записать контрольные суммы пакета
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
SRC = ROOT / "calls_ui"
PKG = SRC / "pkg"
OUT = ROOT / "vendor" / "ambar-calls-ui.js"

# Порядок — как в ui/build.cjs пакета; на месте data.js, actions.js и start.js —
# три части связки (голова, управление, хвост).
VIEW_A = ["profile", "lists", "poster", "call", "routes", "inline", "result", "layers", "glass", "light"]
VIEW_B = ["motion"]
CSS = ["design", "extra", "profile", "conversation", "result", "tablet", "inline", "shared-glass"]

SHELL = ('<div id="ap27" class="closed"><i class="ctprobe"></i><div class="device hosted">'
         '<div class="system"></div><div class="stage">'
         '<div class="background"></div><div class="compact"></div>'
         '<div class="session" hidden></div>'
         '<div class="layers"></div><div class="notice" role="status" aria-live="polite"></div>'
         '</div></div><div class="vpark" hidden></div></div>')

HEAD = ("/* AMBAR · звонки: общий вид телефона для STAR, оператора и водителя.\n"
        "   Собрано tools/build_calls_ui.py из calls_ui/pkg (пакет AMBAR-Calls-UI с дополнением 02,\n"
        "   как присланы)\n"
        "   и calls_ui/adapter.js (связка с vendor/ambar-call.js). Руками не править.\n"
        "   Значки: Lucide (ISC), шрифт: Manrope (OFL) — лицензии в calls_ui/pkg/. */\n")


class BuildError(Exception):
    pass


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def manifest() -> dict:
    return {p.name: _sha(p) for p in sorted(PKG.iterdir()) if p.is_file()}


def _manifest_file() -> dict:
    out = {}
    for line in _read(SRC / "pkg.sha256").splitlines():
        if line.strip():
            h, name = line.split()
            out[name] = h
    return out


def check_manifest() -> None:
    want, got = _manifest_file(), manifest()
    if want != got:
        diff = sorted(set(want.items()) ^ set(got.items()))
        raise BuildError("файлы пакета не те, что записаны в calls_ui/pkg.sha256: "
                         + ", ".join(sorted({n for n, _ in diff})))


# ── замены ───────────────────────────────────────────────────────────────────
def swap(src: str, name: str, old: str, new: str) -> str:
    n = src.count(old)
    if n != 1:
        raise BuildError(f"замена «{name}»: место найдено {n} раз, а не один")
    return src.replace(old, new)


def swap_n(src: str, name: str, old: str, new: str, times: int) -> str:
    n = src.count(old)
    if n != times:
        raise BuildError(f"замена «{name}»: место найдено {n} раз, а не {times}")
    return src.replace(old, new)


def cut(src: str, name: str, head: str, put: str = "") -> str:
    """Убрать функцию: от строки-заголовка до первой строки «}» включительно."""
    lines = src.split("\n")
    at = [i for i, s in enumerate(lines) if s == head]
    if len(at) != 1:
        raise BuildError(f"вырезка «{name}»: заголовок найден {len(at)} раз, а не один")
    i = at[0]
    for j in range(i + 1, len(lines)):
        if lines[j] == "}":
            return "\n".join(lines[:i] + ([put] if put else []) + lines[j + 1:])
        if lines[j][:1] not in (" ", "\t", ""):
            break
    raise BuildError(f"вырезка «{name}»: не найден конец функции")


def cut_span(src: str, name: str, first: str, before: str, put: str = "") -> str:
    """Убрать строки от строки first (включительно) до строки, начинающейся с before."""
    lines = src.split("\n")
    a = [i for i, s in enumerate(lines) if s == first]
    b = [i for i, s in enumerate(lines) if s.startswith(before)]
    if len(a) != 1 or len(b) != 1 or b[0] <= a[0]:
        raise BuildError(f"вырезка «{name}»: границы найдены {len(a)} и {len(b)} раз")
    return "\n".join(lines[:a[0]] + ([put] if put else []) + lines[b[0]:])


def take_line(src: str, name: str, prefix: str) -> str:
    got = [s for s in src.split("\n") if s.startswith(prefix)]
    if len(got) != 1:
        raise BuildError(f"строка «{name}»: найдена {len(got)} раз, а не один")
    return got[0]


def take_fn(src: str, name: str, head: str) -> str:
    lines = src.split("\n")
    at = [i for i, s in enumerate(lines) if s == head]
    if len(at) != 1:
        raise BuildError(f"функция «{name}»: заголовок найден {len(at)} раз, а не один")
    for j in range(at[0] + 1, len(lines)):
        if lines[j] == "}":
            return "\n".join(lines[at[0]:j + 1])
    raise BuildError(f"функция «{name}»: не найден конец")


# Что берётся из ui/data.js слово в слово: средства отрисовки и подписи. Люди,
# журнал, сценарии, роли из адреса и состояние стенда остаются в пакете.
def data_lines() -> str:
    s = _read(PKG / "data.js")
    out = [
        take_line(s, "icon", "const icon="),
        take_line(s, "esc", "const esc="),
        take_line(s, "btn", "const btn="),
        take_line(s, "ib", "const ib="),
        take_line(s, "labels", "const labels="),
        take_line(s, "quickReply", "const quickReply="),
        take_line(s, "reason", "const reason="),
        take_line(s, "clock", "const clock="),
        take_line(s, "avStyle", "const avStyle="),
        take_fn(s, "districtText", "function districtText(p){"),
        take_fn(s, "staffBadge", "function staffBadge(p,mode){"),
        take_line(s, "mark", "const mark="),
        take_line(s, "act", "function act(type,value,extra={}){"),
        take_fn(s, "notify", "function notify(text){"),
    ]
    return "\n".join(out)


def patch_js(name: str, s: str) -> str:
    if name == "profile":
        # Истории браузера у мини-приложения нет: «назад» ведёт сама страница.
        s = swap(s, "profile.navigate",
                 "const canNavigate=()=>!INLINE&&/^https?:$/.test(location.protocol)",
                 "const canNavigate=()=>false")
        s = swap(s, "profile.tablet-title",
                 "const title=id===9?'Общий планшет':p.role==='star'?'Старший':labels[p.role]",
                 "const title=p.tablet?'Общий планшет':p.role==='star'?'Старший':labels[p.role]")
        # Вид живёт в теневом корне: фокус спрашиваем у него, а не у документа.
        s = swap(s, "profile.focus",
                 "if(document.activeElement?.matches('input'))document.activeElement.blur()",
                 "if(shadow.activeElement?.matches('input'))shadow.activeElement.blur()")
        s = swap(s, "profile.section-guard",
                 "tabindex=\"-1\">'+profileHtml(id)+'</section>'",
                 "tabindex=\"-1\">'+(people[id]?profileHtml(id):'')+'</section>'")
        s = swap(s, "profile.sync-guard",
                 "const buttons=page.querySelector('.contactButtons')",
                 "const buttons=p&&page.querySelector('.contactButtons')")
    elif name == "lists":
        # «Домашний экран» стенда: в приложении это «телефон закрыт» — под ним
        # страница самого приложения, рисовать нечего.
        s = cut_span(s, "lists.launch", " if(entry){", " const head=tab==='recent'",
                     " if(entry)return ''")
        s = swap(s, "lists.driver-priority",
                 "if(role==='driver')return '<div class=\"priority\">'+btn('profile:1',avatar(people[1])+"
                 "'<span><small>Ваш оператор · B1</small><strong>'+esc(people[1].name)+'</strong></span>',"
                 "'priorityPeer','Профиль · '+people[1].name)+ib('dial:1','Phone','Позвонить · '+people[1].name,"
                 "'priorityDial',21)+'</div>'",
                 "if(role==='driver')return ownOperator()")
        s = swap(s, "lists.op-mine", "problem==='nomine'?[]:[0,3,10]", "mineIds()")
        # Район приходит с сервера — в разметку только экранированным.
        s = swap(s, "lists.district-esc", "`<small>${p.district}</small>`", "`<small>${esc(p.district)}</small>`")
        # Доступ к микрофону — отдельное состояние (perm): список под плашкой остаётся живым.
        s = swap(s, "lists.perm",
                 "${['permissions','denied'].includes(problem)?btn('permissions',icon('Mic',22)+`<span>${problem==='permissions'?",
                 "${perm?btn('permissions',icon('Mic',22)+`<span>${perm==='permissions'?")
        s = swap(s, "lists.nomine",
                 "else if(title==='Ваши водители'&&problem==='nomine'&&!query)",
                 "else if(title==='Ваши водители'&&!sheet&&!query)")
        s = swap(s, "lists.pick",
                 " if(['error','outage'].includes(problem))html=blank(",
                 " if(problem==='pick')html=blank('Headset','Сначала выберите оператора')\n"
                 " else if(['error','outage'].includes(problem))html=blank(")
    elif name == "poster":
        # Нет разрешённых фраз — остаются отказ и слайд.
        s = swap(s, "poster.reply", '<div class="answers">${reject}${reply}</div>',
                 '<div class="answers">${reject}${quickReply[role]?.length?reply:\'\'}</div>')
    elif name == "call":
        # Вместо постановочных снимков — места под настоящие <video> (связка).
        s = cut(s, "call.cameraPhoto", "function cameraPhoto(local,small=false){")
        s = cut(s, "call.flipVideoLens", "function flipVideoLens(){")
        # «Восстановить связь» кнопкой: движок пересобирает соединение сам.
        s = cut(s, "call.recover", "function recoverCallLink(){")
        s = swap(s, "call.weak",
                 "btn('recover',sign()+(videoOn()?'':'<span class=\"weakLabel\">Слабая связь</span>'),"
                 "'weakControl','Слабая связь. Восстановить соединение')",
                 "'<span class=\"weakControl\">'+sign()+(videoOn()?'':'<span class=\"weakLabel\">Слабая связь</span>')+'</span>'")
        s = swap(s, "call.lost",
                 "call.link==='lost'?btn('recover',icon('WifiOff',17)+status(),'errorchip'):''",
                 "call.link==='lost'?'<span class=\"errorchip\" role=\"status\">'+icon('WifiOff',17)+status()+'</span>':''")
        s = swap(s, "call.mute", "act('mute',!call.muted)", "act('mute',engineMute(!call.muted))")
        # Имена приходят с сервера — в разметку только экранированными.
        s = swap(s, "call.name-video", "<span><b>${p.name}</b>${title}</span>", "<span><b>${esc(p.name)}</b>${title}</span>")
        s = swap(s, "call.name-mini", "+`<span>${call.peer.name}</span>`+", "+`<span>${esc(call.peer.name)}</span>`+")
        # Вопроса «Включить камеру?» в действующей связи нет: камеру водителя включает
        # оператор или старший, телефон водителя поднимает её сам (см. inline).
        s = swap(s, "call.offer", " if(requestShown&&!mini)offerCamera()\n", "")
        s = swap(s, "call.driver-label",
                 "a==='driver'?(call.remote?'Выключить камеру водителя':camPending?'Отменить запрос':'Запросить камеру водителя'):t)",
                 "t)")
        s = swap(s, "call.localPic", "const localPic=()=>role==='op'?4:role==='driver'?8:2\n", "")
        # Пока движок связь не измерил, «хорошей» её не называем.
        s = swap(s, "call.sign", "call.link==='ok'?'Хорошая связь':", "call.link==='ok'?(E.quality?'Хорошая связь':'Связь измеряется'):")
        # Кто управляет камерой водителя, говорит сервер (camallow.grant).
        s = swap(s, "call.driver-control",
                 "const hasDriverControl=()=>call.peer?.role==='driver'&&role!=='driver'",
                 "const hasDriverControl=()=>E.canGrant")
        # Куда идёт голос, выбирают только в приложении на айфоне: там список устройств даёт
        # движок (связка: outputs). В телеграме и в браузере он пуст — и кнопки нет.
        s = swap(s, "call.route",
                 "const route=tablet?!headset?'':action('route',routeI(),routeButtonLabel(),'active',true):"
                 "platform==='tg'?'':action('route',routeI(),routeButtonLabel(),"
                 "routeName==='Телефон'?'':'active',routeName!=='Телефон')",
                 "const route=!outputs.length||tablet&&!headset?'':action('route',routeI(),routeButtonLabel(),"
                 "routeName==='Телефон'?'':'active',routeName!=='Телефон')")
        s = swap(s, "call.routeI",
                 "const routeI=()=>routeName==='AirPods Pro'?'Pods':routeName==='Динамик'?'Loudspeaker':'Volume2'\n",
                 "")
        s = swap(s, "call.render-end",
                 " if(mini||!exists)markRead()\n drawMeter()\n}",
                 " if(mini||!exists)markRead()\n mountStreams();coverSync()\n drawMeter()\n}")
        s = swap(s, "call.render-result", " if(endState){drawMeter();return}\n",
                 " if(endState){mountStreams();coverSync();drawMeter();return}\n")
    elif name == "routes":
        # Устройства называет приложение, а не макет: список, подписи и значки — в связке.
        s = cut_span(s, "routes.choices", "const routeChoices=()=>[", "let outputGrab=null")
        s = cut(s, "routes.label", "function routeButtonLabel(){")
        # Имя наушников человек даёт сам — в разметку только экранированным.
        s = swap(s, "routes.esc", "icon(k,24)+'<span>'+t+'</span>'", "icon(k,24)+'<span>'+esc(t)+'</span>'")
        s = swap(s, "routes.pick", " routeName=name // Confirmed immediately in the offline simulator only.\n",
                 " engineRoute(name)\n")
    elif name == "inline":
        s = cut(s, "inline.offerCamera", "function offerCamera(){")
        s = cut(s, "inline.cameraDecision", "function cameraDecision(el,accepting){")
        # Вид живёт в теневом корне: фокус спрашиваем у него.
        s = swap_n(s, "inline.focus", "document.activeElement", "shadow.activeElement", 3)
        # Фраза уходит прежним действием отклонения — один раз; итог покажет событие движка.
        s = swap(s, "inline.say", "finish('declined','Ответ · '+quickReply[role][index])",
                 "decline(quickReply[role][index])")
    elif name == "layers":
        s = swap(s, "layers.tones-reset", " cancelListen();cancelAnimationFrame(waveRAF);toneDrag=null\n", "")
        s = swap(s, "layers.tones", " case 'tones':return presentTone()\n", "")
        s = swap(s, "layers.more",
                 "people[quick]?.name||'Выбрать'):'')+option('tones','Bell','Рингтоны',activeTone().name)"
                 "+option('permissions','Mic','Микрофон и камера')+option('sound','Volume2','Звуки стенда',"
                 "showAudio?'Вкл':'Выкл')+option('demoIncoming','PhoneIncoming','Входящий вызов','Демо');break",
                 "people[quick]?esc(people[quick].name):'Выбрать'):'')+option('permissions','Mic','Микрофон и камера');break")
        # Камеру водителя оператор и старший включают сами, без запроса и ответа.
        s = swap(s, "layers.driver",
                 "camPending?'Отменить запрос':call.remote?'Выключить камеру водителя':'Запросить камеру водителя'",
                 "driverCamNext()?'Включить камеру водителя':'Выключить камеру водителя'")
        s = swap(s, "layers.recover",
                 "+(call.link!=='ok'?option('recover','RefreshCw','Восстановить связь','Демо'):'')", "")
        s = swap(s, "layers.permissions",
                 "html=option('micOK','Mic','Микрофон',problem==='denied'?'В настройках':'Разрешить')"
                 "+option('camOK','Video','Камера','При включении')"
                 "+'<p>В демо доступ к устройствам не запрашивается.</p>';break",
                 "html=option('micOK','Mic','Микрофон',micWord(),micHave())"
                 "+option('camOK','Video','Камера',camWord(),camHave());break")
        s = swap(s, "layers.driver-sheet",
                 " case 'driver':title='Камера водителя';html='<p>Водитель получит запрос. Видео появится после "
                 "подтверждения.</p>'+btn('sendRequest',icon('Video',20)+'Отправить запрос','fill');break\n", "")
    elif name == "glass":
        s = swap(s, "glass.tones-dismiss", " cancelListen()\n if(scene==='tones')markScene('list')\n", "")
        s = cut_span(s, "glass.tones-page", " if(panel==='tones'&&!reduce.matches){",
                     " if(panel==='keys'&&call.keys&&!reduce.matches)")
    elif name == "light":
        s = swap(s, "light.torch", "act('torch',clampLevel(v),{available:true})",
                 "act('torch',engineTorch(clampLevel(v)),{available:true})")
    elif name == "motion":
        s = swap(s, "motion.levels",
                 " // Fixture meters only. Native levels are fed by the media adapter.\n"
                 " const mine=talking&&!call.muted?(.51+.45*Math.sin(t*3.1))*(.64+.33*Math.sin(t*13)):0\n"
                 " const peer=talking&&!call.quiet?(.51+.45*Math.cos(t*2.35))*(.67+.26*Math.cos(t*16)):0\n",
                 " const [mine,peer]=voiceLevels(talking,t)\n")
        s = swap(s, "motion.tones-1", "if(v!==meterVisible){meterVisible=v;drawMeter();if(panel==='tones')paintWave()}",
                 "if(v!==meterVisible){meterVisible=v;drawMeter()}")
        s = swap(s, "motion.tones-2", " drawMeter()\n if(panel==='tones')paintWave()\n}\nif(motionQuery.addEventListener)",
                 " drawMeter()\n}\nif(motionQuery.addEventListener)")
        # Рамка телефона, масштаб макета и строка состояния — стенд; размеры даёт связка.
        s = cut(s, "motion.geometry", "function geometry(){")
    return s


def patch_css(name: str, s: str) -> str:
    if name == "design":
        # Как в ui/build.cjs пакета: каждое правило — в области корня телефона.
        out = []
        for line in s.split("\n"):
            if not line or line.startswith("#ap27"):
                out.append(line)
                continue
            i = line.index("{")
            out.append(",".join("#ap27 " + sel for sel in line[:i].split(",")) + line[i:])
        s = "\n".join(out)
        # Постановочные фото людей и склада в приложение не идут.
        s = swap(s, "design.people", "--people:PORTRAITS;--supply:SUPPLY;", "--people:none;--supply:none;")
    elif name == "shared-glass":
        # Область «единого стекла» — сам корень звонков, а не весь документ стенда.
        n = s.count('html[data-glass="unified"] #ap27 .device')
        if n < 8:
            raise BuildError(f"замена «glass.scope»: область найдена {n} раз")
        s = s.replace('html[data-glass="unified"] #ap27 .device', "#ap27 .device")
    return s


def glyphs() -> dict:
    node = shutil.which("node")
    if not node:
        raise BuildError("нет node — значки пакета (symbols.cjs) собрать нечем")
    r = subprocess.run([node, "-e", "process.stdout.write(JSON.stringify(require(process.argv[1])))",
                        str(PKG / "symbols.cjs")], capture_output=True, text=True)
    if r.returncode:
        raise BuildError("symbols.cjs не разобран: " + (r.stderr or r.stdout)[-600:])
    out = json.loads(_read(PKG / "icons.json"))
    out.update(json.loads(r.stdout))
    return out


def sections() -> dict:
    """Связка делится пометками //==[имя] на голову, управление и хвост."""
    out, name = {}, None
    for line in _read(SRC / "adapter.js").split("\n"):
        if line.startswith("//==[") and line.rstrip().endswith("]"):
            name = line.strip()[5:-1]
            out[name] = []
        elif name:
            out[name].append(line)
    for need in ("head", "control", "tail"):
        if need not in out:
            raise BuildError(f"в calls_ui/adapter.js нет части «{need}»")
    return {k: "\n".join(v) for k, v in out.items()}


def build() -> str:
    check_manifest()
    part = sections()
    head = swap(part["head"], "adapter.data", "/*PKG:data*/", data_lines())
    body = "\n;\n".join(
        [_read(PKG / "core.js"), head]
        + [patch_js(n, _read(PKG / f"{n}.js")) for n in VIEW_A]
        + [part["control"]]
        + [patch_js(n, _read(PKG / f"{n}.js")) for n in VIEW_B]
        + [part["tail"]])
    for left in ("Демо", "демо", "стенда", "demoIncoming", "verifiedSample", "AirPods", "scenario(",
                 "Рингтон", "presentTone", "paintWave", "recoverCallLink", "data:image/webp",
                 "Отправить запрос", "Запросить камеру", "Отменить запрос", "localPic(",
                 "offerCamera", "cameraDecision", "cameraChoice"):
        if left in body:
            raise BuildError(f"в сборке остался код стенда: {left}")
    css = "\n".join(patch_css(n, _read(PKG / f"{n}.css")) for n in CSS) + "\n" + _read(SRC / "host.css")
    for left in ("data:image/webp", "PORTRAITS", "html[data-glass"):
        if left in css:
            raise BuildError(f"в стилях сборки остался стенд: {left}")
    stamp = hashlib.sha256((body + css).encode("utf-8")).hexdigest()[:12]
    return (HEAD + "(function(){\n"
            "var CSS=" + json.dumps(css, ensure_ascii=False) + ";\n"
            "var FONT=" + json.dumps(_read(PKG / "fonts.css"), ensure_ascii=False) + ";\n"
            "var GLYPHS=" + json.dumps(glyphs(), ensure_ascii=False, separators=(",", ":")) + ";\n"
            "var SHELL=" + json.dumps(SHELL) + ";\n"
            "var made=null;\n"
            "function mount(opts){\n"
            "if(made)return made;\n"
            "opts=opts||{};\n"
            "var hostEl=document.createElement('div');hostEl.id='ambarCalls';\n"
            "var shadow=hostEl.attachShadow({mode:'open'});\n"
            "shadow.innerHTML='<style>'+CSS+'</style>'+SHELL;\n"
            "if(!document.getElementById('ambarCallsFont')){var f=document.createElement('style');"
            "f.id='ambarCallsFont';f.textContent=FONT;document.head.appendChild(f);}\n"
            "(opts.parent||document.body).appendChild(hostEl);\n"
            "return made=instance(hostEl,shadow,opts);\n"
            "}\n"
            "function instance(hostEl,shadow,opts){\n"
            "const INLINE=false,glyphs=GLYPHS;\n"
            + body + "\n"
            "}\n"
            "window.AmbarCallsUI={mount:mount,build:'" + stamp + "'};\n"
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
            print("calls_ui/pkg.sha256 записан:", len(manifest()), "файлов")
            return 0
        js = build()
        node_check(js)
        if "--check" in argv:
            ok = OUT.is_file() and _read(OUT) == js
            print("vendor/ambar-calls-ui.js " + ("совпадает со сборкой" if ok else "НЕ совпадает со сборкой"))
            return 0 if ok else 1
        OUT.write_text(js, encoding="utf-8")
        print(f"собрано: {OUT.relative_to(ROOT)} {len(js) // 1024} КБ")
        return 0
    except BuildError as e:
        print("СБОРКА НЕ УДАЛАСЬ:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
