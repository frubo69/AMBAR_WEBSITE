// Original AMBAR pixel art. World coordinates are also the pixel grid.
// A private low-resolution composite keeps edges crisp on fractional DPRs.
const W=390, pi=Math.PI, tau=2*pi, {sin,cos,abs,round:r,floor,ceil,min,max,sqrt}=Math
const ink='#110d20', rust='#9d4c21', bronze='#ce7122', orange='#fa9c22', yellow='#ffd24b', light='#fff395', white='#fffbd8'
const mod=(x,n)=>x-n*floor(x/n)
function random(seed){
  return ()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
}
function sheet(w,h,paint){
  const a=document.createElement('canvas')
  a.width=ceil(w);a.height=ceil(h)
  const c=a.getContext('2d')
  c.imageSmoothingEnabled=false
  if(paint) paint(c)
  return a
}
function box(c,x,y,w,h,k){
  if(k)c.fillStyle=k
  c.fillRect(r(x),r(y),r(w),r(h))
}
function line(c,x,y,a,b,k,n=1){
  const size=max(abs(x-a),abs(y-b),1),off=(n-1)*.5
  c.fillStyle=k
  for(let i=0;i<=size;i++) c.fillRect(r(x+(a-x)*i/size-off),r(y+(b-y)*i/size-off),n,n)
}
function shape(c,k,p){
  let lo=p[1],hi=lo
  for(let i=3;i<p.length;i+=2){lo=min(lo,p[i]);hi=max(hi,p[i])}
  const xs=[]
  c.fillStyle=k
  for(let y=lo+.5;y<hi;y++){
    xs.length=0
    for(let i=0,j=p.length-2;i<p.length;j=i,i+=2){
      const a=p[i+1],b=p[j+1]
      if(a<=y&&y<b||b<=y&&y<a)xs.push(r(p[i]+(y-a)*(p[j]-p[i])/(b-a)))
    }
    xs.sort((a,b)=>a-b)
    for(let i=0;i+1<xs.length;i+=2)c.fillRect(xs[i],floor(y),xs[i+1]-xs[i],1)
  }
}
function disk(c,x,y,d,k,v=d){
  c.fillStyle=k
  for(let j=-v;j<=v;j++){
    const i=floor(sqrt(max(0,1-j*j/(v*v)))*(d+.35))
    c.fillRect(r(x)-i,r(y)+j,i*2+1,1)
  }
}
function gradient(c,y,h,colors){
  const g=c.createLinearGradient(0,y,0,y+h)
  colors.forEach((color,i)=>g.addColorStop(i/(colors.length-1),color))
  return g
}
function halo(c,x,y,d,k){
  const g=c.createRadialGradient(x,y,0,x,y,d)
  g.addColorStop(0,k);g.addColorStop(1,k.slice(0,7)+'00')
  box(c,x-d,y-d,d*2,d*2,g)
}
function star(c,x,y,s=2,k=white){
  box(c,x-s,y,2*s+1,1,k)
  box(c,x,y-s,1,2*s+1)
  if(s>2)box(c,x-1,y-1,3,3)
  box(c,x,y,1,1,'#ffffff')
}
function tile(c,a,x,y){
  x=-mod(r(x),a.width)
  c.drawImage(a,x,y)
  if(x+a.width<W)c.drawImage(a,x+a.width,y)
}

// Amber pin and bottle-opening symbol, common to the bag and the coins.
function mark(c,x,y,k,z){
  const rows=['..#####..','.#######.','#########','##.###.##','##.....##','##.###.##','.#######.','..#####..','...###...','....#....']
  rows.forEach((s,i)=>{for(let j=0;j<s.length;j++)if(s[j]==='#')box(c,x+j*z,y+i*z,z,z,k)})
}
function coin(){
  return sheet(45,45,c=>{
    halo(c,22,22,22,'#ff9d0566')
    disk(c,22,23,12,'#471831')
    disk(c,22,23,11,'#ce6316')
    disk(c,22,21,11,'#ffe268')
    disk(c,22,21,10,gradient(c,11,20,['#fffcd5','#fff178','#e58d0c','#ffeb60']))
    disk(c,22,21,9,'#b55d16')
    disk(c,22,22,9,gradient(c,13,17,['#ffad13','#ffcf27','#ffeb76']))
    mark(c,18,17,'#fff998',1);mark(c,18,16,'#a84c17',1)
    box(c,17,12,7,1,white);box(c,12,19,1,5,white)
    box(c,23,32,4,1,yellow);box(c,27,30,2,1,yellow)
  })
}
function pickup(c,a,x,y,d,t,i,hero){
  x=r(x+d*.5);y=r(y+d*.5)
  const p=mod(t*1.45+i*.19,3)
  const w=hero?d:d*(p<.8?.25+.75*abs(cos(pi*p/.8)):1)
  c.drawImage(a,x-r(.9*w),y-r(.9*d),r(1.8*w),r(1.8*d))
  if(mod(t*1.2+i*.38,2)<.35)star(c,x+r(w*.3),y-r(d*.35),2)
}
function parcel(c,x,y,w,h){
  box(c,x,y,w,h,ink);box(c,x+1,y+1,w-2,h-2,'#ffcb4b')
  box(c,x+2,y+3,w-4,h-6,gradient(c,y,h,['#ffcf56','#f69c20','#d46c1b']))
  box(c,x+w-8,y+2,7,h-4,rust);box(c,x+w-7,y+2,6,h-5,bronze)
  box(c,x+1,y+1,w-2,2,light);box(c,x+1,y+5,w-2,1,'#c37723')
  box(c,x+2,y+2,2,h-6,'#ffe27b')
  box(c,x+floor(w/2)-6,y+1,6,h-3,'#be6925')
  box(c,x+floor(w/2)-5,y+1,4,h-4,'#fff3ac')
  box(c,x+2,y+h-3,w-4,1,'#aa4a24')
  for(let i=0;i<2;i++){
    box(c,x+w-6+i*3,y+h-9,1,5,'#813a1e')
    box(c,x+w-7+i*3,y+h-8,3,1)
  }
}
function bottle(c,x,y,w,h){
  const a=x+floor(w/2),b=y+h
  shape(c,ink,[x,b-2,x,y+23,a-5,y+17,a-5,y,a+5,y,a+5,y+17,x+w,y+23,x+w,b-2,x+w-2,b,x+2,b])
  shape(c,'#ffca54',[x+1,b-3,x+1,y+23,a-4,y+18,a-4,y+1,a+4,y+1,a+4,y+18,x+w-1,y+23,x+w-1,b-3,x+w-3,b-1,x+3,b-1])
  shape(c,'#201425',[x+3,b-4,x+3,y+24,a-2,y+18,a-2,y+12,a+2,y+12,a+2,y+18,x+w-3,y+24,x+w-3,b-4])
  box(c,a-4,y+2,8,3,orange);box(c,a-3,y+1,3,10,light)
  box(c,a-4,y+5,8,1,rust);box(c,a-3,y+14,6,1,orange)
  box(c,x+3,y+23,2,h-29,'#ac7553');box(c,x+2,y+24,1,h-28,white)
  box(c,x+3,b-21,w-6,16,bronze);box(c,x+3,b-21,w-6,14,'#f8c457')
  mark(c,a-4,b-19,ink,1)
  box(c,x+5,b-3,w-10,1,rust)
}
function obstacle({type,w,h}){
  return sheet(w,h,c=>{
    switch(type){
    case 'bottle':bottle(c,0,0,w,h);break
    case 'pair':bottle(c,0,0,21,h);bottle(c,w-21,0,21,h);break
    case 'boxes':parcel(c,14,0,28,25);parcel(c,0,25,28,25);parcel(c,28,25,28,25);break
    case 'stack':parcel(c,0,0,w,35);parcel(c,0,35,w,35);break
    case 'crate':
      parcel(c,0,0,w,h)
      for(const y of [4,h-9]){box(c,1,y,w-2,6,'#622530');box(c,2,y+1,w-4,3,'#bb5a22');box(c,2,y+1,w-4,1,light)}
      for(const x of [4,43]){box(c,x,1,7,h-2,bronze);box(c,x+1,1,3,h-2,yellow);box(c,x+1,6,2,2,white);box(c,x+1,h-7,2,2,white)}
      break
    case 'barrier':
      for(const x of [8,w-16]){
        box(c,x,2,8,h-3,ink);box(c,x+2,2,4,h-3,orange)
        box(c,x-5,h-4,18,4,ink);box(c,x-4,h-3,16,2,yellow)
        box(c,x,0,8,6,ink);box(c,x+1,1,6,5,'#f05d3c');box(c,x+2,1,3,2,white)
      }
      box(c,0,6,w,19,ink);box(c,1,7,w-2,16,yellow)
      for(let x=2;x<w-10;x+=15)shape(c,'#852339',[x,22,x+8,8,x+15,8,x+7,22])
      box(c,2,7,w-4,2,light);box(c,2,22,w-4,1,bronze)
    }
  })
}

