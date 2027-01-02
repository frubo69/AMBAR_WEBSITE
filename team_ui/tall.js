 // ── высокая карточка ──
 // Поднимается снизу почти во весь экран, а раздел под ней отъезжает вглубь: «Закреплённые», «Переслать». За шапку её тянут вниз.
 // Карточка, тень под ней и раздел в глубине ходят вместе, от одного числа: 1 — открыта, 0 — ушла вниз.
 const TALL={go:250,fling:900}
 let tall=null,tallSpeed=0      // с какой скоростью карточку отпустили, точек в миллисекунду
 // kind — под каким именем её закрывает closeOverlay; come, easing — как поднимается; deep — насколько сужается раздел под ней;
 // fill — наполнить до подъёма; shut — карточка закрывается, вернёт, что убрать, когда она уедет.
 function openTall({kind,label,look,html,come=500,easing=CALM,deep=32,fill,shut}){
   const photo=gallery.active()&&$('.pvStage'),el=document.createElement('div')     // над открытым фото: оно остаётся под листом
   photo?photo.inert=true:closeOverlay()
   gestures.reset()
   el.className='tallSheet'+(photo?' isOver':'')
   el.innerHTML='<i class="tallShade"></i><section class="tallCard '+look+'" role="dialog" aria-modal="true" aria-label="'+label+'">'+html+'</section>'
   const card=$('.tallCard',el)
   $('.layout').after(el)
   tall={el,card,come,easing,deep,shut,all:[]};modal=kind
   fill?.(card)
   // Раздел под карточкой не запираем: пересчёт его строк останавливал карточку под отпущенным пальцем. Лист и так закрывает всё.
   el.onkeydown=e=>{
     if(e.key!=='Tab')return
     const keys=$$('button,input,textarea',el).filter(key=>!key.disabled&&key.offsetParent)
     e.preventDefault();keys.at((keys.indexOf(focusedNode())+(e.shiftKey?-1:1))%keys.length)?.focus({preventScroll:true})
   }
   $('header button',card).focus({preventScroll:true})
   moveTall(0,1,come,easing).catch(()=>{});dragTall($('header',card))
 }
 const tallAt=()=>1-new DOMMatrix(getComputedStyle(tall.card).transform).m42/tall.card.offsetHeight
 function moveTall(from,to,ms,easing,run=motion){
   const {el,card,all,deep}=tall,back=$('.layout'),high=card.offsetHeight,wide=back.offsetWidth
   const top=Math.max(0,(parseFloat(getComputedStyle(root).getPropertyValue('--team-top'))||0)-8)
   const pose=k=>[{transform:'translateY('+high*(1-k)+'px)'},{opacity:k},{scale:1-deep/wide*k,translate:'0px '+top*k+'px'}],[a,b]=[pose(from),pose(to)]
   back.classList.add('tallBehind')
   const fresh=[card,$('.tallShade',el),back].map((part,i)=>run(part,[a[i],b[i]],ms,{easing,fill:'both'})).filter(Boolean)
   for(const old of all.splice(0,all.length,...fresh))old.cancel()
   return fresh[0]?.finished||Promise.resolve()
 }
 // Отпустили — едет дальше сразу, не дожидаясь своего первого кадра: он и так на экране.
 const tallGo=(part,frames,duration,extra)=>part.animate(frames,{duration,...extra})
 function dragTall(head){
   let d=null
   const held=(...all)=>{const a=tallGo(...all);a.pause();return a}
   head.onpointerdown=e=>{
     if(d||e.button||!e.isPrimary||e.target.closest('button'))return
     d={id:e.pointerId,y:e.clientY,last:e.clientY,at:e.timeStamp,speed:0};head.setPointerCapture(e.pointerId)
   }
   head.onpointermove=e=>{
     if(e.pointerId!==d?.id||!tall)return
     const high=tall.card.offsetHeight
     if(d.from===undefined){d.from=tallAt();moveTall(0,1,1000,'linear',held).catch(()=>{})}
     d.speed=d.speed*.4+(e.clientY-d.last)/Math.max(1,e.timeStamp-d.at)*600;d.last=e.clientY;d.at=e.timeStamp
     const k=Math.min(1,Math.max(0,d.from-(e.clientY-d.y)/high))
     for(const a of tall.all)a.currentTime=1000*k
   }
   head.onpointerup=head.onpointercancel=head.onlostpointercapture=e=>{
     if(e.pointerId!==d?.id)return
     const {from,speed}=d
     d=null
     if(!tall||from===undefined)return
     if(e.type==='pointerup'&&(speed>TALL.fling||tallAt()<.5&&speed>-TALL.fling)){tallSpeed=Math.max(.01,speed/1000);return closeOverlay()}
     moveTall(tallAt(),1,tall.come,tall.easing,tallGo).catch(()=>{})
   }
 }
 // Зовёт closeOverlay: «назад», переход в другой чат, нажатие на сообщение.
 function shutTall(){
   const it=tall
   if(!it)return
   it.el.inert=true
   // Брошенная уходит тем быстрее, чем сильнее бросили, и со своей скорости. Сама — когда готово то, что под ней: там мог собраться другой чат.
   const at=tallAt(),ms=tallSpeed?Math.min(300,400/Math.max(1,tallSpeed)):TALL.go,slope=Math.min(2.3,tallSpeed*ms/Math.max(1,at*it.card.offsetHeight))
   const gone=moveTall(at,0,ms,tallSpeed?'cubic-bezier(.42,'+(.42*slope).toFixed(3)+',.58,1)':'ease',tallSpeed?tallGo:motion),back=$('.layout'),tidy=it.shut?.()
   tall=null;tallSpeed=0
   const done=()=>{
     for(const a of it.all)a.cancel()
     if(!tall)back.classList.remove('tallBehind')
     it.el.remove();tidy?.()
   }
   reduced()?done():gone.then(done,done)
 }
