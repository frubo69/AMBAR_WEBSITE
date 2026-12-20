// Each block uses an integer grid. No fonts or raster downloads for the game lockup.
export const ambar = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="226 112 328 64" width="164" height="32" role="img" aria-label="AMBAR" fill-rule="evenodd">
  <defs>
    <linearGradient id="dr-brand-lines">
      <stop stop-color="#c9a96e" stop-opacity="0"/>
      <stop offset=".5" stop-color="#c9a96e" stop-opacity=".45"/>
      <stop offset="1" stop-color="#c9a96e" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="dr-brand-gold" gradientUnits="userSpaceOnUse" x1="276" y1="126" x2="487" y2="158">
      <stop stop-color="#ceae72"/>
      <stop offset="1" stop-color="#e6c788"/>
    </linearGradient>
  </defs>
  <path fill="url(#dr-brand-lines)" d="M226 112h328v2H226zM226 174h328v2H226z"/>
  <path fill="url(#dr-brand-gold)" d="
    M276 158v-.7q3-.2 5.1-4.8l10.4-22.3h.8l12 24.1q1.5 2.9 3.5 3v.7h-10.4v-.7q3.1-.1 1.4-3.1l-3.2-6.3h-11l-2 4.5q-1.6 4.7 3.9 4.9v.7z
    M285.1 146.7h10l-5.2-10.2z
    M294.1 126h2.1l16.1 32h-2z
    M323.3 130.5h7.6l10.8 20.1 9.2-20.1h7.2v.7q-4.4.1-4.1 3.9l1.2 18.6q.1 3.5 3.3 3.6v.7h-11.3v-.7q3.3-.1 3.1-3.7l-1-17.2-9.2 21.6h-.6l-11-21.5-.4 15.7q-.1 4.9 3.7 5.1v.7h-9v-.7q4.1-.2 4.1-5.1l.4-17q0-3.5-4-4z
    M375.4 130.5l10.5-.2c5 0 8.8 1.7 8.8 5.9 0 3.2-2.3 5.4-5.7 6.3 5.3.5 8.3 3.5 8.3 7.2 0 5.2-4.3 8.5-10.6 8.5l-11.3-.2v-.7q3.1 0 3.1-3v-20q0-3.1-3.1-3.1z
    M383.4 142.6v-8.9q0-2.3 1.9-2.3c3 0 4.7 1.5 4.7 5.5 0 4.1-1.8 5.7-4.9 5.7z
    M383.4 143.7h2c4.5 0 6.8 2.9 6.8 7.3 0 4.3-1.8 6.1-5.5 6.1-2.6 0-3.3-.9-3.3-3.4z
    M413.2 158v-.7q3-.2 5.1-4.8l10.4-22.3h.8l12 24.1q1.5 2.9 3.5 3v.7h-10.4v-.7q3.1-.1 1.4-3.1l-3.2-6.3h-11l-2 4.5q-1.6 4.7 3.9 4.9v.7z
    M422.3 146.7h10l-5.2-10.2z
    M461 130.5l10.5-.2c6.2 0 9.6 1.9 9.6 6.2 0 3.2-2 5.9-5.3 7.4 6.5 9.3 9.9 13.2 14.3 13.4v.7h-7.4q-2.1 0-10.1-13.1l-3.7.1v9.3q0 3 3.1 3v.7h-11v-.7q3 0 3-3v-20q0-3.1-3-3.1z
    M468.9 143.6v-9.9q0-2.3 2.1-2.3c3.4 0 5.2 1.4 5.2 5.9 0 4.8-1.6 6.4-4.9 6.4z"/>
