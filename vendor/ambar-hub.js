/* «Районы» AMBAR STAR. Собран tools/build_hub_ui.py из hub_ui/ — руками не править. */
(function(){'use strict';
const SHELL='<div class="hb-phone"><div class="hb-views"></div><div class="hb-dialogs"></div><div class="hb-flashes" aria-live="polite"></div><nav hidden></nav></div>';
let made=null;
window.AmbarHub={mount:function(root,H){
if(made)return made;
root.innerHTML=SHELL;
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
let TODAY='';const api={},pages={},copy=x=>JSON.parse(JSON.stringify(x));
let S;
const person=id=>S.people.find(x=>x.id===id), area=id=>S.areas.find(x=>x.id===id), active=()=>S.people.filter(x=>!x.left&&!x.test),drivers=a=>active().filter(x=>x.role==='Водитель'&&x.roster&&(!a||x.area===a)),districts=x=>x.role==='Старший'?'STAR':x.role==='Старший оператор'?'все районы':x.role==='Оператор'?S.areas.filter(a=>a.op===x.id).map(a=>a.id).join(', ')||'без района':x.area,
car=id=>S.cars.find(x=>x.id===id), carOf=id=>S.cars.find(x=>!x.removed&&x.driver===id),phoneOf=id=>S.phones.find(x=>!x.removed&&x.holder===id),itemsOf=id=>S.items.filter(x=>!x.removed&&x.holders.includes(id)),device=id=>S.phones.find(x=>x.id===id),thing=id=>S.items.find(x=>x.id===id);
const daysBetween=(a,b)=>Math.round((Date.parse(b)-Date.parse(a))/86400000);
function shift(p){
 if(p.left)return 'уехал';
 if(p.role==='Ученик')return p.dayN+'-й день';
 return ({home:'дома',on:'на смене с '+p.time,late:'смену не открыл',closed:'смена закрыта в '+p.closed,none:'не отмечен'})[p.duty]||''
}
// Одно правило с чек-листом: район открыт, когда открыли все, и закрыт, когда закрыли все.
// pending — скольких ждём: сначала на открытие, а закрыл оператор район — на закрытие.
function areaShift(a){
 if(!a.open)return {title:'не открыт',status:'не открыт',good:false};
 const wait=a.closed?a.stay:a.late,did=a.closed?'закрыл':'открыл',n=wait.length;
 if(n)return {title:'не '+did+(n===1?' '+nameOf(wait[0]):'и '+n),status:'Ждём '+n,good:false,pending:n};
 return a.closed?{title:'закрыт в '+a.closed,status:'закрыт',good:true}:{title:'открыт в '+a.open,status:a.open,good:true}
}
const shut=()=>S.areas.filter(a=>a.closed&&areaShift(a).good).length;      // тот же счёт, что на «Сменах»
const areaStatus=a=>areaShift(a).title;
const opened=()=>S.areas.filter(a=>areaShift(a).good&&!a.closed).length;
function carLabel(x){if(!x.repair)return x.driver?'с водителем':'свободна';const d=daysBetween(x.repair.start,TODAY);return 'в ремонте · '+(d?d+' '+plural(d,'день','дня','дней'):'сегодня')}

const q=s=>root.querySelector(s),phone=q('.hb-phone'),views=q('.hb-views'),dialogs=q('.hb-dialogs'),flashes=q('.hb-flashes'),$=s=>phone.querySelector(s);
const esc=s=>String(s??'').replace(/[<>"'&]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),fmt=n=>typeof n==='number'?String(n).replace(/^-/, '−').replace(/\B(?=(\d{3})+(?!\d))/g,' '):String(n??'—'),plural=(n,a,b,c)=>(n=Math.abs(n)%100,n>=11&&n<=14?c:n%10===1?a:n%10>1&&n%10<5?b:c);
const months=['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь'],genitive=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря'];
function date(d){if(!d)return '—';const [y,m,a]=d.split('-').map(Number);return a+' '+genitive[m-1]+(Math.abs(daysBetween(TODAY,d))>365?' '+y:'')}
const paths={
accessLock:'M7 10V7a5 5 0 0 1 10 0v3M6 10h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2ZM12 14v3',
tablet:'M5 2h14q2 0 2 2v16q0 2-2 2H5q-2 0-2-2V4q0-2 2-2ZM10 18.5h4',
house:'M3 11l9-8 9 8v10h-6v-7H9v7H3z',
headset:'M3 15v-3a9 9 0 0 1 18 0v5q0 4-5 4h-3M3 12h4v7H5a2 2 0 0 1-2-2v-5m18 0h-4v7h2M11 21h2',
rise:'M12 20V4m-7 7 7-7 7 7',
closed:'M12 4v16m-7-7 7 7 7-7',
study:'M2 9l10-5 10 5-10 5-10-5Zm4 2v6q6 5 12 0v-6m4-2v7',
grid:'M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z',
globe:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2q-9 10 0 20 9-10 0-20Z',
steer:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0ZM2.5 10c6-3 13-3 19 0M2.5 12q8 0 8 9.5M21.5 12q-8 0-8 9.5M13.5 12a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0Z',
back:'M15 5l-7 7 7 7',left:'M15 5l-7 7 7 7',right:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',up:'M5 15l7-7 7 7',x:'M5 5l14 14M19 5L5 19',plus:'M4 12h16M12 4v16',minus:'M4 12h16',check:'M4 12l5 5L20 6',
car:'M3 16v4h3v-3h12v3h3v-7l-2-3-2-5H7l-2 5-2 3zM5 10h14M6 14h2m8 0h2M2 9h3m14 0h3',
user:'M4 21v-2a8 7 0 0 1 16 0v2M16 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',
people:'M2 21v-2a7 7 0 0 1 14 0v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM16 3a4 4 0 0 1 0 8m2 2q4 1 4 8',
clock:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 1 1 19 0ZM12 6v6l4 2',
calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM7 3v4m10-4v4M3 10h18M7 14h1m4 0h1m4 0h.2M7 17h1m4 0h1',
phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2ZM10 5h4m-3 14h2',
call:'M4 3h4l2 5-2.5 2a14 14 0 0 0 6.5 6.5L16 14l5 2v4q0 2-3 1A19 19 0 0 1 3 6q-.6-3 1-3Z',
chat:'M4 4h16q2 0 2 2v10q0 2-2 2H9l-5 4v-4q-2 0-2-2V6q0-2 2-2Z',key:'M14 11a5 5 0 1 0-2-2L2 19v3h4v-3h3v-3ZM17 6h.1',
history:'M3 4v6h6M3 10a9 9 0 1 1 1 7M12 7v5l4 2',doc:'M5 2h9l5 5v15H5zM14 2v6h5M8 13h7m-7 4h4',
visa:'M5 2h14v20H5q-2 0-2-2V4q0-2 2-2ZM16 10a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM8 10h8m-4-4v8m-3 4h6',
repair:'M21 5l-4 4-2-1-1-2 4-4a6 6 0 0 0-8 8L2 18q-1 4 4 4l8-8a6 6 0 0 0 7-9Z',
search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0ZM16 16l6 6',filter:'M3 7h3m4 0h11M3 17h11m4 0h3M10 7a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM18 17a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z',
sort:'M4 5h16M7 12h10M10 19h4',edit:'M15 5l4 4m-16 12 1-5L17 3q1-1 3 1t1 3L8 20Z',map:'M20 10c0 5-8 12-8 12s-8-7-8-12a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
more:'M4 12h.2m7.8 0h.2m7.8 0h.2',arrow:'M3 12h17m-6-6 6 6-6 6',box:'M2 7l10-5 10 5v10l-10 5-10-5ZM2 7l10 5 10-5m-10 5v10M7 4.5l10 5',
alert:'M10 4q2-3 4 0l8 15q1 2-2 2H4q-3 0-2-2ZM12 9v5m0 3v.2',
bell:'M4 17h16l-2-4V9a6 6 0 1 0-12 0v4zM10 20q2 3 4 0',
gear:'M10 2h4l.6 2.5 2 .8L19 4l2 3-1.6 2.3.8 2 2 .8-.5 3.5-2.6.1-1.4 1.8.6 2.5-3.4 1.6-1.6-2-2.4.1-1.6 2L6 20l.5-2.5L5 15.8l-2.6-.2L2 12l2.2-.8.6-2L3.2 7 5.5 4l2.1 1.3 2-.8ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0Z',
home:'M3 3h7v10H3zM14 3h7v6h-7zM3 17h7v4H3zM14 13h7v8h-7z',hub:'M4 21V7l8-4 8 4v14M2 21h20M9 10h.2M15 10h.2M9 14h.2m5.8 0h.2',
trend:'M2 20h20M3 15l6-6 4 4 8-9m-6 0h6v6',trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
compare:'M12 2v20M9 5H3v14h6m6 0h6V5h-6M6 9h.01M3 16l4-4 2 2m6 1 2-3 4 4',camera:'M2 7h5l2-3h6l2 3h5v13H2ZM16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0Z',gauge:'M3 18a10 10 0 1 1 18 0H3zm9-4 4-5',shield:'M12 2l9 4v6q0 6-9 10-9-4-9-10V6ZM8 12l3 3 5-6',swap:'M3 7h17l-5-5m6 15H4l5 5',link:'M9 15l6-6M7 10l-3 3q-5 7 3 8l5-4m0-10 4-4q8-1 5 7l-4 4'
};
function icon(k,s=20){return `<svg class="hb-icon" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${k==='more'?4:1.7}" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[k]||paths[{close:'x',refresh:'history'}[k]]||paths.box}"/></svg>`}
const chev=()=>'<span class="hb-chev">'+icon('right',14)+'</span>';
let uid=0,handlers=new Map(),callbacks=[],stack=[],currentEvent,tab='home',lastFlash,modalStack=[];
const cur=()=>stack[stack.length-1],on=(fn,type='click')=>{if(!fn)return 'disabled';handlers.set(++uid,[type,fn]);return 'data-hb-'+type+'="'+uid+'"'};
function bind(el=phone){
 loadShots(el);
 for(const e of el.querySelectorAll('*'))for(const a of e.attributes)if(a.name.startsWith('data-hb-')&&handlers.has(+a.value)){const [type,fn]=handlers.get(+a.value);handlers.delete(+a.value);e.addEventListener(type,ev=>{currentEvent=ev.currentTarget;fn(ev)})}
}
const after=fn=>callbacks.push(fn);
const btn=(h,fn,kind='')=>`<button class="hb-btn ${kind.split(' ').filter(Boolean).map(s=>'hb-'+s).join(' ')}" ${on(fn)}>${h}</button>`,
act=(h,fn)=>`<button class="hb-act" ${on(fn)}>${h}</button>`,
pair=(a,b)=>'<div class="hb-pair">'+a+b+'</div>',
card=(t,h,n='')=>`<section class="hb-card">${t?`<div class="hb-head"><h2>${t}</h2><span>${n}</span></div>`:''}${h}</section>`,
row=(t,s='',fn=null,r='',l='',cls='')=>`<${fn?'button '+on(fn):'div'} class="hb-row ${cls}">${l}<div class="hb-main"><div class="hb-name">${t}</div>${s?`<div class="hb-sub">${s}</div>`:''}</div>${r}${fn?chev():''}</${fn?'button':'div'}>`,
face=n=>'<span class="hb-face">'+esc(n.slice(0,2))+'</span>', code=s=>'<span class="hb-code">'+esc(s)+'</span>',
num=(v,u='',c='')=>`<span class="hb-num ${c?'hb-'+c:''}">${fmt(v)}${u?' <span class="hb-unit">'+u+'</span>':''}</span>`,
sum=arr=>'<div class="hb-sum"><dl>'+arr.map(([k,v,c])=>'<div><dt>'+k+'</dt><dd class="'+(c?'hb-'+c:v===0?'hb-fzero':'')+'">'+fmt(v)+'</dd></div>').join('')+'</dl></div>',
seg=(labels,sel,fn,cl='seg')=>`<div class="hb-${cl}">${labels.map(l=>`<button aria-selected="${sel===l}" ${on(()=>fn(l))}>${l}</button>`).join('')}</div>`,
chips=(...a)=>seg(...a,'chips'),empty=(text,k='box')=>`<div class="hb-empty">${icon(k,28)}<div>${esc(text)}</div></div>`,
field=(label,id,v='',type='text',max=40)=>`<label class="hb-field">${esc(label)}<input autocomplete="off" type="${type}" id="${id}" maxlength="${max}" value="${esc(v)}"></label>`;
function page(title,body,o={}){return (title?`<header class="hb-top"><button aria-label="Назад" class="hb-back" ${on(back)}>${icon('back')}</button><div class="hb-main"><h1>${title}</h1>${o.sub?'<p>'+o.sub+'</p>':''}</div>${o.act||''}</header>`:o.header||'')+`<div class="hb-scroll"><div class="hb-page">${body}</div></div>`+(o.foot?'<div class="hb-foot">'+o.foot+'</div>':'')}
function jump(id){const e=$('#'+CSS.escape(id)),s=innerList($('.hb-view'));if(e&&s)s.scrollTop+=(e.getBoundingClientRect().top-s.getBoundingClientRect().top)/scale-12}
function saveScroll(){const s=innerList($('.hb-view'));if(cur()&&s)cur().scroll=s.scrollTop}
function enter(route,p={}){stack.push({route,p,scroll:0})}
function go(route,p={}){saveScroll();enter(route,p);render('next')}
function replace(route,p={}){stack.pop();enter(route,p);render('next')}
function back(){if(modalStack.length)return closeModal();if(views.querySelector('.hb-view .hb-pp-toolbar')?.dismiss?.())return;if(stack.length>1){stack.pop();render('prev')}else if(tab!=='home')H.back(tab)}
// Истории экранов независимы: вкладка «Районы», «По районам» с «Обзора» и страница,
// открытая из CHECK или «Финансов», — из неё «назад» возвращает туда же.
function selectTab(name){
 if(stack.length)saveScroll();
 tabStacks[tab]=stack;tab=name;stack=tabStacks[name]||=[];
 if(!stack.length)enter(name==='finance'?'finance':'home')
}
function render(dir){
 if(typeof dir!=='string'){saveScroll();dir=''}
 const old=views.querySelector('.hb-view'),r=cur();flashes.replaceChildren();phone.insertBefore(flashes,$('nav'));modalStack.forEach(layer=>layer.disposeInspection?.());dialogs.replaceChildren();modalStack=[];views.inert=false;handlers.clear();
 if(views.children.length>1)views.lastElementChild.remove();
 const el=document.createElement('div');el.className='hb-view';el.dataset.route=r.route;
 el.innerHTML=draw(r);views.prepend(el);views.dataset.tab=tab;
 bind();if(r.p.loading){el.querySelector('.hb-page').classList.add('hb-loading');el.querySelector('.hb-page').inert=true}
 mountPanel(el,r.route);const scroll=innerList(el);if(scroll)scroll.scrollTop=r.scroll;
 el.querySelectorAll('.hb-chips button[aria-selected=true]').forEach(e=>{e.parentNode.scrollLeft=e.offsetLeft-e.parentNode.offsetLeft-30});
 viewMotion(el,old,dir);
 for(const button of phone.querySelectorAll('button:not([aria-label])')){
  if(!button.textContent.trim()&&button.querySelector('svg'))button.setAttribute('aria-label',button.querySelector('path')?.getAttribute('d')===paths.edit?'Изменить':'Выбрать')
 }
 const todo=callbacks;callbacks=[];todo.forEach(fn=>fn());
}
function external(name,label,fn){H.open(name)}
function flash(text,fn,label='Вернуть'){
 clearTimeout(lastFlash);
 const view=$('.hb-view'),foot=view.querySelector('.hb-foot');
 const act0=modalStack.at(-1)?.querySelector('.hb-sheetFoot');if(!modalStack.length)view.insertBefore(flashes,foot);else if(act0)act0.before(flashes);else phone.insertBefore(flashes,$('nav'));
 flashes.innerHTML='<div class="hb-toast"><span>'+esc(text)+'</span>'+(fn?act(label,fn):'')+'<button class="hb-cross" aria-label="Закрыть" '+on(()=>flashes.replaceChildren())+'>'+icon('x',16)+'</button></div>';bind(flashes);
 lastFlash=setTimeout(()=>flashes.replaceChildren(),fn?11000:5000)
}
function modal(markup){H.feel('open');dialogs.querySelectorAll('.hb-retired').forEach(e=>e.remove());flashes.replaceChildren();const e=document.createElement('div');e.className='hb-layer';e.innerHTML='<div class="hb-shade" '+on(closeModal)+'></div>'+markup;const prev=modalStack.at(-1);if(prev)prev.hidden=true;dialogs.append(e);modalStack.push(e);bind(e);views.inert=true;openMotion(e);return e}
function closeModal(){flashes.replaceChildren();const e=modalStack.pop();e?.disposeInspection?.();retire(e);if(modalStack.length){modalStack.at(-1).hidden=false;openMotion(modalStack.at(-1))}else{views.inert=false;setTimeout(settled,200);if(e&&e===alone){alone=null;back()}}}
function sheet(t,h,foot=''){return modal(`<div class="hb-sheet" role="dialog" aria-modal="true"><div class="hb-modalHead"><h2>${t}</h2><button class="hb-cross" aria-label="Закрыть" ${on(closeModal)}>${icon('x',17)}</button></div><div class="hb-body">${h}</div>${foot?'<div class="hb-sheetFoot">'+foot+'</div>':''}</div>`)}
function ask(t,h){return modal('<div class="hb-ask" role="dialog" aria-modal="true"><h2>'+t+'</h2>'+h+'</div>')}
function pick(t,labels,sel,fn){sheet(t,'<div class="hb-choices">'+choices(labels,sel,fn)+'</div>')}
function choices(labels,sel,fn){return labels.map(x=>`<button aria-selected="${x===sel}" ${on(()=>{closeModal();fn(x)})}>${esc(x)}${x===sel?icon('check',16):''}</button>`).join('')}
function menu(el,labels,sel,fn){
 if(!el)return pick('',labels,sel,fn);
 const b=el.getBoundingClientRect(),f=phone.getBoundingClientRect(),e=modal('<div class="hb-menu hb-choices">'+choices(labels,sel,fn)+'</div>'),m=e.lastElementChild;
 e.firstElementChild.style.background='transparent';m.style.left=Math.max(12,Math.min(phone.clientWidth-m.offsetWidth-12,(b.right-f.left)/scale-m.offsetWidth))+'px';const y=(b.bottom-f.top)/scale+5;m.style.top=Math.max(topEdge(),y+m.offsetHeight<phone.clientHeight-16?y:(b.top-f.top)/scale-m.offsetHeight-5)+'px';
}
function failed(){return `<div class="hb-error" id="hb-server-error"><svg width="214" height="151" viewBox="0 0 214 151" fill="none"><defs><linearGradient id="hb-paper" x2="0.5" y2="1"><stop stop-color="#343644"/><stop offset="1" stop-color="#1b1d28"/></linearGradient><radialGradient id="hb-alert"><stop stop-color="#fa7362" stop-opacity=".48"/><stop offset="1" stop-color="#fa7362" stop-opacity="0"/></radialGradient></defs><path fill="#191b25" stroke="#262836" d="M12 80a8 8 0 0 1 0-16 14 14 0 0 1 27 0 8 8 0 0 1 1 16ZM163 114a8 8 0 0 1 0-16 12 12 0 0 1 23 0 8 8 0 0 1 3 16Z"/><g transform="rotate(-5 108 70)"><path fill="url(#hb-paper)" stroke="#424456" d="M70 11h49l28 28v81q0 8-8 8H70q-9 0-9-9V20q0-9 9-9Z"/><path fill="#373946" d="M119 11v19q0 9 9 9h19"/><g stroke="#ed7467" stroke-width="3"><circle cx="95" cy="50" r="1.6"/><circle cx="117" cy="50" r="1.6"/><path d="M93 70q12-12 26 0"/></g><path stroke="#515567" stroke-width="2" d="M80 83h10v10H80zm0 17h10v10H80zm17-12h29m-29 17h29M32 84h9m-9 16 7-4M163 34l9-5m-8 17h9"/></g><circle cx="150" cy="110" r="37" fill="url(#hb-alert)"/><circle cx="150" cy="110" r="20" stroke="#ee7167" stroke-width="1.6" fill="#331b21"/><path stroke="#ee7167" stroke-linecap="round" stroke-width="5" d="M150 100v11m0 8v.1"/></svg><h2>Не удалось загрузить</h2><div>Проверьте подключение к интернету и попробуйте ещё раз.</div>${act('Попробовать ещё раз',()=>reload(true))}</div>`}

function portal({k,label,n,sub='',value='',need,fn}){
 const count=n=>'<span class="hb-num">'+esc(fmt(n))+'</span>';
 return '<button class="hb-portal" '+(need?'data-need ':'')+on(fn)+'><span class="hb-port-head">'+icon(k,20)+'<strong>'+esc(label)+'</strong>'+(sub&&n!=null?count(n):'')+'</span><span class="hb-port-main">'+(sub?'<span class="hb-port-sub">'+esc(sub)+'</span>'+(value!==''?count(value):''):n!=null?count(n):'')+chev()+'</span></button>'
}
function districtsBar(rows){
 return '<div class="hb-area-bar">'+rows.map(({id,name,status,good,selected,fn,title,pending})=>{
  const label=[id,name,title||status].filter(Boolean).join(' · ');
  const code='<span class="hb-code">'+esc(id)+'</span>';
  const caption=name?'<span class="hb-area-name">'+esc(name)+'</span>':'';
  const value=pending?'Ждём <b>'+esc(pending)+'</b>':esc(status);
  const tone=pending?'hb-bad hb-wait-count':good?'hb-good'+(String(status).includes(':')?' hb-when':''):'hb-bad';
  return '<button class="hb-area-key" '+on(fn)+' aria-label="'+esc(label)+'" '+(selected==null?'':'aria-pressed="'+selected+'"')+'>'+code+caption+'<span class="hb-area-status '+tone+'">'+value+'</span></button>'
 }).join('')+'</div>'
}
// The page stays in place. Only the records inside the pane may move.
function innerList(el){
 return el?.querySelector('.hb-pane')||el?.querySelector('.hb-scroll')
}
function mountPanel(el,route){
 const body=el.querySelector('.hb-page');
 if(!body||['home','overview','check','finance','orders','result','people','access','person','shifts','cars'].includes(route))return;
 if(body.querySelector('.hb-pane'))return;
 const stay={history:2,search:1,deadlines:body.firstElementChild?.matches('.hb-seg')?1:0,areas:body.firstElementChild?.matches('.hb-pp-summary,.hb-sum')?1:0,shifts:body.firstElementChild?.matches('.hb-pp-day')?1:0,mileage:1,phones:1,items:body.firstElementChild?.matches('.hb-chips')?1:0};
 const parts=Array.from(body.children).slice(stay[route]||0);
 if(!parts.length)return;
 const pane=document.createElement('div');pane.className='hb-pane';pane.append(...parts);body.append(pane)
}

const reduceMotion=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
const glide='cubic-bezier(.22,1,.36,1)',quick='cubic-bezier(.2,.8,.3,1)';
const arrivals=new WeakMap();
function reveal(el,y=10,ms=280,delay=0,x=0){
 if(!el||reduceMotion())return;
 arrivals.get(el)?.cancel();
 const a=el.animate([{transform:'translate3d('+x+'px,'+y+'px,0)',opacity:0},{transform:'translate3d(0,0,0)',opacity:1}],{duration:ms,delay,easing:glide,fill:'backwards'});arrivals.set(el,a);return a
}
function cascade(els,y=8,delay=20,interval=32){
 if(reduceMotion())return;
 let n=0;for(const e of els){if(e.offsetHeight>0)reveal(e,y,295,delay+Math.min(5,n++)*interval)}
}
function openMotion(layer){
 if(reduceMotion())return;
 const find=s=>layer.querySelector(s),sheet=find('.hb-sheet');
 if(sheet){
   reveal(find('.hb-modalHead'),6,235,28);
   cascade(sheet.querySelectorAll('.hb-body > :not(.hb-calendar,.hb-choices),.hb-choices > button,.hb-sheetFoot'),10,find('.hb-calendar')?115:44,34);
   cascade(sheet.querySelectorAll('.hb-wheel-column'),13,50,37);
   reveal(find('.hb-calendar-base'),6,240,143)
 }else if(find('.hb-menu'))reveal(find('.hb-menu'),-9,215);
 else if(find('.hb-ask'))cascade(find('.hb-ask').children,7,30,30)
}
function retire(layer){
 if(!layer)return;
 const box=layer.lastElementChild;
 if(reduceMotion()||!box.matches('.hb-sheet,.hb-ask')||layer.hidden||modalStack.length){layer.remove();return}
 layer.className='hb-retired';layer.inert=true;layer.setAttribute('aria-hidden','true');
 for(const e of layer.querySelectorAll('[id]'))e.removeAttribute('id');
 layer.querySelectorAll('.hb-wheel').forEach(e=>{e.classList.remove('hb-wheel');e.classList.add('hb-wheel-away')});
 const offset=box.matches('.hb-ask')?'-50%':'0px';
 const anim=box.animate([{transform:'translateY('+offset+')',opacity:1},{transform:'translateY(calc('+offset+' + 22px))',opacity:0}],{duration:155,easing:'cubic-bezier(.3,0,.4,1)',fill:'forwards'});
 layer.firstElementChild.animate([{opacity:1},{opacity:0}],{duration:145,fill:'forwards'});
 anim.onfinish=anim.oncancel=()=>layer.remove()
}
function pagesSlide(el,old,forward){
 old.className='hb-ghost';old.setAttribute('inert','');old.querySelectorAll('[id]').forEach(x=>x.removeAttribute('id'));
 old.style.zIndex=forward?0:2;el.style.zIndex=1;
 const opts={duration:520,fill:'both'};
 const side=[],base=[];
 for(let i=0;i<=62;i++){
   const k=i/62,wt=k*.52*(2*Math.PI/.36),pos=i===62?1:1-(1+wt)*Math.exp(-wt),p=forward?pos:1-pos;
   side.push({transform:'translate3d('+((1-p)*100)+'%,0,0)'});
   base.push({transform:'translate3d('+(-30*p)+'%,0,0)',opacity:1-.58*p})
 }
 old.animate(forward?base:side,opts).onfinish=()=>old.remove();el.animate(forward?side:base,{...opts,fill:'none'});
 reveal(el.querySelector('.hb-top .hb-main'),0,240,0,forward?14:-14)
}
function viewMotion(el,old,dir){
 if(dir==='quiet'){old?.remove();return}
 const route=el.dataset.route;
 const same=old?.dataset.route===route;
 if(!reduceMotion()&&same&&dir!=='init'&&route==='shifts'&&!!old.querySelector('.hb-watch')!==!!el.querySelector('.hb-watch')&&old.querySelector('.hb-pp-day')?.textContent===el.querySelector('.hb-pp-day')?.textContent&&!!(old.querySelector('.hb-crew')||el.querySelector('.hb-crew'))){
   const open=!!old.querySelector('.hb-watch'),summary=open?old:el,detail=open?el:old;
   const code=detail.querySelector('.hb-pp-title .hb-code')?.textContent;
   const row=summary.querySelector('.hb-watch-row[data-area="'+code+'"]'),card=detail.querySelector('.hb-pp-frame>.hb-pp-card');
   if(row&&card){
     const y=(row.getBoundingClientRect().top-card.getBoundingClientRect().top)/scale;
     const target=open?card:row;
     target.style.zIndex=2;target.style.position='relative';
     target.animate([{transform:'translateY('+(open?y:-y)+'px)',opacity:.55},{transform:'translateY(0)',opacity:1}],{duration:375,easing:glide}).onfinish=()=>{target.style.zIndex='';target.style.position=''};
   }
   if(open){
     reveal(el.querySelector('.hb-area-bar'),-8,260,32);
     reveal(el.querySelector('.hb-crew'),20,325,70);
     reveal(el.querySelector('.hb-all-areas'),0,255,36,9);
   }else cascade([...el.querySelectorAll('.hb-watch-row')].filter(e=>e!==row),9,15,28);
   old.remove();return
 }
 const move=!!old&&['next','prev'].includes(dir)&&!reduceMotion();
 if(move)pagesSlide(el,old,dir==='next');
 if(!reduceMotion()&&route==='shifts'){
   const next=el.querySelector('.hb-area-key[aria-pressed=true]'),before=old?.querySelector('.hb-area-key[aria-pressed=true]');
   if(same&&next&&before&&!dir){
     slideSelection(el,before,next);
     const dir=next.offsetLeft>before.offsetLeft?1:-1;
     reveal(el.querySelector('.hb-pp-frame>.hb-pp-card'),0,260,0,dir*16);
     cascade(el.querySelectorAll('.hb-pp-duty'),10,32,40)
   }
   if(el.querySelector('.hb-watch'))cascade(el.querySelectorAll('.hb-watch-row'),10,move?85:0,32)
 }
 if(!reduceMotion()&&same&&!dir&&['phone','item','person','deadlines','car','contract','garage','phones','payroll','salary','people','rents','carPayments','items','repairs','mileage','history'].includes(route)){
   const active='.hb-seg button[aria-selected=true],.hb-chips button[aria-selected=true]';
   const before=old.querySelector(active),next=el.querySelector(active);
   if(before&&next&&before.textContent!==next.textContent){
     slideSelection(el,before,next);
     const list=el.querySelector('.hb-pane,.hb-pp-list');
     if(list)reveal(list,0,270,0,next.offsetLeft>before.offsetLeft?16:-16)
   }
 }
 if(!reduceMotion()&&route==='car'&&(!same||dir==='init'||!old.querySelector('.hb-auto-picture'))){
   reveal(el.querySelector('.hb-auto-art'),0,395,move?96:35,-13);
   const rail=el.querySelector('.hb-limit-track b');
   if(rail)rail.animate([{transform:'translateX(-100%)'},{transform:'translateX(0)'}],{duration:490,delay:move?120:50,easing:glide,fill:'backwards'});
   if(!same||dir==='init')cascade(el.querySelectorAll('.hb-dossier>.hb-card'),7,move?70:0,32)
 }
 if(!reduceMotion()&&route==='phones'){
   const list='.hb-handset-line,.hb-mobile-list .hb-entry';
   if(!same||dir==='init'){
     reveal(el.querySelector('.hb-sum'),6,245,move?65:0);
     cascade(el.querySelectorAll(list),6,move?100:30,24)
   }else if(dir==='update'){
     const prev=new Map([...old.querySelectorAll('[data-unit]')].map(n=>[n.dataset.unit,n]));
     for(const row of el.querySelectorAll('[data-unit]')){
       if(prev.get(row.dataset.unit)?.textContent===row.textContent)continue;
       reveal(row.querySelector('.hb-main'),6,240);
       reveal(row.querySelector('.hb-sim-action,.hb-sim-bad'),0,255,20,9)
     }
     const prior=old.querySelectorAll('.hb-sum dd');
     el.querySelectorAll('.hb-sum dd').forEach((n,i)=>{if(n.textContent!==prior[i]?.textContent)reveal(n,6,245)})
   }
 }
 if(!reduceMotion()&&route==='cars'&&(!same||dir==='init')){
   cascade(el.querySelectorAll('.hb-cfleet,.hb-fleet-board .hb-overview-link,.hb-fb-docs,.hb-fb-rent'),6,move?60:8,32);
 }
 if(!reduceMotion()&&route==='repairs'&&(!same||dir==='init')){
   cascade(el.querySelectorAll('.hb-shop-job,.hb-shop-empty,.hb-shop-history>.hb-head,.hb-shop-entry'),7,move?75:16,38)
 }
 if(!reduceMotion()&&route==='mileage'){
   const prevMonth=old?.querySelector('.hb-cmonth span')?.textContent,month=el.querySelector('.hb-cmonth span')?.textContent;
   if(!same||dir==='init'||month!==prevMonth){
     cascade(el.querySelectorAll('.hb-trip,.hb-km-empty'),9,move?85:0,32);
     for(const [i,tile] of [...el.querySelectorAll('.hb-trip-value')].slice(0,4).entries())reveal(tile,6,315,(move?138:55)+i*36);
   }
 }
 if(!reduceMotion()&&['visas','deadlines'].includes(route)&&(!same||dir==='init')){
   cascade(el.querySelectorAll('.hb-pane>.hb-card'),11,move?90:5,42)
 }
 if(!reduceMotion()&&same&&dir==='update'){
   const before=new Map([...old.querySelectorAll('[data-record]')].map(e=>[e.dataset.record,e]));
   for(const node of el.querySelectorAll('[data-record]')){
     const source=before.get(node.dataset.record);
     if(!source)continue;
     const dist=(source.getBoundingClientRect().top-node.getBoundingClientRect().top)/scale;
     if(source.textContent!==node.textContent)reveal(node.querySelector('.hb-datebtn'),-9,260,65);
     if(Math.abs(dist)>1&&Math.abs(dist)<500)node.animate([{transform:'translateY('+dist+'px)',opacity:.6},{transform:'translateY(0px)',opacity:1}],{duration:320,easing:glide})
   }
 }
 if(old&&!move)old.remove()
}
function slideSelection(el,a,b){
 if(!a||!b||a.offsetLeft===b.offsetLeft)return;
 const from=a.getBoundingClientRect(),to=b.getBoundingClientRect(),base=el.getBoundingClientRect();
 const lens=document.createElement('span');lens.className='hb-selection-motion';lens.setAttribute('aria-hidden','true');
 lens.style.cssText='left:'+(to.left-base.left)/scale+'px;top:'+(to.top-base.top)/scale+'px;width:'+to.width/scale+'px;height:'+to.height/scale+'px';
 el.append(lens);
 lens.animate([{opacity:.86,transform:'translateX('+(from.left-to.left)/scale+'px)'},{opacity:.75,offset:.46},{opacity:0,transform:'translateX(0px)'}],{duration:335,easing:glide}).onfinish=()=>lens.remove()
}

function linked(kind,id){return ({salary:person,payHistory:person,payAdvance:person,person,car,phone:device,item:thing,rent:key=>S.rents.find(x=>x.id===key),contract:key=>S.contracts.find(x=>x.id===key)})[kind]?.(id)}
function available(r){return !['car','person','phone','item','rent','contract','salary','payHistory','payAdvance'].includes(r.route)||!!linked(r.route,r.p.id)}
function cleanRoutes(){for(const st of new Set([stack,...Object.values(tabStacks)]))for(let i=st.length-1;i>=1;i--)if(!available(st[i]))st.splice(i,1)}
/* Запись — на сервере: он проверяет, пишет в журнал и отвечает свежим
   состоянием. Страница меняется только вместе с ним. Не дошло — форма стоит
   открытой, как была, а повтор едет с тем же op_id и второй раз не пишет.
   С записью едут версии того, что нарисовано (drawn), а не свежего состояния:
   под открытой формой оно уже новое, а человек видит прежнее. Взять свежие —
   значит молча затереть правку другого. */
const newId=()=>Array.from(crypto.getRandomValues(new Uint8Array(12)),b=>b.toString(16).padStart(2,'0')).join('');
let saving=false,attempt=null,drawn={};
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
 const seen=drawn;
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
 owner_only:'Это может только владелец',person_used:'По человеку уже есть записи',blocked:'Вход закрыт',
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
pages.done=({h,pairs,invite})=>page('Готово',card('',`<div class="hb-done"><span class="hb-mark">${icon('check',34)}</span><h2>${esc(h.title)}</h2><p class="hb-sub">${date(h.day)} · ${h.time}</p></div><div class="hb-pairs">${pairs.map(([k,v],i)=>'<div style="animation-delay:'+i*40+'ms"><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>').join('')}</div>`+(invite?api.staffInvite(invite):'')),{foot:canUndo(h)?pair(btn('Вернуть',()=>undo(h),'second'),btn('Готово',back)):btn('Готово',back)});
function historyText(h,key){
 let label=h.text;
 for(const x of S.people.filter(x=>x.left&&key!=='person:'+x.id))label=hideName(label,x.name);
 return esc(label)
}
function histCard(kind,id){
 const key=kind+':'+id,items=S.history.filter(h=>h.keys.includes(key)).slice(0,3);
 return card('',row('История','',()=>go('history',{key}),'',icon('history'))+items.map(h=>row(historyText(h,key),date(h.day)+' · '+h.time+' · '+esc(h.by),()=>go('history',{key}))).join(''))
}
function histOpen(k){
 const [route,id]=keyOf(k);
 if(route==='area')return go('areas',{area:id});
 if(route==='archive'||route==='person'&&person(id)?.left)return external('Архив уехавших');
 if(route==='line')return go('phones');
 if(!available({route,p:{id}}))return flash('Запись отменена');
 return go(route,{id})
}
function histEntry(h){
 const [kind,id]=keyOf(h.keys[0]||'');
 const subject=linked(kind,id);
 const open=(subject&&!subject.removed||['archive','area','line'].includes(kind))?()=>histOpen(h.keys[0]):null;
 const action=canUndo(h)?act('Вернуть',()=>undo(h)):'';
 return '<div class="hb-entry">'+row(historyText(h,cur().p.key),h.time+' · '+esc(person(h.by)?.left?'Уехавший':h.by),open)+action+'</div>'
}
const nextMonth=(m,d)=>new Date(Date.UTC(+m.slice(0,4),+m.slice(5,7)-1+d,1)).toISOString().slice(0,7);
const monthName=m=>months[+m.slice(5,7)-1]+' '+m.slice(0,4);
function monthSwitch(p,first){
 const m=p.month||TODAY.slice(0,7),last=TODAY.slice(0,7),low=first||p.first||'2026-01';
 const update=d=>{const n=nextMonth(m,d);if(n>last||n<low)return;p.month=n;render()};
 let start;
 return `<div class="hb-month" ${on(e=>start=[e.touches[0].clientX,e.touches[0].clientY],'touchstart')} ${on(e=>{const t=e.changedTouches[0],dx=t.clientX-start[0];if(start[0]>24&&Math.abs(dx)>40&&Math.abs(t.clientY-start[1])<Math.abs(dx))update(dx>0?-1:1)},'touchend')}><button aria-label="Предыдущий месяц" ${on(m<=low?null:()=>update(-1))}>${icon('left')}</button>${monthName(m)}<button aria-label="Следующий месяц" ${on(m>=last?null:()=>update(1))}>${icon('right')}</button></div>`
}
pages.history=p=>{
 const filter=p.filter||'Все',all=histMonth(p),rows=(all||[]).filter(h=>(!p.key||h.keys.includes(p.key))&&(filter==='Все'||filter===h.group));
 const days=[...new Set(rows.map(h=>h.day))];
 const [k,id]=keyOf(p.key||''),s=linked(k,id);
 const sub=[s?.name||s?.plate||s?.model,'Сегодня · '+rows.filter(h=>h.day===TODAY).length].filter(Boolean).join(' · ');
 return page('История',monthSwitch(p)+chips(['Все','Команда','Машины','Телефоны','Сроки','Прочее'],filter,v=>{p.filter=v;render()})+(days.length?days.map(d=>{const items=rows.filter(h=>h.day===d);return card(date(d),items.map(histEntry).join(''),items.length)}).join(''):all?empty('изменений нет','history'):p.miss?failed():bones(5)),{sub:esc(sub)})
};

function wheel(initial,save){
 const values=(initial||TODAY).split('-').map(Number).reverse(),low=Math.min(1950,values[2]),high=Math.max(2050,values[2]);
 const years=Array.from({length:high-low+1},(_,i)=>low+i);
 const title=['День','Месяц','Год'],idx=[values[0]-1,values[1]-1,values[2]-low],step=44;
 const maxDay=()=>new Date(Date.UTC(years[idx[2]],idx[1]+1,0)).getUTCDate();
 const opts=[[],months,years],loops=[2,4,0];
 const markup='<div class="hb-calendar"><div class="hb-drumset"><div class="hb-lens" aria-hidden="true"></div>'+title.map((s,i)=>'<div class="hb-wheel-column"><div class="hb-unit">'+s+'</div><div class="hb-drum"><div class="hb-wheel" tabindex="0" role="listbox" aria-label="'+s+'"></div></div></div>').join('')+'</div><div class="hb-calendar-base">'+icon('calendar',17)+'<span class="hb-selected-date" aria-live="polite"></span><span class="hb-dayword"></span></div></div>';
 const start=()=>{
   const owner=dialogs.lastElementChild,els=[...owner.querySelectorAll('.hb-wheel')],prev=[],reset=[],activePointer=[],motions=[],tracking=[];
   const dateLabel=owner.querySelector('.hb-selected-date'),dayword=owner.querySelector('.hb-dayword');
   const count=i=>opts[i].length,at=i=>Math.max(0,Math.min(els[i].children.length-1,Math.round(els[i].scrollTop/step)));
   function populate(i){
     const n=count(i),el=els[i];
     el.innerHTML=Array.from({length:(1+loops[i]*2)*n},(_,k)=>'<button role="option" tabindex="-1" id="hb-opt-'+i+'-'+k+'"><span>'+opts[i][k%n]+'</span></button>').join('');
     el.scrollTop=(loops[i]*n+idx[i])*step;
     select(i,loops[i]*n+idx[i])
   }
   function select(i,k){
     const el=els[i],next=el.children[k];
     if(!next||next===prev[i])return;
     prev[i]?.removeAttribute('aria-selected');prev[i]=next;next.setAttribute('aria-selected','true');el.setAttribute('aria-activedescendant',next.id)
   }
   function publish(direction=0){
     if(count(0)!==maxDay()){
       idx[0]=Math.min(idx[0],maxDay()-1);opts[0]=Array.from({length:maxDay()},(_,i)=>i+1);populate(0)
     }
     const iso=[years[idx[2]],String(idx[1]+1).padStart(2,'0'),String(idx[0]+1).padStart(2,'0')].join('-');
     if(dateLabel.dataset.iso===iso)return;
     dateLabel.dataset.iso=iso;dateLabel.textContent=(idx[0]+1)+' '+genitive[idx[1]]+' '+years[idx[2]];
     dayword.textContent=['воскресенье','понедельник','вторник','среда','четверг','пятница','суббота'][new Date(iso+'T12:00:00Z').getUTCDay()];
     save(iso);
     if(direction){reveal(dateLabel,6*direction,175);reveal(dayword,4*direction,160)}
   }
   function center(i){
     clearTimeout(reset[i]);reset[i]=setTimeout(()=>{
       const el=els[i];
       if(!el.isConnected||!el.clientHeight||activePointer[i])return;
       const k=loops[i]*count(i)+idx[i];
       if(Math.abs(el.scrollTop-k*step)>.55){el.scrollTop=k*step;select(i,k)}
     },130)
   }
   function update(i){
     const el=els[i];if(!el.clientHeight)return;
     const k=at(i),j=k%count(i),old=prev[i]?.offsetTop??0;
     select(i,k);
     if(idx[i]!==j){idx[i]=j;publish(el.children[k].offsetTop>old?1:-1)}
     center(i)
   }
   function choose(i,k){
     const el=els[i],n=count(i),j=Math.max(0,Math.min(el.children.length-1,k)),diff=j*step-el.scrollTop;
     for(const a of motions[i]||[])a.cancel();motions[i]=[];
     idx[i]=j%n;el.scrollTop=j*step;select(i,j);publish(Math.sign(diff));center(i);
     if(reduceMotion()||!diff)return;
     for(let u=Math.max(0,j-3);u<=Math.min(j+3,el.children.length-1);u++){
       const text=el.children[u].firstElementChild;
       motions[i].push(text.animate([{transform:'translateY('+Math.max(-88,Math.min(88,diff))+'px)'},{transform:'translateY(0)'}],{duration:270,easing:glide}))
     }
   }
   opts[0]=Array.from({length:maxDay()},(_,i)=>i+1);
   els.forEach((el,i)=>{
     populate(i);
     el.addEventListener('scroll',()=>update(i),{passive:true});
     let cancelClick=false;
     el.addEventListener('pointerdown',e=>{
       if(e.button!==0||!e.isPrimary)return;
       activePointer[i]=true;clearTimeout(reset[i]);cancelClick=false;
       if(e.pointerType==='mouse')tracking[i]={id:e.pointerId,y:e.clientY,top:el.scrollTop,t:performance.now(),v:0,prevY:e.clientY}
     });
     el.addEventListener('pointermove',e=>{
       const a=tracking[i];if(!a||e.pointerId!==a.id)return;
       const dy=(a.y-e.clientY)/scale;
       if(!cancelClick&&Math.abs(dy)<4)return;
       if(!cancelClick){el.setPointerCapture(a.id);el.style.scrollSnapType='none';cancelClick=true}
       const now=performance.now();
       a.v=(a.prevY-e.clientY)/scale/Math.max(8,now-a.t);a.t=now;a.prevY=e.clientY;
       el.scrollTop=a.top+dy;update(i)
     });
     const up=e=>{
       const a=tracking[i];activePointer[i]=false;tracking[i]=null;
       if(a&&cancelClick){
         const velocity=performance.now()-a.t>70?0:Math.min(2,Math.max(-2,a.v));
         const k=Math.round((el.scrollTop+velocity*45)/step);
         el.style.scrollSnapType='';choose(i,k)
       }else center(i)
     };
     el.addEventListener('pointerup',up);el.addEventListener('pointercancel',up);
     el.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse'&&!el.hasPointerCapture(e.pointerId)&&tracking[i])up(e)});
     el.addEventListener('click',e=>{
       if(cancelClick){cancelClick=false;return}
       const b=e.target.closest('button');if(b)choose(i,Array.prototype.indexOf.call(el.children,b))
     });
     el.onkeydown=e=>{
       const pos=at(i),stepKey={ArrowUp:pos-1,ArrowDown:pos+1,PageUp:pos-5,PageDown:pos+5,Home:loops[i]*count(i),End:(loops[i]+1)*count(i)-1};
       if(Object.hasOwn(stepKey,e.key)){e.preventDefault();choose(i,stepKey[e.key])}
     }
   });
   publish();
   owner.querySelector('.hb-sheetFoot')?.addEventListener('click',()=>els.forEach((e,i)=>update(i)),true)
 };
 return {markup,start}
}
function pickDate(t,iso,fn){let d=iso;const w=wheel(iso,s=>d=s);sheet(t,w.markup,btn('Готово',()=>{closeModal();fn(d)}));w.start()}
const dueTitles=['Срок вышел','Скоро','Позже','Срок не записан','За пределами ОАЭ'];
function records(kind,obj,all=false){
 const fields=kind==='person'?['Виза','Паспорт','Emirates ID',...(obj.role==='Водитель'?['Права']:[])]:kind==='car'?['Страховка','Пассинг']:[obj.group==='Жильё'?'Договор':'Срок'];
 return fields.map(key=>{
 const info={date:'',days:key==='Виза'?14:30,note:'',outside:false,...obj.terms?.[key]},n=info.date?daysBetween(TODAY,info.date):null;
 const outside=info.outside||(kind==='person'&&info.date&&obj.terms?.Виза?.outside);
 const group=outside?4:n==null?3:n<0?0:n<=info.days?1:2;
 const remaining=group===4?'за пределами ОАЭ':n==null?'срок не записан':n===0?'сегодня':(n<0?'срок вышел · ':'через ')+Math.abs(n)+' '+plural(Math.abs(n),'день','дня','дней');
 return {kind,obj,key,info,n,group,remaining,name:obj.name||obj.plate||obj.model,color:group<2?(n<=3?'bad':'gold'):''}
 }).filter(r=>all||r.info.date||['Виза','Страховка','Пассинг'].includes(r.key))
}
function deadlines(filter='Все',visas=false){
 const all=[...active().flatMap(x=>records('person',x)),...S.cars.filter(x=>!x.removed).flatMap(x=>records('car',x)),...S.items.filter(x=>!x.removed).flatMap(x=>records('item',x))];
 return all.filter(r=>(!visas||r.key==='Виза')&&(filter==='Все'||filter===({person:'Команда',car:'Машины',item:'Прочее'})[r.kind])).sort((a,b)=>a.group-b.group||(a.n??Infinity)-(b.n??Infinity)||a.name.localeCompare(b.name,'ru'))
}
const urgent=()=>deadlines().filter(r=>r.group<2);
function visaTag(id){const v=records('person',person(id),true)[0];return v.color==='bad'?'виза · '+(v.n<0?'срок вышел':v.remaining.replace('через ','')):''}
function dueEdit(r){
 const {key,obj,kind,info,name}=r;const data=copy(info),max=key==='Виза'?14:30;
 let owner;
 const w=wheel(data.date,d=>{data.date=d;showTerm()});
 const note='<label class="hb-field hb-memo"><span>'+icon('edit',16)+'Заметка</span><input id="hb-note" type="text" autocomplete="off" maxlength="80" value="'+esc(info.note)+'"></label>';
 const outside=key==='Виза'?'<button class="hb-outside" aria-pressed="'+!!data.outside+'" '+on(e=>{data.outside=!data.outside;e.currentTarget.setAttribute('aria-pressed',String(data.outside));showTerm()})+'>'+icon('globe',18)+'За пределами ОАЭ<span><i>'+icon('check',13)+'</i></span></button>':'';
 function showTerm(){
   if(!owner)return;
   const node=owner.querySelector('.hb-term-state'),n=daysBetween(TODAY,data.date);
   const v=data.outside?'за пределами ОАЭ':!n?'сегодня':(n<0?'срок вышел · ':'через ')+Math.abs(n)+' '+plural(Math.abs(n),'день','дня','дней');
   node.dataset.tone=data.outside?'':n<=3?'bad':n<=+owner.querySelector('#hb-remind').value?'gold':'good';
   if(v!==node.textContent){node.textContent=v;reveal(node,5,170)}
 }
 function save(clear=false){
   if(clear){data.date='';data.outside=false}
   data.note=owner.querySelector('#hb-note').value.trim();const input=owner.querySelector('#hb-remind');
   data.days=Number(input.value);
   if(clear&&(!Number.isInteger(data.days)||data.days<3||data.days>max))data.days=info.days;
   if(!Number.isInteger(data.days)||data.days<3||data.days>max){input.setAttribute('aria-invalid','true');input.focus();return}
   if(JSON.stringify(data)===JSON.stringify(info)){closeModal();return}
   write('due.set',{key:kind+':'+obj.id+':'+key,...data})
 }
 const control=(k,step)=>'<button type="button" aria-label="'+(step===1?'На день больше':'На день меньше')+'" '+on(()=>{
   const el=owner.querySelector('#hb-remind');el.value=Math.max(3,Math.min(max,Math.round(+el.value)+step));el.oninput();reveal(el,-step*7,180)
 })+'>'+icon(k,17)+'</button>';
 const reminder='<div class="hb-remind"><label for="hb-remind">'+icon('bell',18)+'Напомнить за</label><div class="hb-stepper">'+control('minus',-1)+'<input type="number" inputmode="numeric" id="hb-remind" min="3" max="'+max+'" value="'+data.days+'"><span></span>'+control('plus',1)+'</div></div>';
 const header='<span class="hb-docstamp">'+icon(key==='Виза'?'visa':key==='Страховка'?'shield':'doc',23)+'</span><span class="hb-term-title">'+esc(key+' · '+name)+'<span class="hb-term-state" role="status"></span></span>';
 owner=sheet(header,w.markup+'<div class="hb-edit-group">'+reminder+outside+'</div>'+note,info.date?pair(btn('Убрать дату',()=>save(true),'second'),btn('Сохранить',()=>save())):btn('Сохранить',()=>save()));
 w.start();
 const n=owner.querySelector('#hb-remind');n.onfocus=()=>n.select();n.oninput=()=>{
   const v=+n.value;n.nextElementSibling.textContent=plural(v,'день','дня','дней');n.setAttribute('aria-invalid',String(v<3||v>max||!Number.isInteger(v)));
   n.previousElementSibling.disabled=v<=3;n.nextElementSibling.nextElementSibling.disabled=v>=max;showTerm()
 };n.oninput();
}
function dueRow(r,mode){
 const {info,key,obj,name,kind,remaining,color}=r;
 const label=mode==='card'?key:mode==='visa'?name:name+' · '+(key==='Emirates ID'?key:key.toLowerCase());
 const sub=[mode==='visa'?[obj.role,districts(obj)].filter(Boolean).join(' · '):'',remaining,info.days!==(key==='Виза'?14:30)?'за '+info.days+' '+plural(info.days,'день','дня','дней'):'',info.note].filter(Boolean);
 const base=`<div class="hb-main"><div class="hb-name">${esc(label)}</div><div class="hb-sub">${sub.map(x=>'<span class="'+(x===remaining&&color==='bad'?'hb-bad':'')+'">'+esc(x)+'</span>').reduce((s,t,i)=>s+(i&&(i>1||mode!=='visa')?' · ':'')+t,'')}</div></div>`;
 const main=mode==='card'?base:'<button class="hb-main hb-subject" '+on(()=>go(kind,{id:obj.id,...kind==='person'?{panel:'Документы'}:kind==='car'?{section:'docs'}:{}}))+'>'+(mode==='visa'?face(name):'')+base+chev()+'</button>';
 return '<div class="hb-row hb-due" data-record="'+esc(kind+':'+obj.id+':'+key)+'">'+main+`<button class="hb-datebtn hb-${color||'usual'}" ${on(()=>dueEdit(r))}>${icon(info.date?'calendar':'plus',15)}${info.date?date(info.date):'Записать'}</button></div>`
}
function dueCard(kind,id){
 const obj=({person,car,item:thing})[kind](id);
 return card('Сроки',records(kind,obj,true).map(r=>dueRow(r,'card')).join(''))
}
function duePage(p,visas){
 const filter=p.filter||'Все',all=deadlines(filter,visas),count=all.filter(r=>r.group<2).length;
 const head=visas||p.scope?'':seg(['Все','Команда','Машины','Прочее'],filter,v=>{p.filter=v;render()});
 const groups=(visas?[0,1,2,4,3]:[0,1,2,3,4]).map(i=>{
 const rows=all.filter(r=>r.group===i);if(!rows.length)return '';
 const content=()=>rows.map(r=>dueRow(r,visas?'visa':'list')).join('');
 if(i===3&&!visas)return '<section class="hb-card" id="hb-missing"><button class="hb-head hb-folder" aria-expanded="'+!!p.expanded+'" '+on(()=>{p.expanded=!p.expanded;render();if(p.expanded)jump('hb-missing')})+'><h2>'+dueTitles[i]+'</h2><span>'+rows.length+'</span>'+icon(p.expanded?'up':'down',15)+'</button>'+(p.expanded?content():'')+'</section>';
 return card((visas?icon(['alert','clock','calendar','doc','globe'][i],17):'')+dueTitles[i],content(),rows.length)
 }).join('');
 const title=visas?'Визы':p.scope?'Документы':'Сроки';
 return page(title,p.fail?failed():head+(!count&&!visas?empty('сроков нет','calendar'):'')+groups,{sub:p.fail?'':'Требуют внимания · '+count})
}
pages.deadlines=p=>duePage(p,false);pages.visas=p=>duePage(p,true);

const visibleDevices=()=>S.phones.filter(t=>!t.removed),visibleItems=()=>S.items.filter(i=>!i.removed),assetGroups=['Планшеты','Ключи','Жильё','Другое'];
const holderName=id=>person(id)?.left?'не вернули':person(id)?.name||car(id)?.plate||id;
const holderKey=id=>person(id)?'person:'+id:area(id)?'area:'+id:car(id)?'car:'+id:'';
const visitHolder=id=>person(id)?.left||id==='Офис'?null:()=>person(id)?go('person',{id}):car(id)?go('car',{id}):go('areas',{area:id});
const holderList=x=>x.holders?x.holders:x.holder?[x.holder]:[];
const sinceTitle=x=>x.since?'с '+date(x.since):'';
const assetTitle=x=>x.name||x.model||'модель не записана';
const assetKind=x=>x.holders?'item':'phone';
const descAsset=x=>holderList(x).map(holderName).join(', ')||x.status||'свободно';
const aKeys=x=>[assetKind(x)+':'+x.id,...holderList(x).map(holderKey)];
const aGroup=x=>x.holders?'Прочее':'Телефоны';
const actionBox=h=>'<div class="hb-assetActs">'+h+'</div>';
function validNumber(v,id){const norm=normalize(v);return /^\+?[\d ()-]+$/.test(v)&&norm.length>=5&&![...visibleDevices(),...S.lines].some(x=>x.id!==id&&normalize(x.number)===norm)}
function assetFields(x,isItem){
 if(!isItem)return field('Модель','hb-modelField',x.model)+field('Номер','hb-numberField',x.number,'tel',24)+field('Заметка','hb-assetNote',x.note,'text',80);
 return field('Название','hb-nameField',x.name)+field('Номер или адрес','hb-addressField',x.address)+field('Заметка','hb-assetNote',x.note,'text',80)
}
const itemGroups=()=>[...new Set([...assetGroups,...S.items.map(x=>x.group).filter(Boolean)])];
const itemGroupIcon=g=>icon(g==='Ключи'?'key':g==='Жильё'?'house':g==='Планшеты'?'tablet':'box',20);
const tidyGroup=s=>s.trim().replace(/\s+/gu,' ');
const groupKey=s=>tidyGroup(s).normalize('NFC').toLocaleLowerCase('ru').replace(/ё/g,'е');
function assetEditor(isItem,x,selectedGroup=''){
 let group=x?.group||selectedGroup;const kind=isItem?'item':'phone',fresh=!x,selectGroup=fresh&&isItem;
 const title=fresh?(isItem?'Новая вещь':'Новый аппарат'):(isItem?'Данные вещи':'Данные аппарата');
 const groups=selectGroup?itemGroups():[];
 let draft='',grid,addButton,nameField;
 function enable(){addButton.disabled=!group||!nameField.value.trim()}
 function labels(){return draft?[...groups,draft]:groups}
 function select(value){
  group=value;
  const names=labels();
  [...grid.children].forEach((el,i)=>el.setAttribute('aria-pressed',String(names[i]===group)));
  enable()
 }
 function groupButtons(){
  const rows=visibleItems();
  return labels().map(g=>'<button class="hb-item-group" aria-label="'+esc(g)+'" aria-pressed="'+(group===g)+'" '+on(()=>select(g))+'><span class="hb-group-icon">'+itemGroupIcon(g)+'</span><span>'+esc(g)+'</span><span class="hb-group-status"><b>'+rows.filter(x=>x.group===g).length+'</b>'+icon('check',14)+'</span></button>').join('')
 }
 function createGroup(){
  const panel=sheet('Новая группа',field('Название группы','hb-group-name','','text',32),btn('Выбрать',choose));
  const input=panel.querySelector('input'),confirm=panel.querySelector('.hb-sheetFoot button');
  confirm.disabled=true;
  input.oninput=()=>{confirm.disabled=!tidyGroup(input.value)};
  input.onkeydown=e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();choose()}};
  function choose(){
   const label=tidyGroup(input.value);
   if(!label)return;
   const existing=labels().find(x=>groupKey(x)===groupKey(label));
   closeModal();
   if(!existing){draft=label;grid.innerHTML=groupButtons();bind(grid)}
   select(existing||draft);
   const el=grid.querySelector('[aria-pressed=true]');
   el.focus({preventScroll:true});el.scrollIntoView({block:'nearest'})
  }
 }
 const box=selectGroup?'<section class="hb-group-choice"><div class="hb-group-title"><h3>Группа</h3><button '+on(createGroup)+'>'+icon('plus',16)+'Создать группу</button></div><div class="hb-group-grid" role="group" aria-label="Группа">'+groupButtons()+'</div></section>':'';
 function save(){
 if(selectGroup&&!group)return;
 const a=$(isItem?'#hb-nameField':'#hb-modelField'),b=$(isItem?'#hb-addressField':'#hb-numberField'),name=a.value.trim(),v=b.value.trim(),note=$('#hb-assetNote').value.trim();
 if(!name){a.setAttribute('aria-invalid','true');a.focus();return}
 if(!isItem&&(v||fresh||x.number)&&!validNumber(v,x?.id)){b.setAttribute('aria-invalid','true');b.focus();numberSays(v);return}
 const attrs=isItem?{name,address:v,note,group}:{model:name,number:v,note};
 const changes=x?Object.entries(attrs).filter(([k,z])=>x[k]!==z).map(([k,z])=>(x[k]||'—')+' → '+(z||'—')):[];
 if(!fresh&&!changes.length){closeModal();return}
 write(kind+(fresh?'.add':'.edit'),fresh?attrs:{id:x.id,...attrs},fresh?{push:true,pairs:true}:{})
 }
 const deletion=fresh?'':'<div class="hb-card"><button class="hb-remove-asset" '+on(()=>removeAsset(x))+'>'+icon('trash',18)+'Убрать из списка'+chev()+'</button></div>';
 const layer=sheet(title,box+assetFields(x||{},isItem)+deletion,btn(fresh?'Добавить':'Сохранить',save));
 if(selectGroup){
  layer.classList.add('hb-new-item');
  grid=layer.querySelector('.hb-group-grid');addButton=layer.querySelector('.hb-sheetFoot button');nameField=layer.querySelector('#hb-nameField');
  nameField.oninput=enable;enable();
  if(group)grid.querySelector('[aria-pressed=true]')?.scrollIntoView({block:'nearest'})
 }
}
function removeAsset(x){
 ask('Убрать из списка?',row(esc(assetTitle(x)),esc(x.number||x.group))+pair(btn('Отмена',closeModal,'second'),btn('Убрать',()=>{
 write(isItemOf(x)+'.remove',{id:x.id},{pop:1})
 },'danger')))
}
function returnAsset(x,id){
 const old=holderName(id);
 const perform=()=>write('item.take',{id:x.id,from:id});
 ask('Забрать?',row(esc(assetTitle(x)),esc(old))+pair(btn('Отмена',closeModal,'second'),btn('Забрать',perform)))
}
function transfer(x,id){
 if(!x.holders)return assignPhone(x,id);
 const label=assetTitle(x),who=holderName(id),was=descAsset(x),afterText=(x.holders?.length?was+', ':'')+who;
 const facts=[['Откуда',was],['Кому',who],['С какого дня',date(TODAY)]];
 const submit=()=>{
 write('item.give',{id:x.id,to:id},{pairs:true})
 };
 sheet('Выдать',card('',row(esc(label),esc(x.number||x.group),null,'',icon(x.holders?'box':'phone')))+card('',facts.map(([k,v])=>row(k,'',null,'<span class="hb-assetValue">'+esc(v)+'</span>')).join('')),btn('Выдать',submit))
}
function holderPicker(x){
 if(!x.holders)return choosePhoneRecipient(x);
 const living=x.group==='Жильё',existing=holderList(x);
 const people=active().filter(u=>!existing.includes(u.id)&&(x.holders||!phoneOf(u.id)));
 const holders=people.map(u=>row(esc(u.name),esc(u.role+' · '+districts(u)),()=>transfer(x,u.id),'',face(u.name))).join('');
 const places=living?'':card('Районы',S.areas.map(a=>row(esc(a.name),esc(opName(a)),()=>transfer(x,a.id),'',code(a.id))).join(''),S.areas.length)+card('',row('Офис','',()=>transfer(x,'Офис'),'',icon('house')));
 const cars=S.cars.filter(c=>!c.removed);
 const other=x.holders&&!living?card('Машины',cars.map(c=>row(esc(c.plate),esc(c.model),()=>transfer(x,c.id),'',icon('car'))).join(''),cars.length):'';
 sheet(living?'Заселить':'Кому выдать',card('Команда',holders||empty('никого нет','people'),people.length)+places+other)
}
function setStatus(x,v){
 const old=descAsset(x);
 function submit(){
 const note=$('#hb-cause')?.value.trim()||'';
 write('phone.status',{id:x.id,status:v,note})
 }
 if(v==='свободен')return submit();
 sheet(v==='сломан'?'Сломан':'Потерян',card('',row(esc(assetTitle(x)),esc(old)))+field('Заметка','hb-cause','','text',80),btn('Сохранить',submit))
}
function assetProfile(x,p){
 if(!x||x.removed)return page('Карточка',empty('убрано из списка'));
 const isItem=!!x.holders,living=x.group==='Жильё',holders=holderList(x);
 const state=x.status||(!holders.length?'свободно':living?'занято':'на руках'),bad=['сломан','потерян'].includes(state);
 const info=card('Состояние',row(state,sinceTitle(x),null,'',isItem?itemGroupIcon(x.group):icon('phone'),bad?'hb-bad':'')+(x.note?row('Заметка',esc(x.note)):''));
 const people=holders.map(id=>{
 const d=x.joined?.[id]||x.since;
 return row(esc(holderName(id)),[person(id)&&!person(id).left?districts(person(id)):'',d?'с '+date(d):''].filter(Boolean).join(' · '),visitHolder(id),'',icon(area(id)?'hub':car(id)?'car':'user'))+(living?actionBox(btn('Забрать',()=>returnAsset(x,id),'second')):'')
 }).join('');
 const rel=holders.length?card(living?'Жильцы':'У кого',people,holders.length):'';
 const prev=x.prev.filter(h=>!person(h.id)?.left);
 const history=card('Кто держал раньше',prev.length?prev.map(h=>row(esc(holderName(h.id)),(h.start?date(h.start)+' — ':'до ')+date(h.end),visitHolder(h.id))).join(''):row('нет записей'),prev.length);
 const actions=holders.length&&!living?btn('Забрать',()=>returnAsset(x,holders[0])):btn(living?'Заселить':'Выдать',()=>holderPicker(x));
 
 const tabs=['Карточка','История'];
 const controls=seg(tabs,p.past?tabs[1]:tabs[0],label=>{p.past=label===tabs[1];render()});
 const block=p.past?history+histCard(assetKind(x),x.id):info+rel+dueCard('item',x.id);
 return page(esc(assetTitle(x)),controls+'<div class="hb-pane">'+block+'</div>',{sub:esc(isItem?[x.group,x.address].filter(Boolean).join(' · '):x.number),act:act(icon('edit',17),()=>assetEditor(isItem,x)),foot:actions})
}
function editLine(l){
 sheet('Линия '+l.label,field('Номер','hb-lineNum',l.number,'tel',24),btn('Сохранить',()=>{
 const input=$('#hb-lineNum'),v=input.value.trim();if(!validNumber(v,l.id)){input.setAttribute('aria-invalid','true');input.focus();numberSays(v);return}
 if(v===l.number)return closeModal();
 write('line.set',{id:l.id,number:v})
 }))
}
function phoneStats(list){
 const count=s=>list.filter(t=>t.status===s).length;
 const broken=count('сломан')+count('потерян');
 return sum([['На руках',count('на руках')],['Свободны',count('свободен'),'gold'],['Недоступны',broken,broken?'bad':'']])
}
pages.phones=p=>{
 const phones=visibleDevices();
 const lines=S.lines.map(l=>'<div class="hb-entry" id="hb-'+l.id+'">'+row(phoneDigits(l.number),esc(l.label),()=>H.dial(l.number),icon('call',16),code(l.area))+'<button aria-label="Изменить номер '+l.label+'" class="hb-cross" '+on(()=>editLine(l))+'>'+icon('edit',16)+'</button></div>').join('');
 const devices=phones.map(phoneEntry).join('');
 if(p.line){const id=p.line;delete p.line;p.lines=true;after(()=>jump('hb-'+id))}
 const headers=['Аппараты · '+phones.length,'Линии районов · '+S.lines.length];
 const filters=seg(headers,headers[p.lines?1:0],label=>{p.lines=label===headers[1];render()});
 const mobile=card('',devices||empty('аппаратов нет','phone'));
 const overview=phones.length?phoneStats(phones):'';
 const land=card('',lines||empty('линий нет','call'));
 const routes='<button class="hb-card hb-sim-link" '+on(()=>H.open('sim'))+'>'+icon('simCard',21)+'<strong>Sim</strong><span>Финансы</span>'+chev()+'</button>';
 return page('Телефоны',filters+(p.lines?'':overview)+'<div class="hb-pane hb-mobile-list'+(p.lines?' hb-landlines':'')+'">'+(p.lines?land:mobile)+'</div>'+routes,{sub:'Команда',foot:p.lines?'':btn(icon('plus')+'Добавить аппарат',()=>assetEditor(false))})
};
pages.phone=p=>phoneProfile(device(p.id),p);
pages.items=p=>{
 const list=visibleItems(),html=itemGroups().map(g=>{
 const rows=list.filter(x=>x.group===g);
 if(!rows.length)return '';
 const title=itemGroupIcon(g)+'<span>'+esc(g)+'</span><b>'+rows.length+'</b>';
 const add='<button class="hb-group-add" aria-label="Добавить · '+esc(g)+'" '+on(()=>assetEditor(true,null,g))+'>'+icon('plus',18)+'</button>';
 return card(title,rows.map(x=>row(esc(x.name),esc(descAsset(x))+' · '+sinceTitle(x),()=>go('item',{id:x.id}))).join(''),add)
 }).join('');
 return page('Прочее',html?'<div class="hb-pane">'+html+'</div>':empty('вещей нет','box'),{sub:list.length+' '+plural(list.length,'вещь','вещи','вещей'),foot:btn(icon('plus')+'Добавить',()=>assetEditor(true))})
};
pages.item=p=>assetProfile(thing(p.id),p);

/* Список, аппарат и сотрудник используют одну выдачу и один возврат. */
paths.getBack='M9 5l-6 6 6 6M3 11h12q6 0 6 6v2';
paths.letGo='M15 5l6 6-6 6m6-6H9q-6 0-6 6v2';
paths.broken='M8 3H5v18h14V3h-6l-3 5 5 2-4 5m-1 3h4';
paths.lost='M17 17l5 5M19 11a8 8 0 1 1-16 0 8 8 0 0 1 16 0ZM9 8a2 2 0 1 1 3 2q-1 .6-1 2m0 2v.1';
const phoneStrip=(k,title,sub)=>'<div class="hb-give-strip">'+icon(k,21)+'<div class="hb-main"><div class="hb-name">'+esc(title)+'</div><div class="hb-sub">'+esc(sub)+'</div></div></div>';
function choosePhoneRecipient(t){
 if(!t||t.status!=='свободен'||t.holder)return flash('Уже поменяли');
 const keys=['Команда','Районы','Офис'];
 const sets=[active().filter(x=>!phoneOf(x.id)).map(x=>[x.id,x.name,districts(x),face(x.name),x.role]),
 S.areas.map(x=>[x.id,x.id,pNameFor(x),icon('hub',19)]),[['Офис','Офис','',icon('box',19)]]];
 function pNameFor(x){return opName(x)}
 let tab=0;
 const rowChoice=([id,name,desc,left,role])=>'<button class="hb-give-person" data-key="'+esc(id)+'" data-match="'+esc(normalize([name,desc,role].join(' ')))+'" '+on(()=>assignPhone(t,id))+'>'+left+'<strong>'+esc(name)+'</strong><span class="hb-place">'+esc(desc)+'</span>'+chev()+'</button>';
 const search='<label class="hb-search">'+icon('search',18)+'<input type="search" aria-label="Поиск" placeholder="Поиск" autocomplete="off"></label>';
 const markup=phoneStrip('phone',assetTitle(t),t.number||'свободен')+seg(keys,keys[0],change)+search+'<div class="hb-give-list">'+sets.map((list,i)=>'<div data-set="'+i+'" '+(i?'hidden':'')+'>'+list.map(rowChoice).join('')+'</div>').join('')+'<div class="hb-no-matches" hidden>никого нет</div></div>';
 const el=sheet('Кому выдать',markup);
 const find=s=>el.querySelector(s),searchBox=find('input'),list=find('.hb-give-list');
 el.querySelector('.hb-sheet').classList.add('hb-pick-phone');
 function update(){
   const token=normalize(searchBox.value),set=find('[data-set="'+tab+'"]');let n=0;
   for(const b of set.children){b.hidden=!b.dataset.match.includes(token);if(!b.hidden)n++}
   find('.hb-no-matches').hidden=!!n;

   list.scrollTop=0
 }
 function change(key){
   const next=keys.indexOf(key);if(next===2)return assignPhone(t,'Офис');if(next===tab)return;
   const direction=next>tab?1:-1;tab=next;
   el.querySelectorAll('.hb-seg button').forEach((e,i)=>e.setAttribute('aria-selected',String(i===tab)));
   el.querySelectorAll('[data-set]').forEach((e,i)=>e.hidden=i!==tab);
   searchBox.value='';update();reveal(list,0,240,0,direction*15)
 }
 update();searchBox.oninput=update
}
api.givePhone=id=>{
 const devices=visibleDevices().filter(x=>x.status==='свободен'&&!x.holder),u=person(id);
 if(!devices.length)return sheet('Выдать телефон',empty('свободных аппаратов нет','phone'),btn('Добавить аппарат',()=>assetEditor(false)));
 if(devices.length===1)return inspectPhone(devices[0],id);
 const content=phoneStrip('user',holderName(id),[u?.role,districts(u)].filter(Boolean).join(' · '))+'<div class="hb-give-list">'+devices.map(t=>row(esc(assetTitle(t)),esc(t.number||'свободен'),()=>assignPhone(t,id),'',icon('phone',20))).join('')+'</div>';
 sheet('Выдать телефон',content)
};

paths.simCard='M5 2h9l5 5v13q0 2-2 2H5q-1 0-1-1V3q0-1 1-1ZM8 10h7v8H8zM8 14h7M11.5 10v8';
function phoneAction(t,large=false){
 const held=!!t.holder,bad=['сломан','потерян'].includes(t.status);
 const label=bad?'Свободен':held?'Забрать':'Выдать';
 const fn=bad?()=>setStatus(t,'свободен'):held?()=>takeBackPhone(t):()=>choosePhoneRecipient(t);
 const glyph=icon(bad?'check':held?'getBack':'letGo',large?19:16);
 if(large)return btn(glyph+label,fn);
 const context=(held?holderName(t.holder)+' · ':'')+assetTitle(t)+(t.number?' · '+t.number:'');
 return '<button class="hb-sim-action'+(held?'':' hb-issue')+'" aria-label="'+esc(label+' · '+context)+'" '+on(fn)+'>'+glyph+label+'</button>'
}
function phoneDigits(value){
 const parts=/^(\+971) ?([0-9]{2}) ?([0-9]{3}) ?([0-9]{4})$/.exec(value);
 return !parts?esc(value):'<span class="hb-tel-digits">'+parts.slice(1).map(d=>'<span>'+d+'</span>').join('')+'</span>'
}
function phoneEntry(t){
 const bad=['сломан','потерян'].includes(t.status);
 const marker=(t.number||'').replace(/[^0-9]/g,'').slice(-4);
 const owner=person(t.holder);
 const glyph=bad?(t.status==='сломан'?'damagePhone':'lostPhone'):area(t.holder)?'hub':t.holder==='Офис'?'box':'phone';
 const portrait=owner&&!owner.left?face(owner.name):'<span class="hb-face" aria-hidden="true">'+icon(glyph,19)+'</span>';
 const suffix=!bad&&marker?'<span class="hb-sim-ending"> · <b>'+marker+'</b></span>':'';
 const holder=area(t.holder)?'Район '+t.holder:holderName(t.holder);
 const title=bad?assetTitle(t):holder||t.status,sub=bad?t.number:assetTitle(t);
 const timing=t.since?'<span class="hb-sim-since">'+esc(sinceTitle(t))+'</span>':'';
 const detail='<span class="hb-main"><span class="hb-sim-title">'+esc(title)+(bad?'':chev())+'</span>'+(sub?'<span class="hb-sim-sub">'+(bad?phoneDigits(sub):esc(sub)+suffix)+'</span>':'')+timing+'</span>';
 const desc=[title,bad?t.status:sub,t.number,sinceTitle(t)].filter(Boolean).join(' · ');
 const badge=bad?'<span class="hb-sim-bad">'+esc(t.status)+chev()+'</span>':'';
 const open='<button class="hb-handset-open" aria-label="'+esc(desc)+'" '+on(()=>go('phone',{id:t.id}))+'>'+portrait+detail+badge+'</button>';
 return '<div class="hb-handset-line" data-unit="'+esc(t.id)+'" data-use="'+(bad?'off':t.holder?'held':'free')+'">'+open+(bad?'':phoneAction(t))+'</div>'
}

/* Обе стороны осмотра привязаны к интервалу владения. Для неизвестных старых выдач нет автоматической оценки. */
paths.inspect='M9 5H5v16h14V5h-4M9 3h6v4H9zM8 14l3 3 5-6';
const issueAreas=['Экран','Корпус','Камера','Другое'];
const reviewLabel=r=>!r?'Нет осмотра':r.same?'Без изменений':r.areas?.length?r.areas.join(' · '):'Без дефектов';
const imageCache=new Set();
function forgetPhotos(){for(const url of imageCache)URL.revokeObjectURL(url);imageCache.clear()}
function proofButton(src,i,label,remove){
 return '<button class="hb-proof" aria-label="Фото '+(i+1)+'" '+on(()=>sheet(label,'<div class="hb-photo-large"><img '+shot(src)+' alt="Фото '+(i+1)+'"></div>',remove?btn(icon('trash',17)+'Убрать фото',()=>{closeModal();remove(i)},'second'):''))+'><img '+shot(src)+' alt="Фото '+(i+1)+'"></button>'
}
function reviewBlock(title,rec){
 const pics=rec?.pics||[];
 return '<section class="hb-check-state"><div class="hb-check-head"><span>'+esc(title)+'</span>'+(rec?'<span>'+esc(date(rec.day))+' · '+esc(rec.time)+'</span>':'')+'</div><div class="hb-check-fact">'+icon(rec?.broken?'broken':!rec?'history':rec.areas.length?'inspect':'check',17)+'<strong>'+esc(reviewLabel(rec)+(rec?.broken?' · сломан':''))+'</strong></div>'+(rec?.note?'<div class="hb-check-note">'+esc(rec.note)+'</div>':'')+(pics.length?'<div class="hb-proofs">'+pics.map((src,i)=>proofButton(src,i,title)).join('')+'</div>':'')+(rec?'<small>'+esc(rec.by)+'</small>':'')+'</section>'
}
function phoneExams(t){
 const list=t.prev.filter(h=>h.before||h.after);
 const history=list.map(h=>card(esc(holderName(h.id)),reviewBlock('При выдаче',h.before)+(h.after?reviewBlock('При возврате',h.after):''))).join('');
 return (t.holder?card(esc(holderName(t.holder)),reviewBlock('При выдаче',t.before)):'')+history
}
function inspectPhone(t,id,returning=false,preferred=''){
 const baseline=returning?t.before:null,checked=!!baseline;
 const clean=checked?'Без изменений':'Без дефектов',changed=checked?'Есть изменения':'Есть дефекты';
 let pick=preferred,broken=false,marks=new Set(),pics=[],used=false;
 const title=returning?'Возврат телефона':'Выдача телефона';
 const name=person(id)?.left&&cur().route==='person'?person(id).name:holderName(id);
 const intro='<div class="hb-exchange"><span class="hb-proof-device">'+icon('phone',24)+'</span><span class="hb-main"><strong>'+esc(assetTitle(t))+'</strong><small>'+esc(t.number)+'</small></span><span class="hb-exchange-party">'+icon(returning?'getBack':'letGo',16)+esc(name)+'</span></div>';
 const segments='<div class="hb-choice-condition">'+[clean,changed].map((s,i)=>'<button aria-pressed="false" '+on(()=>choose(i?'issue':'ok'))+'>'+icon(i?'inspect':'check',17)+s+'</button>').join('')+'</div>';
 const chips='<div class="hb-faults">'+issueAreas.map(label=>'<button aria-pressed="false" '+on(e=>{
   if(marks.has(label))marks.delete(label);else marks.add(label);
   e.currentTarget.setAttribute('aria-pressed',String(marks.has(label)));enable()
 })+'>'+label+'</button>').join('')+'</div>';
 const extra='<div class="hb-review-details" hidden>'+chips+'<textarea id="hb-review-note" rows="2" maxlength="160" placeholder="Что с телефоном" aria-label="Что с телефоном"></textarea>'+(returning?'<button class="hb-dead-switch" aria-pressed="false" '+on(e=>{broken=!broken;e.currentTarget.setAttribute('aria-pressed',String(broken));enable()})+'>'+icon('broken',18)+'Сломан<span class="hb-tick">'+icon('check',15)+'</span></button>':'')+'</div>';
 const photoArea='<div class="hb-photo-pick"><input type="file" accept="image/*" multiple hidden><div class="hb-proofs"></div><button class="hb-add-photo" '+on(()=>file.click())+'>'+icon('camera',18)+'<span>Добавить фото</span></button></div>';
 const form='<div class="hb-inspection">'+intro+'<div class="hb-state-panel">'+(returning?reviewBlock('При выдаче',baseline):'')+'<section class="hb-new-assessment"><h3>'+ (returning?'При возврате':'При выдаче')+'</h3>'+segments+extra+photoArea+'</section></div></div>';
 const layer=sheet(title,form,btn(returning?'Забрать':'Выдать',submit));
 const find=s=>layer.querySelector(s),file=find('input[type=file]'),send=find('.hb-sheetFoot button'),note=find('textarea'),body=find('.hb-body'),details=find('.hb-review-details'),thumbs=find('.hb-photo-pick .hb-proofs');
 layer.querySelector('.hb-sheet').classList.add('hb-inspector');
 function enable(){
   send.disabled=pick!=='ok'&&!(pick==='issue'&&(marks.size||note.value.trim()||broken||pics.length))
 }
 function choose(v){
   const old=pick,box=find('.hb-sheet');
   const from=box.getBoundingClientRect().top;pick=v;
   layer.querySelectorAll('.hb-choice-condition button').forEach((b,i)=>b.setAttribute('aria-pressed',String((i?'issue':'ok')===v)));
   details.hidden=v!=='issue';
   if(v==='issue'&&old!=='issue'){
     cascade(details.children,9,0,36);
     requestAnimationFrame(()=>{if(body.isConnected&&body.scrollHeight>body.clientHeight)body.scrollTop=body.scrollHeight-body.clientHeight})
   }
   if(old!==v&&!reduceMotion()){
     const dy=(from-box.getBoundingClientRect().top)/scale;
     if(dy>4){
       box.getAnimations().forEach(a=>a.cancel());
       box.animate([{transform:'translateY('+dy+'px)'},{transform:'translateY(0px)'}],{duration:320,easing:glide});
       for(const el of [find('.hb-sheetFoot'),find('.hb-photo-pick')]){
         el.getAnimations().forEach(a=>a.cancel());
         el.animate([{transform:'translateY('+(-dy)+'px)'},{transform:'translateY(0px)'}],{duration:320,easing:glide})
       }
     }
   }
   enable()
 }
 function paint(){
   thumbs.innerHTML=pics.map((src,i)=>proofButton(src,i,title,index=>{const [url]=pics.splice(index,1);URL.revokeObjectURL(url);imageCache.delete(url);paint()})).join('');
   bind(thumbs);reveal(thumbs.lastElementChild,6,220);enable()
 }
 file.onchange=()=>{
   for(const f of file.files){
     if(!f.type.startsWith('image/'))continue;
     const src=URL.createObjectURL(f);imageCache.add(src);pics.push(src)
   }
   file.value='';paint()
 };
 note.oninput=enable;
 layer.disposeInspection=()=>{if(!used)for(const url of pics){URL.revokeObjectURL(url);imageCache.delete(url)}};
 function submit(){
   if(send.disabled||used)return;
   const bad=pick==='issue';
   write(returning?'phone.take':'phone.give',{id:t.id,...returning?{}:{to:id},review:{state:bad?'issue':'ok',areas:bad?[...marks]:[],broken:bad&&broken,note:bad?note.value.trim():'',pics:[...pics]}},{pairs:!returning})
 }
 choose(preferred)
}
function takeBackPhone(t){
 if(!t?.holder||t.removed||t.status!=='на руках'||device(t.id)!==t)return flash('Уже поменяли');
 inspectPhone(t,t.holder,true)
}
function assignPhone(t,id){
 const u=person(id);
 if(!t||t.removed||t.status!=='свободен'||t.holder||!id||(u&&(u.left||phoneOf(id)))||(!u&&!area(id)&&id!=='Офис')){render();return flash('Уже поменяли'+nowWith('phone.give',{id:t?.id,to:id}))}
 inspectPhone(t,id)
}

/* Схема условная. Она отражает отмеченную часть аппарата, без придуманной локализации дефекта. */
paths.frame='M7 3h10q2 0 2 2v14q0 2-2 2H7q-2 0-2-2V5q0-2 2-2zM9 5h6M10 19h4';
paths.damagePhone='M8 3H6a2 2 0 0 0-2 2v14q0 2 2 2h12q2 0 2-2V5q0-2-2-2h-5l-3 5 5 2-4 5m-1 3h4M10 8l-3 3';
paths.lostPhone='M11 21H6q-2 0-2-2V5q0-2 2-2h10q2 0 2 2v2M9 6h4m-5 12h1m8-3.5v.1M22 14c0 3-5 8-5 8s-5-5-5-8a5 5 0 1 1 10 0Z';
paths.memo='M10 5H5a2 2 0 0 0-2 2v12q0 2 2 2h12q2 0 2-2v-5M8 16l1-4L19 2l3 3-10 10-4 1Zm9-12 3 3';
function deviceSketch(state='neutral'){
 const ill=['broken','lost'].includes(state),hot=ill?'#de9ca9':'#e2c386',rear=['case','camera'].includes(state),metal=state==='case'?hot:'#948099';
 const stamp={lost:'map',broken:'damagePhone',ok:'check',free:'check',unknown:'history'}[state];
 const code='hb-drawing-'+(++uid);
 const lens=(x,y,n)=>'<circle cx="'+x+'" cy="'+y+'" r="'+n+'" fill="#120f19" stroke="'+(state==='camera'?hot:'#756579')+'" stroke-width=".95"/><circle cx="'+x+'" cy="'+y+'" r="'+(n*.55)+'" fill="#32273e" stroke="#48374e" stroke-width=".6"/><circle cx="'+(x-1.25)+'" cy="'+(y-1.25)+'" r="1.15" fill="#b09cb7"/>';
 const picture=rear?'<rect x="36.5" y="12" width="56" height="111" rx="8.5" stroke="'+(state==='case'?'#f6d79e':'#56485e')+'" stroke-width=".8" fill="url(#'+code+'-glass)"/><rect x="41" y="17" width="19" height="34" rx="8" fill="#18141f" stroke="#68586a"/>'+lens(50.5,26.5,6.6)+lens(50.5,41.5,6.6)+'<circle cx="65" cy="24" r="2.2" fill="#e1cfb1"/><path d="M75 17l12 12M69 17l18 18" opacity=".14" stroke="#fff"/>':
 '<rect x="36.5" y="12" width="56" height="111" rx="8.5" stroke="'+(state==='screen'?hot:'#736076')+'" stroke-width=".9" fill="url(#'+code+'-glass)"/><rect x="55" y="15" width="19" height="4" rx="2" fill="#110d17"/><path d="M55 118h19" stroke="#978295" stroke-linecap="round"/><path d="M45 42 57 30m-12 5 5-5" opacity=".2" stroke="#fff"/>';
 return '<svg class="hb-device-drawing" viewBox="0 0 132 136" fill="none" aria-hidden="true"><defs>'+
 '<linearGradient id="'+code+'-glass" x1="0" x2="1" y1="0" y2="1"><stop stop-color="#4a3a50"/><stop offset=".45" stop-color="#2c2336"/><stop offset="1" stop-color="#211929"/></linearGradient>'+
 '<linearGradient id="'+code+'-rim" x1="0" y1="0" x2="1" y2=".6"><stop stop-color="'+metal+'"/><stop offset=".4" stop-color="#695661"/><stop offset=".74" stop-color="#342a3d"/><stop offset="1" stop-color="'+metal+'"/></linearGradient></defs>'+
 '<g opacity=".55" stroke="#79677a" stroke-width=".7"><path d="M8 28V17h12m92 0h12v11m0 80v11h-12m-92 0H8v-11"/><circle cx="66" cy="68" r="53" stroke-dasharray="1 4"/><circle cx="66" cy="68" r="43" opacity=".54"/></g>'+
 '<g transform="rotate(10 65 68)"><rect x="36" y="10" width="63" height="118" rx="12" fill="url(#'+code+'-rim)" stroke="'+metal+'" stroke-width=".6"/><rect x="33" y="8.5" width="63" height="118" rx="12" fill="#18141f" stroke="url(#'+code+'-rim)" stroke-width="1.7"/>'+
 '<path d="M32.5 31v10m0 5v10M98.5 38v14" stroke="'+metal+'" stroke-width="2.3" stroke-linecap="round"/>'+picture+
 '<path d="M37 99l55-55v7l-55 55zm0-6 55-55v2l-55 55z" fill="#ecd7ff" opacity=".038"/>'+
 (stamp?'<g transform="translate(64.5 68)"><circle r="18" stroke="'+hot+'" opacity=".65"/><circle r="14" fill="'+hot+'" opacity=".10"/><path transform="translate(-10 -10) scale(.83)" d="'+paths[stamp]+'" stroke="'+hot+'" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></g>':'')+
 '</g></svg>'
}
function phonePaper(title,extra,html,cl='',k='inspect'){
 return '<section class="hb-card hb-phone-paper '+cl+'"><div class="hb-head"><h2>'+icon(k,18)+esc(title)+'</h2>'+extra+'</div>'+html+'</section>'
}
function conditionPane(t){
 const holder=t.holder,last=t.prev[0],rec=holder?t.before:last?.after;
 const title=holder?'При выдаче':last?'При возврате':'Осмотр';
 const previous=last&&!person(last.id)?.left?holderName(last.id):'';
 const label=rec?reviewLabel(rec):'Нет осмотра',hasDefects=rec?.areas.length;
 const kind=!rec?'unknown':rec.broken?'broken':rec.areas.includes('Камера')?'camera':rec.areas.includes('Экран')?'screen':rec.areas.includes('Корпус')?'case':hasDefects?'neutral':'ok';
 const photos=rec?.pics||[];
 const when=rec?date(rec.day)+' · '+rec.time:last&&!holder?date(last.end):'';
 const detail=rec?.note||'';
 const caption=rec?rec.by:holder?'':previous;
 const body='<div class="hb-readout">'+
  '<div class="hb-document-art">'+(photos.length?proofButton(photos[0],0,title):deviceSketch(kind))+'</div>'+
  '<div class="hb-paper-copy"><div class="hb-condition-label'+(rec?.broken?' hb-bad':!rec?' hb-muted':hasDefects?' hb-gold':' hb-good')+'">'+esc(label)+'</div>'+
  (detail?'<div class="hb-paper-note">'+esc(detail)+'</div>':'')+
  (photos.length>1?'<div class="hb-proofs">'+photos.slice(1).map((src,i)=>proofButton(src,i+1,title)).join('')+'</div>':'')+
  (caption?'<div class="hb-paper-author">'+icon('user',15)+esc(caption)+'</div>':'')+'</div></div>';
 return phonePaper(title,when?'<span class="hb-paper-time">'+esc(when)+'</span>':'',body,'hb-proof-paper')
}
function phoneRecord(t){
 const owner=t.holder,who=person(owner),name=holderName(owner),to=owner&&visitHolder(owner);
 const when=sinceTitle(t),bad=['сломан','потерян'].includes(t.status),kind=t.status==='потерян'?'lost':bad?'broken':'free';
 const personInfo=who&&!who.left,[role,zone]=personInfo?[who.role,districts(who)]:['',''];
 const status=owner?'<span class="hb-own-state">'+esc(t.status)+'</span>':'';
 const main=owner?'<'+(to?'button '+on(to):'div')+' class="hb-now-owner">'+(personInfo?face(name):icon(area(owner)?'hub':'box',24))+
 '<span class="hb-main"><span class="hb-holder-line"><strong>'+esc(name)+'</strong>'+(zone&&zone.length<6?code(zone):'')+'</span><small>'+esc([role,zone&&zone.length>=6?zone:'',when].filter(Boolean).join(' · '))+'</small></span>'+(to?chev():'')+'</'+(to?'button':'div')+'>':
 '<div class="hb-now-owner hb-alone">'+(bad?deviceSketch(kind):'<span class="hb-free-mark">'+icon('phone',32)+'<b>'+icon('check',15)+'</b></span>')+'<div class="hb-main"><strong class="'+(bad?'hb-bad':'hb-gold')+'">'+esc(t.status)+'</strong><small>'+esc(when)+'</small></div></div>';
 const primary=phonePaper(owner?'У кого':bad?'Состояние':'Выдача',status,main+(!bad&&t.note?'<div class="hb-now-note">'+esc(t.note)+'</div>':'')+'<div class="hb-now-action">'+phoneAction(t,true)+'</div>','hb-phone-now',owner?'user':'phone');
 const issue=(s,k)=>'<button class="hb-damage" '+on(()=>setStatus(t,s.toLowerCase()))+'><span class="hb-damage-symbol">'+icon(k,23)+'</span><strong>'+s+'</strong>'+chev()+'</button>';
 const actions=phonePaper('Состояние','','<div class="hb-issues">'+issue('Сломан','damagePhone')+issue('Потерян','lostPhone')+'</div>','hb-state-buttons','shield');
 if(!bad)return primary+conditionPane(t)+actions;
 const notes=phonePaper('Заметка','','<button class="hb-fault-note" '+on(()=>assetEditor(false,t))+'><span>'+esc(t.note||'Добавить заметку')+'</span>'+chev()+'</button>','hb-ticket','memo');
 return primary+notes+earlierHolders(t)
}
function earlierHolders(t){
 const list=t.prev.filter(h=>!person(h.id)?.left);
 const lines=list.map(h=>row(esc(holderName(h.id)),(h.start?date(h.start)+' — ':'до ')+date(h.end),visitHolder(h.id),'',person(h.id)?face(holderName(h.id)):icon(area(h.id)?'hub':'box',20))).join('');
 return phonePaper('Кто держал раньше','<span class="hb-prev-count">'+list.length+'</span>',lines||'<div class="hb-no-log">'+icon('people',23)+'нет записей</div>','hb-prev-users','people')
}
function phoneLog(t){
 const key='phone:'+t.id,events=S.history.filter(h=>h.keys.includes(key)).slice(0,3);
 const all=()=>go('history',{key});
 const log='<section class="hb-card hb-phone-paper hb-activity"><button class="hb-head" '+on(all)+'><h2>'+icon('history',18)+'История</h2>'+chev()+'</button>'+
 (events.length?events.map(h=>row(historyText(h,key),date(h.day)+' · '+h.time+' · '+esc(h.by),all,'',icon('clock',18))).join(''):'<div class="hb-no-log">'+icon('history',24)+'изменений нет</div>')+'</section>';
 const exams=phoneExams(t);
 const recent=!exams&&!t.holder?conditionPane(t):'';
 return (exams||recent)+earlierHolders(t)+log
}
function phoneProfile(t,p){
 if(!t||t.removed)return page('Телефон',empty('убрано из списка','phone'));
 const pane=p.past?'hb-device-log':t.holder?'hb-issued':'hb-idle';
 const body=p.past?phoneLog(t):phoneRecord(t);
 return page(esc(assetTitle(t)),seg(['Аппарат','История'],p.past?'История':'Аппарат',label=>{p.past=label==='История';render()})+'<div class="hb-pane hb-device-panel '+pane+'">'+body+'</div>',{sub:esc(t.number),act:act(icon('edit',17),()=>assetEditor(false,t))})
}

function locatorArt(){
 // Decorative street grid only. The existing locator owns all telemetry.
 return `<svg class="hb-map-art" preserveAspectRatio="xMidYMid slice" aria-hidden="true" viewBox="0 0 320 156" fill="none" xmlns="http://www.w3.org/2000/svg">
 <defs>
 <pattern id="hb-roads" patternUnits="userSpaceOnUse" width="72" height="51" patternTransform="rotate(-27)">
 <rect width="72" height="51" fill="#211c29"/><path d="M0 0H72V51H0zM0 32H72M49 32V0M15 32V51M30 32V51M45 32V51M60 32V51M0 15H49M25 15V0M35 32V15M13 15V32M61 0V32" stroke="#413646" stroke-width="1.15"/>
 <path d="M2 2H22V12H2zM17 35H28V48H17zM52 3H58V30H52zM15 18H32V30H15z" fill="#2b2432"/>
 </pattern>
 <linearGradient id="hb-mask"><stop stop-color="#1b1622"/><stop offset=".48" stop-color="#1b1622" stop-opacity=".24"/><stop offset="1" stop-color="#1b1622" stop-opacity=".08"/></linearGradient>
 <radialGradient id="hb-radar"><stop stop-color="#edc681" stop-opacity=".3"/><stop offset="1" stop-color="#edc681" stop-opacity="0"/></radialGradient>
 <linearGradient id="hb-pin-glow" x1="0" y1="0" x2="0.5" y2="1"><stop stop-color="#f8dfa7"/><stop offset="1" stop-color="#c59e5f"/></linearGradient>
 </defs>
 <path fill="url(#hb-roads)" d="M0 0h320v156H0z"/>
 <path d="M40 -10L76 32L124 9Q146 -2 163 -10M48 97L235 -4M73 144L272 40L323 15M256 166L182 13L168 -11M75 26L149 169M40 43L105 177M88 164L104 112L142 93M270 114L330 82M240 -7L276 56L328 38M271 -5L336 132" stroke="#58495c" stroke-width="2.4"/>
 <path d="M81 105C115 98 136 101 163 123S223 139 245 106S263 62 322 53" stroke="#15121e" stroke-width="13"/>
 <path d="M81 105C115 98 136 101 163 123S223 139 245 106S263 62 322 53" stroke="#554456" stroke-width="1.5" stroke-dasharray="3 4"/>
 <path d="M53 167C89 143 122 131 145 99S190 70 245 42L336 -2M93 -20L144 84C152 104 172 109 197 119L306 168" stroke="#615061" stroke-width="6"/>
 <path d="M53 167C89 143 122 131 145 99S190 70 245 42L336 -2M93 -20L144 84C152 104 172 109 197 119L306 168" stroke="#27202e" stroke-width="3"/>
 <path d="M121 35C145 83 152 95 190 79L226 62Q235 58 239 67L256 98Q260 106 252 110L223 125Q215 129 220 141L234 166" stroke="#857056" stroke-width="1.7" />
 <path d="M0 0h320v156H0z" fill="url(#hb-mask)"/>
 <g transform="translate(201 78)">
 <circle r="77" fill="url(#hb-radar)"/><circle r="61" stroke="#cfac78" opacity=".19"/><circle r="41" stroke="#cda669" opacity=".33"/>
 <circle r="23" fill="#edc581" fill-opacity=".08" stroke="#d3ae70" stroke-opacity=".55"/>
 <circle r="10" fill="#261f29" stroke="#dec28a" stroke-width="1.2"/><circle r="5.5" fill="#e2c386"/>
 <path transform="translate(0,-7)" d="M0 0C-5 -6 -17 -19 -17 -29a17 17 0 1 1 34 0C17 -19 5 -6 0 0Z" fill="url(#hb-pin-glow)" stroke="#2b2228" stroke-width="2"/><circle cy="-36" r="6.5" fill="#362b32"/>
 </g></svg>`
}
function locationPanel(){
 return '<button class="hb-locator" '+on(()=>H.open('where'))+'>'+locatorArt()+'<span class="hb-loc-title hb-skeleton">Локатор'+chev()+'</span>'+'<span class="hb-loc-stat hb-skeleton'+(live==null?' hb-loc-wait':'')+'">'+num(live??0)+'<span>в сети</span></span></button>'
}
function shiftsPanel(){
 const rows=S.areas.map(a=>({id:a.id,name:a.name?.trim(),...areaShift(a),fn:()=>go('shifts',{area:a.id})}));
 return '<section class="hb-turns hb-card"><button class="hb-thead" '+on(()=>go('shifts'))+'>'+icon('clock',20)+'<strong>Смены</strong><span class="hb-turn-total hb-skeleton">'+(shut()?'Закрыто '+num(shut()):'Открыто '+num(opened()))+' из '+num(S.areas.length)+'</span>'+chev()+'</button>'+districtsBar(rows)+'<button class="hb-arrange" '+on(()=>go('areas'))+'>'+icon('swap',17)+'Кто на каком районе'+chev()+'</button></section>'
}
function homeEmblem(team){
 const id='hb-pair-'+(++uid)+'-';
 const paint=key=>'url(#'+id+key+')';
 const tint=(key,shades)=>'<linearGradient id="'+id+key+'" x1="0%" y1="0%" x2="25%" y2="100%">'+shades.map((c,i)=>'<stop offset="'+i/(shades.length-1)+'" stop-color="'+c+'"/>').join('')+'</linearGradient>';
 const rim=paint('rim'),body=paint('body'),shade=paint('shade');
 const emblem=team?
 '<g stroke-width="1.7" stroke-linejoin="round"><g fill="'+shade+'" stroke="#957858">'+
 '<circle cx="27" cy="37" r="11.5"/><circle cx="91" cy="37" r="11.5"/>'+
 '<path d="M37 76H17a8 8 0 0 1-8-8c0-9 7-14 17-14 11 0 17 5 17 14q0 8-6 8Zm45 0h19a8 8 0 0 0 8-8c0-9-7-14-17-14-11 0-17 5-17 14q0 8 7 8Z"/>'+
 '</g><g stroke="#281f2a" stroke-width="8"><circle cx="59" cy="32" r="16"/><path d="M32 75c0-12 11-20 27-20s27 8 27 20q0 9-9 9H41q-9 0-9-9Z"/></g>'+
 '<g fill="'+body+'" stroke="'+rim+'" stroke-width="2.1"><circle cx="59" cy="32" r="16"/><path d="M32 75c0-12 11-20 27-20s27 8 27 20q0 9-9 9H41q-9 0-9-9Z"/></g></g>':
 '<g stroke-linejoin="round" stroke-linecap="round">'+
 '<path d="M16 62v14q0 5 5 5h8q5 0 5-5v-6m50-1v7q0 5 5 5h8q5 0 5-5V62" fill="#1c1622" stroke="#967854" stroke-width="1.7"/>'+
 '<path d="M21 45 12 44q-3 0-4-4t4-4h5q4 0 6 6m74 3 9-1q3 0 4-4t-4-4h-5q-4 0-6 6" fill="'+shade+'" stroke="#b8996a" stroke-width="1.5"/>'+
 '<path d="M15 66 14 55q0-5 7-11l7-19q2-6 8-7 23-3 46 0 6 1 8 7l7 19q7 6 7 11l-1 11q-1 6-7 6H22q-6 0-7-6Z" fill="'+body+'" stroke="'+rim+'" stroke-width="2"/>'+
 '<path d="M26 42 32 26Q33 22 38 22Q59 19 80 22Q85 22 86 26L92 42Q59 39 26 42Z" fill="'+shade+'" stroke="#a68a62" stroke-width="1.25"/>'+
 '<path d="M26 42 32 26Q33 22 38 22L57 21 38 41ZM43 41 61 21H66L48 41Z" fill="#c5a57b" opacity=".11"/>'+
 '<path d="M22 46Q59 42 96 46M25 67h68" fill="none" stroke="#c9a774" opacity=".46" stroke-width="1.25"/>'+
 '<path d="M20 52q12 0 19 5l-13 1q-6 0-6-6Zm78 0Q86 52 79 57l13 1q6 0 6-6Z" fill="#e1c38a" stroke="#f0d7a5" stroke-width="1"/>'+
 '<path d="M43 54h32l-3 7H46Z" fill="#251e27" stroke="#a1855e" stroke-width="1.25"/><path d="M47 57.5h24" stroke="#ad8e5e" stroke-width="1"/><path d="M22 63h9m56 0h9" stroke="#d8b57c" stroke-width="1.7"/></g>';
 return '<svg class="hb-ov-art" aria-hidden="true" focusable="false" viewBox="0 -9 118 118" fill="none"><defs>'+tint('rim',['#efd59c','#c7a46e','#917451'])+tint('body',['#927459','#544039','#332934'])+tint('shade',['#231d29','#534035'])+'</defs>'+
 '<g stroke="#c6a575" stroke-width="1"><circle cx="59" cy="50" r="57" opacity=".10"/><circle cx="59" cy="50" r="48" opacity=".17"/></g>'+
 '<g transform="translate(59 50) scale(.91) translate(-59 -50)">'+emblem+'</g></svg>'
}
function overviewLink(label,k,route,n,unit,issue){
 const pairArt=route==='people'||route==='cars';
 const {alert,symbol,caption,value}=issue;
 const note='<span class="hb-ov-note hb-skeleton">'+(caption?icon(symbol,17)+'<span>'+esc(caption)+'</span><b>'+esc(value)+'</b>':esc(issue))+'</span>';
 return '<button class="hb-overview-link" '+(pairArt?'data-emblem="'+k+'" ':'')+(alert?'data-need ':'')+on(()=>go(route))+'><span class="hb-ov-title">'+icon(k,22)+'<strong>'+esc(label)+'</strong>'+chev()+'</span><span class="hb-ov-number hb-skeleton"'+(pairArt&&n>=100?' data-digits="'+(n<1000?'3':'4')+'"':'')+'>'+(pairArt?homeEmblem(k==='people'):'')+num(n)+'<span>'+esc(unit)+'</span></span>'+note+'</button>'
}
function compactLink(label,k,route,n){
 return '<button class="hb-compact-link" '+on(()=>go(route))+'><span>'+icon(k,18)+esc(label)+'</span><span class="hb-skeleton">'+num(n)+chev()+'</span></button>'
}
function homePage(p){
 const header='<div class="hb-under"></div>';
 if(p.fail&&!p.cached)return page('',failed(),{header});
 if(p.fail&&p.cached&&!p.shown){p.shown=true;after(()=>sheet('Не удалось загрузить',failed().replace('<h2>Не удалось загрузить</h2>','')))}
 const all=active(),blocked=all.filter(x=>x.blocked&&!S.morning),cars=S.cars.filter(c=>!c.removed),repairs=cars.filter(c=>c.repair);
 const teamIssue=blocked.length?{alert:true,symbol:'accessLock',caption:'Вход закрыт',value:blocked.length}
  :{symbol:'steer',caption:'Водители',value:active().filter(x=>x.role==='Водитель').length};
 const carIssue=repairs.length?{alert:true,symbol:'repair',caption:'В ремонте',value:repairs.length===1&&repairs[0].plate?.length<9?repairs[0].plate:repairs.length}
  :{symbol:'key',caption:'Свободны',value:cars.filter(c=>!c.driver).length};
 const team=overviewLink('Команда','people','people',all.length,'на работе',teamIssue);
 const garage=overviewLink('Машины','car','cars',cars.length,'в парке',carIssue);
 const search='<button class="hb-search" '+on(()=>go('search',{focus:true}))+'>'+icon('search',20)+'Поиск</button>';
 return page('','<div class="hb-board">'+locationPanel()+shiftsPanel()+pair(team,garage)+search+'</div>',{header})
}
pages.home=homePage;
// Похожие буквы русского и латинского письма ищутся одинаково: «А 123» и «A 123».
function normalize(s){return String(s||'').toLowerCase().replaceAll('ё','е').replace(/[^\p{L}\d]/gu,'').replace(/[авекмнорстух]/g,ch=>'abekmhopctyx'['авекмнорстух'.indexOf(ch)])}
function found(p){
 const v=normalize(p.q),groups=[];
 const matches=(...parts)=>parts.some(t=>normalize(t).includes(v));
 const hit=(group,list,renderItem)=>{if(list.length)groups.push(card(group,list.map(renderItem).join(''),list.length))};
 if(!v)return '';
 if(v.length>1)hit('Разделы',[['Сроки','calendar','deadlines'],['Прочее','box','items'],['История','history','history']].filter(([name])=>normalize(name).startsWith(v)),
  ([name,k,route])=>row(name,'',()=>go(route),'',icon(k)));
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


{
  const driver = x=>x.role==='Водитель'&&(x.roster||!!x.left||x.test), learner = x=>x.role==='Ученик', op = x=>x.role==='Оператор', lead = x=>x.role==='Старший оператор';
  const zones = ()=>S.areas.map(a=>a.id);
  const pName = id=>!id||person(id)?.left?'не назначен':person(id)?.name||id;
  const unique = arr=>Array.from(new Set(arr));
  const minor = (txt,cls='')=>txt?'<div class="hb-sub '+cls+'">'+txt+'</div>':'';
  const dash = '<span class="hb-pp-dot"> · </span>';
  const when = iso=>iso?'с '+date(iso):'';
  const yearDate = iso=>iso?date(iso).replace(/\s\d{4}$/,'')+' '+iso.slice(0,4):'—';
  const carTitle = c=>esc(c.model)+' · '+esc(c.color);
  const plate = c=>'<span class="hb-num">'+esc(c.plate)+'</span>';
  const secondary = (txt,fn,ico)=>btn((ico?icon(ico,17):'')+txt,fn,'second small');
  const buttons = (...els)=>'<div class="hb-pp-actions">'+els.join('')+'</div>';
  const block = html=>'<section class="hb-card hb-pp-card">'+html+'</section>';
  const status = (txt,cls='')=>'<span class="hb-pp-state '+cls+'">'+txt+'</span>';
  const stateClass = s=>/^на смене|^открыт в/.test(s)?'hb-good':/^не откр|^смену не открыл/.test(s)?'hb-bad':'';
  const valuePairs = arr=>'<div class="hb-pairs">'+arr.map(([k,v])=>'<div><span>'+k+'</span><b>'+v+'</b></div>').join('')+'</div>';
  const areaTxt = x=>districts(x)+(driver(x)&&x.area!==x.base?' · из '+esc(x.base):'');
  const tell = x=>[x.blocked?'вход закрыт':'',driver(x)&&!carOf(x.id)?'без машины':'',visaTag(x.id)].filter(Boolean);
  const choice = (title,sub,left,activeChoice,fn)=>'<button class="hb-row" aria-pressed="'+activeChoice+'" '+on(fn)+'>'+left+'<div class="hb-main"><div class="hb-name">'+title+'</div>'+minor(sub)+'</div>'+(activeChoice?icon('check'):'')+'</button>';
  const personLink = x=>()=>go('person',{id:x.id});
  const areaHead = (a,members,extra='')=>'<div class="hb-pp-title">'+code(a.id)+'<div class="hb-main"><span class="hb-name">'+esc(a.name)+'</span>'+minor(members)+'</div>'+extra+'</div>';
  // Скролл относится к конкретному списку и отбору, а не ко всей вкладке.
  function listPanel(p,slot,content,extra=''){
    const id='hb-pp-list';
    after(()=>{
      const view=views.querySelector('.hb-view'), list=view?.querySelector('#'+id);
      if(!list)return;
      list.scrollTop=p.positions?.[slot]||0;
      const save=()=>{(p.positions??={})[slot]=list.scrollTop};
      list.addEventListener('scroll',save,{passive:true});
      list.addEventListener('click',save,true);
    });
    return '<div class="hb-pp-list '+extra+'" id="'+id+'">'+content+'</div>';
  }
  const ppRoute=(title,body,o)=>page(title,'<div class="hb-pp-frame">'+body+'</div>',o);
  const rosterGroups=[['Старший','Старшие'],['Старший оператор','Старший оператор'],['Оператор','Операторы'],['Водитель','Водители'],['Ученик','Ученики'],['Офис','Офис']];
  paths.leadset='M3 15v-3a9 9 0 0 1 18 0v5q0 4-5 4h-3M3 12h4v7H5a2 2 0 0 1-2-2v-5m18 0h-4v7h2M9.5 10l1.8 1.8L15 8';
  const roleIcons={'Старший':'shield','Старший оператор':'leadset','Оператор':'headset','Водитель':'steer','Ученик':'study','Офис':'user'};
  // Смен и заказов нет: офис и водитель, вписанный в ведомость руками, — пока ему не выдали ссылку.
  const outside=x=>x.role==='Офис'||x.role==='Водитель'&&!driver(x);
  function pRow(x){
    const car=driver(x)&&carOf(x.id),place=districts(x),today=shift(x);
    const places=place&&place.split(', ').map(z=>area(z)?'<span class="hb-team-code">'+esc(z)+'</span>':'<span>'+esc(z)+'</span>').join('');
    const plate=car?'<span class="hb-pp-plate">'+icon('car',15)+esc(car.plate)+'</span>':'';
    const meta='<span class="hb-team-meta">'+(places||'')+plate+'</span>';
    const warning=tell(x).map(t=>'<span class="hb-team-alert">'+esc(t)+'</span>').join('');
    const activeTime=today.startsWith('на смене с ');
    const right=activeTime?'<span class="hb-team-clock">на смене с<b>'+esc(x.time)+'</b></span>':
      learner(x)?'<span class="hb-team-duty">'+esc(today)+'<small>наставник '+esc(pName(x.mentor))+'</small></span>':
      today?'<span class="hb-team-duty '+stateClass(today)+'">'+esc(today)+'</span>':'';
    return '<button class="hb-pp-personRow" data-member="'+esc(x.id)+'" '+on(personLink(x))+'>'+face(x.name)+
      '<span class="hb-main"><strong>'+esc(x.name)+'</strong>'+meta+warning+'</span>'+right+chev()+'</button>';
  }
  function filteredTeam(p){
    const target=normalize(p.q), selected=p.filter||'Все';
    const group=rosterGroups.find(([,label])=>label===p.role);
    const eligible=active().filter(x=>!group||x.role===group[0]).filter(x=>selected==='Все'||lead(x)||districts(x).split(/,\s*/).includes(selected));
    return target?eligible.filter(x=>{
      const c=carOf(x.id), t=phoneOf(x.id);
      return [x.name,x.role,c?.plate,t?.number].some(field=>normalize(field).includes(target));
    }):eligible;
  }
  const teamCount=(p,list)=>p.q||p.filter&&p.filter!=='Все'||p.role&&p.role!=='Все роли'?'В списке · '+list.length+' из '+active().length:'На работе · '+list.length;
  const teamRows=list=>list.length?rosterGroups.map(([role,label])=>{
    const rows=list.filter(x=>x.role===role);
    return rows.length?'<section class="hb-pp-group"><div class="hb-head"><h2>'+icon(roleIcons[role],17)+esc(label)+'</h2>'+num(rows.length,'','gold')+'</div>'+rows.map(pRow).join('')+'</section>':'';
  }).join(''):empty('ничего не нашлось','search');

  // Одна и та же панель остаётся в дереве при открытии, поиске и смене отбора.
  function teamToolbar(p){
    const entries=rosterGroups.filter(([role])=>active().some(x=>x.role===role));
    const values={role:['Все роли',...entries.map(([,name])=>name)],filter:['Все',...zones()]};
    const value=key=>p[key]||values[key][0];
    const label=key=>key==='filter'&&value(key)==='Все'?'Все районы':value(key);
    const symbol=key=>key==='filter'?'hub':roleIcons[entries.find(([,l])=>l===value(key))?.[0]]||'people';
    const title=key=>icon(symbol(key),17)+'<span class="hb-team-value">'+esc(label(key))+'</span>'+icon('down',14);
    const toggle=key=>'<button data-team-toggle="'+key+'" aria-expanded="false" aria-controls="hb-team-'+key+'" data-chosen="'+(value(key)!==values[key][0])+'" aria-label="'+esc(label(key))+'">'+title(key)+'</button>';
    const search='<label data-team-toggle="search">'+icon('search',18)+'<input type="search" id="hb-team-query" aria-label="Поиск по команде" placeholder="Поиск" autocomplete="off" enterkeyhint="search" value="'+esc(p.q)+'"><button type="button" class="hb-pp-clear" aria-label="Очистить" hidden>'+icon('x',16)+'</button></label>';
    const content=key=>values[key].map(item=>{
      const selected=item===value(key);
      const amount=key==='role'?num(filteredTeam({...p,role:item}).length):'';
      return '<button data-value="'+esc(item)+'" aria-pressed="'+selected+'"><span>'+esc(item)+'</span>'+amount+'</button>';
    }).join('');
    const buckets=Object.keys(values).map(k=>'<div id="hb-team-'+k+'" data-team-options="'+k+'" hidden></div>').join('');
    after(()=>{
      const view=views.querySelector('.hb-view'),bar=view.querySelector('.hb-pp-toolbar'),list=view.querySelector('#hb-pp-list');
      const input=bar.querySelector('input'),clear=bar.querySelector('.hb-pp-clear'),drawer=bar.querySelector('.hb-team-drawer');
      const trigger=k=>bar.querySelector('[data-team-toggle="'+k+'"]'),panel=k=>bar.querySelector('[data-team-options="'+k+'"]');
      const surface=bar.querySelector('.hb-team-surface');
      let mode='',resize,flight,pulse;
      const refresh=(move=false)=>{
        const visible=filteredTeam(p);
        p.positions={};list.scrollTop=0;
        list.innerHTML=teamRows(visible);bind(list);
        view.querySelector('.hb-top p').textContent=teamCount(p,visible);
        if(move&&!reduceMotion())cascade(list.querySelectorAll('.hb-pp-group,.hb-empty'),7,65,31)
      };
      const choose=(key,b)=>{
        const next=b.dataset.value,changed=next!==value(key);
        const from=b.firstElementChild.getBoundingClientRect();
        p[key]=next;
        const t=trigger(key);
        t.innerHTML=title(key);t.dataset.chosen=String(next!==values[key][0]);
        t.setAttribute('aria-label',label(key));
        expand('',true);
        if(changed){
          refresh(true);
          if(!reduceMotion()){
            const name=t.querySelector('span'),to=name.getBoundingClientRect();
            const horizontal=(from.left+from.width/2-to.left-to.width/2)/scale;
            const vertical=(from.top-to.top)/scale;
            flight=name.animate([{transform:'translate('+horizontal+'px,'+vertical+'px) scale(.86)',opacity:.1},
              {opacity:.8,offset:.6},{transform:'translate(0,0)',opacity:1}],{duration:300,easing:glide});
          }
        }
      };
      function expand(next,focus=false){
        const prev=mode,oldH=drawer.getBoundingClientRect().height/scale;
        if(next===prev)return;
        flight?.cancel();resize?.cancel();
        const key=values[next]?next:'';
        mode=next;bar.dataset.mode=next;
        clear.hidden=next!=='search'||!input.value;
        for(const k of Object.keys(values)){
          const open=k===next;
          trigger(k).setAttribute('aria-expanded',String(open));
          const el=panel(k);
          if(open)el.innerHTML=content(k);
          el.inert=!open;
          el.hidden=!open&&(!!key||k!==prev||reduceMotion())
        }
        const target=key?panel(key):null;
        const newH=target?target.offsetHeight:0;
        drawer.style.height=target?'auto':'0px';
        if(!reduceMotion()&&(oldH||newH)){
          const source=trigger(key||prev||'search'),r=source.getBoundingClientRect(),box=bar.getBoundingClientRect();
          const center=(r.left+r.width/2-box.left)/scale;
          const opening=!!key;
          const duration=opening?320:235;
          pulse?.cancel();
          if(opening){
            const left=(r.left-box.left)/scale+2,right=(box.right-r.right)/scale+2;
            pulse=surface.animate([
              {clipPath:'inset(3px '+right+'px '+(newH+3)+'px '+left+'px round 11px)',opacity:.86},
              {clipPath:'inset(0px 0px 0px 0px round 14px)',opacity:.35,offset:.71},
              {clipPath:'inset(0px 0px 0px 0px round 14px)',opacity:0}
            ],{duration:410,easing:glide});
          }
          resize=drawer.animate([{height:oldH+'px'},{height:newH+'px'}],{duration,easing:glide});
          const current=resize;
          current.onfinish=()=>{if(current===resize){if(!key&&values[prev])panel(prev).hidden=true;resize=null}};
          if(target){
            const tiles=[...target.children];
            for(const tile of tiles){
              const x=tile.offsetLeft+tile.offsetWidth/2;
              reveal(tile,-8,248,22+Math.min(65,Math.abs(x-center)*.28),(center-x)*.12)
            }
          }else if(values[prev]){
            for(const b of panel(prev).children)b.animate([{opacity:1},{opacity:0,transform:'translateY(-6px)'}],{duration:122,easing:quick})
          }
        }
        if(focus&&values[prev])trigger(prev).focus({preventScroll:true});
      }
      bar.dismiss=()=>{
        if(!mode)return false;
        if(mode==='search')input.blur();
        expand('',true);return true
      };
      bar.addEventListener('click',e=>{
        const choice=e.target.closest('[data-value]');
        if(choice){const field=choice.parentElement.dataset.teamOptions;if(field===mode)choose(field,choice);return}
        const target=e.target.closest('[data-team-toggle]')?.dataset.teamToggle;
        if(target==='search'){
          if(e.target.closest('.hb-pp-clear')){
            e.preventDefault();input.value='';p.q='';clear.hidden=true;refresh();
          }
          input.focus({preventScroll:true});expand('search')
        }else if(target)expand(mode===target?'':target)
      });
      input.addEventListener('focus',()=>expand('search'));
      input.addEventListener('input',()=>{p.q=input.value;clear.hidden=!p.q;refresh()});
      input.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();bar.dismiss()}});
      view.addEventListener('click',e=>{if(!bar.contains(e.target)&&view.matches('.hb-view')&&view.isConnected&&mode)expand('')});
      bar.addEventListener('keydown',e=>{
        if(e.key==='Tab')requestAnimationFrame(()=>{if(mode&&!bar.contains(document.activeElement))expand('')})
      });
    });
    return '<div class="hb-pp-toolbar" data-mode=""><span aria-hidden="true" class="hb-team-surface"></span><div class="hb-team-tools">'+search+toggle('role')+toggle('filter')+'</div><div class="hb-team-drawer">'+buckets+'</div></div>';
  }
  pages.people=p=>{
    const list=filteredTeam(p), phones=visibleDevices(), visas=urgent().filter(r=>r.key==='Виза');
    const broken=phones.filter(t=>t.status==='сломан'||t.status==='потерян').length;
    const portals='<div class="hb-pp-portals">'+
      portal({k:'phone',label:'Телефоны',n:phones.length,sub:'Свободны',value:phones.filter(t=>t.status==='свободен').length,need:!!broken,fn:()=>go('phones')})+
      portal({k:'visa',label:'Визы',n:visas.length,sub:'Срок вышел',value:visas.filter(r=>r.group===0).length,need:!!visas.length,fn:()=>go('visas')})+'</div>';
    const archive='<div class="hb-team-head-actions"><button class="hb-act" '+on(()=>go('access'))+'>'+icon('key',17)+'Доступ</button><button class="hb-act hb-pp-archive" aria-label="Архив уехавших" '+on(()=>H.open('archive'))+'>'+icon('box',17)+'<span>Архив</span></button></div>';
    const gateway=(k,text,fn)=>'<button class="hb-pp-gateway" '+on(fn)+'>'+icon(k,18)+'<span>'+text+'</span>'+chev()+'</button>';
    const extras='<div class="hb-pair">'+gateway('shield','Документы',()=>go('deadlines',{filter:'Команда',scope:'team'}))+gateway('doc','ЗП ведомость',()=>H.open('payroll'))+'</div>';
    const body=portals+extras+teamToolbar(p)+listPanel(p,'team',teamRows(list),'hb-pp-directory');
    return ppRoute('Команда',body,{sub:teamCount(p,list),act:archive,foot:btn(icon('plus')+'Добавить в команду',()=>addPerson())});
  };

  api.addPerson=addPerson;
  function addPerson(initial='Водитель',preset={}){
    const roles=['Водитель','Ученик','Оператор','Старший оператор','Старший'];
    const restricted=r=>S.accessLimited&&(r==='Старший'||r==='Старший оператор');
    let role=roles.includes(initial)&&!restricted(initial)?initial:'Водитель';
    const draft={name:'',area:'',car:'',mentor:'',start:TODAY,...preset};
    const planned=new Map((preset.zones||[]).filter(z=>area(z)).map(z=>[z,area(z).op]));
    const selectedZones=()=>zones().filter(z=>planned.has(z));
    const rolesGrid=roles.map(r=>'<button type="button" class="hb-new-role" data-new-role="'+r+'" aria-label="'+r+'" aria-pressed="'+(role===r)+'" '+(restricted(r)?'disabled':'')+'>'+icon(roleIcons[r],18)+'<span>'+r+'</span>'+(r==='Старший'?'<small>STAR</small>':'')+icon('check',15)+'</button>').join('');
    const content='<div class="hb-new-staff"><div class="hb-new-roles" role="group" aria-label="Роль">'+rolesGrid+'</div>'+
      (S.accessLimited?'<div class="hb-new-limit">Старших добавляет владелец</div>':'')+
      field('Имя','hb-new-person-name',draft.name)+'<div class="hb-new-fields"></div><div class="hb-new-err" role="alert" hidden></div></div>';
    const form=sheet('Добавить в команду',content,btn('Добавить',()=>save()));
    const input=form.querySelector('#hb-new-person-name'), slot=form.querySelector('.hb-new-fields'),submit=form.querySelector('.hb-sheetFoot button'),error=form.querySelector('.hb-new-err');
    const box=form.querySelector('.hb-sheet');
    const showError=msg=>{error.hidden=!msg;error.textContent=msg};
    const sync=()=>{
      draft.name=input.value;showError('');input.removeAttribute('aria-invalid');
      submit.disabled=!draft.name.trim()||restricted(role)||(role==='Водитель'&&!draft.area)||(role==='Ученик'&&!draft.mentor);
    };
    const fieldButton=(label,value,fn)=>'<div class="hb-field">'+label+'<button type="button" '+on(fn)+'><span>'+esc(value)+'</span>'+icon('down',15)+'</button></div>';
    const options=(label,k,items)=>{
      const value=items.find(([id])=>id===draft[k])?.[1];
      return fieldButton(label,k==='mentor'&&value?pName(draft.mentor):value||'Выбрать',()=>{
        const body=items.map(([id,text])=>'<button aria-selected="'+(draft[k]===id)+'" '+on(()=>{draft[k]=id;closeModal();paint()})+'>'+esc(text)+(id===draft[k]?icon('check',16):'')+'</button>').join('');
        sheet(label,body?'<div class="hb-choices">'+body+'</div>':empty('Нет наставников','user'));
      });
    };
    function operatorFields(){
      const zonesNow=selectedZones();
      const items=zones().map(z=>'<button type="button" aria-label="'+z+'" aria-pressed="'+planned.has(z)+'" '+on(()=>{
        if(planned.has(z))planned.delete(z);else planned.set(z,area(z).op);
        paint(false);slot.querySelector('[aria-label="'+z+'"]')?.focus({preventScroll:true});
      })+'>'+z+'</button>').join('');
      const changes=zonesNow.map(z=>{
        const old=person(planned.get(z));
        return old&&!old.left?'<span>'+z+' · '+esc(old.name)+'</span>':'';
      }).filter(Boolean);
      return '<div class="hb-new-zones"><div class="hb-new-summary"><span>Районы на сегодня</span><strong>'+(zonesNow.length?'Выбрано · '+zonesNow.length:'Без района')+'</strong></div>'+
        '<div class="hb-new-districts" role="group" aria-label="Районы на сегодня">'+items+'</div>'+
        (changes.length?'<div class="hb-new-replaces"><span>Сейчас</span><div>'+changes.join('')+'</div></div>':'')+'</div>';
    }
    function fields(){
      if(role==='Водитель')return options('Район','area',zones().map(z=>[z,z+' · '+area(z).name]))+
        options('Машина','car',[['','Без машины'],...S.cars.filter(c=>!c.removed&&!c.driver&&!c.repair).map(c=>[c.id,c.plate+' · '+c.model])]);
      if(role==='Ученик')return options('Наставник','mentor',drivers().map(x=>[x.id,x.name+' · '+x.area+(carOf(x.id)?' · '+carOf(x.id).plate:'')]))+
        fieldButton('Первый день',yearDate(draft.start),()=>pickDate('Первый день',draft.start,iso=>{if(iso&&iso<=TODAY){draft.start=iso;paint()}else showError('Первый день позже сегодняшнего')}));
      if(role==='Оператор')return operatorFields();
      return '<div class="hb-new-scope">'+icon(role==='Старший'?'shield':'hub',19)+'<div class="hb-main"><div class="hb-name">'+(role==='Старший'?'Управление STAR':'Все районы')+'</div>'+minor('Доступ не выдан')+'</div></div>';
    }
    let moving;
    function paint(animate=false){
      const start=box.offsetHeight;
      for(const b of form.querySelectorAll('[data-new-role]'))b.setAttribute('aria-pressed',String(b.dataset.newRole===role));
      slot.innerHTML=fields();bind(slot);sync();
      if(animate&&!reduceMotion()){
        moving?.cancel();
        const distance=box.offsetHeight-start;
        if(distance)moving=box.animate([{translate:'0 '+distance+'px'},{translate:'0 0'}],{duration:245,easing:glide});
        cascade(slot.children,6,12,26);
      }
    }
    for(const button of form.querySelectorAll('[data-new-role]'))button.addEventListener('click',()=>{
      const next=button.dataset.newRole;
      if(next===role||restricted(next))return;
      role=next;paint(true)
    });
    input.addEventListener('input',sync);
    input.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.isComposing){e.preventDefault();input.blur();if(!submit.disabled)save()}});
    paint();
    function save(){
      const name=input.value.trim().replace(/\s+/gu,' ');
      const isDriver=role==='Водитель',isStudent=role==='Ученик',isOperator=role==='Оператор';
      if(!name||name.length>40){input.setAttribute('aria-invalid','true');input.focus();return}
      if(restricted(role))return showError('Только владелец');
      const duplicate=active().find(x=>x.name.trim().replace(/\s+/gu,' ').toLocaleLowerCase('ru')===name.toLocaleLowerCase('ru'));
      if(duplicate)return ask('Такое имя уже есть',row(esc(duplicate.name),esc(duplicate.role),null,'',face(duplicate.name))+pair(secondary('Изменить имя',()=>{closeModal();input.focus();input.select()}),btn('Карточка',personLink(duplicate))));
      const mentor=isStudent&&person(draft.mentor);
      if(isStudent&&(!mentor||mentor.left||!driver(mentor)))return showError('Выберите наставника');
      const zone=isDriver?draft.area:isStudent?mentor.area:'';
      if((isStudent||isDriver)&&!area(zone))return showError('Выберите район');
      const c=isDriver&&draft.car?car(draft.car):null;
      if(isDriver&&draft.car&&(!c||c.driver||c.repair||c.removed))return showError('Машина недоступна');
      const changes=isOperator?selectedZones().map(z=>({z,old:planned.get(z)})):[];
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
      if(changes.some(({old})=>old&&!person(old)?.left)){
        const rows=changes.map(({z,old})=>[z,(old?esc(pName(old)):'без оператора')+' → '+esc(name)]);
        return ask('Замена на сегодня',valuePairs(rows)+pair(secondary('Отмена',closeModal),btn('Добавить и заменить',record)));
      }
      record();
    }
  }

  function seniority(iso){
    if(!iso)return '—';
    const [y,m,d]=iso.split('-').map(Number), [Y,M,D]=TODAY.split('-').map(Number);
    const months=(Y-y)*12+M-m-Number(D<d), years=Math.floor(months/12), rest=months%12;
    const days=Math.max(1,1+Math.round((Date.parse(TODAY)-Date.parse(iso))/86400000));
    return [years?years+' '+plural(years,'год','года','лет'):'',rest?rest+' '+plural(rest,'месяц','месяца','месяцев'):''].filter(Boolean).join(' ')||days+' '+plural(days,'день','дня','дней');
  }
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
      return ask('Выдать доступ?',valuePairs([['Кому',esc(x.name)],['Роль',esc(x.role)],['Доступ',esc(scope(x))]])+pair(secondary('Отмена',closeModal),btn('Выдать ссылку',run)));
    }
    const gone=!bound?['Прежняя ссылка','перестанет действовать']:driver(x)?['Старый телефон','сразу потеряет доступ']:['Прежний вход','закроется сразу'];
    ask(bound?'Выдать новую ссылку?':'Заменить ссылку?',valuePairs([[esc(x.role),esc(x.name)],gone])+pair(secondary('Отмена',closeModal),btn('Выдать новую ссылку',run)));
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
    if(r.data?.state){take(r.data.state);render();const now=person(x.id);return flash(now&&isBound(now)?now.name+' · вход открыт':'Доступ изменился')}
    flash(REFUSED[r.data?.error]||'Не удалось загрузить')
  }
  function showTicket(t){
    const x=person(t.id);
    if(!x||!(t.link||t.code))return flash('Адрес бота не настроен');
    const value=t.link||t.code,codeOnly=!t.link;
    const credential='<div class="hb-invite-data">'+(codeOnly?'':'<div class="hb-invite-caption">Код входа</div>')+'<div class="hb-invite-code '+(codeOnly?'hb-invite-url':'')+'">'+esc(t.code)+'</div>'+(codeOnly?'':'<div class="hb-invite-url">'+esc(value)+'</div>')+'</div>';
    const limit='<div class="hb-invite-valid">'+icon('clock',16)+'<div>до '+date(t.until)+' · Один вход</div><button class="hb-act" '+on(()=>disconnect(person(t.id)))+'>Отозвать</button></div>';
    const panel=handOver(codeOnly?'Код для входа':'Ссылка для входа',inviteWho(x)+credential+limit,value,codeOnly?'Код':'Ссылка');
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
      isBound(x)?btn(icon('link',17)+'Выдать новую ссылку',()=>issueAccess(x)):
      invited(x)?btn(icon('link',17)+'Показать ссылку',()=>showInvite(x)):
      btn(icon('link',17)+'Выдать ссылку',()=>issueAccess(x));
    const extra=(!x.blocked&&invited(x)?row('Выдать новую ссылку','',()=>issueAccess(x),'',icon('link',18)):'')+
      (tracked(x)?row('Трекер',x.tracker?'выдан':'не выдан',()=>trackerAccess(x),'',icon('map',18)):'')+
      (!x.blocked&&!manager(x)&&(invited(x)||isBound(x))?row(invited(x)?'Отозвать ссылку':'Закрыть доступ','',()=>disconnect(x),'',icon('x',18),'hb-bad'):'');
    const fact=x.blocked?valuePairs([['Причина','Пропала геопозиция']]):'';
    sheet('Доступ в приложение',block(detail+fact+(action?'<div class="hb-invite-main">'+action+'</div>':''))+(extra?block(extra):''));
  }
  // Офису и ученику приложения нет: выдавать нечего, строка ведёт на карточку.
  const noApp=x=>!x.left&&!x.link.kind;
  function accessRow(x,profile=false){
    const allowed=appReady(x);
    const label=!allowed||manager(x)?'':x.blocked?'Открыть доступ':isBound(x)?'Новая ссылка':invited(x)?'Ссылка':'Выдать ссылку';
    const run=()=>x.blocked?unlockAccess(x):invited(x)?showInvite(x):issueAccess(x);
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
  pages.access=p=>{
    const team=active(),all=team.filter(x=>!noApp(x));
    const group=(title,k,rows)=>rows.length?'<section class="hb-pp-group"><div class="hb-head"><h2>'+icon(k,17)+title+'</h2>'+num(rows.length,'','gold')+'</div>'+rows.map(x=>accessRow(x)).join('')+'</section>':'';
    const body=group('Без доступа','link',all.filter(x=>!x.blocked&&!isBound(x)).sort((a,b)=>Number(invited(a))-Number(invited(b))))+
      group('Вход закрыт','alert',all.filter(x=>x.blocked))+
      group('Вход открыт','key',all.filter(x=>!x.blocked&&isBound(x)))+group('Без приложения','user',team.filter(noApp))+group(TESTS,'steer',testers());
    return ppRoute('Доступ в приложение',listPanel(p,'access',body||empty('В команде никого нет','key'),'hb-pp-directory hb-access-list'),{sub:'Команда · '+team.length});
  };
  api.staffInvite=id=>{const x=person(id);if(!appReady(x)||manager(x)||x.link.state!=='none'||x.blocked)return '';
    return '<div class="hb-invite-main">'+btn(icon('link',17)+'Выдать ссылку',()=>issueAccess(x))+'</div>'};
  function promote(x){
    let zone=x.area;
    const save=()=>write('trainee.promote',{id:x.id,area:zone},{done:d=>d.ticket?showTicket(d.ticket):flash('Водитель добавлен')});
    const panel=()=>sheet('Сделать водителем',row(esc(x.name),'Ученик',null,'',face(x.name))+seg(zones(),zone,v=>{zone=v;closeModal();panel()}),btn('Сделать водителем',save));
    panel();
  }
  function leftScreen(x,p){
    const c=carOf(x.id), t=phoneOf(x.id), things=itemsOf(x.id);
    const assets=[...(c?[['car',c.id,c.plate,c.model]]:[]),...(t?[['phone',t.id,t.model||'модель не записана',t.number]]:[]),
      ...things.map(it=>['item',it.id,it.name,when(it.joined?.[x.id]||it.since)])];
    const release=([type,id])=>type==='phone'?takeBackPhone(t):type==='car'?api.takeCar(c):write('item.take',{id,from:x.id});
    const detail=assets.map(a=>row(esc(a[2]),esc(a[3]),null,secondary('Забрать',()=>release(a)),icon(a[0]==='item'?'box':a[0]))).join('');
    const body='<div class="hb-pp-left">'+card('Осталось',detail||'<div class="hb-pp-empty">ничего не осталось</div>',assets.length)+'</div>'+card('Работа',valuePairs([['Вышел на работу',yearDate(x.start)],['Уехал',yearDate(x.left)],...(typeof x.withPay==='boolean'?[['Расчёт',x.withPay?'С выплатой':'Без выплаты']]:[])])+row('Оклад','',()=>H.salary(x.id),'',icon('doc')))+histCard('person',x.id);
    return ppRoute(esc(x.name),accessBar(x)+listPanel(p,'left',body),{sub:esc(x.role)+' · уехал '+date(x.left)});
  }
  function depart(x){
    H.salary(x.id,{depart:true});
  }
  const quickAction=(title,fn,k='swap')=>'<button class="hb-pp-quick" '+on(fn)+'>'+icon(k,16)+'<span>'+title+'</span></button>';
  const personSection=(label,content,action='')=>block('<div class="hb-head"><h2>'+label+'</h2>'+action+'</div>'+content);
  function assignments(x){
    if(lead(x)||manager(x)||outside(x))return '';
    const district=op(x)?S.areas.find(a=>a.op===x.id)?.id:x.area;
    const current=row(learner(x)?'Обучение':'Смена',esc(shift(x)),()=>go('shifts',{area:district}),'',icon('clock'));
    const student=learner(x)?row('Наставник',esc(pName(x.mentor)),person(x.mentor)&&!person(x.mentor).left?personLink(person(x.mentor)):null,'',icon('user'))+valuePairs([['Первый день',yearDate(x.start)]])+buttons(secondary('Сделать водителем',()=>promote(x))):'';
    const ops=op(x)?S.areas.filter(a=>a.op===x.id).map(a=>row(esc(a.name),a.base&&a.base!==x.id?'обычно '+esc(pName(a.base)):'',()=>go('areas',{area:a.id}),status(esc(areaStatus(a)),stateClass(areaStatus(a))),code(a.id))).join(''):'';
    const base=driver(x)?'<div class="hb-pp-split">'+current+quickAction('Сменить район',()=>selectArea(x))+'</div>':current;
    return block(base+student+ops);
  }
  function driverMachine(x){
    if(!driver(x))return '';
    const c=carOf(x.id);
    const info=c?row(plate(c),carTitle(c)+(c.since?' · '+when(c.since):'')+(c.repair||c.waiting?'<span class="hb-pp-attn">'+esc(c.repair?carLabel(c):'ждём пробег')+'</span>':''),()=>go('car',{id:c.id}),'',icon('car')):row('Не закреплена','',null,'',icon('car'));
    return personSection('Машина',info,quickAction(c?'Сменить машину':'Закрепить машину',()=>api.chooseCar(x.id),c?'swap':'plus'));
  }
  function personPhone(x){
    const t=phoneOf(x.id);
    const info=t?row(esc(t.model||'модель не записана'),[t.number?esc(t.number):'',when(t.since)].filter(Boolean).join(' · '),()=>go('phone',{id:t.id}),'',icon('phone')):row('Не выдан','',null,'',icon('phone'));
    const action=t?quickAction('Забрать',()=>takeBackPhone(t),'getBack'):quickAction('Выдать',()=>api.givePhone(x.id),'plus');
    return personSection('Рабочий телефон',info,action);
  }
  function personToday(x){
    const things=itemsOf(x.id);
    const belongings=things.length?personSection('Вещи',things.map(it=>row(esc(it.name),when(it.joined?.[x.id]||it.since),()=>go('item',{id:it.id}),'',icon('box'))).join(''),'<span>'+things.length+'</span>'):'';
    const visa=records('person',x,true)[0];
    const record=block(dueRow(visa,'card')+(things.length?'':row('Вещи','',null,status('нет'),icon('box'))));
    return assignments(x)+driverMachine(x)+personPhone(x)+record+belongings;
  }
  function personDocuments(x){
    const recordsList=records('person',x,true);
    const cols=['Срок вышел','Скоро','Позже'].map((title,i)=>{
      const count=recordsList.filter(r=>r.group===i).length;
      return [title,count,count?['bad','gold',''][i]:''];
    });
    const dates=recordsList.map(r=>dueRow(r,'card')).join('');
    return sum(cols)+personSection('Документы',dates,'<span>'+recordsList.length+'</span>')+card('',row('Визы','',()=>go('visas'),'',icon('visa')));
  }
  function personWork(x){
    const job=personSection('Работа',valuePairs([['Вышел на работу',yearDate(x.start)],['Стаж',seniority(x.start)],['Уезжает',x.departOn?yearDate(x.departOn)+(typeof x.withPay==='boolean'?(x.withPay?' · с выплатой':' · без выплаты'):''):'ещё работает']])+row('Оклад','',()=>H.salary(x.id),'',icon('doc')),quickAction('Уезжает',()=>depart(x),'calendar'));
    // Итог за те же 30 дней, что «Месяц» на «Обзоре» и на «По районам».
    const got=job30(x),r=got.row;
    const result=learner(x)||manager(x)||lead(x)||outside(x)?'':got.load?'<div class="hb-loading" inert>'+card('',row('Результат · 30 дней','Доставлено · опозданий'))+'</div>':
      card('',row('Результат · 30 дней',r?'Доставлено '+fmt(r.done)+(r.late==null?'':' · опозданий '+fmt(r.late))+' · оценка '+(r.rating?String(r.rating).replace('.',','):'—'):got.miss?'не удалось загрузить':'заказов нет',r?()=>go('result',{id:x.id,period:'month'}):got.miss?()=>reload(true):null,'',icon('arrow')));
    return job+result+histCard('person',x.id);
  }
  function profile(x,p){
    const choices={'Сегодня':personToday,'Документы':personDocuments,'Работа':personWork};
    const panel=p.panel||'Сегодня';
    const nav=seg(Object.keys(choices),panel,key=>{if(p.panel!==key){p.panel=key;render()}});
    const call=(k,label,fn)=>'<button aria-label="'+label+'" '+on(()=>fn(x))+'>'+icon(k,19)+'</button>';
    const connect=H.reach(x)?'<div class="hb-pp-contact">'+call('call','Позвонить',H.call)+call('chat','Написать',H.chat)+'</div>':'';
    return ppRoute(esc(x.name),accessBar(x)+nav+listPanel(p,panel,choices[panel](x),'hb-pp-profile'),{act:connect,sub:esc(x.role)+(manager(x)?' · STAR':areaTxt(x)?' · '+esc(areaTxt(x)):'' )});
  }
  pages.person=p=>{
    const x=person(p.id);
    if(!x)return page('Команда',empty('ничего не нашлось','user'));
    return x.left?leftScreen(x,p):x.test?testScreen(x,p):profile(x,p);
  };

  // Назначения на день. Черновик хранит различия, базовый район остаётся неизменным.
  const projected = (p,id,base)=>p?.draft?.[id]?.next??base;
  const draftArea = (p,x)=>projected(p,'person:'+x.id,x.area);
  const draftOp = (p,a)=>projected(p,'area:'+a.id,a.op);
  function stage(p,key,base,next){
    p.draft??={};
    if(base===next)delete p.draft[key];
    else p.draft[key]={base,next};
  }
  function selectArea(x,p){
    const areaNow=draftArea(p,x);
    const choose = next=>{
      if(areaNow===next)return closeModal();
      if(!p)return write('person.area',{id:x.id,area:next});
      stage(p,'person:'+x.id,x.area,next);
      p.focus=next;
      render();
    };
    const districtButtons=zones().map(id=>choice(esc(area(id).name),x.base===id?'как обычно':'',code(id),areaNow===id,()=>choose(id))).join('');
    sheet(esc(x.name)+' · Район','<div class="hb-pp-options">'+(p?row('Карточка',esc(x.role),personLink(x),'',face(x.name)):'')+districtButtons+'</div>');
  }
  function selectOperator(a,p){
    const id=draftOp(p,a);
    const operators=active().filter(x=>op(x)||lead(x)).sort((x,y)=>Number(lead(x))-Number(lead(y)));
    const choose=next=>{stage(p,'area:'+a.id,a.op,next);render()};
    const buttons=operators.map(x=>choice(esc(x.name),a.base===x.id?'как обычно':lead(x)?'Старший оператор':'',face(x.name),id===x.id,()=>choose(x.id))).join('');
    sheet('Оператор · '+a.id,'<div class="hb-pp-options">'+(person(id)&&!person(id).left?row('Карточка',esc(pName(id)),personLink(person(id)),'',icon('user')):'')+buttons+'</div>');
  }
  function resetUsual(p){
    active().filter(driver).forEach(x=>stage(p,'person:'+x.id,x.area,x.base));
    S.areas.forEach(a=>stage(p,'area:'+a.id,a.op,a.base));
    render();
  }
  function saveRoster(p){
    const draft=p.draft||{};
    if(!Object.keys(draft).length)return;
    write('roster',{draft},{before:()=>{p.draft={}},conflict:()=>{p.draft={}}})
  }
  function initialFocus(p,prefix){
    const id=p.focus||(!p.didJump&&p.area);
    if(!id)return;
    p.didJump=true;p.focus='';
    after(()=>jump(prefix+id));
  }
  pages.areas=p=>{
    const roster=active().filter(driver), pupils=active().filter(learner), dirty=Object.keys(p.draft||{}).length;
    const unusual=roster.filter(x=>draftArea(p,x)!==x.base).length+S.areas.filter(a=>draftOp(p,a)!==a.base).length;
    const summary='<section class="hb-card hb-pp-summary"><div class="hb-main"><div class="hb-name">Переставлено '+num(unusual,'',unusual?'gold':'')+'</div>'+minor('Сегодня')+'</div>'+(unusual?act('Вернуть всё',()=>resetUsual(p)):'')+'</section>';
    const body=S.areas.map(a=>{
      const assigned=roster.filter(x=>draftArea(p,x)===a.id).sort((x,y)=>Number(x.base!==a.id)-Number(y.base!==a.id));
      const n=assigned.length, learners=pupils.filter(x=>x.area===a.id), l=learners.length;
      const caption=n+' '+plural(n,'водитель','водителя','водителей')+(l?' · '+l+' '+plural(l,'ученик','ученика','учеников'):'');
      const id=draftOp(p,a), changed=id!==a.base;
      const button='<button class="hb-act" aria-pressed="'+changed+'" '+on(()=>selectOperator(a,p))+'><span>'+esc(person(id)?.left?'не назначен':pName(id))+'</span>'+(changed?'<small>обычно '+esc(pName(a.base))+'</small>':'')+'</button>';
      const content=assigned.map(x=>{
        const c=carOf(x.id);
        const issue=[c?.repair?carLabel(c):'',x.blocked?'вход закрыт':'',x.duty==='late'?'смену не открыл':''].filter(Boolean).join(' · ');
        const detail=(c?carTitle(c)+dash+plate(c):'без машины')+(issue?'<span class="hb-pp-attn">'+esc(issue)+'</span>':'');
        const moved=draftArea(p,x)!==x.base;
        return row(esc(x.name)+(moved?' <span class="hb-pp-origin">из '+esc(x.base)+'</span>':''),detail,()=>selectArea(x,p),'',face(x.name));
      }).join('');
      return '<section class="hb-card hb-pp-card" id="hb-roster-'+a.id+'">'+areaHead(a,caption,button)+(content||'<div class="hb-pp-empty">нет водителей</div>')+learners.map(x=>row(esc(x.name),'Ученик · наставник '+esc(pName(x.mentor)),personLink(x),'',icon('user'))).join('')+'</section>';
    }).join('');
    const students=pupils.length?card('Ученики',pupils.map(x=>row(esc(x.name),esc(x.area)+' · наставник '+esc(pName(x.mentor)),personLink(x),'',face(x.name))).join(''),pupils.length):'';
    const lost=roster.filter(x=>!area(draftArea(p,x)));
    const withCar=(x,open)=>row(esc(x.name),carOf(x.id)?carTitle(carOf(x.id))+dash+plate(carOf(x.id)):'без машины',open,'',face(x.name));
    const test=(lost.length?card('Без района',lost.map(x=>withCar(x,()=>selectArea(x,p))).join(''),lost.length):'')+
      card(TESTS,testers().map(x=>withCar(x,personLink(x))).join('')||'<div class="hb-pp-empty">никого нет</div>',testers().length||'');
    initialFocus(p,'hb-roster-');
    return page('Кто на каком районе',summary+body+students+test,{sub:dirty?'Черновик · '+dirty:date(TODAY),foot:dirty?pair(btn('Отменить',()=>{p.draft={};render()},'second'),btn('Сохранить',()=>saveRoster(p))):''});
  };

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
      const {title,good,pending}=areaShift(a),crew=[...drivers(a.id),...active().filter(x=>learner(x)&&x.area===a.id&&x.start<=TODAY)].map(memberNow);
      const first=m=>a.closed&&a.stay.includes(m.x.id)?2:m.level==='off'?1:0;              // кого ждём — первыми
      crew.sort((m,n)=>first(n)-first(m)||Number(m.student)-Number(n.student)||Number(m.x.base!==a.id)-Number(n.x.base!==a.id));
      return {id:a.id,name:a.name,open:a.open,closed:a.closed,title,ok:good,pending,op:a.op,opName:opName(a),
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
        return {x:known,name:known?known.name:'Уехавший',student:false,state,home:m.working===false,from,to,level:/^смену не/.test(state)?'off':'usual'}
      });
      const title=closed?'закрыт в '+closed:open?'не закрыт':'не открыт';
      return {id:a.id,name:a.name,open,closed,title,ok:!!closed,op:p&&!p.left?p.id:'',opName:!who?'не назначен':p?.left?'Уехавший':p?.name||who,opState:closed?'смена закрыта':open?'смену не закрыл':'',crew}
    })
  }
  const clock=at=>at?H.clock(at):'';
  function shiftSheet(m,a,day){
    const details=[['Район',a.id+' · '+esc(a.name)],['День',date(day)],...m.from?[['Открыл смену',esc(m.from)],['Закрыл смену',esc(m.to||(day===TODAY?'ещё на смене':'не закрыл'))]]:[['Смена',esc(m.state)]]];
    if(day===TODAY&&m.x?.blocked)details.push(['Вход','закрыт с '+esc(m.x.blocked)]);
    sheet(esc(m.name),block(valuePairs(details)),m.x?btn(icon('user',17)+'Карточка',personLink(m.x),'second'):'');
  }
  function stepDay(p,offset){
    const value=new Date(Date.parse(p.day||TODAY)+86400000*offset).toISOString().slice(0,10);
    if(value>TODAY)return;
    p.day=value;render();
  }
  let drag, skipClick=0;
  views.addEventListener('pointerdown',e=>{
    drag=null;skipClick=0;
    if(cur()?.route!=='shifts'||modalStack.length||!e.isPrimary||e.button!==0||!e.target.closest('.hb-view .hb-scroll'))return;
    if((e.clientX-phone.getBoundingClientRect().left)/scale<=24)return;
    drag={id:e.pointerId,x:e.clientX,y:e.clientY,p:cur().p};
  });
  views.addEventListener('pointercancel',()=>drag=null);
  views.addEventListener('pointerup',e=>{
    if(!drag||modalStack.length||drag.id!==e.pointerId||cur()?.p!==drag.p)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;drag=null;
    if(Math.abs(dx)>50*scale&&Math.abs(dx)>1.65*Math.abs(dy)){
      skipClick=performance.now()+240;stepDay(cur().p,dx>0?-1:1);
    }
  });
  views.addEventListener('click',e=>{
    if(cur()?.route==='shifts'&&performance.now()<skipClick){e.preventDefault();e.stopImmediatePropagation();skipClick=0}
  },true);
  function dayBar(p){
    const day=p.day||TODAY,today=day===TODAY;
    const choose=iso=>{p.day=iso;render()};
    const calendar=()=>pickDate('Смены',day,iso=>{if(iso&&iso<=TODAY)choose(iso);else flash('День ещё не наступил')});
    const label=today?'Сегодня':daysBetween(day,TODAY)===1?'Вчера':yearDate(day);
    const attr=(available,fn)=>available?on(fn):'disabled';
    return '<div class="hb-card hb-pp-day"><button aria-label="Предыдущий день" '+on(()=>stepDay(p,-1))+'>'+icon('left',17)+'</button><button '+on(()=>choose(TODAY))+'><span class="hb-name">'+label+'</span>'+minor((today||label==='Вчера'?date(day)+' · ':'')+weekday(day))+'</button><button aria-label="Следующий день" '+attr(!today,()=>stepDay(p,1))+'>'+icon('right',17)+'</button><button aria-label="Календарь" '+on(calendar)+'>'+icon('calendar',19)+'</button></div>';
  }
  function shiftsPicker(p,list,selected){
    return districtsBar(list.map(a=>({id:a.id,title:a.title,status:a.ok?a.title.slice(-5):a.title,good:a.ok,pending:a.pending,
      selected:a.id===selected,fn:()=>{p.area=a.id;render()}})));
  }
  // Деления относятся к циферблату времени открытия. У неоткрытых смен нет стрелки или выдуманного прогресса.
  const tickArc='<svg class="hb-dial" aria-hidden="true" viewBox="0 0 160 94" fill="none">'+
    '<path d="M12 82a68 68 0 1 1 136 0" stroke="currentColor" opacity=".16"/>'+
    Array.from({length:41},(_,i)=>'<path d="M80 17v'+(i%5?'4':'8')+'" transform="rotate('+(i*4.5-90)+' 80 82)" stroke="currentColor" stroke-width="'+(i%5?1:1.55)+'" opacity="'+(i%5?'.36':'.9')+'" style="--ix:'+i+'"/>').join('')+
    '<circle cx="80" cy="14" r="2.8" fill="currentColor" stroke="#1b1622" stroke-width="1.25"/></svg>';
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
}

