/* Экран поддержки AMBAR. Собран tools/build_support_ui.py из support_ui/ — руками не править. */
(function(){'use strict';
const SHELL='<div id="as-support" lang="ru"><div class="as-stage"><div class="as-ui" aria-label="Поддержка AMBAR"><div class="as-stack"></div><div class="as-over"></div><div class="as-hidden-status" role="status" aria-live="polite"></div><div class="as-toast" role="status" aria-live="polite"></div><input class="as-files" aria-label="Выбрать фото" type="file" accept="image/*" multiple hidden><input class="as-camera" aria-label="Сделать снимок" type="file" accept="image/*" capture="environment" hidden></div></div></div>';
let made=null;
window.AmbarSupport={mount:function(host,cfg){
if(made)return made;
host.innerHTML=SHELL;
const root=host.querySelector('#as-support');
const paths={
  mic:'M8 6a4 4 0 0 1 8 0v5a4 4 0 0 1-8 0zM4.6 10.5v1a7.4 7.4 0 0 0 14.8 0v-1M12 19v3',
  play:'M7 5.1Q7 3 9 4.2L20 11q1.7 1 0 2L9 19.8q-2 1.2-2-.9Z',
  pause:'M6 5h4v14H6zM14 5h4v14h-4z',
  stop:'M5 7q0-2 2-2h10q2 0 2 2v10q0 2-2 2H7q-2 0-2-2z',
  transcript:'M3 6h18M3 12h18M3 18h11',
  left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',
  history:'M3 11a9 9 0 1 1 2.3 7M3 5v6h5M12 7v5l3.5 2',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  yes:'M5 12.5l4.5 4.5L19 7',circle:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
  info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 8v5m0 3h.01',
  minus:'M4 12h16',plus:'M4 12h16M12 4v16',x:'M6 6l12 12M18 6L6 18',
  qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM21 14v3M14 21h3M21 21h.1',
  scan:'M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3M3 12h18',
  doc:'M6 2.5h8L19 8v12a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 20V4a1.5 1.5 0 0 1 1-1.5ZM14 3v5h5M9 12h6m-6 4h4',
  layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  home:'M3 10l9-7 9 7v10H3zM9 20v-7h6v7',area:'M4 21V7l8-4 8 4v14M2 21h20M9 9h1m4 0h1m-6 4h1m4 0h1m-5 8v-4h4v4',
  box:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5V13',
  bottle:'M10 2h4v7c0 2 3 2 3 5v7H7v-7c0-3 3-3 3-5zM10 5h4M7 14h10M7 18h10',
  finance:'M3 20h18M4 15l6-6 4 4 6-8m-6 0h6v6',
  grid:'M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z',
  menu:'M5 12h.1m6.8 0h.1m7 0h.1',more:'M3 6h10m4 0h4M3 17h4m4 0h10M13 4v4h4V4zM7 15v4h4v-4z',
  user:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-1a8 6 0 0 1 16 0v1',
  undo:'M9 4l-6 6 6 6M3 10h11a6 6 0 0 1 6 6v3',
  search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5L21 21',
  reset:'M21 5v6h-6m6 0a9 9 0 1 0-1.5 6',
  bot:'M3 6l17-4 1 1-3 18-6-5-4 3v-6L3 6zM8 13L20 3',
  swap:'M3 7h17l-4-4m5 14H4l4 4',
  wifi:'M3 8a15 15 0 0 1 18 0M6 12a10 10 0 0 1 12 0m-9 4a5 5 0 0 1 6 0m-3 4h.01M3 3l18 18',
  money:'M2 5h20v14H2zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M5 12h.1m13.8 0h.1',
  hiddenEye:'M3 3l18 18M9.7 4.5a10 10 0 0 1 2.3-.25C18 4.25 22 12 22 12a20 20 0 0 1-3.5 4.5M6.1 6.2A18 18 0 0 0 2 12s4 7.75 10 7.75q2.7 0 4.9-1.7M9.88 9.88a3 3 0 0 0 4.24 4.24',
  trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15m-7 4v7m4-7v7',
  arrow:'M3 12h18m-7-7l7 7-7 7',
  date:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4m-9 7h1m3 0h1m3 0h1'
}
function icon(k,w=18,cl=''){
  return '<svg width="'+w+'" height="'+w+'" class="lineicon '+cl+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(k==='menu'?3:1.75)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>'
}
Object.assign(paths,{
  msgReply:'M9.6 4.6 2.5 11l7.1 6.4v-4c6.1-.2 9.5 1.4 11.6 6.2-.1-7.7-4-11.4-11.6-11.3V4.6Z',
  msgEdit:'M11.7 4.5H7q-4 0-4 4v8.4q0 4 4 4h8.5q4 0 4-4V12M9 15l.75-3.4L18.5 2.85a1.65 1.65 0 0 1 2.3 0l.4.4a1.65 1.65 0 0 1 0 2.3l-8.8 8.74L9 15ZM17.1 4.3l2.65 2.65',
  msgCopy:'M7.7 6q0-3.6 3.6-3.6h6.1Q21 2.4 21 6v8q0 3.6-3.6 3.6h-6.1q-3.6 0-3.6-3.6ZM4.5 6.5q-1.7.6-1.7 3.2V18q0 3.5 3.6 3.5h6.5q2.3 0 3.1-1.45',
  lensCam:'M7.4 6.9l1.3-2.1Q9.2 4 10.4 4h3.2q1.2 0 1.7.8l1.3 2.1h2.1q3.3 0 3.3 3.3v6.4q0 3.4-3.4 3.4H5.4Q2 20 2 16.6v-6.4q0-3.3 3.3-3.3zM15.7 13a3.7 3.7 0 1 1-7.4 0 3.7 3.7 0 0 1 7.4 0',
  library:'M5.7 8.9q0-3 3-3h10q3 0 3 3v7.4q0 3-3 3h-10q-3 0-3-3zM2.4 14.8V6.7q0-4.1 4.1-4.1h10.1M5.9 16.1l4-3.9 3.5 3.3 4.1-4.2 4 4M13.9 9.8a.65.65 0 1 1-1.3 0 .65.65 0 1 1 1.3 0',

  headset:'M3 15v-4a9 9 0 0 1 18 0v5q0 5-6 5h-3M3 11h2q2 0 2 2v3q0 2-2 2H4q-1 0-1-2zm18 0h-2q-2 0-2 2v3q0 2 2 2h1q1 0 1-2z',
  chat:'M21 12a9 9 0 0 1-13 8l-5 1 1-5a9 9 0 1 1 17-4M8 10h8m-8 4h5',
  phone:'M7 3H4a2 2 0 0 0-2 2c0 9 8 17 17 17a2 2 0 0 0 2-2v-3l-5-2-2 2a16 16 0 0 1-7-7l2-2zM15 3h6v6m-6 0 6-6',
  picture:'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zM9 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0M3 17l5-5 3 3 5-6 5 6',
  cam:'M5 6h2l2-3h6l2 3h2q3 0 3 3v9q0 2-3 2H5q-3 0-3-2V9q0-3 3-3M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
  clip:'M8 8V4q0-2 2-2h9q2 0 2 2v9q0 2-2 2h-3M5 8h8q2 0 2 2v10q0 2-2 2H5q-2 0-2-2V10q0-2 2-2Z',
  send:'M12 20V4m-7 7 7-7 7 7',moreDown:'M12 4v16m-7-7 7 7 7-7',
  bus:'M2 6h13v12H9m-5 0H2V6m13 4h4l3 5v3h-2M8 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0m12 0a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
  quick:'M13 2 4 14h7l-1 8 10-12h-8z',
  mail:'M3 5h18v14H3zM3 6l9 7 9-7',
  edit:'M16 4l4 4M4 16 17 3q1-1 2 0l2 2q1 1 0 2L8 20l-5 1z',
  lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
  pin:'M19 10q0 5-7 12-7-7-7-12a7 7 0 0 1 14 0M15 10a3 3 0 1 1-6 0 3 3 0 0 1 6 0'
})

;
// Controller primitives. Convert the API into this shape in one adapter.
// Keep one instance per authorized viewer and thread. Cursors are opaque.
function createSupportFeed(scope) {
  let cursor=null, flight=null
  const rows=new Map(), outbox=new Map(), receipts=new Map()
  // One set per authorized viewer + thread. Client-only event. Never feed staff changes to it.
  const hidden=new Set()
  function cleanQuote(m){
    if(!hidden.has(m.reply_to_id)&&!hidden.has(m.quote?.id)&&!hidden.has(m.quote))return m
    const {quote,reply_to_id,reply_to_text,reply_to_role,...rest}=m
    return rest
  }
  function hideForViewer(event){
    if(event?.scope!==scope||event.type!=='message_hidden'||event.message_id==null)throw Error('scope')
    const id=event.message_id
    if(hidden.has(id))return false
    hidden.add(id)
    rows.delete(id)
    for(const list of [rows,outbox])for(const [k,m] of list){
      const next=cleanQuote(m)
      if(next!==m)list.set(k,next)
    }
    return true
  }
  function stage(m){
    if(!m.nonce || m.scope!==scope) throw Error('scope')
    // A retry can race a successful poll after the connection to POST was lost.
    if(receipts.get(m.nonce)?.has(m.author) || outbox.has(m.nonce))return
    outbox.set(m.nonce,cleanQuote({...m}))
  }
  function validate(m){
    if(m?.scope!==scope || m.id==null || !Number.isSafeInteger(m.seq)) throw Error('scope')
  }
  function merge(m){
    const old=rows.get(m.id)
    const version=x=>x.version??x.rev??0
    if(!hidden.has(m.id)&&(!old || version(old)<=version(m))) rows.set(m.id,cleanQuote(m))
    if(!m.nonce)return
    if(!receipts.has(m.nonce))receipts.set(m.nonce,new Set())
    receipts.get(m.nonce).add(m.author)
    if(outbox.get(m.nonce)?.author===m.author)outbox.delete(m.nonce)
  }
  function ack(m){validate(m);merge(m)}
  function poll(request){
    if(flight)return flight
    const step=async()=>{
      const page=await request(scope,cursor)
      if(page.scope!==scope || !Array.isArray(page.items) || page.next==null) throw Error('page')
      // Reject a mixed page before changing any local rows or receipts.
      for(const m of page.items)validate(m)
      page.items.forEach(merge)
      cursor=page.next
      return page.more===true
    }
    flight=Promise.resolve().then(step).finally(()=>{flight=null})
    return flight
  }
  return {stage,ack,poll,hideForViewer,cursor:()=>cursor,
    items:()=>[...Array.from(rows.values()).sort((a,b)=>a.seq-b.seq),...outbox.values()]}
}
function supportTransition(t,e) {
  // Hydrated summaries may expose only the latest customer ID and wait start.
  const waiting=()=>t.unanswered??(t.wait!=null && t.lastCustomer!=null
    ? [{id:t.lastCustomer,at:t.wait}] : [])
  switch(e.type) {
    case 'open':return {...t,seen:true}
    case 'client':{
      const pending=waiting()
      if(e.id==null || e.id===t.lastCustomer || pending.some(m=>m.id===e.id))return t
      return {...t,unanswered:[...pending,{id:e.id,at:e.at}],wait:t.wait??e.at,
        phase:t.agent?'work':'new',lastCustomer:e.id,seen:false}
    }
    case 'claim':return {...t,agent:e.agent,phase:t.phase==='new'?'work':t.phase}
    case 'reply':{
      if(!e.accepted || t.phase==='done')return t
      if(e.through===t.lastCustomer)return {...t,unanswered:[],wait:null,phase:'answered'}
      // Later questions remain open, timed from the first uncovered message.
      const pending=waiting(), index=pending.findIndex(m=>m.id===e.through)
      if(index<0 || index===pending.length-1)return t
      const unanswered=pending.slice(index+1)
      return {...t,unanswered,wait:unanswered[0].at,phase:t.agent?'work':'new'}
    }
    case 'resolve':
      if(t.phase==='done' || e.through!==t.lastCustomer || t.call || t.wait!=null || t.deliveryIssue)return t
      return {...t,phase:'done',rating:null}
    default:return t
  }
}
function queueLocal(threads,filter,owner) {
  const group=threads.filter(t=>!t.prospect)
  const urgent=t=>t.wait!=null || t.deliveryIssue || t.call
  const cmp=(a,b)=>Number(!!urgent(b))-Number(!!urgent(a)) || ((a.wait??Infinity)-(b.wait??Infinity)) ||
    b.updated-a.updated || (a.id<b.id?-1:a.id>b.id?1:0)
  const tests={all:()=>true,waiting:urgent,mine:t=>t.agent===owner&&t.phase!=='done',done:t=>t.phase==='done'}
  return {rows:group.filter(tests[filter]).sort(cmp),count:Object.fromEntries(Object.entries(tests).map(([k,f])=>[k,group.filter(f).length]))}
}

;
// Передавать существующий Telegram.WebApp. Без Telegram действия выполняются бесшумно.
function haptic(kind,app=globalThis.Telegram?.WebApp){
 try{
   if(!app?.isVersionAtLeast?.('6.1'))return
   const feedback=app.HapticFeedback
   if(kind==='select')feedback?.selectionChanged?.()
   else if(kind==='light')feedback?.impactOccurred?.('light')
   else if(kind==='error'||kind==='success')feedback?.notificationOccurred?.(kind)
 }catch{}
}
// Mount once for the active support route. The application owns native BackButton visibility.
// Pass measurements to the existing layout. Do not add the two safe areas blindly.
// Usage: const bridge = mountAmbarSupport({container, onBack, onVisible})
// On leaving the route: bridge.destroy()
function mountAmbarSupport({container, onBack, onVisible, app=window.Telegram?.WebApp}) {
  let frame=0, disposed=false
  const v=window.visualViewport, clean=[]
  const supports=version=>!!app?.isVersionAtLeast?.(version)
  function bind(target,name,fn){
    if(!target?.addEventListener)return
    target.addEventListener(name,fn)
    clean.push(()=>target.removeEventListener(name,fn))
  }
  function listen(name,fn){
    if(!app?.onEvent || !app?.offEvent)return
    app.onEvent(name,fn)
    clean.push(()=>app.offEvent(name,fn))
  }
  const px=x=>Math.max(0,Math.round(Number(x)||0))+'px'
  const names=['--support-height','--support-offset','--support-top','--support-bottom']
  const previous=names.map(n=>container.style.getPropertyValue(n))
  function apply(){
    if(disposed || v&&Math.abs(v.scale-1)>.01)return
    const available=v?.height||window.innerHeight
    const height=Math.min(available,app?.viewportHeight||available)
    const top=Math.max(app?.contentSafeAreaInset?.top||0,app?.safeAreaInset?.top||0)
    const bottom=Math.max(app?.contentSafeAreaInset?.bottom||0,app?.safeAreaInset?.bottom||0)
    const vals=[height,v?.offsetTop||0,top,bottom]
    names.forEach((name,i)=>{
      if(container.style.getPropertyValue(name)!==px(vals[i]))container.style.setProperty(name,px(vals[i]))
    })
  }
  function layout(){
    if(disposed)return
    cancelAnimationFrame(frame)
    frame=requestAnimationFrame(apply)
  }
  function resume(){
    if(!disposed && !document.hidden){layout();onVisible?.()}
  }
  bind(v,'resize',layout)
  bind(v,'scroll',layout)
  bind(window,'resize',layout)
  bind(document,'visibilitychange',resume)
  listen('viewportChanged',layout)
  if(supports('8.0')){
    listen('safeAreaChanged',layout)
    listen('contentSafeAreaChanged',layout)
    listen('activated',resume)
  }
  if(onBack&&supports('6.1')&&app.BackButton?.onClick&&app.BackButton?.offClick){
    app.BackButton.onClick(onBack)
    clean.push(()=>app.BackButton.offClick(onBack))
  }
  apply()
  return {
    dismissKeyboard(){
      if(disposed)return
      if(container.contains(document.activeElement))document.activeElement.blur()
      if(supports('9.1'))app.hideKeyboard?.()
    },
    selection(){
      if(!disposed)haptic('select',app)
    },
    failure(){
      if(!disposed)haptic('error',app)
    },
    destroy(){
      if(disposed)return
      disposed=true
      cancelAnimationFrame(frame)
      clean.forEach(fn=>fn())
      names.forEach((name,i)=>previous[i]?container.style.setProperty(name,previous[i]):container.style.removeProperty(name))
    }
  }
}

;
// В демо роль client уже ограничена своими ветками, имя оператора заменяет ID.
// На сервере проверить доступ к ветке и ID автора из сессии. В одной транзакции
// сверить версию, сохранить прежний текст и обновить тело, версию и время БД.
// Отдавать историю отдельным запросом только сотрудникам с правом просмотра.
function canEditMessage(t,m,role,me){
  if(!m || !Array.isArray(t?.messages) || !t.messages.includes(m))return false
  if(m.can_edit===false || m.client_hidden_at!=null || m.voice || m.type==='voice' || m.delivery!=='ok' || m.from!==role)return false
  return role==='client' || (role==='op' && !!me && m.author===me && t.agent===me)
}

function supportVersionText(body,lang){
  if(Array.isArray(body))return body[lang==='en'?1:0]??body[0]??''
  return body??''
}

function applyMessageEdit(t,m,{role,me,text,version=0,at,lang}){
  if(!canEditMessage(t,m,role,me))return {ok:false,reason:'forbidden'}
  const previousAt=m.editedAt??m.at
  if(!Number.isSafeInteger(version) || version<0 || version>=Number.MAX_SAFE_INTEGER ||
     version!==(m.version??0) || !Number.isFinite(at) || at<previousAt)
    return {ok:false,reason:'conflict'}
  if(typeof text!=='string')return {ok:false,reason:'empty'}
  const body=text.trim(), photo=Array.isArray(m.images)&&m.images.length>0
  if(!body&&!photo)return {ok:false,reason:'empty'}
  if(body.length>(role==='client'?1000:3000))return {ok:false,reason:'length'}
  const before=supportVersionText(m.body,lang)
  if(body===before.trim())return {ok:false,reason:'unchanged'}
  const history=[...(m.history??[]),{body:before,at:previousAt}]
  Object.assign(m,{history,body,editedAt:at,version:version+1})
  return {ok:true}
}

function readVersions(m,role){
  if((role!=='op' && role!=='star') || m?.delivery!=='ok')return []
  const versions=(m.history??[]).map(v=>({body:supportVersionText(v.body),at:v.at}))
  versions.push({body:supportVersionText(m.body),at:m.editedAt??m.at})
  return versions
}

;
const $=s=>root.querySelector(s), $$=s=>Array.from(root.querySelectorAll(s))
const ui=$('.as-ui'),stack=$('.as-stack'),over=$('.as-over'),tools=$('.as-tools')
const esc=x=>String(x??'').replace(/[&<>"']/g,q=>'&#'+q.charCodeAt(0)+';')
let me=''
const limit=6, br=String.fromCharCode(10)
let role='client',lang='ru',page='chat',tid=1,filter='all',panel='',drawer=false,expanded=false,offline=false,broken='',modal='',query='',drafts=new Map(),book={},serial=120
let persist=()=>{},timer,focusId=0,viewer=null,origin=null,rev=0,marker=null,failNext=false,skipTap=0
const op=()=>role==='op', star=()=>role==='star',staff=()=>op()||star(), l=(ru,en)=>!staff()&&lang==='en'?en:ru
const tx=x=>Array.isArray(x)?l(...x):x||''
const dataNow=Date.now(), dateStamp=()=>Date.now()
const time=t=>new Date(t).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',hour12:false})
const day=t=>new Date(t).toLocaleDateString('ru')
const dayName=t=>day(t)===day(Date.now())?l('Сегодня','Today'):day(t)===day(new Date().setDate(new Date().getDate()-1))?l('Вчера','Yesterday'):day(t)
const button=(id,label,cl='',attr='')=>`<button type="button" class="cursor-interaction ${cl}" data-act="${id}" ${attr}>${label}</button>`
const ib=(id,name,label,cl='',n=20,attr='')=>button(id,icon(name,n),'as-icon '+cl,'aria-label="'+esc(label)+'" '+attr)
const flex=(left,right,cl='')=>`<div class="as-line ${cl}">${left}${right}</div>`
const cap=s=>`<span class="as-cap">${s}</span>`
const count=n=>n?`<span class="as-count">${n}</span>`:''
const pic=(src,alt='')=>photoTag(src,alt)
const action=(id,k,title,detail='',end=icon('right',16),cl='')=>button(id,icon(k,20)+`<span class="as-grow"><b>${title}</b>${detail?`<small>${detail}</small>`:''}</span>`+end,'as-option '+cl)
const snippets=[
 ['Уточню у курьера и вернусь с ответом.','I’ll check with the courier and get back to you.'],
 ['Пришлите, пожалуйста, фото позиции, которую вы получили.','Could you send a photo of the item you received?'],
 ['Спасибо за фото. Сейчас сверю с заказом.','Thanks for the photo. I’ll check it against your order.'],
 ['Удалось решить вопрос?','Has this been resolved?']
]
function msg(from,body,ago,images=[],quote=0){
 return {id:++serial,can_hide:from==='client',from,body,at:dataNow-ago*60000,images,quote,delivery:'ok',author:from==='op'?me:''}
}
function ticket(id,name,order,phase,agent,wait,messages,props={}){
 const last=messages.at(-1),cust=messages.filter(m=>m.from==='client').at(-1)
 return {id,name,order,phase,agent,wait:wait==null?null:dataNow-wait*60000,messages,lastCustomer:cust?.id,updated:last?.at||0,unread:0,channel:'Приложение',...props}
}
let threads=[]
const get=id=>threads.find(t=>t.id===Number(id)),current=()=>get(tid)
const clientThread=id=>role==='client'&&Number(id)>0&&!!get(id)
function draft(t=current(),r=role){
 const key=r+'_'+t.id
 if(!drafts.has(key))drafts.set(key,{body:'',quote:0,images:[],prepare:false,error:'',recent:[],notice:''})
 return drafts.get(key)
}
const status=t=>unknown(t)?'\u00a0':t.prospect?l('Начать диалог','New chat'):tx(({new:['Получено','Received'],work:['В работе','In progress'],answered:['Ответили','Replied'],done:['Решено','Resolved']})[t.phase])
const subject=t=>t.order?'#'+t.order:l('Общий вопрос','General inquiry')
const copyText=m=>m?.voice?m.voice.status==='ready'?m.voice.transcript:'':tx(m?.body)
const bodyText=m=>!m?'':m.voice?l('Голосовое сообщение','Voice message')+' · '+voiceTime(m.voice.ms):tx(m?.body)||(m?.images.length?l('Фото','Photo'):'')
const supportName=()=>l('Поддержка AMBAR','AMBAR Support')
function chatSubtitle(t){
 if(!staff())return status(t)
 const owner=op()?(t.agent===me?'У меня':t.agent||'Свободно'):t.agent
 return [owner,status(t)].filter(Boolean).join(' · ')
}
function nameOf(m,t){
 if(!staff())return m.from==='client'?l('Вы','You'):supportName()
 if(m.from!=='op')return t.name
 return op()&&m.author===me?'Вы':m.author||'Поддержка'
}
const visible=t=>t.messages.filter(m=>(m.delivery==='ok'||m.from===role)&&(staff()||m.client_hidden_at==null))
function update(t,event){
 Object.assign(t,supportTransition(t,event))
}
function elapsed(t){return Math.max(0,Math.floor((Date.now()-t)/60000))}
function mark(t,m){
 t.prospect=false
 t.updated=m.at
 if(m.from==='op'){
    if(!t.agent)t.agent=me
    update(t,{type:'reply',accepted:true,through:m.through})
    t.unread++
 }else update(t,{type:'client',id:m.id,at:m.at})
}
function toast(message){const el=$('.as-toast');clearTimeout(timer);el.textContent=message;el.classList.add('as-show');timer=setTimeout(()=>el.classList.remove('as-show'),2200)}
// Keep this inside the user gesture. Some embedded views do not expose the asynchronous clipboard.
function writeCopySelection(text,menu){
 if(typeof document.execCommand!=='function')return false
 const temp=document.createElement('textarea')
 try{
   temp.readOnly=true
   temp.inputMode='none'
   temp.value=text
   temp.style.cssText='position:absolute;top:0;left:0;width:1px;height:1px;min-height:0;padding:0;border:0;opacity:0;pointer-events:none;font-size:16px;user-select:text;-webkit-user-select:text;-webkit-touch-callout:none'
   menu.append(temp)
   temp.focus({preventScroll:true})
   temp.select()
   temp.setSelectionRange(0,text.length)
   temp.addEventListener('copy',event=>{
     if(!event.clipboardData)return
     event.clipboardData.setData('text/plain',text)
     event.preventDefault()
   },{once:true})
   return document.execCommand('copy')===true
 }finally{temp.remove()}
}
async function scopedCopy(text,menu){
 if(!text||modal!=='context'||!menu?.isConnected||menu.copyPending)return
 menu.copyPending=true
 const currentMenu=()=>modal==='context'&&menu.isConnected&&!menu.closest?.('[inert]')
 let copied=false
 try{
   if(typeof navigator.clipboard?.writeText==='function'){
     await navigator.clipboard.writeText(text)
     copied=true
   }
 }catch{}
 if(!copied&&currentMenu()){
   try{copied=writeCopySelection(text,menu)}catch{}
 }
 menu.copyPending=false
 if(!currentMenu())return
 close()
 toast(copied?l('Скопировано','Copied'):l('Не удалось скопировать','Could not copy'))
}

;
// Один сеанс на явное нажатие клиента. На выходе только локальный черновик.
function createSupportRecorder({onLevel,onFinish,onError}={}){
  // Оставить 200 мс до серверного предела для последнего кадра AAC и задержки таймера.
  const maxMs=60000, stopAt=maxMs-200, minMs=600, maxBytes=2*1024*1024
  const parts=[], samples=[], detach=[]
  let phase='idle', stream, recorder, ctx, source, analyser, waveform
  let tick, deadline, finalizer, started=0, duration=0, size=0, abortStart

  function listen(node,name,fn){
    if(!node?.addEventListener)return
    node.addEventListener(name,fn)
    detach.push(()=>node.removeEventListener(name,fn))
  }
  function stopTracks(value){
    for(const track of value?.getTracks()||[]){
      try{track.stop()}catch{}
    }
  }
  function closeMeter(){
    try{source?.disconnect()}catch{}
    try{analyser?.disconnect()}catch{}
    try{ctx?.close()?.catch(()=>{})}catch{}
    source=analyser=ctx=waveform=null
  }
  function release(){
    clearTimeout(deadline)
    clearInterval(tick)
    while(detach.length)detach.pop()()
    closeMeter()
    stopTracks(stream)
    stream=null
  }
  function done(code,result){
    if(phase==='done')return
    phase='done'
    abortStart?.(false)
    clearTimeout(finalizer)
    if(recorder){
      recorder.ondataavailable=recorder.onerror=recorder.onstop=null
      try{if(recorder.state!=='inactive')recorder.stop()}catch{}
    }
    release()
    recorder=null
    parts.length=samples.length=0
    if(code)onError?.(code)
    else if(result)onFinish?.(result)
  }
  function cancel(){done()}
  function interrupted(){done('interrupted')}
  function visibility(){if(globalThis.document?.hidden)interrupted()}
  function classify(err){
    switch(err?.name){
      case 'NotAllowedError':case 'PermissionDeniedError':case 'SecurityError':return 'denied'
      case 'NotSupportedError':case 'NotFoundError':return 'unsupported'
      case 'AbortError':case 'NotReadableError':case 'InvalidStateError':return 'interrupted'
      default:return 'other'
    }
  }

  // Замер амплитуды необязателен. Не подключать микрофон к динамику.
  function openMeter(){
    const Audio=globalThis.AudioContext||globalThis.webkitAudioContext
    if(!Audio)return
    try{
      ctx=new Audio()
      source=ctx.createMediaStreamSource(stream)
      analyser=ctx.createAnalyser()
      analyser.fftSize=512
      waveform=new Uint8Array(analyser.fftSize)
      source.connect(analyser)
      if(ctx.state==='suspended')ctx.resume()?.catch(()=>{})
    }catch{closeMeter()}
  }
  const elapsed=()=>Math.min(maxMs,Math.max(0,Math.floor(performance.now()-started)))
  function measure(){
    if(phase!=='recording')return
    const ms=elapsed()
    if(ms>=stopAt)return stop()
    let level=0
    if(analyser&&ctx.state==='running'){
      try{
        analyser.getByteTimeDomainData(waveform)
        let sum=0
        for(const byte of waveform)sum+=(byte-128)**2
        level=Math.min(1,Math.sqrt(sum/waveform.length)/32)
        samples.push(level)
      }catch{closeMeter()}
    }
    onLevel?.({ms,level})
  }
  function peaks(){
    const count=Math.min(48,samples.length),bars=[]
    for(let i=0;i<count;i++){
      const a=Math.floor(i*samples.length/count),b=Math.floor((i+1)*samples.length/count)
      bars.push(Math.max(...samples.slice(a,b)))
    }
    return bars
  }
  function receive(event){
    if((phase!=='recording'&&phase!=='stopping')||!event.data?.size)return
    size+=event.data.size
    if(size>maxBytes)return done('tooLarge')
    parts.push(event.data)
  }
  function finish(){
    if(phase!=='stopping'||!size)return interrupted()
    const type=parts.find(part=>part.type)?.type||recorder.mimeType
    if(!/^audio\/(webm|ogg|mp4|x-m4a|m4a)(;|$)/i.test(type||''))return done('unsupported')
    let blob
    try{blob=new Blob(parts,{type})}catch{return done('other')}
    done(null,{blob,ms:duration,peaks:peaks()})
  }
  function stop(){
    if(phase==='asking')return cancel()
    if(phase!=='recording')return
    duration=elapsed()
    if(duration<minMs)return done('tooShort')
    phase='stopping'
    // Команда stop предшествует последней порции данных. Микрофон закрываем сразу.
    finalizer=setTimeout(interrupted,5000)
    try{recorder.stop()}catch{return interrupted()}
    release()
  }
  function begin(Recorder){
    const options=[
      'audio/webm;codecs=opus','audio/ogg;codecs=opus',
      'audio/mp4;codecs=mp4a.40.2','audio/mp4','audio/webm',''
    ]
    let lastError
    for(const mimeType of options){
      try{
        if(mimeType&&Recorder.isTypeSupported&&!Recorder.isTypeSupported(mimeType))continue
        const config={audioBitsPerSecond:128000}
        if(mimeType)config.mimeType=mimeType
        recorder=new Recorder(stream,config)
        recorder.ondataavailable=receive
        recorder.onstop=finish
        recorder.onerror=e=>done(classify(e.error))
        started=performance.now()
        phase='recording'
        recorder.start(1000)
        return
      }catch(err){
        if(phase==='done')return
        if(recorder){
          recorder.ondataavailable=recorder.onerror=recorder.onstop=null
          try{if(recorder.state!=='inactive')recorder.stop()}catch{}
          recorder=null
        }
        if(err.name!=='NotSupportedError'&&err.name!=='TypeError')throw err
        lastError=err
      }
    }
    throw lastError
  }
  async function start(){
    if(phase!=='idle')return false
    phase='asking'
    const devices=globalThis.navigator?.mediaDevices,Recorder=globalThis.MediaRecorder
    if(!devices?.getUserMedia||!Recorder){done('unsupported');return false}
    if(globalThis.document?.hidden){interrupted();return false}
    try{
      listen(globalThis.document,'visibilitychange',visibility)
      listen(globalThis.window,'pagehide',interrupted)
      listen(globalThis.document,'freeze',interrupted)
      const canceled=new Promise(resolve=>{abortStart=resolve})
      const request=devices.getUserMedia({audio:{
        channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,autoGainControl:true
      },video:false}).then(value=>{
        if(phase!=='asking'){stopTracks(value);return false}
        stream=value
        const track=stream.getAudioTracks()[0]
        if(!track||track.readyState==='ended'||track.enabled===false||globalThis.document?.hidden){
          interrupted()
          return false
        }
        listen(track,'ended',interrupted)
        listen(track,'mute',interrupted)
        listen(stream,'inactive',interrupted)
        begin(Recorder)
        if(phase!=='recording')return false
        deadline=setTimeout(stop,Math.max(0,stopAt-elapsed()))
        openMeter()
        tick=setInterval(measure,50)
        return true
      })
      return await Promise.race([request,canceled])&&phase==='recording'
    }catch(err){done(classify(err));return false}
    finally{abortStart=null}
  }
  return {start,stop,cancel}
}

;
// The embedded demo never sends audio anywhere. Capture is scoped to one open client chat.
const voiceTime=ms=>{
 const s=Math.max(ms>0?1:0,Math.round(ms/1000))
 return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')
}
const voiceElapsed=(ms,max=60000)=>voiceTime(Math.floor(Math.min(ms,max)/1000)*1000)
const voiceBars=values=>values?.length?values.slice(0,48).map(x=>
 '<i style="--amp:'+Math.round(3+22*Math.max(0,Math.min(1,Number(x)||0)))+'px"></i>').join(''):'<i class="as-line-only"></i>'
function voiceToggle(id,v){
 const open=voiceExpanded(id,v)
 return button('voiceText:'+id,icon('transcript',16)+l('Расшифровка','Transcript')+icon('down',14,'as-trans-caret'),'as-trans-toggle','aria-expanded="'+open+'"')
}
function voiceExpanded(id,v){
 return book.voice.folds.get(role+':'+id)??staff()
}
function voiceMessage(m,stamp){
 const v=m.voice,id=m.id,ready=v.status==='ready'&&!!v.transcript
 const show=ready&&voiceExpanded(id,v)
 const note=v.status==='pending'?l('Расшифровываем…','Transcribing…'):v.status==='failed'?l('Не удалось распознать речь','Could not transcribe'):''
 const listen=v.status==='pending'&&m.delivery==='ok'?'<span class="as-listening" aria-hidden="true"><i></i><i></i><i></i></span>':''
 const label=m.delivery==='error'?l('Запись не отправлена','Recording not sent'):m.delivery==='pending'?l('Отправляем…','Sending…'):note
 const link=button('msg:'+id,stamp,'as-vstamp','aria-label="'+esc(bodyText(m))+'" aria-haspopup="dialog"')
 return '<div class="as-voice">'+voicePlayer(id,v)+
 '<div class="as-vbottom">'+(ready?voiceToggle(id,v):'<small role="status">'+listen+label+'</small>')+link+'</div>'+
 (ready?'<div class="as-trans" aria-hidden="'+!show+'"><div><span dir="auto">'+esc(v.transcript)+'</span></div></div>':'')+'</div>'
}
function voicePlayer(id,v){
 const wave=voiceBars(v.peaks)
 if(v.example){
   if(!id)return '<div class="as-player"><span class="as-sample-clock">'+voiceTime(v.ms)+'</span><div class="as-wave" aria-hidden="true">'+wave+'</div></div>'
   const label=role==='client'?button('voiceDemo','<span>'+icon('reset',14)+l('Пример','Demo')+'</span><small>'+voiceTime(v.ms)+'</small>','as-run-demo','aria-label="'+l('Пример удаления записи','Preview voice deletion')+'"'):'<small>'+l('Пример','Demo')+'<br>'+voiceTime(v.ms)+'</small>'
   return '<div class="as-player as-vexample"><span class="as-vbadge">'+icon('mic',21)+'</span><div class="as-wave" aria-hidden="true">'+wave+'</div><span class="as-vduration">'+label+'</span></div>'
 }
 const p=book.voice.player
 const active=p?.v===v,playing=active&&!p.audio.paused
 const ms=active?p.ms:0
 const action=ib('voicePlay:'+id,playing?'pause':'play',playing?l('Пауза','Pause'):l('Слушать','Play'),'as-vplay'+(v.loading?' as-vload':''),20,v.loading?'aria-busy="true"':'')
 const rate=button('voiceSpeed:'+id,'<span>'+book.voice.speed+'×</span>','as-vspeed','aria-label="'+l('Скорость','Speed')+' '+book.voice.speed+'×"')
 const timeline='<div class="as-wave" style="--pct:'+Math.min(100,ms/v.ms*100)+'%"><div aria-hidden="true">'+wave+'</div><div aria-hidden="true">'+wave+'</div>'+
 '<input type="range" min="0" max="'+v.ms+'" step="1" value="'+Math.round(ms)+'" class="as-vrange cursor-interaction" aria-label="'+l('Перемотать','Seek')+'" aria-valuetext="'+voiceElapsed(ms)+' / '+voiceTime(v.ms)+'"></div>'
 return '<div class="as-player" data-player="'+id+'">'+action+timeline+'<small class="as-vtime">'+(active&&!p.audio.ended?voiceElapsed(ms):voiceTime(v.ms))+'</small>'+(id?rate:'')+'</div>'
}
function canRecord(t,d){
 return role==='client'&&page==='chat'&&t===current()&&clientThread(t.id)&&!broken&&!modal&&!panel&&!d.edit&&!d.prepare&&!d.images.length&&!d.body.trim()
}
function voiceComposer(t,d){
 const c=book.voice.capture
 const caption=c.demo?l('Пример записи · микрофон выключен','Demo recording · microphone off'):c.preview?l('Запись готова','Recording ready'):
   c.wait?l('Запрашиваем доступ к микрофону…','Requesting microphone access…'):l('Идёт запись · до 1 минуты','Recording · up to 1 minute')
 const bin='<svg class="lineicon" width="24" height="24" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" fill="none" aria-hidden="true"><path class="as-bin-lid" d="M3.2 6.5H20.8M8.5 6.4V5q0-2 2-2h3q2 0 2 2v1.4"/><path d="M5.3 8.5l.8 9.65q.2 2.85 3 2.85h5.8q2.8 0 3-2.85l.8-9.65M10 10.8l.18 6.1M14 10.8l-.18 6.1"/></svg>'
 const remove=button('voiceDiscard',bin,'as-icon as-vtrash','aria-label="'+l('Удалить запись','Discard recording')+'"')
 const middle=c.preview?voicePlayer(0,c.preview):
   '<div class="as-vmeter"><span class="as-vdot" '+(c.wait?'hidden':'')+'></span><span class="as-clock">'+voiceElapsed(c.ms)+'</span><div class="as-wave" aria-hidden="true">'+voiceBars(c.samples)+'</div></div>'
 const end=c.preview?ib('voiceSend','send',l('Отправить голосовое','Send voice message'),'as-vsubmit',22,c.lock?'disabled':''):
   ib('voiceStop','stop',l('Остановить запись','Stop recording'),'as-vstop',22,c.wait?'disabled':'')
 return '<div class="as-compose as-voicebox">'+(d.quote?quote(t,d.quote,true):'')+
 '<small role="status">'+caption+'</small><div class="as-voicedock as-dock">'+remove+middle+end+'</div></div>'
}
function voiceRelease(v){
 if(!v)return
 if(book.voice.player?.v===v)voicePause(true)
 if(v.src?.startsWith('blob:'))URL.revokeObjectURL(v.src)
}
function voiceDiscard(refreshView=true,animate=false){
 const c=book.voice.capture
 book.voice.capture=null
 if(c?.unlock)clearTimeout(c.unlock)
 c?.ctrl?.cancel()
 voiceRelease(c?.preview)
 if(!refreshView||!c)return
 if(animate){
   try{if(book.motion?.discard())return}catch{}
   haptic('light')
 }
 refresh()
}
function voicePause(dispose=false){
 const p=book.voice.player
 if(!p)return
 p.audio.pause()
 if(dispose){
   book.voice.player=null
   p.audio.removeAttribute('src');p.audio.load()
 }
 voiceProgress(p)
}
book.voice={
 capture:null, player:null, folds:new Map(),speed:1,
 pause:voicePause,release:voiceRelease,discard:voiceDiscard,
 leave(){voicePause(true);voiceDiscard(false)},
 reset(){
   this.leave()
   for(const t of threads)for(const m of t.messages)voiceRelease(m.voice)
   this.folds.clear();this.speed=1
 }
}
function voiceProgress(p){
 const row=$('.as-player[data-player="'+p.id+'"]')
 if(!row)return
 const active=book.voice.player===p
 const playing=active&&!p.audio.paused
 const btn=row.querySelector('.as-vplay')
 if(btn.dataset.playing!==String(playing)){
   btn.dataset.playing=String(playing)
   btn.innerHTML=icon(playing?'pause':'play',20)
   btn.setAttribute('aria-label',playing?l('Пауза','Pause'):l('Слушать','Play'))
 }
 const ms=active?Math.min(p.ms,p.v.ms):0
 const range=row.querySelector('.as-vrange')
 range.value=Math.round(ms)
 range.setAttribute('aria-valuetext',voiceElapsed(ms)+' / '+voiceTime(p.v.ms))
 row.querySelector('.as-vtime').textContent=active&&!p.audio.ended?voiceElapsed(ms):voiceTime(p.v.ms)
 row.querySelector('.as-wave').style.setProperty('--pct',100*ms/p.v.ms+'%')
}
function voicePrepare(id,v){
 if(!v||!v.src||v.example||book.voice.capture?.ctrl)return null
 if(book.voice.player?.v===v)return book.voice.player
 voicePause(true)
 const audio=book.voice.primed||new Audio()
 book.voice.primed=null
 const p=book.voice.player={id,v,audio,ms:0}
 const active=()=>book.voice.player===p
 const fail=p.fail=()=>{
   if(!active())return
   voicePause(true)
   toast(l('Не удалось воспроизвести запись','Unable to play this recording'))
 }
 audio.onplay=audio.onpause=()=>{if(active())voiceProgress(p)}
 audio.ontimeupdate=()=>{
   if(!active()||p.seek!=null)return
   p.ms=audio.currentTime*1000
   voiceProgress(p)
 }
 audio.onloadedmetadata=()=>{
   if(!active()||p.seek==null)return
   try{audio.currentTime=p.seek/1000}catch{}
   p.seek=null
 }
 audio.onended=()=>{if(active()){p.ms=0;voiceProgress(p)}}
 audio.onerror=fail
 audio.preload='metadata'
 audio.src=v.src
 audio.playbackRate=book.voice.speed
 return p
}
function voiceSeek(el){
 const id=Number(el.closest('[data-player]').dataset.player)
 const v=id?visible(current()).find(m=>m.id===id)?.voice:book.voice.capture?.preview
 const p=voicePrepare(id,v)
 if(!p)return
 p.ms=el.valueAsNumber
 if(!p.audio.readyState)p.seek=p.ms
 else try{p.audio.currentTime=p.ms/1000}catch{toast(l('Перемотка недоступна','Cannot seek'))}
 voiceProgress(p)
}
async function voiceStart(t,d){
 if(!canRecord(t,d)||book.voice.capture)return
 voicePause(true)
 d.error=''
 const c=book.voice.capture={t,wait:true,ms:0,samples:Array(32).fill(0)}
 const valid=()=>book.voice.capture===c&&role==='client'&&current()===t
 function fail(code){
   if(!valid())return
   book.voice.capture=null
   const errors={
     unsupported:['Здесь нет доступа к записи. Попробуйте открыть чат в браузере.','Recording unavailable here. Try opening the chat in your browser.'],
     denied:['Нет доступа к микрофону. Проверьте разрешения приложения.','Microphone unavailable. Check app permissions.'],
     interrupted:['Запись прервана. Попробуйте ещё раз.','Recording interrupted. Please try again.'],
     tooShort:['Слишком короткая запись. Попробуйте ещё раз.','Recording too short. Please try again.'],
     tooLarge:['Запись больше 2 МБ. Запишите короче.','Recording over 2 MB. Try a shorter message.']
   }
   d.error=tx(errors[code]||['Не удалось записать голосовое','Unable to record a voice message'])
   refresh();haptic('error')
 }
 c.ctrl=createSupportRecorder({
  onLevel({ms,level}){
    if(!valid())return
    c.ms=ms
    c.samples.shift();c.samples.push(level)
    const counter=$('.as-vmeter .as-clock'),wave=$('.as-vmeter .as-wave')
    if(!counter||!wave)return
    const seconds=voiceElapsed(ms)
    if(counter.textContent!==seconds)counter.textContent=seconds
    const bar=wave.firstElementChild
    if(bar){bar.style.setProperty('--amp',Math.round(3+22*level)+'px');wave.append(bar);book.motion?.advance(wave)}
  },
  onError:fail,
  onFinish({blob,ms,peaks}){
    if(!valid())return
    c.ctrl=null
    try{c.preview={src:URL.createObjectURL(blob),blob,ms,peaks,status:'local'}}catch{return fail('other')}
    // A second tap on Stop must not fall through to Send in the same place.
    c.lock=true
    c.unlock=setTimeout(()=>{
      if(!valid())return
      c.lock=false
      const b=$('.as-vsubmit')
      if(b)b.disabled=false
    },380)
    const anchor=book.motion?.hold()
    refresh();book.motion?.shell('preview',anchor);haptic('select')
  }
 })
 haptic('light')
 const started=c.ctrl.start()
 if(valid()){
   const anchor=book.motion?.hold()
   refresh()
   book.motion?.shell('asking',anchor)
 }
 if(await started&&valid()){
   c.wait=false
   const btn=$('.as-vstop'),dot=$('.as-vdot'),label=$('.as-voicebox>small')
   if(btn&&dot&&label){
     btn.disabled=false;dot.hidden=false
     label.textContent=l('Идёт запись · до 1 минуты','Recording · up to 1 minute')
   }else refresh()
 }
}
function revealVoice(el,m,open){
 const region=el.querySelector('.as-trans'),feed=log()
 const follow=atEnd(feed),toggle=el.querySelector('.as-trans-toggle')
 if(!region||!toggle||!feed)return
 book.voice.folds.set(role+':'+m.id,open)
 region.releaseFollow?.()
 if(!open)book.transcript?.close(el)
 toggle.setAttribute('aria-expanded',String(open))
 region.setAttribute('aria-hidden',String(!open))
 if(open)book.transcript?.open(el)
 if(!open||!follow)return
 // Do not scroll the first lines off the top of the viewport for long transcripts.
 const events=new AbortController(),opts={passive:true,signal:events.signal}
 let observer,timer
 const end=region.releaseFollow=()=>{
   events.abort();observer?.disconnect();clearTimeout(timer);region.releaseFollow=null
 }
 const fit=()=>{
   if(events.signal.aborted||!el.isConnected)return end()
   const box=feed.getBoundingClientRect(),y=toggle.getBoundingClientRect().top-box.top-4
   const overflow=feed.scrollHeight-feed.clientHeight-feed.scrollTop
   if(overflow>0&&y>0)feed.scrollTop+=Math.min(y,overflow)
 }
 for(const name of ['pointerdown','wheel','touchstart','keydown'])feed.addEventListener(name,end,opts)
 if(window.ResizeObserver&&!lowMotion()){
   observer=new ResizeObserver(fit)
   observer.observe(region)
   timer=setTimeout(end,390)
 }else{fit();end()}
}
function voiceAction(k,id,t,d,m){
 const state=book.voice,c=state.capture
 if(k==='voiceText'&&m?.voice?.status==='ready'){
   const el=$('.as-row[data-id="'+id+'"] .as-voice')
   if(!el)return
   revealVoice(el,m,!voiceExpanded(id,m.voice))
   haptic('select')
   return
 }
 if(k==='voicePlay'){
   if(id&&m?.voice&&!m.voice.src)return voiceFetch(id,m)
   const p=voicePrepare(id,id?m?.voice:c?.preview)
   if(!p)return
   if(!p.audio.paused)return voicePause()
   p.audio.play().catch(err=>{if(err?.name!=='AbortError')p.fail()})
   return
 }
 if(k==='voiceSpeed'&&m?.voice){
   state.speed=state.speed===1?1.5:state.speed===1.5?2:1
   if(state.player)state.player.audio.playbackRate=state.speed
   for(const btn of $$('.as-vspeed')){
     const number=btn.firstElementChild
     number.textContent=state.speed+'×'
     number.classList.add('as-rate-flip')
     number.onanimationend=()=>number.classList.remove('as-rate-flip')
     btn.setAttribute('aria-label',l('Скорость','Speed')+' '+state.speed+'×')
   }
   haptic('select')
   return
 }
 if(k==='voiceStart')return voiceStart(t,d)
 if(!c||c.t!==t||role!=='client'||page!=='chat')return
 if(k==='voiceDiscard'){voiceDiscard(true,true);return}
 if(k==='voiceStop'&&!c.wait){c.ctrl?.stop();return}
 if(k!=='voiceSend'||c.lock||!c.preview||!canRecord(t,d))return
 voicePause(true)
 const flight=book.motion?.beforeSend()
 const sent={...msg('client','',0,[],d.quote),at:dateStamp(),delivery:'draft',voice:c.preview}
 if(c.demo)sent.voice={...c.preview,status:'pending'}
 state.capture=null;d.quote=0;d.error='';marker=null
 t.messages.push(sent)
 attempt(sent,t)
 paint({bottom:true,sent:!flight,focus:false})
 book.motion?.sent(flight)
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)voicePause()})
window.addEventListener('pagehide',()=>{const hadCapture=!!book.voice.capture;book.voice.leave();if(hadCapture)refresh()})
function onSupportDeactivated(){
 voicePause()
 if(book.voice.capture?.ctrl)voiceDiscard()
}
window.Telegram?.WebApp?.onEvent?.('deactivated',onSupportDeactivated)

;
// Client-side motion. Audio, delivery and draft lifetimes are independent of animation.
book.motion=(()=>{
 const ease='cubic-bezier(.2,.8,.24,1)',snap='cubic-bezier(.25,.86,.25,1.14)'
 const enabled=el=>!!el?.animate&&!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches&&!document.hidden
 const fly=(el,keys,ms,delay=0,easing=ease,fill='backwards')=>{
   if(!enabled(el))return
   try{return el.animate(keys,{duration:ms,delay,easing,fill})}catch{return null}
 }
 const rect=el=>el?.getBoundingClientRect?.()
 const hold=()=>rect($('.as-feed .as-row:last-of-type'))?.bottom
 function settle(anchor){
   const f=$('.as-feed')
   if(!enabled(f)||anchor==null)return
   const dy=anchor-hold()
   if(Math.abs(dy)>1&&Math.abs(dy)<=70)fly(f,[{transform:'translateY('+dy+'px)'},{transform:'none'}],236)
 }
 function shell(kind,anchor){
   settle(anchor)
   const box=$('.as-compose')
   if(!enabled(box))return
   const get=s=>box.querySelector(s)
   const pop=(element,from,delay=0)=>fly(element,[{opacity:0,transform:from},{opacity:1,transform:'none'}],245,delay,snap)
   const caption=get('.as-voicebox>small')
   if(kind==='start'||kind==='asking'){
     pop(get('.as-vtrash svg'),'rotate(-32deg) scale(.4)',28)
     pop(get('.as-vstop svg'),'scale(.16) rotate(50deg)')
     pop(get('.as-clock'),'translateX(-8px)',40)
   }
   if(kind==='preview'){
     pop(get('.as-vplay'),'translateX(-12px) scale(.35)')
     pop(get('.as-vtime'),'translateX(8px)',30)
     pop(get('.as-vsubmit svg'),'translateY(9px) scale(.66)',30)
     // Only the visible waveform. A measured strip uses no fixed screen width.
     const bars=get('.as-wave>div')||get('.as-wave')
     if(bars)fly(bars,[{transform:'scaleY(.1)',opacity:0},{transform:'scaleY(1.12)',opacity:1,offset:.72},{transform:'none'}],285,15)
   }
   if(kind==='restore'||kind==='sent'){
     pop(get('.as-add'),'scale(.47) rotate(-60deg)',kind==='restore'?0:55)
     pop(get('.as-field'),'translateX(-10px)',25)
     pop(get('.as-record'),'scale(.6) translateY(6px)',kind==='restore'?35:75)
   }
   if(caption)fly(caption,[{opacity:0,transform:'translateY(5px)'},{opacity:1,transform:'none'}],185)
 }
 function discard(){
   const box=$('.as-voicebox'),dock=box?.querySelector('.as-voicedock')
   if(!enabled(dock))return false
   const target=dock.querySelector('.as-vtrash'),wave=dock.querySelector('.as-wave')
   if(!target||!wave)return false
   const bin=target.querySelector('svg'),lid=target.querySelector('.as-bin-lid')
   const source=wave.querySelector('div')||wave
   const strips=Array.from(source.querySelectorAll('i'))
   if(!bin||!lid||!strips.length)return false
   // Read geometry once. The original nodes stay inert until the field returns.
   wave.getAnimations?.().forEach(a=>a.cancel())
   const b=rect(target),w=rect(wave),cx=b.left+b.width/2+3,cy=b.top+b.height/2
   const widths=strips.map(el=>rect(el))
   const anchor=hold()
   const complete=()=>{
     if(!box.isConnected||book.voice.capture||role!=='client')return
     refresh()
     shell('restore',anchor)
     if(keyboard) $('.as-add')?.focus({preventScroll:true})
   }
   const keyboard=box.contains(document.activeElement)&&target.matches(':focus-visible')
   box.inert=true
   box.classList.add('as-consuming')
   // The hinge is on the left. The open mouth faces the arriving wave.
   fly(lid,[
     {transform:'rotate(0deg)'},{transform:'rotate(6deg)',offset:.09},
     {transform:'rotate(-91deg)',offset:.29},{transform:'rotate(-79deg)',offset:.42},
     {transform:'rotate(-84deg)',offset:.73},{transform:'rotate(0deg)',offset:.84},
     {transform:'rotate(-13deg)',offset:.90},{transform:'rotate(0deg)'}
   ],510,0,'linear','forwards')
   fly(bin,[
     {transform:'none'},{transform:'translate(0,2px) scale(1.03,.84)',offset:.10},
     {transform:'translate(3px,-1px) scale(1.25) rotate(-5deg)',offset:.32},
     {transform:'translate(3px,0) scale(1.17) rotate(2deg)',offset:.66},
     {transform:'translate(3px,1px) scale(1.2,1.09)',offset:.78},
     {transform:'translate(3px,3px) scale(1.23,.94)',offset:.835},
     {transform:'translateY(-1px) scale(1.04,1.09)',offset:.92},
     {transform:'translateY(1px) scale(.86)',opacity:1,offset:.96},
     {transform:'scale(.5)',opacity:0}
   ],528,0,'linear','forwards')
   for(const el of box.querySelectorAll('.as-vmeter>.as-vdot,.as-clock,.as-sample-clock,.as-vplay,.as-vtime,.as-vstop,.as-vsubmit,.as-demo-replay,.as-voicebox>small')){
     fly(el,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(2px) scale(.75)'}],135,0,ease,'forwards')
   }
   // Match the original heights. Animate at most 16 groups along a common curved path.
   const stride=Math.ceil(strips.length/16)
   const pool=document.createDocumentFragment()
   const flights=[]
   for(let i=0;i<strips.length;i+=stride){
     const start=widths[i],last=widths[Math.min(strips.length,i+stride)-1]
     const group=document.createElement('span')
     const x=(start.left+last.right)/2
     group.className='as-sound-fold'
     group.style.left=(start.left-w.left)+'px'
     group.style.width=(last.right-start.left)+'px'
     for(let j=i;j<Math.min(strips.length,i+stride);j++){
       const copy=strips[j].cloneNode(false)
       copy.style.width=Math.min(4,widths[j].width)+'px'
       group.append(copy)
     }
     pool.append(group)
     const dx=cx-x,dy=cy-(w.top+w.height/2),part=i/strips.length
     const arc=19+Math.min(10,-dx*.048)
     // Quadratic approach. All motion is on transform and opacity.
     const keys=[{transform:'none',opacity:1,offset:0}]
     for(let j=1;j<=12;j++){
       const u=j/12,a=u*u*(2.7-1.7*u),q=1-u
       const px=dx*a,py=dy*a-4*arc*q*u-1.5*u
       const k=1-.89*a
       keys.push({offset:u,opacity:u<.86?1:Math.max(0,(1-u)/.14),
          transform:'translate3d('+px.toFixed(2)+'px,'+py.toFixed(2)+'px,0) rotate('+Math.round(40*Math.sin(u*Math.PI))+'deg) scale('+k.toFixed(3)+')'})
     }
     flights.push([group,keys,264+part*34,12+part*102])
   }
   wave.replaceChildren(pool)
   for(const f of flights)fly(...f,'linear','both')
   // No onfinish dependency. Browsers may suspend or cancel animation on hide.
   setTimeout(()=>{if(box.isConnected&&!document.hidden&&!book.voice.capture)haptic('light')},428)
   setTimeout(complete,526)
   return true
 }
 function beforeSend(){
   const wave=$('.as-voicebox .as-wave')
   if(!enabled(wave))return
   const echo=wave.cloneNode(true)
   echo.querySelectorAll('input').forEach(e=>e.remove())
   echo.classList.add('as-flying-wave')
   echo.setAttribute('aria-hidden','true')
   echo.inert=true
   return {echo,from:rect(wave),anchor:hold()}
 }
 function sent(state){
   if(!state)return
   const row=$('.as-feed .as-row:last-of-type'),bubble=row?.querySelector('.as-bubble')
   const wave=bubble?.querySelector('.as-wave')
   if(!enabled(wave)||!ui)return
   const {echo,from,anchor}=state,to=rect(wave),frame=rect(ui)
   const scale=from.width?to.width/from.width:1
   const dx=to.left-from.left,dy=to.top-from.top
   if(!to.width||!from.width)return
   // The floating wave bridges the clip boundary of the chat scroller.
   Object.assign(echo.style,{left:(from.left-frame.left)+'px',top:(from.top-frame.top)+'px',width:from.width+'px'})
   ui.append(echo)
   const move=fly(echo,[{opacity:1,transform:'none'},
      {opacity:.94,offset:.7,transform:'translate3d('+dx*.91+'px,'+(dy*.95-5)+'px,0) scale('+scale+',.92)'},
      {opacity:0,transform:'translate3d('+dx+'px,'+dy+'px,0) scaleX('+scale+')'}],337,0,ease)
   const drop=()=>echo.remove()
   if(move?.finished)move.finished.then(drop,drop)
   setTimeout(drop,380)
   fly(wave,[{opacity:0},{opacity:1}],130,176)
   fly(bubble,[{opacity:0,transform:'translateY(34px) scale(.86)'},{opacity:1,transform:'none'}],330,15,snap)
   fly(row.querySelector('.as-reply'),[{opacity:0},{opacity:.75}],160,170)
   const prev=row.previousElementSibling
   if(prev?.matches('.as-row')&&anchor){
     const shift=anchor-rect(prev).bottom
     if(shift>0&&shift<270){
       const list=Array.from(row.parentNode.children)
       for(const el of list.slice(-9,-1))fly(el,[{transform:'translateY('+shift+'px)'},{transform:'none'}],320)
     }
   }
   shell('sent')
 }
 function advance(wave){
   if(!enabled(wave))return
   // One bar per recorder tick. Never repeat this effect after the meter stops.
   fly(wave,[{transform:'translateX(3.125%)'},{transform:'none'}],50,0,'linear','none')
 }
 return {hold,shell,discard,beforeSend,sent,advance}
})()

;
// One opening gesture. The text node, player, range and playback progress stay intact.
book.transcript=(()=>{
 const running=new WeakMap()
 const reduce=window.matchMedia?.('(prefers-reduced-motion: reduce)')
 const close=el=>running.get(el)?.(true)
 function open(el){
   running.get(el)?.()
   const text=el?.querySelector('.as-trans[aria-hidden="false"]>div>span')
   if(!text?.animate||!text.isConnected||document.hidden||reduce?.matches)return
   const effects=[],layers=[]
   let timer,reveal
   function stop(collapse){
     if(running.get(el)!==stop)return
     running.delete(el)
     clearTimeout(timer)
     document.removeEventListener('visibilitychange',stop)
     reduce?.removeEventListener?.('change',stop)
     // Keep the current soft edge through the 200 ms CSS fade. Canceling it on
     // the same frame as a quick second tap would flash all the remaining text.
     if(collapse===true&&reveal?.playState==='running'&&!document.hidden&&!reduce?.matches){
       try{
         reveal.pause()
         const release=()=>{
           if(running.get(el)!==release)return
           running.delete(el)
           clearTimeout(timer)
           reveal.cancel()
         }
         running.set(el,release)
         timer=setTimeout(release,225)
       }catch{running.delete(el)}
     }
     for(const a of effects)if(a!==reveal||!running.has(el))a.cancel()
     for(const node of layers)node.remove()
   }
   running.set(el,stop)
   function play(node,frames,duration,delay=0){
     const a=node.animate(frames,{duration,delay,fill:'backwards'})
     if(node===text)reveal=a
     effects.push(a)
   }
   try{
     document.addEventListener('visibilitychange',stop)
     reduce?.addEventListener?.('change',stop)
     const style=getComputedStyle(text)
     const height=text.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom)
     const rows=Math.max(1,Math.round(height/parseFloat(style.lineHeight))||1)
     const rtl=style.direction==='rtl'
     // Read all geometry before placing decorative layers. Only existing amplitudes are used.
     const wave=el.querySelector('.as-player .as-wave')
     const source=wave?.querySelector('div')||wave
     const bars=source?Array.from(source.children).slice(0,48).filter(n=>n.matches('i:not(.as-line-only)')):[]
     const masks=window.CSS?.supports?.('mask-position','50% 0')
     if(masks&&bars.length){
       const box=wave.getBoundingClientRect(),row=text.getBoundingClientRect()
       const caret=el.querySelector('.as-trans-caret')?.getBoundingClientRect()
       const stamp=el.querySelector('.as-vstamp')?.getBoundingClientRect()
       const gap=getComputedStyle(source).columnGap
       const mid=Math.max(box.left+box.width*.65,caret?.right+13)
       const path=bars.map(node=>({node,rect:node.getBoundingClientRect()})).filter(({rect})=>
          rect.left>=mid-6&&rect.right<=Math.min(mid+6,stamp?.left-6,box.right))
       const dy=row.top-box.top
       const layer=(cls,items=[])=>{
         const node=document.createElement('span')
         node.className=cls
         node.setAttribute('aria-hidden','true')
         node.style.columnGap=gap
         for(const i of items)node.append(i.cloneNode(false))
         layers.push(node)
         wave.append(node)
         return node
       }
       play(layer('as-trans-scan',bars),[
         {opacity:0,maskPosition:'100% 0',transform:'none'},
         {opacity:1,maskPosition:'76% 0',transform:'scaleY(1.17)',offset:.24},
         {opacity:1,maskPosition:'24% 0',transform:'scaleY(1.17)',offset:.76},
         {opacity:0,maskPosition:'0% 0',transform:'none'}
       ],235)
       // Let the highlighted bars descend through the gap beside the caret and merge into the rule.
       if(path.length>=2){
         const start=path[0].rect.left,end=path.at(-1).rect.right
         const strip=layer('as-trans-bridge',path.map(p=>p.node))
         Object.assign(strip.style,{left:start-box.left+'px',width:end-start+'px'})
         const travel=dy-box.height/2
         play(strip,[
           {opacity:0,transform:'none'},
           {opacity:1,transform:'translateY(7px) scaleY(.95)',offset:.2},
           {opacity:.95,transform:'translateY('+travel*.85+'px) scaleY(.48)',offset:.74},
           {opacity:0,transform:'translateY('+travel+'px) scale(2.2,.04)'}
         ],154,106)
       }
       const rule=layer('as-trans-rule')
       Object.assign(rule.style,{left:row.left-box.left+'px',width:row.width+'px',top:dy+'px',
          transformOrigin:(path.length>=2?mid-row.left:row.width/2)+'px center'})
       play(rule,[
         {opacity:0,transform:'scaleX(.02)'},
         {opacity:.85,transform:'scaleX(.13)',offset:.12},
         {opacity:.46,transform:'scaleX(.9)',offset:.46},
         {opacity:0,transform:'none'}
       ],360,211)
     }
     if(masks&&rows<=8){
       // Each soft edge follows a line of the original, selectable text. No tokenization or text copies.
       const lines=Array.from({length:rows},(_,i)=>i)
       const stagger=Math.min(107,245/Math.max(1,rows-1))
       const duration=268+stagger*(rows-1)
       const maskImage=lines.map(()=>'linear-gradient('+(rtl?'270':'90')+'deg,#000 42%,transparent 56%)').join(',')
       const maskSize='240% calc('+100/rows+'% + 1px)'
       const frames=Array.from({length:17},(_,f)=>({
         maskImage,maskSize,
         maskPosition:lines.map(i=>{
           const p=Math.min(1,Math.max(0,(f*duration/16-i*stagger)/268))
           return ((rtl?p:1-p)*100).toFixed(2)+'% '+(100*i/Math.max(1,rows-1)).toFixed(2)+'%'
         }).join(',')
       }))
       play(text,frames,duration,189)
     }else{
       // One bounded fade for very long messages and WebViews without masks.
       play(text,[{opacity:0,transform:'translateY(-4px)'},{opacity:1,transform:'none'}],250,92)
     }
     timer=setTimeout(stop,800)
     Promise.all(effects.map(a=>a.finished)).then(stop,stop)
   }catch{stop()}
 }
 return {open,close}
})()

;
// Только локальная подготовка. Обрабатывать очередь снимков последовательно.
// Сервер принимает JPEG до 5 МБ. Остальные пороги заданы для прототипа.
async function prepareSupportPhoto(file) {
  const sourceLimit = 25000000, pixelLimit = 52000000, side = 1920, outputLimit = 900000
  const fail = reason => { throw new Error(reason) }
  if (!file || typeof file.slice !== 'function') fail('format')
  if (!Number.isSafeInteger(file.size) || file.size < 1 || file.size > sourceLimit) fail('size')
  const mime = String(file.type || '').toLowerCase().split(';')[0].trim()
  if (mime && mime !== 'application/octet-stream' &&
      !/^image\/(jpeg|jpg|pjpeg|png|x-png|gif|webp|heic|heif|avif)$/.test(mime)) fail('format')

  function read(blob, method) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader()
      reader.onload = () => resolve(reader.result)
      reader.onerror = reader.onabort = () => reject(new Error('decode'))
      reader[method](blob)
    })
  }
  function check(w, h) {
    if (!(w > 0 && h > 0)) fail('decode')
    if (w * h > pixelLimit) fail('size')
  }

  // Проверяем байты, включая случаи, когда расширение или MIME не соответствуют содержимому.
  function inspect(buffer) {
    const b = new Uint8Array(buffer), v = new DataView(buffer)
    const ascii = (at, count) => String.fromCharCode(...b.subarray(at, at + count))
    if (b[0] === 255 && b[1] === 216 && b[2] === 255) {
      // Ранний отсев очень больших JPEG. Окончательная проверка после декодирования.
      let p = 2
      while (p + 8 < b.length && b[p] === 255) {
        while (b[p] === 255) p++
        const marker = b[p++]
        if (marker === 218 || marker === 217 || p + 7 > b.length) break
        if (marker >= 192 && marker <= 207 && ![196,200,204].includes(marker)) {
          check(v.getUint16(p + 5), v.getUint16(p + 3))
          break
        }
        const n = v.getUint16(p)
        if (n < 2) break
        p += n
      }
      return 'jpeg'
    }
    if (b[0] === 137 && ascii(1,3) === 'PNG' && b[4] === 13 && b[5] === 10 && b[6] === 26 && b[7] === 10) {
      if (b.length >= 24) check(v.getUint32(16), v.getUint32(20))
      return 'png'
    }
    if (/^GIF8[79]a$/.test(ascii(0,6))) {
      if (b.length >= 10) check(v.getUint16(6,true), v.getUint16(8,true))
      return 'gif'
    }
    if (ascii(0,4) === 'RIFF' && ascii(8,4) === 'WEBP') {
      if (ascii(12,4) === 'VP8X' && b.length >= 30) {
        const u24 = i => b[i] + b[i+1] * 256 + b[i+2] * 65536
        check(u24(24)+1, u24(27)+1)
      }
      return 'webp'
    }
    if (ascii(4,4) === 'ftyp') {
      const brands = [ascii(8,4)]
      for (let i = 16; i + 4 <= Math.min(b.length,128,v.getUint32(0)); i += 4) brands.push(ascii(i,4))
      if (brands.includes('avif')) return 'avif'
      if (brands.some(x => ['heic','heix','hevc','hevx'].includes(x))) return 'heic'
      if (brands.includes('mif1')) return 'heif'
    }
    fail('format')
  }

  let bitmap, image, url, canvas
  try {
    const header = file.slice(0,262144)
    const format = inspect(header.arrayBuffer ? await header.arrayBuffer() : await read(header,'readAsArrayBuffer'))
    const source = file.slice(0, file.size, 'image/' + format)
    // Правильный поворот применяет декодер. Не поворачивать повторно по EXIF.
    if (typeof createImageBitmap === 'function') {
      try { bitmap = await createImageBitmap(source,{imageOrientation:'from-image'}) }
      catch { /* WebKit может декодировать этот же формат через Image. */ }
    }
    if (!bitmap) {
      image = new Image()
      image.decoding = 'async'
      url = URL.createObjectURL(source)
      await new Promise((resolve, reject) => {
        image.onload = resolve
        image.onerror = () => reject(new Error('decode'))
        image.src = url
      })
    }
    const w = bitmap ? bitmap.width : image.naturalWidth
    const h = bitmap ? bitmap.height : image.naturalHeight
    check(w,h)
    canvas = document.createElement('canvas')
    const ctx = canvas.getContext('2d',{alpha:false})
    if (!ctx) fail('decode')
    let rendered = false
    for (const [edge,quality] of [[side,0.88],[side,0.76],[1440,0.74],[1024,0.68]]) {
      const scale = Math.min(1,edge / Math.max(w,h))
      const width = Math.max(1,Math.round(w*scale)), height = Math.max(1,Math.round(h*scale))
      if (!rendered || canvas.width !== width || canvas.height !== height) {
        canvas.width = width
        canvas.height = height
        ctx.imageSmoothingEnabled = true
        ctx.imageSmoothingQuality = 'high'
        ctx.fillStyle = '#fff'
        ctx.fillRect(0,0,width,height)
        ctx.drawImage(bitmap || image,0,0,width,height)
        rendered = true
      }
      let src
      if (typeof canvas.toBlob === 'function') {
        const blob = await new Promise(resolve => canvas.toBlob(resolve,'image/jpeg',quality))
        if (!blob || blob.type !== 'image/jpeg' || !blob.size) fail('decode')
        if (blob.size > outputLimit) continue
        src = await read(blob,'readAsDataURL')
      } else {
        src = canvas.toDataURL('image/jpeg',quality)
      }
      const prefix = 'data:image/jpeg;base64,'
      if (typeof src !== 'string' || !src.startsWith(prefix) || src.length === prefix.length) fail('decode')
      if (src.length - prefix.length > Math.ceil(outputLimit / 3) * 4) continue
      // Перекодирование удаляет EXIF. Исходное имя не передаём в чат.
      return {src,width,height,name:'photo.jpg'}
    }
    fail('size')
  } catch (e) {
    if (e?.message === 'size' || e?.message === 'format') throw e
    throw new Error('decode')
  } finally {
    if (typeof bitmap?.close === 'function') bitmap.close()
    if (image) {
      image.onload = image.onerror = null
      image.removeAttribute('src')
    }
    if (url) URL.revokeObjectURL(url)
    if (canvas) { canvas.width = 0; canvas.height = 0 }
  }
}

;
// Support staff only. The inner circle is already rendered by the caller.
const asAvatarStatus = (() => {
  const seal = 'M9.89 1.14C10.92 -0.37 13.08 -0.37 14.11 1.14Q15.14 2.35 16.67 1.98C18.4 1.35 20.15 2.63 20.09 4.46Q20.21 6.03 21.67 6.64C23.43 7.15 24.1 9.21 22.98 10.65Q22.15 12 22.98 13.35C24.1 14.79 23.43 16.85 21.67 17.36Q20.21 17.97 20.09 19.54C20.15 21.37 18.4 22.65 16.67 22.02Q15.14 21.65 14.11 22.86C13.08 24.37 10.92 24.37 9.89 22.86Q8.86 21.65 7.33 22.02C5.6 22.65 3.85 21.37 3.91 19.54Q3.79 17.97 2.33 17.36C0.57 16.85 -0.1 14.79 1.02 13.35Q1.85 12 1.02 10.65C-0.1 9.21 0.57 7.15 2.33 6.64Q3.79 6.03 3.91 4.46C3.85 2.63 5.6 1.35 7.33 1.98Q8.86 2.35 9.89 1.14Z'
  function state(p) {
    if (p?.banned === true || p?.is_banned === true) return 'banned'
    return p?.verified === true ? 'verified' : ''
  }
  function label(p) {
    const s = state(p)
    return s === 'banned' ? 'Клиент заблокирован' : s === 'verified' ? 'Клиент проверен' : ''
  }
  function wrap(circle, p) {
    const s = state(p)
    if (!s) return circle
    const blocked = s === 'banned'
    const bg = blocked ? '<circle cx="12" cy="12" r="11.75" fill="#F34651"/>' :
      '<path d="' + seal + '" fill="#1D96FA"/>'
    const ink = blocked ? 'M8 8L16 16M16 8L8 16' : 'M6.7 12.2L10.3 15.8L17.6 8.5'
    return '<span class="as-status-anchor">' + circle +
      '<svg class="as-status-seal" data-status="' + s + '" viewBox="-2 -2 28 28" role="img" aria-label="' + label(p) + '" focusable="false">' +
      '<g stroke="var(--as-status-rim,#181724)" stroke-width="4" paint-order="stroke fill" stroke-linejoin="round">' + bg + '</g>' +
      '<path d="' + ink + '" stroke="#fff" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/></svg></span>'
  }
  return {state, label, wrap}
})()

;
const queueKeys=['all','waiting','mine','done']
const queueLabels={all:'Все',waiting:'Ждут',mine:'Мои',done:'Решено'}
const queueTitles={all:'Все обращения',waiting:'Ждут ответа',mine:'Мои обращения',done:'Решено'}
const queueSummary=n=>broken==='queue'?'':offline?'Нет сети · сохранённые данные':'Всего '+n.all+' · У меня '+n.mine
const queueLabel=(key,n)=>queueTitles[key]+(broken==='queue'?'':' · '+n[key])
function queueBadge(n){
 return broken==='queue'||!n.waiting?'':count(n.waiting>99?'99+':n.waiting)
}
function queue(){
 const q=queueFor(threads,filter,me)
 const filters=queueKeys.map(key=>{
   const badge=key==='waiting'?queueBadge(q.count):''
   const attrs='aria-pressed="'+(filter===key)+'" aria-label="'+queueLabel(key,q.count)+'" tabindex="'+(filter===key?0:-1)+'"'
   return button('filter:'+key,'<span class="as-filter-name">'+queueLabels[key]+badge+'</span>','',attrs)
 }).join('')
 const header=topbar('Поддержка',queueSummary(q.count),'',ib('search','edit','Написать клиенту','as-soft'))
 const lens='<span aria-hidden="true" class="as-lens" style="--q-slot:'+queueKeys.indexOf(filter)+'"><span class="as-glass"></span></span>'
 const bar='<div class="as-filters" role="group" aria-label="Фильтр обращений">'+lens+filters+'</div>'
 return '<section class="as-pane as-queue">'+header+bar+'<div class="as-scroll as-tickets">'+queueItems(!$('.as-queue'),q)+'</div></section>'
}

function queueItems(animate=false,q=queueFor(threads,filter,me)){
 if(broken==='queue')return failure()
 if(q.wait)return queueGhost()
 const {rows,count:totals}=q
 let index=0
 if(!rows.length){
   if(!totals.all)return blank('chat','Обращений пока нет','Здесь появятся сообщения клиентов.',button('search','Написать клиенту','as-soft'))
   const titles={waiting:'Никто не ждёт ответа',mine:'У вас нет открытых обращений',done:'Пока нет решённых обращений'}
   return blank('chat',titles[filter]||'Здесь пока пусто','',button('filter:all','Все обращения','as-soft'))
 }
 function row(t){
   const selected=page==='chat'&&t.id===tid
   const pending=t.wait!=null,urgent=pending||t.deliveryIssue||t.call
   const minutes=pending?elapsed(t.wait):0
   const duration=minutes===0?'меньше минуты':minutes<60?minutes+' мин':minutes<1440?Math.floor(minutes/60)+' ч '+minutes%60+' мин':Math.floor(minutes/1440)+' д '+Math.floor(minutes%1440/60)+' ч'
   const stamp=pending?'Ждёт '+duration:t.updated?(day(t.updated)===day(Date.now())?time(t.updated):dayName(t.updated)):''
   const tone=pending?(minutes>=15?'as-red':'as-gold'):'as-flat'
   const name=esc(t.name||'Клиент')
   const avatar='<span class="as-avatar" aria-hidden="true">'+esc(Array.from(t.name||'К')[0].toUpperCase())+'</span>'
   const title='<span class="as-line"><b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'+name+'</b><span class="as-time '+tone+'" style="flex:none">'+esc(stamp)+'</span></span>'
   const last=visible(t).at(-1)
   const text=last?((last.from==='op'?(last.author===me?'Вы':last.author||'Поддержка')+' · ':'')+bodyText(last)):''
   const preview=last?.client_hidden_at!=null?'Удалено у клиента · '+text:last?.delivery==='error'?'Не отправлено · '+text:text
   const owner=t.phase==='done'?'Решено':t.agent===me?'У меня':t.agent
   const meta=[subject(t),owner,t.channel!=='Приложение'?t.channel:'',t.access].filter(Boolean)
   if(t.call)meta.unshift('Перезвонить')
   if(t.deliveryIssue)meta.unshift('Сбой доставки в Telegram')
   const tags='<span class="as-tags" style="overflow-wrap:anywhere">'+meta.map((v,i)=>i===0&&(t.deliveryIssue||t.call)?'<span class="'+(t.deliveryIssue?'as-red':'as-gold')+'">'+esc(v)+'</span>':esc(v)).join(' · ')+'</span>'
   const detail='<span class="as-grow">'+title+(preview?'<small>'+esc(preview)+'</small>':'')+tags+'</span>'
   const rise=animate&&index<8
   const delay=rise?' style="--q-delay:'+(index++*19)+'ms"':''
   return button('enter:'+esc(t.id),asAvatarStatus.wrap(avatar,t.client)+detail,'as-ticket'+(urgent?' as-wait':'')+(selected?' as-marked':'')+(rise?' as-q-in':''),(selected?'aria-current="true"':'')+delay)
 }
 if(filter!=='all'){
   return separator(queueTitles[filter],filter==='waiting'?'':cap(rows.length))+rows.map(row).join('')+queueTail()
 }
 // queueFor puts requests requiring action first, including failed deliveries and calls.
 const split=q.split??totals.waiting
 return (split?separator('Ждут ответа')+rows.slice(0,split).map(row).join(''):'')+
   (split<rows.length?separator(split?'Другие обращения':'Все обращения')+rows.slice(split).map(row).join(''):'')+queueTail()
}

// Keep the same track, thumb and focus while queue counts and rows change.
function refreshQueue(changed=false){
 const pane=$('.as-queue')
 if(!pane)return
 const q=queueFor(threads,filter,me),list=pane.querySelector('.as-tickets')
 const sub=pane.querySelector('.as-header small')
 if(sub)sub.textContent=queueSummary(q.count)
 const buttons=Array.from(pane.querySelectorAll('.as-filters button'))
 buttons.forEach((b,i)=>{
   const key=queueKeys[i],selected=key===filter
   b.setAttribute('aria-pressed',String(selected))
   b.setAttribute('aria-label',queueLabel(key,q.count))
   b.tabIndex=selected?0:-1
   if(key==='waiting'){
     const badge=queueBadge(q.count),n=b.querySelector('.as-count')
     if(!badge)n?.remove()
     else if(n)n.textContent=q.count.waiting>99?'99+':q.count.waiting
     else b.querySelector('.as-filter-name').insertAdjacentHTML('beforeend',badge)
   }
 })
 const focused=document.activeElement,active=buttons[queueKeys.indexOf(filter)]
 const restore=list.contains(focused)?focused.dataset.act:null
 const offset=changed?0:list.scrollTop
 list.innerHTML=queueItems(changed,q)
 list.scrollTop=offset
 if(restore||changed&&buttons.includes(focused)){
   const same=restore&&!changed&&Array.from(list.querySelectorAll('[data-act]')).find(b=>b.dataset.act===restore)
   ;(same||active)?.focus({preventScroll:true})
 }
}

// The position is in units of a segment. No measurements during a draw.
// Exact underdamped spring, with velocity carried across taps and reversals.
function queueSpring(x,v,target,w,dt){
 const z=.84, wd=w*Math.sqrt(1-z*z),a=x-target,b=(v+z*w*a)/wd
 const decay=Math.exp(-z*w*dt),s=Math.sin(wd*dt),c=Math.cos(wd*dt)
 const delta=decay*(a*c+b*s)
 return [target+delta,decay*wd*(b*c-a*s)-z*w*delta]
}
function queueMotion(bar){
 if(bar._motion)return bar._motion
 const node=bar.querySelector('.as-lens'),labels=Array.from(bar.querySelectorAll('.as-filter-name'))
 let x=queueKeys.indexOf(filter),dest=x,v=0,lift=0,pressed=false,tracking=false
 let halo=(x-1.5)/2,light=halo,frame=0,last=0
 function move(now){
   frame=0
   if(!bar.isConnected)return
   const quiet=lowMotion(),dt=Math.min(.05,Math.max(0,(now-last)/1000))
   last=now
   if(quiet){x=dest;v=lift=halo=0}
   else{
     ;[x,v]=queueSpring(x,v,dest,tracking?64:21,dt)
     const amount=Math.min(1,Math.abs(v)/8)
     const lightTarget=pressed?light:Math.max(-1,Math.min(1,(x-1.5)/2+v*.079))
     lift+=((pressed?1:amount*.67)-lift)*(1-Math.exp(-dt*(pressed?27:21)))
     halo+=(lightTarget-halo)*(1-Math.exp(-dt*25))
   }
   const resting=quiet||(Math.abs(dest-x)<.0007&&Math.abs(v)<.012&&
     Math.abs(Number(pressed)-lift)<.004&&Math.abs((pressed?light:(x-1.5)/2)-halo)<.007)
   if(resting){x=dest;v=0;lift=Number(!quiet&&pressed);halo=pressed?light:(dest-1.5)/2}
   const speed=Math.min(1,Math.abs(v)/10)
   const css=node.style
   css.setProperty('--q-slot',x.toFixed(5))
   css.setProperty('--q-lift',lift.toFixed(3))
   css.setProperty('--q-tide',speed.toFixed(3))
   css.setProperty('--q-halo',halo.toFixed(3))
   labels.forEach((el,i)=>{
     // Follow the actual lens. A label is never squeezed or stretched horizontally.
     const gain=Math.max(0,1-Math.abs(i-x))
     const n=gain*gain*(3-2*gain)
     el.style.color=resting&&!pressed?'':'rgb('+Math.round(199+51*n)+','+Math.round(199+51*n)+','+Math.round(209+44*n)+')'
     el.style.transform=n&&lift?'scale('+(1+.055*n*lift).toFixed(4)+')':''
   })
   if(!resting)frame=requestAnimationFrame(move)
 }
 function to(index,down=false,dragging=false,shine=0){
   dest=index;pressed=down;tracking=dragging;light=shine
   if(lowMotion()){
     if(frame)cancelAnimationFrame(frame)
     move(performance.now());return
   }
   if(!frame){last=performance.now();frame=requestAnimationFrame(move)}
 }
 return bar._motion={to,position:()=>x}
}
function switchQueueFilter(key){
 const i=queueKeys.indexOf(key),bar=$('.as-filters')
 if(i<0||!bar)return
 const motion=queueMotion(bar)
 bar.classList.remove('as-q-slide')
 motion.to(i)
 if(key===filter)return
 filter=key
 refreshQueue(true)
 haptic('select')
 queueLoad()
}

{
 let drag=null,swallow=null
 const clampSlot=x=>Math.min(queueKeys.length-1,Math.max(0,x))
 const glint=x=>Math.min(1,Math.max(-1,x))
 root.addEventListener('pointerdown',e=>{
   if(!e.isPrimary||e.button!==0||drag)return
   swallow=null
   const button=e.target.closest('.as-filters button')
   if(!button)return
   const bar=button.parentElement,slot=queueKeys.indexOf(button.dataset.act.split(':')[1])
   const box=button.getBoundingClientRect(),width=box.width
   if(!width||slot<0)return
   const motion=queueMotion(bar)
   const offset=(e.clientX-box.left)/width-.5
   drag={id:e.pointerId,bar,button,motion,width,x:e.clientX,y:e.clientY,slot,offset,pos:slot,sliding:false}
   motion.to(slot,true,false,glint(2*offset))
   button.setPointerCapture?.(e.pointerId)
 })
 root.addEventListener('pointermove',e=>{
   const g=drag
   if(!g||e.pointerId!==g.id)return
   const dx=e.clientX-g.x,dy=e.clientY-g.y
   if(!g.sliding){
     if(Math.max(Math.abs(dx),Math.abs(dy))<6)return
     if(Math.abs(dy)>Math.abs(dx)){end(e);return}
     g.sliding=true
     g.bar.classList.add('as-q-slide')
   }
   g.pos=clampSlot(g.slot+dx/g.width)
   const shine=glint((g.slot+g.offset+dx/g.width-g.motion.position())*2)
   g.motion.to(g.pos,true,true,shine)
 })
 function end(e){
   const g=drag
   if(!g||e.pointerId!==g.id)return
   drag=null
   if(!g.bar.isConnected)return
   const accepted=e.type==='pointerup'
   if(!accepted||g.sliding)swallow=g.bar
   // Taps commit through the regular click, including VoiceOver and keyboard.
   if(accepted&&!g.sliding){g.motion.to(g.slot);return}
   switchQueueFilter(accepted?queueKeys[Math.round(g.pos)]:filter)
   if(accepted)persist()
 }
 for(const event of ['pointerup','pointercancel','lostpointercapture'])root.addEventListener(event,end)
 window.addEventListener('blur',()=>{if(drag)end({pointerId:drag.id,type:'blur'})})
 root.addEventListener('click',e=>{
   if(!swallow||!e.detail||!swallow.contains(e.target))return
   swallow=null
   e.preventDefault()
   e.stopImmediatePropagation()
 },true)
 root.addEventListener('keydown',e=>{
   if(e.altKey||e.ctrlKey||e.metaKey||!e.target.closest('.as-filters button'))return
   const i=queueKeys.indexOf(filter),n=queueKeys.length
   const next={ArrowRight:(i+1)%n,ArrowLeft:(i+n-1)%n,Home:0,End:n-1}[e.key]
   if(next===undefined)return
   e.preventDefault()
   switchQueueFilter(queueKeys[next])
   persist()
 })
}

;
function sheet(title,body,cl=''){
 return `<div class="as-shade"><div class="as-sheet ${cl}" role="dialog" aria-modal="true" aria-label="${esc(title)}">${flex('<h2>'+title+'</h2>',ib('close','x',l('Закрыть','Close'),'as-round',18))}<div class="as-scroll as-sheet-body">${body}</div></div></div>`
}
const btnMain=(id,text)=>button(id,text,'as-main')
function dialog(){
 const t=current(),m=visible(t).find(v=>v.id===focusId)
 const list=arr=>arr.map(r=>action(...r)).join('')
 switch(modal){
 case 'conversations':return staff()?'':sheet(l('Мои обращения','Conversations'),threadList().map(v=>action('enter:'+v.id,v.order?'box':'chat',subject(v),esc(bodyText(visible(v).at(-1))),count(v.unread)+icon('right',16))).join(''))
 case 'call':return book.handset.html(t)
 case 'search':return sheet('Написать клиенту','<label class="as-find">'+icon('search')+'<input type="search" placeholder="Имя или номер заказа" aria-label="Имя или номер заказа"></label><div class="as-results">'+results()+'</div>')
 case 'person':return staff()?book.people.html(t):''
 case 'manage':{
   if(!staff())return ''
   const mine=t.agent===me
   const more=op()?(mine?list([['transfer','swap','Передать оператору'],['note','doc','Заметка для команды',t.note?'Есть заметка':'Клиент её не увидит']])+(t.phase==='done'?action('reopen','reset','Возобновить'):(t.canResolve===false||t.wait!=null||t.deliveryIssue||t.call?'<p>Чтобы закрыть вопрос, сначала ответьте клиенту и обработайте активные заявки.</p>':action('resolve','circle','Отметить решённым'))):action(t.agent?'take':'claim','headset',t.agent?'Принять у оператора':'Взять обращение')):''
   return book.people.menu(t,hostActions(t)+more)
 }
 case 'take':return sheet('Принять обращение?',`<p>Сейчас отвечает ${esc(t.agent)}. После передачи вы станете ответственным.</p>`+btnMain('claim','Принять'))
 case 'transfer':return sheet('Передать оператору',staffList(t))
 case 'note':return sheet('Заметка для команды','<p>Клиент её не увидит</p><textarea class="as-memo" maxlength="1000" aria-label="Заметка для команды" placeholder="Добавить заметку">'+esc(t.note)+'</textarea>'+btnMain('saveNote','Сохранить'))
 case 'gate':return sheet(l('Доступ ограничен','Access restricted'),'<p>'+l('Если нужна помощь с доступом, напишите в бот поддержки.','For help with access, contact the support bot.')+'</p>'+action('bot','bot',l('Написать в поддержку','Contact support')))
 case 'view':{
 const {images,i,caption}=viewer
 return `<div class="as-view" role="dialog" aria-modal="true" aria-label="${l('Просмотр фото','Photo viewer')}">${flex('<b>'+ (i+1)+' / '+images.length+'</b>',ib('close','x',l('Закрыть','Close'),'as-round'))}<div class="as-zoom">${pic(images[i],l('Фото','Photo')+' '+(i+1))}</div><div class="as-line">${images.length>1?ib('prev','left',l('Назад','Previous'),'as-round'):''}<p>${esc(caption)}</p>${images.length>1?ib('next','right',l('Далее','Next'),'as-round'):''}</div></div>`
 }
 default:return ''
 }
}

;
// The dialog owns only the transition. Confirming or cancelling stays in act().
book.handset=(()=>{
 let flight=null
 function html(t){
   const title=l('Обратный звонок','Request a call')
   const body=t.call?l('Заявка уже у оператора.','Support has your request.'):
     l('Оператор получит просьбу перезвонить на подтверждённый номер из профиля.','Support will be asked to call the verified number on your profile.')
   return `<div class="as-shade as-handset-shade">
     <div class="as-handset-veil" aria-hidden="true"></div>
     <section class="as-handset as-scroll" role="dialog" aria-modal="true" aria-labelledby="as-handset-title" aria-describedby="as-handset-body">
       <div class="as-handset-inner">
         ${ib('close','x',l('Закрыть','Close'),'as-round',18)}
         <span class="as-handset-badge" aria-hidden="true">${icon('phone',28)}</span>
         <h2 id="as-handset-title">${title}</h2>
         <p id="as-handset-body">${body}</p>
         ${btnMain(t.call?'cancelcall':'request',t.call?l('Отменить заявку','Cancel request'):l('Попросить перезвонить','Request a call'))}
       </div>
     </section>
   </div>`
 }
 function reset(){
   const f=flight
   flight=null
   if(!f)return
   for(const track of f.tracks){
     track.onfinish=track.oncancel=null
     track.cancel()
   }
   f.glyph.remove()
   f.badge.style.visibility=''
 }
 function finish(f){
   if(f!==flight)return
   reset()
   if(f.card.isConnected)f.done?.()
 }
 function fly(done){
   const card=over.querySelector('.as-handset')
   const trigger=stack.querySelector('.as-header [data-act="call"]')
   if(!card||!trigger||!card.animate||lowMotion())return done?.()
   const shade=card.parentElement,badge=card.querySelector('.as-handset-badge svg')
   const source=trigger.querySelector('svg')
   if(!source||!badge)return done?.()
   // Work in the overlay's own CSS pixels, including inside a scaled preview.
   const frame=shade.getBoundingClientRect(),a=trigger.getBoundingClientRect(),b=card.getBoundingClientRect()
   const from=source.getBoundingClientRect(),to=badge.getBoundingClientRect()
   if(![frame,a,b,from,to].every(r=>r.width&&r.height))return done?.()
   const sx=shade.clientWidth/frame.width,sy=shade.clientHeight/frame.height
   const delta=(p,q)=>'translate3d('+((p.left-q.left+(p.width-q.width)/2)*sx)+'px,'+((p.top-q.top+(p.height-q.height)/2)*sy)+'px,0)'
   // Keep the handset circular while the shell grows from a circle into a rectangle.
   const glyph=badge.cloneNode(true)
   glyph.classList.add('as-handset-fly')
   Object.assign(glyph.style,{left:(to.left-frame.left)*sx+'px',top:(to.top-frame.top)*sy+'px',width:to.width*sx+'px',height:to.height*sy+'px'})
   // A scrolled, very short dialog can have its badge outside the clip.
   if(to.top<b.top||to.bottom>b.bottom)glyph.style.visibility='hidden'
   badge.style.visibility='hidden'
   shade.append(glyph)
   const f=flight={card,glyph,badge,done,tracks:[]}
   const run=(node,frames,easing='cubic-bezier(.27,.72,.25,1)')=>{
     f.tracks.push(node.animate(frames,{duration:done?290:420,fill:'both',direction:done?'reverse':'normal',easing}))
   }
   try{
     run(card,[
       {transform:delta(a,b)+' scale('+a.width/b.width+','+a.height/b.height+')',borderRadius:'50%'},
       {transform:'none',borderRadius:getComputedStyle(card).borderRadius}
     ])
     run(glyph,[{transform:delta(from,to)+' scale('+from.width/to.width+')'},{transform:'none'}])
     run(card.firstElementChild,[{opacity:0},{offset:.18,opacity:0},{offset:.76,opacity:1},{opacity:1}],'linear')
     run(shade.firstElementChild,[{opacity:0},{opacity:1}],'ease-out')
     f.tracks[0].onfinish=f.tracks[0].oncancel=()=>finish(f)
   }catch{finish(f)}
 }
 function open(){
   reset()
   fly()
 }
 function close(onDone){
   const card=over.querySelector('.as-handset')
   if(!card)return onDone()
   if(card.inert)return
   card.inert=true
   if(lowMotion()){reset();return onDone()}
   const f=flight
   if(f?.card===card){
     // Escape or tapping the dimmer during entry retraces just the visible part.
     f.done=onDone
     if(f.tracks[0].currentTime===0)return finish(f)
     try{
       for(const track of f.tracks)track.reverse()
     }catch{finish(f)}
     return
   }
   reset()
   fly(onDone)
 }
 return {html,open,close,reset}
})()

;
function topbar(title,sub='',left='',right='',mark='',tap=''){
 const text=`<h2>${title}</h2>${sub?`<small>${sub}</small>`:''}`
 return `<header class="as-line as-header">${left}${mark}${tap?button(tap,`<span class="as-grow">${text}</span>`+threadsBadge(),'as-grow as-title'):`<div class="as-grow">${text}</div>`}${right}</header>`
}
const back=()=>ib('back','left',l('Назад','Back'),'as-flat',22)
const separator=(a,n='')=>flex(`<h3>${a}</h3>`,n,'as-section')
function blank(k,title,p,btn=''){return `<div class="as-blank"><span class="as-orb">${icon(k,31)}</span><h3>${title}</h3><p>${p}</p>${btn}</div>`}
function failure(){return blank('wifi',l('Не удалось загрузить','Couldn’t load'),l('Проверьте соединение и попробуйте ещё раз.','Check your connection and try again.'),button('retryload',l('Повторить','Try again'),'as-soft'))}
function orderBar(t){
 const line=orderLine(t)
 const more=flex(orderMore(t),'','as-info')
 return `<div class="as-context ${expanded?'as-expanded':''}">${button('order',icon(t.order?'box':'chat',18)+`<span class="as-grow">${subject(t)}</span><span>${line}</span>`+icon('down',16),'as-order','aria-expanded="'+expanded+'"')}<div class="as-unfold" ${expanded?'':'inert'}><div>${more}</div></div></div>`
}
function quote(t,id,editing=false){
 const m=visible(t).find(v=>v.id===id)||t.stubs?.get(id)
 if(!m&&!staff()&&t.messages.some(r=>r.id===id&&r.client_hidden_at!=null))return ''
 const name=m?nameOf(m,t):l('Сообщение','Message')
 const content=(m?.images[0]?pic(m.images[0]):'')+`<span class="as-grow"><b>${esc(name)}</b><small>${m?esc(bodyText(m)):l('Сообщение недоступно','Message unavailable')}</small></span>`
 const ref=button('jump:'+id,content,'as-quote',m?'':'disabled')
 return editing?flex(ref,ib('unquote','x',l('Убрать цитату','Cancel reply'),'as-flat',17),'as-answer'):ref
}
function bubble(t,m){
 const own=star()?m.from==='op':m.from===role,fail=m.delivery==='error'
 const stamp=`<span class="as-stamp">${m.editedAt?'<span class="as-edited">'+l('изменено','edited')+'</span>':''}${time(m.at)}${own&&!star()?icon(fail?'info':m.delivery==='ok'?'yes':'clock',14):''}</span>`
 return `<article data-id="${m.id}" class="as-row ${draft(t).edit?.id===m.id?'as-editing':''} ${own?'as-own':''} ${fail?'as-failed':''}">
 <span class="as-reveal">${icon('undo',18)}</span><div class="as-bubble ${m.images.length===1?'as-single':''}">
 ${m.quote?quote(t,m.quote):''}
 ${m.images.length?`<div class="as-images as-grid-${m.images.length}">${m.images.map((src,i)=>button('view:'+m.id+':'+i,pic(src,l('Фото','Photo')+' '+(i+1)))).join('')}</div>`:''}
 ${m.voice?voiceMessage(m,stamp):button('msg:'+m.id,`<span>${esc(tx(m.body))}</span>${stamp}`,'as-body','aria-label="'+esc(bodyText(m))+' · '+time(m.at)+(m.editedAt?l(' · изменено',' · edited'):'')+'" aria-haspopup="dialog"')}
 ${audit(t,m)}${m.client_hidden_at!=null?hiddenForCustomer(m):''}
 ${fail?flex(`<span>${offline?l('Нет сети','Offline'):l('Не отправлено','Not sent')}</span>`,button('retry:'+m.id,l('Повторить','Retry'),'as-link'),'as-warning'):''}
 ${op()&&m.tg?flex('<span>Сбой в Telegram</span>',button('tg:'+m.id,'Повторить','as-link'),'as-warning'):''}${tgStale(m)}
 </div>${m.delivery==='ok'&&!star()&&(!op()||t.agent===me&&t.phase!=='done')?ib('reply:'+m.id,'undo',l('Ответить','Reply')+' · '+time(m.at),'as-reply',16):''}</article>`
}
function feed(t){
 if(broken==='load')return failure()
 if(broken==='loading')return `<div class="as-skel">${[62,48,70,51,40,65].map(w=>`<i style="width:${w}%"></i>`).join('')}</div>`
 const ms=visible(t)
 if(!ms.length)return blank('headset',star()?'Сообщений пока нет':op()?'Начните диалог':t.order?l('Вопрос по заказу','Order question'):l('Чем можем помочь?','How can we help?'),star()?'':op()?'Сообщение получит '+esc(t.name)+'.':t.order?l('Номер заказа уже в чате.','We already have your order number.'):l('Напишите оператору в этом чате.','Send a message to our team here.'))
 let last=''
 return olderRow(t)+ms.map(m=>{
 const date=day(m.at),out=(last===date?'':`<div class="as-date">${dayName(m.at)}</div>`)+(marker===m.id?`<div class="as-date as-gold">${l('Новые сообщения','New messages')}</div>`:'')+bubble(t,m)+eventsAfter(t,m)
 last=date
 return out
 }).join('')+(t.phase==='done'&&!staff()&&(t.rating||t.resolution)?`<div class="as-rating">${t.rating?l('Спасибо за оценку','Thanks for your feedback'):l('Вопрос решён?','Did this help?')+flex(button('helped',l('Да','Yes'),'as-soft'),button('reopen',l('Нет, продолжить','No, reopen'),'as-soft'))}</div>`:'')
}
function attachmentLabel(){
 if(panel==='attach')return l('Закрыть панель фото','Close photo panel')
 if(draft().images.length||draft().prepare)return l('Открыть панель фото','Open photo panel')
 return l('Выбрать фото. Удерживайте для камеры и фото из чата','Choose photos. Hold for camera and chat photos')
}
function composer(t){
 const d=draft(t),images=d.images.length
 if(broken)return ''
 if(star())return flex(icon('lock',15),'<span>Только просмотр</span>','as-footer as-readonly')
 if(d.edit)return editComposer(d.edit)
 if(role==='client'&&book.voice?.capture)return voiceComposer(t,d)
 if(op()&&t.agent&&t.agent!==me)return flex(`<small>Ведёт ${esc(t.agent)}</small>`,button('take','Принять у оператора','as-soft'),'as-footer')
 if(op()&&t.phase==='done'&&t.agent===me)return flex('<small>Вопрос решён</small>',button('reopen','Возобновить','as-soft'),'as-footer')
 if(op()&&!t.agent&&!t.prospect)return flex('<small>Без оператора</small>',button('claim','Взять обращение','as-main'),'as-footer')
 const max=op()?3000:1000
 const content=panel?tray(t):''
 return `<div class="as-compose ${panel==='attach'?'as-browsing':''}">
 <div class="as-aux">${d.quote?quote(t,d.quote,true):''}
 ${d.error?flex(`<span role="alert">${esc(d.error)}</span>`,ib('clearError','x',l('Скрыть','Dismiss'),'as-flat',16),'as-warning'):''}
 ${d.prepare?`<small class="as-line as-note">${l('Подготовка фото…','Preparing photos…')}</small>`:''}
 ${selectionStrip(d)}</div>
 <div class="as-compose-line as-dock">${ib('attach','plus',attachmentLabel(),'as-add',24,'aria-keyshortcuts="Shift+Enter" aria-expanded="'+(panel==='attach')+'"')}
 <div class="as-source" aria-live="polite" ${panel==='attach'?'':'inert'}>${panel==='attach'?photoLabel(d):''}</div>
 <div class="as-field"><textarea rows="1" maxlength="${max}" aria-label="${l('Сообщение','Message')}" placeholder="${images?l('Подпись к фото','Add a caption'):fieldHint(t)}" enterkeyhint="enter">${esc(d.body)}</textarea><small class="as-counter"></small>
 ${op()?ib('quick','quick','Быстрые ответы','as-flat',18):''}</div>
 ${role==='client'&&voiceOn()?ib('voiceStart','mic',l('Записать голосовое до минуты','Record voice message up to a minute'),'as-record',23):''}
 ${ib('send','send',l('Отправить','Send'),'as-send',22,d.prepare||(!images&&!d.body.trim())?'disabled':'')}</div>
 <div class="as-tray ${panel?'as-open':''}"><div ${panel?'':'inert'}>${content}</div></div></div>`
}
function selectionStrip(d){
 if(!d.images.length)return ''
 return `<div class="as-strip">${d.images.map((src,i)=>`<div>${button('preview:'+i,pic(src,l('Посмотреть','Preview')+' '+(i+1)))}${ib('remove:'+i,'x',l('Убрать фото','Remove')+' '+(i+1),'as-remove',14)}</div>`).join('')}</div>`
}
function photoLabel(d){
 const n=d.images.length
 if(n){
   const stack=d.images.slice(0,3).map(src=>pic(src)).join('')
   return button('preview:0',`<span class="as-photo-stack">${stack}</span>`+l(n+' из '+limit,n+' of '+limit)+icon('right',13),'as-check-photos','aria-label="'+l('Просмотреть выбранные фото','Preview selected photos')+' · '+n+'"')
 }
 return d.recent.length?l('Вложения','Attachments'):book.imgs?.length?l('Фото из чата','Chat photos'):l('Прикрепить фото','Attach a photo')
}
function photoChoice(i,n){
 return l('Фото ','Photo ')+(i+1)+(n?l(', выбрано под номером ',', selection ')+n:'')
}
function photoSources(t,d){
 // Never inspect the photo library. Include selections even after they age out of recents.
 const pool=new Set(d.recent)
 for(let i=t.messages.length-1;i>=0&&pool.size<18;i--){
   const m=t.messages[i]
   if(m.delivery!=='ok'||!staff()&&m.client_hidden_at!=null)continue
   for(const src of m.images){
     if(pool.size>=18)break
     pool.add(src)
   }
 }
 return [...new Set([...pool,...d.images])]
}
function tray(t){
 const d=draft(t)
 const grip=button('minimize','<i></i>','as-grip','aria-label="'+l('Свернуть','Close')+'"')
 if(panel==='quick')return grip+`<div class="as-quick">${flex('<b>Быстрые ответы</b>',button('sniplang',book.en?'EN':'RU','as-soft'))}${snippets.map((pair,i)=>button('text:'+i,pair[book.en?1:0],'as-option')).join('')}</div>`
 const imgs=book.imgs=photoSources(t,d)
 const source=(key,glyph,label,caption,cls)=>imgs.length
   ?ib(key,glyph,label,'as-glass-action '+cls,26)
   :button(key,'<span class="as-glass-action">'+icon(glyph,25)+'</span>'+caption,'as-empty-action','aria-label="'+label+'"')
 const camera=source('camera','lensCam',l('Снять фото','Take a photo'),l('Камера','Camera'),'as-shoot')
 const gallery=source('gallery','library',l('Открыть галерею','Open photo library'),l('Медиатека','Photos'),'as-library')
 const cells=imgs.map((src,i)=>{
   const n=d.images.indexOf(src)+1
   return button('select:'+i,pic(src)+`<span aria-hidden="true">${n||''}</span>`,'as-cell','aria-pressed="'+!!n+'" aria-label="'+photoChoice(i,n)+'"')
 }).join('')
 const label=l('Выбор фотографий','Photo picker')
 const contents=imgs.length?`<div class="as-thumbs" data-size="${imgs.length}">${cells}</div>${grip}`:grip
 return `<div class="as-picker ${imgs.length?'':'as-no-images'}" role="group" aria-label="${label}">${contents}${camera}${gallery}</div>`
}
function chat(){
 const t=current()
 if(!t.id)return emptyPane()
 if(broken==='gone')return gonePane()
 const title=staff()?esc(t.name):supportName()
 const sub=esc(chatSubtitle(t))
 const head=staff()&&book.people?book.people.header(t):topbar(title,sub,back(),star()?'<span class="as-star-tag">STAR</span>':op()?ib('manage','menu','Действия','as-soft'):ib('call','phone',l('Обратный звонок','Request a call'),'as-soft'),staff()?`<span class="as-avatar">${esc(Array.from(t.name||'К')[0].toUpperCase())}</span>`:`<span class="as-emblem">${icon('headset',21)}</span>`,staff()?'':'conversations')
 const info=star()?'':offline?flex(icon('wifi',16)+l('Нет сети','Offline'),button('online',l('Восстановить','Reconnect'),'as-link'),'as-warning'):t.call?flex(icon('phone',16)+l('Заказан звонок','Callback requested'),button(op()?'called':'cancelcall',op()?'Обработан':l('Отменить','Cancel'),'as-link'),'as-note'):''
 return `<section class="as-pane as-chat ${draft(t).edit?'as-in-edit':''}">${head}${orderBar(t)}${info}<div class="as-log"><div class="as-scroll as-feed" role="log" aria-label="${l('Переписка','Conversation')}">${feed(t)}</div>${button('latest',icon('moreDown',19),'as-latest','aria-label="'+l('В конец','Latest')+'" hidden')}</div>${composer(t)}</section>`
}

;
// Контекст конкретной реплики и рабочая копия правки живут только в текущей вкладке.
let auditId=null,popObserver=null,contextFrame=0,historyFrame=0
const findRow=id=>stack.querySelector('.as-row[data-id="'+id+'"]')
const versionText=v=>v.body||'Без подписи'
function audit(t,m){
 if(!staff()||!m.editedAt)return ''
 const versions=versionsOf(t,m)
 if(versions.length<2)return ''
 const open=auditId===m.id,by=esc(m.from==='op'?m.author:t.name)
 const line=icon('history',16)+'<b>Было</b><span>'+esc(versionText(versions[0]))+'</span><strong>История изменений</strong>'+icon('down',14)
 const items=versions.map((v,i)=>{
  const name=i===0?'Исходная версия':i===versions.length-1?'Текущая версия':'Правка '+i
  return `<div class="as-revision"><b>${name}</b><small>${by} · ${day(v.at)} · ${time(v.at)}</small><p>${esc(versionText(v))}</p></div>`
 }).join('')
 return `<div class="as-audit">${button('versions:'+m.id,line,'as-was','aria-expanded="'+open+'" aria-label="История изменений · '+esc(versionText(versions[0]))+'"')}<div class="as-history" ${open?'':'inert'}><div>${items}</div></div></div>`
}
function setAudit(id){
 if(!staff())return
 if(modal)close()
 const previous=auditId
 auditId=id===previous?null:id
 if(auditId)void loadVersions(current(),current().messages.find(x=>x.id===auditId))
 for(const mid of [previous,auditId]){
   if(!mid)continue
   const el=findRow(mid)?.querySelector('.as-was')
   if(!el)continue
   el.setAttribute('aria-expanded',String(auditId===mid))
   el.nextElementSibling.inert=auditId!==mid
   if(mid===auditId){
     // Follow only the expanding portion below the fold. Keep the first entry visible.
     cancelAnimationFrame(historyFrame)
     const f=log(),history=el.nextElementSibling,until=performance.now()+340
     function reveal(now){
       if(!el.isConnected||auditId!==mid)return
       const a=el.getBoundingClientRect(),b=f.getBoundingClientRect()
       const excess=history.getBoundingClientRect().bottom+10-b.bottom
       const limit=a.top-b.top-6
       if(excess>0&&limit>0)f.scrollTop+=Math.min(limit,excess)
       if(now<until&&!lowMotion())historyFrame=requestAnimationFrame(reveal)
     }
     historyFrame=requestAnimationFrame(reveal)
   }
 }
}
for(const e of ['pointerdown','wheel'])stack.addEventListener(e,()=>cancelAnimationFrame(historyFrame),{passive:true})
let menuTracking=null,pressStart=null
stack.addEventListener('pointerdown',e=>{
 pressStart=e.isPrimary&&e.button===0&&e.target.closest('.as-bubble')?
   {x:e.clientX,y:e.clientY,id:e.pointerId,row:e.target.closest('.as-row')}:null
},{passive:true})
function bindMessageMenu(menu,row){
 const events=new AbortController(),opts={signal:events.signal}
 menuTracking=events
 const held=pressStart?.row===row&&gesture?.row===row?pressStart:null
 const items=Array.from(menu.querySelectorAll('.as-choice'))
 let active=null,drag=!!held,moved=false
 const highlight=(item,vibrate=false)=>{
   if(active===item)return
   active?.classList.remove('as-pointed')
   active=item
   if(!item){menu.classList.remove('as-tracking');return}
   menu.style.setProperty('--choice-y',item.offsetTop+'px')
   menu.style.setProperty('--choice-h',item.offsetHeight+'px')
   item.classList.add('as-pointed')
   menu.classList.add('as-tracking')
   if(vibrate)haptic('select')
 }
 const hit=(x,y)=>{
   const node=document.elementFromPoint(x,y)?.closest('.as-choice')
   return node&&menu.contains(node)?node:null
 }
 menu.addEventListener('pointerover',e=>{if(!drag)highlight(e.target.closest('.as-choice'))},opts)
 menu.addEventListener('pointerleave',()=>{if(!drag)highlight(null)},opts)
 menu.addEventListener('pointerdown',e=>highlight(e.target.closest('.as-choice')),opts)
 menu.addEventListener('keydown',e=>{
   if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key)||e.target.tagName==='TEXTAREA')return
   e.preventDefault()
   const step=e.key==='ArrowDown'?1:-1
   const idx=e.key==='Home'?0:e.key==='End'?items.length-1:(items.indexOf(document.activeElement)+step+items.length)%items.length
   const item=items[idx]
   highlight(item)
   item.focus({preventScroll:true})
   if(item.offsetTop<menu.scrollTop)menu.scrollTop=item.offsetTop
   if(item.offsetTop+item.offsetHeight>menu.scrollTop+menu.clientHeight)
     menu.scrollTop=item.offsetTop+item.offsetHeight-menu.clientHeight
 },opts)
 if(!held)return
 // The press that opened the menu may continue into an action. Never commit on a stationary release.
 const move=(x,y)=>{
   if(!moved&&Math.hypot(x-held.x,y-held.y)<14)return
   moved=true
   highlight(hit(x,y),true)
 }
 window.addEventListener('pointermove',e=>{
   if(drag&&e.pointerId===held.id)move(e.clientX,e.clientY)
 },opts)
 window.addEventListener('pointercancel',e=>{
   if(e.pointerId===held.id){drag=false;highlight(null)}
 },opts)
 window.addEventListener('pointerup',e=>{
   if(!drag||e.pointerId!==held.id)return
   drag=false
   const item=active
   highlight(null)
   if(!moved||!item||item!==hit(e.clientX,e.clientY)||!item.isConnected)return
   const key=item.dataset.act
   if(!/^(reply:|change:|copy$|versions:|view:)/.test(key))return
   skipTap=Date.now()+360
   act(key);persist()
 },opts)
}
function contextPosition(y0,h,mh,top,bottom,gap,side){
 const margin=mh+gap
 const above=side??(y0+h+margin>bottom&&y0-top>bottom-y0-h)
 const y=Math.max(top+(above?margin:0),Math.min(y0,bottom-h-(above?0:margin)))
 return {above,y,my:above?y-margin:y+h+gap}
}
function dismissLift(){
 const old=over.querySelector('.as-curtain')
 if(!old||lowMotion()||!old.animate)return
 old.inert=true
 old.style.pointerEvents='none'
 ui.append(old)
 const panel=old.querySelector('.as-popmenu')
 panel.animate([{transform:getComputedStyle(panel).transform},{transform:'scale(.85)',opacity:0}],{duration:140,easing:'cubic-bezier(.36,0,.4,1)',fill:'both'})
 const out=old.animate([{opacity:1},{opacity:0}],{duration:165,easing:'ease-out'})
 out.onfinish=out.oncancel=()=>old.remove()
}
function releaseContext(){
 menuTracking?.abort();menuTracking=null
 pressStart=null
 popObserver?.disconnect();popObserver=null
 cancelAnimationFrame(contextFrame)
 root.querySelectorAll('.as-picked').forEach(el=>el.classList.remove('as-picked'))
}
function openContext(id,illustrate=false){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 const t=current(),m=visible(t).find(x=>x.id===id),row=findRow(id)
 if(book.voice?.capture||modal||!row||!m||m.delivery==='pending')return
 const bubbleEl=row.querySelector('.as-bubble'),mine=row.classList.contains('as-own')
 const options=[]
 const item=(code,key,label)=>options.push(button(code,icon(key,21)+'<span>'+esc(label)+'</span>','as-choice'))
 if(m.delivery==='ok'&&field()&&!draft().edit)item('reply:'+id,'msgReply',l('Ответить','Reply'))
 if(!draft().edit&&canEditMessage(t,m,role,me))
  item('change:'+id,'msgEdit',m.images.length?l('Изменить подпись','Edit caption'):l('Изменить','Edit'))
 if(copyText(m))item('copy','msgCopy',m.voice?l('Скопировать текст','Copy transcript'):l('Скопировать','Copy'))
 if(typeof canHideSent==='function'&&canHideSent(t,m))item('hideAsk:'+id,'trash',l('Удалить из чата','Remove from my chat'))
 if(staff()&&m.editedAt)item('versions:'+id,'history',l('История изменений','Edit history'))
 if(m.delivery==='error'){
   item('retry:'+id,'reset',l('Повторить','Retry'))
   item('discard:'+id,'trash',l('Удалить у себя','Remove failed message'))
 }
 if(!options.length&&m.images.length)item('view:'+id+':0','picture',l('Открыть фото','View photo'))
 if(!options.length)return
 const copy=bubbleEl.cloneNode(true)
 copy.querySelectorAll('.as-audit,.as-warning,.as-trans-scan,.as-trans-bridge,.as-trans-rule').forEach(el=>el.remove())
 copy.querySelectorAll('[data-act]').forEach(el=>el.removeAttribute('data-act'))
 copy.removeAttribute('style')
 copy.classList.remove('as-drag')
 copy.setAttribute('aria-hidden','true')
 copy.inert=true
 focusId=id
 const keyboard=document.activeElement===field()
 origin=keyboard?field():row.querySelector('.as-body,.as-vstamp')
 modal='context'
 over.innerHTML=`<div class="as-curtain" role="dialog" aria-modal="true" aria-label="${l('Действия с сообщением','Message actions')}"><div class="as-lift ${mine?'as-own':''}"></div><div class="as-popmenu">${options.join('')}</div></div>`
 const lift=over.querySelector('.as-lift'),menu=over.querySelector('.as-popmenu')
 const glow=document.createElement('div')
 glow.className='as-choice-glow'
 glow.setAttribute('aria-hidden','true')
 menu.prepend(glow)
 lift.append(copy)
 const cl=(v,a,b)=>Math.max(a,Math.min(v,b))
 function place(first=false){
   if(modal!=='context'||!lift.isConnected)return
   const target=findRow(id)?.querySelector('.as-bubble')
   if(!target)return close()
   const r=target.getBoundingClientRect(),u=ui.getBoundingClientRect(),c=$('.as-chat').getBoundingClientRect(),f=log().getBoundingClientRect()
   if(r.bottom<=f.top||r.top>=f.bottom)return close()
   const pad=12,gap=8,left=c.left-u.left+pad,right=c.right-u.left-pad
   const bottom=Math.max(80,u.height-pad-(parseFloat(getComputedStyle(root).getPropertyValue('--as-bottom'))||0))
   menu.style.maxHeight=Math.max(52,bottom-pad-gap-54)+'px'
   menu.style.maxWidth=Math.min(268,right-left)+'px'
   menu.style.minWidth=Math.min(196,right-left)+'px'
   const mw=menu.offsetWidth,mh=menu.offsetHeight
   const w=Math.min(r.width,right-left)
   lift.style.width=w+'px'
   const h=Math.min(copy.scrollHeight+2,Math.max(32,bottom-pad-mh-gap))
   const x=cl(r.left-u.left,left,right-w)
   const y0=r.top-u.top
   const {above,y,my}=contextPosition(y0,h,mh,pad,bottom,gap,menu.dataset.confirm?menu.classList.contains('as-above'):undefined)
   const mx=cl(mine?x+w-mw:x,left,right-mw)
   Object.assign(lift.style,{left:x+'px',top:y+'px',height:h+'px'})
   lift.classList.toggle('as-trimmed',copy.scrollHeight>h)
   menu.classList.toggle('as-above',above)
   Object.assign(menu.style,{left:mx+'px',top:my+'px',transformOrigin:(mine?'85%':'15%')+' '+(above?'100%':'0%')})
   if(first&&lift.animate&&!lowMotion()){
    const spring='cubic-bezier(.18,.78,.26,1)'
    lift.animate([{transform:'translateY('+(y0-y)+'px) scale(1)',easing:spring},{transform:'scale(1.028)',offset:.55,easing:spring},{transform:'none'}],{duration:300})
    menu.animate([{opacity:0,transform:'translateY('+(above?10:-10)+'px) scale(.76,.64)',easing:spring},
      {opacity:1,transform:'scale(1.016,1.025)',offset:.65,easing:spring},{opacity:1,transform:'none'}],
      {duration:290,delay:24,fill:'backwards'})
    const choices=Array.from(menu.querySelectorAll('.as-choice'))
    if(above)choices.reverse()
    choices.forEach((item,i)=>item.animate([{opacity:0,transform:'translateY('+(above?4:-4)+'px)'},{opacity:1,transform:'none'}],
       {duration:155,delay:58+i*15,easing:spring,fill:'backwards'}))
   }
 }
 stack.inert=true
 place(true)
 if(!modal)return
 bubbleEl.classList.add('as-picked')
 if(window.ResizeObserver){
   popObserver=new ResizeObserver(()=>{cancelAnimationFrame(contextFrame);contextFrame=requestAnimationFrame(()=>place())})
   for(const node of [ui,log(),menu,copy])popObserver.observe(node)
 }
 menu.reflow=place
 bindMessageMenu(menu,row)
 if(!illustrate){
   menu.querySelector('button').focus({preventScroll:true})
   haptic('light')
 }
}
function editComposer(e){
 const label=l('Редактирование','Editing message')
 return `<div class="as-compose as-editbox">
 <div class="as-editbar">${icon('edit',19)}<div class="as-grow"><b>${label}</b><small>${esc(e.original||l('Без подписи','No caption'))}</small></div>${ib('cancelEdit','x',l('Отменить редактирование','Cancel editing'),'as-flat',19)}</div>
 ${e.issue?'<div class="as-warning" role="alert">'+esc(e.issue)+'</div>':''}
 <div class="as-compose-line"><div class="as-field"><textarea rows="1" maxlength="${op()?3000:1000}" aria-label="${label}" placeholder="${e.photo?l('Подпись к фото','Photo caption'):l('Сообщение','Message')}" enterkeyhint="enter">${esc(e.text)}</textarea><small class="as-counter"></small></div>
 ${ib('saveEdit','yes',l('Сохранить','Save'),'as-send',22,'disabled')}</div></div>`
}
function beginEdit(id){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 const d=draft(),t=current(),m=visible(t).find(x=>x.id===id)
 if(d.edit||!canEditMessage(t,m,role,me))return close()
 const original=tx(m.body),el=field()
 d.edit={id,text:original,original,photo:!!m.images.length,lang:op()?'ru':lang,version:m.version??0,start:el?.selectionStart,end:el?.selectionEnd}
 panel='';close(false,true)
 if($('.as-compose'))refresh({focus:true})
 else{paint();field()?.focus({preventScroll:true})}
 findRow(id)?.classList.add('as-editing')
 $('.as-chat')?.classList.add('as-in-edit')
 haptic('light')
}
function endEdit(saved=false){
 const d=draft(),edit=d.edit
 if(!edit)return
 const glide=saved&&book.editGlide?.before(edit.id)
 d.edit=null
 const row=findRow(edit.id)
 row?.classList.remove('as-editing')
 $('.as-chat')?.classList.remove('as-in-edit')
 if(saved){
   const t=current()
   const msgEl=t.messages.find(m=>m.id===edit.id)
   if(row&&msgEl)row.outerHTML=bubble(t,msgEl)
   for(const m of visible(t))if(m.quote===edit.id){
     const q=findRow(m.id)?.querySelector('.as-quote')
     if(q)q.outerHTML=quote(t,m.quote)
   }
   refreshQueue()
 }
 if(op()&&(current().phase==='done'||current().agent!==me))paint()
 else{
  refresh()
  field()?.setSelectionRange(edit.start??d.body.length,edit.end??d.body.length)
 }
 if(saved){
  book.editGlide?.after(glide)
  if(d.quote===edit.id)toast(l('Цитируемое сообщение изменено','Quoted message edited'))
 }
}

