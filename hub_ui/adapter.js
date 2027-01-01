//==[top]
/* Связка «Районов» с STAR и сервером. Вид, движение и разметка — из пакета;
   здесь только то, что в пакете было выдумано: состояние, запись, снимки,
   переходы в другие разделы. H — мост STAR (owner/index.html). */
const scale=1;
let live=null,shown=false,later=false,missed=false;
/* Что грузится по месту — отчёт, журнал пробега, оплаты, прошлые месяцы.
   Прежний ответ стоит на экране, пока не пришёл новый; после записи и через
   минуту спрашиваем заново. */
const store=new Map();
let used=new Set(),writes=0;
function data(path){
 used.add(path);
 let x=store.get(path);
 if(!x)store.set(path,x={value:null,text:'',miss:false,at:0,stamp:-1,load:false});
 if(!x.load&&(x.stamp!==writes||Date.now()-x.at>6e4))pull(path,x);
 return x
}
async function pull(path,x){
 x.load=true;
 const mark=writes;
 let changed;
 try{
  const r=await H.req('GET',path);
  if(r.status!==200)throw new Error('http');
  const text=JSON.stringify(r.data);
  changed=text!==x.text;x.text=text;x.value=r.data;x.miss=false
 }catch(e){changed=!x.value&&!x.miss;x.miss=!x.value}
 x.load=false;x.at=Date.now();x.stamp=mark;
 if(store.size>40)for(const k of store.keys()){if(store.size<=40)break;if(!used.has(k))store.delete(k)}
 if(changed&&used.has(path))quiet()
}
//==[shift]
function shift(p){
 if(p.left)return 'уехал';
 if(p.role==='Ученик')return p.dayN+'-й день';
 return ({home:'дома',on:'на смене с '+p.time,late:'смену не открыл',closed:'смена закрыта в '+p.closed,none:'не отмечен'})[p.duty]||''
}
//==[area-status]
// Одно правило с чек-листом: район открыт, когда открыли все, и закрыт, когда закрыли все.
function areaStatus(a){
 if(!a.open)return 'не открыт';
 const w=a.closed?a.stay:a.late,did=a.closed?'закрыл':'открыл';
 return !w.length?(a.closed?'закрыт в '+a.closed:'открыт в '+a.open):w.length===1?'не '+did+' '+nameOf(w[0]):'не '+did+'и '+w.length
}
//==[tabs]
// Истории экранов независимы: вкладка «Районы», «По районам» с «Обзора» и страница,
// открытая из CHECK или «Финансов», — из неё «назад» возвращает туда же.
function selectTab(name){
 if(stack.length)saveScroll();
 tabStacks[tab]=stack;tab=name;stack=tabStacks[name]||=[];
 if(!stack.length)enter(name==='finance'?'finance':'home')
}
//==[external]
function external(name,label,fn){H.open(name)}
//==[commit]
/* Запись — на сервере: он проверяет, пишет в журнал и отвечает свежим
   состоянием. Страница меняется только вместе с ним. Не дошло — форма стоит
   открытой, как была, а повтор едет с тем же op_id и второй раз не пишет. */
const newId=()=>Array.from(crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('');
let saving=false,attempt=null;
function hold(on){
 saving=on;phone.classList.toggle('hb-saving',on);
 if(on&&currentEvent?.isConnected&&currentEvent.matches('button'))currentEvent.setAttribute('aria-busy','true');
 else phone.querySelectorAll('[aria-busy]').forEach(e=>e.removeAttribute('aria-busy'))
}
async function call(path,body){
 const key=path+JSON.stringify(body);
 if(attempt?.key!==key)attempt={key,id:newId()};
 const r=await H.req('POST','/api/owner/hub/'+path,{...body,op_id:attempt.id});
 attempt=null;return r
}
// Снимки формы — ссылки на память телефона: сначала они, потом сама запись.
const sent=new Map();
async function uploadAll(v){
 if(Array.isArray(v))return Promise.all(v.map(uploadAll));
 if(v&&typeof v==='object'){const o={};for(const [k,x] of Object.entries(v))o[k]=await uploadAll(x);return o}
 if(typeof v!=='string'||!v.startsWith('blob:'))return v;
 if(!sent.has(v)){
  const r=await H.req('POST','/api/owner/hub/photo',{photo:await H.shrink(v)});
  if(r.status!==200)throw new Error('photo');
  sent.set(v,r.data.id)
 }
 return sent.get(v)
}
// Телефон или машину отдали раньше нас — сказать, кому.
function nowWith(op,a){
 const x=op==='phone.give'?linked('phone',a.id):op==='car.driver'?car(a.id):null,id=x?.holder||x?.driver;
 return !id||id===a.to||person(id)?.left?'':': теперь '+(area(id)?'район ':'')+holderName(id)
}
async function write(op,args,o={}){
 if(saving)return;
 if(!navigator.onLine)return flash('OFFLINE');
 const seen=S.ver;
 hold(true);
 let r;
 try{r=await call('op',{op,args:await uploadAll(args),seen})}
 catch(e){hold(false);H.feel('error');return flash('Не сохранилось')}
 hold(false);
 const d=r.data||{};
 H.feel(r.status===200?'success':'error');
 if(r.status===409&&d.error==='changed'){saveScroll();take(d.state);o.conflict?.();cleanRoutes();render('update');return flash('Уже поменяли'+nowWith(op,args))}
 if(r.status!==200)return refused(op,args,o,d,r.status);
 saveScroll();take(d.state);writes++;o.before?.(d);
 const h=d.event;
 if(!h)return render('update');
 const pairs=o.pairs?(d.pairs||[]):null,open=d.open||[];
 if(o.pop&&stack.length>1)stack.splice(Math.max(1,stack.length-o.pop));
 if(o.to){stack.pop();enter(...o.to)}
 if(o.push&&open[1])enter(open[0],{id:open[1]});
 if(pairs?.length)enter('done',{h,pairs,invite:d.invite||''});
 cleanRoutes();
 render(pairs?.length?'next':o.pop?'prev':'update');
 if(o.done)o.done(d);
 else if(!pairs?.length)flash(o.say||h.text,canUndo(h)?()=>undo(h):null)
}
// Отказ сервера — словом у своего поля; форма остаётся.
const REFUSED={dup_number:'Такой номер уже есть',bad_phone:'Проверьте номер',bad_number:'Проверьте число',bad_date:'Проверьте дату',
 dup_plate:'Такой номер уже есть',dup_rent:'Такой рентакар уже есть',dup_contract:'Такой договор уже есть',name_taken:'Такое имя уже есть',
 car_busy:'Машина занята',in_repair:'Машина в ремонте',leased:'Машина уже в договоре',not_returned:'Машину ещё не вернули',
 owner_only:'Это может только владелец',person_used:'По человеку уже есть записи',blocked:'Вход закрыт',linked:'Уже подключён',
 too_long:'Слишком длинно',no_photo:'Снимок не сохранился, добавьте ещё раз',linked_name:'Название меняют в «Финансах»',
 future_start:'Начало не может быть позже сегодня',early_end:'Конец раньше начала',same_end:'Дата та же',bad_return:'Проверьте дату',
 bad_photo:'Снимок не читается',photo_big:'Снимок слишком большой',no_app:'У этой роли нет входа',future_day:'День ещё не наступил'};
const FIELD={model:['hb-modelField','hb-model','hb-r-v-model'],number:['hb-numberField','hb-lineNum'],plate:['hb-plate','hb-r-v-plate'],color:['hb-color','hb-r-v-color'],
 name:['hb-nameField','hb-new-person-name','hb-r-co-name','hb-r-num'],note:['hb-assetNote','hb-note','hb-r-note','hb-cause','hb-fault','hb-r-co-note'],
 address:['hb-addressField','hb-r-co-address'],phone:['hb-r-co-phone'],contact:['hb-r-co-contact'],days:['hb-remind'],km:['hb-r-return-km','hb-service-km','hb-exam-km'],
 rent:['hb-r-rent'],car:['hb-r-car'],start:['hb-r-start'],end:['hb-r-end','hb-r-extend'],day:['hb-r-returned'],baseKm:['hb-r-baseKm'],limit:['hb-r-limit'],extra:['hb-r-extra']};
// Номер не годится: занят или записан не так — теми же словами, что у сервера.
const numberSays=v=>{if(v)flash(REFUSED[/^\+?[\d ()-]+$/.test(v)&&normalize(v).length>=5?'dup_number':'bad_phone'])};
function refused(op,args,o,d,status){
 const own=o.refused?.(d);
 if(own)return;
 if(status===503||status>=500)return flash('Не сохранилось');
 const box=modalStack.at(-1)||$('.hb-view');
 const el=(FIELD[d.at]||[d.at]).map(id=>id&&box.querySelector('#'+CSS.escape(id))).find(Boolean);
 if(el){el.setAttribute('aria-invalid','true');el.focus({preventScroll:true})}
 flash(REFUSED[d.error]||(d.error==='base_km'?'Последний пробег · '+fmt(d.km)+' км':el?'Проверьте поле':'Не сохранилось'))
}
const same=h=>S.history.find(x=>x.id===h?.id)||h;
const canUndo=h=>!!same(h)?.can;
async function undo(h){
 h=same(h);
 if(!canUndo(h))return flash('Уже поменяли');
 if(saving)return;
 if(!navigator.onLine)return flash('OFFLINE');
 hold(true);
 let r;
 try{r=await call('undo',{id:h.id})}catch(e){hold(false);H.feel('error');return flash('Не сохранилось')}
 hold(false);saveScroll();H.feel(r.status===200?'success':'error');
 if(r.data?.state){take(r.data.state);writes++}
 if(r.status!==200){render('update');return flash(r.data?.error==='changed'?'Уже поменяли':REFUSED[r.data?.error]||'Не сохранилось')}
 if(cur().route==='done')stack.pop();
 cleanRoutes();render('update');flash('Изменение отменено')
}
//==[months]
const nextMonth=(m,d)=>new Date(Date.UTC(+m.slice(0,4),+m.slice(5,7)-1+d,1)).toISOString().slice(0,7);
const monthName=m=>months[+m.slice(5,7)-1]+' '+m.slice(0,4);
function monthSwitch(p,first){
 const m=p.month||TODAY.slice(0,7),last=TODAY.slice(0,7),low=first||p.first||'2026-01';
 const update=d=>{const n=nextMonth(m,d);if(n>last||n<low)return;p.month=n;render()};
 let start;
 return `<div class="hb-month" ${on(e=>start=[e.touches[0].clientX,e.touches[0].clientY],'touchstart')} ${on(e=>{const t=e.changedTouches[0],dx=t.clientX-start[0];if(start[0]>24&&Math.abs(dx)>40&&Math.abs(t.clientY-start[1])<Math.abs(dx))update(dx>0?-1:1)},'touchend')}><button aria-label="Предыдущий месяц" ${on(m<=low?null:()=>update(-1))}>${icon('left')}</button>${monthName(m)}<button aria-label="Следующий месяц" ${on(m>=last?null:()=>update(1))}>${icon('right')}</button></div>`
}
//==[phone-submit]
   const bad=pick==='issue';
   write(returning?'phone.take':'phone.give',{id:t.id,...returning?{}:{to:id},review:{state:bad?'issue':'ok',areas:bad?[...marks]:[],broken:bad&&broken,note:bad?note.value.trim():'',pics:[...pics]}},{pairs:!returning})
 }
//==[assign-phone]
function assignPhone(t,id){
 const u=person(id);
 if(!t||t.removed||t.status!=='свободен'||t.holder||!id||(u&&(u.left||phoneOf(id)))||(!u&&!area(id)&&id!=='Офис')){render();return flash('Уже поменяли'+nowWith('phone.give',{id:t?.id,to:id}))}
 inspectPhone(t,id)
}
//==[shifts-panel]
const waitsOne=title=>/^не (открыл|закрыл) /.test(title||'');
function shiftsPanel(){
 const rows=S.areas.map(a=>{
  const title=areaStatus(a),good=/^(открыт|закрыт) в /.test(title),wait=a.closed?a.stay:a.open?a.late:[];
  const status=title.startsWith('открыт')?a.open:title.startsWith('закрыт')?'закрыт':wait.length===1&&nameOf(wait[0]).length<8?nameOf(wait[0]):wait.length?'ждём '+wait.length:'не открыт';
  return {id:a.id,status,good,title,fn:()=>go('shifts',{area:a.id})}
 });
 const shut=S.areas.filter(a=>areaStatus(a).startsWith('закрыт в')).length;      // тот же счёт, что на «Сменах»
 return '<section class="hb-turns hb-card"><button class="hb-thead" '+on(()=>go('shifts'))+'>'+icon('clock',20)+'<strong>Смены</strong><span class="hb-turn-total hb-skeleton">'+(shut?'Закрыто '+num(shut):'Открыто '+num(opened()))+' из '+num(S.areas.length)+'</span>'+chev()+'</button>'+districtsBar(rows)+'<button class="hb-arrange" '+on(()=>go('areas'))+'>'+icon('swap',17)+'Кто на каком районе'+chev()+'</button></section>'
}
//==[search]
function found(p){
 const v=normalize(p.q),groups=[];
 const matches=(...parts)=>parts.some(t=>normalize(t).includes(v));
 const hit=(group,list,renderItem)=>{if(list.length)groups.push(card(group,list.map(renderItem).join(''),list.length))};
 if(!v)return '';
 hit('Команда',active().filter(x=>matches(x.name)),x=>row(esc(x.name),esc([x.role,districts(x)].filter(Boolean).join(' · ')),()=>go('person',{id:x.id}),'',face(x.name)));
 hit('Машины',S.cars.filter(c=>!c.removed&&matches(c.plate,c.model)),c=>row(esc(c.plate),esc([c.model,c.color].filter(Boolean).join(' · ')),()=>go('car',{id:c.id}),'',icon('car')));
 hit('Рентакары',S.rents.filter(x=>!x.removed&&matches(x.name,x.phone,x.address,x.contact)),x=>row(esc(x.name),esc([x.contact,x.phone].filter(Boolean).join(' · ')),()=>go('rent',{id:x.id}),'',icon('key')));
 hit('Договоры',S.contracts.filter(x=>matches(x.name)),x=>row(esc(x.name),esc([car(x.car)?.plate,linked('rent',x.rent)?.name].filter(Boolean).join(' · ')),()=>go('contract',{id:x.id}),'',icon('doc')));
 hit('Аппараты',S.phones.filter(t=>!t.removed&&matches(t.number,t.model)),t=>row(esc(t.model||'модель не записана'),esc(t.number),()=>go('phone',{id:t.id}),'',icon('phone')));
 hit('Линии районов',S.lines.filter(l=>matches(l.number,l.label)),l=>row(esc(l.number),esc(l.label),()=>go('phones',{line:l.id}),'',code(l.area)));
 hit('Прочее',S.items.filter(i=>!i.removed&&matches(i.name,i.address)),i=>row(esc(i.name),esc(i.group),()=>go('item',{id:i.id}),'',icon('box')));
 return groups.join('')||empty('ничего не нашлось','search')
}
pages.search=p=>{
 const show=()=>{const box=$('#hb-found');box.innerHTML=found(p);bind(box);$('#hb-query').nextElementSibling.hidden=!p.q};
 if(p.focus){p.focus=false;after(()=>$('#hb-query').focus({preventScroll:true}))}
 return page('Поиск',`<label class="hb-search">${icon('search')}<input id="hb-query" type="search" enterkeyhint="search" autocomplete="off" aria-label="Поиск" placeholder="Поиск" value="${esc(p.q)}" ${on(e=>{p.q=e.target.value;show()},'input')}><button aria-label="Очистить" ${p.q?'':'hidden'} ${on(()=>{const e=$('#hb-query');p.q=e.value='';show();e.focus()})}>${icon('x',16)}</button></label><div class="hb-pane" id="hb-found">${found(p)}</div>`)
};
//==[add-save]
      // Проверяет и пишет сервер: имя занято, расстановка уже другая, машину отдали другому.
      const args={role,name,...isDriver?{area:zone,car:c?c.id:''}:isStudent?{mentor:mentor.id,first:draft.start}:
        isOperator?{zones:changes.map(({z,old})=>({area:z,planned:old||''}))}:{}};
      const refused=d=>{
        const said={name_taken:'Такое имя уже есть',zones_changed:'Расстановка изменилась. Выберите районы снова',
          car_busy:'Машина занята',in_repair:'Машина в ремонте',no_mentor:'Выберите наставника',no_area:'Выберите район',owner_only:'Старших добавляет владелец'}[d.error];
        if(!said)return false;
        while(modalStack.length&&modalStack.at(-1)!==form)closeModal();
        if(d.error==='zones_changed'){planned.clear();paint()}
        showError(said);return true
      };
      const record=()=>carInspection(c?[{c,to:{id:'new',name}}]:[],(exams,o)=>write('person.add',{...args,exams},{...o,push:true,pairs:true,refused:d=>refused(d)||o?.refused?.(d)}));
