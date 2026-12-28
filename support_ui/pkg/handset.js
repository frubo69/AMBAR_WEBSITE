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
