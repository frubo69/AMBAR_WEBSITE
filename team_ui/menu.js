 // ── меню сообщения ──
 // Удержанное сообщение поднимается само — тем же узлом, поверх всего остального (popover). Раньше поднималась копия: снимок
 // в ней первый кадр пустой, кружок стоял, а на место ложилось не совсем то, что поднялось. Места, сроки и пружины —
 // телеграма на айфоне, зазоры и краски сняты с двух его снимков.
 let menu=null                  // открытое меню: сообщение, его место и всё, что вокруг него
 let menuExit=''                // чем меню закрывают: от этого зависит, как сообщение вернётся
 const canHoist='popover' in HTMLElement.prototype

 // Пружины телеграма отрезками с обычными кривыми: такую ведёт сам айфон, 120 раз в секунду, даже когда страница занята.
 // Отрезок: в какой доле срока кончается, докуда к этому мигу дошло, кривая.
 const SPRINGS={
   lift:[[.5002,1.0212,[.234,.073,.308,1.063]],[1,1,[.24,.076,.303,1.074]]],
   pop:[[.3624,1.0652,[.25,.042,.4,1.039]],[.7248,.9957,[.25,.042,.4,1.039]],[1,1,[.247,0,.501,.84]]],
   hop:[[.2148,1.2079,[.275,.012,.507,1.02]],[.4295,.9568,[.275,.012,.507,1.02]],[.6443,1.009,[.275,.012,.507,1.02]],[1,1,[.363,.39,.206,1.662]]]
 }
 function spring(kind,pose){
   let offset=0,way=0
   const frames=SPRINGS[kind].map(([to,next,curve])=>{
     const frame={...pose(way),offset,easing:'cubic-bezier('+curve+')'}
     offset=to;way=next
     return frame
   })
   return [...frames,{...pose(1),offset:1}]
 }
 const bounce=(el,kind,ms,pose,extra)=>motion(el,spring(kind,pose),ms,{easing:'linear',...extra})
 const soft=(el,frames,ms=200,extra)=>motion(el,frames,ms,{easing:'ease-in-out',...extra})
 const CLEAR=[{opacity:0},{opacity:1}]

 // Где чему стоять: b — сообщение в чате, menu — размер меню, bar — ширина полосы реакций. Сообщение остаётся на месте, пока
 // под ним помещается меню, а над ним полоса. Не помещается — всё вместе у нижнего края и прокручивается: rest — сколько
 // спрятано сверху. born — круг, из которого полоса раскрывается, tail — середина её хвостика.
 function seatMenu({w,h,top,bottom,b,own,menu,bar}){
   const high=top+64,low=h-10-Math.min(20,bottom)
   const between=(from,x,to)=>Math.max(from,Math.min(to,x))
   let y=Math.max(b.top,high)
   y-=Math.max(0,y+b.height+8+menu.h-low)
   const x=Math.round(between(17,own?b.left-26:b.right+22-bar,w-bar-17))
   return {
     y,rest:Math.max(0,high-y),
     menu:{x:between(12,own?b.right-1-menu.w:b.left-4,w-menu.w-12),y:y+b.height+8},
     strip:{x,y:Math.round(Math.max(top+17,y-54)),
       born:between(0,(own?b.left-26:b.right-24)-x,bar-46),tail:between(23,(own?b.left-2:b.right+2)-x,bar-23)}
   }
 }

 function menuRows(m){
   const mine=m.author===me,mid=m.id,rows=[['respond','Reply','Ответить']]
   if(!m.folder&&(m.text||messageTranscript(m.file)))rows.push(['copy','Copy','Скопировать'])
   if(m.file)rows.push(['save','Download','Сохранить'])
   if(!m.folder&&mine&&m.text)rows.push(['edit','Pencil','Изменить'])
   rows.push(isPinned(mid)?['unpin','PinOff','Открепить']:['pin','Pin','Закрепить'])
   if(!m.folder)rows.push(['forward','Forward','Переслать'])
   rows.push(['delete','Trash2','Удалить'])
   rows.push(['pick','CircleCheck','Выбрать'])
   return rows.map(([act,ic,text])=>btn(act+':'+mid,text,icon(ic,20)+'<span>'+text+'</span>','mmRow mm-'+act)).join('')
 }
 const moodKey=(m,mood)=>btn('react:'+m.id+':'+mood,OWN.of(mood)?.name||mood,'<span>'+moodFace(mood)+'</span>','mmMood'+(isMine(m,mood)?' picked':''))
 // Полоса — стекло с хвостиком: капля вырастает из нижнего края, вторая рядом. Край у них общий, поэтому он отдельной линией.
 // У самого угла капля растёт уже из дуги, а не из прямой.
 function stripEdge(bar,t){
   const brim=(x,r)=>23+Math.sqrt(r*r-Math.max(23-x,x-bar+23,0)**2),nice=x=>Math.round(x*100)/100
   const draw=(r,x0,y0)=>{
     const p=(x,y)=>nice(x-x0)+' '+nice(y-y0),at=x=>p(x,brim(x,r))
     return {p,right:at(t+11),left:at(t-11),drop:'Q'+at(t+8.2)+' '+p(t+7.5,48.6)+'A8 8 0 0 1 '+p(t-7.5,48.6)+'Q'+at(t-8.2)+' '+at(t-11)}
   }
   const line=draw(22.6,0,0),glass=draw(23,t-12,40),atLeft=t-11<23,atRight=t+11>bar-23
   return {
     rim:'M23 .4H'+(bar-23)+'A22.6 22.6 0 0 1 '+(atRight?line.right:line.p(bar-23,45.6)+'L'+line.right)+line.drop+(atLeft?'':'H23')+'A22.6 22.6 0 0 1 23 .4Z',
     bump:'M'+glass.right+glass.drop+(atLeft?'A23 23 0 0 0 '+glass.p(23,46):'')+(atRight?'L'+glass.p(bar-23,46)+'A23 23 0 0 0 '+glass.right:'')+'Z'
   }
 }
 function stripHtml(m,bar,tail,own){
   const t=tail,side=own?-9:9,{rim,bump}=stripEdge(bar,t)
   return '<i class="mmDrop mmGlass" style="left:'+(t+side-4)+'px"></i><i class="mmBump mmGlass" style="left:'+(t-12)+'px;clip-path:path(\''+bump+'\')"></i>'+
     '<div class="mmWin"><div class="mmIn"><div class="mmSet"><i class="mmBar mmGlass"></i>'+topMoods().slice(0,7).map(mood=>moodKey(m,mood)).join('')+
     ib('palette','Ещё реакции','ChevronDown','mmMore',24)+'</div></div></div>'+
     '<svg class="mmRim" aria-hidden="true" width="'+bar+'" height="62" viewBox="0 0 '+bar+' 62"><path d="'+rim+'"/></svg>'
 }

 // Поднять узел: он остаётся в своей строке, а рисуется поверх всего, и строка держит его место. Цвет замирает: он зависит от
 // места в ленте, а сообщение сейчас не в ней.
 // Цвет пузырю даёт его место на экране, но вернувшемуся в ленту — только со следующего кадра: этот ставим сами.
 function tintNow(row){
   const feed=row.closest('.feed')
   if(feed?.parentElement.hasAttribute('data-wallpaper')&&CSS.supports('animation-timeline:view()'))primeTint(row,feed.getBoundingClientRect(),row.getBoundingClientRect())
 }
 function hoist(row,bub,box,y){
   const {color,backgroundColor:tone,overflow}=getComputedStyle(bub),pad=()=>parseFloat(getComputedStyle(row).paddingLeft)||0
   let dx=0,dy=0,isUp=false
   const lift={
     tone,
     up(box,left,top){
       const r=row.getBoundingClientRect()
       dx=box.left-r.left-pad();dy=box.top-r.top
       row.style.height=r.height+'px'
       bub.classList.add('mmUp')
       Object.assign(bub.style,{left:left+'px',top:top+'px',width:box.width+'px',color,backgroundColor:tone,overflow})
       bub.popover='manual';bub.showPopover()
       isUp=true
     },
     // Место в чате на сейчас: пока меню открыто, лента сдвигается, чужие строки уступают место кружкам, а клавиатура ещё в пути.
     slot(){
       const now=row.getBoundingClientRect(),aside=$('main')?.matches('.selecting')&&!row.matches('.self')
       return {left:now.left+dx+pad()+(aside?42:0),top:now.top+dy-(host.rise?.ahead?.()||0)}
     },
     down(){
       isUp=false
       if(bub.matches(':popover-open'))bub.hidePopover()
       bub.removeAttribute('popover')
       // Встаёт сразу: в чате сдвиг вбок плавный, и сообщение ещё 0,2 с подплывало бы к своему краю.
       bub.style.transition='none'
       bub.classList.remove('mmUp')
       for(const name of ['left','top','width','overflow','translate'])bub.style[name]=''
       // Удалённое уже не в своей строке, а рассыпается — и цвет ему задан там.
       if(row.contains(bub))bub.style.color=bub.style.backgroundColor=''
       row.style.height=''
       tintNow(row)
       void bub.offsetLeft
       bub.style.transition=''
     },
     home(){if(isUp){lift.down();ground([row])}}
   }
   aloft.add(row);lift.up(box,box.left,y)
   return lift
 }
 // Старый браузер поднять узел не умеет: там копия, кружок в ней — его последний кадр.
 function copyUp(row,bub,box,y,scene){
   const twin=bub.cloneNode(true),films=$$('video',twin),look=getComputedStyle(bub),base=scene.getBoundingClientRect()
   const drawn=$$('canvas',twin)
   $$('canvas',bub).forEach((pic,i)=>{if(pic.width)drawn[i].getContext('2d').drawImage(pic,0,0)})
   $$('video',bub).forEach((film,i)=>{
     const shot=document.createElement('canvas'),side=Math.min(film.videoWidth,film.videoHeight)
     shot.width=shot.height=side||1
     if(side)shot.getContext('2d').drawImage(film,(film.videoWidth-side)/2,(film.videoHeight-side)/2,side,side,0,0,side,side)
     films[i].replaceWith(shot)
   })
   for(const el of $$('[data-action]',twin))el.removeAttribute('data-action')
   twin.classList.add('mmUp','mmTwin')
   Object.assign(twin.style,{left:box.left-base.left+'px',top:y-base.top+'px',width:box.width+'px',color:look.color,backgroundColor:look.backgroundColor})
   scene.append(twin);row.classList.add('menuSource');aloft.add(row)
   return {twin,slot:()=>bub.getBoundingClientRect(),home(){twin.remove();row.classList.remove('menuSource');ground([row])}}
 }

 function options(mid,held=1,pid){
   const m=msg(mid),bub=$('.feed [data-mid="'+mid+'"] .bub')
   if(threadSearch.active()||modal||picking||busy||!bub||!m||m.deleted||rec?.active()||sending)return
   for(const old of $$('.msgMenu'))old.finish()
   gestures.reset();menuId=mid;paletteOpen=false;modal='options';haptic('medium')
   const own=m.author===me,row=bub.closest('.line'),area=openPart($('.feed')),typing=focusedNode()===$('.entry')
   const scene=document.createElement('section')
   scene.className='msgMenu'+(($('main').dataset.wallpaper||'').endsWith('-day')?' mmDay':'')
   for(const [name,value] of [['role','dialog'],['aria-modal','true'],['aria-label','Действия с сообщением']])scene.setAttribute(name,value)
   scene.innerHTML='<div class="mmVeil"></div><div class="mmRoll"><div class="mmPin"><div class="mmRows mmGlass"><i class="mmMark"></i>'+menuRows(m)+'</div></div><div class="mmLong"></div></div>'
   root.append(scene)
   const opt=$('.mmRows',scene),roll=$('.mmRoll',scene),frame=scene.getBoundingClientRect(),pads=getComputedStyle(scene)
   const box=bub.getBoundingClientRect()
   const slot=Math.min(36,Math.floor((frame.width-92)/8)),bar=8*slot+68
   const b={left:box.left-frame.left,right:box.right-frame.left,top:box.top-frame.top,height:box.height+hangOf(bub)}
   const plan={w:frame.width,h:frame.height,top:Math.max(8,parseFloat(pads.paddingTop)||0),bottom:parseFloat(pads.paddingBottom)||0,b,own,bar}
   const seat=seatMenu({...plan,menu:{w:opt.offsetWidth,h:opt.offsetHeight}})
   const lift=canHoist?hoist(row,bub,box,seat.y+frame.top):copyUp(row,bub,box,seat.y+frame.top,scene)
   const strip=document.createElement('div')
   strip.className='mmStrip'+(own?' own':'')
   strip.innerHTML=stripHtml(m,bar,seat.strip.tail,own)
   Object.assign(strip.style,{left:seat.strip.x+(canHoist?frame.left:0)+'px',top:seat.strip.y+(canHoist?frame.top:0)+'px',width:bar+'px'})
   strip.style.setProperty('--slot',slot+'px')
   scene.append(strip)
   if(canHoist){strip.popover='manual';strip.showPopover()}
   Object.assign(opt.style,{left:seat.menu.x+'px',top:seat.menu.y+'px'})
   const mine=menu={mid,own,row,lift,seat,plan,scene,opt,strip,typing,body:lift.twin||bub,height:b.height}
   // Убрать всё сразу: раздел закрывают или открывают другое меню.
   scene.finish=()=>{
     if(!scene.isConnected)return
     if(menu===mine)menu=null
     for(const a of mine.body.getAnimations())a.cancel()
     lift.home();scene.remove()
   }
   rollMenu(roll);wireMenu(mine)
   openMenu(mine,b,{top:area.top-frame.top,bottom:area.bottom-frame.top},held)
   if(pid!==undefined){host.rise?.grab?.();followFinger(pid)}
   // Фокус забираем, когда меню уже раскрывается: клавиатура иначе увозила чат раньше его первого кадра.
   afterSeen(()=>setTimeout(()=>{if(!destroyed&&menu===mine)$('.mmRow',scene).focus({preventScroll:true})},typing?80:0))
 }
 // Чат под меню остаётся как был: лист и так закрывает его целиком, а «заморозить» (inert) — значит пересчитать все его строки,
 // и меню замирало бы на ходу. Поэтому и клавиша Tab ходит только по самому меню.
 function wireMenu(it,isOn=()=>menu===it){
   const {scene}=it
   scene.addEventListener('pointerdown',e=>{if(isOn()&&e.isPrimary&&e.pointerType!=='mouse'&&e.target.closest('.mmRows'))followFinger(e.pointerId,e,it,isOn)})
   scene.addEventListener('click',e=>{if(!isOn()){e.stopPropagation();e.preventDefault()}},{capture:true})
   scene.addEventListener('keydown',e=>{
     const step={Tab:e.shiftKey?-1:1,ArrowDown:1,ArrowUp:-1}[e.key]
     if(!step)return
     const keys=$$('button',scene).filter(el=>el.offsetWidth&&!el.closest('[inert]'))
     e.preventDefault()
     keys.at((keys.indexOf(focusedNode())+step)%keys.length)?.focus({preventScroll:true})
   })
 }
 // Длинное сообщение с меню не помещается: прокрутку ведёт пустой лист под ними, а они сдвигаются на столько же.
 function rollMenu(roll){
   const it=menu,{rest}=it.seat
   if(!rest)return
   it.scene.classList.add('long')
   $('.mmLong',roll).style.height='calc(100% + '+rest+'px)'
   roll.scrollTop=rest
   roll.onscroll=()=>{
     if(menu!==it)return
     const by=paletteOpen?0:rest-roll.scrollTop
     it.body.style.translate=it.opt.style.translate='0 '+by+'px'
     it.strip.classList.toggle('over',roll.scrollTop>=10)
   }
   it.strip.classList.add('over')
 }
 const cut=(up,low)=>'inset('+up+'px -60px '+low+'px)'
 // Всё трогается одним кадром и одной пружиной: сообщение едет на своё место, меню вырастает из его нижнего края — там, где он
 // был в чате, полоса раскрывается из круга у его угла.
 function openMenu({body,opt,strip,seat,scene},b,area,held){
   const from=b.top-seat.y,born=b.top+b.height-seat.menu.y-opt.offsetHeight/2
   soft($('.mmVeil',scene),CLEAR)
   if(Math.abs(from)>.5)bounce(body,'lift',420,p=>({transform:'translateY('+from*(1-p)+'px)'}))
   if(held<1)motion(body,[{scale:held},{scale:1}],200,{easing:'ease-out'})
   // Что было под шапкой или под полем, открывается краем: само сообщение уже над ними.
   const up=Math.max(0,area.top-b.top),low=Math.max(0,b.top+b.height-area.bottom)
   if(up||low)soft(body,[{clipPath:cut(up,low)},{clipPath:cut(-60,-60)}])
   bounce(opt,'lift',420,p=>({transform:'translateY('+born*(1-p)+'px) scale('+(.01+.99*p)+')'}))
   soft(opt,CLEAR,50)
   if(Math.abs(from)>.5)bounce(strip,'lift',420,p=>({transform:'translateY('+from*(1-p)+'px)'}))
   unfold(strip,seat.strip.born)
 }
 // Полоса — окно над уже стоящими реакциями: оно раскрывается из круга, а они выскакивают волной от него в обе стороны.
 function unfold(strip,born){
   const wide=strip.offsetWidth,slide=(el,x)=>bounce($(el,strip),'lift',500,p=>({transform:'translateX('+x*(1-p)+'px)'}),{delay:110,fill:'backwards'})
   const open=slide('.mmWin',born);slide('.mmIn',46-wide);slide('.mmSet',wide-46-born)
   const free=()=>strip.classList.add('free')
   open?open.finished.then(free,()=>{}):free()
   soft($('.mmBar',strip),CLEAR)
   soft($('.mmRim',strip),CLEAR,200,{delay:230,fill:'backwards'})
   for(const el of $$('.mmBump,.mmDrop',strip))bounce(el,'pop',400,p=>({transform:'scale('+(.06+.94*p)+')'}))
   for(const key of $$('.mmSet>button',strip)){
     const more=key.matches('.mmMore'),delay=10+300*Math.abs(key.offsetLeft+key.offsetWidth/2-born)/wide
     if(more){bounce(key,'pop',400,p=>({transform:'scale('+(.01+.99*p)+')'}),{delay,fill:'backwards'});continue}
     motion(key,[{opacity:0},{opacity:0}],delay,{easing:'linear'})
     bounce(key,'hop',850,p=>({transform:'scale('+(.25+.75*p)+')'}),{delay:delay+100,fill:'backwards'})
   }
 }

 // Нажатие браузер пришлёт и сам, вдогонку, даже если палец с кнопки увели: оно лишнее. Меню или вопроса к этому времени уже
 // может не быть — и досталось бы оно тому, что под ними. Новое касание — уже не вдогонку.
 function dropClick(){
   const late=e=>{if(e.detail){e.preventDefault();e.stopPropagation()}}
   const done=()=>{window.removeEventListener('click',late,true);window.removeEventListener('pointerdown',done,true)}
   window.addEventListener('click',late,true);window.addEventListener('pointerdown',done,true);setTimeout(done,400)
 }
 // Палец, которым удержали сообщение, ведут дальше, не отпуская: строки и реакции под ним подсвечиваются, отпустили — сработало.
 // Так же — новый палец на списке.
 function followFinger(pid,down,it=menu,isOn=()=>menu===it){
   const plate=$('.mmMark',it.scene),held=!down
   let on=null,y0=null
   const spots=()=>[...$$('.mmRow:not(.mmOld>*)',it.opt),...held?$$('.mmSet>button',it.strip):[]]
   const under=(x,y)=>spots().find(el=>{
     const r=el.getBoundingClientRect(),more=el.matches('.mmRow')?0:12
     return x>=r.left&&x<=r.right&&y>=r.top-more&&y<=r.bottom+more
   })||null
   function light(el,isEnd){
     if(el===on)return
     const was=on;on=el
     if(!isEnd&&(held||was))haptic()
     const row=el?.matches('.mmRow')?el:null,shown=was?.matches('.mmRow')
     if(row){
       if(!shown){plate.style.transition='opacity .2s ease-in-out';plate.style.translate='0 '+row.offsetTop+'px';void plate.offsetTop;plate.style.transition=''}
       plate.style.translate='0 '+row.offsetTop+'px'
     }
     plate.style.opacity=row?1:0
     for(const key of $$('.mmSet>button',it.strip))key.classList.toggle('on',key===el)
     it.strip.classList.toggle('choosing',!!el&&!row)
   }
   function move(e){
     if(e.pointerId!==pid)return
     if(!isOn())return stop()
     if(held){y0??=e.clientY;if(!on&&Math.abs(e.clientY-y0)<=4)return}
     light(under(e.clientX,e.clientY))
   }
   function end(e){
     if(e.pointerId!==pid)return
     stop()
     const el=e.type==='pointerup'&&isOn()?on:null
     light(null,true)
     dropClick()
     el?.click()
   }
   const calls=[['pointermove',move],['pointerup',end],['pointercancel',end]]
   const stop=()=>{for(const [name,fn] of calls)window.removeEventListener(name,fn,true)}
   for(const [name,fn] of calls)window.addEventListener(name,fn,true)
   if(down)light(under(down.clientX,down.clientY))
 }
 // Строки сменяются в том же меню: прежние уезжают влево, новые въезжают справа, а стекло, сообщение и полоса доезжают до мест,
 // какие им положены при новой высоте меню.
 function swapRows(html){
   const it=menu,{opt,strip,body,seat,plan}=it,was={w:opt.offsetWidth,h:opt.offsetHeight}
   const old=document.createElement('div'),fresh=document.createElement('div')
   old.className='mmOld';old.inert=true;old.style.width=was.w+'px'
   old.append(...$$('.mmRow',opt))
   for(const el of old.children)el.removeAttribute('data-action')
   fresh.innerHTML=html
   opt.append(old,fresh);opt.classList.add('swapping')
   const now={w:opt.offsetWidth,h:opt.offsetHeight},next=seat.rest?{...seat,menu:{...seat.menu,x:seat.menu.x+(it.own?was.w-now.w:0)}}:seatMenu({...plan,menu:now})
   const ride=(el,x,y)=>{if(x||y)motion(el,[{transform:'translate('+x+'px,'+y+'px)'},{transform:'none'}],300,{easing:CALM})}
   const put=(el,by,left)=>{el.style.top=parseFloat(el.style.top)+by+'px';if(left!==undefined)el.style.left=left+'px'}
   const bodyBy=next.y-seat.y,stripBy=next.strip.y-seat.strip.y
   put(body,bodyBy);ride(body,0,-bodyBy)
   put(strip,stripBy);ride(strip,0,-stripBy)
   put(opt,next.menu.y-seat.menu.y,next.menu.x);ride(opt,seat.menu.x-next.menu.x,seat.menu.y-next.menu.y)
   it.seat=next
   const run=motion(opt,[{width:was.w+'px',height:was.h+'px'},{width:now.w+'px',height:now.h+'px'}],300,{easing:CALM})
   motion(old,[{transform:'none'},{transform:'translateX('+-now.w+'px)'}],300,{easing:CALM,fill:'forwards'})
   motion(fresh,[{transform:'translateX('+now.w+'px)'},{transform:'none'}],300,{easing:CALM})
   const done=()=>{old.remove();opt.classList.remove('swapping')}
   run?run.finished.then(done,done):done()
   $('.mmRow',fresh).focus({preventScroll:true})
 }
 // Мимо меню — закрыть. Нажатие на само сообщение и между реакциями не закрывает.
 function offMenu(e){
   if(!menu||!e.target.closest('.msgMenu')||e.target.closest('.mmStrip'))return false
   const r=menu.body.getBoundingClientRect()
   return !(e.clientX>=r.left&&e.clientX<=r.right&&e.clientY>=r.top&&e.clientY<=r.bottom)
 }
 // То же меню у ряда в карточке человека: файл, запись, ссылка (shelf.js). Поднимается копия ряда — он прост, в нём нечему
 // мигнуть; сам он ждёт на месте невидимым.
 function rowMenu(row,rows,pick,held=1,pid){
   const page=row.closest('.profileScreen'),base=page.getBoundingClientRect(),box=row.getBoundingClientRect()
   haptic('medium')
   const scene=document.createElement('section')
   scene.className='msgMenu rowMenu'
   for(const [name,value] of [['role','dialog'],['aria-modal','true'],['aria-label','Действия']])scene.setAttribute(name,value)
   scene.innerHTML='<div class="mmVeil"></div><div class="mmRows mmGlass"><i class="mmMark"></i>'+rows.map(([act,ic,text])=>
     '<button type="button" class="cursor-interaction mmRow mm-'+act+'" data-row="'+act+'">'+icon(ic,20)+'<span>'+text+'</span></button>').join('')+'</div>'
   page.append(scene)
   const twin=row.cloneNode(true),opt=$('.mmRows',scene),pads=getComputedStyle(scene),pad=side=>parseFloat(pads['padding'+side])||0
   for(const el of [twin,...$$('[data-shared]',twin)])for(const name of ['data-shared','href','aria-pressed'])if(name!=='aria-pressed'||el!==twin)el.removeAttribute(name)
   twin.classList.add('rowUp');twin.inert=true
   const top=box.top-base.top,tall=box.height,low=base.height-10-Math.min(20,pad('Bottom'))
   const y=Math.max(pad('Top')+8,Math.min(top,low-opt.offsetHeight-8-tall)),from=top-y
   Object.assign(twin.style,{left:box.left-base.left+'px',top:y+'px',width:box.width+'px',height:tall+'px'})
   Object.assign(opt.style,{left:box.right-base.left-7-opt.offsetWidth+'px',top:y+tall+8+'px'})
   scene.append(twin);row.style.visibility='hidden'
   const it={scene,opt,strip:document.createElement('i'),isOpen:true,shut}
   // Меню вырастает из нижнего края ряда и туда же уходит.
   const edge=()=>-8-opt.offsetHeight/2
   function shut(act){
     if(!it.isOpen)return
     it.isOpen=false
     const end=()=>{scene.remove();row.style.visibility='';if(act!=='find')row.focus({preventScroll:true})}
     if(act==='find'){end();return pick(act)}
     if(act)pick(act)
     if(reduced()||!row.isConnected)return end()
     const by=row.getBoundingClientRect().top-twin.getBoundingClientRect().top,now=getComputedStyle(opt)
     scene.classList.add('away')
     const all=[soft($('.mmVeil',scene),[{opacity:getComputedStyle($('.mmVeil',scene)).opacity},{opacity:0}],200,{fill:'forwards'}),
       soft(opt,[{opacity:now.opacity,transform:now.transform},{opacity:0,transform:'translateY('+(by+edge())+'px) scale(.01)'}],200,{fill:'forwards'}),
       soft(twin,[{transform:getComputedStyle(twin).transform,borderRadius:'22px'},{transform:'translateY('+by+'px)',borderRadius:0}],200,{fill:'forwards'})]
     Promise.allSettled(all.map(a=>a.finished)).then(end)
   }
   wireMenu(it,()=>it.isOpen)
   scene.addEventListener('click',e=>{e.stopPropagation();shut(e.target.closest('[data-row]')?.dataset.row)})
   scene.addEventListener('keydown',e=>{if(e.key==='Escape'){e.stopPropagation();shut()}})
   soft($('.mmVeil',scene),CLEAR)
   if(Math.abs(from)>.5)bounce(twin,'lift',420,p=>({transform:'translateY('+from*(1-p)+'px)'}))
   if(held<1)motion(twin,[{scale:held},{scale:1}],200,{easing:'ease-out'})
   soft(twin,[{borderRadius:0},{borderRadius:'22px'}])
   bounce(opt,'lift',420,p=>({transform:'translateY('+(from+edge())*(1-p)+'px) scale('+(.01+.99*p)+')'}))
   soft(opt,CLEAR,50)
   if(pid!==undefined){host.rise?.grab?.();followFinger(pid,undefined,it,()=>it.isOpen)}
   afterSeen(()=>{if(it.isOpen)$('.mmRow',scene).focus({preventScroll:true})})
   return it
 }
 // «Ещё реакции». Полоса становится листом: верх уходит вверх — там наборы и поиск, низ вниз, а ряд, на который смотрели, стоит
 // на месте. Остальные выскакивают вслед за краем, хвостик остаётся у нижнего края, сообщение отъезжает под лист, меню тает.
 // Что внутри листа — в moods.js.
 const PALETTE={ms:400,top:96,most:300,least:210}
 function growStrip(){
   if(!menu||paletteOpen)return
   paletteOpen=true
   const it=menu,{strip,opt,body,seat,plan,scene,mid}=it,{ms,top,most,least}=PALETTE,roll=$('.mmRoll',scene)
   // Верх листа упёрся в край экрана — вниз съезжает и ряд.
   const drop=Math.max(0,plan.top+11-(seat.strip.y-top)),head=seat.strip.y-top+drop
   const tall=Math.max(least,Math.min(most,plan.h-Math.max(8,plan.bottom)-head)),low=tall-top-46
   const sheet=document.createElement('div'),more=$('.mmMore',strip),rim=$('.mmRim',strip),foot=rim.cloneNode(true),sides=document.createElement('i')
   sheet.className='mmSheet'
   sheet.innerHTML='<div class="mmCutUp"><div class="mmCutLow"><div class="mmPane"><i class="mmBar mmGlass"></i>'+boardHtml()+'</div></div></div>'
   more.removeAttribute('data-action');more.inert=true
   $('.mmPane',sheet).append(more);$('.mmWin',strip).replaceWith(sheet)
   rim.classList.add('up');foot.classList.add('low');sides.className='mmSides';rim.after(sides,foot)
   for(const [name,value] of [['--up',top],['--low',low],['--tall',tall]])strip.style.setProperty(name,value+'px')
   // Клавиатура поиска поднимет лист над собой.
   const y=parseFloat(strip.style.top)+drop
   strip.style.top='min('+y+'px,calc(var(--vo,0px) + var(--vh,100%) - var(--kb,0px) - '+(tall-top+8)+'px))'
   strip.classList.remove('over');strip.classList.add('grown');roll.onscroll=null;roll.style.overflow='hidden'
   const go=(el,from,to)=>motion(el,[{translate:'0 '+from+'px'},{translate:'0 '+to+'px'}],ms,{easing:CALM})
   if(drop)motion(strip,[{transform:'translateY('+-drop+'px)'},{transform:'none'}],ms,{easing:CALM})
   // Два окна, одно в другом: верхнее ведёт верхний край, нижнее — нижний, а лист внутри стоит.
   go($('.mmCutUp',sheet),top,0);go($('.mmCutLow',sheet),-top-low,0);go($('.mmPane',sheet),low,0)
   go(rim,0,-top);for(const el of [foot,...$$('.mmBump,.mmDrop',strip)])go(el,0,low)
   motion(sides,[{transform:'scaleY(0)'},{transform:'none'}],ms,{easing:CALM})
   const away=motion(more,[{opacity:1,transform:'none'},{opacity:0,transform:'scale(.01)'}],200,{easing:'ease-in-out',fill:'forwards'}),gone=()=>more.remove()
   away?away.finished.then(gone,gone):gone()
   const now=body.getBoundingClientRect().top,was=parseFloat((body.style.translate||'0 0').split(' ')[1])||0
   const by=scene.getBoundingClientRect().top+head+tall+8-now
   body.style.translate='0 '+(was+by)+'px';go(body,was,was+by)
   motion(opt,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY('+by+'px)'}],ms,{easing:CALM,fill:'forwards'})
   opt.style.visibility=reduced()?'hidden':'';opt.inert=true       // меню уже не нажать: от него остаётся только место
   const board=$('.mmBoard',sheet),grid=it.grid=moodGrid(board,msg(mid),{wide:plan.bar,tall,slot:parseFloat(strip.style.getPropertyValue('--slot'))})
   grid.show(moodSets(),'grow');wireBoard(board,grid)
   $('.mmKey',board).focus({preventScroll:true})
 }

 // Закрыть. Обычно сообщение возвращается за 0,2 с, тем временем меню стягивается к его краю, а фон проясняется. «Ответить»,
 // «Изменить» и «Выбрать» меняют сам чат: сообщение ждёт десятую долю секунды и едет вместе с ним. «Переслать» открывает своё
 // окно: сообщение сразу на месте. Удалённое провожает pick.js.
 const clearing=fn=>afterSeen(()=>setTimeout(fn,34))
 const EXITS={respond:'ride',edit:'ride',pick:'ride',forward:'drop'}
 function shutMenu(){
   const it=menu,how=EXITS[menuExit]||menuExit
   menu=null;menuExit=''
   if(!it)return
   const {scene,opt,strip,body,lift,row}=it,isGrown=strip.matches('.grown')
   scene.classList.add('away')
   if(isGrown){strip.style.top=getComputedStyle(strip).top;$('.mmField input',strip).blur()}
   if(reduced()||destroyed||!row.isConnected)return scene.finish()
   const now=body.getBoundingClientRect(),to=lift.slot(),dx=to.left-now.left,dy=to.top-now.top
   const pose=el=>{const {opacity,transform}=getComputedStyle(el);return {opacity,transform}}
   const fades=[$('.mmVeil',scene),...$$('.mmBar,.mmRim,.mmSides,.mmBump,.mmDrop,'+(isGrown?'.mmBoard':'.mmSet>button'),strip)].map(el=>[el,pose(el)])
   const list=pose(opt),seated=opt.getBoundingClientRect(),shift=to.top+it.height-(seated.top+seated.height/2)
   const long=how==='react'?250:200
   const all=fades.map(([el,from])=>soft(el,[from,{...from,opacity:0}],200,{fill:'forwards'}))
   all.push(soft(strip,[{transform:getComputedStyle(strip).transform},{transform:'translateY('+dy+'px)'}],200,{fill:'forwards'}),
     soft(opt,[list,{opacity:0,transform:'translateY('+shift+'px) scale(.01)'}],long,{fill:'forwards'}))
   // Погасло — убираем. По часам нельзя: начало ждёт своего кадра, и на занятом телефоне меню пропадало бы на полпути.
   Promise.allSettled(all.map(a=>a.finished)).then(()=>{
     strip.remove()
     if(how==='drop')scene.remove()
     else for(const el of scene.children)if(el!==body&&!el.matches('.mmPrint'))el.style.display='none'
   })
   if(how==='erase')return
   // Клавиатуру убирало меню — оно её и возвращает.
   if(it.typing&&(!how||how==='react'))$('.entry')?.focus({preventScroll:true})
   // Сразу на месте, но не раньше, чем фон начал проясняться: иначе пару кадров его нет нигде.
   if(how==='drop')return clearing(()=>{lift.home();if(Math.abs(dx)+Math.abs(dy)>1)motion(body,CLEAR,120,{easing:'ease-out'})})
   flyHome(it,now,{x:dx,y:dy},how==='ride'?{ms:400,delay:100,easing:'cubic-bezier(.38,.7,.125,1)'}:{ms:long,delay:0,easing:'ease-in-out'},scene.finish)
 }
 // Удалённое летит домой снимком — строки его в ленте уже нет, — а там снимок сменяется пылью (dust.js).
 function farewell(it){
   const {scene,body,lift,row}=it,now=body.getBoundingClientRect(),home=lift.slot(),x=home.left-now.left,y=home.top-now.top
   return {row,body,x,y,clear:scene.finish,
     fly(item){
       const {sheet,box}=item||{},base=scene.getBoundingClientRect()
       if(sheet){
         sheet.className='mmPrint'
         Object.assign(sheet.style,{left:box.left-base.left+'px',top:box.top-base.top+'px',width:box.width+'px',height:box.height+'px'})
         scene.append(sheet)
       }
       lift.home()
       return motion(sheet||$('.mmVeil',scene),sheet?[{transform:'none'},{transform:'translate('+x+'px,'+y+'px)'}]:[{},{}],200,{easing:'ease-in-out',fill:'forwards'}).finished.catch(()=>{})
     }}
 }
 // Полёт на место. Пока сообщение летит, место может сдвинуться — поднялась клавиатура, пришло новое: разницу добираем за
 // остаток пути. Чат под ним тронули пальцем — садимся сразу.
 function flyHome({body,lift,row},now,aim,{ms,delay,easing},done){
   for(const a of body.getAnimations())a.cancel()
   Object.assign(body.style,{left:now.left+'px',top:now.top+'px',translate:'none'})
   const way=({x,y})=>[{transform:'none'},{transform:'translate('+x+'px,'+y+'px)'}]
   const flight=motion(body,way(aim),ms,{delay,easing,fill:'both'})
   let off={x:0,y:0},nudge=null,isOver=false
   const end=()=>{if(isOver)return;isOver=true;done()}
   flight.finished.then(end,end)
   const watch=()=>{
     if(isOver)return
     if(!row.isConnected)return end()
     const to=lift.slot(),x=to.left-now.left-aim.x,y=to.top-now.top-aim.y
     if(Math.abs(x-off.x)+Math.abs(y-off.y)>.5){
       if(!nudge&&(flight.currentTime||0)<=delay){                   // ещё не тронулось — просто другая цель
         aim={x:aim.x+x,y:aim.y+y}
         flight.effect.setKeyframes(way(aim))
       }else{
         const from=nudge?getComputedStyle(body).translate:'0px 0px',rest=Math.max(50,ms+delay-(flight.currentTime||0))
         off={x,y};nudge?.cancel()
         nudge=body.animate([{translate:from},{translate:x+'px '+y+'px'}],{duration:rest,easing:'ease-in-out',fill:'both'})
       }
     }
     requestAnimationFrame(watch)
   }
   requestAnimationFrame(watch)
 }
