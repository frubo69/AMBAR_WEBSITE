// ── ход листа, как в телеграме (ставит tools/build_team_ui.py перед файлами пакета: виден им всем) ──
// Верхний экран едет вправо листом с круглыми углами, нижний под ним — втрое медленнее и чуть темнее. Палец ведёт тот же ход,
// что и нажатие, и ловит его на полпути. Так ходят чат над списком (passage.js) и карточки человека, группы и звонка — ниже.
// Под пальцем меняются только места слоёв и ни одного класса: классы заставили бы страницу пересчитать стили, первый кадр
// опоздал бы, и начало движения пропало.
const GLIDE={behind:.3,dim:.1,step:1000/120,lag:34,faint:.001,press:{speed:20.94,calm:1},loose:{speed:20.94,calm:.85}}   // пружины системы: нажали; отпустили палец
let glides=0                                                       // номер хода, 0–9: по нему приложение узнаёт свои слои
let SLIDE=null                                                     // ход в приложении; в браузере его нет

// Дорога пружины через равные отрезки времени. За место она не заходит: край листа не отрывается от края экрана.
function glideRoad(from,to,v,{speed,calm}){
 const out=[from],h=GLIDE.step/4000
 let x=from
 for(let i=0;i<240;i++){
   for(let k=0;k<4;k++){v+=(speed*speed*(to-x)-2*calm*speed*v)*h;x+=v*h}
   if((to-x)*(to-from)<=0||Math.abs(to-x)<.001&&Math.abs(v)<.03)break
   out.push(Math.max(0,Math.min(1,x)))
 }
 out.push(to)
 return out
}
function glideSpot(way,t){
 const i=Math.floor(t/GLIDE.step),k=t/GLIDE.step-i
 return i+1<way.length?way[i]+(way[i+1]-way[i])*k:way.at(-1)
}

