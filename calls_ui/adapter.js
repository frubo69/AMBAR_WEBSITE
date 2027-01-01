// Связка вида звонков (пакет AMBAR-Calls-UI) с действующим движком vendor/ambar-call.js.
// Сборка tools/build_calls_ui.py режет этот файл на три части по пометкам «//==[имя]» и ставит их
// на места ui/data.js, ui/actions.js и ui/start.js пакета. Всё, что рисует, — файлы пакета; здесь —
// откуда берутся люди, журнал и состояние звонка и куда уходят нажатия.
//
// Правила связки:
//   • состояние звонка — только из событий движка (страница пересылает их в API.event); вид сам
//     ничего не «соединяет» и не «завершает»: исходящий экран встаёт по событию calling, разговор —
//     по talking, конец — по ended / failed;
//   • нажатие зовёт ровно одно прежнее действие страницы (opts.hooks.*) и ничего не шлёт само;
//   • ключи движка (в них номера аккаунтов) в разметку не попадают: у людей местные номера;
//   • звуков здесь нет — трель, гудки и отбой играет движок.

//==[head]
const root=shadow.getElementById('ap27'), $=q=>root.querySelector(q), $$=q=>Array.from(root.querySelectorAll(q))
const C=PhoneCore
// Звуки эталона в приложение не идут: проигрыватель у движка один.
const T={play(){},stop(){},loop(){},enable(){},setRingtone(){}}
const dev=$('.device'),stage=$('.stage'),bg=$('.background'),box=$('.session'),layers=$('.layers')
const motionQuery=matchMedia('(prefers-reduced-motion: reduce)'),reduce={matches:motionQuery.matches},host=true
const hooks=opts.hooks||{}
const engine=()=>{try{return opts.engine?opts.engine():null}catch(e){return null}}
// Приложение STAR на айфоне: звонит оно само (см. конец vendor/ambar-call.js). Входящий там показывает
// система, кадры камеры — приложение под прозрачной страницей, а у голоса есть настоящий выбор, куда идти.
const NATIVE=!!(window.AmbarCall&&window.AmbarCall.native)
root.classList.toggle('native',NATIVE)
/*PKG:data*/
// Фразы быстрого ответа называет страница (её прежний список); ряд рассчитан на три.
if(Array.isArray(opts.replies))quickReply[['star','op','driver'].includes(opts.role)?opts.role:'star']=opts.replies.map(x=>String(x||'').trim()).filter(Boolean).slice(0,3)

// ── люди ────────────────────────────────────────────────────────────────────
// Местный номер человека — его место в people; ключ движка живёт только в памяти.
const people=[],idOf=new Map()
let order=[]                                   // номера людей ростера в порядке сервера
const ROLE={'AMBAR STAR':'star','старший':'star','оператор':'op','свой оператор':'op','планшет':'op','водитель':'driver','свой водитель':'driver'}
const DEVICE={'телефон':'phone','планшет':'tablet','компьютер':'pc'}
const roleOfKey=key=>{const k=String(key).split(':')[0];return k==='star'?'star':k==='op'||k==='dev'?'op':'driver'}
function personFor(key,name){
 key=String(key)
 let id=idOf.get(key)
 if(id==null){
  id=people.length;idOf.set(key,id)
  people.push({id,key,name:String(name||'Кто-то из команды'),role:roleOfKey(key),raw:'',group:'',district:'',pic:-1,device:'',devs:[],tg:false,online:false,pushAvailable:false,allowed:false,tablet:false,mine:false})
 }else if(name&&!people[id].allowed)people[id].name=String(name)
 return people[id]
}
function syncRoster(list){
 for(const p of people){p.allowed=false;p.online=false;p.tg=false;p.group='';p.mine=false;p.devs=[];p.device=''}
 order=[]
 for(const r of Array.isArray(list)?list:[]){
  if(!r||!r.key)continue
  const p=personFor(r.key,r.name)
  p.name=String(r.name||p.name);p.raw=String(r.role||'')
  p.role=ROLE[p.raw]||roleOfKey(r.key);p.tablet=p.raw==='планшет'
  p.mine=p.raw==='свой водитель'||p.raw==='свой оператор'
  p.group=p.raw==='свой водитель'?'mine':p.raw==='свой оператор'?'myop':p.tablet?'tablet':p.role
  p.district=String(r.where||'');p.online=r.online===true;p.tg=r.ring===true
  p.devs=(Array.isArray(r.devs)?r.devs:[]).filter(d=>d in DEVICE)
  p.device=p.tablet?'tablet':DEVICE[p.devs[0]]||''
  p.allowed=true
  if(!order.includes(p.id))order.push(p.id)
 }
}
const GROUPS={
 star:[['AMBAR STAR','star'],['Планшет','tablet'],['Операторы','op'],['Водители','driver']],
 op:[['Ваши водители','mine'],['Старшие','star'],['Планшет','tablet'],['Операторы','op'],['Водители','driver']],
 driver:[['Ваш оператор','myop'],['Старшие','star'],['Операторы','op'],['Водители','driver']]}
// Группа, которой у этой роли нет (планшет у водителя), уходит к своим по роли.
const groupOf=p=>GROUPS[role].some(g=>g[1]===p.group)?p.group:p.role
const roster=()=>GROUPS[role].map(([title,code])=>[title,order.filter(id=>groupOf(people[id])===code)])
const mineIds=()=>order.filter(id=>people[id].group==='mine')
// Показать можно любого известного человека (и того, кто остался только в журнале);
// позвонить — только тому, кто есть в ростере: остальным C.route отвечает «forbidden».
const allowed=id=>!!people[id]
const info=p=>p.tablet?'Общий планшет':(p.role==='star'?'Старший':labels[p.role])+(p.district?' · '+p.district:'')
const via=p=>({offline:'Не в сети',telegram:'Через Telegram',native:'На телефоне',forbidden:'Недоступен',online:'В приложении'+(role==='driver'||!p.devs.length?'':' · '+p.devs.join(', '))})[C.route(p)]
const initial=name=>Array.from(String(name||'').trim())[0]||''
function avatar(p,pres=true,badge=''){
 return `<span class="avatar initial" style="${avStyle(p.pic)}">${p.tablet?icon('Tablet'):esc(initial(p.name))}${staffBadge(p,badge)}${pres?`<i class="${C.route(p)}"></i>`:''}</span>`
}
// Блок «Ваш оператор» у водителя: первый в ростере со словом сервера «свой оператор».
function ownOperator(){
 const p=people[order.find(id=>people[id].group==='myop')]
 if(!p)return ''
 return '<div class="priority">'+btn('profile:'+p.id,avatar(p)+'<span><small>'+esc('Ваш оператор'+(p.district?' · '+p.district:''))+'</small><strong>'+esc(p.name)+'</strong></span>','priorityPeer','Профиль · '+p.name)+ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'priorityDial',21)+'</div>'
}

