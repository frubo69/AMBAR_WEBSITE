import {prepareBudget} from './data.mjs';
const instances=new WeakMap();
export function mountBudget(root,host){
 if(!root||root.id!=='ab-budget'||instances.has(root)||root.childElementCount)throw Error('Нужен свободный контейнер #ab-budget');
 if(typeof host?.load!=='function'||typeof host?.leave!=='function')throw Error('Нужны load и leave');
 const life=new AbortController(),signal=life.signal;
 let data,month,NOW,CURRENT,FX,districts,cashRows,glyphs,labels;
 let disposed=false,loading=false,saving=false,dirty=false,epoch=0,unsubscribe,request,retry,raf=0,skipTimer;
 const baseGlyphs={pay:'banknote',office:'building-2',reserve:'calendar-clock',car:'car-front',rent:'key-round',home:'house',sim:'simcard',ads:'megaphone',outside:'circle-dashed'};
 const active=()=>data.snapshot,find=id=>data.byId.get(id),group=id=>data.group(id);
 const staffList=()=>group('pay').filter(x=>x.active!==false);
 const totals=(id='all')=>data.totals(id),reserve=()=>data.reserve,norm=()=>data.norm;
 const breakdown=()=>data.sections.map(g=>({...g,title:labels[g.id]||g.lines[0].x.title}));
 const amount=x=>x.currency==='$'?x.amountAED:x.amount;
 const spent=x=>x.paid, budgeted=x=>x.planned,delta=x=>budgeted(x)-spent(x);
 function fee(x){
  if(x!==draft&&Number.isSafeInteger(x.monthlyAED))return x.monthlyAED;
  if(x.currency==='$'&&!FX&&x===draft)return null;
  return Math.round((x===draft?Number(x.amount)*(x.currency==='$'?FX:1):amount(x))/(x.interval||1));
 }
 function use(model){
  data=model;const s=active();month=s.month;NOW=s.today;CURRENT=s.current;FX=s.fx;
  districts=s.districts.map(d=>d.name);
  cashRows=s.funds.map(f=>[f.label,f.value,f.note,f.icon]);
  labels=Object.assign(Object.create(null),{pay:'Зарплаты',office:'Аренда офисов',car:'Расходы на автомобили',rent:'Аренда машин',home:'Бытовые расходы',sim:'SIM',ads:'Реклама',reserve:'На аренду '+gen[Number(inc(month,1).slice(5,7))-1],outside:'Вне плана'});
  glyphs=Object.assign(Object.create(null),baseGlyphs);
  for(const x of s.rows)if(x.icon&&Object.hasOwn(shape,x.icon))glyphs[x.id]=x.icon;
 }
 function allowed(kind,fields={}){
  if(typeof host.can!=='function'||!data)return false;
  return host.can({...fields,kind,month,version:active().version})===true;
 }
 function canManageFleet(){return month===CURRENT&&Array.isArray(active().vehicles)&&allowed('assignVehicles')}
 function permit(action){
  const [a,k]=action.split(':');
  if(a==='go'&&k==='history')return allowed('history');
  if(a==='deposit'){
   if(find(k)?.deposit?.value)return allowed('returnDeposit',{id:k})||allowed('loseDeposit',{id:k});
   return allowed('addDeposit',{id:k});
  }
  if(a==='edit'||a==='grip')return allowed(a==='grip'?'reorder':'edit',{id:k});
  if(a==='new')return allowed('create',{group:k});
  if(a==='copy')return allowed('copy',{source:k});
  if(a==='override')return allowed('rate');
  if(a==='askRemove'||a==='remove')return allowed('remove',{id:modal.key});
  if(a==='lost')return allowed('loseDeposit',{id:modal.key});
  if(a==='commit'&&modal?.kind==='deposit'&&draft.deposit?.value)return allowed('returnDeposit',{id:modal.key});
  if(a==='dropop'||a==='check'){
   const op=find(page)?.ops[+k];
   return !!op&&allowed(a==='check'?'receipt':'removeExpense',{id:page,opId:op.id})&&(a!=='check'||typeof host.receipt==='function');
  }
  return true;
 }
 function remember(){
  host.onView?.({month,page,tab,layout:opts.layout,rate:norm().rate});
 }
 function reachable(p){
  return ['index','left','daily','history','office','rent','pay','ads',...overviewPages].includes(p)||isLedger(p)||
   /^due-(pay|office|reserve|car|home|sim|ads)$/.test(p)||!!find(p);
 }
 function leave(){host.leave({month,layout:opts.layout,rate:data?norm().rate:null})}
 function go(id){
  if(!reachable(id))return;
  trail.push({page,tab,y:main.scrollTop,anchor:planPosition()});page=id;tab='due';draw(1,0);remember();
 }
 function back(){
  let last;do{last=trail.pop()}while(last&&!reachable(last.page));
  if(!last)return leave();
  page=last.page;tab=last.tab||'due';draw(-1,last.y||0,last.anchor);remember();
 }
 function navigateBack(){
  if(disposed||saving)return;
  if(loading){request?.abort();epoch++;loading=false;root.removeAttribute('aria-busy');if(data){scheduleSync();return}}
  if(modal?.inline)exitPaymentStep();
  else if(modal)closeSheet();
  else if(dailyDraft)closeRate(false);
  else if(pr.searching)showPaySearch(false);
  else if(data)back();else leave();
 }
 function scheduleSync(){
  if(!dirty||disposed||modal||dailyDraft||drag||loading||saving||raf)return;
  raf=requestAnimationFrame(()=>{raf=0;if(dirty)refresh()});
 }
 function refresh(){
  if(disposed)return Promise.resolve(false);
  if(modal||dailyDraft||drag||loading||saving){dirty=true;return Promise.resolve(false)}
  return loadMonth(month??host.month);
 }
 async function loadMonth(period,dir=0){
  if(saving||disposed)return false;
  request?.abort();request=new AbortController();const key=++epoch;
  dirty=false;loading=true;root.setAttribute('aria-busy','true');
  if(!data){
   head.innerHTML=B('back','ab-back',I('chevron-left',20),'Назад')+'<h1>Бюджет</h1>';
   main.innerHTML='<div class="ab-empty" role="status">Загрузка…</div>';
  }
  try{
   const incoming=await host.load(period,{signal:request.signal});
   if(disposed||key!==epoch)return false;
   const next=prepareBudget(incoming,period);
   const changed=month!==next.snapshot.month||!data;
   if(!changed&&next.snapshot.version===active().version)return true;
   const y=changed?0:main.scrollTop,anchor=changed?null:planPosition();
   use(next);retry=null;
   if(!reachable(page)||(page==='history'&&!allowed('history')))back();
   else {draw(dir,y,anchor);remember()}
   return true;
  }catch(error){
   if(disposed||key!==epoch)return false;
   if(!data)main.innerHTML='<div class="ab-empty" role="alert">Не удалось загрузить бюджет</div>'+B('retry','ab-add','Повторить');
   else notify('Не удалось обновить бюджет');
   host.onError?.(error);return false;
  }finally{
   if(!disposed&&key===epoch){loading=false;root.removeAttribute('aria-busy');scheduleSync()}
  }
 }
 function reportProblem(message){
  if(modal&&q('.ab-error',sheet))fail(message);else notify(message);
 }
 async function write(kind,fields,done){
  if(disposed||saving||loading)return;
  if(!allowed(kind,fields)||typeof host.mutate!=='function'){reportProblem('Действие недоступно');return}
  if(dirty){reportProblem('Данные изменились. Откройте форму заново');return}
  if(kind==='remove'&&find(fields.id)?.group==='rent'&&active().vehicles?.some(v=>v.rentId===fields.id)){
   reportProblem('Сначала перенесите или открепите машины');return;
  }
  let verifyFleet;
  if(kind==='assignVehicles'){
   if(!canManageFleet()){reportProblem('Изменение автопарка недоступно');return}
   try{verifyFleet=data.checkVehicleChanges(fields.changes)}
   catch(error){reportProblem('Проверьте выбранные машины и ренткары');host.onError?.(error);return}
  }
  const command={kind,...fields,month,version:active().version};
  const hash=JSON.stringify(command);
  if(retry?.hash!==hash){
   const bytes=crypto.getRandomValues(new Uint8Array(16));
   retry={hash,id:Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('')};
  }
  const focused=document.activeElement;
  saving=true;root.setAttribute('aria-busy','true');phone.inert=true;
  let result;
  try{
   result=await host.mutate({...command,requestId:retry.id},{signal});
   if(disposed)return;
   const next=prepareBudget(result.snapshot,month);
   if(next.snapshot.version===command.version&&!result.unchanged)throw Error('Не подтверждена версия записи');
   verifyFleet?.(next);
   if(kind==='create'&&!next.byId.has(result.createdId))throw Error('Не подтверждено создание');
   if(kind==='addDeposit'&&(next.byId.get(fields.id)?.deposit?.value!==fields.value))throw Error('Не подтверждена сумма депозита');
   if(kind==='returnDeposit'&&(!next.byId.has(fields.id)||next.byId.get(fields.id).deposit!=null))throw Error('Не подтверждён возврат депозита');
   if(kind==='loseDeposit'&&!next.byId.get(fields.id)?.deposit?.lost)throw Error('Не подтверждена потеря депозита');
   if(kind==='removeExpense'&&next.byId.get(fields.id)?.ops.some(x=>x.id===fields.opId))throw Error('Не подтверждено удаление расхода');
   if(kind==='edit'&&!next.byId.has(fields.id))throw Error('Не подтверждено изменение');
   if(kind==='edit'&&find(fields.id)?.group==='pay'){
    const person=next.byId.get(fields.id);
    if(person.group!=='pay'||person.amount!==fields.values.amount||(person.currency||'AED')!==fields.values.currency)
     throw Error('Не подтверждено изменение оклада');
   }
   if(kind==='rate'&&next.snapshot.manual!==fields.manual)throw Error('Не подтверждена норма');
   use(next);retry=null;
  }catch(error){
   if(!disposed){
    if(error?.code==='CONFLICT')dirty=true;
    reportProblem(dirty?'Данные изменились. Откройте форму заново':'Сохранение не подтверждено');
    host.onError?.(error);
   }
   result=null;
  }finally{
   saving=false;
   if(!disposed){
    phone.inert=false;root.removeAttribute('aria-busy');
    if(!result)focused?.focus?.({preventScroll:true});
    scheduleSync();
   }
  }
  if(disposed||!result)return;
  done(result);
 }
 function copyPlan(source){
  write('copy',{source},()=>{draw(0,0);notify('План заполнен');remember()});
 }
 function reorder(a,b){
  if(!a||!b||a===b||a.role!==b.role||a.district!==b.district)return;
  write('reorder',{id:a.id,targetId:b.id},()=>{
   if(modal)closeSheet();
   draw();q('[data-person="'+a.id+'"] button',main)?.focus({preventScroll:true});remember();
  });
 }
 async function receipt(index){
  const op=find(page)?.ops[index];
  if(!op||!allowed('receipt',{id:page,opId:op.id}))return;
  try{await host.receipt({month,id:page,opId:op.id},{signal})}
  catch(error){if(!disposed){notify('Не удалось открыть чек');host.onError?.(error)}}
 }
 function destroy(){
  if(disposed)return;
  disposed=true;epoch++;request?.abort();life.abort();unsubscribe?.();
  cancelAnimationFrame(raf);clearTimeout(timer);clearTimeout(skipTimer);
  releasePlan();releaseDaily();pr.previous=null;modal?.inline?.observer?.disconnect();
  root.getAnimations?.({subtree:true}).forEach(a=>a.cancel());
  root.removeAttribute('aria-busy');root.replaceChildren();instances.delete(root);
 }

root.innerHTML=`<section class="ab-phone" aria-label="Бюджет">
    <div class="ab-body">
      <header class="ab-header"></header>
      <main class="ab-main" aria-live="polite"></main>
      
    </div>
    <div class="ab-layer" hidden>
      <section class="ab-sheet" role="dialog" aria-modal="true" aria-labelledby="ab-sheet-title"></section>
    </div>
    <div class="ab-notice" role="status" hidden></div>
  </section>`;
const mn=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'];
const gen=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
const roles=['Офис','Старший оператор','Операторы','Водители'];
const inc=(m,n)=>{const [y,k]=m.split('-').map(Number);return new Date(Date.UTC(y,k-1+n,1)).toISOString().slice(0,7)};
const monthName=m=>mn[Number(m.slice(5,7))-1]+' '+m.slice(0,4);
const dateText=(s,year=true)=>s?+s.slice(8)+' '+gen[+s.slice(5,7)-1]+(year?' '+s.slice(0,4):''):'';
const daysFromNow=d=>(Date.parse(d)-Date.parse(NOW))/86400000;
const sum=(arr,fn=x=>x)=>arr.reduce((t,x)=>t+fn(x),0);
const plural=(n,one,few,many)=>n%100>=11&&n%100<=14?many:n%10===1?one:n%10>=2&&n%10<=4?few:many;

// Date-only arithmetic stays in UTC, including transitions across month boundaries.
function validPaymentDate(iso){
 if(typeof iso!=='string'||!/^\d{4}-\d{2}-\d{2}$/.test(iso))return false;
 const d=new Date(iso+'T00:00:00Z');
 return Number.isFinite(+d)&&d.toISOString().slice(0,10)===iso;
}
function shiftPaymentDate(iso,n){
 const d=new Date(iso+'T00:00:00Z');
 d.setUTCDate(d.getUTCDate()+n);
 return d.toISOString().slice(0,10);
}
function paymentMonthCells(period){
 const first=period+'-01',offset=(new Date(first+'T00:00:00Z').getUTCDay()+6)%7;
 const days=Number(shiftPaymentDate(inc(period,1)+'-01',-1).slice(8));
 const weeks=Math.ceil((offset+days)/7);
 return Array.from({length:weeks*7},(_,i)=>shiftPaymentDate(first,i-offset));
}
function paymentSelection(range,start,pending,day){
 if(!day)return {from:'',to:'',pending:false};
 if(!range)return {from:day,to:'',pending:false};
 if(!pending||!start)return {from:day,to:day,pending:true};
 return {from:start<day?start:day,to:start<day?day:start,pending:false};
}
function mountPaymentCalendar(host,{mode='date',value='',end='',period=month,today=NOW,onChange}){
 const range=mode==='range';
 let from=validPaymentDate(value)?value:'',to=range&&from&&validPaymentDate(end)?end:'';
 if(to&&to<from)[from,to]=[to,from];
 if(!validPaymentDate(today))today=NOW;
 let shown=from.slice(0,7)||(validPaymentDate(period+'-01')?period:today.slice(0,7));
 let pending=false,dates=[],gesture=null,swiped=false;
 const calendar=document.createElement('div');
 calendar.className='pc-calendar';
 const button=(key,cls,copy,label='')=>`<button type="button" class="pc-${cls}" data-pc="${key}"${label?' aria-label="'+esc(label)+'"':''}>${copy}</button>`;
 calendar.innerHTML=`<div class="pc-bar">${button('prev','step',I('chevron-left',16),'Предыдущий месяц')}<strong aria-live="polite"></strong>${button('next','step',I('chevron-right',16),'Следующий месяц')}</div>
 <div class="pc-week" aria-hidden="true">${['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map(d=>'<span>'+d+'</span>').join('')}</div>
 <div class="pc-days" role="group" aria-label="Дни месяца"></div>
 <div class="pc-quick">${button('today','today','Сегодня')}<span role="status"></span>${button('clear','clear','Сбросить','Убрать дату')}</div>`;
 host.replaceChildren(calendar);
 const grid=calendar.querySelector('.pc-days'),caption=calendar.querySelector('.pc-bar strong');
 const reset=calendar.querySelector('.pc-clear'),hint=calendar.querySelector('[role=status]');
 const cell=iso=>grid.querySelector('[data-pc="'+iso+'"]');
 const focusDay=iso=>(cell(iso)||cell(shown+'-01'))?.focus({preventScroll:true});
 const animate=(el,frames,duration)=>{if(motion()&&el.animate)el.animate(frames,{duration,easing:'cubic-bezier(.2,.76,.25,1)'})};
 function selectCells(previous){
  const origin=previous&&cell(previous);
  dates.forEach((iso,i)=>{
   const el=grid.children[i],selected=!!from&&iso>=from&&iso<=(to||from);
   const tip=selected&&(iso===from||iso===to);
   const changed=tip&&!el.classList.contains('pc-tip');
   el.setAttribute('aria-pressed',String(selected));
   el.classList.toggle('pc-tip',tip);
   el.classList.toggle('pc-before',selected&&iso>from&&i%7!==0);
   el.classList.toggle('pc-after',selected&&iso<to&&i%7!==6);
   if(changed&&motion()){
    const ink=el.firstElementChild;
    const start=origin&&origin!==el?
      {transform:'translate('+(origin.offsetLeft-el.offsetLeft)+'px,'+(origin.offsetTop-el.offsetTop)+'px)'}:
      {transform:'scale(.72)',opacity:.2};
    animate(ink,[start,{transform:'none',opacity:1}],215);
   }
  });
  hint.textContent=pending?'Выберите конец':'';
  reset.disabled=!from;
 }
 function renderMonth(direction=0){
  caption.textContent=monthName(shown);
  dates=paymentMonthCells(shown);
  grid.innerHTML=dates.map(iso=>button(iso,'day','<i aria-hidden="true"></i><span>'+Number(iso.slice(8))+'</span>',dateText(iso))).join('');
  dates.forEach((iso,i)=>{
   const day=grid.children[i];
   if(iso===today)day.setAttribute('aria-current','date');
   if(iso.slice(0,7)!==shown)day.classList.add('pc-adjacent');
  });
  selectCells();
  if(direction){
   animate(grid,[{transform:'translateX('+direction*15+'px)',opacity:.35},{transform:'none',opacity:1}],210);
   animate(caption,[{transform:'translateX('+direction*6+'px)',opacity:.45},{transform:'none',opacity:1}],190);
  }
 }
 function navigate(period){
  if(shown===period)return;
  const direction=period>shown?1:-1;
  shown=period;
  renderMonth(direction);
 }
 function choose(iso){
  const previous=from;
  ({from,to,pending}=paymentSelection(range,from,pending,iso));
  if(iso&&iso.slice(0,7)!==shown)navigate(iso.slice(0,7));
  else selectCells(range?'':previous);
  onChange(from,to);
 }
 calendar.addEventListener('click',e=>{
  const key=e.target.closest('button[data-pc]')?.dataset.pc;
  if(!key)return;
  e.stopPropagation();
  if(swiped&&e.detail)return;
  if(key==='prev'||key==='next')return navigate(inc(shown,key==='prev'?-1:1));
  if(key==='clear'){
   choose('');
   if(!e.detail)focusDay(today);
   return;
  }
  const iso=key==='today'?today:key;
  choose(iso);
  if(!e.detail)focusDay(iso);
 });
 grid.addEventListener('keydown',e=>{
  const iso=e.target.dataset.pc;
  if(!iso||e.metaKey||e.ctrlKey||e.altKey)return;
  const weekday=(new Date(iso+'T00:00:00Z').getUTCDay()+6)%7;
  const offset={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7,Home:-weekday,End:6-weekday}[e.key];
  let target;
  if(offset!=null)target=shiftPaymentDate(iso,offset);
  else if(e.key==='PageUp'||e.key==='PageDown'){
   const period=inc(iso.slice(0,7),e.key==='PageUp'?-1:1);
   const last=shiftPaymentDate(inc(period,1)+'-01',-1);
   const sameDay=period+iso.slice(7);
   target=sameDay<last?sameDay:last;
  }else return;
  e.preventDefault();e.stopPropagation();
  navigate(target.slice(0,7));focusDay(target);
 });
 // A horizontal swipe changes the month. Vertical gestures belong to the editor.
 calendar.addEventListener('pointerdown',()=>{swiped=false});
 grid.addEventListener('pointerdown',e=>{
  gesture=e.isPrimary&&e.button===0?{id:e.pointerId,x:e.clientX,y:e.clientY}:null;
 });
 grid.addEventListener('pointercancel',()=>{gesture=null});
 grid.addEventListener('pointerup',e=>{
  if(!gesture||gesture.id!==e.pointerId)return;
  const dx=e.clientX-gesture.x,dy=e.clientY-gesture.y;
  gesture=null;
  if(Math.abs(dx)<38||Math.abs(dx)<Math.abs(dy)*1.6)return;
  swiped=true;
  navigate(inc(shown,dx>0?-1:1));
 });
 renderMonth();
 return {focus:()=>focusDay(from||today)};
}

// The payment form reuses the original draft, validation and commit path.
function intervalName(count){
 return count===1?'Каждый месяц':count===12?'Раз в год':'Раз в '+count+' '+plural(count,'месяц','месяца','месяцев');
}
function paymentDateName(date,end){
 if(!date)return 'Не указана';
 if(!end||end===date)return dateText(date);
 if(end.slice(0,7)===date.slice(0,7))return +date.slice(-2)+'–'+dateText(end);
 const short=iso=>iso.split('-').reverse().join('.');
 return short(date)+' – '+short(end);
}
function paymentArt(x){
 const symbol=x.icon==='files'?'file-text':categoryGlyph(x.id);
 return `<span class="pe-art" aria-hidden="true"><span></span><span></span><span>${I(symbol,29)}</span></span>`;
}
function scheduleRow(x,mode,editing=false){
 const isRepeat=mode==='interval',isRange=mode==='range',isNote=mode==='note';
 const title=isRepeat?'Повтор':isNote?'Заметка':isRange?'Дни платежа':'Дата платежа';
 const value=isRepeat?intervalName(x.interval||1):isNote?x.note||'Добавить':paymentDateName(x.date,x.end);
 const glyph=isRepeat?'repeat-2':isNote?'notebook-pen':'calendar-days';
 const text=`<span class="pe-topic">${I(glyph,18)}${title}</span><span class="pe-current">${esc(value)}</span>${I('chevron-down',15)}`;
 const ctrl=editing?'pePick:'+mode:'edit:'+x.id;
 return B(ctrl,'pe-row',text,'',`data-mode="${mode}" aria-expanded="false"`+(editing?' aria-controls="pe-tools"':''));
}
function paymentSummary(x){
 if(x.group==='pay')return categorySummary(x.id)+panel('План',article(x));
 const blank=!hasAmount(x)&&!spent(x);
 const amount=hasAmount(x)?N(x.amount,x.currency||'AED'):'Заполнить';
 const title='Сумма платежа';
 const sub=hasAmount(x)&&x.interval>1?note(fmt(fee(x))+(x.group==='office'?' AED в среднем за месяц':' AED в месяц')):'';
 const main=`<span class="pe-maincopy"><span class="pe-label">${title}</span><span class="pe-call">${amount}<span class="pe-plus">${I(hasAmount(x)?'pencil':'plus',17)}</span></span>${sub}</span>`;
 const top=B('edit:'+x.id,'pe-open',main+(blank?paymentArt(x):''),hasAmount(x)?'Изменить сумму, '+fmt(x.amount)+' '+(x.currency||'AED'):'Заполнить '+x.title,'aria-expanded="false"');
 const rows=scheduleRow(x,'interval')+scheduleRow(x,x.group==='rent'?'range':'date')+scheduleRow(x,'note');
 const details=(x.since?note('Копим с '+dateText(x.since,false)):'')+(x.code||x.group==='rent'?deposit(x):'');
 return (blank?'':categorySummary(x.id))+panel('',top+`<div class="pe-rows">${rows}</div>`+(details?`<div class="pe-extra">${details}</div>`:''),'','pe-base'+(blank?' pe-blank':''));
}
function paymentFormBody(){
 const x=draft,isNew=modal.kind==='new',standalone=x.id===page;
 const title=isNew?({office:'Добавить билдинг',ads:'Добавить рекламу',rent:'Добавить ренткар'})[modal.key]:x.title;
 const head=standalone?'Сумма платежа':title;
 const remove=isNew?'':B('askRemove','pe-trash',I('trash-2',17),'Убрать статью');
 const controls=isNew?inputField('Название','title','Введите название'):'';
 const currency=x.group==='ads'?`<div class="ab-moneytoggle">${['AED','$'].map(s=>B('currency:'+s,'',s,'','aria-pressed="'+((x.currency||'AED')===s)+'"')).join('')}</div>`:'<span class="pe-unit">AED</span>';
 const amount=`<div class="pe-money"><input type="text" name="amount" aria-label="Сумма платежа" autocomplete="off" inputmode="numeric" enterkeyhint="done" placeholder="0" value="${hasAmount(x)?fmt(x.amount):''}">${currency}</div>`;
 const main=`<div class="pe-recap" hidden></div><div class="pe-hd"><div class="pe-cap"><h2 id="ab-sheet-title">${esc(head)}</h2>${remove}</div>${controls}${
 standalone?'':'<span class="pe-label">Сумма платежа</span>'}${
 amount}<div class="pe-monthly" role="status" hidden></div></div>`;
 const rows=`<div class="pe-rows">${scheduleRow(x,'interval',true)}${scheduleRow(x,x.group==='rent'?'range':'date',true)}
 <label class="pe-note">${I('notebook-pen',18)}<input name="note" maxlength="70" aria-label="Заметка" placeholder="Добавить заметку" value="${esc(x.note)}" autocomplete="off"></label>
 <div id="pe-tools" hidden></div></div>`;
 const buttons=`<div class="pe-buttons">${B('peCancel','ab-soft','Отмена')}${B('peDone','ab-primary',isNew?'Добавить':'Сохранить')}</div>`;
 return `<form class="ab-form pe-form">${main}${
 rows}<div class="ab-error" role="alert" hidden></div>${buttons}</form>`;
}
function paymentPeriodControl(n){
 const step=(dir,icon,aria)=>B('peNudge:'+dir,'pe-nudge',I(icon,17),aria);
 const stops=Array.from({length:12},(_,i)=>`<span data-month="${i+1}"><i></i>${i+1}</span>`).join('');
 return `<div class="pe-interval">
 <div class="pe-stepper">${step(-1,'minus','Уменьшить интервал на месяц')}<strong></strong>${step(1,'plus','Увеличить интервал на месяц')}</div>
 <div class="pe-ruler"><div class="pe-track"></div><div class="pe-stops" aria-hidden="true">${stops}</div><input type="range" min="1" max="12" value="${n}" aria-label="Интервал в месяцах"></div></div>`;
}
function underlinePeriod(n){
 const box=q('.pe-interval',sheet);if(!box)return;
 const range=q('[type=range]',box),count=q('strong',box),prev=+count.dataset.value;
 range.value=n;
 range.setAttribute('aria-valuetext',intervalName(n));
 count.textContent=intervalName(n);
 count.dataset.value=n;
 q('[data-do="peNudge:-1"]',box).disabled=n===1;
 q('[data-do="peNudge:1"]',box).disabled=n===12;
 box.style.setProperty('--point',(n-1)/11);
 for(const t of box.querySelectorAll('[data-month]')){
  t.classList.toggle('pe-on',+t.dataset.month===n);
  t.classList.toggle('pe-past',+t.dataset.month<n);
 }
 if(prev&&n!==prev&&motion()){
  count.getAnimations().forEach(a=>a.cancel());
  count.animate([{transform:'translateY('+Math.sign(n-prev)*6+'px)',opacity:.35},{transform:'none',opacity:1}],{duration:155,easing:'ease-out'});
 }
}
function previewPayment(){
 const x=draft,el=q('.pe-monthly',sheet),amountInput=q('[name=amount]',sheet);
 if(!el||!amountInput)return;
 const n=x.interval||1;
 amountInput.style.setProperty('--scale',sizeFor(Number(x.amount),x.group==='ads'?6.4:8.2));
 const monthly=x.group==='office'?'В среднем за месяц':'В месяц';
 el.hidden=!hasAmount(x)||(n===1&&x.currency!=='$'&&modal.step?.mode!=='interval');
 if(!el.hidden)el.innerHTML='<span>'+monthly+'</span>'+(fee(x)==null?'Курс недоступен':N(fee(x),'AED'));
 const recap=q('.pe-recap',sheet);
 recap.hidden=!modal.step||modal.step.mode==='interval';
 if(!recap.hidden){
  const label=x.id===page?'Сумма платежа':x.title||'Сумма платежа';
  recap.innerHTML='<span>'+esc(label)+(hasAmount(x)?N(x.amount,x.currency||'AED','ab-gold'):'<b>Не указана</b>')+'</span>'+
   (el.hidden?'':'<span>'+monthly+(fee(x)==null?'Курс недоступен':N(fee(x),'AED'))+'</span>');
 }
 for(const row of sheet.querySelectorAll('.pe-row')){
  const text=row.dataset.mode==='interval'?intervalName(n):paymentDateName(x.date,x.end);
  const copy=q('.pe-current',row);
  if(copy.textContent!==text)copy.textContent=text;
 }
 underlinePeriod(n);
}
function setPeriod(value){
 if(!Number.isInteger(value))return;
 draft.interval=Math.max(1,Math.min(12,value));previewPayment();
}
function revealPayment(el=layer){
 const area=main.getBoundingClientRect(),rect=el.getBoundingClientRect();
 const margin=9;
 const shift=rect.bottom>area.bottom+margin*.25||rect.top<area.top?
  rect.top-area.top-margin:0;
 if(Math.abs(shift)>1)main.scrollTo({top:main.scrollTop+shift,behavior:motion()?'smooth':'instant'});
}
const peEase='cubic-bezier(.2,.78,.22,1)';
function paymentMorph(target,start,entering=false){
 if(!target||!motion()||!target.animate)return;
 const end=target.getBoundingClientRect().height;
 if(start>0&&Math.abs(start-end)>1){
  const a=target.animate([{height:start+'px',overflow:'clip'},{height:end+'px',overflow:'clip'}],{duration:entering?365:295,easing:peEase});
  return a;
 }
}
function editorIn(origin){
 const form=q('.pe-form',sheet);
 if(!form||!motion())return;
 const bounds=form.getBoundingClientRect();
 if(origin?.art){
  const {copy,x,y}=origin.art;
  copy.classList.add('pe-leaving');
  copy.style.left=x+'px';copy.style.top=y+'px';layer.append(copy);
  const a=copy.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translate(14%,-32%) scale(.38) rotate(-9deg)'}],{duration:235,easing:peEase,fill:'forwards'});
  a.onfinish=()=>copy.remove();
 }
 if(origin?.title){
  const heading=q('.pe-cap h2',form);
  const dy=origin.title-(heading.getBoundingClientRect().top-bounds.top);
  heading.animate([{transform:'translateY('+dy+'px)'},{transform:'none'}],{duration:280,easing:peEase});
 }
 [q('.pe-money',form),...form.querySelectorAll('.pe-row:not([hidden]),.pe-note:not([hidden]),.pe-buttons')].forEach((el,i)=>{
  const prev=origin?.rows[el.dataset.mode||(el.matches('.pe-note')?'note':'')];
  if(prev!=null){
   const diff=prev-(el.getBoundingClientRect().top-bounds.top);
   el.animate([{transform:'translateY('+diff+'px)'},{transform:'none'}],{duration:330,easing:peEase});
   return;
  }
  el.animate([{opacity:0,transform:'translateY(7px)'},{opacity:1,transform:'none'}],{duration:225,delay:32+i*26,easing:peEase,fill:'backwards'});
 });
}
function paymentOrigin(source){
 if(!motion()||!source.matches('.pe-base'))return;
 const r=source.getBoundingClientRect(),art=q('.pe-art',source),label=q('.pe-label',source);
 const rows={};
 for(const el of source.querySelectorAll('.pe-row'))rows[el.dataset.mode]=el.getBoundingClientRect().top-r.top;
 return {rows,title:label?.getBoundingClientRect().top-r.top,
  art:art&&{copy:art.cloneNode(true),x:art.getBoundingClientRect().left-r.left,y:art.getBoundingClientRect().top-r.top}};
}
function togglePaymentHero(hero,opening){
 if(!hero)return;
 hero.getAnimations().forEach(a=>a.cancel());
 hero.hidden=false;
 const height=hero.getBoundingClientRect().height,style=getComputedStyle(hero);
 const gap=parseFloat(getComputedStyle(hero.parentElement).rowGap)||0;
 const expanded={height:height+'px',minHeight:'0px',flexGrow:0,paddingBlock:style.paddingBlockStart,opacity:1,marginBottom:'0px',transform:'none'};
 const collapsed={height:'0px',minHeight:'0px',flexGrow:0,paddingBlock:'0px',opacity:0,marginBottom:-(gap+2)+'px',transform:'scale(.975)'};
 if(!motion()||!hero.animate){hero.hidden=opening;return}
 const transition=hero.animate(opening?[expanded,collapsed]:[collapsed,expanded],{duration:320,easing:peEase});
 transition.onfinish=()=>{if(hero.isConnected)hero.hidden=opening};
}
function openPaymentEditor(trigger,keyboard){
 const source=trigger.closest('.pe-base,.ab-item')||trigger;
 const start=source.getBoundingClientRect().height,origin=paymentOrigin(source);
 const hero=source.matches('.pe-base')?q('.ab-detailpage>.ab-hero',main):null;
 modal.inline={source,scroll:main.scrollTop,disabled:[],hero};
 togglePaymentHero(hero,true);
 source.before(layer);
 source.hidden=true;
 layer.classList.add('pe-inline');
 layer.hidden=false;
 sheet.removeAttribute('aria-modal');sheet.setAttribute('role','group');
 sheet.innerHTML=paymentFormBody();previewPayment();
 // Edits are local until Save. Other routes stay in place during expansion.
 for(const button of body.querySelectorAll('button[data-do]')){
  if(layer.contains(button)||button.dataset.do==='back'||button.inert)continue;
  button.inert=true;modal.inline.disabled.push(button);
 }
 const m=modal,first=q('input',sheet);
 const follow=()=>{
  if(modal!==m||!m.inline)return;
  const h=sheet.getBoundingClientRect().height;
  if(!h||Math.abs(h-m.inline.height)<.5)return;
  const from=layer.getBoundingClientRect().height;
  m.inline.height=h;
  m.inline.anim?.cancel();
  layer.style.height=h+'px';
  const anim=m.inline.anim=paymentMorph(layer,from);
  if(anim){
   const footer=q('.pe-buttons',sheet);
   if(footer){
    footer.getAnimations().forEach(a=>a.cancel());
    footer.animate([{transform:'translateY('+(from-h)+'px)'},{transform:'none'}],{duration:295,easing:peEase});
   }
   anim.onfinish=()=>{if(modal===m&&!m.inline.hero)revealPayment()};
  }
  else if(!m.inline.hero)revealPayment();
 };
 modal.inline.height=sheet.getBoundingClientRect().height;
 layer.style.height=modal.inline.height+'px';
 if(hero)main.scrollTo({top:0,behavior:motion()?'smooth':'instant'});
 else revealPayment();
 modal.inline.anim=paymentMorph(layer,start,true);
 if(!trigger.dataset.mode||trigger.dataset.mode==='note')editorIn(origin);
 if(typeof ResizeObserver==='function'){
  modal.inline.observer=new ResizeObserver(follow);
  modal.inline.observer.observe(sheet);
 }
 modal.inline.sync=follow;
 const mode=trigger.dataset.mode;
 if(mode&&mode!=='note')openPaymentStep(mode,keyboard);
 else if(mode==='note')q('[name=note]',sheet).focus({preventScroll:true});
 else if(keyboard||matchMedia('(pointer:fine)').matches){
  first.focus({preventScroll:true});first.select();
 }
}
function detachEditor(){
 const {source,observer,anim,disabled,scroll,hero}=modal.inline;
 const start=layer.getBoundingClientRect().height;
 observer?.disconnect();anim?.cancel();
 q('.pe-leaving',layer)?.remove();
 for(const el of disabled)el.inert=false;
 source.hidden=false;layer.hidden=true;layer.style.removeProperty('height');
 layer.classList.remove('pe-inline');
 phone.append(layer);
 sheet.setAttribute('aria-modal','true');sheet.setAttribute('role','dialog');
 togglePaymentHero(hero,false);
 main.scrollTop=scroll;
 if(source.matches('.pe-base,.ab-item')){
  paymentMorph(source,start);
  const art=q('.pe-art',source);
  if(art&&motion())art.animate([{opacity:0,transform:'translate(14%,-22%) rotate(-8deg) scale(.54)'},{opacity:1,transform:'none'}],{duration:285,easing:peEase});
 }
}
function settlePayment({key,height}){
 const trigger=q('[data-do="edit:'+key+'"]',main);
 const source=trigger?.closest('.pe-base,.ab-item');
 if(!source)return;
 if(source.matches('.pe-base'))togglePaymentHero(q('.ab-detailpage>.ab-hero',main),false);
 paymentMorph(source,height);
 trigger.focus({preventScroll:true});
 if(motion())trigger.animate([{opacity:.55},{opacity:1}],{duration:220,easing:'ease-out'});
}
function openPaymentStep(mode,keyboard=false){
 if(modal.step){finishPaymentStep(true);return}
 const {interval,date,end}=draft;
 modal.step={mode,interval,date,end};
 const tools=q('#pe-tools',sheet),repeat=mode==='interval';
 const selected=q('[data-mode="'+mode+'"]',sheet),start=selected.getBoundingClientRect().top;
 for(const el of sheet.querySelectorAll('.pe-row,.pe-note'))el.hidden=el!==selected;
 selected.setAttribute('aria-expanded','true');
 tools.hidden=false;
 q('.pe-form',sheet).classList.add('pe-choosing');
 q('.pe-hd',sheet).hidden=!repeat;
 q('[data-do="peDone"]',sheet).textContent='Готово';
 if(repeat){
  tools.innerHTML=paymentPeriodControl(interval||1);
  const range=q('[type=range]',tools);
  range.addEventListener('input',()=>setPeriod(+range.value));
  if(keyboard)range.focus({preventScroll:true});
 }else{
  const calendar=mountPaymentCalendar(tools,{mode,value:date,end,period:month,today:NOW,
   onChange:(from,to)=>{draft.date=from;draft.end=to;previewPayment()}});
  if(keyboard)calendar.focus();
 }
 previewPayment();
 const distance=start-selected.getBoundingClientRect().top;
 if(motion()){
  if(distance)selected.animate([{transform:'translateY('+distance+'px)'},{transform:'none'}],{duration:250,easing:peEase});
  tools.animate([{opacity:0,transform:'translateY(-6px)',clipPath:'inset(0 0 75% 0 round 14px)'},{opacity:1,transform:'none',clipPath:'inset(0 0 0% 0 round 14px)'}],{duration:275,delay:40,fill:'backwards',easing:peEase});
  const cells=tools.querySelectorAll(repeat?'.pe-stops>span':'.pc-days>.pc-day');
  cells.forEach((cell,i)=>{
   const lag=repeat?i*8:Math.floor(i/7)*17;
   cell.animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:175,delay:75+lag,fill:'backwards',easing:peEase});
  });
 }
 modal.inline.sync();
}
function finishPaymentStep(apply){
 const {mode,interval,date,end}=modal.step;
 if(!apply)Object.assign(draft,{interval,date,end});
 const tools=q('#pe-tools',sheet),selected=q('[data-mode="'+mode+'"]',sheet);
 const start=selected.getBoundingClientRect().top;
 modal.step=null;tools.hidden=true;tools.replaceChildren();
 q('.pe-form',sheet).classList.remove('pe-choosing');
 q('.pe-hd',sheet).hidden=false;
 for(const el of sheet.querySelectorAll('.pe-row,.pe-note'))el.hidden=false;
 selected.setAttribute('aria-expanded','false');
 q('[data-do="peDone"]',sheet).textContent=modal.kind==='new'?'Добавить':'Сохранить';
 previewPayment();modal.inline.sync();
 if(motion()){
  const distance=start-selected.getBoundingClientRect().top;
  selected.animate([{transform:'translateY('+distance+'px)'},{transform:'none'}],{duration:245,easing:peEase});
  for(const el of sheet.querySelectorAll('.pe-row,.pe-note'))if(el!==selected)el.animate([{opacity:0},{opacity:1}],{duration:210,delay:60,fill:'backwards'});
 }
 selected.focus({preventScroll:true});
}
function removePrompt(ask){
 modal.removing=ask;
 if(ask){
  const text=spent(draft)?'Оплаченные расходы перейдут во «Вне плана».':draft.title;
  present('Убрать статью?',`<div class="ab-prompt">${esc(text)}</div>${B('remove','ab-danger','Убрать')}${B('cancelRemove','ab-soft','Отмена')}`);
  q('[data-do="cancelRemove"]',sheet).focus({preventScroll:true});
 }else{
  sheet.innerHTML=paymentFormBody();previewPayment();editorIn();
  q('.pe-trash',sheet)?.focus({preventScroll:true});
 }
 modal.inline.sync();
}
function exitPaymentStep(){
 if(modal.inline?.fleet)return fleetBack();
 if(modal.inline?.person)return modal.menu?personMenu(''):closePerson();
 if(modal.inline?.salary)return modal.removing?salaryConfirm(false):closeSheet();
 if(modal.removing)removePrompt(false);
 else if(modal.step)finishPaymentStep(false);
 else closeSheet();
}
function paymentAction(act,key,keyboard){
 if(modal.inline?.fleet)return fleetAction(act,key);
 if(modal.inline?.person)return personAction(act,key);
 if(modal.inline?.salary)return salaryAction(act,key);
 if(act==='peNudge')setPeriod((draft.interval||1)+Number(key));
 else if(act==='pePick')openPaymentStep(key,keyboard);
 else if(act==='peDone')modal.step?finishPaymentStep(true):commit();
 else if(act==='peCancel'||act==='cancelRemove'||act==='close')exitPaymentStep();
 else if(act==='askRemove')removePrompt(true);
 else if(act==='currency'){
  draft.currency=key;
  for(const b of sheet.querySelectorAll('.ab-moneytoggle button'))b.setAttribute('aria-pressed',String(b.dataset.do==='currency:'+key));
  previewPayment();
 }else return false;
 return true;
}

