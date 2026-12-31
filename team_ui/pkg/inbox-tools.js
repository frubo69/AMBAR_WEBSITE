
// Selection and undo belong to this particular inbox and authenticated actor.
// Keep the boundary of each conversation as it was when its row was selected.
function wireInboxTools({root,signal,btn,icon,esc,unreadCount,haptic,motion,reduced,rails,refreshList,act,confirm,
    setEditRooms,folder,title,cleared,announce,canChange,canPull}){
 const inbox=root.querySelector('.inbox'),rows=inbox.querySelector('.rows')
 const tools=inbox.querySelector('.roomTools'),undo=inbox.querySelector('.roomUndo')
 const picked=new Map()
 const item=r=>({room:r.id,before:r.messages.at(-1)?.id||0})
 const unread=r=>r.manualUnread||unreadCount(r)
 const on=(el,key,fn,opts={})=>el.addEventListener(key,fn,{...opts,signal})
 let visible=[],eligible=[],archived=false,editing=false,available=false,lastUndo,timer,confirmItems,pull,shown=false,collapsedEmpty=false,actor
 const read=tools.querySelector('[data-action=roomsRead]'),archive=tools.querySelector('[data-action=roomsArchive]'),remove=tools.querySelector('[data-action=roomsDelete]')
 function clearUndo(){
   clearTimeout(timer);lastUndo=null;undo.hidden=true
 }
 function reset(){
   clearUndo();picked.clear();confirmItems=null;pull=null;shown=false;collapsedEmpty=false
   ghost?.remove();ghost=null;inbox.style.zIndex=''
   rows.style.removeProperty('--pull')
   rows.classList.remove('hasArchive','pulling')
 }
 on(signal,'abort',reset)
 function update(user,editingNow,inArchive,list,hasArchive,availableRooms){
   if(actor!==user){reset();actor=user}
   visible=list;eligible=availableRooms;archived=inArchive;available=hasArchive
   if(!editingNow||editing!==editingNow){picked.clear();confirmItems=null}
   editing=editingNow
   if(lastUndo&&(editing||archived&&!lastUndo.restore))clearUndo()
   if(available&&visible.length)collapsedEmpty=false
   if(available&&!visible.length&&!collapsedEmpty)shown=true
   rows.classList.toggle('hasArchive',shown&&available)
   if(!available&&pull)settle(false)
   // Filters only change what is visible. Keep the original read boundary of each pick.
   if(picked.size){
     const ids=new Set(eligible.map(r=>r.id))
     for(const id of picked.keys())if(!ids.has(id))picked.delete(id)
   }
   const edit=inbox.querySelector('.editRooms')
   tools.classList.toggle('hasSelection',!!picked.size)
   if(picked.size)edit.dataset.count=String(picked.size)
   else delete edit.dataset.count
   if(!editing)return
   edit.setAttribute('aria-label',picked.size?'Готово · Выбрано чатов '+picked.size:'Готово')
   read.title=picked.size?'Прочитать':'Прочитать все'
   read.setAttribute('aria-label',read.title)
   read.disabled=picked.size?!eligible.some(r=>picked.has(r.id)&&unread(r)):!visible.some(unread)
   archive.textContent=archived?'Вернуть':'В архив'
   archive.setAttribute('aria-label',archive.textContent)
   archive.disabled=remove.disabled=!picked.size
 }
 function toggle(key){
   const r=visible.find(r=>r.id===key)
   if(!editing||!r)return
   if(picked.has(key))picked.delete(key)
   else if(picked.size>=200)return announce('Можно выбрать до 200 чатов')
   else picked.set(key,item(r))
   haptic();refreshList()
   const b=Array.from(rows.querySelectorAll('.chatRow')).find(n=>n.dataset.rid===key)
   if(!root.classList.contains('pointerInput'))b?.focus({preventScroll:true})
   if(picked.has(key))motion(b?.querySelector('.roomCheck'),[{opacity:.6},{opacity:1}],120)
 }
 function offerUndo(items,restore=false){
   clearUndo()
   lastUndo={items,restore}
   undo.querySelector('span').textContent=restore?'Возвращено · '+items.length:'В архиве · '+items.length
   undo.hidden=false
   motion(undo,[{opacity:0,transform:'translateY(12px)'},{opacity:1,transform:'none'}],205)
   timer=setTimeout(clearUndo,5500)
 }
 async function action(key){
   const undoing=key==='roomsUndo'
   if(undoing?!lastUndo:!editing)return
   const op=undoing?(lastUndo.restore?'archive':'restore'):key==='roomsRead'?'read':key==='roomsArchive'?(archived?'restore':'archive'):'hide'
   const items=undoing?lastUndo.items:key==='roomsDeleteConfirm'?confirmItems:
     op==='read'&&!picked.size?visible.filter(unread).map(item):[...picked.values()]
   if(!items?.length||!canChange(op,items))return
   if(items.length>200)return announce('За один раз можно выбрать до 200 чатов')
   if(key==='roomsDelete'){
     confirmItems=items
     confirm('Удалить чаты у себя?','roomsDeleteConfirm','Удалить','Выбрано чатов · '+items.length+'. История исчезнет только у вас. Вы останетесь в группах.')
     return
   }
   if(!await act('roomsAction',{action:op,items}))return
   cleared(op,items)
   setEditRooms(false)
   if(archived&&!eligible.length)folder(false)
   if(!undoing&&(op==='archive'||op==='restore')){
     if(op==='archive')hideArchive()
     offerUndo(items,op==='restore')
   }else clearUndo()
 }
 function archiveRow(hidden){
   const recent=hidden.slice().sort((a,b)=>(b.messages.at(-1)?.ts||0)-(a.messages.at(-1)?.ts||0))
   const names=recent.map(r=>esc(title(r))).join(', ')
   const count=recent.filter(unread).length
   const label='<span class="col"><strong>Архив</strong><span class="ell">'+names+'</span></span>'
   const open=btn('archiveList','Архив','<i>'+icon('BoxIn',26)+'</i>'+label+(count?'<b>'+count+'</b>':''),'archiveLine')
   const fold=btn('archiveHide','Скрыть архив',icon('ChevronUp',18),'archiveHide','title="Скрыть архив"')
   return '<div class="archiveSlot" data-key="@archive">'+open+fold+'</div>'
 }
 // Drag down at the top to reveal. Only a drag starting on the archive
 // itself folds it interactively, leaving normal list scrolling untouched.
 function reveal(){
   if(!available||!canPull()||shown)return
   collapsedEmpty=false;shown=true;rails.close();rows.classList.add('hasArchive');haptic()
 }
 function hideArchive(){
   shown=false;rows.classList.remove('hasArchive')
 }
 function dismiss(){
   if(!available||!shown)return
   if(rows.querySelector('.archiveSlot')?.contains(document.activeElement)){
     rows.querySelector('.chatRow')?.focus({preventScroll:true})
   }
   collapsedEmpty=!visible.length;hideArchive();haptic()
 }
 function settle(commit){
   const closing=pull?.closing
   pull=null;rows.classList.remove('pulling')
   if(commit)closing?dismiss():reveal()
   rows.style.removeProperty('--pull')
 }
 function start(x,y,target){
   if(!available||!canPull()||rows.scrollTop>0)return
   if(shown&&!target.closest('.archiveSlot'))return
   pull={x,y,amount:0,closing:shown}
 }
 function drag(x,y){
   if(!pull)return
   const dy=(y-pull.y)*(pull.closing?-1:1)
   if(!pull.moving){
     if(Math.max(Math.abs(x-pull.x),Math.abs(dy))<6)return
     if(dy<=0||Math.abs(x-pull.x)>dy*.85||rows.scrollTop>0)return settle(false)
     rails.close();rows.classList.add('pulling');pull.moving=true
   }
   pull.amount=Math.max(0,dy)
   const fraction=Math.min(1,pull.amount/(pull.closing?76:90))
   rows.style.setProperty('--pull',String(pull.closing?1-fraction:fraction))
   return true
 }
 function finish(cancel=false){
   if(pull)settle(!cancel&&pull.amount>=(pull.closing?28:54))
 }
 on(rows,'touchstart',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0];start(t.clientX,t.clientY,e.target)
 },{passive:true})
 on(rows,'touchmove',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0]
   if(drag(t.clientX,t.clientY)&&e.cancelable)e.preventDefault()
 },{passive:false})
 on(rows,'touchend',()=>finish())
 on(rows,'touchcancel',()=>finish(true))
 on(rows,'pointerdown',e=>{if(e.pointerType==='mouse'&&!e.button)start(e.clientX,e.clientY,e.target)})
 on(window,'pointermove',e=>{if(e.pointerType==='mouse'&&e.buttons===1)drag(e.clientX,e.clientY)})
 on(window,'pointerup',e=>{if(e.pointerType==='mouse')finish()})
 on(window,'pointercancel',e=>{if(e.pointerType==='mouse')finish(true)})
 on(window,'blur',()=>finish(true))
 on(window,'resize',()=>finish(true))
 on(rows,'focusin',e=>{if(e.target.matches('.archiveLine'))reveal()})
 on(rows,'wheel',e=>{
   if(e.ctrlKey||e.shiftKey||rows.scrollTop>0||Math.abs(e.deltaY)<=Math.abs(e.deltaX)*1.5)return
   if(e.deltaY<0)reveal()
   else if(shown&&canPull()&&(e.target.closest('.archiveSlot')||rows.scrollHeight<=rows.clientHeight)){
     if(e.cancelable)e.preventDefault()
     dismiss()
   }
 },{passive:false})
 on(rows,'scroll',()=>{
   if(!available||!shown||pull)return
   const height=rows.querySelector('.archiveSlot')?.offsetHeight
   if(height&&rows.scrollTop>=height){
     const y=rows.scrollTop
     rows.classList.add('pulling')
     hideArchive()
     rows.scrollTop=y-height
     rows.classList.remove('pulling')
   }
 },{passive:true})
 // Preserve the outgoing page as a non-interactive visual layer while the
 // same live list switches data. Clip both pages to the original column.
 let ghost
 function transition(next,change){
   ghost?.remove()
   if(reduced()||!inbox.offsetWidth)return change()
   const old=inbox.cloneNode(true),before=rows.scrollTop
   const clip=ghost=document.createElement('div')
   clip.className='archiveClip';clip.style.width=inbox.offsetWidth+'px'
   clip.append(old)
   old.inert=true
   old.setAttribute('aria-hidden','true')
   for(const b of old.querySelectorAll('[data-action],[data-rid]')){
     b.removeAttribute('data-action');b.removeAttribute('data-rid')
   }
   old.classList.add('archiveGhost')
   inbox.after(clip)
   old.querySelector('.rows').scrollTop=before
   change()
   // Keep the frame of the column still. Dim the outgoing content before
   // the new rows reach full contrast so two sets of labels never compete.
   const opts={easing:teamPageEase}
   clip.style.zIndex='0'
   inbox.style.zIndex='2'
   const leaving=motion(old,[{opacity:1},{opacity:0,transform:next?'translateX(-12px)':'translateX(12px)'}],305,opts)
   motion(inbox,[{opacity:0},{opacity:1}],305,opts)
   for(const el of inbox.children)motion(el,[{transform:next?'translateX(16px)':'translateX(-16px)'},{transform:'none'}],305,opts)
   const done=()=>{clip.remove();if(ghost===clip){ghost=null;inbox.style.zIndex=''}}
   if(leaving)leaving.finished.then(done,done)
   else done()
 }
 return {update,toggle,action,archiveRow,archiveVisible:empty=>shown||(empty&&!collapsedEmpty),offerUndo,hideArchive,dismiss,transition,selected:key=>picked.has(key)}
}

