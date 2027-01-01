// ═══ Связка экрана поддержки с сервером AMBAR ═══
// Всё, что выше, — файлы пакета: вид, движение, жесты. Здесь только то, чего
// в макете не было и быть не могло: настоящие запросы, настоящие переписки,
// права роли и место экрана внутри страницы. Номер телеграма на экран не
// попадает нигде: человека показывают по имени, переписку знают по ключу.
const CFG=cfg||{}
const BASE=String(CFG.base||'').replace(/\/+$/,'')
const ROUTES={
 client:{thread:'/api/support/thread',threads:'/api/support/threads',send:'/api/support/send',
  image:'/api/support/send-image',voice:'/api/support/send-voice',read:'/api/support/read',
  edit:'/api/support/edit',hide:'/api/support/hide',feedback:'/api/support/feedback',
  callback:'/api/support/callback',photo:'/api/support/photo/',audio:'/api/support/voice/'},
 op:{thread:'/api/operator/support/open',queue:'/api/operator/support/queue',
  send:'/api/operator/support/send',image:'/api/operator/support/send-image',
  read:'/api/operator/support/read',edit:'/api/operator/support/edit',
  action:'/api/operator/support/action',retry:'/api/operator/support/retry-delivery',
  history:'/api/operator/support/history',find:'/api/operator/support/find',
  photo:'/api/operator/support/photo/',audio:'/api/operator/support/voice/'},
 star:{thread:'/api/owner/support/open',list:'/api/owner/support-threads',
  history:'/api/owner/support/history',
  photo:'/api/owner/support/photo/',audio:'/api/owner/support/voice/'}
}
const PHASES={new:'new',in_progress:'work',waiting_customer:'answered',resolved:'done',empty:'new'}
const CHANNELS={app:'Приложение',bot:'Бот поддержки',mainbot:'Бот AMBAR'}
const ORDER_WORDS={pending:['Ожидает','Pending'],awaiting_payment:['Ожидает','Pending'],
 approved:['Принят','Confirmed'],confirmed:['Принят','Confirmed'],delivered:['Доставлен','Delivered'],
 declined:['Отменён','Cancelled'],cancelled:['Отменён','Cancelled']}
const BLANK_GIF='data:image/gif;base64,R0lGODlhAQABAAAAACH5BAEKAAEALAAAAAABAAEAAAICTAEAOw=='
const PAGE=60, QPAGE=60, QMAX=200
// Двадцатая доля секунды тишины. Ею будят проигрыватель в самом нажатии, пока
// запись ещё едет с сервера: позже телефон не даст начать звук без нажатия.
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

role=CFG.role==='op'||CFG.role==='star'?CFG.role:'client'
const route=k=>ROUTES[role][k]
const msOf=ts=>{const n=Date.parse(ts||'');return Number.isFinite(n)?n:0}
const nonce=()=>globalThis.crypto?.randomUUID?.()||
 (Date.now().toString(36)+Math.random().toString(36).slice(2,12)+Math.random().toString(36).slice(2,12))
const asName=()=>op()?String(CFG.me?.()||''):''
function hostCall(name,...a){
 try{return CFG['on'+name[0].toUpperCase()+name.slice(1)]?.(...a)}catch(e){console.error(e)}
}
// Пока сервер не назвал оператора, его имя — знак, которого нет ни у одного
// человека: пустое имя совпало бы с «никто не ведёт», и чужое стало бы «моим».
const NOBODY='\u2060'
if(op())me=asName()||NOBODY

let shown=false,bridge=null,pollId=0,pollBusy=false,pollTicks=0,dirty=false,exiting=false,asked=asName()
let trail=[],feats={voice:false,callback:false},counts=null,people=[],unreadTotal=0
const tkeys=new Map(),alias=new Map()
const qrows={},qtail={},qnext={},qtailNext={},qlimit={}
let qbusy=false
const find={q:'',done:'',rows:[],fail:false,timer:0,gen:0}
// Отметки клиента на аватаре («проверен», «заблокирован»): что известно о человеке и каким по
// счёту запросом это узнали. Счёт запросов общий: по нему видно, какой ответ свежее.
const marks=new Map(),sentAt=new WeakMap()
let markSeq=0,markDue=null
// Пустое место вместо переписки: у пакета «текущая переписка» есть всегда.
const NONE={id:0,key:'',name:'',order:'',phase:'new',agent:'',wait:null,messages:[],events:[],
 lastCustomer:null,updated:0,unread:0,channel:'Приложение',prospect:true,byId:new Map(),
 batches:new Map(),stubs:new Map(),loaded:true}
threads.push(NONE);tid=0;page=op()?'queue':star()?'inbox':'chat'

// ── сеть ─────────────────────────────────────────────────────────────────────
function address(path,params){
 const url=new URL(BASE+path,location.href)
 for(const [k,v] of Object.entries(params||{}))if(v!=null&&v!=='')url.searchParams.set(k,v)
 return url
}
async function call(path,o={}){
 const at=++markSeq
 const headers={...(CFG.headers?.()||{})}
 let payload
 if(o.form)payload=o.form
 else if(o.body!==undefined){headers['Content-Type']='application/json';payload=JSON.stringify(o.body)}
 let res
 try{res=await fetch(address(path,o.params),{method:payload?'POST':'GET',headers,body:payload})}
 catch{const e=new Error('network');e.network=true;throw e}
 let data=null
 try{data=await res.json()}catch{}
 if(!res.ok){
   const e=new Error('support '+res.status);e.status=res.status;e.payload=data||{}
   if(res.status===401||res.status===403)starDenied()
   throw e
 }
 const out=data||{}
 if(typeof out==='object')sentAt.set(out,at)
 return out
}
async function blobOf(path){
 let res
 try{res=await fetch(address(path),{headers:{...(CFG.headers?.()||{})}})}
 catch{const e=new Error('network');e.network=true;throw e}
 if(!res.ok){
   const e=new Error('support '+res.status);e.status=res.status
   if(res.status===401||res.status===403)starDenied()
   throw e
 }
 return res.blob()
}
const reason=e=>e?.payload?.error||e?.payload?.reason||''
function online(ok){
 if(ok===!offline)return
 offline=!ok
 if(shown)softPaint()
}
function setMe(name){
 name=String(name||'')
 if(!op()||!name||name===me)return
 const old=me
 me=name
 for(const t of threads){
   if(t.mine&&t.agent===old)t.agent=me
   for(const m of t.messages)if(m.mine&&m.author===old)m.author=me
 }
}
// За планшет сел другой человек: «моё» и «чужое» у всех переписок теперь другие.
function forget(){
 for(const t of threads)for(const m of t.messages)if(m.voice)book.voice?.release(m.voice)
 threads=[NONE];tkeys.clear();alias.clear();drafts.clear()
 for(const box of [qrows,qtail,qnext,qtailNext,qlimit])for(const k of Object.keys(box))delete box[k]
 counts=null;people=[];tid=0;page='queue';broken='';panel='';auditId=null
 book.staffProfile?.drop();card=null;marks.clear()
 asked=asName();me=asked||NOBODY
}

