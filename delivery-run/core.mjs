// Shared competitive simulation. Coordinates are in world pixels, heights above the road.
// Obstacle zones are [left, right, height] inset inside the painted silhouette.
export const RULES = Object.freeze({
  version: 1, hz: 60, width: 390, maxSteps: 5,
  gravity: 0.79, impulse: 15.9, maxJumps: 2,
  speed: 4.6, cap: 8, ramp: 3900, hard: 7500,
  rider: { x: 37, w: 78, h: 76, zones: [[8, 27, 5], [49, 70, 5], [15, 62, 14], [26, 51, 25]] },
  obstacles: [
    { type: 'bottle', w: 20, h: 54, zones: [[4,16,35], [8,12,51]] },
    { type: 'boxes', w: 56, h: 50, zones: [[4,52,21], [17,39,45]] },
    { type: 'pair', w: 48, h: 49, zones: [[4,18,31], [8,14,45], [30,44,31], [34,40,45]] },
    { type: 'crate', w: 54, h: 32, zones: [[4,50,28]] },
    { type: 'stack', w: 35, h: 70, zones: [[5,30,66]] },
    { type: 'barrier', w: 76, h: 36, zones: [[5,71,30]] }
  ],
  tickPoints: 10, coinPoints: 15, coinSize: 25, collectX: 28, collectY: 36,
  firstCenter: 698, horizon: 640, cleanup: 40,
  opening: [235, 280, 325], rowH: 34, rowStep: 43,
  gapBase: 100, gapMin: 46, gapJitter: 26, pairGap: 49,
  introCount: 3, introTypes: 2, comboRate: 0.43, rowRate: 0.48, rowMinGap: 81,
  highRate: 0.22, highStart: 900, highGap: 86, halfJump: 20,
  // Each point is [horizontal offset in movement ticks, height].
  arc: [[-15,101],[-8,160],[0,186],[8,160],[15,101]],
  highArc: [[-20,179],[-10,286],[0,335],[10,298],[20,206]]
});

const R = RULES;
const center = R.rider.x + R.rider.w / 2;
const empty = Object.freeze([]);
function mulberry32(a) {
  return () => {
    a = a + 0x6D2B79F5 | 0;
    let t = Math.imul(a ^ a >>> 15, 1 | a);
    t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
    return ((t ^ t >>> 14) >>> 0) / 4294967296;
  };
}

function velocity(ticks) {
  return ticks >= R.ramp ? R.cap : R.speed + (R.cap - R.speed) * ticks / R.ramp;
}

function addGroup(s) {
  const i = s.groups++;
  const type = Math.floor(s.random() * (i < R.introCount ? R.introTypes : R.obstacles.length));
  const shape = R.obstacles[type];
  const x = s.nextCenter - s.distance;
  s.obstacles.push({ ...shape, x: x - shape.w / 2 });
  // A conservative upper bound on the speed when this group reaches the rider.
  const eta = s.ticks + (x - center) / s.speed;
  const speed = velocity(eta);
  const progress = eta < R.hard ? eta / R.hard : 1;
  const combo = eta > R.ramp && s.random() < R.comboRate * progress;
  const high = !combo && s.ticks >= R.highStart && s.lastGap >= R.highGap && s.random() < R.highRate;
  let gap = combo ? R.pairGap : R.gapBase - (R.gapBase - R.gapMin) * progress
    + Math.floor(s.random() * R.gapJitter);
  if (high && gap < R.highGap) gap = R.highGap;
  // 'gap' is measured between obstacle centres. Even the shortest interval
  // is longer than a full single jump, with time left for the next takeoff.
  const span = gap * velocity(eta + gap);
  for (const [dt, y] of high ? R.highArc : R.arc) s.pickups.push({ x: x + dt * speed, y });
  if (!high && gap >= R.rowMinGap && s.random() < R.rowRate) {
    for (let j = -1; j <= 1; j++) s.pickups.push({ x: x + span / 2 + j * R.rowStep, y: R.rowH });
  }
  s.lastGap = gap;
  s.nextCenter += span;
}

export function createRun(seed) {
  const s = {
    ticks: 0, score: 0, coins: 0, dead: false, impact: null,
    speed: R.speed, distance: 0, player: { lift: 0, vy: 0, jumps: 0 },
    random: mulberry32(seed), nextCenter: R.firstCenter, groups: 0, lastGap: 0,
    obstacles: [], pickups: R.opening.map(x => ({ x, y: R.rowH }))
  };
  addGroup(s);
  return s;
}

function hit(o, lift) {
  if (o.x >= R.rider.x + R.rider.w || o.x + o.w <= R.rider.x || lift >= o.h) return false;
  for (const a of o.zones) {
    if (lift >= a[2]) continue;
    for (const b of R.rider.zones) {
      if (lift + b[2] < a[2] && R.rider.x + b[1] > o.x + a[0] && R.rider.x + b[0] < o.x + a[1]) return true;
    }
  }
  return false;
}

// Tick numbers in the input log are one-based. Supplied taps that cannot
// produce a third jump still consume one tick, with no change to motion.
export function step(s, jump = false) {
  if (s.dead) return empty;
  let events;
  const p = s.player;
  s.speed = velocity(++s.ticks);
  s.distance += s.speed;
  if (jump && p.jumps < R.maxJumps) {
    p.vy = -R.impulse;
    events = [{ name: ++p.jumps === 1 ? 'jump' : 'double' }];
  }
  if (p.jumps) {
    p.vy += R.gravity;
    p.lift -= p.vy;
    if (p.lift <= 0) {
      p.lift = p.jumps = p.vy = 0;
      (events ??= []).push({ name: 'land' });
    }
  }
  for (const o of s.obstacles) {
    o.x -= s.speed;
    if (!s.dead && hit(o, p.lift)) {
      s.dead = true;
      s.impact = o.type;
      (events ??= []).push({ name: 'crash', type: o.type });
    }
  }
  if (s.obstacles.length && s.obstacles[0].x + s.obstacles[0].w < -R.cleanup) s.obstacles.shift();
  const cy = p.lift + R.rider.h / 2;
  let n = 0;
  for (const c of s.pickups) {
    c.x -= s.speed;
    if (c.x < -R.cleanup) continue;
    if (!s.dead && c.x > center - R.collectX && c.x < center + R.collectX &&
        c.y > cy - R.collectY && c.y < cy + R.collectY) {
      s.coins++;
      (events ??= []).push({ name: 'coin', x: c.x, y: c.y });
    } else s.pickups[n++] = c;
  }
  s.pickups.length = n;
  if (s.nextCenter - s.distance <= R.horizon) addGroup(s);
  s.score = Math.floor(s.ticks / R.tickPoints) + s.coins * R.coinPoints;
  return events || empty;
}

export function replay(seed, jumps, ticks) {
  if (!Number.isInteger(seed) || seed < -2147483648 || seed > 4294967295 ||
      !Number.isSafeInteger(ticks) || ticks < 0 ||
      !Array.isArray(jumps) || jumps.length > ticks) throw new RangeError('Invalid run');
  let last = 0;
  for (const t of jumps) {
    if (!Number.isInteger(t) || t <= last || t > ticks) throw new RangeError('Invalid input log');
    last = t;
  }
  const s = createRun(seed);
  let i = 0;
  while (s.ticks < ticks && !s.dead) {
    const jump = jumps[i] === s.ticks + 1;
    if (jump) i++;
    step(s, jump);
  }
  return { score: s.score, coins: s.coins, ticks: s.ticks, dead: s.dead };
}
