 // ── конец поля: запись или «Отправить» ──
 // Всё движение — в foot.css; здесь только то, в каком поле виде. Чат открыли с черновиком — он стоит сразу.
 function keyRow(isFull,isEdit){
   const compose=$('.compose'),isNew=!compose._set
   $('.mic').hidden=isFull;$('.send').hidden=!isFull
   compose.classList.toggle('isFull',isFull);compose.classList.toggle('isEdit',isEdit)
   trimGone()
   if(!isNew)return
   compose._set=true
   compose.classList.add('isStill');void compose.offsetWidth;compose.classList.remove('isStill')
 }
 // Отправили — кадр с новым сообщением рисуется долго: конец поля ждёт его там, где был, иначе начало пути пропало бы.
 const holdRow=()=>$('.compose').getAnimations({subtree:true}).forEach(a=>{if(a instanceof CSSTransition)whenSeen(a)})
 // Плашка, которую убрали, гаснет на прежнем месте, но за край стекла держится: крестик не остаётся снаружи.
 function trimGone(){
   const gone=$('.refGone');if(!gone)return
   gone._trim?.cancel()
   const from=gone.offsetWidth,to=$('.write').offsetWidth-gone.offsetLeft-($('.compose').classList.contains('isFull')?0:46)
   if(from!==to)gone._trim=gone.animate([{width:from+'px'},{width:to+'px'}],{duration:400,easing:CALM,fill:'both'})
 }
 // Сафари ставит курсор, когда меняется выделение, а за самим полем его не двигает: плашка раскрылась — курсор остался на ней.
 // От нового оттенка он встаёт на место.
 function seatCaret(){
   const t=$('.entry')
   if(t&&t===focusedNode())t.style.caretColor=t.style.caretColor?'':'color-mix(in srgb,var(--blue) 99%,#000)'
 }
 // В поле до двенадцати строк, если над ним остаётся место, — как в телеграме.
 function tallest(t){
   const line=parseFloat(getComputedStyle(t).lineHeight)||22,free=openPart($('.feed')).height+$('.write').offsetHeight
   return line*Math.max(1,Math.min(12,Math.floor((free-44)/line)))
 }