// Bicycle. Separate wheels, crank, body and scarf keep animation independent of frame rate.
function wheel(){
  return sheet(32,32,c=>{
    disk(c,16,16,15,ink)
    disk(c,16,16,13,gradient(c,3,27,['#fff2a3','#e49835','#f7c870','#b3572a']))
    disk(c,16,16,11,ink)
    c.globalCompositeOperation='destination-out';disk(c,16,16,10,ink);c.globalCompositeOperation='source-over'
    box(c,11,2,8,1,white);box(c,3,12,1,7,light);box(c,20,28,3,1,orange)
  })
}
function spin(c,w,x,y,a){
  for(let j=0;j<4;j++){
    const t=a+pi*j/4,b=cos(t)*11,d=sin(t)*11
    line(c,x-b,y-d,x+b,y+d,j%2?'#9a7366':'#a598a2')
  }
  c.drawImage(w,x-16,y-16)
  box(c,x+r(cos(a)*12)-1,y+r(sin(a)*12)-1,3,2,white)
  disk(c,x,y,3,ink);disk(c,x,y,2,orange);box(c,x-1,y-1,2,2,white)
}
function frame(){
  return sheet(79,77,c=>{
    const links=[[15,60,37,60],[15,60,28,44],[28,44,54,41],[37,60,55,43],[37,60,25,38],[63,60,53,36]]
    for(const [n,k] of [[5,ink],[3,bronze],[1,light]])for(const pts of links)line(c,...pts,k,n)
    line(c,55,40,61,56,light,2)
    box(c,18,35,15,5,ink);box(c,20,36,11,2,'#ad7152')
    box(c,50,34,10,4,ink);box(c,53,34,6,1,white)
    disk(c,37,60,5,ink);disk(c,37,60,4,yellow);disk(c,37,60,3,'#6a3b34')
    disk(c,37,60,1,white)
    for(const x of [15,63]){disk(c,x,60,3,ink);disk(c,x,60,2,yellow);box(c,x,59,1,2,white)}
  })
}
function leg(c,t,front,lift){
  const ex=r(37+7*cos(t)),ey=r(58+7*sin(t)),hip=33-lift
  const kx=r(41+4*cos(t)-3*sin(t)),ky=r(44+5*sin(t)+cos(t))-lift
  for(const [n,k] of [[10,ink],[6,front?'#442a4d':'#27172f']]){
    line(c,30,hip,kx,ky,k,n);line(c,kx,ky,ex-1,ey-2,k,n-1)
  }
  line(c,30,hip-3,kx+1,ky-3,front?yellow:bronze,2)
  line(c,kx+2,ky-2,ex+1,ey-4,front?'#8b5975':'#684057',2)
  line(c,ex,ey,37,60,front?light:bronze,2)
  box(c,ex-4,ey-3,10,6,ink);box(c,ex-2,ey-2,10,5,ink)
  box(c,ex-2,ey-2,6,3,front?orange:bronze)
  box(c,ex-2,ey+1,8,1,front?white:yellow);box(c,ex+4,ey,2,1,light)
}
// Pixel wordmark, kept on a fixed grid even when the game runs offline.
const amberLetters = [
  [2,5,7,5,5], [17,27,21,17,17], [14,9,14,9,14], [2,5,7,5,5], [14,9,14,10,9]
]
function wordmark(c,x,y,k){
  for(let i=0;i<5;i++){
    const a=amberLetters[i],w=i===1?5:i===2||i===4?4:3
    for(let row=0;row<5;row++)for(let j=0;j<w;j++)
      if(a[row]&(1<<(w-j-1)))box(c,x+j,y+row,1,1,k)
    x+=w+1
  }
}
function badge(c,x,y){
  // The same map pin with a horizontal bottle cutout as on the original coin.
  const rows=['...#####...','.#########.','.#########.','###########','##..###..##','##.......##','##..###..##','.#########.','..#######..','...#####...','....###....','.....#.....']
  for(let j=0;j<rows.length;j++)for(let i=0;i<11;i++)
    if(rows[j][i]==='#')box(c,x+i,y+j,1,1,j<3?light:j<8?yellow:orange)
}
function deliveryPack(c){
  // Rigid insulated carrier with a brass seam and two reflective strips.
  shape(c,ink,[-6,11,-2,7,25,7,30,11,30,37,26,41,-4,41,-6,39])
  shape(c,'#b45121',[-4,11,0,9,25,9,28,12,28,36,25,39,-4,39])
  shape(c,yellow,[-4,12,0,9,24,9,28,12,24,14,-4,14])
  box(c,0,9,21,1,white);box(c,23,10,2,2,light)
  box(c,-4,12,28,27,orange);box(c,-3,13,26,24,'#32192c')
  box(c,-3,15,26,21,'#1e1329')
  box(c,-4,12,28,1,light);box(c,-4,13,1,22,yellow)
  box(c,25,13,2,22,'#75303a');box(c,25,13,1,20,bronze)
  box(c,24,15,4,2,ink);box(c,25,15,3,1,orange)
  box(c,24,32,4,2,ink);box(c,25,32,3,1,orange)
  box(c,-3,14,3,2,rust);box(c,20,14,3,2,rust)
  box(c,-3,37,5,1,white);box(c,3,37,13,1,light);box(c,17,37,5,1,white)
  box(c,-6,33,2,5,'#ff3b40');box(c,-6,33,2,2,'#fff0be')
  badge(c,4,15);wordmark(c,-2,29,white)
}
function upper(){
  return sheet(80,46,c=>{
    c.translate(7,0)
    const p=(k,...points)=>shape(c,k,points)
    // Jacket, inner shadow, gold insulated sleeve, gloves.
    p(ink,21,34,27,24,35,16,45,16,54,29,61,31,62,37,56,40,45,36,42,32,36,40,24,40)
    p(bronze,23,34,35,19,44,19,48,29,40,28,34,38,25,37)
    p(yellow,24,33,33,21,42,20,43,24,33,34)
    p('#f19724',25,34,34,33,40,26,35,36,28,36)
    p('#663239',23,34,35,36,34,39,25,38)
    p('#191027',36,21,42,21,45,27,42,32,38,34,32,33)
    p(ink,37,21,44,20,51,28,60,31,58,38,46,35,40,30)
    p(bronze,39,22,43,21,50,30,58,32,57,36,47,33,42,29)
    p(yellow,40,21,44,21,50,28,58,31,57,34,48,32,43,28)
    line(c,45,23,50,29,white,2);line(c,50,29,56,31,light,2)
    line(c,47,28,45,30,rust,2)
    box(c,56,31,6,6,ink);box(c,57,32,5,3,'#503358');box(c,59,32,2,2,light)
    deliveryPack(c)
    // Ruby wool scarf.
    p(ink,34,15,45,14,51,21,48,25,36,22,32,19)
    p('#b42044',34,16,44,15,49,21,47,23,36,21,33,19)
    line(c,34,17,46,21,'#ff4650',3);line(c,35,16,44,18,'#ff9e6c')
    // Full-face helmet, lacquered crown and tinted visor.
    p(ink,36,8,39,4,45,0,54,0,60,3,64,9,64,16,60,21,55,24,47,23,39,19,36,15)
    p(bronze,38,8,42,4,46,2,54,2,59,5,62,9,62,16,57,21,48,21,40,17,38,14)
    p(orange,38,9,41,5,46,2,54,2,59,5,62,9,61,15,57,19,46,19,39,14)
    p(yellow,39,9,42,5,46,2,54,2,59,5,62,9,57,11,45,10,41,14)
    p(light,42,6,46,2,54,2,59,5,61,8,57,8,55,6,48,6)
    line(c,46,3,53,3,white,2);box(c,44,4,4,2,white)
    p(ink,45,10,48,8,62,9,64,11,63,16,59,19,51,18,46,15)
    p('#2f2545',48,11,61,11,61,15,59,17,51,16,48,14)
    p('#6a6289',50,11,58,11,54,16,51,15)
    line(c,53,11,51,13,'#e7faed',2);line(c,57,11,55,14,'#9fd9ee',1)
    line(c,46,8,60,8,white);box(c,60,9,4,1,light)
    line(c,49,18,56,20,yellow,2);line(c,53,21,57,21,light)
    box(c,41,11,4,4,rust);box(c,42,11,2,2,light);box(c,37,9,2,5,light)
  })
}
function scarf(c,t,lift){
  for(let i=0;i<47;i++){
    const x=36-i,y=r(17-min(15,i*1.08)+sin(i*.22-t)*i*.075)-lift
    const h=i<32?5:4
    box(c,x,y-2,1,h+3,ink);box(c,x,y-1,1,h+1,'#b72143')
    box(c,x,y-1,1,h-2,i===36||i===35?'#ffe7b1':'#ff4648')
    if(i%9<5)box(c,x,y-1,1,1,'#ff9d71')
  }
}
// The scooter uses separate rims so their rotation follows the road.
function rim(x,y,a,c){
  disk(c,x,y,11,ink);disk(c,x,y,9,'#37223f')
  disk(c,x,y,8,'#090b20');disk(c,x,y,7,'#c7acc2')
  disk(c,x,y,6,'#251832')
  box(c,x-4,y-10,8,1,'#705874')
  box(c,x-4,y-7,7,1,white)
  for(let j=0;j<5;j++){
    const q=a+j*tau/5
    line(c,x,y,x+6*cos(q),y+6*sin(q),j%2?'#b57956':'#f8deb5',2)
  }
  disk(c,x,y,3,ink);disk(c,x,y,2,orange)
  box(c,x-1,y-1,2,1,white)
}
function scooter(){
  return sheet(82,76,c=>{
    const p=(k,...a)=>shape(c,k,a)
    // Engine, frame and the swept-through footwell.
    p(ink,1,56,6,43,25,39,38,47,43,57,49,56,54,41,63,41,66,51,55,66,30,66,26,60,21,57,16,54,10,56,5,59,1,59)
    p('#e27116',3,54,9,45,27,42,35,48,39,58,44,60,51,59,55,48,62,48,53,64,32,64,30,58,22,55,15,52,9,54,5,56)
    p(yellow,5,52,10,45,29,44,34,51,28,54,21,52,12,51)
    box(c,9,45,19,2,white);box(c,7,49,9,1,light)
    box(c,2,46,5,7,ink);box(c,3,47,3,4,'#ff4033');box(c,3,47,2,2,white)
    p(ink,0,39,31,37,36,39,34,45,3,45)
    box(c,3,41,29,2,'#624056');box(c,6,41,21,1,'#c59991')
    // Fork, mirror and headlight.
    line(c,56,42,62,64,ink,6);line(c,56,42,62,64,orange,3);line(c,56,42,62,62,white)
    line(c,58,35,62,27,ink,3);box(c,60,24,7,5,ink);box(c,61,25,5,2,'#a7d4e9')
    p(ink,54,32,66,31,70,36,69,42,65,44,68,52,62,57,54,57,51,53,56,41,53,39)
    p(orange,55,34,66,33,67,41,62,42,65,51,60,54,53,54,58,41,55,38)
    p(light,57,34,65,34,65,37,59,37)
    box(c,63,34,5,7,bronze);box(c,65,34,4,6,white);box(c,67,39,2,2,light)
    line(c,61,42,64,50,light,2);line(c,58,44,56,52,yellow,3)
    p(ink,50,55,55,51,64,49,71,52,76,57,75,60,66,56,60,56,53,60,49,59)
    p(orange,52,55,57,52,64,51,70,54,73,57,66,54,60,54,52,58)
    box(c,58,52,8,1,light)
    // Exhaust, belt cover and running boards.
    line(c,16,64,31,60,ink,8);line(c,16,64,31,60,'#573854',4)
    line(c,16,63,29,60,'#b78a84')
    box(c,2,63,20,6,ink);box(c,3,64,16,3,'#968295');box(c,3,64,13,1,white)
    box(c,4,64,2,3,'#44324c');box(c,17,64,3,2,orange)
    box(c,32,61,21,2,light)
    // Bent knee, low sneaker and reflective trouser edging.
    p(ink,26,34,34,32,47,38,47,46,43,53,50,55,50,60,34,60,33,55,36,45,26,43)
    p('#482c4d',28,35,34,34,45,39,45,44,40,53,36,53,39,44,29,41)
    line(c,33,35,44,40,yellow,2);line(c,44,41,40,51,'#93637d',2)
    box(c,35,54,8,4,orange);box(c,42,56,5,2,yellow);box(c,35,58,13,1,white)
  })
}
// A low, faired superbike. Tyres turn separately behind the fork, rear
// swingarm and brake discs. Only the fairing moves with the suspension.
function sportbike(){
  return sheet(96,76,c=>{
    const p=(k,...v)=>shape(c,k,v)
    const candy='#ff3941', scarlet='#be183d', shade='#711735', leather='#33213f', steel='#a391ac'
    // Tail, exposed frame, swingarm and shock.
    p(ink,2,32,21,33,35,37,49,36,52,42,37,55,23,44,11,41,3,38)
    p(candy,4,34,24,36,33,40,24,42,10,38,5,37)
    line(c,4,34,24,36,white);line(c,6,36,16,39,orange,2)
    box(c,5,37,6,2,'#ff1643');box(c,5,37,4,1,light)
    line(c,24,43,36,58,ink,5);line(c,25,44,36,57,steel,2)
    for(let j=0;j<4;j++)line(c,26+2*j,48+2*j,30+2*j,45+2*j,yellow,2)
    p(ink,16,61,35,51,52,51,50,62,19,66)
    p(leather,19,62,41,53,43,59,22,64)
    line(c,20,61,38,54,steel);line(c,20,65,42,62,bronze)
    disk(c,20,62,3,ink);disk(c,20,62,2,orange);box(c,19,61,2,1,white)
    // High exhaust and gold titanium collar.
    p(ink,9,47,13,45,35,53,40,60,34,62,12,54)
    p(steel,11,48,14,47,34,55,36,59,14,53)
    line(c,13,48,32,55,white);line(c,17,51,32,56,'#594766',3)
    line(c,15,48,13,52,ink,2);line(c,20,50,18,54,yellow,2)
    // Inverted fork, clearance over the front slick, axle nut.
    line(c,63,35,76,62,ink,7);line(c,63,35,76,62,bronze,4)
    line(c,64,36,76,60,light,2);line(c,72,54,76,62,steel,3)
    disk(c,76,62,3,ink);disk(c,76,62,2,orange);box(c,75,61,2,1,light)
    p(ink,61,55,67,48,75,45,82,46,87,50,91,55,82,51,75,50,69,53,63,59)
    p(candy,64,54,69,48,77,47,83,48,86,51,78,49,71,50)
    box(c,71,47,8,1,light)
    // Tank, saddle, curved high screen and twin-colour front cowl.
    p(ink,27,37,40,38,49,32,57,31,69,37,72,42,60,62,47,58,35,45)
    p(yellow,40,40,50,34,57,33,65,37,59,45,47,48)
    line(c,46,37,55,34,white,2)
    p(ink,62,35,67,25,72,26,86,37,87,42,80,47,65,49)
    p('#594f86',66,35,69,27,73,29,82,37)
    p('#9ed9eb',69,27,73,29,82,36,76,34)
    line(c,70,27,80,34,white)
    p(ink,34,60,42,46,54,40,75,33,87,37,85,43,68,49,59,65,54,69,38,69,31,65)
    p(scarlet,34,63,46,48,58,41,75,35,85,38,81,43,66,48,56,66,40,67)
    p(candy,36,63,46,49,61,40,74,35,83,37,74,42,63,46,56,59,48,63)
    p(orange,38,61,58,53,66,48,57,65,40,66)
    p(yellow,38,63,56,56,64,51,56,62,49,65)
    p(yellow,50,45,69,36,78,35,75,38,62,43)
    line(c,66,38,76,35,white,2)
    p(ink,70,42,85,37,84,42,74,45)
    line(c,75,42,83,39,white,2);line(c,78,42,83,40,'#7ddffd')
    box(c,82,38,3,2,white)
    // Hips, bent leg and boot on the rearset.
    p(ink,26,37,30,31,42,33,52,41,50,48,39,55,41,59,28,59,27,55,35,46,27,43)
    p(leather,28,37,33,33,41,35,49,42,48,46,35,54,31,53,39,45,30,42)
    line(c,31,38,44,43,'#825269',3);line(c,32,37,44,42,orange,2)
    line(c,45,45,37,50,'#b97378',2)
    p(candy,28,54,33,51,38,53,36,55,39,57,29,57)
    box(c,30,57,10,1,white)
    // Black sponsor panel, scarlet belly pan and little cooling vents.
    p(ink,36,56,42,47,68,47,62,56,52,58)
    box(c,40,48,24,7,ink);wordmark(c,41,49,white)
    line(c,40,58,59,56,light);line(c,45,62,54,60,scarlet,2)
    line(c,39,66,55,65,candy,2);box(c,39,66,12,1,white)
    // Armoured suit with rider tucked into the slipstream.
    p(ink,25,37,31,28,44,20,54,19,62,27,59,34,45,41,33,39)
    p(leather,28,35,34,28,46,22,53,21,58,29,45,37,34,37)
    p(orange,29,35,35,28,46,22,52,23,46,30,38,35)
    line(c,31,33,47,23,yellow,3);line(c,35,29,46,23,white)
    line(c,37,36,44,31,scarlet,3)
    p(ink,43,28,49,25,56,28,57,34,68,36,69,41,52,42,44,36)
    p(candy,45,30,50,27,54,29,55,36,65,37,63,40,53,40,46,35)
    p(yellow,45,30,49,27,54,29,54,34,48,34)
    line(c,47,29,51,28,white,2);line(c,54,37,62,38,light)
    box(c,63,35,7,6,ink);box(c,64,36,4,2,steel);box(c,66,36,2,1,white)
    // Compact tail carrier with the same gold mark as the bicycle bag.
    p(ink,4,19,8,16,26,16,30,20,30,36,6,36,4,32)
    p(orange,6,20,9,18,25,18,28,21,28,34,7,34)
    box(c,8,20,17,13,leather);box(c,7,20,19,1,yellow)
    box(c,9,18,14,1,white);box(c,25,22,2,10,bronze)
    box(c,7,32,18,1,light);mark(c,12,21,yellow,1)
    // Helmet, dark face shield and ice-blue reflections.
    p(ink,47,18,51,12,57,9,64,10,70,14,72,20,69,27,66,31,58,30,50,26,47,23)
    p(orange,49,19,53,13,58,11,64,12,69,16,70,21,66,29,59,28,50,24)
    p(yellow,49,19,54,13,60,11,66,13,69,17,60,17,54,23)
    line(c,53,14,59,11,white,2);line(c,60,12,65,13,light,2)
    p(candy,49,20,55,17,53,21,49,23)
    p(ink,55,20,59,16,70,17,71,22,67,27,60,26,56,23)
    p('#385185',58,20,61,18,70,19,67,24,62,24)
    p('#83cdf2',60,19,66,19,63,23,60,22)
    line(c,62,19,60,21,'#efffff',2);line(c,66,20,64,23,'#bbfaff')
    line(c,59,16,69,17,white);line(c,59,27,66,28,light,2)
    box(c,53,22,2,2,rust);box(c,54,22,1,1,white)
    line(c,48,23,55,28,'#ae1739',3);line(c,48,23,54,27,'#ff5642')
  })
}
function racingScarf(c,time){
  for(let i=0;i<51;i++){
    const x=52-i,y=r(25-min(16,i*.70)+sin(i*.24-time*16)*i*.065)
    box(c,x,y-2,1,7,ink);box(c,x,y-1,1,5,'#b01842')
    box(c,x,y-1,1,3,i===41||i===42?light:'#ff4245')
    if(i%11<6)box(c,x,y-1,1,1,'#ff9771')
  }
}

