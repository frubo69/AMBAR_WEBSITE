// ── плеер сверху ──
// Полоска под шапкой — как в телеграме на айфоне: стекло, две мелкие строки посередине, пауза, скорость, крестик и тонкая линия
// по нижнему краю. Место и ход ей дают slotOf и playerOf (glide.js), звук ведёт playback.js пакета. Кривая и срок сняты с
// записи экрана телеграма: полоска вырастает из своей середины и уходит в неё же одним и тем же ходом.
const DECK={ms:400,ease:'cubic-bezier(.38,.7,.125,1)',slip:10,page:300}
function deckHtml(presets){
 const button=(name,label,body)=>'<button type="button" class="pb'+name+'" aria-label="'+label+'">'+body+'</button>'
 const skip='<svg width="15" height="15" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M4 5q0-2 2-1l10 6.8V5a1.65 1.65 0 0 1 3.3 0v14a1.65 1.65 0 0 1-3.3 0v-5.8L6 20q-2 1-2-1Z"/></svg>'
 const cross='<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.33" aria-hidden="true"><path d="M1 1l10 10M11 1 1 11"/></svg>'
 const dashes='<svg width="19.3" height="19.3" viewBox="0 0 19.3 19.3" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="1.33" aria-hidden="true"><path d="'+
   [.67,18.63].map(y=>'M.67 '+y+'h.96M4.64 '+y+'h3.99M11.64 '+y+'h6.99').join('')+'"/></svg>'
 const page=(name,kind)=>'<span class="'+name+'"><strong></strong><span'+kind+'></span></span>'
 return '<div class="pbRow">'+
   button('Info','Перейти к сообщению','<span class="pbThumb" hidden></span><span class="pbReel">'+page('pbCaption',' class="pbKind"')+
     page('pbCaption pbBefore','')+page('pbCaption pbAfter','')+'</span>')+
   button('Prev','Предыдущий трек',skip)+button('Toggle','Воспроизвести','<i class="pbGlyph" aria-hidden="true"></i>')+button('Next','Следующий трек',skip)+
   button('Rate','Скорость воспроизведения','<span>1X</span>'+dashes)+button('Close','Закрыть плеер',cross)+
   '<div class="pbTrack"><div class="pbLine"></div></div></div>'+
   '<input class="pbSeek" aria-label="Перемотка" type="range" min="0" max="1000" value="0">'+
   '<div class="pbOptions" role="group" aria-label="Скорость воспроизведения" hidden><label><output></output><input type="range" min="2" max="25" value="10" aria-label="Скорость воспроизведения"></label><div>'+
   presets.map(n=>'<button type="button" value="'+n+'">'+(n===1?'Обычная':n+'x')+'</button>').join('')+'</div></div>'
}
// Длинное название теряет середину, а не хвост.
function deckName(el,name){
 if(el.dataset.name===name)return
 el.dataset.name=name
 const letters=Array.from(name.normalize('NFC'))
 let cut=letters.length-Math.min(12,letters.length>>1)
 while(letters[cut]===' ')cut++
 el.replaceChildren(...[letters.slice(0,cut),letters.slice(cut)].map(part=>{
   const span=document.createElement('span')
   span.textContent=part.join('')
   return span
 }))
}
const deckTitle=file=>file.name.replace(/\.[^.]+$/,'')
// Меню скорости вырастает из самой кнопки. Под общей прозрачностью стекло не размывает — проступает каждая часть сама.
function deckPop(menu){
 if(isCalm())return
 whenSeen(menu.animate([{scale:.05},{scale:1}],{duration:DECK.ms,easing:DECK.ease}))
 for(const el of menu.children)whenSeen(el.animate([{opacity:0},{opacity:1}],{duration:120}))
}
// Дорожки листают пальцем по названию, как страницы: дальше половины или броском — соседняя. Скорость на это время гаснет.
// near(±1) — соседняя запись, show(прежняя, следующая) — подписать обе страницы, turn(±1) — играть её.
function deckPages(bar,{near,show,turn}){
 const zone=bar.querySelector('.pbInfo'),reel=bar.querySelector('.pbReel')
 let drag=null,ride=null,isMoved=false
 const put=x=>{reel.style.translate=x?x+'px':''}
 zone.addEventListener('pointerdown',e=>{
   isMoved=false
   if(e.button||drag)return
   // Схватили на ходу: выбранная страница — уже текущая.
   ride?.land()
   const before=near(-1),after=near(1)
   if(!before&&!after)return
   drag={id:e.pointerId,x:e.clientX,before,after,wide:zone.clientWidth,at:0,past:[[e.timeStamp,e.clientX]],isOn:false}
   try{zone.setPointerCapture(e.pointerId)}catch{}
 })
 zone.addEventListener('pointermove',e=>{
   if(e.pointerId!==drag?.id)return
   const d=drag,by=e.clientX-d.x
   if(!d.isOn){
     if(Math.abs(by)<DECK.slip)return
     d.isOn=isMoved=true
     d.x+=Math.sign(by)*DECK.slip
     show(d.before,d.after)
     bar.classList.add('turning')
   }
   d.past=d.past.filter(p=>e.timeStamp-p[0]<90).concat([[e.timeStamp,e.clientX]])
   const x=e.clientX-d.x,end=(x>0?d.before:d.after)?d.wide:0,over=Math.abs(x)-end
   // За последней страницей лист тянется всё туже.
   d.at=over<=0?x:Math.sign(x)*(end+(1-1/(over*.55/d.wide+1))*d.wide)
   put(d.at)
 })
 const end=e=>{
   if(e.pointerId!==drag?.id)return
   const d=drag,[a]=d.past,b=d.past.at(-1)
   drag=null
   if(!d.isOn)return
   const pace=e.type==='pointerup'&&b[0]-a[0]>4?(b[1]-a[1])/(b[0]-a[0]):0,goal=d.at+pace*DECK.page
   const step=e.type!=='pointerup'?0:goal>d.wide/2&&d.before?-1:goal<-d.wide/2&&d.after?1:0
   const to=-step*d.wide,ms=isCalm()?1:Math.max(180,Math.min(380,pace?Math.abs(to-d.at)/Math.abs(pace)*2.2:380))
   const a1=reel.animate([{translate:d.at+'px'},{translate:to+'px'}],{duration:ms,easing:'cubic-bezier(.22,.78,.24,1)',fill:'both'})
   const mine=ride={land(){
     if(ride!==mine)return
     ride=null
     a1.cancel()
     bar.classList.remove('turning')
     if(step)turn(step)
   }}
   put(0)
   a1.onfinish=mine.land
 }
 zone.addEventListener('pointerup',end)
 zone.addEventListener('pointercancel',end)
 // Палец листал — «перейти к сообщению» он не нажимал.
 return {wasTurn:e=>isMoved&&!!e?.detail}
}
