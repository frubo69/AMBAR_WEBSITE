const queueKeys=['all','waiting','mine','done']
const queueLabels={all:'Все',waiting:'Ждут',mine:'Мои',done:'Решено'}
const queueTitles={all:'Все обращения',waiting:'Ждут ответа',mine:'Мои обращения',done:'Решено'}
const queueSummary=n=>broken==='queue'?'':offline?'Нет сети · сохранённые данные':'Всего '+n.all+' · У меня '+n.mine
const queueLabel=(key,n)=>queueTitles[key]+(broken==='queue'?'':' · '+n[key])
function queueBadge(n){
 return broken==='queue'||!n.waiting?'':count(n.waiting>99?'99+':n.waiting)
}
function queue(){
 const q=queueFor(threads,filter,me)
 const filters=queueKeys.map(key=>{
   const badge=key==='waiting'?queueBadge(q.count):''
   const attrs='aria-pressed="'+(filter===key)+'" aria-label="'+queueLabel(key,q.count)+'" tabindex="'+(filter===key?0:-1)+'"'
   return button('filter:'+key,'<span class="as-filter-name">'+queueLabels[key]+badge+'</span>','',attrs)
 }).join('')
 const header=topbar('Поддержка',queueSummary(q.count),'',ib('search','edit','Написать клиенту','as-soft'))
 const lens='<span aria-hidden="true" class="as-lens" style="--q-slot:'+queueKeys.indexOf(filter)+'"><span class="as-glass"></span></span>'
 const bar='<div class="as-filters" role="group" aria-label="Фильтр обращений">'+lens+filters+'</div>'
 return '<section class="as-pane as-queue">'+header+bar+'<div class="as-scroll as-tickets">'+queueItems(!$('.as-queue'),q)+'</div></section>'
}

function queueItems(animate=false,q=queueFor(threads,filter,me)){
 if(broken==='queue')return failure()
 const {rows,count:totals}=q
 let index=0
 if(!rows.length){
   if(!totals.all)return blank('chat','Обращений пока нет','Здесь появятся сообщения клиентов.',button('search','Написать клиенту','as-soft'))
   const titles={waiting:'Никто не ждёт ответа',mine:'У вас нет открытых обращений',done:'Пока нет решённых обращений'}
   return blank('chat',titles[filter]||'Здесь пока пусто','',button('filter:all','Все обращения','as-soft'))
 }
 function row(t){
   const selected=page==='chat'&&t.id===tid
   const pending=t.wait!=null,urgent=pending||t.deliveryIssue||t.call
   const minutes=pending?elapsed(t.wait):0
   const duration=minutes===0?'меньше минуты':minutes<60?minutes+' мин':minutes<1440?Math.floor(minutes/60)+' ч '+minutes%60+' мин':Math.floor(minutes/1440)+' д '+Math.floor(minutes%1440/60)+' ч'
   const stamp=pending?'Ждёт '+duration:t.updated?(day(t.updated)===day(Date.now())?time(t.updated):dayName(t.updated)):''
   const tone=pending?(minutes>=15?'as-red':'as-gold'):'as-flat'
   const name=esc(t.name||'Клиент')
   const avatar='<span class="as-avatar" aria-hidden="true">'+esc(Array.from(t.name||'К')[0].toUpperCase())+'</span>'
   const title='<span class="as-line"><b style="white-space:nowrap;overflow:hidden;text-overflow:ellipsis">'+name+'</b><span class="as-time '+tone+'" style="flex:none">'+esc(stamp)+'</span></span>'
   const last=visible(t).at(-1)
   const text=last?((last.from==='op'?(last.author===me?'Вы':last.author||'Поддержка')+' · ':'')+bodyText(last)):''
   const preview=last?.client_hidden_at!=null?'Удалено у клиента · '+text:last?.delivery==='error'?'Не отправлено · '+text:text
   const owner=t.phase==='done'?'Решено':t.agent===me?'У меня':t.agent
   const meta=[subject(t),owner,t.channel!=='Приложение'?t.channel:'',t.access].filter(Boolean)
   if(t.call)meta.unshift('Перезвонить')
   if(t.deliveryIssue)meta.unshift('Сбой доставки в Telegram')
   const tags='<span class="as-tags" style="overflow-wrap:anywhere">'+meta.map((v,i)=>i===0&&(t.deliveryIssue||t.call)?'<span class="'+(t.deliveryIssue?'as-red':'as-gold')+'">'+esc(v)+'</span>':esc(v)).join(' · ')+'</span>'
   const detail='<span class="as-grow">'+title+(preview?'<small>'+esc(preview)+'</small>':'')+tags+'</span>'
   const rise=animate&&index<8
   const delay=rise?' style="--q-delay:'+(index++*19)+'ms"':''
   return button('enter:'+esc(t.id),avatar+detail,'as-ticket'+(urgent?' as-wait':'')+(selected?' as-marked':'')+(rise?' as-q-in':''),(selected?'aria-current="true"':'')+delay)
 }
 if(filter!=='all'){
   return separator(queueTitles[filter],filter==='waiting'?'':cap(rows.length))+rows.map(row).join('')
 }
 // queueFor puts requests requiring action first, including failed deliveries and calls.
 const split=totals.waiting
 return (split?separator('Ждут ответа')+rows.slice(0,split).map(row).join(''):'')+
   (split<rows.length?separator(split?'Другие обращения':'Все обращения')+rows.slice(split).map(row).join(''):'')
}

