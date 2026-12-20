import {icon} from './pixels.mjs';

// Cosmetic preference only. A Telegram ID namespaces the local cache, never access or scores.
// Telegram already isolates the cloud key per user and bot. No PII is sent with the preference.
const flagKey='ambar_dr_offers_seen', knownFlags=new Map();
export function flagPreference(telegram,notify){
  const uid=telegram?.initDataUnsafe?.user?.id;
  const key=flagKey+':'+(uid||'guest');
  let cloud,reading=false,active=true;
  try{
    if(uid&&telegram.isVersionAtLeast?.('6.9')&&telegram.CloudStorage?.getItem&&telegram.CloudStorage?.setItem)
      cloud=telegram.CloudStorage;
  }catch{}
  let saved=knownFlags.get(key);
  try{saved=localStorage.getItem(key)||saved}catch{}
  let seen=saved==='1'||saved==='pending';
  function cache(value){
    seen=true;
    knownFlags.set(key,value);
    try{localStorage.setItem(key,value)}catch{}
  }
  function upload(){
    if(!cloud)return;
    try{cloud.setItem(flagKey,'1',(err,ok)=>{if(!err&&ok!==false)cache('1')})}catch{}
  }
  if(seen){
    if(saved==='pending')upload();
  }else if(cloud){
    // Do not flash a hint while a previously saved setting is being fetched.
    reading=true;
    try{
      cloud.getItem(flagKey,(err,value)=>{
        reading=false;
        if(!err&&value==='1')cache('1');
        if(active)notify();
      });
    }catch{reading=false}
  }
  return {
    allowed:()=>!reading&&!seen&&!knownFlags.has(key),
    learn(){
      if(seen)return;
      cache(uid?'pending':'1');
      upload();
    },
    changed(event){
      if(event.key!==key||!['1','pending'].includes(event.newValue))return;
      knownFlags.set(key,event.newValue);
      seen=true;
      notify();
    },
    destroy(){active=false}
  };
}

const tapArt=`<span class="dr-tap-guide" aria-hidden="true">
  <svg class="dr-tap-burst" width="36" height="18" viewBox="0 0 18 9" shape-rendering="crispEdges" fill="#ffe392">
    <path d="M1 3h3v1H1zM14 3h3v1h-3zM4 6h1v1H4zM3 7h1v1H3zM13 6h1v1h-1zM14 7h1v1h-1z"/>
    <path fill="#fff9d8" d="M4 1h1v1H4zM5 2h1v1H5zM13 1h1v1h-1zM12 2h1v1h-1z"/>
  </svg>
  <svg class="dr-tap-hand" width="32" height="38" viewBox="0 0 16 19" shape-rendering="crispEdges">
    <path fill="#180f2c" d="M5 0h2v1h1v4h2v1h3v1h2v1h1v6h-1v2h-1v3H5v-3H4v-1H3v-1H2v-2H1v-1H0V8h1V7h2v1h1V1h1z"/>
    <path fill="#fffcdf" d="M5 1h2v9H4V9H3V8H1v3h1v1h1v2h1v1h1v1h9v-2h1V8h-2v3h-1V7h-2v3H9V6H8v4H7V9H5z"/>
    <path fill="#fffcdf" d="M5 1h2v9H5zM7 10h3v3H7zM8 6h1v4H8z"/>
    <path fill="#d7bfd3" d="M6 2h1v7H6zM1 9h1v1h1v1h1v2H3v-1H2v-1H1zM14 9h1v5h-1v2H5v-1H4v-1h2v1h6v-1h1v-2h1z"/>
    <path fill="#fff" d="M5 1h1v6H5zM5 10h2v3H5z"/>
    <path fill="#26162f" d="M5 15h9v1H5z"/>
    <path fill="#ffcf74" d="M6 16h7v2H6z"/>
    <path fill="#fff4b4" d="M6 16h5v1H6z"/><path fill="#b67044" d="M11 16h2v2h-2z"/>
  </svg></span>`;

