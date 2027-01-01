/* AMBAR · вход в режим и игра BLOCK DRIVE / BLOCK OPER / BLOCK STAR.
   Правила, рисунок, ползунок и движение — из пакета «Режим тетриса и Локатор» (31 дек 2026); состояние
   режима и просьбы сюда не входит, его держит страница. Стили — ambar-play.css. */
;(function(){
'use strict'
function blockGame(opt = {}){
  const W = 10, H = 20, LOCK = 500, RESETS = 15, BURN = 260, HOLD = 160, REPEAT = 45, IDLE = 30000;
  const POINTS = [0, 100, 300, 500, 800], emit = opt.on || (() => {}), random = opt.random || Math.random;
  const SHAPES = ['..../XXXX/..../....', 'XX/XX', '.X./XXX/...', '.XX/XX./...', 'XX./.XX/...', 'X../XXX/...', '..X/XXX/...']   // I O T S Z J L
    .map(t => t.split('/').map(r => [...r].map(c => c === 'X' ? 1 : 0)));
  const KICKS = [[[0,0],[-1,0],[-1,-1],[0,2],[-1,2]], [[0,0],[1,0],[1,1],[0,-2],[1,-2]], [[0,0],[1,0],[1,-1],[0,2],[1,2]], [[0,0],[-1,0],[-1,1],[0,-2],[-1,-2]]];
  const KICKS_I = [[[0,0],[-2,0],[1,0],[-2,1],[1,-2]], [[0,0],[-1,0],[2,0],[-1,-2],[2,1]], [[0,0],[2,0],[-1,0],[2,-1],[-1,2]], [[0,0],[1,0],[-2,0],[1,2],[-2,-1]]];
  const right = m => m[0].map((_, i) => m.map(r => r[i]).reverse());
  const shape = (k, r = 0) => { let m = SHAPES[k]; for(let i = 0; i < r; i++) m = right(m); return m; };
  const s = {grid: Array.from({length: H}, () => Array(W).fill(0)), cur: null, next: 0, bag: [], score: 0, lines: 0, level: 1,
             best: opt.best || 0, paused: false, over: false, clearing: null};
  let fall = 0, lock = 0, resets = 0, low = 0, idle = 0, dir = 0, rep = 0, down = -1;

  const speed = () => Math.max(90, 800 - (s.level - 1) * 70);      // миллисекунд на ряд
  const hit = (k, r, x, y) => shape(k, r).some((row, a) => row.some((v, b) => v && (x + b < 0 || x + b >= W || y + a >= H || (y + a >= 0 && s.grid[y + a][x + b]))));
  const cells = (p = s.cur) => p ? shape(p.k, p.r).flatMap((row, a) => row.flatMap((v, b) => v ? [[p.x + b, p.y + a]] : [])) : [];
  const ghost = () => { if(!s.cur) return null; let y = s.cur.y; while(!hit(s.cur.k, s.cur.r, s.cur.x, y + 1)) y++; return y; };
  const live = () => !!s.cur && !s.paused && !s.over;
  function draw(){                                                 // семь разных фигур, потом снова семь
    if(!s.bag.length){ s.bag = [0, 1, 2, 3, 4, 5, 6]; for(let i = 6; i > 0; i--){ const j = Math.floor(random() * (i + 1)); [s.bag[i], s.bag[j]] = [s.bag[j], s.bag[i]]; } }
    return s.bag.pop();
  }
  function spawn(){
    const k = s.next, p = {k, r: 0, x: Math.floor((W - SHAPES[k].length) / 2), y: k ? 0 : -1};
    s.next = draw(); fall = lock = resets = 0; low = p.y; down = -1;
    if(hit(p.k, p.r, p.x, p.y)){ finish(); return; }
    s.cur = p; emit('spawn', {k});
  }
  function finish(){
    s.cur = null; s.over = true; const record = s.score > s.best; if(record) s.best = s.score;
    emit('over', {score: s.score, best: s.best, record});
  }
  const touched = () => { if(hit(s.cur.k, s.cur.r, s.cur.x, s.cur.y + 1) && resets < RESETS){ lock = 0; resets++; } };
  function move(d){ idle = 0; if(!live() || hit(s.cur.k, s.cur.r, s.cur.x + d, s.cur.y)) return false; s.cur.x += d; touched(); emit('move', {d}); return true; }
  function turn(){
    idle = 0; if(!live()) return false; const p = s.cur, r = (p.r + 1) % 4;
    for(const [dx, dy] of p.k === 1 ? [[0, 0]] : (p.k ? KICKS : KICKS_I)[p.r])
      if(!hit(p.k, r, p.x + dx, p.y + dy)){ p.r = r; p.x += dx; p.y += dy; touched(); emit('turn', {dx}); return true; }
    return false;
  }
  function step(){
    if(!live() || hit(s.cur.k, s.cur.r, s.cur.x, s.cur.y + 1)) return false;
    s.cur.y++; fall = 0; if(s.cur.y > low){ low = s.cur.y; lock = resets = 0; } emit('fall'); return true;
  }
  function hard(){ idle = 0; if(!live()) return; const y = ghost(), rows = y - s.cur.y; s.cur.y = y; emit('drop', {rows}); place(); }
  function place(){
    const at = cells(), k = s.cur.k, high = at.some(([, y]) => y < 0); s.cur = null; down = -1;
    at.forEach(([x, y]) => { if(y >= 0) s.grid[y][x] = k + 1; }); emit('lock', {cells: at, k});
    if(high){ finish(); return; }
    const rows = s.grid.flatMap((row, y) => row.every(Boolean) ? [y] : []), n = rows.length;
    if(!n){ spawn(); return; }
    const add = POINTS[n] * s.level, was = s.level; s.score += add; s.lines += n; s.level = 1 + Math.floor(s.lines / 10);
    s.clearing = {rows, left: BURN}; emit('clear', {rows, n, add}); if(s.level > was) emit('level', {level: s.level});
  }
  function burn(ms){
    if((s.clearing.left -= ms) > 0) return; const {rows} = s.clearing; s.clearing = null;
    s.grid = [...rows.map(() => Array(W).fill(0)), ...s.grid.filter((_, y) => !rows.includes(y))]; emit('collapse', {rows}); spawn();
  }
  function pause(on){ if(s.over || s.paused === !!on) return; s.paused = !!on; idle = 0; dir = 0; down = -1; emit('pause', {on: s.paused}); }
  function key(name, on){
    idle = 0; if(s.paused || s.over) return;
    if(name === 'turn'){ if(on) turn(); return; }
    if(name === 'down'){ if(on) down = 0; else { if(down >= 0 && down < HOLD) hard(); down = -1; } return; }   // коротко — уронить, держать — быстрее
    const d = name === 'left' ? -1 : 1; if(on){ dir = d; rep = HOLD; move(d); } else if(dir === d) dir = 0;
  }
  function tick(ms){
    if(s.paused || s.over) return; if((idle += dir || down >= 0 ? 0 : ms) >= IDLE){ pause(true); return; }
    if(s.clearing){ burn(ms); return; }
    if(dir) for(rep -= ms; rep <= 0; rep += REPEAT) if(!move(dir)){ rep = REPEAT; break; }
    if(down >= 0) down += ms; if(!s.cur) return;
    const pace = down >= HOLD ? Math.min(REPEAT, speed()) : speed();
    for(fall += ms; fall >= pace;){ const rest = fall - pace; if(!step()){ fall = 0; break; } fall = rest; }
    if(!hit(s.cur.k, s.cur.r, s.cur.x, s.cur.y + 1)) return; if((lock += ms) >= LOCK) place();
  }
  const save = () => JSON.parse(JSON.stringify({grid: s.grid, cur: s.cur, next: s.next, bag: s.bag, score: s.score, lines: s.lines, level: s.level}));
  if(opt.saved){ Object.assign(s, JSON.parse(JSON.stringify(opt.saved)), {best: Math.max(s.best, opt.saved.best || 0)}); if(!s.cur) spawn(); else low = s.cur.y; }
  else { s.next = draw(); spawn(); }
  return {s, tick, key, move, turn, step, hard, pause, save, cells, ghost, shape, speed};
}

/* Три игры: один движок, свой мир у каждой. Цвета сняты с нынешних обложек. sky — верх и низ неба, first и second — светлый и основной цвет двух слов, rim — обводка, light — свет. */
const GAMES = {
  drive: {title: ['BLOCK', 'DRIVE'], sky: ['#021930', '#053745'], first: ['#FE8E1E', '#FE4705'], second: ['#C5FA4A', '#86DD02'], rim: '#FEDB05', light: '#28E6FC'},
  oper:  {title: ['BLOCK', 'OPER'],  sky: ['#110B36', '#2A1962'], first: ['#F07AE8', '#D534CF'], second: ['#DD60FA', '#AC38FB'], rim: '#2CA8EE', light: '#F6A13F'},
  star:  {title: ['BLOCK', 'STAR'],  sky: ['#160844', '#4D0D67'], first: ['#21E1F8', '#10BBE7'], second: ['#EF4C9B', '#E51F74'], rim: '#F8C143', light: '#24E3EF'},
};
/* Цвет клетки по номеру в grid: 1 I · 2 O · 3 T · 4 S · 5 Z · 6 J · 7 L. Светлая грань, лицо, тёмная грань. */
const BLOCKS = [null, ['#51EEF5', '#28E6FC', '#14C7EF'], ['#F7E650', '#FDD22B', '#F4B321'], ['#E74DED', '#9B23F6', '#611997'], ['#9FE96E', '#73DD25', '#34C431'],
                ['#EC544F', '#FA2F21', '#C11223'], ['#4F9CE2', '#1670FA', '#0D6096'], ['#FEB12D', '#FB853D', '#F07621']];

const WORDS = {
  score: 'Счёт', rows: 'Ряды', level: 'Уровень', best: 'Рекорд',
  pause: 'Пауза', resume: 'Продолжить', again: 'Новая игра', over: 'Игра окончена', record: 'Новый рекорд', replay: 'Играть снова',
};

/* Все рисунки строятся из контуров. Размеры в логических точках. */
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)), mix=(a,b,p)=>a+(b-a)*p;
function surface(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c}
const paints=new Map(), letters=new Map()
function grad(c,x,y,u,v,stops){
 const g=c.createLinearGradient(x,y,u,v)
 stops.forEach((s,i)=>Array.isArray(s)?g.addColorStop(...s):g.addColorStop(i/(stops.length-1),s))
 return g
}
function plate(c,x,y,w,h,r,fill,stroke,t=1){
 c.beginPath(); c.roundRect(x,y,w,h,r)
 if(fill){c.fillStyle=fill;c.fill()}
 if(stroke){c.strokeStyle=stroke;c.lineWidth=t;c.stroke()}
}
function halo(c,x,y,r,col,opacity=1,sy=1){
 c.save();c.translate(x,y);c.scale(1,sy);c.globalAlpha*=opacity
 const g=c.createRadialGradient(0,0,0,0,0,r)
 g.addColorStop(0,col);g.addColorStop(.45,col+'66');g.addColorStop(1,col+'00')
 c.fillStyle=g;c.fillRect(-r,-r,r*2,r*2);c.restore()
}
function spark(c,x,y,r,col){
 halo(c,x,y,r*1.6,col,.7);c.save();c.translate(x,y);c.scale(r,r);c.fillStyle='#fff'
 c.fill(new Path2D('M0 -1 Q.025 -.05 .85 0 Q.025 .04 0 1 Q-.025 .04 -.85 0 Q-.025 -.04 0 -1'));c.restore()
}
function drawGem(c,x,y,size,index,alpha=1){
 if(!index||size<=0)return
 if(!paints.has(index)){
  const [hi,mid,lo]=BLOCKS[index], tile=surface(192,192), k=tile.getContext('2d')
  k.scale(1.5,1.5)
  plate(k,1,1,126,126,25,'#080D29')
  plate(k,2,2,124,122,24,grad(k,10,0,79,109,['#fff',hi,mid,lo]),lo,1.8)
  k.save();k.clip()
  k.fillStyle=grad(k,80,35,105,119,[lo,mid,lo]); k.fill(new Path2D('M128 0L88 40 82 82 128 128Z'))
  k.fillStyle='#0806294D'; k.fill(new Path2D('M0 128L40 85 85 85 128 128Z'))
  k.fillStyle=grad(k,0,30,20,120,[hi,hi,lo]);k.fill(new Path2D('M0 0L31 31 31 93 0 128Z'))
  k.restore()
  plate(k,18,17,92,91,15,grad(k,34,17,73,112,[hi,mid,lo]),'#ffffff45',2)
  plate(k,21,19,86,84,14,grad(k,60,21,70,104,[mid,lo,mid]))
  k.fillStyle=grad(k,64,19,60,63,['#fff9','#fff1']);k.fill(new Path2D('M20 54V34Q20 19 35 19H93Q108 19 108 35V47Q60 43 20 61Z'))
  k.lineWidth=4;k.lineCap='round';k.strokeStyle='#ffffffe0';k.stroke(new Path2D('M10 41V29Q10 10 30 10H94'))
  k.lineWidth=2.4;k.strokeStyle='#fff7';k.stroke(new Path2D('M34 117H92Q117 117 117 96'))
  paints.set(index,tile)
 }
 c.save();c.globalAlpha*=alpha;c.drawImage(paints.get(index),x,y,size,size);c.restore()
}
const shapes=blockGame({random:()=>.17}).shape
function glyphCells(k,rot=0){
 const cells=shapes(k-1,rot).flatMap((r,y)=>r.map((n,x)=>n?[x,y]:null).filter(Boolean))
 const xs=cells.map(a=>a[0]),ys=cells.map(a=>a[1]),xc=(Math.max(...xs)+Math.min(...xs))/2,yc=(Math.max(...ys)+Math.min(...ys))/2
 return cells.map(([x,y])=>[x-xc,y-yc])
}
function piece(c,k,x,y,a,angle=0,opacity=1,rot=0,shine=true){
 c.save();c.translate(x,y);c.rotate(angle);c.globalAlpha*=opacity
 const cells=glyphCells(k,rot)
 for(const [u,v] of cells)halo(c,a*u,a*v,1.22*a,BLOCKS[k][1],.54)
 for(const [u,v] of cells)drawGem(c,(u-.5)*a,(v-.5)*a,a,k)
 if(shine&&a>21)spark(c,(cells[0][0]-.26)*a,(cells[0][1]-.34)*a,.32*a,BLOCKS[k][0])
 c.restore()
}
/* Исходные буквы высотой 100, внутренние просветы строятся правилом evenodd. */
const outlines={
 B:[81,'M4 7Q4 1 11 1H48C82 1 88 32 67 46C93 59 83 99 50 99H11Q4 99 4 92ZM30 21V39H44C59 39 59 21 44 21ZM30 58V79H46C62 79 62 58 46 58Z'],
 L:[69,'M4 7Q4 1 10 1H24Q31 1 31 8V76H62Q68 76 68 82V93Q68 99 62 99H10Q4 99 4 93Z'],
 O:[93,'M2 50C2 -16 91 -16 91 50C91 117 2 117 2 50ZM29 50C29 86 64 86 64 50C64 14 29 14 29 50Z'],
 C:[80,'M79 21L70 34Q67 38 62 34C45 17 29 28 29 50C29 74 46 82 62 67Q67 63 71 68L79 79Q82 84 76 89C50 114 2 98 2 50C2 4 48 -14 76 11Q82 16 79 21Z'],
 K:[86,'M4 7Q4 1 10 1H25Q31 1 31 7V38L55 5Q58 1 63 1H80Q88 1 83 9L54 47L84 91Q89 99 81 99H60Q56 99 53 94L35 66L31 71V93Q31 99 25 99H10Q4 99 4 93Z'],
 D:[88,'M4 7Q4 1 11 1H38C102 1 102 99 38 99H11Q4 99 4 92ZM31 24V76H38C65 76 65 24 38 24Z'],
 R:[85,'M4 7Q4 1 10 1H46C86 1 94 45 65 61L83 91Q88 99 80 99H61Q56 99 53 94L38 67H31V93Q31 99 25 99H10Q4 99 4 93ZM31 22V46H42C61 46 61 22 42 22Z'],
 I:[37,'M5 8Q5 1 11 1H26Q32 1 32 8V92Q32 99 26 99H11Q5 99 5 92Z'],
 V:[90,'M2 9Q0 1 8 1H24Q30 1 31 7L45 64L59 7Q61 1 66 1H82Q90 1 88 9L62 93Q60 99 54 99H36Q30 99 28 93Z'],
 E:[72,'M4 7Q4 1 10 1H64Q70 1 70 7V17Q70 23 64 23H30V39H57Q63 39 63 45V54Q63 60 57 60H30V77H65Q71 77 71 83V93Q71 99 65 99H10Q4 99 4 93Z'],
 P:[81,'M4 7Q4 1 10 1H45C92 1 92 72 45 72H31V93Q31 99 25 99H10Q4 99 4 93ZM31 22V50H41C60 50 60 22 41 22Z'],
 S:[77,'M71 13Q75 16 72 22L65 33Q62 37 57 33C27 13 18 35 42 39C96 48 80 107 34 100Q14 99 3 86Q0 83 3 78L11 67Q14 63 19 67C46 89 64 67 35 62C-16 53 -2 -3 41 0Q59 0 71 13Z'],
 T:[80,'M2 8Q2 1 9 1H71Q78 1 78 8V18Q78 24 71 24H54V93Q54 99 47 99H33Q26 99 26 93V24H9Q2 24 2 18Z'],
 A:[91,'M2 92L29 7Q31 1 37 1H55Q61 1 63 7L89 92Q92 99 85 99H69Q64 99 62 93L59 83H32L29 93Q27 99 22 99H7Q0 99 2 92ZM36 62H55L45 27Z']
}
function word(role,i){
 const key=role+i;if(letters.has(key))return letters.get(key)
 const g=GAMES[role], path=new Path2D(), palette=g[i?'second':'first']
 let w=0
 for(const letter of g.title[i]){
  const [a,d]=outlines[letter]
  path.addPath(new Path2D(d),new DOMMatrix().translate(w,0));w+=a+8
 }
 const tile=surface((w+26)*3,150*3),c=tile.getContext('2d')
 c.scale(3,3);c.translate(15,15);c.lineJoin='round';c.lineCap='round'
 const ink=role==='drive'?(i?'#306816':'#AE2F09'):(role==='oper'?'#60148D':(i?'#831945':'#065879'))
 const rim=g.rim,band=grad(c,0,-4,0,110,['#ffffed',rim,rim,role==='oper'?'#0880F1':'#E8830C',rim])
 function line(y,v,t){c.save();c.translate(0,y);c.strokeStyle=v;c.lineWidth=t;c.stroke(path);c.restore()}
 line(14,'#090A37',26);line(11,role==='oper'?'#074DB9':ink,23);line(7,band,22)
 line(0,'#fffbd9',20);line(1,band,19)
 line(4,ink,10);line(0,ink,8);line(0,'#FFFBC0',5.5);line(1,palette[0],4)
 c.fillStyle=grad(c,0,0,0,104,[[0,'#FFFCD8'],[.12,palette[0]],[.38,palette[0]],[.68,palette[1]],[.87,palette[1]],[1,ink]])
 c.fill(path,'evenodd')
 c.save();c.clip(path,'evenodd')
 line(0,ink+'59',6);line(2,'#FFFFFF86',3)
 c.fillStyle=grad(c,0,0,0,53,['#fff8','#fff1']);c.beginPath();c.ellipse(w*.48,-4,w*.66,58,-.03,0,Math.PI*2);c.fill()
 c.restore()
 letters.set(key,tile);return tile
}
function cosmic(c,w,h,role,cover=false){
 const g=GAMES[role],d=role==='drive',s=role==='star'
 let seed=35
 const rnd=()=>((seed=seed*16807%2147483647)/2147483647)
 c.fillStyle=grad(c,0,0,w*.18,h,[g.sky[0],g.sky[1],d?'#030c27':s?'#26094b':'#10082C']);c.fillRect(0,0,w,h)
 const X=w*(cover?.32:.49),Y=h*(cover?.48:.35)
 halo(c,X,Y,h*.61,d?'#048EC4':s?'#AA2EBF':'#5445EE',.66,.92)
 halo(c,w*.92,h*.75,h*.52,d?'#0084AA':'#BA11DF',.4)
 c.save();c.globalCompositeOperation='lighter'
 for(let j=0;j<(cover?58:30);j++){
   const a=rnd()*Math.PI*2,l=Math.hypot(w,h),r=l*(.105+rnd()*.46),th=(.001+rnd()**4*.028)*h
   const hue=[g.light,'#72B9FF','#C077FF',d?'#49FFF3':'#FF8DFC'][j%4]
   c.save();c.translate(X,Y);c.rotate(a)
   c.fillStyle=grad(c,r*.15,0,r,0,[hue+'00',hue+(j%3?'0C':'25'),hue+'00'])
   c.fill(new Path2D('M0 0L'+r+' '+(-th)+'L'+r+' '+th+'Z'))
   if(j%3===0){
    c.fillStyle=grad(c,r*.48,0,r,0,[hue+'00',hue+'75','#ffffffbb']);c.fill(new Path2D('M'+(r*.48)+' 0L'+r+' -1L'+r+' 1Z'));halo(c,r,0,th*.7+1,hue,.65)
   }
   c.restore()
 }
 for(let j=0;j<(s?370:100)*(cover?2:1);j++){
   let x=w*rnd(),y=h*rnd(),a=rnd()
   if(!cover&&y<100&&(x<80||x>w-80))continue
   if(y>h*.095&&y<h*.27&&x>w*.12&&x<w*.88&&!cover)continue
   if(a>.955)spark(c,x,y,(.004+rnd()*.006)*h,'#6CD7FF')
   else{c.fillStyle='rgba(199,235,255,'+(.13+a*.6)+')';c.beginPath();c.arc(x,y,a*1.4,0,7);c.fill()}
 }
 c.restore()
}
function coverArt(role){
 const can=surface(1600,893),c=can.getContext('2d'),g=GAMES[role]
 cosmic(c,1600,893,role,true)
 const p=role==='drive'?0:role==='oper'?1:2
 ;[[1,206,109,48,-.31],[2,530,80,54,.18],[4,854,118,54,.35],[5,117,732,46,.53],[7,775,751,61,-.24],[3,420,777,47,-.18],[6,1500,786,45,.32]].forEach(([k,x,y,a,r],i)=>piece(c,k,x,y,a,r,1,(i+p)%4))
 const cw=841
 for(let i=0;i<2;i++){
  const a=word(role,i),z=i?cw*.89:cw,h=z*a.height/a.width
  const y=i?412:188
  c.save();c.shadowColor=g.light;c.shadowBlur=34;c.drawImage(a,485-z/2,y,z,h);c.restore()
 }
 plate(c,913,373,15,15,4,role==='drive'?'#1B5468':'#502482')
 c.save();c.translate(1239,438);c.rotate(.114);c.translate(-180,-360)
 c.shadowColor=g.light;c.shadowBlur=44;plate(c,-12,-12,384,744,29,'#090935',g.rim,9)
 c.shadowBlur=0;plate(c,-5,-5,370,730,19,grad(c,0,0,360,720,['#191742','#050B27','#11113B']),'#ffffffaa',3)
 c.strokeStyle='#D5E5FF14';c.lineWidth=1.5
 for(let i=1;i<20;i++){c.beginPath();c.moveTo(0,i*36);c.lineTo(360,i*36);c.stroke();if(i<10){c.beginPath();c.moveTo(i*36,0);c.lineTo(i*36,720);c.stroke()}}
 piece(c,[3,7,5][p],166,147,36,0,1,p)
 // Decorative pattern of the cover only. Never used to initialize a session.
 const trim = ['0000755000','0077735500','0022336660','0022735560','6677744550','6666443220','6446133220','4422133770','7622133570']
 trim.forEach((row,i)=>{const y=i+11;return [...row].forEach((col,x)=>{if(+col||y===13)drawGem(c,x*36,y*36,36,+col||1)})})
 c.globalCompositeOperation='lighter';halo(c,185,486,240,g.light,1,.26);halo(c,165,486,310,'#ffffff',1,.04)
 for(let i=1;i<54;i++){
  const x=(i*251)%360,y=486+Math.sin(i*2.4)*Math.pow(i%9,2)
  if(i%6===0)spark(c,x,y,7+i%11,g.light)
  else halo(c,x,y,4+i%6,'#fffae0')
 }
 c.restore();return can
}

