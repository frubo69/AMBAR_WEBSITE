import { RULES as R, createRun, step } from './core.mjs';
import { createArt } from './art.mjs';
import { writeMusic } from './music.mjs';
import { stageFor, lobbyScene } from './scenes.mjs';

// Render pacing is deliberately outside the simulation. The fractional part
// belongs only to the renderer and is never written to a competitive replay.
export function createClock() {
  let carry = 0;
  return {
    reset() { carry = 0; },
    advance(ms) {
      carry += Math.max(0, ms) * R.hz;
      const steps = Math.floor((carry + 1e-7) / 1000);
      if (steps > R.maxSteps) { carry = 0; return -1; }
      carry = Math.max(0, carry - steps * 1000);
      return steps;
    },
    get blend() { return carry / 1000; }
  };
}

// Original miniature score and event sounds, synthesized to reusable PCM buffers.
// One audio context per mounted game, unlocked from an actual input gesture.
function soundRack(muted) {
  const rate = 22050;
  let ctx, bus, music, songOffset=0, closed = false, chain = 0, last = -1;
  const bank = new Map(), active = new Set();
  const effect = {
    jump: [[0,65,.085],[.046,72,.105]], double: [[0,72,.075],[.046,77,.10],[.1,84,.13]],
    land: [[0,40,.075,.19]], crash: [[0,55,.075],[.045,48,.13],[.136,41,.22],[.237,34,.28]],
    pass: [[0,76,.1],[.073,81,.12],[.15,84,.2]],
    record: [[0,72,.11],[.08,76,.13],[.16,79,.15],[.24,86,.32]],
    podium: [[0,60,.22],[.1,67,.23],[.2,72,.24],[.3,76,.25],[.45,79,.28],[.6,84,.52],[.61,72,.48]],
    upgrade: [[0,67,.12,.30],[.065,72,.13,.31],[.135,76,.17,.32],[.21,84,.29,.26]],
    count: [[0,72,.10]], go: [[0,79,.12],[.08,84,.17]]
  };
  function unlock() {
    if (closed || muted) return;
    try {
      if (!ctx) {
        const Audio = globalThis.AudioContext || globalThis.webkitAudioContext;
        if (!Audio) return;
        ctx = new Audio();
        bus = ctx.createGain();
        bus.gain.value = .48;
        bus.connect(ctx.destination);
      }
      if (ctx.state !== 'running') ctx.resume().catch(() => {});
    } catch { /* Playback is optional in restricted WebViews. */ }
  }
  function buffer(name) {
    if (bank.has(name)) return bank.get(name);
    if (name === 'music') {
      const loop = writeMusic(ctx,rate);
      bank.set(name,loop);
      return loop;
    }
    const notes = effect[name] || [];
    const duration = Math.max(.1, ...notes.map(n => n[0]+n[2]))+.003;
    const b = ctx.createBuffer(1, Math.ceil(duration*rate), rate), samples = b.getChannelData(0);
    for (const [when,key,len,level=.42] of notes) {
      const f = 440 * 2 ** ((key - 69)/12), start = Math.floor(when*rate), end = Math.floor(len*rate);
      for (let i = 0; i < end && i+start < samples.length; i++) {
        const p = (i*f/rate) % 1, a = 1-i/end;
        const tri = 1-4*Math.abs(p-.5), square = p < .5 ? -1 : 1;
        samples[i+start] += level * Math.min(i/90, 1) * a*a * (.82*tri+.18*square);
      }
    }
    bank.set(name,b);
    return b;
  }
  function play(name) {
    if (!ctx || muted || closed || !bus || globalThis.document?.hidden) return;
    if (name === 'coin') {
      chain = ctx.currentTime-last < .41 ? Math.min(6,chain+1) : 0;
      last = ctx.currentTime;
      name += chain;
      const key = [79,81,83,84,86,88,91][chain];
      effect[name] ||= [[0,key,.13,.38],[.048,key+7,.12,.15]];
    }
    if (!effect[name] && name !== 'music') return;
    const src = ctx.createBufferSource(), gain = ctx.createGain();
    src.buffer = buffer(name);
    src.loop = name === 'music';
    gain.gain.value = src.loop ? .34 : .72;
    src.connect(gain); gain.connect(bus);
    const node = {src,gain,start:ctx.currentTime};
    src.onended = () => { active.delete(node); src.disconnect(); gain.disconnect(); };
    active.add(node);
    src.start(0,src.loop?songOffset:0);
    return node;
  }
  function fade() {
    if (!music || !ctx) return;
    music.gain.gain.setTargetAtTime(0,ctx.currentTime,.047);
    music.src.stop(ctx.currentTime+.26);
    music = null;
  }
  function silence(resumable=false) {
    songOffset = resumable && music ? (songOffset + ctx.currentTime - music.start) % music.src.buffer.duration : 0;
    for (const {src,gain} of active) {
      src.onended = null;
      try { src.stop(); } catch {}
      src.disconnect(); gain.disconnect();
    }
    music = null;
    active.clear();
    chain = 0; last = -1;
  }
  return {
    unlock, silence, fade, play,
    loop() { if (!music) music = play('music'); },
    mute(value) { muted = value; if (value) silence(); else unlock(); },
    destroy() {
      closed = true; silence(); bank.clear();
      bus?.disconnect();
      if (ctx && ctx.state !== 'closed') ctx.close().catch(() => {});
    }
  };
}

