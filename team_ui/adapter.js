// Связка раздела «Контакты · Звонки · Чаты» (пакет AMBAR-Team-Messenger) с приложениями AMBAR.
// Сборка tools/build_team_ui.py ставит часть «before» перед файлами пакета, часть «after» — за ними.
// Всё, что рисует раздел, — файлы пакета; здесь — откуда берутся данные и куда уходят нажатия.
//
// Правила связки:
//   • чаты, группы и файлы — сервер (team_routes.py); адрес и подпись даёт страница;
//   • звонки, журнал и избранное — прежний телефон страницы (vendor/ambar-calls-ui.js) и его движок:
//     раздел просит набрать, а вызов, разговор и итог рисует он же, поверх;
//   • «у вас что-то изменилось» приходит по сокету звонков (событие team); опрос — страховка;
//   • раздел стоит слоем поверх страницы. Закрыли — он жив: черновики и место в списке на месте,
//     но микрофон, камера, звук и кружки в ленте выключены, на сервер ничего не ходит.

//==[before]
// Фокус внутри теневого корня документ не называет — спрашиваем у корня.
let SHADOW=null
const focusedNode=()=>SHADOW?SHADOW.activeElement:document.activeElement

// ── слой поверх экрана ──
// Первый показ чего-либо поверх экрана (popover) стоит айфону перерисовки всей страницы, и первое меню сообщения опаздывало бы
// на четверть секунды. Платим заранее: раздел уже нарисован, а его никто не трогает. Раньше, пока он рисуется, не засчитывается.
function warmTop(){
 const el=document.createElement('i')
 if(!el.showPopover)return
 el.popover='manual';document.body.append(el);el.showPopover();el.hidePopover();el.remove()
}

// ── отклик (haptic) ──
// Виды: selection light medium heavy soft rigid success warning error; сила — только у ударов.
// Точка одна — FEEL, её ставит раздел (feel ниже). Бьёт только то, что сделал сам человек: перерисовка,
// чужое сообщение и прокрутка молчат.
let FEEL=()=>{},FELT=false
// Линза вкладок уже подняла вкладку под пальцем и щёлкнула на соседней: выбор на отпускании молчит.
const lensUp=el=>!!el?.classList.contains('isLifting')
// Порог жеста: удар в тот миг, когда палец его перешёл, и мягче — когда вернулся.
function feelEdge(d,value,edge,haptic,kind='light'){
 const over=d.felt?value>edge-4:value>=edge
 if(over===!!d.felt)return
 d.felt=over
 over?haptic?.(kind):haptic?.('soft',.5)
}
// Свайп строки во всю ширину ударил на пороге — нажатие, которым он исполняется, молчит.
function quietly(run){FELT=true;try{run()}finally{FELT=false}}
// Действие над чатом: лёгкое бьёт сразу, необратимое — жёстче, остальное — когда сервер подтвердил.
const TAP_OPS=new Set(['react','pin','pinRoom','muteRoom','archiveRoom','markRoom','roomsAction','decline'])
const CUT_OPS=new Set(['hideRoom','clearHistory','remove','leave'])
const QUIET_OPS=new Set(['delete','deleteMany','undelete','direct'])   // удаление бьёт в своём окне, «Отмена» и открытый чат — нет
function feelStart(op,x,haptic){
 if(FELT)return
 if(CUT_OPS.has(op)||op==='roomsAction'&&x.action==='hide')haptic('rigid')
 else if(TAP_OPS.has(op))haptic('light')
}
const feelDone=(op,haptic)=>{if(!TAP_OPS.has(op)&&!CUT_OPS.has(op)&&!QUIET_OPS.has(op))haptic('success')}

// ── движение видно с первого кадра ──
// Часы анимации идут, пока страница ещё рисует её первый кадр: пропадало до десятой доли секунды, то есть всё начало. Поэтому
// она стоит в первом кадре, пока он не окажется на экране, и только потом трогается. Начатое вместе вместе и едет.
// Трогается она не в самом кадре, а сразу за ним: пущенная из кадра, она теряла на айфоне ещё два.
let setOff=null
// Сделать, когда нарисованное сейчас уже на экране.
const afterSeen=fn=>requestAnimationFrame(first=>{
 const run=()=>setTimeout(fn)
 // Первый кадр рисовался долго — второй браузер мог начать, ещё не показав его. Третий приходит уже после.
 requestAnimationFrame(now=>now-first>40?requestAnimationFrame(run):run())
})
function whenSeen(a){
 if(!a||document.hidden)return a
 a.pause()
 if(setOff){setOff.push(a);return a}
 const all=setOff=[a]
 requestAnimationFrame(()=>{setOff=null})
 afterSeen(()=>{for(const x of all)if(x.playState==='paused')x.play()})
 return a
}

// ── пружины ──
// Пружины телеграма отрезками с обычными кривыми: такую ведёт сам айфон, 120 раз в секунду, даже когда страница занята.
// Отрезок: в какой доле срока кончается, докуда к этому мигу дошло, кривая. pose(p) — вид на доле пути p.
function stages(list,pose){
 let offset=0,way=0
 const frames=list.map(([to,next,curve])=>{
  const frame={...pose(way),offset,easing:'cubic-bezier('+curve+')'}
  offset=to;way=next
  return frame
 })
 return [...frames,{...pose(1),offset:1}]
}
// Пружина ленты, без отскока: ею встают пришедшие сообщения и сходятся соседи удалённых, ею же чат выходит из глубины за фото.
const SETTLE=[[.12,.3125,[.275,0,.6,.471]],[.4,.8908,[.225,.375,.5,.801]],[1,1,[.2,.901,.45,.978]]]
const settle=pose=>stages(SETTLE,pose)
// ── сообщение под пальцем ──
// Держат — оно чуть сжимается и раскрывается в меню, отпустили раньше — расправляется. Сроки и глубина — телеграма: ждать
// 0,12 с, сжиматься 0,2 с, края сходятся на 15 точек.
const PRESS={wait:120,ms:200,inset:15}
function squeeze(el){
 const least=Math.max(.7,1-PRESS.inset/el.offsetWidth)
 let move=null
 const timer=setTimeout(()=>{move=el.animate([{scale:1},{scale:least}],{delay:30,duration:PRESS.ms,fill:'both'})},PRESS.wait-30)
 const take=()=>{
  clearTimeout(timer)
  const now=move?+getComputedStyle(el).scale||1:1
  move?.cancel();move=null
  return now
 }
 return {take,drop(){
  const now=take()
  if(now<1)el.animate([{scale:now},{scale:1}],{duration:PRESS.ms,easing:'ease-out'})
 }}
}

// Двадцатая доля секунды тишины. Ею будят проигрыватель в самом нажатии, пока запись ещё едет
// с сервера: позже телефон не даст начать звук без нажатия.
const HUSH=(()=>{
 const n=400,b=new Uint8Array(44+n),v=new DataView(b.buffer)
 const put=(at,s)=>{for(let i=0;i<s.length;i++)b[at+i]=s.charCodeAt(i)}
 put(0,'RIFF');v.setUint32(4,36+n,true);put(8,'WAVEfmt ');v.setUint32(16,16,true)
 v.setUint16(20,1,true);v.setUint16(22,1,true);v.setUint32(24,8000,true);v.setUint32(28,8000,true)
 v.setUint16(32,1,true);v.setUint16(34,8,true);put(36,'data');v.setUint32(40,n,true)
 b.fill(128,44)
 let s='';for(const x of b)s+=String.fromCharCode(x)
 return 'data:audio/wav;base64,'+btoa(s)
})()
function wakePlayer(){
 const a=new Audio()
 a.src=HUSH
 a.play().catch(()=>{})
 return a
}

// Сообщение ещё едет на сервер.
const CLOCK='<svg class="tmClock" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-label="Отправляется"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/></svg>'