// ── состояние вида ──────────────────────────────────────────────────────────
// entry — «телефон закрыт»: под видом страница приложения, поверх неё видны только
// свёрнутый звонок и сам экран вызова.
let platform='tg',tablet=0,role=['star','op','driver'].includes(opts.role)?opts.role:'star',call=C.blank(),scene='',panel='',profile=null,tab='recent',onlyMiss=false,query='',problem='load',perm='',entry=true,shift=true,seq=0,rows=[],favorites=[],quick=null,selection=-1,showAudio=false,endState=null,flashText='',camPending=false,errCam=false,lockscreen=false,requestShown=false,headset=false,routeName='Телефон',corner='tr',pipCorner='br',scale=1,nowCall=0,labUse=false,routeTimer,holdTimer,noticeTimer,linkTimer,ackTimer,autoTimer,cameraTimer,answerTimer,quietUntil=0,scroll={list:0,tab:0},noMotion=false
const markScene=()=>{}
// Сфера входящего дышит в такт настоящей трели движка: два сигнала по 0,34 с
// (в 0 и в 0,54 с), раз в три секунды. Своего звука у вида нет.
const RING={id:'ring',ms:880,name:''}
const shapes={ring:[92,90,86,82,78,74,70,66,62,58,24,12,8,6,5,4,92,90,86,82,78,74,70,66,62,58]}
const activeTone=()=>RING
let ringStart=0

// Что движок сообщил о звонке. Экран показывает только это.
const E={ready:false,cam:false,facing:'user',rcam:false,rvideo:false,rmic:true,camOk:false,camKnown:false,canGrant:false,gave:false,quality:'',rejoin:false,safe:null,muted:false}
// Что о моей камере было сказано в прошлый раз (null — в этом звонке ещё не говорили). Отдельно
// от E.camOk: тот на каждом шаге сверяется с движком, а движок гасит камеру и снимает разрешение
// раньше, чем сообщает об этом, — к приходу слова «выключили» прежнего состояния там уже нет.
let camSaid=null
function resetFacts(){camSaid=null;E.cam=false;E.facing='user';E.rcam=false;E.rvideo=false;E.rmic=true;E.camOk=false;E.camKnown=false;E.canGrant=false;E.gave=false;E.quality='';E.rejoin=false;E.safe=null;E.muted=false}

// ── память устройства: прежние ключи, прежний смысл ─────────────────────────
const LS={fav:'ambar_call_fav',quick:'ambar_call_quick',seen:'ambar_call_seen'}
const lsGet=k=>{try{return localStorage.getItem(k)||''}catch(e){return ''}}
const lsSet=(k,v)=>{try{if(v)localStorage.setItem(k,v);else localStorage.removeItem(k)}catch(e){}}
let seenAt=lsGet(LS.seen)
const rowById=new Map()
const stamp=s=>Date.parse(s)||0
// «Прочитано» — отметка времени, как и раньше: пропущенный новее отметки считается новым.
const seen={
 has(id){const r=rowById.get(id);return !r||(!!seenAt&&stamp(r.at)<=stamp(seenAt))},
 add(id){const r=rowById.get(id);if(r&&(!seenAt||stamp(r.at)>stamp(seenAt))){seenAt=r.at;lsSet(LS.seen,seenAt);badgeSoon()}},
 clear(){}}
let favKeys=[],quickKey='',marksOn=false
function loadMarks(){
 if(role!=='star'){favorites=[];quick=null;return}
 try{const a=JSON.parse(lsGet(LS.fav)||'[]');favKeys=Array.isArray(a)?a.map(String):[]}catch(e){favKeys=[]}
 quickKey=lsGet(LS.quick)
 const inRoster=k=>{const id=idOf.get(k);return id!=null&&people[id].allowed?id:null}
 favorites=favKeys.map(inRoster).filter(id=>id!=null)
 quick=quickKey?inRoster(quickKey):null
 marksOn=true
}
// Избранное и быстрый вызов правит вид пакета (favorites, quick); сюда — запись на устройство.
// Ключи людей, которых сейчас нет в ростере, остаются как были.
function saveMarks(){
 if(role!=='star'||!marksOn||!E.ready)return
 const now=favorites.map(id=>people[id]&&people[id].key).filter(Boolean)
 const away=favKeys.filter(k=>{const id=idOf.get(k);return id==null||!people[id].allowed})
 const next=[...now,...away.filter(k=>!now.includes(k))]
 if(JSON.stringify(next)!==JSON.stringify(favKeys)){favKeys=next;lsSet(LS.fav,JSON.stringify(favKeys))}
 const qPerson=quick!=null?people[quick]:null,qAway=quickKey&&(idOf.get(quickKey)==null||!people[idOf.get(quickKey)].allowed)
 const q=qPerson?qPerson.key:qAway?quickKey:''
 if(q!==quickKey){quickKey=q;lsSet(LS.quick,quickKey)}
}
function remember(){saveMarks();badgeSoon()}
let badgeWait=false,badgeLast=-1
function badgeSoon(){
 if(badgeWait)return
 badgeWait=true
 queueMicrotask(()=>{badgeWait=false;const n=C.unread(rows,seen).length
  if(n!==badgeLast){badgeLast=n;try{hooks.badge&&hooks.badge(n)}catch(e){}}})
}

// ── журнал ──────────────────────────────────────────────────────────────────
const MONTHS=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
function dayLabel(ms){
 if(!ms)return ''
 const d=new Date(ms),t=new Date()
 const n=Math.round((new Date(t.getFullYear(),t.getMonth(),t.getDate())-new Date(d.getFullYear(),d.getMonth(),d.getDate()))/864e5)
 return n===0?'Сегодня':n===1?'Вчера':d.getDate()+' '+MONTHS[d.getMonth()]
}
const two=n=>String(n).padStart(2,'0')
function syncRecent(list){
 rows=[];rowById.clear()
 for(const r of Array.isArray(list)?list:[]){
  if(!r||!r.key)continue
  const p=personFor(r.key,r.who),at=String(r.at||''),ms=stamp(at),talk=Math.max(0,Math.round(Number(r.talk)||0)),out=String(r.outcome||'')
  const result=talk>0?'answered':out==='no_answer'?'timeout':out==='rejected'?'declined':out==='cancelled'||out==='hangup'?'cancelled':out==='link'?'broken':'failed'
  const d=new Date(ms)
  const row={id:at+'|'+p.id+'|'+r.dir,at,seq:ms,key:p.id,dir:r.dir==='out'?'out':'in',result,duration:talk,time:ms?two(d.getHours())+':'+two(d.getMinutes()):'',day:dayLabel(ms),kind:'audio',video:r.video===true,sid:String(r.sid||'')}
  if(rowById.has(row.id))continue
  rowById.set(row.id,row);rows.push(row)
 }
}

// ── вибрация: одна точка страницы, один отклик на касание ───────────────────
const HAP={selection:1,light:2,medium:3,success:4,warning:5,error:6}
let hapKind='',hapWait=false
function haptic(type='selection'){
 if((HAP[type]||0)>(HAP[hapKind]||0))hapKind=type
 if(hapWait)return
 hapWait=true
 queueMicrotask(()=>{hapWait=false;const k=hapKind;hapKind='';try{hooks.haptic&&hooks.haptic(k)}catch(e){}})
}

// ── настоящие кадры камеры ──────────────────────────────────────────────────
// Два элемента на весь сеанс. Отрисовка звонка заново собирает разметку, а кадры
// переезжают в новые места целыми: дорожки и воспроизведение анимации переживают.
const park=$('.vpark')
function mkVideo(){
 const v=document.createElement('video')
 v.muted=true;v.autoplay=true;v.playsInline=true;v.disablePictureInPicture=true
 v.setAttribute('muted','');v.setAttribute('playsinline','');v.setAttribute('autoplay','')
 return v
}
const vLocal=mkVideo(),vPeer=mkVideo()
park.append(vLocal,vPeer)
function place(v,slot){
 if(v.parentNode===slot)return
 if(slot.moveBefore&&v.isConnected&&slot.isConnected){try{slot.moveBefore(v,null)}catch(e){slot.appendChild(v)}}
 else slot.appendChild(v)
 if(v.srcObject&&v.paused)v.play().catch(()=>{})
}
function parkStreams(){place(vLocal,park);place(vPeer,park)}
function mountStreams(){
 for(const [kind,v] of [['local',vLocal],['peer',vPeer]]){
  const slot=root.querySelector('.stream[data-camera="'+kind+'"] .vslot')
  place(v,slot||park)
 }
}
function setStream(v,stream){
 if(v.srcObject===stream)return
 try{v.srcObject=stream||null}catch(e){}
 if(stream)v.play().catch(()=>{})
}
function cameraPhoto(local,small=false){
 const rear=local&&call.back
 return `<div data-camera="${local?'local':'peer'}" class="stream ${rear?'localRear rear':'front'}${small?' inset':''}"><div class="vslot"></div>${local&&small&&call.cam&&call.link!=='lost'?'<span class="camDot" role="img" aria-label="Ваша камера включена"></span>':''}</div>`
}