// The lobby preview carries one bonus per 600-pixel stretch: on the open road past
// the obstacle, with a hop of its own, and on some stretches none at all. 'at' is the
// distance into the stretch, 'half' is half the hop length; the obstacle jump is 250 and 121.
export const heroCoin=Object.freeze({at:484,half:100,height:(100/121)**2,
  on:n=>(Math.imul(n,0x9E3779B1)>>>28)<11})

// One open-wheel single-seater. Keep the axles close to the two existing
// contact patches. The wing tips are cosmetic and never change the replay.
const racerWidth=110, overhang=(racerWidth-78)/2, padX=overhang+2
const spriteWidth=78+2*padX, spriteHeight=94
const vehicleGeometry=[
  {pivot:38,inset:12,top:4,span:92,coinHeight:31,reach:30,obstacle:{type:'crate',w:54,h:32}},
  {pivot:38,inset:12,top:4,span:92,coinHeight:32,reach:30,obstacle:{type:'bottle',w:20,h:54}},
  {pivot:34,inset:9,top:10,span:96,coinHeight:29,reach:35,obstacle:{type:'boxes',w:56,h:50}},
  {pivot:17,inset:overhang,top:49,span:racerWidth,coinHeight:18,reach:48,obstacle:{type:'barrier',w:76,h:36}}
]
function singleSeater(){
  return sheet(racerWidth,76,c=>{
    const p=(k,...v)=>shape(c,k,v)
    const alloy='#827292', carbon='#2b203a', ruby='#ec2841', red='#ff4b29'
    // Rear plane with a slotted endplate, pylon, diffuser and rain light.
    p(ink,3,53,13,49,19,59,29,64,25,71,6,71,7,67,12,64)
    line(c,9,51,14,63,alloy,2);line(c,11,51,16,61,ink,2)
    box(c,5,61,11,6,ink);box(c,5,62,6,2,ruby);box(c,5,62,3,1,'#fff1cf')
    p(ink,0,42,16,42,19,45,16,56,5,56,1,52)
    p(ruby,2,44,16,44,14,53,5,53)
    p(red,2,44,16,44,16,46,4,49)
    box(c,2,44,14,1,white);box(c,3,45,12,1,yellow)
    p('#a91533',5,52,15,48,14,53,5,53)
    box(c,5,54,10,1,orange)
    box(c,9,47,2,5,white);box(c,8,48,2,1,white);box(c,8,51,4,1,white)
    box(c,7,68,5,1,'#d35428')
    // Carbon floor and the double wishbones visible ahead of the sidepod.
    p(ink,13,63,54,58,71,63,83,64,80,69,68,70,68,73,20,73)
    p(carbon,28,65,72,63,64,71,32,71)
    line(c,61,65,85,59,ink,3);line(c,62,65,85,59,alloy)
    line(c,64,70,82,65,ink,3);line(c,64,69,81,64,'#796277')
    box(c,26,71,41,1,'#b8714e');box(c,32,71,24,1,light)
    // The air intake forms a fin behind the driver's head.
    p(ink,14,59,22,54,34,44,37,41,45,41,48,45,48,49,54,54,63,61,32,66)
    p(orange,21,56,36,44,38,43,44,43,46,46,46,51,50,55,33,60)
    p(yellow,24,55,38,43,43,43,44,46,32,55)
    line(c,25,53,37,43,white);box(c,37,43,7,1,white)
    p(red,25,56,31,53,41,44,44,44,36,56)
    p('#a92036',27,57,39,50,37,56)
    box(c,42,45,4,6,ink);box(c,43,45,2,3,'#694355')
    // Sun-gold courier helmet with a mirrored visor in an open cockpit.
    p(ink,44,51,46,46,49,44,55,44,59,47,60,52,57,57,47,57)
    p(orange,46,51,48,47,50,46,55,46,58,49,58,54,48,54)
    p(yellow,46,50,49,46,55,46,57,48,51,49)
    box(c,50,46,5,1,white);box(c,48,47,3,1,light)
    p(ink,50,49,58,48,60,50,58,53,52,53,50,52)
    box(c,52,50,6,2,'#5078ac');box(c,54,50,3,1,'#bdffff')
    box(c,53,51,2,1,'#8edcf8');box(c,48,50,2,2,'#bc522a')
    box(c,54,53,4,1,yellow);box(c,47,53,5,2,ruby)
    // Cockpit lip and mirror. The cutout above the sidepod stays dark.
    p(ink,39,50,46,50,49,54,57,54,61,50,66,50,72,54,63,59,42,58)
    line(c,43,51,49,55,alloy);box(c,50,55,8,1,alloy)
    line(c,59,54,65,48,ink,3);box(c,62,46,7,5,ink)
    line(c,60,54,65,48,'#b59aa1')
    box(c,63,47,5,2,red);box(c,63,47,4,1,light)
    // The nose slopes into the two mounting struts of the front wing.
    p(ink,54,56,63,50,74,50,89,53,104,60,107,64,106,67,101,67,89,62,69,60,60,63)
    p(orange,56,56,64,52,74,52,89,55,103,61,105,64,100,64,86,59,68,58,56,60)
    p(yellow,60,56,64,52,74,52,89,55,101,61,86,57,70,55,61,57)
    box(c,64,52,10,1,white);line(c,74,52,89,55,light)
    line(c,89,55,102,61,white);line(c,94,61,101,64,red,2)
    line(c,100,64,99,69,ink,4);line(c,100,64,99,69,bronze,1)
    box(c,101,62,4,2,yellow)
    // Main sidepod, top edge in champagne, shaded undercut and ruby sill.
    p(ink,17,59,33,52,43,51,51,55,66,54,70,57,66,66,59,71,28,71)
    p(orange,20,58,34,54,43,53,51,57,66,56,68,58,64,65,58,69,29,69)
    p(yellow,26,56,36,53,43,53,49,56,66,56,64,59,35,59)
    line(c,27,56,38,53,white);box(c,38,53,5,1,white)
    line(c,43,53,50,56,light);box(c,49,56,16,1,white)
    p(red,26,62,61,64,67,59,63,66,59,69,35,69)
    p('#941a37',33,68,55,67,65,63,60,69,35,69)
    p(ink,28,58,65,58,62,64,54,66,34,66)
    p(carbon,35,59,62,59,59,64,35,65)
    wordmark(c,36,59,white)
    line(c,35,66,58,66,yellow);line(c,58,66,64,63,orange)
    box(c,35,69,26,1,ink);box(c,40,69,14,1,'#593451')
    // A layered splitter extends past the exposed front slick.
    p(ink,89,68,96,64,102,66,105,68,109,68,110,74,87,74)
    p(ruby,91,70,97,66,103,68,107,70,107,72,92,72)
    line(c,94,68,97,66,yellow);box(c,97,68,6,1,light)
    box(c,93,71,15,1,orange);box(c,102,71,6,1,white)
  })
}
// Sidewall rings and highlights stay sharp as the wheel centres rotate.
function slick(radius){
  const z=radius
  return sheet(2*z+1,2*z+1,c=>{
    disk(c,z,z,z,ink)
    disk(c,z,z,z-1,'#44344c')
    disk(c,z,z,z-2,'#150f23')
    disk(c,z,z,z-3,'#e98825')
    disk(c,z,z,z-4,'#1e162d')
    disk(c,z,z,z-5,'#0a0919')
    box(c,z-4,1,8,1,'#9486a1');box(c,z-2,1,4,1,'#e9decb')
    box(c,z-3,3,6,1,light);box(c,3,z-2,1,4,yellow)
    box(c,z-3,2*z-3,6,1,'#b84621')
  })
}
function turningSlick(c,image,x,y,d){
  const z=(image.width-1)/2,arm=z-5.5,a=d/z
  c.drawImage(image,x-z,y-z)
  for(let j=0;j<5;j++){
    const theta=a+j*tau/5
    line(c,x,y,x+r(arm*cos(theta)),y+r(arm*sin(theta)),j%2?'#95798d':'#d5a069')
  }
  disk(c,x,y,3,'#211325');disk(c,x,y,2,orange)
  box(c,x-1,y-1,2,2,white)
}
function garage(){
  return {
    wheel:wheel(),frame:frame(),upper:upper(),rider:sheet(spriteWidth,spriteHeight),
    bodies:[null,scooter(),sportbike(),singleSeater()],motoTyre:slick(13),rear:slick(11),front:slick(10)
  }
}
// Compose one frame at native pixel scale. Only moving parts are redrawn.
function compose(assets,stage,d,time,crash){
  const c=assets.rider.getContext('2d'),rw=d/14,pedal=rw*.43
  c.clearRect(0,0,spriteWidth,spriteHeight);c.save();c.translate(padX,9)
  if(stage===0){
    const raise=r(.6-.6*cos(pedal*2))
    spin(c,assets.wheel,15,60,rw);spin(c,assets.wheel,63,60,rw)
    leg(c,pedal+pi,false,raise);c.drawImage(assets.frame,0,0)
    leg(c,pedal,true,raise)
    if(crash){c.translate(33+crash*5,33-crash*6);c.rotate(-crash*.57);c.translate(-33,-33)}
    scarf(c,time*12,raise);c.drawImage(assets.upper,-7,-raise)
  }else{
    const dy=sin(d/27)>.66?-1:0
    if(stage===3){
      c.translate(-overhang,0)
      c.drawImage(assets.bodies[3],0,dy)
      turningSlick(c,assets.rear,23,64,d)
      turningSlick(c,assets.front,82,65,d)
    }else if(stage===2){
      c.translate(-9,0)
      turningSlick(c,assets.motoTyre,20,62,d)
      turningSlick(c,assets.motoTyre,76,62,d)
      racingScarf(c,time)
      c.drawImage(assets.bodies[2],0,dy)
    }else{
      rim(16,64,d/11,c);rim(61,64,d/11,c)
      c.drawImage(assets.bodies[1],0,dy)
      c.translate(0,dy+1)
      if(crash){c.translate(33+crash*5,33-crash*6);c.rotate(-crash*.57);c.translate(-33,-33)}
      scarf(c,time*15,0);c.drawImage(assets.upper,-7,0)
    }
  }
  c.restore()
}
// A vertical gold scan passes through the actual sprite, never the obstacles.
// Before and after silhouettes share a contact point even in midair.
function rider(dst,assets,x,bottom,size,d,time,angle,land,crash,s){
  const stage=s.vehicle||0
  const prev=s.previousVehicle??max(0,stage-1)
  const u=s.reduced||stage===prev?1:max(0,min(1,s.upgrade??1))
  const start=vehicleGeometry[prev].pivot,end=vehicleGeometry[stage].pivot
  const pivot=r(start+(end-start)*u),pulse=sin(pi*u),scaleY=size*(1-land*.075+pulse*.025)
  dst.save()
  dst.translate(r(x+39*size),r(bottom-pivot*scaleY))
  dst.rotate(angle)
  dst.scale(size*(1+land*.065+pulse*.025),scaleY)
  dst.translate(-39,pivot-76)
  if(u>=1){
    compose(assets,stage,d,time,crash)
    dst.drawImage(assets.rider,-padX,-9)
  }else{
    const f=min(1,u/.72),scan=r(spriteWidth*f*f*(3-2*f))
    if(scan<spriteWidth){
      compose(assets,prev,d,time,crash)
      dst.drawImage(assets.rider,scan,0,spriteWidth-scan,spriteHeight,scan-padX,-9,spriteWidth-scan,spriteHeight)
    }
    if(scan>0){
      compose(assets,stage,d,time,crash)
      dst.drawImage(assets.rider,0,0,scan,spriteHeight,-padX,-9,scan,spriteHeight)
    }
    if(f<1){
      const mid=scan-padX,h=68
      dst.globalAlpha=sin(pi*f)*.48
      box(dst,mid-5,72-h,10,h,'#ffc746')
      dst.globalAlpha=sin(pi*f)
      box(dst,mid-1,72-h,3,h,light)
      star(dst,mid,r(72-h*f),4)
    }
    for(let i=0;i<12;i++){
      const a=i*tau/12,j=mod(i*.43,1),v=max(0,min(1,(u-.15*j)*1.18))
      const rad=(15+v*(25+j*12)),h=76-pivot
      dst.globalAlpha=sin(pi*v)
      star(dst,r(39+cos(a)*rad),r(h+sin(a)*rad*.74-8*v),i%3?1:3,i%2?yellow:white)
    }
  }
  dst.restore()
}
// Small UI portraits reuse the exact in-game bodywork, without a game context.
let portraits
export function drawVehicle(canvas,stage){
  const n=max(0,min(vehicleGeometry.length-1,stage|0)),w=canvas.width,h=canvas.height
  if(!w||!h)return
  const assets=portraits||(portraits=garage())
  compose(assets,n,0,0,0)
  const dst=canvas.getContext('2d')
  const {inset,top:sy,span:sw}=vehicleGeometry[n],sx=padX-inset,sh=86-sy
  const k=min(w/sw,h/sh),dw=r(sw*k),dh=r(sh*k)
  dst.save();dst.setTransform(1,0,0,1,0,0);dst.imageSmoothingEnabled=false
  dst.clearRect(0,0,w,h)
  dst.drawImage(assets.rider,sx,sy,sw,sh,r((w-dw)/2),r((h-dh)/2),dw,dh)
  dst.restore()
}

