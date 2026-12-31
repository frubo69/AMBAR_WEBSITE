 // ── отправка без ожидания и лента по строкам (наш кусок внутри chat.js, ставит tools/build_team_ui.py) ──
 // Пакет ждал сервер: пока фото едут, раздел не отвечал, а ушёл из чата — отправка пропадала.
 // Теперь текст, фото и файл встают в ленту сразу, поле свободно, клавиатура на месте, из чата можно уйти.
 // Текст уходит своей очередью, вложения — своей; записи по-прежнему живут в outbox пакета.
 const unsent=new Map(),landed=new Map(),claimed=new Set(),mailing=new Set()
 let letterSerial=0
 // Неотправленное глазами ленты — обычные сообщения с номером «n1»: ни меню, ни ответа у них нет.
 const waiting=r=>[...unsent.values()].filter(t=>t.rid===r.id&&t.actor===me).flatMap(t=>(t.files||[null]).map((f,i)=>({
   id:'n'+t.key+(i?'_'+i:''),next:i,letter:t,author:me,ts:t.ts,text:i?'':t.text,reply:i?null:t.reply,
   ...(f?{file:f.look}:{}),...(t.files?.length>1?{album:'n'+t.key}:{})})))
 // Альбом на сервере пишется по снимку: пока дошёл не весь, в ленте стоит наш.
 const arrived=(r,list)=>{
   const ids=new Set([...unsent.values()].filter(t=>t.rid===r.id).flatMap(t=>(t.files||[]).map(f=>f.remote?.id)))
   return list.filter(m=>!m.deleted&&!(m.file&&ids.has(m.file.id)))
 }
 const sight=k=>msg(k)||waiting(room()).find(m=>m.id===k)
 const unsentRow=t=>'<div class="queuedRecord self" data-state="error"><div class="queuedStatus" role="status"><span>Не отправлено</span>'+
   btn('retryText:'+t.key,'Повторить отправку','Повторить')+ib('dropText:'+t.key,'Удалить неотправленное сообщение','Trash2','',17)+'</div></div>'
 function forgetLetter(item){
   unsent.delete(item.key)
   for(const f of item.files||[])if(f.look.local)URL.revokeObjectURL(f.look.local)
 }
 function post(input,text){
   const r=room(),list=fileDraft&&(fileDraft.photos||[fileDraft])
   const item={key:++letterSerial,actor:me,rid:id,since:r.since?.[me],nonce:uid(),text,reply,ts:Math.max(Date.now(),r.messages.at(-1)?.ts||0),state:'waiting',
     after:r.messages.at(-1)?.id||0,files:list&&list.map(({file})=>({file,remote:null,look:{id:'n'+(++letterSerial),
       name:file.name,mime:file.type,size:file.size,local:file.type.startsWith('image/')?URL.createObjectURL(file):''}}))}
   haptic('light');presence.idle()
   if(!list)sendOrigin=rememberSend(input,text)
   unsent.set(item.key,item)
   input.value='';nonce='';reply=null;fileDraft=null;storage.delete(id);renderRef();fit()
   if(sendOrigin)sendOrigin.scroll=sendOrigin.feed.scrollTop
   paint();bottom();sendOrigin=null
   refreshList();mailAll()
 }
 const mailAll=()=>{mail(false);mail(true)}
 async function mail(heavy){
   if(mailing.has(heavy))return
   mailing.add(heavy)
   try{
     for(let item;!destroyed&&(item=[...unsent.values()].find(t=>t.state==='waiting'&&!!t.files===heavy));){
       const live=()=>!destroyed&&me===item.actor&&unsent.get(item.key)===item
       item.state='sending'
       try{
         await deliver(item,live)
         if(!live())continue
         item.state='sent';item.seen=sequence
         pendingSync=true;syncPending()
       }catch(e){
         if(!live())continue
         if(e.status===409&&item.files){for(const f of item.files)f.remote=null;item.nonce=uid()}
         item.state='error';item.lost=!e.status;haptic('error')
         if(e.status||item.rid!==id)fail(e)
         if(item.rid===id)paint()
         refreshList()
       }
     }
   }finally{mailing.delete(heavy)}
 }
 // Связь моргнула — пробуем ещё: имя у письма прежнее, второй раз сервер его не запишет.
 async function deliver(item,live){
   for(const wait of [1500,4000,8000,0]){
     try{
       for(const f of item.files||[])if(!f.remote&&live()){
         f.file=await slim(f.file)
         f.remote=await service.upload(item.rid,f.file,false,0,false)
       }
       if(!live())return
       const media=!item.files?{}:item.files.length>1?{files:item.files.map(f=>f.remote.id)}:
         {file:item.files[0].remote.id,attachment:item.files[0].remote}
       return await service.act({op:'send',room:item.rid,text:item.text,nonce:item.nonce,reply:item.reply,...media})
     }catch(e){
       if(e.status&&e.status<500||!wait||!live())throw e
       await new Promise(done=>setTimeout(done,wait))
     }
   }
 }
 // Письмо доехало: его место занимает настоящее сообщение — без второго появления и без мигания фото.
 function settle(state,confirmed,seq){
   landed.clear()
   let again=false
   for(const item of [...unsent.values()]){
     const r=state.rooms.find(r=>r.id===item.rid)
     if(item.actor!==state.me||!r||r.since?.[state.me]!==item.since){forgetLetter(item);continue}
     const ids=item.files?.map(f=>f.remote?.id)
     const same=m=>ids?ids.includes(m.file?.id):!m.file&&!m.folder&&m.text===item.text&&(m.reply||null)===(item.reply||null)
     const real=r.messages.filter(m=>m.id>item.after&&m.author===item.actor&&!m.deleted&&!claimed.has(m.id)&&same(m)).slice(0,ids?10:1)
     if(real.length<(ids?.length||1)&&!(item.state==='sent'&&seq>item.seen)){
       // Связь пропадала и вернулась — неотправленное уходит само.
       if(item.lost&&item.state==='error'&&root.classList.contains('offline')){item.state='waiting';again=true}
       continue
     }
     for(const m of real){claimed.add(m.id);confirmed.set(m.id,null)}
     if(real.length&&id===r.id){
       landed.set('m'+real[0].id,'mn'+item.key)
       for(const f of item.files||[])if(f.look.local&&f.remote&&!blobUrls.has(f.remote.id)){blobUrls.set(f.remote.id,f.look.local);f.look.local=''}
     }
     forgetLetter(item)
   }
   if(again)mailAll()
 }
 // ── скрепка в приложении на айфоне ──
 // Шторку показывает приложение, странице остаются скрепка, подпись и отправка. Выбранное встаёт в ленту сразу:
 // человек уже нажал «Отправить» там.
 let parcel=null
 const clipAt=()=>{const b=$('.plus')?.getBoundingClientRect();return b&&{x:b.left,y:b.top,w:b.width,h:b.height}}
 function openTray(){
   const field=$('.upload'),input=$('.entry')
   if(!host.tray||!field)return false
   if(modal||editing||rec?.active())return true
   parcel={rid:id,was:input.value,text:input.value}
   host.tray.on=trayed
   // Своей скрепки страница больше не показывает: из неё уже растёт шторка.
   const plus=$('.plus'),look=getComputedStyle(plus)
   host.tray.open(clipAt(),input.value,look.backgroundColor,look.color)
   plus.style.visibility='hidden'
   input.blur()
   field.multiple=true;field.accept='';field.click()
   return true
 }
 function trayed(d){
   const plus=$('.plus')
   // Шторка вырастает из скрепки: под ней второй быть не должно.
   if(plus&&'on' in d)plus.style.visibility=d.on?'hidden':''
   if(d.ask&&plus)host.tray.place(clipAt())
   if(!parcel||!('text' in d))return
   if(d.sent){parcel.text=d.text;return}
   const {rid,was}=parcel,input=$('.entry')
   parcel=null
   if(id===rid&&input&&d.text!==was){input.value=d.text;fit();remember()}
 }
 function leaveTray(){if(parcel){parcel=null;host.tray.close()}}
 function sendPicked(files){
   const {rid,text}=parcel,input=$('.entry')
   parcel=null
   if(destroyed||!input||id!==rid)return
   const fits=f=>f.size&&f.size<=10*1024*1024,good=files.filter(fits),photos=good.filter(f=>f.type.startsWith('image/'))
   if(good.length<files.length)announce('Файл больше 10 МБ не отправлен')
   if(!good.length){input.value=text;fit();remember();return}
   // Фото — альбомом, ролик и файл — каждый своим сообщением: так их хранит сервер. Подпись — у первого.
   const parts=good.filter(f=>!photos.includes(f)).map(f=>[f])
   if(photos.length)parts.unshift(photos.slice(0,10))
   let words=text.trim()
   for(const part of parts){
     for(const f of part)f.ready=true
     fileDraft=part.length>1?{photos:part.map(file=>({file})),file:part[0]}:{file:part[0],voice:false,duration:0,round:false}
     post(input,words);words=''
   }
 }
 // Фото с айфона — по пять мегабайт и больше: до 2560 точек, как в телеграме. Не вышло — уходит как есть.
 const slims=f=>/^image\/(jpeg|png|webp|heic|heif)$/.test(f.type)
 const maxSize=f=>slims(f)?60:10
 async function slim(file){
   // Из шторки приложения фото приходит уже готовым, а «HD» — и крупнее обычного.
   if(file.ready||!slims(file)||file.size<700*1024&&!/hei[cf]$/.test(file.type))return file
   const pic=new Image(),url=URL.createObjectURL(file)
   try{
     pic.src=url;await pic.decode()
     const w=pic.naturalWidth,h=pic.naturalHeight,k=Math.min(1,2560/Math.max(w,h))
     // Уже в размер (приложение на айфоне уменьшает само) — второй раз не пережимаем: и ждать дольше, и вид хуже.
     if(k===1&&file.type==='image/jpeg'&&file.size<4*1024*1024)return file
     const sheet=document.createElement('canvas'),ink=sheet.getContext('2d')
     sheet.width=Math.round(w*k);sheet.height=Math.round(h*k)
     ink.fillStyle='#fff';ink.fillRect(0,0,sheet.width,sheet.height)
     ink.drawImage(pic,0,0,sheet.width,sheet.height)
     const out=await new Promise(done=>sheet.toBlob(done,'image/jpeg',.86))
     sheet.width=sheet.height=0
     if(out&&out.size<file.size)file=new File([out],file.name.replace(/\.\w+$/,'')+'.jpg',{type:'image/jpeg'})
   }catch{}
   finally{URL.revokeObjectURL(url)}
   if(file.size>10*1024*1024)throw Object.assign(Error('Фото слишком тяжёлое'),{status:413})
   return file
 }
 // Лента по строкам. Пакет на каждую перемену собирал её заново: фото мигали, движение обрывалось.
 // Строка, которая не изменилась, остаётся тем же узлом; изменилась — новая продолжает с того же места.
 function lay(feed,rows,fresh,arrival){
   const before=new Map()
   if(fresh||arrival)stopLanding()
   if(!fresh)for(const n of feed.children)if(n._key)before.set(n._key,n)
   const draft=document.createElement('div')
   const nodes=rows.map(([key,html])=>{
     const old=before.has(key)?key:landed.get(key),was=before.get(old)
     before.delete(old)
     if(was?._html===html)return was
     draft.innerHTML=html
     const node=draft.firstElementChild
     node._key=key;node._html=html
     if(was){was.before(node);carry(was,node);was.remove()}
     return node
   })
   const stay=new Set(nodes)
   for(const n of [...feed.childNodes])if(!stay.has(n)&&(fresh||n._key||!n.classList?.contains('queuedRecord')))n.remove()
   let at=feed.firstChild
   for(const n of nodes){
     if(n===at)at=at.nextSibling
     else feed.insertBefore(n,at)
     if(arrival)for(const a of n.getAnimations?.()||[])if(a.id==='history-rise'||a.id==='message-arrive')a.cancel()
   }
 }
 // Галочка сменилась на полпути: движение и уже показанные фото переходят в новую строку.
 function carry(was,node){
   const old=$$('img[data-img]',was),now=$$('img[data-img]',node),moved=landed.get(node._key)===was._key
   now.forEach((img,i)=>{
     const seen=moved?old.length===now.length&&old[i]:old.find(o=>o.dataset.img===img.dataset.img)
     if(!seen||!seen.getAttribute('src'))return
     seen.dataset.img=img.dataset.img;img.replaceWith(seen)
   })
   const wall=$('.mosaic',was),next=$('.mosaic',node)
   if(wall&&next&&old.length===now.length)next.className=wall.className
   for(const [from,to] of [[was,node],[$('.bub',was),$('.bub',node)],[$('time',was),$('time',node)]]){
     if(!from||!to)continue
     for(const move of from.getAnimations?.()||[]){
       const at=landing?landing.moves.indexOf(move):-1
       if(at<0&&move.id!=='history-rise'&&move.id!=='message-arrive')continue
       const go=to.animate(move.effect.getKeyframes(),{...move.effect.getTiming(),id:move.id})
       go.currentTime=move.currentTime
       if(at<0)continue
       landing.moves[at]=go
       if(move.id!=='send-y')continue
       const job=landing,done=()=>{if(landing===job)stopLanding()}
       go.finished.then(done,()=>{})
     }
   }
   if(landing?.line===was){landing.line=node;node.classList.add('textArriving')}
 }
