// ── строка поиска, которая складывается ──
// Как в телеграме: список поехал вверх — поле сжимается к своему верху, надпись в нём гаснет первой, и его место занимает то, что
// стояло ниже. Остановили на полпути — список сам доезжает туда, куда ближе. Место под полем (.foldSeat) уезжает вместе со списком,
// поэтому край поля от него не отстаёт, даже если страница считает кадр позже.
const FOLD={high:54,ink:.23,slow:.8}
function makeFold({roll,find,signal,isOff=()=>false}){
 const on=(el,name,fn)=>el.addEventListener(name,fn,{signal,passive:true})
 let now=-1,isHeld=false,timer=0,last={y:0,at:0},speed=0
 function draw(){
   const k=isOff()?0:Math.round(Math.max(0,Math.min(1,roll.scrollTop/FOLD.high))*1000)/1000
   if(k===now)return
   now=k;find.style.setProperty('--fold',k);find.classList.toggle('isFolded',k>0)
 }
 function rest(){
   clearTimeout(timer)
   const y=roll.scrollTop
   if(isHeld||isOff()||y<=0||y>=FOLD.high)return
   roll.scrollTo({top:y<FOLD.high/2?0:FOLD.high,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
 }
 on(roll,'scroll',()=>{
   const y=roll.scrollTop,at=performance.now()
   speed=(y-last.y)/Math.max(1,at-last.at);last={y,at}
   draw();clearTimeout(timer);timer=setTimeout(rest,120)
 })
 // Отпустили не на ходу — доезжает сразу, не дожидаясь, пока список встанет.
 const free=()=>{isHeld=false;performance.now()-last.at>90||Math.abs(speed)<=FOLD.slow?rest():0}
 on(roll,'touchstart',()=>{isHeld=true;clearTimeout(timer)})
 on(roll,'touchend',free);on(roll,'touchcancel',free)
 signal?.addEventListener('abort',()=>clearTimeout(timer))
 draw()
 return {draw,rest}
}