/* Условный профиль машины, не фотография и не поле учёта. */
paths.autoAdd='M14 20v-1a6 6 0 0 0-12 0v1M12 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0Zm6 1v8m-4-4h8';
paths.autoSwap='M3 8h17l-4-4m5 12H4l4 4';
paths.autoBid='M3 21V6l9-4 9 4v15M1 21h22M8 21V11h8v10m-8-6h8m-8 3h8M11 7h2';
paths.autoSign='M2 5h20v14H2zM6 5v14m4-9h8m-8 4h5';
function autoDrawing(c,raised=false){
 const sedan=/Corolla|Accent|Sunny/i.test(c.model);
 const stamp='hb-auto-'+(++uid),url=n=>'url(#'+stamp+n+')';
 const grad=(n,a,b,d,e)=>'<linearGradient id="'+stamp+n+'" x1="0" y1="0" x2="0.13" y2="1"><stop stop-color="'+a+'"/><stop offset=".45" stop-color="'+b+'"/><stop offset=".55" stop-color="'+d+'"/><stop offset="1" stop-color="'+e+'"/></linearGradient>';
 const rim=[0,72,144,216,288].map(d=>'<path transform="rotate('+d+')" d="M-1.6-2 -3.4-10 -1.6-11 0-5 1.5-11.2 3.2-10 1.4-1.5Z" fill="#ad9981"/>').join('');
 const wheel=x=>'<g transform="translate('+x+' 78)"><circle r="19.5" fill="#110e16" stroke="#584956" stroke-width="1.5"/><circle r="15.5" stroke="#433941" stroke-width=".8" fill="#14111b"/><circle r="12.8" fill="#342b35" stroke="#bfa584" stroke-width="1.25"/><circle r="9" stroke="#856f64" fill="#211924"/>'+rim+'<circle r="3.3" fill="#876d5b" stroke="#d4bb90"/></g>';
 const roof=sedan?'M19 54 27 44 62 39 Q85 18 115 18L150 18Q174 19 208 45':'M19 54 31 27 24 22 40 19Q76 12 144 15Q166 15 207 44';
 const windows=sedan?'M74 39Q92 21 117 21H130L126 41ZM136 21H150Q172 23 199 44L133 41Z':'M40 26Q57 21 72 21L78 37 47 35Q42 35 40 26ZM78 20Q96 18 125 19L124 41 85 38ZM131 19H145Q160 20 198 44L131 41Z';
 const markup='<svg class="hb-auto-art" viewBox="0 0 296 '+(raised?'148':'112')+'" fill="none" aria-hidden="true"><defs>'+
 (raised&&c.color==='красный'?grad('body','#df9687','#993f45','#742d3c','#371f2d'):grad('body','#bfa27e','#6e5a56','#4a3942','#221b2a'))+grad('glass','#574653','#27202d','#211a26','#181520')+grad('rim','#ecd7a6','#9a775e','#42313b','#f4ddaa')+
 '</defs>'+ (raised?liftFrame():'<g stroke="#c7a576" stroke-width=".85"><path d="M6 98h284" opacity=".39"/><path d="M13 44V13h30m216 0h24v31M13 78v11h15m255-11v11h-15" opacity=".4"/><path d="M8 70h278M8 49h278M139 8v89M75 5v91m146-87v88" opacity=".19" stroke-dasharray="3 5"/></g>')+
 '<ellipse cx="149" cy="94" rx="127" ry="5.6" fill="#0b0810" opacity=".66"/>'+
 '<path d="'+roof+'Q249 48 262 55L272 62 274 76 279 81 277 87 259 89 255 84Q255 54 230 54Q205 54 205 84L201 87H95L90 84Q90 54 65 54Q40 54 40 84L22 81 16 75 19 66Z" fill="'+url('body')+'" stroke="'+url('rim')+'" stroke-width="1.85"/>'+
 '<path d="'+windows+'" fill="'+url('glass')+'" stroke="#332633" stroke-width="1.25" stroke-linejoin="round"/>'+
 '<path d="M83 42l-2 10 14 28h102l5-25-3-9m-70-2v36" stroke="#2b222e" stroke-width="1.5"/>'+
 '<path d="M24 49Q77 43 159 48T258 55M93 80l100-5 8-8" stroke="#d1af82" opacity=".7" stroke-width="1.5"/>'+
 '<path d="m99 75 95-18-6 10-78 9z" fill="#d0b285" opacity=".17"/><path d="M92 52h10m37 1h10" stroke="#e2c594" stroke-linecap="round" stroke-width="2"/>'+
 '<path d="m187 45-7-7 12 1 6 8z" fill="#58454a" stroke="#d0ad7a" stroke-width="1.3"/><path d="m246 56 21 4 3 6-16-3z" fill="#eed4a1"/><path d="m257 72 15 2 2 7h-13zM20 70l14 3-2 6-14-5z" fill="#14111b"/><path d="m21 51 20 1-8 6-14-1" fill="#b48571"/>'+
 '<path d="M38 81Q38 53 65 53T92 82M203 83Q203 53 230 53T257 83" stroke="#221923" stroke-width="4"/><path d="M93 85h109" stroke="#a3896b" stroke-width="2"/>'+wheel(65)+wheel(230);
 return markup+(raised?'</g>':'')+'</svg>';
}
/* Синхронно поднимаются верхняя площадка и опоры. */
function liftFrame(){
  return '<g stroke-linecap="round"><path d="M5 141h286M9 34V15h26m226 0h26v19" stroke="#ad9178" opacity=".42"/>'+
   '<path d="M8 52h280M8 77h280M8 102h280M50 10v120M246 10v120M148 8v126" stroke="#b69681" stroke-dasharray="2 7" opacity=".26"/>'+
   '<path d="M54 138h188" stroke="#806962" stroke-width="6"/><path d="M54 136h188" stroke="#ebc68c"/>'+
   '<g class="hb-lift-arms"><path d="M75 137l57-33m-57 0 57 33m32 0 57-33m-57 0 57 33" stroke="#7d6654" stroke-width="7"/>'+
   '<path d="M75 136l57-33m-57 0 57 33m32 0 57-33m-57 0 57 33" stroke="#e0b87d" stroke-width="2"/>'+
   '<g stroke="#c3a472" stroke-width="2" fill="#17131d"><circle cx="103.5" cy="120" r="4"/><circle cx="192.5" cy="120" r="4"/></g></g></g>'+
   '<g class="hb-lift-body"><rect x="17" y="98" width="262" height="8" rx="2" fill="#705848" stroke="#c2a171"/><path stroke="#e6c187" d="M20 98H277"/>'+
   '<path d="M22 104l4-4m5 4 4-4m5 4 4-4m208 4 4-4m5 4 4-4m5 4 4-4" stroke="#f4d293" stroke-width="3"/>'
}
function serviceLift(c){return '<div class="hb-service-lift">'+autoDrawing(c,true)+'</div>'}