// ── уровни голоса — из соединения, а не из синуса ───────────────────────────
// Опрос идёт только пока рисуется сфера; данных нет — волна спокойная.
const lv={me:0,peer:0,at:0,busy:false}
const loud=v=>Number.isFinite(v)&&v>0?Math.min(1,Math.sqrt(v)*1.35):0
function voiceLevels(talking){
 if(!talking){lv.me=lv.peer=0;return [0,0]}
 const now=performance.now(),CALL=engine()
 if(!lv.busy&&now-lv.at>=125&&CALL&&CALL.levels){
  lv.busy=true;lv.at=now
  let wait
  try{wait=CALL.levels()}catch(e){wait=null}
  Promise.resolve(wait).then(x=>{lv.busy=false;if(x){lv.me=loud(x.me);lv.peer=loud(x.peer)}},()=>{lv.busy=false})
 }
 return C.levels(call,lv.me,lv.peer)
}

// ── микрофон и камера: слова и галочки листа доступа ────────────────────────
const micHave=()=>{const c=engine();return !!(c&&c.micGranted&&c.micGranted())}
const camHave=()=>{const c=engine();return !!(c&&c.camGranted&&c.camGranted())}
const micWord=()=>micHave()?'Разрешён':perm==='denied'?'В настройках':'Разрешить'
const camWord=()=>camHave()?'Разрешена':'При включении'
function permSync(){
 if(perm==='denied'&&!micHave())return
 perm=E.ready&&!micHave()?'permissions':''
}

// ── микрофон и вспышка: через прежние действия страницы ─────────────────────
function engineMute(on){
 let r=on
 try{if(hooks.mute)r=hooks.mute(!!on)}catch(e){}
 E.muted=!!r
 return E.muted
}
let torchOn=false,torchStep=0,torchSaid=0
const noTorch=()=>{if(performance.now()-torchSaid>1500){torchSaid=performance.now();notify('На этой камере вспышки нет')}torchOff();return 0}
function torchOff(){
 if(!torchOn)return
 torchOn=false;torchStep=0
 try{Promise.resolve(hooks.torch&&hooks.torch(false)).catch(()=>{})}catch(e){}
}
function engineTorch(level){
 const CALL=engine(),want=level>0
 if(want&&!(CALL&&CALL.torchOk&&CALL.torchOk()))return noTorch()
 if(NATIVE){
  // Яркость вспышки в приложении плавная: шлём каждый новый процент, но не каждое движение пальца.
  const step=Math.round(level)
  if(step!==torchStep&&CALL)CALL.torchLevel(step/100)
  torchOn=want;torchStep=step
  return step
 }
 let track=null
 try{track=CALL&&CALL.torchTrack?CALL.torchTrack():null}catch(e){}
 const dim=!!(window.AmbarTorch&&track&&AmbarTorch.dimmable(track))
 if(want!==torchOn){
  torchOn=want;if(!want)torchStep=0
  let run
  try{run=hooks.torch&&hooks.torch(want)}catch(e){run=Promise.reject(e)}
  Promise.resolve(run).catch(()=>{
   if(!want)return
   torchOn=false;torchStep=0
   if(call.id&&call.torch){call={...call,torch:false,torchLevel:0};renderCall()}
  })
 }
 if(want&&dim){
  // Ступени — общие со сканером (vendor/ambar-torch.js); без них свет только «горит / не горит».
  const step=Math.max(1,Math.min(AmbarTorch.STEPS,Math.round(level/100*AmbarTorch.STEPS)))
  if(step!==torchStep){torchStep=step;try{AmbarTorch.set(step,{track:()=>{const c=engine();return c&&c.torchTrack?c.torchTrack():null},hap:()=>{}})}catch(e){}}
 }
 return want?(dim?level:100):0
}

// ── куда идёт голос ─────────────────────────────────────────────────────────
// Список есть только в приложении на айфоне. В телеграме и в браузере звук ведёт сама система: выбирать
// не из чего, и кнопки нет. Ключи — как в пакете: «Телефон» (у уха), «Динамик»; наушники и машина — d0, d1…
let outputs=[]
const outNow=()=>outputs.find(o=>o.key===routeName)||outputs[0]
const outIcon=o=>!o||o.kind==='receiver'?'Earpiece':o.kind==='speaker'?'Volume2':o.kind==='car'?'CarFront':/pods/i.test(o.name)?'Pods':'Headphones'
const routeI=()=>{const o=outNow();return !o||o.kind==='receiver'?'Volume2':o.kind==='speaker'?'Loudspeaker':outIcon(o)}
const routeChoices=()=>outputs.map(o=>[o.key,o.kind==='receiver'?'iPhone':o.kind==='speaker'?'Динамик':o.name,outIcon(o)])
function routeButtonLabel(){
 const o=outNow()
 return headset?'Выбрать устройство · '+(!o||o.kind==='receiver'?'iPhone':o.kind==='speaker'?'Динамик':o.name):routeName==='Телефон'?'Включить громкую связь':'Выключить громкую связь'
}
function syncRoute(r){
 let n=0
 const was=outputs.map(o=>o.id).join('|'),old=routeName
 outputs=(r&&Array.isArray(r.list)?r.list:[]).filter(x=>x&&x.id).slice(0,4).map(x=>{
  const kind=String(x.kind||'')
  return {id:String(x.id),kind,name:String(x.name||'Наушники'),key:kind==='receiver'?'Телефон':kind==='speaker'?'Динамик':'d'+n++}
 })
 if(outputs.length<2)outputs=[]
 headset=outputs.some(o=>o.kind!=='receiver'&&o.kind!=='speaker')
 const o=outputs.find(o=>o.id===String(r&&r.id||''))
 routeName=o?o.key:'Телефон'
 if(!call.id||call.mini||call.phase==='ring')return
 if(was!==outputs.map(o=>o.id).join('|')||!$('.deck [data-a=route]'))renderCall()
 else if(old!==routeName){updateOutputButton();if($('.deck.routing'))collapseOutputs();else glideControl('route')}
}
function engineRoute(key){
 const c=engine(),o=outputs.find(o=>o.key===key)
 if(!o||!c||!c.setRoute)return
 routeName=key
 c.setRoute(o.id)
}

