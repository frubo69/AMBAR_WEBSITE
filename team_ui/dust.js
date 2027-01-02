// ── пыль: удалённое сообщение рассыпается ──
// Как в телеграме. Сообщение с первого кадра разбито на пылинки в одну точку — пока они лежат на местах, разницы не видно. Слева
// направо, неровным размытым краем, они срываются: округляются, расходятся, всплывают в потоках воздуха, стираются до одного
// пикселя и ещё с секунду поблёскивают. Считает и рисует это видеокарта; номер пылинки — всё, что ей надо знать.
const DUST={
 cell:1,most:160000,                       // пылинка — одна точка; на очень большом сообщении крупнее, чтобы их было не больше
 life:2.85,                                // секунд до последней искры
 slide:400,   // за сколько смыкаются соседи: той же пружиной, что встаёт пришедшее
 lead:.23,                                 // пока сообщение из меню летело домой, пыль под ним уже шла
 air:{n:64,side:240,top:60},               // поле ветра: сколько клеток, сколько точек в стороне, самый быстрый
 far:1800                                  // выше этого сообщение не рассыпается, а гаснет
}
const DUST_MOVE=`#version 300 es
precision highp float;precision highp int;
uniform vec2 uView,uAt,uSize,uGrid,uLuck;
uniform float uCell,uScale,uTime;
uniform sampler2D uShot,uAir;
out vec2 vHome;
out float vBig,vRound,vShow,vShine,vGlow,vEdge;
const float SWEEP=.444,RAMP=.356;
uint stir(uint v){uint s=v*747796405u+2891336453u;uint w=((s>>((s>>28u)+4u))^s)*277803737u;return (w>>22u)^w;}
float luck(uint id,uint n){return float(stir(id+stir(n)))/4294967296.;}
float knot(ivec2 c){return luck(uint(c.x&2047)+uint(c.y&2047)*2048u,77u)*2.-1.;}
float wave(vec2 p){
 vec2 c=floor(p),f=p-c;ivec2 i=ivec2(c);f=f*f*(3.-2.*f);
 return mix(mix(knot(i),knot(i+ivec2(1,0)),f.x),mix(knot(i+ivec2(0,1)),knot(i+ivec2(1,1)),f.x),f.y);
}
// Струи поднимаются вместе с пылью и понемногу слабеют.
vec2 air(vec2 p,float t){return (textureLod(uAir,(p+uLuck*240.+vec2(0.,12.*t))/240.,0.).xy*2.-1.)*60.*exp(-.2*t);}
void main(){
 uint id=uint(gl_VertexID);int wide=int(uGrid.x);
 vec2 cell=vec2(float(gl_VertexID%wide),float(gl_VertexID/wide)),home=(cell+.5)*uCell;
 gl_Position=vec4(-2.,-2.,0.,1.);gl_PointSize=1.;
 vHome=cell;vBig=1.;vRound=vShow=vShine=vGlow=vEdge=0.;
 float solid=0.;
 for(int i=0;i<4;i++)solid=max(solid,textureLod(uShot,(home+(vec2(float(i&1),float(i>>1))-.5)*uCell*.66)/uSize,0.).a);
 if(solid<.02)return;
 // Когда сорвётся: чем правее, тем позже; край ведёт волнами, и часть пылинок уходит раньше него.
 float edge=.5*home.x/uSize.x+.2*clamp(.5+.36*(wave(home/22.)+.5*wave(home/9.+31.)),0.,1.)+.3*luck(id,6u);
 float q=uTime-SWEEP*edge;
 float age=q<=0.?0.:q<RAMP?q*q/RAMP:2.*q-RAMP;                      // своё время пылинки: разгоняется и идёт вдвое быстрее часов
 float life=2.+1.8*smoothstep(-.72,.72,wave(home/14.)+.5*wave(home/6.+17.))+.3*luck(id,11u);   // соседи гаснут вместе, клочьями
 if(age>=life)return;
 float loose=q<0.?pow(max(0.,1.+q/.04),2.):1.-smoothstep(0.,.3,q/RAMP);                         // дрожит, перед тем как сорваться
 vec2 jolt=.4*loose*vec2(sin(uTime*69.+luck(id,1u)*6.283),sin(uTime*83.+luck(id,2u)*6.283));
 vec2 p=home;
 if(age>0.){
  float turn=luck(id,3u)*6.283,ds=age/10.,clock=2.*uTime-age,light=.85+.3*luck(id,5u);
  vec2 kick=(15.+20.*luck(id,4u))*vec2(cos(turn),sin(turn));
  for(int i=0;i<10;i++){
   float s=(float(i)+.5)*ds,e=exp(-1.5*s);
   p+=(kick*e-vec2(0.,40.)*(1.-e)+air(p+uAt,clock+s)*light*min(1.,s*4.))*mix(.35,1.,smoothstep(1.6,2.3,life-s))*ds;
  }
 }
 float loosed=smoothstep(0.,.25,age);
 float big=(.6+1.2*pow(luck(id,12u),2.2))*1.13,wear=clamp((age-.1-.3*luck(id,13u))/(.5+.8*luck(id,14u)),0.,1.),worn=1.-(1.-wear)*(1.-wear);
 float size=mix(uCell,mix(big*uCell,1./uScale,worn),loosed),last=smoothstep(0.,.3,life-age);
 // Стёрлась до пикселя — мерцает: шесть раз в секунду, каждая по-своему, и лишь одна из десяти ярко.
 float beat=age*12.+luck(id,8u),spark=luck(id,1000u+uint(beat)),rise=sin(fract(beat)*3.1416);
 float shine=loosed*smoothstep(.85,1.,worn)*(.12+.88*pow(luck(id,7u),4.))*mix(.15,spark>.45?.6+.4*spark:.15,rise*rise)*last;
 float glow=shine*smoothstep(.45,.85,shine),side=max(size,4.*glow);
 vec2 at=(uAt+p+jolt)/uView*2.-1.;
 gl_Position=vec4(at.x,-at.y,0.,1.);gl_PointSize=side*uScale;
 vBig=size/side;vRound=loosed*smoothstep(.5,1.,size);vShow=last;vShine=shine;vGlow=glow;vEdge=2./(side*uScale);
}`
const DUST_INK=`#version 300 es
precision highp float;
uniform sampler2D uShot;uniform vec2 uSize;uniform float uCell;
in vec2 vHome;in float vBig,vRound,vShow,vShine,vGlow,vEdge;
out vec4 ink;
void main(){
 vec2 l=gl_PointCoord*2.-1.;
 vec4 c=texture(uShot,(vHome+.5+clamp(l/vBig,-1.,1.)*.5)*uCell/uSize);
 float far=mix(max(abs(l.x),abs(l.y)),length(l),vRound);
 vec4 k=c*vShow*(vRound>0.||vBig<1.?clamp((vBig-far)/vEdge+.5,0.,1.):1.);
 if(vShine>0.){
  vec3 tint=mix(c.rgb/max(c.a,.001),vec3(1.,.98,.94),.8);
  k.rgb=mix(k.rgb,tint*k.a,min(1.,vShine*2.));
  float halo=exp(-dot(l,l)*6.)*.75*vGlow*(1.-vBig)*c.a;
  k+=vec4(halo*tint,halo*.7)*(1.-k.a);
 }
 ink=k;
}`

