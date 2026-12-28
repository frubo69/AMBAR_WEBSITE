// Only the prototype shares data with the staff view. Live customer feeds are filtered on the server.
function canHideSent(t,m){
 return role==='client'&&page==='chat'&&t===current()&&clientThread(t.id)&&!broken&&
   !!m&&m.from==='client'&&m.delivery==='ok'&&m.client_hidden_at==null&&m.can_hide===true&&
   t.messages.includes(m)&&!draft(t).edit&&!book.voice?.capture
}
function keepStaffCopy(t,m,at){
 if(!canHideSent(t,m)||!Number.isSafeInteger(at)||at<m.at)return false
 m.client_hidden_at=at
 const d=draft(t)
 if(d.quote===m.id)d.quote=0
 if(m.images.length){
   d.recent=d.recent.filter(src=>!m.images.includes(src))
   d.images=d.images.filter(src=>!m.images.includes(src))
   book.imgs=[]
 }
 if(m.voice){
   if(book.voice?.player?.v===m.voice)book.voice.pause(true)
   book.voice?.folds.delete('client:'+m.id)
 }
 return true
}
function hiddenForCustomer(m){
 if(!staff()||m.from!=='client'||m.client_hidden_at==null)return ''
 return '<div class="as-kept">'+icon('hiddenEye',15)+'<span>Клиент удалил у себя</span><time title="'+esc(day(m.client_hidden_at))+'">'+time(m.client_hidden_at)+'</time></div>'
}
function confirmHide(t,m){
 const menu=over.querySelector('.as-popmenu')
 if(!menu||menu.dataset.confirm||modal!=='context'||!canHideSent(t,m)||focusId!==m.id)return
 const lift=over.querySelector('.as-lift'),old=[menu,lift].map(el=>el.getBoundingClientRect())
 menuTracking?.abort();menuTracking=null
 menu.dataset.confirm=String(m.id)
 menu.classList.remove('as-tracking')
 menu.innerHTML='<div class="as-hide-ask" role="group" aria-labelledby="as-hide-title">'+
  '<h3 id="as-hide-title">'+l('Точно удалить?','Delete this message?')+'</h3>'+
  '<p id="as-hide-detail" hidden></p>'+
  '<div>'+button('close',l('Отмена','Cancel'),'as-hide-no')+button('hideNow:'+m.id,l('Удалить','Delete'),'as-hide-yes')+'</div></div>'
 menu.scrollTop=0
 menu.reflow?.()
 menu.querySelector('button').focus({preventScroll:true})
 haptic('select')
 if(lowMotion()||!menu.animate)return
 const opts={duration:245,easing:'cubic-bezier(.19,.82,.19,1)'}
 for(const [i,el] of [menu,lift].entries()){
   el.getAnimations?.().forEach(a=>a.cancel())
   const r=el.getBoundingClientRect(),a=old[i]
   el.animate([{transform:'translate('+(a.right-r.right)+'px,'+(a.top-r.top)+'px)'},{transform:'none'}],opts)
 }
 menu.querySelector('.as-hide-ask').animate([{opacity:0,transform:'scale(.94)'},{opacity:1,transform:'none'}],opts)
}
function removeFromChat(t,m){
 const menu=over.querySelector('.as-popmenu')
 if(!menu||modal!=='context'||!canHideSent(t,m)||m.id!==focusId||menu.dataset.confirm!==String(m.id))return
 if(offline){
   haptic('error')
   const message=l('Нет сети. Сообщение осталось в чате.','Offline. The message is still in your chat.')
   const detail=menu.querySelector?.('#as-hide-detail')
   if(detail){
     detail.setAttribute('role','alert')
     detail.hidden=false
     detail.textContent=message
     menu.reflow?.()
     const yes=menu.querySelector?.('.as-hide-yes')
     if(yes)yes.disabled=true
     menu.querySelector?.('.as-hide-no')?.focus({preventScroll:true})
     return
   }
   return toast(message)
 }
 const layer=over.querySelector('.as-curtain'),f=log(),row=findRow(m.id)
 if(!layer||!row||!f)return close(false)
 const rect=f.getBoundingClientRect(),follow=atEnd(f),old=new Map()
 for(const node of f.children){
   const r=node.getBoundingClientRect()
   if(r.bottom>=rect.top-24&&r.top<=rect.bottom+24&&node!==row)old.set(node,r.top)
 }
 const kept=Array.from(old).find(([el])=>el.matches('.as-row')&&el.offsetHeight>1)
 const nextFocus=row.nextElementSibling?.querySelector('.as-body,.as-vstamp')||row.previousElementSibling?.querySelector('.as-body,.as-vstamp')
 const wasReply=draft(t).quote===m.id
 // Demo acknowledgement. In the app, invoke the projection and motion only on authenticated success.
 if(!keepStaffCopy(t,m,Date.now()))return
 const motion=!lowMotion()&&typeof layer.animate==='function'
 if(motion){
   layer.inert=true
   layer.setAttribute('aria-hidden','true')
   layer.classList.add('as-vanishing')
   ui.append(layer)
 }
 const restore=origin===field()
 close(false)
 row.remove()
 for(const q of f.querySelectorAll('.as-quote[data-act="jump:'+m.id+'"]'))q.remove()
 for(const tag of f.querySelectorAll('.as-date')){
   const next=tag.nextElementSibling
   if(!next||next.matches('.as-date:not(.as-gold),.as-rating'))tag.remove()
 }
 if(!f.querySelector('.as-row'))f.innerHTML=feed(t)
 if(panel==='attach'||wasReply||m.images.length)refresh()
 if(follow)latest()
 else if(kept&&kept[0].isConnected)f.scrollTop+=kept[0].getBoundingClientRect().top-kept[1]
 pinned=atEnd(f)
 $('.as-latest').hidden=pinned
 if(restore)field()?.focus({preventScroll:true})
 else if(document.activeElement===document.body){
   ;(nextFocus||$('.as-header .as-flat'))?.focus({preventScroll:true})
 }
 const note=$('.as-hidden-status')
 if(note)note.textContent=l('Удалено из вашего чата.','Removed from your chat.')
 haptic('light')
 if(!motion)return
 try{book.dust.run(layer,old,f)}catch{book.dust?.stop();layer.remove()}
}
