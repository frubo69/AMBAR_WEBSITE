 // ── строки списка чатов ──
 // Написали — строка едет наверх поверх остальных, а те уступают ей место, все одной пружиной. Незнакомая проступает.
 // Сроки и ход — как в телеграме (ListView, ChatListBadgeNode). prev — прежние строки, places — где они были видны.
 const rideAt=row=>row.offsetTop+(row._ride?.playState==='running'?new DOMMatrixReadOnly(getComputedStyle(row).transform).m42:0)
 function rideRows(rows,prev,places){
   const far=inboxReel.roll.clientHeight,ways=rows.map(row=>Math.max(-far,Math.min(far,places.get(row.dataset.key)-row.offsetTop))||0)
   const isUp=ways.filter(y=>y>0).length<=ways.filter(y=>y<0).length    // переставили ту, что едет одна
   rows.forEach((row,i)=>{
     const was=prev.get(row.dataset.key),way=ways[i]
     if(!was)return void(prev.size&&motion(row,[{opacity:0},{opacity:1}],250,{easing:'ease-in-out'}))
     row._ride?.cancel()
     const ride=row._ride=way?motion(row,stages(SETTLE,k=>({transform:'translateY('+way*(1-k)+'px)'})),400,{easing:'linear'}):null
     row.classList.toggle('isRiding',!!ride&&way>0===isUp)
     const over=()=>{if(row._ride===ride)row.classList.remove('isRiding')}
     ride?.finished.then(over,over)
     if(was!==row)popCount(row,$('.rowUnread',was),$('.rowUnread',row))
   })
 }
 // Счётчик появился — выскакивает чуть больше себя; прибавилось — вздрагивает, и новое число приезжает снизу; прочитали —
 // сжимается. У чата без звука не скачет.
 function popCount(row,was,now){
   if(!was&&!now||was?.textContent===now?.textContent||reduced())return
   const isLoud=!$('.rowMuted',row),grow=(ms,...list)=>motion(now,list.map(([scale,offset])=>({scale,offset,easing:'ease-in-out'})),ms,{easing:'linear'})
   if(!now){
     was.classList.add('isGoing');$('.rowState',row).append(was)
     const over=()=>was.remove()
     return void motion(was,[{scale:1},{scale:0}],120,{easing:'ease-in-out',fill:'both'}).finished.then(over,over)
   }
   if(!was)return void(isLoud?grow(320,[0],[1.2,.625],[1]):grow(200,[0],[1]))
   if(isLoud&&parseInt(now.textContent)>parseInt(was.textContent))grow(240,[1],[1.2],[1])
   if(!was.textContent||!now.textContent)return
   const text=now.textContent,digits=(value,...frames)=>{
     const el=document.createElement('span')
     el.textContent=value;now.append(el)
     return motion(el,frames,150,{easing:'ease-in-out',fill:'both'})
   }
   now.textContent=''
   const over=()=>{now.textContent=text}
   digits(was.textContent,{opacity:1,translate:'0 0'},{opacity:0,translate:'0 -8px'})
   digits(text,{opacity:0,translate:'0 8px'},{opacity:1,translate:'0 0'}).finished.then(over,over)
 }
