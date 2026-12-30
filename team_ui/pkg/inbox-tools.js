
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
 let visible=[],archived=false,editing=false,available=false,lastUndo,timer,confirmItems,pull,shown=false,actor
 const read=tools.querySelector('[data-action=roomsRead]'),archive=tools.querySelector('[data-action=roomsArchive]'),remove=tools.querySelector('[data-action=roomsDelete]')
 function clearUndo(){
   clearTimeout(timer);lastUndo=null;undo.hidden=true
 }
 function reset(){
   clearUndo();picked.clear();confirmItems=null;pull=null;shown=false
   ghost?.remove();ghost=null;inbox.style.zIndex=''
   rows.style.removeProperty('--pull')
   rows.classList.remove('hasArchive','pulling')
 }
 on(signal,'abort',reset)
 function update(user,editingNow,inArchive,list,hasArchive){
   if(actor!==user){reset();actor=user}
   visible=list;archived=inArchive;available=hasArchive
   if(!editingNow||editing!==editingNow){picked.clear();confirmItems=null}
   editing=editingNow
   if(lastUndo&&(editing||archived&&!lastUndo.restore))clearUndo()
   if(!archived&&!visible.length&&available)shown=true
   rows.classList.toggle('hasArchive',shown&&available)
   if(!available&&pull)settle(false)
   if(!editing)return
   const ids=new Set(visible.map(r=>r.id))
   for(const id of picked.keys())if(!ids.has(id))picked.delete(id)
   read.textContent=picked.size?'Прочитать':'Прочитать все'
   read.disabled=!visible.some(r=>(!picked.size||picked.has(r.id))&&unread(r))
   archive.textContent=archived?'Вернуть':'В архив'
   for(const b of [archive,read])b.setAttribute('aria-label',b.textContent)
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
   if(picked.has(key))motion(b?.querySelector('.roomCheck'),[{transform:'scale(.64)'},{transform:'scale(1.1)',offset:.65},{transform:'none'}],260)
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
   if(archived&&!visible.length)folder(false)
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
   return btn('archiveList','Архив','<i>'+icon('BoxIn',26)+'</i>'+label+(count?'<b>'+count+'</b>':''),'archiveLine')
 }
 // The row unfolds under the header. Scroll up to tuck it away again.
 function reveal(){
   if(!available||!canPull()||shown)return
   shown=true;rails.close();rows.classList.add('hasArchive');haptic()
 }
 function hideArchive(){
   shown=false;rows.classList.remove('hasArchive')
 }
 function settle(open){
   pull=null;rows.classList.remove('pulling')
   if(open)reveal()
   rows.style.removeProperty('--pull')
 }
 function start(x,y){
   if(!available||!canPull()||shown||rows.scrollTop>0)return
   pull={x,y,amount:0}
 }
 function drag(x,y){
   if(!pull)return
   const dy=y-pull.y
   if(!pull.amount){
     if(Math.max(Math.abs(x-pull.x),Math.abs(dy))<6)return
     if(dy<=0||Math.abs(x-pull.x)>dy*.85||rows.scrollTop>0)return settle(false)
     rails.close();rows.classList.add('pulling')
   }
   pull.amount=Math.max(0,dy)
   rows.style.setProperty('--pull',Math.min(1,pull.amount/90))
   return true
 }
 function finish(cancel=false){
   if(pull)settle(!cancel&&pull.amount>=54)
 }
 on(rows,'touchstart',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0];start(t.clientX,t.clientY)
 },{passive:true})
 on(rows,'touchmove',e=>{
   if(e.touches.length!==1)return finish(true)
   const t=e.touches[0]
   if(drag(t.clientX,t.clientY)&&e.cancelable)e.preventDefault()
 },{passive:false})
 on(rows,'touchend',()=>finish())
 on(rows,'touchcancel',()=>finish(true))
 on(rows,'pointerdown',e=>{if(e.pointerType==='mouse'&&!e.button)start(e.clientX,e.clientY)})
 on(window,'pointermove',e=>{if(e.pointerType==='mouse'&&e.buttons===1)drag(e.clientX,e.clientY)})
 on(window,'pointerup',e=>{if(e.pointerType==='mouse')finish()})
 on(window,'pointercancel',e=>{if(e.pointerType==='mouse')finish(true)})
 on(rows,'focusin',e=>{if(e.target.matches('.archiveLine'))reveal()})
 on(rows,'wheel',e=>{
   if(!e.ctrlKey&&!e.shiftKey&&e.deltaY<0&&-e.deltaY>Math.abs(e.deltaX)*1.5&&rows.scrollTop<=0)reveal()
 },{passive:true})
 on(rows,'scroll',()=>{
   if(available&&shown&&rows.scrollTop>90){
     const y=rows.scrollTop
     rows.classList.add('pulling')
     hideArchive()
     rows.scrollTop=y-76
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
   const off='translateX(100%)',behind='translateX(-16%)'
   const opts={easing:'cubic-bezier(.22,.74,.22,1)'}
   clip.style.zIndex=next?'0':'2'
   inbox.style.zIndex=next?'2':'0'
   const leaving=motion(old,[{transform:'none'},{transform:next?behind:off,opacity:next ? .72 : 1}],295,opts)
   motion(inbox,[{clipPath:next?'inset(0 0 0 100%)':'inset(0)',opacity:next?1:.72},{clipPath:'inset(0)',opacity:1}],295,opts)
   for(const el of inbox.children)motion(el,[{transform:next?off:behind},{transform:'none'}],295,opts)
   const done=()=>{clip.remove();if(ghost===clip){ghost=null;inbox.style.zIndex=''}}
   if(leaving)leaving.finished.then(done,done)
   else done()
 }
 return {update,toggle,action,archiveRow,offerUndo,hideArchive,transition,selected:key=>picked.has(key)}
}

