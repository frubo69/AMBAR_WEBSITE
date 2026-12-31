// Keep the original spelling in the bubble and use only parsed HTTP(S) destinations.
function* messageURLs(text){
 for(const hit of text.matchAll(/https?:\/\/[^\s<>"'«»“”‘’]+/gi)){
   if(hit.index&&/[\p{L}\p{N}_]/u.test(text[hit.index-1]))continue
   const raw=hit[0],authority=raw.match(/^https?:\/\/([^/?#]+)/i)?.[1]
   if(!authority||authority.includes('@')||/[\\\u0000-\u001f\u007f]/.test(raw))continue
   // Drop surrounding punctuation, but keep balanced brackets in paths and IPv6 hosts.
   const surplus={')':raw.split(')').length-raw.split('(').length,']':raw.split(']').length-raw.split('[').length,'}':raw.split('}').length-raw.split('{').length}
   let end=raw.length
   while(end){
     const c=raw[end-1]
     if(surplus[c]>0)surplus[c]--
     else if(!/[.,!?:;…]/.test(c))break
     end--
   }
   const label=raw.slice(0,end)
   let url
   try{url=new URL(label)}catch{continue}
   if(['http:','https:'].includes(url.protocol)&&!url.username&&!url.password)yield {start:hit.index,label,url}
 }
}
function messageLinks(m){
 const urls=new Map()
 for(const text of [m.text,m.caption,m.file?.caption]){
   if(text)for(const {url} of messageURLs(String(text)))urls.set(url.href,url)
 }
 return [...urls.values()]
}
function messageText(text,esc,allowExternal=true){
 text=String(text??'')
 let html='',cursor=0
 for(const {start,label,url} of messageURLs(text)){
   html+=esc(text.slice(cursor,start))
   html+=allowExternal?
     '<a class="messageLink cursor-interaction" href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+esc(label)+'</a>':
     '<span class="messageLink">'+esc(label)+'</span>'
   cursor=start+label.length
 }
 return html+esc(text.slice(cursor))
}
function wireShared({el,motion,authorName,service,icon,esc,day,now,bytes,duration,type,jump,fail,haptic,playback,roomId,allowExternal=false}){
 const tabs={media:'Медиа',files:'Файлы',music:'Музыка',voice:'Голосовые',links:'Ссылки'}
 const empty={media:'Пока нет фото и видео',files:'Пока нет файлов',music:'Пока нет музыки',voice:'Пока нет голосовых',links:'Пока нет ссылок'}
 const keyOf={image:'media',video:'media',file:'files',audio:'music',voice:'voice'}
 const $=(sel,node=el)=>node.querySelector(sel)
 const action=(what,label,html,cls,attrs='')=>'<button type="button" class="cursor-interaction '+cls+'" aria-label="'+esc(label)+'" data-shared="'+what+'" '+attrs+'>'+html+'</button>'
 const describe=m=>day(m.ts)+' · '+now(m.ts)
 const stamp=t=>duration(Math.max(0,Math.floor(t||0)))
 const original=id=>action('jump:'+id,'К сообщению',icon('ChevronRight',18),'shJump')
 const events=new AbortController(),listen=(target,name,fn)=>target.addEventListener(name,fn,{signal:events.signal})
 const opened=new Set(),downloads=new Map()
 let selected='media',manual=false,groups={},byId=new Map(),painted='',playingRow=null,viewer=null,dead=false
 const keys=Object.keys(tabs)
 el.innerHTML='<div class="shTabs" role="tablist" aria-label="Общие материалы">'+
   '<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   keys.map(k=>action('tab:'+k,tabs[k],tabs[k],'shTab','role="tab"')).join('')+
   '</div></div><div class="shBody" role="tabpanel"></div>'
 const rail=$('.shTabs'),body=$('.shBody'),options=[...rail.querySelectorAll('button')]
 const lens=wireTabLens({nav:rail,signal:events.signal,haptic:()=>haptic?.(),initial:0,scrollable:true,variable:true})
 function align(){
   const w=rail.clientWidth
   if(!w)return
   const label=w<353?'Голос':'Голосовые'
   if(options[3].textContent!==label)options[3].textContent=label
   rail.style.fontSize=Math.min(15,Math.max(10,w/(w<353?24:26)))+'px'
   lens.select(keys.indexOf(selected),false)
 }
 const resize=new ResizeObserver(align)
 resize.observe(rail)
 align()
 function tile({id,file:f}){
   const video=type(f)==='video'
   return action('view:'+id,video?'Смотреть видео':'Открыть фото',icon(video?'CirclePlay':'Image',23)+
     (video?'<span>'+icon('Play',12)+'<small></small></span>':''),'shTile','data-thumb="'+id+'"')
 }
 function linkRow({m,url}){
   const label=esc(url.hostname)
   const text='<span class="shLetter">'+esc(url.hostname[0].toUpperCase())+'</span><span class="shInfo"><b>'+label+'</b><small>'+esc(url.href)+'</small></span>'
   const primary=allowExternal?'<a class="shPrimary cursor-interaction" data-shared="link:'+m.id+'" href="'+esc(url.href)+'" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">'+text+'</a>':
     action('link:'+m.id,'К сообщению со ссылкой · '+url.hostname,text,'shPrimary')
   return '<div class="shRow">'+primary+original(m.id)+'</div>'
 }
 function fileRow(m){
   const f=m.file
   const html='<span class="shLetter">'+icon('FileText',21)+'</span><span class="shInfo"><b>'+esc(f.name)+'</b><small>'+
     esc((f.size?bytes(f.size)+' · ':'')+describe(m))+'</small></span>'+icon('Download',18)
   return '<div class="shRow">'+action('save:'+m.id,'Скачать '+f.name,html,'shPrimary')+original(m.id)+'</div>'
 }
 function soundRow(m){
   const f=m.file,id=m.id,voice=type(f)==='voice',title=voice?describe(m):f.name
   const text=voice&&f.transcript,expanded=opened.has(id)
   return '<div class="shClip" data-aid="'+id+'"><div class="shRow">'+
     action('play:'+id,'Воспроизвести · '+title,icon('Play',18),'shListen','aria-pressed="false"')+
     '<div class="shTrack"><b>'+esc(title)+'</b><div><input type="range" min="0" max="1000" value="0" data-shared="seek:'+id+'" aria-label="Перемотка"><small>'+
       (f.duration?stamp(Math.round(f.duration)):'0:00')+'</small></div></div>'+
     (text?action('transcript:'+id,'Расшифровка','А'+icon('ChevronDown',13),'shLetters','aria-expanded="'+expanded+'"'):'')+original(id)+'</div>'+
     (text?'<div class="shTranscript" '+(expanded?'':'hidden')+'>'+esc(text)+'</div>':
       voice&&f.asr==='queued'?'<small class="shCaption">Распознаём речь…</small>':'')+'</div>'
 }

 // One temporary URL per consumer. A stale completion is released, never attached to a reused row.
 function release(src){if(src?.startsWith('blob:'))URL.revokeObjectURL(src)}
 async function source(file,current,download=false){
   const blob=await service.blob(file)
   if(dead||!current())return
   if(typeof blob==='string'){
     if(!/^data:(image|video|audio)\//i.test(blob)&&!(download&&/^data:(application\/(pdf|zip|octet-stream)|text\/plain)[;,]/i.test(blob)))throw Error('Файл недоступен')
     return blob
   }
   return URL.createObjectURL(blob)
 }
 function detach(node){
   if(!node)return
   const src=node.getAttribute('src')
   node.pause?.()
   node.removeAttribute('src')
   node.load?.()
   node.remove()
   release(src)
 }
 const waiting=new Set(),wanted=new Map()
 let jobs=0
 function flush(){
   while(!dead&&jobs<3&&waiting.size){
     const cell=waiting.values().next().value
     waiting.delete(cell)
     const ticket=wanted.get(cell),file=byId.get(+cell.dataset.thumb)?.file
     if(!ticket||!file)continue
     const valid=()=>!dead&&wanted.get(cell)===ticket
     jobs++
     source(file,valid).then(src=>{
       if(!src||!valid())return release(src)
       const video=type(file)==='video',node=document.createElement(video?'video':'img')
       if(video){
         node.muted=true;node.playsInline=true;node.preload='metadata'
         node.onloadedmetadata=()=>{if(valid()&&Number.isFinite(node.duration))$('small',cell).textContent=stamp(node.duration)}
       }else{node.alt='';node.decoding='async'}
       node.onerror=()=>{if(valid()){detach(node);cell.classList.add('shMissing')}}
       node.src=src;cell.prepend(node)
     }).catch(()=>{if(valid())cell.classList.add('shMissing')}).finally(()=>{jobs--;flush()})
   }
 }
 const observer=new IntersectionObserver(entries=>{
   for(const {target:cell,isIntersecting} of entries){
     if(!body.contains(cell))continue
     if(isIntersecting&&!wanted.has(cell)){wanted.set(cell,{});waiting.add(cell)}
     else if(!isIntersecting){wanted.delete(cell);waiting.delete(cell);detach($('img,video',cell))}
   }
   flush()
 },{root:el.closest('.profileScroll'),rootMargin:'90px 0px'})
 function clearTiles(){
   observer.disconnect();waiting.clear();wanted.clear()
   body.querySelectorAll('img,video').forEach(detach)
 }

 // The library mirrors the messenger player. Its rows can go away while a track plays.
 function paintSound(row,track){
   const ctrl=$('.shListen',row),seek=$('input',row),a=track?.media
   const active=!!a&&!a.paused&&!a.ended
   const total=Number.isFinite(a?.duration)&&a.duration>0?a.duration:byId.get(+row.dataset.aid)?.file?.duration||0
   const time=a?.currentTime||0,progress=total?Math.min(time/total,1):0
   if(ctrl.getAttribute('aria-pressed')!==String(active)){
     ctrl.setAttribute('aria-pressed',String(active));ctrl.setAttribute('aria-label',active?'Пауза':'Воспроизвести')
     ctrl.innerHTML=icon(active?'Pause':'Play',18)
   }
   ctrl.toggleAttribute('data-busy',!!track&&!a)
   seek.value=Math.round(progress*1000)
   seek.style.setProperty('--played',progress*100+'%')
   seek.setAttribute('aria-valuetext',stamp(time)+' из '+stamp(total))
   $('small',row).textContent=time||active?stamp(time):stamp(Math.round(total))
 }
 function syncAudio(){
   if(dead)return
   const track=playback.current()
   const row=track&&track.room===roomId()&&byId.get(track.id)?.file?.id===track.file.id?
     $('[data-aid="'+track.id+'"]',body):null
   if(playingRow&&playingRow!==row&&body.contains(playingRow))paintSound(playingRow,null)
   playingRow=row
   if(row)paintSound(row,track)
 }
 const unsubscribe=playback.listen(syncAudio)
 function pause(){
   viewer?.node.querySelector('video')?.pause()
 }
 async function sound(m,fraction){
   const rid=roomId()
   if(!dead&&rid)await playback.audio(rid,m,fraction)
 }

 const photos=wirePhotoViewer({
   root:el,signal:events.signal,icon,esc,motion,
   reduced:()=>matchMedia('(prefers-reduced-motion: reduce)').matches,
   load:async item=>{
     const current=viewer
     const url=await source(item.file,()=>viewer===current&&byId.get(item.id)?.file?.id===item.file.id)
     if(!url||!current||viewer!==current){release(url);throw Error('Фото недоступно')}
     current.urls.add(url)
     return url
   },
   save:item=>save(item),
   close:()=>closePreview()
 })
 function closePreview(){
   if(!viewer)return false
   const {node,trigger,urls}=viewer
   viewer=null
   photos.reset()
   if(urls)for(const url of urls)release(url)
   const media=$('img,video',node)
   if(media){
     media.onplay=media.onerror=null
     // A playing video takes its URL with it. Other previews are owned here.
     if(playback.current()?.media===media)playback.detach(media)
     else detach(media)
   }
   node.remove()
   rail.inert=body.inert=false
   if(!dead&&trigger.isConnected)trigger.focus({preventScroll:true})
   return true
 }
 async function view(m,trigger){
   closePreview()
   const rid=roomId(),video=type(m.file)==='video'
   const node=document.createElement('div')
   const current=viewer={node,id:m.id,file:m.file.id,trigger}
   node.className='shViewer';node.setAttribute('role','dialog');node.setAttribute('aria-modal','true')
   node.setAttribute('aria-label',video?'Просмотр видео':'Просмотр фото')
   if(!video){
     current.urls=new Set()
     current.items=groups.media.filter(item=>type(item.file)==='image').reverse().map(item=>({
       id:item.id,file:item.file,name:authorName(item.author),date:describe(item),caption:item.text||''
     }))
     rail.inert=body.inert=true
     el.append(node)
     photos.open({stage:node,items:current.items,index:current.items.findIndex(item=>item.id===m.id),from:trigger})
     $('.pvBack',node).dataset.shared='close'
     return
   }
   node.innerHTML='<div class="shTools">'+action('close','Закрыть',icon('X',22),'shClose')+
     '<small>'+esc(describe(m))+'</small>'+action('save:'+m.id,'Скачать',icon('Download',21),'shSave')+'</div>'+
     '<div class="shStage"><span role="status">Загрузка…</span></div>'+
     action('jump:'+m.id,'К сообщению','К сообщению'+icon('ChevronRight',16),'shOrigin')
   rail.inert=body.inert=true
   el.append(node);$('.shClose',node).focus({preventScroll:true})
   try{
     const src=await source(m.file,()=>viewer===current)
     if(!src||viewer!==current)return release(src)
     const media=document.createElement(video?'video':'img')
     if(video){
       media.controls=true;media.playsInline=true;media.preload='metadata'
       media.onplay=()=>{
         if(dead||viewer!==current||!rid||rid!==roomId()||byId.get(m.id)?.file?.id!==m.file.id)return media.pause()
         playback.video(rid,m,media)
       }
     }else media.alt=m.file.name
     media.onerror=()=>{if(viewer===current){detach(media);$('.shStage',node).textContent='Не удалось открыть файл'}}
     media.src=src
     $('.shStage',node).replaceChildren(media)
   }catch(e){if(viewer===current){closePreview();fail(e)}}
 }
 async function save(m){
   const src=await source(m.file,()=>byId.get(m.id)?.file?.id===m.file.id,true)
   if(!src||dead)return release(src)
   const a=document.createElement('a')
   a.href=src;a.download=m.file.name;a.rel='noopener'
   el.append(a);a.click();a.remove()
   if(src.startsWith('blob:'))downloads.set(src,setTimeout(()=>{downloads.delete(src);release(src)},30000))
 }

 function render(){
   const list=groups[selected]||[]
   for(const b of options){
     const on=b.dataset.shared==='tab:'+selected
     b.setAttribute('aria-selected',String(on));b.tabIndex=on?0:-1
   }
   const draw={media:tile,files:fileRow,voice:soundRow,music:soundRow,links:linkRow}[selected]
   const html=list.length?list.map(draw).join(''):'<div class="shEmpty">'+empty[selected]+'</div>'
   const signature=selected+html+(selected==='media'?list.map(m=>m.file.id).join(','):'')
   if(painted===signature)return
   painted=signature
   clearTiles()
   body.classList.toggle('shGrid',selected==='media'&&!!list.length)
   body.setAttribute('aria-label',tabs[selected])
   body.innerHTML=html
   body.querySelectorAll('[data-thumb]').forEach(cell=>observer.observe(cell))
   syncAudio()
 }
 function update(messages){
   if(dead)return
   groups={media:[],files:[],music:[],voice:[],links:[]}
   byId=new Map()
   for(let i=messages.length-1;i>=0;i--){
     const m=messages[i]
     if(!m||m.deleted||!Number.isSafeInteger(m.id)||byId.has(m.id))continue
     byId.set(m.id,m)
     if(m.file)groups[keyOf[type(m.file)]||'files'].push(m)
     for(const url of messageLinks(m))groups.links.push({m,url})
   }
   for(const k of opened)if(!byId.has(k))opened.delete(k)
   if(viewer&&(byId.get(viewer.id)?.file?.id!==viewer.file||viewer.items?.some(item=>byId.get(item.id)?.file?.id!==item.file.id)))closePreview()
   if(!manual&&!playingRow&&!viewer){
     const first=keys.find(k=>groups[k].length)||'media'
     if(first!==selected){selected=first;lens.select(keys.indexOf(first),false)}
   }
   render()
 }
 function select(k){
   manual=true
   if(selected===k)return
   const lifted=rail.classList.contains('isLifting')
   selected=k;lens.select(keys.indexOf(k),true);render()
   if(!lifted)haptic?.()
 }
 async function activate(control){
   const [act,key]=control.dataset.shared.split(':'),m=byId.get(+key)
   if(act==='tab')return select(key)
   if(act==='close')return closePreview()
   if(!m)return
   if(act==='jump'||act==='link'){closePreview();return jump(m.id)}
   if(act==='save')return save(m)
   if(act==='view')return view(m,control)
   if(act==='play')return sound(m)
   if(act==='transcript'){
     const expanded=!opened.has(m.id)
     if(expanded)opened.add(m.id);else opened.delete(m.id)
     control.setAttribute('aria-expanded',String(expanded))
     $('.shTranscript',control.closest('.shClip')).hidden=!expanded
     haptic?.()
   }
 }
 listen(el,'click',e=>{
   const ctrl=e.target.closest('[data-shared]')
   if(!ctrl)return
   e.stopPropagation()
   if(ctrl.tagName==='A'&&allowExternal){pause();return}
   activate(ctrl).catch(fail)
 })
 listen(el,'input',e=>{
   const key=e.target.dataset.shared
   if(!key?.startsWith('seek:'))return
   const m=byId.get(+key.slice(5))
   if(m)sound(m,e.target.valueAsNumber/1000).catch(fail)
 })
 listen(el,'wheel',e=>{if(viewer&&!e.ctrlKey)e.preventDefault()})
 listen(el,'keydown',e=>{
   if(viewer&&e.key==='Escape'){e.preventDefault();e.stopPropagation();closePreview();return}
   if(viewer&&e.key==='Tab'){
     const first=$('.shClose',viewer.node),last=$('.shOrigin',viewer.node)
     if(e.target===(e.shiftKey?first:last)){e.preventDefault();(e.shiftKey?last:first).focus({preventScroll:true})}
     return
   }
   if(!options.includes(e.target))return
   const i=options.indexOf(e.target),n=keys.length
   const to={ArrowLeft:(i+n-1)%n,ArrowRight:(i+1)%n,Home:0,End:n-1}[e.key]
   if(to===undefined)return
   e.preventDefault();select(keys[to]);options[to].focus()
 })
 function destroy(){
   dead=true;unsubscribe();events.abort();resize.disconnect();clearTiles();closePreview()
   downloads.forEach((timer,src)=>{clearTimeout(timer);release(src)})
   downloads.clear();byId.clear();opened.clear();groups={};painted=''
   el.replaceChildren()
 }
 return {update,destroy,pause,closePreview}
}
