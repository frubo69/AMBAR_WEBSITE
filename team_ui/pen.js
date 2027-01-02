// ── запись голосового и кружка (ставит tools/build_team_ui.py на место записи пакета) ──
// Держишь кнопку — она набухает и дышит от голоса, влево — отмена, вверх — замок; потом пауза, прослушивание, обрезка, «дальше»,
// корзина. Размеры, пружины и время — те же, что у записи в приложении на айфоне (ios/STAR/Record), а та сверена с телеграмом по
// кадрам. Приложение записывает само (adapter.js, recorderOf): отсюда ему нужны только кнопка, её вид и корзина.

// ── движение ──
const penStill=()=>document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches
// Доля пути пружины через t секунд: speed — частота, calm — затухание, 1 — без перелёта.
function penSpring({speed,calm},t){
 if(calm>=1)return 1-Math.exp(-speed*t)*(1+speed*t)
 const sway=speed*Math.sqrt(1-calm*calm)
 return 1-Math.exp(-calm*speed*t)*(Math.cos(sway*t)+calm*speed/sway*Math.sin(sway*t))
}
// Что видно сейчас, на полпути тоже.
function penSee(el,name){
 const all=(getComputedStyle(el)[name].match(/-?[\d.]+(?:e-?\d+)?/g)||[]).map(Number)
 return name==='translate'?[all[0]||0,all[1]||0]:all[0]??1
}
// Новый вид — сразу, дорога к нему — движением от того, что видно. Ведёт её сам браузер: занятая страница ему не помеха.
// Ни пружины, ни времени — просто новый вид.
const penRoads=new WeakMap()
function penGo(el,name,to,{from,spring,ms=0,ease='ease-in-out',wait=0}={}){
 const own=penRoads.get(el)||{},moves=(spring||ms)&&!penStill()
 const start=moves?[].concat(from??penSee(el,name)):[],end=[].concat(to),unit=name==='opacity'||name==='scale'?'':'px'
 const look=k=>end.map((x,i)=>+(k===1?x:start[i]+(x-start[i])*k).toFixed(4)+unit).join(' ')
 penRoads.set(el,own)
 own[name]?.cancel()
 own[name]=null
 el.style[name]=look(1)
 if(!moves)return null
 const count=spring?Math.ceil((spring.calm<1?6.5/spring.calm:9.2)/spring.speed*120):1
 const frames=Array.from({length:count+1},(_,i)=>look(i===count?1:spring?penSpring(spring,i/120):0))
 return own[name]=el.animate({[name]:frames},{duration:spring?count*1000/120:ms,delay:wait,easing:spring?'linear':ease,fill:'backwards'})
}
// Раз в кадр, пока не остановят.
function penBeat(tick){
 let frame=0,last=0
 const step=now=>{
  frame=requestAnimationFrame(step)
  const time=last?(now-last)/1000:1/60
  last=now
  tick(Math.min(.05,Math.max(.001,time)))
 }
 frame=requestAnimationFrame(step)
 return()=>cancelAnimationFrame(frame)
}
const PEN_POP={speed:25,calm:.55},PEN_BAR={speed:18,calm:.9},PEN_FOLD={speed:23,calm:1}
// Кривые полёта в ленту: вбок быстрее, чем вверх.
const PEN_FLIGHT={ms:300,x:'cubic-bezier(.23,1,.32,1)',y:'cubic-bezier(.19919,.01064,.27921,.91025)'}

// ── значки ──
const penMark=(side,width,draw,from=0)=>`<svg width="${side}" height="${side}" viewBox="${from} ${from} ${side} ${side}" fill="none" stroke="currentColor" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${draw}</svg>`
const PEN_MARK={
 arrow:penMark(36,3.5,'<path d="M18 33.4V2.8M6.4 14.4 18 2.8l11.6 11.6"/>'),
 // Те же рисунки, что в приложении (ios/STAR/Record/Marks.swift); у зачёркнутой молнии с одной стороны черты просвет.
 bin:penMark(24,1.33,'<path d="M4.55 6h14.9M8.95 5.9V4.6Q8.95 2.95 10.6 2.95h2.8Q15.05 2.95 15.05 4.6v1.3M6.05 6.1l.8 11.6Q7.05 20 9.2 20h5.6Q16.95 20 17.15 17.7l.8-11.6M9 9l.5 8M12 9v8M15 9l-.5 8"/>'),
 flip:penMark(26,1.33,'<path d="M-11.35 -4.3A3.2 3.2 0 0 1 -8.15 -7.5H-6.55A1.3 1.3 0 0 0 -5.62 -7.9L-3.88 -9.7A1.3 1.3 0 0 1 -2.95 -10.1H2.95A1.3 1.3 0 0 1 3.88 -9.7L5.62 -7.9A1.3 1.3 0 0 0 6.55 -7.5H8.15A3.2 3.2 0 0 1 11.35 -4.3V5.55A3.2 3.2 0 0 1 8.15 8.75H-8.15A3.2 3.2 0 0 1 -11.35 5.55ZM-3.67 -3.47A5.05 5.05 0 0 1 4.94 -1.07M3.67 3.47A5.05 5.05 0 0 1 -4.94 1.07"/><path fill="currentColor" stroke-width=".5" d="M3 -.75H6.8L4.9 1.5ZM-3 .75H-6.8L-4.9 -1.5Z"/>',-13),
 bolt:penMark(26,1.33,'<path fill="currentColor" d="M1.9 -9.76A1.05 1.05 0 0 1 3.67 -8.74L1.65 -2.32A.5 .5 0 0 0 2.12 -1.67H5.21A1.05 1.05 0 0 1 5.98 .09L-2.9 9.76A1.05 1.05 0 0 1 -4.67 8.74L-2.65 2.32A.5 .5 0 0 0 -3.12 1.67H-6.21A1.05 1.05 0 0 1 -6.98 -.09Z"/>',-13),
 dark:penMark(26,1.33,'<path stroke-linecap="butt" d="M-4.08 -3.26L1.9 -9.76A1.05 1.05 0 0 1 3.67 -8.74L1.65 -2.32A.5 .5 0 0 0 2.12 -1.67H5.21A1.05 1.05 0 0 1 5.98 .09L2.77 3.59M1.69 4.77L-2.9 9.76A1.05 1.05 0 0 1 -4.67 8.74L-2.65 2.32A.5 .5 0 0 0 -3.12 1.67H-6.21A1.05 1.05 0 0 1 -6.98 -.09L-5.16 -2.08"/><path d="M-9.5 -9.45L10.6 10.85"/>',-13),
 play:'<svg width="11" height="12" viewBox="0 0 11 12" fill="currentColor" aria-hidden="true"><path d="M.6 1.6v8.8c0 1 1 1.5 1.8 1l7.2-4.3c.9-.5.9-1.7 0-2.2L2.4.6C1.6.1.6.6.6 1.6z"/></svg>',
 pause:'<svg width="11" height="12" viewBox="0 0 11 12" fill="currentColor" aria-hidden="true"><rect x=".9" y=".6" width="3.3" height="10.8" rx="1"/><rect x="6.8" y=".6" width="3.3" height="10.8" rx="1"/></svg>',
 mute:penMark(14,1.3,'<path fill="currentColor" d="M2 5.3h1.8l3.1-2.5v8.4L3.8 8.7H2z"/><path d="m9 5.4 3.2 3.2M12.2 5.4 9 8.6"/>'),
}
const penPart=html=>{const box=document.createElement('div');box.innerHTML=html;return box.firstElementChild}
// Копия вместе со снимками: сам по себе холст копируется пустым.
function penTwin(el){
 const twin=el.cloneNode(true),from=el.querySelectorAll('canvas')
 twin.querySelectorAll('canvas').forEach((it,i)=>{if(from[i].width&&from[i].height)it.getContext('2d').drawImage(from[i],0,0)})
 return twin
}

// ── палец: куда увели и что это значит ──
const PEN_HOLD=190,PEN_TWICE=400                                  // держат дольше — запись; второе касание так скоро — дрогнул палец
function penSlip(x,y){
 const left=Math.max(0,-x),up=Math.max(0,-y)
 // По дороге: далеко влево — отмена, высоко вверх — замок, отпускать не надо. Чем дальше влево, тем меньше круг; слова уходят от
 // пальца вдвое медленнее, чем он идёт.
 return{left,up,now:left>150?'cancel':up>110?'lock':null,scale:Math.max(.4,1-left/300),hint:Math.max(0,left-8)/2}
}
// Отпустили: решает сторона, в которую увели дальше; хватит и короткого броска. Скорость — точек в секунду.
const penFate=({left,up},[vx,vy])=>left>up?(left>100||vx<-400?'cancel':'send'):up>60||up>0&&vy<-400?'lock':'send'

// ── что записываем ──
const PEN_BEATS=40                                                // столько раз в секунду запоминаем громкость
const penLength=clips=>clips.reduce((sum,c)=>sum+c.end-c.start,0)
const penDrop=stream=>stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})
// Микрофон отдаёт звук как есть: браузер его не усиливает, не давит шум и не трогает громкость в системе — иначе первая фраза
// выходила тише остальных. Громкость выравнивает сервер (team_sound).
const PEN_MIC={channelCount:{ideal:1},echoCancellation:false,noiseSuppression:false,autoGainControl:false}
const penLens=side=>({facingMode:{ideal:side},width:{ideal:480},height:{ideal:480},aspectRatio:{ideal:1},frameRate:{ideal:30,max:30}})
const PEN_FILES={'audio/webm':'voice.webm','audio/mp4':'voice.m4a','audio/ogg':'voice.ogg','video/webm':'round.webm','video/mp4':'round.mp4'}

