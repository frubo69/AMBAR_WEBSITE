// Один сеанс на явное нажатие клиента. На выходе только локальный черновик.
function createSupportRecorder({onLevel,onFinish,onError}={}){
  // Оставить 200 мс до серверного предела для последнего кадра AAC и задержки таймера.
  const maxMs=60000, stopAt=maxMs-200, minMs=600, maxBytes=2*1024*1024
  const parts=[], samples=[], detach=[]
  let phase='idle', stream, recorder, ctx, source, analyser, waveform
  let tick, deadline, finalizer, started=0, duration=0, size=0, abortStart

  function listen(node,name,fn){
    if(!node?.addEventListener)return
    node.addEventListener(name,fn)
    detach.push(()=>node.removeEventListener(name,fn))
  }
  function stopTracks(value){
    for(const track of value?.getTracks()||[]){
      try{track.stop()}catch{}
    }
  }
  function closeMeter(){
    try{source?.disconnect()}catch{}
    try{analyser?.disconnect()}catch{}
    try{ctx?.close()?.catch(()=>{})}catch{}
    source=analyser=ctx=waveform=null
  }
  function release(){
    clearTimeout(deadline)
    clearInterval(tick)
    while(detach.length)detach.pop()()
    closeMeter()
    stopTracks(stream)
    stream=null
  }
  function done(code,result){
    if(phase==='done')return
    phase='done'
    abortStart?.(false)
    clearTimeout(finalizer)
    if(recorder){
      recorder.ondataavailable=recorder.onerror=recorder.onstop=null
      try{if(recorder.state!=='inactive')recorder.stop()}catch{}
    }
    release()
    recorder=null
    parts.length=samples.length=0
    if(code)onError?.(code)
    else if(result)onFinish?.(result)
  }
  function cancel(){done()}
  function interrupted(){done('interrupted')}
  function visibility(){if(globalThis.document?.hidden)interrupted()}
  function classify(err){
    switch(err?.name){
      case 'NotAllowedError':case 'PermissionDeniedError':case 'SecurityError':return 'denied'
      case 'NotSupportedError':case 'NotFoundError':return 'unsupported'
      case 'AbortError':case 'NotReadableError':case 'InvalidStateError':return 'interrupted'
      default:return 'other'
    }
  }

  // Замер амплитуды необязателен. Не подключать микрофон к динамику.
  function openMeter(){
    const Audio=globalThis.AudioContext||globalThis.webkitAudioContext
    if(!Audio)return
    try{
      ctx=new Audio()
      source=ctx.createMediaStreamSource(stream)
      analyser=ctx.createAnalyser()
      analyser.fftSize=512
      waveform=new Uint8Array(analyser.fftSize)
      source.connect(analyser)
      if(ctx.state==='suspended')ctx.resume()?.catch(()=>{})
    }catch{closeMeter()}
  }
  const elapsed=()=>Math.min(maxMs,Math.max(0,Math.floor(performance.now()-started)))
  function measure(){
    if(phase!=='recording')return
    const ms=elapsed()
    if(ms>=stopAt)return stop()
    let level=0
    if(analyser&&ctx.state==='running'){
      try{
        analyser.getByteTimeDomainData(waveform)
        let sum=0
        for(const byte of waveform)sum+=(byte-128)**2
        level=Math.min(1,Math.sqrt(sum/waveform.length)/32)
        samples.push(level)
      }catch{closeMeter()}
    }
    onLevel?.({ms,level})
  }
  function peaks(){
    const count=Math.min(48,samples.length),bars=[]
    for(let i=0;i<count;i++){
      const a=Math.floor(i*samples.length/count),b=Math.floor((i+1)*samples.length/count)
      bars.push(Math.max(...samples.slice(a,b)))
    }
    return bars
  }
  function receive(event){
    if((phase!=='recording'&&phase!=='stopping')||!event.data?.size)return
    size+=event.data.size
    if(size>maxBytes)return done('tooLarge')
    parts.push(event.data)
  }
  function finish(){
    if(phase!=='stopping'||!size)return interrupted()
    const type=parts.find(part=>part.type)?.type||recorder.mimeType
    if(!/^audio\/(webm|ogg|mp4|x-m4a|m4a)(;|$)/i.test(type||''))return done('unsupported')
    let blob
    try{blob=new Blob(parts,{type})}catch{return done('other')}
    done(null,{blob,ms:duration,peaks:peaks()})
  }
  function stop(){
    if(phase==='asking')return cancel()
    if(phase!=='recording')return
    duration=elapsed()
    if(duration<minMs)return done('tooShort')
    phase='stopping'
    // Команда stop предшествует последней порции данных. Микрофон закрываем сразу.
    finalizer=setTimeout(interrupted,5000)
    try{recorder.stop()}catch{return interrupted()}
    release()
  }
  function begin(Recorder){
    const options=[
      'audio/webm;codecs=opus','audio/ogg;codecs=opus',
      'audio/mp4;codecs=mp4a.40.2','audio/mp4','audio/webm',''
    ]
    let lastError
    for(const mimeType of options){
      try{
        if(mimeType&&Recorder.isTypeSupported&&!Recorder.isTypeSupported(mimeType))continue
        const config={audioBitsPerSecond:24000}
        if(mimeType)config.mimeType=mimeType
        recorder=new Recorder(stream,config)
        recorder.ondataavailable=receive
        recorder.onstop=finish
        recorder.onerror=e=>done(classify(e.error))
        started=performance.now()
        phase='recording'
        recorder.start(1000)
        return
      }catch(err){
        if(phase==='done')return
        if(recorder){
          recorder.ondataavailable=recorder.onerror=recorder.onstop=null
          try{if(recorder.state!=='inactive')recorder.stop()}catch{}
          recorder=null
        }
        if(err.name!=='NotSupportedError'&&err.name!=='TypeError')throw err
        lastError=err
      }
    }
    throw lastError
  }
  async function start(){
    if(phase!=='idle')return false
    phase='asking'
    const devices=globalThis.navigator?.mediaDevices,Recorder=globalThis.MediaRecorder
    if(!devices?.getUserMedia||!Recorder){done('unsupported');return false}
    if(globalThis.document?.hidden){interrupted();return false}
    try{
      listen(globalThis.document,'visibilitychange',visibility)
      listen(globalThis.window,'pagehide',interrupted)
      listen(globalThis.document,'freeze',interrupted)
      const canceled=new Promise(resolve=>{abortStart=resolve})
      const request=devices.getUserMedia({audio:{
        channelCount:{ideal:1},echoCancellation:true,noiseSuppression:true
      },video:false}).then(value=>{
        if(phase!=='asking'){stopTracks(value);return false}
        stream=value
        const track=stream.getAudioTracks()[0]
        if(!track||track.readyState==='ended'||track.enabled===false||globalThis.document?.hidden){
          interrupted()
          return false
        }
        listen(track,'ended',interrupted)
        listen(track,'mute',interrupted)
        listen(stream,'inactive',interrupted)
        begin(Recorder)
        if(phase!=='recording')return false
        deadline=setTimeout(stop,Math.max(0,stopAt-elapsed()))
        openMeter()
        tick=setInterval(measure,50)
        return true
      })
      return await Promise.race([request,canceled])&&phase==='recording'
    }catch(err){done(classify(err));return false}
    finally{abortStart=null}
  }
  return {start,stop,cancel}
}
