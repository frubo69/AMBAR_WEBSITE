import {bookNames,operationLedger,notebookRows,iso,ordinal,asDate,monthStart,moveMonth,fmtDate,dateText,monthText,dayCaption,isCoin,isIn,accountName,scopeNames,category,amt,splitBy,createReportSource} from './ledger.mjs';
function icon(name, size = 18) {
  const paths = {
    'chevron-left': 'M15 5.5 8.5 12l6.5 6.5',
    'chevron-right': 'M9 5.5 15.5 12 9 18.5',
    'chevron-up': 'm5.5 15 6.5-6.5 6.5 6.5',
    'chevron-down': 'm5.5 9 6.5 6.5L18.5 9',
    'arrow-right': 'M4 12h16m-7-7 7 7-7 7',
    'arrow-up-right': 'M5.5 18.5 18.5 5.5M7 5.5h11.5V17',
    'arrow-down-left': 'M18.5 5.5 5.5 18.5M17 18.5H5.5V7',
    'arrow-left-right': 'M3 7h17.5L16 2.5M21 17H3.5L8 21.5',
    'x': 'M5.5 5.5 18.5 18.5m0-13-13 13',
    'check': 'm4 12 5.3 5.3L20 6.6',
    'chart-no-axes-column': 'M5 20v-7m7 7V4m7 16V9',
    'table-2': 'M5 3.5h14A2 2 0 0 1 21 5.5v13a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-13a2 2 0 0 1 2-2ZM3 9h18M3 14.7h18M10.5 9v11.5',
    'calendar-days': 'M7.5 2v4m9-4v4M5 4h14a2 2 0 0 1 2 2v13.5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM3 9h18M7.5 13h.12m4.32 0h.12m4.32 0h.12m-9 4h.12m4.32 0h.12m4.32 0h.12',
    'calendar-range': 'M7.5 2v4m9-4v4M5 4h14a2 2 0 0 1 2 2v13.5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2ZM3 9h18M7 13h6m4 0h.1M7 17h.1m3.9 0h6',
    'cloud-off': 'M3 3l18 18M7.9 8A6.4 6.4 0 0 0 7 20h9.5M10.6 4.3A6.5 6.5 0 0 1 18.2 10a5 5 0 0 1 3 7.1',
    'refresh-cw': 'M20.7 9a9 9 0 0 0-15.4-3L3 9m0-5v5h5m-4.7 6a9 9 0 0 0 15.4 3l2.3-3m0 5v-5h-5',
    'banknote': 'M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0ZM5.5 12h.1m12.8 0h.1',
    'wallet': 'M19 7V3.5H5.5a2.5 2.5 0 0 0 0 5H21v12H5.5A2.5 2.5 0 0 1 3 18V6m18 6h-4a2.5 2.5 0 0 0 0 5h4',
    'coins': 'M15 8.5A6.5 6.5 0 1 1 2 8.5a6.5 6.5 0 1 1 13 0Zm-7-2.8h1v5.6M9.5 18a6.5 6.5 0 1 0 8.5-8.5M14.2 15.4l1.1-1.1 2 2',
    'layers': 'M12 2 2 7.5 12 13l10-5.5L12 2Zm-10 10 10 5.5L22 12M2 16.5 12 22l10-5.5',
    'circle-equal': 'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0ZM8 10h8m-8 4h8',
  };
  if (!Object.prototype.hasOwnProperty.call(paths, name)) return '';
  const px = Number.isFinite(size) && size > 0 ? size : 18;
  return `<span class="ic" style="--sz:${px}px" aria-hidden="true"><svg width="${px}" height="${px}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" focusable="false" aria-hidden="true"><path d="${paths[name]}"/></svg></span>`;
}

const btn=(key,cls,html,attrs='')=>`<button type="button" class="${cls}" data-act="${key}" ${attrs}>${html}</button>`;
const aria=n=>'aria-label="'+n+'"';
// АМБАР: суммы приходят в филсах (сотых AED, целыми) — точность учёта без округления каждой
// записи. На экран — дирхамы с пробелами; сотые — только когда они есть (1 234,50).
const UNIT=100;
const textNum=n=>{const a=Math.abs(n),w=Math.floor(a/UNIT),f=a%UNIT;return w.toString().replace(/\B(?=(\d{3})+(?!\d))/g,' ')+(f?','+String(f).padStart(2,'0'):'')};
const sign=n=>n>0?'+':n<0?'−':'';
const color=n=>n>0?'plus':n<0?'minus':'zero';
const cash=(n,signed=false,cls='',unit=true)=>`<span class="af-num ${cls}">${n==null?'—':(signed?sign(n):n<0?'−':'')+textNum(n)}${unit?'<small>AED</small>':''}</span>`;
const perc=(n,total)=>total?Math.abs(n/total*100).toLocaleString('ru-RU',{maximumFractionDigits:1})+' %':'';
const countWord=(n,a,b,c)=>n+' '+(n%100>=11&&n%100<=14?c:n%10===1?a:n%10>=2&&n%10<=4?b:c);
const label=(a,b='')=>`<span class="af-row-label"><span>${a}</span>${b?'<small>'+b+'</small>':''}</span>`;
const right=icon('chevron-right',15);

// Компонент встраивается в уже отведённое место. Общий таббар остаётся за пределами root.
function initRoot(root){
  if(!root||root.id!=='af-dds')throw new Error('Нужен отдельный узел #af-dds');
}
function selectedScope(value){
  if(value==null)return 1;
  if(![0,1,2].includes(value))throw new Error('Недопустимый фильтр ДДС');
  return value;
}
function currentMonth(key){return ordinal(key.slice(0,7)+'-01')}
function bounds(host){
  const first=ordinal(host.first),today=ordinal(host.today);
  if(first>today)throw new Error('Неверные границы рабочего периода');
  return {first,today};
}
export function mountDdsEntry(root,host){
  initRoot(root);
  let request,disposed=false,lastMonth=host.month??host.today,lastScope=selectedScope(host.scope);
  root.classList.add('af-entry-host');
  const title=`<span class="af-entry-title">${icon('chart-no-axes-column',20)}Отчёт ДДС${icon('arrow-up-right',20)}</span>`;
  function paint(m,model,status){
    const stat=(name,n,dir)=>`<span><span class="af-entry-lab">${icon(dir,15)}${name}</span>${cash(n,true,n==null?'zero':'')}</span>`;
    const net=`<span class="af-entry-net">${cash(model?.delta,true,'gold')}<span>${status||('за '+fmtDate(m,{month:'long'}))}</span></span>`;
    root.innerHTML=btn('enter','af-entry',title+net+`<span class="af-entry-grid">${stat('Приход',model?.income,'arrow-down-left')}${stat('Расход',model?.expense,'arrow-up-right')}</span>`,'data-safe-dds-entry');
    root.setAttribute('aria-busy',String(!model&&!status));
    root.querySelector('button').addEventListener('click',()=>host.openDay({from:host.today,to:host.today,scope:lastScope,month:iso(m).slice(0,7)}));
  }
  async function refresh(month=lastMonth,scope=lastScope){
    if(disposed)return;
    lastMonth=month;lastScope=selectedScope(scope);
    request?.abort();request=new AbortController();
    const {signal}=request,{first,today}=bounds(host),m=currentMonth(month);
    const from=Math.max(m,first),to=Math.min(today,moveMonth(m,1)-1);
    if(from>to){paint(m,null,m>today?'Будущий месяц':'До учёта');return}
    paint(m,null,'');
    try{
      const raw=await host.load({from:iso(from),to:iso(to),signal});
      if(signal.aborted)return;
      if(raw?.status==='missing'){paint(m,null,'Нет данных');return}
      const result=createReportSource(raw,from,to)(m,to,lastScope);
      paint(m,result,result.mismatches.length?'Проверьте остатки':'');
    }catch(err){
      if(!signal.aborted){paint(m,null,'Не удалось загрузить');host.onError?.(err)}
    }
  }
  return {ready:refresh(),refresh,destroy(){disposed=true;request?.abort();root.replaceChildren();root.classList.remove('af-entry-host');root.removeAttribute('aria-busy')}};
}

