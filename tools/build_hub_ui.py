#!/usr/bin/env python3
"""Сборка «Районов»: vendor/ambar-hub.js и vendor/ambar-hub.css.

Вид и движение — из пакета «AMBAR-HUB» (31 дек 2026, главная — 1 янв 2027, её
карточки «Команда» и «Машины» — 2 янв): файл лежит в hub_ui/pkg/ как прислан,
точками закрыты только вписанные в него названия районов. Здесь из него убирается
только демо — выдуманные люди, деньги, часы и переключатель примеров, — а на эти
места встаёт связка с сервером (hub_ui/adapter.js: части «//==[имя]»). Оформление рамки телефона
заменяет hub_ui/host.css.

Каждая замена названа и обязана найти своё место ровно один раз. Пришёл новый
пакет, и место уехало — сборка падает с именем замены, а не собирает молча
что-то похожее. То же с контрольной суммой файла пакета.

    python3 tools/build_hub_ui.py            собрать
    python3 tools/build_hub_ui.py --check    собрать в памяти и сверить с vendor/
    python3 tools/build_hub_ui.py --manifest записать сумму нового пакета
"""
from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "hub_ui"
PKG = SRC / "pkg" / "AMBAR-HUB.html"
OUT_JS, OUT_CSS = ROOT / "vendor" / "ambar-hub.js", ROOT / "vendor" / "ambar-hub.css"


class BuildError(Exception):
    pass


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def manifest() -> str:
    return f"{hashlib.sha256(PKG.read_bytes()).hexdigest()}  {PKG.name}\n"


def check_manifest() -> None:
    if _read(SRC / "pkg.sha256") != manifest():
        raise BuildError("файл пакета не тот, что записан в hub_ui/pkg.sha256")


class Text:
    """Текст пакета, в котором каждая правка названа и находит своё место."""

    def __init__(self, s: str):
        self.s = s

    def swap(self, name: str, old: str, new: str, n: int = 1) -> None:
        got = self.s.count(old)
        if got != n:
            raise BuildError(f"замена «{name}»: место найдено {got} раз, а не {n}")
        self.s = self.s.replace(old, new)

    def _at(self, name: str, head: str) -> int:
        lines = self.s.split("\n")
        at = [i for i, x in enumerate(lines) if x.startswith(head)]
        if len(at) != 1:
            raise BuildError(f"«{name}»: строка «{head[:60]}» найдена {len(at)} раз, а не один")
        return at[0]

    def span(self, name: str, first: str, before: str, new: str = "", was: str = "") -> None:
        """Заменить кусок от строки first до строки before (она остаётся).
        was — сумма куска: он переписан целиком (adapter.js), и если в новом
        пакете он другой, правки надо перенести руками, а не потерять молча."""
        a = self._at(name, first)
        lines = self.s.split("\n")
        b = next((i for i in range(a + 1, len(lines)) if lines[i].startswith(before)), 0)
        if not b:
            raise BuildError(f"«{name}»: не найден конец куска «{before[:60]}»")
        got = hashlib.sha256("\n".join(lines[a:b]).encode()).hexdigest()[:12]
        if was and got != was:
            raise BuildError(f"«{name}»: в пакете этот кусок другой ({got}) — перенести правки в adapter.js")
        self.s = "\n".join(lines[:a] + ([new] if new else []) + lines[b:])

    def line(self, name: str, head: str, new: str = "") -> None:
        a = self._at(name, head)
        lines = self.s.split("\n")
        self.s = "\n".join(lines[:a] + ([new] if new else []) + lines[a + 1:])

    def fn(self, name: str, head: str, new: str = "") -> None:
        """Заменить функцию: от строки-заголовка до закрывающей скобки с тем же отступом."""
        a = self._at(name, head)
        lines = self.s.split("\n")
        pad = head[:len(head) - len(head.lstrip())]
        end = a if balanced(lines[a]) else next((i for i in range(a + 1, len(lines))
                    if re.match(re.escape(pad) + r"[})\]]+;?\s*(\(\);?)?$", lines[i])), -1)
        if end < a:
            raise BuildError(f"«{name}»: не найден конец функции")
        self.s = "\n".join(lines[:a] + ([new] if new else []) + lines[end + 1:])


def balanced(line: str) -> bool:
    """Функция уместилась в одну строку."""
    return line.count("{") == line.count("}") and line.count("(") == line.count(")") and "{" in line


def strip_calls(src: str, name: str) -> str:
    """Убрать вызовы name(…); целиком — примеры макета. Скобки считаем с учётом строк."""
    out, i = [], 0
    pat = re.compile(r"(?m)^[ \t]*" + re.escape(name) + r"\(")
    while True:
        m = pat.search(src, i)
        if not m:
            out.append(src[i:])
            return "".join(out)
        out.append(src[i:m.start()])
        j, depth, quote = m.end(), 1, ""
        while depth:
            if j >= len(src):
                raise BuildError(f"вызов {name}(…) не закрыт")
            c = src[j]
            if quote:
                if c == "\\":
                    j += 1
                elif c == quote:
                    quote = ""
            elif c in "'\"`":
                quote = c
            elif c in "([{":
                depth += 1
            elif c in ")]}":
                depth -= 1
            j += 1
        while j < len(src) and src[j] in "; \t":
            j += 1
        if j < len(src) and src[j] == "\n":
            j += 1
        i = j