export function createRunner(canvas, {onScore, onFinish, onPause, onEvent, getCoinTarget, muted = false} = {}, makeArt = createArt) {
  const ctx = canvas.getContext('2d'), art = makeArt(canvas), audio = soundRack(muted);
  const clock = createClock();
  const reduced = globalThis.matchMedia?.('(prefers-reduced-motion: reduce)')?.matches || false;
  let run, log, raf = 0, lastFrame = null, mode = 'off', paused = false, queued = 0;
  let height = 195, ground = 155, oldLift = 0, oldDist = 0, flipStart = 0, flipLength = 1;
  let landing = -100, elapsed = 0, idleAge = 0, crashAge = 0, recordAt = -1;
  let vehicle = 0, previousVehicle = 0, upgradeAt = -1;
  const flags = [];
  let upcoming = null, lastFlag = -Infinity;
  let target, pending = [], items = [], lastScore = -1;
  const width = R.width, crashTime = .61;
  const player = {x:R.rider.x,w:R.rider.w,h:R.rider.h};
  const scene = {width,player,items,reduced};

  function size() {
    if (mode === 'destroyed') return;
    const w = canvas.clientWidth || width, h = canvas.clientHeight || (mode === 'idle' ? 195 : 844);
    const dpr = Math.min(2, globalThis.devicePixelRatio || 1);
    const bw = Math.round(w*dpr), bh = Math.round(h*dpr);
    if (canvas.width !== bw) canvas.width = bw;
    if (canvas.height !== bh) canvas.height = bh;
    height = width*h/w;
    ground = height * (mode === 'idle' ? .81 : .76);
    target = null;
    if (mode !== 'off') paint();
  }
  // An earned banner enters from the right, like a fixed sign on the track.
  // Coalesce only pending markers. Visible signs never move or change rank
  // relative to the road, even if a coin passes several rivals in succession.
  function putFlag(label) {
    upcoming = label;
    issueFlag();
  }
  function issueFlag() {
    if (upcoming === null || run.distance - lastFlag < 137) return;
    lastFlag = run.distance;
    flags.push({ label:upcoming, worldX:width+8+lastFlag });
    upcoming = null;
  }
  function overlay(distance) {
    const y=Math.round(ground + Math.min(72,Math.max(44,(height-ground)*.52)));
    while(flags.length && flags[0].worldX-distance < -94) flags.shift();
    for (const f of flags) {
      const x=Math.round(f.worldX)-Math.round(distance);
      if(x>width+3) continue;
      const w=Math.max(59,Math.min(85, Math.round(24+f.label.length*7.7)));
      ctx.save();
      ctx.translate(x,y);
      ctx.fillStyle='#171023';ctx.fillRect(-3,-40,6,45);
      ctx.fillStyle='#c39158';ctx.fillRect(-1,-41,2,44);
      ctx.fillStyle='#fff1b4';ctx.fillRect(-2,-44,4,4);
      ctx.fillStyle='#412643';ctx.fillRect(1,-35,w-5,26);
      ctx.fillStyle='#f6c474';ctx.fillRect(1,-36,w-7,24);
      for(let i=0;i<7;i++)ctx.fillRect(w-6+i,-26-Math.floor(i*1.7),1,4+Math.round(i*3.3));
      ctx.fillStyle='#ffe5a4';ctx.fillRect(1,-36,w-1,2);
      ctx.fillStyle='#c07c42';ctx.fillRect(1,-14,w-1,2);
      ctx.fillStyle='#24152b';ctx.font='bold 12px system-ui';ctx.textAlign='center';
      ctx.fillText(f.label,Math.round(w/2)-2,-20,w-13);
      ctx.restore();
    }
    if (!pending.length) return;
    if (!target) {
      const info = getCoinTarget?.()?.getBoundingClientRect?.();
      const bounds = canvas.getBoundingClientRect();
      target = info && bounds.width && info.width
        ? [(info.left + info.width/2 - bounds.left)*width/bounds.width,
           (info.top + info.height/2 - bounds.top)*height/bounds.height]
        : [width*.5, height*.13];
    }
    let count = 0;
    for (const dot of pending) {
      const t = Math.min(1,(elapsed-dot.at)/.32);
      if (t >= 1) continue;
      pending[count++] = dot;
      const u = t*t, v = 1-t;
      const x = dot.x*(1-u)+target[0]*u+62*t*v, y = (ground-dot.y)*v+target[1]*t-85*t*v;
      const d = R.coinSize*(1.1-.64*t);
      ctx.save();
      ctx.globalAlpha = Math.min(1,v*5);
      if (art.coin) art.coin(x,y,d);
      else {
        ctx.fillStyle = '#f9d67c'; ctx.beginPath(); ctx.arc(x,y,d/2,0,Math.PI*2); ctx.fill();
        ctx.strokeStyle = '#fff2bf'; ctx.lineWidth = 1.6; ctx.stroke();
      }
      ctx.translate(dot.x, ground-dot.y); ctx.globalAlpha = v*v;
      ctx.fillStyle = '#fff0b0';
      for (let i = 0; i < 7; i++) {
        ctx.rotate(.898); ctx.fillRect(13 + t*33,-1,6*v,2);
      }
      ctx.restore();
    }
    pending.length = count;
  }
  function paint() {
    if (!run && mode !== 'idle') return;
    const hero = mode === 'idle', crash = mode === 'crash' ? Math.min(1,crashAge/crashTime) : 0;
    const blend = hero || run.dead ? 1 : clock.blend;
    const lag = hero ? 0 : (run.distance-oldDist)*(1-blend);
    const slide = crash && !reduced ? 13*(1-(1-crash)**3) : 0;
    const time = hero ? idleAge : elapsed;
    const distance = hero ? 0 : run.distance-lag+slide;
    const lift = hero ? 0 : oldLift+(run.player.lift-oldLift)*blend;
    Object.assign(player, {
      y: ground-player.h-lift, grounded: hero || run.player.jumps === 0,
      vy: hero ? 0 : run.player.vy,
      flip: !hero && run.player.jumps === 2 ? Math.min(1, Math.max(0,(run.ticks+blend-flipStart)/flipLength)) : 0,
      land: Math.max(0,1-(time-landing)/.2)
    });
    items.length = 0;
    if (!hero) {
      for (const o of run.obstacles) {
        const x = o.x+lag-slide;
        if (x < width+8 && x+o.w > -8) items.push({type:o.type,x,y:ground-o.h,w:o.w,h:o.h});
      }
      const d = R.coinSize;
      for (const c of run.pickups) {
        const x = c.x+lag-slide-d/2;
        if (x < width+8 && x+d > -8) items.push({type:'coin',x,y:ground-c.y-d/2,w:d,h:d});
      }
    }
    Object.assign(scene, {height,ground,hero,time,distance,speed:hero ? 0 : run.speed*R.hz,crash,
      record: hero ? 0 : Math.max(0,1-(elapsed-recordAt)/.87)});
    if (hero) lobbyScene(scene,time,height,reduced);
    else Object.assign(scene,{vehicle,previousVehicle,upgrade:reduced?1:Math.min(1,(time-upgradeAt)/.58)});
    ctx.setTransform(canvas.width/width,0,0,canvas.height/height,0,0);
    art.draw(scene);
    if (!hero && !reduced) overlay(distance);
  }
  const observer = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(size) : null;
  observer?.observe(canvas);
  function cancel() {
    if (raf) cancelAnimationFrame(raf);
    raf = 0; lastFrame = null;
  }
  function schedule() {
    if (!paused && !raf && (mode === 'play' || mode === 'crash' || (mode === 'idle' && !reduced)))
      raf = requestAnimationFrame(frame);
  }
  function deliver() {
    if (!run || (mode !== 'play' && mode !== 'crash')) return;
    cancel(); audio.silence();
    const {score,coins,ticks} = run;
    mode = 'done'; paused = false; queued = 0;
    onFinish?.({score,coins,ticks,jumps:log.slice()});
  }
  function update() {
    oldLift = run.player.lift; oldDist = run.distance;
    const jump = queued > 0;
    if (jump) { queued--; log.push(run.ticks+1); }
    const events = step(run,jump);
    elapsed = run.ticks/R.hz;
    const nextStage = stageFor(run.score);
    if (vehicle !== nextStage) {
      previousVehicle=vehicle;vehicle=nextStage;upgradeAt=elapsed;
      if(!run.dead){audio.play('upgrade');onEvent?.('upgrade',vehicle)}
    }
    if (upcoming !== null) issueFlag();
    // Publish the exact final score before the host switches to the crash UI.
    if (run.score !== lastScore) {
      lastScore = run.score;
      onScore?.(run.score,run.coins,run.ticks);
    }
    for (const e of events) {
      if (e.name === 'double') {
        flipStart = run.ticks;
        let {lift,vy} = run.player, n = 0;
        while (lift > 0) { vy += R.gravity; lift -= vy; n++; }
        flipLength = Math.max(1,n-2);
      }
      if (e.name === 'coin' && !reduced) pending.push({x:e.x,y:e.y,at:elapsed});
      if (e.name === 'land') landing = elapsed;
      if (e.name === 'crash') { mode = 'crash'; audio.fade(); }
      audio.play(e.name); onEvent?.(e.name);
    }
  }
  function frame(now) {
    raf = 0;
    if (paused || mode === 'destroyed') return;
    const ms = lastFrame === null ? 0 : Math.max(0,now-lastFrame);
    if (mode === 'idle' && lastFrame !== null && ms < 1000/30-.5) return schedule();
    lastFrame = now;
    if (mode === 'idle') idleAge += Math.min(.1,ms/1000);
    else if (mode === 'play') {
      const steps = clock.advance(ms);
      if (steps < 0) {
        pause();
        onPause?.();
        return;
      }
      for (let i = 0; i < steps && mode === 'play' && !paused; i++) update();
    } else if (mode === 'crash') {
      crashAge += ms/1000;
      elapsed = run.ticks/R.hz + crashAge;
    } else return;
    paint();
    if (mode === 'crash' && crashAge >= crashTime) return deliver();
    schedule();
  }
  function pause() {
    cancel(); if(!paused)audio.silence(true); paused = true; queued = 0;
  }
  function stop() {
    if (mode === 'destroyed') return;
    cancel(); audio.silence(); clock.reset();
    mode = 'off'; paused = false; run = null; log = []; queued = 0; pending = [];
    flags.length=0; lastFlag=-Infinity; upcoming=null; vehicle=previousVehicle=0;
    upgradeAt=recordAt=-1;landing=-100;
    elapsed = oldLift = oldDist = crashAge = 0;
  }
  return {
    idle() {
      if (mode === 'destroyed') return;
      stop(); idleAge=0; mode = 'idle'; size(); schedule();
    },
    start(seed) {
      if (mode === 'destroyed') return;
      stop(); run = createRun(seed); mode = 'play'; lastScore = 0;
      size(); audio.loop(); onScore?.(0,0,0); schedule();
    },
    jump() {
      if (paused || mode !== 'play' || queued + run.player.jumps >= R.maxJumps) return false;
      queued++; return true;
    },
    pause,
    resume() {
      if (!paused || mode === 'destroyed') return;
      paused = false;
      if (mode === 'play') audio.loop();
      schedule();
    },
    finish: deliver,
    stop,
    unlock() { audio.unlock(); if (mode === 'play' && !paused) audio.loop(); },
    cue(name,label) {
      if (mode === 'destroyed') return;
      if (name === 'record') recordAt = elapsed;
      if (name === 'pass' && label != null && !reduced && run && mode==='play') putFlag(String(label));
      audio.play(name);
    },
    setMuted(value) {
      if (mode === 'destroyed') return;
      audio.mute(value);
      if (!value && !paused && mode === 'play') audio.loop();
    },
    destroy() {
      if (mode === 'destroyed') return;
      stop(); mode = 'destroyed'; observer?.disconnect(); art.dispose(); audio.destroy();
    }
  };
}
