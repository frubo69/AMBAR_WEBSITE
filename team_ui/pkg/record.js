// One instance per visible composer. No microphone or local audio survives destroy().
function wireRecorder({button,host,onReady,onError,haptic=()=>{},icon,onMode=()=>{}}){
  const max=120, holdDelay=280, minAudio=360, base=button.innerHTML, label=button.getAttribute('aria-label')
  const events=new AbortController(), options={signal:events.signal}
  const $=s=>host.querySelector(s)
  const time=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0')
  const bin='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="recLid" d="M3.3 6.4h17.4 M8.7 6.4V5A1.7 1.7 0 0 1 10.4 3.3h3.2A1.7 1.7 0 0 1 15.3 5v1.4"/><path d="M5.5 9 6.3 19q.2 2 2.4 2h6.6q2.2 0 2.4-2l.8-10M10 10.5l.2 6.5M14 10.5l-.2 6.5"/></svg>'
  let current=null, pointer=null, ignoreClick=false, destroyed=false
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
    t.observer?.disconnect()
    clearTimeout(t.limit)
    t.stream?.getTracks().forEach(track=>{track.onended=null;track.stop()})
    t.stream=null
    const ctx=t.ctx
    if(ctx&&ctx.state!=='closed')ctx.close().catch(()=>{})
    t.ctx=null
    if(t.audio){
      t.audio.onerror=t.audio.onended=t.audio.ontimeupdate=null
      t.audio.pause()
      t.audio.removeAttribute('src')
      t.audio.load()
      URL.revokeObjectURL(t.url)
      t.audio=null
    }
  }
  function reset(){
    clearHint();clearPointer()
    const t=current
    if(!t)return
    current=null
    clearTimeout(t.discard)
    clearTimeout(t.binClick)
    if(t.rec){
      t.rec.ondataavailable=t.rec.onstop=t.rec.onerror=null
      if(t.rec.state!=='inactive')try{t.rec.stop()}catch{}
    }
    release(t)
    host.replaceChildren()
    host.hidden=true
    host.inert=false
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
    clearPointer()
    if(t.mode==='requesting'){reset();return}
    if(t.rec)t.rec.onstop=t.rec.onerror=t.rec.ondataavailable=null
    if(t.rec?.state==='recording')try{t.rec.stop()}catch{}
    release(t)
    const target=$('.recTrash'),wave=$('.recWave')
    if(!target?.animate||!wave?.childElementCount||document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches){
      reset();haptic();return
    }
    const keyboard=target.matches(':focus-visible')
    // Keep the row in place until the lid closes, without keeping any live media.
    t.discard=setTimeout(()=>{
      if(current!==t)return
      reset()
      if(keyboard&&button.isConnected&&!document.hidden)button.focus({preventScroll:true})
    },528)
    t.binClick=setTimeout(()=>{if(current===t&&!document.hidden)haptic()},428)
    t.mode='discarding'
    onMode(t.mode)
    host.inert=true
    host.classList.add('recClear')
    try{foldWave(target,wave)}catch{reset()}
  }

  // Same hinge, impact and curved waveform motion as the Support recorder.
  function foldWave(target,wave){
    const fly=(node,frames,duration,delay,easing,fill)=>node.animate(frames,{duration,delay,easing,fill})
    const bin=target.querySelector('svg'),lid=target.querySelector('.recLid')
    const strips=Array.from(wave.children)
    const b=target.getBoundingClientRect(),w=wave.getBoundingClientRect()
    const cx=b.left+b.width/2+3,cy=b.top+b.height/2
    const widths=strips.map(el=>el.getBoundingClientRect())
    // The hinge is on the left. The open mouth faces the arriving wave.
    fly(lid,[
      {transform:'rotate(0deg)'},{transform:'rotate(6deg)',offset:.09},
      {transform:'rotate(-91deg)',offset:.29},{transform:'rotate(-79deg)',offset:.42},
      {transform:'rotate(-84deg)',offset:.73},{transform:'rotate(0deg)',offset:.84},
      {transform:'rotate(-13deg)',offset:.90},{transform:'rotate(0deg)'}
    ],510,0,'linear','forwards')
    fly(bin,[
      {transform:'none'},{transform:'translate(0,2px) scale(1.03,.84)',offset:.10},
      {transform:'translate(3px,-1px) scale(1.25) rotate(-5deg)',offset:.32},
      {transform:'translate(3px,0) scale(1.17) rotate(2deg)',offset:.66},
      {transform:'translate(3px,1px) scale(1.2,1.09)',offset:.78},
      {transform:'translate(3px,3px) scale(1.23,.94)',offset:.835},
      {transform:'translateY(-1px) scale(1.04,1.09)',offset:.92},
      {transform:'translateY(1px) scale(.86)',opacity:1,offset:.96},
      {transform:'scale(.5)',opacity:0}
    ],528,0,'linear','forwards')
    // Match the original heights. Animate at most 16 groups along a common curved path.
    const stride=Math.ceil(strips.length/16)
    const pool=document.createDocumentFragment()
    const flights=[]
    for(let i=0;i<strips.length;i+=stride){
      const start=widths[i],last=widths[Math.min(strips.length,i+stride)-1]
      const group=document.createElement('span')
      const x=(start.left+last.right)/2
      group.className='recFold'
      group.style.left=(start.left-w.left)+'px'
      group.style.width=(last.right-start.left)+'px'
      for(let j=i;j<Math.min(strips.length,i+stride);j++){
        const bar=strips[j]
        bar.style.width=widths[j].width+'px'
        bar.style.height=widths[j].height+'px'
        group.append(bar)
      }
      pool.append(group)
      const dx=cx-x,dy=cy-(w.top+w.height/2),part=i/strips.length
      const arc=19+Math.min(10,-dx*.048)
      // Quadratic approach. All motion is on transform and opacity.
      const keys=[{transform:'none',opacity:1,offset:0}]
      for(let j=1;j<=12;j++){
        const u=j/12,a=u*u*(2.7-1.7*u),q=1-u
        const px=dx*a,py=dy*a-4*arc*q*u-1.5*u
        const k=1-.89*a
        keys.push({offset:u,opacity:u<.86?1:Math.max(0,(1-u)/.14),
           transform:'translate3d('+px.toFixed(2)+'px,'+py.toFixed(2)+'px,0) rotate('+Math.round(40*Math.sin(u*Math.PI))+'deg) scale('+k.toFixed(3)+')'})
      }
      flights.push([group,keys,264+part*34,12+part*102])
    }
    wave.replaceChildren(pool)
    for(const f of flights)fly(...f,'linear','both')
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
      if(current!==t||t.discard)return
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
      audio.play().then(()=>{if(current===t&&!t.discard)showPlaying(true)}).catch(()=>{if(current===t&&!t.discard)onError('Не удалось воспроизвести запись.')})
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
      clearPointer()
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
      host.classList.add('recPress','recHold')
      mode(t,'recording')
      if(pointer)move(pointer.dx,pointer.dy)
      meter(t)
      t.limit=setTimeout(()=>stop(t),max*1000)
    }catch(error){
      fail(t,error.name==='NotAllowedError'?'Разрешите доступ к микрофону в настройках устройства.':'Не удалось начать запись. Проверьте микрофон.')
    }
  }
  let hint,timer
  function clearHint(){
    if(!hint)return
    clearTimeout(timer)
    button.classList.remove('isHinting')
    button.querySelector('.recCue')?.remove()
    hint.remove();hint=null
  }
  function showHint(){
    if(destroyed||current||button.disabled||button.hidden)return
    clearHint()
    // The visual cue stays inside the key. Its accessible equivalent is outside the button.
    hint=document.createElement('span')
    hint.className='recHint'
    hint.setAttribute('role','status')
    hint.setAttribute('aria-atomic','true')
    button.after(hint)
    hint.textContent='Удерживайте для записи'
    button.insertAdjacentHTML('beforeend','<svg class="recCue" aria-hidden="true" viewBox="0 0 46 46"><circle cx="23" cy="23" r="20" pathLength="100" transform="rotate(-90 23 23)"/></svg>')
    button.classList.add('isHinting')
    timer=setTimeout(clearHint,1800)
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
    clearHint()
    const p=pointer={id,x,y,dx:0,dy:0,locked:false}
    button.classList.add('recArming')
    p.delay=setTimeout(()=>{
      if(pointer!==p)return
      button.classList.remove('recArming')
      if(document.hidden||button.disabled||button.hidden||!button.isConnected||button.closest('[inert]'))return clearPointer()
      begin()
    },holdDelay)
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
      host.classList.remove('recHold','recSwipe','recPress')
      host.classList.add('recLocked')
      haptic()
    }else{
      const lift=Math.min(1,dy/56)
      host.style.setProperty('--lift',lift)
      button.style.setProperty('--rise',lift)
      host.style.setProperty('--pull',dx/78)
      host.classList.toggle('recSwipe',dx>27)
    }
  }
  function finish(){
    const t=current,p=pointer
    if(!p)return
    clearPointer()
    if(!t){showHint();return}
    host.classList.remove('recHold','recSwipe','recPress')
    if(p.locked||t.stopping)return
    // A release during permission capture must never leave the microphone on.
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){
      if(performance.now()-t.start<minAudio){reset();showHint();return}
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
    if(!t){showHint();return}
    if(t.mode==='requesting'){reset();return}
    if(t.mode==='recording'){stop(t);return}
    if(t.mode==='preview')send(t)
  },options)
  document.addEventListener('pointerdown',clearHint,{capture:true,...options})
  document.addEventListener('visibilitychange',()=>{
    if(!document.hidden)return
    clearHint();clearPointer()
    if(!current)return
    if(current.mode==='recording')stop(current)
    else if(current.mode==='requesting'||current.discard)reset()
    else if(current.audio&&!current.audio.paused)$('.recPlay')?.click()
  },options)
  window.addEventListener('pagehide',reset,options)
  return {
    active:()=>!!current||!!pointer,
    cancel:reset,
    destroy(){
      destroyed=true
      events.abort()
      reset()
      button.classList.remove('recKey')
    }
  }
}