def parts() -> dict:
    """Части связки: «//==[имя]» до следующей такой строки."""
    out: dict = {"": []}
    name = ""
    for line in _read(SRC / "adapter.js").split("\n"):
        m = re.match(r"//==\[([\w-]+)\]", line)
        if m:
            name = m.group(1)
            if name in out:
                raise BuildError(f"часть «{name}» в adapter.js названа дважды")
            out[name] = []
        else:
            out[name].append(line)
    return {k: "\n".join(v).strip("\n") for k, v in out.items()}


# ── замены ───────────────────────────────────────────────────────────────────
def patch_core(t: Text, a: dict) -> None:
    t.swap("сегодня — от сервера", "const TODAY='2026-12-31', api={},", "let TODAY='';const api={},")
    t.swap("примеры макета — не нужны", "pages={},examples=[],copy=", "pages={},copy=")
    t.span("выдуманные записи", "function seed(){", "const person=id=>")
    t.swap("тест-водитель — не команда", "active=()=>S.people.filter(x=>!x.left)", "active=()=>S.people.filter(x=>!x.left&&!x.test)")
    t.swap("на район ставят тех, кто в реестре", "drivers=a=>active().filter(x=>x.role==='Водитель'&&(!a||x.area===a))",
           "drivers=a=>active().filter(x=>x.role==='Водитель'&&x.roster&&(!a||x.area===a))")
    t.fn("смена человека — от сервера", "function shift(p){", a["shift"])
    t.fn("район открыт или нет — от сервера", "function areaShift(a){", a["area-shift"])
    t.swap("открытых — без закрытых", "const opened=()=>S.areas.filter(a=>areaShift(a).good).length;", "const opened=()=>S.areas.filter(a=>areaShift(a).good&&!a.closed).length;")
    t.swap("корень — тот, что дал STAR", "const root=document.querySelector('#ambar-hub'),q=", "const q=")
    t.fn("нижняя панель — у STAR", "function navigation(){")
    t.fn("вкладки — у STAR", "function selectTab(name){", a["tabs"])
    t.fn("переход в другие разделы STAR", "function external(name,label,fn){", a["external"])
    t.swap("рисуем без панели макета", "q('#hb-info').replaceChildren();flashes.replaceChildren()", "flashes.replaceChildren()")
    t.swap("окно открылось — отклик", "function modal(markup){", "function modal(markup){H.feel('open');")
    t.swap("рисуем без панели макета (2)", " $('nav').innerHTML=navigation();bind();", " bind();")
    t.swap("не загрузилось — спросить ещё раз", "()=>{cur().p.fail=false;S.offline=false;render()}", "()=>reload(true)")
    t.swap("сообщение — над кнопкой окна, а не на ней",
           "if(!modalStack.length)view.insertBefore(flashes,foot);else phone.insertBefore(flashes,$('nav'));",
           "const act0=modalStack.at(-1)?.querySelector('.hb-sheetFoot');"
           "if(!modalStack.length)view.insertBefore(flashes,foot);else if(act0)act0.before(flashes);else phone.insertBefore(flashes,$('nav'));")
    t.swap("меню — по высоте экрана", "m.style.top=Math.max(110,y+m.offsetHeight<850?y:",
           "m.style.top=Math.max(topEdge(),y+m.offsetHeight<phone.clientHeight-16?y:")
    t.span("нет такого места в STAR", "function example(group,state,route", "const btn=(h,fn")
    t.swap("страница рисуется, когда есть из чего", "el.innerHTML=pages[r.route](r.p);", "el.innerHTML=draw(r);")
    t.swap("снимки — с входом владельца", "function bind(el=phone){\n", "function bind(el=phone){\n loadShots(el);\n")
    t.swap("«назад» с первой страницы — туда, откуда открыли", "else if(tab!=='home')selectTab('home')}",
           "else if(tab!=='home')H.back(tab)}")
    t.swap("закрыли окно — показать свежее", "openMotion(modalStack.at(-1))}else views.inert=false}",
           "openMotion(modalStack.at(-1))}else{views.inert=false;setTimeout(settled,200);if(e&&e===alone){alone=null;back()}}}")


def patch_motion(t: Text, a: dict) -> None:
    t.swap("свежие данные — без движения", "function viewMotion(el,old,dir){\n", "function viewMotion(el,old,dir){\n if(dir==='quiet'){old?.remove();return}\n")


