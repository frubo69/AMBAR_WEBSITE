// An employee has one profile, regardless of which section opened it.
// Browsing it never marks a thread read or creates an empty conversation.
function wirePerson({root,service,host,getData,icon,esc,btn,ava,role,lastSeen,summary,type,day,now,bytes,duration,motion,signal,
  stopTrack,announce,haptic,fail,allowExternal,canCall,dial,openThread,themePicker,searchThread,clearThread,onReturn}){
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
 let finishExit
 function release(animate=false,forTheme=false){
   finishExit?.()
   if(!page)return
   const old=page,focus=origin,lib=library,base=root.querySelector('.layout')
   session++;token++;clearTimeout(hintTimer)
   lib?.pause();library=null;page=null;uid=null;origin=null;version=lastBatch=''
   records=[];archive=[];actionBusy=false;layer='';before=0
   old.inert=true
   if(!forTheme)base.inert=false
   if(forTheme)motion(old.querySelector('.profileShade'),[{opacity:1},{opacity:0}],110,{fill:'forwards'})
   const anim=animate&&motion(old,[{transform:old.style.transform||'translateX(0)'},{transform:'translateX(102%)'}],270)
   const done=finishExit=()=>{
     if(finishExit!==done)return
     finishExit=null;old.remove();lib?.destroy()
     if(!page)base.inert=false
     if(!forTheme&&!page&&!root.querySelector('.tsActive')&&focus?.isConnected&&!focus.closest('[inert]'))focus.focus({preventScroll:true})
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
   $('.profileBack').inert=false
   $('[data-profile=more]')?.setAttribute('aria-expanded','false')
 }
 function back(){
   if(!page)return false
   if(library?.closePreview?.())return true
   if(layer)dismiss()
   else release(true)
   return true
 }
 function contactMarkup(user){
   const line=(k,title,val)=>control(k,'Скопировать · '+title+' · '+val,'<span>'+title+'</span><b>'+esc(val)+'</b>'+icon('Copy',18),'profileDataLine')
   const handle=String(user.username||'').trim().replace(/^@/,''),code=String(user.staffCode??'')
   return (handle?line('username','Имя пользователя','@'+handle):'')+(code?line('staffCode','Код сотрудника',code):'')
 }
 function renderActions(){
   const user=person(),r=room()
   if(!page||!user)return
   const choices=[]
   if(canCall(uid,'audio'))choices.push(['audio','Звонок','PhoneTab'])
   if(canCall(uid,'video'))choices.push(['video','Видео','HubVideo'])
   if(!fromChat)choices.push(['message','Написать','ChatTab'])
   choices.push(['search','Поиск','Search'],['more','Ещё','Ellipsis'])
   const html=choices.map(([key,label,glyph])=>control(key,label,icon(glyph,23)+'<span>'+label+'</span>','profileAction',key==='message'?'data-action="dm:'+esc(uid)+'"':key==='more'?'aria-expanded="'+!!layer+'"':'')).join('')
   const target=$('.profileActions')
   if(target._html!==html){target.innerHTML=target._html=html}
   const info=$('.profileData'),content=contactMarkup(user)
   if(info._html!==content){info.innerHTML=info._html=content;info.hidden=!content}
   $('.profileName').textContent=user.name
   $('.profileSeen').textContent=status()
   const pic=ava(user,96),el=$('.profilePhoto')
   if(el._src!==pic)el.innerHTML=el._src=pic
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
   $('.profileBack').inert=true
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
 async function action(key){
   if(!page||actionBusy)return
   const gen=session,user=person(),r=room()
   switch(key){
    case 'back':back();return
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
      return staffCopy(value,allowExternal,t=>{if(session===gen)hint(t)})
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
     if(e.isPrimary&&e.button===0&&!layer&&!$('.shViewer')&&e.clientX-el.getBoundingClientRect().left<25&&!e.target.closest('button,input,video,a'))drag={id:e.pointerId,x:e.clientX,y:e.clientY}
   }
   el.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y
     if(!drag.start&&Math.abs(dy)>7&&Math.abs(dy)>dx){drag=null;return}
     if(!drag.start&&dx>7){drag.start=true;el.setPointerCapture(e.pointerId)}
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
 function open(id,fromThread=false){
   if(page||!data()?.users.some(u=>u.id===id)||data().me===id)return
   actor=data().me;uid=id;fromChat=fromThread;session++;origin=document.activeElement
   stopTrack()
   root.querySelector('.layout').inert=true
   const el=page=document.createElement('section')
   el.className='profileScreen';el.setAttribute('aria-label','Профиль сотрудника')
   el.innerHTML=`<div class="profileScroll"><div class="profileWrap">
      <div class="hubProfile"><div class="profilePhoto"></div><h2 class="profileName"></h2><div class="profileSeen"></div>
      <div class="profileActions"></div></div>
      <div class="profileData"></div><div class="profileLibraryNotice" role="status"></div>
      <div class="personLibrary"></div></div></div>
      ${control('back','Назад',icon('ChevronLeft',25),'profileBack glass',fromThread?'':'data-action="contactBack"')}
      <div class="profileShade" hidden></div><div class="profileHint" role="status" hidden></div>`
   root.append(el)
   el.onclick=e=>{
     const node=e.target.closest('[data-profile]')
     if(e.target===$('.profileShade')&&!actionBusy)dismiss()
     if(!node)return
     e.stopPropagation()
     action(node.dataset.profile).catch(err=>{if(page)hint(err?.message||'Действие недоступно')})
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();back()}}
   edge(el)
   library=wireShared({el:$('.personLibrary'),service,icon,esc,btn,day,now,bytes,duration,type,jump:go,fail:()=>hint('Не удалось открыть вложение'),announce:hint,haptic,stopTrack,allowExternal})
   update()
   $('.profileBack').focus({preventScroll:true})
   motion(el,[{transform:'translateX(38%)',opacity:.45},{transform:'none',opacity:1}],300)
 }
 signal.addEventListener('abort',()=>release(),{once:true})
 return {open,back,active,update,release,renderActions,pause:()=>library?.pause()}
}

