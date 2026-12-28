// Text only. The actual row is committed immediately. All movement is optional.
book.sendFlow=(()=>{
 let finish
 const stop=()=>finish?.()
 const move=(x,y)=>'translate3d('+x+'px,'+y+'px,0)'
 const curve='cubic-bezier(.22,.78,.21,1)'
 function before(){
   stop()
   const f=log(),el=field()
   if(!el?.animate||!f||lowMotion()||document.hidden)return
   const frame=ui.getBoundingClientRect()
   if(!frame.width||!frame.height)return
   const sx=ui.clientWidth/frame.width,sy=ui.clientHeight/frame.height
   function read(node){
     const r=node.getBoundingClientRect()
     return {x:(r.left-frame.left)*sx,y:(r.top-frame.top)*sy,w:r.width*sx,h:r.height*sy}
   }
   const src=read(el),prev=[],edge=read(f),pin=atEnd(f)
   if(pin)for(let n=f.lastElementChild;n&&prev.length<20;n=n.previousElementSibling){
     const r=read(n)
     prev.push([n,r.y])
     if(r.y+r.h<edge.y-8)break
   }
   const css=getComputedStyle(el)
   return {f,read,src,prev,pin,padX:parseFloat(css.paddingLeft)||0,padY:parseFloat(css.paddingTop)||0,scroll:el.scrollTop}
 }
 function after(s,row){
   if(!s||!row||s.f!==log()||!row.isConnected||document.hidden||lowMotion())return
   const box=row.querySelector('.as-bubble'),body=box?.querySelector('.as-body'),ink=body?.firstElementChild
   if(!ink)return
   const {f,read,src,prev,pin}=s
   const end=read(box),to=read(body),style=getComputedStyle(body),edge=read(f)
   const padX=parseFloat(style.paddingLeft)||0,padY=parseFloat(style.paddingTop)||0
   to.x+=padX;to.y+=padY;to.w-=padX+(parseFloat(style.paddingRight)||0)
   const tracked=prev.filter(([n])=>n.isConnected).map(([n,y])=>[n,y-read(n).y])
   const events=new AbortController(),opts={signal:events.signal,passive:true}
   const tracks=[]
   let shell
   function done(){
     if(finish!==done)return
     finish=null
     events.abort()
     shell?.remove()
     for(const a of tracks){a.onfinish=a.oncancel=null;a.cancel()}
   }
   finish=done
   function animate(node,frames,duration=330,easing=curve){
     const a=node.animate(frames,{duration,easing,fill:'both'})
     tracks.push(a)
     return a
   }
   try{
     for(const type of ['pointerdown','wheel','keydown','beforeinput'])root.addEventListener(type,done,opts)
     window.addEventListener('resize',done,opts)
     window.addEventListener('pagehide',done,opts)
     document.addEventListener('visibilitychange',done,opts)
     window.matchMedia?.('(prefers-reduced-motion: reduce)').addEventListener?.('change',done,opts)
     const fly=pin&&src.w>0&&src.h>0&&end.w>0&&end.h>0&&end.y>=edge.y&&src.y-end.y<240&&end.h<180&&s.scroll<2
     // Never move a long message through the history or scale letters to fit a bubble.
     const landing=animate(row,fly?
        [{opacity:0},{opacity:0,offset:.7},{opacity:1,offset:.9},{opacity:1}]:
        [{transform:move(0,14),opacity:.16},{transform:'none',opacity:1}],fly?330:235,fly?'linear':curve)
     landing.onfinish=landing.oncancel=done
     for(const [n,dy] of tracked)if(Math.abs(dy)>.5&&Math.abs(dy)<185)
       animate(n,[{transform:move(0,dy)},{transform:'none'}],fly?315:235)
     if(!fly)return
     // One inert layer, outside the scrolling log. Read positions before any writes.
     shell=document.createElement('span')
     shell.className='as-dispatch'
     shell.setAttribute('aria-hidden','true')
     shell.inert=true
     Object.assign(shell.style,{left:end.x+'px',top:end.y+'px',width:end.w+'px',height:end.h+'px'})
     const skin=document.createElement('span'),text=document.createElement('span')
     skin.className='as-dispatch-skin'
     text.className='as-dispatch-ink'
     text.textContent=ink.textContent
     Object.assign(text.style,{left:to.x-end.x+'px',top:to.y-end.y+'px',width:to.w+'px'})
     shell.append(skin,text)
     ui.append(shell)
     const x=src.x+s.padX-to.x,y=src.y+s.padY-to.y
     // Keep the quote's space above the text, but start the shell at the input.
     const sx=src.w/end.w,sy=src.h/end.h
     animate(skin,[
       {transform:move(src.x-end.x,src.y-end.y)+' scale('+sx+','+sy+')',opacity:.32},
       {transform:'none',opacity:1}],270)
     const clip=(right,bottom)=>'inset(0px '+Math.max(0,right)+'px '+Math.max(0,bottom)+'px 0px)'
     animate(text,[
       {transform:move(x,y),clipPath:clip(to.w-src.w+s.padX*2,to.h-src.h+s.padY-padY)},
       {transform:'none',clipPath:clip(0,0)}],270)
     animate(shell,[{opacity:1},{opacity:1,offset:.86},{opacity:0}],330,'linear')
   }catch{done()}
 }
 return {before,after,stop}
})()