def patch_history(t: Text, a: dict) -> None:
    t.swap("ссылка — из ответа сервера", "pages.done=({h,pairs})", "pages.done=({h,pairs,invite})")
    t.swap("ссылка — из ответа сервера (2)", "(h.inviteStaff?api.staffInvite(h.inviteStaff):'')", "(invite?api.staffInvite(invite):'')")
    t.span("журнал — от сервера", "function seedHistory(){", "function linked(kind,id)")
    t.span("запись и возврат — на сервере", "function undo(h,quiet=false){", "pages.done=", a["commit"])
    t.swap("время записи — настоящее", "<p class=\"hb-sub\">31 декабря · 19:00</p>",
           "<p class=\"hb-sub\">${date(h.day)} · ${h.time}</p>")
    t.swap("вернуть можно не всё", "{foot:pair(btn('Вернуть',()=>undo(h),'second'),btn('Готово',back))}",
           "{foot:canUndo(h)?pair(btn('Вернуть',()=>undo(h),'second'),btn('Готово',back)):btn('Готово',back)}")
    t.swap("имя целым словом", "label=label.replaceAll(x.name,'Сотрудник')", "label=hideName(label,x.name)")
    # Те, кто у нас работает, зовутся «Команда» — ни «сотрудник», ни «работник», ни «персонал» (владелец, 1 янв 2027).
    t.swap("команда: добавить", "'Добавить человека',()=>addPerson())});", "'Добавить в команду',()=>addPerson())});")
    t.swap("команда: добавить — окно", "sheet('Добавить человека',content,", "sheet('Добавить в команду',content,")
    t.swap("команда: никого", "empty('Нет сотрудников','key')", "empty('В команде никого нет','key')")
    t.swap("команда: страница без человека", "page('Человек',empty('ничего не нашлось','user'))", "page('Команда',empty('ничего не нашлось','user'))")
    t.swap("уехавший в журнале: кто записал", "esc(person(h.by)?.left?'Сотрудник':h.by)", "esc(person(h.by)?.left?'Уехавший':h.by)")
    t.swap("уехавший: имя не пишем", "return x?.left?'Сотрудник':x?.name||''", "return x?.left?'Уехавший':x?.name||''")
    t.swap("ключ записи", " const [route,id]=k.split(':');\n if(route==='area')", " const [route,id]=keyOf(k);\n if(route==='area')")
    t.swap("ключ записи (2)", " const [kind,id]=h.keys[0].split(':');", " const [kind,id]=keyOf(h.keys[0]||'');")
    t.fn("месяцы — настоящие", "function monthSwitch(p){", a["months"])
    t.swap("журнал месяца — с сервера", "m=p.month??11,rows=S.history.filter(h=>(!p.key||h.keys.includes(p.key))&&(filter==='Все'||filter===h.group)&&m===11);",
           "all=histMonth(p),rows=(all||[]).filter(h=>(!p.key||h.keys.includes(p.key))&&(filter==='Все'||filter===h.group));")
    t.swap("ключ записи (3)", "const [k,id]=(p.key||'').split(':'),s=linked(k,id);", "const [k,id]=keyOf(p.key||''),s=linked(k,id);")
    t.swap("журнал ещё грузится", "}).join(''):empty('изменений нет','history')),{sub:esc(sub)})",
           "}).join(''):all?empty('изменений нет','history'):p.miss?failed():bones(5)),{sub:esc(sub)})")


def patch_due(t: Text, a: dict) -> None:
    t.swap("срок — на сервер", "   commit({title:key,text:key+', '+name+' · '+vals(info)+' → '+vals(data),keys:[kind+':'+obj.id],group:'Сроки'},()=>{(obj.terms??={})[key]=data})",
           "   write('due.set',{key:kind+':'+obj.id+':'+key,...data})")
    t.span("слова правки — у сервера", "   const vals=t=>[date(t.date)", "   if(JSON.stringify(data)")
    t.line("пример «сроков нет»", "function settle(){")


def patch_assets(t: Text, a: dict) -> None:
    t.swap("у вещи на карточке — значок её группы", "icon(isItem?'key':'phone')", "isItem?itemGroupIcon(x.group):icon('phone')")
    t.line("пример первого дня", "const firstPhones=()=>")
    t.span("держателя меняет сервер", "function clearHolder(x,id){", "function validNumber(v,id)")
    t.line("вещь заводит сервер", " const y=x||{id:kind+ ++uid,")
    t.line("вещь или аппарат — на сервер", " commit({title:isItem?'Вещь добавлена':'Аппарат добавлен'",
           " write(kind+(fresh?'.add':'.edit'),fresh?attrs:{id:x.id,...attrs},fresh?{push:true,pairs:true}:{})")
    t.swap("у аппарата без номера записывается и одна модель", "if(!isItem&&(!validNumber(v,x?.id)))",
           "if(!isItem&&(v||fresh||x.number)&&!validNumber(v,x?.id))")
    t.swap("номер аппарата не годится — чем", "b.focus();if(v)flash('Проверьте номер');return}", "b.focus();numberSays(v);return}")
    t.swap("номер линии не годится — чем", "if(!validNumber(v,l.id)){input.setAttribute('aria-invalid','true');input.focus();return}",
           "if(!validNumber(v,l.id)){input.setAttribute('aria-invalid','true');input.focus();numberSays(v);return}")
    t.span("убрать из списка — на сервер", " commit({title:'Запись убрана'", " },'danger')))",
           " write(isItemOf(x)+'.remove',{id:x.id},{pop:1})")
    t.line("забрать вещь — на сервер", " const perform=()=>commit({title:'Забрали'",
           " const perform=()=>write('item.take',{id:x.id,from:id});")
    t.line("выдать вещь: проверит сервер", " if(!x.holders&&(x.status!=='свободен'")
    t.line("выдать вещь — на сервер", " commit({title:x.holders?'Вещь выдана':'Телефон выдан'",
           " write('item.give',{id:x.id,to:id},{pairs:true})")
    t.swap("районы — по названию", "S.areas.map(a=>row('•••••••••',esc(person(a.op)?.left?'не назначен':a.op),()=>transfer(x,a.id)",
           "S.areas.map(a=>row(esc(a.name),esc(opName(a)),()=>transfer(x,a.id)")
    t.swap("офис — домом, не плитками", "()=>transfer(x,'Офис'),'',icon('home')", "()=>transfer(x,'Офис'),'',icon('house')")
    t.line("состояние аппарата — на сервер", " commit({title:'Состояние изменено'",
           " write('phone.status',{id:x.id,status:v,note})")
    t.swap("номер приходит с пробелами — группы те же", "/^(\\+971)([0-9]{2})([0-9]{3})([0-9]{4})$/", "/^(\\+971) ?([0-9]{2}) ?([0-9]{3}) ?([0-9]{4})$/")
    t.line("номер линии — на сервер", " commit({title:'Номер изменён'", " write('line.set',{id:l.id,number:v})")
    t.swap("позвонить на линию", "()=>external('Звонок · '+l.number),icon('call',16)", "()=>H.dial(l.number),icon('call',16)")
    t.swap("Sim — в «Финансах»", "()=>external('Sim')", "()=>H.open('sim')")


