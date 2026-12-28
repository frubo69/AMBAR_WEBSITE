const log=()=>$('.as-feed'),field=()=>$('.as-field textarea')
function atEnd(f){return !f||f.scrollHeight-f.scrollTop-f.clientHeight<48}
let pinned=true,feedSize
function rememberSize(f){feedSize={f,width:f.clientWidth,height:f.clientHeight}}
function trackEnd(f){
 // A keyboard resize may clamp scrollTop before ResizeObserver runs. That scroll isn't a gesture.
 if(pinned&&feedSize?.f===f&&(feedSize.height!==f.clientHeight||feedSize.width!==f.clientWidth)){
   latest()
   return
 }
 pinned=atEnd(f)
 if(pinned)rememberSize(f)
}
const anchorResize=window.ResizeObserver?new ResizeObserver(()=>{if(pinned&&log())latest()}):null
function latest(){
 pinned=true
 const f=log()
 if(!f)return
 rememberSize(f)
 f.scrollTop=f.scrollHeight
 const b=$('.as-latest')
 if(b)b.hidden=true
}
function updateField(){
 const el=field()
 if(!el)return
 const d=draft(),remain=el.maxLength-el.value.length,follow=atEnd(log())
 el.style.height='auto'
 el.style.height=Math.min(102,el.scrollHeight)+'px'
 $('.as-counter').textContent=remain<100?remain:''
 const mic=$('.as-record')
 if(mic)mic.disabled=!!d.prepare
 $('.as-send').disabled=d.edit?(!el.value.trim()&&!d.edit.photo)||el.value.trim()===d.edit.original.trim():d.prepare||(!d.images.length&&!el.value.trim())
 if(follow)latest()
}
// Demo adapter only. In STAR, use createStarSource with ownerApi.ownerFetch.
function starExamples(){
 if(!star())return []
 return threads.flatMap(t=>{
   const m=t.messages.filter(v=>v.delivery==='ok').at(-1)
   if(!m)return []
   return [{id:t.id,name:t.name,order:t.order,agent:t.agent||null,wait:t.phase==='done'?null:t.wait,username:demoContacts.model(t).profile?.username||'',
     updated:m.at,preview:(m.client_hidden_at!=null?'Удалено у клиента · ':'')+bodyText(m),author:m.from}]
 })
}
function renderStar(split,opts){
 const inbox=book.starInbox??=createStarInbox({timeZone:Intl.DateTimeFormat().resolvedOptions().timeZone})
 const list=page==='inbox'
 if(list||split)inbox.mount(stack,starExamples(),split?tid:null)
 else inbox.unmount()
 if(list)stack.querySelector('.as-chat')?.remove()
 else if(split){
   stack.querySelector('.as-chat')?.remove()
   stack.insertAdjacentHTML('beforeend',chat())
 }else stack.innerHTML=chat()
 if(opts.enter){
   inbox.slide(stack.lastElementChild,list,split)
   if(list&&opts.returning)inbox.focus(tid)
   if(!list&&!split&&opts.returning)stack.querySelector('.as-header [data-act="back"]')?.focus({preventScroll:true})
 }
}
function paint(opts={}){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove())
 const hiddenStatus=$('.as-hidden-status')
 if(hiddenStatus)hiddenStatus.textContent=''
 anchorResize?.disconnect()
 const f=log(),end=atEnd(f),position=f?.scrollTop,scroll=$('.as-tickets')?.scrollTop||0
 const hold=field()&&document.activeElement===field(),start=field()?.selectionStart,stop=field()?.selectionEnd
 const pickerScroll=panel==='attach'&&!opts.enter?$('.as-thumbs')?.scrollTop:null
 if(star()&&page==='inbox'&&wide()){page='chat';book.starAuto=true}
 const both=staff()&&page==='chat'&&wide()
 ui.classList.toggle('as-star-mode',star())
 ui.classList.toggle('as-split',both)
 ui.lang=staff()?'ru':lang
 navigation()
 if(star())renderStar(both,opts)
 else if((both||page==='queue')&&$('.as-queue')){
   $('.as-chat')?.remove()
   if(both)stack.insertAdjacentHTML('beforeend',chat())
   refreshQueue()
 }else stack.innerHTML=((both||page==='queue'?queue():'')+(page==='chat'?chat():''))
 if($('.as-tickets'))$('.as-tickets').scrollTop=scroll
 if(pickerScroll!=null&&$('.as-thumbs'))$('.as-thumbs').scrollTop=pickerScroll
 if(opts.enter&&!star())stack.lastElementChild.classList.add('as-enter')
 if(log()){
 updateField()
 if(hold&&field()&&opts.focus!==false){field().focus({preventScroll:true});field().setSelectionRange(start,stop)}
 if(end||opts.bottom)latest()
 else{log().scrollTop=position;$('.as-latest').hidden=atEnd(log())}
 pinned=atEnd(log())
 anchorResize?.observe(log())
 if(opts.sent)$$('.as-row').at(-1)?.classList.add('as-enter')
 }
}
let lastWide=null
const wide=()=>$('.as-stage').clientWidth>=715
const measure=()=>{
 const next=wide()
 if(next===lastWide)return
 lastWide=next
 if(star()&&book.starAuto&&!next&&!modal&&!expanded&&!auditId&&!book.voice?.playing){book.starAuto=false;page='inbox'}
 if(star()||op()&&page==='chat')paint()
}
function refresh(options={}){
 const node=$('.as-compose')
 if(!node)return
 const end=atEnd(log()),old=field(),focus=old&&document.activeElement===old,start=old?.selectionStart
 const kept=panel==='attach'&&$('.as-tray.as-open .as-thumbs')
 if(kept&&options.pick&&old){
   // Keep the scroller, focused button and animated + mounted across selections.
   const d=draft()
   for(const [i,cell] of $$('.as-thumbs .as-cell').entries()){
     const n=d.images.indexOf(book.imgs[i])+1
     cell.setAttribute('aria-pressed',String(!!n))
     cell.setAttribute('aria-label',photoChoice(i,n))
     cell.querySelector('span').textContent=n||''
   }
   $('.as-source').innerHTML=photoLabel(d)
   old.placeholder=d.images.length?l('Подпись к фото','Add a caption'):l('Сообщение','Message')
   $('.as-aux .as-warning')?.remove()
   $('.as-strip')?.remove()
   $('.as-aux').insertAdjacentHTML('beforeend',selectionStrip(d))
   updateField()
   return
 }
 const startPos=options.newPhotos?0:kept?.scrollTop||0
 node.outerHTML=composer(current())
 if(kept&&$('.as-thumbs'))$('.as-thumbs').scrollTop=startPos
 updateField()
 if(end)latest()
 if(field()&&(options.focus||focus&&!panel)){field().focus({preventScroll:true});field().setSelectionRange(options.focus?field().value.length:start,options.focus?field().value.length:start)}
}
function close(restoreFocus=true,animate=restoreFocus){
 if(modal==='person'||modal==='manage'){
   if(animate)return book.people.motion(()=>close(restoreFocus,false))
   book.people.reset()
 }
 if(modal==='view'&&animate)return book.photoFlight.close(()=>close(restoreFocus,false))
 book.photoFlight?.reset()
 if(modal==='call'&&book.handset){
   if(animate)return book.handset.close(()=>close(restoreFocus,false))
   book.handset.reset()
 }
 if(animate&&modal==='context')dismissLift()
 releaseContext()
 modal='';stack.inert=false;over.replaceChildren();viewer=null
 if(restoreFocus&&origin?.isConnected)origin.focus({preventScroll:true})
 origin=null
}
function show(id){
 if(id==='conversations'&&star()){
   close(false,false)
   if(wide()){book.starInbox?.clear(true);return}
   if(page!=='inbox')enter(tid,'inbox')
   return
 }
 const fromMenu=modal==='manage'&&id==='person'
 if((id==='person'||id==='manage')&&(!staff()||page!=='chat'))return
 if(modal==='person'||modal==='manage')book.people.reset()
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 if(modal==='call'||(modal==='view'&&id!=='view'))close(false)
 book.voice?.pause()
 if(book.voice?.capture?.ctrl)return toast(l('Сначала остановите запись','Stop recording first'))
 if(modal==='context')close(false)
 if(!modal)origin=document.activeElement
 modal=id
 if(id==='call')origin=stack.querySelector('.as-header [data-act="call"]')
 if((id==='person'||id==='manage')&&!fromMenu)origin=stack.querySelector(id==='person'?'.as-chat .as-id-trigger':'.as-chat [data-act="manage"]')
 stack.inert=true;over.innerHTML=dialog()
 if(id==='person'||id==='manage'){
   if(!over.firstElementChild)return close(true,false)
   book.people.motion(null,fromMenu)
   book.people.hydrate()
 }
 if(id==='call')book.handset?.open()
 const input=$('.as-find input,.as-memo')
 ;(input||$(' .as-over button'))?.focus({preventScroll:true})
}
function enter(id,p='chat'){
 const returning=star()&&!!book.starInbox&&!!ui?.classList?.contains('as-star-mode')
 book.starAuto=false
 book.voice?.leave()
 clearPhotoRequest()
 close(false);auditId=null;tid=Number(id);page=p;broken='';panel='';expanded=false;marker=null;book.en=!!current().english
 if(page==='chat'){
 const t=current()
 if(op())update(t,{type:'open'})
 else if(!star()){if(t.unread)marker=visible(t).filter(m=>m.from==='op').at(-t.unread)?.id;t.unread=0}
 }
 paint({bottom:true,enter:true,focus:false,returning})
}
function goBack(){
 if(modal)return close()
 if(book.voice?.capture){
   const c=book.voice.capture
   if(c.wait)return book.voice.discard()
   if(c.ctrl)return c.ctrl.stop()
   return toast(l('Отправьте или удалите запись','Send or discard the recording'))
 }
 if(auditId)return setAudit(auditId)
 if(draft().edit)return endEdit()
 if(panel)return toggle('')
 if(expanded)return fold()
 if(star())return page==='chat'&&!wide()?enter(tid,'inbox'):book.starInbox?.back()
 if(op())return enter(tid,'queue')
 show('conversations')
}
function fold(){
 expanded=!expanded
 const ctx=$('.as-context')
 ctx.classList.toggle('as-expanded',expanded)
 ctx.querySelector('button').setAttribute('aria-expanded',expanded)
 ctx.querySelector('.as-unfold').inert=!expanded
}
function toggle(kind){
 const p=panel===kind?'':kind
 const trayEl=$('.as-tray')
 if(!trayEl)return
 if(p!=='attach'&&!book.target?.processing)clearPhotoRequest()
 panel=p
 if(p){
 pinned=atEnd(log())
 field()?.blur()
 trayEl.firstElementChild.innerHTML=tray(current())
 trayEl.querySelector('.as-picker')?.classList.add('as-revealing')
 trayEl.firstElementChild.removeAttribute('inert')
 }else trayEl.firstElementChild.setAttribute('inert','')
 const add=$('.as-add'),source=$('.as-source')
 const browse=p==='attach'
 $('.as-compose').classList.toggle('as-browsing',browse)
 source.inert=!browse
 if(browse)source.innerHTML=photoLabel(draft())
 trayEl.classList.toggle('as-open',!!p)
 if(!p&&trayEl.contains(document.activeElement))add.focus({preventScroll:true})
 add.setAttribute('aria-expanded',String(p==='attach'))
 add.setAttribute('aria-label',attachmentLabel())
}
function canAttach(t,d){
 return page==='chat'&&!broken&&!d.edit&&(role==='client'||
   (op()&&t.phase!=='done'&&(t.agent===me||(!t.agent&&t.prospect))))
}
function clearPhotoRequest(){
 if(book.target?.processing)book.target.d.prepare=false
 book.target=null
}
// Only a direct gesture may open the OS dialog. Restoring/toggling a tray never does.
function pickFromDevice(kind,t,d){
 if(!canAttach(t,d)||panel!=='attach'||d.prepare)return
 if(d.images.length>=limit)return toast(l('До 6 фото за раз','Up to 6 photos'))
 const previous=$(kind==='gallery'?'.as-files':'.as-camera')
 if(!previous)return
 // A delayed event from a prior chooser must never satisfy a newer request.
 const input=previous.cloneNode(false)
 previous.replaceWith(input)
 const req=book.target={input,d,t,role,rev}
 try{input.click()}catch{
   if(book.target===req)clearPhotoRequest()
   toast(l('Не удалось открыть выбор фото','Could not open photo picker'))
 }
}
function cancelPhotoChoice(e){
 if(book.target&&e.target===book.target.input&&!book.target.processing)clearPhotoRequest()
}
async function receivePhotos(e){
 const req=book.target
 if(!req||e.target!==req.input||req.processing){
   if(e.target.matches?.('.as-files,.as-camera'))e.target.value=''
   return
 }
 const batch=Array.from(req.input.files||[])
 req.input.value=''
 const {d,t}=req
 const currentRequest=()=>book.target===req&&req.rev===rev&&req.role===role&&t===current()&&d===draft(t)&&canAttach(t,d)
 if(!batch.length||panel!=='attach'||!currentRequest())return clearPhotoRequest()
 req.processing=true
 d.prepare=true;d.error=''
 const added=[]
 let issue=''
 try{
   refresh()
   for(const file of batch){
     if(!currentRequest())return
     if(d.images.length+added.length>=limit){issue=l('Добавлено 6 фото. Остальные отправьте отдельно.','6 photos added. Send the rest separately.');break}
     try{
       const p=await prepareSupportPhoto(file)
       if(!d.images.includes(p.src)&&!added.includes(p.src))added.push(p.src)
     }catch(err){
       issue=err.message==='size'?l('Фото слишком большое. Выберите другое.','Photo too large. Choose another.'):err.message==='format'?l('Формат не поддерживается. Выберите фото.','Unsupported file. Choose a photo.'):l('Не удалось открыть фото. Попробуйте другое.','Could not open photo. Try another.')
     }
   }
   if(!currentRequest())return
   d.images.push(...added)
   d.recent=[...new Set([...added,...d.recent])].slice(0,limit)
   d.error=issue
 }finally{
   if(book.target===req){
     const updateView=currentRequest()
     clearPhotoRequest()
     if(updateView)refresh({newPhotos:added.length>0})
   }
 }
}
function scrollToMsg(id){
 const row=$('.as-row[data-id="'+id+'"]')
 if(!row)return toast(l('Сообщение недоступно','Message unavailable'))
 const f=log()
 f.scrollTo({top:f.scrollTop+row.getBoundingClientRect().top-f.getBoundingClientRect().top-(f.clientHeight-row.offsetHeight)/2,behavior:lowMotion()?'instant':'smooth'})
 row.classList.remove('as-lit')
 requestAnimationFrame(()=>requestAnimationFrame(()=>row.classList.add('as-lit')))
}
function reply(id){
 if(book.voice?.capture)return toast(l('Сначала завершите запись','Finish recording first'))
 const t=current()
 if(star()||draft(t).edit)return
 if(!field())return toast(t.phase==='done'?'Сначала возобновите обращение':'Сначала возьмите обращение')
 if(!visible(t).some(m=>m.id===id&&m.delivery==='ok'))return
 const from=(over.querySelector('.as-lift')||findRow(id)?.querySelector('.as-bubble'))?.getBoundingClientRect()
 close(false,true);draft().quote=id;panel='';refresh({focus:true})
 flyReply(from)
}
function addDraft(text){
 const d=draft(),max=op()?3000:1000
 if(d.body.length+text.length+(d.body?1:0)>max)return toast(l('Недостаточно места в сообщении','Message too long'))
 d.body+=(d.body?br:'')+text
}
function attempt(m,t){
 if(m.delivery==='pending')return
 m.delivery='pending'
 if(m.from==='op'&&!('through' in m))m.through=t.lastCustomer
 const fail=offline||failNext;failNext=false
 const scope=rev
 setTimeout(()=>{
 if(rev!==scope||!t.messages.includes(m))return
 m.delivery=(fail||offline)?'error':'ok'
 if(m.delivery==='ok'){
   mark(t,m)
   if(m.voice?.example&&m.voice.status==='pending')demoTranscriptReady(t,m)
 }
 if(t.id===tid&&page==='chat'&&role===m.from&&log()&&!broken){
 const target=$('.as-row[data-id="'+m.id+'"]')
 if(target){
   const follow=atEnd(log())
   target.outerHTML=bubble(t,m)
   if(m.delivery==='ok')$('.as-row[data-id="'+m.id+'"] .as-stamp svg')?.classList.add('as-accepted')
   if(follow)latest()
 }
 const header=$('.as-chat .as-header small')
 if(header)header.textContent=chatSubtitle(t)
 if(!op()&&t.phase!=='done')$('.as-rating')?.remove()
 refreshQueue()
 }else if(page==='queue')refreshQueue()
 else if(t.id===tid)paint()
 else refreshQueue()
 },560)
}
function send(){
 const t=current(),d=draft(t)
 if(star())return
 if(d.edit)return saveEdit()
 if(!field()||d.prepare||(!d.body.trim()&&!d.images.length))return
 if(op()&&t.phase==='done'){toast('Сначала возобновите обращение');return}
 const inline=!panel&&!d.images.length&&log()&&$('.as-compose .as-aux')
 const start=inline&&book.sendFlow?.before()
 const m={...msg(role,d.body.trim(),0,d.images.slice(),d.quote),at:dateStamp(),delivery:'draft'}
 d.body='';d.images=[];d.error='';d.quote=0;panel='';marker=null
 t.messages.push(m);attempt(m,t)
 const keep=document.activeElement===field()
 field().value=''
 if(!inline)return paint({bottom:true,sent:true,focus:keep})
 // Append just this row. Keep the text input, selection handlers and software keyboard mounted.
 const f=log(),prev=visible(t).at(-2),rating=f.querySelector('.as-rating')
 f.querySelector('.as-blank')?.remove()
 f.querySelector('.as-date.as-gold')?.remove()
 const date=(!prev||day(prev.at)!==day(m.at))?'<div class="as-date">'+dayName(m.at)+'</div>':''
 ;(rating||f).insertAdjacentHTML(rating?'beforebegin':'beforeend',date+bubble(t,m))
 inline.replaceChildren()
 updateField()
 latest()
 book.sendFlow?.after(start,findRow(m.id))
}
function simulate(v){
 close()
 if(v==='reset'){book.starInbox?.reset();book.voice?.reset();rev++;threads=seed();drafts.clear();filter='all';lang='ru';offline=false;role='client';return enter(1)}
 offline=v==='offline'
 if(v==='general')return enter(2)
 if(v==='gate')return show('gate')
 if(v==='list'||v==='qerror'){enter(1,'queue');if(v==='qerror'){broken='queue';paint()}return}
 if(v==='incoming'){
 const t=current()
 const m={...msg(op()?'client':'op',op()?'Подскажите, есть новости?':['Уже проверили. Остались вопросы?','We’ve checked. Anything else?'],0),at:dateStamp(),through:t.lastCustomer}
 t.messages.push(m);mark(t,m)
 const follow=atEnd(log())
 if(page==='chat'&&!staff()&&follow)t.unread=0
 paint({sent:true})
 if(!follow&&$('.as-latest')){$('.as-latest').hidden=false;$('.as-latest').innerHTML=icon('moreDown')+l('Новое','New')}

 return
 }
 enter(({empty:12,neworder:13,resolved:8})[v]||1)
 const t=current()
 if(v==='load'||v==='loading'){broken=v;paint();if(v==='loading')setTimeout(()=>{if(broken==='loading'){broken='';paint({bottom:true})}},1500);return}
 if(v==='voice')return demoVoiceDraft()
 if(v==='photos')return toggle('attach')
 if(v==='error'||v==='failtg'){
 const tg=v==='failtg'
 const m={...msg(role,op()?'Сейчас уточню у курьера.':['Подскажите время доставки','What’s the delivery time?'],0),at:dateStamp(),delivery:tg?'ok':'error',tg,through:t.lastCustomer}
 t.messages.push(m)
 if(tg){mark(t,m);t.deliveryIssue=true}
 paint({bottom:true})
 }
}
function act(key){
 const [k,arg,j]=key.split(':'),id=Number(arg),t=current(),d=draft(),m=visible(t).find(v=>v.id===id)
 if(k.startsWith('voice'))return voiceAction(k,id,t,d,m)
 if(book.voice?.capture?.demo&&['role','demo','back','conversations'].includes(k))book.voice.discard()
 if(book.voice?.capture&&!['back','unquote','jump','lang','latest','close','online'].includes(k)){
   if(book.voice.capture.ctrl)return toast(l('Сначала остановите запись','Stop recording first'))
   if(!['view','next','prev','msg','copy'].includes(k))return toast(l('Отправьте или удалите запись','Send or discard the recording'))
 }
 switch(k){
 case 'role':
   if(role!==arg){
     const old=tid
     ui.querySelectorAll(':scope > .as-curtain').forEach(el=>el.remove())
     book.starInbox?.reset()
     if(arg==='star')return demoStar()
     role=arg
     enter(staff()||clientThread(old)?old:1,op()&&!wide()?'queue':'chat')
   }
   break
 case 'starFilter':if(star())book.starInbox.select(arg);break
 case 'starClear':case 'starReset':if(star())book.starInbox.clear(k==='starReset');break
 case 'starRow':
   if(star()&&get(id)?.messages.some(v=>v.delivery==='ok')){
     if(page==='chat'&&id===tid){book.starAuto=false;return}
     haptic('select');enter(id)
   }
   break
 case 'lang':lang=lang==='ru'?'en':'ru';paint();break
 case 'demo':show('demo');break
 case 'sim':simulate(arg);break
 case 'enter':enter(id);break
 case 'back':goBack();break
 case 'conversations':show('conversations');break
 case 'close':close();break
 case 'order':fold();break
 case 'person':case 'pTelegram':case 'pCopy':case 'pOrder':case 'pOrderCopy':case 'pChat':case 'pTab':
   return book.people.act(k,id)
 case 'bot':case 'manage':case 'take':case 'transfer':case 'note':show(k);break
 case 'call':if(role==='client'){haptic('light');show('call')}break
 case 'request':case 'cancelcall':case 'called':
 if(offline)return toast(l('Нет сети','Offline'))
 if(k==='called'&&t.agent!==me)return toast('Сначала возьмите обращение')
 if(k==='called'?!op():role!=='client')return
 t.call=k==='request'
 if(t.call){t.prospect=false;if(t.phase==='done')t.phase=t.agent?'work':'new'}
 if(modal==='call'&&book.handset){
   haptic('success')
   return book.handset.close(()=>{
     close(false)
     paint({focus:false})
     const trigger=stack.querySelector('.as-header [data-act="call"]')
     trigger?.focus({preventScroll:true})
     const status=stack.querySelector('.as-chat>.as-note')
     if(status?.animate&&!lowMotion())status.animate([{opacity:0,transform:'translateY(-7px)'},{opacity:1,transform:'none'}],{duration:270,easing:'cubic-bezier(.23,.78,.28,1)'})
   })
 }
 close(false);paint({focus:false});break
 case 'attach':case 'photoPanel':{
 if(!canAttach(t,d))return
 const opening=panel!=='attach'
 if(opening)haptic('light')
 toggle('attach')
 if(opening&&k==='attach'&&!d.images.length&&!d.prepare)pickFromDevice('gallery',t,d)
 break}
 case 'quick':if(panel!==k)haptic('light');toggle(k);break
 case 'minimize':toggle('');break
 case 'sniplang':book.en=!book.en;refresh();break
 case 'text':addDraft(snippets[id][book.en?1:0]);panel='';refresh({focus:true});break
 case 'gallery':case 'camera':pickFromDevice(k,t,d);break
 case 'select':{
 if(panel!=='attach'||d.prepare||!book.imgs?.[id])return
 const src=book.imgs[id],i=d.images.indexOf(src)
 if(i>=0)d.images.splice(i,1)
 else if(d.images.length>=limit)return toast(l('До 6 фото за раз','Up to 6 photos'))
 else if(src)d.images.push(src)
 haptic('select');d.error='';refresh({pick:true});break}
 case 'remove':haptic('select');d.images.splice(id,1);d.error='';refresh();break
 case 'clearError':d.error='';refresh();break
 case 'view':case 'preview':{
 if(k==='view'&&!m)return
 const images=k==='preview'?d.images:m.images,i=k==='preview'?id:Number(j)
 if(!Number.isInteger(i)||!images?.[i])return
 viewer={images,i,caption:k==='preview'?d.body:tx(m.body)}
 show('view')
 if(modal==='view')book.photoFlight.open(key)
 break}
 case 'prev':case 'next':book.photoFlight.step(k==='prev'?-1:1);break
 case 'msg':openContext(id);break
 case 'hideAsk':confirmHide(t,m);break
 case 'hideNow':removeFromChat(t,m);break
 case 'change':beginEdit(id);break
 case 'cancelEdit':endEdit();break
 case 'saveEdit':saveEdit();break
 case 'versions':setAudit(id);break
 case 'copy':scopedCopy(copyText(visible(t).find(v=>v.id===focusId)),over.querySelector('.as-popmenu'));break
 case 'reply':reply(id);break
 case 'unquote':ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove());d.quote=0;refresh();break
 case 'jump':if(panel)toggle('');scrollToMsg(id);break
 case 'latest':latest();break
 case 'online':offline=false;if(d.edit)d.edit.issue='';paint();break
 case 'retryload':broken='';paint({bottom:true});break
 case 'retry':if(m?.delivery==='error'){close();attempt(m,t);paint()}break
 case 'tg':if(m?.tg&&!offline){m.tg=false;t.deliveryIssue=t.messages.some(x=>x.tg);paint();toast('Повтор принят Telegram')}else if(offline)toast('Нет сети');break
 case 'discard':if(m?.delivery==='error'){if(m.voice)book.voice.release(m.voice);t.messages=t.messages.filter(v=>v!==m);close();paint()}break
 case 'send':send();break
 case 'filter':switchQueueFilter(arg);break
 case 'search':query='';show('search');break
 case 'saveNote':t.note=$('.as-memo').value.trim();close();toast('Заметка сохранена для команды');break
 case 'claim':case 'handover':case 'resolve':case 'reopen':case 'helped':
 if(offline)return toast(l('Нет сети','Offline'))
 if(k==='claim'||k==='handover')update(t,{type:'claim',agent:k==='claim'?me:'Максим'})
 if(k==='resolve')update(t,{type:'resolve',through:t.lastCustomer})
 if(k==='helped')t.rating=true
 if(k==='reopen'){t.rating=false;if(op())t.phase='work';else{
 const n={...msg('client',['Мне ещё нужна помощь.','I still need help.'],0),at:dateStamp()};t.messages.push(n);mark(t,n)
 }}
 close(modal!=='manage');paint({bottom:true});break
 }
}
root.addEventListener('click',e=>{
 if(Date.now()<skipTap&&(e.detail||e.target.closest('.as-add'))&&!e.target.closest('.as-popmenu'))return
 if(e.target.closest('.as-edited')&&staff()){
  const mid=e.target.closest('.as-row')?.dataset.id
  if(mid)return setAudit(+mid)
 }
 if(e.target.closest('.as-vanishing'))return
 if(e.target.classList.contains('as-curtain'))return close()
 if(e.target.classList.contains('as-shade'))return close()
 const b=e.target.closest('[data-act]')
 if(!b||b.disabled)return
 if(e.detail&&b.classList.contains('as-body')&&!e.target.closest('.as-stamp'))return
 act(b.dataset.act);persist()
})
root.addEventListener('input',e=>{
 if(star()&&e.target.matches('.as-star-search input'))return book.starInbox.search(e.target.value)
 if(e.target.matches('.as-vrange'))return voiceSeek(e.target)
 if(e.target===field()){const d=draft();if(d.edit)d.edit.text=e.target.value;else d.body=e.target.value;updateField()}
 if(e.target.matches('.as-find input')){query=e.target.value;$('.as-results').innerHTML=results()}
})
root.addEventListener('focusin',e=>{if(e.target===field()&&panel)toggle('')})
root.addEventListener('keydown',e=>{
 if(star()&&e.key==='Enter'&&!e.isComposing&&e.target.matches('.as-star-search input')){e.preventDefault();e.target.blur();return}
 if(e.key==='Enter'&&e.shiftKey&&e.target.closest('.as-add')){
   e.preventDefault()
   if(!e.repeat){act('photoPanel');persist()}
   return
 }
 if(e.key==='Tab'&&modal){
 const nodes=Array.from(over.querySelectorAll('button:not(:disabled),textarea:not([hidden]),input')).filter(node=>!node.closest('[inert]')).filter(el=>!el.closest('[inert]'))
 if(nodes.length&&document.activeElement===nodes[e.shiftKey?0:nodes.length-1]){e.preventDefault();nodes[e.shiftKey?nodes.length-1:0].focus()}
 }
 if(e.key==='Escape'){e.preventDefault();goBack();persist()}
 if(e.target===field()&&e.key==='Enter'&&!e.isComposing&&(e.ctrlKey||e.metaKey)){e.preventDefault();send()}
})
root.addEventListener('scroll',e=>{
 if(e.target!==log()||!log())return
 const f=log()
 if(gesture?.row&&!gesture.stopped)finishGesture(true)
 trackEnd(f)
 if(pinned&&!staff())current().unread=0
 $('.as-latest').hidden=pinned
 if(pinned)$('.as-latest').innerHTML=icon('moreDown',19)
},true)
root.addEventListener('cancel',cancelPhotoChoice,true)
root.addEventListener('change',receivePhotos)
const lowMotion=()=>window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
let gesture=null
function finishGesture(cancel=false){
 const g=gesture
 if(!g)return
 gesture=null;clearTimeout(g.hold)
 if(g.type==='plus'){
   if(g.stopped||cancel)skipTap=Date.now()+420
   return
 }
 if(g.node){g.node.style.transform='';g.node.classList.remove('as-drag');g.row?.classList.remove('as-ready')}
 if(g.stopped){skipTap=Date.now()+360;return}
 if(cancel)return
 if(g.dist>10)skipTap=Date.now()+300
 if(g.type==='row'&&g.dist>=48&&g.canReply)reply(+g.row.dataset.id)
 if(g.type==='tray'&&g.dist>=36){toggle('');persist()}
 if(g.type==='photo'&&Math.abs(g.dx)>46)act(g.dx>0?'prev':'next')
}
root.addEventListener('pointerdown',e=>{
 if(gesture){finishGesture(true);return}
 if(!e.isPrimary||e.button!==0)return
 skipTap=0
 if(e.pointerType==='mouse'&&e.target.closest('.as-send,.as-reply,.as-answer button'))e.preventDefault()
 if(e.pointerType==='touch'&&e.target.closest('.as-send')&&document.activeElement===field())e.preventDefault()
 const plus=e.target.closest('.as-add')
 if(plus&&panel!=='attach'){
   const g=gesture={type:'plus',x:e.clientX,y:e.clientY}
   g.hold=setTimeout(()=>{
     if(gesture!==g||!plus.isConnected||panel==='attach')return
     g.stopped=true;skipTap=Date.now()+420
     act('photoPanel');persist()
   },410)
   return
 }
 const row=e.target.closest('.as-row'),tray=e.target.closest('.as-grip'),photo=e.target.closest('.as-zoom')
 if(!row&&!tray&&!photo||photo?.classList.contains('as-big'))return
 if(row&&(!e.target.closest('.as-bubble')||e.target.closest('.as-audit,.as-warning,.as-vplay,.as-vrange,.as-vspeed,.as-run-demo,.as-trans-toggle')))return
 const node=tray?$('.as-tray'):row?.querySelector('.as-bubble')
 if(tray)tray.setPointerCapture?.(e.pointerId)
 const g=gesture={canReply:!!row?.querySelector('.as-reply')&&!!field()&&!draft().edit,type:row?'row':tray?'tray':'photo',row,node,x:e.clientX,y:e.clientY,dist:0,dx:0,dir:row?.classList.contains('as-own')?-1:1}
 if(row)g.hold=setTimeout(()=>{if(gesture===g&&g.dist<5&&row.isConnected){g.stopped=true;skipTap=Date.now()+420;act('msg:'+row.dataset.id)}},410)
})
root.addEventListener('pointermove',e=>{
 const g=gesture
 if(!g||g.stopped)return
 const dx=g.dx=e.clientX-g.x,dy=e.clientY-g.y
 if(Math.abs(dx)+Math.abs(dy)<7)return
 if(g.type==='plus'){clearTimeout(g.hold);g.stopped=true;return}
 clearTimeout(g.hold)
 if(g.type!=='tray'&&Math.abs(dy)>Math.abs(dx)){finishGesture(true);return}
 g.dist=Math.max(0,g.type==='tray'?dy:dx*g.dir)
 if(g.type==='photo')g.dist=Math.abs(dx)
 if(!g.node||g.type==='row'&&!g.canReply)return
 if(g.type==='row'&&g.dist>=48&&!g.crossed){g.crossed=true;haptic('select')}
 if(g.type==='row'&&g.dist>8&&e.target.setPointerCapture&&!e.target.hasPointerCapture(e.pointerId))e.target.setPointerCapture(e.pointerId)
 g.node.classList.add('as-drag')
 g.node.style.transform=g.type==='tray'?'translateY('+g.dist+'px)':'translateX('+g.dir*Math.min(64,g.dist*.85)+'px)'
 g.row?.classList.toggle('as-ready',g.dist>=48)
})
window.addEventListener('pointerup',()=>finishGesture())
window.addEventListener('pointercancel',()=>finishGesture(true))
root.addEventListener('contextmenu',e=>{if(e.target.closest('.as-add'))return e.preventDefault();const r=e.target.closest('.as-row');if(r||modal==='context'){e.preventDefault();if(modal||!r)return;finishGesture(true);act('msg:'+r.dataset.id)}})
root.addEventListener('dblclick',e=>{const el=e.target.closest('.as-zoom');if(el){if(book.photoFlight.settle()===false)return;el.classList.toggle('as-big');el.scrollLeft=(el.scrollWidth-el.clientWidth)/2;el.scrollTop=(el.scrollHeight-el.clientHeight)/2}})
// The page starts without a tray or any automatic OS prompt.
paint({bottom:true})
if(window.location?.hash==='#voice')demoVoiceDraft()
function demoProfile(open=true){
 role='op'
 enter(3)
 stack.querySelector('.as-chat')?.classList.remove('as-enter')
 if(open)show('person')
}
function demoStar(){
 role='star'
 const rows=starExamples().sort((a,b)=>b.updated-a.updated)
 enter(rows[0]?.id||1,'inbox')
}
if(['#profile','#sergey'].includes(window.location?.hash))demoProfile(window.location.hash==='#profile')
if(window.location?.hash==='#star'||(!window.location?.hash&&document.body?.hasAttribute('data-star-demo')))demoStar()
if(window.ResizeObserver){
 new ResizeObserver(measure).observe(ui)

}
setInterval(()=>{if(!document.hidden)refreshQueue()},30000)