export function mountDds(root,host){
  initRoot(root);
  const lifecycle=new AbortController(),signal=lifecycle.signal;
  let {first:FIRST,today:END}=bounds(host);
  let request,report,r,stack=[],returnBtn,animKey=0,phase='loading',swipe;
  const start=host.initial||{};
  const state={view:start.view==='month'?'month':'day',
    a:ordinal(start.from||host.today),b:ordinal(start.to||start.from||host.today),
    m:currentMonth(start.month||host.month||host.today),scope:selectedScope(start.scope??host.scope),
    folded:false,showZeros:false};
  if(state.a>state.b)throw new Error('Проверьте границы диапазона');
  root.innerHTML=`<section class="af-device" aria-label="Отчёт ДДС">
    <div class="af-under">
      <header class="af-head">
        <button type="button" data-act="back" class="af-back" aria-label="В Сейф">${icon('chevron-left',21)}</button>
        <div class="dr-title"><h1>Отчёт ДДС</h1><span>Движение денежных средств</span></div>
        <button type="button" data-act="ledger" class="dr-ledger" aria-label="Таблица" aria-haspopup="dialog">${icon('table-2',17)}<span>Таблица</span></button>
      </header>
      <main class="af-main" aria-live="polite"></main>
    </div>
    <div class="af-shade" hidden>
      <section class="af-sheet" role="dialog" aria-modal="true" aria-labelledby="af-sheet-name">
        <header class="af-sheet-top"></header>
        <div class="af-scroll"></div>
      </section>
    </div>
  </section>`;
  const q=(s,el=root)=>el.querySelector(s);
  const device=q('.af-device'),main=q('main'),under=q('.af-under'),shade=q('.af-shade'),sheet=q('.af-sheet'),scroll=q('.af-scroll');
  const reduce=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
  const month=()=>state.view==='month',single=()=>!month()&&state.a===state.b;
  const titlePeriod=()=>month()?monthText(state.m):dayCaption(state.a,state.b);
  const spanText=()=>month()?'месяц':single()?'день':'период';
  const snapshot=()=>({view:state.view,from:iso(state.a),to:iso(state.b),month:iso(state.m).slice(0,7),scope:state.scope});
  const busy=()=>phase==='loading';
  const show=n=>busy()?null:n;
  const hasProblem=()=>!!r?.mismatches.length;
  const canShowBook=()=>phase==='ready'&&!!r;
  const range=()=>month()?[state.m,Math.min(moveMonth(state.m,1)-1,END)]:[state.a,state.b];
  function loadingCard(){
    const head=btn('picker','dr-scope',['Все деньги','Сейф','Крипта'][state.scope]+icon('chevron-down',17),'disabled');
    const ends=month()?'месяца':single()?'дня':'периода';
    const side=t=>'<span>'+t+cash(null,false,'',false)+'</span>';
    return `<section class="dr-card dr-balance"><div class="dr-caption"><h2>${head}</h2><span class="dr-aed">AED</span></div>
    <div class="dr-ends">${side('На начало '+ends)}${icon('arrow-right',21)}${side('На конец '+ends)}</div>
    <div class="dr-change">Изменение за ${spanText()}${cash(null)}</div></section>
    <section class="dr-card dr-income">${frameTitle('Приход',null)}<div class="dr-cols" style="--cells:3">${['РП+','Доп РП+','ЧП+'].map(n=>'<div class="dr-cell dr-muted"><span>'+n+'</span>—</div>').join('')}</div></section>
    <section class="dr-card dr-spend">${frameTitle('Расход',null)}<div class="dr-lines">${['РП−','ЧП−'].map(n=>'<div class="dr-line dr-muted"><span>'+n+'</span>—</div>').join('')}</div></section>`;
  }
  function render(reason='init',dir=1){
    if(signal.aborted)return;
    const focus=main.contains(document.activeElement)?document.activeElement.dataset.act:null;
    q('.dr-ledger').disabled=!canShowBook();
    q('.af-back').setAttribute('aria-label',month()?'К выбранному дню':'В Сейф');
    main.classList.add('dr-on');
    main.classList.toggle('dr-mismatch',hasProblem());
    main.classList.toggle('af-state-load',busy());
    main.setAttribute('aria-busy',String(busy()));
    const err=({error:'Не удалось загрузить',missing:single()?'За этот день ничего нет':'За этот период нет данных',
      future:month()?'Этот месяц ещё не наступил':'Этот день ещё не наступил',early:'До учёта'})[phase];
    const content=err?`<div class="af-empty" role="status">${icon(phase==='error'?'cloud-off':'calendar-days',28)}${err}${phase==='error'?btn('retry','',icon('refresh-cw',16)+'Повторить'):btn('today','','К текущему периоду')}</div>`:
      busy()?loadingCard():balancesCard()+inflowCard()+spendCard();
    const caption=month()?(state.a===state.b?'Отчёт ДДС за день':'К выбранному периоду'):'Отчёт ДДС за месяц';
    main.innerHTML=periodBar()+content+btn('route','af-route',icon(month()?'calendar-days':'calendar-range',19)+'<span>'+caption+'</span>'+icon('chevron-right',17));
    if(reason==='route'||reason==='date')slide(main,dir);
    if(reason==='filter')for(const part of main.querySelectorAll('.dr-card'))motion(part,[{opacity:.38},{opacity:1}],190);
    if(reason==='zeros'||reason==='fold')motion(q(reason==='zeros'?'.dr-income':'.dr-lines'),[{opacity:.4,transform:'translateY(-3px)'},{opacity:1,transform:'none'}],180);
    if(focus&&reason!=='route')Array.from(main.querySelectorAll('button')).find(b=>b.dataset.act===focus&&!b.disabled)?.focus({preventScroll:true});
  }
  async function refresh(reason='init',dir=1){
    if(signal.aborted)return;
    if(!shade.hidden)dismiss(true);
    request?.abort();
    request=new AbortController();
    const local=request.signal;
    ({first:FIRST,today:END}=bounds(host));
    const [a,b]=range(),from=Math.max(a,FIRST),to=Math.min(b,END);
    report=null;r=null;
    phase=a>END?'future':b<FIRST?'early':'loading';
    render(reason,dir);
    if(!busy())return;
    try{
      const raw=await host.load({from:iso(from),to:iso(to),signal:local});
      if(local.aborted)return;
      if(raw?.status==='missing')phase='missing';
      else{
        report=createReportSource(raw,from,to);
        r=report(a,b,state.scope);
        phase='ready';
      }
    }catch(error){
      if(local.aborted)return;
      phase='error';host.onError?.(error);
    }
    render();
  }
  function changed(reason,dir){
    state.folded=false;state.showZeros=false;
    if(reason==='filter'&&report){r=report(...range(),state.scope);render(reason,dir)}
    else void refresh(reason,dir);
    host.onState?.(snapshot());
  }

function pulse(){
  try{if(host.haptic){host.haptic();return}const web=globalThis.Telegram?.WebApp;if(web?.HapticFeedback&&(!web.isVersionAtLeast||web.isVersionAtLeast('6.1')))web.HapticFeedback.selectionChanged()}catch{}
}
function motion(el,frames,duration=230){
  if(el&&!reduce()&&el.animate)return el.animate(frames,{duration,easing:'cubic-bezier(.22,.72,.25,1)'});
}
function slide(el,dir=1){motion(el,[{opacity:.25,transform:'translateX('+(dir*20)+'px)'},{opacity:1,transform:'translateX(0)'}])}
function periodBar(){
  const isM=month();
  const dates=state.a===state.b;
  const rel=['Сегодня','Вчера','Позавчера'][END-state.b];
  const abbreviated=d=>fmtDate(d,{day:'numeric',month:'short'}).replaceAll('.','');
  const range=monthStart(state.a)===monthStart(state.b)?dayCaption(state.a,state.b):abbreviated(state.a)+' – '+abbreviated(state.b);
  const cap=isM?monthText(state.m):dates?(rel||dateText(state.b)):range;
  const sub=isM?'':dates?(rel?dateText(state.b)+' · ':'')+fmtDate(state.b,{weekday:device.clientWidth<350?'short':'long'}):countWord(state.b-state.a+1,'день','дня','дней');
  const middle=isM?`<span class="af-date">${cap}</span>`:`<div class="af-datewrap">${btn('today','af-date',cap+'<small>'+sub+'</small>',aria(cap+' · '+sub+'. Вернуться к сегодняшнему дню'))}${btn('calendar','af-cal',icon('calendar-days',18),aria('Выбрать дату или период'))}</div>`;
  return `<div class="af-period">${btn('prev','',icon('chevron-left',19),aria(isM?'Предыдущий месяц':'Предыдущий период'))}${middle}${btn('next','',icon('chevron-right',19),aria(isM?'Следующий месяц':'Следующий период')+((isM?state.m>=monthStart(END):state.b>=END)?' disabled':''))}</div>`;
}
function movePeriod(dir){
  if(state.view!=='day'){
    const next=moveMonth(state.m,dir);if(next>END)return false;state.m=next;
  }else{
    const len=state.b-state.a+1,delta=dir>0?Math.min(len,END-state.b):-len;
    if(!delta)return false;state.a+=delta;state.b+=delta;
  }
  return true;
}

const pockets=[
  {key:'cash',title:'Наличные',icon:'banknote',scope:1},
  {key:'rpCoin',title:'РП криптой',icon:'wallet',scope:2},
  {key:'profitCoin',title:'ЧП криптой',icon:'coins',scope:2}
];
const availablePockets=()=>pockets.filter(p=>!state.scope||p.scope===state.scope);
function readPocket(report,key){
  const {title,icon}=pockets.find(p=>p.key===key);
  const entries=report.all.filter(e=>key==='cash'?!isCoin(e):e.account===key);
  const initial=report.before[key],end=report.after[key];
  return {key,title,icon,entries,initial,end,net:end-initial};
}
function flowText(value){
  if(value==null)return '—';
  return value===0?'Без изменений':sign(value)+textNum(value)+' за '+spanText();
}
function overviewLine(p,loading){
  const a=readPocket(r,p.key);
  const delta=flowText(show(a.net));
  const face=`<span class="ab-sign">${icon(a.icon,21)}</span>`;
  const copy=`<span class="ab-info"><span>${p.title}</span><small>${delta}</small></span>`;
  return btn('pocket:'+p.key,'ab-account',face+copy+cash(show(a.end),false,'',false)+right,
    loading?'disabled':aria(p.title+', остаток '+textNum(a.end)+' AED. '+delta+'. Открыть движения'));
}
function linkTransfer(){
  return r.pairs.length?btn('transfers','ab-transfers',icon('arrow-left-right',17)+'Между счетами'+
    '<span>'+(busy()?'—':countWord(r.pairs.length,'перевод','перевода','переводов'))+'</span>'+right,busy()?'disabled':''):'';
}
function endpoints(start,end,from){
  const initial=from||(r.a<FIRST?'На '+dateText(FIRST):'Было');
  return `<div class="ab-pair"><span><small>${initial}</small>${cash(start)}</span>${icon('arrow-right',19)}<span><small>Осталось</small>${cash(end,false,'gold')}</span></div>`;
}
function changeDetail(a){
  const data=a.entries;
  const title=data.length?('Изменение за '+spanText()):'';
  const list=listSort(data).map(e=>{
    const x=e.transfer?r.all.find(t=>t!==e&&t.transfer===e.transfer):null;
    const note=x?(e.amount>0?'Со счёта «'+accountName(x)+'»':'На счёт «'+accountName(x)+'»'):e.note;
    const desc=[single()?'':dateText(e.day),e.group,note,e.deposit?'Из депозита '+textNum(e.deposit)+' AED':''].filter(Boolean).join(' · ');
    return `<div class="ab-event"><div>${category(e)}<small>${desc}</small></div>${cash(e.amount,true,isIn(e)&&e.amount<0?'negative':'')}</div>`;
  }).join('');
  const none=`<div class="ab-no-moves">${icon('circle-equal',26)}<span>За ${spanText()} операций не было</span></div>`;
  return `<div class="ab-period">${titlePeriod()}</div>${endpoints(a.initial,a.end)}${data.length?section(title,cash(a.net,true))+'<div class="ab-records">'+list+'</div>':none}`;
}
function groupRows(grp){
  return splitBy(r.counted.filter(e=>e.group===grp),e=>(grp==='ЧП−'&&e.person?e.person:category(e))+(state.scope===0&&grp!=='РП−'?' · '+(isCoin(e)?'крипта':'наличные'):''));
}
function groupPanel(grp,offset=0){
  const grouped=groupRows(grp).slice(offset);
  const body=grouped.map((g,i)=>{
    const first=g.rows[0];
    const side=first.note&&g.rows.length===1?first.note:g.rows.length>1?
      (g.name.startsWith('Зарплата')?countWord(g.rows.length,'выплата','выплаты','выплат'):countWord(g.rows.length,'операция','операции','операций')):
      dateText(first.day);
    return btn('subcat:'+grp+':'+(i+offset),'ab-group-row',label(g.name,side)+cash(g.amount,true,isIn(first)&&g.amount<0?'negative':'')+right);
  }).join('');
  return periodMeta()+section('Всего',cash(amt(grouped),true,grp.endsWith('+')&&amt(grouped)<0?'negative':''))+body;
}

const disallow=()=>busy()?' disabled':'';
const frameTitle=(title,amount,flow='')=>`<div class="dr-caption"><h2>${title}</h2>${cash(show(amount),true,flow)}</div>`;
function balancesCard(){
  const kind=single()?'дня':month()?'месяца':'периода';
  const start=r.a<FIRST?'На '+dateText(FIRST):'На начало '+kind;
  const end=month()&&state.m===monthStart(END)?'Сейчас':'На конец '+kind;
  const cap=['Все деньги','Сейф','Крипта'][state.scope];
  const pick=btn('picker','dr-scope',cap+icon('chevron-down',17),aria(cap+'. Выбрать наличные, крипту или все деньги')+' aria-haspopup="dialog"');
  const details=state.scope===1?'pocket:cash':'balances';
  const head=`<div class="dr-caption"><h2>${pick}</h2><span class="dr-aed">AED</span></div>`;
  const ends=`<div class="dr-ends"><span>${start}${cash(show(r.opening),false,'',false)}</span>${icon('arrow-right',21)}<span>${end}${cash(show(r.closing),false,'gold',false)}</span></div>`;
  const delta=btn(details,'dr-change','<span>Изменение за '+spanText()+'</span>'+cash(show(r.delta),true,r.delta<0?'dr-rose':'')+right,disallow()+' aria-haspopup="dialog"');
  const issue=r.mismatches.map(x=>'<div role="alert" class="dr-issue">Не сходится '+x.title+cash(x.diff,true)+'</div>').join('');
  return `<section class="dr-card dr-balance" aria-label="${cap}">${head}${ends}${delta}${issue}</section>`;
}
function inflowCard(){
  const sources=['РП+','Доп РП+','ЧП+','Барракуда+'].filter(k=>
    (k!=='Барракуда+'&&(k!=='Доп РП+'||state.scope!==2))||r.inc.some(e=>e.group===k));
  const cols=sources.map(k=>{
    const rows=r.inc.filter(e=>e.group===k),sum=amt(rows);
    const text=`<span>${k}</span>${cash(show(sum),true,sum<0?'negative':'',false)}`;
    if(!rows.length||busy())return `<div class="dr-cell dr-muted">${text}</div>`;
    return btn(rows.length===1?'subcat:'+k+':0':'group:'+k,'dr-cell',text,'aria-haspopup="dialog"');
  }).join('');
  const empty=!r.inc.length;
  const folded=empty&&!state.showZeros;
  const cap=empty?`<h2>${btn('zeros','dr-caption dr-expand','<span>Приход'+icon(folded?'chevron-down':'chevron-up',17)+'</span>'+cash(show(0)),'aria-expanded="'+!folded+'"'+disallow())}</h2>`:frameTitle('Приход',r.income,r.income<0?'negative':'');
  const breakdown=folded?'':`<div class="dr-cols" style="--cells:${sources.length}">${cols}</div>`;
  return `<section class="dr-card dr-income ${folded?'dr-quiet':''}" aria-label="Приход">${cap}${breakdown}</section>`;
}
function spendCard(){
  const groups=['РП−','ЧП−','Барракуда−'].map(k=>({k,rows:r.out.filter(x=>x.group===k)}))
    .filter(({k,rows})=>k!=='Барракуда−'||rows.length);
  const detailRows=groupRows('РП−');
  const rpRows=r.out.filter(e=>e.group==='РП−');
  const many=rpRows.length>2;
  const inline=detailRows.length>0&&(many||single());
  const maxShown=detailRows.length>3?2:3;
  const remaining=detailRows.slice(maxShown);
  const pieces=groups.map(({k,rows})=>{
    const allowed=inline&&k==='РП−';
    const listLink=allowed&&many;
    const opened=allowed&&(listLink||!state.folded);
    const amount=cash(show(amt(rows)),true,'',false);
    if(!rows.length)return `<div class="dr-line dr-muted"><span>${k}</span>${amount}</div>`;
    const control=allowed?'fold':rows.length===1?'subcat:'+k+':0':'group:'+k;
    const content=allowed?k:label(k,rows.length===1?category(rows[0]):countWord(rows.length,'операция','операции','операций'));
    const count=opened&&r.out.length===rows.length;
    const rhs=count?'<span class="dr-count">'+(busy()?'—':countWord(rows.length,'операция','операции','операций'))+'</span>':amount;
    const listCopy=busy()?'Все операции':(rows.length%10===1&&rows.length%100!==11?'':'Все ')+countWord(rows.length,'операция','операции','операций');
    const toggle=listLink?btn('rpList','dr-line dr-open','<span>'+k+'</span><span class="dr-all">'+listCopy+right+'</span>'+(count?'':amount),disallow()+' aria-haspopup="dialog"'):btn(control,'dr-line',content+rhs+(allowed?icon(opened?'chevron-up':'chevron-down',16):right),disallow()+(allowed?' aria-expanded="'+opened+'"':' aria-haspopup="dialog"'));
    if(!opened)return toggle;
    const items=detailRows.slice(0,maxShown).map((g,i)=>({g,i}));
    if(!many)items.sort((a,b)=>rows.indexOf(a.g.rows[0])-rows.indexOf(b.g.rows[0]));
    const rest=remaining.length?btn('rpRest','dr-item dr-rest','<span>Ещё '+countWord(remaining.length,'статья','статьи','статей')+right+'</span>'+cash(show(amt(remaining)),true,'',false),disallow()+' aria-haspopup="dialog"'):'';
    return toggle+'<div class="dr-items" style="--entries:'+(items.length+Number(!!rest))+'">'+items.map(({g,i})=>{
      const e=g.rows[0],n=g.rows.length;
      const sub=n>1?(category(e)==='Зарплата'?countWord(n,'выплата','выплаты','выплат'):countWord(n,'операция','операции','операций')):e.note;
      const title=category(e)+(sub?' <span>· '+sub+'</span>':'');
      return btn('subcat:'+k+':'+i,'dr-item','<span>'+title+'</span>'+cash(show(g.amount),true,'',false),disallow()+' aria-haspopup="dialog"');
    }).join('')+rest+'</div>';
  }).join('');
  return `<section class="dr-card dr-spend${many?' dr-busy':''}${inline&&!state.folded?' dr-unfolded':''} ${!inline&&groups.length===3?'dr-three':''}" aria-label="Расход">${frameTitle('Расход',r.expense,r.expense<0?'dr-rose':'')}<div class="dr-lines">${pieces}</div></section>`;
}

function createDdsCalendar({icon, onApply}) {
  const DAY = 86400000;
  const months = ['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
  const genitive = ['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
  const short = ['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек'];
  const presetDays = [[0,'Сегодня'],[1,'Вчера'],[7,'7 дней'],[30,'30 дней']];
  const date = day => asDate(day);
  const externalDay = (year, month, day = 1) => Date.UTC(year, month, day) / DAY;
  const safeDay = value => Number.isInteger(value) && Number.isFinite(date(value).getTime()) ? Math.min(value, END) : END;
  const monthOf = day => externalDay(date(day).getUTCFullYear(), date(day).getUTCMonth());
  const adjacent = (day, step) => externalDay(date(day).getUTCFullYear(), date(day).getUTCMonth() + step);
  const describe = day => {
    const d = date(day);
    return d.getUTCDate() + ' ' + genitive[d.getUTCMonth()] + ' ' + d.getUTCFullYear();
  };
  let from = END, to = END, page = monthOf(END), choosingEnd = false;
  function start(a, b) {
    const left = safeDay(a), right = Number.isInteger(b) ? safeDay(b) : left;
    from = Math.min(left, right);
    to = Math.max(left, right);
    page = monthOf(to);
    choosingEnd = false;
  }
  function caption() {
    if (from === to) return describe(from);
    const a = date(from), b = date(to);
    const differentYears = a.getUTCFullYear() !== b.getUTCFullYear();
    const sameMonth = !differentYears && a.getUTCMonth() === b.getUTCMonth();
    if (sameMonth) return a.getUTCDate() + '–' + describe(to);
    return a.getUTCDate() + ' ' + short[a.getUTCMonth()] + (differentYears ? ' ' + a.getUTCFullYear() : '') +
      ' – ' + b.getUTCDate() + ' ' + short[b.getUTCMonth()] + ' ' + b.getUTCFullYear();
  }
  function preset(n) {
    return n === 1 ? [END - 1, END - 1] : [END - Math.max(n - 1, 0), END];
  }
  function action(key) {
    if (typeof key !== 'string' || !key.startsWith('cal:')) return false;
    const [, command, arg] = key.split(':');
    if (command === 'apply') { onApply(from, to); return true; }
    if (command === 'reset') { start(END, END); return true; }
    if (command === 'prev' || command === 'next') {
      const next = adjacent(page, command === 'prev' ? -1 : 1);
      if (next > END || !Number.isFinite(next)) return false;
      page = next;
      return true;
    }
    if (command === 'quick' && presetDays.some(([n]) => String(n) === arg)) {
      start(...preset(Number(arg)));
      return true;
    }
    if (command !== 'day' || !/^-?\d+$/.test(arg)) return false;
    const day = Number(arg);
    if (day > END || day < page || day >= adjacent(page, 1)) return false;
    if (choosingEnd) {
      to = Math.max(from, day);
      from = Math.min(from, day);
    } else {
      from = to = day;
    }
    choosingEnd = !choosingEnd;
    return true;
  }
  function html() {
    const d = date(page), ahead = adjacent(page, 1), offset = (d.getUTCDay() + 6) % 7;
    const shortcuts = presetDays.map(([n, label]) => {
      const [a,b] = preset(n);
      return '<button type="button" class="dc-quick" data-act="cal:quick:' + n +
        '" aria-pressed="' + (from === a && to === b) + '">' + label + '</button>';
    }).join('');
    const weekdays = ['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map(s => '<span aria-hidden="true">' + s + '</span>').join('');
    let grid = '';
    for (let i = 0; i < 42; i++) {
      const day = page + i - offset;
      if (day < page || day >= ahead) { grid += '<span aria-hidden="true"></span>'; continue; }
      const selected = day >= from && day <= to;
      let cls = 'dc-day';
      if (day === from || day === to) cls += ' dc-end';
      if (selected && day > from && i % 7 !== 0 && day > page) cls += ' dc-left';
      if (selected && day < to && i % 7 !== 6 && day + 1 < ahead) cls += ' dc-right';
      grid += '<button type="button" class="' + cls + '" data-act="cal:day:' + day + '" aria-label="' + describe(day) +
        '" aria-pressed="' + selected + '"' + (day === END ? ' aria-current="date"' : '') +
        (day > END ? ' disabled' : '') + '><span>' + date(day).getUTCDate() + '</span></button>';
    }
    return '<div class="dc-body"><div class="dc-shortcuts" role="group" aria-label="Быстрый выбор">' + shortcuts +
      '</div><div class="dc-period"><button type="button" class="dc-step" aria-label="Предыдущий месяц" data-act="cal:prev">' +
      icon('chevron-left',18) + '</button><strong aria-live="polite">' + months[d.getUTCMonth()] + ' ' + d.getUTCFullYear() +
      '</strong><button type="button" class="dc-step" aria-label="Следующий месяц" data-act="cal:next"' +
      (ahead > END ? ' disabled' : '') + '>' + icon('chevron-right',18) +
      '</button></div><div class="dc-week">' + weekdays + '</div><div class="dc-grid" role="group" aria-label="Дни месяца">' + grid +
      '</div><div class="dc-selection" role="status" aria-live="polite">' + caption() +
      '</div><div class="dc-footer"><button type="button" class="dc-reset" data-act="cal:reset">Сброс</button>' +
      '<button type="button" class="dc-apply" data-act="cal:apply">Применить</button></div></div>';
  }
  return {start, html, action};
}

// Группы в тетради используют ту же выборку, что и открытый отчёт.
const bookTitles=()=>({...bookNames,incoming:'Приход',spent:'Расход',open:'Было',end:state.scope===1?'Сейф':'Остаток',barNet:'Разница'});
const flowKeys=['cp','cm','rp','extra','rm'];
function bookPages(data,width){
  const cash=state.scope!==2,cols=flowKeys.filter(k=>cash||k!=='extra');
  const hasBarracuda=cash&&r.counted.some(e=>e.account==='barra');
  const tight=width<380||monthStart(r.start)!==monthStart(r.end)||cols.some(k=>Math.max(Math.abs(data.totals[k].value),...data.days.map(row=>Math.abs(row.cells[k].value)))>99999*UNIT);
  const pages=tight?
    [{id:'rp',title:'РП',cols:cols.filter(k=>k!=='cp'&&k!=='cm')},{id:'cp',title:'ЧП',cols:['cp','cm']}]:
    [{id:'funds',title:'РП и ЧП',cols}];
  if(hasBarracuda)pages.push({id:'barra',title:'Барракуда',cols:['bp','bm','barNet']});
  pages.push({id:'daily',title:'Итоги дня',cols:['open','incoming','spent']});
  return pages;
}
function notebookState(panel){
  if(panel.day!=null){
    const pages=[{id:'events',title:'Операции'},{id:'accounts',title:'По счетам'}];
    return {data:report(panel.day,panel.day,r.scope),pages,active:pages.find(a=>a.id===panel.page)||pages[0]};
  }
  const data=notebookRows(r);
  const pages=bookPages(data,device.clientWidth);
  const active=pages.find(p=>p.id===panel.page)||pages.find(p=>p.cols.includes(panel.focusCol))||pages[0];
  return {data,pages,active};
}
function bookPageTitle(k,page){
  if(page==='barra')return ({bp:'Приход',bm:'Расход'})[k]||bookTitles()[k];
  if(page==='daily'&&k==='end')return 'Стало';
  return bookTitles()[k];
}
function bookValue(cell,k,footer=false){
  if(k==='open'||k==='end')return (cell.value<0?'−':'')+textNum(cell.value);
  if(!cell.rows.length)return footer?'0':'—';
  const showSign=k==='barNet'||(k==='incoming'||bookNames[k]?.endsWith('+'))&&cell.value<0;
  return (showSign?sign(cell.value):'')+textNum(cell.value);
}
function bookWidth(cols){
  const ratios={
    4:[16,26,26,32],
    5:[14,20,20,20,26],
    6:[13,16,16,16,16,23],
    7:[11.75,13.5,11.25,13.5,17.5,13.5,19]
  };
  return ratios[cols.length].map(x=>x+'%');
}
function nbColumns(cols){
  return '<colgroup>'+bookWidth(cols).map(w=>'<col style="width:'+w+'">').join('')+'</colgroup>';
}
function ledgerStrip(pages,active){
  const tabs=pages.map(p=>btn('bookPage:'+p.id,'nb-tab',p.title,'aria-pressed="'+(p===active)+'"')).join('');
  return `<div class="nb-pages nb-pages-${pages.length}" role="group" aria-label="Раздел таблицы" style="--tab-count:${pages.length};--position:${pages.indexOf(active)}">${tabs}</div>`;
}
function signedNumber(n){return sign(n)+textNum(n)}
function balanceNumber(n){return (n<0?'−':'')+textNum(n)}
function dayRowsTable(m){
  const rows=operationLedger(m);
  const end=m.scope===1?'Сейф':'Остаток';
  const lines=rows.map(({index,event:e,before,after})=>{
    const unit=m.scope===0?(isCoin(e)?'крипта':'наличные'):'';
    const desc=[e.group,unit,e.note].filter(Boolean).join(' · ');
    const title=category(e);
    const labelText=[title,desc,signedNumber(e.amount)+' AED','остаток '+balanceNumber(after)+' AED'].join(', ');
    const action=btn('bookEntry:'+e.day+':'+index,'st-row-open',label(title,desc),aria(labelText));
    const negative=isIn(e)&&e.amount<0;
    return `<tr class="st-event"><th scope="row">${action}</th><td class="${negative?'nb-loss':''}">${signedNumber(e.amount)}</td><td>${balanceNumber(after)}</td></tr>`;
  }).join('');
  const carry=`<tr class="nb-carry"><th scope="row" colspan="2">На начало дня</th><td>${balanceNumber(m.opening)}</td></tr>`;
  return `<table class="nb-table st-events${rows.length>=7?' st-many':''}" aria-label="Операции, ${dateText(m.start)}, ${scopeNames[m.scope]}, AED">
  <colgroup><col style="width:51%"><col style="width:23%"><col style="width:26%"></colgroup>
  <thead><tr><th scope="col">Операция</th><th scope="col">Сумма</th><th scope="col">${end}</th></tr></thead>
  <tbody>${carry}${lines||'<tr><td colspan="3" class="st-none">Нет операций</td></tr>'}</tbody>
  <tfoot><tr><th scope="row">Итог за день</th><td>${signedNumber(m.delta)}</td><td class="nb-end">${balanceNumber(m.closing)}</td></tr></tfoot></table>`;
}
function dayGroupsTable(m){
  const {totals}=notebookRows(m);
  const groups=[['РП','rp','rm'],['Доп РП','extra',null],['ЧП','cp','cm'],['Барракуда','bp','bm']]
    .filter(([,inc])=>inc==='bp'?m.scope!==2&&(totals.bp.rows.length+totals.bm.rows.length)>0:inc!=='extra'||m.scope!==2);
  const val=(key,title)=>{
    if(!key||!totals[key].rows.length)return '<td class="nb-blank">—</td>';
    const n=totals[key].value;
    const name=bookTitles()[key]||title;
    return '<td'+(n<0&&(key==='incoming'||bookNames[key]?.endsWith('+'))?' class="nb-loss"':'')+'>'+btn('bookCell:'+key+':'+m.start,'nb-figure',signedNumber(n),aria(name+', '+signedNumber(n)+' AED'))+'</td>';
  };
  const lines=groups.map(([name,inKey,outKey])=>{
    const value=totals[inKey].value+(outKey?totals[outKey].value:0);
    const hasRows=totals[inKey].rows.length||(outKey&&totals[outKey].rows.length);
    return `<tr class="st-sum-row"><th scope="row">${name}</th>${val(inKey)}${val(outKey)}<td class="${hasRows?'':'nb-blank'}">${hasRows?signedNumber(value):'—'}</td></tr>`;
  }).join('');
  return `<table class="nb-table st-accounts" aria-label="По счетам, ${dateText(m.start)}, ${scopeNames[m.scope]}, AED">
  <colgroup><col style="width:29.5%"><col style="width:23.5%"><col style="width:23.5%"><col style="width:23.5%"></colgroup>
  <thead><tr><th scope="col">Счёт</th><th scope="col">Приход</th><th scope="col">Расход</th><th scope="col">Разница</th></tr></thead>
  <tbody>${lines}</tbody><tfoot><tr><th scope="row">Итог</th>${val('incoming')}${val('spent')}<td class="nb-end">${signedNumber(m.delta)}</td></tr></tfoot></table>`;
}
function operationDetail(key){
  const [,d,i]=key.split(':');
  const m=report(+d,+d,r.scope);
  const {event:e,before,after}=operationLedger(m)[+i];
  const head=meta(dateText(e.day)+' · '+accountName(e));
  const amount=section(e.group,cash(e.amount,true,isIn(e)&&e.amount<0?'negative':''));
  const note=e.note?'<div class="af-note">'+e.note+'</div>':'';
  return [category(e),head+amount+note+(e.deposit?meta('Из депозита '+textNum(e.deposit)+' AED'):'')+endpoints(before,after,'Было')];
}
function bookTable(panel){
  const {data,pages,active}=notebookState(panel);
  const nav=ledgerStrip(pages,active);
  panel.page=active.id;
  if(panel.day!=null){
    const sheetContent=active.id==='events'?dayRowsTable(data):dayGroupsTable(data);
    return nav+'<div class="nb-paper" aria-live="polite">'+sheetContent+'</div>';
  }
  const focus=active.cols.includes(panel.focusCol)?panel.focusCol:'';
  const cols=['day',...active.cols,'end'];
  const titles=bookTitles();
  const cname=k=>'nb-col nb-'+k+(focus===k?' nb-focus':'');
  const dimensions=nbColumns(cols);
  const pads=Object.fromEntries(cols.slice(1).map(k=>{
    const values=data.days.map(d=>bookValue(d.cells[k],k));
    if(k==='end')values.push(balanceNumber(r.opening));
    const widest=values.reduce((a,b)=>a.length>=b.length?a:b,'');
    return [k,widest.replace(/[0-9]/g,'0')];
  }));
  const centered=(k,display)=>'<span class="st-tabular"><span class="st-measure" aria-hidden="true" data-pad="'+pads[k]+'"></span><span>'+display+'</span></span>';
  const head=cols.map(k=>{
    const title=k==='day'?'День':bookPageTitle(k,active.id);
    const type=k==='day'||k==='open'||k==='end';
    const content=k==='extra'?'<span>Доп РП+</span>':title;
    const control=type?content:btn('bookCol:'+k,'nb-head-btn',content,'aria-pressed="'+(focus===k)+'" '+aria('Выделить '+titles[k]));
    return `<th scope="col" class="${cname(k)}">${control}</th>`;
  }).join('');
  const bodyCell=(k,cell,d,foot)=>{
    const counter=k==='end'||k==='open';
    const minus=cell.value<0&&(bookNames[k]?.endsWith('+')||k==='incoming');
    const blank=!counter&&!cell.rows.length;
    const id=foot?'total':String(d);
    const day=foot?titlePeriod():dateText(d);
    const display=bookValue(cell,k,foot);
    const label=day+', '+(k==='end'?'Остаток на конец дня':k==='open'?'Остаток на начало дня':titles[k])+', '+(cell.value<0?'минус ':'')+textNum(cell.value)+' AED';
    const figure=blank||foot?display:centered(k,display);
    const inner=blank||foot&&counter?figure:btn('bookCell:'+k+':'+id,'nb-figure',figure,aria(label));
    return `<td class="${cname(k)}${blank?' nb-blank':''}${minus?' nb-loss':''}">${inner}</td>`;
  };
  const headRow=`<thead><tr>${head}</tr></thead>`;
  const carry=`<tr class="nb-carry"><th scope="row" colspan="${cols.length-1}">Перенос на ${dateText(r.start)}</th><td>${centered('end',bookValue(data.totals.open,'open'))}</td></tr>`;
  const body=data.days.map(row=>{
    const num=state.view==='day'&&monthStart(r.start)!==monthStart(r.end)?fmtDate(row.day,{day:'2-digit',month:'2-digit'}):asDate(row.day).getUTCDate();
    return `<tr class="nb-date-row"><th class="nb-day" scope="row">${btn('bookCell:end:'+row.day,'nb-day-btn',num,aria('Все движения за '+dateText(row.day)))}</th>${cols.slice(1).map(k=>bodyCell(k,row.cells[k],row.day,false)).join('')}</tr>`;
  }).join('');
  const foot=`<tfoot><tr><th class="nb-day" scope="row">Итог</th>${cols.slice(1).map(k=>bodyCell(k,data.totals[k],null,true)).join('')}</tr></tfoot>`;
  const frame=`<table class="nb-table nb-count-${cols.length}" aria-label="${active.title}, ${titlePeriod()}, ${scopeNames[r.scope]}, AED">${dimensions}${headRow}<tbody>${carry}${body}</tbody>${foot}</table>`;
  return nav+'<div class="nb-paper" aria-live="polite">'+frame+'</div>';
}
function booksDetail(key){
  const [,col,which]=key.split(':');
  const total=which==='total',day=Number(which);
  const data=notebookRows(r);
  const line=total?data.totals:data.days.find(x=>x.day===day).cells;
  const cell=line[col],rows=listSort(cell.rows);
  const all=col==='end'||col==='open';
  const title=all?dateText(day):bookTitles()[col]+' · '+(total?titlePeriod():dateText(day));
  const note=all?scopeNames[r.scope]:scopeNames[r.scope]+' · '+countWord(rows.length,'операция','операции','операций');
  const top=all?endpoints(line.open.value,line.end.value,'На начало дня'):section('Всего',cash(cell.value,true));
  let last;
  const items=rows.map(e=>{
    const labelDate=total&&last!==e.day?'<h3 class="dr-date-heading">'+dateText(e.day)+'</h3>':'';
    last=e.day;
    const comment=[all||col==='incoming'||col==='spent'||col==='barNet'?e.group:'',r.scope===0?(isCoin(e)?'Крипта':'Наличные'):'',e.note,e.deposit?'Из депозита '+textNum(e.deposit)+' AED':''].filter(Boolean).join(' · ');
    return labelDate+'<div class="dr-record">'+label(category(e),comment)+cash(e.amount,true,isIn(e)&&e.amount<0?'negative':'',false)+'</div>';
  }).join('');
  return [title,meta(note)+top+(all?section('Изменение за день',cash(line.end.value-line.open.value,true)):'')+'<div class="dr-book">'+(items||meta('Нет операций'))+'</div>'];
}
function bookHeader(panel){
  const back=stack.length>1?btn('sheetBack','st-prev',icon('chevron-left',19),aria('Назад')):'';
  const title=panel.day==null?titlePeriod():dateText(panel.day)+' '+asDate(panel.day).getUTCFullYear();
  const heading='<div class="nb-heading"><h2 id="af-sheet-name">'+title+'</h2><span>'+scopeNames[r.scope]+' · AED</span></div>';
  return back+heading+btn('close','nb-x',icon('x',18),aria('Закрыть'));
}
function bookOffset(){
  const paper=q('.nb-paper');
  return paper?paper.scrollTop:scroll.scrollTop;
}
function moveBook(k){
  const [base,suffix]=k.split(':'),p=tail();
  if(base==='bookCell'||base==='bookEntry'){
    openSheet(k);return true;
  }
  if(!p?.table)return false;
  const {pages,active}=notebookState(p);
  const at=pages.indexOf(active);
  if(base==='bookPage'){
    const dest=pages.findIndex(x=>x.id===suffix);
    if(dest<0||dest===at)return false;
    p.page=suffix;
    const pos=p.day!=null?0:bookOffset(),nav=q('.nb-pages');
    const oldHeight=sheet.getBoundingClientRect().height;
    sheet.getAnimations?.().filter(a=>a.id==='nb-resize').forEach(a=>a.cancel());
    const box=document.createElement('div');
    box.innerHTML=bookTable(p);
    const nextPaper=box.querySelector('.nb-paper');
    q('.nb-paper').replaceWith(nextPaper);
    nav.style.setProperty('--position',dest);
    nav.querySelectorAll('button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.act===k)));
    const newHeight=sheet.getBoundingClientRect().height;
    if(Math.abs(newHeight-oldHeight)>1){
      const resize=motion(sheet,[{height:oldHeight+'px'},{height:newHeight+'px'}],230);
      if(resize)resize.id='nb-resize';
    }
    nextPaper.scrollTop=pos;
    
    motion(q('.nb-table'),[{opacity:.24,transform:'translateX('+(dest>at?10:-10)+'px)'},{opacity:1,transform:'none'}],205);
    return true;
  }
  if(base==='bookCol'){
    p.focusCol=p.focusCol===suffix?null:suffix;
    for(const el of scroll.querySelectorAll('.nb-col')){
      const selected=p.focusCol===suffix&&el.classList.contains('nb-'+suffix);
      el.classList.toggle('nb-focus',selected);
      const head=el.querySelector('.nb-head-btn');if(head)head.setAttribute('aria-pressed',String(selected));
    }
    return true;
  }
  return false;
}
function swipeBook(dir){
  const p=tail();
  if(!p?.table)return false;
  const {pages,active}=notebookState(p);
  const next=pages[pages.indexOf(active)+dir];
  return next&&moveBook('bookPage:'+next.id);
}

const calendar=createDdsCalendar({icon,onApply:(a,b)=>{
  state.a=a;state.b=b;state.view='day';dismiss(true);changed('date',1);
}});
const tail=()=>stack[stack.length-1];
const listSort=list=>[...list].sort((a,b)=>b.day-a.day);
const section=(text,number='')=>`<h3 class="af-section-title"><span>${text}</span>${number}</h3>`;
const meta=s=>`<div class="af-meta">${s}</div>`;
const kv=(name,n,signed=true,tone='')=>`<div class="af-kv"><span>${name}</span>${cash(n,signed,tone)}</div>`;
const periodMeta=()=>`<div class="af-caption">${titlePeriod()} · ${scopeNames[state.scope]}</div>`;
function operations(name,rows){
  const amount=amt(rows);
  const income=isIn(rows[0]),base=income?r.income:r.expense;
  const share=base?perc(amount,base)+(income?' поступлений':' расходов')+' за '+spanText():'';
  if(rows.length===1){
    const e=rows[0],other=e.transfer&&r.all.find(other=>other.transfer===e.transfer&&other!==e);
    const info=other?(e.amount<0?accountName(e)+' → '+accountName(other):accountName(other)+' → '+accountName(e)):accountName(e);
    const amountLine=section(dateText(e.day),cash(e.amount,true,income&&e.amount<0?'negative':''));
    return amountLine+meta([info,share].filter(Boolean).join(' · '))+(e.note?'<div class="af-note">'+e.note+'</div>':'')+(e.deposit?meta('Из депозита '+textNum(e.deposit)+' AED'):'');
  }
  const count=name.startsWith('Зарплата')?countWord(rows.length,'выплата','выплаты','выплат'):countWord(rows.length,'операция','операции','операций');
  const header=section(count,cash(amount,true,color(amount)))+(share?meta(share):'');
  return header+listSort(rows).map(e=>{
    const other=e.transfer&&r.all.find(x=>x.transfer===e.transfer&&x!==e);
    const label=e.note||(other?(e.amount<0?'В '+accountName(other):'Из '+accountName(other)):e.group);
    const where=e.note||other?accountName(e):isCoin(e)?'Крипта':'Наличные';
    return `<div class="af-event">${meta(dateText(e.day)+' · '+where)}${kv(label,e.amount,true,e.amount<0&&isIn(e)?'minus':'')}${e.deposit?meta('Из депозита '+textNum(e.deposit)+' AED'):''}</div>`;
  }).join('');
}
function rpList(){
  const items=listSort(r.out.filter(e=>e.group==='РП−'));
  const sum=section(countWord(items.length,'операция','операции','операций'),cash(amt(items),true));
  let date;
  const list=items.map(e=>{
    const head=e.day===date?'':'<h3 class="dr-date-heading">'+dateText(e.day)+'</h3>';
    date=e.day;
    const source=state.scope===0?(isCoin(e)?'Крипта':'Наличные'):'';
    const note=[source,e.note,e.deposit?'Из депозита '+textNum(e.deposit)+' AED':''].filter(Boolean).join(' · ');
    return head+'<div class="dr-record">'+label(category(e),note)+cash(e.amount,true,'',false)+'</div>';
  }).join('');
  return periodMeta()+sum+'<div class="dr-book">'+list+'</div>';
}
function panelContent(panel){
  const k=panel.key;
  if(panel.table)return ['Таблица ДДС',bookTable(panel)];
  if(k.startsWith('bookEntry:'))return operationDetail(k);
  if(k.startsWith('bookCell:'))return booksDetail(k);
  if(k==='picker'){
    return ['Какие деньги показать',[1,2,0].map(i=>btn('scope:'+i,'af-scope-row',icon(['layers','banknote','wallet'][i],19)+'<span>'+['Все деньги','Сейф · наличные','Крипта'][i]+'</span>'+(state.scope===i?icon('check',18):''),'aria-pressed="'+(state.scope===i)+'"')).join('')];
  }
  if(k==='rpList')return ['Все расходы РП−',rpList()];
  if(k==='rpRest')return ['Остальные статьи РП−',groupPanel('РП−',2)];
  if(k==='calendar')return ['Выбор периода',calendar.html()];
  if(k.startsWith('pocket:')){
    const a=readPocket(r,k.split(':')[1]);
    return [a.title,changeDetail(a)+(state.scope===1?linkTransfer():'')];
  }
  if(k==='balances')return ['Остатки по счетам',periodMeta()+'<div class="ab-group">'+availablePockets().map(p=>overviewLine(p,false)).join('')+'</div>'+linkTransfer()];
  if(k.startsWith('group:'))return [k.split(':')[1],groupPanel(k.split(':')[1])];
  if(k==='transfers'){
    const body=r.pairs.map(p=>`<div class="af-event">${meta(dateText(p.out.day))}${kv(accountName(p.out),p.out.amount,true,'minus')}${kv(accountName(p.into),p.into.amount,true,'plus')}</div>`).join('');
    return ['Между счетами',periodMeta()+section(countWord(r.pairs.length,'перевод','перевода','переводов'),cash(-amt(r.pairs.map(x=>x.out))))+body];
  }
  if(k.startsWith('subcat:')){
    const [,grp,idx]=k.split(':');
    const g=groupRows(grp)[+idx];
    return [g.name,operations(g.name,g.rows)];
  }
}
function paintSheet(reuse=false,back=false,focusKey=null){
  const panel=tail(),[name,body]=panelContent(panel);
  const previousFocus=sheet.contains(document.activeElement)?document.activeElement.dataset.act:null;
  const prev=scroll.scrollTop;
  const hasBook=panel.table===true;
  sheet.classList.toggle('nb-eligible',hasBook);
  sheet.classList.toggle('nb-on',!!panel.table);
  sheet.classList.toggle('nb-detail',/^(bookCell|bookEntry):/.test(panel.key)&&!hasBook);
  sheet.classList.toggle('nb-day-view',hasBook&&panel.day!=null);
  if(!reuse)q('.af-sheet-top').innerHTML=hasBook?bookHeader(panel):(stack.length>1?btn('sheetBack','',icon('chevron-left',20),aria('Назад')):'')+'<h2 id="af-sheet-name">'+name+'</h2>'+btn('close','',icon('x',18),aria('Закрыть'));
  scroll.innerHTML=body;
  const pane=panel.table?q('.nb-paper'):scroll;
  pane.scrollTop=reuse?prev:panel.offset||0;
  const restoreKey=focusKey||(reuse?previousFocus:back?panel.focus:null);
  const target=restoreKey&&Array.from(sheet.querySelectorAll('button')).find(x=>x.dataset.act===restoreKey);
  if(target)target.focus({preventScroll:true});else if(!reuse)(hasBook?q('.nb-x'):q('.af-sheet-top button')).focus({preventScroll:true});
}
function openSheet(key){
  animKey++;
  if(stack.length){
    tail().offset=bookOffset();
    tail().focus=key;
  }else{
    returnBtn=document.activeElement;
    under.inert=true;
    shade.hidden=false;
    
  }
  if(key==='calendar')calendar.start(state.a,state.b);
  const subday=/^bookCell:(end|open):/.test(key);
  const day=subday?Number(key.split(':')[2]):single()?state.a:null;
  stack.push(key==='ledger'||subday?{key,table:true,day,focusCol:null}:{key});
  paintSheet();

  if(stack.length===1){
    motion(shade,[{opacity:0},{opacity:1}],170);
    motion(sheet,[{transform:'translateY(35px)'},{transform:'translateY(0)'}],250);
  }else slide(scroll);
}
function dismiss(fast=false){
  
  const token=++animKey;
  stack=[];

  const hide=()=>{
    if(token!==animKey)return;
    shade.hidden=true;under.inert=false;
    if(returnBtn?.isConnected)returnBtn.focus({preventScroll:true});
  };
  if(fast||reduce()||!sheet.animate){hide();return}
  motion(sheet,[{transform:'translateY(0)'},{transform:'translateY(28px)'}],155);
  const leaving=motion(shade,[{opacity:1},{opacity:0}],150);
  if(leaving)leaving.finished.then(hide,hide);else hide();
}
function backSheet(){
  if(stack.length<=1){dismiss();return}
  stack.pop();paintSheet(false,true);slide(scroll,-1);
}
function act(k){
  const [base,suffix]=k.split(':');
  if(base==='ledger'){
    if(stack.length||!canShowBook())return false;
    openSheet('ledger');return true;
  }
  if(base.startsWith('book'))return moveBook(k);
  if(base==='cal'){
    if(!calendar.action(k))return false;
    if(stack.length)paintSheet(true);return true;
  }
  if(['rpList','rpRest','balances','pocket','group','subcat','transfers','calendar','picker'].includes(base)){openSheet(k);return true}
  if(base==='zeros'){
    state.showZeros=!state.showZeros;
    render('zeros');return true;
  }
  if(base==='fold'){
    state.folded=!state.folded;
    render('fold');return true;
  }
  if(base==='close'){dismiss();return true}
  if(base==='sheetBack'){backSheet();return true}
  let dir=1,reason='date';
  if(base==='scope'){
    dismiss(true);
    if(+suffix===state.scope)return false;
    state.scope=+suffix;reason='filter';
  }else if(base==='route'||base==='back'){
    if(month()){state.view='day';dir=-1}
    else if(base==='route'){state.m=monthStart(state.b);state.view='month'}
    else{host.backToSafe(snapshot());return true}
    reason='route';
  }
  else if(base==='prev'||base==='next'){
    dir=base==='prev'?-1:1;if(!movePeriod(dir))return false;
  }else if(base==='today'||base==='retry'){
    if(base==='today'){if(month())state.m=monthStart(END);else state.a=state.b=END}

  }else return false;
  changed(reason,dir);
  return true;
}
listen('click',e=>{
  if(e.target===shade){dismiss();return}
  const b=e.target.closest('button[data-act]');
  if(!b||b.disabled||(!shade.hidden&&!stack.length))return;
  if(act(b.dataset.act))pulse();
});
listen('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();if(e.repeat||!shade.hidden&&!stack.length)return;if(stack.length)backSheet();else act('back')}
  if(e.key==='Tab'&&stack.length){
    const tabs=[...sheet.querySelectorAll('button:not(:disabled)')];
    if(e.shiftKey&&document.activeElement===tabs[0]){e.preventDefault();tabs.at(-1)?.focus()}
    else if(!e.shiftKey&&document.activeElement===tabs.at(-1)){e.preventDefault();tabs[0]?.focus()}
  }
});

listen('touchstart',e=>{
  if(e.touches.length!==1)return;
  const p=e.touches[0];swipe={x:p.clientX,y:p.clientY,t:Date.now(),dialog:stack.length>0,top:bookOffset()};
},{passive:true});
listen('touchcancel',()=>swipe=null,{passive:true});
listen('touchend',e=>{
  if(!swipe)return;
  const {x,y,t,dialog,top}=swipe;swipe=null;
  const dx=e.changedTouches[0].clientX-x,dy=e.changedTouches[0].clientY-y;
  if(Date.now()-t>750)return;
  if(dialog){
    if(tail()?.table&&Math.abs(dx)>50&&Math.abs(dx)>2*Math.abs(dy)){if(swipeBook(dx<0?1:-1))pulse();return}
    if(stack.length&&!top&&dy>78&&dy>2*Math.abs(dx))dismiss();return;
  }
  if(Math.abs(dx)>56&&Math.abs(dx)>2*Math.abs(dy)&&act(dx<0?'next':'prev'))pulse();
},{passive:true});

  let lastSize='';
  const observer=new ResizeObserver(()=>{
    const dims=device.clientWidth+'x'+device.clientHeight;
    if(lastSize===dims||!device.clientWidth||signal.aborted)return;
    lastSize=dims;
    if(!stack.length)render();
    else if(tail().table){tail().offset=bookOffset();paintSheet(false,false,document.activeElement?.dataset?.act)}
  });
  observer.observe(device);
  function listen(type,fn,opts={}){root.addEventListener(type,fn,{...opts,signal})}
  return {ready:refresh(),refresh:()=>refresh(),getState:snapshot,
    back(){if(signal.aborted)return;if(stack.length)backSheet();else if(shade.hidden)act('back')},
    destroy(){animKey++;lifecycle.abort();request?.abort();observer.disconnect();root.replaceChildren()}
  };
}
