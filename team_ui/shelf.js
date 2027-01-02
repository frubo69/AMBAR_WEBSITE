 // ── ряды в карточке человека ──
 // Файлы, музыка, голосовые и ссылки — одним рядом (paper.js). Нажатие открывает или играет, долгое — меню с «Показать в чате».
 const playsFor=m=>stamp(Math.round(m.file.duration||0))
 function fileRow(m){
   const f=m.file
   return action('save:'+m.id,'Открыть '+f.name,
     paperIcon(f.name)+paperInfo(paperName(f.name,esc),esc(paperLine(paperWeight(f.size,bytes),paperDate(m.ts)))),'paperRow')
 }
 function linkRow({m,url}){
   const host=url.hostname.replace(/^www\./,'')
   const html=paperLetter(host,esc)+paperInfo('<b class="paperName">'+esc(host)+'</b>',esc(url.href))
   return allowExternal?
     '<a class="paperRow isLink cursor-interaction" data-shared="link:'+m.id+'" draggable="false" href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+html+'</a>':
     action('link:'+m.id,'К сообщению со ссылкой · '+host,html,'paperRow isLink')
 }
 function soundRow(m){
   const f=m.file,id=m.id,isVoice=f.voice||f.round,title=isVoice?isMe?.(m.author)?'Вы':authorName(m.author)||'Голосовое':f.name
   const text=isVoice&&f.transcript,isShown=opened.has(id)
   return '<div class="paperSound'+(text?' hasWords':'')+'" data-aid="'+id+'">'+
     action('play:'+id,'Воспроизвести · '+title,'<i class="docIcon play'+(f.round?' isFilm" data-thumb="'+id:'')+'" aria-hidden="true"></i>'+
       paperInfo('<b class="paperName">'+esc(title)+'</b>','<span class="paperTime">'+playsFor(m)+'</span><span class="paperRest"> • '+
         esc(isVoice?paperDate(m.ts):paperWeight(f.size,bytes))+'</span>'),'paperRow','aria-pressed="false"')+
     '<input type="range" min="0" max="1000" value="0" data-shared="seek:'+id+'" aria-label="Перемотка">'+
     (text?action('transcript:'+id,'Расшифровка',voiceTextIcon,'letters shLetters'+(isShown?' on':''),'aria-expanded="'+isShown+'"')+
       '<div class="shTranscript" '+(isShown?'':'hidden')+'>'+esc(text)+'</div>':
       isVoice&&f.asr==='queued'?'<small class="shCaption">Распознаём речь…</small>':'')+'</div>'
 }
 // Что играет, у того вместо веса и даты — место в записи: его и двигают.
 function paintSound(row,track){
   const ctrl=$('.paperRow',row),seek=$('input',row),a=track?.media,m=byId.get(+row.dataset.aid)
   const isOn=!!a&&!a.paused&&!a.ended,time=a?.currentTime||0
   const total=Number.isFinite(a?.duration)&&a.duration>0?a.duration:m?.file?.duration||0
   const part=total?Math.min(time/total,1):0
   if(ctrl.getAttribute('aria-pressed')!==String(isOn)){
     ctrl.setAttribute('aria-pressed',String(isOn))
     ctrl.setAttribute('aria-label',(isOn?'Пауза':'Воспроизвести')+ctrl.getAttribute('aria-label').replace(/^\S+/,''))
   }
   row.toggleAttribute('data-busy',!!track&&!a)
   row.classList.toggle('isOn',!!track)
   seek.value=Math.round(part*1000)
   seek.style.setProperty('--played',part*100+'%')
   seek.setAttribute('aria-valuetext',stamp(time)+' из '+stamp(total))
   $('.paperTime',row).textContent=time||isOn?stamp(time):stamp(Math.round(total))
 }
 // Текст под записью раскрывается ростом, ряды ниже едут вместе с ним.
 function unroll(key,isOn){
   const text=$('.shTranscript',key.closest('.paperSound'))
   key.classList.toggle('on',isOn)
   for(const a of text.getAnimations())a.cancel()
   text.hidden=false
   const closed={height:'0px',paddingBottom:'0px',opacity:0},open={height:text.offsetHeight+'px',opacity:1},done=()=>{text.style.overflow='';text.hidden=!isOn}
   if(isCalm())return done()
   text.style.overflow='hidden'
   text.animate(isOn?[closed,open]:[open,closed],{duration:DECK.ms,easing:DECK.ease}).finished.then(done,()=>{})
 }
 // Файл ещё едет с сервера — по низу ряда бежит черта.
 async function fetching(row,run){
   if(row.hasAttribute('data-busy'))return
   row.toggleAttribute('data-busy',true)
   try{await run()}finally{row.removeAttribute('data-busy')}
 }
 // Фото во весь экран (viewer.js): листаются по порядку, как в переписке.
 const pictures=()=>groups.media.filter(m=>type(m.file)==='image').reverse().map(m=>({
   id:m.id,file:m.file,name:authorName(m.author),ts:m.ts,caption:m.text||'',album:m.album&&m.author+' '+m.album
 }))
 let held=null                  // открытое меню ряда
 if(rowMenu)holdRows(body,'.paperRow',(row,scale,pid)=>{
   const [act,key]=row.dataset.shared.split(':'),m=byId.get(+key)
   if(!m||viewer||held?.isOpen)return
   const rows=[['find','MessageCircle','Показать в чате'],act==='link'?['copy','Copy','Скопировать']:['save','Download','Сохранить']]
   held=rowMenu(row,rows,what=>{
     if(what==='find')jump(m.id)
     else if(what==='copy')copyOut(row.href||'').then(()=>say?.('Ссылка скопирована')).catch(fail)
     else fetching(row,()=>save(m)).catch(fail)
   },scale,pid)
 },events.signal)