const FAILED='<svg class="tmFailed" width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-label="Не отправлено"><circle cx="12" cy="12" r="9.4"/><path d="M12 7.2v5.6M12 16.6v.1"/></svg>'

async function copyOut(text){
 try{await navigator.clipboard.writeText(text);FEEL('success');return}catch{}
 const t=document.createElement('textarea')
 t.value=text;t.readOnly=true;t.style.cssText='position:fixed;left:0;top:0;width:1px;height:1px;opacity:0'
 document.body.append(t);t.select()
 let ok=false
 try{t.setSelectionRange(0,text.length);ok=document.execCommand('copy')}catch{}
 t.remove()
 FEEL(ok?'success':'error')
 if(!ok)throw Error('Не удалось скопировать')
}

// Приложению файл уходит текстом: мост другого не носит.
function plainOf(blob){
 return new Promise((done,fail)=>{const r=new FileReader();r.onload=()=>done(r.result.slice(r.result.indexOf(',')+1));r.onerror=()=>fail(r.error);r.readAsDataURL(blob)})
}

// Ссылка на скачивание в телеграме на телефоне молчит: файл отдаёт системный лист.
async function saveOut(url,f){
 const blob=await (await fetch(url)).blob()
 // Приложение на айфоне открывает лист само: нажатие, с которого всё началось, ему не нужно.
 const app=window.AmbarNative
 if(app&&app.caps&&app.caps.includes('share')){
  const data=await plainOf(blob)
  app.send('share',{name:f.name,mime:f.mime||blob.type,data});return
 }
 const file=new File([blob],f.name,{type:f.mime||blob.type})
 let can=false
 try{can=!!navigator.canShare&&navigator.canShare({files:[file]})}catch{}
 if(can){
  const from=performance.now()
  try{await navigator.share({files:[file],title:f.name});return}
  catch(e){
   if(e.name==='AbortError')return   // лист закрыли сами
   // Лист открывается только сразу после нажатия. Файл ехал долго — теперь он уже здесь.
   if(e.name==='NotAllowedError'){if(performance.now()-from<400)throw Error('Файл готов. Нажмите ещё раз');return}
  }
 }
 const a=document.createElement('a')
 a.href=url;a.download=f.name;a.rel='noopener'
 document.body.append(a);a.click();a.remove()
}

// Несколько файлов и слова — одним листом. В приложении на айфоне его открывает оно само; файлы отдаём по одному, чтобы не
// держать в памяти все сразу. 'again' — браузеру нужно ещё одно нажатие.
async function shareOut(files,text){
 const app=window.AmbarNative
 if(app&&app.caps&&app.caps.includes('bundle')){
  for(const f of files){
   const data=await plainOf(f)
   app.send('bundle',{name:f.name,mime:f.type,data})
  }
  app.send('bundle',{go:true,n:files.length,text});return
 }
 const data={...(files.length?{files}:{}),...(text?{text}:{})}
 let can=false
 try{can=!!navigator.share&&(!files.length||!!navigator.canShare&&navigator.canShare(data))}catch{}
 if(can)try{await navigator.share(data);return}
 catch(e){
  if(e.name==='AbortError')return
  if(e.name==='NotAllowedError')return 'again'
 }
 // Листа нет — на компьютере: файлы скачиваются, слова копируются.
 for(const f of files){
  const url=URL.createObjectURL(f)
  await saveOut(url,f);setTimeout(()=>URL.revokeObjectURL(url),6e4)
 }
 if(text)await copyOut(text)
}

function openOut(url){
 try{if(window.Telegram?.WebApp?.openLink){window.Telegram.WebApp.openLink(url);return}}catch{}
 window.open(url,'_blank','noopener')
}

// Избранное и быстрый вызов — у STAR: и у старших, и у владельца.
const isBoss=role=>role==='star'||role==='owner'