// ── переписки и сообщения: ответ сервера → вид, который рисует пакет ─────────
function threadOf(key,make){
 let t=tkeys.get(key)
 if(!t&&make){
   t={id:++serial,key,name:'',order:'',phase:'new',agent:'',wait:null,messages:[],events:[],
     lastCustomer:null,updated:0,unread:0,channel:'Приложение',prospect:true,byId:new Map(),
     batches:new Map(),stubs:new Map(),loaded:false,gen:0,cursor:0,changes:0,busy:0}
   threads.push(t);tkeys.set(key,t)
 }
 return t
}
function rekey(t,key){
 if(!key||t.key===key)return t
 const other=tkeys.get(key)
 if(other&&other!==t){
   // Та же переписка уже пришла списком: остаётся та, что открыта сейчас.
   threads=threads.filter(x=>x!==other)
   for(const [k,v] of alias)if(v===other)alias.set(k,t)
   if(!t.unread)t.unread=other.unread
 }
 tkeys.delete(t.key);t.key=key;t.temp=false;tkeys.set(key,t)
 return t
}
const keyOf=t=>t.temp?{order_id:t.order||'general'}:{key:t.key}
// Клиент открыл переписку, а о ней ещё ничего не пришло — ни её самой, ни строки
// в списке: состояние неизвестно, и «Начать диалог» под названием было бы неправдой.
const unknown=t=>role==='client'&&!!t.id&&!t.loaded&&!t.listed
const real=t=>t.messages.some(m=>!m.stub)
function previewStub(t,p){
 if(t.loaded)return
 t.messages=[]
 if(!p||!(p.text||p.type))return
 const m={id:++serial,stub:true,from:p.role==='user'?'client':'op',body:p.text||'',
   at:msOf(p.ts)||t.updated||0,images:p.type==='photo'&&!p.text?['']:[],quote:0,delivery:'ok',
   author:p.role==='user'||!staff()?'':p.mine?me:p.by||'',mine:!!p.mine,client_hidden_at:p.hidden?1:null}
 if(p.type==='voice')m.voice={ms:p.duration_ms||0,status:'off',peaks:[]}
 t.messages=[m]
}
function clientRow(r){
 let t=tkeys.get(r.key)||alias.get('o:'+(r.order_id||''))
 if(t)rekey(t,r.key);else t=threadOf(r.key,true)
 alias.set('o:'+(r.order_id||''),t)
 t.listed=true
 t.order=r.order_id||''
 t.phase=PHASES[r.status]||'new'
 t.call=!!r.callback
 t.prospect=r.status==='empty'&&!t.call&&!real(t)
 t.resolution=r.resolution_id||''
 if(t.phase!=='done')t.rating=false
 if(r.order_status!=null)t.orderStatus=r.order_status
 t.link=r.link||t.link||''
 if(r.last_public_at)t.updated=Math.max(t.updated||0,msOf(r.last_public_at))
 const reading=shown&&t===current()&&page==='chat'&&pinned&&!document.hidden
 if(!reading&&!t.busy)t.unread=r.unread_count||0
 previewStub(t,r.preview)
 return t
}
const accessOf=c=>c.banned?'Ограничен':c.verify_wait?'На проверке':c.verify_declined?'Проверка отклонена':''
function applyClient(t,c,at){
 if(!c)return
 // Клиент с номером аккаунта приходит только с самой перепиской; строки очереди
 // его не несут и запомненное не затирают — лишь освежают имя, ник, телефон и отметки.
 // У строки, чью переписку ещё не открывали, клиент без номера: аватару хватает отметок,
 // а профилю такой клиент не годится — он открывается только у загруженной переписки.
 if(staff()){
   t.client=c.id!=null?c:{...(t.client||{}),...c}
   markSet(uidOf(t.key),t.client,at)
 }
 t.name=c.name||'Клиент'
 t.username=c.username||'';t.phone=c.phone||''
 t.access=accessOf(staff()?t.client:c)
}
// Отметки одного человека — одни на все его переписки. Кто он, говорит номер аккаунта в ключе
// переписки, а не имя: тёзки не смешиваются. Ответ, запрошенный раньше того, чьи отметки уже
// стоят, устарел: его отметки не берутся, а на их место встают известные. Бан сняли — приходит
// «не заблокирован», и синий значок возвращается, только если человек по-прежнему проверен.
function markSet(uid,holder,at){
 if(!staff()||!uid||!holder||typeof holder.verified!=='boolean'||typeof holder.banned!=='boolean')return
 const had=marks.get(uid),when=at??++markSeq
 if(had&&when<had.at){holder.verified=had.verified;holder.banned=had.banned;return}
 marks.set(uid,{verified:holder.verified,banned:holder.banned,at:when})
 if(had&&(had.verified!==holder.verified||had.banned!==holder.banned))markSpread(uid)
}
// Отметки поменялись: они встают во все переписки этого человека, в строки списка STAR и в
// открытый профиль, а экран перерисовывается обычным кадром — один раз на весь ответ сервера.
function markSpread(uid){
 const m=marks.get(uid)
 for(const t of threads)if(t.client&&uidOf(t.key)===uid){
   t.client.verified=m.verified;t.client.banned=m.banned
   t.access=accessOf(t.client)
 }
 starBox.raw.forEach((r,i)=>{if(uidOf(starBox.keys[i])===uid){r.verified=m.verified;r.banned=m.banned}})
 const p=book.staffProfile?.view()?.profile
 if(p&&p.id===uid){p.verified=m.verified;p.banned=m.banned}
 if(markDue){markDue.add(uid);return}
 markDue=new Set([uid])
 queueMicrotask(()=>{const who=markDue;markDue=null;markShow(who)})
}
function markShow(who){
 if(!shown)return
 if(star()){starMap();starShow()}
 // Открыто окно (профиль, меню): страница под ним перерисуется, когда его закроют.
 if(modal)dirty=true
 else if(page==='chat'&&current().id)softPaint()
 else if(op())refreshQueue()
 // Открытый профиль или меню — заново, только если отметки сменились у его клиента. Профиль
 // ещё грузится — он сам нарисуется со свежими отметками, когда ответ придёт.
 const open=(modal==='person'||modal==='manage')&&book.staffProfile?.view()
 if(open&&who.has(open.profile.id)&&open.phase!=='loading')book.people.renew()
}
function applyOrder(t,o){
 if(!o)return
 t.orderStatus=o.status||''
 t.area=o.address||''
 t.amount=o.total
}
function applyState(t,s){
 if(!s)return
 t.phase=PHASES[s.status]||'new'
 const a=s.assignee
 t.mine=!!a?.me
 t.agent=a?(a.me?me:a.name||'Оператор'):''
 t.wait=s.waiting_ms||null
 t.inbound=s.last_inbound_seq||0
 t.deliveryIssue=!!s.delivery_issue
 t.call=!!s.callback
 t.channel=CHANNELS[s.channel]||'Приложение'
 t.revision=s.revision
 t.canResolve=s.can_resolve
 t.prospect=!s.count&&!t.call&&!real(t)
 if(s.read_seq!=null)t.readSeq=Math.max(t.readSeq||0,s.read_seq)
}
function staffRow(r,at){
 const t=threadOf(r.key,true)
 t.order=r.order_id||''
 applyClient(t,r.client,at);applyOrder(t,r.order);applyState(t,r)
 if(r.last_ts)t.updated=Math.max(t.loaded?t.updated||0:0,msOf(r.last_ts))
 previewStub(t,{role:r.last_role,type:r.last_type,text:r.last_text,ts:r.last_ts,hidden:r.last_hidden,
   by:r.last_by,mine:r.last_mine,duration_ms:r.last_duration_ms})
 return t
}
const photoRef=s=>s.attachment_id?'aid:'+s.attachment_id:s.url?BASE+s.url:''
// Одно сообщение сервера. Несколько фото одной отправки собираются в один пузырь.
function hydrate(t,s){
 if(!s||!s.id)return null
 if(s.role==='system'||s.type==='event'||s.service){
   const at=msOf(s.ts),old=t.events.find(e=>e.sid===s.id)
   if(old)Object.assign(old,{text:s.text||'',at,seq:s.seq})
   else t.events.push({sid:s.id,seq:s.seq,at,text:s.text||''})
   return null
 }
 let m=t.byId.get(s.id)
 if(!m&&s.client_msg_id){
   const own=String(s.client_msg_id).replace(/-\d$/,'')
   m=t.messages.find(x=>x.nonce&&(x.nonce===s.client_msg_id||x.nonce===own))
 }
 if(!m&&s.type==='photo'&&s.batch_id)m=t.batches.get(s.batch_id)
 const fresh=!m
 if(fresh){m={id:++serial,images:[],quote:0};t.messages.push(m)}
 t.byId.set(s.id,m)
 if(!m.parts)m.parts=[]
 if(s.type==='photo'){
   if(s.batch_id)t.batches.set(s.batch_id,m)
   const old=m.parts.find(p=>p.sid===s.id)
   if(old&&old.version>(s.version||1))return m
   const part={sid:s.id,seq:s.seq,i:Number.isInteger(s.batch_index)?s.batch_index:0,
     version:s.version||1,caption:s.caption||'',ref:photoRef(s),aid:s.attachment_id||'',
     hidden:s.client_hidden_at?msOf(s.client_hidden_at):null,edited:s.edited_at?msOf(s.edited_at):0,
     tg:s.delivery?.state==='failed',tgEdit:!!s.delivery?.edit_failed,
     can_hide:!!s.can_hide,can_edit:!!s.can_edit,history:!!s.can_view_history}
   if(old)Object.assign(old,part);else m.parts.push(part)
   m.parts.sort((a,b)=>a.i-b.i||a.seq-b.seq)
   const head=m.parts[0],worded=m.parts.find(p=>p.caption)||head
   m.images=m.parts.map(p=>photoUrl(p.ref))
   Object.assign(m,{sid:worded.sid,seq:head.seq,seqEnd:Math.max(...m.parts.map(p=>p.seq)),
     version:worded.version,body:worded.caption,
     editedAt:m.parts.reduce((a,p)=>Math.max(a,p.edited),0)||undefined,
     client_hidden_at:m.parts.every(p=>p.hidden)?head.hidden:null,
     tg:m.parts.some(p=>p.tg),tgEdit:m.parts.some(p=>p.tgEdit),
     can_hide:m.parts.every(p=>p.can_hide),can_edit:worded.can_edit,history:worded.history})
 }else{
   if(!fresh&&m.sid===s.id&&(m.version||0)>(s.version||1))return m
   Object.assign(m,{sid:s.id,seq:s.seq,seqEnd:s.seq,version:s.version||1,images:[],
     body:s.type==='voice'?'':s.text||'',editedAt:s.edited_at?msOf(s.edited_at):undefined,
     client_hidden_at:s.client_hidden_at?msOf(s.client_hidden_at):null,
     tg:s.delivery?.state==='failed',tgEdit:!!s.delivery?.edit_failed,
     can_hide:!!s.can_hide,can_edit:!!s.can_edit,history:!!s.can_view_history})
   if(s.type==='voice'){
     const v=m.voice||(m.voice={})
     Object.assign(v,{aid:s.attachment_id||'',ms:s.duration_ms||v.ms||0,
       peaks:Array.isArray(s.waveform)&&s.waveform.length?s.waveform.map(x=>Math.max(0,Math.min(1,x/255))):v.peaks||[],
       status:s.transcript_status==='ready'&&s.transcript?'ready':s.transcript_status||'off',
       transcript:s.transcript||''})
     delete v.blob
   }
 }
 const from=s.role==='user'?'client':'op'
 Object.assign(m,{from,at:msOf(s.ts)||m.at||Date.now(),delivery:'ok',type:s.type,mine:!!s.mine,
   author:from==='op'&&staff()?(s.mine?me:s.by||'Поддержка'):''})
 if(s.through!=null)m.through=s.through
 if(m.versions&&m.versions.v!==m.version)m.versions=null
 // Цитата: сообщение из ленты либо, если оно выше загруженной страницы, его краткая копия.
 const q=s.quote,target=s.reply_to_id?t.byId.get(s.reply_to_id):null
 if(target&&target!==m){m.quote=target.id;m.quoteSid=''}
 else if(q&&q.id){
   let stub=[...t.stubs.values()].find(x=>x.sid===q.id)
   if(!stub){stub={id:++serial,sid:q.id,stub:true,images:[],delivery:'ok'};t.stubs.set(stub.id,stub)}
   Object.assign(stub,{from:q.role==='user'?'client':'op',body:q.text||'',author:'',
     images:q.type==='photo'?[q.attachment_id?photoUrl('aid:'+q.attachment_id):'']:[]})
   if(q.type==='voice')stub.voice={ms:q.duration_ms||0,status:'off',peaks:[]}
   else delete stub.voice
   m.quote=stub.id;m.quoteSid=q.id
 }else if(s.reply_to_text){
   let stub=m.quote&&t.stubs.get(m.quote)
   if(!stub){stub={id:++serial,stub:true,images:[],delivery:'ok'};t.stubs.set(stub.id,stub)}
   Object.assign(stub,{from:s.reply_to_role==='user'?'client':'op',body:s.reply_to_text,author:''})
   m.quote=stub.id
 }else m.quote=0
 return m
}
function settle(t){
 // Цитаты, чьи оригиналы подгрузились позже, привязываются к настоящим сообщениям.
 for(const m of t.messages){
   if(!m.quoteSid)continue
   const target=t.byId.get(m.quoteSid)
   if(target&&target!==m){t.stubs.delete(m.quote);m.quote=target.id;m.quoteSid=''}
 }
 t.messages.sort((a,b)=>(a.seq??Infinity)-(b.seq??Infinity)||a.at-b.at)
 t.events.sort((a,b)=>a.seq-b.seq)
 const last=t.messages.filter(m=>m.seq!=null).at(-1)
 t.lastSeq=Math.max(t.lastSeq||0,last?.seqEnd||0,t.events.at(-1)?.seq||0)
 t.lastCustomer=t.messages.filter(m=>m.from==='client'&&m.delivery==='ok').at(-1)?.id??null
 if(last)t.updated=Math.max(t.updated||0,last.at)
}
function drop(t,sid){
 const m=t.byId.get(sid)
 if(!m)return
 t.byId.delete(sid)
 if(m.parts?.length>1){
   m.parts=m.parts.filter(p=>p.sid!==sid)
   m.images=m.parts.map(p=>photoUrl(p.ref))
   const worded=m.parts.find(p=>p.caption)||m.parts[0]
   Object.assign(m,{sid:worded.sid,seq:m.parts[0].seq,body:worded.caption,version:worded.version})
   return
 }
 if(m.voice){if(book.voice?.player?.v===m.voice)book.voice.pause(true);book.voice?.release(m.voice)}
 t.messages=t.messages.filter(x=>x!==m)
 const d=draft(t,role)
 if(d.quote===m.id)d.quote=0
 if(d.edit?.id===m.id)d.edit=null
}
function applyPage(t,r){
 for(const s of r.messages||[])hydrate(t,s)
 for(const c of r.changes||[]){
   if(c.type==='message_hidden'&&!staff()){
     const m=t.byId.get(c.message_id)
     if(m&&!m.hiding)drop(t,c.message_id)
   }else if(c.message)hydrate(t,c.message)
 }
 if(r.next_after_seq!=null)t.cursor=Math.max(t.cursor||0,r.next_after_seq)
 const cc=r.change_cursor??r.state?.change_cursor
 if(cc!=null)t.changes=Math.max(t.changes||0,cc)
 if(r.oldest_seq!=null&&(t.oldest==null||r.oldest_seq<t.oldest))t.oldest=r.oldest_seq
 if(r.has_older!=null)t.hasOlder=!!r.has_older
 if(r.me?.name)setMe(r.me.name)
 if(r.state)applyState(t,r.state)
 if(r.thread)clientRow(r.thread)
 if(r.client)applyClient(t,r.client,sentAt.get(r))
 if(r.order!==undefined)applyOrder(t,r.order)
 if(Array.isArray(r.notes))t.note=r.notes.at(-1)?.text||''
 if(Array.isArray(r.staff))people=r.staff
 if(Array.isArray(r.others))t.others=r.others
 if(r.read_seq!=null)t.readSeq=Math.max(t.readSeq||0,r.read_seq)
 settle(t)
 if(staff())for(const m of t.messages)if(m.history&&!m.versions)void loadVersions(t,m)
}

