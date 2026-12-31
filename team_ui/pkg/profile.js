// Personal and group pictures share the same bounded, square JPEG format.
function isProfilePicture(url){
 return typeof url==='string'&&url.length<=32000&&/^data:image\/jpeg;base64,\/9j\/[a-zA-Z0-9+/]+={0,2}$/.test(url)
}
async function profilePicture(file){
 if(!/^image\/(jpeg|png|webp|avif)$/i.test(file.type))throw Error('Выберите фото в формате JPG, PNG, WebP или AVIF.')
 if(file.size>12*1024*1024)throw Error('Выберите фото размером до 12 МБ.')
 const url=URL.createObjectURL(file),img=new Image()
 try{
   img.src=url
   await img.decode()
   const w=img.naturalWidth,h=img.naturalHeight,side=Math.min(w,h)
   if(!side)throw Error()
   const c=document.createElement('canvas'),ctx=c.getContext('2d',{alpha:false})
   for(const size of [240,180,128]){
     c.width=c.height=size
     ctx.imageSmoothingQuality='high'
     ctx.drawImage(img,(w-side)/2,(h-side)/2,side,side,0,0,size,size)
     for(const quality of [.84,.7,.56]){
       const picture=c.toDataURL('image/jpeg',quality)
       if(isProfilePicture(picture))return picture
     }
   }
 }catch{
   throw Error('Не удалось открыть фото. Выберите другое изображение.')
 }finally{URL.revokeObjectURL(url)}
 throw Error('Не удалось уменьшить фото. Выберите другое изображение.')
}

