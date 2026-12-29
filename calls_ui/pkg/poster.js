
function ringScreen(person){
 const kind=call.requested?'Видеозвонок':'Аудиозвонок'
 const calltype=call.requested?'Video':'Phone'
 const who=`<div class="posterName"><div class="inviteType">${icon(calltype,16)} AMBAR <b>·</b> ${kind}${districtText(person)}</div>${callIdentity(person)}</div>`
 const core=`<div class="portrait"><canvas class="voiceArt" aria-hidden="true"></canvas>${avatar(person,false,'large')}</div>`
 const reject=btnRound('decline','EndCall','Отклонить','red').replace('<button ','<button aria-description="Без сообщения" ')
 const reply=btnRound('reply','MessageCircle','Сообщение','answerText').replace('<button ','<button aria-expanded="false" aria-description="Выберите фразу, чтобы отклонить звонок с ответом" ')
 const slide=`<div class="slider"><div><span>Сдвиньте для ответа</span>${icon('ChevronRight',18)}</div>${btn('slide',icon(calltype,29),'grab','Ответить на звонок')}</div>`
 const answer=`<div class="inways"><i class="replyGlass" aria-hidden="true"></i><div class="answers">${reject}${reply}</div>${slide}</div>`
 return `<div class="full ring ${lockscreen?'lock':''}" role="group" aria-label="Входящий вызов · ${esc(person.name)}">${who}${core}<div class="bottomcall">${answer}</div></div>`
}
function entrance(){
 const el=$('.full.ring')
 if(!el||reduce.matches)return
 animate(el.querySelector('.portrait'),[{transform:'scale(.92)',opacity:.46},{transform:'none',opacity:1}],540)
 animate(el.querySelector('.posterName'),[{transform:'translateY(-8px)',opacity:0},{transform:'none',opacity:1}],395)
 animate(el.querySelector('.inways'),[{transform:'translateY(16px)',opacity:0},{transform:'none',opacity:1}],420)
}
function awaitConnection(){
 const layer=$('.full.ring')
 if(!layer||reduce.matches)return null
 resonance.join=performance.now()
 const before=layer.querySelector('.avatar').getBoundingClientRect()
 const slide=layer.querySelector('.slider').getBoundingClientRect()
 return ()=>{
   const at=$('.portrait .avatar')?.getBoundingClientRect(), deck=$('.deck')
   if(!at?.width)return
   const x=(before.x+before.width/2-at.x-at.width/2)/scale,y=(before.y+before.height/2-at.y-at.height/2)/scale
   animate($('.portrait'),[{transform:`translate(${x}px,${y}px) scale(${before.width/at.width})`},{transform:'none'}],555,'cubic-bezier(.27,.72,.24,1)')
   animate($('.callingname'),[{transform:'translateY(12px)',opacity:0},{opacity:0,offset:.21},{transform:'none',opacity:1}],480)
   animate($('.callnav'),[{opacity:0},{opacity:1}],380)
   if(deck){
     const frame=deck.getBoundingClientRect()
     const dy=(slide.y-frame.y+(slide.height-frame.height)/2)/scale
     const resize='translateY('+dy+'px) scale('+slide.width/frame.width+','+slide.height/frame.height+')'
     animate(deck,[{transform:resize},{transform:'scale(1.012,1.024)',offset:.75},{transform:'none'}],405)
     const actions=Array.from(deck.querySelectorAll('button'))
     actions.forEach((btn,i)=>{
       const distance=(i-(actions.length-1)/2)*-15
       const delay=(actions.length-1-i)*24
       btn.animate([{opacity:0,transform:'translate('+distance+'px, 6px) scale(.48)'},{opacity:1,transform:'scale(1.045)',offset:.74},{opacity:1,transform:'none'}],{duration:320,delay,fill:'backwards',easing:'cubic-bezier(.19,.8,.21,1)'})
     })
   }
 }
}