function createBoard(canvas, opts = {}) {
  const ctx = canvas.getContext('2d'), reduce = !!opts.reduce;
  const time = {shift:60, drop:90, lock:120, burn:260, fade:160, settle:220, end:500};
  const clamp = t => Math.max(0, Math.min(1, t)), out = t => 1 - (1 - clamp(t)) ** 3;
  const notify = (event, data = {}) => opts.update?.(game.s, event, data);
  let game, disposed = false, ready = !opts.wait, record = false;
  let clock = 0, last = 0, raf = 0, wake = 0, dirty = true, modified = false;
  let cell = 0, ratio = 0, pose = null, flights = [], burn = null, settling = null, overAt = null;
  let hand = null, nextWrite = 0, lastTick = -Infinity, pressingDown = false, dropped = false;
  const halos = new Map(), gray = new Map(), base = document.createElement('canvas');
  function save() {
    const s = game.s, snap = game.save();
    return Object.assign(snap, {best:s.best, paused:s.paused, over:s.over, record,
      clearing:s.clearing && {rows:[...s.clearing.rows], left:s.clearing.left}});
  }
  function write(force = false) {
    if (!ready || !modified || (!force && clock < nextWrite)) return;
    nextWrite = clock + 500;
    modified = false;
    try { opts.onSave?.(save()); } catch { modified=true; }
  }
  function valid(p) {
    const int = (x,a,b) => Number.isInteger(x) && x >= a && x <= b;
    return p && Array.isArray(p.grid) && p.grid.length === 20 &&
      p.grid.every(row => Array.isArray(row) && row.length === 10 && row.every(n => int(n,0,7))) &&
      int(p.next,0,6) && Array.isArray(p.bag) && p.bag.length <= 7 && p.bag.every(n => int(n,0,6)) &&
      [p.best ?? 0,p.lines,p.score,p.level].every(n => int(n,0,Number.MAX_SAFE_INTEGER)) &&
      p.level > 0 && (!p.clearing || (!p.cur && Array.isArray(p.clearing.rows) && p.clearing.rows.length > 0 && p.clearing.rows.length<=4 && p.clearing.rows.every(n => int(n,0,19)) &&
        Number.isFinite(p.clearing.left) && p.clearing.left > 0 && p.clearing.left <= time.burn)) &&
      (p.cur ? int(p.cur.k,0,6) && int(p.cur.r,0,3) && int(p.cur.x,-3,9) && int(p.cur.y,-4,19)
        : p.over || p.clearing);
  }
  function feedback(style) {
    if (style === 'tick') {
      const now = performance.now();
      if (now - lastTick < 90) return;
      lastTick = now;
    }
    try {
      if (opts.haptic) return opts.haptic(style);
      const h = window.Telegram?.WebApp?.HapticFeedback;
      if (style === 'tick') h?.selectionChanged();
      else h?.impactOccurred(style);
    } catch {}
  }

  // Keep a continuous visual pose even when a second input interrupts a turn.
  function visual() {
    if (!pose) return null;
    const a = out((clock - pose.at) / time.shift);
    return {x:pose.x + pose.dx * (1-a), y:pose.y + pose.dy * (1-a), angle:pose.angle * (1-a)};
  }
  function motion(turn = false, snap = false) {
    const p = game.s.cur;
    if (!p) { pose = null; return; }
    const old = !snap && !reduce && visual();
    pose = {x:p.x, y:p.y, at:old ? clock : clock-time.shift,
      dx:old ? old.x-p.x : 0, dy:old ? old.y-p.y : 0,
      angle:old ? old.angle - (turn ? Math.PI/2 : 0) : 0};
  }
  function startBurn(rows, at) {
    const sparks = [];
    if (!reduce) for (let i=0; i<Math.min(40,rows.length*14); i++) {
      const row = rows[i % rows.length], x = .25 + (i * 3.719) % 9.5;
      sparks.push({x, y:row+.5, dx:(x-5)*.21, dy:-.55-(i*1.701)%1.36,
        a:(i*.71)%1, color:BLOCKS[game.s.grid[row][Math.floor(x)]]?.[0] || '#fff'});
    }
    burn = {at, rows, sparks};
  }
  function onEvent(name, d = {}) {
    // Initial spawn can be emitted by the constructor before game is assigned.
    if (!game || disposed) return;
    dirty = modified = true;
    switch (name) {
      case 'spawn':
        if (dropped) feedback('light');
        dropped = false;
        motion(false,true);
        break;
      case 'turn': case 'move': case 'fall':
        motion(name === 'turn', !!hand?.axis);
        if (name !== 'fall' || pressingDown || hand?.axis === 'y') feedback('tick');
        return;
      case 'drop':
        if (!reduce && d.rows) {
          const from = visual() || {x:game.s.cur.x, y:game.s.cur.y-d.rows, angle:0};
          flights.push({at:clock, from, piece:{...game.s.cur}, fall:time.drop});
        }
        // A hard drop and its completed rows are a single tactile event.
        dropped = true;
        return;
      case 'lock': {
        pose = null;
        const prev = flights[flights.length-1];
        if (!reduce) {
          const f = prev && !prev.cells ? prev : {at:clock, fall:0};
          if (f !== prev) flights.push(f);
          Object.assign(f, d);
        }
        return;
      }
      case 'clear':
        dropped = false;
        startBurn(d.rows, clock);
        feedback(d.n === 4 ? 'medium' : 'light');
        break;
      case 'collapse': {
        burn = null;
        flights = [];
        if (!reduce) {
          // The renderer maps final row indices to their original offsets.
          const offsets = Array(20).fill(0);
          let below = 0;
          for (let y=19; y>=0; y--) {
            if (d.rows.includes(y)) below++;
            else offsets[y+below] = below;
          }
          settling = {at:clock, offsets};
        }
        break;
      }
      case 'pause':
        hand = null;
        pressingDown = false;
        if (d.on) { cancel(); write(true); }
        break;
      case 'over':
        if (dropped) feedback('light');
        dropped = false;
        record = d.record;
        overAt = clock - (reduce ? time.end : 0);
        write(true);
        break;
    }
    notify(name,d);
  }

  // The engine normally spawns on an empty cur. Preserve a pending line clear
  // or a completed game instead, without consuming the next piece in the bag.
  function init(snapshot, best, paused = false) {
    const saved = snapshot && {...snapshot};
    const noPiece = saved && !saved.cur && (saved.clearing || saved.over);
    if (noPiece) saved.cur = {k:0,r:0,x:3,y:-1};
    if (saved) saved.paused = false;
    game = null;
    game = blockGame({best, saved, on:onEvent});
    if (noPiece) game.s.cur = null;
    clock = 0; nextWrite = 0; pose = settling = burn = hand = null;
    flights = []; pressingDown = dropped = false; record = !!saved?.record;
    overAt = game.s.over ? -time.end : null;
    if (game.s.clearing) startBurn(game.s.clearing.rows, game.s.clearing.left-time.burn);
    motion(false,true);
    dirty = modified = true;
    last = performance.now();
    if (paused && !game.s.over) game.pause(true);
    notify('init',{record});
    if (game.s.over) notify('over',{record,score:game.s.score,best:game.s.best,restored:true});
    write(true);
  }

  // Static grid, reusable tiny light textures and a desaturated set for the
  // finishing wave. No per-frame blurs or CSS filters on the playing field.
  function resize() {
    if (disposed) return;
    const size = canvas.clientWidth || canvas.offsetWidth;
    if (!size) return;
    const pixels = Math.round(size * Math.min(window.devicePixelRatio || 1, 2.5));
    if (cell === size/10 && canvas.width === pixels) return;
    cell = size/10; ratio = pixels/size;
    canvas.width = base.width = pixels;
    canvas.height = base.height = pixels*2;
    halos.clear(); gray.clear();
    ctx.setTransform(ratio,0,0,ratio,0,0);
    const b = base.getContext('2d');
    b.strokeStyle = 'rgba(177,223,255,.073)';
    b.lineWidth = Math.max(1,Math.floor(ratio*.8));
    b.beginPath();
    for (let i=1;i<20;i++) {
      const z = Math.floor(pixels*i/10)+(b.lineWidth%2)/2;
      b.moveTo(0,z); b.lineTo(pixels,z);
      if (i<10) { b.moveTo(z,0); b.lineTo(z,pixels*2); }
    }
    b.stroke(); dirty = true;
    if (game) paint();
  }
  function halo(x,y,index,w=2.35,h=w,alpha=.45) {
    if (!halos.has(index)) {
      const el=document.createElement('canvas');
      el.width=el.height=96;
      const b=el.getContext('2d'), grad=b.createRadialGradient(48,48,0,48,48,48);
      grad.addColorStop(0,BLOCKS[index][1]);
      grad.addColorStop(.39,BLOCKS[index][1]+'82');
      grad.addColorStop(1,BLOCKS[index][1]+'00');
      b.fillStyle=grad; b.fillRect(0,0,96,96);
      halos.set(index,el);
    }
    ctx.globalAlpha=clamp(alpha);
    ctx.drawImage(halos.get(index), (x-w/2)*cell,(y-h/2)*cell,w*cell,h*cell);
    ctx.globalAlpha=1;
  }
  function ash(x,y,k,alpha) {
    if (!gray.has(k)) {
      const el=document.createElement('canvas');
      el.width=el.height=Math.ceil(ratio*cell);
      const b=el.getContext('2d'), r=el.width/cell;
      b.scale(r,r);
      drawGem(b,0,0,cell,k);
      const px = b.getImageData(0,0,el.width,el.height);
      for (let i=0;i<px.data.length;i+=4) {
        const light = .28*px.data[i]+.54*px.data[i+1]+.18*px.data[i+2];
        px.data[i]=light*.83; px.data[i+1]=light*.88; px.data[i+2]=light*.96;
      }
      b.putImageData(px,0,0);
      gray.set(k,el);
    }
    ctx.globalAlpha=alpha;
    ctx.drawImage(gray.get(k),x*cell,y*cell,cell,cell);
    ctx.globalAlpha=1;
  }
  function flash(x,y,alpha,scale=1) {
    const w=cell*scale*.91;
    ctx.fillStyle='rgba(242,255,255,'+clamp(alpha)+')';
    ctx.beginPath();
    ctx.roundRect((x+.5)*cell-w/2,(y+.5)*cell-w/2,w,w,w*.2);
    ctx.fill();
  }
  function sprite(p) {
    const model = game.shape(p.k,p.r), color = p.k+1;
    const pivot = model.length/2;
    ctx.save();
    ctx.translate((p.x+pivot)*cell, (p.y+pivot)*cell);
    if (p.angle) ctx.rotate(p.angle);
    ctx.translate(-pivot*cell,-pivot*cell);
    for (let pass=0;pass<2;pass++) for (let y=0;y<model.length;y++) {
      for (let x=0;x<model[y].length;x++) if (model[y][x]) {
        if (!pass) halo(x+.5,y+.5,color,2.6,2.6,.47);
        else drawGem(ctx,x*cell,y*cell,cell,color);
      }
    }
    ctx.restore();
  }
  function ghost(p) {
    const at=game.ghost();
    if (at === p.y || at === null) return;
    const tint=BLOCKS[p.k+1][0], model=game.shape(p.k,p.r);
    ctx.lineWidth=Math.max(1,cell*.046); ctx.lineJoin='round'; ctx.lineCap='round';
    ctx.strokeStyle=tint+'bf';
    ctx.fillStyle=tint+'20';
    ctx.beginPath();
    for (let y=0;y<model.length;y++) for (let x=0;x<model[y].length;x++) if (model[y][x]) {
      const l=(x+p.x)*cell, t=(y+at)*cell, r=l+cell,b=t+cell,m=ctx.lineWidth*.85;
      ctx.fillRect(l+.5,t+.5,cell-1,cell-1);
      if (!model[y][x-1]) {ctx.moveTo(l+m,t+m);ctx.lineTo(l+m,b-m);}
      if (!model[y][x+1]) {ctx.moveTo(r-m,t+m);ctx.lineTo(r-m,b-m);}
      if (!model[y-1]?.[x]) {ctx.moveTo(l+m,t+m);ctx.lineTo(r-m,t+m);}
      if (!model[y+1]?.[x]) {ctx.moveTo(l+m,b-m);ctx.lineTo(r-m,b-m);}
    }
    ctx.stroke();
  }
  function flight(f) {
    const t=clamp((clock-f.at)/f.fall), ease=t*(2-t), k=f.piece.k+1;
    const p={...f.piece, x:f.from.x+(f.piece.x-f.from.x)*ease,
      y:f.from.y+(f.piece.y-f.from.y)*ease, angle:f.from.angle*(1-ease)};
    for (const [x,y] of f.cells) {
      const yNow=y+p.y-f.piece.y;
      const d=Math.min(4,Math.max(0,p.y-f.from.y));
      if (d) halo(x+.5,yNow+.2-d*.32,k,1.4,d+.6,.75*(1-t));
    }
    sprite(p);
  }
  function flare() {
    if (!burn || reduce) return;
    const t = clamp((clock-burn.at)/time.burn), big=burn.rows.length===4;
    const brightness=Math.sin(Math.PI*clamp((t-.19)*1.25));
    ctx.save();
    ctx.globalCompositeOperation='lighter';
    for (const y of burn.rows) {
      halo(5,y+.5,1,1+12*t,1+1.6*brightness,brightness*(big ? .78 : .36));
      for (const side of [-1,1]) {
        const x=5+side*clamp((t-.22)/.68)*4.9;
        halo(x,y+.5,1,3.7,1.16,brightness*.7);
      }
    }
    if (big && brightness>0) {
      const x=5+(t-.5)*1.1, y=burn.rows[0]+2-(t-.42)*7;
      halo(x,y,1,17,2.7,brightness);
      halo(x,y,1,14,.57,brightness);
      ctx.fillStyle='rgba(199,255,255,'+brightness*.74+')';
      ctx.fillRect(0,(y-.04)*cell,cell*10,.08*cell);
    }
    for (const sp of burn.sparks) {
      const j=clamp((t-.2-.055*Math.abs(sp.x-5))/.52);
      if (!j || j>=1) continue;
      ctx.save();
      ctx.translate((sp.x+sp.dx*j)*cell,(sp.y+sp.dy*j+1.25*j*j)*cell);
      ctx.rotate(sp.a+j*2.3);
      const r=cell*(.05+.08*sp.a)*(1-j*.63);
      ctx.globalAlpha=Math.sin(j*Math.PI);
      ctx.fillStyle=sp.color;
      ctx.fillRect(-r,-r*.47,r*2,r*.94);
      ctx.restore();
    }
    ctx.restore();
  }
  function paint() {
    if (!cell || disposed) return;
    const s=game.s;
    const tBurn=burn ? (clock-burn.at)/time.burn : 0;
    const settle=settling ? clamp((clock-settling.at)/time.settle) : 1;
    const lift=settle>=1 ? 0 : Math.exp(-7*settle)*(Math.cos(4.34*settle)+1.613*Math.sin(4.34*settle));
    const end=overAt===null ? 0 : clamp((clock-overAt)/time.end);
    ctx.clearRect(0,0,cell*10,cell*20);
    ctx.drawImage(base,0,0,cell*10,cell*20);
    const inAir=flights.filter(f=>clock-f.at < f.fall);
    for (let y=0;y<20;y++) {
      const row=s.grid[y], burning=burn?.rows.includes(y);
      const y0=settling ? y-lift*settling.offsets[y] : y;
      const fade=clamp(end*22-(19-y));
      for (let x=0;x<10;x++) {
        const k=row[x];
        if (!k || inAir.some(f=>f.cells.some(c=>c[0]===x && c[1]===y))) continue;
        if (burning) {
          if (reduce) {
            const alpha=1-clamp((clock-burn.at)/time.fade);
            if (alpha) drawGem(ctx,x*cell,y0*cell,cell,k,alpha);
            continue;
          }
          const t=clamp((tBurn-.24-Math.abs(x-4.5)*.076)/.41);
          if (t>=1) continue;
          const scale=1-t**2;
          ctx.save();
          ctx.translate((x+.5)*cell,(y0+.5)*cell);
          ctx.scale(scale,scale);
          drawGem(ctx,-cell/2,-cell/2,cell,k);
          flash(-.5,-.5,Math.sin(t*Math.PI)*.94);
          ctx.restore();
        } else {
          if (fade<1) drawGem(ctx,x*cell,y0*cell,cell,k);
          if (fade>0) ash(x,y0,k,fade);
        }
      }
    }
    for (const f of flights) {
      const t=(clock-f.at-f.fall)/time.lock;
      if (t<0) flight(f);
      else if (t<1) for (const [x,y] of f.cells) {
        if (!burn?.rows.includes(y)) flash(x,y,.53*Math.sin(Math.PI*t));
      }
    }
    flare();
    if (s.cur) {
      ghost(s.cur);
      sprite({...s.cur,...visual()});
    }
    dirty=false;
  }

  function cancel() {
    if (wake) clearTimeout(wake);
    if (raf) cancelAnimationFrame(raf);
    wake = raf = 0;
  }
  function animating() {
    return burn || settling || flights.length || pose && clock-pose.at < time.shift ||
      overAt !== null && clock-overAt < time.end;
  }
  function runClock() {
    const now=performance.now(), elapsed=now-last;
    last=now;
    if (!ready || disposed || game.s.paused || elapsed<=0) return;
    if (animating()) dirty=true;
    clock += elapsed;
    if (!game.s.over) game.tick(elapsed);
    if (settling && clock-settling.at>=time.settle) settling=null;
    while (flights.length && clock-flights[0].at>=flights[0].fall+time.lock) flights.shift();
  }
  function request() {
    if (!ready || disposed || game.s.paused || document.hidden) return;
    if (dirty) paint();
    write();
    if (animating()) {
      if (wake) { clearTimeout(wake); wake=0; }
      if (!raf) raf=requestAnimationFrame(frame);
    } else if (!game.s.over && !wake && !raf) {
      // Maintain the game clock without redrawing a still frame.
      wake=setTimeout(frame,24);
    }
  }
  function frame() {
    raf=wake=0;
    runClock();
    request();
  }
  function play(fn) {
    if (disposed || !ready || game.s.paused || game.s.over) return;
    runClock();
    if (game.s.paused || game.s.over) return;
    const result=fn();
    request();
    return result;
  }
  function pause(on=true) {
    if (!ready || disposed || game.s.paused===on || game.s.over) return;
    if (on) runClock(); else last=performance.now();
    game.pause(on);
    if (!on) request();
  }
  function key(name,on) {
    return play(()=>{
      if (name==='down') pressingDown=!!on;
      game.key(name,!!on);
    });
  }
  function restart() {
    if (disposed) return;
    const best=game.s.best;
   
    cancel();
    ready=true;
    init(null,best);
    request();
  }
  function start() {
    if (ready || disposed) return;
    ready=true; last=performance.now(); write(true); request();
  }

  // Convert CSS transforms back to logical points. Lock the axis once.
  // Do not let the last move or release affect the following piece.
  function begin(e) {
    if (hand || !ready || disposed || !game.s.cur || game.s.paused || e.button!==0) return;
    e.preventDefault();
    const r=canvas.getBoundingClientRect();
    hand={id:e.pointerId, start:e.timeStamp, x:e.clientX, y:e.clientY, scale:cell*10/r.width,
      col:0,row:0,axis:null,piece:game.s.cur,samples:[[e.timeStamp,0]]};
    try { canvas.setPointerCapture(e.pointerId); } catch {}
  }
  function drag(e) {
    const h=hand;
    if (!h || e.pointerId!==h.id) return;
    e.preventDefault();
    if (game.s.cur!==h.piece || game.s.paused) { hand=null;return; }
    const dx=(e.clientX-h.x)*h.scale, dy=(e.clientY-h.y)*h.scale;
    if (!h.axis && Math.hypot(dx,dy)>=10) h.axis=Math.abs(dx)>Math.abs(dy)?'x':'y';
    h.samples.push([e.timeStamp,dy]);
    while (h.samples.length>2 && h.samples[1][0]<e.timeStamp-95) h.samples.shift();
    if (!h.axis) return;
    play(()=>{
      if (game.s.cur!==h.piece) return;
      if (h.axis==='x') {
        const target=Math.sign(dx)*Math.min(10,Math.abs(dx)<8 ? 0 : Math.max(1, Math.round(Math.abs(dx)/cell)));
        const dir=Math.sign(target-h.col);
        while (h.col!==target) { h.col+=dir; if (!game.move(dir)) {h.col=target; break;} }
      } else {
        const target=Math.min(20,dy<8 ? 0 : Math.max(1,Math.round(dy/cell)));
        while (h.row<target) { h.row++; if (!game.step()) {h.row=target;break;} }
      }
    });
  }
  function release(e) {
    if (!hand || hand.id!==e.pointerId) return;
    drag(e);
    const h=hand; hand=null;
    if (!h || h.piece!==game.s.cur) return;
    const dy=(e.clientY-h.y)*h.scale, [at,y]=h.samples[0];
    const v=(dy-y)/Math.max(8,e.timeStamp-at);
    if (!h.axis && e.timeStamp-h.start<400) play(()=>game.turn());
    else if (h.axis==='y' && dy>=Math.max(.85*cell,18) && v>.8) play(()=>game.hard());
  }
  function abort(e) { if (hand?.id===e.pointerId) hand=null; }
  function background() { pause(true);write(true); }
  function visibility() { if (document.hidden) background(); else request(); }
  const bindings=[
    [canvas,'pointerdown',begin],[canvas,'pointermove',drag],[canvas,'pointerup',release],
    [canvas,'pointercancel',abort],[canvas,'lostpointercapture',abort],
    [window,'pagehide',background],[document,'visibilitychange',visibility],
    [window,'resize',resize]
  ];
  const prevTouch=canvas.style.touchAction;
  canvas.style.touchAction='none';
  for (const [el,type,fn] of bindings) el.addEventListener(type,fn);
  const observer=typeof ResizeObserver!=='undefined' ? new ResizeObserver(resize) : null;
  observer?.observe(canvas);
  function destroy() {
    if (disposed) return;
    write(true);
    disposed=true; hand=null; cancel();
    observer?.disconnect();
    for (const [el,type,fn] of bindings) el.removeEventListener(type,fn);
    canvas.style.touchAction=prevTouch;
    halos.clear();gray.clear();
  }
  const snapshot = valid(opts.saved) ? opts.saved : null;
  const best = Number.isSafeInteger(opts.best) && opts.best>0 ? opts.best : 0;
  resize();
  init(snapshot,best,!!snapshot && (!opts.reflow || !!snapshot.paused));
  if (dirty) paint();
  request();
  return {get s(){return game.s;}, key, pause, destroy, start, save, resize, restart,
    turn:()=>play(()=>game.turn()), move:dx=>play(()=>game.move(dx)),
    hard:()=>play(()=>game.hard()), step:()=>play(()=>game.step())};
}

