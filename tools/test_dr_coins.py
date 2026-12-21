#!/usr/bin/env python3
"""Delivery Run: монеты по своему расписанию и 20 очков за монету (21 дек 2026).

Задание владельца — текст «AMBAR · Точечная правка монет» от автора пакета игры: убрать стартовый ряд,
дуги из пяти монет над препятствиями и тройки между ними; монеты появляются по своему случайному
расписанию, на дороге видно не больше двух, без рядов; запас места для прыжка и приземления с обеих
сторон, включая следующее препятствие за краем экрана; за монету 20 очков, за время — 6 в секунду;
число в подсказках RU и EN — из общей настройки; в превью вместо дуги одна монета на свободном
участке с отдельным прыжком, иногда её нет. Препятствия, их порядок и скорость — прежние; версия
правил 1 → 2. Разница ядра перенесена из задания строка в строку.

Проверяется настоящий код игры (delivery-run/*.mjs) в node:

  А. Правила: версия 2, монета 20, секунда езды 6; настроек рядов и дуг в правилах больше нет.
  Б. Трассы прежние: на 100 зёрнах по 12 000 шагов (за потолок скорости) типы, размеры, шаг появления
     и координаты препятствий — те же, что у прежнего ядра (отпечаток снят с него 21 дек 2026).
  В. Монеты: на экране не больше двух; рядов нет; до старта на дороге не больше одной; у каждой запас
     до препятствий с обеих сторон — по всей трассе, с препятствиями, которых при выборе места ещё не
     было; высоты — только из трёх слоёв; монета приходит под ездока ровно на своём шаге.
  Г. Заезды, полным перебором состояний ездока на готовой трассе: со сбором взяты все монеты и ездок
     цел, с пропуском не взята ни одна и ездок цел — 9 000 шагов, потолок скорости пройден; счёт
     пошагового клиента (как runner.mjs) и серверного replay() совпал; счёт = шаги/10 + монеты·20;
     600 шагов и 3 монеты дают 120.
  Д. Подсказки: в тексте нет числа «15», очки за монету берутся из RULES.coinPoints — RU и EN, оба места.
  Е. Превью: дуги и тройки нет; на отрезке с монетой — прыжок через препятствие и отдельный прыжок к
     монете, между ними ездок на земле; на отрезке без монеты второго прыжка нет; такие отрезки есть.
  Ж. Сервер турнира из набора пакета с этим ядром — только если дан путь набора AMBAR_DR_KIT=<папка>:
     билет несёт версию 2, зачётный заезд длиннее 8 192 шагов принят с тем же счётом, подправленный
     счёт отклонён, победный заезд сервер перепроверяет сам.
  К. Чуткость: нарочно испорченные копии кода; пойманной порча считается только провалом пункта.

Заезды ищет перебор по таблице состояний ездока; столкновение считает функция самого ядра, а итог
каждого найденного заезда сверяется нетронутым ядром — расхождение проваливает пункт.
Наружу тест не ходит и ничего, кроме временной папки, не пишет.

    python3 tools/test_dr_coins.py [--без-порч]
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ИГРА = os.path.join(ROOT, "delivery-run")
НАБОР = os.environ.get("AMBAR_DR_KIT") or ""
БЕЗ_ПОРЧ = "--без-порч" in sys.argv
# Отпечаток препятствий прежнего ядра (версия правил 1): 100 зёрен по 12 000 шагов, 17 877 препятствий.
ПРЕЖНИЕ_ТРАССЫ = "4aa1eada6133af6bee473e7f7d43093f"
ПРЕЖНИЕ_ПРИМЕРЫ = {0: (180, "b809c4ea603dd68fb38784f0"), 7: (175, "c5966ed8d84e4829d8ad89e6"),
                   4294967295: (179, "ef459decd16f66fe191366dc")}

JS = r'''
// Проверка правки монет в ядре Delivery Run. Запуск:
//   node coins_check.mjs <core.mjs> <режим> [доп.]
// Режимы: fingerprint (отпечаток трассы для сверки «до» и «после»), course (монеты и запасы),
// bots (заезды со сбором и с пропуском), score600 (600 шагов и 3 монеты), scenes (превью),
// cup (сервер турнира из набора пакета).
// Наружу не ходит; пишет только временную копию ядра с добавленным экспортом функции столкновения.
import {pathToFileURL} from 'node:url';
import {readFile, writeFile, mkdtemp, rm} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {tmpdir} from 'node:os';
import {join} from 'node:path';

const [corePath, mode = 'course', ...rest] = process.argv.slice(2);
const core = await import(pathToFileURL(corePath).href);
const {RULES: R, createRun, step, replay} = core;
const center = R.rider.x + R.rider.w / 2;
const velocity = t => t >= R.ramp ? R.cap : R.speed + (R.cap - R.speed) * t / R.ramp;
// Та же формула, что в ядре: мировая координата точки, которая окажется под центром ездока на шаге t.
const targetX = t => { const n = Math.min(t, R.ramp); return center + n * (R.speed + (R.cap - R.speed) * (n + 1) / (2 * R.ramp)) + (t - n) * R.cap; };

// Проезд «призраком»: столкновения гасим, чтобы трасса строилась дальше. Препятствия и монеты от
// нажатий не зависят, поэтому это та же трасса, что увидит любой игрок.
function course(seed, T) {
  const s = createRun(seed);
  const seenO = new WeakSet(), seenC = new WeakSet();
  const obstacles = [], coins = [], dist = [0], perTick = [];
  const note = () => {
    for (const o of s.obstacles) if (!seenO.has(o)) {
      seenO.add(o);
      obstacles.push({type: o.type, w: o.w, h: o.h, spawn: s.ticks, x: o.x, middle: o.x + o.w / 2 + s.distance});
    }
    for (const c of s.pickups) if (!seenC.has(c)) {
      seenC.add(c);
      coins.push({id: coins.length, spawn: s.ticks, x0: c.x, y: c.y, world: c.x + s.distance});
    }
    perTick.push(s.obstacles.map(o => ({x: o.x, w: o.w, h: o.h, zones: o.zones})));
  };
  note();
  while (s.ticks < T) {
    step(s, false);
    s.dead = false; s.impact = null;
    dist.push(s.distance);
    note();
  }
  // Какая монета на каком шаге в поле сбора по x — тем же вычитанием скорости, что в ядре.
  const liveAt = new Int32Array(T + 1).fill(-1);
  let twoLive = 0;
  for (const c of coins) {
    let x = c.x0;
    for (let t = c.spawn + 1; t <= T; t++) {
      x -= velocity(t);
      if (x < -R.cleanup) break;
      if (x > center - R.collectX && x < center + R.collectX) { if (liveAt[t] !== -1) twoLive++; liveAt[t] = c.id; }
    }
  }
  return {obstacles, coins, dist, perTick, liveAt, twoLive};
}

const SEEDS = [0, 1, 2, 3, 7, 17, 18, 19, 20, 21, 1000, 65535, 123456789, 2147483647, 4294967295,
  ...Array.from({length: 85}, (_, i) => (Math.imul(i, 2654435761) + 97) >>> 0)];

if (mode === 'fingerprint') {
  const T = Number(rest[0] || 12000);
  const tracks = SEEDS.map(seed => {
    const {obstacles} = course(seed, T);
    const h = createHash('sha256');
    for (const o of obstacles) h.update(`${o.type}|${o.w}|${o.h}|${o.spawn}|${o.x}|${o.middle};`);
    return {seed, n: obstacles.length, sha: h.digest('hex').slice(0, 24)};
  });
  console.log(JSON.stringify({version: R.version, T, tracks}));
}

// ── монеты: сколько видно разом, ряды, запас до препятствий ──────────────────────────────────────
function coinFacts(seed, T) {
  const {obstacles, coins, dist, twoLive} = course(seed, T + 400);
  const out = {seed, coins: 0, low: 0, air: 0, boost: 0, firstAt: null, maxVisible: 0, rows: 0, opening: 0,
    badArrive: 0, badClear: 0, badHeight: 0, minGapTicks: Infinity, twoLive, examples: []};
  const mids = obstacles.map(o => o.middle);
  const any = (lo, hi) => mids.some(m => m > lo + 1e-6 && m < hi - 1e-6);
  let prev = null;
  for (const c of coins) {
    let lo = 0, hi = dist.length - 1;
    while (lo < hi) { const m = (lo + hi) >> 1; if (center + dist[m] < c.world - 1e-6) lo = m + 1; else hi = m; }
    const at = lo;                                    // шаг, на котором монета под центром ездока
    c.at = at;
    if (at > T) continue;
    if (Math.abs(targetX(at) - c.world) > 1e-6) out.badArrive++;
    out.coins++;
    if (out.firstAt === null) out.firstAt = at;
    const cls = c.y >= 21 && c.y <= 64 ? 'low' : c.y >= 155 && c.y <= 212 ? 'air' : c.y >= 269 && c.y <= 279 ? 'boost' : null;
    if (!cls) { out.badHeight++; continue; }
    out[cls]++;
    const L = b => targetX(at - b), Rt = a => targetX(at + a);
    let ok;
    if (cls === 'low') ok = !any(L(R.roadClear), Rt(R.roadClear));
    else if (cls === 'air') ok = !any(L(R.jumpClear), Rt(R.jumpClear));
    else ok = !any(L(R.roadClear), Rt(R.boostClear)) && mids.some(m => m >= L(32) - 1e-6 && m <= L(R.roadClear) + 1e-6);
    if (!ok) { out.badClear++; if (out.examples.length < 3) out.examples.push({at, y: c.y, cls}); }
    if (prev) {
      out.minGapTicks = Math.min(out.minGapTicks, at - prev.at);
      // «Никаких рядов»: соседние монеты ближе 54 шагов не стоят на одной высоте.
      if (at - prev.at < 54 && Math.abs(c.y - prev.y) < 21) out.rows++;
    }
    prev = c;
  }
  out.opening = coins.filter(c => c.spawn === 0).length;                     // монеты, стоящие на дороге до старта
  let i0 = 0;
  for (let t = 0; t <= T; t++) {
    let n = 0;
    while (i0 < coins.length && coins[i0].world - dist[t] + R.coinSize / 2 <= 0) i0++;
    for (let i = i0; i < coins.length; i++) {
      if (coins[i].spawn > t) break;
      const x = coins[i].world - dist[t];
      if (x + R.coinSize / 2 > 0 && x - R.coinSize / 2 < R.width) n++;
    }
    if (n > out.maxVisible) out.maxVisible = n;
  }
  if (out.minGapTicks === Infinity) out.minGapTicks = null;
  return out;
}

if (mode === 'course') {
  const T = Number(rest[0] || 12000);
  const facts = SEEDS.map(seed => coinFacts(seed, T));
  const sum = k => facts.reduce((a, f) => a + f[k], 0);
  console.log(JSON.stringify({version: R.version, coinPoints: R.coinPoints, tickPoints: R.tickPoints, hz: R.hz, T, seeds: SEEDS.length,
    oldKeys: ['opening', 'rowH', 'rowStep', 'rowRate', 'rowMinGap', 'arc', 'highArc'].filter(k => k in R),
    coins: sum('coins'), low: sum('low'), air: sum('air'), boost: sum('boost'),
    maxVisible: Math.max(...facts.map(f => f.maxVisible)), rows: sum('rows'), openingMax: Math.max(...facts.map(f => f.opening)),
    badArrive: sum('badArrive'), badClear: sum('badClear'), badHeight: sum('badHeight'), twoLive: sum('twoLive'),
    minGapTicks: Math.min(...facts.map(f => f.minGapTicks ?? Infinity)),
    firstAtMin: Math.min(...facts.map(f => f.firstAt ?? Infinity)), firstAtMax: Math.max(...facts.map(f => f.firstAt ?? 0)),
    perRunMin: Math.min(...facts.map(f => f.coins)), perRunMax: Math.max(...facts.map(f => f.coins)),
    examples: facts.flatMap(f => f.examples.map(e => ({seed: f.seed, ...e}))).slice(0, 6)}));
}

// ── заезды: полный перебор состояний ездока на готовой трассе, потом сверка настоящим ядром ──────
// Столкновение считает функция ядра (её отдаёт временная копия с добавленным экспортом), строки
// движения ездока повторены в таблице состояний; итог каждого заезда сверяется replay() и пошаговым
// step() нетронутого ядра — расхождение проваливает проверку.
async function hitOf() {
  const src = await readFile(corePath, 'utf8');
  const dir = await mkdtemp(join(tmpdir(), 'drcoins-'));
  const file = join(dir, 'core_probe.mjs');
  await writeFile(file, src + '\nexport function __hit(o, lift) { return hit(o, lift); }\n');
  const m = await import(pathToFileURL(file).href);
  await rm(dir, {recursive: true, force: true});
  return m.__hit;
}

// Состояние ездока: k — шагов с первого нажатия, j — на каком k было второе (0 — не было). Земля — 0.
function table() {
  const tab = new Map([[0, {lift: 0, jumps: 0, vy: 0}]]), trans = new Map(), queue = [0];
  while (queue.length) {
    const id = queue.pop(), st = tab.get(id), k = id >> 7, j = id & 127, nexts = [];
    for (let jump = 0; jump < 2; jump++) {
      if (jump && st.jumps >= R.maxJumps) { nexts.push(-1); continue; }
      let {lift, vy, jumps} = st;
      if (jump) { vy = -R.impulse; jumps++; }
      if (jumps) { vy += R.gravity; lift -= vy; if (lift <= 0) lift = jumps = vy = 0; }
      const nid = jumps ? ((k + 1) << 7) | (jump && st.jumps === 1 ? k + 1 : j) : 0;
      if (k + 1 > 126) throw new Error('таблица состояний мала');
      if (!tab.has(nid)) { tab.set(nid, {lift, vy, jumps}); queue.push(nid); }
      nexts.push(nid);
    }
    trans.set(id, nexts);
  }
  return {tab, trans};
}
const {tab, trans} = table();

// Перебор от шага from (не включая) до to. start — состояния ездока на шаге from. goal: 'max' | 'min'.
// flagCoin — монета, про которую отдельно помним «взята / не взята»; exact — помнить точный счёт.
function sweep(track, hit, {from = 0, to, start = [0], goal = 'max', flagCoin = -1, exact = false, snaps = null}) {
  const {coins, perTick, liveAt} = track;
  const better = goal === 'max' ? (a, b) => a.n > b.n : (a, b) => a.n < b.n;
  let frontier = new Map();
  for (const id of start) frontier.set(id * 4, {id, n: 0, got: -1, flag: false, log: null});
  for (let t = from + 1; t <= to; t++) {
    const live = liveAt[t], coin = live === -1 ? null : coins[live];
    const obs = perTick[t].filter(o => o.x < R.rider.x + R.rider.w && o.x + o.w > R.rider.x);
    const deadOf = new Map(), next = new Map();
    for (const st of frontier.values()) {
      const nx = trans.get(st.id);
      for (let jump = 0; jump < 2; jump++) {
        const nid = nx[jump];
        if (nid < 0) continue;
        const lift = tab.get(nid).lift;
        let dead = deadOf.get(nid);
        if (dead === undefined) { dead = obs.some(o => hit(o, lift)); deadOf.set(nid, dead); }
        if (dead) continue;
        let n = st.n, got = coin && st.got === live ? live : -1, flag = st.flag;
        if (coin && got === -1) {
          const cy = lift + R.rider.h / 2;
          if (coin.y > cy - R.collectY && coin.y < cy + R.collectY) { n++; got = live; if (live === flagCoin) flag = true; }
        }
        const key = ((nid * 2 + (got === -1 ? 0 : 1)) * 2 + (flag ? 1 : 0)) + (exact ? n * 131072 : 0);
        const old = next.get(key);
        if (!old || better({n}, old)) next.set(key, {id: nid, n, got, flag, log: jump ? {t, prev: st.log} : st.log});
      }
    }
    frontier = next;
    if (!frontier.size) return {alive: false, diedAt: t};
    if (snaps && live === -1 && t % 50 === 0) snaps.set(t, [...new Set([...frontier.values()].map(s => s.id))]);
  }
  const logOf = st => { const j = []; for (let l = st.log; l; l = l.prev) j.push(l.t); return j.reverse(); };
  let best = null;
  for (const st of frontier.values()) if (!best || better(st, best)) best = st;
  return {alive: true, states: frontier.size, frontier, best: {n: best.n, jumps: logOf(best)}, logOf,
    flagged: [...frontier.values()].some(s => s.flag), unflagged: [...frontier.values()].some(s => !s.flag)};
}

function playLikeClient(seed, jumps, ticks) {       // как runner.mjs: шаг за шагом, нажатие — номер шага
  const s = createRun(seed); let i = 0, max = 0;
  const taken = [];
  while (s.ticks < ticks && !s.dead) {
    const j = jumps[i] === s.ticks + 1; if (j) i++;
    const before = s.coins; step(s, j); if (s.speed > max) max = s.speed;
    if (s.coins > before) taken.push(s.ticks);
  }
  return {score: s.score, coins: s.coins, ticks: s.ticks, dead: s.dead, maxSpeed: max, taken};
}

if (mode === 'bots') {
  const T = Number(rest[0] || 9000), seeds = (rest[1] ? rest[1].split(',').map(Number) : [7, 17, 123456789, 4294967295]);
  const hit = await hitOf();
  const report = [];
  for (const seed of seeds) {
    const track = course(seed, T + 60);
    if (track.twoLive) throw new Error('две монеты в поле сбора разом');
    const total = track.coins.filter(c => center + track.dist[T] >= c.world + R.collectX).length;   // монеты, прошедшие ездока к шагу T
    const row = {seed, T, total};
    for (const goal of ['max', 'min']) {
      const r = sweep(track, hit, {to: T, goal});
      if (!r.alive) { row[goal] = {alive: false, diedAt: r.diedAt}; continue; }
      const client = playLikeClient(seed, r.best.jumps, T), server = replay(seed, r.best.jumps, T);
      delete client.taken;
      row[goal] = {alive: !client.dead, coins: r.best.n, jumps: r.best.jumps.length, states: r.states, client, server,
        same: client.score === server.score && client.coins === server.coins && client.ticks === server.ticks && client.dead === server.dead,
        model: client.coins === r.best.n && !client.dead && client.ticks === T,
        formula: client.score === Math.floor(client.ticks / R.tickPoints) + client.coins * R.coinPoints};
      if (rest[2] === 'log' && goal === 'max') row.maxLog = r.best.jumps;
    }
    report.push(row);
  }
  console.log(JSON.stringify({version: R.version, cap: R.cap, ramp: R.ramp, hard: R.hard, report}));
}

// «За 600 шагов и 3 монеты должно получиться 120 очков».
if (mode === 'score600') {
  const hit = await hitOf();
  const found = [];
  for (let seed = 1; seed < 60 && found.length < 3; seed++) {
    const track = course(seed, 660);
    const r = sweep(track, hit, {to: 600, exact: true});
    if (!r.alive) continue;
    const three = [...r.frontier.values()].find(s => s.n === 3);
    if (!three) continue;
    const jumps = r.logOf(three);
    found.push({seed, jumps, client: playLikeClient(seed, jumps, 600), server: replay(seed, jumps, 600)});
  }
  console.log(JSON.stringify({version: R.version, coinPoints: R.coinPoints, found}));
}

// Сервер турнира из набора пакета (cup.mjs как есть) с этим же ядром: билет → заезд бота на зерне
// билета → finish. Счёт клиента и счёт сервера должны совпасть; подправленный счёт сервер не берёт.
if (mode === 'cup') {
  const kit = rest[0], T = Number(rest[1] || 9000);
  const kitCore = await readFile(join(kit, 'public', 'core.mjs'), 'utf8'), mine = await readFile(corePath, 'utf8');
  const {Cup} = await import(pathToFileURL(join(kit, 'server', 'cup.mjs')).href);
  const config = JSON.parse(await readFile(join(kit, 'server', 'config.ambar.json'), 'utf8'));
  let now = Date.parse('2026-12-25T12:00:00+04:00');
  const order = {currency: 'AED', paid: true, cancelled: false, status: 'delivered', amountFils: 30000, paidFils: 30000,
    refundedFils: 0, acceptedAt: now - 3600000, completedAt: now - 1800000};
  const adapter = {identify: () => 'rider', ordersFor: async keys => new Map(keys.map(k => [k, [order]]))};
  const cup = new Cup({filename: ':memory:', config, adapter, clock: () => now});
  const hit = await hitOf();
  const out = {sameCore: kitCore === mine, rules: R.version, runs: []};
  try {
    await cup.sync('rider');
    for (const [kind, ticks] of [['ranked', T], ['ranked', 600], ['practice', 1200]]) {
      const ticket = cup.start('rider', {mode: kind});
      const track = course(ticket.seed, ticks + 60);
      const r = sweep(track, hit, {to: ticks, goal: 'max'});
      const client = playLikeClient(ticket.seed, r.best.jumps, ticks);
      now += Math.ceil(ticks * 1000 / R.hz) + 2000;
      const lie = kind === 'ranked' && ticks === 600;
      const reply = await cup.finish('rider', {run: ticket.run, score: client.score + (lie ? R.coinPoints : 0), ticks: client.ticks, jumps: r.best.jumps});
      out.runs.push({kind, ticks, ticketRules: ticket.rules, counted: ticket.counted, client: {score: client.score, coins: client.coins, dead: client.dead},
        sent: client.score + (lie ? R.coinPoints : 0), accepted: reply.accepted, reason: reply.reason ?? null, serverScore: reply.score ?? null, best: reply.best ?? null});
      now += 1000;
    }
    const me = cup.load('rider').me;
    out.board = {best: me.best, place: me.place, runs: me.runs, practiceBest: me.practiceBest};
    out.verify = cup.verify(cup.player('rider').winningRun);
  } finally { cup.close(); }
  console.log(JSON.stringify(out));
}

// Превью: высота ездока по отрезкам — прыжок через препятствие и отдельный прыжок к монете.
if (mode === 'scenes') {
  const dir = rest[0];
  const {lobbyScene} = await import(pathToFileURL(join(dir, 'scenes.mjs')).href);
  const {heroCoin} = await import(pathToFileURL(join(dir, 'art.mjs')).href);
  const speed = 600 / 3.2, lift = (n, phase) => lobbyScene({}, (n * 600 + phase) / speed, 195, false).heroLift;
  const rows = [];
  for (let n = 0; n < 200; n++) rows.push({n, on: !!heroCoin.on(n), top: lift(n, 250), coin: lift(n, heroCoin.at),
    before: lift(n, heroCoin.at - heroCoin.half - 2), after: lift(n, Math.min(598, heroCoin.at + heroCoin.half + 2)), ground: lift(n, 60)});
  console.log(JSON.stringify({at: heroCoin.at, half: heroCoin.half, height: heroCoin.height, rows}));
}
'''

FAIL, ТИХО, пунктов = [], [False], [0]


def eq(имя, дали, ждём):
    пунктов[0] += 1
    ок = дали == ждём
    if not ок: FAIL.append(имя)
    if not ТИХО[0] or not ок:
        if not ТИХО[0]: print(("  ok  " if ок else "  FAIL") + " " + имя + ("" if ок else f": {дали!r} вместо {ждём!r}"))


def node(js, игра, режим, *доп, срок=300):
    r = subprocess.run(["node", js, os.path.join(игра, "core.mjs"), режим, *map(str, доп)],
                       capture_output=True, text=True, timeout=срок)
    if r.returncode != 0:
        raise RuntimeError(f"node {режим}: код {r.returncode}: {(r.stderr or r.stdout)[-400:]}")
    return json.loads(r.stdout)


def читать(игра, имя):
    return open(os.path.join(игра, имя), encoding="utf-8").read()


def прогон(игра, js, заезды=True):
    # ── А. правила ──
    if not ТИХО[0]: print("── А. Правила ──")
    М = node(js, игра, "course", 12000)
    eq("А1 версия правил 2", М["version"], 2)
    eq("А2 за монету 20 очков", М["coinPoints"], 20)
    eq("А3 за секунду езды 6 очков", (М["hz"] / М["tickPoints"], М["hz"], М["tickPoints"]), (6.0, 60, 10))
    eq("А4 настроек стартового ряда, дуг и троек в правилах нет", М["oldKeys"], [])

    # ── Б. трассы прежние ──
    if not ТИХО[0]: print("── Б. Трассы: препятствия те же, что у прежнего ядра ──")
    О = node(js, игра, "fingerprint", 12000)
    строка = "".join(f"{t['seed']}:{t['n']}:{t['sha']};" for t in О["tracks"])
    eq("Б1 сто трасс по 12 000 шагов: типы, размеры, шаг появления и координаты препятствий прежние",
       (len(О["tracks"]), sum(t["n"] for t in О["tracks"]), hashlib.sha256(строка.encode()).hexdigest()[:32]),
       (100, 17877, ПРЕЖНИЕ_ТРАССЫ))
    eq("Б2 три трассы поимённо (зёрна 0, 7 и наибольшее)",
       {t["seed"]: (t["n"], t["sha"]) for t in О["tracks"] if t["seed"] in ПРЕЖНИЕ_ПРИМЕРЫ}, ПРЕЖНИЕ_ПРИМЕРЫ)

    # ── В. монеты ──
    if not ТИХО[0]: print("── В. Монеты: расписание, сколько видно, запас до препятствий ──")
    eq("В1 на экране разом не больше двух монет", М["maxVisible"], 2)
    eq("В2 рядов нет: соседние монеты ближе 54 шагов не стоят на одной высоте", М["rows"], 0)
    eq("В3 до старта на дороге не больше одной монеты (стартового ряда нет)", М["openingMax"] <= 1, True)
    eq("В4 запас до препятствий с обеих сторон у каждой монеты, с препятствиями за краем экрана", (М["badClear"], М["examples"]), (0, []))
    eq("В5 высоты только из трёх слоёв: с дороги, с прыжка, с двойного", (М["badHeight"], М["low"] > 0, М["air"] > 0, М["boost"] > 0), (0, True, True, True))
    eq("В6 монета приходит под ездока ровно на своём шаге", М["badArrive"], 0)
    eq("В7 между соседними монетами не меньше 21 шага, в поле сбора — по одной", (М["minGapTicks"] >= 21, М["twoLive"]), (True, 0))
    eq("В8 первая монета — не раньше 47-го шага и не позже 68-го", (М["firstAtMin"] >= 47, М["firstAtMax"] <= 68), (True, True))
    eq("В9 монеты есть на каждой трассе: за 12 000 шагов от 100 до 250", (М["perRunMin"] >= 100, М["perRunMax"] <= 250), (True, True))

    # ── Г. заезды ──
    if not ТИХО[0]: print("── Г. Заезды: со сбором и с пропуском, клиент и сервер ──")
    Ш = node(js, игра, "score600")
    eq("Г1 600 шагов и 3 монеты дают 120 очков — у клиента и у серверного повтора",
       (len(Ш["found"]) >= 1, sorted({(f["client"]["score"], f["client"]["coins"], f["client"]["ticks"], f["client"]["dead"],
                                       f["server"]["score"], f["server"]["coins"]) for f in Ш["found"]})),
       (True, [(120, 3, 600, False, 120, 3)]))
    if заезды:
        З = node(js, игра, "bots", 9000, "7,17")
        for row in З["report"]:
            з, mx, mn = row["seed"], row["max"], row["min"]
            eq(f"Г2 зерно {з}: со сбором взяты все монеты, ездок цел все 9 000 шагов",
               (mx.get("alive"), mx.get("coins") == row["total"], row["total"] > 50, mx.get("model")), (True, True, True, True))
            eq(f"Г3 зерно {з}: с пропуском не взята ни одна монета, ездок цел",
               (mn.get("alive"), mn.get("coins"), mn.get("model")), (True, 0, True))
            eq(f"Г4 зерно {з}: потолок скорости пройден", (mx["client"]["maxSpeed"], З["cap"], З["ramp"] < 9000, З["hard"] < 9000), (8, 8, True, True))
            eq(f"Г5 зерно {з}: счёт пошагового клиента и серверного повтора совпал, со сбором и с пропуском",
               (mx["same"], mn["same"], mx["client"]["score"] == mx["server"]["score"], mn["client"]["score"]), (True, True, True, 900))
            eq(f"Г6 зерно {з}: счёт = шаги/10 + монеты·20", (mx["formula"], mn["formula"],
               mx["client"]["score"]), (True, True, 900 + 20 * mx["coins"]))

    # ── Д. подсказки ──
    if not ТИХО[0]: print("── Д. Подсказки RU и EN ──")
    игра_текст = читать(игра, "game.mjs")
    eq("Д1 числа «15» про монету в подсказках нет", [s for s in ("ещё 15", "15 per coin") if s in игра_текст], [])
    eq("Д2 очки за монету — из общей настройки, RU и EN, в правилах турнира и в «Как играть»",
       [игра_текст.count(s) for s in ("монета ещё '+RULES.coinPoints+'.", "of riding and '+RULES.coinPoints+' per coin.",
                                      "за монету ещё '+RULES.coinPoints+'.'", "per second and '+RULES.coinPoints+' per coin.'")], [1, 1, 1, 1])
    eq("Д3 настройка та же, что считает очки: игра берёт RULES из ядра", "import {RULES} from './core.mjs';" in игра_текст, True)

    # ── Е. превью ──
    if not ТИХО[0]: print("── Е. Превью: одна монета на свободном участке ──")
    арт = читать(игра, "art.mjs")
    eq("Е1 дуги из пяти и тройки в превью нет", [s for s in ("250+(i-2)*47", "446+(i-5)*46", "((at-250)/121)**2") if s in арт], [])
    П = node(js, игра, "scenes", игра)
    с, без = [r for r in П["rows"] if r["on"]], [r for r in П["rows"] if not r["on"]]
    eq("Е2 монета есть не на каждом отрезке: из 200 — от 80 до 180 с монетой", (80 <= len(с) <= 180, len(с) + len(без)), (True, 200))
    eq("Е3 монета — на свободном участке за препятствием, её прыжок кончается до конца отрезка",
       (П["at"] - П["half"] > 250 + 121, П["at"] + П["half"] < 600), (True, True))
    eq("Е4 прыжок через препятствие цел на всех отрезках", sorted({round(r["top"], 2) for r in П["rows"]}), [51.09])
    eq("Е5 на отрезке с монетой — отдельный прыжок: до и после него ездок на земле",
       sorted({(r["coin"] > 20, r["coin"] < r["top"], r["before"], r["after"], r["ground"]) for r in с}), [(True, True, 0, 0, 0)])
    eq("Е6 на отрезке без монеты второго прыжка нет", sorted({(r["coin"], r["before"], r["after"]) for r in без}), [(0, 0, 0)])
    eq("Е7 монета стоит на вершине своего прыжка: высота прыжка = доля высоты большого",
       sorted({round(r["coin"] / r["top"], 6) for r in с}), [round(П["height"], 6)])


def кит(js):
    """Сервер турнира из набора пакета с ядром репозитория."""
    print("── Ж. Сервер турнира из набора пакета ──")
    with tempfile.TemporaryDirectory() as tmp:
        for имя in ("server", "ambar-auth", "public"):
            shutil.copytree(os.path.join(НАБОР, имя), os.path.join(tmp, имя),
                            ignore=shutil.ignore_patterns("*.sqlite*", "node_modules"))
        shutil.copyfile(os.path.join(ИГРА, "core.mjs"), os.path.join(tmp, "public", "core.mjs"))
        К = node(js, os.path.join(tmp, "public"), "cup", tmp, 9000)
    длинный, подправлен, свободный = К["runs"]
    eq("Ж1 у сервера то же ядро, билет несёт версию правил 2", (К["sameCore"], {r["ticketRules"] for r in К["runs"]}), (True, {2}))
    eq("Ж2 зачётный заезд длиннее 8 192 шагов принят, счёт сервера = счёту клиента",
       (длинный["counted"], длинный["accepted"], длинный["serverScore"] == длинный["client"]["score"], длинный["ticks"] > 8192), (True, True, True, True))
    eq("Ж3 подправленный на одну монету счёт сервер не берёт", (подправлен["accepted"], подправлен["reason"]), (False, "mismatch"))
    eq("Ж4 свободный заезд принят с тем же счётом и в зачёт не идёт",
       (свободный["counted"], свободный["accepted"], свободный["serverScore"] == свободный["client"]["score"]), (False, True, True))
    eq("Ж5 в таблице — счёт зачётного заезда, сервер сам перепроверил победный заезд",
       (К["board"]["best"], К["board"]["place"], К["verify"]["score"], К["verify"]["coins"]),
       (длинный["client"]["score"], 1, длинный["client"]["score"], длинный["client"]["coins"]))


# ── К. чуткость: (имя, файл, было, стало, с какой буквы должен провалиться пункт, гонять ли заезды) ──
ПОРЧИ = [
    ("за монету снова 15 очков", "core.mjs", "coinPoints: 20,", "coinPoints: 15,", "АГ", False),
    ("версия правил осталась 1", "core.mjs", "  version: 2,", "  version: 1,", "А", False),
    ("в правила вернулась настройка стартового ряда", "core.mjs", "  coinHorizon: 458,", "  opening: [235, 280, 325], coinHorizon: 458,", "А", False),
    ("у трассы сбит счёт случайных чисел: прежний запасной бросок убран", "core.mjs", "  if (!high && gap >= 81) s.random();\n", "", "Б", False),
    ("монетам разрешено стоять втроём на экране", "core.mjs", "worldX - p.xPrev2 <= R.width + R.coinSize", "worldX - p.xPrev2 <= 0", "В", False),
    ("ряд монет на одной высоте разрешён", "core.mjs", "    if (gap < 54 && Math.abs(y - p.height) < 21) continue;\n", "", "В", False),
    ("запас до уже стоящих препятствий не проверяется", "core.mjs", "    if (middle >= left && middle <= right) return false;\n", "", "В", False),
    ("следующее препятствие за краем экрана не учитывается", "core.mjs", "  if (s.nextCenter - s.distance <= right) return false;\n", "", "В", False),
    ("стартовый ряд из трёх монет вернулся", "core.mjs", "    obstacles: [], pickups: []\n", "    obstacles: [], pickups: [235, 280, 325].map(x => ({x, y: 34}))\n", "В", False),
    ("монета выше досягаемого", "core.mjs", "        y = 269 + Math.floor(height * 11);", "        y = 520 + Math.floor(height * 11);", "ВГ", True),
    ("монету нельзя пропустить: поле сбора во всю высоту", "core.mjs", "c.y > cy - R.collectY && c.y < cy + R.collectY) {", "c.y > cy - 900 && c.y < cy + 900) {", "Г", True),
    ("в подсказке снова число 15", "game.mjs", "монета ещё '+RULES.coinPoints+'.", "монета ещё 15.", "Д", False),
    ("в английской подсказке снова число 15", "game.mjs", "per second and '+RULES.coinPoints+' per coin.'", "per second and 15 per coin.'", "Д", False),
    ("в превью монета на каждом отрезке", "art.mjs", "on:n=>(Math.imul(n,0x9E3779B1)>>>28)<11", "on:n=>true", "Е", False),
    ("в превью нет отдельного прыжка к монете", "scenes.mjs", "const hop=heroCoin.on(segment)&&Math.abs(phase-heroCoin.at)<heroCoin.half;", "const hop=false;", "Е", False),
    ("в превью монета стоит над препятствием", "art.mjs", "heroCoin=Object.freeze({at:484,", "heroCoin=Object.freeze({at:250,", "Е", False),
]


def порчи(js):
    print("── К. Чуткость ──")
    пойманы = 0
    for имя, файл, было, стало, буквы, заезды in ПОРЧИ:
        with tempfile.TemporaryDirectory() as tmp:
            игра = os.path.join(tmp, "delivery-run")
            os.mkdir(игра)
            for n in os.listdir(ИГРА):
                if n.endswith(".mjs"): shutil.copyfile(os.path.join(ИГРА, n), os.path.join(игра, n))
            текст = читать(игра, файл)
            assert текст.count(было) == 1, f"порча «{имя}»: текст для подмены найден {текст.count(было)} раз"
            open(os.path.join(игра, файл), "w", encoding="utf-8").write(текст.replace(было, стало))
            было_провалов, было_пунктов = list(FAIL), пунктов[0]
            del FAIL[:]
            ТИХО[0] = True
            обрыв = ""
            try: прогон(игра, js, заезды=заезды)
            except Exception as e: обрыв = f"{type(e).__name__}: {str(e)[:160]}"   # noqa: BLE001
            ТИХО[0] = False
            упали = list(FAIL)
            FAIL[:] = было_провалов
            пунктов[0] = было_пунктов
        своя = [п for п in упали if п[:1] in буквы]
        ок = bool(своя) and not обрыв
        пойманы += ок
        print(("  ok  " if ок else "  FAIL") + f" порча «{имя}»: " +
              (f"обрыв вместо провала — {обрыв}" if обрыв else f"провалено пунктов {len(упали)}" + (f", первый: {своя[0][:60]}" if своя else " — своего среди них нет")))
    if пойманы != len(ПОРЧИ): FAIL.append("не все порчи пойманы")
    return пойманы


def всё():
    with tempfile.TemporaryDirectory() as tmp:
        js = os.path.join(tmp, "dr_coins_check.mjs")
        open(js, "w", encoding="utf-8").write(JS)
        прогон(ИГРА, js)
        if НАБОР: кит(js)
        else: print("── Ж. Сервер турнира из набора пакета: набор не дан (AMBAR_DR_KIT), раздел пропущен ──")
        пойманы = None if БЕЗ_ПОРЧ else порчи(js)
    if FAIL:
        print(f"ПРОВАЛЕНО — {len(FAIL)}: " + "; ".join(FAIL)); sys.exit(1)
    print(f"ВСЁ СОШЛОСЬ — пунктов {пунктов[0]}" + ("" if пойманы is None else f", порч {пойманы} из {len(ПОРЧИ)}, все пойманы"))


всё()