// ── фото и записи: только по защищённой ссылке, только по надобности ─────────
const shots=new Map()
function photoUrl(ref){
 if(!ref||!ref.startsWith('aid:'))return ref||''
 return shots.get(ref.slice(4))?.url||ref
}
const reloadWord=()=>l('Загрузить фото ещё раз','Reload photo')
function photoTag(src,alt=''){
 if(typeof src==='string'&&src.startsWith('aid:')){
   const aid=src.slice(4)
   photoLoad(aid)
   const fail=shots.get(aid)?.fail
   return `<img src="${BLANK_GIF}" data-aid="${esc(aid)}"${fail?' data-fail="1"':''} alt="${esc(fail?reloadWord():alt)}" draggable="false">`
 }
 return `<img src="${esc(src||BLANK_GIF)}" alt="${esc(alt)}" draggable="false">`
}
function photoLoad(aid,again=false){
 let s=shots.get(aid)
 if(s&&(s.url||s.busy||(s.fail&&!again)))return
 s={busy:true};shots.set(aid,s)
 const tags=()=>Array.from(root.querySelectorAll('img[data-aid]')).filter(img=>img.dataset.aid===aid)
 for(const img of tags())img.removeAttribute('data-fail')
 blobOf(route('photo')+encodeURIComponent(aid)).then(b=>{
   s.busy=false;s.url=URL.createObjectURL(b)
   const swap=list=>{for(let i=0;i<(list?.length||0);i++)if(list[i]==='aid:'+aid)list[i]=s.url}
   for(const t of threads)for(const m of [...t.messages,...t.stubs.values()])swap(m.images)
   for(const d of drafts.values()){swap(d.images);swap(d.recent)}
   swap(book.imgs)
   if(viewer)swap(viewer.images)
   for(const img of tags()){
     img.src=s.url;img.removeAttribute('data-aid');img.removeAttribute('data-fail')
   }
 },()=>{
   s.busy=false;s.fail=true
   for(const img of tags()){img.dataset.fail='1';img.alt=reloadWord()}
 })
}
async function voiceFetch(id,m){
 const v=m.voice
 if(!v||v.loading||!v.aid)return
 v.loading=true
 const mark=()=>{
   const b=$('.as-player[data-player="'+id+'"] .as-vplay')
   if(!b)return
   b.classList.toggle('as-vload',!!v.loading)
   if(v.loading)b.setAttribute('aria-busy','true');else b.removeAttribute('aria-busy')
 }
 mark()
 let primed=null,live=false
 try{primed=new Audio();primed.src=HUSH;primed.play().then(()=>{if(!live)primed.pause()},()=>{})}catch{primed=null}
 try{v.src=URL.createObjectURL(await blobOf(route('audio')+encodeURIComponent(v.aid)))}
 catch{
   v.loading=false;mark()
   return toast(l('Не удалось загрузить запись','Could not load the recording'))
 }
 v.loading=false;mark()
 if(!shown||page!=='chat'||!current().messages.includes(m)||book.voice.capture?.ctrl)return
 if(primed){try{primed.pause()}catch{}}
 live=true
 book.voice.primed=primed
 const p=voicePrepare(id,v)
 book.voice.primed=null
 if(!p)return
 p.audio.play().catch(err=>{if(err?.name!=='AbortError'&&err?.name!=='NotAllowedError')p.fail()})
}
const voiceOn=()=>!!feats.voice&&!!navigator.mediaDevices?.getUserMedia&&typeof MediaRecorder!=='undefined'

