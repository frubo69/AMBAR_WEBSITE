// ── карточка раскрывается из шапки чата (ставит tools/build_team_ui.py перед файлами пакета) ──
// Как в телеграме: плашка с именем сама вырастает в карточку и тут же темнеет, фото дугой летит из шапки на своё место, имя
// опускается и растёт, остальное проступает следом. Назад — тем же путём, только гаснет всё в другом порядке. Смахнули вбок —
// карточка сжимается вокруг пальца и идёт за ним, а чат под ней стоит; отпустили — складывается в плашку прямо оттуда или
// возвращается во весь экран.
// Что где стоит, решает одна минута t: 0 — ещё плашка, 1 — карточка во весь экран. Ведёт её пружина и на краях чуть заносит.
const UNFOLD={
 open:{ms:440,bounce:.28},shut:{ms:400,bounce:.22},back:{ms:400,bounce:.12},   // раскрыть; сложить; вернуть из-под пальца
 corner:44,                                                        // углы карточки там, где у экрана своих нет
 rise:140,knock:7,                                                 // занесло за плашку — она чуть выше; фото задело её — отскочила
 shrink:.7,least:.45,fade:.35,                                     // под пальцем: на сколько сжимается, меньше чего нельзя, когда погасли кнопки
 enough:.3,fling:300}                                              // отпустили дальше этой доли экрана или бросили — складывается
const FRAME=1000/60
const mix=(a,b,x)=>a+(b-a)*x
const lead=x=>x+.8*x*(1-x)                                         // тот же путь, но первая половина быстрее
const ramp=(t,from,to)=>{const x=Math.max(0,Math.min(1,(t-from)/(to-from)));return x*x*(3-2*x)}
const inside=t=>Math.max(0,Math.min(1,t))
// Минуты от from до to через равные шестидесятые доли секунды. speed — как быстро минута уже идёт, за мс.
function ticks(from,to,{ms,bounce},speed=0){
 const pace=2*Math.PI/ms,calm=pace*(1-bounce),beat=Math.sqrt(pace*pace-calm*calm)
 const a=from-to,b=(speed+calm*a)/beat,far=Math.hypot(a,b),way=[]
 for(let s=0;s<1500&&(!s||far*Math.exp(-calm*s)>.002);s+=FRAME)way.push(to+Math.exp(-calm*s)*(a*Math.cos(beat*s)+b*Math.sin(beat*s)))
 return [...way,to]
}
// Движение по кадрам: слои, что едут навстречу друг другу, так не расходятся ни на точку. Кадр, которому минута не нужна,
// неподвижен — ему хватит начала и конца.
const film=(way,frame)=>frame.length?way.map(t=>frame(t)):[frame(),frame()]
const longOf=way=>(way.length-1)*FRAME
// Где минута сейчас и как быстро идёт. ahead — пока новое движение дойдёт до экрана, прежнее уедет ещё немного.
function minuteOf({way,surface},ahead=30){
 const at=Math.min(way.length-1,((surface.currentTime||0)+ahead)/FRAME),i=Math.min(way.length-2,Math.floor(at))
 return {t:mix(way[i],way[i+1],at-i),speed:(way[i+1]-way[i])/FRAME}
}
// Сжатая карточка: во сколько раз и куда сдвинута. partOf — какая доля этого ещё держится.
const partOf=({s,x,y},share)=>({s:1-(1-s)*share,x:x*share,y:y*share})
const matrixOf=({s,x,y})=>`matrix(${s},0,0,${s},${x},${y})`

