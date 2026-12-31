// Results belong to the authenticated inbox, independently of the selected folder.
// Each hit names both the room and the exact message. A room row still opens its latest messages.
function wireInboxSearch({service,signal,getData,get,esc,icon,btn,face,title,day,now,empty}){
 const panel=document.createElement('section')
 panel.className='gsResults'
 panel.setAttribute('aria-label','Найденные сообщения')
 let session,timer
 const current=s=>session===s&&!signal.aborted&&getData().me===s.actor
 const part=(m,pattern)=>[m.text,messageTranscript(m.file),m.file?.name].find(t=>t&&t.search(pattern)>=0)
 function row(s,m){
   const r=s.rooms.get(m.room),text=part(m,s.pattern)
   if(!r||!text||m.deleted||m.id<=(r.since?.[s.actor]||0))return ''
   const at=text.search(s.pattern),start=Math.max(0,at-13),end=at+Math.max(s.term.length,110)
   const snippet=(start?'…':'')+text.slice(start,end)+(end<text.length?'…':'')
   const author=m.author===s.actor?'Вы':r.type==='group'?get(m.author).name:''
   const from=author?'<span class="gsAuthor">'+esc(author)+'</span>':''
   const file=text!==m.text&&m.file?icon(m.file.voice?'Mic':'FileText',15):''
   const name=title(r),when=day(m.ts),stamp=when==='Сегодня'?now(m.ts):when
   const archived=r.archived&&!s.archived?icon('BoxIn',15):''
   const label=[name,r.archived?'В архиве':'',author,snippet,stamp].filter(Boolean).join(' · ')
   const body=face(r,48)+'<span class="col"><span class="row"><strong class="ell">'+esc(name)+'</strong>'+archived+'<time>'+esc(stamp)+'</time></span>'+
     '<span class="gsText">'+from+file+markSearchText(snippet,s.pattern,esc)+'</span></span>'
   return btn('found',label,body,'gsHit','data-room="'+esc(m.room)+'" data-hit="'+esc(m.id)+'"')
 }
 function render(s){
   const hits=s.hits.map(m=>row(s,m)).join('')
   const more=s.error?'Повторить поиск':s.next?'Показать ещё':''
   const scope=s.archived?'В архиве':'Во всех чатах'
   let html=hits?'<h2 class="gsTitle">Сообщения<span>'+scope+'</span></h2>'+hits:''
   if(s.loading)html+='<div class="gsStatus" role="status">Поиск сообщений…</div>'
   else if(s.error)html+='<div class="gsStatus" role="alert">Не удалось загрузить сообщения</div>'
   else if(!hits&&!s.named&&!more)html=empty('Ничего не найдено','Search')
   if(more&&!s.loading)html+=btn('moreHits',more,more,'gsMore')
   if(html!==s.html){panel.innerHTML=html;s.html=html}
 }
 // Compatibility with a host that only supplies the original, paged history adapter.
 async function local(s){
   const hits=[]
   for(const r of s.rooms.values()){
     let page=r.messages
     while(page.length){
       for(const m of page)if(!m.deleted&&part(m,s.pattern))hits.push({...m,room:r.id})
       if(service.demo||!service.history||page.length<100)break
       const before=page[0].id
       page=await service.history(r.id,before)
       if(!current(s)||page[0]?.id>=before)return []
     }
   }
   return hits.sort((a,b)=>b.ts-a.ts||b.id-a.id)
 }
 async function load(s){
   if(!current(s)||s.loading)return
   s.error=false;s.loading=true;render(s)
   try{
     if(!service.searchMessages){
       s.local ||= await local(s)
       if(!current(s))return
       s.hits=s.local.slice(0,s.hits.length+40)
       s.next=s.hits.length<s.local.length
     }else{
       const page=await service.searchMessages(s.term,s.next,s.archived)
       if(!current(s))return
       for(const m of page.hits){
         if(!s.rooms.has(m.room)||!Number.isSafeInteger(m.id)||s.seen.has(m.id))continue
         s.seen.add(m.id)
         s.hits.push(m)
       }
       s.next=page.next>0&&(!s.next||page.next<s.next)?page.next:null
     }
   }catch(e){
     if(!current(s))return
     s.error=true
     if(e.status===401||e.status===403){s.hits=[];s.seen.clear();s.next=null}
   }finally{
     if(current(s)){s.loading=false;render(s)}
   }
 }
 function reset(){
   clearTimeout(timer);session=null;panel.replaceChildren()
 }
 function update(term,archived,named){
   if(!term){if(session)reset();return}
   const data=getData()
   if(session?.data===data&&session.archived===archived&&session.term===term){
     if(named!==session.named){session.named=named;render(session)}
     return panel
   }
   const rooms=new Map(data.rooms.filter(r=>!r.hidden&&(!archived||r.archived)).map(r=>[r.id,r]))
   // Read receipts, typing and online status must not reset pagination or restart the search.
   const version=JSON.stringify([...rooms.values()].map(r=>[r.id,r.since?.[data.me],r.historyRev,
     r.messages.map(m=>[m.id,m.deleted,m.text,m.file?.name,messageTranscript(m.file)])]))
   if(session&&session.term===term&&session.archived===archived&&session.version===version&&current(session)){
     Object.assign(session,{data,rooms,named})
     render(session)
     return panel
   }
   reset()
   const s=session={term,pattern:searchPattern(term),actor:data.me,archived,named,rooms,data,version,hits:[],seen:new Set(),next:null}
   if(service.demo)load(s)
   else{
     s.loading=true;render(s)
     timer=setTimeout(()=>{s.loading=false;load(s)},180)
   }
   return panel
 }
 signal.addEventListener('abort',reset,{once:true})
 return {update,more(){if(session)load(session)},selected(node){
   const s=session
   if(!s||!current(s)||!panel.contains(node))return
   const hit=s.hits.find(m=>m.room===node.dataset.room&&m.id===+node.dataset.hit)
   if(hit)return {hit,pattern:s.pattern,valid:()=>current(s)}
 }}
}