const icons={
 power:'M12 2.6v9.2M5.85 6.65a8.6 8.6 0 1 0 12.3 0',
 warning:'M10.25 4.35c.78-1.42 2.72-1.42 3.5 0l8.04 14.03c.72 1.28-.16 2.82-1.74 2.82H3.95c-1.58 0-2.46-1.54-1.74-2.82ZM12 9v5.1m0 3.43v.06',
 eyeOff:'M2.8 2.8 21.2 21.2M6.3 6.3A14 14 0 0 0 2 12c2 4.1 5.9 6.8 10 6.8 1.7 0 3.2-.4 4.6-1.1M9.8 5.4 12 5.2c4.1 0 8 2.7 10 6.8a15 15 0 0 1-2.1 3.1M9 10a3.5 3.5 0 0 0 4.9 4.9',
 left:'M20 12H4m7-7-7 7 7 7',right:'M4 12h16m-7-7 7 7-7 7',down:'M12 3v17M5 13l7 7 7-7',turn:'M20 10a8 8 0 1 0-.7 6M20 4v6h-6',
 pause:'M9 6v12m6-12v12',x:'M6 6l12 12M6 18 18 6',

}
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[k]}"/></svg>`
const locate=(el,x,y,w,h)=>{Object.assign(el.style,{left:x+'px',top:y+'px',width:w+'px',height:h+'px'});return el}
const num=n=>String(n).replace(/\B(?=(\d{3})+(?!\d))/g,'\u00a0')
function haptic(h){
 const api=window.Telegram?.WebApp?.HapticFeedback
 try{if(h==='tick')api?.selectionChanged();else if(h==='done')api?.notificationOccurred('success');else api?.impactOccurred(h)}catch{}
}
function makeSlide(el,title,o){
 el.classList.add('tt-slide')
 el.innerHTML=`<i class="tt-progress"></i><span>${title}</span><i class="tt-knob">${icon('power')}</i>`
 el.tabIndex=0;el.role='slider';el.setAttribute('aria-label',title);el.setAttribute('aria-valuemin',0);el.setAttribute('aria-valuemax',100)
 const [fill,label,handle]=el.children
 let p=0,track=null,raf=0,lock=false,zone=0
 const width=el.clientWidth, height=el.clientHeight, travel=width-height
 let returning=[]
 function paint(n,tap=false){
  p=clamp(n)
  const z=Math.floor(p*12)
  if(tap&&z!==zone)haptic('tick')
  if(tap&&p>=.85&&el.dataset.done!=='1')haptic('light')
  el.dataset.done=p>=.85?'1':'0';zone=z
  const off=p*travel
  handle.style.transform=`translate3d(${off}px,0,0)`
  fill.style.transform=`translate3d(${off-travel}px,0,0)`
  {
   fill.style.opacity=clamp(p*6)
   if(!o.reduce){
    handle.style.setProperty('--specular',(26+48*p)+'%')
    el.style.setProperty('--rim-x',(off+height/2)+'px')
   }
   label.style.opacity=clamp(1-p*2.15)
   if(!o.reduce)label.style.filter=p>0&&p<.47?'blur('+p*4+'px)':'none'
  }
  el.setAttribute('aria-valuenow',Math.round(p*100))
  el.dataset.moved=p>0?'1':'0'
 }
 function settle(end,v=0,invoke=false){
  cancelAnimationFrame(raf)
  returning=[]
  lock=invoke
  const from=p,t=performance.now(),delta=end-from
  const duration=o.reduce?100:end?Math.min(140,72+Math.abs(delta)*440):240
  const slope=o.reduce||!delta?0:clamp(v*duration/delta,0,3)
  if(!end)returning.push({time:t,p})
  function tween(now){
   const k=clamp((now-t)/(duration*o.slow)),a=1-k
   // Bounded velocity at release, zero velocity at the stop.
   const fraction=o.reduce?k:1-a*a*a*(1+(3-slope)*k)
   paint(k===1?end:from+delta*fraction)
   if(!end){
    returning.push({time:performance.now(),p})
    if(returning.length>16)returning.shift()
   }
   if(k<1)raf=requestAnimationFrame(tween)
   else if(invoke)o.commit()
  }
  if(Math.abs(delta)<.0001){paint(end);if(invoke)o.commit();return}
  raf=requestAnimationFrame(tween)
 }
 el.onpointerdown=e=>{
  if(lock||track||e.button!==0)return
  const b=handle.getBoundingClientRect()
  const dx=el.getBoundingClientRect().width*travel/width
  if(e.clientX<b.left-10||e.clientX>b.right+10){
   // During a fast return, input can arrive a frame after the finger hit the knob.
   const now=performance.now(),t=Math.abs(now-e.timeStamp)<120?e.timeStamp:now
   const frame=returning.slice().reverse().find(f=>f.time<=t+1&&t-f.time<=70)
   if(!frame||Math.abs(e.clientX-(b.left+b.width/2+(frame.p-p)*dx))>b.width/2+10)return
   paint(frame.p)
  }
  returning=[]
  e.preventDefault();cancelAnimationFrame(raf);el.setPointerCapture(e.pointerId)
  el.classList.add('tt-tracking')
  track={id:e.pointerId,x:e.clientX,p,t:e.timeStamp,l:e.clientX,v:0,dx}
 }
 el.onpointermove=e=>{
  const t=track;if(!t||e.pointerId!==t.id)return
  const dt=e.timeStamp-t.t
  if(dt>1&&e.clientX!==t.l){t.v=(e.clientX-t.l)/t.dx/dt;t.t=e.timeStamp;t.l=e.clientX}
  paint(t.p+(e.clientX-t.x)/t.dx,true)
 }
 function release(e,abort){
  if(!track||track.id!==e.pointerId)return
  const t=track;track=null
  el.classList.remove('tt-tracking')
  const speed=e.timeStamp-t.t<72?t.v:0
  const done=!abort&&p>=.85
  if(!done&&p>.1)haptic('light')
  if(done)o.confirm?.()
  settle(+done,speed,done)
 }
 el.onpointerup=e=>{el.onpointermove(e);release(e,false)}
 el.onpointercancel=el.onlostpointercapture=e=>release(e,true)
 el.onkeydown=e=>{
  if(lock||track||!['ArrowRight','ArrowLeft','Enter','Home','Escape'].includes(e.key))return
  e.preventDefault();cancelAnimationFrame(raf)
  if(e.key==='ArrowRight'||e.key==='ArrowLeft')paint(p+(e.key==='ArrowRight'?.1:-.1),true)
  else if(e.key==='Enter'&&p>=.85){o.confirm?.();settle(1,0,true)}
  else settle(0)
 }
 paint(0)
 return {destroy(){
  lock=true;track=null;cancelAnimationFrame(raf)
  el.onpointerdown=el.onpointermove=el.onpointerup=el.onpointercancel=el.onlostpointercapture=el.onkeydown=null
 }}
}