// parts() — лист и всё, что лежит под ним; mates() — кто едет вместе с листом; shade() — тень между ними; slide — ход в приложении.
// open(p,app) — к ходу всё готово, отвечает, стоит ли клавиатура, которую приложение увезёт вбок вместе с листом;
// turning(to) — что меняется по дороге, кроме места: {ms, at(t), end()}; still() — этого больше нет, палец взял лист;
// arrived() — лист на месте; gone(v,spring,since) — палец отпустил, и лист уходит.
function makeGlide({parts,mates=()=>[],shade,slide,reduced,open=()=>false,turning=()=>null,still=()=>{},arrived,gone}){
 let trip=null                                                     // p: какая часть листа ушла, 0 — на месте, 1 — за краем
 const crew=()=>{const [sheet,...below]=parts();return [sheet,...mates(),...below]}
 const places=(s,p)=>s.moving.map((_,i)=>i>s.mates?(p-1)*GLIDE.behind*s.wide:p*s.wide)
 const sheets=s=>s.moving.slice(0,1+s.mates)
 function put(p){
   trip.p=p
   places(trip,p).forEach((x,i)=>{trip.moving[i].style.translate=x+'px'})
   shade().style.opacity=GLIDE.dim*(1-p)
 }
 // Подпись слоя для приложения (ios/STAR/Page/Passage.swift): кто едет (.008 — лист, .009 — под ним), как (0 — в руке,
 // 1 — нажали, 2 — отпустил палец, 3 — никак), номер хода, откуда и куда от места, где стоит, и скорость — в ячейках матрицы,
 // от которых плоская картинка не меняется.
 function sign(pull,from=()=>0,to=()=>0,speed=0){
   if(!slide?.isOn)return
   crew().forEach((el,i)=>{
     if(el)el.style.transform=(el.matches('.hubDock')?'translateX(-50%) ':'')
       +`matrix3d(1,0,0,0,0,1,0,0,${(i?.009:.008)+pull/1e4+glides/1e5},${to(i)/1e6},${1+speed/1e3},0,0,0,${from(i)/1e6},1)`
   })
 }
 const rest=()=>sign(3)
 function stage(p){
   const app=slide?.isOn?slide:null,hasKeys=!!open(p,!!app),moving=crew()
   glides=(glides+1)%10
   trip={wide:moving[0].clientWidth,moving,mates:mates().length,turn:0,slides:[],app,hasKeys}
   app?.go(glides,hasKeys)
   put(p);sign(0)
 }
 function clear(){
   const s=trip
   if(!s)return null
   trip=null
   stop(s)
   for(const el of s.moving)el.style.translate=''
   shade().style.opacity=''
   for(const el of sheets(s))el.style.opacity=''
   rest()
   s.app?.end(!!s.isLeaving&&s.hasKeys)
   return s
 }
 // Лист едет сам. В приложении — на его пружине: ей занятая страница не помеха. В браузере по нажатию ведёт браузер, но трогается
 // он на несколько кадров позже, чем пошли его часы, и начало пути пропало бы — поэтому lag мс лист ещё стоит. Из-под пальца
 // (since — когда он отпустил) стоять нельзя, и там ведёт страница, кадр за кадром.
 function run(to,v,spring,isTurning,since){
   const s=trip,turn=++s.turn,way=s.way=glideRoad(s.p,to,v,spring),face=isTurning?turning(to):null,isByPage=!s.app&&since!=null
   s.since=s.app?null:since??null
   const all=reduced()?0:Math.max(way.length*GLIDE.step,face?.ms||0)
   if(all&&!isByPage){
     // Тень гаснет сама: карточку тем временем убирают, и занятая страница задержала бы её на полпути.
     const how={delay:s.app?0:GLIDE.lag,duration:(way.length-1)*GLIDE.step,fill:'both'}
     s.tint=shade().animate(way.map(p=>({opacity:GLIDE.dim*(1-p)})),how)
     if(s.app)ride(to,v,spring)
     else s.slides=s.moving.map((el,i)=>el.animate(way.map(p=>({translate:places(s,p)[i]+'px'})),how))
   }
   return new Promise((done,fail)=>{
     const step=now=>{
       if(trip!==s||s.turn!==turn)return fail()
       s.since??=now+(s.app?0:GLIDE.lag)
       const t=Math.max(0,now-s.since)
       if(t>=all&&s.slides.every(a=>a.playState==='finished'||a.playState==='idle')){
         if(s.app&&all)s.p=to
         else{put(to);stop(s)}
         face?.end()
         return done()
       }
       if(isByPage)put(glideSpot(way,t))
       face?.at(t)
       requestAnimationFrame(step)
     }
     if(!all)step(0)
     else if(s.app)requestAnimationFrame(()=>requestAnimationFrame(step))   // первый кадр с подписью ещё рисуется
     else requestAnimationFrame(step)
   })
 }
 // Слой, который едет на своё место, сразу встаёт на него: приложение ведёт его оттуда, где он виден. А тот, что уезжает, стоит
 // где был, пока ход не кончится: уехавшее браузер перестал бы рисовать.
 function ride(to,v,spring){
   const s=trip,now=places(s,s.p),end=places(s,to)
   s.moving.forEach((el,i)=>{if(!end[i])el.style.translate='0px'})
   sign(spring===GLIDE.press?1:2,i=>end[i]?0:now[i],i=>end[i]?end[i]-now[i]:0,s.p===to?0:v/(s.p-to))
 }
 const stop=s=>{for(const a of s.slides)a.cancel();s.slides=[];s.tint?.cancel();s.tint=null}
 // Взяли на ходу: остановить там, где видно, и вспомнить, как быстро ехало. p — где лист, если хода ещё нет.
 function take(p=0){
   if(!trip){stage(p);return 0}
   const s=trip,way=s.way,t=s.slides.length?Math.max(0,s.slides[0].currentTime-GLIDE.lag):s.since==null?0:performance.now()-s.since
   const i=Math.floor(t/GLIDE.step),v=way&&i+1<way.length?(way[i+1]-way[i])*1000/GLIDE.step:0
   s.turn++
   put(way?glideSpot(way,t):s.p);stop(s);sign(0);still()
   s.way=null
   return v
 }
 const settle=(...how)=>run(0,...how).then(arrived,()=>{})
 // В браузере лист сперва рисуется у самого края экрана и трогается готовым: иначе начало пути ушло бы на рисование. Приложение
 // трогает его само, но находит кадром позже: до тех пор лист стоит на месте невидимым.
 function enter(){
   stage(1)
   const s=trip
   if(s.app&&!reduced())for(const el of sheets(s))el.style.opacity=GLIDE.faint
   if(s.app)return void settle(0,GLIDE.press,true)
   put(1-1/s.wide)
   requestAnimationFrame(()=>requestAnimationFrame(()=>{
     if(trip===s&&!s.isLeaving&&!s.isHeld&&!s.turn)settle(0,GLIDE.press,true)
   }))
 }
 function leave(v,spring,since){
   trip.isLeaving=true
   return run(1,v,spring,true,since)
 }
 // Палец: взял, ведёт, отпустил. То, что он прошёл, пока не было ясно, куда ведёт, лист нагоняет незаметно.
 let from=0,slack=0,past=[]
 function grab(x){
   take();trip.isHeld=true;from=trip.p*trip.wide;slack=x;past=[]
   drag(x)
 }
 function drag(x){
   if(!trip||trip.isLeaving)return
   const at=performance.now(),last=past.at(-1)
   if(last)slack*=Math.exp((last[0]-at)/45)
   past=past.filter(([t])=>at-t<90).concat([[at,x]])
   put(Math.max(0,Math.min(1,(from+x-slack)/trip.wide)))
 }
 // Уйдёт или вернётся: где лист окажется через треть секунды, если палец не остановится.
 function free(may=true){
   if(!trip||trip.isLeaving)return
   const at=performance.now(),fresh=past.filter(([t])=>at-t<90),a=fresh[0],b=fresh.at(-1)
   const v=fresh.length>1&&b[0]-a[0]>4?(b[1]-a[1])/(b[0]-a[0])*1000/trip.wide:0
   // Место — от последней точки пальца, поэтому и время от неё же: иначе лист на кадр притормозил бы.
   const since=b&&at-b[0]<24?b[0]:at
   if(may&&trip.p+v*.35>Math.min(187.5/trip.wide,.5))gone(v>1.5?v*4.25:v,GLIDE.loose,since)
   else back(v,since)
 }
 function back(v=0,since){
   if(!trip||trip.isLeaving)return
   trip.isHeld=false
   settle(v,GLIDE.loose,false,since)
 }
 // Лист уходит, а по тому, что под ним, уже нажали: у страницы он стоит там же, где стоял, а виден правее.
 const isPast=x=>!!trip?.app&&!!trip.isLeaving&&trip.since!=null&&x<trip.wide*glideSpot(trip.way,performance.now()-trip.since)
 return {get trip(){return trip},rest,clear,take,enter,leave,grab,drag,free,back,isPast}
}

