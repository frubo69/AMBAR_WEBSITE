import {mountCountdown} from './countdown.mjs';
import {icon,logo,prizes,sparkle,ambar} from './pixels.mjs';
import {RULES} from './core.mjs';
import {playFinish} from './art.mjs';
import {milestones,stageFor} from './scenes.mjs';
import {createRunner} from './runner.mjs';

const esc=x=>String(x??'').replace(/[&<>"']/g,a=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[a]));
const fmt=v=>v==null?'—':String(v).replace(/\B(?=(\d{3})+(?!\d))/g,'\u202f');
const read=(k,d=null)=>{try{return localStorage.getItem(k)??d}catch{return d}};
const write=(k,v)=>{try{localStorage.setItem(k,v)}catch{}};
export function mountGame(host,bridge){
 const lang=bridge.lang==='en'?'en':'ru',t=(ru,en)=>lang==='en'?en:ru;
 const rank=v=>v==null?'—':t('№ ','#')+fmt(v), nick=()=>me.nick||t('Вы','You');
 const reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const root=document.createElement('div');root.className='dr-root';root.lang=lang;host.appendChild(root);
 const $=sel=>root.querySelector(sel), $$=sel=>root.querySelectorAll(sel);
 const stateKey='ambar_dr_'+(bridge.storageKey||'cup')+'_';
 const storeKey=key=>stateKey+(me.storageKey||'')+'_'+(tour?.id||'practice')+'_'+key;
 const events=new AbortController(), listen=(el,k,cb,opts={})=>el?.addEventListener(k,cb,{...opts,signal:events.signal});
 const timers=new Set(),tasks=new Set();let stopped=false,stage='',version=0,runId=0,unsubscribe;
 const later=(f,ms)=>{let v=version;const task=setTimeout(()=>{timers.delete(task);if(!stopped&&version===v)f()},ms);timers.add(task);return task};
 const motion=(ms,fn)=>{let at=performance.now(),v=version,token;function frame(now){tasks.delete(token);if(stopped||v!==version)return;let x=reduce?1:Math.max(0,Math.min(1,(now-at)/ms));fn(x);if(x<1){token=requestAnimationFrame(frame);tasks.add(token)}}frame(at)};
 let muted=read('ambar_dr_muted',read('ambar_game_muted','0'));muted=muted==='true'||muted==='1';
 let me={},tour,top=[],result,lastView='lobby',riding,paused=false,pending=false,working=false,skipMotion;
 let loaded=false,offline=false,loading=false,lastLoad=0,invalidated=false,prevPlace,seenEntry=false,practice=Number(read('ambar_dr_best',read('ambar_game_best','0')))||0;
 const buzz=key=>{try{bridge.haptic?.[key]?.()}catch{}};
 const ib=(a,ic,label,c='')=>`<button type="button" class="dr-icon ${c}" data-act="${a}" aria-label="${esc(label)}">${icon(ic)}</button>`;
 const btn=(a,ic,label,primary=false)=>`<button type="button" class="dr-btn ${primary?'dr-main':''}" data-act="${a}">${ic?icon(ic,19):''}${label}</button>`;
 const sound=()=>ib('sound',muted?'mute':'sound',muted?t('Включить звук','Unmute'):t('Выключить звук','Mute'));
 const bar=(name='',action=sound())=>`<div class="dr-bar">${ib('back','back',t('Назад','Back'))}<div class="dr-barname">${name||`<span class="dr-brand">${ambar}</span>`}</div>${action}</div>`;
 const pair=(first,second)=>`<div class="dr-pair">${first}${second}</div>`;
 const boardBtn=()=>btn('board','board',t('Таблица','Standings'));

 const now=()=>bridge.now?.()??Date.now();
 const due=()=>!!tour?.endsAt&&now()>=tour.endsAt;
 const isOpen=()=>tour?.status==='live'&&!due();
 const canPlay=()=>isOpen()&&me.eligible!==false;
 const finalDay=()=>!!tour?.endsAt&&me.attempts?.resetAt>=tour.endsAt;
 const cutoffLabel=()=>{
   if(!tour?.endsAt)return '';
   const part=new Intl.DateTimeFormat(t('ru-RU','en-GB'),{timeZone:'Asia/Dubai',day:'numeric',month:'long',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).formatToParts(tour.endsAt);
   const value=k=>part.find(p=>p.type===k)?.value;
   return `${value('day')} ${value('month')} · ${value('hour')}:${value('minute')}`
 };
 const timeHint=()=>{
   const seconds=Math.max(0,Math.ceil((tour.endsAt-now())/1000));
   if(seconds>=3600){
     const short=new Intl.DateTimeFormat(t('ru-RU','en-GB'),{timeZone:'Asia/Dubai',day:'numeric',month:'short'}).format(tour.endsAt);
     return t('До ','Until ')+short+', '+cutoffLabel().split(' · ')[1]+t(' по Дубаю',' Dubai')
   }
   const clock=String(Math.floor(seconds/60)).padStart(2,'0')+':'+String(seconds%60).padStart(2,'0');
   return t('До итогов ','Results in ')+clock
 };
 let alarm,requestMode='',endedRide=false;
 function scheduleClose(){
    clearTimeout(alarm);
    if(stopped||!tour?.endsAt||tour.status!=='live')return;
    const span=tour.endsAt-now();
    if(span<=0)return;
    alarm=setTimeout(()=>{if(!due())scheduleClose();else if(!document.hidden)checkClose()},Math.min(2147483647,Math.ceil(span)))
 }
 function closing(){
    if(stage==='closing')return;
    endedRide=!!riding?.counted||stage==='sending'||endedRide;
    paused=false;riding=null;runId++;
    set('closing',`<section class="dr-page dr-gala">${bar()}
      <div class="dr-center dr-verifying">${prizes[0]}
      <h2>${t('Турнир завершён','Tournament closed')}</h2>
      <span class="dr-status" role="status">${t('Проверяем результаты…','Verifying scores…')}</span>
      ${endedRide?`<small>${t('Приём заездов завершён. Учитываем лучший результат, принятый до закрытия.','Entries closed. Your best score recorded before closing counts.')}</small>`:''}
      <button data-act="update" class="dr-checkagain">${icon('reload',16)} ${t('Обновить','Refresh')}</button></div>
      ${freeBtn()}</section>`)
 }
 function checkClose(){
   if(stopped||!tour?.endsAt||tour.status==='ended'||(!due()&&tour.status!=='counting'))return false;
   if((riding&&!riding.counted)||requestMode==='practice'||(stage==='result'&&result?.practice))return false;
   if(stage!=='closing'){closing();invalidated=true;refresh()}
   return true
 }
 const outOfRuns=()=>canPlay()&&me.attempts?.remaining===0;
 // Попытки кончились — друга зовут прямо отсюда: ссылку и текст собирает магазин (shareInvite).
 const inviteBtn=()=>outOfRuns()&&bridge.invite?btn('invite','users',t('Пригласить друга · +5 попыток','Invite a friend · +5 runs'),true):'';
 const freeBtn=(again=false)=>btn('play','play',again?t('Ещё раз','Retry'):t('Просто играть','Free play'),!canPlay()||outOfRuns()&&!bridge.invite);
 const runsWord=n=>t(n%10===1&&n%100!==11?'попытка':n%10>=2&&n%10<=4&&(n%100<10||n%100>=20)?'попытки':'попыток',n===1?'run':'runs');
 const cupBtn=(again=false)=>{
   const q=me.attempts;
   if(outOfRuns())return btn('quota','clock',`<span class="dr-btnnote">${t('В турнир','Tournament')}<small>${finalDay()?t('Попытки исчерпаны','No runs left'):t('С 00:00 по Дубаю','Midnight in Dubai')}</small></span>`);
   if(!canPlay())return btn('ranked','lock',t('В турнир','Tournament'));
   const title=again?t('Ещё раз','Retry'):t('В турнир','Tournament');
   const hint=!q?'':q.remaining===1?t('Осталась 1 попытка','Last run today'):q.bonus?t(`Ещё ${q.remaining} ${runsWord(q.remaining)}`,`${q.remaining} runs left`):
     t(`Осталось ${q.remaining} из ${q.limit}`,`${q.remaining} of ${q.limit} left`);
   return btn('ranked','cup',hint?`<span class="dr-btnnote">${title}<small>${hint}</small></span>`:title,true)
 };
 const modeBtns=()=>inviteBtn()+pair(freeBtn(),isOpen()?cupBtn():tour?boardBtn():btn('rules','info',t('Как играть','How to play')));
 const cupName=()=>tour&&/^Dom Pérignon$/iu.test(prizeTitle(1))?t('В погоне за Дон Периньон','Chasing Dom Pérignon'):t('Новогодний кубок','New Year Cup');
 const vehicleName=i=>t(['Велосипед','Мопед','Спортбайк','Болид'][i],['Bicycle','Moped','Sportbike','Race car'][i]);
 const oldBest=()=>tour?me.best:Math.max(me.best||0,practice)||null;
 root.innerHTML='<div class="dr-world"><canvas aria-hidden="true"></canvas></div><div class="dr-view"></div><div class="dr-modal"></div>';
 const view=$('.dr-view'),world=$('.dr-world'),modal=$('.dr-modal'),canvas=$('canvas');
 const runner=createRunner(canvas,{muted,onScore:scoreUpdate,onFinish:finish,onPause:()=>pause(true),
   onEvent:(name,step)=>{if(name==='upgrade'){buzz('success');flash(vehicleName(step))}else if(name==='crash'){stage='crash';buzz('error')}else if(['jump','double','coin'].includes(name))buzz('light')},getCoinTarget:()=>$('.dr-coins')});
 function layout(){
   const rect=root.getBoundingClientRect(),v=window.visualViewport;
   if(modal.firstChild&&v){modal.style.height=Math.max(140,Math.min(rect.height,v.height+v.offsetTop-rect.top))+'px';modal.style.paddingTop=Math.max(0,v.offsetTop-rect.top)+'px'}
 }
 listen(window.visualViewport,'resize',layout);listen(window.visualViewport,'scroll',layout);
 const follow=el=>{if(!el)return;const b=el.getBoundingClientRect(),r=root.getBoundingClientRect();Object.assign(world.style,{left:b.left-r.left+'px',top:b.top-r.top+'px',width:b.width+'px',height:b.height+'px'})};
 let finishAnimation,lobbyClock;
 const sceneResize=new ResizeObserver(entries=>{if(stage==='lobby'){if(entries.some(({target})=>target.classList.contains('dr-home')))adapt();follow($('.dr-scene'))}else if(stage==='board')virtual();else if(['result','ceremony'].includes(stage))finishAnimation?.resize()});
 const ro=new ResizeObserver(()=>{adapt();if(stage==='board')virtual();if(stage==='lobby')follow($('.dr-scene'));layout()});ro.observe(root);
 function adapt(){
   const v=getComputedStyle(view.querySelector('.dr-home,.dr-page')||view);
   let h=root.clientHeight-(parseFloat(v.paddingTop)||0)-(parseFloat(v.paddingBottom)||0);
   root.style.setProperty('--dr-room',h+'px');
   root.classList.toggle('dr-clock-trim',h<760);
   root.classList.toggle('dr-clock-low',h<635);
   root.classList.toggle('dr-clock-tight',h<551);
   root.classList.toggle('dr-short',h<610);
   root.classList.toggle('dr-gala-small',h<715);
   root.classList.toggle('dr-tiny',h<510);
 }
 function set(next,html,scene=false){
   version++;sceneResize.disconnect();finishAnimation?.destroy();finishAnimation=null;lobbyClock?.destroy();lobbyClock=null;skipMotion=null;stage=next;root.dataset.screen=next;
   if(!scene)runner.stop();
   world.hidden=!scene;view.innerHTML=html;adapt();modal.replaceChildren();view.inert=false;
   for(const n of $$('.dr-in'))n.style.animationDelay=reduce?'0ms':(n.dataset.delay||0)+'ms'
 }
 function animateNum(el,a,b,d=480,show=fmt){
   if(!el||!Number.isFinite(a)||!Number.isFinite(b))return;
   motion(d,x=>{if(el.isConnected)el.textContent=show(Math.round(a+(b-a)*(1-(1-x)**3)))})
 }
 function tick(){
   if(stopped||document.hidden)return;
   if(checkClose()){
     if(!loading&&!pending&&(invalidated||Date.now()-lastLoad>(offline?4800:2200)))refresh();
     return
   }
   if(stage==='ride'&&isOpen()&&tour.endsAt&&tour.endsAt-now()<=60000){
     const target=$('.dr-deadline');if(target)target.textContent=timeHint()
   }
   if(needFlush&&Date.now()>retryAt&&loaded&&!['ride','crash','sending'].includes(stage))retryQueue();
   const elapsed=Date.now()-lastLoad;
   const resetDue=canPlay()&&me.attempts?.resetAt<=now()&&(!offline||elapsed>5000);
   const retryGift=stage==='ceremony'&&me.prize&&['pending','review','unavailable'].includes(cartState());
   if(!pending&&!modal.firstChild&&['lobby','board','rules','access','result','ceremony','closing'].includes(stage)&&
      (invalidated||resetDue||elapsed>(retryGift||tour?.status==='counting'?8000:30000)))refresh()
 }

 function statusBar(){
   if(!tour)return '';
   const n=tour.players,word=n%10===1&&n%100!==11?'игрок':n%10>=2&&n%10<=4&&(n%100<10||n%100>=20)?'игрока':'игроков';
   const label=tour.status==='ended'?t('Итоги кубка','Results'):tour.status==='counting'?t('Проверяем итоги','Under review'):tour.status==='before'?t('Скоро старт','Coming soon'):tour.endsAt?(tour.endsAt-now()<3600000?t('До итогов · ','Results at ')+cutoffLabel().split(' · ')[1]+t(' по Дубаю',' Dubai'):timeHint()):t('Турнир идёт','Cup is live');
   return `<div class="dr-strip"><span class="dr-dot"></span><span class="dr-status">${label}</span><i></i>${icon('users',16)}<span>${fmt(n)} ${t(word,n===1?'player':'players')}</span></div>`
 }
 const prizeTitle=i=>tour?.prizes?.find(p=>p.from<=i&&p.to>=i)?.title||t('Приз','Prize');
 const prizeArt=i=>prizes[i===1&& !/^Dom Pérignon$/iu.test(prizeTitle(1))?0:i];
 const shortPrize=i=>{let full=prizeTitle(i),m=full.match(/(?:до|up to)\s*(\d+)\s*AED/iu);return m?t('до ','up to ')+m[1]+' AED':full};
 function podium(){
   return `<div class="dr-podium">${[2,1,3].map(i=>{
     let p=top.find(v=>v.place===i);
     return `<div class="dr-winner dr-n${i} ${p?.me?'dr-you':''}" data-place="${i}">
       <div class="dr-gem">${prizeArt(i)}</div><div class="dr-worth" title="${esc(prizeTitle(i))}">${esc(shortPrize(i))}</div>
       <div class="dr-stand"><span>${i}</span></div><div class="dr-player" title="${esc(p?.nick)}">${p?esc(p.nick):tour.status==='ended'?'—':t('Свободно','Open')}</div>
       <strong>${p?fmt(p.score):'—'}</strong></div>`
   }).join('')}</div>`
 }
 function gapText(person=me,rows=top){
   if(person.place===1){const r=rows.find(v=>v.place===2);return r?t('Отрыв ','Lead ')+fmt(Math.max(0,person.best-r.score)):t('Вы лидируете','You lead')}
   if(person.next&&person.best!=null)return t('До ','To ')+rank(person.next.place)+' · +'+fmt(Math.max(1,person.next.score-person.best+1));
   return t('Первый заезд','First run')
 }
 const podiumGoal=()=>{
   // A tied score leaves the incumbent ahead. Never advertise an old threshold as a guaranteed win.
   const third=top.find(row=>row.place===3);
   if(!me.place||me.place<=3||me.best==null||!third||third.me||third.score<me.best)return null;
   return third.score+1
 };
 function refillTarget(){
   const needed=podiumGoal();
   if(needed!=null){
     const suffix=needed%10===1&&needed%100!==11?'очко':needed%10>=2&&needed%10<=4&&(needed%100<10||needed%100>=20)?'очка':'очков';
     return t(`Сейчас для топ-3 нужно ${fmt(needed)} ${suffix}`,`Top 3 now takes ${fmt(needed)} points`)
   }
   return me.place&&me.place<=3?t('Вы в призовой тройке','You are in the top three'):t('Все попытки использованы','All ranked attempts used')
 }
 const rankCard=()=>{
   const target=outOfRuns()?podiumGoal():null;
   if(me.eligible===false&&isOpen())return `<button class="dr-stat dr-lock" data-act="access"><span class="dr-key">${icon('lock',20)}</span><span>${t('Открыть турнир','Unlock the cup')}<b>${tour.minOrder?t('Заказ от ','Order from ')+fmt(tour.minOrder)+' AED':t('Условия участия','Entry requirements')}</b></span>${icon('next',16)}</button>`;
   if(outOfRuns()&&!me.place)return `<button class="dr-stat dr-lock" data-act="quota"><span class="dr-key">${icon('clock',21)}</span><span>${t('Все попытки использованы','All attempts used')}<b>${finalDay()?t('Ожидаем итоги','Awaiting results'):t('Обновление в 00:00 по Дубаю','Resets at midnight in Dubai')}</b></span>${icon('next',16)}</button>`;
   if(canPlay()&&!me.place)return `<button class="dr-stat dr-lock" data-act="board"><span class="dr-key">${icon('check',21)}</span><span>${t('Турнир открыт','Tournament unlocked')}<b>${t('Установите рекорд','Set your best score')}</b></span>${icon('next',16)}</button>`;
   if(!tour||tour.status==='before')return `<div class="dr-stat dr-solo">${icon('medal',26)}${t('Личный рекорд','Personal best')}<b>${fmt(Math.max(practice,me.practiceBest||0,oldBest()||0))}</b></div>`;
   return `<button type="button" class="dr-stat" data-act="me">
      <span>${t('Ваше место','Your rank')}<b data-rank>${rank(me.place)}</b></span>
      <span>${t('Рекорд','Best')}<b>${fmt(oldBest())}</b></span>
      <em>${tour.status==='ended'?t('Итоги','Results'):target!=null?t('До топ-3','To top 3')+' · +'+fmt(target-me.best):me.place?gapText():t('Без заездов','No runs')} ${icon('next',14)}</em></button>`
 };
 function lobby(quiet=false){
   if(stopped)return;
   if(tour?.status==='ended'){ceremony();return}
   if(tour?.endsAt&&(due()||tour.status==='counting')){closing();invalidated=true;refresh();return}
   const timed=isOpen()&&!!tour.endsAt;
   const html=`<section class="dr-home ${!tour?'dr-free':timed?'dr-timed':''}">
   ${bar()}<div class="dr-title">${logo}<div>${sparkle} ${tour?cupName():t('Свободный заезд','Free ride')} ${sparkle}</div></div>
   ${timed?'<div class="dr-clockslot"></div>':''}
   <div class="dr-scene"></div>
   <div class="dr-lower ${quiet?'':'dr-in'}">
     ${statusBar()}
     ${tour?`<div class="dr-hall"><div class="dr-halltop"><button data-act="board">${icon('cup',18)}<strong>${t('Таблица лидеров','Leaderboard')}</strong>${icon('next',14)}</button><button data-act="rules"><span>${t('Правила','Rules')} ${icon('info',14)}</span></button></div><button class="dr-toplink" data-act="board" aria-label="${t('Открыть таблицу','Standings')}">${podium()}</button></div>`:`<div class="dr-freetip">${icon('hand')} ${t('Касание — прыжок, второе — сальто','Tap to jump, tap again to flip')}</div>`}
     ${rankCard()}
     ${modeBtns()}
   </div></section>`;
   if(quiet&&stage==='lobby'&&$('.dr-home')&&!modal.firstChild&&!!lobbyClock===timed){
      lobbyClock?.update(tour.endsAt);
      const temp=document.createElement('div');temp.innerHTML=html;
      const lower=$('.dr-lower'),fresh=temp.querySelector('.dr-lower');
      if(lower.innerHTML!==fresh.innerHTML)lower.replaceChildren(...fresh.childNodes);follow($('.dr-scene'));return
   }
   set('lobby',html,true);
   if(timed)lobbyClock=mountCountdown($('.dr-clockslot'),{endsAt:tour.endsAt,now,lang});
   sceneResize.observe($('.dr-home'));sceneResize.observe($('.dr-scene'));follow($('.dr-scene'));runner.idle();tick();
   if(!seenEntry&&me.place){animateNum($('[data-rank]'),prevPlace||me.place,me.place,540,rank);seenEntry=true}
 }
 function prizeStrip(){
   return `<div class="dr-podium dr-block dr-promo-prizes">${[2,1,3].map(i=>{
     const name=prizeTitle(i),short=shortPrize(i),place=t(i+' место',['','1st place','2nd place','3rd place'][i]);
     return `<div class="dr-winner dr-n${i}" role="group" aria-label="${esc(place+' · '+name)}">
       <div class="dr-gem" aria-hidden="true">${prizeArt(i)}</div>
       <div class="dr-stand"><span>${i}</span></div>
       <div class="dr-worth">${esc(short)}</div>
       <small>${short===name?i===1?t('Главный приз','Grand prize'):place:t('Секретный приз','Mystery prize')}</small></div>`
   }).join('')}</div>`
 }
 function quotaMeter(){
   const count=me.attempts,limit=count?.limit;
   if(!limit)return '';
   const extra=count.bonus||0;                       // за друзей: входят в remaining, тратятся после дневных
   const active=isOpen()&&(canPlay()||count.remaining-extra<limit),left=active?count.remaining-extra:limit;
   const title=active?t('Попыток на сегодня','Ranked runs left today'):t('Попытки в турнире','Ranked runs');
   const value=!active?`${limit} <small>${t('в день','per day')}</small>`:extra?count.remaining:`${left} <small>${t('из','of')} ${limit}</small>`;
   const gift=active&&extra?`<b>${t(`Из них ${extra} за друзей.`,`${extra} of them from friends.`)}</b> `:'';
   return `<div class="dr-ticket${outOfRuns()?' dr-spent':''}">
      <div class="dr-tickethead">${icon('flag',18)}<b>${title}</b><strong>${value}</strong></div>
      <div class="dr-punch" aria-hidden="true">${Array.from({length:limit+(active?Math.min(extra,30):0)},(_,i)=>`<i class="${i<left||i>=limit?'dr-lit':''}${i>=limit?' dr-pal':''}" style="--step:${i}"></i>`).join('')}</div>
      <p>${gift}${finalDay()?t('Сегодня последний день. В зачёт идут только результаты, принятые до закрытия.','Final day. Only scores recorded before closing count.'):outOfRuns()?t('Все попытки использованы. В 00:00 по Дубаю снова '+limit+'. Ваш рекорд сохраняется.','All runs used. You get '+limit+' more at midnight in Dubai. Your best score stays.'):t('Один старт в турнире — одна попытка. В 00:00 по Дубаю снова '+limit+'. Остаток дневных не копится.','Each ranked start uses one attempt. You get '+limit+' at midnight in Dubai. Unused daily attempts expire.')}</p>
   </div>`
 }
 function ruleRows(){
   const min=fmt(tour.minOrder)+' AED',active=canPlay();
   const entry=tour.minOrder?t('Один заказ от ','One order of ')+min+t('',' or more'):t('Участие без заказа','No order needed');
   const unlock=tour.minOrder?t('Считаем товары после скидок, без чаевых и подарков. Когда магазин примет заказ, играйте до конца турнира, даже после доставки.','Only items after discounts count, excluding tips and gifts. Play from store approval until the cup closes, even after delivery.'):t('Участвовать может каждый приглашённый игрок.','Anyone with an invitation can compete.');
   const row=(ic,title,body)=>`<div class="dr-condition">${icon(ic,19)}<div><b>${title}</b><p>${body}</p></div></div>`;
   const state={before:t('Турнир ещё не начался','The cup has not started'),counting:t('Приём заездов закрыт','Entries have closed'),ended:t('Турнир завершён','Cup finished')}[tour.status];
   return `<div class="dr-block dr-conditions">
    ${state?row('flag',state,tour.status==='counting'?t('Проверяем результаты.','Results are being verified.'):tour.status==='ended'?t('Итоги зафиксированы. Свободная игра остаётся доступной.','Standings are final. Free play remains available.'):t('Пока можно тренироваться без ограничений.','Enjoy unlimited practice in the meantime.')):''}
    ${tour.endsAt?row('clock',cutoffLabel()+t(' по Дубаю',' Dubai time'),t('В это время зачётные заезды останавливаются. Учитываем результаты, принятые до закрытия.','Ranked runs stop then. Only scores recorded before closing count.')):''}
    ${['live','before'].includes(tour.status)?row(active?'check':'lock',entry,unlock):''}
    ${['live','before'].includes(tour.status)?quotaMeter()+row('users',t('+5 попыток за друга','+5 runs for a friend'),t('За каждого, кто впервые придёт в бот по вашей ссылке и откроет приложение. В полночь они не сгорают и тратятся после дневных.','For everyone new who joins the bot with your link and opens the app. They do not expire at midnight and are used after your daily runs.')):''}
    ${row('cup',t('Побеждают три лучших игрока','Top three players win'),t('Считаем лучший заезд за все дни. При равном счёте выше тот, чей результат принят раньше.','Only your best run across all days counts. Ties go to the first score recorded.'))}
    ${row('play',t('Тренировки без ограничений','Unlimited practice'),t('«Просто играть» можно без заказа. Рейтинг и число попыток не меняются.','Free play needs no order. Practice runs do not use attempts or affect the standings.'))}
   </div>`
 }
 function ruleDetails(){
   const min=fmt(tour.minOrder)+' AED';
   const notes=[
     [t('Зачёт и очки','Ranked scores'),t('Выберите «В турнир». Секунда езды даёт 6 очков, монета ещё '+RULES.coinPoints+'. Чем больше очков, тем выше место. Заезды не суммируются.','Choose Tournament before starting. Earn 6 points per second of riding and '+RULES.coinPoints+' per coin. Scores from separate runs are never added together.')],
     [t('Когда тратится попытка','When an attempt is used'),t('У всех ваших устройств общий лимит. Попытка списывается при старте. Выход из игры её не вернёт. Пауза и повторная отправка очков не расходуют попытки.','The server counts an attempt when it confirms a start, even if you quit. Pausing and resending a score cost no attempts. All devices share one limit.')],
     ...(tour.minOrder?[[t('Заказы и возвраты','Orders and refunds'),t('Заказы не суммируются и не добавляют попыток. Если отменить заказ или вернуть часть покупки и оставить меньше '+min+', заезд зачтут, только если до старта магазин уже принял другой подходящий заказ.','One order must total at least '+min+' after refunds. Orders cannot be combined and repeat purchases do not add attempts. After cancellation or a refund below the minimum, only runs backed by another qualifying order accepted before their start remain eligible.')]]:[]),
     [t('Окончание турнира','End of the cup'),tour.endsAt?cutoffLabel()+t(' по Дубаю. Завершите заезд заранее, чтобы сервер успел принять результат. После закрытия таблица доступна всем.',' Dubai time. Finish early enough for the server to record your score. Final standings stay available to everyone.'):t('Когда организатор закроет приём новых заездов, начатый заезд можно будет доиграть без лимита времени. Итоги появятся в таблице после проверки.','The organizer closes new entries. Runs in progress have no time limit. Final standings are published after review.')],
     [t('Как получить приз','How to claim'),(tour.minOrder?t('Для выдачи проверим оплату и доставку подходящего заказа. ','We verify payment and delivery of the qualifying order. '):'')+t('Трём победителям автоматически добавим по одному призу за 0 AED в корзину. Добавьте товары и оформите заказ сами. Порог участия к этому заказу не применяется.','The top three receive a free gift in their carts. Add items and place your order yourself. The entry threshold does not apply to this order.')]
   ];
   if(tour.status==='ended')notes.splice(0,2);
   return `<div class="dr-block dr-ruleextra"><button type="button" data-act="details" aria-expanded="false">${icon('info',18)}${t('Зачёт, итоги и выдача призов','Scoring, results and prizes')}${icon('next',17)}</button>
      <div class="dr-reveal" inert><div>${notes.map(([k,v])=>`<div><b>${k}</b><p>${v}</p></div>`).join('')}</div></div>
    </div>`
 }
 function toggleDetails(){
   const control=$('[data-act="details"]'),panel=$('.dr-reveal'),box=$('.dr-rules .dr-scroll');
   const open=control.getAttribute('aria-expanded')!=='true';
   control.setAttribute('aria-expanded',String(open));panel.inert=!open;
   if(open){
     const goal=control.getBoundingClientRect().top-box.getBoundingClientRect().top+box.scrollTop;
     const start=box.scrollTop;
     motion(320,x=>{if(!panel.inert)box.scrollTop=start+(goal-start)*(1-(1-x)**3)})
   }
 }
 function rules(){
   if(!tour){
     set('rules',`<div class="dr-page">${bar(t('Как играть','How to play'))}<div class="dr-scroll dr-in"><div class="dr-block dr-steps">
       <div>${icon('hand')}${t('Коснитесь экрана, чтобы прыгнуть. Коснитесь ещё раз в воздухе для двойного прыжка.','Tap to jump. Tap again in the air to jump twice.')}</div>
       <div>${icon('star')}${t('За секунду езды вы получаете 6 очков, за монету ещё '+RULES.coinPoints+'.','Earn 6 points per second and '+RULES.coinPoints+' per coin.')}</div>
     </div></div>${pair(freeBtn(),btn('back','back',t('Назад','Back')))}</div>`);return
   }
   const footer=`<div class="dr-ends">${inviteBtn()}${pair(freeBtn(),isOpen()&&!outOfRuns()?cupBtn():boardBtn())}</div>`;
   if(stage==='rules'&&$('.dr-conditions')){
     // Preserve the reading position, open disclosure and sparkle timelines across live updates.
     $('.dr-conditions').outerHTML=ruleRows();
     $('.dr-rules .dr-ends').outerHTML=footer;return
   }
   set('rules',`<section class="dr-page dr-rules">${bar(t('Призы и правила','Prizes & rules'))}
     <div class="dr-scroll dr-in">${prizeStrip()}${ruleRows()}${ruleDetails()}</div>
     ${footer}</section>`)
 }


 function loadingView(){
    set('loading',`<div class="dr-placeholder">${logo}<div class="dr-shimmer"></div></div>`)
 }
 function failure(){
   set('fail',`<div class="dr-page">${bar()}<div class="dr-center dr-in">${icon('wifi',50)}<h2>${t('Не удалось загрузить','Unable to load')}</h2>${btn('retry','reload',t('Попробовать ещё раз','Try again'),true)}${btn('play','play',t('Тренировка','Practice'))}</div></div>`)
 }
 function apply(data){
   const previous=me.storageKey;tour=data.tournament;me=data.me;top=data.top;loaded=true;offline=false;
   if(previous!==me.storageKey){memoryQueue=[];volatileOnly=false}
   needFlush=queue().length>0;scheduleClose()
 }
 async function refresh(force=false){
   if(stopped||loading||pending||riding)return;loading=true;invalidated=false;lastLoad=Date.now();const v=version;
   try{
    const data=await bridge.load();
    if(stopped||pending||v!==version||modal.firstChild){invalidated=true;return}
    const prior=tour?.status,hadAccess=canPlay(),left=me.attempts?.remaining,limit=me.attempts?.limit;apply(data);
    const change=hadAccess!==canPlay()||prior!==tour?.status||left!==me.attempts?.remaining||limit!==me.attempts?.limit;
    if(force){prevPlace=me.seenPlace;lobby();retryQueue();if(!unsubscribe)unsubscribe=bridge.subscribe?.(()=>{invalidated=true;tick()})}
    else if(tour?.status==='ended'&&(prior!=='ended'||stage==='closing')&&!(stage==='result'&&result?.practice))ceremony();
    else if(checkClose()){if(stage==='closing')$('.dr-verifying .dr-status').textContent=t('Проверяем результаты…','Verifying scores…')}
    else if(stage==='ceremony'){if(tour?.status!=='ended')lobby();else syncGift()}
    else if(stage==='closing'||stage==='lobby')lobby(prior===tour?.status);

    else if(stage==='board')syncBoard();
    else if(change&&stage==='access')access();
    else if(change&&stage==='result')showResult(false);
    else if(stage==='result'&&$('.dr-aim'))$('.dr-aim').textContent=refillTarget();
    else if(change&&stage==='rules')rules()
   }catch{if(stopped||version!==v)return;offline=true;if(force||stage==='loading')failure();else if(stage==='closing')$('.dr-status').textContent=t('Ждём соединения для загрузки итогов','Waiting for a connection to load results');else networkNotice()}
   finally{loading=false}
 }
 function networkNotice(){const n=$('.dr-status');if(n)n.textContent=t('Нет связи','Offline');else if($('.dr-strip'))$('.dr-strip').innerHTML=icon('wifi',16)+t('Нет связи · данные сохранены','Offline · last update')}

 let boardEpoch=0,cache=new Map(),fetching=new Set(),retiredRows=new Map(),savedOffset=0;
 const rowH=54;
 const badge=()=>`<span class="dr-dot"></span>${tour.status==='ended'?t('Итоги','Final'):tour.status==='counting'?t('Считаем','Checking'):tour.status==='before'?t('До старта','Upcoming'):t('В эфире','Live')}`;
 const rowBody=r=>`<span class="dr-pos">${rank(r.place)}</span><span class="dr-ellipsis">${esc(r.nick)}${r.me&&r.nick!==t('Вы','You')?` <small>${t('Вы','You')}</small>`:''}</span><b>${fmt(r.score)}</b>`;
 function showBoard(mine=false,restore=false){
   if(!tour)return;
   if(!restore){lastView=stage;savedOffset=0}
   set('board',`<div class="dr-page dr-board">${bar(t('Таблица','Standings'),ib('rules','info',t('Правила','Rules')))}
    <div class="dr-audience"><span class="dr-status"></span><span class="dr-total"></span></div>
    <button class="dr-podlink" data-act="rules" aria-label="${t('Призы','Prizes')}"></button>
    <div class="dr-field"><div class="dr-cut">${t('Участники','Players')}<span>${t('Очки','Points')}</span></div>
      <div class="dr-list" role="region" aria-label="${t('Участники с четвёртого места','Players from fourth place')}" tabindex="0"><div class="dr-rows"></div></div>
    </div>
    <div class="dr-pin"></div></div>`);
   const box=$('.dr-list');sceneResize.observe(box);box.onscroll=()=>{savedOffset=box.scrollTop;virtual()};
   syncBoard();if(restore){box.scrollTop=savedOffset;virtual()}if(mine)jumpToMe();
 }
 function syncBoard(){
   if(stage!=='board'||!tour)return;
   const rows=$('.dr-rows');retiredRows=new Map([...rows.children].map(el=>[el.dataset.key,el.getBoundingClientRect().top]));
   boardEpoch++;cache.clear();fetching.clear();
   $('.dr-status').innerHTML=badge();$('.dr-total').innerHTML=icon('users',16)+fmt(tour.players);
   const panel=$('.dr-podlink'),newTop=podium();
   if(panel._markup!==newTop){
     // Preserve the running spark timelines when only names or scores change.
     const pod=panel.querySelector('.dr-podium');
     if(!pod)panel.innerHTML=newTop;
     else {
       const tpl=document.createElement('template');tpl.innerHTML=newTop;
       const fresh=tpl.content.querySelectorAll('.dr-winner');
       pod.querySelectorAll('.dr-winner').forEach((cell,index)=>{
         const newer=fresh[index];
         cell.className=newer.className;
         for(const selector of ['.dr-gem','.dr-worth','.dr-player','strong']){
           const a=cell.querySelector(selector),b=newer.querySelector(selector);
           if(a.outerHTML!==b.outerHTML)a.replaceWith(b);
         }
       })
     }
     panel._markup=newTop;
   }
   let n=Math.max(0,tour.players-3);rows.style.height=n?n*rowH+'px':'auto';
   const pinned=me.place?`<button class="dr-self" data-act="jump">${rowBody({place:me.place,score:me.best,nick:nick()})}${icon('arrow',15)}</button>`:`<span class="dr-quiet">${canPlay()?t('Ещё нет заездов','No runs yet'):t('Без зачёта','Practice only')}</span>`;
   $('.dr-pin').innerHTML=pinned+(isOpen()?ib('nick','pen',t('Изменить ник','Edit name')):'');
   $('.dr-field').classList.toggle('dr-vacant',!n);
   if(!n){rows.innerHTML=`<div class="dr-empty">${tour.status==='ended'?t('Итоговая таблица','Final standings'):t(tour.players?'Свободные места ждут участников':'Станьте первым участником',tour.players?'More places available':'Be the first to race')}</div>`;return}
   rows.querySelector('.dr-empty')?.remove();virtual()
 }
 async function loadPage(page){
   const epoch=boardEpoch;if(fetching.has(page)||cache.has(page))return;
   fetching.add(page);
   try{
    const {rows}=await bridge.board({from:page*50+1,limit:50});
    if(epoch!==boardEpoch||stage!=='board'||stopped)return;
    $('.dr-retry')?.remove();cache.set(page,rows);if(cache.size>8)cache.delete(cache.keys().next().value);
    virtual()
   }catch{if(epoch===boardEpoch&&stage==='board'){networkNotice();$('.dr-rows').innerHTML=`<button class="dr-retry" data-act="update">${icon('reload')} ${t('Повторить','Retry')}</button>`}}
   finally{if(epoch===boardEpoch)fetching.delete(page)}
 }
 function virtual(){
   const box=$('.dr-list'),rows=$('.dr-rows');if(!box||tour.players<=3)return;
   const y=box.scrollTop-rows.offsetTop,start=Math.max(0,Math.floor(y/rowH)-3),end=Math.min(tour.players-3,Math.ceil((y+box.clientHeight)/rowH)+3);
   const active=new Set();
   for(let i=start;i<end;i++){
     const index=i+3,page=Math.floor(index/50),r=cache.get(page)?.[index%50];
     if(!r){loadPage(page);const former=Array.from(rows.children).find(e=>e.style.top===i*rowH+'px');if(former)active.add(former.dataset.key);continue}
     const key=r.id||r.nick,tag=String(key);active.add(tag);
     let row=[...rows.children].find(el=>el.dataset.key===tag);
     if(!row){row=document.createElement(r.me?'button':'div');if(r.me)row.dataset.act='nick';row.dataset.key=tag;rows.appendChild(row)}
     const changed=row.dataset.line!==JSON.stringify(r);
     if(changed){row.dataset.line=JSON.stringify(r);row.className='dr-line'+(r.me?' dr-own':'');row.innerHTML=rowBody(r)}
     row.style.top=i*rowH+'px';
     if(changed&&!reduce&&retiredRows.has(tag)){
       let dy=retiredRows.get(tag)-row.getBoundingClientRect().top;
       if(dy)row.animate([{transform:'translateY('+Math.sign(dy)*Math.min(Math.abs(dy),150)+'px)'},{transform:'translateY(0)'}],{duration:360,easing:'cubic-bezier(.2,.8,.3,1)'})
     }
   }
   for(const el of [...rows.children])if(!active.has(el.dataset.key)&&!el.classList.contains('dr-retry'))el.remove();
 }
 function jumpToMe(){
   const box=$('.dr-list');if(!box||!me.place)return;
   box.scrollTo({top:me.place<=3?0:$('.dr-rows').offsetTop+(me.place-3.5)*rowH-box.clientHeight*.5,behavior:reduce?'instant':'smooth'});
 }
 function editName(){
   if(!isOpen())return;
   finishAnimation?.pause();view.inert=true;
   modal.innerHTML=`<div class="dr-cardform dr-in" role="dialog" aria-modal="true" aria-label="${t('Ваш ник','Nickname')}"><div class="dr-formtop">${t('Ваш ник','Nickname')}${ib('close','x',t('Закрыть','Close'))}</div>
    <form><input maxlength="32" autocomplete="off" autocapitalize="off" spellcheck="false" placeholder="${t('От 3 до 16 знаков','3 to 16 characters')}" aria-label="${t('Ник','Nickname')}" value="${esc(me.nick)}">
    <small role="status">${t('Виден всем участникам','Visible on the leaderboard')}</small><button class="dr-btn dr-main" type="submit">${t('Сохранить','Save')}</button></form></div>`;
   layout();const input=$('input'),form=$('form'),help=$('form small');input.focus({preventScroll:true});input.select();
   form.onsubmit=async e=>{
     e.preventDefault();if(!form.isConnected||working)return;
     working=true;form.querySelector('button').disabled=true;
     try{
       const a=await bridge.setNick(input.value);
       if(stopped||!form.isConnected)return;
       if(!a.ok){help.textContent=({length:t('От 3 до 16 знаков','3 to 16 characters'),taken:t('Ник занят','Taken'),symbols:t('Недопустимый знак','Invalid character')})[a.reason]||t('Проверьте ник','Check name');buzz('warning');return}
       me.nick=a.nick;if(result?.after)for(const r of result.after.rows)if(r.me)r.nick=a.nick;
       for(const row of top)if(row.me)row.nick=a.nick;
       closeModal();buzz('success');if(stage==='board')syncBoard();if(stage==='result')showResult(false);
     }catch{help.textContent=t('Нет связи. Повторите.','Offline. Try again.')}
     finally{working=false;form.querySelector('button').disabled=false}
   }
 }
 function closeModal(){modal.replaceChildren();view.inert=false;finishAnimation?.resume()}

 // The leaderboard is public. The entitlement and cart status come only from the viewer's session.
 const cartState=()=>me.prize?.state==='given'?'redeemed':me.prize?.cartState||'unavailable';
 function prizeStatus(){
    if(!me.prize)return '';
    const state=cartState(),added=state==='added',reserved=state==='reserved',issued=state==='redeemed',asking=me.prize.state==='asked';
    const label=reserved?t('Приз в заказе','Prize in your order'):added?t('Приз в корзине','Prize in your cart'):issued?t('Приз получен','Prize redeemed'):
       state==='pending'?t('Добавляем приз в корзину','Adding your prize'):state==='review'&&!asking?t('Приз на проверке','Verifying prize'):
       asking?t('Запрос отправлен','Request sent'):t('Приз закреплён за вами','Your prize is reserved');
    const hint=reserved?t('Ожидает доставки','Awaiting delivery'):added?t('К следующему заказу','With your next order'):issued?t('Повторно добавлять не нужно','Already included'):
       state==='pending'?t('Статус обновится автоматически','This updates automatically'):
       state==='review'&&!asking?t('Ждём подтверждения магазина','Waiting for the store to confirm'):
       asking?t('Ждём ответа магазина','Awaiting the store’s reply'):t('Магазин ещё не подтвердил добавление','The store has not confirmed the gift yet');
    const action=added&&bridge.openCart?'cart':['unavailable','review'].includes(state)&&!asking&&bridge.claim&&me.prize.state==='new'?'claim':'';
    const tag=action?'button':'div';
    return `<${tag} class="dr-awardstatus" ${action?'data-act="'+action+'"':''}>
      <i>${state==='pending'?'<span class="dr-spinner"></span>':icon(added?'cart':issued?'check':'gift',21)}</i>
      <span><b>${label}</b><small>${hint}</small></span>
      ${added?'<strong>0 AED</strong>':action==='claim'?'<strong>'+t('Запросить','Request')+'</strong>':''}${action?icon('next',15):''}</${tag}>`
 }
 function syncGift(){
    const host=$('.dr-awardbox');if(!host)return;
    const markup=prizeStatus();if(markup===host._markup)return;
    const giftArrived=host._markup!=null&&cartState()==='added';
    host.innerHTML=markup;host._markup=markup;
    if(giftArrived&&!host.closest('.dr-unveil'))flyPrize()
 }
 function flyPrize(){
    if(reduce||stage!=='ceremony'||document.hidden)return;
    const gift=$('.dr-laurels .dr-sprite'),cart=$('.dr-awardstatus i');
    if(!gift||!cart||cartState()!=='added')return;
    const a=gift.getBoundingClientRect(),b=cart.getBoundingClientRect(),v=view.getBoundingClientRect();
    if(b.bottom>v.bottom||a.top<v.top)return;
    const dx=b.x+b.width/2-a.x-a.width/2,dy=b.y+b.height/2-a.y-a.height/2;
    const copy=document.createElement('div');copy.className='dr-flying';copy.append(gift.cloneNode(true));
    Object.assign(copy.style,{left:a.x-v.x+'px',top:a.y-v.y+'px',width:a.width+'px',height:a.height+'px'});
    view.append(copy);
    const flight=copy.animate([{opacity:0,transform:'scale(.85)'},{opacity:1,offset:.16,transform:'translate(18px,-14px) scale(.8)'},{opacity:1,offset:.82,transform:`translate(${dx*.96}px,${dy*.89}px) scale(.29)`},{opacity:0,transform:`translate(${dx}px,${dy}px) scale(.1)`}],{duration:660,easing:'cubic-bezier(.33,0,.22,1)'});
    flight.onfinish=()=>copy.remove();
    cart.animate([{transform:'scale(1)'},{transform:'scale(1.22)',background:'#ffce7a55'},{transform:'scale(1)'}],{delay:530,duration:330})
 }
 function laurels(){
    // Two stepped branches on the same pixel grid as the glass and gift boxes.
    const twig='<path fill="currentColor" d="M12 6h2v5h-2v5h-2v9h2v5h2v4h4v3h4v2h5v2h-6v-2h-5v-3h-4v-4h-2v-5H8V15h2v-5h2zM5 9h2v2h2v6H7v-2H5zM2 18h3v2h2v5H5v-2H2zM3 27h4v2h2v3H5v-2H3zM8 34h4v2h2v3h-4v-2H8zM14 40h6v3h-6zM11 22v-4h2v-3h3v4h-2v3zM13 29v-5h2v-2h2v5h-2v2zM17 34v-6h2v2h2v5zM22 37v-5h2v2h2v4z"/>';
    return `<svg aria-hidden="true" viewBox="0 0 80 46" shape-rendering="crispEdges">${twig}<g transform="translate(80) scale(-1 1)">${twig}</g></svg>`
 }
 function ceremony(replay=false){
    const winners=top.filter(r=>r.place>=1&&r.place<=3).sort((a,b)=>a.place-b.place);
    const place=me.prize?.place||0,won=place>=1&&place<=3;
    const key=storeKey('final2_'+place),animate=!reduce&&(replay||!read(key));
    const headline=won?t('Поздравляем!','Congratulations!'):t('Итоги турнира','Final standings');
    const reward=won&&place>1&&lang==='en'&&/до\s*\d+\s*AED/iu.test(prizeTitle(place))?'a surprise '+shortPrize(place):won?prizeTitle(place):cupName();
    const ribbon=won?t(place+' место',['','1st place','2nd place','3rd place'][place]):t('Турнир завершён','Tournament closed');
    const rows=winners.map((r,i)=>`<div class="dr-champ dr-n${r.place} ${r.me?'dr-mine':''}" style="--reveal:${170+295*(winners.length-i-1)}ms">
      <span aria-label="${t('Место ','Place ')+r.place}">${r.place}</span>${prizeArt(r.place)}
      <div><b><span>${esc(r.nick)}</span>${r.me?' <em>'+t('Вы','You')+'</em>':''}</b><small>${esc(r.place===1?prizeTitle(1):t('Приз ','Prize ')+shortPrize(r.place))}</small></div>
      <strong>${fmt(r.score)}</strong></div>`).join('');
    const myRank=!won&&me.place>3?`<button class="dr-finalself" data-act="me">${icon('medal',18)} ${t('Ваше место','Your rank')} <b>${rank(me.place)}</b><strong>${fmt(me.best)}</strong>${icon('next',15)}</button>`:'';
    set('ceremony',`<section class="dr-page dr-gala dr-n${won?place:1}${animate?' dr-unveil':''}">${bar()}
     <div class="dr-scroll dr-show">
       <div class="dr-skybox">
        <canvas aria-hidden="true"></canvas>
        <div class="dr-citation">
        <div class="dr-laurels">${laurels()}${won?prizeArt(place):prizes[0]}</div>
        <div class="dr-ribbon">${ribbon}</div>
        <h2>${headline}</h2>
        <div class="dr-prizename">${won?t('Вы выиграли ','You won '):''}<b>${esc(won&&place>1&&lang==='ru'?reward.replace(/^Секретный/,'секретный'):reward)}</b></div>
        </div>
       </div>
       ${won?'<div class="dr-awardbox" role="status"></div>':''}
       <div class="dr-honours dr-block">
         <div class="dr-finalehead"><b>${winners.length?t('Победители','Winners'):t('Результаты','Results')}</b><button data-act="replay">${icon('reload',16)}${t('Повторить','Replay')}</button></div>
         ${rows||`<div class="dr-empty">${t('Нет зачётных заездов','No ranked runs')}</div>`}${myRank}
       </div>
       <div class="dr-farewell">${sparkle} ${t('Встретимся в следующей акции!','See you at the next event!')} ${sparkle}</div>
     </div>
     ${pair(freeBtn(),boardBtn())}
    </section>`);
    syncGift();const field=$('.dr-skybox canvas');
    finishAnimation=playFinish(field,0,animate,true);sceneResize.observe(field);
    if(!animate)return;
    write(key,'1');
    let skipped=false;
    for(let i=0;i<winners.length;i++)later(()=>{if(skipped||document.hidden)return;runner.cue(i===winners.length-1?'podium':'count');buzz(i===winners.length-1?'success':'light')},170+i*295);
    later(()=>{$('.dr-gala')?.classList.remove('dr-unveil');if(won&&!skipped)flyPrize()},1710);
    skipMotion=()=>{skipped=true;for(const a of view.getAnimations({subtree:true}))if(a.effect?.getTiming().iterations===1)a.finish();skipMotion=null}
 }

 let finishing=false,displayScore=0,nextRival=0,livePlace,better=false,screenLock=0;
 let accessFrom='lobby';
 function access(){
   if(stage!=='access')accessFrom=stage;
   const allowed=canPlay(),min=fmt(tour?.minOrder),done=allowed||!isOpen();
   const note=allowed?t('Играть можно и после доставки, до конца турнира.','Compete even after delivery until the cup closes.'):t('Доступ откроется, когда магазин подтвердит заказ, и сохранится после доставки до конца турнира.','Entry opens when the store confirms your order and stays open after delivery until the cup closes.');
   set('access',`<div class="dr-page">${bar(t('Участие','Entry'))}<div class="dr-scroll dr-gate dr-in">
     <div class="dr-gatehero">${prizeArt(1)}<h2>${esc(cupName())}</h2><span>${esc(prizeTitle(1))}</span></div>
     <div class="dr-block dr-steps"><div>${icon(allowed?'check':'lock',22)}<span><b>${allowed?t('Турнир открыт','Tournament unlocked'):!isOpen()?t('Приём заездов закрыт','Entries closed'):t('Один заказ от ','One order from ')+min+' AED'}</b><small>${isOpen()?note:t('Свободная игра доступна всегда.','Free play is always available.')}</small></span></div>
     ${isOpen()&&tour.endsAt?`<div>${icon('clock',22)}<span><b>${cutoffLabel()} ${t('по Дубаю','Dubai time')}</b><small>${t('Зачётные заезды остановятся. Завершите свой заезд заранее.','Ranked runs will stop. Finish yours before then.')}</small></span></div>`:''}
     ${isOpen()?quotaMeter():''}
     <div>${icon('cup',22)}<span><b>${t('В зачёт идёт лучший заезд','Only your best score counts')}</b><small>${t('Тренируйтесь без ограничений. Дополнительные заказы не дают попыток.','Practice as much as you like. More orders do not add attempts.')}</small></span></div></div>
   </div>${done?modeBtns():pair(btn('play','play',t('Просто играть','Free play')),btn('catalog',bridge.openCatalog?'arrow':'reload',bridge.mock?t('Заказ · демо','Demo order'):bridge.openCatalog?t('К заказу','Order'):t('Проверить','Check'),true))}</div>`);
 }
 async function catalog(){
   if(working)return;working=true;
   try{if(bridge.openCatalog&&await bridge.openCatalog({minOrder:tour.minOrder})===false)return;if(stopped||stage!=='access')return;await refresh();
    if(stage==='access'&&!canPlay())notice(t('Доступ пока закрыт','Still locked'));else if(stage==='access')buzz('success')
   }catch{notice(t('Попробуйте ещё раз','Please try again'))}finally{working=false}
 }
 async function play(ranked=false){
   if(pending||finishing||stopped)return;
   if(ranked&&!isOpen()){lobby();return}
   if(ranked&&!canPlay()){access();return}
   if(ranked&&outOfRuns()){openRules();return}
   pending=true;requestMode=ranked?'ranked':'practice';runner.unlock();buzz('medium');
   const v=version;const p=$(ranked?'[data-act="ranked"]':'[data-act="play"]');const orig=p?.innerHTML;
   if(p){p.disabled=true;p.innerHTML='<span class="dr-spinner"></span>'}
   const old=world.getBoundingClientRect(),hasWorld=!world.hidden;
   let ticket;
   try{
     ticket=await bridge.startRun({mode:ranked?'ranked':'practice'})
   }catch(error){
     if(ranked){
       pending=false;requestMode='';
       if(error.code==='closed'&&!stopped&&v===version){if(tour?.endsAt&&due())closing();invalidated=true;await refresh();return}
       if(v===version&&!stopped){
         if(p){p.disabled=false;p.innerHTML=orig}
         if(error.code==='daily_limit'){
           if(me.attempts)me.attempts={...me.attempts,remaining:0,bonus:0};
           if(stage==='lobby')lobby(true);else if(stage==='result')showResult(false);else if(stage==='rules')rules();else if(stage==='access')access();
           notice(t('Сегодня все попытки использованы','All attempts used today'))
         }else notice(error.code==='offline'?t('Для зачёта нужна связь','Go online to compete'):t('Проверяем доступ','Checking entry'));
         invalidated=true
       }return
     }
     
     ticket={run:null,seed:crypto.getRandomValues(new Uint32Array(1))[0],rules:RULES.version,counted:false,rivals:[]}
   }
   pending=false;requestMode='';if(stopped||v!==version)return;
   if(ranked&&checkClose())return;
   if(ticket.attempts)me.attempts=ticket.attempts;
   if(ticket.rules!==RULES.version){failure();return}
   if(ranked&&!ticket.counted){if(p){p.disabled=false;p.innerHTML=orig}invalidated=true;notice(t('Зачёт пока недоступен','Ranking unavailable'));return}
   if(!ranked&&ticket.counted)ticket={...ticket,run:null,counted:false,rivals:[]};
   riding=ticket;runId++;displayScore=0;livePlace=me.place;nextRival=0;better=false;paused=false;
   set('ride',`<div class="dr-track"><div class="dr-hud">${ib('pause','pause',t('Пауза','Pause'))}<div><small>${t('Очки','Score')}</small><b class="dr-points">0</b></div><div class="dr-current"><small>${ticket.counted?t('Место','Rank'):t('Рекорд','Best')}</small><b class="dr-place">${ticket.counted?rank(me.place):fmt(Math.max(me.practiceBest||0,practice))}</b></div>${sound()}</div>
   <div class="dr-target"></div><div class="dr-coins"><i></i><b>0</b></div>
   ${ticket.counted&&tour?.endsAt?`<div class="dr-deadline">${tour.endsAt-now()<=60000?timeHint():''}</div>`:''}
   <div class="dr-toast" aria-live="polite"></div><div class="dr-instruct">${icon('hand',18)} ${t('Прыжок · Двойной прыжок','Jump · Double jump')}</div></div>`,true);
   world.removeAttribute('style');const bounds=root.getBoundingClientRect();
   if(hasWorld&&!reduce&&old.height>0)world.animate([{transformOrigin:'top left',transform:`translate(0,${old.top-bounds.top}px) scaleY(${old.height/bounds.height})`},{transformOrigin:'top left',transform:'none'}],{duration:390,easing:'cubic-bezier(.2,.78,.2,1)'});
   runner.start(ticket.seed);scoreUpdate(0,0,0);
   if(document.hidden)pause();
 }
 function flash(txt){const n=$('.dr-toast');if(!n)return;n.textContent=txt;
   n.getAnimations().forEach(a=>a.cancel());n.animate([{opacity:0,transform:'translateY(6px)'},{opacity:1,transform:'none',offset:.14},{opacity:1,offset:.76},{opacity:0}],{duration:880})}
 function scoreUpdate(score,coins,ticks){
   if(!riding||stage!=='ride')return;
   if(score===displayScore&&ticks>1)return;
   displayScore=score;$('.dr-points').textContent=fmt(score);let c=$('.dr-coins b');if(c.textContent!==String(coins)){c.textContent=coins;if(!reduce)c.animate([{transform:'scale(1.32)'},{transform:'none'}],{duration:180})}
   const ahead=riding.rivals||[],target=$('.dr-target');
   if(!riding.counted){if(!target.hasChildNodes())target.textContent=t('Свободная игра','Free play');return}
   let passed=false;while(ahead[nextRival]&&score>ahead[nextRival].score){livePlace=ahead[nextRival++].place;passed=true}
   if(passed){$('.dr-place').textContent=rank(livePlace);runner.cue('pass',rank(livePlace));buzz('medium');flash(t('Обгон  ','Overtake  ')+rank(livePlace))}
   if(!better&&me.best!=null&&score>me.best){better=true;buzz('success');runner.cue('record');flash(t('Новый рекорд','New best'))}
   const r=ahead[nextRival];
   target.textContent=r?rank(r.place)+'  '+r.nick+'  ·  +'+fmt(Math.max(1,r.score-score+1)):livePlace===1?t('Вы впереди','In the lead'):t('Зачётный заезд','Ranked run')
 }
 function pause(already=false){
   if(!['ride','countdown'].includes(stage)||stopped)return;
   if(!already)runner.pause();paused=true;stage='paused';version++;
   modal.innerHTML=`<div class="dr-cardform dr-in dr-pause"><h2>${t('Пауза','Paused')}</h2><strong>${fmt(displayScore)}</strong><small>${t('Очки','Points')}</small>
   ${riding?.counted&&tour?.endsAt?`<small>${tour.endsAt-now()<60000?t('Закончите заезд до закрытия зачёта','Finish your run before closing'):t('Зачёт до ','Ranked until ')+cutoffLabel()+t(' по Дубаю',' Dubai time')}</small>`:''}
   ${btn('resume','play',t('Продолжить','Resume'),true)}${btn('finish','flag',t('Закончить','Finish'))}</div>`;view.inert=true;layout()
 }
 function resume(){
   if(!paused||stage!=='paused'||document.hidden||checkClose())return;
   runner.unlock();stage='countdown';modal.innerHTML='<b class="dr-count"></b>';
   function count(i){
     if(!i){closeModal();stage='ride';paused=false;runner.resume();runner.cue('go');return}
     runner.cue('count');const el=$('.dr-count');el.textContent=i;
     if(!reduce)el.animate([{transform:'scale(1.18)',opacity:0},{transform:'scale(1)',opacity:1,offset:.18},{transform:'scale(.9)',opacity:0}],{duration:630});
     later(()=>count(i-1),650)
   }count(3)
 }

 const queueKey=()=>storeKey('outbox');
 let memoryQueue=[],flushing=false,volatileOnly=false,needFlush=false,retryAt=0,retryDelay=3000;
 const queue=()=>{if(volatileOnly)return memoryQueue;try{const q=JSON.parse(read(queueKey(),'null'));return Array.isArray(q)?q:memoryQueue}catch{return memoryQueue}};
 function saveQueue(items){
   needFlush=items.length>0;memoryQueue=items;
   try{localStorage.setItem(queueKey(),JSON.stringify(items));volatileOnly=false}catch{volatileOnly=true}
 }
 function storeRun(log){let q=queue();if(!q.some(v=>v.run===log.run))saveQueue([...q,log])}
 const forget=id=>saveQueue(queue().filter(v=>v.run!==id));
 async function retryQueue(){
   if(stopped||flushing||finishing||!loaded||!needFlush)return;
   flushing=true;
   try{
     for(const log of queue()){
       if(stopped)break;
       try{
         let reply=await bridge.finishRun(log);if(stopped)return;forget(log.run);
         if(stage==='result'&&result?.log?.run===log.run){accept(reply,log);showResult()}
         else {invalidated=true;notice(reply.accepted?t('Заезд отправлен','Run synced'):t('Не засчитан','Not accepted'))}
       }catch(error){if(stopped)return;if(['unknown_run','bad_run','closed','mismatch'].includes(error.code)){forget(log.run);if(stage==='result'&&result?.log?.run===log.run){result.retry=false;showResult(false)}continue}if(stage==='result')notice(t('Нет связи','Offline'));break}
     }
   }finally{flushing=false;retryAt=Date.now()+retryDelay;retryDelay=needFlush?Math.min(60000,retryDelay*2):3000}
 }
 function accept(reply,log){
   result={...reply,log,score:reply.accepted?reply.score:log.score};
   if(reply.accepted&&reply.counted){
     Object.assign(me,{place:reply.after.place,best:reply.best,next:reply.next});
     if(tour)tour.players=reply.players;
     invalidated=true
   }
 }
 async function finish(stats){
   if(finishing||!riding||stopped)return;
   const ticket=riding;riding=null;paused=false;finishing=true;
   const log={run:ticket.run,...stats};screenLock=performance.now()+75;
   const id=runId;
   if(!ticket.counted){const was=Math.max(practice,me.practiceBest||0);practice=Math.max(was,stats.score);write('ambar_dr_best',practice);
     result={accepted:true,counted:false,practice:true,log,score:stats.score,best:practice,isBest:stats.score>was};
     if(ticket.run)bridge.finishRun(log).catch(()=>{});finishing=false;showResult();invalidated=loaded;
     if(tour&&isOpen()&&bridge.estimate){
       try{let projected=await bridge.estimate(stats.score);
         if(!stopped&&runId===id&&result?.log===log&&isOpen()){
           result.projected=projected;const holder=$('.dr-whatif');if(holder){holder.innerHTML=estimateView(result);if(!reduce)holder.animate([{opacity:.45},{opacity:1}],{duration:200})}
         }
       }catch{}
     }return}
   storeRun(log);
   set('sending',`<div class="dr-center">${logo}<h2>${fmt(stats.score)}</h2><span class="dr-spinner"></span></div>`);
   try{const reply=await bridge.finishRun(log);forget(log.run);if(stopped||id!==runId)return;accept(reply,log)}
   catch(error){if(stopped||id!==runId)return;const terminal=['unknown_run','bad_run','closed','mismatch'].includes(error.code);
    if(terminal)forget(log.run);else retryAt=Date.now()+3000;result={log,score:stats.score,accepted:false,retry:!terminal}}
   finally{finishing=false}
   if(!stopped&&id===runId&&stage==='sending'){
     if(checkClose())return;
     if(result?.reason==='closed'){invalidated=true;await refresh();if(stage!=='sending')return}
     showResult()
   }
 }
 function estimateView(r){
   const pos=r.projected?.place,above=r.projected?.next,below=r.projected?.below;
   const action=outOfRuns()&&finalDay()?t('Сегодня последний день турнира','Today is the last day'):outOfRuns()?t('Новые попытки в 00:00 по Дубаю','More attempts at midnight in Dubai'):canPlay()?t('Для зачёта начните турнирный заезд','Start a tournament run to rank'):t('Турнир откроется с заказом от ','Enter with an order from ')+fmt(tour?.minOrder)+' AED';
   if(!pos)return `<div class="dr-guess">${icon('board',21)}<span>${t('Свободный заезд','Free run')}<b>${t('Без зачёта','Unranked')}</b></span>${icon('next',16)}</div><div class="dr-guesshint">${action}</div>`;
   const hint=above?t('До ','To ')+rank(pos-1)+' · +'+fmt(above.score-r.score+1):t('Первое место','First place');
   return `<div class="dr-gained"><strong>${t('Ваше возможное место','Your projected rank')}</strong><b>${hint}</b></div>
       ${above?`<div class="dr-line">${rowBody({...above,place:pos-1})}</div>`:''}
       <div class="dr-line dr-own"><span class="dr-pos">${rank(pos)}</span><span>${t('Вы','You')} <small>${t('без зачёта','unranked')}</small></span><b>${fmt(r.score)}</b></div>
       ${below?`<div class="dr-line">${rowBody({...below,place:pos+1})}</div>`:''}
       <div class="dr-guesshint">${action} ${icon('next',14)}</div>`
 }
 function resultScene(r,title,animate){
   const n=stageFor(r.score),next=milestones[n+1],q=next-r.score;
   const left=next?t(['','До мопеда','До спортбайка','До болида'][n+1],vehicleName(n+1)):'';
   const pts=t(q%10===1&&q%100!==11?'очко':q%10>=2&&q%10<=4&&(q%100<10||q%100>=20)?'очка':'очков',q===1?'point':'points');
   const progress=next?(r.score-milestones[n])/(next-milestones[n]):1;
   const countLen=String(r.score).length;
   const measure=next?left+' · '+fmt(q)+' '+pts:t('Максимальный уровень','Top level');
   const high=r.isBest&&r.accepted&&r.score>0;
   const best=r.practice?t('Личный рекорд','Personal best'):t('Рекорд в турнире','Cup best');
   return `<div class="dr-trip dr-block ${animate?'dr-in':''}">
    <div class="dr-totalpoints" data-digits="${countLen}" style="--point-size:${Math.min(17,Math.max(7,109/(countLen+.6)))}cqw">
      <canvas class="dr-cardart" aria-hidden="true"></canvas>
      <div class="dr-cardnum">
        <h2>${sparkle}${title}${sparkle}</h2>
        <strong aria-label="${t('Очки','Score')} ${fmt(r.score)}">${fmt(r.score)}</strong>
      </div>
    </div>
    <div class="dr-journey">
      <div class="dr-journeyline"><b>${vehicleName(n)}</b><span>${measure}</span></div>
      <div class="dr-rail" aria-hidden="true">${milestones.slice(1).map((_,j)=>`<i style="--fill:${j<n?1:j===n?progress:0}"></i>`).join('')}</div>
    </div>
    <div class="dr-cardstats">
      <span class="dr-best ${high?'dr-record':''}">${icon('cup',19)}<span>${high?t('Новый рекорд','New best'):best}<b>${fmt(r.best)}</b></span></span>
      <span><i class="dr-token"></i><span>${t('Монеты','Coins')}<b>${fmt(r.log.coins)}</b></span></span>
    </div>
   </div>`
 }
 function showResult(animate=true){
   const r=result,verified=r.accepted&&r.counted,from=r.before?.place,to=r.after?.place;
   const win=to===1&&from!==1,delta=from-to;
   const title=!r.accepted?r.retry?t('Не отправлено','Not sent'):t('Не засчитан','Not accepted'):!r.counted?t('Свободная игра','Free play'):win?t('Вы на первом месте','You lead'):r.isBest?t('Новый рекорд','New best'):t('Заезд завершён','Run complete');
   let near=(r.after?.rows||[]).filter(a=>Math.abs(a.place-to)<=2);
   let frame=verified?`<div class="dr-resultboard dr-block"><div class="dr-gained">${from==null?t('Первый заезд','First run'):delta>0?rank(from)+' → '+rank(to):t('Ваше место','Your rank')+' · '+rank(to)}
    <b>${gapText({place:to,best:r.best,next:r.next},near)}</b></div>
    ${near.map(a=>`<div data-line="${a.place}" class="dr-line ${a.me?'dr-own':''}">${rowBody(a.me?{...a,nick:nick()}:a)}</div>`).join('')}</div>`:
    r.accepted?'':`<div class="dr-block dr-plain">${r.retry?btn('send','reload',t('Отправить','Send')):t('Результат не вошёл в таблицу','Score excluded from standings')}</div>`;
   set('result',`<div class="dr-page dr-result">${bar()}<div class="dr-scroll dr-resultbody">
    ${resultScene(r,title,animate)}${frame}
    ${r.practice&&isOpen()?`<button data-act="${outOfRuns()?'quota':canPlay()?'board':'access'}" class="dr-whatif dr-block">${estimateView(r)}</button>`:''}
    ${verified&&!me.nick?btn('nick','pen',t('Выбрать ник','Choose nickname')):''}
   </div>${!r.practice&&outOfRuns()?`<button class="dr-refill dr-in" data-act="quota">${icon('clock',18)}<span><b class="dr-aim">${refillTarget()}</b><small>${finalDay()?t('Попытки закончились. Ждём итогов.','No runs left. Awaiting results.'):t('На сегодня всё. Ещё ','Done for today. ')+me.attempts.limit+t(' попыток в 00:00 по Дубаю.',' more at midnight in Dubai.')}</small></span>${icon('next',15)}</button>`:''}${inviteBtn()}
   ${r.practice?pair(freeBtn(true),isOpen()?cupBtn():tour?.status==='ended'||due()?btn('final','cup',t('Итоги','Results')):tour?boardBtn():btn('back','back',t('В лобби','Lobby'))):pair(isOpen()&&!outOfRuns()?cupBtn(true):freeBtn(),boardBtn())}</div>`);
   const artPanel=$('.dr-cardart');
   finishAnimation=playFinish(artPanel,stageFor(r.score),animate);
   sceneResize.observe(artPanel);
   if(animate&&verified&&!me.nick&&!read(storeKey('askedNick'))){
     write(storeKey('askedNick'),'1');
     later(()=>{if(stage==='result'&&!modal.firstChild&&!pending)editName()},1150)
   }
   if(!animate||reduce)return;
   const label=$('.dr-totalpoints strong'),my=$('.dr-resultboard .dr-own .dr-pos');let skipped=false;
   const duration=from==null?410:delta>5?1630:Math.max(360,120*delta);
   if(verified&&my){
     let row=my.parentElement,stepHeight=row.offsetHeight,shift=Math.min(3,Math.max(1,delta))*stepHeight;
     if(from==null||delta>0){
       row.animate([{transform:'translateY('+shift+'px)',opacity:.45},{transform:'translateY(0)',opacity:1}],{duration,easing:'cubic-bezier(.34,.04,.22,1)'});
       for(const item of $$('.dr-resultboard .dr-line:not(.dr-own)'))if(+item.dataset.line>to&&+item.dataset.line<=from)item.animate([{transform:'translateY(-'+stepHeight+'px)'},{transform:'translateY(0)'}],{duration,easing:'ease-in-out'});
       let last=-1;
       if(from)motion(duration,x=>{if(skipped)return;const step=Math.floor((1-Math.cos(Math.PI*x))/2*delta+.5);my.textContent=rank(from-step);let pulse=Math.floor(step/Math.max(1,delta/5));if(last!==pulse){last=pulse;buzz('light')}});
       if(to<=3)later(()=>{if(skipped||document.hidden)return;runner.cue('podium');buzz(win?'success':'heavy');row.animate([{filter:'brightness(1.65)'},{filter:'none'}],{duration:410})},duration)
     }else row.animate([{transform:'translateY(0)'},{transform:'translateY(-7px)'},{transform:'translateY(0)'}],{duration:380});
   }
   motion(650,x=>{if(!skipped)label.textContent=fmt(Math.round(r.score*(1-(1-x)**3)))});
   skipMotion=()=>{skipped=true;label.textContent=fmt(r.score);if(my)my.textContent=rank(to);for(const a of view.getAnimations({subtree:true}))if(Number.isFinite(a.effect?.getTiming().iterations))a.finish();skipMotion=null}
 }
 function notice(txt){if(stopped)return;$('.dr-notice')?.remove();let el=document.createElement('div');el.className='dr-notice';el.setAttribute('role','status');el.textContent=txt;view.append(el);later(()=>el.remove(),2100)}
 function back(){
   if(stopped||pending)return;
   if(modal.firstChild&&!paused){closeModal();return}
   if(stage==='ride')return pause();
   if(stage==='paused')return resume();
   if(stage==='access'){if(accessFrom==='result')showResult(false);else if(accessFrom==='rules')rules();else lobby();return}
   if(stage==='board'){if(lastView==='access')access();else if(lastView==='result')showResult(false);else if(lastView==='ceremony')ceremony();else if(lastView==='rules')rules();else lobby();return}
   if(stage==='rules'&&rulesOrigin==='access'){rulesOrigin='';access();return}
   if(stage==='rules'&&rulesOrigin==='board'){rulesOrigin='';showBoard(false,true);return}
   if(stage==='rules'&&rulesOrigin==='result'&&result){rulesOrigin='';showResult(false);return}
   if(['rules','result'].includes(stage)){if(loaded)lobby();else failure();return}
   if(['lobby','loading','fail','ceremony','closing'].includes(stage))bridge.back()
 }
 let rulesOrigin='';
 function openRules(){rulesOrigin=stage;rules()}
 async function action(a){
   if(stopped||pending||performance.now()<screenLock)return;
   if(a!=='play'&&a!=='ranked')buzz('select');
   switch(a){
     case 'access':access();break;
     case 'catalog':await catalog();break;
     case 'ranked':await play(true);break;
     case 'play':rulesOrigin='';await play(false);break;
     case 'all':case 'board':case 'me':
       if(stage==='rules'&&rulesOrigin==='board'){rulesOrigin='';showBoard(false,true)}else showBoard(a==='me');
       if(invalidated)refresh();break;
     case 'jump':jumpToMe();break;
     case 'quota':case 'rules':openRules();break;
     case 'invite':bridge.invite?.();break;
     case 'details':toggleDetails();break;
     case 'sound':muted=!muted;write('ambar_dr_muted',muted?'1':'0');runner.unlock();runner.setMuted(muted);$('[data-act="sound"]').outerHTML=sound();break;
     case 'back':back();break;
     case 'close':closeModal();break;
     case 'pause':pause();break;
     case 'resume':resume();break;
     case 'finish':runner.finish();break;
     case 'send':retryQueue();break;
     case 'nick':editName();break;
     case 'update':refresh();break;
     case 'retry':loadingView();await refresh(true);break;
     case 'final':lobby();break;
     case 'replay':if(stage==='ceremony'){runner.unlock();ceremony(true)}break;
     case 'cart':
       if(working||!bridge.openCart||cartState()!=='added')return;
       working=true;
       try{await bridge.openCart();invalidated=true}
       catch{notice(t('Не удалось открыть корзину','Could not open cart'))}finally{working=false}break;
     case 'claim':
       if(working||me.prize?.state!=='new'||!['unavailable','review'].includes(cartState())||!bridge.claim)return;working=true;
       try{const answer=await bridge.claim();if(answer.ok&&!stopped){me.prize.state=answer.state;syncGift();buzz('success')}}
       catch{notice(t('Не удалось отправить','Could not send'))}finally{working=false}break;
   }
 }
 function jump(){if(stage==='ride'){runner.jump();$('.dr-instruct')?.remove()}}
 listen(root,'pointerdown',e=>{if(!e.isPrimary||e.button>0||e.target.closest('button,input,form'))return;if(stage==='ride'){e.preventDefault();jump()}else if(stage==='result'||stage==='ceremony')skipMotion?.()});
 listen(root,'click',e=>{let b=e.target.closest('[data-act]');if(b&&!b.disabled)action(b.dataset.act)});
 listen(document,'keydown',e=>{if(e.defaultPrevented||stopped||!root.isConnected)return;if(e.key==='Escape'){e.preventDefault();back()}else if(stage==='ride'&&['Space','ArrowUp'].includes(e.code)&&!e.repeat){e.preventDefault();jump()}});
 const onHide=()=>{finishAnimation?.pause();if(stage==='ride'||stage==='countdown')pause();else runner.pause()};
 listen(document,'visibilitychange',()=>{if(document.hidden)onHide();else{if(!modal.firstChild)finishAnimation?.resume();if(stage==='lobby'||stage==='crash')runner.resume();invalidated=true;tick()}});
 listen(window,'blur',()=>{if(stage==='ride'||stage==='countdown')pause()});
 listen(window,'focus',()=>{invalidated=true;tick()});
 listen(window,'online',()=>{retryQueue();refresh(stage==='fail')});
 loadingView();const timer=setInterval(tick,500);
 const ready=refresh(true);
 return {ready,back,pause:onHide,resume:()=>{if(!modal.firstChild)finishAnimation?.resume();if(stage==='lobby'||stage==='crash')runner.resume();else if(stage==='paused')resume();invalidated=true;tick()},destroy(){
   if(stopped)return;stopped=true;version++;finishAnimation?.destroy();finishAnimation=null;lobbyClock?.destroy();lobbyClock=null;events.abort();clearInterval(timer);clearTimeout(alarm);for(const n of timers)clearTimeout(n);for(const n of tasks)cancelAnimationFrame(n);ro.disconnect();sceneResize.disconnect();unsubscribe?.();runner.destroy();bridge.destroy?.();root.remove()
 }}
}