// Two independent layers in the original hero. The cup is never in PROMO_SLIDES.
// The host owns images, pagination, commercial actions and the six-second ad timer.
export function mountPromos(hero,first,{lang='ru',startAds,stopAds,hasAds=()=>true,telegram}={}){
  const track=hero.querySelector('#promo-track'),dots=hero.querySelector('#promo-dots');
  const t=(ru,en)=>lang==='en'?en:ru,reduce=matchMedia('(prefers-reduced-motion: reduce)');
  const button=document.createElement('button');
  button.type='button';button.id='dr-promo-flag';
  button.setAttribute('aria-controls','dr-catalog promo-track promo-dots');
  button.innerHTML='<span class="dr-flag-fabric"><span class="dr-flag-label"></span></span>';
  button.insertAdjacentHTML('beforeend',tapArt);
  const label=button.querySelector('.dr-flag-label');
  const offers='<svg aria-hidden="true" width="15" height="15" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round"><rect x="4.3" y="3.8" width="11.4" height="12.4" rx="2.1"/><path d="M1.4 6.4v7.2m17.2-7.2v7.2M7.5 9.8h5"/></svg>';
  hero.classList.add('dr-promos');hero.append(button);
  let mode='cup',visible=true,intersect=!window.IntersectionObserver,covered=false,disposed=false,running=false,ended=false;
  const abort=new AbortController(),listen=(node,key,cb)=>node.addEventListener(key,cb,{signal:abort.signal});
  const blockers=['hs-overlay','promo-modal','promo-info-ov','aod-ov'].map(id=>document.getElementById(id)).filter(Boolean);
  // Заставка магазина при запуске накрывает весь экран и уходит сама (её узел
  // удаляется): пока она стоит, флажок накрыт, и отсчёт подсказки идёт от её ухода.
  const splash=document.getElementById('ban-check-blocker');
  const adsActive=()=>!disposed&&mode==='ads'&&visible&&!covered;
  const canAuto=()=>adsActive()&&intersect&&!document.hidden&&!reduce.matches;
  // Only schedule a cue when the ribbon itself is on screen. A partial hero
  // can be visible below the sticky category bar after the flag has scrolled away.
  let hintTimer=null,flagInView=!window.IntersectionObserver;
  const hint=flagPreference(telegram,()=>queueMicrotask(sync));
  listen(window,'storage',hint.changed);
  const canHint=()=>hint.allowed()&&!disposed&&mode==='cup'&&visible&&intersect&&flagInView&&
    !button.hidden&&!covered&&!document.hidden&&!reduce.matches;
  let pressTimer;
  function clearPress(){
    clearTimeout(pressTimer);
    button.classList.remove('dr-tap-hit');
  }
  function cancelHint(){
    clearPress();
    clearTimeout(hintTimer);hintTimer=null;
    button.classList.remove('dr-tap-demo');
  }
  function suggest(){
    hintTimer=null;
    if(!canHint())return;
    const box=button.getBoundingClientRect();
    const target=document.elementFromPoint(box.left+box.width*.6,box.top+box.height*.44);
    if(target&&button.contains(target))button.classList.add('dr-tap-demo');
    hintTimer=setTimeout(suggest,10000);
  }
  listen(button,'animationend',e=>{
    if(e.animationName==='dr-tap-press')button.classList.remove('dr-tap-demo');
  });
  function sync(){
    if(disposed)return;
    covered=!!splash?.isConnected||blockers.some(el=>el.matches('.show,.open')&&el.getClientRects().length>0);
    first.toggleAttribute('data-dr-paused',covered||!visible||mode!=='cup');
    if(!canHint())cancelHint();
    else if(hintTimer===null)hintTimer=setTimeout(suggest,2500);
    const auto=canAuto();
    if(auto===running)return;
    running=auto;if(auto)startAds();else stopAds();
  }
  function flag(){
    const cup=mode==='cup',back=ended?t('Итоги','Results'):t('Турнир','Tournament');
    const title=cup?t('Акции','Offers'):back;
    button.setAttribute('aria-label',cup?t('Показать акции','Show offers'):ended?t('Итоги турнира','Tournament results'):t('Вернуться к турниру','Back to tournament'));
    button.setAttribute('aria-pressed',String(!cup));
    button.hidden=!hasAds();
    label.innerHTML=(cup?offers:icon('cup',15))+'<span>'+title+'</span>';
  }
  function show(next,motion=true){
    mode=next;
    const cup=mode==='cup';
    hero.dataset.mode=next;
    for(const [el,hide] of [[first,!cup],[track,cup],[dots,cup]]){
      el.inert=hide;el.setAttribute('aria-hidden',String(hide));
    }
    first.hidden=false;
    flag();sync();
    if(!motion||reduce.matches)return;
    // Preserve the native carousel transform and do not clone a running canvas.
    label.getAnimations?.().forEach(a=>a.cancel());
    label.animate?.([{transform:'translateX(11px)',opacity:.3},{transform:'translateX(-1px)',opacity:1,offset:.78},{transform:'none'}],
      {duration:300,easing:'cubic-bezier(.21,.71,.25,1)'});
  }
  listen(first,'click',e=>e.stopPropagation());
  listen(button,'click',e=>{e.stopPropagation();hint.learn();cancelHint();show(mode==='cup'?'ads':'cup')});
  listen(button,'pointerdown',e=>{
    e.stopPropagation();
    if(button.classList.contains('dr-tap-demo')){
      // Touch browsers may hit-test the delayed click after pointerup.
      // Keep just the hit area alive until click, cancel or an abandoned press.
      clearPress();
      button.classList.add('dr-tap-hit');
      if(e.isPrimary&&e.button===0)try{button.setPointerCapture(e.pointerId)}catch{}
      button.classList.remove('dr-tap-demo');
    }
  });
  listen(button,'pointercancel',clearPress);
  listen(button,'pointerup',()=>{
    if(button.classList.contains('dr-tap-hit'))pressTimer=setTimeout(clearPress,450);
  });
  const io=window.IntersectionObserver?new IntersectionObserver(([r])=>{intersect=r.intersectionRatio>=.25;sync()},{threshold:[0,.25]}):null;
  const flagIO=window.IntersectionObserver?new IntersectionObserver(([r])=>{
    flagInView=r.intersectionRatio>=.85;sync();
  },{threshold:[0,.85]}):null;
  const overlays=new MutationObserver(sync);
  for(const el of blockers)overlays.observe(el,{attributes:true,attributeFilter:['class','style']});
  const splashGone=splash?.isConnected?new MutationObserver(()=>{if(!splash.isConnected){splashGone.disconnect();sync()}}):null;
  splashGone?.observe(splash.parentNode,{childList:true});
  listen(document,'visibilitychange',sync);listen(reduce,'change',sync);
  stopAds();show('cup',false);io?.observe(hero);flagIO?.observe(button);
  return {adsActive,canAuto,update(state,showHero=true){
    visible=showHero;hero.classList.toggle('dr-promo-hidden',!visible);
    const done=['counting','ended'].includes(state?.tournament?.status);
    if(done!==ended){ended=done;flag()}
    if(!hasAds()&&mode==='ads')show('cup',false);
    sync();
  },destroy(){
    disposed=true;hint.destroy();cancelHint();flagIO?.disconnect();stopAds();abort.abort();io?.disconnect();overlays.disconnect();splashGone?.disconnect();button.remove();
    first.removeAttribute('data-dr-paused');hero.classList.remove('dr-promos','dr-promo-hidden');delete hero.dataset.mode;
    for(const el of [track,dots,first]){el.inert=false;el.removeAttribute('aria-hidden')}
  }};
}
