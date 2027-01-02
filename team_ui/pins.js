 // ── закреплённые сообщения (наш кусок внутри chat.js, ставит tools/build_team_ui.py) ──
 // Как в телеграме. Под шапкой одна плашка, и в ней один закреп — самый новый из тех, до которых дочитали: листаешь вверх — он
 // сменяется более старым. Нажал — чат едет к тому, что в плашке, а она в тот же миг предлагает следующий, старше; после самого
 // старого — снова самый новый. Слева полоска: сколько закрепов и который сейчас, старые сверху.
 const PIN={ms:200,ease:'cubic-bezier(.42,0,.58,1)',shift:10,grow:400,wait:100,veil:18}
 const PIN_ICONS='<svg class="pinAll" viewBox="0 0 24 24"><path d="M2.4 10.3h7.7M2.4 14.3h7.2M2.4 18.3h11.7"/><path d="M13 4.2h7a.9.9 0 0 1 .9.9c0 1.2-1.9 1.5-1.9 2.8v2c0 1.7 2.7 2.1 2.7 4.2a.8.8 0 0 1-.8.8h-8.8a.8.8 0 0 1-.8-.8c0-2.1 2.7-2.5 2.7-4.2v-2c0-1.3-1.9-1.6-1.9-2.8a.9.9 0 0 1 .9-.9ZM16.5 15v4.2"/></svg>'+
   '<svg class="pinCross" viewBox="0 0 12 12"><path d="m.7.7 10.6 10.6M11.3.7.7 11.3"/></svg><svg class="pinWait" viewBox="0 0 22 22"><path d="M11 2a9 9 0 1 1-9 9"/></svg>'
 const pinned=r=>(r?.pins||[]).filter(p=>!p.deleted&&!unpinned.has(r.id+' '+p.id)).sort((a,b)=>a.id-b.id)
 const unpinned=new Set()                      // открепили, а сервер ещё не знает: «чат сообщение»
 let pinShown=null                             // что стоит в плашке
 let pinAim=null                               // к какому сообщению прыгнули: пока чат не повели пальцем, закреп ищут от него
 let pinQuiet=false                            // чат только что открыли: плашка в нём уже стоит, а не вырастает

 // Самое новое сообщение из тех, что видно над полем ввода. Ещё не отправленное новее всех.
 function newestSeen(feed){
   const low=feed.scrollTop+feed.clientHeight-(parseFloat(getComputedStyle(feed).scrollPaddingBottom)||0),rows=feed.children
   let a=0,b=rows.length-1
   while(a<b){const k=a+b+1>>1;if(rows[k].offsetTop<low)a=k;else b=k-1}
   for(;a>=0;a--){
     const mid=rows[a]?.dataset.mid
     if(mid)return Math.max(+mid||Infinity,...$$('.mosaic [data-img]',rows[a]).map(el=>+el.dataset.img||0))
   }
   return Infinity
 }
 function pinPick(list){
   if(!pinAim){const seen=newestSeen($('.feed'));return list.findLast(p=>p.id<=seen)||list[0]}
   return list.findLast(p=>p.id<pinAim.id)||(pinAim.id===list[0].id?list.at(-1):list[0])
 }
 function watchPins(feed){
   flushUndo()
   pinShown=pinAim=null;trail=[];pinQuiet=true;queueMicrotask(()=>{pinQuiet=false})
   quickKey($('.toBottom'))
   const touch=()=>{if(pinAim){pinAim.isFree=true;pinAim.y=feed.scrollTop}}
   feed.addEventListener('pointerdown',touch,{passive:true});feed.addEventListener('wheel',touch,{passive:true})
   feed.addEventListener('scroll',()=>{
     if(trip?.feed===feed)return
     if(trail.length)trimTrail(feed)
     if(!pinShown)return
     if(pinAim){
       // Прыгнули и повели пальцем. К новым — плашка сразу снова идёт за чатом, к старым — когда само это сообщение ушло под поле.
       const y=feed.scrollTop,by=y-pinAim.y
       pinAim.y=y
       if(!pinAim.isFree||by<.5&&newestSeen(feed)>=pinAim.id)return
       pinAim=null
     }
     renderPins()
   },{passive:true})
 }
 function aimPins(mid){pinAim={id:mid,y:0,isFree:false};renderPins()}
 // По полоске и по стрелке вниз стучат часто, а айфон складывает такие касания в двойное и нажатие после него не присылает.
 // Поэтому нажатие здесь — палец, снятый с кнопки; присланное следом второй раз не считаем.
 function quickKey(key){
   let from=null,done=-1e4
   key.addEventListener('pointerdown',e=>{from=e.pointerType==='touch'&&e.isPrimary?e:null})
   key.addEventListener('pointercancel',()=>{from=null})
   key.addEventListener('pointerup',e=>{
     const isTap=from&&Math.hypot(e.clientX-from.clientX,e.clientY-from.clientY)<12
     from=null
     if(isTap){done=performance.now();key.click()}
   })
   key.addEventListener('click',e=>{if(e.isTrusted&&performance.now()-done<500)e.stopPropagation()},{capture:true})
 }

 // ── плашка ──
 function renderPins(){
   const bar=$('.pinBar'),r=room()
   if(!bar||!$('.feed'))return
   for(const key of unpinned)if(key.startsWith(id+' ')&&!r.pins?.some(p=>key===id+' '+p.id))unpinned.delete(key)
   const list=pinned(r),n=list.length
   freshPins(list)
   if(!n){if(!bar.hidden)hidePins(bar);pinShown=null;return}
   const p=pinPick(list),i=list.indexOf(p),[text,isDim]=pinText(p),key=[p.id,i,n,text].join('\n'),was=pinShown?.bar===bar?pinShown:null
   if(was?.key===key)return
   if(!was){bar.innerHTML=btn('pinned','','<span class="pinMarks"><span><i class="pinNow"></i></span></span><span class="pinPic"></span>'+
     '<span class="pinWords"><span class="pinTitle"><span></span></span><span class="pinLine"></span></span>','pinJump')+btn('pins','',PIN_ICONS,'pinEnd')
     quickKey($('.pinJump',bar))}
   // Куда шагнули: 1 — к старому, строки уходят вниз; −1 — к новому, вверх; 0 — закреп тот же.
   const way=!was||was.id===p.id?0:p.id<was.id?1:-1
   pinShown={bar,key,id:p.id,i,n}
   markPins(bar,n,i,way<0&&n>4&&!was.i&&i===n-1)
   titlePins(bar,n===2&&!i?'Предыдущее сообщение':'Закреплённое сообщение',n>2&&i<n-1?String(i+1):'',way)
   linePins(bar,text,isDim,way)
   showPinPic(bar,p)
   const end=$('.pinEnd',bar)
   bar.classList.toggle('single',n<2)
   end.dataset.action=n<2?'pinOff':'pins';end.setAttribute('aria-label',n<2?'Открепить':'Все закреплённые сообщения')
   $('.pinJump',bar).setAttribute('aria-label','Перейти к закреплённому сообщению: '+text)
   if(bar.hidden)growPins(bar)
   const next=list[i-1]||list[n-1]
   if(type(next.file)==='image')pinPic(next.file)                  // следующий по нажатию — пусть снимок уже ждёт
 }
 // Слова сообщения, а без слов — что это, и уже вполголоса.
 function pinText(m){
   const text=(m.text||'').replace(/\s+/g,' ').trim(),f=m.file
   if(m.folder?.name)return ['Папка · '+m.folder.name,true]
   return text?[text,false]:[{voice:'Голосовое сообщение',image:'Фотография',video:f?.round?'Видеосообщение':'Видео'}[type(f)]||f?.name||'Файл',true]
 }
 // До четырёх отрезков стоят на своих местах, с пяти — ездят под окошком, и нужный держится посередине. От самого старого сразу к
 // самому новому полоска ещё и подпрыгивает.
 function markPins(bar,n,i,isRound){
   const box=$('.pinMarks>span',bar),now=$('.pinNow',box),high=Math.max(8,(36-2*(n-1))/n),step=high+2
   const y=n<5?7+i*step:i<2?7+10*i:i<n-2?21:i<n-1?25:35,marks=$$('i:not(.pinNow)',box)
   while(marks.length<n){const el=document.createElement('i');now.before(el);marks.push(el)}
   for(const el of marks.splice(n))el.remove()
   const put=(el,y)=>{el.style.height=high+'px';el.style.transform='translateY('+y+'px)'}
   marks.forEach((el,k)=>put(el,y+(k-i)*step));put(now,y)
   if(isRound)motion(box,[{translate:'0px 0px'},{translate:'0px 8px'},{translate:'0px 0px'}],180,{easing:'linear'})
 }
 // Ушедшее доигрывает с того места, где его застали, и только тогда исчезает.
 function seeOut(el,to,ms=PIN.ms,easing=PIN.ease){
   const look=getComputedStyle(el),from=Object.fromEntries(Object.keys(to).map(name=>[name,look[name]==='none'?{scale:1,translate:'0px 0px'}[name]:look[name]]))
   for(const a of el.getAnimations())a.cancel()
   el.classList.add('pinOut')
   const gone=motion(el,[from,to],ms,{easing,fill:'both'}),done=()=>el.remove()
   gone?gone.finished.then(done,done):done()
 }
 const comeIn=(el,from)=>motion(el,[from,{opacity:1,scale:1,translate:'0px 0px'}],PIN.ms,{easing:PIN.ease})
 // Слова заголовка меняются сразу, номер — нет: цифра перекатывается, а сам он вырастает и сжимается на месте.
 function titlePins(bar,words,num,way){
   const box=$('.pinTitle',bar),old=$('.pinNum:not(.pinOut)',box)
   box.firstElementChild.textContent=words
   if(!num)return old&&seeOut(old,{opacity:0,scale:.1})
   if(!old){
     const part=document.createElement('span')
     part.className='pinNum';part.innerHTML='\u00a0#<span><i></i></span>';$('i',part).textContent=num
     box.append(part)
     return way&&comeIn(part,{opacity:0,scale:.1})
   }
   rollNum(old.lastElementChild,num,way)
 }
 // way: 1 — новое число приходит сверху, −1 — снизу.
 function rollNum(seat,num,way){
   const was=seat.lastElementChild
   if(was.textContent===num)return
   const fresh=document.createElement('i')
   fresh.textContent=num;seat.append(fresh)
   seeOut(was,{opacity:0,scale:.3,translate:'0px '+PIN.shift*way+'px'});comeIn(fresh,{opacity:0,scale:.3,translate:'0px '+-PIN.shift*way+'px'})
 }
 function linePins(bar,text,isDim,way){
   const box=$('.pinLine',bar),was=$(':scope>:not(.pinOut)',box),line=document.createElement('span')
   line.textContent=text;line.classList.toggle('dim',isDim)
   box.append(line)
   if(!was)return
   if(!way)return was.remove()
   seeOut(was,{opacity:0,translate:'0px '+PIN.shift*way+'px'});comeIn(line,{opacity:0,translate:'0px '+-PIN.shift*way+'px'})
 }
 // Снимок в плашке — свой, крошечный: закреп бывает из давно пролистанного, а большие фото страница держит только для видимых.
 const pinPics=new Map()
 function pinPic(f){
   if(!pinPics.has(f.id)){
     pinPics.set(f.id,drawPin(f).catch(()=>{pinPics.delete(f.id);return null}))
     for(const old of pinPics.keys()){if(pinPics.size<=30)break;pinPics.delete(old)}
   }
   return pinPics.get(f.id)
 }
 async function drawPin(f){
   const blob=await service.blob(f),url=typeof blob==='string'?blob:URL.createObjectURL(blob),pic=new Image()
   try{
     await new Promise((done,fail)=>{pic.onload=done;pic.onerror=fail;pic.src=url})
     const tile=document.createElement('canvas'),w=pic.naturalWidth,h=pic.naturalHeight,side=Math.min(w,h),ink=tile.getContext('2d')
     tile.width=tile.height=108
     ink.imageSmoothingQuality='high';ink.drawImage(pic,(w-side)/2,(h-side)/2,side,side,0,0,108,108)
     return tile
   }finally{if(url!==blob)URL.revokeObjectURL(url)}
 }
 async function showPinPic(bar,p){
   const box=$('.pinPic',bar),f=type(p.file)==='image'?p.file:null
   if(f&&!bar.classList.contains('hasPic'))box.replaceChildren()
   bar.classList.toggle('hasPic',!!f)
   if(!f||$(':scope>:not(.pinOut)',box)?.dataset.file===f.id)return
   const tile=await pinPic(f)
   if(!tile||pinShown?.bar!==bar||pinShown.id!==p.id)return
   const mine=document.createElement('canvas')
   mine.width=mine.height=108;mine.dataset.file=f.id;mine.getContext('2d').drawImage(tile,0,0)
   box.append(mine)
   for(const el of $$(':scope>:not(.pinOut)',box))if(el!==mine)seeOut(el,{opacity:0},PIN.ms,'linear')
   if(box.children.length>1)comeIn(mine,{opacity:0})
 }
 // Плашка вырастает из своей середины и туда же уходит, край под шапкой едет за ней, а переписка стоит. Гасить её целиком нельзя:
 // под общей прозрачностью стекло перестаёт размывать, поэтому стекло и то, что на нём, проступают порознь.
 function pinStage(bar,isOn){
   const calm={easing:CALM,fill:'both'},turn=(a,b)=>isOn?[a,b]:[b,a],show=turn({opacity:0},{opacity:1}),all=[]
   if(isDecked()){
     // Над ней плеер, и стекло у них одно: строка закреплённого выдвигается из-под него и туда же уходит.
     const high=bar.offsetHeight
     all.push(motion(bar,turn({bottom:high+'px'},{bottom:'0px'}),PIN.grow,{...calm,pseudoElement:'::before'}))
     for(const el of bar.children){
       const under=high-el.offsetTop-el.offsetHeight,cut=by=>'inset(0 0 '+(by-under)+'px)'
       all.push(motion(el,turn({opacity:0,clipPath:cut(high)},{opacity:1,clipPath:cut(0)}),PIN.grow,calm))
     }
     return all
   }
   all.push(motion(bar,turn({scale:.001},{scale:1}),PIN.grow,calm),motion(bar,show,PIN.grow,{...calm,pseudoElement:'::before'}))
   for(const el of bar.children)all.push(motion(el,show,PIN.grow,calm))
   return all
 }
 function slideEdge(by){
   for(const el of $('main').shadowRoot?.querySelectorAll('[part=up],[part=haze]')||[])motion(el,[{translate:'0px '+by+'px'},{translate:'0px 0px'}],PIN.grow,{easing:CALM})
 }
 const isDecked=()=>!!root.querySelector(':scope>.playBar:not([hidden],[inert])')
 // На сколько ниже кончается шапка вместе с затемнением под ней. У плеера без соседа под стеклом ещё десять точек.
 const pinRoom=bar=>{const own=getComputedStyle(bar);return bar.offsetHeight+parseFloat(own.marginTop)+parseFloat(own.marginBottom)+PIN.veil-(isDecked()?10:0)}
 function growPins(bar){
   const down=gap()<48
   bar.hidden=false
   host.fitRoom?.()
   if(down)bottom()
   if(pinQuiet||reduced())return
   slideEdge(-pinRoom(bar))
   const all=pinStage(bar,true)
   all[0].finished.then(()=>{for(const a of all)a.cancel()},()=>{})
 }
 function hidePins(bar){
   const by=pinRoom(bar),twin=bar.cloneNode(true),{offsetLeft:x,offsetTop:y,offsetWidth:w}=bar
   bar.hidden=true;bar.replaceChildren()
   host.fitRoom?.()
   if(pinQuiet||reduced())return
   twin.inert=true;twin.setAttribute('aria-hidden','true');twin.classList.add('pinOut')
   Object.assign(twin.style,{left:x+'px',top:y+'px',width:w+'px'})
   bar.after(twin)
   slideEdge(by)
   const done=()=>twin.remove()
   pinStage(twin,false)[0].finished.then(done,done)
 }

 // ── переход к сообщению ──
 // Сообщение встаёт посередине между плашкой и полем, высокое — верхом под плашку. Плашка и подсветка — с первого же кадра дороги.
 // from — откуда уходим: туда потом вернёт стрелка вниз.
 function jump(mid,pattern,from=0){
   const n=$('.feed [data-mid="'+mid+'"]')||$('.feed [data-img="'+mid+'"]')?.closest('.line')
   if(!n)return announce('Сообщение не найдено')
   if(from&&from!==mid)trail.push(from)
   const feed=$('.feed')
   let focus=n
   const seat=()=>{
     const box=openPart(feed),item=focus.getBoundingClientRect(),free=box.height-8-(parseFloat(getComputedStyle(feed).getPropertyValue('--after'))||0)
     return feed.scrollTop+item.top-box.top-8-Math.max(0,Math.floor((free-item.height)/2))
   }
   if(pattern){
     endTrip(true);n.classList.add('gsTarget')
     const first=highlightMatch($('.bub',n),msg(mid),pattern,esc)
     if(first&&n.offsetHeight>openPart(feed).height)focus=first
     setTimeout(()=>{
       n.classList.remove('gsTarget')
       if(!n.isConnected||threadSearch.active())return
       for(const el of $$('.tsExtra',n))el.remove()
       for(const el of $$('.tsMarked',n))clearMessageMarks(el)
     },2700)
     feed.scrollTop=seat()
   }else travel(seat,true)
   aimPins(+mid);shine(n,+mid)
 }
 async function toPin(){
   const bar=$('.pinBar'),mid=pinShown?.id
   if(!mid)return
   const late=setTimeout(()=>bar.classList.add('finding'),PIN.wait)
   try{await route('jump',String(mid),String(standAt()))}
   finally{clearTimeout(late);bar.classList.remove('finding')}
 }
 // Дорога назад. С закрепа на закреп, с цитаты на цитату — каждое место, откуда ушли, запоминается, и стрелка вниз ведёт по ним
 // обратно, с последнего. Что уже целиком на экране или выше, из списка уходит само; мест не осталось — конец чата.
 let trail=[]
 function standAt(){
   if(pinAim)return pinAim.id===Infinity?0:pinAim.id
   if(gap()<44)return 0
   const box=openPart($('.feed')),middle=box.top+box.height/2
   return +[...$('.feed').children].find(row=>row.dataset.mid&&row.getBoundingClientRect().bottom>middle)?.dataset.mid||0
 }
 function trimTrail(feed){
   const low=feed.scrollTop+feed.clientHeight-(parseFloat(getComputedStyle(feed).scrollPaddingBottom)||0),high=openPart(feed).height
   trail=trail.filter(mid=>{const row=rowOf(mid);return row&&row.offsetTop+Math.min(row.offsetHeight,high/2)>low})
 }
 function goDown(){
   if(!trip)trimTrail($('.feed'))                                  // в дороге строки сложены, мерить нечего
   const mid=trail.pop()
   mid?jump(mid):travel(Infinity)
 }
 // Подсветка — второй пузырь между заливкой и тем, что на ней: своя форма, тот же хвостик. На фото ещё и белая пелена — только на том
 // снимке, к которому ехали. У кружка подсветки нет.
 let lit=null
 function shine(row,mid){
   putOut()
   lit={mid,parts:[],clock:null}
   light(row,0)
 }
 function putOut(){
   for(const el of lit?.parts||[])el.remove()
   lit=null
 }
 function light(row,past){
   const bub=$(':scope>.bub',row)
   if(!bub||bub.matches('.orb')){lit=null;return}
   const shot=$('[data-img="'+lit.mid+'"]',bub)?.closest('.media')||$(':scope>.media',bub),mine=lit
   const add=(name,home,before=null)=>{const el=document.createElement('i');el.className=name;el.setAttribute('aria-hidden','true');home.insertBefore(el,before);mine.parts.push(el);return el}
   const glow=add('glow',bub,bub.firstChild);add('glow glowTail',bub)
   if(shot)add('veil',shot,$(':scope>svg',shot))
   const all=mine.parts.map(el=>{
     const full=el.className==='veil'?.6:.2
     if(reduced())el.style.opacity=full
     return motion(el,[{opacity:full},{opacity:full,offset:.7,easing:PIN.ease},{opacity:0}],1000,{easing:'linear'})
   })
   if(past)for(const a of all)a.currentTime=past
   mine.clock=all[0]
   const done=()=>{if(lit===mine&&mine.parts[0]===glow)putOut()}
   all[0]?all[0].finished.then(done,()=>{}):setTimeout(done,1000)
 }
 // Строку сверстали заново, пока она горит, — горит и новая.
 function relight(){
   if(!lit||lit.parts[0]?.isConnected)return
   const row=$('.feed [data-mid="'+lit.mid+'"]')||$('.feed [data-img="'+lit.mid+'"]')?.closest('.line'),past=lit.clock?.currentTime||0
   for(const el of lit.parts.splice(0))el.remove()
   if(row&&past<1000)light(row,past)
 }

 // ── все закреплённые ──
 // Карточка снизу, чат под ней отъезжает вглубь. В карточке те же пузыри на том же фоне, но без нажатий внутри: нажал на
 // сообщение или стрелку у него — карточка уезжает, а чат едет к нему.
 let pinList=null
 function pinRows(r,list){
   return albumRows(list).map((m,i,all)=>{
     const label=day(m.ts),prev=all[i-1],next=all[i+1],isNew=!prev||label!==day(prev.ts)
     return (isNew?'<div class="day">'+label+'</div>':'')+bubble(r,m,isNew?null:prev,next&&day(next.ts)===label?next:null)
   }).join('')
 }
 async function lendPin(el,f){
   if(!f)return
   let url=blobUrls.get(f.id)
   if(!url){
     const blob=await service.blob(f),mine=pinList
     url=typeof blob==='string'?blob:URL.createObjectURL(blob)
     if(url!==blob)mine?mine.urls.push(url):URL.revokeObjectURL(url)
   }
   if(el.isConnected)el.src=url
 }
 function fillPins(list){
   const {el}=pinList,feed=$('.pinFeed',el),of=mid=>list.find(m=>m.id===+mid)?.file
   pinList.key=list.map(m=>m.id).join()
   $('h2',el).textContent='Закреплено '+list.length
   feed.innerHTML=pinRows(room(),list)
   for(const part of $$('.bubbleActions',feed))part.remove()
   for(const part of $$('button,input,[data-action]',feed)){part.removeAttribute('data-action');part.tabIndex=-1;part.setAttribute('aria-hidden','true')}
   for(const row of $$('[data-mid]',feed)){
     const mid=row.dataset.mid,go=document.createElement('button')
     row.removeAttribute('data-mid');row.dataset.pin=mid;row.dataset.action='pinGo:'+mid
     go.type='button';go.className='pinGo';go.dataset.action='pinGo:'+mid;go.setAttribute('aria-label','К сообщению')
     go.innerHTML='<svg viewBox="0 0 30 30"><path d="M8 15h13M15.5 9.5 21 15l-5.5 5.5"/></svg>'
     $('.bub',row).append(go)
   }
   for(const box of $$('.peaks',feed))box._bars=waveform(of(box.dataset.wave)||{})
   drawWaves(feed)
   for(const img of $$('img[data-img]',feed))lendPin(img,of(img.dataset.img)).catch(()=>{})
   for(const note of $$('.roundNote',feed)){
     const film=$('video',note)
     lendPin(film,of(note.dataset.note)).then(()=>film.play()).catch(()=>{})
     note.removeAttribute('data-note')
   }
 }
 // Открепили или закрепили, пока карточка открыта.
 function freshPins(list){
   if(!pinList)return
   if(!list.length)return closeOverlay()
   if(pinList.key!==list.map(m=>m.id).join())fillPins(list)
 }
 function openPins(){
   const list=pinned(room()),base=$('main')
   if(tall||!list.length)return
   openTall({kind:'pins',label:'Закреплённые сообщения',look:'pinCard room',
     html:'<div class="paper"></div><div class="scroll pinFeed"></div><i class="pinEdge"></i><i class="pinEdge low"></i>'+
       '<header>'+ib('close','Закрыть','X','glass',22)+'<h2></h2></header><div class="pinFoot">'+btn('unpinAll','Открепить все сообщения','Открепить все сообщения')+'</div>',
     fill(card){
       const feed=$('.pinFeed',card)
       card.dataset.wallpaper=base.dataset.wallpaper||''
       for(const name of base.style)if(/photo/i.test(name))card.style.setProperty(name,base.style.getPropertyValue(name))
       pinList={el:card,urls:[]}
       fillPins(list)
       const row=$('[data-pin="'+pinShown?.id+'"]',feed)
       feed.scrollTop=row?row.offsetTop+row.offsetHeight/2-feed.clientHeight/2:feed.scrollHeight
     },
     shut(){
       const {urls}=pinList
       pinList=null
       return()=>{for(const url of urls)URL.revokeObjectURL(url)}
     }})
 }

 // ── открепить ──
 // Вопрос — только у крестика: он стоит под пальцем. Плашка уходит сразу, а вернуть закреп можно ещё пять секунд.
 const askUnpin=()=>{if(pinShown)ask({text:'Хотите открепить это сообщение?',keys:[['unpinNow:'+pinShown.id,'Открепить'],['close','Отмена','main']]})}
 function unpin(ids){
   if(!ids.length)return
   const rid=id,n=ids.length,words={one:'сообщение откреплено',few:'сообщения откреплены'}[new Intl.PluralRules('ru').select(n)]||'сообщений откреплено'
   const back=()=>{for(const mid of ids)unpinned.delete(rid+' '+mid);if(!destroyed)renderPins()}
   offerBack('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8.5 3.5h7a1 1 0 0 1 1 1c0 1.3-2 1.7-2 3.1v2.6c0 1.9 3 2.4 3 4.7a.9.9 0 0 1-.9.9H7.4a.9.9 0 0 1-.9-.9c0-2.3 3-2.8 3-4.7V7.6c0-1.4-2-1.8-2-3.1a1 1 0 0 1 1-1ZM12 15.8v4.7M4 4l16 16"/></svg>',n+' '+words,back,async()=>{
     for(const mid of ids)try{await service.act({op:'pin',room:rid,id:mid,active:false})}catch(e){unpinned.delete(rid+' '+mid);if(!destroyed){fail(e);renderPins()}}
     if(!destroyed){pendingSync=true;syncPending()}
   })
   for(const mid of ids)unpinned.add(rid+' '+mid)
   renderPins()
 }
