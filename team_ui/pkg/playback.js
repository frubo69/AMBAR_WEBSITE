// The transport lives at the messenger level. Rows and library views only mirror it.
function wirePlayback({root,signal,service,get,groupName,openRoom,duration,canPlay,haptic,announce,jump,finished,queue}){
 const bar=document.createElement('div')
 bar.className='playBar'
 bar.hidden=true
 bar.setAttribute('role','region')
 bar.setAttribute('aria-label','Воспроизведение')
 const glyph=d=>'<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="'+d+'"/></svg>'
 const start=glyph('M5.5 4.8Q5.5 2 8 3.4L20 10.6Q22.2 12 20 13.4L8 20.6Q5.5 22 5.5 19.2Z')
 const pause=glyph('M5 5a2 2 0 0 1 2-2h1.2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zm8.8 0a2 2 0 0 1 2-2H17a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-1.2a2 2 0 0 1-2-2z')
 const skip=glyph('M4 5q0-2 2-1l10 6.8V5a1.65 1.65 0 0 1 3.3 0v14a1.65 1.65 0 0 1-3.3 0v-5.8L6 20q-2 1-2-1Z')
 const button=(name,label,body)=>'<button type="button" class="pb'+name+'" aria-label="'+label+'">'+body+'</button>'
 const presets=[.5,1,1.5,2]
 bar.innerHTML='<div class="pbRow glass"><div class="pbTransport">'+button('Prev','Предыдущий трек',skip)+
   button('Toggle','Воспроизвести',start+pause)+button('Next','Следующий трек',skip)+'</div>'+
   button('Info','Перейти к сообщению','<span class="pbThumb" hidden></span><span class="pbCaption"><strong></strong><span class="pbKind"></span></span>')+
   '<div class="pbActions">'+button('Rate','Скорость воспроизведения','<span>1×</span>')+button('Close','Закрыть плеер','<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.33" aria-hidden="true"><path d="M1 1l10 10M11 1 1 11"/></svg>')+'</div></div>'+
   '<div class="pbTrack"><div class="pbLine"></div></div><input class="pbSeek" aria-label="Перемотка" type="range" min="0" max="1000" value="0">'+
   '<div class="pbOptions" role="group" aria-label="Скорость воспроизведения" hidden><label class="glass"><output></output><input type="range" min="2" max="25" value="10" aria-label="Скорость воспроизведения"></label><div class="glass">'+
   presets.map(n=>'<button type="button" value="'+n+'">'+(n===1?'Обычная':n+'×')+'</button>').join('')+'</div></div>'
 root.prepend(bar)
 const $=s=>bar.querySelector(s)
 const toggle=$('.pbToggle'),seek=$('.pbSeek'),rate=$('.pbRate'),thumb=$('.pbThumb'),info=$('.pbInfo')
 const menu=$('.pbOptions'),slider=$('.pbOptions input'),progress=$('.pbLine'),listeners=new Set()
 let item=null,speed=1,generation=0,hold,held=false,scrubbing=false
 const emit=()=>{for(const fn of listeners)fn(item)}
 const total=()=>Number.isFinite(item.media.duration)&&item.media.duration>0?item.media.duration:item.file.duration||0
 const mediaKind=f=>f.voice?'Голосовое сообщение':f.round?'Видеосообщение':f.mime.startsWith('video/')?'Видео':'Музыка'
 function options(open){
   clearTimeout(hold)
   menu.hidden=!open
   rate.setAttribute('aria-expanded',String(open))
 }
 // Navigation also changes the caption while the decoder is paused.
 function refreshCaption(){
   if(!item)return
   const {file,music,room,author}=item
   const group=groupName(room),local=room===openRoom(),sender=get(author).name
   const name=music?file.name.replace(/\.[^.]+$/,''):sender
   const type=mediaKind(file)
   item.secondary=music?sender:(!local&&(file.voice||file.round)&&group)||type
   bar.classList.toggle('pbLocal',local&&!group&&!music)
   const title=$('.pbCaption strong'),kind=$('.pbKind')
   if(title.textContent!==name)title.textContent=name
   if(!scrubbing&&kind.textContent!==item.secondary)kind.textContent=item.secondary
   const label=name+', '+item.secondary+'. Перейти к сообщению'
   if(info.getAttribute('aria-label')!==label)info.setAttribute('aria-label',label)
 }
 function draw(){
   if(!item)return
   const {media}=item,playing=!media.paused&&!media.ended
   bar.classList.toggle('playing',playing)
   toggle.classList.toggle('on',playing)
   if(toggle.getAttribute('aria-pressed')!==String(playing)){
     toggle.setAttribute('aria-pressed',String(playing))
     toggle.setAttribute('aria-label',playing?'Пауза':'Воспроизвести')
   }
   const end=total(),time=media.currentTime||0
   if(!scrubbing)seek.value=end?1000*time/end:0
   const shown=scrubbing?end*seek.value/1000:time
   const stamp=duration(shown)+' из '+duration(Math.ceil(end))
   seek.setAttribute('aria-valuetext',stamp)
   progress.style.transform='scaleX('+seek.value/1000+')'
   const line=$('.pbKind')
   const text=scrubbing?stamp:item.secondary
   if(line.textContent!==text)line.textContent=text
   const label=media.playbackRate+'×'
   if($('.pbRate span').textContent!==label||!rate.hasAttribute('title')){
     $('.pbRate span').textContent=label
     rate.classList.toggle('fractional',!Number.isInteger(media.playbackRate))
     rate.title='Скорость '+label+' · Удерживайте для настройки'
     rate.setAttribute('aria-label',rate.title)
     $('output').textContent=label
     slider.value=media.playbackRate*10
     menu.style.setProperty('--played',(slider.value-slider.min)*100/(slider.max-slider.min)+'%')
     slider.setAttribute('aria-valuetext',label)
     for(const b of menu.querySelectorAll('button'))b.setAttribute('aria-pressed',String(+b.value===media.playbackRate))
   }
   bar.classList.toggle('waiting',!media.paused&&media.readyState<3)
   emit()
 }
 function setSpeed(n){
   if(!item)return
   try{item.media.playbackRate=n}catch{return announce('Эта скорость недоступна')}
   if(!item.music)speed=n
   draw()
 }
 function cycle(){
   if(!item)return
   const n=item.media.playbackRate
   setSpeed(n<1?1:n<1.5?1.5:n<2?2:1)
   haptic()
 }
 function stop(){
   generation++
   const prev=item
   if(!prev)return
   item=null
   prev.events.abort()
   scrubbing=false
   options(false)
   bar.hidden=true
   const {media}=prev
   media.pause()
   if(media.readyState)media.currentTime=0
   media.playbackRate=1
   finished(prev)
   if(prev.owned){
     const url=media.src
     media.removeAttribute('src');media.load()
     if(url.startsWith('blob:'))URL.revokeObjectURL(url)
   }
   thumb.hidden=true
   thumb.replaceChildren()
   emit()
 }
 function error(active){
   if(active!==item)return
   stop()
   announce('Не удалось воспроизвести файл')
 }
 async function resume(active){
   if(!active||active!==item||!canPlay())return
   try{await active.media.play()}catch(e){if(e.name!=='AbortError')error(active)}
 }
 function setTime(fraction){
   if(!item)return
   const current=item
   const apply=()=>{
     if(item!==current)return
     if(total())current.media.currentTime=total()*Math.max(0,Math.min(1,fraction))
     draw()
   }
   if(current.media.readyState)apply()
   else current.media.addEventListener('loadedmetadata',apply,{once:true,signal:current.events.signal})
 }
 function revealBar(){
   const feed=root.querySelector('.layout.inside .room>.feed')
   const follow=feed&&feed.scrollHeight-feed.clientHeight-feed.scrollTop<=1
   bar.hidden=false
   if(!follow)return
   // Leave scrollTop alone while reading history. At the end let the bottom
   // inset absorb the motion so the newest bubble stays above the composer.
   const header=feed.parentElement.querySelector('header')
   const slide=header?.getAnimations().find(a=>a.transitionProperty==='margin-bottom')
   if(!slide){feed.scrollTop=feed.scrollHeight;return}
   let last=feed.scrollTop
   function followEnd(){
     if(!feed.isConnected||bar.hidden||slide.playState==='idle'||feed.scrollTop<last-1)return
     feed.scrollTop=feed.scrollHeight
     last=feed.scrollTop
     if(slide.playState==='running')requestAnimationFrame(followEnd)
   }
   requestAnimationFrame(followEnd)
 }
 function startItem(room,m,media,owned){
   const file=m.file,music=!file.voice&&file.mime.startsWith('audio/')
   const active=item={room,id:m.id,author:m.author,file,media,owned,music,events:new AbortController()}
   // Round videos already have a scrubber on their circumference.
   seek.hidden=$('.pbTrack').hidden=!!file.round
   refreshCaption()
   const playlist=music?queue(room,m.id):[]
   const i=playlist.findIndex(x=>x.id===m.id)
   $('.pbPrev').hidden=$('.pbNext').hidden=i<0||playlist.length<2
   $('.pbPrev').disabled=i<=0
   $('.pbNext').disabled=i<0||i===playlist.length-1
   media.playbackRate=music?1:speed
   const on=(key,fn)=>media.addEventListener(key,fn,{signal:active.events.signal})
   for(const event of ['playing','play','pause','timeupdate','loadedmetadata','durationchange','ratechange','waiting','seeked'])on(event,draw)
   const complete=()=>{if(item===active&&!skipBy(1))stop()}
   on('ended',complete)
   // Some inline players report the final position and pause before dispatching ended.
   if(file.round){
     media.loop=false
     const atEnd=()=>{
       if(!media.seeking&&(media.ended||media.paused&&media.duration>0&&media.currentTime>=media.duration))complete()
     }
     on('timeupdate',atEnd)
     on('pause',atEnd)
     on('seeked',atEnd)
   }
   on('error',()=>error(active))
   revealBar()
   draw()
   return active
 }
 function skipBy(step){
   if(!item?.music)return false
   const list=queue(item.room,item.id),i=list.findIndex(m=>m.id===item.id)
   if(i<0||!list[i+step])return false
   audio(item.room,list[i+step])
   return true
 }
 async function audio(room,m,fraction){
   if(!m?.file||m.deleted||!canPlay(room,m))return
   if(item?.room===room&&item.id===m.id&&item.file.id===m.file.id){
     if(fraction!=null)setTime(fraction)
     if(item.media.paused)return resume(item)
     if(fraction==null)item.media.pause()
     return
   }
   stop()
   const key=generation
   let data
   try{data=await service.blob(m.file)}catch{
     if(key===generation)announce('Не удалось загрузить аудио')
     return
   }
   if(key!==generation||!canPlay(room,m))return
   if(typeof data==='string'&&!/^data:audio\//i.test(data))return announce('Файл недоступен')
   const media=new Audio(typeof data==='string'?data:URL.createObjectURL(data))
   const active=startItem(room,m,media,true)
   if(fraction!=null)setTime(fraction)
   await resume(active)
 }
 function video(room,m,media){
   if(!m?.file||m.deleted||!canPlay(room,m)){media.pause();return}
   if(item?.media===media)return
   stop()
   startItem(room,m,media,false)
 }
 // Move the existing decoder, including its cursor and object URL, between surfaces.
 function move(media,target){
   if(item?.media!==media)return
   const running=!media.paused
   if(target){
     target.replaceWith(media)
     thumb.hidden=true
     item.owned=false
   }else{
     media.controls=false
     thumb.hidden=false
     thumb.replaceChildren(media)
     item.owned=true
   }
   if(running)resume(item)
 }
 toggle.onclick=()=>{if(item?.media.paused)resume(item);else item?.media.pause()}
 $('.pbClose').onclick=stop
 $('.pbPrev').onclick=()=>skipBy(-1)
 $('.pbNext').onclick=()=>skipBy(1)
 info.onclick=()=>{if(item)jump(item.room,item.id)}
 seek.oninput=()=>setTime(seek.value/1000)
 seek.onpointerdown=e=>{scrubbing=true;seek.setPointerCapture(e.pointerId)}
 seek.onlostpointercapture=()=>{scrubbing=false;draw()}
 rate.onpointerdown=e=>{
   if(e.button!==0)return
   held=false
   hold=setTimeout(()=>{held=true;haptic();options(true)},420)
 }
 rate.onpointerleave=rate.onpointercancel=rate.onpointerup=()=>clearTimeout(hold)
 rate.oncontextmenu=e=>{e.preventDefault();held=true;options(true)}
 rate.onclick=e=>{
   if(held&&e.detail){held=false;return}
   if(!menu.hidden)options(false)
   else cycle()
 }
 rate.onkeydown=e=>{if(e.key==='ArrowDown'){e.preventDefault();options(true);slider.focus()}}
 slider.oninput=()=>setSpeed(+slider.value/10)
 menu.onclick=e=>{if(e.target.matches('button')){setSpeed(+e.target.value);options(false)}}
 root.addEventListener('pointerdown',e=>{if(!menu.hidden&&!menu.contains(e.target)&&!rate.contains(e.target))options(false)},{capture:true,signal})
 root.addEventListener('keydown',e=>{
   if(!menu.hidden&&e.key==='Escape'){e.preventDefault();e.stopPropagation();options(false);rate.focus()}
 },{capture:true,signal})
 signal.addEventListener('abort',()=>{stop();listeners.clear();bar.remove()},{once:true})
 return {stop,cycle,audio,video,refreshCaption,current:()=>item,listen(fn){listeners.add(fn);return ()=>listeners.delete(fn)},
   detach:media=>move(media,null),attach:move}
}
