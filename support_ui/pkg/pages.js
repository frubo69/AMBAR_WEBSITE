function topbar(title,sub='',left='',right='',mark=''){
 return `<header class="as-line as-header">${left}${mark}<div class="as-grow"><h2>${title}</h2>${sub?`<small>${sub}</small>`:''}</div>${right}</header>`
}
const back=()=>ib('back','left',l('Назад','Back'),'as-flat',22)
const separator=(a,n='')=>flex(`<h3>${a}</h3>`,n,'as-section')
function navigation(){
 tools.innerHTML=flex(['client','op','star'].map((k,i)=>button('role:'+k,(i<2?icon(i?'headset':'user',16):'')+['Клиент','Оператор','STAR'][i],'','aria-pressed="'+(role===k)+'"')).join(''),'','as-roles')+
 (!staff()?button('lang',lang.toUpperCase(),'as-lang','aria-label="RU / EN"'):'')+ib('demo','more','Сценарии макета','',18)
}
function blank(k,title,p,btn=''){return `<div class="as-blank"><span class="as-orb">${icon(k,31)}</span><h3>${title}</h3><p>${p}</p>${btn}</div>`}
function failure(){return blank('wifi',l('Не удалось загрузить','Couldn’t load'),l('Проверьте соединение и попробуйте ещё раз.','Check your connection and try again.'),button('retryload',l('Повторить','Try again'),'as-soft'))}
function orderBar(t){
 const line=t.order?(t.past?l('Доставлен','Delivered'):l('Собираем','Preparing')):t.channel==='Приложение'?l('В приложении','In app'):t.channel
 const more=flex(t.order?`<span>${t.area} · ${t.amount} AED</span>`:staff()?t.access||'Обращение без заказа':l('Вопрос без привязки к заказу','No order attached'),'','as-info')
 return `<div class="as-context ${expanded?'as-expanded':''}">${button('order',icon(t.order?'box':'chat',18)+`<span class="as-grow">${subject(t)}</span><span>${line}</span>`+icon('down',16),'as-order','aria-expanded="'+expanded+'"')}<div class="as-unfold" ${expanded?'':'inert'}><div>${more}</div></div></div>`
}
function quote(t,id,editing=false){
 const m=visible(t).find(v=>v.id===id)
 if(!m&&!staff()&&t.messages.some(r=>r.id===id&&r.client_hidden_at!=null))return ''
 const name=m?nameOf(m,t):l('Сообщение','Message')
 const content=(m?.images[0]?pic(m.images[0]):'')+`<span class="as-grow"><b>${esc(name)}</b><small>${m?esc(bodyText(m)):l('Сообщение недоступно','Message unavailable')}</small></span>`
 const ref=button('jump:'+id,content,'as-quote',m?'':'disabled')
 return editing?flex(ref,ib('unquote','x',l('Убрать цитату','Cancel reply'),'as-flat',17),'as-answer'):ref
}
function bubble(t,m){
 const own=star()?m.from==='op':m.from===role,fail=m.delivery==='error'
 const stamp=`<span class="as-stamp">${m.editedAt?'<span class="as-edited">'+l('изменено','edited')+'</span>':''}${time(m.at)}${own&&!star()?icon(fail?'info':m.delivery==='ok'?'yes':'clock',14):''}</span>`
 return `<article data-id="${m.id}" class="as-row ${draft(t).edit?.id===m.id?'as-editing':''} ${own?'as-own':''} ${fail?'as-failed':''}">
 <span class="as-reveal">${icon('undo',18)}</span><div class="as-bubble ${m.images.length===1?'as-single':''}">
 ${m.quote?quote(t,m.quote):''}
 ${m.images.length?`<div class="as-images as-grid-${m.images.length}">${m.images.map((src,i)=>button('view:'+m.id+':'+i,pic(src,l('Фото','Photo')+' '+(i+1)))).join('')}</div>`:''}
 ${m.voice?voiceMessage(m,stamp):button('msg:'+m.id,`<span>${esc(tx(m.body))}</span>${stamp}`,'as-body','aria-label="'+esc(bodyText(m))+' · '+time(m.at)+(m.editedAt?l(' · изменено',' · edited'):'')+'" aria-haspopup="dialog"')}
 ${audit(t,m)}${m.client_hidden_at!=null?hiddenForCustomer(m):''}
 ${fail?flex(`<span>${offline?l('Нет сети','Offline'):l('Не отправлено','Not sent')}</span>`,button('retry:'+m.id,l('Повторить','Retry'),'as-link'),'as-warning'):''}
 ${op()&&m.tg?flex('<span>Сбой в Telegram</span>',button('tg:'+m.id,'Повторить','as-link'),'as-warning'):''}
 </div>${m.delivery==='ok'&&!star()&&(!op()||t.agent===me&&t.phase!=='done')?ib('reply:'+m.id,'undo',l('Ответить','Reply')+' · '+time(m.at),'as-reply',16):''}</article>`
}
function feed(t){
 if(broken==='load')return failure()
 if(broken==='loading')return `<div class="as-skel">${[62,48,70,51,40,65].map(w=>`<i style="width:${w}%"></i>`).join('')}</div>`
 const ms=visible(t)
 if(!ms.length)return blank('headset',star()?'Сообщений пока нет':op()?'Начните диалог':t.order?l('Вопрос по заказу','Order question'):l('Чем можем помочь?','How can we help?'),star()?'':op()?'Сообщение получит '+esc(t.name)+'.':t.order?l('Номер заказа уже в чате.','We already have your order number.'):l('Напишите оператору в этом чате.','Send a message to our team here.'))
 let last=''
 return ms.map(m=>{
 const date=day(m.at),out=(last===date?'':`<div class="as-date">${dayName(m.at)}</div>`)+(marker===m.id?`<div class="as-date as-gold">${l('Новые сообщения','New messages')}</div>`:'')+bubble(t,m)
 last=date
 return out
 }).join('')+(t.phase==='done'&&!staff()?`<div class="as-rating">${t.rating?l('Спасибо за оценку','Thanks for your feedback'):l('Вопрос решён?','Did this help?')+flex(button('helped',l('Да','Yes'),'as-soft'),button('reopen',l('Нет, продолжить','No, reopen'),'as-soft'))}</div>`:'')
}
function attachmentLabel(){
 if(panel==='attach')return l('Закрыть панель фото','Close photo panel')
 if(draft().images.length||draft().prepare)return l('Открыть панель фото','Open photo panel')
 return l('Выбрать фото. Удерживайте для камеры и фото из чата','Choose photos. Hold for camera and chat photos')
}
function composer(t){
 const d=draft(t),images=d.images.length
 if(broken)return ''
 if(star())return flex(icon('lock',15),'<span>Только просмотр</span>','as-footer as-readonly')
 if(d.edit)return editComposer(d.edit)
 if(role==='client'&&book.voice?.capture)return voiceComposer(t,d)
 if(op()&&t.agent&&t.agent!==me)return flex(`<small>Ведёт ${t.agent}</small>`,button('take','Принять у коллеги','as-soft'),'as-footer')
 if(op()&&t.phase==='done'&&t.agent===me)return flex('<small>Вопрос решён</small>',button('reopen','Возобновить','as-soft'),'as-footer')
 if(op()&&!t.agent&&!t.prospect)return flex('<small>Без оператора</small>',button('claim','Взять обращение','as-main'),'as-footer')
 const max=op()?3000:1000
 const content=panel?tray(t):''
 return `<div class="as-compose ${panel==='attach'?'as-browsing':''}">
 <div class="as-aux">${d.quote?quote(t,d.quote,true):''}
 ${d.error?flex(`<span role="alert">${esc(d.error)}</span>`,ib('clearError','x',l('Скрыть','Dismiss'),'as-flat',16),'as-warning'):''}
 ${d.prepare?`<small class="as-line as-note">${l('Подготовка фото…','Preparing photos…')}</small>`:''}
 ${selectionStrip(d)}</div>
 <div class="as-compose-line as-dock">${ib('attach','plus',attachmentLabel(),'as-add',24,'aria-keyshortcuts="Shift+Enter" aria-expanded="'+(panel==='attach')+'"')}
 <div class="as-source" aria-live="polite" ${panel==='attach'?'':'inert'}>${panel==='attach'?photoLabel(d):''}</div>
 <div class="as-field"><textarea rows="1" maxlength="${max}" aria-label="${l('Сообщение','Message')}" placeholder="${images?l('Подпись к фото','Add a caption'):l('Сообщение','Message')}" enterkeyhint="enter">${esc(d.body)}</textarea><small class="as-counter"></small>
 ${op()?ib('quick','quick','Быстрые ответы','as-flat',18):''}</div>
 ${role==='client'?ib('voiceStart','mic',l('Записать голосовое до минуты','Record voice message up to a minute'),'as-record',23):''}
 ${ib('send','send',l('Отправить','Send'),'as-send',22,d.prepare||(!images&&!d.body.trim())?'disabled':'')}</div>
 <div class="as-tray ${panel?'as-open':''}"><div ${panel?'':'inert'}>${content}</div></div></div>`
}
function selectionStrip(d){
 if(!d.images.length)return ''
 return `<div class="as-strip">${d.images.map((src,i)=>`<div>${button('preview:'+i,pic(src,l('Посмотреть','Preview')+' '+(i+1)))}${ib('remove:'+i,'x',l('Убрать фото','Remove')+' '+(i+1),'as-remove',14)}</div>`).join('')}</div>`
}
function photoLabel(d){
 const n=d.images.length
 if(n){
   const stack=d.images.slice(0,3).map(src=>pic(src)).join('')
   return button('preview:0',`<span class="as-photo-stack">${stack}</span>`+l(n+' из '+limit,n+' of '+limit)+icon('right',13),'as-check-photos','aria-label="'+l('Просмотреть выбранные фото','Preview selected photos')+' · '+n+'"')
 }
 return d.recent.length?l('Вложения','Attachments'):book.imgs?.length?l('Фото из чата','Chat photos'):l('Прикрепить фото','Attach a photo')
}
function photoChoice(i,n){
 return l('Фото ','Photo ')+(i+1)+(n?l(', выбрано под номером ',', selection ')+n:'')
}
function photoSources(t,d){
 // Never inspect the photo library. Include selections even after they age out of recents.
 const pool=new Set(d.recent)
 for(let i=t.messages.length-1;i>=0&&pool.size<18;i--){
   const m=t.messages[i]
   if(m.delivery!=='ok'||!staff()&&m.client_hidden_at!=null)continue
   for(const src of m.images){
     if(pool.size>=18)break
     pool.add(src)
   }
 }
 return [...new Set([...pool,...d.images])]
}
function tray(t){
 const d=draft(t)
 const grip=button('minimize','<i></i>','as-grip','aria-label="'+l('Свернуть','Close')+'"')
 if(panel==='quick')return grip+`<div class="as-quick">${flex('<b>Быстрые ответы</b>',button('sniplang',book.en?'EN':'RU','as-soft'))}${snippets.map((pair,i)=>button('text:'+i,pair[book.en?1:0],'as-option')).join('')}</div>`
 const imgs=book.imgs=photoSources(t,d)
 const source=(key,glyph,label,caption,cls)=>imgs.length
   ?ib(key,glyph,label,'as-glass-action '+cls,26)
   :button(key,'<span class="as-glass-action">'+icon(glyph,25)+'</span>'+caption,'as-empty-action','aria-label="'+label+'"')
 const camera=source('camera','lensCam',l('Снять фото','Take a photo'),l('Камера','Camera'),'as-shoot')
 const gallery=source('gallery','library',l('Открыть галерею','Open photo library'),l('Медиатека','Photos'),'as-library')
 const cells=imgs.map((src,i)=>{
   const n=d.images.indexOf(src)+1
   return button('select:'+i,pic(src)+`<span aria-hidden="true">${n||''}</span>`,'as-cell','aria-pressed="'+!!n+'" aria-label="'+photoChoice(i,n)+'"')
 }).join('')
 const label=l('Выбор фотографий','Photo picker')
 const contents=imgs.length?`<div class="as-thumbs" data-size="${imgs.length}">${cells}</div>${grip}`:grip
 return `<div class="as-picker ${imgs.length?'':'as-no-images'}" role="group" aria-label="${label}">${contents}${camera}${gallery}</div>`
}
function chat(){
 const t=current()
 const title=staff()?esc(t.name):supportName()
 const sub=esc(chatSubtitle(t))
 const head=staff()&&book.people?book.people.header(t):topbar(title,sub,back(),star()?'<span class="as-star-tag">STAR</span>':op()?ib('manage','menu','Действия','as-soft'):ib('call','phone',l('Обратный звонок','Request a call'),'as-soft'),staff()?`<span class="as-avatar">${t.name[0]}</span>`:`<span class="as-emblem">${icon('headset',21)}</span>`)
 const info=star()?'':offline?flex(icon('wifi',16)+l('Нет сети','Offline'),button('online',l('Восстановить','Reconnect'),'as-link'),'as-warning'):t.call?flex(icon('phone',16)+l('Заказан звонок','Callback requested'),button(op()?'called':'cancelcall',op()?'Обработан':l('Отменить','Cancel'),'as-link'),'as-note'):''
 return `<section class="as-pane as-chat ${draft(t).edit?'as-in-edit':''}">${head}${orderBar(t)}${info}<div class="as-log"><div class="as-scroll as-feed" role="log" aria-label="${l('Переписка','Conversation')}">${feed(t)}</div>${button('latest',icon('moreDown',19),'as-latest','aria-label="'+l('В конец','Latest')+'" hidden')}</div>${composer(t)}</section>`
}
