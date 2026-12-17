// AMBAR · ДДС. Только чтение. Дата — ключ рабочих суток, а не локальное время устройства.
const DAY=86400000;
export function asDate(day){return new Date(day*DAY)}
export const iso=day=>asDate(day).toISOString().slice(0,10);
export function ordinal(key){
  if(typeof key!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(key))throw new Error('Нужна дата YYYY-MM-DD');
  const d=Date.parse(key+'T00:00:00Z')/DAY;
  if(!Number.isInteger(d)||iso(d)!==key)throw new Error('Неверная рабочая дата');
  return d;
}
export const monthStart=d=>d-asDate(d).getUTCDate()+1;
export function moveMonth(d,k){
  const t=asDate(monthStart(d));t.setUTCMonth(t.getUTCMonth()+k);
  return Math.floor(+t/DAY);
}
export const fmtDate=(d,opts)=>asDate(d).toLocaleDateString('ru-RU',{...opts,timeZone:'UTC'});
export const dateText=d=>fmtDate(d,{day:'numeric',month:'long'});
export const monthText=d=>fmtDate(d,{month:'long'}).replace(/^./,s=>s.toUpperCase())+' '+asDate(d).getUTCFullYear();
export const dayCaption=(a,b)=>a===b?dateText(a):((monthStart(a)===monthStart(b)?asDate(a).getUTCDate():dateText(a))+' – '+dateText(b));
const books={rp:'РП',profit:'ЧП',barra:'Барракуда',rpCoin:'РП',profitCoin:'ЧП'};
export const isCoin=e=>e.account.endsWith('Coin');
export const isIn=e=>e.group.endsWith('+');
export const accountName=e=>books[e.account]+' · '+(isCoin(e)?'крипта':'наличные');
export const scopeNames=['Все деньги','Наличные','Крипта'];
export const category=e=>e.category==='Sim'?'SIM-карты':e.category;
export const escapeText=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const inScope=(e,s)=>s===0||(s===2)===isCoin(e);
function check(x){if(!x)throw new Error('Неполная или некорректная выборка ДДС')}
function money(n){check(Number.isSafeInteger(n));return n}
export const amt=xs=>xs.reduce((n,x)=>money(n+x.amount),0);
export function splitBy(list,key){
  const m=new Map();
  for(const e of list){const k=key(e);if(!m.has(k))m.set(k,[]);m.get(k).push(e)}
  return Array.from(m,([name,rows])=>({name,rows,amount:amt(rows)})).sort((a,b)=>Math.abs(b.amount)-Math.abs(a.amount));
}
function pocket({cash,rpCoin,profitCoin}){
  const coin=money(money(rpCoin)+money(profitCoin));
  return {cash:money(cash),rpCoin,profitCoin,coin,all:money(cash+coin)};
}
const keys=['all','cash','coin'];
export function createReportSource(raw,lo,hi){
  check(raw?.status==='ready'&&Array.isArray(raw.entries)&&lo<=hi);
  const opening=pocket(raw.opening),closing=pocket(raw.closing);
  const ids=new Set(),legs=new Map(),days=new Map();
  const entries=[];
  for(const input of raw.entries){
    const day=ordinal(input.day);
    if(day<lo||day>hi||input.posted===false)continue;
    const {id,order,account,group,transfer,amount}=input;
    check(input.posted===true&&typeof id==='string'&&id.trim()&&!ids.has(id)&&Number.isSafeInteger(order));
    ids.add(id);
    check(Object.hasOwn(books,account)&&[books[account]+'+',books[account]+'−',...(account==='rp'?['Доп РП+']:[])].includes(group));
    money(amount);
    check(amount!==0&&(group.endsWith('−')?amount<0:amount>0||group==='ЧП+'));
    check(typeof input.category==='string'&&input.category.trim().length);
    if(input.deposit!=null)check(money(input.deposit)>=0);
    const e={day,id,order,account,group,amount,transfer,deposit:input.deposit,
      category:escapeText(input.category),note:escapeText(input.note),person:escapeText(input.person)};
    if(transfer!=null){
      check(typeof transfer==='string'&&transfer.trim());
      if(!legs.has(transfer))legs.set(transfer,[]);
      legs.get(transfer).push(e);
    }
    entries.push(e);
  }
  entries.sort((a,b)=>a.day-b.day||a.order-b.order||(a.id<b.id?-1:a.id>b.id?1:0));
  const pairs=[];
  for(const rows of legs.values()){
    check(rows.length===2&&rows[0].day===rows[1].day&&rows[0].account!==rows[1].account&&amt(rows)===0);
    const out=rows.find(e=>e.amount<0),into=rows.find(e=>e.amount>0);
    check(out&&into&&!isIn(out)&&isIn(into));
    pairs.push({out,into});
  }
  pairs.sort((a,b)=>b.out.day-a.out.day||b.out.order-a.out.order);
  let current=opening;
  for(const e of entries){
    const field=isCoin(e)?e.account:'cash';
    current=pocket({...current,[field]:money(current[field]+e.amount)});
    days.set(e.day,current);
  }
  function at(d){
    if(d>=hi)return current;
    for(let i=d;i>=lo;i--)if(days.has(i))return days.get(i);
    return opening;
  }
  return function report(a,b,scope){
    const start=Math.max(a,lo),end=Math.min(b,hi);
    check(start<=end&&[0,1,2].includes(scope));
    const all=entries.filter(e=>e.day>=start&&e.day<=end);
    const scoped=all.filter(e=>inScope(e,scope));
    const counted=scoped.filter(e=>scope!==0||!e.transfer);
    const inc=counted.filter(isIn),out=counted.filter(e=>!isIn(e));
    const before=at(start-1),after=at(end),key=keys[scope];
    const visiblePairs=pairs.filter(({out,into})=>out.day>=start&&out.day<=end&&(inScope(out,scope)||inScope(into,scope)));
    const income=amt(inc),expense=amt(out),delta=money(income+expense);
    check(before[key]+delta===after[key]);
    // Отдельная контрольная точка из учёта. Даже взаимно компенсирующиеся ошибки видны.
    const mismatches=[];
    if(end===hi)for(const [field,title] of [['cash','с сейфом'],['rpCoin','с РП криптой'],['profitCoin','с ЧП криптой']]){
      if(scope!==0&&(scope===1)!==(field==='cash'))continue;
      const diff=money(after[field]-closing[field]);
      if(diff)mismatches.push({title,diff});
    }
    return {a,b,start,end,before,after,scope,inc,out,all,scoped,counted,pairs:visiblePairs,
      opening:before[key],closing:after[key],income,expense,delta,mismatches};
  };
}