// ── кадры в приложении ──────────────────────────────────────────────────────
// Приложение кладёт их под страницу ровно туда, где в браузере стоит <video>. Пока видео на экране, места
// сверяются каждый кадр: окошко возят пальцем, экран складывают, панель раскрывают — картинка идёт следом.
let paneRaf=0,paneWas='',shadeWas=null
const px=v=>Math.round(v*10)/10
function paneOf(kind){
 const el=root.querySelector('.stream[data-camera="'+kind+'"]')
 if(!el||!(kind==='local'?call.cam:call.remote))return null
 const r=el.getBoundingClientRect()
 if(r.width<2||r.height<2)return null
 const edge=el.closest('.floatpip,.tinyvideo'),css=getComputedStyle(edge||el).borderTopLeftRadius,k=el.offsetWidth?r.width/el.offsetWidth:1
 const out={x:px(r.left),y:px(r.top),w:px(r.width),h:px(r.height),r:px(/%/.test(css)?Math.min(r.width,r.height)*parseFloat(css)/100:(parseFloat(css)||0)*k)}
 // Свёрнутый звонок — окошко над страницей: под ней его не было бы видно.
 if(edge&&edge.matches('.tinyvideo'))out.over=true
 if(kind==='local')out.mirror=!call.back
 return out
}
function paneSync(){
 if(!NATIVE)return
 cancelAnimationFrame(paneRaf)
 const on=videoOn(),wide=on&&!call.mini
 const peer=on?paneOf('peer'):null,local=on?paneOf('local'):null
 const next={peer,local,top:peer&&local&&peer.w*peer.h<local.w*local.h?'peer':'local'},key=JSON.stringify(next)
 const shade=box.querySelector('.shade'),moved=key!==paneWas
 if(moved||shade!==shadeWas){
  shadeWas=shade
  // Тень у края кадра рисует страница, и на окошке второй камеры ей не место: вырезаем его из тени.
  const small=wide&&peer&&local?next[next.top]:null
  if(shade){
   const at=shade.getBoundingClientRect(),r=small&&small.r,arc=small&&'a'+r+' '+r+' 0 0 1 '
   shade.style.clipPath=!small?'':'path(evenodd,"M0 0H'+px(at.width)+'V'+px(at.height)+'H0ZM'+px(small.x-at.left+r)+' '+px(small.y-at.top)
    +'h'+px(small.w-2*r)+arc+r+' '+r+'v'+px(small.h-2*r)+arc+-r+' '+r+'h'+px(2*r-small.w)+arc+-r+' '+-r+'v'+px(2*r-small.h)+arc+r+' '+-r+'Z")'
  }
 }
 if(moved){
  paneWas=key
  const c=engine()
  if(c&&c.layout)c.layout(next)
 }
 root.classList.toggle('clear',wide)
 document.documentElement.classList.toggle('ambar-video',wide)
 if(on)paneRaf=requestAnimationFrame(paneSync)
}
if(NATIVE&&!document.getElementById('ambarVideoCss')){
 const st=document.createElement('style')
 st.id='ambarVideoCss'
 st.textContent='html.ambar-video,html.ambar-video body{background:none!important}'
  +'html.ambar-video body>:not(#ambarCalls){visibility:hidden!important;opacity:0!important;transition:none!important}'
  +'html.ambar-video::before,html.ambar-video::after,html.ambar-video body::before,html.ambar-video body::after{display:none!important}'
 document.head.appendChild(st)
}

//==[control]
// ── управление: на месте ui/actions.js пакета ─────────────────────────────────
function cancelPending(){
 for(let t of [autoTimer,linkTimer,answerTimer,ackTimer,cameraTimer,holdTimer,routeTimer])clearTimeout(t)
 notify('');camPending=requestShown=errCam=lockscreen=false
}
const engineCall=()=>{const c=engine();return c&&c.call?c.call:null}
function beginCall(p,dir,video,way){
 cancelPending();endState=null;nowCall=++seq
 call={...C.blank(),role,id:nowCall,peer:p,requested:!!video,dir,phase:dir==='in'?'ring':'dial',grant:role!=='driver'||p.role==='star',via:way||null}
 corner='tr';pipCorner='br';lv.me=lv.peer=0
 resetFacts();factsFromEngine()
}
function factsFromEngine(){
 const c=engine()
 if(!c)return
 try{
  E.camOk=!!(c.camAllowed&&c.camAllowed());E.camKnown=E.camOk;E.canGrant=!!(c.canGrantCam&&c.canGrantCam())
  E.cam=!!(c.camLive&&c.camLive());E.facing=c.facing==='environment'?'environment':'user'
  E.quality=c.quality||'';E.safe=Array.isArray(c.safety)?c.safety:null
 }catch(e){}
}
// Пока движок связь не измерил, полоски серые: «хорошей» её до замера не называем.
function qualityMark(){
 const wait=E.quality?'':'wait'
 if(dev.dataset.q===wait)return
 dev.dataset.q=wait
 for(const el of $$('.signal.ok'))el.setAttribute('aria-label',wait?'Связь измеряется':'Хорошая связь')
}
// Своя камера. Слово о ней сервер присылает с ответом на звонок; до него на кнопке то же
// правило, что у сервера по умолчанию: заперта только камера водителя в разговоре с оператором.
const camFree=()=>E.camKnown?E.camOk:role!=='driver'||!!(call.peer&&call.peer.role==='star')
// Привести call к тому, что сказал движок. Перерисовка — только если что-то и правда сменилось
// (или force: сменилась сама стадия звонка).
function syncCall(force){
 if(!call.id)return
 const on=call.phase==='live'
 const cam=on&&E.cam,remote=on&&E.rcam&&E.rvideo,back=cam&&E.facing==='environment'
 const lit=cam&&back&&!call.mini&&call.torch
 const c=engine()
 if(c&&c.camAllowed)E.camOk=!!c.camAllowed()
 const next={...call,cam,remote,back,grant:camFree(),quiet:on&&!E.rmic,muted:E.muted,
  link:!on?'ok':E.rejoin?'lost':E.quality==='weak'||E.quality==='bad'?'weak':'ok',
  swap:call.swap&&cam&&remote,torch:lit,torchLevel:lit?call.torchLevel:0,light:cam&&!back&&!call.mini?call.light:0,
  keys:on&&!E.rejoin&&Array.isArray(E.safe)&&E.safe.length===4&&E.safe.every(x=>typeof x==='string'&&x.trim())?E.safe.slice():null}
 // Смайлики движок считает из ключей уже установленного защищённого соединения и только
 // для этого звонка; нет их (связь собирается заново, звонок сменился) — нет и подписи.
 next.e2eeActive=!!next.keys
 const video=next.cam!==call.cam||next.remote!==call.remote
 const same=!video&&next.back===call.back&&next.grant===call.grant&&next.quiet===call.quiet&&next.muted===call.muted&&next.link===call.link&&next.swap===call.swap&&String(next.keys)===String(call.keys)
 call=next
 qualityMark()
 if(!call.torch)torchOff()
 if(same&&!force)return
 if(video&&panel&&panel!=='keys')openPanel('')
 renderCall(video?'video':'')
}

