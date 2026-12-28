function sheet(title,body,cl=''){
 return `<div class="as-shade"><div class="as-sheet ${cl}" role="dialog" aria-modal="true" aria-label="${esc(title)}">${flex('<h2>'+title+'</h2>',ib('close','x',l('Закрыть','Close'),'as-round',18))}<div class="as-scroll as-sheet-body">${body}</div></div></div>`
}
const btnMain=(id,text)=>button(id,text,'as-main')
function results(){
 const q=query.trim().toLowerCase().replace('#','')
 const matches=threads.filter(t=>!t.sample&&(t.name+' '+t.order).toLowerCase().includes(q)&&!(t.id===8&&q.length<2))
 return q.length<2?'<p>Введите хотя бы два символа.</p>':matches.length?matches.map(t=>action('enter:'+t.id,'user',esc(t.name),t.prospect?'Новый диалог':subject(t))).join(''):'<p>Нет совпадений. Проверьте имя или номер заказа.</p>'
}
function dialog(){
 const t=current(),m=visible(t).find(v=>v.id===focusId)
 const list=arr=>arr.map(r=>action(...r)).join('')
 switch(modal){
 case 'conversations':return staff()?'':sheet(l('Мои обращения','Conversations'),threads.filter(v=>clientThread(v.id)&&(!v.sample||visible(v).length)).map(v=>action('enter:'+v.id,v.order?'box':'chat',subject(v),esc(bodyText(visible(v).at(-1))),count(v.unread)+icon('right',16))).join(''))
 case 'demo':if(star())return sheet('Просмотр в STAR',list([['conversations','chat','Все чаты'],['sim:chat','user','Диалог с Мариной'],['sim:reset','history','Сбросить пример']]))
 return sheet('Сценарии макета','<p>Демо на устройстве. Сообщения и фото остаются здесь до перезагрузки.</p>'+
 list(op()?[['sim:list','headset','Очередь'],['sim:chat','chat','Диалог с Мариной'],['sim:failtg','bot','Сбой доставки в Telegram'],['sim:qerror','wifi','Очередь недоступна']]:[['sim:general','headset','Общий вопрос'],['sim:chat','chat','Диалог по заказу'],['sim:voice','mic','Анимация голосового','Без доступа к микрофону'],['sim:photos','picture','Выбор фото'],['sim:empty','edit','Первый вопрос'],['sim:neworder','box','Новый заказ'],['sim:resolved','circle','Решённый вопрос'],['sim:gate','lock','Доступ ограничен']])+
 list([['sim:incoming','mail','Входящее сообщение'],['sim:error','info','Не удалось отправить'],['sim:offline','wifi','Нет сети'],['sim:load','reset','Ошибка загрузки'],['sim:loading','clock','Загрузка истории'],['sim:reset','history','Сбросить пример']]))
 case 'call':return book.handset.html(t)
 case 'search':return sheet('Написать клиенту','<label class="as-find">'+icon('search')+'<input type="search" placeholder="Имя или номер заказа" aria-label="Имя или номер заказа"></label><div class="as-results">'+results()+'</div>')
 case 'person':return staff()?book.people.html(t):''
 case 'manage':{
   if(!staff())return ''
   const mine=t.agent===me
   const more=op()?(mine?list([['transfer','swap','Передать коллеге'],['note','doc','Заметка для команды',t.note?'Есть заметка':'Клиент её не увидит']])+(t.phase==='done'?action('reopen','reset','Возобновить'):(t.wait!=null||t.deliveryIssue||t.call?'<p>Чтобы закрыть вопрос, сначала ответьте клиенту и обработайте активные заявки.</p>':action('resolve','circle','Отметить решённым'))):action(t.agent?'take':'claim','headset',t.agent?'Принять у коллеги':'Взять обращение')):''
   return book.people.menu(t,more)
 }
 case 'take':return sheet('Принять обращение?',`<p>Сейчас отвечает ${esc(t.agent)}. После передачи вы станете ответственным.</p>`+btnMain('claim','Принять'))
 case 'transfer':return sheet('Передать коллеге',action('handover','user','Максим','Станет ответственным за этот диалог'))
 case 'note':return sheet('Заметка для команды','<p>Только для сотрудников</p><textarea class="as-memo" maxlength="1000" aria-label="Заметка для команды" placeholder="Добавить заметку">'+esc(t.note)+'</textarea>'+btnMain('saveNote','Сохранить'))
 case 'gate':return sheet(l('Доступ ограничен','Access restricted'),'<p>'+l('Если нужна помощь с доступом, напишите в бот поддержки.','For help with access, contact the support bot.')+'</p>'+action('bot','bot',l('Написать в поддержку','Contact support')))
 case 'bot':return sheet(l('Бот поддержки','Support bot'),'<p>'+l('В приложении здесь откроется отдельный чат с ботом поддержки в Telegram. В макете переход отключён.','The live app opens a separate Telegram chat with the support bot. Links are disabled in this demo.')+'</p>')
 case 'view':{
 const {images,i,caption}=viewer
 return `<div class="as-view" role="dialog" aria-modal="true" aria-label="${l('Просмотр фото','Photo viewer')}">${flex('<b>'+ (i+1)+' / '+images.length+'</b>',ib('close','x',l('Закрыть','Close'),'as-round'))}<div class="as-zoom">${pic(images[i],l('Фото','Photo')+' '+(i+1))}</div><div class="as-line">${images.length>1?ib('prev','left',l('Назад','Previous'),'as-round'):''}<p>${esc(caption)}</p>${images.length>1?ib('next','right',l('Далее','Next'),'as-round'):''}</div></div>`
 }
 default:return ''
 }
}