//==[after]
const paintIcon=(name,size=21)=>'<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(icons[name]||'')+'</svg>'
const plain=x=>String(x??'').replace(/[<>"'&]/g,k=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[k]))
// Стрелка «назад» на наших экранах (загрузка, сбой, закрытый доступ) — та же, что рисует пакет.
const CLOSE_KEY='<button class="cursor-interaction ic glass exitTeam hubClose" type="button" aria-label="Вернуться в AMBAR" data-action="hubClose">'+paintIcon('ChevronLeft',23)+'</button>'
const REOPEN='Закройте приложение и откройте заново'
const grayRows=size=>('<div class="tmRow"><i style="--av:'+size+'px"></i><span><b></b><b></b></span></div>').repeat(9)

// ── связь с сервером ─────────────────────────────────────────────────────────
// Сообщения комнаты приходят, только когда в ней что-то изменилось: страница говорит, какой
// вид каждой комнаты у неё уже есть (have), и достаёт прежние сообщения из своей памяти.
function makeWire({api,headers,awake,dress}){
 const rooms=new Map(),flying=new Set(),files=new Map(),pics=new Map()
 let tag='',last=null,turn=0,dead=false,wakeUp=null,filesSize=0
 // Сколько ушло, fetch не говорит: долгую отправку ведёт XMLHttpRequest.
 const push=(url,{method,headers,body,signal},seen)=>new Promise((done,fail)=>{
  const x=new XMLHttpRequest()
  x.open(method,url)
  for(const [name,value] of Object.entries(headers))x.setRequestHeader(name,value)
  x.upload.onprogress=e=>{if(e.lengthComputable)seen(e.loaded/e.total)}
  x.onload=()=>done(new Response(x.responseText,{status:x.status}))
  x.onerror=()=>fail(new TypeError('Load failed'))
  x.onabort=()=>fail(new DOMException('aborted','AbortError'))
  signal.addEventListener('abort',()=>x.abort())
  x.send(body)
 })
 async function call(path,{body,raw,head,blob,keepalive=false,wait=16000,seen}={}){
  if(dead)throw new DOMException('closed','AbortError')
  const stop=new AbortController(),timer=setTimeout(()=>stop.abort(),wait)
  flying.add(stop)
  if(seen)seen.stop=()=>stop.abort()      // отправку отменили
  try{
   const res=await (seen&&globalThis.XMLHttpRequest?push:fetch)(api()+path,{method:body||raw?'POST':'GET',cache:'no-store',keepalive,signal:stop.signal,
    headers:{...headers(),...(body?{'Content-Type':'application/json'}:{}),...head},body:raw||(body?JSON.stringify(body):undefined)},seen)
   if(!res.ok){
    let a=null
    try{a=await res.json()}catch{}
    const word=String(a?.error||''),code=String(a?.code||'')||(/^[a-z_]+$/.test(word)?word:'')
    const say=/[а-яё]/i.test(word)?word:res.status===401?REOPEN:res.status===403?'Доступ закрыт':'Сервер не ответил. Повторите попытку'
    throw Object.assign(Error(say),{status:res.status,code,payload:a})
   }
   return blob?await res.blob():await res.json()
  }finally{clearTimeout(timer);flying.delete(stop)}
 }
 const pause=ms=>new Promise(done=>setTimeout(done,ms))
 // Первый снимок сорвался — повторяем сами: на экране всё это время серые строки.
 async function ask(body){
  for(const ms of last?[]:[1600,3200]){
   try{return await call('/api/team/state',{body})}
   catch(e){if(dead||e.status&&e.status<500)throw e}
   await pause(ms)
  }
  return call('/api/team/state',{body})
 }
 async function state(force){
  if(last&&!awake())return null
  const my=++turn,have={}
  for(const [id,c] of rooms)have[id]=c.v
  let a=await ask({have,open:true,pics:[...pics.keys()],...(!force&&tag?{tag}:{})})
  if(a.same)return null
  if(a.rooms.some(r=>!r.messages&&!rooms.has(r.id)))a=await ask({have:{},open:true,pics:[...pics.keys()]})
  // Фото контакта и группы приезжает один раз; потом сервер называет его меткой «#…».
  for(const [mark,data] of Object.entries(a.pictures||{}))pics.set(mark,data)
  const used=new Set()
  const photo=v=>{
   if(typeof v!=='string'||v[0]!=='#')return v||''
   used.add(v.slice(1))
   return pics.get(v.slice(1))||''
  }
  const list=a.rooms.map(r=>{
   const pic='picture' in r?{picture:photo(r.picture)}:{}
   if(r.messages){rooms.set(r.id,{v:r.v,messages:r.messages,pins:r.pins||[]});return {...r,...pic,messages:r.messages.slice(),pins:(r.pins||[]).slice()}}
   const c=rooms.get(r.id)
   return {...r,...pic,messages:c.messages.slice(),pins:c.pins.slice()}
  })
  const people=a.users.map(u=>u.contact?{...u,contact:{...u.contact,picture:photo(u.contact.picture)}}:u)
  const now={...a,rooms:list,users:dress(people)}
  delete now.tag;delete now.pictures
  if(my===turn){
   tag=a.tag||'';last=now
   const live=new Set(list.map(r=>r.id))
   for(const id of rooms.keys())if(!live.has(id))rooms.delete(id)
   for(const mark of pics.keys())if(!used.has(mark))pics.delete(mark)
  }
  return now
 }
 // Прослушанное и просмотренное второй раз с сервера не тянем, пока раздел жив.
 function fileOf(f){
  if(!f?.id)return Promise.reject(Error('Файл недоступен'))
  const old=files.get(f.id)
  if(old){files.delete(f.id);files.set(f.id,old);return old}
  const get=call('/api/team/file/'+encodeURIComponent(f.id),{blob:true,wait:90000})
  files.set(f.id,get)
  get.then(b=>{
   get.size=b.size;filesSize+=b.size
   for(const [id,p] of files){
    if(filesSize<=48*1024*1024)break
    if(p===get||p.size===undefined)continue
    files.delete(id);filesSize-=p.size
   }
  },()=>{if(files.get(f.id)===get)files.delete(f.id)})
  return get
 }
 function goodName(name){
  const s=String(name||'Файл').replace(/[/\\\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/g,'_')
  if(s.length<=120)return s
  const dot=s.lastIndexOf('.'),tail=dot>0&&s.length-dot<12?s.slice(dot):''
  return s.slice(0,120-tail.length)+tail
 }
 const service={
  asrHint:'Расшифровки нет',
  subscribe(fn){wakeUp=fn;return ()=>{wakeUp=null}},
  dispose(){dead=true;wakeUp=null;for(const c of flying)c.abort();rooms.clear();files.clear();pics.clear();last=null},
  state,
  history:async(room,before)=>(await call('/api/team/history',{body:{room,before}})).messages,
  searchMessages:(query,before=null,archivedOnly=false)=>call('/api/team/search',{body:{query,before,archivedOnly}}),
  act({attachment,...body}){
   const gone=body.op==='presence'&&!body.online
   if(body.op==='presence'&&!gone&&!awake())return Promise.resolve({})
   return call('/api/team/action',{body,keepalive:gone})
  },
  blob:fileOf,
  // round — видеосообщение («кружок»): сервер сам читает из файла кадр и длительность. w и h — размер снимка.
  upload:(room,file,voice,duration,round=false,seen)=>call('/api/team/upload',{raw:file,wait:150000,seen,
   head:{'Content-Type':'application/octet-stream','X-Team-File':encodeURIComponent(JSON.stringify(
    {room,name:goodName(file.name),mime:file.type||'',duration:Number(duration)||0,voice:!!voice,...(round?{round:true}:{}),...(file.doc?{doc:true}:{}),w:file.w,h:file.h}))}})
 }
 return {service,last:()=>last,poke:()=>wakeUp?.()}
}

// ── раздел на странице ───────────────────────────────────────────────────────
let made=null
function mount(opts){return made||(made=instance(opts||{}))}
// ── чат во весь экран ──
// Переписка идёт под шапкой и под полем ввода до краёв экрана, края её гасят (host.css). Сколько занимают верх и низ, мерит
// распорка между ними, на столько же лента отступает внутри себя. Распорка и края стоят в тени main: содержимое чата пакет
// пересобирает, а они остаются.
function stretch(room){
 if(!room||room.shadowRoot)return
 room.attachShadow({mode:'open'}).innerHTML='<style>::slotted(*){order:2}::slotted(:is(header,.pinBar,.batchHead,.tsTop)){order:0}</style>'+
  ['mid','haze','up','down'].map(name=>'<div part="'+name+'"></div>').join('')+'<slot></slot>'
 const mid=room.shadowRoot.querySelector('[part=mid]'),px=x=>Math.round(x*100)/100
 let head,foot,rest=0
 function fit(){
  const feed=room.querySelector(':scope>.feed')
  if(!feed)return
  const all=room.getBoundingClientRect(),free=mid.getBoundingClientRect(),own=getComputedStyle(room)
  const up=px(free.top-all.top-parseFloat(own.paddingTop)),low=px(all.bottom-free.bottom-parseFloat(own.paddingBottom))
  if(up===head&&low===foot)return
  // Переписка стоит на месте: у конца — у конца, а выше — там же, где была.
  const end=feed.scrollHeight-feed.clientHeight-feed.scrollTop<2,by=head===undefined?0:up-head
  const mark=by&&low===foot&&[...feed.children].find(el=>el.offsetHeight),was=mark&&mark.getBoundingClientRect().top
  room.style.setProperty('--head',up+'px');room.style.setProperty('--foot',low+'px')
  head=up;foot=low
  if(end)feed.scrollTop=feed.scrollHeight
  else if(by){rest+=by;const step=Math.trunc(rest);feed.scrollTop+=step;rest-=step}  // прокрутка — целые точки: доли копим
  // У самого начала чата прокручивать нечем, и строки съезжают — пусть едут вместе с шапкой.
  const slip=mark?was-mark.getBoundingClientRect().top:0
  if(Math.abs(slip)>1&&!isCalm()&&!document.hidden)for(const el of feed.children)if(el.offsetHeight&&el.getBoundingClientRect().top<all.bottom+60)
   el.animate([{translate:'0px '+slip+'px'},{translate:'0px 0px'}],{duration:DECK.ms,easing:DECK.ease,composite:'add'})
 }
 const eye=new ResizeObserver(fit)
 eye.observe(mid)
 // Померили на полпути, а распорка к кадру вернулась к прежней высоте — наблюдатель промолчал бы: пусть посмотрит ещё раз.
 return ()=>{fit();eye.unobserve(mid);eye.observe(mid)}
}
// Что видно из ленты между шапкой и полем: сама она стоит и под ними.
function openPart(feed){
 const box=feed.getBoundingClientRect(),own=getComputedStyle(feed)
 const top=box.top+(parseFloat(own.scrollPaddingTop)||0),bottom=box.bottom-(parseFloat(own.scrollPaddingBottom)||0)
 return {left:box.left,right:box.right,width:box.width,top,bottom,height:bottom-top}
}
// Цвет пузыря — от его места на экране. Когда ленту везёт приложение, раскладка меняется одним махом, и цвет перескочил бы
// раньше, чем пузырь доехал: пусть течёт вместе с ним. `from` и `to` — насколько выше своего места лента видна в начале и в конце.
let tones=[]
function stopTones(){for(const a of tones.splice(0))a.cancel()}
function flowTones(feed,from,to,ms){
 const own=feed?.closest('[data-wallpaper]')
 if(!own||Math.abs(to-from)<60||!CSS.supports('animation-timeline:view()')||matchMedia('(prefers-reduced-motion:reduce)').matches)return
 stopTones()
 const box=feed.getBoundingClientRect(),low=Math.min(from,to),high=Math.max(from,to)
 for(let row=feed.lastElementChild;row;row=row.previousElementSibling){
  const bub=row.querySelector(':scope>.bub'),r=bub?.getBoundingClientRect()
  if(!r)continue
  if(r.bottom-low<box.top)break
  if(r.top-high>box.bottom||row.classList.contains('blink')||bub.matches('.photoOnly,.orb'))continue
  const mine=row.classList.contains('self'),names=mine?['--tEnd','--tMid','--tStart']:['--tBase','--tBubble','--tTop'],turn=mine?.48:.54
  const tone=up=>{
   const p=Math.max(0,Math.min(1,(box.bottom+up-r.top)/(box.height+r.height))),k=p<turn?0:1,part=k?(p-turn)/(1-turn):p/turn
   return 'color-mix(in srgb,var('+names[k]+'),var('+names[k+1]+') '+part*100+'%)'
  }
  tones.push(bub.animate([{backgroundColor:tone(from)},{backgroundColor:tone(to)}],{duration:ms,easing:'cubic-bezier(.2,.8,.3,1)',fill:to?'both':'backwards'}))
 }
}
// ── клавиатура в приложении на айфоне ──
// Приложение страницу не сжимает: клавиатура ложится поверх, а низ раздела поднимается за ней.
// Чат ведёт само приложение: оно двигает слои ленты и поля одним кадром с клавиатурой. Раскладок у чата две: высокая, без
// клавиатуры, и короткая, когда она стоит. Насколько раскладка уже поднята и какую часть пути проходит слой, приложение
// читает из матрицы слоя (host.css), поэтому сменить одну на другую можно в любую минуту: подпись приходит тем же кадром.
// Окна поверх чата встают в новую раскладку сразу и доезжают до неё от прежнего места той же кривой.
function makeRise({hostEl,shadow,box,on,typing,app,shown}){
 const PANELS='.overlay>.panel,.fdLayer:not(.seenOff) .fdSheet,.mmStrip.grown,.rlField,.isMany>.rlLow,.roundMini[data-y=bottom]'
 let high=0,seen=300,ride=null   // высота клавиатуры; какой она была в прошлый раз; последнее её движение
 let lift=0,share=1              // насколько поднята раскладка чата; какую часть пути проходит лента
 // Нижний ряд чата стоит на 14 точек ниже домашней черты с её отступом: настолько дальше ему ехать, и клавиатура остаётся в
 // восьми точках под ним. Приложение постарше этого не знает — под ним ряд стоит по-прежнему (foot.css).
 const DIP=app.caps.includes('foot')?14:0
 let flank=0                     // насколько ряд над клавиатурой шире с каждого бока
 hostEl.toggleAttribute('data-high',!DIP)
 const seats=new Map()           // окна: что доезжает и сколько осталось
 const main=()=>box.querySelector('main'),feed=()=>box.querySelector('main>.feed')
 const px=x=>Math.round(x*100)/100

 // ── чат ──
 const lastTop=f=>f.lastElementChild?.getBoundingClientRect().top||0
 const inset=()=>parseFloat(getComputedStyle(main()).paddingBottom)||0
 const base=()=>Math.max(0,inset()-lift-DIP)
 function lay(by){
  const room=main()
  room.style.removeProperty('--team-bottom')
  if(by)room.style.setProperty('--team-bottom',by+inset()+'px')
  room.style.setProperty('--lifted',by/1e6)
  lift=by
 }
 function part(x){share=x;main().style.setProperty('--share',px(x))}
 // Короткая: последняя строка остаётся там, куда её привезли.
 function toShort(){
  const by=Math.max(0,high-base())
  if(by===lift)return                                       // уже стоит на клавиатуре
  toTall()
  const f=feed(),y=f&&lastTop(f)-by*share
  if(!by)return
  lay(by)
  if(f?.childElementCount)f.scrollTop+=lastTop(f)-y
 }
 // Высокая: лента опускается на столько же, если ей есть куда.
 function toTall(){
  if(!main())lift=0                                         // нажали «назад» или другой раздел: чата уже нет
  if(!lift)return
  const f=feed(),by=lift,y=f&&lastTop(f),at=f&&f.scrollTop
  lay(0)
  if(f?.childElementCount){f.scrollTop=at-by;part((lastTop(f)-y)/by)}
 }
 // Клавиатура уходит: лента стоит уже внизу, а видна ещё наверху.
 function drop(){
  const by=lift
  toTall()
  if(by)flowTones(feed(),by*share,0,400)
 }
 // Короткой переписке подниматься, может быть, не на всю высоту: примеряем.
 function measure(){
  const f=feed(),by=seen-base()
  if(lift||!f?.childElementCount||by<=0)return
  if(f.scrollHeight>f.clientHeight+1)return part(1)
  const y=lastTop(f)
  lay(by);f.scrollTop=f.scrollHeight
  const way=(y-lastTop(f))/by
  lay(0);part(way)
 }
 const inChat=el=>!!el&&!!main()?.contains(el)
 const rides=()=>!!main()&&(lift>0||high>0&&inChat(shadow.activeElement))
 function settle(){
  if(rides())toShort()
  widen(rides())
  stopTones()
  cover(high)
  if(!high)main()?.classList.remove('kbStay')
 }

 // Над клавиатурой нижний ряд шире: едет с ней и раздвигается к бокам, а с ним и кнопка «вниз».
 function widen(isUp){
  const room=main(),bar=room?.querySelector(':scope>.tsBottom')||room?.querySelector(':scope>footer')
  if(!DIP||!bar||room.classList.contains('kbUp')===isUp)return
  const side=()=>parseFloat(getComputedStyle(bar).marginLeft)||0,was=side()
  room.classList.toggle('kbUp',isUp)
  if(!seats.has(bar))flank=Math.abs(was-side())
  const own=y=>'max(calc(var(--foot-side) + '+px(y)+'px),50% - var(--conversation-half) - 8px)'
  for(const [el,frame] of [[bar,y=>({marginLeft:own(y),marginRight:own(y)})],[room.querySelector('.toBottom.show'),y=>({right:own(y)})]]){
   if(!el)continue
   const seat=seats.get(el)||{list:[]}
   if(!ride||!flank){seat.move?.cancel();seats.delete(el);for(const name in frame(0))el.style[name]='';continue}
   seat.frame=frame;seat.list.push({...ride,ride,from:isUp?flank:-flank});seats.set(el,seat)
   if(!seat.move)Object.assign(el.style,frame(left(seat.list,0)))
  }
 }

 // ── окна поверх чата и страницы раздела ──
 function cover(h){box.style.setProperty('--kb',h+'px');box.classList.toggle('kbOver',h>0)}
 const look=()=>[...box.querySelectorAll(PANELS)].filter(el=>el.offsetParent||el.matches('.mmStrip')).map(el=>[el,el.getBoundingClientRect(),el.parentElement,getComputedStyle(el.parentElement).paddingBottom])
 // Доля пути к мгновению t; пока клавиатура не тронулась — ноль.
 function passed({at,ms,curve},t){
  if(at===undefined)return 0
  const x=(t-at)/ms*(curve.length-1),i=Math.floor(x)
  return x<=0?0:i>=curve.length-1?1:curve[i]+(curve[i+1]-curve[i])*(x-i)
 }
 // Быстро открыли и закрыли — движения складываются, как у системы: прежнее доигрывает, новое добавляется.
 const left=(list,t)=>list.reduce((sum,s)=>sum+s.from*(1-passed(s,t)),0)
 function run(el,list,frame){
  const from=Math.max(...list.map(s=>s.at)),long=Math.max(...list.map(s=>s.at+s.ms))-from,n=30
  const move=el.animate(Array.from({length:n+1},(_,i)=>({offset:i/n,...frame(left(list,from+long*i/n))})),{duration:long,fill:'both'})
  move.startTime=from
  return move
 }
 function turnOver(before,ms){
  for(const [el,was,around,pad] of before){
   const now=el.getBoundingClientRect(),same=Math.abs(was.height-now.height)<1,key=same?el:around
   const base=same?0:parseFloat(getComputedStyle(around).paddingBottom),from=same?was.top-now.top:parseFloat(pad)-base
   const seat=seats.get(key)||{list:[]}
   if(!ms){seat.move?.cancel();seats.delete(key);continue}
   if(Math.abs(from)<.5&&!seat.move)continue
   seat.frame=same?y=>({transform:'translate3d(0,'+px(y)+'px,0)'}):y=>({paddingBottom:px(base+y)+'px'})
   seat.list.push({...ride,ride,from});seats.set(key,seat)
   if(!seat.move)Object.assign(key.style,seat.frame(left(seat.list,0)))
  }
 }
 function moveOver(){
  for(const [el,seat] of seats){
   const old=seat.move,move=seat.move=run(el,seat.list,seat.frame)
   for(const name in seat.frame(0))el.style[name]=''
   old?.cancel()
   move.finished.then(()=>{if(seat.move===move){seats.delete(el);move.cancel()}},()=>{})
  }
 }
 // Поле внизу длинной страницы: подкрутить её, чтобы строку было видно над клавиатурой.
 function reveal(h){
  const a=shadow.activeElement
  if(!h||!typing(a)||inChat(a))return
  const over=a.getBoundingClientRect().bottom-(window.innerHeight-h-12)
  if(over<=0)return
  for(let p=a.parentElement;p;p=p.parentElement){
   if(p.scrollHeight>p.clientHeight+1&&/auto|scroll/.test(getComputedStyle(p).overflowY)){p.scrollBy({top:over,behavior:'smooth'});return}
  }
 }

 // ── слова приложения ──
 const all=()=>[...seats.values()].flatMap(seat=>seat.list)
 function go({h=0,ms=0,curve=[]}){
  if(!shown()||document.hidden||curve.length<9)ms=0
  for(const s of all())s.at??=-1e9                          // прежнее так и не началось: считаем его доехавшим
  high=h;if(h)seen=h
  ride=ms?{ms,curve}:null
  const before=look()
  if(!h)drop()
  if(h&&ms&&rides())flowTones(feed(),0,(h-base())*share,ms)
  if(ms)widen(rides())
  if(!ms)settle()
  // Пока едет один чат, окнам ничего не говорим: это пересчёт стилей всего раздела.
  else if(before.length||!rides())cover(h)
  turnOver(before,ms);reveal(h)
 }
 // Секунда начала приходит дважды, если первая была неточной.
 function start(at){
  if(!ride||!seats.size)return
  for(const s of all())if(s.ride===ride)s.at=at-Date.now()+performance.now()
  moveOver()
 }
 app.on((type,d)=>{
  if(type!=='kb')return
  if(d.still){ride=null;settle()}else if(d.at)start(d.at);else go(d)
 })
 // Поле потеряло фокус — клавиатура вот-вот поедет вниз: высокую раскладку готовим сейчас, а не когда она уже едет.
 // Но если фокус снял палец, нажавший кнопку, ждём, пока нажатие до неё дойдёт: сдвинься она раньше, WebKit отдал бы его
 // тому, кто окажется под пальцем. Меняем раскладку в том же `click`, после всех: лишнего кадра между ними нет.
 let press=false,late=0
 const leave=()=>{clearTimeout(late);late=0;if(!typing(shadow.activeElement))drop()}
 on(shadow,'mousedown',()=>{press=true;setTimeout(()=>{press=false})},{capture:true})
 on(window,'click',()=>{if(late)leave()})
 on(shadow,'focusout',e=>{if(typing(e.relatedTarget))return;if(press)late=setTimeout(leave);else leave()})
 on(shadow,'focusin',e=>{
  if(!typing(e.target)||!shown()||!main()||lift)return
  main().classList.toggle('kbStay',!inChat(e.target))       // печатают в окне поверх чата — чат стоит
  if(!inChat(e.target))return
  if(high&&!ride)toShort();else measure()
 })
 return {
  // Чат собран заново — прежняя раскладка ушла вместе с ним.
  anew(){lift=0;share=1},
  // Насколько выше своей раскладки лента встанет, когда клавиатура доедет.
  ahead:()=>rides()&&!lift?Math.max(0,high-base())*share:0,
  own(yes){
   app.send('kb',{own:yes,dip:DIP})
   hostEl.toggleAttribute('data-rise',yes)
   if(yes)return
   toTall();high=0;ride=null
   for(const [el,seat] of seats){seat.move?.cancel();for(const name in seat.frame(0))el.style[name]=''}
   seats.clear();cover(0)
  }
 }
}

// Приложение на айфоне показывает на скрепку свою шторку: живая камера, медиатека, просмотр и правка снимка.
function trayOf(app){
 if(!app?.caps?.includes?.('attach'))return null
 const say=(op,data)=>app.send('attach',{op,...data})
 const tray={open:(rect,text,fill,ink)=>say('open',{rect,text,fill,ink,names:true}),place:rect=>say('place',{rect}),close:()=>say('close'),on:null,
  files:app.caps.includes('files')&&(({files,audio})=>say('files',{files,audio}))}
 app.on((type,data)=>{if(type==='attach')tray.on?.(data||{})})
 return tray
}

// Чат открывают, закрывают и смахивают: приложение ведёт слои своей пружиной, а с ними и клавиатуру. Не нашло их на странице —
// дальше страница ездит сама.
function slideOf(app){
 if(!app?.caps?.includes?.('slide'))return null
 const slide={isOn:true,go:(turn,keys)=>app.send('slide',{turn,keys}),end:gone=>app.send('slide',{end:true,gone})}
 app.on((type,data)=>{if(type==='slide'&&data?.no)slide.isOn=false})
 return SLIDE=slide
}

// Новое сообщение поднимает ленту. Приложение везёт её целиком, одним слоем и с того же кадра, в котором она изменилась:
// страница двигала бы каждую строку отдельно и трогалась бы на несколько кадров позже. На сколько поднять, какой кривой и
// который это подъём, написано в матрице слоя ленты (KeyboardLift.swift).
// Так же и с полем ввода: открылся ответ, прибавилась строка — раскладка сразу окончательная, а стекло, цитату и текст
// приложение везёт от прежних мест. Чем каждый из них приходится полю, написано у него в матрице.
function riseOf(app){
 if(!app?.caps?.includes?.('rise'))return null
 let asked=null,met=null,turn=0,rest=0,rides=0,fresh=null      // fresh — подъём, которого экран ещё не видел
 const dressed=new Set(),seat=(el,sign)=>{
  if(el.matches('.write'))return el.style.setProperty('--fold',sign)
  // Плавный переход подменил бы подпись промежуточными числами.
  el.style.transition=sign&&'none';el.style.transform=sign
 }
 app.on((type,data)=>{if(type==='rise'&&data?.on)met=asked})
 return{
  // Чат показали: пусть приложение найдёт слой его ленты. Прежний чат уходит со следующим кадром.
  meet(feed){
   if(feed===asked)return
   asked=feed;met=null
   requestAnimationFrame(()=>requestAnimationFrame(()=>{if(asked===feed)app.send('rise',{})}))
  },
  forget(){asked=met=null},
  // Проехать по переписке до этого места; без места — встать. Раскладка к этому времени должна быть на экране.
  ride(feed,top){
   if(feed!==met||!app.caps.includes('trip'))return false
   const mine=++rides,go=()=>{if(mine===rides)app.send('trip',{y:top})}
   if(top===undefined)go();else requestAnimationFrame(()=>requestAnimationFrame(go))
   return true
  },
  // Палец, под которым открылось меню, ленту больше не листает.
  grab(){if(app.caps.includes('grab'))app.send('grab')},
  // Лента поднялась на way, верх поля — на by; parts — кто ещё едет: узел, что это и, если путь у него свой, сколько. Обратно —
  // номер подъёма и весь его путь. Или ничего, если везти странице.
  go(feed,way,curve,by=0,parts=[]){
   if(feed!==met||!feed.isConnected||!feed.closest('.room:not(.kbStay,.themeEditing)'))return
   // Поле сложилось, и тут же отправили: экран увидит только второй подъём, поэтому едет он за оба.
   if(fresh?.feed!==feed){
    const mine=fresh={feed,way:0,by:0,parts:new Map()}
    requestAnimationFrame(()=>setTimeout(()=>{if(fresh===mine)fresh=null}))
   }
   way=fresh.way+=way;by=fresh.by+=by
   for(const [el,...what] of parts)fresh.parts.set(el,what)
   turn=turn%9+1      // ноль — у подписей, которые просто ждут своего часа
   const code=((Math.round(Math.abs(way)*16)+1)*40+curve*10+turn)/2**23
   feed.style.transform='matrix3d(1,0,0,0,0,1,0,0,.007,var(--share,1),'+(way<0?1-code:1+code)+',0,0,0,var(--lifted,0),1)'
   for(const el of dressed)if(!fresh.parts.has(el)){dressed.delete(el);seat(el,'')}
   for(const [el,[what,own=by]] of fresh.parts){
    dressed.add(el)
    seat(el,'matrix3d(1,0,0,0,0,1,0,0,.005,'+what+','+(1+turn/1e3)+',0,0,0,'+own/1e5+',1)')
   }
   clearTimeout(rest);rest=setTimeout(()=>{feed.style.transform='';for(const el of dressed)seat(el,'');dressed.clear()},900)
   flowTones(feed,-way,0,curve?400:300)
   return {turn,way}
  }
 }
}

// Приложение на айфоне записывает само: микрофон у него чище, а круг, замок и полоса идут кадр в кадр с пальцем. Страница
// говорит, где стоят кнопка, поле и скрепка, прячет их на время записи и получает готовый файл.
let PEN=null                    // с приложением говорит одна запись, сколько бы раз раздел ни собирали
function recorderOf(app){
 if(PEN||!app?.caps?.includes?.('record'))return PEN
 let scene=null
 const say=(op,data)=>app.send('record',{op,...data})
 // Отправленное ждёт своего файла: номер записи — сообщение в ленте. Из чата к тому времени могли и выйти, поэтому файл берём
 // здесь, а чей он, говорит его имя.
 const owed=new Map(),pick=Object.assign(document.createElement('input'),{type:'file'})
 const give=(id,file)=>{
  const item=owed.get(id)
  owed.delete(id)
  item?.ready(file&&new File([file],item.round?'round.mp4':'voice.m4a',{type:item.round?'video/mp4':'audio/mp4'}))
 }
 const took=id=>say('took',{id})
 pick.onchange=()=>{
  const file=pick.files[0],id=parseInt(file?.name)
  pick.value=''
  if(file){give(id,file);took(id)}
 }
 app.on((type,data)=>{
  if(type!=='record')return
  const {t,id}=data||{}
  if(t==='lost')give(id)
  else if(t!=='file')scene?.(data||{})
  else if(owed.has(id)){say('pick',{id});pick.click()}
  else took(id)                 // файл уже здесь, а приложение ещё не знает
 })
 return PEN=({button,host,curtain,video,toggle,bin,onReady,onMode})=>{
  const compose=host.parentElement,part=name=>compose.querySelector('.'+name)
  // Место — по раскладке, а не по виду: нажатая кнопка набухает, и на экране она в этот миг больше себя.
  const box=el=>{const r=compose.getBoundingClientRect();return{x:r.left+el.offsetLeft,y:r.top+el.offsetTop,w:el.offsetWidth,h:el.offsetHeight}}
  const seat=()=>{
   const ref=compose.querySelector('.refSpace>.ref:not([hidden]) .refSource'),who=ref?.querySelector('strong'),name=who?.textContent,shot=ref?.querySelector('.refPic>canvas')
   // Стекло поля кончается у кнопки, а само поле продолжается под ней (foot.css). Нижняя строка — поле без плашки.
   const field=box(part('write')),high=field.h-(compose.querySelector('.refSpace')?.offsetHeight||0)
   if(!compose.classList.contains('isFull'))field.w=button.offsetLeft-6-part('write').offsetLeft
   return{video:video(),key:box(button),field,high,clip:box(part('plus')),
    quote:who?{name,text:ref.textContent.slice(name.length),tint:getComputedStyle(who).color,ink:getComputedStyle(ref).color,
      ...(shot?{shot:shot.toDataURL('image/jpeg',.85),round:shot.parentElement.matches('.isRound')}:{})}:null,
    accent:getComputedStyle(part('send')).backgroundColor,line:getComputedStyle(compose).getPropertyValue('--blue').trim(),
    day:/-day$/.test(compose.closest('.room')?.dataset.wallpaper||'')}
  }
  const watch=new ResizeObserver(()=>{if(curtain.isOn)say('place',seat())})
  watch.observe(compose)
  // Палец отпустили: сообщение встаёт в ленту сразу, файл приложение дописывает и отдаёт следом.
  const sent=d=>{
   curtain.show();onMode('idle',d.video)
   const from={rect:d.from&&new DOMRect(d.from.x,d.from.y,d.from.w,d.from.h)}
   const item=onReady(null,Number(d.seconds.toFixed(2)),!!d.video,from,d.video?d.shot:d.bars)
   if(item)owed.set(d.id,item)
   const {to,paint,ink,rides,move}=from,tell=()=>say('seen',{rides:!!rides,...(to?{to:{x:to.left,y:to.top,w:to.width,h:to.height},paint,ink}:{})})
   // Круг трогается вместе с лентой. Везёт её приложение — само и тронет; везёт страница — ждём её первого кадра.
   if(move)move.ready.then(tell,tell);else tell()
  }
  const free=()=>armKey(button,false)
  const hear=d=>{
   if(d.t==='tap'){free();toggle()}
   else if(d.t==='on'){free();curtain.hide();onMode('recording',d.video)}
   else if(d.t==='still')onMode('paused',video())
   else if(d.t==='quote')compose.querySelector('.refClose')?.click()
   else if(d.t==='sent')sent(d)
   else if(d.t==='off'){
    curtain.show();onMode('idle',video())
    const from=d.from&&new DOMRect(d.from.x,d.from.y,d.from.w,d.from.h)
    if(d.how==='cancel')bin(false,from)
    else if(d.how==='delete')bin(true)
   }
  }
  scene=hear
  for(const name of ['pointerup','pointercancel','lostpointercapture'])button.addEventListener(name,free)
  return{
   active:()=>curtain.isOn,
   press(){armKey(button,true);say('press',seat())},
   // Нажали без пальца: с клавиатуры, из VoiceOver. Щелчок после касания приложение отличит само.
   click:()=>say('start',seat()),
   cancel:()=>say('cancel'),
   rest(){},                    // о звонке и о том, что экран погас, приложение знает само
   destroy(){if(scene===hear)scene=null;watch.disconnect();if(curtain.isOn)say('drop')}
  }
 }
}

function instance(opts){
 const hooks=opts.hooks||{}
 const engine=()=>{try{return opts.engine?.()||null}catch{return null}}
 const phone=()=>{try{return opts.calls?.()||null}catch{return null}}
 const tell=(name,...a)=>{try{return hooks[name]?.(...a)}catch(e){console.warn('[team]',name,e)}}
 const hostEl=document.createElement('div')
 hostEl.id='ambarTeam';hostEl.dataset.open='0';hostEl.inert=true
 hostEl.style.setProperty('--corner',(Number(window.AmbarNative?.corner)||0)+'px')   // скругление экрана телефона
 const shadow=SHADOW=hostEl.attachShadow({mode:'open'})
 shadow.innerHTML='<style>'+STYLES+'</style><div class="tmBox"></div>'
 const box=shadow.querySelector('.tmBox')
 ;(opts.parent||document.body).append(hostEl)
 const life=new AbortController(),on=(el,ev,fn,o)=>el?.addEventListener(ev,fn,{...o,signal:life.signal})
 let shown=false,ui=null,wire=null,page='calls',unread=0,pick=!!opts.pick,want={},syncWait=0

 // ── отклик: одна точка на весь раздел ──
 // Не чаще раза в 40 мс. Успех, предупреждение и отказ не теряются: придут сразу за окном.
 // Страницы не видно — телефон молчит.
 let felt=-1e9,feltKind='',feltWait=0
 function feel(kind='selection',force){
  if(document.hidden)return
  const gap=performance.now()-felt
  if(gap<40){
   if(kind!==feltKind&&/^(?:success|warning|error)$/.test(kind)){clearTimeout(feltWait);feltWait=setTimeout(()=>feel(kind,force),41-gap)}
   return
  }
  felt=performance.now();feltKind=kind
  force===undefined?tell('haptic',kind):tell('haptic',kind,force)
 }
 FEEL=feel

 // ── что сейчас на экране: раздел, вкладка, чат ──
 // Говорим странице только о перемене: приложение на телефоне по этому решает, показывать ли уведомление.
 let seen={open:false,page:null,room:null},looking=false
 function look(none){
  const v=!none&&shown&&ui?ui.view():null,now={open:!none&&shown,page:v?v.page:null,room:v&&v.room||null}
  if(now.open===seen.open&&now.page===seen.page&&now.room===seen.room)return
  seen=now;tell('view',{...now})
 }
 const lookSoon=()=>{if(!looking){looking=true;queueMicrotask(()=>{looking=false;look()})}}

 // ── люди: карточка в чатах ↔ ключ звонка ──
 // У планшета операторов и у тех, кто остался только в журнале, карточки нет: им — местный номер.
 const locals=new Map()
 const local=key=>{let n=locals.get(key);if(!n){n='x'+(locals.size+1);locals.set(key,n)}return n}
 const idFor=r=>r.sid||local(String(r.key))
 const board=key=>String(key).startsWith('dev:')
 const roster=()=>engine()?.roster||[]
 const keyFor=id=>{const r=roster().find(r=>idFor(r)===id);return r?String(r.key):''}
 const idOf=key=>{const r=roster().find(r=>String(r.key)===key);return r?idFor(r):null}
 const log=()=>phone()?.log?.()||[]
 // device — планшет операторов: ему звонят, но не пишут. aside — человек вне списка контактов.
 function dress(users){
  const known=new Set(users.map(u=>u.id)),more=[]
  const add=(id,u)=>{if(!known.has(id)){known.add(id);more.push({id,inviteOnly:false,username:'',staffCode:'',online:false,lastSeen:0,extra:true,...u})}}
  for(const r of roster())if(board(r.key))add(idFor(r),{name:String(r.name||''),role:'op',label:'Общий планшет',device:true,online:r.online===true})
  for(const r of log()){
   const kind=r.key.split(':')[0]
   add(idFor(r),{name:r.name,role:kind==='star'?'star':kind==='drv'?'driver':'op',aside:true,...(board(r.key)?{label:'Общий планшет',device:true}:{})})
  }
  return [...users,...more]
 }
 function redress(){
  const users=wire?.last()?.users
  if(users)users.splice(0,users.length,...dress(users.filter(u=>!u.extra)))
 }

 // ── что раздел спрашивает у приложения ──
 const talking=()=>!!engine()?.call
 const covered=()=>!shown||phone()?.mode?.()==='call'
 const mark=(kind,id,yes)=>{
  const key=keyFor(id)
  if(!key||!phone()?.mark?.(kind,key,yes))throw Error('Нет связи')
 }
 const host={
  startTab:'calls',
  getCalls:()=>log().map(r=>({user:idFor(r),ts:r.ts,kind:r.video?'video':'audio',direction:r.dir,duration:r.talk,unread:r.fresh,
   result:r.result==='timeout'&&r.dir==='in'?'missed':['answered','cancelled','declined'].includes(r.result)?r.result:'other'})),
  getMissedCount:()=>phone()?.unread?.()||0,
  getFavorites:()=>(phone()?.favs?.()||[]).map(idOf).filter(Boolean),
  setFavorite:(id,yes)=>mark('fav',id,yes),
  getQuickCall:()=>{const k=phone()?.quick?.();return k?idOf(k):null},
  setQuickCall(id){const now=host.getQuickCall();if(id||now)mark('quick',id||now,!!id)},
  callsReady:()=>{const c=engine();return !c||!!(c.me||c.roster?.length)},
  micNotice:()=>phone()?.perm?.()||'',
  isCallActive:talking,
  resumeCall:()=>phone()?.resume?.(),
  canCall:(id,kind)=>!talking()&&tell('mayCall')!==false&&!!phone()?.can?.(keyFor(id),kind==='video'),
  canVideo:()=>true,
  onCall(id,kind){const key=keyFor(id);if(key)phone()?.dial(key,kind==='video')},
  haptic:feel,
  onView:lookSoon,
  onPick:kind=>tell('pick',kind),
  tray:trayOf(window.AmbarNative),recorder:recorderOf(window.AmbarNative),slide:slideOf(window.AmbarNative),
  rise:riseOf(window.AmbarNative),
  // Поле, выбранное из кода, клавиатуру не поднимает: ответ свайпом просит её у приложения отдельно.
  askKeys:()=>{if(window.AmbarNative?.caps?.includes?.('keys'))window.AmbarNative.send('keys')},
  leaveSection:()=>close(),
  isCovered:covered,
  onDenied:denied,
  onChange(x){page=x.page;journal()}
 }
 // Журнал на экране — пропущенные прочитаны: цифра на трубке гаснет.
 function journal(){
  if(ui&&wire.last()&&!covered()&&!document.hidden&&page==='calls'&&phone()?.unread?.()){phone().see();ui.refreshCalls()}
 }
 const sync=()=>{if(shown&&ui&&!document.hidden)wire.poke()}
 const syncSoon=()=>{clearTimeout(syncWait);syncWait=setTimeout(sync,450)}

 // ── экраны, которых в пакете нет: загрузка, сбой, закрытый доступ ──
 const topHtml=title=>'<div class="hubHead">'+CLOSE_KEY+'<h1>'+title+'</h1><span></span></div>'
 const heading=()=>topHtml(host.startTab==='contacts'?'Контакты':'Звонки')
 function skeleton(root){
  if(host.startTab==='chats')root.querySelector('.rows').innerHTML=grayRows(60)
  else root.querySelector('.hubPane').innerHTML=heading()+'<div class="scroll hubScroll reel">'+reelTop('<div class="find hubFind"></div>')+'<div class="hubRows">'+grayRows(52)+'</div></div>'
 }
 function trouble(root){
  const pic=typeof window.loadFail==='function'?window.loadFail():'<div class="blank">Не удалось загрузить</div>'
  const body='<div class="tmFail">'+pic+'<button class="cursor-interaction tmRetry" type="button" data-action="tmRetry">Попробовать ещё раз</button></div>'
  if(host.startTab==='chats')root.querySelector('.rows').innerHTML=body
  else root.querySelector('.hubPane').innerHTML=heading()+body
 }
 function cover(text,glyph){
  box.innerHTML='<div id="amt" aria-label="Связь"><div class="layout"><section class="hubPane">'+topHtml('Связь')+
   '<div class="blank tmCover">'+paintIcon(glyph,34)+'<span>'+plain(text)+'</span></div></section></div></div>'
 }
 function drop(){
  const old=ui
  ui=null
  old?.destroy()
  wire?.service.dispose()
  wire=null
 }
 // Сервер не признал человека. Водителя, у которого отвязали телефон, уводит сама страница.
 function denied(error){
  ui=null
  wire?.service.dispose();wire=null
  const to=want
  if(tell('denied',error.code||'',error)===true){close();want=to;return}   // страница войдёт заново и откроет то же
  if(error.code==='no_person')cover('Сначала выберите оператора','Headset')
  else cover(error.status===401?REOPEN:error.message,'LockKeyhole')
  look()
 }
 function build(){
  host.startTab=want.tab||(want.chat||want.user?'chats':'calls')
  page=host.startTab==='chats'?'inbox':host.startTab
  box.innerHTML='<div id="amt" aria-label="Связь"></div>'
  const root=box.firstChild
  const mine=wire=makeWire({api:()=>String(opts.api?.()||''),headers:()=>opts.headers?.()||{},awake:()=>shown,dress})
  ui=mountTeam(root,wire.service,host)
  rise?.anew()
  host.fitRoom=stretch(root.querySelector('main'))
  skeleton(root)
  ui.ready.then(()=>loaded(root,mine))
 }
 function loaded(root,mine){
  if(wire!==mine)return
  if(!wire.last()){trouble(root);return}
  go();journal()
 }
 function retry(){
  const root=box.firstChild,mine=wire
  if(!ui||wire.last())return
  skeleton(root)
  ui.refresh().catch(()=>{}).then(()=>loaded(root,mine))
 }
 // Вкладку нажали раньше, чем приехали данные: раздел собирается сразу на ней.
 function early(e){
  const tab=e.target.closest?.('.hubTab')?.dataset.tab
  if(!tab||!ui||wire.last()||tab===host.startTab)return
  e.stopPropagation()
  drop();want={tab};build()
 }
 box.addEventListener('click',early,{capture:true,signal:life.signal})
 // Куда просили открыть, помним, пока не приехали данные.
 function go(){
  if(!ui||!wire?.last())return
  const to=want
  want={}
  if(to.chat)ui.openChat(to.chat).catch(()=>{})
  else if(to.user)ui.openUser(to.user).catch(()=>{})
  else if(to.tab&&page!==(to.tab==='chats'?'inbox':to.tab))ui.openTab(to.tab).catch(()=>{})
 }

 // ── открыть, закрыть, назад ──
 const backKey=()=>window.Telegram?.WebApp?.BackButton
 function backShown(yes){
  const b=backKey()
  if(!b)return
  try{if(yes){b.onClick(stepBack);b.show()}else{b.offClick(stepBack);b.hide()}}catch{}
 }
 // «Назад» телеграма: сначала экран вызова, потом шаг внутри раздела, в корне — закрыть.
 function stepBack(){
  if(phone()?.mode?.()==='call'){phone().back();return true}
  if(!(ui&&ui.back()))close()
  return true
 }
 let isWarm=false,touched=0
 hostEl.addEventListener('pointerdown',()=>{touched=performance.now()},{capture:true,passive:true,signal:life.signal})
 function warm(ms){
  if(!isWarm)setTimeout(()=>{
   if(isWarm||!shown||life.signal.aborted)return
   if(performance.now()-touched<500)return warm(400)
   isWarm=true;warmTop()
  },ms)
 }
 // where — {chat}, {user} или {tab}; без него раздел открывается, где был.
 function open(where){
  if(where&&(where.chat||where.user||where.tab))want={...where}
  if(!shown){
   shown=true
   hostEl.dataset.open='1';hostEl.inert=false
   warm(600)
   rise?.own(true)
   document.documentElement.classList.add('team-open')
   tell('cover',true);backShown(true)
   if(!matchMedia('(prefers-reduced-motion: reduce)').matches)
    box.animate([{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],{duration:220,easing:'cubic-bezier(.16,.85,.25,1)'})
  }
  keyboard()
  if(pick)cover('Сначала выберите оператора','Headset')
  else if(!ui)build()
  else{redress();ui.refreshCalls();go();sync();ui.seen();ui.resume()}
  journal();look()
 }
 function close(){
  if(!shown)return
  shown=false;want={}
  ui?.pause()
  shadow.activeElement?.blur()
  hostEl.dataset.open='0';hostEl.inert=true
  rise?.own(false);host.rise?.forget()
  document.documentElement.classList.remove('team-open')
  backShown(false);tell('cover',false);look()
 }
 // Другой оператор на планшете, скрытый режим: прежний человек уходит со всем, что было на экране.
 function reset(){
  drop();box.replaceChildren();locals.clear()
  unread=0;tell('badge',0);look(true)
  if(shown)open()
 }
 function destroy(){
  close();drop();life.abort();clearTimeout(syncWait);clearTimeout(feltWait);clearInterval(beat)
  hostEl.remove();SHADOW=null;FEEL=()=>{};made=null   // число на кнопке остаётся: раздел закрыл скрытый режим, а не чтение
 }

 // ── события движка звонков: страница пересылает их все ──
 function event(t,d){
  if(t==='team'){
   unread=Math.max(0,Number(d?.unread)||0)
   tell('badge',unread)
   if(shown)sync()
   return
  }
  if(!ui)return
  if(t==='ready'||t==='roster'||t==='recent')redress()
  ui.refreshCalls()
  if(t==='ready'||t==='roster')syncSoon()
  if(t==='ready'||t==='recent')journal()
  if(t==='ended'||t==='failed')setTimeout(()=>{ui?.seen();ui?.resume();journal()},600)
 }

 // ── клавиатура ──
 // Слой всегда во всё окно: сжимается только экран внутри него и только пока человек печатает.
 // Клавиатура открыта — нижнего отступа нет. Высоту сравниваем с самой большой при этой ширине:
 // в телеграме короче становится само окно, а не только видимая часть (как в поддержке).
 const typing=a=>!!a&&(a.tagName==='TEXTAREA'||a.isContentEditable===true||
  a.tagName==='INPUT'&&!/^(?:button|checkbox|color|date|file|hidden|image|radio|range|reset|submit)$/i.test(a.type||''))
 let wide=0,tall=0
 function keyboard(e){
  if(!shown||rise)return
  const v=window.visualViewport,app=window.Telegram?.WebApp
  const busy=typing(e?.type==='focusout'?e.relatedTarget:shadow.activeElement)
  box.classList.toggle('typing',busy)
  box.classList.toggle('sheet',app?.isExpanded===false)
  if(v&&Math.abs(v.scale-1)>.01)return
  const seen=v?.height||window.innerHeight
  box.style.setProperty('--vh',Math.round(Math.min(seen,app?.viewportHeight||seen))+'px')
  box.style.setProperty('--vo',Math.round(v?.offsetTop||0)+'px')
  const high=busy?seen:Math.max(window.innerHeight,seen)
  if(wide!==window.innerWidth){wide=window.innerWidth;tall=0}
  tall=Math.max(tall,window.innerHeight,high)
  box.classList.toggle('kb',tall-high>120)
 }
 on(window.visualViewport,'resize',keyboard);on(window.visualViewport,'scroll',keyboard)
 on(window,'resize',keyboard)
 on(shadow,'focusin',keyboard);on(shadow,'focusout',keyboard)
 try{window.Telegram?.WebApp?.onEvent?.('viewportChanged',()=>keyboard())}catch{}
 const rise=window.AmbarNative?.caps?.includes?.('kb')?makeRise({hostEl,shadow,box,on,typing,app:window.AmbarNative,shown:()=>shown}):null
 if(rise&&host.rise)host.rise.ahead=rise.ahead

 // Эти кнопки работают и там, где пакета ещё нет или уже нет: загрузка, сбой, закрытый доступ.
 on(shadow,'click',e=>{
  const b=e.target.closest?.('[data-action=hubClose],[data-action=tmRetry],[data-action=micAccess]')
  if(!b)return
  e.stopPropagation()
  feel()
  if(b.dataset.action==='hubClose')close()
  else if(b.dataset.action==='tmRetry')retry()
  else phone()?.askMic?.()
 },{capture:true})
 on(document,'visibilitychange',()=>{if(!document.hidden)journal()})
 const beat=setInterval(sync,25000)

 return {
  el:hostEl,open,close,event,reset,destroy,
  back:stepBack,isOpen:()=>shown,unread:()=>unread,
  state(s){
   if(s&&'pick' in s&&!!s.pick!==pick){pick=!!s.pick;reset()}
  }
 }
}