function createEntry(host,{role,slow,reduce,close,confirm},start){
 const star=role==='star',oper=role==='oper',w=host.clientWidth,h=host.clientHeight
 const title=star?'Скрытый режим':oper?'Скрыть приложение':'Экстренная ситуация'
 const copy=star?'Панель станет игрой. Никто ничего не узнает — сообщений не будет.<br>Вернуться — <strong>долгим нажатием на&nbsp;название игры</strong>.'
  :oper?'Панель спрячется под игру. Заказы ваших районов пока уйдут ближайшему оператору, владелец увидит, что вы отошли.'
  :'Приложение скроется,<br>старший и оператор узнают сразу.'
 const layer=document.createElement('section')
 layer.className='tt-entry'
 layer.dataset.role=role
 layer.innerHTML=`<div class="tt-notice"><i>${icon(star?'eyeOff':'warning')}</i><h2>${title}</h2><p>${copy}</p></div>
 <div class="tt-launch"></div>
 <button type="button" class="tt-quit"><i>${icon('x')}</i>Отмена</button>`
 host.append(layer)
 const [notice,rail,quit]=layer.children
 const y=w===375?314:w>=800?Math.round(h/3+93):464
 const headY=w===375?82:w>=800?62:162,railY=y+(star?28:oper?14:0)
 notice.style.top=headY+'px'
 layer.style.setProperty('--head-y',(headY+31)+'px')
 layer.style.setProperty('--rail-y',(railY+34)+'px')
 locate(rail,(w-330)/2,railY,330,68)
 let closed=false
 const slide=makeSlide(rail,'сдвиньте, чтобы скрыть',{
  slow,reduce,
  confirm(){quit.disabled=true;rail.inert=true;confirm?.()},
  commit(){
   if(closed)return
   closed=true
   slide.destroy()
   layer.inert=true
   start()
   const exit=layer.animate([{opacity:1},{opacity:0}],{duration:(reduce?100:185)*slow,easing:'cubic-bezier(.36,0,.24,1)',fill:'forwards'})
   exit.onfinish=()=>layer.remove()
  }
 })
 if(!reduce){
  const show=(node,duration,delay,from)=>node.animate(
   [{opacity:0,transform:from},{opacity:1,transform:'none'}],
   {duration:duration*slow,delay:delay*slow,fill:'backwards',easing:'cubic-bezier(.2,.8,.24,1)'})
  show(notice,235,0,'translateY(5px)')
  show(rail,245,20,'translateY(3px)')
  show(quit,200,45,'translateY(5px)')
 }
 quit.onclick=()=>{
  if(closed||quit.disabled)return
  closed=true;slide.destroy();layer.inert=true
  for(const node of layer.children){
   const fade=node.animate([{opacity:getComputedStyle(node).opacity},{opacity:0}],{duration:(reduce?90:155)*slow,fill:'forwards',easing:'ease-out'})
   if(node===quit)fade.onfinish=()=>{if(layer.isConnected)close()}
  }
 }
 return {destroy(){closed=true;slide.destroy();layer.remove()}}
}

