// One opening gesture. The text node, player, range and playback progress stay intact.
book.transcript=(()=>{
 const running=new WeakMap()
 const reduce=window.matchMedia?.('(prefers-reduced-motion: reduce)')
 const close=el=>running.get(el)?.(true)
 function open(el){
   running.get(el)?.()
   const text=el?.querySelector('.as-trans[aria-hidden="false"]>div>span')
   if(!text?.animate||!text.isConnected||document.hidden||reduce?.matches)return
   const effects=[],layers=[]
   let timer,reveal
   function stop(collapse){
     if(running.get(el)!==stop)return
     running.delete(el)
     clearTimeout(timer)
     document.removeEventListener('visibilitychange',stop)
     reduce?.removeEventListener?.('change',stop)
     // Keep the current soft edge through the 200 ms CSS fade. Canceling it on
     // the same frame as a quick second tap would flash all the remaining text.
     if(collapse===true&&reveal?.playState==='running'&&!document.hidden&&!reduce?.matches){
       try{
         reveal.pause()
         const release=()=>{
           if(running.get(el)!==release)return
           running.delete(el)
           clearTimeout(timer)
           reveal.cancel()
         }
         running.set(el,release)
         timer=setTimeout(release,225)
       }catch{running.delete(el)}
     }
     for(const a of effects)if(a!==reveal||!running.has(el))a.cancel()
     for(const node of layers)node.remove()
   }
   running.set(el,stop)
   function play(node,frames,duration,delay=0){
     const a=node.animate(frames,{duration,delay,fill:'backwards'})
     if(node===text)reveal=a
     effects.push(a)
   }
   try{
     document.addEventListener('visibilitychange',stop)
     reduce?.addEventListener?.('change',stop)
     const style=getComputedStyle(text)
     const height=text.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom)
     const rows=Math.max(1,Math.round(height/parseFloat(style.lineHeight))||1)
     const rtl=style.direction==='rtl'
     // Read all geometry before placing decorative layers. Only existing amplitudes are used.
     const wave=el.querySelector('.as-player .as-wave')
     const source=wave?.querySelector('div')||wave
     const bars=source?Array.from(source.children).slice(0,48).filter(n=>n.matches('i:not(.as-line-only)')):[]
     const masks=window.CSS?.supports?.('mask-position','50% 0')
     if(masks&&bars.length){
       const box=wave.getBoundingClientRect(),row=text.getBoundingClientRect()
       const caret=el.querySelector('.as-trans-caret')?.getBoundingClientRect()
       const stamp=el.querySelector('.as-vstamp')?.getBoundingClientRect()
       const gap=getComputedStyle(source).columnGap
       const mid=Math.max(box.left+box.width*.65,caret?.right+13)
       const path=bars.map(node=>({node,rect:node.getBoundingClientRect()})).filter(({rect})=>
          rect.left>=mid-6&&rect.right<=Math.min(mid+6,stamp?.left-6,box.right))
       const dy=row.top-box.top
       const layer=(cls,items=[])=>{
         const node=document.createElement('span')
         node.className=cls
         node.setAttribute('aria-hidden','true')
         node.style.columnGap=gap
         for(const i of items)node.append(i.cloneNode(false))
         layers.push(node)
         wave.append(node)
         return node
       }
       play(layer('as-trans-scan',bars),[
         {opacity:0,maskPosition:'100% 0',transform:'none'},
         {opacity:1,maskPosition:'76% 0',transform:'scaleY(1.17)',offset:.24},
         {opacity:1,maskPosition:'24% 0',transform:'scaleY(1.17)',offset:.76},
         {opacity:0,maskPosition:'0% 0',transform:'none'}
       ],235)
       // Let the highlighted bars descend through the gap beside the caret and merge into the rule.
       if(path.length>=2){
         const start=path[0].rect.left,end=path.at(-1).rect.right
         const strip=layer('as-trans-bridge',path.map(p=>p.node))
         Object.assign(strip.style,{left:start-box.left+'px',width:end-start+'px'})
         const travel=dy-box.height/2
         play(strip,[
           {opacity:0,transform:'none'},
           {opacity:1,transform:'translateY(7px) scaleY(.95)',offset:.2},
           {opacity:.95,transform:'translateY('+travel*.85+'px) scaleY(.48)',offset:.74},
           {opacity:0,transform:'translateY('+travel+'px) scale(2.2,.04)'}
         ],154,106)
       }
       const rule=layer('as-trans-rule')
       Object.assign(rule.style,{left:row.left-box.left+'px',width:row.width+'px',top:dy+'px',
          transformOrigin:(path.length>=2?mid-row.left:row.width/2)+'px center'})
       play(rule,[
         {opacity:0,transform:'scaleX(.02)'},
         {opacity:.85,transform:'scaleX(.13)',offset:.12},
         {opacity:.46,transform:'scaleX(.9)',offset:.46},
         {opacity:0,transform:'none'}
       ],360,211)
     }
     if(masks&&rows<=8){
       // Each soft edge follows a line of the original, selectable text. No tokenization or text copies.
       const lines=Array.from({length:rows},(_,i)=>i)
       const stagger=Math.min(107,245/Math.max(1,rows-1))
       const duration=268+stagger*(rows-1)
       const maskImage=lines.map(()=>'linear-gradient('+(rtl?'270':'90')+'deg,#000 42%,transparent 56%)').join(',')
       const maskSize='240% calc('+100/rows+'% + 1px)'
       const frames=Array.from({length:17},(_,f)=>({
         maskImage,maskSize,
         maskPosition:lines.map(i=>{
           const p=Math.min(1,Math.max(0,(f*duration/16-i*stagger)/268))
           return ((rtl?p:1-p)*100).toFixed(2)+'% '+(100*i/Math.max(1,rows-1)).toFixed(2)+'%'
         }).join(',')
       }))
       play(text,frames,duration,189)
     }else{
       // One bounded fade for very long messages and WebViews without masks.
       play(text,[{opacity:0,transform:'translateY(-4px)'},{opacity:1,transform:'none'}],250,92)
     }
     timer=setTimeout(stop,800)
     Promise.all(effects.map(a=>a.finished)).then(stop,stop)
   }catch{stop()}
 }
 return {open,close}
})()
