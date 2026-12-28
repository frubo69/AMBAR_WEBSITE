// Staff only. UI and transition state are transient, scoped to the open conversation.
book.people=(()=>{
 const allowed=()=>role==='op'||role==='star'
 let scope=null,tracks=[],leaving=false,tab='orders',feedback
 const valid=()=>allowed()&&page==='chat'&&scope?.thread===current()&&scope?.role===role&&scope.modal===modal&&(!scope.guard||scope.guard())
 const plane=`<svg viewBox="0 0 24 24" width="21" height="21" fill="currentColor" aria-hidden="true"><path d="M20.9 4.3c.4-2-1.4-1.6-2.4-1.2L3 9.2c-2.4.9-2.5 1.7-.6 2.3l4 1.2c.7.2 1.3.2 1.9-.2l9.1-5.8c.6-.4.9-.1.5.4l-7.2 6.5c-.8.8-.4 1.3.2 1.8l5.7 4c1.4.9 1.9.4 2.2-1.1z"/></svg>`
 const arrow=`<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M5 19 19 5M6 5h13v13"/></svg>`
 const cash=n=>n==null?'—':n.toLocaleString('ru-RU',{maximumFractionDigits:2})+' <small>AED</small>'
 function date(value,short=false){
   const d=value?new Date(value):null
   if(!d||!Number.isFinite(d.getTime()))return ''
   return d.toLocaleDateString('ru-RU',{day:'numeric',month:short?'short':'long',year:short?undefined:'numeric',timeZone:'Asia/Dubai'}).replace(/ г\.$/,'')
 }
 function avatar(name,big=false){
   if(star()&&book.starInbox)return `<span class="as-id-avatar${big?' as-id-large':''}" data-tone="${book.starInbox.tone(name)}" aria-hidden="true">${esc(book.starInbox.initials(name))}</span>`
   return `<span class="as-id-avatar${big?' as-id-large':''}" aria-hidden="true">${esc(Array.from(name||'?')[0].toUpperCase())}</span>`
 }
 function header(t){
   if(!allowed())return ''
   const name=esc(t.name)
   const nick=star()&&(t.client?.username||book.starInbox?.username(t.id))
   const subtitle=star()?(nick?'@'+nick.replace(/^@/,''):'Только просмотр'):chatSubtitle(t)
   const identity=button('person',avatar(t.name)+`<span class="as-grow"><strong><span>${name}</span>${icon('right',14)}</strong><small>${esc(subtitle)}</small></span>`,'as-id-trigger','aria-label="Профиль клиента · '+name+'" aria-haspopup="dialog"')
   return `<header class="as-line as-header">${back()}${identity}${star()?'<span class="as-star-tag">STAR</span>':''}${ib('manage','menu','Действия','as-soft',20,'aria-haspopup="dialog"')}</header>`
 }
 function contact(p,compact=false){
   const tg=ambarContacts.route(p),num=ambarContacts.label(p.phone)
   const title=compact?'Скопировать номер':num
   const line=compact?num:'Телефон'
   const phone=num?button('pCopy',`<span class="as-id-glyph">${icon('phone',18)}</span><span class="as-grow">${compact?'<b>'+title+'</b>':''}<small data-copy-label>${line}</small>${compact?'':'<b>'+title+'</b>'}</span><span class="as-copied">${icon('msgCopy',19)}${icon('yes',21)}</span>`,'as-id-row as-id-phone','aria-label="Скопировать номер '+num+'"'):''
   const unavailable=compact?'':`<div class="as-id-row as-id-muted"><span class="as-id-glyph">${icon('phone',18)}</span><span class="as-grow"><small>Телефон</small>Нет подтверждённого номера</span></div>`
   const telegram=tg?button('pTelegram',`<span class="as-id-glyph as-id-plane">${plane}</span><span class="as-grow"><b>Открыть Telegram</b><small>${tg.handle?'@'+esc(tg.handle):'По номеру телефона'}</small></span>${arrow}`,'as-id-row','aria-label="Открыть Telegram"'):`<div class="as-id-row as-id-muted"><span class="as-id-glyph">${plane}</span><span class="as-grow">Telegram недоступен<small>Нет ника или номера</small></span></div>`
   return compact?telegram+phone:(phone||unavailable)+telegram
 }
 function frame(t,mode){
   if(!allowed()||page!=='chat'||t!==current())return
   const source=book.staffProfile
   const view=source?(source.view()||source.begin()):typeof demoContacts!=='undefined'?demoContacts.model(t):null
   if(!view?.profile)return
   const {profile,preview,related,phase}=view
   scope={thread:t,role,modal:mode,p:profile,preview,related,source,phase,guard:source?.actionGuard()}
   return profile
 }
 function menu(t,body){
   const p=frame(t,'manage')
   if(!p)return ''
   const profile=button('person',avatar(p.name)+`<span class="as-grow"><b>Профиль клиента</b><small>${esc(p.name)}</small></span>`+icon('right',17),'as-id-row')
   return `<div class="as-shade as-id-shade as-menu-shade">
    <section class="as-people-menu as-scroll" role="dialog" aria-modal="true" aria-label="Действия с клиентом">
      ${profile}${contact(p,true)}${body?'<div class="as-people-more">'+body+'</div>':''}
      <div role="status" class="as-contact-status"></div>
    </section></div>`
 }
 function statusLabel(p){
   return p.banned?'Доступ ограничен':p.verified?'Проверен':p.verify_declined?'Проверка отклонена':p.verify_wait?'На проверке':''
 }
 function summary(p){
   const items=[]
   if(p.delivered!=null)items.push(['Доставлено',String(p.delivered)])
   if(p.spent!=null)items.push(['Потрачено',cash(p.spent)])
   if(scope.related.length)items.push([scope.source?'В истории':'Диалоги',String(scope.related.length)])
   return items.length?'<div class="as-id-metrics">'+items.map(([label,value])=>`<div><strong>${value}</strong><small>${label}</small></div>`).join('')+'</div>':''
 }
 function listOrders(p){
   if(['brief','loading','offline'].includes(scope.phase)){
     const fail=scope.phase==='offline'
     return '<p class="as-id-empty" role="status">'+(fail?'Не удалось загрузить заказы':'Загружаем заказы…')+'</p>'
   }
   const titles={delivered:'Доставлен',cancelled:'Отменён',preparing:'Собираем',pending:'На рассмотрении',approved:'Принят',declined:'Отклонён',accepted:'Принят'}
   if(!p.last.length)return '<p class="as-id-empty">'+(p.hasOrderHistory===true?'Заказов пока нет':'История заказов недоступна')+'</p>'
   return p.last.map((o,i)=>{
     const state=titles[o.status]&&Object.hasOwn(titles,o.status)?titles[o.status]:'Статус неизвестен'
     const related=scope.related.find(v=>v.order===o.id)
     const active=related?.current??(scope.thread.order===o.id)
     const tone=o.status==='delivered'?'done':['declined','cancelled'].includes(o.status)?'cancel':'active'
     const info=[date(o.at,true),related?.area].filter(Boolean).map(esc).join(' · ')
     const head=`<span class="as-id-marker as-id-${tone}">${icon(o.status==='delivered'?'yes':o.status==='cancelled'?'x':'box',18)}</span><span class="as-grow"><b>${active?'Текущий заказ':info||state}</b><small>${active?esc([state,related?.area].filter(Boolean).join(' · ')):info?state:'#'+esc(o.id)}</small></span><span class="as-id-total">${cash(o.total)}</span>${icon('down',16)}`
     return `<div class="as-id-order">
       ${button('pOrder:'+i,head,'as-id-row','aria-expanded="false" aria-controls="as-order-details-'+i+'"')}
       <div class="as-id-detail" id="as-order-details-${i}" inert><div>
        ${button('pOrderCopy:'+i,`<span class="as-grow"><small data-copy-label>Номер заказа${date(o.at)?' · '+esc(date(o.at)):''}</small><b>#${esc(o.id)}</b></span><span class="as-copied">${icon('msgCopy',17)}${icon('yes',20)}</span>`,'as-id-row as-order-number','aria-label="Скопировать номер заказа '+esc(o.id)+'"')}
        ${related?button('pChat:'+related.id,icon('chat',17)+(active?'Вернуться в чат':'Открыть переписку'),'as-id-chatlink'):''}
       </div></div>
     </div>`
   }).join('')
 }
 function listThreads(){
   const selected=v=>v.current??(v.id===tid)
   const lines=scope.related.slice().sort((a,b)=>Number(selected(b))-Number(selected(a))||(new Date(b.updated||0)-new Date(a.updated||0)))
   return lines.map(v=>{
     const text=scope.source?v.preview:bodyText(visible(v).at(-1))
     const title=v.order?'#'+v.order:'Общий вопрос'
     const when=v.updated&&(!scope.source||selected(v))?date(v.updated,true)+' · '+new Date(v.updated).toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit',timeZone:'Asia/Dubai'}):''
     const label=selected(v)?'Сейчас открыт':scope.source?date(v.updated,true):v.phase==='done'?'Решено':status(v)
     return button('pChat:'+v.id,`<span class="as-id-marker">${icon(v.order?'box':'chat',18)}</span><span class="as-grow"><b>${esc(title)}</b><small>${esc(text||label)}</small>${when?'<small class="as-id-when">'+esc(when)+'</small>':''}</span><span class="as-id-state">${esc(label)}</span>${icon('right',15)}`,'as-id-row as-id-thread')
   }).join('')||'<p class="as-id-empty">Нет других диалогов</p>'
 }
 function html(t){
   const p=frame(t,'person')
   if(!p)return ''
   tab='orders'
   const since=date(p.since),label=statusLabel(p),verified=p.verified&&!p.banned
   const badge=verified?`<span class="as-id-check" role="img" aria-label="Клиент проверен">${icon('yes',14)}</span>`:''
   const lines=[!verified&&label,since&&'С нами с '+since].filter(Boolean)
   const historyRows=scope.source?3:Math.min(3,Math.max(2,p.last.length,scope.related.length))
   const head=`<div class="as-id-lead">
     ${avatar(p.name,true)}
     <div class="as-grow"><h2 id="as-id-name"><span>${esc(p.name)}</span>${badge}</h2>
     <small>${esc(lines.join(' · ')||'Профиль клиента')}</small></div>
   </div>`
   const tabs=['Заказы','Переписки'].map((text,i)=>button('pTab:'+i,text,'','aria-pressed="'+(i===0)+'"')).join('')
   const note=t.note&&op()&&t.agent===me?button('note',icon('doc',18)+'<span class="as-grow"><small>Заметка команды по диалогу</small>'+esc(t.note)+'</span>'+icon('msgEdit',17),'as-id-row as-id-note'):''
   return `<div class="as-shade as-id-shade">
    <div class="as-id-veil" aria-hidden="true"></div>
    <section class="as-person" role="dialog" aria-modal="true" aria-label="Профиль клиента">
     <div class="as-id-top"><span>Профиль клиента</span>${ib('close','x','Закрыть','as-id-close',19)}</div>
     <div class="as-scroll as-person-scroll">
       ${head}
       <div class="as-id-info">
         <div class="as-id-group">${contact(p)}</div>
         ${summary(p)}${note}
       </div>
       <div class="as-id-recent">
       <div class="as-id-tabs" role="group" aria-label="История клиента"><span aria-hidden="true"></span>${tabs}</div>
       <div class="as-id-history" data-rows="${historyRows}"><div class="as-id-group as-id-list">${listOrders(p)}</div></div>
       </div>
     </div>
     <div class="as-contact-status" role="status"></div>
    </section></div>`
 }
 function notice(pane,text){
   const out=pane.querySelector('.as-contact-status')
   if(!out)return
   out.textContent=text
   clearTimeout(feedback)
   feedback=setTimeout(()=>{out.textContent=''},2500)
 }
 async function copy(index){
   if(!valid())return
   const value=index===undefined?ambarContacts.number(scope.p.phone):scope.p.last[index]?.id
   const pane=over.querySelector('[role="dialog"]'),action=index===undefined?'pCopy':'pOrderCopy:'+index
   const b=pane?.querySelector('[data-act="'+action+'"]')
   if(!b||!value)return
   const active=scope
   const copied=await ambarContacts.copy(value,pane,b,()=>valid()&&scope===active)
   if(copied===undefined||!valid()||scope!==active)return
   if(!copied){
     clearTimeout(b.copyTimer)
     if(b.classList.contains('as-copy-ok')){
       b.querySelector('[data-copy-label]').textContent=b.initialLabel
       b.classList.remove('as-copy-ok')
     }
     haptic('error')
     notice(pane,'Не удалось скопировать. Выделите номер вручную.')
     return
   }
   notice(pane,'')
   haptic('success')
   const label=b.querySelector('[data-copy-label]')
   if(!b.classList.contains('as-copy-ok'))b.initialLabel=label.textContent
   b.classList.add('as-copy-ok')
   label.textContent='Скопировано'
   clearTimeout(b.copyTimer)
   b.copyTimer=setTimeout(()=>{label.textContent=b.initialLabel;b.classList.remove('as-copy-ok')},1550)
 }
 function switchTab(i,feedback){
      const next=i?'threads':'orders'
      if(next===tab)return
      tab=next
      const bar=over.querySelector('.as-id-tabs'),list=over.querySelector('.as-id-list')
      bar.classList.toggle('as-id-second',!!i)
      bar.querySelectorAll('button').forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)))
      list.innerHTML=i?listThreads():listOrders(scope.p)
      if(feedback&&list.animate&&!lowMotion())list.animate([{opacity:.2,transform:'translateX('+(i?10:-10)+'px)'},{opacity:1,transform:'none'}],{duration:220,easing:'ease-out'})
      if(feedback)haptic('select')
 }
 function act(k,i){
   if(!allowed()||page!=='chat'||leaving)return
   if(k==='person'&&(!modal||modal==='manage')){
      haptic('light');show('person');return
   }
   if(!valid())return
   if(k==='pTelegram'){
     const active=scope
     const result=ambarContacts.open(scope.p,{active:()=>active===scope&&valid(),preview:scope.preview,
       openWeb:href=>window.open(href,'_blank','noopener,noreferrer')})
     const pane=over.querySelector('[role="dialog"]')
     if(result==='preview')notice(pane,'Демо · Здесь откроется личный чат в Telegram')
     if(result==='unavailable'||result==='missing')notice(pane,'Не удалось открыть Telegram')
     if(result==='preview'||result==='requested')haptic('select')
     return
   }
   if(k==='pCopy')return copy()
   if(modal!=='person')return
   if(k==='pTab'&&(i===0||i===1)){
      switchTab(i,true)
   }
   if(k==='pOrder'&&Number.isInteger(i)&&scope.p.last[i]){
      const b=over.querySelector('[data-act="pOrder:'+i+'"]')
      if(!b)return
      const expand=b.getAttribute('aria-expanded')!=='true'
      b.setAttribute('aria-expanded',String(expand))
      b.nextElementSibling.inert=!expand
      haptic('select')
      if(expand){
        const f=over.querySelector('.as-person-scroll')
        const dy=b.getBoundingClientRect().bottom+b.nextElementSibling.firstElementChild.scrollHeight-f.getBoundingClientRect().bottom+10
        if(dy>0){
          f.scrollBy({top:dy,behavior:lowMotion()?'instant':'smooth'})
          if(!lowMotion()){
            const detail=b.nextElementSibling,start=f.scrollTop
            const finish=()=>{
              if(!valid()||!detail.isConnected||detail.inert||f.scrollTop<start)return
              const remaining=detail.getBoundingClientRect().bottom-f.getBoundingClientRect().bottom+10
              if(remaining>1&&remaining<detail.offsetHeight+12)f.scrollBy({top:remaining,behavior:'smooth'})
            }
            detail.addEventListener('transitionend',finish,{once:true})
          }
        }
      }
   }
   if(k==='pOrderCopy'&&Number.isInteger(i))return copy(i)
   if(k==='pChat'&&scope.related.some(v=>v.id===i)){
     if(scope.source){
       const src=scope.source
       if(scope.related.find(v=>v.id===i)?.current)return close()
       if(src.select(i))close(false)
       else notice(over.querySelector('[role="dialog"]'),'Переписка больше недоступна')
       return
     }
     if(i===tid)return close()
     haptic('select');enter(i)
   }
 }
 function stop(){
   for(const a of tracks){a.onfinish=a.oncancel=null;a.cancel()}
   tracks=[]
 }
 async function hydrate(){
   const s=scope,source=s?.source
   if(!source||!valid()||s.phase!=='brief'||(modal==='manage'&&role==='op'))return
   const result=await source.details()
   if(s!==scope||leaving)return
   if(!result||!valid())return close(false)
   const sheet=over.querySelector('[role="dialog"]')
   if(!sheet)return
   // Don't swap the identity or other animated descendants mid-transition.
   const opening=tracks[0]
   if(opening?.finished){
     try{await opening.finished}catch{}
     if(s!==scope||leaving||!sheet.isConnected)return
     if(!valid())return close(false)
   }
   const history=tab
   const focused=document.activeElement?.dataset?.act
   const scroll=sheet.querySelector('.as-person-scroll')||sheet
   const top=scroll.scrollTop
   // Keep the real dialog, motion and composer mounted. Only the profile has changed.
   const fresh=document.createElement('template')
   fresh.innerHTML=dialog()
   const panel=fresh.content.querySelector('[role="dialog"]')
   if(!panel)return close(false)
   sheet.replaceChildren(...panel.childNodes)
   if(modal==='person'&&history==='threads')switchTab(1,false)
   const target=Array.from(sheet.querySelectorAll('[data-act]')).find(x=>x.dataset.act===focused)
   ;(target||sheet.querySelector('button'))?.focus({preventScroll:true})
   ;(sheet.querySelector('.as-person-scroll')||sheet).scrollTop=top
 }
 function reset(){
   scope?.source?.drop()
   stop();leaving=false;scope=null
   clearTimeout(feedback)
   over.querySelectorAll?.('.as-copy-ok').forEach(b=>clearTimeout(b.copyTimer))
 }
 // The card never takes its origin or trajectory from the caller.
 function motion(done,fromMenu=false){
   if(done&&leaving)return
   leaving=!!done
   const sheet=over.querySelector('[role="dialog"]')
   if(!sheet?.animate||document.hidden||lowMotion()){
     stop();return done?.()
   }
   const menu=modal==='manage',closing=!!done
   const finish=run=>{
     if(tracks!==run)return
     stop();done?.()
   }
   const entry=tracks[0]
   if(closing&&entry?.playState==='running'){
     const run=tracks
     if(!(entry.currentTime>0))return finish(run)
     try{
       entry.onfinish=entry.oncancel=()=>finish(run)
       for(const a of run){
         if(a.updatePlaybackRate)a.updatePlaybackRate(-1.5)
         else a.reverse()
       }
       return
     }catch{return finish(run)}
   }
   stop()
   const run=tracks
   const duration=menu?(closing?155:245):(closing?168:300)
   const settle='cubic-bezier(.2,.78,.22,1)'
   const add=(el,frames,easing='linear')=>{
     if(!el)return
     run.push(el.animate(frames,{duration,easing,fill:'both'}))
   }
   try{
     if(menu){
       // Only the small actions popover is anchored to the ellipsis.
       const trigger=stack.querySelector('.as-chat [data-act="manage"]')
       const from=trigger?.getBoundingClientRect(),to=sheet.getBoundingClientRect()
       const dx=from?from.left+from.width/2-to.right:0
       const dy=from?from.top+from.height/2-to.top:0
       const small={transform:'translate('+dx+'px,'+dy+'px) scale(.56)',opacity:0}
       const full={transform:'none',opacity:1}
       const clear={backgroundColor:'transparent'},tint={backgroundColor:getComputedStyle(sheet.parentElement).backgroundColor}
       add(sheet,closing?[full,small]:[small,full],closing?'ease-in':settle)
       add(sheet.parentElement,closing?[tint,clear]:[clear,tint],'ease-out')
     }else{
       const veil=sheet.parentElement.querySelector('.as-id-veil')
       if(closing){
         add(sheet,[{opacity:1,transform:'scale(1)'},{opacity:0,transform:'scale(.978)'}],'cubic-bezier(.34,0,.74,.54)')
         add(veil,[{opacity:1},{opacity:0}],'ease-in')
       }else{
         // All tracks share one clock, so a second tap can reverse the whole scene.
         add(sheet,[
           {opacity:0,transform:'scale(.958)',easing:'cubic-bezier(.21,.63,.58,.88)'},
           {opacity:1,transform:'scale(.989)',offset:.32,easing:'cubic-bezier(.22,.42,.62,.86)'},
           {opacity:1,transform:'scale(.994)',offset:.48,easing:'cubic-bezier(.18,.87,.27,1)'},
           {opacity:1,transform:'scale(1)'}
         ])
         add(veil,[{opacity:fromMenu ? .73 : 0,easing:'cubic-bezier(.15,.65,.25,1)'},{opacity:1,offset:.48},{opacity:1}])
         add(sheet.querySelector('.as-id-top'),[{opacity:0},{opacity:0,offset:.12,easing:'ease-out'},{opacity:1,offset:.48},{opacity:1}])
         add(sheet.querySelector('.as-id-lead'),[
           {opacity:.35,transform:'scale(.985)',easing:settle},
           {opacity:1,transform:'scale(1)',offset:.62},{opacity:1,transform:'scale(1)'}
         ])
         const lift=(selector,start,finish,y)=>{
           const low={opacity:0,transform:'translateY('+y+'px)'}
           const high={opacity:1,transform:'translateY(0)'}
           add(sheet.querySelector(selector),[low,{...low,offset:start,easing:settle},{...high,offset:finish},high])
         }
         lift('.as-id-info',.10,.84,4)
         lift('.as-id-recent',.20,.99,6)
       }
     }
     run[0].onfinish=run[0].oncancel=()=>finish(run)
   }catch{finish(run)}
 }
 return {header,menu,html,act,motion,reset,hydrate}
})()
