/* АМБАР · Ревизия — общий вид для STAR и приложения водителя (22 дек 2026).

   Разметка страниц, состояния и движение — из пакета владельца «Ревизия · STAR и
   приложение водителя» (pages.js, icons.js, app.js, deduction.js). Данных здесь
   нет: всё, что на экране, приходит с сервера через приложение. Модуль даёт
   один вид на две роли; каждое приложение подключает его своим адаптером:

     const rv = AMBAR_REV.create({host, role, load, command, leave, painted, hm});

   load(page)    — прочитать с сервера и вернуть данные страницы (vm) или бросить;
   command(k, a) — действие, которое модуль сам не делает: старт, сканер, решения;
   leave(page)   — «назад» с первой страницы: приложение уводит на свой экран;
   painted(info) — страница нарисована: какая, нужна ли под ней полоса вкладок.

   Чего модуль не делает: не ходит в сеть, не решает за сервер и не хранит свою
   копию ревизий. Списки, фильтр, поиск, раскрытия, вкладки и окна — его. */
(function(){
'use strict';
// ── значки и силуэт города (пакет, icons.js — как есть) ──
const paths={
  left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',
  history:'M3 11a9 9 0 1 1 2.3 7M3 5v6h5M12 7v5l3.5 2',
  clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  yes:'M5 12.5l4.5 4.5L19 7',circle:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M8 12l3 3 5-6',
  info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 8v5m0 3h.01',
  minus:'M4 12h16',plus:'M4 12h16M12 4v16',x:'M6 6l12 12M18 6L6 18',
  qr:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM21 14v3M14 21h3M21 21h.1',
  scan:'M3 8V5a2 2 0 0 1 2-2h3m8 0h3a2 2 0 0 1 2 2v3m0 8v3a2 2 0 0 1-2 2h-3m-8 0H5a2 2 0 0 1-2-2v-3M3 12h18',
  doc:'M6 2.5h8L19 8v12a1.5 1.5 0 0 1-1.5 1.5h-11A1.5 1.5 0 0 1 5 20V4a1.5 1.5 0 0 1 1-1.5ZM14 3v5h5M9 12h6m-6 4h4',
  layers:'M2 7l10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  home:'M3 10l9-7 9 7v10H3zM9 20v-7h6v7',area:'M4 21V7l8-4 8 4v14M2 21h20M9 9h1m4 0h1m-6 4h1m4 0h1m-5 8v-4h4v4',
  box:'M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5V13',
  bottle:'M10 2h4v7c0 2 3 2 3 5v7H7v-7c0-3 3-3 3-5zM10 5h4M7 14h10M7 18h10',
  finance:'M3 20h18M4 15l6-6 4 4 6-8m-6 0h6v6',
  grid:'M3 3h7v8H3zM14 3h7v5h-7zM3 15h7v6H3zM14 12h7v9h-7z',
  menu:'M5 12h.1m6.8 0h.1m7 0h.1',more:'M3 6h10m4 0h4M3 17h4m4 0h10M13 4v4h4V4zM7 15v4h4v-4z',
  user:'M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-1a8 6 0 0 1 16 0v1',
  undo:'M9 4l-6 6 6 6M3 10h11a6 6 0 0 1 6 6v3',
  search:'M17 10.5a6.5 6.5 0 1 1-13 0 6.5 6.5 0 1 1 13 0M15.5 15.5L21 21',
  reset:'M21 5v6h-6m6 0a9 9 0 1 0-1.5 6',
  bot:'M3 6l17-4 1 1-3 18-6-5-4 3v-6L3 6zM8 13L20 3',
  swap:'M3 7h17l-4-4m5 14H4l4 4',
  wifi:'M3 8a15 15 0 0 1 18 0M6 12a10 10 0 0 1 12 0m-9 4a5 5 0 0 1 6 0m-3 4h.01M3 3l18 18',
  money:'M2 5h20v14H2zM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M5 12h.1m13.8 0h.1',
  trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15m-7 4v7m4-7v7',
  arrow:'M3 12h18m-7-7l7 7-7 7',
  date:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM3 10h18M8 3v4m8-4v4m-9 7h1m3 0h1m3 0h1'
}
function icon(k,w=18,cl=''){
  return '<svg width="'+w+'" height="'+w+'" class="lineicon '+cl+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="'+(k==='menu'?3:1.75)+'" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="'+paths[k]+'"/></svg>'
}
function panorama(){
  let blocks='',stars='',windows='',water=''
  for(let i=0;i<30;i++){
    let x=2+i*9,h=7+(i*17)%29
    blocks+='<path d="M'+x+' 75v-'+h+'h3v-4h3v4h2v'+h+'"/>'
    if(i%2===0)stars+='<path d="M'+(24+i*8)+' '+(16+i*23%26)+'h.8"/>'
  }
  for(let i=0;i<96;i++){
    water+='<path d="M'+(28+i*67%233)+' '+(78+i*37%14)+'h'+(1+i*19%5)+'" opacity="'+(.1+(i%4)*.12)+'"/>'
  }
  for(let i=0;i<7;i++)windows+='<path d="M108 '+(49+i*3)+'h6m-38 4h8m72 0h7m36 0h9m18 0h6"/>'
  return '<svg class="sky" aria-hidden="true" viewBox="0 0 264 94" fill="none" stroke-linejoin="round" stroke-linecap="round" stroke="currentColor">'+
    '<g stroke-width="1.5" opacity=".52">'+stars+'</g><g opacity=".24" stroke-width=".8">'+blocks+'</g>'+
    '<path opacity=".6" d="M19 75h253M33 74v-8h7v-5h3v5h5v8m7 0V59h4v-8h2v8h5v12m7 3V50h12v24m4 0V34l4-5 4 5v40m-6-33h4m-4 5h4m-4 5h4m11 23V44h9v30m-5-31v-4m43 35V39l11-7v42m-8-9V41l5-4v28m7 9V55h8v19m-4-19v-6m8 25V40h3l5-6 5 6h3v34m5 0V53h9v21m6 0V47l5-6 5 6v27m4 0V58h10v16m6 0V51h11v23"/>'+
    '<path d="M35 74q21-11 36-7M50 70q12-10 9-30 10 11 10 29M54 53h9m-5 6h7m-7-13h3M68 70l-8-32m-8 28h13m-3 5h18m40 3V63h3V54h2V41h2V29h2V19h2V6m0 13v17h2v9h2v15h3v7h4v7m-15-19v19m4-31v31m3-14v14M83 74h19m2 0h10m31 0h6m23-2V48l14-15 9 16v23m-18 0V47l9-13v38m-4 0V43m9 8v21m-19-21h23M220 73V36l6-9 6 9v37m-7-36v34m4-34v34M241 68h14"/>'+
    '<g stroke-width=".72" opacity=".72">'+windows+water+'</g><path class="star" d="M87 22v6m-3-3h6m49-11v4m-2-2h4m65 8v4m-2-2h4"/></svg>'
}

const MONTHS=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
const esc=s=>String(s??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'",'&#39;');
const num=v=>v==null?'—':Number(v).toLocaleString('ru-RU',{maximumFractionDigits:2}).replace(/\s/g,'\u00a0');
const money=v=>v==null?'Цена не указана':num(v)+'\u00a0AED';
const suffix=(n,s)=>s.split('/')[n%1?1:n%100>=11&&n%100<=14?2:n%10===1?0:n%10>=2&&n%10<=4?1:2];
const count=(n,s)=>num(n)+' '+suffix(n,s);
const scans=n=>count(n,'скан/скана/сканов');
const BOX='коробка/коробки/коробок', BOT='бутылка/бутылки/бутылок';
// Чем меряем итог: одни коробки — «коробки», одни бутылки — «бутылки», вперемешку — «ед.».
const unitWord=(n,list)=>list.some(r=>r.box)?list.every(r=>r.box)?suffix(n,BOX):'ед.':suffix(n,BOT);
const qty=(n,list)=>num(n)+' '+unitWord(n,list);
const sum=(rows,f)=>rows.reduce((v,r)=>v+(f(r)||0),0);
// Календарный день по Дубаю (UTC+4): ревизию подписывают днём, когда её начали.
const calIso=off=>new Date(Date.now()+4*3600e3-(off||0)*864e5).toISOString().slice(0,10);
const isoDay=d=>{d=String(d||'').slice(0,10);return /^\d{4}-\d\d-\d\d$/.test(d)?d:''};
function dateText(d,year){
  d=isoDay(d);if(!d)return '';
  const y=+d.slice(0,4);
  return (+d.slice(8,10))+' '+MONTHS[+d.slice(5,7)-1]+(year||y!==+calIso(0).slice(0,4)?' '+y:'');
}
const dayWord=d=>{d=isoDay(d);return !d?'':d===calIso(0)?'Сегодня':d===calIso(1)?'Вчера':dateText(d)};
const lower=s=>s?s[0].toLowerCase()+s.slice(1):s;
function duration(m){
  m=Math.max(0,Math.round(m||0));
  if(m<60)return m+' мин';
  const h=Math.floor(m/60),r=m%60;
  return r?h+' ч '+r+' мин':h+' ч';
}

/* ── данные сервера → данные страницы ────────────────────────────────────────
   Числа листа — штатным расчётом по строкам: недостача только по своим кодовым
   бутылкам, бутылка с кодом другого района — всегда излишек и нехватку своих не
   закрывает. «Не хватает» у строки — серверная разница (в ней учтено ушедшее,
   пока позицию считали). Количества — в единицах склада, как их отдаёт сервер:
   у пива коробки, полкоробки — 0,5; на фасовку здесь ничего не делится. */
function rowVM(r,j){
  const coded=r.coded!=null?r.coded:Math.max(0,(r.expected||0)-(r.noqr||0));
  const other=r.other||0,d=coded-((r.actual||0)-other);
  return {j,id:String(r.id??''),no:r.no||'',name:r.name||'',box:r.unit>1,
    expected:r.expected||0,coded,actual:r.actual||0,bare:r.noqr||0,sold:r.zero||0,
    lack:d>0?d:0,need:r.diff>0?r.diff:0,other,own:d<0?-d:0,extra:(d<0?-d:0)+other,
    from:other?'Числилась за '+(r.other_from||'другим районом'):'',missing:Array.isArray(r.missing)?r.missing:[]};
}
function sessionsVM(list,rows,o){
  const by={};(rows||[]).forEach(r=>{by[r.id]=r});
  return (list||[]).filter(x=>x&&x.n>0).map(x=>{
    const a=o.hm(x.from),b=o.hm(x.to);
    const min=x.from&&x.to?Math.floor((new Date(x.to)-new Date(x.from))/60000):0;
    return {id:String(x.id??''),n:x.no,total:x.n,risk:x.odd||0,
      sub:[a===b?a:a+' – '+b,min>0?min+' мин':'',x.by_name||''].filter(Boolean).join(' · '),
      groups:(x.items||[]).map(i=>{
        const r=by[i.id];
        return {id:String(i.id??''),name:i.name||(r&&r.name)||String(i.id??''),box:!!(r&&r.box),n:i.qty||0,
          origin:i.home_code!=null?'Числилась за '+(i.home_code||'другим районом'):''};
      })};
  });
}
function sheetVM(sh,o){
  o=o||{};
  const star=!!o.star,a=sh.audit||{},st=a.state||'idle';
  const idle=st==='idle',live=st==='running',done=st==='pending'||st==='closed';
  const rows=(sh.rows||[]).slice().sort((x,y)=>(x.no||999)-(y.no||999)).map(rowVM);
  const lack=rows.filter(r=>r.lack),over=rows.filter(r=>r.extra),bare=rows.filter(r=>r.bare);
  const missing=sum(lack,r=>r.lack),surplus=sum(over,r=>r.extra),noqr=sum(bare,r=>r.bare);
  const expected=sum(rows,r=>r.expected),actual=sum(rows,r=>r.actual),coded=sum(rows,r=>r.coded);
  const totals=sh.totals||{};
  // Сумма недостачи — только старшему и только когда она есть: без цены в прайсе
  // сервер отдаёт ноль, и «0 AED» про пропавшую бутылку было бы неправдой.
  const amount=!star?null:missing>0?(totals.short_aed>0?totals.short_aed:null):0;
  const pending=star&&st==='pending';
  const status=idle?'Не начата':live?'Идёт':star?(pending?'Ждёт решения':'Закрыта'):(st==='closed'?'Проверена':'Завершена');
  const tone=idle?'dim':live?'gold':pending?'red':'green';
  const other=a.date&&a.date!==calIso(0)?lower(dayWord(a.date)):'';
  const at=iso=>iso?o.hm(iso):'';
  const stamp=[other,at(st==='closed'?a.closed_at:a.finished_at)].filter(Boolean).join(' ');
  const sub=live?['Идёт с '+at(a.started_at),other?'за '+other:(a.started_by||'')].filter(Boolean).join(' · ')
    :done?(pending?[status,other].filter(Boolean).join(' · '):[status,stamp].filter(Boolean).join(' · ')):status;
  const counts=(sh.scan&&sh.scan.total)||0;
  return {a:{code:sh.district_code||'',name:sh.district_name||'',district:sh.district||'',day:sh.day||'',
            date:a.date||isoDay(sh.day),self:!star,who:a.started_by||''},
    star,state:st,idle,live,done,pending,status,tone,sub,rows,lack,over,bare,missing,surplus,noqr,expected,actual,coded,
    amount,counts,alien:a.alien||0,hasCodes:!!sh.coded,canNew:!!o.canNew,
    different:!!(missing||surplus||a.alien),
    sessions:sessionsVM(sh.sessions,rows,o)};
}
// Излишек позиции: бутылка с чужого района — своей строкой (чья и в каком подходе её
// сняли), свои лишние — строкой с причиной. До 16 ноя 2026 чужая бутылка закрывала
// дыру от своей, и в излишке их бывало меньше, чем чужих кодов, — такую не делим.
function overParts(l,rep){
  const from=kind=>{
    const m=new Map();
    (l.codes||[]).filter(c=>c.verdict===kind&&(kind==='other'||(c.home?c.home!==rep.district:!!c.home_code&&c.home_code!==rep.district_code))).forEach(c=>{
      const d=c.home_code||'другим районом',h=m.get(d)||{n:0,ses:new Set()};
      h.n+=c.qty||1;if(c.ses)h.ses.add(c.ses);m.set(d,h);
    });
    return [...m].sort((x,y)=>x[0]<y[0]?-1:1).map(([d,h])=>({n:h.n,home:d,
      text:'Числилась за '+d+(h.ses.size?' · '+(h.ses.size>1?'подходы':'подход')+' '+[...h.ses].sort((x,y)=>x-y).join(', '):'')}));
  };
  const homes=from('other'),foreign=homes.reduce((s,h)=>s+h.n,0),split=foreign<=(l.qty||0);
  const parts=!foreign?[]:split?homes.map(h=>[h.n,[h.text]])
    :[[l.qty||0,['Числилась за '+homes.map(h=>h.home).join(', ')+' · '+num(foreign)]]];
  const bits=[];
  if(l.written)bits.push('Была списана'+(l.written>1?' · '+l.written:''),...from('written').map(h=>h.text));
  if(l.sold)bits.push('Ушла с заказом'+(l.sold>1?' · '+l.sold:''));
  if(l.back)bits.push('Не найдена'+(l.back_date?' '+lower(dayWord(l.back_date)):'')+(l.back>1?' · '+l.back:''));
  const own=split?(l.qty||0)-foreign:0;
  if(own>0||!parts.length)parts.push([own,bits]);
  else parts[parts.length-1][1].push(...bits);
  return parts.map(([n,b])=>({id:String(l.id??''),name:l.name||'',box:l.unit>1,extra:n,why:b.join(' · ')}));
}
function reportVM(rep,o){
  o=o||{};
  const star=!!o.star,a=rep.audit||{},totals=rep.totals||{},closed=a.state==='closed';
  const self=!star||!!rep.driver;
  // У старшего недостача и излишек — разделами с решением, у водителя — списками строк.
  const block=v=>Array.isArray(v)?(v.length?{lines:v}:null):(v||null);
  const sb=block(a.short),ob=block(a.over);
  const lack=(sb?sb.lines||[]:[]).map(l=>({id:String(l.id??''),name:l.name||'',box:l.unit>1,lack:l.qty||0,sum:(l.due||l.loss)||null}));
  const over=[];
  (ob?ob.lines||[]:[]).forEach(l=>overParts(l,rep).forEach(p=>over.push(p)));
  const missing=sb?(sb.qty!=null?sb.qty:sum(lack,x=>x.lack)):0;
  const surplus=ob?(ob.qty!=null?ob.qty:sum(ob.lines||[],l=>l.qty)):0;
  const al=rep.alien||null;
  const codes=((al&&al.codes)||a.alien_codes||[]).map(c=>({code:String(c.code??''),done:!!c.done,name:c.name||'',home:c.home_code||''}));
  const unknown=codes.filter(c=>!c.done);
  const shortDone=!!(sb&&sb.resolved_at),overDone=!!(ob&&ob.resolved_at);
  const pending=!self&&!!((sb&&!shortDone)||(ob&&!overDone)||unknown.length);
  const status=self?(closed?'Проверена':'Завершена'):(closed?'Закрыта':'Ждёт решения');
  const stamp=o.hm(closed?a.closed_at:a.finished_at);
  const code=rep.district_code||'';
  let shortText='',overText='';
  if(shortDone){
    const people=Array.isArray(sb.split)&&sb.split.length>1
      ?sb.split.map(p=>(p.who||p.name||'')+' '+num(p.amount||0)).join(', '):(sb.who||'');
    shortText=sb.blame?'Удержано '+money(sb.amount||0)+(people?' · '+people:''):'Без виновного · за счёт компании';
  }
  if(overDone)overText='Внесено на '+code+((ob.moved||ob.restored)?' · перевезено '+num(ob.moved||0)+' · возвращено '+num(ob.restored||0):'');
  const date=a.date||isoDay(rep.day);
  return {a:{code,name:rep.district_name||'',district:rep.district||'',day:rep.day||'',date,self,checked:closed,
            who:a.finished_by||'',comment:a.note||'',byDriver:self||a.finished_kind==='driver'},
    star,closed,status,stamp,pending,
    sub:(self?'Саморевизия':'Отчёт')+' · '+status+(self||closed?(stamp?' '+stamp:''):''),
    positions:totals.positions||0,counts:totals.scan_qty||0,
    missing,surplus,amount:star&&sb?(sb.aed>0?sb.aed:null):null,lack,over,codes,unknown,
    alienDone:(al&&al.done)||codes.length-unknown.length,
    different:!!(sb||ob||codes.length),shortDone,overDone,shortText,overText,
    blame:!!(sb&&sb.blame),exit:o.exit||null,
    sessions:sessionsVM(rep.sessions,(rep.rows||[]).map(rowVM),o)};
}
function auditRowVM(a,i){
  const pend=a.state==='pending',short=+a.short_qty||0,over=+a.over_qty||0;
  // alien — сколько кодов вне реестра осталось в ревизии; alien_open сервер отдаёт
  // признаком (ревизия ждёт решения и такие коды есть), а не числом.
  const alien=+a.alien||0,open=a.alien_open?alien||1:0;
  const parts=[];
  if(short)parts.push('Недостача '+(a.short_aed>0?money(a.short_aed):num(short)));
  if(over)parts.push('Излишки '+num(over));
  if(open)parts.push('Неизвестные QR · '+open);
  else if(alien)parts.push('Внесено в реестр · '+alien);
  const dec=[];
  if(!pend){
    if(short&&a.short_resolved)dec.push(a.short_blame&&a.short_who
      ?'Удержано '+(a.short_amount?money(a.short_amount)+' · ':'')+a.short_who:'Без виновного · за счёт компании');
    if(over&&a.over_resolved)dec.push('Внесено на '+(a.district_code||'район')+' · перевезено '+num(a.over_moved||0)+' · возвращено '+num(a.over_restored||0));
  }
  const different=!!(short||over||alien),date=a.date||isoDay(a.day);
  return {i,district:a.district,day:a.day,date,pending:pend,different,
    top:[dayWord(date),a.finished_by||a.started_by||'',a.minutes!=null?duration(a.minutes):''].filter(Boolean).join(' · '),
    outcome:parts.join(' · ')||'Всё сошлось',tone:pend?'red':different?'gold':'green',
    detail:pend?'Ждёт решения':dec.join(' · '),scans:scans(a.scan_qty||0)};
}
// История: суммы сводки — за 30 дней, а если в них пусто, за всё, что пришло.
// «Сошлось» — ни недостачи, ни излишка, ни кода вне реестра.
function historyVM(audits,districts){
  const list=audits||[],since=calIso(30);
  let src=list.filter(a=>(a.date||isoDay(a.day))>=since),period='За 30 дней';
  if(!src.length){src=list;period='За всё время'}
  const rows=list.map(auditRowVM),n=list.length;
  const first=n?list.reduce((m,a)=>{const d=a.date||isoDay(a.day);return !m||d<m?d:m},''):'';
  return {n,sub:n?'С '+dateText(first):'За 30 дней',period,
    summary:{n:src.length,amount:sum(src,a=>a.short_aed),clean:src.filter(a=>!(+a.short_qty)&&!(+a.over_qty)&&!(+a.alien)).length},
    groups:[...(districts||[])].sort((x,y)=>String(x.code||'').localeCompare(String(y.code||'')))
      .map(d=>({id:d.id,code:d.code||'',name:d.name||'',rows:rows.filter(r=>r.district===d.id)}))};
}
// Выбор района. Состояние и результат — разные вещи: у закрытой ревизии отдельно
// написано, чем она кончилась, у не начатой — сколько бутылок без QR. Чего сервер
// не сказал (история, остаток без QR не загрузились), того на экране нет.
function areasVM(status,reg,audits){
  const bare=reg&&reg.unscanned?reg.unscanned:null,by={};
  if(audits)audits.forEach(a=>{(by[a.district]=by[a.district]||[]).push(a)});
  return {date:dateText(calIso(0),true),list:((status&&status.districts)||[]).map(d=>{
    const s=d.audit||'idle',idle=s==='idle',live=s==='running',pend=s==='pending';
    const last=audits?(by[d.id]||[])[0]:null;
    let detail='',tone='';
    if(idle){const n=bare?bare[d.id]:0;if(n>0){detail='Без QR · '+num(n);tone='gold'}}
    else if(s==='closed'){
      if(d.short_aed>0){detail='Недостача '+money(d.short_aed);tone='red'}
      else if(d.short_qty>0){detail='Недостача '+num(d.short_qty);tone='red'}
      else if(last&&last.state==='closed'){
        if(+last.over_qty>0){detail='Излишки '+num(last.over_qty);tone='gold'}
        else if(!(+last.alien)){detail='Всё сошлось';tone='dim'}
      }
    }
    const o=d.audit_open;
    return {id:d.id,code:d.code||'',name:d.name||'',state:s,
      status:idle?'Не начата':live?'Идёт':pend?'Ждёт решения':'Закрыта',
      tone:idle?'dim':live?'gold':pend?'red':'green',ico:idle?'clock':live?'scan':pend?'info':'circle',
      detail,detailTone:tone,hist:audits?(by[d.id]||[]).length:null,
      old:o?{day:o.day,label:'Не завершена '+lower(dayWord(o.date||o.day)),scans:scans(o.scans||0)}:null};
  })};
}
// Что известно о бутылке: статус, позиция, район, метка, код и события — свежие сверху.
function bottleVM(doc,o){
  o=o||{};
  const d=doc||{},word={active:'Числится на складе',written:'Списана',sold:'Ушла с заказом',deleted:'Убрана из реестра'};
  return {title:d.label||d.code||o.code||'',name:d.product_name||o.name||'',id:d.product_id||o.pid||'',box:!!o.box,
    status:doc?(word[d.status||'active']||''):'Нет в реестре',
    pairs:[['Позиция',d.product_name||o.name||''],['Район',o.place?o.place(d.district):(d.district||'')],
           ['Метка',d.label||''],['Код',d.code||o.code||'']].filter(p=>p[1]),
    events:(d.story||[]).slice().reverse().map(e=>({when:o.when?o.when(e.at):dayWord(e.at),
      what:e.what?e.what[0].toUpperCase()+e.what.slice(1):'',
      more:[e.who||'',o.place&&e.where?o.place(e.where):(e.where||'')].filter(Boolean).join(' · ')}))};
}

/* ── форма удержания (пакет, deduction.js) ───────────────────────────────────
   Родитель отвечает за открытие, сохранение и возврат в отчёт. Список людей —
   тот, что отдаёт сервер (crew); своих имён у формы нет. Человека различаем по
   имени из этого списка — тем же ключом, каким удержание записывает сервер. */
function mountDeduction(el,{area,amount,quantity,cancel,submit,crew}){
  const source=crew||{districts:[],seniors:[]};
  const nameOf=v=>String(typeof v==='string'?v:v?.name||'').trim();
  const safeName=v=>v&&!/^\d+$/.test(v);
  const groups=(source.districts||[]).map(d=>({
    code:d.code,name:d.name,members:[nameOf(d.operator),...(d.drivers||[]).map(nameOf)].filter(safeName)
  })).sort((a,b)=>Number(b.code===area)-Number(a.code===area));
  const seniors=(source.seniors||[]).map(nameOf).filter(safeName);
  if(seniors.length)groups.push({code:'',name:'Старшие',members:seniors});
  const staff=new Set([...(source.districts||[]).map(d=>nameOf(d.operator)),...seniors]);
  const enc=esc;
  const fmt=n=>n.toLocaleString('ru-RU');
  const parse=str=>{
    const digits=String(str).trim().replace(/[\s\u202F\u00A0]/g,'');
    return /^\d{1,12}$/.test(digits)?Number(digits):0;
  };
  const price=parse(amount??'');
  const icons={
    staff:'M3 14v-3a9 9 0 0 1 18 0v3M5 12h2v7H5a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2Zm14 0h-2v7h2a2 2 0 0 0 2-2v-3a2 2 0 0 0-2-2Zm0 7c0 2-2 3-6 3',
    car:'m4 10 2-5h12l2 5m-16 0h16l2 3v5H2v-5l2-3ZM5 18v2m14-2v2M6 14h1m10 0h1',
    down:'m6 9 6 6 6-6',tick:'m4 12 5 5 11-11',remove:'M6 6l12 12M6 18 18 6',
    edit:'m14 5 5 5M5 15 17 3a2 2 0 0 1 3 0l1 1a2 2 0 0 1 0 3L9 19l-6 2Z'
  };
  const icon=key=>'<svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="'+icons[key]+'"/></svg>';
  const groupName=g=>(g.code?'<b>'+enc(g.code)+'</b> ':'')+enc(g.name);
  const selected=new Map();
  let group=0,busy=false,expanded=false;
  const form=document.createElement('section');
  form.className='rv-hold';
  form.setAttribute('aria-label','Удержание за недостачу');
  // data-kb-own: у формы свои кнопки прямо над клавиатурой, плавающая «Готово» их закрыла бы.
  form.innerHTML=`
    <div class="dh-body">
      <label class="dh-card dh-amount">
        <span class="dh-top"><strong>Сумма удержания</strong>${icon('edit')}</span>
        <span class="dh-total"><input type="text" inputmode="numeric" autocomplete="off" maxlength="15" data-kb-own aria-label="Сумма удержания в AED" placeholder="0" value="${price||''}"><b>AED</b></span>
        <span class="dh-tip">${enc(quantity)} · ${price?'по прайсу '+fmt(price)+' AED':'цены в прайсе нет'}</span>
      </label>
      <section class="dh-card dh-people">
        <div class="dh-top"><strong>С кого</strong><small></small></div>
        <button type="button" class="dh-group" data-dh="groups" aria-expanded="false"></button>
        <div class="dh-options" hidden></div>
        <div class="dh-members"></div>
      </section>
      <section class="dh-card dh-parts" hidden>
        <div class="dh-top"><strong>Доли</strong><button type="button" class="dh-equal" data-dh="equal">Поровну</button></div>
        <div class="dh-lines"></div>
      </section>
      <label class="dh-card dh-note"><span class="dh-top"><strong>Комментарий</strong><small>Необязательно</small></span>
        <input type="text" autocomplete="off" maxlength="120" data-kb-own aria-label="Комментарий" placeholder="Чья смена" enterkeyhint="done">
      </label>
    </div>
    <div class="dh-footer">
      <div class="dh-feedback" role="status" aria-live="polite" hidden></div>
      <div class="dh-buttons"><button type="button" data-dh="cancel">Отмена</button><button type="button" class="dh-submit" data-dh="submit" disabled>Удержать</button></div>
    </div>`;
  el.replaceChildren(form);
  const q=selector=>form.querySelector(selector);
  const total=q('.dh-total input'),submitButton=q('.dh-submit'),body=q('.dh-body');
  const chooser=q('.dh-group'),options=q('.dh-options'),members=q('.dh-members');
  const parts=q('.dh-parts'),lines=q('.dh-lines'),status=q('.dh-feedback');
  function paintGroup(){
    const g=groups[group];
    chooser.hidden=!g;
    chooser.setAttribute('aria-expanded',String(expanded));
    options.hidden=!expanded;
    chooser.innerHTML=g?'<span>'+groupName(g)+'</span>'+icon('down'):'';
    options.innerHTML=expanded?groups.map((v,k)=>`<button data-dh="district" type="button" data-index="${k}" aria-pressed="${k===group}"><span>${groupName(v)}</span>${k===group?icon('tick'):''}</button>`).join(''):'';
    members.hidden=expanded;
    members.innerHTML=g?.members.length?[...new Set(g.members)].map(n=>{
      const on=selected.has(n);
      return `<button data-dh="person" type="button" data-person="${enc(n)}" aria-pressed="${on}">${icon(on?'tick':staff.has(n)?'staff':'car')}${enc(n)}</button>`;
    }).join(''):'<small>'+(g?'Никого нет':'Список смены пуст')+'</small>';
  }
  function distribute(){
    const value=parse(total.value),size=selected.size;
    if(!size)return;
    const base=Math.floor(value/size);
    let first=true;
    for(const n of selected.keys()){
      selected.set(n,base+(first?value%size:0));
      first=false;
    }
  }
  function validate(){
    const sum=parse(total.value),count=selected.size;
    const values=Array.from(selected.values()),used=values.reduce((a,b)=>a+b,0);
    const diff=sum-used;
    const ready=count>0&&sum>0&&diff===0&&values.every(v=>v>0);
    submitButton.disabled=busy||!ready;
    total.setAttribute('aria-invalid',String(!!total.value&&!sum));
    const feedback=(!sum&&(count>0||total.value))?'Укажите сумму в целых AED'
      :count<2?'':values.some(v=>!v)?'Доля каждого — от 1 AED'
      :diff>0?'Осталось распределить '+fmt(diff)+' AED':diff<0?'Лишние '+fmt(-diff)+' AED'
      :'Сходится · '+fmt(used)+' из '+fmt(sum)+' AED';
    status.hidden=!feedback;
    status.classList.toggle('dh-ok',ready);
    status.textContent=feedback;
    return ready;
  }
  function paintParts(){
    const count=selected.size;
    q('.dh-people .dh-top small').textContent=count?'Выбрано · '+count:'Можно нескольких';
    parts.hidden=count<2;
    lines.innerHTML=count<2?'':Array.from(selected,([name,part])=>`
      <div class="dh-line"><span>${enc(name)}</span>
        <label><input type="text" autocomplete="off" maxlength="15" inputmode="numeric" placeholder="0" data-kb-own data-share="${enc(name)}" aria-label="Доля в AED · ${enc(name)}" value="${part||''}"><small>AED</small></label>
        <button data-dh="person" type="button" data-person="${enc(name)}" aria-label="Убрать из удержания · ${enc(name)}">${icon('remove')}</button>
      </div>`).join('');
    const single=Array.from(selected.keys())[0];
    const hasHidden=count===1&&!(groups[group]?.members||[]).includes(single);
    const older=q('.dh-picked');
    if(older)older.remove();
    if(hasHidden){
      q('.dh-people').insertAdjacentHTML('beforeend',`<button class="dh-picked" data-dh="person" type="button" data-person="${enc(single)}" aria-label="Убрать из удержания · ${enc(single)}">${enc(single)}${icon('remove')}</button>`);
    }
    validate();
  }
  function fit(){
    if(!form.isConnected)return;
    const active=form.ownerDocument.activeElement;
    const editing=active?.tagName==='INPUT'&&form.contains(active);
    const vp=window.visualViewport;
    const overflow=editing&&vp?Math.max(0,form.getBoundingClientRect().bottom-vp.offsetTop-vp.height):0;
    form.style.setProperty('--dh-kb',Math.min(overflow,Math.max(0,form.clientHeight-165))+'px');
    if(!editing)return;
    const field=active.getBoundingClientRect(),rect=body.getBoundingClientRect();
    if(field.bottom>rect.bottom-14)body.scrollTop+=field.bottom-rect.bottom+14;
    else if(field.top<rect.top+14)body.scrollTop+=field.top-rect.top-14;
  }
  const vp=window.visualViewport;
  function stopFit(){
    vp?.removeEventListener('resize',fit);
    vp?.removeEventListener('scroll',fit);
    form.style.removeProperty('--dh-kb');
  }
  form.addEventListener('focusin',e=>{
    if(e.target.tagName!=='INPUT')return;
    if(e.target.inputMode==='numeric')e.target.select();
    vp?.addEventListener('resize',fit);
    vp?.addEventListener('scroll',fit);
    requestAnimationFrame(fit);
  });
  form.addEventListener('focusout',stopFit);
  form.addEventListener('keydown',e=>{
    if(e.key==='Enter'&&e.target.tagName==='INPUT'){e.preventDefault();e.target.blur()}
    if(e.key==='Escape'&&expanded){e.preventDefault();e.stopPropagation();expanded=false;paintGroup();chooser.focus()}
  });
  form.addEventListener('input',e=>{
    const f=e.target;
    if(f===total){distribute();paintParts()}
    else if(f.hasAttribute('data-share')){selected.set(f.dataset.share,parse(f.value));validate()}
    requestAnimationFrame(fit);
  });
  form.addEventListener('click',async e=>{
    const b=e.target.closest('[data-dh]');
    if(!b||busy||b.disabled)return;
    e.stopPropagation();
    const action=b.dataset.dh;
    if(action==='cancel'){stopFit();cancel();return}
    if(action==='submit'){
      if(!validate())return;
      busy=true;
      submitButton.disabled=true;
      submitButton.textContent='Сохранение…';
      stopFit();
      const payload={amount:parse(total.value),split:Array.from(selected,([name,amount])=>({name,amount})),note:q('.dh-note input').value.trim()};
      try{await submit(payload)}
      catch{
        busy=false;
        submitButton.textContent='Удержать';
        validate();
        status.hidden=false;
        status.classList.remove('dh-ok');
        status.textContent='Не удалось сохранить';
      }
      return;
    }
    if(action==='equal'){distribute();paintParts();return}
    if(action==='groups'){expanded=!expanded;paintGroup();return}
    if(action==='district'){group=Number(b.dataset.index);expanded=false;paintGroup();paintParts();chooser.focus({preventScroll:true});return}
    if(action==='person'){
      const n=b.dataset.person;
      if(selected.has(n))selected.delete(n);else selected.set(n,0);
      distribute();
      paintGroup();
      paintParts();
      if(e.detail===0)(Array.from(members.querySelectorAll('button')).find(btn=>btn.dataset.person===n)||chooser).focus({preventScroll:true});
    }
  });
  paintGroup();
  paintParts();
  return stopFit;
}

const brokenPhotos=new Set();           // у позиции нет снимка — второй раз его не просим

/* ── экран ────────────────────────────────────────────────────────────────── */
function create(o){
  const star=o.role==='star',host=o.host;
  const hm=o.hm||(()=>'');
  const photo=o.photo||(id=>'/products/'+encodeURIComponent(id)+'.webp');
  host.innerHTML='<div id="rv-ambar" lang="ru" data-role="'+(star?'star':'driver')+'"><div class="rv-body"></div>'
    +'<div class="rv-toast" role="status" aria-live="polite" hidden></div><div class="rv-overlay" hidden></div></div>';
  const root=host.firstElementChild,$=s=>root.querySelector(s);
  const screen=$('.rv-body'),overlay=$('.rv-overlay');
  let trail=[],page={p:'blank'},generation=0,toastId,freshId,cleanup=null,answer=null,lastFocus=null;
  let activeError=false,acting=false,bar=false;
  const motion=()=>!matchMedia('(prefers-reduced-motion: reduce)').matches;
  const hap=k=>{try{o.haptic&&o.haptic(k)}catch(e){}};

  // ── детали разметки (пакет, pages.js) ──
  const btn=(a,body,c='',label='',more='')=>`<button type="button" class="${c}" data-go="${a}" ${label?'aria-label="'+esc(label)+'"':''} ${more}>${body}</button>`;
  const ico=(a,k,label,c='')=>btn(a,icon(k,20),'ib '+c,label);
  const tag=(s,c='')=>`<span class="${c}">${s}</span>`;
  const small=(s,c='')=>`<small class="${c}">${s}</small>`;
  const fig=(s,c='')=>`<b class="digits ${c}">${s}</b>`;
  const panel=(s,c='')=>`<div class="panel ${c}">${s}</div>`;
  const pair=(n,v)=>`<div class="pair">${small(n)}<strong>${v}</strong></div>`;
  const text=(n,u='')=>`<div class="grow"><strong>${n}</strong>${u?small(u):''}</div>`;
  const chev=icon('right',16,'dim');
  const areaCode=c=>tag(esc(c),'area-code');
  const full=a=>esc([a.code,a.name].filter(Boolean).join(' · '));
  const pic=r=>tag(r&&r.id&&!brokenPhotos.has(r.id)
    ?`<img src="${esc(photo(r.id))}" alt="" loading="lazy" decoding="async" data-pid="${esc(r.id)}"${r.box?' data-box="1"':''}>`
    :icon(r&&r.box?'box':'bottle',22),'pic');
  const item=(k,title,sub,action,cl='',last=chev)=>btn(action,tag(icon(k,18),'glyph')+text(title,sub)+last,'entry '+cl);
  const footer=(s,c='')=>`<div class="rvfoot ${c}">${s}</div>`;
  const act=(a,n,k='',c='major',off=false)=>btn(a,(k?icon(k):'')+n,'act '+c,'',off?'disabled':'');
  const main=(s,c='')=>`<div class="scroll ${c}">${s}</div>`;
  const rowhead=(title,n='',cl='')=>`<div class="rowhead"><strong>${title}</strong>${tag(n,cl)}</div>`;
  const notice=(title,body,k='info')=>`<div class="notice">${icon(k,18)}${text(title,body)}</div>`;
  const hero=(name,subtitle)=>`<div class="art">${panorama()}<div>${name}${small(subtitle)}</div></div>`;
  const boxWord=n=>' '+suffix(n,BOX);
  function header(title,sub='',end='',sw=false,back=true){
    const body=`<h2>${title}${sw?icon('down',16,'gold'):''}</h2>${sub?small(sub):''}`;
    return `<header>${back?ico('back','left','Назад'):''}${sw?btn('picker',body,'grow','Сменить район'):tag(body,'grow')}${end}</header>`;
  }
  function empty(title,sub,k,actions=''){
    return `<div class="void"><div class="seal">${icon(k,29)}</div><h3>${title}</h3>${sub?small(sub):''}${actions}</div>`;
  }
  function badge(d){
    const state=tag(icon(d.ico,15)+d.status,'flag '+d.tone);
    return tag(state+(d.detail?tag(d.detail,d.detailTone+' additional'):''),'stateline');
  }
  function areaList(vm){
    const n=vm.list.length;
    return header('Ревизия','Склад',btn('history',icon('history',17)+'История','subbtn'))+
      main(`<div class="districts panel">${hero('Выбор района',esc(vm.date))}
      <div class="districtlist"${n===5?'':` style="grid-template-rows:repeat(${n||1},minmax(78px,1fr))"`}>${vm.list.map((d,i)=>
        `<div class="district appear" style="--i:${i}"><div class="area-main">
         ${btn('sheet.'+i,areaCode(d.code)+tag(tag(esc(d.name)+chev,'area-title')+badge(d),'grow'),'choose','Открыть '+d.code+' · '+d.name+', '+d.status+(d.detail?', '+d.detail:''))}
         ${btn('history.'+i,icon('history',18)+fig(d.hist?num(d.hist):'—'),'archive','История '+d.code+(d.hist!=null?' · '+d.hist:''))}
         </div>${d.old?btn('old.'+i,icon('undo',16)+tag(esc(d.old.label),'grow')+tag(d.old.scans,'gold')+chev,'yesterday'):''}</div>`).join('')}</div></div>`,'areascroll');
  }
  function segment(items,active){
    return `<div class="rvseg" style="--at:${active}"><i></i>${items.map((it,i)=>btn('tab.'+i,it,'','',`aria-pressed="${active===i}"`)).join('')}</div>`;
  }
  // Круг «по QR»: сколько из видимого камере уже учтено. Ограничен сотней, сами
  // числа остаются как есть; полный круг не значит, что всё сошлось.
  function gauge(t){
    const ratio=t.idle?0:t.coded?Math.min(1,t.actual/t.coded):t.actual?1:0;
    return `<div class="gauge" aria-label="Учтено ${num(t.actual)} из ${num(t.coded)} с QR"><svg viewBox="0 0 100 100" width="86" height="86" aria-hidden="true">${Array.from({length:56},(_,k)=>`<path d="M50 4v6" stroke-width="2.4" stroke-linecap="round" transform="rotate(${k*360/56} 50 50)" stroke="${k<Math.round(56*ratio)?'currentColor':'#504456'}"/>`).join('')}</svg>${tag(fig(t.coded||t.actual?Math.round(ratio*100)+'%':'—')+small('по QR'),'ringval')}</div>`;
  }
  function sheetStats(t){
    const {idle,missing,surplus,noqr,coded,actual,expected,amount,lack,over,bare}=t;
    function metric(title,n,key,color,sub){
      const can=n>0&&(key!=='bare'||star);
      const content=tag(title+(can?icon(key==='bare'?'right':'down',13):''),'meta-name')+fig(num(n),n==null?'dim':n>0?color:'')+small(sub||'\u00a0');
      return can?btn('filter.'+key,content,'metric '+(page.filter===key?'filteron':''),'',`aria-pressed="${page.filter===key}"`):tag(content,'metric');
    }
    return panel(`<div class="cover"><div class="grow">${tag('Учтено / На складе','label')}<div>${fig(num(actual),'big gold')} ${fig('/ '+num(expected),'denom')}</div>${small('С QR · '+qty(coded,t.rows.filter(r=>r.coded)))}</div>${gauge(t)}</div><div class="metrics">
     ${metric('Недостача',idle?null:missing,'lack','red',idle?'':star&&amount!=null?money(amount):unitWord(missing,lack))}
     ${metric('Излишки',idle?null:surplus,'over','gold',idle?'':unitWord(surplus,over))}
     ${metric('Без QR',noqr,'bare','gold',unitWord(noqr,bare))}</div>`,'overview');
  }
  function sheetHeader(t){
    return header(full(t.a),esc(t.sub),t.live?ico('cancel','menu','Действия ревизии'):star?ico('hist','history','История района'):'',star);
  }
  const liveRows=t=>t.rows.filter(r=>r.expected||r.actual);
  const filtered=(rows,f)=>rows.filter(r=>f==='lack'?(r.lack||r.need):r.extra);
  function sheet(t){
    const {idle,done,live,counts}=t;
    if(!star&&idle&&!t.hasCodes)return sheetHeader(t)+empty('Считать нечего','В районе нет бутылок с QR‑кодом','qr');
    const rows=liveRows(t),ss=t.sessions,tab=counts?page.tab||0:0;
    const shown=page.filter?filtered(rows,page.filter).length:page.more&&!tab?t.rows.length:rows.length;
    // «Завершить» не даём, пока под камерой не было ни одной своей бутылки, а считать есть что.
    const blank=!t.actual&&t.coded>0;
    const footerButtons=idle?(t.hasCodes?act('start','Начать ревизию','scan'):act('qr','Внести QR-коды','qr')):
      live?act('finish','Завершить','','minor',!counts||blank)+act('scan','Продолжить','scan'):
      act('reopen','Возобновить','reset','minor')+(t.canNew?act('new','Новая ревизия','plus'):'');
    return sheetHeader(t)+`<div class="sheet-top">${sheetStats(t)}
      ${done?btn('report',icon('doc')+tag(t.pending?'Отчёт и решения':'Открыть отчёт','grow')+tag(t.different?'Расхождения':'Всё сошлось',t.pending?'red':'dim')+chev,'reportlink'):''}
      ${counts?segment([(page.search?'Поиск':'Позиции '+fig(shown)),'Подходы '+fig(ss.length)],tab):''}</div>`+
      main(tab?approaches(t,ss):positions(t,rows),'inner')+footer(footerButtons);
  }
  // Строка позиции. Причины стоят все сразу: у одной позиции бывает и нехватка
  // своей бутылки, и найденная чужая — при равном счёте тоже, и зелёной такая не станет.
  function position(t,r){
    const warn=[];
    if(r.bare)warn.push(tag('Без QR · '+num(r.bare),'gold'));
    if(r.sold)warn.push(tag('Продано сверх остатка · '+num(r.sold),'red'));
    if(!t.idle&&r.other)warn.push(tag(esc(r.from)+' · '+num(r.other),'gold'));
    if(!t.idle&&r.own)warn.push(tag('Излишек · '+num(r.own),'gold'));
    if(!t.idle&&r.need)warn.push(tag('Не хватает · '+num(r.need),'red'));
    const find=!t.idle&&r.need>0&&r.missing.length>0;
    const color=t.idle||!r.expected&&!r.actual?'dim':r.extra?'gold':(r.lack||r.need)?'red':r.bare?'':'green';
    const body=tag(esc(r.no),'index')+pic(r)+text(esc(r.name),warn.join(''))+
      tag(fig(t.idle?'—':num(r.actual),color)+tag(' / '+num(r.expected),'against')+(r.box?small(suffix(r.expected,BOX)):''),'total')+tag(find?chev:'','edge');
    return find?btn('find.'+r.j,body,'prod'):`<div class="prod">${body}</div>`;
  }
  const norm=x=>String(x).trim().toLowerCase().replaceAll('ё','е');
  // Поиск идёт по всему каталогу района, со свёрнутым остатком; пустой запрос —
  // позиции с остатком или движением.
  function results(t,q){
    const key=norm(q),matches=t.rows.filter(r=>!key?r.expected||r.actual:norm(r.name).includes(key)||String(r.no)===key);
    return rowhead('Найдено · '+matches.length,'Учтено / На складе','dim')+(matches.length?matches.map(r=>position(t,r)).join(''):empty('Ничего не найдено','','search'));
  }
  function positions(t,rows){
    if(page.search)return panel(`<div class="seek">${icon('search',17,'gold')}<input type="search" placeholder="Позиция или номер" aria-label="Поиск позиции" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search" value="${esc(page.q||'')}">${ico('seek','x','Закрыть поиск')}</div><div class="results">${results(t,page.q||'')}</div>`,'items lookup');
    const inactive=t.rows.filter(r=>!r.actual&&!r.expected),f=page.filter;
    if(f)rows=filtered(rows,f);
    const title=f==='lack'?'Недостача':'Излишки';
    const titleBtn=f?btn('filter.'+f,title+icon('x',15),'fchip'):btn('seek',icon('search',16)+(t.idle?'Позиции · '+rows.length:'Поиск'),'seekbtn','Поиск позиции');
    return panel(`<div class="listhead">${titleBtn}${small('Учтено / На складе')}</div>${rows.length?rows.map(r=>position(t,r)).join(''):empty('На складе пусто','','box')}
      ${inactive.length&&!f?btn('more',(page.more?'Свернуть':'Ещё '+inactive.length)+icon('down',16,page.more?'rotate':''),'expand')+fold(page.more,inactive.map(r=>position(t,r)).join('')):''}`,'items');
  }
  function fold(open,s){return `<div class="fold ${open?'unfold':''}" ${open?'':'inert'}><div>${s}</div></div>`}
  // Подходы: свежий сверху, три последних на виду. Число справа — сканы подхода,
  // вместе с вопросными; складское количество — в раскрытии.
  function approaches(t,ss){
    function session(s){
      const active=!!page.open?.[s.id];
      const details=s.groups.length?s.groups.map(g=>
        `<div class="micro">${pic(g)}${text(esc(g.name),g.origin?tag(esc(g.origin),'gold'):'')}${fig(num(g.n)+(g.box?boxWord(g.n):''))}</div>`).join('')
        :`<div class="micro">${icon('qr',22,'gold')}${text('Коды вне реестра',tag('Неизвестный QR','gold'))}${fig(num(s.total))}</div>`;
      return `<div class="session ${s.id===page.fresh?'fresh':''}">${btn('fold.'+esc(s.id),tag(icon('scan'),'glyph')+text('Подход '+esc(s.n),esc(s.sub)+(s.risk?tag('С вопросом · '+s.risk,'gold'):''))+tag(fig(num(s.total))+small(suffix(s.total,'скан/скана/сканов')),'total')+icon('down',16,active?'rotate':''),'entry','',`aria-expanded="${active}"`)}${fold(active,details)}</div>`;
    }
    if(!ss.length)return panel(rowhead('Подходы','','dim')+empty('Сканов нет','','scan'),'items');
    return panel(rowhead(t.done&&!t.different?'Подходы · '+ss.length:'Всего',scans(t.counts),'gold')+ss.slice(0,3).map(session).join('')+(ss.length>3?btn('more',(page.more?'Свернуть':'Все подходы · '+ss.length)+icon('down',16,page.more?'rotate':''),'expand')+fold(page.more,ss.slice(3).map(session).join('')):''),'items');
  }
  // Бутылки, которых камера не видела. Кодов бывает больше, чем не хватает:
  // у проданной бутылки код из реестра не исчезает — тогда это кандидаты.
  function candidates(r){
    return r.missing.map(m=>({code:String(m.code??''),label:m.label||m.code||'',
      from:m.from_code?'С '+m.from_code+(m.moved_at?' · '+lower(dayWord(m.moved_at)):''):m.at?'Внесена '+lower(dayWord(m.at)):''}));
  }
  function find(t,r){
    const list=candidates(r),maybe=list.length!==Math.round(r.need);
    return header('Не хватает',full(t.a))+main(panel(`<div class="intro">${pic(r)}${text(esc(r.name),tag('Не хватает · '+qty(r.need,[r]),'red'))}</div>`+
      rowhead(maybe?'Кандидаты':'Не нашли именно эти',list.length+' QR','dim')+
      list.map((x,k)=>{
        const c=icon('qr',18,'gold')+text(esc(x.label),esc(x.from));
        return star?btn('bottle.'+k,c+chev,'entry'):tag(c,'entry');
      }).join(''))+(maybe&&list.length>Math.round(r.need)?notice('Почему кодов больше','В реестре остаются и коды проданных бутылок.'):''))+
      (t.live?footer(act('scan','Продолжить сканирование','scan')):'');
  }
  function oneBottle(b){
    return header('Бутылка',esc(b.title))+main(panel(`<div class="intro">${pic(b)}${text(esc(b.name),esc(b.status))}</div>`+b.pairs.map(p=>pair(p[0],esc(p[1]))).join(''))+
      panel(rowhead('События','')+pair('Эта ревизия',tag('Не сканировали','gold'))+b.events.map(e=>pair(esc(e.when),esc(e.what)+(e.more?small(esc(e.more)):''))).join('')));
  }
  const resolved=s=>`<div class="resolved">${icon('circle',17,'green')}${tag(s)}</div>`;
  function reportParts(t,edit=false){
    const {a,unknown,amount,lack,over,codes,missing,surplus}=t,authority=star&&!a.self;
    const shortBody=lack.map(r=>`<div class="micro">${pic(r)}${text(esc(r.name))}${tag(fig('−'+num(r.lack)+(r.box?boxWord(r.lack):''),'red')+(star?small(money(r.sum)):''),'total')}</div>`).join('');
    const overBody=over.map(r=>`<div class="micro">${pic(r)}${text(esc(r.name),esc(r.why))}${fig('+'+num(r.extra)+(r.box?boxWord(r.extra):''),'gold')}</div>`).join('');
    const qr=codes.length?panel(rowhead('Неизвестные QR',unknown.length?'Осталось '+unknown.length:'Проверены',unknown.length?'gold':'green')+
      codes.map((x,i)=>`<div class="micro">${icon('qr',21,'gold')}${x.done?text(esc(x.name||'Внесена'),'Внесено'+(x.home?' на '+esc(x.home):'')+' · '+esc(x.code))+icon('circle',18,'green'):text(esc(x.code),'Нет в реестре')+(authority?btn('remove.'+i,'Убрать','subbtn red','Убрать код'):fig('+1','gold'))}</div>`).join('')+
      (!unknown.length?resolved('Внесено в реестр · '+num(t.alienDone)):edit?footer(act('register','Внести товар','plus')):'')):'';
    const part=(name,quantity,body,key,color)=>{
      if(!edit)return rowhead(name,quantity,color)+body;
      const active=!!page.open?.[key];
      return btn('fold.'+key,tag(name,'grow')+tag(quantity,color)+icon('down',16,active?'rotate':''),'rowhead partbtn','',`aria-expanded="${active}"`)+fold(active,body);
    };
    const s=missing?panel(part('Недостача',qty(missing,lack),shortBody,'short','red')+
      (star&&edit?pair('По прайсу',tag(money(amount),'red')):'')+
      (t.shortDone?resolved(esc(t.shortText)):edit?footer(act('company','Без виновного','','minor')+act('deduct','Удержать с виновного')):'')):'';
    const ov=surplus?panel(part('Излишки',qty(surplus,over),overBody,'over','gold')+(t.overDone?resolved(esc(t.overText)):edit?footer(act('move','Внести на '+esc(a.code),'area')):'')):'';
    // На «Решениях» — только открытые вопросы; пока есть коды вне реестра,
    // недостачу не решают (сервер ответит alien_first), излишки — можно.
    if(edit)return (unknown.length?qr:'')+(unknown.length||t.shortDone?'':s)+(t.overDone?'':ov)+(unknown.length&&missing&&!t.shortDone?notice('Недостача','Сначала разберите неизвестные QR.','qr'):'');
    return (unknown.length?qr:'')+s+ov+(unknown.length?'':qr);
  }
  const reportControl=t=>t.a.self?(star&&!t.closed?'checked':''):t.pending?'decide':(t.shortDone||t.overDone)?'undo':'';
  function report(t){
    const {a,counts,different,pending}=t,ss=t.sessions;
    const name=different?'Есть расхождения':'Всё сошлось';
    const col=(n,value,s,c)=>tag(small(n)+fig(num(value),c)+small(s),'metric');
    const fields=[];
    if(t.missing||t.surplus){
      fields.push(col('Недостача',t.missing,star&&t.amount!=null?money(t.amount):unitWord(t.missing,t.lack),t.missing?'red':''));
      fields.push(col('Излишки',t.surplus,unitWord(t.surplus,t.over),t.surplus?'gold':''));
    }
    if(t.unknown.length)fields.push(col('Неизвестные QR',t.unknown.length,'вне реестра','gold'));
    const metrics=fields.length?`<div class="metrics report-metrics" style="--n:${fields.length}">${fields.join('')}</div>`:'';
    const line=[dateText(a.date),count(t.positions,'позиция/позиции/позиций'),scans(counts)].filter(Boolean).join(' · ');
    const who=a.byDriver?`<div class="comment">${icon('user',16)}${text('Водитель'+(a.who?' · '+esc(a.who):''),a.comment?'«'+esc(a.comment)+'»':'')}</div>`:'';
    let intro=panel(`<div class="intro">${tag(icon(different?'info':'circle',25),'seal '+(different?'gold':'green'))}${text(name,line)}</div>`+who+metrics,'summary');
    if(!different){
      const marks=Array.from({length:48},(_,i)=>`<path d="M50 5v${i%4===0?9:5}" stroke-width="2.25" stroke-linecap="round" transform="rotate(${i*7.5} 50 50)" stroke="currentColor" opacity="${i%4===0?1:.62}"/>`).join('');
      const stamp=`<div class="stamp"><svg viewBox="0 0 100 100" width="104" height="104" aria-hidden="true">${marks}</svg>${icon('yes',37,'green')}</div>`;
      const title=`<div class="clean-copy">${small([dateText(a.date),full(a)].filter(Boolean).join(' · '))}<h3>Всё сошлось</h3>${small(count(t.positions,'позиция/позиции/позиций')+' · '+scans(counts))}</div>`;
      intro=panel(`<div class="clean">${panorama()}${stamp}${title}</div>`+who,'summary');
    }
    const c=reportControl(t);
    const control=(c==='checked'?act('checked','Проверено','yes'):c==='decide'?act('decide','Принять решение','layers'):c==='undo'?act('undo','Изменить решение','undo','minor'):'')
      +(t.exit?act(t.exit.go,esc(t.exit.label)):'');
    return header(full(a),esc(t.sub),'',star&&!a.self)+`<div class="sheet-top">${intro}${different?segment(['Итог','Подходы '+fig(ss.length)],page.tab||0):''}</div>`+
      main(page.tab&&different?approaches(t,ss):reportParts(t)+(!different?approaches(t,ss):''),different?'inner':'inner clean-sessions')+(control?footer(control):'');
  }
  function decide(t){
    return header('Решения',[full(t.a),dateText(t.a.date)].filter(Boolean).join(' · '))+main(reportParts(t,true))+footer(act('back','Позже','','minor'));
  }
  function undo(t){
    let actions='';
    if(t.shortDone)actions+=item('undo','Недостача',esc(t.shortText),'revert.short');
    if(t.overDone)actions+=item('undo','Излишки',esc(t.overText),'revert.over');
    return header('Изменить решение',full(t.a))+main(panel(actions))+footer(act('back','Оставить','','minor'));
  }
  function histRow(r){
    return btn('report.'+r.i,tag(tag(esc(r.top),'dim')+tag(esc(r.outcome),r.tone)+(r.detail?small(r.pending?tag(esc(r.detail),'red'):esc(r.detail)):''),'grow')+small(r.scans)+chev,'hrow');
  }
  function histGroup(g,i){
    const l=g.rows,f=l[0],open=!!page.open?.[g.id],all=!!page.all?.[g.id];
    const detail=f?lower(dayWord(f.date))+' · '+(f.pending?'Ждёт решения':f.outcome):'';
    return `<div class="panel group" data-hist="${esc(g.id)}">${btn('fold.'+esc(g.id),areaCode(g.code)+text(esc(g.name),!open&&f?tag(esc(detail[0].toUpperCase()+detail.slice(1)),f.tone):count(l.length,'ревизия/ревизии/ревизий'))+(!open?fig(num(l.length),'gold'):'')+icon('down',16,open?'rotate':''),'entry','',`aria-expanded="${open}"`)}
     ${fold(open,l.length?l.slice(0,all?undefined:8).map(histRow).join('')+(l.length>8?btn('all.'+esc(g.id),all?'Свернуть':'Ещё '+(l.length-8),'expand'):''):rowhead('Ревизий ещё не было'))}</div>`;
  }
  function historyPage(vm){
    const h=header('История ревизий',esc(vm.sub));
    if(!vm.n)return h+empty('Ревизий ещё не было','','history',act('areas','К районам','area'));
    const s=vm.summary;
    const stat=(title,value,unit,c)=>tag(small(title)+fig(value,c)+small(unit),'metric');
    const overview=panel(rowhead('Сводка',vm.period,'dim')+'<div class="metrics">'+stat('Проведено',num(s.n),suffix(s.n,'ревизия/ревизии/ревизий'),'')+stat('Недостача',num(s.amount),'AED',s.amount?'red':'')+stat('Сошлось',num(s.clean),'из '+num(s.n),'green')+'</div>','overview');
    return h+main(overview+vm.groups.map(histGroup).join(''),'hscroll');
  }
  // Скелет запрошенной страницы: шапка сразу своя, блоки — на местах будущих.
  function loading(p){
    const head=page.head||{};
    const h=p==='sheet'?header(esc(head.title||'Ревизия'),esc(head.sub||'Лист ревизии')):p==='report'?header(esc(head.title||'Ревизия'),esc(head.sub||'Отчёт'))
      :p==='history'?header('История ревизий'):p==='find'?header('Не хватает',esc(head.title||'')):p==='bottle'?header('Бутылка',esc(head.title||'')):header('Ревизия','Склад');
    const home=p==='areas',hasStat=home||p==='history'||p==='sheet'||p==='report',hint=page.hint||{};
    return h+`<div class="ghosts" role="status" aria-label="Загрузка">${hasStat?`<div class="ghost hero-${p}"><span></span><i></i><b></b></div>`:''}
      ${p==='sheet'&&hint.done?'<div class="iris"><div class="ghost"></div></div>':''}
      ${p==='sheet'&&hint.counts||p==='report'&&hint.different?'<div class="iris"><div class="ghost"></div><div class="ghost"></div></div>':''}
      ${Array.from({length:home?5:7},(_,i)=>`<div class="ghost" style="--i:${i+1};--w:${[48,39,52,32,43][i%5]}%"><u></u><span></span><i></i><b></b></div>`).join('')}</div>`+
      (p==='sheet'||p==='report'?footer('<div class="ghost"></div>'):'');
  }
  function view(){
    const t=page.vm;
    switch(page.p){
      case 'areas':return areaList(t);
      case 'sheet':return sheet(t);
      case 'find':return find(t,t.rows[page.j]);
      case 'bottle':return oneBottle(t);
      case 'report':return report(t);
      case 'history':return historyPage(t);
      case 'decide':return decide(t);
      case 'undo':return undo(t);
      case 'hold':return header('Удержание',full(t.a))+'<div class="holdmount"></div>';
      case 'none':return header('Ревизия')+empty('Нет своего района','Ревизию проводят водители района.','area');
    }
    return '';
  }
  // Под какой страницей стоит штатная полоса вкладок: там, где у пакета вкладки, —
  // выбор района, история и отчёт без своих действий. У водителя вкладок здесь нет.
  function wantsBar(){
    if(!star||activeError)return false;
    if(page.p==='areas'||page.p==='history')return true;
    if(page.p==='report'&&page.vm)return !page.vm.a.self&&!reportControl(page.vm)&&!page.vm.exit;
    return false;
  }
  function told(busy){
    bar=wantsBar();
    root.dataset.page=page.p;
    try{o.painted&&o.painted({page,bar,busy:!!busy,error:activeError})}catch(e){}
  }

  // ── движение (пакет, app.js) ──
  function animate(el,frames,ms=245,delay=0){
    if(!motion()||!el?.animate)return;
    return el.animate(frames,{duration:ms,easing:'cubic-bezier(.23,.78,.27,1)',delay,fill:'backwards'});
  }
  function capture(){
    const s=screen.querySelector('.scroll');
    if(s&&!activeError&&!screen.hasAttribute('aria-busy'))page.y=s.scrollTop;
  }
  function hideToast(){
    clearTimeout(toastId);
    $('.rv-toast').hidden=true;
  }
  // Сообщение встаёт над фактической верхней кромкой нижней панели.
  function toast(msg,k='circle',ms=3000,undo=''){
    const el=$('.rv-toast');
    hideToast();
    const foot=screen.querySelector(':scope>.rvfoot');
    el.style.bottom=((foot?.offsetHeight||0)+8)+'px';
    el.innerHTML=icon(k,18,k==='circle'?'green':'gold')+tag(esc(msg),'grow')+(undo?btn(undo,'Изменить','gold'):'');
    el.hidden=false;
    animate(el,[{opacity:0,transform:'translateY(6px)'},{opacity:1,transform:'translateY(0)'}]);
    toastId=setTimeout(hideToast,ms);
  }
  // Локальное изменение (раскрытие, счётчик, отметка) — правкой узлов на месте:
  // строки и снимки остаются теми же, высота меняется только у раскрываемой группы.
  function morph(a,b){
    if(a.isEqualNode(b))return;
    if(a.nodeType!==1||b.nodeType!==1||a.tagName!==b.tagName){a.replaceWith(b);return}
    for(const at of [...a.attributes])if(!b.hasAttribute(at.name))a.removeAttribute(at.name);
    for(const at of [...b.attributes])if(a.getAttribute(at.name)!==at.value)a.setAttribute(at.name,at.value);
    const ac=[...a.childNodes],bc=[...b.childNodes],n=Math.max(ac.length,bc.length);
    for(let i=0;i<n;i++){
      if(i>=bc.length)ac[i].remove();
      else if(i>=ac.length)a.append(bc[i]);
      else morph(ac[i],bc[i]);
    }
  }
  function paint(type=''){
    const s=screen.querySelector('.scroll'),oldTab=screen.querySelector('.rvseg i')?.getBoundingClientRect().x,prev=s?.scrollTop||0;
    const soft=(type==='stay'||type==='scan')&&!screen.hasAttribute('aria-busy')&&!activeError&&screen.dataset.p===page.p&&page.p!=='hold';
    if(!soft){cleanup?.();cleanup=null}
    activeError=false;
    screen.removeAttribute('aria-busy');
    screen.classList.toggle('mode-search',page.p==='sheet'&&!!page.search);
    if(soft){
      const next=document.createElement('div');
      next.innerHTML=view();
      morph(screen,Object.assign(next,{className:screen.className}));
    }else screen.innerHTML=view();
    screen.dataset.p=page.p;
    const sc=screen.querySelector('.scroll');
    if(sc){
      sc.scrollTop=type==='stay'?prev:page.y||0;
      if(page.jump!=null){
        const el=[...screen.querySelectorAll('[data-hist]')].find(x=>x.dataset.hist===String(page.jump));
        if(el)sc.scrollTop+=el.getBoundingClientRect().top-sc.getBoundingClientRect().top-4;
        delete page.jump;
      }
    }
    if(page.p==='hold'&&!soft){
      const t=page.vm;
      cleanup=mountDeduction(screen.querySelector('.holdmount'),{area:t.a.code,amount:t.amount,quantity:qty(t.missing,t.lack),crew:page.crew,cancel:()=>back(),
        submit:data=>o.command('hold',data,api)});
    }
    // Свежий подход после камеры держит подсветку 2,5 с.
    clearTimeout(freshId);
    if(page.fresh)freshId=setTimeout(()=>{page.fresh='';screen.querySelector('.session.fresh')?.classList.remove('fresh')},2500);
    if(type==='stay'){/* на месте: раскрытия и стрелки двигает сам стиль */}
    else if(type==='tab'){
      const knob=screen.querySelector('.rvseg i');
      if(knob&&oldTab!=null)animate(knob,[{translate:(oldTab-knob.getBoundingClientRect().x)+'px'},{translate:'0px'}],240);
      animate(sc,[{opacity:.3,transform:'translateY(6px)'},{opacity:1,transform:'translateY(0)'}]);
    }else{
      const el=type==='back'?screen:sc;
      if(type==='open'||type==='in'){
        animate(screen.querySelector('.sheet-top'),[{opacity:.4,transform:'translateY(3px)'},{opacity:1,transform:'none'}],220);
        animate(screen.querySelector(':scope>.rvfoot'),[{opacity:.48,transform:'translateY(4px)'},{opacity:1,transform:'none'}],185);
      }
      if(type!=='scan')animate(el,[{opacity:.34,transform:type==='back'?'translateX(-10px)':'translateY(5px)'},{opacity:1,transform:'none'}],210);
      if(type==='scan'||type==='open'){
        const arc=screen.querySelector('.gauge svg,.stamp>svg');
        const tick=screen.querySelector('.stamp .lineicon path');
        if(tick)animate(tick,[{strokeDasharray:'28',strokeDashoffset:28},{strokeDasharray:'28',strokeDashoffset:0}],350,145);
        if(arc)arc.querySelectorAll('[stroke="currentColor"]').forEach((x,i)=>animate(x,[{opacity:.06},{opacity:1}],160,i*4));
      }
      if(type==='scan'){
        for(const x of screen.querySelectorAll('.cover .big,.metric .digits'))animate(x,[{transform:'translateY(4px)',opacity:.5},{transform:'none',opacity:1}],245);
      }
      if(type==='back'){
        const check=screen.querySelector('.resolved svg path');
        if(check)animate(check,[{strokeDasharray:'82',strokeDashoffset:82},{strokeDasharray:'82',strokeDashoffset:0}],320,70);
      }
      if(type!=='back'&&type!=='scan')Array.from(sc?.querySelectorAll('.appear,.items>.prod,.session,.group,.inner>.panel,.scroll>.panel:not(.districts)')||[]).slice(0,9).forEach((x,i)=>animate(x,[{opacity:.15,transform:'translateY(7px)'},{opacity:1,transform:'none'}],255,i*23));
    }
    told(false);
  }
  function failView(){
    cleanup?.();cleanup=null;
    screen.removeAttribute('aria-busy');
    screen.classList.remove('mode-search');
    const head=page.head||{};
    screen.innerHTML=header('Ревизия',esc(head.title||''))+empty('Не удалось загрузить','Проверьте подключение к сети.','wifi',act('retry','Повторить','reset'));
    screen.dataset.p='';
    activeError=true;
    told(false);
  }
  // Показать страницу. Данные уже есть — рисуем сразу. Нет — просим у приложения;
  // ответ пришёл быстро — рисуем без скелета, ждём дольше 100 мс — показываем
  // форму именно этой страницы. Ответ, пришедший после ухода со страницы, экран
  // не занимает (generation).
  async function show(direction='open'){
    const id=++generation,p=page;
    hideToast();
    if(p.vm||p.p==='none'){
      paint(direction);
      if(p.stale){
        p.stale=false;
        let vm;
        try{vm=await o.load(p,true)}catch(e){return}
        if(vm&&id===generation&&page===p){p.vm=vm;paint('stay')}
      }
      return;
    }
    screen.setAttribute('aria-busy','true');
    let ghost=false;
    const wait=setTimeout(()=>{
      if(id!==generation)return;
      ghost=true;
      cleanup?.();cleanup=null;
      activeError=false;
      screen.classList.remove('mode-search');
      screen.innerHTML=loading(p.p);
      screen.dataset.p='';
      animate(screen,[{opacity:.38,transform:'translateX(12px)'},{opacity:1,transform:'none'}],210);
      told(true);
    },100);
    let vm;
    try{vm=await o.load(p,false)}
    catch(e){
      clearTimeout(wait);
      if(id===generation&&page===p)failView();
      return;
    }
    clearTimeout(wait);
    if(id!==generation||page!==p)return;
    if(!vm){screen.removeAttribute('aria-busy');return}      // приложение увело на другой экран
    p.vm=vm;p.stale=false;
    if(!ghost)return paint(direction);
    const residue=screen.querySelector('.ghosts'),box=residue?.getBoundingClientRect(),origin=screen.getBoundingClientRect();
    paint(direction);
    if(residue&&box&&motion()){
      residue.setAttribute('aria-hidden','true');
      residue.inert=true;
      Object.assign(residue.style,{position:'absolute',top:(box.top-origin.top)+'px',width:'100%',height:box.height+'px',pointerEvents:'none',background:'var(--bg)',zIndex:'1'});
      screen.append(residue);
      const fade=animate(residue,[{opacity:1},{opacity:0}],165);
      if(fade)fade.onfinish=()=>residue.remove();
      else residue.remove();
    }
  }
  function go(dest,type='open'){
    capture();
    if(page.p!=='blank')trail.push(page);
    page=dest;
    return show(type);
  }
  function reset(dest,before){
    closeModal();
    trail=before||[];
    page=dest;
    return show('open');
  }
  function back(force){
    if(!overlay.hidden)return closeModal();
    if(acting&&force!==true)return;
    if(trail.length){page=trail.pop();return show('back')}
    generation++;
    if(o.leave)o.leave(page);
  }
  function exitTo(target){
    if(page.p===target)return true;
    const at=trail.map(x=>x.p).lastIndexOf(target);
    if(at<0)return false;
    page=trail[at];trail=trail.slice(0,at);
    return true;
  }
  // Тихо перечитать открытую страницу: данные остаются на месте, меняются узлы.
  async function refresh(type='stay'){
    const p=page,id=generation;
    let vm;
    try{vm=await o.load(p,true)}catch(e){return false}
    if(!vm||id!==generation||page!==p)return false;
    p.vm=vm;p.stale=false;
    paint(type);
    return true;
  }
  function modal(title,body='',actions='',k='',cl=''){
    if(overlay.hidden)lastFocus=document.activeElement;
    hideToast();
    overlay.innerHTML=`<div class="popup ${cl}" role="dialog" aria-modal="true" aria-labelledby="rv-title"><div class="pop-head">${k?icon(k,22,'gold'):''}<h3 id="rv-title">${title}</h3>${ico('dismiss','x','Закрыть')}</div><div class="pop-inner">${body}</div>${actions?footer(actions):''}</div>`;
    overlay.hidden=false;
    screen.inert=true;
    root.classList.add('rv-modal');
    animate(overlay,[{opacity:0},{opacity:1}],160);
    animate($('.popup'),[{opacity:.3,transform:'scale(.96) translateY(7px)'},{opacity:1,transform:'none'}],255);
    overlay.querySelector('button').focus({preventScroll:true});
    hap('light');
  }
  function closeModal(){
    if(overlay.hidden)return;
    overlay.hidden=true;
    overlay.replaceChildren();
    screen.inert=false;
    root.classList.remove('rv-modal');
    const f=answer;answer=null;
    if(f)f(false);
    if(lastFocus?.isConnected)lastFocus.focus({preventScroll:true});
  }
  // Вопрос перед действием: false — передумал, иначе {comment} (поле есть не у всех).
  function ask(title,body,label,k='info',danger=false,no='Назад'){
    return new Promise(done=>{
      modal(title,body,act('dismiss',no,'','minor')+act('ok',label,'',danger?'danger':'major'),k);
      answer=done;
    });
  }
  const words=s=>`<p>${s}</p>`;
  // «Завершить ревизию?»: что получится, если завершить сейчас. note — строка над
  // итогом (пересчёт ляжет другим днём); водитель может дописать слово старшему.
  function askFinish(t,note=''){
    return ask('Завершить ревизию?',(note?words(esc(note)):'')+
      panel(pair('Учтено / На складе',num(t.actual)+' / '+num(t.expected))+pair('Недостача',tag(qty(t.missing,t.lack),'red'))+pair('Излишки',qty(t.surplus,t.over))+
        (t.alien?pair('Неизвестные QR',num(t.alien)):'')+(t.noqr?pair('Без QR · останутся на складе',num(t.noqr)):''))+
      (star?'':'<label>Комментарий старшему<textarea rows="2" maxlength="300" placeholder="Необязательно"></textarea></label>'),
      'Завершить','doc',false,'Не сейчас');
  }
  // Окно «Районы»: где какая ревизия; текущий район отмечен.
  function pickArea(list,current){
    modal('Районы',list.map((d,i)=>btn('pick.'+i,areaCode(d.code)+text(esc(d.name),badge(d))+(d.id===current?icon('yes',18,'gold'):chev),'entry')).join('')+
      item('layers','Все районы','Обзор и перемещения','allAreas'));
  }
  // Меню листа идущей ревизии.
  function sheetMenu(t){
    modal('Ревизия',item('trash','Отменить ревизию',[full(t.a),dateText(t.a.date)].filter(Boolean).join(' · '),'removeAudit','red'));
  }
  // Одно действие за раз: пока сервер не ответил, повторное нажатие ничего не шлёт.
  async function run(fn){
    if(acting)return;
    acting=true;root.classList.add('rv-wait');
    try{return await fn()}
    finally{acting=false;root.classList.remove('rv-wait')}
  }
  function command(raw){
    const dot=raw.indexOf('.'),k=dot<0?raw:raw.slice(0,dot),key=dot<0?undefined:raw.slice(dot+1),i=+key;
    if(k==='dismiss')return closeModal();
    if(k==='ok'){
      if(!answer)return;
      const f=answer,comment=$('.popup textarea')?.value||'';
      answer=null;closeModal();f({comment});return;
    }
    if(!overlay.hidden)closeModal();
    if(acting)return;
    if(screen.hasAttribute('aria-busy')&&k!=='back')return;
    switch(k){
      case 'retry':return show('open');
      case 'back':return back();
      case 'more':page.more=!page.more;hap('sel');return paint('stay');
      case 'fold':case 'all':{
        const field=k==='all'?'all':'open';
        page[field]??={};page[field][key]=!page[field][key];
        hap('sel');
        return paint('stay');
      }
      case 'seek':
        Object.assign(page,{search:!page.search,q:'',more:false,filter:null,y:0});
        paint('tab');
        if(page.search)screen.querySelector('.seek input').focus({preventScroll:true});
        return;
      case 'tab':
        if((page.tab||0)===i&&!page.filter&&!page.search)return;
        capture();page.tops??={};page.tops[page.tab||0]=page.y;
        Object.assign(page,{tab:i,search:false,q:'',y:page.tops[i]||0,more:false,filter:null,open:{}});
        hap('sel');
        return paint('tab');
      case 'filter':
        if(key==='bare')break;
        Object.assign(page,{search:false,q:'',filter:page.filter===key?null:key,tab:0,more:false,y:0});
        hap('sel');
        return paint('tab');
    }
    return o.command(k,key,api);
  }
  root.addEventListener('input',e=>{
    if(!e.target.matches('.seek input'))return;
    page.q=e.target.value;
    screen.querySelector('.results').innerHTML=results(page.vm,page.q);
    screen.querySelector('.scroll').scrollTop=0;
  });
  root.addEventListener('click',e=>{
    if(e.target===overlay){closeModal();return}
    const b=e.target.closest('[data-go]');
    if(b&&!b.disabled&&root.contains(b))command(b.dataset.go);
  });
  root.addEventListener('keydown',e=>{
    if(e.key!=='Escape')return;
    if(!overlay.hidden)closeModal();else if(trail.length)back();
  });
  // Снимка позиции нет — на его месте контур бутылки или коробки, того же размера.
  root.addEventListener('error',e=>{
    const im=e.target;
    if(!im||im.tagName!=='IMG'||!im.dataset.pid)return;
    brokenPhotos.add(im.dataset.pid);
    im.outerHTML=icon(im.dataset.box?'box':'bottle',22);
  },true);

  const api={
    role:star?'star':'driver',root,
    get page(){return page},get trail(){return trail},get bar(){return bar},get acting(){return acting},
    get busy(){return screen.hasAttribute('aria-busy')},
    get alive(){return root.isConnected},
    go,reset,back,exitTo,show,paint,refresh,modal,closeModal,ask,askFinish,pickArea,sheetMenu,toast,hideToast,run,command,
    stale(){trail.forEach(x=>{if(x.vm&&['areas','sheet','report','history'].includes(x.p))x.stale=true})},
    html:{btn,ico,tag,small,fig,panel,pair,text,item,act,words,areaCode,chev,icon,full},
    destroy(){generation++;clearTimeout(toastId);clearTimeout(freshId);cleanup?.();cleanup=null;answer=null;root.remove()}
  };
  return api;
}

window.AMBAR_REV={create,
  vm:{sheet:sheetVM,report:reportVM,areas:areasVM,history:historyVM,bottle:bottleVM,sessions:sessionsVM,row:rowVM},
  fmt:{esc,num,money,suffix,count,scans,qty,unitWord,dateText,dayWord,calIso,duration,lower}};
})();