// ── что рисуется поверх макета ───────────────────────────────────────────────
function orderLine(t){
 if(t.order){
   const w=ORDER_WORDS[t.orderStatus]
   return w?esc(l(...w)):''
 }
 return t.channel==='Приложение'?l('В приложении','In app'):esc(t.channel)
}
function orderMore(t){
 if(!t.order)return staff()?esc(t.access||'Обращение без заказа'):l('Вопрос без привязки к заказу','No order attached')
 let info=staff()?{area:t.area,total:t.amount}:null
 if(!info){try{info=CFG.order?.(t.order)||{}}catch{info={}}}
 const bits=[info.area,info.total!=null&&info.total!==''?info.total+' AED':''].filter(Boolean)
 return `<span>${esc(bits.join(' · ')||l('Вопрос по заказу','Order question'))}</span>`
}
function fieldHint(t){
 if(!op())return l('Сообщение','Message')
 return t.channel==='Бот поддержки'?'Ответ в бот поддержки…':t.channel==='Бот AMBAR'?'Ответ в бот AMBAR…':'Сообщение клиенту…'
}
const tgStale=m=>op()&&m.tgEdit?'<div class="as-line as-warning"><span>В Telegram осталась прежняя версия</span></div>':''
const eventRow=e=>`<div class="as-date as-event">${esc(e.text)} · ${time(e.at)}</div>`
function olderRow(t){
 const first=t.messages.find(m=>m.seq!=null)
 const early=staff()&&first&&!t.hasOlder?t.events.filter(e=>e.seq<first.seq).map(eventRow).join(''):''
 return (t.olderBusy?`<div class="as-date as-older">${l('Загружаем…','Loading…')}</div>`:'')+early
}
function eventsAfter(t,m){
 if(!staff()||m.seq==null||!t.events.length)return ''
 const list=visible(t),next=list[list.indexOf(m)+1]
 const upto=next?.seq??Infinity
 return t.events.filter(e=>e.seq>m.seq&&e.seq<upto).map(eventRow).join('')
}
const emptyPane=()=>`<section class="as-pane as-chat as-idle">${blank('chat',star()?'Выберите чат':'Выберите обращение','')}</section>`
// Переписки нет или она недоступна: загрузка снята, ни имени, ни заказа, ни меню —
// показывать нечего; на узком экране — стрелка и кнопка к списку.
const gonePane=()=>`<section class="as-pane as-chat as-idle as-gone">${wide()?'':topbar('Чат','',back())}${blank('chat','Чат не найден','',wide()?'':button('back','К списку чатов','as-soft'))}</section>`
function threadList(){
 return threads.filter(t=>t.id&&(!t.prospect||t===current())).sort((a,b)=>(b.updated||0)-(a.updated||0))
}
function threadsBadge(){
 const n=threads.reduce((sum,t)=>sum+(t.id&&t!==current()?t.unread||0:0),0)
 return `<span class="as-title-more">${count(n>99?'99+':n)}${icon('down',15)}</span>`
}
// Строки страницы в меню «…», под контактами профиля: карточка заказа и карточка
// клиента панели — те же окна, что открывались из прежней переписки.
function hostActions(t){
 const rows=[]
 if(t.order&&CFG.onOrder)rows.push(['hostOrder','box','Открыть заказ','#'+esc(t.order)])
 if(op()&&CFG.onClient&&uidOf(t.key))rows.push(['hostClient','user','Карточка клиента','Заметка и блокировка'])
 return rows.map(r=>action(...r)).join('')
}
function staffList(){
 return people.length?people.map((p,i)=>action('handover:'+i,'user',esc(p.name),'Станет ответственным за этот диалог')).join(''):'<p>Других операторов в панели нет.</p>'
}
function results(){
 const q=query.trim()
 if(q.length<2)return '<p>Введите хотя бы два символа.</p>'
 if(find.done!==q){
   // Ответ ещё едет: прежний список остаётся на месте, экран не прыгает.
   if(!find.rows.length)return '<p>Ищем…</p>'
 }else if(find.fail)return '<p>Не удалось найти. Проверьте соединение.</p>'
 else if(!find.rows.length)return '<p>Нет совпадений. Проверьте имя или номер заказа.</p>'
 return find.rows.map(t=>action('enter:'+t.id,'user',esc(t.name),
   esc([t.prospect?'Новый диалог':subject(t),t.username?'@'+t.username:'',t.phone].filter(Boolean).join(' · ')))).join('')
}
function findAsk(){
 clearTimeout(find.timer)
 const q=query.trim()
 if(q.length<2||!op()){find.gen++;return}
 find.timer=setTimeout(async()=>{
   const gen=++find.gen
   try{
     const r=await call(route('find'),{params:{q,as:asName()}})
     if(gen!==find.gen)return
     find.fail=false
     find.rows=(r.customers||[]).map(c=>{
       const t=threadOf(c.key,true)
       if(!t.order)t.order=c.order_id||''
       // Список для поиска сервер держит до минуты: его отметки — самые давние из возможных.
       // Что уже известно из очереди или переписки, поиск не затирает.
       applyClient(t,c,0)
       return t
     })
   }catch{
     if(gen!==find.gen)return
     find.fail=true;find.rows=[]
   }
   find.done=q
   const box=$('.as-results')
   if(box&&modal==='search'&&query.trim()===q)box.innerHTML=results()
 },260)
}
// История правок приходит отдельным запросом: до ответа блока «Было» нет вовсе.
function versionsOf(t,m){
 if(!staff()||m.delivery!=='ok'||!m.versions?.list)return []
 return m.versions.list
}
async function loadVersions(t,m){
 if(!m?.sid||!staff()||!m.history)return
 if(m.versions?.v===m.version&&(m.versions.list||m.versions.busy))return
 const state=m.versions={v:m.version,busy:true}
 try{
   const r=await call(route('history'),{params:{key:t.key,message_id:m.sid,as:asName()}})
   const list=(r.versions||[]).map(v=>({body:v.text||'',at:msOf(v.at)||m.at}))
   if(list.length>1)state.list=list
 }catch{state.fail=true}
 state.busy=false
 if(m.versions!==state||!state.list||!shown||current()!==t||page!=='chat'||modal)return
 const row=findRow(m.id),f=log()
 if(!row||!f)return
 const end=atEnd(f),above=row.getBoundingClientRect().bottom<f.getBoundingClientRect().top,was=f.scrollHeight
 row.outerHTML=bubble(t,m)
 if(end)latest()
 else if(above)f.scrollTop+=f.scrollHeight-was
}
const enterSends=e=>op()&&!e.shiftKey&&!!window.matchMedia?.('(hover:hover) and (pointer:fine)').matches
function callReady(){
 // Возможности ещё не пришли — окно открываем: откажет, если что, сам сервер.
 if(!feats.known||feats.callback||current().call)return true
 toast(l('Нет подтверждённого номера в профиле','No verified phone number on your profile'))
 return false
}

// ── кадр без перерисовки поля ввода: клавиатура остаётся на месте ────────────
function softPaint(opts={}){
 if(!shown)return
 const pane=$('.as-chat')
 if(page!=='chat'||!pane||!current().id||pane.classList.contains('as-idle')||broken||!log())return paint(opts)
 if(modal||gesture){dirty=true;return}
 dirty=false
 book.sendFlow?.stop();book.editGlide?.stop();book.dust?.stop()
 const tpl=document.createElement('template')
 tpl.innerHTML=chat()
 const next=tpl.content.firstElementChild
 const part=(node,sel)=>node.querySelector(':scope>'+sel)
 for(const sel of ['.as-header','.as-context']){
   const a=part(pane,sel),b=part(next,sel)
   if(a&&b&&a.outerHTML!==b.outerHTML)a.replaceWith(b)
 }
 const info=node=>{const n=part(node,'.as-context')?.nextElementSibling;return n&&!n.classList.contains('as-log')?n:null}
 const ia=info(pane),ib2=info(next)
 if(ia&&ib2){if(ia.outerHTML!==ib2.outerHTML)ia.replaceWith(ib2)}
 else if(ia)ia.remove()
 else if(ib2)part(pane,'.as-log').before(ib2)
 const f=log(),end=atEnd(f),pos=f.scrollTop,high=f.scrollHeight
 const had=new Set(Array.from(f.querySelectorAll('.as-row'),r=>r.dataset.id))
 const html=part(next,'.as-log').querySelector('.as-feed').innerHTML
 if(f.innerHTML!==html){
   f.innerHTML=html
   if(had.size&&!opts.older)for(const r of f.querySelectorAll('.as-row'))if(!had.has(r.dataset.id))r.classList.add('as-enter')
 }
 if(opts.older)f.scrollTop=pos+f.scrollHeight-high
 else if(end||opts.bottom)latest()
 else{f.scrollTop=pos;const b=$('.as-latest');if(b)b.hidden=atEnd(f)}
 pinned=atEnd(f)
 const tail=node=>part(node,'.as-log').nextElementSibling
 const ca=tail(pane),cb=tail(next)
 const kind=n=>n?n.className.replace(' as-browsing','').replace(/\s+/g,' ').trim():''
 const same=ca&&cb&&kind(ca)===kind(cb)&&(ca.classList.contains('as-compose')||ca.outerHTML===cb.outerHTML)
 if(!same){
   if(ca&&cb)ca.replaceWith(cb);else if(ca)ca.remove();else if(cb)pane.append(cb)
   panel=''
   if(field())updateField()
 }
 pane.classList.toggle('as-in-edit',!!draft().edit)
 refreshQueue()
}
function hostClosed(){if(dirty&&shown)softPaint()}
function hostSync(){
 if(op()){
   if(page==='chat'&&!current().id&&!wide())page='queue'
   else if(page==='queue'&&wide())page='chat'
 }
 if(star()&&shown&&!current().id&&starBox.rows.length)queueMicrotask(starFirst)
 if(shown)hostCall('state',{page,wide:wide(),chat:page==='chat'&&!!current().id,counts,unread:unreadTotal})
}

// ── очередь оператора: кто в списке и в каком порядке — говорит сервер ───────
function queueFor(list,f,owner){
 const have=qrows[f]
 const base=have?[...new Set([...have,...(qtail[f]||[])])]:[]
 const q=queueLocal(base.filter(t=>t.id&&threads.includes(t)),f,owner)
 const urgent=t=>t.wait!=null||t.deliveryIssue||t.call
 return {rows:q.rows,count:counts||q.count,split:q.rows.filter(urgent).length,wait:!have}
}
const queueGhost=()=>'<div class="as-ghosts" aria-hidden="true">'+'<i></i>'.repeat(6)+'</div>'
const queueMore=f=>(qtail[f]?.length?qtailNext[f]:qnext[f])||0
const queueTail=()=>queueMore(filter)?button('qmore','Показать ещё','as-soft as-more'):''
async function queueLoad(more=false){
 if(!op())return
 const f=filter,who=asName()
 let before=''
 if(more){
   if(qbusy||!queueMore(f))return
   if((qlimit[f]||QPAGE)<QMAX)qlimit[f]=Math.min(QMAX,(qlimit[f]||QPAGE)+QPAGE)
   else before=queueMore(f)
   qbusy=true
   const b=$('.as-more');if(b)b.disabled=true
 }
 try{
   const r=await call(route('queue'),{params:{filter:f,as:who,limit:qlimit[f]||QPAGE,before}})
   if(who!==asName())return
   setMe(r.me?.name)
   const at=sentAt.get(r)
   const rows=(r.rows||[]).map(row=>staffRow(row,at))
   counts=r.counts||counts
   if(before){qtail[f]=[...(qtail[f]||[]),...rows];qtailNext[f]=r.next||0}
   else{
     qrows[f]=rows;qnext[f]=r.next||0
     if(!r.next){qtail[f]=[];qtailNext[f]=0}
   }
   if(broken==='queue'){broken='';if(page==='queue'||!current().id)paint()}
   online(true)
   if($('.as-queue'))refreshQueue()
   hostSync()
 }catch(e){
   if(e.network)online(false)
   if(!qrows[f]&&$('.as-queue')&&!broken){broken='queue';refreshQueue()}
 }finally{
   if(more){qbusy=false;const b=$('.as-more');if(b)b.disabled=false}
 }
}