// Самая высокая точка волны за последние сотые доли секунды, от нуля до единицы.
function penEar(stream){
 let ctx,look,wave
 try{
  ctx=new(window.AudioContext||window.webkitAudioContext)()
  look=ctx.createAnalyser()
  look.fftSize=1024
  wave=new Float32Array(look.fftSize)
  ctx.createMediaStreamSource(stream).connect(look)
  ctx.resume().catch(()=>{})
 }catch{look=null}
 return{
  peak(){
   if(!look)return 0
   look.getFloatTimeDomainData(wave)
   let top=0
   for(const x of wave)top=Math.max(top,Math.abs(x))
   return Math.min(1,top)
  },
  close(){ctx?.close().catch(()=>{})}
 }
}

// Камера кружка. В ролик идёт не сама камера, а холст с её серединой, и в круге виден он же: снимок на паузе, в полёте и в
// сообщении — одна и та же картинка, а камеру меняют, не обрывая записи.
const PEN_SIDE=480
function penEye(){
 const film=document.createElement('video'),canvas=document.createElement('canvas')
 film.muted=film.playsInline=true
 canvas.width=canvas.height=PEN_SIDE
 const ctx=canvas.getContext('2d',{alpha:false})
 let stream=null,front=true,zoom=1,quit=()=>{}
 function draw(from=film,mirror=front,near=zoom){
  const w=from.videoWidth,h=from.videoHeight
  if(!w||from.readyState<2)return
  const side=Math.min(w,h)/near
  ctx.setTransform(mirror?-1:1,0,0,1,mirror?PEN_SIDE:0,0)
  ctx.drawImage(from,(w-side)/2,(h-side)/2,side,side,0,0,PEN_SIDE,PEN_SIDE)
 }
 function watch(){
  let on=true,id=0
  const byFrame=!!film.requestVideoFrameCallback
  const next=()=>{
   if(!on)return
   draw()
   id=byFrame?film.requestVideoFrameCallback(next):setTimeout(next,33)
  }
  next()
  return()=>{on=false;byFrame?film.cancelVideoFrameCallback(id):clearTimeout(id)}
 }
 async function look(){
  quit()
  film.srcObject=stream
  await film.play()
  if(film.readyState<2||!film.videoWidth)await new Promise(done=>film.addEventListener('loadeddata',done,{once:true}))
  const track=stream.getVideoTracks()[0],side=track?.getSettings?.().facingMode
  front=side?side!=='environment':!/environment|\b(back|rear|world)\b|задн|основн|тылов/i.test(track?.label||'')
  quit=watch()
 }
 return{
  film,canvas,draw,
  get isFront(){return front},
  zoom(k){zoom=Math.max(1,Math.min(4,k))},
  async open(own){
   stream=own
   await look()
   // Первые кадры камера ещё ловит свет.
   await new Promise(done=>setTimeout(done,150))
   return new MediaStream([...canvas.captureStream(30).getVideoTracks(),...own.getAudioTracks()])
  },
  // Второй камеры телефон не даст, пока первая занята: сначала отпускаем её. Не открылась другая — возвращаем прежнюю.
  async flip(){
   const own=stream,old=own.getVideoTracks()[0],lost=old.onended,was=front?'user':'environment'
   const open=async side=>{
    const next=(await navigator.mediaDevices.getUserMedia({video:penLens(side)})).getVideoTracks()[0]
    if(stream!==own)return next.stop()
    own.addTrack(next)
    next.onended=lost
    zoom=1
    await look()
   }
   quit()
   own.removeTrack(old)
   old.onended=null
   old.stop()
   try{await open(front?'environment':'user')}catch{if(stream===own)await open(was)}
  },
  light(on){stream?.getVideoTracks()[0]?.applyConstraints?.({advanced:[{torch:on}]}).catch(()=>{})},
  get hasLight(){return front||!!stream?.getVideoTracks()[0]?.getCapabilities?.().torch},
  close(){
   quit()
   stream=null
   film.srcObject=null
  }
 }
}

// Запись с начала до готового файла. Встали на паузу — кусок кончился, дальше пишется следующий; склеивает их отправка.
function penTake(round){
 const most=round?59.5:120,least=round?1:.5,eye=round?penEye():null
 let clips=[],live=null,turn=0,closing=Promise.resolve(),loud=0,level=0
 const own={round,most,least,eye,onBreak(){},onSight(){},open,hear,close,select,save,
  get seconds(){return penLength(clips)+running()},
  get level(){return live?.at?level:0},
  get isOpen(){return !!live?.at},
  cut(part){clips=select(part)},
  // Рисунок звука, от нуля до единицы. Тихая запись тоже видна, а один хлопок не прижимает остальное к полу.
  bars(count){
   const all=tops(count,[0,own.seconds]),full=Math.max(.01,1.8*all.reduce((a,b)=>a+b,0)/count)
   return all.map(x=>Math.min(1,x/full))
  },
  // То же для сообщения — той же мерой, что у сервера: самое громкое место — единица.
  peaks(count,part){
   const all=tops(count,part),full=Math.max(.01,...all)
   return all.map(x=>x/full)
  }
 }
 const running=()=>live?.at?Math.max(0,Math.min(most-penLength(clips),(performance.now()-live.at)/1000)):0
 async function open(){
  const mine=++turn,stream=await navigator.mediaDevices.getUserMedia({audio:PEN_MIC,video:round&&penLens('user')})
  // Пока телефон думал, запись закрыли: микрофон не должен остаться включённым.
  if(mine!==turn)return penDrop(stream)
  const job=live={stream,chunks:[],peaks:[],at:0},lost=()=>{if(live===job)own.onBreak()}
  try{
   for(const track of stream.getTracks())track.onended=lost
   const input=round?await eye.open(stream):stream
   if(live!==job)return
   const types=round?['video/webm;codecs=vp8,opus','video/mp4','video/webm']:['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm']
   const type=types.find(t=>MediaRecorder.isTypeSupported?.(t))
   // Кружок целиком обязан уложиться в десять мегабайт: минута при 0,9 Мбит/с картинки и 64 кбит/с звука — около семи.
   const rec=job.rec=new MediaRecorder(input,{...(type&&{mimeType:type}),audioBitsPerSecond:round?64000:128000,...(round&&{videoBitsPerSecond:900000})})
   rec.ondataavailable=e=>{if(e.data.size)job.chunks.push(e.data)}
   rec.onerror=lost
   rec.start()
   job.at=performance.now()
   job.ear=penEar(stream)
   own.onSight()
  }catch(error){
   if(live===job){live=null;shut(job)}
   throw error
  }
 }
 function shut(job){
  job.ear?.close()
  eye?.close()
  penDrop(job.stream)
 }
 // Раз в кадр. Полный круг — самое громкое за последние секунды: микрофоны в браузерах разнятся на порядки.
 function hear(){
  if(!live?.at)return
  const peak=live.ear.peak(),all=live.peaks,beat=Math.floor(running()*PEN_BEATS)
  loud=Math.max(peak,loud*.998,.01)
  level=.7*peak/loud
  while(all.length<beat)all.push(peak)
  all[beat]=Math.max(all[beat]||0,peak)
 }
 // Микрофон и камера гаснут сразу, файл браузер дописывает ещё миг: кусок уже на счету, а файл к нему придёт.
 function close(){
  const job=live,length=running()
  turn++
  live=null
  if(!job)return closing
  const clip={file:null,duration:length,start:0,end:length,peaks:job.peaks}
  if(job.at)clips.push(clip)
  return closing=new Promise(done=>{
   const end=()=>{
    const type=(job.rec?.mimeType||job.chunks[0]?.type||'').split(';')[0]
    if(job.chunks.length&&PEN_FILES[type])clip.file=new File(job.chunks,PEN_FILES[type],{type})
    else clips=clips.filter(c=>c!==clip)
    done()
   }
   if(!job.at){shut(job);return done()}
   const wait=setTimeout(end,4000)
   job.rec.onstop=()=>{clearTimeout(wait);end()}
   try{if(job.rec.state!=='inactive')job.rec.stop()}catch{}
   shut(job)
  })
 }
 function select([from,to]){
  const some=[]
  let offset=0
  for(const clip of clips){
   const start=clip.start+Math.max(0,from-offset),end=Math.min(clip.end,clip.start+to-offset)
   if(end>start+1e-6)some.push({...clip,start,end})
   offset+=clip.end-clip.start
  }
  return some
 }
 function tops(count,[from,to]){
  const at=s=>Math.round(s*PEN_BEATS)
  const all=clips.flatMap(c=>c.peaks.slice(at(c.start),Math.max(at(c.start)+1,at(c.end)))).slice(at(from),Math.max(at(from)+1,at(to)))
  return Array.from({length:count},(_,i)=>{
   const first=Math.floor(i*all.length/count)
   return Math.max(0,...all.slice(first,Math.max(first+1,Math.floor((i+1)*all.length/count))))
  })
 }
 // Нетронутая запись уходит как есть, обрезанную и дописанную браузер собирает заново (exportRecording пакета).
 async function save(part,signal){
  await closing
  const some=select(part),[one]=some
  if(!one)throw Error('Записи нет')
  if(some.length===1&&one.start<1e-6&&one.end>one.duration-1e-3)return one.file
  return round?penPress(some,signal):exportRecording(some,{signal})
 }
 return own
}
// Кружок собирается на ходу ролика, кадр за кадром: по одному и только на виду — в спрятанной странице кадры встают.
let penPressing=Promise.resolve()
function penPress(clips,signal){
 const job=penPressing.then(async()=>{
  for(;;){
   while(document.hidden)await new Promise(done=>document.addEventListener('visibilitychange',done,{once:true}))
   const away=new AbortController(),stop=()=>{if(document.hidden||signal?.aborted)away.abort()}
   document.addEventListener('visibilitychange',stop)
   signal?.addEventListener('abort',stop)
   stop()
   try{return await exportRecording(clips,{video:true,signal:away.signal})}
   catch(error){if(signal?.aborted||!away.signal.aborted)throw error}
   finally{
    document.removeEventListener('visibilitychange',stop)
    signal?.removeEventListener('abort',stop)
   }
  }
 })
 penPressing=job.catch(()=>{})
 return job
}

