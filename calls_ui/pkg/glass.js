
// Motion is keyed to the identity of a negotiated set, never to the timer redraw.
let spunFor='', dismissal=null
const stripIdentity=()=>call.keys?[call.id,...call.keys].join('|'):''
function spinReels(){
 const target=$('.callnav .keys')
 const identity=stripIdentity()
 if(!target||!identity||identity===spunFor||reduce.matches||panel==='keys')return
 spunFor=identity
 // Two faces of one reel. Each glyph turns away in full before it wraps at zero opacity.
 // The slot stays fixed so the expanded key always flies from the same centre.
 const face=(offset,y,angle,opacity)=>({
   offset,opacity,transform:`translateY(${y}px) rotateX(${angle}deg)`
 })
 const enter=t=>face(t,-15,76,0),front=t=>face(t,0,0,1),leave=t=>face(t,15,-76,0)
 const rise=t=>face(t,-8.6,48,.46),fall=t=>face(t,8.6,-48,.46)
 const primary=[
   enter(0),rise(.052),front(.105),fall(.162),leave(.22),
   enter(.225),rise(.287),front(.35),fall(.422),leave(.495),
   enter(.5),rise(.608),front(.75),
   face(.84,1.3,-4,1),face(.93,-.35,1,1),front(1)
 ]
 const passing=[
   enter(0),enter(.105),rise(.162),front(.22),fall(.287),leave(.35),
   enter(.355),rise(.422),front(.495),fall(.608),leave(.75),leave(1)
 ]
 target.querySelectorAll('.roller').forEach((slot,i)=>{
   const timing={duration:485+i*56,delay:36*i,fill:'backwards'}
   slot.querySelector('b').animate(primary,timing)
   slot.querySelector('em').animate(passing,timing)
 })
}
function keyFlight(reverse=false,callback){
 const strip=$('.callnav .keys'),sheet=$('.sheet.keys'),overlay=$('.scrim'),big=$$('.keydetail span'),little=$$('.roller')
 if(!sheet||reduce.matches||!strip||little.length!==4||big.length!==4){callback?.();return}
 const duration=reverse?285:430
 const offsets=little.map((el,i)=>{
 const a=el.getBoundingClientRect(),b=big[i].getBoundingClientRect()
 return `translate3d(${(a.left+a.width/2-b.left-b.width/2)/scale}px,${(a.top+a.height/2-b.top-b.height/2)/scale}px,0) scale(${a.height/b.height})`
 })
 const timing={duration,fill:'both',easing:reverse?'cubic-bezier(.37,0,.4,1)':'cubic-bezier(.19,.89,.26,1)'}
 const run=(el,frames,opts={})=>el.animate(reverse?[...frames].reverse():frames,{...timing,...opts})
 strip.style.visibility='hidden'
 let arr=big.map((el,i)=>run(el,[{transform:offsets[i]},{transform:'translate3d(0,0,0) scale(1)'}],{delay:(i===0||i===3)?0:12}))
 arr.push(run(overlay,[{opacity:0},{opacity:1}]))
 // Let the symbols pass the heading before revealing the text.
 for(const line of sheet.querySelectorAll('.keyCaption,.keyCopy')){
   const dy=line.classList.contains('keyCaption')?-3:3
   arr.push(run(line,[{opacity:0,transform:'translateY('+dy+'px)'},{opacity:1,transform:'none'}],
     {duration:reverse?82:176,delay:reverse?0:252}))
 }
 if(reverse)Promise.allSettled(arr.map(a=>a.finished)).then(()=>{if(sheet.isConnected){strip.style.visibility='';callback?.()}})
}
function dismissPanel(){
 cancelListen()
 if(scene==='tones')markScene('list')
 if(dismissal)return
 if(panel==='tones'&&!reduce.matches){
  const page=$('.tonePage')
  if(!page){openPanel('');return}
  dismissal=true
  const exit=animate(page,[{transform:'none'},{transform:'translateX(100%)'}],265,'cubic-bezier(.28,.65,.38,1)')
  if(exit)exit.finished.catch(()=>{}).then(()=>{if(page.isConnected)openPanel('')})
  else openPanel('')
  return
 }
 if(panel==='keys'&&call.keys&&!reduce.matches){dismissal=true;keyFlight(true,()=>{dismissal=false;openPanel('')});return}
 const el=$('.sheet')
 if(!el||reduce.matches){openPanel('');return}
 dismissal=true
 const fade=animate(el,[{opacity:1,transform:'none'},{opacity:0,transform:'scale(.96) translateY(13px)'}],155)
 animate($('.scrim'),[{opacity:1},{opacity:0}],160)
 if(fade)fade.finished.then(()=>{if(el.isConnected){dismissal=false;openPanel('')}}).catch(()=>{});else openPanel('')
}
function moveTabs(basis){
 const el=$('.dock .lens')
 if(!basis||!el||!el.offsetWidth)return
 const b=el.getBoundingClientRect(),dx=(basis.x-b.x+(basis.width-b.width)/2)/scale
 if(Math.abs(dx)<1)return
 animate(el,[{transform:`translateX(${dx}px)`},{offset:.5,transform:`translateX(${dx*.29}px) scaleX(1.13) scaleY(.95)`},{offset:.84,transform:`translateX(${-dx*.014}px) scaleX(.985) scaleY(1.01)`},{transform:'none'}],365,'cubic-bezier(.27,.65,.25,1)')
}
function revealSearch(show){
 const field=$('.search'),b=$('.title [data-a=lookup]'),fr=b.getBoundingClientRect(), old=$('.feed').getBoundingClientRect()
 if(show){
    labUse=true;field.classList.add('searchon')
    const r=field.getBoundingClientRect()
    field.style.transformOrigin='88% center'
    animate(field,[{transform:`translateY(${(fr.y-r.y)/scale}px) scale(.12,.92)`,opacity:0},{transform:'scale(1)',opacity:1}],330)
    animate($('.title [data-a=lookup] svg'),[{transform:'rotate(-35deg) scale(.6)'},{transform:'none'}],285)
    field.querySelector('input').focus({preventScroll:true})
 }else{
    labUse=false;query='';renderBase()
 }
 const dy=(old.y-$('.feed').getBoundingClientRect().y)/scale
 for(const el of $$('.pins,.priority,.segments,.feed'))if(!el.hidden)animate(el,[{transform:`translateY(${dy}px)`},{transform:'none'}],305)
}
function jumpList(changed=true){
 const items=$$('.feed .row').slice(0,7)
 if(!reduce.matches)items.forEach((v,i)=>v.animate([{opacity:.12,transform:`translateY(${changed?9:4}px)`},{opacity:1,transform:'none'}],{duration:changed?245:155,delay:i*(changed?19:8),fill:'backwards',easing:'cubic-bezier(.21,.79,.25,1)'}))
}

function glideControl(a){
 const el=$('.deck [data-a='+a+'] i')
 if(el)animate(el,[{transform:'scale(.82)'},{transform:'scale(1.055)',offset:.64},{transform:'none'}],280)
}