function createGame(host,o){
 const {role,state,reduce,slow}=o,g=GAMES[role],w=host.clientWidth,h=host.clientHeight,wide=w>h,tab=w>=800,small=w===375
 const opening=state==='entry',ids=['left','turn','right','down']
 const [a,b,c,mute]=({drive:['#105781','#156C9F','#01818F','#1B5468'],oper:['#3F3689','#903690','#5050B2','#55327b'],star:['#573575','#AE286B','#3559A2','#703375']})[role]
 host.innerHTML=`<div class="tt-game" data-world="${role}" style="--rim:${g.rim};--shine:${g.light};--key:${a};--secondary:${b};--third:${c};--dim:${mute}">
 <canvas class="tt-sky"></canvas><div class="tt-playfield">
 ${['score','best','level','rows'].map(k=>`<div class="tt-stat"><small>${WORDS[k]}</small><b>0</b></div>`).join('')}
 <canvas class="tt-next"></canvas>
 <button class="tt-pause" aria-label="Пауза">${icon('pause')}</button>
 <div class="tt-field"><canvas class="tt-grid" aria-label="Игровое поле"></canvas><div class="tt-stop" hidden></div></div>
 ${ids.map((k,i)=>`<button class="tt-key" data-key="${k}" aria-label="${['Влево','Поворот','Вправо','Вниз'][i]}">${icon(k)}</button>`).join('')}</div>
 <div class="tt-scenes"></div>
 <button class="tt-mark" aria-label="${g.title.join(' ')}"><canvas class="tt-logo"></canvas><canvas class="tt-logo"></canvas><span class="tt-jewel"></span></button>
 </div>`
 const $=s=>host.querySelector('.tt-'+s),all=s=>[...host.querySelectorAll('.tt-'+s)]
 const sky=$('sky'),scenes=$('scenes'),pit=$('field'),mark=$('mark'),jewel=$('jewel'),stats=all('stat'),next=$('next'),stop=$('stop'),keys=all('key'),pause=$('pause'),play=$('playfield'),game=$('game')
 const cell=wide?40:tab?53:small?23:30
 let live=!opening,board,entry,finishTimer,countFrame,hold1,hold2,heldId=null,disposed=false
 const mcx=wide?252:w/2,mcy=wide?168:tab?78:small?92:132
 const logoW=wide?343:tab?357:small?212:230, hitW=Math.max(240,logoW+10)
 locate(mark,mcx-hitW/2,mcy-26,hitW,52)
 const sources=[word(role,0),word(role,1)],factor=(logoW-16)/(sources[0].width+sources[1].width)
 const ratio=Math.min(2,devicePixelRatio||1)
 let left=(hitW-logoW)/2
 all('logo').forEach((img,i)=>{
  const src=sources[i],width=src.width*factor,height=src.height*factor
  img.width=Math.ceil(width*ratio);img.height=Math.ceil(height*ratio)
  const cx=img.getContext('2d');cx.imageSmoothingQuality='high'
  cx.drawImage(src,0,0,img.width,img.height)
  locate(img,left,26-height/2,width,height)
  left+=width
  if(i===0){locate(jewel,left+4.5,22.5,7,7);left+=16}
 })
 function background(){
  const ratio=tab?1.25:2;sky.width=w*ratio;sky.height=h*ratio
  const cx=sky.getContext('2d');cx.scale(ratio,ratio);cosmic(cx,w,h,role)
  const figs=wide?[[1,.12,.18,44,-.3],[4,.39,.19,48,.38],[5,.09,.81,51,.28],[7,.41,.82,42,-.5],[3,.73,.23,58,.37],[2,.87,.5,45,-.35],[6,.61,.55,39,.5]]:
  [[1,.20,.18,22,-.55],[4,.78,.184,26,.4],[5,.112,.535,25,-.22],[7,.836,.525,27,.29],[2,.61,.584,22,-.3],[3,.27,.612,18,.31],[6,.837,.87,22,-.4]]
  figs.forEach(([k,x,y,size,r],i)=>{
   let unit=size*(tab&&!wide?1.66:small?.78:1)
   const tile=surface(Math.ceil(6*unit*ratio),Math.ceil(6*unit*ratio))
   tile.style.cssText='position:absolute;pointer-events:none;opacity:.08;transform:translateX('+((x>.5?1:-1)*(wide?85:58))+'px)'
   locate(tile,x*w-unit*3,y*h-unit*3,6*unit,6*unit);scenes.append(tile)
   const ctx=tile.getContext('2d');ctx.scale(ratio,ratio)
   piece(ctx,k,3*unit,3*unit,unit,r,1,[0,0,1,0,1,0,1][i])
  })
 }
 background()
 host.querySelector('.tt-game').insertBefore(scenes,play)
 locate(pit,(w-cell*10)/2,wide?60:tab?184:small?116:230,cell*10,cell*20)
 locate(pause,wide?w-119:tab?49:small?12:16,wide?91:tab?59:small?70:110,tab?62:44,tab?62:44)
 if(wide){
  stats.forEach((el,i)=>{locate(el,i<2?69:69+((i-2)*182),[248,377,500,500][i],i<2?360:170,104)
   el.querySelector('small').style.fontSize='20px';el.lastChild.style.fontSize=(i===0?54:34)+'px'})
  locate(next,1044,233,166,166)
 }else if(small){
  stats.forEach((el,i)=>{locate(el,i>1?304:1,174+((i%2)*74)+(i>1?77:0),70,50)
    el.firstChild.style.fontSize='11px';el.lastChild.style.fontSize=(i?16:18)+'px'})
  locate(next,310,158,52,52)
 }else{
  const positions=tab?[76,263,427,557]:[12,119,215,293],widths=tab?[175,156,115,108]:[105,95,73,66]
  stats.forEach((el,i)=>{
   locate(el,positions[i],tab?115:161,widths[i],54)
   if(tab){el.firstChild.style.fontSize='14px';el.lastChild.style.fontSize=(i?23:29)+'px'}
  })
  locate(next,tab?699:363,tab?105:160,tab?66:56,tab?66:56)
 }
 if(!wide&&tab){pause.style.top='49px'}
 const keyW=tab?104:small?80:96,keyGap=tab?24:9
 keys.forEach((el,i)=>{
  const k=wide?[0,2,1,3][i]:i
  locate(el,wide?[46,174,w-278,w-150][k]:(w-keyW*4-keyGap*3)/2+(keyW+keyGap)*i,wide?724:tab?1277:small?586:842,keyW,tab?104:small?64:72)
 })
 function drawNext(n){
  if(next.dataset.k===String(n))return
  next.dataset.k=n;const d=next.clientWidth
  next.width=next.height=d*2;const cx=next.getContext('2d');cx.scale(2,2);piece(cx,n+1,d/2,d/2,d/(n===0?5:4.2),0,1,0,false)
 }
 function setScore(el,v){el.textContent=num(v)
  if(small)el.style.fontSize=(v>999999?12:v>9999?14:17)+'px'
  else if(!tab&&v>=100000)el.style.fontSize='17px'
 }
 function update(s,event,d){
  const score=stats[0].lastChild,level=stats[2].lastChild
  if(event==='clear'&&!reduce){
   const base=s.score-d.add,t=performance.now();cancelAnimationFrame(countFrame)
   const run=now=>{const f=clamp((now-t)/(250*slow));setScore(score,Math.round(base+d.add*(1-(1-f)**3)));if(f<1)countFrame=requestAnimationFrame(run)}
   countFrame=requestAnimationFrame(run)
  }else if(event==='init'||reduce||event==='pause'||event==='over'){cancelAnimationFrame(countFrame);setScore(score,s.score)}
  setScore(stats[1].lastChild,s.best);level.textContent=s.level;stats[3].lastChild.textContent=s.lines;drawNext(s.next)
  if(event==='level'&&!reduce)level.animate([{transform:'scale(1)'},{transform:'scale(1.15)'},{transform:'scale(1)'}],{duration:480*slow})
  sky.style.filter=s.level>1?`hue-rotate(${(s.level-1)%6*6}deg)`:'none'
  if(event==='over'){
   pause.disabled=true
   finishTimer=setTimeout(()=>{
    if(disposed||!s.over)return
    stop.innerHTML=`<h2>${WORDS.over}</h2><b>${num(s.score)}</b><div>${d.record?WORDS.record:WORDS.best+' '+num(s.best)}</div><button type="button">${WORDS.replay}</button>`
    stop.hidden=false;stop.querySelector('button').onclick=()=>board.restart()
    if(!reduce){
     stop.animate([{opacity:0},{opacity:1}],{duration:200*slow})
     if(d.record)stop.querySelector('b').animate([{textShadow:'none'},{textShadow:'0 0 18px '+g.rim},{textShadow:'none'}],{duration:600*slow})
    }
   },reduce||d.restored?0:500*slow)
  }else if(event==='pause'||event==='init'){
   pause.disabled=!!s.paused;stop.hidden=!s.paused
   if(s.paused){
    stop.innerHTML=`<h2>${WORDS.pause}</h2><button type="button">${WORDS.resume}</button><button type="button">${WORDS.again}</button>`
    stop.firstElementChild.nextElementSibling.onclick=()=>board.pause(false);stop.lastElementChild.onclick=()=>board.restart()
    stop.animate([{opacity:0},{opacity:1}],{duration:160*slow})
   }
  }
 }
 for(const button of game.querySelectorAll('button'))button.type='button'
 board=createBoard($('grid'),{role,slow,reduce,wait:opening,saved:o.saved,best:o.best,reflow:o.reflow,onSave:o.onSave,update,haptic})
 pause.onclick=()=>board.pause(!board.s.paused)
 const active=new Map(),keyboard=new Set()
 function key(name,on){
  if(!live||board.s.over||board.s.paused)return
  keys[ids.indexOf(name)].classList.toggle('tt-pressed',on)
  board.key(name,on)
 }
 keys.forEach((el,i)=>{
  el.onpointerdown=e=>{if(e.button||!live)return;e.preventDefault();active.set(e.pointerId,i);el.setPointerCapture(e.pointerId);key(ids[i],true)}
  el.onlostpointercapture=el.onpointerup=el.onpointercancel=e=>{if(active.delete(e.pointerId)){el.classList.remove('tt-pressed');key(ids[i],false)}}
 })
 function onKey(e){
  if(e.defaultPrevented||!live||e.ctrlKey||e.metaKey||e.altKey||e.target.closest('select,input,textarea'))return
  const name=({ArrowLeft:'left',ArrowRight:'right',ArrowDown:'down',ArrowUp:'turn',KeyA:'left',KeyD:'right',KeyW:'turn',KeyS:'down'})[e.code]
  if(e.code==='Space'&&e.target.closest('button'))return
  if(!name&&!['Space','KeyP'].includes(e.code))return
  e.preventDefault()
  if(e.repeat)return
  if(e.type==='keydown'){
   if(name){keyboard.add(name);key(name,true)}
   else if(e.code==='KeyP')board.pause(!board.s.paused)
   else if(!board.s.paused&&!board.s.over)board.hard()
  }else if(name&&keyboard.delete(name))key(name,false)
 }
 function blur(){
  cancelHold()
  if(keyboard.size||active.size){board.pause(true);keyboard.clear();active.clear();keys.forEach(k=>k.classList.remove('tt-pressed'))}
 }
 function onVisibility(){if(document.hidden)blur()}
 document.addEventListener('visibilitychange',onVisibility)
 window.addEventListener('keydown',onKey);window.addEventListener('keyup',onKey);window.addEventListener('blur',blur)
 function glow(on){jewel.classList.toggle('tt-on',!!on&&role==='drive')}
 glow(o.lit)
 function cancelHold(){clearTimeout(hold1);clearTimeout(hold2);mark.classList.remove('tt-held');heldId=null}
 mark.onpointerdown=e=>{
  if(!live||e.button||heldId!=null||!o.canHold())return
  e.preventDefault();heldId=e.pointerId;mark.setPointerCapture(e.pointerId);mark.classList.add('tt-held')
  hold1=setTimeout(()=>{if(o.canHold())haptic('light')},900)
  hold2=setTimeout(()=>{cancelHold();if(o.canHold()){haptic('done');o.hold()}},1800)
 }
 mark.onpointermove=e=>{if(heldId!==e.pointerId)return;const r=mark.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)cancelHold()}
 mark.onpointerup=mark.onpointercancel=mark.onlostpointercapture=e=>{if(e.pointerId===heldId)cancelHold()}
 if(opening){
  game.inert=true
  game.style.visibility='hidden'
  entry=createEntry(host,o,()=>{
   if(disposed)return
   live=true
   game.style.visibility='visible';game.inert=false
   try{board.start()}finally{o.start()}
  })
 }
 return {board,glow,cancelHold,get live(){return live},save(){return live?board.save():null},destroy(){disposed=true;document.removeEventListener('visibilitychange',onVisibility);clearTimeout(finishTimer);cancelHold();cancelAnimationFrame(countFrame);board.destroy();entry?.destroy();window.removeEventListener('keyup',onKey);window.removeEventListener('keydown',onKey);window.removeEventListener('blur',blur)}}
}


