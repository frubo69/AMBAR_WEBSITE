// Directory, call journal and persistent tab bar. Rows reference staff IDs, never phone numbers.
function wireHub({root,host,profile,dial,$,$$,btn,ib,ava,icon,esc,day,now,role,lastSeen,duration,match,empty,motion,getData,signal,showRoom,closeOverlay,haptic,announce}){
 const tabs=[['contacts','Контакты','BookTab'],['calls','Звонки','PhoneTab'],['chats','Чаты','ChatTab']]
 let view='calls',missed=false,search='',last='',displayed='',latest=null
 const layout=$('.layout'),pane=$('.hubPane'),nav=$('.hubTabs')
 let external,scroll={contacts:0,calls:0}
 nav.innerHTML='<i class="tabLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+tabs.map(([tab,name,glyph])=>btn('tab:'+tab,name,`<span class="tabIcon">${icon(glyph,25)}<b hidden></b></span>${name}`,'hubTab',`data-tab="${tab}"`)).join('')+'</div>'
 // The count and label stay fixed while individual shapes settle into place.
 const handset=$('[data-tab=calls] .tabIcon svg',nav)
 handset.insertAdjacentHTML('beforeend','<path opacity="0" d="M14 7q3 0 3 3"/><path opacity="0" d="M14 3q7 0 7 7"/>')
 function playIcon(tab){
   const svg=$('[data-tab="'+tab+'"] .tabIcon svg',nav)
   if(!svg)return
   for(const a of svg.getAnimations({subtree:true}))a.cancel()
   const [first,second,third]=$$('path,circle',svg)
   const bounce=(el,transform,delay=0)=>motion(el,{transform},375,{delay,easing:'ease-out'})
   if(tab==='calls'){
     bounce(first,['rotate(0)','rotate(-15deg)','rotate(10deg)','rotate(-6deg)','rotate(3deg)','rotate(0)'])
     for(const [i,wave] of [second,third].entries()){
       motion(wave,{opacity:[0,1,1,0],transform:['scale(.55)','scale(1.05)']},270,{delay:40+i*65,easing:'ease-out'})
     }
   }else if(tab==='contacts'){
     bounce(first,['translateY(0)','translateY(-2px)','translateY(.6px)','translateY(0)'])
     bounce(second,['scale(1)','scale(1.08,.87)','scale(.97,1.08)','scale(1)'])
     bounce(third,['translateX(0)','translateX(2px)','translateX(-.6px)','translateX(0)'],65)
   }else{
     bounce(first,['scale(1)','scale(.84)','scale(1.10)','scale(.97)','scale(1)'])
     bounce(second,['scale(1)','scale(.72)','scale(1.19)','scale(.95)','scale(1)'],60)
   }
 }
 const thumb=wireTabLens({nav,signal,haptic})
 const enabled=(uid,kind='audio')=>!!(host.onCall&&host.canCall?.(uid,kind)&& (kind!=='video'||host.canVideo?.(uid)))
 const mark=(tab,n)=>{
   const badge=$('[data-tab="'+tab+'"] b',nav)
   if(!badge)return
   const value=n>999?'999+':String(n)
   if(badge.textContent!==value){badge.textContent=value;if(n>0)motion(badge,[{transform:'scale(.64)'},{transform:'scale(1.09)',offset:.7},{transform:'none'}],275)}
   badge.hidden=!(n>0)
 }
 function showTab(next,animate=true){
   const i=tabs.findIndex(([key])=>key===next)
   if(i<0)return
   const prev=tabs.findIndex(([key])=>key===view),before=view
   if(before!==next){
     if(before!=='chats')scroll[before]=$('.hubScroll')?.scrollTop||0
     search='';last='';displayed=''
   }
   const start=animate&&before!==next?nav.getBoundingClientRect():null
   view=next
   layout.dataset.view=view
   pane.hidden=view==='chats'
   if(pane.hidden){external?.setVisible?.(false)}
   thumb.select(i,animate,start)
   $$('.hubTab',nav).forEach(el=>el.setAttribute('aria-current',el.dataset.tab===view?'page':'false'))
   render()
   if(animate&&before!==next){
     const x=prev<i?19:-19
     const dest=view==='chats'?$('.inbox'):pane
     motion(dest,[{opacity:.42,transform:'translateX('+x+'px)'},{opacity:1,transform:'none'}],235)
   }
 }
 function update(unread){
   mark('chats',unread)
   render()
 }
 function actions(u){
   const defs=[['dm:'+u.id,'Написать','MessageCircle']]
   if(enabled(u.id))defs.push(['dial:'+u.id+':audio','Аудио','Phone'])
   
   return defs.map(([act,name,glyph])=>btn(act,name+' · '+u.name,icon(glyph,20),'ic hubQuick')).join('')
 }
 function render(){
   const data=getData();if(!data||signal.aborted)return
   const users=data.users.filter(u=>u.id!==data.me)
   const index=new Map(users.map(u=>[u.id,u]))
   const all=host.getCalls?.()||[]
   mark('calls',host.getMissedCount?.()??all.filter(c=>c.result==='missed'&&c.unread&&index.has(c.user)).length)
   if(view==='chats')return
   const log=view==='calls'?all.filter(c=>index.has(c.user)&&Number.isFinite(c.ts)).sort((a,b)=>b.ts-a.ts):[]
   const missedCount=log.filter(c=>c.result==='missed').length

   
   if(view==='calls'&&host.mountCalls){
     if(!latest){latest=document.createElement('div');latest.className='callMount';pane.append(latest);external=host.mountCalls(latest,{showContact:profile,onCall:dial,signal})}
     latest.hidden=false;external?.setVisible?.(true)
     for(const el of Array.from(pane.children))if(el!==latest)el.remove()
     displayed='external';return
   }
   if(latest){latest.hidden=true;external?.setVisible?.(false)}
   const isCalls=view==='calls',key=view
   const byName=u=>staffMatch(u,search,match)||match(role(u),search)
   const phoneRow=(c,u)=>{
     const video=c.kind==='video',out=c.direction==='out',bad=c.result==='missed'||c.result==='declined'
     const caption=({missed:'Пропущенный',cancelled:'Отменён',declined:'Отклонён'})[c.result]||(out?'Исходящий':'Входящий')
     const meta=caption+(c.result==='answered'&&c.duration>0?' · '+duration(c.duration):'')
     const kind=video?'video':'audio',target=enabled(c.user,kind)?btn('dial:'+u.id+':'+kind, (video?'Видеозвонок':'Позвонить')+' · '+u.name,icon(video?'HubVideo':'Phone',20),'ic hubQuick'):''
     const lead=ava(u,46)
     const copy=`${lead}<span class="col"><strong class="ell">${esc(u.name)}</strong><small class="ell">${icon(video?'HubVideo':out?'ArrowOut':'ArrowIn',14)+meta}</small></span><time>${now(c.ts)}</time>`
     return `<div class="hubLine ${bad?'lost':''}">${btn('contact:'+u.id,u.name+' · '+meta,copy,'hubPerson')}${target}</div>`
   }
   if(displayed!==key){
     for(const el of Array.from(pane.children))if(el!==latest)el.remove()
     displayed=key;last=''
     const hdr=
       '<span></span><h1>'+(isCalls?'Звонки':'Контакты')+'</h1>'+ib(isCalls?'directory':'newDirect',isCalls?'Выбрать контакт':'Новый чат',isCalls?'AddCall':'SquarePen','glass',21)
     pane.insertAdjacentHTML('beforeend',`<div class="hubHead">${hdr}</div>${'<label class="find hubFind">'+icon('Search',18)+'<input type="search" aria-label="'+(isCalls?'Поиск звонков':'Поиск контактов')+'" placeholder="Поиск" maxlength="160" autocomplete="off"></label>'}<div class="scroll hubScroll"></div>`)
     const input=$('.hubFind input')
     if(input){input.value=search;input.oninput=()=>{search=input.value;render();$('.hubScroll').scrollTop=0}}
   }
   let html='',date=''
   if(isCalls){
     const quick=data.users.find(u=>u.id===data.me)?.role==='star'?host.getQuickCall?.():null
     const fav=[...new Set([quick,...(host.getFavorites?.()||[])])].map(id=>index.get(id)).filter(Boolean)
     if(!search&&fav.length)html+='<section class="favs">'+fav.map(u=>{
       const item=btn('contact:'+u.id,u.name,ava(u,57).replace('ava ',u.online?'ava online ':'ava ')+'<span class="ell">'+esc(u.name)+'</span>','favorite')
       return u.id===quick&&enabled(u.id)&&!host.isCallActive?.()?'<div class="speedContact">'+item+btn('dial:'+u.id+':audio','Быстрый вызов · '+u.name,icon('Zap',14),'speedDial')+'</div>':item
     }).join('')+'</section>'
     if(log.length)html+=`<div class="callFilter ${missed?'onlyMissed':''}"><span class="filterLens" aria-hidden="true"></span>${btn('filterLog:all','Все звонки','Все','','aria-pressed="'+!missed+'"')}${btn('filterLog:missed','Пропущенные','Пропущенные'+(missedCount?' <b>'+missedCount+'</b>':''),'','aria-pressed="'+missed+'"')}</div>`
     for(const c of log){
       const u=index.get(c.user)
       if((!byName(u)||missed&&c.result!=='missed'))continue
       const group=day(c.ts)
       if(date!==group)html+='<h3 class="hubGroup">'+esc(date=group)+'</h3>'
       html+=phoneRow(c,u)
     }
     if(!date)html+=empty(search?'Ничего не найдено':missed?'Нет пропущенных звонков':'Пока нет звонков','Phone')+(!search&&!missed?btn('directory','Открыть контакты','Открыть контакты','directoryLink glass'):'')
   }else{
     if(!search)html+=accountRow(data.users.find(u=>u.id===data.me),{ava,btn,esc,icon})
     let letter=''
     for(const u of users.filter(byName).sort((a,b)=>a.name.localeCompare(b.name,'ru'))){
       const key=Array.from(u.name.trim())[0]?.toLocaleUpperCase()||'#'
       if(key!==letter)html+='<h3 class="hubGroup">'+esc(letter=key)+'</h3>'
       html+=`<div class="hubLine">${btn('contact:'+u.id,u.name,ava(u,45).replace('ava ',u.online?'ava online ':'ava ')+`<span class="col"><strong class="ell">${esc(u.name)}</strong><small class="ell">${esc(role(u))}${u.online?' · <span class="onlineText">в сети</span>':''}</small></span>`,'hubPerson')}${actions(u)}</div>`
     }
     if(!letter)html=empty(search?'Ничего не найдено':'Нет доступных контактов','UsersRound')
   }
   if(html!==last){
     const list=$('.hubScroll'),y=last?list.scrollTop:(scroll[view])
     const focus=document.activeElement,action=list.contains(focus)&&focus.dataset.action
     list.innerHTML=last=html;list.scrollTop=y
     if(action)$$('[data-action]',list).find(el=>el.dataset.action===action)?.focus({preventScroll:true})
   }
 }
 function reset(){
   thumb.reset()
   scroll={contacts:0,calls:0};search='';last='';missed=false;displayed=''
   if(latest){external?.destroy?.();latest.remove();latest=external=null}
 }
 function change(tab){
   playIcon(tab)
   if(tab===view&&!$('.layout.inside')){$(view==='chats'?'.rows':'.hubScroll')?.scrollTo({top:0,behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'});return}
   closeOverlay()
   if($('.layout.inside'))showRoom(null)
   haptic();showTab(tab)
 }
 function filter(k){
   const old=$('.callFilter')
   missed=k==='missed';render()
   const next=$('.callFilter')
   if(old!==next&&next){
     const x=missed?'-100%':'100%'
     motion($('.filterLens',next),[{transform:'translateX('+x+')'},{transform:'none'}],305)
     motion($('.hubScroll'),[{opacity:.69},{opacity:1}],215)
   }
 }
 signal.addEventListener('abort',reset,{once:true})
 return {showTab,change,filter,update,enabled,reset,render,page:()=>view}
}

