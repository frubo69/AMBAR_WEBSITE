// One gesture at a time. Bind once per mount so swapping rooms never stacks listeners.
function wireChatGestures({root,signal,icon,reduced,haptic,rails,pager,selectRoom,selectRange,allowReply,allowBack,reply,stopEntry,showList,options,heart,closePanel}){
 let drag=null,tap=null,suppress=false,coast=0,settle=0,finishing=null,wheelBlock=0,verticalUntil=0
 const listen=(el,name,fn,opts={})=>el.addEventListener(name,fn,{...opts,signal})
 const clearTap=()=>{clearTimeout(tap?.timer);tap=null}
 const stopScroll=()=>{cancelAnimationFrame(coast);coast=0}
 const translate=(node,x,y=0)=>{node.style.transform='translate3d('+x+'px,'+y+'px,0)'}
 const clamp=(n,max)=>Math.max(0,Math.min(n,max))
 function bubbleAt(node){
   return node.closest('input,textarea,button:not(.media,.roundNote),a,audio,video,[contenteditable]')?null:node.closest('.bub')
 }
 function sameTap(e,b){
   return tap&&b&&b.closest('[data-mid]').dataset.mid===tap.key&&
    Math.hypot(e.clientX-tap.x,e.clientY-tap.y)<36&&performance.now()-tap.at<320
 }
 function clicked(e,single){
   const b=bubbleAt(e.target)
   if(!b||!e.detail)return single()
   const row=b.closest('[data-mid]'),key=row.dataset.mid
   if(sameTap(e,b)){
     clearTap()
     heart(+key)
     return
   }
   clearTap()
   tap={key,x:e.clientX,y:e.clientY,at:performance.now(),timer:setTimeout(()=>{
     tap=null
     if(root.contains(b))single()
   },305)}
 }
 function inspect(e){
   const el=e.target
   if(el.closest('.fdLayer,.chatKinds,.themeStage,.profileScreen,.callMount,.roundDial,input,textarea,a,video,audio,[contenteditable],.mic,.recordArea'))return
   const shelf=el.closest('.inbox>.invShelf')
   const feed=el.closest('.feed'),scroll=shelf?shelf.parentElement.querySelector('.rows'):el.closest('.scroll'),panel=el.closest('.panelTop')&&!el.closest('button')&&el.closest('.panel')
   if(!scroll&&!panel)return
   const pick=feed&&el.closest('.selecting .pickMark')
   const b=feed&&bubbleAt(el)
   const edge=feed&&e.clientX-feed.getBoundingClientRect().left<=25
   const plain=feed&&!el.closest('.bub,.miniav,button,.reactions')
   const chat=el.closest('.chatRow[data-action^="room:"]')
   const inbox=scroll?.matches('.inbox>.rows')&&!el.closest('.swActions,.swipeRow[data-open],.swipeRow[data-returning]')
   return {scroll,panel,pick,b,edge,plain,chat,inbox,onArchive:!!el.closest('.archiveSlot'),mid:b&&+b.closest('[data-mid]').dataset.mid}
 }
 // A message follows the finger exactly to the reply threshold. The extra
 // travel then has a diminishing return, with no abrupt cap under the finger.
 function startReply(d,x){
   d.mode='reply';d.dir=Math.sign(x)
   d.row=d.b.closest('.line')
   const own=d.row.classList.contains('self')
   d.threshold=own?60:45
   // A second drag can interrupt the return. Pick up its current position.
   const transform=getComputedStyle(d.b).transform
   d.rest=transform==='none'?0:new DOMMatrixReadOnly(transform).m41
   d.row.querySelector('.pullCue')?.remove()
   const mark=document.createElement('span')
   mark.className='pullCue';mark.setAttribute('aria-hidden','true')
   mark.innerHTML='<span class="replyDisc"><svg class="replyArc" viewBox="0 0 33 33"><circle cx="16.5" cy="16.5" r="15.75" pathLength="1"/></svg>'+icon('Reply',18)+'</span>'
   // Anchor to the trailing edge of the reading column, independent of text length.
   mark.style[d.dir<0?'right':'left']=d.dir<0&&!own?'-9px':'-43px'
   d.row.classList.add('tugging')
   d.row.prepend(mark);d.mark=mark
 }
 function pullReply(d,x){
   d.delta=Math.max(0,d.dir*x)
   const extra=Math.max(0,d.delta-d.threshold)
   const travel=Math.min(d.delta,d.threshold)+100*extra/(250+extra)
   const progress=clamp(d.delta/d.threshold,1)
   d.row.style.setProperty('--shift',d.dir*travel+d.rest*(1-progress)+'px')
   d.mark.style.setProperty('--progress',progress)
   d.mark.classList.toggle('ready',progress===1)
   if(progress===1&&!d.fired){
     d.fired=true
     d.mark.classList.add('pulsed')
     haptic?.()
   }
 }
 function restoreReply(d){
   const {row,mark}=d
   row.style.removeProperty('--shift')
   row.classList.remove('tugging')
   mark.classList.remove('ready')
   if(!mark.isConnected||reduced()||!d.delta)return mark.remove()
   // CSS runs the same spring on the bubble, avatar and indicator. Wait only
   // for the indicator's own transition, not the scroll-linked colour animation.
   const fade=mark.getAnimations().find(a=>a.transitionProperty==='opacity')
   if(!fade)return mark.remove()
   const remove=()=>mark.remove()
   fade.finished.then(remove,remove)
 }
 function setMode(d,x,y){
   if(Math.max(Math.abs(x),Math.abs(y))<7)return
   clearTimeout(d.timer);clearTap()
   if(Math.abs(x)>1.24*Math.abs(y)){
     if(d.inbox&&pager()?.start(d)){
       d.mode='folder'
     }else if(d.chat&&d.chat.isConnected&&rails.start(d)){
       d.mode='rowActions'
     }else if(x>0&&(d.edge||d.plain)&&allowBack()){
       d.mode='back';d.room=d.scroll.closest('.room');d.layout=d.room.parentElement
       d.width=d.room.clientWidth
       d.layout.classList.add('revealing')
       stopEntry()
     }else if(d.b&&d.b.isConnected&&allowReply(d.mid)){
       startReply(d,x)
     }else d.mode='ignore'
   }else if(d.pick?.isConnected&&!d.wheel&&selectRange){
     d.range=selectRange(+d.pick.closest('.line').dataset.mid)
     d.mode=d.range?'range':'ignore'
   }else if(d.panel&&y>0){
     d.mode='dismiss'
   }else if(d.onArchive){
     d.mode='ignore' // The archive owns vertical drags on its row.
   }else if(d.pointer==='mouse'&&d.scroll){
     d.mode='scroll';d.top=d.scroll.scrollTop
   }else d.mode='ignore'
   if(!d.wheel){
    suppress=true
    if(d.mode!=='ignore'){
      root.classList.add('grabbing')
      try{root.setPointerCapture(d.pid)}catch{}
    }
   }
 }
 function update(d,x,y){
   if(!d.mode)setMode(d,x,y)
   if(!d.mode||d.mode==='ignore')return
   if(d.mode==='folder'){
     pager().move(d,x)
   }else if(d.mode==='rowActions'){
     if(!d.chat.isConnected)return reset()
     rails.move(d,x)
   }else if(d.mode==='range'){
     // Use the column's centre so the finger can stray sideways without
     // losing the anchor. Only the check column claims vertical touches.
     if(!d.pick.isConnected||d.pick.inert)return reset()
     const box=d.scroll.getBoundingClientRect()
     const row=document.elementFromPoint(box.left+box.width/2,d.startY+y)?.closest('.line[data-mid]')
     if(row&&d.scroll.contains(row)&&d.lastPick!==row.dataset.mid){
       d.lastPick=row.dataset.mid
       d.range.move(+d.lastPick)
     }
   }else if(d.mode==='scroll'){
     const now=performance.now(),t=now-d.last
     d.scroll.scrollTop=d.top-y
     d.velocity=.55*d.velocity+.45*(y-d.prevY)/Math.max(8,t)
     d.prevY=y;d.last=now
   }else if(d.mode==='dismiss'){
     d.delta=clamp(y,240)
     translate(d.panel,0,d.delta*.82)
     d.panel.style.opacity=String(1-.48*clamp(y/150,1))
   }else if(d.mode==='reply'){
     if(!d.b.isConnected)return reset()
     pullReply(d,x)
   }else if(d.mode==='back'){
     d.delta=clamp(x,d.width)
     translate(d.room,d.delta)
   }
 }
 function momentum(d){
   if(reduced()||performance.now()-d.last>70||Math.abs(d.velocity)<.15)return
   let v=Math.max(-2.2,Math.min(2.2,d.velocity)),last=performance.now()
   const step=now=>{
     const dt=clamp(now-last,36);last=now
     const el=d.scroll
     if(!el.isConnected||Math.abs(v)<.04)return
     const y=el.scrollTop
     el.scrollTop-=v*dt;v*=Math.exp(-dt/145)
     if(y!==el.scrollTop||dt<5)coast=requestAnimationFrame(step)
   }
   coast=requestAnimationFrame(step)
 }
 function cleanup(d){
   if(d.range)d.range.end(true)
   if(d.sw)rails.end(d,true)
   if(d.room){
     d.layout.classList.remove('revealing')
     d.room.style.transition='';d.room.style.transform=''
   }
   if(d.row)restoreReply(d)
   if(d.panel&&d.mode==='dismiss'){d.panel.style.transform='';d.panel.style.opacity='';d.panel.style.transition=''}
 }
 function stopTransition(){
   clearTimeout(settle)
   if(finishing){cleanup(finishing);finishing=null}
 }
 function release(d){
   drag=null
   clearTimeout(d.timer);clearTimeout(d.wheelTimer)
   root.classList.remove('grabbing')
   if(d.pid!=null&&root.hasPointerCapture?.(d.pid))root.releasePointerCapture(d.pid)
 }
 function reset(){
   stopScroll();clearTap();stopTransition();rails.close();pager()?.reset()
   if(drag){const d=drag;release(d);cleanup(d)}
 }
 function finish(d){
   release(d)
   if(d.wheel)wheelBlock=performance.now()+140
   if(d.mode==='folder')return pager().end(d)
   if(d.mode==='rowActions')return rails.end(d)
   if(d.mode==='range')return d.range.end(false)
   if(d.mode==='scroll')return momentum(d)
   if(d.mode==='reply'){
      cleanup(d)
      if(d.delta>=d.threshold&&d.b.isConnected&&allowReply(d.mid))reply(d.mid,!d.fired)
      return
   }
   if(d.mode!=='back'&&d.mode!=='dismiss')return
   const back=d.mode==='back'
   const done=back?(d.delta>=Math.min(106,d.width*.26)&&allowBack()):d.delta>=72
   const ms=reduced()?0:done?204:235
   const transition='transform '+ms+'ms cubic-bezier(.15,.83,.26,1)'
   d.committed=done
   finishing=d
   if(back){
     d.room.style.transition=transition
     d.room.style.transform=done?'translate3d(100%,0,0)':'translate3d(0,0,0)'
   }else{
     d.panel.style.transition=transition+', opacity '+ms+'ms ease'
     translate(d.panel,0,done?d.delta+50:0)
     d.panel.style.opacity=done?'0':'1'
   }
   settle=setTimeout(()=>{
     stopTransition()
     if(!done)return
     if(back){if(allowBack()&&d.room.isConnected)showList()}
     else if(d.panel.isConnected)closePanel()
   },ms)
 }
 function down(e){
   // A second touch must not cancel an accepted back swipe or hit the outgoing controls.
   if(finishing?.committed){
     suppress=true
     if(e.cancelable)e.preventDefault()
     e.stopImmediatePropagation()
     return
   }
   suppress=false
   stopScroll();stopTransition();pager()?.reset()
   if(drag){reset();if(!e.isPrimary)return}
   const hit=inspect(e)
   if(!hit||!e.isPrimary||e.button!==0){clearTap();return}
   if(sameTap(e,hit.b))clearTimeout(tap.timer)
   else clearTap()
   const d=drag={...hit,startX:e.clientX,startY:e.clientY,pid:e.pointerId,pointer:e.pointerType,last:performance.now(),prevY:0,velocity:0}
   if(d.b)d.timer=setTimeout(()=>{
     if(drag!==d||!d.b.isConnected)return
     suppress=true;reset();options(d.mid)
   },410)
   else if(d.chat&&d.inbox)d.timer=setTimeout(()=>{
     if(drag!==d||!d.chat.isConnected)return
     suppress=true;reset();selectRoom(d.chat)
   },410)
 }
 function move(e){
   if(!drag||drag.pid!==e.pointerId)return
   if(e.pointerType==='mouse'&&!(e.buttons&1))return reset()
   update(drag,e.clientX-drag.startX,e.clientY-drag.startY)
 }
 function wheel(e){
   stopScroll()
   if(e.ctrlKey||e.metaKey||drag&&!drag.wheel)return
   const unit=e.deltaMode===1?16:e.deltaMode===2?root.clientWidth:1
   const horizontal=e.deltaX||((e.shiftKey&&e.deltaY)||0)
   if(!drag&&(!horizontal||(!e.shiftKey&&Math.abs(horizontal)<Math.abs(e.deltaY)*1.35))){
     if(Math.abs(e.deltaY)>1)verticalUntil=performance.now()+105
     clearTap();return
   }
   if(!drag){
     if(finishing||performance.now()<Math.max(verticalUntil,wheelBlock))return
     const hit=inspect(e)
     if(!hit?.inbox&&!hit?.chat&&(!hit?.scroll?.matches('.feed')||!hit.b&&!(horizontal<0&&(hit.edge||hit.plain))))return
     drag={...hit,wheel:true,total:0,startX:e.clientX,startY:e.clientY}
   }
   if(!horizontal)return
   if(e.cancelable)e.preventDefault()
   const d=drag
   d.total-=horizontal*unit
   update(d,d.total,0)
   if(drag!==d)return
   clearTimeout(d.wheelTimer)
   d.wheelTimer=setTimeout(()=>finish(d),125)
 }
 listen(root,'pointerdown',down,{capture:true})
 listen(window,'pointermove',move,{passive:true})
 listen(window,'pointerup',e=>{
   const d=drag
   if(!d||d.pid!==e.pointerId)return
   if(d.mode==='reply'&&d.b.isConnected)pullReply(d,e.clientX-d.startX)
   if(d.mode==='range')update(d,e.clientX-d.startX,e.clientY-d.startY)
   if(drag!==d)return
   finish(d)
 })
 listen(window,'pointercancel',e=>{if(drag?.pid===e.pointerId)reset()})
 listen(root,'lostpointercapture',e=>{if(e.target===root&&drag?.pid===e.pointerId)reset()})
 listen(root,'wheel',wheel,{passive:false})
 // The synthetic mousedown after a long touch would blur the focused menu
 // item, routing Escape to the document body rather than the messenger.
 listen(root,'mousedown',e=>{if(suppress&&e.button===0&&e.cancelable)e.preventDefault()},{capture:true})
 listen(root,'click',e=>{if(suppress&&e.detail){suppress=false;e.preventDefault();e.stopImmediatePropagation()}},{capture:true})
 listen(root,'contextmenu',e=>{
   const chat=e.target.closest('.inbox>.rows .chatRow[data-action^="room:"]')
   if(!chat)return
   e.preventDefault()
   reset();selectRoom(chat)
 })
 listen(root,'dragstart',e=>{if(e.target.closest('.feed,.rows'))e.preventDefault()})
 listen(window,'blur',reset)
 listen(window,'resize',reset)
 listen(document,'visibilitychange',reset)
 listen(root,'keydown',e=>{if(e.key==='Escape'&&rails.close())e.stopImmediatePropagation()})
 signal.addEventListener('abort',reset,{once:true})
 return {reset,clicked}
}
