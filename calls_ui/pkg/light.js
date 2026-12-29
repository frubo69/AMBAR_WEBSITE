// The same control receives the initial press and the entire vertical gesture.
// No dialog, focus change, event forwarding, cloned video or frame timer.
let lightTimer=0,lightHold=0,lastLight=50,lastTorch=50
const currentLevel=()=>call.back?call.torchLevel:call.light
const savedLevel=()=>call.back?lastTorch:lastLight
const clampLevel=value=>Math.max(0,Math.min(100,Math.round(value)))
const lightLabel=value=>(call.back?'Фонарик':'Подсветка экрана')+' · '+(value?value+'%':'выкл')+'. Удерживайте и ведите вверх или вниз'
function lightControl(){
 const lines='<i></i>'.repeat(31),level=currentLevel(),glyph=call.back?call.torch?'FlashlightOn':'Flashlight':'Sun'
 return btn('light','<span class="sun">'+icon(glyph,22)+'</span><span class="ticks" aria-hidden="true">'+lines+'</span>','lightKey'+(call.back?' rearKey':'')+(level?' lit':''),lightLabel(level),'aria-pressed="'+!!level+'" data-level="'+level+'" aria-keyshortcuts="ArrowUp ArrowDown Home End"')
}
function releaseLight(immediate=false){
 clearTimeout(lightHold);clearTimeout(lightTimer)
 const el=$('.lightKey')
 if(!el)return
 const collapse=()=>{el.classList.remove('holding');el.style.removeProperty('--anchor')}
 if(immediate)collapse()
 else lightTimer=setTimeout(collapse,1000)
}
function updateLight(el,v,pulse=false){
 if(!el?.isConnected||!call.cam||call.mini)return
 const prev=currentLevel()
 if(call.back){
   act('torch',clampLevel(v),{available:true})
   if(call.torchLevel)lastTorch=call.torchLevel
   if(!!prev!==call.torch)el.firstElementChild.innerHTML=icon(call.torch?'FlashlightOn':'Flashlight',22)
 }else{
   act('light',clampLevel(v))
   if(call.light)lastLight=call.light
 }
 const value=currentLevel(),ratio=value/100
 el.dataset.level=value
 if(pulse&&Math.floor(prev/25)!==Math.floor(value/25)){
    const now=performance.now()
    if(now-(el.lastTick||0)>90){haptic('selection');el.lastTick=now}
 }
 const glow=call.back?null:$('.lamp')
 if(call.back)for(const frame of $$('.session .localRear'))frame.style.setProperty('--beam',ratio)
 glow?.style.setProperty('--power',ratio)
 glow?.style.setProperty('--reach',Math.round(9+ratio*41)+'px')
 el.classList.toggle('lit',!!value)
 el.setAttribute('aria-pressed',String(!!value))
 el.setAttribute('aria-label',lightLabel(value))
 el.style.setProperty('--baton',(1-ratio)*100+'%')
 if(!el.classList.contains('holding'))return
 let i=0
 for(const line of el.lastElementChild.children){
    const d=Math.abs(30*(1-ratio)-i),near=Math.exp(-d*d*.16)
    const w=(i%5===0? .40:.23)+near*(i%5===0?.60:.77)
    line.style.transform='scale('+w.toFixed(3)+','+(1+near*.6).toFixed(2)+')'
    line.style.opacity=d<=.6?1:i>=30*(1-ratio)?.82:.36+.4*near
    line.classList.toggle('focus',d<=.6)
    i++
 }
}
function beginLight(g){
 const el=g.el
 if(!el?.isConnected||!call.cam||call.mini)return
 clearTimeout(lightTimer);clearTimeout(lightHold)
 const value=currentLevel()||savedLevel()
 const box=el.getBoundingClientRect(),area=el.closest('.full').getBoundingClientRect(),deck=el.closest('.full').querySelector('.deck')?.getBoundingClientRect()
 const finger=g.y===undefined?0:Math.min(22,Math.max(-22,(g.y-box.top-box.height/2)/scale))
 const center=box.top+box.height/2+scale*finger
 const up=(center-area.top)/scale-8,down=((deck?.top??area.bottom)-center)/scale-12
 const fraction=value/100
 const travel=Math.max(54,Math.min(190,up/Math.max(.001,1-fraction),down/Math.max(.001,fraction)))
 const anchor=(fraction-.5)*travel
 g.span=travel;g.base=value;g.tracking=true
 el.style.setProperty('--travel',travel+'px')
 el.style.setProperty('--anchor',(anchor+finger)+'px')
 el.classList.add('holding')
 updateLight(el,value)
 if(!g.demo)haptic('medium')
}
function grabLight(g){
 clearTimeout(lightTimer);clearTimeout(lightHold)
 const el=g.el
 if(el.classList.contains('holding')){
   const b=el.lastElementChild.getBoundingClientRect()
   g.span=b.height/scale
   g.base=clampLevel(100*(b.bottom-g.y)/b.height)
   g.tracking=true
   updateLight(el,g.base)
 }else lightHold=setTimeout(()=>{if(gesture===g)beginLight(g)},300)
}
function moveLight(g,dy){
 if(!g.tracking&&Math.abs(dy)>7)beginLight(g)
 if(g.tracking&&g.span)updateLight(g.el,g.base-100*dy/g.span,true)
}
function toggleLight(){
 const el=$('.lightKey')
 if(!el||performance.now()<(el.suppressUntil||0))return
 releaseLight(true)
 updateLight(el,currentLevel()?0:savedLevel())
}
root.addEventListener('keydown',e=>{
 const el=e.target.closest('.lightKey')
 if(!el)return
 const values={ArrowUp:currentLevel()+5,ArrowDown:currentLevel()-5,Home:0,End:100}
 if(!(e.key in values))return
 e.preventDefault()
 if(!el.classList.contains('holding'))beginLight({el,demo:true})
 updateLight(el,values[e.key],true)
 releaseLight()
})
root.addEventListener('contextmenu',e=>{if(e.target.closest('.lightKey,.person'))e.preventDefault()})
document.addEventListener('visibilitychange',()=>{if(document.hidden)releaseLight(true)})
