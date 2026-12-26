import {mountPromos} from './promo.mjs';
import {prizes} from './pixels.mjs';
import {mountCupEntry} from './entrypoints.mjs';
import {createOnlineBridge} from './online.mjs';

// Host bindings are supplied from index-6.html. Never read a user ID or prize from storage.
export function attachStore(shop){
  const el=id=>document.getElementById(id);
  const nodes=['catalog','cart','profile','tracking'].map(kind=>[kind,el('dr-'+kind)]);
  const region=el('dr-stage'),notice=el('dr-invite'),line=el('dr-checkout');
  const views=new Map(), listeners=new AbortController();
  let bridge,game,lang,slider,dispose=false,loading=false,queued=false,placeholder=false,invitation,sign='',pending=false;
  let lastOrders=[],data={},noticeTimer,noticeGap,noticeHeld=false,previous=null,refreshTimer,confirmedPrize=false,loadingGame=false;
  function close(){
    const focus=region._origin;
    game?.destroy();game=null;region.hidden=true;
    shop.telegram?.BackButton?.offClick(goBack);
    if(!region._back)shop.telegram?.BackButton?.hide();
    document.body.classList.remove('dr-playing');
    focus?.focus?.({preventScroll:true});
    render();refresh();
  }
  function goBack(){game?.back()}
  async function open({action}={}){
    if(dispose||game||loadingGame)return;
    dismiss();
    if(action==='catalog'){shop.browse();return}
    loadingGame=true;
    try{
      const {mountGame}=await import('./game.mjs');
      if(dispose)return;
      region._origin=document.activeElement;
      region._back=!!shop.telegram?.BackButton?.isVisible;
      shop.closeDetails();region.hidden=false;document.body.classList.add('dr-playing');
      shop.telegram?.BackButton?.onClick(goBack);shop.telegram?.BackButton?.show();
      game=mountGame(region,{...bridge,invite:shop.invite,destroy:()=>{}});
      render();region.focus({preventScroll:true});
    }catch{shop.warn(lang==='ru'?'Игра временно недоступна':'Game temporarily unavailable');if(!region.hidden)close()}
    finally{loadingGame=false}
  }
  function dismiss(){
    clearTimeout(noticeTimer);clearTimeout(noticeGap);noticeHeld=false;notice.hidden=true;invitation?.destroy();invitation=null;
  }
  // Верхнее уведомление магазина («Заказ подтверждён») стоит на том же месте:
  // пока оно на экране, приглашение ждёт и выходит вслед за ним (уведомление
  // уезжает 0,32 с), а свои 8,5 с отсчитывает от показа.
  const toast=el('push-toast');
  function present(){
    if(!invitation)return;
    clearTimeout(noticeTimer);clearTimeout(noticeGap);
    if(toast?.classList.contains('show')){noticeHeld=true;notice.hidden=true;return}
    const show=()=>{noticeHeld=false;notice.hidden=false;noticeTimer=setTimeout(dismiss,8500)};
    if(noticeHeld)noticeGap=setTimeout(show,340);else show();
  }
  const toastWatch=toast?new MutationObserver(present):null;
  toastWatch?.observe(toast,{attributes:true,attributeFilter:['class']});
  function invite(){
    if(game||!previous||document.hidden||!['catalog','profile','orders','cart'].includes(shop.page())
        ||el('aod-ov')?.classList.contains('open'))return;
    dismiss();
    invitation=mountCupEntry(el('dr-invite-slot'),{kind:'tracking',lang,onOpen:open,state:{...data,me:{eligible:false}}});
    invitation.update(data);present();
  }
  function render(){
    if(dispose)return;
    if(lang!==shop.lang()){
      for(const v of views.values())v.destroy();
      views.clear();dismiss();lang=shop.lang();
      slider?.destroy();
      slider=mountPromos(el('promo-hero'),el('dr-catalog'),{lang,telegram:shop.telegram,hasAds:shop.hasAds,startAds:shop.startAds,stopAds:shop.stopAds});
      if(bridge)bridge.lang=lang;
      el('dr-dismiss').setAttribute('aria-label',lang==='ru'?'Закрыть':'Dismiss');
    }
    pending=lastOrders.some(o=>o.status==='pending'&&o.dr_pending===true);
    const state={...data,cartFils:shop.goodsFils(),waiting:pending};
    if(confirmedPrize&&data.me?.prize?.cartState==='added')
      state.me={...data.me,prize:{...data.me.prize,cartState:'reserved'}};
    const gift=state.me?.prize?.cartState==='added'?state.me.prize:null;
    document.body.classList.toggle('dr-won',!!gift);
    const empty=el('dr-won-empty');
    if(gift&&empty.dataset.lang!==lang){
      empty.dataset.lang=lang;
      empty.innerHTML=prizes[gift.place]+'<b>'+(lang==='ru'?'Приз уже в корзине':'Your prize is in the cart')+'</b>';
      empty.append(lang==='ru'?'Добавьте товары и оформите заказ. Приз доставим вместе с ним.':'Add items and place your order. We’ll include the prize with your delivery.');
    }
    shop.markGift(!!gift);
    line.hidden=!gift||!shop.canAttach();
    if(gift)line.firstElementChild.textContent=(lang==='ru'?'Приз · ':'Prize · ')+gift.title+' ×1';
    for(const [kind,node] of nodes){
      if(!views.has(kind))views.set(kind,mountCupEntry(node,{kind,lang,state,now:()=>bridge.now(),onEnd:refresh,onOpen:open}));
      else views.get(kind).update(state);
      node.hidden=!!node.firstElementChild?.hidden;
      if(kind==='catalog')slider.update(state,!game&&shop.page()==='catalog'&&!shop.filtered());
    }
    if(!['catalog','cart','profile','orders'].includes(shop.page())||!data.me?.eligible)dismiss();
    document.body.classList.toggle('dr-basket',!el('dr-cart').hidden);
  }
  function schedule(ms){
    clearTimeout(refreshTimer);if(!dispose)refreshTimer=setTimeout(refresh,ms);
  }
  async function refresh(){
    if(dispose||document.hidden)return;
    if(loading){queued=true;return}
    loading=true;
    try{
      const fresh=await bridge.store();
      if(dispose)return;
      const active=fresh.tournament?.status==='live'&&fresh.me?.eligible===true;
      const celebrate=previous===false&&active;
      previous=active;data=fresh;placeholder=false;
      if(fresh.me?.prize?.cartState!=='added'&&!lastOrders.some(o=>o.items?.some(i=>i.dr_prize)))confirmedPrize=false;
      render();if(celebrate)invite();
      const busy=fresh.tournament.status==='counting'||fresh.me?.prize?.cartState==='pending'||(confirmedPrize&&fresh.me?.prize?.cartState==='added');
      const now=bridge.now(),reset=Number(fresh.me?.attempts?.resetAt)-now+100;
      schedule(busy?3000:Math.min(pending?9500:90000,reset>0?reset:90000));
    }catch{
      if(!dispose){
        if(!placeholder&&!data.tournament){placeholder=true;render()}
        if(data.tournament?.status==='live'&&bridge.now()>=data.tournament.endsAt){
          data={...data,tournament:{...data.tournament,status:'counting'}};render();
        }
        schedule(15000);
      }
    }finally{
      loading=false;if(queued){queued=false;refresh()}
    }
  }
  bridge=createOnlineBridge({lang:shop.lang(),initData:()=>shop.telegram?.initData,storageKey:'ambar_store',
    haptic:shop.haptic,onBack:close,openCatalog:()=>{close();shop.browse();return false},
    openCart:()=>{close();shop.cart();return true}});
  function checkOrders(orders=[]){
    // An order response or a local amount is not an eligibility decision.
    const next=JSON.stringify(orders.map(o=>[o.order_id,o.status,o.total,o.confirmed_at,o.dr_pending,o.items?.some(i=>i.dr_prize)]));
    if(next===sign)return;
    const first=!sign;
    sign=next;lastOrders=orders;
    if(orders.some(o=>o.items?.some(i=>i.dr_prize)))confirmedPrize=true;
    render();if(!first||orders.length)refresh();
  }
  function accepted(reply,expected){
    if(reply.test)return;
    if(reply.dr_prize?.dr_prize){
      confirmedPrize=true;render();
    }else if(expected){
      shop.warn(lang==='ru'?'Заказ оформлен без приза. Проверьте статус в итогах турнира.':'Order placed without the prize. Check its status in the tournament.');
    }
    refresh();
  }
  function resume(){if(!document.hidden)refresh()}
  for(const event of ['visibilitychange','online','pageshow'])
    (event==='visibilitychange'?document:window).addEventListener(event,resume,{signal:listeners.signal});
  el('dr-dismiss').addEventListener('click',dismiss,{signal:listeners.signal});

  render();refresh();
  return {render,checkOrders,open,accepted,canAuto:()=>slider.canAuto(),adsActive:()=>slider.adsActive(),expectsGift:()=>!line.hidden,destroy(){
    dispose=true;clearTimeout(refreshTimer);dismiss();listeners.abort();toastWatch?.disconnect();
    slider?.destroy();if(game)close();for(const v of views.values())v.destroy();bridge.destroy();
  }}
}