</svg>`;
const paths={
 cart:'M2 3h3l3 13h11l3-10H6M10 20a1 1 0 1 1-2 0 1 1 0 0 1 2 0m10 0a1 1 0 1 1-2 0 1 1 0 0 1 2 0',
 back:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7', x:'M6 6l12 12M18 6L6 18',
 cup:'M7 4h10v6a5 5 0 0 1-10 0zM7 6H3v1a5 5 0 0 0 5 5m9-6h4v1a5 5 0 0 1-5 5m-4 3v5m-4 0h8',
 gift:'M4 10h16v11H4zM2 6h20v4H2zM12 6v15M12 6C11 1 7 1 6 3S7 6 12 6c1-5 5-5 6-3s-1 3-6 3',
 info:'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 11v5m0-9v.5',
 star:'m12 2 3 6.8 7 .9-5 5 1.2 7L12 18.4 5.8 22 7 14.7l-5-5 7-.9z',
 sound:'M3 9h4l5-4v14l-5-4H3zM15 9a4 4 0 0 1 0 6m3-9a8 8 0 0 1 0 12',
 mute:'M3 9h4l5-4v14l-5-4H3zM16 10l5 5m-5 0 5-5',
 play:'M6 4.5Q6 3 7.3 3.8l13 7.4q1.4.8 0 1.6l-13 7.4Q6 21 6 19.5Z',
 board:'M3 20V10h6v10m0 0V4h6v16m0 0v-7h6v7H3Z',
 pause:'M6 5h3v14H6zm9 0h3v14h-3z', users:'M9 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM2 20v-1q0-4 7-4t7 4v1M16 5q6 3.5 0 7m2 3.5q4 1 4 4',
 clock:'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18M12 7v5l3.5 2',
 pen:'M4 16 16 4q2-2 4 0t0 4L8 20l-5 1zM14 6l4 4',
 arrow:'M4 18 18 4M6 4h12v12',up:'M5 11l7-7 7 7m-7-7v16',
 lock:'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3m-4 5v2',
 check:'m4 12 5 5L20 6', reload:'M4 9a8 8 0 1 1 1 8M4 4v6h6',
 wifi:'m3 3 18 18M2 8q2-2 4-2m4-1q7-1 12 3M6 12q2-2 4-2m5 0q2 0 3 2M9 16q3-2 6 0m-3 3h.1',
 flag:'M5 21V4m0 1q4-3 8-1t7 0v10q-3 2-7 0t-8 1',
 hand:'M8 12V5a2 2 0 1 1 4 0v6-2a2 2 0 0 1 4 0v3a2 2 0 0 1 4 0v4q0 6-6 6h-3q-3 0-5-4l-3-5q-1-3 2-2l3 3z',
 medal:'M12 15a6 6 0 1 0 0-12 6 6 0 0 0 0 12Zm-4-1L6 22l6-3 6 3-2-8',
};
export const icon=(n,size=20)=>`<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="${n==='play'||n==='pause'?'currentColor':'none'}" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${paths[n]}"/></svg>`;
const abc={
 D:[124,126,103,99,99,99,103,126,124],E:[127,127,96,96,126,96,96,127,127],
 L:[96,96,96,96,96,96,96,127,127],I:[63,63,12,12,12,12,12,63,63],
 V:[99,99,99,99,99,54,54,28,8],R:[126,127,99,99,126,124,110,103,99],
 Y:[99,99,99,54,28,28,28,28,28],U:[99,99,99,99,99,99,99,127,62],
 N:[99,99,115,123,127,111,103,99,99]
};
function wordmark(){
 let result='',glint='',x=0;
 for(const k of 'DELIVERY RUN'){
   if(k===' '){x+=4;continue}
   const w=k==='I'?6:7;
   abc[k].forEach((row,y)=>{for(let i=0;i<w;i++)if(row&(1<<(w-1-i))){
      result+='M'+(x+i)+' '+y+'h1v1h-1Z';
      if(!y)glint+='M'+(x+i)+' '+y+'h1v1h-1Z'
   }});
   x+=w+1.45;
 }
 let s='';
 for(const [y,c] of [[2.15,'#412237'],[1.48,'#9e512b'],[.73,'#efad58'],[0,'#ffe6a1']])s+=`<path d="${result}" transform="translate(0 ${y})" fill="${c}"/>`;
 s+=`<path d="${glint}" fill="#fff7d6"/>`;
 return `<svg class="dr-logo" role="img" aria-label="Delivery Run" viewBox="0 0 ${x-1.45} 11.2" xmlns="http://www.w3.org/2000/svg">${s}</svg>`
}
export const logo=wordmark();
export const sparkle=`<svg aria-hidden="true" viewBox="0 0 9 9" width="12" height="12" fill="currentColor"><path d="M4 0h1v2h1v1h1v1h2v1H7v1H6v1H5v2H4V7H3V6H2V5H0V4h2V3h1V2h1Z"/></svg>`;
// Original pixel miniatures. Colors step from edge to highlight, drawn without antialiasing.
function sprite(kind){
 let parts='';
 const r=(x,y,w,h,col)=>{parts+=`<path fill="${col}" d="M${x} ${y}h${w}v${h}h-${w}Z"/>`};
 // Local origin stays anchored on the glass or ribbon. Each spark
 // has its own outward flight, peak brightness, drift and resting phase.
 const ember=(x,y,dx,dy,index,color,dot=false)=>{
   const life=kind===1?1.72+(index%4)*.215:2.45+(index%3)*.38;
   const delay=(index*.735+kind*.271)%life;
   const star=dot?'M-1 -1h2v2h-2Z':'M-.65 -2.4h1.3v1.8h1.25V.6H.65v1.8h-1.3V.6H-1.9V-.6h1.25Z';
   parts+=`<g transform="translate(${x} ${y})"><path class="dr-ember" style="--dx:${dx}px;--dy:${dy}px;--flight:${life.toFixed(2)}s;--delay:-${delay.toFixed(2)}s" fill="${color}" d="${star}"/></g>`
 };
 const ink='#120f22',ivory='#fff2bf',gold='#f4bc54',light='#ffe699',shade='#a25829',dark='#643531';
 if(kind===1){
   // Deep glass, foil collar, shield and hand-set monogram.
   for(const [y,w,h] of [[1,6,3],[4,4,10],[14,6,3],[17,8,1],[18,10,2],[20,14,2],[22,16,2],[24,18,19],[43,16,1]]){
     const x=20-w/2;r(x-1,y-1,w+2,h+2,ink);r(x,y,w,h,'#15392d');r(x+1,y,Math.max(1,w/4|0),h,'#356148');r(20+w/2-3,y,3,h,'#101d24')
   }
   r(12,25,1,16,'#72935e');r(13,23,1,8,'#b6cb7d');r(27,25,1,15,'#35674c');r(12,41,16,1,'#395232');
   for(const [x,y,w,h] of [[17,1,6,3],[18,4,4,9],[17,13,6,2]]){
     r(x,y,w,h,shade);r(x+1,y,w-2,h,gold);r(x+1,y,1,h,ivory)
   }
   r(17,2,6,1,light);r(17,4,6,1,dark);r(18,11,4,1,dark);r(19,15,2,3,light);
   for(const [x,y,w,h,c] of [[14,26,12,10,shade],[15,25,10,12,gold],[16,24,8,14,light],[18,37,4,2,gold],[19,39,2,1,shade],[15,27,10,8,dark],[16,26,8,10,dark],[17,25,6,12,dark],[18,36,4,2,dark],[16,27,8,8,ivory],[17,26,6,10,ivory],[18,35,4,2,light],[18,29,1,5,dark],[19,29,2,1,dark],[21,30,1,3,dark],[19,33,2,1,dark]])r(x,y,w,h,c);
   [[16,18,-12,-10],[23,12,11,-10],[12,37,-9,-14],[29,37,10,-14],[16,9,-9,-6],[27,23,11,-9],[12,28,-10,-7],[24,19,12,-12],[28,42,10,-10]].forEach(([x,y,dx,dy],i)=>ember(x,y,dx,dy,i,i%3?ivory:gold,[2,4,7,8].includes(i)))
 }else if(kind===0){
   for(const dir of [0,1])for(let i=0;i<3;i++){const x=dir?28+i*3:9-i*3;r(x,10+i*2,4,3,gold);r(x,12+i*2,2,7-i*2,shade);r(x,17-i*2,4,2,gold)}
   for(const [x,y,w,h,c] of [[16,25,8,10,shade],[18,24,3,11,light],[12,35,16,3,gold],[10,38,20,6,ink],[11,38,18,4,shade],[14,39,12,2,ivory],[9,7,22,11,gold],[10,18,20,4,gold],[12,22,16,3,gold],[15,25,10,2,gold],[8,6,24,3,ivory],[11,9,3,10,light],[25,9,5,11,shade],[23,20,5,3,shade],[14,13,12,3,shade],[17,11,6,8,shade],[19,10,2,11,dark],[17,13,6,5,dark]])r(x,y,w,h,c);
   ember(10,13,-8,-12,2,gold);ember(29,28,10,-14,4,ivory)
 }else{
   const [p,q,v,hi,lo]=kind===2?['#5368a4','#879dd9','#afc9ff','#e4f5ff','#334577']:['#b0513b','#dc7956','#fca677','#ffe4b1','#703744'];
   r(6,19,28,24,ink);r(7,20,26,22,lo);r(8,21,23,19,p);r(8,24,2,14,q);r(10,38,19,2,q);r(30,22,2,16,lo);
   for(const flip of [false,true]){
     const b=(x,y,w,h,c)=>r(flip?40-x-w:x,y,w,h,c);
     b(8,9,9,3,q);b(7,11,4,6,v);b(9,15,10,3,p);b(15,11,4,5,v);b(11,9,5,2,hi);b(8,12,1,3,hi);
   }
   r(17,13,6,6,hi);r(4,17,32,7,ink);r(5,18,30,5,q);r(5,18,30,1,hi);r(6,19,26,2,v);r(17,18,6,5,hi);r(17,21,6,2,v);r(10,24,21,1,lo);
   for(const [x,y,w,h] of [[17,26,7,2],[15,28,3,3],[22,28,3,4],[20,31,4,2],[18,32,3,3],[18,36,3,2]])r(x,y,w,h,hi);
   ember(9,15,-8,-13,1,v);ember(26,11,10,-11,2,hi);ember(34,28,5,-14,3,hi,true);ember(17,13,-7,-13,4,hi,true)
 }
 return `<svg aria-hidden="true" class="dr-sprite" xmlns="http://www.w3.org/2000/svg" shape-rendering="crispEdges" viewBox="0 0 40 46">${parts}</svg>`
}
export const prizes=[0,1,2,3].map(sprite);
