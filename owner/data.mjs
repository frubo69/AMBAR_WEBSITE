// Normalized read model. No persistence, guessed exchange rate or calendar clock.
export const groups=['pay','office','car','rent','home','sim','single','ads','outside'];
const routes=new Set([...groups,'all','index','history','daily','finance','left','reserve']);
const ok=(value,field)=>{if(!value)throw new TypeError('Некорректные данные бюджета — '+field)};
const int=Number.isSafeInteger;
const nonneg=v=>int(v)&&v>=0;
const iso=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
const named=x=>typeof x==='string'&&x.trim().length>0;
const safeId=id=>named(id)&&/^[\w-]+$/.test(id)&&!Object.hasOwn(Object.prototype,id)&&!/^(due-|costs-)/.test(id);
const add=(items,fn)=>items.reduce((a,x)=>a+fn(x),0);
export function prepareBudget(input,expected){
 const s=structuredClone(input);
 ok(iso(s?.today)&&iso(s?.current+'-01')&&iso(s?.month+'-01')&&s.month<=s.current&&(!expected||expected===s.month),'месяц и дата');
 ok(named(s.version)&&typeof s.legacy==='boolean','версия и режим расчёта');
 ok(nonneg(s.days)&&s.days<=31&&nonneg(s.auto)&&(s.manual===null||nonneg(s.manual)),'норма');
 ok(s.fx==null||(Number.isFinite(s.fx)&&s.fx>0),'курс');
 ok(Array.isArray(s.rows)&&Array.isArray(s.districts)&&s.districts.every(d=>named(d.code)&&named(d.name)),'строки и районы');
 ok(Array.isArray(s.funds)&&s.funds.every(f=>named(f.label)&&int(f.value)),'средства РП');
 ok(Array.isArray(s.history),'история аренды');
 const byId=new Map(),byGroup=new Map(groups.map(k=>[k,[]])),ops=new Set();
 function validateOp(p){
  ok(named(p.id)&&iso(p.date)&&int(p.value)&&named(p.how),'операция');
  ok(p.desc==null||typeof p.desc==='string','комментарий');
  ok(p.who==null||typeof p.who==='string','плательщик');
 }
 for(const entry of s.history){
  ok(iso(entry.month+'-01')&&named(entry.title),'объект истории');validateOp(entry.op);
 }
 for(const x of s.rows){
  ok(safeId(x.id)&&!byId.has(x.id)&&(x.group==='outside'?x.id==='outside':!routes.has(x.id)),'ключ статьи');
  ok(named(x.title)&&byGroup.has(x.group)&&Array.isArray(x.ops),'название, группа, операции');
  ok((x.amount===null||nonneg(x.amount))&&nonneg(x.planned)&&(!x.currency||['AED','$'].includes(x.currency)),'сумма и план');
  ok(x.interval==null||(int(x.interval)&&x.interval>0&&x.interval<=12),'периодичность');
  ok(x.currency!=='$'||(['ads','pay'].includes(x.group)&&(x.amount==null||nonneg(x.amountAED))),'эквивалент в AED');
  ok(x.monthlyAED==null||nonneg(x.monthlyAED),'за месяц');
  ok(x.code==null||(x.group==='office'&&named(x.code)),'код здания');
  ok(x.workedDays==null||(x.group==='pay'&&nonneg(x.workedDays)&&x.workedDays<=31),'рабочие дни');
  for(const k of ['date','end','since','saveBy','dueDate'])ok(!x[k]||iso(x[k]),k);
  ok(!x.end||x.group==='rent'&&x.date&&x.date<=x.end,'диапазон');
  if(x.group==='pay'){
   ok(int(x.role)&&x.role>=0&&x.role<=3,'роль');
   if(x.role===3)ok(nonneg(x.district)&&!!s.districts[x.district],'район');
   if(x.active===false)ok(x.planned===0,'сотрудник вне фонда');
  }
  if(x.group==='outside')ok(!x.planned,'вне плана');
  if(x.deposit){
   const d=x.deposit;
   ok((x.group==='rent'||x.group==='office'&&x.code)&&
    (d.lost?d.value===0:nonneg(d.value)&&d.value>0&&iso(d.since)),'депозит');
  }
  for(const op of x.ops){
   validateOp(op);ok(!ops.has(op.id),'повтор операции');ops.add(op.id);
  }
  x.paid=add(x.ops,p=>p.value);
  ok(int(x.paid),'факт');
  x.reserve??=0;
  ok(nonneg(x.reserve)&&(!x.reserve||x.group==='office'&&!s.legacy),'резерв');
  byId.set(x.id,x);byGroup.get(x.group).push(x);
 }
 // The fleet is optional. Missing data is different from a known empty fleet.
 const vehicles=new Map();
 const isRent=id=>id===null||byId.get(id)?.group==='rent';
 if(s.vehicles!==undefined){
  ok(Array.isArray(s.vehicles),'автопарк');
  for(const v of s.vehicles){
   ok(safeId(v?.id)&&!routes.has(v.id)&&!vehicles.has(v.id),'ключ машины');
   ok(named(v.model)&&named(v.plate),'модель и номер машины');
   ok(isRent(v.rentId),'ренткар машины');
   vehicles.set(v.id,v);
  }
 }
 // Validate the whole batch before the request. Freeze the expected mapping by ID
 // so a partial or unrelated response cannot be accepted as a successful change.
 function checkVehicleChanges(changes){
  ok(s.month===s.current&&Array.isArray(s.vehicles),'недоступный автопарк');
  ok(Array.isArray(changes)&&changes.length>0,'изменения автопарка');
  const targets=new Map();
  for(const c of changes){
   const v=vehicles.get(c?.id);
   ok(v&&!targets.has(c.id)&&v.rentId===c.from&&c.to!==c.from&&isRent(c.to),'назначение машины');
   targets.set(c.id,c.to);
  }
  return next=>{
   const reply=next.snapshot;
   ok(reply.month===s.month&&Array.isArray(reply.vehicles)&&reply.vehicles.length===vehicles.size,'состав автопарка');
   for(const v of reply.vehicles){
    const old=vehicles.get(v.id);
    ok(old&&v.model===old.model&&v.plate===old.plate&&v.rentId===(targets.has(v.id)?targets.get(v.id):old.rentId),'подтверждение назначения машины');
   }
  };
 }
 byGroup.set('all',s.rows);
 byGroup.set('car',byGroup.get('rent').concat(byGroup.get('car')));
 const group=id=>byGroup.get(id)??(byId.has(id)?[byId.get(id)]:[]);
 const reserve=add(group('office'),x=>x.reserve);
 function totals(id='all'){
  const rows=group(id);
  const plan=add(rows,x=>x.planned)+(['all','office'].includes(id)?reserve:0),paid=add(rows,x=>x.paid);
  return {plan,paid,left:plan-paid};
 }
 const overall=totals();
 for(const key of ['plan','paid','left'])ok(int(overall[key])&&overall[key]===s.totals?.[key],'сверка '+key);
 const sections=[];
 function append(id,items,fn=x=>x.planned-x.paid){
  const lines=items.map(x=>({x,value:fn(x)})).filter(l=>l.value!==0);
  const value=add(lines,l=>l.value);
  if(value)sections.push({id,lines,value,single:id==='outside'||items[0].group==='single'});
 }
 const offset=x=>Math.min(x.reserve,Math.max(0,x.paid-x.planned));
 append('pay',group('pay'));
 append('office',group('office'),x=>x.planned-x.paid+offset(x));
 append('reserve',group('office'),x=>x.reserve-offset(x));
 for(const k of ['car','home','sim'])append(k,group(k));
 for(const x of group('single'))append(x.id,[x]);
 append('ads',group('ads'));append('outside',group('outside'));
 ok(add(sections,g=>g.value)===overall.left,'расшифровка остатка');
 const ids=['pay','office','car','home','sim',...group('single').map(x=>x.id),'ads'];
 const order=s.order??ids,valid=new Set(ids);
 ok(Array.isArray(order)&&order.length===ids.length&&new Set(order).size===ids.length&&order.every(id=>valid.has(id)),'порядок статей');
 const have=s.legacy?0:add(s.funds,x=>x.value);
 const norm={left:overall.left,have,need:(s.legacy?overall.plan:overall.left)-have,
   auto:s.auto,days:s.days,rate:s.manual??s.auto};
 return {snapshot:s,byId,group,totals,reserve,sections,norm,order,checkVehicleChanges};
}
