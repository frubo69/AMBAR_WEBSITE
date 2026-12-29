
const root=document.getElementById('ap27'), $=q=>root.querySelector(q), $$=q=>Array.from(root.querySelectorAll(q))
const C=PhoneCore,T=window.Tones, dev=$('.device'),stage=$('.stage'),bg=$('.background'),box=$('.session'),layers=$('.layers')
const motionQuery=matchMedia('(prefers-reduced-motion: reduce)'),reduce={matches:motionQuery.matches},host=!INLINE&&(window.AmbarHaptic||['#android','#ios'].includes(location.hash))
const icon=(k,n=22)=>`<svg aria-hidden="true" width="${n}" height="${n}" viewBox="0 0 24 24" stroke="currentColor" fill="none" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" class="i-${k}">${glyphs[k]||''}</svg>`
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const btn=(a,html,cl='',label='',attrs='')=>`<button type="button" class="cursor-interaction ${cl}" data-a="${a}" ${label?'aria-label="'+esc(label)+'"':''} ${attrs}>${html}</button>`
const ib=(a,i,label,cl='',n=21)=>btn(a,icon(i,n),'ic '+cl,label)
const people=[
['Артём','driver','B1',0,'phone'],['Олеся','op','B1 · B5',1,'tablet'],['Денис','star','',2,'phone'],['Давид','driver','B5',3,'tg'],['Мария','op','B3',4,'pc'],['Тимур','driver','B3',5,'phone'],['Захар','driver','B3',6,'off'],['Алина','star','',7,'tg'],['Фарид','driver','B2',8,'phone'],['Планшет операторов','op','',-1,'tablet'],['Богдан','driver','B7',-1,'phone'],['София','op','B7',-1,'off'],['Никита','driver','B6',-1,'push']
].map(([name,role,district,pic,device],id)=>({name,role,district,pic,device,id,tg:device==='tg',online:['tablet','pc','phone'].includes(device),pushAvailable:device==='push'}))
const labels={star:'STAR',op:'Оператор',driver:'Водитель'}, roleIcon={star:'Star',op:'Headset',driver:'CarFront'}
const info=p=>p.id===9?'Общий планшет':(p.role==='star'?'Старший':labels[p.role])+(p.district?' · '+p.district:'')
const via=p=>({offline:'Не в сети',telegram:'Через Telegram',native:'На телефоне',forbidden:'Недоступен',online:'В приложении'+(role==='driver'?'':' · '+({phone:'телефон',tablet:'планшет',pc:'компьютер'})[p.device])})[C.route(p)]
const quickReply={star:['Перезвоню','Занят'],op:['Перезвоню','Занят','Пишите в заказ'],driver:['Перезвоню','За рулём','Я на адресе']}
const reason={timeout:'Не ответили',declined:'Отклонён',busy:'Занято',offline:'Не в сети',forbidden:'Звонок запрещён',broken:'Связь оборвалась',failed:'Звонок не прошёл',finished:'Звонок завершён',cancelled:'Вызов отменён'}
const roster=()=>role==='star'?[['AMBAR STAR',[2,7]],['Планшет',[9]],['Операторы',[1,4,11]],['Водители',[0,3,5,6,8,10,12]]]:role==='op'?[['Ваши водители',problem==='nomine'?[]:[0,3,10]],['Старшие',[2,7]],['Планшет',tablet?[]:[9]],['Операторы',[1,11]],['Водители',[5,6,8,12]]]:[['Ваш оператор',[1]],['Старшие',[2,7]],['Операторы',[4,11]],['Водители',[0,3,6,8,10,12]]]
const allowed=id=>roster().some(([_,ids])=>ids.includes(id))
const clock=C.clock
const avStyle=i=>`--x:${i%3*50}%;--y:${Math.floor(i/3)*50}%`
function districtText(p){
 const zone=p.district||''
 return /^[A-Za-zА-Яа-я0-9]{1,4}$/.test(zone)?'<span aria-hidden="true" class="districtText">'+esc(zone)+'</span>':''
}
function staffBadge(p,mode){
 const glyph=({driver:'DriverMark',op:'OperatorMark',star:'SeniorMark'})[p.role]
 if(!mode||!glyph)return ''
 return '<span aria-hidden="true" class="staffMark '+mode+' role-'+p.role+'">'+icon(glyph,18)+'</span>'
}
function avatar(p,pres=true,badge=''){
return `<span class="avatar ${p.pic>=0?'photo':'initial'}" style="${avStyle(p.pic)}">${p.pic<0?p.id===9?icon('Tablet'):p.name[0]:''}${staffBadge(p,badge)}${pres?`<i class="${C.route(p)}"></i>`:''}</span>`
}
const mark='<span class="brand">AMBAR</span>'
const peopleDays=['Сегодня','Вчера','27 декабря']
function examples(){
  return [[0,'in','timeout',0,'18:42'],[0,'in','timeout',0,'18:40'],[1,'out','answered',194,'18:26'],[2,'in','answered',47,'17:51'],[5,'out','answered',121,'16:38'],[3,'in','declined',0,'14:05'],[9,'out','cancelled',0,'21:09'],[8,'in','answered',38,'18:16'],[4,'out','answered',68,'15:22'],[7,'in','answered',162,'11:52'],[10,'out','answered',382,'10:43'],[6,'in','answered',81,'20:50']].map(([key,dir,result,duration,time],i)=>({key,dir,result,duration,time,id:'r'+i,seq:12-i,day:peopleDays[i<6?0:i<11?1:2],kind:i===3&&role!=='op'?'video':'audio'})).filter(r=>allowed(r.key))
}
let platform=window.AmbarHaptic||location.hash==='#android'?'android':'ios',tablet=0,role='star',call=C.blank(),scene='',panel='',profile=null,tab='recent',onlyMiss=false,query='',problem='',entry=false,shift=true,seq=20,book={},rows=[],favorites=[],quick,seen,selection=0,showAudio=false,endState=null,flashText='',camPending=false,errCam=false,lockscreen=false,requestShown=false,headset=false,routeName='Телефон',corner='tr',pipCorner='br',scale=1,nowCall=0,labUse=false,routeTimer,holdTimer,noticeTimer,linkTimer,ackTimer,autoTimer,cameraTimer,answerTimer,quietUntil=0,scroll={list:0,tab:0},noMotion=false
const actions={
'Разговор':{audio:'Аудиозвонок',video:'Видеозвонок',mini:'Свёрнутый · голос',pip:'Свёрнутый · видео',keys:'Сверка ключей',noKeys:'Ключи не получены',light:'Подсветка экрана',torch:'Фонарик',mine:'Моя камера',theirs:'Их камера',camerasOff:'Камеры выключены',blockedCam:'Ошибка камеры',mute:'Микрофон выключен',quiet:'Собеседник без звука',both:'Оба без звука',bad:'Плохая связь',lost:'Переподключение',route:'Куда идёт звук'},
'Телефон':{list:'Недавние',tones:'Рингтоны',contacts:'Контакты',missed:'Пропущенные',search:'Поиск',noSearch:'Ничего не найдено',fav:'Избранные',quick:'Быстрый вызов',profile:'Профиль сотрудника',entry:'Вход · новые звонки',seen:'Вход · прочитано',permissions:'Первый вход',denied:'Нет доступа к микрофону',empty:'Пустая история',nomiss:'Нет пропущенных',load:'Загрузка',outage:'Нет сети',error:'Ошибка списка',nomine:'Нет своих водителей',offshift:'Смена закрыта'},
'Вызов':{locked:'Заблокированный экран',ring:'Входящий',bareRing:'Входящий · без фото',vRing:'Входящий · видео',reply:'Быстрый ответ',dial:'Исходящий',dialVideo:'Исходящий · видео',tg:'Через Telegram',dialMini:'Исходящий · свёрнут',waiting:'Соединение',driverLock:'Камера заперта',driverAllow:'Камера разрешена',driverOn:'Включить камеру?',driverActive:'Камера водителя',request:'Запрос камеры',cameraOff:'У водителя выключена'},
'Завершение':reason}
function valid(key){
 if(key==='route'&&platform==='tg'&&!tablet)return false
 if(['quick','fav','dialVideo'].includes(key))return role==='star'
 if(['offshift','driverLock','driverAllow','driverOn'].includes(key))return role==='driver'
 if(['request','cameraOff'].includes(key))return role!=='driver'
 if(key==='nomine')return role==='op'
 if(key==='vRing')return role!=='op'
 return true
}
function act(type,value,extra={}){call=C.transition(call,{type,id:call.id,value,...extra})}
function storeBook(){
 if(!seen)return
 book[role+(tablet?'tab':'')]= {rows,favorites,quick,seen}
}
function restoreBook(){
 T.setRingtone(activeTone().id)
 let b=book[role+(tablet?'tab':'')]||{rows:examples(),favorites:[0,1,2,3],quick:1,seen:new Set()}
 ;({rows,favorites,quick,seen}=b)
}
function haptic(type='selection'){
 try{if(window.webkit?.messageHandlers?.ambarHaptic)return window.webkit.messageHandlers.ambarHaptic.postMessage(type)
 if(window.AmbarHaptic)return window.AmbarHaptic.play(type)
 if(!INLINE&&navigator.vibrate)navigator.vibrate(type==='error'?[18,35,18]:type==='selection'?6:12)}catch{}
}
function notify(text){
 const n=$('.notice');clearTimeout(noticeTimer);n.textContent=text;n.classList.toggle('up',!!text)
 noticeTimer=setTimeout(()=>n.classList.remove('up'),2400)
}
function scenes(){
 $('.roles').innerHTML=Object.entries(labels).map(([k,v])=>btn('role:'+k,v,k===role?'sel':'','',`aria-pressed="${role===k}"`)).join('')+btn('tablet',icon(tablet===2?'Tablet':'TabletSmartphone',18),tablet?'sel':'','Планшет оператора')
 $('.os').textContent=tablet?(tablet===1?'↻ 90°':'↻ 90°'):platform==='ios'?'iOS':platform==='android'?'Android':'TG'
 $('.os').setAttribute('aria-label',tablet?'Повернуть планшет':'Сменить платформу')
 $('.sound').innerHTML=icon(showAudio?'Volume2':'VolumeX',18)
 $('.sound').setAttribute('aria-label',showAudio?'Выключить звуки':'Включить звуки')
 const first=['bareRing','ring','vRing','locked','tones','route','audio','video','mini','pip','list']
 const names=Object.assign({},...Object.values(actions))
 const groups={'Быстрый доступ':Object.fromEntries(first.map(k=>[k,names[k]]))}
 for(let [key,items] of Object.entries(actions))groups[key]=Object.fromEntries(Object.entries(items).filter(([id])=>!first.includes(id)))
 $('.scenarios select').innerHTML=Object.entries(groups).map(([name,v])=>`<optgroup label="${name}">`+Object.entries(v).filter(([k])=>valid(k)).map(([k,t])=>`<option value="${k}" ${k===scene?'selected':''}>${t}</option>`).join('')+'</optgroup>').join('')
 $('.scenarios [data-a=prev]').innerHTML=icon('ChevronLeft',17)
 $('.scenarios [data-a=next]').innerHTML=icon('ChevronRight',17)
}
function markScene(next){scene=next;$('.scenarios select').value=next}

