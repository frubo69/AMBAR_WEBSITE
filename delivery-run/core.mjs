// Shared competitive simulation. Coordinates are in world pixels, heights above the road.
// Obstacle zones are [left, right, height] inset inside the painted silhouette.
export const RULES = Object.freeze({
  version: 2, hz: 60, width: 390, maxSteps: 5,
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
  tickPoints: 10, coinPoints: 20, coinSize: 25, collectX: 28, collectY: 36,
  firstCenter: 698, horizon: 640, cleanup: 40,
  coinHorizon: 458, roadClear: 21, jumpClear: 45, boostClear: 43,
  gapBase: 100, gapMin: 46, gapJitter: 26, pairGap: 49,
  introCount: 3, introTypes: 2, comboRate: 0.43,
  highRate: 0.22, highStart: 900, highGap: 86, halfJump: 20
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
  const progress = eta < R.hard ? eta / R.hard : 1;
  const combo = eta > R.ramp && s.random() < R.comboRate * progress;
  const high = !combo && s.ticks >= R.highStart && s.lastGap >= R.highGap && s.random() < R.highRate;
  let gap = combo ? R.pairGap : R.gapBase - (R.gapBase - R.gapMin) * progress
    + Math.floor(s.random() * R.gapJitter);
  if (high && gap < R.highGap) gap = R.highGap;
  // 'gap' is measured between obstacle centres. Even the shortest interval
  // is longer than a full single jump, with time left for the next takeoff.
  const span = gap * velocity(eta + gap);
  // Keep the original course RNG sequence, including its old optional draw.
  // A change in the bonus stream must never change the road for a given seed.
  if (!high && gap >= 81) s.random();
  s.lastGap = gap;
  s.nextCenter += span;
}

// Exact sum of the per-tick speeds (including a window crossing the speed cap).
// All candidate times are independent of obstacles and of the player's inputs.
function targetX(t) {
  const n = Math.min(t, R.ramp);
  return center + n * (R.speed + (R.cap - R.speed) * (n + 1) / (2 * R.ramp)) + (t - n) * R.cap;
}

// Keep room on BOTH sides. Include the next unspawned centre, even if it
// is far beyond the right edge. No snapping a rejected target to a gap.
function clearRoad(s, at, before, after = before) {
  const left = targetX(at - before) - s.distance;
  const right = targetX(at + after) - s.distance;
  if (s.nextCenter - s.distance <= right) return false;
  for (const o of s.obstacles) {
    const middle = o.x + o.w / 2;
    if (middle >= left && middle <= right) return false;
  }
  return true;
}

function planPickups(s) {
  const p = s.bonus;
  while (p.x - s.distance <= R.coinHorizon) {
    const at = p.at, worldX = p.x;
    const kind = p.random(), height = p.random(), pause = p.random();
    p.at += 3 + Math.floor(p.random() * 4);
    p.x = targetX(p.at);
    if (at < p.ready || worldX - p.xPrev2 <= R.width + R.coinSize) continue;
    const gap = at - p.last;
    // Pick the height first. As the road speeds up, there is less time for
    // a separate jump, so sample more low bonuses instead of forcing a jump.
    const speedup = Math.min(1, at / R.hard);
    const lowRate = .13 + .34 * speedup;
    const air = at < 100 || kind >= lowRate;
    let y;
    if (!air) {
      // Low targets can be taken just by riding, even in a short gap.
      if (!clearRoad(s, at, R.roadClear)) continue;
      y = 21 + Math.floor(height * 44);
    } else {
      // A single jump lasts 40 ticks. Leave a full flight and recovery
      // on either side. A second tap can extend an existing jump only
      // on the way OUT of a hazard, with open road left for the landing.
      if (gap < (p.air ? R.jumpClear : 24)) continue;
      if (at < 100 || kind < .94 - .28 * speedup) {
        if (!clearRoad(s, at, R.jumpClear)) continue;
        y = 155 + Math.floor(height * 58);
      } else if (clearRoad(s, at, R.roadClear, R.boostClear) &&
                 !clearRoad(s, at, 32, R.boostClear)) {
        // Second tap ~29 ticks before the target, back down by target+21.
        y = 269 + Math.floor(height * 11);
      } else continue;
    }
    // No horizontal train, even at walking speed.
    if (gap < 54 && Math.abs(y - p.height) < 21) continue;
    s.pickups.push({x:worldX - s.distance, y});
    p.xPrev2 = p.xPrev;
    p.xPrev = worldX;
    p.last = at;
    p.air = air;
    p.height = y;
    p.ready = at + (air ? 26 : 21) + Math.floor(pause * 10);
  }
}

export function createRun(seed) {
  const random = mulberry32(seed ^ 0x6a09e667);
  const at = 47 + Math.floor(random() * 22);
  const s = {
    ticks: 0, score: 0, coins: 0, dead: false, impact: null,
    speed: R.speed, distance: 0, player: { lift: 0, vy: 0, jumps: 0 },
    random: mulberry32(seed), nextCenter: R.firstCenter, groups: 0, lastGap: 0,
    bonus: {random, at, x: targetX(at), last: -Infinity, xPrev: -Infinity, xPrev2: -Infinity, air: false, height: 0, ready: 0},
    obstacles: [], pickups: []
  };
  addGroup(s);
  planPickups(s);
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
  planPickups(s);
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