const mounts=new WeakSet()
function readState(s){
 if (!s || ['active','canEnter','canHold','requested'].some(k=>typeof s[k]!=='boolean'))
  throw new TypeError('Expected active, canEnter, canHold and requested booleans')
 return {active:s.active,canEnter:s.canEnter,canHold:s.canHold,requested:s.active&&s.requested}
}

function mountPlay(host,options){
 const {role,logo,workRoot,onEnter,onHold,onCancel,onSave,getInsets}=options
 if(!(host instanceof HTMLElement)||mounts.has(host))throw new Error('Provide a dedicated, unmounted host')
 if(!['drive','oper','star'].includes(role))throw new TypeError('Invalid role')
 if(workRoot&&(!(workRoot instanceof HTMLElement)||workRoot.contains(host)||host.contains(workRoot)))
  throw new TypeError('Provide a separate application root')
 let state=readState(options.state)
 const root=document.createElement('div'),frame=document.createElement('div')
 root.tabIndex=-1;root.className='ambar-play';root.hidden=true;frame.className='tt-device'
 root.append(frame);host.append(root);mounts.add(host)
 let phase='idle',api=null,lastLayout='',dead=false,confirmed=false,hits=[],saved=options.saved
 let priorFocus,priorInert
 const reduce=matchMedia('(prefers-reduced-motion: reduce)')
 const lit=()=>role==='drive'&&state.requested
 const mayEnter=()=>!dead&&state.canEnter&&!state.active&&typeof onEnter==='function'
 const mayHold=()=>!dead&&phase==='game'&&state.active&&state.canHold&&!lit()&&typeof onHold==='function'

 function clear(){
  const old=api;api=null
  phase='idle';lastLayout='';confirmed=false;hits=[]
  root.hidden=true
  if(old){saved=old.save()||saved;old.destroy()}
  frame.replaceChildren()
  if(priorInert!==undefined)workRoot.inert=priorInert
  priorInert=undefined
  if(priorFocus?.isConnected)priorFocus.focus({preventScroll:true})
  priorFocus=null
 }
 function resize(){
  if(dead||phase==='idle'||confirmed)return
  const w=root.clientWidth,h=root.clientHeight
  if(!w||!h)return
  const insets=getInsets?.()||{}
  const edge=k=>Number.isFinite(insets[k])?Math.max(0,insets[k]):0
  const left=edge('left'),top=edge('top')
  const width=Math.max(1,w-left-edge('right')),height=Math.max(1,h-top-edge('bottom'))
  // Logical viewport and the occupied vertical band at 1:1.
  const fit=([W,H,y0,y1])=>Math.min(w/W,h/H,width/W,height/(y1-y0))
  const phone=[[375,667,64,650],[440,956,106,922]]
  const size=width>height?[1408,880,44,860]:width>=680?[880,1408,44,1381]:fit(phone[1])*30>fit(phone[0])*23?phone[1]:phone[0]
  const [W,H,y0,y1]=size,z=fit(size)
  const x=left+(width-W*z)/2
  const y=clamp((h-H*z)/2,top-y0*z,top+height-y1*z)
  locate(frame,0,0,W,H)
  frame.style.transform=`translate(${x}px,${y}px) scale(${z})`
  for(const [k,n] of Object.entries({left:-x/z,top:-y/z,width:w/z,height:h/z}))
   frame.style.setProperty('--art-'+k,n+'px')
  const minimal=options.reduce??reduce.matches
  const layout=W+':'+minimal
  if(api&&lastLayout===layout)return
  const reflow=!!api?.live
  if(api){saved=api.save()||saved;api.destroy();api=null}
  lastLayout=layout
  frame.classList.toggle('tt-reduce',minimal)
  api=createGame(frame,{
   role,slow:1,state:phase,reduce:minimal,saved,best:options.best,reflow,onSave,
   lit:lit(),canHold:mayHold,hold:()=>onHold(),
   confirm(){confirmed=true},
   close(){clear();onCancel?.()},
   start(){
    confirmed=false
    phase='game'
    state={...state,active:true,requested:false}
    root.focus({preventScroll:true})
    onEnter()
    if(!dead)resize()
   }
  })
 }
 function show(next){
  clear()
  priorFocus=document.activeElement
  if(workRoot){priorInert=workRoot.inert;workRoot.inert=true}
  phase=next
  root.hidden=false
  root.focus({preventScroll:true})
  resize()
 }
 function openEntry(){
  if(!mayEnter()||phase!=='idle')return false
  show('entry')
  return true
 }
 function tap(){
  if(!mayEnter()||phase!=='idle')return
  const now=performance.now()
  hits=hits.filter(t=>now-t<=1200);hits.push(now)
  if(hits.length===3)openEntry()
 }
 function sync(next){
  if(dead)return
  state=readState(next)
  if(state.active){
   if(phase!=='game')show('game')
   else {api?.glow(lit());if(!mayHold())api?.cancelHold()}
  }else if(phase==='game'||!mayEnter())clear()
 }
 const observer=new ResizeObserver(resize)
 observer.observe(host)
 window.addEventListener('resize',resize)
 reduce.addEventListener('change',resize)
 logo?.addEventListener('click',tap)
 sync(state)
 return {
  openEntry,sync,resize,save:()=>api?.save()??saved??null,
  destroy(){
   if(dead)return
   dead=true
   observer.disconnect()
   logo?.removeEventListener('click',tap)
   window.removeEventListener('resize',resize)
   reduce.removeEventListener('change',resize)
   clear();root.remove();mounts.delete(host)
  }
 }
}