// Bring the reply accent from the selected message down to its destination, without duplicating text.
function flyReply(from){
 ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove())
 const bar=$('.as-answer'),quote=bar?.querySelector('.as-quote')
 if(!from?.width||!quote?.animate||lowMotion()||document.hidden)return
 const dest=quote.getBoundingClientRect(),base=ui.getBoundingClientRect()
 if(!dest.width||!base.width)return
 const x=from.left+(from.right>base.left+base.width*.8?from.width-18:12),y=from.bottom-11
 const dx=dest.left+2-x,dy=dest.top+dest.height/2-y
 const dot=document.createElement('span')
 dot.setAttribute('aria-hidden','true')
 dot.className='as-quote-flight'
 Object.assign(dot.style,{left:(x-base.left)+'px',top:(y-base.top)+'px'})
 ui.append(dot)
 const flight=dot.animate([
   {transform:'translate(-50%,-50%) scale(.55)',opacity:0},
   {transform:'translate(-50%,-50%)',opacity:1,offset:.09},
   {transform:'translate('+(dx*.57-14)+'px,'+(dy*.44-9)+'px) rotate(25deg) scale(.8,1.9)',offset:.51,opacity:1},
   {transform:'translate('+dx+'px,'+dy+'px) scale(.38,5)',opacity:.9,offset:.88},
   {transform:'translate('+dx+'px,'+dy+'px) scale(.38,5)',opacity:0}
 ],{duration:345,easing:'cubic-bezier(.4,0,.26,1)'})
 flight.onfinish=flight.oncancel=()=>dot.remove()
 bar.animate([{opacity:0,transform:'translateY(9px)'},{opacity:1,transform:'none'}],
   {duration:204,delay:115,fill:'backwards',easing:'cubic-bezier(.21,.79,.24,1)'})
}

