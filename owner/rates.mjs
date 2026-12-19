import {rateDecimal,quote,parseClient,findRates,rateStamp} from './rates-model.mjs';
const markup=`<div id="am-rates" lang="ru" aria-label="Курсы валют">
  <div class="rf-phone">
    <svg class="rf-defs" aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="0" height="0">
      <defs>
        <symbol id="rf-arrow" viewBox="0 0 24 24"><path d="m9 6 6 6-6 6"/></symbol>
        <symbol id="rf-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.3 2"/></symbol>
        <symbol id="rf-search" viewBox="0 0 24 24"><circle cx="10.6" cy="10.6" r="7.5"/><path d="m16.1 16.1 5 5"/></symbol>
        <symbol id="rf-pen" viewBox="0 0 24 24"><path d="m15.4 5.5 3.2 3.2M4 20l4.1-.9L20 7.2a2.3 2.3 0 0 0-3.2-3.3L4.9 15.8Z"/></symbol>
        <symbol id="rf-check" viewBox="0 0 24 24"><path d="m4.5 12 5 5L20 6.5"/></symbol>
        <symbol id="rf-x" viewBox="0 0 24 24"><path d="M6 6l12 12M6 18 18 6"/></symbol>
        <symbol id="rf-send" viewBox="0 0 24 24"><path d="M3 12h18m-7-7 7 7-7 7"/></symbol>
        <symbol id="rf-repeat" viewBox="0 0 24 24"><path d="M3.3 10a9 9 0 1 1 .8 6.6M3 4v6h6"/></symbol>
        <symbol id="rf-USD" viewBox="0 0 24 24"><path d="M12 1.9v20.2M17.2 6.6C16.4 5 14.9 4.4 12 4.4c-3.3 0-5 1.3-5 3.6 0 5.1 10.2 2.5 10.2 7.8 0 2.3-2 3.8-5.3 3.8-2.5 0-4.4-.8-5.3-2.4"/></symbol>
        <symbol id="rf-EUR" viewBox="0 0 24 24"><path d="M18.5 5.6a6 6 0 0 0-4.7-2.1c-4.5 0-7 3.4-7 8.5s2.5 8.5 7 8.5a6 6 0 0 0 4.7-2.1M4 10h11M4 14h10"/></symbol>
        <symbol id="rf-GBP" viewBox="0 0 24 24"><path d="M18 7.3c-.6-2.6-2.3-3.8-4.9-3.8C10 3.5 8 5.2 8 8v7c0 2.5-1 4-2.7 5.2H19M4.7 12.3h10"/></symbol>
        <symbol id="rf-SAR" viewBox="0 0 24 24"><path d="M9 3.5v13l-5.5 1.2M4 12.8l10.4-2.3M14 2v13.4l6-1.3M14 10.6l6-1.3M14 20l6-1.3M9 16.5 6.2 20"/></symbol>
      </defs>
    </svg>
    <div class="rf-screen rf-loading">
      <header class="rf-header">
        <button type="button" class="rf-back" aria-label="Назад"><svg class="ico"><use href="#rf-arrow"/></svg></button>
        <div><h1>Курсы валют</h1><p>Финансы</p></div>
      </header>
      <main class="rf-body" aria-busy="true" inert>
        <section class="rf-exchange" aria-label="Курсы обменника">
          <div class="rf-brand">
            <div class="rf-title"><h2>Al Ansari Exchange</h2><div class="rf-time"><svg class="ico"><use href="#rf-clock"/></svg><span></span></div></div>
            <svg class="rf-engraving" viewBox="0 0 185 82" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">
  <defs>
    <linearGradient id="rf-waves" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="currentColor" stop-opacity="0"/><stop offset=".54" stop-color="currentColor" stop-opacity=".42"/><stop offset="1" stop-color="currentColor" stop-opacity=".2"/>
    </linearGradient>
    <path id="rf-wave" d="M-4 50C37 66 55 41 86 44S145 71 193 30"/>
    <path id="rf-note" d="M3 0h80q3 0 3 3v38q0 3-3 3H3q-3 0-3-3V3q0-3 3-3Z"/>
    <path id="rf-corner" d="M8 16v-5c2.6 0 4-1.6 4-4h5"/>
  </defs>
  <g stroke="url(#rf-waves)" stroke-width=".68">
    <use href="#rf-wave" y="-12"/><use href="#rf-wave" y="-8"/><use href="#rf-wave" y="-4"/><use href="#rf-wave"/>
    <use href="#rf-wave" y="4"/><use href="#rf-wave" y="8"/><use href="#rf-wave" y="12"/><use href="#rf-wave" y="16"/>
    <use href="#rf-wave" y="20"/><use href="#rf-wave" y="24"/><use href="#rf-wave" y="28"/><use href="#rf-wave" y="32"/>
  </g>
  <g stroke-width="1.05">
    <g transform="translate(48 27) rotate(-15 43 22)" opacity=".68">
      <use href="#rf-note" fill="#29212b"/><rect x="3.2" y="3.3" width="79.6" height="37.4" rx="1.5" stroke-width=".65"/>
    </g>
    <g transform="translate(59 17) rotate(-8 43 22)">
      <use href="#rf-note" fill="#2d252e"/>
      <rect x="3.4" y="3.4" width="79.2" height="37.2" rx="1.8" stroke-width=".7"/>
      <g stroke-width=".8"><use href="#rf-corner"/><use href="#rf-corner" transform="translate(86) scale(-1 1)"/><use href="#rf-corner" transform="translate(0 44) scale(1 -1)"/><use href="#rf-corner" transform="translate(86 44) scale(-1 -1)"/></g>
      <g stroke-width=".65" opacity=".83"><circle cx="15.5" cy="22" r="3.8"/><circle cx="15.5" cy="22" r="2.3"/><circle cx="70.5" cy="22" r="3.8"/><path d="M21 20h5m-5 2h5m-5 2h5M60 20h5m-5 2h5m-5 2h5"/></g>
      <ellipse cx="43" cy="22" rx="13.3" ry="15.5" stroke-width=".7"/><ellipse cx="43" cy="22" rx="11.1" ry="13.6" stroke-width=".65" stroke-dasharray=".9 1.6"/>
      <use href="#rf-USD" x="33.7" y="12.6" width="18.6" height="18.6" stroke-width="1.7"/>
    </g>
    <g transform="translate(138 53)">
      <circle cx="3" cy="1" r="17.7" fill="#2a2129"/><circle r="17.7" fill="#302831"/><circle r="14.5" stroke-width=".65"/><circle r="16" stroke-width=".7" stroke-dasharray=".6 2.1"/>
      <use href="#rf-EUR" x="-10" y="-10" width="20" height="20" stroke-width="1.5"/>
    </g>
    <path d="M43 13v8m-4-4h8m112-3v9m-4.5-4.5h9M32 51v5m-2.5-2.5h5" stroke-width=".9"/>
  </g>
</svg>
          </div>
          <div class="rf-highlights">
            <div class="rf-label"><span>Обменник продаёт</span><span>AED</span></div>
            <div class="rf-three"></div>
          </div>
          <div class="rf-extra" role="group" aria-label="Другие курсы продажи"></div>
          <div class="rf-bar">
            <label for="rf-filter" class="rf-lens" aria-hidden="true"><svg class="ico rf-magnify"><use href="#rf-search"/></svg></label>
            <button type="button" class="rf-toggle" aria-expanded="false" aria-controls="rf-book">
              <span>Все валюты</span><svg class="ico rf-fold"><use href="#rf-arrow"/></svg>
            </button>
            <div class="rf-search" inert>
              <input id="rf-filter" type="text" aria-label="Поиск валюты" placeholder="Поиск валюты" autocomplete="off" enterkeyhint="search" spellcheck="false">
              <button type="button" class="rf-clear" hidden aria-label="Очистить поиск"><svg class="ico"><use href="#rf-x"/></svg></button>
            </div>
          </div>
          <div class="rf-book" id="rf-book" inert>
            <div class="rf-switch" role="group" aria-label="Обменник">
              <div aria-hidden="true"></div>
              <button type="button" data-side="sell" aria-pressed="true">Продаёт</button>
              <button type="button" data-side="buy" aria-pressed="false">Покупает</button>
            </div>
            <div class="rf-viewport">
              <div class="rf-data" role="list" aria-label="Валюты"></div>
              <div class="rf-track" aria-hidden="true"><i></i></div>
              <div class="rf-no-matches" hidden><svg class="ico"><use href="#rf-search"/></svg>Ничего не нашлось</div>
            </div>
          </div>
        </section>
        <section class="rf-clients" aria-label="Наш курс для клиентов">
          <div class="rf-cap">
            <h2>Наш курс для клиентов</h2><span>AED</span>
            <div class="rf-feedback" role="status" aria-live="polite" hidden></div>
            <button type="button" class="rf-pencil" aria-label="Изменить курсы для клиентов" aria-expanded="false" aria-controls="rf-choice">
              <svg class="ico"><use href="#rf-pen"/></svg><svg class="ico"><use href="#rf-x"/></svg>
            </button>
          </div>
          <div class="rf-strip"></div>
          <div class="rf-choices" id="rf-choice" role="group" aria-label="Выберите валюту" hidden></div>
          <div class="rf-editor" hidden>
            <div class="rf-amount">
              <label class="rf-for" for="rf-number"></label>
              <div class="rf-field">
                <input type="text" id="rf-number" inputmode="decimal" enterkeyhint="done" maxlength="24" spellcheck="false" autocomplete="off" autocorrect="off">
                <small>AED</small>
              </div>
            </div>
            <div class="rf-compare"><span>Обменник покупает</span><span class="rf-buy"></span></div>
            <div class="rf-actions">
              <button type="button" class="rf-cancel">Отмена</button>
              <button type="button" class="rf-done">Готово</button>
            </div>
          </div>
          <div class="rf-confirm" role="group" aria-label="Подтвердить изменение" hidden>
            <div class="rf-quote-block">
              <div class="rf-who"></div>
              <div class="rf-change"><strong></strong><svg class="ico"><use href="#rf-send"/></svg><strong></strong><small>AED</small></div>
            </div>
            <p>Водители будут называть клиентам сумму по новому курсу. В заказах, где валюта уже выбрана, курс сохранится.</p>
            <div class="rf-actions"><button type="button" class="rf-reject">Не менять</button><button type="button" class="rf-accept">Сохранить</button></div>
          </div>
        </section>
      </main>
      <div class="rf-error" hidden>
        <svg viewBox="0 0 88 80" class="ico" aria-hidden="true"><g stroke-width="1.8"><path d="M14 29V18a6 6 0 0 1 6-6h48a6 6 0 0 1 6 6v34a6 6 0 0 1-6 6H48M25 22h13m-13 7h7M46 50h16m-7-7h7"/><circle cx="26" cy="52" r="17"/><path d="M26 43v10m0 7v.5"/></g></svg>
        <h2>Не удалось загрузить курсы</h2>
        <button type="button" class="rf-retry"><svg class="ico"><use href="#rf-repeat"/></svg>Попробовать ещё раз</button>
      </div>
      <div class="rf-silent" role="status" aria-live="polite"></div>
    </div>
  </div>
</div>`;
/** One screen per document. Only the static template is parsed as HTML. */
export function mountRates(host, bridge) {
 if(!host || !bridge || typeof bridge.load!=='function'||typeof bridge.back!=='function')
  throw new TypeError('mountRates requires a host, load and back');
 if(document.getElementById('am-rates'))throw new Error('Unmount the previous rates screen first');
 const template=document.createElement('template');
 template.innerHTML=markup;
 const root=template.content.firstElementChild;
 host.replaceChildren(root);
 const scope=new AbortController(), {signal}=scope;
 const on=(el,type,fn,options={})=>el?.addEventListener(type,fn,{...options,signal});
 const $=s=>root.querySelector(s), all=s=>Array.from(root.querySelectorAll(s));
 const screenEl=$('.rf-screen'),book=$('.rf-book'), list=$('.rf-data'), search=$('.rf-search input'), rail=$('.rf-track'), thumb=rail.firstElementChild;
 const brief=$('.rf-highlights'),strip=$('.rf-strip'),choices=$('.rf-choices'),modal=$('.rf-confirm'),feedback=$('.rf-feedback');
 const editor=$('.rf-editor'),amount=$('#rf-number'),pencil=$('.rf-pencil');
 const motion=matchMedia('(prefers-reduced-motion: reduce)');
 let view='overview',open=false,side='sell',edit=null,confirmation=null,saving=false,noticeTimer,returnFocus=null;
 let phase='loading',snapshot=null,reading=null,deferred=false,revision=0;
 const boxes=new Map(),quotes=new Map();
 const state=[['USD','Доллар'],['EUR','Евро'],['GBP','Фунт'],['SAR','Риял']].map(([code,name])=>({code,name,rate:'—'}));
 const lookup=code=>snapshot?.currencies.find(c=>c.code===code);
 const writable=c=>phase==='ready'&&c.rate!=='—'&&typeof bridge.saveClientRate==='function'&&bridge.canEdit?.(c.code)===true;
 function permissions(){
  for(const {choice,c} of boxes.values())choice.disabled=!writable(c);
  pencil.hidden=view==='edit'||view==='confirm'||(view==='overview'&&phase!=='loading'&&!state.some(writable));
  pencil.disabled=phase!=='ready';
 }
function node(tag,cls,content){
  const e=document.createElement(tag);
  if(cls)e.className=cls;
  if(content!=null)e.textContent=content;
  if(tag==='button'){e.type='button'}
  return e;
}
function icon(id){
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg'),use=document.createElementNS(ns,'use');
  svg.setAttribute('class','ico');svg.setAttribute('aria-hidden','true');
  use.setAttribute('href','#rf-'+id);svg.append(use);return svg;
}
function medal(code){const el=node('span','rf-medal');el.append(icon(code));return el}
function animate(el,from,to,duration=240,delay=0){
  if(motion.matches||!el.animate)return;
  el.animate([from,to],{duration,delay,easing:'cubic-bezier(.22,.78,.21,1)',fill:'backwards'});
}
function reveal(el,i=0,direction=1){
  animate(el,{opacity:0,transform:'translateY('+direction*6+'px)'},{opacity:1,transform:'translateY(0)'},265,Math.min(i,7)*24);
}
function focusSafe(el){el?.focus({preventScroll:true})}
function announce(text){$('.rf-silent').textContent=text}
function notice(text,error=false){
  clearTimeout(noticeTimer);
  feedback.dataset.error=String(error);feedback.hidden=false;
  feedback.replaceChildren();
  if(!error)feedback.append(icon('check'));
  feedback.append(node('span','',text));
  noticeTimer=setTimeout(()=>{feedback.hidden=true},2350);
}
function normalized(input){
 if(!Array.isArray(input?.currencies)||!Array.isArray(input?.clients))throw new Error('Incomplete response');
 const priority=['USD','EUR','GBP','RUB','TRY','CNY'];
 const seen=new Set(), sortKey=code=>priority.includes(code)?priority.indexOf(code):priority.length;
 const currencies=[];
 for(const source of input.currencies){
  if(!source||!/^[A-Z]{3}$/.test(source.code)||source.code==='AED'||seen.has(source.code))continue;
  const {code,name,buy,sell}=source;
  const row={code,name:String(name||code),buy,sell:priority.includes(code)?sell:null};
  if(quote(row.sell)==='—'&&quote(row.buy)==='—')continue;
  seen.add(code);currencies.push(row);
 }
 currencies.sort((a,b)=>sortKey(a.code)-sortKey(b.code)||a.code.localeCompare(b.code,'en'));
 const clients=state.map(({code,name})=>{
  const row=input.clients.find(r=>r?.code===code);
  const parsed=parseClient(row?.rate,'0');
  return {code,name,rate:parsed.kind==='changed'?parsed.value:'—',by:row?.by||'',version:row?.version};
 });
 if(!currencies.length&&!clients.some(c=>c.rate!=='—'))throw new Error('No rates');
 return {name:input.name||'Обменник',received:input.received,stale:input.stale===true,currencies,clients};
}
function stamp(){
 if(!snapshot)return;
 const time=rateStamp(snapshot.received,snapshot.stale);
 $('.rf-time span').textContent=time;
 $('.rf-brand').classList.toggle('rf-stale',snapshot.stale);
 $('.rf-brand').classList.toggle('rf-unavailable',time==='не удалось загрузить');
}
function status(next){
 phase=next;
 const loading=next==='loading',failed=next==='failed';
 $('.rf-error').hidden=!failed;
 $('.rf-body').hidden=failed;
 $('.rf-body').inert=loading;
 $('.rf-body').setAttribute('aria-busy',String(loading));
 screenEl.classList.toggle('rf-loading',loading);
 permissions();
 if(failed)announce('Не удалось загрузить курсы');
}
function present(data){
 snapshot=data;
 $('.rf-brand h2').textContent=data.name;stamp();
 for(const [code,{btn,cost,title,label}] of quotes){
  const currency=lookup(code),price=quote(currency?.sell);
  if(title)title.textContent=currency?.name||label;
  cost.firstChild.nodeValue=price;
  btn.disabled=price==='—';
  btn.setAttribute('aria-label',(title?.textContent||label)+' · '+price+' AED'+(btn.disabled?'':', показать в списке'));
 }
 for(const row of data.clients){
  const box=boxes.get(row.code);Object.assign(box.c,row);updateValue(box);
 }
 status('ready');
 if(open){const top=list.scrollTop;showRows();list.scrollTop=top;moveThumb()}
}
function refresh(){
 if(signal.aborted)return;
 stamp();
 if(edit||confirmation||saving){deferred=true;return}
 if(reading)return reading;
 if(!snapshot)status('loading');
 const token=revision;
 deferred=false;
 reading=Promise.resolve().then(()=>bridge.load({signal})).then(input=>{
  if(signal.aborted)return;
  if(token!==revision||edit||confirmation||saving){deferred=true;return}
  present(normalized(input));
 }).catch(()=>{
  if(signal.aborted||token!==revision)return;
  if(!snapshot)status('failed');
  else notice('Не удалось обновить курсы',true);
 }).finally(()=>{reading=null;if(deferred&&!edit&&!confirmation&&!saving&&!signal.aborted)refresh()});
 return reading;
}
function flushRefresh(){
 if(deferred&&!edit&&!confirmation&&!saving)refresh();
}
async function confirmRate(){
 if(!confirmation||saving||signal.aborted)return;
 const current=confirmation,{box,amount:value}=current;
 if(!writable(box.c)){closeConfirmation();notice('Не удалось сохранить курс',true);permissions();return}
 const {code,rate:previous,version}=box.c;
 saving=true;revision++;
 const accept=$('.rf-accept'),reject=$('.rf-reject');
 accept.disabled=reject.disabled=true;accept.textContent='Сохраняем…';modal.setAttribute('aria-busy','true');
 let saved;
 try{
  const row=await bridge.saveClientRate({code,rate:value,previous,version,signal});
  if(signal.aborted||confirmation!==current)return;
  if(row?.code!==code||parseClient(row.rate,value).kind!=='same')throw new Error('Unconfirmed rate');
  saved={code,rate:rateDecimal(row.rate).value,version:row.version,by:row.by||''};
 }catch{
  if(signal.aborted||confirmation!==current)return;
 }finally{
  if(!signal.aborted){
   saving=false;accept.disabled=reject.disabled=false;
   accept.textContent='Сохранить';modal.removeAttribute('aria-busy');
  }
 }
 if(saved){
  Object.assign(snapshot.clients.find(c=>c.code===code),saved);
  Object.assign(box.c,saved);current.amount=saved.rate;closeConfirmation(true);
 }else{
  closeConfirmation();notice('Не удалось сохранить курс',true);
 }
}
function makeRates(){
 const primary=[['USD','Доллар'],['EUR','Евро'],['RUB','Рубль']];
 const secondary=[['GBP','Фунт'],['TRY','Лира'],['CNY','Юань']];
 for(const [code,name] of primary.concat(secondary)){
  const btn=node('button'),extra=secondary.some(([key])=>key===code);
  const cost=node(extra?'b':'strong','','—'),title=extra?node('span','rf-long-name',name):null;
  if(extra){
   cost.append(node('small','','AED'));
   btn.append(node('strong','',code),title,cost,node('span','rf-short-name',name));
  }else btn.append(cost,node('span','',name));
  btn.disabled=true;
  quotes.set(code,{btn,cost,title,label:name});
  btn.addEventListener('click',()=>{side='sell';returnFocus=btn;setBook(true,code)});
  $(extra?'.rf-extra':'.rf-three').append(btn);
 }
 for(const c of state){
   const rate=node('div','rf-rate'),cost=node('strong'),label=node('small','',c.name);
   rate.append(cost,label);strip.append(rate);
   const choice=node('button','rf-choice'),pair=node('span','rf-choice-label'),tile=node('span','rf-tile');
   pair.append(node('small','',c.name),node('strong'));
   choice.append(tile,medal(c.code),pair,icon('arrow'));
   choices.append(choice);
   const box={c,rate,choice,cost,pair,tile};
   boxes.set(c.code,box);updateValue(box);
   choice.addEventListener('click',()=>startEditing(box));
 }
}
function updateValue({c,cost,pair,choice}){
 for(const number of [cost,pair.lastChild]){
  number.textContent=c.rate;
  number.dataset.wide=String(c.rate.length>=5);
  number.dataset.long=String(c.rate.length>=8);
 }
 choice.setAttribute('aria-label',c.name+' · '+c.code+' · '+c.rate+' AED');
}
function showClientView(next){
 const before=view;
 if(before===next)return;
 const morph=(before==='overview'&&next==='choose'&&!open)||(before==='choose'&&next==='overview');
 const from=[];
 if(morph&&!motion.matches&&root.animate){
  for(const box of boxes.values()){
   const origin=before==='overview'?box.cost:box.pair.lastChild;
   from.push(origin.getBoundingClientRect());
  }
 }
 view=next;announce('');feedback.hidden=true;
 const pick=next==='choose',overview=next==='overview',editing=next==='edit',confirming=next==='confirm';
 screenEl.classList.toggle('rf-selecting',pick);
 screenEl.classList.toggle('rf-editing',editing);
 screenEl.classList.toggle('rf-approval',confirming);
 strip.hidden=!overview;choices.hidden=!pick;editor.hidden=!editing;modal.hidden=!confirming;
 $('.rf-exchange').inert=editing||confirming;
 if(pick||overview)all('.rf-extra button').forEach((el,i)=>reveal(el,i+1,pick?-1:1));
 pencil.hidden=editing||confirming;
 pencil.setAttribute('aria-expanded',String(pick));
 pencil.setAttribute('aria-label',pick?'Закрыть выбор валюты':'Изменить курсы для клиентов');
 const cap=$('.rf-cap h2');
 cap.textContent=pick?'Выберите валюту':overview?'Наш курс для клиентов':'Курс для клиентов';
 permissions();
 fitViewport();
 $('.rf-body').scrollTop=0;
 reveal(cap);
 if(pick||overview){
  const entries=[...boxes.values()];
  const targets=entries.map(b=>pick?b.pair.lastChild:b.cost);
  const ends=from.length?targets.map(el=>el.getBoundingClientRect()):[];
  entries.forEach((box,i)=>{
   const item=targets[i],start=from[i],end=ends[i],delay=i*22;
   if(start&&end?.width&&Math.abs(start.top-end.top)<270){
    const x=start.left+start.width/2-end.left-end.width/2,y=start.top+start.height/2-end.top-end.height/2;
    animate(item,{transform:'translate('+x+'px,'+y+'px) scale('+Math.max(.75,Math.min(1.35,start.height/end.height))+')',opacity:.86},{transform:'none',opacity:1},350,delay);
   }else reveal(item,i);
   if(pick){
    animate(box.tile,{opacity:0,transform:'scale(.94)'},{opacity:1,transform:'none'},270,delay+30);
    for(const child of [box.pair.firstChild,box.choice.children[1],box.choice.lastChild])reveal(child,i+3);
   }else reveal(box.rate.lastChild,i);
  });
 }else{
  for(const [i,el] of Array.from((editing?editor:modal).children).entries())reveal(el,i);
 }
}
function toggleChoices(){
 if(saving||confirmation||edit||phase!=='ready'||(view==='overview'&&!state.some(writable)))return;
 if(open)setBook(false,null,false);
 const opening=view==='overview';
 showClientView(opening?'choose':'overview');
 feedback.hidden=true;
 focusSafe(pencil);
 if(opening)announce('Выберите валюту');

}
function startEditing(box){
 if(view!=='choose'||saving||!writable(box.c))return;
 edit=box;feedback.hidden=true;
 const {c}=box, name=node('span');
 name.append(node('b','',c.name),node('small','',c.code));
 if(c.by)name.append(node('small','rf-author','изменил '+c.by));
 $('.rf-for').replaceChildren(medal(c.code),name);
 const buy=quote(lookup(c.code)?.buy);
 $('.rf-buy').textContent=buy;
 if(buy!=='—')$('.rf-buy').append(node('small','','AED'));
 amount.setAttribute('aria-label',c.name+' · курс для клиентов, AED');
 amount.inputMode='decimal';
 amount.value=c.rate;updateDraft();
 showClientView('edit');
 // Mobile WebKit requires an uninterrupted user activation to open the native keyboard.
 focusSafe(amount);amount.select();
 scheduleFit();
}
function updateDraft(){
 if(!edit)return;
 amount.dataset.narrow=String(amount.value.length>=6);
 amount.dataset.tiny=String(amount.value.length>=9);
 const kind=parseClient(amount.value,edit.c.rate).kind;
 $('.rf-done').disabled=kind==='same'||kind==='invalid';
}
function cancelEdit(){
 if(!edit)return;
 const box=edit;edit=null;amount.blur();
 showClientView('choose');focusSafe(box.choice);flushRefresh();
}
function finish(){
 if(!edit||confirmation||saving)return;
 const box=edit,change=parseClient(amount.value,box.c.rate);
 if(change.kind!=='changed'){
   cancelEdit();
   if(change.kind==='over')notice('Курс — от 0 до 50 дирхамов',true);
   return;
 }
 edit=null;confirmation={box,amount:change.value};amount.blur();
 const c=box.c;
 $('.rf-who').replaceChildren(medal(c.code),node('span','',c.name+' · '+c.code));
 $('.rf-change strong:first-child').textContent=c.rate;
 $('.rf-change strong:last-of-type').textContent=change.value;
 $('.rf-change').classList.toggle('rf-long',c.rate.length+change.value.length>12);
 showClientView('confirm');modal.scrollTop=0;focusSafe($('.rf-reject'));
}
function closeConfirmation(accepted=false){
 if(!confirmation||saving)return;
 const {box,amount:value}=confirmation;
 if(accepted){box.c.rate=value;updateValue(box)}
 confirmation=null;
 showClientView(accepted?'overview':'choose');
 if(accepted){

   notice('Сохранено · '+box.c.name+' '+box.c.rate+' AED');
   animate(box.cost,{color:'#e5c587',transform:'scale(1.09)'},{color:'#f0ece8',transform:'scale(1)'},660,100);
 }
 focusSafe(accepted?pencil:box.choice);flushRefresh();
}
let frame=0,anchorFrame=0,lastDock,nominalHeight=0,normalWidth=0,wasInput=false;
function scheduleFit(){
 if(frame||signal.aborted)return;
 frame=requestAnimationFrame(()=>{frame=0;fitViewport()});
}
function setDock(hidden){
 if(lastDock===hidden)return;
 lastDock=hidden;bridge.setDockHidden?.(hidden);
}
function fitViewport(){
 if(signal.aborted)return;
 const bounds=host.getBoundingClientRect();
 const measured=bridge.measure?.()||{};
 const vv=window.visualViewport;
 const top=vv?.offsetTop||0,bottom=top+(vv?.height||window.innerHeight);
 const searching=open&&document.activeElement===search;
 const input=!!edit||searching;
 const normal=Number(measured.height)||bounds.height||window.innerHeight;
 const width=bounds.width;
 // Keep the normal layout scale during keyboard resize. A host can supply its stable height.
 if(!nominalHeight||Math.abs(width-normalWidth)>2||measured.height||(!input&&!wasInput)||normal>=nominalHeight){
  nominalHeight=Math.floor(normal);normalWidth=width;
 }
 const pan=Math.max(0,top-bounds.top);
 const nativeRoom=Math.min(bounds.height||normal,bottom-Math.max(top,bounds.top));
 const raw=Math.max(1,Math.floor(Math.min(nominalHeight,nativeRoom,Number(measured.visibleHeight)||Infinity)));
 const covered=raw<nominalHeight-2;
 const closing=!input&&wasInput&&covered;
 wasInput=input||closing;
 const available=Math.max(1,raw-((covered&&(input||closing))?14:0));
 const dock=Math.max(0,Number(measured.dockHeight)||0);
 const hideDock=!!edit||(searching&&covered)||closing;
 const shortSearch=open&&available<490;
 setDock(hideDock||shortSearch);
 const inset=hideDock||shortSearch?0:dock;
 const layoutH=input||closing ? nominalHeight : available;
 const unit=layoutH/100;
 root.style.setProperty('--unit',unit+'px');
 root.style.setProperty('--available',available+'px');
 root.style.setProperty('--bar-space',inset+'px');
 root.style.setProperty('--pan',Math.round(pan)+'px');
 root.toggleAttribute('data-small',layoutH<620);
 root.toggleAttribute('data-short',layoutH<680||layoutH-dock<578);
 root.toggleAttribute('data-low',layoutH<790||layoutH-dock<705);
 const flags={
  'rf-search-short':shortSearch,'rf-mid-size':!!edit&&available<542,
  'rf-middle':!!edit&&available>=444&&available<685,
  'rf-mini-head':!!edit&&available>=364&&available<444,
  'rf-no-head':!!edit&&available<364,
  'rf-no-top':!!edit&&available<305||shortSearch&&available<288,
  'rf-tight':!!edit&&available<235,'rf-micro':!!edit&&available<206,'rf-minimal':!!edit&&available<160,
  'rf-recovering':closing&&!open&&available<520,
  'rf-low-window':!edit&&!open&&available-inset<508,
  'rf-search-fit':searching&&covered
 };
 for(const [key,on] of Object.entries(flags))screenEl.classList.toggle(key,on);
 if(anchorFrame)cancelAnimationFrame(anchorFrame);
 anchorFrame=requestAnimationFrame(()=>{
  anchorFrame=0;if(signal.aborted)return;
  const body=$('.rf-body');
  if(!edit&&!searching){if(!closing&&body.scrollHeight<=body.clientHeight+1)body.scrollTop=0;return}
  const anchor=edit?editor:$('.rf-bar'),r=anchor.getBoundingClientRect(),box=body.getBoundingClientRect();
  const limit=Math.min(box.bottom,bottom);
  if(r.bottom>limit-5)body.scrollTop+=Math.ceil(r.bottom-limit+5);
  if(r.top<box.top+2&&r.height<=box.height-7)body.scrollTop-=Math.ceil(box.top+2-r.top);
  if(edit&&amount.getBoundingClientRect().top<box.top)body.scrollTop=0;
 });
}
function moveThumb(){
 const h=list.clientHeight,total=list.scrollHeight,trackH=rail.clientHeight;
 const overflow=total-h;
 rail.style.opacity=overflow>1?'1':'0';
 if(h<=0||trackH<=0||overflow<=1)return;
 const size=Math.max(24,trackH*h/total);
 thumb.style.height=size+'px';
 thumb.style.transform='translateY('+Math.max(0,Math.min(1,list.scrollTop/overflow))*(trackH-size)+'px)';
}
function showRows({picked=null,switchIfMissing=false,stagger=false}={}){
 const result=findRates(snapshot.currencies,search.value);
 const has=(r,field)=>quote(r[field])!=='—';
 if(switchIfMissing&&search.value.trim()&&result.length&&!result.some(r=>has(r,side))){
  const other=side==='sell'?'buy':'sell';
  if(result.some(r=>has(r,other)))side=other;
 }
 const rows=result.filter(r=>has(r,side));
 const short=search.value.trim().length>0&&rows.length<5;
 const related=short?snapshot.currencies.filter(r=>has(r,side)&&!rows.includes(r)):[];
 list.classList.toggle('rf-full',rows.length>=5);
 list.classList.toggle('rf-grouped',!!related.length);

 $('.rf-switch').dataset.side=side;
 for(const b of all('.rf-switch button'))b.setAttribute('aria-pressed',String(b.dataset.side===side));
 $('.rf-clear').hidden=!search.value;
 const empty=$('.rf-no-matches');
 empty.hidden=!!rows.length;
 empty.lastChild.textContent=search.value.trim()?'Ничего не нашлось':'Нет данных';
 const group=document.createDocumentFragment();
 if(!rows.length)group.append(empty);
 else $('.rf-viewport').append(empty);
 let target=null;
 function line(r){
   const item=node('div','rf-item');
   item.setAttribute('role','listitem');
   const value=node('b','',quote(r[side]));
   value.append(node('small','','AED'));
   item.append(node('strong','',r.code),node('span','',r.name),value);
   if(r.code===picked){item.classList.add('rf-picked');target=item}
   return item;
 }
 for(const row of rows)group.append(line(row));
 if(related.length){
  const rest=node('div','rf-more');
  rest.setAttribute('role','group');rest.setAttribute('aria-label','Другие валюты');
  rest.append(node('h3','','Другие валюты'));
  for(const row of related)rest.append(line(row));
  group.append(rest);
 }
 list.replaceChildren(group);list.scrollTop=0;
 if(stagger)Array.from(list.children).forEach((el,i)=>{if(i<10)reveal(el,i)});
 if(target)list.scrollTop=Math.max(0,target.offsetTop-target.offsetHeight);
 announce(rows.length?(side==='sell'?'Обменник продаёт':'Обменник покупает')+' · '+rows.map(c=>c.code).join(', '):'Ничего не нашлось');
 moveThumb();
}
function setBook(value,picked=null,persist=true){
 if(edit||confirmation||saving||phase!=='ready')return;
 if(value&&view==='choose')showClientView('overview');
 feedback.hidden=true;
 open=value;
 search.value='';if(!open&&document.activeElement===search)search.blur();
 brief.inert=open;$('.rf-extra').inert=open;book.inert=!open;$('.rf-search').inert=!open;
 const handle=$('.rf-toggle');
 handle.setAttribute('aria-expanded',String(open));
 handle.setAttribute('aria-label',open?'Свернуть список валют':'Все валюты');
 screenEl.classList.toggle('rf-open',open);
 if(open){
  showRows({picked,stagger:true});

  if(picked)focusSafe(handle);
 }else{
  if(persist)focusSafe(returnFocus||handle);returnFocus=null;
  announce('');
 }
 fitViewport();
}
function back(){
 if(signal.aborted||saving)return;
 if(confirmation){closeConfirmation();return}
 if(edit){cancelEdit();return}
 if(view==='choose'){toggleChoices();return}
 if(open){setBook(false);return}
 bridge.back();
}
makeRates();
for(const svg of all('svg'))svg.setAttribute('aria-hidden','true');
$('.rf-toggle').addEventListener('click',()=>setBook(!open));
pencil.addEventListener('click',toggleChoices);
$('.rf-back').addEventListener('click',back);
$('.rf-accept').addEventListener('click',confirmRate);
$('.rf-reject').addEventListener('click',()=>closeConfirmation());
$('.rf-cancel').addEventListener('click',cancelEdit);
$('.rf-done').addEventListener('click',finish);
$('.rf-retry').addEventListener('click',refresh);
root.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.isComposing)return;
 e.preventDefault();
 if(open&&search.value){search.value='';showRows();focusSafe(search)}
 else back();
});
root.addEventListener('pointerdown',e=>{
 if(edit&&e.target.closest('.rf-editor button,.rf-back,.rf-for,.rf-field small'))e.preventDefault();
},true);
amount.addEventListener('input',updateDraft);
amount.addEventListener('keydown',e=>{
 if(!e.isComposing&&e.key==='Enter'){e.preventDefault();finish()}
});
amount.addEventListener('blur',event=>{
 if(signal.aborted||!edit||event.relatedTarget?.closest?.('.rf-editor,.rf-back'))return;
 finish();
});
editor.addEventListener('focusout',e=>{
 if(e.target!==amount&&edit&&e.relatedTarget&&!e.relatedTarget.closest('.rf-editor,.rf-back'))finish();
});
for(const btn of all('.rf-switch button'))btn.addEventListener('click',()=>{
 if(side===btn.dataset.side)return;
 side=btn.dataset.side;showRows({stagger:true});
});
search.addEventListener('input',()=>showRows({switchIfMissing:true}));
search.addEventListener('keydown',e=>{if(e.key==='Enter')search.blur()});
search.addEventListener('focus',scheduleFit);
search.addEventListener('blur',scheduleFit);
$('.rf-clear').addEventListener('pointerdown',e=>e.preventDefault());
$('.rf-clear').addEventListener('click',()=>{search.value='';showRows();focusSafe(search)});
list.addEventListener('scroll',moveThumb,{passive:true});
const observer=window.ResizeObserver?new ResizeObserver(entries=>{
 if(entries.some(e=>e.target===host))scheduleFit();
 moveThumb();
}):null;
observer?.observe(host);observer?.observe(list);
on(window.visualViewport,'resize',scheduleFit);
on(window.visualViewport,'scroll',scheduleFit);
on(window,'resize',scheduleFit);
on(window,'pageshow',refresh);
on(document,'visibilitychange',()=>{if(!document.hidden)refresh()});
on($('.rf-exchange'),'transitionend',e=>{if(e.propertyName==='height'&&edit)scheduleFit()});
const unsubscribe=bridge.onViewportChange?.(scheduleFit);
status('loading');fitViewport();
const ready=refresh();
return {ready,refresh,back,resize:scheduleFit,destroy(){
 if(signal.aborted)return;
 scope.abort();revision++;
 observer?.disconnect();unsubscribe?.();
 cancelAnimationFrame(frame);cancelAnimationFrame(anchorFrame);
 clearTimeout(noticeTimer);
 edit=null;confirmation=null;deferred=false;
 root.getAnimations?.({subtree:true}).forEach(a=>a.cancel());
 setDock(false);root.remove();
}};
}