// Ветер: десятки коротких струй вверх и в стороны. Каждая тянет воздух за собой и отпускает его по бокам, поэтому пыль закручивается,
// но нигде не сбивается в комки. Плитка замкнута: правый край продолжает левый.
function dustAir(){
 const {n,side,top}=DUST.air,out=new Uint8Array(n*n*2),jets=[]
 for(let i=Math.round(side*side/700);i;i--){
  const turn=-Math.PI/2+(Math.random()*2-1)*Math.PI*.3
  jets.push({x:Math.random()*side,y:Math.random()*side,cx:Math.cos(turn),cy:Math.sin(turn),f:22+34*Math.random(),r:(10+8*Math.random())**2})
 }
 const wrap=d=>d-side*Math.round(d/side),byte=v=>Math.round(Math.min(1,Math.max(-1,v/top))*127.5+127.5)
 for(let j=0;j<n;j++)for(let i=0;i<n;i++){
  let u=0,v=0
  for(const t of jets){
   const x=wrap((i+.5)*side/n-t.x),y=wrap((j+.5)*side/n-t.y),d=x*x+y*y+.01,e=Math.exp(-d/t.r),h=t.r*(1-e)/(2*d),k=(x*t.cx+y*t.cy)*(e-2*h)/d
   u+=t.f*(t.cx*(e-h)-k*x);v+=t.f*(t.cy*(e-h)-k*y)
  }
  out[(j*n+i)*2]=byte(u);out[(j*n+i)*2+1]=byte(v)
 }
 return out
}

