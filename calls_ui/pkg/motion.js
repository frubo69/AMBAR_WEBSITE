
function animate(el,list,duration=320,easing='cubic-bezier(.2,.8,.2,1)'){
 if(!el||reduce.matches||!el.animate)return
 return el.animate(list,{duration,easing})
}
function fly(el,a,b){
 if(!el||!a||!b.width||!a.width)return
 let dx=(a.x-b.x+(a.width-b.width)/2)/scale,dy=(a.y-b.y+(a.height-b.height)/2)/scale
 animate(el,[{transform:`translate(${dx}px,${dy}px) scale(${a.width/b.width},${a.height/b.height})`,borderRadius:'30px'},{transform:'none'}],405,'cubic-bezier(.24,.86,.21,1)')
}

let raf=0,meterVisible=true
// Reuse fixed trigonometry. Only phases and energy vary on a frame.
const N=96,tau=2*Math.PI,table=new Float32Array((N+1)*8)
for(let i=0;i<=N;i++){
 let k=i*8,t=i*tau/N
 table[k]=Math.cos(t);table[k+1]=Math.sin(t)
 table[k+2]=Math.cos(4*t);table[k+3]=Math.sin(4*t)
 table[k+4]=Math.cos(3*t);table[k+5]=Math.sin(3*t)
 table[k+6]=Math.cos(9*t);table[k+7]=Math.sin(9*t)
}
const contourColors=Array.from({length:18},(_,j)=>'rgba(246,195,120,'+(.085+(1-j/17)*.244)+')')
const resonance={id:null,energy:0,join:0}
function drawMeter(){
 cancelAnimationFrame(raf);raf=0
 const el=$('.voiceArt,.miniArt')
 if(!el||document.hidden||!meterVisible||root.querySelector('dialog[open]'))return
 const ctx=el.getContext('2d')
 if(!ctx)return
 const resting=endState
 if(resting)resting.started??=performance.now()
 const small=el.classList.contains('miniArt'),W=el.clientWidth,H=el.clientHeight
 if(!W||!H)return
 const dpr=Math.min(small?1.5:1.75,window.devicePixelRatio||1)
 const px=Math.round(W*dpr),py=Math.round(H*dpr)
 if(el.width!==px||el.height!==py){el.width=px;el.height=py}
 ctx.setTransform(dpr,0,0,dpr,px/2,py/2)
 const r=small?0:$('.portrait .avatar').offsetWidth*.5
 const halo=small?$('.audioWindow .halo'):null
 const aPath=small?null:new Path2D()
 if(aPath)for(let i=0;i<128;i++){
 const a=i*tau/128,dist=r*1.633,h=1.6+(1+Math.sin(i*2.7))*1.42
 aPath.moveTo(Math.cos(a)*dist,Math.sin(a)*dist);aPath.lineTo(Math.cos(a)*(dist+h),Math.sin(a)*(dist+h))
 }
 const incoming=call.phase==='ring'
 const tone=activeTone(),wave=shapes[tone.id]
 if(resonance.id!==call.id){resonance.id=call.id;resonance.energy=0;resonance.join=0}
 const joining=call.phase==='joining'&&resonance.join>0
 const gloss=ctx.createLinearGradient(-r*1.6,-r*1.5,r*1.55,r*1.7)
 gloss.addColorStop(0,'#ba8264');gloss.addColorStop(.24,'#ffe9b8');gloss.addColorStop(.47,'#d9965d')
 gloss.addColorStop(.66,'#ffecbd');gloss.addColorStop(1,'#c08591')
 let last=-100,energy=resonance.energy
 const pause=reduce.matches||panel==='keys'||panel==='tones'||(live()&&(call.link==='lost'||(call.muted&&call.quiet)))
 const color=call.link==='lost'?'#9b3949':!live()?'#4c4e5e':'#14674e'
 function frame(ts){
 if(!el.isConnected||document.hidden||!meterVisible)return
 const u=resting?(reduce.matches?1:Math.max(0,Math.min(1,(ts-resting.started)/720))):0
 if(!pause&&u<1)raf=requestAnimationFrame(frame)
 const delta=ts-last
 if(delta<(resting?32:15)&&u<1)return
 const stepRatio=last<0?1:Math.min(1.6,delta/33.333)
 last=ts
 let t=resting?(resting.last??resting.started*.001)+.36*(1-(1-u)**2):ts*.001
 resonance.t=t
 const talking=live()&&call.link!=='lost'
 // Fixture meters only. Native levels are fed by the media adapter.
 const mine=talking&&!call.muted?(.51+.45*Math.sin(t*3.1))*(.64+.33*Math.sin(t*13)):0
 const peer=talking&&!call.quiet?(.51+.45*Math.cos(t*2.35))*(.67+.26*Math.cos(t*16)):0
 const cycle=Math.max(0,ts-ringStart)%3000
 const step=incoming?cycle/tone.ms*wave.length:0
 const index=step|0,fraction=step-index
 const env=incoming&&step<wave.length?((wave[index]||0)*(1-fraction)+(wave[index+1]||0)*fraction)/92:0
 const mix=resting?(resting.mix||0)*(1-u)**2:reduce.matches?(incoming?1:0):incoming?1:joining?Math.max(0,1-(ts-resonance.join)/540):0
 const goal=live()?Math.max(peer,mine*.72):incoming?.075+env*.925:joining?.12:(.5+.5*Math.sin(t*3))
 const blend=goal>energy?.58:incoming?.14:.19
 energy+=(goal-energy)*(1-Math.pow(1-blend,stepRatio))
 if(resting)energy=.14+((resting.energy??.64)-.14)*(1-u)**3
 if(reduce.matches&&incoming)energy=.49
 resonance.energy=energy
 ctx.clearRect(-W/2-1,-H/2-1,W+2,H+2)
 if(small){
 if(halo)halo.style.transform='scale('+(1+.125*energy)+')'
 for(let layer=0;layer<3;layer++){
 const amp=1.3+energy*3.5
 ctx.beginPath();ctx.moveTo(-W/2,-H/2)
 for(let i=0;i<=66;i++){
 const x=i/66,y=amp*(Math.sin(t*2.9+x*8+layer*2)*.74+Math.cos(x*13-t*2+layer)*.39)+mine*Math.sin(t*6+x*11)*2+peer*Math.sin(x*20-t*6+layer*.6)*1.3
 ctx.lineTo((x-.5)*W,y+(2-layer)*2.1-1)
 }
 ctx.lineTo(W/2,-H/2);ctx.closePath();ctx.globalAlpha=[.25,.45,1][layer];ctx.fillStyle=color;ctx.fill()
 }
 ctx.globalAlpha=1;return
 }
 if(mix>0){
   // Glass-like interference at the rim. Coordinates reuse the unit-circle table.
   ctx.strokeStyle=gloss
   const extent=Math.min(2.25,Math.min(W,H)/r*.48)
   for(let j=0;j<16;j++){
     let u=j/15,phase=t*1.7+u*4.3
     let a=Math.sin(phase),b=Math.cos(phase),c=Math.sin(t*.86-u*2.7),d=Math.cos(t*.86-u*2.7)
     const vib=energy*(.07+.037*Math.cos(23*t+u*2)),shell=1.48+u*.36+energy*.124
     ctx.beginPath()
     for(let k=0;k<table.length;k+=8){
       const r0=shell+(.126+vib)*(table[k+4]*a+table[k+5]*b)+(.098+.26*vib)*(table[k+2]*c-table[k+3]*d)
       const dist=r*(1.15+(Math.min(2.24,r0)-1.15)*(extent-1.15)/1.10)
       ctx.lineTo(table[k]*dist,table[k+1]*dist)
     }
     ctx.closePath();ctx.lineWidth=j%7===0?1:.69;ctx.globalAlpha=(.135+.15*energy+.09*Math.sin(u*Math.PI))*mix;ctx.stroke()
   }
   ctx.globalAlpha=1
 }
 const a=.028+energy*.105,b=.048+energy*.072
 for(let j=0;j<18;j++){
 let q=j/17,m=t*1.25+q*3.2,n=-t*.85-q*4,o=-q*3+t*1.1
 const a1=a*Math.sin(m),a2=a*Math.cos(m),b1=b*Math.sin(n),b2=b*Math.cos(n),c1=.022*Math.cos(o),c2=-.022*Math.sin(o),s=1.09+.42*q
 ctx.beginPath()
 for(let k=0;k<table.length;k+=8){
 const rad=r*(s+table[k+2]*a1+table[k+3]*a2+table[k+4]*b1+table[k+5]*b2+table[k+6]*c1+table[k+7]*c2)
 ctx.lineTo(table[k]*rad,table[k+1]*rad)
 }
 ctx.closePath();ctx.lineWidth=j%8===0?1.1:.68
 if(mix<1){ctx.strokeStyle=contourColors[j];ctx.globalAlpha=1-mix;ctx.stroke()}
 if(mix>0){ctx.strokeStyle=gloss;ctx.globalAlpha=(.36-.18*q+.12*energy)*mix;ctx.stroke()}
 }
 ctx.strokeStyle='#e3b985';ctx.globalAlpha=.16+.18*energy+.22*mix;ctx.lineWidth=.85;ctx.stroke(aPath);ctx.globalAlpha=1
 }
 frame(performance.now())
}
if('IntersectionObserver' in window)new IntersectionObserver(items=>{
 const v=items.at(-1)?.isIntersecting
 if(v!==meterVisible){meterVisible=v;drawMeter();if(panel==='tones')paintWave()}
}).observe(stage)
function applyMotionSetting(event){
 reduce.matches=event.matches
 if(reduce.matches){
   for(const a of dev.getAnimations({subtree:true})){
     if(a.effect?.getTiming().iterations===Infinity)continue
     try{a.finish()}catch{}
   }
 }
 drawMeter()
 if(panel==='tones')paintWave()
}
if(motionQuery.addEventListener)motionQuery.addEventListener('change',applyMotionSetting)
else motionQuery.addListener?.(applyMotionSetting)

