 // ── кружок ──
 // В ленте кружок немой и крутится сам. Нажали — растёт, встаёт посреди экрана и звучит; ушёл с экрана целиком — доигрывает маленьким
 // в углу; вернулись к нему — он снова на своём месте. Размеры, сроки и правила — телеграма на айфоне.
 //
 // Звучит всегда одно и то же видео, film: оно лежит в стороне и с места не сходит — переставленное, оно запнулось бы. Показывают
 // его холсты: большой в сообщении и маленький в углу.
 const HUSHED='<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 6h2l4-3v10l-4-3H2Z"/><path d="M10.5 6l4 4m0-4-4 4"/></svg>'
 function roundHtml(m){
   const length=duration(Math.floor(m.file.duration||0))
   return '<div class="roundFrame">'+btn('round:'+m.id,'Воспроизвести видеосообщение · '+length,
     '<video muted playsinline loop preload="metadata" aria-hidden="true"></video>'+(m.file.shot?'<img class="roundStill" alt="" src="'+m.file.shot+'">':'')+
     '<i class="roundHush">'+HUSHED+'</i><i class="glyph roundGo"></i>','roundNote','data-note="'+m.id+'"')+
     '<input class="roundSeek" type="range" min="0" max="1000" value="0" aria-label="Перемотка видеосообщения"><i class="roundDial" aria-hidden="true"></i>'+
     railHtml(m)+'<small>'+length+'</small>'+(m.letter?.look?roundRing(m.letter):transcriptButton(m,' roundLetters'))+'</div>'
 }
 let film=null,live=null,roundTick=0,roundWatch=0
 const corner={x:'right',y:'top'}                                 // угол маленького кружка помним, пока работаем
 const noteOf=it=>it&&it.rid===id?$('.feed .roundNote[data-note="'+it.mid+'"]'):null
 const isAway=()=>hub.page()!=='chats'||profile.active()||callProfile.active()||!!groupProfile?.active()||folders.active()
 const filmLong=()=>Number.isFinite(film.duration)&&film.duration>0?film.duration:live.file.duration||1
 const filmPart=()=>live.held?live.held.part:Math.min(1,film.currentTime/filmLong())
 function filmOf(){
   if(film)return film
   film=document.createElement('video')
   film.className='roundFilm';film.playsInline=true;film.preload='auto';film.tabIndex=-1
   film.setAttribute('playsinline','');film.setAttribute('aria-hidden','true')
   film.addEventListener('seeked',showFrame)
   root.append(film)
   return film
 }

 // ── холсты ──
 function viewOf(isBig){
   const el=document.createElement('span')
   el.className=isBig?'roundView':'roundMini'
   el.innerHTML='<canvas width="480" height="480"></canvas><canvas></canvas>'
   return {el,pic:el.firstChild,ink:el.lastChild,isBig,size:0,born:0}
 }
 // Рисунок поверх кадра — в точках экрана, поэтому холст под него меняется вместе с кругом.
 function fitView(view,size){
   if(!size||view.size===size)return
   view.size=size;view.ink.width=view.ink.height=Math.round(size*Math.min(3,devicePixelRatio||1))
 }
 function showFrame(){
   if(!live||film.readyState<2)return
   for(const view of [live.big,live.small])if(view){
     view.pic.getContext('2d').drawImage(film,0,0,480,480)
     if(view.isDrawn)continue
     view.isDrawn=true;view.el.classList.add('isDrawn')
     if(view.isBig)$('video',view.el.parentElement)?.pause()
   }
 }
 // Кольцо — сколько сыграно. На паузе оно уходит внутрь, под ним проступает дорожка, на конце — точка, за неё и мотают; посредине
 // встаёт треугольник, кадр темнеет к краю. go — насколько виден треугольник, dim — насколько кружок остановлен.
 function drawInk(view,part,now){
   const {ink,size:s,isBig}=view
   if(!s)return
   const g=ink.getContext('2d'),c=s/2,w=s-3,dim=live.dim.x,go=live.go.x,full=Math.max(0,Math.min(1,dim)),k=ink.width/s
   g.setTransform(k,0,0,k,0,0);g.clearRect(0,0,s,s)
   const white=a=>'rgba(255,255,255,'+Math.max(0,Math.min(1,a)).toFixed(3)+')',circle=(r,from=0,to=2*Math.PI)=>{g.beginPath();g.arc(c,c,Math.max(0,r),from,to)}
   if(full>.001){
     const deep=.2+.15*go,soft=deep*Math.max(0,Math.min(1,dim*go)),shade=g.createRadialGradient(c,c,0,c,c,w/2)
     shade.addColorStop(0,'rgba(0,0,0,'+soft+')');shade.addColorStop(.8,'rgba(0,0,0,'+soft+')');shade.addColorStop(1,'rgba(0,0,0,'+deep*full+')')
     g.fillStyle=shade;circle(w/2);g.fill()
   }
   const line=4+(isBig?dim:0),r=(w-line-8-(isBig?36*dim:0))/2,end=-Math.PI/2+2*Math.PI*part
   g.lineWidth=line;g.lineCap='round'
   if(isBig&&full>.001){
     g.strokeStyle=white(.2*(dim+Math.min(0,live.blink)));circle(r);g.stroke()
     if(live.blink>0){g.strokeStyle=white(.2*live.blink);circle(r);g.stroke()}
   }
   // Только что начавший круг ещё растёт — кольцо проступает следом.
   g.strokeStyle=white(.6*(view.born?Math.min(1,(now-view.born-150)/200):1));circle(r,-Math.PI/2,end);if(part>0)g.stroke()
   if(isBig&&full>.001){
     g.fillStyle='#fff';g.beginPath();g.arc(c+r*Math.cos(end),c+r*Math.sin(end),8*Math.min(1,2*full),0,7);g.fill()
   }
   if(go>.001){
     const z=1+(isBig?1.4:.7)*go
     g.save();g.translate(c,c);g.scale(z,z);g.fillStyle=white(go)
     g.beginPath();g.moveTo(-5.5,0);g.arcTo(-5.5,-9,9.5,0,1.3);g.arcTo(9.5,0,-5.5,9,1.3);g.arcTo(-5.5,9,-5.5,0,1.3);g.closePath();g.fill()
     g.restore()
   }
 }
 // Пружина телеграма: чуть проскакивает и садится.
 function springOn(s,dt){
   if(s.x===s.to&&!s.v)return false
   for(let left=dt;left>0;left-=.004){const h=Math.min(.004,left);s.v+=(-511*(s.x-s.to)-29.8*s.v)*h;s.x+=s.v*h}
   if(Math.abs(s.x-s.to)+Math.abs(s.v)/50<.002){s.x=s.to;s.v=0}
   return true
 }
 function tickRound(now){
   roundTick=0
   const it=live
   if(!it)return
   const dt=Math.min(.05,Math.max(0,(now-it.at)/1000)),moves=[springOn(it.dim,dt),springOn(it.go,dt)]
   it.at=now
   if(it.blink)it.blink=Math.sign(it.blink)*Math.max(0,Math.abs(it.blink)-2*dt)
   if(isLost(it))seatRound()
   if(!film.requestVideoFrameCallback)showFrame()
   const part=filmPart()
   for(const view of [it.big,it.small])if(view)drawInk(view,part,now)
   sayRound(part)
   if(!film.paused||moves.some(Boolean)||it.blink||it.held)roundTick=requestAnimationFrame(tickRound)
   else roundWatch=setTimeout(watchRound,120)
 }
 // Чат закрыли, накрыли карточкой или собрали строку заново. Пока кружок идёт, это видно каждый кадр, остановленный посматривает сам.
 const isLost=it=>it.big&&!it.big.el.isConnected||it.isAway!==isAway()
 function watchRound(){
   if(!live||roundTick)return
   if(isLost(live))seatRound();else roundWatch=setTimeout(watchRound,120)
 }
 function stirRound(){
   clearTimeout(roundWatch)
   if(!live||roundTick)return
   live.at=performance.now();roundTick=requestAnimationFrame(tickRound)
 }
 // Под кружком идёт сыгранное время, целыми секундами.
 function sayRound(part){
   const note=live.big&&noteOf(live),label=note&&$('small',note.parentElement),seek=note?.nextElementSibling
   if(!label)return
   const text=duration(Math.floor(part*filmLong()))
   if(label.textContent!==text){label.textContent=text;seek.setAttribute('aria-valuetext',text+' из '+duration(Math.floor(filmLong())))}
   seek.value=1000*part
 }

 // ── включить и остановить ──
 // Браузер даёт звук только тому, что завели прямо в касании, приложение — любому. Кружок заводим и вместе с голосовым: следом
 // он пойдёт сам.
 function wakeFilm(){
   if(SLIDE)return
   const el=filmOf()
   if(live||el.src)return
   el.muted=false;el.src=HUSH
   el.play().catch(()=>{if(el.src===HUSH)el.removeAttribute('src')})
 }
 async function toggleRound(note){
   const m=msg(note.dataset.note)
   if(m?.file?.round)await tapRound(id,m)
 }
 // Нажали в чате или в карточке человека — играет или встал; потянули место в записи — оттуда.
 async function tapRound(rid,m,part){
   if(live?.mid!==m.id||live.rid!==rid)return playRound(rid,m)
   if(part===undefined)turnRound()
   else film.currentTime=part*filmLong()
 }
 function turnRound(){
   if(!film.paused){film.pause();return}
   if(rec?.active()||host.isCallActive?.())return
   film.play().catch(()=>{})
 }
 async function playRound(rid,m,isNext){
   const file=m.file
   if(!file?.round||rec?.active()||host.isCallActive?.())return
   const isWanted=playback.expect(rid,m),el=filmOf(),load=service.blob(file)
   el.muted=false;el.loop=false
   if(!isNext)wakeFilm()
   let data
   try{data=await load}catch{}
   if(destroyed||!isWanted())return
   if(!data){stopTrack();announce('Не удалось воспроизвести видеосообщение');return}
   el.src=typeof data==='string'?data:URL.createObjectURL(data)
   const spring=()=>({x:0,v:0,to:0})
   const it=live={rid,mid:m.id,file,at:0,dim:spring(),go:spring(),blink:0,held:null,big:null,small:null,isSeen:false,isOn:false,isAway:isAway()}
   playback.video(rid,m,el)
   if(playback.current()?.media!==el){roundOver();playback.stop();return}
   host.fitRoom?.()
   const note=noteOf(it)
   if(note){
     const box=note.getBoundingClientRect(),all=root.getBoundingClientRect()
     it.isSeen=box.bottom>all.top&&box.top<all.bottom
     if(!note.closest('.told'))swell(note,true,it.isSeen&&!it.isAway)
   }
   seatRound(true)
   if(el.requestVideoFrameCallback){
     const step=()=>{if(live===it){showFrame();el.requestVideoFrameCallback(step)}}
     el.requestVideoFrameCallback(step)
   }
   const run=el.play()
   it.isOn=true;stirRound()
   try{await run}catch(error){
     if(live!==it||error.name==='AbortError')return
     stopTrack()
     if(!isNext)announce('Не удалось воспроизвести видеосообщение')
   }
 }
 // Плеер сообщает о каждой перемене: пауза — с чего бы она ни началась — видна и на самом кружке. Доиграв, айфон останавливает ролик
 // чуть раньше, чем говорит о конце, и знак мелькнул бы. Конца так и нет — значит, остановили нажатием, на последнем миге.
 function syncRound(){
   const it=live
   if(!it?.isOn)return
   const isStill=film.paused&&!film.ended,isLast=film.currentTime>=filmLong()-.1
   clearTimeout(it.doubt)
   if(!isStill)it.isHalted=false
   else if(isLast&&!it.isHalted)it.doubt=setTimeout(()=>{if(live===it){it.isHalted=true;syncRound()}},200)
   const isOff=isStill&&(!isLast||it.isHalted),note=noteOf(it)
   it.dim.to=isOff?1:0;it.go.to=isOff&&!it.held?1:0
   if(note){
     note.closest('.bub').classList.toggle('isPaused',isOff)
     if(it.big)note.setAttribute('aria-label',isOff?'Продолжить':'Пауза')
   }
   it.small?.el.setAttribute('aria-label',isOff?'Продолжить':'Пауза')
   stirRound()
 }
 function roundOver(){
   const it=live
   if(!it)return
   live=null;cancelAnimationFrame(roundTick);roundTick=0;clearTimeout(roundWatch)
   film.pause()
   const url=film.src,note=noteOf(it)
   film.removeAttribute('src');film.load()
   if(url.startsWith('blob:'))URL.revokeObjectURL(url)
   leaveMini(it)
   if(!note){it.big?.el.remove();return}
   const bub=note.closest('.bub'),view=it.big
   bub.classList.remove('isPaused')
   if(bub.matches('.isLive')&&!destroyed)swell(note,false)
   $('small',note.parentElement).textContent=duration(Math.floor(it.file.duration||0))
   note.nextElementSibling.value=0
   note.setAttribute('aria-label','Воспроизвести видеосообщение')
   if(!view)return
   // Последний кадр стоит, пока под ним не пойдёт немой ролик.
   view.ink.width=0
   const away=()=>view.el.remove(),preview=$('video',note)
   if(destroyed||!note.hasAttribute('data-visible')||reduced()||document.hidden)return away()
   if(preview.readyState)preview.currentTime=0
   preview.requestVideoFrameCallback?preview.requestVideoFrameCallback(away):away()
   setTimeout(away,1200)
   previewRound(note,true)
 }

 // ── растёт и садится ──
 // Нижний край стоит, и лента тем же ходом подводит кружок к середине. Подписи едут к своим местам сами.
 const wordsOf=el=>{const range=document.createRange();range.selectNodeContents(el);return range.getBoundingClientRect()}
 // Части кружка движутся сами по себе, строку везёт лента: пока один садится, другой уже растёт, и первого это не обрывает.
 const calmRound=note=>{for(const stop of (note._moves||=[]).splice(0))stop()}
 function swell(note,isOn,isCentred){
   const row=note.closest('.line'),bub=note.closest('.bub'),own=row.matches('.self'),frame=note.parentElement
   const label=$('small',frame),time=$('time',bub),key=$('.letters',frame),meta=$(':scope>.messageMeta.out',bub)
   const measure=()=>({note:note.getBoundingClientRect(),label:label.getBoundingClientRect(),time:time.getBoundingClientRect(),key:key?.getBoundingClientRect(),meta:meta?.getBoundingClientRect()})
   const was=measure(),moved=resettle(row,()=>{calmRound(note);bub.classList.toggle('isLive',isOn);row.classList.toggle('roundLive',isOn)},
     {keep:isOn&&!isCentred?'top':'bottom',centre:isCentred&&note,measure})
   if(!moved)return
   const {by,seen:now}=moved,a=was.note,b=now.note
   const ride=(el,x,y)=>{if(el&&Math.abs(x)+Math.abs(y)>.3)note._moves.push(stopper(motion(el,[{translate:still(x,y)},{translate:'0px 0px'}],400,{easing:CALM})))}
   note.style.transformOrigin=own?'100% 100%':'0 100%'
   note._moves.push(stopper(motion(note,[{translate:still(own?a.right-b.right:a.left-b.left,a.bottom-b.bottom-by),scale:a.width/b.width},{translate:'0px 0px',scale:1}],400,{easing:CALM}),
     ()=>{note.style.transformOrigin=''}))
   ride(label,was.label.right-now.label.right,was.label.bottom-now.label.bottom-by)
   ride(time,was.time.left-now.time.left,was.time.bottom-now.time.bottom-by)
   if(key)ride(key,was.key.left-now.key.left,was.key.bottom-now.key.bottom-by)
   if(meta)ride(meta,own?was.meta.right-now.meta.right:was.meta.left-now.meta.left,was.meta.bottom-now.meta.bottom-by)
 }

 // ── где его видно ──
 // Сообщение на экране хоть краем — кружок в нём. Ушло целиком, чат закрыли или накрыли карточкой, раскрыли расшифровку — он в углу.
 function seatRound(isStart){
   const it=live
   if(!it)return
   it.isAway=isAway()
   const note=noteOf(it),isOrb=!!note&&!note.closest('.told')
   if(it.big&&it.big.el.parentElement!==note||it.big&&!isOrb){it.big.el.remove();it.big=null}
   if(isOrb&&!it.big){
     it.big=viewOf(true)
     if(isStart===true)it.big.born=performance.now()
     $('.roundHush',note).before(it.big.el)
   }
   if(it.big)fitView(it.big,note.offsetWidth)
   isOrb&&it.isSeen&&!it.isAway?leaveMini(it):showMini(it)
   showFrame();stirRound()
 }
 function showMini(it){
   if(it.small||document.hidden)return
   const view=it.small=viewOf(false),{el}=view
   el.setAttribute('role','button');el.setAttribute('aria-label',it.dim.to?'Продолжить':'Пауза')
   Object.assign(el.dataset,corner)
   root.append(el);fitView(view,el.offsetWidth)
   motion(el,[{translate:awayFrom(el)},{translate:'0px 0px'}],300,{easing:CALM})
   wireMini(el)
 }
 const awayFrom=el=>{
   const box=el.getBoundingClientRect(),all=root.getBoundingClientRect()
   return still(el.dataset.x==='left'?all.left-box.right-4:all.right-box.left+4,0)
 }
 function leaveMini(it){
   const el=it.small?.el
   if(!el)return
   it.small=null;el.inert=true;el.style.pointerEvents='none'
   const from=getComputedStyle(el).translate,x=parseFloat(from)||0,y=parseFloat(from.split(' ')[1])||0
   for(const a of el.getAnimations())a.cancel()
   el.style.translate=''
   const gone=motion(el,[{translate:still(x,y)},{translate:awayFrom(el)}],300,{easing:CALM,fill:'both'}),drop=()=>el.remove()
   gone?gone.finished.then(drop,drop):drop()
 }
 // Маленький ходит за пальцем и садится в угол: в ближний, а брошенный — в тот, куда летел. Бросили за край — закрылся.
 // Угол полёта — в градусах: ноль вправо, девяносто вверх.
 const THROWS={
   'left top':[[330,60,'right top'],[210,300,'left bottom'],[300,330,'right bottom']],
   'right top':[[120,210,'left top'],[240,330,'right bottom'],[210,240,'left bottom']],
   'left bottom':[[60,150,'left top'],[300,30,'right bottom'],[30,60,'right top']],
   'right bottom':[[30,120,'right top'],[150,240,'left bottom'],[120,150,'left top']]
 }
 function wireMini(el){
   let hand=null
   const point=e=>{
     if(hand?.id!==e.pointerId)return false
     hand.log.push([e.timeStamp,e.clientX,e.clientY])
     while(hand.log.length>2&&e.timeStamp-hand.log[0][0]>90)hand.log.shift()
     return true
   }
   el.onpointerdown=e=>{
     if(!e.isPrimary||e.button>0||hand)return
     e.preventDefault()
     const now=getComputedStyle(el).translate,x=parseFloat(now)||0,y=parseFloat(now.split(' ')[1])||0
     for(const a of el.getAnimations())a.cancel()
     el.style.translate=still(x,y)
     el.setPointerCapture(e.pointerId)
     hand={id:e.pointerId,x:e.clientX-x,y:e.clientY-y,isFar:Math.abs(x)+Math.abs(y)>2,from:[e.clientX,e.clientY],log:[[e.timeStamp,e.clientX,e.clientY]]}
   }
   el.onpointermove=e=>{
     if(!point(e))return
     hand.isFar||=Math.hypot(e.clientX-hand.from[0],e.clientY-hand.from[1])>6
     if(hand.isFar)el.style.translate=still(e.clientX-hand.x,e.clientY-hand.y)
   }
   el.onpointercancel=e=>{if(hand?.id===e.pointerId){hand=null;dropMini(el,0,0)}}
   el.onpointerup=e=>{
     if(!point(e))return
     const {isFar,log}=hand,[t,x,y]=log[0],ms=Math.max(8,e.timeStamp-t)
     hand=null
     if(isFar)dropMini(el,(e.clientX-x)*1000/ms,(e.clientY-y)*1000/ms)
     else{el.style.translate='';turnRound()}
   }
 }
 function dropMini(el,vx,vy){
   const at=el.getBoundingClientRect(),all=root.getBoundingClientRect(),seat=y=>{el.dataset.y=y;return el.getBoundingClientRect()}
   el.style.translate=''
   const side=at.left+at.width/2<all.left+all.width/2?'left':'right',level=at.top+at.bottom<seat('top').top+seat('bottom').bottom?'top':'bottom'
   let to=side+' '+level
   if(Math.hypot(vx,vy)>=500){
     const turn=(Math.atan2(-vy,vx)*180/Math.PI+360)%360
     to=THROWS[to].find(([a,b])=>a<b?turn>a&&turn<b:turn>a||turn<b)?.[2]
   }
   // Выбросили — улетает за свой край оттуда, где отпустили.
   Object.assign(corner,{x:(to||side).split(' ')[0],y:(to||level).split(' ').at(-1)})
   Object.assign(el.dataset,corner)
   const home=el.getBoundingClientRect()
   if(!to){el.style.translate=still(at.left-home.left,at.top-home.top);stopTrack();return}
   motion(el,[{translate:still(at.left-home.left,at.top-home.top)},{translate:'0px 0px'}],300,{easing:CALM})
 }
 // ── перемотка ──
 // Остановленный кружок мотают по кольцу: коснулись — встал туда и пошёл, повели — кадр идёт за пальцем, отпустили — играет.
 function wireDial(frame){
   const dial=$('.roundDial',frame),seek=$('.roundSeek',frame)
   if(!dial||dial.onpointerdown)return
   let hand=null,wanted=null
   const partAt=e=>{const b=dial.getBoundingClientRect(),turn=Math.atan2(e.clientX-b.left-b.width/2,b.top+b.height/2-e.clientY)/(2*Math.PI);return Math.min(.99,turn<0?1+turn:turn)}
   const go=part=>{
     if(film.seeking){if(wanted===null)film.addEventListener('seeked',()=>{const at=wanted;wanted=null;if(live&&at!==null)go(at)},{once:true});wanted=part;return}
     film.currentTime=part*filmLong()
   }
   dial.onpointerdown=e=>{
     if(!e.isPrimary||e.button>0||picking||!live||noteOf(live)?.parentElement!==frame)return
     e.preventDefault();dial.setPointerCapture(e.pointerId)
     hand={id:e.pointerId,x:e.clientX,y:e.clientY,part:partAt(e),isFar:false}
   }
   dial.onpointermove=e=>{
     if(hand?.id!==e.pointerId||!live)return
     if(!hand.isFar){
       if(Math.hypot(e.clientX-hand.x,e.clientY-hand.y)<6)return
       hand.isFar=true;live.held={part:hand.part};syncRound()
     }
     const part=partAt(e),by=part-hand.part
     if(Math.abs(by)<.005)return
     // Перешли через начало — дорожка мигает, а палец чувствует отметку.
     if(Math.abs(by)>.5){live.blink=by<0?1:-1;haptic('light')}
     hand.part=live.held.part=part;go(part);stirRound()
   }
   const end=e=>{
     if(hand?.id!==e.pointerId)return
     const {part}=hand
     hand=null
     if(!live)return
     wanted=null;film.currentTime=part*filmLong();live.held=null
     if(e.type==='pointerup')turnRound();else syncRound()
   }
   dial.onpointerup=dial.onpointercancel=end
   dial.oncontextmenu=e=>e.preventDefault()
   seek.oninput=()=>{if(live&&noteOf(live)?.parentElement===frame)go(seek.value/1000)}
 }

 // ── немой ролик в ленте ──
 async function previewRound(note,isSeen){
   const v=$('video',note),f=msg(note.dataset.note)?.file
   note.toggleAttribute('data-visible',isSeen)
   if(live&&noteOf(live)===note){if(!isSeen||live.big?.isDrawn)v.pause();return}
   if(!isSeen){v.pause();return}
   if(!f?.round||navigator.connection?.saveData)return
   try{
     const url=await getUrl(f),isMine=()=>live&&noteOf(live)===note
     if(!note.isConnected||!note.hasAttribute('data-visible')||isMine())return
     if(!v.src)v.src=url
     // Раскрыта расшифровка — в кружке стоит первый кадр.
     const isTold=!!note.closest('.told')
     if(isTold&&$('.still',note)||reduced()||document.hidden||host.isCovered?.()||rec?.active()||host.isCallActive?.())return v.pause()
     await v.play();shelveRound(f,v)
     if(isTold)v.requestVideoFrameCallback?v.requestVideoFrameCallback(()=>{if(note.closest('.told'))v.pause()}):v.pause()
     if(!waveform(f)&&messageTranscript(f))soonWave(f)
   }catch{}                                                       // сам не пошёл — включат нажатием
 }
 // Волна у кружка нужна, когда раскроют его текст. Считаем её заранее, по одной и когда лента стоит.
 const waves=[]
 let waving=0
 function soonWave(f){
   if(waves.some(one=>one.id===f.id))return
   waves.push(f);waving||=setTimeout(nextWave,900)
 }
 async function nextWave(){
   const f=waves.shift(),scene=sceneGeneration
   try{if(f&&!destroyed&&!waveform(f))await decodeWave(f,await service.blob(f),scene)}catch{}
   waving=waves.length&&!destroyed?setTimeout(nextWave,300):0
 }
 const roundObserver=window.IntersectionObserver?new IntersectionObserver(items=>{
   for(const {target,isIntersecting} of items)if(target.isConnected){
     if(live&&noteOf(live)===target&&live.isSeen!==isIntersecting){live.isSeen=isIntersecting;seatRound()}
     trip||lulled.size?lulled.set(target,isIntersecting):previewRound(target,isIntersecting)
   }
 }):null
 function bindRounds(feed,previous,confirmed){
   roundObserver?.disconnect()
   for(let note of $$('.roundNote',feed)){
     const old=previous.get(note.dataset.note)
     // Строку собрали заново, а круг в ней прежний: вынутый и вставленный ролик встал бы.
     if(old&&old!==note){note.replaceWith(old);note=old}
     else if(!old){
       const pending=confirmed?.get(+note.dataset.note)
       if(pending){pending.onloadedmetadata=null;pending.loop=true;$('video',note).replaceWith(pending)}
       const video=$('video',note);video.muted=true;lendRound(note,video)
     }
     wireDial(note.parentElement)
     if(live&&noteOf(live)===note&&!note.closest('.told')){
       const bub=note.closest('.bub')
       bub.classList.add('isLive');bub.classList.toggle('isPaused',live.dim.to===1);bub.parentElement.classList.add('roundLive')
     }
     roundObserver?roundObserver.observe(note):previewRound(note,true)
   }
   seatRound()
 }

 // ── кружок ↔ расшифровка ──
 // Круг сжимается в кнопку, за ним пузырь вытягивается из круга в прямоугольник; кнопка, длительность и время перелетают на новые
 // места, волна и текст проступают. Всё идёт одной кривой.
 // Подложка складывается из кругов по углам и полос между ними: у каждой части меняются только место и размер, поэтому края её идут
 // вровень с соседними сообщениями, как бы занята ни была страница.
 const cornersOf=look=>['TopLeft','TopRight','BottomRight','BottomLeft'].map(c=>parseFloat(look['border'+c+'Radius'])||0)
 function skinOf(bub,note){
   const run=$(':scope>.orbSkin',bub)
   if(run){
     const all=[...run.children].map(el=>el.getBoundingClientRect()),left=Math.min(...all.map(b=>b.left)),top=Math.min(...all.map(b=>b.top))
     return {left,top,right:Math.max(...all.map(b=>b.right)),bottom:Math.max(...all.map(b=>b.bottom)),round:[0,3,6,9].map(i=>all[i].width/2),tone:run.dataset.tone}
   }
   const isTold=bub.matches('.told'),{left,top,right,bottom,width}=(isTold?bub:note).getBoundingClientRect(),look=isTold&&getComputedStyle(bub)
   return {left,top,right,bottom,round:isTold?cornersOf(look):Array(4).fill(width/2),tone:isTold?look.backgroundColor:''}
 }
 function skinRide(bub,a,b,tone,then){
   const skin=document.createElement('i'),moves=[]
   skin.className='orbSkin';skin.dataset.tone=tone;skin.style.color=tone
   const pieces=({left:x,top:y,right,bottom,round})=>round.flatMap((r,i)=>{
     const isRight=i===1||i===2,isLow=i>1,cx=(x+right)/2,cy=(y+bottom)/2
     return [
       [isRight?right-2*r:x,isLow?bottom-2*r:y,2*r,2*r],
       isRight?[cx-1,isLow?cy-1:y,right-r-cx+1,(bottom-y)/2+1]:[x+r,isLow?cy-1:y,cx-x-r+1,(bottom-y)/2+1],
       isRight?[cx-1,isLow?cy-1:y+r,right-cx+1,(bottom-y)/2-r+1]:[x,isLow?cy-1:y+r,cx-x+1,(bottom-y)/2-r+1]
     ]
   })
   const to=pieces(b)
   pieces(a).forEach((from,i)=>{
     const el=document.createElement('i'),w=Math.max(from[2],to[i][2]),h=Math.max(from[3],to[i][3]),pose=([x,y,pw,ph])=>({translate:still(x,y),scale:pw/w+' '+ph/h})
     Object.assign(el.style,{width:w+'px',height:h+'px',borderRadius:i%3?'':'50%'})
     skin.append(el);moves.push([el,[pose(from),pose(to[i])]])
   })
   bub.prepend(skin);bub.classList.add('growing','orbing')
   moves.forEach(([el,frames],i)=>{
     const move=motion(el,frames,400,{easing:CALM,fill:'both'})
     if(!i)moodStage.push(stopper(move,()=>{skin.remove();bub.classList.remove('growing','orbing');if(bub.matches('.told'))motion(bub,CLEAR,120,{easing:'linear',pseudoElement:'::before'});then?.()}))
   })
 }
 function tellRound(row,open,change){
   const bub=$('.bub',row),note=$('.roundNote',bub),frame=note.parentElement,go=$('.roundGo',note),hush=$('.roundHush',note),f=msg(note.dataset.note)?.file
   const isMine=live&&noteOf(live)===note,own=row.matches('.self'),rail=$('.rail',frame),label=$('small',frame),time=$('time',bub),key=$('.letters',frame),meta=$(':scope>.messageMeta.out',bub)
   if(open&&f&&!waveform(f))service.blob(f).then(blob=>decodeWave(f,blob,sceneGeneration)).catch(()=>{})
   const inside=()=>{
     const at=el=>el?.getBoundingClientRect(),text=$('.speech[aria-hidden="false"]:not(.isLeaving)',bub)
     return {ink:[label,time].map(el=>el&&getComputedStyle(el).color),skin:skinOf(bub,note),bub:at(bub),note:at(note),rail:at(rail),label:wordsOf(label),time:wordsOf(time),key:at(key),meta:at(meta),text,place:at(text)}
   }
   const was=inside(),ghost=!open&&rail.cloneNode(true)
   const moved=resettle(row,()=>{
     calmRound(note);change()
     bub.classList.toggle('isLive',!open&&!!isMine);row.classList.toggle('roundLive',!open&&!!isMine)
     if(isMine)label.textContent=open?label.textContent:duration(Math.floor(film.currentTime))
     else label.textContent=duration(Math.floor(f?.duration||0))
   },{measure(){bub.style.backgroundColor='';if(open)tintNow(row);return inside()}})              // оттенок пузыря — по месту, куда он встал
   if(isMine){seatRound();followTrack(playback.current())}
   previewRound(note,note.hasAttribute('data-visible'))
   if(!moved)return
   const {by,seen:now}=moved,base=now.bub,home=({left,top,right,bottom,round},lift)=>({left:left-base.left,right:right-base.left,top:top-base.top-lift,bottom:bottom-base.top-lift,round})
   const big=Math.max(was.note.width,now.note.width),x=was.note.left-now.note.left,y=was.note.top-now.note.top-by
   skinRide(bub,home(was.skin,by),home(now.skin,0),now.skin.tone||was.skin.tone,()=>{ride?.cancel();note.style.cssText='';go.style.scale=''})
   // Круг разложен в больший из двух размеров и сжимается: растянутый был бы мутным.
   Object.assign(note.style,{left:0,top:0,width:big+'px',height:big+'px',transformOrigin:'0 0'});go.style.scale=big/44
   const ride=motion(note,[{translate:still(x,y),scale:was.note.width/big},{translate:'0px 0px',scale:now.note.width/big}],400,{easing:CALM,fill:'both'})
   glideTo(key,was.key.left-now.key.left,was.key.top-now.key.top-by)
   glideTo(label,was.label.left-now.label.left,was.label.top-now.label.top-by)
   glideTo(time,was.time.left-now.time.left,was.time.top-now.time.top-by)
   ;[label,time].forEach((el,i)=>motion(el,[{color:was.ink[i]},{color:now.ink[i]}],100,{delay:50,easing:'linear',fill:'backwards'}))
   if(meta)glideTo(meta,own?was.meta.right-now.meta.right:was.meta.left-now.meta.left,was.meta.bottom-now.meta.bottom-by)
   if(open){
     motion(go,CLEAR,83,{delay:67,easing:'linear',fill:'backwards'})
     motion(hush,[{opacity:1},{opacity:0}],75,{easing:'linear'})
     motion(rail,CLEAR,100,{delay:115,easing:'linear',fill:'backwards'})
     glideTo(rail,40,0)
     if(now.text){
       glideTo(now.text,was.skin.left-now.skin.left,was.skin.bottom-now.skin.bottom-by)
       motion(now.text,CLEAR,100,{delay:50,easing:'linear',fill:'backwards'})
     }
   }else{
     motion(go,[{opacity:1},{opacity:0}],67,{easing:'linear'})
     if(!isMine)motion(hush,CLEAR,100,{delay:200,easing:'linear',fill:'backwards'})
     const leave=(el,cls,place,tx,ty,ms)=>{
       el.className=cls;el.inert=true
       Object.assign(el.style,{position:'absolute',left:place.left-base.left+'px',right:'auto',top:place.top-base.top-by+'px',width:place.width+'px',height:place.height+'px'})
       bub.append(el)
       motion(el,[{translate:'0px 0px'},{translate:still(tx,ty)}],400,{easing:CALM,fill:'both'})
       moodStage.push(stopper(motion(el,[{opacity:1},{opacity:0}],ms,{easing:'linear',fill:'both'}),()=>el.remove()))
     }
     leave(ghost,'rail railAway',was.rail,40,0,100)
     if(was.text){const copy=was.text.cloneNode(true);copy.setAttribute('aria-hidden','false');leave(copy,'speech isLeaving',was.place,now.skin.left-was.skin.left,now.skin.bottom-was.skin.bottom+by,80)}
   }
 }
