// Folder membership is a private projection over existing, accessible rooms.
function wireChatFolders({root,bar,signal,icon,esc,uid,title,face,unreadCount,haptic,motion,reduced,allowExternal,
 getData,refreshList,refresh,service,rails,announce,disabled,ava,match,peer,openSent}){
 const all={id:'all',name:'Все',types:['direct','group'],include:[],exclude:[],color:''}
 const initial=['direct','group'].map((type,i)=>({...all,id:type,name:i?'Группы':'Личные',types:[type]}))
 const layout=root.querySelector('.layout'),rows=layout.querySelector('.rows')
 const doc=()=>getData(),version=()=>doc().folderVersion||0
 const folders=()=>doc().folders||initial
 const active=()=>doc().rooms.filter(r=>!r.hidden&&!r.archived)
 const unread=r=>!!(r.manualUnread||unreadCount(r))
 const inFolder=(f,r)=>f.id==='all'||(!f.exclude.includes(r.id)&&(f.types.includes(r.type)||f.include.includes(r.id)))
 const byId=id=>id==='all'?all:folders().find(f=>f.id===id)
 const fresh=()=>({id:'f_'+uid(),name:'',types:[],include:[],exclude:[],color:''})
 const on=(el,type,fn,opts={})=>el.addEventListener(type,fn,{...opts,signal})
 const make=(key,label,glyph,cl='')=>'<button type="button" class="cursor-interaction '+cl+'" data-fd="'+esc(key)+'" aria-label="'+esc(label)+'">'+(glyph?icon(glyph,21):'')+'<span>'+esc(label)+'</span></button>'
 const tool=(key,label,glyph,cl='')=>'<button type="button" class="cursor-interaction fdTool '+cl+'" data-fd="'+key+'" aria-label="'+esc(label)+'">'+icon(glyph,22)+'</button>'
 const rail=bar.querySelector('.folderScroll'),lens=rail.querySelector('.fdLens'),add=bar.querySelector('.folderNew')
 let selected='all',onlyUnread=false,signature='',lastTab,session,overlay,press,suppress=0,busy=false,origin,editor,base,revision,owner
 const findTab=id=>Array.from(rail.querySelectorAll('button')).find(b=>b.dataset.folder===id)
 function position(center=false){
   const b=findTab(selected)
   if(!b||!bar.offsetWidth)return
   const x=b.offsetLeft,w=b.offsetWidth
   lens.style.width=w+'px';lens.style.transform='translate3d('+x+'px,0,0)'
   if(center){
     const left=x-(rail.clientWidth-w)/2
     rail.scrollTo({left,behavior:reduced()?'instant':'smooth'})
   }
 }
 const observer=new ResizeObserver(()=>position(true));observer.observe(rail)
 function render(rooms,hidden,editing=false){
   if(owner&&owner!==doc().me)reset()
   const fs=folders()
   if(!byId(selected)){selected='all';onlyUnread=false}
   const chosen=hidden?all:byId(selected)
   bar.hidden=hidden||editing
   const content=rooms.filter(r=>inFolder(chosen,r))
   if(!bar.hidden){
     const parts=[all,...fs].map(f=>{
       const list=rooms.filter(r=>unread(r)&&inFolder(f,r)),n=list.length
       const badge=n?'<b class="'+(list.some(r=>!r.muted)?'':'silent')+'">'+(n>99?'99+':n)+'</b>':''
       const name=esc(f.name)
       return '<button type="button" class="cursor-interaction fdTab" data-folder="'+esc(f.id)+'" data-action="kind:'+esc(f.id)+'" aria-haspopup="menu" aria-label="'+name+(n?', с непрочитанными · '+n:'')+'"><span class="ell">'+name+'</span>'+badge+'</button>'
     }).join('')
     if(parts!==signature){
       const left=rail.scrollLeft
       signature=parts
       for(const el of Array.from(rail.querySelectorAll('button')))el.remove()
       rail.insertAdjacentHTML('beforeend',parts)
       rail.scrollLeft=left
     }
     for(const b of rail.querySelectorAll('button')){
       const current=selected===b.dataset.folder
       b.setAttribute('aria-pressed',String(current))
       b.classList.toggle('fdFiltered',current&&onlyUnread)
     }
     position(lastTab!==selected);lastTab=selected
   }
   const tag=r=>{
     if(hidden)return ''
     const f=chosen.color?chosen:chosen.id==='all'?fs.find(o=>o.color&&inFolder(o,r)):null
     return f?'<span class="fdLabel ell" data-tint="'+esc(f.color)+'">'+esc(f.name)+'</span>':''
   }
   return {id:chosen.id,list:onlyUnread&&!hidden?content.filter(unread):content,tag,
     invites:chosen.types.includes('group')&&(hidden||!onlyUnread),onlyUnread:!hidden&&onlyUnread}
 }
 function choose(id,filter=false){
   if(!byId(id))return
   const order=['all',...folders().map(f=>f.id)]
   const dx=order.indexOf(id)>=order.indexOf(selected)?12:-12
   selected=id;onlyUnread=filter
   rails.close();refreshList();rows.scrollTop=0;haptic()
   motion(rows,[{opacity:.55,transform:'translateX('+dx+'px)'},{opacity:1,transform:'none'}],210)
 }
 function release(){
   session?.abort();session=null;editor=null
   overlay?.remove();overlay=null
 }
 function close(){
   if(!overlay)return false
   release();layout.inert=false
   if(origin?.isConnected)origin.focus({preventScroll:true})
   origin=null;base=null;owner=null
   return true
 }
 function reset(){
   close();clearTimeout(press?.timer);press=null;suppress=0;busy=false;selected='all';onlyUnread=false
   signature='';lastTab=null;rail.scrollLeft=0
 }
 function back(){
   if(!overlay)return false
   if(busy)return true
   if(editor){editor.back();return true}
   return close()
 }
 function layer(type,html='',anchor){
   if(!overlay){
     base=folders().slice();revision=version();owner=doc().me
     origin=anchor||document.activeElement;layout.inert=true
   }else release()
   session=new AbortController()
   const el=overlay=document.createElement('div')
   el.className='fdLayer fd-'+type
   el.innerHTML=html;root.append(el)
   // A delayed click from the tab's long press can hit this new layer on release.
   // Only a new press inside the menu, or keyboard input, may activate an item.
   let awaitingPress=type==='context'
   el.onpointerdown=()=>{awaitingPress=false}
   el.onclick=e=>{
     e.stopPropagation()
     if(awaitingPress&&e.detail){e.preventDefault();el.querySelector('button:enabled')?.focus({preventScroll:true});return}
     if(busy||el!==overlay)return
     if(e.target===el&&!editor){back();return}
     const b=e.target.closest('button[data-fd]')
     if(b)dispatch(b.dataset.fd,b)
   }
   el.onkeydown=e=>{
     if(e.key==='Escape'){e.preventDefault();e.stopPropagation();back()}
   }
   return el
 }
 const errorText=e=>e?.status===409?'Папки изменились на другом устройстве. Откройте настройки заново.':e?.message||'Не удалось сохранить. Попробуйте ещё раз.'
 async function execute(fn){
   if(busy||!overlay)return
   const current=overlay
   const hint=overlay.querySelector('.fdError')
   if(hint)hint.hidden=true
   busy=true;current.setAttribute('aria-busy','true')
   try{await fn()}
   catch(e){
     if(current!==overlay)return
     if(e.status===409)await refresh(true).catch(()=>{})
     if(current!==overlay)return
     if(hint){hint.hidden=false;hint.textContent=errorText(e)}
     else{close();announce(errorText(e))}
   }finally{busy=false;current.removeAttribute('aria-busy')}
 }
 async function request(op,extra,reload=false){
   const current=overlay,actor=owner
   const result=await service.act({op,...extra,version:revision})
   if(!current||current!==overlay||signal.aborted||actor!==doc().me)return
   if(reload)await refresh(true)
   if(current===overlay&&!signal.aborted&&actor===doc().me)return result
 }
 async function commit(list,select=selected){
   if(list.length>30)throw Error('Можно создать до 30 папок')
   const saved=await request('setFolders',{folders:list},true)
   if(!saved)return
   close();choose(select,select===selected&&onlyUnread)
 }
 function edit(f,mode){
   const el=layer('editor')
   motion(el,[{opacity:.55,transform:'translateY(38px)'},{opacity:1,transform:'none'}],260)
   const save=async next=>{
     if(el!==overlay||busy)return
     busy=true
     try{
       const list=mode==='create'?[...base,next]:base.map(x=>x.id===f.id?next:x)
       await commit(list,next.id)
     }catch(err){
       if(err.status===409)await refresh(true).catch(()=>{})
       throw Error(errorText(err))
     }finally{busy=false}
   }
   editor=openFolderEditor({container:el,folder:{...f,types:[...f.types],include:[...f.include],exclude:[...f.exclude]},rooms:active(),mode,signal:session.signal,
     title,face,icon,esc,motion,haptic,save,back:()=>{if(!busy)close()}})
 }
 let focusId='all'
 function menu(id,anchor){
   if(overlay||disabled()||!byId(id))return
   focusId=id;rails.close()
   const f=byId(id),list=active().filter(r=>inFolder(f,r))
   const muted=list.length&&list.every(r=>r.muted)
   const unreadOnly=selected===id&&onlyUnread
   const items=id==='all'?make('create','Новая папка','FolderNew')+make('import','Добавить по коду','Link'):
     make('edit','Изменить папку','SquarePen')+make('add','Добавить чаты','Plus')
   const main=items+make('read','Прочитать всё','FolderRead')+make(muted?'unmute':'mute',muted?'Включить звук':'Выключить звук','Bell'+(muted?'':'Off'))+
     make('unread',unreadOnly?'Показать все чаты':'Только непрочитанные','UnreadChat')+
     (id==='all'?'':make('share','Поделиться','Link')+make('remove','Удалить папку','Trash2','fdRed'))
   const el=layer('context','<div role="menu" class="fdMenu" aria-label="'+esc(f.name)+'">'+main+'<hr>'+make('manage','Порядок папок','Order')+'</div>',anchor)
   const box=el.firstChild
   if(!list.length)box.querySelector('[data-fd=unmute],[data-fd=mute]').disabled=true
   if(!list.some(unread))box.querySelector('[data-fd=read]').disabled=true
   for(const node of box.querySelectorAll('button'))node.setAttribute('role','menuitem')
   const place=()=>{
     const a=anchor.getBoundingClientRect(),r=el.getBoundingClientRect(),w=box.offsetWidth,h=box.offsetHeight
     const x=Math.max(9,Math.min(r.width-w-9,a.left-r.left+a.width/2-w*.38))
     const y=Math.max(9,Math.min(r.height-h-9,a.bottom-r.top+6))
     box.style.left=x+'px';box.style.top=y+'px';box.style.transformOrigin=Math.max(12,Math.min(w-12,a.left-r.left+a.width/2-x))+'px top'
   }
   place();const size=new ResizeObserver(place);size.observe(el)
   session.signal.addEventListener('abort',()=>size.disconnect(),{once:true})
   motion(box,[{opacity:.12,transform:'scale(.78)'},{opacity:1,transform:'none'}],215)
   box.querySelector('button').focus({preventScroll:true})
   box.onkeydown=e=>{
     if(!['ArrowDown','ArrowUp'].includes(e.key))return
     const opts=Array.from(box.querySelectorAll('button:enabled'))
     e.preventDefault();opts[(opts.indexOf(document.activeElement)+(e.key==='ArrowDown'?1:-1)+opts.length)%opts.length]?.focus()
   }
   haptic()
 }
 function sheet(title,body,save=''){
   const header='<div class="fdHead">'+tool('cancel','Отмена','X')+'<h2 class="ell">'+esc(title)+'</h2>'+(save?tool(save,'Готово','Check','fdAccent'):'<i></i>')+'</div>'
   const el=layer('sheet','<section class="fdSheet" role="dialog" aria-modal="true" aria-label="'+esc(title)+'">'+header+'<div class="fdContent scroll">'+body+'<p class="fdError" role="alert" hidden></p></div></section>')
   motion(el.firstChild,[{opacity:.5,transform:'translateY(45px)'},{opacity:1,transform:'none'}],265)
   el.querySelector('button').focus({preventScroll:true})
   return el
 }
 let order=[]
 function manage(){
   order=folders().slice()
   const el=sheet('Папки чатов','<div class="fdGroup">'+make('create','Новая папка','FolderNew')+make('import','Добавить по коду','Link')+'</div><div class="fdOrder fdGroup"></div>','reorder')
   const group=el.querySelector('.fdOrder')
   order.forEach(f=>{
     const node=document.createElement('div')
     node.className='fdOrderLine'
     node.dataset.key=f.id
     node.innerHTML='<i data-tint="'+esc(f.color)+'"></i>'+make('change:'+f.id,f.name,'')+tool('up','Переместить выше','ChevronUp')+tool('down','Переместить ниже','ChevronDown')+tool('drag','Перетащите для изменения порядка','Grip')
     group.append(node)
   })
   const sync=()=>{
     const items=Array.from(group.children)
     order=items.map(b=>base.find(f=>f.id===b.dataset.key))
     items.forEach((b,i)=>{
       b.querySelector('[data-fd=up]').disabled=i===0
       b.querySelector('[data-fd=down]').disabled=i===items.length-1
     })
   }
   sync()
   const move=(b,next)=>{
     const before=new Map(Array.from(group.children,n=>[n,n.offsetTop]))
     if(next.offsetTop<b.offsetTop)next.before(b);else next.after(b)
     sync()
     for(const [n,y] of before)if(n.offsetTop!==y&&!n.classList.contains('held'))motion(n,[{transform:'translateY('+(y-n.offsetTop)+'px)'},{transform:'none'}],195)
   }
   let drag
   group.onclick=e=>{
     const b=e.target.closest('[data-fd=up],[data-fd=down]')
     if(!b||busy)return
     const row=b.parentNode
     const next=b.dataset.fd==='up'?row.previousElementSibling:row.nextElementSibling
     if(next){move(row,next);const dest=row.querySelector('[data-fd='+b.dataset.fd+']:enabled')||row.querySelector('button');dest.focus({preventScroll:true})}
   }
   group.onpointerdown=e=>{
     const b=e.target.closest('[data-fd=drag]')
     if(!b||e.button!==0||busy)return
     const row=b.parentNode
     group.setPointerCapture(e.pointerId)
     drag={row,id:e.pointerId,start:e.clientY-row.getBoundingClientRect().top}
     row.classList.add('held');haptic()
   }
   group.onpointermove=e=>{
     if(!drag||drag.id!==e.pointerId)return
     const b=drag.row,y=e.clientY-drag.start,scroll=group.parentNode,rect=scroll.getBoundingClientRect()
     if(e.clientY<rect.top+30)scroll.scrollTop-=10
     if(e.clientY>rect.bottom-30)scroll.scrollTop+=10
     // Sibling boxes animate after swapping. Hit-test their stable layout slots.
     const top=group.getBoundingClientRect().top
     const hit=Array.from(group.children).find(n=>n!==b&&Math.abs(top+n.offsetTop-y)<n.offsetHeight*.50)
     if(hit)move(b,hit)
     b.style.transform='none';b.style.transform='translateY('+(y-b.getBoundingClientRect().top)+'px)'
   }
   group.onpointerup=group.onpointercancel=group.onlostpointercapture=()=>{
     if(!drag)return
     const b=drag.row,from=b.style.transform
     drag=null;b.style.transform='';b.classList.remove('held')
     motion(b,[{transform:from||'none'},{transform:'none'}],165)
   }
 }
 async function share(){
   const data=await request('shareFolder',{folder:focusId})
   if(!data)return
   const el=sheet('Поделиться папкой','<h3>'+esc(byId(focusId).name)+'</h3><p>В копии будут правила папки и общие группы. Личные переписки останутся у вас.</p>'+
     '<input class="fdCode" aria-label="Код папки" readonly value="'+esc(data.code)+'">'+
     make('copy',allowExternal?'Скопировать код':'Выделить код','Copy','fdPrimary')+
     make('send','Отправить в чат','Forward','fdPrimary fdSend')+
     '<p>Код действует 7 дней или до изменения папок.</p>')
   el.querySelector('input').onclick=e=>e.target.select()
 }
 function recipientPicker(code){
   const {rooms,users,me}=doc()
   const targets=new Map(),direct=new Set()
   const chats=rooms.filter(r=>!r.hidden).sort((a,b)=>(b.pinnedAt||0)-(a.pinnedAt||0)||(b.messages.at(-1)?.ts||0)-(a.messages.at(-1)?.ts||0))
   for(const r of chats){
     const user=r.type==='direct'?peer(r):null
     if(user)direct.add(user.id)
     targets.set('room:'+r.id,{chat:r,user,name:title(r),room:r.id})
   }
   for(const user of users){
     if(user.id!==me&&!direct.has(user.id))targets.set('user:'+user.id,{user,name:user.name})
   }
   const el=sheet('Отправить в чат',
     '<label class="fdFind">'+icon('Search',19)+'<input type="search" class="fdRecipientSearch" placeholder="Чаты и сотрудники" aria-label="Поиск чатов и сотрудников" autocomplete="off"></label>'+
     '<div class="fdTargets scroll" role="group" aria-label="Получатель"></div>'+
     make('confirmSend','Отправить','Forward','fdPrimary fdSend'))
   el.classList.add('fd-picker')
   const search=el.querySelector('input'),list=el.querySelector('.fdTargets')
   const submit=el.querySelector('[data-fd=confirmSend]'),hint=el.querySelector('.fdError')
   let picked=null
   function select(target){
     picked=target
     for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(targets.get(b.dataset.target)===target))
     submit.disabled=!target
     const label=target?'Отправить · '+target.name:'Отправить'
     submit.setAttribute('aria-label',label)
     submit.querySelector('span').textContent=label
     hint.hidden=true
   }
   function draw(){
     const q=search.value.trim()
     let html='',staff=false,keep=false
     for(const [key,target] of targets){
       const {chat,user,name}=target
       if(q&&!(user?staffMatch(user,q,match):match(name,q)))continue
       if(!chat&&!staff){staff=true;html+='<h3>Сотрудники</h3>'}
       if(target===picked)keep=true
       const label=user?(user.username?'@'+user.username.replace(/^@/,''):'Личный чат'):'Группа'
       html+='<button type="button" class="fdTarget cursor-interaction" data-target="'+esc(key)+'">'+
         (chat?face(chat,42):ava(user,42))+'<span><strong class="ell">'+esc(name)+'</strong><small class="ell">'+esc(label)+(chat?.archived?' · В архиве':'')+'</small></span>'+
         '<i aria-hidden="true">'+icon('Check',15)+'</i></button>'
     }
     list.innerHTML=html||'<p role="status">Ничего не найдено</p>'
     list.scrollTop=0
     select(keep?picked:null)
   }
   search.oninput=draw
   list.onclick=e=>{
     const b=e.target.closest('button[data-target]')
     if(!b||busy)return
     select(targets.get(b.dataset.target));haptic()
   }
   submit.onclick=e=>{
     e.stopPropagation()
     if(!picked||busy)return
     const target=picked
     execute(async()=>{
       search.disabled=submit.disabled=true
       try{
         if(!target.room){
           const created=await request('direct',{user:target.user.id})
           if(!created)return
           target.room=created.room
         }
         // Retry this delivery with the same nonce even if only the refresh failed.
         target.nonce=target.nonce||uid()
         const sent=await request('send',{room:target.room,nonce:target.nonce,folderCode:code},true)
         if(!sent)return
         close();openSent(sent.room);announce('Папка отправлена')
       }finally{search.disabled=submit.disabled=false}
     })
   }
   draw()
 }
 function confirmRemoval(){
   sheet('Удалить папку?','<h3>'+esc(byId(focusId).name)+'</h3><p>Все чаты и сообщения сохранятся.</p>'+make('delete','Удалить папку','Trash2','fdRed fdPrimary'))
 }
 function importer(){
   const el=sheet('Добавить по коду','<input class="fdCode" aria-label="Код папки" placeholder="Код папки" maxlength="64" autocomplete="off" autocapitalize="off">'+make('preview','Посмотреть папку','ChevronRight','fdPrimary'))
   el.querySelector('input').focus()
   el.querySelector('input').onkeydown=e=>{if(e.key==='Enter')dispatch('preview')}
 }
 function dispatch(key,b){
   const f=byId(focusId)
   if(key==='cancel'){back();return}
   if(key==='create'){edit(fresh(),'create');return}
   if(key.startsWith('change:')){const item=byId(key.slice(7));if(item)edit(item,'edit');return}
   if(key==='manage'){manage();return}
   if(key==='import'){importer();return}
   if(key==='preview'){
     execute(async()=>{
       const code=overlay.querySelector('.fdCode').value.trim()
       if(!code)throw Error('Введите код папки')
       const data=await request('previewFolder',{code})
       if(!data)return
       if(byId(data.folderId)){close();choose(data.folderId);return}
       edit({...data.folder,id:data.folderId},'create')
     });return
   }
   if(key==='copy'){
     const input=overlay.querySelector('.fdCode');input.focus();input.select()
     if(allowExternal)staffCopy(input.value,true,t=>b.querySelector('span').textContent=t)
     return
   }
   if(key==='send'){recipientPicker(overlay.querySelector('.fdCode').value);return}
   if(key==='reorder'){
     if(order.every((x,i)=>x.id===base[i]?.id))close()
     else execute(()=>commit(order))
     return
   }
   if(!f)return
   if(key==='edit'||key==='add'){edit(f,key);return}
   if(key==='read'||key==='mute'||key==='unmute'){
     execute(async()=>{
       if(!await request('folderAction',{folder:f.id,action:key},true))return
       close()
       announce(key==='read'?'Все чаты отмечены прочитанными':key==='mute'?'Звук выключен':'Звук включён')
     });return
   }
   if(key==='unread'){close();choose(f.id,selected!==f.id||!onlyUnread);return}
   if(key==='remove'){confirmRemoval();return}
   if(key==='delete')execute(()=>commit(base.filter(x=>x.id!==f.id),selected===f.id?'all':selected))
   if(key==='share')execute(share)
 }
 function tab(id){
   if(overlay||disabled())return
   if(id!==selected)choose(id)
   else if(onlyUnread)choose(id,false)
   else menu(id,findTab(id))
 }
 function cancel(){clearTimeout(press?.timer);press=null}
 on(rail,'pointerdown',e=>{
   const b=e.target.closest('[data-folder]')
   if(!b||e.button!==0||!e.isPrimary)return
   cancel();suppress=0
   press={x:e.clientX,y:e.clientY,left:rail.scrollLeft}
   press.timer=setTimeout(()=>{if(b.isConnected){suppress=performance.now()+650;menu(b.dataset.folder,b)}cancel()},430)
 })
 on(rail,'pointermove',e=>{
   if(!press)return
   const dx=e.clientX-press.x
   if(Math.hypot(dx,e.clientY-press.y)>8){
     clearTimeout(press.timer)
     if(e.pointerType==='mouse'&&e.buttons===1){
       rail.setPointerCapture(e.pointerId);rail.scrollLeft=press.left-dx;suppress=performance.now()+350
     }
   }
 })
 for(const event of ['pointerup','pointercancel','lostpointercapture','pointerleave'])on(rail,event,cancel)
 on(rail,'click',e=>{if(performance.now()<suppress){e.preventDefault();e.stopImmediatePropagation()}}, {capture:true})
 on(rail,'contextmenu',e=>{
   const b=e.target.closest('[data-folder]');if(!b)return
   e.preventDefault();cancel();menu(b.dataset.folder,b)
 })
 on(rail,'keydown',e=>{
   if(e.key==='ContextMenu'||e.key==='F10'&&e.shiftKey){e.preventDefault();menu(e.target.dataset.folder,e.target)}
 })
 on(rail,'wheel',e=>{
   if(!e.deltaX&&e.deltaY&&!e.ctrlKey&&rail.scrollWidth>rail.clientWidth){rail.scrollLeft+=e.deltaY;e.preventDefault()}
 },{passive:false})
 on(add,'click',e=>{e.stopPropagation();if(!disabled()){rails.close();manage()}})
 signal.addEventListener('abort',()=>{reset();observer.disconnect()},{once:true})
 return {back,close,reset,tab,choose,render,active:()=>!!overlay}
}
