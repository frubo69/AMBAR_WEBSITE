
const btnRound=(a,i,t,state='',sz=26)=>btn(a,`<i>${icon(i,sz)}</i><span>${t}</span>`,'round '+state,a==='driver'?(call.remote?'Выключить камеру водителя':camPending?'Отменить запрос':'Запросить камеру водителя'):t)
const sign=()=>`<span aria-label="${call.link==='ok'?'Хорошая связь':call.link==='weak'?'Слабая связь':'Связь потеряна'}" class="signal ${call.link}"><i></i><i></i><i></i><i></i></span>`
const live=()=>call.phase==='live'
const videoOn=()=>live()&&(call.cam||call.remote)
const timer=()=>clock((Date.now()-(call.connectedAt??Date.now()))/1000)
const callTime=()=>`<time class="count">${timer()}</time>`
const keyStrip=(large=false)=>call.keys?call.keys.map(x=>large?`<span>${esc(x)}</span>`:`<span class="roller" aria-hidden="true"><b>${esc(x)}</b><em>${esc(x)}</em></span>`).join(''):''
const localPic=()=>role==='op'?4:role==='driver'?8:2
const flipLabel=()=>call.back?'Переключить на фронтальную камеру':'Переключить на основную камеру'
function cameraPhoto(local,small=false){
 const idx=local?localPic():call.peer.pic
 const rear=local?call.back:call.peer.role==='driver'
 return `<div data-camera="${local?'local':'peer'}" ${local&&rear?'style="--beam:'+call.torchLevel/100+'"':''} class="stream ${local&&rear?'localRear ':''}${rear?'rear':'front'}${small?' inset':''}"><div ${rear?'class="room"':idx>=0?`class="photo" style="${avStyle(idx)}"`:'class="noimg"'}></div>${local&&small&&call.cam&&call.link!=='lost'?'<span class="camDot" role="img" aria-label="Ваша камера включена"></span>':''}</div>`
}
// A lens change keeps both streams mounted. Only the local picture and camera tools change.
function flipVideoLens(){
 if(!live()||!call.cam||call.mini)return
 if(panel)openPanel('')
 const local=box.querySelector('.stream[data-camera="local"]')
 if(!local)return
 releaseLight(true)
 act('flip')
 const back=call.back, image=local.firstElementChild
 local.classList.toggle('rear',back)
 local.classList.toggle('front',!back)
 local.classList.toggle('localRear',back)
 local.style.removeProperty('--beam')
 image.className=back?'room':'photo'
 image.style.cssText=back?'':avStyle(localPic())
 const lens=box.querySelector('.flipLens'),light=box.querySelector('.lightKey')
 lens.setAttribute('aria-label',flipLabel())
 light.classList.toggle('rearKey',back)
 light.querySelector('.sun').innerHTML=icon(back?'Flashlight':'Sun',22)
 updateLight(light,0)
 const lamp=box.querySelector('.lamp')
 lamp.style.setProperty('--power',0)
 lamp.style.setProperty('--reach','9px')
 const arrow=lens.querySelector('svg')
 for(const el of [arrow,image])for(const motion of el.getAnimations?.()||[])motion.cancel()
 animate(arrow,[{transform:'rotate(-180deg)'},{transform:'rotate(-65deg) scale(.83)',offset:.4},{transform:'rotate(0)'}],310,'cubic-bezier(.27,.65,.25,1)')
 animate(image,[{opacity:.52},{opacity:1}],185)
 animate(light.querySelector('svg'),[{opacity:.4,transform:'scale(.72)'},{opacity:1,transform:'none'}],210)
}
const callSignal=()=>call.link==='weak'
 ?btn('recover',sign()+(videoOn()?'':'<span class="weakLabel">Слабая связь</span>'),'weakControl','Слабая связь. Восстановить соединение')
 :sign()