//==[access]
  Object.assign(paths,{
    sendPlane:'M21 3 2 11l8 3 3 7 8-18ZM10 14 21 3',
    duplicate:'M9 8h10q2 0 2 2v9q0 2-2 2H10q-2 0-2-2V10q0-2 1-2ZM15 5V4q0-2-2-2H5Q3 2 3 4v9q0 2 2 2'
  });
  /* Доступ: четыре состояния на всех — не выдан, ссылка выдана, открыт, закрыт.
     Код и ссылка живут только в открытом окне: их каждый раз даёт сервер. */
  const invited=x=>x.link.state==='invited',isBound=x=>x.link.state==='open';
  const manager=x=>x.role==='Старший',sensitive=x=>manager(x)||lead(x);
  const scope=x=>manager(x)?'STAR':lead(x)?'Все районы':x.test?TESTS:districts(x);
  const appRole=x=>esc(x.role)+' · '+esc(scope(x));
  const appReady=x=>!!x&&!x.left&&!!x.link.kind&&!(sensitive(x)&&S.accessLimited);
  const linkUntil=x=>'до '+date(x.link.until);
  const accessState=x=>x.blocked?'Вход закрыт с '+x.blocked:invited(x)?'Ссылка выдана '+linkUntil(x):isBound(x)?'Вход открыт':'Доступ не выдан';
  const accessSaid={'access.revoke':'ссылка отозвана','access.close':'вход закрыт','access.unlock':'вход открыт','access.tracker':'трекер забрали'};
  const accessWrite=(op,x,more,done)=>write(op,{id:x.id,...more},{pop:cur().route==='done'?1:0,done:d=>done?done(d):flash(x.name+' · '+accessSaid[op])});
  function issueAccess(x){
    if(!appReady(x)||x.blocked||manager(x))return flash('Вход недоступен');
    const run=()=>accessWrite('access.issue',x,{},d=>d.ticket?showTicket(d.ticket):showInvite(person(x.id)));
    const bound=isBound(x);
    if(x.role==='Водитель'&&!driver(x))return firstLink(x);
    if(!bound&&!invited(x)){
      if(!sensitive(x))return run();
      return ask('Выдать доступ?',valuePairs([['Сотрудник',esc(x.name)],['Роль',esc(x.role)],['Доступ',esc(scope(x))]])+pair(secondary('Отмена',closeModal),btn('Выдать ссылку',run)));
    }
    ask(bound?'Вход на новом телефоне':'Заменить ссылку?',valuePairs([[esc(x.role),esc(x.name)],[bound?'Старый телефон':'Прежняя ссылка',bound?'сразу потеряет доступ':'перестанет действовать']])+pair(secondary('Отмена',closeModal),btn('Выдать новую ссылку',run)));
  }
  // Вписанный в ведомость руками: первая ссылка ставит его на район, как нового водителя.
  function firstLink(x,zone=x.area){
    const panel=sheet('Ссылка для входа',row(esc(x.name),'Водитель',null,'',face(x.name))+seg(zones(),zone,v=>{closeModal();firstLink(x,v)}),
      btn('Выдать ссылку',()=>accessWrite('access.issue',x,{area:zone},d=>showTicket(d.ticket))));
    panel.querySelector('.hb-sheetFoot .hb-btn').disabled=!zone;
  }
  function disconnect(x){
    const pending=invited(x);
    ask(pending?'Отозвать ссылку?':'Закрыть доступ?',valuePairs([[esc(x.role),esc(x.name)],[pending?'Ссылка':'Вход',pending?'перестанет действовать':'будет закрыт сразу']])+pair(secondary('Отмена',closeModal),btn(pending?'Отозвать':'Закрыть доступ',()=>accessWrite(pending?'access.revoke':'access.close',x,{}),'danger')));
  }
  function unlockAccess(x){
    if(x.blocked&&driver(x))accessWrite('access.unlock',x,{});
  }
  // Выданный трекер открывается настройкой — её можно отправить ещё раз; забрать — оттуда же.
  function trackerAccess(x,take=false){
    if(x.tracker&&!take)return fetchFor(x,'&what=tracker',t=>showTracker(person(t.id),t));
    ask((take?'Забрать':'Выдать')+' трекер?',valuePairs([[esc(x.role),esc(x.name)],['Трекер',take?'выдан':'не выдан']])+pair(secondary('Отмена',closeModal),
      btn(take?'Забрать':'Выдать',()=>accessWrite('access.tracker',x,{on:!take},d=>d.tracker?showTracker(person(x.id),d.tracker):flash(x.name+' · '+accessSaid['access.tracker'])))));
  }
  // Отправить и скопировать: одно окно на ссылку, код и настройку трекера.
  function handOver(title,body,value,said){
    const status=()=>panel.querySelector('.hb-invite-status');
    const copyValue=async e=>{
      const button=e.currentTarget;
      if(await H.copy(value)){button.innerHTML=icon('check',17)+'Скопировано';status().textContent=said+' '+(said==='Код'?'скопирован':'скопирована');return}
      const range=document.createRange(),selection=getSelection();
      range.selectNodeContents(panel.querySelector('.hb-invite-url'));selection.removeAllRanges();selection.addRange(range);
      status().textContent=said+' '+(said==='Код'?'выделен':'выделена')
    };
    const actions=btn(icon('sendPlane',18)+'Отправить в Telegram',()=>H.share(value))+pair(btn(icon('duplicate',16)+'Скопировать',copyValue,'second'),btn('Готово',closeModal,'second'));
    const panel=sheet(title,block(body),'<div class="hb-invite-actions"><div role="status" aria-live="polite" class="hb-invite-status"></div>'+actions+'</div>');
    return panel
  }
  const inviteWho=x=>'<div class="hb-invite-who">'+face(x.name)+'<div class="hb-main"><div class="hb-name">'+esc(x.name)+'</div>'+minor(appRole(x))+'</div></div>';
  // Точка уже была — трекер настроен; ни одной — ещё нет. Только что выданный об этом молчит.
  function showTracker(x,t){
    const text=t.text,seen=t.time?'Последняя точка '+(t.day===TODAY?'сегодня':date(t.day))+' · '+t.time:t.time===''?'Точек ещё не было':'';
    const taken='<div class="hb-invite-valid">'+icon('map',16)+'<div>Трекер выдан'+minor(seen)+'</div><button class="hb-act" '+on(()=>trackerAccess(person(x.id),true))+'>Забрать</button></div>';
    handOver('Трекер',inviteWho(x)+taken+'<div class="hb-invite-data"><div class="hb-invite-url hb-invite-text">'+esc(text)+'</div></div>',text,'Настройка')
  }
  let asking=false;
  const showInvite=x=>{if(appReady(x)&&!x.blocked)fetchFor(x,'',showTicket)};
  async function fetchFor(x,what,show){
    if(asking)return;
    asking=true;hold(true);
    let r;
    try{r=await H.req('GET','/api/owner/hub/ticket?id='+encodeURIComponent(x.id)+what)}catch(e){r={status:0}}
    asking=false;hold(false);
    if(r.status===200)return show(r.data);
    if(r.data?.state){take(r.data.state);render();return flash('Доступ изменился')}
    flash(REFUSED[r.data?.error]||'Не удалось загрузить')
  }
  function showTicket(t){
    const x=person(t.id);
    if(!x||!(t.link||t.code))return flash('Адрес бота не настроен');
    const value=t.link||t.code,codeOnly=!t.link,known=!!t.open;
    const credential=known?'<div class="hb-invite-data"><div class="hb-invite-caption">Ссылка на приложение</div><div class="hb-invite-url">'+esc(value)+'</div></div>':'<div class="hb-invite-data">'+(codeOnly?'':'<div class="hb-invite-caption">Код входа</div>')+'<div class="hb-invite-code '+(codeOnly?'hb-invite-url':'')+'">'+esc(t.code)+'</div>'+(codeOnly?'':'<div class="hb-invite-url">'+esc(value)+'</div>')+'</div>';
    const limit=known?'<div class="hb-invite-valid hb-known">'+icon('shield',17)+'Вход открыт</div>':'<div class="hb-invite-valid">'+icon('clock',16)+'<div>до '+date(t.until)+' · Один вход</div><button class="hb-act" '+on(()=>disconnect(person(t.id)))+'>Отозвать</button></div>';
    const panel=handOver(known?'Ссылка на вход':codeOnly?'Код для входа':'Ссылка для входа',inviteWho(x)+credential+limit,value,codeOnly?'Код':'Ссылка');
    reveal(panel.querySelector('.hb-invite-code'),6,270,65);
  }
  // Трекер — не вход: старшему его выдаёт любой в STAR, водителю — как только он в реестре.
  const tracked=x=>!x.left&&(driver(x)||manager(x));
  const managed=x=>appReady(x)||manager(x)&&!x.left;
  function manageAccess(x){
    if(!managed(x))return;
    const detail=row(esc(x.name),appRole(x),null,'',face(x.name));
    const action=!appReady(x)?'':manager(x)?btn(icon('shield',17)+'Управлять доступом',()=>H.open('managers')):
      x.blocked?btn('Открыть доступ',()=>unlockAccess(x)):
      isBound(x)?btn(icon('link',17)+'Ссылка на вход',()=>showInvite(x)):
      invited(x)?btn(icon('link',17)+'Показать ссылку',()=>showInvite(x)):
      btn(icon('link',17)+'Выдать ссылку',()=>issueAccess(x));
    const extra=(!x.blocked&&invited(x)?row('Выдать новую ссылку','',()=>issueAccess(x),'',icon('link',18)):'')+
      (driver(x)&&isBound(x)&&!x.blocked?row('Вход на новом телефоне','',()=>issueAccess(x),'',icon('phone',18)):'')+
      (tracked(x)?row('Трекер',x.tracker?'выдан':'не выдан',()=>trackerAccess(x),'',icon('map',18)):'')+
      (!x.blocked&&!manager(x)&&(invited(x)||isBound(x))?row(invited(x)?'Отозвать ссылку':'Закрыть доступ','',()=>disconnect(x),'',icon('x',18),'hb-bad'):'');
    const fact=x.blocked?valuePairs([['Причина','Пропала геопозиция']]):'';
    sheet('Доступ в приложение',block(detail+fact+(action?'<div class="hb-invite-main">'+action+'</div>':''))+(extra?block(extra):''));
  }
  // Офису и ученику приложения нет: выдавать нечего, строка ведёт на карточку.
  const noApp=x=>!x.left&&!x.link.kind;
  function accessRow(x,profile=false){
    const allowed=appReady(x);
    const label=!allowed||manager(x)?'':x.blocked?'Открыть доступ':isBound(x)?'Ссылка на вход':invited(x)?'Ссылка':'Выдать ссылку';
    const run=()=>x.blocked?unlockAccess(x):isBound(x)||invited(x)?showInvite(x):issueAccess(x);
    const action=label?'<button class="hb-act hb-invite-act '+(x.link.state==='none'?'hb-invite-first':'')+'" '+on(run)+'>'+label+'</button>':'';
    const zone=x.area||op(x)&&districts(x);
    const chips=zone?zone.split(', ').filter(a=>area(a)).map(a=>'<span class="hb-team-code">'+esc(a)+'</span>').join(''):'';
    const title=profile?'Доступ в приложение':esc(x.name)+chips;
    let info=esc(accessState(x))+(x.blocked&&profile?' · Пропала геопозиция':tracked(x)&&x.tracker?' · трекер выдан':'');
    if(!profile&&!x.blocked)info=esc(x.role)+(invited(x)?' · '+esc(linkUntil(x)):'');
    if(!allowed)info=x.left?'Доступ закрыт · уехал':noApp(x)?esc(x.role):'Только владелец';
    const titleText='<div class="hb-name">'+title+(managed(x)||noApp(x)?chev():'')+'</div>';
    const button='<button class="hb-invite-person" '+on(managed(x)?()=>manageAccess(x):noApp(x)?personLink(x):null)+'>'+(profile?'<span class="hb-invite-key">'+icon('key',18)+'</span>':face(x.name))+'<div class="hb-main">'+titleText+minor(info,x.blocked?'hb-bad':invited(x)?'hb-gold':'')+'</div></button>';
    return '<div class="hb-access-row" data-access="'+esc(x.id)+'">'+button+action+'</div>';
  }
  // Ученику приложение не нужно: ссылка появится, когда он станет водителем.
  const accessBar=x=>learner(x)||noApp(x)?'':'<section class="hb-card hb-access-bar">'+accessRow(x,true)+'</section>';
  // Тест-водитель — не команда: вход, трекер и машина, больше у него ничего нет.
  const TESTS='Тест-район',testers=()=>S.people.filter(x=>x.test);
  const testScreen=(x,p)=>ppRoute(esc(x.name),accessBar(x)+listPanel(p,'test',driverMachine(x)+histCard('person',x.id),'hb-pp-profile hb-few'),{sub:esc(x.role)+' · '+TESTS});
//==[staff-invite]
  api.staffInvite=id=>{const x=person(id);if(!appReady(x)||manager(x)||x.link.state!=='none'||x.blocked)return '';
    return '<div class="hb-invite-main">'+btn(icon('link',17)+'Выдать ссылку',()=>issueAccess(x))+'</div>'};
//==[promote]
  function promote(x){
    let zone=x.area;
    const save=()=>write('trainee.promote',{id:x.id,area:zone},{done:d=>d.ticket?showTicket(d.ticket):flash('Водитель добавлен')});
    const panel=()=>sheet('Сделать водителем',row(esc(x.name),'Ученик',null,'',face(x.name))+seg(zones(),zone,v=>{zone=v;closeModal();panel()}),btn('Сделать водителем',save));
    panel();
  }
//==[person-result]
    // Итог за те же 30 дней, что «Месяц» на «Обзоре» и на «По районам».
    const got=job30(x),r=got.row;
    const result=learner(x)||manager(x)||lead(x)||outside(x)?'':got.load?'<div class="hb-loading" inert>'+card('',row('Результат · 30 дней','Доставлено · опозданий'))+'</div>':
      card('',row('Результат · 30 дней',r?'Доставлено '+fmt(r.done)+(r.late==null?'':' · опозданий '+fmt(r.late))+' · оценка '+(r.rating?String(r.rating).replace('.',','):'—'):got.miss?'не удалось загрузить':'заказов нет',r?()=>go('result',{id:x.id,period:'month'}):got.miss?()=>reload(true):null,'',icon('arrow')));
//==[roster-save]
  function saveRoster(p){
    const draft=p.draft||{};
    if(!Object.keys(draft).length)return;
    write('roster',{draft},{before:()=>{p.draft={}},conflict:()=>{p.draft={}}})
  }
//==[roster-extra]
    const lost=roster.filter(x=>!area(draftArea(p,x)));
    const withCar=(x,open)=>row(esc(x.name),carOf(x.id)?carTitle(carOf(x.id))+dash+plate(carOf(x.id)):'без машины',open,'',face(x.name));
    const test=(lost.length?card('Без района',lost.map(x=>withCar(x,()=>selectArea(x,p))).join(''),lost.length):'')+
      card(TESTS,testers().map(x=>withCar(x,personLink(x))).join('')||'<div class="hb-pp-empty">никого нет</div>',testers().length||'');
//==[shift-day]
  /* День смен одним видом: сегодня — из общего состояния, прошлые дни — из
     журнала смен. Уехавших в прошлых днях по имени не называем. */
  const weekday=iso=>new Date(iso+'T12:00:00Z').toLocaleDateString('ru-RU',{weekday:'long',timeZone:'UTC'});
  const pastPath=day=>'/api/owner/stock/shifts?day='+day;
  function memberNow(x){
    const s=shift(x);
    return {x,name:x.name,student:learner(x),state:s,home:x.duty==='home',from:x.time,to:x.closed,
      level:learner(x)||!/^(on|late)$/.test(x.duty)?'usual':x.duty==='on'?'on':'off'}
  }
  function board(day){
    if(day===TODAY)return S.areas.map(a=>{
      const title=areaStatus(a),crew=[...drivers(a.id),...active().filter(x=>learner(x)&&x.area===a.id&&x.start<=TODAY)].map(memberNow);
      crew.sort((m,n)=>Number(n.level==='off')-Number(m.level==='off')||Number(m.student)-Number(n.student)||Number(m.x.base!==a.id)-Number(n.x.base!==a.id));
      return {id:a.id,name:a.name,open:a.open,closed:a.closed,title,ok:/^(открыт|закрыт) в /.test(title),op:a.op,opName:opName(a),
        opState:!a.op||person(a.op)?.left?'':lead(person(a.op))?'все районы':shift(person(a.op)),crew}
    });
    const got=data(pastPath(day));
    if(!got.value)return got.miss?false:null;
    const rows=got.value.list.flatMap(d=>d.day===day?d.rows:[]);
    if(!rows.length)return [];
    return S.areas.map(a=>{
      const mine=rows.filter(r=>r.code===a.id),opened=mine.find(r=>r.kind==='open'),shut=mine.find(r=>r.kind==='close');
      const open=clock(opened?.at),closed=clock(shut?.at),who=(shut||opened)?.operator||'';
      const p=S.people.find(x=>x.name===who||x.id===who);
      const crew=((shut||opened)?.crew||[]).map(m=>{
        const x=person(m.name),from=clock(m.opened_at),to=clock(m.closed_at),known=x&&!x.left?x:null;
        const state=to?'смена закрыта в '+to:from?'смену не закрыл':m.working===false?'дома':m.working?'смену не открыл':'не отмечен';
        return {x:known,name:known?known.name:'Сотрудник',student:false,state,home:m.working===false,from,to,level:/^смену не/.test(state)?'off':'usual'}
      });
      const title=closed?'закрыт в '+closed:open?'не закрыт':'не открыт';
      return {id:a.id,name:a.name,open,closed,title,ok:!!closed,op:p&&!p.left?p.id:'',opName:!who?'не назначен':p?.left?'Сотрудник':p?.name||who,opState:closed?'смена закрыта':open?'смену не закрыл':'',crew}
    })
  }
  const clock=at=>at?H.clock(at):'';
  function shiftSheet(m,a,day){
    const details=[['Район',a.id+' · '+esc(a.name)],['День',date(day)],...m.from?[['Открыл смену',esc(m.from)],['Закрыл смену',esc(m.to||(day===TODAY?'ещё на смене':'не закрыл'))]]:[['Смена',esc(m.state)]]];
    if(day===TODAY&&m.x?.blocked)details.push(['Вход','закрыт с '+esc(m.x.blocked)]);
    sheet(esc(m.name),block(valuePairs(details)),m.x?btn(icon('user',17)+'Карточка',personLink(m.x),'second'):'');
  }
