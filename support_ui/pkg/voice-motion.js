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