def patch_handset(t: Text, a: dict) -> None:
    t.swap("оператор района", "function pNameFor(x){return person(x.op)?.left?'не назначен':x.op}", "function pNameFor(x){return opName(x)}")


def patch_inspect(t: Text, a: dict) -> None:
    t.swap("снимки — с сервера", "<img src=\"'+esc(src)+'\"", "<img '+shot(src)+'", 2)
    t.span("осмотр — на сервер", "   const bad=pick==='issue',areas=bad?[...marks]:[],same=!!baseline&&!bad;", " choose(preferred)",
           a["phone-submit"])
    t.fn("выдача — всегда с осмотром", "function assignPhone(t,id,review){", a["assign-phone"])


def patch_home(t: Text, a: dict) -> None:
    t.fn("шапка — у STAR", "function starHeader(){")
    t.swap("водителей — столько же, сколько в «Команде»", "caption:'Водители',value:drivers().length", "caption:'Водители',value:active().filter(x=>x.role==='Водитель').length")
    t.swap("шапка — у STAR (2)", " const header=starHeader();", " const header='<div class=\"hb-under\"></div>';")
    t.swap("локатор: сколько в сети", "()=>external('Локатор'))+'>'+locatorArt()+'<span class=\"hb-loc-title hb-skeleton\">Локатор'+chev()+'</span><span class=\"hb-loc-stat hb-skeleton\">'+num(8)+'<span>в сети</span></span></button>'",
           "()=>H.open('where'))+'>'+locatorArt()+'<span class=\"hb-loc-title hb-skeleton\">Локатор'+chev()+'</span>'+'<span class=\"hb-loc-stat hb-skeleton'+(live==null?' hb-loc-wait':'')+'\">'+num(live??0)+'<span>в сети</span></span></button>'")
    t.swap("смены: сколько закрыто", "hb-skeleton\">Открыто '+num(opened())+' из '", "hb-skeleton\">'+(shut()?'Закрыто '+num(shut()):'Открыто '+num(opened()))+' из '")
    t.swap("время — цифрами, слово — словом", "good?'hb-good hb-when':'hb-bad'", "good?'hb-good'+(String(status).includes(':')?' hb-when':''):'hb-bad'")
    t.swap("номер длиннее восьми знаков на узком экране не встаёт — тогда число", "repairs[0].plate?.length<10?", "repairs[0].plate?.length<9?")
    t.swap("подпись «Машин» — строкой, как была", "+icon(symbol,17)+'<span>'+esc(caption)+'</span><b>'+esc(value)+'</b></span>';",
           "+(caption?icon(symbol,17)+'<span>'+esc(caption)+'</span><b>'+esc(value)+'</b>':esc(issue))+'</span>';")
    t.line("похожие буквы — одна буква", "function normalize(s){return", """// Похожие буквы русского и латинского письма ищутся одинаково: «А 123» и «A 123».
function normalize(s){return String(s||'').toLowerCase().replaceAll('ё','е').replace(/[^\\p{L}\\d]/gu,'').replace(/[авекмнорстух]/g,ch=>'abekmhopctyx'['авекмнорстух'.indexOf(ch)])}""")
    t.fn("поиск не перерисовывает поле", "pages.search=p=>{", a["search"])
    t.fn("CHECK рисует STAR", "pages.check=()=>{")
    t.line("примеры поиска", "for(const [state,v] of [['Пустой запрос'")