//==[shift-pages]
  function dayBar(p){
    const day=p.day||TODAY,today=day===TODAY;
    const choose=iso=>{p.day=iso;render()};
    const calendar=()=>pickDate('Смены',day,iso=>{if(iso&&iso<=TODAY)choose(iso);else flash('День ещё не наступил')});
    const label=today?'Сегодня':daysBetween(day,TODAY)===1?'Вчера':yearDate(day);
    const attr=(available,fn)=>available?on(fn):'disabled';
    return '<div class="hb-card hb-pp-day"><button aria-label="Предыдущий день" '+on(()=>stepDay(p,-1))+'>'+icon('left',17)+'</button><button '+on(()=>choose(TODAY))+'><span class="hb-name">'+label+'</span>'+minor((today||label==='Вчера'?date(day)+' · ':'')+weekday(day))+'</button><button aria-label="Следующий день" '+attr(!today,()=>stepDay(p,1))+'>'+icon('right',17)+'</button><button aria-label="Календарь" '+on(calendar)+'>'+icon('calendar',19)+'</button></div>';
  }
  function shiftsPicker(p,list,selected){
    return districtsBar(list.map(a=>{
      const one=a.title.match(/^не (?:открыл|закрыл) (.+)$/),many=a.title.match(/^не (?:открыли|закрыли) (\d+)$/);
      const status=a.ok?a.title.slice(-5):one?one[1]:many?many[1]+' ждём':a.title;
      return {id:a.id,status,good:a.ok,selected:a.id===selected,fn:()=>{p.area=a.id;render()},title:a.title};
    }));
  }
//==[shift-driver]
  function shiftDriver(m,a,day){
    const now=day===TODAY,x=m.x,studying=m.student,running=m.level==='on';
    const tag=studying?'ученик':running?m.from:m.from&&m.to?m.from+'–'+m.to:m.state.replace(/^смену /,'').replace(/^смена /,'');
    const c=now&&x?carOf(x.id):null,level=m.level==='off'?'bad':running?'good':'muted';
    const note=!now||studying?'':x.blocked?'вход закрыт':c?.repair?'в ремонте':c?.waiting?'ждём пробег':'';
    const show=studying?personLink(x):()=>shiftSheet(m,a,day);
    const title='<span class="hb-pp-line">'+face(m.name)+'<span class="hb-name">'+esc(m.name)+'</span>'+chev()+'</span>';
    const state='<span class="hb-pp-dstat hb-'+level+'">'+tickArc+'<span class="hb-dial-read">'+(running?'<small>на смене с</small><span class="hb-num">'+esc(tag)+'</span>':icon(studying?'user':m.home?'house':m.to?'check':'clock',20)+'<span>'+esc(tag)+'</span>')+'</span></span>';
    const main='<button class="hb-duty-person" '+on(show)+'>'+title+state+'</button>';
    const link=studying&&person(x.mentor)?personLink(person(x.mentor)):!studying&&c?()=>go('car',{id:c.id}):null;
    const term=studying?pName(x.mentor):c?c.plate:'без машины';
    const details=!now?'':'<'+(link?'button '+on(link):'div')+' class="hb-pp-detail">'+icon(studying?'user':'car',18)+'<span class="'+(!studying&&c?'hb-num':'')+'">'+esc(term)+'</span>'+(link?chev():'')+'</'+(link?'button':'div')+'>';
    return '<div class="hb-pp-duty" data-level="'+level+'">'+main+(note?'<div class="hb-duty-note">'+esc(note)+'</div>':'')+details+'</div>';
  }
  function allShifts(p){
    const parent=stack.at(-2);
    if(parent?.route==='shifts'&&!parent.p.area){parent.p.day=p.day||TODAY;back()}
    else go('shifts',{day:p.day||TODAY})
  }
  function watchBoard(p,list,day){
    const tile=a=>{
      const mark=a.ok?a.closed?'shut':'up':'wait';
      const tag=m=>'<span class="hb-watch-member" data-duty="'+(m.student?'usual':m.level)+'" aria-label="'+esc(m.name+' · '+m.state)+'">'+(m.student?icon('study',14):m.home?icon('house',13):'')+esc(m.name)+'</span>';
      return '<button class="hb-watch-row" data-area="'+a.id+'" data-watch="'+mark+'" '+on(()=>go('shifts',{area:a.id,day}))+'>'+
       '<span class="hb-watch-head">'+code(a.id)+'<span class="hb-watch-name">'+esc(a.name)+'</span><span class="hb-watch-state">'+icon(a.closed&&a.ok?'closed':a.ok?'rise':'clock',16)+esc(a.title)+'</span>'+chev()+'</span>'+
       '<span class="hb-watch-team"><span class="hb-watch-operator'+(a.op||day!==TODAY?'':' hb-bad')+'">'+icon('headset',15)+esc(a.opName)+'</span><span class="hb-watch-crew">'+(a.crew.length?a.crew.map(tag).join(''):'нет водителей')+'</span></span></button>'
    };
    return '<div class="hb-watch">'+list.map(tile).join('')+'</div>'
  }
  pages.shifts=p=>{
    const day=p.day||TODAY,list=board(day),now=day===TODAY;
    if(p.area&&stack.at(-2)?.route==='shifts'&&!stack.at(-2).p.area)stack.at(-2).p.day=day;
    if(!list||!list.length)return ppRoute('Смены',dayBar(p)+(list===false?failed():list?empty('нет данных','calendar'):bones(5)));
    const sub='Открыто '+list.filter(a=>a.open&&!a.closed&&a.ok).length+' из '+list.length+' · закрыто '+list.filter(a=>a.closed&&a.ok).length;
    if(!p.area)return ppRoute('Смены',dayBar(p)+watchBoard(p,list,day),{sub,foot:btn(icon('swap',18)+'Кто на каком районе',()=>go('areas'),'second')});
    const a=list.find(x=>x.id===p.area)||list[0],operator=person(a.op),opState=a.opState||'не открыт';
    const head=areaHead(a,'','<span role="status" class="hb-pp-state '+stateClass(a.title)+'">'+esc(a.title)+'</span>');
    const opRow=row(esc(a.opName),'Оператор',operator?personLink(operator):null,status(esc(opState),stateClass(opState)),icon('user'));
    const cap=a.crew.some(m=>m.student)?'Водители и ученики':'Водители';
    const grid='<div class="hb-pp-dutygrid'+(a.crew.length>2?' hb-compact':'')+'">'+a.crew.map(m=>shiftDriver(m,a,day)).join('')+'</div>';
    const working=a.crew.filter(m=>m.level==='on').length;
    const group='<section class="hb-card hb-crew"><div class="hb-head"><h2>'+icon('steer',20)+cap+num(a.crew.length)+'</h2>'+(now?'<span class="hb-onshift">На смене <b>'+working+'</b></span>':'')+'</div>';
    const body=dayBar(p)+shiftsPicker(p,list,a.id)+block(head+opRow)+group+listPanel(p,a.id+day,a.crew.length?grid:empty('нет водителей','people'),'hb-pp-duties')+'</section>';
    return ppRoute('Смены',body,{sub,act:act('<span class="hb-all-areas">'+icon('grid',16)+'Все районы</span>',()=>allShifts(p)),foot:btn(icon('swap',18)+'Кто на каком районе',()=>go('areas',{area:a.id}),'second')});
  };
//==[car-inspection]
/* Осмотр машины при выдаче, возврате и передаче. Пробег и осмотр старший
   заполняет, если хочет (правка владельца, 31 дек 2026): пустое поле не держит
   кнопку. Число меньше прежнего не запрещено — сервер переспросит, как у
   водителя. plans — [{c, to, action}], send(exams, o) шлёт одну запись на всех. */
const KM_ASK={less:last=>'Меньше прошлого · '+fmt(last)+' км',jump:last=>'Намного больше прошлого · '+fmt(last)+' км',small:()=>'На одометре обычно пять–шесть цифр'};
const kmClean=v=>String(v??'').replace(/[\s\u00a0]/g,'');
// Переспрос о странном пробеге: одно окно на осмотр, ремонт и возврат рентакару.
function askKm(d,again,fix){
 if(d.error!=='km_ask')return false;
 const c=car(d.car);
 ask('Пробег '+fmt(d.km)+' км — верно?',row(esc(c?.plate||'Новая машина'),esc((KM_ASK[d.why]||KM_ASK.less)(d.last)),null,'',icon('gauge',19))+pair(btn('Исправить',()=>{closeModal();fix?.()},'second'),btn('Всё верно',()=>{closeModal();again()})));
 return true
}
function carInspection(plans,send,final=''){
 if(!plans.length)return send({},{});
 let index=0,layer;
 const steps=plans.map(p=>{
   const {c}=p,base=examInitial(c),from=c.driver||'',to=p.to?.id||'';
   return {...p,base,from,to,toName:p.to?.name,lower:examMinKm(c),value:'',choice:'',areas:new Set(base?.areas||[]),text:'',pics:[],dial:'',sure:false}
 });
 function release(url){if(url&&imageCache.has(url)){URL.revokeObjectURL(url);imageCache.delete(url)}}
 const accept=f=>{if(!f||!f.type.startsWith('image/')||!f.size)return '';const url=URL.createObjectURL(f);imageCache.add(url);return url};
 const mode=s=>s.from&&s.to?'Передача машины':s.from?'Возврат машины':'Выдача машины';
 const word=s=>s.action||(s.from&&s.to?'Передать':s.from?'Забрать':'Выдать');
 const personLabel=id=>person(id)?.left&&cur().route==='person'?person(id).name:examPerson(id);
 const node=selector=>layer.querySelector(selector);
 const chip=label=>'<button data-mark="'+label+'" aria-pressed="false" '+on(()=>toggle(label))+'>'+label+'</button>';
 const last=s=>s.lower?'Последний · '+fmt(s.lower)+' км':'Пробег не записан';
 function top(s){
   const who=s.from&&s.to?esc(personLabel(s.from))+icon('arrow',16)+esc(s.toName):icon(s.from?'getBack':'letGo',16)+esc(s.from?personLabel(s.from):s.toName);
   return '<div class="hb-exam-car">'+api.plateSign(s.c)+'<span class="hb-main"><strong>'+esc(s.c.model)+'</strong><span>'+who+'</span></span>'+(steps.length>1?'<b>'+ (index+1)+' из '+steps.length+'</b>':'')+'</div>'
 }
 function baseline(s){
   if(!s.from)return '';
   const b=s.base;
   if(!b)return '<div class="hb-exam-base hb-no-baseline">'+icon('history',18)+'При выдаче<span>Нет осмотра</span></div>';
   return '<section class="hb-exam-base"><div class="hb-exam-base-title"><strong>При выдаче</strong><small>'+date(b.day)+'</small>'+(b.km==null?'':num(b.km,'км'))+'</div><div class="hb-exam-before">'+
    '<div class="hb-main"><b class="'+(b.areas.length?'hb-gold':b.looked?'hb-good':'')+'">'+esc(b.areas.length?b.areas.join(' · '):b.looked?'Без повреждений':'Нет осмотра')+'</b>'+(b.note?'<p>'+esc(b.note)+'</p>':'')+'</div></div>'+
    '<div class="hb-proofs">'+(b.dial?proofButton(b.dial,0,'Одометр · при выдаче'):'')+b.pics.map((src,i)=>proofButton(src,i,'При выдаче')).join('')+'</div></section>'
 }
 function reading(s){
   return '<div class="hb-exam-meter"><label for="hb-exam-km">'+icon('gauge',18)+'Пробег<span class="hb-km-diff" aria-live="polite">'+last(s)+'</span></label>'+
    '<div class="hb-odo-input"><div class="hb-km-field"><input type="text" inputmode="numeric" id="hb-exam-km" autocomplete="off" maxlength="9" value="'+esc(s.value)+'"><span>км</span></div><div class="hb-exam-dial"></div></div><input hidden type="file" id="hb-exam-dial" accept="image/*" aria-label="Снимок одометра"></div>'
 }
 function panel(s){
   const opts=s.base?.looked?['Без изменений','Есть изменения']:['Без повреждений','Есть повреждения'];
   const choices='<div class="hb-choice-condition">'+opts.map((t,i)=>'<button aria-pressed="false" '+on(()=>choose(s.choice===(i?'damage':'ok')?'':i?'damage':'ok'))+'>'+icon(i?'inspect':'check',17)+'<span>'+t+'</span></button>').join('')+'</div>';
   const detail='<div class="hb-car-damage" hidden><div class="hb-car-map">'+carConditionMap()+examZones.map(chip).join('')+'</div><textarea id="hb-exam-note" rows="2" aria-label="Заметка" maxlength="180" placeholder="Заметка">'+esc(s.text)+'</textarea></div>';
   const photos='<div class="hb-photo-pick"><input type="file" hidden accept="image/*" id="hb-exam-pics" multiple aria-label="Фото машины"><div class="hb-proofs"></div><button class="hb-add-photo" aria-label="Добавить фото" '+on(()=>node('#hb-exam-pics').click())+'>'+icon('camera',19)+'<span>Добавить фото</span></button></div>';
   return top(s)+'<div class="hb-exam-frame">'+baseline(s)+'<div class="hb-exam-current">'+reading(s)+'<div class="hb-exam-choice-title">'+icon('inspect',18)+(s.from&&s.to?'При передаче':s.from?'При возврате':'При выдаче')+'</div>'+choices+detail+photos+'<div class="hb-exam-compare"></div></div></div>'
 }
 function actions(s){
   const goOn=index===steps.length-1?(steps.length>1?final||'Передать':word(s)):'Далее';
   return (index?btn(icon('left',16)+'Назад',()=>move(-1),'second'):'')+btn(goOn+(index<steps.length-1?icon('right',16):''),submit)
 }
 function init(){
   const s=steps[index],input=node('#hb-exam-km'),dial=node('#hb-exam-dial'),files=node('#hb-exam-pics'),note=node('#hb-exam-note');
   input.oninput=()=>{s.value=input.value;s.sure=false;validate()};
   input.onblur=()=>validate(true);
   note.oninput=()=>{s.text=note.value;validate()};
   dial.onchange=()=>{
     const url=accept(dial.files[0]);dial.value='';
     if(!url)return flash('Фото не открылось');
     release(s.dial);s.dial=url;images()
   };
   files.onchange=()=>{
     const urls=[...files.files].map(accept).filter(Boolean);
     files.value='';if(!urls.length)return flash('Фото не открылось');
     s.pics.push(...urls);images();const body=node('.hb-body');body.scrollTop=body.scrollHeight
   };
   images();choose(s.choice,false);node('.hb-body').scrollTop=0
 }
 const typed=s=>/^\d{1,7}$/.test(kmClean(s.value))?Number(kmClean(s.value)):null;
 function images(){
   const s=steps[index],album=node('.hb-exam-current .hb-proofs'),dial=node('.hb-exam-dial');
   album.innerHTML=s.pics.map((url,i)=>proofButton(url,i,'Фото машины',n=>{release(s.pics.splice(n,1)[0]);images()})).join('');
   dial.innerHTML=s.dial?proofButton(s.dial,0,'Снимок одометра',()=>{release(s.dial);s.dial='';images()}):'<button aria-label="Фото одометра" '+on(()=>node('#hb-exam-dial').click())+'>'+icon('camera',20)+'<span>Одометр</span></button>';
   const compare=node('.hb-exam-compare');compare.innerHTML=carPhotoCompare(s.base,{get km(){return typed(s)},pics:s.pics,dial:s.dial});bind(compare);
   bind(album);bind(dial);album.scrollLeft=album.scrollWidth;validate()
 }
 function toggle(t){
   const s=steps[index];
   if(s.areas.has(t))s.areas.delete(t);else s.areas.add(t);
   marks();validate()
 }
 function marks(){
   const s=steps[index];
   for(const e of layer.querySelectorAll('[data-mark]'))e.setAttribute('aria-pressed',String(s.areas.has(e.dataset.mark)));
   for(const e of layer.querySelectorAll('[data-part]'))e.classList.toggle('hb-hit',s.areas.has(e.dataset.part))
 }
 function choose(k,motion=true){
   const s=steps[index],prev=s.choice,detail=node('.hb-car-damage'),body=node('.hb-body');
   s.choice=k;
   layer.querySelectorAll('.hb-choice-condition button').forEach((el,i)=>el.setAttribute('aria-pressed',String(k===(i?'damage':'ok'))));
   detail.hidden=k!=='damage';
   if(motion&&k==='damage'&&prev!==k){
     cascade(detail.children,7,0,45);
     requestAnimationFrame(()=>{if(body.isConnected&&body.scrollHeight>body.clientHeight)body.scrollTop=body.scrollHeight-body.clientHeight})
   }
   marks();validate()
 }
 function validate(force=false){
   const s=steps[index],v=kmClean(s.value),n=Number(v),known=s.base?.areas||[];
   const wrong=!!v&&!/^\d{1,7}$/.test(v),less=!wrong&&!!v&&n<s.lower&&(force||v.length>=String(s.lower).length);
   const edited=!s.base?.looked||s.text.trim()||s.pics.length||[...s.areas].some(z=>!known.includes(z))||known.some(z=>!s.areas.has(z));
   const assessed=s.choice!=='damage'||edited&&(s.areas.size||s.text.trim()||s.pics.length||known.length);
   const diff=node('.hb-km-diff'),source=s.base?.km??s.lower;
   diff.className='hb-km-diff'+(wrong||less?' hb-bad':v&&n>=s.lower&&s.base?.km!=null?' hb-gold':'');
   diff.textContent=wrong?'До 7 цифр':less?'Меньше прошлого · '+fmt(s.lower)+' км':v&&source&&n>=s.lower?'+'+fmt(n-source)+' км'+(s.base?.km!=null?' с выдачи':''):last(s);
   node('#hb-exam-km').setAttribute('aria-invalid',String(wrong));
   node('.hb-sheetFoot button:last-child').disabled=wrong||!assessed;
   return !wrong&&!!assessed
 }
 function move(step){
   index+=step;const s=steps[index],body=node('.hb-body'),foot=node('.hb-sheetFoot');
   node('.hb-modalHead h2').textContent=mode(s);
   body.innerHTML=panel(s);foot.innerHTML=actions(s);
   bind(body);bind(foot);init();reveal(body,0,275,0,step*16)
 }
 function submit(){
   if(saving||!validate(true))return;
   if(index<steps.length-1)return move(1);
   const exams={};
   for(const s of steps){
     const km=typed(s);
     if(km==null&&!s.choice&&!s.pics.length&&!s.dial)continue;
     const bad=s.choice==='damage';
     exams[s.c.id]={state:s.choice,km,areas:bad?[...s.areas]:[],note:bad?s.text.trim():'',pics:[...s.pics],dial:s.dial,sure:s.sure}
   }
   send(exams,{refused:d=>{
     const i=steps.findIndex(s=>s.c.id===d.car),s=steps[i];
     if(d.error==='bad_km'&&s){if(i!==index)move(i-index);node('#hb-exam-km').focus();flash('Проверьте пробег');return true}
     return !!s&&askKm(d,()=>{s.sure=true;submit()},()=>{if(i!==index)move(i-index);node('#hb-exam-km').focus()})
   }})
 }
 layer=sheet(mode(steps[0]),panel(steps[0]),actions(steps[0]));
 node('.hb-sheet').classList.add('hb-auto-inspect');
 layer.disposeInspection=()=>{for(const step of steps){release(step.dial);step.pics.forEach(release)}};
 init()
}
//==[car-new]
  function newCar(leased=false,rentId=''){
    const variants=['Своя','В аренде'];
    const choose=seg(variants,variants[+leased],v=>{
      leased=v===variants[1];const sheetRoot=$('#hb-model').closest('.hb-sheet');
      sheetRoot.querySelectorAll('.hb-seg button').forEach((el,i)=>el.setAttribute('aria-selected',i===Number(leased)));
      sheetRoot.querySelector('.hb-sheetFoot button').textContent=leased?'Далее':'Добавить';
    });
    sheet('Новая машина',choose+carFields(),btn(leased?'Далее':'Добавить',()=>{
      const obj=carValues();
      if(!obj)return;
      if(leased)return api.contractForm({car:'new',newCar:{id:'new',...obj},rent:rentId});
      write('car.add',obj,{push:true,pairs:true});
    }));
  }
  function saveCar(c,p){
    const obj=carValues(c);
    if(!obj)return;
    if(['plate','model','color'].every(k=>c[k]===obj[k])){p.edit=false;render();return}
    write('car.edit',{id:c.id,...obj},{before:()=>{p.edit=false}});
  }
  function removeCar(c){
    if(c.repair||api.leaseFor(c.id))return;
    const objects=itemsOf(c.id);
    const labels=[c.driver&&['Водитель',driverName(c)+' → без машины'],...objects.map(i=>[i.name,'свободно'])].filter(Boolean);
    ask('Удалить '+esc(c.plate)+' из списка?',(labels.length?detailPairs(labels):'')+pair(btn('Отмена',closeModal,'second'),btn('Удалить',()=>
      carInspection(c.driver?[{c,action:'Забрать и удалить'}]:[],(exams,o)=>write('car.remove',{id:c.id,exams},{...o,pop:1})),'danger')));
  }
  function changeDriver(c,id,swap){
    const old=carOf(id),out=c.driver;
    if(c.repair||c.removed||out===id||!person(id)||person(id).left||swap&&(!old||old.repair||!out))return;
    const inspections=[{c,to:person(id)}];
    if(old&&!old.repair)inspections.push({c:old,to:swap?person(out):null});
    carInspection(inspections,(exams,o)=>write('car.driver',{id:c.id,to:id,swap:!!swap,exams},o),swap?'Поменяться':'');
  }
  function takeCar(c){
    if(!c.driver)return;
    carInspection([{c}],(exams,o)=>write('car.take',{id:c.id,exams},o));
  }
