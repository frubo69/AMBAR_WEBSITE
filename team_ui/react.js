 // ── реакции ──
 // Ответа сервера не ждём: реакция встаёт сразу. Сообщение подрастает вверх — нижний край и всё, что ниже, стоит, — а сама она
 // прилетает из меню или вспыхивает на месте. Строка остаётся тем же узлом, меняется в ней только ряд реакций и время. Размеры,
 // сроки и кривые — телеграма на айфоне.
 const CALM='cubic-bezier(.38,.7,.125,1)'
 const wishes=new Map()        // моё нажатие, пока сервер его не подтвердил
 const moodLog=new Map()       // кто что поставил: на экране сейчас и до того
 const moodFelt=new Map()      // когда чужая реакция на моём сообщении вспыхивала в последний раз
 let moodCue=null              // что за реакцию ставят прямо сейчас и откуда она летит
 let moodStage=[]              // что ещё движется от прошлой

 function moodsOf(m){
   const list=new Map(Object.entries(m.reactions||{}).filter(([,ids])=>ids.length))
   for(const w of wishes.values()){
     if(w.mid!==m.id||w.rid!==id)continue
     const ids=(list.get(w.emoji)||[]).filter(uid=>uid!==me)
     if(w.on)ids.push(me)
     ids.length?list.set(w.emoji,ids):list.delete(w.emoji)
   }
   // Своя порядка не меняет: иначе плашки прыгали бы от каждого нажатия.
   const others=ids=>ids.filter(uid=>uid!==me).length
   return [...list].sort(([,a],[,b])=>others(b)-others(a)||b.includes(me)-a.includes(me))
 }
 const isMine=(m,emoji)=>moodsOf(m).some(([mood,ids])=>mood===emoji&&ids.includes(me))
 function reactionRow(m){
   if(m.deleted)return ''
   const list=moodsOf(m)
   if(list.length||moodLog.has(m.id))moodLog.set(m.id,{now:list,was:moodLog.get(m.id)?.now||[]})
   // Лица вместо числа — в личном чате всегда, в группе — пока на сообщении не больше трёх реакций.
   const few=!group(room())||list.reduce((n,[,ids])=>n+ids.length,0)<=3
   return list.map(([emoji,ids])=>{
     const mine=ids.includes(me),who=[...ids].sort((a,b)=>(b===me)-(a===me))
     const faces=few?who.map(uid=>ava(get(uid),24)).join(''):'<b><i>'+ids.length+'</i></b>'
     const people=few?who.map(uid=>uid===me?'Вы':get(uid).name).join(', '):String(ids.length)
     return btn('react:'+m.id+':'+emoji,OWN.of(emoji)?.name||emoji,'<i class="rePlate"></i><span class="reactionIcon">'+moodFace(emoji)+'</span>'+faces,
       'react'+(mine?' mine':''),'aria-pressed="'+mine+'" aria-description="'+esc(people)+'"')
   }).join('')
 }

 // ── моё нажатие ──
 function wish(m,emoji,on){
   const key=id+' '+m.id+' '+emoji
   let w=wishes.get(key)
   if(!w)wishes.set(key,w={key,rid:id,mid:m.id,emoji,sent:!on})
   w.on=on;w.seen=undefined
   if(!w.busy)tellMood(w)
 }
 // Нажали дважды подряд — серверу уходит по очереди, последним то, что на экране.
 async function tellMood(w){
   w.busy=true
   try{
     while(w.sent!==w.on){
       const on=w.on
       await service.act({op:'react',room:w.rid,id:w.mid,emoji:w.emoji,active:on})
       if(destroyed)return
       w.sent=on
     }
     w.seen=sequence;pendingSync=true
   }catch(error){
     if(destroyed)return
     wishes.delete(w.key)
     if(w.rid===id)paint()
     haptic('error');fail(error)
   }finally{w.busy=false;syncPending()}
 }
 // Снимок, начатый после ответа сервера, реакцию уже знает.
 function settleMoods(state,seq){
   for(const [key,w] of wishes)if(w.seen!==undefined&&seq>w.seen||!state.rooms.some(r=>r.id===w.rid))wishes.delete(key)
 }
 const rowOf=mid=>$('.feed [data-mid="'+mid+'"]')||$('.feed [data-img="'+mid+'"]')?.closest('.line')
 // key — реакция в меню, на которую нажали; без неё реакция ставится прямо на сообщении: двойным нажатием или по плашке.
 function mood(mid,emoji,key){
   const m=msg(mid),it=menu
   if(!m||m.deleted||!rowOf(mid)){if(it)closeOverlay();return}
   if(!isMine(m,emoji))learnMood(emoji)
   const on=!isMine(m,emoji),lift=it?.lift.up&&!reduced()&&it.row.isConnected?it.lift:null
   const cue={mid,emoji,on,held:lift&&it,from:on&&key&&lift?$('span',key)?.getBoundingClientRect():null}
   if(on&&!cue.from)haptic()
   const drawn=lift&&it.body.getBoundingClientRect()
   if(lift){for(const a of it.body.getAnimations())a.cancel();lift.down()}
   moodCue=cue
   wish(m,emoji,on);paint()
   moodCue=null
   if(lift){
     const bub=it.body,box=cue.box||bub.getBoundingClientRect()
     lift.up(box,drawn.left,drawn.top)
     it.height=box.height+hangOf(bub)
   }
   if(it){menuExit='react';closeOverlay()}
   if(cue.from&&cue.spot){it.grid?it.grid.hide(emoji):key.style.visibility='hidden';flyMood(cue)}
 }
 function heart(mid){
   const m=msg(mid)
   if(threadSearch.active()||!m||m.deleted||picking||rec?.active()||busy||sending||modal)return
   mood(mid,'❤️')
 }

 // ── строка на месте ──
 // Что в строке не зависит от реакций и времени: если это прежнее, строку не пересобираем.
 const moodPart=/<div class="messageMeta[^]*?<\/time><\/div>|<div class="messageMeta out[^]*?<\/button><\/div><\/div>|<time>[^]*?<\/time>| moodOut(?=[ "])| isFresh(?=")/g
 const bareRow=html=>html.replace(moodPart,'')
 const moodHtml=html=>(html.match(/data-action="react:[^"]*"|aria-description="[^"]*"/g)||[]).join()
 const hangOf=bub=>bub.matches('.moodOut')?parseFloat(getComputedStyle(bub).getPropertyValue('--hang'))||34:0
 function retouch(row,html){
   const sheet=document.createElement('div')
   sheet.innerHTML=html
   const bub=$('.bub',row),fresh=$('.bub',sheet),time=$('time',row),stamp=$('time',sheet),want=$('.messageMeta',sheet)
   const tail=$(':scope>.bubbleActions',bub),put=(box,el,before)=>{if(el.parentElement!==box||el.nextElementSibling!==before)box.insertBefore(el,before)}
   let meta=$('.messageMeta',bub)
   if(time.innerHTML!==stamp.innerHTML)time.innerHTML=stamp.innerHTML
   if(want&&!meta){meta=want.cloneNode(false);meta.append($('.reactions',want).cloneNode(false))}
   if(want){
     meta.className=want.className
     put(bub,meta,tail)
     const box=$('.reactions',meta),old=new Map([...box.children].map(el=>[el.dataset.action,el]))
     let at=box.firstElementChild
     for(const el of [...$('.reactions',want).children]){
       const was=old.get(el.dataset.action)
       old.delete(el.dataset.action)
       if(was)remake(was,el)
       if(was&&was===at)at=at.nextElementSibling
       else box.insertBefore(was||el,at)
     }
     for(const el of old.values())el.remove()
   }
   if(stamp.parentElement===want)put(meta,time,null)
   else if(stamp.parentElement===fresh)put(bub,time,want?meta:tail)
   else put($('.fileDetails',row),time,null)
   if(!want)meta?.remove()
   for(const look of ['moodOut','isFresh'])bub.classList.toggle(look,fresh.matches('.'+look))
   hang(bub)
   row._html=html
 }
 // Реакции под снимком и под кружком висят ниже самого пузыря: место под них — его нижнее поле.
 function hang(bub){
   const meta=bub.matches('.moodOut')&&$('.messageMeta',bub)
   if(meta&&$('.reactions',meta).children.length>2)bub.style.setProperty('--hang',meta.offsetHeight+4+'px')
   else bub.style.removeProperty('--hang')
 }
 // Та же плашка: лица приходят и уходят по одному, число перекатывается.
 function remake(pill,next){
   if(pill.outerHTML===next.outerHTML)return
   for(const name of ['aria-pressed','aria-description'])pill.setAttribute(name,next.getAttribute(name))
   pill.classList.toggle('mine',next.matches('.mine'))
   const count=$('b',pill),number=$('b',next)
   if(count&&number)return roll(count,number.textContent)
   const old=$$('.ava',pill),seats=old.map(el=>[el.outerHTML,el])
   if(number){
     for(const el of old)el.remove()
     pill.append(number);motion(number,CLEAR,200,{easing:'ease-out'})
     return
   }
   count?.remove()
   $$('.ava',next).forEach((el,i)=>{
     const k=seats.findIndex(([html])=>html===el.outerHTML)
     if(k<0){
       pill.append(el)
       motion(el,CLEAR,200,{easing:'ease-in-out'});bounce(el,'pop',500,p=>({scale:.1+.9*p}))
     }else{
       const face=seats[k][1],by=(old.indexOf(face)-i)*14
       seats.splice(k,1);pill.append(face)
       if(by)motion(face,[{translate:by+'px 0px'},{translate:'0px 0px'}],400,{easing:CALM})
     }
   })
   for(const [,face] of seats){
     Object.assign(face.style,{position:'absolute',left:35+14*old.indexOf(face)+'px',top:'3px',margin:0})
     pill.append(face)
     const gone=motion(face,[{opacity:1,scale:1},{opacity:0,scale:.1}],200,{easing:'ease-in-out',fill:'both'})
     gone?gone.finished.then(()=>face.remove(),()=>face.remove()):face.remove()
   }
 }
 function roll(count,text){
   const old=count.lastElementChild,fresh=document.createElement('i')
   if(old.textContent===text)return
   const way=+text>+old.textContent?12:-12
   fresh.textContent=text;count.append(fresh);old.style.position='absolute'
   motion(fresh,[{opacity:0,translate:'0px '+way+'px'},{opacity:1,translate:'0px 0px'}],150,{easing:'ease-in-out'})
   const gone=motion(old,[{opacity:1,translate:'0px 0px'},{opacity:0,translate:'0px '+-way+'px'}],150,{easing:'ease-in-out',fill:'both'})
   gone?gone.finished.then(()=>old.remove(),()=>old.remove()):old.remove()
 }

 // ── лента расступается ──
 const still=(x,y)=>x+'px '+y+'px'
 // Пузырь растёт окнами: каждое со своим скруглённым углом, внутри него следующее. Двигаются они, а не меняют размер, поэтому
 // края идут вровень с соседними строками, как бы занята ни была страница.
 const boxOf=bub=>{
   const skin=$(':scope>.reSkin',bub),box=bub.getBoundingClientRect()
   if(!skin)return box
   const base=skin.getBoundingClientRect(),edge=skin.lastPane.getBoundingClientRect(),own=skin.dataset.own
   const left=own?edge.left:base.left,right=own?base.right:edge.right
   return {left,right,top:edge.top,bottom:base.bottom,width:right-left,height:base.bottom-edge.top}
 }
 function partsOf(row){
   const bub=$('.bub',row),meta=$('.messageMeta',bub)
   return {bub,meta,seat:meta?.getBoundingClientRect(),box:boxOf(bub),isOut:bub.matches('.moodOut'),time:$('time',row).getBoundingClientRect(),
     pills:new Map($$('.react',row).filter(el=>!el.matches('.gone')).map(el=>[el.dataset.action,{el,box:el.getBoundingClientRect(),icon:$('.reactionIcon',el).getBoundingClientRect()}]))}
 }
 // Снимок ленты до перемены. Нет в ней строк, где менялись бы одни реакции, — и двигать нечего.
 function stirring(feed,rows){
   if(reduced()||document.hidden||rows.at(-1)[0]!==[...feed.children].findLast(row=>row._key)?._key)return null
   const next=new Map(rows),parts=new Map(),near=[]
   for(const row of feed.children){
     const html=next.get(row._key)
     if(!row.dataset.mid||!html||row._html===html||moodHtml(row._html)===moodHtml(html)||bareRow(row._html)!==bareRow(html))continue
     parts.set(row,partsOf(row))
   }
   if(!parts.size)return null
   const area=feed.getBoundingClientRect()
   for(const row of feed.children){
     const box=row.getBoundingClientRect()
     if(box.bottom>area.top-400&&box.top<area.bottom+400)near.push([row,box])
   }
   const last=near.findLast(([,box])=>box.top<area.bottom)
   for(const stop of moodStage.splice(0))stop()
   return {
     // Стоит нижний край: что было под сообщением, не сдвинется.
     hold(){
       const by=last?.[0].isConnected?last[0].getBoundingClientRect().bottom-last[1].bottom:0
       if(Math.abs(by)>.3)feed.scrollTop+=by
     },
     play(){
       const list=near.filter(([row])=>row.isConnected).map(([row,was])=>{
         const box=row.getBoundingClientRect()
         return {row,by:was.bottom-box.bottom,was:parts.get(row),now:parts.has(row)&&partsOf(row),isSeen:box.bottom>area.top&&box.top<area.bottom}
       })
       for(const {row,by,was,now,isSeen} of list){
         if(Math.abs(by)>.5)moodStage.push(stopper(motion(row,[{translate:still(0,by)},{translate:'0px 0px'}],400,{easing:CALM,id:'mood'})))
         if(was)restage(row,was,now,by,isSeen)
       }
     }
   }
 }
 const stopper=(a,then)=>{
   let isOver=false
   const end=()=>{if(!isOver){isOver=true;a?.cancel();then?.()}}
   if(a)a.finished.then(end,end);else end()
   return end
 }
 // Сообщение из прежнего вида в новый. На экране стоит нижний угол у края чата; всё остальное доезжает одной кривой.
 function restage(row,was,now,by,isSeen){
   const {bub,meta,box}=now,own=row.matches('.self'),isOut=was.isOut||now.isOut,cue=moodCue&&rowOf(moodCue.mid)===row?moodCue:null
   const held=cue?.held,[ms,easing]=held?[250,'ease-in-out']:[400,CALM]
   const go=(el,x,y,extra,then)=>{if(el&&Math.abs(x)+Math.abs(y)>.3)moodStage.push(stopper(motion(el,[{translate:still(x,y)},{translate:'0px 0px'}],ms,{easing,...extra}),then))}
   const x=was.box.left-box.left,y=was.box.top-box.top-by,down=isOut?0:-y
   go.ms=ms;go.easing=easing
   if(cue){cue.box=box;cue.spot=now.pills.get('react:'+cue.mid+':'+cue.emoji)?.icon}
   if(!held)go(bub,x,y)
   go(meta,0,down)
   if(!isOut&&Math.abs(was.box.width-box.width)+Math.abs(was.box.height-box.height)>.5){
     grow(bub,own,was.box,box,{x,y,tone:held?.lift.tone},go)
     go(bub,-x,-y,{pseudoElement:'::before'})
   }
   if(!isOut){
     const t=now.time,inMeta=meta?.contains($('time',row))
     go($('time',row),was.time.left-t.left-x,was.time.top-t.top-by-y-(inMeta?down:0))
   }
   for(const [key,{el,box:to}] of now.pills){
     const from=was.pills.get(key)
     if(from){
       go(el,from.box.left-to.left-x,from.box.top-to.top-by-y-down)
       widen(el,from.box.width,to.width)
     }else if(cue?.from&&key==='react:'+cue.mid+':'+cue.emoji)motion(el,[{opacity:0,scale:.01},{opacity:1,scale:1}],170,{delay:FLIGHT.land,easing:'ease-out',fill:'backwards'})
     else{
       motion(el,CLEAR,200,{easing:'ease-in-out'})
       motion(el,[{scale:.01},{scale:1}],400,{easing:CALM})
     }
   }
   for(const [key,{el,box:at}] of was.pills)if(!now.pills.has(key)){
     // Снятая реакция сжимается там, где стояла.
     el.classList.add('gone');el.classList.toggle('wasOut',was.isOut);el.inert=true
     Object.assign(el.style,{left:at.left-was.box.left+'px',top:at.top-was.box.top-down+'px',width:at.width+'px'})
     bub.append(el)
     go(el,0,down)
     moodStage.push(stopper(motion(el,[{opacity:1,scale:1},{opacity:0,scale:.01}],200,{easing:'ease-in-out',fill:'both'}),()=>el.remove()))
   }
   if(!isSeen)return
   if(cue?.on)burst(row,now,'react:'+cue.mid+':'+cue.emoji,cue.from?FLIGHT.ms:0)
   else if(!cue)for(const key of now.pills.keys()){
     const [,mid,emoji]=key.split(':'),log=moodLog.get(+mid),had=log?.was.find(([mood])=>mood===emoji)?.[1]||[]
     const isNews=log?.now.find(([mood])=>mood===emoji)?.[1].some(uid=>uid!==me&&!had.includes(uid))
     if(!isNews||msg(mid)?.author!==me||performance.now()-(moodFelt.get(mid)??-1e4)<1000)continue
     moodFelt.set(mid,performance.now())
     haptic();burst(row,now,key,0)
   }
 }
 function grow(bub,own,a,b,by,go){
   const wide=Math.max(a.width,b.width),high=Math.max(a.height,b.height),look=getComputedStyle(bub)
   const tone=by.tone||look.backgroundColor,corner=(up,side)=>look['border'+(up?'Top':'Bottom')+(side?'Right':'Left')+'Radius']
   const panes=Array.from({length:4},()=>document.createElement('i')),[base,side,top,edge]=panes
   panes.reduce((box,el)=>{box.append(el);return el})
   base.className='reSkin';base.lastPane=edge;if(own)base.dataset.own=1
   Object.assign(base.style,{[own?'right':'left']:0,width:wide+'px',height:high+'px'})
   // У каждого окна скруглён один угол: у неподвижного — у края чата внизу, дальше — те, что едут вбок, вверх и наискосок.
   const round=(el,up,right)=>{el.style['border'+(up?'Top':'Bottom')+(right?'Right':'Left')+'Radius']=corner(up,right)}
   round(base,0,own);round(side,0,!own);round(top,1,own);round(edge,1,!own)
   edge.style.background=tone
   bub.style.setProperty('--skin',tone)
   bub.prepend(base);bub.classList.add('growing')
   const way=own?-1:1,x0=(a.width-wide)*way,x1=(b.width-wide)*way,y0=high-a.height,y1=high-b.height
   go(base,-by.x,-by.y)
   const slide=(el,from,to)=>motion(el,[{translate:still(...from)},{translate:still(...to)}],go.ms,{easing:go.easing,fill:'both'})
   slide(side,[x0,0],[x1,0]);slide(top,[-x0,y0],[-x1,y1])
   moodStage.push(stopper(slide(edge,[x0,0],[x1,0]),()=>{base.remove();bub.classList.remove('growing');bub.style.removeProperty('--skin')}))
 }
 function widen(pill,from,to){
   if(Math.abs(from-to)<.5)return
   const plate=$('.rePlate',pill),wide=Math.max(from,to),cut=w=>'inset(0 '+(wide-w)+'px 0 0 round 15px)'
   plate.style.right=to-wide+'px'
   moodStage.push(stopper(motion(plate,[{clipPath:cut(from)},{clipPath:cut(to)}],400,{easing:CALM}),()=>{plate.style.right=''}))
 }

 // ── полёт и мультик ──
 // Из меню в плашку — дугой: её середина на 58 выше начала. Большой значок по дороге тает, сквозь него проступает мелкий, а плашка
 // раскрывается вокруг места посадки чуть раньше, чем он сел.
 const FLIGHT={ms:220,rise:58,land:200,settle:380}
 function flyMood({emoji,from,spot,mid}){
   const pill=$$('.feed .react').find(el=>el.dataset.action==='react:'+mid+':'+emoji),face=pill&&$('.reactionIcon',pill)
   if(!face)return
   const token=document.createElement('span')
   token.className='reToken';token.setAttribute('aria-hidden','true')
   token.innerHTML='<i>'+moodFace(emoji)+'</i><i>'+moodFace(emoji)+'</i>'
   root.append(token)
   if(canHoist){token.popover='manual';token.showPopover()}
   const [big,small]=token.children,base=canHoist?{left:0,top:0}:root.getBoundingClientRect(),{ms,rise,settle}=FLIGHT
   const x0=from.left+from.width/2-base.left,y0=from.top+from.height/2-base.top,dx=spot.left+spot.width/2-base.left-x0,dy=spot.top+spot.height/2-base.top-y0
   const size=from.height/big.offsetHeight
   token.style.left=x0+'px';token.style.top=y0+'px'
   const way=Array.from({length:13},(_,i)=>{const k=i/12;return {translate:still(dx*k,(4*rise+2*dy)*k*k-(4*rise+dy)*k)}})
   face.style.opacity=0
   motion(token,way,ms,{easing:'linear',fill:'both'})
   motion(big,[{scale:size,opacity:1},{scale:size*1.05,opacity:0}],ms*.8,{easing:'cubic-bezier(.45,0,.6,1)',fill:'both'})
   motion(small,[{opacity:0},{opacity:1}],ms*.6,{easing:'ease-in-out',fill:'both'})
   motion(small,[{scale:1},{scale:1.2}],ms,{easing:'linear'})
   squash(small,ms,1.2)
   // Значок в плашке сменяет прилетевший, когда она раскрылась целиком.
   const end=()=>{token.remove();face.style.opacity=''}
   const wait=motion(token,[{opacity:1},{opacity:1}],ms+settle,{easing:'linear'})
   wait?wait.finished.then(end,end):end()
   setTimeout(()=>{if(!destroyed)haptic()},300)
 }
 // Севший значок приседает и выпрямляется.
 const squash=(el,delay,from=1)=>motion(el,[{scale:from+' '+from},{scale:'1.14 .74',offset:.34},{scale:'.93 1.12',offset:.66},{scale:'1 1'}],FLIGHT.settle,{delay,easing:'ease-in-out'})
 function burst(row,{pills,seat},key,delay){
   const pill=pills.get(key)
   if(!pill)return
   const {el,icon}=pill,cloud=document.createElement('span')
   cloud.className='reBurst';cloud.setAttribute('aria-hidden','true')
   cloud.style.left=icon.left+icon.width/2-seat.left+'px';cloud.style.top=icon.top+icon.height/2-seat.top+'px'
   el.closest('.messageMeta').append(cloud);row.classList.add('lit')
   if(!delay)squash($('.reactionIcon',el),0)
   // Часы у мультика те же, что у полёта: начнутся, когда первый кадр на экране.
   const clock=motion(cloud,[{opacity:1},{opacity:1}],delay+2000,{easing:'linear'})
   moodShow(cloud,key.split(':')[2],()=>((clock?.currentTime||0)-delay)/1000,()=>{cloud.remove();if(!$('.reBurst',row))row.classList.remove('lit')})
 }

