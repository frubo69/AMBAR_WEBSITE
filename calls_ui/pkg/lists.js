
const findMatch=p=>(p.name+' '+p.district+' '+info(p)).toLocaleLowerCase('ru').includes(query.trim().toLocaleLowerCase('ru'))
function tile(p){
 const person=btn('profile:'+p.id,avatar(p)+'<span>'+esc(p.name.split(' ')[0])+'</span>','person','Профиль · '+p.name)
 return role==='star'&&quick===p.id?'<div class="speedContact">'+person+btn('dial:'+p.id,icon('Zap',12),'speedDial','Быстрый вызов · '+p.name)+'</div>':person
}
function listRow(p,r=null,sheet=''){
 const sample=!!sheet&&sheet!=='dial',hint=r?(r.miss?(r.result==='declined'?'Отклонён':'Пропущен'):r.result==='cancelled'?'Отменён':r.duration?clock(r.duration):reason[r.result]||'Вызов'):via(p)
 const name=`<strong>${esc(p.name)}</strong>${r?.n>1?`<b>×${r.n}</b>`:''}`+(role==='driver'&&!r&&p.district?`<small>${p.district}</small>`:'')
 const historyText=r?icon(r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight',15)+hint:''
 if(!sheet){
   const desc=r?(r.duration?(r.kind==='video'?'Видео':r.dir==='in'?'Входящий':'Исходящий')+' · '+hint:hint):via(p)
   const badge=r?icon(r.miss?(r.result==='declined'?'EndCall':'PhoneMissed'):r.kind==='video'?'Video':r.dir==='in'?'ArrowDownLeft':'ArrowUpRight',15):''
   const who=`<span class="who"><span>${name}</span><small>${badge}${desc}</small></span>`
   const body=avatar(p,!r)+who+(r?`<time>${r.time}</time>`:'')
   const callBtn=ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'callNow '+(C.route(p)==='offline'?'unavailable':''),19)
   return `<div class="row journal ${r?'islog':''} ${r?.miss?'miss':''} ${tablet&&selection===p.id?'focusrow':''}" data-peer="${p.id}">
    <div class="rowmain">${btn('profile:'+p.id,body+'<span class="peekArrow">'+icon('ChevronRight',17)+'</span>','personrow','Профиль · '+p.name+' · '+desc+(r?' · '+r.time:''))}${callBtn}</div>
    </div>`
 }
 const action=sheet==='dial'?'profile':sheet
 return `<div class="row ${r?'islog':''} ${r?.miss?'miss':''} ${tablet&&selection===p.id?'focusrow':''}" data-peer="${p.id}">
 ${btn(action+':'+p.id,avatar(p)+`<span class="who"><span>${name}</span><small>${r?historyText:via(p)}</small></span>`+(r?`<time>${r.time}</time>`:''),'personrow')}
 ${sample?ib(sheet+':'+p.id,(sheet==='favpick'?favorites.includes(p.id):quick===p.id)?'Check':'Circle','Выбрать '+p.name,'check '+((sheet==='favpick'?favorites.includes(p.id):quick===p.id)?'chosen':'')):((sheet!=='dial'&&C.canVideo(role,p)&&C.route(p)!=='offline'?ib('video:'+p.id,'Video','Видео · '+p.name,'vbtn',19):'')+ib('dial:'+p.id,'Phone','Позвонить · '+p.name,'tel '+(C.route(p)==='offline'?'unavailable':''),19))}
 </div>`
}
function blank(i,t,cta=''){return `<div class="empty"><span>${icon(i,32)}</span><strong>${t}</strong>${cta}</div>`}
function groupList(sheet=''){
 let html=''
 for(let [title,ids] of roster()){
 const list=ids.map(i=>people[i]).filter(p=>sheet||findMatch(p))
 if(list.length)html+=`<h3>${title}</h3>`+list.map(p=>listRow(p,null,sheet)).join('')
 else if(title==='Ваши водители'&&problem==='nomine'&&!query)html+='<h3>Сейчас нет своих водителей</h3>'
 }
 return html||blank('Search','Ничего не найдено')
}
function historyData(){
 return C.history(problem==='empty'?[]:rows,r=>allowed(r.key)&&findMatch(people[r.key])&&!(problem==='nomiss'&&C.missed(r)))
}
function showList(){
 const matches=historyData()
 let html='',day=''
 if(['error','outage'].includes(problem))html=blank(problem==='error'?'RefreshCw':'WifiOff',problem==='error'?'Не удалось загрузить список':'Нет соединения',btn('reload','Повторить','fill'))
 else if(problem==='load')html='<div class="skel"></div>'.repeat(6)
 else if(tab==='contacts')html=groupList()
 else{
 for(let r of matches.groups.filter(x=>!onlyMiss||x.miss)){
 if(day!==r.day){day=r.day;html+='<h3>'+day+'</h3>'}
 html+=listRow(people[r.key],r)
 }
 if(!html)html=query?blank('Search','Ничего не найдено'):onlyMiss?blank('CheckCheck','Пропущенных нет'):blank('History','Звонков ещё не было')
 }
 $('.feed').innerHTML=html
 const n=$('.nmiss')
 if(n)n.textContent=matches.count||''
}
function priority(){
 if(['outage','load','error'].includes(problem)||tab==='contacts'&&role!=='star')return ''
 if(role==='driver')return '<div class="priority">'+btn('profile:1',avatar(people[1])+'<span><small>Ваш оператор · B1</small><strong>'+esc(people[1].name)+'</strong></span>','priorityPeer','Профиль · '+people[1].name)+ib('dial:1','Phone','Позвонить · '+people[1].name,'priorityDial',21)+'</div>'
 const ids=role==='star'?[...new Set([quick,...favorites].filter(id=>id!=null&&allowed(id)))]:problem==='nomine'?[]:[0,3,10]
 const edit=''
 return ids.length||role==='star'?`<div class="pins"><div class="favhead"><h3>${role==='op'?'Ваши водители':'Избранные'}</h3>${edit}</div><div class="favrow">${ids.map(i=>tile(people[i])).join('')}${role==='star'&&!ids.length?btn('fav',`<span class="avatar add">${icon('Plus')}</span><span>Добавить</span>`,'person') :''}</div></div>`:''
}
function main(){
 let unread=C.unread(rows,seen).length
 const badge=unread?`<b class="badge">${unread}</b>`:''
 if(entry){
 return `<div class="launch"><div class="logohead">${mark}${btn('open',icon('Phone')+badge,'ic gold','Телефон')}</div><div class="homelabel">${role==='star'?'STAR':role==='driver'?'DRIVE':'OPERATOR'}</div><div class="landing">${icon(!shift?'Clock3':'Phone',40)}<h2>${shift?'Телефон':'Смена не открыта'}</h2>${btn('open',icon('Phone',19)+(shift?'Открыть':'Телефон')+badge,'fill')}${!shift?btn('shift','Открыть смену','alt'):''}</div>${btn('demoIncoming',icon('PhoneIncoming',17)+' Входящий вызов · демо','sim')}</div>`
 }
 const head=tab==='recent'?'Звонки':'Контакты'
 return `<div class="rail">
 <div class="title">${ib('home','ChevronLeft','Закрыть','plain',23)}<h1>${head}</h1><div class="toptools">${ib('lookup','Search','Поиск','plain')}${role==='op'?ib('new','Plus','Новый звонок','plain'):''}${ib('more','Ellipsis','Настройки телефона','plain')}</div></div>
 ${['permissions','denied'].includes(problem)?btn('permissions',icon('Mic',22)+`<span>${problem==='permissions'?'Микрофон и камера':'Нет доступа к микрофону'}</span>`+icon('ChevronRight',18),'perm'):''}
 <div class="search ${labUse||query?'searchon':''}">${icon('Search',19)}<input type="search" autocomplete="off" placeholder="Имя или район" aria-label="Поиск" value="${esc(query)}">${ib('clear','X','Закрыть поиск','',18)}</div>
 ${priority()}
 ${tab==='recent'?`<div class="segments ${onlyMiss?'right':''}"><i></i>${btn('all','Все',!onlyMiss?'chosen':'')}${btn('missed','Пропущенные <b class="nmiss"></b>',onlyMiss?'chosen':'')}</div>`:''}
 <div class="feed"></div>
 <div class="dock ${tab==='contacts'?'second':''}" role="navigation" aria-label="Телефон"><i class="lens"></i>${btn('recent',icon('History',23)+'<span>Недавние</span>'+badge,tab==='recent'?'chosen':'','Недавние',tab==='recent'?'aria-current="page"':'')}${btn('contacts',icon('UsersRound',23)+'<span>Контакты</span>',tab==='contacts'?'chosen':'','Контакты',tab==='contacts'?'aria-current="page"':'')}</div>
 </div>${tablet?profileSection(selection):profile!==null?profileSection(profile):''}`
}
function markRead(){
 clearTimeout(ackTimer)
 if(endState||entry||profile!==null||tab!=='recent'||problem||query||panel||call.id&&!call.mini||document.hidden)return
 const ids=C.unread(rows,seen).map(r=>r.id)
 if(!ids.length)return
 ackTimer=setTimeout(()=>{
 if(endState||entry||profile!==null||tab!=='recent'||problem||query||panel||call.id&&!call.mini||document.hidden)return
 ids.forEach(id=>seen.add(id));$$('.dock .badge').forEach(n=>n.remove())
 },650)
}
function renderBase(keep=true){
 const pos=keep?$('.feed')?.scrollTop||0:0
 const oldContact=$('.detail')
 const prevY=keep&&oldContact?.dataset.contact===String(profile)?oldContact.scrollTop:0
 const prevX=keep?$('.favrow')?.scrollLeft||0:0
 if(oldContact)stopPageAnimations()
 if(profileClosing){profileClosing=false;profile=null}
 bg.innerHTML=main()
 if(!entry){
  if(query&&$('.pins,.priority'))$('.pins,.priority').hidden=true
  showList();$('.feed').scrollTop=pos
  if(prevX&&$('.favrow'))$('.favrow').scrollLeft=prevX
  if(profile!==null&&!tablet){
   $('.rail').inert=true;$('.rail').classList.add('underContact')
   $('.detail').scrollTop=prevY
  }
 }
 markRead()
}