;
// Fragment only the lifted bubble. Never snapshot the chat, serialize the DOM or read image pixels.
book.dust=(()=>{
 let active=null
 function stop(){active?.()}
 const rnd=Math.random
 function prepare(layer,lift){
   const box=lift.getBoundingClientRect(),frame=layer.getBoundingClientRect()
   const w=lift.offsetWidth,h=lift.offsetHeight
   if(!w||!h||!box.width||!box.height||w*h>480000)return
   const sx=w/box.width,sy=h/box.height
   const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{alpha:true})
   if(!ctx)return
   const pad=105,dx=w+pad+32,dy=h+pad+36
   const dpr=Math.min(2,window.devicePixelRatio||1,Math.sqrt(980000/(dx*dy)))
   canvas.width=Math.ceil(dx*dpr);canvas.height=Math.ceil(dy*dpr)
   canvas.className='as-dust'
   Object.assign(canvas.style,{width:dx+'px',height:dy+'px',left:((box.left-frame.left)*sx-pad)+'px',top:((box.top-frame.top)*sy-pad)+'px'})
   ctx.scale(dpr,dpr)
   ctx.translate(pad,pad)
   const local=r=>({x:(r.left-box.left)*sx,y:(r.top-box.top)*sy,w:r.width*sx,h:r.height*sy})
   const images=Array.from(lift.querySelectorAll('img')).filter(el=>el.complete&&el.naturalWidth).map(el=>{
     const area=local(el.getBoundingClientRect())
     const ratio=Math.min(el.naturalWidth/area.w,el.naturalHeight/area.h)
     return {...area,el,ratio}
   })
   // Approximate the ink by its line boxes. Bright grains stay near actual type and wave bars.
   const ink=[]
   for(const node of lift.querySelectorAll('.as-body>span,.as-quote span,.as-wave i,.as-trans[aria-hidden="false"] span,.as-vbottom,.as-vbadge')){
     if(node.matches('.as-trans span')&&node.closest('[aria-hidden="true"]'))continue
     for(const r of node.getClientRects()){
       if(r.top<box.bottom&&r.width)ink.push(local(r))
       if(ink.length>=96)break
     }
   }
   const within=(x,y,r)=>x>=r.x&&y>=r.y&&x<r.x+r.w&&y<r.y+r.h
   const colors=['#615041','#907458','#735d48','#4e4038','#ad875a','#e5c389','#ffe8ba','#fffaed']
   const bands=Math.max(16,Math.min(72,Math.round(h/3.3)))
   const ys=Array.from({length:bands+1},(_,i)=>i*h/bands)
   const jag=ys.map((y,i)=>Math.sin(i*1.7)*2.4+8*(rnd()-.5)+6*Math.sin(y*.075)+(y/h-.55)*17)
   const count=Math.floor(Math.max(590,Math.min(2450,w*h/7.2)))
   const points=[]
   for(let i=0;i<count;i++){
     const x=rnd()*w,y=rnd()*h,r=x>w/2&&y>h/2?6:18
     if(Math.hypot(Math.max(0,r-Math.min(x,w-x)),Math.max(0,r-Math.min(y,h-y)))>r)continue
     const image=images.find(a=>within(x,y,a))
     const bright=rnd()<(ink.some(a=>within(x,y,a)) ? .38 : .055)
     const grain={
       x,y,sz:.75+rnd()**2*2.55,alpha:.66+rnd()*.34,
       birth:Math.max(0,(w+22+jag[Math.round(y*bands/h)]-x)/(w+44)*373+rnd()*26-12),
       life:285+rnd()*195,
       u:14-rnd()*91,v:12-rnd()*99,
       bow:Math.sin(y*.043)*18+rnd()*18-8,
       color:colors[bright?5+Math.floor(rnd()*3):Math.floor(rnd()*5)]
     }
     if(image){
       grain.el=image.el
       grain.ix=grain.el.naturalWidth/2+(x-image.x-image.w/2)*image.ratio
       grain.iy=grain.el.naturalHeight/2+(y-image.y-image.h/2)*image.ratio
       grain.crop=Math.max(1,image.ratio*grain.sz)
     }
     points.push(grain)
   }
   layer.append(canvas)
   // Fade a narrow band behind the irregular edge. Keep the trim on the outer layer.
   const bubble=lift.querySelector('.as-bubble')
   if(bubble){
     const mask='linear-gradient(to right,#000 calc(50% - 22px),transparent calc(50% + 12px))'
     Object.assign(bubble.style,{maskImage:mask,maskSize:'200% 100%',maskRepeat:'no-repeat',maskPosition:'20px 0'})
   }
   return elapsed=>{
     ctx.clearRect(-pad,-pad,dx,dy)
     const edge=w+22-(w+44)*elapsed/373
     if(elapsed<375){
       if(bubble)bubble.style.maskPosition=(edge-w)+'px 0'
       let polygon='polygon(0 0'
       for(let i=0;i<=bands;i++){
         const x=Math.max(0,Math.min(w+1,edge+jag[i]+Math.sin(i*13+elapsed*.095)*2.3))
         polygon+=','+x.toFixed(1)+'px '+ys[i].toFixed(1)+'px'
       }
       lift.style.clipPath=polygon+',0 100%)'
     }else lift.style.visibility='hidden'
     for(const p of points){
       const t=(elapsed-p.birth)/p.life
       if(t<0||t>=1)continue
       const curve=t*(1-t)
       const x=p.x+p.u*t+p.bow*curve*2.8,y=p.y+p.v*t-55*curve
       const size=p.sz*(1-t*t)
       ctx.globalAlpha=p.alpha*(1-t)*(1+t*.4)
       if(p.el){
         ctx.drawImage(p.el,p.ix,p.iy,p.crop,p.crop,x,y,size,size)
       }else{
         ctx.fillStyle=p.color
         ctx.fillRect(x,y,size,size)
       }
     }
   }
 }
 function run(layer,old,f){
   stop()
   let raf=0,timer
   const anim=[],events=new AbortController()
   const cleanup=active=()=>{
     if(active!==cleanup)return
     active=null
     cancelAnimationFrame(raf)
     clearTimeout(timer)
     events.abort()
     for(const a of anim)a.cancel()
     layer.remove()
   }
   if(lowMotion()||document.hidden)return cleanup()
   const lift=layer.querySelector('.as-lift'),menu=layer.querySelector('.as-popmenu')
   const slide='cubic-bezier(.21,.81,.26,1)'
   const options={signal:events.signal,passive:true}
   window.addEventListener('resize',cleanup,options)
   document.addEventListener('visibilitychange',cleanup,options)
   window.addEventListener('pagehide',cleanup,options)
   f.addEventListener('wheel',cleanup,options)
   f.addEventListener('pointerdown',cleanup,options)
   window.matchMedia?.('(prefers-reduced-motion: reduce)')?.addEventListener?.('change',cleanup,options)
   for(const el of [lift,menu])el.getAnimations().forEach(a=>a.cancel())
   const draw=prepare(layer,lift)
   menu.animate([{opacity:1,transform:'none'},{opacity:0,transform:'scale(.9) translateY(4px)'}],{duration:135,easing:slide,fill:'forwards'})
   const shifts=[]
   for(const [el,prev] of old){
     if(!el.isConnected)continue
     const move=prev-el.getBoundingClientRect().top
     if(Math.abs(move)>.5)shifts.push([el,move])
   }
   for(const [el,move] of shifts){
     anim.push(el.animate([{transform:'translateY('+move+'px)'},{transform:'none'}],{duration:354,delay:254,fill:'backwards',easing:slide}))
   }
   if(!draw){
     lift.animate([{opacity:1},{opacity:0}],{duration:240,fill:'forwards'})
     timer=setTimeout(cleanup,550);return
   }
   const start=performance.now()+34
   const tick=now=>{
     if(!layer.isConnected||now-start>875||document.hidden)return cleanup()
     if(now>=start)try{draw(now-start)}catch{return cleanup()}
     if(active===cleanup)raf=requestAnimationFrame(tick)
   }
   raf=requestAnimationFrame(tick)
   timer=setTimeout(cleanup,1060)
 }
 return {run,stop}
})()