// На сколько съехала каждая строка. Кого не было на экране, едет вместе с соседними — иначе встал бы поверх них.
function dustShift(rows,tops){
 const list=[...rows].map(row=>{
  const was=tops.get(row.dataset.mid||row.textContent)
  return [row,was===undefined?null:was-row.getBoundingClientRect().top]
 })
 let near=list.find(x=>x[1]!==null)?.[1]??0
 for(const x of list)x[1]===null?x[1]=near:near=x[1]
 return list
}

// Сцена — всё, что касается видеокарты. Живёт в отдельном потоке: страница может задуматься, а пыль не замрёт. Ей говорят: size —
// какой холст, put — поставить снимок, go — рассыпать, stop — бросить всё. Она отвечает: shown — снимок уже на экране, gone —
// последняя искра погасла, none — рисовать нечем, lost — видеокарту у неё забрали.
function dustStage(canvas,tell){
 const gl=canvas.getContext('webgl2',{antialias:false,depth:false,stencil:false}),program=gl?.createProgram()
 for(const [kind,text] of gl?[[gl.VERTEX_SHADER,DUST_MOVE],[gl.FRAGMENT_SHADER,DUST_INK]]:[]){
  const part=gl.createShader(kind)
  gl.shaderSource(part,text);gl.compileShader(part);gl.attachShader(program,part)
 }
 gl?.linkProgram(program)
 if(!gl?.getProgramParameter(program,gl.LINK_STATUS))return void tell({none:true})
 canvas.addEventListener('webglcontextlost',()=>tell({lost:true}),{once:true})
 const at=Object.fromEntries(['View','At','Size','Grid','Luck','Cell','Scale','Time','Shot','Air'].map(name=>[name,gl.getUniformLocation(program,'u'+name)]))
 const texture=wrap=>{
  const t=gl.createTexture()
  gl.bindTexture(gl.TEXTURE_2D,t)
  for(const [name,value] of [[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,wrap],[gl.TEXTURE_WRAP_T,wrap]])gl.texParameteri(gl.TEXTURE_2D,name,value)
  return t
 }
 const next=fn=>typeof requestAnimationFrame==='function'?requestAnimationFrame(fn):setTimeout(fn,16)
 let runs=[],loop=0,view=[1,1],scale=1
 gl.useProgram(program)
 gl.activeTexture(gl.TEXTURE1);texture(gl.REPEAT)
 gl.texImage2D(gl.TEXTURE_2D,0,gl.RG8,DUST.air.n,DUST.air.n,0,gl.RG,gl.UNSIGNED_BYTE,dustAir())
 gl.activeTexture(gl.TEXTURE0)
 gl.uniform1i(at.Shot,0);gl.uniform1i(at.Air,1)
 gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.clearColor(0,0,0,0)
 gl.drawArrays(gl.POINTS,0,1)                                      // мимо холста: после первой точки видеокарте уже нечего готовить
 function step(){
  loop=0
  const now=performance.now()
  runs=runs.filter(run=>{
   const isOver=now-run.start>DUST.life*1000
   if(isOver){gl.deleteTexture(run.texture);tell({gone:run.id})}
   return !isOver
  })
  if(!runs.length){canvas.width=canvas.height=1;return}             // память под холст не держим
  gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.COLOR_BUFFER_BIT)
  gl.uniform2fv(at.View,view);gl.uniform1f(at.Scale,scale)
  for(const run of runs){
   if(run.isHeld&&run.start===undefined)continue
   gl.bindTexture(gl.TEXTURE_2D,run.texture)
   gl.uniform2f(at.At,run.left,run.top);gl.uniform2f(at.Size,run.width,run.height)
   gl.uniform2fv(at.Grid,run.grid);gl.uniform2fv(at.Luck,run.luck)
   gl.uniform1f(at.Cell,run.cell);gl.uniform1f(at.Time,run.start===undefined?0:(now-run.start)/1000)
   gl.drawArrays(gl.POINTS,0,run.grid[0]*run.grid[1])
   run.frames=(run.frames||0)+1
   if(run.frames===2)tell({shown:run.id})                          // первый кадр к этому времени точно на экране
  }
  loop=next(step)
 }
 return m=>{
  if(m.stop){for(const run of runs)gl.deleteTexture(run.texture);runs=[]}
  if(m.size){view=m.size;scale=m.scale;canvas.width=Math.round(view[0]*scale);canvas.height=Math.round(view[1]*scale)}
  if(m.put){
   const {shot,...run}=m.put,cell=Math.max(DUST.cell,Math.ceil(Math.sqrt(run.width*run.height/DUST.most)*scale)/scale)
   Object.assign(run,{texture:texture(gl.CLAMP_TO_EDGE),cell,grid:[Math.ceil(run.width/cell),Math.ceil(run.height/cell)],luck:[Math.random(),Math.random()]})
   gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL,true)
   gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,shot)
   shot.close?.();runs.push(run)
  }
  if(m.go)for(const run of runs)if(m.go.includes(run.id))run.start=performance.now()-m.lead*1000
  if(runs.length)loop||=next(step)
 }
}