// Keep the same track, thumb and focus while queue counts and rows change.
function refreshQueue(changed=false){
 const pane=$('.as-queue')
 if(!pane)return
 const q=queueFor(threads,filter,me),list=pane.querySelector('.as-tickets')
 const sub=pane.querySelector('.as-header small')
 if(sub)sub.textContent=queueSummary(q.count)
 const buttons=Array.from(pane.querySelectorAll('.as-filters button'))
 buttons.forEach((b,i)=>{
   const key=queueKeys[i],selected=key===filter
   b.setAttribute('aria-pressed',String(selected))
   b.setAttribute('aria-label',queueLabel(key,q.count))
   b.tabIndex=selected?0:-1
   if(key==='waiting'){
     const badge=queueBadge(q.count),n=b.querySelector('.as-count')
     if(!badge)n?.remove()
     else if(n)n.textContent=q.count.waiting>99?'99+':q.count.waiting
     else b.querySelector('.as-filter-name').insertAdjacentHTML('beforeend',badge)
   }
 })
 const focused=document.activeElement,active=buttons[queueKeys.indexOf(filter)]
 const restore=list.contains(focused)?focused.dataset.act:null
 const offset=changed?0:list.scrollTop
 list.innerHTML=queueItems(changed,q)
 list.scrollTop=offset
 if(restore||changed&&buttons.includes(focused)){
   const same=restore&&!changed&&Array.from(list.querySelectorAll('[data-act]')).find(b=>b.dataset.act===restore)
   ;(same||active)?.focus({preventScroll:true})
 }
}

// The position is in units of a segment. No measurements during a draw.
// Exact underdamped spring, with velocity carried across taps and reversals.
function queueSpring(x,v,target,w,dt){
 const z=.84, wd=w*Math.sqrt(1-z*z),a=x-target,b=(v+z*w*a)/wd
 const decay=Math.exp(-z*w*dt),s=Math.sin(wd*dt),c=Math.cos(wd*dt)
 const delta=decay*(a*c+b*s)
 return [target+delta,decay*wd*(b*c-a*s)-z*w*delta]
}
function queueMotion(bar){
 if(bar._motion)return bar._motion
 const node=bar.querySelector('.as-lens'),labels=Array.from(bar.querySelectorAll('.as-filter-name'))
 let x=queueKeys.indexOf(filter),dest=x,v=0,lift=0,pressed=false,tracking=false
 let halo=(x-1.5)/2,light=halo,frame=0,last=0
 function move(now){
   frame=0
   if(!bar.isConnected)return
   const quiet=lowMotion(),dt=Math.min(.05,Math.max(0,(now-last)/1000))
   last=now
   if(quiet){x=dest;v=lift=halo=0}
   else{
     ;[x,v]=queueSpring(x,v,dest,tracking?64:21,dt)
     const amount=Math.min(1,Math.abs(v)/8)
     const lightTarget=pressed?light:Math.max(-1,Math.min(1,(x-1.5)/2+v*.079))
     lift+=((pressed?1:amount*.67)-lift)*(1-Math.exp(-dt*(pressed?27:21)))
     halo+=(lightTarget-halo)*(1-Math.exp(-dt*25))
   }
   const resting=quiet||(Math.abs(dest-x)<.0007&&Math.abs(v)<.012&&
     Math.abs(Number(pressed)-lift)<.004&&Math.abs((pressed?light:(x-1.5)/2)-halo)<.007)
   if(resting){x=dest;v=0;lift=Number(!quiet&&pressed);halo=pressed?light:(dest-1.5)/2}
   const speed=Math.min(1,Math.abs(v)/10)
   const css=node.style
   css.setProperty('--q-slot',x.toFixed(5))
   css.setProperty('--q-lift',lift.toFixed(3))
   css.setProperty('--q-tide',speed.toFixed(3))
   css.setProperty('--q-halo',halo.toFixed(3))
   labels.forEach((el,i)=>{
     // Follow the actual lens. A label is never squeezed or stretched horizontally.
     const gain=Math.max(0,1-Math.abs(i-x))
     const n=gain*gain*(3-2*gain)
     el.style.color=resting&&!pressed?'':'rgb('+Math.round(199+51*n)+','+Math.round(199+51*n)+','+Math.round(209+44*n)+')'
     el.style.transform=n&&lift?'scale('+(1+.055*n*lift).toFixed(4)+')':''
   })
   if(!resting)frame=requestAnimationFrame(move)
 }
 function to(index,down=false,dragging=false,shine=0){
   dest=index;pressed=down;tracking=dragging;light=shine
   if(lowMotion()){
     if(frame)cancelAnimationFrame(frame)
     move(performance.now());return
   }
   if(!frame){last=performance.now();frame=requestAnimationFrame(move)}
 }
 return bar._motion={to,position:()=>x}
}
function switchQueueFilter(key){
 const i=queueKeys.indexOf(key),bar=$('.as-filters')
 if(i<0||!bar)return
 const motion=queueMotion(bar)
 bar.classList.remove('as-q-slide')
 motion.to(i)
 if(key===filter)return
 filter=key
 refreshQueue(true)
 haptic('select')
}