def patch_people(t: Text, a: dict) -> None:
    t.swap("водитель — тот, кто в реестре", "const driver = x=>x.role==='Водитель',", "const driver = x=>x.role==='Водитель'&&(x.roster||!!x.left||x.test),")
    t.swap("тест-водитель — своя карточка", "return x.left?leftScreen(x,p):profile(x,p);", "return x.left?leftScreen(x,p):x.test?testScreen(x,p):profile(x,p);")
    t.swap("офис — тоже команда", "['Ученик','Ученики']];", "['Ученик','Ученики'],['Офис','Офис']];")
    t.swap("офис — тоже команда (2)", "'Водитель':'steer','Ученик':'study'};", "'Водитель':'steer','Ученик':'study','Офис':'user'};\n"
           "  // Смен и заказов нет: офис и водитель, вписанный в ведомость руками, — пока ему не выдали ссылку.\n"
           "  const outside=x=>x.role==='Офис'||x.role==='Водитель'&&!driver(x);")
    t.swap("смена — у кого она есть", "if(lead(x)||manager(x))return '';", "if(lead(x)||manager(x)||outside(x))return '';")
    t.swap("не назначен — и без ключа", "const pName = id=>person(id)?.left?'не назначен':person(id)?.name||id;",
           "const pName = id=>!id||person(id)?.left?'не назначен':person(id)?.name||id;")
    t.swap("район — по названию", "'<div class=\"hb-main\"><span class=\"hb-name\">•••••••••</span>'+minor(members)",
           "'<div class=\"hb-main\"><span class=\"hb-name\">'+esc(a.name)+'</span>'+minor(members)")
    t.swap("архив — в «Зарплатах»", "on(()=>external('Архив уехавших'))", "on(()=>H.open('archive'))")
    t.swap("ведомость — в «Зарплатах»", "()=>go('payroll')", "()=>H.open('payroll')")
    t.swap("район — по названию (2)", "zones().map(z=>[z,z+' · •••••••••'])", "zones().map(z=>[z,z+' · '+area(z).name])")
    t.span("человека заводит сервер", "      const id='new-'+Date.now()", "      if(changes.some(({old})=>old&&", a["add-save"], was="3d45770301d1")
    t.span("доступ — на сервере", "  // Одна привязка для списка, профиля и результата назначения.", "  pages.access=p=>{", a["access"], was="a89ca34e0287")
    t.swap("у кого есть вход", "const all=active().filter(x=>appPath(x));", "const team=active(),all=team.filter(x=>!noApp(x));")
    t.swap("без приложения — тоже в списке", "group('Вход открыт','key',all.filter(x=>!x.blocked&&isBound(x)));",
           "group('Вход открыт','key',all.filter(x=>!x.blocked&&isBound(x)))+group('Без приложения','user',team.filter(noApp))+group(TESTS,'steer',testers());")
    t.swap("счёт — вся команда", "{sub:'Команда · '+all.length}", "{sub:'Команда · '+team.length}")
    t.span("ссылка после добавления", "  api.staffInvite=(id)=>{", "  function promote(x){", a["staff-invite"])
    t.fn("водителем делает сервер", "  function promote(x){", a["promote"])
    t.span("уехавший: что осталось", "    const assets=[...(c?", "    const detail=assets.map(",
           "    const assets=[...(c?[['car',c.id,c.plate,c.model]]:[]),...(t?[['phone',t.id,t.model||'модель не записана',t.number]]:[]),\n"
           "      ...things.map(it=>['item',it.id,it.name,when(it.joined?.[x.id]||it.since)])];\n"
           "    const release=([type,id])=>type==='phone'?takeBackPhone(t):type==='car'?api.takeCar(c):write('item.take',{id,from:x.id});")
    t.swap("уехавший: что осталось (2)", "row(esc(a[3]),esc(a[4]),null,secondary('Забрать',()=>release(a)),icon(a[1]==='item'?'box':a[1]))",
           "row(esc(a[2]),esc(a[3]),null,secondary('Забрать',()=>release(a)),icon(a[0]==='item'?'box':a[0]))")
    t.swap("уехавший: заголовок", "'<div class=\"hb-pp-left\">'+card(label,", "'<div class=\"hb-pp-left\">'+card('Осталось',")
    t.swap("оклад — в «Зарплатах»", "()=>go('salary',{id:x.id})", "()=>H.salary(x.id)", 2)
    t.swap("отъезд — в «Зарплатах»", "go('salary',{id:x.id,depart:true})", "H.salary(x.id,{depart:true})")
    t.swap("район — по названию (3)", "row('•••••••••',a.base!==x.id?", "row(esc(a.name),a.base&&a.base!==x.id?")
    t.span("итог человека — из отчёта", "    const month=x.id==='Глеб'", "    return job+result+histCard('person',x.id);", a["person-result"])
    t.swap("звонок и чат — в «Связи»", "const call=(k,label,route)=>'<button aria-label=\"'+label+'\" '+on(()=>external(route))+'>'+icon(k,19)+'</button>';",
           "const call=(k,label,fn)=>'<button aria-label=\"'+label+'\" '+on(()=>fn(x))+'>'+icon(k,19)+'</button>';")
    t.swap("звонок и чат — в «Связи» (2)", "const connect='<div class=\"hb-pp-contact\">'+call('call','Позвонить','Звонок')+call('chat','Написать','Чат')+'</div>';",
           "const connect=H.reach(x)?'<div class=\"hb-pp-contact\">'+call('call','Позвонить',H.call)+call('chat','Написать',H.chat)+'</div>':'';")
    t.span("район меняет сервер", "      if(!p){", "      stage(p,'person:'+x.id,x.area,next);", "      if(!p)return write('person.area',{id:x.id,area:next});")
    t.swap("район — по названию (4)", "choice('•••••••••',x.base===id?", "choice(esc(area(id).name),x.base===id?")
    t.fn("расстановку пишет сервер", "  function saveRoster(p){", a["roster-save"])
    t.swap("кто не открыл — от сервера", "!x.home&&!x.time&&!x.unmarked&&!S.morning?'смену не открыл':''", "x.duty==='late'?'смену не открыл':''")
    t.line("без района", "    const test=card('Тест-район'", a["roster-extra"])
    t.span("окна примеров", "    if(p.dialog){", "    return page('Кто на каком районе'")
    t.swap("сегодня — от сервера (2)", "'Черновик · '+dirty:'31 декабря'", "'Черновик · '+dirty:date(TODAY)")
    t.span("смены: день", "  const yday='2026-12-30';", "  function stepDay(p,offset){", a["shift-day"], was="63f304136a26")
    t.span("смены: выбор", "  function dayBar(p){", "  // Деления относятся к циферблату", a["shift-pages"], was="0946fe65cb45")
    t.span("смены: районы и водители", "  function shiftDriver(x,a,past){", "  example('Кто на каком районе','Сегодня'", a["shift-driver"], was="7814c7fa25b4")
    t.line("примеры карточек", "  for(const [name,label] of [['Глеб','на смене']")
    t.line("пример старшего", "  const managerExample=()=>")


