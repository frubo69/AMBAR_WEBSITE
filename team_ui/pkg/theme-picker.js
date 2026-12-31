// Preview paints the current room in place, keeping the composer and scroll position intact. Only Apply writes to the service.
function wireChatThemes({root,service,signal,icon,esc,ava,role,lastSeen,actor,room,act,haptic,reduced,motion,stopTrack,allowLocal,showRoom,onDone}){
 const styles={default:'Сияние',love:'Любовь',forest:'Лес',midnight:'Снег',dusk:'Кристалл',lagoon:'Лагуна',graphite:'Графит'}
 let pane,store,scene,token=0,edit,scope='',photoURL='',serial=0
 const cache=new Map()
 function persist(key,file){
   if(service.demo||!allowLocal){
     if(file===null)cache.delete(key)
     else if(file)cache.set(key,file)
     return Promise.resolve(cache.get(key))
   }
   if(!store)store=new Promise((resolve,reject)=>{
     const req=indexedDB.open('ambar-chat-backgrounds',1)
     req.onupgradeneeded=()=>req.result.createObjectStore('photos')
     req.onsuccess=()=>{req.result.onversionchange=()=>req.result.close();resolve(req.result)}
     req.onerror=()=>reject(req.error)
   })
   return store.then(db=>new Promise((resolve,reject)=>{
     const tx=db.transaction('photos',file===undefined?'readonly':'readwrite'),photos=tx.objectStore('photos')
     const req=file===null?photos.delete(key):file?photos.put(file,key):photos.get(key)
     tx.oncomplete=()=>resolve(req.result)
     tx.onabort=()=>reject(tx.error)
   }))
 }
 const keyOf=(actor,id)=>JSON.stringify([actor,id])
 // Freeze only the paint, never a copy of the message list, video or composer.
 function snapshot(target,preview=false){
   const paper=target?.querySelector(':scope>.paper')
   if(!paper||reduced()||document.hidden||!target.animate)return
   const old=target.dataset.wallpaper
   const layer=document.createElement('div')
   layer.className='wallFade'
   layer.setAttribute('aria-hidden','true')
   layer.inert=true
   layer.style.background=getComputedStyle(target).background
   if(preview||!old.startsWith('photo')){
     const ink=document.createElement('div'),css=getComputedStyle(paper)
     Object.assign(ink.style,{position:'absolute',inset:'0',background:css.background,opacity:css.opacity,
       webkitMask:css.webkitMask,mask:css.mask})
     layer.append(ink)
   }
   const colors=[]
   if(preview){
     const height=target.getBoundingClientRect().bottom
     for(const bubble of target.querySelectorAll('.feed .bub:not(.photoOnly):not(:has(.roundNote))')){
       const box=bubble.getBoundingClientRect()
       if(box.top<height&&box.bottom>0)colors.push([bubble,getComputedStyle(bubble).backgroundColor])
     }
   }
   return ()=>{
     const current=target.querySelector(':scope>.paper')
     if(!current||old===target.dataset.wallpaper&&!old.startsWith('photo'))return
     target.querySelector(':scope>.wallFade')?.remove()
     current.after(layer)
     const fade=layer.animate([{opacity:1},{opacity:0}],{duration:280,easing:'cubic-bezier(.33,0,.24,1)',fill:'both'})
     fade.finished.then(()=>layer.remove(),()=>layer.remove())
     const sameMode=old.endsWith('-day')===target.dataset.wallpaper.endsWith('-day')
     for(const [bubble,color] of colors){
       if(!bubble.isConnected)continue
       for(const effect of bubble.getAnimations())if(effect.id==='tintBlend')effect.cancel()
       if(!sameMode&&!bubble.closest('.self'))continue
       const next=getComputedStyle(bubble).backgroundColor
       if(next!==color)bubble.animate([{backgroundColor:color},{backgroundColor:next}],{id:'tintBlend',duration:220,easing:'ease-out'})
     }
   }
 }
 function refresh(animate=false){
   const el=root.querySelector('main.room')
   const r=room(),id=actor(),choice=r?.wallpaper||'default'
   if(!el)return
   if(edit){
      if(edit.me===id&&edit.source===r?.id)return
      close();return
   }
   const reveal=animate&&el.dataset.wallpaper!==choice&&snapshot(el,true)
   el.dataset.wallpaper=choice
   if(reveal)reveal()
   const key=keyOf(id,r?.id),use=choice.startsWith('photo')?key:''
   if(scope===use&&scene===el)return
   serial++;scene=el;scope=use
   if(photoURL)URL.revokeObjectURL(photoURL)
   photoURL='';el.style.removeProperty('--privatePhoto')
   const n=serial
   if(use)persist(key).then(file=>{
     if(!file||serial!==n||signal.aborted)return
     const url=photoURL=URL.createObjectURL(file)
     const image=new Image()
     image.src=url
     image.decode().then(()=>{
       if(url!==photoURL||serial!==n||signal.aborted)return
       el.style.setProperty('--privatePhoto','url('+url+')')
       const paper=el.querySelector(':scope>.paper')
       if(paper&&!edit)motion(paper,[{opacity:0},{opacity:getComputedStyle(paper).opacity}],270)
     }).catch(()=>{})
   }).catch(()=>{})
 }
 function close(){
   if(!edit)return false
   const d=edit
   edit=null;token++
   d.observer?.disconnect()
   d.target.classList.remove('themeEditing','themeVacant')
   d.target.style.removeProperty('--previewPhoto')
   d.target.style.removeProperty('--themeLift')
   for(const node of d.locked)node.inert=false
   d.placeholder?.remove();d.newPaper?.remove()
   pane?.remove();pane=null
   if(d.url)URL.revokeObjectURL(d.url)
   if(!signal.aborted)refresh()
   return true
 }
 function valid(){
   if(edit&&(actor()!==edit.me||edit.source!==room()?.id||edit.rid&&!edit.exists(edit.rid)||
      !edit.empty&&room()?.type==='group'&&room().owner!==edit.me))close()
 }
 function dismiss(saved=false){
   const d=edit
   if(!d)return false
   if(d.closing||d.saving&&!saved)return true
   d.closing=true
   const tray=pane?.querySelector('.themeTray')
   const finish=()=>{
     if(d!==edit)return
     close()
     if(saved&&d.empty)showRoom(d.rid)
     else if(!d.empty)d.target.querySelector('.identity')?.focus({preventScroll:true})
     onDone()
   }
   if(!saved){
     const reveal=snapshot(d.target,true)
     d.target.dataset.wallpaper=d.empty?'default':room()?.wallpaper||'default'
     d.target.style.removeProperty('--previewPhoto')
     reveal?.()
   }
   if(!tray){finish();return true}
   d.observer?.disconnect()
   d.target.classList.remove('themeEditing')
   const anim=motion(tray,[{transform:getComputedStyle(tray).transform},{transform:'translateY(calc(100% + 45px))'}],245,{easing:'cubic-bezier(.36,.08,.23,1)',fill:'forwards'})
   if(anim)anim.finished.then(finish,finish);else finish()
   return true
 }
 async function open({r,user,exists,leaveProfile}){
   if(r?.type==='group'&&r.owner!==actor())return
   close();stopTrack()
   const me=actor(),start=r?.wallpaper||'default'
   const gen=++token
   const target=root.querySelector('main.room')
   const d=edit={me,rid:r?.id,source:room()?.id,empty:!r,exists,target,url:'',file:null,locked:[]}
   if(!r){
     // No conversation is created by looking at a contact's theme.
     target.classList.add('themeVacant')
     target.dataset.wallpaper='default'
     if(!target.querySelector('.paper')){
       d.newPaper=document.createElement('div');d.newPaper.className='paper';target.append(d.newPaper)
     }
     d.placeholder=document.createElement('div');d.placeholder.className='themeBlank'
     d.placeholder.innerHTML=ava(user,40)+'<div class="col"><strong class="ell">'+esc(user.name)+'</strong><small class="ell">'+esc(lastSeen(user)||role(user))+'</small></div>'
     target.append(d.placeholder)
   }
   if(leaveProfile)await leaveProfile()
   if(edit!==d||gen!==token||signal.aborted)return
   valid();if(edit!==d)return
   const el=pane=document.createElement('section')
   let key=start.replace(/-day$/,''),light=start.endsWith('-day'),busy=false,selection=0
   if(!styles[key]&&key!=='photo')key='default'
   el.className='themeStage';el.setAttribute('role','dialog');el.setAttribute('aria-modal','true');el.setAttribute('aria-label','Тема чата')
   for(const node of [...target.children,...root.querySelectorAll('.inbox,.hubDock,.hubPane')]){
     if(!node.inert){node.inert=true;d.locked.push(node)}
   }
   const button=(k,label,html,cl='')=>'<button type="button" class="cursor-interaction '+cl+'" aria-label="'+label+'" data-theme="'+k+'">'+html+'</button>'
   const options=Object.entries(styles).map(([v,label])=>
     '<button type="button" aria-label="'+label+'" class="cursor-interaction themeCard" data-profile="wallpaper" data-value="'+v+'" data-wallpaper="'+v+'"><span class="paper"></span><i></i><i></i><span class="symbol">'+esc(label)+'</span></button>').join('')
   const photo=button('photo','Выбрать фото',icon('Images',25)+'<small>Фото</small>','themeCard photoChoice')
   el.innerHTML='<div class="themeTray"><div class="themeTopbar">'+button('cancel','Отмена',icon('X',24),'glass')+'<div><h2>Тема чата</h2><small class="themeScope" aria-live="polite"></small></div>'+button('day','Светлая тема',icon('MoonStar',24),'glass')+'</div>'+
     '<div class="themeRail">'+photo+options+'</div><input hidden type="file" class="themeFile" accept="image/png,image/webp,image/jpeg,image/avif"><div class="themeStatus" role="status" hidden></div>'+button('apply','Применить тему','Применить тему','themeApply')+'</div>'
   target.append(el)
   const q=s=>el.querySelector(s),field=q('.themeFile'),day=q('[data-theme=day]'),rail=q('.themeRail'),apply=q('.themeApply')
   const note=t=>{q('.themeStatus').textContent=t;q('.themeStatus').hidden=!t}
   const value=()=>key+(light?'-day':'')
   function update(animate=true){
     const reveal=animate&&snapshot(target,true)
     const flipped=day.getAttribute('aria-pressed')!==String(light)
     target.dataset.wallpaper=el.dataset.wallpaper=value()
     q('.themeScope').textContent=key==='photo'?'Фото · Только для вас':styles[key]+(r?.type==='group'?' · Для всей группы':' · Для обоих')
     day.setAttribute('aria-pressed',String(light));day.setAttribute('aria-label',light?'Тёмная тема':'Светлая тема')
     day.innerHTML=icon(light?'Sun':'MoonStar',23)
     for(const b of rail.children){
       b.dataset.wallpaper=(b.dataset.value||'photo')+(light?'-day':'')
       b.setAttribute('aria-pressed',String(b.dataset.wallpaper===value()))
     }
     const chosen=q('.themeCard[aria-pressed=true]')
     const left=Math.max(0,chosen.offsetLeft+chosen.clientWidth/2-rail.clientWidth/2)
     rail.scrollTo({left,behavior:animate&&!reduced()?'smooth':'instant'})
     if(animate){
       reveal?.()
       if(flipped)motion(day.querySelector('svg'),[{transform:'rotate(-45deg) scale(.6)',opacity:.2},{transform:'none',opacity:1}],245)
       else motion(chosen,[{scale:'.96'},{scale:'1'}],250)
     }
     const changed=value()!==start||!!d.file&&key==='photo'
     apply.dataset.dirty=String(changed)
     apply.textContent=changed?'Применить тему':'Выбрать фото из галереи'
     apply.setAttribute('aria-label',apply.textContent)
   }
   update(false)
   const tray=q('.themeTray'),feed=target.querySelector('.feed')
   function position(){
     if(edit!==d||d.closing||!feed||d.empty)return
     const nearEnd=feed.scrollHeight-feed.scrollTop-feed.clientHeight<48
     const lift=nearEnd?Math.max(0,feed.offsetTop+feed.clientHeight-tray.offsetTop):0
     target.style.setProperty('--themeLift',lift+'px')
   }
   position()
   d.observer=new ResizeObserver(position)
   d.observer.observe(tray);d.observer.observe(target)
   target.classList.add('themeEditing')
   q('[data-theme=cancel]').focus({preventScroll:true})
   motion(tray,[{transform:'translateY(calc(100% + 45px))'},{transform:'none'}],340,{easing:'cubic-bezier(.18,.84,.21,1)'})
   function photoURLFor(file){
     if(d.url)URL.revokeObjectURL(d.url)
     d.url=URL.createObjectURL(file)
     target.style.setProperty('--previewPhoto','url('+d.url+')')
   }
   field.onchange=async()=>{
     const file=field.files[0];field.value=''
     if(!file||busy||d.closing)return
     if(!/^image\/(png|webp|jpeg|avif)$/.test(file.type)||file.size>12*1024*1024)return note('Выберите фото JPG, PNG, WebP или AVIF до 12 МБ')
     const n=++selection,tmp=URL.createObjectURL(file)
     try{
       const img=new Image();img.src=tmp;await img.decode()
       if(gen!==token||n!==selection||busy||d.closing)return
       if(img.naturalWidth*img.naturalHeight>32000000)return note('Выберите фото до 32 Мп')
       note('');key='photo';d.file=file;photoURLFor(file);update()
     }catch{if(gen===token)note('Не удалось открыть фото')}
     finally{URL.revokeObjectURL(tmp)}
   }
   const save=async()=>{
     if(busy||gen!==token)return
     if(apply.dataset.dirty==='false'){field.click();return}
     busy=d.saving=true;apply.disabled=true;note('')
     try{
       if(!d.rid){
         const res=await act('direct',{user:user.id})
         if(token!==gen||actor()!==me)return
         d.rid=res?.room
       }
       if(!d.rid)throw Error('Диалог недоступен')
       const dest=keyOf(me,d.rid)
       const replacing=key==='photo'&&!!d.file
       const previous=replacing?await persist(dest):null
       if(gen!==token||me!==actor())return
       if(replacing)await persist(dest,d.file)
       try{
         if(gen!==token||me!==actor())return
         const res=await act('wallpaper',{room:d.rid,value:value()})
         if(!res||res.ok===false)throw Error('Повторите попытку')
         d.applied=true
       }finally{
         if(replacing&&!d.applied)await persist(dest,previous||null)
       }
       if(gen!==token||me!==actor())return
       if(key!=='photo'&&start.startsWith('photo'))persist(dest,null).catch(()=>{})
       if(d.file&&key==='photo'&&!d.empty){
         serial++;if(photoURL)URL.revokeObjectURL(photoURL)
         photoURL=d.url;d.url='';scope=dest;scene=target
         target.style.setProperty('--privatePhoto','url('+photoURL+')')
       }
       dismiss(true)
     }catch{if(token===gen)note('Не удалось сохранить тему. Попробуйте ещё раз.')}
     finally{d.saving=busy=false;apply.disabled=false}
   }
   el.onclick=e=>{
     e.stopPropagation()
     if(d.closing)return
     if(e.target===el){dismiss();return}
     const b=e.target.closest('button')
     if(!b||busy)return
     note('')
     switch(b.dataset.theme){
       case 'cancel':dismiss();return
       case 'day':light=!light;break
       case 'apply':save();return
       case 'photo':field.click();return
       default:if(!styles[b.dataset.value])return;selection++;key=b.dataset.value
     }
     haptic();update()
   }
   el.onkeydown=e=>{if(e.key==='Escape'){e.stopPropagation();if(!busy)dismiss()}}
   let drag
   rail.onpointerdown=e=>{if(e.pointerType==='mouse'&&e.button===0)drag={x:e.clientX,left:rail.scrollLeft}}
   rail.onpointermove=e=>{
     if(!drag||!(e.buttons&1))return
     const dx=e.clientX-drag.x
     if(Math.abs(dx)>5||drag.active){
       drag.active=true;rail.setPointerCapture(e.pointerId);rail.scrollLeft=drag.left-dx
     }
   }
   rail.onpointerup=rail.onpointercancel=()=>{drag=null}
   rail.onwheel=e=>{if(!e.deltaX&&e.deltaY&&!e.ctrlKey){rail.scrollLeft+=e.deltaY;e.preventDefault()}}
 }
 signal.addEventListener('abort',()=>{close();serial++;if(photoURL)URL.revokeObjectURL(photoURL);store?.then(db=>db.close()).catch(()=>{});cache.clear()},{once:true})
 return {open,close,dismiss,valid,refresh,snapshot,active:()=>!!edit}
}
