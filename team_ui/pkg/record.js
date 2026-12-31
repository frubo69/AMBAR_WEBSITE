// One capture session per composer. Voice and round video share gestures and cleanup.
function wireRecorder({button,host,onReady,onError,haptic=()=>{},icon,onMode=()=>{}}){
  const holdDelay=280, minClip=360, base=button.innerHTML, label=button.getAttribute('aria-label')
  const circle='<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><circle cx="12" cy="12" r="4.8" stroke="none" fill="currentColor"/></svg>'
  const events=new AbortController(), options={signal:events.signal}
  const $=s=>host.querySelector(s)
  const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
  const bin='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="recLid" d="M3.3 6.4h17.4 M8.7 6.4V5A1.7 1.7 0 0 1 10.4 3.3h3.2A1.7 1.7 0 0 1 15.3 5v1.4"/><path d="M5.5 9 6.3 19q.2 2 2.4 2h6.6q2.2 0 2.4-2l.8-10M10 10.5l.2 6.5M14 10.5l-.2 6.5"/></svg>'
  let current=null, pointer=null, ignoreClick=false, destroyed=false, round=false
  host.classList.add('recHost')
  host.hidden=true
  button.classList.add('recKey')
  buttonMode('idle')
  function buttonMode(mode){
    const meta={exporting:['X','Отменить обработку'],requesting:['X','Отменить запрос'],recording:['Square','Остановить запись'],preview:['ArrowUp',current?.video?'Отправить видеосообщение':'Отправить голосовое']}
    if(meta[mode]){
      button.removeAttribute('aria-description')
      button.dataset.rec=mode
      button.setAttribute('aria-label',meta[mode][1])
      button.innerHTML=mode==='recording'?'<span class="stopShape"></span>'+(current.video?circle:base):icon(meta[mode][0],24)
    }else{
      delete button.dataset.rec
      button.dataset.mode=round?'round':'voice'
      button.innerHTML=round?circle:base
      button.setAttribute('aria-label',round?'Записать видеосообщение':label||'Записать голосовое')
      button.setAttribute('aria-description','Удерживайте для записи. Нажмите, чтобы перейти к '+(round?'голосовым сообщениям.':'видеосообщениям.'))
    }
  }
  function toggleMode(){
    if(current||destroyed||button.disabled||button.hidden)return
    round=!round
    buttonMode('idle')
    button.firstElementChild?.classList.add('recSwitch')
    haptic()
  }
  function mode(t,value){
    t.mode=value
    buttonMode(value)
    host.hidden=false
    onMode(value,t.video)
    haptic()
  }
  function release(t){
    t.closeEditor?.()
    t.closeEditor=null
    clearInterval(t.tick)
    t.observer?.disconnect()
    clearTimeout(t.limit)
    clearInterval(t.paintTimer)
    if(t.live){
      if(t.frameToken!=null)t.live.cancelVideoFrameCallback?.(t.frameToken)
      t.live.onresize=null
      t.live.pause()
      t.live.srcObject=null
      t.live=null
    }
    t.cropped?.getTracks().forEach(track=>track.stop())
    t.cropped=null
    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})
    t.stream=null
    const ctx=t.ctx
    if(ctx&&ctx.state!=='closed')ctx.close().catch(()=>{})
    t.ctx=null
    if(t.media){
      t.media.onerror=t.media.onended=t.media.ontimeupdate=null
      t.media.pause()
      t.media.removeAttribute('src')
      t.media.load()
      t.media=null
    }
  }
  function reset(){
    clearPointer()
    const t=current
    if(!t)return
    current=null
    t.busy?.abort()
    clearTimeout(t.discard)
    if(t.rec){
      t.rec.ondataavailable=t.rec.onstop=t.rec.onerror=null
      if(t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    }
    release(t)
    host.replaceChildren()
    host.hidden=true
    host.inert=false
    host.classList.remove('recClear','recHold','recSwipe','recLocked','recPress','recVideo','recPaused','recEditor')
    for(const key of ['--lift','--pull','--rec-clear-width'])host.style.removeProperty(key)
    button.style.removeProperty('--level')
    button.style.removeProperty('--rise')
    button.style.removeProperty('--pull-key')
    buttonMode('idle')
    if(!destroyed)onMode('idle',t.video)
  }
  function fail(t,message){
    if(current!==t)return
    if(t.takes.length){
      if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
      release(t)
      t.parts=[]
      t.rec=null
      t.left=0
      t.right=t.seconds=lengthOf(t.takes)
      editor(t)
    }else reset()
    if(message)onError(message)
  }
  // As in the iOS input panel, the attachment slot owns the animation.
  // The recorder itself can finish and accept another take while the lid settles.
  let stopBin=()=>{}
  const paperclip=host.parentElement.querySelector('.plus')
  const allowMotion=()=>paperclip?.animate&&!document.hidden&&!matchMedia('(prefers-reduced-motion: reduce)').matches
  function playBin(draft,source){
    stopBin()
    if(!allowMotion())return
    const slot=paperclip.getBoundingClientRect()
    if(!slot.width)return
    const badge=document.createElement('span')
    badge.className='recBin '+(draft?'fromDraft':'fromDot')
    badge.inert=true
    badge.setAttribute('aria-hidden','true')
    badge.innerHTML='<svg viewBox="0 0 40 40" width="40" height="40" stroke="currentColor" fill="none" stroke-width="1.85" stroke-linejoin="round" stroke-linecap="round">'+
      '<g class="binBody"><path d="M12.6 15.6l.86 12.22a2.52 2.52 0 0 0 2.53 2.34h8.02a2.52 2.52 0 0 0 2.53-2.34l.86-12.22M17 17.45l.4 9.05M20 17.45v9.05M23 17.45l-.4 9.05"/></g>'+
      '<path class="binCap" d="M10.5 13h19M16.4 13v-1.6c0-1.2.87-1.85 1.99-1.85h3.22c1.12 0 1.99.65 1.99 1.85V13"/>'+
      (draft?'':'<circle class="binDot" fill="currentColor" stroke="none" cx="20" cy="20" r="4.5"/>')+'</svg>'
    paperclip.parentElement.append(badge)
    const animations=[],total=draft?1450:1339
    const run=(node,frames,duration,delay=0,easing='ease-in-out')=>{
      const a=node.animate(frames,{duration,delay,easing,fill:'both'})
      animations.push(a)
      return a
    }
    const keys=(node,points)=>run(node,points.map(([ms,transform,opacity=1])=>({
      offset:ms/total,transform,opacity,easing:'cubic-bezier(.36,0,.32,1)'
    })),total,0,'linear')
    const body=badge.querySelector('.binBody'),cap=badge.querySelector('.binCap')
    if(!draft){
      const dx=source?.width?(source.left+source.width/2-slot.left-slot.width/2)*paperclip.offsetWidth/slot.width:0
      const dy=source?.height?(source.top+source.height/2-slot.top-slot.height/2)*paperclip.offsetHeight/slot.height:0
      run(badge.firstElementChild,[{translate:dx+'px '+dy+'px'},{translate:'0px 0px'}],270,0,'cubic-bezier(.21,.76,.23,1)')
      keys(badge.querySelector('.binDot'),[
        [0,'translateY(0px)'],[183,'translateY(-8px)'],[340,'translateY(4px) scale(.93)'],
        [385,'translateY(7px) scale(.15)',0],[total,'translateY(7px) scale(.01)',0]
      ])
    }
    const n=draft?117:0
    const pop=draft?[[0,'scale(1)'],[116,'scale(1.09,.86)'],[300,'scale(.94,1.08)']]:
      [[0,'scale(.18,.05)',0],[325,'scale(.18,.05)',0],[350,'scale(.94,.65)'],[410,'scale(.98,1.08)']]
    keys(body,[...pop,[470+n,'scale(1.05,.95)'],[570+n,'scale(1,1)'],[total,'scale(1,1)']])
    const lift=draft?[[0,'none'],[116,'translateY(2px)'],[300,'translateY(-6px) rotate(12deg)']]:
      [[0,'translateY(-5px) scale(.4)',0],[345,'translateY(-5px) scale(.4)',0],[395,'translateY(-4px) rotate(-8deg)']]
    keys(cap,[...lift,[410+n,'translateY(1px) rotate(3deg)'],[567+n,'translateY(-2px) rotate(-7deg)'],
      [671+n,'rotate(-5deg)'],[833+n,'rotate(0deg)'],[950+n,'rotate(10deg)'],
      [1083+n,'rotate(-12deg)'],[1167+n,'rotate(0deg)'],[1250+n,'rotate(-3deg)'],[total,'rotate(0deg)']])
    run(paperclip.firstElementChild,[{opacity:0,scale:.001},{opacity:1,scale:1}],200,total)
    const end=run(badge,[{opacity:1,scale:1},{opacity:0,scale:.001}],200,total)
    const clear=()=>{
      if(stopBin!==clear)return
      stopBin=()=>{}
      animations.forEach(a=>a.cancel())
      badge.remove()
    }
    stopBin=clear
    end.finished.then(clear,clear)
  }
  paperclip?.addEventListener('pointerdown',()=>stopBin(),options)
  function discard(t){
    if(!t||current!==t||t.discard)return
    clearPointer()
    if(t.mode==='requesting'){reset();return}
    const draft=t.mode==='preview',keyboard=$('.recTrash')?.matches(':focus-visible')
    const dot=$('.recDot')?.getBoundingClientRect()
    if(t.video&&allowMotion())freezeRound()
    if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
    if(t.rec&&t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    release(t)
    haptic()
    if(!allowMotion()){reset();return}
    t.discard=setTimeout(()=>{
      if(current!==t)return
      reset()
      if(keyboard&&button.isConnected&&!document.hidden)button.focus({preventScroll:true})
    },draft?400:250)
    t.mode='discarding'
    // Keep the flex row's exact width when the composer returns underneath it.
    // The mic and its gap use different sizes on compact layouts.
    host.style.setProperty('--rec-clear-width',getComputedStyle(host).width)
    host.inert=true
    host.classList.add('recClear')
    onMode(t.mode,t.video)
    playBin(draft,dot)
    const fade=(selector,duration,scale=1)=>{
      for(const node of host.querySelectorAll(selector)){
        node.animate([{opacity:getComputedStyle(node).opacity,scale:1},{opacity:0,scale}],{duration,easing:'ease-out',fill:'forwards'})
      }
    }
    fade('.recRound',250)
    if(draft)fade('.recStrip,.recTrack',400)
    else{
      fade('time',235,.5)
      fade('.recSwipeHint,.recTrash',250)
      fade('.recPause,.recReview,.recLock',150,.7)
    }
    host.parentElement.querySelector('.write')?.animate([{opacity:0},{opacity:1}],{
      delay:draft?155:85,duration:190,easing:'ease-out',fill:'backwards'
    })
  }

  // Keep the frame the sender can actually see. The camera must still stop
  // immediately even if the encoder needs another task to flush the last chunk.
  function freezeRound(){
    const frame=$('.recRound'),video=$('.recRound video')
    if(!frame||!video||video.readyState<2)return
    const w=video.videoWidth,h=video.videoHeight,side=Math.min(w,h)
    if(!side)return
    const image=document.createElement('canvas')
    image.width=image.height=Math.min(720,side)
    try{
      const ctx=image.getContext('2d',{alpha:false})
      if(video.classList.contains('selfie')){
        ctx.translate(image.width,0)
        ctx.scale(-1,1)
      }
      ctx.drawImage(video,(w-side)/2,(h-side)/2,side,side,0,0,image.width,image.height)
    }catch{return}
    image.setAttribute('aria-hidden','true')
    if(host.classList.contains('recEditor'))frame.classList.add('reviewStill')
    frame.replaceChildren(image)
  }
  function roundPreview(t,preview){
    // The camera is muted locally; only review playback may use the speakers.
    const frame=document.createElement('div')
    frame.className='recRound'
    frame.innerHTML='<video playsinline disablepictureinpicture disableremoteplayback></video>'+
      '<svg viewBox="0 0 100 100" aria-hidden="true"><circle cx="50" cy="50" r="49" pathLength="100" transform="rotate(-90 50 50)"/></svg>'
    const video=frame.querySelector('video')
    t.progress=frame.querySelector('circle')
    host.append(frame)
    if(preview){
      video.setAttribute('aria-label','Просмотр видеосообщения')
      video.onclick=()=>$('.recPlay')?.click()
      return video
    }
    t.live=video
    video.setAttribute('aria-label','Камера')
    const camera=t.stream.getVideoTracks()[0]
    const facing=camera.getSettings?.().facingMode||cameraFacing(camera.label)
    if(facing!=='environment')video.classList.add('selfie')
    video.muted=true
    video.srcObject=t.stream
    return video
  }
  function cameraFacing(label){
    if(/environment|\b(back|rear|world)\b|задн|основн|тылов/i.test(label))return 'environment'
    if(/\b(front|user|selfie)\b|передн|фронтальн/i.test(label))return 'user'
  }
  function cameraSwitch(t,live,cameras){
    const frame=live.parentElement,first=t.stream.getVideoTracks()[0]
    const settings=first.getSettings?.()||{}
    let index=cameras.findIndex(d=>d.deviceId===settings.deviceId)
    if(index<0)index=cameras.findIndex(d=>d.label&&d.label===first.label)
    if(index<0)index=Math.max(0,cameras.findIndex(d=>cameraFacing(d.label)===settings.facingMode))
    const flip=document.createElement('button')
    flip.type='button'
    flip.className='recFlip cursor-interaction'
    flip.setAttribute('aria-label','Переключить камеру')
    flip.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 11a10 7 0 0 1 17.7-3.5L21.5 10m0-5v5h-5M22 13a10 7 0 0 1-17.7 3.5L2.5 14m0 5v-5h5"/></svg>'
    frame.append(flip)
    // Only change the preview's camera. MediaRecorder keeps its original canvas
    // and microphone tracks through every swap, including on single-open phones.
    const active=()=>t.live===live&&current===t&&t.mode==='recording'&&!t.stopping
    const ended=first.onended
    async function replace(i,selfie){
      const stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{
        deviceId:{exact:cameras[i].deviceId},width:{ideal:480},height:{ideal:480},
        aspectRatio:{ideal:1},frameRate:{ideal:24,max:30}
      }})
      const track=stream.getVideoTracks()[0]
      for(const item of stream.getTracks())if(!active()||item!==track)item.stop()
      if(!active())return
      if(!track||track.readyState==='ended')throw Error('Camera unavailable')
      const old=t.stream.getVideoTracks()[0]
      old.onended=null
      old.stop()
      t.stream.removeTrack(old)
      t.stream.addTrack(track)
      track.onended=ended
      track.enabled=!t.pausedAt
      const facing=track.getSettings?.().facingMode||cameraFacing(cameras[i].label)
      live.classList.toggle('selfie',facing?facing!=='environment':selfie)
      live.srcObject=t.stream
      if(!t.pausedAt)try{await live.play()}catch(error){if(active()&&!t.pausedAt)throw error}
      index=i
    }
    async function change(){
      if(!active()||t.pausedAt||flip.disabled)return
      const original=t.stream.getVideoTracks()[0],selfie=live.classList.contains('selfie')
      const opposite=cameras.findIndex((d,i)=>i!==index&&cameraFacing(d.label)===(selfie?'environment':'user'))
      const next=opposite<0?(index+1)%cameras.length:opposite
      flip.disabled=true
      original.onended=null
      haptic()
      try{
        try{await replace(next,!selfie)}
        catch(error){
          if(!active()||!['NotReadableError','AbortError'].includes(error.name))throw error
          // Some devices refuse a second camera until the first lens is released.
          original.stop()
          await replace(next,!selfie)
        }
      }catch{
        if(!active())return
        if(original.readyState==='live'&&!original.muted)original.onended=ended
        else try{await replace(index,selfie)}catch{if(active())stop(t)}
        if(current===t&&!t.discard)onError('Не удалось переключить камеру.')
      }finally{flip.disabled=false}
    }
    flip.onclick=change
    frame.ondblclick=e=>{if(e.target===frame)change()}
  }
  async function squareStream(t){
    const live=roundPreview(t,false)
    await live.play()
    if(current!==t)return
    let cameras=[]
    try{
      const devices=await navigator.mediaDevices.enumerateDevices()
      cameras=[...new Map(devices.filter(d=>d.kind==='videoinput'&&d.deviceId&&d.deviceId!=='default').map(d=>[d.deviceId,d])).values()]
    }catch{} // Device names may be restricted even after a user grants access.
    if(current!==t)return
    const canvas=document.createElement('canvas')
    const switchable=cameras.length>1&&!!canvas.captureStream
    const square=()=>live.videoWidth>0&&live.videoWidth===live.videoHeight&&live.videoWidth<=480
    const unsupported=()=>fail(t,'Не удалось получить квадратное видео с этой камеры.')
    if(!switchable&&square()){
      // Abort if a camera changes resolution outside the original crop.
      live.onresize=()=>{if(!square())unsupported()}
      return t.stream
    }
    const side=Math.min(480,live.videoWidth,live.videoHeight)
    if(!side||!canvas.captureStream)return unsupported()
    canvas.width=canvas.height=side-(side%2)
    const ctx=canvas.getContext('2d',{alpha:false})
    if(!ctx)return unsupported()
    // Match object-fit:cover in the preview and never encode the hidden margins.
    function draw(){
      if(live.readyState<2)return
      const w=live.videoWidth,h=live.videoHeight,s=Math.min(w,h)
      if(s)ctx.drawImage(live,(w-s)/2,(h-s)/2,s,s,0,0,canvas.width,canvas.height)
    }
    draw()
    const cropped=t.cropped=canvas.captureStream(24)
    if(!cropped.getVideoTracks().length)return unsupported()
    if(switchable)cameraSwitch(t,live,cameras)
    if(!switchable&&live.requestVideoFrameCallback){
      const render=()=>{
        if(t.live!==live)return
        draw()
        t.frameToken=live.requestVideoFrameCallback(render)
      }
      t.frameToken=live.requestVideoFrameCallback(render)
    }else t.paintTimer=setInterval(draw,1000/24)
    return new MediaStream([...cropped.getVideoTracks(),...t.stream.getAudioTracks()])
  }
  function progress(t,fraction){
    if(t.progress)t.progress.style.strokeDashoffset=String(100*(1-Math.min(1,Math.max(0,fraction))))
  }
  function strip(t){
    const wave='<div class="recWave" aria-hidden="true"></div>'
    const timer='<time>0:00</time>'
    const hint='<span class="recSwipeHint" aria-hidden="true">'+icon('ChevronLeft',16)+'<span>Влево для отмены</span></span>'
    const pause='<button type="button" class="recPause cursor-interaction" aria-label="Приостановить запись">'+icon('Pause',20)+'</button>'
    const review='<button type="button" class="recReview cursor-interaction" aria-label="Остановить и проверить запись">'+icon('Play',17)+'</button>'
    const lock='<span class="recLock" aria-hidden="true"><svg width="24" height="26" viewBox="-2 -3 24 26" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path class="shackle" d="M6 9V6a4 4 0 0 1 8 0v3"/><rect x="3.5" y="9" width="13" height="10" rx="3"/><path d="M10 13v2"/></svg>'+icon('ChevronUp',15)+'</span>'
    const controls='<button type="button" class="recTrash cursor-interaction" aria-label="Удалить запись">'+bin+'<span>Отмена</span></button>'+
      '<div class="recStrip"><i class="recDot"></i>'+review+timer+wave+hint+pause+'</div>'+lock
    if(t.live){
      $('.recWait').remove()
      host.insertAdjacentHTML('beforeend',controls)
    }else host.innerHTML=controls
    $('.recTrash').onclick=()=>discard(t)
    t.clock=$('time')
    t.clock.textContent=time(t.prefix)+',00'
    $('.recPause').onclick=()=>pauseCapture(t)
    $('.recReview').onclick=()=>{t.listen=true;stop(t)}
    const rail=$('.recWave')
    function resize(){
      if(current!==t||t.discard)return
      const n=Math.max(8,Math.min(96,Math.round(rail.clientWidth/4.5)))
      if(t.bars?.length===n&&rail.firstChild)return
      rail.innerHTML='<i></i>'.repeat(n)
      t.bars=Array.from(rail.children)
    }
    resize()
    if(window.ResizeObserver){
      t.observer=new ResizeObserver(resize)
      t.observer.observe(rail)
    }
  }
  // A take keeps its original file. All editor coordinates are seconds on
  // the joined timeline. Never append encoded WebM/MP4 bytes to one another.
  const lengthOf=parts=>parts.reduce((sum,p)=>sum+p.end-p.start,0)
  function selection(t){
    const selected=[]
    let offset=0
    for(const part of t.takes){
      const start=part.start+Math.max(0,t.left-offset)
      const end=Math.min(part.end,part.start+t.right-offset)
      if(end>start+1e-6)selected.push({...part,start,end})
      offset+=part.end-part.start
    }
    return selected
  }
  async function send(t){
    if(t!==current||t.discard||t.busy)return
    const parts=selection(t),seconds=lengthOf(parts)
    if(seconds<.349){onError('Запись слишком короткая.');return}
    if(t.video&&t.mode==='preview')freezeRound()
    const still=t.video?$('.recRound canvas'):null
    let file=parts[0].file
    if(parts.length>1||parts[0].start>1e-6||parts[0].end<parts[0].duration-1e-6){
      const frame=still?.parentElement
      release(t)
      const controller=t.busy=new AbortController()
      host.classList.remove('recEditor','recLocked','recPaused')
      host.innerHTML='<div class="recWait" role="status">Подготовка<progress max="1" value="0" aria-label="Обработка записи"></progress></div>'
      if(frame)host.append(frame)
      const bar=$('progress')
      const cancel=()=>{
        if(t!==current||!t.busy)return
        t.cancelExport=t.busy=null
        controller.abort()
        editor(t)
      }
      t.cancelExport=cancel
      mode(t,'exporting')
      try{
        file=await exportRecording(parts,{video:t.video,signal:controller.signal,onProgress:f=>{bar.value=f}})
        if(!file?.size||file.size>20*1024*1024)throw Error('size')
      }catch(error){
        if(t!==current||controller.signal.aborted)return
        cancel()
        onError('Не удалось подготовить запись. Оригинал сохранён в редакторе.')
        return
      }
      if(t!==current||controller.signal.aborted)return
    }
    const origin=still?.isConnected?{image:still,rect:still.getBoundingClientRect()}:null
    reset()
    haptic()
    const duration=Number(seconds.toFixed(2))
    if(t.video)onReady(file,duration,true,origin)
    else onReady(file,duration)
  }
  function preview(t){
    if(t!==current||t.discard)return
    release(t)
    const duration=t.seconds||Math.min(t.max,(performance.now()-t.start)/1000)
    if(!t.parts.length||duration<.35){fail(t,'Запись слишком короткая. Попробуйте ещё раз.');return}
    const mime=(t.rec.mimeType||t.parts[0].type).split(';')[0]
    const formats=t.video?{'video/webm':'webm','video/mp4':'mp4'}:{'audio/webm':'webm','audio/mp4':'m4a','audio/ogg':'ogg'}
    const ext=formats[mime]
    if(!ext){fail(t,'Этот формат записи не поддерживается.');return}
    const file=new File(t.parts,(t.video?'round.':'voice.')+ext,{type:mime})
    if(t.video&&file.size>20*1024*1024){fail(t,'Видео больше 20 МБ. Запишите более короткий ролик.');return}
    t.parts=[]
    t.rec=null
    t.takes.push({file,duration,start:0,end:duration,peaks:t.peaks})
    t.left=0
    t.seconds=t.right=lengthOf(t.takes)
    if(t.sendOnStop){send(t);return}
    editor(t,t.listen&&!document.hidden)
  }
  function editor(t,listen=false){
    host.classList.remove('recPaused','recLocked','recHold','recPress','recSwipe')
    host.classList.add('recEditor')
    const slider=(id,title)=>'<span class="'+id+'" role="slider" aria-label="'+title+'" tabindex="0"></span>'
    host.innerHTML='<div class="recStrip">'+
      '<button type="button" class="recPlay cursor-interaction"></button>'+
      '<time></time><span class="recTotal"></span>'+
      '<button type="button" class="recTrash cursor-interaction" aria-label="Удалить запись">'+bin+'</button>'+
      '<button type="button" class="recResume cursor-interaction" aria-label="Продолжить запись">'+(t.video?circle:base)+'</button></div>'+
      '<div class="recTrack"><div class="recTimeline"><div class="recWave" aria-hidden="true"></div>'+
      (t.video?'<canvas aria-hidden="true"></canvas>':'')+
      '<span class="recRange"></span>'+slider('recIn','Начало записи')+slider('recOut','Конец записи')+slider('recCursor','Позиция воспроизведения')+'</div></div>'
    mode(t,'preview')
    const rail=$('.recTimeline'),wave=$('.recWave'),play=$('.recPlay'),resume=$('.recResume')
    const clock=$('time'),total=$('.recTotal'),handles=[$('.recIn'),$('.recOut'),$('.recCursor')]
    const media=t.media=t.video?roundPreview(t,true):new Audio()
    const clips=[]
    let offset=0,playing=false,position=t.left,active=null,frame,drag=null,attempt=0
    for(const p of t.takes){
      clips.push({...p,offset,url:URL.createObjectURL(p.file)})
      offset+=p.end-p.start
    }
    const clipAt=s=>clips.find(p=>s<p.offset+(p.end-p.start)-1e-6)||clips[clips.length-1]
    const local=(p,s)=>Math.min(p.end,Math.max(p.start,p.start+s-p.offset))
    const clamp=(n,lo,hi)=>Math.min(hi,Math.max(lo,n))
    const valid=()=>t===current&&t.media===media
    const stamp=s=>time(Math.round(s*10)/10)+','+(Math.round(s*10)%10)
    const minimum=Math.min(minClip/1000,t.seconds)
    const percent=x=>(x/t.seconds*100).toFixed(4)+'%'
    function draw(){
      rail.style.setProperty('--from',percent(t.left))
      rail.style.setProperty('--to',percent(t.right))
      rail.style.setProperty('--pos',percent(position))
      const render=(i,min,max,value)=>{
        const el=handles[i]
        el.setAttribute('aria-valuemin',min.toFixed(3))
        el.setAttribute('aria-valuemax',max.toFixed(3))
        el.setAttribute('aria-valuenow',value.toFixed(3))
        el.setAttribute('aria-valuetext',stamp(value))
      }
      render(0,0,t.right-minimum,t.left)
      render(1,t.left+minimum,t.seconds,t.right)
      render(2,t.left,t.right,position)
      const fraction=(position-t.left)/(t.right-t.left)
      progress(t,fraction)
      clock.textContent=stamp(position-t.left)
      total.textContent=' / '+stamp(t.right-t.left)
      resume.disabled=(t.video?60:120)-(t.right-t.left)<.36
      if(!t.video)t.bars.forEach((bar,i)=>{
        const s=(i+.5)*t.seconds/t.bars.length
        bar.classList.toggle('recPlayed',s>=t.left&&s<position)
        bar.classList.toggle('recExcluded',s<t.left||s>t.right)
      })
    }
    const renderWave=()=>{
      const count=clamp(Math.round(rail.clientWidth/4),12,200)
      if(wave.childElementCount===count)return
      wave.innerHTML='<i></i>'.repeat(count)
      t.bars=Array.from(wave.children)
      t.bars.forEach((bar,i)=>{
        const s=(i+.5)*t.seconds/count,p=clipAt(s),n=p.peaks.length
        const start=Math.floor(local(p,i*t.seconds/count)/p.duration*n)
        const end=Math.max(start+1,Math.floor(local(p,(i+1)*t.seconds/count)/p.duration*n))
        const peak=Math.max(0,...p.peaks.slice(start,end))
        bar.style.height=Math.round(3+23*Math.sqrt(Math.max(0,peak-.1)))+'px'
      })
      draw()
    }
    renderWave()
    if(window.ResizeObserver){
      t.observer=new ResizeObserver(()=>{if(valid())renderWave()})
      t.observer.observe(rail)
    }
    function state(on){
      playing=on
      play.innerHTML=icon(on?'Pause':'Play',19)
      play.setAttribute('aria-label',on?'Пауза':t.video?'Посмотреть запись':'Прослушать запись')
      cancelAnimationFrame(frame)
      if(on)frame=requestAnimationFrame(tick)
      else{attempt++;media.pause()}
    }
    function startPlayback(){
      const id=++attempt
      media.play().catch(()=>{
        if(!valid()||id!==attempt)return
        state(false)
        onError('Нажмите на воспроизведение ещё раз.')
      })
    }
    function seek(s){
      position=clamp(s,t.left,t.right)
      const part=clipAt(position)
      if(part!==active){
        active=part
        attempt++
        media.src=part.url
      }
      media.currentTime=local(part,position)
      if(playing)startPlayback()
      draw()
    }
    function next(){
      const end=active.offset+active.end-active.start
      if(end>=t.right-.001){
        state(false)
        seek(t.left)
      }else seek(end)
    }
    function tick(){
      if(!playing||!valid())return
      if(!media.seeking&&media.readyState>=2){
        const s=active.offset+media.currentTime-active.start
        if(s>=t.right||media.currentTime>=active.end)next()
        else if(Math.abs(s-position)>.012){position=clamp(s,t.left,t.right);draw()}
      }
      if(playing)frame=requestAnimationFrame(tick)
    }
    media.onended=()=>{if(valid()&&playing&&media.ended)next()}
    play.onclick=()=>{
      if(!valid())return
      if(playing){state(false);return}
      if(position>=t.right-.025)seek(t.left)
      state(true)
      startPlayback()
    }
    $('.recTrash').onclick=()=>discard(t)
    resume.onclick=()=>{
      if(!valid()||resume.disabled)return
      const takes=selection(t)
      release(t)
      current=null
      host.classList.remove('recEditor')
      begin(t.video,takes)
    }
    function adjust(i,s){
      if(i===0)t.left=clamp(s,0,t.right-minimum)
      if(i===1)t.right=clamp(s,t.left+minimum,t.seconds)
      seek(i===0?t.left:i===1?t.right:s)
    }
    function finishDrag(){
      if(!drag)return
      if(drag.i===1)seek(t.left)
      if(drag.restart&&position<t.right)play.click()
      drag=null
      rail.classList.remove('scrubbing')
    }
    const track=$('.recTrack')
    const coordinate=x=>{
      const box=rail.getBoundingClientRect()
      return (x-box.left)/box.width*t.seconds
    }
    track.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0||drag||!valid())return
      e.preventDefault()
      const i=e.target===handles[0]?0:e.target===handles[1]?1:2
      const value=coordinate(e.clientX)
      const delta=e.target===handles[i]?value-[t.left,t.right,position][i]:0
      drag={i,id:e.pointerId,restart:i===2&&playing,delta}
      state(false)
      rail.classList.add('scrubbing')
      track.setPointerCapture(e.pointerId)
      if(i===2)adjust(i,value-drag.delta)
    }
    track.onpointermove=e=>{
      if(drag?.id===e.pointerId)adjust(drag.i,coordinate(e.clientX)-drag.delta)
    }
    track.onpointerup=track.onpointercancel=track.onlostpointercapture=e=>{
      if(drag?.id===e.pointerId)finishDrag()
    }
    handles.forEach((el,i)=>el.onkeydown=e=>{
      const step=e.shiftKey?1:.1
      const s=[t.left,t.right,position][i]
      const keys={ArrowLeft:s-step,ArrowRight:s+step,Home:0,End:t.seconds}
      if(!Object.hasOwn(keys,e.key))return
      e.preventDefault()
      state(false)
      adjust(i,keys[e.key])
    })
    // Read the filmstrip from a separate muted decoder; scrubbing always owns
    // the visible video and the camera is already released.
    const film=$('canvas')
    let sampler
    if(film){
      sampler=document.createElement('video')
      sampler.muted=true
      sampler.playsInline=true
      const count=clamp(Math.round(rail.clientWidth/34),5,24)
      film.width=count*72
      film.height=72
      const ctx=film.getContext('2d')
      let index=0,source
      const sample=()=>{
        if(!valid()||index>=count)return
        const s=(index+.5)*t.seconds/count,p=clipAt(s)
        if(source!==p){
          source=p
          sampler.src=p.url
          sampler.onloadedmetadata=sample
          return
        }
        sampler.currentTime=local(p,s)
      }
      sampler.onseeked=()=>{
        if(!valid()||sampler.readyState<2)return
        ctx.drawImage(sampler,index*72,0,72,72)
        index++
        if(index===count)film.classList.add('ready')
        else sample()
      }
      sample()
    }
    t.closeEditor=()=>{
      state(false)
      if(sampler){
        sampler.onseeked=sampler.onloadedmetadata=null
        sampler.removeAttribute('src')
        sampler.load()
      }
      clips.forEach(c=>URL.revokeObjectURL(c.url))
    }
    state(false)
    seek(position)
    if(listen)play.click()
  }
  // Leave the recorder intact on pause so resume produces one decodable clip.
  function pauseCapture(t){
    if(t!==current||t.stopping||t.discard||t.mode!=='recording')return
    const key=$('.recPause'),resume=!!t.pausedAt
    try{
      if(resume){
        t.start+=performance.now()-t.pausedAt
        t.pausedAt=0
        t.stream.getTracks().forEach(track=>track.enabled=true)
        t.live?.play().catch(()=>{if(t===current&&!t.pausedAt)stop(t)})
        t.rec.resume()
        t.limit=setTimeout(()=>stop(t),Math.max(0,t.max*1000-(performance.now()-t.start)))
      }else{
        t.rec.pause()
        t.pausedAt=performance.now()
        clearTimeout(t.limit)
        t.live?.pause()
        t.stream.getTracks().forEach(track=>track.enabled=false)
      }
    }catch{stop(t);return}
    host.classList.toggle('recPaused',!resume)
    key.innerHTML=resume?icon('Pause',20):t.video?circle:base
    key.setAttribute('aria-label',resume?'Приостановить запись':'Продолжить запись')
    onMode(resume?'recording':'paused',t.video)
    haptic()
  }
  function stop(t,sendOnStop=false){
    if(current!==t||t.mode!=='recording'||t.stopping||t.discard)return
    t.stopping=true
    t.sendOnStop=sendOnStop
    if(sendOnStop&&t.video)freezeRound()
    host.classList.remove('recHold','recSwipe','recPress')
    t.seconds=Math.min(t.max,((t.pausedAt||performance.now())-t.start)/1000)
    try{
      if(t.rec.state!=='inactive')t.rec.stop()
      release(t)
    }catch{fail(t,'Не удалось завершить запись.')}
  }
  function meter(t){
    let analyser,bytes
    try{
      t.ctx=new (window.AudioContext||window.webkitAudioContext)()
      analyser=t.ctx.createAnalyser()
      analyser.fftSize=512
      bytes=new Uint8Array(analyser.fftSize)
      t.ctx.createMediaStreamSource(t.stream).connect(analyser)
      t.ctx.resume().catch(()=>{})
    }catch{analyser=null}
    t.tick=setInterval(()=>{
      if(current!==t||t.stopping||t.discard||t.pausedAt)return
      const elapsed=(performance.now()-t.start)/1000
      if(elapsed>=t.max){stop(t);return}
      const shown=t.prefix+elapsed
      progress(t,shown/(t.max+t.prefix))
      t.clock.textContent=time(shown)+','+String(Math.floor(shown*100)%100).padStart(2,'0')
      if(!analyser)return
      analyser.getByteTimeDomainData(bytes)
      let sum=0
      for(const sample of bytes)sum+=(sample-128)**2
      const rms=Math.sqrt(sum/bytes.length)
      const peak=Math.min(1,.1+rms/58)
      t.peaks.push(peak)
      const offset=t.peaks.length-t.bars.length
      t.bars.forEach((bar,i)=>bar.style.height=((t.peaks[i+offset]||.1)*20)+'px')
      if(host.classList.contains('recHold'))button.style.setProperty('--level',Math.min(1,.1+rms/18).toFixed(2))
    },65)
  }
  async function begin(video,takes=[]){
    if(current||destroyed)return
    stopBin()
    const prefix=lengthOf(takes)
    const t=current={takes,prefix,parts:[],peaks:[],video,max:(video?60:120)-prefix}
    if(!navigator.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined'){
      clearPointer()
      fail(t,video?'Камера недоступна. Откройте приложение по HTTPS.':'Микрофон недоступен. Откройте в браузере по HTTPS или прикрепите аудиофайл.')
      return
    }
    host.classList.toggle('recVideo',video)
    host.innerHTML='<span class="recWait" role="status">'+(video?'Камера и микрофон…':'Доступ к микрофону…')+'</span>'
    mode(t,'requesting')
    try{
      const camera={facingMode:{ideal:'user'},width:{ideal:480},height:{ideal:480},aspectRatio:{ideal:1},frameRate:{ideal:24,max:30}}
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:video?camera:false})
      if(current!==t){stream.getTracks().forEach(track=>track.stop());return}
      t.stream=stream
      if(video&&(!stream.getVideoTracks().length||!stream.getAudioTracks().length))return fail(t,'Нужен доступ к камере и микрофону.')
      stream.getTracks().forEach(track=>track.onended=()=>{
        if(t.mode==='recording')stop(t)
        else if(t.mode==='requesting')fail(t,'Доступ к устройству прерван.')
      })
      const input=video?await squareStream(t):stream
      if(current!==t||!input)return
      const formats=video?['video/webm;codecs=vp8,opus','video/mp4','video/webm']:['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm']
      const mimeType=formats.find(x=>MediaRecorder.isTypeSupported?.(x))
      const settings=mimeType?{mimeType,audioBitsPerSecond:56000}:{}
      if(video)settings.videoBitsPerSecond=1200000
      const rec=t.rec=new MediaRecorder(input,settings)
      rec.ondataavailable=e=>{if(e.data.size&&current===t)t.parts.push(e.data)}
      rec.onstop=()=>preview(t)
      rec.onerror=()=>fail(t,video?'Не удалось записать видео. Попробуйте ещё раз.':'Микрофон недоступен. Попробуйте ещё раз.')
      rec.start()
      t.start=performance.now()
      strip(t)
      host.classList.add('recPress','recHold')
      mode(t,'recording')
      if(takes.length)lockRecording()
      else if(pointer)move(pointer.dx,pointer.dy)
      meter(t)
      t.limit=setTimeout(()=>stop(t),t.max*1000)
    }catch(error){
      if(video)fail(t,error.name==='NotAllowedError'?'Разрешите доступ к камере и микрофону в настройках устройства.':'Не удалось начать запись. Проверьте камеру и микрофон.')
      else fail(t,error.name==='NotAllowedError'?'Разрешите доступ к микрофону в настройках устройства.':'Не удалось начать запись. Проверьте микрофон.')
    }
  }
  function clearPointer(){
    if(pointer&&pointer.id!=='key')ignoreClick=true
    clearTimeout(pointer?.delay)
    pointer=null
    button.classList.remove('recArming')
  }
  // Arm on press. Permission, presence, streams and timers only start on hold.
  function arm(id,x,y){
    if(pointer||current||destroyed||button.disabled||button.hidden)return
    const p=pointer={id,x,y,dx:0,dy:0,locked:false}
    button.classList.add('recArming')
    p.delay=setTimeout(()=>{
      if(pointer!==p)return
      button.classList.remove('recArming')
      if(document.hidden||button.disabled||button.hidden||!button.isConnected||button.closest('[inert]'))return clearPointer()
      begin(round)
    },holdDelay)
  }
  function lockRecording(){
      host.classList.remove('recHold','recSwipe','recPress')
      host.classList.add('recLocked')
      button.innerHTML=icon('ArrowUp',24)
      button.setAttribute('aria-label',current.video?'Отправить видеосообщение':'Отправить голосовое')
      $('.recTrash').setAttribute('aria-label','Отменить запись')
      haptic()
  }
  function move(dx,dy){
    if(!pointer||pointer.locked)return
    pointer.dx=dx;pointer.dy=dy
    if(dx>=78&&dx>=dy){
      if(current)discard(current)
      else clearPointer()
      return
    }
    if(!current||current.mode!=='recording'||current.stopping)return
    if(dy>=56&&dy>dx){
      pointer.locked=true
      lockRecording()
    }else{
      const lift=Math.min(1,dy/56)
      host.style.setProperty('--lift',lift)
      button.style.setProperty('--rise',lift)
      host.style.setProperty('--pull',dx/78)
      button.style.setProperty('--pull-key',dx/78)
      host.classList.toggle('recSwipe',dx>27)
    }
  }
  function finish(){
    const t=current,p=pointer
    if(!p)return
    clearPointer()
    if(!t){toggleMode();return}
    host.classList.remove('recHold','recSwipe','recPress')
    if(p.locked||t.stopping)return
    // A release during permission capture must never leave the microphone on.
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){
      if(performance.now()-t.start<minClip){reset();return}
      stop(t,true)
    }
  }
  function cancelPointer(e){
    if(pointer?.id!==e.pointerId)return
    if(pointer.locked)clearPointer()
    else reset()
  }
  function drag(e){
    if(pointer?.id!==e.pointerId)return
    move(Math.max(0,pointer.x-e.clientX),Math.max(0,pointer.y-e.clientY))
  }
  button.addEventListener('pointerdown',e=>{
    if(!e.isPrimary||e.button!==0||pointer)return
    ignoreClick=false
    if(current)return
    arm(e.pointerId,e.clientX,e.clientY)
    try{button.setPointerCapture(e.pointerId)}catch{}
  },options)
  button.addEventListener('pointermove',drag,options)
  button.addEventListener('pointerup',e=>{
    if(pointer?.id!==e.pointerId)return
    drag(e);finish()
  },options)
  button.addEventListener('pointercancel',cancelPointer,options)
  button.addEventListener('lostpointercapture',cancelPointer,options)
  button.addEventListener('contextmenu',e=>e.preventDefault(),options)
  const activation=e=>e.key===' '||e.key==='Enter'
  button.addEventListener('keydown',e=>{
    if(pointer?.id==='key'&&e.key==='ArrowUp'){
      e.preventDefault();move(0,56);return
    }
    if(!activation(e))return
    if(!current||pointer){
      e.preventDefault()
      if(!e.repeat&&!pointer)arm('key',0,0)
    }else if(e.repeat)e.preventDefault()
  },options)
  button.addEventListener('keyup',e=>{
    if(pointer?.id==='key'&&activation(e)){e.preventDefault();finish()}
  },options)
  button.addEventListener('blur',()=>cancelPointer({pointerId:'key'}),options)
  button.addEventListener('click',e=>{
    e.preventDefault()
    e.stopPropagation()
    if(e.detail&&ignoreClick){ignoreClick=false;return}
    const t=current
    if(pointer||t?.discard)return
    if(!t){toggleMode();return}
    if(t.mode==='requesting'){fail(t);return}
    if(t.mode==='exporting'){t.cancelExport?.();return}
    if(t.mode==='recording'){stop(t,host.classList.contains('recLocked'));return}
    if(t.mode==='preview')send(t)
  },options)
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden)return
    stopBin()
    clearPointer()
    if(!current)return
    if(current.mode==='recording')stop(current)
    else if(current.mode==='requesting')fail(current)
    else if(current.discard)reset()
    else if(current.mode==='exporting')current.cancelExport?.()
    else if(current.media&&!current.media.paused)$('.recPlay')?.click()
  },options)
  window.addEventListener('pagehide',reset,options)
  return {
    active:()=>!!current||!!pointer,
    cancel:reset,
    discardedUpload:()=>playBin(true),
    destroy(){
      stopBin()
      destroyed=true
      events.abort()
      reset()
      button.classList.remove('recKey')
      delete button.dataset.mode
      button.removeAttribute('aria-description')
      button.innerHTML=base
      if(label===null)button.removeAttribute('aria-label')
      else button.setAttribute('aria-label',label)
    }
  }
}

