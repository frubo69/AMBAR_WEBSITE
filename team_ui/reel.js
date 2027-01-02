// ── список под прозрачной шапкой ──
// Как в телеграме: строки уходят под шапку и видны сквозь неё. Поиск и вкладки лежат в самом списке, поэтому едут вместе с ним:
// поиск складывается (fold.js), а вкладки доезжают до ряда кнопок и там стоят. Так устроены чаты, контакты и звонки (reel.css).
const REEL={seek:400,fade:200,lead:58,row:80,ease:'cubic-bezier(.38,.7,.125,1)',tone:[26,25,28]}
const REELS=new Set()
// Начало списка: место под ряд кнопок, поиск, под ним вкладки и место под плеер.
const reelTop=(find,kinds='')=>'<i class="reelTop"></i><div class="foldSeat"><div>'+find+'</div></div><div class="reelBar">'+kinds+'<i class="deckSeat"></i></div>'
// last() — последняя из закреплённых строк; clean() — поиск закончили, страница показывает всё, что было до него.
function makeReel({pane,icon,signal,last=()=>null,clean=()=>{}}){
 const roll=pane.querySelector('.reel'),find=roll.querySelector('.find'),input=find.querySelector('input'),bar=roll.querySelector('.reelBar')
 const head=pane.querySelector('.ibhead,.hubHead'),deck=pane.closest('#amt').querySelector(':scope>.playBar'),rest=document.createElement('button')
 let isSeeking=false,low=0,high=1,full=1,tone='',due=0,beside=null,shown=0,melt=null
 rest.type='button';rest.className='reelRest cursor-interaction';rest.innerHTML=icon('X',20)
 rest.setAttribute('aria-label','Закончить поиск')
 pane.append(rest);pane.classList.remove('isSeeking')
 const fold=makeFold({roll,find,signal,isOff:()=>isSeeking})
 const below=()=>[...roll.children].filter(el=>!el.matches('.reelTop,.foldSeat,.reelBar,.fdAdjacent')&&el.offsetHeight)
 const tabs=()=>isSeeking?null:[...bar.querySelectorAll('.reelKinds')].find(el=>el.offsetHeight)
 // Плеер стоит под вкладками, на одном стекле с ними. Сам он лежит над страницей, и место ему говорит список.
 function seat(){
   if(!deck||deck.hidden||!roll.offsetWidth||roll.closest('.parting'))return
   const kinds=tabs()?.offsetHeight||0,y=bar.getBoundingClientRect().top-roll.getBoundingClientRect().top+kinds+'px'
   if(deck.style.getPropertyValue('--seat')!==y)deck.style.setProperty('--seat',y)
   deck.toggleAttribute('data-alone',!kinds)
 }
 // Пока список катится, плеер в нём — двойник: он лежит в самом списке и едет с ним кадр в кадр, а настоящий отставал бы от
 // вкладок. Остановился — снова настоящий. Нажать его можно и на ходу: он на том же месте, только прозрачный.
 let lent=null,isHeld=false,idle=0
 function home(){clearTimeout(idle);lent?.drop();lent=null;deck?.classList.remove('isLent')}
 function lend(){
   clearTimeout(idle)
   if(!isHeld)idle=setTimeout(home,160)
   if(lent||!deck||deck.hidden||deck.dataset.seat||'wait' in deck.dataset||roll.offsetWidth<deck.parentElement.clientWidth-2||roll.closest('.parting'))return
   lent=playerTwin(deck)
   lent.el.dataset.seat='list';lent.el.style.transform=''
   bar.append(lent.el);deck.classList.add('isLent')
 }
 // Шапка — цвета закреплённых строк, пока они под ней: чем меньше их осталось, тем она чернее.
 function draw(){
   seat()
   const own=low?share((low-roll.scrollTop)/high)*full:0,goal=beside?own+(beside.k-own)*beside.part:own
   const part=melt?share((performance.now()-melt.at)/REEL.seek):1,now=REEL.tone.map(v=>Math.round(v*(shown=melt?melt.k+(goal-melt.k)*part:goal))).join(' ')
   if(part===1)melt=null
   if(now!==tone)roll.style.setProperty('--tone',tone=now)
 }
 const share=x=>Math.max(0,Math.min(1,x))
 // Папку листают: рядом едет соседняя (layer), и цвет шапки — между обеими, по доле каждой на экране.
 function lean(layer,part=0){
   if(!layer&&!beside)return
   const row=layer&&layer!==beside?.layer?[...layer.querySelectorAll('.swipeRow')].filter(x=>x.querySelector(':scope>.pinned')).at(-1):null
   beside=layer?{layer,part:share(part),k:layer===beside?.layer?beside.k:row?share((row.getBoundingClientRect().bottom-roll.getBoundingClientRect().top)/high):0}:null
   draw()
 }
 // Строки сменились — где теперь кончаются закреплённые.
 function mark(){
   const row=isSeeking?null:last(),box=row?.offsetParent
   high=Math.max(1,roll.firstElementChild.offsetHeight+FOLD.high+bar.offsetHeight)
   low=row?.offsetHeight?(box===roll?0:box.offsetTop)+row.offsetTop+row.offsetHeight:0
   full=row?share(row.offsetHeight/REEL.row):1                        // архив выдвигается — цвет прибывает вместе с ним
   fold.draw();draw()
 }
 // Поиск открыли или закончили — цвет закреплённых не пропадает рывком, а тает.
 function fade(){
   melt={k:shown,at:performance.now()}
   const step=()=>{if(!melt||signal.aborted)return;draw();requestAnimationFrame(step)}
   requestAnimationFrame(step)
 }
 const soon=()=>{due||=requestAnimationFrame(()=>{due=0;mark()})}
 // Поиск: ряд кнопок уходит вверх, поле встаёт на его место, справа от него — крестик. Вкладок, пока ищут, нет.
 // change() — что страница меняет, пока этого не видно.
 function seek(isOn,change=()=>{},isAtOnce=false){
   if(isSeeking===isOn)return
   const calm=isAtOnce||isCalm()||!roll.offsetWidth,place=el=>el.getBoundingClientRect(),hasDeck=!!deck&&!deck.hidden&&!!deck.offsetWidth
   const parts=[find,...below()],words=[...find.children].filter(el=>place(el).width),kinds=tabs()
   const was=parts.map(place),left=words.map(el=>place(el).left),edge=place(bar).bottom,rail=kinds&&place(kinds).top,deckTop=hasDeck&&place(deck).top
   isSeeking=isOn
   if(!calm)fade()
   pane.classList.toggle('isSeeking',isOn);find.classList.toggle('isOpen',isOn)
   if(!isOn){input.value='';input.blur()}
   change()
   roll.scrollTop=0;mark()
   if(calm)return
   const go=(el,frames,ms=REEL.seek,easing=REEL.ease,pseudoElement)=>whenSeen(el.animate(frames,{duration:ms,easing,...pseudoElement&&{pseudoElement}}))
   const from=(a,b,more={},end={})=>[{translate:'0px '+(a-b)+'px',...more},{translate:'0px 0px',...end}]
   const now=parts.map(place)
   parts.forEach((el,i)=>go(el,i?from(was[i].top,now[i].top):from(was[0].top,now[0].top,{width:was[0].width+'px'},{width:now[0].width+'px'})))
   // Слово стояло посередине поля — съезжает к его краю, и обратно.
   words.forEach((el,i)=>{if(place(el).width)go(el,[{translate:left[i]-place(el).left+'px 0px'},{translate:'0px 0px'}])})
   for(const layer of ['::before','::after'])go(bar,from(edge,place(bar).bottom),REEL.seek,REEL.ease,layer)
   if(hasDeck)go(deck,from(deckTop,place(deck).top))
   const line=kinds||tabs()
   if(line){
     // Уходят вкладки вверх за полем, а возвращаются вместе со строками, которые стоят под ними.
     const way=isOn||!parts[1]?from(rail??was[0].top,isOn?place(line).top:now[0].top):from(was[1].top,now[1].top)
     go(line,way.map((x,i)=>({...x,opacity:+(isOn?!i:i>0),visibility:'visible'})),isOn?REEL.fade:REEL.seek)
   }
   const lift=[{translate:'0px 0px',opacity:1},{translate:'0px -'+REEL.lead+'px',opacity:0}],pop=[{opacity:0,scale:.6},{opacity:1,scale:1}]
   go(head,isOn?lift:lift.reverse())
   go(rest,isOn?pop:pop.reverse(),isOn?REEL.seek:REEL.fade)
 }
 const close=()=>seek(false,clean)
 input.addEventListener('focus',()=>seek(true),{signal})
 input.addEventListener('keydown',e=>{
   if(e.key!=='Escape'||e.defaultPrevented||e.isComposing||!isSeeking)return
   e.preventDefault();e.stopPropagation();close()
 },{signal})
 rest.addEventListener('mousedown',e=>e.preventDefault(),{signal})
 rest.addEventListener('click',e=>{e.stopPropagation();close()},{signal})
 roll.addEventListener('scroll',()=>{lend();draw()},{signal,passive:true})
 for(const kind of ['touchstart','touchend','touchcancel','wheel'])roll.addEventListener(kind,e=>{isHeld=!!e.touches?.length;lend()},{signal,passive:true})
 // Палец повёл список — строка под ним больше не нажата: сама страница держит её нажатой, пока палец не отпустят.
 let freed=null
 roll.addEventListener('pointerdown',()=>{freed?.classList.remove('isFree');freed=null},{signal,passive:true})
 roll.addEventListener('pointercancel',e=>{freed=e.target.closest?.('button');freed?.classList.add('isFree')},{signal,passive:true})
 const eye=new ResizeObserver(mark)
 for(const el of [roll,...roll.querySelectorAll(':scope>:is(.rows,.hubRows,.invShelf)')])eye.observe(el)
 const reel={roll,bar,tabs,below,seat,home,draw,lean,mark,soon,close,drop:()=>seek(false,undefined,true),get isSeeking(){return isSeeking}}
 REELS.add(reel)
 signal.addEventListener('abort',()=>{eye.disconnect();cancelAnimationFrame(due);home();REELS.delete(reel);rest.remove()},{once:true})
 return reel
}
// Вкладку нажали ещё раз: поиск заканчивается, а список едет к началу.
function reelUp(pane){
 const reel=[...REELS].find(r=>pane.contains(r.roll))
 if(reel?.isSeeking)reel.close()
 else reel?.roll.scrollTo({top:0,behavior:isCalm()?'instant':'smooth'})
}
// Чья прокрутка была у соседней папки: шапка у всех одна, и сложенный поиск остаётся сложенным, а раскрытый — раскрытым.
function reelRest(now,saved){
 const isShut=y=>y>=FOLD.high-1
 return isShut(now)===isShut(saved)?saved:isShut(now)?FOLD.high:0
}