const skies=[
  ['#100d2b','#201852','#392974','#75458f','#cf6687','#fbac72'],
  ['#37356a','#62558e','#aa6daa','#e28286','#ffa874','#ffe3a4'],
  ['#306eb0','#388dc6','#54a7d4','#76c4e3','#a6e0e8','#ffe7b3'],
  ['#34235a','#6b3c7a','#b65387','#ed6d69','#ff955f','#ffc66e']
]
function sky(h,hero,phase){
  const night=!phase
  const a=sheet(W,h),c=a.getContext('2d'),rnd=random(52)
  box(c,0,0,W,h,gradient(c,0,h,skies[phase]))
  const mx=hero?57:75,my=r(h*(hero?.29:.435)),mr=hero?min(r(h*.127),20):28
  if(night){
    for(let i=0;i<(hero?114:218);i++){
      const x=r(rnd()*W),y=r(rnd()*h*.84)
      if(abs(mx-x)<mr+3&&abs(my-y)<mr+3)continue
      box(c,x,y,rnd()<.10?2:1,1,['#ffc47a','#ffeec0','#9687de','#6057b9','#b390d2'][i%5])
    }
    for(const [x,y,s] of [[25,.19,2],[86,.31,1],[107,.09,1],[209,.47,2],[228,.24,1],[327,.15,2],[358,.44,1],[14,.52,1],[168,.4,1],[278,.57,1]]){
      halo(c,x,y*h,8,'#ffb45040');star(c,x,r(y*h),s)
    }
    halo(c,mx,my,mr*3.3,'#e1537538');halo(c,mx,my,mr*2,'#ffb44e66')
    const moon=sheet(mr*2+2,mr*2+2,g=>{
      disk(g,mr,mr,mr,gradient(g,0,2*mr,['#fffef0','#fff3c0','#ffd774']))
      g.globalCompositeOperation='destination-out'
      disk(g,mr+r(mr*.42),mr-r(mr*.36),r(mr*.91),ink)
    })
    c.drawImage(moon,mx-mr,my-mr)
    star(c,mx+r(mr*.35),my-r(mr*.26),2)
  }
  // Small stepped streaks of cloud catch the light just above the horizon.
  for(let j=0;j<(hero?7:12);j++){
    const x=r(rnd()*440-30),y=r(h*(.38+.46*rnd())),s=r(8+rnd()*23)
    c.fillStyle=night?'#e491be29':'#ffebcc48'
    for(let i=0;i<6;i++){
      const u=r(rnd()*s),v=r(rnd()*s*.24)
      box(c,x+u,y-v,s*.8+u*.36,v+1)
    }
    box(c,x-8,y,s*1.9,2);box(c,x-10,y+4,s*.7,1)
  }
  return a
}
function distant(w,h,hero){
  const a=sheet(w,h),c=a.getContext('2d'),rnd=random(661)
  for(let j=0;j<2;j++){
    let x=-5
    while(x<w){
      const width=r(5+rnd()*(hero?11:18)),height=r(h*(.05+rnd()*(hero?.28:.235))*(j?.76:1))
      const y=h-height,f=j?'#483770':'#754684'
      box(c,x,y,width,height,f)
      box(c,x+1,y-2,width*.55,3)
      if(rnd()<.32)box(c,x+3,y-height*.2,1,height*.24)
      box(c,x,y,2,height,'#ffab9d3b')
      for(let i=2;i<width-1;i+=3) for(let v=y+3;v<h;v+=3) if(rnd()<.5)box(c,x+i,v,1,1,j?'#bd7691':'#d697b0')
      x+=width+r(rnd()*6)
    }
  }
  return a
}
function tower(c,rnd,x,y,w,h,type){
  const tops=['#383264','#27275c','#3c265c','#302356','#452e6b']
  const edges=['#8765a7','#6368a3','#935f93','#b75e81','#a56291']
  const k=type%tops.length,side=max(3,r(w*.32)),front=w-side
  const base=tops[k],accent=edges[k],lights=['#f7aa65','#ffdc89','#ffdaae','#cc81a4','#9a89d2']
  const t=y-h
  if(type%3===0){
    box(c,x+2,t-4,w-4,5,base);box(c,x+2,t-4,w-4,1,accent)
    box(c,x+4,t-7,front-4,4,base)
    box(c,x+4,t-7,front-4,1,'#e2a4b3')
    box(c,x+4,t-11,1,5,accent);box(c,x+4,t-12,1,1,'#ff5e65')
  }else if(type%3===1){
    const delta=min(w,9)
    shape(c,base,[x,t+1,x+front,t-delta,x+w,t-2,x+w,t+1])
    line(c,x,t,x+front,t-delta,'#ffac8c')
    line(c,x+front,t-delta,x+w-1,t-2,accent)
  }else{
    box(c,x+3,t-3,w-7,3,base)
    box(c,x+4,t-3,front-3,1,accent)
  }
  box(c,x,t,w,h,gradient(c,t,h,[base,'#1e1c46']))
  box(c,x+front,t,side,h,'#201938')
  box(c,x,t,1,h,accent);box(c,x,t,w,1,accent)
  for(let v=t+3;v<y-1;v+=type%2?4:3){
    if(type%4===1)box(c,x+1,v,front-1,1,'#7c619a65')
    for(let u=2;u<front-1;u+=3){
      const f=rnd()
      if(f<.32)box(c,x+u,v,2,type%2?2:1,lights[floor(rnd()*5)])
      else if(f<.72)box(c,x+u,v,2,1,'#5c467e')
    }
    if(rnd()<.42)box(c,x+front+1,v,side-2,1,'#ce7a7199')
    else if(rnd()<.6)box(c,x+front+1,v,side-2,1,'#70588a')
  }
  if(type%2===0){
    box(c,x+front-1,t,1,h,accent)
    box(c,x+front-1,t,1,r(h*.28),'#ffb78a')
  }
  if(type%5===1){
    for(let v=t+1;v<y;v+=12)box(c,x,v,w,1,'#a97ca6')
  }
}
function khalifa(c,x,y,h){
  const s=h>150?1.55:1,top=y-h
  // The asymmetric setbacks terminate at three different crown heights.
  const faces=[[-20,7,.27],[-15,12,.39],[-11,15,.48],[-10,9,.57],[-7,7,.64],[-4,5,.73],[-3,3,.81],[-1,2,.865]]
  for(let i=0;i<faces.length;i++){
    const [l,m,b]=faces[i],xl=x+r(l*s),xr=x+r(m*s),u=y-r(h*b)
    box(c,xl,u,xr-xl,y-u,'#2d2b56')
    box(c,xl,u,max(1,(xr-xl)*.4),y-u,'#51487d')
    box(c,xl,u,1,y-u,'#e6ac94');box(c,xr-1,u,1,y-u,'#9c8dd3')
    box(c,xl,u,xr-xl,1,'#ffe9b0')
    if(i%2===1)box(c,xl-1,u+2,xr-xl+2,1,'#bd77a2')
  }
  const rnd=random(278)
  for(let u=top+r(h*.19);u<y;u+=h>150?4:3){
    for(const [l,m,b] of faces)if(u>=y-r(h*b)+2){
      const xl=x+r(l*s),xr=x+r(m*s)
      for(let xx=xl+2;xx<xr-1;xx+=3){
        const z=rnd()
        box(c,xx,u,min(2,xr-xx-1),1,z<.25?'#ffe6aa':z<.46?'#f9a271':z<.63?'#a8a0e7':'#675786')
      }
      break
    }
  }
  for(const [u,ratio,k] of [[-7,.57,'#e3a984'],[-3,.75,'#b897c4'],[2,.78,'#e8bbae'],[7,.55,'#9384c3'],[12,.37,'#bb7e9e']]){
    const dh=r(h*ratio);box(c,x+u*s,y-dh,1,dh,k)
  }
  box(c,x,top,1,h,'#fff1b5')
  box(c,x-1,top+h*.11,1,h*.2,'#ec98a7')
  box(c,x+1,top+h*.14,1,h*.18,'#c4b6e0')
  box(c,x-1,top+h*.12,3,2,light)
  halo(c,x,top+2,10,'#ff865b70')
  star(c,x,top+1,1,'#ffb880')
  for(const f of [.245,.39,.56,.73])star(c,x,r(y-h*f),1,'#fff2b6')
}
function arab(c,x,y,h){
  const scale=h/74
  const path=(k,...p)=>shape(c,k,p.map((v,i)=>r(i%2?y+v*scale:x+v*scale)))
  const stroke=(a,b,d,e,k,n=1)=>line(c,x+r(a*scale),y+r(b*scale),x+r(d*scale),y+r(e*scale),k,n)
  path('#342755',-18,0,-15,-22,-9,-41,3,-58,12,-67,12,0)
  path('#b397c4',-15,-4,-13,-20,-7,-40,2,-54,9,-57,8,-5)
  path('#654f8f',-12,-4,-9,-30,-4,-40,6,-55,6,-4)
  path('#493367',7,-56,11,-65,16,-1,7,-1)
  for(let i=7;i<54;i+=3){
    const l=-14+r((i/50)**2*18)
    stroke(l,-i,6,-i-1,i%2?'#ffc99d':'#a38dc9')
  }
  stroke(11,-73,11,-4,'#ffe4ac',2)
  stroke(10,-65,1,-55,'#fff2c5',2);stroke(1,-55,-8,-40,'#fff2c5',2)
  stroke(-8,-40,-14,-22,'#f9bfac',2);stroke(-14,-22,-16,-3,'#ffdbb1',2)
  stroke(6,-57,6,-5,'#ffc385',2)
  for(let i=0;i<3;i++){
    const b=-7-i*14
    stroke(5,b,-12+i*3,b-10,'#efb0b1')
  }
  stroke(-4,-51,7,-51,'#ffba82',3);stroke(-5,-52,7,-52,'#fffad0')
  stroke(-3,-50,4,-46,'#ffdfae')
  stroke(10,-43,19,-43,'#e79898',3);stroke(11,-44,19,-44,'#ffe48f')
  stroke(-19,-2,17,-2,'#533469',4);stroke(-18,-4,17,-4,'#f8a17c')
}
function eye(c,x,y,d){
  for(let i=0;i<96;i++){
    const t=i*tau/96,k=t+tau/96
    line(c,x+d*cos(t),y+d*sin(t),x+d*cos(k),y+d*sin(k),'#c189b2',2)
    if(i%4===0){
      line(c,x,y,x+d*cos(t),y+d*sin(t),'#9175aa')
      box(c,x+d*cos(t)-1,y+d*sin(t)-1,3,3,'#f7ab7e')
    }
  }
  line(c,x,y,x-d*.5,y+d,'#454063',4);line(c,x,y,x+d*.5,y+d,'#454063',4)
  disk(c,x,y,4,'#f6b48a')
}
function skyline(w,h,hero){
  const a=sheet(w,h),c=a.getContext('2d'),rnd=random(318)
  const ht=hero?min(151,h-8):min(337,r(h*.71))
  // Clusters of Marina towers, separated by the three landmarks.
  const blocks=[[0,11,27],[12,18,38],[31,14,48],[47,16,33],[68,14,29],[86,14,43],[102,11,34],[117,22,45],[143,11,34],[158,14,26],[173,13,34],[214,17,36],[231,12,49],[245,13,37],[262,20,32],[284,12,23],[343,15,27],[362,20,49],[382,15,40],[401,19,31],[423,13,46],[439,19,37],[463,16,30],[484,13,38],[501,16,29],[596,17,36],[616,17,48],[635,11,27],[654,19,38],[679,25,54],[708,19,43],[738,18,25],[759,14,47],[775,15,36]]
  const unit=hero?min(h/121,1.25):min(h/207,2.75)
  for(let i=0;i<blocks.length;i++){
    const [x,width,height]=blocks[i]
    tower(c,rnd,x,h,width,r(height*unit),i)
  }
  khalifa(c,198,h,ht)
  arab(c,316,h,r(min(ht*.59,hero?81:159)))
  eye(c,555,h-r(unit*20),r(unit*25))
  for(let x=0;x<w;){
    const v=r(5+rnd()*9),b=r((hero?1:2)*(4+12*rnd()))
    box(c,x,h-b,v,b,'#24193b')
    box(c,x,h-b,v,1,'#865572')
    for(let j=0;j<v-1;j+=3)if(rnd()<.8)box(c,x+j,h-b+2,2,1,'#f7a875')
    x+=v+2+r(rnd()*6)
  }
  box(c,0,h-3,w,3,'#231737')
  for(let x=0;x<w;x+=4){
    if(rnd()>.15)box(c,x,h-2,r(1+rnd()*3),1,rnd()<.5?'#f49364':'#ffda85')
    if(rnd()>.8)halo(c,x,h-2,6,'#ff895864')
  }
  return a
}