const q=(s,node=root)=>node.querySelector(s);
const phone=q('.ab-phone'), body=q('.ab-body'), head=q('.ab-header'), main=q('.ab-main'), layer=q('.ab-layer'), sheet=q('.ab-sheet');
const opts={layout:host.layout==='tiles'?'tiles':'list'};
let page='index',trail=[],tab='due',draft=null,timer,modal=null;
const hasAmount=x=>x.amount!=null&&x.amount!=='';
const esc=s=>String(s??'').replace(/[&<>"']/g,t=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[t]));
const fmt=n=>Math.abs(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,' ').replace(/^/,n<0?'−':'');
const N=(n,unit='',cls='')=>`<span class="ab-num ${cls} ${n<0?'ab-loss':''}">${fmt(n)}${unit?`<small>${unit}</small>`:''}</span>`;
const shape={simcard:'<path d="M5 4a2 2 0 0 1 2-2h7l5 5v13a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z"/><rect x="9" y="10" width="6" height="8" rx="1"/><path d="M12 14v4"/>',tickets:'<path d="M3 9V7l14-5 1.5 6M4 8h16a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2v-9a2 2 0 0 1 2-2zM8 11v1m0 3v2"/>',contact:'<rect x="2" y="5" width="20" height="14" rx="2.5"/><circle cx="9" cy="11" r="2.1"/><path d="M5.5 16c1-3 6-3 7 0m3-5H19m-3.5 4H18"/>'};
// Static Lucide 1.17.0 paths. See LUCIDE-LICENSE.txt.
Object.assign(shape,{
 "arrow-right": "<path d=\"M5 12h14\"/><path d=\"m12 5 7 7-7 7\"/>",
 "arrow-down": "<path d=\"M12 5v14\"/><path d=\"m19 12-7 7-7-7\"/>",
 "arrow-up": "<path d=\"m5 12 7-7 7 7\"/><path d=\"M12 19V5\"/>",
 "arrow-up-right": "<path d=\"M7 7h10v10\"/><path d=\"M7 17 17 7\"/>",
 "calculator": "<rect width=\"16\" height=\"20\" x=\"4\" y=\"2\" rx=\"2\"/><line x1=\"8\" x2=\"16\" y1=\"6\" y2=\"6\"/><line x1=\"16\" x2=\"16\" y1=\"14\" y2=\"18\"/><path d=\"M16 10h.01\"/><path d=\"M12 10h.01\"/><path d=\"M8 10h.01\"/><path d=\"M12 14h.01\"/><path d=\"M8 14h.01\"/><path d=\"M12 18h.01\"/><path d=\"M8 18h.01\"/>",
 "calendar-clock": "<path d=\"M16 14v2.2l1.6 1\"/><path d=\"M16 2v4\"/><path d=\"M21 7.5V6a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h3.5\"/><path d=\"M3 10h5\"/><path d=\"M8 2v4\"/><circle cx=\"16\" cy=\"16\" r=\"6\"/>",
 "calendar-days": "<path d=\"M8 2v4\"/><path d=\"M16 2v4\"/><rect width=\"18\" height=\"18\" x=\"3\" y=\"4\" rx=\"2\"/><path d=\"M3 10h18\"/><path d=\"M8 14h.01\"/><path d=\"M12 14h.01\"/><path d=\"M16 14h.01\"/><path d=\"M8 18h.01\"/><path d=\"M12 18h.01\"/><path d=\"M16 18h.01\"/>",
 "check": "<path d=\"M20 6 9 17l-5-5\"/>",
 "chevron-down": "<path d=\"m6 9 6 6 6-6\"/>",
 "chevron-up": "<path d=\"m18 15-6-6-6 6\"/>",
 "chevron-left": "<path d=\"m15 18-6-6 6-6\"/>",
 "chevron-right": "<path d=\"m9 18 6-6-6-6\"/>",
 "history": "<path d=\"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\"/><path d=\"M3 3v5h5\"/><path d=\"M12 7v5l4 2\"/>",
 "layout-grid": "<rect width=\"7\" height=\"7\" x=\"3\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"14\" y=\"14\" rx=\"1\"/><rect width=\"7\" height=\"7\" x=\"3\" y=\"14\" rx=\"1\"/>",
 "list": "<path d=\"M3 5h.01\"/><path d=\"M3 12h.01\"/><path d=\"M3 19h.01\"/><path d=\"M8 5h13\"/><path d=\"M8 12h13\"/><path d=\"M8 19h13\"/>",
 "notebook-pen": "<path d=\"M13.4 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7.4\"/><path d=\"M2 6h4\"/><path d=\"M2 10h4\"/><path d=\"M2 14h4\"/><path d=\"M2 18h4\"/><path d=\"M21.378 5.626a1 1 0 1 0-3.004-3.004l-5.01 5.012a2 2 0 0 0-.506.854l-.837 2.87a.5.5 0 0 0 .62.62l2.87-.837a2 2 0 0 0 .854-.506z\"/>",
 "pencil": "<path d=\"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z\"/><path d=\"m15 5 4 4\"/>",
 "plus": "<path d=\"M5 12h14\"/><path d=\"M12 5v14\"/>",
 "minus": "<path d=\"M5 12h14\"/>",
 "receipt-text": "<path d=\"M13 16H8\"/><path d=\"M14 8H8\"/><path d=\"M16 12H8\"/><path d=\"M4 3a1 1 0 0 1 1-1 1.3 1.3 0 0 1 .7.2l.933.6a1.3 1.3 0 0 0 1.4 0l.934-.6a1.3 1.3 0 0 1 1.4 0l.933.6a1.3 1.3 0 0 0 1.4 0l.933-.6a1.3 1.3 0 0 1 1.4 0l.934.6a1.3 1.3 0 0 0 1.4 0l.933-.6A1.3 1.3 0 0 1 19 2a1 1 0 0 1 1 1v18a1 1 0 0 1-1 1 1.3 1.3 0 0 1-.7-.2l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.934.6a1.3 1.3 0 0 1-1.4 0l-.933-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-1.4 0l-.934-.6a1.3 1.3 0 0 0-1.4 0l-.933.6a1.3 1.3 0 0 1-.7.2 1 1 0 0 1-1-1z\"/>",
 "rotate-ccw": "<path d=\"M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8\"/><path d=\"M3 3v5h5\"/>",
 "trash-2": "<path d=\"M10 11v6\"/><path d=\"M14 11v6\"/><path d=\"M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6\"/><path d=\"M3 6h18\"/><path d=\"M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2\"/>",
 "users-round": "<path d=\"M18 21a8 8 0 0 0-16 0\"/><circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M22 20c0-3.37-2-6.5-4-8a5 5 0 0 0-.45-8.3\"/>",
 "wallet": "<path d=\"M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1\"/><path d=\"M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4\"/>",
 "x": "<path d=\"M18 6 6 18\"/><path d=\"m6 6 12 12\"/>",
 "repeat-2": "<path d=\"m2 9 3-3 3 3\"/><path d=\"M13 18H7a2 2 0 0 1-2-2V6\"/><path d=\"m22 15-3 3-3-3\"/><path d=\"M11 6h6a2 2 0 0 1 2 2v10\"/>",
 "file-text": "<path d=\"M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z\"/><path d=\"M14 2v5a1 1 0 0 0 1 1h5\"/><path d=\"M10 9H8\"/><path d=\"M16 13H8\"/><path d=\"M16 17H8\"/>",
 "user-round": "<circle cx=\"12\" cy=\"8\" r=\"5\"/><path d=\"M20 21a8 8 0 0 0-16 0\"/>",
 "banknote": "<rect width=\"20\" height=\"12\" x=\"2\" y=\"6\" rx=\"2\"/><circle cx=\"12\" cy=\"12\" r=\"2\"/><path d=\"M6 12h.01M18 12h.01\"/>",
 "building-2": "<path d=\"M10 12h4\"/><path d=\"M10 8h4\"/><path d=\"M14 21v-3a2 2 0 0 0-4 0v3\"/><path d=\"M6 10H4a2 2 0 0 0-2 2v7a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-2\"/><path d=\"M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16\"/>",
 "car-front": "<path d=\"m21 8-2 2-1.5-3.7A2 2 0 0 0 15.646 5H8.4a2 2 0 0 0-1.903 1.257L5 10 3 8\"/><path d=\"M7 14h.01\"/><path d=\"M17 14h.01\"/><rect width=\"18\" height=\"8\" x=\"3\" y=\"10\" rx=\"2\"/><path d=\"M5 18v2\"/><path d=\"M19 18v2\"/>",
 "key-round": "<path d=\"M2.586 17.414A2 2 0 0 0 2 18.828V21a1 1 0 0 0 1 1h3a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h1a1 1 0 0 0 1-1v-1a1 1 0 0 1 1-1h.172a2 2 0 0 0 1.414-.586l.814-.814a6.5 6.5 0 1 0-4-4z\"/><circle cx=\"16.5\" cy=\"7.5\" r=\".5\" fill=\"currentColor\"/>",
 "house": "<path d=\"M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8\"/><path d=\"M3 10a2 2 0 0 1 .709-1.528l7-6a2 2 0 0 1 2.582 0l7 6A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z\"/>",
 "megaphone": "<path d=\"M11 6a13 13 0 0 0 8.4-2.8A1 1 0 0 1 21 4v12a1 1 0 0 1-1.6.8A13 13 0 0 0 11 14H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2z\"/><path d=\"M6 14a12 12 0 0 0 2.4 7.2 2 2 0 0 0 3.2-2.4A8 8 0 0 1 10 14\"/><path d=\"M8 6v8\"/>",
 "circle-dashed": "<path d=\"M10.1 2.182a10 10 0 0 1 3.8 0\"/><path d=\"M13.9 21.818a10 10 0 0 1-3.8 0\"/><path d=\"M17.609 3.721a10 10 0 0 1 2.69 2.7\"/><path d=\"M2.182 13.9a10 10 0 0 1 0-3.8\"/><path d=\"M20.279 17.609a10 10 0 0 1-2.7 2.69\"/><path d=\"M21.818 10.1a10 10 0 0 1 0 3.8\"/><path d=\"M3.721 6.391a10 10 0 0 1 2.7-2.69\"/><path d=\"M6.391 20.279a10 10 0 0 1-2.69-2.7\"/>",
 "folder": "<path d=\"M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z\"/>",
 "wrench": "<path d=\"M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.106-3.105c.32-.322.863-.22.983.218a6 6 0 0 1-8.259 7.057l-7.91 7.91a1 1 0 0 1-2.999-3l7.91-7.91a6 6 0 0 1 7.057-8.259c.438.12.54.662.219.984z\"/>",
 "circle-parking": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><path d=\"M9 17V7h4a3 3 0 0 1 0 6H9\"/>",
 "shield-check": "<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"/><path d=\"m9 12 2 2 4-4\"/>",
 "shopping-basket": "<path d=\"m15 11-1 9\"/><path d=\"m19 11-4-7\"/><path d=\"M2 11h20\"/><path d=\"m3.5 11 1.6 7.4a2 2 0 0 0 2 1.6h9.8a2 2 0 0 0 2-1.6l1.7-7.4\"/><path d=\"M4.5 15.5h15\"/><path d=\"m5 11 4-7\"/><path d=\"m9 11 1 9\"/>",
 "droplets": "<path d=\"M7 16.3c2.2 0 4-1.83 4-4.05 0-1.16-.57-2.26-1.71-3.19S7.29 6.75 7 5.3c-.29 1.45-1.14 2.84-2.29 3.76S3 11.1 3 12.25c0 2.22 1.8 4.05 4 4.05z\"/><path d=\"M12.56 6.6A10.97 10.97 0 0 0 14 3.02c.5 2.5 2 4.9 4 6.5s3 3.5 3 5.5a6.98 6.98 0 0 1-11.91 4.97\"/>",
 "package": "<path d=\"M11 21.73a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73z\"/><path d=\"M12 22V12\"/><polyline points=\"3.29 7 12 12 20.71 7\"/><path d=\"m7.5 4.27 9 5.15\"/>",
 "smartphone": "<rect width=\"14\" height=\"20\" x=\"5\" y=\"2\" rx=\"2\" ry=\"2\"/><path d=\"M12 18h.01\"/>",
 "wifi": "<path d=\"M12 20h.01\"/><path d=\"M2 8.82a15 15 0 0 1 20 0\"/><path d=\"M5 12.859a10 10 0 0 1 14 0\"/><path d=\"M8.5 16.429a5 5 0 0 1 7 0\"/>",
 "ellipsis": "<circle cx=\"12\" cy=\"12\" r=\"1\"/><circle cx=\"19\" cy=\"12\" r=\"1\"/><circle cx=\"5\" cy=\"12\" r=\"1\"/>",
 "truck": "<path d=\"M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2\"/><path d=\"M15 18H9\"/><path d=\"M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14\"/><circle cx=\"17\" cy=\"18\" r=\"2\"/><circle cx=\"7\" cy=\"18\" r=\"2\"/>",
 "layers": "<path d=\"M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z\"/><path d=\"M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12\"/><path d=\"M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17\"/>",
 "sparkles": "<path d=\"M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z\"/><path d=\"M20 2v4\"/><path d=\"M22 4h-4\"/><circle cx=\"4\" cy=\"20\" r=\"2\"/>",
 "files": "<path d=\"M15 2h-4a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8\"/><path d=\"M16.706 2.706A2.4 2.4 0 0 0 15 2v5a1 1 0 0 0 1 1h5a2.4 2.4 0 0 0-.706-1.706z\"/><path d=\"M5 7a2 2 0 0 0-2 2v11a2 2 0 0 0 2 2h8a2 2 0 0 0 1.732-1\"/>",
 "monitor": "<rect width=\"20\" height=\"14\" x=\"2\" y=\"3\" rx=\"2\"/><line x1=\"8\" x2=\"16\" y1=\"21\" y2=\"21\"/><line x1=\"12\" x2=\"12\" y1=\"17\" y2=\"21\"/>",
 "graduation-cap": "<path d=\"M21.42 10.922a1 1 0 0 0-.019-1.838L12.83 5.18a2 2 0 0 0-1.66 0L2.6 9.08a1 1 0 0 0 0 1.832l8.57 3.908a2 2 0 0 0 1.66 0z\"/><path d=\"M22 10v6\"/><path d=\"M6 12.5V16a6 3 0 0 0 12 0v-3.5\"/>",
 "search": "<path d=\"m21 21-4.34-4.34\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/>",
 "chevrons-up": "<path d=\"m17 11-5-5-5 5\"/><path d=\"m17 18-5-5-5 5\"/>",
 "chevrons-down": "<path d=\"m7 6 5 5 5-5\"/><path d=\"m7 13 5 5 5-5\"/>",
 "user-round-plus": "<path d=\"M2 21a8 8 0 0 1 13.292-6\"/><circle cx=\"10\" cy=\"8\" r=\"5\"/><path d=\"M19 16v6\"/><path d=\"M22 19h-6\"/>",
 "search-x": "<path d=\"m13.5 8.5-5 5\"/><path d=\"m8.5 8.5 5 5\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/><path d=\"m21 21-4.3-4.3\"/>"
});
const I=(key,size=17)=>{
 const icon=Object.hasOwn(shape,key)?shape[key]:shape.folder;
 return `<span class="ab-icon" style="--sz:${size}px" aria-hidden="true"><svg class="lucide" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${icon}</svg></span>`;
};
const B=(action,cls,inner,aria='',more='')=>`<button type="button" class="${cls}" data-do="${esc(action)}" ${aria?`aria-label="${esc(aria)}"`:''} ${more} ${permit(action)?'':'disabled data-locked'}>${inner}</button>`;
const heading=(name,aside='')=>`<div class="ab-section-title"><h2>${esc(name)}</h2>${aside?`<span>${aside}</span>`:''}</div>`;
const panel=(title,items,aside='',cls='')=>`<section class="ab-panel ${cls}">${title?heading(title,aside):''}${items}</section>`;
const code=x=>x?`<span class="ab-code">${esc(x)}</span>`:'';
const note=s=>s?`<span class="ab-note">${esc(s)}</span>`:'';
const add=(group,label)=>B('new:'+group,'ab-add',I('plus',19)+label);
const right=()=>I('chevron-right',16);
const titleOf=id=>isLedger(id)?'Расходы за месяц':id.startsWith('due-')?labels[id.slice(4)]||find(id.slice(4))?.title||'Осталось':({index:'Бюджет',left:'Осталось',daily:'Ежедневная норма РП+',history:'История',finance:'Финансы'})[id]||labels[id]||find(id)?.title||'Бюджет';
const unit='<span class="ab-unit">AED</span>';
function header(){
 head.pnFinish?.();
 const salary=page==='pay', rental=page==='office';
 if(salary&&pr.searching){head.innerHTML=paySearchHeader();return}
 const meta=isLedger(page)?titleOf(page.slice(6))+' · '+monthName(month):page==='history'?'Аренда офисов':page==='index'||page==='finance'?'':monthName(month);
 const back=trail.at(-1)?.page||'finance';
 head.innerHTML=(page==='finance'?'':B('back','ab-back',I('chevron-left',20),'Назад, '+titleOf(back)))+
 `<div class="ab-headcopy"><h1>${esc(titleOf(page))}</h1>${note(meta)}</div>`+
 (page==='index'?`<div class="ab-viewmode" role="group" aria-label="Вид разделов">${B('layout:tiles','',I('layout-grid',17),'Плитки','aria-pressed="'+(opts.layout==='tiles')+'"') }${B('layout:list','',I('list',19),'Список','aria-pressed="'+(opts.layout==='list')+'"')}</div>`:rental?B('go:history','ab-history',I('history',17)+'История'):salary?payActions():page==='rent'?fleetAccess():'');
}
function monthBar(){
 return `<div class="ab-month">${B('month:-1','',I('chevron-left',18),'Предыдущий месяц')}<span>${monthName(month)}</span>${B('month:1','',I('chevron-right',18),'Следующий месяц',month>=CURRENT?'disabled':'')}</div>`
}
function equation(data,labels3,caption='За месяц',link=false,symbols=['−','=']){
 const size=Math.max(...data.map(v=>fmt(v).length));
 return `<div class="ab-balance" style="--f-mult:${Math.min(1,7.45/size)}"><div class="ab-balhead">${caption}${unit}</div>
 <div class="ab-eq">${data.map((v,i)=>{
 const inner=`<span class="ab-label">${labels3[i]}${i===2&&link?I('arrow-up-right',15):''}</span>${N(v)}`;
 return (i?`<span class="ab-sign">${symbols[i-1]}</span>`:'')+(i===2&&link?B('go:left','ab-stat ab-result',inner):`<div class="ab-stat ${i===2?'ab-result':''}">${inner}</div>`)
 }).join('')}</div></div>`;
}
function summary(key='all',bottom=''){
 const {plan,paid,left}=totals(key);
 return panel('',equation([plan,paid,left],key==='pay'?['Фонд','Выплачено','Осталось']:['План','Потрачено','Осталось'],'За месяц',page==='index')+bottom,'','ab-summary')
}
function rateBar(){
 return B('go:daily','ab-footline',`<span>Ежедневная норма РП+</span>${N(norm().rate,'в день')}${I('arrow-up-right',16)}`);
}
function schedule(x){
 if(!x.date)return '';
 const target=x.dueDate||x.end||x.date,d=daysFromNow(target);
 const label=(x.end&&x.end!==x.date)?dateText(x.date,false)+' – '+dateText(x.end):dateText(x.date);
 const prefix=d<0&&delta(x)>0?'Не отмечен платёж за':'Платёж';
 return `<span class="ab-note ab-date">${prefix} <span class="${d<=1&&delta(x)>0?'ab-loss':d>=0&&d<=7?'ab-soon':''}">${label}</span></span>`;
}
function amountCtl(x){
 const cls=x.group!=='pay'&&spent(x)>0&&delta(x)<0?'ab-over':'';
 const sub=x.currency==='$'&&hasAmount(x)?note('= '+fmt(amount(x))+' AED'):'';
 return B('edit:'+x.id,'ab-amount '+cls,`<span>${hasAmount(x)?N(x.amount,x.currency||'AED'):'Заполнить'}${sub}</span>${I(hasAmount(x)?'pencil':'plus',14)}`,hasAmount(x)?'Изменить '+x.title+', '+fmt(x.amount)+' '+(x.currency||'AED'):'Заполнить '+x.title);
}
function deposit(x){
 const d=x.deposit,has=d?.value>0;
 return `<div class="ab-deposit"><div>Депозит${has?' '+N(d.value,'AED')+(d.since?note('С '+dateText(d.since,false)):''):`<span class="ab-subtle"> · ${d?.lost?'сгорел':'нет'}</span>`}</div>${B('deposit:'+x.id,'ab-tiny',has?'Забрать':'Внести',(has?'Забрать':'Внести')+' депозит, '+x.title)}</div>`
}
function article(x,opts={}){
 const canGo=page!==x.id, badge=code(x.code),hasDeposit=x.code||x.group==='rent';
 const detail=schedule(x)+note(x.since?'Копим с '+dateText(x.since,false):'')+note(hasAmount(x)&&x.interval>1?'Раз в '+x.interval+' мес. · '+fmt(fee(x))+' AED в месяц':'')+note(x.note);
 const label=`<span class="ab-itemtitle">${badge}${esc(x.title)}${canGo?I('chevron-right',14):''}</span>${detail}`;
 return `<div class="ab-item ${opts.nested?'ab-indented':''}"><div class="ab-itemtop">${canGo?B('go:'+x.id,'ab-copy',label,'Открыть '+x.title):`<div class="ab-copy">${label}</div>`}${amountCtl(x)}</div>${hasDeposit?deposit(x):''}</div>`;
}
function sectionLine(id,desc=''){
 const x=find(id),title=x?.title||labels[id],value=id==='outside'?totals(id).paid:totals(id).plan;
 const ico=`<span class="ab-symbol">${I(glyphs[id]||'folder',19)}</span>`;
 const price=x&&!hasAmount(x)&&x.group!=='outside'?'<span class="ab-blank">Заполнить</span>':N(value,'',x&&x.group!=='outside'&&spent(x)>0&&delta(x)<0?'ab-loss':'');
 return B('go:'+id,'ab-planrow'+(id==='outside'?' ab-offplan':''),`${ico}<span class="ab-section-name">${esc(title)}${note(desc)}</span>${price}${right()}`,title+' · '+(x&&!hasAmount(x)&&x.group!=='outside'?'Заполнить':fmt(value)+' AED'));
}
function planTile(id){
 const x=find(id),full=x?.title||labels[id],value=totals(id).plan;
 const text=id==='car'?'Автомобили':full;
 const short=({office:'Офисы',home:'Бытовые'})[id];
 const status=x&&spent(x)>0&&delta(x)<0?'ab-loss':'';
 const price=x&&!hasAmount(x)?'<span class="ab-blank">Заполнить</span>':N(value,'',status);
 return B('go:'+id,'ab-tile',`<span class="ab-tileface"><span class="ab-tileicon">${I(glyphs[id]||'folder',20)}${I('chevron-right',15)}</span><span class="ab-tiletitle">${short?`<span class="ab-normal">${esc(text)}</span><span class="ab-short">${short}</span>`:esc(text)}</span><span class="ab-price" style="--factor:${Math.min(1,7.25/fmt(value).length)}">${price}</span></span>`,full+' · '+(x&&!hasAmount(x)?'Заполнить':fmt(value)+' AED'))
}
function planContents(){
 const items=data.order;
 const tiles=opts.layout==='tiles';
 return `<div class="${tiles?'ab-grid':'ab-rows'}">${items.map(id=>tiles?planTile(id):sectionLine(id)).join('')}</div>`;
}
function blocks(){
 const outside=totals('outside').paid;
 const footer=outside?sectionLine('outside'):'';
 const viewport=`<div class="ab-planwindow"><div class="ab-scroll" role="region" aria-label="Статьи плана" data-period="${esc(month)}">${planContents()}</div><span class="ab-thumb" hidden aria-hidden="true"></span></div>`;
 return panel('План по разделам',viewport+footer,B('scroll-plan','ab-shift','<span class="ab-range"></span>'+I('arrow-down',15),'Показать следующие разделы','aria-live="off" hidden')+unit,'ab-sections');
}
function budget(){
 return monthBar()+summary('all',rateBar())+(active().rows.length?blocks():panel('',`<div class="ab-empty">Других статей ещё нет</div><div class="ab-pair">${B('copy:previous','ab-soft','Из прошлого месяца') }${B('copy:default','ab-soft','По образцу')}</div>`))+add('single','Добавить раздел')
}
function simpleLine(label,value,sub='',cls=''){
 return `<div class="ab-line ${cls} ab-record"><span>${esc(label)}${note(sub)}</span>${N(value,page==='history'?'AED':'')}</div>`
}
function buildingSchedule(x){
 if(active().legacy&&!x.date)return '';
 const when=x.date?dateText(x.date):'Указать дату';
 const days=x.date?daysFromNow(x.date):null;
 const overdue=!!(x.dueDate||x.date)&&daysFromNow(x.dueDate||x.date)<0&&delta(x)>0;
 const soon=days!==null&&days>=0&&days<=7;
 const caption=overdue?'Платёж не отмечен':'Следующий платёж';
 const tone=overdue?'ab-loss':soon||!x.date?'ab-gold':'';
 const range=!(overdue&&x.dueDate&&x.dueDate!==x.date)&&x.since&&x.date&&x.since<x.date;
 const start=range?dateText(x.since,x.since.slice(0,4)!==month.slice(0,4)):'';
 const payment=`<time class="${tone}">${overdue&&x.dueDate?dateText(x.dueDate):when}</time>`;
 const dates=range?`<span><small>Копим с</small><time>${start}</time></span><span class="bl-link" aria-hidden="true"></span><span><small>${overdue?caption:'Платёж'}</small>${payment}</span>`:
  `<span>${I('calendar-days',16)}${caption}</span>${payment}`;
 return B('edit:'+x.id,'bl-dates'+(range?' bl-span':''),dates,
  x.title+', '+(range?'копим с '+start+', ':'')+caption.toLowerCase()+', '+(overdue&&x.dueDate?dateText(x.dueDate):when),'data-mode="date" aria-expanded="false"');
}
function buildingFoot(x){
 const d=x.deposit,held=d?.value>0;
 const label=held?'Забрать':'Внести';
 const status=held?'Депозит '+N(d.value,'AED'):'<span class="bl-state">'+(d?.lost?'Депозит сгорел':'Нет депозита')+'</span>';
 const action=B('deposit:'+x.id,'bl-action',I(held?'arrow-up-right':'plus',15)+label,label+' депозит, '+x.title);
 return `<div class="bl-foot"><div><span class="bl-deposit">${I('wallet',16)}${status}</span>${held&&d.since?note('С '+dateText(d.since,false)):''}</div>${action}</div>`;
}
function buildingCard(x){
 const name=B('go:'+x.id,'bl-name',code(x.code)+'<span>'+esc(x.title)+'</span>'+right(),'Открыть '+x.title);
 const charge=hasAmount(x)?N(x.amount,'AED',spent(x)>0&&delta(x)<0?'ab-loss':''):'Заполнить';
 const edit=B('edit:'+x.id,'bl-edit',charge+I(hasAmount(x)?'pencil':'plus',15),
  hasAmount(x)?'Изменить '+x.title+', '+fmt(x.amount)+' AED':'Заполнить '+x.title);
 const extra=[hasAmount(x)&&x.interval>1?intervalName(x.interval)+' · '+fmt(fee(x))+' AED в среднем за месяц':'',x.note].filter(Boolean).map(note).join('');
 return `<article class="ab-panel ab-item bl-card" aria-label="${esc(x.code+' · '+x.title)}">
 <div class="bl-top">${name}${edit}</div>
 ${buildingSchedule(x)}${extra?'<div class="bl-more">'+extra+'</div>':''}
 ${buildingFoot(x)}
 </article>`;
}
function buildingSkyline(){
 return `<svg class="bl-skyline" aria-hidden="true" focusable="false" viewBox="0 -7 218 71" fill="none" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round">
  <g opacity=".18" stroke-width=".8">
   <path d="M0 59h13V48h5v-4h7v15h6V34h6v-5h3v5h6v17h8V38h12v16h9V31h4v-6h4v6h5v16h6V35h8v18h22V32h8v17h6V25l6-5 6 5v18h24V32h9v18h7V22h7v-6h2v6h5v28h7V36h9"/>
   <path d="M34 38v17m4-17v17m4-17v17m99-27v13m3-15v15m3-13v13m46-15v25m4-25v25m4-25v25"/>
  </g>
  <g stroke-width="1" opacity=".78">
   <path d="M3 64h18V54h12v10m2-1h13M45 60q15-6 29 0M51 57Q64 44 61 21q13 11 7 37M61 21l-1-5m0 12h6M51 57l16-4-6-31"/>
   <path d="M72 64V46h8v18m0-8h5V40l5-4 5 4v16h4v8"/>
   <path d="M102 64V51h3v-9h3V31h2v-9h2v-8h2V3m0 11v4h2v9h2v9h2v10h3v9h3v9"/>
   <path d="M114 19v42m-4-27v27m8-21v21m-12-7v7m16-3v3"/>
   <path d="M127 64h4V46h7v13h6V36l12-13v38m-12-25h12m-7 0v22m4-22v22m7 3V29l12 13v18m-12-18h12m-8 0v16m4-16v15"/>
   <path d="M174 64V51h10V37l6-4 6 4v27m1-13h9V41h6v23m0-11h6"/>
  </g>
  <g opacity=".42" stroke-width=".85">
   <path d="M58 50l7-2m-5-2 5-1m-4-3 4-1m-3-3 2-.5M87 43h5m-5 4h5m-5 4h5m-5 4h5m-5 4h5M112 25h3m-5 7h6m-8 7h10m-11 7h13m-15 7h17M186 40h8m-8 4h8m-8 4h8m-8 4h8m-8 4h8m-8 4h8"/>
   <path d="M8 62h21l6-4h8v6h30m57-3h13m2 1h26m3-4h6v6m17-5h9"/>
  </g>
 </svg>`;
}
function buildings(){
 const rows=group('office').filter(x=>x.code);
 const head=`<header class="bl-head"><div class="bl-heading"><h2>Билдинги</h2><span>${rows.length} ${plural(rows.length,'объект','объекта','объектов')}</span></div>${buildingSkyline()}</header>`;
 return `<section class="bl-list" aria-label="Билдинги">${head}${rows.map(buildingCard).join('')}${add('office','Добавить билдинг')}</section>`;
}
function rental(){
 if(page==='office')return summary('office',reserve()?`<div class="ab-footline ab-static"><span>${esc(labels.reserve)}</span>${N(reserve(),'AED','ab-gold')}</div>`:'')+
 group('office').filter(x=>!x.code).map(x=>panel('',article(x))).join('')+
 buildings();
 if(page==='rent')return rentalPage();
 return categorySummary(page)+panel('Виды рекламы',group(page).map(x=>article(x)).join('')||'<div class="ab-empty">Статей пока нет</div>', '', 'ab-contracts')+recentPayments(page,2)+add(page,'Добавить рекламу')
}
function rentHistory(){
 const periods=new Map();
 for(const item of [...active().history].sort((a,b)=>b.month.localeCompare(a.month)||b.op.date.localeCompare(a.op.date))){
  if(!periods.has(item.month))periods.set(item.month,[]);
  periods.get(item.month).push(item);
 }
 const chunks=[...periods].map(([m,items])=>`<h2 class="ab-month-label">${monthName(m)}</h2>`+
  panel('',items.map(({code,title,op})=>simpleLine((code?code+' · ':'')+title,op.value,dateText(op.date,false)+' · '+op.how.toLowerCase())).join(''),'','ab-history-month'));
 return chunks.join('')||panel('','<div class="ab-empty">Платежей пока нет</div>')
}
function articleDetail(x){
 const outside=x.group==='outside';
 const top=outside?panel('',`<div class="ab-funds"><div class="ab-remainder"><span>Потрачено вне плана</span>${N(spent(x),'AED','ab-gold')}</div></div>`,'','ab-hero ab-unplanned'):paymentSummary(x);
 const ops=x.ops.map((p,i)=>{
  const meta=x.ops.length===1?paymentDetails(p):note([dateText(p.date,false),p.who,p.how.toLowerCase()].filter(Boolean).join(' · '));
  return `<div class="ab-op"><div class="ab-opline"><span>${esc(p.desc||x.title)}</span>${N(p.value,'AED')}</div>${meta}<div class="ab-opbuttons">${B('check:'+i,'',I('receipt-text',16)+'Чек')}${B('dropop:'+i,'',I('x',15)+'Убрать')}</div></div>`
 }).join('');
 return top+(x.group==='rent'?panel('',rentalVehicles(x,true),'','rf-detail'):'')+panel('Расходы',ops||noPayments(true),'','ab-transactions')
}
function draw(dir=0,scroll=main.scrollTop,anchor=planPosition()){
 dailyDraft=null;releasePlan();releaseDaily();
 resetPayView();
 header();
 const detail=find(page);
 const view=overviewPages.includes(page)?category():isLedger(page)?ledger():page.startsWith('due-')?dueDetail():page==='index'?budget():page==='left'?remaining():page==='daily'?daily():page==='pay'?payroll():page==='history'?rentHistory():['office','rent','ads'].includes(page)?rental():articleDetail(find(page));
 main.innerHTML=`<div class="ab-page ab-p-${page}${overviewPages.includes(page)?' ab-overview':detail?' ab-detailpage':''}">${view}</div>`;
 main.scrollTop=scroll;
 if(page==='index')mountPlan(anchor);
 if(page==='daily'||page==='left'||page.startsWith('due-'))mountDaily();
 if(dir&&motion())main.firstElementChild.animate([{transform:'translateX('+dir*28+'px)',opacity:.42},{transform:'none',opacity:1}],{duration:225,easing:'cubic-bezier(.2,.72,.22,1)'});
}

// Only presentation state. The role and its monthly allocation come from the same records.
const pr={period:null,closed:new Set(),searching:false,query:'',y:0,previous:null};
const payCode=i=>active().districts[i].code;
const payText=s=>String(s).toLocaleLowerCase('ru').replace(/ё/g,'е').trim();
function resetPayView(){
 // Any real redraw (including a refreshed salary or updated permissions) invalidates the saved view.
 pr.previous=null;
 if(page==='pay'&&pr.period===month)return;
 pr.period=page==='pay'?month:null;
 pr.closed.clear();pr.searching=false;pr.query='';pr.y=0;
 if(page==='pay'){
  const present=new Set(staffList().map(x=>x.role));
  if(present.size>1)pr.closed=present;
 }
}
function payActions(){
 const search=B('paySearch','pr-magnify',I('search',19),'Найти сотрудника');
 const add=B('new:pay','pr-new',I('plus',17)+'Добавить','Добавить человека','aria-expanded="false"');
 return '<div class="pr-actions">'+search+add+'</div>';
}
function paySearchHeader(){
 return `<div class="pr-search" role="search">${I('search',18)}
 <input type="text" enterkeyhint="search" autocomplete="off" autocorrect="off" spellcheck="false" maxlength="100"
  aria-label="Поиск сотрудников" placeholder="Имя, роль или район" value="${esc(pr.query)}">
 ${B('clearSearch','pr-clear',I('x',16),'Очистить поиск',pr.query?'':'hidden')}</div>${B('closeSearch','pr-cancel','Отмена')}`;
}
function payMatches(rows,query){
 const words=payText(query).split(/\s+/u).filter(Boolean);
 if(!words.length)return rows;
 return rows.filter(x=>{
  const location=x.role===3?payCode(x.district)+' '+districts[x.district]:'';
  const text=payText([x.title,roles[x.role],location].join(' '));
  return words.every(word=>text.includes(word));
 });
}
function staffRow(x){
 const name=x.title.trim(),words=name.split(/\s+/u);
 const initials=([...words[0]][0]||'')+(words.length>1?[...words.at(-1)][0]:'');
 const avatar=[...name].length<=2?I('user-round',17):esc(initials.toLocaleUpperCase('ru'));
 const grip=pr.searching?'<span class="ab-initial pr-static" aria-hidden="true"><span class="ab-avatar">'+avatar+'</span></span>':B('grip:'+x.id,'ab-initial','<span class="ab-avatar" aria-hidden="true">'+avatar+'</span>','Порядок, '+name);
 const filled=x.amount!=null&&x.amount!=='',usd=x.currency==='$';
 const meta=[x.note,usd&&filled&&FX?'Курс '+String(FX).replace('.',','):''].filter(Boolean).join(' · ');
 const money=filled?N(x.amount,x.currency||'AED'):'<span class="ab-blank">Заполнить</span>';
 const equivalent=usd&&filled&&amount(x)!=null?note('= '+fmt(amount(x))+' AED'):'';
 const partial=x.workedDays==null||x.planned==null?'':note('за '+x.workedDays+' дн. = '+fmt(x.planned)+' AED');
 const content=`<span class="ab-identity"><span class="ab-staffname">${esc(name)}</span>${note(meta)}</span>
  <span class="ab-paynum">${money}${equivalent}</span>
  <span class="ab-editmark">${I(filled?'pencil':'plus',15)}</span>${partial?'<span class="ab-prorated">'+partial+'</span>':''}`;
 const edit=B('edit:'+x.id,'ab-employee'+(filled&&fmt(x.amount).length>10?' ab-largepay':''),content,'','aria-expanded="false"');
 return `<div class="ab-staff" data-person="${esc(x.id)}">${grip}${edit}</div>`;
}
function payCards(r,members){
 return r===3?districts.map((d,i)=>{
  const people=members.filter(x=>x.district===i);
  return people.length?`<div class="ab-region">${code(payCode(i))}${esc(d)}</div>`+people.map(staffRow).join(''):'';
 }).join(''):members.map(staffRow).join('');
}
function payGroup(r,members,fund){
 const total=sum(members,budgeted),count=members.length;
 const open=pr.searching||!pr.closed.has(r);
 const districtRows=open?payCards(r,members):'';
 const share=fund?Math.max(0,Math.min(1,total/fund)):0;
 const groupLabel=roles[r]+', '+count+' '+plural(count,'человек','человека','человек')+', фонд '+fmt(total)+' AED';
 const line=`<span class="pr-role"><span>${esc(roles[r])}</span><span class="pr-count">${count}</span></span>${N(total,'AED')}`;
 const part=fund?`<span class="pr-share"><span><span class="pr-share-inner"><span class="pr-track"><span style="--share:${share}"></span></span><span>${esc(percentage(total,fund))} фонда</span></span></span></span>`:'';
 const h=pr.searching?`<div class="pr-title">${line}</div>`:B('payRole:'+r,'pr-title',
  `<span class="pr-line">${line}${I('chevron-down',17)}</span>`+part,groupLabel+(fund?', '+percentage(total,fund)+' фонда':''),'aria-expanded="'+open+'"');
 return `<section class="ab-panel ab-roster" data-role="${r}">${h}
 <div class="pr-fold" aria-hidden="${!open}"${open?'':' inert'}><div><div class="pr-cards">${districtRows}</div></div></div></section>`;
}
// A single mark for the entire team. Keep the individual avatars for people.
const payTeamMark=`<svg class="pr-team" viewBox="0 0 38 28" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
 <g opacity=".64"><circle cx="7.8" cy="11" r="3.3"/><path d="M1.5 22v-1a6.3 6.3 0 0 1 8.7-4.1"/>
 <circle cx="30.2" cy="11" r="3.3"/><path d="M36.5 22v-1a6.3 6.3 0 0 0-8.7-4.1"/></g>
 <circle cx="19" cy="8.25" r="4.85"/><path d="M10 24.5v-1a9.06 8.1 0 0 1 18 0v1"/>
</svg>`;
function payRoster(){
 const staff=staffList(),rows=payMatches(staff,pr.query);
 if(!rows.length){
  const message=staff.length?'Никого не нашли':'Пока нет сотрудников';
  const hint=staff.length?'Проверьте имя, роль или район':'Нажмите «Добавить», чтобы указать имя и оклад';
  return `<div class="pr-empty">${I(staff.length?'search-x':'users-round',30)}<h2>${message}</h2>${note(hint)}</div>`;
 }
 const fund=totals('pay').plan;
 const roleIds=roles.map((_,r)=>r).filter(r=>rows.some(x=>x.role===r));
 const allClosed=roleIds.every(r=>pr.closed.has(r));
 const label=pr.searching&&pr.query.trim()?'Найдено '+rows.length+' из '+staff.length:'Сотрудники';
 const count=pr.searching&&pr.query.trim()?'':'<span class="pr-total">'+staff.length+'</span>';
 const toggle=roleIds.length>1&&!pr.searching?B('payFold','pr-toggle',
  '<span>'+(allClosed?'Развернуть все':'Свернуть все')+'</span>'+I('chevrons-up',16),'','aria-expanded="'+!allClosed+'"'):'';
 const heading=`<div class="pr-toolbar"><h2>${payTeamMark}${label}${count}</h2>${toggle}</div>`;
 return heading+roleIds.map(r=>payGroup(r,rows.filter(x=>x.role===r),fund)).join('');
}
function payroll(){
 const balance=pr.searching?'':categorySummary('pay',totals('pay'),'Осталось выплатить');
 return balance+'<div class="pr-list">'+payRoster()+'</div>';
}
function togglePayroll(key){
 if(pr.searching)return;
 const buttons=Array.from(main.querySelectorAll('button.pr-title'));
 const changeAll=key==null;
 const expand=!buttons.some(b=>b.getAttribute('aria-expanded')==='true');
 let mounted=false;
 for(const b of buttons){
  const r=Number(b.parentElement.dataset.role);
  if(!changeAll&&r!==key)continue;
  const open=changeAll?expand:pr.closed.has(r);
  if(open)pr.closed.delete(r);else pr.closed.add(r);
  b.setAttribute('aria-expanded',String(open));
  const fold=b.nextElementSibling;
  const cards=q('.pr-cards',fold);
  if(open&&!cards.firstElementChild){
   cards.innerHTML=payCards(r,staffList().filter(x=>x.role===r));
   mounted=true;
  }
  fold.inert=!open;
  fold.setAttribute('aria-hidden',String(!open));
  fold.ontransitionend=null;
  if(open&&!changeAll)revealPayGroup(b,fold);
 }
 if(mounted){}
 const toggle=q('.pr-toggle',main);
 if(toggle){
  const open=buttons.some(b=>b.getAttribute('aria-expanded')==='true');
  toggle.setAttribute('aria-expanded',String(open));
  q('span',toggle).textContent=open?'Свернуть все':'Развернуть все';
 }
 if(changeAll)main.scrollTo({top:0,behavior:motion()?'smooth':'instant'});
}
function revealPayGroup(button,fold){
 // Only scroll if the opened group would otherwise show no complete first row.
 const start=main.scrollTop;
 const reveal=()=>{
  if(!main.contains(fold)||fold.inert||Math.abs(start-main.scrollTop)>1)return;
  const first=q('.ab-staff',fold);
  if(!first)return;
  const bounds=main.getBoundingClientRect(),top=button.getBoundingClientRect().top;
  if(first.getBoundingClientRect().bottom<=bounds.bottom-6)return;
  const target=top-bounds.top-q('.pr-toolbar',main).offsetHeight;
  if(target>1)main.scrollBy({top:target,behavior:motion()?'smooth':'instant'});
 };
 if(!motion()){reveal();return}
 fold.ontransitionend=e=>{
  if(e.target!==fold||e.propertyName!=='grid-template-rows')return;
  fold.ontransitionend=null;reveal();
 };
}
function showPaySearch(open){
 if(page!=='pay'||open===pr.searching)return;
 if(open){pr.y=main.scrollTop;pr.previous=main.firstElementChild}
 pr.searching=open;pr.query='';
 if(open){
  header();main.innerHTML='<div class="ab-page ab-p-pay">'+payroll()+'</div>';
  main.scrollTop=0;
 }else if(pr.previous){
  header();main.replaceChildren(pr.previous);pr.previous=null;
  main.scrollTop=pr.y;
 }else draw(0,pr.y);
 q(open?'.pr-search input':'.pr-magnify',head)?.focus({preventScroll:true});
}
function filterPay(input){
 if(!pr.searching||input.value===pr.query)return;
 pr.query=input.value;
 q('.pr-clear',head).hidden=!pr.query;
 q('.pr-list',main).innerHTML=payRoster();
 main.scrollTop=0;
}

// The employee row owns the editor. The amount and avatar share the same
// coordinates on both sides of the transition, even in a filtered roster.
function salaryFields(row){
 const original=q('.ab-avatar',row).outerHTML;
 const unit=draft.currency||'AED';
 const title=esc(draft.title);
 return `<div class="ps-top">
  <span class="ps-portrait" aria-hidden="true">${original}</span>
  <div class="ab-identity"><span class="ab-staffname" id="ab-sheet-title">${title}</span>${note(draft.note)}</div>
  ${B('close','ps-close',I('x',17),'Отменить изменение оклада')}
 </div>
 <div class="ps-tools">
  <form class="ps-form" novalidate>
   <div class="ps-label"><label for="ps-amount">Оклад</label><span class="ps-info" aria-live="polite"></span></div>
   <div class="ps-money">
    <input id="ps-amount" type="text" name="amount" inputmode="numeric" autocomplete="off" enterkeyhint="done" value="${draft.amount===''?'':fmt(draft.amount)}" placeholder="0" aria-describedby="ps-error">
    <div class="ps-unit" role="group" aria-label="Валюта оклада">
     ${['AED','$'].map(s=>B('currency:'+s,'',s,s==='AED'?'Дирхамы':'Доллары','aria-pressed="'+(s===unit)+'"')).join('')}
    </div>
   </div>
   <div class="ps-actions">
    ${B('askRemove','ps-trash',I('trash-2',17),'Убрать из зарплат')}
    ${B('commit','ps-save',I('check',17)+'Сохранить','','disabled')}
   </div>
  </form>
  <div class="ps-confirm" hidden>
   <div><h3>Убрать из зарплат?</h3>${note('Прошлые выплаты сохранятся.')}</div>
   <div class="ps-actions">${B('cancelRemove','ab-soft','Отмена')}${B('remove','ab-danger','Убрать')}</div>
  </div>
  <div id="ps-error" class="ab-error" role="alert" hidden></div>
 </div>`;
}
function salaryChanged(original,value,unit){
 return Number.isSafeInteger(value)&&value>=0&&value<=99999999&&
  (value!==original.amount||unit!==(original.currency||'AED'));
}
function refreshSalary(){
 if(modal?.inline?.person)return refreshPerson();
 const src=find(modal.key),unit=draft.currency||'AED',usd=unit==='$';
 const valid=!draft.invalidAmount&&(!usd||!!FX);
 const changed=salaryChanged(src,draft.amount,unit);
 const info=q('.ps-info',sheet);
 info.textContent=usd&&!FX?'Курс недоступен':
  !valid||draft.amount===''?'':usd?'× '+String(FX).replace('.',',')+' ≈ '+fmt(Math.round(draft.amount*FX))+' AED':
  changed&&src.amount!=null?'Было '+fmt(src.amount)+' '+(src.currency||'AED'):'';
 q('.ps-save',sheet).disabled=!valid||!changed;
}
function salaryInput(input,inputType=''){
 const raw=input.value,digits=raw.replace(/\D/g,'');
 const bad=!/^[0-9 \u00a0\u202f]*$/.test(raw)||digits.length>8;
 draft.invalidAmount=bad;input.setAttribute('aria-invalid',String(bad));
 if(!bad){
  const after=raw.slice(input.selectionStart).replace(/\D/g,'').length;
  draft.amount=digits?Number(digits):'';
  const formatted=digits?fmt(draft.amount):'';
  if(raw!==formatted){
   input.value=formatted;
   let index=formatted.length,rest=after;
   while(index>0&&rest)if(/\d/.test(formatted[--index]))rest--;
   // Move over a reinserted group separator in the direction of deletion.
   if(inputType==='deleteContentBackward'&&index>0&&/\s/.test(formatted[index-1]))index--;
   input.setSelectionRange(index,index);
  }
 }
 refreshSalary();
 if(bad)fail('Введите от 1 до 8 цифр без знака');
 else q('.ab-error',sheet).hidden=true;
}
function salaryAction(action,key){
 if(action==='currency'){
  if(draft.currency===key)return true;
  draft.currency=key;
  for(const b of sheet.querySelectorAll('.ps-unit button'))b.setAttribute('aria-pressed',String(b.dataset.do==='currency:'+key));
  if(!draft.invalidAmount)q('.ab-error',sheet).hidden=true;
  refreshSalary();
 }else if(action==='askRemove'||action==='cancelRemove')salaryConfirm(action==='askRemove');
 else if(action==='close')exitPaymentStep();
 else if(action==='commit')submitForm();
 else if(action==='remove'&&modal.removing)removeRow();
 return true;
}
function salaryConfirm(ask){
 modal.removing=ask;
 const field=q('.ps-form',sheet),warning=q('.ps-confirm',sheet);
 field.hidden=ask;warning.hidden=!ask;
 const error=q('.ab-error',sheet);
 error.hidden=ask||!draft.invalidAmount;
 if(!error.hidden)error.textContent='Введите от 1 до 8 цифр без знака';
 const focus=q(ask?'[data-do="cancelRemove"]':'.ps-trash',sheet);
 focus.focus({preventScroll:true});
 if(motion())(ask?warning:field).animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:170,easing:peEase});
 fitSalary(modal.inline);
}
// Follow the bottom edge only while it would otherwise disappear behind
// navigation or the keyboard. Native scrolling always takes precedence.
function fitSalary(state){
 if(modal?.inline!==state||!state.source.isConnected)return;
 const bounds=main.getBoundingClientRect(),card=state.source.getBoundingClientRect();
 const top=Math.max(bounds.top,q('.pr-toolbar',main).getBoundingClientRect().bottom)+6;
 const bottom=bounds.bottom-7;
 const size=bottom-top;
 if(size<=0)return;
 let target=card;
 if(card.height>size)target=q(modal.removing?'.ps-confirm':'.ps-money',sheet).getBoundingClientRect();
 const dy=target.top<top?target.top-top:target.bottom>bottom?Math.min(target.bottom-bottom,target.top-top):0;
 if(Math.abs(dy)<.6)return;
 main.scrollTop+=dy;state.adjusted=main.scrollTop;
}
function salaryHeight(row,oldHeight,opening){
 const height=row.getBoundingClientRect().height;
 if(!motion()||Math.abs(height-oldHeight)<1)return;
 return row.animate([{height:oldHeight+'px'},{height:height+'px'}],{duration:opening?360:300,easing:peEase});
}
function openSalary(trigger){
 const row=trigger.closest('.ab-staff');
 row.psFinish?.();
 const start=row.getBoundingClientRect(),value=q('.ab-paynum .ab-num',row)?.getBoundingClientRect();
 const state=modal.inline={salary:true,source:row,original:[...row.childNodes],disabled:[],scroll:main.scrollTop};
 const content=salaryFields(row);
 row.classList.add('ps-editing');
 row.replaceChildren(layer);layer.classList.add('ps-inline');layer.hidden=false;
 sheet.setAttribute('role','group');sheet.removeAttribute('aria-modal');sheet.innerHTML=content;
 for(const el of body.querySelectorAll('button[data-do],.pr-search input')){
  if(layer.contains(el)||el.dataset.do==='back'||el.inert)continue;
  el.inert=true;state.disabled.push(el);
 }
 refreshSalary();
 const input=q('#ps-amount',sheet);
 const dest=input.getBoundingClientRect(),inset=parseFloat(getComputedStyle(input).paddingLeft);
 const needsFollow=row.getBoundingClientRect().bottom>main.getBoundingClientRect().bottom-7;
 state.anim=salaryHeight(row,start.height,true);
 if(state.anim){
  const close=q('.ps-close .ab-icon',sheet);
  close.animate([{transform:'rotate(-50deg) scale(.68)',opacity:.4},{transform:'none',opacity:1}],{duration:255,easing:peEase});
  const left=value?value.left-dest.left-inset:0;
  const top=value?value.top+value.height/2-dest.top-dest.height/2:-9;
  input.animate([{transform:`translate(${left}px,${top}px) scale(.82)`,opacity:value?1:0},{transform:'none',opacity:1}],{duration:320,easing:peEase});
  q('.ps-label',sheet).animate([{opacity:0},{opacity:1}],{duration:165,delay:65,fill:'backwards'});
  q('.ps-unit',sheet).animate([{opacity:0,transform:'translateX(9px)'},{opacity:1,transform:'none'}],{duration:220,delay:68,easing:peEase,fill:'backwards'});
  q('.ps-actions',sheet).animate([{opacity:0,transform:'translateY(-7px)'},{opacity:1,transform:'none'}],{duration:220,delay:90,easing:peEase,fill:'backwards'});
  state.anim.onfinish=()=>{state.observer?.unobserve(row);fitSalary(state)};
 }
 input.focus({preventScroll:true});input.select();
 if(typeof ResizeObserver==='function'){
  state.observer=new ResizeObserver(()=>fitSalary(state));
  if(needsFollow&&state.anim)state.observer.observe(row);
  state.observer.observe(sheet);state.observer.observe(main);
 }
 fitSalary(state);
}
function closeSalary(saved){
 const state=modal.inline,{source,scroll,adjusted,original}=state;
 const id=modal.key,removing=modal.removing;
 const height=source.getBoundingClientRect().height,y=main.scrollTop;
 const tools=q('.ps-tools',sheet),offset=tools.offsetTop;
 const restore=adjusted!=null&&Math.abs(adjusted-y)<3;
 state.observer?.disconnect();state.anim?.cancel();
 for(const node of state.disabled)node.inert=false;
 sheet.replaceChildren();sheet.setAttribute('role','dialog');sheet.setAttribute('aria-modal','true');
 layer.hidden=true;layer.classList.remove('ps-inline');phone.append(layer);
 source.classList.remove('ps-editing');source.replaceChildren(...original);
 modal=null;draft=null;lastFocus=null;queueMicrotask(scheduleSync);
 let row=source;
 if(saved){
  // The server's fresh snapshot also owns the totals, the FX equivalent,
  // the rest of the search results and the permissions on each control.
  pr.previous=null;
  const current=main.firstElementChild;
  const fragment=document.createElement('template');fragment.innerHTML=payroll();
  const replacement=fragment.content.querySelector('[data-person="'+id+'"]');
  if(replacement){source.replaceChildren(...replacement.childNodes);replacement.replaceWith(source)}
  else row=null;
  current.replaceChildren(fragment.content);
  if(!pr.searching){header();}
  q('.ab-scale',main)?.getAnimations().forEach(a=>a.finish());
 }
 if(!row||removing){
  main.scrollTop=scroll;
  (q('.pr-search input',head)||q('.pr-toggle',main)||q('.pr-title',main)||q('.pr-new',head))?.focus({preventScroll:true});
  if(saved&&removing)notify('Сотрудник убран из зарплат');
  return;
 }
 const button=q('.ab-employee',row);
 button.focus({preventScroll:true});
 const collapse=salaryHeight(row,height,false);
 if(collapse){
  row.classList.add('ps-fold');
  tools.inert=true;tools.setAttribute('aria-hidden','true');
  for(const el of tools.querySelectorAll('[id],[data-do],[name]')){
   el.removeAttribute('id');el.removeAttribute('data-do');el.removeAttribute('name');
  }
  tools.style.top=offset+'px';row.append(tools);
  tools.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-8px)'}],{duration:145,easing:'ease-out',fill:'forwards'});
  q('.ab-editmark',row).animate([{opacity:.25,transform:'rotate(45deg) scale(.72)'},{opacity:1,transform:'none'}],{duration:225,easing:peEase});
  q('.ab-paynum',row).animate([{opacity:0,transform:'translateY(10px)',color:'var(--gold)'},{opacity:1,transform:'none'}],{duration:240,delay:45,easing:peEase,fill:'backwards'});
  const finish=()=>{
   if(row.psFinish!==finish)return;
   delete row.psFinish;tools.remove();row.classList.remove('ps-fold');
   collapse.cancel();
  };
  row.psFinish=finish;collapse.oncancel=collapse.onfinish=finish;
 }
 main.scrollTop=y;
 if(restore)main.scrollTo({top:scroll,behavior:collapse?'smooth':'instant'});
}

