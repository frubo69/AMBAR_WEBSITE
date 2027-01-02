// ── файлы рядами ──
// Один вид у файла везде, где он стоит в списке: в карточке человека и в карточке группы — и такой же рисует приложение на
// странице «Файл» у скрепки (ios/STAR/Attach/Papers.swift). Значок с видом файла, имя, под ним вес и дата; размеры — телеграма.
const PAPER_TONES={pdf:'red',ppt:'red',pptx:'red',key:'red',xls:'green',xlsx:'green',csv:'green',numbers:'green',zip:'amber',rar:'amber','7z':'amber',gz:'amber'}
const PAPER_FONT='ui-rounded,"SF Pro Rounded",-apple-system,BlinkMacSystemFont,system-ui,sans-serif'
const paperSizes=new Map()
const paperKind=name=>/\.([\p{L}\p{N}]{1,5})$/u.exec(String(name||''))?.[1].toLowerCase()||''
// Вид файла — крупно, а длинный — мельче: на значке ему 33 точки.
function paperSize(kind){
 let size=paperSizes.get(kind)
 if(size)return size
 const ruler=document.createElement('canvas').getContext('2d')
 for(size=15;size>9;size--){
   ruler.font='700 '+size+'px '+PAPER_FONT
   if(ruler.measureText(kind).width<=33)break
 }
 paperSizes.set(kind,size)
 return size
}
function paperIcon(name){
 const kind=paperKind(name)
 return '<i class="docIcon '+(PAPER_TONES[kind]||'blue')+'" aria-hidden="true">'+(kind?'<b style="font-size:'+paperSize(kind)+'px">'+kind+'</b>':'')+'</i>'
}
const paperLetter=(name,esc)=>'<i class="docIcon letter" aria-hidden="true"><b>'+esc((Array.from(name)[0]||'').toUpperCase())+'</b></i>'
// Длинное имя теряет середину, а не конец: по концу файлы и различают. Имена с мака приходят с буквами по частям («и» и чашечка
// отдельно) — сначала собираем, чтобы не разрезать букву.
function paperName(name,esc){
 const letters=Array.from(String(name||'Файл').normalize('NFC'))
 let cut=letters.length-Math.min(17,letters.length>>1)
 while(letters[cut]===' ')cut++
 return '<b class="paperName"><span>'+esc(letters.slice(0,cut).join(''))+'</span><span>'+esc(letters.slice(cut).join(''))+'</span></b>'
}
const paperDate=at=>{
 const t=new Date(at)
 return t.toLocaleDateString('ru-RU',{day:'numeric',month:'short',year:'numeric'}).replace(/\s*г\.$/,'')+' в '+t.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'})
}
const paperWeight=(size,bytes)=>size>0?size<1024?size+' Б':bytes(size):''
const paperLine=(...parts)=>parts.filter(Boolean).join(' • ')
const paperInfo=(title,about)=>'<span class="paperInfo">'+title+'<small>'+about+'</small></span>'
// Не файл, а снимок, ролик или запись — значок по роду.
function paperFace(f,icon){
 const kind=f.voice?'Mic':f.doc?'':{image:'Image',video:'HubVideo',audio:'Music'}[String(f.mime||'').split('/')[0]]
 return kind?'<i class="docIcon tile" aria-hidden="true">'+icon(kind,22)+'</i>':paperIcon(f.name)
}
// «Ссылки» и «Вложения» группы: чьё и когда, нажатие ведёт к сообщению.
function paperResource(m,urls,{btn,icon,esc,summary,get}){
 const f=m.file,host=urls?.[0].hostname.replace(/^www\./,''),isNamed=!urls&&(!/^(image|video)\//.test(f.mime||'')||f.doc)&&!f.voice
 const title=host||(isNamed&&f.name?f.name:summary({...m,text:''}))
 const row=btn('jump:'+m.id,'К сообщению · '+title,(host?paperLetter(host,esc):paperFace(f,icon))+
   paperInfo(isNamed?paperName(title,esc):'<b class="paperName">'+esc(title)+'</b>',esc(paperLine(get(m.author).name,paperDate(m.ts)))),'paperRow')
 return urls?'<div class="paperLinks">'+row+urls.map(u=>'<a class="cursor-interaction" rel="noopener noreferrer" target="_blank" referrerpolicy="no-referrer" href="'+esc(u.href)+'">'+esc(u.href)+'</a>').join('')+'</div>':row
}
// Последний месяц — сразу под вкладками, у прежних своё имя. Списки идут от нового к старому.
function paperMonths(list,draw,when){
 const name=at=>{
   const t=new Date(at)
   return t.toLocaleDateString('ru-RU',{month:'long'})+(t.getFullYear()===new Date().getFullYear()?'':' '+t.getFullYear())
 }
 const months=[]
 for(const item of list){
   const title=name(when(item))
   if(months.at(-1)?.title!==title)months.push({title,rows:''})
   months.at(-1).rows+=draw(item)
 }
 return months.map(({title,rows},i)=>(i?'<h3 class="paperMonth">'+title+'</h3>':'')+'<div class="paperList">'+rows+'</div>').join('')
}

// Ряд держат — он сжимается под пальцем, как сообщение, и раскрывается меню; мышью — правой кнопкой.
function holdRows(el,pick,open,signal){
 let d=null,isSpent=false
 const on=(target,name,fn,opts)=>target.addEventListener(name,fn,{...opts,signal})
 const drop=()=>{if(!d)return;clearTimeout(d.timer);d.press.drop();d=null}
 on(el,'pointerdown',e=>{
   drop();isSpent=false
   const row=e.isPrimary&&!e.button&&e.pointerType!=='mouse'&&!e.target.closest('input')&&e.target.closest(pick)
   if(!row)return
   const {pointerId:id,clientX:x,clientY:y}=e,press=squeeze(row)
   d={id,x,y,press,timer:setTimeout(()=>{
     const held=press.take()
     d=null;isSpent=true
     // Дальше палец ведёт меню: карточка под ним за пальцем уже не едет.
     el.closest('.profileScreen')?.dispatchEvent(new PointerEvent('pointercancel',{pointerId:id}))
     open(row,held,id)
   },PRESS.wait+PRESS.ms)}
 })
 on(window,'pointermove',e=>{if(d?.id===e.pointerId&&Math.hypot(e.clientX-d.x,e.clientY-d.y)>=7)drop()},{capture:true})
 for(const name of ['pointerup','pointercancel'])on(window,name,e=>{if(d?.id===e.pointerId)drop()},{capture:true})
 on(el.closest('.profileScroll')||el,'scroll',drop)
 // Палец подняли — браузер пришлёт и нажатие: меню уже открыто, ряду оно не нужно.
 on(el,'click',e=>{if(isSpent&&e.detail){isSpent=false;e.stopPropagation();e.preventDefault()}},{capture:true})
 on(el,'contextmenu',e=>{
   const row=e.target.closest(pick)
   if(!row)return
   e.preventDefault()
   if(!d&&!isSpent)open(row,1)
 })
}
// Знак расшифровки: стрелка и «А». Раскрыли — ножки «А» расходятся в уголок, остальное гаснет (voice.css).
const voiceTextIcon='<svg class="toText" viewBox="0 0 30 30" aria-hidden="true"><path class="toA" d="M6.2 14.93h7.2M9.85 11.3l3.6 3.63-3.6 3.63"/><path class="toA" d="M17.7 16.3h4.25"/>'+
 '<path class="legA" d="M19.83 9.95l-3.5 9.1"/><path class="legB" d="M19.83 9.95l3.5 9.1"/></svg><svg class="toRun" viewBox="0 0 32 32" aria-hidden="true"><rect x=".5" y=".5" width="31" height="31" rx="10.5" pathLength="1"/></svg>'