function palm(c,x,y,h,dir){
  const shade='#17142f',shadow='#0c0e24',rim='#573956',s=h/86,t=y-h
  const px=a=>x+r(dir*a*s),py=b=>t+r(b*s)
  for(let j=0;j<h;j++){
    const u=j/h,xx=px(11*u*u),b=r((3+u*4)*s)
    box(c,xx-floor(b*.5),t+j,b+1,1,shadow)
    if(j%5<2)box(c,xx-floor(b*.5),t+j,b*.7,1,'#31203b')
    if(j%5!==4)box(c,xx-floor(b*.5),t+j,1,1,'#744556')
  }
  for(const [ex,ey,bend] of [[-37,5,11],[27,-7,10],[3,-22,5],[-15,-17,7],[33,10,12],[-31,22,18],[22,27,20],[-12,31,11],[12,33,7]]){
    for(let i=0;i<26;i++){
      const u=i/25,dx=ex*u,dy=ey*u-bend*4*u*(1-u),len=(1-u)*7+3
      const a=px(dx),b=py(dy),d=ex<0?-1:1
      line(c,a,b,px(dx+d*len*.8),py(dy+len),shade,max(1,r(2*s)))
      if(i%3!==1)line(c,a,b,px(dx+d*len*.45),py(dy+len*.6),shadow,max(1,r(2*s)))
      box(c,a,b,max(1,s),1,i%5<3?rim:shade)
    }
  }
  disk(c,x,t+1,max(2,r(3*s)),shadow)
}
function palms(h,hero){
  return sheet(780,h,c=>{
    const m=hero?min(.64*h,92):min(h*.35,177)
    for(const [x,z,d] of [[17,.82,-1],[370,1,1],[421,.58,-1],[653,.71,1],[731,.9,-1]])palm(c,x,h,r(m*z),d)
  })
}
function water(h){
  return sheet(790,h,c=>{
    const rnd=random(256)
    box(c,0,0,790,h,gradient(c,0,h,['#7d416a','#402853','#222141','#161732']))
    for(let x=0;x<790;){
      const width=2+rnd()*12,k=['#f0966c','#fec27a','#fd9089','#bb6e9a','#9378c1','#9167ae'][floor(rnd()*6)]
      const l=h*(.27+rnd()*.93)
      for(let y=0;y<l;y+=1+floor(rnd()*2)){
        c.globalAlpha=(1-y/l)*(.3+rnd()*.66)
        box(c,x+(rnd()-.5)*5,y,max(1,width*abs(1.15-y/l)*rnd()),1,k)
      }
      x+=width
    }
    c.globalAlpha=1
    for(let i=0;i<190;i++)box(c,rnd()*790,rnd()*h,rnd()*20,1,i%2?'#17112b75':'#c69de22e')
  })
}
function road(h,offset,hero){
  const a=sheet(480,h),c=a.getContext('2d'),rnd=random(197),step=hero?7:15
  const curb=offset+step+4
  // The promenade railing leaves the water visible through its posts.
  box(c,0,0,480,2,'#22152f')
  box(c,0,0,480,1,'#b07470')
  for(let x=0;x<480;x+=30){
    box(c,x,0,3,offset,'#161124');box(c,x,0,1,offset,'#71415d')
    box(c,x+1,0,2,2,'#ffdf91')
  }
  const y=hero?5:13
  box(c,0,y,480,5,'#120e24');box(c,0,y,480,1,'#6d4161')
  box(c,0,y+2,480,1,'#e8905f')
  box(c,0,y+4,480,h,gradient(c,y+4,h-y-4,['#442d50','#251d39','#171327','#100d1d']))
  box(c,0,y+4,480,offset-y+step,gradient(c,y+4,offset-y+step,['#33223c','#48324c','#291b38']))
  for(let i=0;i<112;i++)box(c,rnd()*480,y+4+rnd()*(offset+step-y-4),1+rnd()*14,1,i%2?'#7e607454':'#15122e63')
  for(let x=0;x<480;x+=60){
    const b=hero?17:27
    shape(c,'#d49468',[x+4,offset+step-3,x+b,offset+step-3,x+b-4,offset+step,x,offset+step])
    line(c,x+4,offset+step-3,x+b,offset+step-3,'#efb879')
  }
  box(c,0,curb,480,3,'#161126')
  box(c,0,curb+1,480,1,'#845774')
  const bh=hero?5:10
  for(let x=0;x<480;x+=30){
    box(c,x,curb+3,29,bh,'#47304c')
    box(c,x,curb+3,29,2,'#8b5362')
    box(c,x+1,curb+5,22,1,'#623c57')
    box(c,x,curb+3,1,bh,'#2e1d39')
  }
  const edge=curb+3+bh
  box(c,0,edge,480,2,'#100d22')
  if(hero)return a
  box(c,0,edge+2,480,h-edge-2,gradient(c,edge+2,h-edge,['#291c34','#171427','#100d1a']))
  for(let j=0;j<3;j++){
    for(let x=-40;x<480;x+=80){
      const u=x+(j%2)*40,v=edge+5+j*19
      box(c,u,v,79,17,j?'#221a30':'#37263e')
      box(c,u,v,79,1,j?'#332340':'#543551')
      box(c,u+3,v+2,19,2,'#51364b61')
      box(c,u+70,v+10,5,1,'#76526d42')
    }
  }
  for(let x=0;x<480;x+=120){
    box(c,x+13,edge+8,32,7,'#0d0c1d')
    box(c,x+16,edge+10,26,3,'#bf5250')
    box(c,x+17,edge+10,24,1,'#ffbc74')
    halo(c,x+29,edge+12,24,'#fb56332b')
  }
  box(c,0,edge+62,480,3,'#100e20')
  for(let i=0;i<200;i++)box(c,rnd()*480,edge+68+rnd()*max(2,h-edge-68),3+rnd()*35,1,i%2?'#77608729':'#0a091c55')
  box(c,0,edge+13,480,h-edge-13,gradient(c,edge+13,h-edge-13,['#0d0b1500','#0d0b1540','#0d0b15f0']))
  return a
}
const flares=[
  ['#fff8bd','#ffcf64','#ff8850','#e55453'],
  ['#fff3d1','#ffb19b','#ff678a','#df426d'],
  ['#ffebff','#d9a1ff','#aa71fd','#b74bcf']
]
function flare(c,x,y,d,age,kind,glows){
  if(age<0||age>1)return
  const hue=flares[kind]
  if(age<.14){
    const b=y+(1-age/.14)*d*1.8
    line(c,x,b,x-1,b+4,hue[1]);box(c,x,b,1,2,white)
    return
  }
  const p=(age-.14)/.86,fade=min(1,(1-p)*2.2),count=d<22?14:24
  const alpha=c.globalAlpha,rad=1-(1-p)**3,droop=d*.44*p*p
  c.globalAlpha=alpha*fade
  c.drawImage(glows[kind],x-r(d),y-r(d),r(d*2),r(d*2))
  for(let j=0;j<count;j++){
    const k=tau*j/count+kind*.16,reach=d*(.91+.095*sin(j*19.76)+.045*cos(j*93.11))
    const xx=cos(k)*reach,yy=sin(k)*reach
    const len=(j%3===0?.56:.37)*(1-p*.79)
    for(let i=0;i<8;i++){
      const u=rad*(1-i*len/7),b=x+xx*u,v=y+yy*u+droop*(1-i*.105)
      c.globalAlpha=alpha*fade*(1-i*.1)
      box(c,b,v,1,1,hue[i<1?0:i<3?1:i<5?2:3])
      if(!i&&j%4===0&&p>.26)box(c,b,v+1,1,1,hue[1])
      if(!i&&j%7===0&&p>.38&&p<.65)star(c,b,v,1,hue[0])
    }
    if(j%2===0&&p<.72){
      c.globalAlpha=alpha*min(1,(.72-p)*3)
      const a=k+pi/count,m=reach*rad*(.43+.07*cos(j*4))
      for(let i=0;i<3;i++)box(c,x+cos(a)*(m-i*1.25),y+sin(a)*(m-i*1.25)+droop*.55,1,1,hue[i+1])
    }
  }
  c.globalAlpha=alpha*max(.33,1-p)
  if(p<.67)star(c,x,y,p<.28?3:1,hue[0])
  c.globalAlpha=alpha
}
function festival(c,h,t,hero,night,glows){
  if(night<.03)return
  c.globalAlpha=night*(hero?1:.84)
  const n=hero?1:1.55
  flare(c,132,r(h*(hero?.263:.395)),30*n,mod(t/3.2+.45,1.16),0,glows)
  flare(c,275,r(h*(hero?.293:.485)),36*n,mod(t/3.65+.54,1.12),1,glows)
  flare(c,340,r(h*(hero?.176:.35)),18*n,mod(t/2.73+.39,1.39),0,glows)
  flare(c,167,r(h*(hero?.442:.63)),14*n,mod(t/3.5+1.06,1.43),2,glows)
  for(let i=0;i<14;i++){
    const a=.5+.5*cos(t*2.3+i*27)
    if(a<.53)continue
    c.globalAlpha=night*a
    star(c,mod(i*137+35,388),r(h*(.08+mod(i*.27,.59))),a>.97?2:1,i%2?'#f8bf85':'#c5aff8')
  }
  c.globalAlpha=1
}
function plane(c,h,t){
  const x=r(mod(15*t+470,620))-20,y=r(h*.28-x*.04)
  if(x>400)return
  box(c,x-25,y,19,1,'#e5acba55');box(c,x-11,y,8,1,'#efe3c8')
  box(c,x-5,y-1,3,1,'#ffe6c3');box(c,x-8,y-2,2,3,'#dac8de')
  box(c,x-7,y+1,2,1,'#d1979e');box(c,x-11,y-1,1,1,mod(t,1)<.5?'#ff5e47':'#773759')
}

