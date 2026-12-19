// Все суммы контракта — целые AED. null означает отсутствие данных.
export const sum = values => values.reduce((a,b)=>a+b,0);
export const clamp = (x,a,b) => Math.min(b,Math.max(a,x));
export const ratio = (v,g) => Number.isFinite(v) && g>0 ? 100*v/g : null;
export const growth = (n,p) => Number.isFinite(n)&&p>0 ? 100*(n-p)/p : null;
const check=(ok,msg)=>{if(!ok) throw new RangeError(msg)};
const amount=(v,negative=false)=>{check(Number.isSafeInteger(v)&&(negative||v>=0)&&Math.abs(v)<=999999999999,'Сумма вне контракта');return v};
const pad=n=>String(n).padStart(2,'0');
export function ordinal(ym){
 check(/^\d{4}-(0[1-9]|1[0-2])$/.test(ym)&&+ym.slice(0,4)>=1000,'Месяц YYYY-MM');
 return +ym.slice(0,4)*12+(+ym.slice(-2))-1;
}
export const key=n=>Math.floor(n/12)+'-'+pad(n%12+1);
export const daysIn=ym=>new Date(Date.UTC(+ym.slice(0,4),+ym.slice(-2),0)).getUTCDate();
export const monthName=(ym,form='long')=>{
 const date=new Date(ym+'-01T12:00:00Z');
 const t=new Intl.DateTimeFormat('ru-RU',{month:form==='short'?'short':'long',...(form==='gen'?{day:'numeric'}:{}),timeZone:'UTC'}).formatToParts(date).find(v=>v.type==='month').value.replace(/\.$/,'');
 return form==='gen'?t:t[0].toUpperCase()+t.slice(1,form==='short'?3:undefined);
};
export function labelPeriod(ym,n=0,short=false){
 return (n?(n===1?'1 ':'1–'+n+' '):'')+(short?monthName(ym,'short').toLowerCase():monthName(ym,n?'gen':'long'))+(short?'':' '+ym.slice(0,4));
}
function normalizeRows(rows,day){
 check(Array.isArray(rows),'Нет массива статей');
 const seen=new Set(),ops=new Set();
 return rows.map((r,i)=>{
  check(typeof r.id==='string'&&r.id.length>0&&!seen.has(r.id),'Повтор ID статьи');seen.add(r.id);
  const type=r.type;
  check(['outside','unbudgeted','due','single','limit'].includes(type),'Тип статьи');
  if(type==='outside')check(r.plan===null,'Без статьи');
  else {amount(r.plan);check((type==='unbudgeted')===(r.plan===0),'Нулевой план')}
  const spent=amount(r.spent);
  let tx=null;
  if(Array.isArray(r.tx)){
   tx=r.tx.map(t=>{
    check(typeof t.id==='string'&&t.id.length>0&&!ops.has(t.id),'Повтор ID операции');ops.add(t.id);
    check(Number.isInteger(t.d)&&t.d>=1&&t.d<=day,'Операция вне периода');
    return {id:t.id,d:t.d,v:amount(t.v),t:String(t.t||'Без комментария')};
   });
   if(sum(tx.map(t=>t.v))!==spent)tx=null;
  }
  return {key:r.id,id:'r'+i,plan:r.plan,spent,type,tx,due:String(r.due||''),name:String(r.name||'Статья'),icon:r.icon,group:String(r.group||''),eligible:r.eligible!==false};
 });
}
export function book(raw,ym,n=0){
 if(raw==null)return null;
 const days=daysIn(ym),day=n||days;
 check(Number.isInteger(day)&&day>0&&day<=days,'Срез вне месяца');
 const gross=amount(raw.gross),expenses=amount(raw.expenses),profit=amount(raw.profit,true);
 check(gross-expenses===profit,'Прибыль не согласуется с итогами');
 let costs=null,dep=null;
 if(Array.isArray(raw.costs)&&raw.costs.length===5&&raw.costs.every(v=>Number.isSafeInteger(v)&&v>=0)&&sum(raw.costs)===expenses)costs=[...raw.costs];
 if(costs&&Array.isArray(raw.dep)&&raw.dep.length===3&&raw.dep.every(v=>Number.isSafeInteger(v)&&v>=0)&&raw.dep[0]+raw.dep[1]===costs[4])dep=[...raw.dep];
 let rows=[],plan=null,spent=null,left=null,reconciled=false,issue=false;
 if(raw.budget){
  const b=raw.budget;
  plan=amount(b.plan);spent=amount(b.spent);left=amount(b.left,true);
  try{rows=normalizeRows(b.rows,day);reconciled=plan-spent===left&&sum(rows.map(r=>r.plan??0))===plan&&sum(rows.map(r=>r.spent))===spent}
  catch{issue=true}
 }else if(raw.rpRows){
  try{rows=normalizeRows(raw.rpRows,day)}catch{issue=true}
 }
 const rp=!!costs&&!issue&&!!(raw.budget||raw.rpRows)&&sum(rows.map(r=>r.spent))===costs[1]&&raw.rpComparable!==false;
 return {ym,n,day,days,gross,expenses,profit,margin:ratio(profit,gross),costs,dep,plan,spent,left,rows,reconciled,issue,rp,hasBudget:!!raw.budget,range:labelPeriod(ym,n),short:monthName(ym,'short').toLowerCase(),allowed:raw.allowedGroups??['base','drivers','tips','deposit']};
}
// Один слот на календарный месяц. Пустые слоты остаются разрывами.
export function build(raw){
 const today=raw.asOf.slice(0,7),n=Number(raw.asOf.slice(-2)),last=ordinal(today);
 check(/^\d{4}-\d\d-\d\d$/.test(raw.asOf)&&n>0&&n<=daysIn(today),'Рабочая дата');
 const chosen=ordinal(raw.month);check(chosen<=last,'Будущий период');
 let first=chosen;
 const map=new Map();
 for(const r of raw.months){
  const k=ordinal(r.ym);if(k>last)continue;
  check(!map.has(k),'Месяц передан дважды');map.set(k,r);first=Math.min(k,first);
 }
 const series={days:[],full:[]};
 const read=(r,ym,d)=>{
  if(r==null)return null;
  try{return book(r,ym,d)}catch(e){if(ym===raw.month&&!!d===(chosen===last))throw e;return null}
 };
 for(let k=first;k<=last;k++){
  const ym=key(k),r=map.get(k);
  const slot=(b,d)=>b||{ym,n:d,range:labelPeriod(ym,d),missing:true,margin:null};
  series.days.push(slot(n<=daysIn(ym)&&r?.through===n?read(r.days,ym,n):null,n));
  if(k<last)series.full.push(slot(read(r?.full,ym,0),0));
 }
 const scope=chosen===last?'days':'full',index=chosen-first,current=series[scope][index];
 check(!current.missing,'Нет книги выбранного периода');
 const prev=series[scope][index-1];
 return {today,n,series,scope,index,first,current:{...current,prev:prev&&!prev.missing?prev:null}};
}
export function impact(a,b,g0,g1){
 if(!(g0>0&&g1>0&&Number.isFinite(a)&&Number.isFinite(b)))return null;
 const p=ratio(a,g0),q=ratio(b,g1),expected=a*g1/g0;
 return {a,b,p,q,expected,pp:Math.abs(p-q)<1e-9?0:p-q,effect:expected-b};
}
export function bridge(old,cur){
 if(old?.margin==null||cur?.margin==null||old.n!==cur.n||ordinal(cur.ym)-ordinal(old.ym)!==1)return null;
 const delta=cur.margin-old.margin,prior=cur.gross*old.profit/old.gross;
 const drivers=old.costs&&cur.costs?cur.costs.map((v,i)=>({...impact(old.costs[i],v,old.gross,cur.gross),i})) : null;
 return {delta:Math.abs(delta)<1e-9?0:delta,prior,volume:prior-old.profit,effect:cur.profit-prior,drivers};
}
export function fundBridge(old,cur){
 if(!old?.rp||!cur?.rp||!bridge(old,cur))return null;
 const a=new Map(old.rows.map(r=>[r.key,r])),b=new Map(cur.rows.map(r=>[r.key,r]));
 return [...new Set([...a.keys(),...b.keys()])].map(k=>{
  const x=a.get(k),y=b.get(k);
  return {...(y||x),id:y?.id??null,...impact(x?.spent??0,y?.spent??0,old.gross,cur.gross)};
 }).filter(t=>t.a||t.b).sort((a,b)=>Math.abs(b.pp)-Math.abs(a.pp));
}
export function residual(b){
 if(!b.reconciled)return null;
 const s={positive:0,over:0,no:0,outside:0,due:0};
 for(const r of b.rows){
  if(r.type==='outside')s.outside+=r.spent;
  else if(r.type==='unbudgeted')s.no+=r.spent;
  else {s.positive+=Math.max(0,r.plan-r.spent);s.over+=Math.max(0,r.spent-r.plan);
   if(r.type==='due')s.due+=Math.max(0,r.plan-r.spent)}
 }
 return {...s,left:s.positive-s.over-s.no-s.outside};
}
export function project(b,items,cuts,goal,unit=1){
 const ids=new Map(items.map(x=>[x.id,amount(x.max)]));
 check(ids.size===items.length,'Повтор источника');
 const cap=sum([...ids.values()]);check(cap<=b.expenses,'Двойной учёт');
 let saved=0;
 for(const [id,v] of Object.entries(cuts)){check(ids.has(id)&&amount(v)<=ids.get(id),'Недопустимое сокращение');saved+=v}
 const profit=b.profit+saved,margin=ratio(profit,b.gross);
 const result={cap,saved,profit,margin,expenses:b.expenses-saved,need:null,left:null,shortfall:null,met:null};
 if(!b.gross)return result;
 check(Number.isInteger(goal)&&goal>=0&&goal<=100,'Цель вне диапазона');
 const need=Math.max(0,unit*Math.ceil((goal*b.gross-100*b.profit)/(100*unit)));
 return {...result,need,left:Math.max(0,need-saved),shortfall:Math.max(0,need-cap),met:saved>=need};
}
export function projectedText(p,goal){
 if(p.margin==null)return '—';
 const rounded=Math.round(p.margin*100)/100;
 if(!p.met&&rounded>=goal)return '&lt;'+goal+'%';
 return String(rounded).replace('.',',').replace('-','−')+'%';
}
