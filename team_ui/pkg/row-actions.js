// The folder pager has first refusal in gestures.js. Track just the row it yields.
function wireRowActions({root,signal,btn,esc,icon,haptic,reduced}){
 let active=null
 const returning=new WeakMap()
 const clamp=x=>Math.max(0,Math.min(1,x))
 const pitch=60,edge=10,diameter=50
 function markup(r,content,unread,editing){
   const key=esc(r.id)
   const action=(op,label,glyph,on=false)=>btn('swipe'+op+':'+r.id,label,
     '<span class="swContent"><span class="swCircle">'+icon(glyph,25)+'</span><span class="swTitle">'+label+'</span></span>',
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
 // Scalar spring, in seconds. Use an analytic step so a missed frame can't
 // destabilize the release. Only the small discs have a slight overshoot.
 function spring(){
   return {x:0,v:0}
 }
 function advance(s,target,dt,hz=2,bounce=false){
   const w=2*Math.PI*hz,delta=s.x-target
   const drag=bounce?w*.7:w,rate=bounce?Math.sqrt(w*w-drag*drag):0
   const decay=Math.exp(-drag*dt),sin=rate?Math.sin(rate*dt)/rate:dt,cos=Math.cos(rate*dt)
   s.x=target+decay*(delta*cos+(s.v+drag*delta)*sin)
   s.v=decay*(s.v*cos-(w*w*delta+drag*s.v)*sin)
   const eps=s.pixels ? .25 : .005
   if(dt>=1||Math.abs(s.x-target)<eps&&Math.abs(s.v)<eps*20){s.x=target;s.v=0;return false}
   return true
 }
 function init(el,dir){
   const row=el.closest('.swipeRow'),tray=row?.querySelector(dir>0?'.swActions.left':'.swActions.right')
   if(!tray)return null
   const old=returning.get(row)
   if(old){
     returning.delete(row)
     if(old.body.x>4)return old
     clear(old)
   }
   const buttons=[...tray.children].map(node=>({node,scale:spring(),alpha:spring()}))
   if(dir<0)buttons.reverse()
   const width=row.clientWidth,open=buttons.length*pitch+edge
   // Leave room for an ordinary 160 px reveal on the narrow split-view sidebar.
   const threshold=Math.max(open+20,.525*Math.max(320,width))
   const a={row,el,tray,buttons,dir,width,open,threshold,body:{...spring(),pixels:true},
     expansion:spring(),surface:spring(),target:0,armed:false,frame:0,last:performance.now()}
   row.classList.add('sliding')
   tray.classList.add('showing')
   return a
 }
 function clear(a){
   cancelAnimationFrame(a.frame)
   returning.delete(a.row)
   a.row.classList.remove('sliding')
   delete a.row.dataset.returning
   a.tray.classList.remove('showing')
   a.tray.removeAttribute('style')
   for(const {node} of a.buttons)node.removeAttribute('style')
   a.el.style.removeProperty('transform')
   a.el.style.removeProperty('--swFill')
 }
 function animate(a,immediate=false){
   if(a.frame&&!immediate)return
   if(immediate||reduced()){cancelAnimationFrame(a.frame);render(a,1);return}
   a.frame=requestAnimationFrame(now=>{
     const dt=Math.max(0,(now-a.last)/1000)
     render(a,dt)
   })
 }
 function render(a,dt){
   a.frame=0
   a.last=performance.now()
   if(!a.row.isConnected||signal.aborted)return clear(a)
   let moving=advance(a.body,a.target,dt)
   moving=advance(a.expansion,+a.armed,dt)||moving
   moving=advance(a.surface,+(a===active),dt,1.52)||moving
   const distance=Math.max(0,a.body.x),stretch=Math.max(0,distance-a.open)
   if(a!==active&&distance<=4)delete a.row.dataset.returning
   const progress=clamp(a.expansion.x)
   a.el.style.transform='translate3d('+a.dir*distance+'px,0,0)'
   a.el.style.setProperty('--swFill',a.surface.x)
   a.tray.style.width=distance+'px'
   for(let i=0;i<a.buttons.length;i++){
     const {node,scale,alpha}=a.buttons[i]
     const reveal=clamp((a.target-i*pitch-40)/30)
     const visible=i&&a.armed?0:reveal
     const dim=i?1-.7*clamp((a.target-a.open)/(a.threshold-a.open)):1
     moving=advance(scale,visible,dt,2,true)||moving
     moving=advance(alpha,visible*dim,dt,a.drag?4:2)||moving
     const extra=i?0:stretch+progress*Math.max(0,distance-stretch-2*edge-diameter)
     const shift=i?i*pitch+stretch:0
     node.style.transform='translate3d('+a.dir*shift+'px,0,0)'
     node.style.setProperty('--swScale',Math.max(0,scale.x))
     node.style.opacity=clamp(alpha.x)
     if(!i){
       node.style.width=pitch+extra+'px'
       node.style.setProperty('--swIconShift',a.dir*progress*extra/2+'px')
       node.style.setProperty('--swLabel',1-progress)
     }
   }
   if(moving)animate(a)
   else if(a!==active)clear(a)
 }
 function expose(a,open){
   a.drag=false
   a.armed=false
   delete a.row.dataset.armed
   delete a.row.dataset.returning
   a.row.classList.remove('dragging')
   a.tray.inert=!open
   a.tray.setAttribute('aria-hidden',String(!open))
   if(open){
     a.row.dataset.open=a.dir>0?'left':'right'
     a.el.setAttribute('aria-expanded','true')
   }else{
     delete a.row.dataset.open
     a.el.removeAttribute('aria-expanded')
   }
 }
 function settle(a,open,velocity=0,immediate=false){
   expose(a,open)
   a.target=open?a.open:0
   const delta=a.target-a.body.x
   a.body.v=velocity*delta>0?Math.sign(delta)*Math.min(Math.abs(velocity),Math.abs(delta)*12):0
   if(!open){
     active=null
     returning.set(a.row,a)
     if(a.body.x>4)a.row.dataset.returning=''
   }
   if(!a.frame)a.last=performance.now()
   animate(a,immediate)
 }
 function close(){
   if(!active)return false
   settle(active,false);return true
 }
 function start(d){
   if(active?.el!==d.chat)close()
   return !!d.chat.closest('.swipeRow')?.querySelector('.swActions')
 }
 function move(d,x){
   if(!d.sw){
     const a=active||init(d.chat,Math.sign(x))
     if(!a)return
     active=d.sw=a
     // Keep the live position and velocity, but don't count the unfinished
     // release as fresh finger travel towards the full-swipe command.
     d.base=a.target
     d.follow=Math.abs(a.body.x-a.target)>4
     d.wasOpen=!!a.row.dataset.open
     d.prev=0;d.speed=0;d.stamp=d.last||performance.now()
     expose(a,false)
     a.drag=true
     a.row.classList.add('dragging')
   }
   const a=d.sw
   if(a!==active)return
   const now=performance.now(),dx=x*a.dir
   d.speed=.4*d.speed+.6*(dx-d.prev)*1000/Math.max(10,now-d.stamp)
   d.prev=dx;d.stamp=now
   const raw=Math.max(0,d.base+dx)
   // Wheel momentum may reveal commands but must never execute one.
   const armed=!d.wheel&&raw>=a.threshold
   if(armed!==a.armed){
     a.armed=armed
     a.row.toggleAttribute('data-armed',armed)
     d.follow=true
     haptic()
   }
   a.target=armed?Math.max(.75*a.width,a.threshold)+Math.pow(raw-a.threshold,.7):Math.min(raw,a.threshold)
   if(!d.follow){
     a.body.x=a.target;a.body.v=0
     a.el.style.transform='translate3d('+a.dir*a.target+'px,0,0)'
   }
   if(!a.frame)a.last=now
   animate(a)
 }
 function end(d,cancel=false){
   const a=d.sw
   if(!a||active!==a)return
   if(!cancel&&a.armed&&a.row.isConnected){
     // Use the ordinary action route for permissions, undo and persistence.
     const primary=a.buttons[0].node
     if(primary.matches('.swRead,.swArchive'))primary.click()
     if(active===a)close()
     return
   }
   const velocity=performance.now()-d.stamp>85?0:d.speed
   const flick=!d.wheel&&Math.abs(velocity)>50&&Math.abs(d.prev)>=25
   const open=cancel?d.wasOpen:flick?velocity>0:a.target>a.open/2
   settle(a,open,velocity)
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
   const a=active=init(el,e.key==='ArrowRight'?1:-1)
   if(!a)return
   settle(a,true,0,true)
   a.tray.querySelector('button')?.focus({preventScroll:true})
 },{signal})
 root.addEventListener('pointerdown',e=>{if(active&&!active.row.contains(e.target))close()},{capture:true,signal})
 root.addEventListener('scroll',e=>{if(e.target.matches?.('.rows')&&!active?.drag)close()},{capture:true,signal})
 return {markup,start,move,end,close,intercept,
   reconcile(){
     if(!active||active.row.isConnected)return
     const old=active;active=null
     const el=Array.from(root.querySelectorAll('.swipeRow .chatRow[data-action^="room:"]')).find(el=>el.dataset.rid===old.el.dataset.rid)
     if(!el||!old.row.dataset.open)return
     const a=active=init(el,old.dir)
     if(a)settle(a,true,0,true)
   }
 }
}