;
// Only the prototype shares data with the staff view. Live customer feeds are filtered on the server.
function canHideSent(t,m){
 return role==='client'&&page==='chat'&&t===current()&&clientThread(t.id)&&!broken&&
   !!m&&m.from==='client'&&m.delivery==='ok'&&m.client_hidden_at==null&&m.can_hide===true&&
   t.messages.includes(m)&&!draft(t).edit&&!book.voice?.capture
}
function keepStaffCopy(t,m,at){
 if(!canHideSent(t,m)||!Number.isSafeInteger(at)||at<m.at)return false
 m.client_hidden_at=at
 const d=draft(t)
 if(d.quote===m.id)d.quote=0
 if(m.images.length){
   d.recent=d.recent.filter(src=>!m.images.includes(src))
   d.images=d.images.filter(src=>!m.images.includes(src))
   book.imgs=[]
 }
 if(m.voice){
   if(book.voice?.player?.v===m.voice)book.voice.pause(true)
   book.voice?.folds.delete('client:'+m.id)
 }
 return true
}
function hiddenForCustomer(m){
 if(!staff()||m.from!=='client'||m.client_hidden_at==null)return ''
 return '<div class="as-kept">'+icon('hiddenEye',15)+'<span>Клиент удалил у себя</span><time title="'+esc(day(m.client_hidden_at))+'">'+time(m.client_hidden_at)+'</time></div>'
}
function confirmHide(t,m){
 const menu=over.querySelector('.as-popmenu')
 if(!menu||menu.dataset.confirm||modal!=='context'||!canHideSent(t,m)||focusId!==m.id)return
 const lift=over.querySelector('.as-lift'),old=[menu,lift].map(el=>el.getBoundingClientRect())
 menuTracking?.abort();menuTracking=null
 menu.dataset.confirm=String(m.id)
 menu.classList.remove('as-tracking')
 menu.innerHTML='<div class="as-hide-ask" role="group" aria-labelledby="as-hide-title">'+
  '<h3 id="as-hide-title">'+l('Точно удалить?','Delete this message?')+'</h3>'+
  '<p id="as-hide-detail" hidden></p>'+
  '<div>'+button('close',l('Отмена','Cancel'),'as-hide-no')+button('hideNow:'+m.id,l('Удалить','Delete'),'as-hide-yes')+'</div></div>'
 menu.scrollTop=0
 menu.reflow?.()
 menu.querySelector('button').focus({preventScroll:true})
 haptic('select')
 if(lowMotion()||!menu.animate)return
 const opts={duration:245,easing:'cubic-bezier(.19,.82,.19,1)'}
 for(const [i,el] of [menu,lift].entries()){
   el.getAnimations?.().forEach(a=>a.cancel())
   const r=el.getBoundingClientRect(),a=old[i]
   el.animate([{transform:'translate('+(a.right-r.right)+'px,'+(a.top-r.top)+'px)'},{transform:'none'}],opts)
 }
 menu.querySelector('.as-hide-ask').animate([{opacity:0,transform:'scale(.94)'},{opacity:1,transform:'none'}],opts)
}
function removeFromChat(t,m){
 const menu=over.querySelector('.as-popmenu')
 if(!menu||modal!=='context'||!canHideSent(t,m)||m.id!==focusId||menu.dataset.confirm!==String(m.id))return
 if(offline){
   haptic('error')
   const message=l('Нет сети. Сообщение осталось в чате.','Offline. The message is still in your chat.')
   const detail=menu.querySelector?.('#as-hide-detail')
   if(detail){
     detail.setAttribute('role','alert')
     detail.hidden=false
     detail.textContent=message
     menu.reflow?.()
     const yes=menu.querySelector?.('.as-hide-yes')
     if(yes)yes.disabled=true
     menu.querySelector?.('.as-hide-no')?.focus({preventScroll:true})
     return
   }
   return toast(message)
 }
 const layer=over.querySelector('.as-curtain'),f=log(),row=findRow(m.id)
 if(!layer||!row||!f)return close(false)
 const rect=f.getBoundingClientRect(),follow=atEnd(f),old=new Map()
 for(const node of f.children){
   const r=node.getBoundingClientRect()
   if(r.bottom>=rect.top-24&&r.top<=rect.bottom+24&&node!==row)old.set(node,r.top)
 }
 const kept=Array.from(old).find(([el])=>el.matches('.as-row')&&el.offsetHeight>1)
 const nextFocus=row.nextElementSibling?.querySelector('.as-body,.as-vstamp')||row.previousElementSibling?.querySelector('.as-body,.as-vstamp')
 const wasReply=draft(t).quote===m.id
 // Demo acknowledgement. In the app, invoke the projection and motion only on authenticated success.
 if(!keepStaffCopy(t,m,Date.now()))return
 const motion=!lowMotion()&&typeof layer.animate==='function'
 if(motion){
   layer.inert=true
   layer.setAttribute('aria-hidden','true')
   layer.classList.add('as-vanishing')
   ui.append(layer)
 }
 const restore=origin===field()
 close(false)
 row.remove()
 for(const q of f.querySelectorAll('.as-quote[data-act="jump:'+m.id+'"]'))q.remove()
 for(const tag of f.querySelectorAll('.as-date')){
   const next=tag.nextElementSibling
   if(!next||next.matches('.as-date:not(.as-gold),.as-rating'))tag.remove()
 }
 if(!f.querySelector('.as-row'))f.innerHTML=feed(t)
 if(panel==='attach'||wasReply||m.images.length)refresh()
 if(follow)latest()
 else if(kept&&kept[0].isConnected)f.scrollTop+=kept[0].getBoundingClientRect().top-kept[1]
 pinned=atEnd(f)
 $('.as-latest').hidden=pinned
 if(restore)field()?.focus({preventScroll:true})
 else if(document.activeElement===document.body){
   ;(nextFocus||$('.as-header .as-flat'))?.focus({preventScroll:true})
 }
 const note=$('.as-hidden-status')
 if(note)note.textContent=l('Удалено из вашего чата.','Removed from your chat.')
 haptic('light')
 if(!motion)return
 try{book.dust.run(layer,old,f)}catch{book.dust?.stop();layer.remove()}
}