def patch_exam(t: Text, a: dict) -> None:
    t.fn("прежний пробег — от сервера", "function examMinKm(c){", "const examMinKm=c=>c.lowKm||0;")
    t.swap("осмотр без оценки", " if(r.same)return 'Без изменений';\n", " if(!r.looked)return 'Без осмотра';\n if(r.same)return 'Без изменений';\n")
    t.fn("слова осмотра — у сервера", "function examSummary(c,r){")
    t.fn("осмотр пишет сервер", "function saveCarExam(c,r){")
    t.fn("осмотр машины", "function carInspection(plans,op,apply){", a["car-inspection"])
    t.line("пример осмотра", "/* Схематические примеры только в переключателе состояний.")
    t.fn("пример осмотра (2)", "function demoInspection(closed){")
    t.swap("осмотр без оценки (2)", "    const state=esc(returnedSame?carExamLabel(r):marked?zones.join(' · '):'Без повреждений');",
           "    const state=esc(returnedSame||!r.looked?carExamLabel(r):marked?zones.join(' · '):'Без повреждений');")
    t.swap("осмотр без оценки (3)", "icon(returnedSame||!marked?'check':'inspect',17)", "icon(!r.looked?'gauge':returnedSame||!marked?'check':'inspect',17)")
    t.swap("снимки сравнения — с сервера", "{e.src=odometer?[a,b][i].dial:albums[i][indices[i]]}", "{showShot(e,odometer?[a,b][i].dial:albums[i][indices[i]])}")


