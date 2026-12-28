// Контекст конкретной реплики и рабочая копия правки живут только в текущей вкладке.
let auditId=null,popObserver=null,contextFrame=0,historyFrame=0
const findRow=id=>stack.querySelector('.as-row[data-id="'+id+'"]')
const versionText=v=>v.body||'Без подписи'
function audit(t,m){
 if(!staff()||!m.editedAt)return ''
 const versions=readVersions(m,role)
 if(versions.length<2)return ''
 const open=auditId===m.id,by=esc(m.from==='op'?m.author:t.name)
 const line=icon('history',16)+'<b>Было</b><span>'+esc(versionText(versions[0]))+'</span><strong>История изменений</strong>'+icon('down',14)
 const items=versions.map((v,i)=>{
  const name=i===0?'Исходная версия':i===versions.length-1?'Текущая версия':'Правка '+i
  return `<div class="as-revision"><b>${name}</b><small>${by} · ${day(v.at)} · ${time(v.at)}</small><p>${esc(versionText(v))}</p></div>`
 }).join('')
 return `<div class="as-audit">${button('versions:'+m.id,line,'as-was','aria-expanded="'+open+'" aria-label="История изменений · '+esc(versionText(versions[0]))+'"')}<div class="as-history" ${open?'':'inert'}><div>${items}</div></div></div>`
}
function setAudit(id){
 if(!staff())return
 if(modal)close()
 const previous=auditId
 auditId=id===previous?null:id
 for(const mid of [previous,auditId]){
   if(!mid)continue
   const el=findRow(mid)?.querySelector('.as-was')
   if(!el)continue
   el.setAttribute('aria-expanded',String(auditId===mid))
   el.nextElementSibling.inert=auditId!==mid
   if(mid===auditId){
     // Follow only the expanding portion below the fold. Keep the first entry visible.
     cancelAnimationFrame(historyFrame)
     const f=log(),history=el.nextElementSibling,until=performance.now()+340
     function reveal(now){
       if(!el.isConnected||auditId!==mid)return
       const a=el.getBoundingClientRect(),b=f.getBoundingClientRect()
       const excess=history.getBoundingClientRect().bottom+10-b.bottom
       const limit=a.top-b.top-6
       if(excess>0&&limit>0)f.scrollTop+=Math.min(limit,excess)
       if(now<until&&!lowMotion())historyFrame=requestAnimationFrame(reveal)
     }
     historyFrame=requestAnimationFrame(reveal)
   }
 }
}
for(const e of ['pointerdown','wheel'])stack.addEventListener(e,()=>cancelAnimationFrame(historyFrame),{passive:true})
let menuTracking=null,pressStart=null
stack.addEventListener('pointerdown',e=>{
 pressStart=e.isPrimary&&e.button===0&&e.target.closest('.as-bubble')?
   {x:e.clientX,y:e.clientY,id:e.pointerId,row:e.target.closest('.as-row')}:null
},{passive:true})
function bindMessageMenu(menu,row){
 const events=new AbortController(),opts={signal:events.signal}
 menuTracking=events
 const held=pressStart?.row===row&&gesture?.row===row?pressStart:null
 const items=Array.from(menu.querySelectorAll('.as-choice'))
 let active=null,drag=!!held,moved=false
 const highlight=(item,vibrate=false)=>{
   if(active===item)return
   active?.classList.remove('as-pointed')
   active=item
   if(!item){menu.classList.remove('as-tracking');return}
   menu.style.setProperty('--choice-y',item.offsetTop+'px')
   menu.style.setProperty('--choice-h',item.offsetHeight+'px')
   item.classList.add('as-pointed')
   menu.classList.add('as-tracking')
   if(vibrate)haptic('select')
 }
 const hit=(x,y)=>{
   const node=document.elementFromPoint(x,y)?.closest('.as-choice')
   return node&&menu.contains(node)?node:null
 }
 menu.addEventListener('pointerover',e=>{if(!drag)highlight(e.target.closest('.as-choice'))},opts)
 menu.addEventListener('pointerleave',()=>{if(!drag)highlight(null)},opts)
 menu.addEventListener('pointerdown',e=>highlight(e.target.closest('.as-choice')),opts)
 menu.addEventListener('keydown',e=>{
   if(!['ArrowDown','ArrowUp','Home','End'].includes(e.key)||e.target.tagName==='TEXTAREA')return
   e.preventDefault()
   const step=e.key==='ArrowDown'?1:-1
   const idx=e.key==='Home'?0:e.key==='End'?items.length-1:(items.indexOf(document.activeElement)+step+items.length)%items.length
   const item=items[idx]
   highlight(item)
   item.focus({preventScroll:true})
   if(item.offsetTop<menu.scrollTop)menu.scrollTop=item.offsetTop
   if(item.offsetTop+item.offsetHeight>menu.scrollTop+menu.clientHeight)
     menu.scrollTop=item.offsetTop+item.offsetHeight-menu.clientHeight
 },opts)
 if(!held)return
 // The press that opened the menu may continue into an action. Never commit on a stationary release.
 const move=(x,y)=>{
   if(!moved&&Math.hypot(x-held.x,y-held.y)<14)return
   moved=true
   highlight(hit(x,y),true)
 }
 window.addEventListener('pointermove',e=>{
   if(drag&&e.pointerId===held.id)move(e.clientX,e.clientY)
 },opts)
 window.addEventListener('pointercancel',e=>{
   if(e.pointerId===held.id){drag=false;highlight(null)}
 },opts)
 window.addEventListener('pointerup',e=>{
   if(!drag||e.pointerId!==held.id)return
   drag=false
   const item=active
   highlight(null)
   if(!moved||!item||item!==hit(e.clientX,e.clientY)||!item.isConnected)return
   const key=item.dataset.act
   if(!/^(reply:|change:|copy$|versions:|view:)/.test(key))return
   skipTap=Date.now()+360
   act(key);persist()
 },opts)
}
function contextPosition(y0,h,mh,top,bottom,gap,side){
 const margin=mh+gap
 const above=side??(y0+h+margin>bottom&&y0-top>bottom-y0-h)
 const y=Math.max(top+(above?margin:0),Math.min(y0,bottom-h-(above?0:margin)))
 return {above,y,my:above?y-margin:y+h+gap}
}
function dismissLift(){
 const old=over.querySelector('.as-curtain')
 if(!old||lowMotion()||!old.animate)return
 old.inert=true
 old.style.pointerEvents='none'
 ui.append(old)
 const panel=old.querySelector('.as-popmenu')
 panel.animate([{transform:getComputedStyle(panel).transform},{transform:'scale(.85)',opacity:0}],{duration:140,easing:'cubic-bezier(.36,0,.4,1)',fill:'both'})
 const out=old.animate([{opacity:1},{opacity:0}],{duration:165,easing:'ease-out'})
 out.onfinish=out.oncancel=()=>old.remove()
}
function releaseContext(){
 menuTracking?.abort();menuTracking=null
 pressStart=null
 popObserver?.disconnect();popObserver=null
 cancelAnimationFrame(contextFrame)
 root.querySelectorAll('.as-picked').forEach(el=>el.classList.remove('as-picked'))
}
function openContext(id,illustrate=false){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 book.dust?.stop()
 const t=current(),m=visible(t).find(x=>x.id===id),row=findRow(id)
 if(book.voice?.capture||modal||!row||!m||m.delivery==='pending')return
 const bubbleEl=row.querySelector('.as-bubble'),mine=row.classList.contains('as-own')
 const options=[]
 const item=(code,key,label)=>options.push(button(code,icon(key,21)+'<span>'+esc(label)+'</span>','as-choice'))
 if(m.delivery==='ok'&&field()&&!draft().edit)item('reply:'+id,'msgReply',l('Ответить','Reply'))
 if(!draft().edit&&canEditMessage(t,m,role,me))
  item('change:'+id,'msgEdit',m.images.length?l('Изменить подпись','Edit caption'):l('Изменить','Edit'))
 if(copyText(m))item('copy','msgCopy',m.voice?l('Скопировать текст','Copy transcript'):l('Скопировать','Copy'))
 if(typeof canHideSent==='function'&&canHideSent(t,m))item('hideAsk:'+id,'trash',l('Удалить из чата','Remove from my chat'))
 if(staff()&&m.editedAt)item('versions:'+id,'history',l('История изменений','Edit history'))
 if(m.delivery==='error'){
   item('retry:'+id,'reset',l('Повторить','Retry'))
   item('discard:'+id,'trash',l('Удалить у себя','Remove failed message'))
 }
 if(!options.length&&m.images.length)item('view:'+id+':0','picture',l('Открыть фото','View photo'))
 if(!options.length)return
 const copy=bubbleEl.cloneNode(true)
 copy.querySelectorAll('.as-audit,.as-warning,.as-trans-scan,.as-trans-bridge,.as-trans-rule').forEach(el=>el.remove())
 copy.querySelectorAll('[data-act]').forEach(el=>el.removeAttribute('data-act'))
 copy.removeAttribute('style')
 copy.classList.remove('as-drag')
 copy.setAttribute('aria-hidden','true')
 copy.inert=true
 focusId=id
 const keyboard=document.activeElement===field()
 origin=keyboard?field():row.querySelector('.as-body,.as-vstamp')
 modal='context'
 over.innerHTML=`<div class="as-curtain" role="dialog" aria-modal="true" aria-label="${l('Действия с сообщением','Message actions')}"><div class="as-lift ${mine?'as-own':''}"></div><div class="as-popmenu">${options.join('')}</div></div>`
 const lift=over.querySelector('.as-lift'),menu=over.querySelector('.as-popmenu')
 const glow=document.createElement('div')
 glow.className='as-choice-glow'
 glow.setAttribute('aria-hidden','true')
 menu.prepend(glow)
 lift.append(copy)
 const cl=(v,a,b)=>Math.max(a,Math.min(v,b))
 function place(first=false){
   if(modal!=='context'||!lift.isConnected)return
   const target=findRow(id)?.querySelector('.as-bubble')
   if(!target)return close()
   const r=target.getBoundingClientRect(),u=ui.getBoundingClientRect(),c=$('.as-chat').getBoundingClientRect(),f=log().getBoundingClientRect()
   if(r.bottom<=f.top||r.top>=f.bottom)return close()
   const pad=12,gap=8,left=c.left-u.left+pad,right=c.right-u.left-pad
   const bottom=Math.max(80,u.height-pad-(parseFloat(getComputedStyle(root).getPropertyValue('--as-bottom'))||0))
   menu.style.maxHeight=Math.max(52,bottom-pad-gap-54)+'px'
   menu.style.maxWidth=Math.min(268,right-left)+'px'
   menu.style.minWidth=Math.min(196,right-left)+'px'
   const mw=menu.offsetWidth,mh=menu.offsetHeight
   const w=Math.min(r.width,right-left)
   lift.style.width=w+'px'
   const h=Math.min(copy.scrollHeight+2,Math.max(32,bottom-pad-mh-gap))
   const x=cl(r.left-u.left,left,right-w)
   const y0=r.top-u.top
   const {above,y,my}=contextPosition(y0,h,mh,pad,bottom,gap,menu.dataset.confirm?menu.classList.contains('as-above'):undefined)
   const mx=cl(mine?x+w-mw:x,left,right-mw)
   Object.assign(lift.style,{left:x+'px',top:y+'px',height:h+'px'})
   lift.classList.toggle('as-trimmed',copy.scrollHeight>h)
   menu.classList.toggle('as-above',above)
   Object.assign(menu.style,{left:mx+'px',top:my+'px',transformOrigin:(mine?'85%':'15%')+' '+(above?'100%':'0%')})
   if(first&&lift.animate&&!lowMotion()){
    const spring='cubic-bezier(.18,.78,.26,1)'
    lift.animate([{transform:'translateY('+(y0-y)+'px) scale(1)',easing:spring},{transform:'scale(1.028)',offset:.55,easing:spring},{transform:'none'}],{duration:300})
    menu.animate([{opacity:0,transform:'translateY('+(above?10:-10)+'px) scale(.76,.64)',easing:spring},
      {opacity:1,transform:'scale(1.016,1.025)',offset:.65,easing:spring},{opacity:1,transform:'none'}],
      {duration:290,delay:24,fill:'backwards'})
    const choices=Array.from(menu.querySelectorAll('.as-choice'))
    if(above)choices.reverse()
    choices.forEach((item,i)=>item.animate([{opacity:0,transform:'translateY('+(above?4:-4)+'px)'},{opacity:1,transform:'none'}],
       {duration:155,delay:58+i*15,easing:spring,fill:'backwards'}))
   }
 }
 stack.inert=true
 place(true)
 if(!modal)return
 bubbleEl.classList.add('as-picked')
 if(window.ResizeObserver){
   popObserver=new ResizeObserver(()=>{cancelAnimationFrame(contextFrame);contextFrame=requestAnimationFrame(()=>place())})
   for(const node of [ui,log(),menu,copy])popObserver.observe(node)
 }
 menu.reflow=place
 bindMessageMenu(menu,row)
 if(!illustrate){
   menu.querySelector('button').focus({preventScroll:true})
   haptic('light')
 }
}
function editComposer(e){
 const label=l('Редактирование','Editing message')
 return `<div class="as-compose as-editbox">
 <div class="as-editbar">${icon('edit',19)}<div class="as-grow"><b>${label}</b><small>${esc(e.original||l('Без подписи','No caption'))}</small></div>${ib('cancelEdit','x',l('Отменить редактирование','Cancel editing'),'as-flat',19)}</div>
 ${e.issue?'<div class="as-warning" role="alert">'+esc(e.issue)+'</div>':''}
 <div class="as-compose-line"><div class="as-field"><textarea rows="1" maxlength="${op()?3000:1000}" aria-label="${label}" placeholder="${e.photo?l('Подпись к фото','Photo caption'):l('Сообщение','Message')}" enterkeyhint="enter">${esc(e.text)}</textarea><small class="as-counter"></small></div>
 ${ib('saveEdit','yes',l('Сохранить','Save'),'as-send',22,'disabled')}</div></div>`
}
function beginEdit(id){
 book.sendFlow?.stop()
 book.editGlide?.stop()
 const d=draft(),t=current(),m=visible(t).find(x=>x.id===id)
 if(d.edit||!canEditMessage(t,m,role,me))return close()
 const original=tx(m.body),el=field()
 d.edit={id,text:original,original,photo:!!m.images.length,lang:op()?'ru':lang,version:m.version??0,start:el?.selectionStart,end:el?.selectionEnd}
 panel='';close(false,true)
 if($('.as-compose'))refresh({focus:true})
 else{paint();field()?.focus({preventScroll:true})}
 findRow(id)?.classList.add('as-editing')
 $('.as-chat')?.classList.add('as-in-edit')
 haptic('light')
}
function endEdit(saved=false){
 const d=draft(),edit=d.edit
 if(!edit)return
 const glide=saved&&book.editGlide?.before(edit.id)
 d.edit=null
 const row=findRow(edit.id)
 row?.classList.remove('as-editing')
 $('.as-chat')?.classList.remove('as-in-edit')
 if(saved){
   const t=current()
   const msgEl=t.messages.find(m=>m.id===edit.id)
   if(row&&msgEl)row.outerHTML=bubble(t,msgEl)
   for(const m of visible(t))if(m.quote===edit.id){
     const q=findRow(m.id)?.querySelector('.as-quote')
     if(q)q.outerHTML=quote(t,m.quote)
   }
   refreshQueue()
 }
 if(op()&&(current().phase==='done'||current().agent!==me))paint()
 else{
  refresh()
  field()?.setSelectionRange(edit.start??d.body.length,edit.end??d.body.length)
 }
 if(saved){
  book.editGlide?.after(glide)
  if(d.quote===edit.id)toast(l('Цитируемое сообщение изменено','Quoted message edited'))
 }
}
function saveEdit(){
 const t=current(),d=draft(),e=d.edit
 if(!e)return
 const m=visible(t).find(x=>x.id===e.id)
 const result=offline?{ok:false,reason:'offline'}:applyMessageEdit(t,m,{role,me,text:e.text,version:e.version,at:Date.now(),lang:e.lang})
 if(!result.ok){
   if(result.reason==='unchanged'||result.reason==='empty')return
   if(result.reason==='conflict'){
     e.issue=l('Сообщение уже изменено. Сверьте текст перед сохранением.','Message changed. Review the current version before saving.')
     e.original=tx(m.body);e.version=m.version??0
   }else e.issue=result.reason==='forbidden'?l('Правка больше недоступна','Editing no longer available'):l('Нет сети. Подключитесь и сохраните ещё раз.','Offline. Reconnect and save again.')
   refresh({focus:true});haptic('error');return
 }
 endEdit(true)
 haptic('success')
}

