 // ── вопрос посреди экрана ──
 // Как у телеграма на айфоне: стеклянная карточка, под вопросом — кнопки во всю её ширину, фон только темнеет. Палец можно вести
 // с кнопки на кнопку: отпустили — сработала та, что под ним. Мимо карточки — закрыть.
 const ASK={come:400,fade:200,from:1.15}
 // keys: [что сделать, надпись, вид] — вид 'main' у главной кнопки, 'bad' у той, что удаляет. title — крупная строка над текстом.
 function ask({title='',text='',keys,name='ask'}){
   dialog(name,title||text,(title&&'<p class="askTitle">'+esc(title)+'</p>')+(text&&'<p>'+esc(text)+'</p>')+keys.map(([act,label,look])=>btn(act,label,label,look||'')).join(''))
   const layer=$('.overlay'),card=$('.ask',layer),all=$$('button',card)
   // Карточка человека или группы тёмная и над светлым чатом.
   card.classList.toggle('askDay',!!id&&!$$('.groupProfile,.profileScreen,.callProfile').some(x=>x.offsetWidth)&&($('main').dataset.wallpaper||'').endsWith('-day'))
   card.onpointerdown=e=>followAsk(all,e)
   card.onkeydown=e=>{
     const way={Tab:e.shiftKey?-1:1,ArrowDown:1,ArrowUp:-1}[e.key]
     if(!way)return
     e.preventDefault();all[(all.indexOf(focusedNode())+way+all.length)%all.length].focus({preventScroll:true})
   }
   ;($('.main',card)||all.at(-1)).focus({preventScroll:true})
   motion(layer,[{opacity:0},{opacity:1}],ASK.fade,{pseudoElement:'::before',easing:'linear'})
   askGlow(card,0,1)
   motion(card,[{scale:ASK.from},{scale:1}],ASK.come,{easing:CALM})
 }
 // Под общей прозрачностью стекло не размывает: оно и то, что на нём, проступают порознь.
 function askGlow(card,a,b,extra){
   const how={easing:'linear',...extra},all=[motion(card,[{opacity:a},{opacity:b}],ASK.fade,{...how,pseudoElement:'::before'})]
   for(const el of card.children)all.push(motion(el,[{opacity:a},{opacity:b}],ASK.fade,how))
   return all
 }
 function followAsk(all,down){
   if(down.button>0)return
   const pid=down.pointerId,calls=[['pointermove',move],['pointerup',end],['pointercancel',end]]
   let on=null,isFar=false
   const under=e=>all.find(key=>{const r=key.getBoundingClientRect();return e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom})||null
   function light(key){
     if(key===on)return
     on?.classList.remove('on');key?.classList.add('on');on=key
   }
   function move(e){
     if(e.pointerId!==pid)return
     isFar||=Math.hypot(e.clientX-down.clientX,e.clientY-down.clientY)>10
     const key=under(e)
     if(key&&key!==on)haptic()
     light(key)
   }
   function end(e){
     if(e.pointerId!==pid)return
     for(const [name,fn] of calls)window.removeEventListener(name,fn,true)
     const key=e.type==='pointerup'?under(e):null
     light(null)
     if(!isFar)return                                              // короткое нажатие браузер пришлёт сам
     dropClick()
     key?.click()
   }
   for(const [name,fn] of calls)window.addEventListener(name,fn,true)
   light(under(down))
 }
 function confirm(title,action,label='Подтвердить',text=''){
   haptic('warning')
   ask({title,text,name:'confirm',keys:[[action,label,'bad'],['close','Отмена']]})
 }
 function dropAsk(){
   const layer=$('.overlay'),card=$('.overlay>.ask')
   if(!card||reduced())return
   const glow=(el,part)=>+getComputedStyle(el,part).opacity,veil=glow(layer,'::before'),shown=glow(card,'::before'),ghost=layer.cloneNode(false)
   ghost.classList.add('askOut');ghost.inert=true
   for(const key of $$('button',card))key.removeAttribute('data-action')
   ghost.append(card);layer.after(ghost)
   for(const el of [card,...card.children])for(const a of el.getAnimations())if(el!==card)a.cancel()
   const done=()=>ghost.remove()
   askGlow(card,shown,0,{fill:'forwards'})
   motion(ghost,[{opacity:veil},{opacity:0}],ASK.fade,{pseudoElement:'::before',easing:'linear',fill:'forwards'}).finished.then(done,done)
 }