// Содержимое карточки лежит в четырёх вложенных слоях, у каждого свой угол. В дороге слои съезжают к плашке и срезают
// карточку по краям, а содержимое едет на столько же навстречу — и стоит. Вокруг них ещё один: его сжимает и двигает палец.
// В покое это обычные слои во всю карточку.
function panesOf(scroll){
 const seat=scroll.closest('.unSeat')
 if(!seat){
  const make=name=>Object.assign(document.createElement('div'),{className:name})
  const y=scroll.scrollTop,card=make('unCard'),panes=[0,1,2,3].map(()=>make('unPane')),inner=make('unSeat')
  scroll.before(card)
  card.append(make('unShade'))
  panes.reduce((outer,el)=>(outer.append(el),el),card)
  panes[3].append(make('unGlass'),make('unVeil'),inner)
  inner.append(scroll)
  if(y)scroll.scrollTop=y
  return panesOf(scroll)
 }
 const card=seat.closest('.unCard'),one=name=>card.querySelector('.'+name)
 return {card,seat,panes:[...card.querySelectorAll('.unPane')],shade:one('unShade'),glass:one('unGlass'),veil:one('unVeil')}
}
// Куда сдвинуть слои и содержимое, чтобы срезать карточку слева, сверху, справа и снизу.
const ROADS=[(l,t,r,b)=>[l,t],(l,t,r,b)=>[-l-r,0],(l,t,r,b)=>[l+r,-t-b],(l,t,r,b)=>[-l-r,0],(l,t,r,b)=>[r,b]]
const roadOf=(i,cut)=>({translate:ROADS[i](...cut).map(v=>v+'px').join(' ')})

// Откуда карточка раскрывается и куда складывается. null — не из чего: чат ещё едет, в нём ищут, карточку правят.
function sceneOf(page,room){
 const head=room?.matches('main.room:not(.tsActive,.themeEditing)')?room.querySelector(':scope>header'):null,plate=head?.querySelector('.identity')
 const scroll=page.querySelector('.profileScroll,.gpScroll'),area=page.getBoundingClientRect(),k=area.width/page.offsetWidth
 if(!plate||!scroll||!k||isCalm()||pulledAside(page)||page.matches('.personEditor')||page.querySelector('.gpEditor:not([hidden])'))return null
 const W=page.offsetWidth,H=page.offsetHeight
 const boxOf=rect=>({x:(rect.left-area.left)/k,y:(rect.top-area.top)/k,w:rect.width/k,h:rect.height/k})
 const box=el=>boxOf(el.getBoundingClientRect()),from=box(plate)
 if(!from.w||from.x<-1||from.x+from.w>W+1)return null
 const seen=s=>{const el=head.querySelector(s);return el?.offsetWidth?el:null}
 // Углы у карточки — как у экрана. Где у экрана их нет, слои доходят чуть дальше краёв, и углы уходят за них сами.
 const screen=parseFloat(getComputedStyle(page).getPropertyValue('--corner'))||0,corner=screen||UNFOLD.corner,out=screen?0:Math.ceil(corner*.3)
 return {page,head,plate,button:seen('.chatAvatar'),arrow:seen('.back'),
  back:page.querySelector('.profileBack,.gpBack'),edit:page.querySelector('.profileEdit,.gpEditAction'),
  area,k,W,H,boxOf,box,from,corner,out,...panesOf(scroll)}
}
// Карточка в дороге или в руке: слои режут её по краям, а шапка чата под ней отдала ей плашку и фото.
function takeUp({page,head,corner,out}){
 page.style.setProperty('--un-corner',corner+'px')
 page.style.setProperty('--un-out',out+'px')
 page.classList.add('unfolding')
 head.classList.add('lent')
}
function putDown(page,head){
 if(profileFlights.has(page)||HOLDS.has(page))return
 page.classList.remove('unfolding')
 head.classList.remove('lent')
 sheetOf(page)?.bar(false)
}