{
 let drag=null,swallow=null
 const clampSlot=x=>Math.min(queueKeys.length-1,Math.max(0,x))
 const glint=x=>Math.min(1,Math.max(-1,x))
 root.addEventListener('pointerdown',e=>{
   if(!e.isPrimary||e.button!==0||drag)return
   swallow=null
   const button=e.target.closest('.as-filters button')
   if(!button)return
   const bar=button.parentElement,slot=queueKeys.indexOf(button.dataset.act.split(':')[1])
   const box=button.getBoundingClientRect(),width=box.width
   if(!width||slot<0)return
   const motion=queueMotion(bar)
   const offset=(e.clientX-box.left)/width-.5
   drag={id:e.pointerId,bar,button,motion,width,x:e.clientX,y:e.clientY,slot,offset,pos:slot,sliding:false}
   motion.to(slot,true,false,glint(2*offset))
   button.setPointerCapture?.(e.pointerId)
 })
 root.addEventListener('pointermove',e=>{
   const g=drag
   if(!g||e.pointerId!==g.id)return
   const dx=e.clientX-g.x,dy=e.clientY-g.y
   if(!g.sliding){
     if(Math.max(Math.abs(dx),Math.abs(dy))<6)return
     if(Math.abs(dy)>Math.abs(dx)){end(e);return}
     g.sliding=true
     g.bar.classList.add('as-q-slide')
   }
   g.pos=clampSlot(g.slot+dx/g.width)
   const shine=glint((g.slot+g.offset+dx/g.width-g.motion.position())*2)
   g.motion.to(g.pos,true,true,shine)
 })
 function end(e){
   const g=drag
   if(!g||e.pointerId!==g.id)return
   drag=null
   if(!g.bar.isConnected)return
   const accepted=e.type==='pointerup'
   if(!accepted||g.sliding)swallow=g.bar
   // Taps commit through the regular click, including VoiceOver and keyboard.
   if(accepted&&!g.sliding){g.motion.to(g.slot);return}
   switchQueueFilter(accepted?queueKeys[Math.round(g.pos)]:filter)
   if(accepted)persist()
 }
 for(const event of ['pointerup','pointercancel','lostpointercapture'])root.addEventListener(event,end)
 window.addEventListener('blur',()=>{if(drag)end({pointerId:drag.id,type:'blur'})})
 root.addEventListener('click',e=>{
   if(!swallow||!e.detail||!swallow.contains(e.target))return
   swallow=null
   e.preventDefault()
   e.stopImmediatePropagation()
 },true)
 root.addEventListener('keydown',e=>{
   if(e.altKey||e.ctrlKey||e.metaKey||!e.target.closest('.as-filters button'))return
   const i=queueKeys.indexOf(filter),n=queueKeys.length
   const next={ArrowRight:(i+1)%n,ArrowLeft:(i+n-1)%n,Home:0,End:n-1}[e.key]
   if(next===undefined)return
   e.preventDefault()
   switchQueueFilter(queueKeys[next])
   persist()
 })
}