// ── проиграть то, что есть ──
function penSound(file){
 const sound=new Audio(),url=URL.createObjectURL(file)
 let on=false
 sound.preload='auto'
 sound.src=url
 return{
  get isPlaying(){return on},get isOver(){return sound.ended},
  get time(){return sound.currentTime},set time(s){sound.currentTime=s},
  play(){on=true;sound.play().catch(()=>{on=false})},
  pause(){on=false;sound.pause()},
  close(){on=false;sound.pause();sound.removeAttribute('src');sound.load();URL.revokeObjectURL(url)}
 }
}
// У каждого куска кружка свой ролик: следующий уже стоит на своём первом кадре.
function penReel(clips,box){
 let length=0,at=0,on=false,quiet=true
 const reels=clips.map(clip=>{
  const el=document.createElement('video'),reel={el,url:URL.createObjectURL(clip.file),from:length,start:clip.start,length:clip.end-clip.start}
  length+=reel.length
  el.muted=el.playsInline=true
  el.preload='auto'
  el.src=reel.url
  if(clip.start)el.currentTime=clip.start
  box.append(el)
  return reel
 })
 const run=()=>{const {el}=reels[at];el.play().catch(()=>{if(reels[at].el===el&&el.paused)on=false})}
 function show(i){
  if(i===at)return
  reels[at].el.pause()
  at=i
  reels.forEach((r,n)=>{r.el.style.visibility=n===i?'':'hidden'})      // '' — виден, пока виден сам круг
  if(on)run()
 }
 reels.forEach((r,n)=>{r.el.style.visibility=n?'hidden':''})
 return{
  get isPlaying(){return on},get isOver(){return at===reels.length-1&&reels[at].el.ended},
  get time(){const r=reels[at];return r.from+Math.max(0,Math.min(r.length,r.el.currentTime-r.start))},
  set time(s){
   const i=Math.max(0,reels.findLastIndex?reels.findLastIndex(r=>s>=r.from-1e-6):reels.filter(r=>s>=r.from-1e-6).length-1),r=reels[i]
   r.el.currentTime=r.start+Math.max(0,s-r.from)
   show(i)
  },
  get picture(){return reels[at].el},
  get quiet(){return quiet},set quiet(x){quiet=x;for(const r of reels)r.el.muted=x},
  // Кусок кончился — следующий.
  keep(){
   const r=reels[at]
   if(on&&at<reels.length-1&&(r.el.ended||r.el.currentTime>=r.start+r.length-.01)){
    reels[at+1].el.currentTime=reels[at+1].start
    show(at+1)
   }
  },
  ready:new Promise(done=>{const {el}=reels[0];el.readyState>1?done():el.addEventListener('loadeddata',done,{once:true})}),
  play(){on=true;if(reels[at].el.ended)reels[at].el.currentTime=reels[at].start;run()},
  pause(){on=false;reels[at].el.pause()},
  close(){
   on=false
   for(const {el,url} of reels){el.pause();el.removeAttribute('src');el.load();el.remove();URL.revokeObjectURL(url)}
  }
 }
}
// Кадры ролика через равные доли — полосе прослушивания.
async function penPictures(clips,film,count,alive){
 const el=document.createElement('video'),ctx=film.getContext('2d'),side=film.height,whole=penLength(clips)
 const once=name=>new Promise((done,fail)=>{el.addEventListener(name,done,{once:true});setTimeout(fail,4000)})
 el.muted=el.playsInline=true
 let i=0,offset=0
 try{
  for(const clip of clips){
   const url=URL.createObjectURL(clip.file),loaded=once('loadeddata')
   el.src=url
   await loaded
   for(;i<count&&(i+.5)*whole/count<offset+clip.end-clip.start;i++){
    const moved=once('seeked')
    el.currentTime=clip.start+(i+.5)*whole/count-offset
    await moved
    if(!alive())return URL.revokeObjectURL(url)
    const near=Math.min(el.videoWidth,el.videoHeight)
    ctx.drawImage(el,(el.videoWidth-near)/2,(el.videoHeight-near)/2,near,near,i*side,0,side,side)
   }
   offset+=clip.end-clip.start
   URL.revokeObjectURL(url)
  }
 }catch{}finally{el.removeAttribute('src');el.load()}
}

// ── полоса на месте поля: точка, время, «влево — отмена»; заперли — «Отмена» ──
function penBar(box){
 const $=s=>box.querySelector(s)
 const pane=$('.penPane'),face=$('.penFace'),dot=$('.penDot'),clock=$('.penClock'),hint=$('.penHint'),slide=$('.penSlide'),words=$('.penWords'),tip=$('.penSway>svg'),stop=$('.penStop')
 let seat=null,where='field',isLocked=false
 const places={field:s=>[s.field.x,s.field.w],bar:s=>[s.clip.x,s.field.x+s.field.w-s.clip.x],strip:s=>[s.field.x,s.key.x+s.key.w-s.field.x]}
 // Точка и время держатся левого края полосы.
 function span(name,how){
  const [x,w]=places[where=name](seat)
  penGo(pane,'left',x,how)
  penGo(pane,'width',w,how)
  penGo(face,'translate',[x-seat.clip.x,0],how)
 }
 return{
  dot,
  // Слова — посередине ряда, а на самом узком экране — сразу за временем.
  place(next){seat=next;seat.mid=Math.max(next.wide/2,next.clip.x+122+hint.offsetWidth/2);hint.style.left=seat.mid+'px';span(where)},
  // Поле растягивается на место скрепки, и в нём появляется запись.
  appear(locked,fresh=true){
   isLocked=locked
   if(fresh){span('field');penGo(pane,'opacity',1,{from:0,ms:120})}
   span('bar',{spring:PEN_BAR})
   dot.classList.add('on')
   penGo(dot,'opacity',1)
   penGo(dot,'scale',1,{from:.3,ms:150})
   penGo(clock,'scale',1)
   penGo(clock,'opacity',1,{from:0,ms:350})
   penGo(hint,'translate',[0,0])
   hint.style.opacity=locked?0:1
   for(const [el,name,to] of [[words,'translate',[0,0]],[words,'scale',1],[words,'opacity',1],[tip,'opacity',1],[stop,'translate',[0,0]],[stop,'scale',1]])penGo(el,name,to)
   stop.disabled=!locked
   penGo(stop,'opacity',locked?1:0,locked?{from:0,ms:250}:{})
   penGo(slide,'opacity',1,{from:0,ms:250})
   if(!locked)penGo(slide,'translate',[0,0],{from:[seat.key.x+seat.key.w/2-seat.mid,0],spring:{speed:15,calm:.9}})
  },
  tick(seconds){
   const all=Math.floor(seconds*100),two=n=>String(n).padStart(2,'0')
   clock.textContent=Math.floor(all/6000)+':'+two(Math.floor(all/100)%60)+','+two(all%100)
  },
  // Палец ведут влево: слова уходят за ним и гаснут у самого времени.
  drag(way){
   if(isLocked)return
   hint.style.translate=-way+'px 0'
   hint.style.opacity=Math.max(0,Math.min(1,(seat.mid-way-hint.offsetWidth/2-seat.clip.x-110)/10))
  },
  lock(){
   isLocked=true
   penGo(tip,'opacity',0,{ms:150})
   penGo(words,'translate',[0,-22],{ms:250})
   penGo(words,'scale',.25,{ms:250})
   penGo(words,'opacity',0,{ms:200})
   penGo(hint,'translate',[0,0],{ms:200})
   stop.disabled=false
   penGo(stop,'opacity',1,{from:0,ms:200})
   penGo(stop,'translate',[0,0],{from:[0,22],spring:{speed:20,calm:.9}})
   penGo(stop,'scale',1,{from:.25,spring:{speed:20,calm:.9}})
  },
  // Запись кончилась. Отменили — точку уже ведёт корзина: своя ждёт, пока появится та.
  empty(isCancelled){
   dot.classList.remove('on')
   stop.disabled=true
   if(isCancelled)penGo(dot,'opacity',0,{from:1,ms:30,wait:40})
   else{penGo(dot,'scale',.3,{ms:150});penGo(dot,'opacity',0,{ms:150})}
   penGo(clock,'scale',.5,{ms:200})
   penGo(clock,'opacity',0,{ms:180})
   penGo(slide,'opacity',0,{ms:150})
   penGo(stop,'opacity',0,{ms:150})
  },
  strip:()=>span('strip',{spring:{speed:20.5,calm:.9}}),
  // Полоса уступает место полю.
  leave(){
   span('field',{spring:{speed:23,calm:.95}})
   penGo(pane,'opacity',0,{ms:220})
  }
 }
}