/* Изменение держателя и осмотры всех участвующих машин сохраняются одной операцией. */
function examPerson(id){
 const x=person(id);return x?.left?'Уехавший':x?.name||''
}
function carExamLabel(r){
 if(!r)return 'Нет осмотра';
 if(!r.looked)return 'Без осмотра';
 if(r.same)return 'Без изменений';
 return r.areas?.length?r.areas.join(' · '):'Без повреждений'
}
function examInitial(c){
 return c.driver&&c.activeExam?c.exams?.find(r=>r.id===c.activeExam&&r.to===c.driver):null
}
const examMinKm=c=>c.lowKm||0;
function carConditionMap(){
 const k='hb-ax-'+(++uid);
 const zone=(label,d)=>'<path data-part="'+label+'" d="'+d+'"/>';
 return '<svg class="hb-exam-outline" viewBox="0 0 100 180" aria-hidden="true" fill="none" stroke-linecap="round" stroke-linejoin="round"><defs>'+
 '<linearGradient id="'+k+'-metal"><stop stop-color="#655260"/><stop offset=".18" stop-color="#3c323f"/><stop offset=".56" stop-color="#4f414b"/><stop offset=".85" stop-color="#332938"/><stop offset="1" stop-color="#69535d"/></linearGradient>'+
 '<linearGradient id="'+k+'-window" x1="0" x2=".6" y1="0" y2="1"><stop stop-color="#514352"/><stop offset=".5" stop-color="#251d2c"/><stop offset="1" stop-color="#15101c"/></linearGradient></defs>'+
 '<g stroke="#836b6b" stroke-width=".8" opacity=".66"><path d="M5 22V10h13m64 0h13v12m0 136v12H82m-64 0H5v-12"/><path d="M5 90h90M50 4v172" opacity=".6" stroke-dasharray="2 4"/></g>'+
 '<g stroke="#a08a7a" fill="#221d28" stroke-width="1">'+[19,81].map(x=>[40,132].map(y=>'<rect x="'+(x-4)+'" y="'+(y-11)+'" width="8" height="22" rx="3"/>').join('')).join('')+'</g>'+
 '<path d="M19 30Q19 11 35 9Q50 6 65 9Q81 11 81 30L82 140Q82 165 68 169Q50 173 32 169Q18 165 18 140Z" fill="url(#'+k+'-metal)" stroke="#d0b183" stroke-width="1.5"/>'+
 '<path d="M25 29Q27 14 33 16L29 28ZM75 29Q73 14 67 16L71 28Z" fill="#f3d9a8"/><path d="M37 13Q50 10 63 13L60 17H40Z" fill="#16111a"/>'+
 '<path d="M22 64Q20 59 12 65L11 69H21ZM78 64Q80 59 88 65L89 69H79Z" fill="#51434b" stroke="#bc9e80"/>'+
 '<path d="M25 53Q50 43 75 53L70 76Q50 71 30 76ZM24 63L28 82V126L23 138ZM76 63L72 82V126L77 138ZM30 132Q50 135 70 132L75 150Q50 158 25 150Z" fill="url(#'+k+'-window)" stroke="#8f7872"/>'+
 '<path d="M28 52Q50 44 72 52M30 78Q50 73 70 78L68 128Q50 131 32 128ZM33 21 28 43M67 21 72 43M25 101h3m44 0h4M25 156q25 7 50 0" stroke="#ac8e7c" opacity=".6"/>'+
 '<path d="M22 150v7l9 5M78 150v7l-9 5" stroke="#b37c7f" stroke-width="2.8"/>'+
 '<g class="hb-exam-parts">'+zone('Спереди','M22 30Q22 10 50 10Q78 10 78 30V46Q50 38 22 46Z')+zone('Сзади','M23 151Q50 159 77 151L72 165Q50 171 28 165Z')+
 zone('Слева','M18 45H25V145H18Z')+zone('Справа','M75 45H82V145H75Z')+zone('Стёкла','M25 53Q50 43 75 53L70 76Q50 71 30 76ZM30 132Q50 135 70 132L75 150Q50 158 25 150Z')+
 zone('Салон','M32 79Q50 75 68 79V128Q50 131 32 128Z')+zone('Колёса','M14 30h6v21h-6ZM80 30h6v21h-6ZM14 121h6v22h-6ZM80 121h6v22h-6Z')+zone('Другое','M43 85h14v14H43Z')+'</g></svg>'
}
const examZones=['Спереди','Сзади','Слева','Справа','Стёкла','Салон','Колёса','Другое'];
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

