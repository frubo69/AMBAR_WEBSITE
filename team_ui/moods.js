 // ── набор реакций ──
 // Сверху — те, что ставят чаще, дальше недавние, свои наборы (own.js) и все эмодзи телефона (emoji.js). Чем пользуются, помнит
 // само устройство.
 const FIRST_MOODS='❤️ 🤝 🙉 🙈 🔥 💋 👍 👎 🥰 👏 😁 🤔 🤯 😱 🤬 😢'.split(' ')
 const POPULAR='🎉 🤩 🤮 💩 🙏 👌 🕊️ 🤡 🥱 🥴 😍 🐳 ❤️‍🔥 🌚 🌭 💯 🤣 ⚡ 🍌 🏆 💔 🤨 😐 🍓 🍾 🖕 😈 😴 😭 🤓 👻 👨‍💻 👀 🎃 😇 😨 ✍️ 🤗 🫡 🎅 🎄 ☃️ 💅 🤪 🗿 🆒 💘 🦄 😘 💊 🙊 😎 👾 🤷 😡 😂 😮 ✅ 💪 🚀 ✨ 🍺 🍻 💸'.split(' ')
 // Значки Lucide: лицензия в team_ui/pkg/LUCIDE-LICENSE.
 const FACE='<circle cx="12" cy="12" r="10"/><path d="M9 9h.01M15 9h.01"/>',MOOD_ICONS={
   clock:'<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>',
   heart:'<path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z"/>',
   up:'<path d="M7 10v12"/><path d="M15 5.88 14 10h5.83a2 2 0 0 1 1.92 2.56l-2.33 8A2 2 0 0 1 17.5 22H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.76a2 2 0 0 0 1.79-1.11L12 2a3.13 3.13 0 0 1 3 3.88Z"/>',
   down:'<path d="M17 14V2"/><path d="M9 18.12 10 14H4.17a2 2 0 0 1-1.92-2.56l2.33-8A2 2 0 0 1 6.5 2H20a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-2.76a2 2 0 0 0-1.79 1.11L12 22a3.13 3.13 0 0 1-3-3.88Z"/>',
   party:'<path d="M5.8 11.3 2 22l10.7-3.79M4 3h.01M22 8h.01M15 2h.01M22 20h.01"/><path d="m22 2-2.24.75a2.9 2.9 0 0 0-1.96 3.12c.1.86-.57 1.63-1.45 1.63h-.38c-.86 0-1.6.6-1.76 1.44L14 10M22 13l-.82-.33c-.86-.34-1.82.2-1.98 1.11-.11.7-.72 1.22-1.43 1.22H17M11 2l.33.82c.34.86-.2 1.82-1.11 1.98C9.52 4.9 9 5.52 9 6.23V7"/><path d="M11 13c1.93 1.93 2.83 4.17 2 5-.83.83-3.07-.07-5-2-1.93-1.93-2.83-4.17-2-5 .83-.83 3.07.07 5 2Z"/>',
   smile:'<circle cx="12" cy="12" r="10"/><path d="M18 13a6 6 0 0 1-6 5 6 6 0 0 1-6-5h12ZM9 9h.01M15 9h.01"/>',
   sad:FACE+'<path d="M16 16s-1.5-2-4-2-4 2-4 2"/>',angry:'<circle cx="12" cy="12" r="10"/><path d="M16 16s-1.5-2-4-2-4 2-4 2M7.5 8 10 9M14 9l2.5-1M9 10h.01M15 10h.01"/>',
   meh:FACE+'<path d="M8 15h8"/>',wow:FACE+'<circle cx="12" cy="15.5" r="2"/>',silly:FACE+'<path d="M7 13.5h10M14.5 13.5V16a2 2 0 0 1-4 0v-2.500"/>',
   star:icons.Star,hand:'<path d="M18 11V6a2 2 0 0 0-4 0v5M14 10V4a2 2 0 0 0-4 0v6M10 10.500V6a2 2 0 0 0-4 0v8"/><path d="M18 8a2 2 0 1 1 4 0v6a8 8 0 0 1-8 8h-2c-2.800 0-4.500-.86-5.990-2.340l-3.600-3.600a2 2 0 0 1 2.830-2.820L7 15"/>',
   cat:'<path d="M12 5c.67 0 1.35.09 2 .26 1.78-2 5.03-2.84 6.42-2.26 1.4.58-.42 7-.42 7 .57 1.07 1 2.24 1 3.44C21 17.900 16.970 21 12 21s-9-3-9-7.560c0-1.250.5-2.400 1-3.440 0 0-1.890-6.420-.5-7 1.390-.58 4.720.23 6.500 2.230A9.040 9.040 0 0 1 12 5ZM8 14v.5M16 14v.5M11.250 16.250h1.500L12 17l-.75-.75Z"/>',
   cup:'<path d="M17 11h1a3 3 0 0 1 0 6h-1M9 12v6M13 12v6M14 7.500c-1 0-1.440.5-3 .5s-2-.5-3-.5-1.720.5-2.500.5a2.500 2.500 0 0 1 0-5c.78 0 1.570.5 2.500.5S9.440 2 11 2s2 1.500 3 1.500 1.720-.5 2.500-.5a2.500 2.500 0 0 1 0 5c-.78 0-1.500-.5-2.500-.5Z"/><path d="M5 8v12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2V8"/>',
   car:icons.CarFront,ball:'<circle cx="12" cy="12" r="10"/><path d="M19.130 5.090C15.220 9.140 10 10.440 2.250 10.940M21.750 12.840c-6.620-1.410-12.140 1-16.380 6.320M8.560 2.750c4.370 6 6 9.420 8 17.720"/>',
   lamp:'<path d="M15 14c.2-1 .7-1.700 1.500-2.500 1-.9 1.500-2.200 1.500-3.500A6 6 0 0 0 6 8c0 1 .2 2.200 1.500 3.500.7.7 1.300 1.500 1.500 2.500M9 18h6M10 22h4"/>',
   hash:'<path d="M4 9h16M4 15h16M10 3 8 21M16 3l-2 18"/>',flag:'<path d="M4 22V4a1 1 0 0 1 .4-.8A6 6 0 0 1 8 2c3 0 5 2 7.333 2q2 0 3.067-.8A1 1 0 0 1 20 4v10a1 1 0 0 1-.4.8A6 6 0 0 1 16 16c-3 0-5-2-8-2a6 6 0 0 0-4 1.528"/>',
   back:'<path d="m12 19-7-7 7-7M19 12H5"/>'
 }
 const moodIcon=(name,size)=>'<svg width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+MOOD_ICONS[name]+'</svg>'
 // Настроения в строке поиска: одним нажатием — всё, что про это.
 const FEELINGS=[
   ['heart','Любовь','❤️ 🥰 😍 😘 💋 ❤️‍🔥 💘 💝 💖 💗 💓 💞 💕 😻 🫶 🤗 🫂 💌 🌹 💐 ❤️‍🩹 😽 💑 💏 🩷 🧡 💛 💚 💙 🩵 💜 🤎 🖤 🩶 🤍 💟 ❣️'],
   ['up','Согласен','👍 👌 👏 🤝 🙌 💪 ✅ 💯 🔥 🏆 🫡 🎯 👊 🤜 🤛 🤙 🤘 ✌️ 🆗 ☑️ ✔️ 🥇 👑 🫰 🤞 🙏 🙆'],
   ['down','Против','👎 🙅 ❌ 🚫 🛑 ⛔ 😒 🙄 🤮 🤢 💩 🤦 🥱 😤 🖕 🗑️ 🤨 😑 ✋'],
   ['party','Праздник','🎉 🥳 🎊 🍾 🥂 🍻 🍺 🎂 🎁 🎈 🎆 🎇 🪩 💃 🕺 🍰 🧁 🎄 🎅 🎶 🪅 🏆 ✨ 🧨'],
   ['smile','Смех','😂 🤣 😁 😄 😃 😀 😆 😅 🙂 😉 😊 😜 🤪 😝 😹 😸 😺 😎 🤭 😏'],
   ['sad','Грусть','😢 😭 😔 😞 ☹️ 🙁 😟 😥 😓 🥺 🥹 💔 😿 😩 😫 😣 😖 🥀 🌧️ 😮‍💨'],
   ['angry','Злость','😠 😡 🤬 😤 👿 😈 😾 💢 👊 🖕 🔪 💣 🧨 💥 🗯️ 🥊'],
   ['wow','Удивление','😮 😯 😲 😳 🤯 😱 🙀 👀 🫢 🫣 😦 😧 😨 🤩 ❗ ❓ 💥'],
   ['meh','Нет слов','😐 😑 😶 🫥 🤨 🧐 🤔 😏 🫤 😬 🤐 🤫 🙃 🗿 🤷 😴 💤 🦗'],
   ['silly','Дурачусь','🤪 😜 😝 😛 🤡 👻 🤓 🥸 🙃 👽 👾 🤖 💩 🦄 🐒 🙈 🙉 🙊 🫠 🥴 💀 🗿']
 ]
 const SHELVES=[['лица','Смайлы','smile'],['жесты','Жесты и люди','hand'],['природа','Природа','cat'],['еда','Еда и напитки','cup'],['места','Места и погода','car'],
   ['дела','Праздники и спорт','ball'],['вещи','Вещи','lamp'],['знаки','Знаки','hash'],['флаги','Флаги','flag']]
 const plainWord=text=>text.toLowerCase().replaceAll('ё','е').trim()
 let moodShelf=null
 function moodBook(){
   if(moodShelf)return moodShelf
   const words=new Map(),shelf={}
   for(const [name,text] of Object.entries(EMOJI))shelf[name]=text.split(/;\n?/).map(item=>{
     const k=item.indexOf(' '),emoji=item.slice(0,k)
     words.set(emoji,item.slice(k+1));return emoji
   })
   const lands=Intl.DisplayNames&&new Intl.DisplayNames('ru',{type:'region'})
   for(const land of LANDS.match(/../g)){
     const flag=String.fromCodePoint(...[...land].map(c=>c.charCodeAt()+127397))
     words.set(flag,'флаг '+(lands?.of(land)||land));shelf.флаги.push(flag)
   }
   return moodShelf={words,shelf}
 }
 const HABIT='ambar_team_moods'
 const habits=()=>{try{return JSON.parse(localStorage.getItem(HABIT))||{}}catch{return {}}}
 const keepHabits=all=>{try{localStorage.setItem(HABIT,JSON.stringify(all))}catch{}}
 function learnMood(emoji){
   const all=habits()
   all[emoji]=[(all[emoji]?.[0]||0)+1,Date.now()]
   keepHabits(Object.fromEntries(Object.entries(all).sort(([,a],[,b])=>b[1]-a[1]).slice(0,60)))
 }
 // Вперёд выходит то, что ставили хотя бы дважды, и чем давнее это было, тем меньше весит.
 function topMoods(){
   const now=Date.now(),loved=Object.entries(habits()).map(([emoji,[times,at]])=>[emoji,times*.5**((now-at)/12096e5)]).filter(([,weight])=>weight>1.4)
   return [...new Set([...loved.sort(([,a],[,b])=>b-a).map(([emoji])=>emoji),...FIRST_MOODS])].slice(0,16)
 }
 const recentMoods=top=>Object.entries(habits()).filter(([emoji])=>!top.includes(emoji)).sort(([,a],[,b])=>b[1]-a[1]).slice(0,16).map(([emoji])=>emoji)
 function moodSets(){
   const {shelf}=moodBook(),top=topMoods(),recent=recentMoods(top)
   return [{key:'top',list:top},...(recent.length?[{key:'recent',title:'Недавние',list:recent,canClear:true}]:[]),
     ...OWN.packs.map(({key,title,list})=>({key,title,list:list.map(o=>o.code)})),
     {key:'popular',title:'Популярные',list:POPULAR.filter(emoji=>!top.includes(emoji)&&!recent.includes(emoji))},
     ...SHELVES.map(([key,title])=>({key,title,list:shelf[key]}))]
 }
 // Слова ищем с начала: «лю» найдёт «любовь». Сперва то, что совпало целиком.
 function seekMoods(text){
   const asked=plainWord(text).split(/\s+/).filter(Boolean),{words}=moodBook(),found=[]
   const judge=(emoji,line)=>{
     const list=plainWord(line).split(' ')
     if(emoji!==text.trim()&&!asked.every(part=>list.some(word=>word.startsWith(part))))return
     found.push([asked.filter(part=>list.includes(part)).length,emoji])
   }
   for(const {list} of OWN.packs)for(const o of list)judge(o.code,o.words)
   for(const [emoji,line] of words)judge(emoji,line)
   return found.sort(([a],[b])=>b-a).map(([,emoji])=>emoji)
 }
 const moodFace=emoji=>OWN.of(emoji)?OWN.html(emoji):esc(emoji)

 // ── лист реакций ──
 // Рисует его холст, а не полторы тысячи кнопок: у нижнего края ряды заворачиваются, как на валике, — стилями такого не сделать.
 // Прокрутку ведёт сам телефон: поверх холста лежит пустой лист нужной высоты, и в нём кнопки только тех реакций, что сейчас
 // видны, — по ним нажимают, их читает диктор. Размеры и загиб — телеграма: сняты с его экрана и прочитаны в открытом коде.
 const GRID={line:42,find:8.5,sill:49,first:77,head:45,next:33,end:42,bend:21,roll:25,far:240,veil:6,cell:40,keep:40}
 const gridPics=new Map()       // ряды, нарисованные недавно: один ряд — одна картинка
 const blend=(a,b,k)=>a+(b-a)*k
 const curveAt=([a,b,c,d],x)=>{
   let t=x
   for(let i=0;i<8;i++){
     const k=1-t,miss=3*k*k*t*a+3*k*t*t*c+t*t*t-x,slope=3*k*k*a+6*k*t*(c-a)+3*t*t*(1-c)
     if(Math.abs(miss)<1e-4||!slope)break
     t=Math.max(0,Math.min(1,t-miss/slope))
   }
   const k=1-t
   return 3*k*k*t*b+3*k*t*t*d+t*t*t
 }
 // Где пружина (SPRINGS) в долю срока x.
 function springAt(kind,x){
   if(x<=0)return 0
   let from=0,way=0
   for(const [to,next,curve] of SPRINGS[kind]){
     if(x<to)return way+(next-way)*curveAt(curve,(x-from)/(to-from))
     from=to;way=next
   }
   return 1
 }
 const CALM_CURVE=CALM.match(/[\d.]+/g).map(Number),calmAt=x=>x>=1?1:curveAt(CALM_CURVE,Math.max(0,x))

 // Чем живёт реакция, пока на неё смотрят: сердце стучит, ладони хлопают, огонь дрожит. Остальные изредка качнутся или подпрыгнут.
 const MOVES={
   beat:'❤️ 💔 💘 💝 💖 💗 💓 💞 💕 💟 ❣️ ❤️‍🔥 ❤️‍🩹 🩷 🧡 💛 💚 💙 🩵 💜 🤎 🖤 🩶 🤍 💋 😍 🥰 😻 💌',shake:'😂 🤣 😹 😱 🥶 🫨 😡 🤬 😠 👿 😤 🤯 😨 😰 🚨 ⏰ 📱 📞 ☎️ 🔔 💢 💥 🧨 💣',
   flame:'🔥 🕯️ 🪔 💧 🌊 👻 🫠 🪼 🐙 💨 🌪️ 🎄',nod:'👍 👎 👌 🫡 ✅ 👆 👇 ☝️ 🔨 🪓 🙇 👊 ✊ 🐔 🐓 🦆',wave:'👋 🤚 🖐️ ✋ 🖖 🖕 🎉 🎊 🏳️ 🏴 🚩 🏁 🏴‍☠️ 🏳️‍🌈 🌴 🌷 🌹 🪭 🐍 🐟 🐠 🦈',
   clap:'👏 🙏 🤝 🙌 🫶 👐 🤲 🦋 🦇 🍻 🥂',spin:'⚽ 🏀 🏐 🎾 🥎 ⚾ 🎱 🪩 🌍 🌎 🌏 🌐 🌀 🛞 ⚙️ 🎡 🪙 💿 📀 ☀️ 🌞 ⭐ 🌟 💫 ✨ ❄️ 🎯 🥏 😵‍💫',
   hop:'🎃 🐸 🦘 🐰 🐇 🤩 🥳 🎁 💩 🧸 🐣 🐥 🐤 🏆 🎈 🚀 💯 🍄 🍓 🍑 🍒 🎲 🤡 🐶 🐱 🐵 🙈 🙉 🙊'
 }
 const moveOf=new Map(Object.entries(MOVES).flatMap(([kind,list])=>list.split(' ').map(emoji=>[emoji,kind])))
 const luckOf=emoji=>{let n=7;for(const c of emoji)n=(n*31+c.codePointAt(0))%9973;return n/9973}
 function stir(c,emoji,t){
   const luck=luckOf(emoji),kind=moveOf.get(emoji)||['hop','wave','beat'][luck*3|0],span=(moveOf.has(emoji)?2.6:5)+luck*5,k=(t+luck*97)%span
   if(k>=1)return false
   const fade=Math.sin(k*Math.PI),wave=Math.sin(k*Math.PI*2)
   if(kind==='beat'){const s=1+.16*Math.max(0,Math.sin(k*Math.PI*4))*(1-k*.5);c.scale(s,s)}
   else if(kind==='shake')c.translate(Math.sin(k*56)*1.3*fade,Math.sin(k*43)*.7*fade)
   else if(kind==='flame'){c.translate(0,14);c.transform(1,0,.12*Math.sin(k*17)*fade,1+.07*Math.sin(k*25)*fade,0,0);c.translate(0,-14)}
   else if(kind==='nod'){c.translate(0,12);c.rotate(-.24*Math.sin(k*Math.PI*3)*(1-k));c.translate(0,-12)}
   else if(kind==='wave'){c.translate(0,13);c.rotate(.2*Math.sin(k*Math.PI*4)*fade);c.translate(0,-13)}
   else if(kind==='clap'){const s=.13*Math.sin(k*Math.PI*6)*fade;c.scale(1-s,1+s*.6)}
   else if(kind==='spin')c.rotate(Math.PI*2*calmAt(k))
   else{const up=Math.sin(Math.min(1,k/.8)*Math.PI);c.translate(0,13-5*up);c.scale(1-.1*wave*(1-k),1+.12*wave*(1-k));c.translate(0,-13)}
   return true
 }

 function moodGrid(board,m,{wide,tall,slot}){
   const canvas=$('canvas',board),scroller=$('.mmScroll',board),span=$('.mmSpan',scroller),top=$('.mmTop',board),find=$('.mmFind',board)
   const ratio=Math.min(3,globalThis.devicePixelRatio||2),g=canvas.getContext('2d'),flat=document.createElement('canvas'),f=flat.getContext('2d')
   const px=x=>Math.round(x*ratio)/ratio,width=Math.round(wide*ratio),side=Math.round(GRID.cell*ratio),step=slot+9,pitch=slot+8,isCalmNow=reduced()
   const look=getComputedStyle(board),{fontFamily}=getComputedStyle(root),soft=look.getPropertyValue('--mm-soft'),on=look.getPropertyValue('--mm-on')
   let rows=[],heads=[],high=0,mine=new Set(),hidden=null,press=null,born=null,bornKind='',old=new Map(),lost=[],slide=null,isDirty=true,lastAt=NaN,pack='',onPack=()=>{}
   const seek={at:0,from:0,to:0,t0:0},alive=new Map()
   canvas.width=width;canvas.height=Math.round(tall*ratio)
   // Валик: какая строчка ровного листа видна в каждой точке загиба, во сколько она уже и насколько погасла.
   const bends=Array.from({length:Math.round(GRID.bend*ratio)+1},(_,j)=>{
     const y=j/ratio;let a=0,b=Math.PI/2
     for(let i=0;i<22;i++){const c=(a+b)/2;if(GRID.roll*Math.sin(c)/(1+GRID.roll*(1-Math.cos(c))/GRID.far)<y)a=c;else b=c}
     const fade=Math.max(0,(y-GRID.bend+GRID.veil)/GRID.veil)
     return {s:GRID.roll*a*ratio,k:1/(1+GRID.roll*(1-Math.cos(a))/GRID.far),alpha:1-fade*fade}
   })
   flat.width=width;flat.height=Math.ceil(bends.at(-1).s)+2

   // Ряд обычных реакций одной картинкой; картинки ходят по кругу, новых холстов прокрутка не просит.
   function picture(row){
     const key=slot+' '+ratio+' '+row.list.map(({emoji})=>emoji).join(' ')
     let pic=gridPics.get(key)
     if(pic){gridPics.delete(key);gridPics.set(key,pic);return pic}
     if(gridPics.size>=GRID.keep){const oldest=gridPics.keys().next().value;pic=gridPics.get(oldest);gridPics.delete(oldest)}
     pic||=document.createElement('canvas')
     pic.width=side*8;pic.height=side
     const p=pic.getContext('2d')
     p.scale(ratio,ratio);p.font=slot*.8334+'px '+fontFamily;p.textAlign='center'
     // Строка стоит так же, как в полосе: посередине места, по росту букв самого шрифта.
     const {fontBoundingBoxAscent:up,fontBoundingBoxDescent:down}=p.measureText('0'),base=GRID.cell/2+(Math.round(up)-Math.round(down))/2
     row.list.forEach(({emoji},i)=>{if(!OWN.of(emoji))p.fillText(emoji,GRID.cell*(i+.5),base)})
     gridPics.set(key,pic)
     return pic
   }
   const onScreen=()=>{
     const at=scroller.scrollTop,list=new Map()
     for(let r=firstRow(at-24);r<rows.length&&rows[r].y<at+tall;r++)rows[r].list?.forEach(({emoji,x})=>{if(!list.has(emoji))list.set(emoji,[x,rows[r].y-at])})
     return list
   }
   function show(sets,kind=''){
     let y=GRID.first
     old=kind==='swap'&&!isCalmNow?onScreen():new Map()
     rows=[];heads=[]
     sets.forEach(({key,title,list,canClear},k)=>{
       heads.push({key,y:k?y:0})
       if(title){rows.push({y,title,canClear});y+=GRID.next}
       let row=null,seat=0
       for(const emoji of list){
         const size=OWN.of(emoji)?.wide?2:1
         if(!row||seat+size>8){if(row)y+=step;rows.push(row={y,list:[],isFirst:!k&&!row});seat=0}
         row.list.push({emoji,size,x:2+pitch*(seat+size/2)});seat+=size
       }
       y+=GRID.head
     })
     high=Math.max(y-GRID.head+GRID.end,0)
     mine=new Set(moodsOf(m).filter(([,ids])=>ids.includes(me)).map(([emoji])=>emoji))
     for(const el of alive.values())el.remove()
     alive.clear();slide=null
     span.style.height=high+'px';scroller.scrollTop=0
     const now=old.size?onScreen():old
     lost=[...old].filter(([emoji])=>!now.has(emoji))
     bornKind=isCalmNow?'':kind;born=bornKind?motion(canvas,[{opacity:1},{opacity:1}],900,{easing:'linear'}):null
     sync(0);paint()
   }
   const firstRow=y=>{let a=0,b=rows.length;while(a<b){const k=a+b>>1;if(rows[k].y<y)a=k+1;else b=k}return a}
   // Кнопки — у видимых рядов и немного вокруг.
   function sync(at){
     const from=at-step,to=at+scroller.clientHeight+step
     for(const [i,el] of alive)if(rows[i].y<from||rows[i].y>to){el.remove();alive.delete(i)}
     for(let i=firstRow(from);i<rows.length&&rows[i].y<=to;i++){
       if(alive.has(i))continue
       const {y,list,title,canClear}=rows[i],el=document.createElement('div')
       el.className=title?'mmHead':'mmKeys';el.style.top=y-(title?22:step/2)+'px'
       if(title)el.innerHTML='<span role="heading" aria-level="3">'+esc(title)+'</span>'+(canClear?'<button type="button" class="mmForget" aria-label="Очистить недавние"></button>':'')
       else el.innerHTML=list.map(({emoji,size})=>btn('react:'+m.id+':'+emoji,OWN.of(emoji)?.name||emoji,'<span></span>','mmKey'+(size>1?' wide':''),mine.has(emoji)?'aria-pressed="true"':'')).join('')
       const next=[...alive.keys()].filter(k=>k>i).sort((a,b)=>a-b)[0]
       scroller.insertBefore(el,next===undefined?null:alive.get(next));alive.set(i,el)
     }
   }

   function item(c,row,i,pic,shift,t,age){
     const {emoji,size:cells}=row.list[i]
     let {x}=row.list[i],{y}=row,size=1,alpha=1
     if(emoji===hidden)return
     if(bornKind==='grow'&&!(row.isFirst&&i<7)&&age<900){
       const wait=100*(1-(1-Math.min(1,Math.max(0,(y-GRID.first)/tall)))**3)
       alpha=Math.max(0,Math.min(1,(age-wait)/150));size=.01+.99*springAt('pop',(age-wait)/600)
     }else if(bornKind==='swap'&&age<300){
       const was=old.get(emoji),k=calmAt(age/300)
       if(was){x=blend(was[0],x,k);y=blend(was[1],y,k)}else{alpha=Math.min(1,age/150);size=.6+.4*k}
     }
     if(alpha<=0)return
     if(press?.emoji===emoji&&press.row===row){
       const k=Math.min(1,(performance.now()-press.t)/120)
       size*=1-.14*(press.isUp?1-k:k)
       if(press.isUp&&k>=1)press=null
     }
     c.save();c.globalAlpha=alpha;c.translate(px(x),px(y+shift))
     if(mine.has(emoji)){const w=slot*cells;c.fillStyle=on;c.beginPath();c.roundRect(-w/2,-slot/2,w,slot,8);c.fill();size*=.8}
     if(size!==1)c.scale(size,size)
     if(OWN.of(emoji))OWN.draw(c,emoji,slot*.92,isCalmNow?-1:t,ratio)
     else{if(!isCalmNow&&age>900)stir(c,emoji,t);c.drawImage(pic,i*side,0,side,side,-GRID.cell/2,-GRID.cell/2,GRID.cell,GRID.cell)}
     c.restore()
   }
   // Часть листа от from до to; shift — где на холсте его начало.
   function strip(c,shift,from,to,t,age){
     for(let r=firstRow(from-24);r<rows.length&&rows[r].y<to+24;r++){
       const row=rows[r]
       if(row.title){
         const y=px(row.y+shift),x=wide-20
         c.globalAlpha=bornKind&&age<200?age/200:1;c.fillStyle=c.strokeStyle=soft;c.font='500 13px '+fontFamily;c.textAlign='center';c.textBaseline='middle'
         c.fillText(row.title.toUpperCase(),wide/2,y)
         if(row.canClear){c.lineWidth=1.5;c.lineCap='round';c.beginPath();c.moveTo(x-4.5,y-4.5);c.lineTo(x+4.5,y+4.5);c.moveTo(x+4.5,y-4.5);c.lineTo(x-4.5,y+4.5);c.stroke()}
         continue
       }
       const pic=row.list.some(({emoji})=>!OWN.of(emoji))&&picture(row)
       for(let i=0;i<row.list.length;i++)item(c,row,i,pic,shift,t,age)
     }
     if(lost.length&&age<150){
       const k=age/150
       for(const [emoji,[x,y]] of lost){
         c.save();c.globalAlpha=1-k;c.translate(x,y+shift);c.scale(1-.4*k,1-.4*k)
         if(OWN.of(emoji))OWN.draw(c,emoji,slot*.92,-1,ratio)
         else{c.font=slot*.8334+'px '+fontFamily;c.textAlign='center';c.textBaseline='middle';c.fillText(emoji,0,0)}
         c.restore()
       }
     }
     c.globalAlpha=1
   }
   // Лист, прокрученный до at, в полосе холста от a до b: до загиба — ровно, дальше — по валику.
   function view(at,line,a,b,t,age){
     const flatEnd=tall-GRID.bend,shift=line-at
     if(a<flatEnd){
       const low=Math.min(b,flatEnd)
       g.save();g.beginPath();g.rect(0,a,wide,low-a);g.clip();strip(g,shift,a-shift,low-shift,t,age);g.restore()
     }
     if(b<=flatEnd)return
     const start=flatEnd-shift,y0=Math.round(flatEnd*ratio)
     f.setTransform(ratio,0,0,ratio,0,0);f.clearRect(0,0,wide,flat.height/ratio)
     strip(f,-start,start,start+flat.height/ratio,t,age)
     g.save();g.setTransform(1,0,0,1,0,0)
     for(let j=Math.max(0,Math.floor((a-flatEnd)*ratio));j<Math.min(bends.length-1,Math.ceil((b-flatEnd)*ratio));j++){
       const {s,k,alpha}=bends[j],w=width*k
       g.globalAlpha=alpha
       g.drawImage(flat,0,s,width,Math.max(1,bends[j+1].s-s),(width-w)/2,y0+j,w,1)
     }
     g.restore()
   }
   function paint(){
     const clock=performance.now(),t=clock/1000,age=born?born.currentTime??0:1e4
     if(born&&age>=900){born=null;bornKind=''}
     if(seek.t0){const x=(clock-seek.t0)/300;seek.at=blend(seek.from,seek.to,calmAt(x));if(x>=1)seek.t0=0}
     const k=seek.at,line=GRID.line*(1-k),sill=line+GRID.sill*k,at=scroller.scrollTop
     g.setTransform(ratio,0,0,ratio,0,0);g.globalAlpha=1;g.clearRect(0,0,wide,tall)
     let seen=at
     if(slide){
       const x=calmAt((clock-slide.t0)/400),{from}=slide,way=at>from?1:-1,room=tall-line
       if(Math.abs(at-from)<=room*1.4){seen=blend(from,at,x);view(seen,line,sill,tall,t,age)}
       else{
         // Далеко — едет один экран: прежний уходит, новый приходит следом.
         const gone=from+way*room*x,come=at-way*room*(1-x),edge=Math.max(sill,way>0?tall-room*x:line+room*x)
         view(way>0?gone:come,line,sill,edge,t,age);view(way>0?come:gone,line,edge,tall,t,age)
         seen=from<60?gone:come
       }
       if(x>=1)slide=null
     }else view(at,line,sill,tall,t,age)
     const y=px(line+GRID.find-seen*(1-k))
     top.style.clipPath='inset('+(k?0:line)+'px 0 0)';find.style.transform='translateY('+y+'px)';find.style.visibility=y<line-GRID.line-2?'hidden':''
     lastAt=at;isDirty=false
     const now=heads.findLast(h=>h.y<=at+70)?.key
     if(now!==pack){pack=now;onPack(now)}
   }
   function live(){
     if(!canvas.isConnected)return
     const at=scroller.scrollTop
     if(at!==lastAt)sync(at)
     if(at!==lastAt||isDirty||born||slide||seek.t0||press||!isCalmNow)paint()
     requestAnimationFrame(live)
   }
   requestAnimationFrame(live)

   scroller.addEventListener('pointerdown',e=>{
     const key=e.target.closest('.mmKey'),i=key&&[...alive].find(([,el])=>el.contains(key))?.[0]
     if(i!==undefined&&key)press={emoji:key.dataset.action.split(':')[2],row:rows[i],t:performance.now()}
   })
   for(const name of ['pointerup','pointercancel','pointerleave'])scroller.addEventListener(name,()=>{if(press&&!press.isUp){press.isUp=true;press.t=performance.now()}})
   scroller.addEventListener('click',e=>{
     if(!e.target.closest('.mmForget'))return
     const top=topMoods()
     keepHabits(Object.fromEntries(Object.entries(habits()).filter(([emoji])=>top.includes(emoji))))
     haptic();show(moodSets(),'swap')
   })
   // Стрелки ходят по рядам, в том числе по тем, чьих кнопок ещё нет.
   scroller.addEventListener('keydown',e=>{
     const way={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key],key=e.target.closest('.mmKey')
     if(!way||!key)return
     e.preventDefault();e.stopPropagation()
     let r=[...alive].find(([,el])=>el.contains(key))[0],i=[...key.parentElement.children].indexOf(key)+way[0]
     const {x}=rows[r].list[i-way[0]],turn=way[1]||(i<0?-1:i>=rows[r].list.length?1:0)
     if(turn){
       do r+=turn;while(rows[r]?.title)
       if(!rows[r])return
       const {list}=rows[r]
       i=way[1]?list.reduce((best,it,k)=>Math.abs(it.x-x)<Math.abs(list[best].x-x)?k:best,0):turn>0?0:list.length-1
     }
     const {y}=rows[r],at=scroller.scrollTop,room=scroller.clientHeight
     if(y<at+40)scroller.scrollTop=y-GRID.first;else if(y>at+room-50)scroller.scrollTop=y-room+50
     sync(scroller.scrollTop);alive.get(r).children[i].focus({preventScroll:true})
   })
   // Поле поиска лежит над листом и закрывает собой его прокрутку: потянули за поле — ведём лист сами, и отпущенный он доезжает.
   let grab=null,fling=0
   const coast=(speed,last)=>{
     const mark=++fling,go=now=>{
       if(mark!==fling||!canvas.isConnected)return
       const time=Math.min(32,now-last);last=now
       scroller.scrollTop+=speed*time;speed*=.998**time
       if(Math.abs(speed)>.02)requestAnimationFrame(go)
     }
     requestAnimationFrame(go)
   }
   find.addEventListener('pointerdown',e=>{fling++;if(!seek.to&&e.isPrimary)grab={id:e.pointerId,y:e.clientY,at:scroller.scrollTop,log:[[e.timeStamp,e.clientY]]}})
   scroller.addEventListener('pointerdown',()=>{fling++})
   find.addEventListener('pointermove',e=>{
     if(grab?.id!==e.pointerId)return
     const by=grab.y-e.clientY
     if(!grab.isOn&&Math.abs(by)<7)return
     grab.isOn=true;grab.log.push([e.timeStamp,e.clientY])
     while(grab.log.length>2&&e.timeStamp-grab.log[0][0]>90)grab.log.shift()
     scroller.scrollTop=grab.at+by
   })
   for(const name of ['pointerup','pointercancel'])find.addEventListener(name,e=>{
     if(grab?.id!==e.pointerId)return
     const {isOn,log}=grab,[t0,y0]=log[0],[t1,y1]=log.at(-1)
     grab=null
     if(!isOn)return
     find.isSpent=true;setTimeout(()=>{find.isSpent=false},60)
     if(name==='pointerup'&&t1>t0&&e.timeStamp-t1<60)coast((y0-y1)/(t1-t0),performance.now())
   })
   find.addEventListener('click',e=>{if(find.isSpent){e.preventDefault();e.stopPropagation()}},true)
   return {
     show,
     hide(emoji){hidden=emoji;paint()},
     onPack(fn){onPack=fn;fn(pack)},
     // К разделу.
     go(key){
       const head=heads.find(h=>h.key===key),from=scroller.scrollTop
       if(!head)return
       const to=Math.max(0,Math.min(high-scroller.clientHeight,head.y-22))
       fling++;scroller.scrollTop=to;sync(scroller.scrollTop)
       if(!isCalmNow&&Math.abs(to-from)>1)slide={from,t0:performance.now()}
       paint()
     },
     // Ищут — ряд наборов уходит вверх, поле встаёт на его место и больше не прокручивается.
     seek(isOn){
       if(seek.to===+isOn)return
       scroller.classList.toggle('whole',isOn)
       Object.assign(seek,{from:seek.at,to:+isOn,t0:isCalmNow?0:performance.now()})
       if(isCalmNow)seek.at=seek.to
       isDirty=true
     }
   }
 }

 // Что стоит вокруг листа: ряд наборов, черта под ним и поле поиска с настроениями.
 function boardHtml(){
   const pack=(key,title,face)=>'<button type="button" class="mmPack" data-pack="'+key+'" aria-label="'+esc(title)+'">'+face+'</button>'
   return '<div class="mmBoard"><canvas aria-hidden="true"></canvas><div class="mmPacks" role="tablist"><i class="mmPick"></i>'+pack('top','Часто ставите',moodIcon('clock',26))+
     OWN.packs.map(({key,title,face})=>pack(key,title,OWN.html(face))).join('')+pack('popular','Популярные',moodIcon('star',26))+
     SHELVES.map(([key,title,face])=>pack(key,title,moodIcon(face,26))).join('')+'</div><i class="mmLine"></i>'+
     '<div class="mmTop"><div class="mmFind"><div class="mmField"><span class="mmLens">'+icon('Search',20)+moodIcon('back',20)+'</span>'+
     '<input type="search" aria-label="Поиск реакций" placeholder="Поиск" maxlength="40" autocomplete="off" autocapitalize="off" autocorrect="off" enterkeyhint="search" spellcheck="false">'+
     '<div class="mmFeels"><i class="mmPick"></i><span class="mmWord">Поиск</span>'+FEELINGS.map(([key,title])=>'<button type="button" class="mmFeel" data-feel="'+key+'" aria-label="'+title+'">'+moodIcon(key,24)+'</button>').join('')+'</div></div>'+
     '<button type="button" class="mmWipe" aria-label="Очистить поиск" hidden>'+icon('X',16)+'</button><button type="button" class="mmQuit">Отмена</button></div></div>'+
     '<div class="mmScroll"><div class="mmSpan"></div></div><p class="mmNone" role="status" hidden>Эмодзи не найдены</p></div>'
 }
 function wireBoard(board,grid){
   const field=$('input',board),wipe=$('.mmWipe',board),none=$('.mmNone',board),packs=$('.mmPacks',board),feels=$('.mmFeels',board),lens=$('.mmLens',board)
   let feel=null,asked=''
   // Кружок под выбранным: появляется на месте, дальше переезжает, приседая по дороге.
   const mark=(box,key)=>{
     const dot=$('.mmPick',box),was=dot.classList.contains('on')&&dot.offsetLeft+parseFloat(dot.style.translate||0)
     dot.classList.toggle('on',!!key)
     for(const el of $$('button',box))el.setAttribute('aria-pressed',el===key)
     if(!key)return
     const x=key.offsetLeft+key.offsetWidth/2-14
     dot.style.translate=x+'px 0'
     if(was===false)bounce(dot,'pop',500,p=>({scale:.1+.9*p}))
     else if(Math.abs(was-x)>1){motion(dot,[{translate:was+'px 0'},{translate:x+'px 0'}],350,{easing:CALM});motion(dot,[{scale:1},{scale:.75},{scale:1}],350,{easing:'ease-in-out'})}
   }
   const into=(box,el,ms='smooth')=>{const x=el.offsetLeft+el.offsetWidth/2-box.clientWidth/2;box.scrollTo({left:Math.max(0,x),behavior:reduced()?'auto':ms})}
   const list=()=>{
     const found=feel?FEELINGS.find(([key])=>key===feel)[2].split(' '):asked?seekMoods(asked):null
     grid.show(found?[{key:'found',list:found}]:moodSets(),'swap')
     none.hidden=!found||found.length>0
   }
   const feelOn=key=>{
     feel=key===feel?null:key
     const el=feel&&$('[data-feel="'+feel+'"]',feels)
     lens.classList.toggle('back',!!feel);mark(feels,el);if(el)into(feels,el);else feels.scrollTo({left:0,behavior:'smooth'})
     haptic();list()
   }
   grid.onPack(key=>{const el=$('[data-pack="'+key+'"]',packs);mark(packs,el);if(el)into(packs,el)})
   packs.onclick=e=>{const key=e.target.closest('.mmPack')?.dataset.pack;if(!key)return;haptic();if(feel)feelOn(feel);grid.go(key)}
   feels.onclick=e=>{const key=e.target.closest('.mmFeel')?.dataset.feel;if(key)feelOn(key);else field.focus({preventScroll:true})}
   lens.onclick=()=>feel?feelOn(feel):field.focus({preventScroll:true})
   field.onfocus=()=>{if(feel)feelOn(feel);board.classList.add('seeking');grid.seek(true)}
   field.oninput=()=>{wipe.hidden=!field.value;const now=field.value.trim();if(now!==asked){asked=now;list()}}
   field.onkeydown=e=>{if(e.key==='Enter')field.blur()}
   wipe.onpointerdown=wipe.onmousedown=e=>e.preventDefault()        // фокус остаётся в поле
   wipe.onclick=()=>{field.value='';field.oninput();field.focus({preventScroll:true})}
   $('.mmQuit',board).onclick=()=>{field.value='';field.oninput();field.blur();board.classList.remove('seeking');grid.seek(false)}
 }