// ── открыть переписку, вернуться, обновить ───────────────────────────────────
function unreadMark(t){
 const theirs=staff()?'client':'op',list=visible(t)
 const fresh=list.filter(m=>m.from===theirs&&m.seq>(t.readSeq??Infinity))
 return fresh.length&&fresh[0]!==list[0]?fresh[0].id:null
}
function enter(id,p='chat',back=false){
 // Как в пакете: раздел STAR уже на экране — значит, это переход внутри него
 // (к чату или обратно к списку), и фокус встаёт туда, откуда ушли.
 const returning=star()&&starBox.entered
 book.starAuto=false
 book.voice?.leave()
 clearPhotoRequest()
 close(false);auditId=null
 // Профиль закрыт и его данные сброшены раньше, чем на экране другой человек.
 book.staffProfile?.drop()
 const t=get(id)||NONE
 if(role==='client'&&!back&&tid&&tid!==t.id&&p==='chat')trail.push(tid)
 // Ушли к списку или к другому чату: ответ прежней переписки больше не ждём.
 if(star()&&(p!=='chat'||t.id!==tid))starSrc.cancelOpen()
 tid=t.id;page=p;broken='';panel='';expanded=false;marker=null;book.en=false
 // На широком экране STAR список и чат стоят рядом: кадр сам сделает страницу чатом.
 if((page==='chat'||(star()&&wide()))&&t.id){
   if(t.loaded){marker=unreadMark(t);t.unread=0}
   else broken='loading'
 }
 paint({bottom:true,enter:true,focus:false,returning})
 if(star())starBox.entered=true
 if(page!=='chat'||!t.id)return
 if(!t.loaded)return void loadThread(t)
 toMark()
 seen()
 void pollThread(t)
}
function toMark(){
 const mark=$('.as-date.as-gold'),f=log()
 if(!mark||!f||f.scrollHeight<=f.clientHeight)return
 f.scrollTop=Math.max(0,mark.offsetTop-f.offsetTop-12)
 pinned=atEnd(f)
 const b=$('.as-latest');if(b)b.hidden=pinned
}
async function loadThread(t){
 const gen=++t.gen
 const gone=()=>{if(t===current()&&page==='chat'&&shown&&!t.loaded){broken='gone';paint()}}
 try{
   const r=star()?await starFetch(t):await call(route('thread'),{params:{...keyOf(t),as:asName(),limit:PAGE}})
   if(gen!==t.gen)return
   // Источник STAR отбросил ответ, а переписку всё ещё ждут: её нет или она недоступна.
   // Отказали в доступе — экран уже на списке со сбоем, «не найден» тут ни при чём.
   if(!r)return starBox.locked?undefined:gone()
   if(r.key&&r.key!==t.key){
     const merged=tkeys.has(r.key)
     rekey(t,r.key)
     if(star()&&merged)starMap()
   }
   if(!t.loaded){t.messages=t.messages.filter(m=>!m.stub);t.loaded=true}
   if(r.order_id&&!t.order)t.order=r.order_id
   applyPage(t,r)
   online(true)
 }catch(e){
   if(gen!==t.gen)return
   if(e.status===404&&star())return gone()
   if(e.network)offline=true
   if(t===current()&&page==='chat'&&!t.loaded&&shown){broken='load';paint()}
   return
 }
 if(t!==current()||page!=='chat'||!shown)return
 marker=unreadMark(t)
 t.unread=0
 broken=''
 paint({bottom:true,focus:false})
 toMark()
 seen()
 hostCall('thread',{name:t.name,username:t.username,phone:t.phone,order:t.order,key:t.key,
   status:status(t),agent:t.agent,channel:t.channel,access:t.access})
}
function reload(){
 const t=current()
 broken=''
 if(op()&&(page==='queue'||!t.id)){paint();return void queueLoad()}
 if(!t.loaded)broken='loading'
 paint({bottom:true})
 void loadThread(t)
 if(op())void queueLoad()
 else if(star())void starLoad()
 else void loadThreads()
}
// От чего зависит экран переписки: поменялось — перерисовать, нет — не трогать.
function snapshot(t){
 return [t.phase,t.agent,t.call,t.rating,t.resolution,t.deliveryIssue,t.wait,t.orderStatus,t.name,t.channel,
   t.olderBusy,offline,t.messages.map(m=>[m.id,m.version,m.delivery,m.client_hidden_at,m.tg,m.tgEdit,
     m.images.length,m.quote,m.voice?.status,String(m.body||'').length].join()).join(';'),
   t.events.length,[...t.stubs.values()].map(s=>s.body).join('|')].join('§')
}
async function pollThread(t){
 if(!t.id||!t.loaded||t.busy||t.polling)return
 t.polling=true
 const gen=t.gen
 try{
   let more=true
   while(more&&gen===t.gen&&!t.busy){
     const r=await call(route('thread'),{params:{...keyOf(t),as:asName(),after_seq:t.cursor||0,after_change:t.changes||0}})
     if(gen!==t.gen||t.busy)break
     if(r.resync){
       // Сервер просит перечитать: история правок ушла дальше, чем мы помним.
       t.gen++;t.loaded=false;t.byId.clear();t.batches.clear();t.stubs.clear();t.events=[]
       t.messages=t.messages.filter(m=>m.delivery!=='ok');t.cursor=0;t.changes=0;t.oldest=null
       t.polling=false
       return void loadThread(t)
     }
     const before=t.lastSeq||0,was=snapshot(t)
     applyPage(t,r)
     more=!!r.has_more
     const got=t.messages.filter(m=>m.seq>before&&m.from===(staff()?'client':'op'))
     const open=t===current()&&page==='chat'&&shown
     const follow=open&&!broken&&atEnd(log())&&!document.hidden
     if(got.length&&!follow&&!staff())t.unread+=got.length
     if(open&&was!==snapshot(t)){
       softPaint()
       const b=$('.as-latest')
       if(got.length&&!follow&&b&&!atEnd(log())){b.hidden=false;b.innerHTML=icon('moreDown')+l('Новое','New')}
       if(got.length)haptic('light')
     }
     if(follow)seen()
   }
   online(true)
 }catch(e){if(e.network)online(false)}
 t.polling=false
}
function seen(){
 const t=current()
 if(!shown||!t.id||!t.loaded||star()||page!=='chat'||broken||document.hidden||!pinned)return
 const upto=t.lastSeq||0
 if(!upto||upto<=Math.max(t.readSent||0,t.readSeq||0))return
 t.readSent=upto
 call(route('read'),{body:{...keyOf(t),through_seq:upto,...(op()?{as:asName()}:{})}}).then(r=>{
   if(r.read_seq!=null)t.readSeq=Math.max(t.readSeq||0,r.read_seq)
   if(!staff())void loadThreads()
 },()=>{t.readSent=0})
}
async function loadOlder(){
 const t=current()
 if(!shown||!t.id||!t.loaded||!t.hasOlder||t.olderBusy||t.oldest==null||broken)return
 t.olderBusy=true
 const gen=t.gen
 softPaint({older:true})
 try{
   const r=await call(route('thread'),{params:{...keyOf(t),as:asName(),before_seq:t.oldest,limit:PAGE}})
   if(gen!==t.gen)return
   t.olderBusy=false
   applyPage(t,r)
 }catch{t.olderBusy=false}
 if(t===current()&&page==='chat'&&shown)softPaint({older:true})
}
async function loadThreads(){
 if(role!=='client')return null
 try{
   const r=await call(route('threads'))
   const had=voiceOn()
   feats={...feats,...(r.features||{}),known:true}
   for(const row of r.threads||[])clientRow(row)
   unreadTotal=r.unread_total||0
   online(true)
   hostCall('unread',unreadTotal)
   if(!shown)return r
   // Переписка ещё грузится или не загрузилась, а её состояние уже известно из списка.
   const sub=broken&&page==='chat'&&current().id&&$('.as-chat>.as-header small')
   if(sub)sub.textContent=status(current())
   const body=modal==='conversations'&&over.querySelector('.as-sheet-body')
   if(body){
     const tpl=document.createElement('template')
     tpl.innerHTML=dialog()
     const fresh=tpl.content.querySelector('.as-sheet-body')
     if(fresh&&fresh.innerHTML!==body.innerHTML)body.innerHTML=fresh.innerHTML
   }
   const more=$('.as-chat .as-title-more')
   if(more){
     const tpl=document.createElement('template')
     tpl.innerHTML=threadsBadge()
     if(tpl.content.firstElementChild.outerHTML!==more.outerHTML)more.replaceWith(tpl.content.firstElementChild)
   }
   // Микрофон появляется, когда сервер сказал, что принимает записи.
   if(!had&&voiceOn()&&page==='chat'&&$('.as-compose')&&!$('.as-record')&&!$('.as-voicebox')&&!$('.as-editbox')&&
      document.activeElement!==field()&&!panel)refresh()
   return r
 }catch(e){if(e.network)online(false);return null}
}
async function tick(){
 if(!shown||document.hidden||!root.isConnected||pollBusy)return
 if(op()&&asked!==asName()){forget();paint()}
 // Страница сняла доступ (сменился вход, экран заперт): запросов нет, профиль закрыт.
 if(staff()&&!hostAllows()){
   if(modal==='person'||modal==='manage')close(false)
   book.staffProfile?.drop()
   return
 }
 pollBusy=true
 pollTicks++
 try{
   const jobs=[]
   if(page==='chat'&&current().id)jobs.push(pollThread(current()))
   if(role==='client'&&pollTicks%4===0)jobs.push(loadThreads())
   if(op())jobs.push(queueLoad())
   if(star()&&(page==='inbox'||wide()||pollTicks%4===0))jobs.push(starLoad())
   await Promise.all(jobs)
 }finally{pollBusy=false}
}
function pollNow(){pollBusy=false;return tick()}