// The header keeps its own height and hands its lower edge to the opened card.
// The list remains mounted, including its exact offset and the expanded groups.
function personFields(){
 return `<div class="pn-card">
  <div class="pn-top">
   <h2 id="ab-sheet-title">Новый сотрудник</h2>
   ${B('close','pn-close',I('plus',19),'Отменить добавление')}
  </div>
  <form class="pn-body" novalidate>
   <label class="pn-name">
    <span class="ab-avatar" aria-hidden="true">${I('user-round',17)}<span></span></span>
    <input name="title" aria-label="Имя" placeholder="Имя сотрудника" maxlength="70" autocomplete="off" autocapitalize="words" enterkeyhint="next">
   </label>
   <div class="pn-pickers">${personPickers()}</div>
   <div class="pn-pay">
    <div class="ps-label"><label for="pn-amount">Оклад</label><span class="ps-info" aria-live="polite"></span></div>
    <div class="ps-money">
     <input id="pn-amount" name="amount" type="text" inputmode="numeric" autocomplete="off" enterkeyhint="done" placeholder="0" aria-describedby="pn-error">
     <div class="ps-unit" role="group" aria-label="Валюта оклада">
      ${['AED','$'].map(s=>B('currency:'+s,'',s,s==='AED'?'Дирхамы':'Доллары','aria-pressed="'+(s===draft.currency)+'"')).join('')}
     </div>
    </div>
   </div>
   <div class="ab-error" role="alert" id="pn-error" hidden></div>
   ${B('commit','pn-save',I('user-round-plus',18)+'Добавить','','disabled')}
  </form>
 </div>`;
}
function personPickers(){
 const row=(key,label,values)=>{
  const open=modal.menu===key,idx=draft[key];
  const line=`<span>${label}</span><span>${esc(values[idx]||'Нет районов')}</span>${I('chevron-down',15)}`;
  const menu=open?`<div class="pn-options" role="group" aria-label="${label}">${values.map((v,i)=>
   B('choose:'+i,'',`<span>${esc(v)}</span>${i===idx?I('check',16):''}`,'','aria-pressed="'+(i===idx)+'"')
  ).join('')}</div>`:'';
  return '<div class="pn-select">'+B('menu:'+key,'pn-line',line,'','aria-expanded="'+open+'"'+(values.length?'':' disabled'))+menu+'</div>';
 };
 return row('role','Роль',roles)+(draft.role===3?row('district','Район',districts.map((d,i)=>payCode(i)+' · '+d)):'');
}
function refreshPerson(){
 const usd=draft.currency==='$',empty=draft.amount==='',noDistrict=draft.role===3&&!districts[draft.district];
 q('.ps-info',sheet).textContent=usd&&!FX?'Курс недоступен':
  draft.invalidAmount?'':empty?'Необязательно':usd?'× '+String(FX).replace('.',',')+' ≈ '+fmt(Math.round(draft.amount*FX))+' AED':'';
 q('.pn-save',sheet).disabled=!!(modal.menu||!draft.title.trim()||draft.invalidAmount||noDistrict||(usd&&!FX));
}
function personInput(input,type){
 if(input.name==='amount')return salaryInput(input,type);
 draft.title=input.value;
 const words=draft.title.trim().split(/\s+/u);
 const initials=(([...words[0]][0]||'')+(words.length>1?[...words.at(-1)][0]:'')).toLocaleUpperCase('ru');
 const glyph=q('.ab-avatar .ab-icon',sheet),text=q('.ab-avatar>span:last-child',sheet);
 if(initials!==text.textContent){
  text.textContent=initials;glyph.hidden=!!initials;
  if(motion())text.animate([{opacity:.35,transform:'scale(.85)'},{opacity:1,transform:'none'}],{duration:175,easing:peEase});
 }
 if(!draft.invalidAmount)q('.ab-error',sheet).hidden=true;
 refreshPerson();
}
function personReveal(el){
 const area=q('.pn-body',sheet);
 if(!el||!area||area.scrollHeight<=area.clientHeight)return;
 const box=area.getBoundingClientRect(),r=el.getBoundingClientRect();
 if(r.top<box.top+5)area.scrollTop+=r.top-box.top-5;
 else if(r.bottom>box.bottom-5)area.scrollTop+=Math.min(r.top-box.top-5,r.bottom-box.bottom+5);
}
function personMenu(next){
 const host=q('.pn-pickers',sheet),old=modal.menu;
 const start=host.getBoundingClientRect().height;
 modal.inline.pick?.cancel();
 modal.menu=next;host.innerHTML=personPickers();
 refreshPerson();
 const menu=q('.pn-options',host);
 const target=menu?q('[aria-pressed="true"]',menu):q('[data-do="menu:'+(old||'role')+'"]',host);
 target?.focus({preventScroll:true});
 if(menu&&target)menu.scrollTop=target.offsetTop-(menu.clientHeight-target.offsetHeight)/2;
 const end=host.getBoundingClientRect().height;
 const reveal=()=>{
  if(modal?.inline?.person&&target?.isConnected)personReveal(menu||target);
 };
 if(!motion()||Math.abs(end-start)<1){reveal();return}
 const animation=modal.inline.pick=host.animate([{height:start+'px'},{height:end+'px'}],{duration:245,easing:peEase});
 animation.onfinish=reveal;
 if(menu)menu.animate([{opacity:0,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],{duration:175,easing:peEase});
}
function personAction(act,key){
 if(act==='currency')return salaryAction(act,key);
 if(act==='menu'){
  if(key==='district'||key==='role')personMenu(modal.menu===key?'':key);
 }else if(act==='choose'&&modal.menu){
  const index=Number(key),options=modal.menu==='role'?roles:districts;
  if(!Number.isInteger(index)||!options[index])return true;
  draft[modal.menu]=index;
  if(!draft.invalidAmount)q('.ab-error',sheet).hidden=true;
  personMenu('');
 }else if(act==='close')exitPaymentStep();
 else if(act==='commit')submitForm();
 return true;
}
function personSpace(){
 return Math.max(0,layer.getBoundingClientRect().bottom-head.getBoundingClientRect().bottom);
}
function personOrigin(trigger,card,cross){
 const pill=trigger.getBoundingClientRect(),surface=card.getBoundingClientRect();
 const plus=q('.ab-icon',trigger).getBoundingClientRect(),x=cross.getBoundingClientRect();
 const left=Math.max(0,pill.left-surface.left),top=pill.top+3-surface.top;
 const dx=plus.left+plus.width/2-x.left-x.width/2,dy=plus.top+plus.height/2-x.top-x.height/2;
 const round=getComputedStyle(card).borderTopLeftRadius;
 return {
  small:`inset(${Math.max(0,top)}px 0px ${Math.max(0,surface.bottom-pill.bottom+3)}px ${left}px round 12px)`,
  full:`inset(0px 0px 0px 0px round ${round})`,
  plus:`translate(${dx}px,${dy}px) rotate(0deg)`,
  cross:'translate(0px,0px) rotate(45deg)'
 };
}
function openPerson(trigger){
 head.pnFinish?.();
 const state=modal.inline={person:true,trigger,scroll:main.scrollTop,disabled:[]};
 for(const node of [...head.children,main]){
  if(!node.inert){node.inert=true;state.disabled.push(node)}
 }
 trigger.setAttribute('aria-expanded','true');
 head.classList.add('pn-active');head.append(layer);
 layer.classList.add('pn-inline');layer.hidden=false;
 sheet.setAttribute('role','group');sheet.removeAttribute('aria-modal');
 sheet.innerHTML=personFields();refreshPerson();
 const card=q('.pn-card',sheet),cross=q('.pn-close .ab-icon',card);
 const space=personSpace();
 head.style.marginBottom=space+'px';
 if(motion()){
  const path=personOrigin(trigger,card,cross);
  const curve={duration:390,easing:peEase};
  state.push=head.animate([{marginBottom:'0px'},{marginBottom:space+'px'}],curve);
  card.animate([{clipPath:path.small,backgroundColor:'#2c242e'},{clipPath:path.full,backgroundColor:'#1c1723'}],curve);
  cross.animate([{transform:path.plus,color:'var(--gold)'},{transform:path.cross}],{duration:325,easing:peEase});
  const parts=[q('.pn-top h2',card),q('.pn-name',card),q('.pn-pickers',card),q('.pn-pay',card),q('.pn-save',card)];
  parts.forEach((el,i)=>el.animate([{opacity:0,transform:'translateY(-6px)'},{opacity:1,transform:'none'}],{duration:210,delay:55+20*i,easing:peEase,fill:'backwards'}));
 }
 const name=q('input[name="title"]',sheet);
 name.focus({preventScroll:true});
 if(typeof ResizeObserver==='function'){
  state.observer=new ResizeObserver(()=>{
   if(modal?.inline!==state)return;
   const gap=personSpace();
   if(Math.abs(parseFloat(head.style.marginBottom)-gap)>.5)head.style.marginBottom=gap+'px';
   if(sheet.contains(document.activeElement))personReveal(document.activeElement);
  });
  state.observer.observe(layer);state.observer.observe(phone);
 }
}
function closePerson(createdId){
 const state=modal.inline,{trigger,scroll}=state;
 const card=q('.pn-card',sheet),cross=q('.pn-close .ab-icon',card);
 const prior=parseFloat(getComputedStyle(head).marginBottom);
 const clip=getComputedStyle(card).clipPath;
 state.observer?.disconnect();state.push?.cancel();state.pick?.cancel();
 card.getAnimations({subtree:true}).forEach(a=>a.cancel());
 const path=personOrigin(trigger,card,cross);
 for(const el of state.disabled)el.inert=false;
 trigger.setAttribute('aria-expanded','false');
 layer.hidden=true;layer.classList.remove('pn-inline');phone.append(layer);
 sheet.replaceChildren();sheet.setAttribute('role','dialog');sheet.setAttribute('aria-modal','true');
 head.classList.remove('pn-active');head.style.removeProperty('margin-bottom');
 modal=null;draft=null;lastFocus=null;queueMicrotask(scheduleSync);
 let button=trigger,added;
 if(createdId){
  pr.closed.delete(find(createdId).role);pr.previous=null;
  header();main.firstElementChild.innerHTML=payroll();
  q('.ab-scale',main)?.getAnimations().forEach(a=>a.finish());
  added=q('[data-person="'+createdId+'"]',main);
  button=added&&q('.ab-employee:enabled',added)||q('.pr-new',head);
 }
 main.scrollTop=scroll;
 if(added){
  const port=main.getBoundingClientRect(),row=added.getBoundingClientRect();
  const top=port.top+q('.pr-toolbar',main).offsetHeight;
  if(row.bottom>port.bottom-8||row.top<top+8)main.scrollTop+=row.top-top-Math.max(0,(port.bottom-top-row.height)/2);
 }
 button?.focus({preventScroll:true});
 if(!motion()||prior<1)return;
 card.inert=true;card.setAttribute('aria-hidden','true');card.classList.add('pn-out');
 for(const el of card.querySelectorAll('[id],[name],[data-do],[for]')){
  for(const attr of ['id','name','data-do','for'])el.removeAttribute(attr);
 }
 head.classList.add('pn-closing');head.append(card);
 const curve={duration:310,easing:peEase};
 const fold=head.animate([{marginBottom:prior+'px'},{marginBottom:'0px'}],curve);
 card.animate([{clipPath:clip==='none'?path.full:clip},{clipPath:path.small,backgroundColor:'#2c242e'}],curve);
 cross.animate([{transform:path.cross},{transform:path.plus,color:'var(--gold)'}],curve);
 for(const el of card.querySelectorAll('.pn-top h2,.pn-body'))el.animate([{opacity:1},{opacity:0,transform:'translateY(-5px)'}],{duration:135,fill:'forwards'});
 q('.pr-new',head)?.animate([{opacity:0},{opacity:1}],{duration:105,delay:215,fill:'backwards'});
 if(added)added.animate([{borderColor:'#c8a46d',backgroundColor:'#332934'},{borderColor:'#392f41',backgroundColor:'#18141f'}],{duration:740,delay:170,fill:'backwards',easing:'ease-out'});
 const finish=()=>{
  if(head.pnFinish!==finish)return;
  delete head.pnFinish;card.remove();head.classList.remove('pn-closing');fold.cancel();
 };
 head.pnFinish=finish;fold.oncancel=fold.onfinish=finish;
}

// Vehicle identities come from the fleet. Rental charges and deposits stay separate.
const carsFor=id=>(active().vehicles||[]).filter(v=>v.rentId===id);
const carCount=n=>n+' '+plural(n,'машина','машины','машин');
const fleetOwner=id=>id===null?'Без ренткара':find(id)?.title||'';
const fleetPlate=v=>'<span class="rf-plate">'+esc(v.plate)+'</span>';
const fleetSearchKey=s=>String(s).toLocaleLowerCase('ru').replace(/ё/g,'е').replace(/[^\p{L}\p{N}]+/gu,'');
function fleetArtwork(){
 // Side elevation, wheel spokes and a faint road line. No external assets.
 const wheel=c=>`<g transform="translate(${c},48)">
 <circle r="11.3" fill="#241d29"/><circle r="8.15" opacity=".7"/><circle r="2.2"/>
 ${Array.from({length:5},(_,i)=>'<path d="M-1.5-1.6 -3.4-7.3 M1-2 0-8.1" stroke-width=".72" transform="rotate('+i*72+')"/>').join('')}</g>`;
 return `<svg class="rf-art" aria-hidden="true" viewBox="0 0 210 70" fill="none" stroke="currentColor" stroke-width="1.05" stroke-linecap="round" stroke-linejoin="round">
 <g opacity=".23" stroke-width=".65"><path d="M4 60H205M10 56H33M43 64h102m7 0h28M36 24h27M9 29h33M19 36h10M136 18h41"/><path d="M23 52V16M188 56V28" stroke-dasharray="1 4"/></g>
 <path d="M43 50 27 48 24 45 27 40 26 34 30 31 28 28 47 27 72 16Q78 13 103 13C120 13 134 22 146 28L170 32Q180 34 188 41L189 48L192 51 172 52C173 30 144 30 145 52H70Q70 34 55 35Q43 35 43 50Z" fill="#d9b16e0b"/>
 <path d="M54 28 76 18Q83 15 102 16Q116 15 139 28L93 29ZM89 16 85 28M94 16 91 29 M51 31 127 31 149 29 M86 31 84 37 86 48 137 48 144 32M86 48 71 49M136 48 144 49"/>
 <path d="M129 27 126 24Q134 23 135 29L129 28ZM91 34h6 M174 36 183 39 186 42 177 40 171 36Z M187 45l-9-1 3 4h7M28 34 40 35 35 32H28 M28 43l10 1M74 40 139 36" opacity=".85"/>
 ${wheel(56)}${wheel(158.5)}<path d="M70 53H144" opacity=".55"/></svg>`;
}
function fleetAccess(){
 return Array.isArray(active().vehicles)?B('fleetAll','ab-history rf-access',I('car-front',17)+'Автопарк','Автопарк'):'';
}
function vehicleLine(v){
 return `<div class="rf-vehicle">${fleetPlate(v)}<span>${esc(v.model)}</span></div>`;
}
function rentalVehicles(x,detail=false){
 return '<div class="rf-slot" data-rental="'+esc(x.id)+'">'+fleetContents(x,detail)+'</div>';
}
function fleetContents(x,detail){
 if(!Array.isArray(active().vehicles))return detail?'<div class="rf-absent">Нет данных об автопарке</div>':'';
 const list=carsFor(x.id),manage=canManageFleet();
 const sample=list.slice(0,2).filter(v=>v.plate.length<=8);
 const more=n=>n>0?'<span class="rf-more">+'+n+'</span>':'';
 const small=sample.length?sample.map(fleetPlate).join('')+more(list.length-sample.length)+
  (sample.length>1?'<span class="rf-narrow rf-more">+'+(list.length-1)+'</span>':''):'';
 const label=list.length?carCount(list.length):'Нет машин';
 const top=I('car-front',17)+'<span>'+label+'</span>';
 if(!list.length)return manage?B('fleetEdit:'+x.id,'rf-empty-link','<span>Закрепить машины</span>'+I('plus',16),'Закрепить машины, '+x.title):'<div class="rf-absent">'+label+'</div>';
 const edit=manage?B('fleetEdit:'+x.id,'rf-edit',I('plus',16),'Изменить состав машин, '+x.title):'';
 const toggle=B('fleetFold:'+x.id,'rf-toggle',top+'<span class="rf-sample">'+small+'</span>'+I('chevron-down',15),label+', '+x.title,'aria-expanded="'+detail+'" aria-controls="rf-list-'+esc(x.id)+'"');
 const lines=detail?list.map(vehicleLine).join(''):'';
 return `<div class="rf-assignment"><div class="rf-control">${toggle}${edit}</div>
 <div id="rf-list-${esc(x.id)}" class="rf-fold" ${detail?'':'inert'}><div><div class="rf-parts">${lines}</div></div></div></div>`;
}
function rentalCard(x){
 const name=B('go:'+x.id,'bl-name','<span>'+esc(x.title)+'</span>'+right(),'Открыть '+x.title);
 const amount=x.amount!=null?N(x.amount,'AED',delta(x)<0?'ab-loss':''):'Заполнить';
 const edit=B('edit:'+x.id,'bl-edit',amount+I(x.amount!=null?'pencil':'plus',15),'Изменить платёж, '+x.title);
 const date=x.dueDate||x.end||x.date,days=date?daysFromNow(date):null;
 const late=days!==null&&days<0&&delta(x)>0;
 const when=late&&x.dueDate?dateText(x.dueDate):x.date?paymentDateName(x.date,x.end):'Указать дату';
 const tone=late?'ab-loss':days!==null&&days>=0&&days<=7?'ab-gold':'';
 const dates=B('edit:'+x.id,'rf-date',I('calendar-days',15)+'<span>'+(late?'Платёж не отмечен':'Платёж')+'</span><span class="'+tone+'">'+esc(when)+'</span>',
  'Дни платежа, '+x.title+', '+when,'data-mode="range" aria-expanded="false"');
 const more=[x.interval>1&&x.amount!=null?intervalName(x.interval)+' · '+fmt(fee(x))+' AED в месяц':'',x.note].filter(Boolean).map(note).join('');
 return `<article class="ab-panel ab-item bl-card rf-card" data-rent="${esc(x.id)}" aria-label="${esc(x.title)}">
 <div class="bl-top">${name}${edit}</div>${dates}${more?'<div class="bl-more">'+more+'</div>':''}
 ${rentalVehicles(x)}${buildingFoot(x)}</article>`;
}
function assignedCaption(){
 const all=active().vehicles,free=carsFor(null).length;
 return all?(all.length?'Закреплено '+(all.length-free)+' из '+all.length+(all.length%10===1&&all.length%100!==11?' машины':' машин'):'Автопарк пуст'):'Нет данных об автопарке';
}
function unassignedLink(){
 const free=carsFor(null).length;
 return free?B('fleetFree','rf-orphans',I('car-front',18)+'<span>Без ренткара</span><span>'+carCount(free)+'</span>'+right()):'';
}
function rentalPage(){
 const rows=group('rent'),caption=assignedCaption(),orphan=unassignedLink();
 const title=`<header class="bl-head"><div class="bl-heading"><h2>Ренткары</h2><span>${caption}</span></div>${fleetArtwork()}</header>`;
 return categorySummary('rent')+'<section class="bl-list rf-rentals" aria-label="Ренткары">'+title+
  rows.map(rentalCard).join('')+orphan+add('rent','Добавить ренткар')+'</section>';
}
function fillVehicles(button,fold){
 const port=q('.rf-parts',fold);
 if(!port.firstElementChild)port.innerHTML=carsFor(button.dataset.do.split(':')[1]).map(vehicleLine).join('');
}
function fleetFold(button){
 const box=button.closest('.rf-assignment'),fold=q('.rf-fold',box),open=fold.inert;
 if(open)fillVehicles(button,fold);
 fold.inert=!open;button.setAttribute('aria-expanded',String(open));
 if(open&&motion())Array.from(fold.querySelectorAll('.rf-vehicle')).slice(0,7).forEach((line,i)=>{
  line.animate([{opacity:0,transform:'translateY(-5px)'},{opacity:1,transform:'none'}],{duration:195,delay:i*18,easing:peEase,fill:'backwards'});
 });
 const reveal=()=>{
  if(!open||fold.inert||!box.isConnected)return;
  const r=box.getBoundingClientRect(),b=main.getBoundingClientRect();
  const distance=Math.min(r.bottom-b.bottom+8,r.top-b.top-8);
  if(distance>0)main.scrollBy({top:distance,behavior:motion()?'smooth':'instant'});
 };
 fold.ontransitionend=e=>{if(e.target===fold&&e.propertyName==='grid-template-rows'){fold.ontransitionend=null;reveal()}};
 if(!motion())reveal();
}
function mayRemoveRental(id){
 if(find(id)?.group!=='rent'||!carsFor(id).length)return true;
 fail('Сначала открепите машины или перенесите их в другой ренткар.');return false;
}
function vehicleChanges(vehicles,target,selected){
 return vehicles.filter(v=>selected.has(v.id)!==(v.rentId===target))
  .map(v=>({id:v.id,from:v.rentId,to:selected.has(v.id)?target:null}));
}
function matchingVehicles(vehicles,query){
 const terms=query.toLocaleLowerCase('ru').trim().split(/\s+/).map(fleetSearchKey).filter(Boolean);
 return terms.length?vehicles.filter(v=>{
  const s=fleetSearchKey(v.model+' '+v.plate+' '+fleetOwner(v.rentId));
  return terms.every(word=>s.includes(word));
 }):vehicles;
}
// The list view owns a local, disposable selection. IDs never come from labels.
function openFleet(trigger,target=null,free=false){
 if(!Array.isArray(active().vehicles)||target&&(!canManageFleet()||find(target)?.group!=='rent'))return;
 const slot=trigger.closest('.rf-slot');
 if(target&&!slot)return;
 const screen=main.firstElementChild;
 modal={kind:'fleet',key:target,inline:{fleet:true,trigger,screen,scroll:main.scrollTop,header:[...head.childNodes]}};
 draft={target,free,query:'',selected:new Set(carsFor(target).map(v=>v.id)),changes:[],pick:null,confirm:false,y:0,updated:false};
 if(target){openFleetCard(slot,trigger);return}
 screen.hidden=true;layer.hidden=false;layer.classList.add('rf-inline');
 sheet.setAttribute('role','group');sheet.removeAttribute('aria-modal');main.append(layer);main.scrollTop=0;
 drawFleet();
}
function fleetHeader(title,sub){
 head.innerHTML=B('back','ab-back',I('chevron-left',20),'Назад')+
  '<div class="ab-headcopy"><h1 id="ab-sheet-title">'+esc(title)+'</h1>'+note(sub)+'</div>';
}
function fleetStepMotion(){
 if(!motion())return;
 sheet.animate([{opacity:.25,transform:'translateX(16px)'},{opacity:1,transform:'none'}],{duration:245,easing:peEase});
}
function fleetLine(v,select){
 const selected=select&&draft.selected.has(v.id);
 const prev=select&&v.rentId&&v.rentId!==draft.target?note(fleetOwner(v.rentId)):'';
 const end=select?'<span class="rf-tick">'+I('check',15)+'</span>':canManageFleet()?right():'';
 return B((select?'fleetPick:':'fleetMenu:')+v.id,'rf-line',fleetPlate(v)+'<span class="rf-model">'+esc(v.model)+prev+'</span>'+end,
  v.model+', '+v.plate+', '+fleetOwner(v.rentId),select?'aria-pressed="'+selected+'"':canManageFleet()?'':'disabled');
}
function fleetGroups(){
 const {target,query,free}=draft;
 const entries=active().vehicles;
 const rows=matchingVehicles(entries,query).filter(v=>!free||!v.rentId);
 const byOwner=new Map();
 for(const v of rows){
  const k=target&&v.rentId&&v.rentId!==target?'':v.rentId;
  if(!byOwner.has(k))byOwner.set(k,[]);
  byOwner.get(k).push(v);
 }
 const sections=target?[null,target,'']:[null,...group('rent').map(x=>x.id)];
 return sections.map(k=>{
  const items=byOwner.get(k);
  if(!items)return '';
  const title=k===''?'В других ренткарах':k===target&&target?'Уже закреплены':fleetOwner(k);
  return panel(title,items.map(v=>fleetLine(v,!!target)).join(''),String(items.length),'rf-group');
 }).join('')||'<div class="rf-none">'+I('car-front',27)+'<span>'+(query?'Ничего не найдено':entries.length?'Все машины закреплены':'В автопарке пока нет машин')+'</span></div>';
}
function updateFleetAction(){
 draft.changes=vehicleChanges(active().vehicles,draft.target,draft.selected);
 const save=q('[data-do="fleetSave"]',sheet),n=draft.changes.length;
 save.disabled=!n||!canManageFleet();
 const count=q('.rf-count',sheet);
 count.textContent='Выбрано '+draft.selected.size;
 save.textContent=n&&draft.changes.some(c=>c.from!==null)?'Продолжить':'Сохранить';
}
function refreshFleetResults(){
 const port=q('.rf-results',sheet),state=modal.inline;
 const from=state.slot&&sheet.getBoundingClientRect().height,at=main.scrollTop;
 port.innerHTML=fleetGroups();port.scrollTop=0;
 q('.rf-clear',sheet).hidden=!draft.query;
 
 if(state.slot){
  state.anim?.cancel();
  const top=fitFleetCard(state),to=sheet.offsetHeight;
  if(Math.abs(from-to)>1||Math.abs(at-top)>1)state.anim=fleetHeight(sheet,from,to,top,195,at);
 }
}
function drawFleet(){
 const {target,query,free}=draft,items=active().vehicles;
 if(!target)fleetHeader('Автопарк',carCount(items.length)+' · '+monthName(month));
 const search=`<div class="rf-search">${I('search',17)}<input placeholder="Модель, номер или ренткар" autocomplete="off" maxlength="80" aria-label="Поиск по автопарку" enterkeyhint="search" value="${esc(query)}">${B('fleetClear','rf-clear',I('x',15),'Очистить поиск',query?'':'hidden')}</div>`;
 const top=target?'<div class="rf-tools">'+search+B('fleetClose','rf-edit rf-close',I('plus',17),'Отменить выбор машин')+'</div>':search;
 const filters=target?'':`<div class="rf-filter" role="group" aria-label="Показать машины">
  ${B('fleetFilter:all','','Все · '+items.length,'','aria-pressed="'+!free+'"')}
  ${B('fleetFilter:free','','Без ренткара · '+carsFor(null).length,'','aria-pressed="'+free+'"')}</div>`;
 const footer=target?'<div class="rf-toolbar"><span class="rf-count" role="status"></span>'+B('fleetSave','ab-primary','Сохранить','','disabled')+'</div>':'';
 sheet.innerHTML=top+filters+'<div class="rf-results">'+fleetGroups()+'</div><div class="ab-error" role="alert" hidden></div>'+footer;
 if(target)updateFleetAction();
 
 const input=q('.rf-search input',sheet);
 input.oninput=()=>{draft.query=input.value;refreshFleetResults()};
 input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();input.blur()}};
 q('.rf-results',sheet).scrollTop=draft.y;
 if(!target){q('.ab-back',head).focus({preventScroll:true});fleetStepMotion()}
}
function fleetPrompt(title,content){
 const before=q('.rf-overlay',sheet);
 if(before)fleetDismiss();
 for(const child of sheet.children)child.inert=true;
 const error=q('.ab-error',sheet);
 error.hidden=true;error.inert=false;
 const cover=document.createElement('div');
 cover.className='rf-overlay';
 cover.innerHTML='<section class="rf-prompt" role="group" aria-labelledby="rf-prompt-title">'+
  '<div class="rf-prompt-head"><h2 id="rf-prompt-title">'+esc(title)+'</h2>'+
   B('fleetCancel','ab-close',I('x',17),'Закрыть')+'</div>'+content+'</section>';
 sheet.append(cover);
 const card=q('.rf-prompt',cover),bottom=q('.rf-toolbar',card);
 card.insertBefore(error,bottom);
 
 q('.ab-close',card).focus({preventScroll:true});
 // Selecting a distant row or dismissing the keyboard can shift the outer
 // scroller. Keep the review and the company it belongs to in the same view.
 if(modal.inline.slot){
  const state=modal.inline;
  if(state.anim?.playState==='running')state.anim.finish();
  const top=fitFleetCard(state);
  if(Math.abs(main.scrollTop-top)>1)main.scrollTo({top,behavior:motion()?'smooth':'instant'});
 }
 if(motion())card.animate([{opacity:0,transform:'translateY(6px) scale(.98)'},{opacity:1,transform:'none'}],{duration:245,easing:peEase});
}
function fleetDismiss(){
 const cover=q('.rf-overlay',sheet);
 if(!cover)return;
 const error=q('.ab-error',cover);
 error.hidden=true;cover.remove();sheet.insertBefore(error,q('.rf-toolbar',sheet));
 for(const child of sheet.children)child.inert=false;
}
function fleetDestinations(){
 const v=draft.pick;
 const targets=[...group('rent').map(x=>x.id),null];
 const lines=targets.map(id=>B('fleetTarget:'+(id||''),'rf-destination',
  '<span>'+esc(fleetOwner(id))+'</span>'+(id===v.rentId?I('check',18):right()),'',
  id===v.rentId?'disabled aria-current="true"':'')).join('');
 fleetPrompt('Выберите ренткар',vehicleLine(v)+'<div class="rf-choices">'+lines+'</div>');
}
function fleetReview(){
 const changes=draft.changes;
 if(!changes.length)return;
 draft.confirm=true;
 const title=changes.length>1?'Проверить изменения':changes[0].to===null?'Открепить машину?':changes[0].from===null?'Закрепить машину?':'Перенести машину?';
 const index=new Map(active().vehicles.map(v=>[v.id,v]));
 const moves=changes.map(c=>`<div class="rf-move"><div>${fleetPlate(index.get(c.id))}<span>${esc(index.get(c.id).model)}</span></div>
  <div><span>${esc(fleetOwner(c.from))}</span>${I('arrow-right',16)}<span>${esc(fleetOwner(c.to))}</span></div></div>`).join('');
 const caption=changes.length>1?'Применить':changes[0].to===null?'Открепить':changes[0].from===null?'Закрепить':'Перенести';
 fleetPrompt(title,'<div class="rf-confirm">'+moves+'</div>'+
  '<div class="rf-toolbar rf-double">'+B('fleetCancel','ab-soft','Отмена')+B('fleetApply','ab-primary',caption)+'</div>');
}
function fleetAction(action,key){
 const port=q('.rf-results',sheet);
 if(action==='fleetCancel'||action==='fleetClose')return fleetBack(),true;
 if(action==='fleetApply'&&draft.confirm){saveFleet();return true}
 if(draft.confirm)return true;
 if(action==='fleetTarget'&&draft.pick){
  const to=key||null;
  if(to===draft.pick.rentId||to&&find(to)?.group!=='rent')return true;
  draft.changes=[{id:draft.pick.id,from:draft.pick.rentId,to}];fleetReview();return true;
 }
 if(draft.pick)return true;
 if(action==='fleetClear'){
  const input=q('.rf-search input',sheet);input.value=draft.query='';refreshFleetResults();input.focus({preventScroll:true});
 }else if(action==='fleetFilter'&&!draft.target){
  draft.free=key==='free';
  for(const b of sheet.querySelectorAll('.rf-filter button'))b.setAttribute('aria-pressed',String(b.dataset.do==='fleetFilter:'+key));
  refreshFleetResults();
 }else if(action==='fleetMenu'&&!draft.target&&canManageFleet()){
  draft.y=port.scrollTop;draft.pick=active().vehicles.find(v=>v.id===key);
  if(draft.pick)fleetDestinations();
 }else if(action==='fleetPick'&&draft.target&&canManageFleet()){
  const button=q('[data-do="fleetPick:'+key+'"]',sheet);
  if(!button)return true;
  if(draft.selected.has(key))draft.selected.delete(key);else draft.selected.add(key);
  button.setAttribute('aria-pressed',String(draft.selected.has(key)));
  q('.ab-error',sheet).hidden=true;updateFleetAction();
 }else if(action==='fleetSave'&&draft.target&&draft.changes.length){
  draft.y=port.scrollTop;
  if(draft.changes.some(c=>c.from!==null))fleetReview();else saveFleet();
 }
 return true;
}
function fleetBack(){
 if(draft.confirm){
  draft.confirm=false;
  if(draft.pick)fleetDestinations();else {fleetDismiss();q('[data-do="fleetSave"]',sheet)?.focus({preventScroll:true})}
 }else if(draft.pick){
  const id=draft.pick.id;draft.pick=null;draft.changes=[];fleetDismiss();
  q('[data-do="fleetMenu:'+id+'"]',sheet)?.focus({preventScroll:true});
 }else closeFleet(draft.updated);
}
function saveFleet(){
 if(!canManageFleet()||!draft.changes.length)return;
 const changes=draft.changes.map(c=>({...c}));
 commitFleet(changes,()=>{
  if(draft.target){closeFleet(true);return}
  const id=draft.pick.id;
  draft.updated=true;draft.pick=null;draft.confirm=false;draft.changes=[];
  drawFleet();const entry=q('[data-do="fleetMenu:'+id+'"]',sheet);
  if(entry){
   entry.focus({preventScroll:true});
   const port=q('.rf-results',sheet),r=entry.getBoundingClientRect(),p=port.getBoundingClientRect();
   port.scrollTop+=Math.max(0,r.bottom-p.bottom)+Math.min(0,r.top-p.top);
  }
  notify('Ренткар обновлён');
 });
}
function closeFleet(saved){
 if(modal.inline.slot){closeFleetCard(saved);return}
 const {trigger,screen,scroll,header:oldHeader}=modal.inline;
 const key=trigger.dataset.do,expanded=Array.from(screen.querySelectorAll('.rf-toggle[aria-expanded=true]'),e=>e.dataset.do);
 layer.hidden=true;layer.classList.remove('rf-inline');sheet.replaceChildren();
 sheet.setAttribute('role','dialog');sheet.setAttribute('aria-modal','true');phone.append(layer);
 screen.hidden=false;head.replaceChildren(...oldHeader);
 modal=null;draft=null;queueMicrotask(scheduleSync);
 if(saved){
  draw(0,scroll);
  for(const b of main.querySelectorAll('.rf-toggle')){
   if(!expanded.includes(b.dataset.do))continue;
   const fold=q('.rf-fold',b.closest('.rf-assignment'));
   fillVehicles(b,fold);b.setAttribute('aria-expanded','true');fold.inert=false;
  }
  q('.ab-scale',main)?.getAnimations().forEach(a=>a.finish());
  remember();
 }
 main.scrollTop=scroll;
 const restore=trigger.isConnected?trigger:q('[data-do="'+key+'"]')||q('.rf-access',head)||q('.ab-back',head);
 restore?.focus({preventScroll:true});
 if(motion())main.firstElementChild.animate([{opacity:.35,transform:'translateX(-12px)'},{opacity:1,transform:'none'}],{duration:215,easing:peEase});
}
// The same slot owns both the compact fleet row and the editor. The page and
// rental article never leave the DOM, including on a confirmed transfer.
function fitFleetCard(state){
 const {slot,card}=state,view=main.getBoundingClientRect();
 const other=card.offsetHeight-slot.offsetHeight;
 const limit=active().vehicles.length?494:244;
 const height=Math.max(218,Math.min(limit,view.height-Math.min(other,158)-20));
 sheet.style.setProperty('--rf-room',height+'px');
 const r=card.getBoundingClientRect(),s=slot.getBoundingClientRect();
 const whole=r.height<=view.height-14,area=whole?r:s;
 const shift=area.top<view.top+8?area.top-view.top-8:Math.max(0,area.bottom-view.bottom+8);
 return Math.min(main.scrollHeight-main.clientHeight,Math.max(0,main.scrollTop+shift));
}
// Couple the scroll correction to the existing reveal clock. Stop following
// as soon as the user takes control of the page.
function fleetHeight(slot,from,to,y,duration,start=main.scrollTop){
 if(!motion()||!slot.animate){main.scrollTop=y;return}
 const a=slot.animate([{height:from+'px'},{height:to+'px'}],{duration,easing:peEase});
 main.scrollTop=start;
 if(Math.abs(y-start)>1){
  let raf=0,following=true;
  const stop=()=>{
   following=false;
   cancelAnimationFrame(raf);
   main.removeEventListener('wheel',stop);
   main.removeEventListener('touchstart',stop);
  };
  const follow=()=>{
   if(!following||!slot.isConnected||a.playState==='idle'){stop();return}
   const progress=a.effect.getComputedTiming().progress;
   main.scrollTop=a.playState==='finished'?y:start+(y-start)*(progress??0);
   if(a.playState==='finished')stop();else raf=requestAnimationFrame(follow);
  };
  a.addEventListener('finish',()=>{if(following&&slot.isConnected)main.scrollTop=y;stop()},{once:true});
  a.addEventListener('cancel',stop,{once:true});
  listen(main,'wheel',stop,{passive:true});
  listen(main,'touchstart',stop,{passive:true});
  raf=requestAnimationFrame(follow);
 }
 return a;
}
function openFleetCard(slot,trigger){
 slot.rfFinish?.();
 const card=slot.closest('.rf-card,.rf-detail'),old=slot.firstElementChild;
 const state=modal.inline;
 Object.assign(state,{slot,card,old,disabled:[],startTop:slot.getBoundingClientRect().top+main.scrollTop});
 const start=slot.offsetHeight;
 main.scrollTop=state.scroll;
 slot.classList.add('rf-working');
 layer.hidden=false;layer.classList.add('rf-inline','rf-embedded');
 sheet.setAttribute('role','group');sheet.removeAttribute('aria-modal');
 sheet.removeAttribute('aria-labelledby');sheet.setAttribute('aria-label','Машины · '+fleetOwner(draft.target));
 slot.replaceChildren(layer);
 drawFleet();
 for(const button of body.querySelectorAll('button[data-do]')){
  if(layer.contains(button)||button.dataset.do==='back'||button.inert)continue;
  button.inert=true;state.disabled.push(button);
 }
 const endY=fitFleetCard(state);
 const cross=q('.rf-close',sheet);
 cross.focus({preventScroll:true});
 state.anim=fleetHeight(slot,start,slot.offsetHeight,endY,330);
 if(motion()){
  q('.ab-icon',cross).animate([{transform:'rotate(0deg)',color:'var(--gold)'},{transform:'rotate(45deg)'}],{duration:310,easing:peEase});
  q('.rf-search',sheet).animate([{opacity:0,transform:'translateY(3px) scaleX(.96)'},{opacity:1,transform:'none'}],{duration:195,easing:peEase});
  const port=q('.rf-results',sheet);
  port.animate([{opacity:0,transform:'translateY(-8px)'},{opacity:1,transform:'none'}],{duration:245,delay:35,fill:'backwards',easing:peEase});
  q('.rf-toolbar',sheet).animate([{opacity:0,transform:'translateY(-6px)'},{opacity:1,transform:'none'}],{duration:190,delay:100,fill:'backwards',easing:peEase});
 }
 if(typeof ResizeObserver==='function'){
  let w=main.clientWidth,h=main.clientHeight;
  state.observer=new ResizeObserver(()=>{
   if(modal?.inline!==state||w===main.clientWidth&&h===main.clientHeight)return;
   w=main.clientWidth;h=main.clientHeight;
   state.anim?.cancel();
   main.scrollTop=fitFleetCard(state);
  });
  state.observer.observe(main);
 }
}
function refreshRentalSlots(state){
 const ids=new Set(draft.changes.flatMap(c=>[c.from,c.to]));
 for(const slot of main.querySelectorAll('.rf-slot')){
  const id=slot.dataset.rental;
  if(!ids.has(id))continue;
  slot.rfFinish?.();
  const expanded=slot.querySelector('.rf-toggle')?.getAttribute('aria-expanded')==='true';
  const offset=slot.querySelector('.rf-parts')?.scrollTop||0;
  slot.innerHTML=fleetContents(find(id),expanded||!!slot.closest('.rf-detail'));
  const parts=q('.rf-parts',slot);
  if(parts)parts.scrollTop=offset;
 }
 const group=q('.rf-rentals',main);
 if(group){
  q('.bl-heading>span',group).textContent=assignedCaption();
  q('.rf-orphans',group)?.remove();
  q('.ab-add',group).insertAdjacentHTML('beforebegin',unassignedLink());
 }
 
}
function closeFleetCard(saved){
 const state=modal.inline,{slot,old,disabled,scroll,startTop}=state;
 state.observer?.disconnect();
 const start=slot.getBoundingClientRect().height,at=main.scrollTop;
 state.anim?.cancel();
 const exiting=q('.rf-overlay',sheet)||q('.rf-results',sheet);
 const offset=exiting.getBoundingClientRect().top-slot.getBoundingClientRect().top;
 const height=exiting.offsetHeight,y=exiting.scrollTop;
 const moves=q('.rf-confirm',exiting),moveY=moves?.scrollTop;
 for(const button of disabled)button.inert=false;
 sheet.replaceChildren();sheet.removeAttribute('aria-label');sheet.style.removeProperty('--rf-room');
 sheet.setAttribute('aria-labelledby','ab-sheet-title');sheet.setAttribute('role','dialog');sheet.setAttribute('aria-modal','true');
 layer.hidden=true;layer.classList.remove('rf-inline','rf-embedded');phone.append(layer);
 slot.replaceChildren(old);
 if(saved)refreshRentalSlots(state);
 modal=null;draft=null;queueMicrotask(scheduleSync);
 const button=q('[data-do^="fleetEdit:"]',slot)||q('.rf-toggle',slot);
 button?.focus({preventScroll:true});
 const end=slot.offsetHeight;
 const restore=scroll+slot.getBoundingClientRect().top+main.scrollTop-startTop;
 const clean=()=>slot.classList.remove('rf-working');
 if(!motion()){clean();main.scrollTop=restore}
 else{
  const icon=button&&q('.ab-icon',button);
  icon?.animate([{transform:'rotate(45deg)'},{transform:'none'}],{duration:260,easing:peEase});
  const label=q('.rf-toggle',slot)||q('.rf-empty-link>span',slot);
  label?.animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:205,delay:35,fill:'backwards',easing:peEase});
  const clip=fleetHeight(slot,start,end,restore,295,at);
  // Keep only the outgoing list under the restored row for the first 140ms.
  const ghost=document.createElement('div');
  ghost.inert=true;ghost.setAttribute('aria-hidden','true');ghost.className='rf-exit';
  ghost.style.top=Math.max(52,offset)+'px';ghost.style.height=height+'px';
  for(const el of exiting.querySelectorAll('[data-do],[id]')){el.removeAttribute('data-do');el.removeAttribute('id')}
  ghost.append(exiting);slot.append(ghost);exiting.scrollTop=y;
  if(moves)moves.scrollTop=moveY;
  ghost.animate([{opacity:.85,transform:'none'},{opacity:0,transform:'translateY(-8px)'}],{duration:140,easing:'ease-out',fill:'forwards'});
  const finish=()=>{
   if(slot.rfFinish!==finish)return;
   delete slot.rfFinish;ghost.remove();clean();clip?.cancel();
  };
  slot.rfFinish=finish;
  if(clip)clip.onfinish=clip.oncancel=finish;else finish();
 }
 if(saved){remember();notify('Состав машин обновлён')}
}
function commitFleet(changes,done){write('assignVehicles',{changes},done)}
const overviewPages=['car','home','sim'];
const historyKeys=['car','home','sim','ads','rent'];
const isLedger=id=>typeof id==='string'&&id.startsWith('costs-')&&historyKeys.includes(id.slice(6));
const categoryGlyph=id=>glyphs[id]||glyphs[find(id)?.group]||'folder';
const sizeFor=(value,chars)=>Math.min(1,chars/Math.max(1,fmt(value).length));
function categoryItems(key){
 const ids=group(key).filter(x=>x.group!=='rent').map(x=>x.id);
 if(key==='car')ids.unshift('rent');
 return ids;
}
function monthPayments(key){
 return group(key).flatMap(x=>x.ops.map((op,index)=>({x,op,index})))
  .sort((a,b)=>b.op.date.localeCompare(a.op.date));
}
function percentage(n,d){
 if(!d)return '';
 const value=Math.abs(n/d)*100;
 if(value>0&&value<.05)return '<0,1%';
 if(value>=99.95&&value<100)return '>99,9%';
 return (Math.round(value*10)/10).toString().replace('.',',')+'%';
}
function dialCount(ratio){
 // Reserve the empty and full ring for an actual 0% and 100%.
 if(ratio<=0)return 0;
 if(ratio>=1)return 60;
 return Math.min(59,Math.max(1,Math.round(60*ratio)));
}
function dialTicks(ratio){
 const count=dialCount(ratio);
 return Array.from({length:60},(_,i)=>{
  const y=i%5===0?13:10;
  return `<path d="M60 3.5V${y}" transform="rotate(${6*i} 60 60)" class="${i<count?'ab-lit':''}"/>`;
 }).join('');
}
function balanceDial(key,{plan,left}){
 const negative=left<0;
 const ratio=plan?Math.min(1,Math.max(0,left/plan)):0;
 const icon=key==='all'?'wallet':categoryGlyph(key);
 const pct=negative||!plan?'':percentage(left,plan);
 const ticks=dialTicks(ratio);
 const description=key==='pay'?'Осталось выплатить '+pct+' фонда':'Осталось '+pct+' от плана';
 return `<div class="ab-dial${negative?' ab-warn':''}" ${pct?'role="img" aria-label="'+esc(description)+'"':'aria-hidden="true"'}>
 <svg class="ab-scale" viewBox="0 0 120 120" aria-hidden="true" fill="none" stroke-width="2.1" stroke-linecap="round">${ticks}</svg>
 <div class="ab-dialcopy">${I(icon,25)}${pct?'<span>'+esc(pct)+'</span>':''}</div></div>`;
}
function categorySummary(key,values=totals(key),label='Осталось на месяц'){
 const {plan,paid,left}=values;
 const scale=Math.min(sizeFor(plan,7.35),sizeFor(paid,7.35));
 const details=`<div class="ab-funds" style="--major:${sizeFor(left,6.7)};--minor:${scale}">
 <div class="ab-remainder"><span>${left<0?'Сверх плана':esc(label)}</span>${N(Math.abs(left),'AED',left<0?'ab-loss':'ab-gold')}</div>
 <div class="ab-fund-pair"><div><span>${key==='pay'?'Фонд':'План'}</span>${N(plan)}</div><div><span>${key==='pay'?'Выплачено':'Потрачено'}</span>${N(paid)}</div></div>
 </div>`;
 return panel('',details+balanceDial(key,values),'','ab-hero');
}
function costRow(id){
 const x=find(id),title=x?.title||labels[id],{plan,paid,left}=totals(id);
 const blank=x&&!hasAmount(x);
 const paidText=paid?'Потрачено '+fmt(paid):'Без расходов';
 const leftText=left<0?'Сверх плана '+fmt(-left):!left?'Всё потрачено':'Осталось '+fmt(left);
 const extra=paid?`<span class="${left<0?'ab-loss':''}">${leftText}</span>`:'';
 const details=`<span class="ab-cost-info"><span>${paidText}</span>${extra}</span>`;
 const price=blank?'<span class="ab-blank">Заполнить</span>':N(plan);
 const content=`<span class="ab-costicon">${I(categoryGlyph(id),20)}</span>
 <span class="ab-costtext"><span class="ab-costline"><span>${esc(title)}</span>${price}</span>${details}${note(x?.note)}</span>${right()}`;
 return B('go:'+id,'ab-costrow',content,title+' · '+(blank?'Заполнить':'План '+fmt(plan)+' AED')+' · '+paidText+(paid?' · '+leftText:''));
}
function paymentDetails(op){
 const fields=[['Дата',dateText(op.date)],['Кто оплатил',op.who],['Способ оплаты',op.how]];
 return '<dl class="ab-slip">'+fields.filter(([,value])=>value).map(([label,value])=>`<div><dt>${label}</dt><dd>${esc(value)}</dd></div>`).join('')+'</dl>';
}
function paymentLine({x,op,index},full=false){
 const when=dateText(op.date,false);
 const date=full?when:when.split(' ')[0]+' '+['янв','фев','мар','апр','мая','июн','июл','авг','сен','окт','ноя','дек'][+op.date.slice(5,7)-1];
 const title=(op.desc&&op.desc!=='Оплата'&&op.desc!==x.title)?op.desc:'';
 const sub=full?[op.who,op.how.toLowerCase()].filter(Boolean).join(' · '):'';
 const content=full?
 `<span class="ab-what"><span class="ab-when">${esc(when)}</span>${esc(x.title)}${note(title)}${note(sub)}</span>${N(op.value,'AED')}${right()}`:
 `<span class="ab-when">${esc(date)}</span><span class="ab-what">${esc(x.title)}</span>${N(op.value)}${right()}`;
 return B('payment:'+x.id,'ab-payment',content,when+', '+x.title+', '+(title?title+', ':'')+fmt(op.value)+' AED','data-operation="'+index+'"');
}
function noPayments(single=false){
 return `<div class="ab-no-pay">${I('receipt-text',24)}<span>${single?'В этом месяце расходов по статье нет':'В этом месяце расходов нет'}</span></div>`;
}
function recentPayments(key,limit,collapsible=true){
 const ops=monthPayments(key),more=ops.length>limit;
 const link='go:costs-'+key;
 const all=more?B(link,'ab-showall','Все '+ops.length+right(),'Все расходы за месяц, '+ops.length):unit;
 const text=ops.length+' '+plural(ops.length,'операция','операции','операций');
 const preview=panel(more?'Последние расходы':'Расходы за месяц',ops.length?ops.slice(0,limit).map(p=>paymentLine(p)).join(''):noPayments(),all,'ab-recent');
 const compact=collapsible&&ops.length?B(link,'ab-collapsed',I('history',18)+'Расходы за месяц<span>'+text+'</span>'+right()):'';
 return preview+compact;
}
function category(){
 const ids=categoryItems(page);
 const items=ids.map(costRow).join('')||'<div class="ab-empty">Статей пока нет</div>';
 return categorySummary(page)+panel('План по статьям',items,unit,'ab-costs')+recentPayments(page,Math.max(2,6-ids.length));
}
function ledger(){
 const key=page.slice(6);
 const rows=monthPayments(key);
 const count=rows.length+' '+plural(rows.length,'операция','операции','операций');
 return categorySummary(key)+panel('Потрачено за месяц',rows.map(p=>paymentLine(p,true)).join('')||noPayments(),count,'ab-ledger');
}
function openPayment(id,index){
 if(!find(id)?.ops[index])return;
 go(id);
 const operation=main.querySelectorAll('.ab-op')[index];
 if(!operation)return;
 const box=operation.getBoundingClientRect(),bounds=main.getBoundingClientRect();
 if(box.bottom>bounds.bottom||box.top<bounds.top)main.scrollTop+=box.top-bounds.top-(bounds.height-box.height)/2;
 if(motion()&&operation.animate)operation.animate([{backgroundColor:'#3b3036'},{backgroundColor:'transparent'}],{duration:880,easing:'ease-out'});
}