;
// Text only. The actual row is committed immediately. All movement is optional.
book.sendFlow=(()=>{
 let finish
 const stop=()=>finish?.()
 const move=(x,y)=>'translate3d('+x+'px,'+y+'px,0)'
 const curve='cubic-bezier(.22,.78,.21,1)'
 function before(){
   stop()
   const f=log(),el=field()
   if(!el?.animate||!f||lowMotion()||document.hidden)return
   const frame=ui.getBoundingClientRect()
   if(!frame.width||!frame.height)return
   const sx=ui.clientWidth/frame.width,sy=ui.clientHeight/frame.height
   function read(node){
     const r=node.getBoundingClientRect()
     return {x:(r.left-frame.left)*sx,y:(r.top-frame.top)*sy,w:r.width*sx,h:r.height*sy}
   }
   const src=read(el),prev=[],edge=read(f),pin=atEnd(f)
   if(pin)for(let n=f.lastElementChild;n&&prev.length<20;n=n.previousElementSibling){
     const r=read(n)
     prev.push([n,r.y])
     if(r.y+r.h<edge.y-8)break
   }
   const css=getComputedStyle(el)
   return {f,read,src,prev,pin,padX:parseFloat(css.paddingLeft)||0,padY:parseFloat(css.paddingTop)||0,scroll:el.scrollTop}
 }
 function after(s,row){
   if(!s||!row||s.f!==log()||!row.isConnected||document.hidden||lowMotion())return
   const box=row.querySelector('.as-bubble'),body=box?.querySelector('.as-body'),ink=body?.firstElementChild
   if(!ink)return
   const {f,read,src,prev,pin}=s
   const end=read(box),to=read(body),style=getComputedStyle(body),edge=read(f)
   const padX=parseFloat(style.paddingLeft)||0,padY=parseFloat(style.paddingTop)||0
   to.x+=padX;to.y+=padY;to.w-=padX+(parseFloat(style.paddingRight)||0)
   const tracked=prev.filter(([n])=>n.isConnected).map(([n,y])=>[n,y-read(n).y])
   const events=new AbortController(),opts={signal:events.signal,passive:true}
   const tracks=[]
   let shell
   function done(){
     if(finish!==done)return
     finish=null
     events.abort()
     shell?.remove()
     for(const a of tracks){a.onfinish=a.oncancel=null;a.cancel()}
   }
   finish=done
   function animate(node,frames,duration=330,easing=curve){
     const a=node.animate(frames,{duration,easing,fill:'both'})
     tracks.push(a)
     return a
   }
   try{
     for(const type of ['pointerdown','wheel','keydown','beforeinput'])root.addEventListener(type,done,opts)
     window.addEventListener('resize',done,opts)
     window.addEventListener('pagehide',done,opts)
     document.addEventListener('visibilitychange',done,opts)
     window.matchMedia?.('(prefers-reduced-motion: reduce)').addEventListener?.('change',done,opts)
     const fly=pin&&src.w>0&&src.h>0&&end.w>0&&end.h>0&&end.y>=edge.y&&src.y-end.y<240&&end.h<180&&s.scroll<2
     // Never move a long message through the history or scale letters to fit a bubble.
     const landing=animate(row,fly?
        [{opacity:0},{opacity:0,offset:.7},{opacity:1,offset:.9},{opacity:1}]:
        [{transform:move(0,14),opacity:.16},{transform:'none',opacity:1}],fly?330:235,fly?'linear':curve)
     landing.onfinish=landing.oncancel=done
     for(const [n,dy] of tracked)if(Math.abs(dy)>.5&&Math.abs(dy)<185)
       animate(n,[{transform:move(0,dy)},{transform:'none'}],fly?315:235)
     if(!fly)return
     // One inert layer, outside the scrolling log. Read positions before any writes.
     shell=document.createElement('span')
     shell.className='as-dispatch'
     shell.setAttribute('aria-hidden','true')
     shell.inert=true
     Object.assign(shell.style,{left:end.x+'px',top:end.y+'px',width:end.w+'px',height:end.h+'px'})
     const skin=document.createElement('span'),text=document.createElement('span')
     skin.className='as-dispatch-skin'
     text.className='as-dispatch-ink'
     text.textContent=ink.textContent
     Object.assign(text.style,{left:to.x-end.x+'px',top:to.y-end.y+'px',width:to.w+'px'})
     shell.append(skin,text)
     ui.append(shell)
     const x=src.x+s.padX-to.x,y=src.y+s.padY-to.y
     // Keep the quote's space above the text, but start the shell at the input.
     const sx=src.w/end.w,sy=src.h/end.h
     animate(skin,[
       {transform:move(src.x-end.x,src.y-end.y)+' scale('+sx+','+sy+')',opacity:.32},
       {transform:'none',opacity:1}],270)
     const clip=(right,bottom)=>'inset(0px '+Math.max(0,right)+'px '+Math.max(0,bottom)+'px 0px)'
     animate(text,[
       {transform:move(x,y),clipPath:clip(to.w-src.w+s.padX*2,to.h-src.h+s.padY-padY)},
       {transform:'none',clipPath:clip(0,0)}],270)
     animate(shell,[{opacity:1},{opacity:1,offset:.86},{opacity:0}],330,'linear')
   }catch{done()}
 }
 return {before,after,stop}
})()

