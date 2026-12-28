const $=s=>root.querySelector(s), $$=s=>Array.from(root.querySelectorAll(s))
const ui=$('.as-ui'),stack=$('.as-stack'),over=$('.as-over'),tools=$('.as-tools')
const esc=x=>String(x??'').replace(/[&<>"']/g,q=>'&#'+q.charCodeAt(0)+';')
const me='Анна', limit=6, br=String.fromCharCode(10)
let role='client',lang='ru',page='chat',tid=1,filter='all',panel='',drawer=false,expanded=false,offline=false,broken='',modal='',query='',drafts=new Map(),book={},serial=120
let persist=()=>{},timer,focusId=0,viewer=null,origin=null,rev=0,marker=null,failNext=false,skipTap=0
const op=()=>role==='op', star=()=>role==='star',staff=()=>op()||star(), l=(ru,en)=>!staff()&&lang==='en'?en:ru
const tx=x=>Array.isArray(x)?l(...x):x||''
const dataNow=Date.now(), dateStamp=()=>Date.now()
const time=t=>new Date(t).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',hour12:false})
const day=t=>new Date(t).toLocaleDateString('ru')
const dayName=t=>day(t)===day(Date.now())?l('Сегодня','Today'):day(t)===day(new Date().setDate(new Date().getDate()-1))?l('Вчера','Yesterday'):day(t)
const button=(id,label,cl='',attr='')=>`<button type="button" class="cursor-interaction ${cl}" data-act="${id}" ${attr}>${label}</button>`
const ib=(id,name,label,cl='',n=20,attr='')=>button(id,icon(name,n),'as-icon '+cl,'aria-label="'+esc(label)+'" '+attr)
const flex=(left,right,cl='')=>`<div class="as-line ${cl}">${left}${right}</div>`
const cap=s=>`<span class="as-cap">${s}</span>`
const count=n=>n?`<span class="as-count">${n}</span>`:''
const pic=(src,alt='')=>`<img src="${src}" alt="${esc(alt)}" draggable="false">`
const action=(id,k,title,detail='',end=icon('right',16),cl='')=>button(id,icon(k,20)+`<span class="as-grow"><b>${title}</b>${detail?`<small>${detail}</small>`:''}</span>`+end,'as-option '+cl)
const snippets=[
 ['Уточню у курьера и вернусь с ответом.','I’ll check with the courier and get back to you.'],
 ['Пришлите, пожалуйста, фото позиции, которую вы получили.','Could you send a photo of the item you received?'],
 ['Спасибо за фото. Сейчас сверю с заказом.','Thanks for the photo. I’ll check it against your order.'],
 ['Удалось решить вопрос?','Has this been resolved?']
]
function msg(from,body,ago,images=[],quote=0){
 return {id:++serial,can_hide:from==='client',from,body,at:dataNow-ago*60000,images,quote,delivery:'ok',author:from==='op'?me:''}
}
function ticket(id,name,order,phase,agent,wait,messages,props={}){
 const last=messages.at(-1),cust=messages.filter(m=>m.from==='client').at(-1)
 return {id,name,order,phase,agent,wait:wait==null?null:dataNow-wait*60000,messages,lastCustomer:cust?.id,updated:last?.at||0,unread:0,channel:'Приложение',...props}
}
function seed(){
 const a=msg('client',['Добрый вечер! Вопрос по заказу.','Hi! Could I check one item in my order?'],9)
 const b=msg('op',['Здравствуйте, Марина! Слушаю вас.','Hi Marina! Of course, which one?'],8)
 const c=msg('client',['Заказала вот это шампанское. Его привезут охлаждённым?','I ordered this champagne. Will it arrive chilled?'],7,[photos[4]])
 const d=msg('op',['Да, уже охлаждаем. Передать курьеру, чтобы позвонил у входа?','Yes, it’s being chilled. Should the courier call you at the entrance?'],5,[],c.id)
 const e=msg('client',['Да, пожалуйста. Спасибо!','Yes, please. Thank you!'],4,[],d.id)
 e.history=[{body:'Да, пусть напишет, когда приедет.',at:e.at}]
 e.version=1
 e.editedAt=e.at+32000
 return [
 ticket(1,'Марина','AMB48213K7F','work',me,4,[
 msg('client',['Поможете сравнить варианты?','Can you help me compare a few options?'],1600,[photos[0],photos[2],photos[3],photos[6]]),
 msg('client',['Я смотрела ещё эти варианты.','I was also looking at these.'],1500,[photos[7],photos[1],photos[5]]),msg('op',['Помогу уточнить состав заказа.','I can help you check the order.'],1499),a,b,c,d,e,
 ...(typeof voiceExample!=='undefined'&&voiceExample?[{...msg('client','',2),voice:voiceExample}]:[])],{area:'Marina',amount:640}),
 ticket(2,'Марина','','answered',me,null,[msg('client',['Где посмотреть состав заказа?','Where can I see the items in my order?'],1560),msg('op',['Откройте карточку заказа в приложении.','Open your order in the app.'],1558)],{unread:1}),
 ticket(3,'Сергей','AMB48931M1B','new','',18,[msg('client','Здравствуйте, мы уже у подъезда. Курьер далеко?',18)],{area:'JVC',amount:430}),
 ticket(4,'Карина','','new','',11,[msg('client','Подскажите, когда закончится проверка?',11)],{channel:'Бот поддержки',access:'На проверке'}),
 ticket(5,'Тимур','','new','',7,[msg('client','Почему не получается войти в аккаунт?',7)],{channel:'Бот AMBAR',access:'Ограничен'}),
 ticket(6,'Наталья','AMB47550H8L','answered','Максим',null,[msg('client','Можно узнать время?',52),{...msg('op','Уточняю у курьера.',49),author:'Максим'}],{area:'Business Bay',amount:370}),
 ticket(7,'Игорь','','done',me,null,[msg('client','Всё получилось, спасибо!',102)]),
 ticket(8,'Марина','AMB44008P2B','done',me,null,[msg('client',['Уже получили, спасибо!','We received it, thank you.'],3100)],{area:'Marina',amount:560,past:true}),
 ticket(14,'Сергей','AMB43860T2A','done',me,null,[msg('client','Можно уточнить время доставки?',8500),msg('op','Заказ уже у курьера, он скоро позвонит.',8498)],{area:'JVC',amount:510,past:true}),
 ticket(9,'Олег К.','','new','',null,[],{prospect:true}),
 ticket(10,'Алина','','new','',null,[],{prospect:true}),
 ticket(11,'Mark S.','','new','',null,[],{prospect:true,english:true}),
 ticket(12,'Марина','','new','',null,[],{prospect:true,sample:true}),
 ticket(13,'Марина','AMB50090X2E','new','',null,[],{prospect:true,area:'JVC',amount:390,sample:true})
 ]
}
let threads=seed()
const get=id=>threads.find(t=>t.id===Number(id)),current=()=>get(tid)
const clientThread=id=>[1,2,8,12,13].includes(Number(id))
function draft(t=current(),r=role){
 const key=r+'_'+t.id
 if(!drafts.has(key))drafts.set(key,{body:'',quote:0,images:[],prepare:false,error:'',recent:[],notice:''})
 return drafts.get(key)
}
const status=t=>t.prospect?l('Начать диалог','New chat'):tx(({new:['Получено','Received'],work:['В работе','In progress'],answered:['Ответили','Replied'],done:['Решено','Resolved']})[t.phase])
const subject=t=>t.order?'#'+t.order:l('Общий вопрос','General inquiry')
const copyText=m=>m?.voice?m.voice.status==='ready'?m.voice.transcript:'':tx(m?.body)
const bodyText=m=>!m?'':m.voice?l('Голосовое сообщение','Voice message')+' · '+voiceTime(m.voice.ms):tx(m?.body)||(m?.images.length?l('Фото','Photo'):'')
const supportName=()=>l('Поддержка AMBAR','AMBAR Support')
function chatSubtitle(t){
 if(!staff())return status(t)
 const owner=op()?(t.agent===me?'У меня':t.agent||'Свободно'):t.agent
 return [owner,status(t)].filter(Boolean).join(' · ')
}
function nameOf(m,t){
 if(!staff())return m.from==='client'?l('Вы','You'):supportName()
 if(m.from!=='op')return t.name
 return op()&&m.author===me?'Вы':m.author||'Поддержка'
}
const visible=t=>t.messages.filter(m=>(m.delivery==='ok'||m.from===role)&&(staff()||m.client_hidden_at==null))
function update(t,event){
 Object.assign(t,supportTransition(t,event))
}
function elapsed(t){return Math.max(0,Math.floor((Date.now()-t)/60000))}
function mark(t,m){
 t.prospect=false
 t.updated=m.at
 if(m.from==='op'){
    if(!t.agent)t.agent=me
    update(t,{type:'reply',accepted:true,through:m.through})
    t.unread++
 }else update(t,{type:'client',id:m.id,at:m.at})
}
function toast(message){const el=$('.as-toast');clearTimeout(timer);el.textContent=message;el.classList.add('as-show');timer=setTimeout(()=>el.classList.remove('as-show'),2200)}
// Keep this inside the user gesture. Some embedded views do not expose the asynchronous clipboard.
function writeCopySelection(text,menu){
 if(typeof document.execCommand!=='function')return false
 const temp=document.createElement('textarea')
 try{
   temp.readOnly=true
   temp.inputMode='none'
   temp.value=text
   temp.style.cssText='position:absolute;top:0;left:0;width:1px;height:1px;min-height:0;padding:0;border:0;opacity:0;pointer-events:none;font-size:16px;user-select:text;-webkit-user-select:text;-webkit-touch-callout:none'
   menu.append(temp)
   temp.focus({preventScroll:true})
   temp.select()
   temp.setSelectionRange(0,text.length)
   temp.addEventListener('copy',event=>{
     if(!event.clipboardData)return
     event.clipboardData.setData('text/plain',text)
     event.preventDefault()
   },{once:true})
   return document.execCommand('copy')===true
 }finally{temp.remove()}
}
async function scopedCopy(text,menu){
 if(!text||modal!=='context'||!menu?.isConnected||menu.copyPending)return
 menu.copyPending=true
 const currentMenu=()=>modal==='context'&&menu.isConnected&&!menu.closest?.('[inert]')
 let copied=false
 try{
   if(typeof navigator.clipboard?.writeText==='function'){
     await navigator.clipboard.writeText(text)
     copied=true
   }
 }catch{}
 if(!copied&&currentMenu()){
   try{copied=writeCopySelection(text,menu)}catch{}
 }
 menu.copyPending=false
 if(!currentMenu())return
 close()
 toast(copied?l('Скопировано','Copied'):l('Не удалось скопировать','Could not copy'))
}
