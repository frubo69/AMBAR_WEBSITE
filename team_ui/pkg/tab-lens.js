// A small refraction map for the raised capsule. Only the curved rim bends
// the actual tab artwork. Reuse both textures until the bar changes size.
function makeTabOptics(nav,lens,strip){
 const rim=lens.querySelector('canvas'),field=document.createElement('canvas')
 // Separate warm/cool rays slightly, then mask the result by the rim's
 // alpha. Neither the text centres nor the rest of the bar are resampled.
 const id='amt-glass-'+Math.random().toString(36).slice(2)
 const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
 svg.setAttribute('aria-hidden','true')
 svg.setAttribute('width',0);svg.setAttribute('height',0)
 svg.style.cssText='position:absolute;pointer-events:none'
 svg.innerHTML='<defs><filter id="'+id+'" color-interpolation-filters="sRGB" x="-10%" y="-30%" width="120%" height="160%" primitiveUnits="userSpaceOnUse">'+
   '<feFlood flood-color="#808080" result="flat"/><feImage preserveAspectRatio="none" result="lens"/>'+
   '<feComposite in="lens" in2="flat" operator="over" result="normal"/>'+
   '<feDisplacementMap in="SourceGraphic" in2="normal" xChannelSelector="R" yChannelSelector="G" scale="14" result="warm"/>'+
   '<feDisplacementMap in="SourceGraphic" in2="normal" xChannelSelector="R" yChannelSelector="G" scale="11" result="cool"/>'+
   '<feColorMatrix in="warm" type="matrix" values="1 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0" result="r"/>'+
   '<feColorMatrix in="cool" type="matrix" values="0 0 0 0 0  0 1 0 0 0  0 0 1 0 0  0 0 0 1 0" result="gb"/>'+
   '<feBlend mode="screen" in="r" in2="gb"/><feGaussianBlur stdDeviation=".38" result="glass"/>'+
   '<feComposite in="glass" in2="lens" operator="in" result="edge"/>'+
   '<feComposite in="SourceGraphic" in2="lens" operator="out" result="plain"/>'+
   '<feComposite in="plain" in2="edge" operator="over"/></filter></defs>'
 nav.append(svg)
 const map=svg.querySelector('feImage'),bends=svg.querySelectorAll('feDisplacementMap')
 let key='',width=0,height=0,available=false
 const bell=x=>Math.exp(-x*x)
 function prepare(w,h,relief){
   width=w;height=h
   const size=Math.round(w)+'/'+h
   if(size===key)return
   key=size;available=false
   const context=rim.getContext('2d'),texture=field.getContext('2d')
   if(!context||!texture||!map||bends.length!==2)return
   // Distances are in CSS pixels, even on high density displays.
   const W=rim.width=field.width=Math.round((w+16*relief)*3)
   const H=rim.height=field.height=Math.round((h+12*relief)*3)
   const ink=context.createImageData(W,H),normal=texture.createImageData(W,H)
   for(let j=0;j<H;j++)for(let i=0;i<W;i++){
     const x=(i+.5-W/2)/3,y=(j+.5-H/2)/3,r=H/6
     const dx=Math.sign(x)*Math.max(0,Math.abs(x)-(W-H)/6)
     const length=Math.hypot(dx,y),d=(r-length)/relief
     if(d<0||d>12)continue
     const nx=dx/length,ny=y/length,k=(j*W+i)*4
     // Follow the inward normal. The bevel has its strongest curvature
     // just inside the perimeter, flattening out before the label.
     const slope=Math.max(0,(11.5-d)/10)**1.17
     const shift=116*Math.min(1,d/1.5)*slope*(.62+.38*Math.abs(ny))
     normal.data[k]=128-nx*shift;normal.data[k+1]=128-ny*shift
     normal.data[k+3]=255*Math.min(1,d*2,(12-d)*.27)
     const vertical=Math.abs(ny)
     const shoulder=bell((Math.abs(nx)-.39)/.33)
     const glint=bell((d-.75)/.58)*(.58+.42*vertical)
     const dark=bell((d-2.8)/2.55)*Math.pow(vertical,6)
     const inner=bell((d-5.7)/1.08)*(.47+vertical*.53)
     // A narrow dispersion fringe at the turn from the flat to the arc.
     const prism=.73*shoulder*bell((d-3.1)/2.55)
     const light=glint*143+inner*45
     ink.data[k]=light+prism*123*bell((d-2)/1.3)
     ink.data[k+1]=light+prism*106*bell((d-3.35)/1.28)
     ink.data[k+2]=light+prism*154*bell((d-4.6)/1.42)
     ink.data[k+3]=255*Math.min(1,d*3)*(.62*bell((d-.9)/.95)+.84*dark+.28*inner+.4*prism+.32*bell((d-1.9)/2.2))
   }
   context.putImageData(ink,0,0)
   texture.putImageData(normal,0,0)
   // Some embedded browsers disable canvas export. Keep the drawn rim
   // and the unfiltered buttons in that case.
   try{map.setAttribute('href',field.toDataURL());available=true}catch{}
 }
 let previous
 function paint(cx,y,sx,sy,amount){
   if(!available||amount<.04){
     strip.style.removeProperty('filter')
     return
   }
   map.setAttribute('x',cx-width*sx/2)
   map.setAttribute('y',y+(1-sy)*height/2)
   map.setAttribute('width',width*sx)
   map.setAttribute('height',height*sy)
   if(amount!==previous){
     bends[0].setAttribute('scale',String(17.75*amount))
     bends[1].setAttribute('scale',String(13.5*amount))
     previous=amount
   }
   strip.style.filter='url(#'+id+')'
 }
 return {prepare,paint}
}

