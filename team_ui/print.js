// ── снимок сообщения ──
// Браузер не умеет отдать картинкой кусок страницы, поэтому рисуем его сами: подложки со скруглениями, буквы по строкам, фото,
// кадр видео и значки. Годится для сообщений — для любой вёрстки подряд не годится и не пытается.
const printOf=(()=>{
 const px=v=>parseFloat(v)||0,clear=c=>!c||c==='transparent'||/^rgba\(.*, 0\)$/.test(c)
 // Поворот и размер без сдвига: середина прямоугольника на экране и так известна.
 function turnOf(s){
  const k=(s.scale||'none')==='none'?[1]:s.scale.split(' ').map(Number),m=new DOMMatrix().rotateSelf(px(s.rotate)).scaleSelf(k[0],k[1]??k[0])
  if(s.transform!=='none')m.multiplySelf(new DOMMatrix(s.transform))
  m.e=m.f=0
  return m
 }
 const parts=(text,by=',')=>{                                     // делим там, где скобки закрыты
  const out=['']
  let deep=0
  for(const ch of text){
   if(ch==='(')deep++
   if(ch===')')deep--
   if(ch===by&&!deep)out.push('');else out[out.length-1]+=ch
  }
  return out.map(x=>x.trim()).filter(Boolean)
 }
 function corners(s,w,h){
  const most=Math.min(w,h)/2
  return ['TopLeft','TopRight','BottomRight','BottomLeft'].map(c=>{
   const v=s['border'+c+'Radius']
   return Math.min(most,v.includes('%')?px(v)/100*w:px(v))
  })
 }
 function shape(w,h,round){
  const p=new Path2D()
  p.roundRect?p.roundRect(-w/2,-h/2,w,h,round):p.rect(-w/2,-h/2,w,h)
  return p
 }
 function gradient(g,text,w,h){
  const list=parts(text.slice(text.indexOf('(')+1,-1)),angle=/deg$/.test(list[0])?px(list.shift())*Math.PI/180:Math.PI
  const x=Math.sin(angle),y=-Math.cos(angle),far=(Math.abs(w*x)+Math.abs(h*y))/2,ink=g.createLinearGradient(-x*far,-y*far,x*far,y*far)
  list.forEach((stop,i)=>{
   const [color,at]=parts(stop,' ').length>1?[parts(stop,' ')[0],parts(stop,' ')[1]]:[stop]
   ink.addColorStop(at?Math.min(1,Math.max(0,px(at)/100)):i/Math.max(1,list.length-1),color)
  })
  return ink
 }
 // Обрез: хвостик сообщения и знак на кнопке — кривой, разгорающаяся реакция — кругом, сыгранная часть волны — прямоугольником.
 function cutOut(g,clip,w,h){
  const path=/^path\((evenodd, )?["'](.+)["']\)/.exec(clip),crop=/^inset\(([^)]*?)(?: round .*)?\)/.exec(clip),ring=/^circle\(([\d.]+)(px|%)? at ([\d.]+)(px|%) ([\d.]+)(px|%)\)/.exec(clip),p=new Path2D()
  if(path)p.addPath(new Path2D(path[2]),new DOMMatrix([1,0,0,1,-w/2,-h/2]))
  else if(ring){
   const of=(v,unit,side)=>unit==='%'?v/100*side:+v
   p.arc(of(ring[3],ring[4],w)-w/2,of(ring[5],ring[6],h)-h/2,of(ring[1],ring[2],Math.hypot(w,h)/Math.SQRT2),0,7)
  }else if(crop){
   const side=crop[1].trim().split(/\s+/),[up,right,low,left]=[0,1,2,3].map(i=>{const v=side[i]??side[i-2]??side[0];return v.endsWith('%')?parseFloat(v)/100*(i%2?w:h):px(v)})
   p.rect(left-w/2,up-h/2,Math.max(0,w-left-right),Math.max(0,h-up-low))
  }else return
  g.clip(p,path?.[1]?'evenodd':'nonzero')
 }
 function face(g,s,w,h){
  const round=corners(s,w,h)
  if(!clear(s.backgroundColor)){g.fillStyle=s.backgroundColor;g.fill(shape(w,h,round))}
  for(const layer of s.backgroundImage==='none'?[]:parts(s.backgroundImage).reverse())if(layer.startsWith('linear-gradient(')){
   g.fillStyle=gradient(g,layer,w,h);g.fill(shape(w,h,round))
  }
  for(const rim of s.boxShadow==='none'?[]:parts(s.boxShadow)){       // тонкий ободок внутри; тени снаружи пылью не станут
   const size=/0px 0px 0px ([\d.]+)px inset$/.exec(rim)
   if(!size)continue
   g.strokeStyle=rim.slice(0,rim.indexOf(')')+1);g.lineWidth=+size[1];g.stroke(shape(w-size[1],h-size[1],round.map(r=>Math.max(0,r-size[1]/2))))
  }
  return round
 }
 function letters(g,node,s){
  const range=document.createRange(),text=node.data
  const draw=(from,to)=>{
   const words=text.slice(from,to).replace(/\s+/g,' '),lead=words.length-words.trimStart().length
   range.setStart(node,from);range.setEnd(node,to)
   const r=range.getBoundingClientRect()
   if(!words.trim()||!r.width)return
   const m=g.measureText('x'),base=r.top+r.height/2+(Math.round(m.fontBoundingBoxAscent)-Math.round(m.fontBoundingBoxDescent))/2
   g.fillText(lead&&from===0?words.trimStart():words.trimEnd(),r.left,base)
   if(s.textDecorationLine.includes('underline'))g.fillRect(r.left,base+1.5,r.width,1)
  }
  g.font=[s.fontStyle,s.fontWeight,s.fontSize,s.fontFamily].join(' ')
  if('letterSpacing' in g)g.letterSpacing=s.letterSpacing==='normal'?'0px':s.letterSpacing
  g.fillStyle=s.color;g.textBaseline='alphabetic'
  // Цифры равной ширины холст не умеет: время и длительность ставим по одной.
  if(s.fontVariantNumeric.includes('tabular')&&text.length<16){for(let i=0;i<text.length;i++)draw(i,i+1);return}
  range.selectNodeContents(node)
  // Сколько строк, столько и прямоугольников; где какая кончается, ищем делением пополам.
  let from=0
  while(from<text.length){
   range.setStart(node,from);range.setEnd(node,text.length)
   const rects=range.getClientRects()
   if(!rects.length)return
   const low=rects[0].bottom-1,isIn=to=>{range.setEnd(node,to);const all=range.getClientRects();return !all.length||all[all.length-1].top<low}
   if(isIn(text.length))return draw(from,text.length)
   let a=from+1,b=text.length
   while(b-a>1){const mid=a+b>>1;isIn(mid)?a=mid:b=mid}
   draw(from,a);from=a
  }
 }
 function sign(g,svg,w,h){
  const v=svg.viewBox.baseVal
  if(!v?.width)return
  const k=Math.min(w/v.width,h/v.height)
  g.scale(k,k);g.translate(-v.x-v.width/2,-v.y-v.height/2)
  for(const el of svg.querySelectorAll('path,circle,ellipse,rect,line,polyline,polygon')){
   const s=getComputedStyle(el),n=name=>px(el.getAttribute(name)),p=new Path2D(),tag=el.tagName.toLowerCase()
   if(s.display==='none'||s.visibility==='hidden'||+s.opacity===0)continue
   if(tag==='path')p.addPath(new Path2D(el.getAttribute('d')))
   else if(tag==='circle')p.arc(n('cx'),n('cy'),n('r'),0,2*Math.PI)
   else if(tag==='ellipse')p.ellipse(n('cx'),n('cy'),n('rx'),n('ry'),0,0,7)
   else if(tag==='rect')p.roundRect?p.roundRect(n('x'),n('y'),n('width'),n('height'),n('rx')):p.rect(n('x'),n('y'),n('width'),n('height'))
   else if(tag==='line'){p.moveTo(n('x1'),n('y1'));p.lineTo(n('x2'),n('y2'))}
   else el.getAttribute('points').trim().split(/[\s,]+/).forEach((at,i,all)=>{if(i%2)return;p[i?'lineTo':'moveTo'](+at,+all[i+1]);if(tag==='polygon'&&i===all.length-2)p.closePath()})
   const [ox,oy]=s.transformOrigin.split(' ').map(px),turn=s.transform&&s.transform!=='none'?new DOMMatrix([1,0,0,1,ox,oy]).multiply(new DOMMatrix(s.transform)).translate(-ox,-oy):
    el.transform?.baseVal?.consolidate()?.matrix
   g.save()
   if(turn)g.transform(turn.a,turn.b,turn.c,turn.d,turn.e,turn.f)
   g.globalAlpha*=+s.opacity
   if(s.fill!=='none'&&!clear(s.fill)){g.globalAlpha*=+s.fillOpacity;g.fillStyle=s.fill;g.fill(p,s.fillRule)}
   if(s.stroke!=='none'&&!clear(s.stroke)){
    const whole=el.getAttribute('pathLength'),unit=whole?el.getTotalLength()/whole:1
    g.globalAlpha*=+s.strokeOpacity;g.strokeStyle=s.stroke;g.lineWidth=px(s.strokeWidth);g.lineCap=s.strokeLinecap;g.lineJoin=s.strokeLinejoin
    g.setLineDash(s.strokeDasharray==='none'?[]:s.strokeDasharray.split(/[\s,]+/).map(x=>px(x)*unit));g.lineDashOffset=px(s.strokeDashoffset)*unit
    g.stroke(p)
   }
   g.restore()
  }
 }
 function picture(g,el,w,h,fit){
  const iw=el.naturalWidth||el.videoWidth||el.width,ih=el.naturalHeight||el.videoHeight||el.height
  if(!iw||!ih||el.tagName==='IMG'&&!el.complete||el.tagName==='VIDEO'&&el.readyState<2)return
  if(fit!=='cover'&&fit!=='contain')return g.drawImage(el,-w/2,-h/2,w,h)
  const k=Math[fit==='cover'?'max':'min'](w/iw,h/ih),sw=Math.min(iw,w/k),sh=Math.min(ih,h/k)
  g.drawImage(el,(iw-sw)/2,(ih-sh)/2,sw,sh,-sw*k/2,-sh*k/2,sw*k,sh*k)
 }
 // Подставные части — хвостик, засечка цитаты: своего прямоугольника у них нет, место берём из расчёта стилей.
 function extra(g,el,which,host,s,turn){
  const p=getComputedStyle(el,which)
  if(p.content==='none'||p.content==='normal'||p.display==='none'||p.visibility==='hidden'||+p.opacity===0)return
  const w=px(p.width),h=px(p.height),free=p.position==='absolute',bx=px(s.borderLeftWidth),by=px(s.borderTopWidth)
  if(!w||!h||clear(p.backgroundColor)&&p.backgroundImage==='none')return
  g.save()
  g.translate(host.x,host.y);g.transform(turn.a,turn.b,turn.c,turn.d,0,0)
  if(free)g.translate(bx+px(p.left)+w/2-host.w/2,by+px(p.top)+h/2-host.h/2)
  const own=turnOf(p)
  g.transform(own.a,own.b,own.c,own.d,0,0)
  g.globalAlpha*=+p.opacity
  if(p.clipPath!=='none')cutOut(g,p.clipPath,w,h)
  face(g,p,w,h)
  g.restore()
 }
 function paint(g,el,turn){
  const s=getComputedStyle(el)
  if(s.display==='none'||s.visibility==='hidden'||+s.opacity===0)return
  const own=turnOf(s)
  if(!own.isIdentity)turn=DOMMatrix.fromMatrix(turn).multiplySelf(own)
  const r=el.getBoundingClientRect(),w=turn.isIdentity?r.width:px(s.width),h=turn.isIdentity?r.height:px(s.height),at={x:r.left+r.width/2,y:r.top+r.height/2,w,h}
  const inside=draw=>{g.save();g.translate(at.x,at.y);g.transform(turn.a,turn.b,turn.c,turn.d,0,0);draw();g.restore()}
  g.save()
  g.globalAlpha*=+s.opacity
  let round=[0,0,0,0]
  if(w&&h)inside(()=>{
   if(s.clipPath!=='none')cutOut(g,s.clipPath,w,h)
   round=face(g,s,w,h)
  })
  const tag=el.tagName.toUpperCase(),isFilm=tag==='IMG'||tag==='CANVAS'||tag==='VIDEO'
  if(isFilm||tag==='SVG'){
   if(w&&h)inside(()=>{
    if(s.clipPath!=='none')cutOut(g,s.clipPath,w,h)
    if(round.some(Boolean))g.clip(shape(w,h,round))
    isFilm?picture(g,el,w,h,s.objectFit):sign(g,el,w,h)
   })
  }else{
   if(s.overflowX!=='visible'&&w&&h&&turn.isIdentity){const p=new Path2D();p.addPath(shape(w,h,round),new DOMMatrix([1,0,0,1,at.x,at.y]));g.clip(p)}
   extra(g,el,'::before',at,s,turn)
   for(const node of el.childNodes)node.nodeType===1?paint(g,node,turn):node.nodeType===3&&node.data.trim()&&letters(g,node,s)
   extra(g,el,'::after',at,s,turn)
  }
  g.restore()
 }
 // box — какой кусок экрана снять, scale — сколько точек холста в одной точке экрана.
 return (el,box,scale)=>{
  const sheet=document.createElement('canvas')
  sheet.width=Math.round(box.width*scale);sheet.height=Math.round(box.height*scale)
  const g=sheet.getContext('2d')
  g.scale(scale,scale);g.translate(-box.left,-box.top)
  paint(g,el,new DOMMatrix())
  return sheet
 }
})()
