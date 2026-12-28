// Only animate the active dialog's image. The chat and the caption stay where they are.
book.photoFlight=(()=>{
 let flight=null,route=''
 const reduced=window.matchMedia?.('(prefers-reduced-motion: reduce)')
 const enabled=node=>node?.animate&&!lowMotion()&&!document.hidden
 function stop(){
   const f=flight
   flight=null
   if(!f)return
   for(const a of f.tracks){
     a.onfinish=a.oncancel=null
     a.cancel()
   }
   f.past?.remove()
   f.zoom.classList.remove('as-photo-slide','as-photo-air')
   if(f.tile){
     f.tile.style.visibility=f.visibility
     Object.assign(f.img.style,{left:'',top:'',width:'',height:''})
   }
 }
 function reset(){stop();route=''}
 function finish(f){
   if(f!==flight)return
   stop()
   if(f.view.isConnected&&modal==='view')f.done?.()
 }
 function settle(){
   if(flight?.done)return false
   stop()
   return true
 }
 function interrupt(){if(flight)finish(flight)}
 reduced?.addEventListener?.('change',interrupt)
 window.addEventListener('resize',interrupt)
 function play(f,tracks,duration){
   flight=f
   f.tracks=[]
   try{
     for(const [node,frames,easing] of tracks){
       f.tracks.push(node.animate(f.done?frames.reverse():frames,{
         duration,fill:'both',easing:easing||'cubic-bezier(.23,.78,.24,1)'
       }))
     }
     f.tracks[0].onfinish=f.tracks[0].oncancel=()=>finish(f)
   }catch{finish(f)}
 }
 // Re-resolve by message + index on exit, even when the same picture occurs elsewhere.
 function source(){
   const i=viewer.i,src=viewer.images[i]
   if(!route||!src)return
   let tile
   if(route==='preview:'&&panel==='attach'){
     tile=stack.querySelectorAll('.as-check-photos img')[i]
     if(!tile?.getBoundingClientRect().width){
       const n=book.imgs?.indexOf(src)
       if(n>=0)tile=stack.querySelector('.as-thumbs [data-act="select:'+n+'"] img')
     }
   }else{
     const scope=route==='preview:'?'.as-strip':'.as-images'
     tile=stack.querySelector(scope+' [data-act="'+route+i+'"] img')
   }
   if(tile?.getAttribute('src')===src)return tile
 }
 const rect=(x,y,w,h)=>({x,y,w,h,r:x+w,b:y+h})
 const intersect=(a,b)=>{
   const x=Math.max(a.x,b.x),y=Math.max(a.y,b.y)
   return rect(x,y,Math.min(a.r,b.r)-x,Math.min(a.b,b.b)-y)
 }
 const corners=['TopLeft','TopRight','BottomRight','BottomLeft']
 function geometry(view,zoom,img,tile){
   if(!tile?.naturalWidth||!tile.naturalHeight||tile.getAttribute('src')!==img.getAttribute('src'))return
   const v=view.getBoundingClientRect()
   if(!v.width||!v.height)return
   const sx=view.clientWidth/v.width,sy=view.clientHeight/v.height
   function read(el){
     const a=el.getBoundingClientRect()
     return rect((a.left-v.left)*sx,(a.top-v.top)*sy,a.width*sx,a.height*sy)
   }
   const css=getComputedStyle(tile),border=parseFloat(css.borderTopWidth)||0,box=read(tile)
   const frame=rect(box.x+border,box.y+border,box.w-2*border,box.h-2*border)
   const radii=corners.map(k=>Math.max(0,(parseFloat(css['border'+k+'Radius'])||0)-border))
   let clip=frame
   // The next image in the three-photo stack overlaps the right edge of this one.
   if(tile.nextElementSibling?.tagName==='IMG'){
     const edge=read(tile.nextElementSibling).x
     if(edge>frame.x&&edge<frame.r)clip=rect(frame.x,frame.y,edge-frame.x,frame.h)
   }
   // The gallery, a scroll viewport or the composer can each mask part of the cell.
   for(let p=tile.parentElement;p&&p!==stack;p=p.parentElement){
     const style=getComputedStyle(p)
     if(style.overflowX==='visible'&&style.overflowY==='visible')continue
     const edge=read(p)
     clip=intersect(clip,edge)
     if(clip.w<2||clip.h<2)return
     corners.forEach((k,j)=>{
       const x=j===0||j===3?'x':'r',y=j<2?'y':'b'
       if(Math.abs(clip[x]-frame[x])>1||Math.abs(clip[y]-frame[y])>1)radii[j]=0
       if(Math.abs(clip[x]-edge[x])<1&&Math.abs(clip[y]-edge[y])<1)
         radii[j]=Math.max(radii[j],parseFloat(style['border'+k+'Radius'])||0)
     })
   }
   // Use the real object-fit pixels, including the 55% crop in a single-photo bubble.
   const nw=tile.naturalWidth,nh=tile.naturalHeight
   function place(bounds,fit,x=.5,y=.5){
     const scale=fit(bounds.w/nw,bounds.h/nh),w=nw*scale,h=nh*scale
     return rect(bounds.x+(bounds.w-w)*x,bounds.y+(bounds.h-h)*y,w,h)
   }
   const pos=css.objectPosition.split(' ').map(v=>parseFloat(v)/100)
   const cover=place(frame,Math.max,...pos),full=place(read(img),Math.min)
   const visible=intersect(full,read(zoom))
   if(visible.w<1||visible.h<1||clip.w<2||clip.h<2)return
   function key(box,mask,radius){
     const scale=box.w/full.w
     const px=values=>values.map(n=>Math.max(0,n)/scale+'px').join(' ')
     return {
       transform:'translate3d('+(box.x-full.x)+'px,'+(box.y-full.y)+'px,0) scale('+scale+')',
       clipPath:'inset('+px([mask.y-box.y,box.r-mask.r,box.b-mask.b,mask.x-box.x])+' round '+px(radius)+')'
     }
   }
   return {full,frames:[key(cover,clip,radii),key(full,visible,[0,0,0,0])]}
 }
 function fly(done){
   const view=over.querySelector('.as-view'),zoom=view?.querySelector('.as-zoom'),img=zoom?.querySelector('img')
   if(!img||!viewer)return done?.()
   const tile=source()
   if(!done)view.querySelector('b')?.setAttribute('aria-live','polite')
   if(!done&&tile)origin=tile.closest('button')||origin
   if(!enabled(img))return done?.()
   const f={view,zoom,img,done},g=geometry(view,zoom,img,tile)
   if(!g)return play(f,[[view,[{opacity:0},{opacity:1}]]],done?135:165)
   if(done)origin=tile.closest('button')||origin
   const {x,y,w,h}=g.full,bg=getComputedStyle(view).backgroundColor
   f.tile=tile
   f.visibility=tile.style.visibility
   tile.style.visibility='hidden'
   zoom.classList.add('as-photo-air')
   Object.assign(img.style,{left:x+'px',top:y+'px',width:w+'px',height:h+'px'})
   const tracks=[[img,g.frames],[view,[{backgroundColor:'transparent'},{backgroundColor:bg}]]]
   for(const bar of view.querySelectorAll(':scope > .as-line'))
     tracks.push([bar,[{opacity:0},{opacity:1}],done?'ease-out':'ease-in'])
   play(f,tracks,done?275:360)
 }
 function open(key){
   reset()
   route=/^(?:view:[0-9]+:|preview:)[0-9]+$/.test(key)?key.slice(0,key.lastIndexOf(':')+1):''
   fly()
 }
 function close(done){
   const f=flight
   if(f?.done)return
   if(f&&enabled(f.view)){
     // Keep both moving photos in place until the selected one lands (at most 65 ms).
     if(f.past){
       f.done=()=>fly(done)
       try{for(const a of f.tracks)a.playbackRate=4}catch{finish(f)}
       return
     }
     f.done=done
     if(!f.tracks[0].currentTime)return finish(f)
     try{for(const a of f.tracks)a.reverse()}catch{finish(f)}
     return
   }
   stop()
   fly(done)
 }
 function step(dir){
   if(modal!=='view'||!viewer||viewer.images.length<2||!settle())return
   const view=over.querySelector('.as-view'),zoom=view?.querySelector('.as-zoom'),past=zoom?.querySelector('img')
   if(!past)return
   const count=viewer.images.length,i=(viewer.i+count+dir)%count
   if(!viewer.images[i])return
   viewer.i=i
   view.querySelector('b').textContent=(i+1)+' / '+count
   zoom.classList.remove('as-big')
   zoom.scrollLeft=zoom.scrollTop=0
   const slide=enabled(past)&&zoom.clientWidth>0
   const img=slide?document.createElement('img'):past
   img.draggable=false
   img.alt=l('Фото','Photo')+' '+(i+1)
   img.src=viewer.images[i]
   if(!slide)return
   const distance=dir*(zoom.clientWidth+12)
   zoom.classList.add('as-photo-slide')
   past.classList.add('as-photo-past')
   past.setAttribute('aria-hidden','true')
   zoom.prepend(img)
   const shift=x=>({transform:'translate3d('+x+'px,0,0)'})
   play({view,zoom,past},[[img,[shift(distance),shift(0)]],[past,[shift(0),shift(-distance)]]],260)
 }
 return {open,step,close,settle,reset}
})()