// ── круг записи: ядро и две волны, которые дышат от голоса ──
// Волна — замкнутая линия через восемь точек, и все они то и дело уходят к новым местам.
function penWave(){
 const count=8,turn=2*Math.PI/count,pull=4/3*Math.tan(Math.PI/2/count)/(2*Math.sin(turn))
 const shuffle=()=>Array.from({length:count},(_,i)=>{
  const far=(1/1.1+Math.random()*(1-1/1.1))/2,angle=(i+Math.random()*.1-.05)*turn
  return[Math.cos(angle)*far,Math.sin(angle)*far]
 })
 let from=shuffle(),to=shuffle(),way=Math.random()
 return(ctx,time,side,speed)=>{
  way+=time*speed
  if(way>=1){way%=1;from=to;to=shuffle()}
  const k=way*way*(3-2*way),dots=from.map(([x,y],i)=>[(x+(to[i][0]-x)*k)*side,(y+(to[i][1]-y)*k)*side])
  const at=i=>dots[(i+count)%count]
  ctx.beginPath()
  ctx.moveTo(...dots[0])
  dots.forEach(([x,y],i)=>{
   const before=at(i-1),next=at(i+1),after=at(i+2)
   ctx.bezierCurveTo(x+(next[0]-before[0])*pull,y+(next[1]-before[1])*pull,next[0]-(after[0]-x)*pull,next[1]-(after[1]-y)*pull,...next)
  })
  ctx.closePath()
 }
}
const PEN_ORB={side:220,core:99,room:272}
function penOrb(box,paint){
 const $=s=>box.querySelector(s),it=$('.penOrb'),body=$('.penBody'),sea=$('.penSea'),core=$('.penCore'),[sign,arrow]=core.children
 const ctx=sea.getContext('2d'),outer=penWave(),middle=penWave()
 const sharp=Math.min(3,window.devicePixelRatio||1)
 sea.width=sea.height=PEN_ORB.room*sharp
 // Круг догоняет палец за несколько кадров; swell — насколько раскрыты волны: они растут при появлении.
 let level=0,shown=0,swell=0,isLocked=false
 const lean={x:0,y:0},at={x:0,y:0,small:1}
 function home(){at.x=at.y=0;at.small=1}
 return{
  get rise(){return -lean.y},
  // Само ядро, где его видно сейчас.
  get disk(){return core.getBoundingClientRect()},
  hear(x){level=x},
  follow(slip){at.x=-slip.left;at.y=-slip.up;at.small=slip.scale},
  tick(time){
   const near=1-.7**(time*60)
   lean.x+=(at.x-lean.x)*near
   lean.y+=(at.y-lean.y)*near
   shown+=(level-shown)*(1-.9**(time*60))
   swell=Math.min(1,swell+time/.35)
   it.style.transform=`translate(${(lean.x*at.small).toFixed(2)}px,${lean.y.toFixed(2)}px) scale(${at.small.toFixed(4)})`
   const own=PEN_ORB.core/PEN_ORB.side,wide=Math.max(own,(.627+.551*shown)*(.72+.28*swell)),speed=.9+3.1*shown
   ctx.setTransform(sharp,0,0,sharp,sea.width/2,sea.height/2)
   ctx.clearRect(-PEN_ORB.room/2,-PEN_ORB.room/2,PEN_ORB.room,PEN_ORB.room)
   ctx.lineWidth=.66
   for(const [wave,part,see] of [[outer,wide,.22],[middle,Math.sqrt(own*wide),.34]]){
    wave(ctx,time,PEN_ORB.side*part,speed)
    ctx.globalAlpha=see
    ctx.fillStyle=paint
    ctx.fill()
    ctx.globalAlpha=.16
    ctx.strokeStyle='#fff'
    ctx.stroke()
   }
  },
  appear(locked){
   isLocked=locked
   swell=0
   home()
   penGo(body,'scale',1,{from:.2,spring:PEN_POP})
   penGo(body,'opacity',1,{from:0,ms:100})
   penGo(arrow,'opacity',locked?1:0)
   penGo(arrow,'scale',1)
   penGo(sign,'opacity',locked?0:1)
   penGo(sign,'scale',1)
  },
  // Заперли: круг возвращается на место, вместо микрофона — стрелка.
  lock(){
   if(isLocked)return
   isLocked=true
   home()
   penGo(arrow,'opacity',1,{ms:200})
   penGo(arrow,'scale',1,{from:.3,spring:{speed:22,calm:.8}})
   penGo(sign,'opacity',0,{ms:200})
   penGo(sign,'scale',.01,{ms:200})
  },
  vanish(){penGo(body,'scale',.2,{ms:180});penGo(body,'opacity',0,{ms:180})},
  // Пауза: круг съёживается в кнопку «отправить».
  shrink(){penGo(body,'scale',.33,{ms:180});penGo(body,'opacity',0,{ms:50,wait:130})},
  // Летит в сообщение и на первых же кадрах становится его кнопкой: другой цвет, а вместо микрофона — крестик в кольце.
  fly({to,paint,ink,face}){
   if(!to)return penGo(body,'opacity',0,{ms:90})
   const from=core.getBoundingClientRect(),{ms,x,y}=PEN_FLIGHT
   const halt=penPart('<span class="penHalt"></span>')
   halt.innerHTML=face
   Object.assign(halt.style,{background:paint,color:ink})
   core.append(halt)
   penGo(halt,'opacity',1,{from:0,ms:80})
   penGo(sea,'opacity',0,{ms:100})
   penGo(it,'translate',[to.left+to.width/2-from.left-from.width/2,0],{from:[0,0],ms,ease:x})
   penGo(body,'translate',[0,(to.top+to.height/2-from.top-from.height/2)/at.small],{from:[0,0],ms,ease:y})
   penGo(body,'scale',to.width/from.width,{from:1,ms,ease:y})
   // Прилетел — под ним уже такая же кнопка сообщения.
   penGo(body,'opacity',0,{from:1,ms:100,wait:ms+50})
  }
 }
}

// ── замок над кругом: ведут палец вверх — закрывается, закрылся — стал паузой ──
function penLatch(box){
 const $=s=>box.querySelector(s),it=$('.penLatch'),pane=$('.penShell'),face=$('.penIn'),lock=$('.penLock'),bow=$('.penBow'),tip=$('.penLatchTip'),key=$('.penPause'),bars=key.firstElementChild
 let isShut=false,seen=-1
 // Стекло гаснет само по себе: под общей прозрачностью оно перестало бы мутить то, что под ним.
 const fade=(to,how)=>{for(const el of [pane,face])penGo(el,'opacity',to,how)}
 function turn(way){
  if(isShut||way===seen)return
  seen=way
  const top=14-5.5-4.4*(1-way)
  pane.style.top=40*way+'px'
  pane.style.height=72-32*way+'px'
  lock.style.translate='0 '+31.75*way+'px'
  bow.setAttribute('d',`M6.5 14V${(top+5.5).toFixed(2)}a5.5 5.5 0 0 1 11 0V14`)
  tip.style.opacity=Math.max(0,1-1.6*way)
  tip.style.scale=Math.max(.05,1-1.5*way)+' 1'
 }
 function shut(on){
  isShut=on
  key.disabled=!on
  it.classList.toggle('shut',on)
 }
 return{
  turn,
  appear(locked){
   shut(false)
   seen=-1
   for(const el of [lock,bars]){penGo(el,'scale',1);penGo(el,'opacity',el===lock?1:0)}
   lock.style.rotate='none'
   penGo(pane,'top',0)
   penGo(pane,'height',72)
   turn(locked?1:0)
   penGo(it,'scale',1)
   penGo(it,'translate',[0,0],{from:[0,locked?36:100],spring:PEN_POP})
   fade(1,{from:0,ms:150})
   if(!locked)return
   shut(true)
   penGo(lock,'opacity',0)
   penGo(bars,'opacity',1)
  },
  shut(){
   shut(true)
   penGo(pane,'top',40,{ms:200})
   penGo(pane,'height',40,{ms:200})
   penGo(tip,'opacity',0,{ms:100})
   penGo(lock,'translate',[0,31.75],{ms:120})
   penGo(lock,'scale',.55,{ms:180})
   penGo(lock,'opacity',0,{ms:120,wait:60})
   if(!penStill())lock.animate({rotate:['0deg','45deg']},{duration:180,easing:'ease-in-out',fill:'forwards'})
   penGo(bars,'opacity',1,{from:0,ms:120,wait:80})
   penGo(bars,'scale',1,{from:.4,spring:{speed:24,calm:.7},wait:60})
  },
  vanish(){
   shut(false)
   penGo(it,'translate',[0,100],{ms:180})
   penGo(it,'scale',.2,{ms:180})
   fade(0,{ms:160})
  },
  // Пауза уступает место кнопке «дальше»: она встаёт чуть ниже.
  give(){
   shut(false)
   penGo(it,'scale',.6,{ms:180})
   fade(0,{ms:150})
  }
 }
}