// Исходящий. Нажатие — одна просьба движку; экран набора встанет по его «calling».
let pendingDial=null,dialGuard=0
function start(id,video=false){
 const p=people[id]
 if(!p)return
 if(call.id||engineCall()){notify('Вы уже в разговоре');return}
 if(perm==='denied'&&!micHave()){openPanel('permissions');return}
 if(C.route(p)==='forbidden'){notify('Этому человеку звонить нельзя');return}
 if(video&&!C.canVideo(role,p))return
 if(performance.now()<dialGuard)return
 dialGuard=performance.now()+6000
 pendingDial={id,video:!!video,source:takeContactPhoto(id)}
 if(panel)openPanel('')
 try{hooks.dial&&hooks.dial(p.key,!!video)}catch(e){pendingDial=null;dialGuard=0}
}
function onCalling(d){
 const pd=pendingDial;pendingDial=null;dialGuard=0
 const p=pd&&people[pd.id]?people[pd.id]:personByName(d.peer,'')
 if(call.id)return
 beginCall(p,'out',!!d.video,d.note?'telegram':'online')
 openPanel('');renderBase();renderCall(pd&&pd.source?'poster':'new')
 if(pd&&pd.source)dialFromProfile(pd.source)
}
// Входящий: движок называет звонящего именем и видом (star / op / drv / dev).
function personByName(name,kind){
 name=String(name||'')
 const want=kind==='star'?'star':kind==='op'||kind==='dev'?'op':kind==='drv'?'driver':''
 const hit=order.map(id=>people[id]).filter(p=>p.name===name)
 return hit.find(p=>!want||p.role===want)||hit[0]||personFor((kind||'name')+'~'+name,name)
}
function callerOf(d){
 const p=personByName(d.peer,d.kind)
 if(!p.allowed&&d.kind){p.role=d.kind==='star'?'star':d.kind==='drv'?'driver':'op';p.tablet=d.kind==='dev'}
 return p
}
function onRing(d){
 // В приложении входящий показывает система — и поверх замка, и поверх нас. Второй экран ни к чему.
 if(call.id||NATIVE)return
 beginCall(callerOf(d),'in',!!d.video,null)
 ringStart=performance.now()
 openPanel('');renderCall('new')
}
function accept(){
 if(call.phase!=='ring')return
 const settle=awaitConnection()
 call={...call,phase:'joining'}
 lockscreen=false;openPanel('');renderCall();settle?.();haptic('success')
 try{hooks.accept&&hooks.accept()}catch(e){}
 reconcile()
}
let lastReply=''
// Отклонить — одно прежнее действие, со словом или без. Слово приписывается итогу,
// только если его было кому передать (связь с сервером открыта).
function decline(text){
 if(call.phase!=='ring')return
 const c=engine(),open=!!(c&&c.ws&&c.ws.readyState===1)
 lastReply=text&&open?'Ответ · '+text:''
 try{hooks.reject&&hooks.reject(text||'')}catch(e){}
 if(call.id&&!engineCall())finish('declined',lastReply)
}
function hangup(){
 if(!call.id)return
 const was=live()
 try{hooks.hangup&&hooks.hangup()}catch(e){}
 if(call.id&&!engineCall())finish(was?'finished':'cancelled')
}
function onTalking(){
 // Ответили на системном экране: у страницы звонок начинается сразу с разговора.
 const taken=NATIVE&&!call.id?engineCall():null
 if(taken){beginCall(callerOf(taken),taken.dir==='out'?'out':'in',!!taken.video,null);openPanel('');renderBase()}
 if(!call.id||live())return
 const before=!taken&&call.dir==='out'?rememberDialControls():null
 if(call.phase==='ring')openPanel('')
 factsFromEngine()
 // Кому можно включать камеру водителя, сервер скажет отдельным пакетом сразу следом.
 E.muted=false;E.canGrant=false;E.gave=false
 // Страницу могли разбудить посреди разговора: время идёт от ответа, а не от пробуждения.
 const ec=engineCall()
 call={...call,phase:'live',connectedAt:ec&&ec.since||Date.now(),muted:false}
 syncCall(true)
 connectControls(before)
 if(taken)animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
 tickOn()
}
// Конец звонка: итог из пакета на месте экрана вызова. Журнал пришлёт сервер, тон сыграл движок.
// От звонка остаётся только то, что нужно показать: человек, причина, длительность и
// последнее состояние сферы — она дорисовывает тот же рисунок и затихает.
function summaryOf(p,type,time,reply){
 const same=call.id&&resonance.id===call.id
 return {p,reason:type,time,reply,auto:!reduce.matches&&['finished','declined','cancelled'].includes(type),
  started:performance.now(),last:same?resonance.t:null,energy:same?resonance.energy:.45,mix:call.phase==='ring'?1:0}
}
function finish(type,reply=''){
 if(!call.id)return
 const p=call.peer,duration=live()?Math.max(1,Math.floor((Date.now()-call.connectedAt)/1000)):0
 const hidden=call.mini,summary=summaryOf(p,type,duration?clock(duration):'',reply)
 cancelPending();haptic('light');tickOff();torchOn=false;torchStep=0
 call=C.blank();resetFacts();lastReply='';pendingDial=null;dialGuard=0
 setStream(vLocal,null);setStream(vPeer,null)
 openPanel('')
 // Свёрнутый звонок кончается без захвата страницы: окно и полоса уходят, итог — строкой.
 if(hidden){renderBase();renderCall();notify(p.name+' · '+reason[type]);return}
 endState=summary
 renderBase();renderCall('settle')
}
// Звонок снят без итога: входящий, который отменили или сняли на другом устройстве.
function dropCall(){
 if(!call.id)return
 cancelPending();tickOff();torchOn=false;torchStep=0
 call=C.blank();resetFacts();lastReply=''
 setStream(vLocal,null);setStream(vPeer,null)
 openPanel('');renderBase();renderCall()
}
// «Готово», автовозврат и «назад»: итог уходит своим слоем за 215 мс, под ним — раздел,
// где человек был; список, фильтр и поиск не трогаются.
function closeEnd(){
 if(!endState)return
 const layer=box.firstElementChild
 endState=null;clearTimeout(autoTimer)
 if(layer&&!reduce.matches){
  const b=box.getBoundingClientRect(),a=stage.getBoundingClientRect()
  layer.inert=true;layer.setAttribute('aria-hidden','true')
  layer.className='full resultExit'
  const still=layer.querySelector('.voiceArt');if(still)still.className='stillArt'
  layer.style.left=(b.left-a.left)/scale+'px'
  layer.style.zIndex='6';layer.style.pointerEvents='none'
  layer.querySelectorAll('button').forEach(k=>{k.removeAttribute('data-a');k.disabled=true})
  stage.append(layer)
  const gone=()=>{layer.remove();coverSync()}
  const exit=animate(layer,[{opacity:1,transform:'none'},{opacity:0,transform:'scale(.975) translateY(8px)'}],215)
  if(exit)exit.finished.then(gone,gone);else gone()
 }
 renderCall()
}
function onEnded(d){
 const why=String(d&&d.why||''),say=String(d&&d.say||'')
 if(!call.id){pendingDial=null;dialGuard=0;return}
 const ringing=call.phase==='ring',on=live()
 if(why==='declined'){finish('declined',lastReply);return}
 if(ringing||why==='cancel'){dropCall();return}
 if(why==='hangup'||why==='end')finish(on?'finished':'cancelled')
 else if(why==='no_answer')finish('timeout')
 else if(why==='rejected')finish('declined',say?'Ответ · '+say:'')
 else if(why==='cancelled')finish(on?'finished':'cancelled')
 else if(why==='link')finish('broken')
 else finish(on?'finished':'failed')
}
function onFailed(d){
 const why=String(d&&d.why||'')
 if(d&&d.keep){notify('Вы уже в разговоре');pendingDial=null;dialGuard=0;return}
 const type=why==='busy_them'?'busy':why==='offline'?'offline':why==='not_allowed'?'forbidden':'failed'
 const pd=pendingDial;pendingDial=null;dialGuard=0
 if(call.id){finish(type);return}
 const p=pd&&people[pd.id]
 if(!p){notify(reason[type]);return}
 // Набор не начался: экрана вызова не было, итог встаёт сам (или на место прежнего итога).
 const had=!!box.querySelector('.full')
 cancelPending();haptic('light')
 openPanel('');endState=summaryOf(p,type,'','')
 renderBase();renderCall('settle')
 if(!had)animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
}
// Экран и движок разошлись (вкладку будили, связь переподнялась) — верим движку.
function reconcile(){
 const ec=engineCall()
 if(call.id&&!ec){if(call.phase==='ring')dropCall();else finish(live()?'finished':'failed')}
}
function toggleMini(value){
 if(!call.id||call.phase==='ring')return
 openPanel('');act('mini',value)
 if(!call.torch)torchOff()
 syncContact()
 renderCall(value?'mini':'resume')
}
function camAction(){
 if(!live())return
 if(!call.grant){pulseCameraLock();return}
 errCam=false;camWant=!call.cam
 const want=camWant,id=call.id
 let wait=null
 try{wait=hooks.camera&&hooks.camera(want)}catch(e){}
 // Об отказе системы движок молчит: камеру просили, он закончил, а она не горит — не дали.
 if(want&&wait&&typeof wait.then==='function')wait.then(()=>{},()=>{}).then(()=>{
  if(call.id!==id||camWant!==true)return
  const c=engine()
  if(c&&c.camLive&&!c.camLive()){camWant=null;errCam=true;syncCall(true)}
 })
}
let camWant=null
// Камеру водителя старший и оператор включают и выключают сами — как раньше.
const driverCamNext=()=>!(E.gave&&E.rcam)
function driverCam(){
 openPanel('')
 if(!hasDriverControl()||!live())return
 const on=driverCamNext()
 E.gave=on;camPending=on&&!E.rcam
 clearTimeout(cameraTimer)
 if(camPending)cameraTimer=setTimeout(()=>{if(camPending){camPending=false;renderCall()}},12000)
 try{hooks.grantCam&&hooks.grantCam(on)}catch(e){}
 notify(on?'Включаем камеру водителя':'Камера водителя выключена')
 renderCall()
}
// Смена камеры: значок поворачивается сразу, кадр и свет меняются, когда камера и правда сменилась.
let turning=false
function flipVideoLens(){
 if(!live()||!call.cam||call.mini||turning)return
 if(panel)openPanel('')
 const lens=box.querySelector('.flipLens')
 if(!lens)return
 releaseLight(true);torchOff()
 const arrow=lens.querySelector('svg')
 for(const motion of arrow.getAnimations?.()||[])motion.cancel()
 animate(arrow,[{transform:'rotate(-180deg)'},{transform:'rotate(-65deg) scale(.83)',offset:.4},{transform:'rotate(0)'}],310,'cubic-bezier(.27,.65,.25,1)')
 turning=true
 const done=()=>{turning=false;factsFromEngine();lensApply()}
 let run
 try{run=hooks.flip&&hooks.flip()}catch(e){run=null}
 Promise.resolve(run).then(done,done)
}
function lensApply(){
 if(!live())return
 const back=E.cam&&E.facing==='environment'
 call={...call,back,torch:false,torchLevel:0,light:0}
 const local=box.querySelector('.stream[data-camera="local"]'),lens=box.querySelector('.flipLens'),light=box.querySelector('.lightKey')
 if(!E.cam||!local||!lens||!light){syncCall(true);return}
 local.classList.toggle('rear',back);local.classList.toggle('front',!back);local.classList.toggle('localRear',back)
 lens.setAttribute('aria-label',flipLabel())
 light.classList.toggle('rearKey',back)
 light.querySelector('.sun').innerHTML=icon(back?'Flashlight':'Sun',22)
 updateLight(light,0)
 const lamp=box.querySelector('.lamp')
 lamp.style.setProperty('--power',0);lamp.style.setProperty('--reach','9px')
 animate(local.firstElementChild,[{opacity:.52},{opacity:1}],185)
 animate(light.querySelector('svg'),[{opacity:.4,transform:'scale(.72)'},{opacity:1,transform:'none'}],210)
}
function warm(){
 openPanel('')
 let run
 try{run=hooks.warm&&hooks.warm()}catch(e){run=null}
 const after=()=>{permSync();if(!entry)renderBase()}
 Promise.resolve(run).then(after,after)
}

