 // ── переход между списком и чатом, как в телеграме (наш кусок внутри chat.js, ставит tools/build_team_ui.py) ──
 // Чат и список под ним ведёт общий ход (glide.js), а шапка стоит: её кнопки перетекают в кнопки списка. Рядом со списком чат не
 // ездит: там остаётся вид пакета. Всё тяжёлое сделано заранее, пока чат открыт: список уже лежит под ним, двойники шапок ждут
 // нарисованные над экраном.
 const passage=(()=>{
   const ASIDE='0 -130px'
   let kit=null,wait=0,rest=0,watch=null,cover=null                 // cover — карточка, на которую чат едет вместо списка
   const player=playerOf(root)
   const glide=makeGlide({parts:()=>[$('main'),...cover?[cover.el]:[$('.inbox'),$('.hubDock')],player.bar()],mates:player.mates,
     shade:()=>(cover||kit).shade,slide:host.slide,reduced:()=>reduced(),
     open,turning,still(){if(!cover)show(0)},arrived(){clear();soon()},gone:out})
   const fits=()=>{
     const main=$('main')
     return !!main&&!!globalThis.CSS?.supports?.('translate','1px')&&main.clientWidth>=main.parentElement.clientWidth-2
   }
   const listKeys=()=>$$('.layout>.inbox>.ibhead>:not(h1),.layout>.inbox>.reelRest')   // кнопки самого списка: пока чат открыт, за них стоят двойники
   const made=(tag,name)=>{const el=document.createElement(tag);el.className=name;return el}
   // Список лежит под открытым чатом целиком: его кнопок не видно сквозь стекло шапки, и вслух он не читается. Прозрачность
   // у кнопок плавная: по ней они проступали бы заново, когда двойников уже нет.
   function hide(on){
     for(const el of listKeys())el.style.visibility=on?'hidden':''
     for(const el of [$('.inbox'),$('.hubDock')])on?el?.setAttribute('aria-hidden','true'):el?.removeAttribute('aria-hidden')
   }
   // Шапка уехала бы вместе с чатом, а кнопки списка — вместе со списком: на время перехода вместо них стоят двойники.
   function ready(){
     clearTimeout(wait)
     const layout=$('.layout'),main=$('main'),head=$('header',main),bar=$('.ibhead')
     if(!head||kit?.isOn||!fits())return
     if(!glide.trip&&!main.style.transform)glide.rest()
     hide(true)
     if(!kit?.top.isConnected){
       kit={shade:made('i','passShade'),top:made('div','passHead'),list:made('div','inbox'),chat:made('div','room'),was:'',isOn:false}
       kit.top.setAttribute('aria-hidden','true')
       kit.top.addEventListener('mousedown',e=>e.preventDefault())   // «назад» не забирает фокус у поля: клавиатура уедет с чатом
       kit.top.style.translate=ASIDE
       kit.top.append(kit.list,kit.chat)
       layout.append(kit.shade,kit.top)
       watch?.disconnect()
       watch=new ResizeObserver(()=>{if(!glide.trip&&$('main')&&!fits()){cool();hide(false);empty()}})
       watch.observe(layout)
     }
     // В списке искали — кнопок в нём нет, а на месте «Новый чат» стоит крестик поиска.
     const isSeeking=inboxReel.isSeeking,now=(isSeeking?'':bar.innerHTML)+head.innerHTML+main.dataset.wallpaper
     if(now===kit.was)return
     kit.was=now
     kit.list.classList.toggle('isSeeking',isSeeking)
     kit.list.replaceChildren((isSeeking?$('.reelRest',$('.inbox')):bar).cloneNode(true));kit.chat.replaceChildren(head.cloneNode(true))
     kit.chat.dataset.wallpaper=main.dataset.wallpaper||''
     const names=$$('.ibhead>:not(h1),.reelRest',kit.list),isFresh=el=>el.matches('.newChat,.archiveMore,.reelRest')
     for(const el of names)el.style.visibility=''
     kit.parts={own:names.filter(el=>!isFresh(el)).flatMap(el=>el.matches('button')?[el]:$$('button',el)),fresh:names.filter(isFresh),
       back:$('.back',kit.chat),plate:$('.identity',kit.chat),photo:$('.chatAvatar',kit.chat)}
     kit.left=$$(':is(.exitTeam,.archiveBack)',kit.list).some(el=>el.offsetWidth)
     // Плашка по дороге сжимается в круг, а имя и строка под ним — нет: иначе они обрезались бы точками заново на каждом кадре.
     const text=kit.parts.plate?.firstElementChild
     text?.style.setProperty('width',text.getBoundingClientRect().width+'px')
     const plate=kit.parts.plate?.getBoundingClientRect(),goal=kit.parts.fresh.map(el=>el.getBoundingClientRect()).find(r=>r.width)
     kit.pill={wide:plate?.width||0,way:plate&&goal?goal.left+goal.width/2-plate.left-plate.width/2:0}
     show(0)
   }
   // Чьи кнопки видны в двойнике: 0 — чата, 1 — списка. Спрятанное не прозрачно совсем: прозрачное браузер не рисует заранее.
   // Стекло кнопки гаснет само по себе, отдельно от знака на нём: под общей прозрачностью оно перестало бы размывать.
   const seen=x=>Math.max(GLIDE.faint,Math.min(1,x)),mist=x=>x>.004?`blur(${(6*Math.min(1,x)).toFixed(2)}px)`:''
   function tone(el,x,isBlurry){
     if(!el)return
     el.style.opacity=seen(1-x)
     if(isBlurry)el.style.filter=mist(x)
   }
   function look({back,own,photo,fresh,sign,text,plate}){
     const {parts,pill,left}=kit,veil=(el,x)=>el?.style.setProperty('--veil',seen(x))
     veil(parts.back,1-back);tone(parts.back?.firstElementChild,back,!left)
     for(const el of parts.own)el.firstElementChild?(veil(el,own),tone(el.firstElementChild,1-own)):el.style.opacity=seen(own)
     veil(parts.photo,1-photo);tone(parts.photo?.firstElementChild,photo,true)
     for(const el of parts.fresh){el.matches('.newChat')?el.style.opacity=seen(fresh):veil(el,fresh);tone(el.querySelector('svg'),1-sign,true)}
     tone(parts.plate?.firstElementChild,text,true)
     veil(parts.plate,(.86-plate)*3.2)
     if(parts.plate&&pill.way>0){
       Object.assign(parts.plate.style,{left:pill.way*plate+'px',minWidth:plate?0:'',
         width:plate?pill.wide+(44-pill.wide)*plate+'px':''})
     }
   }
   const show=p=>look({back:p,own:p,photo:p,fresh:p,sign:p,text:p,plate:p})
   const soon=()=>{clearTimeout(wait);wait=setTimeout(()=>{if(!glide.trip&&!destroyed)ready()},350)}
   const empty=()=>{if(kit){kit.was='';kit.parts={own:[],fresh:[]};kit.list.replaceChildren();kit.chat.replaceChildren()}}
   // Чат становится листом: круглые углы (в приложении их даёт оно само), а вместо шапки — её двойник на том же месте.
   function dress(on){
     clearTimeout(rest)
     if(!kit||kit.isOn===on)return
     const main=$('main'),head=$('main>header')
     kit.isOn=on
     on?player.split(main,null,4):player.join()
     kit.top.style.translate=on?'':ASIDE
     if(head)head.style.translate=on?ASIDE:''
     edge(on)
   }
   function edge(on){
     const main=$('main')
     if(main&&!host.slide?.isOn)main.style.borderRadius=on?'var(--corner,0px)':''
   }
   // Палец только пошёл вправо: подменить шапку и отвести список сейчас, пока чат ещё стоит. Не смахнули — вернуть.
   function warm(){
     if(glide.trip||kit?.isOn)return
     ready();show(0);dress(true)
     under(-GLIDE.behind*$('.layout').clientWidth+'px')
     rest=setTimeout(()=>{if(!glide.trip)cool()},700)
   }
   const under=x=>{for(const el of [$('.inbox'),$('.hubDock'),player.bar()])if(el)el.style.translate=x}
   function cool(){clearTimeout(rest);dress(false);under('')}
   // Клавиатура стоит — в приложении она едет вбок вместе с чатом и исчезает за краем. В браузере её так не сдвинуть: прячем,
   // когда чат уже уходит. Раньше нельзя — страница без неё вырастет, и палец потеряет лист.
   const typing=()=>{const field=$('.entry');return field?.getRootNode().activeElement===field?field:null}
   function open(p,isApp){
     if(cover){edge(true);player.split($('main'),cover.el,5);return false}
     ready();show(p);dress(true)
     return isApp&&!p&&!!typing()
   }
   function clear(){
     clearTimeout(wait)
     const s=glide.clear(),was=cover
     cool()
     if(was){cover=null;edge(false);player.join();uncover(was)}
     if(!s||was)return
     if(s.isLeaving||!fits()){hide(false);empty()}
     else show(0)
   }
   // Чата не стало сразу, без перехода: его удалили, из группы вышли, на телефоне просили меньше движения.
   const bare=()=>{clear();hide(false);empty()}
   // Шапка через t мс после начала. Уходит чат: «назад» сменяет «назад» на том же месте, фото мутнеет и открывает под собой
   // синюю кнопку, а плашка с именем уезжает к ней, сжимаясь в круг. Приходит — всё то же, но обратно.
   // [сколько длится, когда начать]: сперва для ухода, потом для прихода.
   const TURNS={back:[150,0,200,0],own:[70,0,110,70],photo:[150,0,170,0],fresh:[50,0,70,110],sign:[130,70,80,0],text:[90,0,130,70]}
   const BACKS={back:[110,70,70,0]}                                 // у списка есть своё «назад»: одно сменяет другое, не гаснут оба
   function turning(to){
     if(cover)return null
     const glass=glideRoad(1-to,to,0,GLIDE.press)
     return {ms:glass.length*GLIDE.step,at:t=>melt(to,t,glass),end:()=>show(to)}
   }
   function melt(to,t,glass){
     const at=([d1,w1,d0,w0])=>{const x=Math.max(0,Math.min(1,to?(t-w1)/d1:(t-w0)/d0)),e=1-(1-x)**2.4;return to?e:1-e}
     const turns=kit.left?{...TURNS,...BACKS}:TURNS,i=Math.min(glass.length-1,Math.round(t/GLIDE.step))
     look({...Object.fromEntries(Object.entries(turns).map(([name,row])=>[name,at(row)])),plate:glass[i]})
   }
   async function out(v,spring,since){
     const mine=leaving={cancel:clear}
     if(!glide.trip.app)typing()?.blur()
     try{await glide.leave(v,spring,since)}catch{return}
     if(leaving===mine&&!destroyed)land()
   }
   // Чат ушёл — или по списку уже нажали, не дожидаясь.
   function land(){
     if(!glide.trip?.isLeaving)return false
     leaving=null
     finishBack();clear()
     return true
   }
   // Пока чат приезжает, по списку под ним не нажать; пока уезжает — можно.
   const bars=node=>!!glide.trip&&!glide.trip.isLeaving&&!!node?.closest('.layout>:is(.inbox,.hubDock)')
   // Уезжающий чат у страницы стоит там же, где стоял, а виден уже правее. Нажали мимо него — значит, по списку под ним.
   let tap=null
   function press(e){
     const node=glide.isPast(e.clientX)&&e.target.closest?.('main')
       &&root.getRootNode().elementsFromPoint(e.clientX,e.clientY).find(el=>!el.closest('main,.passHead,.passShade'))
     tap=node?{node:node.closest('[data-action]'),x:e.clientX,y:e.clientY}:null
   }
   function lift(e){
     const was=tap
     tap=null
     if(was?.node?.isConnected&&Math.hypot(e.clientX-was.x,e.clientY-was.y)<10)was.node.click()
   }
   // Чат из карточки едет на неё целиком, со своей шапкой, и пальцем его по дороге не взять: под ним не список.
   const keep=()=>coverWith($$('.layout>.groupProfile,.profileScreen,.callProfile').filter(el=>el.offsetWidth).at(-1))
   function enter(){
     cover=COVER;COVER=null
     $('.find input',$('.inbox'))?.blur()                        // чат нашли поиском — клавиатура уходит, а поиск под ним остаётся
     cover?.lift(3)
     glide.enter()
   }
   const hand=run=>(...how)=>{if(!cover)run(...how)}
   // «Назад», пока чат ещё едет на карточку: под ним уже список, а сам он уходит оттуда, где его видно.
   function leave(){
     let p=0
     if(cover){glide.take();p=glide.trip.p;clear()}
     return out(glide.take(p),GLIDE.press)
   }
   return {fits,enter,keep,warm,grab:hand(glide.grab),drag:hand(glide.drag),free:hand(glide.free),back:hand(glide.back),clear,land,bars,press,lift,soon,leave,bare}
 })()