// Daily contributions and available funds. Only the allocation list scrolls.
const daysLabel=d=>d+' '+plural(d,'день','дня','дней');
function dailyStatus(n,prior){
 if(prior)return {label:'План на месяц',amount:n.need};
 if(n.left<0)return {label:'Сверх плана',amount:-n.left,loss:true};
 if(n.need<=0)return {label:n.need<0?'Хватает · в запасе':'Денег хватает',amount:n.need<0?-n.need:null};
 return {label:n.days?'Ещё нужно за '+daysLabel(n.days):'Дней не осталось',amount:n.need};
}
function coverage(n){
 if(n.left<=0||n.have<0)return null;
 return Math.min(1,n.have/n.left);
}
function dailyDial(n,prior){
 const share=prior?null:coverage(n);
 const full=share===1;
 const percent=share===null?'':percentage(share,1);
 const caption=full?'хватает':'уже есть';
 const aria=share===null?daysLabel(n.days)+(prior?' в месяце':' осталось'):caption+' '+percent+' от остатка по плану';
 const content=share===null?`<strong>${n.days}</strong><span>${plural(n.days,'день','дня','дней')}</span>`:`<strong>${esc(percent)}</strong><span>${caption}</span>`;
 return `<div class="ab-dial dn-ring" role="img" aria-label="${esc(aria)}">
 <svg class="ab-scale" viewBox="0 0 120 120" aria-hidden="true" fill="none" stroke-width="2.15" stroke-linecap="round">${dialTicks(share??0)}</svg>
 <div class="ab-dialcopy">${content}</div></div>`;
}
// A value that matches the calculated rate returns the month to automatic mode.
function rateOverride(n,value=n.rate){
 return value==null||value===n.auto?null:value;
}
function rateLabel(n,prior){
 return rateOverride(n)!==null?'В день · вручную':prior?'Норма в день':'Откладывать в день';
}
function dailyHeader(n,prior){
 const state=dailyStatus(n,prior);
 const label=rateLabel(n,prior);
 const rate=B('override','dn-edit',N(n.rate,'AED','ab-gold')+`<span class="dn-pen">${I('pencil',15)}</span>`,'Изменить норму, '+fmt(n.rate)+' AED в день','aria-expanded="false" aria-controls="dn-rate dn-outlook"');
 const amount=state.amount==null?'':N(state.amount,'AED',state.loss?'ab-loss':'');
 const copy=`<div class="dn-summary" style="--major:${sizeFor(n.rate,6.5)};--minor:${sizeFor(state.amount||0,8.5)}">
 <div><span class="dn-label">${label}</span>${rate}</div>
 <div class="dn-target"><span class="dn-label">${state.label}</span>${amount}</div></div>`;
 const top=`<div class="dn-top"><div class="dn-left">${copy}${dailyControls(n)}</div>${dailyDial(n,prior)}</div>`;
 return panel('',top+dailyOutlook(),'','ab-hero dn-hero');
}
function dailyTabs(n){
 function option(key,name,value){
  const content=`<span>${name}</span>${N(value,'AED')}`;
  return B('tab:'+key,'dn-choice',content,name+', '+fmt(value)+' AED','aria-pressed="'+(tab===key)+'" aria-controls="dn-report"');
 }
 return `<div class="dn-tabs" role="group" aria-label="Расшифровка" style="--val:${Math.min(sizeFor(n.left,7.5),sizeFor(n.have,7.5))}">${option('due','Осталось по плану',n.left)}${option('cash','Уже есть в РП',n.have)}</div>`;
}
function allocationContent(title,value,glyph,sub='',part=0){
 const track=part>0?`<span class="dn-track" aria-hidden="true"><span style="width:${part*100}%"></span></span>`:'';
 return `<span class="dn-symbol">${I(glyph,18)}</span><span class="dn-details"><span class="dn-line"><span>${esc(title)}</span>${N(value)}</span>${track}${note(sub)}</span>`;
}
function dailyRow(title,value,glyph,sub='',part=0,id=title){
 return `<div class="dn-row${value<0?' dn-negative':''}" role="listitem" data-article="${esc(id)}">${allocationContent(title,value,glyph,sub,part)}</div>`;
}
function dailyGroups(){
 const sections=breakdown();
 const pos=sections.filter(g=>g.value>0).sort((a,b)=>b.value-a.value);
 const neg=sections.filter(g=>g.value<0);
 return {pos,neg,total:sum(pos,g=>g.value)};
}
function dueList(){
 const {pos,neg,total}=dailyGroups();
 const positive=pos.map(g=>dailyRow(g.title,g.value,categoryGlyph(g.id),'',g.value/total,g.id)).join('');
 const negative=neg.map(g=>dailyRow(g.title,g.value,categoryGlyph(g.id),'',0,g.id)).join('');
 return (positive+negative)||'<div class="ab-no-pay">По плану ничего не осталось</div>';
}
function fundingList(){
 const rows=cashRows.map(([label,value,note,icon])=>({label,value,note,icon:icon||'wallet'})).filter(x=>x.value!==0);
 function block(name,group){
  if(!group.length)return '';
  const details=group.map(x=>dailyRow(x.label,x.value,x.icon,x.note)).join('');
  return `<div class="dn-group" role="listitem"><div class="dn-groupname"><span>${name}</span>${N(sum(group,x=>x.value),'AED')}</div><div role="list">${details}</div></div>`;
 }
 return block('До вычетов',rows.filter(x=>x.value>0))+block('Вычитаем',rows.filter(x=>x.value<0))||'<div class="ab-no-pay">Средств пока нет</div>';
}
function dailyBody(prior){
 const funds=!prior&&tab==='cash';
 return `<div class="dn-rows${funds?' dn-funds':''}" role="list" aria-label="${funds?'Состав средств в РП':'Остатки по статьям'}">${funds?fundingList():dueList()}</div>`;
}
function reportViewport(content,caption,compact=false){
 const scroll=`<div class="ab-planwindow dn-window"><div class="ab-scroll" id="dn-report" role="region" aria-label="Состав суммы">${content}</div><span class="ab-thumb" hidden aria-hidden="true"></span></div>`;
 const next=B('scroll-daily','dn-more','<span class="dn-range"></span><span class="dn-jump"><span>Дальше</span>'+I('arrow-down',16)+'</span>','Дальше по списку','aria-controls="dn-report" aria-live="off" hidden');
 const title=compact?heading(caption,next+unit):caption;
 return title+'<div class="dn-viewport">'+scroll+(compact?'':next)+'</div>';
}
function daily(){
 const n=norm(),prior=active().legacy;
 const headingOnline=prior?heading('Осталось по статьям',N(n.left,'AED')):dailyTabs(n);
 return dailyHeader(n,prior)+panel('',reportViewport(dailyBody(prior),headingOnline),'','dn-panel');
}
let dailyView=null;
const dailyPositions=new Map();
function releaseDaily(){
 if(!dailyView)return;
 const {port,key,edges,max}=dailyView;
 if(max>0&&edges.length){
  const y=port.scrollTop;
  const first=edges[Math.min(dailyIndex(edges,y),edges.length-1)];
  dailyPositions.set(key,{id:first.id,offset:y-first.top,end:y>=max-1,y});
 }else dailyPositions.delete(key);
 port.onscroll=null;
 dailyView.observer?.disconnect();
 dailyView=null;
}
// Row bounds are measured once per layout. Scrolling only reads scrollTop.
function dailyIndex(edges,y){
 let lo=0,hi=edges.length;
 while(lo<hi){
  const mid=(lo+hi)>>>1;
  if(edges[mid].center<y)lo=mid+1;
  else hi=mid;
 }
 return lo;
}
function dailyPage(edges,height,max,scroll){
 const y=Math.min(max,Math.max(0,scroll)),end=y>=max-1;
 const start=Math.min(edges.length-1,dailyIndex(edges,y));
 const last=end?edges.length-1:Math.max(start,dailyIndex(edges,y+height-5)-1);
 // Include the clipped row on the next page. Never skip a very tall row.
 const cutoff=y+height;
 const nextRow=edges[last].bottom>cutoff+1?edges[last]:edges[last+1];
 const step=Math.max(1,height-12);
 const target=nextRow?.top??max;
 const next=end?0:Math.min(max,target>y+1?target:y+step);
 return {start,last,next,end,y};
}
function refreshDaily(){
 const v=dailyView;
 if(!v||v.max<=0||!v.edges.length)return;
 const {port,thumb,more,edges,height,max}=v;
 const {start,last,next,end,y}=dailyPage(edges,height,max,port.scrollTop);
 v.next=next;
 port.parentElement.classList.toggle('ab-more-above',y>2);
 port.parentElement.classList.toggle('ab-more-below',!end);
 thumb.style.transform='translateY('+Math.round(v.travel*y/max)+'px)';
 const text=(start===last?String(start+1):(start+1)+'–'+(last+1))+' из '+edges.length;
 if(v.range.textContent!==text||v.end!==end){
  v.range.textContent=text;
  v.jump.textContent=end?'В начало':'Дальше';
  more.setAttribute('aria-label',(end?'К началу списка':'Дальше по списку')+', видно '+text);
  more.classList.toggle('dn-up',end);
  v.end=end;
 }
}
function measureDaily(position){
 const v=dailyView;if(!v)return;
 const {port,thumb,more,viewport}=v;
 // Compare to the entire slot, including room currently occupied by the footer.
 // Neither the footer nor the thumb changes line wrapping.
 const available=viewport.clientHeight,total=port.firstElementChild.offsetHeight;
 const overflow=available>0&&total>available&&v.rows.length>0;
 const wasAtEnd=v.max>0&&v.end;
 thumb.hidden=!overflow;
 // A very short editor leaves priority to the actual rows and native scrolling.
 more.hidden=!overflow||available<116;
 port.classList.toggle('dn-scrollable',overflow);
 if(!overflow){
  v.max=0;v.next=0;v.end=false;v.edges=[];
  port.parentElement.classList.remove('ab-more-above','ab-more-below');
  port.scrollTop=0;return;
 }
 const height=v.height=port.clientHeight;
 const max=v.max=Math.max(1,total-height);
 const run=Math.max(1,height-10);
 const h=Math.min(run,Math.max(24,Math.round(run*height/total)));
 v.travel=run-h;
 // An unfolding header changes the visible height on every frame, not the row geometry.
 if(v.total!==total||v.width!==port.clientWidth||v.edges.length!==v.rows.length){
  v.total=total;v.width=port.clientWidth;
  v.edges=v.rows.map(row=>{
   const top=row.offsetTop,size=row.offsetHeight;
   return {top,center:top+size/2,bottom:top+size,id:row.dataset.article};
  });
 }
 thumb.style.height=h+'px';
 if(position?.end||wasAtEnd)port.scrollTop=max;
 else if(position){
  const row=v.edges.find(e=>e.id===position.id);
  port.scrollTop=row?row.top+position.offset:position.y;
 }
 refreshDaily();
}
function mountDaily(){
 const port=q('.dn-window .ab-scroll',main);
 if(!port)return;
 const key=month+':'+page+(page==='daily'?':'+(active().legacy?'due':tab):'');
 const view={key,port,rows:Array.from(port.querySelectorAll('.dn-row')),viewport:q('.dn-viewport',main),
  thumb:q('.dn-window .ab-thumb',main),more:q('.dn-more',main),range:q('.dn-range',main),
  jump:q('.dn-jump>span',main),next:0,max:0,edges:[]};
 dailyView=view;
 bindPlanDrag(view);
 port.onscroll=refreshDaily;
 measureDaily(dailyPositions.get(key));
 if(typeof ResizeObserver==='function'){
  view.observer=new ResizeObserver(()=>{if(dailyView===view)measureDaily()});
  view.observer.observe(view.viewport);
  view.observer.observe(port);
  view.observer.observe(port.firstElementChild);
 }
}
function advanceDaily(){
 if(!dailyView||dailyView.more.hidden)return;
 dailyView.port.scrollTo({top:dailyView.next,behavior:motion()?'smooth':'instant'});
}
function switchDaily(key){
 if(page!=='daily'||!dailyView||key===tab||active().legacy||!['due','cash'].includes(key))return;
 const {port}=dailyView;
 releaseDaily();
 tab=key;
 main.querySelectorAll('.dn-choice').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.do==='tab:'+key)));
 port.innerHTML=dailyBody(false);port.scrollTop=0;
 mountDaily();remember();
 if(!motion())return;
 const first=dailyView.max?dailyIndex(dailyView.edges,port.scrollTop):0;
 dailyView.rows.slice(first,first+10).forEach((row,i)=>{
  row.animate?.([{opacity:.18,transform:'translateY(-3px)'},{opacity:1,transform:'none'}],{duration:195,delay:i*13,easing:'ease-out',fill:'backwards'});
 });
}
function forecastDaily(n,rate){
 const saved=rate*n.days;
 return {saved,balance:saved-n.need};
}
// The draft belongs to this month's hero. Neither typing nor returning to auto commits it.
const RATE_MAX=99999999;
let dailyDraft=null;
function dailyControls(n){
 const step=(sign,title)=>B('stepRate:'+sign,'dn-step',I(sign<0?'minus':'plus',17),title+' норму на 100 AED');
 const hint=B('clearRate','dn-auto',I('rotate-ccw',14)+'<span></span>','Вернуть расчётную норму');
 return `<div class="dn-controls" id="dn-rate" inert>
  <label for="dn-amount" class="dn-label">Норма в день, AED</label>
  <div class="dn-stepper">${step(-100,'Уменьшить')}
   <input type="text" id="dn-amount" aria-label="Норма в день, AED" inputmode="numeric" autocomplete="off" enterkeyhint="done" placeholder="${fmt(n.auto)}">
   ${step(100,'Увеличить')}</div>
  <div class="dn-help">${hint}<span class="dn-equation">${I('calculator',14)}<span></span></span></div>
 </div>`;
}
function dailyOutlook(){
 return `<div class="dn-fold" id="dn-outlook" inert><div><div class="dn-inside">
   <div class="dn-estimate" aria-live="polite" aria-atomic="true"></div>
   <div class="dn-actions">${B('cancelRate','ab-soft','Отмена')}${B('saveRate','ab-primary','Сохранить')}</div>
 </div></div></div>`;
}
function projection(n,rate,prior){
 const goal=prior?n.need:n.left, {saved,balance}=forecastDaily(n,rate);
 const funded=prior?0:n.have;
 const valid=goal>0&&n.days>0;
 const ratio=valid?Math.max(0,Math.min(1,(funded+saved)/goal)):null;
 return {saved,balance,ratio};
}
function outlookHTML(n,p,prior){
 if(!n.days)return '<div class="dn-result">Дней не осталось</div>';
 if(!prior&&n.left<0)return `<div class="dn-result"><span>План превышен на</span>${N(-n.left,'AED','ab-loss')}</div><div class="dn-result"><span>За ${daysLabel(n.days)}</span>${N(p.saved,'AED')}</div>`;
 const a=Math.max(0,n.need),b=p.saved;
 const status=p.balance<0?'Не хватит':p.balance>0?'В запасе':'Точно по плану';
 const item=(title,value)=>`<div><span>${title}</span>${N(value,'AED')}</div>`;
 const fit=Math.min(sizeFor(a,7.9),sizeFor(b,7.9));
 return `<div class="dn-compare" style="--fit:${fit}">
  ${item(prior?'План на месяц':'Нужно собрать',a)}
  ${item('Отложите за '+daysLabel(n.days),b)}
 </div>
 <div class="dn-result"><span>${status}</span>${N(Math.abs(p.balance),'AED',p.balance<0?'ab-loss':'ab-gold')}</div>`;
}
function previewDial(editor,p,opening=false){
 const {ring,n,prior}=editor;
 const share=prior?null:coverage(n),base=dialCount(share??0);
 const future=p?.ratio!=null;
 const end=future?dialCount(p.ratio):base;
 const ticks=ring.querySelectorAll('.ab-scale path');
 ticks.forEach((tick,i)=>{
  const lit=i>=base&&i<end;
  if(tick.classList.contains('dn-project')===lit)return;
  const order=lit?i-base:59-i;
  tick.style.setProperty('--wait',opening?Math.max(0,order)*3+'ms':'0ms');
  tick.classList.toggle('dn-project',lit);
 });
 const copy=q('.ab-dialcopy',ring);
 const markup=future?`<strong>${esc(percentage(p.ratio,1))}</strong><span>прогноз</span>`:editor.originalCopy;
 const desc=future?'Прогноз покрытия '+(prior?'плана':'остатка по плану')+' к концу месяца — '+percentage(p.ratio,1):editor.originalAria;
 if(desc===ring.getAttribute('aria-label'))return;
 ring.setAttribute('aria-label',desc);copy.innerHTML=markup;
 if(opening&&motion())copy.animate?.([{opacity:0,transform:'translateY(5px) scale(.95)'},{opacity:1,transform:'none'}],{duration:240,easing:'ease-out'});
}
function refreshRate(opening=false){
 const e=dailyDraft;
 if(!e)return;
 const {hero,n,prior,input,value}=e;
 const manual=rateOverride(n,value);
 const rate=manual??n.auto,p=projection(n,rate,prior);
 const hint=q('.dn-auto',hero),eq=q('.dn-equation',hero);
 hint.hidden=manual===null;eq.hidden=!hint.hidden;
 // Leave the text and caret intact when 11 100 is only a prefix of 111 000.
 input.classList.toggle('dn-by-plan',hint.hidden);
 q('span:last-child',hint).textContent='Вернуть '+fmt(n.auto);
 q('span:last-child',eq).textContent=n.days&&n.need>0?fmt(n.need)+' ÷ '+daysLabel(n.days):!n.days?'Нет дней':!prior&&n.left<0?'План превышен':'Денег хватает';
 q('[data-do="stepRate:-100"]',hero).disabled=rate<=0;
 q('[data-do="stepRate:100"]',hero).disabled=rate>=RATE_MAX;
 input.style.setProperty('--digits',Math.max(6,fmt(rate).length));
 const result=q('.dn-estimate',hero);
 const label=q('.dn-result>span',result)?.textContent;
 result.innerHTML=outlookHTML(n,p,prior);
 if(label&&!opening&&motion()&&label!==q('.dn-result>span',result)?.textContent){
  q('.dn-result',result)?.animate?.([{opacity:.45,transform:'translateY(2px)'},{opacity:1,transform:'none'}],{duration:175,easing:'ease-out'});
 }
 previewDial(e,p,opening);
}
function openRate(focus=false){
 const hero=q('.dn-hero',main);
 if(!hero||dailyDraft)return;
 const ring=q('.dn-ring',hero),input=q('#dn-amount',hero);
 const n=norm();
 dailyDraft={hero,n,prior:active().legacy,month,ring,input,value:rateOverride(n),
  originalCopy:q('.ab-dialcopy',ring).innerHTML,originalAria:ring.getAttribute('aria-label')};
 input.value=dailyDraft.value==null?'':fmt(dailyDraft.value);
 input.placeholder=fmt(n.auto);
 q('.dn-summary',hero).inert=true;
 q('.dn-edit',hero).setAttribute('aria-expanded','true');
 q('.dn-controls',hero).inert=q('.dn-fold',hero).inert=false;
 hero.classList.add('dn-open');
 refreshRate(true);
 if(focus){input.focus({preventScroll:true});input.select()}
}
function stepDaily(delta){
 const e=dailyDraft;if(!e)return;
 e.invalid=false;e.input.removeAttribute("aria-invalid");
 e.value=rateOverride(e.n,Math.min(RATE_MAX,Math.max(0,(e.value??e.n.auto)+delta)));
 e.input.value=e.value===null?'':fmt(e.value);
 refreshRate();
}
function clearRate(){
 const e=dailyDraft;if(!e)return;
 e.invalid=false;e.input.removeAttribute('aria-invalid');e.value=null;e.input.value='';refreshRate();
}
function closeRate(save=false,refocus=true){
 const e=dailyDraft;if(!e)return;
 const {hero,input,month:key}=e;
 if(save&&key===month){
  const n=norm(),button=q('.dn-edit',hero);
  q('.dn-summary .dn-label',hero).textContent=rateLabel(n,e.prior);
  q('.dn-summary',hero).style.setProperty('--major',sizeFor(n.rate,6.5));
  q('.ab-num',button).outerHTML=N(n.rate,'AED','ab-gold');
  button.setAttribute('aria-label','Изменить норму, '+fmt(n.rate)+' AED в день');
 }
 if(input===document.activeElement)input.blur();
 q('.dn-controls',hero).inert=q('.dn-fold',hero).inert=true;
 q('.dn-summary',hero).inert=false;
 q('.dn-edit',hero).setAttribute('aria-expanded','false');
 hero.classList.remove('dn-open');previewDial(e,null,true);
 dailyDraft=null;input.removeAttribute("aria-invalid");queueMicrotask(scheduleSync);
 if(refocus)q('.dn-edit',hero).focus({preventScroll:true});
 if(save)remember();
}
function inputRate(el){
 const e=dailyDraft;if(!e||e.input!==el)return;
 e.invalid=!validMoneyText(el.value);
 el.setAttribute('aria-invalid',String(e.invalid));
 if(e.invalid){notify('Проверьте норму');return}
 const digits=el.value.replace(/[^0-9]/g,'');
 const tail=el.value.slice(el.selectionStart).replace(/[^0-9]/g,'').length;
 if(digits.length<=8)e.value=digits.length?Number(digits):null;
 const next=e.value===null?'':fmt(e.value);
 if(next!==el.value){
  el.value=next;
  let i=next.length,count=tail;
  while(i>0&&count)if(/[0-9]/.test(next[--i]))count--;
  el.setSelectionRange(i,i);
 }
 refreshRate();
}