// ── отправка ─────────────────────────────────────────────────────────────────
async function asBlob(src){
 if(src.startsWith('data:')){
   const [head,data]=src.split(','),mime=/data:([^;,]+)/.exec(head)?.[1]||'image/jpeg'
   const raw=atob(data),buf=new Uint8Array(raw.length)
   for(let i=0;i<raw.length;i++)buf[i]=raw.charCodeAt(i)
   return new Blob([buf],{type:mime})
 }
 if(src.startsWith('aid:'))return blobOf(route('photo')+encodeURIComponent(src.slice(4)))
 return (await fetch(src)).blob()
}
function form(fields){
 const f=new FormData()
 for(const [k,v] of Object.entries(fields)){
   if(v==null||v==='')continue
   if(v instanceof Blob)f.append(k,v,k==='audio'?'voice':'photo.jpg');else f.append(k,String(v))
 }
 return f
}
async function deliver(t,m){
 const base={...keyOf(t),lang,...(op()?{as:asName(),responds_through_seq:m.through}:{})}
 const quoted=m.quote?(t.messages.find(x=>x.id===m.quote)?.sid||t.stubs.get(m.quote)?.sid||''):''
 let last=null
 if(m.voice?.blob){
   last=await call(route('voice'),{form:form({...base,audio:m.voice.blob,client_msg_id:m.nonce,reply_to_id:quoted})})
   hydrate(t,last.message)
 }else if(m.images.length){
   const many=m.images.length>1,local=m.images.slice()
   m.sent=m.sent||[]
   for(let i=0;i<local.length;i++){
     if(m.sent[i])continue
     const blob=await asBlob(local[i])
     last=await call(route('image'),{form:form({...base,image:blob,caption:i?'':tx(m.body),
       batch_id:many?m.nonce:'',batch_index:many?i:'',client_msg_id:many?m.nonce+'-'+i:m.nonce,
       reply_to_id:i?'':quoted})})
     m.sent[i]=last.message
     if(last.state)applyState(t,last.state)
   }
   // Свои снимки уже на экране: их и оставляем, заново с сервера не тянем.
   m.sent.forEach((s,i)=>{
     const src=local[i]
     if(s?.attachment_id&&src&&!src.startsWith('aid:')&&!shots.get(s.attachment_id)?.url)shots.set(s.attachment_id,{url:src})
   })
   for(const s of m.sent)hydrate(t,s)
   m.sent=null
 }else{
   last=await call(route('send'),{body:{...base,text:tx(m.body),client_msg_id:m.nonce,reply_to_id:quoted}})
   hydrate(t,last.message)
 }
 if(last?.state)applyState(t,last.state)
 if(!staff()){
   t.prospect=false
   if(t.phase==='done'){t.phase=t.agent?'work':'new';t.rating=false;t.resolution=''}
   else if(t.phase==='answered')t.phase='work'
 }
 settle(t)
}
function attempt(m,t){
 if(m.delivery==='pending')return
 m.delivery='pending'
 if(!m.nonce)m.nonce=nonce()
 if(op()){m.mine=true;if(m.through==null)m.through=t.lastSeq||t.inbound||0}
 t.busy++
 const done=ok=>{
   t.busy--
   if(!t.messages.includes(m))return
   m.delivery=ok?'ok':'error'
   if(t.id===tid&&page==='chat'&&shown&&log()&&!broken){
     const target=findRow(m.id)
     if(target&&!modal){
       const follow=atEnd(log())
       target.outerHTML=bubble(t,m)
       if(ok)findRow(m.id)?.querySelector('.as-stamp svg')?.classList.add('as-accepted')
       if(follow)latest()
       const header=$('.as-chat .as-header small')
       if(header)header.textContent=chatSubtitle(t)
       if(!op()&&t.phase!=='done')$('.as-rating')?.remove()
       // Первый ответ оператора делает обращение его: вместо «Взять» встаёт поле.
       if(ok&&!$('.as-compose'))softPaint()
     }else softPaint()
   }
   refreshQueue()
   if(ok){
     void pollNow()
     if(!staff())void loadThreads()
   }
 }
 deliver(t,m).then(()=>{online(true);done(true)},e=>{
   const why=reason(e)
   if(e.network)offline=true
   else if(e.status===413&&!m.voice)toast(l('Сократите сообщение','Shorten your message'))
   else if(e.status===413||why==='bad_voice')toast(l('Запись не принята. Запишите ещё раз.','Recording rejected. Please record again.'))
   else if(e.status===429)toast(l('Слишком часто. Подождите немного.','Too many messages. Please wait a moment.'))
   else if(why==='banned')setTimeout(()=>{if(shown&&!modal)show('gate')},0)
   else if(why==='voice_off')toast(l('Голосовые сейчас недоступны','Voice messages are unavailable right now'))
   done(false)
 })
}
async function saveEdit(){
 const t=current(),d=draft(),e=d.edit
 if(!e||e.saving)return
 const m=visible(t).find(x=>x.id===e.id)
 const text=String(e.text||'').trim()
 if(!m||!m.sid){e.issue=l('Правка больше недоступна','Editing no longer available');refresh({focus:true});return}
 if((!text&&!m.images.length)||text===String(e.original||'').trim())return
 if(text.length>(op()?3000:1000))return toast(l('Сократите сообщение','Shorten your message'))
 e.saving=true;e.issue='';e.request=e.request||nonce()
 const b=$('.as-editbox .as-send');if(b)b.disabled=true
 t.busy++
 try{
   const r=await call(route('edit'),{body:{...keyOf(t),message_id:m.sid,expected_version:e.version,
     request_id:e.request,[m.images.length?'caption':'text']:text,...(op()?{as:asName()}:{})}})
   hydrate(t,r.message);settle(t)
   online(true)
   e.saving=false
   if(current()===t&&page==='chat'&&draft(t).edit===e){endEdit(true);haptic('success')}
   else{if(draft(t).edit===e)draft(t).edit=null;softPaint()}
 }catch(err){
   e.saving=false
   if(draft(t).edit!==e)return
   if(err.status===409){
     e.request=''
     t.busy--
     await pollThread(t)
     t.busy++
     const now=t.messages.find(x=>x.id===e.id)
     if(now){e.original=tx(now.body);e.version=now.version??e.version}
     e.issue=l('Сообщение уже изменено. Сверьте текст перед сохранением.','Message changed. Review the current version before saving.')
   }else if(err.status===403||err.status===404)e.issue=l('Правка больше недоступна','Editing no longer available')
   else if(err.network){offline=true;e.issue=l('Нет сети. Подключитесь и сохраните ещё раз.','Offline. Reconnect and save again.')}
   else e.issue=l('Не удалось сохранить','Couldn’t save changes')
   if(current()===t&&page==='chat'&&draft(t).edit===e){refresh({focus:true});haptic('error')}
 }finally{t.busy--}
}
async function hideAsk(t,m){
 const menu=over.querySelector('.as-popmenu')
 if(!menu||modal!=='context'||!canHideSent(t,m)||m.id!==focusId||menu.dataset.confirm!==String(m.id))return
 const yes=menu.querySelector('.as-hide-yes')
 if(!yes||yes.disabled)return
 yes.disabled=true
 m.hiding=true
 const parts=m.parts?.length?m.parts.slice():[{sid:m.sid}]
 try{
   for(const p of parts)await call(route('hide'),{body:{...keyOf(t),message_id:p.sid}})
   online(true)
 }catch(e){
   m.hiding=false
   if(e.network)offline=true
   haptic('error')
   const word=e.network?l('Нет сети. Сообщение осталось в чате.','Offline. The message is still in your chat.'):
     l('Не удалось удалить. Сообщение осталось в чате.','Could not delete. The message is still in your chat.')
   const detail=menu.isConnected&&modal==='context'&&menu.querySelector('#as-hide-detail')
   if(!detail)return toast(word)
   detail.setAttribute('role','alert');detail.hidden=false;detail.textContent=word
   yes.disabled=false
   menu.reflow?.()
   menu.querySelector('.as-hide-no')?.focus({preventScroll:true})
   return
 }
 const live=modal==='context'&&menu.isConnected&&current()===t&&page==='chat'&&canHideSent(t,m)
 if(live)removeFromChat(t,m)
 for(const p of parts)t.byId.delete(p.sid)
 if(m.voice)book.voice?.release(m.voice)
 t.messages=t.messages.filter(x=>x!==m)
 if(!live){if(modal==='context')close(false);softPaint()}
 void loadThreads()
}

