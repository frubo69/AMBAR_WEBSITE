// ── фото во весь экран (ставит tools/build_team_ui.py вместо просмотра пакета) ──
// Один на чат и на карточку человека, ведёт себя как в телеграме на айфоне. Снимок вылетает из своего пузыря и возвращается в
// него, под шапку и поле; чат под ним отходит вглубь и выходит обратно, пока снимок тянут. Сроки, размеры и пороги — из
// исходников телеграма, код и рисунки свои.
const VIEW={gap:40,move:210,grow:250,deep:.06,sink:450,ease:'cubic-bezier(.38,.7,.125,1)',
 pull:{shade:80,keys:50,chat:150,speed:1,back:300},               // на скольких точках тают чёрный и кнопки, выходит вперёд чат
 tap:160,edge:44,tag:2000,zoom:3,near:300,cell:17}
const VIEW_SIGNS={
 forward:'M21.4 16.1v-4c0-.8.9-1.1 1.4-.6l7.9 7.9a.9.9 0 0 1 0 1.2l-7.9 7.9c-.5.5-1.4.2-1.4-.6v-4.1c-4.8 0-8 1.5-10.4 4.9.3-7.7 4.1-12.4 10.4-12.6Z',
 trash:'M11.2 13.1h17.6M16.3 13.1v-2a1.6 1.6 0 0 1 1.6-1.6h4.2a1.6 1.6 0 0 1 1.6 1.6v2M12.9 13.1l1.1 14.9a1.9 1.9 0 0 0 1.9 1.8h8.2a1.9 1.9 0 0 0 1.9-1.8l1.1-14.9M16.7 16.5l.5 10M20 16.5v10M23.3 16.5l-.5 10',
 back:'M23 12.2 15.2 20l7.8 7.8',more:'M13.2 20h.01M20 20h.01M26.8 20h.01'
}
const viewSign=name=>'<svg class="pvSign-'+name+'" width="40" height="40" viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+VIEW_SIGNS[name]+'"/></svg>'
// Час — только у сегодняшних и вчерашних.
const viewDate=(ts,today=new Date())=>{
 const t=new Date(ts),ago=n=>new Date(today.getFullYear(),today.getMonth(),today.getDate()-n).toDateString()===t.toDateString(),day=ago(0)?'сегодня':ago(1)?'вчера':''
 return day?day+' в '+t.toLocaleTimeString('ru-RU',{hour:'2-digit',minute:'2-digit'}):t.toLocaleDateString('ru-RU',{day:'2-digit',month:'2-digit',year:'2-digit'})
}
// Углы снимка — свои или тех, кто его обрезает: пузыря, альбома. По часовой стрелке от левого верхнего.
function viewCorners(img){
 const at=b=>[[b.left,b.top],[b.right,b.top],[b.right,b.bottom],[b.left,b.bottom]],mine=at(img.getBoundingClientRect()),out=[0,0,0,0]
 for(let el=img;el&&!el.matches('.line,.shBody');el=el.parentElement){
  const look=getComputedStyle(el),box=at(el.getBoundingClientRect())
  if(el!==img&&look.overflowX==='visible')continue
  ['TopLeft','TopRight','BottomRight','BottomLeft'].forEach((name,i)=>{
   const off=Math.max(Math.abs(box[i][0]-mine[i][0]),Math.abs(box[i][1]-mine[i][1]))
   if(off<3)out[i]=Math.max(out[i],(parseFloat(look['border'+name+'Radius'])||0)-off)
  })
 }
 return out
}
// Лента снимков альбома: тот, на который смотрят, шире и стоит посередине. p — где сейчас листание, wide — ширина при 30 точках,
// isFlat — ленту ведут пальцем: все одинаковые.
function viewRibbon(wide,p,isFlat){
 const out=[]
 let shift=-7.5-p*VIEW.cell,end=0,after=0
 wide.forEach((full,i)=>{
  const near=isFlat?0:Math.max(0,1-Math.abs(i-p)),gap=near*8+(1-near)*2,w=15*(1-near)+Math.min(75,full)*near,x=i?end+after+gap/2:0
  if(w>15)shift-=(w-15)/2+(i?(gap-2)/2:0)
  out.push({x,w});end=x+w;after=gap/2
 })
 return out.map(({x,w})=>({x:x+shift,w}))
}