// The separately displayed deduction is already part of monthly spending.
function remainingGroups(){
 const {pos,neg,total}=dailyGroups();
 return {rows:pos.concat(neg.filter(g=>g.id!=='outside')),outside:neg.find(g=>g.id==='outside'),total};
}
function remainingRow(g,total){
 const part=g.value>0&&total?g.value/total:0;
 const share=part?', '+percentage(g.value,total)+' положительных остатков':'';
 const content=allocationContent(g.title,g.value,categoryGlyph(g.id),'',part);
 return B('go:'+(g.single?g.id:g.id==='sim'&&group('sim').length===1?group('sim')[0].id:'due-'+g.id),'dn-row rem-link'+(g.value<0?' dn-negative':''),
  content+right(),g.title+', '+fmt(g.value)+' AED'+share,'data-article="'+esc(g.id)+'"');
}
function remaining(){
 const {rows,outside,total}=remainingGroups();
 const empty=totals().plan?'По плану ничего не осталось':'На этот месяц нет плана';
 const list=rows.map(g=>remainingRow(g,total)).join('')||`<div class="ab-no-pay">${I('wallet',25)}${empty}</div>`;
 const viewport=reportViewport(`<div class="dn-rows">${list}</div>`,'По статьям',true);
 return categorySummary('all')+panel('',viewport+(outside?remainingRow(outside,0):''),'','dn-panel rem-panel');
}
function dueValues(g){
 // The rent reserve is a separate row, not part of this month's office bills.
 const items=group(g.id),plan=sum(items,budgeted),paid=g.id==='office'?plan-g.value:sum(items,spent);
 return {plan,paid,left:g.value};
}
function dueMeta(id,x){
 const details=[];
 if(id==='reserve'){
  const target=x.saveBy||x.date;
  return target?'К '+dateText(target,false):'';
 }
 if(id==='pay')details.push(x.role===3?districts[x.district]||roles[3]:roles[x.role]);
 if(id==='office'&&!active().legacy&&(x.dueDate||x.date))details.push(dateText(x.dueDate||x.date,false));
 if(id==='car'&&x.group==='rent')details.push('Аренда машин');
 if(spent(x)>0){
  const label=id==='pay'?'Выплачено':id==='office'?'Оплачено':'Потрачено';
  details.push(label+' '+fmt(spent(x)));
 }
 return details.filter(Boolean).join(' · ');
}
function dueDetail(){
 const g=breakdown().find(r=>r.id===page.slice(4));
 if(!g)return panel('','<div class="ab-empty">Остатка нет</div>');
 const title=({pay:'Сотрудники',office:'Платежи',reserve:'Билдинги'})[g.id]||'По статьям';
 const summary=g.id==='reserve'?
  panel('',`<div class="ab-funds" style="--major:${sizeFor(g.value,6.7)}"><div class="ab-remainder"><span>Отложить до конца месяца</span>${N(g.value,'AED','ab-gold')}</div></div>${I('calendar-clock',32)}`,'','ab-hero rem-reserve'):
  categorySummary(g.id,dueValues(g));
 const lines=g.lines.map(({x,value})=>{
  const name=(x.code?x.code+' · ':'')+x.title;
  const icon=g.id==='pay'?'user-round':categoryGlyph(x.id);
  return dailyRow(name,value,icon,dueMeta(g.id,x),0,x.id);
 }).join('');
 const viewport=reportViewport(`<div class="dn-rows" role="list" aria-label="${title}">${lines}</div>`,title,true);
 const payments=g.lines.length===1&&historyKeys.includes(g.id)&&monthPayments(g.id).length?
  recentPayments(g.id,3,false):'';
 return summary+panel('',viewport,'','dn-panel rem-panel rem-detail')+payments;
}

