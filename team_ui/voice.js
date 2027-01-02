 // ── голосовое ──
 // Размеры, сроки и ход — телеграма на айфоне, сняты с записи экрана; рисунки и код свои.
 const waveCache=new Map()
 // Сколько замеров пришло, столько и есть: с сервера сто, у сообщений постарше сорок.
 function waveform(file){
   const bars=ownWaves.get(file.id)||file.waveform
   if(Array.isArray(bars)&&bars.length>0&&bars.length<=200&&bars.every(Number.isFinite))return bars.map(h=>Math.max(2,Math.min(16,h)))
   return waveCache.get(file.id)
 }
 // Столбики по две точки через две: их столько, сколько влезло. Замеров больше — в столбик идёт самый громкий, меньше — середина
 // между соседними.
 function spread(bars,n){
   const all=bars.length
   if(all>=n){
     const out=Array(n).fill(2)
     bars.forEach((h,i)=>{const at=Math.floor(i*n/all);out[at]=Math.max(out[at],h)})
     return out
   }
   return Array.from({length:n},(_,j)=>{
     const x=Math.max(0,Math.min(all-1,(j+.5)*all/n-.5)),i=Math.floor(x),next=Math.min(all-1,i+1)
     return bars[i]+(bars[next]-bars[i])*(x-i)
   })
 }
 const railHtml=(m,html='')=>'<div class="rail"'+(m.letter?'':' data-action="play:'+m.id+'"')+'><div class="peaks" data-wave="'+m.id+'" aria-hidden="true"></div>'+html+'</div>'
 // Две волны одна на другой: бледная целиком и светлая, открытая до того места, где играет.
 function drawWave(box){
   const n=Math.floor((box.clientWidth+2)/4),bars=n>0&&(box._bars||=waveform(sight(box.dataset.wave)?.file||{}))||null
   if(n<1||box._drawn===n&&box._shown===bars)return
   const path=(bars?spread(bars,n):Array(n).fill(2)).map((h,i)=>'M'+(1+4*i)+' 15v-'+Math.max(.01,h-2).toFixed(2)).join('')
   if(!box.firstChild)box.innerHTML='<svg><path/></svg><svg class="waveOn"><path/></svg>'
   for(const svg of box.children){
     svg.setAttribute('viewBox','0 0 '+(4*n-2)+' 16');svg.style.width=4*n-2+'px'
     svg.firstChild.setAttribute('d',path)
   }
   box._drawn=n;box._shown=bars
 }
 // Место под волну известно только на раскладке. Наблюдатель зовёт после неё и до кадра: пустой волну не увидишь.
 const waveSizer=window.ResizeObserver?new ResizeObserver(list=>{for(const {target} of list)drawWave(target)}):null
 function drawWaves(box){
   for(const el of $$('.peaks',box))if(!el._seen){el._seen=true;waveSizer?waveSizer.observe(el):drawWave(el)}
 }
 // Запись пришла без рисунка громкости — считаем его сами, по звуку, один раз. У кружков его не бывает никогда.
 async function decodeWave(file,blob,scene){
   if(!window.OfflineAudioContext||!blob.arrayBuffer||waveCache.has(file.id))return
   const ctx=new OfflineAudioContext(1,1,16000)
   const buf=await ctx.decodeAudioData(await blob.arrayBuffer())
   if(scene!==sceneGeneration||destroyed)return
   const data=buf.getChannelData(0),part=data.length/100
   const levels=Array.from({length:100},(_,i)=>{
     let peak=0
     for(let j=Math.floor(i*part);j<Math.floor((i+1)*part);j+=4)peak=Math.max(peak,Math.abs(data[j]))
     return peak
   })
   const max=Math.max(.03,...levels)
   waveCache.set(file.id,levels.map(l=>Math.max(2,16*(l/max)**.62)))
   for(const box of $$('.peaks'))if(sight(box.dataset.wave)?.file?.id===file.id){box._bars=null;drawWave(box)}
 }
 const waveObserver=window.IntersectionObserver&&!navigator.connection?.saveData?new IntersectionObserver(entries=>{
   for(const {isIntersecting,target} of entries){
     if(!isIntersecting||!target.isConnected)continue
     waveObserver.unobserve(target)
     const f=msg(target.dataset.seek)?.file
     if(f?.voice&&!waveform(f)&&f.size<=1024*1024&&f.duration<=90)getUrl(f).catch(()=>{})
   }
 }):null
 // Светлую волну открывает браузер, ровно и без страницы; мы только сверяем её часы с часами звука.
 function runWave(box,at,long,pace,isOn){
   const on=box&&$('.waveOn',box)
   if(!on)return
   let run=box._run
   if(run?.on!==on||run.long!==long){
     run?.move.cancel()
     run=box._run={on,long,move:on.animate([{clipPath:'inset(0px 100% 0px 0px)'},{clipPath:'inset(0px 0% 0px 0px)'}],{duration:long*1000,fill:'both'})}
     run.move.pause();run.move.currentTime=at*1000
   }
   const {move}=run,now=at*1000
   if(!isOn||!at){if(move.playState!=='paused')move.pause();move.currentTime=now;return}
   if(move.playbackRate!==pace)move.playbackRate=pace
   if(move.playState!=='running'||Math.abs(move.currentTime-now)>60){move.currentTime=now;move.play()}
 }
 function dropWave(box){if(box?._run){box._run.move.cancel();box._run=null}}

 // ── знак на кнопке ──
 // Две половинки. У «играть» они сложены в треугольник, у «паузы» это два бруска; одно перетекает в другое, пока знак поворачивается
 // на четверть. Углы половинки: у основания, два у носа и на оси — и сколько от каждого срезано.
 const KEY=(()=>{
   const go=[[-6.6,-9.3,1.9,1.9],[9.75,-.62,1.5,.62],[9.75,0,0,0],[-6.6,0,0,0]],rest=[[-8.8,-6.6,1.2,1.2],[8.8,-6.6,1.2,1.2],[8.8,-1.2,1.2,1.2],[-8.8,-1.2,1.2,1.2]]
   const side=(p,flip,size)=>{
     // Щель между половинками открывается последней: пока знак больше похож на треугольник, он цельный.
     const at=go.map((a,i)=>a.map((v,j)=>(v+(rest[i][j]-v)*(i>1&&j===1?Math.max(0,(p-.3)/.7):p))*size))
     // Обе половинки обходим в одну сторону: общий край идёт навстречу сам себе, и сложенные они не оставляют между собой черты.
     if(flip<0){at.reverse();for(const a of at)[a[2],a[3]]=[a[3],a[2]]}
     const dot=(x,y)=>(22+x).toFixed(2)+' '+(22+y*flip).toFixed(2)
     return at.map(([x,y,before,after],i)=>{
       const [x0,y0]=at[(i+3)%4],[x1,y1]=at[(i+1)%4],a=Math.hypot(x0-x,y0-y)||1,b=Math.hypot(x1-x,y1-y)||1
       return (i?'L':'M')+dot(x+(x0-x)*before/a,y+(y0-y)*before/a)+'Q'+dot(x,y)+' '+dot(x+(x1-x)*after/b,y+(y1-y)*after/b)
     }).join('')+'Z'
   }
   // Знак либо вырезан в кружке — тогда сквозь него виден сам пузырь, — либо белый поверх снимка.
   const shape=(p,isHole,size=1)=>'path('+(isHole?'evenodd,"M-1 -1L45 -1L45 45L-1 45Z':'"')+side(p,1,size)+side(p,-1,size)+'")'
   // Время в миллисекундах, поворот, насколько это уже пауза.
   const way=list=>isHole=>({ms:list.at(-1)[0],frames:list.map(([ms,turn,p])=>({offset:ms/list.at(-1)[0],rotate:turn+'deg',clipPath:shape(p,isHole)}))})
   return {
     shape,
     stop:way([[0,0,0],[17,-3,0],[42,-5,0],[67,-3,0],[83,-1,.02],[100,2,.1],[117,6,.28],[133,17,.5],[150,34,.67],[167,50,.8],[183,60,.9],[200,74,.97],[217,85,1],[233,90,1],[283,90,1]]),
     start:way([[0,90,1],[17,90,.74],[33,87,.46],[50,80,.24],[67,67,.1],[83,53,.03],[100,38,0],[117,22,0],[133,9,0],[150,0,0],[183,-3.5,0],[217,-4,0],[250,-1,0],[267,0,0]])
   }
 })()
 for(const [name,p,isHole] of [['--key-go',0,true],['--key-rest',1,true],['--mark-go',0,false],['--mark-rest',1,false]])root.style.setProperty(name,KEY.shape(p,isHole))
 const voiceIcon='<i class="glyph"></i>'
 // На глазах знак поворачивается, а на строке, которую только что поставили заново, стоит сразу.
 function turnKey(key,isOn,isCalm){
   const face=key&&$('.glyph',key),now=isOn?'pause':'play'
   if(!face||(key.dataset.key||'play')===now)return
   key.dataset.key=now
   for(const a of face.getAnimations())if(a.id==='key')a.cancel()
   if(isCalm||document.hidden)return
   const {ms,frames}=(isOn?KEY.stop:KEY.start)(!face.matches('.roundGo'))
   motion(face,frames,ms,{easing:'linear',id:'key'})
 }

 // ── расшифровка ──
 // Знак — в paper.js. Пока текст распознаётся, вокруг него бежит огонёк.
 function transcriptButton(m,extra=''){
   return btn('transcript:'+m.id,'Расшифровать',voiceTextIcon,'letters'+extra,'aria-expanded="false"')
 }
 // Последняя строка текста делит место со временем: за словами стоит пустышка его ширины.
 function transcriptRegion(m){
   const f=m.file
   if(!f?.voice&&!f?.round||m.letter)return ''
   const text=messageTranscript(f)
   if(!text&&f.asr==='queued')return ''
   const words=text?'<span class="transcript" dir="auto">'+messageText(text,esc,externalSharing)+'</span>':
     '<span class="transcript asrStatus" role="status">'+esc(f.asr==='failed'?'Не удалось распознать речь.':service.asrHint||'Распознавание речи отключено на сервере.')+'</span>'
   return '<div class="speech" aria-hidden="true" inert><div>'+words+'<i class="stampRoom"></i></div></div>'
 }
 function setTranscript(key,open,animate=false){
   const row=key.closest('.line'),bub=key.closest('.bub'),region=$('.speech:not(.isLeaving)',bub)
   // Ещё распознаётся: текст раскроется сам, когда придёт.
   key.classList.toggle('isBusy',open&&!region)
   if(!region||region.getAttribute('aria-hidden')===String(!open))return
   const change=()=>{
     key.classList.toggle('on',open)
     key.setAttribute('aria-expanded',String(open))
     key.setAttribute('aria-label',open?'Свернуть текст':'Расшифровать')
     region.inert=!open;region.setAttribute('aria-hidden',String(!open))
     bub.classList.toggle('isTold',open)
     if(bub.matches('.orb,.told')){bub.classList.toggle('told',open);bub.classList.toggle('orb',!open)}
     stampRoom(bub)
   }
   if(!animate)change()
   else if(bub.matches('.orb,.told'))tellRound(row,open,change)
   else reshape(row,change)
   if(animate&&threadSearch.active())threadSearch.update()
 }
 // Сколько места оставить времени на последней строке. Под реакциями у него свой ряд.
 function stampRoom(bub){
   const time=$(':scope>time',bub),region=$('.speech[aria-hidden="false"]:not(.isLeaving)',bub)
   region?.style.setProperty('--stamp',time?Math.ceil(time.offsetWidth)+3+'px':'0px')
   region?.style.setProperty('--sink',time?'-11.5px':'0px')
 }

 // ── сообщение меняет размер ──
 // Раскладка меняется один раз, а от прежних мест к новым строки ведут сдвиги. Стоит верхний край сообщения, и едет то, что ниже;
 // в самом конце чата стоит нижний, и сообщение подрастает вверх. Сообщение целиком выше видимого — на экране не сдвинется ничего.
 // centre — что поставить посреди видимой части. Мерки снимаем все до первого сдвига.
 function resettle(row,change,{keep='top',centre,ms=400,measure}={}){
   const feed=row.closest('.feed')
   if(!feed){change();return null}
   const isStill=reduced()||document.hidden,isEnd=feed.scrollHeight-feed.clientHeight-feed.scrollTop<1.5,area=feed.getBoundingClientRect(),near=[]
   if(!isStill)for(const el of feed.children){const box=el.getBoundingClientRect();if(box.bottom>area.top-600&&box.top<area.bottom+600)near.push([el,box])}
   for(const stop of moodStage.splice(0))stop()
   const old=row.getBoundingClientRect(),part=openPart(feed)
   change()
   const now=row.getBoundingClientRect(),hold=isEnd||keep==='bottom'||old.bottom<=part.top?now.bottom-old.bottom:now.top-old.top
   if(isEnd)feed.scrollTop=feed.scrollHeight                      // прокрутка целыми точками: сложением от края бы отходили
   else if(Math.abs(hold)>.3)feed.scrollTop+=hold
   if(centre){
     const box=centre.getBoundingClientRect()
     feed.scrollTop+=box.height>part.height?box.bottom-part.bottom:(box.top+box.bottom-part.top-part.bottom)/2
   }
   if(isStill)return null
   const places=near.filter(([el])=>el.isConnected).map(([el,box])=>[el,box.bottom-el.getBoundingClientRect().bottom]),seen=measure?.()
   for(const [el,by] of places)if(Math.abs(by)>.5)moodStage.push(stopper(motion(el,[{translate:still(0,by)},{translate:'0px 0px'}],ms,{easing:CALM,id:'mood'})))
   return {by:places.find(([el])=>el===row)?.[1]||0,seen}
 }
 // Часть внутри строки: была здесь, стала там — едет сама, сверх того, что везёт строку.
 const glideTo=(el,x,y,ms=400,extra,then)=>{if(el&&Math.abs(x)+Math.abs(y)>.3)moodStage.push(stopper(motion(el,[{translate:still(x,y)},{translate:'0px 0px'}],ms,{easing:CALM,...extra}),then));else then?.()}
 function reshape(row,change){
   const inside=()=>{
     const text=$('.speech[aria-hidden="false"]:not(.isLeaving)',row),letters=$('.letters',row),rail=$('.rail',row)
     return {parts:partsOf(row),text,letters,rail,place:text?.getBoundingClientRect(),key:letters?.getBoundingClientRect(),wide:rail?.offsetWidth}
   }
   const was=inside(),ghost=$('.peaks',row)?.cloneNode(true),moved=resettle(row,change,{measure:inside})
   if(!moved)return
   const {by,seen:now}=moved,a=was.parts.box,b=now.parts.box,x=a.left-b.left,y=a.top-b.top-by
   restage(row,was.parts,now.parts,by,false)
   if(was.key&&now.key)glideTo(now.letters,was.key.left-now.key.left-x,was.key.top-now.key.top-by-y)
   // Ширина сменилась — у волны другое число столбиков: прежние гаснут, новые проступают.
   if(ghost&&Math.abs(now.wide-was.wide)>1){
     ghost.style.width=was.wide+'px';now.rail.append(ghost)
     moodStage.push(stopper(motion(ghost,[{opacity:1},{opacity:0}],150,{easing:'linear',fill:'both'}),()=>ghost.remove()))
     motion($('.peaks',row),CLEAR,150,{easing:'linear'})
   }
   // Текст стоит на своём месте, а окно, в котором он виден, едет вниз вместе с краем пузыря. Сворачивают — наоборот, и он гаснет.
   if(now.text&&!was.text){
     const down=Math.max(0,b.height-a.height),{text}=now
     text.classList.add('rolling')
     glideTo(text,0,-down,400,{},()=>text.classList.remove('rolling'))
     glideTo(text.firstElementChild,0,down)
     motion(text.firstElementChild,CLEAR,200,{easing:'ease-in-out'})
   }else if(was.text&&!now.text){
     const copy=was.text.cloneNode(true),up=Math.max(0,a.height-b.height)
     copy.className='speech rolling isLeaving';copy.setAttribute('aria-hidden','false');copy.inert=true
     Object.assign(copy.style,{left:was.place.left-a.left+'px',top:was.place.top-a.top+'px',width:was.place.width+'px'})
     was.text.after(copy)
     moodStage.push(stopper(motion(copy,[{translate:'0px 0px'},{translate:still(0,-up)}],400,{easing:CALM,fill:'both'}),()=>copy.remove()))
     motion(copy.firstElementChild,[{translate:'0px 0px'},{translate:still(0,up)}],400,{easing:CALM,fill:'both'})
     motion(copy.firstElementChild,[{opacity:1},{opacity:0}],200,{easing:'ease-in-out',fill:'both'})
   }
 }

 function voiceHtml(m){
   return '<div class="audioRow">'+(m.letter?.look?ring(m.letter):btn('play:'+m.id,'Воспроизвести',voiceIcon,'play'))+
     railHtml(m,'<input aria-label="Перемотка" type="range" min="0" max="1000" value="0" '+(m.letter?'disabled':'data-seek="'+m.id+'"')+'>')+
     '<small>'+duration(Math.round(m.file.duration||0))+'</small>'+
     (m.letter?'<span class="letters" aria-hidden="true">'+voiceTextIcon+'</span>':transcriptButton(m))+'</div>'
 }
 // Чем дольше запись, тем шире пузырь: от двух секунд до тридцати.
 const voiceWidth=f=>f?.voice||f?.round?' style="--k:'+((Math.max(2,Math.min(30,f.duration||0))-2)/28).toFixed(3)+'"':''

 // ── точка «не прослушано» ──
 // Чужое я ещё не включал; своё никто ещё не включил. Прочитать для этого мало. Включил — гаснет сразу, сервер узнаёт следом.
 const heard=new Set()
 const isUnheard=m=>!!(m.file?.voice||m.file?.round)&&(m.letter?!!m.letter.look:!!m.unheard&&!heard.has(m.id+' '+id))
 async function hear(rid,mid){
   const r=db.rooms.find(r=>r.id===rid),m=r&&messages(r).find(m=>m.id===mid),key=mid+' '+rid,actor=me
   if(!m?.unheard||m.author===me||heard.has(key))return
   heard.add(key)
   if(rid===id)paint()
   for(const wait of [2000,8000,30000,0]){
     try{await service.act({op:'heard',room:rid,id:mid});return}
     catch(error){if(error.status||!wait)return}                  // отказ повторять незачем; нет связи — скажем ещё раз
     await new Promise(done=>setTimeout(done,wait))
     if(destroyed||me!==actor)return
   }
 }

 // ── что играет ──
 // Плеер рассказал о перемене. Голосовое и кружок с раскрытым текстом ведут свою волну, кружок сам по себе — кольцо.
 function followTrack(item){
   const isMine=item&&(item.file.voice||item.file.round&&item.room===id&&$('.feed [data-mid="'+item.id+'"]>.told'))
   track=isMine?{room:item.room,id:item.id,audio:item.media,isOn:(!item.media.paused||!!item.starts)&&!item.media.ended}:null
   updatePlay();syncRound()
 }
 // Страницу свернули, экран погас: голосовое и музыка звучат дальше, кружок и видео ждут на своём месте.
 function restTrack(){
   const media=playback?.current()?.media
   if(media?.matches('video'))media.pause()
 }
 // Дослушали — следующее голосовое или кружок этого чата идёт само.
 function playNext({room:rid,id:mid,file}){
   const r=db.rooms.find(r=>r.id===rid),m=r&&(file.voice||file.round)&&messages(r).find(m=>m.id>mid&&!m.deleted&&(m.file?.voice||m.file?.round))
   if(!m)return false
   m.file.round?playRound(rid,m,true):playback.audio(rid,m)
   return true
 }
 // Строка, которая играет: знак на кнопке, сколько осталось и волна. Остановили — стоит на своём месте; выключили — как была.
 let playRow=null,playMark='',playTick=0
 const lengthOf=mid=>msg(mid)?.file?.duration||0
 function updatePlay(){
   clearTimeout(playTick)
   const row=track?.room===id?$('.feed [data-mid="'+track.id+'"] :is(.audioRow,.told>.roundFrame)'):null
   const mark=track?track.room+' '+track.id:'',isMoved=mark===playMark&&playRow!==row
   if(playRow&&playRow!==row)restRow(playRow,isMoved)
   playRow=row;playMark=mark
   if(!row)return
   const a=track.audio,sec=Number.isFinite(a.duration)&&a.duration>0?a.duration:lengthOf(track.id)||1
   const at=scrub.at??Math.min(1,a.currentTime/sec),isOn=track.isOn,left=Math.max(0,sec*(1-at)),key=$('.play,.roundNote',row),seek=$('input',row)
   turnKey(key,isOn,isMoved)
   key.setAttribute('aria-label',isOn?'Пауза':'Воспроизвести')
   if(seek)seek.value=at*1000
   $('small',row).textContent=duration(Math.round(left))
   runWave($('.peaks',row),at*sec,sec,a.playbackRate,isOn&&scrub.at===null)
   // Секунда сменяется вовремя, а не когда звук соберётся о себе сообщить.
   if(isOn&&left>.5)playTick=setTimeout(updatePlay,((left-.5)%1+.02)*1000/a.playbackRate)
 }
 function restRow(row,isCalm){
   const key=$('.play,.roundNote',row),seek=$('input',row)
   turnKey(key,false,isCalm)
   key?.setAttribute('aria-label','Воспроизвести')
   if(seek)seek.value=0
   if(!row.closest('.orb'))$('small',row).textContent=duration(Math.round(lengthOf(row.closest('[data-mid]')?.dataset.mid)))
   dropWave($('.peaks',row))
 }