function recoverCallLink(){
 const lost=call.link==='lost',control=box.querySelector('.weakControl')
 if(panel)openPanel('')
 act('link','ok')
 T.stop();T.play('restored')
 // A weak connection kept its keys. Only a new connection gets a fresh demo sample.
 if(lost)verifiedSample()
 if(!control){renderCall();return}
 const row=control.closest('.chronoGlass'),time=row?.querySelector('.count')
 const before=time?.getBoundingClientRect().left
 control.outerHTML=sign()
 if(time){
   const dx=(before-time.getBoundingClientRect().left)/scale
   animate(row,[{transform:'translateX('+dx+'px)'},{transform:'none'}],270)
 }
 let index=0
 for(const bar of box.querySelectorAll('.elapsed .signal.ok i')){
   animate(bar,[{transform:'scaleY(.22)'},{transform:'scaleY(1)'}],160+index++*48)
 }
}
const routeI=()=>routeName==='AirPods Pro'?'Pods':routeName==='Динамик'?'Loudspeaker':'Volume2'
// A mute tap only changes the local control.
const micLabel=()=>call.muted?'Включить микрофон':'Выключить микрофон'
function micButton(){
 const shapes=icon('Mic',27)+icon('MicOff',27)
 return btn('mute','<i>'+shapes+'</i>','round micControl'+(call.muted?' white':''),micLabel(),'aria-pressed="'+call.muted+'"')
}
function switchMicrophone(){
 const key=box.querySelector('.micControl')
 if(!key||call.mini||!call.id||call.phase==='ring')return
 act('mute',!call.muted)
 key.classList.toggle('white',call.muted)
 key.setAttribute('aria-pressed',String(call.muted))
 key.setAttribute('aria-label',micLabel())
 T.play(call.muted?'mute':'unmute')
 // The running meter samples the flags. Only reschedule when entering or leaving silence on both ends.
 if(call.quiet)drawMeter()
}
function ambience(p){
 const lights=[['#916850','#414c65'],['#906043','#5b505e'],['#535e78','#733e38'],['#77604b','#434e56'],['#685265','#834d37'],['#585c77','#605240'],['#8e6243','#3d515e'],['#5d435b','#415f77'],['#5e4f43','#5d4966']]
 const [one,two]=lights[p.pic]||lights[p.id%lights.length]
 return '--toneA:'+one+';--toneB:'+two
}
const status=()=>call.phase==='ring'?(call.requested?'Входящий видеозвонок':'Входящий звонок'):call.phase==='joining'?'Соединение…':call.phase==='dial'?(call.via==='telegram'?'Звоним через Telegram':call.requested?'Видеовызов…':'Звоним…'):call.link==='lost'?'Восстанавливаем связь…':call.link==='weak'?'Слабая связь':''
const hasDriverControl=()=>call.peer?.role==='driver'&&role!=='driver'
function pulseCameraLock(){
 const lock=box.querySelector('.deck .locked .videoPadlock')
 if(!lock||reduce.matches)return
 for(const motion of lock.getAnimations?.()||[])motion.cancel()
 animate(lock,[
  {transform:'none',color:'#b9b6c1'},
  {transform:'translateX(-1px) scale(1.15)',color:'#ffda93',offset:.22},
  {transform:'translateX(.8px) scale(1.12)',color:'#ffda93',offset:.43},
  {transform:'translateX(-.35px) scale(1.04)',color:'#f9dab0',offset:.67},
  {transform:'none',color:'#b9b6c1'}
 ],300,'ease-out')
}
function audioControls(){
 const action=(a,i,t,state='',checked=false)=>btn(a,`<i>${icon(i,27)}${a==='cam'&&call.cam&&(!call.remote||call.swap)?'<span class="camDot" role="img" aria-label="Передаётся видео"></span>':''}</i>`,'round '+state,t,`aria-pressed="${checked}"`)
 const mic=micButton()
 const camera=action('cam',!call.grant?'VideoLock':call.cam?'Video':'VideoOff',!call.grant?(call.peer.role==='op'?'Камера заблокирована, требуется разрешение оператора':'Камера недоступна, только аудиосвязь'):call.cam?'Выключить камеру':'Включить камеру',call.cam?'active':!call.grant?'locked':'',call.cam)
 const route=tablet?!headset?'':action('route',routeI(),routeButtonLabel(),'active',true):platform==='tg'?'':action('route',routeI(),routeButtonLabel(),routeName==='Телефон'?'':'active',routeName!=='Телефон')
 const end=btnRound('end','EndCall',live()?'Завершить':'Отменить','red')
 const opening=call.phase==='joining'&&call.dir==='in'
 const controls=[mic,live()?camera:opening?camera.replace('<button ','<button disabled '):'',route,end].filter(Boolean)
 return `<div class="deck n${controls.length}"><div class="deckGlass" aria-hidden="true"></div>${controls.join('')}</div>`
}
function callIdentity(p){
 const accessible=esc(p.name+' · '+info(p))
 return `<h2 class="contactLine${p.name.length>13?' longName':''}" aria-label="${accessible}"><span>${esc(p.name)}</span></h2>`
}
function callHTML(){
 if(call.phase==='ring')return ringScreen(call.peer)
 let p=call.peer, v=videoOn(),both=call.cam&&call.remote,local=call.cam&&(!call.remote||call.swap)
 const distant=call.quiet?'<span class="peerSilence" role="img" aria-label="Собеседник отключил микрофон">'+icon('MicOff',16)+'</span>':''
 const infoTop=live()?btn('keys',(call.keys?keyStrip():icon('ShieldQuestion',15)+'Сверка'),'keys','Сверка ключей'+(call.keys?' · '+call.keys.join(' '):'')):mark
 const top=`<div class="callnav">${ib('mini','ChevronDown','Свернуть','glass',24)}${infoTop}${live()?ib('options','Ellipsis','Ещё','glass '+(camPending?'camActive':'')):'<span></span>'}</div>`
 const warn=`<div class="alerts">${call.link==='lost'?btn('recover',icon('WifiOff',17)+status(),'errorchip'):''}${errCam?btn('retryCam',icon('RefreshCw',15)+'Камера недоступна · Повторить','errorchip'):''}</div>`
 const title=live()?`<div class="elapsed">${callSignal()}${callTime()}${distant}</div>`:`<div class="calling">${status()}</div>`
 const name=`<div class="callingname">${callIdentity(p)}<div class="chronoGlass">${title}${districtText(p)}</div></div>`
 const center=`<div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(p,false,'large')}</div>`
 const videoTools=call.cam?`<div class="vt" role="group" aria-label="Камера">${ib('flip','SwitchCamera',flipLabel(),'flipLens',22)}${lightControl()}</div>`:''
 const small=both?btn('swap',cameraPhoto(!local,true)+icon('ArrowLeftRight',15),'floatpip '+corner,'Поменять видео местами'):''
 const videoCenter=`<div class="overlayVideo"><div class="videoname" aria-label="${esc(p.name+' · '+info(p))}">${avatar(p,false,'small')}<span><b>${p.name}</b>${title}</span></div>${videoTools}</div>${small}`
 return `<div style="${ambience(p)}" class="full ${v?'hasvideo':''} ${call.phase} ${lockscreen?'lock':''}">
 ${v?`<div class="film">${cameraPhoto(local)}<div class="shade"></div></div>`:''}
 ${top}<div class="surface">${v?videoCenter:name+center}</div>
 <div class="bottomcall">${warn}${audioControls()}</div>
 <div class="lamp" style="--power:${call.light/100};--reach:${9+call.light*.41}px"></div></div>`
}
function compactHTML(){
 const pending=call.phase==='dial'
 const head=live()?(call.link==='lost'?'Нет связи':callTime()):status()
 const small=videoOn()?btn('resume',cameraPhoto(call.cam&&(!call.remote||call.swap))+icon('Maximize2',17)+(call.cam?'<i></i>':''),'tinyvideo '+pipCorner,'Развернуть видео'):live()?btn('resume','<span class="halo"></span>'+avatar(call.peer,false),'tinyvideo audioWindow '+pipCorner,'Развернуть звонок · '+call.peer.name):''
 return `<div class="miniline ${!live()?'waiting':call.link==='lost'?'disconnected':''}">
 <canvas class="miniArt" aria-hidden="true"></canvas>
 ${btn('resume',icon('Phone',14)+`<span>${call.peer.name}</span>`+(call.muted||call.quiet?icon('MicOff',14):'')+`<b>·</b>`+head,'backcall','Вернуться к звонку · '+call.peer.name)}</div>${small}`
}
// Capture once on dialing. Never measure the portrait on meter or mute events.
function takeContactPhoto(id){
 if(reduce.matches||tablet||profile!==id)return
 const poster=$('.detail .contactPortrait .avatar.photo')
 if(!poster)return
 const src=poster.getBoundingClientRect(),area=stage.getBoundingClientRect()
 if(src.top<area.top-6||src.top>area.top+20||src.width>area.height*.84)return
 return src
}
function dialFromProfile(src){
 const target=$('.full.dial .portrait .avatar.photo')
 if(!src||!target||reduce.matches)return
 const dest=target.getBoundingClientRect()
 if(!dest.width||!scale)return
 const x=(src.x+src.width/2-dest.x-dest.width/2)/scale
 const y=(src.y+src.height/2-dest.y-dest.height/2)/scale
 const z=src.width/dest.width
 const ease='cubic-bezier(.27,.8,.2,1)'
 animate(target,[{transform:'translate3d('+x+'px,'+y+'px,0) scale('+z+')',borderRadius:'4%',opacity:.87},{transform:'none',opacity:1,borderRadius:'50%'}],425,ease)
 for(const node of [$('.full.dial .callingname'),$('.full.dial .callnav'),$('.full.dial .staffMark'),$('.full.dial .voiceArt')]){
   animate(node,[{opacity:0},{opacity:0,offset:.46},{opacity:1}],435,ease)
 }
 animate($('.full.dial .bottomcall'),[{opacity:0,transform:'translateY(14px)'},{opacity:1,transform:'none'}],340,ease)
}
function rememberDialControls(){
 if(reduce.matches||call.mini||call.requested||!$('.full.dial'))return
 const coords={}
 for(const key of $$('.full.dial .deck [data-a]')){
  const bounds=key.getBoundingClientRect()
  coords[key.dataset.a]=bounds.left+bounds.width*.5
 }
 const panel=$('.full.dial .deckGlass')?.getBoundingClientRect()
 return {coords,panel}
}
function connectControls(before){
 if(!before||!$('.full.live')||reduce.matches)return
 const ease='cubic-bezier(.23,.77,.23,1)'
 const glass=$('.full.live .deckGlass')
 if(before.panel&&glass)fly(glass,before.panel,glass.getBoundingClientRect())
 for(const key of $$('.full.live .deck [data-a]')){
  const from=before.coords[key.dataset.a]
  if(from==null){
   animate(key,[{opacity:0,transform:'scale(.64)'},{opacity:0,offset:.24},{opacity:1,transform:'none'}],355,ease)
  }else{
   const r=key.getBoundingClientRect(),shift=(from-r.left-r.width*.5)/scale
   animate(key,[{transform:'translateX('+shift+'px)'},{transform:'none'}],355,ease)
  }
 }
}


