import { createArt, heroCoin } from './art.mjs';

// All four vehicles always share the same hit zones, jumps and scoring rules.
export const milestones = Object.freeze([0,1000,2000,3000]);
export function stageFor(score) {
  for(let i=milestones.length-1;i>0;i--)if(score>=milestones[i])return i;
  return 0;
}

// Four 600-pixel stretches. No phase reset for the pavement or the skyline.
export const previewSpeed = 600 / 3.2;
export function lobbyScene(s,time,height,reduced) {
  const t=reduced?0:time, d=t*previewSpeed, segment=Math.floor(d/600), phase=d-segment*600;
  const h=Math.ceil(height), scale=Math.min(1.48,h/152), v=segment%milestones.length;
  const x=45+39*scale, g=Math.round(h*.844), apex=Math.min(79,h*.262);
  // Over the obstacle, then a separate hop for the bonus on the stretches that carry one.
  const hop=heroCoin.on(segment)&&Math.abs(phase-heroCoin.at)<heroCoin.half;
  const u=hop?(phase-heroCoin.at)/heroCoin.half:(phase-250)/121;
  const airborne=Math.max(0,1-u*u), reach=hop?heroCoin.height:1;
  Object.assign(s,{time:t,distance:d,height,hero:true,reduced,ground:g,speed:previewSpeed,
    vehicle:v,previousVehicle:segment?(segment-1)%milestones.length:v,upgrade:segment?Math.min(1,phase/(previewSpeed*.58)):1,
    heroLift:airborne*reach*apex,heroTilt:airborne ? u*.205*Math.min(1,airborne*3) : 0,
    heroX:x,heroScale:scale,heroPhase:phase,heroSegment:segment,heroApex:apex});
  return s;
}

// A second instance can power a catalog tile without initializing the
// competition, fetching user records or enabling sound.
export function runBanner(tile,poster,compact=false) {
  const canvas=document.createElement('canvas'), ctx=canvas.getContext('2d');
  canvas.width=780;canvas.height=390;canvas.setAttribute('aria-hidden','true');
  canvas.className='dr-attract';
  const art=createArt(canvas), s={}, media=matchMedia('(prefers-reduced-motion: reduce)');
  let raf=0, last=null, age=0, visible=true, disposed=false;
  function draw(){
    ctx.setTransform(2,0,0,2,0,0);
    lobbyScene(s,age,195,media.matches);
    if(compact)s.heroX=202;
    art.draw(s);
  }
  function frame(now){
    raf=0;
    if(!tile.isConnected){destroy();return}
    if(last===null||now-last>=32){
      if(last!==null)age+=Math.min(.1,(now-last)/1000);
      last=now;draw();
    }
    raf=requestAnimationFrame(frame);
  }
  const slot=compact?tile.closest('#dr-catalog'):null;
  const mask=slot?new MutationObserver(()=>sync()):null;
  mask?.observe(slot,{attributes:true,attributeFilter:['data-dr-paused']});
  function sync(){
    if(raf)cancelAnimationFrame(raf);
    raf=0;last=null;
    if(disposed||document.hidden||!visible||slot?.hasAttribute('data-dr-paused'))return;
    draw();if(!media.matches)raf=requestAnimationFrame(frame);
  }
  const observer=globalThis.IntersectionObserver?new IntersectionObserver(entries=>{
    visible=entries[0].isIntersecting&&entries[0].intersectionRatio>0;sync();
  },{threshold:[0,.001]}):null;
  function destroy(){
    if(disposed)return;
    disposed=true;
    if(raf)cancelAnimationFrame(raf);
    mask?.disconnect();observer?.disconnect();media.removeEventListener?.('change',sync);
    document.removeEventListener('visibilitychange',sync);
    art.dispose();
  }
  draw();poster.replaceWith(canvas);observer?.observe(tile);
  document.addEventListener('visibilitychange',sync);media.addEventListener?.('change',sync);
  sync();
  return destroy;
}
