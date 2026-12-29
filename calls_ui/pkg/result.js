
// The call model is already closed. Keep just the identity and the final visual envelope.
const returnAfter=3200
function mayRepeat(s){
 return !!s&&!call.id&&allowed(s.p.id)&&!['forbidden','offline'].includes(s.reason)
  &&!['forbidden','offline'].includes(C.route(people[s.p.id]))&&(role!=='driver'||shift)
}
function endedHtml(){
 const s=endState,p=s.p
 const warn=['broken','busy','failed','forbidden'].includes(s.reason)
 const symbol=({busy:'PhoneOff',forbidden:'Ban',broken:'WifiOff',offline:'WifiOff',failed:'CircleAlert',timeout:'PhoneMissed'})[s.reason]||'EndCall'
 const status=`<div class="chronoGlass" role="status" aria-atomic="true">
   <span class="endStatus${warn?' issue':''}">${icon(symbol,17)}<span>${esc(reason[s.reason])}</span>${s.time?`<time>${esc(s.time)}</time>`:''}</span>
   ${s.reply?`<small class="endReply">${icon('Reply',14)}${esc(s.reply)}</small>`:''}</div>`
 const again=mayRepeat(s)?btn('again',`<i>${icon('Phone',29)}</i><span>Перезвонить</span>`,'afterKey retry','Перезвонить · '+p.name):''
 const progress=s.auto?'<svg class="returnArc" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29.5" transform="rotate(-90 32 32)" pathLength="100" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round"/></svg>':''
 const done=btn('closeEnd',`<i>${icon('Check',29)}${progress}</i><span>Готово</span>`,'afterKey done','Готово')
 return `<div style="${ambience(p)}" class="full finished" data-result="${esc(s.reason)}">
   <div class="callnav" aria-hidden="true"><span></span>${mark}<span></span></div>
   <div class="surface outcome">
    <div class="callingname">${callIdentity(p)}${status}</div>
    <div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(p,false,'large')}</div>
   </div>
   <div class="bottomcall"><div class="endactions">${again}${done}</div></div></div>`
}
function mountResult(transition){
 const s=endState
 const previous=transition?box.querySelector('.full'):null
 const portrait=previous?.querySelector('.portrait')
 const title=previous?.querySelector('.contactLine')
 const face=portrait?.querySelector('.avatar')?.getBoundingClientRect()
 const name=title?.getBoundingClientRect()
 const end=previous?.querySelector('.deck [data-a=end] i')?.getBoundingClientRect()
 const fromRing=!!previous?.classList.contains('ring')
 const fromVideo=!!previous?.classList.contains('hasvideo')
 const wrap=document.createElement('template')
 wrap.innerHTML=endedHtml()
 const next=wrap.content.firstElementChild
 if(portrait){
  portrait.getAnimations({subtree:true}).forEach(a=>a.cancel())
  next.querySelector('.portrait').replaceWith(portrait)
 }
 if(title)next.querySelector('.contactLine').replaceWith(title)
 // Retain the same background surface for both audio and the outgoing call.
 if(previous){
   previous.className=next.className
   previous.style.cssText=next.style.cssText
   previous.dataset.result=s.reason
   previous.replaceChildren(...next.children)
 }else box.replaceChildren(next)
 const sceneEl=box.firstElementChild
 const arc=sceneEl.querySelector('.returnArc circle')
 const smooth=!reduce.matches
 if(s.auto){
   if(smooth&&arc?.animate)arc.animate([{strokeDashoffset:0},{strokeDashoffset:100}],{duration:returnAfter,easing:'linear',fill:'forwards'})
   const keep=()=>{
     if(endState!==s||!s.auto)return
     clearTimeout(autoTimer);s.auto=false
     arc?.parentElement?.remove()
   }
   sceneEl.addEventListener('pointerdown',keep,{once:true})
   sceneEl.addEventListener('focusin',keep,{once:true})
   autoTimer=setTimeout(()=>{if(endState===s&&s.auto&&!call.id)closeEnd()},returnAfter)
 }
 if(!smooth)return
 const ease='cubic-bezier(.19,.8,.2,1)'
 const carry=(el,from,ms,relative=el)=>{
  if(!el||!from?.width)return
  const to=relative.getBoundingClientRect()
  if(!to.width)return
  const x=(from.left-to.left+(from.width-to.width)/2)/scale
  const y=(from.top-to.top+(from.height-to.height)/2)/scale
  const z=from.width/to.width
  if(Math.abs(x)+Math.abs(y)<.6&&Math.abs(z-1)<.01)return
  animate(el,[{transform:`translate(${x}px,${y}px) scale(${z})`},{transform:'none'}],ms,ease)
 }
 if(portrait)carry(portrait,face,420,portrait.querySelector('.avatar'))
 else animate($('.portrait'),[{opacity:.18,transform:'scale(.93)'},{opacity:1,transform:'none'}],430,ease)
 carry($('.outcome .contactLine'),name,390)
 if(fromVideo){
   // Fade the new contact colors over a neutral surface. Do not retain video frames.
   const fade=document.createElement('span')
   fade.className='videoFade';fade.setAttribute('aria-hidden','true')
   sceneEl.prepend(fade)
   const fx=animate(fade,[{opacity:.94},{opacity:0}],285,ease)
   if(fx)fx.finished.then(()=>fade.remove(),()=>fade.remove());else fade.remove()
 }
 if(!previous||fromRing||fromVideo)animate($('.finished .callnav'),[{opacity:0},{opacity:1}],330)
 if(!title)animate($('.outcome .contactLine'),[{opacity:0,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],310)
 animate($('.endStatus'),[{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],250)
 const repeat=$('.endactions .retry')
 animate(repeat,[{opacity:0,transform:'translate(12px,5px) scale(.92)'},{opacity:1,transform:'none'}],300,ease)
 const done=$('.endactions .done')
 if(end){
   carry(done.querySelector('i'),end,340)
   animate(done.querySelector('i'),[{backgroundColor:'#db4844'},{backgroundColor:'transparent'}],320)
   animate(done.querySelector('span'),[{opacity:0},{opacity:1}],315)
 }else animate(done,[{opacity:0,transform:'translate(-8px,5px) scale(.94)'},{opacity:1,transform:'none'}],295,ease)
 animate(done.querySelector('.i-Check path'),[{strokeDasharray:32,strokeDashoffset:32},{strokeDasharray:32,strokeDashoffset:0}],370)
}