// ── действия с обращением ────────────────────────────────────────────────────
const sorry=()=>toast(l('Не удалось выполнить. Попробуйте ещё раз.','Something went wrong. Please try again.'))
async function threadAct(k,t,arg){
 if(offline)return toast(l('Нет сети','Offline'))
 if(t.acting||star())return
 t.acting=true
 try{
   if(!staff()){
     if(k!=='helped'&&k!=='reopen')return
     const r=await call(route('feedback'),{body:{...keyOf(t),resolution_id:t.resolution,helped:k==='helped'}})
     if(r.thread)clientRow(r.thread)
     t.rating=k==='helped'
   }else{
     const body={key:t.key,as:asName(),request_id:nonce()}
     if(k==='claim')body.action=t.agent&&t.agent!==me?'handover':'take'
     else if(k==='handover'){
       const who=people[Number(arg)]
       if(!who)return
       body.action='assign';body.to=who.sid;body.expected_revision=t.revision
     }else if(k==='resolve'){body.action='resolve';body.expected_revision=t.revision}
     else if(k==='reopen')body.action='reopen'
     else return
     const r=await call(route('action'),{body})
     applyState(t,r.state)
     if(Array.isArray(r.notes))t.note=r.notes.at(-1)?.text||''
   }
   online(true)
   close(modal!=='manage');paint({bottom:true})
   void pollNow()
 }catch(e){
   const why=reason(e)
   if(e.network){offline=true;toast(l('Нет сети','Offline'));softPaint()}
   else if(why==='taken'){toast('Уже ведёт '+(e.payload.by||'другой оператор'));close();void fresh(t)}
   else if(why==='cannot_resolve'){toast('Сначала ответьте клиенту и обработайте заявки');close();void fresh(t)}
   else if(why==='stale'){
     toast(l('Обращение изменилось. Проверьте и повторите.','This conversation has changed. Please review and try again.'))
     close();void fresh(t)
   }else sorry()
 }finally{t.acting=false}
}
async function fresh(t){
 await pollThread(t)
 if(op())await queueLoad()
 else await loadThreads()
 if(t===current()&&page==='chat'&&shown&&!modal)paint()
}
async function callAsk(k,t){
 if(offline)return toast(l('Нет сети','Offline'))
 if(k==='called'&&t.agent!==me)return toast('Сначала возьмите обращение')
 if(k==='called'?!op():role!=='client')return
 if(t.acting)return
 t.acting=true
 try{
   if(op()){
     const r=await call(route('action'),{body:{key:t.key,as:asName(),action:'callback_done',request_id:nonce()}})
     applyState(t,r.state)
   }else{
     const r=await call(route('callback'),{body:{...keyOf(t),want:k==='request'}})
     if(r.thread)clientRow(r.thread)
     t.call=k==='request'
     if(t.call)t.prospect=false
   }
   online(true)
   t.acting=false
   if(t===current()&&shown)act(k+':ok')
   void pollNow()
 }catch(e){
   const why=reason(e)
   if(e.network){offline=true;toast(l('Нет сети','Offline'))}
   else if(why==='no_phone'){close();toast(l('Нет подтверждённого номера в профиле','No verified phone number on your profile'))}
   else if(why==='no_call'){t.call=false;close();paint({focus:false})}
   else if(why==='banned'){close();show('gate')}
   else sorry()
 }finally{t.acting=false}
}
async function noteSave(t){
 const box=$('.as-memo'),text=box?.value.trim()
 if(!box||!text||text===t.note)return close()
 try{
   const r=await call(route('action'),{body:{key:t.key,as:asName(),action:'note',text,request_id:nonce()}})
   applyState(t,r.state)
   t.note=r.notes?.at(-1)?.text||text
   close();toast('Заметка сохранена для команды')
 }catch(e){toast(e.network?'Нет сети':'Не удалось сохранить заметку')}
}
async function tgRetry(t,m){
 if(!m?.tg||!m.sid||m.retrying)return
 if(offline)return toast('Нет сети')
 m.retrying=true
 try{
   const failed=m.parts?.filter(p=>p.tg)
   for(const p of failed?.length?failed:[{sid:m.sid}]){
     const r=await call(route('retry'),{body:{key:t.key,message_id:p.sid,as:asName()}})
     hydrate(t,r.message);applyState(t,r.state)
   }
   settle(t)
   toast(m.tg?'Telegram не принял сообщение':'Повтор принят Telegram')
 }catch(e){toast(e.network?'Нет сети':'Не удалось повторить')}
 m.retrying=false
 if(t===current()&&page==='chat'&&shown)softPaint()
 refreshQueue()
}
function hostAct(k,arg,t,d,m,j){
 switch(k){
 case 'hostOrder':close(false);hostCall('order',t.order,t.key);return true
 case 'hostClient':close(false);hostCall('client',t.key,{name:t.name,username:t.username,phone:t.phone});return true
 case 'starRetry':void starLoad(true);return true
 case 'qmore':void queueLoad(true);return true
 case 'conversations':void loadThreads();return false
 case 'view':{
   const src=m?.images?.[Number(j)]
   if(typeof src==='string'&&src.startsWith('aid:')){photoLoad(src.slice(4),true);return true}
   return false}
 case 'search':find.rows=[];find.done='';return false
 default:return false
 }
}
function goBack(){
 if(modal)return close()
 if(book.voice?.capture){
   const c=book.voice.capture
   if(c.wait)return book.voice.discard()
   if(c.ctrl)return c.ctrl.stop()
   return toast(l('Отправьте или удалите запись','Send or discard the recording'))
 }
 if(auditId)return setAudit(auditId)
 if(draft().edit)return endEdit()
 if(panel)return toggle('')
 if(expanded)return fold()
 if(op()&&page==='chat'&&current().id)return wide()?enter(0,'chat'):enter(tid,'queue')
 if(star()){
   // Из чата — к списку; в списке сначала снимается поиск и фильтр; дальше — туда, откуда пришли.
   if(page==='chat'&&current().id&&!wide())return enter(tid,'inbox')
   if(book.starInbox?.back())return
 }
 if(role==='client'&&trail.length)return enter(trail.pop(),'chat',true)
 exiting=true
 hostCall('exit')
}

// ── профиль клиента: оператор и STAR ─────────────────────────────────────────
// Профилю нужна переписка такой, какой её отдал сервер: ключ, клиент, соседние
// переписки. Номер аккаунта живёт только в памяти — в ключе и в этих строках;
// в разметку идут местные номера строк, на экран — имя.
const uidOf=key=>/^([1-9]\d*)(?:_|$)/.exec(String(key||''))?.[1]||''
const hostAllows=()=>{try{return !CFG.authorized||CFG.authorized()!==false}catch{return false}}
let card=null
function staffThread(){
 const t=current()
 if(!staff()||!shown||page!=='chat'||broken||!t.id||!t.loaded||t.temp||!t.client||!uidOf(t.key))return null
 // Одна ссылка на всё время, пока открыта эта переписка: опрос меняет её поля, а не её саму.
 if(card?.key!==t.key)card={key:t.key}
 const last=visible(t).at(-1)
 return Object.assign(card,{order_id:t.order||'',client:t.client,others:op()?t.others||[]:[],
   last_text:last?bodyText(last):'',last_ts:t.updated?new Date(t.updated).toISOString():''})
}
if(staff())book.staffProfile=createStaffProfile({role,current:staffThread,
 authorized:r=>r===role&&shown&&hostAllows(),
 request:path=>call(path),
 ownerRows:()=>starSrc?.ownerRows()||[],
 openThread:key=>{const t=threadOf(key,true);if(t.id!==tid||page!=='chat')enter(t.id)}})

