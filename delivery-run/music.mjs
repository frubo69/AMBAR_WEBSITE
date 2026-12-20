// Midnight Express • original AMBAR holiday chiptune · 150 BPM · C major.
// One eighth per token. "-" sustains the previous note, "." leaves space.
// A / A' / B / B' / A / turnaround. The last G7 leads back to the opening C.
const SCORE = [
  ['C',  'G4 C5 E5 - D5 C5 . G4'],
  ['F',  'A4 C5 F5 - E5 - C5 .'],
  ['Am', 'E5 D5 C5 - . A4 E4 G4'],
  ['G',  'A4 - G4 D5 B4 - . D5'],
  ['C',  'G4 C5 E5 - G5 E5 D5 C5'],
  ['Dm', 'A4 - D5 F5 E5 D5 . A4'],
  ['G7', 'B4 D5 G5 - F5 D5 B4 D5'],
  ['C',  'C5 - - . . G4 A4 B4'],

  ['Am', 'C5 - E5 . A5 - G5 E5'],
  ['Em', 'B4 - D5 . G5 - E5 D5'],
  ['F',  'C5 A4 . C5 F5 - E5 C5'],
  ['G',  'D5 - - B4 G4 . A4 B4'],
  ['Am', 'C5 - E5 . A5 - C6 A5'],
  ['Em', 'G5 - E5 . B4 D5 G5 -'],
  ['Dm', 'F5 E5 D5 C5 A4 - C5 D5'],
  ['G7', 'B4 - - . D5 . F5 .'],

  ['C',  'G4 C5 E5 - D5 C5 . G4'],
  ['F',  'A4 C5 F5 - E5 - C5 .'],
  ['Am', 'E5 D5 C5 - . A4 E4 G4'],
  ['G',  'A4 - G4 D5 B4 - . D5'],
  ['F',  'C5 F5 A5 - G5 F5 E5 C5'],
  ['C',  'G4 - C5 E5 G5 - E5 C5'],
  ['Dm', 'F5 . E5 D5 A4 C5 D5 F5'],
  ['G7', 'G5 - D5 B4 . D5 . B4']
];

// Root, fifth, upper voicing for the upbeats and bell responses.
const CHORDS = {
  C: [36,43,60,64,67], Am: [33,40,57,60,64], Em: [40,47,59,64,67],
  F: [41,48,57,60,65], G: [43,38,59,62,67], Dm: [38,45,57,62,65], G7: [43,38,59,62,65]
};

