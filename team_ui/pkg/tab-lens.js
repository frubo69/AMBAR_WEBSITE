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
 function prepare(w,h){
   width=w;height=h
   const size=Math.round(w)+'/'+h
   if(size===key)return
   key=size;available=false
   const context=rim.getContext('2d'),texture=field.getContext('2d')
   if(!context||!texture||!map||bends.length!==2)return
   // Distances are in CSS pixels, even on high density displays.
   const W=rim.width=field.width=Math.round((w+16)*3)
   const H=rim.height=field.height=Math.round((h+12)*3)
   const ink=context.createImageData(W,H),normal=texture.createImageData(W,H)
   for(let j=0;j<H;j++)for(let i=0;i<W;i++){
     const x=(i+.5-W/2)/3,y=(j+.5-H/2)/3,r=H/6
     const dx=Math.sign(x)*Math.max(0,Math.abs(x)-(W-H)/6)
     const length=Math.hypot(dx,y),d=r-length
     if(d<0||d>12)continue
     const nx=dx/length,ny=y/length,k=(j*W+i)*4
     // Follow the inward normal. The bevel has its strongest curvature
     // just inside the perimeter, flattening out before the label.
     const slope=Math.max(0,(11.5-d)/10)**1.17
     const shift=116*Math.min(1,d/1.5)*slope*(.44+.56*Math.abs(ny))
     normal.data[k]=128-nx*shift;normal.data[k+1]=128-ny*shift
     normal.data[k+3]=255*Math.min(1,d*2,(12-d)*.27)
     const vertical=Math.abs(ny)
     const shoulder=bell((Math.abs(nx)-.34)/.28)
     const glint=bell((d-.65)/.49)*(.27+.73*vertical)
     const dark=bell((d-2.8)/2.55)*Math.pow(vertical,6)
     const inner=bell((d-5.7)/.98)*(.35+vertical*.65)
     // A narrow dispersion fringe at the turn from the flat to the arc.
     const prism=.64*shoulder*bell((d-3.1)/2.55)
     const light=glint*88+inner*36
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
 function paint(x,y,sx,sy,amount){
   if(!available||amount<.04){
     strip.style.removeProperty('filter')
     return
   }
   map.setAttribute('x',(x+.5)*width-width*sx/2)
   map.setAttribute('y',y+(1-sy)*height/2)
   map.setAttribute('width',width*sx)
   map.setAttribute('height',height*sy)
   if(amount!==previous){
     bends[0].setAttribute('scale',String(16.5*amount))
     bends[1].setAttribute('scale',String(12.5*amount))
     previous=amount
   }
   strip.style.filter='url(#'+id+')'
 }
 return {prepare,paint}
}

// A drag previews the target. Commit once on release through the original
// button, keeping all navigation guards and host callbacks in one place.
function wireTabLens({nav,signal,haptic}){
 const strip=nav.querySelector('.tabItems'),lens=nav.querySelector('.tabLens')
 const buttons=Array.from(strip.querySelectorAll('.hubTab')),last=buttons.length-1
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const opaque=matchMedia('(prefers-reduced-transparency: reduce), (prefers-contrast: more)')
 const optics=makeTabOptics(nav,lens,strip)
 const on=(el,key,fn,opts)=>el.addEventListener(key,fn,{...opts,signal})
 const clamp=(n,lo,hi)=>Math.max(lo,Math.min(hi,n))
 let active=1,position=1,lift=0,tilt=0,stretch=0,slot=1,high=1
 let drag,frame=0,block=false,dock
 const stop=()=>{cancelAnimationFrame(frame);frame=0}
 function target(index){
   buttons.forEach((b,i)=>b.classList.toggle('isTarget',i===index))
 }
 function draw(){
   const intensity=opaque.matches||reduced.matches?0:lift
   const sx=1+(16/slot+stretch)*intensity,sy=1+(12/high-stretch*.46)*intensity
   const y=tilt*intensity
   lens.style.transform='translate3d('+(position*100)+'%,'+y+'px,0) scale('+sx+','+sy+')'
   lens.style.setProperty('--lift',intensity)
   lens.style.setProperty('--shine',clamp(50+(position-1)*25+tilt*7,6,94)+'%')
   optics.paint(position,y,sx,sy,intensity)
 }
 function measure(){
   const rect=strip.getBoundingClientRect()
   if(!rect.width||!rect.height)return false
   slot=strip.clientWidth/buttons.length;high=strip.clientHeight
   if(!opaque.matches&&!reduced.matches)optics.prepare(slot,high)
   return rect
 }
 function rest(){
   stop();position=active;lift=stretch=tilt=0
   nav.classList.remove('isLifting','isTravelling')
   target(-1);draw()
 }
 function settle(travel){
   stop()
   nav.classList.remove('isLifting')
   target(-1)
   if(reduced.matches||!measure())return rest()
   nav.classList.add('isTravelling')
   const from=position,up=lift,skew=stretch,dy=tilt
   const start=performance.now(),duration=travel?405:305
   function tick(now){
     const t=clamp((now-start)/duration,0,1)
     if(t>=1)return rest()
     const spring=Math.exp(-6.3*t)*(Math.cos(6.7*t)+.94*Math.sin(6.7*t))
     position=active+(from-active)*spring
     const lower=clamp((t-(travel ? .42 : .1))/(travel ? .58 : .9),0,1)
     const rise=travel?1-Math.pow(1-Math.min(1,t/.30),3):0
     lift=(up+(1-up)*rise)*(1-lower*lower*(3-2*lower))
     stretch=skew*(1-t)**3+(travel ? .067 : 0)*Math.sin(t*2*Math.PI)*(1-t)
     tilt=dy*(1-t)**3
     draw()
     frame=requestAnimationFrame(tick)
   }
   frame=requestAnimationFrame(tick)
 }
 // On wide screens the chat column docks the entire bar to the left.
 // Carry the current silhouette across the layout change, even on reversal.
 function select(index,animate,before){
   if(drag){block=true;drop()}
   dock?.cancel()
   if(before?.width&&!reduced.matches){
     const after=nav.getBoundingClientRect()
     const dx=before.left-after.left+(before.width-after.width)/2
     if(after.width&&Math.abs(dx)>1){
       dock=nav.animate([
         {transform:'translateX(calc(-50% + '+dx+'px)) scaleX('+before.width/after.width+')'},
         {transform:'translateX(-50%)'}
       ],{duration:320,easing:'cubic-bezier(.19,.85,.25,1)'})
     }
   }
   const changed=active!==index
   active=index
   if(animate&&changed)settle(lift<.25)
   else rest()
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
   d.from=position;d.up=lift
   nav.classList.remove('isTravelling')
   nav.classList.add('isLifting')
   target(d.index)
   haptic()
   follow()
 }
 function follow(){
   const d=drag
   if(!d?.held)return
   const t=reduced.matches?1:clamp((performance.now()-d.start)/136,0,1)
   const ease=1-(1-t)**3
   position=d.moved?d.x:d.from+(d.x-d.from)*ease
   lift=d.up+(1-d.up)*ease
   tilt=d.y
   stretch=reduced.matches?0:d.speed*Math.exp(-Math.max(0,performance.now()-d.time)/75)
   draw()
   frame=t<1||stretch>.001?requestAnimationFrame(follow):0
 }
 function down(e){
   if(e.button!==0||!e.isPrimary||drag||nav.closest('[inert]'))return
   block=false
   const button=e.target.closest('.hubTab')
   if(!button)return
   const rect=measure()
   if(!rect)return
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
   d.moved=true
   const p=d.origin+dx/d.unit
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
   if(!d.held){drop();return}
   // Suppress only the compatibility click. A new press clears this flag,
   // so quick taps and keyboard activation are never held up by a timer.
   block=true
   drop()
   if(!d.outside&&d.index!==active&&!nav.closest('[inert]'))buttons[d.index].click()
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
 return {select,reset}
}