/* Осмотры читаются из машины. Пары только по baseline, без подбора по дате или водителю. */
function carExamLog(c) {
  return carExamPanels(c);
}
function showCarExam(c, exam) {
  if (!exam) return;
  return sheet(esc(c.plate), carExamPanels(c,exam));
}
function carExamPanels(c, selected) {
  const exams=c.exams||[], latest=selected||exams[0];
  const name=id=>id?examPerson(id)||'':'';
  const caption=(title,personName)=>[title,personName].filter(Boolean).map(esc).join(' · ');
  const head=(title,k='inspect',extra='')=>'<div class="hb-head"><h2>'+icon(k,18)+title+'</h2>'+extra+'</div>';
  if (!latest) {
    const driver=name(c.driver);
    return '<section class="hb-card hb-cx-empty">'+
      '<div>'+autoDrawing(c)+'<h2>Осмотров нет</h2></div>'+
      '<div class="hb-cx-holder">'+(driver?icon('user',18)+'<strong>'+esc(driver)+'</strong>':'')+
      '<span>'+esc(carLabel(c))+'</span></div></section>';
  }
  const records=new Map(exams.map(r=>[r.id,r]));
  const previous=r=>{
    const base=r.from&&r.baseline&&records.get(r.baseline);
    return base&&base!==r&&base.to===r.from?base:null;
  };
  const km=r=>r&&r.km!=null&&r.km!==''&&Number.isFinite(+r.km)?Number(r.km):null;
  const delta=(a,b)=>km(a)!=null&&km(b)!=null?km(b)-km(a):null;
  const distance=n=>'<span class="hb-cx-km">'+num(n,'км')+'</span>';
  const when=r=>[r.day&&date(r.day),r.time].filter(Boolean).map(esc).join(' · ');
  const details=(r,phase)=>{
    const zones=r.areas||[], marked=!!zones.length;
    const returnedSame=r.same&&phase!==before;
    const state=esc(returnedSame||!r.looked?carExamLabel(r):marked?zones.join(' · '):'Без повреждений');
    const saved=returnedSame&&marked?'<span class="hb-cx-existing">'+esc(zones.join(' · '))+'</span>':'';
    const note=r.note?'<p>'+esc(r.note)+'</p>':'';
    return '<div class="hb-cx-state">'+icon(!r.looked?'gauge':returnedSame||!marked?'check':'inspect',17)+'<strong>'+state+'</strong></div>'+saved+note;
  };
  const photos=(r,title)=>{
    const body=(r.pics||[]).filter(Boolean).map((src,i)=>proofButton(src,i,title)).join('');
    const meter=r.dial?'<div class="hb-cx-meter">'+proofButton(r.dial,0,title+' · одометр')+'<span>'+icon('gauge',14)+'Одометр</span></div>':'';
    return meter+(body?'<div class="hb-cx-shots">'+body+'</div>':'');
  };
  const stamp=r=>'<div class="hb-cx-stamp"><span>'+when(r)+'</span>'+(r.by?'<small>'+esc(r.by)+'</small>':'')+'</div>';
  const before='При выдаче', afterLabel='При возврате';
  function single(r) {
    const gallery=photos(r,before);
    return '<section class="hb-card hb-cx-box hb-cx-one">'+head(caption(before,name(r.to)),'letGo')+
      '<div class="hb-cx-band">'+stamp(r)+(km(r)!=null?distance(km(r)):'')+'</div>'+
      '<div class="hb-cx-info">'+details(r,before)+'</div>'+
      (gallery?'<div class="hb-cx-gallery">'+gallery+'</div>':'')+'</section>';
  }
  function compare(r) {
    const a=previous(r), diff=delta(a,r);
    const data=(render)=>'<div class="hb-cx-pair"><div>'+(a?render(a,before):'')+'</div><div>'+render(r,afterLabel)+'</div></div>';
    const pictures=(a&&photos(a,before))||'', last=photos(r,afterLabel);
    const title=name(r.from);
    const total=diff!=null?'<div class="hb-cx-total"><span>Разница</span>'+distance(diff)+'</div>':'';
    return '<section class="hb-card hb-cx-box hb-cx-two">'+head(esc(title||'Возврат'),title?'user':'getBack',total)+
      '<div class="hb-cx-pair hb-cx-titles"><div><strong>'+before+'</strong>'+(a?stamp(a):'<span class="hb-cx-unknown">Нет осмотра</span>')+'</div><div><strong>'+afterLabel+'</strong>'+stamp(r)+'</div></div>'+
      (km(a)!=null||km(r)!=null?data(x=>km(x)!=null?distance(km(x)):''):'')+data(details)+
      (pictures||last?'<div class="hb-cx-pair hb-cx-pictures"><div>'+pictures+'</div><div>'+last+'</div></div>':'')+
      carPhotoCompare(a,r)+'</section>';
  }
  // При пересадке один осмотр открывает выдачу следующему и завершает предыдущий период.
  if (selected) return selected.from?compare(selected):single(selected);
  const issued=!!latest.to;
  const main=issued?single(latest):latest.from?compare(latest):single(latest);
  const linked=new Set(exams.map(previous).filter(Boolean));
  const history=exams.filter(r=>{
    if (r===latest) return issued&&!!r.from;
    return r.from||!linked.has(r);
  });
  if (!history.length) return main;
  const list=history.map(r=>{
    const a=previous(r),diff=delta(a,r);
    const label=caption(r.from?'Возврат':'Выдача',name(r.from||r.to));
    const dates=a?esc(date(a.day))+' — '+esc(date(r.day)):when(r);
    return row(label,dates,()=>showCarExam(c,r),diff!=null?distance(diff):'',icon(r.from?'getBack':'letGo',18));
  }).join('');
  return main+'<section class="hb-card hb-cx-history">'+head('История','history')+list+'</section>';
}