// ── плеер в дороге ──
// Плеер один на весь раздел, но над чатом, списком и карточкой у него свои место и вид. Пока экраны сменяются, он у каждого
// свой, как в телеграме: один едет с верхним, другой стоит у нижнего. Чей он, сказано в data-seat (host.css).
// Двойник живёт той же минутой: линия под ним идёт, пауза видна, кончилось — гаснут оба.
function playerTwin(real){
 const el=real.cloneNode(true),part=(bar,name)=>bar.querySelector(name)
 for(const x of el.querySelectorAll('.seenOff'))x.remove()   // меню скорости, которое ещё тает
 el.inert=true;el.setAttribute('aria-hidden','true')
 const same=new MutationObserver(()=>{
   el.hidden=real.hidden
   part(el,'.pbToggle').className=part(real,'.pbToggle').className
   part(el,'.pbLine').style.cssText=part(real,'.pbLine').style.cssText
 })
 same.observe(real,{attributes:true,attributeFilter:['hidden']})
 same.observe(part(real,'.pbToggle'),{attributes:true,attributeFilter:['class']})
 same.observe(part(real,'.pbLine'),{attributes:true,attributeFilter:['style']})
 return {el,drop(){same.disconnect();el.remove()}}
}
function playerOf(amt){
 const bar=()=>amt.querySelector(':scope>.playBar')
 const look=el=>el?.matches('main')?/-day$/.test(el.dataset.wallpaper)?'day':'chat':el?.matches('.groupProfile,.profileScreen,.callProfile')?'card':'list'
 let twin=null,fading=null
 function join(){
   fading?.cancel();fading=null
   twin?.drop();twin=null
   const real=bar()
   if(real?.dataset.seat){delete real.dataset.seat;real.removeAttribute('data-join');real.style.zIndex=''}
 }
 // level — на какой высоте лежит верхний экран; isOver — настоящий плеер у верхнего, а двойник у нижнего.
 function split(sheet,below,level,isOver=false){
   join()
   for(const x of REELS)x.home()
   const real=bar()
   if(!real||real.hidden)return
   twin=playerTwin(real)
   const [upper,lower]=isOver?[real,twin.el]:[twin.el,real]
   for(const [el,page,z] of [[upper,sheet,level+1],[lower,below,level-1]]){
     el.dataset.seat=look(page)
     el.toggleAttribute('data-join',!!page?.matches('main')&&!!page.querySelector(':scope>.pinBar')?.offsetWidth)
     el.style.zIndex=z
   }
   amt.append(twin.el)
 }
 return{bar,join,split,mates:()=>twin?[twin.el]:[],
   // Карточку, что раскрывается из шапки чата, ведёт полёт (unfold.js), и плеер над ней — он же: настоящий у карточки, у чата двойник.
   lend(sheet,below,level){
     if(!twin)split(sheet,below,level,true)
     return twin&&bar()
   },
   // Полёта нет — плеер карточки просто проступает и гаснет.
   fade(sheet,below,level,isBack){
     if(isBack&&fading?.playState==='running')return fading.reverse()
     split(sheet,below,level,true)
     if(!twin)return
     const mine=fading=whenSeen(bar().animate([{opacity:isBack?1:0},{opacity:isBack?0:1}],{duration:isBack?225:325,fill:'both'}))
     mine.finished.then(()=>{if(fading===mine&&mine.playbackRate>0&&!isBack)join()},()=>{})
   }}
}