// Physical export for edited takes
// Re-encode just the selected intervals. No source file or unselected audio
// reaches the upload if a browser cannot decode, seek or finish an edit.
async function exportRecording(parts,{video=false,signal,onProgress}={}){
  const maxBytes=20*1024*1024
  const unsupported=()=>Error('Не удалось обработать запись в этом браузере.')
  const aborted=()=>new DOMException('Обработка отменена','AbortError')
  const check=()=>{if(signal?.aborted)throw aborted()}
  let progress=-1
  const report=value=>{
    check()
    if(value>progress){progress=value;onProgress?.(value);check()}
  }
  async function bounded(job,ms=12000){
    let timer,cancel
    try{
      return await Promise.race([job,new Promise((_,reject)=>{
        cancel=()=>reject(aborted())
        timer=setTimeout(()=>reject(unsupported()),ms)
        if(signal?.aborted)cancel()
        else signal?.addEventListener('abort',cancel,{once:true})
      })])
    }finally{
      clearTimeout(timer)
      signal?.removeEventListener('abort',cancel)
    }
  }
  function wav(samples,rate){
    const buffer=new ArrayBuffer(44+samples.length*2),view=new DataView(buffer)
    const put=(offset,text)=>{for(let i=0;i<text.length;i++)view.setUint8(offset+i,text.charCodeAt(i))}
    const u16=(offset,n)=>view.setUint16(offset,n,true)
    const u32=(offset,n)=>view.setUint32(offset,n,true)
    put(0,'RIFF');u32(4,buffer.byteLength-8);put(8,'WAVEfmt ');u32(16,16)
    u16(20,1);u16(22,1);u32(24,rate);u32(28,rate*2);u16(32,2);u16(34,16)
    put(36,'data');u32(40,buffer.byteLength-44)
    for(let i=0;i<samples.length;i++){
      view.setInt16(44+2*i,Math.round(Math.max(-32768,Math.min(32767,samples[i]*32768))),true)
    }
    return new File([buffer],'voice.wav',{type:'audio/wav'})
  }
  check()
  if(!Array.isArray(parts)||!parts.length)throw unsupported()
  let total=0
  const cuts=parts.map(({file,start,end,duration})=>{
    if(!file?.size||file.size>maxBytes||![start,end,duration].every(Number.isFinite)||
       start<0||start>=end||end>duration+.001||duration>(video?60:121)+.001)throw unsupported()
    const offset=total
    total+=end-start
    return {file,start,end,offset}
  })
  if(total>(video?60:120)+.001)throw Error('Запись слишком длинная.')
  let ctx,stream,audio,recorder,poll
  async function prepare(cut){
    const v=cut.player=document.createElement('video')
    v.muted=true;v.playsInline=true;v.preload='auto'
    cut.url=URL.createObjectURL(cut.file)
    await bounded(new Promise((resolve,reject)=>{
      v.onerror=()=>reject(unsupported())
      v.onloadeddata=()=>{
        if(!cut.start){resolve();return}
        v.onseeked=resolve
        try{v.currentTime=cut.start}catch{reject(unsupported())}
      }
      v.src=cut.url
    }))
    v.onerror=v.onloadeddata=v.onseeked=null
    if(!v.videoWidth||!v.videoHeight||v.seeking||Math.abs(v.currentTime-cut.start)>.04)throw unsupported()
  }
  try{
    report(0)
    // A one-channel offline decoder keeps even a two-minute WAV below 6 MiB.
    const Offline=window.OfflineAudioContext||window.webkitOfflineAudioContext
    const Realtime=window.AudioContext||window.webkitAudioContext
    ctx=video?new Realtime():new Offline(1,1,24000)
    if(video)await bounded(ctx.resume())
    const rate=ctx.sampleRate,samples=new Float32Array(Math.round(total*rate))
    for(const cut of cuts){
      const bytes=await bounded(cut.file.arrayBuffer())
      const audioData=await bounded(ctx.decodeAudioData(bytes))
      const from=Math.ceil(cut.start*rate),to=Math.floor(cut.end*rate),offset=Math.round(cut.offset*rate)
      const pcm=audioData.getChannelData(0)
      if(from>=pcm.length||to<=from)throw unsupported()
      // The final sample block can be shorter than the wall-clock take.
      samples.set(pcm.subarray(from,Math.min(to,from+samples.length-offset)),offset)
      if(video)await prepare(cut)
      report((video ? .12 : .9)*((cut.offset+(cut.end-cut.start))/total))
    }
    if(!video){
      const file=wav(samples,rate)
      report(1)
      return file
    }
    const canvas=document.createElement('canvas')
    canvas.width=canvas.height=480
    const paint=canvas.getContext('2d',{alpha:false})
    if(!paint||!canvas.captureStream||typeof MediaRecorder==='undefined')throw unsupported()
    const draw=({player:v,start,end})=>{
      if(v.readyState<2||v.seeking||v.currentTime<start-.001||v.currentTime>=end)return
      const w=v.videoWidth,h=v.videoHeight,side=Math.min(w,h)
      paint.drawImage(v,(w-side)/2,(h-side)/2,side,side,0,0,480,480)
    }
    draw(cuts[0])
    stream=canvas.captureStream(24)
    const output=ctx.createMediaStreamDestination()
    stream.addTrack(output.stream.getAudioTracks()[0])
    audio=ctx.createBufferSource()
    audio.buffer=ctx.createBuffer(1,samples.length,rate)
    audio.buffer.copyToChannel(samples,0)
    audio.connect(output)
    const mimeType=['video/webm;codecs=vp8,opus','video/mp4','video/webm'].find(t=>MediaRecorder.isTypeSupported?.(t))
    const settings={audioBitsPerSecond:56000,videoBitsPerSecond:1200000}
    if(mimeType)settings.mimeType=mimeType
    recorder=new MediaRecorder(stream,settings)
    const chunks=[]
    // All players were sought before encoding. The single audio clock keeps
    // consecutive takes aligned without introducing a gap to load the next one.
    await bounded(new Promise((resolve,reject)=>{
      let index=-1,finished=false
      recorder.ondataavailable=e=>{if(e.data.size)chunks.push(e.data)}
      recorder.onerror=()=>reject(unsupported())
      recorder.onstop=()=>finished?resolve():reject(unsupported())
      audio.onended=()=>{
        finished=true
        clearInterval(poll)
        if(recorder.state!=='inactive')recorder.stop()
      }
      recorder.start()
      const origin=ctx.currentTime
      audio.start(origin)
      const tick=()=>{
        try{
          const now=ctx.currentTime-origin
          if(now>=total)return
          if(index+1<cuts.length&&now>=cuts[index+1].offset){
            if(index>=0)cuts[index].player.pause()
            const v=cuts[++index].player
            v.onerror=()=>reject(unsupported())
            v.play().catch(()=>reject(unsupported()))
          }
          draw(cuts[index])
          report(.12+.87*now/total)
        }catch(error){reject(error)}
      }
      tick()
      poll=setInterval(tick,1000/30)
    }),Math.ceil(total*1000)+10000)
    const type=(recorder.mimeType||chunks[0]?.type||'').split(';')[0]
    const ext=type==='video/webm'?'webm':type==='video/mp4'?'mp4':''
    if(!chunks.length||!ext)throw unsupported()
    const file=new File(chunks,'round.'+ext,{type})
    if(file.size>maxBytes)throw Error('Видео больше 20 МБ. Сократите запись.')
    report(1)
    return file
  }catch(error){
    if(signal?.aborted)throw aborted()
    if(error instanceof DOMException||error instanceof TypeError)throw unsupported()
    throw error
  }finally{
    clearInterval(poll)
    if(recorder){
      recorder.onstop=recorder.onerror=recorder.ondataavailable=null
      if(recorder.state!=='inactive')try{recorder.stop()}catch{}
    }
    if(audio){
      audio.onended=null
      try{audio.stop()}catch{}
      audio.disconnect()
    }
    stream?.getTracks().forEach(track=>track.stop())
    for(const {player:v,url} of cuts){
      if(!v)continue
      v.onerror=v.onloadeddata=v.onseeked=null
      v.pause();v.removeAttribute('src');v.load()
      if(url)URL.revokeObjectURL(url)
    }
    if(video&&ctx)await ctx.close().catch(()=>{})
  }
}