// Bring the reply accent from the selected message down to its destination, without duplicating text.
function flyReply(from){
 ui.querySelectorAll(':scope > .as-quote-flight').forEach(el=>el.remove())
 const bar=$('.as-answer'),quote=bar?.querySelector('.as-quote')
 if(!from?.width||!quote?.animate||lowMotion()||document.hidden)return
 const dest=quote.getBoundingClientRect(),base=ui.getBoundingClientRect()
 if(!dest.width||!base.width)return
 const x=from.left+(from.right>base.left+base.width*.8?from.width-18:12),y=from.bottom-11
 const dx=dest.left+2-x,dy=dest.top+dest.height/2-y
 const dot=document.createElement('span')
 dot.setAttribute('aria-hidden','true')
 dot.className='as-quote-flight'
 Object.assign(dot.style,{left:(x-base.left)+'px',top:(y-base.top)+'px'})
 ui.append(dot)
 const flight=dot.animate([
   {transform:'translate(-50%,-50%) scale(.55)',opacity:0},
   {transform:'translate(-50%,-50%)',opacity:1,offset:.09},
   {transform:'translate('+(dx*.57-14)+'px,'+(dy*.44-9)+'px) rotate(25deg) scale(.8,1.9)',offset:.51,opacity:1},
   {transform:'translate('+dx+'px,'+dy+'px) scale(.38,5)',opacity:.9,offset:.88},
   {transform:'translate('+dx+'px,'+dy+'px) scale(.38,5)',opacity:0}
 ],{duration:345,easing:'cubic-bezier(.4,0,.26,1)'})
 flight.onfinish=flight.oncancel=()=>dot.remove()
 bar.animate([{opacity:0,transform:'translateY(9px)'},{opacity:1,transform:'none'}],
   {duration:204,delay:115,fill:'backwards',easing:'cubic-bezier(.21,.79,.24,1)'})
}