// ── полоса прослушивания: столбики голоса или кадры ролика, края для обрезки, посередине — «слушать» и время ──
const PEN_CUT={knob:16,pitch:3}
function penCut(box,{round,feel,onPlay,onSeek,onTrim}){
 const $=s=>box.querySelector(s),it=$('.penCut'),film=$('.penFilm'),fill=$('.penFill'),pill=$('.penPill'),[mark,time]=pill.children
 const lines=[...it.querySelectorAll('.penLines')],[,ahead,past]=lines,veils=[...it.querySelectorAll('.penVeil')],grips=[...it.querySelectorAll('.penGrip')]
 let length=0,part=[0,0],now=0,wide=0,high=0,grab=null,looks=''
 const least=()=>Math.min(length,Math.max(1,56*length/Math.max(1,wide)))
 const x=s=>PEN_CUT.knob+(wide-2*PEN_CUT.knob)*(length?s/length:0)
 const when=x=>Math.max(0,Math.min(length,(x-PEN_CUT.knob)/Math.max(1,wide-2*PEN_CUT.knob)*length))
 const canTrim=()=>length>=2
 const stamp=s=>Math.floor(s/60)+':'+String(s%60).padStart(2,'0')
 function move(edge,s){
  part=edge?[part[0],Math.min(length,Math.max(s,part[0]+least()))]:[Math.max(0,Math.min(s,part[1]-least())),part[1]]
 }
 function lay(){
  const left=x(part[0]),right=x(part[1]),narrow=right-left<70
  fill.style.left=left-PEN_CUT.knob+'px'
  fill.style.width=right-left+2*PEN_CUT.knob+'px'
  ahead.style.clipPath=`inset(0 ${wide-right-2}px 0 ${left-2}px)`
  veils[0].style.width=Math.max(0,left-8)+'px'
  veils[1].style.width=Math.max(0,wide-right-8)+'px'
  pill.style.left=(left+right)/2-(narrow?13.5:31.5)+'px'
  pill.classList.toggle('narrow',narrow)
  grips.forEach((el,i)=>{
   el.hidden=!canTrim()
   el.style.left=(i?right+3:left-6)+'px'
   el.setAttribute('aria-valuemax',length.toFixed(1))
   el.setAttribute('aria-valuenow',part[i].toFixed(1))
   el.setAttribute('aria-valuetext',stamp(Math.round(part[i])))
  })
  pass()
 }
 function pass(){
  const from=x(part[0])-2,to=now>part[0]?Math.max(from,Math.min(x(part[1])+2,x(now))):from
  past.style.clipPath=`inset(0 ${wide-to}px 0 ${from}px)`
 }
 // Столбики — точки, вытянутые вверх и вниз от середины.
 function draw(bars){
  const d=bars.map((bar,i)=>{const half=Math.max(.01,bar*13-2)/2;return`M${21+i*PEN_CUT.pitch} ${high/2-half}v${2*half}`}).join('')
  for(const svg of lines)svg.firstElementChild.setAttribute('d',d)
 }
 function follow(place,isDone){
  if(grab.edge==null)return onSeek(Math.max(part[0],Math.min(part[1],when(place))),isDone)
  const before=part.join()
  move(grab.edge,when(place+grab.slack))
  if(before!==part.join()&&(part[1]-part[0]<=least()+1e-6||part[0]<=0&&part[1]>=length))feel('selection')
  now=part[0]
  lay()
  onTrim(grab.edge,isDone)
 }
 const place=e=>e.clientX-it.getBoundingClientRect().left
 it.onpointerdown=e=>{
  if(!e.isPrimary||e.button||grab||!length)return
  it.setPointerCapture?.(e.pointerId)
  grab={id:e.pointerId,down:place(e),edge:null,slack:0,isOn:false}
 }
 // За край берутся там, где лёг палец: быстрый палец к началу движения уже далеко от него.
 it.onpointermove=e=>{
  if(grab?.id!==e.pointerId)return
  const now=place(e)
  if(!grab.isOn){
   if(Math.abs(now-grab.down)<5)return
   const ways=part.map((s,i)=>Math.abs(grab.down-x(s)-(i?8:-8))),edge=ways[0]<ways[1]?0:1
   if(canTrim()&&ways[edge]<24)Object.assign(grab,{edge,slack:x(part[edge])-grab.down})
   grab.isOn=true
   feel('selection')
   penGo(pill,'opacity',0,{ms:200})
  }
  follow(now,false)
 }
 const end=e=>{
  if(grab?.id!==e.pointerId)return
  if(grab.isOn){follow(place(e),true);penGo(pill,'opacity',1,{ms:300})}
  else if(e.type==='pointerup'&&!round)onPlay()
  grab=null
 }
 it.onpointerup=it.onpointercancel=end
 pill.onclick=e=>{if(!e.detail)onPlay()}                           // с клавиатуры; касание ловит сама полоса
 grips.forEach((el,i)=>el.onkeydown=e=>{
  const step={ArrowLeft:-1,ArrowRight:1}[e.key]
  if(!step)return
  e.preventDefault()
  move(i,part[i]+step*(e.shiftKey?1:.1))
  now=part[0]
  lay()
  onTrim(i,true)
 })
 return{
  film,
  get part(){return part},
  get isWhole(){return part[0]<=0&&part[1]>=length},
  get bars(){return Math.max(8,Math.floor((it.offsetWidth-42)/PEN_CUT.pitch)+1)},
  // Кадры квадратные: сколько их поместится.
  get tiles(){return Math.max(1,Math.ceil(it.offsetWidth/Math.max(1,it.offsetHeight)))},
  open(seconds,bars){
   wide=it.offsetWidth
   high=it.offsetHeight
   length=seconds
   part=[0,length]
   now=0
   draw(bars)
   lay()
   this.show(0,false)
  },
  place(){if(length&&it.offsetWidth!==wide){wide=it.offsetWidth;lay()}},
  show(s,isPlaying){
   now=s
   pass()
   const begun=isPlaying||now>part[0]+.01,left=Math.max(0,begun?now-part[0]:part[1]-part[0]),text=stamp(begun?Math.floor(left):Math.round(left))
   if(looks===text+isPlaying)return
   if(!looks.endsWith(isPlaying))mark.innerHTML=isPlaying?PEN_MARK.pause:PEN_MARK.play
   looks=text+isPlaying
   time.textContent=text
   pill.setAttribute('aria-label',isPlaying?'Пауза':'Слушать')
  }
 }
}

// ── кружок: чат мутнеет, снизу вылетает круг с камерой, по его краю бежит время ──
let penPast=null                                                  // последнее, что видела камера, мутным: с него круг начинает в следующий раз
let penEyes=null                                                  // сколько камер: на телефоне есть и другая, у компьютера узнаём, когда проснулась первая
function penDisc(room,{eye,feel,onPlay,flip,light}){
 const it=penPart('<div class="penRound recordArea"><i class="penFog"></i><i class="penGlow"></i><div class="penDisc" role="button" tabindex="0" aria-label="Кружок">'+
  '<div class="penFilms"></div><canvas class="penHaze" width="24" height="24"></canvas><i class="penShine"><i></i></i>'+
  '<svg class="penRing" viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="48.9" pathLength="1"/></svg><span class="penMute">'+PEN_MARK.mute+'</span></div></div>')
 const $=s=>it.querySelector(s),fog=$('.penFog'),glow=$('.penGlow'),disc=$('.penDisc'),films=$('.penFilms'),haze=$('.penHaze'),shine=$('.penShine'),ring=$('.penRing'),line=ring.firstElementChild,mute=$('.penMute')
 const mist=haze.getContext('2d')
 let reel=null,isAwake=false,isLit=false,isBusy=false,isGone=false
 disc.prepend(eye.film,eye.canvas)
 room.append(it)
 flip.isFit=(penEyes??(matchMedia('(pointer:coarse)').matches?2:1))>1
 mist.fillStyle='#2a2a2c'
 mist.fillRect(0,0,24,24)
 if(penPast)mist.drawImage(penPast,0,0)
 const keep=()=>{
  penPast=penPast||Object.assign(document.createElement('canvas'),{width:24,height:24})
  penPast.getContext('2d').drawImage(eye.canvas,0,0,24,24)
 }
 function veil(ms){mist.drawImage(eye.canvas,0,0,24,24);penGo(haze,'opacity',1,{from:0,ms})}
 function keys(on){for(const key of [flip,light])if(key.isFit)key.pop(on)}
 // Сзади — фонарик, спереди светит сам экран.
 function lit(on){
  if(isLit===on)return
  isLit=on
  light.swap(on?PEN_MARK.bolt:PEN_MARK.dark)
  if(eye.isFront)penGo(glow,'opacity',on?1:0,{ms:200})
  else eye.light(on)
 }
 // Без звука — на круге перечёркнутый динамик.
 function hush(on){
  if(reel)reel.quiet=on
  penGo(mute,'opacity',on?1:0,{ms:200})
  penGo(mute,'scale',on?1:.4,{ms:200})
  disc.setAttribute('aria-label',on?'Кружок без звука':'Кружок')
 }
 function tap(){
  if(!reel)return
  if(!reel.isPlaying){hush(false);return onPlay()}
  feel('light')
  hush(!reel.quiet)
 }
 disc.onclick=tap
 disc.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tap()}}
 // Пока другая камера просыпается, круг держит прежний кадр, мутный.
 flip.onclick=async()=>{
  if(!isAwake||isBusy)return
  isBusy=true
  feel('soft')
  flip.nod()
  lit(false)
  veil(120)
  try{await eye.flip()}catch{}
  isBusy=false
  if(isAwake){light.fit(eye.hasLight,true);penGo(haze,'opacity',0,{ms:200,wait:50})}
 }
 light.onclick=()=>{feel('light');lit(!isLit)}
 // Щипок приближает; держали пальцы дольше полусекунды — отпустили, и картинка вернулась.
 const touches=new Map()
 let pinch=null
 const gap=()=>{const [a,b]=[...touches.values()];return Math.hypot(a.x-b.x,a.y-b.y)||1}
 it.onpointerdown=e=>{touches.set(e.pointerId,{x:e.clientX,y:e.clientY});if(touches.size===2&&isAwake)pinch={gap:gap(),at:performance.now()}}
 it.onpointermove=e=>{if(touches.has(e.pointerId)){touches.set(e.pointerId,{x:e.clientX,y:e.clientY});if(pinch&&touches.size===2)eye.zoom(gap()/pinch.gap)}}
 it.onpointerup=it.onpointercancel=e=>{touches.delete(e.pointerId);if(pinch&&touches.size<2){if(performance.now()-pinch.at>500)eye.zoom(1);pinch=null}}
 function leave(){
  isGone=true
  it.classList.add('gone')
  lit(false)
  penGo(fog,'opacity',0,{ms:250})
  keys(false)
 }
 return{
  get rect(){return disc.getBoundingClientRect()},
  // Круг — на двух пятых высоты и не заходит на полосу записи; floor — её верх.
  place(floor){
   const w=it.clientWidth,h=it.clientHeight,top=Math.max(20,parseFloat(getComputedStyle(it).paddingTop)||0)
   const side=Math.max(160,Math.min(369,w-24,floor-top-16)),y=Math.max(top,.4*h-side/2)
   Object.assign(disc.style,{width:side+'px',height:side+'px',left:(w-side)/2+'px',top:y+'px'})
   ring.style.strokeWidth=400/side
   line.setAttribute('r',50-400/side)
   glow.style.background=`radial-gradient(ellipse 95% ${95*w/h}% at 50% ${(y+side/2)/h*100}%,#fff 55%,#fff0)`
  },
  appear(){
   penGo(fog,'opacity',1,{from:0,ms:400})
   penGo(disc,'translate',[0,0],{from:[0,it.clientHeight-disc.offsetTop],spring:{speed:17.3,calm:.8}})
   it.classList.add('wait')
   keys(true)
  },
  // Камера проснулась. Могла и не успеть до паузы: тогда смотреть уже не на что.
  async see(){
   if(isAwake||reel||isGone)return
   isAwake=true
   penGo(haze,'opacity',0,{ms:250,wait:100})
   it.classList.remove('wait')
   light.fit(eye.hasLight,true)
   penEyes=(await navigator.mediaDevices.enumerateDevices().catch(()=>[])).filter(d=>d.kind==='videoinput').length
   flip.fit(penEyes>1,isAwake)
  },
  // Минута — полный круг.
  tick(seconds){line.style.strokeDashoffset=1-Math.min(1,seconds/60)},
  // Пауза: камера гаснет, последний кадр стоит.
  rest(){
   isAwake=false
   lit(false)
   keep()
   it.classList.remove('wait')
   penGo(haze,'opacity',0)
   penGo(ring,'opacity',0,{ms:200})
   keys(false)
  },
  // Снятое крутится по кругу без звука; нажали на круг — со звуком.
  show(next){
   reel=next
   penGo(films,'opacity',0)
   reel.ready.then(()=>{if(reel===next)penGo(films,'opacity',1,{ms:200})})
   hush(true)
  },
  films,hush,
  // Снимать дальше: последний кадр мутнеет, пока камера просыпается.
  resume(){
   if(reel)eye.draw(reel.picture,false,1)
   reel=null
   penGo(films,'opacity',0)
   penGo(mute,'opacity',0)
   veil(250)
   it.classList.add('wait')
   penGo(ring,'opacity',1,{ms:200})
   keys(true)
  },
  // Отправили: в ленту летит то, что видно.
  hold(){
   if(reel)eye.draw(reel.picture,false,1)
   else keep()
   const origin={rect:disc.getBoundingClientRect(),image:eye.canvas}
   leave()
   return origin
  },
  fly(){disc.style.visibility='hidden'},
  vanish(){
   if(!reel&&isAwake)keep()
   isAwake=false
   leave()
   penGo(disc,'opacity',0,{ms:250})
   penGo(disc,'scale',.9,{ms:250})
  },
  remove(){it.remove()}
 }
}