// Табличные представления
export const bookNames={cp:'ЧП+',cm:'ЧП−',rp:'РП+',extra:'Доп РП+',rm:'РП−',bp:'Барракуда+',bm:'Барракуда−'};
export function operationLedger(model){
  let balance=model.opening;
  return model.counted.map((event,index)=>{
    const before=balance;
    balance+=event.amount;
    return {index,event,before,after:balance};
  });
}
export function notebookRows(model){
  const days=[],byDay=new Map();
  for(const e of model.counted){if(!byDay.has(e.day))byDay.set(e.day,[]);byDay.get(e.day).push(e)}
  let rolling=model.opening;
  for(let day=model.start;day<=model.end;day++){
    const list=byDay.get(day)||[];
    const cells={};
    for(const [k,group] of Object.entries(bookNames)){
      const rows=list.filter(e=>e.group===group);
      cells[k]={rows,value:amt(rows)};
    }
    const inc=list.filter(isIn),out=list.filter(e=>!isIn(e));
    const bar=list.filter(e=>e.account==='barra');
    cells.incoming={rows:inc,value:amt(inc)};
    cells.spent={rows:out,value:amt(out)};
    cells.barNet={rows:bar,value:amt(bar)};
    cells.open={rows:list,value:rolling};
    rolling+=amt(list);
    cells.end={rows:list,value:rolling};
    days.push({day,cells,rows:list});
  }
  const totals={};
  if(days.length)for(const k of Object.keys(days[0].cells)){
    const rows=days.flatMap(row=>row.cells[k].rows);
    totals[k]={rows,value:k==='end'?model.closing:k==='open'?model.opening:amt(rows)};
  }
  return {days,totals};
}
