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
