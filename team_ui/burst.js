// ── мультик вокруг реакции (ставит tools/build_team_ui.py перед файлами пакета)
// У каждой реакции телеграма свой: кольцо и искры в миг посадки, потом по кругу выскакивают предметы, за ними вторая волна, и
// через полторы секунды чисто. Ход, места и сроки сняты с записи экрана, рисунки — свои: пламя, дым, капли, звёзды и галочки
// нарисованы здесь, остальное — значки самого телефона.
// Состав: цвет кольца, цвета искр, первая волна, вторая. Слово вместо значка — то, что рисуем сами.
const MOOD_CAST=(()=>{
 const tones=base=>['🏻','🏾','🏿','🏼','🏽',''].map(tone=>base+tone),hearts=['heart#ff3b5c','heart#ff8a00','heart#ffd60a','heart#34c759','heart#2f9bff','heart#b44dff']
 const kisses=['kiss#e01030','kiss#12b531','kiss#19d3e0','kiss#ff8a14','kiss#ff4fb0','kiss#2f6bff'],ticks=['tick#1fd11f','tick#2f9bff','tick#ff3fb4','tick#0b8a3a'],drops=Array(8).fill('drop')
 const stars=['star#ffe066','star#7fe3ff','star#ff8ad8','star#ffffff','star#ffc531','star#b9a4ff'],red=['#ff2d46',['#ff6b81','#ffc2cc']],gold=['#ffd21a',['#ffe066','#ff9f1a']]
 return {
   '❤️':[...red,['💖','💘','💗','💝','💓','💕'],hearts],'🥰':[...red,['💗','💕','🌹','💖','💞','💐'],hearts],'🤗':[...gold,['💛','🧸','🤗','💐','🧡','☕'],hearts],
   '🔥':['#ee1b0b',['#ffcb3d','#f5811f'],Array(6).fill('flame'),[]],
   '😘':[...red,['💌','🌹','💘','💐','💍','🎀'],kisses],'💋':[...red,['💌','🌹','💄','💘','💍','🍒'],kisses],
   '🙈':[...gold,['🍌','🙉','🌴','🍌','🙊','🥥'],['🍃','🍃','🍌','🍃','🍃','🍌']],'🙊':[...gold,['🍌','🙈','🌴','🍌','🙉','🥥'],['🍃','🍃','🍌','🍃','🍃','🍌']],
   '🤝':[...gold,['🤝🏻','🤝🏾','📝','🤝🏿','🖋️','🤝🏼'],[...ticks,'tick#ff8a14','tick#7a5cff']],
   '👍':[...gold,tones('👍'),stars],'👏':[...gold,tones('👏'),stars],'👌':[...gold,tones('👌'),stars],'🙏':[...gold,['🙏🏻','🕊️','🙏🏿','🙏🏾','🌿','🙏🏼'],stars],
   '💪':[...gold,['💪🏻','🏋️','💪🏿','💪🏾','🥇','💪🏼'],stars],'🫡':[...gold,['🎖️','🫡','⭐','🏅','🫡','⭐'],stars],
   '😂':[...gold,['😹','🤣','😆','😂','🤣','😄'],drops],'🤣':[...gold,['😹','😂','😆','🤣','😂','😄'],drops],'😁':[...gold,['😄','🎶','😁','🍿','😃','🍭'],stars],
   '😢':['#4db2ff',['#8fd6ff','#4db2ff'],['💧','🌧️','💔','☔','🥀','💧'],drops],'💔':[...red,['💔','🥀','🌧️','🖤','💔','☔'],drops],
   '👀':['#8fd6ff',['#ffffff','#8fd6ff'],['🔍','❓','👀','🔎','❗','👀'],stars],'🤔':[...gold,['❓','💡','💭','🧐','❔','🧠'],stars],'😮':[...gold,['❗','🤯','❕','😲','‼️','💥'],stars],
   '🎉':['#ff4fb0',['#ffe066','#7fe3ff'],['🎈','🎊','🥳','🎂','🎁','🎈'],stars],'💯':[...red,['🏆','💯','⭐','🎯','🥇','💯'],stars],
   '✅':['#34c759',['#9df0b2','#34c759'],['🏁','✅','🎯','☑️','👌','✅'],ticks.concat(ticks.slice(0,2))],
   '🤩':[...gold,['🌟','⭐','💫','🌟','⭐','💫'],stars],'✨':[...gold,['🌟','✨','💫','⭐','✨','🌟'],stars],'⚡':[...gold,['⚡','🌩️','⚡','🔋','⚡','💡'],stars],
   '🚀':['#8fa8ff',['#ffffff','#ffb020'],['🌟','🪐','🚀','🌙','⭐','🛰️'],stars],'😎':[...gold,['☀️','🌴','🕶️','🍹','🏖️','😎'],stars],'😴':['#8f9bff',['#ffffff','#8f9bff'],['💤','🌙','💤','⭐','🌛','💤'],stars]
 }
})()

