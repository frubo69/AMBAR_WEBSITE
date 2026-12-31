// Route selection is part of the call controls. Leave the active call, the
// media tree and the hang-up button in place throughout the interaction.
const routeChoices=()=>[
 ['Телефон',platform==='ios'?'iPhone':'Телефон','Earpiece'],
 ['Динамик','Динамик','Volume2'],
 ['AirPods Pro','AirPods Pro','Pods']
].filter(([key])=>!tablet||key!=='Телефон')
let outputGrab=null
function routeButtonLabel(){
 return headset?'Выбрать устройство · '+routeName:routeName==='Телефон'?'Включить громкую связь':'Выключить громкую связь'
}
function updateOutputButton(){
 const button=$('.deck [data-a=route]')
 if(!button)return
 const active=routeName!=='Телефон'
 button.setAttribute('aria-label',routeButtonLabel())
 button.setAttribute('aria-pressed',String(active))
 button.classList.toggle('active',active)
 button.querySelector('i').innerHTML=icon(routeI(),27)
}
function outputSelection(rail,n,soft=true){
 const options=rail.querySelectorAll('button')
 const lens=rail.firstElementChild
 if(!options[n])return
 const before=lens.getBoundingClientRect()
 const old=Number(rail.dataset.point)
 rail.dataset.point=n
 options.forEach((v,i)=>v.classList.toggle('hot',i===n))
 lens.style.transform='translate3d('+100*n+'%,0,0)'
 if(soft&&!reduce.matches&&n!==old){
   lens.getAnimations().forEach(a=>a.cancel())
   const after=lens.getBoundingClientRect(),dx=(before.x-after.x)/scale
   animate(lens,[{transform:'translateX('+((after.x-rail.getBoundingClientRect().x)/scale+dx)+'px)'},{transform:'translateX('+(100*n)+'%) scaleX(1.035)',offset:.74},{transform:lens.style.transform}],194)
 }
}
function expandOutputs(focus=false){
 const deck=$('.deck'),src=deck?.querySelector('[data-a=route]')
 deck?.querySelector('.routeRail.leaving')?.remove()
 if(!src||!headset||deck.querySelector('.routeRail')||panel||call.mini||!call.id)return
 clearTimeout(routeTimer)
 const choices=routeChoices(),n=choices.findIndex(([a])=>a===routeName)
 if(n<0)return
 const rail=document.createElement('div')
 rail.className='routeRail'
 rail.setAttribute('role','group')
 rail.setAttribute('aria-label','Устройство для разговора')
 rail.style.setProperty('--routes',choices.length)
 rail.innerHTML='<i class="routeLens" aria-hidden="true"></i>'+choices.map(([a,t,k],i)=>btn('choose:'+a,icon(k,24)+'<span>'+t+'</span>','outputKey',t,'aria-pressed="'+(i===n)+'"')).join('')
 deck.insertBefore(rail,deck.querySelector('.round'))
 deck.classList.add('routing')
 src.setAttribute('aria-expanded','true')
 src.setAttribute('aria-label','Свернуть выбор устройства')
 src.querySelector('i').innerHTML=icon('AudioRoute',27)
 animate(src.querySelector('svg'),[{opacity:.18,transform:'scale(.64)'},{opacity:1,transform:'none'}],205)
 outputSelection(rail,n,false)
 const keys=rail.querySelectorAll('button')
 animate(rail,[{opacity:0,transform:'translateY(45%) scale(.84,.5)'},{opacity:1,transform:'translateY(-1%) scale(1.002)',offset:.83},{opacity:1,transform:'none'}],340,'cubic-bezier(.22,.78,.26,1)')
 keys.forEach((b,i)=>animate(b,[{opacity:0,transform:'translateY(11px) scale(.8)'},{opacity:1,transform:'translateY(-1px) scale(1.02)',offset:.76},{opacity:1,transform:'none'}],267+Math.abs(i-n)*28))
 if(focus)keys[n].focus({preventScroll:true})
}
function collapseOutputs(keyboard=false){
 const rail=$('.deck .routeRail:not(.leaving)')
 outputGrab=null
 clearTimeout(routeTimer)
 if(!rail)return
 const deck=rail.parentElement
 const src=deck.querySelector('[data-a=route]')
 const focused=keyboard||rail.contains(document.activeElement)
 if(focused)src.focus({preventScroll:true})
 rail.inert=true
 rail.classList.add('leaving')
 deck.classList.remove('routing')
 src.setAttribute('aria-expanded','false')
 updateOutputButton()
 animate(src.querySelector('svg'),[{opacity:.3,transform:'scale(.69)'},{opacity:1,transform:'none'}],210)
 if(!reduce.matches){
   const anim=animate(rail,[{opacity:1,transform:'none'},{opacity:0,transform:'translateY(55%) scale(.77,.54)'}],165,'cubic-bezier(.45,.1,.76,1)')
   if(anim){anim.finished.then(()=>rail.remove(),()=>rail.remove());return}
 }
 rail.remove()
}
function pickOutput(name){
 const rail=$('.deck .routeRail:not(.leaving)')
 if(!rail||!headset||!call.id)return
 const n=routeChoices().findIndex(([v])=>v===name)
 if(n<0)return
 const was=routeName
 routeName=name // Confirmed immediately in the offline simulator only.
 outputSelection(rail,n)
 rail.querySelectorAll('button').forEach((v,i)=>v.setAttribute('aria-pressed',String(i===n)))
 clearTimeout(routeTimer)
 if(reduce.matches||was===name){collapseOutputs();return}
 routeTimer=setTimeout(()=>{if(rail.isConnected)collapseOutputs()},192)
}
function railPosition(rail,x,y){
 const rect=rail.getBoundingClientRect()
 if(x<rect.left-6||x>rect.right+6||y<rect.top-32||y>rect.bottom+32)return -1
 const count=rail.querySelectorAll('button').length
 return Math.min(count-1,Math.max(0,Math.floor(count*(x-rect.left)/rect.width)))
}
root.addEventListener('pointerdown',e=>{
 if(e.button!==0||!e.isPrimary)return
 const rail=$('.deck .routeRail:not(.leaving)')
 if(!rail)return
 if(e.target.closest('[data-a=route],.micControl,[data-a=cam].locked'))return
 if(!rail.contains(e.target)){collapseOutputs();return}
 clearTimeout(routeTimer)
 const at=routeChoices().findIndex(([s])=>s===routeName)
 outputGrab={id:e.pointerId,x:e.clientX,y:e.clientY,at,n:at,slide:false,rail}
},true)
root.addEventListener('pointermove',e=>{
 const g=outputGrab
 if(!g||g.id!==e.pointerId||!g.rail.isConnected)return
 if(!g.slide&&Math.hypot(e.clientX-g.x,e.clientY-g.y)<7*scale)return
 if(!g.slide){g.rail.setPointerCapture(e.pointerId);g.slide=true}
 const n=railPosition(g.rail,e.clientX,e.clientY)
 if(n===g.n)return
 g.n=n
 if(n>=0)haptic()
 outputSelection(g.rail,n<0?g.at:n)
})
function endOutputGesture(e){
 const g=outputGrab
 if(!g||g.id!==e.pointerId)return
 outputGrab=null
 if(!g.rail.isConnected)return
 if(e.type==='pointercancel'){outputSelection(g.rail,g.at);return}
 if(!g.slide)return
 const n=railPosition(g.rail,e.clientX,e.clientY)
 if(n<0){outputSelection(g.rail,g.at);return}
 pickOutput(routeChoices()[n][0])
 remember()
}
root.addEventListener('pointerup',endOutputGesture)
root.addEventListener('pointercancel',endOutputGesture)
root.addEventListener('keydown',e=>{
 const rail=e.target.closest('.routeRail')
 if(!rail||!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
 e.preventDefault()
 const items=[...rail.querySelectorAll('button')]
 const index=items.indexOf(e.target)
 const n=e.key==='Home'?0:e.key==='End'?items.length-1:index+(e.key==='ArrowRight'?1:-1)
 items[(n+items.length)%items.length].focus({preventScroll:true})
})