// Only the article viewport scrolls. Geometry is measured after rendering and resizing.
let planView=null;
function releasePlan(){
 if(!planView)return;
 planView.observer?.disconnect();
 planView=null;
}
function planPosition(){
 const view=planView;
 if(!view||view.port.dataset.period!==month)return null;
 const {port,buttons}=view;
 const y=port.scrollTop,limit=port.scrollHeight-port.clientHeight;
 const first=buttons[view.edges.find(row=>row.bottom-y>row.threshold)?.first??buttons.length-1];
 if(!first)return null;
 return {period:month,key:first.dataset.do,layout:view.layout,
  offset:y-first.offsetTop,edge:y<=1?'start':limit-y<=1?'end':''};
}
function setPlanPosition(pos){
 const {port,buttons,layout}=planView;
 if(!pos||pos.period!==month||pos.edge==='start'){port.scrollTop=0;return}
 if(pos.edge==='end'){port.scrollTop=port.scrollHeight;return}
 const button=buttons.find(b=>b.dataset.do===pos.key);
 port.scrollTop=button?button.offsetTop+(layout===pos.layout?pos.offset||0:0):0;
}
function refreshPlan(){
 const view=planView;if(!view)return;
 const {port,thumb,range,shift,buttons}=view;
 const height=port.clientHeight,total=port.scrollHeight,limit=total-height;
 const overflow=height>0&&limit>1;
 view.atEnd=overflow&&port.scrollTop>=limit-1;
 if(shift.hidden===overflow)shift.hidden=!overflow;
 if(thumb.hidden===overflow)thumb.hidden=!overflow;
 const box=port.parentElement;
 box.classList.toggle('ab-more-below',overflow&&!view.atEnd);
 box.classList.toggle('ab-more-above',overflow&&port.scrollTop>1);
 if(!overflow)return;
 const y=Math.max(0,Math.min(limit,port.scrollTop)),run=height-10;
 const h=Math.max(20,Math.round(run*height/total));
 thumb.style.height=h+'px';
 thumb.style.transform='translateY('+Math.round((run-h)*y/limit)+'px)';
 // Keep the faded preview outside the range, even at fractional pixel sizes.
 const edges=view.edges;
 if(!edges.length)return;
 let start=0,end=edges.length-1;
 while(start<end&&edges[start].bottom-y<=edges[start].threshold)start++;
 while(end>start&&y+height-edges[end].top<=edges[end].threshold)end--;
 view.next=edges[end+1]?.top??limit;
 const text=(edges[start].first+1)+'–'+(edges[end].last+1)+' из '+buttons.length;
 if(range.textContent!==text)range.textContent=text;
 const label=(view.atEnd?'К началу списка':'Следующие разделы')+', видно '+text;
 if(view.label!==label){
  shift.setAttribute('aria-label',label);
  shift.classList.toggle('ab-up',view.atEnd);
  view.label=label;
 }
}
function advancePlan(){
 if(!planView||planView.shift.hidden)return;
 const {port,atEnd,next}=planView;
 const top=atEnd?0:Math.max(port.scrollTop+1,next);
 port.scrollTo({top,behavior:motion()?'smooth':'instant'});
}
function measurePlan(){
 const view=planView;
 if(!view)return;
 const {port,buttons,layout}=view;
 const cols=layout==='tiles'?3:1;
 const pinEnd=view.atEnd;
 const height=port.getBoundingClientRect().height;
 // Keep the list near 68px per row. Let the faded edge absorb spare space.
 const rowMin=height<220?62:64;
 const listFits=buttons.length*rowMin<=height;
 const slots=cols===3?3:Math.max(1,Math.floor((height-(listFits?0:24))/rowMin));
 const longer=buttons.length>slots*cols;
 // Leave a hint of the next row only when another row is available.
 const hint=Math.min(48,Math.max(32,Math.round(height-68*slots)));
 const preview=!longer?0:cols===1?Math.max(0,Math.min(hint,Math.floor(height-rowMin*slots))):
   height<190?15:Math.min(30,Math.round(height*.092));
 const slot=(height-preview)/slots;
 port.parentElement.classList.toggle('ab-peek',longer);
 if(view.preview!==preview){
  port.parentElement.style.setProperty('--peek',Math.max(12,preview)+'px');
  view.preview=preview;
 }
 if(view.slot!==slot){port.style.setProperty('--slot',slot+'px');view.slot=slot}
 view.edges=[];
 for(let i=0;i<buttons.length;i+=cols){
  const b=buttons[i];
  const top=b.offsetTop,h=b.offsetHeight;
  const threshold=Math.max(.5*h,Math.min(.76*h,preview+1.5));
  view.edges.push({first:i,last:Math.min(i+cols-1,buttons.length-1),top,bottom:top+h,threshold});
 }
 if(pinEnd)port.scrollTop=port.scrollHeight;
 refreshPlan();
}
// Touch scrolls natively. A mouse can also pull the grid or the slim indicator.
function bindPlanDrag({port,thumb}){
 const box=port.parentElement;
 let pull=null;
 box.onpointerdown=e=>{
  if(e.pointerType!=='mouse'||e.button!==0||port.scrollHeight<=port.clientHeight+1)return;
  const travel=port.clientHeight-10-thumb.offsetHeight;
  pull={id:e.pointerId,start:e.clientY,top:port.scrollTop,
   ratio:e.target===thumb?(port.scrollHeight-port.clientHeight)/Math.max(1,travel):-1};
 };
 box.onpointermove=e=>{
  if(!pull||e.pointerId!==pull.id||!(e.buttons&1))return;
  const dist=e.clientY-pull.start;
  if(!pull.moving){
   if(Math.abs(dist)<5)return;
   pull.moving=true;box.classList.add('ab-panning');box.setPointerCapture(e.pointerId);
  }
  port.scrollTop=pull.top+dist*pull.ratio;
 };
 box.onpointerup=box.onpointercancel=box.onlostpointercapture=e=>{
  if(e.pointerId===pull?.id){pull=null;box.classList.remove('ab-panning')}
 };
}
function mountPlan(pos){
 const port=q('.ab-scroll',main);if(!port)return;
 const buttons=Array.from(port.firstElementChild.children);
 const view={port,buttons,layout:opts.layout,thumb:q('.ab-thumb',main),shift:q('.ab-shift',main),range:q('.ab-range',main),edges:[]};
 planView=view;
 bindPlanDrag(view);
 measurePlan();setPlanPosition(pos);refreshPlan();
 port.onscroll=refreshPlan;
 if(typeof ResizeObserver==='function'){
  view.observer=new ResizeObserver(()=>{if(planView===view)measurePlan()});
  view.observer.observe(port);
  const step=opts.layout==='tiles'?3:1;
  for(let i=0;i<buttons.length;i+=step)view.observer.observe(buttons[i]);
 }
}
function revealNewSection(el){
 const {port}=planView;
 if(el.offsetTop<port.scrollTop||el.offsetTop+el.offsetHeight>port.scrollTop+port.clientHeight){
  port.scrollTop=el.offsetTop-(port.clientHeight-el.offsetHeight)/2;
 }
 refreshPlan();
 if(motion()&&typeof el.animate==='function'){
  el.animate([{backgroundColor:'#3b3036'},{backgroundColor:'transparent'}],{duration:850,easing:'ease-out'});
 }
}
function animatePlan(){
 if(!planView||!motion())return;
 const {port,layout,buttons}=planView;
 if(typeof port.animate!=='function')return;
 if(layout==='list'){
  port.firstElementChild.animate([{opacity:.38,transform:'translateY(2px)'},{opacity:1,transform:'none'}],
   {duration:160,easing:'ease-out'});
  return;
 }
 const top=port.scrollTop,bottom=top+port.clientHeight;
 const visible=planView.edges.filter(r=>r.bottom>top+1&&r.top<bottom-1).flatMap(r=>buttons.slice(r.first,r.last+1));
 visible.forEach((el,i)=>{
  const delay=Math.min(96,Math.floor(i/3)*26+i%3*19);
  el.firstElementChild.animate([{opacity:.13,transform:'translateY(5px)'},{opacity:1,transform:'none'}],
   {duration:205,delay,fill:'backwards',easing:'cubic-bezier(.2,.72,.25,1)'});
 });
}