//==[car-busy]
  function busy(c,id){
    if(c.driver===id||c.repair||c.removed||person(c.driver)?.left)return;
    if(!c.driver){changeDriver(c,id,false);return}
    const who=driverName(c),old=carOf(id),swap=old&&!old.repair;
    const option=(a,b,enabled,kind)=>btn('<span class="hb-ccaption">'+a+'<small>'+esc(who)+' → '+esc(b)+'</small></span>',()=>changeDriver(c,id,enabled),kind);
    ask(esc(c.plate)+' · '+esc(who),'<div class="hb-cswap"><div class="hb-sub">'+esc(person(id).name)+' → '+plate(c)+'</div>'+(swap?option('Поменяться машинами',old.plate,true,''):'')+option('Забрать','без машины',false,swap?'second':'')+btn('Отмена',closeModal,'second')+'</div>');
  }
//==[car-readings]
  /* Показания — журнал одометра с сервера: снимки водителей и осмотры
     старших. Прошлые снимки не переписываются, когда машину передают. */
  const thisMonth=()=>TODAY.slice(0,7);
  const kmPath=month=>'/api/owner/hub/mileage?month='+month;
  const kmAll=(month=thisMonth())=>data(kmPath(month));
  function snapshots(c,month=thisMonth()){
    return (kmAll(month).value?.cars[c.id]||[]).filter(r=>!r.skipped&&r.km!=null).map(r=>{
      const exam=r.exam&&c.exams?.find(e=>e.id===r.exam)||null;
      return {...r,byId:r.senior?'':r.by,by:person(r.by)?.left?'':r.by,date:r.day,exam,
        label:exam?(exam.to&&exam.from?'передача':exam.to?'выдача':'возврат'):r.senior?'вписал старший':r.why}
    })
  }
  const skipped=c=>!!kmAll().value?.cars[c.id]?.[0]?.skipped;
  function showReading(c,r){
    if(r.exam)return showCarExam(c,r.exam);
    const who=[r.by,date(r.date),r.time].filter(Boolean).join(' · '),delta=r.delta!=null?(r.delta<0?'−':'+')+kmText(Math.abs(r.delta)):'';
    const allow=!r.senior&&c.driver&&!person(c.driver)?.left&&r.byId===c.driver&&!c.repair&&r.date===c.kmDate&&!c.waiting;
    const view=r.photo?'<div class="hb-photo-large"><img '+shot('km:'+r.id)+' alt="Снимок одометра"></div>':'';
    ask(esc(c.plate),'<div class="hb-cshot">'+view+'<div>'+esc(who)+'</div><div>'+num(r.km,'км')+(delta?'<span class="hb-gold">'+esc(delta)+'</span>':'')+'</div>'+(r.note?'<div class="hb-sub">'+esc(r.note)+'</div>':'')+'</div>'+(allow?pair(btn('Закрыть',closeModal,'second'),btn('Переснять',()=>write('car.km_ask',{id:c.id,reading:r.id}),'second')):btn('Закрыть',closeModal,'second')));
  }
//==[car-waiting]
  function waitingRow(c){
    if(skipped(c)&&!waiting(c)&&!c.repair)return '<div class="hb-no-meter">'+icon('history',18)+'Показание пропущено</div>';
    if(!waiting(c))return '';
    return '<div class="hb-cwait"><span class="hb-km-clock">'+icon('clock',21)+'</span><div class="hb-main"><div class="hb-name hb-bad">Ждём пробег</div><div class="hb-sub">'+esc(c.waitReason||'вышел на работу')+'</div></div>'+btn('Пропустить',()=>write('car.km_skip',{id:c.id}),'second small')+'</div>';
  }
  function kmPreview(c,month=thisMonth(),list=false,big=false){
    const got=kmAll(month);
    if(!got.value)return (month===thisMonth()?waitingRow(c):'')+(got.miss?row('Не удалось загрузить','',()=>reload(true),'',icon('gauge',21)):'<div class="hb-loading" inert>'+row('Показание одометра','Снимок водителя')+'</div>');
    const entries=snapshots(c,month).slice(0,list?undefined:1);
    return (month===thisMonth()?waitingRow(c):'')+(entries.length?entries.map(r=>{
      const when=[date(r.date),r.time].filter(Boolean).join(' · ');
      const author=r.by&&(!list||r.byId!==c.driver)?r.by:'';
      const detail=[author,list||r.exam?r.label:''].filter(Boolean).join(' · ');
      const diff=r.delta!=null?'<span class="hb-trip-gain">'+icon('trend',15)+(r.delta<0?'−':'+')+esc(kmText(Math.abs(r.delta)))+'</span>':'';
      const value='<span class="hb-trip-value">'+num(r.km,'км')+diff+'</span>';
      const label='<span class="hb-trip-meta"><b>'+esc(when)+'</b>'+(detail?'<small>'+esc(detail)+'</small>':'')+'</span>';
      const large=big&&entries.length<=2&&!r.exam&&r.photo;
      const title=[r.exam?'Осмотр':r.photo?'Снимок одометра':'Показание',c.plate,kmText(r.km),when,r.by,r.label].filter(Boolean).join(' · ');
      const mini=r.exam?.dial?'<img class="hb-exam-mini" alt="" '+shot(r.exam.dial)+'>':r.thumb?'<img class="hb-exam-mini" alt="" src="'+esc(r.thumb)+'">':icon(r.exam?'inspect':r.photo?'camera':'edit',22);
      return '<button class="hb-cmeter hb-trip-reading'+(large?' hb-trip-large':'')+'" aria-label="'+esc(title)+'" '+on(()=>showReading(c,r))+'>'+
      (large?'<span class="hb-trip-proof"><img class="hb-odo" '+shot('km:'+r.id)+' alt=""></span>':'')+'<span class="hb-trip-data">'+value+label+'<span class="hb-cphoto">'+mini+'</span></span></button>';
    }).join(''):'<div class="hb-no-meter">'+icon('gauge',21)+'показаний нет</div>');
  }
  function monthStrip(p,month){
    const known=kmAll().value?.months||[],low=known.at(-1)||thisMonth(),high=thisMonth();
    const turn=d=>{const next=nextMonth(month,d);if(next>high||next<low)return;p.month=next;render()};
    let start;
    const begin=e=>{start=[e.touches[0].clientX,e.touches[0].clientY]};
    const end=e=>{const t=e.changedTouches[0],dx=t.clientX-start[0];if(start[0]>24&&Math.abs(dx)>36&&Math.abs(t.clientY-start[1])<Math.abs(dx))turn(dx>0?-1:1)};
    const side=(label,sign)=>{const next=nextMonth(month,sign);return '<button aria-label="'+(sign<0?'Предыдущий месяц':'Следующий месяц')+'" '+(next>high||next<low?'disabled':on(()=>turn(sign)))+'>'+icon(label,17)+'</button>'};
    return '<div class="hb-cmonth" '+on(begin,'touchstart')+' '+on(end,'touchend')+'>'+side('left',-1)+'<span>'+monthName(month)+'</span>'+side('right',1)+'</div>';
  }
//==[repair-save]
    const save=(sure=false)=>{
      const noteEl=$('#hb-fault'),kmEl=$('#hb-service-km'),note=noteEl.value.trim(),v=kmClean(kmEl.value);
      noteEl.setAttribute('aria-invalid',String(!out&&!note));
      if(!out&&!note){noteEl.focus();return}
      if(v&&!/^\d{1,7}$/.test(v)){kmEl.setAttribute('aria-invalid','true');kmEl.focus();return flash('Проверьте пробег')}
      write(out?'car.repair_out':'car.repair_in',{id:c.id,note,km:v===''?null:Number(v),sure:sure===true},{pop:1,pairs:true,
        before:()=>{if(p.fromPicker&&stack.at(-2)?.route==='repairs')delete stack.at(-2).p.pickService},
        refused:d=>askKm(d,()=>save(true),()=>kmEl.focus())});
    };