const profileFlights=new WeakMap(),HOLDS=new WeakMap()
function landFlight(page){
 const flight=profileFlights.get(page)
 if(!flight)return
 profileFlights.delete(page)
 for(const el of flight.twins)el.remove()
 for(const a of flight.animations)a.cancel()
 putDown(page,flight.head)
}
function settleProfile(page){
 landFlight(page)
 HOLDS.get(page)?.end()
}
function teamProfileMotion(motion,page,room,closing=false){
 editFades.get(page)?.finish()
 // Чат под карточкой выключают, когда она раскрылась, и включают, едва она легла в плашку, не дожидаясь, пока та замрёт: это
 // пересчёт стилей всей ленты, и на него встал бы самый первый кадр. Закрывает она его и так с самого начала.
 const mute=()=>{if(room)room.inert=page.isConnected&&!page.inert||!!room.parentElement.querySelector('.overlay:not([hidden])')}
 const own=sheetMotion(page,closing)
 if(own){mute();return own}
 let surface=closing&&room&&!pulledAside(page)?profileFlights.get(page)?.surface:null
 if(surface&&surface.playState!=='finished'){
  // «Назад», пока карточка ещё раскрывается. Ещё не тронулась — её просто нет.
  if(!surface.currentTime){settleProfile(page);mute();return}
  surface=turnBack(motion,page)
 }else{
  landFlight(page)
  surface=unfold(motion,page,room,closing)
 }
 if(!surface){
  settleProfile(page);mute()
  sheetOf(page)?.fade(closing)
  return teamPageMotion(motion,page,closing)
 }
 const {way}=profileFlights.get(page)
 if(closing)afterSeen(()=>setTimeout(mute,way.findIndex(t=>t<.02)*FRAME))
 surface.finished.then(mute,mute)
 return surface
}
// Карточка идёт обратно с того места, где сейчас, и не замирая. Это новое движение, а не прежнее с обратной скоростью: то вела
// бы страница, а не система, и занятая страница перескакивала бы через полпути.
function turnBack(motion,page){
 const flight=profileFlights.get(page),hold=HOLDS.get(page),{t,speed}=minuteOf(flight)
 hold?.stop(inside(t))
 const way=ticks(t,0,UNFOLD.shut,speed),runs=[...flight.runs,...hold?.runs()??[]]
 const animations=runs.map(([el,frame,how])=>motion(el,film(way,frame),longOf(way),how))
 profileFlights.set(page,{...flight,way,surface:animations[0],animations,runs})
 for(const a of flight.animations)a.cancel()
 return animations[0]
}
// Сделать, когда карточка уже едет: её ведёт система, и занятая страница ей не помеха.
const onTheWay=fn=>afterSeen(()=>requestAnimationFrame(()=>requestAnimationFrame(fn)))
const STEADY={id:'team-page',easing:'linear',fill:'both'},BEFORE={pseudoElement:'::before'}
// Насколько видно содержимое карточки.
const cardSeen=isBack=>t=>isBack?1-ramp(1-t,0,.25):ramp(t,.45,.9)
function unfold(motion,page,room,isBack){
 const hold=HOLDS.get(page)
 hold?.stop()                                                      // смахнули: складывается оттуда, где отпустили
 const it=sceneOf(page,room)
 if(!it)return null
 const {head,plate,button,arrow,back,edit,card,panes,seat,glass,veil,W,H,box,boxOf,from,corner,out}=it
 const middle=b=>({x:b.x+b.w/2,y:b.y+b.h/2}),hub=middle(from)

 // Сперва всё измерить: после первого же движения каждый замер заставил бы страницу считать стили заново.
 const photo=page.querySelector('.personPhoto,.gpPhoto'),source=button?.querySelector('.ava'),socket=button&&box(button)
 const big=photo&&box(photo),small=source&&box(source),isFlying=!!(big?.w&&small?.w&&big.y>=-1&&big.y+big.h<=H+1)
 const look=getComputedStyle(plate,'::before'),pane={tint:look.backgroundColor,isClear:(look.backdropFilter||look.webkitBackdropFilter||'none')!=='none'}
 const letter=source&&(({fontSize,fontWeight})=>({fontSize,fontWeight}))(getComputedStyle(source))
 const aside=back&&arrow?(a=>(b=>[a.x-b.x,a.y-b.y])(middle(box(back))))(middle(box(arrow))):[0,0]
 const lineOf=el=>{
  const range=document.createRange()
  range.selectNodeContents(el)
  const line=boxOf(range.getBoundingClientRect()),own=box(el)
  return line.w>own.w+1?{...line,x:own.x,w:own.w}:line            // длинное имя в плашке обрезано
 }
 const lines=[['.profileName,.gpName','strong'],['.profileSeen,.gpStatusLine','small']].map(([mine,its])=>{
  const el=page.querySelector(mine),src=plate.querySelector(its),was=src&&lineOf(src)
  if(!was?.w)return null
  const now=el&&lineOf(el),isHere=!!now?.w&&now.y>=0&&now.y+now.h<=H     // имя могли и прокрутить за край
  const style=getComputedStyle(src),ink=getComputedStyle(src.querySelector('*')||src).color,light=isHere?getComputedStyle(el).color:ink
  const face=Object.fromEntries(['fontFamily','fontSize','fontWeight','fontVariantNumeric','lineHeight','letterSpacing','textAlign'].map(name=>[name,style[name]]))
  return {el,src,was,now,isHere,ink,light,face,place:box(src)}
 }).filter(Boolean)

 const way=isBack?ticks(1,0,UNFOLD.shut):ticks(0,1,UNFOLD.open),animations=[],runs=[],twins=[]
 const run=(el,frame,extra)=>{
  const how={...STEADY,...extra},a=el&&motion(el,film(way,frame),longOf(way),how)
  if(a){animations.push(a);runs.push([el,frame,how])}
  return a
 }
 const hide=el=>run(el,()=>({opacity:0}))
 const twin=(el,style)=>{
  el.setAttribute('aria-hidden','true')
  Object.assign(el.style,style)
  card.append(el);twins.push(el)
  return el
 }
 const spot=b=>({left:b.x+'px',top:b.y+'px',width:b.w+'px',height:b.h+'px'})
 // Когда что проступает и когда гаснет: туда — по пройденному, обратно — по тому, сколько уже сложилось.
 const phase=(open,shut)=>t=>isBack?1-ramp(1-t,...shut):ramp(t,...open)
 const seen=cardSeen(isBack),dark=phase([.06,.45],[.3,.85]),tone=phase([.1,.45],[.3,.8]),own=phase([.25,.6],[0,.14])
 const bars=()=>1-(HOLDS.get(page)?.fade||0)                       // под пальцем кнопки уже погасли настолько
 const posed=(r,t)=>HOLDS.get(page)?.place(r,t)??r

 // Фото: из шапки дугой на своё место — сперва вбок, потом вниз. Вокруг него его стеклянное кольцо.
 const landing=isFlying?(big.w-small.w)/small.w:0,ring=isFlying?socket.w-small.w:0
 const photoAt=t=>{
  const x=Math.max(-.06,Math.min(1.06,t)),a=middle(small),b=middle(big)
  return {x:mix(a.x,b.x,1-(1-x)**2),y:mix(a.y,b.y,Math.max(0,x)**2.4),size:mix(small.w,big.w,x)}
 }
 const ringAt=t=>{const p=photoAt(t),w=p.size+ring*(1-inside(t));return {x:p.x-w/2,y:p.y-w/2,w,h:w}}
 // Плашка, карточка и всё, что между ними. Бока и верх идут впереди, низ догоняет.
 let hit=2
 const knock=t=>{const s=(t-hit)*UNFOLD.open.ms/1000;return isBack||s<=0?0:-UNFOLD.knock*Math.exp(-7*s)*Math.sin(26*s)}
 const cardAt=t=>{
  const fill=Math.max(0,t),side=lead(fill),less=Math.min(0,t),push=knock(t)*(1-.7*inside(t)),thin=Math.abs(push)
  const l=mix(from.x,0,side)+push+.35*thin,r=mix(from.x+from.w,W,side)+push-.35*thin
  const a=mix(from.y,0,side)-.3*thin,b=mix(from.y+from.h,H,fill)+.3*thin,s=1+landing*less
  return {x:(l+r)/2-(r-l)*s/2,y:(a+b)/2-(b-a)*s/2+UNFOLD.rise*less,w:(r-l)*s,h:(b-a)*s}
 }
 // Летящее фото задевает плашку, и она отскакивает.
 if(isFlying&&!isBack)for(let i=0;i<=200;i++){
  const c=cardAt(i/200),r=ringAt(i/200)
  if(r.x-c.x-c.w>6)continue
  if(r.y+r.h>c.y&&r.y<c.y+c.h)hit=i/200
  break
 }
 // Плашка ниже, чем два угла карточки: у самой плашки слои чуть шире неё, чтобы углы не задели имя, а стекло на это время — её
 // собственное.
 const cut=t=>{
  const c=cardAt(t),edge=out*Math.max(1-lead(inside(t)),Math.min(1,5*(1-bars())))-corner*.3*(1-ramp(t,.03,.12))
  // Занесло за край экрана — там резать нечего. Меньше нуля нельзя: слои величиной с экран, и низ, уйдя за него, утащил бы верх.
  return [c.x+edge,c.y+edge,W-c.x-c.w+edge,H-c.y-c.h+edge].map(v=>Math.max(0,v))
 }
 takeUp(it)
 const surface=run(panes[0],t=>roadOf(0,cut(t)))
 if(!surface){putDown(page,head);return null}
 ;[...panes.slice(1),seat].forEach((el,i)=>run(el,t=>roadOf(i+1,cut(t))))
 run(veil,t=>({opacity:dark(t)}))

 // Стекло: сперва растёт сама плашка, дальше — стекло карточки под темнотой. Обратно наоборот.
 const isCard=t=>ramp(t,.05,.16)
 glass.style.background=pane.tint
 glass.classList.toggle('isClear',pane.isClear)
 run(glass,t=>({opacity:isCard(t)}))
 const fit=(r,home)=>`translate(${r.x+r.w/2-home.x-home.w/2}px,${r.y+r.h/2-home.y-home.h/2}px) scale(${r.w/home.w},${r.h/home.h})`
 run(plate,t=>({opacity:1-isCard(t),transform:fit(posed(cardAt(t),t),from)}),BEFORE)

 // Имя и строка под ним едут из плашки в карточку. Слова в плашке и в карточке свои: сошлись в ширину — и одни проступают
 // поверх других раньше, чем те погаснут, поэтому надпись не бледнеет.
 let ride=()=>0                                                    // на сколько ниже своего места всё, что под именем
 for(const {el,src,was,now,isHere,ink,light,face,place} of lines){
  const a=middle(was),b=isHere?middle(now):a
  const pose=(t,w,home)=>{
   const fill=Math.max(0,t),less=Math.min(0,t),s=1+landing*less,x=mix(a.x,b.x,fill)+knock(t)*(1-inside(t)),y=mix(a.y,b.y,fill)
   return {transform:`translate(${hub.x+(x-hub.x)*s-home.x}px,${hub.y+(y-hub.y)*s+UNFOLD.rise*less-home.y}px) scale(${(isHere?mix(was.w,now.w,fill):was.w)/w*s})`}
  }
  if(isHere){
   ride=t=>(a.y-b.y)*(1-Math.max(0,t))
   run(el,t=>({...pose(t,now.w,b),opacity:ramp(t,.3,.5)}))
  }
  // Слова плашки летят поверх карточки, а на своём месте их на это время нет. Чат бывает светлым, карточка всегда тёмная: тогда
  // у них два цвета, и один тает в другой.
  const isDusk=Math.abs(shadeOf(light)-shadeOf(ink))>90
  for(const color of isDusk?[ink,light]:[ink]){
   const words=document.createElement('div')
   words.className='unText';words.textContent=src.textContent
   twin(words,{...face,...spot(place),color,transformOrigin:`${a.x-place.x}px ${a.y-place.y}px`})
   run(words,t=>({...pose(t,was.w,a),opacity:(1-(isHere?ramp(t,.5,.7):ramp(t,.05,.3)))*(!isDusk?1:color===light?tone(t):1-tone(t))}))
  }
  hide(src)
 }

 // Само фото на своих местах спрятано, летят двойники: поверх того, что в карточке, — то, что в шапке, и к ней оно уже одно.
 if(isFlying){
  const fly=(el,home,style,frame)=>{
   el=twin(el.cloneNode(true),{...spot(home),...style})
   el.classList.add('unPhoto')
   const c=middle(home)
   run(el,t=>{const p=photoAt(t);return {transform:`translate(${p.x-c.x}px,${p.y-c.y}px) scale(${p.size/home.w})`,...frame?.(t)}})
  }
  fly(photo.parentElement,big)
  fly(source,small,letter,t=>({opacity:1-ramp(t,0,.3)}))
  hide(photo);hide(source)
  run(button,t=>({opacity:1-ramp(t,.75,.97),transform:fit(posed(ringAt(t),t),socket)}),BEFORE)
 }else if(button){
  const come=t=>({opacity:1-ramp(t,.05,.3)})
  run(source,come);run(button,come,BEFORE)
 }

 // Остальное едет вместе с именем и проступает, кнопки — одна за другой.
 for(const el of page.querySelectorAll('.profileActions,.profileData,.profileLibraryNotice,.personLibrary,.gpActions,.gpTabs,.gpBody')){
  const isRow=el.matches('.profileActions,.gpActions')
  if(!el.hidden)run(el,t=>({transform:`translate(0,${ride(t)}px)`,...isRow?{}:{opacity:seen(t)}}))
 }
 page.querySelectorAll('.profileActions>*,.gpActions>*').forEach((el,i)=>run(el,t=>{
  const x=isBack?1-ramp(1-t,0,.3):ramp(t,.5+i*.04,Math.min(.92+i*.04,1))
  return {opacity:x,transform:`translate(0,${14*(1-x)}px) scale(${mix(.7,1,x)})`}
 }))
 // «Назад» стоит там же, где в чате, и одно тает в другом; «Править» проступает из размытия; плеер — вместе с содержимым.
 run(back,t=>{const far=1-lead(inside(t));return {opacity:tone(t)*bars(),translate:`${aside[0]*far}px ${aside[1]*far}px`}})
 run(edit,t=>({opacity:own(t)*bars(),filter:`blur(${8*(1-own(t)*bars())}px)`}))
 run(sheetOf(page)?.bar(true),t=>({opacity:seen(t)*bars()}))
 for(const [el,frame] of hold?.runs()??[])run(el,frame)

 profileFlights.set(page,{head,way,surface,animations,runs,twins})
 const done=()=>{if(profileFlights.get(page)?.surface===surface)isBack?settleProfile(page):landFlight(page)}
 surface.finished.then(done,done)
 return surface
}
// Насколько цвет светлый, 0–255.
function shadeOf(color){
 const [r,g,b]=(color.match(/[\d.]+/g)||[0,0,0]).map(Number)
 return .3*r+.59*g+.11*b
}