// ── телефон открыт / закрыт ─────────────────────────────────────────────────
let coverWas=''
function coverSync(){
 root.classList.toggle('closed',entry)
 const full=!!(call.id&&!call.mini||endState||stage.querySelector('.resultExit'))
 const mode=full?'call':entry?(call.id?'bar':'off'):'page'
 hostEl.dataset.mode=mode
 if(mode!==coverWas){coverWas=mode;try{hooks.cover&&hooks.cover(mode)}catch(e){}}
 paneSync()
}
function openPhone(){
 if(!entry)return
 entry=false
 permSync();geometry(true);renderBase(false);renderCall();coverSync()
 if(!reduce.matches)animate(bg,[{opacity:0,transform:'translateY(10px)'},{opacity:1,transform:'none'}],220)
}
function closePhone(){
 if(entry)return
 if(panel)openPanel('')
 resetProfileNav();profile=null;labUse=false;query=''
 entry=true;renderBase(false);coverSync()
 try{hooks.closed&&hooks.closed()}catch(e){}
}
// «Назад» телеграма и Escape: фразы ответа → лист → итог → звонок сворачивается → профиль →
// поиск → телефон. Ни один шаг не кладёт трубку и не отклоняет вызов.
function goBack(){
 if($('.inlineReplies')){toggleReplies();return true}
 if(panel){click('dismiss');return true}
 if(endState){closeEnd();return true}
 if(call.id&&!call.mini){if(call.phase!=='ring')toggleMini(true);return true}
 if(entry)return false
 if(profile!==null&&!tablet){click('back');return true}
 if(labUse||query){click('clear');return true}
 closePhone();return true
}

