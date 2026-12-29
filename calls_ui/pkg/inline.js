
// Transient controls stay attached to their own call. No full-screen scrim or second call surface.
function offerCamera(){
 const deck=box.querySelector('.deck'),key=deck?.querySelector('[data-a=cam]')
 if(!key||!requestShown||!live()||call.mini||call.link==='lost'||role!=='driver'||call.cam||call.peer?.role!=='op')return
 if(deck.querySelector('.cameraChoice'))return
 const pair=document.createElement('div')
 pair.className='cameraChoice'
 pair.setAttribute('role','group')
 pair.setAttribute('aria-label','Запрос камеры от '+call.peer.name)
 pair.dataset.session=String(call.id)
 pair.innerHTML='<span class="cameraQuestion" role="status">Включить камеру?</span>'
  +btn('refuseCam','<i>'+icon('X',24)+'</i>','cameraNo','Отклонить запрос, продолжить разговор без видео')
  +btn('allowCam','<i>'+icon('Video',25)+'</i>','cameraYes','Включить камеру и передавать видео')
 const held=document.activeElement===key
 const sides=[...deck.querySelectorAll('.micControl,[data-a=route]')]
 const from=sides.map(el=>el.getBoundingClientRect().left)
 key.hidden=true
 key.after(pair)
 deck.classList.add('asking')
 if(held)pair.querySelector('button').focus({preventScroll:true})
 if(reduce.matches)return
 const ease='cubic-bezier(.2,.82,.22,1)'
 sides.forEach((v,i)=>animate(v,[{transform:'translateX('+((from[i]-v.getBoundingClientRect().left)/scale)+'px)'},{transform:'none'}],275,ease))
 animate(pair.querySelector('span'),[{opacity:0,transform:'translateY(12px)'},{opacity:1,transform:'none'}],290,ease)
 pair.querySelectorAll('button').forEach((el,i)=>animate(el,[{opacity:0,transform:'translateX('+(i?-16:16)+'px) scale(.65)'},{opacity:1,transform:'none'}],270+i*42,ease))
}
function cameraDecision(el,accepting){
 const pair=el?.closest('.cameraChoice'),deck=pair?.closest('.deck')
 if(!deck||!requestShown||pair.dataset.session!==String(call.id)||!box.contains(pair)||!live()||call.mini||call.cam||role!=='driver'||call.peer?.role!=='op'||call.link==='lost'||panel||deck.classList.contains('routing'))return
 requestShown=false
 const focused=pair.contains(document.activeElement)
 pair.inert=true
 act('grant',accepting)
 if(accepting&&call.grant){
   camAction()
 }else{
   const sides=[...deck.querySelectorAll('.micControl,[data-a=route]')]
   const from=sides.map(el=>el.getBoundingClientRect().left)
   pair.remove()
   deck.classList.remove('asking')
   const key=deck.querySelector('[data-a=cam]')
   key.hidden=false
   markScene('driverLock')
   sides.forEach((v,i)=>animate(v,[{transform:'translateX('+((from[i]-v.getBoundingClientRect().left)/scale)+'px)'},{transform:'none'}],220))
   animate(key,[{opacity:0,transform:'scale(.67)'},{opacity:1,transform:'none'}],225)
 }
 if(focused)box.querySelector('[data-a=cam]')?.focus({preventScroll:true})
}
function chooseReply(index,el){
 const options=el?.closest('.inlineReplies')
 if(!options||!box.contains(options)||call.phase!=='ring'||options.dataset.session!==String(call.id)||!quickReply[role]?.[index]||options.inert)return
 options.inert=true
 finish('declined','Ответ · '+quickReply[role][index])
}



// The call, the red button and the answer gesture stay mounted. Only the message surface widens.
function toggleReplies(){
 if(!call.id||call.phase!=='ring'||panel)return
 const area=box.querySelector('.inways'),toggle=area?.querySelector('.answerText')
 if(!toggle)return
 const list=area.querySelector('.inlineReplies')
 if(list){
   const focused=list.contains(document.activeElement)
   list.inert=true
   list.setAttribute('aria-hidden','true')
   list.querySelectorAll('button').forEach(button=>button.removeAttribute('data-a'))
   list.classList.replace('inlineReplies','closingReplies')
   const fx=animate(list,[{opacity:getComputedStyle(list).opacity},{opacity:0}],104,'ease-out')
   if(fx)fx.finished.then(()=>list.remove(),()=>list.remove());else list.remove()
   area.classList.remove('choosingReply')
   toggle.inert=false
   toggle.setAttribute('aria-expanded','false')
   if(focused)toggle.focus({preventScroll:true})
   markScene(lockscreen?'locked':call.requested?'vRing':call.peer?.pic<0?'bareRing':'ring')
   return
 }
 const phrases=quickReply[role]
 if(!phrases?.length)return
 area.querySelector('.closingReplies')?.remove()
 const keyboard=toggle.matches(':focus-visible')
 const options=document.createElement('div')
 options.className='inlineReplies'
 options.dataset.session=String(call.id)
 options.dataset.count=String(phrases.length)
 options.setAttribute('role','group')
 options.setAttribute('aria-label','Отклонить вызов и отправить ответ')
 options.innerHTML=phrases.map((msg,i)=>btn('say:'+i,'<span>'+esc(msg)+'</span>','replyPhrase','Отклонить вызов и отправить «'+msg+'»')).join('')
 toggle.setAttribute('aria-expanded','true')
 toggle.inert=true
 area.classList.add('choosingReply')
 area.querySelector('.answers').after(options)
 // During the morph a second tap on the original icon cannot send a reply.
 options.inert=true
 const enable=()=>{
   if(!options.isConnected||!options.classList.contains('inlineReplies'))return
   options.inert=false
   if(keyboard&&(!root.contains(document.activeElement)||document.activeElement===toggle))
     options.querySelector('button').focus({preventScroll:true})
 }
 const reveal=animate(options,[{opacity:0},{opacity:0,offset:.36},{opacity:1}],196,'linear')
 if(reveal)reveal.finished.then(enable,enable);else enable()
 for(const label of options.querySelectorAll('button')){
   animate(label,[{transform:'translateX(7px)'},{transform:'none'}],275,'cubic-bezier(.27,.75,.19,1)')
 }
 markScene('reply')
}