// Круглая стеклянная кнопка. fit — есть ли ей что делать: второй камеры и вспышки может и не быть.
function penKey(el,act){
 let isOn=false
 el.disabled=true
 el.style.opacity=0
 el.onclick=act
 const key={
  isFit:true,
  set onclick(f){el.onclick=f},
  swap(mark){el.innerHTML=mark},
  // Значок качнулся: кнопку услышали.
  nod(){if(!penStill())el.firstElementChild.animate({scale:[1,.78,1.08,1]},320)},
  pop(on,wait=0){
   if(on===isOn)return
   isOn=on
   el.disabled=!on
   penGo(el,'opacity',on?1:0,{from:on?0:1,ms:200,wait})
   penGo(el,'scale',on?1:.4,{from:on?.4:1,spring:{speed:20,calm:on?.75:1},wait})
  },
  fit(yes,isOn){key.isFit=yes;key.pop(yes&&isOn)}
 }
 return key
}

// ── всё, что видно ──
// У каждой записи своё: прежнее ещё улетает, а следующую уже начали.
function penStage({compose,host,take,on,feel}){
 const {round}=take,part=name=>compose.querySelector('.'+name),room=compose.closest('.room'),paint=getComputedStyle(part('send')).backgroundColor
 const key=(name,label,mark)=>`<button type="button" class="penKey ${name}" aria-label="${label}">${mark}</button>`
 const lines='<svg class="penLines" aria-hidden="true"><path/></svg>',grip=name=>`<span class="penGrip" role="slider" tabindex="0" aria-label="${name}" aria-valuemin="0"><i></i></span>`
 const box=penPart('<div class="pen">'+
  '<div class="penPane"><div class="penQuote refSpace"></div></div>'+
  '<div class="penFace"><i class="penDot"><i></i></i><time class="penClock">0:00,00</time></div>'+
  '<div class="penHint" aria-hidden="true"><div class="penSlide"><div class="penSway"><svg width="10" height="18" viewBox="0 0 10 18"><path d="M8.5 1 1 9l7.5 8"/></svg><span class="penWords">Влево — отмена</span></div></div></div>'+
  '<button type="button" class="penStop">Отмена</button>'+
  '<div class="penCut">'+lines+'<canvas class="penFilm" aria-hidden="true"></canvas><i class="penVeil"></i><i class="penVeil"></i><i class="penFill"></i>'+lines+lines+
  grip('Начало записи')+grip('Конец записи')+'<button type="button" class="penPill"><span></span><time></time></button></div>'+
  '<button type="button" class="penSend" aria-label="Отправить">'+planeSign+'</button>'+
  key('penBin','Удалить запись',PEN_MARK.bin)+key('penMore','Записать дальше',recSign(round?1:0))+key('penFlip','Другая камера',PEN_MARK.flip)+key('penLight','Вспышка',PEN_MARK.dark)+
  '<div class="penLatch"><i class="penShell"></i><div class="penIn"><svg class="penLock" width="24" height="32" viewBox="0 0 24 32" aria-hidden="true"><rect x="3.75" y="14" width="16.5" height="14" rx="3.8"/><path class="penBow"/></svg>'+
  '<i class="penLatchTip"><svg width="18" height="10" viewBox="-9 -5 18 10" aria-hidden="true"><path d="M-7.5 3.4 0-3.4l7.5 6.8"/></svg></i>'+
  '<button type="button" class="penPause" aria-label="Пауза"><svg width="18" height="18" viewBox="0 0 18 18" fill="currentColor" aria-hidden="true"><rect y=".5" width="6" height="17" rx="2.6"/><rect x="12" y=".5" width="6" height="17" rx="2.6"/></svg></button></div></div>'+
  '<div class="penOrb"><div class="penBody"><canvas class="penSea"></canvas><div class="penCore"><span>'+recSign(round?1:0)+'</span><span>'+PEN_MARK.arrow+'</span></div></div></div>'+
  '<button type="button" class="penGo" aria-label="Отправить"></button></div>')
 const $=s=>box.querySelector(s),go=$('.penGo'),send=$('.penSend'),quote=$('.penQuote'),strip=$('.penCut')
 box.classList.toggle('penOfRound',round)
 box.style.setProperty('--paint',paint)
 host.append(box)
 const bar=penBar(box),orb=penOrb(box,paint),latch=penLatch(box)
 const bin=penKey($('.penBin'),on.bin),more=penKey($('.penMore'),on.more),flip=penKey($('.penFlip')),light=penKey($('.penLight'))
 const cut=penCut(box,{round,feel,onPlay:on.play,onSeek:on.seek,onTrim:on.trim})
 const disc=round?penDisc(room,{eye:take.eye,feel,onPlay:on.play,flip,light}):null
 let isStill=false,isGone=false,tall=0
 // Касание кнопок не уводит клавиатуру.
 host.onmousedown=e=>e.preventDefault()
 go.onclick=send.onclick=on.send
 $('.penPause').onclick=on.pause
 $('.penStop').onclick=on.stop
 function strips(shown){
  send.disabled=!shown
  penGo(strip,'opacity',shown?1:0,shown?{from:0,ms:200,wait:60}:{ms:150})
  penGo(send,'opacity',shown?1:0,shown?{from:0,ms:80,wait:100}:{ms:120})
  if(shown)penGo(send,'scale',1,{from:.6,spring:{speed:22,calm:.7},wait:100})
  strip.classList.toggle('on',shown)
  box.classList.toggle('still',shown)
 }
 const place=()=>{
  if(isGone)return
  // Стекло поля кончается у кнопки, а само поле продолжается под ней (foot.css). Нижняя строка — поле без плашки ответа.
  const at=el=>({x:el.offsetLeft,y:el.offsetTop,w:el.offsetWidth,h:el.offsetHeight}),write=part('write'),seat={clip:at(part('plus')),field:at(write),key:at(part('mic')),wide:compose.offsetWidth}
  const end=seat.key.x+seat.key.w,now=compose.offsetHeight
  seat.field.w=seat.key.x-6-seat.field.x
  for(const [name,x] of Object.entries({clip:seat.clip.x,'clip-w':seat.clip.w,field:seat.field.x,key:seat.key.x+seat.key.w/2,lift:now-seat.key.y-seat.key.h/2,
   row:seat.field.h-(write.querySelector('.refSpace')?.offsetHeight||0),'strip-w':end-seat.field.x,rest:seat.wide-end}))box.style.setProperty('--'+name,x+'px')
  // Ответ на сообщение остаётся виден и при записи. Убрали — он гаснет, а полоса опускается к одной строке, и всё, что стоит на ней, следом.
  const ref=write.querySelector('.ref:not([hidden])'),said=quote.dataset.of||''
  if(said!==(ref?.textContent||'')){
   quote.dataset.of=ref?.textContent||''
   if(ref)quote.replaceChildren(penTwin(ref))
   penGo(quote,'opacity',ref?1:0,{ms:ref||!said?0:150})
   if(!ref&&tall>now)for(const el of [$('.penPane'),$('.penMore'),$('.penFlip'),$('.penLight')])
    penGo(el,...(el.matches('.penPane')?['top',0,{from:now-tall,spring:PEN_FOLD}]:['translate',[0,0],{from:[0,now-tall],spring:PEN_FOLD}]))
  }
  tall=now
  bar.place(seat)
  cut.place()
  disc?.place(compose.getBoundingClientRect().top-room.getBoundingClientRect().top)
 }
 const watch=new ResizeObserver(place)
 watch.observe(compose)
 watch.observe(room)
 place()
 strips(false)
 return{
  cut,disc,
  get isStill(){return isStill},
  // Где красная точка: оттуда начинает корзина.
  get spot(){return bar.dot.getBoundingClientRect()},
  appear(locked){
   bar.appear(locked)
   orb.appear(locked)
   latch.appear(locked)
   disc?.appear()
   go.disabled=!locked
  },
  tick(time,seconds,level){
   bar.tick(seconds)
   disc?.tick(seconds)
   orb.hear(level)
   orb.tick(time)
   latch.turn(Math.max(0,Math.min(1,orb.rise/105)))
  },
  follow(slip){orb.follow(slip);bar.drag(slip.hint)},
  lock(){
   orb.lock()
   latch.shut()
   bar.lock()
   go.disabled=false
   if(part('mic').matches(':focus-visible'))go.focus({preventScroll:true})
  },
  // Пауза: записанное можно послушать, обрезать, продолжить.
  still(){
   isStill=true
   go.disabled=true
   orb.shrink()
   latch.give()
   bar.empty(false)
   bar.strip()
   disc?.rest()
   if(round){
    const {film,tiles}=cut,ctx=film.getContext('2d')
    film.height=120
    film.width=tiles*120
    for(let i=0;i<tiles;i++)ctx.drawImage(take.eye.canvas,i*120,0,120,120)
   }
   cut.open(take.seconds,round?[]:take.bars(cut.bars))
   strips(true)
   bin.pop(true,50)
   more.pop(take.seconds<take.most-1,120)
  },
  // Дальше — снова запись, уже без пальца.
  resume(){
   isStill=false
   strips(false)
   bin.pop(false)
   more.pop(false)
   bar.appear(true,false)
   orb.appear(true)
   latch.appear(true)
   disc?.resume()
   go.disabled=false
  },
  // Откуда летит сообщение. Голос после прослушивания — ниоткуда: он просто выезжает снизу.
  origin:()=>disc?disc.hold():isStill?{}:{rect:orb.disk},
  leave(way,origin){
   const held=box.contains(box.getRootNode().activeElement)
   isGone=true
   box.inert=true
   watch.disconnect()
   if(isStill){strips(false);bin.pop(false);more.pop(false)}
   else{
    latch.vanish()
    bar.empty(way==='cancelled')
    if(way==='sent'&&!disc)orb.fly(origin)
    else orb.vanish()
   }
   bar.leave()
   if(way==='sent')disc?.fly()
   else disc?.vanish()
   setTimeout(()=>{box.remove();disc?.remove()},800)
   return held
  }
 }
}

