function mountTeam(root,service,host={}){
 const $=(s,el=root)=>el.querySelector(s), $$=(s,el=root)=>Array.from(el.querySelectorAll(s))
 const esc=x=>String(x??'').replace(/[<>"'&]/g,k=>({'<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;','&':'&amp;'}[k]))
 const svg=(name,size=21)=>`<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[name]||''}</svg>`
 const icon=(name,size=21)=>name==='Copy'
   ?'<i class="copyGlyph" aria-hidden="true">'+svg(name,size)+svg('Check',size)+'</i>'
   :svg(name,size)
 const btn=(act,label,content,cl='',attrs='')=>`<button class="cursor-interaction ${cl}" type="button" aria-label="${esc(label)}" data-action="${esc(act)}" ${attrs}>${content}</button>`
 const ib=(act,label,name,cl='',size=21)=>btn(act,label,icon(name,size),'ic '+cl)
 const empty=(text,ic='MessagesSquare')=>`<div class="blank">${icon(ic,30)}<span>${esc(text)}</span></div>`
 const names={op:'Оператор',driver:'Водитель',owner:'Владелец',star:'Старший'}
 const haptic=()=>{try{host.haptic?.()}catch{}}
 const role=u=>names[u?.role]||'Сотрудник'
 const ell=t=>`<span class="ell">${esc(t)}</span>`
 const uid=()=>globalThis.crypto?.randomUUID?.()||String(Date.now())+'-'+Math.random().toString(36).slice(2)
 const now=d=>new Date(d).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'})
 const day=d=>{const t=new Date(d),z=new Date();if(t.toDateString()===z.toDateString())return 'Сегодня';z.setDate(z.getDate()-1);return t.toDateString()===z.toDateString()?'Вчера':t.toLocaleDateString('ru-RU',{day:'numeric',month:'short'})}
 const duration=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0')
 const bytes=t=>t>=1048576?(t/1048576).toFixed(1)+' МБ':Math.ceil(t/1024)+' КБ'
 const match=(s,q)=>String(s||'').toLocaleLowerCase().includes(q.trim().toLocaleLowerCase())
 const blobUrls=new Map(),storage=new Map(),history=new Map(),limit=new Set(),openTexts=new Set()
 let db,me,id=null,playGeneration=0,sceneGeneration=0,filter='',lastScreen=null,reply=null,editing=null,rec=null,modal='',selected=new Set(),gname='',query='',busy=false,sending=false,track=null,sequence=0,notimer,oldFeed='',destroyed=false,serial=0,reloadTimer,menuId=null, nonce='',fileDraft=null,loaded=false,rate=1
 const get=u=>db.users.find(t=>t.id===u)||{id:u,name:'Сотрудник'}
 const room=()=>db?.rooms.find(r=>r.id===id)
 const inviteOnly=u=>u?.inviteOnly||u?.role==='owner'
 const peer=r=>get(r.members.find(u=>u!==me))
 const title=r=>r.type==='group'?r.name:peer(r).name
 const group=r=>r?.type==='group'
 const messages=r=>[...(history.get(r.id)||[]),...r.messages]
 const msg=k=>room()&&messages(room()).find(m=>m.id===+k)
 // Keep deletion records for pagination and read boundaries, never for presentation.
 const latest=r=>r.messages.findLast(m=>!m.deleted)||history.get(r.id)?.findLast(m=>!m.deleted)
 const sub=r=>group(r)?members(r.members.length):role(peer(r))
 const members=n=>n+' '+(n%100>=11&&n%100<=14?'участников':n%10===1?'участник':n%10>=2&&n%10<=4?'участника':'участников')
 const tick=(r,m)=>!m||m.author!==me?'':icon(r.members.some(u=>u!==me&&Number(r.since?.[u]||0)<m.id&&Number(r.read?.[u])>=m.id)?'CheckCheck':'Check',16)
 const type=f=>!f?'':f.voice?'voice':f.mime?.startsWith('image/')?'image':f.mime?.startsWith('video/')?'video':f.mime?.startsWith('audio/')?'audio':'file'
 const summary=m=>!m?'Начните переписку':m.deleted?'':m.text||({voice:'Голосовое · '+duration(Math.round(m.file?.duration||0)),image:'Фото',video:m.file?.round?'Видеосообщение · '+duration(Math.ceil(m.file.duration)):'Видео',audio:'Аудио',file:m.file?.name})[type(m.file)]||''
 function ava(u,size=45){
   if(isProfilePicture(u.contact?.picture))return `<span class="ava tone3" style="--av:${size}px" aria-hidden="true"><img alt="" src="${esc(u.contact.picture)}"></span>`
   const pic=service.demo||service.testPhotos?u.photo:null
   const source=host.avatarURL?.(u.id)
   if(source){
     try{
       const url=new URL(source,document.baseURI)
       if(url.protocol==='https:'||url.protocol==='blob:')return `<span class="ava tone3" style="--av:${size}px" aria-hidden="true">${esc(Array.from(u.name||'?')[0])}<img alt="" decoding="async" referrerpolicy="no-referrer" src="${esc(url.href)}"></span>`
     }catch{}
   }
   const c=String(u.id).codePointAt(String(u.id).length-1)%5
   const photo=Number.isInteger(pic)&&pic>=0?`background-image:var(--people);background-position:${pic%3*50}% ${Math.floor(pic/3)*50}%`:''
   return `<span class="ava tone${c}" style="--av:${size}px;${photo}" aria-hidden="true">${photo?'':esc(Array.from(u.name||'?')[0])}</span>`
 }
 function face(r,size=46){
   if(!group(r))return ava(peer(r),size).replace('class="ava ',peer(r).online?'class="ava online ':'class="ava ')
   if(isProfilePicture(r.picture))return `<span class="ava ga tone3" style="--av:${size}px" aria-hidden="true"><img alt="" src="${esc(r.picture)}"></span>`
   const tone=Array.from(r.name).reduce((n,c)=>(n*31+c.codePointAt(0))%5,0)
   const parts=r.name.match(/[\p{L}\p{M}\p{N}]+/gu)
   let initials=parts?.slice(0,2).map(s=>Array.from(s.toLocaleUpperCase())[0]).join('')
   if(!initials)initials=globalThis.Intl?.Segmenter?new Intl.Segmenter('ru').segment(r.name.trim()).containing(0)?.segment||'•':'•'
   return `<span class="ava ga tone${tone}" aria-hidden="true" style="--av:${size}px">${esc(initials)}</span>`
 }
 function announce(text){
   if(destroyed)return
   const el=$('.note');if(!el)return;el.textContent=text;el.hidden=false;clearTimeout(notimer);notimer=setTimeout(()=>el.hidden=true,3200)
 }
 function fail(e){announce(e.status===401?'Сеанс завершён. Откройте раздел заново.':e.name==='AbortError'||e instanceof TypeError?'Нет связи. Повторите попытку.':e.message||'Ошибка. Попробуйте ещё раз.')}
 let playback,hub,profile,groupProfile,callProfile,inboxSearch,inboxTools,editRooms=false,leaving=null,archived=false,folders,hideIntent=null
 // Only a hosting application knows the route that opened the messenger.
 const exitButton=typeof host.leaveSection==='function'
   ?btn('leaveSection','Вернуться в AMBAR',icon('ChevronLeft',23),'ic glass exitTeam','title="Вернуться в AMBAR"'):''
 let returning=false
 async function exitTeam(){
   if(returning||destroyed||!exitButton)return
   if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или редактирование сообщения')
   if(editRooms)setEditRooms(false)
   returning=true
   try{
     haptic();presence.idle();stopTrack();profile.pause()
     await host.leaveSection()
   }finally{returning=false}
 }
 function shell(){
  root.innerHTML=`<div class="layout" data-view="calls"><aside class="inbox">
    <div class="ibhead">${ib("archiveBack","Все чаты","ChevronLeft","glass archiveBack")}<div class="inboxStart">${exitButton}${btn('editRooms','Править','<span>Править</span>','editRooms glass','aria-pressed="false"')}</div><h1><span class="inboxTitle">Чаты</span></h1>${ib('archiveMore','Действия с архивом','Ellipsis','glass archiveMore')}${ib('new','Новый чат','SquarePen','newChat',21)}</div>
    <div class="find" role="search">${icon('Search',18)}<input type="search" aria-label="Поиск чатов и сообщений" placeholder="Поиск" maxlength="160" autocomplete="off" enterkeyhint="search" spellcheck="false">${btn('clearFind','Очистить поиск',icon('X',16),'clearFind','hidden')}</div>
    <div class="chatKinds" role="group" aria-label="Папки чатов" hidden><div class="folderScroll"><i class="fdLens"></i></div><button class="folderNew cursor-interaction" aria-label="Настроить папки" type="button">${icon('FolderNew',20)}</button></div>
    <div class="invShelf" hidden></div>
    <div class="scroll rows"></div>
    <div class="roomTools glass" role="group" aria-label="Действия с чатами" hidden>${btn('roomsRead','Прочитать все',icon('CheckCheck',23)+'<span>Прочитать</span>')}${btn('roomsArchive','В архив','В архив')}${btn('roomsDelete','Удалить','Удалить')}</div>
    <div class="roomUndo" role="status" hidden>${icon('BoxIn',20)}<span></span>${btn('roomsUndo','Отменить','Отменить')}</div></aside>
    <main class="room"></main>
    <section class="hubPane"></section>
    <div class="hubDetail"></div>
    <div class="hubDock">
      <nav class="hubTabs glass" aria-label="Разделы"></nav>
      <button type="button" class="accountDock cursor-interaction glass" data-action="myAccount" aria-label="Мой профиль" hidden></button>
    </div>
    <div class="overlay" hidden></div><div class="note" role="status" hidden></div></div>`
  playback=wirePlayback({root,gap,bottom,signal:events.signal,service,get,duration,haptic,announce,
    groupName(rid){
      const r=db.rooms.find(x=>x.id===rid)
      return group(r)?r.name:''
    },
    canPlay(rid,m){
      if(destroyed||root.inert||document.hidden||rec?.active()||host.isCallActive?.())return false
      if(!m)return true
      const r=db.rooms.find(x=>x.id===rid)
      if(!r||r.hidden||m.id<=Number(r.since?.[me]||0))return false
      const latest=messages(r).find(x=>x.id===m.id)
      return latest?!latest.deleted&&latest.file?.id===m.file.id:m.id<r.messages[0]?.id
    },
    queue(rid){
      const r=db.rooms.find(x=>x.id===rid)
      return r?messages(r).filter(m=>!m.deleted&&type(m.file)==='audio'):[]
    },
    jump(rid,mid){
      if(busy||sending||destroyed||leaving||rec?.active()||fileDraft||editing)return
      if(!db.rooms.some(r=>r.id===rid&&!r.hidden))return stopTrack()
      closeOverlay();folders.close();themes.close();callProfile.release();profile.release()
      threadSearch.close()
      if(id!==rid||hub.page()!=='chats')showRoom(rid)
      if(id===rid)route('jump',String(mid)).catch(fail)
    },
    finished(prev){
      if(playingRound&&$('video',playingRound)===prev.media)resetRound()
      if(track?.audio===prev.media)updatePlay()
    }
  })
  playback.listen(item=>{
    track=item?.file.voice?{room:item.room,id:item.id,audio:item.media}:null
    if(track){rate=track.audio.playbackRate;updatePlay()}
    if(playingRound?.isConnected)updateRound(playingRound)
  })
  inboxSearch=wireInboxSearch({service,signal:events.signal,getData:()=>db,get,esc,icon,btn,face,title,day,now,empty})
  const find=$('.inbox .find input')
  $('.inbox .find').onclick=e=>{if(!e.target.closest('button'))find.focus()}
  find.oninput=()=>{if(db)setFilter(find.value)}
  find.onkeydown=e=>{
    if(e.isComposing)return
    if(e.key==='Enter')find.blur()
    if(e.key==='Escape'&&find.value){e.preventDefault();e.stopPropagation();setFilter('')}
  }
  inboxTools=wireInboxTools({root,signal:events.signal,btn,icon,esc,unreadCount,haptic,motion,reduced,rails,refreshList,act,confirm,
    setEditRooms,folder,title,announce,
    canPull:()=>!editRooms&&!archived&&!busy&&!modal&&!sending&&!leaving,
    canChange(op,items){
      if(op!=='read'&&items.some(i=>i.room===id)&&(rec?.active()||editing||fileDraft)){
        announce('Сначала завершите запись или отправку сообщения')
        return false
      }
      return true
    },
    cleared(op,items){
      if(op!=='read'&&items.some(i=>i.room===id))showRoom(null)
      if(op==='hide')for(const i of items)storage.delete(i.room)
    }
  })
  folders=wireChatFolders({root,copyText,bar:$('.chatKinds'),signal:events.signal,icon,esc,uid,title,face,ava,peer,match,
    openSent(rid){if(!rec?.active()&&!fileDraft&&!editing)showRoom(rid)},unreadCount,haptic,motion,reduced,allowExternal:externalSharing,
    getData:()=>db,refreshList,refresh,service,rails,announce,
    canPage:()=>!filter&&!archived&&hub.page()==='chats',
    previewPage,
    disabled:()=>busy||sending||leaving||rec?.active()||!db||destroyed||modal||themes.active()})
  const dial=(uid,kind)=>route('dial',uid,kind)
  hub=wireHub({root,host,exitButton,profile:uid=>openCallProfile(uid),dial,$,$$,btn,ib,ava,icon,esc,day,now,role,lastSeen,duration,match,empty,motion,getData:()=>db,signal:events.signal,showRoom,closeOverlay,haptic,announce})
  callProfile=wireCallProfile({root,host,signal:events.signal,getData:()=>db,ava,icon,esc,day,now,role,duration,motion,reduced,haptic,
    canCall:hub.enabled,dial,select:hub.selectContact,onReturn(){hub.render();host.onChange?.({page:'calls',role:get(me).role})}
  })
  profile=wirePerson({root,copyText,service,host,getData:()=>db,icon,esc,btn,ava,role,lastSeen,summary,type,day,now,bytes,duration,motion,signal:events.signal,
    playback,announce,haptic,fail,allowExternal:externalSharing,canCall:hub.enabled,select:hub.selectContact,
    dial,saveContact:(user,patch)=>act('editContact',{user,...patch}),
    async openThread(user,rid,mid){
      if(!rid||db.rooms.find(r=>r.id===rid)?.hidden)await act('direct',{user},'go')
      else if(id!==rid)showRoom(rid)
      if(mid&&id===rid)await route('jump',String(mid))
      if(!destroyed)host.onChange?.({page:'dialog',role:get(me).role})
    },
    searchThread(r,user,leaveProfile){
      if(!r||r.id!==id&&(fileDraft||editing||rec?.active()))return
      if(id!==r.id)showRoom(r.id)
      leaveProfile()
      if(id===r.id&&!destroyed)threadSearch.open()
    },
    themePicker(r,user,leaveProfile){
      if(r&&id!==r.id)showRoom(r.id)
      return themes.open({r,user,leaveProfile,exists:key=>db.rooms.some(t=>t.id===key&&!t.hidden)})
    },
    async clearThread(rid,before){
      const same=id===rid,actor=me,draft=same&&!editing?$('.entry')?.value:storage.get(rid)?.text
      const pending=same?fileDraft:null
      await act('clearHistory',{room:rid,before})
      if(destroyed||actor!==me)return
      const next=db.rooms.find(r=>r.id===rid)
      if(!next||!(next.since?.[me]>=before))throw Error('Не удалось очистить историю')
      if(draft)storage.set(rid,{text:draft,reply:null})
      if(same&&rid===id){
        $('.entry').value=draft||'';fileDraft=pending
        editing=null;reply=null;nonce='';renderRef();fit()
      }
      refreshList()
    },
    onReturn(){if(!destroyed){readLast();host.onChange?.({page:id?'dialog':hub.page(),role:get(me).role})}}
  })
  groupProfile=wireGroupProfile({root,signal:events.signal,room,getData:()=>db,get,esc,icon,btn,ava,face,
    role,lastSeen,members,service,summary,day,now,motion,haptic,fail,closeEditor:closeOverlay,
    onReturn(){if(!destroyed&&room()){readLast();host.onChange?.({page:'dialog',role:get(me).role})}}
  })
  hub.showTab('calls',false)
 }
 function openCallProfile(uid,origin){
   if(busy||sending||destroyed||leaving||!db||profile.active()||hub.page()!=='calls')return
   if(!db.users.some(u=>u.id===uid&&u.id!==me))return
   if(modal)closeOverlay()
   if(host.openCallProfile)return host.openCallProfile(uid)
   callProfile.open(uid,origin)
 }
 function openPerson(uid,fromThread=false,origin){
   if(!fromThread&&hub.page()==='calls')return openCallProfile(uid,origin)
   if(busy||sending||destroyed||leaving||rec?.active()||!db)return
   if(profile.active()&&(hub.page()!=='contacts'||!$('.hubDetail').clientWidth))return
   if(modal)closeOverlay()
   const current=room()
   const inSameChat=current&&!group(current)&&peer(current)?.id===uid&&hub.page()==='chats'
   presence.idle();closeAttach();profile.open(uid,fromThread||!!inSameChat,origin)
 }
 function setFilter(value,render=true){
   rails.close()
   const input=$('.inbox .find input')
   if(input.value!==value)input.value=value
   $('.inbox .clearFind').hidden=!value
   filter=value.trim()
   if(render){refreshList();$('.rows').scrollTop=0}
 }
 function setEditRooms(value){
   rails.close()
   openingHit=null
   editRooms=value
   const el=$('.editRooms')
   el.setAttribute('aria-pressed',String(value))
   el.setAttribute('aria-label',value?'Готово':'Править')
   $('span',el).textContent=value?'Готово':'Править'
   $('.inbox').classList.toggle('editingRooms',value)
   $('.roomTools').hidden=!value
   $('.layout').classList.toggle('archiveOpen',archived)
   if(db)refreshList()
 }
 function folder(next){
   rails.close()
   const change=()=>{
     archived=next;setFilter('',false)
     $('.inbox').classList.toggle('archived',next)
     $('.inboxTitle').textContent=next?'Архив':'Чаты'
     setEditRooms(false);$('.rows').scrollTop=0
   }
   if(next===archived)change()
   else inboxTools.transition(next,change)
 }
 const unreadCount=r=>r.unread??r.messages.filter(x=>x.author!==me&&!x.deleted&&x.id>(r.read?.[me]||0)).length
 const badgeCount=r=>!r||r.archived||r.muted||r.hidden?0:Math.max(r.manualUnread?1:0,unreadCount(r))
 // Keep each folder's rows and scroll offset independent. Detached pages are
 // never interactive or searchable and are reconciled on the next visit.
 const folderPages=new Map()
 let activePage
 function resetPages(){
   folderPages.clear();activePage=null;lastScreen=null
 }
 function pageKey(view){return (view.onlyUnread?'unread:':'folder:')+view.id}
 function previewPage(view){
   const hidden=db.rooms.filter(r=>r.archived&&!r.hidden)
   const hasArchive=view.id==='all'&&!view.onlyUnread&&!!hidden.length&&inboxTools.archiveVisible(!view.list.length)
   const html=listContent(view,hasArchive?hidden:[],[],Infinity)||empty('В папке пока нет чатов','MessageCircle')
   return {html,top:folderPages.get(pageKey(view))?.top||0,hasArchive}
 }
 function activatePage(view){
   const key=filter?'search':archived?'archive':pageKey(view)
   if(activePage?.key===key)return
   const rows=$('.rows')
   if(activePage?.cache){
     const fragment=document.createDocumentFragment(),top=rows.scrollTop
     while(rows.firstChild)fragment.append(rows.firstChild)
     folderPages.set(activePage.key,{id:activePage.id,fragment,top,html:lastScreen})
   }
   const page=folderPages.get(key)
   folderPages.delete(key)
   if(page)rows.replaceChildren(page.fragment)
   else rows.replaceChildren()
   activePage={key,id:view.id,cache:!filter&&!archived}
   lastScreen=page?.html??null
   return page?.top||0
 }
 function refreshList(){
  const unread=db.rooms.reduce((n,r)=>n+badgeCount(r),0)
  hub.update(unread)
  const badge=$('header .backCount')
  if(badge){
    const others=unread-badgeCount(room())
    badge.hidden=others<=0
    badge.textContent=others>999?'999+':String(others)
  }
  const hidden=db.rooms.filter(r=>r.archived&&!r.hidden)
  const visibleRooms=db.rooms.filter(r=>!r.hidden&&!!r.archived===archived)
  const currentFolder=folders.render(visibleRooms,archived)
  // This is a shared inbox control. Never move it with a folder or archive row.
  const shelf=$('.inbox>.invShelf')
  const invites=archived?[]:db.invites.filter(r=>match(r.name,filter))
  const invitation=invitationRow({invites,btn,icon,esc,face,get})
  if(shelf._source!==invitation){
    shelf.innerHTML=invitation
    shelf.hidden=!invitation
    shelf._source=invitation
  }
  const restore=activatePage(currentFolder)
  for(const [key,p] of folderPages){
    if(p.id!=='all'&&db.folders&&!db.folders.some(f=>f.id===p.id))folderPages.delete(key)
  }
  applyList(currentFolder,listContent(currentFolder,hidden,visibleRooms),restore===undefined)
  if(restore!==undefined)$('.rows').scrollTop=restore
 }
 function listContent(currentFolder,hidden,available,limit=0){
  const list=currentFolder.list.filter(r=>!filter||match(title(r),filter)||!group(r)&&staffMatch(peer(r),filter,match))
      .sort((a,b)=>(b.pinnedAt||0)-(a.pinnedAt||0)||(latest(b)?.ts||0)-(latest(a)?.ts||0)||
        (!latest(a)?title(a).localeCompare(title(b),'ru'):0))
  const hasArchive=!archived&&currentFolder.id==='all'&&!currentFolder.onlyUnread&&!!hidden.length&&!filter
  if(!limit)inboxTools.update(me,editRooms,archived,list,hasArchive,available)
  let html=hasArchive?inboxTools.archiveRow(hidden):''
  for(const r of limit?list.slice(0,limit):list){
   const m=latest(r)
   const un=unreadCount(r),unseen=!!(un||r.manualUnread)
   const prefix=m&&group(r)?'<span class="previewAuthor">'+esc(m.author===me?'Вы':get(m.author).name)+'</span>':''
   const draft=storage.get(r.id)?.text,pinned=!!r.pinnedAt
   const badgeIcon=m?.file?icon(({voice:'Mic',image:'Image',video:'HubVideo',audio:'Music',file:'FileText'})[type(m.file)],16):''
   const line=activity(r)||(draft&&r.id!==id?`<em>Черновик</em> ${esc(draft)}`:prefix+badgeIcon+esc(m||group(r)?summary(m):sub(r)))
   const name=title(r),when=m?day(m.ts)==='Сегодня'?now(m.ts):day(m.ts):''
   const checked=inboxTools.selected(r.id)
   const check=editRooms?'<span class="roomCheck" aria-hidden="true">'+(checked?icon('Check',17):'')+'</span>':''
   const badge=(un?`<b class="count rowUnread">${un>999?'999+':un}</b>`:r.manualUnread?'<b class="count rowUnread dot" aria-label="Не прочитано"></b>':'')
   const attrs=`data-rid="${esc(r.id)}" `+(editRooms?'aria-pressed="'+checked+'"':'')
   const label=editRooms?'Выбрать · '+name:name
   const muted=r.muted?'<span class="rowMuted" aria-label="Без звука">'+icon('SoundOff',15)+'</span>':''
   const pinMark=pinned?'<span class="pinnedChat rowPin" aria-label="Закреплён">'+icon('Pin',16)+'</span>':''
   const first='<span class="row"><strong class="ell">'+esc(name)+'</strong>'+muted+currentFolder.tag(r)+'<time>'+tick(r,m)+esc(when)+'</time></span>'
   const preview='<span class="row"><span class="prv ell">'+line+'</span><span class="rowState">'+badge+pinMark+'</span></span>'
   const content=btn((editRooms?'pickRoom:':'room:')+r.id,label,check+face(r,56)+'<span class="col">'+first+preview+'</span>','chatRow '+(r.id===id?'active ':'')+(unseen?'hasUnread ':'')+(pinned?'pinned':''),attrs)
   html+=rails.markup(r,content,unseen,editRooms||!!limit)
  }
  return html
 }
 function applyList(currentFolder,html,samePage){
  const target=$('.rows')
  const hits=inboxSearch.update(filter,archived,!!html)
  if(hits&&html)html='<h2 class="gsTitle">Чаты</h2>'+html
  if(html===lastScreen&&!!hits===!!$('.gsResults',target))return
  const prev=new Map($$('.swipeRow,.archiveSlot',target).map(el=>[el.dataset.key,el]))
  const visible=samePage&&target.clientHeight&&!reduced()&&!folders.turning()
  const positions=new Map()
  if(visible)for(const [key,el] of prev)positions.set(key,el.offsetTop)
  const fragment=document.createElement('template')
  fragment.innerHTML=hits?html:html||empty(archived?'В архиве пока нет чатов':currentFolder.onlyUnread?'Нет непрочитанных чатов':currentFolder.id!=='all'?'В папке пока нет чатов':'Создайте первый чат',filter?'Search':'MessageCircle')
  const next=Array.from(fragment.content.children)
  if(hits)next.push(hits)
  next.forEach((node,i)=>{
    const old=prev.get(node.dataset.key)
    if(old&&old._source===node.outerHTML)node=old
    else if(node!==hits)node._source=node.outerHTML
    const here=target.children[i]
    if(here!==node)target.insertBefore(node,here||null)
  })
  while(target.childElementCount>next.length)target.lastElementChild.remove()
  if(visible&&!filter)for(const row of $$('.swipeRow',target)){
    const y=positions.get(row.dataset.key)
    if(y!=null&&row.offsetTop!==y){
      const shift=Math.max(-target.clientHeight,Math.min(target.clientHeight,y-row.offsetTop))
      motion(row,[{transform:'translateY('+shift+'px)'},{transform:'none'}],325)
    }
  }
  lastScreen=html;rails.reconcile()
 }
 function headerKey(r){
  return JSON.stringify([title(r),r.members,r.pending,r.owner,group(r)?r.picture:[peer(r).photo,peer(r).contact?.picture]])
 }
 function chatTop(r){
  const name=title(r),picture=group(r)?face(r,38):ava(peer(r),38)
  const label=`<span class="col"><strong class="ell">${esc(name)}</strong><small class="ell who" aria-live="polite">${subtitle(r)}</small></span>`
  return btn('back','Все чаты',icon('ChevronLeft',25)+'<span class="backCount" hidden></span>','back glass')+
    btn('info',name,label,'identity glass')+
    btn('chatAvatar',(group(r)?'Сведения о группе':'Профиль')+' · '+name,picture,'chatAvatar glass')
 }
 function keepVideo(video){
   const active=playback.current()
   if(!video||active?.media!==video)return
   if(blobUrls.get(active.file.id)===video.src)blobUrls.delete(active.file.id)
   video.onplay=null
   playback.detach(video)
 }
 function release(keepMedia=false){
  stopEntry()
  dissolve.stop()
  groupProfile?.release()
  threadSearch.close()
  sceneGeneration++
  presence.idle();marked.clear();$('main')?.classList.remove('selecting');targets.clear();copyIds=[]
  rec?.destroy();rec=null;releaseRoundLift(false)
  if(keepMedia){
    playGeneration++
    if(playingRound){keepVideo($('video',playingRound));playingRound=null}
  }else stopTrack()
  oldFeed='';fileDraft=null;reply=null;editing=null;nonce='';gestures.reset()
  for(const url of blobUrls.values())URL.revokeObjectURL(url)
  waveObserver?.disconnect();roundObserver?.disconnect();waveCache.clear();loadingBlobs.clear();blobUrls.clear()
 }
 function remember(){
   const input=$('.entry')
   if(id&&input&&!editing)storage.set(id,{text:input.value,reply})
 }
 let openingHit
 async function openHit(node){
   const selection=inboxSearch.selected(node)
   if(!selection)return
   if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или отправку сообщения')
   const {hit,pattern,valid}=selection
   const target=db.rooms.find(r=>r.id===hit.room&&!r.hidden)
   if(!target||hit.id<=(target.since?.[me]||0))return announce('Сообщение недоступно')
   const scene=sceneGeneration
   const ready=()=>openingHit===selection&&valid()&&scene===sceneGeneration&&hub.page()==='chats'&&!modal&&!editRooms&&!leaving&&!busy&&!sending&&!fileDraft&&!editing&&!rec?.active()&&!folders.active()&&!themes.active()&&!profile.active()
   openingHit=selection
   $('.inbox .find input').blur()
   node.setAttribute('aria-busy','true')
   try{
     // Assemble a continuous window before navigating. Never flash or mark the latest page as read.
     const loaded=messages(target),pages=[]
     let found=loaded.find(m=>m.id===hit.id),before=loaded[0]?.id
     while(!found&&before>hit.id&&!limit.has(target.id)&&service.history){
       const page=await service.history(target.id,before)
       if(!ready())return
       if(!page.length||page[0].id>=before)break
       pages.push(page)
       found=page.find(m=>m.id===hit.id)
       before=page[0].id
     }
     if(!ready())return
     if(!found||found.deleted||![found.text,found.file?.transcript,found.file?.name].some(t=>t&&t.search(pattern)>=0)){
       announce('Сообщение изменено или недоступно')
       await refresh(true)
       return
     }
     if(pages.length)history.set(target.id,pages.reverse().flat().concat(history.get(target.id)||[]))
     if(found.file?.voice&&found.file.transcript?.search(pattern)>=0)openTexts.add(found.id)
     showRoom(target.id,{mid:found.id,pattern})
   }catch(error){
     if(ready())fail(error)
   }finally{
     node.removeAttribute('aria-busy')
     if(openingHit===selection)openingHit=null
   }
 }
 // Only slide in from the empty state. A thread switch reuses the visible pane.
 let entrySlide
 function stopEntry(){
   if(!entrySlide)return
   const {animation,layout,base}=entrySlide
   entrySlide=null
   animation.cancel()
   layout.classList.remove('enteringRoom')
   base?.remove()
 }
 function slideIn(main,placeholder){
   const layout=main.parentElement
   layout.classList.add('enteringRoom')
   // Keep the original placeholder in place until the first thread covers it.
   let base
   if(placeholder){
     base=document.createElement('div')
     base.className='roomBase'
     base.inert=true
     base.setAttribute('aria-hidden','true')
     base.append(placeholder)
     main.before(base)
   }
   const animation=main.animate([
     {transform:'translate3d(100%,0,0)'},{transform:'translate3d(0,0,0)'}
   ],{duration:320,easing:'cubic-bezier(.22,.74,.24,1)',fill:'backwards'})
   entrySlide={animation,layout,base}
   const finish=()=>{if(entrySlide?.animation===animation)stopEntry()}
   animation.finished.then(finish,finish)
 }
 function showRoom(next,go,animate=true){
   if(sending||destroyed)return
   const entering=animate&&next&&!id&&!reduced()&&!document.hidden
   folders.close();themes.close()
   if(profile.active()&&hub.page()==='chats')profile.release()
   if(leaving){leaving.cancel();leaving=null}
   $('.layout').classList.remove('revealing')
   if(next){if(editRooms)setEditRooms(false);hub.showTab('chats',false)}
   remember();closeOverlay();release(true);id=next;presence.enter(id)
   const r=room(),el=$('main')
   const placeholder=entering&&el.querySelector(':scope>.teamPlaceholder')
   themes.refresh()
   $('.layout').classList.toggle('inside',!!r)
   if(!r){id=null;el.innerHTML=teamPlaceholder(icon,'chats');refreshList();return}
   el.innerHTML=`<div class="paper"></div><header>${chatTop(r)}</header><div class="pinBar" hidden></div>
   <div class="batchHead" hidden></div>
   <div class="scroll feed" role="log" aria-label="Переписка"></div>${ib('bottom','К последним сообщениям','ArrowDown','toBottom glass')}
   <div class="batch" hidden></div><footer><div class="compose">
   ${btn('plus','Прикрепить',icon('Paperclip',23)+icon('X',24),'ic glass plus')}
   <div class="write glass"><div class="refSpace"><div class="ref" hidden></div></div><textarea rows="1" class="entry" placeholder="Сообщение" aria-label="Сообщение" maxlength="4000"></textarea></div>
   <div class="recordArea" hidden></div>
   ${ib('mic','Записать голосовое','Mic','glass mic',22)}${ib('send','Отправить','ArrowUp','send',24)}</div>
   <div class="attach" hidden></div>
   <input type="file" class="upload" hidden><input type="file" class="camera" accept="image/*" capture="environment" hidden></footer>`
   refreshList()
   const input=$('.entry')
   const saved=storage.get(id);input.value=saved?.text||'';reply=saved?.reply||null
   input.oninput=()=>{nonce='';fit();remember();presence.typing(!!input.value.trim())}
   input.onblur=()=>presence.idle()
   input.onfocus=()=>closeAttach()
   input.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing&&!matchMedia('(pointer:coarse)').matches){e.preventDefault();submit()}}
   for(const node of $$('.upload,.camera'))node.onchange=()=>{const f=node.files?.[0];node.value='';if(f)choose(f)}
   rec=wireRecorder({button:$('.mic'),host:$('.recordArea'),haptic,icon,onReady:(file,duration,round=false)=>{if(choose(file,!round,duration,round))submit()},onError:announce,onMode(mode,video){
     presence.recording(mode==='recording'&&!video)
     const is=mode!=='idle'
     if(is){closeAttach();stopTrack()}
     $('.compose')?.classList.toggle('recording',is)
     if($('.recordArea'))$('.recordArea').hidden=!is
   }})
   const feed=$('.feed')
   atEnd=true
   feed.onscroll=()=>{const d=gap();atEnd=d<44;$('.toBottom')?.classList.toggle('show',d>180);if(d<32)readLast()}
   feed.oncontextmenu=e=>{const row=e.target.closest('[data-mid]');if(row){e.preventDefault();gestures.reset();options(+row.dataset.mid)}}
   if(r.manualUnread)marks.delete(id)
   renderRef();fit();paint(true,!!go);syncUI()
   if(go){
     jump(go.mid,go.pattern)
     atEnd=gap()<44
     if(atEnd)readLast()
   }
   if(entering&&el.animate)slideIn(el,placeholder)
   if(r.manualUnread&&!r.messages.length){
     const actor=me
     service.act({op:'markRoom',room:id,unread:false}).then(()=>{
       if(!destroyed&&me===actor){r.manualUnread=false;r.unread=0;refreshList()}
     }).catch(fail)
   }
 }
 function finishBack(){
   showRoom(null)
   host.onChange?.({page:'inbox',role:get(me).role})
 }
 async function leaveChat(){
   if(!id||leaving||busy||sending||destroyed)return
   const main=$('main')
   if(reduced()||!main.animate){finishBack();return}
   $('.entry')?.blur()
   // A quick return may interrupt entry. Continue from the visible position.
   const start=getComputedStyle(main).transform
   stopEntry()
   $('.layout').classList.add('revealing')
   const animation=leaving=main.animate([
     {transform:start},{transform:'translate3d(100%,0,0)'}
   ],{duration:300,easing:'cubic-bezier(.25,.65,.3,1)',fill:'both'})
   try{await animation.finished}catch{}finally{
     if(leaving===animation&&!destroyed){leaving=null;animation.cancel();finishBack()}
   }
 }
 function gap(){const f=$('.feed');return f?f.scrollHeight-f.clientHeight-f.scrollTop:0}
 function bottom(){const f=$('.feed');if(f)f.scrollTop=f.scrollHeight}
 function fit(){
  const t=$('.entry');if(!t)return
  const down=gap()<48
  t.style.height='auto';t.style.height=Math.min(116,t.scrollHeight)+'px'
  const have=!!(t.value.trim()||fileDraft||editing)
  $('.mic').disabled=!!host.isCallActive?.();$('.mic').hidden=have
  $('.send').hidden=!have;$('.send').disabled=sending||(!t.value.trim()&&!fileDraft)
  $('.plus').disabled=!!editing||sending
  if(down)bottom()
 }
 function renderRef(){
  const row=$('.ref');if(!row)return
  if(reply&&msg(reply)?.deleted){reply=null;remember()}
  const space=row.parentElement,mid=editing||reply,m=msg(mid)
  let html=''
  if(mid){
    const title=editing?'Изменить сообщение':m?'Ответ · '+get(m.author).name:'Ответ на сообщение'
    const text=m?summary(m):'Перейти к оригиналу'
    html='<div class="refLine">'+btn('jump:'+mid,'Перейти к сообщению · '+title,
      '<strong class="ell">'+esc(title)+'</strong>'+ell(text),'refSource')+
      ib('clear',editing?'Отменить изменение':'Отменить ответ','X','refClose',17)+'</div>'
  }
  if(fileDraft){
    const f=fileDraft.file
    html+='<div class="refLine refAttachment"><div class="refSource"><strong class="ell">'+
      (fileDraft.voice?'Голосовое · '+duration(Math.round(fileDraft.duration)):'Вложение · '+bytes(f.size))+
      '</strong>'+ell(f.name)+'</div>'+ib(mid?'clearFile':'clear','Убрать вложение','X','refClose',17)+'</div>'
  }
  if(row._content===html)return
  const follow=gap()<48,start=space.offsetHeight
  space.getAnimations?.().forEach(a=>a.cancel())
  row._content=html;row.hidden=!html;row.innerHTML=html
  const end=space.offsetHeight
  if(start!==end){
    const anim=motion(space,[{height:start+'px'},{height:end+'px'}],end>start?265:185)
    if(anim&&follow){
      const observer=new ResizeObserver(()=>{if(space.isConnected)bottom()})
      observer.observe(space)
      const done=()=>observer.disconnect()
      anim.finished.then(done,done)
    }
    if(follow)bottom()
  }
  if(html)motion(row,[{opacity:.15,transform:'translateY(7px)'},{opacity:1,transform:'none'}],210)
 }
 function choose(f,voice=false,duration=0,round=false){
  closeAttach()
  if(!f.size||f.size>20*1024*1024){announce('Выберите непустой файл до 20 МБ');return false}
  fileDraft={file:f,voice,duration,round};nonce='';renderRef();fit();return true
 }
 function closeAttach(){const tray=$('.attach');if(tray){tray.hidden=true;$('.plus').classList.remove('turned')}}
 function openAttach(){
  const tray=$('.attach')
  if(!tray.hidden)return closeAttach()
  const down=gap()<48
  $('.entry').blur();$('.plus').classList.add('turned')
  tray.innerHTML=[['photos','Images','Фото и видео'],['camera','Camera','Камера'],['docs','File','Файл']].map(([a,i,t])=>btn(a,t,icon(i,24)+t)).join('')
  tray.hidden=false;if(down)bottom()
 }


 const waveCache=new Map(), waveBars=40
 function waveform(file){
   const bars=file.waveform
   if(Array.isArray(bars)&&bars.length>0&&bars.length<=waveBars&&bars.every(Number.isFinite)){
     return bars.map(h=>Math.max(2,Math.min(16,h)))
   }
   return waveCache.get(file.id)
 }
 const voiceIcon=playing=>playing?icon('Pause',23):
   '<svg width="24" height="24" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M5.5 4.3Q5.5 2 7.5 3.2L20.9 11Q22.6 12 20.9 13L7.5 20.8Q5.5 22 5.5 19.7Z"/></svg>'
 const voiceTextIcon='<svg width="22" height="22" viewBox="0 0 22 22" fill="none" stroke="currentColor" stroke-width="1.45" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M2 11h7m-3.5-3.5L9 11l-3.5 3.5M12 15l3.35-8.5q.35-.9.7 0l3.35 8.5m-6.1-3h4.8"/></svg>'
 function voiceHtml(m){
  const f=m.file,shown=openTexts.has(m.id), ready=!!f.transcript,live=track?.room===id&&track.id===m.id&&!track.audio.paused
  const label=ready?(shown?'Свернуть текст':'Расшифровать'):({failed:'Не удалось распознать речь',off:'Расшифровка недоступна',queued:'Распознаём речь…'})[f.asr]||'Обработка…'
  const wave=waveform(f)||Array(waveBars).fill(2)
  const controls=btn('play:'+m.id,live?'Пауза':'Воспроизвести',voiceIcon(live),'play')+
  `<div class="rail"><div class="peaks" aria-hidden="true">${wave.map(h=>`<i style="height:${h}px"></i>`).join('')}</div><input aria-label="Перемотка" type="range" min="0" max="1000" value="0" data-seek="${m.id}"><small>${duration(Math.round(f.duration||0))}</small></div>`+
  (ready?btn('transcript:'+m.id,label,shown?icon('ChevronUp',20):voiceTextIcon,'letters '+(shown?'on':''),'aria-expanded="'+shown+'"'):'')
  return `<div class="audioRow">${controls}${btn('rate:'+m.id,'Скорость воспроизведения',rate+'×','rate','hidden')}</div>${shown&&ready?`<div class="transcript">${messageText(f.transcript,esc,externalSharing)}</div>`:!ready?`<small class="asr">${label}</small>`:''}`
 }
 // Decode once per visible voice note. Keep the waveform when playback stops or the feed repaints.
 async function decodeWave(file,blob,scene){
   if(!window.OfflineAudioContext||!blob.arrayBuffer)return
   const ctx=new OfflineAudioContext(1,1,16000)
   const buf=await ctx.decodeAudioData(await blob.arrayBuffer())
   if(scene!==sceneGeneration||destroyed||!blobUrls.has(file.id))return
   const data=buf.getChannelData(0),part=data.length/waveBars
   const levels=Array.from({length:waveBars},(_,i)=>{
     let peak=0
     for(let j=Math.floor(i*part);j<Math.floor((i+1)*part);j+=4)peak=Math.max(peak,Math.abs(data[j]))
     return peak
   })
   const max=Math.max(...levels)||1
   const heights=levels.map(l=>Math.max(2,Math.round(16*l/max)))
   waveCache.set(file.id,heights)
   for(const seek of $$('.feed [data-seek]')){
     if(msg(+seek.dataset.seek)?.file?.id!==file.id)continue
     $$('.peaks i',seek.closest('.rail')).forEach((el,i)=>el.style.height=heights[i]+'px')
   }
 }
 const waveObserver=window.IntersectionObserver&&!navigator.connection?.saveData?new IntersectionObserver(entries=>{
   for(const {isIntersecting,target} of entries){
     if(!isIntersecting||!target.isConnected)continue
     waveObserver.unobserve(target)
     const f=msg(+target.dataset.seek)?.file
     if(f?.voice&&!waveform(f)&&f.size<=1024*1024&&f.duration<=90)getUrl(f).catch(()=>{})
   }
 }):null

 // The preview is silent. Only the tapped note can own audio, like a voice note.
 let playingRound=null,roundLift=null
 function roundHtml(m){
   const length=duration(Math.ceil(m.file.duration))
   return '<div class="roundFrame">'+btn('round:'+m.id,'Воспроизвести видеосообщение · '+length,
     `<video muted playsinline loop preload="metadata" aria-hidden="true"></video>
      <svg viewBox="0 0 100 100" aria-hidden="true"><circle class="roundProgress" cx="50" cy="50" r="49" pathLength="100" transform="rotate(-90 50 50)"/><circle class="roundDot" cx="50" cy="1" r="1.45"/></svg>
      <span class="roundResume" aria-hidden="true"><svg width="20" height="22" viewBox="0 0 20 22"><path fill="white" d="M2 3.2Q2 .1 4.8 1.7L18 9.3Q20.8 11 18 12.7L4.8 20.3Q2 21.9 2 18.8Z"/></svg></span>
      <span class="roundTime"><svg viewBox="0 0 16 16" width="14" height="14" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M2 6h2l4-3v10l-4-3H2Z" fill="currentColor" stroke="none"/><path d="m10.5 6 4 4m0-4-4 4"/></svg><small>${length}</small></span>`,
     'roundNote','data-note="'+m.id+'"')+
     '<input class="roundSeek" type="range" min="0" max="1000" value="0" step="1" aria-label="Перемотка видеосообщения">'+
     '<svg class="roundDial" aria-hidden="true" viewBox="0 0 100 100"><circle cx="50" cy="50" r="48"/></svg></div>'
 }
 function roundDuration(key,v){
   return Number.isFinite(v.duration)&&v.duration>0?v.duration:msg(key.dataset.note)?.file?.duration||1
 }
 function updateRound(key){
   const v=$('video',key),preview=v.muted
   const total=roundDuration(key,v)
   const elapsed=preview?0:v.currentTime
   const part=Math.min(1,elapsed/total)
   $('.roundProgress',key).style.strokeDashoffset=100-100*part
   $('.roundDot',key).setAttribute('transform','rotate('+(360*part)+' 50 50)')
   const seek=key.nextElementSibling
   if(!seek)return
   seek.value=1000*part
   seek.setAttribute('aria-valuetext',duration(elapsed)+' из '+duration(Math.ceil(total)))
   $('small',key).textContent=duration(Math.ceil(Math.max(0,total-elapsed)))
   const audible=!preview&&!v.paused
   if(audible!==key.hasAttribute('data-sound')){
     key.toggleAttribute('data-sound',audible)
     key.setAttribute('aria-label',audible?'Пауза':'Воспроизвести видеосообщение')
   }
 }
 function resetRound(){
   if(!playingRound)return
   const key=playingRound,v=$('video',key)
   playingRound=null
   key.classList.remove('expanded','scrubbing')
   v.pause();v.muted=true;v.loop=true
   if(v.readyState)v.currentTime=0
   updateRound(key)
   if(key.isConnected&&key.hasAttribute('data-visible')&&!destroyed)previewRound(key,true)
 }
 async function toggleRound(key){
   const file=msg(key.dataset.note)?.file
   if(!file?.round||rec?.active()||host.isCallActive?.())return
   const v=$('video',key)
   if(playingRound===key&&!v.paused){v.pause();return}
   if(playingRound!==key){
     stopTrack()
     playingRound=key
     const gen=playGeneration
     try{
       if(!v.src)v.src=await getUrl(file)
       if(gen!==playGeneration||playingRound!==key||!key.isConnected||document.hidden)return
       v.pause();v.loop=false;v.muted=false;v.currentTime=0
       playback.video(id,msg(key.dataset.note),v)
       key.classList.add('expanded')
       const reveal=()=>{if(playingRound===key)key.scrollIntoView({block:'nearest',inline:'nearest'})}
       // A child's progress animation can finish while the circle is still growing.
       const resize=key.getAnimations().find(a=>a.transitionProperty==='width')
       if(resize)resize.finished.then(reveal,reveal)
       else reveal()
     }catch(e){if(playingRound===key){resetRound();throw e}return}
   }
   if(roundLift?.key===key)return
   try{await v.play()}catch(e){
     if(playingRound===key&&e.name!=='AbortError'){stopTrack();announce('Не удалось воспроизвести видеосообщение')}
   }
 }
 async function previewRound(key,visible){
   const v=$('video',key)
   key.toggleAttribute('data-visible',visible)
   if(!visible){if(key!==playingRound)v.pause();return}
   if(key===playingRound||navigator.connection?.saveData)return
   const f=msg(key.dataset.note)?.file
   if(!f?.round)return
   try{
     const url=await getUrl(f)
     if(!key.isConnected||!key.hasAttribute('data-visible')||key===playingRound)return
     if(!v.src)v.src=url
     if(roundLift?.key!==key&&!reduced()&&!document.hidden&&!rec?.active()&&!host.isCallActive?.())await v.play()
   }catch{} // Autoplay may be disabled. The button can still start playback.
 }
 const roundObserver=window.IntersectionObserver?new IntersectionObserver(items=>{
   for(const {target,isIntersecting} of items)if(target.isConnected)previewRound(target,isIntersecting)
 }):null
 function bindRoundDial(key){
   const seek=key.nextElementSibling,dial=seek.nextElementSibling
   const video=$('video',key)
   let pointer=null
   function move(e){
     if(pointer!==e.pointerId||key!==playingRound||!key.isConnected)return
     const box=dial.getBoundingClientRect()
     const x=e.clientX-box.left-box.width/2,y=e.clientY-box.top-box.height/2
     if(Math.hypot(x,y)<box.width*.26)return
     // The stroke starts at noon and advances clockwise.
     const turn=Math.atan2(x,-y)/(2*Math.PI)
     const part=turn<0?1+turn:turn
     video.currentTime=roundDuration(key,video)*part
     updateRound(key)
   }
   function release(e){
     if(pointer!==e.pointerId)return
     pointer=null
     key.classList.remove('scrubbing')
   }
   dial.onpointerdown=e=>{
     if(e.button!==0||!e.isPrimary||key!==playingRound||roundLift||marked.size)return
     e.preventDefault()
     pointer=e.pointerId
     dial.setPointerCapture(pointer)
     key.classList.add('scrubbing')
     move(e)
   }
   dial.onpointermove=move
   dial.onpointerup=dial.onpointercancel=dial.onlostpointercapture=release
   dial.oncontextmenu=e=>e.preventDefault()
   seek.oninput=()=>{
     if(key!==playingRound)return
     video.currentTime=roundDuration(key,video)*Number(seek.value)/1000
     updateRound(key)
   }
 }
 function bindRounds(feed,previous){
   roundObserver?.disconnect()
   for(let key of $$('.roundNote',feed)){
     const old=previous.get(key.dataset.note)
     if(old){
       // Keep the same decoder and playback position across reactions and new messages.
       key.replaceWith(old);key=old
     }else{
       const video=$('video',key),current=playback.current()
       if(current?.room===id&&current.id===+key.dataset.note&&current.file.round&&current.owned){
         playingRound=key
         key.classList.add('expanded')
         playback.attach(current.media,video)
         blobUrls.set(current.file.id,current.media.src)
       }else video.muted=true
     }
     if(playingRound===key)updateRound(key)
     bindRoundDial(key)
     if(roundObserver)roundObserver.observe(key)
     else previewRound(key,true)
   }
   if(playingRound&&!feed.contains(playingRound))stopTrack()
 }
 function fileHtml(m){
   const f=m.file,t=type(f);if(!f)return ''
   if(t==='voice')return voiceHtml(m)
   if(t==='video'&&f.round)return roundHtml(m)
   if(t==='image'||t==='video')return btn('view:'+m.id,'Открыть '+f.name,t==='video'?icon('CirclePlay',46):`<img loading="lazy" alt="${esc(f.name)}" data-img="${m.id}">`,'media')
   return btn((t==='audio'?'view:':'save:')+m.id,f.name,icon(t==='audio'?'Music':'FileText',23)+`<span class="col">${ell(f.name)}<small>${bytes(f.size)}</small></span>`+icon(t==='audio'?'Play':'Download',17),'file')
 }
 function folderCard(m){
   const f=db.folders?.find(f=>f.id===m.folder.id)
   const label=f?'Открыть папку':'Добавить папку'
   const name=esc(f?.name||m.folder.name)
   return btn('openFolder:'+m.id,label+' · '+(f?.name||m.folder.name),
     '<i>'+icon(f?'FolderRead':'FolderNew',25)+'</i><span class="col"><strong>'+name+'</strong><span>'+label+'</span></span>'+icon('ChevronRight',16),'folderCard')
 }

 function reactionRow(m){
   if(m.deleted)return ''
   return Object.entries(m.reactions||{}).filter(([,ids])=>ids.length).map(([emoji,ids])=>{
     const mine=ids.includes(me)
     const faces=ids.length<=3?ids.map(uid=>ava(get(uid),24)).join(''):'<b>'+ids.length+'</b>'
     const people=ids.length<=3?ids.map(uid=>uid===me?'Вы':get(uid).name).join(', '):String(ids.length)
     return btn('react:'+m.id+':'+emoji,emoji,'<span class="reactionIcon">'+esc(emoji)+'</span>'+faces,
       'react'+(mine?' mine':''),'aria-pressed="'+mine+'" aria-description="'+esc(people)+'"')
   }).join('')
 }

 function bubble(r,m,prev,next){
   const own=m.author===me,sender=get(m.author),first=prev?.author!==m.author||m.ts-prev.ts>180000,last=m.author!==next?.author||next?.ts-m.ts>180000
   const ref=m.reply?msg(m.reply):null
   const mark=m.reply&&!ref?.deleted?btn('jump:'+m.reply,'К сообщению',`<strong>${esc(ref?get(ref.author).name:'Цитата')}</strong>${ell(ref?summary(ref):'Сообщение недоступно')}`,'quote'):''
   const reacts=reactionRow(m)
   const stamp=`<time>${m.edited?'изм. ':''}${now(m.ts)}${tick(r,m)}</time>`
   const metadata=reacts?`<div class="messageMeta"><div class="reactions">${reacts}</div>${stamp}</div>`:stamp
   const author=first&&group(r)&&!own
   const txt=m.folder?mark+folderCard(m):mark+fileHtml(m)+(m.text?`<span class="words">${messageText(m.text,esc,externalSharing)}</span>`:'')
   return `<div class="line ${own?'self':''} ${last?'tail':''} ${first?'start':''} ${group(r)?'isGroup':''}" data-mid="${m.id}">
    ${group(r)&&!own&&last?btn('person:'+m.author,sender.name,ava(sender,29),'miniav'):''}
    <div class="bub ${type(m.file)}">${author?`<b class="author">${esc(sender.name)}</b>`:''}${m.forwarded?'<span class="forwarded">'+icon('Forward',14)+'Переслано</span>':''}${txt}${metadata}${ib('options:'+m.id,'Действия с сообщением','Ellipsis','bubbleActions',16)}</div></div>`
 }
 function paint(force=false,locating=false){
   const r=room(),feed=$('.feed');if(!feed||!r)return
   const down=gap()<95,top=feed.scrollTop
   const loaded=messages(r),list=loaded.filter(m=>!m.deleted)
   let html=!service.demo&&!limit.has(id)&&loaded.length>=100?btn('older','Показать предыдущие','Предыдущие сообщения','older'):''
   list.forEach((m,i)=>{
     if(!i||day(m.ts)!==day(list[i-1].ts))html+=`<div class="day">${day(m.ts)}</div>`
     html+=bubble(r,m,list[i-1],list[i+1])
   })
   html=html||empty('Сообщений пока нет','MessageCircle')
   if(force||html!==oldFeed){
    const remaining=new Set(list.map(m=>String(m.id))),edge=feed.getBoundingClientRect().top
    const pinned=$$('[data-mid]',feed).find(e=>remaining.has(e.dataset.mid)&&e.getBoundingClientRect().bottom>=edge)
    const offset=pinned?.getBoundingClientRect().top
    const oldIds=new Set($$('[data-mid]',feed).map(e=>e.dataset.mid))
    const previousRounds=new Map($$('.roundNote',feed).map(el=>[el.dataset.note,el]))
    oldFeed=html;feed.innerHTML=html
    bindRounds(feed,previousRounds)
    // A snapshot can replace the source row while its menu is still open.
    if(modal==='options')$('[data-mid="'+menuId+'"]',feed)?.classList.add('menuSource')
    waveObserver?.disconnect()
    if(waveObserver)for(const seek of $$('[data-seek]',feed))waveObserver.observe(seek)
    if(!force)for(const e of $$('[data-mid]',feed))if(!oldIds.has(e.dataset.mid))e.classList.add('newMessage')
    for(const img of $$('img[data-img]',feed)){
      const f=msg(img.dataset.img)?.file;if(f)getUrl(f).then(url=>{if(img.isConnected)img.src=url}).catch(()=>{})
    }
    updatePlay()
    if(!locating&&(force||down))bottom()
    else if(pinned){const target=$('[data-mid="'+pinned.dataset.mid+'"]');feed.scrollTop=target?top+(target.getBoundingClientRect().top-offset):top}
    if(marked.size)renderPick()
    if(!locating&&(force||down))readLast()
   }
   if(threadSearch.active())threadSearch.update()
 }
 let marks=new Map()
 function readLast(){
   const r=room(),m=r?.messages.at(-1),rid=id,actor=me
   if(!m||threadSearch.active()||themes.active()||groupProfile?.active()||profile?.active()||root.inert||document.hidden||leaving||modal||$('.layout').inert||!$('.feed')||gap()>48||(!r.manualUnread&&+r.read[me]>=m.id)||marks.get(rid)>=m.id)return
   marks.set(rid,m.id)
   service.act({op:'read',room:rid,id:m.id}).then(()=>{
     if(destroyed||actor!==me)return
     r.read[me]=m.id;r.unread=0;r.manualUnread=false
     if(!destroyed)refreshList()
   }).catch(()=>marks.delete(rid))
 }
 function jump(mid,pattern){
   const n=$('.feed [data-mid="'+mid+'"]')
   if(!n)return announce('Сообщение недоступно')
   const feed=$('.feed'),box=feed.getBoundingClientRect()
   let focus=n
   if(pattern){
     n.classList.add('gsTarget')
     const first=highlightMatch($('.bub',n),msg(mid),pattern,esc)
     if(first&&n.offsetHeight>box.height)focus=first
     setTimeout(()=>{
       n.classList.remove('gsTarget')
       if(!n.isConnected||threadSearch.active())return
       for(const el of $$('.tsExtra',n))el.remove()
       for(const el of $$('.tsMarked',n))clearMessageMarks(el)
     },2700)
   }
   const item=focus.getBoundingClientRect()
   const dest=feed.scrollTop+item.top-box.top-Math.max(8,(box.height-item.height)/2)
   feed.scrollTo({top:dest,behavior:pattern||reduced()?'instant':'smooth'})
   clearTimeout(n._highlight)
   for(const prev of $$('.line.blink',feed))prev.classList.remove('blink')
   n.classList.add('blink')
   n._highlight=setTimeout(()=>n.classList.remove('blink'),1700)
 }
 const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
 const loadingBlobs=new Map()
 async function getUrl(f){
   const which=id,scene=sceneGeneration
   if(blobUrls.has(f.id))return blobUrls.get(f.id)
   if(!loadingBlobs.has(f.id))loadingBlobs.set(f.id,service.blob(f))
   const pending=loadingBlobs.get(f.id)
   let blob
   try{blob=await pending}finally{if(loadingBlobs.get(f.id)===pending)loadingBlobs.delete(f.id)}
   if(scene!==sceneGeneration||which!==id||destroyed||!room()||!messages(room()).some(m=>m.file?.id===f.id))throw Error('Файл недоступен')
   if(!blobUrls.has(f.id)){
     blobUrls.set(f.id,typeof blob==='string'?blob:URL.createObjectURL(blob))
     if(f.voice&&!waveform(f))decodeWave(f,blob,scene).catch(()=>{})
   }
   return blobUrls.get(f.id)
 }
 function updatePlay(){
   if(!track||track.room!==id)return
   const el=$('[data-mid="'+track.id+'"] .audioRow');if(!el)return
   const a=track.audio,sec=Number.isFinite(a.duration)&&a.duration>0?a.duration:msg(track.id)?.file?.duration||1
   const part=a.currentTime/sec
   const key=a.paused?'Play':'Pause'
   if($('.play',el).dataset.key!==key){
    $('.play',el).innerHTML=voiceIcon(!a.paused);$('.play',el).dataset.key=key
    $('.play',el).setAttribute('aria-label',a.paused?'Воспроизвести':'Пауза')
   }
   $('input',el).value=part*1000
   $('small',el).textContent=duration(Math.round(Math.max(0,sec-a.currentTime)))
   const speed=$('.rate',el.parentElement)
   if(speed){
    speed.hidden=a.paused
    if(speed.textContent!==rate+'×')speed.textContent=rate+'×'
    speed.setAttribute('aria-label','Скорость воспроизведения '+rate+'×')
   }
   const points=$$('.peaks i',el)
   points.forEach((bar,i)=>bar.classList.toggle('heard',i<points.length*part))
 }
 function stopTrack(){
   playGeneration++
   playback?.stop()
   resetRound()
 }
 async function play(k,jumpTo){
   const m=msg(k)
   if(!m?.file||rec?.active())return
   if(playingRound)stopTrack()
   await playback.audio(id,m,jumpTo)
 }
 function validatePlayback(){
   const current=playback.current()
   if(!current)return
   const r=db.rooms.find(x=>x.id===current.room)
   if(!r||r.hidden||current.id<=Number(r.since?.[me]||0))return stopTrack()
   const check=m=>{
     if(playback.current()===current&&(!m||m.deleted||m.file?.id!==current.file.id))stopTrack()
   }
   const msg=messages(r).find(m=>m.id===current.id)
   if(msg||!service.history||!r.messages.length||current.id>=r.messages[0].id)return check(msg)
   // Shared media can precede the loaded page. Check its visibility on archive changes.
   if(current.checkedRev===r.historyRev&&current.checked)return
   current.checked=true;current.checkedRev=r.historyRev
   service.history(r.id,current.id+1).then(page=>check(page.find(m=>m.id===current.id))).catch(err=>{
     current.checked=false
     if(err.status===403||err.status===404)check(null)
   })
 }
 function dialog(name,label,html,small=false,groupPage=false){
   gestures.reset()
   if(groupPage&&groupProfile.active()){
     modal=name
     groupProfile.edit(label,html)
     return
   }
   if(groupProfile.editing())closeOverlay()
   if(groupProfile.active())$('.groupProfile').inert=true
   const layer=$('.overlay');modal=name;layer.hidden=false;layer.className='overlay '+(small?'small':'')
   layer.innerHTML=`<section class="panel" role="dialog" aria-modal="true" aria-label="${esc(label)}"><div class="panelTop"><h2>${esc(label)}</h2>${ib('close','Закрыть','X','quiet',18)}</div>${html}</section>`
   $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true
   $('.opt button,.panelTop button',layer)?.focus({preventScroll:true})
 }
 function closeOverlay(resumeRound=true){
   if(modal==='invites'){
     inviteExit?.cancel();inviteExit=null
     const stage=$('.invStage')
     stage?.getAnimations().forEach(a=>a.cancel())
     if(stage)stage.className='overlay'
   }
   endPreview()
   if(!modal||destroyed)return
   if(modal==='options'){
     $('.feed .menuSource')?.classList.remove('menuSource')
     const original=$('.feed [data-mid="'+menuId+'"] .bub'),lift=$('.lifted')
     if(roundLift){
       const key=roundLift.key
       if(key.isConnected&&lift&&!reduced())moveRoundLift(key,lift.getBoundingClientRect(),key.getBoundingClientRect(),195)
       releaseRoundLift(resumeRound||$('video',key).muted)
     }else if(original&&lift&&!reduced()){
       const start=lift.getBoundingClientRect(),end=original.getBoundingClientRect()
       const dx=lift.classList.contains('self')?start.right-end.right:start.left-end.left
       const dy=Math.max(-130,Math.min(130,start.top-end.top))
       motion(original,[{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'none'}],195)
     }
   }
   if(modal==='media')keepVideo($('.overlay .preview video'))
   const layer=$('.overlay');layer.hidden=true;layer.replaceChildren()
   groupProfile.restore()
   if(groupProfile.active())$('.groupProfile').inert=false
   $('.inbox').inert=false;$('main').inert=groupProfile.active();$('.hubPane').inert=false;$('.hubDock').inert=false;modal='';menuId=null;query=''
 }
 function person(u,action,right='',note=''){
   const label=note||role(u)
   return btn(action,u.name+' · '+label,ava(u,42)+`<span class="col"><strong class="ell">${esc(u.name)}</strong><small>${esc(label)}</small></span>`+right,'person')
 }
 function picker(kind){
   const add=kind==='add',direct=kind==='new'
   selected.clear();query='';gname=''
   dialog(kind,add?'Добавить участников':direct?'Новый чат':'Новая группа',
   `${kind==='group'?'<input class="gname field" maxlength="80" placeholder="Название группы" aria-label="Название группы">':''}
   <label class="find">${icon('Search',18)}<input type="search" aria-label="Найти сотрудника" placeholder="Имя, @юзернейм или ID" maxlength="70"></label>
   ${direct?btn('group','Создать группу',icon('UsersRound',22)+'Создать группу'+icon('ChevronRight',16),'groupBtn'):''}
   <div class="people scroll"></div>${direct?'':'<div class="pickerFoot"><small></small>'+btn('commit','Подтвердить','','primary')+'</div>'}`,false,add)
   $(add?'.gpEditor .find input':'.panel .find input').oninput=e=>{query=e.target.value;pickRows()}
   if($('.gname'))$('.gname').oninput=e=>{gname=e.target.value;pickFooter()}
   pickRows()
 }
 function pickRows(){
   const direct=modal==='new'
   const list=db.users.filter(u=>u.id!==me&&(staffMatch(u,query,match)||match(role(u),query))&&!(modal==='add'&&[...room().members,...room().pending].includes(u.id)))
   $('.people').innerHTML=list.map(u=>person(u,(direct?'dm:':'select:')+u.id,
    direct?icon('ChevronRight',17):`<i class="select ${selected.has(u.id)?'chosen':''}">${selected.has(u.id)?icon('Check',15):''}</i>`,
    role(u)+(!direct&&inviteOnly(u)?' · По приглашению':''))).join('')||empty(query?'Никого не нашли':'Все сотрудники уже в группе','UsersRound')
   pickFooter()
 }
 function pickFooter(){
   if(!$('.pickerFoot'))return
   const invite=[...selected].filter(u=>inviteOnly(get(u))).length,total=selected.size
   $('.pickerFoot small').textContent=invite?'Сразу войдут · '+(total-invite)+'   По приглашению · '+invite:''
   const b=$('.pickerFoot button')
   b.textContent=(modal==='add'?(invite===total&&total?'Пригласить':'Добавить'):'Создать группу')+(total?' · '+total:'')
   b.disabled=!total||(modal==='group'&&!gname.trim())
 }
 let inviteView=null,inviteExit=null
 function endPreview(animate=false){
   const data=inviteView
   if(!data)return
   inviteView=null;clearTimeout(data.timer)
   const {el,deck,k}=data
   deck.inert=false
   el.inert=true
   const done=()=>{
     el.remove()
     if(animate&&!inviteView&&deck.isConnected){
       const cards=$$('.invCard',deck)
       const target=cards.find(c=>c.dataset.invId===k)||cards[0]
       target?.focus({preventScroll:true})
     }
   }
   const anim=animate&&motion(el,[{transform:'none'},{transform:'translateX(100%)'}],265)
   if(anim)anim.finished.then(done,done);else done()
 }
 function leaveInvites(){
   if(inviteExit)return
   if(inviteView&&!inviteView.direct){endPreview(true);return}
   const stage=$('.invStage')
   if(!stage)return
   const done=()=>{
     if(modal!=='invites')return
     closeOverlay();readLast()
     $('.invBundle')?.focus({preventScroll:true})
   }
   inviteExit=motion(stage,[{transform:'none'},{transform:'translateX(100%)'}],265)
   if(inviteExit)inviteExit.finished.then(done,()=>{})
   else done()
 }
 async function previewInvite(k,direct=false){
   const invite=db.invites.find(i=>i.id===k),deck=$('.invDeck')?.parentElement
   if(!invite||!deck||modal!=='invites'||inviteExit)return
   endPreview()
   const el=document.createElement('section'),actor=me
   const data=inviteView={el,deck,k,direct}
   deck.inert=true
   el.className='invPreview'
   el.tabIndex=-1;el.dataset.wallpaper='default'
   el.setAttribute('aria-label','Просмотр группы «'+invite.name+'»')
   const header=ib('invBack',direct?'К чатам':'К приглашениям','ChevronLeft','glass invReturn',23)+
     '<div class="invTitle glass"><strong class="ell">'+esc(invite.name)+'</strong><small>Предпросмотр</small></div>'+
     '<div class="glass invPhoto">'+face({type:'group',name:invite.name},38)+'</div>'
   el.innerHTML='<div class="paper"></div><header class="previewHead">'+header+'</header><div class="scroll previewLog">'+empty('Загружаем сообщения…','MessagesSquare')+'</div><div class="invDecision" hidden></div>'
   $('.invStage').append(el)
   stopTrack()
   el.focus({preventScroll:true})
   if(!direct)motion(el,[{transform:'translateX(100%)'},{transform:'none'}],305)
   const log=$('.previewLog',el),bar=$('.invDecision',el)
   data.follow=true
   log.onscroll=()=>{data.follow=log.scrollHeight-log.scrollTop-log.clientHeight<48}
   data.snap=()=>{if(data.follow)log.scrollTop=log.scrollHeight}
   let last=''
   async function load(){
     if(inviteView!==data||destroyed||me!==actor)return
     if(document.hidden||busy){data.timer=setTimeout(load,1100);return}
     try{
       const ctx=await service.act({op:'previewInvite',room:k})
       if(inviteView!==data||destroyed||me!==actor||ctx.room!==k||!db.invites.some(t=>t.id===k))return
       const sig=JSON.stringify(ctx)
       if(sig!==last){
         const follow=!last||log.scrollHeight-log.scrollTop-log.clientHeight<48
         const y=log.scrollTop
         $('.previewHead strong',el).textContent=ctx.name
         $('.previewHead small',el).textContent=members(ctx.members)
         $('.invPhoto',el).innerHTML=face({type:'group',name:ctx.name},38)
         log.innerHTML=invitationMessages({messages:ctx.messages,get,ava,icon,day,now,esc,type,duration,empty})
         const inviter=get(ctx.from)
         if(!last){
           bar.innerHTML='<div class="invTray"><div class="invBy"></div><div class="invChoices">'+
             btn('decline:'+k,'Отклонить','Отклонить','quiet')+btn('accept:'+k,'Вступить','Вступить','primary')+'</div></div>'
           bar.hidden=false
         }
         $('.invBy',bar).innerHTML=ava(inviter,23)+'<span class="ell">Приглашает <bdi>'+esc(inviter.name)+'</bdi></span>'
         log.scrollTop=follow?log.scrollHeight:y
         last=sig
       }
       data.timer=setTimeout(load,5000)
     }catch(e){
       if(inviteView!==data)return
       if([401,403,404].includes(e.status)){
         if(direct)closeOverlay();else endPreview()
         await refresh(true);announce('Приглашение больше недоступно');return
       }
       bar.hidden=true;last=''
       log.innerHTML=empty('Не удалось показать сообщения','MessagesSquare')+btn('previewInvite:'+k,'Повторить','Повторить','glass previewRetry')
     }
   }
   await load()
 }
 function fitInvites(){
   const split=$('.inbox').clientWidth<root.clientWidth
   $('.inbox').inert=$('.hubDock').inert=!split
   inviteView?.snap()
 }
 function invites(){
   const html=invitationList({invites:db.invites,btn,icon,esc,face,get,empty})
   const deck=modal==='invites'&&$('.invDeck')
   if(!deck){
     if(!db.invites.length||rec?.active()||editing||fileDraft)return
     gestures.reset();rails.close();groupProfile.release();presence.idle()
     const stage=$('.overlay'),single=db.invites.length===1
     modal='invites';stage.hidden=false;stage.className='overlay invStage'
     fitInvites()
     stage.innerHTML='<section class="invQueue" tabindex="-1" aria-label="Приглашения"'+(single?' hidden':'')+'>'+
       (single?'':'<div class="invQueueTop">'+ib('queueBack','К чатам','ChevronLeft','glass',23)+'<h2>Приглашения</h2></div>')+html+'</section>'
     $('main').inert=true
     motion(stage,[{transform:'translateX(100%)'},{transform:'none'}],305)
     if(single)return previewInvite(db.invites[0].id,true)
     $('.invQueue').focus({preventScroll:true})
     return
   }
   if(inviteView&&!db.invites.some(x=>x.id===inviteView.k)){
     if(inviteView.direct){closeOverlay();return}
     endPreview()
   }
   if(!db.invites.length){closeOverlay();return}
   // Preserve the page, scroll position and keyboard focus while the queue changes.
   const y=deck.scrollTop,previous=new Map()
   const focused=document.activeElement,focusCard=focused?.closest('.invCard')
   const index=Array.from(deck.children).indexOf(focusCard)
   for(const card of deck.children)previous.set(card.dataset.invId,card.getBoundingClientRect().top)
   const template=document.createElement('template')
   template.innerHTML=html
   deck.replaceChildren(...template.content.firstElementChild.children)
   deck.scrollTop=y
   for(const card of deck.children){
      const old=previous.get(card.dataset.invId)
      if(old==null)continue
      const delta=old-card.getBoundingClientRect().top
      if(Math.abs(delta)>1)motion(card,[{transform:'translateY('+delta+'px)'},{transform:'none'}],245)
   }
   if(index>=0){
     const next=Array.from(deck.children).find(c=>c.dataset.invId===focusCard.dataset.invId)||deck.children[Math.min(index,deck.children.length-1)]
     next.focus({preventScroll:true})
   }
 }
 function info(origin){
   const r=room();if(!r||rec?.active())return
   if(!group(r)){openPerson(peer(r).id,true,origin);return}
   presence.idle();closeAttach();gestures.reset()
   groupProfile.open(origin)
 }
 function confirm(label,action,text='Подтвердить',note='',groupPage=false){
   dialog('confirm',label,`${note?'<p>'+esc(note)+'</p>':''}<div class="choices">${btn('close','Отмена','Отмена','quiet')}${btn(action,text,text,'quiet danger')}</div>`,true,groupPage)
 }

 async function heart(mid){
   const m=msg(mid),gen=sceneGeneration
   if(threadSearch.active()||!m||m.deleted||marked.size||rec?.active()||busy||sending||modal)return
   if(!m.reactions?.['❤️']?.includes(me)){
     await act('react',{id:mid,emoji:'❤️',active:true})
   }
   if(destroyed||sceneGeneration!==gen||reduced())return
   const target=$('[data-mid="'+mid+'"] .react.mine[aria-label="❤️"]')
   if(!target)return
   target.animate([{transform:'scale(.72)'},{transform:'scale(1.19)',offset:.42},{transform:'scale(1)'}],{duration:340,easing:'ease-out'})
   const spark=document.createElement('span')
   spark.className='likePop';spark.setAttribute('aria-hidden','true')
   target.append(spark)
   spark.animate([{opacity:0,transform:'translateY(4px) scale(.5)'},{opacity:1,transform:'translateY(-13px) scale(1.13) rotate(-8deg)',offset:.35},{opacity:0,transform:'translateY(-32px) scale(.8)'}],{duration:510,easing:'ease-out'}).finished.then(()=>spark.remove(),()=>spark.remove())
 }
 function respond(mid){
   if(!msg(mid)||msg(mid).deleted||rec?.active()||sending||marked.size)return
   if(editing)cancelReference()
   const down=gap()<48
   reply=mid;nonce='';renderRef();remember();$('.entry').focus({preventScroll:true})
   if(down)bottom()
   haptic()
 }
 function cancelReference(part){
   if(sending)return
   if(part==='file')fileDraft=null
   else if(editing){
     const saved=storage.get(id)
     $('.entry').value=saved?.text||'';editing=null;reply=saved?.reply||null
   }else if(reply)reply=null
   else fileDraft=null
   nonce='';fit();renderRef();remember()
 }
 function lastSeen(u){
   if(u.online)return 'в сети'
   if(!u.lastSeen)return ''
   const mins=Math.max(0,Math.floor((Date.now()-u.lastSeen)/60000))
   if(!mins)return 'был(а) только что'
   if(mins<60)return 'был(а) '+mins+' мин назад'
   return 'был(а) '+day(u.lastSeen).toLowerCase()+' в '+now(u.lastSeen)
 }
 function activity(r,compact=false){
   const list=Object.entries(r.activity||{}).filter(([u,v])=>u!==me&&r.members.includes(u)&&['recording','typing'].includes(v))
   if(!list.length)return ''
   const record=list.some(([,v])=>v==='recording')
   const current=list.filter(([,v])=>v===(record?'recording':'typing'))
   let name=''
   if(group(r)){
     name=esc(get(current[0][0]).name)
     if(current.length===2)name+=' и '+esc(get(current[1][0]).name)
     if(current.length>2)name+=' и ещё '+(current.length-1)
     name+=' '
   }
   const plural=current.length>1
   const verb=record?(plural?'записывают':'записывает'):(plural?'печатают':'печатает')
   const text=verb+(record&&!compact?' голосовое':'')+'…'
   const bars='<u></u>'.repeat(record?5:3)
   const author=name&&compact?'<span class="ell liveAuthor">'+name+'</span>':name
   return `<span class="live ${record?'recLive':'typeLive'}"><i aria-hidden="true">${bars}</i><span class="ell">${author}${text}</span></span>`
 }
 function subtitle(r){
    const live=activity(r,true)
    if(live)return live
    if(!group(r))return peer(r).online?'<span class="onlineText">в сети</span>':esc(lastSeen(peer(r))||role(peer(r)))
    const count=r.members.filter(u=>get(u).online).length
    return sub(r)+(count?' · в сети '+count:'')
 }
 function syncLive(){
   const r=room(),el=$('header .who')
   if(r&&el){
     const html=subtitle(r)
     if(el.dataset.status!==html){el.dataset.status=html;el.innerHTML=html;motion(el,[{opacity:.28},{opacity:1}],160)}
   }
   groupProfile?.update()
 }
 function syncUI(){
   syncLive();renderPins();renderPick()
   if(modal==='forward'&&(copyIds.some(i=>!msg(i)||msg(i).deleted)||[...targets].some(r=>!db.rooms.some(x=>x.id===r))))closeOverlay()
 }

 const pinned=r=>r?.pins||[]
 const isPinned=mid=>pinned(room()).some(p=>p.id===mid)
 const marked=new Set()
 let targets=new Set(),copyIds=[],copyToken='',paletteOpen=false
 const glide='cubic-bezier(.16,.85,.25,1)'
 function motion(el,frames,duration=265,extra={}){
   if(el&&!reduced())return el.animate(frames,{duration,easing:glide,...extra})
 }
 function pulseReaction(mid,emoji){
   const el=$$('[data-mid="'+mid+'"] .react.mine').find(n=>n.getAttribute('aria-label')===emoji)
   motion(el,[{transform:'scale(.64)'},{transform:'scale(1.13)',offset:.52},{transform:'scale(1)'}],340)
 }
 function renderPins(){
   const bar=$('.pinBar'),pins=pinned(room()),p=pins[0]
   if(!bar)return
   const html=p?btn('jump:'+p.id,'Перейти к закреплённому сообщению',`<i></i><span class="col"><b>Закреплённое сообщение</b>${ell(summary(p))}</span>`,'pinJump')+
    btn('pins','Все закреплённые сообщения',(pins.length>1?pins.length:'')+icon('Pin',18),'pinList'):''
   if(bar.dataset.cache===html)return
   const down=gap()<48
   bar.dataset.cache=html;bar.innerHTML=html;bar.hidden=!p
   if(p){
     motion(bar,[{opacity:0,transform:'translateY(-7px) scale(.989)'},{opacity:1,transform:'none'}])
     motion($('.pinList svg',bar),[{transform:'rotate(-28deg) scale(.5)'},{transform:'rotate(12deg) scale(1.13)',offset:.65},{transform:'none'}],395)
   }
   if(down)bottom()
 }
 function pinsDialog(){
   if(!pinned(room()).length)return closeOverlay()
   const items=pinned(room()).map(p=>`<div class="pinnedItem">${btn('jump:'+p.id,'К сообщению '+get(p.author).name,
     '<span class="col"><strong>'+esc(get(p.author).name)+'</strong>'+ell(summary(p))+'</span>','pinJump')}${ib('unpin:'+p.id,'Открепить','PinOff','quiet',19)}</div>`).join('')
   dialog('pins','Закреплённые','<div class="scroll">'+items+'</div>')
 }
 function togglePick(mid){
   if(busy||sending||rec?.active()||!msg(mid)||msg(mid).deleted)return
   if(marked.has(mid))marked.delete(mid)
   else if(marked.size<20)marked.add(mid)
   else return announce('Можно выбрать до 20 сообщений')
   haptic();renderPick()
 }
 function renderPick(){
   const main=$('main'),tray=$('.batch'),head=$('.batchHead')
   if(!tray||!head)return
   for(const k of marked)if(!msg(k)||msg(k).deleted)marked.delete(k)
   const active=!!marked.size
   if(!active&&!main.classList.contains('selecting'))return
   const entering=active&&!main.classList.contains('selecting')
   const follow=gap()<48
   if(entering){
     closeAttach();$('.entry').blur();stopTrack();presence.idle()
     head.innerHTML=btn('clearHistory','Очистить историю у себя','Очистить','glass')+
       '<strong class="glass" aria-live="polite"></strong>'+btn('cancelPick','Снять выделение','Отмена','glass')
     const share='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 15V2.5M7.9 6.6 12 2.5l4.1 4.1M7 10H5.5a2 2 0 0 0-2 2v7.5a2 2 0 0 0 2 2h13a2 2 0 0 0 2-2V12a2 2 0 0 0-2-2H17"/></svg>'
     tray.innerHTML=ib('eraseMany','Удалить выбранные','Trash2','glass',22)+
       btn('shareMany','Поделиться выбранными',share,'ic glass')+ib('forwardMany','Переслать выбранные','Forward','glass',24)
   }
   main.classList.toggle('selecting',active)
   for(const row of $$('.feed .line')){
     const id=+row.dataset.mid,chosen=marked.has(id)
     row.classList.toggle('isPicked',chosen)
     let button=$('.pickMark',row)
     if(!active){button?.remove();$('.bub',row).inert=false;continue}
     $('.bub',row).inert=true
     if(!button){
       row.insertAdjacentHTML('beforeend',btn('pick:'+id,'Выбрать сообщение','<i>'+icon('Check',14)+'</i>','pickMark'))
       button=$('.pickMark',row)
     }
     button.setAttribute('aria-pressed',String(chosen))
   }
   head.hidden=tray.hidden=!active
   if(!active){tray.replaceChildren();head.replaceChildren();fit();if(follow)bottom();return}
   const mine=[...marked].every(k=>msg(k)?.author===me)
   const hasFolder=[...marked].some(k=>msg(k)?.folder)
   for(const b of $$('[data-action=forwardMany],[data-action=shareMany]',tray))b.disabled=hasFolder
   const erase=$('[data-action="eraseMany"]',tray)
   erase.disabled=!mine
   erase.setAttribute('aria-label',mine?'Удалить выбранные':'Можно удалить только свои сообщения')
   const count=$('strong',head),label='Выбрано · '+marked.size
   if(count.textContent!==label){
     count.textContent=label
     if(!entering)motion(count,[{transform:'scale(.96)'},{transform:'scale(1.02)'},{transform:'none'}],190)
   }
   if(entering&&follow)bottom()
 }
 function clearPick(){marked.clear();renderPick()}
 function askClearHistory(){
   if(!room()||!marked.size||modal)return
   const before=messages(room()).at(-1)?.id
   if(before)confirm('Очистить историю?', 'clearHistoryConfirm:'+before, 'Очистить',
     'Вся история этого чата исчезнет только у вас. У остальных участников сообщения останутся.')
 }
 async function clearHistory(before){
   if(!room()||!marked.size||modal!=='confirm'||!Number.isSafeInteger(before)||before<=0||
      !$('.overlay [data-action="clearHistoryConfirm:'+before+'"]'))return
   const rid=id,actor=me,gen=sceneGeneration
   const draft=editing?storage.get(id)?.text||'':$('.entry').value,file=fileDraft
   await act('clearHistory',{before})
   // A changed history floor remounts this room. Keep unsent content, never a cleared quote.
   if(destroyed||id!==rid||me!==actor||!room()||sceneGeneration>gen+1||!(room().since?.[me]>=before))return
   if(!$('.entry').value||editing)$('.entry').value=draft
   if(!fileDraft)fileDraft=file
   editing=null;reply=null;nonce='';clearPick();renderRef();fit();remember()
   announce('История очищена только у вас')
 }
 const externalSharing = true;
 async function shareSelected(copy=false){
   if(!externalSharing)return announce('Поделиться можно на локальном стенде')
   if(!room()||!marked.size)return
   const gen=sceneGeneration,items=messages(room()).filter(m=>marked.has(m.id)&&!m.deleted)
   if(items.length!==marked.size)return
   const valid=()=>!destroyed&&gen===sceneGeneration&&items.length===marked.size&&items.every(m=>{
     const next=msg(m.id)
     return marked.has(m.id)&&next&&!next.deleted&&next.text===m.text&&next.file?.id===m.file?.id
   })
   const text=items.map(m=>m.text).filter(Boolean).join(String.fromCharCode(10,10))
   const files=items.map(m=>m.file).filter(Boolean)
   const fallback=()=>{
     if(!valid())return
     if(!text||!navigator.clipboard?.writeText)return announce('Используйте «Переслать», чтобы отправить сообщения в другой чат')
     confirm('Скопировать текст?', 'copySelected', 'Скопировать',files.length?
       'Системная отправка недоступна. Скопируется только текст, без вложений.':'Текст выбранных сообщений попадёт в буфер обмена.')
   }
   if(copy){
     if(modal!=='confirm'||!text||!$('.overlay [data-action="copySelected"]'))return
     try{await navigator.clipboard.writeText(text)}catch{return announce('Не удалось скопировать текст')}
     if(valid()){closeOverlay();clearPick();announce('Текст скопирован')}
     return
   }
   if(!navigator.share)return fallback()
   const data=text?{text}:{}
   try{
     if(files.length){
       if(!navigator.canShare)return fallback()
       data.files=[]
       for(const f of files){
         let b=await service.blob(f)
         if(!valid())return
         if(typeof b==='string')b=Uint8Array.from(atob(b.split(',')[1]),x=>x.charCodeAt(0))
         data.files.push(new File([b],f.name,{type:f.mime||b.type||'application/octet-stream'}))
       }
     }
     if(navigator.canShare&&!navigator.canShare(data))return fallback()
     await navigator.share(data)
     if(valid())clearPick()
   }catch(e){if(e.name!=='AbortError')fallback()}
 }
 function showForward(ids){
   if(!ids.length||ids.some(i=>!msg(i)||msg(i).deleted))return
   targets.clear();copyIds=[...ids].sort((a,b)=>a-b);copyToken=uid()
   const text=ids.length===1?summary(msg(copyIds[0])):'Выбрано сообщений · '+ids.length
   dialog('forward','Переслать',`<div class="sourceLine">${icon('Forward',16)}${ell(text)}</div>
     <label class="find">${icon('Search',18)}<input type="search" aria-label="Поиск получателей" placeholder="Чаты и группы" maxlength="80"></label>
     <div class="scroll targets"></div><div class="pickerFoot">${btn('forwardSend','Подтвердить пересылку','Переслать','primary')}</div>`)
   $('.panel .find input').oninput=renderDest
   renderDest()
 }
 function renderDest(){
   const term=$('.panel .find input').value
   const choices=[...db.rooms].filter(r=>match(title(r),term)).sort((a,b)=>Number(a.id===id)-Number(b.id===id))
   $('.targets').innerHTML=choices.map(r=>btn('dest:'+r.id,title(r),face(r,39)+`<span class="col"><strong class="ell">${esc(title(r))}</strong><small class="ell">${esc(r.id===id?'Этот чат':sub(r))}</small></span><i class="select ${targets.has(r.id)?'chosen':''}">${icon('Check',15)}</i>`,'person','aria-pressed="'+targets.has(r.id)+'"')).join('')||empty('Чатов не найдено','Search')
   syncDest()
 }
 function syncDest(){
   const b=$('.pickerFoot button')
   b.disabled=!targets.size;b.textContent='Переслать'+(targets.size?' · '+targets.size:'')
   for(const node of $$('.targets button')){
     const selected=targets.has(node.dataset.action.slice(5))
     node.setAttribute('aria-pressed',String(selected));$('.select',node).classList.toggle('chosen',selected)
   }
 }
 async function forward(){
   const to=[...targets],gen=sceneGeneration
   if(!to.length||!copyIds.length)return
   const dest=to.length===1?to[0]:null
   if(dest&&dest!==id&&(rec?.active()||fileDraft||editing))return announce('Сначала завершите запись или отправку сообщения')
   const before=db.rooms.find(r=>r.id===dest)?.messages.at(-1)?.id||0
   const button=$('.pickerFoot button')
   clearTimeout(notimer);$('.note').hidden=true
   button.disabled=true;button.textContent='Отправляем…'
   try{
     const res=await act('forward',{ids:copyIds,to,nonce:copyToken})
     if(!res||gen!==sceneGeneration||destroyed||modal!=='forward')return
     // The response identifies the source. Navigate to the confirmed recipient in the refreshed snapshot.
     const target=db.rooms.find(r=>r.id===dest&&!r.hidden)
     if(!target){
       closeOverlay();clearPick()
       return announce(dest?'Переслано':'Переслано в чаты · '+to.length)
     }
     if(dest===id){closeOverlay();clearPick();bottom();readLast()}
     else showRoom(dest)
     const copy=target.messages.filter(m=>m.id>before&&m.author===me&&m.forwarded&&!m.deleted).at(-1)
     const row=copy&&$('.feed [data-mid="'+copy.id+'"]')
     if(row){
       const feed=$('.feed'),box=feed.getBoundingClientRect(),item=row.getBoundingClientRect()
       if(item.top<box.top&&item.bottom<box.bottom)feed.scrollTop+=item.bottom-box.bottom+8
       motion($('.bub',row),[{transform:'translateY(8px)'},{transform:'none'}],230)
     }
   }finally{if(modal==='forward')syncDest()}
 }
 async function erase(ids,bulk=false){
   const gen=sceneGeneration
   if(!ids.length||!ids.every(mid=>msg(mid)?.author===me))return
   const snapshot=dissolve.capture($('.feed'),ids)
   const result=await act(bulk?'deleteMany':'delete',bulk?{ids}:{id:ids[0]})
   if(result?.ok===false||destroyed||gen!==sceneGeneration||ids.some(mid=>{const m=msg(mid);return m&&!m.deleted}))return
   clearPick();dissolve.play(snapshot)
 }
 function palette(mid){
   const m=msg(mid),box=$('.emoji'),all=['❤️','🙈','🙊','🤝','🔥','😘','👍','😂','👏','🙏','🥰','👀','🎉','😮','😢','💯','✅','👌','🤔','😁','🤩','⚡','💪','🫡','🚀','🤣','💔','🤗','😎','✨','😴','💋']
   const columns=Math.max(5,Math.min(8,Math.floor((box.clientWidth-8)/42)))
   const list=all.slice(0,paletteOpen?columns*Math.ceil(24/columns)-1:columns-1)
   box.style.setProperty('--cols',columns)
   box.innerHTML=list.map(e=>btn('react:'+mid+':'+e,e,'<span>'+e+'</span>',m.reactions?.[e]?.includes(me)?'picked':'' )).join('')+
    ib('palette',paletteOpen?'Свернуть реакции':'Ещё реакции',paletteOpen?'ChevronUp':'ChevronDown','moreEmoji',16)
   box.classList.toggle('expanded',paletteOpen)
   if(paletteOpen)box.prepend(box.lastElementChild)
   $$('.emoji button').forEach((el,i)=>motion(el,[{opacity:0,transform:'translateY(4px) scale(.56)'},{opacity:1,transform:'translateY(-2px) scale(1.13)',offset:.66},{opacity:1,transform:'none'}],235,{delay:Math.min(i*17,145),fill:'backwards'}))
 }
 // A cloned <video> starts without decoded frames. Freeze the original decoder
 // and draw its square cover crop once, keeping scroll position and seek state.
 function liftRound(key,lift){
   const v=$('video',key),frame=document.createElement('canvas')
   lift.classList.add('roundLift')
   lift.append(frame)
   const draw=()=>{
     const size=Math.min(v.videoWidth,v.videoHeight)
     if(!size||!frame.isConnected)return
     frame.width=frame.height=Math.min(size,640)
     frame.getContext('2d').drawImage(v,(v.videoWidth-size)/2,(v.videoHeight-size)/2,size,size,0,0,frame.width,frame.height)
   }
   roundLift={key,draw,resume:!v.paused,preload:v.preload}
   v.pause()
   if(v.readyState>=2)draw()
   else{
     // Metadata-only previews (including data saver) may still need a frame.
     v.addEventListener('loadeddata',draw,{once:true})
     v.preload='auto'
     if(!v.src)getUrl(msg(key.dataset.note).file).then(url=>{
       if(frame.isConnected&&!v.src)v.src=url
     }).catch(()=>{if(frame.isConnected)announce('Не удалось загрузить видеосообщение')})
   }
 }
 function releaseRoundLift(resume){
   if(!roundLift)return
   const {key,draw,resume:wasPlaying,preload}=roundLift,v=$('video',key)
   roundLift=null
   v.removeEventListener('loadeddata',draw)
   if(v.preload!==preload)v.preload=preload
   if(!resume||!wasPlaying||!key.isConnected||document.hidden||destroyed||rec?.active()||host.isCallActive?.())return
   if(v.muted?key.hasAttribute('data-visible')&&!reduced():playingRound===key)v.play().catch(()=>{})
 }
 function moveRoundLift(node,from,to,ms){
   if(!from.width||!to.width)return
   const dx=(from.left+from.right-to.left-to.right)/2,dy=(from.top+from.bottom-to.top-to.bottom)/2
   motion(node,[{transform:'translate('+dx+'px,'+dy+'px) scale('+from.width/to.width+')'},{transform:'none'}],ms)
 }
 function anchorMenu(bub,initial=false){
   const layer=$('.overlay'),context=$('.context'),b=(roundLift?.key||bub).getBoundingClientRect(),s=layer.getBoundingClientRect()
   const right=context.classList.contains('right'),opt=$('.opt'),lift=$('.lifted')
   const h=s.height,w=s.width
   const side=h<475&&w>=550&&!(roundLift&&paletteOpen)
   context.classList.toggle('side',side)
   context.style.width=Math.min(w-24,side?610:Math.max(352,b.width))+'px'
   opt.hidden=paletteOpen
   palette(menuId)
   const e=$('.emoji')
   if(roundLift){
     // Preserve the entire circle. On short screens the action list can scroll.
     const stacked=!side&&!paletteOpen
     const space=h-24-e.offsetHeight-(stacked?20:10)
     const menu=stacked?Math.min(opt.scrollHeight,Math.max(48,space-120)):0
     lift.style.width=Math.max(0,Math.floor(Math.min(b.width,space-menu)))+'px'
   }else{
     const roomForLift=h-42-e.offsetHeight-(side||paletteOpen?0:Math.min(opt.scrollHeight,h*.61))
     lift.style.maxHeight=Math.min(188,Math.max(58,roomForLift))+'px'
     lift.classList.toggle('truncated',lift.scrollHeight>lift.clientHeight+1)
   }
   const x=(right?b.right-context.offsetWidth:b.left)-s.left
   const y=b.top-s.top-lift.offsetTop
   context.style.left=Math.max(12,Math.min(w-context.offsetWidth-12,x))+'px'
   context.style.top=Math.max(10,Math.min(h-context.offsetHeight-10,y))+'px'
   if(!initial){
     motion(e,[{transform:'scaleY(.9)'},{transform:'scaleY(1)'}],220)
     $('.moreEmoji').focus({preventScroll:true})
     return
   }
   const end=lift.getBoundingClientRect()
   const dx=right?b.right-end.right:b.left-end.left
   const dy=b.top-end.top
   if(roundLift)moveRoundLift(lift,b,end,305)
   else motion(lift,[{transform:'translate3d('+dx+'px,'+dy+'px,0)'},{transform:'none'}],305)
   motion(e,[{transform:'translateY(12px) scale(.74)',opacity:0},{transform:'translateY(-2px) scale(1.015)',opacity:1,offset:.7},{transform:'none',opacity:1}],330)
   motion(opt,[{transform:'translateY(-12px) scale(.78)',opacity:0},{transform:'none',opacity:1}],290,{delay:35,fill:'backwards'})
   $$('.opt button').forEach((el,i)=>motion(el,[{transform:'translateY(-4px)',opacity:0},{transform:'none',opacity:1}],180,{delay:62+17*i,fill:'backwards'}))
 }
 function options(mid){
   const m=msg(mid),bub=$('[data-mid="'+mid+'"] .bub')
   if(threadSearch.active()||modal||marked.size||busy||!bub||!m||m.deleted||rec?.active()||sending)return
   gestures.reset();menuId=mid;paletteOpen=false;haptic()
   const choices=[['respond','Reply','Ответить']]
   if(!m.folder&&(m.text||m.file?.transcript))choices.push(['copy','Copy','Скопировать'])
   if(!m.folder&&m.author===me&&m.text)choices.push(['edit','Pencil','Изменить'])
   choices.push(isPinned(mid)?['unpin','PinOff','Открепить']:['pin','Pin','Закрепить'])
   if(!m.folder)choices.push(['forward','Forward','Переслать'])
   if(m.file)choices.push(['save','Download','Сохранить'])
   if(m.author===me)choices.push(['delete','Trash2','Удалить'])
   choices.push(['pick','CircleCheck','Выбрать'])
   const layer=$('.overlay');modal='options';layer.hidden=false;layer.className='overlay anchored'
   layer.innerHTML=`<section class="context ${m.author===me?'right':''}" role="dialog" aria-modal="true" aria-label="Действия с сообщением">
    <div class="emoji glass scroll"></div><div class="lifted tail ${m.author===me?'self':''}" inert></div>
    <div class="opt glass scroll">${choices.map(([act,ic,text])=>btn(act+':'+mid,text,icon(ic,20)+text,act==='delete'?'danger':act==='pick'?'pickAction':'')).join('')}</div></section>`
   const note=$('.roundNote',bub),lift=$('.lifted')
   if(note)liftRound(note,lift)
   else{
     const twin=bub.cloneNode(true)
     $('.bubbleActions',twin)?.remove()
     for(const el of $$('[data-action],input,img',twin)){
       el.removeAttribute('data-action');el.removeAttribute('data-seek');el.removeAttribute('data-img')
     }
     twin.style.width=bub.offsetWidth+'px'
     lift.append(twin)
   }
   bub.closest('.line').classList.add('menuSource')
   anchorMenu(bub,true)
   $('.inbox').inert=true;$('main').inert=true;$('.hubPane').inert=true;$('.hubDock').inert=true
   $('.opt button').focus({preventScroll:true})
 }

 async function refresh(force=false,restoreCount=0){
   const seq=++sequence, prev=me,wasInside=!!id
   if(destroyed)return
   let state
   try{state=await service.state(force)}
   catch(error){
     // Only a denial of the entire session snapshot revokes this mount. A revoked
     // individual room, file or invitation must not sign the employee out.
     if(!destroyed&&seq===sequence&&(error.status===401||error.status===403)){
       teardown()
       root.textContent='Доступ закрыт. Откройте раздел заново.'
     }
     throw error
   }
   if(!state||seq!==sequence||destroyed)return
   if(prev&&prev!==state.me){folders.reset();themes.close();profile.release();callProfile.release();hub.reset();release();closeOverlay();storage.clear();history.clear();openTexts.clear();marks.clear();limit.clear();id=null;setFilter('',false)}
   const recent=room(),before=recent?headerKey(recent):'',oldInv=db?.invites
   // Reacting in an earlier page invalidates the server archive version.
   // Re-read that window with current permissions instead of jumping to the last 100.
   let archived=null
   const nextRoom=state.rooms.find(r=>r.id===recent?.id)
   if(restoreCount&&recent&&nextRoom&&prev===state.me&&recent.since?.[prev]===nextRoom.since?.[prev]){
     let cursor=nextRoom.messages[0]?.id
     archived=[]
     try{
       for(let count=0;cursor&&count<restoreCount;count+=100){
         const page=await service.history(nextRoom.id,cursor)
         if(seq!==sequence||destroyed)return
         if(!page.length||page[0].id>=cursor)break
         archived.unshift(...page)
         if(page.length<100)break
         cursor=page[0].id
       }
     }catch(err){
       if(seq!==sequence||destroyed)return
       archived=null
       if(err.status===403||err.status===404)return refresh(true)
       fail(err)
     }
   }
   for(const next of state.rooms){
     const old=db?.rooms.find(x=>x.id===next.id)
     if(!old||old.historyRev!==next.historyRev||next.messages.length>=100&&old.messages[0]?.id!==next.messages[0]?.id){
       history.delete(next.id);limit.delete(next.id)
     }
   }
   if(archived&&nextRoom.id===id)history.set(id,archived)
   let reset=false
   for(const old of db?.rooms||[]){
      const next=state.rooms.find(r=>r.id===old.id)
      if(!next||old.since?.[prev]!==next.since?.[prev]){
        storage.delete(old.id);history.delete(old.id);limit.delete(old.id);marks.delete(old.id)
        if(old.id===id)reset=true
      }
   }
   db=state;me=db.me;validatePlayback()
   host.onIdentity?.(get(me))
   themes.valid();themes.refresh()
   if(profile.active())profile.update()
   callProfile.update()
   if(reset){const was=id;id=null;sending=false;closeOverlay();showRoom(db.rooms.some(r=>r.id===was)?was:null,null,false);return}
   for(const k of history.keys())if(!db.rooms.some(r=>r.id===k))history.delete(k)
   if(id&&!room()){sending=false;storage.delete(id);id=null;closeOverlay();showRoom(null);return}
   if(!loaded||prev!==me){setFilter('',false);clearTimeout(notimer);$('.note').hidden=true;archived=false;$('.inbox').classList.remove('archived');$('.inboxTitle').textContent='Чаты';const reopen=loaded&&wasInside&&service.demo;loaded=true;resetPages();setEditRooms(false);showRoom(reopen?(db.rooms.find(t=>!group(t)&&t.members.includes('u3')&&t.members.includes('u2'))?.id||db.rooms[0]?.id):null);return}
   const r=room()
   if(r){
    if(before!==headerKey(r)){
      $('header').innerHTML=chatTop(r)
      if(groupProfile.editing()&&r.owner!==me&&['add','rename'].includes(modal))closeOverlay()
      if(modal==='add'){
        selected=new Set([...selected].filter(u=>!r.members.includes(u)&&!r.pending.includes(u)))
        pickRows()
      }
    }
    const ids=new Set(messages(r).map(m=>m.file?.id).filter(Boolean))
    for(const [key,url] of blobUrls)if(!ids.has(key)){URL.revokeObjectURL(url);blobUrls.delete(key);waveCache.delete(key);if(modal==='media')closeOverlay()}
    if(menuId&&(!msg(menuId)||msg(menuId).deleted))closeOverlay()
    paint();renderRef();syncUI()
   }
   refreshList()
   if(modal==='invites'&&JSON.stringify(oldInv)!==JSON.stringify(db.invites))invites()
 }
 // Combine bursts of events. A host notification must never supersede the
 // post-action snapshot while a send, forward or history request owns the UI.
 let polling=false,pendingSync=false,starting=true
 function syncPending(){
   if(pendingSync&&!starting&&!polling&&!busy&&!sending&&!destroyed)poll()
 }
 async function poll(){
   if(starting||polling||busy||sending||destroyed||document.hidden&&!pendingSync)return
   const force=pendingSync
   pendingSync=false;polling=true
   try{
     await refresh(force)
     if(!destroyed){root.classList.remove('offline');if(db)presence.start()}
   }catch(e){
     if(destroyed)return
     if(!root.classList.contains('offline'))fail(e)
     root.classList.add('offline')
   }finally{polling=false;syncPending()}
 }
 async function submit(){
  const input=$('.entry'),text=input?.value.trim()
  if(destroyed||!input||(!text&&!fileDraft)||sending||busy||!room())return
  const draft=fileDraft,rid=id,editId=editing,actor=me,gen=sceneGeneration
  nonce=nonce||uid()
  presence.idle();sending=true;input.readOnly=true;$('.compose').classList.add('sending');fit()
  try{
    if(draft&&!draft.remote)draft.remote=await service.upload(id,draft.file,draft.voice,draft.duration,draft.round)
    if(destroyed||gen!==sceneGeneration||actor!==me||id!==rid)return
    await service.act(editId?{op:'edit',room:rid,id:editId,text}:{op:'send',room:rid,text,nonce,reply,file:draft?.remote?.id,attachment:draft?.remote})
    if(rid!==id||destroyed||actor!==me||gen!==sceneGeneration)return
    input.value=editId?storage.get(rid)?.text||'':''
    nonce='';reply=null;editing=null;fileDraft=null;storage.delete(rid);renderRef()
    if(editId)history.delete(rid)
    haptic();await refresh(true);if(!editId&&!destroyed&&gen===sceneGeneration)bottom()
  }catch(e){if(e.status===409&&draft)draft.remote=null;fail(e)}
  finally{if(!destroyed&&gen===sceneGeneration){sending=false;input.readOnly=false;$('.compose')?.classList.remove('sending');fit()}syncPending()}
 }
 async function act(op,extra={},after){
   if(busy||sending)return
   busy=true
   const actor=me,gen=sceneGeneration
   try{
    const res=await service.act({op,room:id,...extra})
    if(destroyed||gen!==sceneGeneration||actor!==me)return
    if(op==='forward'){
      // Keep the picker over the source until the destination is ready.
      if(!res||res.ok===false)throw Error('Не удалось переслать сообщения')
    }else if(op!=='decline'||modal!=='invites')closeOverlay()
    haptic()
    const older=['delete','deleteMany','react'].includes(op)&&history.get(id)?.some(m=>m.id===extra.id||extra.ids?.includes(m.id))
    await refresh(true,older?history.get(id).length:0)
    if(destroyed||actor!==me||gen!==sceneGeneration)return
    if(after==='go')showRoom(res.room)
    return res
   }finally{busy=false;syncPending()}
 }
 async function nextPage(){
   if(!room()||busy)return
   busy=true;const rid=id,feed=$('.feed'),before=messages(room())[0]?.id
   try{
     const more=await service.history(rid,before)
     if(destroyed||id!==rid||!room())return
     if(more.length<100)limit.add(id)
     const h=feed.scrollHeight,top=feed.scrollTop
     history.set(id,[...more,...(history.get(id)||[])]);paint();feed.scrollTop=top+feed.scrollHeight-h
   }finally{busy=false;syncPending()}
 }
 async function media(mid,save){
   const m=msg(mid);if(!m?.file||rec?.active())return
   if(!save&&type(m.file)==='audio')return play(mid)
   const gen=sceneGeneration,f=m.file,rid=id,url=await getUrl(f)
   if(gen!==sceneGeneration||destroyed||!msg(mid)?.file)return
   if(save){
     const a=document.createElement('a');a.href=url;a.download=f.name;a.rel='noopener';a.click();return
   }
   const tag=type(f)==='image'?'img':type(f)
   if(!['img','video','audio'].includes(tag))return
   dialog('media',f.name,`<div class="preview"><${tag} controls playsinline src="${esc(url)}" ${tag==='img'?'alt="'+esc(f.name)+'"':''}>${tag==='img'?'':'</'+tag+'>'}</div>${btn('save:'+mid,'Сохранить',icon('Download',18)+'Сохранить','groupBtn')}`)
   if(tag==='video'){
     const v=$('.overlay .preview video'),current=playback.current()
     if(current?.room===rid&&current.id===m.id&&current.owned){
       if(url!==current.media.src&&url.startsWith('blob:'))URL.revokeObjectURL(url)
       playback.attach(current.media,v)
       current.media.controls=true
       blobUrls.set(f.id,current.media.src)
     }
     const video=$('.overlay .preview video')
     video.onplay=()=>{if(video.isConnected&&rid===id)playback.video(rid,m,video)}
   }
 }
 async function route(a,k,z,node){
   if(destroyed||busy||sending||leaving||!db)return
   const r=room(),m=msg(k)
   if(groupProfile.editing()&&node&&!node.closest('.gpEditor,.gpEditing'))closeOverlay()
   if(modal==='options'&&a!=='palette'&&a!=='copy')closeOverlay(a==='close'||a==='react')
   if(profile.active()&&(
     (hub.page()==='contacts'&&['newDirect','dm'].includes(a))||
     (node?.closest('.inbox')&&!['kind','clearFind','pickRoom','editRooms'].includes(a))
   ))profile.release()
   switch(a){
   case 'leaveSection':await exitTeam();break
   case 'palette':{
     paletteOpen=!paletteOpen
     const bub=$('[data-mid="'+menuId+'"] .bub')
     if(bub)anchorMenu(bub)
     haptic();break
   }
   case 'pins':pinsDialog();break
   case 'pin':case 'unpin':{
     const inList=modal==='pins'
     await act('pin',{id:+k,active:a==='pin'})
     if(inList&&pinned(room()).length)pinsDialog()
     break
   }
   case 'pick':togglePick(+k);break
   case 'cancelPick':clearPick();break
   case 'clearHistory':askClearHistory();break
   case 'clearHistoryConfirm':await clearHistory(+k);break
   case 'shareMany':await shareSelected();break
   case 'copySelected':await shareSelected(true);break
   case 'clearFile':cancelReference('file');break
   case 'forward':showForward([+k]);break
   case 'forwardMany':showForward([...marked]);break
   case 'dest':
    if(targets.has(k))targets.delete(k)
    else if(targets.size<10)targets.add(k)
    else return announce('Можно выбрать до 10 чатов')
    copyToken=uid();syncDest();haptic();break
   case 'forwardSend':await forward();break
   case 'eraseMany':
    if(marked.size&&[...marked].every(i=>msg(i)?.author===me))confirm('Удалить у всех?','eraseConfirm','Удалить','Выбрано сообщений · '+marked.size)
    break
   case 'eraseConfirm':await erase([...marked],true);break

   case 'tab':case 'directory':{
     openingHit=null;folders.close();themes.close();profile.release();callProfile.release()
     if(!loaded||!['calls','contacts','chats'].includes(a==='directory'?'contacts':k))return
     if(rec?.active()||fileDraft||editing)return announce('Сначала завершите запись или отправку сообщения')
     if(editRooms)setEditRooms(false)
     if(archived)folder(false)
     hub.change(a==='directory'?'contacts':k);break
   }
   case 'myAccount':
     callProfile.release();profile.release()
     accountDialog({dialog,db,me,get,esc,btn,icon,ava,root,act,announce,copyText});break
   case 'contact':openPerson(k,false,node);break
   case 'archiveMore':
     dialog('archiveActions','Архив',btn('archiveEdit','Выбрать чаты',icon('CircleCheck',20)+'Выбрать чаты','groupBtn')+
       btn('archiveRead','Прочитать все',icon('FolderRead',20)+'Прочитать все','groupBtn'))
     break
   case 'archiveRead':case 'archiveEdit':
     closeOverlay();setEditRooms(true)
     if(a==='archiveRead')await inboxTools.action('roomsRead')
     break
   case 'archiveHide':inboxTools.dismiss();break
   case 'archiveList':case 'archiveBack':folder(a==='archiveList');break
   case 'swipeRead':case 'swipeMute':case 'swipeArchive':case 'swipeDelete':{
     const target=db.rooms.find(t=>t.id===k&&!t.hidden)
     if(!target||modal||editRooms)return
     rails.close()
     if(k===id&&a!=='swipeMute'&&(rec?.active()||fileDraft||editing))return announce('Сначала завершите запись или отправку сообщения')
     if(a==='swipeRead'){
        const unread=!(target.manualUnread||unreadCount(target))
        if(id===k&&unread)showRoom(null)
        await act('markRoom',{room:k,unread})
     }else if(a==='swipeMute'){
        await act('muteRoom',{room:k,active:!target.muted})
     }else if(a==='swipeArchive'){
        if(id===k)showRoom(null)
        if(!await act('archiveRoom',{room:k,active:!target.archived}))return
        if(archived&&!db.rooms.some(r=>r.archived&&!r.hidden))folder(false)
        if(!target.archived)inboxTools.hideArchive()
        inboxTools.offerUndo([{room:k,before:target.messages.at(-1)?.id||0}],!!target.archived)
     }else{
        hideIntent={me,rid:k,before:target.messages.at(-1)?.id||0}
        confirm('Удалить чат «'+title(target)+'»?','hideRoom:'+k,'Удалить','История исчезнет только у вас. При новом сообщении чат вернётся.'+(group(target)?' Вы останетесь в группе.':''))
     }
     break
   }
   case 'hideRoom':{
     const intent=hideIntent
     if(modal!=='confirm'||!intent||intent.me!==me||intent.rid!==k||!$('.overlay [data-action^="hideRoom:"]'))return
     if(id===k){closeOverlay();showRoom(null)}
     await act('hideRoom',{room:k,before:intent.before})
     storage.delete(k);hideIntent=null
     if(archived&&!db.rooms.some(r=>r.archived&&!r.hidden))folder(false)
     break
   }
   case 'contactBack':profile.back();break
   case 'filterLog':hub.filter(k);break
   case 'openFolder':{
     if(!m?.folder||m.deleted||!r||modal||rec?.active())return
     if(fileDraft||editing)return announce('Сначала завершите редактирование или отправку вложения')
     let fid=m.folder.id
     const existing=db.folders?.some(f=>f.id===fid)
     if(!existing){
       const result=await act('importFolder',{id:m.id})
       if(!result||id!==r.id)return
       fid=result.folderId
     }
     if(!db.folders?.some(f=>f.id===fid))return announce('Папка недоступна')
     if(archived||editRooms||filter)folder(false)
     folders.choose(fid)
     await leaveChat()
     if(!existing&&!id)announce('Папка добавлена')
     break
   }
   case 'kind':folders.tab(k);break
   case 'editRooms':setEditRooms(!editRooms);haptic();break
   case 'pickRoom':inboxTools.toggle(k);break
   case 'roomsDeleteConfirm':if(modal==='confirm')await inboxTools.action(a);break
   case 'roomsRead':case 'roomsDelete':case 'roomsArchive':case 'roomsUndo':
     await inboxTools.action(a);break
   case 'swipePin':{
     const target=db.rooms.find(t=>t.id===k)
     if(!target||editRooms||modal)return
     rails.close();await act('pinRoom',{room:k,active:!target.pinnedAt})
     break
   }
   case 'back':await leaveChat();return
   case 'newDirect':picker('new');break
   case 'new':case 'group':case 'add':picker(a);break
   case 'close':closeOverlay();readLast();break
   case 'clearFind':setFilter('');$('.inbox .find input').focus();break
   case 'moreHits':inboxSearch.more();break
   case 'found':if(editRooms)setEditRooms(false);await openHit(node);break
   case 'room':showRoom(k);break
   case 'info':case 'chatAvatar':info(node);break
   case 'groupBack':groupProfile.back();break
   case 'groupTab':groupProfile.tab(+k);break
   case 'groupRetry':groupProfile.retry();break
   case 'groupMore':groupProfile.more();break
   case 'groupMute':
     if(group(r)&&groupProfile.active())await act('muteRoom',{active:!r.muted})
     break
   case 'threadSearch':
     if(group(r)){
       await groupProfile.release(true)
       if(!destroyed&&id===r.id&&!modal&&!groupProfile.active())threadSearch.open()
     }
     break
   case 'groupTheme':
     if(group(r)&&r.owner===me&&groupProfile.active()){
       groupProfile.dismissMenu()
       await themes.open({r,leaveProfile:()=>groupProfile.release(true),exists:key=>db.rooms.some(t=>t.id===key&&!t.hidden)})
     }
     break
   case 'reportGroup':{
     if(!group(r)||!groupProfile.active())break
     dialog('report','Пожаловаться на группу','<textarea class="field" rows="5" aria-label="Причина жалобы" maxlength="500" placeholder="Что произошло?"></textarea>'+
       '<p>Жалобу видят только модераторы.</p>'+btn('sendReport','Отправить жалобу','Отправить жалобу','primary','disabled'),false,true)
     const field=$('.gpEditor textarea')
     field.oninput=()=>$('.gpEditor .primary').disabled=!field.value.trim()
     break
   }
   case 'sendReport':{
     if(modal!=='report'||!group(r)||!groupProfile.editing())break
     const reason=$('.gpEditor textarea').value.trim()
     if(!reason)break
     const result=await act('reportGroup',{reason})
     if(result?.ok)announce(service.demo?'Жалоба сохранена в демо':'Жалоба отправлена')
     break
   }
   case 'dial':{
     if(rec?.active())return announce('Сначала завершите запись голосового сообщения')
     const user=k,kind=z==='video'?'video':'audio'
     if(!db.users.some(u=>u.id===user)||!hub.enabled(user,kind))return announce('Этот звонок сейчас недоступен')
     presence.idle();stopTrack();await host.onCall(user,kind);break
   }
   case 'bottom':bottom();break
   case 'self':closeOverlay();break
   case 'dm':case 'person':await act('direct',{user:k},'go');break
   case 'select':
    if(selected.has(k))selected.delete(k);else selected.add(k)
    pickRows();haptic();break
   case 'commit':await act(modal,{users:[...selected],name:gname.trim()},modal==='add'?null:'go');break
   case 'invites':await invites();break
   case 'previewInvite':await previewInvite(k,!!inviteView?.direct);break
   case 'queueBack':case 'invBack':leaveInvites();break
   case 'accept':case 'decline':{
      if(!inviteView||inviteExit||inviteView.k!==k||$('.invDecision',inviteView.el)?.hidden)return
      await act(a,{room:k},a==='accept'?'go':null)
      break
   }
   case 'rename':
     if(group(r)&&r.owner===me&&groupProfile.active()&&!modal){
       groupProfile.editGroup()
       if(groupProfile.editing())modal='rename'
     }
     break
   case 'setname':{
     if(modal==='rename'&&group(r)&&r.owner===me&&groupProfile.editing()){
       const change=groupProfile.changes()
       if(change)await act('rename',change)
     }
     break
   }
   case 'kick':confirm('Исключить из группы?','remove:'+k,'Исключить',get(k).name,true);break
   case 'revoke':confirm('Отозвать приглашение?','remove:'+k,'Отозвать',get(k).name,true);break
   case 'remove':await act('remove',{user:k});break
   case 'leave':confirm('Выйти из группы?','exit','Выйти',r.owner===me?'Права перейдут следующему участнику, активные приглашения будут отозваны.':'',true);break
   case 'exit':await act('leave');break
   case 'send':await submit();break
   case 'transcript':{
    const b=node.closest('.bub'),pos=b.getBoundingClientRect().top
    if(openTexts.has(+k))openTexts.delete(+k);else openTexts.add(+k)
    paint();const n=$('[data-mid="'+k+'"] .bub')
    const t=$('.transcript',n)
    if(t&& !reduced())t.animate([{opacity:.1,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],{duration:270,easing:'ease-out'})
    if(n.getBoundingClientRect().top<$('.feed').getBoundingClientRect().top)$('.feed').scrollTop+=n.getBoundingClientRect().top-pos
    n.scrollIntoView({block:'nearest'});break
   }
   case 'round':await toggleRound(node);break
   case 'play':await play(+k);break
   case 'rate':
     if(track?.room===id&&track.id===+k){
      playback.cycle()
      motion(node,[{transform:'scale(.86)'},{transform:'scale(1.07)',offset:.55},{transform:'scale(1)'}],190)
     }
     break
   case 'plus':openAttach();break
   case 'photos':case 'docs':case 'camera':{
     if(a==='camera')$('.camera').click()
     else {const input=$('.upload');input.accept=a==='photos'?'image/*,video/*':'.pdf,.docx,.xlsx,.pptx,.zip,.txt,audio/*';input.click()}
     closeAttach();break
   }
   case 'view':case 'save':await media(+k,a==='save');break
   case 'clear':cancelReference();break
   case 'respond':respond(+k);break
   case 'jump':{
     closeOverlay()
     const gen=sceneGeneration
     if(groupProfile.active()){
       await groupProfile.release(true)
       if(gen!==sceneGeneration||destroyed||groupProfile.active())return
     }
     let first=messages(r)[0]?.id
     while(first&&+k<first&&!limit.has(id)&&!service.demo&&service.history){
       await nextPage()
       if(gen!==sceneGeneration||destroyed)return
       const next=messages(room())[0]?.id
       if(!next||next>=first)break
       first=next
     }
     jump(+k);break
   }
   case 'react':await act('react',{id:+k,emoji:z});pulseReaction(+k,z);break
   case 'options':options(+k);break
   case 'copy':
     if(modal!=='options'||menuId!==+k||!m||m.deleted)return
     await copyText(node,m.text||m.file?.transcript,announce,()=>{
       if(modal==='options'&&menuId===+k&&!paletteOpen)route('close').catch(fail)
     })
     break
   case 'edit':
     if(fileDraft)return announce('Сначала завершите отправку вложения')
     remember();editing=+k;reply=null;$('.entry').value=m.text;fit();renderRef();$('.entry').focus();break
   case 'delete':confirm('Удалить сообщение?','removeMsg:'+k,'Удалить','Сообщение исчезнет у всех участников.');break
   case 'removeMsg':await erase([+k]);break
   case 'older':await nextPage();break
   }
   host.onChange?.({page:callProfile.active()?'callProfile':profile.active()?'profile':modal||(groupProfile.active()?'info':id?'dialog':hub.page()==='chats'?'inbox':hub.page()),role:get(me).role})
 }
 function callsChanged(){
    if(destroyed||!db)return
    hub.render()
    callProfile.update()
    profile.renderActions()
    const active=!!host.isCallActive?.()
    if(active){profile.pause();stopTrack()}
    if(!room())return
    if(active&&rec?.active())rec.cancel()
    const mic=$('.compose .mic');if(mic)mic.disabled=active
 }
 function clicked(e){
    if(e.target.closest('.callMount,.callProfile,.profileScreen,.themeStage'))return

    if(rails.intercept(e))return
    const line=e.target.closest('.feed .line')
    if(marked.size&&line&&!busy&&!sending){e.preventDefault();togglePick(+line.dataset.mid);return}
    if(e.target.closest('a.messageLink,.roundSeek,.roundDial'))return
    const node=e.target.closest('[data-action]')
    if(!node){
      if(e.target===$('.overlay')||e.target.matches('.context')){closeOverlay();readLast()}
      else if(e.target.closest('.feed')&&!e.target.closest('input')){
        closeAttach()
        const bubble=e.target.closest('.bub');if(bubble)gestures.clicked(e,()=>options(+bubble.closest('[data-mid]').dataset.mid))
      }
      return
    }
    if(!root.contains(node)||node.dataset.action==='mic')return
    const [a,k,z]=node.dataset.action.split(':')
    const perform=()=>route(a,k,z,node).catch(fail)
    if(a==='view')gestures.clicked(e,perform);else perform()
 }
 const events=new AbortController()
 const bind=(el,ev,fn)=>el.addEventListener(ev,fn,{signal:events.signal})
 function back(){
   if(folders.back()||themes.dismiss()||rails.close()||callProfile.back()||profile.back())return true
   if(modal==='invites'){leaveInvites();return true}
   if(modal){closeOverlay();return true}
   if(groupProfile.back()||threadSearch.close())return true
   if(marked.size){clearPick();return true}
   if($('.attach')&&!$('.attach').hidden){closeAttach();return true}
   if(rec?.active()){rec.cancel();return true}
   if(reply||editing||fileDraft){cancelReference();return true}
   if(leaving)return true
   if(editRooms){setEditRooms(false);return true}
   if(id){leaveChat().catch(fail);return true}
   if(filter&&hub.page()==='chats'){setFilter('');return true}
   if(archived){folder(false);return true}
   
   return false
 }
 function teardown(){
   if(destroyed)return
   endPreview()
   destroyed=true;leaving?.cancel();host.destroy?.();sequence++;unsub?.();service.dispose?.();clearInterval(reloadTimer);clearTimeout(notimer);release()
   resetPages();storage.clear();history.clear();events.abort();root.replaceChildren()
 }
 const copyText=wireClipboard({root,signal:events.signal,allowExternal:externalSharing,announce})
 const dissolve=wireDissolve({root,signal:events.signal,reduced})
 const presence=wirePresence({service,signal:events.signal,uid})
 const themes=wireChatThemes({root,service,signal:events.signal,icon,esc,ava,role,lastSeen,actor:()=>me,room,act,haptic,reduced,motion,stopTrack,allowLocal:externalSharing,showRoom,onDone(){readLast();host.onChange?.({page:id?"dialog":hub.page(),role:get(me).role})}})
 const threadSearch=wireThreadSearch({root,signal:events.signal,service,icon,esc,btn,ava,get,now,day,summary,room,messages,
   me:()=>me,motion,reduced,fail,haptic,jump:mid=>route('jump',String(mid))})
 const rails=wireRowActions({root,signal:events.signal,btn,esc,icon,haptic,reduced})
 const gestures=wireChatGestures({root,signal:events.signal,icon,reduced,options,rails,pager:()=>folders?.pager,
   allowReply:mid=>!threadSearch.active()&&!marked.size&&!busy&&!modal&&!editing&&!sending&&!rec?.active()&&msg(mid)&&!msg(mid).deleted,
   allowBack:()=>!threadSearch.active()&&!leaving&&!marked.size&&!!id&&!busy&&!modal&&!editing&&!sending&&!rec?.active()&&!fileDraft,
   stopEntry,showList:finishBack,closePanel:()=>route('close').catch(fail),
   reply:respond,heart:mid=>heart(mid).catch(fail)
 })
 shell()
 // In split view the invitation occupies only the detail pane. Release its
 // read-only session before a sidebar action (also keyboard activation).
 const returnToList=e=>{
   if(modal!=='invites'||busy||!e.target.closest('.inbox,.hubDock'))return
   if(e.target.closest('button,input,.find'))closeOverlay()
 }
 for(const type of ['pointerdown','focusin','click'])root.addEventListener(type,returnToList,{capture:true,signal:events.signal})
 // Reflow the existing thread on resize. Keep the end pinned only when reading there.
 let atEnd=true,lastW=0,lastH=0
 const observer=new ResizeObserver(([entry])=>{
   const {width,height}=entry.contentRect
   if(lastW===width&&lastH===height)return
   lastW=width;lastH=height
   gestures.reset()
   hub?.resize();groupProfile?.dismissMenu()
   if(modal==='invites')fitInvites()
   if(!id||destroyed)return
   const follow=atEnd
   fit()
   if(follow)bottom()
   if(modal==='options')closeOverlay()
 })
 observer.observe(root)
 events.signal.addEventListener('abort',()=>observer.disconnect(),{once:true})
 bind(root,'pointerdown',()=>root.classList.add('pointerInput'))
 bind(root,'keydown',()=>root.classList.remove('pointerInput'))
 bind(root,'click',clicked)
 bind(root,'callschange',callsChanged)
 bind(root,'input',e=>{if(e.target.dataset.seek)play(+e.target.dataset.seek,+e.target.value/1000).catch(fail)})
 bind(root,'keydown',e=>{if(e.key==='Escape')back()})
 bind(document,'visibilitychange',()=>{if(!document.hidden){poll();readLast()}else {if(rec?.active())rec.cancel();profile.pause();stopTrack()}})
 bind(root,'paste',e=>{const f=e.clipboardData?.files?.[0];if(f&&room()&&!modal&&!threadSearch.active()&&!folders.active()&&!themes.active()&&!profile.active()&&!groupProfile.active()&&!editing&&!sending){e.preventDefault();choose(f)}})
 bind(root,'dragover',e=>e.preventDefault())
 bind(root,'drop',e=>{e.preventDefault();const f=e.dataTransfer?.files?.[0];if(f&&room()&&!modal&&!threadSearch.active()&&!folders.active()&&!themes.active()&&!profile.active()&&!groupProfile.active()&&!editing&&!sending)choose(f)})
 if(!service.demo&&!service.subscribe)reloadTimer=setInterval(poll,1800)
 const relativeTime=setInterval(()=>{if(!document.hidden&&!destroyed&&db){syncLive();hub.render();callProfile.update();profile.renderActions()}},30000)
 events.signal.addEventListener('abort',()=>clearInterval(relativeTime),{once:true})
 let unsub
 try{unsub=service.subscribe?.(()=>{pendingSync=true;syncPending()})}
 catch(error){teardown();throw error}
 const ready=refresh(true).then(()=>{if(!destroyed&&db)presence.start()}).catch(fail)
   .finally(()=>{starting=false;syncPending()})
 return {ready,destroy:teardown,back,refreshCalls:callsChanged,openTab:tab=>route('tab',tab),openUser:user=>{callProfile.release();profile.release();return act('direct',{user},'go')},openChat:rid=>{callProfile.release();profile.release();showRoom(rid)},openProfile:user=>openPerson(user),openCallProfile,refresh:()=>refresh(true),
   async switchUser(u){if(destroyed||!service.demo||busy||sending)return;service.switchUser(u);await refresh(true);host.onChange?.({page:id?'dialog':hub.page()==='chats'?'inbox':hub.page(),role:get(me).role})}}
}
