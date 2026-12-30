// Match the support chat's moving edge, particle timing and trajectories.
// Only a removed bubble is used. No screenshots, canvas readbacks or DOM serialization.
function wireDissolve({root,signal,reduced}){
 let cancel
 function stop(){cancel?.()}
 signal.addEventListener('abort',stop,{once:true})
 const rnd=Math.random
 function prepare(layer,lift,budget){
   const box=lift.getBoundingClientRect(),frame=layer.getBoundingClientRect()
   const w=lift.offsetWidth,h=lift.offsetHeight
   if(!w||!h||!box.width||!box.height||w*h>480000)return
   const sx=w/box.width,sy=h/box.height
   const canvas=document.createElement('canvas'),ctx=canvas.getContext('2d',{alpha:true})
   if(!ctx)return
   const pad=105,dx=w+pad+32,dy=h+pad+36
   const dpr=Math.min(2,window.devicePixelRatio||1,Math.sqrt(980000/(dx*dy)))
   canvas.width=Math.ceil(dx*dpr);canvas.height=Math.ceil(dy*dpr)
   canvas.className='messageDust'
   Object.assign(canvas.style,{width:dx+'px',height:dy+'px',left:((box.left-frame.left)*sx-pad)+'px',top:((box.top-frame.top)*sy-pad)+'px'})
   ctx.scale(dpr,dpr)
   ctx.translate(pad,pad)
   const local=r=>({x:(r.left-box.left)*sx,y:(r.top-box.top)*sy,w:r.width*sx,h:r.height*sy})
   const images=Array.from(lift.querySelectorAll('img')).filter(el=>el.complete&&el.naturalWidth&&el.offsetWidth&&el.offsetHeight).map(el=>{
     const area=local(el.getBoundingClientRect())
     const ratio=Math.min(el.naturalWidth/area.w,el.naturalHeight/area.h)
     return {...area,el,ratio}
   })
   // Approximate the ink by its line boxes. Bright grains stay near actual type and wave bars.
   const ink=[]
   for(const node of lift.querySelectorAll('.words,.quote span,.peaks i,.transcript,time,.play,.letters,.reactions')){
     if(ink.length>=96)break
     for(const r of node.getClientRects()){
       if(r.top<box.bottom&&r.width&&r.height)ink.push(local(r))
       if(ink.length>=96)break
     }
   }
   const within=(x,y,r)=>x>=r.x&&y>=r.y&&x<r.x+r.w&&y<r.y+r.h
   const style=getComputedStyle(lift)
   const start=style.getPropertyValue('--tStart').trim()||'#7853f0'
   const end=style.getPropertyValue('--tEnd').trim()||'#4a66f4'
   const colors=[start,end,style.getPropertyValue('--tGlow').trim()||start,'#fff','#ffffffdf']
   const bands=Math.max(16,Math.min(72,Math.round(h/3.3)))
   const ys=Array.from({length:bands+1},(_,i)=>i*h/bands)
   const jag=ys.map((y,i)=>Math.sin(i*1.7)*2.4+8*(rnd()-.5)+6*Math.sin(y*.075)+(y/h-.55)*17)
   const count=Math.floor(Math.min(budget,Math.max(590,Math.min(2450,w*h/7.2))))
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
       color:colors[bright?3+Math.floor(rnd()*2):Math.floor(rnd()*3)]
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
   const bubble=lift.querySelector('.bub')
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

 // Keep references to visible rows until the service replaces them. If a
 // request fails, nothing in the current layout has been touched.
 function capture(feed,ids){
   stop()
   if(!feed||reduced()||document.hidden)return
   const frame=feed.getBoundingClientRect(),items=new Map(),tops=new Map(),selected=new Set(ids)
   for(const date of feed.querySelectorAll('.day'))tops.set(date.textContent,date.getBoundingClientRect().top)
   for(const line of feed.querySelectorAll('.line[data-mid]')){
     const rect=line.getBoundingClientRect(),mid=Number(line.dataset.mid)
     if(rect.bottom<frame.top||rect.top>frame.bottom)continue
     if(!selected.has(mid)){tops.set(mid,rect.top);continue}
     const bub=line.querySelector('.bub')
     if(bub)items.set(mid,{bub,rect:bub.getBoundingClientRect(),tail:line.classList.contains('tail')})
   }
   if(items.size)return {items,tops,feed,frame}
 }
 function play(snapshot){
   if(!snapshot||reduced()||document.hidden||signal.aborted)return
   const {items,tops,feed,frame}=snapshot,room=feed.parentElement
   if(!room||!feed.isConnected)return
   const layer=document.createElement('div'),box=room.getBoundingClientRect()
   layer.className='dissolveLayer'
   layer.inert=true
   layer.setAttribute('aria-hidden','true')
   Object.assign(layer.style,{left:frame.left-box.left+'px',top:frame.top-box.top+'px',width:frame.width+'px',height:frame.height+'px'})
   const effects=[],draws=[],events=new AbortController(),scroll=feed.scrollTop
   let raf,timer
   const cleanup=cancel=()=>{
     if(cancel!==cleanup)return
     cancel=null
     events.abort();cancelAnimationFrame(raf);clearTimeout(timer)
     effects.forEach(a=>a.cancel())
     layer.remove()
   }
   const opts={passive:true,signal:events.signal}
   const ease='cubic-bezier(.21,.81,.26,1)'
   try{
     room.append(layer)
     const rows=feed.querySelectorAll('.line[data-mid],.day')
     // The new feed already has its final geometry. Dissolve only the detached
     // originals and slide surviving messages and date labels into the gap.
     for(const saved of items.values()){
       if(saved.bub.isConnected)continue
       const {rect,bub,tail}=saved
       const lift=document.createElement('div')
       lift.className='dustSource self'+(tail?' tail':'')
       Object.assign(lift.style,{left:rect.left-frame.left+'px',top:rect.top-frame.top+'px',width:rect.width+'px',height:rect.height+'px'})
       bub.querySelector('.bubbleActions')?.remove()
       for(const el of bub.querySelectorAll('[data-action],[data-seek],[data-img]')){
         for(const name of ['action','seek','img'])delete el.dataset[name]
       }
       lift.append(bub);layer.append(lift)
       const draw=prepare(layer,lift,Math.floor(5600/items.size))
       if(draw)draws.push(draw)
       else effects.push(lift.animate([{opacity:1},{opacity:0}],{duration:245,fill:'forwards'}))
     }
     if(!layer.childElementCount)return cleanup()
     const blank=feed.querySelector('.blank')
     if(blank)effects.push(blank.animate([{opacity:0},{opacity:1}],{duration:200,delay:355,fill:'backwards',easing:ease}))
     for(const line of rows){
       const prev=tops.get(line.dataset.mid?Number(line.dataset.mid):line.textContent)
       if(prev===undefined)continue
       const delta=prev-line.getBoundingClientRect().top
       if(Math.abs(delta)>.5)effects.push(line.animate([{transform:'translateY('+delta+'px)'},{transform:'none'}],
         {duration:354,delay:254,fill:'backwards',easing:ease}))
     }
     window.addEventListener('resize',cleanup,opts)
     document.addEventListener('visibilitychange',cleanup,opts)
     window.addEventListener('pagehide',cleanup,opts)
     root.addEventListener('pointerdown',cleanup,opts)
     feed.addEventListener('scroll',()=>{if(feed.scrollTop!==scroll)cleanup()},opts)
     matchMedia('(prefers-reduced-motion: reduce)').addEventListener?.('change',cleanup,opts)
     const start=performance.now()+34
     const tick=now=>{
       if(!layer.isConnected||now-start>875||document.hidden)return cleanup()
       if(now>=start)try{for(const draw of draws)draw(now-start)}catch{return cleanup()}
       raf=requestAnimationFrame(tick)
     }
     raf=requestAnimationFrame(tick)
     timer=setTimeout(cleanup,1060)
   }catch{cleanup()}
 }
 return {capture,play,stop}
}