def patch_cars(t: Text, a: dict) -> None:
    t.line("номер машины даёт сервер", "  let nextCarId=12;")
    t.swap("машину — тому, кто в реестре", "const freeDrivers=()=>active().filter(x=>x.role==='Водитель');", "const freeDrivers=()=>drivers();")
    t.line("машину пишет сервер", "  const carEvent=(data,fn)=>")
    t.line("машину заводит сервер", "  api.buildCar=obj=>")
    t.swap("сколько машин со снимком", "const withPhotos=(cars,month=12)=>cars.filter(c=>snapshots(c,month).some(r=>!r.exam||r.exam.dial)).length;",
           "const withPhotos=(cars,month)=>cars.filter(c=>snapshots(c,month).some(r=>r.photo||r.exam?.dial)).length;")
    t.swap("пробег ещё грузится", "    const mileage=overviewLink('Пробег','gauge','mileage',withPhotos(cars),'из '+f.all,'Ждём пробег · '+f.waiting,false);",
           "    const log=kmAll(),mileage=overviewLink('Пробег','gauge','mileage',log.miss?'—':withPhotos(cars),'из '+f.all,'Ждём пробег · '+f.waiting,false)\n"
           "      .replace('hb-overview-link',log.value||log.miss?'hb-overview-link':'hb-overview-link hb-loading');")
    t.swap("счёт договоров", "'Договоры</span><span>'+num(f.leased)", "'Договоры</span><span>'+num(f.contracts)")
    t.line("поиск — общий", "  const searchKey=s=>normalize(s)", "  const searchKey=normalize;")
    t.swap("свои и в аренде", "p.rent?api.leaseFor(c.id)?.rent===p.rent:i===1?api.owned(c):i===2?!api.owned(c):true",
           "p.rent?c.rent===p.rent:i===1?c.own==='own':i===2?c.own==='rent':i===3?!c.own:true")
    t.swap("чьи — не указано: пока такие есть", "owner('В аренде',f.leased,2)+'</div></section>'",
           "owner('В аренде',f.leased,2)+(f.blank?owner('Не указано',f.blank,3):'')+'</div></section>'")
    t.swap("чьи — не указано: в списке", "const owners=['Все машины','Свои','В аренде'];",
           "const owners=['Все машины','Свои','В аренде'].concat(owner===3||fleetList.some(c=>!c.own)?'Не указано':[]);")
    t.span("машина в списке: чья и до какого", "      const timing=a&&(a.next", "      return '<button class=\"hb-crow hb-card hb-gauto\"",
           "      const property='<span class=\"hb-gowner\">'+icon(c.own==='rent'?'doc':'car',15)+'<span>'+esc(c.own==='rent'?api.rentName(c):c.own==='own'?'Своя машина':'Чья — не указано')+'</span></span>';\n"
           "      const dateSide=a?'<span class=\"hb-gdate\">'+icon(a.end<TODAY?'alert':'calendar',15)+api.leaseDate(c)+'</span>':\n"
           "        '<span class=\"hb-gdate\">'+icon('gauge',15)+(c.km==null?'показаний нет':num(c.km,'км'))+'</span>';", was="485671e880e5")
    t.line("поиск не пересоздаёт поле", "    const update=e=>redraw({query:e.target.value}", """    const update=e=>{
      p.query=e.target.value;
      const fresh=document.createElement('div');fresh.innerHTML=pages.garage(p);
      const box=$('.hb-view .hb-scroll'),count='.hb-gquery .hb-num';
      box.innerHTML=fresh.querySelector('.hb-scroll').innerHTML;bind(box);
      $('.hb-view '+count).replaceWith(fresh.querySelector(count))
    };""")
    t.swap("без цвета", "const invalid=!value[key]||key==='plate'&&", "const invalid=!value[key]&&!(key==='color'&&c&&!c.color)||key==='plate'&&")
    # пока форма открыта, состояние обновляется: записи в нём — уже другие объекты, а id прежний
    t.swap("та же машина — по id", "fleet().some(x=>x!==c&&x.plate", "fleet().some(x=>x.id!==c?.id&&x.plate")
    t.swap("тот же рентакар — по id", "S.rents.some(r=>r!==orig&&r.name", "S.rents.some(r=>r.id!==orig?.id&&r.name")
    t.span("машины пишет сервер", "  function newCar(leased=false,rent=''){", "  api.takeCar=takeCar;", a["car-new"], was="858db74a5cbe")
    t.fn("обмен машин", "  function busy(c,id){", a["car-busy"])
    t.swap("бензин — из «Финансов»", "const repairs=repairInfo([c]),fuel=[230,null,150,null,null,140,95,90,null,130][Number(c.id.slice(1))];",
           "const repairs=repairInfo([c]),fuel=kmAll().value?.fuel?.[c.id];")
    t.swap("месяц — настоящий", "'Пробег</h2><span>Декабрь 2026</span>'", "'Пробег</h2><span>'+monthName(thisMonth())+'</span>'")
    t.swap("бензин — из «Финансов» (2)", "row('Бензин','Декабрь 2026',()=>external('Бензин')", "row('Бензин',monthName(thisMonth()),()=>H.open('fuel',{car:c.id})")
    t.span("показания — с сервера", "  // Независимые от текущего назначения снимки.", "  function tripHeading(", a["car-readings"], was="50bebdad341d")
    t.span("показания — с сервера (2)", "  function waitingRow(c){", "  pages.mileage=p=>{", a["car-waiting"], was="d6de3e1c9b2f")
    t.swap("месяц — настоящий (2)", "const month=p.month||12,now=month===12;", "const month=p.month||thisMonth(),now=month===thisMonth(),log=kmAll(month);")
    t.swap("пробег ещё грузится (2)", "['Сняли',recorded,'','camera']", "['Сняли',log.value?recorded:'—','','camera']")
    t.swap("пробег ещё грузится (3)", "(blocks||'<div class=\"hb-km-empty\">'+empty('показаний нет','gauge')+'</div>')",
           "(blocks||(log.value?'<div class=\"hb-km-empty\">'+empty('показаний нет','gauge')+'</div>':log.miss?failed():bones(4)))")
    t.swap("вернуться к той же записи", "cur().p.pastJob={entry:r,offset:", "cur().p.pastJob={id:r.id,offset:")
    t.swap("вернуться к той же записи (2)", "const {entry,offset}=p.pastJob;delete p.pastJob;", "const {id,offset}=p.pastJob,entry=ended.find(r=>r.id===id);delete p.pastJob;")
    t.swap("вернуться к той же записи (3)", "if(ended.includes(entry))after(", "if(entry)after(")
    t.span("меньше прежнего — подсказка, а не запрет", "      const v=p.km.trim(),n=Number(v),invalid=", "    };",
           "      const v=kmClean(p.km),n=Number(v),bad=!!v&&!/^\\d{1,7}$/.test(v),less=!bad&&!!v&&n<low&&v.length>=String(low).length;\n"
           "      e.target.setAttribute('aria-invalid',String(bad));\n"
           "      const mark=$('.hb-shop-delta');\n"
           "      mark.classList.toggle('hb-bad',bad||less);\n"
           "      mark.textContent=bad?'До 7 цифр':less?'Меньше прошлого · '+kmText(low):out&&v&&r.km!=null&&n>=r.km?'+'+kmText(n-r.km):'';")
    t.span("ремонт пишет сервер", "    const save=()=>{", "    return page(title,pane(data+", a["repair-save"], was="eae503295a41")
    t.fn("пример ремонта", "  function closeServiceDemo(){")


def patch_rent(t: Text, a: dict) -> None:
    t.span("аренда — платёж у рентакара", "  // Источник «В аренде» — открытый договор.", "/* Зарплаты. В автономном файле", a["rent"].split("\n", 1)[1], was="9c369a9ab916")
    t.span("зарплаты — свои страницы STAR", "/* Зарплаты. В автономном файле", "/* Обзор и «По районам».", was="20b23c14c4a5")


def patch_finance(t: Text, a: dict) -> None:
    t.span("«По районам» — отчёт с сервера", "/* Обзор и «По районам».", "let tabStacks={},scale=1", a["finance"], was="bfbaad304c65")
    a_at = t._at("старт — у STAR", "let tabStacks={},scale=1")
    t.s = "\n".join(t.s.split("\n")[:a_at] + ["let tabStacks={};"])


# Блоки, которые заменены целиком, вырезаем первыми: дальше места ищутся в том, что осталось.
PATCHES = [patch_core, patch_rent, patch_finance, patch_motion, patch_history, patch_due, patch_assets, patch_handset,
           patch_inspect, patch_home, patch_people, patch_exam, patch_cars]

SHELL = ('<div class="hb-phone"><div class="hb-views"></div><div class="hb-dialogs"></div>'
         '<div class="hb-flashes" aria-live="polite"></div><nav hidden></nav></div>')