;
// Only animate the active dialog's image. The chat and the caption stay where they are.
book.photoFlight=(()=>{
 let flight=null,route=''
 const reduced=window.matchMedia?.('(prefers-reduced-motion: reduce)')
 const enabled=node=>node?.animate&&!lowMotion()&&!document.hidden
 function stop(){
   const f=flight
   flight=null
   if(!f)return
   for(const a of f.tracks){
     a.onfinish=a.oncancel=null
     a.cancel()
   }
   f.past?.remove()
   f.zoom.classList.remove('as-photo-slide','as-photo-air')
   if(f.tile){
     f.tile.style.visibility=f.visibility
     Object.assign(f.img.style,{left:'',top:'',width:'',height:''})
   }
 }
 function reset(){stop();route=''}
 function finish(f){
   if(f!==flight)return
   stop()
   if(f.view.isConnected&&modal==='view')f.done?.()
 }
 function settle(){
   if(flight?.done)return false
   stop()
   return true
 }
 function interrupt(){if(flight)finish(flight)}
 reduced?.addEventListener?.('change',interrupt)
 window.addEventListener('resize',interrupt)
 function play(f,tracks,duration){
   flight=f
   f.tracks=[]
   try{
     for(const [node,frames,easing] of tracks){
       f.tracks.push(node.animate(f.done?frames.reverse():frames,{
         duration,fill:'both',easing:easing||'cubic-bezier(.23,.78,.24,1)'
       }))
     }
     f.tracks[0].onfinish=f.tracks[0].oncancel=()=>finish(f)
   }catch{finish(f)}
 }
 // Re-resolve by message + index on exit, even when the same picture occurs elsewhere.
 function source(){
   const i=viewer.i,src=viewer.images[i]
   if(!route||!src)return
   let tile
   if(route==='preview:'&&panel==='attach'){
     tile=stack.querySelectorAll('.as-check-photos img')[i]
     if(!tile?.getBoundingClientRect().width){
       const n=book.imgs?.indexOf(src)
       if(n>=0)tile=stack.querySelector('.as-thumbs [data-act="select:'+n+'"] img')
     }
   }else{
     const scope=route==='preview:'?'.as-strip':'.as-images'
     tile=stack.querySelector(scope+' [data-act="'+route+i+'"] img')
   }
   if(tile?.getAttribute('src')===src)return tile
 }
 const rect=(x,y,w,h)=>({x,y,w,h,r:x+w,b:y+h})
 const intersect=(a,b)=>{
   const x=Math.max(a.x,b.x),y=Math.max(a.y,b.y)
   return rect(x,y,Math.min(a.r,b.r)-x,Math.min(a.b,b.b)-y)
 }
 const corners=['TopLeft','TopRight','BottomRight','BottomLeft']
 function geometry(view,zoom,img,tile){
   if(!tile?.naturalWidth||!tile.naturalHeight||tile.getAttribute('src')!==img.getAttribute('src'))return
   const v=view.getBoundingClientRect()
   if(!v.width||!v.height)return
   const sx=view.clientWidth/v.width,sy=view.clientHeight/v.height
   function read(el){
     const a=el.getBoundingClientRect()
     return rect((a.left-v.left)*sx,(a.top-v.top)*sy,a.width*sx,a.height*sy)
   }
   const css=getComputedStyle(tile),border=parseFloat(css.borderTopWidth)||0,box=read(tile)
   const frame=rect(box.x+border,box.y+border,box.w-2*border,box.h-2*border)
   const radii=corners.map(k=>Math.max(0,(parseFloat(css['border'+k+'Radius'])||0)-border))
   let clip=frame
   // The next image in the three-photo stack overlaps the right edge of this one.
   if(tile.nextElementSibling?.tagName==='IMG'){
     const edge=read(tile.nextElementSibling).x
     if(edge>frame.x&&edge<frame.r)clip=rect(frame.x,frame.y,edge-frame.x,frame.h)
   }
   // The gallery, a scroll viewport or the composer can each mask part of the cell.
   for(let p=tile.parentElement;p&&p!==stack;p=p.parentElement){
     const style=getComputedStyle(p)
     if(style.overflowX==='visible'&&style.overflowY==='visible')continue
     const edge=read(p)
     clip=intersect(clip,edge)
     if(clip.w<2||clip.h<2)return
     corners.forEach((k,j)=>{
       const x=j===0||j===3?'x':'r',y=j<2?'y':'b'
       if(Math.abs(clip[x]-frame[x])>1||Math.abs(clip[y]-frame[y])>1)radii[j]=0
       if(Math.abs(clip[x]-edge[x])<1&&Math.abs(clip[y]-edge[y])<1)
         radii[j]=Math.max(radii[j],parseFloat(style['border'+k+'Radius'])||0)
     })
   }
   // Use the real object-fit pixels, including the 55% crop in a single-photo bubble.
   const nw=tile.naturalWidth,nh=tile.naturalHeight
   function place(bounds,fit,x=.5,y=.5){
     const scale=fit(bounds.w/nw,bounds.h/nh),w=nw*scale,h=nh*scale
     return rect(bounds.x+(bounds.w-w)*x,bounds.y+(bounds.h-h)*y,w,h)
   }
   const pos=css.objectPosition.split(' ').map(v=>parseFloat(v)/100)
   const cover=place(frame,Math.max,...pos),full=place(read(img),Math.min)
   const visible=intersect(full,read(zoom))
   if(visible.w<1||visible.h<1||clip.w<2||clip.h<2)return
   function key(box,mask,radius){
     const scale=box.w/full.w
     const px=values=>values.map(n=>Math.max(0,n)/scale+'px').join(' ')
     return {
       transform:'translate3d('+(box.x-full.x)+'px,'+(box.y-full.y)+'px,0) scale('+scale+')',
       clipPath:'inset('+px([mask.y-box.y,box.r-mask.r,box.b-mask.b,mask.x-box.x])+' round '+px(radius)+')'
     }
   }
   return {full,frames:[key(cover,clip,radii),key(full,visible,[0,0,0,0])]}
 }
 function fly(done){
   const view=over.querySelector('.as-view'),zoom=view?.querySelector('.as-zoom'),img=zoom?.querySelector('img')
   if(!img||!viewer)return done?.()
   const tile=source()
   if(!done)view.querySelector('b')?.setAttribute('aria-live','polite')
   if(!done&&tile)origin=tile.closest('button')||origin
   if(!enabled(img))return done?.()
   const f={view,zoom,img,done},g=geometry(view,zoom,img,tile)
   if(!g)return play(f,[[view,[{opacity:0},{opacity:1}]]],done?135:165)
   if(done)origin=tile.closest('button')||origin
   const {x,y,w,h}=g.full,bg=getComputedStyle(view).backgroundColor
   f.tile=tile
   f.visibility=tile.style.visibility
   tile.style.visibility='hidden'
   zoom.classList.add('as-photo-air')
   Object.assign(img.style,{left:x+'px',top:y+'px',width:w+'px',height:h+'px'})
   const tracks=[[img,g.frames],[view,[{backgroundColor:'transparent'},{backgroundColor:bg}]]]
   for(const bar of view.querySelectorAll(':scope > .as-line'))
     tracks.push([bar,[{opacity:0},{opacity:1}],done?'ease-out':'ease-in'])
   play(f,tracks,done?275:360)
 }
 function open(key){
   reset()
   route=/^(?:view:[0-9]+:|preview:)[0-9]+$/.test(key)?key.slice(0,key.lastIndexOf(':')+1):''
   fly()
 }
 function close(done){
   const f=flight
   if(f?.done)return
   if(f&&enabled(f.view)){
     // Keep both moving photos in place until the selected one lands (at most 65 ms).
     if(f.past){
       f.done=()=>fly(done)
       try{for(const a of f.tracks)a.playbackRate=4}catch{finish(f)}
       return
     }
     f.done=done
     if(!f.tracks[0].currentTime)return finish(f)
     try{for(const a of f.tracks)a.reverse()}catch{finish(f)}
     return
   }
   stop()
   fly(done)
 }
 function step(dir){
   if(modal!=='view'||!viewer||viewer.images.length<2||!settle())return
   const view=over.querySelector('.as-view'),zoom=view?.querySelector('.as-zoom'),past=zoom?.querySelector('img')
   if(!past)return
   const count=viewer.images.length,i=(viewer.i+count+dir)%count
   if(!viewer.images[i])return
   viewer.i=i
   view.querySelector('b').textContent=(i+1)+' / '+count
   zoom.classList.remove('as-big')
   zoom.scrollLeft=zoom.scrollTop=0
   const slide=enabled(past)&&zoom.clientWidth>0
   const img=slide?document.createElement('img'):past
   img.draggable=false
   img.alt=l('Фото','Photo')+' '+(i+1)
   img.src=viewer.images[i]
   if(!slide)return
   const distance=dir*(zoom.clientWidth+12)
   zoom.classList.add('as-photo-slide')
   past.classList.add('as-photo-past')
   past.setAttribute('aria-hidden','true')
   zoom.prepend(img)
   const shift=x=>({transform:'translate3d('+x+'px,0,0)'})
   play({view,zoom,past},[[img,[shift(distance),shift(0)]],[past,[shift(0),shift(-distance)]]],260)
 }
 return {open,step,close,settle,reset}
})()

;
// Run around the committed row + composer update. Retain geometry only.
book.editGlide=(()=>{
 let finish
 const stop=()=>finish?.()
 const dock=()=>$('.as-chat > .as-compose, .as-chat > .as-footer')
 const same=s=>s&&s.tid===tid&&s.role===role&&page==='chat'
 // Layout and scrollTop are in CSS pixels even inside a scaled preview.
 const size=el=>{
   if(!el)return
   const css=getComputedStyle(el)
   return {width:parseFloat(css.width),height:parseFloat(css.height)}
 }
 function before(id){
   stop()
   const f=log(),el=findRow(id)?.querySelector('.as-bubble'),r=size(el)
   if(!f||!r?.width)return
   const box=f.getBoundingClientRect()
   const y=(el.getBoundingClientRect().top-box.top)*(size(f).height/box.height||1)
   return {id,tid,role,...r,y,dock:size(dock())?.height,scroll:f.scrollTop,follow:atEnd(f)}
 }
 function after(s){
   if(!same(s))return
   const f=log(),el=findRow(s.id)?.querySelector('.as-bubble'),bar=dock()
   if(!f||!el)return
   const r=size(el),h=size(bar)?.height,wrap=size(el.querySelector('.as-body'))?.width
   const dh=r.height-s.height
   // An edit above the viewport must leave the first visible line in place.
   // If a clipped message shrinks, keep at least its last line in view.
   const bottom=s.y+s.height
   const delta=bottom<=0?dh:s.y<0?Math.min(0,s.y+r.height-Math.min(bottom,38)):0
   const room=f.scrollHeight-f.clientHeight-s.scroll
   const shift=room-delta<48?room:delta
   function anchor(p){
     if(s.follow)latest()
     else{
       f.scrollTop=s.scroll+p*shift
       // The composer's ResizeObserver must not snap the last few pixels.
       pinned=p===1&&atEnd(f)
       const b=$('.as-latest')
       if(b)b.hidden=pinned
     }
   }
   if(!wrap||!r.width||!s.dock||!h||document.hidden||lowMotion())return anchor(1)
   const events=new AbortController(),opts={signal:events.signal,passive:true}
   const live=()=>same(s)&&f===log()&&el.isConnected&&bar.isConnected
   let frame
   function done(){
     if(finish!==done)return
     finish=null
     events.abort()
     cancelAnimationFrame(frame)
     el.classList.remove('as-edit-glide')
     bar.classList.remove('as-glide-dock')
     for(const key of ['--edit-wrap','--edit-w','--edit-h'])el.style.removeProperty(key)
     bar.style.removeProperty('--edit-h')
     if(live())anchor(1)
   }
   finish=done
   try{
     for(const type of ['pointerdown','wheel','keydown','beforeinput'])root.addEventListener(type,done,opts)
     document.addEventListener('visibilitychange',done,opts)
     window.addEventListener('resize',done,opts)
     window.matchMedia?.('(prefers-reduced-motion: reduce)').addEventListener?.('change',done,opts)
     el.style.setProperty('--edit-wrap',wrap+'px')
     el.classList.add('as-edit-glide')
     bar.classList.add('as-glide-dock')
     const start=performance.now()
     function tick(now){
       if(finish!==done)return
       const t=Math.max(0,(now-start)/340)
       if(t>=1||!live())return done()
       const p=1-(1-t)**3
       el.style.setProperty('--edit-w',s.width+(r.width-s.width)*p+'px')
       el.style.setProperty('--edit-h',s.height+dh*p+'px')
       bar.style.setProperty('--edit-h',s.dock+(h-s.dock)*p+'px')
       anchor(p)
       frame=requestAnimationFrame(tick)
     }
     tick(start)
   }catch{done()}
 }
 return {before,after,stop}
})()

;
// Staff-only view model for the existing support/thread and customer endpoints.
// Keep authenticated request functions and the active conversation scoped to a single viewer.
const ambarProfileData=(()=>{
 const has=(obj,key)=>obj!=null&&Object.prototype.hasOwnProperty.call(obj,key)
 const str=v=>typeof v==='string'&&v.trim()&&!/^(?:—|-|none|null|undefined)$/i.test(v.trim())?v.trim():null
 const id=v=>Number.isSafeInteger(v)&&v>0?String(v):typeof v==='string'&&/^[1-9]\d*$/.test(v)?v:null
 const flag=v=>typeof v==='boolean'?v:null
 const amount=v=>{
   const n=typeof v==='string'&&/^\d+(?:\.\d+)?$/.test(v.trim())?Number(v):v
   return Number.isFinite(n)&&n>=0&&n<=Number.MAX_SAFE_INTEGER?n:null
 }
 function username(value){
   const u=str(str(value)?.replace(/^@/,''))
   return u&&/^[a-z][a-z0-9_]{0,31}$/i.test(u)?u:null
 }
 function verifiedPhone(value){
   const s=Number.isSafeInteger(value)?String(value):str(value)
   return s&&/^\+?[\d ()-]+$/.test(s)&&/^[1-9]\d{6,14}$/.test(s.replace(/\D/g,''))?s:null
 }
 function read(thread,customer=null){
   const c=thread?.client,uid=id(c?.id)
   if(!uid)return null
   const d=customer??{},owner=has(d,'telegram_id')
   if(customer!=null){
     if(!owner&&!has(d,'customer_id'))return null
     for(const key of ['customer_id','telegram_id'])if(has(d,key)&&id(d[key])!==uid)return null
   }
   const count=amount(d.orders_done)
   const orders=owner?d.recent_orders:d.last
   // In an operator thread client.phone is populated from phone_verified. In an
   // owner customer response phone, phone_edited and phone_extra are different fields.
   const phone=has(d,'phone_verified')?d.phone_verified:owner?null:c.phone_verified??c.phone
   const ban=flag(c.banned),other=flag(owner?d.is_banned:d.banned)
   return {
     id:uid,name:str(d.full_name)||str(d.name)||str(c.name),
     username:username(has(d,'username')?d.username:c.username),phone:verifiedPhone(phone),
     verified:flag(d.verified)??flag(c.verified),banned:ban===true||other===true?true:other??ban,
     verify_wait:flag(c.verify_wait),verify_declined:flag(c.verify_declined),
     since:str(d.first_seen),delivered:Number.isSafeInteger(count)?count:null,spent:amount(d.total_spent),
     hasOrderHistory:Array.isArray(orders),
     last:(Array.isArray(orders)?orders:[])
       .filter(o=>str(o?.order_id)&&!o.test&&(!has(o,'customer_id')||id(o.customer_id)===uid))
       .map(o=>({id:str(o.order_id),status:str(o.status),total:amount(o.total),at:str(o.timestamp)}))
   }
 }
 function createLoader(){
   let generation=0
   function cancel(){generation++}
   async function load(thread,{role,request,isCurrent=()=>true}={}){
     const run=++generation,uid=id(thread?.client?.id),key=thread?.key
     if(!uid||!['op','star'].includes(role)||typeof request!=='function')return null
     const active=()=>generation===run&&thread.key===key&&id(thread.client?.id)===uid&&isCurrent()
     if(!active())return null
     const owner=role==='star'
     try{
       const customer=await request((owner?'/api/owner/customers/':'/api/operator/customer/')+uid)
       if(!active()||!customer||customer.error||id(customer[owner?'telegram_id':'customer_id'])!==uid)return null
       return read(thread,customer)
     }catch(error){if(active())throw error;return null}
   }
   return {load,cancel}
 }
 return {read,createLoader,...createLoader()}
})()

;
// Staff integration. Supply a checked model and the current staff session on every action.
const ambarContacts=(()=>{
 function number(value){
   const raw=String(value??'').trim()
   if(!/^\+?[\d ()-]+$/.test(raw))return ''
   const digits=raw.replace(/\D/g,'')
   return /^[1-9]\d{6,14}$/.test(digits)?'+'+digits:''
 }
 function label(raw){
   const n=number(raw)
   if(/^\+971\d{9}$/.test(n))return n.slice(0,4)+' '+n.slice(4,6)+' '+n.slice(6,9)+' '+n.slice(9,11)+' '+n.slice(11)
   return n
 }
 function route(person){
   const user=String(person?.username||'').replace(/^@/,'')
   const handle=/^[a-z][a-z0-9_]{0,31}$/i.test(user)&&!['share','login','proxy','socks','joinchat','contact','invoice','addstickers','addlist','boost','iv','c','s'].includes(user.toLowerCase())?user:''
   const path=handle||number(person?.phone)
   return path?{href:'https://t.me/'+path,handle}:null
 }
 function open(person,{app=globalThis.Telegram?.WebApp,active,openWeb,preview=false}={}){
   if(!active?.())return 'stale'
   const link=route(person)
   if(!link)return 'missing'
   if(preview)return 'preview'
   try{
     if(typeof app?.openTelegramLink==='function'&&(!app.isVersionAtLeast||app.isVersionAtLeast('6.1'))){
       app.openTelegramLink(link.href)
       return 'requested'
     }
   }catch{}
   try{
     if(openWeb&&active()&&openWeb(link.href)!==false)return 'requested'
   }catch{}
   return 'unavailable'
 }
 // Only report success when the system has acknowledged the write.
 async function copy(value,pane,button,active){
   if(!value||!active()||!pane?.isConnected||pane.copyPending)return
   pane.copyPending=true
   const live=()=>pane.isConnected&&button?.isConnected&&active()
   let ok=false
   try{
     if(typeof navigator.clipboard?.writeText==='function'){
       await navigator.clipboard.writeText(value)
       ok=true
     }
   }catch{}
   if(!ok&&live()){
     const focus=document.activeElement
     try{ok=writeCopySelection(value,pane)}catch{}
     if(live()&&focus?.isConnected&&pane.contains(focus))focus.focus({preventScroll:true})
   }
   pane.copyPending=false
   return live()?ok:undefined
 }
 return {number,label,route,open,copy}
})()

;
// Staff integration only. No demo imports, implicit requests or persistence.
// Create one session per visible chat pane. Methods operate only on its current account.
function createStaffProfile({role,current,authorized,request,ownerRows=()=>[],openThread}){
 if(!['op','star'].includes(role)||typeof authorized!=='function'||typeof current!=='function')return null
 const loader=ambarProfileData.createLoader()
 let scope=null,seq=0
 function drop(){scope=null;loader.cancel()}
 function belongs(row,uid,owner=false){
   const key=row?.key
   if(typeof key!=='string'||key.split('_',1)[0]!==uid)return false
   if(row.client||!owner)return String(row.client?.id)===uid
   return true
 }
 function active(s=scope){
   if(!s||s!==scope||!authorized(role))return false
   const t=current()
   return t?.key===s.key&&belongs(t,s.profile.id)
 }
 function rows(t){
   const items=role==='op'?t.others:ownerRows()
   const uid=String(t.client.id),map=new Map()
   for(const row of [t,...(Array.isArray(items)?items:[])]){
     if(!belongs(row,uid,role==='star')||map.has(row.key))continue
     const id=++seq
     const last=row.messages?.at(-1)
     const preview=row.last_text??(last?.text||last?.caption||'')
     map.set(row.key,{id,order:row.order_id||'',preview:String(preview).slice(0,160),
       updated:row.last_ts||last?.ts||null,current:row.key===t.key})
   }
   return map
 }
 function view(){
   if(!active())return null
   return {profile:scope.profile,preview:false,related:Array.from(scope.map.values()),phase:scope.phase}
 }
 function begin(){
   drop()
   if(!authorized(role))return null
   const t=current()
   // The STAR brief has no authenticated phone field.
   const client=role==='star'?{...t?.client,phone:null,phone_verified:null}:t?.client
   const profile=ambarProfileData.read({client})
   if(!profile||!belongs(t,profile.id))return null
   scope={profile,map:rows(t),key:t.key,phase:'brief'}
   return view()
 }
 async function details(){
   if(!active()||scope.phase==='loading')return null
   const s=scope
   s.phase='loading'
   try{
     const p=await loader.load(current(),{role,request,isCurrent:()=>active(s)})
     if(!active(s))return null
     if(!p){drop();return null}
     s.profile=p
     s.phase='ready'
   }catch(error){
     if(!active(s))return null
     if([401,403,404].includes(Number(error?.status??error?.response?.status))){drop();return null}
     s.phase='offline'
   }
   return view()
 }
 function actionGuard(){
   const s=scope
   return ()=>active(s)
 }
 function select(id){
   const s=scope
   if(!active(s)||typeof openThread!=='function')return false
   const hit=Array.from(s.map).find(([,r])=>r.id===id)
   if(!hit)return false
   const [key]=hit
   if(!rows(current()).has(key))return false
   const same=key===s.key
   drop()
   if(!same)openThread(key)
   return true
 }
 return {begin,details,view,select,actionGuard,drop}
}