/* Сравниваем только два замера, относящихся к одному интервалу пользования. */
function carPhotoCompare(a,b){
  if(!a||!b)return '';
  const body=a.pics?.length&&b.pics?.length,meter=a.dial&&b.dial;
  if(!body&&!meter)return '';
  const openCompare=()=>{
    const indices=[0,0], albums=[a,b].map(x=>x.pics||[]), labels=['При выдаче','При возврате'];
    let odometer=!body;
    const tabs=body&&meter?'<div class="hb-seg hb-photo-modes">'+['Машина','Одометр'].map((t,i)=>'<button '+on(()=>{odometer=!!i;update()})+'>'+t+'</button>').join('')+'</div>':'';
    const pictures='<div class="hb-photo-stage"><img alt="При выдаче"><img alt="При возврате"><span class="hb-slide-line"><i>'+icon('left',15)+icon('right',15)+'</i></span><input aria-label="Граница сравнения" type="range" min="0" max="100" step="1" value="50"></div>';
    const columns='<div class="hb-compare-captions">'+labels.map((t,i)=>'<div>'+t+'<strong>'+([a,b][i].km!=null?num([a,b][i].km,'км'):'—')+'</strong></div>').join('')+'</div>';
    const layer=sheet('Сравнение фото',tabs+columns+pictures+'<div class="hb-photo-turns"></div>');
    layer.querySelector('.hb-sheet').classList.add('hb-photo-compare');
    const stage=layer.querySelector('.hb-photo-stage'),slider=stage.querySelector('input'),controls=layer.querySelector('.hb-photo-turns');
    function slide(){stage.style.setProperty('--hb-offset',slider.value+'%')}
    slider.oninput=slide;
    function drag(evt){
      const box=slider.getBoundingClientRect();
      slider.value=String(Math.round(100*(evt.clientX-box.left)/box.width));slide()
    }
    slider.onpointerdown=e=>{
      if(!e.isPrimary||e.button!==0)return;
      e.preventDefault();slider.setPointerCapture(e.pointerId);slider.focus({preventScroll:true});drag(e)
    };
    slider.onpointermove=e=>{if(slider.hasPointerCapture(e.pointerId))drag(e)};
    function update(){
      layer.querySelectorAll('.hb-photo-modes button').forEach((el,i)=>el.setAttribute('aria-pressed',String(!!i===odometer)));
      stage.querySelectorAll('img').forEach((e,i)=>{showShot(e,odometer?[a,b][i].dial:albums[i][indices[i]])});
      slider.value='50';slide();
      controls.hidden=odometer||albums.every(arr=>arr.length<2);
      controls.innerHTML=albums.map((arr,i)=>{
        if(odometer||arr.length<2)return '<div></div>';
        const turn=n=>'<button aria-label="'+labels[i]+' · '+(n>0?'следующее':'предыдущее')+'" '+on(()=>{indices[i]=(indices[i]+n+arr.length)%arr.length;update()})+'>'+icon(n<0?'left':'right',16)+'</button>';
        return '<div>'+turn(-1)+'<span>'+(indices[i]+1)+' / '+arr.length+'</span>'+turn(1)+'</div>'
      }).join('');
      bind(controls)
    }
    update()
  };
  return '<button class="hb-photo-compare-btn" '+on(openCompare)+'>'+icon('compare',19)+'Сравнить фото</button>'
}

