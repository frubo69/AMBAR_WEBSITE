// Owner UI only. Rows have local numeric handles, never customer ids or conversation keys.
const createStarInbox=({timeZone='Asia/Dubai',now=Date.now}={})=>{
 const tabs={all:'Все',orders:'Заказы',general:'Общие'}
 const norm=v=>String(v??'').toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[#@]/g,'').trim()
 const matches=(items,tab,q)=>{
   const words=norm(q).split(/\s+/)
   return items.filter(r=>{
     if(tab==='orders'&&!r.order||tab==='general'&&r.order)return false
     const text=norm([r.name,r.username,r.order].join(' '))
     return words.every(s=>text.includes(s))
   }).sort((a,b)=>(b.updated??-Infinity)-(a.updated??-Infinity))
 }
 const format=opts=>new Intl.DateTimeFormat('ru-RU',{timeZone,...opts})
 const calendar=format({year:'numeric',month:'numeric',day:'numeric'}),clock=format({hour:'2-digit',minute:'2-digit',hour12:false})
 const short=format({day:'numeric',month:'short'}),full=format({day:'numeric',month:'short',year:'numeric'}),year=format({year:'numeric'})
 function stamp(ms,now=Date.now()){
   if(!Number.isFinite(ms)||!Number.isFinite(new Date(ms).getTime()))return ''
   if(calendar.format(ms)===calendar.format(now))return clock.format(ms)
   if(calendar.format(ms)===calendar.format(now-86400000))return 'Вчера'
   return (year.format(ms)===year.format(now)?short:full).format(ms).replace(/ г\.$/,'')
 }
 const tone=value=>Array.from(value||'').reduce((v,c)=>(v*37+c.codePointAt(0))%65521,0)%6
 const initials=name=>(name||'').replace(/^@/,'').trim().split(/\s+/).slice(0,2).map(s=>Array.from(s)[0]).join('').toLocaleUpperCase('ru')||'?'
 let query='',tab='all',offset=0,anchor=null,entries=[],chosen=null,el=null,state='ready'
 const part=s=>el?.querySelector(s)
 const list=()=>part('.as-star-rows')
 const field=()=>part('.as-star-search input')
 const focus=id=>part('[data-act="starRow:'+id+'"]')?.focus({preventScroll:true})
 function remember(){
   const node=list()
   if(!node?.isConnected||!node.clientHeight||state!=='ready')return
   offset=node.scrollTop
   const top=node.getBoundingClientRect().top
   const first=Array.from(node.children).find(b=>b.dataset.act?.startsWith('starRow:')&&b.getBoundingClientRect().bottom>top+1)
   anchor=first?{action:first.dataset.act,dy:first.getBoundingClientRect().top-top}:null
 }
 function restore(){
   const node=list()
   if(!node||state!=='ready')return
   const first=anchor&&node.querySelector('[data-act="'+anchor.action+'"]')
   node.scrollTop=first?node.scrollTop+first.getBoundingClientRect().top-node.getBoundingClientRect().top-anchor.dy:offset
 }
 // One clock for the mounted list. Change only the text for each elapsed minute.
 let waitTimer=null,clocks=[]
 function waitLabel(since,at=now()){
   if(!Number.isFinite(since)||since<=0||!Number.isFinite(at)||at<since)return null
   const minutes=Math.floor((at-since)/60000),hours=Math.floor(minutes/60),days=Math.floor(hours/24)
   const rest=(n,unit)=>n?' '+n+' '+unit:''
   const duration=days?days+' д'+rest(hours%24,'ч'):hours?hours+' ч'+rest(minutes%60,'мин'):
     minutes?minutes+' мин':'< 1 мин'
   return {label:'Ждёт '+duration,tone:minutes>=15?'late':minutes>=5?'warm':'normal'}
 }
 function stopWait(){
   if(waitTimer!==null)clearTimeout(waitTimer)
   waitTimer=null
 }
 function tick(){
   stopWait()
   if(!el?.isConnected||document.hidden||state!=='ready')return
   const at=now()
   let delay=Infinity
   for(const {badge,label,since} of clocks){
     const value=waitLabel(since,at)
     if(!value){badge.hidden=true;continue}
     if(badge.hidden)badge.hidden=false
     if(label.textContent!==value.label)label.textContent=value.label
     if(badge.dataset.tone!==value.tone)badge.dataset.tone=value.tone
     const quantum=at-since>=86400000?3600000:60000
     delay=Math.min(delay,quantum-(at-since)%quantum)
   }
   if(Number.isFinite(delay))waitTimer=setTimeout(tick,delay+20)
 }
 function bindWaits(rows){
   clocks=[]
   if(state==='ready'){
     const start=new Map(rows.map(r=>[r.id,r.wait]))
     for(const badge of list().querySelectorAll?.('[data-star-wait]')||[]){
       clocks.push({badge,label:badge.lastElementChild,since:start.get(Number(badge.dataset.starWait))})
     }
   }
   tick()
 }
 function agentLabel(agent){
   if(agent!==null&&(typeof agent!=='string'||!agent.trim()))return ''
   const name=agent===null?'Не назначен':agent.trim()
   const hint=agent===null?'Оператор не назначен':'Оператор · '+name
   return `<span class="as-star-agent"${agent===null?' data-free':''} title="${esc(hint)}">${icon('headset',13)}<span class="as-star-sr">Оператор </span><span>${esc(name)}</span></span>`
 }
 function row(r){
   if(!Number.isSafeInteger(r.id)||r.id<=0)return ''
   const name=r.name||'Клиент',date=stamp(r.updated,now())
   const avatar=`<span class="as-star-avatar" data-tone="${tone(name)}" aria-hidden="true">${esc(initials(name))}</span>`
   const title=`<span class="as-line"><span class="as-star-who"><b>${esc(name)}</b>${agentLabel(r.agent)}</span><span class="as-star-time">${esc(date)}</span></span>`
   const subject=`<span class="as-star-subject${r.order?' as-has-order':''}">${icon(r.order?'box':'chat',14)}<span>${r.order?'#'+esc(r.order):'Общий вопрос'}</span></span>`
   const wait=Number.isFinite(r.wait)&&r.wait>0?`<span class="as-star-wait" data-star-wait="${r.id}" hidden>${icon('clock',13)}<span></span></span>`:''
   const context='<span class="as-line as-star-meta">'+subject+wait+'</span>'
   const preview=(r.author==='op'?'<span class="as-star-from">Поддержка · </span>':'')+esc(r.preview||'Сообщение')
   return button('starRow:'+r.id,avatar+'<span class="as-grow">' +title+context+'<span class="as-star-preview">'+preview+'</span></span>','as-star-row',r.id===chosen?'aria-current="true"':'')
 }
 function shell(){
   const filters=Object.entries(tabs).map(([key,title])=>button('starFilter:'+key,title,'','aria-pressed="'+(key===tab)+'"')).join('')
   return `<section class="as-pane as-star-inbox" aria-label="Чаты с клиентами">
     <div class="as-star-top">
       <div class="as-line"><h2>Чаты <span class="as-star-count" aria-live="polite"></span></h2><span class="as-star-lock">${icon('lock',14)}Только просмотр</span></div>
       <div class="as-star-search">${icon('search',19)}<input type="text" inputmode="search" enterkeyhint="search" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="Имя, @ник или номер заказа" aria-label="Поиск по имени, нику или заказу" value="${esc(query)}">${ib('starClear','x','Очистить поиск','',17,query?'':'hidden')}</div>
       <div class="as-star-filters" role="group" aria-label="Тип чата" style="--position:${Object.keys(tabs).indexOf(tab)}"><span aria-hidden="true"></span>${filters}</div>
     </div>
     <div class="as-scroll as-star-rows"></div>
   </section>`
 }
 function body(rows){
   if(state==='loading')return '<div class="as-star-empty" role="status">Загружаем чаты…</div>'
   if(state==='error')return blank('wifi','Не удалось загрузить чаты','',button('starRetry','Повторить','as-soft'))
   if(rows.length)return rows.map(row).join('')
   return entries.length?blank('search',query.trim()?'Чаты не найдены':'В разделе пока пусто','',button('starReset','Показать все чаты','as-soft')):
     blank('chat','Пока нет чатов','Здесь появятся обращения клиентов.')
 }
 function draw(animate=false){
   if(!el)return
   const node=list(),rows=matches(entries,tab,query)
   part('.as-star-count').textContent=state==='ready'?rows.length:''
   part('[data-act="starClear"]').hidden=!query
   const bar=part('.as-star-filters')
   bar.style.setProperty('--position',Object.keys(tabs).indexOf(tab))
   for(const b of bar.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.act==='starFilter:'+tab))
   const prior=node.querySelector('button:focus')?.dataset.act
   const content=body(rows)
   if(content!==node._markup){
     node.innerHTML=content
     node._markup=content
     if(prior)node.querySelector('[data-act="'+prior+'"]')?.focus({preventScroll:true})
   }
   restore()
   bindWaits(rows)
   if(animate&&!lowMotion())Array.from(node.children).slice(0,8).forEach((b,i)=>b.animate?.(
     [{opacity:0,transform:'translateY(5px)'},{opacity:1,transform:'none'}],
     {duration:175,delay:i*13,fill:'backwards',easing:'cubic-bezier(.2,.75,.2,1)'}))
 }
 function mount(container,items,active=null,phase='ready'){
   remember()
   entries=items;chosen=active;state=phase
   if(!el||el.parentNode!==container){
     container.innerHTML=shell()
     el=container.firstElementChild
     document.addEventListener?.('visibilitychange',tick)
   }
   draw()
 }
 function unmount(){
   stopWait();clocks=[]
   document.removeEventListener?.('visibilitychange',tick)
   remember();el?.remove();el=null
 }
 function reset(){unmount();query='';tab='all';offset=0;anchor=null;entries=[];chosen=null;state='ready'}
 function search(value){
   query=value;offset=0;anchor=null
   if(field()&&field().value!==query)field().value=query
   draw()
 }
 function select(value){
   if(!Object.prototype.hasOwnProperty.call(tabs,value)||value===tab)return
   tab=value;offset=0;anchor=null
   haptic('select')
   draw(true)
 }
 function clear(all=false){
   if(all)tab='all'
   search('')
   if(!all)field()?.focus({preventScroll:true})
   else part('[data-act="starFilter:all"]')?.focus({preventScroll:true})
 }
 function show(items,active,phase='ready'){if(el)mount(el.parentNode,items,active,phase)}
 function back(){
   if(query){clear();field()?.blur();return true}
   if(tab!=='all'){select('all');return true}
   return false
 }
 function slide(node,isList,split){
   if(!node?.animate||lowMotion()||document.hidden)return
   const x=split?9:isList?-19:26
   node.animate([{transform:'translate3d('+x+'px,0,0)',opacity:.35},{transform:'none',opacity:1}],
     {duration:split?175:245,easing:'cubic-bezier(.2,.8,.2,1)'})
 }
 return {mount,unmount,show,reset,search,select,clear,back,focus,slide,matches,stamp,tone,initials,waitLabel,username:id=>entries.find(row=>row.id===id)?.username||''}
}