// ── карточка в руке ──
// Палец ведёт её вбок, а она сжимается вокруг него: точка, на которую он лёг, так под ним и остаётся. «Назад» и «Править» стоят
// в шапке и тают, под ними уже кнопки чата; плашки с именем и фото там ещё нет — они в карточке.
// Вернёт null, если раскрывалась карточка не из шапки: такую смахивают листом (glide.js).
function holdProfile(page,room,finger){
 const old=HOLDS.get(page)
 if(old)return old.take(finger)
 const it=sceneOf(page,room)
 if(!it)return null
 const {head,plate,button,back,edit,card,shade,panes,seat,area,k,W,out}=it,bar=sheetOf(page)?.bar(true),still={s:1,x:0,y:0}
 let at=still,fade=0,top=1,ride=null,base,anchor,slack,past
 // Вид в руке. Там, где у экрана углов нет, у карточки они появляются, едва она сдвинулась.
 const looks=(at,fade)=>[[card,{transform:matrixOf(at)}],[shade,{opacity:fade}],[back,{opacity:1-fade}],[edit,{opacity:1-fade,filter:`blur(${8*fade}px)`}],[bar,{opacity:1-fade}],
  ...out?[...panes,seat].map((el,i)=>[el,roadOf(i,Array(4).fill(out*Math.min(1,fade*5)))]):[]].filter(([el])=>el)
 const show=()=>{for(const [el,style] of looks(at,fade))Object.assign(el.style,style)}
 const bare=()=>{for(const [el,style] of looks(still,0))for(const name in style)el.style[name]=''}
 // Сколько сжатия ещё держится, когда карточка складывается: к плашке его нет совсем.
 const share=t=>inside(t)*(2-inside(t))/top
 const hidden=[[plate,BEFORE],[plate.firstElementChild],[button,BEFORE],[button?.querySelector('.ava')]]
  .map(([el,how])=>el?.animate([{opacity:0},{opacity:0}],{duration:1,fill:'both',...how}))
 const hold={
  get fade(){return fade},
  take({x,y}){
   hold.stop()
   base={at,fade,share:1};anchor={x:(x-area.left)/k,y:(y-area.top)/k};past=[];slack=null
   show()
   return hold
  },
  drag(x,y){
   const now=performance.now(),last=past.at(-1)
   // То, что палец прошёл, пока не было ясно, куда он ведёт, карточка нагоняет незаметно.
   slack??={x,y}
   if(last){const left=Math.exp((last[0]-now)/45);slack.x*=left;slack.y*=left;base.share*=left}
   past=past.filter(([t])=>now-t<90).concat([[now,x]])
   const dx=(x-slack.x)/k,dy=(y-slack.y)/k,far=Math.max(0,dx),s=Math.max(UNFOLD.least,1-UNFOLD.shrink*far/W),was=partOf(base.at,base.share)
   at={s:s*was.s,x:anchor.x*(1-s)+(dx<0?dx*.25:dx)+s*was.x,y:anchor.y*(1-s)+dy+s*was.y}
   fade=Math.max(Math.min(1,far/(W*UNFOLD.fade)),base.fade*base.share)
   show()
  },
  // Отпустили: true — пора складывать, иначе возвращается сама.
  free(isUp){
   const now=performance.now(),fresh=past.filter(([t])=>now-t<90),a=fresh[0],b=fresh.at(-1)
   const v=fresh.length>1&&b[0]-a[0]>4?(b[1]-a[1])/(b[0]-a[0])*1000/k:0,x=(past.at(-1)?.[1]||0)/k
   if(isUp&&(x>W*UNFOLD.enough||v>UNFOLD.fling&&x+v*.499>W/2))return true
   const way=ticks(1,0,UNFOLD.back),films=way.map(w=>looks(partOf(at,w),fade*w))
   const all=films[0].map(([el],i)=>whenSeen(el.animate(films.map(f=>f[i][1]),{duration:longOf(way),easing:'linear',fill:'both'})))
   const mine=ride={way,surface:all[0],all}
   mine.surface.finished.then(()=>{if(ride===mine)hold.end()},()=>{})
   return false
  },
  // Замереть, где видно, и снять с карточки сжатие: её сейчас будут мерить или поведут дальше. from — минута, с которой сложится.
  stop(from=1){
   if(ride){
    const {t}=minuteOf(ride,0)
    at=partOf(at,t);fade=Math.max(0,fade*t)
    for(const a of ride.all)a.cancel()
    ride=null
   }
   top=from*(2-from)
   bare()
  },
  place(r,t){const p=partOf(at,share(t));return {x:p.x+p.s*r.x,y:p.y+p.s*r.y,w:p.s*r.w,h:p.s*r.h}},
  runs:()=>[[card,t=>({transform:matrixOf(partOf(at,share(t)))}),STEADY],[shade,t=>({opacity:fade*share(t)*ramp(t,.8,1)}),STEADY]],
  end(){
   if(HOLDS.get(page)!==hold)return
   HOLDS.delete(page)
   for(const a of [...hidden,...ride?.all??[]])a?.cancel()
   ride=null
   bare();putDown(page,head)
  }}
 HOLDS.set(page,hold)
 takeUp(it)
 return hold.take(finger)
}