function panorama(s){
  const hero=s.hero,h=ceil(s.height),ground=hero?r(h*.844):r(s.ground)
  const offset=hero?14:29,rail=ground-offset
  const coast=hero?rail-r(max(13,h*.103)):rail-r(min(116,ground*.17))
  const a=sheet(W,h)
  const glows=flares.map(hue=>sheet(88,88,c=>halo(c,44,44,44,hue[2]+'42')))
  return {h,hero,ground,rail,coast,a,c:a.getContext('2d'),glows,skies:[sky(coast,hero,0)],
    far:distant(560,coast,hero),city:skyline(790,coast,hero),water:water(rail-coast+18),
    trees:palms(rail+(hero?6:16),hero),road:road(h-rail,offset,hero)}
}
function environment(p,s,t,d){
  const {c,h,hero,ground,rail,coast}=p
  const cycle=hero?0:mod(t/27,4),now=floor(cycle),next=(now+1)%4
  const mix=min(1,max(0,(cycle-now-.46)/.54)),w=mix*mix*(3-2*mix)
  const night=now===0?1-w:next===0?w:0
  const view=i=>p.skies[i]||(p.skies[i]=sky(coast,hero,i))
  c.drawImage(view(now),0,0)
  if(w){c.globalAlpha=w;c.drawImage(view(next),0,0);c.globalAlpha=1}
  const daylight=now===2?1-w:next===2?w:0
  if(night<1){
    if(!p.sun)p.sun=sheet(224,224,g=>{
      halo(g,112,112,112,'#ffdb717d');halo(g,112,112,66,'#ffe39cd4')
      disk(g,112,112,32,'#fffbd4')
    })
    const progress=(cycle-.46)/3.54
    const sunX=52+278*progress,sunY=coast*(1.08-.595*sin(pi*progress))
    const radius=r(111-19*daylight)
    c.globalAlpha=1-night
    c.drawImage(p.sun,r(sunX)-radius,r(sunY)-radius,2*radius,2*radius)
    c.globalAlpha=1
  }
  festival(c,coast,t,hero,night,p.glows)
  plane(c,coast,t)
  const shift=hero?d*.029:d*.028
  tile(c,p.far,hero?d*.011:d*.013,0)
  tile(c,p.city,shift,0)
  tile(c,p.water,shift,coast)
  const waterH=rail-coast
  for(let i=0;i<(hero?21:39);i++){
    const x=r(mod(i*79.57-shift*.86,400)),y=r(coast+mod(i*13.271,waterH))
    c.globalAlpha=.3+.26*sin(t*1.9+i*1.23)
    box(c,x,y,2+i%8,1,i%3?'#ffbf8a':'#f3c9ff')
  }
  c.globalAlpha=1
  if(night<1){
    c.globalAlpha=.15*max(0,1-night-daylight)
    box(c,0,0,W,rail+12,'#ffc68e')
    c.globalAlpha=.16*daylight
    box(c,0,0,W,rail+12,'#a9d8e7');c.globalAlpha=1
  }
  tile(c,p.trees,hero?d*.105:d*.22,0)
  tile(c,p.road,d,rail)
  if(s.record>0){
    c.globalAlpha=s.record
    box(c,0,ground+1,W,3,light);box(c,0,ground+4,W,2,orange)
    c.globalAlpha=1
  }
}
function dust(c,x,y,p,t){
  for(let i=0;i<7;i++){
    const a=mod(i*.45+t,1)
    c.globalAlpha=(1-a)*.8
    box(c,x-a*(21+9*(i%4)),y-1-sin(a*pi)*(i%4+2)*p,r(1+(1-a)*4),i%2+1,i%3?'#ffcc81':'#ee8662')
  }
  c.globalAlpha=1
}
function drawActor(c,assets,p,s,t,d){
  const {ground,hero,h}=p
  if(hero){
    const size=min(1.48,h/152),x=(s.heroX??(45+39*size))-39*size,lift=s.heroLift||0,y=ground-lift,cx=x+39*size
    // Objects stay anchored in world space. Work one stretch ahead so the
    // next arc is already approaching while the current one exits the frame.
    const phase=s.heroPhase??0,group=s.heroSegment??0,apex=s.heroApex??h*.262
    const diameter=max(13,min(22,r(size*16)))
    for(let z=0;z<2;z++){
      const origin=600*z-phase
      const stage=(group+z)%vehicleGeometry.length,geom=vehicleGeometry[stage]
      const rock=cx+origin+250
      const weight=min(.93,apex/78),ty=geom.obstacle.type
      if(rock>-45&&rock<W+45){
        const pic=assets.items[ty]||(assets.items[ty]=obstacle(geom.obstacle))
        const w=r(pic.width*weight),ht=r(pic.height*weight)
        disk(c,rock,ground,r(w*.5)+2,'#11091b88',2)
        c.drawImage(pic,r(rock-w/2),ground-ht,w,ht)
      }
      // One bonus on the open road past the obstacle, at the top of the hop that
      // reaches it. Pick-up stars are drawn on the leading edge instead of through the body.
      const dx=origin+heroCoin.at
      if(heroCoin.on(group+z)&&dx>= -31&&cx+dx<=W+diameter+14){
        const jump=apex*heroCoin.height
        const offset=geom.coinHeight*size
        const k=cx+dx+size*geom.reach,b=ground-offset-jump
        if(dx>0){
          pickup(c,assets.coin,k-diameter/2,b-diameter/2,diameter,t,stage*2,false)
        }else if(!s.reduced){
          const u=-dx/31
          c.globalAlpha=1-u
          for(let j=0;j<6;j++){
            const a=j*tau/6+u*.5
            star(c,k+cos(a)*(7+19*u)+u*20,b+sin(a)*(7+19*u)-u*18,j%3?1:2,j%2?white:yellow)
          }
          c.globalAlpha=1
        }
      }
    }
    disk(c,cx,ground,r(((s.vehicle===3?39:28)+17/(1+lift*.03))*size),'#0b071d9c',4)
    if(lift<2&&!s.reduced)dust(c,x+(s.vehicle===3?-7:s.vehicle===2?2:12),ground,1.7,t*1.6)
    rider(c,assets,x,y,size,d/size,t,s.heroTilt||0,0,0,s)
    return
  }
  for(let i=0;i<s.items.length;i++){
    const a=s.items[i]
    if(a.x>W+20||a.x+a.w< -20)continue
    if(a.type==='coin')pickup(c,assets.coin,a.x,a.y,a.w,s.reduced?0:t,s.reduced?5:(a.x+d)/42,false)
    else{
      const art=assets.items[a.type]||(assets.items[a.type]=obstacle(a))
      disk(c,a.x+a.w/2,ground,r(a.w/2)+3,'#11092188',3)
      c.drawImage(art,r(a.x),r(a.y))
    }
  }
  const q=s.player,bottom=q.y+q.h,cr=s.crash||0,drop=max(0,ground-bottom),land=q.land||0
  disk(c,q.x+39,ground,r((s.vehicle===3?29:18)+24/(1+drop*.01)),'#120a23a0',3)
  if(q.grounded&&!s.reduced)dust(c,q.x+(s.vehicle===3?-5:s.vehicle===2?2:13),ground,.65+land*2.5,t*2.85)
  if(land&&!s.reduced)dust(c,q.x+63,ground,land*2,t*2.85)
  const turn=q.flip>0?-tau*q.flip:q.grounded?0:min(.23,max(-.34,q.vy*.025))
  const fall=cr*cr*(3-2*cr)
  const tilt=cr&&turn< -pi?turn+tau:turn
  const px=q.x+fall*28,base=bottom+fall*(ground-bottom)-18*sin(cr*pi)
  rider(c,assets,px,base,1,d,s.reduced?0:t,s.reduced?0:tilt*(1-fall)+fall*1.29,land,fall,s)
  if(cr>.01&&!s.reduced){
    for(let i=0;i<15;i++){
      const u=i*125.7,v=22+mod(i*45,61)
      const x=q.x+64+cos(u)*cr*v,y=ground-17-abs(sin(u))*sin(pi*cr)*v
      c.globalAlpha=1-cr
      line(c,x,y,x+cos(u)*4,y-5,i%2?yellow:white,2)
    }
    c.globalAlpha=1
  }
}
export function createArt(canvas){
  const dst=canvas.getContext('2d')
  let p,assets={...garage(),coin:coin(),items:Object.create(null)}
  function draw(s){
    if(!assets||!(s.height>48))return
    if(!p||p.h!==ceil(s.height)||p.hero!==s.hero||!s.hero&&p.ground!==r(s.ground))p=panorama(s)
    const t=s.reduced&&s.hero?0:s.time||0,d=s.reduced&&s.hero?0:s.distance??t*64
    environment(p,s,s.reduced?0:t,d)
    drawActor(p.c,assets,p,s,t,d)
    dst.save();dst.imageSmoothingEnabled=false
    const shake=s.reduced?0:(s.crash||0)
    if(shake&&shake<.55){
      const gain=(.55-shake)*4.5
      dst.drawImage(p.a,r(cos(shake*92)*gain)-3,r(sin(shake*63)*gain)-3,W+6,p.h+6)
    }else dst.drawImage(p.a,0,0,W,p.h)
    dst.restore()
  }
  return {
    draw,
    coin(x,y,size){
      if(!assets)return
      dst.save();dst.imageSmoothingEnabled=false
      dst.drawImage(assets.coin,x-size*.9,y-size*.9,size*1.8,size*1.8)
      dst.restore()
    },
    dispose(){p=assets=null}
  }
}