// seat(item) — снимок этого сообщения там, откуда открыли; home() — где летит его копия, area() — что оттуда видно; behind() — что
// отходит вглубь; draft(item) — готовый рисунок снимка, если есть; load(item) — адрес файла, save(item) — сохранить;
// can(item) — что со снимком можно, act(name,ids) — сделать;
// grow — меню из кнопки; leave() — снимок полетел обратно, под ним уже можно нажимать; close(stage) — просмотра больше нет.
function wirePhotoViewer({signal,icon,motion,reduced,load,save,seat,home,area=home,behind=()=>null,draft=()=>null,can=()=>({}),act=()=>{},grow,leave=()=>{},close=()=>{}}){
 let session=null
 const reset=()=>{session?.abort();session=null}
 const limit=(v,min,max)=>Math.max(min,Math.min(max,v))
 signal.addEventListener('abort',reset,{once:true})
 function open({stage,items,index}){
  reset()
  if(signal.aborted||!items[index])return
  const life=session=new AbortController()
  const on=(el,kind,run,opts={})=>el.addEventListener(kind,run,{...opts,signal:life.signal})
  const key=(name,label,html)=>'<button type="button" class="pvKey pvGlass pv'+name+'" data-pv="'+name+'" aria-label="'+label+'">'+html+'</button>'
  stage.classList.add('pvStage')
  stage.innerHTML='<section class="pvViewer isEarly" role="dialog" aria-modal="true" aria-label="Просмотр фотографий" tabindex="-1">'+
   '<i class="pvShade"></i><div class="pvDeck"></div><i class="pvEdge"></i><i class="pvEdge pvLow"></i>'+
   '<div class="pvWords"></div><div class="pvTop">'+key('Back','Закрыть',viewSign('back'))+
   '<button type="button" class="pvPill pvGlass" data-pv="Find" aria-label="Показать в чате"><b class="ell"></b><small class="ell"></small></button>'+key('More','Ещё',viewSign('more'))+'</div>'+
   '<span class="pvTag pvGlass" role="status"></span>'+key('Prev','Предыдущее фото',icon('ChevronLeft',24))+key('Next','Следующее фото',icon('ChevronRight',24))+
   '<div class="pvFoot">'+key('Forward','Переслать',viewSign('forward'))+key('Erase','Удалить',viewSign('trash'))+'</div><span class="pvNote pvGlass" role="status"></span></section>'
  const $=s=>stage.querySelector(s),$$=s=>[...stage.querySelectorAll(s)]
  const view=$('.pvViewer'),shade=$('.pvShade'),deck=$('.pvDeck'),words=$('.pvWords'),foot=$('.pvFoot'),tag=$('.pvTag'),note=$('.pvNote'),edges=$$('.pvEdge'),low=$('.pvLow')
  const cards=new Map(),urls=new Map(),points=new Map()             // по номеру сообщения; пальцы — по своему
  let w=0,h=0,drop=0,hold=null,tap=null,closing=false,isBare=false,away=null,twin=null,landed=null,menu=null,tagTimer,noteTimer,restTimer,album=null,rail=null,isRolled=false,tall=0
  const zoom={z:1,x:0,y:0,isRolled:false}
  const run=(node,frames,ms,how)=>node&&!reduced()&&motion(node,frames,ms,how)||null
  const after=(move,done)=>{move?move.finished.then(done,()=>{}):done()}
  const face=()=>[...$$('.pvTop>*,.pvFoot>*,.pvPrev,.pvNext'),words,...(rail?[rail]:[])]
  const cardOf=i=>cards.get(items[i]?.id),card=()=>cardOf(index),step=()=>w+VIEW.gap
  const own=el=>+getComputedStyle(el).opacity

  // ── где снимок лежит в чате ──
  const shown=item=>{const img=item&&seat(item);return img?.complete&&img.naturalWidth?img:null}
  const middle=r=>({x:(r.left+r.right)/2,y:(r.top+r.bottom)/2,w:r.width,h:r.height})
  const depth=img=>{const back=behind();return back?.contains(img)&&+getComputedStyle(back).scale||1}
  // Чат сейчас стоит глубже, а снимок летит туда, где пузырь будет, когда чат вернётся на место.
  function spotOf(i){
   const img=shown(items[i]),seen=area()?.getBoundingClientRect()
   if(!img?.isConnected||!seen)return null
   const spot=middle(img.getBoundingClientRect()),k=depth(img)
   if(k!==1){
    const c=middle(behind().getBoundingClientRect())
    spot.x=c.x+(spot.x-c.x)/k;spot.y=c.y+(spot.y-c.y)/k;spot.w/=k;spot.h/=k
   }
   if(!spot.w||!spot.h||spot.y-spot.h/2>=seen.bottom||spot.y+spot.h/2<=seen.top)return null
   return {...spot,img,corners:viewCorners(img)}
  }
  // Пока снимок открыт, на его месте в пузыре пусто — и времени на нём нет. Строку могли перерисовать: тогда прячем снова.
  function hide(){
   const box=items[index]&&seat(items[index])?.closest('.media,.shTile')||null
   if(away===box&&(!box||box.matches('.pvAway')))return
   reveal()
   away=box
   away?.classList.add('pvAway');away?.closest('.bub.over')?.classList.add('pvGone')
  }
  function reveal(isSoft){
   const bub=away?.closest('.bub.over')
   away?.classList.remove('pvAway');bub?.classList.remove('pvGone')
   if(isSoft&&bub)run(bub.querySelector(':scope>time'),[{opacity:0},{opacity:1}],200,{easing:'ease-in-out'})
   away=null
  }
  // Копию рисуем: она видна с первого кадра. Новую картинку браузер раскрывает не сразу — снимок мигал бы, а полёт терял начало.
  function likeness(item,img,top=640){
   const pic=draft(item)||img,w=pic.naturalWidth||pic.width,h=pic.naturalHeight||pic.height,k=Math.min(1,top/Math.max(w,h)),el=document.createElement('canvas')
   el.width=Math.max(1,Math.round(w*k));el.height=Math.max(1,Math.round(h*k))
   el.getContext('2d').drawImage(pic,0,0,el.width,el.height)
   return el
  }

  // ── полёт ──
  // Середина едет быстрее, чем растут стороны, а стороны растут порознь: обрезанный в пузыре снимок вытягивается в целый.
  function fly(el,base,from,to,move=VIEW.move,start=run){
   const spot=r=>({translate:(r.x-base.x)+'px '+(r.y-base.y)+'px',scale:r.w/base.w+' '+r.h/base.h}),a=spot(from),b=spot(to)
   const how={easing:VIEW.ease,fill:to===base?'none':'forwards'}
   start(el,[{translate:a.translate},{translate:b.translate}],move,how)
   return start(el,[{scale:a.scale},{scale:b.scale}],VIEW.grow,how)
  }
  // Вторая копия летит в самом чате — под шапкой и полем, с углами пузыря. Она остаётся там невидимой и ждёт обратной дороги:
  // вставленная, только когда снимок отпустили, она держала бы его на месте несколько кадров.
  function makeTwin(spot){
   const place=home(),base=place.getBoundingClientRect(),id=String(items[index].id)
   if(twin?.dataset.id!==id){
    const pic=new Image()
    pic.alt='';pic.decoding='async';pic.src=spot.img.currentSrc||spot.img.src       // ляжет поверх рисунка, когда раскроется
    twin?.remove();twin=document.createElement('div')
    twin.className='pvTwin';twin.dataset.id=id;twin.inert=true;twin.setAttribute('aria-hidden','true');twin.append(likeness(items[index],spot.img),pic)
    place.append(twin)
   }
   Object.assign(twin.style,{left:spot.x-spot.w/2-base.left+place.scrollLeft+'px',top:spot.y-spot.h/2-base.top+place.scrollTop+'px',width:spot.w+'px',height:spot.h+'px',borderRadius:spot.corners.join('px ')+'px'})
   return twin
  }
  // Палец лёг на снимок или на «назад» — копия уже на месте.
  function stock(){const spot=!reduced()&&!twin?.matches('.isOut')&&spotOf(index);if(spot)makeTwin(spot)}
  // Чат за снимком: k — насколько он в глубине. Без срока — за пальцем, сразу.
  function sink(k,ms=VIEW.sink,start=run){
   const el=behind()
   if(!el||reduced())return
   const was=ms&&+getComputedStyle(el).scale||1,to=1-VIEW.deep*k
   for(const a of el.getAnimations())if(a.id==='pv-sink')a.cancel()
   el.style.scale=to===1?'':to
   if(ms&&Math.abs(was-to)>.0005)start(el,settle(p=>({scale:was+(to-was)*p})),ms,{easing:'linear',id:'pv-sink'})
  }
  const full=it=>{const box=stage.getBoundingClientRect();return {x:box.left+w/2,y:box.top+h/2,w:it.w,h:it.h}}
  function rise(spot){
   const it=card(),base=it.w&&full(it)
   run(shade,[{opacity:0},{opacity:1}],150,{easing:'linear'})
   sink(1)
   // Сперва трогается снимок, кнопки — уже в пути: вместе браузер рисовал бы их вдвое дольше. Последней, за кнопками, уходит
   // клавиатура: с ней перекладывается весь чат, и снимок четверть секунды стоял бы на месте.
   const lead=()=>{
    if(closing||life.signal.aborted)return
    view.classList.remove('isEarly');dress(true,true)
    if(!reduced())for(const el of [...face(),...edges]){const k=own(el);if(k)el.animate([{opacity:0},{opacity:k}],{duration:150,easing:edges.includes(el)?'ease-in-out':'linear'})}
    requestAnimationFrame(()=>setTimeout(()=>{if(!closing&&!life.signal.aborted)view.focus({preventScroll:true})}))
   }
   reduced()?lead():onTheWay(lead)
   if(!spot||!base){run(deck,[{opacity:0},{opacity:1}],VIEW.near,{easing:'ease-in-out'});return sides()}
   const el=makeTwin(spot)
   el.classList.add('isOut')
   landed=new Promise(done=>after(fly(it.frame,base,spot,base),()=>{done();sides()}))
   run(it.frame,[{opacity:0},{opacity:1}],100,{easing:'linear'})
   fly(el,spot,spot,base)
   after(run(el,[{opacity:1},{opacity:0}],VIEW.grow,{easing:'linear',fill:'forwards'}),()=>{el.classList.remove('isOut');el.getAnimations().forEach(a=>a.cancel())})
  }
  // Палец отпустил (speed) или нажали «назад» — снимок летит в пузырь. isAway — в чат ему возвращаться незачем: уезжает вниз.
  function dismiss({speed=0,isAway=false}={}){
   if(closing)return
   closing=life.isLeaving=true;dropTap();menu?.shut();clearTimeout(restTimer);points.clear();hold=null
   const it=card(),ms=speed?200:100,black=own(shade)
   stop()
   isAway?reveal():hide()
   const now=it.w&&it.isSeen()?middle(it.frame.getBoundingClientRect()):null,spot=!isAway&&now?spotOf(index):null
   // Ушли по строке меню — браузер ещё дошлёт нажатие, с которого всё началось: чату под нами оно не нужно.
   if(!isAway)stage.style.pointerEvents='none'
   const end=()=>{if(session===life)reset()}
   if(reduced()){leave();return end()}
   // Здесь всё уже на экране: снимок летит сразу из-под пальца, не дожидаясь кадра.
   const toss=(el,frames,duration,how)=>el.animate(frames,{duration,...how})
   for(const el of [...face(),...edges,tag,note]){const k=own(el);if(k)toss(el,[{opacity:k},{opacity:0}],100,{easing:'ease-in-out',fill:'forwards'})}
   toss(shade,[{opacity:black},{opacity:0}],ms,{easing:'linear',fill:'forwards'})
   sink(0,isAway?0:VIEW.sink,toss)
   let last
   if(spot){
    // Снимок отпускают и тяга, и приближение: дальше его место считается от середины экрана.
    const base=full(it),el=makeTwin(spot)
    el.getAnimations().forEach(a=>a.cancel());el.classList.add('isOut')
    calm();drop=0;deck.style.translate='';unzoom(it);it.frame.getAnimations().forEach(a=>a.cancel())
    last=fly(el,spot,now,spot,VIEW.grow,toss);fly(it.frame,base,now,spot,VIEW.grow,toss)
    toss(el,[{opacity:0},{opacity:1}],25,{easing:'linear'})
    toss(it.frame,[{opacity:1},{opacity:0}],80,{easing:'linear',fill:'forwards'})
   }else{
    const from=drop
    calm()
    last=toss(deck,[{translate:'0px '+from+'px'},{translate:'0px '+(speed?from+h*Math.sign(speed):h)+'px'}],speed?200:VIEW.grow,{easing:'linear',fill:'forwards'})
   }
   after(last,()=>{if(session!==life)return;reveal(!!spot);end()})
   leave()
  }

  // ── снимки ──
  // Адрес берём у снимка, который уже на экране. Его могли убрать — тогда (isOwn) загружаем сами.
  const source=(item,isOwn)=>{
   if(isOwn||!urls.has(item.id)){
    const img=!isOwn&&shown(item),src=img&&(img.currentSrc||img.src)
    urls.set(item.id,Promise.resolve().then(()=>src||load(item)))
   }
   return urls.get(item.id)
  }
  function size(it){
   if(!it.nw)return
   const fit=Math.min(w/it.nw,h/it.nh)
   it.w=it.nw*fit;it.h=it.nh*fit
   Object.assign(it.frame.style,{left:(w-it.w)/2+'px',top:(h-it.h)/2+'px',width:it.w+'px',height:it.h+'px'})
   if(it.still)it.still.style.scale=it.w/it.stillBox.w+' '+it.h/it.stillBox.h
  }
  // Снимок в пузыре уже раскрыт: его копия видна с первого кадра, а целый ложится поверх, когда браузер его раскроет.
  function mount(i){
   const page=document.createElement('div'),box=document.createElement('div'),frame=document.createElement('div'),img=new Image(),item=items[i],near=shown(item)
   const it={page,box,frame,img,nw:near?.naturalWidth||item.file.w||0,nh:near?.naturalHeight||item.file.h||0,isReady:false,isSeen:()=>it.isReady||!!it.still}
   page.className='pvSlide';box.className='pvBox';frame.className='pvFrame'
   img.className='pvFull';img.alt=item.file.name||'Фото';img.draggable=false;img.decoding='async'
   page.append(box);box.append(frame);frame.append(img);deck.children[i].append(page);cards.set(item.id,it)
   if(near){
    const rect=near.getBoundingClientRect(),k=depth(near),isWhole=Math.abs(rect.width/rect.height/(it.nw/it.nh)-1)<.03
    if(rect.width&&(isWhole||i===index)){
     it.still=likeness(item,near);it.still.className='pvStill';it.stillBox={w:rect.width/k,h:rect.height/k}
     Object.assign(it.still.style,{width:it.stillBox.w+'px',height:it.stillBox.h+'px'});frame.prepend(it.still)
    }
    it.isCut=!isWhole
   }
   size(it)
   const valid=()=>!life.signal.aborted&&cards.get(item.id)===it
   const show=async isOwn=>{
    const url=await source(item,isOwn)
    if(!valid())return
    img.src=url
    await img.decode()
    await landed                                                    // в полёте виден рисунок: показать целый — работа на несколько кадров
    if(!valid())return
    if(it.nw!==img.naturalWidth||it.nh!==img.naturalHeight){it.nw=img.naturalWidth;it.nh=img.naturalHeight;size(it)}
    it.isReady=true;page.classList.add('isReady')
    after(run(img,[{opacity:0},{opacity:1}],it.still?100:200,{easing:'linear'}),()=>{if(it.isCut)it.still?.remove()})
   }
   show().catch(()=>valid()&&show(true)).catch(()=>{
    if(!valid())return
    urls.delete(item.id);page.classList.add('isFailed')
    box.insertAdjacentHTML('beforeend','<button class="pvRetry pvGlass" type="button" data-pv="Retry">Загрузить ещё раз</button>')
   })
  }
  function unmount(id){cards.get(id).page.remove();cards.delete(id)}
  // Соседние снимки встают, когда этот долетел: в полёте браузеру не до них.
  function sides(){
   if(closing||life.signal.aborted)return
   for(const i of [index-1,index+1])if(items[i]&&!cardOf(i))mount(i)
  }

  // ── приближение ──
  // Пальцы и двойное нажатие ведут сам снимок, а остановится — его двигает родная прокрутка: с разгоном и отскоком у краёв.
  const most=it=>Math.max(VIEW.zoom,w/it.w,h/it.h),room=(it,z)=>({x:Math.max(0,(it.w*z-w)/2),y:Math.max(0,(it.h*z-h)/2)})
  function pose(it,z,x,y){
   Object.assign(zoom,{z,x,y})
   it.frame.style.transform=z===1&&!x&&!y?'':'translate('+x+'px,'+y+'px) scale('+z+')'
  }
  function roll(it){
   const {z,x,y}=zoom,free=room(it,z)
   deck.classList.toggle('isNear',z>1.001)
   if(z<=1.001)return pose(it,1,0,0)
   it.box.classList.add('isRolled');pose(it,z,free.x,free.y)
   it.box.scrollLeft=free.x-x;it.box.scrollTop=free.y-y;zoom.isRolled=true
  }
  function unroll(){
   const it=card()
   if(!zoom.isRolled||!it)return
   const free=room(it,zoom.z),x=free.x-it.box.scrollLeft,y=free.y-it.box.scrollTop
   it.box.scrollLeft=it.box.scrollTop=0;it.box.classList.remove('isRolled')
   zoom.isRolled=false;pose(it,zoom.z,x,y)
  }
  // Взяли на ходу — снимок встаёт там, где виден.
  function stop(){
   const it=card(),moving=it?.frame.getAnimations().filter(a=>a.id==='pv-zoom')||[]
   if(!moving.length)return
   const m=new DOMMatrix(getComputedStyle(it.frame).transform)
   for(const a of moving)a.cancel()
   pose(it,m.a,m.e,m.f)
  }
  function zoomTo(z,x,y,ms=350){
   const it=card()
   if(!it?.isReady)return
   stop();unroll()
   const free=room(it,z),from=it.frame.style.transform||'none'
   pose(it,z,limit(x,-free.x,free.x),limit(y,-free.y,free.y))
   after(run(it.frame,[{transform:from},{transform:it.frame.style.transform||'none'}],ms,{easing:'ease-in-out',id:'pv-zoom'}),()=>{if(card()===it&&!closing)roll(it)})
  }
  // p — точка экрана от его середины: она остаётся под пальцем.
  const zoomAt=(z,p,ms)=>{stop();unroll();const k=z/zoom.z;zoomTo(z,p.x-(p.x-zoom.x)*k,p.y-(p.y-zoom.y)*k,ms)}
  const stretch=(z,top)=>z<1?z**.5:z>top?top*(z/top)**.35:z         // дальше края тянется всё туже
  function unzoom(it){
   it.frame.getAnimations().forEach(a=>{if(a.id==='pv-zoom')a.cancel()})
   it.box.classList.remove('isRolled');it.box.scrollLeft=it.box.scrollTop=0
   deck.classList.remove('isNear');zoom.isRolled=false;pose(it,1,0,0)
  }

  // ── какой снимок сейчас ──
  function turn(i,isFirst=false){
   const was=card(),from=index
   index=i
   const it=card()
   if(!isFirst&&was&&was!==it)unzoom(was)
   const near=new Set(items.slice(Math.max(0,i-2),i+3).map(x=>x.id))
   for(const id of [...cards.keys()])if(!near.has(id))unmount(id)
   if(!it)mount(i)
   hide()
   if(isFirst)return
   sides();dress(i>from)
  }
  // Всё, что вокруг снимка: имя и день, кнопки, подпись, лента альбома.
  function dress(isOnward,isFirst=false){
   const i=index,item=items[i],may=can(item)||{}
   $('.pvPill b').textContent=item.name;$('.pvPill small').textContent=viewDate(item.ts)
   $('.pvPill').disabled=!may.find
   $('.pvForward').hidden=!may.forward;$('.pvErase').hidden=!may.erase?.length
   $('.pvPrev').hidden=!i;$('.pvNext').hidden=i===items.length-1
   tag.textContent=i+1+' из '+items.length
   caption(item.caption||'',isFirst);ribbon(isOnward,isFirst)
  }
  // Подпись меняется, а кнопки стоят: прежняя уходит на разницу высот и тает, новая приходит ей навстречу.
  function caption(text,isFirst){
   const old=words.lastElementChild,was=old?.textContent||'',fresh=document.createElement('p')
   if(!isFirst&&was===text)return
   for(const el of [...words.children].slice(0,-1))el.remove()
   old?.classList.add('isOld')
   fresh.textContent=text;words.append(fresh)
   const isLong=!!text&&fresh.offsetHeight>130,height=text?isLong?110:fresh.offsetHeight:0,by=height-tall
   tall=height
   words.classList.toggle('isLong',isLong);words.scrollTop=0;low.style.removeProperty('--pv-roll')
   view.style.setProperty('--pv-text',height+'px');low.classList.toggle('isDeep',!!text)
   if(isFirst)return
   after(was&&run(old,settle(p=>({opacity:1-p,translate:'0px '+-by*p+'px'})),400,{easing:'linear',fill:'forwards'}),()=>old?.remove())
   if(text)run(fresh,settle(p=>({opacity:p,translate:'0px '+by*(1-p)+'px'})),400,{easing:'linear'})
  }
  // Лента — у альбома из двух снимков и больше; чужой альбом приходит с той стороны, куда листают.
  const mates=()=>{const key=items[index].album;return key?items.filter(item=>item.album===key).map(item=>item.id):[]}
  function ribbon(isOnward,isFirst){
   const key=items[index].album,all=[index]
   if(key){while(items[all[0]-1]?.album===key)all.unshift(all[0]-1);while(items[all.at(-1)+1]?.album===key)all.push(all.at(-1)+1)}
   const isOn=all.length>1,ids=all.map(i=>items[i].id).join()
   if(isOn?album?.ids===ids:!album){if(album)album.all=all;return isRolled||rollRail(index)}
   const old=rail,cells=el=>[...el.children],side=isOnward?15:-15
   view.classList.toggle('hasRail',isOn)
   if(old){
    old.inert=true
    const list=isOnward?cells(old):cells(old).reverse()
    if(!isBare)list.forEach((cell,i)=>run(cell,[{scale:1,transform:'none'},{scale:.9,transform:'translateX('+-side+'px)'}],150+10*i,{easing:'ease-in-out',fill:'forwards'}))
    after(isBare?null:run(old,[{opacity:1},{opacity:0}],200,{easing:'linear',fill:'forwards'}),()=>old.remove())
   }
   album=rail=null;isRolled=false
   if(!isOn)return
   album={ids,all,wide:all.map(i=>{const img=shown(items[i]),{w,h}=items[i].file;return 30*(img?img.naturalWidth/img.naturalHeight:w&&h?w/h:1)})}
   rail=document.createElement('div');rail.className='pvRail';rail.setAttribute('role','group');rail.setAttribute('aria-label','Фотографии альбома')
   rail.append(...all.map((i,n)=>{
    const cell=document.createElement('button'),near=shown(items[i]),pic=near?likeness(items[i],near,240):new Image()
    cell.type='button';cell.dataset.pvCell=n;cell.setAttribute('aria-label','Фото '+(n+1)+' из '+all.length);cell.append(pic)
    if(!near)source(items[i]).then(url=>{pic.src=url},()=>{})
    return cell
   }))
   rail.inert=isBare;foot.before(rail);rollRail(index);wireRail(rail)
   if(isFirst||isBare)return
   run(rail,[{opacity:0},{opacity:1}],200,{easing:'linear'})
   ;(isOnward?cells(rail):cells(rail).reverse()).forEach((cell,i)=>run(cell,[{scale:.9,transform:'translateX('+side+'px)'},{scale:1,transform:'none'}],150+10*i,{easing:'ease-in-out'}))
  }
  function rollRail(at,isFlat=false){
   if(!album)return
   const p=limit(at-album.all[0],0,album.all.length-1)
   viewRibbon(album.wide,p,isFlat).forEach(({x,w:wide},n)=>{
    const cell=rail.children[n]
    cell.style.translate=w/2+x+'px 0px';cell.style.width=wide+'px';cell.setAttribute('aria-current',String(album.all[n]===index))
   })
  }
  // Ленту ведут и пальцем: снимки в ней становятся одинаковыми, и открыт тот, что посередине.
  function wireRail(el){
   let held=null
   const ride=()=>{el.classList.add('isRolling');clearTimeout(ride.timer);ride.timer=setTimeout(()=>el.classList.remove('isRolling'),420)}
   const pick=n=>{const i=album.all[limit(n,0,album.all.length-1)];if(i!==index)scrollTo(i)}
   on(el,'pointerdown',e=>{if(!closing&&!e.button&&!held){held={id:e.pointerId,x:e.clientX,from:index-album.all[0],isMoving:false};el.setPointerCapture(e.pointerId)}})
   on(el,'pointermove',e=>{
    if(held?.id!==e.pointerId||closing)return
    const dx=e.clientX-held.x
    if(!held.isMoving&&Math.abs(dx)<4)return
    if(!held.isMoving){held.isMoving=isRolled=true;held.x=e.clientX;ride();return rollRail(index,true)}
    held.at=held.from-dx/VIEW.cell
    pick(Math.round(held.at));rollRail(album.all[0]+held.at,true)
   })
   const drop=e=>{
    if(held?.id!==e.pointerId)return
    const was=held
    held=null;isRolled=false
    if(closing)return
    if(!was.isMoving&&e.type==='pointerup'){
     const n=[...el.children].findIndex(cell=>{const b=cell.getBoundingClientRect();return e.clientX>=b.left&&e.clientX<=b.right})
     if(n>=0){ride();pick(n)}
     return
    }
    ride();rollRail(index)
   }
   on(el,'pointerup',drop);on(el,'pointercancel',drop)
   on(el,'click',e=>{const cell=e.target.closest('button');if(!e.detail&&cell){ride();pick(+cell.dataset.pvCell)}})
  }
  const scrollTo=(i,isSmooth)=>{
   i=limit(i,0,items.length-1)
   const isSlow=isSmooth&&!reduced()
   deck.scrollTo({left:i*step(),behavior:isSlow?'smooth':'instant'})
   if(!isSlow)sway()
  }
  function sway(){
   if(closing||!w)return
   const at=deck.scrollLeft/step(),next=limit(Math.round(at),0,items.length-1)
   sides()
   if(next!==index)turn(next)
   if(!isRolled)rollRail(at)
   if(Math.abs(at-Math.round(at))>.01&&items.length>1){tag.classList.add('isOn');clearTimeout(tagTimer);tagTimer=setTimeout(()=>tag.classList.remove('isOn'),VIEW.tag)}
  }

  // ── кнопки ──
  function bare(isOn){
   if(isBare===isOn)return
   const all=[...face(),tag],place=el=>{const t=getComputedStyle(el).translate;return t==='none'?'0px 0px':t},from=all.map(el=>[own(el),place(el)]),lit=edges.map(own)
   isBare=isOn
   view.classList.toggle('isBare',isOn);for(const el of [$('.pvTop'),foot,words,rail])if(el)el.inert=isOn
   all.forEach((el,i)=>{
    const [y0,y1]=[from[i][1],place(el)].map(t=>parseFloat(t.split(' ')[1])||0)
    run(el,[{opacity:from[i][0]},{opacity:own(el)}],300,{easing:'ease-in-out'})
    if(y0!==y1)run(el,settle(p=>({translate:'0px '+(y0+(y1-y0)*p)+'px'})),400,{easing:'linear'})
   })
   edges.forEach((el,i)=>run(el,[{opacity:lit[i]},{opacity:own(el)}],300,{easing:'ease-in-out'}))
   if(isOn)view.focus({preventScroll:true})
  }
  function say(text){
   note.textContent=text;note.classList.add('isOn')
   clearTimeout(noteTimer);noteTimer=setTimeout(()=>note.classList.remove('isOn'),2600)
  }
  const row=([name,text,ic,isBad])=>'<button type="button" class="cursor-interaction mmRow mm-'+(isBad?'delete':name)+(ic?'':' mmBare')+'" data-row="'+name+'">'+(ic?icon(ic,20):'')+'<span>'+text+'</span></button>'
  // Меню вырастает из кнопки. Второе — после выбора в первом, когда оно уже ушло.
  function list(from,label,rows,pick){
   if(closing||menu?.isOpen||!rows.length)return
   menu=grow({key:from,stage:view,label,sign:from.innerHTML,rows:rows.map(row).join(''),pick})
  }
  const later=fn=>(...a)=>setTimeout(()=>{if(!closing&&!life.signal.aborted)fn(...a)},0)
  const more=()=>{
   const may=can(items[index])||{}
   list($('.pvMore'),'Действия',[may.find&&['find','Показать в чате','MessageCircle'],['save','Сохранить фото','Download'],may.reply&&['reply','Ответить','Reply'],may.erase?.length&&['erase','Удалить','Trash2',true]].filter(Boolean),name=>{
    if(name==='save')return keep()
    if(name==='erase')return askErase()
    act(name,[items[index].id])
   })
  }
  // Снимок из альбома: сначала — только его или все.
  function whole(from,isBad,then){
   const ids=mates(),mine=[items[index].id],n=ids.length
   if(n<2)return then(mine)
   const sign=isBad?['Trash2',true]:[],many={one:'фотографию',few:'фотографии'}[new Intl.PluralRules('ru').select(n)]||'фотографий'
   list(from,'Сколько фотографий',[['one','Эту фотографию',...sign],['all','Все '+n+' '+many,...sign]],later(name=>then(name==='all'?ids:mine)))
  }
  const askErase=later(()=>whole($('.pvErase'),true,ids=>list($('.pvErase'),'Удалить',(can(items[index])?.erase||[]).map(([name,text])=>[name,text,'Trash2',true]),name=>act(name,ids))))
  async function keep(){
   const item=items[index]
   try{await save(item)}catch(e){if(session===life){FEEL('error');say(/[а-яё]/i.test(e?.message||'')?e.message:'Не удалось сохранить фото')}}
  }

  // ── палец ──
  const at=e=>{const b=stage.getBoundingClientRect();return {x:e.clientX-b.left,y:e.clientY-b.top}},fromMiddle=p=>({x:p.x-w/2,y:p.y-h/2})
  const dropTap=()=>{clearTimeout(tap?.timer);tap=null}
  function pull(d){
   drop=d
   const a=Math.abs(d)
   deck.style.translate=d?'0px '+d+'px':'';shade.style.opacity=1-Math.min(1,a/VIEW.pull.shade)
   view.style.setProperty('--pv-on',1-Math.min(1,a/VIEW.pull.keys))
   sink(1-Math.min(1,a/VIEW.pull.chat),0)
  }
  const returning=()=>[deck,shade,...edges,...face()].flatMap(el=>el.getAnimations()).filter(a=>a.id==='pv-back')
  const calm=()=>{for(const a of returning())a.cancel()}
  // Отпустили рано — снимок возвращается на середину, чёрный, кнопки и чат — вместе с ним.
  function putBack(){
   const from=drop,road=Array.from({length:13},(_,i)=>{const x=i/12;return from*(1-(x<.5?2*x*x:1-2*(1-x)**2))}),how={easing:'linear',id:'pv-back'},ms=VIEW.pull.back
   drop=0;deck.style.translate=shade.style.opacity='';view.style.removeProperty('--pv-on');sink(1)
   if(!from)return
   run(deck,road.map(d=>({translate:'0px '+d+'px'})),ms,how)
   for(const el of [shade,...edges,...face()]){
    const k=own(el),part=el===shade?VIEW.pull.shade:VIEW.pull.keys
    if(k)run(el,road.map(d=>({opacity:k*(1-Math.min(1,Math.abs(d)/part))})),ms,how)
   }
  }
  const pair=()=>{const [a,b]=points.values();return {x:(a.x+b.x)/2-w/2,y:(a.y+b.y)/2-h/2,d:Math.max(1,Math.hypot(a.x-b.x,a.y-b.y))}}
  function down(e){
   if(closing||e.button||points.size>1||e.target.closest('button'))return
   const p=at(e)
   points.set(e.pointerId,p)
   if(points.size===1)stock()
   if(points.size===2){
    dropTap()
    if(hold?.mode==='drop')putBack()
    if(!card()?.isReady){hold=null;return}
    stop();unroll();deck.classList.add('isHeld')
    hold={mode:'pinch',...pair(),z:zoom.z,px:zoom.x,py:zoom.y};return
   }
   // Взяли, пока он возвращается, — остаётся под пальцем там, где виден.
   const back=returning().length?parseFloat(getComputedStyle(deck).translate.split(' ')[1])||0:0
   if(back){
    dropTap();calm();pull(back);deck.classList.add('isHeld')
    hold={mode:'drop',id:e.pointerId,...p,base:back,past:[[e.timeStamp,p.y]]}
   }else{
    const isSecond=!!tap&&Math.hypot(p.x-tap.x,p.y-tap.y)<60
    if(isSecond)clearTimeout(tap.timer);else dropTap()
    hold={mode:'tap',id:e.pointerId,...p,base:0,isSecond,past:[[e.timeStamp,p.y]]}
   }
   if(e.pointerType==='mouse')deck.setPointerCapture(e.pointerId)
  }
  function move(e){
   if(closing||!hold||!points.has(e.pointerId))return
   const p=at(e),isMouse=e.pointerType==='mouse'
   points.set(e.pointerId,p)
   if(hold.mode==='pinch'){
    const it=card(),now=pair(),z=stretch(hold.z*now.d/hold.d,most(it)),k=z/hold.z
    return pose(it,z,now.x-(hold.x-hold.px)*k,now.y-(hold.y-hold.py)*k)
   }
   const dx=p.x-hold.x,dy=p.y-hold.y
   if(hold.mode==='tap'){
    if(Math.hypot(dx,dy)<6)return
    dropTap()
    const isAcross=Math.abs(dx)>Math.abs(dy)
    if(zoom.z>1)hold={...hold,...p,mode:isMouse?'pan':'none',left:card().box.scrollLeft,top:card().box.scrollTop}
    else if(isAcross)hold={...hold,...p,mode:isMouse?'slide':'none',left:deck.scrollLeft}
    else{hold={...hold,...p,mode:'drop'};hide()}
    if(hold.mode==='drop'||hold.mode==='slide')deck.classList.add('isHeld')
    return
   }
   hold.past.push([e.timeStamp,hold.mode==='slide'?p.x:p.y]);if(hold.past.length>6)hold.past.shift()
   if(hold.mode==='drop')pull(hold.base+dy)
   else if(hold.mode==='slide')deck.scrollLeft=hold.left-dx
   else if(hold.mode==='pan'){card().box.scrollLeft=hold.left-dx;card().box.scrollTop=hold.top-dy}
   else if(hold.mode==='drag')pose(card(),zoom.z,hold.px+dx,hold.py+dy)
  }
  // Скорость — по последним десятым долям секунды: палец, который успел остановиться, не бросает.
  const speedOf=({past},now)=>{const list=past.filter(([t])=>now-t<100),[a,b]=[list[0],list.at(-1)];return list.length>1&&b[0]>a[0]?(b[1]-a[1])/(b[0]-a[0]):0}
  function up(e){
   if(!points.delete(e.pointerId)||!hold||closing)return
   const was=hold,isLost=e.type!=='pointerup'
   if(was.mode==='pinch'){
    const [left]=points.keys()
    if(points.size){hold={mode:'drag',id:left,...points.get(left),px:zoom.x,py:zoom.y,past:[]};return}
   }
   hold=null;deck.classList.remove('isHeld')
   if(was.mode==='pinch'||was.mode==='drag'){
    const it=card(),z=limit(zoom.z,1,most(it)),free=room(it,z),k=z/zoom.z,x=limit(zoom.x*k,-free.x,free.x),y=limit(zoom.y*k,-free.y,free.y)
    return z===zoom.z&&x===zoom.x&&y===zoom.y?roll(it):zoomTo(z,x,y,250)
   }
   if(was.mode==='drop'){
    const speed=isLost?0:speedOf(was,e.timeStamp)
    return Math.abs(speed)>VIEW.pull.speed||!isLost&&Math.abs(drop)>h/4?dismiss({speed:Math.abs(speed)>VIEW.pull.speed?speed:drop}):putBack()
   }
   if(was.mode==='slide'){
    const by=deck.scrollLeft-was.left,speed=speedOf(was,e.timeStamp),from=Math.round(was.left/step())
    return scrollTo(from+(Math.abs(by)>w*.5||Math.abs(speed)>.3&&speed*by<0?Math.sign(by):0),true)
   }
   if(was.mode!=='tap'||isLost)return dropTap()
   const p=at(e),isSide=p.x<VIEW.edge||p.x>w-VIEW.edge            // у самых краёв нажатие ничего не значит
   if(was.isSecond){
    const it=card()
    dropTap()
    return !isSide&&it?.isReady&&void(zoom.z>1.001?zoomTo(1,0,0):zoomAt(most(it),fromMiddle(p)))
   }
   tap={...p,timer:setTimeout(()=>{tap=null;if(!closing&&!isSide)bare(!isBare)},VIEW.tap)}
  }
  on(deck,'pointerdown',down);on(deck,'pointermove',move)
  on($('.pvBack'),'pointerdown',()=>{if(!closing)stock()})
  for(const kind of ['pointerup','pointercancel'])on(deck,kind,up)
  // Вниз и вверх снимок ведём сами, двумя пальцами — тоже: родная прокрутка это касание не получает.
  on(deck,'touchstart',e=>{if((e.touches.length>1||hold?.mode==='drop')&&e.cancelable)e.preventDefault()},{passive:false})
  on(deck,'touchmove',e=>{
   if(!e.cancelable||!hold)return
   const p=at(e.touches[0]),isDown=hold.mode==='tap'&&zoom.z<=1&&Math.abs(p.y-hold.y)>2*Math.abs(p.x-hold.x)
   if(isDown||['drop','pinch','drag'].includes(hold.mode))e.preventDefault()
  },{passive:false})
  on(deck,'scroll',sway,{passive:true})
  on(deck,'wheel',e=>{
   if(!e.ctrlKey&&!e.metaKey){if(!zoom.isRolled&&Math.abs(e.deltaY)>Math.abs(e.deltaX))e.preventDefault();return}
   e.preventDefault()
   const it=card()
   if(closing||hold||!it?.isReady)return
   stop();unroll()
   const z=limit(zoom.z*Math.exp(-e.deltaY*.012),1,most(it)),p=fromMiddle(at(e)),k=z/zoom.z,free=room(it,z)
   pose(it,z,limit(p.x-(p.x-zoom.x)*k,-free.x,free.x),limit(p.y-(p.y-zoom.y)*k,-free.y,free.y))
   clearTimeout(restTimer);restTimer=setTimeout(()=>{if(!closing&&card()===it)roll(it)},120)
  },{passive:false})
  // Длинную подпись подняли — темнота под ней поднимается вместе с ней.
  on(words,'scroll',()=>low.style.setProperty('--pv-roll',Math.max(0,words.scrollTop)+'px'),{passive:true})
  on(view,'mousedown',e=>{if(closing)e.preventDefault()})           // и курсор из поля ответа не заберёт
  on(view,'click',e=>{
   e.stopPropagation()
   const key=e.target.closest('[data-pv]')
   if(closing||!key||hold)return
   switch(key.dataset.pv){
   case 'Back':return dismiss()
   case 'Find':return act('find',[items[index].id])
   case 'More':return more()
   case 'Prev':return scrollTo(index-1,true)
   case 'Next':return scrollTo(index+1,true)
   case 'Forward':return whole(key,false,ids=>act('forward',ids))
   case 'Erase':return askErase()
   case 'Retry':unmount(items[index].id);return mount(index)
   }
  })
  on(document,'keydown',e=>{
   if(stage.inert||closing||e.altKey||e.ctrlKey||e.metaKey||!['Escape','ArrowLeft','ArrowRight','+','=','-','0','Tab'].includes(e.key)||menu?.isOpen&&e.key!=='Escape')return
   e.preventDefault();e.stopPropagation()
   if(hold)return
   if(e.key==='Escape')return back()
   if(e.key==='ArrowLeft'||e.key==='ArrowRight')return scrollTo(index+(e.key==='ArrowLeft'?-1:1),true)
   if(e.key!=='Tab')return card()?.isReady&&zoomAt(e.key==='0'?1:limit(e.key==='-'?zoom.z/1.5:zoom.z*1.5,1,most(card())),{x:0,y:0})
   if(isBare)bare(false)
   const keys=$$('button:not(:disabled)').filter(k=>k.offsetWidth&&(!k.closest('.pvSlide')||card().page.contains(k))),now=view.getRootNode().activeElement
   if(keys.length)keys[(keys.indexOf(now)+(e.shiftKey?-1:1)+keys.length)%keys.length].focus({preventScroll:true})
  },{capture:true})
  const back=()=>{menu?.isOpen?menu.shut():dismiss()}

  // ── размеры ──
  const watch=new ResizeObserver(()=>{
   if(closing||w===stage.clientWidth&&h===stage.clientHeight||!stage.clientWidth)return
   const it=card(),was=it.w&&{w:it.w,h:it.h}
   points.clear();hold=null;deck.classList.remove('isHeld');calm();if(drop)putBack()
   if(zoom.z!==1)unzoom(it)
   w=stage.clientWidth;h=stage.clientHeight
   for(const one of cards.values())size(one)
   deck.scrollLeft=index*step();rollRail(index)
   if(was)run(it.frame,[{scale:was.w/it.w+' '+was.h/it.h},{scale:'1 1'}],VIEW.grow,{easing:VIEW.ease})
  })
  watch.observe(stage)
  // Снимков стало больше или меньше: прислали новый, удалили. Тот, на который смотрят, остаётся на месте.
  function sync(fresh){
   const ids=fresh.map(item=>item.id)
   if(closing)return
   if(!fresh.length)return dismiss({isAway:true})
   if(ids.join()===items.map(item=>item.id).join()){items=fresh;caption(items[index].caption||'');return hide()}
   const id=items[index].id,cells=new Map(items.map((item,i)=>[item.id,deck.children[i]])),stays=new Set(ids)
   for(const [id,cell] of cells)if(!stays.has(id)){if(cards.has(id))unmount(id);cell.remove()}
   let next=deck.firstElementChild
   for(const id of ids){
    if(next&&cells.get(id)===next)next=next.nextElementSibling
    else deck.insertBefore(document.createElement('div'),next)
   }
   const at=ids.indexOf(id)
   items=fresh;index=at<0?Math.min(index,fresh.length-1):at;deck.classList.toggle('isLone',items.length<2)
   deck.scrollLeft=index*step();turn(index)
  }

  life.signal.addEventListener('abort',()=>{
   dropTap();clearTimeout(tagTimer);clearTimeout(noteTimer);clearTimeout(restTimer);watch.disconnect()
   reveal();twin?.remove();if(!closing)sink(0,0)
   view.getAnimations({subtree:true}).forEach(a=>a.cancel())
   view.remove();stage.classList.remove('pvStage');stage.style.pointerEvents=''
   close(stage)
  },{once:true})
  Object.assign(life,{dismiss,back,sync})

  deck.append(...items.map(()=>document.createElement('div')));deck.classList.toggle('isLone',items.length<2)
  w=stage.clientWidth;h=stage.clientHeight
  const spot=reduced()?null:spotOf(index)
  turn(index,true);deck.scrollLeft=index*step();rise(spot)
 }
 // Снимок уже летит обратно — просмотра для остальных больше нет.
 return {open,reset,active:()=>!!session&&!session.isLeaving,dismiss:how=>session?.dismiss(how),back:()=>session?.back(),sync:items=>session?.sync(items)}
}
