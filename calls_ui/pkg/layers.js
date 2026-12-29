
const option=(a,i,t,s='',v=false)=>btn(a,icon(i,21)+`<span>${t}</span>`+(s?`<small>${s}</small>`:'')+icon(v?'Check':'ChevronRight',18),'option '+(v?'selected':''))
function openPanel(n,source){
 cancelListen();cancelAnimationFrame(waveRAF);toneDrag=null
 dismissal=null
 if(panel==='keys'&&$('.callnav .keys'))$('.callnav .keys').style.visibility=''
 const keyChange=['keys','tones'].includes(panel)||['keys','tones'].includes(n)
 panel=n
 if(keyChange)drawMeter()
 if(!n){layers.innerHTML='';layers.className='layers';stage.querySelectorAll('.compact,.session').forEach(el=>el.inert=false);bg.inert=!!(call.id&&!call.mini||endState)&&!tablet;markRead();return}
 let title='',html='',tall=false
 switch(n){
 case 'tones':return presentTone()
 case 'more':title='Телефон'
 html=(role==='star'?option('fav','Star','Избранные')+option('quick','Zap','Быстрый вызов',people[quick]?.name||'Выбрать'):'')+option('tones','Bell','Рингтоны',activeTone().name)+option('permissions','Mic','Микрофон и камера')+option('sound','Volume2','Звуки стенда',showAudio?'Вкл':'Выкл')+option('demoIncoming','PhoneIncoming','Входящий вызов','Демо');break
 case 'quick':case 'fav':case 'new':tall=true;title=n==='fav'?'Избранные':n==='quick'?'Быстрый вызов':'Новый звонок'
 html=`<div class="scrollchoices">${groupList(n==='new'?'dial':n+'pick')}</div>`+(n==='fav'?btn('doneFav','Готово','fill'):'');break
 case 'keys':
 title=call.keys?'Сверка ключей':'Ключи недоступны'
 const caption=call.e2eeActive?`<div class="keyCaption">${icon('KeyPrivacy',17)}Сквозное шифрование</div>`:''
 html=call.keys?`${caption}<div class="keydetail">${keyStrip(true)}</div><p class="keyCopy">Сверьте эмодзи и их порядок</p>`:'<p>Сверка пока недоступна</p>';break
 case 'options':title='Разговор'
 html='<div class="callContext">'+esc(call.peer.name)+' · '+esc(info(call.peer))+'</div>'+(hasDriverControl()?option('driver',call.remote?'VideoOff':'CarFront',camPending?'Отменить запрос':call.remote?'Выключить камеру водителя':'Запросить камеру водителя'):'')+option('keys',call.e2eeActive?'LockKeyhole':'ShieldQuestion','Сверка ключей',call.keys?'4 символа':'Недоступна')+(call.cam?option('flip','SwitchCamera','Сменить камеру'):'')+option('mini','Minimize2','Свернуть')+(call.link!=='ok'?option('recover','RefreshCw','Восстановить связь','Демо'):'');break
 case 'permissions':title='Микрофон и камера'
 html=option('micOK','Mic','Микрофон',problem==='denied'?'В настройках':'Разрешить')+option('camOK','Video','Камера','При включении')+'<p>В демо доступ к устройствам не запрашивается.</p>';break
 case 'driver':title='Камера водителя';html='<p>Водитель получит запрос. Видео появится после подтверждения.</p>'+btn('sendRequest',icon('Video',20)+'Отправить запрос','fill');break
 default:return openPanel('')
 }
 const previous=$('.sheet'),has=!!previous,from=source?.getBoundingClientRect()
 const heading=['keys','options','more'].includes(n)?'':`<div class="sheetTitle"><h2>${title}</h2>${n==='fav'?'':ib('dismiss','X','Закрыть','plain',19)}</div>`
 layers.innerHTML=`<div class="scrim" data-a="dismiss"></div><section role="dialog" aria-modal="true" aria-label="${title}" class="sheet ${tall?'tall':''} ${n}" ${n==='keys'?'data-a="dismiss"':''}>${heading}${html}</section>`
 layers.className='layers showing '+n+'layer'
 bg.inert=box.inert=$('.compact').inert=true
 const el=$('.sheet'),r=el.getBoundingClientRect()
 if(n==='keys'&&call.keys){keyFlight();return}
 if(from&&from.width&&!has)el.style.transformOrigin=((from.x+from.width/2-r.x)/scale)+'px '+((from.y+from.height/2-r.y)/scale)+'px'
 animate(el,[{opacity:0,transform:has?'translateX(12px)':'scale(.81)'},{opacity:1,transform:'none'}],has?200:370)
 animate($('.scrim'),[{opacity:has?1:0},{opacity:1}],220)
}