/* ── подключение к страницам ──────────────────────────────────────────────
   Страница кладёт пустой <div id="ambarPlay"> первым в body и сразу зовёт mount: режим уже включён — игра
   встаёт раньше остальной страницы, рабочего экрана не видно ни кадра. Дальше страница говорит, что сейчас
   (sync), и слушает два действия: enter — сдвинули ползунок, hold — подержали название игры. */
const hooks={}
let play=null
function mount(role,active){
 if(play)return
 const host=document.getElementById('ambarPlay'),tg=window.Telegram?.WebApp
 // Партия и рекорд — свои у каждого пользователя и у каждой игры. bf_best — рекорд прежней игры.
 let user=''
 try{user='.'+Number(tg.initDataUnsafe.user.id||0).toString(36)}catch{}
 const key='bf.'+role+user,number=v=>parseFloat(v)||0
 let saved=null,best=0
 try{saved=JSON.parse(localStorage.getItem(key));best=parseInt(localStorage.getItem('bf_best'),10)||0}catch{}
 play=mountPlay(host,{
  role,saved,best:Math.max(best,number(saved?.best)),
  state:{active:!!active,canEnter:false,canHold:false,requested:false},
  getInsets(){
   const s=getComputedStyle(host)
   return{top:number(s.paddingTop),right:number(s.paddingRight),bottom:number(s.paddingBottom),left:number(s.paddingLeft)}
  },
  onSave(board){try{localStorage.setItem(key,JSON.stringify(board))}catch{}},
  onEnter:()=>hooks.enter?.(),onHold:()=>hooks.hold?.()
 })
 // Свои отступы телеграм присылает позже, чем открывает страницу, и окно при этом размера не меняет.
 for(const event of ['viewportChanged','safeAreaChanged','contentSafeAreaChanged','fullscreenChanged'])
  try{tg.onEvent(event,()=>{play.resize();setTimeout(play.resize,120)})}catch{}
}
window.AmbarPlay=Object.freeze({
 mount,
 on:next=>void Object.assign(hooks,next),
 open:()=>!!play&&play.openEntry(),
 sync:state=>play?.sync({active:!!state.active,canEnter:!!state.canEnter,canHold:!!state.canHold,requested:!!state.requested})
})
})();