// ── место под плеер ──
// Плеер вырастает из своей середины и уходит в неё же, а экран под ним тем же ходом отдаёт ему место и забирает обратно. В пакете
// отступ рос кадр за кадром, и на каждом страница верстала всё заново: выходило пять рывков. Здесь вёрстка меняется один раз, пока
// этого не видно, а к новому месту экран едет сдвигом. В дороге места под плеер ещё нет (data-wait, deck.css) — доехали, и оно
// появляется.
function slotOf(amt,bar,signal){
 const high=40
 const at=part=>({transform:'translateY(calc(var(--pb-slot)*'+part+'))'})
 let isOn=!bar.hidden,ride=null
 const cardOf=()=>[...amt.querySelectorAll('.groupProfile,.profileScreen,.callProfile')].filter(x=>x.offsetWidth&&!COVERS.has(x)).at(-1)
 const roomOf=()=>amt.querySelector(':scope>.layout.inside[data-view=chats]>main')
 // Список чатов, контакты или звонки (reel.js). В две колонки плеер стоит над правой, и список ему места не отдаёт.
 const reelOf=()=>cardOf()||roomOf()?null:[...REELS].find(x=>x.roll.offsetWidth>=amt.clientWidth-2&&!x.roll.closest('.parting'))
 // Что плеер сдвигает на верхнем из экранов: на карточке, в чате или в списке.
 function movers(){
   const card=cardOf(),room=roomOf()
   if(card)return card.offsetWidth<amt.clientWidth-2?[]:[...card.querySelectorAll('.profileScroll>*,.profileBack,.profileEdit,.gpWrap,.gpForm>*,.gpBack,.gpEditAction,.cpTop>*')]
   if(room)return [...room.shadowRoot?.querySelectorAll('[part=up],[part=haze]')??[],...room.querySelectorAll(':scope>.pinBar')]
   return reelOf()?.below()??[]
 }
 function land(){
   if(!ride)return
   for(const a of ride.all)a.cancel()
   ride=null
   delete bar.dataset.wait
 }
 function go(){
   if(isOn===!bar.hidden)return
   isOn=!isOn
   for(const x of REELS){x.home();x.seat()}
   const done=ride?.all[0].effect.getComputedTiming().progress??1
   const from=ride?ride.from+(ride.to-ride.from)*done:isOn?0:1,to=isOn?1:0
   land()
   if(from===to||isCalm())return
   const all=movers().filter(x=>x.offsetWidth),pin=cardOf()?null:all.find(x=>x.matches('.pinBar')),reel=reelOf(),tabs=reel?.tabs()
   const run=(el,look,pseudoElement)=>whenSeen(el.animate([look(from),look(to)],{duration:DECK.ms,easing:DECK.ease,fill:'both',...pseudoElement&&{pseudoElement}}))
   const fade=p=>({opacity:p}),row=bar.querySelector('.pbRow')
   if(isOn)bar.dataset.wait=''
   const rides=pin?[
     // Закреплённое в том же чате: плеер встаёт строкой над ним, и стекло у них одно — вместе с местом растёт и оно. Всё это
     // ведёт страница, одними часами: края стекла и строки не расходятся ни на кадр.
     run(pin,p=>({top:high*p+'px',borderRadius:25-5*p+'px'})),
     run(pin,p=>({top:-high*p+'px'}),'::before'),
     run(pin,p=>({opacity:.16*p}),'::after'),
     run(bar,p=>({opacity:1,clipPath:'inset(0 0 '+high*(1-p)+'px 0)'})),
     run(row,fade)
   ]:tabs?[
     // В списке он встаёт под вкладками, и стекло у них тоже одно: растёт вниз.
     run(tabs,p=>({bottom:-high*p+'px'}),'::before'),
     run(tabs,p=>({opacity:.16*p}),'::after'),
     run(bar,p=>({opacity:1,clipPath:'inset(0 0 '+high*(1-p)+'px 0 round 0 0 20px 20px)'})),
     run(row,fade)
   ]:[
     run(bar,p=>({opacity:1,scale:String(Math.max(.001,p))})),
     run(bar,fade,'::before'),
     run(row,fade)
   ]
   if(reel)rides.push(run(reel.bar,at,'::before'))
   const mine=ride={from,to,all:[...rides,...all.filter(x=>x!==pin).map(el=>run(el,at))]}
   mine.all[0].finished.then(()=>{if(ride===mine)land()},()=>{})
 }
 const eye=new MutationObserver(go)
 eye.observe(bar,{attributes:true,attributeFilter:['hidden']})
 signal.addEventListener('abort',()=>{eye.disconnect();land()},{once:true})
}