let draftFav=null
function click(a,el){
 let [op,x]=String(a).split(':'),id=Number(x)
 const p=people[id]
 haptic(op==='cam'&&!call.grant?'warning':'selection')
 if(op==='dismiss'||op==='doneFav'){
 if(panel==='fav'&&op==='dismiss'&&draftFav)favorites=draftFav
 draftFav=null;if(panel==='fav')renderBase();dismissPanel();return
 }
 if(op==='dial'&&call.id&&call.peer?.id===id&&call.mini){toggleMini(false);return}
 if(op==='dial'||op==='video'){start(id,op==='video');return}
 if(op==='profile'){mountProfile(id,el);return}
 if(op==='home'){closePhone();return}
 if(op==='back'){leaveProfile();return}
 if(op==='lookup'||op==='clear'){revealSearch(op==='lookup'&&!labUse);return}
 if(['contacts','recent','all','missed'].includes(op)){
   const same=op==='all'||op==='missed'
   if(!same){labUse=false;query=''}
   tab=op==='contacts'?'contacts':'recent'
   onlyMiss=op==='missed'
   profile=null
   const tabFrom=$('.dock .lens')?.getBoundingClientRect()
   const pos=$('.segments i')?.getBoundingClientRect()
   renderBase(false);const after=$('.segments i')
   if(pos&&after&&same)fly(after,pos,after.getBoundingClientRect(),false)
   moveTabs(tabFrom);jumpList()
   return
 }
 if(op==='reload'){
  problem=E.ready?'':'load';renderBase()
  try{hooks.retry&&hooks.retry()}catch(e){}
  return
 }
 if(op==='micOK'){warm();return}
 if(op==='camOK'){openPanel('');return}
 if(['fav','new','quick','more','keys','permissions','options'].includes(op)){if(op==='fav')draftFav=favorites.slice();openPanel(op,el);return}
 if(op==='star'||op==='pin'){toggleMark(id,op,el);return}
 if((op==='favpick'||op==='quickpick')&&(role!=='star'||!p||!p.allowed))return
 if(op==='favpick'){
  favorites=favorites.includes(id)?favorites.filter(k=>k!==id):[...favorites,id]
  if(panel){const y=$('.scrollchoices').scrollTop;$('.scrollchoices').innerHTML=groupList('favpick');$('.scrollchoices').scrollTop=y}
  else renderBase()
  return
 }
 if(op==='quickpick'){quick=quick===id?null:id;openPanel('');renderBase();notify(quick===null?'Быстрый вызов отключён':'Быстрый вызов · '+p.name);return}
 if(op==='again'&&endState){
  // Право, смену и отсутствие другого звонка проверяем заново — в момент нажатия.
  if(!mayRepeat(endState))return
  if(endState.auto){clearTimeout(autoTimer);endState.auto=false;box.querySelector('.returnArc')?.remove()}
  start(endState.p.id);return
 }
 if(op==='closeEnd'){closeEnd();return}
 if(!call.id)return
 switch(op){
 case 'accept':case 'slide':accept();return
 case 'decline':decline('');return
 case 'reply':toggleReplies();return
 case 'say':chooseReply(id,el);return
 case 'mini':case 'resume':toggleMini(op==='mini');return
 case 'mute':switchMicrophone();return
 case 'cam':case 'retryCam':camAction();return
 case 'driver':driverCam();return
 case 'route':
  if(headset){if($('.deck.routing'))collapseOutputs();else expandOutputs(!!el?.matches(':focus-visible'))}
  else{engineRoute(routeName==='Телефон'?'Динамик':'Телефон');updateOutputButton();glideControl('route')}
  return
 case 'choose':pickOutput(x);return
 case 'swap':act('swap');renderCall('swap');return
 case 'flip':flipVideoLens();return
 case 'light':toggleLight();return
 case 'end':hangup();return
 }
}

//==[tail]
// ── размеры: на месте рамки телефона из эталона ───────────────────────────────────
// Вид занимает доступную область: сверху полоса отступа телеграма (её высоту страница
// уже считает — --safe-top), ниже — сцена пакета в режиме hosted.
const probe=$('.ctprobe')
let geoWait=0
function geometry(quiet){
 const w=stage.clientWidth||window.innerWidth,h=stage.clientHeight||window.innerHeight
 // Две колонки — рабочее место оператора, пока обе помещаются (правило эталона: от 700 px
 // ширины и 515 px высоты всей области). Роль от ширины не зависит; страница может решить сама.
 const W=dev.clientWidth||window.innerWidth,H=dev.clientHeight||window.innerHeight
 let wide=role==='op'&&W>=700&&(H>=515||tablet!==0)
 try{if(opts.wide)wide=!!opts.wide(W,H)}catch(e){}
 const next=wide?(w>=h?1:2):0,changed=next!==tablet
 if(changed){
  if(next&&profile!==null){selection=profile;resetProfileNav();profile=null}
  tablet=next
 }
 if(tablet&&!(people[selection]&&people[selection].allowed))selection=order.length?order[0]:-1
 dev.className='device '+(tablet?'tablet ':'')+'hosted '+(h<708?'short ':'')+(w<370?'narrow ':'')+(probe.offsetHeight>=40?'chrome ':'')
 dev.classList.toggle('incall',!!(call.id||endState)&&!call.mini)
 if(quiet===true)return
 if(changed){renderBase();renderCall()}
 else drawMeter()
}
function geometrySoon(){cancelAnimationFrame(geoWait);geoWait=requestAnimationFrame(()=>geometry())}

// ── данные пришли или обновились ────────────────────────────────────────────
// Список перерисовывается на месте: поле поиска, прокрутка и открытый профиль остаются.
function refreshData(){
 if(tablet&&!(people[selection]&&people[selection].allowed))selection=order.length?order[0]:-1
 badgeSoon()
 if(entry)return
 if(!$('.rail')||!$('.feed')||tablet){renderBase();return}
 const pins=$('.pins,.priority'),fresh=priority()
 if(!!pins!==!!fresh){renderBase();return}
 const y=$('.feed').scrollTop
 showList();$('.feed').scrollTop=y
 if(pins){
  const row=$('.favrow'),left=row?.scrollLeft||0
  pins.outerHTML=fresh
  if($('.favrow'))$('.favrow').scrollLeft=left
  if(query)$('.pins,.priority').hidden=true
 }
 const n=C.unread(rows,seen).length,first=$('.dock button')
 if(first){
  const b=first.querySelector('.badge')
  if(n&&b)b.textContent=n
  else if(n)first.insertAdjacentHTML('beforeend','<b class="badge">'+n+'</b>')
  else if(b)b.remove()
 }
 const page=$('.detail')
 if(page&&!profileClosing){
  const id=Number(page.dataset.contact),p=people[id]
  if(p){
   syncContact()
   const line=page.querySelector('.contactTimeline')
   if(line)line.innerHTML='<h3>История звонков</h3>'+contactLog(id)
   const pres=page.querySelector('.presence'),way=C.route(p)
   if(pres){pres.className='presence '+way;pres.textContent=({online:'В сети',native:'Доступен',telegram:'Через Telegram',offline:'Не в сети',forbidden:'Недоступен'})[way]}
  }
 }
 markRead()
}