const moodShow=(()=>{
 const SIDE=156,LAST=1.5                                            // холст в точках и сколько идёт
 // Места по кругу от значка в плашке: вбок, вниз, размер, когда выскочить и когда уйти.
 const FIRST=[[-11,-36,25,.1,.98],[29,-31,24,.13,1.1],[45,5,22,.19,.9],[25,34,25,.15,1.16],[-22,34,27,.17,1.24],[-42,-7,23,.21,1.02]]
 const SECOND=[[9,-45,16,.62,1.3],[45,-18,15,.68,1.36],[41,26,15,.58,1.28],[1,45,16,.72,1.42],[-41,18,15,.64,1.34],[-31,-30,15,.7,1.4],[52,2,13,.5,1.2],[-8,-22,12,.55,1.25]]
 // Пламя гаснет вразнобой: когда вспыхнуть, когда погаснуть и во сколько раз выше прочих.
 const BURN=[[.1,.44,1],[.12,.96,1.06],[.18,.58,.95],[.15,.84,1],[.17,1.1,1.28],[.19,.64,1.12]]
 const sprites=new Map(),TAU=Math.PI*2
 const clamp=x=>x<0?0:x>1?1:x,out=x=>1-(1-clamp(x))**3,mix=(a,b,k)=>a+(b-a)*k
 const pop=x=>{x=clamp(x);return 1+2.9*(x-1)**3+1.9*(x-1)**2}        // выскочить с перелётом
 // Случай у каждого мультика один и тот же: он нарисован, а не высыпан.
 const dice=seed=>()=>{seed=seed*16807%2147483647;return seed/2147483647}

 function sprite(name,ratio){
   const key=name+ratio
   if(sprites.has(key))return sprites.get(key)
   const [what,tint]=name.startsWith('kiss')?['💋',name.slice(4)]:[name],px=Math.round(34*ratio),c=document.createElement('canvas'),g=c.getContext('2d')
   c.width=c.height=px
   const put=()=>{g.font=px*.76+'px system-ui';g.textAlign='center';g.textBaseline='middle';g.fillText(what,px/2,px*.54)}
   put()
   if(tint){g.globalCompositeOperation='color';g.fillStyle=tint;g.fillRect(0,0,px,px);g.globalCompositeOperation='destination-in';put()}
   sprites.set(key,c)
   return c
 }
 function glyph(g,name,size,ratio){const s=size*1.32;g.drawImage(sprite(name,ratio),-s/2,-s/2,s,s)}

 function flame(g,h,t,seed){
   const sway=(a,b)=>Math.sin(t*a+seed*b),w=h*.33
   const tongue=(k,up,lean,nick)=>{
     const W=w*k,H=h*up,tip=lean*W
     g.beginPath();g.moveTo(0,0)
     g.bezierCurveTo(-W*1.3,0,-W*1.5,-H*.4,-W*.86,-H*(.62+nick))
     g.bezierCurveTo(-W*.72,-H*.5,-W*.5,-H*.5,-W*.42,-H*.56)
     g.bezierCurveTo(-W*.3,-H*.74,tip-W*.3,-H*.82,tip,-H)
     g.bezierCurveTo(tip+W*.34,-H*.74,W*.56,-H*.7,W*.62,-H*.5)
     g.bezierCurveTo(W*.74,-H*.52,W*.86,-H*.58,W*.92,-H*(.68-nick))
     g.bezierCurveTo(W*1.5,-H*.36,W*1.2,0,0,0);g.closePath()
   }
   tongue(1,1,.55*sway(17,3),.05*sway(23,5))
   g.lineWidth=1.1;g.lineJoin='round';g.strokeStyle='#d30d04';g.stroke()
   const heat=g.createLinearGradient(0,0,0,-h);heat.addColorStop(0,'#ff8a00');heat.addColorStop(.5,'#ff4a08');heat.addColorStop(1,'#f02206')
   g.fillStyle=heat;g.fill()
   tongue(.68,.66,.5*sway(19,4),.04*sway(21,2));g.fillStyle='#ff9f0a';g.fill()
   tongue(.42,.4,.4*sway(21,6),0);g.fillStyle='#ffe11a';g.fill()
 }
 // Клок пламени, оторвавшийся от верхушки.
 function lick(g,size){
   g.beginPath();g.moveTo(0,size*.5);g.quadraticCurveTo(-size*.5,0,size*.12,-size*.62);g.quadraticCurveTo(0,-size*.06,size*.3,size*.1);g.quadraticCurveTo(size*.26,size*.44,0,size*.5)
   g.fillStyle='#f5300a';g.strokeStyle='#d30d04';g.lineWidth=.7;g.fill();g.stroke()
 }
 function puff(g,k){
   const big=out(k/.22)*(1-.55*clamp((k-.45)/.55)),fade=1-clamp((k-.5)/.5)
   const blobs=[[-5.6,1,4.4],[-.6,-3.4,5.2],[5.2,-.4,4.2],[.8,2.6,3.9]].map(([x,y,r])=>[x*(1+.5*k),y*(1+.4*k)-7*k,r*big])
   g.globalAlpha*=.94*fade
   for(const [fill,more] of [['#cdbf9c',.6],['#f7f2e4',0]]){g.fillStyle=fill;g.beginPath();for(const [x,y,r] of blobs){g.moveTo(x+r+more,y);g.arc(x,y,Math.max(0,r+more),0,TAU)}g.fill()}
 }
 function star(g,r,tint){
   g.beginPath()
   for(let i=0;i<4;i++){const a=i*TAU/4;g[i?'quadraticCurveTo':'moveTo'](...(i?[0,0]:[]),Math.cos(a)*r,Math.sin(a)*r)}
   g.quadraticCurveTo(0,0,r,0);g.fillStyle=tint;g.fill()
   g.beginPath();g.arc(0,0,r*.2,0,TAU);g.fill()
 }
 function heart(g,r,tint){
   g.beginPath();g.moveTo(0,r*.92);g.bezierCurveTo(-r*1.5,-r*.1,-r*.95,-r*1.15,0,-r*.42);g.bezierCurveTo(r*.95,-r*1.15,r*1.5,-r*.1,0,r*.92)
   g.fillStyle=tint;g.fill()
   g.beginPath();g.ellipse(-r*.45,-r*.34,r*.2,r*.13,-.7,0,TAU);g.fillStyle='#ffffffa0';g.fill()
 }
 function drop(g,r){
   g.beginPath();g.moveTo(0,-r*1.35);g.bezierCurveTo(r*.3,-r*.6,r*.9,-r*.1,r*.9,r*.42);g.arc(0,r*.42,r*.9,0,Math.PI);g.bezierCurveTo(-r*.9,-r*.1,-r*.3,-r*.6,0,-r*1.35)
   const sea=g.createLinearGradient(0,-r,0,r*1.3);sea.addColorStop(0,'#a8e4ff');sea.addColorStop(1,'#2f9bff');g.fillStyle=sea;g.fill()
   g.beginPath();g.ellipse(-r*.36,r*.5,r*.16,r*.3,.3,0,TAU);g.fillStyle='#ffffffb0';g.fill()
 }
 function tick(g,r,tint){
   g.lineCap=g.lineJoin='round'
   for(const [width,alpha] of [[r*1.15,.28],[r*.62,1]]){
     g.globalAlpha=g.globalAlpha*alpha;g.lineWidth=width;g.strokeStyle=tint
     g.beginPath();g.moveTo(-r*.72,r*.05);g.lineTo(-r*.18,r*.62);g.lineTo(r*.82,-r*.66);g.stroke();g.globalAlpha=g.globalAlpha/alpha
   }
 }

 // Кольцо: круг в цвет реакции, в нём растёт дыра, от него остаётся тонкая черта.
 function ring(g,t,tint){
   if(t>.46)return
   const R=mix(7.5,15.5,out(t/.16))+mix(0,8.5,clamp((t-.08)/.36)),hole=t<.045?0:R-mix(7,.7,clamp((t-.05)/.12))
   g.globalAlpha=Math.min(clamp(.35+t*9),1-clamp((t-.3)/.16))
   g.beginPath();g.arc(0,0,R,0,TAU);if(hole>1)g.arc(0,0,hole,0,TAU,true);g.fillStyle=tint;g.fill()
   g.globalAlpha*=1-clamp((t-.14)/.22)
   for(let i=0;i<10;i++){const a=i*TAU/10+.3;g.beginPath();g.arc(Math.cos(a)*(R+2.4),Math.sin(a)*(R+2.4),.75,0,TAU);g.fill()}
   g.globalAlpha=1
 }
 function dust(list,g,t){
   if(t>.36)return
   for(const {a,near,far,r,tint,last} of list){
     const k=t/last
     if(k>=1)continue
     const at=mix(near,far,out(k)),size=r*(k<.55?1:1-(k-.55)/.45)
     g.beginPath();g.arc(Math.cos(a)*at,Math.sin(a)*at,size,0,TAU);g.fillStyle=tint;g.fill()
   }
 }

 // Один предмет: выскакивает от плашки наружу, покачивается и сжимается. ратио — точек холста в точке экрана.
 function actor(g,name,[x,y,size,from,to],i,t,ratio,turn){
   const [what,tint]=name.split('#'),isFlame=what==='flame'
   if(isFlame){const [lit,out,high]=BURN[i];from=lit;to=out;size*=high}
   if(t<from||t>to+(isFlame?.5:.2))return
   const age=t-from,k=pop(age/.24)*(1-clamp((t-to+.14)/.14)**2),slide=mix(.5,1,out(age/.34))
   const px=x*slide+x*.05*age,py=y*slide+y*.05*age
   g.save();g.translate(px,py)
   if(isFlame){
     // Вспыхнуло, дышит, перед концом вытягивается и рвётся на клочья; остаётся дым.
     const left=to-t,dies=clamp(1-left/.16),h=size*mix(.2,1.06,out(age/.15))*(1+.07*Math.sin(t*13+i*2.3)+.2*clamp(1-Math.abs(left-.17)/.12))*(1-dies**1.6)
     g.globalAlpha=.3*clamp(age/.1)*(1-clamp(-left/.25));g.beginPath();g.ellipse(0,size*.42,size*.42,size*.1,0,0,TAU);g.fillStyle='#ff1f1f';g.fill()
     if(left<.12){g.save();g.globalAlpha=1;g.scale(size/25,size/25);puff(g,clamp((.12-left)/.62));g.restore()}
     g.globalAlpha=1
     if(h>2){g.save();g.translate(0,size*.42);flame(g,h,t,i+1);g.restore()}
     for(let j=0;j<5;j++){
       const at=j<3?(age-.06-j*.13)/.32:(.14-left+(j-3)*.04)/.3
       if(at<=0||at>=1)continue
       g.save();const way=j%3-1;g.translate(way*size*(.2+.16*at)+Math.sin(t*9+j)*1.5,size*(.1-.66*at)-3);g.rotate(way*.5+at*.8);g.scale(1-at,1-at);lick(g,size*.32);g.restore()
     }
   }else if(what==='drop'){
     const fly=clamp(age/.62),a=Math.atan2(y,x)
     g.translate(Math.cos(a)*10*fly,-26*fly+52*fly*fly);g.rotate(Math.cos(a)*(.5-fly));g.globalAlpha=1-clamp((fly-.75)/.25);g.scale(k,k);drop(g,size*.26)
   }else if(k>0){
     g.rotate(turn+Math.sin(t*7.5+i*1.9)*.1+(1-clamp(age/.3))*(i%2?.7:-.7));g.scale(k,k)
     if(what==='star'){g.rotate(age*.9);star(g,size*.62*(.86+.14*Math.sin(t*16+i*2)),'#'+tint)}
     else if(what==='heart'){g.translate(0,-9*age);heart(g,size*.36,'#'+tint)}
     else if(what==='tick')tick(g,size*.5,'#'+tint)
     else glyph(g,name,size,ratio)
   }
   g.restore()
   // Ушёл — короткие лучи на его месте.
   const gone=(t-to+.05)/.22
   if(gone>0&&gone<1&&size>20&&!isFlame){
     g.save();g.translate(px,py);g.globalAlpha=1-gone;g.strokeStyle='#ffe066';g.lineWidth=1;g.lineCap='round';g.beginPath()
     for(let j=0;j<8;j++){const a=j*TAU/8+.2,r=mix(4,10,out(gone));g.moveTo(Math.cos(a)*r,Math.sin(a)*r);g.lineTo(Math.cos(a)*(r+2.4*(1-gone)),Math.sin(a)*(r+2.4*(1-gone)))}
     g.stroke();g.restore()
   }
 }

 // home — точка в середине значка; clock — сколько секунд идёт (до начала — меньше нуля); gone — когда всё кончилось.
 function show(home,emoji,clock,gone){
   const cast=MOOD_CAST[emoji]||MOOD_CAST['✨'],[tint,sparks,one,two]=cast,ratio=Math.min(3,globalThis.devicePixelRatio||2),roll=dice(emoji.codePointAt(0)*7+11)
   const canvas=document.createElement('canvas'),g=canvas.getContext('2d')
   canvas.width=canvas.height=SIDE*ratio
   canvas.style.cssText='position:absolute;left:'+-SIDE/2+'px;top:'+-SIDE/2+'px;width:'+SIDE+'px;height:'+SIDE+'px'
   home.append(canvas)
   const specks=Array.from({length:24},(_,i)=>({a:(i+roll()*.8)*TAU/24,near:mix(9,19,roll()),far:mix(20,40,roll()),r:i%5?mix(.8,1.35,roll()):1.9,tint:sparks[i%3?0:1],last:mix(.2,.34,roll())}))
   const turns=Array.from({length:14},()=>mix(-.3,.3,roll()))
   // Значки рисуются по одному за кадр, ещё пока реакция летит: все разом — это рывок.
   const names=[...new Set(one.concat(two))].filter(name=>!/^(flame|drop|star|heart|tick)/.test(name))
   let isOver=false
   const end=()=>{if(!isOver){isOver=true;canvas.remove();gone?.()}}
   const draw=()=>{
     if(isOver)return
     const t=clock()
     if(t>=LAST||!canvas.isConnected)return end()
     if(names.length)sprite(names.shift(),ratio)
     if(t<0)return void requestAnimationFrame(draw)
     g.setTransform(ratio,0,0,ratio,0,0);g.clearRect(0,0,SIDE,SIDE);g.translate(SIDE/2,SIDE/2);g.globalAlpha=1
     ring(g,t,tint);dust(specks,g,t)
     one.forEach((name,i)=>actor(g,name,FIRST[i],i,t,ratio,turns[i]))
     two.forEach((name,i)=>actor(g,name,SECOND[i],i+6,t,ratio,turns[i+6]))
     requestAnimationFrame(draw)
   }
   requestAnimationFrame(draw)
   return end
 }
 return show
})()
