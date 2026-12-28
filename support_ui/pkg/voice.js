// The embedded demo never sends audio anywhere. Capture is scoped to one open client chat.
const voiceTime=ms=>{
 const s=Math.max(ms>0?1:0,Math.round(ms/1000))
 return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')
}
const voiceElapsed=(ms,max=60000)=>voiceTime(Math.floor(Math.min(ms,max)/1000)*1000)
const voiceBars=values=>values?.length?values.slice(0,48).map(x=>
 '<i style="--amp:'+Math.round(3+22*Math.max(0,Math.min(1,Number(x)||0)))+'px"></i>').join(''):'<i class="as-line-only"></i>'
function voiceToggle(id,v){
 const open=voiceExpanded(id,v)
 return button('voiceText:'+id,icon('transcript',16)+l('Расшифровка','Transcript')+icon('down',14,'as-trans-caret'),'as-trans-toggle','aria-expanded="'+open+'"')
}
function voiceExpanded(id,v){
 return book.voice.folds.get(role+':'+id)??staff()
}
function voiceMessage(m,stamp){
 const v=m.voice,id=m.id,ready=v.status==='ready'&&!!v.transcript
 const show=ready&&voiceExpanded(id,v)
 const note=v.status==='pending'?l('Расшифровываем…','Transcribing…'):v.status==='local'?l('В макете без расшифровки','Local preview only'):l('Не удалось распознать речь','Could not transcribe')
 const listen=v.status==='pending'&&m.delivery==='ok'?'<span class="as-listening" aria-hidden="true"><i></i><i></i><i></i></span>':''
 const label=m.delivery==='error'?l('Запись не отправлена','Recording not sent'):m.delivery==='pending'?l('Отправляем…','Sending…'):note
 const link=button('msg:'+id,stamp,'as-vstamp','aria-label="'+esc(bodyText(m))+'" aria-haspopup="dialog"')
 return '<div class="as-voice">'+voicePlayer(id,v)+
 '<div class="as-vbottom">'+(ready?voiceToggle(id,v):'<small role="status">'+listen+label+'</small>')+link+'</div>'+
 (ready?'<div class="as-trans" aria-hidden="'+!show+'"><div><span dir="auto">'+esc(v.transcript)+'</span></div></div>':'')+'</div>'
}
function voicePlayer(id,v){
 const wave=voiceBars(v.peaks)
 if(v.example){
   if(!id)return '<div class="as-player"><span class="as-sample-clock">'+voiceTime(v.ms)+'</span><div class="as-wave" aria-hidden="true">'+wave+'</div></div>'
   const label=role==='client'?button('voiceDemo','<span>'+icon('reset',14)+l('Пример','Demo')+'</span><small>'+voiceTime(v.ms)+'</small>','as-run-demo','aria-label="'+l('Пример удаления записи','Preview voice deletion')+'"'):'<small>'+l('Пример','Demo')+'<br>'+voiceTime(v.ms)+'</small>'
   return '<div class="as-player as-vexample"><span class="as-vbadge">'+icon('mic',21)+'</span><div class="as-wave" aria-hidden="true">'+wave+'</div><span class="as-vduration">'+label+'</span></div>'
 }
 const p=book.voice.player
 const active=p?.v===v,playing=active&&!p.audio.paused
 const ms=active?p.ms:0
 const action=ib('voicePlay:'+id,playing?'pause':'play',playing?l('Пауза','Pause'):l('Слушать','Play'),'as-vplay',20)
 const rate=button('voiceSpeed:'+id,'<span>'+book.voice.speed+'×</span>','as-vspeed','aria-label="'+l('Скорость','Speed')+' '+book.voice.speed+'×"')
 const timeline='<div class="as-wave" style="--pct:'+Math.min(100,ms/v.ms*100)+'%"><div aria-hidden="true">'+wave+'</div><div aria-hidden="true">'+wave+'</div>'+
 '<input type="range" min="0" max="'+v.ms+'" step="1" value="'+Math.round(ms)+'" class="as-vrange cursor-interaction" aria-label="'+l('Перемотать','Seek')+'" aria-valuetext="'+voiceElapsed(ms)+' / '+voiceTime(v.ms)+'"></div>'
 return '<div class="as-player" data-player="'+id+'">'+action+timeline+'<small class="as-vtime">'+(active&&!p.audio.ended?voiceElapsed(ms):voiceTime(v.ms))+'</small>'+(id?rate:'')+'</div>'
}
function canRecord(t,d){
 return role==='client'&&page==='chat'&&t===current()&&clientThread(t.id)&&!broken&&!modal&&!panel&&!d.edit&&!d.prepare&&!d.images.length&&!d.body.trim()
}
function voiceComposer(t,d){
 const c=book.voice.capture
 const caption=c.demo?l('Пример записи · микрофон выключен','Demo recording · microphone off'):c.preview?l('Локальная запись · без отправки на сервер','Local recording · stays on this device'):
   c.wait?l('Запрашиваем доступ к микрофону…','Requesting microphone access…'):l('Идёт запись · до 1 минуты','Recording · up to 1 minute')
 const bin='<svg class="lineicon" width="24" height="24" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" fill="none" aria-hidden="true"><path class="as-bin-lid" d="M3.2 6.5H20.8M8.5 6.4V5q0-2 2-2h3q2 0 2 2v1.4"/><path d="M5.3 8.5l.8 9.65q.2 2.85 3 2.85h5.8q2.8 0 3-2.85l.8-9.65M10 10.8l.18 6.1M14 10.8l-.18 6.1"/></svg>'
 const remove=button('voiceDiscard',bin,'as-icon as-vtrash','aria-label="'+l('Удалить запись','Discard recording')+'"')
 const middle=c.preview?voicePlayer(0,c.preview):
   '<div class="as-vmeter"><span class="as-vdot" '+(c.wait?'hidden':'')+'></span><span class="as-clock">'+voiceElapsed(c.ms)+'</span><div class="as-wave" aria-hidden="true">'+voiceBars(c.samples)+'</div></div>'
 const end=c.preview?ib('voiceSend','send',l('Отправить голосовое','Send voice message'),'as-vsubmit',22,c.lock?'disabled':''):
   ib('voiceStop','stop',l('Остановить запись','Stop recording'),'as-vstop',22,c.wait?'disabled':'')
 return '<div class="as-compose as-voicebox">'+(d.quote?quote(t,d.quote,true):'')+
 '<small role="status">'+caption+'</small><div class="as-voicedock as-dock">'+remove+middle+end+'</div></div>'
}
function voiceRelease(v){
 if(!v)return
 if(book.voice.player?.v===v)voicePause(true)
 if(v.src?.startsWith('blob:'))URL.revokeObjectURL(v.src)
}
function voiceDiscard(refreshView=true,animate=false){
 const c=book.voice.capture
 book.voice.capture=null
 if(c?.unlock)clearTimeout(c.unlock)
 c?.ctrl?.cancel()
 voiceRelease(c?.preview)
 if(!refreshView||!c)return
 if(animate){
   try{if(book.motion?.discard())return}catch{}
   haptic('light')
 }
 refresh()
}
function voicePause(dispose=false){
 const p=book.voice.player
 if(!p)return
 p.audio.pause()
 if(dispose){
   book.voice.player=null
   p.audio.removeAttribute('src');p.audio.load()
 }
 voiceProgress(p)
}
book.voice={
 capture:null, player:null, folds:new Map(),speed:1,
 pause:voicePause,release:voiceRelease,discard:voiceDiscard,
 leave(){voicePause(true);voiceDiscard(false)},
 reset(){
   this.leave()
   for(const t of threads)for(const m of t.messages)voiceRelease(m.voice)
   this.folds.clear();this.speed=1
 }
}
function voiceProgress(p){
 const row=$('.as-player[data-player="'+p.id+'"]')
 if(!row)return
 const active=book.voice.player===p
 const playing=active&&!p.audio.paused
 const btn=row.querySelector('.as-vplay')
 if(btn.dataset.playing!==String(playing)){
   btn.dataset.playing=String(playing)
   btn.innerHTML=icon(playing?'pause':'play',20)
   btn.setAttribute('aria-label',playing?l('Пауза','Pause'):l('Слушать','Play'))
 }
 const ms=active?Math.min(p.ms,p.v.ms):0
 const range=row.querySelector('.as-vrange')
 range.value=Math.round(ms)
 range.setAttribute('aria-valuetext',voiceElapsed(ms)+' / '+voiceTime(p.v.ms))
 row.querySelector('.as-vtime').textContent=active&&!p.audio.ended?voiceElapsed(ms):voiceTime(p.v.ms)
 row.querySelector('.as-wave').style.setProperty('--pct',100*ms/p.v.ms+'%')
}
function voicePrepare(id,v){
 if(!v||!v.src||v.example||book.voice.capture?.ctrl)return null
 if(book.voice.player?.v===v)return book.voice.player
 voicePause(true)
 const audio=new Audio()
 const p=book.voice.player={id,v,audio,ms:0}
 const active=()=>book.voice.player===p
 const fail=p.fail=()=>{
   if(!active())return
   voicePause(true)
   toast(l('Не удалось воспроизвести запись','Unable to play this recording'))
 }
 audio.onplay=audio.onpause=()=>{if(active())voiceProgress(p)}
 audio.ontimeupdate=()=>{
   if(!active()||p.seek!=null)return
   p.ms=audio.currentTime*1000
   voiceProgress(p)
 }
 audio.onloadedmetadata=()=>{
   if(!active()||p.seek==null)return
   try{audio.currentTime=p.seek/1000}catch{}
   p.seek=null
 }
 audio.onended=()=>{if(active()){p.ms=0;voiceProgress(p)}}
 audio.onerror=fail
 audio.preload='metadata'
 audio.src=v.src
 audio.playbackRate=book.voice.speed
 return p
}
function voiceSeek(el){
 const id=Number(el.closest('[data-player]').dataset.player)
 const v=id?visible(current()).find(m=>m.id===id)?.voice:book.voice.capture?.preview
 const p=voicePrepare(id,v)
 if(!p)return
 p.ms=el.valueAsNumber
 if(!p.audio.readyState)p.seek=p.ms
 else try{p.audio.currentTime=p.ms/1000}catch{toast(l('Перемотка недоступна','Cannot seek'))}
 voiceProgress(p)
}
async function voiceStart(t,d){
 if(!canRecord(t,d)||book.voice.capture)return
 voicePause(true)
 d.error=''
 const c=book.voice.capture={t,wait:true,ms:0,samples:Array(32).fill(0)}
 const valid=()=>book.voice.capture===c&&role==='client'&&current()===t
 function fail(code){
   if(!valid())return
   book.voice.capture=null
   const errors={
     unsupported:['Здесь нет доступа к записи. Попробуйте открыть чат в браузере.','Recording unavailable here. Try opening the chat in your browser.'],
     denied:['Нет доступа к микрофону. Проверьте разрешения приложения.','Microphone unavailable. Check app permissions.'],
     interrupted:['Запись прервана. Попробуйте ещё раз.','Recording interrupted. Please try again.'],
     tooShort:['Слишком короткая запись. Попробуйте ещё раз.','Recording too short. Please try again.'],
     tooLarge:['Запись больше 2 МБ. Запишите короче.','Recording over 2 MB. Try a shorter message.']
   }
   d.error=tx(errors[code]||['Не удалось записать голосовое','Unable to record a voice message'])
   refresh();haptic('error')
 }
 c.ctrl=createSupportRecorder({
  onLevel({ms,level}){
    if(!valid())return
    c.ms=ms
    c.samples.shift();c.samples.push(level)
    const counter=$('.as-vmeter .as-clock'),wave=$('.as-vmeter .as-wave')
    if(!counter||!wave)return
    const seconds=voiceElapsed(ms)
    if(counter.textContent!==seconds)counter.textContent=seconds
    const bar=wave.firstElementChild
    if(bar){bar.style.setProperty('--amp',Math.round(3+22*level)+'px');wave.append(bar);book.motion?.advance(wave)}
  },
  onError:fail,
  onFinish({blob,ms,peaks}){
    if(!valid())return
    c.ctrl=null
    try{c.preview={src:URL.createObjectURL(blob),blob,ms,peaks,status:'local'}}catch{return fail('other')}
    // A second tap on Stop must not fall through to Send in the same place.
    c.lock=true
    c.unlock=setTimeout(()=>{
      if(!valid())return
      c.lock=false
      const b=$('.as-vsubmit')
      if(b)b.disabled=false
    },380)
    const anchor=book.motion?.hold()
    refresh();book.motion?.shell('preview',anchor);haptic('select')
  }
 })
 haptic('light')
 const started=c.ctrl.start()
 if(valid()){
   const anchor=book.motion?.hold()
   refresh()
   book.motion?.shell('asking',anchor)
 }
 if(await started&&valid()){
   c.wait=false
   const btn=$('.as-vstop'),dot=$('.as-vdot'),label=$('.as-voicebox>small')
   if(btn&&dot&&label){
     btn.disabled=false;dot.hidden=false
     label.textContent=l('Идёт запись · до 1 минуты','Recording · up to 1 minute')
   }else refresh()
 }
}
function revealVoice(el,m,open){
 const region=el.querySelector('.as-trans'),feed=log()
 const follow=atEnd(feed),toggle=el.querySelector('.as-trans-toggle')
 if(!region||!toggle||!feed)return
 book.voice.folds.set(role+':'+m.id,open)
 region.releaseFollow?.()
 if(!open)book.transcript?.close(el)
 toggle.setAttribute('aria-expanded',String(open))
 region.setAttribute('aria-hidden',String(!open))
 if(open)book.transcript?.open(el)
 if(!open||!follow)return
 // Do not scroll the first lines off the top of the viewport for long transcripts.
 const events=new AbortController(),opts={passive:true,signal:events.signal}
 let observer,timer
 const end=region.releaseFollow=()=>{
   events.abort();observer?.disconnect();clearTimeout(timer);region.releaseFollow=null
 }
 const fit=()=>{
   if(events.signal.aborted||!el.isConnected)return end()
   const box=feed.getBoundingClientRect(),y=toggle.getBoundingClientRect().top-box.top-4
   const overflow=feed.scrollHeight-feed.clientHeight-feed.scrollTop
   if(overflow>0&&y>0)feed.scrollTop+=Math.min(y,overflow)
 }
 for(const name of ['pointerdown','wheel','touchstart','keydown'])feed.addEventListener(name,end,opts)
 if(window.ResizeObserver&&!lowMotion()){
   observer=new ResizeObserver(fit)
   observer.observe(region)
   timer=setTimeout(end,390)
 }else{fit();end()}
}
function voiceAction(k,id,t,d,m){
 const state=book.voice,c=state.capture
 if(k==='voiceText'&&m?.voice?.status==='ready'){
   const el=$('.as-row[data-id="'+id+'"] .as-voice')
   if(!el)return
   revealVoice(el,m,!voiceExpanded(id,m.voice))
   haptic('select')
   return
 }
 if(k==='voicePlay'){
   const p=voicePrepare(id,id?m?.voice:c?.preview)
   if(!p)return
   if(!p.audio.paused)return voicePause()
   p.audio.play().catch(err=>{if(err?.name!=='AbortError')p.fail()})
   return
 }
 if(k==='voiceSpeed'&&m?.voice){
   state.speed=state.speed===1?1.5:state.speed===1.5?2:1
   if(state.player)state.player.audio.playbackRate=state.speed
   for(const btn of $$('.as-vspeed')){
     const number=btn.firstElementChild
     number.textContent=state.speed+'×'
     number.classList.add('as-rate-flip')
     number.onanimationend=()=>number.classList.remove('as-rate-flip')
     btn.setAttribute('aria-label',l('Скорость','Speed')+' '+state.speed+'×')
   }
   haptic('select')
   return
 }
 if(k==='voiceDemo'){
   if(c?.demo)return voiceDiscard(true,true)
   return demoVoiceDraft()
 }
 if(k==='voiceStart')return voiceStart(t,d)
 if(!c||c.t!==t||role!=='client'||page!=='chat')return
 if(k==='voiceDiscard'){voiceDiscard(true,true);return}
 if(k==='voiceStop'&&!c.wait){c.ctrl?.stop();return}
 if(k!=='voiceSend'||c.lock||!c.preview||!canRecord(t,d))return
 voicePause(true)
 const flight=book.motion?.beforeSend()
 const sent={...msg('client','',0,[],d.quote),at:dateStamp(),delivery:'draft',voice:c.preview}
 if(c.demo)sent.voice={...c.preview,status:'pending'}
 state.capture=null;d.quote=0;d.error='';marker=null
 t.messages.push(sent)
 attempt(sent,t)
 paint({bottom:true,sent:!flight,focus:false})
 book.motion?.sent(flight)
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)voicePause()})
window.addEventListener('pagehide',()=>{const hadCapture=!!book.voice.capture;book.voice.leave();if(hadCapture)refresh()})
function onSupportDeactivated(){
 voicePause()
 if(book.voice.capture?.ctrl)voiceDiscard()
}
window.Telegram?.WebApp?.onEvent?.('deactivated',onSupportDeactivated)