function wireDissolve({signal,reduced}){
 let stage=null,layer=null,count=0,wait=0
 const runs=new Map()                                              // что сейчас рассыпается, по номерам
 signal.addEventListener('abort',()=>{clearTimeout(wait);stop();stage?.end();stage=null},{once:true})
 document.addEventListener('visibilitychange',()=>document.hidden?stop():soon(),{signal})
 function warm(){if(!stage&&!signal.aborted&&!reduced())stage=build(true)}
 // Готовим заранее, когда чат уже стоит: собеседник удаляет без предупреждения, а сцена собирается не мгновенно.
 function soon(){clearTimeout(wait);if(!stage)wait=setTimeout(()=>{if(!document.hidden)warm()},1200)}
 function build(isFar){
  const canvas=document.createElement('canvas'),it={canvas,isFar}
  const hear=m=>{
   if(stage!==it&&stage)return
   const run=runs.get(m.shown||m.gone)
   if(m.shown)run&&uncover(run)
   else if(m.gone)run&&forget(run)
   else if(m.lost){stop();it.end();stage=null;soon()}                // приложение долго пролежало свёрнутым: соберём сцену заново
   else refuse()
  }
  // Не вышло в отдельном потоке — пробуем в самой странице; не вышло и тут — снимки просто гаснут.
  const refuse=()=>{
   it.end()
   stage=isFar?build(false):{canvas,say(){},end(){},isBlind:true}
   if(layer){stage.canvas.style.cssText=canvas.style.cssText;canvas.replaceWith(stage.canvas);stage.say({size:layer.size,scale:layer.scale})}
   for(const run of runs.values())if(!run.isShown){run.isPut=false;put(run)}else forget(run)
  }
  it.end=()=>{}
  try{
   if(!isFar)throw 0
   const text='"use strict";const DUST='+JSON.stringify(DUST)+',DUST_MOVE='+JSON.stringify(DUST_MOVE)+',DUST_INK='+JSON.stringify(DUST_INK)+';'+dustAir+'\n'+dustStage+
    '\nlet act;onmessage=({data})=>{if(data.canvas)act=dustStage(data.canvas,m=>postMessage(m));else act?.(data)}'
   const url=URL.createObjectURL(new Blob([text],{type:'text/javascript'})),worker=new Worker(url),far=canvas.transferControlToOffscreen()
   worker.onmessage=e=>hear(e.data);worker.onerror=e=>{e.preventDefault();hear({none:true})}
   worker.postMessage({canvas:far},[far])
   it.say=(m,parts)=>worker.postMessage(m,parts||[])
   it.end=()=>{worker.onmessage=worker.onerror=null;worker.terminate();URL.revokeObjectURL(url)}
  }catch{
   if(isFar)return build(false)
   let isNone=false
   const act=dustStage(canvas,m=>m.none?isNone=true:hear(m))
   if(isNone)return {canvas,say(){},end(){},isBlind:true}
   it.say=act;it.end=()=>act({stop:true})
  }
  return it
 }
 // Снимок одного сообщения и место для него — в точках ленты. Поднятое в меню снимаем целиком и там, где оно сейчас, а место
 // у него в ленте: x и y — насколько до него не долетело.
 function shoot(bub,frame,held){
  const all=[bub,...bub.querySelectorAll('.react,.orb>.roundFrame>:is(small,.letters),.orb>:is(time,.quote,.forwarded)')].map(el=>el.getBoundingClientRect()),{x=0,y=0}=held||{},far=held?Infinity:80
  const edge=(how,side)=>Math[how](...all.map(r=>r[side]))             // реакции под фото и подписи кружка стоят за краем
  const left=Math.floor(edge('min','left')+x-frame.left)-8,width=Math.ceil(edge('max','right')+x-frame.left)+8-left
  const top=Math.max(-far,Math.floor(all[0].top+y-frame.top)-2),height=Math.min(frame.height+far,Math.ceil(edge('max','bottom')+y-frame.top)+2)-top
  const box={left:left+frame.left-x,top:top+frame.top-y,width,height}
  if(width>0&&height>0&&all[0].height<=DUST.far)return {bub,held,left,top,width,height,box,sheet:printOf(bub,box,sharp())}
 }
 const sharp=()=>Math.min(3,Math.max(1,Math.round(devicePixelRatio||1)))
 // Пока строки ещё стоят: снимаем удаляемые, запоминаем места остальных. held — сообщение, поднятое в меню (menu.js, farewell).
 function capture(feed,ids,held){
  if(!feed?.isConnected||signal.aborted||reduced()||document.hidden)return void held?.clear()
  warm()
  const frame=feed.getBoundingClientRect(),tops=new Map(),picked=new Set(ids.map(String)),items=[]
  for(const day of feed.querySelectorAll('.day'))tops.set(day.textContent,day.getBoundingClientRect().top)
  for(const row of feed.querySelectorAll('.line[data-mid]')){
   const r=row.getBoundingClientRect(),isHeld=held?.row===row,isSeen=r.bottom>=frame.top&&r.top<=frame.bottom
   if(!picked.has(row.dataset.mid)){if(isSeen)tops.set(row.dataset.mid,r.top);continue}
   const item=(isSeen||isHeld)&&shoot(isHeld?held.body:row.querySelector('.bub'),frame,isHeld?held:null)
   if(item)items.push(item)
  }
  const landed=held?.fly(items.find(x=>x.held))                     // дальше летит снимок: строки сейчас не станет
  return {items,tops,feed,frame,held,landed}
 }
 // Строки уже новые: соседи съезжаются, а снятое рассыпается на прежних местах. Поднятое в меню сперва долетает.
 function play(shot){
  if(!shot)return
  const {items,tops,feed,frame,held,landed}=shot
  if(signal.aborted||document.hidden||!feed.isConnected)return held?.clear()
  for(const [row,by] of dustShift(feed.querySelectorAll('.line[data-mid],.day'),tops)){
   const {top,height}=row.getBoundingClientRect()
   if(Math.abs(by)>.5&&Math.min(top,top+by)<frame.bottom&&Math.max(top,top+by)+height>frame.top)
    whenSeen(row.animate(settle(k=>({transform:'translateY('+by*(1-k)+'px)'})),{duration:DUST.slide}))
  }
  const blank=feed.querySelector('.blank')
  if(blank)whenSeen(blank.animate([{opacity:0},{opacity:1}],{duration:200,delay:250,fill:'backwards',easing:'ease-out'}))
  const fresh=items.filter(x=>x.held||!x.bub.isConnected),free=fresh.filter(x=>!x.held),lifted=fresh.find(x=>x.held)
  if(fresh.length)seat(feed,frame)
  for(const run of fresh){
   run.id=++count;runs.set(run.id,run)
   // Снимок стоит на месте строки, пока его не сменит пыль, — этим же кадром.
   if(!run.held){Object.assign(run.sheet.style,{position:'absolute',left:run.left+'px',top:run.top+'px',width:run.width+'px',height:run.height+'px'});layer.append(run.sheet)}
   put(run)
  }
  // Пыль трогается вместе с соседями, а поднятое в меню — когда долетит.
  if(free.length)afterSeen(()=>go(free,0))
  landed?.then(()=>lifted&&runs.has(lifted.id)?go([lifted],DUST.lead):held.clear())
 }
 // Слой — ровно над лентой. Ленту листают, а пыль висит, где висела: в телеграме так же.
 function seat(feed,frame){
  const room=feed.parentElement.querySelector(':scope>.roomAir'),box=room.getBoundingClientRect()
  for(const a of layer?.getAnimations()||[])a.cancel()
  if(!layer){
   layer=document.createElement('div')
   layer.className='dissolveLayer';layer.inert=true;layer.setAttribute('aria-hidden','true')
   layer.append(stage.canvas);room.append(layer)
  }
  Object.assign(layer.style,{left:frame.left-box.left+'px',top:frame.top-box.top+'px',width:frame.width+'px',height:frame.height+'px'})
  Object.assign(layer,{size:[frame.width,frame.height],scale:sharp()})
  stage.canvas.style.cssText='position:absolute;left:0;top:0;width:'+frame.width+'px;height:'+frame.height+'px'
  stage.say({size:layer.size,scale:layer.scale})
 }
 // Снимок — на сцену. В другой поток он уходит отдельной картинкой.
 async function put(run){
  const it=stage,{id,left,top,width,height}=run
  try{
   const shot=it.isFar?await createImageBitmap(run.sheet):run.sheet
   if(stage!==it||!runs.has(id))return
   it.say({put:{id,left,top,width,height,shot,isHeld:!!run.held}},it.isFar&&[shot])
   run.isPut=true
   if(run.lead!==undefined)go([run],run.lead)
  }catch{fade(run)}
 }
 function go(list,lead){
  for(const run of list){
   run.lead=lead
   if(!run.isShown)run.timer||=setTimeout(()=>{if(!run.isShown)fade(run)},700)   // сцена молчит — снимок просто гаснет
  }
  const ready=list.filter(run=>run.isPut&&runs.has(run.id)).map(run=>run.id)
  if(stage.isBlind)for(const run of list)fade(run)
  else if(ready.length)stage.say({go:ready,lead})
 }
 function uncover(run){
  run.isShown=true;clearTimeout(run.timer);run.sheet.remove()
  run.held?.clear();run.held=null
 }
 function fade(run){
  if(run.isShown||run.isFading||!runs.has(run.id))return
  run.isFading=true;clearTimeout(run.timer)
  const over=()=>forget(run)
  run.sheet.animate([{opacity:1},{opacity:0}],{duration:250,easing:'ease-out',fill:'both'}).finished.then(over,over)
 }
 function forget(run){
  if(!runs.delete(run.id))return
  uncover(run)
  if(!runs.size){layer?.remove();layer=null}
 }
 function stop(){
  for(const run of runs.values())uncover(run)
  runs.clear();stage?.say({stop:true});layer?.remove();layer=null
 }
 // Удаление отменили: сообщение снова стоит, и пыль от него гаснет, не долетев.
 function melt(){
  const it=layer
  it?.animate([{opacity:1},{opacity:0}],{duration:200,easing:'ease-out',fill:'both'}).finished.then(()=>{if(layer===it)stop()},()=>{})
 }
 return {capture,play,stop,warm,soon,melt}
}