;
// Staff only. UI and transition state are transient, scoped to the open conversation.
book.people=(()=>{
 const allowed=()=>role==='op'||role==='star'
 let scope=null,tracks=[],leaving=false,tab='orders',feedback
 const valid=()=>allowed()&&page==='chat'&&scope?.thread===current()&&scope?.role===role&&scope.modal===modal&&(!scope.guard||scope.guard())
 const plane=`<svg viewBox="0 0 24 24" width="21" height="21" fill="currentColor" aria-hidden="true"><path d="M20.9 4.3c.4-2-1.4-1.6-2.4-1.2L3 9.2c-2.4.9-2.5 1.7-.6 2.3l4 1.2c.7.2 1.3.2 1.9-.2l9.1-5.8c.6-.4.9-.1.5.4l-7.2 6.5c-.8.8-.4 1.3.2 1.8l5.7 4c1.4.9 1.9.4 2.2-1.1z"/></svg>`
 const arrow=`<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 19 19 5M6 5h13v13"/></svg>`
 const cash=n=>n==null?'—':n.toLocaleString('ru-RU',{maximumFractionDigits:2})+' <small>AED</small>'
 function date(value,short=false){
   const d=value?new Date(value):null
   if(!d||!Number.isFinite(d.getTime()))return ''
   return d.toLocaleDateString('ru-RU',{day:'numeric',month:short?'short':'long',year:short?undefined:'numeric',timeZone:'Asia/Dubai'}).replace(/ г\.$/,'')
 }
 function avatar(name,big=false){
   if(star()&&book.starInbox)return `<span class="as-id-avatar${big?' as-id-large':''}" data-tone="${book.starInbox.tone(name)}" aria-hidden="true">${esc(book.starInbox.initials(name))}</span>`
   return `<span class="as-id-avatar${big?' as-id-large':''}" aria-hidden="true">${esc(Array.from(name||'?')[0].toUpperCase())}</span>`
 }
 function header(t){
   if(!allowed())return ''
   const name=esc(t.name)
   const nick=star()&&(t.client?.username||book.starInbox?.username(t.id))
   const subtitle=star()?(nick?'@'+nick.replace(/^@/,''):'Только просмотр'):chatSubtitle(t)
   const flags=t.client
   const status=asAvatarStatus.label(flags)
   const identity=button('person',asAvatarStatus.wrap(avatar(t.name),flags)+`<span class="as-grow"><strong><span>${name}</span>${icon('right',14)}</strong><small>${esc(subtitle)}</small></span>`,'as-id-trigger','aria-label="Профиль клиента · '+name+(status?' · '+status:'')+'" aria-haspopup="dialog"')
   return `<header class="as-line as-header">${back()}${identity}${star()?'<span class="as-star-tag">STAR</span>':''}${ib('manage','menu','Действия','as-soft',20,'aria-haspopup="dialog"')}</header>`
 }
 function contact(p,compact=false){
   const tg=ambarContacts.route(p),num=ambarContacts.label(p.phone)
   const title=compact?'Скопировать номер':num
   const line=compact?num:'Телефон'
   const phone=num?button('pCopy',`<span class="as-id-glyph">${icon('phone',18)}</span><span class="as-grow">${compact?'<b>'+title+'</b>':''}<small data-copy-label>${line}</small>${compact?'':'<b>'+title+'</b>'}</span><span class="as-copied">${icon('msgCopy',19)}${icon('yes',21)}</span>`,'as-id-row as-id-phone','aria-label="Скопировать номер '+num+'"'):''
   const unavailable=compact?'':`<div class="as-id-row as-id-muted"><span class="as-id-glyph">${icon('phone',18)}</span><span class="as-grow"><small>Телефон</small>Нет подтверждённого номера</span></div>`
   const telegram=tg?button('pTelegram',`<span class="as-id-glyph as-id-plane">${plane}</span><span class="as-grow"><b>Открыть Telegram</b><small>${tg.handle?'@'+esc(tg.handle):'По номеру телефона'}</small></span>${arrow}`,'as-id-row','aria-label="Открыть Telegram"'):`<div class="as-id-row as-id-muted"><span class="as-id-glyph">${plane}</span><span class="as-grow">Telegram недоступен<small>Нет ника или номера</small></span></div>`
   return compact?telegram+phone:(phone||unavailable)+telegram
 }
 function frame(t,mode){
   if(!allowed()||page!=='chat'||t!==current())return
   const source=book.staffProfile
   const view=source?(source.view()||source.begin()):null
   if(!view?.profile)return
   const {profile,preview,related,phase}=view
   scope={thread:t,role,modal:mode,p:profile,preview,related,source,phase,guard:source?.actionGuard()}
   return profile
 }
 function menu(t,body){
   const p=frame(t,'manage')
   if(!p)return ''
   const profile=button('person',asAvatarStatus.wrap(avatar(p.name),p)+`<span class="as-grow"><b>Профиль клиента</b><small>${esc(p.name)}</small></span>`+icon('right',17),'as-id-row')
   return `<div class="as-shade as-id-shade as-menu-shade">
    <section class="as-people-menu as-scroll" role="dialog" aria-modal="true" aria-label="Действия с клиентом">
      ${profile}${contact(p,true)}${body?'<div class="as-people-more">'+body+'</div>':''}
      <div role="status" class="as-contact-status"></div>
    </section></div>`
 }
 function statusLabel(p){
   return p.banned?'Доступ ограничен':p.verified?'Проверен':p.verify_declined?'Проверка отклонена':p.verify_wait?'На проверке':''
 }
 function summary(p){
   const items=[]
   if(p.delivered!=null)items.push(['Доставлено',String(p.delivered)])
   if(p.spent!=null)items.push(['Потрачено',cash(p.spent)])
   if(scope.related.length)items.push([scope.source?'В истории':'Диалоги',String(scope.related.length)])
   return items.length?'<div class="as-id-metrics">'+items.map(([label,value])=>`<div><strong>${value}</strong><small>${label}</small></div>`).join('')+'</div>':''
 }
 function listOrders(p){
   if(['brief','loading','offline'].includes(scope.phase)){
     const fail=scope.phase==='offline'
     return '<p class="as-id-empty" role="status">'+(fail?'Не удалось загрузить заказы':'Загружаем заказы…')+'</p>'
   }
   const titles={delivered:'Доставлен',cancelled:'Отменён',preparing:'Собираем',pending:'На рассмотрении',approved:'Принят',declined:'Отклонён',accepted:'Принят'}
   if(!p.last.length)return '<p class="as-id-empty">'+(p.hasOrderHistory===true?'Заказов пока нет':'История заказов недоступна')+'</p>'
   return p.last.map((o,i)=>{
     const state=titles[o.status]&&Object.hasOwn(titles,o.status)?titles[o.status]:'Статус неизвестен'
     const related=scope.related.find(v=>v.order===o.id)
     const active=related?.current??(scope.thread.order===o.id)
     const tone=o.status==='delivered'?'done':['declined','cancelled'].includes(o.status)?'cancel':'active'
     const info=[date(o.at,true),related?.area].filter(Boolean).map(esc).join(' · ')
     const head=`<span class="as-id-marker as-id-${tone}">${icon(o.status==='delivered'?'yes':o.status==='cancelled'?'x':'box',18)}</span><span class="as-grow"><b>${active?'Текущий заказ':info||state}</b><small>${active?esc([state,related?.area].filter(Boolean).join(' · ')):info?state:'#'+esc(o.id)}</small></span><span class="as-id-total">${cash(o.total)}</span>${icon('down',16)}`
     return `<div class="as-id-order">
       ${button('pOrder:'+i,head,'as-id-row','aria-expanded="false" aria-controls="as-order-details-'+i+'"')}
       <div class="as-id-detail" id="as-order-details-${i}" inert><div>
        ${button('pOrderCopy:'+i,`<span class="as-grow"><small data-copy-label>Номер заказа${date(o.at)?' · '+esc(date(o.at)):''}</small><b>#${esc(o.id)}</b></span><span class="as-copied">${icon('msgCopy',17)}${icon('yes',20)}</span>`,'as-id-row as-order-number','aria-label="Скопировать номер заказа '+esc(o.id)+'"')}
        ${related?button('pChat:'+related.id,icon('chat',17)+(active?'Вернуться в чат':'Открыть переписку'),'as-id-chatlink'):''}
       </div></div>
     </div>`
   }).join('')
 }
 function listThreads(){
   const selected=v=>v.current??(v.id===tid)
   const lines=scope.related.slice().sort((a,b)=>Number(selected(b))-Number(selected(a))||(new Date(b.updated||0)-new Date(a.updated||0)))
   return lines.map(v=>{
     const text=scope.source?v.preview:bodyText(visible(v).at(-1))
     const title=v.order?'#'+v.order:'Общий вопрос'
     const when=v.updated&&(!scope.source||selected(v))?date(v.updated,true)+' · '+new Date(v.updated).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Dubai'}):''
     const label=selected(v)?'Сейчас открыт':scope.source?date(v.updated,true):v.phase==='done'?'Решено':status(v)
     return button('pChat:'+v.id,`<span class="as-id-marker">${icon(v.order?'box':'chat',18)}</span><span class="as-grow"><b>${esc(title)}</b><small>${esc(text||label)}</small>${when?'<small class="as-id-when">'+esc(when)+'</small>':''}</span><span class="as-id-state">${esc(label)}</span>${icon('right',15)}`,'as-id-row as-id-thread')
   }).join('')||'<p class="as-id-empty">Нет других диалогов</p>'
 }
 function html(t){
   const p=frame(t,'person')
   if(!p)return ''
   tab='orders'
   const since=date(p.since),label=statusLabel(p),verified=asAvatarStatus.state(p)==='verified'
   const lines=[!verified&&label,since&&'С нами с '+since].filter(Boolean)
   const historyRows=scope.source?3:Math.min(3,Math.max(2,p.last.length,scope.related.length))
   const head=`<div class="as-id-lead">
     ${asAvatarStatus.wrap(avatar(p.name,true),p)}
     <div class="as-grow"><h2 id="as-id-name"><span>${esc(p.name)}</span></h2>
     <small>${esc(lines.join(' · ')||'Профиль клиента')}</small></div>
   </div>`
   const tabs=['Заказы','Переписки'].map((text,i)=>button('pTab:'+i,text,'','aria-pressed="'+(i===0)+'"')).join('')
   const note=t.note&&op()&&t.agent===me?button('note',icon('doc',18)+'<span class="as-grow"><small>Заметка команды по диалогу</small>'+esc(t.note)+'</span>'+icon('msgEdit',17),'as-id-row as-id-note'):''
   return `<div class="as-shade as-id-shade">
    <div class="as-id-veil" aria-hidden="true"></div>
    <section class="as-person" role="dialog" aria-modal="true" aria-label="Профиль клиента">
     <div class="as-id-top"><span>Профиль клиента</span>${ib('close','x','Закрыть','as-id-close',19)}</div>
     <div class="as-scroll as-person-scroll">
       ${head}
       <div class="as-id-info">
         <div class="as-id-group">${contact(p)}</div>
         ${summary(p)}${note}
       </div>
       <div class="as-id-recent">
       <div class="as-id-tabs" role="group" aria-label="История клиента"><span aria-hidden="true"></span>${tabs}</div>
       <div class="as-id-history" data-rows="${historyRows}"><div class="as-id-group as-id-list">${listOrders(p)}</div></div>
       </div>
     </div>
     <div class="as-contact-status" role="status"></div>
    </section></div>`
 }
 function notice(pane,text){
   const out=pane.querySelector('.as-contact-status')
   if(!out)return
   out.textContent=text
   clearTimeout(feedback)
   feedback=setTimeout(()=>{out.textContent=''},2500)
 }
 async function copy(index){
   if(!valid())return
   const value=index===undefined?ambarContacts.number(scope.p.phone):scope.p.last[index]?.id
   const pane=over.querySelector('[role="dialog"]'),action=index===undefined?'pCopy':'pOrderCopy:'+index
   const b=pane?.querySelector('[data-act="'+action+'"]')
   if(!b||!value)return
   const active=scope
   const copied=await ambarContacts.copy(value,pane,b,()=>valid()&&scope===active)
   if(copied===undefined||!valid()||scope!==active)return
   if(!copied){
     clearTimeout(b.copyTimer)
     if(b.classList.contains('as-copy-ok')){
       b.querySelector('[data-copy-label]').textContent=b.initialLabel
       b.classList.remove('as-copy-ok')
     }
     haptic('error')
     notice(pane,'Не удалось скопировать. Выделите номер вручную.')
     return
   }
   notice(pane,'')
   haptic('success')
   const label=b.querySelector('[data-copy-label]')
   if(!b.classList.contains('as-copy-ok'))b.initialLabel=label.textContent
   b.classList.add('as-copy-ok')
   label.textContent='Скопировано'
   clearTimeout(b.copyTimer)
   b.copyTimer=setTimeout(()=>{label.textContent=b.initialLabel;b.classList.remove('as-copy-ok')},1550)
 }
 function switchTab(i,feedback){
      const next=i?'threads':'orders'
      if(next===tab)return
      tab=next
      const bar=over.querySelector('.as-id-tabs'),list=over.querySelector('.as-id-list')
      bar.classList.toggle('as-id-second',!!i)
      bar.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)))
      list.innerHTML=i?listThreads():listOrders(scope.p)
      if(feedback&&list.animate&&!lowMotion())list.animate([{opacity:.2,transform:'translateX('+(i?10:-10)+'px)'},{opacity:1,transform:'none'}],{duration:220,easing:'ease-out'})
      if(feedback)haptic('select')
 }
 function act(k,i){
   if(!allowed()||page!=='chat'||leaving)return
   if(k==='person'&&(!modal||modal==='manage')){
      haptic('light');show('person');return
   }
   if(!valid())return
   if(k==='pTelegram'){
     const active=scope
     const result=ambarContacts.open(scope.p,{active:()=>active===scope&&valid(),preview:scope.preview,
       openWeb:href=>window.open(href,'_blank','noopener,noreferrer')})
     const pane=over.querySelector('[role="dialog"]')
     if(result==='unavailable'||result==='missing')notice(pane,'Не удалось открыть Telegram')
     if(result==='preview'||result==='requested')haptic('select')
     return
   }
   if(k==='pCopy')return copy()
   if(modal!=='person')return
   if(k==='pTab'&&(i===0||i===1)){
      switchTab(i,true)
   }
   if(k==='pOrder'&&Number.isInteger(i)&&scope.p.last[i]){
      const b=over.querySelector('[data-act="pOrder:'+i+'"]')
      if(!b)return
      const expand=b.getAttribute('aria-expanded')!=='true'
      b.setAttribute('aria-expanded',String(expand))
      b.nextElementSibling.inert=!expand
      haptic('select')
      if(expand){
        const f=over.querySelector('.as-person-scroll')
        const dy=b.getBoundingClientRect().bottom+b.nextElementSibling.firstElementChild.scrollHeight-f.getBoundingClientRect().bottom+10
        if(dy>0){
          f.scrollBy({top:dy,behavior:lowMotion()?'instant':'smooth'})
          if(!lowMotion()){
            const detail=b.nextElementSibling,start=f.scrollTop
            const finish=()=>{
              if(!valid()||!detail.isConnected||detail.inert||f.scrollTop<start)return
              const remaining=detail.getBoundingClientRect().bottom-f.getBoundingClientRect().bottom+10
              if(remaining>1&&remaining<detail.offsetHeight+12)f.scrollBy({top:remaining,behavior:'smooth'})
            }
            detail.addEventListener('transitionend',finish,{once:true})
          }
        }
      }
   }
   if(k==='pOrderCopy'&&Number.isInteger(i))return copy(i)
   if(k==='pChat'&&scope.related.some(v=>v.id===i)){
     if(scope.source){
       const src=scope.source
       if(scope.related.find(v=>v.id===i)?.current)return close()
       if(src.select(i))close(false)
       else notice(over.querySelector('[role="dialog"]'),'Переписка больше недоступна')
       return
     }
     if(i===tid)return close()
     haptic('select');enter(i)
   }
 }
 function stop(){
   for(const a of tracks){a.onfinish=a.oncancel=null;a.cancel()}
   tracks=[]
 }
 async function hydrate(){
   const s=scope,source=s?.source
   if(!source||!valid()||s.phase!=='brief'||(modal==='manage'&&role==='op'))return
   const result=await source.details()
   if(s!==scope||leaving)return
   if(!result||!valid())return close(false)
   const sheet=over.querySelector('[role="dialog"]')
   if(!sheet)return
   // Don't swap the identity or other animated descendants mid-transition.
   const opening=tracks[0]
   if(opening?.finished){
     try{await opening.finished}catch{}
     if(s!==scope||leaving||!sheet.isConnected)return
     if(!valid())return close(false)
   }
   return redraw(sheet)
 }
 function redraw(sheet=over.querySelector('[role="dialog"]')){
   if(!sheet||leaving||!valid())return
   const history=tab
   const focused=document.activeElement?.dataset?.act
   const scroll=sheet.querySelector('.as-person-scroll')||sheet
   const top=scroll.scrollTop
   // Keep the real dialog, motion and composer mounted. Only the profile has changed.
   const fresh=document.createElement('template')
   fresh.innerHTML=dialog()
   const panel=fresh.content.querySelector('[role="dialog"]')
   if(!panel)return close(false)
   sheet.replaceChildren(...panel.childNodes)
   if(modal==='person'&&history==='threads')switchTab(1,false)
   const target=Array.from(sheet.querySelectorAll('[data-act]')).find(x=>x.dataset.act===focused)
   ;(target||sheet.querySelector('button'))?.focus({preventScroll:true})
   ;(sheet.querySelector('.as-person-scroll')||sheet).scrollTop=top
 }
 function reset(){
   scope?.source?.drop()
   stop();leaving=false;scope=null
   clearTimeout(feedback)
   over.querySelectorAll?.('.as-copy-ok').forEach(b=>clearTimeout(b.copyTimer))
 }
 // The card never takes its origin or trajectory from the caller.
 function motion(done,fromMenu=false){
   if(done&&leaving)return
   leaving=!!done
   const sheet=over.querySelector('[role="dialog"]')
   if(!sheet?.animate||document.hidden||lowMotion()){
     stop();return done?.()
   }
   const menu=modal==='manage',closing=!!done
   const finish=run=>{
     if(tracks!==run)return
     stop();done?.()
   }
   const entry=tracks[0]
   if(closing&&entry?.playState==='running'){
     const run=tracks
     if(!(entry.currentTime>0))return finish(run)
     try{
       entry.onfinish=entry.oncancel=()=>finish(run)
       for(const a of run){
         if(a.updatePlaybackRate)a.updatePlaybackRate(-1.5)
         else a.reverse()
       }
       return
     }catch{return finish(run)}
   }
   stop()
   const run=tracks
   const duration=menu?(closing?155:245):(closing?168:300)
   const settle='cubic-bezier(.2,.78,.22,1)'
   const add=(el,frames,easing='linear')=>{
     if(!el)return
     run.push(el.animate(frames,{duration,easing,fill:'both'}))
   }
   try{
     if(menu){
       // Only the small actions popover is anchored to the ellipsis.
       const trigger=stack.querySelector('.as-chat [data-act="manage"]')
       const from=trigger?.getBoundingClientRect(),to=sheet.getBoundingClientRect()
       const dx=from?from.left+from.width/2-to.right:0
       const dy=from?from.top+from.height/2-to.top:0
       const small={transform:'translate('+dx+'px,'+dy+'px) scale(.56)',opacity:0}
       const full={transform:'none',opacity:1}
       const clear={backgroundColor:'transparent'},tint={backgroundColor:getComputedStyle(sheet.parentElement).backgroundColor}
       add(sheet,closing?[full,small]:[small,full],closing?'ease-in':settle)
       add(sheet.parentElement,closing?[tint,clear]:[clear,tint],'ease-out')
     }else{
       const veil=sheet.parentElement.querySelector('.as-id-veil')
       if(closing){
         add(sheet,[{opacity:1,transform:'scale(1)'},{opacity:0,transform:'scale(.978)'}],'cubic-bezier(.34,0,.74,.54)')
         add(veil,[{opacity:1},{opacity:0}],'ease-in')
       }else{
         // All tracks share one clock, so a second tap can reverse the whole scene.
         add(sheet,[
           {opacity:0,transform:'scale(.958)',easing:'cubic-bezier(.21,.63,.58,.88)'},
           {opacity:1,transform:'scale(.989)',offset:.32,easing:'cubic-bezier(.22,.42,.62,.86)'},
           {opacity:1,transform:'scale(.994)',offset:.48,easing:'cubic-bezier(.18,.87,.27,1)'},
           {opacity:1,transform:'scale(1)'}
         ])
         add(veil,[{opacity:fromMenu ? .73 : 0,easing:'cubic-bezier(.15,.65,.25,1)'},{opacity:1,offset:.48},{opacity:1}])
         add(sheet.querySelector('.as-id-top'),[{opacity:0},{opacity:0,offset:.12,easing:'ease-out'},{opacity:1,offset:.48},{opacity:1}])
         add(sheet.querySelector('.as-id-lead'),[
           {opacity:.35,transform:'scale(.985)',easing:settle},
           {opacity:1,transform:'scale(1)',offset:.62},{opacity:1,transform:'scale(1)'}
         ])
         const lift=(selector,start,finish,y)=>{
           const low={opacity:0,transform:'translateY('+y+'px)'}
           const high={opacity:1,transform:'translateY(0)'}
           add(sheet.querySelector(selector),[low,{...low,offset:start,easing:settle},{...high,offset:finish},high])
         }
         lift('.as-id-info',.10,.84,4)
         lift('.as-id-recent',.20,.99,6)
       }
     }
     run[0].onfinish=run[0].oncancel=()=>finish(run)
   }catch{finish(run)}
 }
 function renew(){
   const run=tracks[0]
   if(run?.playState==='running'&&run.finished)run.finished.then(()=>redraw(),()=>redraw())
   else redraw()
 }
 return {header,menu,html,act,motion,reset,hydrate,renew}
})()

;
// STAR only. One instance per signed-in owner. Pass ownerApi.ownerFetch as request.
// Render mapped text with textContent. Keep ownerRows() and raw threads in staff code.
const createStarSource=({authorized,request})=>{
  const seq={list:0,thread:0}
  const ids=new Map()
  let serial=0, visible=new Map(), skew=0
  const now=()=>Date.now()+skew
  function utc(value){
    if(typeof value!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)$/.test(value))return null
    const n=Date.parse(value)
    return Number.isFinite(n)&&n>0?n:null
  }
  // Absent fields are unknown on legacy servers. Explicit null means no assignee or no wait.
  function staffFields(t,serverTime){
    const data={}
    if(t.assignee_name===null)data.agent=null
    else if(text(t.assignee_name))data.agent=text(t.assignee_name)
    if(t.waiting_since===null||t.status==='resolved')data.wait=null
    else{
      const since=utc(t.waiting_since)
      if(since!==null&&since<=serverTime)data.wait=since
    }
    return data
  }
  const text=value=>typeof value==='string'?value.trim():''
  const orderId=value=>text(value).replace(/^#/,'')
  const validOrder=value=>value!=='general'&&/^[A-Za-z0-9][A-Za-z0-9_-]*$/.test(value)
  function parse(key){
    const match=typeof key==='string'&&/^([1-9]\d*)(?:_([A-Za-z0-9][A-Za-z0-9_-]*))?$/.exec(key)
    if(!match)return null
    return {uid:match[1],order:match[2]==='general'?'':match[2]||''}
  }
  function cancelOpen(){seq.thread++}
  function drop(){
    seq.list++
    cancelOpen()
    skew=0
    ids.clear()
    visible.clear()
    // Never recycle handles after a role change.
  }
  function allowed(){
    if(typeof authorized==='function'&&authorized('star'))return true
    drop()
    return false
  }
  async function load(kind,params,accept){
    const ticket=++seq[kind]
    const current=()=>ticket===seq[kind]&&allowed()
    if(!current()||!params)return null
    const list=kind==='list'
    let data
    try{
      data=await request('/api/owner/support-thread'+(list?'s':''),list?{}:{params})
    }catch(error){
      if(!current())return null
      if([401,403].includes(Number(error?.status??error?.response?.status))){drop();return null}
      throw error
    }
    if(!current())return null
    if(!data||data.error||!Array.isArray(list?data.threads:data.messages))
      throw new Error('Invalid owner support response')
    return accept(data)
  }
  function list(){
    return load('list',{},({threads,server_now})=>{
      const local=Date.now(),serverTime=utc(server_now)??local
      const next=new Map(),rows=[]
      for(const t of threads){
        const key=t?.key,parts=parse(key)
        if(!parts||parts.order!==orderId(t.order_id))continue
        if(!ids.has(key))ids.set(key,++serial)
        const id=ids.get(key)
        if(next.has(id))continue
        const order=parts.order, preview=text(t.last_text), ts=text(t.last_ts), ms=Date.parse(ts)
        const username=text(t.username).replace(/^@/,'')
        const name=text(t.name)
        next.set(id,{key,order_id:order,last_text:preview,last_ts:ts})
        rows.push({id,name:name&&name!==parts.uid?name:username?'@'+username:'Клиент',
          username,order,updated:Number.isFinite(ms)?ms:null,preview,...staffFields(t,serverTime),
          verified:typeof t.verified==='boolean'?t.verified:undefined,
          banned:typeof t.banned==='boolean'?t.banned:undefined,
          author:t.last_role==='operator'?'op':t.last_role==='user'?'client':''})
      }
      if(threads.length&&!rows.length)throw new Error('Invalid owner support rows')
      skew=serverTime-local
      visible=next
      return rows
    })
  }
  function thread(params,id){
    return load('thread',params,data=>{
      const parsed=parse(data.key), uid=data.client?.id
      if(!parsed||(!Number.isSafeInteger(uid)&&typeof uid!=='string')||String(uid)!==parsed.uid)return null
      if(parsed.order!==orderId(data.order_id))return null
      if(params.key?params.key!==data.key:params.order!==parsed.order)return null
      if(id!==undefined&&visible.get(id)?.key!==data.key)return null
      return data
    })
  }
  function open(id){
    const key=visible.get(id)?.key
    return thread(key?{key}:null,id)
  }
  function byKey(key){return thread(parse(key)?{key}:null)}
  function byOrder(value){
    const order=orderId(value)
    return thread(validOrder(order)?{order}:null)
  }
  function ownerRows(){return allowed()?Array.from(visible.values(),row=>({...row})):null}
  return {list,open,byKey,byOrder,ownerRows,cancelOpen,drop,now}
}

;
// Owner UI only. Rows have local numeric handles, never customer ids or conversation keys.
const createStarInbox=({timeZone='Asia/Dubai',now=Date.now}={})=>{
 const tabs={all:'Все',orders:'Заказы',general:'Общие'}
 const norm=v=>String(v??'').toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[#@]/g,'').trim()
 const matches=(items,tab,q)=>{
   const words=norm(q).split(/\s+/)
   return items.filter(r=>{
     if(tab==='orders'&&!r.order||tab==='general'&&r.order)return false
     const text=norm([r.name,r.username,r.order].join(' '))
     return words.every(s=>text.includes(s))
   }).sort((a,b)=>(b.updated??-Infinity)-(a.updated??-Infinity))
 }
 const format=opts=>new Intl.DateTimeFormat('ru-RU',{timeZone,...opts})
 const calendar=format({year:'numeric',month:'numeric',day:'numeric'}),clock=format({hour:'2-digit',minute:'2-digit',hour12:false})
 const short=format({day:'numeric',month:'short'}),full=format({day:'numeric',month:'short',year:'numeric'}),year=format({year:'numeric'})
 function stamp(ms,now=Date.now()){
   if(!Number.isFinite(ms)||!Number.isFinite(new Date(ms).getTime()))return ''
   if(calendar.format(ms)===calendar.format(now))return clock.format(ms)
   if(calendar.format(ms)===calendar.format(now-86400000))return 'Вчера'
   return (year.format(ms)===year.format(now)?short:full).format(ms).replace(/ г\.$/,'')
 }
 const tone=value=>Array.from(value||'').reduce((v,c)=>(v*37+c.codePointAt(0))%65521,0)%6
 const initials=name=>(name||'').replace(/^@/,'').trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]).join('').toLocaleUpperCase('ru')||'?'
 let query='',tab='all',offset=0,anchor=null,entries=[],chosen=null,el=null,state='ready'
 const part=s=>el?.querySelector(s)
 const list=()=>part('.as-star-rows')
 const field=()=>part('.as-star-search input')
 const focus=id=>part('[data-act="starRow:'+id+'"]')?.focus({preventScroll:true})
 function remember(){
   const node=list()
   if(!node?.isConnected||!node.clientHeight||state!=='ready')return
   offset=node.scrollTop
   const top=node.getBoundingClientRect().top
   const first=Array.from(node.children).find(b=>b.dataset.act?.startsWith('starRow:')&&b.getBoundingClientRect().bottom>top+1)
   anchor=first?{action:first.dataset.act,dy:first.getBoundingClientRect().top-top}:null
 }
 function restore(){
   const node=list()
   if(!node||state!=='ready')return
   const first=anchor&&node.querySelector('[data-act="'+anchor.action+'"]')
   node.scrollTop=first?node.scrollTop+first.getBoundingClientRect().top-node.getBoundingClientRect().top-anchor.dy:offset
 }
 // One clock for the mounted list. Change only the text for each elapsed minute.
 let waitTimer=null,clocks=[]
 function waitLabel(since,at=now()){
   if(!Number.isFinite(since)||since<=0||!Number.isFinite(at)||at<since)return null
   const minutes=Math.floor((at-since)/60000),hours=Math.floor(minutes/60),days=Math.floor(hours/24)
   const rest=(n,unit)=>n?' '+n+' '+unit:''
   const duration=days?days+' д'+rest(hours%24,'ч'):hours?hours+' ч'+rest(minutes%60,'мин'):
     minutes?minutes+' мин':'< 1 мин'
   return {label:'Ждёт '+duration,tone:minutes>=15?'late':minutes>=5?'warm':'normal'}
 }
 function stopWait(){
   if(waitTimer!==null)clearTimeout(waitTimer)
   waitTimer=null
 }
 function tick(){
   stopWait()
   if(!el?.isConnected||document.hidden||state!=='ready')return
   const at=now()
   let delay=Infinity
   for(const {badge,label,since} of clocks){
     const value=waitLabel(since,at)
     if(!value){badge.hidden=true;continue}
     if(badge.hidden)badge.hidden=false
     if(label.textContent!==value.label)label.textContent=value.label
     if(badge.dataset.tone!==value.tone)badge.dataset.tone=value.tone
     const quantum=at-since>=86400000?3600000:60000
     delay=Math.min(delay,quantum-(at-since)%quantum)
   }
   if(Number.isFinite(delay))waitTimer=setTimeout(tick,delay+20)
 }
 function bindWaits(rows){
   clocks=[]
   if(state==='ready'){
     const start=new Map(rows.map(r=>[r.id,r.wait]))
     for(const badge of list().querySelectorAll?.('[data-star-wait]')||[]){
       clocks.push({badge,label:badge.lastElementChild,since:start.get(Number(badge.dataset.starWait))})
     }
   }
   tick()
 }
 function agentLabel(agent){
   if(agent!==null&&(typeof agent!=='string'||!agent.trim()))return ''
   const name=agent===null?'Не назначен':agent.trim()
   const hint=agent===null?'Оператор не назначен':'Оператор · '+name
   return `<span class="as-star-agent"${agent===null?' data-free':''} title="${esc(hint)}">${icon('headset',13)}<span class="as-star-sr">Оператор </span><span>${esc(name)}</span></span>`
 }
 function row(r){
   if(!Number.isSafeInteger(r.id)||r.id<=0)return ''
   const name=r.name||'Клиент',date=stamp(r.updated,now())
   const avatar=`<span class="as-star-avatar" data-tone="${tone(name)}" aria-hidden="true">${esc(initials(name))}</span>`
   const title=`<span class="as-line"><span class="as-star-who"><b>${esc(name)}</b>${agentLabel(r.agent)}</span><span class="as-star-time">${esc(date)}</span></span>`
   const subject=`<span class="as-star-subject${r.order?' as-has-order':''}">${icon(r.order?'box':'chat',14)}<span>${r.order?'#'+esc(r.order):'Общий вопрос'}</span></span>`
   const wait=Number.isFinite(r.wait)&&r.wait>0?`<span class="as-star-wait" data-star-wait="${r.id}" hidden>${icon('clock',13)}<span></span></span>`:''
   const context='<span class="as-line as-star-meta">'+subject+wait+'</span>'
   const preview=(r.author==='op'?'<span class="as-star-from">Поддержка · </span>':'')+esc(r.preview||'Сообщение')
   return button('starRow:'+r.id,asAvatarStatus.wrap(avatar,r)+'<span class="as-grow">' +title+context+'<span class="as-star-preview">'+preview+'</span></span>','as-star-row',r.id===chosen?'aria-current="true"':'')
 }
 function shell(){
   const filters=Object.entries(tabs).map(([key,title])=>button('starFilter:'+key,title,'','aria-pressed="'+(key===tab)+'"')).join('')
   return `<section class="as-pane as-star-inbox" aria-label="Чаты с клиентами">
     <div class="as-star-top">
       <div class="as-line"><h2>Чаты <span class="as-star-count" aria-live="polite"></span></h2><span class="as-star-lock">${icon('lock',14)}Только просмотр</span></div>
       <div class="as-star-search">${icon('search',19)}<input type="text" inputmode="search" enterkeyhint="search" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Имя, @ник или номер заказа" aria-label="Поиск по имени, нику или заказу" value="${esc(query)}">${ib('starClear','x','Очистить поиск','',17,query?'':'hidden')}</div>
       <div class="as-star-filters" role="group" aria-label="Тип чата" style="--position:${Object.keys(tabs).indexOf(tab)}"><span aria-hidden="true"></span>${filters}</div>
     </div>
     <div class="as-scroll as-star-rows"></div>
   </section>`
 }
 function body(rows){
   if(state==='loading')return '<div class="as-star-empty" role="status">Загружаем чаты…</div>'
   if(state==='error')return blank('wifi','Не удалось загрузить чаты','',button('starRetry','Повторить','as-soft'))
   if(rows.length)return rows.map(row).join('')
   return entries.length?blank('search',query.trim()?'Чаты не найдены':'В разделе пока пусто','',button('starReset','Показать все чаты','as-soft')):
     blank('chat','Пока нет чатов','Здесь появятся обращения клиентов.')
 }
 function draw(animate=false){
   if(!el)return
   const node=list(),rows=matches(entries,tab,query)
   part('.as-star-count').textContent=state==='ready'?rows.length:''
   part('[data-act="starClear"]').hidden=!query
   const bar=part('.as-star-filters')
   bar.style.setProperty('--position',Object.keys(tabs).indexOf(tab))
   for(const b of bar.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.act==='starFilter:'+tab))
   const prior=node.querySelector('button:focus')?.dataset.act
   const content=body(rows)
   if(content!==node._markup){
     node.innerHTML=content
     node._markup=content
     if(prior)node.querySelector('[data-act="'+prior+'"]')?.focus({preventScroll:true})
   }
   restore()
   bindWaits(rows)
   if(animate&&!lowMotion())Array.from(node.children).slice(0,8).forEach((b,i)=>b.animate?.(
     [{opacity:0,transform:'translateY(5px)'},{opacity:1,transform:'none'}],
     {duration:175,delay:i*13,fill:'backwards',easing:'cubic-bezier(.2,.75,.2,1)'}))
 }
 function mount(container,items,active=null,phase='ready'){
   remember()
   entries=items;chosen=active;state=phase
   if(!el||el.parentNode!==container){
     container.innerHTML=shell()
     el=container.firstElementChild
     document.addEventListener?.('visibilitychange',tick)
   }
   draw()
 }
 function unmount(){
   stopWait();clocks=[]
   document.removeEventListener?.('visibilitychange',tick)
   remember();el?.remove();el=null
 }
 function reset(){unmount();query='';tab='all';offset=0;anchor=null;entries=[];chosen=null;state='ready'}
 function search(value){
   query=value;offset=0;anchor=null
   if(field()&&field().value!==query)field().value=query
   draw()
 }
 function select(value){
   if(!Object.prototype.hasOwnProperty.call(tabs,value)||value===tab)return
   tab=value;offset=0;anchor=null
   haptic('select')
   draw(true)
 }
 function clear(all=false){
   if(all)tab='all'
   search('')
   if(!all)field()?.focus({preventScroll:true})
   else part('[data-act="starFilter:all"]')?.focus({preventScroll:true})
 }
 function show(items,active,phase='ready'){if(el)mount(el.parentNode,items,active,phase)}
 function back(){
   if(query){clear();field()?.blur();return true}
   if(tab!=='all'){select('all');return true}
   return false
 }
 function slide(node,isList,split){
   if(!node?.animate||lowMotion()||document.hidden)return
   const x=split?9:isList?-19:26
   node.animate([{transform:'translate3d('+x+'px,0,0)',opacity:.35},{transform:'none',opacity:1}],
     {duration:split?175:245,easing:'cubic-bezier(.2,.8,.2,1)'})
 }
 return {mount,unmount,show,reset,search,select,clear,back,focus,slide,matches,stamp,tone,initials,waitLabel,username:id=>entries.find(row=>row.id===id)?.username||''}
}

;
const log=()=>$('.as-feed'),field=()=>$('.as-field textarea')
function atEnd(f){return !f||f.scrollHeight-f.scrollTop-f.clientHeight<48}
let pinned=true,feedSize
function rememberSize(f){feedSize={f,width:f.clientWidth,height:f.clientHeight}}
function trackEnd(f){
 // A keyboard resize may clamp scrollTop before ResizeObserver runs. That scroll isn't a gesture.
 if(pinned&&feedSize?.f===f&&(feedSize.height!==f.clientHeight||feedSize.width!==f.clientWidth)){
   latest()
   return
 }
 pinned=atEnd(f)
 if(pinned)rememberSize(f)
}
const anchorResize=window.ResizeObserver?new ResizeObserver(()=>{if(pinned&&log())latest()}):null
function latest(){
 pinned=true
 const f=log()
 if(!f)return
 rememberSize(f)
 f.scrollTop=f.scrollHeight
 const b=$('.as-latest')
 if(b)b.hidden=true
}
function updateField(){
 const el=field()
 if(!el)return
 const d=draft(),remain=el.maxLength-el.value.length,follow=atEnd(log())
 el.style.height='auto'
 el.style.height=Math.min(102,el.scrollHeight)+'px'
 $('.as-counter').textContent=remain<100?remain:''
 const mic=$('.as-record')
 if(mic)mic.disabled=!!d.prepare
 $('.as-send').disabled=d.edit?(!el.value.trim()&&!d.edit.photo)||el.value.trim()===d.edit.original.trim():d.prepare||(!d.images.length&&!el.value.trim())
 if(follow)latest()
}
// Demo adapter only. In STAR, use createStarSource with ownerApi.ownerFetch.
function renderStar(split,opts){
 const inbox=book.starInbox??=createStarInbox({now:starNow})
 const list=page==='inbox'
 if(list||split)inbox.mount(stack,starRows(),split?tid:null,starPhase())
 else inbox.unmount()
 if(list)stack.querySelector('.as-chat')?.remove()
 else if(split){
   stack.querySelector('.as-chat')?.remove()
   stack.insertAdjacentHTML('beforeend',chat())
 }else stack.innerHTML=chat()
 if(opts.enter){
   inbox.slide(stack.lastElementChild,list,split)
   if(list&&opts.returning)inbox.focus(tid)
   if(!list&&!split&&opts.returning)stack.querySelector('.as-header [data-act="back"]')?.focus({preventScroll:true})
 }
}
function paint(opts={}){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove())
 const hiddenStatus=$('.as-hidden-status')
 if(hiddenStatus)hiddenStatus.textContent=''
 anchorResize?.disconnect()
 const f=log(),end=atEnd(f),position=f?.scrollTop,scroll=$('.as-tickets')?.scrollTop||0
 const hold=field()&&document.activeElement===field(),start=field()?.selectionStart,stop=field()?.selectionEnd
 const pickerScroll=panel==='attach'&&!opts.enter?$('.as-thumbs')?.scrollTop:null
 if(star()&&page==='inbox'&&wide()){page='chat';book.starAuto=true}
 hostSync()
 const both=staff()&&page==='chat'&&wide()
 ui.classList.toggle('as-star-mode',star())
 ui.classList.toggle('as-split',both)
 ui.lang=staff()?'ru':lang
 if(star())renderStar(both,opts)
 else if((both||page==='queue')&&$('.as-queue')){
   $('.as-chat')?.remove()
   if(both)stack.insertAdjacentHTML('beforeend',chat())
   refreshQueue()
 }else stack.innerHTML=((both||page==='queue'?queue():'')+(page==='chat'?chat():''))
 if($('.as-tickets'))$('.as-tickets').scrollTop=scroll
 if(pickerScroll!=null&&$('.as-thumbs'))$('.as-thumbs').scrollTop=pickerScroll
 if(opts.enter&&!star())stack.lastElementChild.classList.add('as-enter')
 if(log()){
 updateField()
 if(hold&&field()&&opts.focus!==false){field().focus({preventScroll:true});field().setSelectionRange(start,stop)}
 if(end||opts.bottom)latest()
 else{log().scrollTop=position;$('.as-latest').hidden=atEnd(log())}
 pinned=atEnd(log())
 anchorResize?.observe(log())
 if(opts.sent)$$('.as-row').at(-1)?.classList.add('as-enter')
 }
}
let lastWide=null
const wide=()=>$('.as-stage').clientWidth>=715
const measure=()=>{
 const next=wide()
 if(next===lastWide)return
 lastWide=next
 if(star()&&book.starAuto&&!next&&!modal&&!expanded&&!auditId&&!book.voice?.playing){book.starAuto=false;page='inbox'}
 if(star()||op())paint()
}
function refresh(options={}){
 const node=$('.as-compose')
 if(!node)return
 const end=atEnd(log()),old=field(),focus=old&&document.activeElement===old,start=old?.selectionStart
 const kept=panel==='attach'&&$('.as-tray.as-open .as-thumbs')
 if(kept&&options.pick&&old){
   // Keep the scroller, focused button and animated + mounted across selections.
   const d=draft()
   for(const [i,cell] of $$('.as-thumbs .as-cell').entries()){
     const n=d.images.indexOf(book.imgs[i])+1
     cell.setAttribute('aria-pressed',String(!!n))
     cell.setAttribute('aria-label',photoChoice(i,n))
     cell.querySelector('span').textContent=n||''
   }
   $('.as-source').innerHTML=photoLabel(d)
   old.placeholder=d.images.length?l('Подпись к фото','Add a caption'):l('Сообщение','Message')
   $('.as-aux .as-warning')?.remove()
   $('.as-strip')?.remove()
   $('.as-aux').insertAdjacentHTML('beforeend',selectionStrip(d))
   updateField()
   return
 }
 const startPos=options.newPhotos?0:kept?.scrollTop||0
 node.outerHTML=composer(current())
 if(kept&&$('.as-thumbs'))$('.as-thumbs').scrollTop=startPos
 updateField()
 if(end)latest()
 if(field()&&(options.focus||focus&&!panel)){field().focus({preventScroll:true});field().setSelectionRange(options.focus?field().value.length:start,options.focus?field().value.length:start)}
}
function close(restoreFocus=true,animate=restoreFocus){
 if(modal==='person'||modal==='manage'){
   if(animate)return book.people.motion(()=>close(restoreFocus,false))
   book.people.reset()
 }
 if(modal==='view'&&animate)return book.photoFlight.close(()=>close(restoreFocus,false))
 book.photoFlight?.reset()
 if(modal==='call'&&book.handset){
   if(animate)return book.handset.close(()=>close(restoreFocus,false))
   book.handset.reset()
 }
 if(animate&&modal==='context')dismissLift()
 releaseContext()
 modal='';stack.inert=false;over.replaceChildren();viewer=null;hostClosed()
 if(restoreFocus&&origin?.isConnected)origin.focus({preventScroll:true})
 origin=null
}
function show(id){
 if(id==='conversations'&&star()){
   close(false,false)
   if(wide()){book.starInbox?.clear(true);return}
   if(page!=='inbox')enter(tid,'inbox')
   return
 }
 const fromMenu=modal==='manage'&&id==='person'
 if((id==='person'||id==='manage')&&(!staff()||page!=='chat'))return
 if(modal==='person'||modal==='manage')book.people.reset()
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 if(modal==='call'||(modal==='view'&&id!=='view'))close(false)
 book.voice?.pause()
 if(book.voice?.capture?.ctrl)return toast(l('Сначала остановите запись','Stop recording first'))
 if(modal==='context')close(false)
 if(!modal)origin=document.activeElement
 modal=id
 if(id==='call')origin=stack.querySelector('.as-header [data-act="call"]')
 if((id==='person'||id==='manage')&&!fromMenu)origin=stack.querySelector(id==='person'?'.as-chat .as-id-trigger':'.as-chat [data-act="manage"]')
 stack.inert=true;over.innerHTML=dialog()
 if(id==='person'||id==='manage'){
   if(!over.firstElementChild)return close(true,false)
   book.people.motion(null,fromMenu)
   book.people.hydrate()
 }
 if(id==='call')book.handset?.open()
 const input=$('.as-find input,.as-memo')
 ;(input||$(' .as-over button'))?.focus({preventScroll:true})
}
function fold(){
 expanded=!expanded
 const ctx=$('.as-context')
 ctx.classList.toggle('as-expanded',expanded)
 ctx.querySelector('button').setAttribute('aria-expanded',expanded)
 ctx.querySelector('.as-unfold').inert=!expanded
}
function toggle(kind){
 const p=panel===kind?'':kind
 const trayEl=$('.as-tray')
 if(!trayEl)return
 if(p!=='attach'&&!book.target?.processing)clearPhotoRequest()
 panel=p
 if(p){
 pinned=atEnd(log())
 field()?.blur()
 trayEl.firstElementChild.innerHTML=tray(current())
 trayEl.querySelector('.as-picker')?.classList.add('as-revealing')
 trayEl.firstElementChild.removeAttribute('inert')
 }else trayEl.firstElementChild.setAttribute('inert','')
 const add=$('.as-add'),source=$('.as-source')
 const browse=p==='attach'
 $('.as-compose').classList.toggle('as-browsing',browse)
 source.inert=!browse
 if(browse)source.innerHTML=photoLabel(draft())
 trayEl.classList.toggle('as-open',!!p)
 if(!p&&trayEl.contains(document.activeElement))add.focus({preventScroll:true})
 add.setAttribute('aria-expanded',String(p==='attach'))
 add.setAttribute('aria-label',attachmentLabel())
}
function canAttach(t,d){
 return page==='chat'&&!broken&&!d.edit&&(role==='client'||
   (op()&&t.phase!=='done'&&(t.agent===me||(!t.agent&&t.prospect))))
}
function clearPhotoRequest(){
 if(book.target?.processing)book.target.d.prepare=false
 book.target=null
}
// Only a direct gesture may open the OS dialog. Restoring/toggling a tray never does.
function pickFromDevice(kind,t,d){
 if(!canAttach(t,d)||panel!=='attach'||d.prepare)return
 if(d.images.length>=limit)return toast(l('До 6 фото за раз','Up to 6 photos'))
 const previous=$(kind==='gallery'?'.as-files':'.as-camera')
 if(!previous)return
 // A delayed event from a prior chooser must never satisfy a newer request.
 const input=previous.cloneNode(false)
 previous.replaceWith(input)
 const req=book.target={input,d,t,role,rev}
 try{input.click()}catch{
   if(book.target===req)clearPhotoRequest()
   toast(l('Не удалось открыть выбор фото','Could not open photo picker'))
 }
}
function cancelPhotoChoice(e){
 if(book.target&&e.target===book.target.input&&!book.target.processing)clearPhotoRequest()
}
async function receivePhotos(e){
 const req=book.target
 if(!req||e.target!==req.input||req.processing){
   if(e.target.matches?.('.as-files,.as-camera'))e.target.value=''
   return
 }
 const batch=Array.from(req.input.files||[])
 req.input.value=''
 const {d,t}=req
 const currentRequest=()=>book.target===req&&req.rev===rev&&req.role===role&&t===current()&&d===draft(t)&&canAttach(t,d)
 if(!batch.length||panel!=='attach'||!currentRequest())return clearPhotoRequest()
 req.processing=true
 d.prepare=true;d.error=''
 const added=[]
 let issue=''
 try{
   refresh()
   for(const file of batch){
     if(!currentRequest())return
     if(d.images.length+added.length>=limit){issue=l('Добавлено 6 фото. Остальные отправьте отдельно.','6 photos added. Send the rest separately.');break}
     try{
       const p=await prepareSupportPhoto(file)
       if(!d.images.includes(p.src)&&!added.includes(p.src))added.push(p.src)
     }catch(err){
       issue=err.message==='size'?l('Фото слишком большое. Выберите другое.','Photo too large. Choose another.'):err.message==='format'?l('Формат не поддерживается. Выберите фото.','Unsupported file. Choose a photo.'):l('Не удалось открыть фото. Попробуйте другое.','Could not open photo. Try another.')
     }
   }
   if(!currentRequest())return
   d.images.push(...added)
   d.recent=[...new Set([...added,...d.recent])].slice(0,limit)
   d.error=issue
 }finally{
   if(book.target===req){
     const updateView=currentRequest()
     clearPhotoRequest()
     if(updateView)refresh({newPhotos:added.length>0})
   }
 }
}
function scrollToMsg(id){
 const row=$('.as-row[data-id="'+id+'"]')
 if(!row)return toast(l('Сообщение недоступно','Message unavailable'))
 const f=log()
 f.scrollTo({top:f.scrollTop+row.getBoundingClientRect().top-f.getBoundingClientRect().top-(f.clientHeight-row.offsetHeight)/2,behavior:lowMotion()?'instant':'smooth'})
 row.classList.remove('as-lit')
 requestAnimationFrame(()=>requestAnimationFrame(()=>row.classList.add('as-lit')))
}
function reply(id){
 if(book.voice?.capture)return toast(l('Сначала завершите запись','Finish recording first'))
 const t=current()
 if(star()||draft(t).edit)return
 if(!field())return toast(t.phase==='done'?'Сначала возобновите обращение':'Сначала возьмите обращение')
 if(!visible(t).some(m=>m.id===id&&m.delivery==='ok'))return
 const from=(over.querySelector('.as-lift')||findRow(id)?.querySelector('.as-bubble'))?.getBoundingClientRect()
 close(false,true);draft().quote=id;panel='';refresh({focus:true})
 flyReply(from)
}
function addDraft(text){
 const d=draft(),max=op()?3000:1000
 if(d.body.length+text.length+(d.body?1:0)>max)return toast(l('Недостаточно места в сообщении','Message too long'))
 d.body+=(d.body?br:'')+text
}
function send(){
 const t=current(),d=draft(t)
 if(star())return
 if(d.edit)return saveEdit()
 if(!field()||d.prepare||(!d.body.trim()&&!d.images.length))return
 if(op()&&t.phase==='done'){toast('Сначала возобновите обращение');return}
 const inline=!panel&&!d.images.length&&log()&&$('.as-compose .as-aux')
 const start=inline&&book.sendFlow?.before()
 const m={...msg(role,d.body.trim(),0,d.images.slice(),d.quote),at:dateStamp(),delivery:'draft'}
 d.body='';d.images=[];d.error='';d.quote=0;panel='';marker=null
 t.messages.push(m);attempt(m,t)
 const keep=document.activeElement===field()
 field().value=''
 if(!inline)return paint({bottom:true,sent:true,focus:keep})
 // Append just this row. Keep the text input, selection handlers and software keyboard mounted.
 const f=log(),prev=visible(t).at(-2),rating=f.querySelector('.as-rating')
 f.querySelector('.as-blank')?.remove()
 f.querySelector('.as-date.as-gold')?.remove()
 const date=(!prev||day(prev.at)!==day(m.at))?'<div class="as-date">'+dayName(m.at)+'</div>':''
 ;(rating||f).insertAdjacentHTML(rating?'beforebegin':'beforeend',date+bubble(t,m))
 inline.replaceChildren()
 updateField()
 latest()
 book.sendFlow?.after(start,findRow(m.id))
}
function act(key){
 const [k,arg,j]=key.split(':'),id=Number(arg),t=current(),d=draft(),m=visible(t).find(v=>v.id===id)
 if(k.startsWith('voice'))return voiceAction(k,id,t,d,m)
 if(book.voice?.capture?.demo&&['role','demo','back','conversations'].includes(k))book.voice.discard()
 if(book.voice?.capture&&!['back','unquote','jump','lang','latest','close','online'].includes(k)){
   if(book.voice.capture.ctrl)return toast(l('Сначала остановите запись','Stop recording first'))
   if(!['view','next','prev','msg','copy'].includes(k))return toast(l('Отправьте или удалите запись','Send or discard the recording'))
 }
 if(hostAct(k,arg,t,d,m,j))return
 switch(k){
 case 'starFilter':if(star())book.starInbox.select(arg);break
 case 'starClear':case 'starReset':if(star())book.starInbox.clear(k==='starReset');break
 case 'starRow':starPick(id);break
 case 'enter':enter(id);break
 case 'back':goBack();break
 case 'conversations':show('conversations');break
 case 'close':close();break
 case 'order':fold();break
 case 'person':case 'pTelegram':case 'pCopy':case 'pOrder':case 'pOrderCopy':case 'pChat':case 'pTab':
   return book.people.act(k,id)
 case 'bot':close();hostCall('bot');break
 case 'manage':case 'take':case 'transfer':case 'note':show(k);break
 case 'call':if(role==='client'&&callReady()){haptic('light');show('call')}break
 case 'request':case 'cancelcall':case 'called':
 if(arg!=='ok')return void callAsk(k,t)
 if(modal==='call'&&book.handset){
   haptic('success')
   return book.handset.close(()=>{
     close(false)
     paint({focus:false})
     const trigger=stack.querySelector('.as-header [data-act="call"]')
     trigger?.focus({preventScroll:true})
     const status=stack.querySelector('.as-chat>.as-note')
     if(status?.animate&&!lowMotion())status.animate([{opacity:0,transform:'translateY(-7px)'},{opacity:1,transform:'none'}],{duration:270,easing:'cubic-bezier(.23,.78,.28,1)'})
   })
 }
 close(false);paint({focus:false});break
 case 'attach':case 'photoPanel':{
 if(!canAttach(t,d))return
 const opening=panel!=='attach'
 if(opening)haptic('light')
 toggle('attach')
 if(opening&&k==='attach'&&!d.images.length&&!d.prepare)pickFromDevice('gallery',t,d)
 break}
 case 'quick':if(panel!==k)haptic('light');toggle(k);break
 case 'minimize':toggle('');break
 case 'sniplang':book.en=!book.en;refresh();break
 case 'text':addDraft(snippets[id][book.en?1:0]);panel='';refresh({focus:true});break
 case 'gallery':case 'camera':pickFromDevice(k,t,d);break
 case 'select':{
 if(panel!=='attach'||d.prepare||!book.imgs?.[id])return
 const src=book.imgs[id],i=d.images.indexOf(src)
 if(i>=0)d.images.splice(i,1)
 else if(d.images.length>=limit)return toast(l('До 6 фото за раз','Up to 6 photos'))
 else if(src)d.images.push(src)
 haptic('select');d.error='';refresh({pick:true});break}
 case 'remove':haptic('select');d.images.splice(id,1);d.error='';refresh();break
 case 'clearError':d.error='';refresh();break
 case 'view':case 'preview':{
 if(k==='view'&&!m)return
 const images=k==='preview'?d.images:m.images,i=k==='preview'?id:Number(j)
 if(!Number.isInteger(i)||!images?.[i])return
 viewer={images,i,caption:k==='preview'?d.body:tx(m.body)}
 show('view')
 if(modal==='view')book.photoFlight.open(key)
 break}
 case 'prev':case 'next':book.photoFlight.step(k==='prev'?-1:1);break
 case 'msg':openContext(id);break
 case 'hideAsk':confirmHide(t,m);break
 case 'hideNow':void hideAsk(t,m);break
 case 'change':beginEdit(id);break
 case 'cancelEdit':endEdit();break
 case 'saveEdit':saveEdit();break
 case 'versions':setAudit(id);break
 case 'copy':scopedCopy(copyText(visible(t).find(v=>v.id===focusId)),over.querySelector('.as-popmenu'));break
 case 'reply':reply(id);break
 case 'unquote':ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove());d.quote=0;refresh();break
 case 'jump':if(panel)toggle('');scrollToMsg(id);break
 case 'latest':latest();break
 case 'online':offline=false;if(d.edit)d.edit.issue='';paint();pollNow();break
 case 'retryload':reload();break
 case 'retry':if(m?.delivery==='error'){close();attempt(m,t);paint()}break
 case 'tg':void tgRetry(t,m);break
 case 'discard':if(m?.delivery==='error'){if(m.voice)book.voice.release(m.voice);t.messages=t.messages.filter(v=>v!==m);close();paint()}break
 case 'send':send();break
 case 'filter':switchQueueFilter(arg);break
 case 'search':query='';show('search');break
 case 'saveNote':void noteSave(t);break
 case 'claim':case 'handover':case 'resolve':case 'reopen':case 'helped':void threadAct(k,t,arg);break
 }
}
root.addEventListener('click',e=>{
 if(Date.now()<skipTap&&(e.detail||e.target.closest('.as-add'))&&!e.target.closest('.as-popmenu'))return
 if(e.target.closest('.as-edited')&&staff()){
  const mid=e.target.closest('.as-row')?.dataset.id
  if(mid)return setAudit(+mid)
 }
 if(e.target.closest('.as-vanishing'))return
 if(e.target.classList.contains('as-curtain'))return close()
 if(e.target.classList.contains('as-shade'))return close()
 const b=e.target.closest('[data-act]')
 if(!b||b.disabled)return
 if(e.detail&&b.classList.contains('as-body')&&!e.target.closest('.as-stamp'))return
 act(b.dataset.act);persist()
})
root.addEventListener('input',e=>{
 if(star()&&e.target.matches('.as-star-search input'))return book.starInbox.search(e.target.value)
 if(e.target.matches('.as-vrange'))return voiceSeek(e.target)
 if(e.target===field()){const d=draft();if(d.edit)d.edit.text=e.target.value;else d.body=e.target.value;updateField()}
 if(e.target.matches('.as-find input')){query=e.target.value;$('.as-results').innerHTML=results();findAsk()}
})
root.addEventListener('focusin',e=>{if(e.target===field()&&panel)toggle('')})
root.addEventListener('keydown',e=>{
 if(star()&&e.key==='Enter'&&!e.isComposing&&e.target.matches('.as-star-search input')){e.preventDefault();e.target.blur();return}
 if(e.key==='Enter'&&e.shiftKey&&e.target.closest('.as-add')){
   e.preventDefault()
   if(!e.repeat){act('photoPanel');persist()}
   return
 }
 if(e.key==='Tab'&&modal){
 const nodes=Array.from(over.querySelectorAll('button:not(:disabled),textarea:not([hidden]),input')).filter(node=>!node.closest('[inert]')).filter(el=>!el.closest('[inert]'))
 if(nodes.length&&document.activeElement===nodes[e.shiftKey?0:nodes.length-1]){e.preventDefault();nodes[e.shiftKey?nodes.length-1:0].focus()}
 }
 if(e.key==='Escape'){e.preventDefault();goBack();persist()}
 if(e.target===field()&&e.key==='Enter'&&!e.isComposing&&(e.ctrlKey||e.metaKey||enterSends(e))){e.preventDefault();send()}
})
root.addEventListener('scroll',e=>{
 if(e.target!==log()||!log())return
 const f=log()
 if(gesture?.row&&!gesture.stopped)finishGesture(true)
 trackEnd(f)
 if(pinned&&!staff())current().unread=0
 seen()
 $('.as-latest').hidden=pinned
 if(pinned)$('.as-latest').innerHTML=icon('moreDown',19)
},true)
root.addEventListener('cancel',cancelPhotoChoice,true)
root.addEventListener('change',receivePhotos)
const lowMotion=()=>window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
let gesture=null
function finishGesture(cancel=false){
 const g=gesture
 if(!g)return
 gesture=null;clearTimeout(g.hold)
 if(g.type==='plus'){
   if(g.stopped||cancel)skipTap=Date.now()+420
   return
 }
 if(g.node){g.node.style.transform='';g.node.classList.remove('as-drag');g.row?.classList.remove('as-ready')}
 if(g.stopped){skipTap=Date.now()+360;return}
 if(cancel)return
 if(g.dist>10)skipTap=Date.now()+300
 if(g.type==='row'&&g.dist>=48&&g.canReply)reply(+g.row.dataset.id)
 if(g.type==='tray'&&g.dist>=36){toggle('');persist()}
 if(g.type==='photo'&&Math.abs(g.dx)>46)act(g.dx>0?'prev':'next')
}
root.addEventListener('pointerdown',e=>{
 if(gesture){finishGesture(true);return}
 if(!e.isPrimary||e.button!==0)return
 skipTap=0
 if(e.pointerType==='mouse'&&e.target.closest('.as-send,.as-reply,.as-answer button'))e.preventDefault()
 if(e.pointerType==='touch'&&e.target.closest('.as-send')&&document.activeElement===field())e.preventDefault()
 const plus=e.target.closest('.as-add')
 if(plus&&panel!=='attach'){
   const g=gesture={type:'plus',x:e.clientX,y:e.clientY}
   g.hold=setTimeout(()=>{
     if(gesture!==g||!plus.isConnected||panel==='attach')return
     g.stopped=true;skipTap=Date.now()+420
     act('photoPanel');persist()
   },410)
   return
 }
 const row=e.target.closest('.as-row'),tray=e.target.closest('.as-grip'),photo=e.target.closest('.as-zoom')
 if(!row&&!tray&&!photo||photo?.classList.contains('as-big'))return
 if(row&&(!e.target.closest('.as-bubble')||e.target.closest('.as-audit,.as-warning,.as-vplay,.as-vrange,.as-vspeed,.as-run-demo,.as-trans-toggle')))return
 const node=tray?$('.as-tray'):row?.querySelector('.as-bubble')
 if(tray)tray.setPointerCapture?.(e.pointerId)
 const g=gesture={canReply:!!row?.querySelector('.as-reply')&&!!field()&&!draft().edit,type:row?'row':tray?'tray':'photo',row,node,x:e.clientX,y:e.clientY,dist:0,dx:0,dir:row?.classList.contains('as-own')?-1:1}
 if(row)g.hold=setTimeout(()=>{if(gesture===g&&g.dist<5&&row.isConnected){g.stopped=true;skipTap=Date.now()+420;act('msg:'+row.dataset.id)}},410)
})
root.addEventListener('pointermove',e=>{
 const g=gesture
 if(!g||g.stopped)return
 const dx=g.dx=e.clientX-g.x,dy=e.clientY-g.y
 if(Math.abs(dx)+Math.abs(dy)<7)return
 if(g.type==='plus'){clearTimeout(g.hold);g.stopped=true;return}
 clearTimeout(g.hold)
 if(g.type!=='tray'&&Math.abs(dy)>Math.abs(dx)){finishGesture(true);return}
 g.dist=Math.max(0,g.type==='tray'?dy:dx*g.dir)
 if(g.type==='photo')g.dist=Math.abs(dx)
 if(!g.node||g.type==='row'&&!g.canReply)return
 if(g.type==='row'&&g.dist>=48&&!g.crossed){g.crossed=true;haptic('select')}
 if(g.type==='row'&&g.dist>8&&e.target.setPointerCapture&&!e.target.hasPointerCapture(e.pointerId))e.target.setPointerCapture(e.pointerId)
 g.node.classList.add('as-drag')
 g.node.style.transform=g.type==='tray'?'translateY('+g.dist+'px)':'translateX('+g.dir*Math.min(64,g.dist*.85)+'px)'
 g.row?.classList.toggle('as-ready',g.dist>=48)
})
window.addEventListener('pointerup',()=>finishGesture())
window.addEventListener('pointercancel',()=>finishGesture(true))
root.addEventListener('contextmenu',e=>{if(e.target.closest('.as-add'))return e.preventDefault();const r=e.target.closest('.as-row');if(r||modal==='context'){e.preventDefault();if(modal||!r)return;finishGesture(true);act('msg:'+r.dataset.id)}})
root.addEventListener('dblclick',e=>{const el=e.target.closest('.as-zoom');if(el){if(book.photoFlight.settle()===false)return;el.classList.toggle('as-big');el.scrollLeft=(el.scrollWidth-el.clientWidth)/2;el.scrollTop=(el.scrollHeight-el.clientHeight)/2}})
// The page starts without a tray or any automatic OS prompt.
if(window.ResizeObserver){
 new ResizeObserver(measure).observe(ui)

}
setInterval(()=>{if(!document.hidden)refreshQueue()},30000)

;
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

return made=API;
}};
})();
