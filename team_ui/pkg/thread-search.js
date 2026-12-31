// Only published speech is readable in search, copy and the conversation.
function messageTranscript(file){
 if(!file?.transcript)return ''
 return file.voice||file.round&&file.asr==='ready'&&file.mime?.startsWith('video/')?file.transcript:''
}
// Both searches treat the query as plain text and highlight escaped message content.
function searchPattern(term){return new RegExp(term.replace(/[.*+?^\$\{\}()|[\]\\]/g,'\\$&'),'giu')}
function markSearchText(text,pattern,esc){
   if(!pattern)return esc(text)
   let html='',start=0
   for(const hit of text.matchAll(pattern)){
     html+=esc(text.slice(start,hit.index))+'<mark class="tsMark">'+esc(hit[0])+'</mark>'
     start=hit.index+hit[0].length
   }
   return html+esc(text.slice(start))
 }
function clearMessageMarks(node){
 for(const mark of node.querySelectorAll('mark.tsMark'))mark.replaceWith(mark.textContent)
 node.normalize()
 node.classList.remove('tsMarked')
}
// Match the complete message once, even when a phrase crosses a URL boundary.
// Split text nodes only, keeping each link and its navigation policy intact.
function markMessageText(node,pattern){
 const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT),parts=[]
 for(let part=walker.nextNode();part;part=walker.nextNode())parts.push(part)
 const hits=node.textContent.matchAll(pattern)
 let hit=hits.next().value,offset=0
 for(const part of parts){
   if(!hit)break
   const end=offset+part.length,frag=document.createDocumentFragment()
   let cursor=0
   while(hit&&hit.index<end){
     const from=Math.max(0,hit.index-offset),to=hit.index+hit[0].length
     const mark=document.createElement('mark')
     mark.className='tsMark'
     mark.textContent=part.data.slice(from,to-offset)
     frag.append(part.data.slice(cursor,from),mark)
     cursor=to-offset
     if(to>end)break
     hit=hits.next().value
   }
   if(cursor){frag.append(part.data.slice(cursor));part.replaceWith(frag)}
   offset=end
 }
}
function highlightMatch(bubble,m,pattern,esc){
   let first
   for(const [text,selector] of [[m.text,'.words'],[messageTranscript(m.file),'.transcript'],[m.file?.name,'button.file .ell']]){
     if(!text||text.search(pattern)<0)continue
     let node=bubble.querySelector(selector)
     if(!node||node.closest('.speech[aria-hidden="true"]')){
       // A collapsed transcript or a photo's filename may be the only match.
       node=document.createElement('span')
       node.className='tsExtra'
       node.innerHTML=selector==='.transcript'?messageText(text,esc,false):esc(text)
       if(selector==='.transcript'&&bubble.querySelector('.speech'))bubble.querySelector('.speech').after(node)
       else bubble.querySelector('time').before(node)
     }
     if(node.classList.contains('tsMarked'))clearMessageMarks(node)
     markMessageText(node,pattern)
     node.classList.add('tsMarked')
     first ||= node.querySelector('.tsMark')
   }
   return first
}
// The feed stays mounted. Older pages are searched separately until a jump loads them into the chat.
function wireThreadSearch({root,signal,service,icon,esc,ava,get,now,day,summary,room,messages,me,motion,reduced,fail,haptic,jump}){
 let session
 const active=()=>!!session
 const control=(key,label,html,cl='',attrs='')=>'<button type="button" class="cursor-interaction '+cl+'" data-ts="'+key+'" aria-label="'+esc(label)+'" '+attrs+'>'+html+'</button>'
 const calendar='<svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M10 21H5a3 3 0 0 1-3-3V7a3 3 0 0 1 3-3h12a3 3 0 0 1 3 3v3M7 2v4m8-4v4M2 9h18"/><circle cx="16" cy="16" r="4.25"/><path d="m19 19 3.2 3.2"/></svg>'
 const dateKey=ts=>{
   const d=new Date(ts)
   return [d.getFullYear(),String(d.getMonth()+1).padStart(2,'0'),String(d.getDate()).padStart(2,'0')].join('-')
 }
 const total=n=>n+' '+(n%100>=11&&n%100<=14?'сообщений':n%10===1?'сообщение':n%10>=2&&n%10<=4?'сообщения':'сообщений')
 const current=s=>session===s&&me()===s.actor&&room()?.id===s.rid&&!room().hidden&&s.feed.parentNode===s.main
 const version=(r,actor)=>JSON.stringify([r.historyRev,r.since?.[actor],r.members,r.messages[0]?.id])
 function unmark(s){
   for(const extra of s.feed.querySelectorAll('.tsExtra'))extra.remove()
   for(const node of s.feed.querySelectorAll('.tsMarked'))clearMessageMarks(node)
   s.feed.querySelector('.tsCurrent')?.classList.remove('tsCurrent')
 }
 function highlight(s){
   unmark(s)
   if(!s.pattern)return
   const byId=new Map(s.hits.map(({m})=>[String(m.id),m]))
   for(const line of s.feed.querySelectorAll('.line[data-mid]')){
     const m=byId.get(line.dataset.mid)||Array.from(line.querySelectorAll('.mosaic [data-img]'),img=>byId.get(img.dataset.img)).find(Boolean)
     if(!m)continue
     highlightMatch(line.querySelector('.bub'),m,s.pattern,esc)
   }
 }
 function row(s,{m,text}){
   const user=get(m.author),name=m.author===s.actor?'Вы':user.name
   const first=s.pattern?text.search(s.pattern):0
   const start=Math.max(0,first-16),end=first+Math.max(120,s.term.length)
   const snippet=(start?'…':'')+text.slice(start,end)+(end<text.length?'…':'')
   const when=day(m.ts),stamp=when==='Сегодня'?now(m.ts):when
   const body=ava(user,47)+'<span class="tsPreview"><span class="tsMeta"><b class="ell">'+esc(name)+'</b><time>'+esc(stamp)+'</time></span><span class="tsSnippet">'+markSearchText(snippet,s.pattern,esc)+'</span></span>'
   return control('hit',name+' · '+stamp+' · '+snippet,body,'tsHit','data-ts-mid="'+esc(m.id)+'"')
 }
 function listRows(s){
   if(!s.listing)return
   const before=s.results.scrollTop
   const end=Math.min(s.limit,s.hits.length)
   const html=s.hits.slice(0,end).map(hit=>row(s,hit)).join('')
   s.results.innerHTML=html+(end<s.hits.length?control('more','Показать ещё','Показать ещё','tsMore'):'')||
     '<div class="blank">'+icon('Search',31)+(s.loading?'Поиск…':s.error?'Не удалось загрузить историю':s.term||s.date?'Ничего не найдено':'Введите запрос или выберите дату')+'</div>'
   s.results.scrollTop=before
 }
 function controls(s){
   const n=s.hits.length,i=s.hits.findIndex(hit=>hit.m.id===s.mid)
   s.clear.hidden=!s.input.value
   s.dayClear.hidden=!s.date
   if(s.date)s.dayClear.querySelector('span').textContent=s.date.split('-').reverse().join('.')
   s.dayPicker.classList.toggle('tsFiltered',!!s.date)
   s.toggle.textContent=s.listing?'В чате':'Списком'
   s.toggle.setAttribute('aria-label',s.toggle.textContent)
   s.toggle.setAttribute('aria-pressed',String(s.listing))
   s.nav.hidden=s.listing||!n
   s.up.disabled=i<0||i===n-1
   s.down.disabled=i<=0
   s.count.textContent=s.listing?total(n):n?(i+1)+' из '+n:s.loading?'Поиск…':s.error?'':s.term||s.date?'Ничего не найдено':''
   s.count.hidden=!s.count.textContent
   s.retry.hidden=!s.error
   s.feed.querySelector('.tsCurrent')?.classList.remove('tsCurrent')
   if(s.mid!=null)(s.feed.querySelector('[data-mid="'+s.mid+'"]')||s.feed.querySelector('[data-img="'+s.mid+'"]')?.closest('.line'))?.classList.add('tsCurrent')
 }
 async function locate(s){
   if(s.jumping||s.mid==null||s.listing)return
   const mid=s.mid
   s.jumping=true
   try{
     await jump(mid)
     if(!current(s)||s.listing||s.mid!==mid)return
     const item=s.feed.querySelector('.tsCurrent'),first=item?.querySelector('.tsMark')
     if(first&&item.offsetHeight>s.feed.clientHeight){
       const box=s.feed.getBoundingClientRect(),at=first.getBoundingClientRect()
       s.feed.scrollTo({top:s.feed.scrollTop+at.top-box.top-box.height*.35,behavior:reduced()?'instant':'smooth'})
     }
   }catch(e){if(current(s)&&mid===s.mid)fail(e)}
   finally{
     s.jumping=false
     if(current(s)&&s.mid!==mid)locate(s)
   }
 }
 function select(s,mid){
   s.mid=mid
   controls(s)
   locate(s)
 }
 function move(s,delta){
   const index=s.hits.findIndex(hit=>hit.m.id===s.mid)
   const next=s.hits[index+delta]
   if(next)select(s,next.m.id)
 }
 function listing(s,value,mid){
   s.listing=value
   s.main.classList.toggle('tsList',value)
   s.results.hidden=!value
   s.feed.inert=value
   if(value){
     listRows(s)
     controls(s)
     motion(s.results,[{opacity:.35},{opacity:1}],160)
   }else{
     s.results.replaceChildren()
     select(s,mid??s.mid)
     if(mid!=null)s.toggle.focus({preventScroll:true})
   }
 }
 function search(s,reset=false){
   const list=messages(room()),before=list[0]?.id
   const old=s.mid
   s.hits=[]
   if(s.term||s.date){
     const add=m=>{
       if(m.deleted||s.date&&dateKey(m.ts)!==s.date)return
       const parts=[m.text,messageTranscript(m.file),m.file?.name]
       const text=s.pattern?parts.find(t=>t&&t.search(s.pattern)>=0):summary(m)
       if(text||!s.pattern)s.hits.push({m,text:text||'Сообщение'})
     }
     for(let i=list.length-1;i>=0;i--)add(list[i])
     // A jump may already have prepended one or more of these pages to the live feed.
     for(const m of s.archive)if(m.id<before)add(m)
   }
   if(reset){
     s.limit=60
     s.results.scrollTop=0
     s.feed.querySelector('.line.blink')?.classList.remove('blink')
   }
   if(reset||!s.hits.some(hit=>hit.m.id===old))s.mid=s.hits[0]?.m.id
   highlight(s)
   listRows(s)
   controls(s)
   if(reset||s.mid!==old)locate(s)
 }
 async function older(s){
   const token=s.epoch
   const valid=()=>current(s)&&s.epoch===token&&version(room(),s.actor)===s.version
   try{
     while(valid()&&s.cursor){
       const before=s.cursor,rows=await service.history(s.rid,before)
       if(!valid())return
       const page=rows.filter(m=>m.id<before)
       s.cursor=page.length&&rows.length>=100?page[0].id:null
       for(let i=page.length-1;i>=0;i--)s.archive.push(page[i])
       if(!s.cursor)break
       if(s.archive.length%500===0)search(s)
       await new Promise(resolve=>setTimeout(resolve,35))
     }
   }catch(e){
     if(!valid())return
     if([401,403,404].includes(e.status)){close();fail(e);return}
     s.error=true
   }finally{
     if(valid()){s.loading=false;search(s)}
   }
 }
 function run(s,reset){
   const load=!s.loading&&!s.error&&s.cursor&&(s.term||s.date)
   if(load)s.loading=true
   search(s,reset)
   if(load)older(s)
 }
 function update(){
   const s=session
   if(!s)return
   if(!current(s)){close();return}
   const r=room(),key=version(r,s.actor)
   if(s.version===key&&s.first===s.feed.firstElementChild)return
   s.first=s.feed.firstElementChild
   if(s.version!==key){
     s.epoch++
     s.version=key
     s.archive=[]
     s.cursor=!service.demo&&service.history&&r.messages.length>=100?messages(r)[0]?.id:null
     s.error=s.loading=false
   }
   run(s,false)
 }
 function change(s){
   const term=s.input.value.trim(),date=s.dateInput.value
   s.clear.hidden=!s.input.value
   if(term===s.term&&date===s.date)return
   s.term=term
   s.date=date
   s.pattern=term?searchPattern(term):null
   if(!term&&!date){
     s.epoch++
     s.error=s.loading=false
     s.mid=undefined
     if(s.listing)listing(s,false)
   }
   run(s,true)
 }
 function click(s,e){
   const button=e.target.closest('[data-ts]')
   if(!button||!current(s))return
   e.stopPropagation()
   haptic()
   switch(button.dataset.ts){
     case 'close':close();break
     case 'clear':s.input.value='';change(s);s.input.focus({preventScroll:true});break
     case 'dayClear':s.dateInput.value='';change(s);s.toggle.focus({preventScroll:true});break
     case 'up':move(s,1);break
     case 'down':move(s,-1);break
     case 'list':listing(s,!s.listing);break
     case 'more':s.limit+=60;listRows(s);break
     case 'retry':s.error=false;run(s,false);break
     case 'hit':listing(s,false,+button.dataset.tsMid);break
   }
 }
 function open(){
   if(session){session.input.focus({preventScroll:true});return}
   const main=root.querySelector('main.room'),feed=main?.querySelector('.feed'),r=room()
   if(!feed||!r||r.hidden||signal.aborted)return
   const s=session={main,feed,rid:r.id,actor:me(),epoch:0,handlers:new AbortController(),term:'',date:'',limit:60,listing:false}
   const q=selector=>main.querySelector(selector)
   const attach=(name,html)=>{
     const el=document.createElement('div')
     el.className=name;el.innerHTML=html;main.append(el)
     return el
   }
   const placeholder='Поиск в этом чате'
   s.top=attach('tsTop','<div class="tsField glass">'+icon('Search',20)+'<input type="text" inputmode="search" enterkeyhint="search" maxlength="160" placeholder="'+placeholder+'" aria-label="'+placeholder+'" autocomplete="off" autocapitalize="off" spellcheck="false">'+control('clear','Очистить запрос',icon('X',13),'tsClear','hidden')+'</div>'+control('close','Закрыть поиск',icon('X',24),'glass tsCircle')+control('dayClear','Сбросить дату',calendar+'<span></span>'+icon('X',14),'tsDay glass','hidden'))
   s.top.setAttribute('role','search')
   s.results=attach('tsResults scroll','')
   s.results.hidden=true
   s.results.setAttribute('aria-label','Результаты поиска')
   s.results.setAttribute('role','region')
   const arrows=control('up','К более раннему сообщению',icon('ChevronUp',25),'glass tsCircle')+control('down','К более позднему сообщению',icon('ChevronDown',25),'glass tsCircle')
   s.bottom=attach('tsBottom','<div class="tsNav" hidden>'+arrows+'</div><div class="tsStats glass"><label class="tsCalendar cursor-interaction">'+calendar+'<input type="date" aria-label="Поиск по дате"></label><span class="tsCount" role="status" hidden></span></div>'+control('list','Списком','Списком','tsToggle glass')+control('retry','Повторить загрузку истории','Не удалось загрузить историю · Повторить','tsRetry glass','hidden'))
   Object.assign(s,{input:q('.tsField input'),clear:q('[data-ts=clear]'),dayPicker:q('.tsCalendar'),dayClear:q('.tsDay'),dateInput:q('.tsCalendar input'),count:q('.tsCount'),nav:q('.tsNav'),up:q('[data-ts=up]'),down:q('[data-ts=down]'),toggle:q('.tsToggle'),retry:q('.tsRetry')})
   const listen=(el,event,handler)=>el.addEventListener(event,handler,{signal:s.handlers.signal})
   listen(main,'click',e=>click(s,e))
   listen(s.input,'input',()=>change(s))
   listen(s.dateInput,'input',()=>change(s))
   listen(s.dateInput,'change',()=>change(s))
   listen(s.input,'keydown',e=>{
     if(e.isComposing||!['Enter','ArrowUp','ArrowDown'].includes(e.key))return
     e.preventDefault()
     if(s.listing)listing(s,false)
     else move(s,e.key==='ArrowDown'||e.shiftKey?-1:1)
   })
   const atBottom=feed.scrollHeight-feed.scrollTop-feed.clientHeight<12
   main.classList.add('tsActive')
   update()
   if(atBottom)feed.scrollTop=feed.scrollHeight
   s.input.focus({preventScroll:true})
   motion(s.top,[{transform:'translateY(-8px)',opacity:.45},{transform:'none',opacity:1}],190)
   motion(s.bottom,[{transform:'translateY(8px)',opacity:.4},{transform:'none',opacity:1}],190)
 }
 function close(){
   const s=session
   if(!s)return false
   session=null
   s.handlers.abort()
   unmark(s)
   s.feed.inert=false
   s.feed.querySelector('.line.blink')?.classList.remove('blink')
   s.main.classList.remove('tsActive','tsList')
   s.top.remove();s.results.remove();s.bottom.remove()
   return true
 }
 signal.addEventListener('abort',close,{once:true})
 return {open,close,active,update}
}
