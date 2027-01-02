 // ── выбрать сообщения ──
 // Как в телеграме на айфоне. Чат стоит, где стоял: закреплённое, плеер и стрелка на своих местах. У кнопок шапки тает
 // содержимое, а стекло переливается в ширину новых; поле уходит вниз, на его место поднимаются три кнопки. Режим держится до
 // «Отмена», даже когда не выбрано ничего.
 const PICK={most:20,come:280,go:400,puff:4.2}
 // Свои значки тех же размеров, что у телеграма: сорок точек — вся кнопка.
 const PICK_ICONS={
   trash:'M11.2 13.1h17.6M16.3 13.1v-2a1.6 1.6 0 0 1 1.6-1.6h4.2a1.6 1.6 0 0 1 1.6 1.6v2M12.9 13.1l1.1 14.9a1.9 1.9 0 0 0 1.9 1.8h8.2a1.9 1.9 0 0 0 1.9-1.8l1.1-14.9M16.7 16.5l.5 10M20 16.5v10M23.3 16.5l-.5 10',
   share:'M20 22V8.7M16.5 12.1 20 8.6l3.5 3.5M17.4 15.1h-2.7a2.6 2.6 0 0 0-2.6 2.6v8.8a2.6 2.6 0 0 0 2.6 2.6h10.6a2.6 2.6 0 0 0 2.6-2.6v-8.8a2.6 2.6 0 0 0-2.6-2.6h-2.7',
   forward:'M21.4 16.1v-4c0-.8.9-1.1 1.4-.6l7.9 7.9a.9.9 0 0 1 0 1.2l-7.9 7.9c-.5.5-1.4.2-1.4-.6v-4.1c-4.8 0-8 1.5-10.4 4.9.3-7.7 4.1-12.4 10.4-12.6Z'
 }
 const pickIcon=name=>'<svg width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+PICK_ICONS[name]+'"/></svg>'
 const TICK='<svg viewBox="0 0 28 28" aria-hidden="true"><circle class="pkFill" cx="14" cy="14" r="11.6"/><circle class="pkRing" cx="14" cy="14" r="11.5"/><path pathLength="1" d="M8.6 14.7 12.3 19.1 19.1 10.3"/></svg>'
 let picking=false,pickMoves=[]

 function togglePick(mid){
   if(busy||sending||rec?.active()||!msg(mid)||msg(mid).deleted)return
   const ids=albumIds(mid)
   if(marked.has(mid))ids.forEach(k=>marked.delete(k))
   else if(marked.size+ids.length<=PICK.most)ids.forEach(k=>marked.add(k))
   else{haptic('error');return announce('Можно выбрать до 20 сообщений')}
   haptic();picking?renderPick():startPick()
 }
 // Палец ведут по кружкам — отмечается всё от первого до того, что под ним. Повели назад — строки возвращаются к прежнему.
 function selectRange(anchor){
   if(!picking||busy||sending||modal||rec?.active()||!room())return
   const gen=sceneGeneration,base=new Set(marked),adding=!base.has(anchor)
   const ids=$$('.feed>.line').map(row=>+row.dataset.mid).filter(Boolean),start=ids.indexOf(anchor)
   if(start<0)return
   let preview=base,warned=false
   const valid=()=>!destroyed&&picking&&gen===sceneGeneration&&marked.size===base.size&&[...base].every(k=>marked.has(k))
   return {
     move(mid){
       const last=ids.indexOf(mid),step=last<start?-1:1
       if(!valid()||last<0)return
       const next=new Set(base)
       for(let i=start;i!==last+step;i+=step){
         const album=albumIds(ids[i])
         if(!adding)album.forEach(k=>next.delete(k))
         else if(!next.has(ids[i])){
           if(next.size+album.length>PICK.most){
             if(!warned){haptic('error');announce('Можно выбрать до 20 сообщений')}
             warned=true;break
           }
           album.forEach(k=>next.add(k))
         }
       }
       if(next.size===preview.size&&[...next].every(k=>preview.has(k)))return
       preview=next
       haptic();renderPick(preview)
     },
     end(isCut){
       if(!valid())return
       if(!isCut&&!busy&&!sending&&!modal&&!rec?.active()){marked.clear();for(const k of preview)marked.add(k)}
       renderPick()
     }
   }
 }

 function startPick(){
   const head=$('.batchHead'),tray=$('.batch')
   closeAttach();$('.entry').blur();presence.idle()
   picking=true
   if(head.hidden){
     head.innerHTML=btn('clearHistory','Очистить историю у себя','<span>Очистить чат</span>','glass')+
       '<strong class="glass" aria-live="polite"><span>Выбрано <span class="pinNum"><span><i></i></span></span></span></strong>'+btn('cancelPick','Отмена','<span>Отмена</span>','glass')
     tray.innerHTML=[['eraseMany','Удалить выбранные','trash'],['shareMany','Поделиться выбранными','share'],['forwardMany','Переслать выбранные','forward']]
       .map(([act,label,name])=>btn(act,label,pickIcon(name),'ic glass')).join('')
     head.hidden=tray.hidden=false
   }
   renderPick();turnPick(true)
   $('[data-action=cancelPick]',head).focus({preventScroll:true})
 }
 // selection — что отмечено сейчас: пока ведут палец, это ещё не выбор.
 function renderPick(selection=marked){
   if(!picking)return
   for(const k of marked)if(!msg(k)||msg(k).deleted)marked.delete(k)
   let all
   for(const row of $$('.feed>.line')){
     const mid=+row.dataset.mid,isChosen=selection.has(mid),isNew=!$('.pickMark',row)
     if(isNew){
       all??=new Map(messages(room()).map(m=>[m.id,m]))
       const m=all.get(mid)
       if(!m)continue                                            // ещё не отправлено — выбирать нечего
       row.insertAdjacentHTML('beforeend',btn('pick:'+mid,'Выбрать сообщение · '+get(m.author).name+' · '+now(m.ts)+' · '+summary(m).slice(0,80),TICK,'pickMark','aria-pressed="false"'))
     }
     if(row.classList.contains('isPicked')===isChosen)continue
     const tick=$('.pickMark',row)
     row.classList.toggle('isPicked',isChosen);tick.setAttribute('aria-pressed',isChosen)
     if(isNew)continue
     const ms=isChosen?310:210,hop=[{scale:1,easing:'ease-out'},{scale:.9,offset:80/ms,easing:'ease-out'}]
     if(isChosen)hop.push({scale:1.1,offset:210/ms,easing:'ease-in'})
     motion(tick.firstElementChild,[...hop,{scale:1}],ms,{easing:'linear'})
   }
   const tray=$('.batch'),n=selection.size,isFixed=[...selection].some(k=>msg(k)?.folder),seat=$('.batchHead .pinNum>span'),was=+seat.textContent
   $('[data-action=eraseMany]',tray).disabled=!n
   for(const key of $$('[data-action=shareMany],[data-action=forwardMany]',tray))key.disabled=!n||isFixed
   if(seat.textContent)rollNum(seat,String(n),n>was?-1:1)
   else seat.firstElementChild.textContent=n
 }
 function clearPick(){
   marked.clear()
   if(!picking)return
   picking=false;turnPick(false)
 }
 // Чат закрыли или сменили: провожать нечего.
 function dropPick(){marked.clear();picking=false;settlePick()}
 function settlePick(){
   for(const a of pickMoves.splice(0))a.cancel()
   if(picking)return
   const main=$('main'),head=$('.batchHead')
   main?.classList.remove('selecting','unpicking')
   if(!head)return
   head.hidden=$('.batch').hidden=true
   for(const row of $$('.feed>.line')){row.classList.remove('isPicked');$('.pickMark',row)?.remove()}
 }
 // Оба вида описаны стилями, а здесь дорога между ними — с того места, где застали прежнюю. Сначала смотрим, как всё стоит, потом
 // меняем вид и ведём каждую часть оттуда, где она была. Прозрачность — у слов и у стекла порознь: под общей оно не размывает.
 // В стилях спрятанное просто прозрачное, а мутным оно бывает в пути: чем ближе к невидимому, тем мутнее.
 const pickLook=(el,keys,part)=>{
   const look=getComputedStyle(el,part),still={filter:'blur('+(+look.opacity?0:7)+'px)',scale:'1',translate:'0px 0px'}
   return Object.fromEntries(keys.map(k=>[k,look[k]==='none'?still[k]:look[k]]))
 }
 function turnPick(isOn){
   const main=$('main'),{top,bottom}=$('.feed').getBoundingClientRect(),header=$(':scope>header',main),footer=$(':scope>footer',main)
   const rows=$$('.feed>.line',main).filter(row=>{const r=row.getBoundingClientRect();return r.bottom>top-40&&r.top<bottom+40})
   // Уходя, крайние кнопки шапки трогаются позже середины.
   const late=isOn?0:110,melt=(isComing,wait=0)=>isComing?{duration:190,delay:80+wait,easing:'ease-out'}:{duration:110,delay:wait,easing:'linear'}
   const fade={duration:180,easing:'linear'},ride={duration:isOn?PICK.come:PICK.go,easing:CALM},aside={duration:200,easing:'ease-out'}
   const take=(list,keys,how,part)=>list.map(el=>({el,keys,how,part,was:pickLook(el,keys,part)}))
   const parts=[
     ...take($$(':scope>.identity>*',header),['opacity','filter','scale'],melt(!isOn)),...take($$(':scope>.glass:not(.identity)>*',header),['opacity','filter','scale'],melt(!isOn,late)),
     ...take($$('.batchHead>strong>*',main),['opacity','filter'],melt(isOn)),...take($$('.batchHead>button>*',main),['opacity','filter'],melt(isOn,late)),
     ...take($$('.compose>*>*,.compose>.send',footer),['opacity'],fade),...take($$('.compose>.glass',footer),['opacity'],fade,'::before'),
     ...take($$('.compose',footer),['translate'],ride),
     ...take($$('.batch>*>*',main),['opacity'],fade),...take($$('.batch>*',main),['opacity'],fade,'::before'),...take($$('.batch>*',main),['translate'],ride),
     ...take(rows.flatMap(row=>$$(':scope>.pickMark',row)),['opacity','translate'],aside),
     ...take(rows.flatMap(row=>$$(':scope>:is(.bub,.miniav)',row)),['translate'],aside)
   ]
   // Стекло: где оно у новой кнопки сейчас и где должно быть, в точках от её краёв. У чата без кнопки «назад» оно растёт на месте.
   const spill=['.back','.identity','.chatAvatar'].map((name,i)=>{
     const pill=$('.batchHead',main).children[i],old=$(':scope>'+name,header)?.getBoundingClientRect(),own=pill.getBoundingClientRect(),glass=getComputedStyle(pill,'::before')
     const home=old?.width?{l:old.left-own.left,r:own.right-old.right,o:1}:{l:own.width/3,r:own.width/3,o:0},is=pickMoves.length>0
     return {pill,home,was:is?{l:parseFloat(glass.left),r:parseFloat(glass.right),o:+glass.opacity}:isOn?home:{l:0,r:0,o:1}}
   })
   for(const a of pickMoves.splice(0))a.cancel()
   main.classList.toggle('selecting',isOn);main.classList.toggle('unpicking',!isOn)
   header.inert=footer.inert=isOn
   const all=parts.map(({el,keys,how:{duration,...extra},part,was})=>{
     const next=pickLook(el,keys,part)
     return keys.some(k=>was[k]!==next[k])&&motion(el,[was,next],duration,{...extra,fill:'both',...(part?{pseudoElement:part}:{})})
   })
   spill.forEach(({pill,home,was},i)=>all.push(pour(pill,was,isOn?{l:0,r:0,o:1}:home,i===1?PICK.go:PICK.come,i===1?0:PICK.puff,i===1?0:late)))
   pickMoves=all.filter(Boolean)
   const mine=pickMoves
   if(!mine.length)return settlePick()
   Promise.allSettled(mine.map(a=>a.finished)).then(()=>{if(pickMoves===mine)settlePick()})
 }
 // Крайние кнопки по дороге вздуваются: стекло выходит за них на четыре точки и возвращается.
 function pour(pill,a,b,ms,puff,delay){
   const steps=Math.round(ms/16.7),frames=[]
   for(let i=0;i<=steps;i++){
     const x=i/steps,k=calmAt(x),up=puff*Math.sin(Math.PI*x**.8)
     frames.push({left:blend(a.l,b.l,k)-up*2+'px',right:blend(a.r,b.r,k)-up*2+'px',top:-up+'px',bottom:-up+'px',opacity:blend(a.o,b.o,k)})
   }
   return motion(pill,frames,ms,{delay,easing:'linear',pseudoElement:'::before',fill:'both'})
 }

 // ── очистить чат ──
 function askClearHistory(){
   const before=picking&&!modal&&messages(room()).at(-1)?.id
   if(before)confirm('Очистить историю?','clearHistoryConfirm:'+before,'Очистить','Вся история этого чата исчезнет только у вас. У остальных участников сообщения останутся.')
 }
 async function clearHistory(before){
   if(!room()||!picking||modal!=='confirm'||!Number.isSafeInteger(before)||before<=0||!$('.overlay [data-action="clearHistoryConfirm:'+before+'"]'))return
   const rid=id,actor=me,gen=sceneGeneration,draft=editing?storage.get(id)?.text||'':$('.entry').value,file=fileDraft
   await act('clearHistory',{before})
   // Граница истории сдвинулась — чат собран заново. Набранное в нём остаётся, а цитате показывать уже нечего.
   if(destroyed||id!==rid||me!==actor||!room()||sceneGeneration>gen+1||!(room().since?.[me]>=before))return
   if(!$('.entry').value||editing)$('.entry').value=draft
   if(!fileDraft)fileDraft=file
   editing=null;reply=null;nonce='';clearPick();renderRef();fit();remember()
   announce('История очищена только у вас')
 }

 // ── удалить ──
 // У всех — только своё: чужое исчезает лишь у того, кто удаляет. Об одном сообщении спрашивает его же меню — строки в нём
 // сменяются, — о выбранных — корзина, которая раскрывается в такое же меню.
 let eraseIntent=null
 function askErase(mid){
   const isBulk=mid==null,ids=isBulk?[...marked]:albumIds(mid)
   if(!ids.length||ids.some(key=>!msg(key)||msg(key).deleted))return
   const rows=[['eraseMine','Удалить у меня']]
   if(ids.every(key=>msg(key).author===me))rows.unshift(['eraseAll','Удалить у всех'])
   eraseIntent={ids,room:id,actor:me}
   const html=rows.map(([act,text])=>btn(act,text,'<span>'+text+'</span>','mmRow mm-delete mmBare')).join('')
   isBulk?openErase(html):swapRows(html)
   afterSeen(()=>requestAnimationFrame(()=>setTimeout(()=>{if(!destroyed)dissolve.warm()})))   // пыль готовим, пока читают вопрос
 }
 async function confirmErase(isMine){
   const plan=eraseIntent,it=menu
   eraseIntent=null;haptic('rigid')
   if(erasing)erasing.isDone=true
   const isSame=plan&&id===plan.room&&me===plan.actor&&plan.ids.every(key=>msg(key)&&!msg(key).deleted&&(isMine||msg(key).author===me))
   if(it&&isSame)menuExit='erase'
   closeOverlay()
   if(!plan)return
   if(!isSame)return announce('Список сообщений изменился. Выберите сообщения ещё раз.')
   const held=it?.scene.isConnected?farewell(it):undefined
   isMine?eraseMine(plan.ids,held):await erase(plan.ids,held)
 }
 // Сообщение рассыпается сразу, не дожидаясь сервера. Не удалось — вернётся.
 const localRemovals=new Set()
 // Рассыпается то, что уходит целиком. Из альбома удалили один снимок — остальные просто складываются заново.
 const dustOf=(ids,held)=>dissolve.capture($('.feed'),ids.filter(mid=>albumIds(mid).every(key=>ids.includes(key))),held)
 async function erase(ids,held){
   const rid=id,dust=dustOf(ids,held),letFiles=holdFiles(ids)
   for(const mid of ids)localRemovals.add(mid)
   clearPick();paint();dissolve.play(dust)
   const gone=whenFree().then(()=>act(ids.length>1?'deleteMany':'delete',ids.length>1?{ids}:{id:ids[0]}))
   // Передумать можно и тут, хотя стёрто уже у всех: подлинники сервер держит ещё несколько секунд (team_core, BACK_MS).
   const offer=offerBack(ERASED,erasedText(ids.length),()=>gone.then(()=>bringBack(rid,ids),()=>{}).finally(letFiles),letFiles)
   let isGone=false
   try{isGone=!!await gone}
   finally{
     for(const mid of ids)localRemovals.delete(mid)
     if(!destroyed)letBack()
     if(!isGone&&undo===offer)dropUndo()
   }
 }
 async function bringBack(rid,ids){
   const keys=ids.map(mid=>rid+' '+mid)
   for(const key of keys)withheld.add(key)      // пока сервер отвечает, лента стоит: вернутся все разом
   try{await whenFree();await act('undelete',{room:rid,ids})}
   catch(e){if(!destroyed)fail(e)}
   finally{for(const key of keys)withheld.delete(key);if(!destroyed){if(id===rid)letBack();refreshList()}}
 }
 // Пока висит «Отмена», картинки удалённого остаются у нас: вернётся оно сразу с ними, а не с пустым местом. → отпустить.
 const heldFiles=new Set()
 function holdFiles(ids){
   const files=ids.map(mid=>msg(mid)?.file?.id).filter(Boolean)
   for(const key of files)heldFiles.add(key)
   return ()=>{for(const key of files)heldFiles.delete(key)}
 }
 // Чат занят другим действием — наше подождёт, а не пропадёт.
 const whenFree=async()=>{for(let i=0;i<60&&(busy||sending)&&!destroyed;i++)await new Promise(go=>setTimeout(go,50))}
 // Сообщения вернулись: соседи расступаются, а они проступают на своих местах. draw — чем перерисовать ленту.
 let isBack=false
 function letBack(draw=paint){
   const feed=$('.feed'),rows=()=>$$('.line[data-mid],.day',feed),key=row=>row.dataset.mid||row.textContent
   if(!feed)return
   const was=new Map(rows().map(row=>[key(row),row.getBoundingClientRect().top])),tall=root.clientHeight
   isBack=true
   try{draw()}finally{isBack=false}
   if(rows().some(row=>row.dataset.mid&&!was.has(key(row))))dissolve.melt()
   for(const row of rows()){
     const {top,bottom}=row.getBoundingClientRect(),from=was.get(key(row))
     if(from===undefined){if(bottom>0&&top<tall)motion(row,CLEAR,200,{easing:'linear'})}
     else if(Math.abs(from-top)>.5&&Math.min(from,top)<tall&&Math.max(from,top)+bottom-top>0)motion(row,stages(SETTLE,k=>({transform:'translateY('+(from-top)*(1-k)+'px)'})),400,{easing:'linear'})
   }
 }
 const ERASED='<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4.6 6.6h14.8M9.3 6.4V5.1c0-.8.6-1.4 1.4-1.4h2.6c.8 0 1.4.6 1.4 1.4v1.3M6.1 6.8l.9 11.9c.1.9.8 1.6 1.7 1.6h6.6c.9 0 1.6-.7 1.7-1.6l.9-11.9M10 10.3l.3 6.3M14 10.3l-.3 6.3"/></svg>'
 const erasedText=n=>n+' '+({one:'сообщение удалено',few:'сообщения удалены'}[new Intl.PluralRules('ru').select(n)]||'сообщений удалено')
 // У себя — тоже сразу, а сервер узнаёт через пять секунд: пока висит «Отмена», всё ещё можно вернуть.
 const withheld=new Set()                      // «чат сообщение»
 function eraseMine(ids,held){
   const rid=id,keys=ids.map(mid=>rid+' '+mid),dust=dustOf(ids,held),letFiles=holdFiles(ids)
   for(const key of keys)withheld.add(key)
   const back=()=>{letFiles();for(const key of keys)withheld.delete(key);if(!destroyed){letBack();refreshList()}}
   clearPick();paint();refreshList();dissolve.play(dust)
   offerBack(ERASED,erasedText(ids.length),back,
     async()=>{letFiles();try{await service.act({op:'deleteMine',room:rid,ids})}catch(e){back();if(!destroyed)fail(e)}})
 }

 // ── меню из кнопки ──
 // Кнопка сжимается в точку, и из точки вырастает меню; угол у них общий — тот, у которого стоит кнопка. Раскрытие — четыре
 // пружины, у ширины, высоты и середины свои; обратно — доли пути по кадрам: к концу середина отстаёт от размеров, и плашка
 // уходит каплей.
 const ERASE={
   ms:500,dot:33,w:[.0182,.79,-.0071],h:[.0304,.91,-.0108],x:[.0176,.8,-.0097],y:[.0197,.62,-.0208],
   back:{at:[0,17,37,67,92,117,133,150,167,183,200,217,233,250,267,283,317],
     w:[1,.93,.838,.62,.514,.408,.316,.225,.145,.084,.015,-.015,-.026,-.022,-.011,-.003,0],
     h:[1,.976,.937,.783,.683,.576,.461,.338,.247,.154,.039,-.022,-.061,-.056,-.033,-.011,0],
     x:[1,.93,.869,.697,.606,.523,.439,.363,.291,.222,.092,.039,.02,.024,.012,.006,0],
     y:[1,1.168,1.2,1.083,.96,.813,.674,.526,.409,.277,.047,-.011,-.06,-.053,-.049,-.011,0]}
 }
 // Сколько пути осталось пружине: w — частота, z — затухание, v — скорость в начале.
 const sway=(t,[w,z,v])=>{if(t<=0)return 1;const d=w*Math.sqrt(1-z*z);return Math.exp(-z*w*t)*(Math.cos(d*t)+(v+z*w)/d*Math.sin(d*t))}
 // Кадр плашки: середина, размеры и насколько она уже не капля (0 — овал, 1 — скруглённые углы), offset — в какой доле срока.
 const plateAt=({x,y,w,h},k,offset)=>({offset,left:x-w/2+'px',top:y-h/2+'px',width:w+'px',height:h+'px',
   borderRadius:blend(w/2,Math.min(30,w/2),k)+'px / '+blend(h/2,Math.min(30,h/2),k)+'px'})
 // stage — над чем раскрывается, sign — значок кнопки, isOn — меню ещё открыто.
 function growMenu({key,stage,label,sign,rows,isDay=false,isOn}){
   const scene=document.createElement('section'),base=stage.getBoundingClientRect(),box=key.getBoundingClientRect()
   haptic('light')
   scene.className='msgMenu eraseMenu'+(isDay?' mmDay':'')
   for(const [name,value] of [['role','dialog'],['aria-modal','true'],['aria-label',label]])scene.setAttribute(name,value)
   scene.innerHTML='<div class="pkPlate mmGlass"><div class="mmRows"><i class="mmMark"></i>'+rows+'</div></div>'+sign
   stage.append(scene)
   const plate=$('.pkPlate',scene),opt=$('.mmRows',scene),mark=scene.lastElementChild
   const from={x:box.left-base.left+box.width/2,y:box.top-base.top+box.height/2,w:box.width,h:box.height},W=opt.offsetWidth,H=opt.offsetHeight
   const right=from.x<base.width/2?1:-1,down=from.y<base.height/2?1:-1               // куда растёт
   const to={x:from.x+right*(W-from.w)/2,y:from.y+down*(H-from.h)/2,w:W,h:H},dot={x:from.x+right*3.8,y:from.y+down*2.5,w:14,h:14}
   Object.assign(plate.style,plateAt(to,1));Object.assign(mark.style,{left:from.x-20+'px',top:from.y-20+'px'})
   const it={scene,opt,strip:document.createElement('i'),plate,mark,key,stage,from,to}
   scene.finish=()=>{scene.remove();key.style.visibility=''}
   key.style.visibility='hidden'
   const frames=[],step=1000/60
   for(let t=0;t<=ERASE.ms;t+=step){
     const k=Math.min(1,t/ERASE.dot),part=(name,a,b)=>t<ERASE.dot?blend(from[name],dot[name],k):b-(b-a)*sway(t-ERASE.dot,ERASE[name])
     const at=Object.fromEntries(['x','y','w','h'].map(name=>[name,part(name,dot[name],to[name])])),soft=Math.max(0,Math.min(1,(t-150)/170))
     frames.push(plateAt(at,soft*soft*(3-2*soft),Math.min(1,t/ERASE.ms)))
   }
   motion(plate,[...frames,plateAt(to,1,1)],ERASE.ms,{easing:'linear'})
   motion(opt,[{opacity:0,filter:'blur(10px)',scale:1.1},{opacity:0,filter:'blur(10px)',scale:1.1,offset:.12},{opacity:.6,filter:'blur(6px)',scale:1.08,offset:.25},{opacity:1,filter:'blur(0px)',scale:1.02,offset:.45},{opacity:1,filter:'blur(0px)',scale:1}],ERASE.ms,{easing:'linear'})
   motion(mark,[{opacity:1,filter:'blur(0px)',scale:1},{opacity:0,filter:'blur(4px)',scale:.4}],50,{easing:'linear',fill:'forwards'})
   wireMenu(it,()=>isOn(it))
   $('.mmRow',opt).focus({preventScroll:true})
   return it
 }
 // Передумали — меню стекает обратно в кнопку; выбрали (isDone) — просто гаснет.
 function foldMenu(it){
   it.scene.inert=true
   const {scene,plate,opt,mark,key,stage,from}=it,done=scene.finish
   if(reduced()||!key.isConnected)return done()
   if(it.isDone)return void soft(scene,[{opacity:1},{opacity:0}],200,{fill:'forwards'}).finished.then(done,done)
   const base=stage.getBoundingClientRect(),now=plate.getBoundingClientRect(),is={x:now.left-base.left+now.width/2,y:now.top-base.top+now.height/2,w:now.width,h:now.height},{at,...ways}=ERASE.back,ms=at.at(-1)
   const words=pickLook(opt,['opacity','filter','scale'])
   for(const el of [plate,opt,mark])for(const a of el.getAnimations())a.cancel()
   const frames=at.map((t,i)=>{
     const spot=Object.fromEntries(Object.keys(ways).map(name=>[name,from[name]+(is[name]-from[name])*ways[name][i]]))
     return plateAt(spot,Math.max(0,1-t/70),t/ms)
   })
   motion(opt,[words,{opacity:.5,filter:'blur(4px)',scale:1.04,offset:.13},{opacity:0,filter:'blur(9px)',scale:1.08,offset:.33},{opacity:0,filter:'blur(9px)',scale:1.08}],ms,{easing:'linear',fill:'forwards'})
   motion(mark,[{opacity:0,filter:'blur(6px)'},{opacity:0,filter:'blur(6px)',offset:.26},{opacity:.5,filter:'blur(3px)',offset:.48},{opacity:1,filter:'blur(0px)',offset:.76},{opacity:1,filter:'blur(0px)'}],ms,{easing:'linear',fill:'forwards'})
   motion(plate,frames,ms,{easing:'linear',fill:'forwards'}).finished.then(done,done)
 }
 // Корзина выбранного. Закрывает её closeOverlay.
 let erasing=null
 function openErase(rows){
   const main=$('main'),key=$('.batch [data-action=eraseMany]')
   if(modal||!key.offsetWidth)return
   gestures.reset();modal='erase'
   erasing=growMenu({key,stage:$('.roomAir'),label:'Удалить',sign:pickIcon('trash'),rows,isDay:(main.dataset.wallpaper||'').endsWith('-day'),isOn:it=>erasing===it})
   erasing.scene.addEventListener('click',e=>{if(!e.target.closest('.pkPlate')){e.stopPropagation();closeOverlay()}})
 }
 function shutErase(){
   const it=erasing
   erasing=null
   if(it)foldMenu(it)
 }
 // Меню кнопки в просмотре фото: он один на чат и на карточку человека, поэтому своё меню закрывает сам. pick — что выбрали.
 function keyMenu({pick,...plan}){
   const it=growMenu({...plan,isOn:me=>me.isOpen})
   it.isOpen=true
   it.shut=act=>{
     if(!it.isOpen)return
     it.isOpen=false;it.isDone=!!act
     foldMenu(it)
     if(act)pick(act)
   }
   it.scene.addEventListener('click',e=>{
     e.stopPropagation()
     const row=e.target.closest('[data-row]')
     if(row||!e.target.closest('.pkPlate'))it.shut(row?.dataset.row)
   })
   return it
 }

 // ── поделиться ──
 // Режим уходит сразу, а лист телефона поднимается следом — как только соберутся файлы.
 let readyShare=null
 async function sharePicked(){
   const items=messages(room()).filter(m=>marked.has(m.id)&&!m.deleted)
   if(!items.length||items.some(m=>m.folder))return
   const files=items.map(m=>m.file).filter(Boolean),text=items.map(m=>m.text).filter(Boolean).join('\n\n'),bag=[]
   haptic('light');clearPick()
   for(const f of files){
     const blob=await (await fetch(await getUrl(f))).blob()
     bag.push(new File([blob],f.name,{type:f.mime||blob.type||'application/octet-stream'}))
   }
   readyShare=()=>shareOut(bag,text)
   await shareReady()
 }
 // Браузер открывает лист только сразу после нажатия. Файлы ехали долго — просим нажать ещё раз, они уже здесь.
 async function shareReady(){
   const go=readyShare
   if(!go||destroyed)return
   if(await go()==='again')ask({text:'Файлы готовы',keys:[['shareReady','Поделиться','main'],['close','Отмена']]})
   else readyShare=null
 }

 // ── плашка с «Отмена» ──
 // Сделано уже сейчас, и пять секунд это можно отменить: back — вернуть как было, done — сказать серверу, когда срок вышел.
 // Без back — просто сообщить.
 let undo=null
 function offerBack(glyph,text,back,done){
   flushUndo()
   const note=document.createElement('div')
   note.className='undoNote';note.setAttribute('role','status')
   note.innerHTML=glyph+'<span>'+text+'</span>'+(back?btn('undoBack','Отмена','Отмена'):'')
   $(gallery.active()?'.pvStage':'.roomAir').append(note)
   for(const [frames,ms] of [[CLEAR,300],[[{scale:.96},{scale:1}],500]])motion(note,frames,ms,{easing:CALM})
   return undo={note,back,done,timer:setTimeout(flushUndo,5000)}
 }
 function dropUndo(){
   const job=undo
   undo=null;clearTimeout(job?.timer)
   if(job)seeOut(job.note,{opacity:0,scale:.96},250,'ease-out')
   return job
 }
 const undoBack=()=>dropUndo()?.back(),flushUndo=()=>dropUndo()?.done?.()