// The postcard is only a renderer. Its clock cannot advance the simulation.
// Cache each depth plane on resize and scroll the planes at different speeds.
export function finishScene(canvas,stage,gala=false){
  const ctx=canvas.getContext('2d')
  const glows=flares.map(hue=>sheet(88,88,c=>halo(c,44,44,44,hue[2]+'42')))
  const assets=gala?null:(portraits||(portraits=garage()))
  const scene={vehicle:stage,upgrade:1}
  const speed=gala?0:[116,157,205,245][stage]
  let h,base,veil,coast,ground,scale,rail,cityY,far,towers,bay,trees,street,glint
  function resize(){
    const w=canvas.clientWidth,ch=canvas.clientHeight
    if(!w||!ch)return
    const height=max(77,r(ch*W/w))
    if(height===h)return
    h=height;canvas.width=W;canvas.height=h
    canvas.style.imageRendering='pixelated'
    ctx.imageSmoothingEnabled=false
    ground=h-14;coast=ground-min(38,r(h*.15));rail=ground-10
    if(gala){coast=r(.88*h);rail=h}
    const cityH=min(152,r(h*(gala?.39:.475)))
    cityY=coast-cityH
    scale=stage===3?min(2,h*.385/36):min(1.76,h*.397/(stage===2?72:80))
    base=sky(coast,true,0)
    const b=base.getContext('2d')
    box(b,0,0,W,coast,gradient(b,0,coast,['#130f2599','#19132a33','#1d132400']))
    far=distant(560,cityH,true)
    towers=skyline(790,cityH,true)
    bay=water(rail-coast+13)
    if(gala){
      // Keep the Burj behind the right-hand cascade. The award and text stay clear in the centre.
      veil=sheet(W,h,c=>{
        box(c,0,0,W,h,gradient(c,0,h,['#09072030','#13092000','#130e2c48','#160e2599']))
        const shadow=c.createRadialGradient(195,h*.7,1,195,h*.7,161)
        shadow.addColorStop(0,'#120d29e3');shadow.addColorStop(.56,'#170c28aa');shadow.addColorStop(1,'#190d2600')
        box(c,0,0,W,h,shadow)
      })
      return
    }
    const size=r(min(88,h*.28)),treeH=ceil(size*1.42)+3
    trees=sheet(820,treeH,c=>{
      for(const [x,k,dir] of [[48,.91,-1],[362,1,1],[435,.65,-1],[708,.87,1]])
        palm(c,x,treeH,r(size*k),dir)
    })
    street=road(30,10,true)
    // Darken the centre only, leaving the edges free for fireworks.
    veil=sheet(W,h,c=>{
      const fade=c.createRadialGradient(195,.3*h,12,195,.3*h,max(140,min(208,h*.54)))
      fade.addColorStop(0,'#110c28e0');fade.addColorStop(.53,'#130e2a93')
      fade.addColorStop(1,'#100c2400')
      box(c,0,0,W,h,fade)
    })
    glint=sheet(240,160,c=>halo(c,120,80,80,'#ffc37e37'))
  }
  // Staggered launch, burst, embers and a soft reflection in the bay.
  function burst(t,x,y,rad,phase,kind){
    const cycle=floor(phase),u=(phase-cycle)*1.19
    if(u>1)return
    const colour=(cycle+kind)%3
    x=r(x+sin(cycle*2.4+kind)*11)
    y=r((y+.035*sin(cycle*4.1+kind))*h)
    const size=rad*min(1.13,h/258)
    flare(ctx,x,y,size,u,colour,glows)
    if(u>.14&&u<.83&&rail>coast+4){
      ctx.globalAlpha=.42*(.83-u)
      for(let i=0;i<6;i++){
        const dx=sin(t*5+i*23)*9
        box(ctx,x+dx-4,coast+2+i*(rail-coast-3)/6,6+(i%3)*3,1,flares[colour][1])
      }
      ctx.globalAlpha=1
    }
  }
  return (seconds=1,measure=false)=>{
    if(!h||measure)resize()
    if(!h)return
    const t=seconds,travel=t*speed,parallax=travel*.077
    ctx.drawImage(base,0,0)
    for(let i=0;i<10;i++){
      const twinkle=.5+.5*cos(2.4*t+29*i)
      if(twinkle>.56){
        ctx.globalAlpha=(twinkle-.56)*1.8
        star(ctx,mod(63*i+31,368),r((.06+mod(i*.13,.51))*h),i%3===0?2:1,i%2?light:'#c6b3fc')
      }
    }
    ctx.globalAlpha=1
    tile(ctx,far,parallax*.4,cityY)
    tile(ctx,towers,686+parallax,cityY)
    tile(ctx,bay,75+parallax*1.44+(gala?t*3:0),coast)
    // The bursts are kept to the edges. Clip the rising trails at the coast.
    ctx.save();ctx.beginPath();ctx.rect(0,0,W,rail);ctx.clip()
    if(gala){
      burst(t,77,.454,51,t/2.85+.02,0)
      burst(t,325,.22,58,t/3.3+.24,1)
      burst(t,303,.425,31,t/2.44+.51,2)
      burst(t,110,.123,31,t/3.91+.70,1)
      ctx.restore()
      ctx.drawImage(veil,0,0)
      // One short fountain of gold pixels as the winner is revealed.
      if(t<2.9)for(let i=0;i<74;i++){
        const k=(t-.61-(i%8)*.035)/1.8
        if(k<=0||k>=1)continue
        const a=i*2.39996,v=56+i%17*7,x=195+cos(a)*v*k*1.6,y=h*.31+sin(a)*v*k+h*k*k*.98
        ctx.globalAlpha=min(1,(1-k)*3)
        box(ctx,x,y,i%3+1,1+i%2,['#ffd17b','#fff1b6','#d6beff'][i%3])
      }
      ctx.globalAlpha=1
      return
    }
    burst(t,72,.471,36,t/2.94+.92,0)
    burst(t,322,.232,42,t/3.48+.12,1)
    burst(t,301,.463,24,t/2.67+.54,2)
    burst(t,84,.145,19,t/3.83+.27,2)
    ctx.restore()
    tile(ctx,trees,32+travel*.295,rail+4-trees.height)
    tile(ctx,street,1+travel,rail)
    ctx.drawImage(veil,0,0)
    const entry=162*(1-min(1,t/.78))**3
    const centre=195-entry
    disk(ctx,centre,ground,r(scale*(stage===3?55:47)),'#0c071db8',max(2,r(4*scale)))
    ctx.drawImage(glint,r(centre-120),r(ground-29*scale-80))
    dust(ctx,centre-(stage===3?48:32)*scale,ground,.8,t*1.81)
    rider(ctx,assets,centre-39*scale,ground,scale,(travel-entry)/scale,t,0,0,0,scene)
  }
}