{
  const fleet=()=>S.cars.filter(c=>!c.removed);
  const groups=['Все','С водителем','Свободны','В ремонте','Ждём пробег'];
  const state=c=>c.repair?3:c.driver?1:2;
  const waiting=c=>!!c.waiting&&!!c.driver&&!c.repair&&!person(c.driver)?.left;
  const driverName=c=>!c.driver?(c.repair?'без водителя':'свободна'):person(c.driver)?.left?'не вернули':person(c.driver)?.name||c.driver;
  const driverLabel=c=>c.driver&&!person(c.driver)?.left?[driverName(c),person(c.driver)?.area].filter(Boolean).join(' · '):driverName(c);
  const carTitle=c=>esc(c.plate)+' · '+esc(c.model);
  const kmText=v=>v==null?'—':fmt(v)+' км';
  const carDays=(a,b=TODAY)=>Math.max(0,Math.round((Date.parse(b)-Date.parse(a))/864e5));
  const spellDays=d=>d+' '+plural(d,'день','дня','дней');
  const carKey=c=>'car:'+c.id;
  const cGo=c=>()=>go('car',{id:c.id});
  const cPerson=id=>()=>go('person',{id});
  const freeDrivers=()=>drivers();
  const arrow=()=>'<span class="hb-chev">'+icon('right',14)+'</span>';
  const plate=(c)=>'<span class="hb-cplate'+(c.plate.length>13?' hb-cplate-long':'')+'">'+esc(c.plate)+'</span>';
  const detailPairs=rows=>'<div class="hb-pairs hb-cpairs">'+rows.filter(Boolean).map(([k,v])=>'<div><span>'+esc(k)+'</span><b>'+esc(v)+'</b></div>').join('')+'</div>';
  const cControls=html=>'<div class="hb-ccontrols">'+html+'</div>';
  const selectRow=(main,sub,fn,selected=false,left='')=>'<button class="hb-row hb-cselect" aria-pressed="'+selected+'" '+(fn?on(fn):'disabled')+'>'+left+'<span class="hb-main"><span class="hb-name">'+main+'</span><span class="hb-sub">'+sub+'</span></span>'+(selected?icon('check',18):'')+'</button>';
  const cRow=(c,mini=false)=>'<button class="hb-row hb-crow" '+on(cGo(c))+'><span class="hb-main"><span class="hb-name">'+esc(c.model)+' · '+plate(c)+'</span><span class="hb-sub">'+esc(c.color)+' · '+esc(mini?driverLabel(c):api.rentName(c))+'</span></span>'+(mini?'':'<span class="hb-cowner"><span>'+esc(c.driver?driverLabel(c):c.repair?'':driverName(c))+'</span>'+(c.repair||waiting(c)?'<span class="hb-sub hb-bad">'+esc(c.repair?carLabel(c):'ждём пробег')+'</span>':'')+api.leaseDate(c)+'</span>')+arrow()+'</button>';
  const pane=s=>'<div class="hb-pane"><div class="hb-rstack">'+s+'</div></div>';
  const withPhotos=(cars,month)=>cars.filter(c=>snapshots(c,month).some(r=>r.photo||r.exam?.dial)).length;
  // Те же панели, что на главной Хаба. Отбор открывается сразу в реестре.
  pages.cars=()=>{
    const f=api.fleetSummary(),cars=fleet();
    const owner=(label,value,i)=>'<button '+on(()=>go('garage',{owner:i}))+'><span>'+label+'</span>'+num(value)+arrow()+'</button>';
    const park='<section class="hb-card hb-cfleet">'+
      '<button class="hb-fb-total" '+on(()=>go('garage'))+'>'+
      '<span class="hb-ov-title">'+icon('car',22)+'<strong>Все машины</strong>'+arrow()+'</span>'+
      '<span class="hb-ov-number">'+num(f.all,'','gold')+'<span>в парке</span></span></button>'+
      '<div class="hb-fb-property">'+owner('Свои',f.own,1)+owner('В аренде',f.leased,2)+(f.blank?owner('Не указано',f.blank,3):'')+'</div></section>';
    const repair=cars.filter(c=>c.repair).sort((a,b)=>a.repair.start.localeCompare(b.repair.start))[0];
    const days=repair?carDays(repair.repair.start):0;
    const log=kmAll(),mileage=overviewLink('Пробег','gauge','mileage',log.miss?'—':withPhotos(cars),'из '+f.all,'Ждём пробег · '+f.waiting,false)
      .replace('hb-overview-link',log.value||log.miss?'hb-overview-link':'hb-overview-link hb-loading');
    const service=overviewLink('Ремонт','repair','repairs',f.repair,'в ремонте',repair?(repair.plate.length<=10?repair.plate+' · ':'')+(days?spellDays(days):'сегодня'):'В истории · '+repairInfo(cars).ended.length,false);
    const due=deadlines('Машины').filter(r=>r.group<2),first=due[0];
    const docs='<button class="hb-card hb-fb-docs" '+on(()=>go('deadlines',{filter:'Машины',scope:'cars'}))+'>'+
      '<span class="hb-ov-title">'+icon('shield',21)+'<strong>Документы</strong>'+arrow()+'</span>'+
      '<span class="hb-fb-doc-info"><span class="hb-fb-needed">'+num(due.length,'',due.length?'gold':'')+'<small>'+plural(due.length,'срок','срока','сроков')+'</small></span>'+
      '<span class="hb-fb-next">'+(first?'<small>'+esc(first.key)+' · '+esc(first.name)+'</small><strong class="'+(first.color==='bad'?'hb-bad':'')+'">'+esc(date(first.info.date))+'</strong>':'<small>Страховка и пассинг</small>')+'</span></span></button>';
    const companies=compactLink('Рентакары','hub','rents',f.rents);
    const contracts='<button class="hb-compact-link" '+on(()=>go('contracts'))+'><span>'+icon('doc',18)+'Договоры</span><span>'+num(f.contracts)+(f.returns?'<small>'+f.returns+' к возврату</small>':'')+arrow()+'</span></button>';
    const rent='<section class="hb-shortcuts hb-fb-rent">'+companies+contracts+'</section>';
    return page('Машины','<div class="hb-fleet-board">'+park+pair(mileage,service)+docs+rent+'</div>',{foot:btn(icon('plus',18)+'Добавить машину',()=>newCar())});
  };
  const searchKey=normalize;
  pages.garage=p=>{
    const f=p.filter||0,owner=p.rent?2:p.owner||0,q=searchKey(p.query),fleetList=fleet();
    const matches=c=>!q||[c.plate,c.model,driverName(c),api.rentName(c),c.color,person(c.driver)?.area].some(v=>searchKey(v).includes(q));
    const pool=fleetList.filter(matches);
    const byOwner=i=>pool.filter(c=>p.rent?c.rent===p.rent:i===1?c.own==='own':i===2?c.own==='rent':i===3?!c.own:true);
    const all=byOwner(owner),subset=i=>all.filter(c=>!i||i===4&&waiting(c)||state(c)===i),visible=subset(f);
    const redraw=(props,focus=false,pos=0)=>{
      Object.assign(p,props);
      after(()=>{
        const field=$('.hb-view .hb-gquery input'),panel=$('.hb-view .hb-pane');
        if(focus&&field){field.focus({preventScroll:true});field.setSelectionRange(pos,pos)}
        if(panel)panel.scrollTop=0;
      });
      render();
    };
    const owners=['Все машины','Свои','В аренде'].concat(owner===3||fleetList.some(c=>!c.own)?'Не указано':[]);
    const top=p.rent?'<button class="hb-gcompany" '+on(()=>go('rent',{id:p.rent}))+'>'+icon('key',18)+esc(api.companyName(p.rent))+arrow()+'</button>':
      '<div class="hb-gowners">'+owners.map((label,i)=>'<button aria-selected="'+(i===owner)+'" '+on(()=>redraw({owner:i,filter:0}))+'>'+esc(label)+num(byOwner(i).length)+'</button>').join('')+'</div>';
    const filters='<div class="hb-card hb-gmetrics">'+[1,2,3,4].map(i=>{
      const n=subset(i).length,label=groups[i],selected=f===i;
      return '<button aria-label="'+label+' · '+n+'" aria-pressed="'+selected+'" '+on(()=>redraw({filter:selected?0:i}))+'><span>'+icon(['','steer','key','repair','clock'][i],17)+num(n,'',n&&i>2?'bad':'')+'</span><small>'+label+'</small></button>';
    }).join('')+'</div>';
    function vehicle(c){
      const a=api.leaseFor(c.id),x=person(c.driver),zone=x&&!x.left?x.area:'';
      const driver='<span class="hb-gdriver">'+icon(c.driver?'steer':'key',15)+'<span>'+esc(driverName(c))+'</span>'+(zone?code(zone):'')+'</span>';
      const notice=c.repair?carLabel(c):waiting(c)?'Ждём пробег':'';
      const property='<span class="hb-gowner">'+icon(c.own==='rent'?'doc':'car',15)+'<span>'+esc(c.own==='rent'?api.rentName(c):c.own==='own'?'Своя машина':'Чья — не указано')+'</span></span>';
      const dateSide=a?'<span class="hb-gdate">'+icon(a.end<TODAY?'alert':'calendar',15)+api.leaseDate(c)+'</span>':
        '<span class="hb-gdate">'+icon('gauge',15)+(c.km==null?'показаний нет':num(c.km,'км'))+'</span>';
      return '<button class="hb-crow hb-card hb-gauto" '+on(cGo(c))+'><span class="hb-gbody">'+plateSign(c)+
      '<span class="hb-gdesc"><span class="hb-gname"><strong>'+esc(c.model)+'</strong><span>'+esc(c.color)+'</span></span>'+
      '<span class="hb-gstate">'+driver+(notice?'<span class="hb-bad">'+esc(notice)+'</span>':'')+'</span></span>'+arrow()+'</span>'+
      '<span class="hb-gterms">'+property+dateSide+'</span></button>';
    }
    const emptyText=q?'ничего не нашлось':['машин нет','машин с водителем нет','свободных машин нет','машин в ремонте нет','показаний не ждём'][f];
    const list='<div class="hb-pane hb-garage">'+(visible.length?visible.map(vehicle).join(''):empty(emptyText,q?'search':'car'))+'</div>';
    const search=()=>redraw({search:true},true,(p.query||'').length);
    const update=e=>{
      p.query=e.target.value;
      const fresh=document.createElement('div');fresh.innerHTML=pages.garage(p);
      const box=$('.hb-view .hb-scroll'),count='.hb-gquery .hb-num';
      box.innerHTML=fresh.querySelector('.hb-scroll').innerHTML;bind(box);
      $('.hb-view '+count).replaceWith(fresh.querySelector(count))
    };
    const field='<div class="hb-gquery">'+icon('search',18)+'<input type="search" aria-label="Поиск" placeholder="Поиск" maxlength="60" autocomplete="off" value="'+esc(p.query||'')+'" '+on(update,'input')+'>'+num(visible.length)+'</div>';
    const title=p.search?field:'<span class="hb-gtitle">'+esc(f?groups[f]:p.rent?'В аренде':'Машины')+num(visible.length)+'</span>';
    const action='<button aria-label="'+(p.search?'Закрыть поиск':'Поиск')+'" class="hb-act" '+on(p.search?()=>redraw({search:false,query:''}):search)+'>'+icon(p.search?'x':'search',20)+'</button>';
    return page(title,top+filters+list,{act:action,foot:btn(icon('plus',18)+'Добавить машину',()=>newCar(owner===2,p.rent))});
  };

  function carFields(c={}){
    return '<div class="hb-cfields">'+field('Модель','hb-model',c.model||'')+field('Цвет','hb-color',c.color||'','text',24)+field('Номер','hb-plate',c.plate||'','text',16)+'</div>';
  }
  function carValues(c){
    const value={},wrong=[];
    for(const key of ['model','color','plate']){
      const el=$('#hb-'+key);
      value[key]=el.value.trim().replace(/\s+/g,' ');
      if(key==='plate')value[key]=value[key].toUpperCase();
      const invalid=!value[key]&&!(key==='color'&&c&&!c.color)||key==='plate'&&fleet().some(x=>x.id!==c?.id&&x.plate.toUpperCase().replace(/\s/g,'')===value[key].replace(/\s/g,''));
      el.setAttribute('aria-invalid',String(invalid));
      if(invalid)wrong.push(el);
    }
    if(wrong.length){wrong[0].focus();if(wrong[0].value.trim())flash('Такой номер уже есть');return null}
    return value;
  }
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
  api.takeCar=takeCar;
  api.plateSign=plateSign;
  function busy(c,id){
    if(c.driver===id||c.repair||c.removed||person(c.driver)?.left)return;
    if(!c.driver){changeDriver(c,id,false);return}
    const who=driverName(c),old=carOf(id),swap=old&&!old.repair;
    const option=(a,b,enabled,kind)=>btn('<span class="hb-ccaption">'+a+'<small>'+esc(who)+' → '+esc(b)+'</small></span>',()=>changeDriver(c,id,enabled),kind);
    ask(esc(c.plate)+' · '+esc(who),'<div class="hb-cswap"><div class="hb-sub">'+esc(person(id).name)+' → '+plate(c)+'</div>'+(swap?option('Поменяться машинами',old.plate,true,''):'')+option('Забрать','без машины',false,swap?'second':'')+btn('Отмена',closeModal,'second')+'</div>');
  }
  api.chooseCar=id=>{
    const list=fleet().sort((a,b)=>{const rank=c=>c.driver===id?0:!c.driver&&!c.repair?1:c.repair?3:2;return rank(a)-rank(b)});
    sheet('Сменить машину','<div>'+(list.map(c=>selectRow(carTitle(c),esc(c.color)+' · '+esc(c.repair?carLabel(c):driverLabel(c)),c.repair||c.driver===id||person(c.driver)?.left?null:()=>busy(c,id),c.driver===id,icon('car',19))).join('')||empty('машин нет','car'))+'</div>');
  };
  function chooseDriver(c){
    const drivers=freeDrivers().sort((x,y)=>Number(!!carOf(x.id))-Number(!!carOf(y.id)));
    sheet(c.driver?'Сменить водителя':'Назначить водителя','<div class="hb-assign-driver">'+(drivers.map(x=>{
      const own=carOf(x.id);
      return selectRow(esc(x.name),esc([x.area,own?own.plate:'без машины',own?.repair?carLabel(own):''].filter(Boolean).join(' · ')),x.id===c.driver?null:()=>busy(c,x.id),x.id===c.driver,face(x.name));
    }).join('')||empty('водителей нет','user'))+'</div>');
  }
  function driverCard(c){
    const x=person(c.driver),assigned=!!c.driver&&!x?.left;
    const desc=c.since?'с '+date(c.since):'';
    const condition=x?.left&&!c.repair?'не вернули':carLabel(c);
    const head='<div class="hb-head"><h2>'+icon('steer',19)+'Водитель</h2>'+(c.repair?(assigned?'<span>Ответственный</span>':''):'<span class="hb-auto-state '+(x?.left?'hb-in-service':'')+'">'+esc(condition)+'</span>')+'</div>';
    const name='<span class="hb-name">'+esc(driverName(c))+'</span>'+(x?.area?code(x.area):'');
    const driver=assigned?'<button class="hb-row hb-current-user" '+on(cPerson(x.id))+'>'+face(x.name)+'<span class="hb-main">'+name+(desc?'<small>'+esc(desc)+'</small>':'')+'</span>'+arrow()+'</button>':'';
    const change=btn(icon('autoSwap',17)+'Сменить водителя',()=>chooseDriver(c),'second');
    const take=btn(icon('getBack',17)+'Забрать',()=>takeCar(c),'second');
    const give=btn(icon('autoAdd',20)+'Назначить водителя',()=>chooseDriver(c));
    const controls=c.repair?'':x?.left?take:c.driver?pair(change,take):give;
    const none=c.repair&&!assigned?'<div class="hb-no-meter">'+icon('user',19)+(x?.left?'не вернули':'без водителя')+'</div>':'';
    return '<section class="hb-card hb-drive-panel">'+head+(driver||none)+(controls?'<div class="hb-drive-actions">'+controls+'</div>':'')+'</section>';
  }
  function serviceCard(c,totals){
    const r=c.repair,open=()=>go('repairs',{id:c.id});
    const count=totals.count;
    const facts=count?count+' '+plural(count,'ремонт','ремонта','ремонтов')+' · '+spellDays(totals.days)+' простоя':'ремонтов нет';
    const last=r?'<span class="hb-fault-copy">'+esc(r.note)+'</span><small>Сдал · '+esc(person(r.by)?.left?'—':r.by||'—')+' · '+date(r.start)+'</small>':'<small>'+esc(facts)+'</small>';
    const summary='<button class="hb-repair-index" '+(r?'aria-label="Ремонт · '+esc(carLabel(c))+' · '+esc(r.note)+'" ':'') +on(open)+'><span class="hb-service-icon">'+icon('repair',22)+'</span><span class="hb-main"><strong>'+(r?'<span class="hb-auto-state hb-in-service">'+esc(carLabel(c))+'</span>':'Ремонт')+'</strong>'+last+'</span>'+arrow()+'</button>';
    const action=btn(icon(r?'check':'autoBid',18)+(r?'Забрали из ремонта':'Сдать в ремонт'),()=>go(r?'repairOut':'repairIn',{id:c.id}),r?'':'second');
    return '<section class="hb-card hb-maintenance '+(r?'hb-workshop':'')+'">'+summary+'<div class="hb-service-action">'+action+'</div></section>';
  }
  function previousDrivers(c){
    const list=(c.prev||[]).filter(r=>r.driver&&person(r.driver)&&!person(r.driver).left);
    return card(icon('steer',18)+'Кто ездил',list.length?list.map(r=>row(esc(person(r.driver).name),(r.start?date(r.start)+' — ':'до ')+date(r.end),cPerson(r.driver),'',face(person(r.driver).name))).join(''):row('нет записей','',null,'',icon('history',20),'hb-absent'),list.length);
  }
  function carJournal(c){
    const key=carKey(c),events=S.history.filter(h=>h.keys.includes(key)).slice(0,3);
    const all=()=>go('history',{key});
    const log='<section class="hb-card hb-car-log"><button class="hb-head" '+on(all)+'><h2>'+icon('history',19)+'История</h2>'+arrow()+'</button>'+
      (events.length?events.map(h=>row(historyText(h,key),date(h.day)+' · '+h.time+' · '+esc(h.by),all,'',icon('clock',18))).join(''):row('изменений нет','',all,'',icon('doc',18),'hb-absent'))+'</section>';
    if(c.repair||api.leaseFor(c.id))return log;
    const remove='<button class="hb-row hb-cdelete" '+on(()=>removeCar(c))+'>'+icon('trash',19)+'<span class="hb-name">Удалить из списка</span></button>';
    return '<section class="hb-card hb-cjournal">'+log+remove+'</section>';
  }
  function editor(c,p){
    return card('Машина','<div class="hb-ceditor">'+carFields(c)+pair(btn('Отмена',()=>{p.edit=false;render()},'second'),btn('Сохранить',()=>saveCar(c,p)))+'</div>');
  }
  pages.car=p=>{
    const c=car(p.id);
    if(c?.removed){const archived=api.returnedCard(c);if(archived)return page(esc(c.plate),pane(archived))}
    if(!c||c.removed)return page(c?.plate?esc(c.plate):'Машина',empty('машина удалена из списка','car'));
    const repairs=repairInfo([c]),fuel=kmAll().value?.fuel?.[c.id];
    const items=itemsOf(c.id);
    const mileage='<section class="hb-card hb-auto-mile"><button class="hb-head hb-milehead" '+on(()=>go('mileage',{id:c.id}))+'><h2>'+icon('gauge',19)+'Пробег</h2><span>'+monthName(thisMonth())+'</span>'+arrow()+'</button>'+kmPreview(c)+api.leaseMeter(c)+'</section>';
    const things=card(icon('box',18)+'Вещи',items.length?items.map(i=>row(esc(i.name),i.since?'с '+date(i.since):'',()=>go('item',{id:i.id}),'',icon('box'))).join(''):row('нет','',null,'',icon('box',19),'hb-absent'),items.length);
    const money=card(icon('trend',18)+'Финансы',api.rentListLink(c)+row('Бензин',monthName(thisMonth()),()=>H.open('fuel',{car:c.id}),fuel?num(fuel,'AED'):'',icon('gauge')));
    const names=['Машина','Осмотры','Документы','Ещё'],ids=['main','exams','docs','more'],section=p.section||'main';
    const switcher=seg(names,names[ids.indexOf(section)],v=>{p.section=ids[names.indexOf(v)];p.edit=false;render();const pane=$('.hb-view .hb-pane');if(pane)pane.scrollTop=0});
    const body=p.edit?editor(c,p):section==='exams'?carExamLog(c):section==='docs'?dueCard('car',c.id)+api.contractLink(c)+money:section==='more'?things+previousDrivers(c)+carJournal(c):api.leaseCard(c)+driverCard(c)+mileage+serviceCard(c,repairs);
    const title='<span class="hb-id-auto">'+plateSign(c)+'<span class="hb-auto-model">'+esc(c.model)+'<small>'+esc(c.color)+'</small></span></span>';
    const block='<div class="hb-pane"><div class="hb-rstack hb-dossier hb-dossier-'+(p.edit?'edit':section)+'">'+body+'</div></div>';
    return page(title,(p.edit?'':switcher)+block,{act:p.edit?'':act(icon('edit',18),()=>{p.edit=true;render();const pane=$('.hb-view .hb-pane');if(pane)pane.scrollTop=0})});
  };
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
  function tripHeading(c,run=cGo(c),passive=false){
    const who=person(c.driver),zone=who&&!who.left?who.area:'';
    const plateLabel=plateSign(c);
    return '<'+(passive?'div':'button')+' class="hb-crow hb-trip-heading" '+(passive?'':on(run))+'>'+plateLabel+
    '<span class="hb-main"><strong>'+esc(c.model)+'</strong><span class="hb-trip-sub">'+
    (c.driver?icon('steer',14):'')+'<span'+(!c.driver&&!c.repair?' class="hb-trip-open"':'')+'>'+esc(driverName(c))+'</span>'+(zone?code(zone):'')+
    (c.color?'<span class="hb-paint">'+esc(c.color)+'</span>':'')+'</span></span>'+(passive?'':arrow())+'</'+(passive?'div':'button')+'>';
  }
  function plateSign(c){
    const split=c.plate.match(/^([^ ]{1,2}) +(\d{1,6})$/);
    const number=split?'<b>'+esc(split[1])+'</b> '+esc(split[2]):esc(c.plate);
    return '<span class="hb-cplate hb-license'+(split?'':' hb-license-alt')+'">'+number+'</span>';
  }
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
  pages.mileage=p=>{
    const month=p.month||thisMonth(),now=month===thisMonth(),log=kmAll(month);
    const cars=fleet().filter(c=>!p.id||p.id===c.id);
    const list=now?cars.slice().sort((a,b)=>Number(waiting(b))-Number(waiting(a))):cars.filter(c=>snapshots(c,month).length);
    const recorded=withPhotos(list,month),requests=cars.filter(waiting).length;
    const head=now&&!p.id?'<div class="hb-sum hb-km-sum"><dl>'+[['Машин',cars.length,'gold','car'],['Сняли',log.value?recorded:'—','','camera'],['Ждём',requests,requests?'bad':'','clock']].map(([k,v,t,i])=>'<div><dt>'+icon(i,16)+k+'</dt><dd class="'+(t?'hb-'+t:'')+'">'+fmt(v)+'</dd></div>').join('')+'</dl></div>':'';
    const noCar=freeDrivers().filter(x=>!carOf(x.id));
    const extra=now&&!p.id&&noCar.length?card('Без машины',noCar.map(x=>row(esc(x.name),esc(x.area),cPerson(x.id),'',face(x.name))).join(''),noCar.length):'';
    const single=list.length===1&&!extra;
    const one=single?list[0]:null;
    const heading=single?'<div class="hb-card hb-trip-vehicle">'+tripHeading(one)+'</div>':'';
    const snapHead=single?'<div class="hb-head hb-shot-head"><h2>'+icon('camera',18)+(snapshots(one,month).some(r=>r.exam)?'Показания':'Снимки')+'</h2><span>'+snapshots(one,month).length+'</span></div>':'';
    const blocks=list.map(c=>'<section class="hb-card hb-trip'+(single?' hb-trip-only':'')+'" data-record="trip-'+esc(c.id)+'">'+(single?snapHead:tripHeading(c))+kmPreview(c,month,true,single)+'</section>').join('');
    return page('Пробег',monthStrip(p,month)+head+heading+pane((blocks||(log.value?'<div class="hb-km-empty">'+empty('показаний нет','gauge')+'</div>':log.miss?failed():bones(4)))+extra),{sub:p.id&&!single?esc(car(p.id)?.plate||''):''});
  };
  function repairInfo(cars){
    const current=cars.filter(c=>c.repair);
    const ended=S.repairs.filter(r=>cars.some(c=>c.id===r.car));
    const days=ended.reduce((a,r)=>a+carDays(r.start,r.end),0)+current.reduce((a,c)=>a+carDays(c.repair.start),0);
    return {days,ended,current,count:current.length+ended.length};
  }
  function serviceHeading(c,r,mode='link'){
    const driver=person(c.driver),zone=driver&&!driver.left?driver.area:'';
    const author=r?.by&&!person(r.by)?.left?r.by:'';
    const handed=mode!=='record'&&author&&driver&&!driver.left&&(author===driver.id||author===driver.name);
    const tag=mode==='link'?'button':'div';
    return '<'+tag+' class="hb-trip-heading hb-shop-heading" '+(tag==='button'?on(cGo(c)):'')+'>'+plateSign(c)+
      '<span class="hb-main"><strong>'+esc(c.model)+'</strong><span class="hb-trip-sub">'+
      (mode==='record'?'':(handed?'<span>Сдал</span>':icon(c.driver?'steer':'key',15))+'<span class="hb-shop-driver">'+esc(driverName(c))+'</span>'+(zone?code(zone):''))+
      '<span class="'+(mode==='record'?'':'hb-paint')+'">'+esc(c.color)+'</span></span></span>'+(tag==='button'?arrow():'')+'</'+tag+'>'+
      (author&&!handed?'<div class="hb-shop-who">'+icon('user',16)+'Сдал <strong>'+esc(author)+'</strong></div>':'')
  }
  function serviceVisual(c,r){
    const d=carDays(r.start);
    return '<div class="hb-shop-scene"><div class="hb-shop-duration"><span>В ремонте</span>'+
      (d?num(d,plural(d,'день','дня','дней'),'bad'):'<strong>Сегодня</strong>')+
      '<small>с '+date(r.start)+'</small></div>'+serviceLift(c)+'</div>'
  }
  function serviceText(t,n,k='repair'){
    return '<div class="hb-shop-story">'+icon(k,18)+'<div><span>'+esc(t)+'</span><strong>'+esc(n||'—')+'</strong></div></div>'
  }
  function serviceDistance(t,n){
    return '<div class="hb-shop-reading">'+icon('gauge',18)+'<span>'+t+'</span>'+(n==null?'—':num(n,'км'))+'</div>'
  }
  function currentRepair(c,form=false){
    const r=c.repair;
    return '<section class="hb-card hb-shop-job'+(form?' hb-repair-vehicle':'')+'">'+serviceHeading(c,r,form?'form':'link')+
      serviceVisual(c,r)+serviceText('Что с машиной',r.note)+serviceDistance('Пробег при сдаче',r.km)+
      (form?'':'<div class="hb-shop-cta">'+btn(icon('check',19)+'Забрали из ремонта',()=>go('repairOut',{id:c.id}))+'</div>')+'</section>'
  }
  function repairPeriod(r){
    const d=carDays(r.start,r.end);
    return (d?(r.start.slice(0,7)===r.end.slice(0,7)?date(r.start).split(' ')[0]:date(r.start))+'–':'')+date(r.end)
  }
  const shopDelta=r=>r.delta==null?'':num('+'+fmt(r.delta),'км','gold');
  function pastRepair(c,r){
    const period='<div class="hb-shop-period">'+icon('calendar',18)+'<span>'+esc(repairPeriod(r))+'</span><b>'+spellDays(carDays(r.start,r.end))+'</b></div>';
    const dates=serviceHeading(c,r,'record')+period;
    const desc=(r.problem?serviceText('Что с машиной',r.problem,'inspect'):'')+serviceText('Что чинили',r.note||'Работы не указаны');
    const meter=(r.km!=null?serviceDistance('Пробег при сдаче',r.km):'')+(r.kmOut!=null?serviceDistance('Пробег при выдаче',r.kmOut):'');
    const result='<div class="hb-shop-reading hb-shop-result">'+icon('gauge',19)+'<span>В сервисе</span>'+(shopDelta(r)||'—')+'</div>';
    const showCar=()=>{
      cur().p.pastJob={id:r.id,offset:layer.querySelector('.hb-body').scrollTop};
      go('car',{id:c.id})
    };
    const layer=sheet('Ремонт','<section class="hb-card hb-shop-details">'+dates+desc+meter+result+'</section>',btn(icon('car',19)+'Машина',showCar));
    layer.querySelector('.hb-sheet').classList.add('hb-shop-sheet');return layer
  }
  function closedRepair(r){
    const c=car(r.car);
    return '<button class="hb-crepair hb-shop-entry" '+on(()=>pastRepair(c,r))+'><span class="hb-shop-period">'+plateSign(c)+
      '<span>'+esc(repairPeriod(r))+'</span><b>'+spellDays(carDays(r.start,r.end))+'</b></span>'+
      '<span class="hb-shop-completed"><strong>'+(r.note?esc(r.note):'<span class="hb-shop-unspecified">Работы не указаны</span>')+'</strong>'+shopDelta(r)+'</span>'+arrow()+'</button>';
  }
  function serviceTotals(current,count,days){
    const metrics=[['В ремонте',current,current?'bad':'','repair'],['Ремонтов',count,'','history'],['Дней простоя',days,'gold','clock']];
    return '<div class="hb-sum hb-km-sum hb-shop-sum"><dl>'+metrics.map(([k,v,t,i])=>'<div><dt>'+icon(i,16)+k+'</dt><dd class="'+(t?'hb-'+t:'')+'">'+fmt(v)+'</dd></div>').join('')+'</dl></div>'
  }
  function chooseRepair(saved={}){
    const cars=fleet().filter(c=>!c.repair);
    const parent=cur().p;
    const searchable=c=>[c.plate,c.model,driverLabel(c),c.color].map(searchKey);
    const index=cars.map(searchable);
    let active=saved.filter||0;
    const options=['Все','С водителем','Свободны'];
    const pick=c=>{
      if(!car(c.id)||c.removed||c.repair)return flash('Состояние изменилось');
      parent.pickService={filter:active,query:query.value,offset:list.scrollTop};
      go('repairIn',{id:c.id,fromPicker:true})
    };
    const tabs='<div class="hb-pick-status">'+options.map((t,i)=>'<button aria-pressed="'+(i===active)+'" '+on(()=>setTab(i))+'><span>'+t+'</span> <b></b></button>').join('')+'</div>';
    const search='<div class="hb-search">'+icon('search',19)+'<input type="search" aria-label="Поиск машины" placeholder="Номер, модель, водитель" autocomplete="off" spellcheck="false" value="'+esc(saved.query||'')+'"><button aria-label="Очистить" hidden '+on(()=>{query.value='';filter();query.focus()})+'>'+icon('x',17)+'</button></div>';
    const content='<div class="hb-choose-autos">'+cars.map(c=>tripHeading(c,()=>pick(c))).join('')+'<div class="hb-pick-no-cars" aria-live="polite" hidden>'+icon('search',26)+'<span>Машин не найдено</span></div></div>';
    const layer=sheet('Какую машину сдаём',search+tabs+content);
    const panel=layer.querySelector('.hb-sheet');
    panel.classList.add('hb-car-picker');
    const query=panel.querySelector('input'),clear=panel.querySelector('.hb-search button');
    const list=panel.querySelector('.hb-choose-autos'),rows=[...list.querySelectorAll('.hb-trip-heading')],buttons=[...panel.querySelectorAll('.hb-pick-status button')];
    function filter(offset=0,animate=true){
      const before=panel.getBoundingClientRect().top;
      const token=searchKey(query.value),counts=[0,0,0];
      clear.hidden=!query.value;
      rows.forEach((row,i)=>{
        const matches=!token||index[i].some(word=>word.includes(token)),group=cars[i].driver?1:2;
        if(matches){counts[0]++;counts[group]++}
        row.hidden=!(matches&&(!active||active===group));
      });
      list.querySelector('.hb-pick-no-cars').hidden=!!counts[active];
      buttons.forEach((button,i)=>{
        button.setAttribute('aria-pressed',String(i===active));
        button.querySelector('b').textContent=counts[i];
      });
      list.scrollTop=offset;
      if(animate&&!reduceMotion()){
        const delta=(before-panel.getBoundingClientRect().top)/scale;
        if(Math.abs(delta)>1){
          panel.animate([{transform:'translateY('+delta+'px)'},{transform:'translateY(0px)'}],{duration:225,easing:glide});
        }
      }
    }
    function setTab(i){
      if(i===active)return;
      const direction=i>active?1:-1;active=i;filter();
      reveal(list,0,220,0,direction*11)
    }
    filter(saved.offset||0,false);
    query.addEventListener('input',()=>filter());
    query.addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();query.blur();if(rows.filter(row=>!row.hidden).length===1)rows.find(row=>!row.hidden).click()}});
    if(!saved.offset)cascade(rows.filter(row=>!row.hidden).slice(0,7),8,70,30);
  }
  pages.repairs=p=>{
    const cars=fleet().filter(c=>!p.id||p.id===c.id);
    const {days,ended,current,count}=repairInfo(cars);
    const top=serviceTotals(current.length,count,days);
    const emptyCar=p.id&&cars[0]?cars[0]:null;
    const vacant=current.length?'':'<section class="hb-card hb-shop-empty">'+(emptyCar?tripHeading(emptyCar):'')+'<div class="hb-shop-clear">'+(ended.length<3&&emptyCar?autoDrawing(emptyCar):'')+'<span>'+icon('check',21)+(emptyCar?(ended.length?'Ремонт завершён':'ремонтов нет'):'машин в ремонте нет')+'</span></div></section>';
    const now=current.length?current.map(c=>currentRepair(c)).join(''):vacant;
    const history=ended.length?'<section class="hb-card hb-shop-history"><div class="hb-head"><h2>'+icon('history',18)+'История</h2>'+num(ended.length)+'</div>'+ended.map(closedRepair).join('')+'</section>':'';
    if(p.pastJob){
      const {id,offset}=p.pastJob,entry=ended.find(r=>r.id===id);delete p.pastJob;
      if(entry)after(()=>{pastRepair(car(entry.car),entry).querySelector('.hb-body').scrollTop=offset})
    }
    if(p.pickService){const saved=p.pickService;delete p.pickService;after(()=>chooseRepair(saved))}
    const fn=p.id?()=>go('repairIn',{id:p.id}):()=>chooseRepair();
    return page('Ремонт',top+pane(now+history),{sub:p.id?esc(car(p.id)?.plate||''):'',act:cars.some(c=>!c.repair)?btn(icon('plus',17)+'Сдать в ремонт',fn,'small shop-add'+(current.length?' second':'')):''});
  };
  function repairPage(p,out){
    const c=car(p.id),r=c?.repair;
    const title=out?'Забрали из ремонта':'Сдать в ремонт';
    if(!c||c.removed||out!==!!r)return page('Ремонт',empty('состояние изменилось','repair'));
    const low=Math.max(examMinKm(c),out?r.km||0:0);
    const label=out?'Что чинили':'Что с машиной';
    const value=p.note??'';
    const data=out?currentRepair(c,true):'<section class="hb-card hb-repair-vehicle hb-shop-intake">'+serviceHeading(c,null,'form')+'<div class="hb-shop-scene">'+serviceLift(c)+'</div>'+serviceDistance('Последнее показание',c.km)+'</section>';
    const update=e=>{
      p.km=e.target.value;
      const v=kmClean(p.km),n=Number(v),bad=!!v&&!/^\d{1,7}$/.test(v),less=!bad&&!!v&&n<low&&v.length>=String(low).length;
      e.target.setAttribute('aria-invalid',String(bad));
      const mark=$('.hb-shop-delta');
      mark.classList.toggle('hb-bad',bad||less);
      mark.textContent=bad?'До 7 цифр':less?'Меньше прошлого · '+kmText(low):out&&v&&r.km!=null&&n>=r.km?'+'+kmText(n-r.km):'';
    };
    const fields='<div class="hb-cfields hb-crepair-fields"><label class="hb-field"><span>'+icon('repair',17)+label+'</span><textarea id="hb-fault" rows="3" maxlength="120" '+on(e=>{p.note=e.target.value;if(p.note.trim())e.target.removeAttribute('aria-invalid')},'input')+'>'+esc(value)+'</textarea></label>'+
      '<label class="hb-field"><span>'+icon('gauge',18)+'Пробег при '+(out?'выдаче':'сдаче')+'<small aria-live="polite" class="hb-shop-delta"></small></span><span class="hb-shop-num"><input type="text" inputmode="numeric" id="hb-service-km" maxlength="7" value="'+esc(p.km||'')+'" '+on(update,'input')+'><i>км</i></span></label></div>';
    const save=(sure=false)=>{
      const noteEl=$('#hb-fault'),kmEl=$('#hb-service-km'),note=noteEl.value.trim(),v=kmClean(kmEl.value);
      noteEl.setAttribute('aria-invalid',String(!out&&!note));
      if(!out&&!note){noteEl.focus();return}
      if(v&&!/^\d{1,7}$/.test(v)){kmEl.setAttribute('aria-invalid','true');kmEl.focus();return flash('Проверьте пробег')}
      write(out?'car.repair_out':'car.repair_in',{id:c.id,note,km:v===''?null:Number(v),sure:sure===true},{pop:1,pairs:true,
        before:()=>{if(p.fromPicker&&stack.at(-2)?.route==='repairs')delete stack.at(-2).p.pickService},
        refused:d=>askKm(d,()=>save(true),()=>kmEl.focus())});
    };
    return page(title,pane(data+'<section class="hb-card hb-service-form">'+fields+'</section>'),{sub:date(TODAY),foot:btn(icon(out?'check':'autoBid',19)+title,save)});
  }
  pages.repairIn=p=>repairPage(p,false);
  pages.repairOut=p=>repairPage(p,true);
}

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
      if(!values.name||S.rents.some(r=>r.id!==orig?.id&&r.name.toLowerCase()===values.name.toLowerCase())){if(values.name)flash('Такой рентакар уже есть');return mark(get('co-name'))}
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
let tabStacks={};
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
// Открыто окно, набирают или правят прямо на странице — подождём, пока закончат.
function quiet(first){
 if(!shown||!stack.length)return;
 if(modalStack.length||saving||typing()||cur().p.edit){later=true;return}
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
 used=new Set();drawn=S.ver;delete r.p.loading;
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
 return text.replace(new RegExp('(^|[^\\p{L}\\p{N}])'+name.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')+'(?![\\p{L}\\p{N}])','gu'),'$1Уехавший')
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
return made=API;
}};
})();
