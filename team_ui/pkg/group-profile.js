// A detail page over the mounted thread. The inbox and its dock remain interactive.
function wireGroupProfile({root,signal,room,getData,get,esc,icon,btn,ava,face,role,lastSeen,members,
  service,summary,day,now,motion,haptic,fail,onReturn,closeEditor}){
 const base=root.querySelector('.layout'),main=base.querySelector('main')
 let current,exiting
 const active=()=>!!current
 const $=sel=>current?.page.querySelector(sel)
 const focus=el=>el?.focus({preventScroll:true})
 const valid=s=>s===current&&room()?.id===s.rid&&getData().me===s.me&&room().members.includes(s.me)&&!room().hidden
 const change=(node,html)=>{
   if(node._html===html)return
   const focused=node.contains(document.activeElement)&&document.activeElement.dataset.action
   node.innerHTML=node._html=html
   if(focused)focus([...node.querySelectorAll('button')].find(b=>b.dataset.action===focused))
 }
 function release(animate=false){
   exiting?.finish()
   if(!current)return
   const s=current,{page}=s
   current=null
   s.tabs?.abort()
   s.events.abort()
   page.inert=true
   if(!base.querySelector('.overlay:not([hidden])'))main.inert=false
   const done=()=>{
     page.remove()
     if(exiting?.page!==page)return
     exiting=null
     if(!current&&animate&&!signal.aborted){
       if(!base.contains(document.activeElement))focus(main.querySelector('[data-action="'+s.origin+'"]'))
       onReturn()
     }
   }
   exiting={page,finish:done}
   const animation=animate&&motion(page,[{transform:getComputedStyle(page).transform},{transform:'translateX(100%)'}],285,{easing:'cubic-bezier(.27,.64,.34,1)'})
   if(animation)return animation.finished.then(done,done)
   done()
 }
 function dismissMenu(restore=false){
   const menu=$('.gpMenu')
   if(!menu||menu.hidden)return false
   menu.hidden=true
   const trigger=$('[data-action=groupMore]')
   trigger.setAttribute('aria-expanded','false')
   if(restore)focus(trigger)
   return true
 }
 function more(){
   if(!current||dismissMenu(true))return
   const r=room(),menu=$('.gpMenu'),anchor=$('[data-action=groupMore]')
   const action=(act,glyph,label,cls='')=>btn(act,label,icon(glyph,19)+label,cls)
   const alert='<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><path d="M12 7v5m0 4h.01"/></svg>'
   menu.innerHTML=(r.owner===current.me?action('add','UserRoundPlus','Добавить участников')+
     action('groupTheme','Images','Тема чата'):'')+btn('reportGroup','Пожаловаться',alert+'Пожаловаться')+
     action('leave','LogOut','Выйти из группы','gpDanger')
   menu.hidden=false
   anchor.setAttribute('aria-expanded','true')
   const rect=current.page.getBoundingClientRect(),at=anchor.getBoundingClientRect()
   const x=Math.min(rect.width-menu.offsetWidth-12,at.left-rect.left+anchor.offsetWidth/2)
   const y=Math.min(rect.height-menu.offsetHeight-12,at.top-rect.top+48)
   menu.style.left=Math.max(12,x)+'px';menu.style.top=Math.max(12,y)+'px'
   menu.style.transformOrigin=(at.left-rect.left+anchor.offsetWidth/2-x)+'px 0'
   focus(menu.querySelector('button'))
   motion(menu,[{transform:'scale(.88)',opacity:.3},{transform:'scale(1)',opacity:1}],175)
 }
 function editing(){return !!current&&(!!current.draft||!$('.gpEditor').hidden)}
 function edit(label,html){
   dismissMenu()
   const el=$('.gpEditor')
   el.getAnimations().forEach(a=>a.cancel())
   el.innerHTML='<div class="gpForm"><div class="gpBar">'+btn('close','Назад',icon('ChevronLeft',23),'ic gpGlass')+
    '<h2>'+esc(label)+'</h2></div>'+html+'</div>'
   el.inert=el.hidden=false
   $('.gpBase').inert=true
   focus(el.querySelector('input,textarea')||el.querySelector('button'))
   motion(el,[{transform:'translateX(100%)'},{transform:'none'}],255)
 }
 function changes(){
   const s=current,d=s?.draft
   if(!d||!valid(s)||room().owner!==s.me||d.loading)return null
   const name=d.field.value.trim()
   if(!name||name.length>d.field.maxLength)return null
   if(d.picture!==d.original)return {name,picture:d.picture}
   return name===d.name?null:{name}
 }
 // The owner changes the existing profile in place. Only secondary tasks use gpEditor.
 function editMode(on){
   const cancel=$('.gpBack'),done=$('.gpEditAction button')
   $('.gpBase').classList.toggle('gpEditing',on)
   $('.gpDetails').hidden=on
   cancel.dataset.action=on?'close':'groupBack'
   cancel.setAttribute('aria-label',on?'Отмена':'Назад в чат')
   cancel.classList.toggle('ic',!on)
   cancel.classList.toggle('gpTextButton',on)
   cancel.innerHTML=on?'Отмена':icon('ChevronLeft',24)
   if(!done)return
   done.dataset.action=on?'setname':'rename'
   done.textContent=on?'Готово':'Править'
   done.setAttribute('aria-label',done.textContent)
   done.disabled=false
 }
 function editGroup(){
   const s=current
   if(!s||!valid(s)||room().owner!==s.me||editing())return
   const r=room()
   dismissMenu()
   const top=$('.gpScroll').scrollTop
   editMode(true)
   $('.gpPictureArea').insertAdjacentHTML('beforeend',
     '<div class="gpPhotoControls">'+
       '<button type="button" class="gpChoosePhoto gpCamera" aria-label="Выбрать фото группы">'+icon('Camera',32)+'</button>'+
       '<input type="file" accept="image/*" aria-label="Фотография группы" hidden>'+
       '<button type="button" class="gpClearPhoto ic glass" aria-label="Удалить фото группы" hidden>'+icon('Trash2',20)+'</button>'+
     '</div>')
   $('.gpPictureArea').insertAdjacentHTML('afterend',
     '<div class="gpEditGroup"><div class="gpPhotoStatus" role="status" hidden></div>'+
     '<label class="gpNameField"><span>Название группы</span>'+
       '<input class="gname" aria-label="Название группы" maxlength="80" autocomplete="off" enterkeyhint="done" value="'+esc(r.name)+'">'+
       '<small aria-hidden="true"></small></label>'+
     '<p>Название и фото видны всем участникам группы.</p></div>')
   const field=$('.gpEditGroup .gname'),file=$('.gpPictureArea input'),save=$('[data-action=setname]')
   const choose=$('.gpChoosePhoto'),remove=$('.gpClearPhoto'),status=$('.gpPhotoStatus')
   const d=s.draft={field,top,name:r.name,original:r.picture||'',picture:r.picture||'',loading:false}
   const live=()=>valid(s)&&s.draft===d&&room().owner===s.me
   function render(error=''){
     if(!live())return
     const name=field.value.trim()||d.name
     change($('.gpPhoto'),face({...room(),name,picture:d.picture},108))
     $('.gpNameField small').textContent=field.value.length+' / '+field.maxLength
     choose.disabled=remove.disabled=d.loading
     remove.hidden=!d.picture
     status.textContent=d.loading?'Подготовка фото…':error
     status.hidden=!status.textContent
     save.disabled=!changes()
   }
   field.oninput=()=>render()
   field.onkeydown=e=>{
     if(e.key==='Enter'&&!e.isComposing){e.preventDefault();save.click()}
   }
   choose.onclick=()=>file.click()
   remove.onclick=()=>{d.picture='';render();focus(choose)}
   file.onchange=async()=>{
     const [picture]=file.files
     file.value=''
     if(!picture||d.loading||!live())return
     d.loading=true;render()
     let error=''
     try{d.picture=await profilePicture(picture)}
     catch(e){error=e.message||'Не удалось открыть фото. Выберите другое изображение.'}
     d.loading=false
     // The owner may have left or switched rooms while the photo was decoding.
     render(error)
   }
   render()
 }
 function restore(){
   if(!editing())return
   const s=current
   if(s.draft){
     const {top}=s.draft
     s.draft=null
     $('.gpPhotoControls').remove()
     $('.gpEditGroup').remove()
     editMode(false)
     change($('.gpPhoto'),face(room(),108))
     $('.gpScroll').scrollTop=top
     focus($('.gpEditAction button')||$('.gpBack'))
     return
   }
   const el=$('.gpEditor')
   el.inert=el.hidden=true
   el.replaceChildren()
   $('.gpBase').inert=false
   focus($('[data-action=groupMore]'))
 }
 function back(){
   if(!current)return false
   if(editing())closeEditor()
   else if(!dismissMenu(true))release(true)
   return true
 }
 function member(id,waiting=false){
   const u=get(id),r=room(),self=id===current.me,creator=id===r.owner
   const status=waiting?'Ждём ответа':self?'Вы':lastSeen(u)
   const copy=ava(u,40)+'<span class="col"><b class="ell">'+esc(u.name)+'</b><small class="ell">'+
     '<span class="gpRole">'+esc(role(u))+(status?' · ':'')+'</span>'+
     (status?'<span class="'+(u.online&&!waiting&&!self?'gpOnline':!self?'gpSeen':'')+'">'+esc(status)+'</span>':'')+'</small></span>'
   const tool=waiting?'revoke:':'kick:',label=waiting?'Отозвать приглашение · ':'Исключить · '
   const aside=creator?'<span class="gpOwner">Создатель</span>':r.owner===current.me&&!self?
     btn(tool+id,label+u.name,icon(waiting?'X':'UserRoundMinus',18),'ic gpRemove'):''
   return '<div class="member">'+(self?'<div class="gpMember">'+copy+'</div>':
    btn('dm:'+id,'Написать · '+u.name,copy,'gpMember'))+aside+'</div>'
 }
 const box=content=>'<div class="gpList">'+content+'</div>'
 function people(r){
   let html=box(r.members.map(id=>member(id)).join(''))
   if(r.owner===current.me&&r.pending?.length)html+='<h3>Приглашены</h3>'+box(r.pending.map(id=>member(id,true)).join(''))
   return html
 }
 function resource(m,urls){
   const text=String(m.text||m.caption||m.file?.caption||'').replace(/https?:\/\/\S+/gi,'').trim()
   const title=urls?urls[0].hostname.replace(/^www\./,''):summary(m)
   const sub=urls&&text?text:get(m.author).name+' · '+day(m.ts)+' в '+now(m.ts)
   const letter=urls?esc(Array.from(title)[0]?.toUpperCase()):icon('Paperclip',18)
   const links=urls?urls.map(u=>'<a class="ell cursor-interaction" rel="noopener noreferrer" target="_blank" referrerpolicy="no-referrer" href="'+esc(u.href)+'">'+esc(u.href)+'</a>').join(''):''
   return '<div class="gpResource">'+btn('jump:'+m.id,'К сообщению · '+title,
     '<span class="gpLetter">'+letter+'</span><span class="col"><b class="ell">'+esc(title)+'</b><small class="ell">'+esc(sub)+'</small></span>'+icon('ChevronRight',16))+
     links+'</div>'
 }
 function panels(){
   const s=current,r=room()
   const records=s.older.concat(r.messages).filter(m=>!m.deleted&&m.id>(r.since?.[s.me]||0))
   const files=records.filter(m=>m.file)
   const names=files.length?['Участники','Ссылки','Вложения']:['Участники','Ссылки']
   if(names.length!==s.count){
     s.tabs?.abort()
     s.tabs=new AbortController()
     s.count=names.length
     if(s.index>=names.length)s.index=0
     const rail=$('.gpTabs')
     rail.style.setProperty('--count',names.length)
     rail.innerHTML='<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
       names.map((name,i)=>btn('groupTab:'+i,name,name,'','role="tab"')).join('')+'</div>'
     s.lens=wireTabLens({nav:rail,signal:s.tabs.signal,haptic,initial:s.index,scrollable:true})
     s.lens.select(s.index,false)
   }
   const buttons=$('.gpTabs').querySelectorAll('button')
   buttons.forEach((b,i)=>{b.setAttribute('aria-selected',i===s.index);b.tabIndex=i===s.index?0:-1})
   const body=$('.gpBody')
   body.setAttribute('aria-label',names[s.index])
   if(!s.index){change(body,people(r));return}
   const rows=s.index===2?files.reverse().map(m=>resource(m)):records.reverse().flatMap(m=>{
     const urls=messageLinks(m)
     return urls.length?[resource(m,urls)]:[]
   })
   const status=s.failed?btn('groupRetry','Загрузить ещё','Повторить загрузку','gpRetry'):s.loading?'Загружаем историю…':!rows.length?'В чате пока нет ссылок':''
   change(body,(rows.length?box(rows.join('')):'')+(status?'<div class="gpStatus" role="status">'+status+'</div>':''))
 }
 // Fetch older visible messages on demand. A changed history revision,
 // account, room or membership invalidates both the page and the cursor.
 async function load(s){
   if(s.loading||!s.cursor||s.failed)return
   const version=s.version
   s.loading=true;panels()
   try{
     while(s.cursor){
       const cursor=s.cursor,items=await service.history(s.rid,cursor)
       if(!valid(s)||s.version!==version)return
       const older=items.filter(m=>m.id<cursor)
       s.older=older.concat(s.older)
       s.cursor=older.length>=100?older[0].id:null
       if(s.older.length%500===0)panels()
       if(s.cursor)await new Promise(resolve=>setTimeout(resolve,30))
     }
   }catch(error){
     if(!valid(s)||s.version!==version)return
     if([401,403,404].includes(error.status)){release();fail(error);return}
     s.failed=true
   }finally{
     if(valid(s)&&s.version===version){s.loading=false;panels()}
   }
 }
 function update(){
   const s=current
   if(!s)return
   if(!valid(s)){release();return}
   const r=room()
   if(s.owner!==r.owner){
     s.owner=r.owner;dismissMenu()
     change($('.gpEditAction'),s.owner===s.me?btn('rename','Править','Править','gpTextButton glass'):'')
     if(s.draft&&s.owner!==s.me)closeEditor()
   }
   if(!s.draft)change($('.gpPhoto'),face(r,108))
   $('.gpName').textContent=r.name
   const count=r.members.filter(id=>get(id).online).length
   $('.gpStatusLine').textContent=members(r.members.length)+(count?' · в сети '+count:'')
   const mute=$('[data-action=groupMute]')
   mute.setAttribute('aria-pressed',String(!!r.muted))
   mute.setAttribute('aria-label',r.muted?'Включить уведомления':'Отключить уведомления')
   change(mute,round(r.muted?'BellOff':'Bell',r.muted?'Вкл. звук':'Без звука'))
   const version=JSON.stringify([r.historyRev,r.since?.[s.me],r.messages[0]?.id])
   if(s.version!==version){
     s.version=version;s.older=[];s.failed=false;s.loading=false
     s.cursor=service.history&&r.messages.length>=100?r.messages[0].id:null
   }
   panels()
   if(s.index)load(s)
 }
 function tab(index){
   const s=current
   if(!s||index<0||index>=s.count||index===s.index)return
   s.index=index
   s.lens.select(index,true)
   panels()
   if(index)load(s)
   motion($('.gpBody'),[{opacity:.68},{opacity:1}],145)
 }
 function edge(page){
   let drag
   page.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!e.target.closest('button,input,textarea,a,.gpMenu,.gpTabs')&&e.clientX-page.getBoundingClientRect().left<26)
       drag={id:e.pointerId,x:e.clientX,y:e.clientY,node:current.draft?null:editing()?$('.gpEditor'):page}
   }
   page.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(!drag.start&&Math.abs(dy)>7&&Math.abs(dy)>=dx){drag=null;return}
     if(!drag.start&&dx>7){drag.start=true;page.setPointerCapture(e.pointerId)}
     if(drag.start){drag.distance=Math.max(0,dx);if(drag.node)drag.node.style.transform='translateX('+drag.distance+'px)'}
   }
   page.onpointerup=page.onpointercancel=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const d=drag;drag=null
     if(!d.start)return
     if(e.type==='pointerup'&&d.distance>=Math.min(page.clientWidth*.24,104)){
       back()
       if(d.node&&d.node!==page)d.node.style.transform=''
     }else if(d.node){
       const start=d.node.style.transform
       d.node.style.transform=''
       motion(d.node,[{transform:start},{transform:'none'}],200)
     }
   }
 }
 const round=(glyph,label)=>'<span class="gpGlass">'+icon(glyph,23)+'</span>'+label
 function open(origin){
   if(current)return
   release()
   const page=document.createElement('section')
   const s=current={page,rid:room().id,me:getData().me,index:0,origin:origin?.dataset.action||'info',events:new AbortController()}
   page.className='groupProfile'
   page.setAttribute('aria-label','Сведения о группе')
   page.innerHTML='<div class="gpBase"><div class="gpScroll"><div class="gpWrap">'+
     '<div class="gpPictureArea"><div class="gpPhoto"></div></div><div class="gpDetails"><h2 class="gpName"></h2><p class="gpStatusLine"></p>'+
     '<div class="gpActions">'+btn('groupMute','Уведомления','')+btn('threadSearch','Поиск в этом чате',round('Search','Поиск'))+
     btn('groupMore','Ещё',round('Ellipsis','Ещё'),'','aria-expanded="false"')+'</div>'+
     '<div class="gpTabs gpGlass" role="tablist" aria-label="Информация о группе"></div><div class="gpBody" role="tabpanel"></div></div></div></div>'+
     btn('groupBack','Назад в чат',icon('ChevronLeft',24),'ic gpBack gpGlass')+
     '<div class="gpEditAction"></div><div class="gpMenu gpGlass" role="group" aria-label="Ещё" hidden></div></div><div class="gpEditor" hidden></div>'
   base.append(page);main.inert=true
   const opts={signal:s.events.signal}
   root.addEventListener('pointerdown',e=>{if(!e.target.closest('.gpMenu,[data-action=groupMore]'))dismissMenu()},opts)
   page.addEventListener('focusout',e=>{if(e.relatedTarget&&!e.relatedTarget.closest('.gpMenu,[data-action=groupMore]'))dismissMenu()},opts)
   $('.gpScroll').onscroll=()=>dismissMenu()
   $('.gpTabs').onkeydown=e=>{
     if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
     e.preventDefault()
     tab(e.key==='Home'?0:e.key==='End'?s.count-1:(s.index+(e.key==='ArrowRight'?1:-1)+s.count)%s.count)
     focus($('.gpTabs [aria-selected=true]'))
   }
   edge(page)
   update()
   focus($('.gpBack'))
   motion(page,[{transform:'translateX(100%)'},{transform:'none'}],320)
 }
 signal.addEventListener('abort',()=>release(),{once:true})
 return {active,open,update,edit,editGroup,changes,editing,restore,release,more,dismissMenu,back,tab,
   retry(){if(current){current.failed=false;load(current)}}}
}