HEAD = "/* «Районы» AMBAR STAR. Собран tools/build_hub_ui.py из hub_ui/ — руками не править. */\n"
DEMO = ("areaNames", "2026-12-31", "example(", "commit(", "Декабрь 2026", "nextCarId", "'Владелец'", "ambar.invalid", "•••", "seed(", "Глеб", "Савва", "Кирилл", "Матвей", "Олеся", "Жанна",
        "Мирон", "Виктор", "'19:00'", "settle(", "Демо", "макет")


def build(strict: bool = True) -> tuple:
    check_manifest()
    html, a = _read(PKG), parts()
    m = re.search(r"<style>\n(.*)</style>", html, re.S)
    j = re.search(r"<script>\n\(\(\)=>\{'use strict'\n(.*)\n\}\)\(\);?\s*</script>", html, re.S)
    if not m or not j:
        raise BuildError("в пакете не нашлись стили или код страницы")
    t = Text(j.group(1))
    for f in PATCHES:
        f(t, a)
    code = strip_calls(t.s, "example")
    body = a["top"] + "\n" + code + "\n" + a["bottom"]
    if strict:
        for left in DEMO:
            if left in body:
                raise BuildError(f"в сборке остался демо-код пакета: {left} · {body[max(0, body.index(left) - 60):body.index(left) + 60]!r}")
    js = (HEAD + "(function(){'use strict';\nconst SHELL='" + SHELL + "';\nlet made=null;\n"
          "window.AmbarHub={mount:function(root,H){\nif(made)return made;\nroot.innerHTML=SHELL;\n" + body +
          "\nreturn made=API;\n}};\n})();\n")
    return js, HEAD + patch_css(m.group(1)) + "\n" + _read(SRC / "host.css")


def patch_css(s: str) -> str:
    """Стили пакета без сцены макета. Числа, привязанные к рамке 440×956 (верх 110,
    полоса вкладок 102), становятся настоящими: --top и --nav."""
    t = Text(s)
    t.swap("полоса вкладок и верх — настоящие", "--nav:102px; ", "--nav:calc(68px + var(--safe-bottom,0px));--top:calc(var(--safe-top,0px) + 4px);")
    t.line("сцена макета", "#ambar-hub{position:fixed;inset:0;display:flex;", "#ambar-hub{color-scheme:dark;-webkit-font-smoothing:antialiased}")
    t.span("переключатель примеров", "#ambar-hub .hb-controls{display:flex;flex-direction:column;", "#ambar-hub .hb-phone{")
    t.line("рамка телефона", "#ambar-hub .hb-phone{width:440px;",
           "#ambar-hub .hb-phone{position:absolute;inset:0;isolation:isolate;overflow:hidden;container-type:inline-size;overflow-wrap:anywhere;--pad:16px}")
    t.swap("верх страниц", ".hb-views{position:absolute;inset:110px 0 calc(", ".hb-views{position:absolute;inset:0 0 calc(")
    t.span("нижняя панель макета", "#ambar-hub nav{position:absolute;", "#ambar-hub .hb-loading *{")
    t.span("сцена макета на узком окне", "@media(max-width:780px){", "@media(prefers-reduced-motion:reduce){#ambar-hub *,")
    t.span("шапка макета и фон под ней", "/* One surface, including the reserved top and bottom insets. */", "/* The four rows share the space between the masthead and tab bar. */")
    room = "100% - var(--nav) - var(--kb) - var(--top)"
    t.swap("высота окна", "max-height:calc(744px - var(--kb))", f"max-height:calc({room})")
    t.swap("высота окна (2)", "max-height:calc(737px - var(--kb))", f"max-height:calc({room} - 7px)")
    t.swap("высота окна (3)", "max-height:calc(740px - var(--kb))", f"max-height:calc({room} - 4px)")
    t.swap("высота меню", "overflow:auto;max-height:580px", f"overflow:auto;max-height:min(580px,calc({room} - 40px))")
    t.swap("вопрос — посередине", "top:calc(482px - var(--kb)/2)", "top:calc((100% - var(--nav) - var(--kb) + var(--top))/2)")
    t.swap("сообщение внизу", "bottom:calc(114px + var(--kb))", "bottom:calc(var(--nav) + 12px + var(--kb))")
    t.swap("окно выбора машины", "clip-path:inset(110px 0 calc(", "clip-path:inset(var(--top) 0 calc(")
    # Клавиатуру меряет vendor/ambar-kb.js и кладёт на <html>; её нет — ноль.
    return t.s.replace("var(--kb)", "var(--kb,0px)")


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
            (SRC / "pkg.sha256").write_text(manifest(), encoding="utf-8")
            print("hub_ui/pkg.sha256 записан")
            return 0
        js, css = build("--loose" not in argv)
        node_check(js)
        if "--check" in argv:
            ok = OUT_JS.is_file() and OUT_CSS.is_file() and _read(OUT_JS) == js and _read(OUT_CSS) == css
            print("vendor/ambar-hub.* " + ("совпадает со сборкой" if ok else "НЕ совпадает со сборкой"))
            return 0 if ok else 1
        OUT_JS.write_text(js, encoding="utf-8")
        OUT_CSS.write_text(css, encoding="utf-8")
        print(f"собрано: {OUT_JS.relative_to(ROOT)} {len(js) // 1024} КБ, {OUT_CSS.relative_to(ROOT)} {len(css) // 1024} КБ")
        return 0
    except BuildError as e:
        print("СБОРКА НЕ УДАЛАСЬ:", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
