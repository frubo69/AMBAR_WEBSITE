// One instance per visible composer. No microphone or local audio survives destroy().
function wireRecorder({button,host,onReady,onError,haptic=()=>{},icon,onMode=()=>{}}){
  const max=120, holdDelay=360, base=button.innerHTML, label=button.getAttribute('aria-label')
  const events=new AbortController(), options={signal:events.signal}
  const $=s=>host.querySelector(s)
  const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
  const bin='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="recLid" d="M3.3 6.4h17.4 M8.7 6.4V5A1.7 1.7 0 0 1 10.4 3.3h3.2A1.7 1.7 0 0 1 15.3 5v1.4"/><path d="M5.5 9 6.3 19q.2 2 2.4 2h6.6q2.2 0 2.4-2l.8-10M10 10.5l.2 6.5M14 10.5l-.2 6.5"/></svg>'
  let current=null, pointer=null, ignoreClick=0, destroyed=false
  host.classList.add('recHost')
  host.hidden=true
  button.classList.add('recKey')
  function buttonMode(mode){
    const meta={requesting:['X','Отменить запрос'],recording:['Square','Остановить запись'],preview:['ArrowUp','Отправить голосовое']}
    if(meta[mode]){
      button.dataset.rec=mode
      button.setAttribute('aria-label',meta[mode][1])
      button.innerHTML=mode==='recording'?'<span class="stopShape"></span>'+base:icon(meta[mode][0],24)
    }else{
      delete button.dataset.rec
      button.innerHTML=base
      if(label===null)button.removeAttribute('aria-label')
      else button.setAttribute('aria-label',label)
    }
  }
  function mode(t,value){
    t.mode=value
    buttonMode(value)
    host.hidden=false
    onMode(value)
    haptic()
  }
  function release(t){
    clearInterval(t.tick)
    clearTimeout(t.hold)
    t.observer?.disconnect()
    clearTimeout(t.limit)
    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})
    t.stream=null
    const ctx=t.ctx
    if(ctx&&ctx.state!=='closed')ctx.close().catch(()=>{})
    t.ctx=null
  }
  function reset(){
    const t=current
    if(!t)return
    current=null
    pointer=null
    clearTimeout(t.discard)
    if(t.rec){
      t.rec.ondataavailable=t.rec.onstop=t.rec.onerror=null
      if(t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    }
    release(t)
    if(t.audio){
      t.audio.onerror=t.audio.onended=t.audio.ontimeupdate=null
      t.audio.pause()
      t.audio.removeAttribute('src')
      t.audio.load()
      URL.revokeObjectURL(t.url)
    }
    host.replaceChildren()
    host.hidden=true
    host.classList.remove('recClear','recHold','recSwipe','recLocked','recPress')
    for(const key of ['--lift','--pull'])host.style.removeProperty(key)
    button.style.removeProperty('--level')
    button.style.removeProperty('--rise')
    buttonMode('idle')
    if(!destroyed)onMode('idle')
  }
  function fail(t,message){
    if(current!==t)return
    reset()
    onError(message)
  }
  function discard(t){
    if(!t||current!==t||t.discard)return
    pointer=null
    if(t.mode==='requesting'){reset();return}
    if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
    if(t.rec?.state==='recording')try{t.rec.stop()}catch{}
    release(t)
    t.audio?.pause()
    haptic()
    if(matchMedia('(prefers-reduced-motion: reduce)').matches){reset();return}
    host.classList.add('recClear')
    t.discard=setTimeout(()=>{if(current===t)reset()},210)
  }

  function strip(t,preview=false){
    const play='<button type="button" class="recPlay cursor-interaction" aria-label="Прослушать запись">'+icon('Play',17)+'</button>'
    const wave='<div class="recWave" aria-hidden="true"></div>'
    const timer='<time>0:00</time>'
    const hint='<span class="recSwipeHint" aria-hidden="true">'+icon('ChevronLeft',15)+'Отменить</span>'
    const lock='<span class="recLock" aria-hidden="true"><svg width="20" height="21" viewBox="0 0 20 21" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"><path class="shackle" d="M6 9V6a4 4 0 0 1 8 0v3"/><rect x="3.5" y="9" width="13" height="10" rx="3"/><path d="M10 13v2"/></svg>'+icon('ChevronUp',15)+'</span>'
    host.innerHTML='<button type="button" class="recTrash cursor-interaction" aria-label="Удалить запись">'+bin+'</button>'+
      '<div class="recStrip">'+(preview?play+'<div class="recRail">'+wave+timer+'</div>':'<i class="recDot"></i>'+timer+wave+hint)+'</div>'+(preview?'':lock)
    $('.recTrash').onclick=()=>discard(t)
    t.clock=$('time')
    const rail=$('.recWave')
    function resize(){
      const n=Math.max(8,Math.min(96,Math.round(rail.clientWidth/4.5)))
      if(t.bars?.length===n&&rail.firstChild)return
      rail.innerHTML='<i></i>'.repeat(n)
      t.bars=Array.from(rail.children)
      if(preview){
        for(let i=0;i<n;i++){
          const start=Math.floor(i*t.peaks.length/n)
          const end=Math.max(start+1,Math.floor((i+1)*t.peaks.length/n))
          t.bars[i].style.height=(Math.max(.125,...t.peaks.slice(start,end))*16)+'px'
        }
      }
    }
    resize()
    if(window.ResizeObserver){
      t.observer=new ResizeObserver(resize)
      t.observer.observe(rail)
    }
  }
  function send(t){
    if(t!==current||t.discard)return
    const {file,seconds}=t
    reset()
    haptic()
    onReady(file,Number(seconds.toFixed(2)))
  }
  function preview(t){
    if(t!==current||t.discard)return
    release(t)
    t.seconds=t.seconds||Math.min(max,(performance.now()-t.start)/1000)
    if(!t.parts.length||t.seconds<.35){fail(t,'Запись слишком короткая. Попробуйте ещё раз.');return}
    const mime=(t.rec.mimeType||t.parts[0].type).split(';')[0]
    const ext={'audio/webm':'webm','audio/mp4':'m4a','audio/ogg':'ogg'}[mime]
    if(!ext){fail(t,'Этот формат записи не поддерживается.');return}
    t.file=new File(t.parts,'voice.'+ext,{type:mime})
    if(t.sendOnStop){send(t);return}
    t.url=URL.createObjectURL(t.file)
    const audio=t.audio=new Audio(t.url)
    strip(t,true)
    mode(t,'preview')
    t.clock.textContent=time(Math.ceil(t.seconds))
    const play=$('.recPlay')
    function showPlaying(playing){
      play.innerHTML=icon(playing?'Pause':'Play',17)
      play.setAttribute('aria-label',playing?'Пауза':'Прослушать запись')
    }
    play.onclick=()=>{
      if(t!==current||t.discard)return
      if(!audio.paused){audio.pause();showPlaying(false);return}
      audio.play().then(()=>{if(current===t)showPlaying(true)}).catch(()=>{if(current===t&&!t.discard)onError('Не удалось воспроизвести запись.')})
    }
    audio.ontimeupdate=()=>{
      const fraction=audio.currentTime/(Number.isFinite(audio.duration)&&audio.duration>0?audio.duration:t.seconds)
      t.bars.forEach((bar,i)=>bar.classList.toggle('recPlayed',i<t.bars.length*fraction))
      t.clock.textContent=time(Math.ceil(Math.max(0,t.seconds-audio.currentTime)))
    }
    audio.onended=()=>{
      showPlaying(false)
      t.clock.textContent=time(Math.ceil(t.seconds))
      t.bars.forEach(bar=>bar.classList.remove('recPlayed'))
    }
  }
  function stop(t,sendOnStop=false){
    if(current!==t||t.mode!=='recording'||t.stopping||t.discard)return
    t.stopping=true
    t.sendOnStop=sendOnStop
    host.classList.remove('recHold','recSwipe','recPress')
    t.seconds=Math.min(max,(performance.now()-t.start)/1000)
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
      if(current!==t||t.stopping||t.discard)return
      const elapsed=(performance.now()-t.start)/1000
      if(elapsed>=max){stop(t);return}
      if(t.clock.textContent!==time(elapsed))t.clock.textContent=time(elapsed)
      if(!analyser)return
      analyser.getByteTimeDomainData(bytes)
      let sum=0
      for(const sample of bytes)sum+=(sample-128)**2
      const peak=Math.min(1,.1+Math.sqrt(sum/bytes.length)/18)
      t.peaks.push(peak)
      const offset=t.peaks.length-t.bars.length
      t.bars.forEach((bar,i)=>bar.style.height=((t.peaks[i+offset]||.1)*20)+'px')
      if(host.classList.contains('recHold'))button.style.setProperty('--level',peak.toFixed(2))
    },65)
  }
  async function begin(){
    if(current||destroyed)return
    if(!navigator.mediaDevices?.getUserMedia||typeof MediaRecorder==='undefined'){
      pointer=null
      onError('Микрофон недоступен. Откройте в браузере по HTTPS или прикрепите аудиофайл.')
      return
    }
    const t=current={parts:[],peaks:[]}
    host.innerHTML='<span class="recWait" role="status">Доступ к микрофону…</span>'
    mode(t,'requesting')
    try{
      const stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false})
      if(current!==t){stream.getTracks().forEach(track=>track.stop());return}
      t.stream=stream
      const mimeType=['audio/webm;codecs=opus','audio/mp4','audio/ogg;codecs=opus','audio/webm'].find(x=>MediaRecorder.isTypeSupported?.(x))
      const rec=t.rec=new MediaRecorder(stream,mimeType?{mimeType,audioBitsPerSecond:56000}:{})
      rec.ondataavailable=e=>{if(e.data.size&&current===t)t.parts.push(e.data)}
      rec.onstop=()=>preview(t)
      rec.onerror=()=>fail(t,'Микрофон недоступен. Попробуйте ещё раз.')
      stream.getAudioTracks().forEach(track=>track.onended=()=>stop(t))
      rec.start()
      t.start=performance.now()
      strip(t)
      if(pointer&&!pointer.locked)host.classList.add('recPress')
      mode(t,'recording')
      if(pointer&&!pointer.locked)t.hold=setTimeout(()=>{
        if(current===t&&pointer&&!pointer.locked&&!t.stopping)host.classList.add('recHold')
      },holdDelay)
      meter(t)
      t.limit=setTimeout(()=>stop(t),max*1000)
    }catch(error){
      fail(t,error.name==='NotAllowedError'?'Разрешите доступ к микрофону в настройках устройства.':'Не удалось начать запись. Проверьте микрофон.')
    }
  }
  function press(){
    const t=current
    if(!t){begin();return}
    if(t.discard)return
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){stop(t);return}
    if(t.mode==='preview')send(t)
  }
  button.addEventListener('pointerdown',e=>{
    if(!e.isPrimary||e.button!==0||pointer)return
    if(current){ignoreClick=0;return}
    pointer={id:e.pointerId,x:e.clientX,y:e.clientY,start:performance.now()}
    ignoreClick=performance.now()+800
    try{button.setPointerCapture(e.pointerId)}catch{}
    begin()
  },options)
  function drag(e){
    if(pointer?.id!==e.pointerId||!current||pointer.locked||current.stopping)return
    const dx=Math.max(0,pointer.x-e.clientX),dy=Math.max(0,pointer.y-e.clientY)
    if(dy>=56&&dy>dx){
      pointer.locked=true
      host.classList.remove('recHold','recSwipe','recPress')
      host.classList.add('recLocked')
      haptic()
    }else if(dx>=78){
      ignoreClick=performance.now()+600
      discard(current)
    }else{
      if(dx>9||dy>9)host.classList.add('recHold')
      const lift=Math.min(1,dy/56)
      host.style.setProperty('--lift',lift)
      button.style.setProperty('--rise',lift)
      host.style.setProperty('--pull',dx/78)
      host.classList.toggle('recSwipe',dx>27)
    }
  }
  button.addEventListener('pointermove',drag,options)
  button.addEventListener('pointerup',e=>{
    drag(e)
    if(pointer?.id!==e.pointerId)return
    ignoreClick=performance.now()+550
    const t=current,p=pointer
    pointer=null
    host.classList.remove('recHold','recSwipe','recPress')
    if(!t||p.locked)return
    // A long press released before permission was granted must not start recording later.
    if(performance.now()-p.start<holdDelay)return
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){
      if(performance.now()-t.start<holdDelay){discard(t);return}
      stop(t,true)
    }
  },options)
  function cancelPointer(e){
    if(pointer?.id!==e.pointerId)return
    if(!pointer.locked)reset()
    pointer=null
  }
  button.addEventListener('pointercancel',cancelPointer,options)
  button.addEventListener('lostpointercapture',cancelPointer,options)
  button.addEventListener('contextmenu',e=>e.preventDefault(),options)
  button.addEventListener('click',e=>{
    e.preventDefault()
    e.stopPropagation()
    if(e.detail&&performance.now()<ignoreClick){ignoreClick=0;return}
    press()
  },options)
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden||!current)return
    if(current.mode==='recording')stop(current)
    else if(current.mode==='requesting')reset()
    else if(current.audio&&!current.audio.paused)$('.recPlay')?.click()
  },options)
  window.addEventListener('pagehide',reset,options)
  return {
    active:()=>!!current,
    cancel:reset,
    destroy(){
      destroyed=true
      events.abort()
      reset()
      button.classList.remove('recKey')
    }
  }
}
