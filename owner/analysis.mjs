import {build,monthName,labelPeriod,ordinal,key,ratio,bridge,fundBridge,project,projectedText,growth,residual,clamp,sum} from './analysis-model.mjs';

export function mountAnalysis(host, api){
 if(!host||typeof api?.read!=='function'||typeof api?.onBack!=='function')throw new TypeError('Нужны host, read, onBack');
 const root=document.createElement('div');
 root.id='ap19';
 root.innerHTML='<div class="ap-frame"><div class="ap-phone" lang="ru"><div class="ap-view"></div><div class="ap-announce" aria-live="polite"></div></div></div>';
 host.replaceChildren(root);
 const view=root.querySelector('.ap-view'),ann=root.querySelector('.ap-announce');
 const life=new AbortController(),signal=life.signal;
 let db,loading=false,requested=api.month,flight,fitFrame=0;
 let mode='focus',order='sum',filter='all',hist=[],route='main',field='',marked=[],activeCut='',cuts={},goal=0;
 let positions={},scrollVersion=0,periodMode='days',selectedMonth=0,firstMonth=0,expandedDriver='',showStable=false;
 const pages=['main','profit','compare','account','balance','article','trend','money','rpchange','model'];
 const data=()=>db.current,get=id=>data().rows.find(r=>r.id===id);
 const validPair=b=>bridge(b.prev,b);
 const monthClosed=()=>!data().n;
 const grossMargin=b=>b.margin==null?null:Math.round(b.margin);
 const baseMargin=b=>b.prev?.margin==null?null:Math.round(b.prev.margin);
 const available=b=>b.costs&&b.costs.length===5;
 const previousLabel=b=>b.prev?labelPeriod(b.prev.ym,b.n,true)+(b.ym.slice(0,4)===b.prev.ym.slice(0,4)?'':' '+b.prev.ym.slice(0,4)):'';
 const currentLabel=b=>labelPeriod(b.ym,b.n,true);
 const getPair=b=>[previousLabel(b),currentLabel(b)];
 const safeName=x=>escapeHtml(x).replaceAll('"','&quot;').replaceAll("'",'&#39;');
 const getKey=()=>data().ym;
 const groupTotals=(b)=>available(b)?groups.map((_,i)=>groupRow(i)).join(''):note('Нет разбивки по группам');
 const missing=(title)=>'<div class="bare grow">'+ic('doc')+'<b>'+title+'</b></div>';
 const noData=t=>std(shell(missing(t),'empty'));
 const isCurrent=()=>periodMode===db.scope&&selectedMonth===db.index;
 const allCuts=()=>leaves().length>0;
 const leaves=()=>{
  const b=data();
  if(!b.costs)return [];
  return [...(b.rp?b.rows.filter(r=>r.spent>0&&r.eligible).map(r=>({...r,max:r.spent})):[]),
   ...groups.filter(([id])=>id!=='fund'&&b.allowed.includes(id)&&side(b,id)>0).map(([id,name,icon])=>({id,name,icon,max:side(b,id)}))];
 };
 const canCut=id=>!!maxCut(id);
 const cta=(title,a='model',icon='sliders')=>allCuts()?code(title,a,icon,'quiet'):'';
const $=s=>root.querySelector(s),$$=s=>Array.from(root.querySelectorAll(s));

const reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
const paths={
 back:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',up:'M6 18 18 6M7 6h11v11',
 plus:'M5 12h14M12 5v14',minus:'M5 12h14',arr:'M3 12h17m-6-6 6 6-6 6',check:'M5 12l4 4L20 5',cross:'m6 6 12 12M18 6 6 18',
 compare:'M3 7h17l-4-4m4 14H3l4 4M20 7l-4 4M3 17l4-4',sliders:'M3 7h5m4 0h9M3 17h9m4 0h5M12 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm4 10a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
 box:'m3 7 9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5',other:'M4 6a2 2 0 0 1 2-2h4l2 3h6a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2ZM8 14h.1m3.9 0h.1m3.9 0h.1',
 oil:'M4 21V5a2 2 0 0 1 2-2h6a2 2 0 0 1 2 2v16M2 21h14M4 10h10m0 3h1a2 2 0 0 1 2 2v2a2 2 0 0 0 4 0V9l-4-4m2 2v3h2',
 none:'M7 4H4v4m13-4h3v4M4 16v4h3m10 0h3v-4M12 8v5m0 3h.01',sim:'M5 4a2 2 0 0 1 2-2h7l5 5v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2zM9 11h6v7H9zM9 15h6m-3 0v3',
 wallet:'M19 9V6H5a2 2 0 0 1 0-4h12v4M3 4v14a2 2 0 0 0 2 2h14v-5M21 10h-5a2.5 2.5 0 0 0 0 5h5Z',
 car:'m4 11 2-6h12l2 6M3 18h18v-5l-1-2H4l-1 2zM5 18v3m14-3v3M6 14h1m10 0h1M2 9h2m16 0h2',
 coffee:'M3 8h14v6a6 6 0 0 1-6 6H9a6 6 0 0 1-6-6zM17 9h2a3 3 0 0 1 0 6h-2M6 3v2m4-3v3m4-2v2',
 shield:'M12 2 3 6v6c0 5 5 9 9 10 4-1 9-5 9-10V6zM8 12l3 3 5-6',
 sal:'M3 5h18v14H3zM9 12a3 3 0 1 0 6 0 3 3 0 0 0-6 0M6 12h.1m11.9 0h.1',rent:'M3 21V5l12-3v19M2 21h20M15 8h5v13M7 8h3m-3 4h3m-3 9v-5h4v5',
 visa:'M4 5h16a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2ZM6 11a2 2 0 1 0 4 0 2 2 0 1 0-4 0M5 16c0-3 6-3 6 0m3-6h4m-4 4h3',
 repair:'M14 4a6 6 0 0 1 5-1l-4 4 2 2 4-4a6 6 0 0 1-7 8l-8 8a2 2 0 1 1-3-3l8-8a6 6 0 0 1 3-6Z',
 food:'M2 9h20l-3 11H5ZM6 9l4-6m8 6-4-6M9 13v3m6-3v3',ticket:'M3 5h18v5a2 2 0 1 0 0 4v5H3v-5a2 2 0 1 0 0-4zm11 1v2m0 3v2m0 3v2',
 util:'m13 2-9 12h7l-1 8 10-12h-8Z',pie:'M12 3a9 9 0 1 0 9 9h-9ZM15 2v7h7a8 8 0 0 0-7-7Z',trend:'M3 19h18m-17-5 6-6 4 4 7-8m-6 0h6v6',
 cal:'M4 5h16a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Zm3-3v6M17 2v6M3 11h18M7 15h2m4 0h3',
 doc:'M5 3h10l4 4v14H5ZM14 3v5h5M9 12h6m-6 4h4',reset:'M3 10a9 9 0 1 1 2 8M3 4v6h6',scale:'M12 4v16M7 20h10M3 7h18M5 7l-3 7h6L5 7m14 0-3 7h6z'
};
const ic=(id,cls='')=>'<svg aria-hidden="true" viewBox="0 0 24 24" class="ic '+cls+'"><path d="'+paths[id]+'"/></svg>';
const sym=(id,tone='')=>'<span class="sym '+tone+'">'+ic(id)+'</span>';
const escapeHtml=t=>String(t).replace(/[<>&]/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;'}[c]));
const U=100;
const fx=n=>n==null||!Number.isFinite(n)?'—':(Math.round(Math.abs(n))&&n<0?'−':'')+String(Math.round(Math.abs(n))).replace(/\B(?=(\d{3})+(?!\d))/g,' ');
const f=n=>n==null||!Number.isFinite(n)?'—':fx(Math.round(n/U));
const signed=n=>(Math.round(n/U)>0?'+':'')+f(n);
const pct=(v,total)=>total>0&&v!=null?Math.round(v/total*100):null;
const percent=n=>n==null?'—':fx(Math.round(n))+'%';


const many=(n,x,y,z)=>fx(n)+' '+(n%100>=11&&n%100<=14?z:n%10===1?x:n%10>=2&&n%10<=4?y:z);
const next=ic('next','chev');
const link=t=>'<span class="go">'+t+ic('next')+'</span>';
const label=(s,cls='')=>'<span class="sub '+cls+'">'+s+'</span>';
const code=(name,a,icon,tone='')=>'<button class="action '+tone+'" data-a="'+a+'">'+(icon?ic(icon):'')+name+'</button>';
const topbar=(title,rest='AED')=>'<div class="titlebar"><h2>'+title+'</h2><span class="small">'+rest+'</span></div>';
const metric=(a,b,cls='')=>'<div class="metric">'+label(a)+'<strong class="'+cls+'">'+b+'</strong></div>';
const pair=(a,b,cls='',line=false)=>'<div class="pair '+(line?'totalrow':'')+'">'+label(a)+'<strong class="'+cls+'">'+b+'</strong></div>';
const bar=(n,cls='gold',mark=null)=>'<div class="track '+cls+'"><i style="width:'+clamp(n||0,0,100)+'%"></i>'+(mark!=null?'<b class="notch" style="left:'+mark+'%"></b>':'')+'</div>';
const shell=(content,cls='')=>'<section class="sheet '+cls+'">'+content+'</section>';
const note=t=>'<div class="disclosure">'+t+'</div>';
const groups=[['base','Закупка у базы','box'],['fund','Расходы из РП','wallet'],['drivers','Расходы водителей','car'],['tips','Чай и чаевые','coffee'],['deposit','Из депозитов','shield']];
const ppfine=n=>{const v=Math.sign(n)*Math.round(Math.abs(n)*10)/10;return v===0&&n!==0?(n<0?'−':'+' )+'< 0,1 п. п.':(v>0?'+':'')+String(v).replace('.',',').replace('-','−')+' п. п.'};
const budgetLeft=r=>r.plan==null?null:r.plan-r.spent;
const limits=r=>r.plan>0&&r.spent>r.plan;
const noPlan=r=>r.type==='unbudgeted'||r.type==='outside';
const limitHit=r=>r.plan>0&&r.spent<=r.plan&&r.spent>=r.plan*.9&&r.type!=='due';
const side=(d,key)=>d.costs[groups.findIndex(x=>x[0]===key)];
const maxCut=id=>leaves().find(x=>x.id===id)?.max||0;
const totalCut=()=>sum(Object.values(cuts));
function gauge(n,caption,accent='var(--apgold)'){
 const count=55,parts=Math.round(count*clamp(Math.abs(n||0)/100,0,1));
 let ticks='';
 for(let i=0;i<count;i++){
  const on=i<parts,major=i%6===0,h=major?13.8:9.5;
  ticks+='<path class="dmark '+(on?'lit':'')+'" style="--i:'+i+'" d="M75 4.5v'+h+'" transform="rotate('+(-135+i*270/(count-1))+' 75 75)" stroke="'+(on?accent:major?'#695a6a':'#514555')+'" stroke-linecap="round" stroke-width="'+(on?2.9:2.4)+'"/>';
 }
 return '<div class="dial"><svg viewBox="0 0 150 150" aria-hidden="true">'+ticks+'</svg><div class="center"><strong class="'+(n<0?'bad ':'')+(Math.abs(n)>999?'micro':Math.abs(n)>99?'tiny':'')+'">'+(n!=null&&Math.abs(n)>9999?(n<0?'&lt;−9 999%':'&gt;9 999%'):percent(n))+'</strong><small>'+caption+'</small></div></div>';
}

function hero(){
 const b=data(),pm=grossMargin(b),delta=validPair(b)?.delta;
 const compare='<button class="hero-foot" data-a="trend"><span class="inline">'+
 (delta==null?label('По месяцам'):'<strong class="'+tTone(delta)+'">'+impactText(delta)+'</strong>'+label('к '+previousLabel(b)))+
 '</span><span class="inline tr-entry">'+spark()+link('Динамика')+'</span></button>';
 return '<section class="hero"><button class="hero-main" aria-label="Из чего сложилась чистая прибыль" data-a="profit">'+gauge(pm,'Рентабельность',pm<0?'var(--aprose)':'var(--apgold)')+
 '<div class="total"><div><h2>Чистая прибыль</h2><div class="dominant"><strong class="'+(b.profit<0?'bad':'')+'" '+(Math.abs(b.profit)>999999*U?'style="font-size:clamp(18px,5.65cqw,24px)"':'')+'>'+f(b.profit)+'</strong>'+label('AED')+'</div></div>'+
 '<div class="cols '+(Math.max(b.gross,b.expenses)>999999*U?'long':'')+'"><div><small>Вал</small><strong>'+f(b.gross)+'</strong></div><div><small>Расходы</small><strong>'+f(b.expenses)+'</strong></div></div></div></button>'+compare+'</section>';
}
function row(action,id,title,sub,amount,second='',tone='',iconTone='',extra='',props=''){
 const tag=action?'button':'div';
 return '<'+tag+' class="rowbtn" '+(action?'data-a="'+action+'"':'')+' '+props+'>'+(id?sym(id,iconTone):'')+'<div class="copy"><b>'+title+'</b>'+(sub?label(sub):'')+extra+'</div><div class="rc"><strong class="'+tone+'">'+amount+'</strong>'+(second?label(second):'')+'</div>'+(action?next:'')+'</'+tag+'>';
}
function groupRow(i){
 const b=data(),[id,name,icon]=groups[i],a=b.costs[i],q=pct(a,b.expenses);
 return row('account:'+id,icon,name,'',f(a),percent(q)+' расходов','','', '<div class="mini gold"><i style="width:'+(ratio(a,b.expenses)??0)+'%"></i></div>');
}

function tabs(){
 const labels=['В фокусе','Расходы','Бюджет'];
 return '<div class="tabs" role="group" aria-label="Раздел анализа" style="--n:3;--pos:'+['focus','cost','plan'].indexOf(mode)+'">'+['focus','cost','plan'].map((m,i)=>'<button data-a="tab:'+m+'" aria-pressed="'+(mode===m)+'">'+labels[i]+'</button>').join('')+'</div>';
}

function flags(){
 const b=data(),out=[],pair=validPair(b);
 const worst=pair?.drivers?.slice().sort((x,y)=>x.pp-y.pp)[0];
 if(worst&&-worst.pp>.05){
  const [id,name,icon]=groups[worst.i];
  out.push(row('account:'+id,icon,name,'Доля в вале · '+precise(worst.p)+'% → '+precise(worst.q)+'%',ppfine(-worst.pp),'','bad','warn'));
 }
 const bySpent=(x,y)=>y.spent-x.spent;
 for(const r of b.rows.filter(r=>r.spent&&noPlan(r)).sort(bySpent))
  out.push(row('article:'+r.id,r.icon,r.name,r.type==='outside'?'Траты без статьи':'Без плана'+(r.tx?' · '+many(r.tx.length,'трата','траты','трат'):''),f(r.spent),'AED','gold'));
 for(const r of b.rows.filter(limits).sort((a,b)=>budgetLeft(a)-budgetLeft(b)))out.push(row('article:'+r.id,r.icon,r.name,'Сверх плана на месяц',signed(-budgetLeft(r)),'AED','bad','warn'));
 for(const r of b.rows.filter(limitHit))out.push(row('article:'+r.id,r.icon,r.name,r.spent===r.plan?'Лимит исчерпан':'Осталось из '+f(r.plan),f(budgetLeft(r)),'AED','ink','soft'));
 if(monthClosed())for(const r of b.rows.filter(r=>r.type==='single'&&!r.spent))
  out.push(row('article:'+r.id,r.icon,r.name,'За месяц не потратили',f(r.plan),'AED','','soft'));
 if(monthClosed()&&pair)out.push(row('compare','trend','Рентабельность','К прошлому месяцу',impactText(pair.delta),'',tTone(pair.delta)));
 if(!b.hasBudget||b.issue||!b.rows.length)out.push(missing(b.issue?'Не удалось сверить статьи':b.hasBudget?'Бюджет ещё не заполнен':'Нет данных бюджета'));
 if(!b.costs)out.push(missing('Нет разбивки расходов'));
 return out;
}
function listPanel(title,subtitle,rows,foot=''){
 return shell(topbar(title,subtitle)+'<div class="scroller" data-scroll="list"><div class="rows">'+rows.join('')+'</div></div>'+foot,'fill');
}
function selectBlock(key,values,val){
 return '<label class="select">'+values.find(v=>v[0]===val)[1]+ic('down')+'<select aria-label="'+(key==='filter'?'Показать статьи':'Порядок операций')+'" data-change="'+key+'">'+values.map(([v,t])=>'<option value="'+v+'"'+(val===v?' selected':'')+'>'+t+'</option>').join('')+'</select></label>';
}
function status(r){
 if(r.type==='outside')return 'Без статьи';
 if(r.type==='unbudgeted')return 'Без плана';
 if(limits(r))return 'Сверх плана · '+f(-budgetLeft(r));
 if(r.type==='due')return !budgetLeft(r)?'Оплачено':(r.spent?'Ещё ':'Не оплачено · ')+f(budgetLeft(r));
 if(r.spent===r.plan)return 'Лимит исчерпан';
 if(r.type==='single'&&r.spent===0)return 'Платёж не отмечен';
 return (monthClosed()?'Не потрачено ':'Осталось ')+f(budgetLeft(r));
}
function category(r){
 const warn=limits(r),highlight=noPlan(r);
 return row('article:'+r.id,r.icon,r.name,status(r),f(r.spent),r.plan?'из '+f(r.plan):'',warn?'bad':highlight?'gold':'',warn?'warn':'',r.plan?'<div class="mini '+(warn?'bad':'gold')+'"><i style="width:'+clamp(100*r.spent/r.plan,0,100)+'%"></i></div>':'');
}
function filteredContext(rows,b){
 if(!rows.length)return '';
 const sumShown=sum(rows.map(r=>r.spent));
 if(filter==='over'&&rows.length===1){
  const r=rows[0],gap=r.spent-r.plan;
  return '<div class="finsight">'+pair('Лимит на месяц',f(r.plan))+pair('Превышение',percent(pct(gap,r.plan)),'bad')+
   (r.tx?.length?pair('Операций',fx(r.tx.length)):'')+'</div>'+
   (canCut(r.id)?goTo('В сценарий · −'+f(gap)+' AED','within:'+r.id):'');
 }
 if(filter==='no'){
  const reference=b.spent;
  return '<div class="finsight">'+pair('Всего без лимита',f(sumShown),'gold')+pair('Доля в расходах бюджета',percent(pct(sumShown,reference)))+(reference>0?bar(100*sumShown/reference):'')+'</div>';
 }
 return '';
}
function budgetPanel(){
 const b=data();
 if(!b.hasBudget||b.issue||!b.rows.length)return shell(missing(b.issue?'Не удалось сверить статьи':!b.hasBudget?'Нет данных бюджета':'Бюджет ещё не заполнен'),'fill');
 const filters=[['all','Все статьи'],['over','Сверх плана'],['no','Без лимита'],['due','Платежи'],['room','С остатком']];
 const sortRows=[...b.rows].filter(r=>({all:true,no:noPlan(r),over:limits(r),due:['due','single'].includes(r.type),room:r.plan>r.spent})[filter]).sort((x,y)=>Number(limits(y))-Number(limits(x))||y.spent-x.spent);
 const footer='<button class="focusend" data-a="balance"><span>Осталось по бюджету</span><span class="inline"><strong class="gold">'+f(b.left)+'</strong>'+label('AED')+next+'</span></button>';
 const insight=filteredContext(sortRows,b);
 return listPanel('Потрачено, AED',selectBlock('filter',filters,filter),sortRows.length?sortRows.map(category).concat(insight?[insight]:[]):['<div class="bare grow">'+ic('check')+'<b>'+(filter==='over'?'Лимиты не превышены':'Подходящих статей нет')+'</b>'+label(b.range)+'</div>'],footer);
}

function panel(){
 const b=data();
 if(mode==='focus'){
  const items=flags();
  return listPanel('Что проверить','',items.length?items:[missing('Нет отклонений')]);
 }
 if(mode==='cost')return listPanel('Куда ушли деньги',f(b.expenses)+' AED',available(b)?groups.map((g,i)=>groupRow(i)):[missing('Нет разбивки по группам')]);
 return budgetPanel();
}
function primary(){
 if(!allCuts())return '';
 const p=project(data(),leaves(),cuts,goal,U),text=projectedText(p,goal);
 return code(!p.saved?'Рассчитать сценарий':!data().gross||text===percent(grossMargin(data()))?'Сценарий · +'+f(p.saved)+' AED к прибыли':'Сценарий · '+text+' вместо '+percent(grossMargin(data())),'model','sliders',p.saved?'':'quiet');
}
function main(){
 return '<div class="contents" data-scroll="page">'+hero()+tabs()+'<div class="lower" data-mode="'+mode+'">'+panel()+'</div>'+primary()+'</div>';
}
const std=(c,cl='')=>'<div class="contents '+cl+'" data-scroll="page">'+c+'</div>';
const goTo=(name,action)=>'<button class="linkline" data-a="'+action+'">'+name+next+'</button>';

function comparison(){
 const b=data(),p=b.prev,match=validPair(b);
 if(!match)return noData('Нет сопоставимого периода');
 const old=p.margin,now=b.margin,delta=match.delta,[ab,cd]=getPair(b);
 const hero='<section class="hero pad"><div class="pair"><h2>Рентабельность</h2><strong class="'+(delta<0?'bad':'gold')+'">'+impactText(delta)+'</strong></div><div class="eqn"><div>'+label(ab)+'<div><strong>'+precise(old)+'%'+'</strong></div></div>'+ic('arr')+'<div style="text-align:right">'+label(cd)+'<div><strong class="gold">'+precise(now)+'%'+'</strong></div></div></div></section>';
 const totals=shell('<div class="compare head"><span>AED</span><span>'+ab+'</span><span>'+cd+'</span></div>'+[['Вал','gross'],['Расходы','expenses'],['Прибыль','profit']].map(([n,k])=>'<div class="compare"><span>'+n+'</span><strong class="dim">'+f(p[k])+'</strong><strong>'+f(b[k])+'</strong></div>').join(''));

 const drivers=(match.drivers||[]).slice().sort((a,b)=>a.pp-b.pp).map(d=>{
  const [id,n,i]=groups[d.i];
  return row('account:'+id,i,n,'Доля в вале · '+precise(d.p)+'% → '+precise(d.q)+'%',impactText(d.pp),'',tTone(d.pp),d.pp<0?'warn':'');
 });
 return std(hero+totals+shell(topbar('Влияние на рентабельность','п. п.')+(drivers.join('')||missing('Нет разбивки по группам')))+cta('Рассчитать сценарий'));
}
function account(){
 const b=data(),i=groups.findIndex(g=>g[0]===field),v=b.costs[i],d=validPair(b)?.drivers?.[i],nom=ratio(v,b.gross);
 const head='<section class="hero pad"><div class="pair">'+label('Потрачено')+label(b.range)+'</div><strong class="big gold">'+f(v)+'</strong> '+label('AED')+'<div class="line"></div><div class="equal">'+metric('Доля расходов',percent(pct(v,b.expenses)))+metric('Доля в вале',percent(pct(v,b.gross)))+'</div>'+(nom==null?'':bar(nom))+'</section>';

 const comparison=d?shell(topbar('Доля в вале','')+'<div class="pad">'+pair(previousLabel(b),precise(d.p)+'%')+pair(currentLabel(b),precise(d.q)+'%')+pair('Влияние на рентабельность',impactText(d.pp),tTone(d.pp),true)+'</div>'):'';
 if(field==='fund')return std(head+shell(topbar('Из РП','AED')+(b.rp?[...b.rows].filter(r=>r.spent).sort((a,b)=>b.spent-a.spent).map(category).join('')||missing('Операций нет'):missing('Нет сверенной разбивки РП'))+(b.hasBudget?goTo('Сверить с бюджетом','balance'):''))+comparison+cta('Рассчитать сценарий'));
 const how=d?shell(topbar('За счёт чего','AED')+'<div class="pad">'+pair('Расходы · '+previousLabel(b),f(d.a))+pair('Изменение расходов',signed(v-d.a))+pair('При прежней доле в вале',f(d.expected))+pair(d.pp>0?'Ниже прежней доли':d.pp<0?'Сверх прежней доли':'Разница',f(Math.round(Math.abs(d.effect))),tTone(d.pp),true)+'</div>'):'';
 const extra=field==='deposit'&&b.dep?shell(topbar('Депозиты')+'<div class="pad">'+pair('Удержано при возврате',f(b.dep[0]))+pair('Списано в оплату',f(b.dep[1]))+pair('В расходах',f(v),'gold',true)+'</div>'+note('Внесено '+f(b.dep[2])+' AED. В расчёт расходов не входит.')):how;
 const backToShare=d?Math.round(-d.effect/U)*U:0;
 const proposal=backToShare>0&&canCut(field)?shell('<div class="pad">'+pair('При доле '+precise(d.p)+'%',percent(grossMargin(b))+' → '+percent(pct(b.profit+backToShare,b.gross)),'gold')+'</div>'+goTo('В сценарий · −'+f(backToShare)+' AED','benchmark:'+field),'proposal'):'';
 return std(head+comparison+proposal+extra+(!proposal&&canCut(field)?cta('Проверить сокращение','model:'+field):''));
}
function balance(){
 const b=data(),tot=residual(b),remain=b.left;
 const header='<section class="hero pad">'+label('Осталось за месяц')+'<div><strong class="big '+(remain<0?'bad':'gold')+'">'+f(remain)+'</strong> '+label('AED')+'</div>'+(b.plan>0?bar(100*b.spent/b.plan):'')+'<div class="pair">'+label('Потрачено '+f(b.spent))+label('План '+f(b.plan))+'</div></section>';
 if(!tot)return std(header+shell(missing('Нет полной разбивки остатка')));
 const due=b.rows.filter(r=>r.type==='due'&&budgetLeft(r)>0);
 const vals=b.rows.filter(r=>r.plan>r.spent).sort((a,b)=>budgetLeft(b)-budgetLeft(a));
 return std(header+
 shell(topbar('Расчёт остатка')+'<div class="pad">'+pair('Остатки по статьям',f(sum(vals.map(budgetLeft))))+pair('Сверх лимита',f(-tot.over),tot.over?'bad':'')+pair('Без плана',f(-tot.no))+pair('Вне плана',f(-tot.outside))+pair('Осталось',f(remain),remain<0?'bad':'gold',true)+'</div>')+
 (due.length&&!monthClosed()?shell(topbar('Предстоит оплатить')+due.map(r=>row('article:'+r.id,r.icon,r.name,r.due,f(budgetLeft(r)))).join('')):'')+
 shell(topbar('Остатки по статьям')+vals.map(r=>row('article:'+r.id,r.icon,r.name,r.type==='due'?'Обязательный платёж':'План '+f(r.plan),f(budgetLeft(r)))).join('')));
}
function profit(){
 const b=data(),margin=grossMargin(b);
 const result='<section class="hero pad"><div class="pair"><h2>Рентабельность</h2><strong class="big '+(margin<0?'bad':'gold')+'">'+percent(margin)+'</strong></div>'+
 (b.gross>0&&b.profit>=0?'<div class="split"><i style="background:#75617f;width:'+100*b.expenses/b.gross+'%"></i><i style="background:var(--apgold);flex:1"></i></div><div class="pair">'+label('Расходы · '+percent(pct(b.expenses,b.gross)))+label('Прибыль · '+percent(margin))+'</div>':'')+
 '<div class="line"></div>'+pair('Вал',f(b.gross))+pair('Расходы',f(-b.expenses))+pair('Чистая прибыль, AED',f(b.profit),b.profit<0?'bad':'gold',true)+'</section>';

 return std(result+shell(topbar('Состав расходов','AED')+groupTotals(b)+note('Внесённые депозиты и выплаты из ЧП исключены. Зарплаты входят в РП.'))+(validPair(b)?code('Сравнить периоды','compare','compare','quiet'):''));
}
function txSelection(){
 const r=get(field),picked=sum(marked.map(i=>r.tx[i].v));
 if(!canCut(field))return '';
 if(!picked&&limits(r))return code('В пределах плана · −'+f(-budgetLeft(r))+' AED','within:'+field,'sliders','quiet');
 return code(picked?'В сценарий · −'+f(picked)+' AED':'Проверить сокращение','model:'+field,'sliders',picked?'':'quiet');
}
function repeated(r){
 if(!canCut(r.id)||!r.tx||r.type!=='unbudgeted'&&r.type!=='outside')return null;
 const pool=new Map();
 r.tx.forEach((t,i)=>{
  const key=t.t.trim().replace(/\s+/g,' ').toLowerCase();
  if(!key||key==='без комментария')return;
  if(!pool.has(key))pool.set(key,{name:t.t,ids:[],value:0});
  const q=pool.get(key);q.ids.push(i);q.value+=t.v;
 });
 return [...pool.values()].filter(t=>t.ids.length>1).sort((a,b)=>b.value-a.value)[0]||null;
}
function similar(r){
 const g=repeated(r);
 if(!g)return '';
 const picked=g.ids.every(i=>marked.includes(i));
 return '<button class="rowbtn matched" aria-pressed="'+picked+'" data-a="repeat">'+sym(picked?'check':'plus',picked?'':'soft')+'<div class="copy"><b>'+escapeHtml(g.name)+'</b>'+label(many(g.ids.length,'платёж','платежа','платежей')+' с таким комментарием')+'</div><div class="rc"><strong class="gold">'+f(g.value)+'</strong>'+label(percent(pct(g.value,r.spent))+' статьи')+'</div></button>';
}
function ops(r){
 const sorted=r.tx.map((o,i)=>({...o,i})).sort((a,b)=>order==='date'?b.d-a.d:b.v-a.v);
 const ops=sorted.map(o=>{
  const selected=marked.includes(o.i);
  if(!canCut(r.id))return row('','doc',escapeHtml(o.t),o.d+' '+data().short,f(o.v));
  return '<button class="rowbtn" data-a="mark:'+o.i+'" aria-pressed="'+selected+'"><span class="sym '+(selected?'':'soft')+'">'+ic(selected?'check':'plus')+'</span><div class="copy"><b>'+escapeHtml(o.t)+'</b>'+label(o.d+' '+data().short)+'</div><div class="rc"><strong class="'+(selected?'gold':'')+'">'+f(o.v)+'</strong></div></button>';
 }).join('');
 return ops;
}
function article(){
 const r=get(field),b=data(),plan=r.plan,spent=r.spent,days=b.day,now=plan?plan*days/b.days:0,share=pct(spent,b.expenses);
 const a='<section class="hero pad article-top"><div class="pair">'+label(r.group?'Потрачено · '+r.group:'Потрачено')+label('AED')+'</div><div class="pair"><strong class="big" style="font-size:clamp(24px,7.1cqw,30px)">'+f(spent)+'</strong><span class="chip">'+(plan?percent(pct(spent,plan))+' плана':r.type==='outside'?'Вне плана':'Без плана')+'</span></div>'+
 (plan?bar(spent*100/plan,limits(r)?'bad':'gold')+'<div class="pair">'+label('План '+f(plan))+'<span class="sub '+(limits(r)?'bad':'gold')+'">'+status(r)+'</span></div>':'')+
 (share!=null?'<div class="line"></div><div class="equal">'+metric('От расходов',percent(share))+metric('От вала',percent(pct(spent,b.gross)))+'</div>':'')+'</section>';
 let extra='';
 if(noPlan(r))extra=shell(note(r.type==='unbudgeted'?'Перенос в другую статью не изменит прибыль.':'Статья не указана. Траты уже входят в расходы из РП.'));
 else if(r.type==='due')extra=shell(row('','cal',budgetLeft(r)>0?'Следующий платёж':'Дата платежа',r.due,budgetLeft(r)>0?f(budgetLeft(r)):'Оплачено'));
 else if(r.type==='single')extra=shell(note(!spent?'Платёж не отмечен. Остаток не считается экономией.':'Расчёт по полному лимиту месяца.'));
 else if(b.day<b.days)extra=shell(row('','cal','Равномерный темп',f(now)+' AED к '+b.day+' '+monthName(b.ym,'gen'),signed(spent-now),'отклонение',spent>now?'bad':'','soft'));
 const matches=similar(r);
 if(matches)extra+=shell(matches,'match-group');
 const tx=r.tx?.length?shell(topbar('Операции <span class="tally">'+r.tx.length+'</span>',selectBlock('order',[['sum','По сумме'],['date','По дате']],order))+'<div class="scroller" data-scroll="receipts">'+ops(r)+'</div><div class="disclosure" id="aptip">'+(!canCut(field)?b.range:marked.length?'Выбрано · '+marked.length:'Выберите траты для сценария')+'</div>','fill txbox'):shell(topbar('Операции','')+'<div class="bare">'+ic('doc')+'<b>'+(r.tx==null?'Нет расшифровки':'Операций нет')+'</b>'+label(b.range)+'</div>');
 return std(a+extra+tx+'<div class="article-cta">'+txSelection()+'</div>');
}

const trendRoute=()=>['trend','money','rpchange'].includes(route);
const tSeries=()=>db.series[periodMode],lastMonth=()=>tSeries().length-1;
const periodCaption=k=>tSeries()[k]?.range||'—';
const briefDate=k=>{
 const p=tSeries()[k];
 if(!p)return '—';
 return labelPeriod(p.ym,p.n,true)+(p.ym.slice(0,4)===tSeries()[selectedMonth].ym.slice(0,4)?'':' '+p.ym.slice(0,4));
};
const hasScope=scope=>db.series[scope].some(p=>!p.missing);
const lastValid=scope=>db.series[scope].reduce((a,p,i)=>p.missing?a:i,-1);
const firstVisible=()=>Math.max(0,selectedMonth-5);
const slotCount=()=>Math.min(6,tSeries().length);
const precise=n=>!Number.isFinite(n)?'—':String(Math.sign(n)*Math.round(Math.abs(n)*10)/10).replace('.',',').replace('-','−');
const impactText=n=>n==null?'—':Math.abs(n)<1e-9?'0 п. п.':ppfine(n);
const growthText=(v,b)=>{const n=growth(v,b);return n==null?'—':(n>=.05?'+':'')+precise(n)+'%'};
const tTone=n=>n<-1e-9?'bad':n>1e-9?'gold':'dim';
function tContext(){
 const list=tSeries(),k=selectedMonth,cur=list[k],old=list[k-1],match=bridge(old,cur);
 const drivers=(match?.drivers||[]).map(x=>{const [id,name,icon]=groups[x.i];return {...x,id,name,icon}}).sort((a,b)=>Math.abs(b.pp)-Math.abs(a.pp)||a.i-b.i);
 return {list,k,cur,old,delta:match?.delta??null,drivers,changed:drivers.filter(r=>r.pp),stable:drivers.filter(r=>!r.pp),valid:!!match,match};
}
function setTrendStart(){
 periodMode=db.scope;selectedMonth=db.index;firstMonth=firstVisible();showStable=false;expandedDriver='';
}
function historyVisible(){
 return db.series[periodMode].some((v,i)=>i!==selectedMonth&&!v.missing)||hasScope(periodMode==='days'?'full':'days');
}
function tHeader(){
 const sub=route==='trend'?periodCaption(selectedMonth):briefDate(selectedMonth-1)+' → '+briefDate(selectedMonth)+' '+tSeries()[selectedMonth].ym.slice(0,4);
 return '<header class="top trendhead"><button class="back" data-a="back" aria-label="Назад">'+ic('back')+'</button><div class="toptext"><h1>'+detailsName()+'</h1><div class="sub" id="tf-period">'+sub+'</div></div>'+
 (route==='trend'&&historyVisible()?'<div class="navarrows"><button data-a="tprev" aria-label="Предыдущий месяц" '+(selectedMonth===0?'disabled':'')+'>'+ic('back')+'</button><button data-a="tnext" aria-label="Следующий месяц" '+(selectedMonth===lastMonth()?'disabled':'')+'>'+ic('next')+'</button></div>':'')+'</header>';
}

function tTabs(){
 return '<div role="group" aria-label="Сравнивать периоды" class="tabs trperiod" style="--n:2;--pos:'+(periodMode==='days'?0:1)+'">'+['days','full'].map(x=>'<button data-a="scope:'+x+'" aria-pressed="'+(periodMode===x)+'" '+(!hasScope(x)?'disabled':'')+'>'+(x==='days'?(db.n===1?'1-е число':'1–'+db.n)+' каждого месяца':'Полные месяцы')+'</button>').join('')+'</div>';
}
function chartCoords(list,start){
 const data=list.slice(start,start+6).map(r=>r?.margin??null),values=data.filter(v=>v!=null);
 const lo=Math.floor(Math.min(...values,100)/2)*2,hi=Math.max(lo+6,Math.ceil(Math.max(...values,0)/2)*2);
 return data.map((v,i)=>({m:start+i,x:(i+.5)*360/data.length,y:v==null?110:111-81*(v-lo)/(hi-lo),v}));
}
// Кривая проходит через наблюдения и не выходит за значения соседних точек.
function chartShape(coords,key){
 let line='',area='',segment=[];
 const finish=()=>{
  if(segment.length>1){
   const slope=i=>(segment[i+1].y-segment[i].y)/(segment[i+1].x-segment[i].x);
   const t=segment.map((p,i)=>{if(!i)return slope(i);if(i===segment.length-1)return slope(i-1);const x=slope(i-1),y=slope(i);return x*y>0?2*x*y/(x+y):0});
   let d='M'+segment[0].x+' '+segment[0].y;
   for(let i=1;i<segment.length;i++){
    const p=segment[i-1],q=segment[i];d+='C'+(p.x+(q.x-p.x)/3)+' '+(p.y+t[i-1]*(q.x-p.x)/3)+' '+(q.x-(q.x-p.x)/3)+' '+(q.y-t[i]*(q.x-p.x)/3)+' '+q.x+' '+q.y;
   }
   line+=d;area+=d+'L'+segment[segment.length-1].x+' 130L'+segment[0].x+' 130Z';
  }
  segment=[];
 };
 coords.forEach(p=>{if(p.v==null)finish();else segment.push(p)});finish();
 const bg='<defs><linearGradient id="'+key+'" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0%" stop-color="#eac88a" stop-opacity=".22"/><stop offset="100%" stop-color="#eac88a" stop-opacity=".008"/></linearGradient></defs>';
 return bg+'<path d="'+area+'" fill="url(#'+key+')"/><path class="curve-line" pathLength="1" d="'+line+'" stroke="var(--apgold)" stroke-width="2.15" stroke-linecap="round" fill="none"/>';
}

function spark(){
 const points=chartCoords(db.series[db.scope].slice(0,db.index+1),Math.max(0,db.index-5));
 if(!points.some((p,i)=>p.v!=null&&points[i-1]?.v!=null))return '';
 return '<svg class="spark" viewBox="20 15 320 115" preserveAspectRatio="none" aria-hidden="true">'+chartShape(points,'apmini19')+'</svg>';
}
function monthChart(c){
 const coords=chartCoords(c.list,firstMonth);
 return '<div class="trace" role="group" aria-label="Рентабельность по месяцам" style="--slots:'+coords.length+'"><div class="trace-grid" aria-hidden="true"><i></i><i></i><i></i></div>'+
 '<svg viewBox="0 0 360 130" preserveAspectRatio="none" aria-hidden="true">'+chartShape(coords,'apcurve19')+'</svg>'+
 '<div class="trace-points">'+coords.map(p=>'<button data-a="point:'+p.m+'" class="cursor-interaction" aria-label="'+periodCaption(p.m)+', '+(p.v==null?'Нет данных':precise(p.v)+'%')+'" aria-pressed="'+(p.m===c.k)+'" style="--point:'+(p.y/130*100)+'%">'+
 (p.v==null?'':'<span class="stem"></span><span class="circle"></span>')+'<strong class="'+(Math.abs(p.v)>99?'wide':'')+'">'+(p.v==null?'—':precise(p.v)+'%')+'</strong><span class="xmonth">'+monthName(c.list[p.m].ym,'short')+'</span></button>').join('')+
 '</div></div>';
}
function topline(c){
 const {old,cur,delta,k,valid}=c;
 return '<div class="t-level"><strong class="t-main'+(cur.margin<0?' bad':'')+'">'+(cur.margin==null?'—':precise(cur.margin)+'%')+'</strong>'+
 (valid?'<span class="delta-chip '+tTone(delta)+'">'+impactText(delta)+'</span><span class="t-prior">'+precise(old.margin)+'% · '+briefDate(k-1)+'</span>':label('Нет сравнения'))+'</div>';
}
function moneyStrip(c){
 return [['gross','Вал'],['expenses','Расходы'],['profit','Чистая прибыль']].map(([key,title])=>{
  const n=c.cur[key],o=c.old?.[key];
  return '<div>'+label(title)+'<strong>'+f(n)+'</strong><span class="tgrowth">'+growthText(n,o)+'</span></div>';
 }).join('');
}

function detailAction(r){
 const c=tContext();
 if(r.id==='fund'&&c.cur.rp&&c.old?.rp)return goTo('По статьям РП','rpchange');
 if(!isCurrent())return '';
 return goTo(({base:'Разобрать закупку',drivers:'Расходы водителей',tips:'Чай и чаевые',deposit:'Депозиты',fund:'Расходы из РП'})[r.id],'account:'+r.id);
}
function driverDetails(r){
 const neutral=Math.abs(r.effect)<.5*U;
 return '<div class="trdetails"><div class="tpad">'+pair('Расходы · '+briefDate(selectedMonth-1),f(r.a))+pair('Расходы · '+briefDate(selectedMonth),f(r.b))+
 pair('При прежней доле в вале',f(r.expected))+pair(neutral?'Разница, AED':r.effect<0?'Сверх прежней доли, AED':'Ниже прежней доли, AED',f(Math.round(Math.abs(r.effect))),tTone(r.pp),true)+'</div>'+detailAction(r)+'</div>';
}
function causeRow(r,scale){
 const opened=expandedDriver===r.id,active=r.pp!==0;
 return '<section class="cause '+(opened?'opened':'')+'" data-cause="'+r.id+'"><button class="cursor-interaction rowbtn" data-a="expandcause:'+r.id+'" aria-expanded="'+opened+'">'+sym(r.icon,active?'':'soft')+
 '<div class="copy"><b>'+r.name+'</b>'+label(precise(r.p)+'% → '+precise(r.q)+'% вала')+'</div><div class="rc"><strong class="'+tTone(r.pp)+'">'+impactText(r.pp)+'</strong>'+
 (active?'<span class="impact-bar '+tTone(r.pp)+'"><i style="width:'+Math.min(100,100*Math.abs(r.pp)/scale)+'%"></i></span>':'')+'</div>'+ic('down','chev')+'</button>'+
 '<div class="fold" '+(opened?'':'inert')+'><div>'+driverDetails(r)+'</div></div></section>';
}
function causes(c){
 const {delta,changed,stable,k}=c,scale=Math.max(.001,...changed.map(x=>Math.abs(x.pp)));
 const title=delta<0?'Почему снизилась':delta>0?'Почему выросла':'Что изменилось';
 const h=topbar(title,c.old?monthName(c.old.ym,'short')+' → '+monthName(c.cur.ym,'short'):'');
 if(c.valid&&!c.drivers.length)return h+missing('Нет разбивки по группам');
 if(!c.valid)return h+'<div class="bare grow">'+label('Для сравнения нужны два месяца с валом')+'</div>';
 return h+'<div class="scroller" data-scroll="reasons"><div class="reasonlist">'+changed.map(r=>causeRow(r,scale)).join('')+
 (stable.length?'<button class="quietcauses cursor-interaction" data-a="unchanged" aria-expanded="'+showStable+'">'+label('Без изменений · '+stable.length)+ic('down')+'</button><div class="fold stablefold '+(showStable?'open':'')+'" '+(showStable?'':'inert')+'><div>'+stable.map(r=>causeRow(r,scale)).join('')+'</div></div>':'')+'</div></div>';
}

function trend(){
 if(!historyVisible())return noData('Нет помесячной истории');
 const c=tContext();
 return '<div class="contents trends" data-scroll="page">'+tTabs()+
 '<section class="hero tchart"><div id="tread">'+topline(c)+'</div><div id="tchart">'+monthChart(c)+'</div><div class="tstrip" '+(expandedDriver||showStable?'inert':'')+'><div><button class="tmetrics" data-a="money" aria-label="Сравнить вал, расходы и прибыль в AED">'+moneyStrip(c)+'</button></div></div></section>'+
 '<section class="sheet fill why">'+causes(c)+'</section>'+moneyButton(c)+'</div>';
}
function money(){
 const c=tContext(),{k,cur,old,delta}=c;
 const line=(n,a,b)=>'<div class="tmoney-row"><div>'+n+'</div><strong class="dim">'+f(a)+'</strong><div><strong>'+f(b)+'</strong><span class="sub">'+signed(b-a)+'</span></div></div>';
 const head=topbar('Суммы, AED','')+'<div class="tmoney-row tlabels"><div></div><div>'+briefDate(k-1)+'</div><div>'+briefDate(k)+'</div></div>';
 const rows=[['Вал','gross'],['Расходы','expenses'],['Чистая прибыль','profit']].map(([title,key])=>line(title,old[key],cur[key])).join('');

 const total=c.match?.prior;
 return std(shell(head+rows)+(cur.costs&&old.costs?shell(topbar('Изменение расходов','AED')+'<div class="tmoney-row tlabels"><div></div><div>'+briefDate(k-1)+'</div><div>'+briefDate(k)+'</div></div>'+groups.map((g,i)=>line(g[1],old.costs[i],cur.costs[i])).join('')):'')+
 (c.valid?shell(topbar('При том же вале','AED')+'<div class="pad">'+pair('Прибыль при прежних '+precise(old.margin)+'%',f(total))+pair('Фактическая прибыль',f(cur.profit))+pair('Эффект изменения долей',signed(c.match.effect),tTone(delta),true)+'</div>'):'')+
 (isCurrent()?cta('Рассчитать сценарий'):''));
}
function moneyButton(c){
 const enabled=c.old&&!c.old.missing&&!c.cur.missing;
 return '<button class="action quiet" data-a="money" '+(enabled?'':'disabled')+'>'+ic('compare')+'Сравнить суммы в AED</button>';
}
function rpAttribution(){
 const c=tContext(),lines=fundBridge(c.old,c.cur);
 if(!lines)return noData('Нет сверенной разбивки РП');
 const fund=c.drivers.find(r=>r.id==='fund');
 const impact=v=>v===0?'0':(v<0?'−':'+')+(Math.abs(v)<.005?'&lt; 0,01':String(Math.round(Math.abs(v)*100)/100).replace('.',','));
 return std('<section class="hero pad">'+pair('Влияние расходов из РП',impactText(fund.pp),tTone(fund.pp))+'<div class="line"></div><div class="equal">'+metric(briefDate(c.k-1)+' · AED',f(fund.a))+metric(briefDate(c.k)+' · AED',f(fund.b))+'</div></section>'+
 shell(topbar('По статьям','Влияние, п. п.')+lines.map(r=>row(isCurrent()&&r.id?'article:'+r.id:'',r.icon,r.name,f(r.a)+' → '+f(r.b)+' AED',impact(r.pp),'',tTone(r.pp))).join('')+note('Вклад рассчитан по доле каждой статьи в вале. Итог учитывает значения до округления.')));
}
function syncMoney(c){
 const off=!c.old||c.old.missing||!!c.cur.missing;
 $('.tmetrics').disabled=off;$('[data-a="money"].action').disabled=off;
}
function showPoint(n,reset=false){
 if(route!=='trend'||n<0||n>lastMonth()||(!reset&&n===selectedMonth))return;
 const k=selectedMonth,oldFirst=firstMonth,dir=n>=k?1:-1;
 selectedMonth=n;
 
 if(reset)firstMonth=firstVisible();
 else firstMonth=clamp(firstMonth,Math.max(0,n-5),Math.max(0,Math.min(n,lastMonth()-5)));
 const c=tContext();expandedDriver='';showStable=false;
 $('#tf-period').textContent=periodCaption(n);
 $('[data-a="tprev"]').disabled=n===0;$('[data-a="tnext"]').disabled=n===lastMonth();
 const updateChart=reset||oldFirst!==firstMonth;
 if(updateChart){
  $('#tchart').innerHTML=monthChart(c);
  play($('#tchart'),[{opacity:.4,transform:'translateX('+dir*6+'px)'},{opacity:1,transform:'none'}],215);
 }else for(const btn of $$('.trace-points button'))btn.setAttribute('aria-pressed',String(btn.dataset.a==='point:'+n));
 $('#tread').innerHTML=topline(c);$('.tmetrics').innerHTML=moneyStrip(c);syncMoney(c);
 clearScrollers();$('.why').innerHTML=causes(c);$('.tstrip').inert=false;wireScrollers();
 for(const b of $$('.why button'))b.classList.add('cursor-interaction');
 play($('.t-level'),[{opacity:.6,transform:'translateY('+dir*3+'px)'},{opacity:1,transform:'none'}],180);
 for(const el of $$('.why .reasonlist>.cause'))play(el,[{opacity:.5,transform:'translateY(4px)'},{opacity:1,transform:'none'}],230);
 ann.textContent=periodCaption(n)+' · '+(c.cur.margin==null?'—':precise(c.cur.margin)+'%')+' · '+impactText(c.delta);
}

function changeScope(v){
 if(periodMode===v||!hasScope(v)||route!=='trend')return;
 const end=selectedMonth===lastValid(periodMode);periodMode=v;
 const pick=end?lastValid(v):Math.min(selectedMonth,lastValid(v));
 const options=$('.trperiod');
 options.style.setProperty('--pos',v==='days'?0:1);
 for(const b of options.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.a==='scope:'+v));
 showPoint(pick,true);
}
function fitInList(el){
 const list=$('[data-scroll="reasons"]');if(!list||!el||!el.isConnected)return;
 const a=el.getBoundingClientRect(),b=list.getBoundingClientRect();
 const dy=a.height>b.height||a.top<b.top?a.top-b.top:Math.max(0,a.bottom-b.bottom);
 if(Math.abs(dy)>.5)list.scrollTo({top:Math.max(0,list.scrollTop+dy),behavior:reduced()?'instant':'smooth'});
}
function revealItems(btn,wrapper,open,what){
 btn.setAttribute('aria-expanded',String(open));wrapper.inert=!open;
 const run=()=>{if(open&&wrapper.isConnected&&!wrapper.inert)fitInList(what)};
 afterFold(wrapper,run);
}
function revealCause(id){
 expandedDriver=expandedDriver===id?'':id;$('.tstrip').inert=!!expandedDriver||showStable;
 for(const parent of $$('.cause')){
  const open=parent.dataset.cause===expandedDriver;
  if(parent.classList.contains('opened')===open)continue;
  parent.classList.toggle('opened',open);
  revealItems(parent.querySelector('button'),parent.querySelector('.fold'),open,parent);
 }
}
function revealFlat(){
 showStable=!showStable;$('.tstrip').inert=!!expandedDriver||showStable;
 if(!showStable&&$('.stablefold .opened'))revealCause(expandedDriver);
 const btn=$('.quietcauses'),fold=$('.stablefold');
 fold.classList.toggle('open',showStable);revealItems(btn,fold,showStable,fold.querySelector('.cause'));
}
let tracePointer=null;
function afterFold(el,run){
 if(reduced()){requestAnimationFrame(run);return}
 let timer=0;
 const finish=e=>{
  if(e&&(e.target!==el||e.propertyName!=='grid-template-rows'))return;
  clearTimeout(timer);el.removeEventListener('transitionend',finish);
  if(!signal.aborted&&el.isConnected)run();
 };
 timer=setTimeout(finish,385);el.addEventListener('transitionend',finish);
}
root.addEventListener('pointerdown',e=>{
 const host=e.target.closest('.trace-points');if(!host||!e.isPrimary||e.button!==0)return;
 const rect=host.getBoundingClientRect();tracePointer={id:e.pointerId,x:e.clientX,y:e.clientY,host,rect,moved:false};
});
root.addEventListener('pointermove',e=>{
 const d=tracePointer;if(!d||e.pointerId!==d.id||!d.host.isConnected)return;
 const dx=Math.abs(e.clientX-d.x),dy=Math.abs(e.clientY-d.y);
 if(!d.moved){
  if(dy>6&&dy>dx){tracePointer=null;return}
  if(dx<6)return;
  d.moved=true;d.host.setPointerCapture(e.pointerId);
 }
 const col=clamp(Math.floor(slotCount()*(e.clientX-d.rect.left)/d.rect.width),0,slotCount()-1);
 showPoint(firstMonth+col);
});
function endTrace(e){
 if(!tracePointer||tracePointer.id!==e.pointerId)return;
 tracePointer=null;
}
root.addEventListener('pointerup',endTrace);
root.addEventListener('pointercancel',endTrace);
root.addEventListener('keydown',e=>{
 if(!e.target.closest('.trace')||!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return;
 e.preventDefault();const n=e.key==='Home'?0:e.key==='End'?lastMonth():clamp(Number(e.target.dataset.a.split(':')[1])+(e.key==='ArrowLeft'?-1:1),0,lastMonth());
 showPoint(n);$('[data-a="point:'+n+'"]').focus({preventScroll:true});
});
function range(k,v,max,text){
 const p=100*v/max;
 return '<div class="slider"><button data-a="less:'+k+'" aria-label="Уменьшить · '+text+'">'+ic('minus')+'</button><input aria-label="'+text+'" data-range="'+k+'" type="range" min="0" max="'+max+'" step="'+(k==='goal'?1:U)+'" value="'+v+'" style="--fill:'+p+'%"><button data-a="more:'+k+'" aria-label="Увеличить · '+text+'">'+ic('plus')+'</button></div>';
}

function result(){
 const b=data(),p=project(b,leaves(),cuts,goal,U),saved=p.saved,target=p.need,diff=p.left;
 const margin=grossMargin(b),newMargin=p.margin,pctOut=projectedText(p,goal);
 const budget=p.cap;
 const targetText=diff>0?(diff>budget-saved?'Сверх доступных статей':'До цели сократить'):'Цель достигнута';
 return '<div class="pair">'+label('При том же вале · '+f(b.gross)+' AED')+'<span class="chip">Сценарий</span></div>'+
 '<div class="eqn"><div>'+label('Сейчас')+'<div><strong class="'+(margin<0?'bad':'')+'">'+percent(margin)+'</strong></div></div>'+ic('arr')+'<div style="text-align:right">'+label('Если сократить расходы')+'<div><strong class="'+(newMargin<0?'bad':'gold')+'">'+pctOut+'</strong></div></div></div>'+
 '<div class="pair">'+label('Чистая прибыль')+'<div class="inline"><strong class="dim">'+f(b.profit)+'</strong>'+ic('arr')+'<strong class="gold">'+f(b.profit+saved)+'</strong></div></div>'+
 '<div class="result-line">'+label('Сокращение')+'<strong>'+f(saved)+' AED</strong></div>'+
 (b.gross>0?bar(target>0?100*saved/target:100)+'<div class="result-line">'+label(targetText)+'<strong class="gold">'+(diff>0?f(diff>budget-saved?target-budget:diff)+' AED':ic('check'))+'</strong></div>':'<div class="note">При нулевом вале процент не рассчитывается.</div>');
}
function singleCut(el){
 const current=cuts[el.id]||0,open=el.id===activeCut;
 return '<section class="cut '+(open?'on':'')+'" data-cut="'+el.id+'"><button class="rowbtn" data-a="fold:'+el.id+'" aria-expanded="'+open+'">'+sym(el.icon,current?'':'soft')+'<div class="copy"><b>'+el.name+'</b>'+label('Расход '+f(el.max))+'</div><div class="rc"><strong data-amt="'+el.id+'" class="'+(current?'gold':'dim')+'">'+(current?f(-current):'0')+'</strong></div>'+next+'</button>'+
 '<div class="fold" '+(open?'':'inert')+'><div><div class="inside">'+range(el.id,current,el.max,'Сократить · '+el.name)+'<div class="pair"><span class="sub" data-percent="'+el.id+'">На '+percent(pct(current,el.max))+'</span><label class="amount" style="width:62%;padding-block:7px"><input type="text" inputmode="numeric" maxlength="16" value="'+f(current)+'" data-amount="'+el.id+'" aria-label="Сокращение в AED · '+el.name+'"><span class="sub">AED</span></label></div><div class="result-line">'+label('Новый расход')+'<span class="sub ink" data-new="'+el.id+'">'+f(el.max-current)+' AED</span></div></div></div></div></section>';
}

function defaultGoal(){
 const b=data();return clamp(baseMargin(b)??((grossMargin(b)??0)+5),0,100);
}
function model(){
 const b=data();
 const arr=leaves().sort((a,b)=>b.max-a.max);
 arr.sort((a,b)=>Number(b.id===activeCut)-Number(a.id===activeCut)||Number(!!cuts[b.id])-Number(!!cuts[a.id]));
 return std('<section class="hero pad stickyresult"><div id="apresult" aria-live="polite">'+result()+'</div>'+(b.gross>0?'<div class="line"></div><div class="result-line"><b>Цель по рентабельности</b><strong id="apgoal" class="gold">'+percent(goal)+'</strong></div>'+range('goal',goal,100,'Цель по рентабельности'):'')+'</section>'+
 shell(topbar('Что сократить','<button class="mutebtn" data-a="reset" '+(!totalCut()&&goal===defaultGoal()?'disabled':'')+'>Сбросить</button>')+'<div class="scroller" data-scroll="cuts">'+arr.map(singleCut).join('')+'</div>','fill')+'<div class="sub" style="text-align:center">Расчёт в AED · Бюджет не изменится</div>'+code('К анализу','overview','check','quiet'),'scenario');
}

function detailsName(){
 return ({trend:'Рентабельность',money:'Сравнение',rpchange:'Расходы из РП',main:'Анализ',balance:'Осталось',article:get(field)?.name,account:groups.find(g=>g[0]===field)?.[1],compare:'Сравнение',profit:'Чистая прибыль',model:'Сценарий'})[route]||'Анализ';
}
function header(){
 if(trendRoute())return tHeader();
 const b=data();
 return '<header class="top"><button class="back" data-a="back" aria-label="Назад">'+ic('back')+'</button>'+
 '<div class="toptext"><h1>'+detailsName()+'</h1><div class="sub">'+b.range+'</div></div>'+(route==='main'?'<div class="navarrows"><button data-a="prev" aria-label="Предыдущий месяц" '+(api.minMonth&&b.ym<=api.minMonth?'disabled':'')+'>'+ic('back')+'</button><button data-a="next" aria-label="Следующий месяц" '+(b.ym>=db.today?'disabled':'')+'>'+ic('next')+'</button></div>':'')+'</header>';
}
function play(el,frames,ms=340,delay=0){
 if(reduced()||!el?.animate)return;
 el._enter?.cancel();el._enter=el.animate(frames,{duration:ms,delay,easing:'cubic-bezier(.22,.78,.22,1)',fill:'backwards'});
}
function cascade(){
 const list=$$('.lower .rows>.rowbtn,.receipts>.rowbtn,.scenario .cut,.txbox .rowbtn,.contents>.sheet:not(.fill)');
 list.slice(0,9).forEach((el,i)=>play(el,[{opacity:.04,transform:'translateY(7px)'},{opacity:1,transform:'none'}],260,Math.min(6,i)*26));
}
function pos(){
 const r={};
 for(const el of $$('[data-scroll]'))r[el.dataset.scroll]=el.scrollTop;
 return r;
}
function rePos(obj={}){
 for(const el of $$('[data-scroll]'))el.scrollTop=Number(obj[el.dataset.scroll])||0;
}

function render(dir=0,restore={}){
 scrollVersion++;
 const create={trend,money,rpchange:rpAttribution,main,article,account,compare:comparison,model,profit,balance}[route]||main;
 clearScrollers();view.innerHTML='<div class="scene">'+header()+create()+'</div>';
 if(route==='trend'&&$('.tmetrics'))syncMoney(tContext());
 if(dir)play($('.scene'),[{transform:'translateX('+dir*32+'px)',opacity:.3},{transform:'none',opacity:1}],305);
 wireScrollers();cascade();rePos(restore);
 const h=$('h1');if(h){h.tabIndex=-1;if(dir>0)h.focus({preventScroll:true})}
 ann.textContent=detailsName()+' · '+(trendRoute()?periodCaption(selectedMonth):data().range);
}
function wireScrollers(){
 for(const el of $$('.scroller')){
  if(el.parentElement.classList.contains('railbox'))continue;
  const wrap=document.createElement('div'),thumb=document.createElement('i'),shade=document.createElement('i');
  wrap.className='railbox';thumb.className='rail';shade.className='shade';
  thumb.setAttribute('aria-hidden','true');shade.setAttribute('aria-hidden','true');
  el.before(wrap);wrap.append(el,shade,thumb);
  const adjust=()=>{
   const h=el.clientHeight,all=el.scrollHeight,over=all-h,pos=el.scrollTop;
   thumb.hidden=over<=1;shade.hidden=over-pos<=2;
   if(over<=1)return;
   const len=Math.max(18,(h-10)*h/all);thumb.style.height=len+'px';
   thumb.style.transform='translateY('+(5+(h-10-len)*clamp(pos/over,0,1))+'px)';
  };
  el.addEventListener('scroll',adjust,{passive:true});
  if(window.ResizeObserver){
   const observer=new ResizeObserver(adjust);
   el._rebind=()=>{observer.disconnect();observer.observe(el);for(const row of el.children)observer.observe(row);adjust()};el._rebind();
   el._stop=()=>observer.disconnect();
  }
  adjust();
 }
}
function clearScrollers(){for(const el of $$('.scroller'))el._stop?.()}
function saveView(){return {route,field,mode,filter,focus:document.activeElement?.dataset?.a,marked:[...marked],scroll:pos()}}
function go(where,id=''){
 hist.push(saveView());
 route=where;field=id;marked=[];render(1);
}

function back(){
 if(signal.aborted)return;
 if(loading||!db){flight?.abort();api.onBack(lastGood||api.month);return}
 const prev=hist.pop();
 if(!prev){api.onBack(data().ym);return}
 route=prev.route;field=prev.field||'';mode=prev.mode;filter=prev.filter;marked=prev.marked;
 render(-1,prev.scroll);
 const target=$$('button[data-a]:not([inert] button)').find(el=>el.dataset.a===prev.focus);
 (target||$('h1'))?.focus({preventScroll:true});
}
function defaults(){
 hist=[];route='main';field='';marked=[];filter='all';order='sum';activeCut='';cuts={};positions={};mode='focus';
 goal=defaultGoal();
}
function updatePanel(destination,restore=true){
 const w=$('.lower'),p=$('.tabs'),d=['focus','cost','plan'].indexOf(destination),old=['focus','cost','plan'].indexOf(mode);
 if(!w||!p)return;
 if(restore)positions[mode]=pos();
 mode=destination;p.style.setProperty('--pos',d);
 for(const el of p.querySelectorAll('button'))el.setAttribute('aria-pressed',String(el.dataset.a==='tab:'+mode));
 clearScrollers();w.dataset.mode=mode;w.innerHTML=panel();wireScrollers();
 for(const el of w.querySelectorAll('button,select'))el.classList.add('cursor-interaction');
 if(restore)rePos(positions[mode]);
 play(w,[{opacity:.4,transform:'translateX('+(d-old)*7+'px)'},{opacity:1,transform:'none'}],260);
 cascade();ann.textContent=$('.lower h2')?.textContent||'';
}
function openScenario(id){
 if(id&&maxCut(id)){
  activeCut=id;
  if(marked.length&&get(id)?.tx)cuts[id]=sum(marked.map(i=>get(id).tx[i].v));
 }else activeCut=Object.keys(cuts).find(k=>cuts[k])||leaves().sort((a,b)=>b.max-a.max)[0]?.id||'';
 go('model');
}
function numberValue(el){
 const v=el.value.replace(/[\s\u202F]/g,'');
 return /^\d{1,12}$/.test(v)?Number(v)*U:null;
}
function refreshScenario(id,n,typing=false){
 const max=id==='goal'?100:maxCut(id);
 n=clamp(Math.round(n)||0,0,max);
 if(id==='goal'){goal=n;$('#apgoal').textContent=percent(goal)}
 else{
  if(n)cuts[id]=n;else delete cuts[id];
  const label=$('[data-amt="'+id+'"]');label.textContent=f(-n);label.className=n?'gold':'dim';
  const fld=$('[data-amount="'+id+'"]');
  if(!typing)fld.value=f(n);
  $('[data-percent="'+id+'"]').textContent='На '+percent(pct(n,max));
  $('[data-new="'+id+'"]').textContent=f(max-n)+' AED';
 }
 const el=$('[data-range="'+id+'"]');
 el.value=n;el.style.setProperty('--fill',(100*n/max)+'%');
 $('#apresult').innerHTML=result();
 $('[data-a="reset"]').disabled=totalCut()===0&&goal===defaultGoal();
}
function fold(id){
 const container=$('[data-scroll="cuts"]'),el=$('[data-cut="'+id+'"]');
 if(!el)return;
 const prev=activeCut;activeCut=prev===id?'':id;
 const offset=el.getBoundingClientRect().top-container.getBoundingClientRect().top+container.scrollTop;
 const before=$('[data-cut="'+prev+'"]');
 const lost=before&&before!==el&&before.offsetTop<el.offsetTop?before.querySelector('.fold').offsetHeight:0;
 for(const x of $$('.cut')){
  const show=x.dataset.cut===activeCut;x.classList.toggle('on',show);
  x.querySelector('button').setAttribute('aria-expanded',String(show));
  x.querySelector('.fold').inert=!show;
 }
 const token=++scrollVersion;
 const keep=()=>{if(token!==scrollVersion||!activeCut||!el.isConnected)return;
  const a=el.getBoundingClientRect(),b=container.getBoundingClientRect();
  if(a.bottom>b.bottom+1||a.top<b.top-1)container.scrollTo({top:container.scrollTop+a.top-b.top,behavior:reduced()?'instant':'smooth'});
 };
 if(activeCut){
  container.scrollTo({top:Math.max(0,offset-lost),behavior:reduced()?'instant':'smooth'});
  afterFold(el.querySelector('.fold'),keep);
 }
}

function changeMonth(step){
 if(route!=='main'||loading||!db)return;
 const ym=key(ordinal(getKey())-step);
 if(ym>db.today||(api.minMonth&&ym<api.minMonth))return;
 load(ym,step>0?-1:1);
}
function choose(which){
 const [a,id]=which.split(':');
 if(a==='back'){back();return}
 if(a==='retry'){load(requested);return}
 if(!db||loading)return;
 if(a==='trend'){setTrendStart();go('trend')}
 else if(a==='point')showPoint(Number(id));
 else if(a==='scope')changeScope(id);
 else if(a==='tprev'||a==='tnext')showPoint(selectedMonth+(a==='tprev'?-1:1));
 else if(a==='expandcause')revealCause(id);
 else if(a==='unchanged')revealFlat();
 else if(a==='tab'){if(mode!==id)updatePanel(id)}

 else if(a==='overview'){const last=hist.find(h=>h.route==='main');route='main';field='';marked=[];hist=[];render(-1,last?.scroll)}
 else if(a==='prev'||a==='next')changeMonth(a==='prev'?1:-1);
 else if(a==='model')openScenario(id);
 else if(a==='within'){cuts[id]=Math.max(0,-budgetLeft(get(id)));openScenario(id)}
 else if(a==='benchmark'){
  const b=data(),i=groups.findIndex(g=>g[0]===id);
  cuts[id]=clamp(Math.round((b.costs[i]-b.prev.costs[i]*b.gross/b.prev.gross)/U)*U,0,maxCut(id));
  openScenario(id);
 }
 else if(a==='fold')fold(id);
 else if(a==='less'||a==='more'){
  const current=id==='goal'?goal:cuts[id]||0,step=id==='goal'?1:maxCut(id)>20000*U?500*U:100*U;
  refreshScenario(id,current+(a==='less'?-step:step));
 }else if(a==='reset'){
  for(const k of Object.keys(cuts))refreshScenario(k,0);
  if(data().gross)refreshScenario('goal',defaultGoal());
  for(const h of hist)h.marked=[];
 }else if(a==='mark'||a==='repeat'){
  const r=get(field),ids=a==='repeat'?repeated(r)?.ids:[Number(id)];
  if(!ids?.length)return;
  const off=ids.every(i=>marked.includes(i));
  marked=off?marked.filter(i=>!ids.includes(i)):[...new Set([...marked,...ids])];
  const sync=(el,on,hot)=>{
   if(!el||el.getAttribute('aria-pressed')===String(on))return;
   el.setAttribute('aria-pressed',String(on));
   el.querySelector('.sym').outerHTML=sym(on?'check':'plus',on?'':'soft');
   if(!hot)el.querySelector('strong').className=on?'gold':'';
   play(el.querySelector('.sym'),[{transform:'scale(.78)'},{transform:'none'}],215);
  };
  for(const i of ids)sync($('[data-a="mark:'+i+'"]'),!off,false);
  const combo=repeated(r);
  if(combo)sync($('[data-a="repeat"]'),combo.ids.every(i=>marked.includes(i)),true);
  $('#aptip').textContent=marked.length?'Выбрано · '+marked.length:'Выберите траты для сценария';
  $('.article-cta').innerHTML=txSelection();ann.textContent=$('.article-cta').textContent;

 }else if(pages.includes(a))go(a,id||'');
}
root.addEventListener('click',e=>{const el=e.target.closest('button[data-a]');if(el&&!el.disabled)choose(el.dataset.a)});
root.addEventListener('input',e=>{
 const t=e.target;
 if(t.dataset.range)refreshScenario(t.dataset.range,t.valueAsNumber);
 if(t.dataset.amount){const n=numberValue(t);if(n==null&&t.value.trim())t.value=f(cuts[t.dataset.amount]||0);else{refreshScenario(t.dataset.amount,n||0,true);if(n>maxCut(t.dataset.amount))t.value=f(maxCut(t.dataset.amount))}}

});
root.addEventListener('change',e=>{
 const t=e.target;
 if(t.dataset.change==='filter'){filter=t.value;updatePanel('plan',false)}
 if(t.dataset.change==='order'){order=t.value;const list=$('[data-scroll="receipts"]');list.innerHTML=ops(get(field));list.scrollTop=0;list._rebind?.();cascade()}
 if(t.dataset.amount)t.value=f(cuts[t.dataset.amount]||0);

});
root.addEventListener('focusin',e=>{
 const t=e.target;if(t.matches('input[type=text]')){t.select();requestAnimationFrame(()=>t.isConnected&&t.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'}))}
});
root.addEventListener('keydown',e=>{if(e.key==='Escape'){e.preventDefault();back();}if(e.key==='Enter'&&e.target.matches('input[type=text]')){e.preventDefault();e.target.blur()}});
let gesture=null;
root.addEventListener('touchstart',e=>{
 if(route!=='main'||loading||!db||e.touches.length!==1||!e.target.closest('.hero,.top'))return;
 const t=e.touches[0];gesture=[t.clientX,t.clientY];
},{passive:true});
root.addEventListener('touchend',e=>{
 if(!gesture)return;const t=e.changedTouches[0],dx=t.clientX-gesture[0],dy=t.clientY-gesture[1];gesture=null;
 if(Math.abs(dx)>55&&Math.abs(dx)>2*Math.abs(dy)){changeMonth(dx>0?1:-1);}
},{passive:true});
root.addEventListener('touchcancel',()=>{gesture=null});

let lastGood=null;
function waiting(failed){
 clearScrollers();
 const title='<header class="top"><button class="back" data-a="back" aria-label="Назад">'+ic('back')+'</button><div class="toptext"><h1>Анализ</h1>'+label(labelPeriod(requested))+'</div></header>';
 const body=failed?'<div class="contents centered">'+shell('<div class="bare">'+ic('reset')+'<b>Не удалось загрузить</b>'+label('Проверьте подключение и повторите попытку.')+code('Попробовать ещё раз','retry')+'</div>')+'</div>':
 '<div class="contents loading" inert aria-busy="true"><div class="hero"><div class="hero-main"><div class="skeleton"></div><div class="skeleton"></div></div><div class="hero-foot"><div class="skeleton"></div></div></div><div class="tabs"></div>'+shell('<div class="titlebar"><div class="skeleton"></div></div>'+('<div class="rowbtn"><div class="skeleton"></div></div>').repeat(6),'fill')+'<div class="action quiet"></div></div>';
 view.innerHTML='<div class="scene">'+title+body+'</div>';
 ann.textContent=failed?'Не удалось загрузить':'Загрузка';
}
async function load(ym,dir=0){
 if(signal.aborted)return;
 ordinal(ym);flight?.abort();const controller=flight=new AbortController();
 requested=ym;loading=true;tracePointer=null;gesture=null;scrollVersion++;
 const keep=mode;
 waiting(false);
 try{
  const raw=await api.read({month:ym,signal:controller.signal});
  if(controller.signal.aborted||signal.aborted)return;
  if(raw.month!==ym)throw new RangeError('Чужой период');
  db=build(raw);
  for(const a of [db.series.days,db.series.full])for(const p of a)for(const r of p.rows||[]){
   r.name=safeName(r.name);r.group=safeName(r.group);r.due=safeName(r.due);
   r.icon=typeof r.icon==='string'&&Object.hasOwn(paths,r.icon)?r.icon:'other';
  }
  loading=false;defaults();mode=keep;setTrendStart();render(dir);lastGood=ym;
 }catch(err){
  if(signal.aborted||controller.signal.aborted)return;
  db=null;loading=false;waiting(true);api.onError?.(err);
 }
}
function fit(){
 if(signal.aborted||fitFrame)return;
 fitFrame=requestAnimationFrame(()=>{
  fitFrame=0;if(signal.aborted)return;
  const box=host.getBoundingClientRect(),v=window.visualViewport,top=v?.offsetTop||0;
  const h=Math.max(1,Math.floor(Math.min(box.bottom,top+(v?.height||innerHeight))-Math.max(top,box.top)));
  root.style.setProperty('--room',h+'px');root.style.setProperty('--pan',Math.max(0,top-box.top)+'px');
  root.toggleAttribute('data-small',h<765);root.toggleAttribute('data-mini',h<645);
  const a=document.activeElement;
  if(a?.matches('input[type=text]')&&root.contains(a))requestAnimationFrame(()=>{
   if(!signal.aborted&&a===document.activeElement)a.scrollIntoView({block:'nearest',inline:'nearest',behavior:'instant'});
  });
 });
}
window.addEventListener('resize',fit,{signal});
window.visualViewport?.addEventListener('resize',fit,{signal});
window.visualViewport?.addEventListener('scroll',fit,{signal});
root.addEventListener('focusin',fit);root.addEventListener('focusout',fit);
const observer=window.ResizeObserver?new ResizeObserver(fit):null;
observer?.observe(host);fit();
const ready=load(api.month);
return {ready,back,refresh:()=>load(requested),destroy(){
 if(signal.aborted)return;
 life.abort();flight?.abort();observer?.disconnect();cancelAnimationFrame(fitFrame);clearScrollers();
 tracePointer=null;gesture=null;scrollVersion++;root.remove();db=null;hist=[];cuts={};
}};
}