export function writeMusic(ctx, rate = 22050) {
  const eighth = rate * .2;
  const track = ctx.createBuffer(1, Math.round(SCORE.length * 8 * eighth), rate);
  const pcm = track.getChannelData(0);
  // Voices are built once per pitch and articulation. The audio thread only
  // streams a single loop, with no scheduling on animation frames.
  const voices = new Map();
  const wave = new Float32Array(1024);
  for (let i = 0; i < 1024; i++) wave[i] = Math.sin(i * Math.PI / 512);
  function voice(kind, key, len) {
    const id = kind * 1024 + key * 4 + len;
    if (voices.has(id)) return voices.get(id);
    const duration = [.2 * len - .018, .54, .157, .113, .126, .092, .119][kind];
    const a = new Float32Array(Math.round(rate * duration));
    const inc = 1024 * 440 * 2 ** ((key - 69) / 12) / rate;
    const attack = 1 / (rate * (kind < 4 ? .004 : .001));
    let phase = 0, noise = 19777, prev = 0, low = 0;
    for (let i = 0; i < a.length; i++) {
      const p = i / a.length, t = 1 - p, envelope = Math.min(1, i * attack);
      const k = phase | 0;
      const s = wave[k & 1023];
      let tone;
      if (kind === 0) {
        // Short warm pulse with a triangle body. A barely audible vibrato
        // blooms on sustained notes.
        tone = (.64 * s + .29 * wave[2*k & 1023] + .17 * wave[3*k & 1023] +
                .095 * wave[5*k & 1023] + .068 * wave[9*k & 1023]) *
               (.56 + .44 * t*t) * Math.min(1, 7*t);
        phase += inc * (1 + .003 * p * wave[(i * 5400 / rate) & 1023]);
      } else if (kind === 1) {
        // Short, inharmonic glockenspiel overtones decay before the root.
        tone = t*t * (.71 * s + t * (.23 * wave[2.01*phase & 1023] +
                .15 * wave[3.43*phase & 1023]));
        phase += inc;
      } else if (kind === 2) {
        const tri = Math.round((1 - Math.abs((k & 1023) - 512) / 256) * 8) / 8;
        tone = (.76 * tri + .18 * wave[2*k & 1023] + .12 * wave[3*k & 1023]) *
               (.58 + .42 * t) * Math.min(1, t * 7);
        phase += inc;
      } else if (kind === 3) {
        tone = t*t * (.64*s + .25*wave[3*k & 1023] + .1*wave[5*k & 1023]);
        phase += inc;
      } else if (kind === 4) {
        tone = s * t*t;
        phase += 1024 * (58 + 95 * t*t*t*t*t*t) / rate;
      } else {
        noise = (Math.imul(noise, 1664525) + 1013904223) | 0;
        const n = noise / 2147483648;
        low += .45 * (n - low);
        if (kind === 5) {
          tone = t*t*t * (.96 * low + .32 * s + .15 * (n - prev));
        } else {
          // Twin jingles, struck a fraction apart on the offbeat.
          const hit = t*t + (p > .26 ? .45 * Math.min(1, (p-.26)*40) * t : 0);
          tone = hit * (.25*(n-prev) + .28*s + .25*wave[1.397*phase & 1023] +
                         .21*wave[1.912*phase & 1023] + .13*wave[2.167*phase & 1023]);
        }
        prev = n;
        phase += inc;
      }
      a[i] = tone * envelope;
    }
    voices.set(id, a);
    return a;
  }

  // Keep release tails across the loop boundary. No fading the entire mix
  // between phrases and no accumulating fractional timing error.
  function put(beat, kind, key, level, len = 1) {
    const a = voice(kind, key, len);
    const start = Math.round(beat * eighth) % pcm.length;
    const n = Math.min(a.length, pcm.length - start);
    for (let i = 0; i < n; i++) pcm[start+i] += a[i] * level;
    for (let i = n; i < a.length; i++) pcm[i-n] += a[i] * level;
  }
  SCORE.forEach(([name, phrase], bar) => {
    const chord = CHORDS[name], notes = phrase.split(' ');
    const bridge = bar >= 8 && bar < 16, reprise = bar >= 16;
    const fill = bar % 4 === 3;
    const down = 8 * bar;
    for (let i = 0; i < 8; i++) {
      const beat = down + i + (i % 2 ? .052 : 0);
      const token = notes[i];
      if (token !== '-' && token !== '.') {
        const key = 12 * (+token[1]+1) + 'C D EF G A B'.indexOf(token[0]);
        let len = 1;
        while (notes[i+len] === '-') len++;
        put(beat, 0, key, bridge ? .135 : .17, len);
        put(beat+1.5, 0, key, .019, len);
        if (len > 1 || (i === 0 && bar % 2 === 0)) {
          put(beat, 1, key + (key < 79 ? 12 : 0), bridge ? .088 : .064);
        }
      } else if (token === '.' || (bridge && token === '-' && i % 2 === 1)) {
        put(beat, 1, chord[2 + (bar+i)%3] + 12, .069);
      }
      if (i % 2 === 0) {
        const bass = i === 6 && fill ? CHORDS[SCORE[(bar+1)%SCORE.length][0]][0] - 1
                   : chord[(i>>1) % 2] + (i === 4 && bridge ? 12 : 0);
        put(beat, 2, bass, .164);
        if (i % 4 === 0) put(beat, 4, 0, .137);
        else put(beat, 5, 53, .126);
      } else {
        for (let j = 2; j < 5; j++) put(beat, 3, chord[j], .054);
        if (reprise && (i === 3 || i === 7)) put(beat+.5, 1, chord[3] + 12, .035);
      }
      if (i % 2 || !bridge) put(beat, 6, i%2 ? 104 : 103, i%2 ? .052 : .027);
    }
    if (fill) {
      put(down+6.52, 5, 55, .068);
      put(down+7.52, 5, 60, .060);
    }
  });
  return track;
}
