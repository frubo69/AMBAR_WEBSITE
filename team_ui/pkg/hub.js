// Directory, call journal and persistent tab bar. Rows reference staff IDs, never phone numbers.
function teamPlaceholder(icon,view){
 const chat=view==='chats'
 const glyph=chat?'ChatTab':view==='calls'?'PhoneTab':'BookTab'
 return '<div class="teamPlaceholder">'+icon(glyph,18)+(chat?'Выберите чат':'Выберите контакт')+'</div>'
}

function wireHub({root,host,exitButton,profile,dial,$,$$,btn,ib,ava,icon,esc,day,now,role,lastSeen,duration,match,empty,motion,getData,signal,showRoom,closeOverlay,haptic,announce}){
 const tabs=[['contacts','Контакты','BookTab'],['calls','Звонки','PhoneTab'],['chats','Чаты','ChatTab']]
 let view='calls',missed=false,search='',last='',displayed='',latest=null
 const layout=$('.layout'),pane=$('.hubPane'),nav=$('.hubTabs'),dock=$('.hubDock'),account=$('.accountDock'),detail=$('.hubDetail')
 let selected=null
 function markContact(){
   const previous=pane.querySelector('.hubPerson[aria-current=true]')
   const candidates=selected?$$('.hubPerson',pane).filter(el=>el.dataset.action==='contact:'+selected.id):[]
   const active=candidates.find(el=>el.dataset.call===selected?.stamp)
     ||candidates[0]
   if(active===previous)return
   previous?.removeAttribute('aria-current')
   active?.setAttribute('aria-current','true')
 }
 // Only lock the list when the detail actually covers it. The CSS
 // container query controls both layout and focus after a rotation.
 function resize(){
   settleSection()
   if(!selected)return
   const compact=!detail.clientWidth
   if(compact&&(dock.contains(document.activeElement)||pane.contains(document.activeElement))){
     selected.screen.focus({preventScroll:true})
   }
   pane.inert=dock.inert=compact
 }
 function selectContact(id,origin,screen){
   selected=id?{id,stamp:origin?.dataset.call,screen}:null
   detail.inert=!!selected
   if(selected){
     detail.setAttribute('aria-hidden','true')
     resize()
   }else{
     pane.inert=dock.inert=false
     detail.removeAttribute('aria-hidden')
   }
   markContact()
 }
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
 // Keep both segments mounted while the list changes. Pointer capture, focus
 // and the optical map survive incoming calls and rapid changes of direction.
 const callFilter=document.createElement('div')
 callFilter.className='callFilter'
 callFilter.setAttribute('role','group')
 callFilter.setAttribute('aria-label','Показать звонки')
 callFilter.innerHTML='<i class="tabLens filterLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   btn('filterLog:all','Все звонки','<span>Все</span>')+btn('filterLog:missed','Пропущенные','Пропущенные<b hidden></b>')+'</div>'
 const filterThumb=wireTabLens({nav:callFilter,signal,haptic,initial:0,scrollable:true})
 const segments=$$('button',callFilter),badge=$('b',callFilter)
 const callTop=document.createElement('div'),callRows=document.createElement('div')
 callTop.className='callTop'
 callTop.append(callFilter)
 callRows.className='callRows'
 let order='name'

 const enabled=(uid,kind='audio')=>!!(host.onCall&&host.canCall?.(uid,kind)&& (kind!=='video'||host.canVideo?.(uid)))
 const mark=(tab,n)=>{
   const badge=$('[data-tab="'+tab+'"] b',nav)
   if(!badge)return
   const value=n>999?'999+':String(n)
   if(badge.textContent!==value){badge.textContent=value;if(n>0)motion(badge,[{transform:'scale(.64)'},{transform:'scale(1.09)',offset:.7},{transform:'none'}],275)}
   badge.hidden=!(n>0)
 }
 // Share only the two moving surfaces between sections. Labels and controls
 // stay in their native layout, including horizontally scrolled folders.
 const reducedTabs=matchMedia('(prefers-reduced-motion: reduce)')
 const inbox=$('.inbox')
 let moving=[],skin,tail
 function settleSection(){
   for(const a of moving)a.cancel()
   moving=[]
   skin?.remove();tail?.remove()
   skin=tail=null
 }
 function readRail(section){
   const rail=$(section==='chats'?'.folderScroll':section==='calls'?'.callFilter':'.contactFilter',section==='chats'?inbox:pane)
   if(!rail||rail.closest('.hubScroll')?.scrollTop>4)return
   // On a quick reversal start at the currently painted edges.
   const surface=skin||rail,box=surface.getBoundingClientRect()
   if(!box.width)return
   const selection=skin?skin.firstElementChild:$('[aria-pressed=true]',rail)
   const pill=selection?.getBoundingClientRect()
   const side=tail||$('.folderNew,.orderLabel',rail.parentElement)
   const all=$('.tabItems button:first-child > span',rail)
   const label=all?.getBoundingClientRect()
   return {rail,box,side,button:side?.getBoundingClientRect(),alpha:side?+getComputedStyle(side).opacity:0,
     all,label:label?.left>=box.left&&label.right<=box.right?label:null,
     pill:pill?.width&&pill.left>=box.left-1&&pill.right<=box.right+1?pill:null}
 }
 function glideSection(before,direction){
   const dest=view==='chats'?inbox:pane
   if(!dest.clientWidth||displayed==='external')return
   function play(el,frames,duration,extra){
     const a=motion(el,frames,duration,extra)
     if(a)moving.push(a)
     return a
   }
   const after=readRail(view)
   const fade=(el,dx,ms,opacity=.18)=>play(el,[
     {opacity,transform:'translateX('+direction*dx+'px)'},{opacity:1,transform:'none'}
   ],ms,{easing:teamPageEase})
   // Search, back, divider and dock stay stationary. Only changed content enters.
   fade($('h1',dest),6,265)
   fade($('.listAction svg,.newChat svg',dest),4,210)
   fade($('.editRooms',dest),3,225)
   fade($('.invShelf',dest),9,290)
   const rows=fade($('.rows,.callRows,.contactRows',dest),12,315,.24)
   const tidy=a=>{if(moving.includes(a))settleSection()}
   if(!before||!after||Math.abs(after.box.top-before.box.top)>5||Math.abs(after.box.left-before.box.left)>1){
     if(after)fade($('.tabItems',after.rail),7,240)
     if(rows)rows.onfinish=()=>tidy(rows)
     return
   }
   const {rail,box,pill,side,all,label}=after
   const parent=rail.parentElement.getBoundingClientRect()
   const place=(el,rect)=>{
     el.style.cssText='left:'+(rect.left-parent.left)+'px;top:'+(rect.top-parent.top)+'px;width:'+rect.width+'px;height:'+rect.height+'px'
     el.setAttribute('aria-hidden','true')
     rail.before(el)
   }
   // The auxiliary circle folds into the widening edge, and separates on return.
   if(before.button?.width&&before.alpha&&!side){
     tail=document.createElement('span')
     tail.className='railTail glass'
     tail.innerHTML=$(':scope > svg,:scope > span > svg',before.side)?.outerHTML||''
     place(tail,before.button)
     play(tail,[{opacity:before.alpha,transform:'none'},{opacity:0,transform:'scale(.56)'}],115,{fill:'forwards'})
   }else if(side&&before.alpha<1){
     play(side,[{opacity:before.alpha,transform:'scale('+(before.alpha*.35+.65)+')'},{opacity:1,transform:'none'}],230,{delay:50,fill:'backwards'})
   }else if(side)fade($(':scope > svg,:scope > span > svg',side),4,190)
   skin=document.createElement('div')
   skin.className='railSkin glass'
   place(skin,box)
   const timing={easing:teamPageEase,fill:'both'}
   const width=rect=>({width:rect.width+'px'})
   const travel=play(skin,[width(before.box),width(box)],325,timing)
   if(before.pill||pill){
     const thumb=document.createElement('i')
     skin.append(thumb)
     const edge=r=>({...width(r||pill||before.pill),left:((r||pill||before.pill).left-box.left)+'px',opacity:r?1:0})
     play(thumb,[edge(before.pill),edge(pill)],325,timing)
   }
   // «Все» is shared by all three sections. Match the text itself, since
   // the badges and the surrounding buttons have different intrinsic widths.
   if(before.label&&label){
     const dx=before.label.left-label.left
     play(all,[{transform:'translateX('+dx+'px)'},{transform:'none'}],325,timing)
     play($('b',all.parentElement),[{opacity:0,transform:'translateX('+dx+'px)'},{opacity:1,transform:'none'}],325,timing)
   }else fade(all,6,245)
   if(travel)travel.onfinish=()=>tidy(travel)
   else settleSection()
 }
 // An immediate gesture always belongs to the real controls, never the motion layer.
 const interrupt=e=>{
   if(moving.length&&(inbox.contains(e.target)||pane.contains(e.target)))settleSection()
 }
 for(const type of ['pointerdown','keydown','scroll'])layout.addEventListener(type,interrupt,{capture:true,passive:true,signal})
 reducedTabs.addEventListener('change',settleSection,{signal})
 function showTab(next,animate=true){
   const i=tabs.findIndex(([key])=>key===next)
   if(i<0)return
   const prev=tabs.findIndex(([key])=>key===view),before=view
   const glide=animate&&before!==next&&!reducedTabs.matches
   const from=glide&&readRail(before)
   if(before!==next||!animate)settleSection()
   if(before!==next){
     if(before==='calls')filterThumb.reset()
     if(before==='contacts')contactThumb.reset()
     if(before!=='chats')scroll[before]=$('.hubScroll')?.scrollTop||0
     search='';last='';displayed=''
   }
   const start=animate&&before!==next?dock.getBoundingClientRect():null
   view=next
   layout.dataset.view=view
   // The app owns the layout of an externally mounted call journal.
   const builtIn=view==='contacts'||view==='calls'&&!host.mountCalls&&!host.openCallProfile
   layout.classList.toggle('withList',builtIn)
   detail.innerHTML=builtIn?teamPlaceholder(icon,view):''
   pane.hidden=view==='chats'
   if(pane.hidden){external?.setVisible?.(false)}
   thumb.select(i,animate,start)
   $$('.hubTab',nav).forEach(el=>el.setAttribute('aria-current',el.dataset.tab===view?'page':'false'))
   render()
   if(glide)glideSection(from,prev<i?1:-1)
 }
 function update(unread){
   mark('chats',unread)
   render()
 }
 function sortContacts(a,b){
   if(order==='online'&&!!a.online!==!!b.online)return a.online?-1:1
   if(order==='role'){
     const diff=role(a).localeCompare(role(b),'ru')
     if(diff)return diff
   }
   return a.name.localeCompare(b.name,'ru')
 }
 // Keep the live counts and selection separate from the sorted rows.
 const contactFilter=document.createElement('div')
 contactFilter.className='contactFilter glass'
 contactFilter.setAttribute('role','group')
 contactFilter.setAttribute('aria-label','Показать контакты')
 contactFilter.innerHTML='<i class="tabLens filterLens" aria-hidden="true"><canvas></canvas></i><div class="tabItems">'+
   ['Все','В сети'].map((text,i)=>'<button type="button" data-directory="'+i+'"><span>'+text+'</span><b></b></button>').join('')+'</div>'
 const contactThumb=wireTabLens({nav:contactFilter,signal,haptic,initial:0,scrollable:true})
 const filters=$$('button',contactFilter)
 let onlineOnly=false
 filters.forEach((button,i)=>{
   button.onclick=()=>{
     if(view!=='contacts'||onlineOnly===!!i)return
     onlineOnly=!!i
     contactThumb.select(i,true)
     render()
     $('.hubScroll').scrollTop=0
     haptic()
   }
 })
 function mountDirectory(list){
   list.innerHTML=`<div class="contactTop">
     <div class="contactTools">
       <label class="orderLabel glass">
         <svg viewBox="0 0 24 24" width="21" height="21" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M7 20V4m-4 4 4-4 4 4m6-4v16m-4-4 4 4 4-4"/></svg>
         <select class="contactOrder" aria-label="Сортировка контактов">
           <option value="name">По имени</option>
           <option value="online">Сначала в сети</option>
           <option value="role">По роли</option>
         </select>
       </label>
     </div></div>
     <div class="contactRows"></div>`
   $('.contactTools',list).prepend(contactFilter)
   const control=$('.contactOrder',list)
   control.value=order
   const caption=()=>{
     control.parentNode.title='Сортировка · '+control.selectedOptions[0].textContent
     control.parentNode.classList.toggle('sorted',order!=='name')
   }
   caption()
   control.onchange=()=>{
     order=control.value
     caption()
     render()
     list.scrollTop=0
     motion($('.contactRows',list),[{opacity:.62},{opacity:1}],160)
   }
 }
 function render(){
   const data=getData();if(!data||signal.aborted)return
   updateAccountButton(account,data.users.find(u=>u.id===data.me),ava)
   const users=data.users.filter(u=>u.id!==data.me)
   const index=new Map(users.map(u=>[u.id,u]))
   const all=host.getCalls?.()||[]
   mark('calls',host.getMissedCount?.()??all.filter(c=>c.result==='missed'&&c.unread&&index.has(c.user)).length)
   if(view==='chats')return
   const log=view==='calls'?all.filter(c=>index.has(c.user)&&Number.isFinite(c.ts)).sort((a,b)=>b.ts-a.ts):[]
   const missedCount=log.filter(c=>c.result==='missed').length

   
   if(view==='calls'&&host.mountCalls){
     if(!latest){latest=document.createElement('div');latest.className='callMount';pane.append(latest);external=host.mountCalls(latest,{showContact:profile,onCall:dial,signal,leaveSection:host.leaveSection})}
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
     const kind=video?'video':'audio',target=enabled(c.user,kind)?btn('dial:'+u.id+':'+kind, (video?'Видеозвонок':'Позвонить')+' · '+u.name,icon(video?'CallCamera':'CallHandset',20),'ic hubQuick'):''
     const copy=`${ava(u,52)}<span class="col">
       <span class="row"><strong class="ell">${esc(u.name)}</strong><time>${now(c.ts)}</time></span>
       <small>${icon(video?'CallCamera':out?'ArrowOut':'ArrowIn',15)}<span class="ell">${esc(meta)}</span></small>
     </span>`
     return `<div class="hubLine ${bad?'lost':''}">${btn('contact:'+u.id,u.name+' · '+meta,copy,'hubPerson','data-call="'+c.ts+'"')}${target}</div>`
   }
   if(displayed!==key){
     for(const el of Array.from(pane.children))if(el!==latest)el.remove()
     displayed=key;last=''
     const hdr=
       (exitButton||'<span></span>')+'<h1>'+(isCalls?'Звонки':'Контакты')+'</h1>'+ib(isCalls?'directory':'newDirect',isCalls?'Выбрать контакт':'Новый чат',isCalls?'AddCall':'SquarePen','listAction',21)
     pane.insertAdjacentHTML('beforeend',`<div class="hubHead">${hdr}</div>${'<label class="find hubFind">'+icon('Search',18)+'<input type="search" aria-label="'+(isCalls?'Поиск звонков':'Поиск контактов')+'" placeholder="Поиск" maxlength="160" autocomplete="off" enterkeyhint="search" spellcheck="false"></label>'}<div class="scroll hubScroll"></div>`)
     if(isCalls)$('.hubScroll').append(callTop,callRows)
     else mountDirectory($('.hubScroll'))
     const input=$('.hubFind input')
     if(input){input.value=search;input.oninput=()=>{search=input.value;render();$('.hubScroll').scrollTop=0}}
   }
   let html='',date=''
   if(isCalls){
     callTop.hidden=callFilter.hidden=!log.length
     segments[0].setAttribute('aria-pressed',String(!missed))
     segments[1].setAttribute('aria-pressed',String(missed))
     badge.hidden=!missedCount
     const count=missedCount>999?'999+':String(missedCount)
     if(badge.textContent!==count){
       badge.textContent=count
       segments[1].setAttribute('aria-label',missedCount?'Пропущенные, '+missedCount:'Пропущенные')
     }
     for(const c of log){
       const u=index.get(c.user)
       if((!byName(u)||missed&&c.result!=='missed'))continue
       const group=day(c.ts)
       if(date!==group)html+='<h3 class="hubGroup">'+esc(date=group)+'</h3>'
       html+=phoneRow(c,u)
     }
     if(!date)html+=empty(search?'Ничего не найдено':missed?'Нет пропущенных звонков':'Пока нет звонков','Phone')+(!search&&!missed?btn('directory','Открыть контакты','Открыть контакты','directoryLink glass'):'')
   }else{
     $('.contactTop').hidden=!!search
     filters.forEach((button,i)=>{
       button.setAttribute('aria-pressed',String(onlineOnly===!!i))
       const count=i?users.filter(u=>u.online).length:users.length
       const badge=$('b',button)
       if(badge.textContent!==String(count))badge.textContent=String(count)
     })
     // Searching always spans the whole directory, even with the online filter selected.
     const people=users.filter(u=>byName(u)&&(search||!onlineOnly||u.online)).sort(sortContacts)
     let letter=''
     for(const u of people){
       // Retain alphabetical landmarks in longer directories.
       if(order==='name'&&!search&&people.length>12){
         const key=Array.from(u.name.trim())[0]?.toLocaleUpperCase()||'#'
         if(key!==letter)html+='<h3 class="hubGroup">'+esc(letter=key)+'</h3>'
       }
       const label=[u.name,role(u),u.online?'в сети':''].filter(Boolean).join(' · ')
       const lead=ava(u,50).replace('ava ',u.online?'ava online ':'ava ')
       const copy=lead+'<span class="col"><strong class="ell">'+esc(u.name)+'</strong><small class="ell">'+esc(role(u))+'</small></span>'
       html+='<div class="hubLine">'+btn('contact:'+u.id,label,copy,'hubPerson')+'</div>'
     }
     if(!people.length)html=empty(search?'Ничего не найдено':onlineOnly?'Сейчас никого нет в сети':'Нет доступных контактов','UsersRound')
   }
   if(html!==last){
     const list=$('.hubScroll'),y=last?list.scrollTop:(scroll[view])
     const rows=isCalls?callRows:$('.contactRows',list)
     const focus=document.activeElement,action=rows.contains(focus)&&focus.dataset.action
     rows.innerHTML=last=html;list.scrollTop=y
     if(action)$$('[data-action]',rows).find(el=>el.dataset.action===action)?.focus({preventScroll:true})
   }
   if(selected)markContact()
 }
 function reset(){
   settleSection()
   selected=null;order='name'
   thumb.reset()
   filterThumb.select(0,false)
   onlineOnly=false;contactThumb.select(0,false)
   callRows.replaceChildren()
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
   const next=k==='missed'
   if(next===missed||view!=='calls')return
   missed=next
   filterThumb.select(Number(missed),true)
   render()
   motion(callRows,[{opacity:.69},{opacity:1}],215)
 }
 signal.addEventListener('abort',reset,{once:true})
 return {showTab,change,filter,update,enabled,reset,render,selectContact,resize,page:()=>view}
}