//==[rent]
{
  /* Аренда. Оплата и залог — у рентакара целиком, статьёй «Финансов» (правка
     владельца, 31 дек 2026: платёж один на компанию); у машины — договор, срок
     и лимит пробега. Чья машина, решает привязка из «Финансов»: договор к ней
     дописывают, и пока его нет, это видно. */
  const plus=(iso,n)=>new Date(Date.parse(iso)+n*86400000).toISOString().slice(0,10);
  const ahead=()=>plus(TODAY,S.soon);
  const compact=d=>d?date(d).replace('января','янв.').replace('февраля','фев.').replace('марта','мар.').replace('апреля','апр.').replace('июня','июн.').replace('июля','июл.').replace('августа','авг.').replace('сентября','сен.').replace('октября','окт.').replace('ноября','ноя.').replace('декабря','дек.'):'—';
  const isoDay=iso=>Number(iso?.slice(8,10))||1;
  const nextTerm=iso=>{
    const [y,m]=iso.split('-').map(Number),last=new Date(Date.UTC(y,m+1,0)).getUTCDate();
    return new Date(Date.UTC(y,m,Math.min(last,isoDay(iso)))).toISOString().slice(0,10);
  };
  const rent=id=>S.rents.find(r=>r.id===id);
  const contract=id=>S.contracts.find(r=>r.id===id);
  const activeContracts=(id='')=>S.contracts.filter(a=>!a.returned&&(!id||a.rent===id));
  const lease=id=>activeContracts().find(a=>a.car===id);
  const carsOf=id=>S.cars.filter(c=>!c.removed&&c.rent===id);
  const open=(route,id)=>()=>go(route,{id});
  const companyOf=id=>rent(id)?.name||'';
  const company=a=>companyOf(a.rent)||'—';
  const label=a=>car(a.car)?.plate||'—';
  const price=(n)=>n==null?'—':fmt(Math.trunc(n))+(Math.round(n*100)%100?','+String(Math.round(n*100)%100).padStart(2,'0'):'');
  const money=(n,cur='AED')=>n==null?'—':price(n)+' '+cur;
  const amount=(n,c='',cur='AED')=>num(price(n),cur,c);
  const km=n=>n==null?'—':fmt(n)+' км';
  const rel=d=>{const n=daysBetween(TODAY,d);return n<0?'просрочено':n===0?'сегодня':n===1?'завтра':'через '+n+' '+plural(n,'день','дня','дней')};
  const tone=d=>d<=TODAY?'bad':d<=ahead()?'gold':'';
  const pane=s=>'<div class="hb-pane"><div class="hb-rstack">'+s+'</div></div>';
  const pairs=data=>'<div class="hb-pairs hb-cpairs hb-rpairs">'+data.filter(Boolean).map(([k,v])=>'<div><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>';
  const pageOpen=(name,o)=>()=>go(name,o);
  // Платёж рентакара: день или промежуток («2–5 января»), как в «Бюджете».
  const when=b=>!b.due?'срок не указан':!b.dueTo||b.dueTo===b.due?date(b.due):b.due.slice(0,7)===b.dueTo.slice(0,7)?isoDay(b.due)+'–'+date(b.dueTo):date(b.due)+' – '+date(b.dueTo);
  const billTone=b=>b.late?'bad':b.due?tone(b.due):'';
  const wait=b=>b.late?'просрочено':!b.due?'':b.due<=TODAY?(b.dueTo>TODAY?'до '+compact(b.dueTo):'сегодня'):rel(b.due);
  const early=(a,b)=>(a.bill.due||'9').localeCompare(b.bill.due||'9')||a.name.localeCompare(b.name);
  const billed=ctx=>S.rents.filter(r=>r.bill&&(!ctx?.rent||r.id===ctx.rent)).sort(early);
  const isDue=r=>!!r.bill.due&&(r.bill.late||r.bill.due<=ahead());
  const total=(list,c='')=>{
    const by={};
    for(const x of list)by[x.cur]=(by[x.cur]||0)+Math.round(x.amount*100)/100;
    return Object.keys(by).length?Object.entries(by).map(([cur,n])=>amount(n,c,cur)).join(' '):amount(0,c)
  };
  api.leaseFor=lease;
  api.rentName=c=>c.own==='rent'?companyOf(c.rent)||'в аренде':c.own==='own'?'своя':'не указано';
  api.companyName=companyOf;
  api.fleetSummary=()=>{
    const all=S.cars.filter(c=>!c.removed);
    return {all:all.length,own:all.filter(c=>c.own==='own').length,leased:all.filter(c=>c.own==='rent').length,blank:all.filter(c=>!c.own).length,rents:S.rents.length,
      contracts:activeContracts().length,repair:all.filter(c=>c.repair).length,
      waiting:all.filter(c=>c.waiting&&c.driver&&!c.repair&&!person(c.driver)?.left).length,returns:activeContracts().filter(a=>a.end<=ahead()).length};
  };
  function billRow(ctx={}){
    const list=billed(ctx),x=list[0];
    if(!x)return row('Оплаты аренды',ctx.rent?'не заведены':'платежей нет',ctx.rent?()=>H.open('rent'):pageOpen('carPayments',ctx),'',icon('calendar',19),'hb-rbill');
    return row('Оплаты аренды',esc([ctx.rent?'':x.name,when(x.bill)].filter(Boolean).join(' · ')),pageOpen('carPayments',ctx),amount(x.bill.amount,billTone(x.bill),x.bill.cur),icon('calendar',19),'hb-rbill');
  }
  api.leaseCard=c=>{
    const a=lease(c.id),art='<span class="hb-auto-picture">'+autoDrawing(c)+'</span>';
    const bare=(cls,k,title,sub,buttons)=>'<section class="hb-card hb-auto-lease '+cls+'"><div class="hb-auto-split"><div class="hb-auto-caption"><strong>'+icon(k,19)+'<span>'+title+'</span></strong>'+sub+buttons+'</div>'+art+'</div></section>';
    const lend=t=>btn(icon('doc',17)+t,()=>contractForm({car:c.id}),'second small');
    if(!a&&c.own==='rent')return bare('hb-owned-auto','doc','Аренда · '+esc(companyOf(c.rent)),'<span class="hb-sub">договор не заполнен</span>',lend('Заполнить договор'));
    if(!a&&c.own==='own')return bare('hb-owned-auto','car','Своя машина','',lend('Оформить аренду'));
    if(!a)return bare('hb-owned-auto hb-whose','car','Чья машина','<span class="hb-sub">не указано</span>',btn(icon('check',17)+'Своя',()=>write('car.own',{id:c.id}),'second small')+lend('В аренде'));
    const {delta}=usage(a,c);
    const left=delta==null?'<span class="hb-rate">'+esc(a.name)+'<small>договор</small></span>':'<span class="hb-rate">'+num(Math.abs(delta),'км',delta<0?'bad':'')+'<small>'+(delta<0?'сверх лимита':'до лимита')+'</small></span>';
    const deadline='<span class="hb-rent-due hb-'+tone(a.end)+'">'+icon('calendar',15)+'<span>Возврат · '+date(a.end)+(a.end<TODAY?' · просрочено':'')+'</span></span>';
    return '<section class="hb-card hb-auto-lease"><button class="hb-auto-split" '+on(open('contract',a.id))+'><span class="hb-auto-caption"><strong>'+icon('doc',18)+'<span>Аренда · '+esc(company(a))+'</span></strong>'+left+deadline+'</span>'+art+chev()+'</button></section>';
  };
  api.leaseDate=c=>{
    const a=lease(c.id);
    return a?'<span class="hb-sub hb-'+tone(a.end)+'">Возврат '+compact(a.end)+'</span>':'';
  };
  api.contractLink=c=>{
    const a=lease(c.id);
    return a?card('',row('Договор · '+esc(a.name),esc(company(a))+' · до '+date(a.end),open('contract',a.id),'',icon('doc',18))):'';
  };
  api.rentListLink=c=>c.rent?row('Рент',esc(companyOf(c.rent)),()=>H.open('rent'),'',icon('car')):'';
  const metric=(label,value,fn,sub='',selected=false)=>'<button '+on(fn)+' aria-pressed="'+selected+'"><span>'+esc(label)+'</span>'+num(value,'',selected?'gold':'')+(sub?'<small>'+esc(sub)+'</small>':'')+'</button>';
  function vehicleMetric(list){
    return '<div class="hb-rmetrics">'+list.map(x=>metric(...x)).join('')+'</div>';
  }
  const companyRows=r=>{
    const n=carsOf(r.id).length,b=r.bill;
    return row(esc(r.name),b?'<span class="hb-'+billTone(b)+'">Оплата · '+esc(when(b))+'</span>':'оплата не заведена',open('rent',r.id),'<div class="hb-rside">'+num(n)+'<span class="hb-unit">'+plural(n,'машина','машины','машин')+'</span></div>',icon('car',19));
  };
  pages.rents=p=>{
    const all=S.rents,list=all.filter(r=>!p.active||carsOf(r.id).length),a=activeContracts();
    const grid=vehicleMetric([['Рентакары',all.length,()=>{p.active=false;render()}],['В аренде',S.cars.filter(c=>!c.removed&&c.own==='rent').length,pageOpen('garage',{owner:2})],['К возврату',a.filter(r=>r.end<=ahead()).length,pageOpen('contracts',{filter:1})]]);
    const filter=seg(['Все','С машинами'],p.active?'С машинами':'Все',v=>{p.active=v!=='Все';render()});
    const content=card('Рентакары',list.map(companyRows).join('')||empty('рентакаров нет','car'),list.length);
    return page('Рентакары',grid+filter+pane(content+card('',billRow())),{foot:btn(icon('plus',18)+'Добавить рентакар',()=>companyForm())});
  };
  pages.rent=({id})=>{
    const r=rent(id);
    if(!r)return page('Рентакар',empty('рентакар не найден','car'));
    const cars=carsOf(id),deals=activeContracts(id),ctx={rent:id};
    const grid=vehicleMetric([['Машины',cars.length,pageOpen('garage',{rent:id,owner:2})],['Договоры',deals.length,pageOpen('contracts',ctx)],['К возврату',deals.filter(a=>a.end<=ahead()).length,pageOpen('contracts',{...ctx,filter:1})]]);
    const known=r.contact||r.phone||r.address||r.note;
    const contacts=card('Контакты',known?(r.contact||r.phone?row(esc(r.contact||r.name),esc(r.phone||''),r.phone?()=>H.dial(r.phone):null,'',icon('call',18)):'')+
      (r.address?row(esc(r.address),'',null,'',icon('map',18)):'')+(r.note?row('Условия',esc(r.note)):''):row('Добавить контакты','',()=>companyForm(r),'',icon('plus',18)));
    const list=card('Машины',cars.map(c=>row(esc(c.plate),esc(c.model)+(lease(c.id)?api.leaseDate(c):'<span class="hb-sub">договор не заполнен</span>'),open('car',c.id),'','','hb-rbill')).join('')||empty('машин нет','car'),cars.length);
    const buttons=card('',row('Договоры','',pageOpen('contracts',ctx),num(deals.length),icon('doc'))+row('Рент','Финансы',()=>H.open('rent'),'',icon('link')));
    return page(esc(r.name),grid+pane(card('',billRow(ctx))+contacts+list+buttons+histCard('rent',id)),{act:act(icon('edit',18),()=>companyForm(r)),foot:btn(icon('plus',18)+'Добавить договор',()=>contractForm({rent:id}))});
  };
  const get=(id)=>$('#hb-r-'+id);
  const mark=(node)=>{node?.setAttribute('aria-invalid','true');node?.focus();return false};
  function companyForm(orig,callback){
    const fields=[['Название','name',40],['Контакт','contact',40],['Телефон','phone',24],['Адрес','address',80],['Условия','note',120]];
    const form=fields.map(([label,k,n])=>field(label,'hb-r-co-'+k,orig?.[k]||'',k==='phone'?'tel':'text',n)).join('');
    sheet(orig?'Рентакар':'Новый рентакар',form,btn(callback?'Выбрать':orig?'Сохранить':'Добавить',()=>{
      const values=Object.fromEntries(fields.map(([,k])=>[k,get('co-'+k).value.trim()]));
      if(!values.name||S.rents.some(r=>r!==orig&&r.name.toLowerCase()===values.name.toLowerCase())){if(values.name)flash('Такой рентакар уже есть');return mark(get('co-name'))}
      if(values.phone&&!/^\+?[\d\s()–-]+$/.test(values.phone)){flash(REFUSED.bad_phone);return mark(get('co-phone'))}
      if(orig)return fields.some(([,k])=>values[k]!==orig[k])?write('rent.edit',{id:orig.id,...values}):closeModal();
      if(callback){closeModal();callback({...values,id:'new'});return}
      write('rent.add',values,{push:true,pairs:true});
    }));
    // Название рентакара из «Финансов» — статья «Аренды машин»: меняют его там.
    if(orig?.linked)get('co-name').readOnly=true;
  }
  // Окна редактируют только черновик. До общей записи ни машина, ни контрагент в реестр не попадают.
  function selectField(title,id,text,fn){
    return '<div class="hb-field"><span>'+esc(title)+'</span><button type="button" class="hb-rselect" id="hb-r-'+id+'" '+on(fn)+'><span>'+esc(text||'Выбрать')+'</span>'+icon('down',15)+'</button></div>';
  }
  function changeLabel(id,value){
    const node=get(id);node.removeAttribute('aria-invalid');node.firstElementChild.textContent=value;
  }
  function numeric(label,k,value,decimal=false){
    return '<label class="hb-field">'+esc(label)+'<input autocomplete="off" type="text" inputmode="'+(decimal?'decimal':'numeric')+'" id="hb-r-'+k+'" maxlength="'+(decimal?10:7)+'" value="'+esc(value??'')+'"></label>';
  }
  function readNumber(k,mandatory=false,decimal=false){
    const el=get(k),str=el.value.replace(/[\u00a0\s]/g,'').replace(',','.');
    if(str===''&&!mandatory)return null;
    const valid=(decimal?/^\d{1,7}(\.\d{1,2})?$/:/^\d{1,7}$/).test(str);
    if(!valid){if(str)flash(REFUSED.bad_number);mark(el);return NaN}
    el.removeAttribute('aria-invalid');return Number(str);
  }
  function dateField(title,id,data,k){
    return selectField(title,id,date(data[k]),()=>pickDate(title,data[k]||TODAY,val=>{data[k]=val;changeLabel(id,date(val))}));
  }
  function vehicleChoice(onSave){
    const body=[['Модель','model',40],['Цвет','color',24],['Номер','plate',16]].map(([l,k,m])=>field(l,'hb-r-v-'+k,'','text',m)).join('');
    sheet('Новая машина',body,btn('Выбрать',()=>{
      const v={};
      for(const k of ['model','color','plate']){
        const el=get('v-'+k);v[k]=el.value.trim().replace(/\s+/g,' ');if(!v[k])return mark(el);
      }
      v.plate=v.plate.toUpperCase();
      if(S.cars.some(c=>!c.removed&&c.plate.toUpperCase().replace(/\s/g,'')===v.plate.replace(/\s/g,''))){flash('Такой номер уже есть');return mark(get('v-plate'))}
      closeModal();onSave({id:'new',...v});
    }));
  }
  function contractForm(data={}){
    const orig=data.id?contract(data.id):null;
    let newCompany=null,newCar=data.newCar||null;
    const draft=orig?copy(orig):{name:'',rent:data.rent||car(data.car)?.rent||'',car:data.car||'',start:TODAY,end:plus(TODAY,30),baseKm:null,limit:null,extra:null,note:''};
    const chooseRent=()=>{
      const select=r=>{closeModal();newCompany=r.id==='new'?r:null;draft.rent=r.id;changeLabel('rent',r.name)};
      const list=S.rents.map(r=>row(esc(r.name),esc([r.contact,r.phone].filter(Boolean).join(' · ')),()=>select(r),draft.rent===r.id?icon('check',18):'',icon('people',18))).join('');
      sheet('Рентакар','<div>'+(list||empty('рентакаров нет','car'))+'</div>',btn('Добавить рентакар',()=>companyForm(null,select),'second'));
    };
    const chooseCar=()=>{
      const select=c=>{closeModal();newCar=c.id==='new'?c:null;draft.car=c.id;changeLabel('car',c.plate+' · '+c.model)};
      const list=S.cars.filter(c=>!c.removed&&!lease(c.id)).map(c=>row(esc(c.plate),esc(c.model+' · '+c.color),()=>select(c),draft.car===c.id?icon('check',18):'',icon('car',18))).join('');
      sheet('Машина','<div>'+(list||empty('машин нет','car'))+'</div>',btn('Добавить машину',()=>vehicleChoice(select),'second'));
    };
    const c=newCar||car(draft.car);
    const provider=selectField('Рентакар','rent',companyOf(draft.rent),chooseRent);
    const vehicle=orig||data.car?row(esc(c.plate),esc(c.model+' · '+c.color),null,'',icon('car',19)):selectField('Машина','car',c?c.plate+' · '+c.model:'',chooseCar);
    const first=provider+vehicle+field('Номер договора','hb-r-num',draft.name,'text',32);
    const calendar=pair(dateField('Начало','start',draft,'start'),dateField('Возврат','end',draft,'end'));
    const limits=numeric('Пробег при получении, км','baseKm',draft.baseKm)+pair(numeric('Лимит, км','limit',draft.limit),numeric('Сверх, AED/км','extra',draft.extra==null?null:String(draft.extra).replace('.',','),true))+field('Условия','hb-r-note',draft.note,'text',120);
    const submit=(confirm=false)=>{
      if(!draft.rent)return mark(get('rent'));
      const vehicle=newCar||car(draft.car);
      if(!vehicle||vehicle.removed||!orig&&lease(draft.car))return mark(get('car'));
      const name=get('num').value.trim();
      if(!name)return mark(get('num'));
      if(draft.start>TODAY){flash('Машина ещё не получена');return mark(get('start'))}
      if(draft.end<draft.start){flash('Возврат раньше получения');return mark(get('end'))}
      const vals={};
      for(const k of ['baseKm','limit','extra']){
        const n=readNumber(k,false,k==='extra');
        if(Number.isNaN(n))return;
        vals[k]=n;
      }
      if(vals.extra!=null&&vals.limit==null)return mark(get('limit'));
      const body={name,start:draft.start,end:draft.end,...vals,note:get('note').value.trim(),rent:draft.rent,confirm:confirm===true};
      const refused=d=>{
        if(d.error!=='other_rent')return false;
        ask('Сменить рентакар?',pairs([['Машина',vehicle.plate],['Сейчас',d.rent],['Станет',newCompany?.name||companyOf(draft.rent)]])+pair(btn('Отмена',closeModal,'second'),btn('Сменить',()=>{closeModal();submit(true)})));
        return true
      };
      if(orig)return write('contract.edit',{id:orig.id,...body},{refused});
      write('contract.add',{...body,car:draft.car,...newCompany?{newRent:newCompany}:{},...newCar?{newCar}:{}},{push:true,pairs:true,refused});
    };
    sheet(orig?'Изменить договор':'Новый договор','<div class="hb-rform">'+first+calendar+limits+'</div>',btn(orig?'Сохранить':'Добавить',()=>submit()));
  }
  api.contractForm=contractForm;
  function contractRow(a){
    const status=a.returned?'возвращена '+date(a.returned):'возврат '+date(a.end),c=car(a.car),{delta}=c?usage(a,c):{};
    return row(esc(label(a))+' · '+esc(company(a)),'<span class="hb-'+(a.returned?'good':tone(a.end))+'">'+esc(status)+'</span>',open('contract',a.id),delta==null?'':'<div class="hb-rside">'+num(Math.abs(delta),'км',delta<0?'bad':'')+'<span class="hb-unit">'+(delta<0?'сверх лимита':'до лимита')+'</span></div>','','hb-rbill');
  }
  pages.contracts=p=>{
    const tabs=['Действуют','К возврату','Закрыты'],filter=p.filter||0;
    const all=S.contracts.filter(a=>!p.rent||a.rent===p.rent),now=all.filter(a=>!a.returned),soon=now.filter(a=>a.end<=ahead()),past=all.filter(a=>a.returned);
    const list=[now,soon,past][filter].sort((a,b)=>filter===2?b.returned.localeCompare(a.returned):a.end.localeCompare(b.end));
    const metrics=vehicleMetric([['Действуют',now.length,()=>{p.filter=0;render()},'',filter===0],['До '+compact(ahead()),soon.length,()=>{p.filter=1;render()},'',filter===1],['Закрыты',past.length,()=>{p.filter=2;render()},'',filter===2]]);
    const blank=filter||p.rent&&!all.length?[]:S.cars.filter(c=>!c.removed&&c.own==='rent'&&!lease(c.id)&&(!p.rent||c.rent===p.rent));
    const body=card(tabs[filter],list.map(contractRow).join('')||empty('договоров нет','doc'),list.length)+
      (blank.length?card('Договор не заполнен',blank.map(c=>row(esc(c.plate)+' · '+esc(companyOf(c.rent)),esc(c.model),()=>contractForm({car:c.id}),'','','hb-rbill')).join(''),blank.length):'');
    return page('Договоры',metrics+pane(body),{sub:esc(companyOf(p.rent)),foot:btn(icon('plus',18)+'Добавить договор',()=>contractForm({rent:p.rent}))});
  };
  const lastKm=(a,c)=>a.returned?a.returnKm:c.kmDate>=a.start?c.km:null;
  function usage(a,c){
    const current=lastKm(a,c),used=current==null||a.baseKm==null?null:current-a.baseKm;
    const delta=used==null||a.limit==null?null:a.limit-used;
    return {current,used,delta};
  }
  api.leaseMeter=c=>{
    const a=lease(c.id);
    if(!a||!a.limit)return '';
    const {used,delta}=usage(a,c);
    if(used==null||used<0||delta==null)return '';
    const usedWidth=Math.max(0,Math.min(100,used/a.limit*100));
    const lead=delta<0?'Сверх лимита':'Осталось';
    return '<button class="hb-lease-meter'+(delta<0?' hb-limit-hit':'')+'" '+on(pageOpen('contract',{id:a.id,section:'mileage'}))+'><span class="hb-limit-track"><b style="width:'+usedWidth+'%"></b></span><span class="hb-limit-caption"><span>Лимит '+num(a.limit,'км')+'</span><span>'+lead+' '+num(Math.abs(delta),'км')+'</span>'+chev()+'</span></button>';
  };
  function mileageRows(a,c){
    const {current,used,delta}=usage(a,c);
    return [['При получении',km(a.baseKm)],[a.returned?'При возврате':'Последнее показание',km(current)],['Лимит по договору',km(a.limit)],used!=null&&['Пройдено',km(used)],delta!=null&&[delta>=0?'Осталось':'Сверх лимита',km(Math.abs(delta))],a.extra!=null&&['За лишний километр',money(a.extra)]];
  }
  function renew(a){
    const draft={end:nextTerm(a.end)};
    const h='<div class="hb-rform">'+dateField('Новый срок возврата','extend',draft,'end')+numeric('Лимит по договору, км','limit',a.limit)+'</div>';
    sheet('Продлить договор',h,btn('Продлить',()=>{
      if(draft.end<=a.end||draft.end<TODAY){flash('Текущий срок · '+date(a.end));return mark(get('extend'))}
      const limit=readNumber('limit');
      if(Number.isNaN(limit)||limit==null&&a.extra!=null)return mark(get('limit'));
      write('contract.renew',{id:a.id,end:draft.end,limit});
    }));
  }
  function finishLease(a){
    const c=car(a.car),items=itemsOf(c.id),x=person(c.driver);
    if(c.repair){ask('Машина в ремонте',pair(btn('Закрыть',closeModal,'second'),btn('Ремонт',open('repairs',c.id))));return}
    const draft={returned:TODAY};
    const facts=[['Рентакар',company(a)],['Машина',c.plate],x&&['Водитель',(x.left?'Не вернули':x.name)+' → без машины'],...items.map(t=>[t.name,'свободно'])].filter(Boolean);
    sheet('Вернуть машину',pairs(facts)+'<div class="hb-rform">'+dateField('Дата возврата','returned',draft,'returned')+(c.driver?'':numeric('Пробег при возврате, км','return-km',null))+'</div>',btn(c.driver?'К осмотру':'Подтвердить возврат',()=>{
      if(draft.returned>TODAY||draft.returned<a.start||c.since&&draft.returned<c.since||c.kmDate&&draft.returned<c.kmDate){flash('Дата возврата вне периода');return mark(get('returned'))}
      const body={id:a.id,day:draft.returned};
      if(c.driver)return carInspection([{c,action:'Подтвердить возврат'}],(exams,o)=>write('contract.return',{...body,exams},{...o,pairs:true}));
      const endKm=readNumber('return-km');
      if(Number.isNaN(endKm))return;
      const send=(sure=false)=>write('contract.return',{...body,km:endKm,sure},{pairs:true,refused:d=>askKm(d,()=>send(true),()=>get('return-km').focus())});
      send();
    }));
  }
  api.returnedCard=c=>{
    const a=S.contracts.find(x=>x.car===c.id&&x.returned);
    return a?card('Аренда',row('Машина возвращена',date(a.returned)+' · '+esc(company(a)),open('contract',a.id),'',icon('doc')))+(c.exams?.length?carExamLog(c):'')+histCard('car',c.id):'';
  };
  /* Оплаты и залоги — записи «Финансов»: здесь их видно, а вносят их там. */
  const paidPath='/api/owner/hub/payments';
  const toRent=id=>()=>{alone=null;if(cur().route==='rent'&&cur().p.id===id)closeModal();else go('rent',{id})};
  const inFinance=()=>{alone=null;closeModal();H.open('rent')};
  function depositSheet(d){
    sheet('Залог',pairs([['Рентакар',companyOf(d.rent)],['Внесён',date(d.day)],['Сумма',money(d.amount)],d.back>0&&['Вернули',money(d.back)],d.used>0&&['Зачли в оплату',money(d.used)],d.lost>0&&['Удержали',money(d.lost)],['Осталось',money(d.left)],d.note&&['Заметка',d.note]]),
      pair(btn('Рентакар',toRent(d.rent),'second'),btn('Финансы',inFinance)));
  }
  const depositRow=d=>row(esc(companyOf(d.rent)),d.open?'внесён '+date(d.day):'закрыт',()=>depositSheet(d),amount(d.open?d.left:d.amount),'','hb-rbill');
  const plates=id=>carsOf(id).map(c=>c.plate).join(', ')||'нет';
  function receipt(r){
    const b=r.bill;
    sheet('К оплате',pairs([['Рентакар',r.name],['Машины',plates(r.id)],['Срок оплаты',when(b)],['Сумма',money(b.amount,b.cur)],b.due&&['Состояние',wait(b)],b.paid&&['Последняя оплата',date(b.paid)]]),
      pair(btn('Рентакар',toRent(r.id),'second'),btn('Финансы',inFinance)));
  }
  const paidSheet=e=>sheet('Оплата',pairs([['Рентакар',companyOf(e.rent)],['Сумма',money(e.amount)],['Оплачено',date(e.day)],e.note&&['Заметка',e.note]]),pair(btn('Рентакар',toRent(e.rent),'second'),btn('Финансы',inFinance)));
  const paymentRow=r=>{
    const b=r.bill,t=billTone(b);
    return row(esc(r.name),'<span class="hb-'+t+'">'+esc([when(b),wait(b)].filter(Boolean).join(' · '))+'</span>',()=>receipt(r),amount(b.amount,t,b.cur),'','hb-rbill');
  };
  const paidRow=e=>row(esc(companyOf(e.rent)),'<span class="hb-good">оплачено · '+date(e.day)+'</span>',()=>paidSheet(e),amount(e.amount),'','hb-rbill');
  pages.carPayments=p=>{
    const ctx={rent:p.rent||''},all=billed(ctx),due=all.filter(isDue),late=due.filter(r=>r.bill.late),next=all.filter(r=>!isDue(r));
    const tabs=['К оплате','Позже','Оплачены','Залоги'],f=p.filter??(due.length||!next.length?0:1);
    const got=f>1?data(paidPath):null,mine=list=>(list||[]).filter(x=>!ctx.rent||x.rent===ctx.rent);
    const lists=[p.late?late:due,next,mine(got?.value?.paid),mine(got?.value?.deposits)],list=lists[f];
    const set=(filter,late=false)=>{p.filter=filter;p.late=late;render()};
    const head=seg(tabs,tabs[f],v=>set(tabs.indexOf(v)));
    const lead=ctx.rent?companyOf(ctx.rent):'Все рентакары';
    const filter=act(icon('filter',17),()=>{
      const labels=['Все рентакары',...S.rents.map(r=>r.name)];
      pick('Рентакар',labels,lead,v=>{p.rent=S.rents.find(r=>r.name===v)?.id||'';p.filter=undefined;p.late=false;render()});
    });
    const headline=f===0?(p.late?'Просрочено':'К оплате до '+date(ahead())):f===1?'Следующие платежи':tabs[f];
    const emptyText=f===3?'залогов нет':f===2?'оплат нет':'платежей нет';
    const panel=got&&!got.value?(got.miss?failed():bones(4)):card(headline,list.length?list.map([paymentRow,paymentRow,paidRow,depositRow][f]).join(''):empty(emptyText,'calendar'),list.length);
    const also=f===0&&!p.late&&next.length?card('Следующие платежи',next.map(paymentRow).join(''),next.length):'';
    const sums=list=>list.map(r=>r.bill);
    const top='<section class="hb-card hb-rpayment"><button '+on(()=>set(0))+'><span>До '+date(ahead())+'</span>'+total(sums(due),'gold')+'</button><button '+on(()=>set(0,true))+'><span>Из них просрочено</span>'+total(sums(late),late.length?'bad':'')+'</button></section>';
    return page('Оплаты аренды',top+'<div class="hb-rpaytabs">'+head+'</div>'+pane(panel+also),{sub:esc(lead),act:filter});
  };
  pages.contract=p=>{
    const id=p.id,a=contract(id);
    if(!a)return page('Договор',empty('договор не найден','doc'));
    const c=car(a.car),closed=!!a.returned,b=rent(a.rent)?.bill;
    const links=card('',row(esc(company(a)),'Рентакар',open('rent',a.rent),'',icon('people',18))+(a.moved?row('Рентакар в «Финансах»',esc(a.moved),()=>H.open('rent'),'',icon('alert',18),'hb-bad'):'')+row(esc(c.plate),esc(c.model+' · '+c.color),closed&&!c.exams?.length?null:open('car',a.car),'',icon('car',18)));
    const terms=card('Аренда',
      (closed?'':row('Оплата рентакару',b?esc(when(b)):'не заведена',b?pageOpen('carPayments',{rent:a.rent}):()=>H.open('rent'),b?amount(b.amount,billTone(b),b.cur):''))+
      pairs([['Начало',date(a.start)],['Возврат по договору',date(a.end)],closed&&['Вернули',date(a.returned)],a.note&&['Условия',a.note]]));
    const odometer=card('Пробег',pairs(mileageRows(a,c))+(closed?'':row('Показания','',pageOpen('mileage',{id:a.car}),'',icon('gauge',18))));
    const foot=closed?'':pair(btn('Вернуть машину',()=>finishLease(a),'second'),btn('Продлить',()=>renew(a)));
    const names=['Аренда','Пробег','История'],ids=['main','mileage','history'],section=p.section||'main';
    const switcher=seg(names,names[ids.indexOf(section)],v=>{p.section=ids[names.indexOf(v)];render();const pane=$('.hb-view .hb-pane');if(pane)pane.scrollTop=0});
    const block=section==='mileage'?odometer:section==='history'?histCard('contract',id):links+terms;
    return page(esc(a.name),switcher+pane(block),{sub:closed?'возвращена '+date(a.returned):'Возврат · '+date(a.end),act:closed?'':act(icon('edit',18),()=>contractForm({id})),foot});
  };
  api.showBill=id=>{const r=rent(id);if(r?.bill)receipt(r)};
}
//==[finance]
/* «По районам»: один ответ сервера на период (hub_report.py) — районы,
   операторы, водители, заказы. Период свой у вкладки и у «Обзора» один. */
const fin={period:'today',range:null,pinned:null};
const hbRevenue=(()=>{
 const none='без водителя';
 const showName=x=>!x.name?none:x.gone?'не в списке':esc(x.name);
 const showFace=x=>!x.name||x.gone?'':face(x.name);
 const known=x=>!!x.name&&!x.gone&&!!person(x.name)&&!person(x.name).left;
 const currency='AED';
 const numbers=n=>n==null?'—':fmt(n).replace(/^-/, '−');
 const words=(n,a,b,c)=>n==null?'—':numbers(n)+' '+plural(n,a,b,c);
 const countWord=n=>words(n,'заказ','заказа','заказов');
 const dec=n=>n==null?null:String(n).replace('.',',');
 const areaLabels=()=>['Все',...S.areas.map(a=>a.id)];
 const tabLabels=['Районы','Операторы','Водители'];
 const money=(n,color='')=>num(n==null?'—':n,n==null?'':currency,n<0?'bad':n===0?'fzero':color);
 const meta=(s,cls='')=>'<div class="hb-sub '+cls+'">'+s+'</div>';
 const val=(n,unit='',color='')=>'<span class="hb-price">'+num(n==null?'—':n,n==null?'':unit,n<0?'bad':n===0?'fzero':color)+'</span>';
 const df=(dt,year=false)=>Number(dt.slice(8,10))+' '+genitive[Number(dt.slice(5,7))-1]+(year?' '+dt.slice(0,4):'');
 const dateRange=([a,b])=>a===b?df(a,true):a.slice(0,7)===b.slice(0,7)?Number(a.slice(8))+'–'+df(b,true):df(a,a.slice(0,4)!==b.slice(0,4))+' – '+df(b,true);
 const shiftISO=(dt,delta)=>new Date(Date.parse(dt+'T12:00:00Z')+86400000*delta).toISOString().slice(0,10);
 const isoDate=(y,m,d)=>new Date(Date.UTC(y,m,d,12)).toISOString().slice(0,10);
 // Те же отрезки, что у «Обзора»: неделя — семь дней, месяц — тридцать, год — 365, до сегодня.
 const spans=()=>({today:[TODAY,TODAY],week:[shiftISO(TODAY,-6),TODAY],month:[shiftISO(TODAY,-29),TODAY],year:[shiftISO(TODAY,-364),TODAY]});
 const periodOf=p=>p.period||fin.period;
 const spanOf=p=>spans()[periodOf(p)]||p.range||fin.range||spans().today;
 const periodTitle=p=>dateRange(spanOf(p));
 const reportPath=([a,b])=>'/api/owner/hub/districts?from='+a+'&to='+b;
 const report=p=>data(reportPath(spanOf(p)));
 const updatePeriod=(p,key,span)=>{
    fin.period=key;fin.range=span||null;
    p.period=key;p.range=fin.range;p.open=[];
    H.period?.(key,spanOf(p));
    render();
 };
 const applyRange=(p,a,b)=>{
   const all=spans(),key=Object.keys(all).find(k=>a===all[k][0]&&b===all[k][1]);
   updatePeriod(p,key||'custom',key?null:[a,b]);
 };
 const bindSwipe=(el,fn)=>{
   if(!el)return;
   let start;
   el.addEventListener('touchstart',ev=>{let t=ev.touches[0];start=[t.clientX,t.clientY]},{passive:true});
   el.addEventListener('touchend',ev=>{
     if(!start)return;
     let t=ev.changedTouches[0],x=t.clientX-start[0],y=t.clientY-start[1];
     if(Math.abs(x)>45&&Math.abs(y)<Math.abs(x)*.5&&start[0]>24)fn(x<0?1:-1);
     start=null
   },{passive:true});
 };
 const button=(label,content,fn,cls='')=>'<button type="button" class="hb-fctrl '+cls+'" aria-label="'+esc(label)+'" '+(fn?on(fn):'disabled')+'>'+content+'</button>';
 function calendar(p){
   let [a,b]=spanOf(p);
   let y=Number(b.slice(0,4)),m=Number(b.slice(5,7))-1,active=0;
   const move=delta=>{const s=isoDate(y,m+delta,1);if(s>TODAY)return;y=Number(s.slice(0,4));m=Number(s.slice(5,7))-1;update()};
   const quick=n=>{a=shiftISO(TODAY,n>0?1-n:-1);b=n>0?TODAY:a;y=Number(b.slice(0,4));m=Number(b.slice(5,7))-1;active=n;update()};
   const select=d=>{
     active=0;
     if(!a||b){a=d;b=null}
     else if(d<a){b=a;a=d}
     else b=d;
     // Дальше года отчёт не считается: берём год до выбранного конца.
     if(a&&b&&daysBetween(a,b)>365)a=shiftISO(b,-365);
     update();
   };
   const rows=()=>{
     const first=(new Date(Date.UTC(y,m,1)).getUTCDay()+6)%7;
     let out='<div class="hb-fquick">'+[[1,'Сегодня'],[-1,'Вчера'],[7,'7 дней'],[30,'30 дней']].map(([n,s])=>button(s,s,()=>quick(n),n===active?'hb-fon':'')).join('')+'</div>';
     out+='<div class="hb-fcal-month">'+button('Предыдущий месяц',icon('left'),()=>move(-1))+'<b>'+months[m]+' '+y+'</b>'+button('Следующий месяц',icon('right'),isoDate(y,m+1,1)>TODAY?null:()=>move(1))+'</div>';
     out+='<div class="hb-fgrid">'+['Пн','Вт','Ср','Чт','Пт','Сб','Вс'].map(x=>'<span>'+x+'</span>').join('');
     for(let i=0;i<42;i++){
       let d=i-first+1,k=isoDate(y,m,d),belongs=Number(k.slice(5,7))===m+1;
       out+=belongs?button(df(k,true),String(d),k>TODAY?null:()=>select(k),k===a||k===b?'hb-fon':k>a&&k<b?'hb-fbet':''):'<span></span>';
     }
     return out+'</div><div class="hb-fcal-date">'+(a&&b?dateRange([a,b]):a?df(a,true):'—')+'</div>';
   };
   const controls=()=>pair(btn('Сброс',()=>{a=null;b=null;active=0;update()},'second'),btn(a&&b?'Показать '+words(1+daysBetween(a,b),'день','дня','дней'):'Выберите даты',a&&b?()=>{closeModal();applyRange(p,a,b)}:null));
   function update(){
     $('#hb-fin-calendar').innerHTML=rows();
     $('#hb-fin-cal-ctrl').innerHTML=controls();
     bind($('#hb-fin-calendar'));bind($('#hb-fin-cal-ctrl'));
     bindSwipe($('.hb-fcal-month'),d=>move(d))
   }
   sheet('Период','<div id="hb-fin-calendar" class="hb-fcal">'+rows()+'</div>','<div id="hb-fin-cal-ctrl" class="hb-fcal-ctrl">'+controls()+'</div>');
   bindSwipe($('.hb-fcal-month'),d=>move(d));
 }
 const periodNames=['Сегодня','Неделя','Месяц','Год'],periodIds=['today','week','month','year'];
 function periodBar(p){
   const key=periodOf(p),[a,b]=spanOf(p),single=a===b,range=key==='custom'&&!single;
   const change=delta=>{const dt=shiftISO(a,delta);if(dt<=TODAY)applyRange(p,dt,dt)};
   if(single)after(()=>bindSwipe($('.hb-fday'),d=>change(d)));
   let bar='<div class="hb-fperiod"><div class="hb-fperiod-row">'+seg(periodNames,periodNames[periodIds.indexOf(key)],v=>updatePeriod(p,periodIds[periodNames.indexOf(v)]))+button('Календарь',icon('calendar'),()=>calendar(p),'hb-fbutton')+'</div>';
   if(single||range){
     bar+='<div class="hb-fday">'+(single?button('Предыдущий день',icon('left'),()=>change(-1)):'')+button('Выбрать период',dateRange([a,b]),()=>calendar(p),'hb-fchoose')+(range?button('Сбросить период',icon('x'),()=>updatePeriod(p,'today')):button('Следующий день',icon('right'),a<TODAY?()=>change(1):null))+'</div>';
   }
   return bar+'</div>';
 }
 const metric=(title,x,tone='',unit='')=>'<div><dt>'+title+'</dt><dd class="hb-num '+(x===0?'hb-fzero':x<0?'hb-bad':tone)+'">'+numbers(x)+(unit&&x!=null?' <span class="hb-unit">'+unit+'</span>':'')+'</dd></div>';
 const totals=d=>'<dl>'+metric('Чистыми',d.net,'hb-gold')+metric('Валовая',d.gross)+metric('Чаевые',d.tips)+metric('Расход',d.spend,'hb-bad')+metric('Заказы',d.orders)+metric('Ср. время',d.mins,'','мин')+'</dl>';
 const pinKey='ambar-hub.pin';
 // Меню встало под ещё не отпущенным пальцем: его отпускание — не нажатие мимо меню.
 const skipRelease=()=>{
   const off=()=>{removeEventListener('click',stop,true);removeEventListener('pointerdown',off,true)};
   const stop=e=>{off();e.preventDefault();e.stopPropagation()};
   addEventListener('click',stop,true);addEventListener('pointerdown',off,true);
 };
 const pinMenu=el=>{
   if(!el)return;
   menu(el,[fin.pinned?'Открепить':'Закрепить'],'',()=>{
     fin.pinned=!fin.pinned;
     try { localStorage.setItem(pinKey,fin.pinned?'1':'0') } catch(e){}
     render();
   });
 };
 function summary(d,p){
   if(fin.pinned==null){
     try { fin.pinned=localStorage.getItem(pinKey)==='1' } catch(e){fin.pinned=false}
   }
   let held=false;
   after(()=>{
     const el=$('.hb-fsum'); if(!el)return;
     let timer,px,py;
     const clear=()=>clearTimeout(timer);
     const show=()=>{clear();held=true;pinMenu(el);skipRelease()};
     el.addEventListener('pointerdown',e=>{clear();held=false;px=e.clientX;py=e.clientY;timer=setTimeout(show,520)});
     el.addEventListener('pointermove',e=>{if(Math.hypot(e.clientX-px,e.clientY-py)>8)clear()});
     for(let evt of ['pointerup','pointerleave','pointercancel'])el.addEventListener(evt,clear);
     el.addEventListener('contextmenu',e=>{e.preventDefault();if(!held)show()});
     el.addEventListener('keydown',e=>{if(e.key==='ContextMenu'||e.shiftKey&&e.key==='F10'){e.preventDefault();show()}});
   });
   return '<button aria-label="Выручка" class="hb-sum hb-fsum '+(fin.pinned?'hb-fsticky':'')+'" '+on(()=>{if(!held)H.open('revenue',{range:spanOf(p)});held=false})+'>'+totals(d)+'</button>';
 }
 const lines=code=>S.lines.filter(l=>l.area===code);
 const mini=(label,content,tail='')=>'<section class="hb-fblock"><div class="hb-fsection">'+label+'<small>'+tail+'</small></div>'+content+'</section>';
 const keyval=(name,value,sub='')=>'<div class="hb-fline"><div>'+name+(sub?meta(sub):'')+'</div><div>'+value+'</div></div>';
 const statusWord={done:'доставлен',way:'в пути',new:'новый',cancel:'отменён'};
 const orderRows=(arr,gone=[])=>arr.map(x=>row('<span class="hb-forder"><span class="hb-num">'+esc(x.id)+'</span> <small>'+esc(x.time)+'</small></span>',
    [x.client&&esc(x.client),showName({name:x.who,gone:gone.includes(x.who)||person(x.who)?.left})].filter(Boolean).join(' · '),()=>H.open('order',{id:x.id}),'<div class="hb-fright">'+money(x.price)+meta(statusWord[x.status],x.status==='cancel'?'hb-bad':x.status==='done'?'hb-good':'')+'</div>','','hb-forderrow')).join('');
 const keep=p=>({period:periodOf(p),range:spanOf(p)});
 const chain=(p,code)=>go('finance',{...keep(p),open:[code],row:code});
 const ordersLink=(p,code,who)=>go('orders',{...keep(p),area:code,who});
 const viewPerson=(p,x,code='')=>go('result',{id:x.name,op:x.kind!=='driver',...keep(p),code});
 function comparison(n,old,cls){
   if(!old)return '<div class="hb-fprev">'+numbers(old)+'</div>';
   return '<div class="hb-fprev"><span class="'+(n<old?'hb-bad':n>old?'hb-good':'')+'">'+(n<old?'−':n>old?'+':'')+dec((Math.abs(100*(n-old)/old)).toFixed(1))+'%</span> · '+numbers(old)+'</div>';
 }
 function fullDistrictInfo(p,f,rep){
   const percent=rep.total.gross&&f.gross?Math.round(f.gross/rep.total.gross*100):null;
   const pairValue=(name,value,prev)=>'<div><div class="hb-sub">'+name+'</div>'+money(value,name==='Чистыми'?'gold':'')+(prev==null?'':comparison(value,prev))+'</div>';
   let body='<div class="hb-fbody"><div class="hb-fmainmoney">'+pairValue('Чистыми',f.net,f.prev?.net)+pairValue('Валовая',f.gross,f.prev?.gross)+'</div>';
   if(rep.prevDay)body+='<div class="hb-fcaption">'+(rep.to===TODAY?'Вчера · ':'Днём раньше · ')+df(rep.prevDay)+'</div>';
   body+=mini('Показатели',(percent==null?'':keyval('Доля валовой',val(percent,'%')))+keyval('Чаевые',money(f.tips))+keyval('Расход',money(f.spend,'bad')));
   if(f.total){
     body+=mini('Заказы',keyval('Доставлено',val(f.done,'из '+f.total))+keyval('В пути',val(f.way))+keyval('Новые',val(f.fresh))+keyval('Отменено',val(f.cancel))+keyval('Средний чек',money(f.avg))+keyval('Среднее время',val(f.mins,'мин'),'Норматив '+rep.norm+' мин')+keyval('Опоздания',val(f.late,'из '+f.done,f.late?'bad':''))+keyval('Оценка',val(dec(f.rating),f.votes?words(f.votes,'отзыв','отзыва','отзывов'):'')));
     body+=mini('Источники',keyval('Из приложения',money(f.app),countWord(f.appN))+keyval('По телефону',money(f.call),countWord(f.callN)));
     body+=mini('Способ оплаты',keyval('Наличные',money(f.cash))+keyval('Крипта',money(f.crypto))+keyval('Перевод',money(f.wire))+keyval('В долг',money(f.debt)));
   }
   const people=f.operators.length+f.drivers.length;
   if(people)body+=mini('Команда',f.operators.map(x=>row(showName(x),x.kind==='senior'?'Старший оператор · из приложения':'Оператор района',known(x)?()=>viewPerson(p,x,f.id):null,money(x.gross),showFace(x))).join('')+
       f.drivers.map(x=>row(showName(x),x.done?'Доставлено '+x.done:'без доставок',x.total?()=>ordersLink(p,f.id,x.name||none):known(x)?()=>viewPerson(p,x):null,money(x.gross),showFace(x))).join(''),String(people));
   if(f.goods.length)body+=mini('Что берут',f.goods.map(g=>row(esc(g.name),dec(g.qty)+' шт.',()=>H.open('good',{id:g.id}),money(g.aed))).join(''),String(f.goods.length));
   const lineList=lines(f.id);
   if(lineList.length)body+=mini('Линии района',lineList.map(l=>row(esc(l.number),esc(l.label),()=>H.dial(l.number),'',icon('call'))).join(''),String(lineList.length));
   if(f.recent.length)body+=mini('Последние заказы',orderRows(f.recent,rep.drivers.filter(x=>x.gone).map(x=>x.name)),String(f.recent.length));
   return body+btn('Все заказы'+(f.total?' · '+numbers(f.total):''),()=>ordersLink(p,f.id),'second')+'</div>';
 }
 const share=(f,rep)=>rep.total.gross&&f.gross?'<div class="hb-closed hb-sub">Доля валовой '+Math.round(100*f.gross/rep.total.gross)+' %</div>':'';
 const figures=f=>'<div class="hb-closed hb-fright"><span class="hb-sub">Чистыми</span><div>'+val(f.net,'','gold')+'</div><div class="hb-sub">Валовая <span class="hb-num">'+numbers(f.gross)+'</span></div></div>';
 function district(p,f,rep){
    const working=rep.to===TODAY?f.fresh+f.way:0,isOpen=p.open?.includes(f.id);
    const toggle=e=>{
      e.preventDefault();
      const el=$('#hb-fd'+f.id);
      el.open=!el.open;
      p.open=el.open?[...(p.open||[]),f.id]:(p.open||[]).filter(n=>n!==f.id);
    };
    return '<details class="hb-district hb-fdistrict" id="hb-fd'+f.id+'" '+(isOpen?'open':'')+'><summary '+on(toggle)+'>'+code(f.id)+
      '<div class="hb-main"><div class="hb-name">'+esc(f.name)+'</div>'+
      meta(countWord(f.total)+(working?' <span class="hb-fwork">· '+working+' в работе</span>':''))+share(f,rep)+'</div>'+
      figures(f)+'<span class="hb-chev">'+icon('down',14)+'</span></summary>'+fullDistrictInfo(p,f,rep)+'</details>';
 }
 // Заказы и расход без района: строкой в конце, чтобы районы сводили итог.
 const lostRow=rep=>rep.lost?'<div class="hb-district hb-fdistrict hb-flost"><div class="hb-flost-row"><div class="hb-main"><div class="hb-name">Без района</div>'+meta(rep.lost.total?countWord(rep.lost.total):'расход')+share(rep.lost,rep)+'</div>'+figures(rep.lost)+'</div></div>':'';
 const sortOptions=['Порядок B1–B5','По выручке','По заказам','По времени доставки','По оценке'];
 const fields=['gross','total','avg','tips','mins','late','rating','reaction'];
 const labels=['Выручка','Заказы','Средний чек','Чаевые','Время доставки','Опоздания','Рейтинг','Реакция'];
 const sorter=(xs,key,direction)=>[...xs].sort((a,b)=>a[key]==null&&b[key]==null?0:a[key]==null?1:b[key]==null?-1:(Number(a[key])-Number(b[key]))*direction);
 const sortButton=p=>{
    const current=p.tab==='Районы'?sortOptions[p.seq||0]:labels[p.sortBy||0];
    const dir=p.tab==='Районы'?'':p.reverse?' ↑':' ↓';
    return '<button class="hb-act hb-fsort" aria-label="'+current+dir+'" '+on(e=>{
      if(p.tab==='Районы')menu(e.currentTarget,sortOptions,current,v=>{p.seq=sortOptions.indexOf(v);render()});
      else {
        const choices=labels.slice(0,p.tab==='Операторы'?8:7).map((v,i)=>i===p.sortBy?v+dir:v);
        menu(e.currentTarget,choices,current+dir,v=>{
          const i=choices.indexOf(v);p.reverse=p.sortBy===i?!p.reverse:['reaction','mins','late'].includes(fields[i]);p.sortBy=i;render()
        })
      }
    })+'>'+icon('sort',18)+(p.tab==='Районы'?'':icon(p.reverse?'up':'down',14))+'</button>';
 };
 function districtList(p,rep){
    let out=rep.districts;
    if(p.seq)out=sorter(out,['','gross','total','mins','rating'][p.seq],p.seq===3?1:-1);
    if(p.row!=null){const i=p.row;delete p.row;after(()=>{jump('hb-fd'+i);const anchor=$('.hb-fsticky');if(anchor)$('.hb-scroll').scrollTop-=anchor.offsetHeight+8})}
    return out.map(f=>district(p,f,rep)).join('')+lostRow(rep);
 }
 const metricValue=(x,k)=>k==='rating'?val(dec(x[k])):['gross','avg','tips'].includes(k)?money(x[k]):val(x[k],k==='mins'?'мин':k==='reaction'?'сек':'');
 const workerSub=x=>{
   if(!x.name)return 'Чаевые '+numbers(x.tips)+' AED';
   const who=person(x.name),current=who&&!who.left?who.area:'',src=x.kind==='senior'?'Старший оператор':x.areas.join(', ');
   const areaText=x.kind==='driver'&&current&&src&&current!==src?esc(current)+' · заказы '+esc(src):esc(src||current||'');
   return areaText+(who?.blocked?' · <span class="hb-bad">вход закрыт</span>':'');
 };
 const rowsOf=(p,rep)=>{
   const kind=p.tab==='Операторы'?'operators':'drivers',f=rep.districts.find(d=>d.id===p.area);
   return (f||rep)[kind]
 };
 function team(p,rep){
    const key=fields[p.sortBy||0],filters=seg(areaLabels(),p.area||'Все',v=>{p.area=v;render()});
    let all=rowsOf(p,rep);
    if(!all.length)return filters+empty('заказов нет','people');
    const tail=all.find(x=>!x.name);
    all=sorter(all.filter(x=>x.name),key,p.reverse?1:-1);
    if(tail)all.push(tail);
    const code=area(p.area)?p.area:'';
    const list=all.map((x,j)=>row(showName(x),workerSub(x),!x.name||known(x)?()=>viewPerson(p,x,code):null,'<div class="hb-fright">'+metricValue(x,key)+meta('Доставлено '+numbers(x.done))+'</div>',(!x.name?'':'<span class="hb-fplace hb-num">'+(j+1)+'</span>'+showFace(x)),'hb-fworker')).join('');
    return filters+card((p.tab==='Водители'&&all.some(x=>!x.name)?'Строки':p.tab)+' · '+all.length,list,labels[p.sortBy||0]+(p.reverse?' ↑':' ↓'));
 }
 // Каркас на время загрузки: те же блоки, числа и слова закрыты полосами.
 const frame=()=>({to:'',prevDay:'',total:{net:88888,gross:88888,tips:888,spend:888,orders:88,mins:88},lost:null,operators:[],drivers:[],norm:25,
   districts:S.areas.map(a=>({id:a.id,name:a.name||'Район доставки',total:88,net:8888,gross:8888,tips:0,spend:0,fresh:0,way:0,operators:[],drivers:[],goods:[],recent:[]}))});
 pages.finance=p=>{
   p.tab=p.tab||'Районы';
   p.sortBy=p.sortBy||0;
   const got=report(p),rep=got.value;
   let body=periodBar(p);
   if(!rep&&got.miss)body+=failed();
   else if(!rep){
     const f=frame();
     body+='<div class="hb-loading" inert>'+summary(f.total,p)+'</div>'+seg(tabLabels,p.tab,v=>{p.tab=v;render()})+'<div class="hb-loading" inert>'+f.districts.map(x=>district({},x,f)).join('')+'</div>';
   }else{
     const f=p.tab==='Районы'?null:rep.districts.find(d=>d.id===p.area);
     body+=summary(f?{...f,orders:f.total}:rep.total,p);
     body+=seg(tabLabels,p.tab,v=>{p.tab=v;p.sortBy=0;p.reverse=false;p.area='Все';render()});
     body+=p.tab==='Районы'?districtList(p,rep):team(p,rep);
   }
   const filter=p.tab!=='Районы'&&area(p.area)?p.area+' · ':'';
   return page('По районам',body,{sub:filter+periodTitle(p)+' · AED',act:rep?sortButton(p):''});
 };
 pages.result=p=>{
   const got=report(p),rep=got.value,info={sub:(p.code?p.code+' · ':'')+periodTitle(p)+' · AED'},me={name:p.id};
   const kind=p.op??/^(Оператор|Старший оператор)$/.test(person(p.id)?.role||'')?'operators':'drivers';
   const title=p.id?esc(p.id):none;
   let body=seg(periodNames,periodNames[periodIds.indexOf(periodOf(p))],v=>{p.period=periodIds[periodNames.indexOf(v)];p.range=null;render()});
   if(!rep)return page(title,body+(got.miss?failed():bones(6)),info);
   const f=p.code&&rep.districts.find(d=>d.id===p.code),x=(f||rep)[kind].find(v=>v.name===p.id);
   const who=person(p.id),linkCard=known(me)&&stack.at(-2)?.route!=='person'?card('',row('Карточка',esc([who.role,districts(who)].filter(Boolean).join(' · ')),()=>go('person',{id:who.id}),'',showFace(me))):'';
   if(!x)return page(title,body+empty('заказов нет','user')+linkCard,info);
   const senior=x.kind==='senior',op=x.kind!=='driver';
   body+='<div class="hb-sum hb-fsum"><dl>'+metric('Выручка',x.gross,'hb-gold')+metric('Заказы',x.total)+metric('Доставлено',x.done)+metric('Ср. чек',x.avg)+metric(senior?'Реакция':'Чаевые',senior?x.reaction:x.tips,'',senior?'сек':'')+metric('Ср. время',x.mins,'','мин')+'</dl></div>';
   body+=card('Качество',keyval('Норматив',val(rep.norm,'мин'))+keyval('Опоздания',val(x.late,x.late!=null?'из '+x.done:'',x.late?'bad':''))+keyval('Оценка',val(dec(x.rating),x.votes?words(x.votes,'оценка','оценки','оценок'):'')));
   const places=(f?[f.id]:x.areas).map(id=>[rep.districts.find(d=>d.id===id),f?x:x.by?.[id]||{}]).filter(([d])=>d);
   if(!op){
     if(places.length)body+=card(x.name?'Район заказов':'По районам',places.map(([d,y])=>row(esc(d.name),x.name?countWord(y.total??x.total):countWord(y.total)+' · чаевые '+numbers(y.tips)+' AED',()=>ordersLink(p,d.id,x.name||none),money(y.gross),code(d.id))).join(''),places.length);
   }else{
     if(places.length)body+=card('По районам',places.map(([d,y])=>row(esc(d.name),'Доставлено '+numbers(y.done),()=>chain(p,d.id),money(y.gross),code(d.id))).join(''),places.length);
     if(!senior&&x.from?.length)body+=card('Чаевые',x.from.map(t=>keyval(showName(t),money(t.tips))).join(''),numbers(x.tips)+' AED');
   }
   return page(title,body+linkCard,info);
 };
 const statusKeys=['','done','way','new','cancel'];
 const statusNames=['Все','Доставлены','В пути','Новые','Отменены'];
 const portion=150;
 function listOrders(p){
   const got=data('/api/owner/hub/orders?from='+spanOf(p)[0]+'&to='+spanOf(p)[1]+'&area='+p.area);
   if(!got.value)return got.miss?failed():bones(7);
   const q=p.q?.trim().toLowerCase()||'',gone=got.value.gone;
   const list=got.value.list.filter(x=>(!p.who||(x.who||none)===p.who)&&(!p.status||x.status===statusKeys[p.status])&&(!q||[x.id,x.time,x.client,gone.includes(x.who)?'':x.who||none,x.price].join(' ').toLowerCase().includes(q)));
   if(!list.length)return empty(q?'ничего не нашлось':'заказов нет','doc');
   const shownRows=list.slice(0,portion*(p.pages||1)),days=[...new Set(shownRows.map(x=>x.day))],single=spanOf(p)[0]===spanOf(p)[1];
   return (single?card('Заказы',orderRows(shownRows,gone),list.length):days.map(d=>card(df(d),orderRows(shownRows.filter(x=>x.day===d),gone),list.filter(x=>x.day===d).length)).join(''))+
     (shownRows.length<list.length?btn('Показать ещё · '+numbers(list.length-shownRows.length),()=>{p.pages=(p.pages||1)+1;render()},'second'):'');
 }
 pages.orders=p=>{
   p.area=area(p.area)?p.area:S.areas[0].id;
   const title=p.who?p.who===none?none:showName({name:p.who,gone:person(p.who)?.left}):'Заказы района';
   const info={sub:p.area+' · '+periodTitle(p)};
   let body=seg(areaLabels().slice(1),p.area,v=>{p.area=v;p.who=null;p.status=0;p.q='';p.pages=1;render()});
   if(p.who)body+=button('Все заказы','Все заказы · '+p.area+icon('right',16),()=>{p.who=null;render()},'hb-fbutton');
   body+='<div class="hb-fstates">'+statusNames.map((x,i)=>button(x,x,()=>{p.status=i;p.pages=1;render()},(p.status||0)===i?'hb-fon':'')).join('')+'</div>';
   const search=q=>{p.q=q;p.pages=1;$('#hb-fsearch-clear').hidden=!q;$('#hb-forderslist').innerHTML=listOrders(p);bind($('#hb-forderslist'))};
   body+='<div class="hb-fsearch">'+icon('search')+'<input type="search" aria-label="Поиск" placeholder="Поиск" id="hb-fsearch" maxlength="60" autocomplete="off" value="'+esc(p.q||'')+'" '+on(e=>search(e.target.value),'input')+'><button type="button" aria-label="Очистить" id="hb-fsearch-clear" '+(p.q?'':'hidden')+' '+on(()=>{$('#hb-fsearch').value='';search('');$('#hb-fsearch').focus()})+'>'+icon('x',18)+'</button></div>';
   return page(title,body+'<div id="hb-forderslist" class="hb-forderslist">'+listOrders(p)+'</div>',info);
 };
 // Итог человека за 30 дней — для строки на его карточке.
 const job30=x=>{
   const got=report({period:'month'}),rep=got.value;
   return {load:!rep&&!got.miss,miss:got.miss,row:rep?rep[op(x)?'operators':'drivers'].find(r=>r.name===x.id):null}
 };
 const op=x=>x.role==='Оператор'||x.role==='Старший оператор';
 return {job30,prefetch:()=>report({period:fin.period,range:fin.range})}
})();
const job30=x=>hbRevenue.job30(x);
//==[bottom]
/* Состояние с сервера: take ставит его целиком, страница рисуется из него.
   До первого ответа — каркас с пятью районами. */
const BLANK={today:'',now:'',me:'',accessLimited:true,soon:7,ver:{},people:[],cars:[],repairs:[],phones:[],lines:[],items:[],rents:[],contracts:[],history:[],stamp:0,
 areas:['B1','B2','B3','B4','B5'].map(id=>({id,name:'Район доставки',op:'',base:'',open:'',closed:'',late:[],stay:[]}))};
let round=0,takenAt=0,lastText='',pulling=null;
TODAY=new Date(Date.now()-6*36e5).toISOString().slice(0,10);     // рабочий день в Дубае — с десяти утра
S=BLANK;
function take(state){
 if(!state)return;
 round++;takenAt=Date.now();
 const stamp=S.stamp+1;
 S=state;S.stamp=stamp;TODAY=S.today;
 for(const x of S.people){x.home=x.duty==='home';x.unmarked=x.duty==='none'}
}
async function load(){
 const mine=round;
 let r;
 try{r=await H.req('GET','/api/owner/hub')}catch(e){r={status:0}}
 if(mine!==round)return;                       // пока ждали, записали правку: её ответ свежее
 if(r.status!==200){if(S===BLANK&&!missed){missed=true;quiet(true)}return}
 const text=JSON.stringify({...r.data,now:''}),first=S===BLANK;
 missed=false;takenAt=Date.now();
 if(text===lastText&&!first)return;
 lastText=text;take(r.data);cleanRoutes();quiet(first);showAsked()
}
// Платёж из CHECK открывается сразу окном: закрыли его — вернулись в CHECK, ровно на шаг.
let asked='',alone=null;
function showAsked(){
 if(!asked||S===BLANK||!shown)return;
 const id=asked;asked='';
 api.showBill(id);alone=modalStack.at(-1)||null
}
const reload=retry=>{
 if(retry){missed=false;for(const x of store.values())if(x.miss){x.miss=false;x.at=0;x.stamp=-1}if(shown)render()}
 return pulling||=load().finally(()=>{pulling=null})
};
const typing=()=>phone.contains(document.activeElement)&&/^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName);
// Перерисовать на месте: без движения, с той же прокруткой и сообщением внизу.
// Открыто окно или набирают — подождём, пока закончат.
function quiet(first){
 if(!shown||!stack.length)return;
 if(modalStack.length||saving||typing()){later=true;return}
 later=false;saveScroll();
 const said=[...flashes.childNodes];
 render(first?'init':'quiet');
 if(said.length){flashes.append(...said);const v=$('.hb-view');v.insertBefore(flashes,v.querySelector('.hb-foot'))}
}
const settled=()=>{if(later&&!modalStack.length&&!typing())quiet()};
phone.addEventListener('focusout',()=>setTimeout(settled,60));
// Выбор из ряда или списка — с откликом, как на «Финансах».
phone.addEventListener('click',e=>{if(e.target.closest('.hb-seg button,.hb-fstates button,.hb-choices button,[aria-pressed],summary'))H.feel('pick')},true);
// Над клавиатурой стоит своя кнопка формы: плавающую «Готово» у чисел не зовём (data-kb-own),
// клавиатура уходит нажатием мимо поля.
phone.addEventListener('focusin',e=>{if(e.target.matches('input'))e.target.setAttribute('data-kb-own','')});
// Смотрим, где палец опустился: поле под ним, получив фокус, сдвигает страницу, и «click» приходит уже не в него.
let aside=false;
phone.addEventListener('pointerdown',e=>{aside=!e.target.closest('input,textarea,label,button')},true);
phone.addEventListener('click',()=>{
 const a=document.activeElement;
 if(aside&&a?.matches('input,textarea')&&phone.contains(a))a.blur()
});
// Начал исправлять — поле больше не красное. Слушаем раньше самого поля: оно вправе пометить себя снова.
phone.addEventListener('input',e=>e.target.removeAttribute('aria-invalid'),true);
// Пока состояния нет, страницы района ждут каркасом; отчёт приходит сам по себе.
function draw(r){
 used=new Set();delete r.p.loading;
 if(S!==BLANK||r.route==='finance')return pages[r.route](r.p);
 if(r.route==='home'){r.p.loading=!missed;return missed?page('',failed(),{header:'<div class="hb-under"></div>'}):pages.home(r.p)}
 return page('Районы',missed?failed():bones(7))
}
const bones=n=>'<div class="hb-loading" inert>'+card('',Array.from({length:n},()=>row('Строка списка','Подробности строки')).join(''))+'</div>';
function keyOf(k){const i=k.indexOf(':');return i<0?[k,'']:[k.slice(0,i),k.slice(i+1)]}
const nameOf=id=>person(id)?.name||id;
const opName=a=>!a?.op||person(a.op)?.left?'не назначен':nameOf(a.op);
const isItemOf=x=>x.holders?'item':'phone';
// Меню не заходит под кнопки телеграма: выше верхней кнопки страницы не встаёт.
const topEdge=()=>{const e=$('.hb-view .hb-back')||$('.hb-view .hb-scroll');return Math.max(8,e.getBoundingClientRect().top-phone.getBoundingClientRect().top)};
// Имя уехавшего в общем журнале меняется только целым словом: внутри другого слова буквы те же.
function hideName(text,name){
 return text.replace(new RegExp('(^|[^\\p{L}\\p{N}])'+name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?![\\p{L}\\p{N}])','gu'),'$1Сотрудник')
}
function histMonth(p){
 const m=p.month||TODAY.slice(0,7),now=m===TODAY.slice(0,7),own=now?S.history.filter(h=>h.day.startsWith(m)):null;
 const got=data('/api/owner/hub/history?month='+m+(p.key?'&key='+encodeURIComponent(p.key):''));
 p.first=got.value?.first;p.miss=got.miss&&!now;
 if(!got.value)return own;
 const known=new Set((own||[]).map(h=>h.id));
 return (own||[]).concat(got.value.list.filter(h=>!known.has(h.id)))
}
/* Снимки лежат на сервере под своим номером: страница просит их с входом
   владельца и держит последние. «km:» — снимок одометра водителя. */
const shots=new Map(),wanted=new WeakMap();
const shot=src=>/^(blob|data):/.test(src)?'src="'+esc(src)+'"':'data-shot="'+esc(src)+'"';
function showShot(img,src){
 img.classList.remove('hb-wait','hb-noshot');wanted.delete(img);
 if(/^(blob|data):/.test(src)){img.src=src;return}
 img.removeAttribute('src');img.dataset.shot=src;loadShots(img.parentElement)
}
function loadShots(el){
 for(const img of el.querySelectorAll('img[data-shot]')){
  const id=img.dataset.shot,was=shots.get(id);
  img.removeAttribute('data-shot');wanted.set(img,id);
  if(typeof was==='string'){img.src=was;continue}
  img.classList.add('hb-wait');
  const job=was||H.blob(id.startsWith('km:')?'/api/owner/car-intakes/photo?id='+encodeURIComponent(id.slice(3)):'/api/owner/hub/photo?id='+encodeURIComponent(id))
   .then(url=>{shots.set(id,url);if(shots.size>60){const [k,v]=shots.entries().next().value;if(typeof v==='string'){URL.revokeObjectURL(v);shots.delete(k)}}return url},()=>{shots.delete(id);return ''});
  if(!was)shots.set(id,job);
  job.then(url=>{if(wanted.get(img)!==id)return;img.classList.remove('hb-wait');if(url)img.src=url;else img.classList.add('hb-noshot')})
 }
}
async function countLive(){
 if(!H.live)return;
 let n=null;
 try{n=await H.live()}catch(e){}
 if(n!==live){live=n;if(shown&&cur()?.route==='home')quiet()}
}
let edge=null;
phone.addEventListener('touchstart',ev=>{const t=ev.touches[0];edge=ev.touches.length===1&&t.clientX<24?t:null},{passive:true});
phone.addEventListener('touchend',ev=>{const t=ev.changedTouches[0];if(edge&&t.clientX-edge.clientX>65&&Math.abs(edge.clientY-t.clientY)<60)back();edge=null},{passive:true});
document.addEventListener('keydown',e=>{if(shown&&e.key==='Escape')back()});
const awake=()=>{
 if(!shown||document.hidden||saving)return;
 reload();
 for(const path of used){const x=store.get(path);if(x&&!x.load&&Date.now()-x.at>6e4)pull(path,x)}
 if(cur()?.route==='home')countLive()
};
setInterval(awake,45000);
document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-takenAt>5000)awake()});
function appear(){
 shown=true;root.classList.add('hb-shown');
 if(Date.now()-takenAt>5000)reload();
 countLive()
}
const API={
 // Вкладка «Районы»: возвращает туда, где был; нажали ещё раз — в начало.
 show(){
  const again=shown&&tab==='home';
  if(tab!=='home'){tabStacks[tab]=tab==='guest'?[]:stack;tab='home';stack=tabStacks.home||=[]}
  if(!stack.length)enter('home');
  else if(again){if(stack.length===1&&!modalStack.length){const s=innerList($('.hb-view'));if(s)s.scrollTop=0;return appear()}stack.splice(1)}
  appear();render(again?'prev':'init')
 },
 // Страница поверх другого раздела STAR: «назад» с неё возвращает туда же.
 open(route,p={},chain=[]){
  if(shown)saveScroll();
  tabStacks[tab]=stack;
  tab=route==='finance'?'finance':'guest';stack=tabStacks[tab]=[];
  for(const [r,q] of chain)enter(r,q);
  if(route==='finance'){fin.period=p.period||'today';fin.range=p.range||null}
  asked=p.bill||'';alone=null;delete p.bill;
  enter(route,p);appear();render('init');showAsked()
 },
 hide(){if(!shown)return;asked='';alone=null;saveScroll();flashes.replaceChildren();while(modalStack.length)closeModal();shown=false;root.classList.remove('hb-shown');document.activeElement?.blur?.()},
 back,
 // Из «Финансов» вернулись — и оплаты, и журналы на странице спрашиваем заново.
 refresh(){if(!shown)return;writes++;reload();for(const path of used){const x=store.get(path);if(x&&!x.load)pull(path,x)}},
 async state(){if(S===BLANK||Date.now()-takenAt>6e4)await reload();return S!==BLANK},
 // Связь узнала, кто на ней: кнопки звонка и чата на карточке человека появляются сами.
 heard(){
  if(!shown||cur()?.route!=='person')return;
  const x=person(cur().p.id);
  if(x&&!x.left&&!!H.reach(x)!==!!$('.hb-view .hb-pp-contact'))quiet()
 }
};
