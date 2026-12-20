import {mountCountdown} from './countdown.mjs';
import {prizes,icon} from './pixels.mjs';

// Same components in the storefront, the order tracker and the offline review.
// Only a signed-in server response may open ranked play or supply a gift.
export function mountCupEntry(host,{kind='catalog',onOpen,src,lang='ru',state={},now=Date.now,onEnd}={}){
  const t=(ru,en)=>lang==='en'?en:ru;
  const cash=f=>new Intl.NumberFormat(lang==='en'?'en-GB':'ru-RU',{maximumFractionDigits:2}).format(f/100)+' AED';
  const cat=kind==='catalog',cart=kind==='cart',tile=document.createElement('button');
  tile.type='button';tile.className='dr-entry dr-entry-'+kind;
  tile.innerHTML=cat?`<span class="dr-scape" aria-hidden="true"></span><span class="dr-heading"><span class="dr-kicker"></span><b></b></span>
    <span class="dr-entry-foot"><span class="dr-small-clock"></span><small></small><span class="dr-launch"></span></span>`:
    `<span class="dr-mini-art"></span><span class="dr-entry-label"><b></b><small></small></span><span class="dr-mini-action"></span>${cart?'<span class="dr-meter"><i></i></span>':''}`;
  const q=s=>tile.querySelector(s),label=q('b'),hint=q('small'),art=q('.dr-mini-art'),cta=q(cat?'.dr-launch':'.dr-mini-action');
  let disposed=false,releaseBanner,timer,lastKey,previous,action,offscreen;
  host.append(tile);
  if(cat){
    const scene=q('.dr-scape'),poster=new Image();
    poster.alt='';poster.decoding='async';poster.src=src||new URL('./banner.webp',import.meta.url).href;
    scene.append(poster);
    const begin=()=>{
      offscreen?.disconnect();
      import('./scenes.mjs').then(({runBanner})=>{
        if(!disposed&&tile.isConnected)releaseBanner=runBanner(tile,poster,true);
      }).catch(()=>{})
    };
    if(typeof IntersectionObserver==='function'){
      offscreen=new IntersectionObserver(records=>{if(records.some(r=>r.isIntersecting))begin()});
      offscreen.observe(tile);
    }else begin();
  }
  tile.onclick=()=>onOpen?.({source:kind,action});
  function update({tournament:cup,me={},cartFils,waiting=false}={}){
    const ended=cup?.status==='ended',counting=cup?.status==='counting',live=cup?.status==='live';
    const active=live&&me.eligible===true,limit=Math.round(cup?.minOrder*100);
    const gift=ended&&me.prize?.cartState==='added'?me.prize:null;
    const left=me.attempts?.remaining,spent=active&&left===0;
    const branded=cup?.prizes?.[0]?.title==='Dom Pérignon';
    const title=branded?t('В погоне за Дон Периньон','Chasing Dom Pérignon'):t('Новогодний кубок','New Year Cup');
    const ready=cartFils>=limit;
    const key=JSON.stringify([cup?.status,cup?.endsAt,active,limit,branded,me.prize,me.place,left,cart?cartFils:null,waiting]);
    if(key===lastKey)return;
    lastKey=key;tile.classList.toggle('dr-just-opened',active&&previous===false);
    if(live)previous=active;
    const status=ended?t('Итоги турнира','Final standings'):counting?t('Подводим итоги','Verifying results'):
      active?t('Турнир открыт','Tournament unlocked'):live?t('Новогодний турнир','New Year tournament'):'Delivery Run';
    const rank=me.place?(t('Место № ','Rank #')+me.place+' · '):'';
    const practice=t('Свободная игра','Free play');
    const attempts=spent?(cup.endsAt<=me.attempts.resetAt?t('Сегодня попытки закончились','No more attempts today'):t('Новые попытки в 00:00 по Дубаю','Next attempts at midnight in Dubai')):
       Number.isInteger(left)?t('Попыток сегодня · ','Attempts left today · ')+left:t('Можно играть и после доставки','Play even after delivery');
    action='game';
    tile.hidden=false;
    if(cat){
      q('.dr-kicker').innerHTML=icon(active?'check':'cup',15);q('.dr-kicker').append(status);
      label.textContent=live?title:ended||counting?(cup?.title||title):practice;
      if(branded&&(live||ended||counting))label.innerHTML=t('В погоне за<br>Дон Периньон','Chasing<br>Dom Pérignon');
      const clock=q('.dr-small-clock');
      const ticking=!!(live&&Number.isFinite(cup.endsAt));clock.hidden=!ticking;hint.hidden=ticking;
      if(ticking){
        if(!timer)timer=mountCountdown(clock,{lang,endsAt:cup.endsAt,now,compact:true,onEnd});
        else timer.update(cup.endsAt);
      }else{timer?.destroy();timer=null}
      hint.textContent=gift?t('Ваш приз в корзине','Your prize is in the cart'):ended?rank+practice:counting?t('Таблица закрыта','Rankings locked'):t('Играйте без заказа','Play without an order');
      cta.innerHTML=icon(ended?'board':'play',15);
      cta.append(ended?t('Итоги','Results'):active&&!spent?t('В турнир','Enter'):t('Играть','Play'));
      return;
    }
    const plain=()=>{
      label.textContent=status;hint.textContent=active?attempts:ended?rank+practice:practice;
      cta.innerHTML=icon('next',18);art.innerHTML=prizes[branded?1:0];
    };
    if(cart){
      const showProgress=live&&limit>0&&!active&&Number.isSafeInteger(cartFils)&&cartFils>0&&!waiting;
      tile.hidden=!(showProgress||gift||active||waiting&&live);
      tile.classList.toggle('dr-has-progress',showProgress);
      tile.classList.toggle('dr-is-prize',!!gift);
      if(tile.hidden)return;
      if(gift){
        art.innerHTML=prizes[gift.place===1&&!branded?0:gift.place]||prizes[0];
        label.textContent=gift.title;hint.textContent=t('Приз за '+gift.place+' место · 1 шт.','Tournament prize · #'+gift.place+' · Qty 1');
        cta.textContent='0 AED';return;
      }
      if(showProgress){
        art.innerHTML=prizes[branded?1:0];cta.innerHTML=icon(ready?'check':'next',18);
        label.textContent=ready?t('Сумма для участия набрана','Order amount reached'):
          t('До турнира ещё ','Unlock with ')+cash(limit-cartFils)+t('',' more');
        hint.textContent=ready?t('Дождитесь подтверждения магазина','Access opens when the store accepts your order'):
          t('Заказ от ','Goods from ')+cash(limit)+t(' · Без чаевых',' · Excludes tips');
        q('.dr-meter i').style.transform='scaleX('+Math.max(0,Math.min(1,cartFils/limit))+')';
        if(!ready)action='catalog';
        return;
      }
    }
    plain();
    if(live&&waiting&&!active){
      label.textContent=t('Ждём подтверждения','Awaiting confirmation');
      hint.textContent=t('Пока можно сыграть без зачёта','Try free play while you wait');
    }else if(active&&!spent){
      cta.textContent=t('Играть','Play');
    }else if(kind==='profile'&&live&&!active){
      label.textContent=t('Игра и турнир','Game & tournament');hint.textContent=title;
    }
    if(!cart&&gift)hint.textContent=t('Ваш приз в корзине','Your prize is in the cart');
  }
  update(state);
  return {update,destroy(){disposed=true;timer?.destroy();releaseBanner?.();offscreen?.disconnect();tile.onclick=null;tile.remove()}}
}
