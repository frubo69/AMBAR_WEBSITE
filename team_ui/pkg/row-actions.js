// Distances stay in CSS pixels. Only the row under the pointer gets a transform.
function wireRowActions({root,signal,btn,esc,icon,haptic,reduced}){
 let active=null
 function markup(r,content,unread,editing){
   const key=esc(r.id)
   const action=(op,label,glyph,on=false)=>btn('swipe'+op+':'+r.id,label,
     '<span class="swCircle">'+icon(glyph,24)+'</span><span>'+label+'</span>',
     'swAction sw'+op,op==='Delete'?'':'aria-pressed="'+!!on+'"')
   const tray=(edge,items)=>'<div class="swActions '+edge+'" inert aria-hidden="true">'+items+'</div>'
   const left=editing?'':tray('left',
       action('Read',unread?'Прочесть':'Не читал',unread?'ReadChat':'UnreadChat',unread)+
       action('Pin',r.pinnedAt?'Открепить':'Закрепить',r.pinnedAt?'PinOff':'Pin',r.pinnedAt))
   const right=editing?'':tray('right',
       action('Mute',r.muted?'Со звуком':'Без звука',r.muted?'SoundOn':'SoundOff',r.muted)+
       action('Delete','Удалить','Trash2')+
       action('Archive',r.archived?'Вернуть':'В архив',r.archived?'BoxOut':'BoxIn',r.archived))
   return '<div class="swipeRow" data-key="'+key+'">'+left+right+content+'</div>'
 }
 function init(el){
   const row=el.closest('.swipeRow')
   if(!row||!row.querySelector('.swActions'))return null
   const unit=Math.max(54,Math.min(68,row.clientWidth*.17))
   row.style.setProperty('--swSize',unit+'px')
   return {row,el,unit,sides:[...row.querySelectorAll('.swActions')].map(tray=>({tray,buttons:[...tray.children]})),offset:0}
 }
 function paint(a,x,settled=false){
   const {row,el,unit,sides}=a
   const edge=x>0?1:x<0?-1:0,max=unit*(edge===1?2:3)+7
   const travel=Math.abs(x)
   const n=Math.min(travel,max)+Math.min(18,Math.max(0,travel-max)*.15)
   a.offset=edge*n
   const f=Math.min(1,n/46)
   row.classList.toggle('sliding',n>0)
   el.style.transform=n?'translate3d('+a.offset+'px,0,0)':''
   el.style.setProperty('--swFill',String(f))
   el.setAttribute('aria-expanded',String(!!(n&&settled)))
   if(settled&&edge)row.dataset.open=edge===1?'left':'right'
   else delete row.dataset.open
   sides.forEach(({tray,buttons},side)=>{
     const visible=edge===(side===0?1:-1)
     const locked=!visible||!settled
     if(tray.inert!==locked){tray.inert=locked;tray.setAttribute('aria-hidden',String(locked))}
     buttons.forEach((b,i)=>{
       const level=side?buttons.length-i-1:i
       const p=visible?Math.max(0,Math.min(1,(n-4-level*unit)/unit)):0
       const ease=p*p*(3-2*p)
       b.style.transform='translate3d('+((side?1:-1)*10*(1-ease))+'px,0,0) scale('+(0.15+.85*ease)+')'
       b.style.opacity=String(Math.min(1,p*1.9))
     })
   })
 }
 function settle(a,side){
   if(!a)return
   a.row.classList.remove('dragging')
   if(a.row.isConnected){
     paint(a,side>0?a.unit*2+7:side<0?-a.unit*3-7:0,true)
     if(!side)a.el.removeAttribute('aria-expanded')
   }
   if(!side&&a===active)active=null
 }
 function close(){
   if(!active)return false
   settle(active,0);return true
 }
 function start(d){
   if(active?.el!==d.chat)close()
   const a=active||init(d.chat)
   if(!a)return false
   active=d.sw=a
   d.base=a.offset
   a.row.classList.add('dragging')
   return true
 }
 function move(d,x){if(d.sw===active){d.dx=x;paint(d.sw,d.base+x)}}
 function end(d,cancel=false){
   if(!d.sw||active!==d.sw)return
   const a=d.sw,dist=a.offset
   const side=cancel?Math.sign(d.base):Math.abs(dist)<Math.max(36,a.unit*.7)?0:Math.sign(dist)
   if(!cancel&&side&&side!==Math.sign(d.base))haptic()
   settle(a,side)
 }
 function intercept(e){
   if(!active)return false
   if(active.row.contains(e.target)&&e.target.closest('.swAction'))return false
   if(e.target.closest('.swipeRow')===active.row){close();return true}
   close();return false
 }
 root.addEventListener('keydown',e=>{
   const el=e.target.closest('.chatRow[data-action^="room:"]')
   if(!el||!['ArrowLeft','ArrowRight','ContextMenu'].includes(e.key))return
   e.preventDefault();close()
   const a=active=init(el)
   if(!a)return
   settle(a,e.key==='ArrowRight'?1:-1)
   a.row.querySelector('.swActions:not([inert]) button')?.focus({preventScroll:true})
 },{signal})
 root.addEventListener('pointerdown',e=>{if(active&&!active.row.contains(e.target))close()},{capture:true,signal})
 root.addEventListener('scroll',e=>{if(e.target.matches?.('.rows')&&!active?.row.classList.contains('dragging'))close()},{capture:true,signal})
 return {markup,start,move,end,close,intercept,
   reconcile(){
     if(!active||active.row.isConnected)return
     const old=active;active=null
     const el=Array.from(root.querySelectorAll('.swipeRow .chatRow[data-action^="room:"]')).find(el=>el.dataset.rid===old.el.dataset.rid)
     if(!el||!old.row.dataset.open)return
     const a=active=init(el)
     if(a)settle(a,Math.sign(old.offset))
   }
 }
}