function renderCall(anim=''){
 if(call.id||endState)stage.querySelector('.resultExit')?.remove()
 refreshMode()
 outputGrab=null;clearTimeout(routeTimer)
 releaseLight(true)
 const mini=call.mini,exists=!!call.id||!!endState
 dev.classList.toggle('incall',exists&&!mini)
 dev.dataset.bar=!mini?'':!live()?'waiting':call.link==='lost'?'lost':'active'
 const oldArt=$('.portrait canvas')
 const previous=$('.callnav .keys')
 const playing=previous&&previous.dataset.fingerprint===stripIdentity()&&!!call.keys
 const change=box.querySelector('.deck .round[data-a=route]')?.getAttribute('aria-pressed')
 const oldCamera=$('.deck [data-a=cam]')?.getAttribute('aria-pressed')
 const pre=(!videoOn()&&$('.portrait .avatar')||$('.full'))?.getBoundingClientRect(),before=($('.tinyvideo')||$('.miniline'))?.getBoundingClientRect()
 const compact=$('.compact')
 stage.classList.toggle('hasmini',mini)
 bg.inert=exists&&!mini&&!tablet
 box.hidden=mini||!exists
 if(endState)mountResult(anim==='settle')
 else box.innerHTML=mini||!exists?'':callHTML()
 if(oldArt?.dataset.channel===String(call.id)&&$('.portrait canvas'))$('.portrait canvas').replaceWith(oldArt)
 if($('.portrait canvas'))$('.portrait canvas').dataset.channel=String(call.id)
 compact.innerHTML=mini?compactHTML():''
 if(headset&&$('.deck [data-a=route]'))$('.deck [data-a=route]').setAttribute('aria-expanded','false')
 if($('.callnav .keys')){
   if(playing)$('.callnav .keys').replaceWith(previous)
   else $('.callnav .keys').dataset.fingerprint=stripIdentity()
   spinReels()
 }
 if(!call.keys)spunFor=''
 if(change!=null&&$('.deck .round[data-a=route]')?.getAttribute('aria-pressed')!==change)glideControl('route')
 if(oldCamera!=null&&$('.deck [data-a=cam]')?.getAttribute('aria-pressed')!==oldCamera)glideControl('cam')
 if(endState){drawMeter();return}
 if(requestShown&&!mini)offerCamera()
 if(anim==='mini'&&pre&&mini){
   const el=$('.tinyvideo'),band=$('.miniline')
   if(el){
     const t=el.getBoundingClientRect(),zoom=Math.min(4,pre.width/t.width)
     const dx=(pre.left-t.left+(pre.width-t.width)*.5)/scale,dy=(pre.top-t.top+(pre.height-t.height)*.5)/scale
     animate(el,[{transform:`translate3d(${dx}px,${dy}px,0) scale(${zoom})`,borderRadius:videoOn()?'10px':'48%'},{transform:'translate3d(0,0,0) scale(.978)',offset:.83},{transform:'none'}],440,'cubic-bezier(.21,.76,.19,1)')
   }
   animate(band,[{transform:'translateY(-56px)'},{transform:'translateY(2px)',offset:.8},{transform:'none'}],380,'cubic-bezier(.18,.7,.25,1)')
   animate(bg,[{opacity:.42,transform:'translateY(-28px)'},{opacity:1,transform:'none'}],320)
 }else if(anim==='resume'&&before&&$('.full')){
   const el=$('.full'),b=el.getBoundingClientRect()
   const dx=(before.x-b.x+(before.width-b.width)*.5)/scale,dy=(before.y-b.y+(before.height-b.height)*.5)/scale
   const z=Math.min(1,before.width/b.width)
   animate(el,[{transform:`translate3d(${dx}px,${dy}px,0) scale(${z})`,borderRadius:'80px',opacity:.68},{opacity:1,offset:.3},{transform:'none',opacity:1,borderRadius:'0px'}],395)
 }
 else if(anim==='new'&&call.phase==='ring')entrance()
 else if(anim==='new')animate($('.full'),[{opacity:0,transform:'translateY(12px) scale(.972)'},{opacity:1,transform:'none'}],340)
 else if(anim==='video')animate($('.film,.portrait'),[{opacity:.4,transform:'scale(1.035)'},{opacity:1,transform:'none'}],330)
 else if(anim==='swap')animate($('.film'),[{opacity:.5,transform:'scale(.98)'},{opacity:1,transform:'none'}],250)
 if(mini||!exists)markRead()
 drawMeter()
}