// ── вкладки ──
// Вкладки сменяются, как в телеграме: прежняя тает поверх новой за десятую долю секунды. В пакете прежняя пропадала сразу,
// новая проступала из темноты, и экран при каждом нажатии мигал. Тает сам прежний экран, а не копия: её пришлось бы верстать.
// settle() — оставить на экране только новую.
function partTabs({layout,inbox,pane,settle}){
 let sheet=null
 return {
   get sheet(){return sheet},
   // Зовут, пока новой вкладки ещё нет. В две колонки всё остаётся как в пакете.
   take(before,next){
     const old=before==='chats'?inbox:pane
     if(old.offsetWidth<layout.clientWidth-2)return
     if(old.contains(focusedNode()))focusedNode().blur()
     sheet=old
     if(before!=='chats'&&next!=='chats'){
       // Контакты и звонки страница рисует на одном и том же месте — прежние переезжают в слой рядом.
       const list=old.querySelector('.hubScroll'),y=list?.scrollTop
       sheet=document.createElement('section')
       sheet.className=old.className
       sheet.append(...old.children)
       old.after(sheet)
       if(y)list.scrollTop=y
     }
     sheet.classList.add('parting')
   },
   end(){
     if(!sheet)return
     if(sheet===inbox||sheet===pane)sheet.classList.remove('parting')
     else sheet.remove()
     sheet=null
     settle()
   }
 }
}

