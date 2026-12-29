
// The list stays mounted until the user actually switches lists. Only the contact
// page slides. No list measurements, image resampling or per-frame layout loop.
let originEl=null,profileRun=0,profileMotion=[],profileClosing=false
let viewGroup=0,mayGoBack=false
const canNavigate=()=>!INLINE&&/^https?:$/.test(location.protocol)
const currentRoute=()=>call.id&&call.mini?(videoOn()?'pip':live()?'mini':'dialMini'):labUse||query?'search':tab==='contacts'?'contacts':onlyMiss?'missed':'list'
const starLabel=id=>favorites.includes(id)?'Убрать из избранного':'В избранное'
function contactLog(id){
 const records=C.history(problem==='empty'?[]:rows).src.filter(r=>r.key===id&&!(problem==='nomiss'&&C.missed(r))).slice(0,10)
 if(!records.length)return '<p class="logEmpty">С этим контактом ещё не было звонков</p>'
 return '<ol class="callLog">'+records.map(r=>{
  const missed=C.missed(r),answered=r.result==='answered'||r.duration>0
  const label=answered?(r.dir==='in'?'Входящий':'Исходящий'):r.result==='timeout'?(r.dir==='in'?'Пропущенный':'Нет ответа'):reason[r.result]||'Вызов'
  const glyph=missed?'PhoneMissed':r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight'
  const meta=[r.day,r.kind==='video'?'Видео':'',r.duration?clock(r.duration):''].filter(Boolean).join(' · ')
  return '<li class="'+(missed?'unanswered':'')+'"><i>'+icon(glyph,19)+'</i><span><b>'+esc(label)+'</b><small>'+esc(meta)+'</small></span><time>'+esc(r.time)+'</time></li>'
 }).join('')+'</ol>'
}
function contactButtons(p){
 if(call.id)return btn('resume',icon('PhoneCall',24),'contactPrimary resumeActive','Вернуться к звонку · '+call.peer.name)
 const noSignal=['offline','forbidden'].includes(C.route(p))
 const dial=btn('dial:'+p.id,icon('Phone',25),'contactPrimary',(noSignal?'Нет связи · ':'Позвонить · ')+p.name,noSignal?'disabled':'')
 const video=C.canVideo(role,p)&&!noSignal?btn('video:'+p.id,icon('Video',25),'contactVideo','Видео · '+p.name):''
 return video+dial
}
function profileHtml(id){
 const p=people[id],fav=favorites.includes(id),route=C.route(p),isStar=role==='star'
 const title=id===9?'Общий планшет':p.role==='star'?'Старший':labels[p.role]
 const extra=p.district?' · '+p.district:''
 const online=({online:'В сети',native:'Доступен',telegram:'Через Telegram',offline:'Не в сети',forbidden:'Недоступен'})[route]
 const star=isStar?btn('star:'+id,icon('Star',21),'contactKey contactSave',starLabel(id),'aria-pressed="'+fav+'"'):''
 const shortcut=isStar?btn('pin:'+id,icon('Zap',19)+'Быстрый вызов<i aria-hidden="true"></i>','contactPin','Быстрый вызов · '+p.name,'role="switch" aria-checked="'+(quick===id)+'"'):''
 return '<article style="'+ambience(p)+'" class="personpage '+(p.pic>=0?'picture':'monogram')+'" aria-label="Профиль · '+esc(p.name)+'">'+
 '<header class="contactTop">'+(tablet?'<span></span>':ib('back','ChevronLeft','Назад к списку','contactKey',24))+'<span></span>'+star+'</header>'+
 '<div class="contactBody"><section class="contactHero"><div class="contactScene"><div class="contactPortrait">'+avatar(p,false,'large')+'</div><div class="contactFocus"><div class="contactWords">'+
 '<h2>'+esc(p.name)+'</h2><p class="contactCaption"><span>'+esc(title+extra)+'</span><span class="presence '+route+'">'+online+'</span></p></div>'+
 '<div class="contactButtons">'+contactButtons(p)+'</div></div></div>'+shortcut+'</section>'+
 '<section class="contactTimeline"><h3>История звонков</h3>'+contactLog(id)+'</section></div></article>'
}
function profileSection(id){
 return '<section class="detail" data-contact="'+id+'" aria-label="Профиль" tabindex="-1">'+profileHtml(id)+'</section>'
}
function syncContact(){
 const page=$('.detail')
 if(!page)return
 const p=people[Number(page.dataset.contact)]
 const buttons=page.querySelector('.contactButtons')
 if(buttons)buttons.innerHTML=contactButtons(p)
}
function stopPageAnimations(){
 profileRun++
 for(const a of profileMotion)a?.cancel()
 profileMotion=[]
}
function resetProfileNav(){
 stopPageAnimations()
 profileClosing=false;originEl=null;viewGroup++;mayGoBack=false
}
function updatePins(){
 if(!$('.rail'))return
 const row=$('.favrow'),left=row?.scrollLeft||0,top=row?.scrollTop||0
 if(row&&role==='star'){
  const wrap=$('.pins')
  wrap.outerHTML=priority()
  const fresh=$('.favrow')
  if(fresh){fresh.scrollLeft=left;fresh.scrollTop=top;if(query)$('.pins').hidden=true}
 }
}
function toggleMark(id,type,el){
 if(role!=='star'||!allowed(id)||!(profile===id||tablet&&selection===id))return
 if(type==='star'){
   const had=favorites.includes(id)
   favorites=had?favorites.filter(x=>x!==id):[...favorites,id]
   el.setAttribute('aria-pressed',String(!had))
   el.setAttribute('aria-label',starLabel(id))
   animate(el.querySelector('svg'),[{transform:'scale(.64)'},{transform:'scale(1.13)',offset:.64},{transform:'none'}],230)
 }else{
   quick=quick===id?null:id
   el.setAttribute('aria-checked',String(quick===id))
   animate(el.querySelector('svg'),[{transform:'scale(.72)'},{transform:'scale(1.13)',offset:.63},{transform:'none'}],230)
 }
 updatePins()
}
function mountProfile(id,el,fromBrowser=false){
 if(!allowed(id)||!people[id]||profileClosing||profile!==null||call.id&&!call.mini)return
 if(panel)openPanel('')
 if(tablet){selection=id;renderBase();return}
 const rail=$('.rail')
 if(!rail)return
 if(document.activeElement?.matches('input'))document.activeElement.blur()
 notify('');originEl=el;profile=id
 clearTimeout(ackTimer)
 rail.inert=true
 bg.insertAdjacentHTML('beforeend',profileSection(id))
 const page=$('.detail')
 if(!call.id)markScene('profile')
 if(canNavigate()&&!fromBrowser){
   try{
    history.pushState({ambarContact:id,group:viewGroup,role},'')
    mayGoBack=true
   }catch{}
 }
 if(fromBrowser)mayGoBack=true
 stopPageAnimations()
 const seq=profileRun
 const done=()=>{if(seq!==profileRun||!page.isConnected)return
   rail.classList.add('underContact');profileMotion=[]
 }
 if(!reduce.matches){
  const turn=animate(page,[{transform:'translate3d(100%,0,0)'},{transform:'translate3d(0,0,0)'}],315,'cubic-bezier(.22,.74,.19,1)')
  profileMotion=[turn,animate(rail,[{transform:'none',opacity:1},{transform:'translate3d(-17%,0,0)',opacity:.46}],315),
   animate(page.querySelector('.contactFocus'),[{transform:'translateY(9px)',opacity:.25},{transform:'none',opacity:1}],330)]
  if(turn)turn.finished.then(done,()=>{});else done()
 }else done()
 page.focus({preventScroll:true})
}
function slideContact(g,dx){
 if(!g.el?.isConnected||profileClosing||reduce.matches)return
 const x=Math.max(0,Math.min(1,dx/g.width))
 if(!g.drag&&x<.02)return
 if(!g.drag){g.drag=true;stopPageAnimations();g.rail.classList.remove('underContact')}
 g.xNow=x
 g.el.style.transform='translate3d('+x*100+'%,0,0)'
 g.rail.style.transform='translate3d('+(-17*(1-x))+'%,0,0)'
 g.rail.style.opacity=String(.46+.54*x)
}
function finishContactSwipe(g,dx,dy,cancel){
 if(!g.el?.isConnected||profileClosing||profile===null)return
 const complete=!cancel&&dx>Math.abs(dy)*1.25&&(dx>g.width*.31||dx>54&&performance.now()-g.began<280)
 if(complete){leaveProfile(false,g.xNow||0);return}
 if(!g.drag)return
 const rail=g.rail,from=g.xNow||0
 const seq=profileRun
 const end=()=>{if(seq===profileRun){rail.classList.add('underContact');profileMotion=[]}}
 const a=animate(g.el,[{transform:g.el.style.transform},{transform:'none'}],175)
 const b=animate(rail,[{transform:rail.style.transform,opacity:.46+.54*from},{transform:'translate3d(-17%,0,0)',opacity:.46}],175)
 g.el.style.transform='';rail.style.transform='';rail.style.opacity=''
 profileMotion=[a,b];if(a)a.finished.then(end,()=>{});else end()
}
function leaveProfile(pop=false,from=0){
 if(profile===null||profileClosing)return
 const id=profile,page=$('.detail'),rail=$('.rail')
 if(!page||!rail)return
 profileClosing=true
 if(!pop&&mayGoBack&&canNavigate()&&history.state?.ambarContact===id&&history.state.group===viewGroup){
  try{history.back()}catch{}
 }
 mayGoBack=false
 const origin=originEl
 originEl=null
 const liveTransform=profileMotion.length&&!from?getComputedStyle(page).transform:'none'
 stopPageAnimations()
 const seq=profileRun
 page.inert=true
 rail.classList.remove('underContact')
 const complete=()=>{
  if(seq!==profileRun)return
  page.remove();rail.style.transform='';rail.style.opacity='';rail.inert=false
  profileClosing=false;profile=null;profileMotion=[]
  if(!call.id&&!endState)markScene(currentRoute())
  if(!bg.inert&&!pop&&origin?.isConnected)origin.focus({preventScroll:true})
  markRead()
 }
 const ms=Math.round(265-145*from)
 const a=animate(page,[{transform:liveTransform!=='none'?liveTransform:'translate3d('+from*100+'%,0,0)'},{transform:'translate3d(100%,0,0)'}],ms,'cubic-bezier(.28,.65,.38,1)')
 if(!a){complete();return}
 profileMotion=[a,animate(rail,[{transform:'translate3d('+(-17*(1-from))+'%,0,0)',opacity:.46+.54*from},{transform:'none',opacity:1}],ms,'cubic-bezier(.28,.65,.38,1)')]
 a.finished.then(complete,complete)
}
if(canNavigate())window.addEventListener('popstate',e=>{
 const state=e.state
 if(profileClosing)return
 if(profile!==null){leaveProfile(true);return}
 if(state?.group===viewGroup&&role===state.role&&Number.isInteger(state.ambarContact))mountProfile(state.ambarContact,null,true)
})