// A drag previews the target. Commit once on release through the original
// button, keeping all navigation guards and host callbacks in one place.
function wireTabLens({nav,signal,haptic,initial=1,scrollable=false,variable=false}){
 const strip=nav.querySelector('.tabItems'),lens=nav.querySelector('.tabLens')
 let buttons=Array.from(strip.querySelectorAll('button')),last=buttons.length-1,slots
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const opaque=matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)')
 const optics=makeTabOptics(nav,lens,strip)
 const on=(el,key,fn,opts)=>el.addEventListener(key,fn,{...opts,signal})
 const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n))
 const isDock=nav.classList.contains('hubTabs')
 let active=initial,position=initial,lift=0,press=0,tilt=0,stretch=0,slot=1,high=1,relief=1,trackWidth=0
 let drag,frame=0,block=false,dock,scrubbing=false
 const stop=()=>{cancelAnimationFrame(frame);frame=0}
 function target(index){
   buttons.forEach((b,i)=>b.classList.toggle('isTarget',i===index))
 }
 // Folders have intrinsic widths, badges and a mutable order. Sample their
 // actual slots once per gesture and interpolate both edges between neighbours.
 function span(index){
   if(!slots)return {cx:(index+.5)*slot,w:slot}
   const i=clamp(Math.floor(index),0,last),a=slots[i],b=slots[i+1]||a
   const t=index-i
   return {cx:a.cx+(b.cx-a.cx)*t,w:a.w+(b.w-a.w)*t}
 }
 function indexAt(x){
   const i=slots.findIndex(s=>x<s.cx)
   if(i<0)return last
   if(!i)return 0
   return i-1+(x-slots[i-1].cx)/(slots[i].cx-slots[i-1].cx)
 }
 function draw(){
   const intensity=opaque.matches||reduced.matches?0:lift
   const {cx,w}=span(position)
   // The leading edge stops against the inner rim. Excess travel squeezes
   // the capsule horizontally and rounds its shoulders before it settles.
   const grow=(12+w*stretch)*intensity*relief
   const gap=isDock?2.65:1.75
   const contact=intensity?Math.max(0,(w+grow)/2-Math.min(cx,trackWidth-cx)-gap):0
   const width=w+grow-Math.min(.14*w,contact*1.35)
   const center=intensity?clamp(cx,width/2-gap,trackWidth-width/2+gap):cx
   // A tap travels inside the rail. Only sustained contact can lift the
   // top and bottom above it. Keep the horizontal stops independent.
   const raised=intensity*press
   const limit=gap+raised*(isDock?5.35:3.25)
   const rise=clamp((gap*.76-stretch*high*.23)*intensity+contact*.09+raised*(isDock?5.45:3.2),0,limit)
   const y=clamp(tilt*intensity,rise-limit,limit-rise)
   nav.classList.toggle('isRaised',raised>0)
   const sx=width/w,sy=1+rise*2/high
   if(variable)lens.style.width=w+'px'
   const x=variable?(center-w/2)+'px':(position+(center-cx)/w)*100+'%'
   lens.style.transform='translate3d('+x+','+y+'px,0) scale('+sx+','+sy+')'
   lens.style.setProperty('--lift',intensity)
   lens.style.setProperty('--shine',clamp(50+(position/Math.max(1,last)-.5)*50+tilt*7,6,94)+'%')
   optics.paint(center,y,sx*w/slot,sy,intensity*relief)
 }
 function measure(){
   const rect=strip.getBoundingClientRect()
   if(!rect.width||!rect.height)return false
   if(variable){
     buttons=Array.from(strip.querySelectorAll('button'))
     last=buttons.length-1
     if(last<0)return false
     slots=buttons.map(b=>{
       const r=b.getBoundingClientRect()
       return {cx:r.left-rect.left+r.width/2,w:r.width}
     })
   }
   trackWidth=rect.width;slot=trackWidth/buttons.length;high=rect.height
   // The shorter journal and folder controls need a narrower glass rim.
   relief=Math.min(1,high/48)
   if(!opaque.matches&&!reduced.matches)optics.prepare(slot,high,relief)
   return rect
 }
 function rest(){
   stop();scrubbing=false;position=active;lift=press=stretch=tilt=0
   nav.classList.remove('isLifting','isTravelling')
   target(-1);draw()
 }
 function settle(travel){
   stop()
   nav.classList.remove('isLifting')
   target(-1)
   if(reduced.matches||!measure())return rest()
   nav.classList.add('isTravelling')
   const from=position,up=lift,pressure=press,skew=stretch,dy=tilt
   const start=performance.now(),duration=travel?466:351
   function tick(now){
     const t=clamp((now-start)/duration,0,1)
     if(t>=1)return rest()
     const spring=Math.exp(-6.3*t)*(Math.cos(6.7*t)+.94*Math.sin(6.7*t))
     position=active+(from-active)*spring
     const lower=clamp((t-(travel ? .42 : .1))/(travel ? .58 : .9),0,1)
     const rise=travel?1-Math.pow(1-Math.min(1,t/.30),3):0
     lift=(up+(1-up)*rise)*(1-lower*lower*(3-2*lower))
     stretch=skew*(1-t)**3+(travel ? .067 : 0)*Math.sin(t*2*Math.PI)*(1-t)
     press=pressure*(1-t*t*(3-2*t))
     tilt=dy*(1-t)**3
     draw()
     frame=requestAnimationFrame(tick)
   }
   frame=requestAnimationFrame(tick)
 }
 // Pulling the list slides the resting selection. Only a press on the
 // rail itself can lift the glass or apply its optical filter.
 function scrub(delta,pageAnimation){
   if(reduced.matches||drag)return
   if(!scrubbing){
     if(!measure())return
     rest()
     scrubbing=true
   }
   position=clamp(active+delta,0,last)
   draw()
   if(!pageAnimation)return
   // The page and the thumb finish together, including variable-width
   // labels. Start both animations in the same frame with identical timing.
   const pose=()=>({transform:lens.style.transform,width:lens.style.width})
   const from=pose()
   rest()
   return lens.animate([from,pose()],pageAnimation.effect.getTiming())
 }
 function restore(){
   if(scrubbing)rest()
 }
 // Only an externally mounted journal can change the dock position.
 function select(index,animate,before){
   if(drag){block=true;drop()}
   dock?.cancel()
   if(before?.width&&!reduced.matches){
     const surface=nav.closest('.hubDock')||nav
     const after=surface.getBoundingClientRect()
     const dx=before.left-after.left+(before.width-after.width)/2
     if(after.width&&Math.abs(dx)>1){
       dock=surface.animate([
         {transform:'translateX(calc(-50% + '+dx+'px)) scaleX('+before.width/after.width+')'},
         {transform:'translateX(-50%)'}
       ],{duration:320,easing:'cubic-bezier(.19,.85,.25,1)'})
     }
   }
   const changed=active!==index
   active=index
   if(animate&&changed)settle(lift<.25)
   else{if(variable)measure();rest()}
 }
 function drop(){
   if(!drag)return
   const {pid,button,timer}=drag
   drag=null;clearTimeout(timer)
   if(button.hasPointerCapture(pid))button.releasePointerCapture(pid)
 }
 function cancel(){
   if(!drag)return
   block=true;drop();settle(false)
 }
 function liftOff(d){
   if(d!==drag||d.held)return
   stop()
   d.held=true;d.start=performance.now()
   d.from=position;d.up=lift;d.press=press
   nav.classList.remove('isTravelling')
   nav.classList.add('isLifting')
   target(d.index)
   haptic()
   follow()
 }
 function follow(){
   const d=drag
   if(!d?.held)return
   const t=reduced.matches?1:clamp((performance.now()-d.start)/156,0,1)
   const ease=1-(1-t)**3
   position=d.moved?d.x:d.from+(d.x-d.from)*ease
   lift=d.up+(1-d.up)*ease
   press=d.press+(1-d.press)*ease
   tilt=d.y
   stretch=reduced.matches?0:d.speed*Math.exp(-Math.max(0,performance.now()-d.time)/75)
   draw()
   frame=t<1||stretch>.001?requestAnimationFrame(follow):0
 }
 function down(e){
   if(e.button!==0||!e.isPrimary||drag||nav.closest('[inert]'))return
   block=false
   const button=e.target.closest('button')
   if(variable&&nav.classList.contains('canScroll'))return
   const rect=measure()
   if(!rect||!buttons.includes(button))return
   const index=buttons.indexOf(button)
   const d=drag={pid:e.pointerId,button,index,startX:e.clientX,startY:e.clientY,
     unit:rect.width/buttons.length,origin:index,x:index,y:0,speed:0,time:performance.now()}
   try{button.setPointerCapture(e.pointerId)}catch{drag=null;return}
   d.timer=setTimeout(()=>liftOff(d),105)
 }
 function move(e){
   const d=drag
   if(!d||e.pointerId!==d.pid)return
   const dx=e.clientX-d.startX,dy=e.clientY-d.startY
   if(!d.moved&&Math.abs(dx)<4&&Math.abs(dy)<7)return
   if(scrollable&&!d.moved&&Math.abs(dy)>Math.abs(dx))return cancel()
   d.moved=true
   const p=slots?indexAt(slots[d.origin].cx+dx):d.origin+dx/d.unit
   const x=clamp(p,0,last),idx=Math.round(x),now=performance.now()
   const speed=Math.min(.075,Math.abs(x-d.x)*d.unit/Math.max(8,now-d.time)*.062)
   d.speed=d.speed*.35+speed*.65
   d.time=now;d.x=x+.025*Math.tanh((p-x)*4);d.y=2.1*Math.tanh(dy/34)
   d.outside=Math.abs(dy)>high+20
   if(d.index!==idx){
     d.index=idx
     if(d.held){target(idx);haptic()}
   }
   if(!d.held)liftOff(d)
   else if(!frame)frame=requestAnimationFrame(follow)
 }
 function up(e){
   if(!drag||drag.pid!==e.pointerId)return
   move(e)
   const d=drag
   if(!d||!d.held){drop();return}
   // Suppress only the compatibility click. A new press clears this flag,
   // so quick taps and keyboard activation are never held up by a timer.
   block=true
   drop()
   if(!d.outside&&(d.index!==active||variable&&!d.moved)&&!nav.closest('[inert]'))buttons[d.index].click()
   if(nav.classList.contains('isLifting'))settle(false)
 }
 const reset=()=>{dock?.cancel();if(drag){block=true;drop()}rest()}
 on(nav,'pointerdown',down)
 on(nav,'pointermove',move)
 on(nav,'pointerup',up)
 on(nav,'pointercancel',e=>{if(e.pointerId===drag?.pid)cancel()})
 on(nav,'lostpointercapture',e=>{if(e.pointerId===drag?.pid)cancel()})
 on(nav,'contextmenu',e=>e.preventDefault())
 on(nav,'click',e=>{if(block&&e.detail){e.preventDefault();e.stopPropagation()}},{capture:true})
 on(window,'blur',cancel)
 on(window,'resize',reset)
 on(document,'visibilitychange',()=>{if(document.hidden)reset()})
 on(document,'keydown',e=>{if(drag&&e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel()}},{capture:true})
 on(reduced,'change',reset)
 on(opaque,'change',reset)
 // Precompute once during an idle slice, leaving first press responsive.
 const warmup=window.requestIdleCallback?.(measure)
 signal.addEventListener('abort',()=>{
   window.cancelIdleCallback?.(warmup)
   reset()
 },{once:true})
 return {select,reset,scrub,restore}
}