// ── окна и меню уходят, а не пропадают ──
// Раздел свободен сразу же, а на прежнем месте дотаивает то, что там стояло: нажатий оно не ловит, и раздел его уже не ищет.
// Затемнение под окном — слой ::before (host.css): гаснет отдельно, ведь под общей прозрачностью стекло не размывает ничего.
const LEAVE=180,POPPED='translateY(7px) scale(.972)'               // сколько уходит; откуда окно выходит и куда уходит
const isCalm=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
const poseOf=el=>{const s=getComputedStyle(el);return {opacity:s.opacity,transform:s.transform}}   // вход мог не доиграть, окно могли тянуть пальцем
function seeOff(ghost,body,pose,to,veil,start=whenSeen,panes=[]){
 ghost.classList.add('seenOff');ghost.inert=true;ghost.removeAttribute('role')
 for(const el of ghost.querySelectorAll('[data-action]'))el.removeAttribute('data-action')
 for(const el of ghost.querySelectorAll('audio,video'))el.pause()
 const gone=()=>ghost.remove(),how={duration:LEAVE,easing:'ease-out',fill:'forwards'}
 if(ghost!==body)start(ghost.animate([{opacity:veil},{opacity:0}],{...how,easing:'ease-in-out',pseudoElement:'::before'}))
 // Под общей прозрачностью стёкла не размывают: едут вместе, а тают порознь.
 for(const el of panes)start(el.animate([{opacity:pose.opacity},{opacity:0}],how))
 start(body.animate(panes.length?[{transform:pose.transform},{transform:to}]:[pose,{opacity:0,transform:to}],how)).finished.then(gone,gone)
}
// Слой в странице остаётся, уходит то, что в нём стояло; own — уходит и сам слой; bare — затемнение остаётся следующему окну.
// Место окна закрепляем: вместе с полем ввода уходит клавиатура, и раскладка под ним съехала бы.
function clearOut(layer,to=POPPED,{own=false,bare=false,body=layer.firstElementChild}={}){
 if(layer.hidden||!body||isCalm()){if(own)layer.remove();return}
 const pose=poseOf(body),veil=bare?0:getComputedStyle(layer,'::before').opacity
 const fall=pose.transform==='none'?0:new DOMMatrixReadOnly(pose.transform).m42
 const low=getComputedStyle(layer).getPropertyValue('--team-bottom')
 const seat=body!==layer&&{position:'absolute',left:body.offsetLeft+'px',top:body.offsetTop+'px',width:body.offsetWidth+'px',height:body.offsetHeight+'px',
   right:'auto',bottom:'auto',maxHeight:'none',margin:'0',animation:'none'}
 const rolled=[...layer.querySelectorAll('.scroll')].map(el=>[el,el.scrollTop]).filter(x=>x[1])
 const ghost=own?layer:layer.cloneNode(false)
 if(!own){ghost.classList.replace('overlay','sheetOut');ghost.append(...layer.childNodes);layer.after(ghost)}
 for(const a of body.getAnimations())a.cancel()
 if(seat)Object.assign(body.style,seat);else ghost.style.setProperty('--team-bottom',low)
 for(const [el,y] of rolled)el.scrollTop=y
 // Смахнули вниз — оно и уходит вниз, с того места, где отпустили, и не замирая: оно уже едет.
 if(fall>8)seeOff(ghost,body,pose,'translateY('+(fall+50)+'px)',veil,a=>a)
 else seeOff(ghost,body,pose,to,veil)
}
// Меню и подсказка остаются в странице спрятанными — тает двойник.
function twinOut(el,to,apart=false){
 if(el.hidden||isCalm())return
 const twin=el.cloneNode(true)
 twin.style.animation='none';el.after(twin)
 seeOff(twin,twin,poseOf(el),to,0,whenSeen,apart?[...twin.children]:[])
}

