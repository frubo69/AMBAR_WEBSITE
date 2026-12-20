// One source of time for the game and storefront. The bridge supplies server-adjusted epoch ms.
// This component is display-only. The server decides when ranked play closes.
export function mountCountdown(host,{endsAt,now=Date.now,lang='ru',compact=false,onEnd}={}){
  const en=lang==='en',labels=compact?(en?['days','hrs','min','sec']:['дни','часы','мин','сек']):(en?['Days','Hours','Minutes','Seconds']:['Дни','Часы','Минуты','Секунды']);
  const reduce=globalThis.matchMedia?.('(prefers-reduced-motion: reduce)');
  const clock=document.createElement('span');
  clock.className='dr-dial'+(compact?' dr-dial-mini':'');
  clock.setAttribute('role','timer');
  clock.setAttribute('aria-live','off');
  clock.innerHTML=labels.map(label=>`<span class="dr-dial-unit" aria-hidden="true"><span class="dr-drum"></span><span class="dr-dial-name">${label}</span></span>`).join('');
  const drums=[...clock.querySelectorAll('.dr-drum')];
  host.append(clock);
  let deadline=Number(endsAt),timer,previous=null,finished=false,visible=true,paused=false,disposed=false;
  function render(seconds){
    if(previous===seconds)return;
    const values=[Math.floor(seconds/86400),Math.floor(seconds/3600)%24,Math.floor(seconds/60)%60,seconds%60];
    const roll=previous===seconds+1&&!reduce?.matches;
    const [d,h,m,s]=values;
    clock.setAttribute('aria-label',en?`Results in ${d} d ${h} h ${m} min ${s} s`:`До итогов ${d} дн. ${h} ч ${m} мин ${s} сек`);
    for(let i=0;i<4;i++){
      const digits=String(values[i]).padStart(2,'0'),dial=drums[i];
      if(dial.childElementCount!==digits.length){
        dial.innerHTML='<span class="dr-slot"><span class="dr-reel"></span></span>'.repeat(digits.length);
        dial.classList.toggle('dr-dial-long',digits.length>2);
      }
      for(let j=0;j<digits.length;j++){
        const reel=dial.children[j].firstElementChild,old=reel.textContent;
        if(old===digits[j])continue;
        reel.getAnimations?.().forEach(a=>a.cancel());
        reel.textContent=digits[j];
        if(roll&&old&&reel.animate){
          // Two consecutive glyphs on one strip. The old glyph drops away as the next lands.
          reel.dataset.old=old;
          reel.animate([{transform:'translateY(-100%)'},{transform:'translateY(2.4%)',offset:.84},{transform:'translateY(0)'}],
            {duration:compact?225:305,easing:'cubic-bezier(.2,.61,.27,1)'});
        }
      }
    }
    previous=seconds;
  }
  function sync(){
    clearTimeout(timer);
    if(disposed||paused||!visible||document.hidden||finished)return;
    const ms=deadline-now();
    if(!Number.isFinite(ms)){clock.hidden=true;return}
    clock.hidden=false;
    const seconds=Math.max(0,Math.ceil(ms/1000));
    render(seconds);
    if(!seconds){finished=true;onEnd?.();return}
    // Align each update to the next true second, including after backgrounding or a clock resync.
    timer=setTimeout(sync,Math.max(1,Math.ceil(ms-(seconds-1)*1000)));
  }
  const observer=typeof IntersectionObserver==='function'?new IntersectionObserver(([entry])=>{
    const current=entry.isIntersecting&&entry.intersectionRatio>0;
    if(visible!==current){visible=current;sync()}
  },{threshold:[0,.001]}):null;
  observer?.observe(clock);
  document.addEventListener('visibilitychange',sync);
  sync();
  return {
    update(next){
      const value=Number(next);
      if(value!==deadline){deadline=value;previous=null;finished=false;if(clock.hidden){clock.hidden=false;visible=true}}
      sync();
    },
    pause(){paused=true;clearTimeout(timer)},
    resume(){paused=false;sync()},
    destroy(){
      disposed=true;clearTimeout(timer);observer?.disconnect();
      document.removeEventListener('visibilitychange',sync);clock.remove();
    }
  };
}