// ── события движка ──────────────────────────────────────────────────────────
let outageTimer=0
function onEvent(t,d){
 d=d||{}
 const CALL=engine()
 switch(t){
 case 'ready':
  clearTimeout(outageTimer);E.ready=true
  if(problem!=='pick')problem=''
  syncRoster(CALL&&CALL.roster);syncRecent(CALL&&CALL.recent);loadMarks();permSync()
  if(!entry)renderBase()
  badgeSoon();reconcile();return
 case 'roster':syncRoster(CALL&&CALL.roster);loadMarks();refreshData();return
 case 'recent':syncRecent(CALL&&CALL.recent);refreshData();return
 case 'mic':if(d.ok!==false){perm='';if(!entry&&$('.perm'))renderBase()}return
 case 'nomic':
  pendingDial=null;dialGuard=0
  if(d.why==='NotAllowedError'){perm='denied';notify('Нет доступа к микрофону')}
  else notify('Микрофон недоступен')
  if(!entry)renderBase()
  return
 case 'denied':E.ready=false;problem='error';if(!entry)renderBase();return
 case 'offline':
  // Короткий обрыв связи с сервером список не трогает: движок переподключается сам.
  clearTimeout(outageTimer)
  outageTimer=setTimeout(()=>{const c=engine();if(c&&c.ws&&c.ws.readyState===1)return
   E.ready=false;if(problem!=='pick'&&problem!=='error')problem='outage';if(!entry)renderBase()},4000)
  return
 case 'ring':onRing(d);return
 case 'calling':onCalling(d);return
 case 'talking':onTalking();return
 case 'ended':onEnded(d);return
 case 'failed':onFailed(d);return
 case 'safety':E.safe=Array.isArray(d.emoji)?d.emoji:null;syncCall();return
 case 'quality':E.quality=d.quality||'';syncCall();return
 case 'rejoining':E.rejoin=!!d.on;if(E.rejoin)E.safe=null;syncCall();return
 case 'remotemic':E.rmic=!!d.on;syncCall();if(live())haptic('light');return
 case 'muted':E.muted=!!d.on;syncCall();return
 case 'route':syncRoute(d);return
 case 'remotecam':
  E.rcam=!!d.on
  if(NATIVE)E.rvideo=E.rcam
  if(E.rcam&&camPending){camPending=false;clearTimeout(cameraTimer)}
  syncCall();return
 case 'stream':
  if(d.kind==='video'&&d.stream){
   // Кадру — только картинка: голос собеседника играет сам движок, и второй раз он не нужен.
   let only=null
   try{only=new MediaStream(d.stream.getVideoTracks())}catch(e){}
   E.rvideo=!!only;setStream(vPeer,only);syncCall()
  }
  return
 case 'cam':{
  const was=E.cam
  E.cam=!!d.on
  if(d.facing)E.facing=d.facing==='environment'?'environment':'user'
  if(d.on&&d.stream)setStream(vLocal,d.stream)
  if(!d.on)setStream(vLocal,null)
  if(camWant===true&&!d.on&&!was&&!turning)errCam=true
  if(d.on)errCam=false
  camWant=null
  if(turning)return
  syncCall(errCam);return
 }
 case 'camallow':
  if(d.need){syncCall();pulseCameraLock();return}
  if(d.denied){E.cam=false;errCam=true;camWant=null;setStream(vLocal,null);syncCall(true);return}
  // Как и раньше: grant — можно ли мне включать камеру водителя; on — последнее слово о камере.
  E.canGrant=!!d.grant;E.gave=!!d.on
  if(!d.own){
   const had=camSaid===null?camFree():camSaid
   camSaid=!!d.on
   E.camOk=!!d.on;E.camKnown=true
   if(!d.on)E.cam=!!(CALL&&CALL.camLive&&CALL.camLive())
   syncCall(true)
   // Водителю: камеру включили за него — прежние слова; просто разрешили — замок уходит
   // с кнопки без надписи; выключили — прежние слова.
   if(live()&&role==='driver'){
    const who=call.peer.role==='star'?'Старший':'Оператор'
    if(d.on&&d.force){haptic('medium');notify(who+' включил вашу камеру')}
    else if(d.on&&!had)glideControl('cam')
    else if(!d.on&&had){haptic('light');notify(who+' выключил вашу камеру')}
   }
   return
  }
  syncCall(true)
  return
 case 'novideo':
  E.cam=false;E.rcam=false;E.rvideo=false;E.rejoin=false
  setStream(vLocal,null);setStream(vPeer,null)
  if(call.id){call={...call,requested:false};syncCall(true)}
  return
 }
}

// ── счётчик времени разговора ───────────────────────────────────────────────
let tickId=0
function tickOn(){
 tickOff()
 tickId=setInterval(()=>{
  if(!live()){tickOff();return}
  if(document.hidden)return
  for(let n of $$('.count'))n.textContent=timer()
 },500)
}
function tickOff(){clearInterval(tickId);tickId=0}

// ── нажатия и ввод: на месте ui/start.js пакета ───────────────────────────────
root.addEventListener('click',e=>{
 const el=e.target.closest('[data-a]')
 if(!el&&e.target.closest('.system')&&call.id&&call.mini){toggleMini(false);return}
 // Касание мимо раскрытых фраз сворачивает ряд; трубку и слайд оно не трогает.
 if(!el&&e.target.closest('.full.ring')&&!e.target.closest('.inlineReplies,.slider')&&$('.inlineReplies')){toggleReplies();return}
 if(!el||!root.contains(el)||e.detail&&performance.now()<quietUntil)return
 if(e.detail&&el.closest('.feed')&&$('.dock')?.contains(shadow.elementFromPoint(e.clientX,e.clientY)))return
 if(el.dataset.a==='slide'&&e.detail){notify('Проведите вправо для ответа');return}
 if(el.matches('.lightKey')&&performance.now()<(el.suppressUntil||0))return
 click(el.dataset.a,el);remember()
})
root.addEventListener('input',e=>{
 if(e.target.type!=='search')return
 query=e.target.value;showList();jumpList(false)
 const pins=$('.pins,.priority')
 if(pins)pins.hidden=!!query
 $('.feed').scrollTop=0;markRead()
})
root.addEventListener('keydown',e=>{
 if(e.key==='Enter'&&e.target.matches&&e.target.matches('input[type=search]'))e.target.blur()
})
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.defaultPrevented||!hostEl.isConnected||hostEl.dataset.mode==='off'||hostEl.dataset.mode==='bar')return
 if(goBack())e.preventDefault()
})
document.addEventListener('visibilitychange',()=>{drawMeter();markRead();if(!document.hidden)reconcile()})
window.addEventListener('resize',geometrySoon)
if('ResizeObserver' in window)new ResizeObserver(geometrySoon).observe(dev)
geometry(true);renderBase(false);renderCall();coverSync()
{
 // Движок мог подняться раньше вида: берём то, что у него уже есть.
 const c=engine()
 if(c&&(c.me||(c.roster&&c.roster.length))){onEvent('ready',{});if(c.call){
  if(c.call.dir==='in')onRing(c.call);else onCalling(c.call)}}
}

return {
 el:hostEl,
 event:onEvent,
 open:openPhone,
 close:closePhone,
 back:goBack,
 isOpen:()=>!entry,
 mode:()=>hostEl.dataset.mode,
 unread:()=>C.unread(rows,seen).length,
 dial(key,video){const p=personFor(key,'');start(p.id,!!video)},
 // ── для раздела «Контакты · Звонки · Чаты» (vendor/ambar-team.js) ──
 // Журнал, контакты и избранное рисует он; здесь — те же данные и та же память устройства.
 can(key,video){const p=people[idOf.get(String(key))];return !!p&&p.allowed&&C.route(p)!=='forbidden'&&(!video||C.canVideo(role,p))},
 resume(){if(call.id&&call.mini)toggleMini(false)},
 log(){
  const fresh=new Set(C.unread(rows,seen).map(r=>r.id))
  return rows.map(r=>({key:people[r.key].key,name:people[r.key].name,sid:r.sid,ts:r.seq,dir:r.dir,result:r.result,talk:r.duration,video:r.video,fresh:fresh.has(r.id)}))
 },
 see(){for(const r of C.unread(rows,seen))seen.add(r.id)},
 favs:()=>favorites.map(id=>people[id].key),
 quick:()=>quick!=null?people[quick].key:'',
 // Отметить избранным или быстрым вызовом. false — записать нельзя: списка людей с сервера ещё нет.
 mark(kind,key,on){
  const id=idOf.get(String(key))
  if(role!=='star'||!E.ready||id==null||!people[id].allowed)return false
  if(kind==='quick')quick=on?id:null
  else favorites=on?[...favorites.filter(x=>x!==id),id]:favorites.filter(x=>x!==id)
  saveMarks()
  if(!entry)renderBase()
  return true
 },
 perm(){permSync();return perm},
 askMic(){if(perm==='denied'&&!micHave())openPanel('permissions');else warm()},
 // Что страница знает сама: оператор не выбран (pick), смена водителя закрыта (shift).
 state(s){
  s=s||{}
  if('pick' in s){const was=problem;problem=s.pick?'pick':problem==='pick'?(E.ready?'':'load'):problem;if(was!==problem&&!entry)renderBase()}
  if('shift' in s)shift=!!s.shift
  if('role' in s&&['star','op','driver'].includes(s.role)&&s.role!==role){role=s.role;loadMarks();if(!entry)renderBase()}
 },
 reset(){E.ready=false;if(problem!=='pick')problem='load';syncRoster([]);syncRecent([]);if(!entry)renderBase();badgeSoon()}
}
