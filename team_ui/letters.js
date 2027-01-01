 // ── отправка без ожидания и лента по строкам (наш кусок внутри chat.js, ставит tools/build_team_ui.py) ──
 // Пакет ждал сервер: пока фото едут, раздел не отвечал, а ушёл из чата — отправка пропадала.
 // Теперь текст, фото и файл встают в ленту сразу, поле свободно, клавиатура на месте, из чата можно уйти.
 // Текст уходит своей очередью, вложения — своей; записи по-прежнему живут в outbox пакета, а голосовые стоят в ленте здесь же.
 const unsent=new Map(),landed=new Map(),claimed=new Set(),mailing=new Set()
 // Что пишет кнопка — голос или кружок: у каждого чата своё, помнится и после перезапуска.
 const choiceOf=id=>{
   const place='ambar_team_round',all=()=>{try{return JSON.parse(localStorage.getItem(place))||[]}catch{return []}}
   return {get:()=>all().includes(id),set(on){
     try{localStorage.setItem(place,JSON.stringify([...all().filter(x=>x!==id),...(on?[id]:[])].slice(-200)))}catch{}
   }}
 }
 let letterSerial=0
 // Неотправленное глазами ленты — обычные сообщения с номером «n1»: ни меню, ни ответа у них нет.
 const waiting=r=>[...unsent.values()].filter(t=>t.rid===r.id&&t.actor===me).flatMap(t=>(t.files||[null]).map((f,i)=>({
   id:'n'+t.key+(i?'_'+i:''),next:i,letter:t,author:me,ts:t.ts,text:i?'':t.text,reply:i?null:t.reply,
   ...(f?{file:f.look}:{}),...(t.files?.length>1?{album:'n'+t.key}:{})}))).concat(spoken(r)).sort((a,b)=>a.ts-b.ts)
 // Альбом на сервере пишется по снимку: пока дошёл не весь, в ленте стоит наш.
 const arrived=(r,list)=>{
   const ids=new Set([...unsent.values()].filter(t=>t.rid===r.id).flatMap(t=>(t.files||[]).map(f=>f.remote?.id)))
   return list.filter(m=>!m.deleted&&!(m.file&&ids.has(m.file.id)))
 }
 const sight=k=>msg(k)||waiting(room()).find(m=>m.id===k)
 const unsentRow=(t,kind=t.look?'Record':'Text')=>'<div class="queuedRecord self" data-state="error"><div class="queuedStatus" role="status"><span>Не отправлено</span>'+
   btn('retry'+kind+':'+t.key,'Повторить отправку','Повторить')+ib('drop'+kind+':'+t.key,'Удалить неотправленное сообщение','Trash2','',17)+'</div></div>'
 function forgetLetter(item){
   unsent.delete(item.key)
   for(const f of item.files||[])if(f.look.local)URL.revokeObjectURL(f.look.local)
 }
 function post(input,text){
   const r=room(),list=fileDraft&&(fileDraft.photos||[fileDraft])
   const item={key:++letterSerial,actor:me,rid:id,since:r.since?.[me],nonce:uid(),text,reply,ts:Math.max(Date.now(),r.messages.at(-1)?.ts||0),state:'waiting',
     after:r.messages.at(-1)?.id||0,files:list&&list.map(({file})=>{
       file.gone=true
       return {file,remote:null,look:{id:'n'+(++letterSerial),name:file.name,mime:file.type,size:file.size,w:file.w,h:file.h,pic:file.pic,
         local:file.pic?.src||(file.type.startsWith('image/')?URL.createObjectURL(file):'')}}
     })}
   haptic('light');presence.idle()
   if(!list)sendOrigin=rememberSend(input,text)
   unsent.set(item.key,item)
   input.value='';nonce='';reply=null;fileDraft=null;storage.delete(id);renderRef();fit()
   if(sendOrigin)sendOrigin.scroll=sendOrigin.feed.scrollTop
   paint();bottom();sendOrigin=null
   refreshList();mailAll()
 }
 const mailAll=()=>{mail(false);mail(true)}
 async function mail(heavy){
   if(mailing.has(heavy))return
   mailing.add(heavy)
   try{
     for(let item;!destroyed&&(item=[...unsent.values()].find(t=>t.state==='waiting'&&!!t.files===heavy));){
       const live=()=>!destroyed&&me===item.actor&&unsent.get(item.key)===item
       item.state='sending'
       try{
         await deliver(item,live)
         if(!live())continue
         item.state='sent';item.seen=sequence
         pendingSync=true;syncPending()
       }catch(e){
         if(!live())continue
         if(e.status===409&&item.files){for(const f of item.files)f.remote=null;item.nonce=uid()}
         item.state='error';item.lost=!e.status;haptic('error')
         if(e.status||item.rid!==id)fail(e)
         if(item.rid===id)paint()
         refreshList()
       }
     }
   }finally{mailing.delete(heavy)}
 }
 // Связь моргнула — пробуем ещё: имя у письма прежнее, второй раз сервер его не запишет.
 async function deliver(item,live){
   for(const wait of [1500,4000,8000,0]){
     try{
       for(const f of item.files||[])if(!f.remote&&live()){
         f.file=await slim(f.file)
         await gauge(f.file)
         f.remote=await service.upload(item.rid,f.file,false,0,false)
       }
       if(!live())return
       const media=!item.files?{}:item.files.length>1?{files:item.files.map(f=>f.remote.id)}:
         {file:item.files[0].remote.id,attachment:item.files[0].remote}
       return await service.act({op:'send',room:item.rid,text:item.text,nonce:item.nonce,reply:item.reply,...media})
     }catch(e){
       if(e.status&&e.status<500||!wait||!live())throw e
       await new Promise(done=>setTimeout(done,wait))
     }
   }
 }
 // Письмо доехало: его место занимает настоящее сообщение — без второго появления и без мигания фото.
 function settle(state,confirmed,seq){
   let again=false
   for(const item of [...unsent.values()]){
     const r=state.rooms.find(r=>r.id===item.rid)
     if(item.actor!==state.me||!r||r.since?.[state.me]!==item.since){forgetLetter(item);continue}
     const ids=item.files?.map(f=>f.remote?.id)
     const same=m=>ids?ids.includes(m.file?.id):!m.file&&!m.folder&&m.text===item.text&&(m.reply||null)===(item.reply||null)
     const real=r.messages.filter(m=>m.id>item.after&&m.author===item.actor&&!m.deleted&&!claimed.has(m.id)&&same(m)).slice(0,ids?10:1)
     if(real.length<(ids?.length||1)&&!(item.state==='sent'&&seq>item.seen)){
       // Связь пропадала и вернулась — неотправленное уходит само.
       if(item.lost&&item.state==='error'&&root.classList.contains('offline')){item.state='waiting';again=true}
       continue
     }
     for(const m of real){claimed.add(m.id);confirmed.set(m.id,null)}
     if(real.length&&id===r.id){
       landed.set('m'+real[0].id,'mn'+item.key)
       for(const f of item.files||[]){
         if(f.look.local&&f.remote&&!blobUrls.has(f.remote.id)){blobUrls.set(f.remote.id,f.look.local);f.look.local=''}
         if(f.look.w&&f.remote)shotSizes.set(f.remote.id,[f.look.w,f.look.h])
       }
     }
     forgetLetter(item)
   }
   if(again)mailAll()
 }
 // ── записи ──
 // Голосовое и кружок, пока едут, стоят в ленте готовыми сообщениями: волна или последний кадр камеры, длина, время. По кнопке
 // бежит кольцо загрузки, крестик отменяет отправку. Приложение на айфоне показывает их раньше файла: палец отпустили —
 // сообщение уже в ленте, файл приходит следом.
 const spoken=r=>[...outbox.values()].filter(t=>t.look&&t.rid===r.id&&t.actor===me).map(t=>({
   id:'v'+t.key,letter:t,author:me,ts:t.ts,text:'',reply:t.reply,file:t.look}))
 const halt=(t,cls)=>btn('stopRecord:'+t.key,'Отменить отправку','<svg class="tmRing" viewBox="0 0 44 44" aria-hidden="true"><circle cx="22" cy="22" r="18.5" pathLength="1"/><path d="M15.8 15.8 28.2 28.2M28.2 15.8 15.8 28.2"/></svg>',cls)
 const ring=t=>t.state==='error'?'<span class="play" aria-hidden="true">'+voiceIcon(false)+'</span>':halt(t,'play')
 const roundRing=t=>'<span class="letters roundLetters" aria-hidden="true">'+voiceTextIcon+icon('ChevronUp',20)+'</span>'+(t.state==='error'?'':halt(t,'tmStop'))
 const voiceLook=(key,file,seconds,bars)=>({id:'v'+key,voice:true,name:'voice',mime:'audio/mp4',size:file?.size||0,duration:seconds,
   ...(bars?{waveform:bars.map(v=>Math.max(2,Math.round(16*v**.62)))}:{})})
 const roundLook=(key,file,seconds,shot)=>({id:'v'+key,round:true,name:'round',mime:'video/mp4',size:file?.size||0,duration:seconds,shot})
 // Волна у своего голосового остаётся той, с какой оно встало: сервер считает её по сведённому звуку, и столбики бы дёрнулись.
 const ownWaves=new Map()
 function voiceLanded(item,mid){
   landed.set('m'+mid,'mv'+item.key)
   if(item.look.waveform)ownWaves.set(item.remote.id,item.look.waveform)
 }
 function showOutbox(){updateOutbox();paint();refreshList()}
 function recordReady(item,file){
   if(outbox.get(item.key)!==item||destroyed)return
   if(!file){forgetRecording(item);showOutbox();haptic('error');return announce('Не удалось сохранить запись')}
   item.file=file;item.state='waiting'
   if(item.round){item.url=URL.createObjectURL(file);showFilm(item)}
   drainOutbox()
 }
 function uploaded(item,part){$('.feed [data-mid="v'+item.key+'"] .tmRing')?.style.setProperty('--p',part.toFixed(3))}
 // Файл готов — кадр на круге тает, под ним уже идёт ролик.
 function showFilm(item){
   const note=item.url&&$('.feed [data-mid="v'+item.key+'"] .roundNote'),film=note&&$('video',note)
   if(!film||film.src)return
   film.src=item.url
   const reveal=()=>{
     const still=$('.roundStill',note)
     if(!still)return
     const gone=motion(still,[{opacity:1},{opacity:0}],250,{fill:'both'}),drop=()=>still.remove()
     gone?gone.finished.then(drop,drop):drop()
   }
   film.addEventListener('playing',()=>film.requestVideoFrameCallback?film.requestVideoFrameCallback(reveal):reveal(),{once:true})
   if(!document.hidden&&!host.isCallActive?.())film.play().catch(()=>{})     // не дали играть самому — останется кадр
 }
 // Кружок доехал, а ролик на нём уже идёт: переставь его узел — и он встанет. Поэтому круг остаётся тем же, меняется всё вокруг.
 function keepRound(was,node){
   const note=$('.roundNote',was),next=$('.roundNote',node)
   if(!note||!next||note.dataset.note===next.dataset.note)return false
   const box=note.parentElement,fresh=next.parentElement,bub=box.parentElement,halt=$('.tmStop',box),flying=was.classList.contains('roundLanding')
   for(const {name,value} of [...next.attributes])note.setAttribute(name,value)
   for(const el of [...box.children])if(el!==note)el.remove()
   box.append(...[...fresh.children].filter(el=>el!==next))
   for(const el of [...bub.children])if(el!==box)el.remove()
   const parts=[...fresh.parentElement.children],at=parts.indexOf(fresh)
   box.before(...parts.slice(0,at));bub.append(...parts.slice(at+1))
   was.className=node.className;was.dataset.mid=node.dataset.mid
   was.classList.toggle('roundLanding',flying)
   if(halt&&!flying){
     box.append(halt);halt.inert=true
     const gone=motion(halt,[{scale:1,opacity:1},{scale:.5,opacity:0}],200,{fill:'both'}),drop=()=>halt.remove()
     gone?gone.finished.then(drop,drop):drop()
   }
   return true
 }
 // Палец отпустили — пузырь выезжает снизу вместе с лентой, а кнопка летит в него из круга записи: кривые и время — телеграма.
 const flyTime=300,flyX='cubic-bezier(.23,1,.32,1)',flyY='cubic-bezier(.19919,.01064,.27921,.91025)'
 function sendVoice(feed,line,from,offset){
   if($('.roundNote',line))return sendRound(feed,line,from)
   const pane=feed.parentElement,frame=pane.getBoundingClientRect(),key=$('.play',line),to=key?.getBoundingClientRect()
   if(!to?.width||!frame.width)return false
   const k=pane.offsetWidth/frame.width,look=getComputedStyle(key),copy=key.cloneNode(true),{rect}=from
   const rise=(Math.abs(offset)>1?offset:line.offsetHeight+8)
   const moves=[motion(line,[{translate:'0 '+rise+'px'},{translate:'0 0'}],flyTime,{easing:flyY,id:'send-y'})]
   if(rect){
     from.to=to
     copy.className='keyFlight';copy.inert=true
     Object.assign(copy.style,{left:(to.left-frame.left)*k+'px',top:(to.top-frame.top)*k+'px',width:to.width*k+'px',height:to.height*k+'px',
       color:look.color,backgroundColor:look.backgroundColor})
     pane.append(copy);line.classList.add('keyArriving')
     const dx=(rect.left+rect.width/2-to.left-to.width/2)*k,dy=(rect.top+rect.height/2-to.top-to.height/2)*k
     moves.push(motion(copy,[{translate:dx+'px 0'},{translate:'0 0'}],flyTime,{easing:flyX}),
       motion(copy,[{transform:'translateY('+dy+'px) scale('+rect.width/to.width+')'},{transform:'translateY(0px) scale(1)'}],flyTime,{easing:flyY}),
       motion(copy,[{opacity:0},{opacity:1}],60,{easing:'linear'}))
   }
   const job=landing={line,copy,name:rect?'keyArriving':'textArriving',moves:moves.filter(Boolean)},done=()=>{if(landing===job)stopLanding()}
   if(from.to)Object.assign(from,{paint:look.backgroundColor,ink:look.color})
   from.move=moves[0]
   moves[0].finished.then(done,()=>{})
   return true
 }
 // Над полем открылся или закрылся ответ, в поле прибавилась строка. Страница складывала бы поле сама и на каждом кадре заново
 // раскладывала всю переписку. В приложении раскладка меняется один раз, а от прежних мест всё везёт оно (adapter.js, riseOf).
 // Снять мерку до перемены; вызвать, когда она сделана.
 function foldField(curve,row){
   const write=$('.write'),feed=$('.feed'),mark=feed?.lastElementChild
   // Чат ещё открывается: складывать не на глазах.
   if(!mark)return follow=>{host.fitRoom?.();if(follow)bottom();return true}
   if(!host.rise||reduced()||document.hidden)return null
   const high=write.offsetHeight,at=mark.getBoundingClientRect().bottom,space=$('.refSpace')
   // Прежняя цитата гаснет там, где стояла, пока её не накроет край поля.
   const gone=row&&!row.hidden&&Object.assign(document.createElement('div'),{className:'refGone',inert:true})
   if(gone){
     const was=row.cloneNode(false),{offsetLeft:left,offsetTop:top,offsetWidth:width,offsetHeight:height}=space
     Object.assign(gone.style,{left:left+'px',width:width+'px',height:height+'px',bottom:high-top-height+'px'})
     was.append(...row.childNodes);gone.append(was)
   }
   return follow=>{
     const by=write.offsetHeight-high
     if(!by)return false
     host.fitRoom?.()
     if(follow)bottom()
     const parts=[[write,0]],ref=$('.refSpace>.ref:not([hidden])'),text=$('.entry')
     if(ref)parts.push(row?[ref,1]:[space,3])
     if(gone)parts.push([gone.firstChild,2])
     if(!row&&text.value)parts.push([text,6,by])
     if(!host.rise.go(feed,at-mark.getBoundingClientRect().bottom,curve,by,parts))return false
     if(gone){write.append(gone);setTimeout(()=>gone.remove(),400)}
     return true
   }
 }
 // Меню закрылось: сообщение ложится на своё место поверх ещё размытого фона, а в ленте до тех пор спрятано — иначе оно на миг
 // размывалось бы вместе со всеми. Длинное в меню обрезано: его остаток проступает из ленты.
 function layDown(ghost,menu,lift,key,ms){
   const from=lift.getBoundingClientRect(),to=key.getBoundingClientRect(),area=ghost.getBoundingClientRect()
   const isRound=lift.classList.contains('roundLift'),row=key.closest('.line'),seat=document.createElement('div')
   seat.className='context';seat.dataset.wallpaper=menu.dataset.wallpaper
   Object.assign(seat.style,{left:from.left-area.left+'px',top:from.top-area.top+'px',width:from.width+'px',height:from.height+'px',
     maxHeight:'none',overflow:'visible',animation:'none',transformOrigin:'0 0'})
   ghost.append(seat);seat.append(lift)
   const dx=lift.classList.contains('self')&&!isRound?to.right-from.right:to.left-from.left,dy=to.top-from.top
   motion(seat,[{transform:'none'},{transform:'translate('+dx+'px,'+dy+'px) scale('+(isRound?to.width/from.width:1)+')'}],ms,{easing:'ease-in-out',fill:'forwards'})
   if(lift.classList.contains('truncated')){
     row.classList.remove('menuSource')
     motion(key,[{transform:'translate('+-dx+'px,'+-dy+'px)'},{transform:'none'}],ms,{easing:'ease-in-out'})
   }
   return row
 }
 // Включённое голосовое перематывают, как в телеграме: дорожка идёт от своего места за пальцем, звук перескакивает, когда
 // палец отпустили. Остановленное так и стоит.
 const scrub={at:null,from:0,long:0,
   start(mid){
     if(track?.room!==id||track.id!==mid)return false
     const a=track.audio
     scrub.long=Number.isFinite(a.duration)&&a.duration>0?a.duration:msg(mid)?.file?.duration||1
     scrub.from=scrub.at=a.currentTime/scrub.long
     return true
   },
   move(by){scrub.at=Math.max(0,Math.min(1,scrub.from+by));updatePlay()},
   end(isMeant){
     if(isMeant&&track)track.audio.currentTime=Math.min(scrub.at*scrub.long,scrub.long-.05)
     scrub.at=null;updatePlay()
   }
 }
 // Сжимается только то сообщение, у которого откроется меню: условие то же, что в options пакета.
 const mayHold=mid=>{
   const m=msg(mid)
   return !!m&&!m.deleted&&!threadSearch.active()&&!modal&&!marked.size&&!busy&&!rec?.active()&&!sending&&!reduced()
 }
 // Смахнутое влево сообщение отпустили. Страница как раз раскрывает ответ и зовёт клавиатуру, и своё движение она начала бы,
 // когда ему пора кончаться.
 function letGo(row,mark){
   const x=parseFloat(row.style.getPropertyValue('--shift'))||0
   if(!host.rise||document.hidden||!host.rise.go($('.feed'),0,2,0,[...$$(':scope>:is(.bub,.miniav)',row).map(el=>[el,4,x]),[mark,5,x]]))return false
   row.style.removeProperty('--shift');row.classList.remove('tugging')
   mark.style.opacity=.001
   setTimeout(()=>mark.remove(),350)
   return true
 }
 // В приложении ленту поднимает оно (adapter.js, riseOf). Там же летят круг записи и кружок, а страница прячет под ними свои
 // кнопку и кружок, пока те не прилетят. У текста и у чужого сообщения приложение ведёт их собственный слой: откуда — в матрице.
 const aloft=new Set()          // строки в полёте: пока летят, узел остаётся тем же
 let stale=false                // за это время строка успела измениться
 function liftFeed(feed,rows,oldIds,local,way,origin){
   // Первому сообщению поднимать нечего: летит или проступает оно одно.
   const led=(way>1||!way&&!oldIds.size)&&way<feed.offsetHeight&&host.rise?.go(feed,way,local?0:1)
   if(!led)return false
   const {turn}=led
   const flown=local?[local]:rows.filter(row=>!oldIds.has(row.dataset.mid)),signed=[]
   // Плавный переход, который висит на пузыре, подменил бы подпись промежуточными числами.
   const sign=(el,x,y)=>{signed.push(el);el.style.transition='none';el.style.transform='matrix3d(1,0,0,0,0,1,0,0,.006,'+x/1e5+','+(1+turn/1e3)+',0,0,0,'+y/1e5+',1)'}
   let name=''
   if(!local)for(const row of flown)sign(row,0,0)
   else if(origin.voice){
     const round=$('.roundNote',local),nest=round||$('.play',local),look=nest&&getComputedStyle(nest)
     origin.rides=true
     if(origin.rect&&nest){
       name=round?'roundLanding':'keyArriving'
       Object.assign(origin,{to:nest.getBoundingClientRect(),paint:look.backgroundColor,ink:look.color})
     }
   }else{
     const bub=$('.bub',local),to=bub.getBoundingClientRect(),{source}=origin
     name='textArriving'
     sign(bub,Math.min(0,source.left-to.left-11),source.bottom-to.bottom+6-led.way)
     motion($('time',bub),[{opacity:0},{opacity:1}],150,{delay:150,fill:'backwards'})
   }
   if(name)local.classList.add(name)
   for(const row of flown)aloft.add(row)
   const land=()=>{
     for(const el of signed)el.style.transform=el.style.transition=''
     for(const row of flown)aloft.delete(row)
     if(name)local.classList.remove(name)
     if(name==='roundLanding')motion($('.roundTime',local),[{opacity:0},{opacity:1}],150)
     if(stale&&!aloft.size&&!destroyed){stale=false;oldFeed=null;paint()}
   }
   requestAnimationFrame(()=>setTimeout(land,flyTime))
   return true
 }
 // Кружок прилетает из большого круга записи: вверх-вниз быстрее, чем вбок. В приложении летит сам тот круг, а наш ждёт его на
 // месте; в браузере летит последний кадр камеры.
 function sendRound(feed,line,from){
   const pane=feed.parentElement,frame=pane.getBoundingClientRect(),to=$('.roundNote',line).getBoundingClientRect(),{rect,image}=from
   if(!rect?.width||!to.width||!frame.width)return false
   from.to=to
   line.classList.add('roundLanding')
   const moves=[motion(line,[{opacity:1},{opacity:1}],flyTime,{id:'send-y'})]
   if(image){
     const k=pane.offsetWidth/frame.width,dx=(rect.left+rect.width/2-to.left-to.width/2)*k,dy=(rect.top+rect.height/2-to.top-to.height/2)*k
     image.className='roundFlight';image.inert=true
     Object.assign(image.style,{left:(to.left-frame.left)*k+'px',top:(to.top-frame.top)*k+'px',width:to.width*k+'px',height:to.height*k+'px'})
     pane.append(image)
     moves.push(motion(image,[{translate:dx+'px 0'},{translate:'0 0'}],flyTime,{easing:flyY,fill:'both'}),
       motion(image,[{transform:'translateY('+dy+'px) scale('+rect.width/to.width+')'},{transform:'translateY(0px) scale(1)'}],flyTime,{easing:flyX,fill:'both'}))
   }
   for(const el of $$('time,.quote,.roundLetters',line))moves.push(motion(el,[{opacity:0},{opacity:1}],150,{delay:150,fill:'backwards'}))
   const job=landing={line,copy:image,name:'roundLanding',moves:moves.filter(Boolean)}
   const done=()=>{if(landing!==job)return;stopLanding();motion($('.roundTime',job.line),[{opacity:0},{opacity:1}],150)}
   from.move=moves[0]
   moves[0].finished.then(done,()=>{})
   return true
 }
 // ── скрепка в приложении на айфоне ──
 // Шторку показывает приложение, странице остаются скрепка, подпись и отправка. Выбранное встаёт в ленту сразу:
 // человек уже нажал «Отправить» там.
 let parcel=null
 const clipAt=()=>{const b=$('.plus')?.getBoundingClientRect();return b&&{x:b.left,y:b.top,w:b.width,h:b.height}}
 // Стекло скрепки просвечивает, а шторка растёт из неё сплошной: приложению нужен цвет вида rgb().
 const solid=hex=>'rgb('+hex.trim().slice(1).match(/../g).map(x=>parseInt(x,16)).join(', ')+')'
 function openTray(){
   const field=$('.upload'),input=$('.entry')
   if(!host.tray||!field)return false
   if(modal||editing||rec?.active())return true
   parcel={rid:id,was:input.value,text:input.value}
   host.tray.on=trayed
   // Своей скрепки страница больше не показывает: из неё уже растёт шторка. Стояла клавиатура — низ чата сейчас
   // поедет, и скрепка едет с ним, пока приложение не скажет, что шторка поднялась.
   const plus=$('.plus'),look=getComputedStyle(plus)
   host.tray.open(clipAt(),input.value,solid(look.getPropertyValue('--pane-solid')),look.color)
   if(!input.matches(':focus'))plus.style.visibility='hidden'
   input.blur()
   field.multiple=true;field.accept='';field.click()
   return true
 }
 function trayed(d){
   const plus=$('.plus')
   // Шторка вырастает из скрепки: под ней второй быть не должно.
   if(plus&&'on' in d)plus.style.visibility=d.on?'hidden':''
   if(d.ask&&plus)host.tray.place(clipAt())
   if(!parcel||!('text' in d))return
   if(d.sent){parcel.text=d.text;return}
   const {rid,was}=parcel,input=$('.entry')
   parcel=null
   if(id===rid&&input&&d.text!==was){input.value=d.text;fit();remember()}
 }
 function leaveTray(){if(parcel){parcel=null;host.tray.close()}}
 async function sendPicked(files){
   const {rid,text}=parcel,actor=me
   parcel=null
   const left={dots:25e6}
   await Promise.race([Promise.all(files.map(f=>ripen(f,left))),new Promise(done=>setTimeout(done,250))])
   const input=$('.entry')
   if(destroyed||!input||id!==rid||me!==actor)return
   const fits=f=>f.size&&f.size<=10*1024*1024,good=files.filter(fits),photos=good.filter(f=>f.type.startsWith('image/'))
   if(good.length<files.length)announce('Файл больше 10 МБ не отправлен')
   if(!good.length){input.value=text;fit();remember();return}
   // Фото — альбомом, ролик и файл — каждый своим сообщением: так их хранит сервер. Подпись — у первого.
   const parts=good.filter(f=>!photos.includes(f)).map(f=>[f])
   if(photos.length)parts.unshift(photos.slice(0,10))
   let words=text.trim()
   for(const part of parts){
     for(const f of part)f.ready=true
     fileDraft=part.length>1?{photos:part.map(file=>({file})),file:part[0]}:{file:part[0],voice:false,duration:0,round:false}
     post(input,words);words=''
   }
 }
 // Фото с айфона — по пять мегабайт и больше: до 2560 точек, как в телеграме. Не вышло — уходит как есть.
 const slims=f=>/^image\/(jpeg|png|webp|heic|heif)$/.test(f.type)
 const maxSize=f=>slims(f)?60:10
 async function slim(file){
   // Из шторки приложения фото приходит уже готовым, а «HD» — и крупнее обычного.
   if(file.ready||!slims(file)||file.size<700*1024&&!/hei[cf]$/.test(file.type))return file
   const pic=new Image(),url=URL.createObjectURL(file)
   try{
     pic.src=url;await pic.decode()
     const w=pic.naturalWidth,h=pic.naturalHeight,k=Math.min(1,2560/Math.max(w,h))
     // Уже в размер (приложение на айфоне уменьшает само) — второй раз не пережимаем: и ждать дольше, и вид хуже.
     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file
     const sheet=document.createElement('canvas'),ink=sheet.getContext('2d')
     sheet.width=Math.round(w*k);sheet.height=Math.round(h*k)
     ink.fillStyle='#fff';ink.fillRect(0,0,sheet.width,sheet.height)
     ink.drawImage(pic,0,0,sheet.width,sheet.height)
     const out=await new Promise(done=>sheet.toBlob(done,'image/jpeg',.86))
     sheet.width=sheet.height=0
     if(out&&out.size<file.size)file=new File([out],file.name.replace(/\.\w+$/,'')+'.jpg',{type:'image/jpeg'})
   }catch{}
   finally{URL.revokeObjectURL(url)}
   if(file.size>10*1024*1024)throw Object.assign(Error('Фото слишком тяжёлое'),{status:413})
   return file
 }
 // ── снимок в пузыре ──
 // Снимок виден целиком, не больше 300×380 точек, как в телеграме. Размер его присылает сервер: место готово до снимка, и лента
 // не прыгает. У прежних фото размера нет — страница узнаёт его сама, когда загрузит, и помнит, пока раздел живёт.
 const shotSizes=new Map()
 function shotFrame(f){
   const [w,h]=f.w&&f.h?[f.w,f.h]:shotSizes.get(f.id)||(type(f)==='video'?[1280,720]:[1200,1600])
   const k=Math.min(300/w,380/h,Math.max(.5,170/w))
   return 'style="--w:'+Math.max(1,Math.round(w*k))+';--h:'+Math.max(74,Math.round(h*k))+'"'
 }
 const pictureSize=url=>new Promise((done,fail)=>{
   const pic=new Image()
   pic.onload=()=>pic.naturalWidth?done([pic.naturalWidth,pic.naturalHeight]):fail();pic.onerror=fail;pic.src=url
 })
 const filmSize=url=>new Promise((done,fail)=>{
   const film=document.createElement('video')
   film.muted=film.playsInline=true;film.preload='metadata'
   film.onloadedmetadata=()=>film.videoWidth?done([film.videoWidth,film.videoHeight]):fail();film.onerror=fail;film.src=url
 })
 // Размер выбранного файла: с ним он встаёт в ленту и уходит на сервер. Не вышло — уйдёт и без размера.
 async function gauge(file){
   const film=file.type.startsWith('video/')
   if(file.w||!film&&!file.type.startsWith('image/'))return
   const url=URL.createObjectURL(file)
   try{[file.w,file.h]=await Promise.race([(film?filmSize:pictureSize)(url),new Promise((_,fail)=>setTimeout(fail,2000))])}catch{}
   URL.revokeObjectURL(url)
 }
 // Снимок из шторки раскрываем до того, как он встанет в ленту: иначе первый кадр пузыря пустой. Раскрытый занимает в памяти
 // по четыре байта на точку, поэтому на всю посылку — не больше ста мегабайт; остальные браузер раскроет сам, чуть позже.
 async function ripen(file,left){
   if(!file.type.startsWith('image/'))return gauge(file)
   const pic=new Image(),url=URL.createObjectURL(file)
   try{
     await new Promise((done,fail)=>{pic.onload=done;pic.onerror=fail;pic.src=url})
     file.w=pic.naturalWidth;file.h=pic.naturalHeight
     const dots=file.w*file.h
     if(dots<=left.dots){left.dots-=dots;await pic.decode()}
     if(!file.gone)return file.pic=pic
   }catch{}
   URL.revokeObjectURL(url)
 }
 // Первое фото альбома стоймя или вширь — плитка другая. Размер известен — ставим её сразу, а не когда фото загрузится.
 function leadShape(photos){
   const f=photos[0].file,[w,h]=f.w&&f.h?[f.w,f.h]:shotSizes.get(f.id)||[1,1]
   return photos.length>4?'':w/h<.84?' portraitLead':w/h>1.72?' wideLead':''
 }
 let reframing=0
 async function learnShot(f,url){
   if(!f||f.w||shotSizes.has(f.id))return
   const before=shotFrame(f),size=await pictureSize(url).catch(()=>null)
   if(!size||shotSizes.has(f.id))return
   shotSizes.set(f.id,size)
   for(const old of shotSizes.keys()){if(shotSizes.size<=500)break;shotSizes.delete(old)}
   if(shotFrame(f)===before||reframing)return
   reframing=setTimeout(()=>{reframing=0;if(!destroyed&&room())paint()},0)
 }
 // Пузырь бывает шире снимка — из-за подписи или ответа. По бокам тогда сам снимок, размытый: рисуем его крошечным и растягиваем.
 const sidesOf=media=>$('canvas:not(.still)',media)
 function shotSides(img,still){
   const media=img.parentElement,bub=media?.parentElement
   if(!bub?.matches('.snap')||sidesOf(media))return
   if(!$$(':scope>:is(.author,.forwarded,.quote,.words,.messageMeta)',bub).length&&+media.style.getPropertyValue('--w')>=170)return
   const draw=(pic,w,h)=>{
     if(!w||img.parentElement!==media||sidesOf(media))return
     const blur=document.createElement('canvas'),ink=blur.getContext('2d')
     blur.width=16;blur.height=Math.max(1,Math.min(48,Math.round(16*h/w)))
     ink.imageSmoothingQuality='high';ink.drawImage(pic,0,0,blur.width,blur.height)
     media.prepend(blur)
   }
   if(still)return draw(still,still.width,still.height)
   whenShown(img,()=>draw(img,img.naturalWidth,img.naturalHeight))
 }
 const whenShown=(img,then)=>{if(img.complete&&img.naturalWidth)then();else img.addEventListener('load',then,{once:true})}
 // ── готовый кадр ──
 // Открыли чат — фото и кружки стоят в нём с первого же кадра. Файлы уже в памяти, но раскрывает их браузер не сразу, и круги
 // приезжали пустыми. У последних показанных остаётся готовый кадр: он лежит под фото, а у кружка — поверх ролика, пока тот
 // не пошёл.
 const stills=new Map(),shelf=[]
 let shelving=0
 function keepStill(key,pic,w,h){
   if(!w||!h||stills.has(key))return
   const still=document.createElement('canvas'),k=Math.min(1,640/Math.max(w,h))
   still.className='still';still.width=Math.round(w*k);still.height=Math.round(h*k)
   still.getContext('2d').drawImage(pic,0,0,still.width,still.height)
   stills.set(key,still)
   for(const [old,drop] of stills){if(stills.size<=24)break;drop.remove();drop.width=drop.height=0;stills.delete(old)}
 }
 function lend(f){
   const still=stills.get(f?.id)
   if(still){stills.delete(f.id);stills.set(f.id,still)}
   return still
 }
 // Фото срисовываем, когда чат уже стоит, и по одному: рисование не должно задерживать кадр.
 function shelve(img,f){
   if(!f||f.local||stills.has(f.id))return
   whenShown(img,()=>{shelf.push([f.id,img]);shelving||=setTimeout(shelveNext,500)})
 }
 function shelveNext(){
   const next=shelf.shift()
   if(next&&!destroyed&&next[1].isConnected)keepStill(next[0],next[1],next[1].naturalWidth,next[1].naturalHeight)
   shelving=shelf.length?setTimeout(shelveNext,60):0
 }
 function lendShot(img,f){
   if(img.getAttribute('src'))return
   const still=lend(f)
   if(!still)return
   img.before(still);shotSides(img,still)
 }
 function lendRound(note,film){
   const still=!film.src&&lend(msg(note.dataset.note)?.file)
   if(!still)return
   film.after(still)
   const off=()=>{if(still.parentElement===note)still.remove()}
   film.addEventListener('playing',()=>film.requestVideoFrameCallback?film.requestVideoFrameCallback(off):off(),{once:true})
 }
 // Ролик начинается сначала — и готовый кадр у него первый.
 function shelveRound(f,film){
   if(stills.has(f.id)||!film.requestVideoFrameCallback)return
   const look=(_,{mediaTime})=>{
     if(!film.isConnected||stills.has(f.id))return
     if(mediaTime<.15)keepStill(f.id,film,film.videoWidth,film.videoHeight)
     else film.requestVideoFrameCallback(look)
   }
   film.requestVideoFrameCallback(look)
 }
 // Лента по строкам. Пакет на каждую перемену собирал её заново: фото мигали, движение обрывалось.
 // Строка, которая не изменилась, остаётся тем же узлом; изменилась — новая продолжает с того же места.
 function lay(feed,rows,fresh,arrival){
   const before=new Map()
   host.rise?.meet(feed)
   if(fresh||arrival)stopLanding()
   if(!fresh)for(const n of feed.children)if(n._key)before.set(n._key,n)
   const draft=document.createElement('div')
   const nodes=rows.map(([key,html])=>{
     const old=before.has(key)?key:landed.get(key),was=before.get(old)
     before.delete(old)
     if(was?._html===html)return was
     if(aloft.has(was)){stale=true;return was}
     draft.innerHTML=html
     const node=draft.firstElementChild
     node._key=key;node._html=html
     if(was&&old!==key&&keepRound(was,node)){was._key=key;was._html=html;return was}
     if(was){was.before(node);carry(was,node);was.remove()}
     return node
   })
   const stay=new Set(nodes)
   for(const n of [...feed.childNodes])if(!stay.has(n)&&(fresh||n._key||!n.classList?.contains('queuedRecord')))n.remove()
   let at=feed.firstChild
   for(const n of nodes){
     if(n===at)at=at.nextSibling
     else feed.insertBefore(n,at)
     if(arrival)for(const a of n.getAnimations?.()||[])if(a.id==='history-rise'||a.id==='message-arrive')a.cancel()
   }
 }
 // Галочка сменилась на полпути: движение и уже показанные фото переходят в новую строку.
 function carry(was,node){
   const old=$$('img[data-img]',was),now=$$('img[data-img]',node),moved=landed.get(node._key)===was._key
   now.forEach((img,i)=>{
     const seen=moved?old.length===now.length&&old[i]:old.find(o=>o.dataset.img===img.dataset.img)
     if(!seen||!seen.getAttribute('src'))return
     seen.dataset.img=img.dataset.img;img.replaceWith(seen)
   })
   const wall=$('.mosaic',was),next=$('.mosaic',node)
   if(wall&&next&&old.length===now.length)next.className=wall.className
   for(const [from,to] of [[was,node],[$('.bub',was),$('.bub',node)],[$('time',was),$('time',node)]]){
     if(!from||!to)continue
     for(const move of from.getAnimations?.()||[]){
       const at=landing?landing.moves.indexOf(move):-1
       if(at<0&&move.id!=='history-rise'&&move.id!=='message-arrive')continue
       const go=to.animate(move.effect.getKeyframes(),{...move.effect.getTiming(),id:move.id})
       go.currentTime=move.currentTime
       if(at<0)continue
       landing.moves[at]=go
       if(move.id!=='send-y')continue
       const job=landing,done=()=>{if(landing===job)stopLanding()}
       go.finished.then(done,()=>{})
     }
   }
   if(landing?.line===was){landing.line=node;node.classList.add(landing.name||'textArriving')}
   // Доехало: крестик в кольце сменяется треугольником.
   const mark=$('.tmRing',was),play=$('.play>svg',node)
   if(mark&&play&&!$('.tmRing',node)){
     const old=mark.cloneNode(true)
     play.after(old)
     motion(play,[{scale:.3,opacity:0},{scale:1,opacity:1}],200)
     const gone=motion(old,[{scale:1,opacity:1},{scale:.3,opacity:0}],200,{fill:'both'})
     gone?gone.finished.then(()=>old.remove(),()=>old.remove()):old.remove()
   }
 }
