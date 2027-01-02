 // ── переслать ──
 // Как в телеграме на айфоне. Лист со всеми чатами: нажал на чат — лист уходит, под ним уже этот чат, а над полем ввода стоит
 // плашка. Сообщения уйдут, когда нажмут «Отправить», следом за тем, что написали. «Выбрать» — отметить несколько чатов и
 // отправить всем сразу. haul — что пересылают: из какого чата, какие сообщения и как они выглядят.
 const RELAY={most:10,page:400,seek:400,many:300,fade:200,lead:58,shift:38}
 const RELAY_RISE={come:350,easing:'cubic-bezier(.15,.6,.1,1)',deep:52}
 const RELAY_ICON='<svg class="refIcon" viewBox="0 0 30 30" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" aria-hidden="true"><path d="M17 10.1V7.3c0-.8.9-1.2 1.5-.6l7.3 6.9c.4.4.4 1 0 1.4l-7.3 6.9c-.6.6-1.5.2-1.5-.6v-2.9c-5.4 0-9.3 1.4-12.4 5.1.6-7.3 5-13 12.4-13.4Z"/></svg>'
 let relay=null,haul=null
 const counted=(n,one,few,lots)=>n+' '+({one,few}[new Intl.PluralRules('ru').select(n)]||lots)
 const letters=n=>counted(n,'сообщение','сообщения','сообщений')
 const refTexts=(title,text)=>'<strong class="ell">'+esc(title)+'</strong>'+ell(text)
 const haulLine=()=>'<div class="refLine">'+btn('askHaul',haul.title+' · '+haul.text,(haul.ids.length>1?'':refPic(haul.looks[0].file))+refTexts(haul.title,haul.text),'refSource isQuiet')+
   ib('askHaul','Отменить пересылку','X','refClose')+'</div>'
 // Снимок на плашке: у ленты он уже срисован, нет — фото загружаем. У кружка — круглый.
 const refPic=f=>f&&(type(f)==='image'||f.round)?'<span class="refPic'+(f.round?' isRound':'')+'" data-file="'+esc(f.id)+'" aria-hidden="true"></span>':''
 function drawRefs(row){
   const files=[msg(editing||reply)?.file,haul?.looks[0].file]
   for(const box of $$('.refPic',row)){
     const f=files.find(f=>f?.id===box.dataset.file)
     const put=from=>{
       if(!from||!box.isConnected)return
       const pic=document.createElement('canvas'),{width:w,height:h}=from,side=Math.min(w,h)
       pic.width=pic.height=105;pic.getContext('2d').drawImage(from,(w-side)/2,(h-side)/2,side,side,0,0,105,105);box.replaceChildren(pic)
     }
     if(!f)continue
     const still=lend(f)
     still?put(still):type(f)==='image'&&pinPic(f).then(put)
   }
 }

 function loadHaul(ids){
   const list=ids.slice().sort((a,b)=>a-b).map(msg),n=list.length
   if(!n||list.some(m=>!m||m.deleted||m.folder))return null
   const names=[...new Set(list.map(m=>m.author===me?'Вы':get(m.author).name))]
   const load={from:id,ids:list.map(m=>m.id),looks:list.map(m=>({text:m.text,file:m.file,album:m.album,from:m.forwarded?m.from:m.author})),
     title:n>1?'Переслать '+letters(n):'Переслать сообщение',text:n>1?'От: '+names.join(', '):names[0]+': '+summary(list[0])}
   // Снимки и кружки берём с собой: в другом чате их показывают раньше, чем сервер сделает копии.
   for(const look of load.looks)if(look.file&&(type(look.file)==='image'||look.file.round||blobUrls.has(look.file.id)))
     service.blob(look.file).then(b=>{if(b instanceof Blob)look.blob=b},()=>{})
   return load
 }
 // Кнопка на плашке над полем. Настроек пересылки у нас нет, поэтому на их месте — «Изменить получателя».
 function askHaul(){
   if(!haul)return
   const from=db.rooms.find(r=>r.id===haul.from),what=letters(haul.ids.length)
   ask({title:what,text:'Вы выбрали '+what+(from?' из чата «'+title(from)+'»':'')+'.',
     keys:[['haulAway','Изменить получателя'],['haulOff','Отменить пересылку','bad']]})
 }
 function dropHaul(){haul=null;closeOverlay();renderRef();fit();remember()}

 // ── лист ──
 function openRelay(load){
   if(!load||tall||busy||sending||rec?.active())return
   haptic('light')
   const mark='<i class="tabLens filterLens" aria-hidden="true"><canvas></canvas></i>'
   openTall({kind:'relay',label:'Переслать',look:'relay room',...RELAY_RISE,
     html:'<div class="scroll rlRoll"><i class="rlTop"></i><div class="foldSeat"><div><label class="find">'+icon('Search',18)+
       '<input type="search" placeholder="Поиск" aria-label="Поиск чатов" maxlength="80" autocomplete="off" autocorrect="off" spellcheck="false" enterkeyhint="search"></label></div></div>'+
       '<div class="rlKinds"><div class="rlGlass"><div class="folderScroll"><div class="fdTrack"><i class="fdLens tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems"></div></div></div></div></div>'+
       '<div class="rlPages"><div class="rlRows"></div></div></div><i class="rlLow"></i>'+
       '<header>'+ib('close','Закрыть','X','glass',22)+'<h2>Переслать</h2>'+btn('relayMany','Выбрать несколько чатов','<span>Выбрать</span>','glass rlMany')+'</header>'+
       ib('relayRest','Закончить поиск','X','rlGlass rlRest',20)+
       '<div class="rlFoot"><div class="contactFilter rlGlass" role="group" aria-label="Кому переслать">'+mark+'<div class="tabItems">'+
       ['Чаты','Контакты'].map((name,i)=>btn('relaySide:'+i,name,'<span>'+name+'</span>','','aria-pressed="'+!i+'"')).join('')+'</div></div></div>'+
       '<div class="rlField rlGlass"><div class="refLine"><div class="refSource isQuiet">'+RELAY_ICON+refTexts(load.title,load.text)+'</div></div><div class="rlWrite">'+
       '<textarea rows="1" class="rlText" placeholder="Сообщение" aria-label="Сообщение" maxlength="4000"></textarea>'+btn('relaySend','Отправить',planeSign,'ic send')+'</div></div>',
     fill(card){relay={load,card,end:new AbortController(),tab:'all',side:0,term:'',isMany:false,isSeeking:false,chosen:new Map()};wireRelay()},
     shut(){const {end}=relay;relay=null;end.abort()}})
 }
 function wireRelay(){
   const {card,end:{signal}}=relay,roll=$('.rlRoll',card),rail=$('.folderScroll',card),input=$('.find input',card),words=$('.rlText',card)
   relay.roll=roll
   relay.photos=new IntersectionObserver(all=>{for(const {isIntersecting,target} of all)if(isIntersecting){relay?.photos.unobserve(target);loadListPhoto(target)}},{root:roll,rootMargin:'150px'})
   signal.addEventListener('abort',()=>relay?.photos.disconnect())
   drawKinds();drawRelay();markRelay()
   relay.kinds=wireTabLens({nav:rail,signal,haptic,initial:0,variable:true,scrollable:true})
   relay.sides=wireTabLens({nav:$('.contactFilter',card),signal,haptic,initial:0})
   relay.fold=makeFold({roll,find:$('.find',card),signal,isOff:()=>!!relay?.isSeeking})
   rail.addEventListener('scroll',railEdges,{passive:true,signal})
   input.onfocus=()=>seekRelay(true)
   input.oninput=()=>{relay.term=input.value.trim();roll.scrollTop=0;drawRelay();markRelay()}
   input.onkeydown=e=>{if(e.key==='Enter')input.blur()}
   words.oninput=()=>{words.style.height='auto';words.style.height=Math.min(116,words.scrollHeight)+'px'}
   placeKinds()
 }
 // Кому можно написать. В поиске — и те, кто в архиве.
 const relayRooms=()=>db.rooms.filter(r=>!r.hidden&&(relay.term||!r.archived)&&(group(r)||!peer(r)?.aside))
 const personRoom=uid=>db.rooms.find(r=>!group(r)&&!r.hidden&&r.members.includes(uid))
 function railEdges(){
   const rail=$('.folderScroll',relay.card),track=$('.fdTrack',rail),left=rail.scrollLeft,right=left+rail.clientWidth
   rail.classList.toggle('canScroll',track.offsetWidth>rail.clientWidth+1)
   track.style.setProperty('--fd-start',(left<=1?-16:left)+'px')
   track.style.setProperty('--fd-end',(right>=track.offsetWidth-1?track.offsetWidth+16:right)+'px')
 }
 function drawKinds(){
   const strip=$('.fdTrack .tabItems',relay.card),html=folders.tabs(relayRooms()).replaceAll('data-action="kind:','data-action="relayKind:').replaceAll(' aria-haspopup="menu"','')
   if(strip._source===html)return false
   strip.innerHTML=strip._source=html
   if(![...strip.children].some(key=>key.dataset.folder===relay.tab))relay.tab='all'
   for(const key of strip.children)key.setAttribute('aria-pressed',key.dataset.folder===relay.tab)
   return true
 }
 function placeKinds(isMoving=false){
   const rail=$('.folderScroll',relay.card),strip=$('.tabItems',rail),key=[...strip.children].find(b=>b.dataset.folder===relay.tab)
   railEdges();relay.kinds.select([...strip.children].indexOf(key),isMoving)
   if(rail.classList.contains('canScroll'))rail.scrollTo({left:key.offsetLeft+strip.offsetLeft-(rail.clientWidth-key.offsetWidth)/2,behavior:isMoving&&!reduced()?'smooth':'instant'})
 }
 // Строки те же, что в списке чатов и в контактах. Не изменилась — остаётся тем же узлом.
 function drawRelay(){
   const {card,tab,side,term}=relay,box=$('.rlRows',card)
   let html=side?'':listContent({...folders.inside(term?'all':tab,relayRooms()),id:'relay',onlyUnread:false},[],[],1e3,term)
   // В поиске следом идут те, с кем ещё не переписывались.
   const people=side||term?db.users.filter(u=>u.id!==me&&!u.aside&&!u.extra&&(!term||staffMatch(u,term,match)||match(role(u),term))&&(side||!personRoom(u.id)))
     .sort((a,b)=>a.name.localeCompare(b.name,'ru')):[]
   if(people.length&&html)html+='<h3 class="hubGroup" data-key="people">Контакты</h3>'
   for(const u of people){
     const note=[role(u),u.district].filter(Boolean).join(' · ')
     html+='<div class="hubLine" data-key="u:'+esc(u.id)+'">'+btn('relayTo:u:'+u.id,u.name+' · '+note,
       ava(u,50).replace('ava ',u.online?'ava online ':'ava ')+'<span class="col"><strong class="ell">'+esc(u.name)+'</strong><small class="ell">'+esc(note)+'</small></span>','hubPerson')+'</div>'
   }
   const page=document.createElement('template'),was=new Map([...box.children].map(row=>[row.dataset.key,row]))
   page.innerHTML=html||empty(term?'Ничего не найдено':side?'Нет доступных контактов':'В папке пока нет чатов',side?'UsersRound':'MessagesSquare')
   const next=[...page.content.children].map(row=>{
     const old=was.get(row.dataset.key),source=row.outerHTML
     if(old?._source===source)return old
     row._source=source
     const key=$('button',row)
     if(!key)return row
     if(key.dataset.rid){key.dataset.action='relayTo:'+key.dataset.rid;key.classList.remove('active');key.removeAttribute('aria-description')}
     key.insertAdjacentHTML('afterbegin','<span class="rlMark" aria-hidden="true">'+TICK+'</span>')
     return row
   })
   next.forEach((row,i)=>{if(box.children[i]!==row)box.insertBefore(row,box.children[i]||null)})
   while(box.childElementCount>next.length)box.lastElementChild.remove()
   for(const node of $$('.rowPhoto[data-photo]',box))if(!node.firstElementChild?.matches('img'))relay.photos.observe(node)
 }
 const relayKey=key=>{const [,a,b]=key.dataset.action.split(':');return a==='u'?personRoom(b)?.id||'u:'+b:a}
 function markRelay(){
   const {card,chosen,isMany}=relay
   for(const key of $$('.rlRows [data-action^="relayTo:"]',card)){
     const isOn=chosen.has(relayKey(key))
     key.classList.toggle('isPicked',isOn)
     isMany?key.setAttribute('aria-pressed',isOn):key.removeAttribute('aria-pressed')
   }
   $('.rlField .send',card).disabled=!chosen.size
 }
 // Пришло новое: строки обновляются на месте. Того, что пересылаем, не стало — лист закрывается.
 function freshRelay(){
   if(!relay)return
   const {load,chosen}=relay,from=db.rooms.find(r=>r.id===load.from)
   if(!from||from===room()&&load.ids.some(k=>msg(k)?.deleted))return closeOverlay()
   for(const key of chosen.keys())if(!key.startsWith('u:')&&!db.rooms.some(r=>r.id===key&&!r.hidden))chosen.delete(key)
   if(drawKinds())placeKinds()
   drawRelay();markRelay()
 }
 // ── папки и «Контакты» ──
 // Папки листаются вбок. Сложенный поиск так и остаётся сложенным.
 function kindRelay(key){
   if(!relay||key===relay.tab)return
   const strip=[...$('.fdTrack .tabItems',relay.card).children],at=name=>strip.findIndex(b=>b.dataset.folder===name),way=at(key)>at(relay.tab)?1:-1
   relay.tab=key;haptic()
   for(const b of strip)b.setAttribute('aria-pressed',b.dataset.folder===key)
   placeKinds(true);turnRelay(way)
 }
 function turnRelay(way){
   const {card,roll}=relay,box=$('.rlRows',card),pages=box.parentElement,wide=roll.clientWidth,y=roll.scrollTop
   const ghost=reduced()?null:box.cloneNode(true)
   drawRelay();markRelay()
   roll.scrollTop=Math.min(y,FOLD.high);relay.fold.draw()
   if(!ghost)return
   for(const old of $$('.rlGhost',pages))old.remove()
   ghost.classList.add('rlGhost');ghost.inert=true;ghost.style.top=roll.scrollTop-y+'px'
   pages.append(ghost)
   const ride={duration:RELAY.page,easing:CALM}
   motion(ghost,[{transform:'none'},{transform:'translateX('+-way*wide+'px)'}],ride.duration,{...ride,fill:'both'}).finished.then(()=>ghost.remove(),()=>ghost.remove())
   motion(box,[{transform:'translateX('+way*wide+'px)'},{transform:'none'}],ride.duration,ride)
 }
 function sideRelay(i){
   if(!relay||i===relay.side)return
   relay.side=i;haptic()
   relay.card.classList.toggle('isPeople',!!i)
   $$('.contactFilter button',relay.card).forEach((b,n)=>b.setAttribute('aria-pressed',n===i))
   relay.sides.select(i,true)
   relay.roll.scrollTop=Math.min(relay.roll.scrollTop,FOLD.high)
   drawRelay();markRelay();relay.fold.draw()
   if(!i)placeKinds()
 }
 // ── поиск ──
 // Шапка уходит вверх, поле встаёт на её место, справа от него — крестик.
 function seekRelay(isOn){
   if(!relay||relay.isSeeking===isOn)return
   const {card,roll}=relay,find=$('.find',card),strip=$('.rlKinds',card),parts=[find,$('.rlPages',card),strip],words=[...find.children]
   const place=el=>el.getBoundingClientRect(),was=parts.map(place),left=words.map(el=>place(el).left),ride={easing:CALM}
   relay.isSeeking=isOn
   if(!isOn){const input=$('input',find);input.value='';input.blur();if(relay.term){relay.term='';drawRelay();markRelay()}}
   find.classList.toggle('isOpen',isOn)
   card.classList.toggle('isSeeking',isOn);roll.scrollTop=0;relay.fold.draw()
   if(!isOn)placeKinds()
   const now=parts.map(place),go=(el,i,from={},to={})=>motion(el,[{translate:'0px '+(was[i].top-now[i].top)+'px',...from},{translate:'0px 0px',...to}],RELAY.seek,ride)
   go(find,0,{width:was[0].width+'px'},{width:now[0].width+'px'})
   // Надпись стояла посередине поля — съезжает к его краю, и обратно.
   words.forEach((el,i)=>motion(el,[{translate:left[i]-place(el).left+'px 0px'},{translate:'0px 0px'}],RELAY.seek,ride))
   go(parts[1],1);go(strip,2)
   if(!relay.side)motion($('.rlGlass',strip),[{opacity:+isOn,visibility:'visible'},{opacity:+!isOn,visibility:'visible'}],RELAY.fade,{easing:'linear'})
   const head=[{translate:'0px 0px',opacity:1},{translate:'0px -'+RELAY.lead+'px',opacity:0}]
   motion($('header',card),isOn?head:head.toReversed(),RELAY.seek,ride)
   motion($('.rlRest',card),isOn?[{opacity:0,scale:.6},{opacity:1,scale:1}]:[{opacity:1,scale:1},{opacity:0,scale:.6}],isOn?RELAY.seek:RELAY.fade,ride)
   if(!relay.isMany)for(const el of $$(':scope>:is(.rlFoot,.rlLow)',card))motion(el,[{opacity:+isOn},{opacity:+!isOn}],RELAY.fade,{easing:'linear'})
 }
 // ── несколько чатов ──
 // Строки уступают место кружкам, снизу поднимается поле с тем, что пересылаем, а «Чаты | Контакты» уходит под край.
 function manyRelay(){
   if(!relay||relay.isMany)return
   const {card,roll}=relay,{top,bottom}=roll.getBoundingClientRect(),field=$('.rlField',card),foot=$('.rlFoot',card),ride={easing:CALM}
   haptic('light');relay.isMany=true
   card.classList.add('isMany');markRelay()
   for(const key of $$('.rlRows [data-action^="relayTo:"]',card)){
     const {top:a,bottom:b}=key.getBoundingClientRect()
     if(b<top||a>bottom)continue
     for(const el of $$(':scope>.ava,strong,small,.rowMuted,.fdLabel,.prv',key))motion(el,[{translate:-RELAY.shift+'px 0px'},{translate:'0px 0px'}],RELAY.many,ride)
     motion($('.rlMark',key),[{translate:-RELAY.shift+'px 0px',opacity:0},{translate:'0px 0px',opacity:1}],RELAY.many,ride)
   }
   const low=card.getBoundingClientRect().bottom-field.getBoundingClientRect().top
   motion(field,[{translate:'0px '+low+'px'},{translate:'0px 0px'}],RELAY.many,ride)
   motion(foot,[{translate:'0px 0px'},{translate:'0px 80px'}],RELAY.many,ride)
   motion($('.rlMany',card),[{opacity:1,scale:1},{opacity:0,scale:.9}],200,{easing:'linear'})
 }
 function pickRelay(key){
   const {chosen}=relay
   if(chosen.delete(key));
   else if(chosen.size<RELAY.most)chosen.set(key,key.startsWith('u:')?get(key.slice(2)).name:title(db.rooms.find(r=>r.id===key)))
   else{haptic('error');return announce('Можно выбрать до 10 чатов')}
   haptic();markRelay()
 }
 // ── кому ──
 // С кем ещё не переписывались, чата нет: сперва он появляется.
 async function roomWith(key){
   if(!key.startsWith('u:'))return key
   const uid=key.slice(2),old=personRoom(uid)
   if(old)return old.id
   const {room:rid}=await service.act({op:'direct',user:uid})
   await refresh(true)
   return rid
 }
 async function relayTo(key){
   const it=relay
   if(!it||busy)return
   if(it.isMany)return pickRelay(key)
   haptic('light');busy=true
   let rid
   try{rid=await roomWith(key)}finally{busy=false}
   if(relay!==it||!db.rooms.some(r=>r.id===rid))return
   gallery.dismiss({isAway:true})
   const isMoved=it.load===haul                                     // меняли получателя: в прежнем чате плашки больше нет
   if(rid===id){haul=it.load;nonce='';closeOverlay();dropPick();renderRef();fit();remember();return}
   if(isMoved)haul=null
   const draft=storage.get(rid)
   storage.set(rid,{text:draft?.text||'',reply:draft?.reply||null,haul:it.load})
   showRoom(rid,undefined,false)
 }
 const SENT='<svg viewBox="8.5 7.5 24 24" aria-hidden="true"><path d="'+PICK_ICONS.forward+'"/></svg>'
 async function sendRelay(){
   const it=relay
   if(!it?.chosen.size||busy)return
   const words=$('.rlText',it.card).value.trim(),goals=[...it.chosen],n=it.load.ids.length,rooms=[]
   haptic('light');closeOverlay();dropPick()
   if(it.load===haul)dropHaul()
   // Лист уже едет сам, без страницы, — теперь её работа ему не мешает.
   await new Promise(done=>afterSeen(()=>requestAnimationFrame(()=>setTimeout(done))))
   for(const [key] of goals)rooms.push(await roomWith(key))
   if(destroyed)return
   const far=room()&&gap()>LONG
   for(const rid of rooms){
     const r=db.rooms.find(r=>r.id===rid)
     if(!r)continue
     if(words)jot(r,words)
     ship(r,it.load)
   }
   if(rooms.includes(id)){endTrip(true);paint();far?travel(Infinity):bottom()}
   refreshList();mailAll()
   const [a,b]=goals.map(([,name])=>'<b>'+esc(name)+'</b>'),many=n>1,all=goals.length
   offerBack(SENT,all>2?(many?'Сообщения пересланы в чат ':'Переслано в чат ')+a+' и ещё '+(all-1)+'.':
     all>1?(many?'Сообщения пересланы в чаты ':'Переслано в чаты ')+a+' и '+b+'.':(many?'Сообщения пересланы в чат ':'Переслано ')+a+'.')
   haptic('success')
 }