// ── STAR: раздел «Чаты» — список и переписка, только чтение ──────────────────
// Список отдаёт прежняя ручка владельца, дополненная именем ответственного и
// началом ожидания; переписку — новая: с фото, записями, правками и служебными
// строками. Какой ответ ещё нужен, а какой устарел, решает источник дополнения.
const starAsk=(path,o={})=>path===route('list')?call(path):call(route('thread'),{params:{...(o.params||{}),limit:PAGE}})
const starSrc=star()?createStarSource({authorized:r=>r==='star'&&shown&&hostAllows(),request:starAsk}):null
const starBox={raw:[],keys:[],rows:[],handles:new Map(),phase:'loading',got:false,busy:null,entered:false,locked:false}
const starNow=()=>starSrc?starSrc.now():Date.now()
const starRows=()=>starBox.rows
const starPhase=()=>starBox.phase
// Строки списка под местными номерами переписок: по ним и открывается чат, и
// ставится отметка «открыт сейчас». Чата нет в списке — отметки нет ни у кого.
function starMap(){
 const handles=new Map()
 starBox.rows=starBox.raw.map((r,i)=>{
   const t=threadOf(starBox.keys[i],true)
   handles.set(t.id,r.id)
   t.order=r.order
   if(!t.loaded){t.name=r.name;t.username=r.username}
   // Отметки для шапки чата, пока сама переписка не пришла: клиент без номера аккаунта.
   const m=marks.get(uidOf(t.key))
   if(m&&!t.client)t.client={verified:m.verified,banned:m.banned}
   if(r.updated)t.updated=Math.max(t.updated||0,r.updated)
   return {...r,id:t.id}
 })
 starBox.handles=handles
}
async function starLoad(retry=false){
 if(!star()||!shown)return
 if(starBox.busy)return starBox.busy
 if(retry&&starBox.phase==='error'){starBox.phase='loading';starShow()}
 const run=starBox.busy=(async()=>{
   try{
     const at=++markSeq
     const rows=await starSrc.list()
     // Сервер отказал (401/403): списка нет и не будет, пока доступ не вернут, — «Повторить».
     if(!rows&&starBox.locked){starBox.phase='error';return}
     const keys=rows&&starSrc.ownerRows()
     if(!rows||!shown||!keys||keys.length!==rows.length)return
     starBox.raw=rows;starBox.keys=keys.map(k=>k.key)
     rows.forEach((r,i)=>markSet(uidOf(starBox.keys[i]),r,at))
     starMap()
     starBox.phase='ready';starBox.got=true;starBox.locked=false
     online(true)
   }catch(e){
     if(e.network)online(false)
     // Последний удачный список остаётся на экране; не было ни одного — «Повторить».
     if(!starBox.got)starBox.phase='error'
   }
 })()
 try{await run}finally{if(starBox.busy===run)starBox.busy=null}
 starShow()
}
function starShow(){
 if(!star()||!shown)return
 book.starInbox?.show(starBox.rows,page==='chat'&&wide()?tid:null,starBox.phase)
 starFirst()
}
// Широкий экран, прямого входа не было: первая строка открывается сама — и
// считается выбранной не человеком: сузили экран — снова список.
function starFirst(){
 if(!star()||!shown||!wide()||modal||current().id||starBox.phase!=='ready'||!starBox.rows.length)return
 enter(starBox.rows[0].id,'inbox')
}
function starPick(id){
 if(!star()||!starBox.handles.has(id)||!get(id))return
 if(page==='chat'&&id===tid){book.starAuto=false;return}
 haptic('select');enter(id)
}
async function starFetch(t){
 const h=starBox.handles.get(t.id)
 let r=await(h!=null?starSrc.open(h):t.temp?starSrc.byOrder(t.order):starSrc.byKey(t.key))
 // Пока ответ ехал, строка выпала из свежего списка: спрашиваем по ключу.
 if(!r&&h!=null&&!starBox.handles.has(t.id)&&t===current()&&page==='chat'&&shown)r=await starSrc.byKey(t.key)
 return r
}
// Выход из раздела: поиск, фильтр и место в списке кончаются здесь же, а с ними
// переписки, снимки и записи — в памяти страницы от чужих чатов ничего не остаётся.
function starWipe(){
 book.starInbox?.reset()
 starSrc.drop()
 for(const t of threads)for(const m of t.messages)if(m.voice)book.voice?.release(m.voice)
 for(const x of shots.values())if(x.url?.startsWith('blob:'))URL.revokeObjectURL(x.url)
 shots.clear()
 threads=[NONE];tkeys.clear();alias.clear();drafts.clear();marks.clear()
 tid=0;page='inbox';broken='';auditId=null;card=null
 Object.assign(starBox,{raw:[],keys:[],rows:[],handles:new Map(),phase:'loading',got:false})
}
function starForget(){
 starWipe()
 Object.assign(starBox,{entered:false,locked:false})
 stack.replaceChildren()
 ui.classList.remove('as-star-mode','as-split')
}
// Сервер отказал владельцу (401/403) — прав больше нет. Экран забывает всё, что показывал:
// список, переписки, снимки, записи, поиск — и остаётся на списке с «Повторить»; опрос
// сам увидит, если доступ вернули. Пока отказ длится, экран заново не рисуется.
function starDenied(){
 if(!star()||!shown)return
 if(starBox.locked&&starBox.phase==='error'&&!starBox.raw.length&&!current().id)return
 starBox.locked=true
 try{book.voice?.leave()}catch{}
 if(modal)close(false)
 book.staffProfile?.drop()
 starWipe()
 starBox.phase='error'
 paint()
}

// ── вход со страницы ─────────────────────────────────────────────────────────
root.addEventListener('scroll',e=>{
 const f=log()
 if(f&&e.target===f&&f.scrollTop<160)void loadOlder()
},true)
// Печатает ли человек: фокус стоит в поле ввода этого экрана. Без него клавиатуры на телефоне нет.
function typing(a){
 return !!a&&host.contains(a)&&(a.tagName==='TEXTAREA'||a.isContentEditable===true||
  a.tagName==='INPUT'&&!/^(?:button|checkbox|color|file|hidden|image|radio|range|reset|submit)$/i.test(a.type||''))
}
// Клавиатура открыта — отступа под полем ввода нет: низ видимой части уже не край телефона.
// В браузере окно при этом прежнее, короче становится его видимая часть. В телеграме на телефоне
// короче становится само окно, видимая часть с ним совпадает, и по разнице между ними клавиатуру
// не увидеть. Поэтому сравниваем видимую высоту с самой большой, какая была у окна при этой
// ширине; повернули экран — отсчёт заново. Высоту помним и между открытиями экрана поддержки.
// Замер видимой части опаздывает: клавиатуру убрали, а он ещё прежний. Поэтому без фокуса в поле
// ему не верим — берём высоту самого окна, а месту экрана говорим, печатает ли человек (as-typing):
// по замеру экран сжимается только тогда (правило в host.css). Куда ушёл фокус, говорит само событие:
// document.activeElement в этот миг у разных браузеров разный. as-sheet — шторка телеграма развёрнута
// не до конца, видна только часть окна.
function keyboard(e){
 const v=window.visualViewport
 const busy=typing(e?.type==='focusout'?e.relatedTarget:document.activeElement)
 host.classList.toggle('as-typing',busy)
 host.classList.toggle('as-sheet',globalThis.Telegram?.WebApp?.isExpanded===false)
 if(v&&Math.abs(v.scale-1)>.01)return
 const wide=window.innerWidth,seen=busy?v?.height||window.innerHeight:Math.max(window.innerHeight,v?.height||0)
 if(keyboard.wide!==wide){keyboard.wide=wide;keyboard.tall=0}
 keyboard.tall=Math.max(keyboard.tall,window.innerHeight,seen)
 host.classList.toggle('as-kb',keyboard.tall-seen>120)
}
function start(){
 if(shown)return
 shown=true
 bridge=mountAmbarSupport({container:host,onBack:CFG.backButton?()=>API.back():null,onVisible:()=>void pollNow()})
 window.visualViewport?.addEventListener('resize',keyboard)
 window.addEventListener('resize',keyboard)
 host.addEventListener('focusin',keyboard)
 host.addEventListener('focusout',keyboard)
 globalThis.Telegram?.WebApp?.onEvent?.('viewportChanged',keyboard)
 keyboard()
 pollId=setInterval(tick,role==='client'?3000:role==='op'?4000:8000)
}
const API={
 // Клиент: {order:'AMB…'} — переписка заказа, без него — общий вопрос, {link} — из кнопки бота.
 // Оператор: без аргументов — очередь, {key} — сразу переписка.
 // STAR: без аргументов — список «Чаты», {key} или {order} — сразу переписка.
 open(o={}){
   lang=CFG.lang?.()==='en'?'en':'ru'
   if(op()&&asked!==asName())forget()
   start()
   bridge?.dismissKeyboard?.()
   if(role==='client'){
     trail=[]
     const oid=o.order&&o.order!=='general'?String(o.order):''
     let t=alias.get('o:'+oid)
     if(!t){t=threadOf('?'+oid,true);t.temp=true;t.order=oid;alias.set('o:'+oid,t)}
     tid=0
     enter(t.id)
     const first=loadThreads()
     if(o.link)void first.then(()=>{
       const hit=threads.find(x=>x.link&&x.link===o.link)
       if(hit&&hit!==current()&&shown){tid=0;enter(hit.id);trail=[]}
     })
     return
   }
   if(op()){
     const t=o.key?threadOf(String(o.key),true):null
     if(t)enter(t.id);else paint({bottom:true})
     void queueLoad()
     return
   }
   // STAR: без аргументов — список чатов; {key} или {order} — сразу переписка.
   // Список и нужная переписка грузятся независимо: чата может не быть среди последних.
   const order=o.order?String(o.order).replace(/^#/,''):''
   let t=o.key?threadOf(String(o.key),true):null
   if(!t&&order){
     t=threads.find(x=>x.id&&x.order===order)
     if(!t){t=threadOf('?'+order,true);t.temp=true;t.order=order}
   }
   if(t)enter(t.id);else enter(tid,'inbox')
   void starLoad()
 },
 close(){
   if(!shown)return
   try{book.voice?.leave()}catch{}
   if(modal)close(false)
   book.staffProfile?.drop()
   if(star())starForget()
   shown=false
   clearInterval(pollId);pollId=0
   window.visualViewport?.removeEventListener('resize',keyboard)
   window.removeEventListener('resize',keyboard)
   host.removeEventListener('focusin',keyboard)
   host.removeEventListener('focusout',keyboard)
   globalThis.Telegram?.WebApp?.offEvent?.('viewportChanged',keyboard)
   bridge?.destroy();bridge=null
 },
 // «Назад» страницы: true — экран поддержки сам закрыл меню, историю правок или
 // вернулся к списку; false — закрывать нечего, человек уходит туда, откуда пришёл.
 back(){
   if(!shown)return false
   exiting=false
   goBack()
   return !exiting
 },
 compose(){if(shown&&op())act('search')},
 refresh:()=>pollNow(),
 shown:()=>shown,
 unread:()=>unreadTotal,
 root
}