// Independent of the finite score count-up and leaderboard animations.
// Suspend instead of catching up after app switches and offscreen scrolling.
export function playFinish(canvas,stage,enter,gala=false){
  const draw=finishScene(canvas,stage,gala),media=matchMedia('(prefers-reduced-motion: reduce)')
  let age=enter&&!media.matches?0:gala?3.36:1,raf=0,last=null,next=0,visible=true,paused=false,dead=false
  const period=1000/30
  function frame(now){
    raf=0
    if(dead||paused||!visible||document.hidden||media.matches||!canvas.isConnected)return
    if(now>=next-.5){
      if(last!==null)age+=min(.1,max(0,now-last)/1000)
      draw(age)
      next=last===null||now-next>period?now+period:next+period
      last=now
    }
    raf=requestAnimationFrame(frame)
  }
  function sync(){
    if(raf)cancelAnimationFrame(raf)
    raf=0;last=null;next=0
    if(dead||paused||!visible||document.hidden)return
    if(media.matches){age=max(age,1);draw(age,true);return}
    raf=requestAnimationFrame(frame)
  }
  const observer=globalThis.IntersectionObserver?new IntersectionObserver(entries=>{
    visible=entries[entries.length-1].isIntersecting;sync()
  }):null
  observer?.observe(canvas)
  media.addEventListener?.('change',sync)
  draw(age,true);sync()
  return {
    resize(){if(!dead)draw(age,true)},
    pause(){paused=true;sync()},
    resume(){paused=false;sync()},
    destroy(){dead=true;sync();observer?.disconnect();media.removeEventListener?.('change',sync)}
  }
}
