// Adapted from AMBAR Calls. Keep the journal mounted and never open a thread here.
function wireCallProfile({root,signal,host,getData,ava,icon,esc,day,now,role,duration,motion,reduced,haptic,canCall,dial,select,onReturn}){
 const base=root.querySelector('.layout'),detail=base.querySelector('.hubDetail')
 let current
 const person=id=>getData()?.users.find(u=>u.id===id)
 const control=(key,label,glyph)=>'<button type="button" class="cursor-interaction" data-cp="'+key+'" aria-label="'+esc(label)+'">'+glyph+'</button>'
 const zap='<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linejoin="round" aria-hidden="true"><path d="M4 14a1 1 0 0 1-.78-1.63l9.9-10.2a.5.5 0 0 1 .86.46l-1.92 6.02A1 1 0 0 0 13 10h7a1 1 0 0 1 .78 1.63l-9.9 10.2a.5.5 0 0 1-.86-.46l1.92-6.02A1 1 0 0 0 11 14z"/></svg>'
 const missed='<svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.25" stroke-linecap="round" stroke-linejoin="round"><path d="M21 5 12 14 3 5M3 12V5h7"/></svg>'
 function historyFor(id){
   const log=(host.getCalls?.()||[]).filter(r=>r.user===id&&Number.isFinite(r.ts)).sort((a,b)=>b.ts-a.ts)
   if(!log.length)return '<p>С этим контактом ещё не было звонков</p>'
   return '<ol>'+log.map(r=>{
     const video=r.kind==='video',out=r.direction==='out',lost=r.result==='missed'
     const label=({missed:'Пропущенный',cancelled:'Вызов отменён',declined:'Отклонён',answered:out?'Исходящий':'Входящий'})[r.result]||'Вызов'
     const glyph=lost?missed:icon(video?'CallCamera':out?'ArrowOut':'ArrowIn',19)
     const details=[day(r.ts),video?'Видео':'',r.result==='answered'&&r.duration>0?duration(Math.floor(r.duration)):''].filter(Boolean).join(' · ')
     return '<li'+(lost||r.result==='declined'?' class="cpLost"':'')+'>'+glyph+'<span><b>'+esc(label)+'</b><small>'+esc(details)+'</small></span><time>'+esc(now(r.ts))+'</time></li>'
   }).join('')+'</ol>'
 }
 function update(){
   const s=current
   if(!s)return
   const user=person(s.id),self=person(s.actor)
   if(!user||!self||s.actor!==getData().me){release();return}
   if(s.closing)return
   const {$,button,id}=s
   const portrait=ava(user,120)
   if(s.photo!==portrait){
     $('.cpPortrait').innerHTML=portrait
     s.photo=portrait
   }
   $('.cpName').textContent=user.name
   $('.cpRole').textContent=[role(user),user.district].filter(Boolean).join(' · ')
   $('.cpPresence').textContent=user.online?'В сети':'Не в сети'
   $('.cpPresence').classList.toggle('cpOnline',!!user.online)
   const roleIcon=({owner:'Crown',op:'Headset',driver:'CarFront',star:'Star'})[user.role]
   $('.cpBadge').hidden=!roleIcon
   if(roleIcon&&s.roleIcon!==roleIcon)$('.cpBadge').innerHTML=icon(roleIcon,19)
   s.roleIcon=roleIcon
   const live=!!host.isCallActive?.()
   for(const kind of ['audio','video']){
     button(kind).hidden=live||!canCall(id,kind)
     button(kind).setAttribute('aria-label',(kind==='audio'?'Позвонить':'Видео')+' · '+user.name)
   }
   button('resume').hidden=!live||!host.resumeCall
   const favorite=button('favorite'),quick=button('quick')
   favorite.hidden=!(self.role==='star'&&host.getFavorites&&host.setFavorite)
   if(!favorite.hidden){
     const saved=host.getFavorites()?.includes(id)||false
     favorite.setAttribute('aria-pressed',String(saved))
     favorite.setAttribute('aria-label',saved?'Убрать из избранного':'В избранное')
   }
   quick.hidden=!(self.role==='star'&&host.getQuickCall&&host.setQuickCall)
   if(!quick.hidden){
     quick.setAttribute('aria-checked',String(host.getQuickCall()===id))
     quick.setAttribute('aria-label','Быстрый вызов · '+user.name)
   }
   const history=historyFor(id)
   if(s.history!==history){
     $('.cpHistory').innerHTML=history
     s.history=history
   }
 }
 async function act(s,key){
   if(current!==s||s.closing)return
   if(key==='back')return back()
   if(s.pending||s.button(key).hidden||getData()?.me!==s.actor||!person(s.id))return
   s.pending=true
   try{
     if(key==='resume')return await host.resumeCall?.()
     if(key==='audio'||key==='video'){
       if(canCall(s.id,key)&&!host.isCallActive?.())await dial(s.id,key)
       return
     }
     if(person(s.actor)?.role!=='star')return
     if(key==='favorite')await host.setFavorite(s.id,!host.getFavorites().includes(s.id))
     else if(key==='quick')await host.setQuickCall(host.getQuickCall()===s.id?null:s.id)
     if(current!==s||s.closing)return
     update()
     haptic()
     motion(s.button(key).querySelector('svg'),[{transform:'scale(.7)'},{transform:'scale(1.13)',offset:.64},{transform:'none'}],230)
   }catch{
     if(s!==current||s.closing)return
     const note=s.$('.cpNotice')
     note.textContent=key==='quick'||key==='favorite'?'Не удалось сохранить изменение':'Звонок сейчас недоступен'
     note.hidden=false
     clearTimeout(s.timer)
     s.timer=setTimeout(()=>note.hidden=true,2500)
   }finally{s.pending=false}
 }
 function release(){
   const s=current
   if(!s)return
   current=null
   clearTimeout(s.timer)
   s.slide?.cancel()
   s.el.remove()
   select(null)
 }
 function back(){
   const s=current
   if(!s)return false
   if(s.closing)return true
   s.closing=true
   const start=getComputedStyle(s.el).transform
   s.slide?.cancel()
   s.el.inert=true
   const done=()=>{
     if(current!==s)return
     release()
     if(s.origin?.isConnected&&!s.origin.closest('[inert]'))s.origin.focus({preventScroll:true})
     onReturn()
   }
   s.slide=motion(s.el,[{transform:start},{transform:'translateX(101%)'}],265)
   if(s.slide)s.slide.finished.then(done,done)
   else done()
   return true
 }
 function edge(s){
   const el=s.el
   let drag
   el.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!e.target.closest('button')&&e.clientX-el.getBoundingClientRect().left<30){
       drag={id:e.pointerId,x:e.clientX,y:e.clientY,start:performance.now()}
     }
   }
   el.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId||s.closing)return
     const dx=e.clientX-drag.x,dy=Math.abs(e.clientY-drag.y)
     if(!drag.moved){
       if(dy>7&&dy>dx){drag=null;return}
       if(dx<8)return
       drag.moved=true
       s.slide?.cancel()
       el.setPointerCapture(e.pointerId)
     }
     if(!reduced())el.style.transform='translateX('+Math.max(0,dx)+'px)'
   }
   el.onpointerup=el.onpointercancel=el.onlostpointercapture=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const {x,y,start,moved}=drag;drag=null
     if(!moved||s.closing)return
     const dx=e.clientX-x
     if(e.type==='pointerup'&&dx>Math.abs(e.clientY-y)*1.25&&(dx>el.clientWidth*.3||dx>54&&performance.now()-start<280)){
       back();return
     }
     s.slide=motion(el,[{transform:el.style.transform||'none'},{transform:'none'}],190)
     el.style.transform=''
   }
 }
 function open(id,origin=document.activeElement){
   const actor=getData()?.me
   if(signal.aborted||base.inert||!actor||id===actor||!person(id))return
   const replacing=!!current
   if(replacing){
     if(!detail.clientWidth)return
     if(current.id===id&&!current.closing){
       current.origin=origin
       select(id,origin,current.el)
       current.el.scrollTo({top:0,behavior:reduced()?'instant':'smooth'})
       current.el.focus({preventScroll:true})
       return
     }
     release()
   }
   const el=document.createElement('section'),$=selector=>el.querySelector(selector)
   const s=current={el,$,id,actor,origin,button:key=>$('[data-cp="'+key+'"]')}
   el.className='callProfile scroll'
   el.setAttribute('aria-label','Профиль в звонках')
   el.tabIndex=-1
   el.innerHTML=`<div class="cpBody">
     <header class="cpTop">
       ${control('back','Назад к звонкам',icon('ChevronLeft',25)+'<span>Звонки</span>')}
       <span class="cpBadge" aria-hidden="true"></span>
       ${control('favorite','В избранное',icon('Star',21))}
     </header>
     <section class="cpHero">
       <div class="cpScene">
         <div class="cpPortrait"></div>
         <div class="cpWords">
           <h2 class="cpName"></h2>
           <p><span class="cpRole"></span><span class="cpPresence"></span></p>
         </div>
         <div class="cpButtons">
           ${control('video','Видео',icon('CallCamera',24)+'<span>Видео</span>')}
           ${control('audio','Позвонить',icon('CallHandset',24)+'<span>Позвонить</span>')}
           ${control('resume','Вернуться к звонку',icon('CallHandset',24)+'<span>Вернуться к звонку</span>')}
         </div>
       </div>
       ${control('quick','Быстрый вызов',zap+'Быстрый вызов<i aria-hidden="true"></i>')}
     </section>
     <section class="cpTimeline"><h3>История звонков</h3><div class="cpHistory"></div></section>
   </div><div class="cpNotice" role="status" hidden></div>`
   s.button('quick').setAttribute('role','switch')
   el.onclick=e=>{
     e.stopPropagation()
     const node=e.target.closest('[data-cp]')
     if(node)act(s,node.dataset.cp)
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();back()}}
   edge(s)
   root.append(el)
   select(id,origin,el)
   update()
   el.focus({preventScroll:true})
   if(replacing){
     for(const part of ['.cpHero','.cpTimeline'])motion($(part),[{transform:'translateX(12px)'},{transform:'none'}],180)
   }else s.slide=motion(el,[{transform:'translateX(100%)'},{transform:'none'}],310,{easing:'cubic-bezier(.22,.74,.19,1)'})
 }
 signal.addEventListener('abort',release,{once:true})
 return {open,active:()=>!!current,back,release,update}
}