let gesture=null
root.addEventListener('pointerdown',e=>{
 if(e.button!==0||!e.isPrimary||gesture&&gesture.id!==e.pointerId&&gesture.el?.isConnected)return
 let src=e.target.closest('button'),el=e.target.closest('.floatpip,.tinyvideo,.grab'),kind=el?el.classList.contains('grab')?'answer':'pip':!src&&e.target.closest('.full:not(.finished)')&&call.phase!=='ring'?'fold':e.target.closest('.detail')&&!tablet&&e.clientX-bg.getBoundingClientRect().left<30?'back':null
 if(kind==='fold')el=e.target.closest('.full')
 if(kind==='back'){if(src||profileClosing)kind=null;else el=e.target.closest('.detail')}
 if(src?.matches('.lightKey')){kind='light';el=src}
 const simple=e.target.closest('.keyslayer')
 if(simple&&!e.target.closest('input')){
   kind='closeGlass'
   el=e.target.closest('.sheet,.scrim')
 }
 const group=src?.closest('.dock,.segments')
 if(group){el=src;kind='tab'}
 if(!kind&&!src)return
 gesture={x:e.clientX,y:e.clientY,id:e.pointerId,el,kind,src}
 if(kind==='back'){gesture.rail=$('.rail');gesture.width=el.offsetWidth;gesture.began=performance.now()}
 if(kind==='answer'){
   el.getAnimations().filter(a=>!a.animationName).forEach(a=>a.cancel())
   gesture.track=el.parentElement;gesture.run=Math.max(1,gesture.track.clientWidth-el.offsetWidth-el.offsetLeft*2)
   gesture.track.classList.add('engaged')
 }
 if(kind==='light')grabLight(gesture)
 if(group){
   const lens=group.querySelector('i'),b=group.getBoundingClientRect()
   const points=Array.from(group.querySelectorAll('button'),v=>v.getBoundingClientRect()).map(r=>r.x+r.width/2)
   gesture.slide={group,lens,b,points,at:group.querySelector('button').classList.contains('chosen')?0:1}
 }
 if(el)el.setPointerCapture(e.pointerId)
 if(src&&(src.classList.contains('person')||src.classList.contains('dialnow'))&&role==='star'&&src.dataset.a.startsWith('dial:')){
 holdTimer=setTimeout(()=>{if(!gesture)return;gesture=null;quietUntil=performance.now()+700;haptic('medium')
 if(src.classList.contains('dialnow'))openPanel('quick',src)
 else{
   const id=+src.dataset.a.split(':')[1]
   if(C.canVideo(role,people[id]))start(id,true)
   else if(quick===id)openPanel('quick',src)
   else mountProfile(id,src)
   remember()
 }},500)
 }
})
root.addEventListener('pointermove',e=>{
 const g=gesture
 if(!g||e.pointerId!==g.id)return
 let dx=(e.clientX-g.x)/scale,dy=(e.clientY-g.y)/scale
 if(Math.hypot(dx,dy)>7)clearTimeout(holdTimer)
 if(!g.kind)return
 if(g.kind==='back'){if(g.drag||dx>Math.abs(dy))slideContact(g,dx);return}
 if(g.kind==='light'){moveLight(g,dy);return}
 if(g.kind==='closeGlass'&&!reduce.matches&&$('.sheet')&&dy>0){
   $('.sheet').style.translate='0 '+Math.min(38,dy*.35)+'px'
 }
 if(g.kind==='tab'&&Math.abs(dx)>5&&Math.abs(dx)>Math.abs(dy)){
   const {lens,b,at,points}=g.slide
   const value=Math.max(0,Math.min(1,(e.clientX-points[0])/(points[1]-points[0])))
   g.drag=true
   if(!reduce.matches){
     lens.getAnimations().forEach(a=>a.cancel())
     lens.style.transform='translateX('+((value-at)*(points[1]-points[0])/scale)+'px) scale(1.055,1.02)'
   }
 }
 if(g.kind==='answer'){
   previewSlide(g,dx)
 }
 if(g.kind==='pip'){
   g.el.style.transform='translate('+dx+'px,'+dy+'px)'
 }
 if(g.kind==='fold'&&dy>4&&$('.full'))$('.full').style.transform='translateY('+Math.min(135,dy*.64)+'px) scale('+(1-Math.min(.12,dy/1200))+')'
})
function previewSlide(g,dx){
 if(!g.el?.isConnected)return
 const prev=g.ratio||0
 g.ratio=Math.max(0,Math.min(dx/g.run,1))
 if(g.ratio>.72&&prev<=.72)haptic('selection')
 g.el.style.transform='translateX('+g.ratio*g.run+'px)'
 g.track.style.setProperty('--swipe',g.ratio)
 g.el.previousElementSibling.style.opacity=Math.max(0,1-g.ratio*2.35)
}
function release(e){
 clearTimeout(holdTimer)
 const g=gesture;if(!g||g.id!==e.pointerId)return;gesture=null;if(!g.kind||!g.el?.isConnected)return
 const cancel=e.type==='pointercancel',dx=(e.clientX-g.x)/scale,dy=(e.clientY-g.y)/scale
 const moved=Math.abs(dx)+Math.abs(dy)>7
 if(g.kind==='light'){
   clearTimeout(lightHold)
   if(g.tracking&&!cancel&&g.el?.isConnected)moveLight(g,dy)
   if(g.tracking||cancel){
     g.el.suppressUntil=performance.now()+360
     if(g.el.isConnected)releaseLight(cancel)
   }
   return
 }
 if(g.kind==='closeGlass'){
   const wrap=$('.sheet')
   if(!g.el?.isConnected||!wrap)return
   const old=wrap.style.translate
   wrap.style.translate=''
   if(!cancel&&dy>40&&dy>Math.abs(dx)){
     quietUntil=performance.now()+180
     if(old)animate(wrap,[{translate:old},{translate:'0 0'}],panel==='keys'?285:155)
     dismissPanel()
   }else if(old)animate(wrap,[{translate:old},{translate:'0 0'}],190)
   return
 }
 if(g.kind==='tab'){
   if(!g.drag||!g.el.isConnected)return
   const {group,lens,b,at,points}=g.slide
   const next=cancel||Math.abs(dy)>44?at:+(e.clientX>(points[0]+points[1])/2)
   quietUntil=performance.now()+140
   if(at===next){const t=lens.style.transform;lens.style.transform='';if(t)animate(lens,[{transform:t},{transform:'none'}],230)}
   else {const button=group.querySelectorAll('button')[next];click(button.dataset.a,button);remember()}
   return
 }
 if(moved||cancel)quietUntil=performance.now()+230
 if(g.kind==='answer'){
 if(!g.el.isConnected)return
 if(!cancel)previewSlide(g,dx)
 g.track.classList.remove('engaged')
 if(g.ratio>.72&&!cancel&&Math.abs(dy)<g.run*.58){accept();remember()}
 else {
  const pos=g.el.style.transform
  g.el.style.transform='';g.el.previousElementSibling.style.opacity=1
  g.track.style.setProperty('--swipe',0)
  if(g.ratio)animate(g.el,[{transform:pos},{transform:'none'}],275)
 }
 }else if(g.kind==='pip'){
 const b=g.el.getBoundingClientRect(),r=g.el.parentElement.getBoundingClientRect()
 const loc=(b.top+b.height/2<r.top+r.height/2?'t':'b')+(b.left+b.width/2<r.left+r.width/2?'l':'r')
 if(!cancel&&moved){if(g.el.classList.contains('tinyvideo'))pipCorner=loc;else corner=loc}
 g.el.style.transform='';g.el.className=g.el.className.replace(/ (tr|tl|br|bl)$/,' '+(g.el.classList.contains('tinyvideo')?pipCorner:corner))
 if(moved)fly(g.el,b,g.el.getBoundingClientRect())
 }else if(g.kind==='fold'){
 const f=$('.full')
 if(!f)return
 if(!cancel&&dy>72&&dy>Math.abs(dx))toggleMini(true)
 else{animate(f,[{transform:f.style.transform||'none'},{transform:'none'}],220);f.style.transform=''}
 }else if(g.kind==='back')finishContactSwipe(g,dx,dy,cancel)
}
root.addEventListener('pointerup',release)
root.addEventListener('pointercancel',release)
let refreshMode=()=>{}
function geometry(){
 const visible=root.clientWidth||440,w=tablet?tablet===1?1408:880:Math.min(440,visible)
 const maxH=INLINE?Math.min(894,Math.round(w*2.17)):host||visible<580?Math.round(window.innerHeight-101):Math.min(956,window.innerHeight-132)
 const h=tablet?tablet===1?880:1408:Math.max(INLINE?640:host||visible<580?390:690,maxH)
 scale=tablet?Math.min(1,visible/w,(INLINE?940:Math.max(740,window.innerHeight-120))/h):1
 const holder=$('.holder')
 holder.style.height=Math.round(h*scale)+'px';holder.style.width=Math.round(w*scale)+'px'
 const glass=$('.glassbox')
 glass.style.cssText='width:'+w+'px;height:'+h+'px;transform:scale('+scale+')'
 dev.className='device '+(tablet?'tablet ':'')+(host?'hosted ':platform+' ')+(h<708?'short ':'')+(w<370?'narrow ':'')
 dev.classList.toggle('incall',!!(call.id||endState)&&!call.mini)
 $('.system').innerHTML=host?'':platform==='tg'?'<span>‹ Закрыть</span><small>Telegram</small><span>•••</span>':`<b>9:41</b><div>${sign()}${icon('Wifi',16)}${icon('BatteryFull',21)}</div>`
 drawMeter()
 if(panel==='tones')paintWave()
}

