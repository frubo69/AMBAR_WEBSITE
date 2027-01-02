// ── знак на кнопке записи ──
// Микрофон и камера — один рисунок одной линией: дужка поднимается и смыкается в рамку, капсула сжимается в объектив, ножка
// прячется. Размеры и ход сняты с записи экрана телеграма на айфоне, рисунок свой. p: ноль — микрофон, единица — камера.
const REC_SIGN={ms:170,ease:'cubic-bezier(.35,.15,.2,.78)'}
function recLines(p){
 const n=x=>+x.toFixed(2),w=8.5+2.5*p,low=7.9+3.1*p,r=8.5-1.3*p,side=w-7.2
 // Докуда поднялись концы дужки: сколько от них по рамке до её середины наверху — бок, угол, верх.
 const left=13*(1-p**1.25),past=left-side,turn=Math.min(Math.PI/2,Math.max(0,past/7.2)),down=Math.max(0,past-3.6*Math.PI)
 const isTop=past<0,isBent=past<3.6*Math.PI,tx=n(side+7.2*Math.sin(turn)),ty=n(-side-7.2*Math.cos(turn)+down)
 const x=4.5+.5*p,top=5.85*p-10.85+x,end=3.85+1.15*p-x
 return (isTop?'M'+n(-left)+' '+n(-w)+'H'+n(-side):'M'+-tx+' '+ty)+(isBent?'A7.2 7.2 0 0 0 '+n(-w)+' '+n(-side):'')+
  'V'+n(low-r)+'A'+n(r)+' '+n(r)+' 0 0 0 '+n(r-w)+' '+n(low)+'H'+n(w-r)+'A'+n(r)+' '+n(r)+' 0 0 0 '+n(w)+' '+n(low-r)+
  'V'+n(down-side)+(isBent?'A7.2 7.2 0 0 0 '+tx+' '+ty:'')+(isTop?'H'+n(left):'')+
  'M'+n(-x)+' '+n(top)+'A'+n(x)+' '+n(x)+' 0 0 1 '+n(x)+' '+n(top)+'V'+n(end)+'A'+n(x)+' '+n(x)+' 0 0 1 '+n(-x)+' '+n(end)+'Z'+
  'M0 '+n(low)+'V'+n(12.05-1.05*p)
}
const recSign=p=>'<svg class="recSign" width="26" height="26" viewBox="-13 -13 26 26" fill="none" stroke="currentColor" stroke-width="1.67" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+recLines(p)+'"/></svg>'
// Скрепка и самолётик — той же линией и в том же поле, середина в нуле.
const clipSign='<svg width="26" height="26" viewBox="-13 -13 26 26" fill="none" stroke="currentColor" stroke-width="1.67" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path transform="rotate(-45)" d="M4.2 8.2H-3.85A7.5 7.5 0 0 1 -3.85 -6.8H6.3A5.35 5.35 0 0 1 6.3 3.9H-4A3.05 3.05 0 0 1 -4 -2.2H4.15"/></svg>'
const planeSign='<svg width="26" height="26" viewBox="-13 -13 26 26" fill="currentColor" stroke="currentColor" stroke-linejoin="round" aria-hidden="true"><path stroke-width="1.5" d="M8.1 -7.35L-10.1 .1 -6.1 1.4 5.9 -5.5 -1.7 3 5.7 7.7Z"/></svg>'
const recCalm=()=>document.hidden||matchMedia('(prefers-reduced-motion: reduce)').matches
// Один знак перетекает в другой от того, что видно сейчас. Чат только открыли — стоит сразу нужный.
function turnSign(button,isVideo){
 const svg=button.querySelector('.recSign'),to=isVideo?1:0
 if(!svg){button.innerHTML=recSign(to);button.firstChild._p=to;return}
 const draw=p=>{svg._p=p;svg.firstChild.setAttribute('d',recLines(p))},from=svg._p
 cancelAnimationFrame(svg._turn);svg._clock?.cancel()
 if(from===undefined||recCalm())return draw(to)
 const clock=svg._clock=whenSeen(svg.animate([{opacity:1},{opacity:1}],{duration:REC_SIGN.ms,easing:REC_SIGN.ease}))
 const step=()=>{
  const at=clock.effect.getComputedTiming().progress
  draw(at===null?to:from+(to-from)*at)
  if(at!==null)svg._turn=requestAnimationFrame(step)
 }
 step()
}
// Под пальцем кнопка набухает, отпустили — садится пружиной: проскакивает чуть меньше себя, чуть больше и встаёт.
function armKey(button,isOn){
 if(button.classList.contains('recArming')===isOn)return
 const now=parseFloat(getComputedStyle(button).scale)||1,by=now-1
 button.classList.toggle('recArming',isOn)
 button._swell?.cancel()
 button._swell=recCalm()?null:isOn?
  button.animate([{scale:now},{scale:1.37}],{duration:115,easing:'cubic-bezier(.3,.45,.55,1)',fill:'forwards'}):
  button.animate([{scale:now,easing:'cubic-bezier(.36,.06,.6,1)'},{scale:1-.27*by,offset:.42,easing:'cubic-bezier(.37,0,.63,1)'},
   {scale:1+.07*by,offset:.78,easing:'cubic-bezier(.37,0,.63,1)'},{scale:1}],{duration:570})
}