// ── карточки человека, группы и звонка ──
// Открытая с нажатия на строку приезжает справа, как чат, и за пальцем уходит листом. Открытая из шапки чата из неё и раскрылась,
// и за пальцем складывается обратно (unfold.js). Вести можно откуда угодно. В две колонки всё остаётся как в пакете.
const SHEETS=new WeakMap()
const sheetOf=el=>SHEETS.get(el)
// may() — карточку сейчас можно смахнуть; away() — пакет убирает её и то, что с ней связано.
function makeSheet(el,{may,away}){
 const amt=el.closest('#amt'),layout=amt.querySelector(':scope>.layout'),shade=document.createElement('i')
 // Что под карточкой: карточка группы, открытый чат или страница с вкладками.
 const under=(()=>{
   const pick=s=>[...layout.querySelectorAll(s)].filter(x=>x!==el&&x.offsetWidth)
   const card=pick(':scope>.groupProfile'),chat=pick(':scope.inside[data-view=chats]>main')
   return card.length?card:chat.length?chat:pick(':scope>:is(.hubPane,.inbox,.hubDock)')
 })()
 const isPush=!under[0]?.matches('main')
 const player=playerOf(amt),level=el.matches('.groupProfile')?6:12
 shade.className='passShade'
 shade.style.zIndex=level
 el.before(shade)
 // Нижний экран отведён влево, и у правого края, за углом карточки, было бы видно то, что лежит ещё глубже.
 const floor=under[0]?.matches('main,.groupProfile')?document.createElement('i'):null
 if(floor){floor.className='passFloor';floor.style.zIndex=getComputedStyle(under[0]).zIndex-1;layout.append(floor)}
 let exit=null
 const calm=()=>matchMedia('(prefers-reduced-motion: reduce)').matches
 const fits=()=>!!globalThis.CSS?.supports?.('translate','1px')&&el.clientWidth>=amt.clientWidth-2
 const edge=on=>{if(!SLIDE?.isOn)el.style.borderRadius=on?'var(--corner,0px)':''}
 const glide=makeGlide({parts:()=>[el,...under,player.bar()],mates:player.mates,shade:()=>shade,slide:SLIDE,
   reduced:calm,
   open(){edge(true);player.split(el,under[0],level)},arrived:()=>clear(),gone:go})
 function clear(){glide.clear();edge(false);player.join()}
 // Сперва лист трогается, а пакет убирает карточку следом: он заново включает то, что под ней, и страница на это время
 // замирает. Приложению это не помеха, а в браузере кадры ведёт она сама — там уборка ждёт конца.
 function go(v,spring,since,isAtOnce=false){
   exit=glide.leave(v,spring,since).catch(()=>{})
   if(isAtOnce)away()
   else if(SLIDE?.isOn)requestAnimationFrame(()=>requestAnimationFrame(away))
   else exit.then(away)
 }
 // «Назад»: уехать, откуда бы карточка ни стояла. Открытую полётом фото уносит он же, если её не держат. forSearch — и ей
 // уехать вбок: в шапке чата уже строка поиска, и чат под карточкой нужен сейчас же — печатать.
 function leave(forSearch=false){
   if(!fits()||exit||!isPush&&!glide.trip&&!forSearch)return false
   go(glide.take(),GLIDE.press,undefined,forSearch)
   return true
 }
 let d=null
 const own='input,textarea,select,[contenteditable],[role=tablist],.gpMenu,.profileMenu,.rowMenu'
 const on=(name,run)=>el.addEventListener(name,run)
 on('pointerdown',e=>{
   if(!d&&!exit&&e.isPrimary&&!e.button&&fits()&&may()&&!e.target.closest(own))d={id:e.pointerId,x:e.clientX,y:e.clientY}
 })
 on('pointermove',e=>{
   if(d?.id!==e.pointerId)return
   if(!d.isOn&&e.pointerType==='mouse'&&!e.buttons){d=null;return}   // кнопку отпустили за окном
   const x=e.clientX-d.x,y=e.clientY-d.y
   if(d.isOn)return d.hold?d.hold.drag(x,y):glide.drag(x)
   if(Math.max(Math.abs(x),Math.abs(y))<7)return
   if(x<=1.24*Math.abs(y)){d=null;return}
   d.isOn=true
   el.setPointerCapture(e.pointerId)
   d.hold=isPush||glide.trip?null:holdProfile(el,under[0],d)
   if(d.hold)return d.hold.drag(x,y)
   settleProfile(el)
   glide.grab(x)
 })
 const end=e=>{
   // Карточка забрала палец у того, на что он лёг, — об этом он тоже сообщает, но палец-то на месте.
   if(d?.id!==e.pointerId||e.type==='lostpointercapture'&&e.target!==el)return
   const was=d,isUp=e.type==='pointerup'
   d=null
   if(was.hold){if(was.hold.free(isUp))away()}
   else if(was.isOn)isUp?glide.free():glide.back()
 }
 for(const name of ['pointerup','pointercancel','lostpointercapture'])on(name,end)
 const sheet={fits,leave,clear,isPush,
   enter(){glide.enter();return {finished:Promise.resolve(),cancel:clear}},
   exit:()=>exit&&{finished:exit,cancel:clear},
   bar(isOn){
     if(isOn)return fits()&&!isPush?player.lend(el,under[0],level):null
     player.join()
   },
   fade(isBack){if(fits()&&!isPush&&!calm())player.fade(el,under[0],level,isBack)},
   drop(){clear();shade.remove();floor?.remove();SHEETS.delete(el)}}
 SHEETS.set(el,sheet)
 glide.rest()
 return sheet
}
// Из карточки открыли чат: он приедет прямо на неё. Пакет убирает карточку сразу, и до чата мелькали бы страницы под ней,
// поэтому до его приезда она лежит на месте картинкой. cover — та, что ещё ждёт чата; дальше её ведёт он (passage.js).
const COVERS=new WeakMap()
let COVER=null
function coverWith(el){
 if(COVER||!el||document.hidden||!sheetOf(el)?.fits()||matchMedia('(prefers-reduced-motion: reduce)').matches)return !!COVER
 const [floor,shade]=['passFloor','passShade'].map(name=>Object.assign(document.createElement('i'),{className:name}))
 const cover=COVER={el,floor,shade,last:[],lift(level){for(const x of [floor,el,shade])x.style.zIndex=level}}
 sheetOf(el).drop()
 shade.style.pointerEvents='auto'                                  // по картинке не нажать — и по тому, что под ней, тоже
 el.before(floor);el.after(shade)
 cover.lift(getComputedStyle(el).zIndex)
 cover.gone=new Promise(done=>cover.last.push(done))
 COVERS.set(el,cover)
 return true
}
function uncover(cover=COVER){
 if(!cover)return
 if(cover===COVER)COVER=null
 COVERS.delete(cover.el)
 for(const x of [cover.floor,cover.shade,cover.el])x.remove()
 for(const run of cover.last)run()
}
// Пакет убирает карточку; last — чем он закончил бы. Картинкой под чатом она досмотрена позже.
function putAway(el,last=()=>{}){
 sheetOf(el)?.drop()
 const cover=COVERS.get(el)
 if(cover)return void cover.last.push(last)
 last();el.remove()
}
// Пакет просит движение для карточки. Ход ведёт своё сам, остальное — за полётом и пакетом.
function sheetMotion(page,isClosing){
 if(COVERS.has(page))return {finished:COVERS.get(page).gone,cancel(){}}
 const sheet=sheetOf(page)
 if(!sheet?.fits())return null
 return isClosing?sheet.exit():sheet.isPush?sheet.enter():null
}
// Где карточка стоит из-за пальца у пакета. Подпись слоя для приложения — тоже transform, но с места она не сдвигает.
const pulledAside=page=>sheetOf(page)?.fits()?'':page.style.transform
