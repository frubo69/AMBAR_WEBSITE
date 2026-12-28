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