// An employee has one profile, regardless of which section opened it.
// Browsing it never marks a thread read or creates an empty conversation.
function wirePerson({root,copyText,service,host,getData,icon,esc,btn,ava,role,lastSeen,summary,type,day,now,bytes,duration,motion,signal,
  playback,announce,haptic,fail,allowExternal,canCall,select,dial,saveContact,openThread,themePicker,searchThread,clearThread,onReturn}){
 let page,uid,actor,library,layer,session=0,lastBatch='',archive=[],records=[],version='',origin,actionBusy=false,token=0,before=0,hintTimer,fromChat=false
 const $=s=>page?.querySelector(s)
 const data=()=>getData()
 const person=()=>data()?.users.find(u=>u.id===uid)
 const room=()=>data()?.rooms.find(r=>r.type!=='group'&&r.members.includes(uid)&&r.members.includes(actor))
 const status=()=>[role(person()),lastSeen(person())].filter(Boolean).join(' · ')
 const active=()=>!!page
 const control=(key,label,html,cl='',attrs='')=>`<button type="button" class="cursor-interaction ${cl}" data-profile="${key}" aria-label="${esc(label)}" ${attrs}>${html}</button>`
 function hint(t){
   const el=$('.profileHint');if(!el)return
   clearTimeout(hintTimer);el.textContent=t;el.hidden=false;hintTimer=setTimeout(()=>el.hidden=true,2250)
 }
 let finishExit,editor,covered
 function release(animate=false,forTheme=false){
   finishExit?.()
   if(!page)return
   const old=page,focus=origin,lib=library,source=fromChat&&!forTheme?covered:null
   session++;token++;editor=null;clearTimeout(hintTimer)
   library=null;page=null;uid=null;origin=null;version=lastBatch=''
   records=[];archive=[];actionBusy=false;layer='';before=0
   old.inert=true
   if(old.classList.contains('directoryProfile'))select(null)
   if(covered){covered.inert=false;covered=null}
   if(forTheme)motion(old.querySelector('.profileShade'),[{opacity:1},{opacity:0}],110,{fill:'forwards'})
   const anim=animate&&teamProfileMotion(motion,old,source,true)
   const done=finishExit=()=>{
     if(finishExit!==done)return
     finishExit=null;settleProfile(old);lib?.destroy();old.remove()
     if(animate&&!forTheme&&!page&&!root.querySelector('.tsActive')&&focus?.isConnected&&!focus.closest('[inert]'))focus.focus({preventScroll:true})
   }
   if(!signal.aborted&&!forTheme)onReturn()
   if(anim)return anim.finished.then(done,done)
   done()
 }
 function dismiss(){
   if(!page)return
   const menu=$('.profileShade')
   menu.hidden=true;menu.replaceChildren();layer=''
   $('.profileScroll').inert=false
   $('.profileBack').inert=$('.profileEdit').inert=false
   $('[data-profile=more]')?.setAttribute('aria-expanded','false')
 }
 function back(){
   if(!page)return false
   if(editor){if(!actionBusy)closeEditor();return true}
   if(library?.closePreview?.())return true
   if(layer)dismiss()
   else release(true)
   return true
 }
 function contactMarkup(user){
   const glyph=icon('Copy',18)
   const line=(k,title,val)=>control(k,'Скопировать · '+title+' · '+val,'<span>'+title+'</span><b>'+esc(val)+'</b>'+glyph,'profileDataLine')
   const handle=String(user.username||'').trim().replace(/^@/,''),code=String(user.staffCode??'')
   return (handle?line('username','Имя пользователя','@'+handle):'')+(code?line('staffCode','Код сотрудника',code):'')+
     (user.contact?.note?'<div class="profileDataLine personNote"><span>Личная заметка</span><b>'+esc(user.contact.note)+'</b></div>':'')
 }
 function portrait(user){
   const pic=ava(user,96),el=$('.personPhoto')
   if(el._src!==pic)el.innerHTML=el._src=pic
 }
 function editing(on){
   // Keep the profile, its scroll container, and both navigation buttons in place.
   const cancel=$('.profileBack'),done=$('.profileEdit')
   page.classList.toggle('personEditor',on)
   cancel.classList.toggle('gpTextButton',on)
   cancel.setAttribute('aria-label',on?'Отмена':'Назад')
   cancel.innerHTML=on?'Отмена':icon('ChevronLeft',25)
   done.dataset.profile=on?'save':'edit'
   done.textContent=on?'Готово':'Править'
   done.setAttribute('aria-label',done.textContent)
   done.disabled=false
   if(on){
     cancel.dataset.person='back';done.dataset.person='save'
   }else{
     delete cancel.dataset.person;delete done.dataset.person
   }
 }
 function closeEditor(){
   if(!editor)return
   const {top}=editor
   const reveal=beginProfileEdit(motion,page,false)
   editor=null
   editing(false)
   renderActions()
   $('.profileScroll').scrollTop=top
   reveal()
   $('.profileEdit').focus({preventScroll:true})
 }
 function editContact(){
   if(editor||layer)return
   settleProfile(page)
   const owner=page,user=person(),saved=user.contact||{},original=user.originalName||user.name
   const scroll=$('.profileScroll'),photoBox=$('.profilePhoto'),form=document.createElement('form')
   editor={form,top:scroll.scrollTop}
   library.pause()
   if(photoBox.getBoundingClientRect().bottom<=scroll.getBoundingClientRect().top)scroll.scrollTop=0
   const reveal=beginProfileEdit(motion,page,true)
   editing(true)
   photoBox.insertAdjacentHTML('beforeend',`<div class="personPhotoControls">
      <button type="button" data-person="photo" class="gpCamera" aria-label="Выбрать фото контакта">${icon('Camera',32)}</button>
      <button type="button" class="gpClearPhoto ic glass" data-person="remove" aria-label="Вернуть исходное фото" hidden>${icon('Trash2',20)}</button>
    </div>`)
   form.className='personForm'
   form.autocomplete='off'
   form.setAttribute('aria-label','Править контакт')
   form.innerHTML=`
    <input type="file" accept="image/jpeg,image/png,image/webp,image/avif" data-person="file" aria-label="Фотография контакта" hidden>
    <div class="gpPhotoStatus" role="status" hidden></div>
    <div class="personFields">
      <input aria-label="Имя" data-person="first" placeholder="Имя" maxlength="64" enterkeyhint="next">
      <input aria-label="Фамилия" data-person="last" placeholder="Фамилия" maxlength="64" enterkeyhint="next">
    </div>
    <div class="personFields"><textarea aria-label="Заметка" data-person="note" placeholder="Добавить заметку" maxlength="500" rows="1"></textarea></div>
    <p>Имя, фото и заметка видны только вам.</p>
    <div class="personFields personPhotoTools">
      <button type="button" data-person="choose">${icon('Images',21)}<span></span></button>
      <button type="button" data-person="reset" hidden>${icon('UserRound',21)}<span>Вернуть исходное имя</span></button>
    </div>
   `
   $('.hubProfile').after(form)
   const field=k=>owner.querySelector('[data-person="'+k+'"]')
   const first=field('first'),last=field('last'),note=field('note'),file=field('file')
   const status=form.querySelector('.gpPhotoStatus')
   const aliases=!!(saved.first||saved.last)
   first.value=aliases?saved.first||'':original
   last.value=saved.last||'';note.value=saved.note||''
   let photo=saved.picture||'',loading=false
   const live=()=>editor?.form===form&&actor===data().me&&uid===user.id
   function draft(){
     // Unchanged directory names should keep tracking directory updates.
     const a=first.value.trim(),b=last.value.trim(),custom=!!(a||b)&&(a!==original||!!b)
     const d={first:custom?a:'',last:custom?b:'',note:note.value.trim()}
     if(photo!==(saved.picture||''))d.picture=photo
     return d
   }
   function render(message=''){
     if(!live())return
     const d=draft()
     field('save').disabled=loading||actionBusy||!Object.keys(d).some(k=>d[k]!== (saved[k]||''))
     field('choose').disabled=field('photo').disabled=field('remove').disabled=loading||actionBusy
     field('remove').hidden=!photo
     field('reset').hidden=first.value===original&&!last.value
     field('choose').querySelector('span').textContent=photo?'Заменить фото':'Установить фото'
     status.textContent=loading?'Подготовка фото…':message
     status.hidden=!status.textContent
     note.style.height='auto'
     note.style.height=Math.min(168,note.scrollHeight)+'px'
   }
   function preview(){
     portrait({...user,contact:{picture:photo}})
   }
   field('photo').onclick=field('choose').onclick=()=>file.click()
   field('remove').onclick=()=>{photo='';preview();render();field('photo').focus({preventScroll:true})}
   field('reset').onclick=()=>{first.value=original;last.value='';render();first.focus()}
   file.onchange=async()=>{
     const [item]=file.files
     file.value=''
     if(!live()||!item||loading||actionBusy)return
     loading=true;render()
     let error=''
     try{photo=await profilePicture(item);if(live())preview()}
     catch(err){error=err.message}
     finally{loading=false;render(error)}
   }
   form.oninput=()=>render()
   form.onkeydown=e=>{
     if(e.key==='Enter'&&!e.isComposing&&(e.target===first||e.target===last)){
       e.preventDefault();(e.target===first?last:note).focus()
     }
   }
   form.onsubmit=async e=>{
     e.preventDefault()
     if(!live()||actionBusy||loading||field('save').disabled)return
     actionBusy=true;form.inert=true;render()
     try{
       const result=await saveContact(uid,draft())
       if(!live())return
       if(!result||result.ok===false)throw Error('Не удалось сохранить контакт. Попробуйте ещё раз.')
       closeEditor()
     }catch(error){if(live())hint(error.message||'Не удалось сохранить контакт.')}
     finally{if(page===owner){actionBusy=false;form.inert=false;render()}}
   }
   render();reveal();field('back').focus({preventScroll:true})
 }
 function renderActions(){
   const user=person(),r=room()
   if(!page||!user||editor)return
   const choices=[]
   if(canCall(uid,'audio'))choices.push(['audio','Звонок','CallHandset'])
   if(canCall(uid,'video'))choices.push(['video','Видео','CallCamera'])
   if(!fromChat)choices.push(['message','Написать','ComposeBubble'])
   choices.push(['search','Поиск','ActionSearch'],['more','Ещё','ActionMore'])
   const html=choices.map(([key,label,glyph])=>control(key,label,'<i class="glass profileIcon">'+icon(glyph,24)+'</i><span>'+label+'</span>','profileAction',key==='message'?'data-action="dm:'+esc(uid)+'"':key==='more'?'aria-expanded="'+!!layer+'"':'')).join('')
   const target=$('.profileActions')
   if(target._html!==html){target.innerHTML=target._html=html}
   const info=$('.profileData'),content=contactMarkup(user)
   if(info._html!==content){info.innerHTML=info._html=content;info.hidden=!content}
   $('.profileName').textContent=user.name
   $('.profileSeen').textContent=status()
   portrait(user)
   if(!r)$('.profileLibraryNotice').textContent=''
 }
 function pop(kind){
   const r=room(),menu=$('.profileShade')
   library.pause()
   layer=kind
   let html=''
   if(kind==='more'){
     html=control('themes','Тема чата',icon('Images',20)+'Тема чата')+
       control('clear','Очистить историю',icon('Trash2',20)+'Очистить историю','profileDanger',r?.messages.length?'':'disabled')
   }else if(kind==='clear'){
     before=r?.messages.at(-1)?.id
     if(!before)return dismiss()
     html='<h3>Очистить историю?</h3><p>Сообщения и вложения исчезнут только у вас. У собеседника они останутся.</p><div class="profilePair">'+control('cancel','Отмена','Отмена')+control('confirmClear','Очистить','Очистить','profileDanger')+'</div>'
   }
   menu.className='profileShade '+kind
   menu.innerHTML='<div class="profileMenu glass" role="dialog" aria-modal="true" aria-label="'+({more:'Ещё',themes:'Тема чата',clear:'Очистка истории'})[kind]+'">'+html+'</div>'
   menu.hidden=false
   const box=$('.profileMenu')
   if(kind==='more'){
     const anchor=$('[data-profile=more]').getBoundingClientRect(),bounds=page.getBoundingClientRect()
     box.style.top=Math.max(9,Math.min(bounds.height-box.offsetHeight-12,anchor.bottom-bounds.top+8))+'px'
     box.style.right=Math.max(10,bounds.right-anchor.right)+'px'
   }
   $('[data-profile=more]')?.setAttribute('aria-expanded','true')
   $('.profileScroll').inert=true
   $('.profileBack').inert=$('.profileEdit').inert=true
   box.querySelector('button')?.focus({preventScroll:true})
   motion(box,[{opacity:.35,transform:'scale(.82)'},{opacity:1,transform:'scale(1)'}],225)
 }
 function display(){
   const r=room(),list=r?.messages||[]
   records=archive.concat(list)
   const sig=JSON.stringify(records.map(m=>[m.id,m.text,m.file,m.deleted,m.edited]))
   if(sig!==lastBatch){lastBatch=sig;library.update(records)}
 }
 async function loadOlder(rid,cursor,key){
   const notice=$('.profileLibraryNotice')
   notice.textContent='Загружаем историю…'
   try{
     while(key===token&&page&&cursor){
       const older=await service.history(rid,cursor)
       if(!page||key!==token||room()?.id!==rid)return
       const pageItems=older.filter(m=>m.id<cursor)
       if(!pageItems.length)break
       archive=pageItems.concat(archive)
       cursor=pageItems[0].id
       if(older.length<100)break
       if(archive.length%500===0)display()
       await new Promise(resolve=>setTimeout(resolve,35))
     }
     if(page&&key===token)notice.textContent=''
   }catch(e){
     if(page&&key===token){
       if([401,403,404].includes(e.status)){release();fail(e);return}
       notice.innerHTML=control('retry','Загрузить ещё','Не удалось загрузить историю · Повторить')
     }
   }finally{
     if(page&&key===token){display()}
   }
 }
 function update(){
   if(!page)return
   if(!person()||data().me!==actor){release();return}
   const r=room(),first=r?.messages[0]?.id
   const key=JSON.stringify([r?.id,r?.historyRev,r?.since?.[actor],first])
   renderActions()
   if(version!==key){
     const n=++token;archive=[];version=key
     $('.profileLibraryNotice').textContent=''
     display()
     if(service.history&&r?.messages.length>=100)loadOlder(r.id,first,n)
   }else display()
 }
 function go(mid){
   if(mid&&!records.some(m=>m.id===mid&&!m.deleted))return hint('Сообщение недоступно')
   const id=uid,rid=room()?.id
   release()
   openThread(id,rid,mid).catch(fail)
 }
 async function action(key,button){
   if(!page||actionBusy)return
   const gen=session,user=person(),r=room()
   switch(key){
    case 'back':back();return
    case 'edit':editContact();return
    case 'save':editor?.form.requestSubmit();return
    case 'message':go();return
    case 'more':pop('more');return
    case 'cancel':dismiss();return
    case 'search':
      if(!r||r.hidden)return hint('В этом чате пока нет сообщений')
      return searchThread(r,user,()=>release(true))
    case 'retry':version='';update();return
    case 'themes':return themePicker(r?.hidden?null:r,user,()=>release(true,true))
    case 'clear':pop('clear');return
    case 'audio':case 'video':
      if(!canCall(uid,key))return
      library.pause();await dial(uid,key);return
    case 'staffCode':case 'username':{
      const value=key==='staffCode'?String(user.staffCode??''):user.username?'@'+user.username.replace(/^@/,''):''
      $('.profileHint').hidden=true
      return copyText(button,value,hint)
    }
    case 'confirmClear':{
      if(!r||layer!=='clear'||!before)return
      actionBusy=true
      try{
        await clearThread(r.id,before)
        if(page&&gen===session){
          dismiss();update()
          hint('История очищена только у вас')
        }
      }finally{if(session===gen)actionBusy=false}
    }
   }
 }
 function edge(el){
   let drag
   el.onpointerdown=e=>{
     if(e.isPrimary&&e.button===0&&!editor&&!layer&&!$('.shViewer')&&e.clientX-el.getBoundingClientRect().left<25&&!e.target.closest('button,input,video,a'))drag={id:e.pointerId,x:e.clientX,y:e.clientY}
   }
   el.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(!drag.start&&Math.abs(dy)>7&&Math.abs(dy)>dx){drag=null;return}
     if(!drag.start&&dx>7){settleProfile(el);drag.start=true;el.setPointerCapture(e.pointerId)}
     if(drag.start){drag.distance=Math.max(0,dx);el.style.transform='translateX('+drag.distance+'px)'}
   }
   el.onpointerup=el.onpointercancel=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const d=drag;drag=null
     if(!d.start)return
     el.style.transform=''
     if(e.type==='pointerup'&&d.distance>=Math.min(el.clientWidth*.24,104)){
       const pos='translateX('+d.distance+'px)'
       el.style.transform=pos
       release(true)
     }else motion(el,[{transform:'translateX('+d.distance+'px)'},{transform:'none'}],210)
   }
 }
 function open(id,fromThread=false,source=document.activeElement){
   if(!data()?.users.some(u=>u.id===id)||data().me===id)return
   finishExit?.()
   const base=root.querySelector('.layout'),directory=base.dataset.view==='contacts'
   const replacing=!!page
   if(replacing){
     if(!directory||actionBusy||!base.querySelector('.hubDetail').clientWidth)return
     if(uid===id)return
     release()
   }
   actor=data().me;uid=id;fromChat=fromThread;session++;origin=source
   // The sidebar and the dock remain usable while this detail is visible.
   if(!directory){
     covered=base.querySelector('.groupProfile:not([inert])')||base.querySelector('main')
     covered.inert=true
   }
   const el=page=document.createElement('section')
   el.className='profileScreen';el.setAttribute('aria-label','Профиль сотрудника')
   el.innerHTML=`<div class="profileScroll"><div class="profileWrap">
      <div class="hubProfile"><div class="profilePhoto"><div class="personPhoto"></div></div><h2 class="profileName"></h2><div class="profileSeen"></div>
      <div class="profileActions"></div></div>
      <div class="profileData"></div><div class="profileLibraryNotice" role="status"></div>
      <div class="personLibrary"></div></div></div>
      ${control('back','Назад',icon('ChevronLeft',25),'profileBack glass',fromThread?'':'data-action="contactBack"')}
      ${control('edit','Править','Править','profileEdit gpTextButton glass')}
      <div class="profileShade" hidden></div><div class="profileHint" role="status" hidden></div>`
   root.append(el)
   if(directory){
     el.classList.add('directoryProfile')
     el.tabIndex=-1
     select(id,origin,el)
   }
   el.onclick=e=>{
     const node=e.target.closest('[data-profile]')
     if(e.target===$('.profileShade')&&!actionBusy)dismiss()
     if(!node)return
     e.stopPropagation()
     action(node.dataset.profile,node).catch(err=>{if(page)hint(err?.message||'Действие недоступно')})
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();back()}}
   edge(el)
   library=wireShared({el:$('.personLibrary'),motion,authorName:author=>data()?.users.find(u=>u.id===author)?.name||'',service,icon,esc,btn,day,now,bytes,duration,type,jump:go,fail:()=>hint('Не удалось открыть вложение'),haptic,playback,roomId:()=>room()?.id,allowExternal})
   update()
   $('.profileBack').focus({preventScroll:true})
   if(!replacing)teamProfileMotion(motion,el,fromChat?covered:null)
 }
 signal.addEventListener('abort',()=>release(),{once:true})
 return {open,back,active,update,release,renderActions,pause:()=>library?.pause()}
}