// Keep the rent, schedule and surrounding cards mounted throughout the edit.
function depositFields(){
 return `<div class="dp-head">
  <label for="dp-value" id="ab-sheet-title">${I('wallet',16)}<span>Сумма депозита</span></label>
  ${B('close','dp-close',I('plus',18),'Отменить внесение депозита')}
 </div>
 <form class="dp-form">
  <div class="dp-line">
   <label class="dp-money"><input id="dp-value" type="text" name="amount" aria-label="Сумма депозита" placeholder="0" inputmode="numeric" enterkeyhint="done" autocomplete="off"><span>AED</span></label>
   ${B('commit','dp-submit','Внести','','disabled')}
  </div>
  <div class="ab-error" role="alert" hidden></div>
 </form>`;
}
function openDeposit(source,trigger){
 // A second tap can arrive while the last entry is folding away.
 source.dpFinish?.();
 const original=Array.from(source.childNodes);
 const start=source.getBoundingClientRect().height;
 const from=(q('.ab-icon',trigger)||trigger).getBoundingClientRect();
 const state=modal.inline={deposit:true,source,original,disabled:[],scroll:main.scrollTop};
 source.replaceChildren(layer);
 layer.classList.add('dp-inline');layer.hidden=false;
 sheet.removeAttribute('aria-modal');sheet.setAttribute('role','group');
 sheet.innerHTML=depositFields();
 for(const b of body.querySelectorAll('button[data-do]')){
  if(layer.contains(b)||b.dataset.do==='back'||b.inert)continue;
  b.inert=true;state.disabled.push(b)
 }
 const input=q('#dp-value',sheet);
 input.focus({preventScroll:true});
 const rect=source.getBoundingClientRect(),bounds=main.getBoundingClientRect();
 const shift=state.shift=rect.bottom>bounds.bottom-10?rect.bottom-bounds.bottom+10:
  rect.top<bounds.top?rect.top-bounds.top-10:0;
 if(motion()){
  const cross=q('.dp-close .ab-icon',sheet),to=cross.getBoundingClientRect();
  const dx=from.left+from.width/2-to.left-to.width/2;
  state.anim=paymentMorph(layer,start-(rect.height-layer.getBoundingClientRect().height),true);
  cross.animate([{transform:`translateX(${dx}px) rotate(0deg)`,color:'var(--gold)'},{transform:'rotate(45deg)'}],{duration:310,easing:peEase});
  q('.dp-head label>span:last-child',sheet).animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:195,easing:peEase});
  q('.dp-line',sheet).animate([{opacity:0,transform:'translateY(-9px)'},{opacity:1,transform:'none'}],{duration:265,delay:40,easing:peEase,fill:'backwards'});
 }
 if(shift)main.scrollTo({top:state.scroll+shift,behavior:motion()?'smooth':'instant'});
}
function closeDeposit(saved){
 const {source,original,disabled,anim,scroll,shift}=modal.inline;
 const start=source.getBoundingClientRect().height;
 const line=q('.dp-line',sheet),close=q('.dp-close .ab-icon',sheet).getBoundingClientRect();
 const at=line.getBoundingClientRect().top-source.getBoundingClientRect().top;
 const building=source.matches('.bl-foot');
 anim?.cancel();
 for(const b of disabled)b.inert=false;
 layer.hidden=true;layer.classList.remove('dp-inline');
 phone.append(layer);sheet.replaceChildren();sheet.setAttribute('role','dialog');sheet.setAttribute('aria-modal','true');
 if(saved){
  const x=find(modal.key),t=document.createElement('template');
  t.innerHTML=building?buildingFoot(x):deposit(x);
  source.replaceChildren(...t.content.firstElementChild.childNodes);
 }else source.replaceChildren(...original);
 modal=null;draft=null;queueMicrotask(scheduleSync);
 const button=q('button',source);
 button.focus({preventScroll:true});lastFocus=null;
 const end=source.getBoundingClientRect();
 if(shift&&!saved&&Math.abs(main.scrollTop-scroll-shift)<3){
  main.scrollTo({top:scroll,behavior:motion()?'smooth':'instant'});
 }
 if(!motion())return;
 if(saved)button.animate([{opacity:0,transform:'translateY(4px)'},{opacity:1,transform:'none'}],
  {duration:180,delay:120,fill:'backwards',easing:peEase});
 const icon=q('.ab-icon',button);
 if(icon&&!saved){
  const to=icon.getBoundingClientRect(),dx=close.left+close.width/2-to.left-to.width/2;
  icon.animate([{transform:`translateX(${dx}px) rotate(45deg)`},{transform:'none'}],{duration:260,easing:peEase});
 }
 const status=q('.ab-num',source)||q('.bl-state',source)||source.firstElementChild;
 status.animate([{opacity:0,transform:'translateY(6px)',color:'var(--gold)'},{opacity:1,transform:'none'}],{duration:265,delay:saved?65:0,fill:'backwards',easing:peEase});
 if(saved)q('.ab-note',source)?.animate([{opacity:0,transform:'translateY(3px)'},{opacity:1,transform:'none'}],{duration:210,delay:115,fill:'backwards',easing:peEase});
 const collapse=paymentMorph(source,start);
 if(!collapse)return;
 // The outgoing field stays visible under the restored status until the fold closes.
 line.inert=true;line.setAttribute('aria-hidden','true');
 q('input',line).removeAttribute('id');q('button',line).removeAttribute('data-do');
 line.style.top=Math.max(at,end.height-7)+'px';source.classList.add('dp-fold');source.append(line);
 line.animate([{opacity:1,transform:'none'},{opacity:0,transform:'translateY(-8px)'}],{duration:145,easing:'ease-out',fill:'forwards'});
 const finish=()=>{
  if(source.dpFinish!==finish)return;
  delete source.dpFinish;line.remove();source.classList.remove('dp-fold');
  collapse.cancel();
 };
 source.dpFinish=finish;collapse.onfinish=collapse.oncancel=finish;
}