// ── запись в браузере ──
const penOpened=new Set()                                          // чем на этой странице уже писали: спрашивать больше не станут
async function penAllowed(round){
 if(penOpened.has(round))return'granted'
 try{
  const all=await Promise.all((round?['microphone','camera']:['microphone']).map(name=>navigator.permissions.query({name})))
  return['denied','prompt'].find(state=>all.some(p=>p.state===state))||'granted'
 }catch{return''}                                                  // браузер не говорит
}
const penWhy=(error,round)=>error.name==='NotAllowedError'?(round?'Разрешите доступ к камере и микрофону в настройках устройства.':'Разрешите доступ к микрофону в настройках устройства.'):
 round?'Не удалось начать запись. Проверьте камеру и микрофон.':'Не удалось начать запись. Проверьте микрофон.'
function browserPen({button,host,curtain,video,toggle,bin,onReady,onMode,onError,haptic}){
 const compose=host.parentElement
 // idle — ничего, pressed — палец лёг, running — пишем, still — слушаем записанное.
 let step='idle',finger=null,hold=0,allowed='',asking=false,lastTap=-1e9,isLocked=false
 let take=null,stage=null,tone=null,tune=null,stop=()=>{}
 const now=()=>performance.now()

 // ── палец ──
 function press(id,x,y){
  if(step!=='idle'||asking)return
  const round=video()
  step='pressed'
  finger={id,from:[x,y],trail:[[now(),x,y]]}
  armKey(button,true)
  allowed=''
  penAllowed(round).then(state=>{allowed=state})
  hold=setTimeout(held,PEN_HOLD)
 }
 const way=()=>{const [,x,y]=finger.trail.at(-1);return[x-finger.from[0],y-finger.from[1]]}
 // Скорость — по последним сотым долям секунды, а не по всему пути.
 function speed(){
  const end=finger.trail.at(-1),start=finger.trail.find(p=>end[0]-p[0]<80)||end,time=(end[0]-start[0])/1000
  return time>.004?[(end[1]-start[1])/time,(end[2]-start[2])/time]:[0,0]
 }
 function track(e){
  finger.trail.push([now(),e.clientX,e.clientY])
  if(finger.trail.length>40)finger.trail.splice(0,20)
 }
 function free(){
  clearTimeout(hold)
  armKey(button,false)
  finger=null
 }
 function held(){
  if(step!=='pressed')return
  armKey(button,false)
  step='idle'
  if(document.hidden||button.disabled||button.hidden||!button.isConnected||button.closest('[inert]'))return free()
  begin()
 }
 function moved(e){
  if(finger?.id!==e.pointerId)return
  track(e)
  if(step!=='running'||isLocked)return
  const slip=penSlip(...way())
  if(slip.now==='cancel')close('cancelled')
  else if(slip.now==='lock')lock()
  else stage.follow(slip)
 }
 function lifted(isLost){
  if(!finger)return
  const slip=penSlip(...way()),far=Math.hypot(...way()),fate=penFate(slip,speed())
  free()
  if(step==='pressed'){
   step='idle'
   // Палец ушёл в сторону — это было не нажатие; нажали дважды подряд — переключаем один раз.
   if(isLost||far>=24||now()-lastTap<PEN_TWICE)return
   lastTap=now()
   toggle()
  }else if(step==='running'&&!isLocked){
   // Палец отняла система. Пишем — запись запирается и ждёт, а если это был вопрос о микрофоне, начинать уже нечего.
   if(isLost)take.isOpen?lock():close('dropped')
   else if(fate==='send')finish()
   else if(fate==='cancel')close('cancelled')
   else lock()
  }
 }

 // ── запись ──
 function begin(){
  const round=video()
  if(!navigator.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined'){
   free()
   return onError(round?'Камера недоступна.':'Микрофон недоступен. Прикрепите аудиофайл.')
  }
  if(allowed==='denied'){free();return onError(penWhy({name:'NotAllowedError'},round))}
  haptic('light')
  // Телефон ещё не спрашивал: сейчас спросит он, а записывать начнут со следующего раза.
  if(allowed==='prompt'){free();return ask(round)}
  take=penTake(round)
  isLocked=false
  step='running'
  take.onBreak=rest
  stage=penStage({compose,host,take,feel:haptic,on:{send:finish,pause,more,play,seek,trim,bin:()=>close('deleted'),stop:()=>close('cancelled')}})
  if(round)take.onSight=()=>stage?.disc.see()
  curtain.hide()
  stage.appear(false)
  onMode('recording',round)
  stop=penBeat(tick)
  open()
 }
 async function ask(round){
  asking=true
  try{
   penDrop(await navigator.mediaDevices.getUserMedia({audio:PEN_MIC,video:round&&penLens('user')}))
   penOpened.add(round)
  }catch(error){onError(penWhy(error,round))}
  asking=false
 }
 async function open(){
  const own=take
  try{
   await own.open()
   if(own.isOpen)penOpened.add(own.round)
  }catch(error){
   if(take!==own||step!=='running')return
   haptic('error')
   own.seconds>own.least?pause():close('dropped')
   onError(penWhy(error,own.round))
  }
 }
 function tick(time){
  if(step==='running'){
   take.hear()
   stage.tick(time,take.seconds,take.level)
   if(take.seconds>=take.most)pause()
  }else if(step==='still'&&tone){
   tone.keep?.()
   const [,end]=stage.cut.part
   if(tone.isPlaying&&(tone.isOver||tone.time>=end-.015))ended()
   stage.cut.show(tone.time,tone.isPlaying)
  }
 }
 function lock(){
  if(step!=='running'||isLocked)return
  isLocked=true
  haptic('rigid')
  stage.lock()
 }
 // Записанное можно послушать, обрезать, продолжить. Экран меняется сразу, файл дописывается следом.
 async function pause(){
  if(step!=='running')return
  if(take.seconds<take.least)return close('cancelled')
  const own=take,view=stage,mine=tune={}
  const alive=()=>tune===mine&&step==='still'
  step='still'
  isLocked=true
  free()
  haptic('light')
  const closing=own.close()
  view.still()
  onMode('paused',own.round)
  await closing
  if(!alive())return
  const clips=own.select([0,own.seconds])
  if(!clips.length)return close('dropped')
  if(own.round){
   tone=penReel(clips,view.disc.films)
   view.disc.show(tone)
   tone.play()
   return penPictures(clips,view.cut.film,view.cut.tiles,alive)
  }
  // Слушают ту же громкость, что уйдёт: микрофон браузера тих, и запись для этого поднята до полной шкалы.
  const file=await exportRecording(clips).catch(()=>clips[0].file)
  if(alive())tone=penSound(file)
 }
 function more(){
  if(step!=='still')return
  const own=take,part=stage.cut.isWhole?null:stage.cut.part
  hush()
  step='running'
  haptic('light')
  stage.resume()
  onMode('recording',own.round)
  own.close().then(()=>{
   if(take!==own||step!=='running')return
   if(part)own.cut(part)
   open()
  })
 }
 // Позвонили, ушли со страницы: записанное не пропадает.
 function rest(){
  if(step==='pressed'){free();step='idle'}
  else if(step==='running')take.isOpen||take.seconds?pause():close('dropped')
  else if(step==='still')tone?.pause()
 }

 // ── прослушать ──
 function play(){
  if(!tone)return
  haptic('light')
  if(tone.isPlaying)return tone.pause()
  const [from,to]=stage.cut.part
  if(tone.time<from||tone.time>to-.05)tone.time=from
  tone.play()
 }
 // Доиграло: голос останавливается на начале, кружок идёт по кругу — и снова молча.
 function ended(){
  const [from]=stage.cut.part
  if(take.round){tone.time=from;stage.disc.hush(true);tone.play()}
  else{tone.pause();tone.time=from}
 }
 function seek(s,isDone){
  if(!tone)return
  tone.time=s
  if(isDone&&!tone.isPlaying)tone.play()
 }
 // Подвинули начало — играет с него, подвинули конец — его последняя секунда.
 function trim(edge,isDone){
  if(!tone)return
  const [from,to]=stage.cut.part
  tone.pause()
  tone.time=edge?Math.max(from,to-1):from
  if(isDone)tone.play()
 }
 function hush(){
  tune=null
  tone?.close()
  tone=null
 }

 // ── конец ──
 // Сообщение встаёт в ленту сразу, файл догоняет его: последние слова браузер ещё дописывает, а обрезанное собирает.
 function finish(){
  if(step!=='running'&&step!=='still')return
  const own=take,{round}=own
  if(own.seconds<own.least){haptic('error');return close('dropped')}
  const part=step==='still'&&!stage.cut.isWhole?stage.cut.part:null
  tone?.pause()
  const origin=stage.origin(),closing=own.close(),[from,to]=part||[0,own.seconds],quit=new AbortController()
  haptic('selection')
  curtain.show()
  onMode('idle',round)
  const item=onReady(null,Number((to-from).toFixed(2)),round,origin,round?undefined:own.peaks(100,[from,to]))
  over('sent',origin)
  if(!item)return
  item.quit=()=>quit.abort()
  closing.then(()=>own.save([from,to],quit.signal)).then(file=>item.ready(file),()=>item.ready(null))
 }
 function close(how){
  if(step==='idle')return
  if(step==='pressed'){free();step='idle';return}
  const {spot}=stage,{round}=take
  if(how==='deleted')haptic('light')
  take.close()
  curtain.show()
  onMode('idle',round)
  if(how==='cancelled')bin(false,spot)
  else if(how==='deleted')bin(true)
  over(how)
 }
 function over(how,origin){
  const view=stage
  free()
  stop()
  step='idle'
  isLocked=false
  if(view.leave(how,origin)&&button.isConnected)button.focus({preventScroll:true})
  // Ролик ещё виден, пока круг тает.
  const old=tone
  tone=tune=null
  setTimeout(()=>old?.close(),300)
  take=stage=null
 }

 const life=new AbortController(),on=(name,act)=>button.addEventListener(name,act,{signal:life.signal})
 on('pointermove',moved)
 on('pointerup',e=>{if(finger?.id===e.pointerId){track(e);lifted(false)}})
 on('pointercancel',e=>{if(finger?.id===e.pointerId)lifted(true)})
 on('lostpointercapture',e=>{if(e.target===button&&finger?.id===e.pointerId)lifted(true)})
 on('keydown',e=>{
  const acts=e.key===' '||e.key==='Enter'
  if(finger?.id==='key'&&e.key==='ArrowUp'){e.preventDefault();return lock()}
  if(!acts)return
  e.preventDefault()
  if(!e.repeat&&!button.disabled)press('key',0,0)
 })
 on('keyup',e=>{if(finger?.id==='key'&&(e.key===' '||e.key==='Enter')){e.preventDefault();lifted(false)}})
 on('blur',()=>{if(finger?.id==='key')lifted(true)})
 return{
  active:()=>step!=='idle',
  press(e){
   press(e.pointerId,e.clientX,e.clientY)
   try{button.setPointerCapture(e.pointerId)}catch{}
  },
  // Щелчок без пальца: его шлют чтец экрана и голосовое управление.
  click(e){if(!e.detail&&step==='idle')toggle()},
  cancel:()=>close(step==='still'?'deleted':'cancelled'),
  rest,
  destroy(){
   life.abort()
   close('dropped')
  }
 }
}