let lastFocus=null;
function showForm(kind,key,trigger,keyboard=false){
 lastFocus=trigger||document.activeElement;modal={kind,key};
 const src=find(key);
 draft=src?structuredClone(src):{id:null,title:'',group:key,role:0,district:0,amount:'',currency:'AED',interval:1,ops:[]};
 if(draft.group==='pay'&&draft.amount==null)draft.amount='';
 if(kind==='new'&&key==='pay')return openPerson(trigger);
 if(kind==='edit'&&draft.group==='pay'&&trigger?.closest('.ab-staff'))return openSalary(trigger);
 if(kind==='deposit'){
  draft.amount=src?.deposit?.value||'';
  const row=trigger?.closest('.bl-foot,.ab-deposit');
  if(row&&!draft.amount)return openDeposit(row,trigger);
  if(!draft.amount){modal=null;draft=null;return}
 }
 if(draft.amount==null)draft.amount='';
 if((kind==='edit'||kind==='new')&&draft.group!=='pay'&&!(kind==='new'&&key==='single')){
  return openPaymentEditor(trigger,keyboard);
 }
 body.inert=true;layer.hidden=false;paintForm();sheet.scrollTop=0;
 if(motion())sheet.animate([{transform:'translateY(26px)',opacity:.6},{transform:'none',opacity:1}],{duration:215,easing:'cubic-bezier(.18,.77,.26,1)'});
 const input=q('input',sheet);
 if(input){input.focus({preventScroll:true});input.select()}
 else q('button',sheet)?.focus({preventScroll:true})
}
function closeSheet(){
 if(modal?.inline?.fleet)return closeFleet(false);
 if(modal?.inline?.person)return closePerson();
 if(modal?.inline?.salary)return closeSalary(false);
 if(modal?.inline?.deposit)return closeDeposit(false);
 if(modal?.inline)detachEditor();
 body.inert=false;layer.hidden=true;sheet.inert=false;sheet.replaceChildren();lastFocus?.focus?.({preventScroll:true});modal=null;draft=null;queueMicrotask(scheduleSync)
}
function fail(s){
 const el=q('.ab-error',sheet);el.textContent=s;el.hidden=false;
 if(modal?.inline?.fleet)return;
 if(modal?.inline?.person){personReveal(el);return}
 if(modal?.inline?.salary){fitSalary(modal.inline);return}
 if(modal?.inline){revealPayment(modal.inline.deposit?layer:el);return}
 if(el.getBoundingClientRect().bottom>sheet.getBoundingClientRect().bottom)sheet.scrollTop=sheet.scrollHeight
}
function present(title,fields){
 sheet.innerHTML=`<div class="ab-grabber"></div><div class="ab-formhead"><h2 id="ab-sheet-title">${esc(title)}</h2>${B('close','ab-close',I('x',18),'Закрыть')}</div><form class="ab-form">${fields}<div class="ab-error" role="alert" hidden></div></form>`;
}
const confirmBtn=(text='Подтвердить')=>B('commit','ab-primary',text);
const field=(title,html)=>`<div class="ab-field"><span>${title}</span>${html}</div>`;
const inputField=(label,k,placeholder)=>field(label,`<input aria-label="${label}" name="${k}" class="ab-input" maxlength="70" autocomplete="off" value="${esc(draft[k])}" placeholder="${placeholder}">`);
function sumField(label='Сумма',currency=false,placeholder='0'){
 const val=draft.amount;
 const switcher=currency?`<div class="ab-moneytoggle">${['AED','$'].map(s=>B('currency:'+s,'',s,'','aria-pressed="'+((draft.currency||'AED')===s)+'"')).join('')}</div>`:'<span class="ab-unit">AED</span>';
 return field(label,`<div class="ab-fieldmoney"><input aria-label="${label}" inputmode="numeric" autocomplete="off" name="amount" value="${val===''?'':fmt(Number(val))}" placeholder="${placeholder}">${switcher}</div>`)
}
function choice(label,values,key){
 const idx=draft[key]??0,expanded=modal.menu===key;
 return field(label,B('menu:'+key,'ab-select',esc(values[idx])+I(expanded?'chevron-up':'chevron-down',16),'','aria-expanded="'+expanded+'"')+
 (expanded?`<div class="ab-options">${values.map((v,i)=>B('choose:'+i,'',esc(v)+(i===idx?I('check',16):''),'','aria-pressed="'+(i===idx)+'"')).join('')}</div>`:''))
}
function paintForm(){
 const {kind,key}=modal, x=draft;
 if(modal.removing){
  const text=kind==='edit'&&x.group==='pay'?'Убрать из зарплат?':'Убрать статью?';
  return present(text,`<div class="ab-prompt">${esc(x.title)}${x.group==='pay'?note('Выплаты сохранятся в учёте.'):spent(x)?note('Оплаченные расходы перейдут во «Вне плана».'):''}</div>${B('remove','ab-danger','Убрать') }${B('cancelRemove','ab-soft','Отмена')}`)
 }
 if(kind==='dropop'){
  const op=find(page).ops[+key];
  const details=panel('',simpleLine(op.desc||find(page).title,op.value,[dateText(op.date),op.who].filter(Boolean).join(' · '))+`<div class="ab-method">${esc(op.how)}</div>`);
  return present('Убрать расход?',details+B('commit','ab-danger','Убрать из расходов')+B('close','ab-soft','Отмена'))
 }
 if(kind==='deposit'){
  const val=x.deposit.value;
  return present('Забрать депозит',`<div class="ab-prompt">${esc(x.title)}</div>`+panel('',simpleLine('Депозит, AED',val,'С '+dateText(x.deposit.since)))+confirmBtn('Забрать '+fmt(val)+' AED')+B('lost','ab-delete','Депозит сгорел'))
 }
 if(kind==='grip'){
  const arr=staffList().filter(p=>p.role===x.role&&p.district===x.district),i=arr.findIndex(p=>p.id===x.id);
  const move=(dir,label)=>B('move:'+dir,'ab-soft',I(dir<0?'arrow-up':'arrow-down')+label,'',arr[i+dir]?'':'disabled');
  return present('Порядок в группе',`<div class="ab-prompt">${esc(x.title)}${note(roles[x.role])}</div><div class="ab-pair">${move(-1,'Выше') }${move(1,'Ниже')}</div>`+B('close','ab-primary','Готово'))
 }
 const isNew=kind==='new',staff=x.group==='pay', standalone=x.group==='single';
 const title=isNew?({office:'Добавить билдинг',ads:'Добавить рекламу',pay:'Добавить человека',rent:'Добавить ренткар',single:'Добавить раздел'})[key]:x.title;
 let fields=isNew?inputField(staff?'Имя':'Название','title',staff?'Имя сотрудника':'Введите название'):'';
 if(isNew&&staff){
  fields+=choice('Роль',roles,'role');if(x.role===3)fields+=choice('Район',districts.map((d,i)=>active().districts[i].code+' · '+d),'district')
 }
 fields+=sumField(staff?'Оклад':'Сумма',staff||x.group==='ads');
 fields+=confirmBtn(isNew&&!standalone?'Добавить':'Подтвердить');
 if(!isNew)fields+=B('askRemove','ab-delete',staff?'Убрать из зарплат':'Убрать статью');
 present(title,fields);
}
function finishForm(msg){
 if(modal?.inline?.salary){closeSalary(true);remember();return}
 if(modal?.inline?.deposit){closeDeposit(true);remember();return}
 const source=modal?.inline?{key:modal.key,height:layer.getBoundingClientRect().height}:null;
 closeSheet();if(!reachable(page))back();else{draw();remember()}
 if(source)settlePayment(source);
 if(msg)notify(msg)
}
function commit(){
 if(!modal||modal.removing||modal.step||saving)return;
 const {kind,key}=modal,x=draft,src=find(key);
 if(kind==='dropop'){
  const op=find(page)?.ops[+key];
  if(op)write('removeExpense',{id:page,opId:op.id},()=>finishForm('Расход убран'));
  return;
 }
 if(kind==='deposit'&&src?.deposit?.value){
  write('returnDeposit',{id:key},()=>finishForm('Депозит возвращён'));return;
 }
 if(!['deposit','edit','new'].includes(kind))return;
 const fresh=kind==='new',amount=Number(x.amount);
 if(fresh&&!x.title.trim())return fail(x.group==='pay'?'Укажите имя':'Укажите название');
 if(!Number.isSafeInteger(amount)||amount<0||amount>99999999||x.invalidAmount)return fail('Проверьте сумму');
 if(kind==='deposit'){
  if(!amount)return fail('Укажите сумму депозита');
  return write('addDeposit',{id:key,value:amount},()=>finishForm('Депозит внесён'));
 }
 if(x.amount===''&&!(fresh&&x.group==='pay'))return fail('Укажите сумму');
 if(x.group==='pay'&&x.role===3&&!districts[x.district])return fail('Выберите район');
 if(x.currency==='$'&&!FX)return fail('Курс недоступен');
 const values={amount:x.amount===''?null:amount,currency:x.currency||'AED'};
 if(fresh)values.title=x.title.trim();
 if(x.group==='pay'&&fresh){
  values.role=x.role;
  if(x.role===3)values.districtCode=active().districts[x.district].code;
 }else if(x.group!=='pay'&&!(fresh&&x.group==='single')){
  Object.assign(values,{interval:x.interval||1,date:x.date||null,note:x.note||''});
  if(x.group==='rent')values.end=x.end||null;
 }
 const fields=fresh?{group:x.group,values}:{id:key,values};
 write(fresh?'create':'edit',fields,({createdId})=>{
  if(fresh&&modal?.inline?.person){closePerson(createdId);remember();return}
  const onPlan=fresh&&page==='index';
  if(fresh&&page==='pay')pr.closed.delete(find(createdId)?.role??x.role);
  finishForm(onPlan?'':fresh?'Добавлено':'Изменения сохранены');
  if(onPlan&&planView){
   const el=planView.buttons.find(b=>b.dataset.do==='go:'+createdId);
   if(el)revealNewSection(el);
  }else if(fresh){
   const el=q('[data-do="edit:'+createdId+'"]',main)||q('[data-do="go:'+createdId+'"]',main);
   if(el)main.scrollTop+=el.getBoundingClientRect().top-main.getBoundingClientRect().top-main.clientHeight*.55;
  }
 });
}
function removeRow(){
 if(!modal?.removing||!mayRemoveRental(modal.key))return;
 write('remove',{id:modal.key},()=>finishForm('Убрано из плана'));
}
function submitRate(){
 const e=dailyDraft;if(!e||saving||e.month!==month)return;
 if(e.invalid){notify('Проверьте норму');return}
 const manual=rateOverride(e.n,e.value);
 write('rate',{manual},()=>closeRate(true));
}
function validMoneyText(text){
 return /^[0-9 \u00a0\u202f]*$/.test(text)&&text.replace(/[^0-9]/g,'').length<=8;
}

function handleForm(act,key){
 if(act==='close'){closeSheet();return}
 if(act==='commit'){commit();return}
 if(act==='menu'){modal.menu=modal.menu===key?'':key;paintForm();return}
 if(act==='choose'){draft[modal.menu]=Number(key);modal.menu='';paintForm();return}
 if(act==='currency'){draft.currency=key;paintForm();return}
 if(act==='askRemove'||act==='cancelRemove'){modal.removing=act==='askRemove';paintForm();return}
 if(act==='remove'){removeRow();return}
 if(act==='lost'){write('loseDeposit',{id:modal.key},()=>finishForm('Депозит отмечен как сгоревший'));return}
 if(act==='move'){
  const a=find(modal.key),arr=staffList().filter(x=>x.role===a.role&&x.district===a.district);
  const b=arr[arr.indexOf(a)+Number(key)];if(b)reorder(a,b)
 }
}
function submitForm(){
 if(modal?.inline?.fleet)return;
 if(!modal||modal.removing||modal.step)return;
 if(modal.inline?.person&&(modal.menu||q('.pn-save',sheet).disabled))return;
 if(modal.inline?.salary&&q('.ps-save',sheet).disabled)return;
 commit();
}
listen(sheet,'submit',e=>{e.preventDefault();submitForm()});
listen(sheet,'keydown',e=>{
 if(e.isComposing||e.key!=='Enter'||e.target.tagName!=='INPUT')return;
 e.preventDefault();
 if(modal?.inline?.person&&e.target.name==='title'){
  if(modal.menu)personMenu('');
  q('[name="amount"]',sheet).focus({preventScroll:true});
  personReveal(q('.ps-money',sheet));return;
 }
 if(modal?.step)finishPaymentStep(true);else submitForm();
});
listen(sheet,'input',e=>{
 const el=e.target;if(!draft||!el.name)return;
 if(modal?.inline?.person){personInput(el,e.inputType);return}
 if(modal?.inline?.salary){salaryInput(el,e.inputType);return}
 if(el.name==='amount'){
  draft.invalidAmount=!validMoneyText(el.value);
  el.setAttribute('aria-invalid',String(draft.invalidAmount));
  if(draft.invalidAmount){
   if(modal?.inline?.deposit)q('.dp-submit',sheet).disabled=true;
   fail('Проверьте сумму');return
  }
  const n=el.value.replace(/[^\d]/g,'').slice(0,8),after=el.value.slice(el.selectionStart).replace(/[^\d]/g,'').length;
  draft.amount=n?Number(n):'';
  const pretty=n?fmt(Number(n)):'';
  if(el.value!==pretty){
   el.value=pretty;let p=pretty.length,c=after;
   while(p>0&&c>0)if(/\d/.test(pretty[--p]))c--;
   el.setSelectionRange(p,p)
  }
 }else draft[el.name]=el.value;
 if(modal?.inline?.deposit)q('.dp-submit',sheet).disabled=!(draft.amount>0);
 else if(modal?.inline&&el.name==='amount')previewPayment();
 const err=q('.ab-error',sheet);if(err)err.hidden=true
})

const motion=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches;
function notify(text){
 const el=q('.ab-notice');el.textContent=text;el.hidden=false;
 clearTimeout(timer);timer=setTimeout(()=>el.hidden=true,2200)
}
function setLayout(layout){
 if(layout===opts.layout)return;
 opts.layout=layout;
 for(const button of head.querySelectorAll('.ab-viewmode button')){
  button.setAttribute('aria-pressed',String(button.dataset.do==='layout:'+layout));
 }
 if(planView){
  const anchor=planPosition(),port=planView.port;
  releasePlan();
  port.innerHTML=planContents();
  mountPlan(anchor);animatePlan();
 }
 remember();
}
let drag=null,skipClick=false;
listen(main,'pointerdown',e=>{
 const grip=e.target.closest('button.ab-initial');if(!grip||grip.disabled||saving||loading||modal||e.button!==0)return;
 const node=grip.closest('[data-person]');drag={grip,node,id:node.dataset.person,y:e.clientY,active:false};
 grip.setPointerCapture(e.pointerId)
});
listen(main,'pointermove',e=>{
 if(!drag||!drag.grip.hasPointerCapture(e.pointerId))return;
 const dy=e.clientY-drag.y;if(!drag.active&&Math.abs(dy)<5)return;
 drag.active=true;drag.node.classList.add('ab-drag');drag.node.style.transform='translateY('+dy+'px)';
 const a=find(drag.id);
 const near=[...main.querySelectorAll('[data-person]')].filter(t=>{const b=find(t.dataset.person);return t!==drag.node&&b.role===a.role&&b.district===a.district}).find(t=>{const r=t.getBoundingClientRect();return e.clientY>=r.top&&e.clientY<=r.bottom});
 drag.to=near?.dataset.person
});
function finishDrag(e){
 if(!drag)return;const d=drag;drag=null;queueMicrotask(scheduleSync);d.node.style.transform='';d.node.classList.remove('ab-drag');
 if(!d.active)return;
 skipClick=true;skipTimer=setTimeout(()=>skipClick=false,100);
 if(e.type==='pointerup'&&d.to)reorder(find(d.id),find(d.to))
}
listen(main,'pointerup',finishDrag);listen(main,'pointercancel',finishDrag);
listen(root,'click',e=>{
 if(saving||disposed)return;
 head.pnFinish?.();
 if(skipClick){skipClick=false;return}
 if(e.target===layer&&!modal?.inline){closeSheet();return}
 const button=e.target.closest('button[data-do]');if(!button||button.disabled||!root.contains(button))return;
 const [act,key]=button.dataset.do.split(':');
 if(act==='retry'){loadMonth(host.month);return}
 if(loading){if(act==='back')navigateBack();return}
 if(!layer.hidden){
  if(modal?.inline){
   if(act==='back'){exitPaymentStep();return}
   if(!layer.contains(button))return;
   if(paymentAction(act,key,e.detail===0))return;
  }
  handleForm(act,key);return
 }
 if(act==='fleetFold'){fleetFold(button);return}
 if(act==='fleetAll'||act==='fleetFree'||act==='fleetEdit'){openFleet(button,act==='fleetEdit'?key:null,act==='fleetFree');return}
 if(act==='override'){openRate(e.detail===0);return}
 if(dailyDraft){
  if(act==='saveRate'||act==='cancelRate'||act==='back'){act==='saveRate'?submitRate():closeRate(false);return}
  if(act==='stepRate'){stepDaily(Number(key));return}
  if(act==='clearRate'){clearRate();return}
 }
 if(page==='pay'){
  if(act==='payRole'){togglePayroll(Number(key));return}
  if(act==='payFold'){togglePayroll();return}
  if(act==='paySearch'||act==='closeSearch'){showPaySearch(act==='paySearch');return}
  if(act==='clearSearch'){
   const input=q('.pr-search input',head);input.value='';filterPay(input);input.focus({preventScroll:true});return
  }
 }
 if(act==='go')go(key);
 if(act==='payment')openPayment(key,Number(button.dataset.operation));
 if(act==='back'){navigateBack();return}

 if(act==='month'){
  const next=inc(month,Number(key));if(next>CURRENT)return;
  loadMonth(next,Number(key))
 }

 if(act==='layout')setLayout(key);
 if(act==='scroll-plan')advancePlan();
 if(act==='tab')switchDaily(key);
 if(act==='scroll-daily')advanceDaily();
 if(act==='copy')copyPlan(key);
 if(act==='check'){receipt(+key);return}
 if(['edit','new','grip','deposit','dropop'].includes(act))showForm(act,key,button,e.detail===0)
});
listen(root,'input',e=>{if(pr.searching&&!modal&&e.target.matches('.pr-search input')&&!e.isComposing)filterPay(e.target)});
listen(root,'compositionend',e=>{if(pr.searching&&!modal&&e.target.matches('.pr-search input'))filterPay(e.target)});
listen(main,'input',e=>{if(dailyDraft?.input===e.target&&!e.isComposing)inputRate(e.target)});
listen(main,'compositionend',e=>{if(dailyDraft?.input===e.target)inputRate(e.target)});
listen(root,'keydown',e=>{
 if(saving||disposed)return;
 if(pr.searching&&!modal){
  if(e.isComposing)return;
  if(e.key==='Escape'){e.preventDefault();showPaySearch(false);return}
  if(e.key==='Enter'&&e.target.matches('.pr-search input')){e.preventDefault();e.target.blur();return}
 }
 if(dailyDraft&&!e.isComposing){
  if(e.key==='Escape'){e.preventDefault();closeRate();return}
  if(e.target===dailyDraft.input){
   if(e.key==='Enter'){e.preventDefault();submitRate();return}
   if(e.key==='ArrowUp'||e.key==='ArrowDown'){e.preventDefault();stepDaily(e.key==='ArrowUp'?100:-100);return}
  }
 }
 if(e.key==='Escape'){e.preventDefault();navigateBack()}
});


function listen(el,type,fn){el.addEventListener(type,fn,{signal})}
const api={refresh,back:navigateBack,destroy};
instances.set(root,api);
api.ready=loadMonth(host.month);
unsubscribe=host.subscribe?.(refresh);
return api;
}