// ── кнопка ──
// Скрепка, поле и сама кнопка уходят, пока на их месте запись.
function penCurtain(compose){
 const play=(look,ms,easing)=>{if(!penStill())for(const name of ['plus','write','mic'])compose.querySelector('.'+name)?.animate(look(name==='write'?1:.3),{duration:ms,easing})}
 return{
  get isOn(){return compose.classList.contains('taken')},
  hide(){
   if(this.isOn)return
   compose.classList.add('taken')
   play(small=>[{opacity:1,scale:1},{opacity:0,scale:small}],160,'ease-out')
  },
  show(){
   if(!this.isOn)return
   compose.classList.remove('taken')
   play(small=>[{opacity:0,scale:small},{opacity:1,scale:1}],220,'cubic-bezier(.2,.8,.3,1)')
  }
 }
}
// Коротко нажали — микрофон сменяется камерой, держат — запись. Пишет приложение (native) или браузер.
function wireRecorder({button,host,onReady,onError,haptic=()=>{},onMode=()=>{},native,choice}){
 const compose=host.parentElement,clip=compose.querySelector('.plus'),label=button.getAttribute('aria-label')
 const life=new AbortController(),on=(el,name,act)=>el.addEventListener(name,act,{signal:life.signal})
 let round=!!choice?.get(),isOver=false,stopBin=()=>{}
 button.classList.add('recKey')
 function dress(){
  button.dataset.mode=round?'round':'voice'
  turnSign(button,round)
  button.setAttribute('aria-label',round?'Записать видеосообщение':label||'Записать голосовое')
  button.setAttribute('aria-description','Удерживайте для записи. Нажмите, чтобы перейти к '+(round?'голосовым сообщениям.':'видеосообщениям.'))
 }
 function toggle(){
  if(pen.active()||isOver||button.disabled||button.hidden)return
  round=!round
  choice?.set(round)
  dress()
  haptic('light')
 }
 // Корзина живёт на месте скрепки сама по себе: следующую запись уже можно начинать. draft — удалили готовое, иначе в неё прыгает
 // красная точка, стоявшая в source.
 function bin(draft,source){
  stopBin()
  const slot=clip.getBoundingClientRect()
  if(!slot.width||penStill())return
  const badge=penPart('<span class="recBin '+(draft?'fromDraft':'fromDot')+'" aria-hidden="true"><svg viewBox="0 0 40 40" width="40" height="40" stroke="currentColor" fill="none" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round">'+
   '<g class="binBody"><path d="M12.6 15.6l.86 12.22a2.52 2.52 0 0 0 2.53 2.34h8.02a2.52 2.52 0 0 0 2.53-2.34l.86-12.22M17 17.45l.4 9.05M20 17.45v9.05M23 17.45l-.4 9.05"/></g>'+
   '<path class="binCap" d="M10.5 13h19M16.4 13v-1.6c0-1.2.87-1.85 1.99-1.85h3.22c1.12 0 1.99.65 1.99 1.85V13"/>'+
   (draft?'':'<circle class="binDot" fill="currentColor" stroke="none" cx="20" cy="20" r="4.5"/>')+'</svg></span>')
  badge.inert=true
  compose.append(badge)
  const moves=[],total=draft?1450:1339,late=draft?117:0
  const run=(node,frames,duration,delay=0,easing='ease-in-out')=>{
   const move=node.animate(frames,{duration,delay,easing,fill:'both'})
   moves.push(move)
   return move
  }
  const keys=(name,points)=>run(badge.querySelector(name),points.map(([ms,transform,opacity=1])=>({offset:ms/total,transform,opacity,easing:'cubic-bezier(.36,0,.32,1)'})),total,0,'linear')
  if(!draft){
   const k=clip.offsetWidth/slot.width,far=(a,b,size)=>source?.width?(source[a]+source[size]/2-slot[b]-slot[size]/2)*k:0
   run(badge.firstElementChild,[{translate:far('left','left','width')+'px '+far('top','top','height')+'px'},{translate:'0px 0px'}],270,0,'cubic-bezier(.21,.76,.23,1)')
   keys('.binDot',[[0,'translateY(0px)'],[183,'translateY(-8px)'],[340,'translateY(4px) scale(.93)'],[385,'translateY(7px) scale(.15)',0],[total,'translateY(7px) scale(.01)',0]])
  }
  keys('.binBody',[...(draft?[[0,'scale(1)'],[116,'scale(1.09,.86)'],[300,'scale(.94,1.08)']]:
   [[0,'scale(.18,.05)',0],[325,'scale(.18,.05)',0],[350,'scale(.94,.65)'],[410,'scale(.98,1.08)']]),
   [470+late,'scale(1.05,.95)'],[570+late,'scale(1,1)'],[total,'scale(1,1)']])
  keys('.binCap',[...(draft?[[0,'none'],[116,'translateY(2px)'],[300,'translateY(-6px) rotate(12deg)']]:
   [[0,'translateY(-5px) scale(.4)',0],[345,'translateY(-5px) scale(.4)',0],[395,'translateY(-4px) rotate(-8deg)']]),
   ...[[410,'translateY(1px) rotate(3deg)'],[567,'translateY(-2px) rotate(-7deg)'],[671,'rotate(-5deg)'],[833,'rotate(0deg)'],[950,'rotate(10deg)'],
    [1083,'rotate(-12deg)'],[1167,'rotate(0deg)'],[1250,'rotate(-3deg)']].map(([ms,way])=>[ms+late,way]),[total,'rotate(0deg)']])
  run(clip.firstElementChild,[{opacity:0,scale:.001},{opacity:1,scale:1}],200,total)
  const end=run(badge,[{opacity:1,scale:1},{opacity:0,scale:.001}],200,total)
  const clear=()=>{
   if(stopBin!==clear)return
   stopBin=()=>{}
   for(const move of moves)move.cancel()
   badge.remove()
  }
  stopBin=clear
  end.finished.then(clear,clear)
 }
 const curtain=penCurtain(compose),pen=(native||browserPen)({button,host,curtain,video:()=>round,toggle,bin,onReady,onMode,onError,haptic})
 dress()
 on(clip,'pointerdown',()=>stopBin())
 // Отключённая кнопка (идёт разговор) в новых вебвью всё равно получает касание.
 on(button,'pointerdown',e=>{if(e.isPrimary&&!e.button&&!button.disabled)pen.press(e)})
 on(button,'click',e=>{e.preventDefault();e.stopPropagation();pen.click(e)})
 on(button,'contextmenu',e=>e.preventDefault())
 return{
  active:pen.active,cancel:pen.cancel,rest:pen.rest,
  discardedUpload:()=>bin(true),
  destroy(){
   isOver=true
   stopBin()
   pen.destroy()
   life.abort()
   button.classList.remove('recKey')
   delete button.dataset.mode
   button.removeAttribute('aria-description')
   if(label===null)button.removeAttribute('aria-label')
   else button.setAttribute('aria-label',label)
  }
 }
}
