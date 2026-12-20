// ═══════════════════════════════════════════════════════════════════════════
// HELLFIRE — audio engine: procedural music + synthesized SFX (Web Audio API)
// Zero dependencies, zero assets. Everything is synthesized at runtime.
//
//   import { audio } from './audio.js';
//   audio.init();                    // from a click/tap handler
//   audio.music('vaults'); audio.setIntensity(1); audio.sfx('hit', { pan: -0.3 });
//
// Layout:  1 utils · 2 buffers (noise/IR/drum kit/plucks) · 3 graph · 4 instruments
//          5 compositions · 6 compiler · 7 sequencer · 8 SFX · 9 public API
// ═══════════════════════════════════════════════════════════════════════════

// ───────────────────────────── 1. utilities ────────────────────────────────
const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
const lerp = (a, b, x) => a + (b - a) * x;
const rnd = (a, b) => a + Math.random() * (b - a);
const mtof = (m) => 440 * Math.pow(2, (m - 69) / 12);
const PC = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
function noteToMidi(s) {
  const m = /^([a-g])([#b]?)(\d)$/.exec(s);
  if (!m) return null;
  return 12 * (+m[3] + 1) + PC[m[1]] + (m[2] === '#' ? 1 : m[2] === 'b' ? -1 : 0);
}
const W = typeof window !== 'undefined' ? window : {};
const AC = W.AudioContext || W.webkitAudioContext || null;
const OAC = W.OfflineAudioContext || W.webkitOfflineAudioContext || null;

const LOOKAHEAD = 0.15;   // seconds scheduled ahead of ctx.currentTime
const TICK_MS = 25;       // scheduler interval
const SFX_MIN_GAP = 35;   // ms between two starts of the same sfx
const SFX_MAX_VOICES = 24;
const LIMITER_MAKEUP = 1.27;

// ───────────────────── 2. pre-rendered buffers (manual DSP) ────────────────
function biquad(d, type, fc, q, sr) {            // in-place RBJ biquad
  const w = (2 * Math.PI * Math.min(fc, sr * 0.45)) / sr, c = Math.cos(w), al = Math.sin(w) / (2 * q);
  const a0 = 1 + al, a1 = -2 * c, a2 = 1 - al;
  let b0, b1, b2;
  if (type === 'lp') { b1 = 1 - c; b0 = b2 = b1 / 2; }
  else if (type === 'hp') { b1 = -(1 + c); b0 = b2 = (1 + c) / 2; }
  else { b0 = al; b1 = 0; b2 = -al; }
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < d.length; i++) {
    const x = d[i], y = (b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0;
    x2 = x1; x1 = x; y2 = y1; y1 = y; d[i] = y;
  }
  return d;
}

function makeNoise(ctx, seconds) {
  const n = Math.floor(ctx.sampleRate * seconds), buf = ctx.createBuffer(1, n, ctx.sampleRate), d = buf.getChannelData(0);
  for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
  return buf;
}

function makeImpulse(ctx, seconds) {             // dark-tailed stereo hall
  const sr = ctx.sampleRate, n = Math.floor(sr * seconds), buf = ctx.createBuffer(2, n, sr), pre = Math.floor(sr * 0.012);
  for (let ch = 0; ch < 2; ch++) {
    const d = buf.getChannelData(ch);
    let lp = 0;
    for (let i = pre; i < n; i++) {
      const t = (i - pre) / sr, x = t / seconds;
      const a = 0.75 * Math.exp(-t * 9) + 0.12;   // tail gets darker over time
      lp += a * ((Math.random() * 2 - 1) - lp);
      d[i] = lp * Math.exp(-t * 3.2) * (1 - x) * (1 - x);
    }
  }
  return buf;
}

// Drum kit: every hit is rendered once with plain math, then just played back.
function makeKit(ctx) {
  const sr = ctx.sampleRate, kit = {};
  const E = (a, k) => (t) => a * Math.exp(-t * k);
  const sweep = (d, f0, f1, k, env) => {          // sine with exponential pitch drop
    let ph = 0;
    for (let i = 0; i < d.length; i++) { const t = i / sr; ph += (2 * Math.PI * (f1 + (f0 - f1) * Math.exp(-t * k))) / sr; d[i] += Math.sin(ph) * env(t); }
  };
  const nz = (d, type, fc, q, env) => {           // filtered noise burst
    const x = new Float32Array(d.length);
    for (let i = 0; i < x.length; i++) x[i] = Math.random() * 2 - 1;
    biquad(x, type, fc, q, sr);
    for (let i = 0; i < x.length; i++) d[i] += x[i] * env(i / sr);
  };
  const mk = (name, dur, fn, drive) => {
    const n = Math.floor(dur * sr), buf = ctx.createBuffer(1, n, sr), d = buf.getChannelData(0), fade = Math.floor(sr * 0.01);
    fn(d);
    let pk = 1e-6;
    for (let i = 0; i < n; i++) { if (drive) d[i] = Math.tanh(d[i] * drive); pk = Math.max(pk, Math.abs(d[i])); }
    for (let i = 0; i < n; i++) d[i] *= (0.9 / pk) * Math.min(1, (n - i) / fade);
    kit[name] = buf;
  };
  mk('kick', 0.42, (d) => { sweep(d, 170, 47, 32, E(1, 7.5)); nz(d, 'lp', 3500, 0.7, E(0.35, 180)); }, 1.8);
  mk('snare', 0.3, (d) => { sweep(d, 270, 185, 40, E(0.55, 24)); nz(d, 'hp', 1700, 0.7, E(0.8, 17)); nz(d, 'bp', 4200, 1, E(0.5, 30)); }, 1.4);
  mk('hat', 0.09, (d) => nz(d, 'hp', 7800, 0.9, E(1, 65)));
  mk('ohat', 0.45, (d) => nz(d, 'hp', 7000, 0.9, E(1, 9)));
  mk('crash', 1.7, (d) => { nz(d, 'hp', 4200, 0.6, E(1, 2.6)); nz(d, 'bp', 8800, 2, E(0.6, 4)); nz(d, 'bp', 3100, 4, E(0.4, 7)); });
  mk('ride', 0.8, (d) => { for (const f of [2957, 4521, 5903, 7411]) sweep(d, f, f, 1, E(0.22, 6)); nz(d, 'hp', 8000, 1, E(0.5, 45)); });
  mk('tom', 0.5, (d) => { sweep(d, 210, 108, 14, E(1, 8)); nz(d, 'lp', 1500, 0.7, E(0.25, 60)); }, 1.3);
  mk('clap', 0.3, (d) => nz(d, 'bp', 1300, 1.1, (t) => Math.exp(-t * 22) * 0.5 + [0, 0.011, 0.023].reduce((s, o) => s + (t >= o ? Math.exp(-(t - o) * 160) : 0), 0)));
  mk('rim', 0.07, (d) => { sweep(d, 1750, 1750, 1, E(0.6, 90)); sweep(d, 930, 930, 1, E(0.4, 70)); nz(d, 'hp', 5000, 0.7, E(0.3, 220)); });
  mk('dum', 0.5, (d) => { sweep(d, 135, 72, 25, E(1, 10)); nz(d, 'lp', 700, 0.7, E(0.3, 55)); }, 1.2);
  mk('tek', 0.15, (d) => { sweep(d, 480, 410, 30, E(0.7, 38)); sweep(d, 930, 900, 30, E(0.3, 50)); nz(d, 'hp', 3000, 0.7, E(0.35, 90)); });
  mk('shaker', 0.1, (d) => nz(d, 'bp', 6500, 1.5, (t) => (1 - Math.exp(-t * 400)) * Math.exp(-t * 45)));
  mk('boom', 1.4, (d) => { sweep(d, 98, 44, 10, E(1, 3.2)); nz(d, 'lp', 420, 0.7, E(0.5, 26)); }, 1.6);
  return kit;
}
// lane char → [buffer, playbackRate, volume]
const LANES = {
  k: ['kick', 1, 1], s: ['snare', 1, 0.8], h: ['hat', 1, 0.42], o: ['ohat', 1, 0.36], c: ['crash', 1, 0.55], r: ['ride', 1, 0.38],
  t: ['tom', 1.5, 0.8], m: ['tom', 1.15, 0.85], l: ['tom', 0.85, 0.9], p: ['clap', 1, 0.6], i: ['rim', 1, 0.5],
  d: ['dum', 1, 0.9], e: ['tek', 1, 0.5], a: ['shaker', 1, 0.3], b: ['boom', 1, 1],
};

// Karplus-Strong plucked string, rendered at ~22 kHz per pitch and cached per track.
function pluckBuffer(G, midi, bright) {
  const key = midi + ':' + bright;
  let pb = G.plucks.get(key);
  if (pb) return pb;
  const sr = G.sr > 40000 ? G.sr / 2 : G.sr, f = mtof(midi), N = Math.max(2, Math.round(sr / f - 0.5));
  const dur = clamp(1.1 * Math.sqrt(220 / f), 0.45, 1.7), len = Math.floor(sr * dur);
  const buf = G.ctx.createBuffer(1, len, sr), d = buf.getChannelData(0), a = 0.2 + 0.75 * bright;
  let lp = 0, mean = 0;
  for (let i = 0; i < N; i++) { lp += a * ((Math.random() * 2 - 1) - lp); d[i] = lp; mean += lp / N; }
  for (let i = 0; i < N; i++) d[i] -= mean;
  d[N] = 0.5 * d[0];
  for (let i = N + 1; i < len; i++) d[i] = 0.4985 * (d[i - N] + d[i - N - 1]);
  let pk = 1e-6;
  for (let i = 0; i < len; i++) pk = Math.max(pk, Math.abs(d[i]));
  const fade = len * 0.25;
  for (let i = 0; i < len; i++) d[i] *= (0.9 / pk) * Math.exp((-i / sr) * 1.2) * Math.min(1, (len - i) / fade);
  pb = { buf, rate: f / (sr / (N + 0.5)) };
  G.plucks.set(key, pb);
  return pb;
}

// ─────────────────────────────── 3. graph ──────────────────────────────────
// instruments → channel → track.out → musicBus → duck ─┐
//                         sfx voices → sfxBus ─────────┼→ master → limiter → soft clip → out
//        (sends) musicRev/sfxRev → convolver, musicDel/sfxDel → delay ─┘
function shaperCurve(fn, n = 1025) {
  const c = new Float32Array(n);
  for (let i = 0; i < n; i++) c[i] = fn((i / (n - 1)) * 2 - 1);
  return c;
}
function buildGraph(ctx, musicVol, sfxVol, raw) {
  const G = { ctx, sr: ctx.sampleRate, live: 0, intensity: 0, plucks: new Map(), sfxEnds: [] };
  const gain = (v, to) => { const g = ctx.createGain(); g.gain.value = v; if (to) g.connect(to); return g; };
  G.gain = gain;
  // output: compressor as limiter, then a soft clipper that can never exceed 0.95.
  // The clipper is linear below 0.8; its input is pre-scaled by 0.5 so the curve covers ±2.
  // LIMITER_MAKEUP undoes the compressor's built-in makeup gain (spec-defined, ≈ +2.1 dB for these settings).
  const clip = ctx.createWaveShaper();
  clip.curve = shaperCurve((u) => { const x = u * 2, a = Math.abs(x); return a <= 0.8 ? x : Math.sign(x) * (0.8 + 0.15 * Math.tanh((a - 0.8) / 0.15)); }, 4097);
  clip.connect(ctx.destination);
  const pre = gain(0.5 / LIMITER_MAKEUP, clip);
  const lim = ctx.createDynamicsCompressor();
  lim.threshold.value = -5; lim.knee.value = 4; lim.ratio.value = 16; lim.attack.value = 0.003; lim.release.value = 0.14;
  lim.connect(pre);
  G.master = gain(0.8, raw ? ctx.destination : lim);
  G.duck = gain(1, G.master);
  G.musicBus = gain(musicVol, G.duck);
  G.sfxBus = gain(sfxVol, G.master);
  // shared reverb
  const rev = ctx.createConvolver();
  rev.buffer = makeImpulse(ctx, 2.0);
  rev.connect(gain(0.9, G.master));
  G.musicRev = gain(musicVol, rev);
  G.sfxRev = gain(sfxVol, rev);
  // shared feedback delay (tempo-synced by the current track)
  G.delay = ctx.createDelay(1.5);
  G.delay.delayTime.value = 0.33;
  const damp = ctx.createBiquadFilter();
  damp.type = 'lowpass'; damp.frequency.value = 2600;
  G.delay.connect(damp); damp.connect(gain(0.36, G.delay)); damp.connect(gain(0.8, G.master)); damp.connect(gain(0.25, rev));
  G.musicDel = gain(musicVol, G.delay);
  G.sfxDel = gain(sfxVol, G.delay);
  // shared buffers / curves
  G.noise = makeNoise(ctx, 2);
  G.kit = makeKit(ctx);
  G.distCurve = shaperCurve((x) => Math.tanh(x * 3));
  G.warmCurve = shaperCurve((x) => Math.tanh(x * 1.5) / Math.tanh(1.5));
  return G;
}
// count live sources and drop per-note nodes as soon as the source ends
function track(G, src, node) {
  G.live++;
  src.onended = () => { G.live--; if (node) try { node.disconnect(); } catch (e) { /* already gone */ } };
}

// ──────────────────────────── 4. instruments ───────────────────────────────
// Each instrument: (G, P, ch, time, ev, tr) where ev = { n:[midi], d:steps, v:velocity, st:staccato }
const INST = {
  // detuned-saw pad; the channel insert shapes it (choir formants or lowpass)
  pad(G, P, ch, t, ev, tr) {
    const ctx = G.ctx, c = ch.c, dur = ev.d * P.step, att = Math.min(c.att || 0.5, dur * 0.6), rel = c.rel || 1;
    const g = ctx.createGain(), peak = (0.3 * ev.v) / Math.sqrt(ev.n.length), end = t + dur + rel * 1.6;
    g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(peak, t + att);
    g.gain.setTargetAtTime(0, t + dur, rel / 3);
    g.connect(ch.inp);
    let last;
    for (const n of ev.n) for (const det of [-8, 8]) {
      const o = ctx.createOscillator();
      o.type = c.wave || 'sawtooth'; o.frequency.value = mtof(n + tr); o.detune.value = det;
      if (ch.lfo) ch.lfo.connect(o.detune);
      o.connect(g); o.start(t); o.stop(end); last = o;
    }
    track(G, last, g);
  },
  // saw → resonant lowpass with a pluck envelope; opens up with intensity
  bass(G, P, ch, t, ev, tr) {
    const ctx = G.ctx, c = ch.c, dur = ev.d * P.step * (ev.st ? 0.55 : 0.92), cut = (c.cut || 400) * (1 + 1.5 * G.intensity);
    const o = ctx.createOscillator(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    o.type = c.wave || 'sawtooth'; o.frequency.value = mtof(ev.n[0] + tr);
    f.type = 'lowpass'; f.Q.value = 2.5;
    f.frequency.setValueAtTime(cut * 4, t); f.frequency.setTargetAtTime(cut, t, 0.06);
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(0.5 * ev.v, t + 0.005); g.gain.setTargetAtTime(0, t + dur, 0.025);
    o.connect(f); f.connect(g); g.connect(ch.inp);
    o.start(t); o.stop(t + dur + 0.16);
    track(G, o, g);
  },
  // two oscillators into the channel's drive → cab chain ("guitar" / hero lead)
  lead(G, P, ch, t, ev, tr) {
    const ctx = G.ctx, c = ch.c, full = ev.d * P.step, dur = ev.st ? Math.min(full, 0.11) : full * 0.94;
    const g = ctx.createGain(), att = c.att || 0.004, peak = (0.5 * ev.v) / ev.n.length;
    g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime(peak, t + att);
    if (ev.st) g.gain.setTargetAtTime(peak * 0.25, t + att, 0.035);   // palm mute
    g.gain.setTargetAtTime(0, t + Math.max(dur, att + 0.01), 0.018);
    g.connect(ch.inp);
    let last;
    for (const n of ev.n) {
      const f = mtof(n + tr), power = c.power && !ev.st && n < 56;
      for (let k = 0; k < 2; k++) {
        const o = ctx.createOscillator();
        o.type = k ? c.wave2 || 'sawtooth' : 'sawtooth';
        o.frequency.value = k ? (power ? f * 1.5 : f * (c.oct2 ? 2 : 1)) : f;
        o.detune.value = k ? 7 : -7;
        if (ch.lfo) ch.lfo.connect(o.detune);
        o.connect(g); o.start(t); o.stop(t + dur + 0.12); last = o;
      }
    }
    track(G, last, g);
  },
  // Karplus-Strong buffer playback (lute / harp / harpsichord depending on brightness)
  pluck(G, P, ch, t, ev, tr) {
    const ctx = G.ctx;
    for (const n of ev.n) {
      const pb = pluckBuffer(G, n + tr, ch.c.bright == null ? 0.5 : ch.c.bright);
      const s = ctx.createBufferSource(), g = ctx.createGain();
      s.buffer = pb.buf; s.playbackRate.value = pb.rate; g.gain.value = 0.7 * ev.v;
      s.connect(g); g.connect(ch.inp); s.start(t);
      track(G, s, g);
    }
  },
  // 2-operator FM bell
  bell(G, P, ch, t, ev, tr) {
    const ctx = G.ctx, c = ch.c, dec = c.dec || 2.2;
    for (const n of ev.n) {
      const f = mtof(n + tr), car = ctx.createOscillator(), mod = ctx.createOscillator(), mg = ctx.createGain(), g = ctx.createGain();
      car.frequency.value = f; mod.frequency.value = f * (c.ratio || 3.5);
      mg.gain.setValueAtTime(f * (c.index || 2), t); mg.gain.exponentialRampToValueAtTime(f * 0.05, t + dec * 0.6);
      g.gain.setValueAtTime(0, t); g.gain.linearRampToValueAtTime((0.4 * ev.v) / ev.n.length, t + 0.004); g.gain.exponentialRampToValueAtTime(0.0004, t + dec);
      mod.connect(mg); mg.connect(car.frequency); car.connect(g); g.connect(ch.inp);
      car.start(t); mod.start(t); car.stop(t + dec + 0.05); mod.stop(t + dec + 0.05);
      track(G, car, g);
    }
  },
  drums(G, P, ch, t, ev) {
    const L = LANES[ev.k], s = G.ctx.createBufferSource(), g = G.ctx.createGain();
    s.buffer = G.kit[L[0]]; s.playbackRate.value = L[1]; g.gain.value = L[2] * ev.v * rnd(0.92, 1);
    s.connect(g); g.connect(ch.inp); s.start(t);
    track(G, s, g);
  },
};

// ─────────────────────────── 5. compositions ───────────────────────────────
// Melodic parts are strings of tokens:  <pitch>[+<pitch>…][flags][:steps]
//   pitch "f#3", "bb2"; "-" is a rest; flags: ' staccato/palm-mute, ! accent, ? soft
//   "/2" sets the default length (in steps) for following tokens; "|" marks a bar line (checked by _validate)
// Drum parts are objects of lanes (see LANES): X accent, x hit, o ghost, . rest; `fill` replaces the last bar.
// A part shorter than its section loops. Steps are 16ths (bar:16) or triplet 8ths (bar:12).
const rep = (s, n) => (s + ' ').repeat(n).trim();
const oct = (s, d) => s.replace(/([a-g][#b]?)(\d)/g, (_, n, o) => n + (+o + d));
const once = (bars, bar = 16) => 'X' + '.'.repeat(bars * bar - 1);
const gal = (n) => rep(`${n}:2 ${n} ${n}`, 4);                               // gallop bar
const chug = (n) => rep(`${n}' ${n}' ${n}:2`, 3) + ` ${n}:2 ${n}:2`;          // palm-muted power-chord bar
const pump = (n) => rep(`${n}:3 ${n}:3 ${n}:2`, 2);                           // 3-3-2 bar
const x16 = (n) => rep(`${n}'`, 16);
const TRACKS = {};

// — title: D phrygian, slow and ominous —
TRACKS.title = (() => {
  const A = {
    bars: 8,
    drone: 'd2+a2:64',
    pad: 'd3+f3+a3:32 | eb3+g3+bb3:32 | d3+f3+a3:32 | c3+eb3+g3:16 | d3+f3+a3:16',
    pluck: `-:8 a4:2 d5:2 eb5:4 | d5:8 -:8 | -:8 g4:2 bb4:2 eb5:4 | d5:4 bb4:4 g4:8 |
            -:8 a4:2 d5:2 f5:4 | eb5:4 d5:4 a4:8 | -:4 c5:4 eb5:4 g4:4 | a4:8 d4:8`,
    perc: { b: once(4) },
  };
  const B = {
    bars: 8,
    drone: 'g2+d3:32 | bb2+f3:32 | eb2+bb2:32 | a2+eb3:16 | d2+a2:16',
    pad: 'g3+bb3+d4:32 | f3+bb3+d4:32 | eb3+g3+bb3:32 | eb3+a3+c4:16 | d3+a3+d4:16',
    pluck: `g4:2 bb4:2 d5:4 -:8 | c5:2 bb4:2 a4:4 g4:8 | f4:2 bb4:2 d5:4 -:8 | f5:4 eb5:2 d5:2 bb4:8 |
            eb5:6 d5:2 bb4:4 g4:4 | eb4:4 g4:4 bb4:8 | a4:4 c5:4 eb5:6 d5:2 | d5:16`,
    bell: '-:32 | d5:16 | -:48 | a5:16 | -:16',
    perc: { b: once(4), d: '........o.......' + '.'.repeat(48) },
  };
  return {
    bpm: 70, bar: 16, beat: 4, gain: 1, scale: 'd eb f g a bb c',
    ch: {
      drone: { inst: 'pad', vol: 0.7, cut: 420, att: 2.5, rel: 3, rev: 0.3 },
      pad: { inst: 'pad', vol: 0.95, choir: 1, att: 1.6, rel: 2.5, rev: 0.7, vib: 5 },
      pluck: { inst: 'pluck', vol: 1.1, bright: 0.45, rev: 0.6, del: 0.45 },
      bell: { inst: 'bell', vol: 0.5, rev: 0.8, del: 0.3 },
      perc: { inst: 'drums', vol: 0.5, rev: 0.5 },
    },
    sec: { A, B, A2: { ...A, bell: 'd5:16 | -:48 | a4:16 | -:32 | d6:16' } },
    order: 'A B A2 B', loop: 0,
  };
})();

// — hub: E natural minor, warm sanctuary —
TRACKS.hub = (() => {
  const arp = { em: 'e3 b3 e4 g4 b4 g4 e4 b3', c: 'c3 g3 c4 e4 g4 e4 c4 g3', g: 'g2 d3 g3 b3 d4 b3 g3 d3', d: 'd3 a3 d4 f#4 a4 f#4 d4 a3', am: 'a2 e3 a3 c4 e4 c4 a3 e3', bm: 'b2 f#3 b3 d4 f#4 d4 b3 f#3' };
  const tri = { em: 'e3+g3+b3:16', c: 'e3+g3+c4:16', g: 'd3+g3+b3:16', d: 'd3+f#3+a3:16', am: 'e3+a3+c4:16', bm: 'd3+f#3+b3:16' };
  const bs = { em: 'e2:10 b1:2 e2:4', c: 'c2:10 g1:2 c2:4', g: 'g1:10 d2:2 g1:4', d: 'd2:10 a1:2 d2:4', am: 'a1:10 e2:2 a1:4', bm: 'b1:10 f#2:2 b1:4' };
  const prog = (m, s) => s.split(' ').map((k) => m[k]).join(' | ');
  const pA = 'em c g d em c am bm', pB = 'c g am em c g d d';
  const perc = { d: 'X.......x.......', e: '..x...x.....x...', a: '..o...o...o...o.' };
  const A = {
    bars: 8, pluck: '/2 ' + prog(arp, pA), pad: prog(tri, pA), bass: prog(bs, pA), perc,
    lead: `b4:6 g4:2 e4:8 | -:4 e4:2 g4:2 c5:6 b4:2 | b4:4 a4:2 g4:2 d4:8 | -:4 d4:2 f#4:2 a4:8 |
           b4:6 g4:2 e5:8 | -:4 e5:2 d5:2 c5:4 g4:4 | a4:4 c5:2 b4:2 a4:4 e4:4 | f#4:8 d4:4 f#4:4`,
  };
  const B = {
    bars: 8, pluck: '/2 ' + prog(arp, pB), pad: prog(tri, pB), bass: prog(bs, pB), perc,
    lead: `g4:4 c5:4 e5:6 d5:2 | d5:6 b4:2 g4:8 | e4:4 a4:4 c5:6 b4:2 | b4:6 g4:2 e4:8 |
           g4:4 c5:4 e5:6 g5:2 | f#5:4 d5:4 b4:8 | a4:4 d5:4 f#5:6 e5:2 | d5:12 -:4`,
    bell: '-:16 | -:8 d6:8 | -:16 | -:8 b5:8 | -:16 | -:8 d6:8 | -:16 | a5:16',
  };
  return {
    bpm: 84, bar: 16, beat: 4, gain: 0.75, scale: 'e f# g a b c d',
    ch: {
      pad: { inst: 'pad', vol: 0.66, cut: 1100, att: 0.9, rel: 1.6, rev: 0.5 },
      bass: { inst: 'bass', vol: 0.28, cut: 260, wave: 'triangle' },
      pluck: { inst: 'pluck', vol: 1.05, bright: 0.4, rev: 0.4, del: 0.25 },
      lead: { inst: 'lead', vol: 0.54, drive: 0.6, cut: 1900, wave2: 'triangle', att: 0.03, vib: 7, rev: 0.5, del: 0.35 },
      bell: { inst: 'bell', vol: 0.3, rev: 0.7, del: 0.3 },
      perc: { inst: 'drums', vol: 0.38, rev: 0.25 },
    },
    sec: { I: { bars: 8, pluck: A.pluck, pad: A.pad, bass: A.bass }, A, B },
    order: 'I A B A B', loop: 1,
  };
})();

// — vaults (realm 1): E phrygian dominant, forge-hammer riffing —
TRACKS.vaults = (() => {
  const riff = `e2' e2' e3:2 e2' e2' f3:2 e2' e2' g#3:2 f3:2 e3:2 | e2' e2' e3:2 e2' e2' f3:2 a3:2 g#3:2 f3 e3 d3 e3 |
                e2' e2' e3:2 e2' e2' f3:2 e2' e2' g#3:2 f3:2 e3:2 |`;
  const bassA = '/2 e1 e1 e2 e1 e1 e1 e2 e1 | e1 e1 e2 e1 e1 e1 f2 d2';
  const padA = 'e3+g#3+b3:32 | f3+a3+c4:16 | e3+g#3+b3:16 | e3+g#3+b3:32 | f3+a3+c4:16 | d3+f3+a3:16';
  const pluckA = 'e4:6 f4:2 e4:4 b3:4 | g#3:6 a3:2 b3:8 | e4:6 f4:2 g#4:4 f4:4 | e4:6 d4:2 e4:8';
  const perc = { d: 'x.....x...x.....', a: '..o...o...o...o.', i: '....x.......x...' };
  const drumsA = {
    k: 'x..x..x...x.x...x..x..x...x.x.x.', s: '....X.......X.......X.......X..o', h: 'x.x.x.x.x.x.x.x.', c: once(8),
    fill: { k: 'x..x..x.........', s: '........x.xx....', t: '............xx..', l: '..............xx', h: 'x.x.x.x.........' },
  };
  const A = { bars: 8, lead: riff + " e2' e2' b3:2 e2' e2' a3:2 g#3:2 f3:2 e3:4", bass: bassA, pad: padA, pluck: pluckA, perc, drums: drumsA };
  const A2 = { ...A, lead: riff + ' e3 f3 g#3 a3 b3 c4 d4 e4 f4:2 e4:2 d4 c4 b3 g#3' };
  const B = {
    bars: 8,
    lead: `a3:4 c4:2 b3:2 a3:4 e4:4 | e4:6 d4:2 c4:2 b3:2 a3:4 | f3:4 a3:2 c4:2 f4:6 e4:2 | e4:4 d4:2 c4:2 b3:2 g#3:2 e3:4 |
           a3:4 c4:2 b3:2 a3:4 e4:4 | f4:6 e4:2 d4:4 a3:4 | c4:2 d4:2 e4:2 f4:2 a4:4 g#4:4 | b4:6 a4:2 g#4:2 f4:2 e4:4`,
    bass: `/2 a1 a1 a2 a1 a1 a1 a2 e2 | a1 a1 a2 a1 a1 a1 a2 e2 | f1 f1 f2 f1 f1 f1 f2 c2 | e1 e1 e2 e1 e1 e1 g#1 b1 |
           a1 a1 a2 a1 a1 a1 a2 e2 | d2 d2 d3 d2 d2 d2 d3 a1 | f1 f1 f2 f1 f1 f1 f2 c2 | e1 e1 e2 e1 e2 d2 b1 g#1`,
    pad: 'a3+c4+e4:32 | f3+a3+c4:16 | e3+g#3+b3:16 | a3+c4+e4:16 | d3+f3+a3:16 | f3+a3+c4:16 | e3+g#3+b3:16',
    pluck: `/2 a3 e4 a4 e4 c5 e4 a4 e4 | a3 e4 a4 e4 c5 e4 a4 e4 | f3 c4 f4 c4 a4 c4 f4 c4 | e3 b3 e4 b3 g#4 b3 e4 b3 |
            a3 e4 a4 e4 c5 e4 a4 e4 | d3 a3 d4 a3 f4 a3 d4 a3 | f3 c4 f4 c4 a4 c4 f4 c4 | e3 b3 e4 b3 g#4 b3 e4 b3`,
    perc,
    drums: { k: 'x.....x.x.....x.x.....x.x..x..x.', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x.....x.x.......', s: '....X...x.x.xxxx', c: '................' } },
  };
  const chugC = "e2' e2' - e2' - e2' e2' -";
  const C = {
    bars: 8,
    lead: `${chugC} f3:4 e3:4 | ${chugC} g#3:4 a3:4 | ${chugC} c4:4 b3:4 | d3:2 d3:2 f3:2 f3:2 g#3:2 g#3:2 b3:2 d4:2 |
           ${chugC} f3:4 e3:4 | ${chugC} g#3:4 a3:4 | ${chugC} c4:4 b3:4 | b3 b3 d4 d4 f4 f4 g#4 g#4 b4:8`,
    bass: `e1:2 - e1 - e1:2 - e1:8 | e1:2 - e1 - e1:2 - e1:8 | e1:2 - e1 - e1:2 - e1:8 | d2:4 f2:4 g#2:4 b2:4 |
           e1:2 - e1 - e1:2 - e1:8 | e1:2 - e1 - e1:2 - e1:8 | e1:2 - e1 - e1:2 - e1:8 | b1:2 b1:2 d2:2 d2:2 e2:8`,
    pad: 'e3+b3+e4:48 | d3+f3+b3:16 | e3+b3+e4:48 | d3+g#3+b3:16',
    pluck: '-:8 b4:2 c5:2 b4:4 | -:8 g#4:2 a4:2 b4:4 | -:8 e5:2 f5:2 e5:4 | d5:4 b4:4 g#4:4 f4:4',
    perc,
    drums: { k: 'xx.x.xx.........', s: '........X.......', h: 'x...x...x...x...', c: once(4), fill: { k: 'xx.x.xx.........', s: '........X.x.xxxx', l: '................' } },
  };
  return {
    bpm: 124, bar: 16, beat: 4, gain: 0.8, scale: 'e f g# a b c d',
    ch: {
      pad: { inst: 'pad', vol: 1.0, choir: 1, att: 0.6, rel: 1.2, rev: 0.5, lo: 1, hi: 0.6 },
      bass: { inst: 'bass', vol: 0.36, cut: 400 },
      pluck: { inst: 'pluck', vol: 1.1, bright: 0.6, rev: 0.35, del: 0.35, lo: 1, hi: 0.4 },
      perc: { inst: 'drums', vol: 0.45, rev: 0.2, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.65, rev: 0.07, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.26, drive: 6, cut: 4200, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, A2, B, C },
    order: 'A A2 B A2 C B', loop: 0,
  };
})();

// — choir (realm 2): C harmonic minor, 12/8 shuffle, bells over a drowned choir —
TRACKS.choir = (() => {
  const sh = (n, e) => `${n}:2 ${n} ${n}:2 ${n} ${n}:2 ${n} ${e}`;           // shuffle bass bar (9 + 3 steps)
  const pk = (a, b, c) => `${a}:3 ${b}:3 ${c}:3 ${b}:3`;
  const perc = { d: 'x.....o.....', e: '...o.....o.o', a: '..o..o..o..o' };
  const drums = { k: 'x....xx.....x....xx...xx', s: '...X.....X..', h: 'x.xx.xx.xx.x', c: once(8, 12), fill: { k: 'x..x........', s: '......x.x...', t: '.........xx.', l: '...........x', h: 'x.xx.x......' } };
  const cm = sh('c2', 'g1:2 c2'), ab = sh('ab1', 'eb2:2 ab1'), g = sh('g1', 'b1:2 d2'), fm = sh('f1', 'c2:2 f1'), dd = sh('d2', 'f2:2 ab1');
  const A = {
    bars: 8,
    bell: `g5:2 eb5 c5:3 d5:2 eb5 g5:3 | ab5:2 g5 eb5:3 c5:6 | c5:2 eb5 ab5:3 g5:2 f5 eb5:3 | d5:6 b4:3 d5:3 |
           g5:2 eb5 c5:3 d5:2 eb5 g5:3 | ab5:2 g5 f5:3 c5:6 | b4:2 d5 g5:3 f5:2 eb5 d5:3 | d5:9 b4:3`,
    pad: 'c3+eb3+g3:24 | c3+eb3+ab3:12 | b2+d3+g3:12 | c3+eb3+g3:12 | c3+f3+ab3:12 | b2+d3+g3:24',
    bass: [cm, cm, ab, g, cm, fm, g, sh('g1', 'd2 b1 g1')].join(' | '),
    pluck: [pk('c3', 'g3', 'eb4'), pk('c3', 'g3', 'eb4'), pk('ab2', 'eb3', 'c4'), pk('g2', 'd3', 'b3'), pk('c3', 'g3', 'eb4'), pk('f2', 'c3', 'ab3'), pk('g2', 'd3', 'b3'), pk('g2', 'd3', 'b3')].join(' | '),
    lead: `c2' c2' c2' eb3:3 c2' c2' c2' d3:3 | c2' c2' c2' g3:3 f3:2 eb3 d3:2 b2 | ab2' ab2' ab2' c3:3 ab2' ab2' ab2' eb3:3 | g2' g2' g2' b2:3 d3:2 f3 d3:2 b2 |
           c2' c2' c2' eb3:3 c2' c2' c2' d3:3 | f2' f2' f2' ab2:3 f2' f2' f2' c3:3 | g2' g2' g2' d3:3 g2' g2' g2' f3:3 | g2:3 b2:3 d3:3 f3 d3 b2`,
    perc, drums,
  };
  const B = {
    bars: 8,
    lead: `c4:3 f4:3 ab4:4 g4:2 | g4:6 eb4:3 c4:3 | c4:3 eb4:3 ab4:4 g4:2 | g4:3 f4:3 d4:3 b3:3 |
           c4:3 f4:3 ab4:4 c5:2 | c5:3 b4:3 c5:3 g4:3 | ab4:3 f4:3 d4:3 f4:3 | g4:6 b4:6`,
    pad: 'c3+f3+ab3:12 | c3+eb3+g3:12 | c3+eb3+ab3:12 | b2+d3+g3:12 | c3+f3+ab3:12 | c3+eb3+g3:12 | d3+f3+ab3:12 | d3+g3+b3:12',
    bass: [fm, cm, ab, g, fm, cm, dd, sh('g1', 'd2 b1 g1')].join(' | '),
    bell: `-:6 c6:3 ab5:3 | -:6 g5:3 eb5:3 | -:6 eb5:3 c5:3 | -:6 d5:3 g5:3 | -:6 c6:3 ab5:3 | -:6 g5:3 c6:3 | -:6 ab5:3 f5:3 | g5:6 b5:6`,
    pluck: [pk('f2', 'c3', 'ab3'), pk('c3', 'g3', 'eb4'), pk('ab2', 'eb3', 'c4'), pk('g2', 'd3', 'b3'), pk('f2', 'c3', 'ab3'), pk('c3', 'g3', 'eb4'), pk('d3', 'f3', 'ab3'), pk('g2', 'd3', 'b3')].join(' | '),
    perc, drums: { ...drums, h: undefined, r: 'x.xx.xx.xx.x' },
  };
  const ar = (a, b, c, d) => rep(`${a} ${b} ${c} ${d} ${c} ${b}`, 2);
  const C = {
    bars: 8,
    lead: 'ab2:12 | ab2:9 c3:3 | f2:12 | f2:9 ab2:3 | d3:12 | d3:6 f3:6 | g2:12 | g2:3 b2:3 d3:3 g3:3',
    bell: 'eb5:12 | c5:12 | f5:12 | ab5:12 | f5:12 | d5:12 | g5:12 | b5:12',
    pluck: [ar('c5', 'eb5', 'ab5', 'c6'), ar('c5', 'eb5', 'ab5', 'c6'), ar('c5', 'f5', 'ab5', 'c6'), ar('c5', 'f5', 'ab5', 'c6'), ar('d5', 'f5', 'ab5', 'd6'), ar('d5', 'f5', 'ab5', 'd6'), ar('d5', 'g5', 'b5', 'd6'), 'g5:3 b5:3 d6:6'].join(' | '),
    pad: 'c3+eb3+ab3:24 | c3+f3+ab3:24 | d3+f3+ab3:24 | d3+g3+b3:24',
    bass: 'ab1:6 ab1:3 ab1:3 | ab1:6 ab1:3 eb2:3 | f1:6 f1:3 f1:3 | f1:6 f1:3 c2:3 | d2:6 d2:3 d2:3 | d2:6 d2:3 ab1:3 | g1:6 g1:3 g1:3 | g1:3 g1:3 b1:3 d2:3',
    perc,
    drums: { k: 'x........x.x', s: '......X.....', r: 'x..x..x..x..', c: once(4, 12), fill: { k: 'x.....x.....', s: '......x..xxx', t: '...xx.......', l: '.....x......' } },
  };
  return {
    bpm: 108, bar: 12, beat: 3, gain: 0.78, scale: 'c d eb f g ab b',
    ch: {
      pad: { inst: 'pad', vol: 1.15, choir: 2, att: 0.8, rel: 1.8, rev: 0.75, vib: 6, lo: 1, hi: 0.7 },
      bass: { inst: 'bass', vol: 0.36, cut: 380 },
      bell: { inst: 'bell', vol: 0.6, rev: 0.7, del: 0.35, dec: 1.8, lo: 1, hi: 0.7 },
      pluck: { inst: 'pluck', vol: 1.0, bright: 0.35, rev: 0.45, del: 0.2, lo: 1, hi: 0.45 },
      perc: { inst: 'drums', vol: 0.5, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.7, rev: 0.1, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.26, drive: 5, cut: 4000, power: 1, rev: 0.18, lo: 0, hi: 1 },
    },
    sec: { A, B, C },
    order: 'A A B A C B', loop: 0,
  };
})();

// — court (realm 3): F# harmonic minor, fast regal neo-classical —
TRACKS.court = (() => {
  const ap = { f: 'f#3 c#4 f#4 a4 c#5 a4 f#4 c#4', d: 'd3 a3 d4 f#4 a4 f#4 d4 a3', c: 'c#3 g#3 c#4 f4 g#4 f4 c#4 g#3', b: 'b2 f#3 b3 d4 f#4 d4 b3 f#3', g: 'g#3 b3 d4 f4 g#4 f4 d4 b3' };
  const ch = { f: 'f#3+a3+c#4', d: 'f#3+a3+d4', c: 'f3+g#3+c#4', b: 'f#3+b3+d4', g: 'g#3+b3+d4' };
  const prog = (m, s, suf = '') => s.split(' ').map((k) => m[k] + suf).join(' | ');
  const perc = { d: 'x.....x...x.....', i: '....x.......x..x', a: 'o.o.o.o.o.o.o.o.' };
  const A = {
    bars: 8,
    lead: `f#2' f#2' f#3 f#2' a3 f#2' g#3 f#2' f#3 f#2' c#3 f#2' d3 f#2' c#3 f#2' | f#2' f#2' f#3 f#2' a3 f#2' g#3 f#2' c#4:2 b3:2 a3:2 g#3:2 |
           d2' d2' d3 d2' f#3 d2' a3 d2' f#3 d2' d3 d2' a2 d2' d3 d2' | c#2' c#2' c#3 c#2' f3 c#2' g#3 c#2' b3:2 g#3:2 f3:2 c#3:2 |
           f#2' f#2' f#3 f#2' a3 f#2' g#3 f#2' f#3 f#2' c#3 f#2' d3 f#2' c#3 f#2' | b1' b1' b2 b1' d3 b1' f#3 b1' d3 b1' b2 b1' f#2 b1' b2 b1' |
           c#2' c#2' c#3 c#2' f3 c#2' g#3 c#2' f3 c#2' c#3 c#2' g#2 c#2' c#3 c#2' | c#3:2 f3:2 g#3:2 b3:2 c#4 b3 g#3 f3 g#3 f3 c#3 g#2`,
    bass: [gal('f#1'), gal('f#1'), gal('d2'), gal('c#2'), gal('f#1'), gal('b1'), gal('c#2'), gal('c#2')].join(' | '),
    pad: 'f#3+a3+c#4:32 | f#3+a3+d4:16 | f3+g#3+c#4:16 | f#3+a3+c#4:16 | f#3+b3+d4:16 | f3+g#3+c#4:32',
    pluck: '/2 ' + prog(ap, 'f f d c f b c c'),
    perc,
    drums: { k: 'x.x...x.x.x...x.x.x...x.x.x..xx.', s: '....X.......X...', h: 'x.x.x.x.x.x.x.x.', o: '..............................x.', c: once(8), fill: { k: 'x.x...x.x.......', s: '....X...xx.xx...', t: '.............xx.', l: '...............x', h: 'x.x.x.x.........' } },
  };
  const B = {
    bars: 8,
    lead: `b3:4 d4:2 f#4:2 b4:6 a4:2 | a4:4 g#4:2 f#4:2 c#4:8 | d4:4 f#4:2 a4:2 d5:6 c#5:2 | c#5:4 b4:2 g#4:2 f4:8 |
           b4:4 d5:2 f#5:2 b4:4 d5:4 | c#5:6 a4:2 f#4:4 a4:4 | g#4:2 b4:2 d5:2 f5:2 d5:2 b4:2 g#4:2 f4:2 | c#5:8 f5:4 g#5:4`,
    bass: [gal('b1'), gal('f#1'), gal('d2'), gal('c#2'), gal('b1'), gal('f#1'), gal('g#1'), gal('c#2')].join(' | '),
    pad: prog(ch, 'b f d c b f g c', ':16'),
    pluck: '/2 ' + prog(ap, 'b f d c b f g c'),
    perc,
    drums: { k: 'x..x..x...x.x...', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x..x..x.........', s: '....X...x.x.xxxx' } },
  };
  const C = {
    bars: 8,
    lead: `f#4 c#4 a3 c#4 f#4 c#4 a3 c#4 a4 f#4 c#4 f#4 a4 f#4 c#4 f#4 | f#4 d4 a3 d4 f#4 d4 a3 d4 a4 f#4 d4 f#4 a4 f#4 d4 f#4 |
           f#4 d4 b3 d4 f#4 d4 b3 d4 b4 f#4 d4 f#4 b4 f#4 d4 f#4 | f4 c#4 g#3 c#4 f4 c#4 g#3 c#4 g#4 f4 c#4 f4 g#4 f4 c#4 f4 |
           f#4 c#4 a3 c#4 f#4 c#4 a3 c#4 a4 f#4 c#4 f#4 a4 f#4 c#4 f#4 | f#4 d4 a3 d4 f#4 d4 a3 d4 a4 f#4 d4 f#4 a4 f#4 d4 f#4 |
           f4 d4 b3 d4 f4 d4 b3 d4 g#4 f4 d4 f4 b4 g#4 f4 d4 | c#4:2 f4:2 g#4:2 c#5:2 f5:8`,
    bass: [pump('f#1'), pump('d2'), pump('b1'), pump('c#2'), pump('f#1'), pump('d2'), pump('g#1'), pump('c#2')].join(' | '),
    pad: prog(ch, 'f d b c f d g c', ':16'),
    pluck: '/2 ' + prog(ap, 'f d b c f d g c'),
    perc,
    drums: { k: 'x.x.x.x.x.x.x.x.', s: '....X.......X...', r: 'x...x...x...x...', h: '..x...x...x...x.', c: once(4), fill: { k: 'x.x.x.x.x.x.x.x.', s: 'x.x.x.x.xxxxxxxx' } },
  };
  return {
    bpm: 138, bar: 16, beat: 4, gain: 0.78, scale: 'f# g# a b c# d f',
    ch: {
      pad: { inst: 'pad', vol: 1.0, choir: 1, att: 0.4, rel: 1, rev: 0.5, lo: 1, hi: 0.6 },
      bass: { inst: 'bass', vol: 0.35, cut: 420 },
      pluck: { inst: 'pluck', vol: 0.9, bright: 0.9, rev: 0.3, del: 0.2, lo: 1, hi: 0.4 },
      perc: { inst: 'drums', vol: 0.45, rev: 0.2, lo: 1, hi: 0.4 },
      drums: { inst: 'drums', vol: 0.66, rev: 0.07, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.26, drive: 6, cut: 4400, power: 1, rev: 0.14, lo: 0, hi: 1 },
    },
    sec: { A, B, C },
    order: 'A A B A C B', loop: 0,
  };
})();

// — boss / finalboss: A phrygian dominant (D harmonic minor in the heroic sections) —
const BOSS = (() => {
  const r1 = "a2' a2' a2' bb2:2 a2' a2' c#3:2 a2' a2' bb2:2 a2' g2:2", r2 = "a2' a2' a2' bb2:2 a2' a2' c#3:2 d3:2 c#3:2 bb2 a2 g2";
  const r4 = "a2' a2' a2' e3:2 a2' a2' f3:2 e3:2 d3:2 c#3:2 bb2";
  const riff = [r1, r2, r1, r4, r1, r2, r1, 'bb2:2 bb2:2 c#3:2 c#3:2 e3:2 e3:2 g3:2 bb3:2'].join(' | ');
  const perc = { b: 'X.....x...x.....', a: 'o.o.o.o.o.o.o.o.', i: '....x.......x...' };
  const A = {
    bars: 8, lead: riff, bass: oct(riff, -1),
    pad: 'a3+c#4+e4:32 | bb3+d4+f4:16 | a3+c#4+e4:16',
    perc,
    drums: { k: 'x.xx..x.x.xx..x.', s: '....X.......X...', h: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x.xx..x.x.......', s: '....X...x.x.xx..', t: '..............x.', l: '...............x', h: 'x.x.x.x.........' } },
  };
  const B = {
    bars: 8,
    lead: `d4:3 f4:3 a4:2 d5:3 a4:3 f4:2 | e4:3 g4:3 bb4:2 a4:8 | bb3:3 d4:3 f4:2 bb4:3 f4:3 d4:2 | c#4:3 e4:3 g4:2 e4:4 c#4:4 |
           g4:3 bb4:3 d5:2 g5:3 d5:3 bb4:2 | a4:3 bb4:3 c#5:2 d5:8 | f5:3 d5:3 bb4:2 f4:3 bb4:3 d5:2 | e5:4 c#5:4 a4:2 g4:2 e4:2 c#4:2`,
    bass: [x16('d2'), x16('d2'), x16('bb1'), x16('a1'), x16('g1'), x16('g1'), x16('bb1'), x16('a1')].join(' | '),
    pad: 'd3+f3+a3:32 | d3+f3+bb3:16 | c#3+e3+a3:16 | d3+g3+bb3:32 | d3+f3+bb3:16 | c#3+e3+a3:16',
    perc,
    drums: { k: 'x.x.x.x.x.x.x.x.', s: '....X.......X...', r: 'x...x...x...x...', h: '..x...x...x...x.', c: once(4), fill: { k: 'x.x.x.x.x.x.....', s: '....X.......xxxx', r: 'x...x...x.......' } },
  };
  const st = 'a2:2 - a2:2 - a2:2';
  const C = {
    bars: 8,
    lead: `${st} bb2:8 | ${st} g2:4 c#3:4 | ${st} d3:8 | f3:2 e3:2 d3:2 c#3:2 bb2:2 a2:2 g2:2 e2:2 |
           ${st} bb2:8 | ${st} g2:4 c#3:4 | ${st} d3:8 | a2' a2' a2' a2' a2' a2' a2' a2' a2 a2 c#3 c#3 e3 e3 g3 g3`,
    bass: `a1:2 - a1:2 - a1:2 bb1:8 | a1:2 - a1:2 - a1:2 g1:4 c#2:4 | a1:2 - a1:2 - a1:2 d2:8 | f2:2 e2:2 d2:2 c#2:2 bb1:2 a1:2 g1:2 e1:2 |
           a1:2 - a1:2 - a1:2 bb1:8 | a1:2 - a1:2 - a1:2 g1:4 c#2:4 | a1:2 - a1:2 - a1:2 d2:8 | ${rep('a1', 16)}`,
    pad: 'a2+e3+a3:32 | g2+d3+g3:16 | bb2+f3+bb3:16',
    bell: 'a4:16 | -:16 | e5:16 | -:16 | a4:16 | -:16 | d5:16 | c#5:16',
    perc,
    drums: { k: 'x..x..x.........', l: 'x..x..x.....x.x.', s: '........X.......', c: once(4), fill: { k: 'xxxxxxxxx.x.x.x.', s: '........xxxxxxxx', l: 'x.x.x.x.........' } },
  };
  return { A, B, C, perc };
})();

TRACKS.boss = {
  bpm: 150, bar: 16, beat: 4, gain: 0.8, scale: 'a bb c# d e f g',
  ch: {
    pad: { inst: 'pad', vol: 1.0, choir: 1, att: 0.3, rel: 0.9, rev: 0.5, lo: 1, hi: 0.6 },
    bass: { inst: 'bass', vol: 0.36, cut: 430 },
    bell: { inst: 'bell', vol: 0.55, ratio: 1.41, index: 3, rev: 0.6, del: 0.3 },
    perc: { inst: 'drums', vol: 0.32, rev: 0.3, lo: 1, hi: 0.5 },
    drums: { inst: 'drums', vol: 0.66, rev: 0.07, lo: 0, hi: 1 },
    lead: { inst: 'lead', vol: 0.26, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
  },
  sec: { A: BOSS.A, B: BOSS.B, C: BOSS.C },
  order: 'A A B A C B', loop: 0,
};

TRACKS.finalboss = (() => {
  const roots = 'd3 bb2 g2 a2 d3 bb2 c#3 a2 g2 d3 bb2 a2 g2 d3 a2 d3'.split(' ');
  const tri = { d3: 'd3+f3+a3', bb2: 'd3+f3+bb3', g2: 'd3+g3+bb3', a2: 'c#3+e3+a3', 'c#3': 'c#3+e3+g3' };
  const hero = `d4:4 a4:8 g4:2 f4:2 | f4:4 bb4:8 a4:2 g4:2 | g4:4 d5:6 c#5:2 d5:4 | e5:8 c#5:4 a4:4 |
                d5:4 f5:8 e5:2 d5:2 | d5:4 bb4:4 f5:6 e5:2 | e5:4 g5:6 e5:2 c#5:4 | a4:8 c#5:4 e5:4 |
                g5:6 f5:2 e5:2 d5:2 bb4:4 | a4:4 d5:4 f5:6 e5:2 | d5:6 e5:2 f5:4 bb5:4 | a5:10 g5:2 f5:2 e5:2 |
                d5:4 g5:4 bb5:6 a5:2 | a5:4 f5:4 d5:4 f5:4 | e5:6 d5:2 c#5:4 e5:4 | d5:16`;
  const H = {
    bars: 16, hero,
    lead: roots.map(chug).join(' | '),
    bass: roots.map((r) => gal(oct(r, -1))).join(' | '),
    pad: roots.map((r) => tri[r] + ':16').join(' | '),
    bell: 'd5:16 | -:48 | d5:16 | -:48 | g5:16 | -:48 | g5:16 | -:16 | a5:16 | d6:16',
    perc: BOSS.perc,
    drums: {
      k: 'x.....x.x.....x.x.....x.x..x..x.', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4),
      fill: { k: 'x.x.x.x.x.x.x.x.', s: '....X...x.xxxxxx', t: '........x.x.....', c: '................' },
    },
  };
  const I = {
    bars: 4, pad: 'a2+e3+a3:64', bell: 'a4:16 | e5:16 | a5:16 | c#5:8 e5:8', perc: { b: 'X.......x.......' },
    drums: { l: 'x...x...x...x...x...x...x...x...x.x.x.x.x.x.x.x.xxxxxxxxxxxxxxxx', s: '.'.repeat(56) + 'x.x.xxxx', c: once(4) },
    bass: 'a1:16 | a1:16 | a1:8 a1:8 | /2 a1 a1 a1 a1 c#2 e2 g2 bb2',
  };
  const R = { ...BOSS.A, bell: 'a4:16 | -:48', drums: { ...BOSS.A.drums, k: 'x.xx.xx.x.xx.xx.' } };
  const R2 = { ...R, hero: oct(BOSS.A.lead, 1), drums: { ...R.drums, k: 'xxxxxxxxxxxxxxxx' } };
  return {
    bpm: 152, bar: 16, beat: 4, gain: 0.8, scale: 'a bb c# d e f g',
    ch: {
      pad: { inst: 'pad', vol: 1.1, choir: 2, att: 0.3, rel: 1, rev: 0.6, vib: 5, lo: 1, hi: 0.7 },
      bass: { inst: 'bass', vol: 0.35, cut: 430 },
      bell: { inst: 'bell', vol: 0.55, ratio: 1.41, index: 3, rev: 0.6, del: 0.3 },
      perc: { inst: 'drums', vol: 0.32, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.66, rev: 0.08, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.24, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
      hero: { inst: 'lead', vol: 0.24, drive: 2.5, cut: 4200, wave2: 'square', att: 0.015, vib: 10, rev: 0.3, del: 0.3, lo: 0.25, hi: 1 },
    },
    sec: { I, R, R2, H, C: BOSS.C, H2: { ...H, tr: 2 } },
    order: 'I R R H R2 C H2', loop: 1,
  };
})();

// — victory: D lydian fanfare, then a gentle loop —
TRACKS.victory = (() => {
  const F = {
    bars: 4,
    lead: 'd4:2 d4 d4 f#4:4 a4:4 d5:4 | e5:6 d5:2 b4:4 g#4:4 | a4:2 a4 a4 d5:4 f#5:4 a5:4 | d5:2 e5:2 f#5:12',
    pad: 'd3+f#3+a3:16 | e3+g#3+b3:16 | d3+f#3+a3:32',
    bass: 'd2:8 d2:8 | e2:8 e2:8 | d2:8 a1:8 | d2:16',
    bell: 'd5:16 | b5:16 | a5:16 | d6:16',
    perc: { b: 'X...............X...............X.......x.......X...............', s: '.'.repeat(24) + 'ooxxxxxX' + '.'.repeat(8) + 'ooooxxxxX...............', c: 'X' + '.'.repeat(47) + 'X...............' },
  };
  const ap = { d: 'd4 a4 d5 f#5 a5 f#5 d5 a4', e: 'd4 b4 e5 g#5 b5 g#5 e5 b4', b: 'b3 f#4 b4 d5 f#5 d5 b4 f#4', c: 'c#4 g#4 c#5 e5 g#5 e5 c#5 g#4', x: 'd4 a4 d5 e5 f#5 e5 d5 a4' };
  const Gs = {
    bars: 8,
    pluck: '/2 ' + 'd e d e b c d x'.split(' ').map((k) => ap[k]).join(' | '),
    pad: 'd3+f#3+a3:16 | e3+g#3+b3:16 | d3+f#3+a3:16 | e3+g#3+b3:16 | d3+f#3+b3:16 | c#3+e3+g#3:16 | d3+f#3+a3:32',
    bass: 'd2:16 | d2:16 | d2:16 | d2:16 | b1:16 | c#2:16 | d2:16 | d2:12 a1:4',
    bell: 'f#5:8 a5:8 | g#5:8 e5:8 | f#5:8 d5:8 | e5:12 -:4 | d5:8 f#5:8 | e5:8 g#5:8 | a5:16 | -:16',
  };
  return {
    bpm: 100, bar: 16, beat: 4, gain: 0.85, scale: 'd e f# g# a b c#',
    ch: {
      pad: { inst: 'pad', vol: 0.45, cut: 1500, att: 0.25, rel: 1.6, rev: 0.6 },
      bass: { inst: 'bass', vol: 0.32, cut: 320 },
      lead: { inst: 'lead', vol: 0.3, drive: 2, cut: 4000, wave2: 'square', att: 0.012, vib: 8, rev: 0.4, del: 0.3 },
      pluck: { inst: 'pluck', vol: 1.0, bright: 0.5, rev: 0.45, del: 0.3 },
      bell: { inst: 'bell', vol: 0.5, rev: 0.7, del: 0.35 },
      perc: { inst: 'drums', vol: 0.5, rev: 0.3 },
    },
    sec: { F, G: Gs },
    order: 'F G', loop: 1,
  };
})();

// — death: D aeolian lament, resolves and holds a quiet drone —
TRACKS.death = {
  bpm: 80, bar: 16, beat: 4, gain: 1, scale: 'd e f g a bb c',
  ch: {
    drone: { inst: 'pad', vol: 0.55, cut: 380, att: 3, rel: 4, rev: 0.4 },
    pad: { inst: 'pad', vol: 1.2, choir: 1, att: 0.5, rel: 2.5, rev: 0.7 },
    bass: { inst: 'bass', vol: 0.42, cut: 300 },
    bell: { inst: 'bell', vol: 0.7, ratio: 1.41, index: 2.5, dec: 3, rev: 0.8, del: 0.3 },
    pluck: { inst: 'pluck', vol: 1.1, bright: 0.35, rev: 0.6, del: 0.4 },
    perc: { inst: 'drums', vol: 0.6, rev: 0.5 },
  },
  sec: {
    S: {
      bars: 2,
      pluck: 'a4:4 g4:4 f4:4 e4:4 | d4:16',
      pad: 'd3+f3+a3:8 bb2+d3+g3:4 a2+e3+a3:4 | d3+f3+a3:16',
      bass: 'd2:8 g1:4 a1:4 | d2:16',
      bell: '-:16 | d4:16',
      perc: { b: 'X...............x...............' },
    },
    H: { bars: 4, drone: 'd2+a2:64' },
  },
  order: 'S H', loop: 1,
};

// ═══════════ expansion: Circle II (the Guttering) and Circle III (the Lightless Deep) ═══════════
const progOf = (map, s, f) => s.split(' ').map((k) => f(map[k], k)).join(' | ');

// — warrens (realm 4): Bb dorian with a sour blue fifth (e); a lumbering oom-pah under a kazoo-bassoon —
TRACKS.warrens = (() => {
  const C = { bm: 'bb3+db4+f4', ab: 'ab3+c4+eb4', eb: 'g3+bb3+eb4', ed: 'g3+bb3+db4+e4', db: 'ab3+db4+f4', cm: 'g3+c4+eb4', fm: 'ab3+c4+f4' };
  const R = { bm: ['bb1', 'f2'], ab: ['ab1', 'eb2'], eb: ['eb2', 'bb1'], ed: ['e2', 'bb1'], db: ['db2', 'ab1'], cm: ['c2', 'g1'], fm: ['f1', 'c2'] };
  const Gt = { bm: 'bb2', ab: 'ab2', eb: 'eb2', db: 'db3', cm: 'c3', fm: 'f2' };
  const oom = (r) => `${r[0]}:3 -:5 ${r[1]}:3 -:5`;
  const pah = (c) => `-:4 ${c}:2 -:6 ${c}:2 -:2`;
  const sludge = (g, k) => (k === 'ed' ? "e2' e2' g2' g2' bb2' bb2' db3' db3' e3:8" : `${g}:6 ${g}' ${g}' ${g}:4 ${g}' ${g}' ${g}:2`);
  const pA = 'bm ab eb ed bm db cm fm', pB = 'eb cm ab bm eb ed fm fm';
  const layer = (p) => ({ pad: progOf(C, p, (c) => oct(c, -1) + ':16'), tuba: progOf(R, p, oom), pah: progOf(C, p, pah), gtr: progOf(Gt, p, sludge) });
  const perc = { i: '....x.......x..o', e: 'o.....o.o.....o.' };
  const A = {
    bars: 8, ...layer(pA), perc,
    reed: `bb2' - db3' - f3:2 e3:2 f3:4 -:4 | ab3' - g3' - f3:2 eb3:2 c3:8 | eb3' - g3' - bb3:2 ab3:2 g3:4 eb3:4 | e3:3 g3:3 bb3:2 db4:4 bb3:2 g3:2 |
           bb2' - db3' - f3:2 e3:2 f3:2 bb3:2 ab3:2 f3:2 | db4:4 c4:2 bb3:2 ab3:4 f3:4 | g3:2 eb3:2 c3:4 ab3:2 f3:2 c3:4 | f3:2 e3:2 eb3:2 db3:2 c3:4 -:4`,
    drums: { k: 'X.....x...x.....', s: '........X.......', h: 'x...x...x...x...', o: '..............x.', c: once(8), fill: { k: 'X.....x.........', s: '........x.x.x...', m: '............x.x.', l: '.............x.x' } },
  };
  const B = {
    bars: 8, ...layer(pB), perc,
    reed: `g3:4 bb3:4 eb4:6 db4:2 | c4:6 bb3:2 g3:4 eb3:4 | ab3:4 c4:4 eb4:4 f4:2 eb4:2 | db4:6 c4:2 bb3:8 |
           g3:4 bb3:4 eb4:6 f4:2 | g4:4 e4:4 db4:4 bb3:4 | ab3:4 c4:4 f4:4 e4:2 eb4:2 | c4:4 ab3:2 g3:2 f3:4 e3:4`,
    bell: '-:16 | -:8 eb5:8 | -:16 | -:8 db5:8 | -:16 | -:8 e5:8 | -:16 | c5:16',
    drums: { k: 'X.......x.x.....', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'X.......x.x.....', s: '....X...x.xxx.x.', l: '..............x.' } },
  };
  const Cs = {
    bars: 8,
    reed: `-:8 f3' e3' f3' - bb3:4 | -:16 | -:8 eb3' e3' f3' - ab3:4 | -:16 | -:8 e3' f3' g3' - bb3:4 | -:8 db4' c4' bb3' - g3:4 |
           -:8 f3' g3' ab3' - c4:4 | f3:2 e3:2 eb3:2 db3:2 c3:2 bb2:2 ab2:4`,
    tuba: 'bb1:8 bb1:4 db2:4 | bb1:8 bb1:4 e2:4 | ab1:8 ab1:4 c2:4 | ab1:8 ab1:4 eb2:4 | e2:8 e2:4 g2:4 | e2:8 e2:4 db2:4 | f1:8 f1:4 ab1:4 | c2:4 db2:4 e2:4 f2:4',
    pad: 'bb2+db3+f3:32 | ab2+c3+eb3:32 | g2+bb2+db3+e3:32 | ab2+c3+f3:32',
    pah: `-:8 ${C.bm}:2 -:6 | -:8 ${C.bm}:2 -:6 | -:8 ${C.ab}:2 -:6 | -:8 ${C.ab}:2 -:6 | -:8 ${C.ed}:2 -:6 | -:8 ${C.ed}:2 -:6 | -:8 ${C.fm}:2 -:6 | -:8 ${C.fm}:2 -:6`,
    gtr: `bb1:8 bb1' bb1' bb1' - db2:4 | bb1:8 bb1' bb1' bb1' - e2:4 | ab1:8 ab1' ab1' ab1' - c2:4 | ab1:8 ab1' ab1' ab1' - eb2:4 |
          e2:8 e2' e2' e2' - g2:4 | e2:8 e2' e2' e2' - db2:4 | f1:8 f1' f1' f1' - ab1:4 | c2:4 db2:4 e2:4 f2:4`,
    perc,
    drums: { k: 'X..x....X.......', b: 'X' + '.'.repeat(31), s: '........X.......', h: 'x.......x.......', c: once(4), fill: { k: 'X.X.X.X.X.......', s: '........x.x.xxxx' } },
  };
  return {
    bpm: 96, bar: 16, beat: 4, gain: 0.74, scale: 'bb c db eb e f g ab',
    ch: {
      pad: { inst: 'pad', vol: 0.6, cut: 700, att: 0.5, rel: 1.2, rev: 0.45, lo: 1, hi: 0.6 },
      tuba: { inst: 'bass', vol: 0.4, cut: 340, wave: 'square' },
      pah: { inst: 'pluck', vol: 0.7, bright: 0.25, rev: 0.25, lo: 1, hi: 0.5 },
      reed: { inst: 'lead', vol: 0.2, drive: 0.9, cut: 1600, wave2: 'square', att: 0.012, vib: 9, rev: 0.3, del: 0.2, lo: 1, hi: 0.8 },
      bell: { inst: 'bell', vol: 0.35, ratio: 2.01, index: 1.5, dec: 1.6, rev: 0.6, del: 0.3, lo: 1, hi: 0.5 },
      perc: { inst: 'drums', vol: 0.45, rev: 0.2, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.8, rev: 0.1, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.26, drive: 6, cut: 3200, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B A C B', loop: 0,
  };
})();

// — gloam (realm 5): Eb melodic minor, a creeping 3/4 waltz; a singing saw over harp and a hushed choir —
TRACKS.gloam = (() => {
  const C = { em: 'eb4+gb4+bb4', ab: 'eb4+ab4+c5', cd: 'eb4+gb4+c5', bb: 'd4+f4+bb4', ga: 'd4+gb4+bb4', fm: 'f4+ab4+c5', dd: 'd4+f4+ab4' };
  const R = { em: 'eb2', ab: 'ab1', cd: 'c2', bb: 'bb1', ga: 'gb1', fm: 'f2', dd: 'd2' };
  const Gt = { em: 'eb2', ab: 'ab1', cd: 'eb2', bb: 'bb1', ga: 'bb1', fm: 'f2', dd: 'f2' };
  const pA = 'em em ab ab em em cd cd bb bb ga ga em ab bb bb', pB = 'fm fm bb bb em em ab ab ga ga fm fm dd dd bb bb';
  const layer = (p) => ({
    pad: progOf(C, p, (c) => oct(c, -1) + ':12'), bass: progOf(R, p, (r) => `${r}:4 -:8`),
    harp: progOf(C, p, (c) => `-:4 ${c}:4 ${c}:4`), gtr: progOf(Gt, p, (g) => `${g}:4 ${g}' ${g}' ${g}' ${g}' ${g}:4`),
  });
  const perc = { a: '....o...o...', e: '..........o.' };
  const drums = { k: 'X.....x.....x.......x...', s: '........X...........X...', h: 'x...x...x...', c: once(8, 12), fill: { k: 'x...x.......', s: '........x.xx', l: '....x.x.....' } };
  const A = {
    bars: 16, ...layer(pA), perc, drums,
    saw: `bb4:8 gb4:4 | eb5:12 | c5:8 eb5:4 | ab4:12 | gb4:4 bb4:4 eb5:4 | d5:8 eb5:4 | gb5:8 eb5:4 | c5:12 |
          d5:8 f5:4 | bb4:12 | d5:4 bb4:4 gb4:4 | d5:12 | eb5:8 gb5:4 | f5:4 eb5:4 c5:4 | d5:8 c5:2 bb4:2 | f4:12`,
    bell: '-:24 | d6:12 | -:36 | gb6:12 | -:12',
  };
  const B = {
    bars: 16, ...layer(pB), perc,
    drums: { k: 'X...........', s: '....X...X...', r: 'x...x...x...', c: once(8, 12), fill: { k: 'x.....x.....', s: '....x...xxxx' } },
    saw: `c5:8 ab4:4 | f5:12 | d5:8 f5:4 | bb5:12 | gb5:4 f5:4 eb5:4 | bb4:12 | c5:4 eb5:4 ab5:4 | c6:8 bb5:4 |
          bb5:8 gb5:4 | d5:12 | ab5:4 f5:4 c5:4 | ab4:12 | f5:8 d5:4 | ab4:8 f4:4 | d5:4 f5:4 bb5:4 | bb5:4 ab5:4 f5:4`,
    bell: 'c6:12 | -:36 | bb5:12 | -:36',
  };
  const ar = { em: 'eb4 gb4 bb4 d5 bb4 gb4', dd: 'd4 f4 ab4 c5 ab4 f4', ga: 'gb3 bb3 d4 f4 d4 bb3', cd: 'c4 eb4 gb4 bb4 gb4 eb4', bb: 'bb3 d4 f4 ab4 f4 d4' };
  const pC = 'em dd em dd ga ga cd bb';
  const Cs = {
    bars: 8, perc,
    saw: '-:12 | gb4:12 | -:12 | f4:12 | -:12 | d5:12 | -:12 | d5:6 c5:6',
    harp: '/2 ' + progOf(ar, pC, (a) => a),
    bass: 'eb2:12 | d2:12 | eb2:12 | d2:12 | gb1:12 | gb1:12 | c2:12 | bb1:12',
    pad: 'eb3+gb3+bb3:12 | d3+f3+ab3:12 | eb3+gb3+bb3:12 | d3+f3+ab3:12 | d3+gb3+bb3:24 | c3+eb3+gb3:12 | d3+f3+bb3:12',
    gtr: "eb2:12 | d2' d2' d2' d2' f2:8 | eb2:12 | d2' d2' d2' d2' f2:8 | bb1:12 | bb1' bb1' bb1' bb1' d2:8 | eb2:12 | bb1:6 bb1' bb1' d2:4",
    drums: { k: 'X...........', b: 'X' + '.'.repeat(47), l: '........x.x.', s: '.'.repeat(36) + '....X.......', c: once(4, 12), fill: { k: 'x.x.x.......', s: '......x.xxxx' } },
  };
  return {
    bpm: 112, bar: 12, beat: 4, gain: 0.8, delay: 1, scale: 'eb f gb ab bb c d',
    ch: {
      pad: { inst: 'pad', vol: 1.0, choir: 2, att: 1, rel: 2, rev: 0.7, vib: 4, lo: 1, hi: 0.6 },
      bass: { inst: 'bass', vol: 0.45, cut: 280, wave: 'triangle' },
      harp: { inst: 'pluck', vol: 0.55, bright: 0.35, rev: 0.5, del: 0.25, lo: 1, hi: 0.5 },
      saw: { inst: 'pad', vol: 0.55, wave: 'triangle', cut: 2600, att: 0.18, rel: 0.5, vib: 22, rev: 0.6, del: 0.3, lo: 1, hi: 0.85 },
      bell: { inst: 'bell', vol: 0.35, ratio: 3.01, index: 1.2, dec: 2.4, rev: 0.8, del: 0.4, lo: 1, hi: 0.6 },
      perc: { inst: 'drums', vol: 0.4, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.8, rev: 0.12, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.24, drive: 5, cut: 3600, power: 1, rev: 0.15, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B C A', loop: 0,
  };
})();

// — rime (realm 6): B dorian, clockwork; a music box over strings and pizzicato, tick-tock on every beat —
TRACKS.rime = (() => {
  const C = { bm: 'b3+d4+f#4', e: 'b3+e4+g#4', d: 'a3+d4+f#4', a: 'a3+c#4+e4', cm: 'g#3+c#4+e4', fm: 'a3+c#4+f#4', gd: 'g#3+b3+d4' };
  const R = { bm: 'b1', e: 'e2', d: 'd2', a: 'a1', cm: 'c#2', fm: 'f#1', gd: 'g#1' };
  const AR = { bm: 'b4 f#5 d5 f#5 b5 f#5 d5 f#5', e: 'b4 g#5 e5 g#5 b5 g#5 e5 g#5', d: 'a4 f#5 d5 f#5 a5 f#5 d5 f#5', a: 'a4 e5 c#5 e5 a5 e5 c#5 e5',
    cm: 'g#4 e5 c#5 e5 g#5 e5 c#5 e5', fm: 'a4 f#5 c#5 f#5 a5 f#5 c#5 f#5', gd: 'g#4 d5 b4 d5 g#5 d5 b4 d5' };
  const pizz = (r) => `${r}':4 ${oct(r, 1)}':4 ${r}':4 ${oct(r, 1)}':4`;
  const tock = (r) => { const g = oct(r, 1), o = oct(r, 2); return `${g}:4 ${g}' ${g}' ${o}' ${g}' ${g}:4 ${g}' ${o}' ${g}' ${o}'`; };
  const pA = 'bm e d a bm e cm fm', pB = 'd a bm e d cm bm fm', pC = 'bm bm gd gd a a fm fm';
  const perc = { i: 'x.......x.......', e: '....x.......x...', a: 'o.o.o.o.o.o.o.o.' };
  const drums = { k: 'X..x...xX..x....', s: '....X.......X...', h: 'xoxoxoxoxoxoxoxo', c: once(8), fill: { k: 'X..x...x........', s: '....X...x.x.xxxx', h: 'xoxoxoxo........' } };
  const A = {
    bars: 8, perc, drums,
    box: '/2 ' + progOf(AR, pA, (a) => a),
    str: progOf(C, pA, (c) => c + ':16'),
    pizz: progOf(R, pA, pizz),
    gtr: progOf(R, pA, tock),
  };
  const B = {
    bars: 8, perc,
    drums: { ...drums, h: undefined, r: 'x.x.x.x.x.x.x.x.', k: 'X.......X.x.....' },
    box: `f#5:4 e5:2 d5:2 a5:6 f#5:2 | e5:4 c#5:2 e5:2 a4:8 | d5:4 c#5:2 b4:2 f#5:6 d5:2 | e5:4 g#5:4 b5:8 |
          a5:4 f#5:2 d5:2 e5:4 f#5:4 | g#5:4 e5:2 c#5:2 e5:4 g#5:4 | f#5:4 d5:4 b4:4 d5:4 | c#5:4 f#5:4 e5:2 c#5:2 a4:4`,
    str: 'f#3+a3:16 | e3+a3:16 | f#3+b3:16 | e3+g#3:16 | f#3+a3:16 | e3+g#3:16 | d3+f#3:16 | c#3+f#3:16',
    pizz: progOf(R, pB, pizz),
    gtr: progOf(R, pB, tock),
    bell: '/2 -:16 | -:8 b5 a5 f#5 e5 | -:16 | -:8 e6 b5 g#5 e5 | -:16 | -:8 c#6 g#5 e5 c#5 | -:16 | -:8 a5 f#5 c#5 a4',
  };
  const Cs = {
    bars: 8, perc,
    box: 'b5:8 f#5:8 | d5:8 b4:8 | g#5:8 d5:8 | b4:16 | a5:8 e5:8 | c#5:8 a4:8 | f#5:4 c#5:4 a4:4 f#4:4 | c#5:16',
    str: 'b2+f#3+b3:32 | g#2+d3+g#3:32 | a2+e3+a3:32 | f#2+c#3+f#3:32',
    pizz: progOf(R, pC, (r) => `${r}':4 -:12`),
    gtr: progOf(R, pC, (r) => `${r}:8 ${r}' ${r}' ${r}' ${r}' ${oct(r, 1)}:4`),
    drums: { k: 'X.......X.......', s: '........X.......', h: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'X.X.X.X.........', s: '........xxxxxxxx' } },
  };
  return {
    bpm: 116, bar: 16, beat: 4, gain: 0.8, delay: 0.5, scale: 'b c# d e f# g# a',
    ch: {
      str: { inst: 'pad', vol: 0.78, cut: 1800, att: 0.6, rel: 1.2, vib: 6, rev: 0.6, lo: 1, hi: 0.7 },
      pizz: { inst: 'bass', vol: 0.34, cut: 520, wave: 'triangle' },
      box: { inst: 'bell', vol: 0.8, ratio: 5, index: 1.3, dec: 1.3, rev: 0.5, del: 0.3, lo: 1, hi: 0.6 },
      bell: { inst: 'bell', vol: 0.3, ratio: 3.5, index: 1.5, dec: 1.2, rev: 0.6, del: 0.3, lo: 1, hi: 0.5 },
      perc: { inst: 'drums', vol: 1.1, rev: 0.2, lo: 1, hi: 0.6 },
      drums: { inst: 'drums', vol: 0.64, rev: 0.08, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.24, drive: 5, cut: 3800, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B A C B', loop: 0,
  };
})();

// — dunes (realm 7): G double harmonic (hijaz), 9/8 aksak (2+2+2+3); a nasal shawm over oud and hand drums —
TRACKS.dunes = (() => {
  const C = { g: 'g3+b3+d4', ab: 'ab3+c4+eb4', cm: 'g3+c4+eb4', bm: 'b3+d4+f#4', eb: 'g3+b3+eb4' };
  const R = { g: 'g1', ab: 'ab1', cm: 'c2', bm: 'b1', eb: 'eb2' };
  const Gt = { g: 'g2', ab: 'ab2', cm: 'c3', bm: 'b2', eb: 'g2' };
  const OUD = { g: 'g3 b3 d4 b3 c4 b3 ab3 b3 g3', ab: 'ab3 c4 eb4 c4 d4 c4 b3 c4 ab3', cm: 'c4 eb4 g4 eb4 f#4 eb4 d4 eb4 c4', bm: 'b3 d4 f#4 d4 eb4 d4 c4 d4 b3', eb: 'g3 b3 eb4 b3 d4 b3 c4 b3 g3' };
  const ost = (r) => { const o = oct(r, 1); return `${r}:4 ${o}:2 ${r}:2 ${r}:4 ${o}:2 ${r}' ${r}' ${o}:2`; };
  const pA = 'g ab g ab cm cm ab g', pB = 'cm cm bm bm ab ab g g', pC = 'g g ab ab eb eb ab g';
  const layer = (p) => ({ drone: progOf(C, p, (c) => oct(c.split('+')[0], -1) + '+' + oct(c.split('+')[2], -1) + ':18'), bass: progOf(R, p, ost), gtr: progOf(Gt, p, ost) });
  const perc = { d: 'X.......X.........', e: '....x.......x.x.x.', a: 'o.o.o.o.o.o.o.o.o.', fill: { d: 'X.......X...x.x.x.', e: '.x.xx.x.x.x.x.x.x.', a: 'o.o.o.o.o.o.o.o.o.' } };
  const drums = { k: 'X.......X.......x.', s: '....X.......X.....', h: 'x.x.x.x.x.x.x.x.x.', b: 'X' + '.'.repeat(35), c: once(8, 18), fill: { k: 'X.......X.........', s: '....x.x.x.x.xxxxxx', b: 'X.................' } };
  const A = {
    bars: 8, ...layer(pA), perc, drums,
    oud: '/2 ' + progOf(OUD, pA, (o) => o),
    zurna: `d5:6 eb5:4 d5:4 c5:2 b4:2 | c5:4 b4:2 ab4:2 b4:4 c5:6 | b4:4 ab4:4 g4:10 | ab4:2 b4:2 c5:2 d5:2 eb5:4 d5:6 |
            g5:6 f#5:2 eb5:2 d5:2 eb5:6 | c5:4 d5:2 eb5:2 d5:4 c5:2 b4:4 | c5:4 b4:4 ab4:4 b4:6 | g4:12 -:6`,
  };
  const B = {
    bars: 8, ...layer(pB), perc, drums: { ...drums, h: undefined, r: 'x.x.x.x.x.x.x.x.x.' },
    oud: '/2 ' + progOf(OUD, pB, (o) => o),
    zurna: `g5:4 ab5:2 g5:2 f#5:4 eb5:6 | f#5:2 g5:2 ab5:4 g5:4 eb5:2 c5:4 | d5:4 eb5:2 d5:2 c5:4 b4:6 | f#5:6 eb5:2 d5:2 c5:2 b4:6 |
            c6:6 b5:2 ab5:2 g5:2 ab5:6 | eb5:4 f#5:2 g5:2 ab5:4 g5:6 | b5:4 ab5:4 g5:4 f#5:2 g5:4 | d5:6 c5:2 b4:2 ab4:2 g4:6`,
    bell: '-:36 | d6:18 | -:54 | g5:18 | -:18',
  };
  const Cs = {
    bars: 8, ...layer(pC), perc, drums: { ...drums, k: 'X...X...X...X.x.x.' },
    oud: '/2 ' + progOf({ g: 'g4', ab: 'ab4', eb: 'eb4' }, pC, (n) => rep(n, 9)),
    zurna: '-:18 | -:18 | -:18 | -:18 | -:18 | -:18 | -:18 | d5:6 c5:4 b4:4 ab4:4',
  };
  return {
    bpm: 132, bar: 18, beat: 4, gain: 0.8, scale: 'g ab b c d eb f#',
    ch: {
      drone: { inst: 'pad', vol: 0.55, cut: 600, att: 1.5, rel: 2, rev: 0.5, lo: 1, hi: 0.7 },
      bass: { inst: 'bass', vol: 0.3, cut: 380 },
      oud: { inst: 'pluck', vol: 0.8, bright: 0.75, rev: 0.35, del: 0.2, lo: 1, hi: 0.5 },
      zurna: { inst: 'lead', vol: 0.14, drive: 2.2, cut: 2800, wave2: 'square', att: 0.02, vib: 12, rev: 0.4, del: 0.25, lo: 1, hi: 0.9 },
      bell: { inst: 'bell', vol: 0.3, ratio: 1.41, index: 2, dec: 2, rev: 0.7, del: 0.3, lo: 1, hi: 0.5 },
      perc: { inst: 'drums', vol: 0.6, rev: 0.25, lo: 1, hi: 0.8 },
      drums: { inst: 'drums', vol: 0.7, rev: 0.08, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.22, drive: 6, cut: 3800, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B A C B', loop: 0,
  };
})();

// — maw (realm 8): C# phrygian, 86 bpm; a lub-dub heartbeat bass, a moaning choir and a wet, wobbling growl —
TRACKS.maw = (() => {
  const C = { cm: 'c#3+e3+g#3', d: 'd3+f#3+a3', a: 'c#3+e3+a3', bm: 'b2+d3+f#3', e: 'b2+e3+g#3', fm: 'c#3+f#3+a3' };
  const R = { cm: 'c#2', d: 'd2', a: 'a1', bm: 'b1', e: 'e2', fm: 'f#1' };
  const lub = (r) => `${r}!:2 -:1 ${r}:5 ${r}!:2 -:1 ${r}:5`;
  const chew = (g) => `${g}:3 ${g}:5 ${g}:3 ${g}' ${g}' ${g}' ${g}' ${g}'`;
  const pA = 'cm d cm d a bm d cm', pB = 'fm e d cm fm e d d', pC = 'cm cm d d bm bm d cm';
  const layer = (p) => ({ pad: progOf(C, p, (c) => c + ':16'), heart: progOf(R, p, lub), gtr: progOf(R, p, chew) });
  const perc = { d: 'X..x....X..x....', a: '..o.....o.o.....' };
  const A = {
    bars: 8, ...layer(pA), perc,
    throat: `c#4:6 d4:2 c#4:8 | a3:4 b3:2 a3:2 f#3:8 | g#3:4 a3:4 b3:4 c#4:4 | d4:6 e4:2 d4:4 a3:4 |
             e4:6 d4:2 c#4:4 a3:4 | b3:6 c#4:2 d4:4 f#4:4 | e4:4 d4:4 c#4:4 b3:2 a3:2 | c#4:12 -:4`,
    drip: '-:6 g#5:2 -:8 | -:2 c#6:2 -:4 e5:2 -:6',
    drums: { k: 'X..x....X..x....', s: '........X.......', l: '......x.......x.', h: 'x.x.x.x.x.x.x.x.', c: once(8), fill: { k: 'X..x....X.......', s: '........x.x.x.xx', l: '....x.x.........' } },
  };
  const B = {
    bars: 8, ...layer(pB), perc,
    throat: `f#4:6 g#4:2 a4:8 | g#4:4 e4:4 b3:8 | a4:6 g#4:2 f#4:4 d4:4 | e4:6 d4:2 c#4:8 |
             f#4:4 a4:4 c#5:8 | b4:6 a4:2 g#4:4 e4:4 | f#4:4 e4:4 d4:4 a3:4 | d4:8 e4:4 d4:4`,
    drip: '-:6 a5:2 -:8 | -:2 f#5:2 -:4 c#6:2 -:6',
    drums: { k: 'X..x..x.X..x..x.', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'X..x..x.X.......', s: '....X...x.xxxxxx', m: '..x.x...........' } },
  };
  const Cs = {
    bars: 8, ...layer(pC), perc: { ...perc, a: 'o.o.o.o.o.o.o.o.' },
    heart: progOf(R, pC, (r) => rep(`${r}!:2 - ${r}`, 4)),
    pad: 'c#3+e3+g#3:32 | d3+f#3+a3:32 | b2+d3+f#3:32 | d3+f#3+a3:16 | c#3+e3+g#3:16',
    drip: 'c#6:2 -:6 g#5:2 -:6 | -:4 e5:2 -:10',
    drums: { k: 'X.xxX.xxX.xxX.xx', s: '....X.......X...', l: 'x...x...x...x...', c: once(4), fill: { k: 'XxxxXxxxXxxxXxxx', s: '....X...xxxxxxxx' } },
  };
  return {
    bpm: 86, bar: 16, beat: 4, gain: 0.8, scale: 'c# d e f# g# a b',
    ch: {
      pad: { inst: 'pad', vol: 0.8, choir: 2, att: 0.9, rel: 1.6, rev: 0.6, vib: 9, lo: 1, hi: 0.6 },
      heart: { inst: 'bass', vol: 0.3, cut: 240, wave: 'triangle' },
      throat: { inst: 'lead', vol: 0.15, drive: 3, cut: 900, wave2: 'sawtooth', att: 0.05, vib: 28, rev: 0.4, del: 0.3, lo: 1, hi: 0.8 },
      drip: { inst: 'pluck', vol: 1.1, bright: 0.15, rev: 0.6, del: 0.5, lo: 1, hi: 0.5 },
      perc: { inst: 'drums', vol: 0.5, rev: 0.25, lo: 1, hi: 0.7 },
      drums: { inst: 'drums', vol: 0.66, rev: 0.1, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.22, drive: 7, cut: 3000, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B A C B', loop: 0,
  };
})();

// — lightless (realm 9): F lydian, 5/4 (3+2) at 66 bpm; vast and sparse, one fragile glass melody (the First Flame) —
const FLAME = 'f4:4 c5:4 b4:4 c5:8 | e5:8 d5:4 c5:8';          // the First Flame's motif (two 5/4 bars), reprised in finale3
TRACKS.lightless = (() => {
  const gtr = (s) => s.split(' ').map((r) => `${r}:12 ${r}' ${r}' ${r}' ${r}' ${oct(r, 1)}:4`).join(' | ');
  const perc = { b: once(2, 20), r: '..........o.........' };
  const A = {
    bars: 8, perc,
    glass: `${FLAME} | -:4 d5:4 b4:4 g4:8 | a4:20 | f4:4 c5:4 b4:4 c5:8 | a5:8 g5:4 e5:8 | d5:4 b4:4 g4:4 a4:8 | f4:20`,
    air: 'a3+c4+e4:40 | b3+d4+g4:40 | a3+c4+f4:40 | a3+c4+e4:40',
    choir: 'a2+c3+e3:40 | b2+d3+g3:40 | a2+c3+f3:40 | a2+c3+e3:40',
    void: 'f1+c2:160',
    bass: 'f2:20 | f2:20 | g2:20 | f2:20 | d2:20 | a1:20 | g1:20 | f1:20',
    gtr: gtr('f2 f2 g2 f2 d2 a1 g2 f2'),
    drums: { k: 'X.....x.....X.......', s: '........X.......X...', h: 'x...x...x...x...x...', c: once(8, 20), fill: { k: 'X.....x.....X.......', s: '........x.x.x.x.xxxx', l: '..........x.x.......' } },
  };
  const B = {
    bars: 8, perc,
    glass: `-:4 a4:4 d5:4 f5:8 | e5:8 c5:4 a4:8 | b4:4 d5:4 g5:12 | e5:4 c5:4 a4:12 |
            f5:4 e5:4 d5:4 a4:8 | g5:8 e5:4 b4:8 | d5:4 c5:4 b4:4 g4:8 | b4:20`,
    air: 'f3+a3+d4:20 | e3+a3+c4:20 | d3+g3+b3:20 | c3+f3+a3:20 | d3+f3+a3:20 | e3+g3+b3:20 | d3+g3+b3:40',
    choir: 'd2+f2+a2:20 | c2+e2+a2:20 | b1+d2+g2:20 | a1+c2+f2:20 | a1+d2+f2:20 | b1+e2+g2:20 | b1+d2+g2:40',
    void: 'd2+a2:80 | g1+d2:80',
    bass: 'd2:20 | a1:20 | g1:20 | f1:20 | d2:20 | e2:20 | g1:40',
    gtr: gtr('d2 a1 g2 f2 d2 e2 g2 g2'),
    drums: { k: 'X.....x.....X...x...', s: '........X.......X...', r: 'x...x...x...x...x...', c: once(4, 20), fill: { k: 'X.....x.....X.......', s: '........x...x.x.xxxx' } },
  };
  const Cs = {
    bars: 8, perc: { b: once(4, 20) },
    glass: '-:40 | f5:4 c6:4 b5:12 | -:40 | e6:8 d6:4 c6:8 | -:40',
    air: 'b3+e4+a4:80 | a3+d4+g4:80',
    choir: 'e2+a2+b2:80 | d2+g2+a2:80',
    void: 'f1+c2:160',
    gtr: 'f2:20 | f2:20 | e2:20 | e2:20 | d2:20 | d2:20 | c2:20 | c2:20',
    drums: { k: 'X...................', b: 'X' + '.'.repeat(39), s: '................X...', l: '........x.x.x.......', c: once(4, 20) },
  };
  return {
    bpm: 66, bar: 20, beat: 4, gain: 0.85, delay: 1, scale: 'f g a b c d e',
    ch: {
      void: { inst: 'pad', vol: 0.45, cut: 300, att: 4, rel: 4, rev: 0.5 },
      air: { inst: 'pad', vol: 0.3, wave: 'sine', cut: 3000, att: 2.5, rel: 3, vib: 4, rev: 0.8, lo: 1, hi: 0.7 },
      bass: { inst: 'bass', vol: 0.22, cut: 220, wave: 'triangle' },
      glass: { inst: 'bell', vol: 1.0, ratio: 1, index: 0.9, dec: 3.2, rev: 0.9, del: 0.5, lo: 1, hi: 0.8 },
      perc: { inst: 'drums', vol: 0.5, rev: 0.6, lo: 1, hi: 0.6 },
      choir: { inst: 'pad', vol: 0.9, choir: 1, att: 1.2, rel: 2, rev: 0.7, lo: 0, hi: 0.9 },
      drums: { inst: 'drums', vol: 0.85, rev: 0.2, lo: 0, hi: 1 },
      gtr: { inst: 'lead', vol: 0.22, drive: 5, cut: 3000, power: 1, rev: 0.25, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A B A C', loop: 0,
  };
})();

// — boss2 (Circle II Guardians): G# minor with a phrygian a, 7/8 (2+2+3); a carnival calliope over a lurching riff —
TRACKS.boss2 = (() => {
  const r1 = "g#2' g#2' d#3:2 g#2' g#2' e3:2 g#2' g#2' f#3:2 e3:2", r2 = "g#2' g#2' d#3:2 g#2' g#2' e3:2 a3:2 g#3:2 f#3 e3";
  const r3 = "e2' e2' b2:2 e2' e2' c#3:2 e2' e2' d#3:2 b2:2", r4 = "f#2' f#2' c#3:2 f#2' f#2' d#3:2 a2:2 a#2:2 b2 c#3";
  const riff = [r1, r2, r1, r3, r1, r2, r3, r4].join(' | ');
  const perc = { b: once(2, 14), a: 'o.o.o.o.o.o.o.' };
  const A = {
    bars: 8, lead: riff, bass: oct(riff, -1), perc,
    organ: 'g#4:4 b4:4 d#5:6 | e5:4 d#5:4 b4:6 | c#5:4 b4:4 g#4:6 | g#4:4 b4:4 e5:6 | d#5:4 e5:4 f#5:6 | g#5:4 f#5:2 e5:2 d#5:6 | e5:4 b4:4 g#4:6 | f#4:4 a4:4 a#4:6',
    pad: 'g#3+b3+d#4:42 | g#3+b3+e4:14 | g#3+b3+d#4:14 | g#3+b3+e4:14 | f#3+a#3+c#4:28',
    drums: { k: 'X.x.....X.x...', s: '....X......X..', h: 'x.x.x.x.x.x.x.', c: once(4, 14), fill: { k: 'X.x.....X.....', s: '....X...x.xxxx', l: '.........x.x..' } },
  };
  const pmp = (r) => `${r}' ${r}' ${r}:2 ${r}' ${r}' ${r}:2 ${r}:6`;
  const roots = 'e2 f#2 g#2 g#2 e2 f#2 d#2 d#2'.split(' ');
  const B = {
    bars: 8, perc,
    organ: 'b5:4 g#5:4 e5:6 | f#5:4 a#5:4 c#6:6 | b5:4 d#6:4 g#5:6 | g#5:2 a5:2 b5:2 c#6:2 b5:6 | e6:4 d#6:4 b5:6 | c#6:4 a#5:4 f#5:6 | d#5:4 f#5:4 a#5:6 | a#5:4 a5:4 g#5:6',
    lead: roots.map(pmp).join(' | '),
    bass: roots.map((r) => pmp(oct(r, -1))).join(' | '),
    pad: 'e3+g#3+b3:14 | f#3+a#3+c#4:14 | g#3+b3+d#4:28 | e3+g#3+b3:14 | f#3+a#3+c#4:14 | f#3+a#3+d#4:28',
    bell: 'g#5:14 | -:42 | e5:14 | -:28 | d#5:14',
    drums: { k: 'X.x.X.x.X.x.x.', s: '....X......X..', r: 'x.x.x.x.x.x.x.', c: once(4, 14), fill: { k: 'X.x.X.x.......', s: '........xxxxxx' } },
  };
  const g = "g#2:6 g#2' g#2' a2:6 | g#2:6 g#2' g#2' e2:6 | g#2:6 g#2' g#2' a2:6 | f#2:6 f#2' f#2' d#2:6";
  const Cs = {
    bars: 8, lead: g, bass: oct(g, -1), perc,
    organ: 'd#5:14 | e5:14 | d#5:14 | c#5:7 a#4:7',
    pad: 'g#2+d#3+g#3:28 | e2+b2+e3:14 | f#2+c#3+f#3:14',
    bell: 'g#4:14 | -:14 | a4:14 | -:14',
    drums: { k: 'X.....x.......', s: '........X.....', h: 'x...x...x...x.', c: once(4, 14), fill: { k: 'X.X.X.X.......', s: '........xxxxxx' } },
  };
  return {
    bpm: 146, bar: 14, beat: 4, gain: 0.8, scale: 'g# a a# b c# d# e f#',
    ch: {
      pad: { inst: 'pad', vol: 1.0, choir: 1, att: 0.3, rel: 0.9, rev: 0.5, lo: 1, hi: 0.6 },
      bass: { inst: 'bass', vol: 0.36, cut: 430 },
      organ: { inst: 'lead', vol: 0.18, drive: 1.2, cut: 3200, wave2: 'square', oct2: 1, att: 0.01, rev: 0.35, del: 0.2 },
      bell: { inst: 'bell', vol: 0.5, ratio: 1.41, index: 3, rev: 0.6, del: 0.3 },
      perc: { inst: 'drums', vol: 0.32, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.58, rev: 0.07, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.26, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A A B A C B', loop: 0,
  };
})();

// — finale2 (Vigil, the Frozen Hour): B harmonic minor, 140 bpm; a clockwork harpsichord over a gallop, then midnight tolls —
TRACKS.finale2 = (() => {
  const roots = 'b2 b2 g2 f#2 b2 b2 e2 f#2'.split(' ');
  const tri = { b2: 'b3+d4+f#4', g2: 'b3+d4+g4', 'f#2': 'a#3+c#4+f#4', e2: 'b3+e4+g4' };
  const tick = { i: 'x.......x.......', e: '....x.......x...' };
  const I = {
    bars: 4, perc: { ...tick, b: once(1) },
    box: '/2 b4 f#5 d5 f#5 b5 f#5 d5 f#5 | g4 e5 b4 e5 g5 e5 b4 e5 | f#4 c#5 a#4 c#5 f#5 c#5 a#4 c#5 | f#4 c#5 a#4 c#5 f#5 a#5 c#6 a#5',
    bass: 'b1:16 | b1:16 | f#1:16 | f#1:8 f#1:2 a#1:2 c#2:2 e2:2',
    pad: 'b2+f#3+b3:32 | a#2+c#3+f#3:32',
    drums: { l: '.'.repeat(48) + 'x...x...x.x.xxxx', s: '.'.repeat(56) + 'x.x.xxxx' },
  };
  const A = {
    bars: 8, perc: tick,
    lead: roots.map(chug).join(' | '),
    bass: roots.map((r) => gal(oct(r, -1))).join(' | '),
    pad: roots.map((r) => tri[r] + ':16').join(' | '),
    harp: `b4 c#5 d5 e5 f#5 e5 d5 c#5 b4 c#5 d5 f#5 b5:4 | a#5 b5 c#6 b5 a#5 f#5 d5 b4 f#5:4 d5:4 |
           g5 f#5 e5 d5 e5 d5 c#5 b4 c#5 d5 e5 g5 b5:4 | a#5 f#5 c#5 a#4 c#5 f#5 a#5 c#6 a#5:8 |
           d6 c#6 b5 a#5 b5 f#5 d5 f#5 b4:4 d5:4 | f#5 g5 f#5 e5 d5 e5 d5 c#5 b4:8 |
           e5 f#5 g5 a#5 b5 a#5 g5 e5 g5:4 b5:4 | c#6:2 a#5:2 f#5:2 c#5:2 a#4:2 c#5:2 f#5:4`,
    drums: { k: 'x.x.x.x.x.x.x.x.', s: '....X.......X...', h: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x.x.x.x.x.x.....', s: '....X...x.x.xxxx', h: 'x.x.x.x.........' } },
  };
  const B = {
    bars: 8, perc: tick,
    box: `f#5:4 e5:2 d5:2 b5:6 f#5:2 | g5:4 f#5:2 e5:2 d5:8 | e5:4 g5:2 b5:2 e6:6 d6:2 | c#6:4 a#5:4 f#5:8 |
          d6:4 c#6:2 b5:2 f#5:6 b5:2 | b5:4 a#5:2 b5:2 g5:8 | e5:4 g5:4 b5:4 c#6:4 | a#5:8 c#6:4 a#5:4`,
    harp: '/2 ' + 'b3 f#4 d4 f#4 b3 f#4 d4 f#4 | b3 g4 d4 g4 b3 g4 d4 g4 | b3 g4 e4 g4 b3 g4 e4 g4 | a#3 f#4 c#4 f#4 a#3 f#4 c#4 f#4 | b3 f#4 d4 f#4 b3 f#4 d4 f#4 | b3 g4 d4 g4 b3 g4 d4 g4 | b3 g4 e4 g4 b3 g4 e4 g4 | a#3 f#4 c#4 f#4 a#3 f#4 c#4 f#4',
    lead: 'b2:16 | g2:16 | e2:16 | f#2:16 | b2:16 | g2:16 | e2:16 | f#2:8 f#2:2 f#2:2 f#2:2 f#2:2',
    bass: [x16('b1'), x16('g1'), x16('e1'), x16('f#1'), x16('b1'), x16('g1'), x16('e1'), x16('f#1')].join(' | '),
    pad: 'b2+d3+f#3:16 | b2+d3+g3:16 | b2+e3+g3:16 | a#2+c#3+f#3:16 | b2+d3+f#3:16 | b2+d3+g3:16 | b2+e3+g3:16 | a#2+c#3+f#3:16',
    drums: { k: 'x.....x.x.....x.', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x.....x.x.......', s: '....X...xxxxxxxx' } },
  };
  const C = {                                     // midnight: twelve tolls, then the clock lunges
    bars: 8, perc: tick,
    toll: rep('b3:8', 12) + ' | -:32',
    lead: rep('b2:8', 12) + " f#2:2 f#2:2 g2:2 g2:2 a#2:2 a#2:2 b2:2 c#3:2 | d3' d3' e3' e3' f#3:4 a#3:8",
    bass: 'b1:16 | b1:16 | b1:16 | b1:16 | b1:16 | b1:16 | f#1:16 | f#1:16',
    pad: 'b2+f#3+b3:96 | a#2+c#3+f#3:32',
    drums: { b: 'X.......'.repeat(12) + '.'.repeat(32), k: '.'.repeat(96) + 'x.x.x.x.x.x.x.x.xxxxxxxxxxxxxxxx', s: '.'.repeat(112) + '....x.x.x.xxxxxx', c: once(8) },
  };
  return {
    bpm: 140, bar: 16, beat: 4, gain: 0.8, delay: 0.5, scale: 'b c# d e f# g a#',
    ch: {
      pad: { inst: 'pad', vol: 1.1, choir: 2, att: 0.3, rel: 1, rev: 0.6, vib: 5, lo: 1, hi: 0.7 },
      bass: { inst: 'bass', vol: 0.35, cut: 430 },
      box: { inst: 'bell', vol: 1.1, ratio: 5, index: 1.3, dec: 1.4, rev: 0.5, del: 0.3 },
      harp: { inst: 'pluck', vol: 1.3, bright: 0.95, rev: 0.3, del: 0.15 },
      toll: { inst: 'bell', vol: 0.8, ratio: 1.41, index: 3, dec: 3, rev: 0.7, del: 0.2 },
      perc: { inst: 'drums', vol: 0.9, rev: 0.25, lo: 1, hi: 0.8 },
      drums: { inst: 'drums', vol: 0.66, rev: 0.08, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.21, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { I, A, B, C },
    order: 'I A A B C A B', loop: 1,
  };
})();

// — boss3 (Circle III Guardians): E Hungarian minor, 12/8 triplet gallop at 126; a dark brass section over the riff —
TRACKS.boss3 = (() => {
  const r1 = "e2' e2' e2' g2' g2' f#2' e2' e2' e2' a#2' a#2' b2", r2 = "e2' e2' e2' g2' g2' f#2' e2' e2' e2' c3:2 b2";
  const r3 = "e2' e2' e2' g2' g2' a#2' b2:3 d#3:2 e3", r4 = "c3:3 b2:3 g2' g2' g2' f#2' e2' d#2'";
  const riff = [r1, r2, r1, r3, r1, r2, r4, "b2:2 b2 b2:2 b2 d#3:2 d#3 f#3' f#3' f#3'"].join(' | ');
  const perc = { b: once(2, 12), d: 'x.....x.....', a: 'o.oo.oo.oo.o' };
  const A = {
    bars: 8, lead: riff, bass: oct(riff, -1), perc,
    horns: 'e4+b4:6 f#4+b4:3 g4+b4:3 | b4:9 a#4:3 | c5+e4:6 b4+d#4:3 a#4+c4:3 | b4+d#4:12 | g4+c4:6 c5+e4:3 e5+g4:3 | d#5+g4:9 b4+d#4:3 | c5+e4:3 a#4:3 g4:3 e4:3 | f#4+b3:6 d#4+b3:6',
    pad: 'e3+g3+b3:24 | e3+g3+c4:12 | d#3+f#3+b3:12 | e3+g3+c4:12 | d#3+g3+b3:12 | e3+a#3+c4:12 | d#3+f#3+b3:12',
    drums: { k: 'X.xX.xX.xX.x', s: '...X.....X..', r: 'x..x..x..x..', c: once(8, 12), fill: { k: 'x..x..x.....', s: '......x.xxxx' } },
  };
  const gal3 = (r) => (r === 'g2' ? "g2' g2' g2' b2' b2' b2' d#3' d#3' d#3' b2' b2' b2'" : rep(`${r}:2 ${r}`, 4));
  const roots = 'c3 c3 b2 b2 e2 e2 g2 b2'.split(' ');
  const B = {
    bars: 8, perc,
    horns: 'e5+c5:6 g5+c5:3 e5+g4:3 | c5+e4:9 e5+g4:3 | d#5+b4:6 f#5+b4:3 d#5+f#4:3 | b4+d#4:12 | g5+b4:6 f#5+b4:3 e5+g4:3 | b4+e4:9 e5+g4:3 | d#5+g4:6 b4+d#4:3 g4+d#4:3 | f#4+d#4:3 a#4+e4:3 b4+d#4:6',
    lead: roots.map(gal3).join(' | '),
    bass: roots.map((r) => rep(`${oct(r, -1)}:2 ${oct(r, -1)}`, 4)).join(' | '),
    pad: 'e3+g3+c4:24 | d#3+f#3+b3:24 | e3+g3+b3:24 | d#3+g3+b3:12 | d#3+f#3+b3:12',
    bell: 'e5:12 | -:36 | b4:12 | -:36',
    drums: { k: 'X..X..X..X..', s: '...X.....X..', h: 'x.xx.xx.xx.x', c: once(4, 12), fill: { k: 'X..X..X.....', s: '......xxxxxx' } },
  };
  const g = "e2:12 | c3:12 | a#2' a#2' a#2' a#2' a#2' a#2' b2:6 | b2:12";
  const Cs = {
    bars: 8, lead: g, bass: oct(g, -1), perc,
    horns: 'b4+e5:12 | c5+g5:12 | a#4+e5:6 b4+d#5:6 | b4+f#5:12',
    pad: 'e3+g3+b3:12 | e3+g3+c4:12 | e3+a#3+c4:6 d#3+f#3+b3:6 | d#3+f#3+b3:12',
    bell: 'e5:12 | -:36',
    drums: { k: 'X.....X.....', s: '......X.....', l: '...x.....x.x', c: once(4, 12), fill: { k: 'X.X.X.X.....', s: '......xxxxxx' } },
  };
  return {
    bpm: 126, bar: 12, beat: 3, gain: 0.8, scale: 'e f# g a# b c d#',
    ch: {
      pad: { inst: 'pad', vol: 1.0, choir: 1, att: 0.3, rel: 0.9, rev: 0.5, lo: 1, hi: 0.6 },
      bass: { inst: 'bass', vol: 0.36, cut: 430 },
      horns: { inst: 'lead', vol: 0.26, drive: 1.6, cut: 1800, wave2: 'sawtooth', att: 0.04, vib: 6, rev: 0.4, del: 0.2 },
      bell: { inst: 'bell', vol: 0.5, ratio: 1.41, index: 3, rev: 0.6, del: 0.3 },
      perc: { inst: 'drums', vol: 0.32, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.62, rev: 0.07, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.25, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
    },
    sec: { A, B, C: Cs },
    order: 'A A B A C B', loop: 0,
  };
})();

// — finale3 (Nox, the Hunger Below the Flame): F minor against F lydian, 160 bpm; the First Flame motif becomes the
//   battle hymn (brass and choir in unison), then modulates up a tone. The biggest piece in the game. —
TRACKS.finale3 = (() => {
  const FLAME4 = 'f4:4 c5:4 b4:2 c5:6 | e5:6 d5:2 c5:8';            // lightless's motif in 4/4
  const r1 = "f2' f2' f2' f2' ab2:2 f2' f2' g2:2 f2' f2' db3:2 c3:2", r2 = "f2' f2' f2' f2' ab2:2 f2' f2' e2:2 f2:2 c3:2 db3:2";
  const r3 = "db2' db2' db2' db2' f2:2 db2' db2' eb2:2 db2' db2' ab2:2 g2:2", r4 = "c2' c2' c2' c2' e2:2 c2' c2' g2:2 bb2:2 ab2 g2 e2:2";
  const riff = [r1, r2, r1, r3, r1, r2, r3, r4].join(' | ');
  const perc = { b: 'X.....x...x.....', a: 'o.o.o.o.o.o.o.o.', i: '....x.......x...' };
  const I = {
    bars: 8, perc: { b: 'X' + '.'.repeat(31) },
    void: 'f1+c2:128',
    glass: 'f4:8 c5:8 | b4:4 c5:12 | e5:12 d5:4 | c5:16 | -:64',
    pad: '-:64 | f3+ab3+c4:32 | db3+f3+ab3:16 | c3+e3+g3:16',
    bass: '-:64 | f1:16 | f1:16 | db2:16 | c2:8 c2:2 e2:2 g2:2 bb2:2',
    drums: { l: '.'.repeat(96) + 'x...x...x...x...x.x.x.x.xxxxxxxx', s: '.'.repeat(112) + '........x.x.xxxx' },
  };
  const N = {
    bars: 8, lead: riff, bass: oct(riff, -1), perc,
    pad: 'f3+ab3+c4:48 | db3+f3+ab3:16 | f3+ab3+c4:32 | db3+f3+ab3:16 | c3+e3+g3:16',
    bell: 'f5:16 | -:48 | db5:16 | -:32 | e5:16',
    drums: { k: 'x.xx..x.x.xx..x.', s: '....X.......X...', h: 'x.x.x.x.x.x.x.x.', c: once(4), fill: { k: 'x.xx..x.x.......', s: '....X...x.x.xxxx', t: '............xx..', l: '..............xx' } },
  };
  const hero = `${FLAME4} | d5:4 f5:4 e5:2 d5:6 | d5:6 c5:2 bb4:8 |
                f4:4 c5:4 b4:2 c5:6 | e5:6 f5:2 g5:8 | a5:6 g5:2 f5:4 d5:4 | b4:4 d5:4 g5:8 |
                f5:6 g5:2 a5:4 bb5:4 | c6:8 bb5:4 g5:4 | a5:6 g5:2 e5:4 c5:4 | d5:4 e5:4 f5:4 a5:4 |
                bb5:6 a5:2 g5:4 f5:4 | e5:4 g5:4 c6:8 | f5:4 c6:4 b5:2 c6:6 | e6:6 d6:2 c6:8`;
  const hr = 'f2 f2 d2 bb2 f2 c3 d2 g2 bb2 c3 a2 d2 bb2 c3 f2 f2'.split(' ');
  const tri = { f2: 'f3+a3+c4', d2: 'd3+f3+a3', bb2: 'd3+f3+bb3', c3: 'c3+e3+g3', g2: 'd3+g3+b3', a2: 'c3+e3+a3' };
  const H = {
    bars: 16, hero, voice: oct(hero, -1),
    lead: hr.map(chug).join(' | '),
    bass: hr.map((r) => gal(oct(r, -1))).join(' | '),
    pad: hr.map((r) => tri[r] + ':16').join(' | '),
    bell: 'f5:16 | -:48 | f5:16 | -:48 | bb5:16 | -:48 | bb5:16 | -:16 | c6:16 | f6:16',
    perc,
    drums: { k: 'x.x.x.x.x.x.x.x.', s: '....X.......X...', r: 'x.x.x.x.x.x.x.x.', l: '.'.repeat(28) + 'x.x.', c: once(4), fill: { k: 'x.x.x.x.x.x.x.x.', s: '....X...x.xxxxxx', c: '................' } },
  };
  const C = {                                     // eclipse: the flame flickers between minor and lydian
    bars: 8, perc: { b: once(2), i: '........x.......' },
    glass: 'f5:4 c6:4 db6:2 c6:6 | -:16 | f5:4 c6:4 b5:2 c6:6 | -:16',
    void: 'f1+c2:64 | db2+ab2:32 | c2+g2:32',
    pad: 'f3+ab3+c4:16 | e3+g3+b3:16 | db3+f3+ab3:16 | c3+e3+g3:16',
    bass: 'f1:16 | e1:16 | db2:16 | c2:16',
    lead: 'f2:16 | e2:16 | db2:16 | c2:16 | f2:16 | e2:16 | db2:16 | c2:8 e2:4 g2:4',
    drums: { k: 'X.......X.......', s: '........X.......', l: '......x.......x.', c: once(4), fill: { k: 'X.X.X.X.X.X.X.X.', s: '....x.x.xxxxxxxx' } },
  };
  return {
    bpm: 160, bar: 16, beat: 4, gain: 0.8, scale: 'f g ab a bb b c db d eb e',
    ch: {
      void: { inst: 'pad', vol: 0.65, cut: 300, att: 3, rel: 3, rev: 0.5 },
      pad: { inst: 'pad', vol: 1.1, choir: 1, att: 0.3, rel: 1, rev: 0.6, vib: 5, lo: 1, hi: 0.7 },
      voice: { inst: 'pad', vol: 0.8, choir: 1, att: 0.06, rel: 0.4, vib: 7, rev: 0.6 },
      bass: { inst: 'bass', vol: 0.35, cut: 430 },
      glass: { inst: 'bell', vol: 1.0, ratio: 1, index: 0.9, dec: 3, rev: 0.8, del: 0.4 },
      bell: { inst: 'bell', vol: 0.5, ratio: 1.41, index: 3, rev: 0.6, del: 0.3 },
      perc: { inst: 'drums', vol: 0.32, rev: 0.3, lo: 1, hi: 0.5 },
      drums: { inst: 'drums', vol: 0.52, rev: 0.08, lo: 0, hi: 1 },
      lead: { inst: 'lead', vol: 0.25, drive: 7, cut: 4300, power: 1, rev: 0.12, lo: 0, hi: 1 },
      hero: { inst: 'lead', vol: 0.26, drive: 2, cut: 4500, wave2: 'sawtooth', oct2: 1, att: 0.02, vib: 9, rev: 0.3, del: 0.3, lo: 0.25, hi: 1 },
    },
    sec: { I, N, H, C, H2: { ...H, tr: 2 } },
    order: 'I N N H C N H2', loop: 1,
  };
})();

const TRACK_NAMES = Object.keys(TRACKS);

// ───────────────────────────── 6. compiler ─────────────────────────────────
const patCache = new Map();
function parsePattern(str) {                     // → { ev:[{s,d,n,v,st}], len, bars:[positions of "|"], bad:[tokens] }
  let p = patCache.get(str);
  if (p) return p;
  p = { ev: [], len: 0, bars: [], bad: [] };
  let def = 1;
  for (const tok of str.split(/\s+/)) {
    if (!tok) continue;
    if (tok === '|') { p.bars.push(p.len); continue; }
    if (tok[0] === '/') { def = +tok.slice(1) || 1; continue; }
    const m = /^([a-g#\d+]+|-)([!?']*)(?::(\d+))?$/.exec(tok);
    const d = m && m[3] ? +m[3] : def;
    if (!m) { p.bad.push(tok); continue; }
    if (m[1] !== '-') {
      const n = m[1].split('+').map(noteToMidi);
      if (n.some((x) => x == null)) p.bad.push(tok);
      else p.ev.push({ s: p.len, d, n, v: m[2].includes('!') ? 1.25 : m[2].includes('?') ? 0.6 : 1, st: m[2].includes("'") });
    }
    p.len += d;
  }
  patCache.set(str, p);
  return p;
}
const VEL = { X: 1, x: 0.75, o: 0.4 };
const compiled = new Map();
function compile(name) {
  let C = compiled.get(name);
  if (C) return C;
  const def = TRACKS[name], secs = {};
  for (const key in def.sec) {
    const sd = def.sec[key], total = sd.bars * def.bar, events = [];
    for (const chn in def.ch) {
      const part = sd[chn];
      if (!part) continue;
      if (typeof part === 'string') {
        const p = parsePattern(part);
        if (!p.len) continue;
        for (let base = 0; base < total; base += p.len) for (const e of p.ev) {
          const t = base + e.s;
          if (t < total) events.push({ t, ch: chn, n: e.n, d: Math.min(e.d, total - t), v: e.v, st: e.st });
        }
      } else {
        const fillAt = part.fill ? total - def.bar : total;
        const lanes = (obj, from, to) => {
          for (const k in obj) {
            if (!LANES[k] || !obj[k]) continue;
            const s = obj[k].replace(/[\s|]/g, '');
            for (let i = from; i < to; i++) { const c = s[(i - from) % s.length]; if (VEL[c]) events.push({ t: i, ch: chn, k, v: VEL[c] }); }
          }
        };
        lanes(part, 0, fillAt);
        if (part.fill) lanes(part.fill, fillAt, total);
      }
    }
    events.sort((a, b) => a.t - b.t);
    secs[key] = { steps: total, events, tr: sd.tr || 0 };
  }
  C = { secs, order: def.order.split(' '), loop: def.loop || 0 };
  compiled.set(name, C);
  return C;
}

// Static self-check of the composition data (bar sums, scale membership, loop lengths).
function validate() {
  const out = [];
  for (const name of TRACK_NAMES) {
    const def = TRACKS[name], scale = new Set(def.scale.split(' ').map((n) => noteToMidi(n + '4') % 12));
    for (const key of def.order.split(' ')) if (!def.sec[key]) out.push(`${name}: unknown section ${key}`);
    for (const key in def.sec) {
      const sd = def.sec[key], total = sd.bars * def.bar;
      for (const chn in sd) {
        const part = sd[chn], where = `${name}.${key}.${chn}`;
        if (chn === 'bars' || chn === 'tr') continue;
        if (!def.ch[chn]) { out.push(`${where}: no such channel`); continue; }
        if (typeof part === 'string') {
          const p = parsePattern(part);
          if (p.bad.length) out.push(`${where}: bad tokens ${p.bad.join(',')}`);
          if (p.len % def.bar) out.push(`${where}: length ${p.len} is not whole bars`);
          else if (total % p.len) out.push(`${where}: ${p.len} steps does not divide section (${total})`);
          for (const b of p.bars) if (b % def.bar) out.push(`${where}: bar line at step ${b}`);
          for (const e of p.ev) for (const n of e.n) if (!scale.has(n % 12)) out.push(`${where}: midi ${n} @${e.s} out of scale`);
        } else if (part) {
          for (const src of [part, part.fill || {}]) for (const k in src) {
            if (k === 'fill' || !src[k]) continue;
            const s = src[k].replace(/[\s|]/g, '');
            if (!LANES[k]) out.push(`${where}: unknown lane ${k}`);
            if (s.length % def.bar || total % s.length) out.push(`${where}.${k}: lane length ${s.length}`);
            if (/[^Xxo.]/.test(s)) out.push(`${where}.${k}: bad char`);
          }
        }
      }
    }
  }
  return out;
}

// ───────────────────────────── 7. sequencer ────────────────────────────────
class Player {
  constructor(G, name, t0) {
    const ctx = G.ctx, def = TRACKS[name];
    this.G = G; this.name = name; this.def = def; this.C = compile(name);
    this.step = 60 / def.bpm / def.beat;
    this.pos = 0; this.evI = 0; this.secT0 = t0; this.horizon = t0; this.dead = false;
    this.out = G.gain(def.gain, G.musicBus);
    this.wet = G.gain(def.gain, G.musicRev);
    this.del = G.gain(def.gain, G.musicDel);
    this.lfos = [];
    this.ch = {};
    G.plucks.clear();
    G.delay.delayTime.setValueAtTime(clamp((def.delay || 0.75) * (60 / def.bpm), 0.05, 1.4), t0);
    for (const k in def.ch) this.ch[k] = this.buildChannel(def.ch[k]);
  }
  buildChannel(c) {
    const G = this.G, ctx = G.ctx, inp = ctx.createGain(), lvl = ctx.createGain(), ch = { c, inp, lvl, lfo: null };
    const filter = (type, f, q) => { const b = ctx.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; return b; };
    let tail = inp;
    if (c.inst === 'lead') {                     // drive → waveshaper → cabinet lowpass
      const sh = ctx.createWaveShaper(), cab = filter('lowpass', c.cut || 3400, 0.8);
      inp.gain.value = c.drive || 1; sh.curve = G.distCurve;
      inp.connect(sh); sh.connect(cab); tail = cab;
    } else if (c.inst === 'bass') {              // gentle saturation so phones can hear it
      const sh = ctx.createWaveShaper();
      inp.gain.value = 1.6; sh.curve = G.warmCurve; inp.connect(sh); tail = sh;
    } else if (c.inst === 'pad' && c.choir) {    // parallel vowel formants ("ah" / darker "oh")
      const sum = ctx.createGain(), F = c.choir === 2 ? [[430, 2.2, 1], [850, 3, 0.5], [2500, 4, 0.15]] : [[700, 2.2, 1], [1150, 3, 0.55], [2700, 4, 0.2]];
      for (const [f, q, g] of F) { const b = filter('bandpass', f, q), bg = G.gain(g, sum); inp.connect(b); b.connect(bg); }
      const body = filter('lowpass', c.choir === 2 ? 450 : 600, 0.5); inp.connect(body); body.connect(G.gain(0.6, sum));
      tail = sum;
    } else if (c.cut) { const lp = filter('lowpass', c.cut, 0.7); inp.connect(lp); tail = lp; }
    tail.connect(lvl);
    lvl.gain.value = this.level(c, G.intensity);
    lvl.connect(this.out);
    if (c.rev) lvl.connect(G.gain(c.rev, this.wet));
    if (c.del) lvl.connect(G.gain(c.del, this.del));
    if (c.vib) {                                 // one shared vibrato LFO per channel
      const o = ctx.createOscillator(); o.frequency.value = 5.2;
      ch.lfo = G.gain(c.vib); o.connect(ch.lfo); o.start(); this.lfos.push(o);
    }
    return ch;
  }
  level(c, x) { return c.vol * lerp(c.lo == null ? 1 : c.lo, c.hi == null ? 1 : c.hi, x); }
  setIntensity(x, t) { for (const k in this.ch) { const ch = this.ch[k]; ch.lvl.gain.setTargetAtTime(this.level(ch.c, x), t, 0.3); } }
  // called by the lookahead timer; skips forward instead of bursting stale notes after a stall
  pump(now) {
    if (this.dead) return;
    if (now > this.horizon) this.secT0 += now - this.horizon + 0.02;
    this.schedule(now + LOOKAHEAD);
  }
  schedule(until) {
    const C = this.C;
    for (;;) {
      const sec = C.secs[C.order[this.pos]], ev = sec.events;
      while (this.evI < ev.length) {
        const e = ev[this.evI], t = this.secT0 + e.t * this.step;
        if (t >= until) { this.horizon = until; return; }
        const ch = this.ch[e.ch];
        INST[ch.c.inst](this.G, this, ch, t, e, sec.tr);
        this.evI++;
      }
      const end = this.secT0 + sec.steps * this.step;
      if (end >= until) { this.horizon = until; return; }
      this.secT0 = end; this.evI = 0;
      this.pos = this.pos + 1 < C.order.length ? this.pos + 1 : C.loop;
    }
  }
  stop(fade) {
    if (this.dead) return;
    this.dead = true;
    const t = this.G.ctx.currentTime;
    for (const n of [this.out, this.wet, this.del]) {
      n.gain.cancelScheduledValues(t); n.gain.setValueAtTime(n.gain.value, t); n.gain.linearRampToValueAtTime(0, t + fade);
    }
    setTimeout(() => this.dispose(), (fade + 0.3) * 1000);
  }
  dispose() {
    try {
      for (const o of this.lfos) o.stop();
      for (const n of [this.out, this.wet, this.del]) n.disconnect();
      for (const k in this.ch) this.ch[k].lvl.disconnect();
    } catch (e) { /* context may be closed */ }
  }
}

// ──────────────────────────────── 8. SFX ───────────────────────────────────
// A voice V = { G, ctx, t, p (pitch multiplier), out }. Primitives add sources to it.
function env(param, t, dur, vol, o) {
  const att = Math.min(o.att == null ? 0.003 : o.att, dur * 0.8), hold = o.hold || 0;
  param.setValueAtTime(0, t);
  param.linearRampToValueAtTime(vol, t + att);
  if (hold) param.setValueAtTime(vol, t + att + hold);
  param.exponentialRampToValueAtTime(Math.max(vol * 0.001, 1e-5), t + Math.max(dur, att + hold + 0.01));
}
function begin(V, src, t, dur) {
  src.start(t); src.stop(t + dur + 0.03);
  V.G.live++;
  src.onended = () => { V.G.live--; };
  if (t + dur > V.end) { V.end = t + dur; V.last = src; }
}
function lfo(V, rate, depth, param, t, dur) {
  const o = V.ctx.createOscillator(), g = V.ctx.createGain();
  o.frequency.value = rate; g.gain.value = depth; o.connect(g); g.connect(param);
  o.start(t); o.stop(t + dur + 0.03);
}
// oscillator with exponential pitch glide.  o: { at, att, hold, to, vib:[rate,depthHz], trem:[rate,depth] }
function tone(V, type, f0, f1, dur, vol, o = {}) {
  const ctx = V.ctx, t = V.t + (o.at || 0), osc = ctx.createOscillator(), g = ctx.createGain();
  osc.type = type; osc.frequency.setValueAtTime(f0 * V.p, t);
  if (f1 && f1 !== f0) osc.frequency.exponentialRampToValueAtTime(f1 * V.p, t + dur);
  env(g.gain, t, dur, vol, o);
  if (o.vib) lfo(V, o.vib[0], o.vib[1] * V.p, osc.frequency, t, dur);
  if (o.trem) lfo(V, o.trem[0], o.trem[1] * vol, g.gain, t, dur);
  osc.connect(g); g.connect(o.to || V.out);
  begin(V, osc, t, dur);
}
// filtered noise with a cutoff sweep.  o: { at, att, hold, q, rate, to, trem }
function nz(V, type, f0, f1, dur, vol, o = {}) {
  const ctx = V.ctx, t = V.t + (o.at || 0), src = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
  src.buffer = V.G.noise; src.loop = true; src.playbackRate.value = o.rate || 1;
  f.type = type; f.Q.value = o.q == null ? 0.8 : o.q; f.frequency.setValueAtTime(f0 * V.p, t);
  if (f1 && f1 !== f0) f.frequency.exponentialRampToValueAtTime(f1 * V.p, t + dur);
  env(g.gain, t, dur, vol, o);
  if (o.trem) lfo(V, o.trem[0], o.trem[1] * vol, g.gain, t, dur);
  src.connect(f); f.connect(g); g.connect(o.to || V.out);
  src.start(t, Math.random() * 1.5); src.stop(t + dur + 0.03);
  V.G.live++;
  src.onended = () => { V.G.live--; };
  if (t + dur > V.end) { V.end = t + dur; V.last = src; }
}
// 2-op FM for metal / bells / glass.  o: { at, att, f1, md (mod decay fraction) }
function fm(V, fc, ratio, index, dur, vol, o = {}) {
  const ctx = V.ctx, t = V.t + (o.at || 0), car = ctx.createOscillator(), mod = ctx.createOscillator(), mg = ctx.createGain(), g = ctx.createGain(), f = fc * V.p;
  car.frequency.setValueAtTime(f, t);
  if (o.f1) car.frequency.exponentialRampToValueAtTime(o.f1 * V.p, t + dur);
  mod.frequency.value = f * ratio;
  mg.gain.setValueAtTime(f * index, t); mg.gain.exponentialRampToValueAtTime(f * index * 0.02 + 0.01, t + dur * (o.md || 0.6));
  env(g.gain, t, dur, vol, o);
  mod.connect(mg); mg.connect(car.frequency); car.connect(g); g.connect(o.to || V.out);
  mod.start(t); mod.stop(t + dur + 0.03);
  begin(V, car, t, dur);
}
// distortion insert for a voice: returns the node to route into
function dist(V, drive, cut) {
  const ctx = V.ctx, inp = ctx.createGain(), sh = ctx.createWaveShaper(), lp = ctx.createBiquadFilter();
  inp.gain.value = drive; sh.curve = V.G.distCurve; lp.type = 'lowpass'; lp.frequency.value = cut;
  inp.connect(sh); sh.connect(lp); lp.connect(V.out);
  return inp;
}
const notes = (V, type, midis, gap, dur, vol, o = {}) => midis.forEach((m, i) => tone(V, type, mtof(m), 0, dur, vol, { ...o, at: (o.at || 0) + i * gap }));

const SFX = {};
// def(name, gain, fn, meta)  meta: { vary: ±3% pitch, rev: reverb send, del: delay send, duck: music duck depth, prio: bypass voice cap }
const def = (name, g, fn, meta) => { SFX[name] = { g, fn, ...(meta || {}) }; };
const C1 = { vary: 1 };

// — player weapons —
def('swing1', 0.55, (V) => { nz(V, 'bandpass', 600, 2600, 0.15, 1, { q: 1.6, att: 0.05 }); nz(V, 'highpass', 5000, 0, 0.08, 0.15, { at: 0.04, att: 0.02 }); }, C1);
def('swing2', 0.55, (V) => { nz(V, 'bandpass', 2900, 800, 0.14, 1, { q: 1.6, att: 0.04 }); nz(V, 'highpass', 6000, 0, 0.07, 0.15, { at: 0.03, att: 0.02 }); }, C1);
def('swing3', 0.75, (V) => { nz(V, 'bandpass', 350, 2000, 0.27, 1, { q: 1.2, att: 0.1 }); nz(V, 'lowpass', 900, 200, 0.22, 0.6, { at: 0.08, att: 0.03 }); tone(V, 'sawtooth', 190, 60, 0.26, 0.3, { at: 0.06, att: 0.05 }); }, C1);
def('punch', 0.6, (V) => { nz(V, 'bandpass', 1800, 500, 0.08, 1, { q: 1.2, att: 0.01 }); tone(V, 'sine', 170, 70, 0.08, 0.7); }, C1);
def('chakramThrow', 0.4, (V) => { nz(V, 'bandpass', 3200, 5200, 0.32, 0.8, { q: 9, att: 0.03, trem: [32, 0.6] }); tone(V, 'triangle', 900, 1500, 0.3, 0.35, { att: 0.02, vib: [30, 140], trem: [32, 0.5] }); }, C1);
def('chakramCatch', 0.4, (V) => { fm(V, 2100, 1.41, 2.5, 0.12, 1); nz(V, 'highpass', 6000, 0, 0.03, 0.5); }, C1);
// — impacts —
def('hit', 0.7, (V) => { nz(V, 'lowpass', 2600, 300, 0.09, 1); tone(V, 'square', 200, 55, 0.1, 0.5); tone(V, 'sine', 130, 50, 0.12, 0.8); }, C1);
def('hitHeavy', 0.9, (V) => { nz(V, 'lowpass', 2000, 180, 0.17, 1); tone(V, 'sine', 125, 36, 0.28, 1); tone(V, 'square', 150, 45, 0.14, 0.4); nz(V, 'bandpass', 3000, 1200, 0.05, 0.4); }, C1);
def('crit', 0.7, (V) => { nz(V, 'lowpass', 3000, 300, 0.09, 0.9); tone(V, 'sine', 140, 50, 0.12, 0.7); fm(V, 3300, 1.5, 2, 0.28, 0.5); tone(V, 'sine', 4400, 5600, 0.14, 0.25); nz(V, 'highpass', 7000, 0, 0.12, 0.3); }, { vary: 1, rev: 0.15 });
def('kill', 0.65, (V) => { nz(V, 'bandpass', 1400, 300, 0.2, 1, { q: 0.9 }); tone(V, 'sawtooth', 540, 85, 0.28, 0.45); tone(V, 'square', 270, 60, 0.22, 0.25, { at: 0.03 }); }, { vary: 1, rev: 0.1 });
def('squelch', 0.6, (V) => { nz(V, 'bandpass', 700, 160, 0.2, 1, { q: 3 }); tone(V, 'sine', 340, 80, 0.15, 0.8); tone(V, 'triangle', 160, 460, 0.08, 0.35, { at: 0.06 }); }, { vary: 1, rev: 0.08 });
def('pop', 0.7, (V) => { tone(V, 'sine', 260, 1500, 0.05, 0.8); nz(V, 'lowpass', 2600, 140, 0.26, 1, { at: 0.03 }); tone(V, 'square', 110, 38, 0.2, 0.35, { at: 0.03 }); nz(V, 'bandpass', 500, 140, 0.3, 0.6, { q: 2.5, at: 0.06 }); }, { vary: 1, rev: 0.15 });
def('splat', 0.4, (V) => { nz(V, 'lowpass', 1400, 180, 0.07, 1); tone(V, 'sine', 230, 70, 0.06, 0.6); }, { vary: 1 });
def('armorBreak', 0.55, (V) => { nz(V, 'highpass', 3200, 0, 0.2, 0.8); fm(V, 1700, 2.76, 3, 0.3, 0.7); fm(V, 2550, 1.93, 2, 0.2, 0.4, { at: 0.02 }); for (let i = 0; i < 5; i++) tone(V, 'sine', rnd(3000, 6500), 0, 0.06, 0.3, { at: 0.03 + i * 0.03 }); tone(V, 'sine', 160, 60, 0.1, 0.7); }, { vary: 1, rev: 0.15 });
// — player state —
def('playerHurt', 0.85, (V) => { tone(V, 'sine', 155, 42, 0.28, 1); nz(V, 'lowpass', 1500, 200, 0.14, 0.8); tone(V, 'square', 233, 220, 0.17, 0.3); tone(V, 'square', 247, 233, 0.17, 0.3); }, { vary: 1, duck: 0.3, prio: 1 });
def('secondWind', 0.6, (V) => {
  nz(V, 'bandpass', 300, 4500, 0.7, 0.7, { q: 2, att: 0.62 }); tone(V, 'sawtooth', 110, 440, 0.7, 0.3, { att: 0.62 });
  for (const m of [62, 69, 74, 78, 81, 86]) { tone(V, 'triangle', mtof(m), 0, 1.3, 0.3, { at: 0.68 }); }
  tone(V, 'sawtooth', mtof(50), 0, 0.9, 0.22, { at: 0.68 }); fm(V, mtof(86), 3.5, 2, 1.2, 0.3, { at: 0.68 }); nz(V, 'highpass', 6000, 0, 0.5, 0.3, { at: 0.68 });
}, { rev: 0.4, duck: 0.3, prio: 1 });
def('playerDeath', 0.9, (V) => { const d = dist(V, 2, 700); tone(V, 'sine', 115, 26, 1.9, 1, { hold: 0.2 }); tone(V, 'sawtooth', 220, 38, 1.6, 0.4, { to: d }); nz(V, 'lowpass', 900, 70, 1.6, 0.7); tone(V, 'square', 311, 80, 0.9, 0.15, { to: d }); }, { rev: 0.4, duck: 0.45, prio: 1 });
def('dash', 0.5, (V) => { nz(V, 'bandpass', 700, 4200, 0.18, 1, { q: 1.4, att: 0.04 }); tone(V, 'sine', 280, 950, 0.13, 0.2, { att: 0.02 }); }, C1);
// — magic & elements —
def('cast', 0.5, (V) => { tone(V, 'sawtooth', 300, 1200, 0.18, 0.4, { att: 0.02 }); tone(V, 'sine', 880, 1900, 0.2, 0.5); nz(V, 'bandpass', 2000, 6500, 0.16, 0.5, { q: 2, att: 0.03 }); }, { vary: 1, rev: 0.2 });
def('castHit', 0.6, (V) => { nz(V, 'bandpass', 3200, 500, 0.2, 1, { q: 1 }); tone(V, 'sine', 720, 180, 0.22, 0.7); fm(V, 950, 2, 3, 0.2, 0.4); }, { vary: 1, rev: 0.2 });
def('explode', 1, (V) => { nz(V, 'lowpass', 3500, 110, 0.75, 1, { hold: 0.05 }); tone(V, 'sine', 100, 28, 0.65, 1); nz(V, 'bandpass', 900, 300, 0.5, 0.5, { q: 0.7, trem: [37, 0.6] }); tone(V, 'square', 70, 30, 0.3, 0.3); }, { vary: 1, rev: 0.3, duck: 0.35, prio: 1 });
def('fireWhoosh', 0.55, (V) => { nz(V, 'bandpass', 250, 1900, 0.5, 1, { q: 0.9, att: 0.2, trem: [23, 0.3] }); nz(V, 'lowpass', 500, 180, 0.5, 0.5, { att: 0.15 }); }, { vary: 1, rev: 0.1 });
def('burnTick', 0.3, (V) => { nz(V, 'highpass', 4200, 0, 0.03, 1); nz(V, 'bandpass', 2600, 0, 0.025, 0.7, { at: rnd(0.02, 0.06), q: 3 }); }, C1);
def('lightning', 0.6, (V) => { for (let i = 0; i < 6; i++) nz(V, 'highpass', rnd(2500, 6000), 0, rnd(0.02, 0.05), rnd(0.5, 1), { at: i * 0.028 + rnd(0, 0.015) }); tone(V, 'sawtooth', 1900, 110, 0.2, 0.4, { vib: [95, 500] }); tone(V, 'square', 95, 50, 0.22, 0.4, { at: 0.02 }); }, { vary: 1, rev: 0.25 });
def('freeze', 0.4, (V) => { [1760, 2349, 2794, 3520, 4186, 5274].forEach((f, i) => tone(V, 'sine', f, f * 1.02, 0.32, 0.4, { at: i * 0.035 })); nz(V, 'highpass', 6500, 0, 0.38, 0.3, { att: 0.1 }); fm(V, 2637, 2.4, 1.5, 0.4, 0.3, { at: 0.2 }); }, { vary: 1, rev: 0.35 });
def('shatter', 0.6, (V) => { nz(V, 'highpass', 2600, 0, 0.26, 1); for (let i = 0; i < 7; i++) fm(V, rnd(2400, 7000), 1.7, 1.5, 0.08, 0.35, { at: rnd(0, 0.16) }); tone(V, 'sine', 220, 70, 0.12, 0.7); }, { vary: 1, rev: 0.25 });
def('doom', 0.8, (V) => { fm(V, 110, 1.41, 4, 1.5, 0.8); fm(V, 220, 2.76, 2, 1.0, 0.35); tone(V, 'sine', 55, 40, 1.2, 0.9); nz(V, 'lowpass', 1200, 150, 0.3, 0.6); tone(V, 'sawtooth', 164, 155, 0.8, 0.12); }, { rev: 0.5, duck: 0.25 });
def('heal', 0.4, (V) => { notes(V, 'sine', [76, 81, 88], 0.075, 0.45, 0.6); notes(V, 'triangle', [64, 69, 76], 0.075, 0.4, 0.3); nz(V, 'highpass', 7000, 0, 0.4, 0.12, { att: 0.2 }); }, { rev: 0.4 });
def('leech', 0.5, (V) => { tone(V, 'sine', 210, 740, 0.17, 0.8, { att: 0.05, vib: [42, 60] }); nz(V, 'bandpass', 450, 1700, 0.15, 0.9, { q: 7, att: 0.09 }); tone(V, 'sine', 420, 140, 0.09, 0.8, { at: 0.15 }); }, C1);
// — loot —
def('coin', 0.26, (V) => { tone(V, 'square', 1319, 0, 0.06, 0.5); tone(V, 'square', 1976, 0, 0.2, 0.5, { at: 0.05 }); tone(V, 'sine', 3951, 0, 0.16, 0.4, { at: 0.05 }); }, C1);
def('soulglass', 0.38, (V) => { fm(V, 2093, 3.01, 1.6, 0.7, 0.7); tone(V, 'sine', 3136, 0, 0.5, 0.4, { at: 0.07 }); tone(V, 'sine', 4186, 0, 0.6, 0.3, { at: 0.14 }); nz(V, 'highpass', 8000, 0, 0.25, 0.15, { att: 0.05 }); }, { vary: 1, rev: 0.5, del: 0.2 });
def('pickup', 0.38, (V) => { tone(V, 'triangle', 660, 990, 0.1, 0.8); tone(V, 'triangle', 1320, 0, 0.16, 0.6, { at: 0.06 }); }, C1);
def('urnBreak', 0.6, (V) => { nz(V, 'bandpass', 1900, 900, 0.13, 1, { q: 2 }); nz(V, 'highpass', 3600, 0, 0.2, 0.5); for (let i = 0; i < 5; i++) tone(V, 'triangle', rnd(700, 1700), 0, 0.06, 0.4, { at: rnd(0.02, 0.17) }); tone(V, 'sine', 210, 80, 0.1, 0.8); }, { vary: 1, rev: 0.15 });
// — rooms & rewards —
def('door', 0.75, (V) => { nz(V, 'bandpass', 190, 120, 1.0, 1, { q: 3, att: 0.1, hold: 0.6, trem: [19, 0.6] }); tone(V, 'sawtooth', 56, 44, 1.0, 0.4, { att: 0.1, hold: 0.6, trem: [13, 0.5] }); nz(V, 'bandpass', 1300, 700, 1.0, 0.25, { q: 1, att: 0.2, hold: 0.5, trem: [27, 0.8] }); tone(V, 'sine', 95, 38, 0.35, 1, { at: 0.98 }); nz(V, 'lowpass', 700, 150, 0.16, 0.9, { at: 0.98 }); }, { rev: 0.35 });
def('roomClear', 0.42, (V) => { notes(V, 'triangle', [74, 78, 81], 0.09, 0.2, 0.7); notes(V, 'sawtooth', [62, 66, 69], 0.09, 0.16, 0.2); tone(V, 'triangle', mtof(86), 0, 0.7, 0.8, { at: 0.27 }); tone(V, 'sawtooth', mtof(74), 0, 0.5, 0.22, { at: 0.27 }); fm(V, mtof(98), 3.5, 1.5, 0.8, 0.3, { at: 0.27 }); }, { rev: 0.4, del: 0.2 });
def('boonOffer', 0.42, (V) => { for (const m of [69, 76, 83, 88]) tone(V, 'sine', mtof(m), 0, 1.3, 0.4, { att: 0.5, hold: 0.2, vib: [5, 4] }); nz(V, 'bandpass', 900, 5500, 1.1, 0.4, { q: 3, att: 0.6 }); fm(V, mtof(95), 3.5, 2, 0.9, 0.25, { at: 0.5 }); tone(V, 'triangle', mtof(57), 0, 1.2, 0.4, { att: 0.4, hold: 0.2 }); }, { rev: 0.6, del: 0.25 });
def('boonGet', 0.5, (V) => { const d = dist(V, 2.5, 2600); for (const m of [50, 57, 62]) tone(V, 'sawtooth', mtof(m), 0, 0.8, 0.3, { to: d, hold: 0.15 }); notes(V, 'triangle', [74, 81, 86, 90], 0.055, 0.5, 0.5, { at: 0.03 }); fm(V, mtof(98), 3.5, 2, 0.9, 0.3, { at: 0.2 }); tone(V, 'sine', 80, 40, 0.3, 0.9); }, { rev: 0.45, del: 0.2, duck: 0.2 });
def('levelUp', 0.42, (V) => { notes(V, 'square', [72, 76, 79, 84, 88], 0.07, 0.14, 0.35); for (const m of [72, 79, 84, 88]) tone(V, 'triangle', mtof(m), 0, 0.9, 0.35, { at: 0.36 }); nz(V, 'highpass', 6000, 9000, 0.8, 0.25, { at: 0.3, att: 0.1 }); }, { rev: 0.45, del: 0.25 });
def('purchase', 0.42, (V) => { nz(V, 'highpass', 4000, 0, 0.03, 0.7); tone(V, 'square', 180, 120, 0.05, 0.4); fm(V, 2637, 2.4, 1.5, 0.45, 0.7, { at: 0.07 }); fm(V, 3520, 2.4, 1.2, 0.5, 0.5, { at: 0.15 }); for (let i = 0; i < 4; i++) tone(V, 'square', rnd(1800, 3200), 0, 0.05, 0.2, { at: 0.05 + i * 0.045 }); }, { rev: 0.25 });
def('anvil', 0.6, (V) => { fm(V, 880, 2.61, 3.5, 0.7, 0.8); fm(V, 1320, 1.71, 2.5, 0.45, 0.5); fm(V, 2217, 3.3, 2, 0.3, 0.3); nz(V, 'highpass', 4000, 0, 0.03, 0.8); tone(V, 'sine', 230, 110, 0.08, 0.8); }, { vary: 1, rev: 0.3 });
// — UI —
def('uiTap', 0.3, (V) => { tone(V, 'sine', 1500, 900, 0.03, 1); nz(V, 'highpass', 5000, 0, 0.012, 0.4); });
def('uiSelect', 0.32, (V) => { tone(V, 'triangle', 660, 0, 0.08, 0.8); tone(V, 'triangle', 990, 0, 0.13, 0.8, { at: 0.055 }); });
def('uiDeny', 0.36, (V) => { const d = dist(V, 2, 900); tone(V, 'square', 140, 130, 0.16, 0.5, { to: d, hold: 0.08 }); tone(V, 'square', 148, 137, 0.16, 0.5, { to: d, hold: 0.08 }); });
def('uiOpen', 0.34, (V) => { nz(V, 'bandpass', 600, 2800, 0.14, 1, { q: 1.5, att: 0.05 }); tone(V, 'sine', 480, 820, 0.12, 0.3, { att: 0.02 }); });
def('uiClose', 0.34, (V) => { nz(V, 'bandpass', 2800, 600, 0.13, 1, { q: 1.5, att: 0.03 }); tone(V, 'sine', 820, 460, 0.11, 0.3, { att: 0.02 }); });
// — enemies —
def('enemySpawn', 0.55, (V) => { tone(V, 'sine', 58, 250, 0.2, 1, { att: 0.08 }); nz(V, 'bandpass', 280, 1500, 0.22, 0.6, { q: 4, att: 0.1 }); tone(V, 'square', 88, 190, 0.2, 0.2, { att: 0.08 }); tone(V, 'sine', 300, 90, 0.12, 0.7, { at: 0.2 }); }, { vary: 1, rev: 0.3 });
def('enemyShoot', 0.45, (V) => { const d = dist(V, 3, 1500); tone(V, 'sawtooth', 430, 130, 0.13, 0.5, { to: d }); nz(V, 'bandpass', 900, 500, 0.05, 0.5, { q: 2 }); }, C1);
def('telegraph', 0.36, (V) => { tone(V, 'square', 880, 1320, 0.15, 0.4, { att: 0.01, hold: 0.06 }); tone(V, 'sine', 1760, 2640, 0.15, 0.5, { att: 0.01, hold: 0.06 }); nz(V, 'highpass', 5000, 0, 0.015, 0.6); });
def('slam', 1, (V) => { tone(V, 'sine', 85, 27, 0.55, 1); nz(V, 'lowpass', 1400, 90, 0.45, 1); tone(V, 'square', 60, 30, 0.2, 0.3); for (let i = 0; i < 7; i++) nz(V, 'bandpass', rnd(500, 2200), 0, rnd(0.03, 0.07), rnd(0.2, 0.45), { at: rnd(0.1, 0.55), q: 3 }); }, { vary: 1, rev: 0.3, duck: 0.35, prio: 1 });
def('charge', 0.6, (V) => { const d = dist(V, 4, 1100); tone(V, 'sawtooth', 68, 170, 0.42, 0.5, { to: d, att: 0.08, hold: 0.2, vib: [31, 14] }); tone(V, 'square', 51, 120, 0.42, 0.3, { to: d, att: 0.08, hold: 0.2 }); nz(V, 'bandpass', 300, 1700, 0.42, 0.8, { q: 1.2, att: 0.15 }); }, C1);
def('beam', 0.45, (V) => { const o = { att: 0.03, hold: 0.45 }; tone(V, 'sawtooth', 220, 233, 0.62, 0.35, { ...o, vib: [17, 9] }); tone(V, 'sawtooth', 331, 349, 0.62, 0.3, o); tone(V, 'sine', 1760, 1865, 0.62, 0.3, { ...o, trem: [41, 0.5] }); nz(V, 'highpass', 3500, 0, 0.62, 0.25, { ...o, trem: [53, 0.6] }); tone(V, 'sine', 70, 55, 0.62, 0.5, o); }, C1);
def('teleport', 0.45, (V) => { tone(V, 'sine', 1900, 180, 0.12, 0.8); tone(V, 'sine', 200, 2600, 0.13, 0.8, { at: 0.11, att: 0.03 }); nz(V, 'bandpass', 4000, 600, 0.12, 0.5, { q: 3 }); nz(V, 'bandpass', 600, 5000, 0.13, 0.5, { q: 3, at: 0.11, att: 0.04 }); }, { vary: 1, rev: 0.3 });
def('summon', 0.55, (V) => { tone(V, 'sawtooth', 78, 160, 0.65, 0.3, { att: 0.35 }); for (const m of [45, 48, 51]) tone(V, 'sine', mtof(m), mtof(m + 12), 0.65, 0.4, { att: 0.3 }); nz(V, 'bandpass', 200, 2400, 0.65, 0.5, { q: 2.5, att: 0.45 }); fm(V, 233, 1.41, 3, 0.6, 0.6, { at: 0.62 }); tone(V, 'sine', 90, 45, 0.25, 0.8, { at: 0.62 }); }, { rev: 0.4 });
def('shieldBlock', 0.55, (V) => { fm(V, 420, 1.48, 2.8, 0.16, 1); nz(V, 'bandpass', 1500, 0, 0.05, 0.7, { q: 1.5 }); tone(V, 'sine', 185, 90, 0.1, 0.7); }, C1);
// — bosses & environment —
def('bossRoar', 0.9, (V) => {
  const d = dist(V, 6, 1300), o = { to: d, att: 0.09, hold: 0.7 };
  tone(V, 'sawtooth', 96, 52, 1.25, 0.4, { ...o, vib: [23, 12] }); tone(V, 'sawtooth', 143, 71, 1.25, 0.3, { ...o, vib: [29, 9] }); tone(V, 'square', 64, 40, 1.25, 0.3, o);
  nz(V, 'bandpass', 900, 380, 1.2, 0.7, { q: 1.5, att: 0.12, hold: 0.6, trem: [27, 0.5] }); tone(V, 'sine', 55, 32, 1.2, 0.8, { att: 0.06, hold: 0.6 });
}, { rev: 0.45, duck: 0.4, prio: 1 });
def('bossPhase', 0.85, (V) => {
  tone(V, 'sine', 75, 28, 0.7, 1); nz(V, 'lowpass', 2500, 120, 0.5, 0.9); fm(V, 98, 1.41, 5, 1.4, 0.6);
  const d = dist(V, 3, 2400);
  tone(V, 'sawtooth', 104, 415, 1.5, 0.3, { to: d, at: 0.15, att: 1.3 }); tone(V, 'sawtooth', 147, 587, 1.5, 0.25, { to: d, at: 0.15, att: 1.3 });
  nz(V, 'bandpass', 500, 6000, 1.5, 0.5, { q: 2, at: 0.15, att: 1.35 }); tone(V, 'sine', 60, 30, 0.3, 0.9, { at: 1.66 });
}, { rev: 0.4, duck: 0.4, prio: 1 });
def('bossDeath', 0.9, (V) => {
  [0, 0.28, 0.5, 0.82, 1.1, 1.32].forEach((at, i) => { const k = rnd(0.8, 1.25); nz(V, 'lowpass', 3000 * k, 120, 0.5, 0.8, { at }); tone(V, 'sine', 110 * k, 30, 0.45, 0.8, { at }); if (i % 2) nz(V, 'bandpass', 1500 * k, 400, 0.2, 0.4, { at, q: 1 }); });
  nz(V, 'lowpass', 260, 90, 2.3, 0.6, { att: 0.3, hold: 1.1, trem: [11, 0.4] });
  for (const m of [62, 69, 74, 78, 81, 86]) tone(V, 'triangle', mtof(m), 0, 1.25, 0.28, { at: 1.5, att: 0.05 });
  fm(V, mtof(98), 3.5, 2.5, 1.2, 0.3, { at: 1.5 }); nz(V, 'highpass', 5000, 9000, 1.1, 0.35, { at: 1.5, att: 0.04 }); tone(V, 'sine', 73, 36, 0.9, 0.9, { at: 1.5 });
}, { rev: 0.5, duck: 0.45, prio: 1 });
def('lavaSizzle', 0.36, (V) => { nz(V, 'highpass', 5200, 0, 0.5, 0.8, { att: 0.03, hold: 0.2, trem: [31, 0.7] }); nz(V, 'bandpass', 2600, 1100, 0.5, 0.6, { q: 0.8, att: 0.02 }); tone(V, 'sine', 190, 420, 0.06, 0.4, { at: 0.08 }); tone(V, 'sine', 240, 520, 0.05, 0.3, { at: 0.23 }); }, C1);
def('step', 0.2, (V) => { nz(V, 'lowpass', 600, 200, 0.045, 1); tone(V, 'sine', 95, 60, 0.04, 0.6); }, C1);

// — expansion: new weapons, wrath, story —
def('spear', 0.5, (V) => { nz(V, 'bandpass', 1400, 4200, 0.1, 1, { q: 2.4, att: 0.015 }); tone(V, 'triangle', 520, 1100, 0.07, 0.25, { att: 0.01 }); nz(V, 'highpass', 6000, 0, 0.05, 0.2, { at: 0.03 }); }, C1);
def('spearHeavy', 0.7, (V) => { nz(V, 'bandpass', 500, 3600, 0.22, 1, { q: 1.6, att: 0.05 }); tone(V, 'sawtooth', 160, 420, 0.18, 0.3, { att: 0.04 }); fm(V, 1180, 2.2, 1.4, 0.2, 0.3, { at: 0.08 }); tone(V, 'sine', 120, 55, 0.18, 0.6, { at: 0.1 }); }, C1);
def('bowDraw', 0.35, (V) => { nz(V, 'bandpass', 900, 2400, 0.38, 0.7, { q: 6, att: 0.25 }); tone(V, 'triangle', 140, 230, 0.4, 0.35, { att: 0.3, vib: [11, 6] }); }, C1);
def('bowReady', 0.3, (V) => { tone(V, 'sine', 1760, 0, 0.18, 0.7); tone(V, 'sine', 2637, 0, 0.22, 0.5, { at: 0.04 }); }, { rev: 0.3 });
def('bowShot', 0.55, (V) => { tone(V, 'triangle', 220, 110, 0.12, 0.8); fm(V, 330, 1.5, 2, 0.16, 0.4); nz(V, 'bandpass', 2600, 6500, 0.16, 0.9, { q: 2.2, att: 0.01 }); nz(V, 'highpass', 7000, 0, 0.1, 0.3, { at: 0.04 }); }, C1);
def('bowPerfect', 0.5, (V) => { notes(V, 'sine', [88, 95], 0.05, 0.35, 0.5); fm(V, 3520, 2.01, 1.2, 0.4, 0.4, { at: 0.02 }); nz(V, 'highpass', 6000, 9000, 0.3, 0.3, { att: 0.05 }); }, { rev: 0.45, del: 0.2 });
def('volley', 0.6, (V) => { for (let i = 0; i < 6; i++) { nz(V, 'bandpass', rnd(2400, 4200), rnd(5000, 7000), 0.12, 0.6, { q: 2, at: i * 0.03 }); tone(V, 'triangle', rnd(190, 240), 100, 0.1, 0.35, { at: i * 0.03 }); } }, { vary: 1, rev: 0.2 });
def('arrowHit', 0.45, (V) => { nz(V, 'bandpass', 2200, 700, 0.06, 1, { q: 1.6 }); tone(V, 'sine', 300, 120, 0.06, 0.6); tone(V, 'triangle', 900, 700, 0.05, 0.25, { at: 0.01 }); }, C1);
def('hammerLift', 0.5, (V) => { nz(V, 'bandpass', 180, 900, 0.3, 1, { q: 1, att: 0.22 }); tone(V, 'sine', 70, 120, 0.28, 0.4, { att: 0.2 }); }, C1);
def('leap', 0.6, (V) => { nz(V, 'bandpass', 300, 2600, 0.35, 1, { q: 1.2, att: 0.15 }); tone(V, 'sawtooth', 90, 320, 0.4, 0.3, { att: 0.2 }); tone(V, 'sine', 160, 600, 0.35, 0.3, { att: 0.15 }); }, { vary: 1, rev: 0.2 });
def('dashStrike', 0.6, (V) => { nz(V, 'bandpass', 4200, 900, 0.16, 1, { q: 1.8, att: 0.01 }); fm(V, 1480, 1.5, 2.2, 0.18, 0.5); tone(V, 'sine', 200, 70, 0.12, 0.7, { at: 0.03 }); }, C1);
def('wrathReady', 0.5, (V) => { for (const m of [62, 69, 74]) tone(V, 'sawtooth', mtof(m), 0, 0.7, 0.18, { att: 0.15, hold: 0.15 }); notes(V, 'triangle', [74, 78, 81, 86], 0.06, 0.5, 0.5); fm(V, mtof(98), 3.5, 2, 0.8, 0.3, { at: 0.24 }); }, { rev: 0.5, del: 0.25 });
def('wrath', 1, (V) => {
  const d = dist(V, 3, 2200);
  tone(V, 'sine', 160, 30, 1.2, 1, { hold: 0.1 }); nz(V, 'lowpass', 5000, 100, 1.1, 1, { hold: 0.05 });
  for (const m of [38, 45, 50, 57]) tone(V, 'sawtooth', mtof(m), mtof(m) * 0.98, 1.3, 0.25, { to: d, att: 0.02, hold: 0.3 });
  notes(V, 'triangle', [74, 81, 86, 93], 0.05, 0.9, 0.45, { at: 0.08 }); nz(V, 'highpass', 3000, 9000, 0.9, 0.4, { at: 0.05, att: 0.1 });
}, { rev: 0.6, del: 0.25, duck: 0.5, prio: 1 });
def('memory', 0.5, (V) => { for (const m of [64, 71, 76, 83, 88]) fm(V, mtof(m), 3.01, 1.2, 2.2, 0.32, { at: (m - 64) * 0.012, att: 0.08 }); tone(V, 'sine', mtof(52), 0, 2.4, 0.4, { att: 0.6, hold: 0.4 }); nz(V, 'bandpass', 2000, 7000, 2, 0.15, { q: 4, att: 0.8 }); }, { rev: 0.8, del: 0.35, duck: 0.4, prio: 1 });
def('story', 0.45, (V) => { for (const m of [45, 52, 57, 60]) tone(V, 'triangle', mtof(m), 0, 2.6, 0.3, { att: 0.9, hold: 0.6, vib: [4, 2] }); fm(V, mtof(76), 3.5, 1.5, 1.6, 0.25, { at: 0.6 }); }, { rev: 0.8, del: 0.3, duck: 0.45 });
def('rescue', 0.55, (V) => { notes(V, 'triangle', [62, 66, 69, 74, 78, 81], 0.08, 0.8, 0.45); for (const m of [50, 57, 62]) tone(V, 'sawtooth', mtof(m), 0, 1.4, 0.18, { att: 0.3, hold: 0.4 }); fm(V, mtof(93), 3.5, 2, 1.2, 0.3, { at: 0.5 }); nz(V, 'highpass', 6000, 0, 1, 0.2, { at: 0.4, att: 0.3 }); }, { rev: 0.7, del: 0.3, duck: 0.4, prio: 1 });
def('oath', 0.5, (V) => { fm(V, 220, 2.61, 3, 1.2, 0.7); fm(V, 330, 1.71, 2, 0.9, 0.4, { at: 0.05 }); notes(V, 'triangle', [69, 76, 81], 0.1, 0.8, 0.4, { at: 0.12 }); tone(V, 'sine', 110, 55, 0.5, 0.7); }, { rev: 0.6, del: 0.2 });
def('talk', 0.22, (V) => { tone(V, 'triangle', rnd(420, 520), rnd(380, 460), 0.06, 0.6); nz(V, 'bandpass', 1400, 900, 0.05, 0.3, { q: 3 }); }, C1);
def('dummyHit', 0.45, (V) => { nz(V, 'lowpass', 1400, 300, 0.1, 1); tone(V, 'sine', 140, 70, 0.1, 0.8); nz(V, 'bandpass', 600, 300, 0.08, 0.5, { q: 4, at: 0.02 }); }, C1);

// — expansion: Circles II and III —
def('clockTick', 0.32, (V) => { nz(V, 'highpass', 4500, 0, 0.012, 1, { q: 2 }); fm(V, 2100, 3.1, 1.2, 0.05, 0.6); tone(V, 'sine', 900, 700, 0.03, 0.4); nz(V, 'highpass', 3500, 0, 0.012, 0.7, { at: 0.16 }); fm(V, 1500, 3.1, 1, 0.05, 0.45, { at: 0.16 }); }, { vary: 1, rev: 0.2 });
def('chomp', 0.65, (V) => { nz(V, 'bandpass', 900, 300, 0.12, 1, { q: 2 }); tone(V, 'sine', 220, 70, 0.1, 0.8); fm(V, 1300, 1.5, 2, 0.05, 0.5, { at: 0.06 }); nz(V, 'highpass', 3000, 0, 0.03, 0.6, { at: 0.06 }); tone(V, 'square', 140, 60, 0.08, 0.3, { at: 0.06 }); nz(V, 'bandpass', 500, 160, 0.16, 0.5, { q: 3, at: 0.08 }); }, { vary: 1, rev: 0.1 });
def('sporePuff', 0.45, (V) => { nz(V, 'lowpass', 2200, 500, 0.35, 1, { att: 0.03 }); nz(V, 'bandpass', 900, 2600, 0.3, 0.4, { q: 1.5, att: 0.08 }); tone(V, 'sine', 320, 180, 0.12, 0.4); for (let i = 0; i < 4; i++) tone(V, 'sine', rnd(2500, 4000), 0, 0.1, 0.15, { at: 0.08 + i * 0.05 }); }, { vary: 1, rev: 0.3 });
def('waxSplat', 0.55, (V) => { nz(V, 'lowpass', 1200, 150, 0.18, 1); tone(V, 'sine', 260, 60, 0.16, 0.9); nz(V, 'bandpass', 600, 200, 0.2, 0.6, { q: 4, at: 0.03 }); tone(V, 'triangle', 180, 420, 0.06, 0.3, { at: 0.1 }); }, { vary: 1, rev: 0.1 });
def('sandBurst', 0.45, (V) => { nz(V, 'bandpass', 800, 3500, 0.5, 1, { q: 0.7, att: 0.05, trem: [45, 0.5] }); nz(V, 'highpass', 5000, 0, 0.45, 0.5, { att: 0.1 }); tone(V, 'sine', 90, 40, 0.25, 0.8); }, { vary: 1, rev: 0.2 });
def('shadowWhoosh', 0.38, (V) => { nz(V, 'bandpass', 300, 1400, 0.45, 1, { q: 2, att: 0.35 }); tone(V, 'sawtooth', 70, 140, 0.45, 0.25, { att: 0.35 }); tone(V, 'sine', 1800, 600, 0.4, 0.15, { att: 0.3, vib: [7, 40] }); tone(V, 'sine', 120, 45, 0.2, 0.7, { at: 0.42 }); }, { vary: 1, rev: 0.4 });

const SFX_NAMES = Object.keys(SFX);

// Build and start one sfx at time t. Returns its end time.
function playSfx(G, name, o, t) {
  const d = SFX[name], ctx = G.ctx, out = ctx.createGain(), pan = clamp(+o.pan || 0, -1, 1);
  out.gain.value = d.g * (o.volume == null ? 1 : clamp(+o.volume, 0, 2));
  let tail = out;
  if (pan && ctx.createStereoPanner) { tail = ctx.createStereoPanner(); tail.pan.value = pan; out.connect(tail); }
  tail.connect(G.sfxBus);
  const sends = [];
  if (d.rev) { const s = G.gain(d.rev, G.sfxRev); tail.connect(s); sends.push(s); }
  if (d.del) { const s = G.gain(d.del, G.sfxDel); tail.connect(s); sends.push(s); }
  const pitch = (o.pitch == null ? 1 : clamp(+o.pitch, 0.25, 4)) * (d.vary ? 1 + rnd(-0.03, 0.03) : 1);
  const V = { G, ctx, t, p: pitch, out, end: t, last: null };
  d.fn(V);
  if (V.last) V.last.addEventListener('ended', () => { try { out.disconnect(); tail.disconnect(); for (const s of sends) s.disconnect(); } catch (e) { /* gone */ } });
  if (d.duck) {                                  // sidechain-style dip so big hits cut through the music
    const g = G.duck.gain;
    g.cancelScheduledValues(t); g.setTargetAtTime(1 - d.duck, t, 0.012); g.setTargetAtTime(1, t + 0.16, 0.22);
  }
  return V.end;
}

// ───────────────────────────── 9. public API ───────────────────────────────
const S = {
  G: null, timer: 0, player: null, current: null, wanted: null,
  musicVol: 0.6, sfxVol: 0.8, intensity: 0, held: false, lastSfx: Object.create(null),
};
const nowMs = () => (W.performance && performance.now ? performance.now() : Date.now());

function tick() {
  const G = S.G;
  if (!G || !S.player || G.ctx.state !== 'running') return;
  S.player.pump(G.ctx.currentTime);
}
function startTimer() { if (!S.timer) S.timer = setInterval(tick, TICK_MS); }
function wake() {
  const ctx = S.G && S.G.ctx;
  if (!ctx) return;
  if (ctx.state !== 'running' && ctx.resume) { const p = ctx.resume(); if (p && p.catch) p.catch(() => {}); }
  startTimer();
}
function init() {
  if (S.G) { if (!S.held) wake(); return true; }
  if (!AC) return false;
  let ctx;
  try { ctx = new AC({ latencyHint: 'interactive' }); } catch (e) { ctx = new AC(); }
  S.G = buildGraph(ctx, S.musicVol, S.sfxVol);
  S.G.intensity = S.intensity;
  try {                                          // iOS unlock: play one silent sample inside the gesture
    const s = ctx.createBufferSource(); s.buffer = ctx.createBuffer(1, 1, ctx.sampleRate); s.connect(ctx.destination); s.start(0);
  } catch (e) { /* ignore */ }
  ctx.onstatechange = () => { if (ctx.state === 'running') tick(); };
  wake();
  if (S.wanted) { const w = S.wanted; S.wanted = null; music(w.name, w.opts); }
  return true;
}
function resume() { S.held = false; wake(); }
function suspend() {
  S.held = true;
  if (S.timer) { clearInterval(S.timer); S.timer = 0; }
  const ctx = S.G && S.G.ctx;
  if (ctx && ctx.state === 'running' && ctx.suspend) { const p = ctx.suspend(); if (p && p.catch) p.catch(() => {}); }
}
function setVol(v, key, nodes) {
  v = clamp(+v || 0, 0, 1);
  S[key] = v;
  const G = S.G;
  if (G) for (const n of nodes) G[n].gain.setTargetAtTime(v, G.ctx.currentTime, 0.03);
}
function music(name, opts) {
  if (name == null || name === '') name = null;
  else if (!TRACKS[name]) return;
  const fade = clamp(opts && opts.fade != null ? +opts.fade : 1.2, 0.02, 10);
  if (!S.G) { S.wanted = name ? { name, opts } : null; S.current = name; return; }
  if (name === S.current && (S.player || !name)) return;
  const G = S.G, now = G.ctx.currentTime, old = S.player;
  if (old) old.stop(fade);
  S.player = null; S.current = name;
  if (!name) return;
  S.player = new Player(G, name, now + (old ? Math.min(fade * 0.4, 0.8) : 0.06));
  tick();
}
function setIntensity(x) {
  S.intensity = clamp(+x || 0, 0, 1);
  const G = S.G;
  if (!G) return;
  G.intensity = S.intensity;
  if (S.player) S.player.setIntensity(S.intensity, G.ctx.currentTime);
}
function sfx(name, opts) {
  const G = S.G, d = SFX[name];
  if (!G || !d || G.ctx.state !== 'running') return;
  const ms = nowMs();
  if (ms - (S.lastSfx[name] || -1e9) < SFX_MIN_GAP) return;
  const now = G.ctx.currentTime, ends = G.sfxEnds;
  for (let i = ends.length - 1; i >= 0; i--) if (ends[i] <= now) ends.splice(i, 1);
  if (ends.length >= SFX_MAX_VOICES && !(d.prio && ends.length < SFX_MAX_VOICES + 6)) return;
  S.lastSfx[name] = ms;
  ends.push(playSfx(G, name, opts || {}, now + 0.004));
}

// Test hook: render a track (and/or scheduled sfx) through the full graph in an OfflineAudioContext.
//   intensity: number, or [[time, value], …];  opt: { sr, sfx: [[time, name, opts], …], musicVol, sfxVol }
async function renderOffline(name, seconds = 30, intensity = 1, opt = {}) {
  const sr = opt.sr || 44100, ctx = new OAC(2, Math.ceil(sr * seconds), sr);
  const G = buildGraph(ctx, opt.musicVol == null ? 0.6 : opt.musicVol, opt.sfxVol == null ? 0.8 : opt.sfxVol, opt.raw);
  const steps = Array.isArray(intensity) ? intensity : [[0, intensity]];
  G.intensity = steps[0][1];
  let events = 0;
  if (name) {
    const P = new Player(G, name, 0.05);
    for (const [t, x] of steps.slice(1)) P.setIntensity(x, t);
    if (opt.solo) for (const k in P.ch) if (k !== opt.solo) P.ch[k].lvl.gain.value = 0;
    P.schedule(seconds);
    events = G.live;
  }
  for (const [t, n, o] of opt.sfx || []) if (SFX[n]) playSfx(G, n, o || {}, t);
  const buf = await ctx.startRendering(), L = buf.getChannelData(0), R = buf.getChannelData(1);
  let peak = 0, sum = 0;
  for (let i = 0; i < L.length; i++) { const a = Math.abs(L[i]), b = Math.abs(R[i]); if (a > peak) peak = a; if (b > peak) peak = b; sum += L[i] * L[i] + R[i] * R[i]; }
  const rms = Math.sqrt(sum / (2 * L.length));
  return { peak, rms, peakDb: 20 * Math.log10(peak + 1e-12), rmsDb: 20 * Math.log10(rms + 1e-12), sources: G.live || events, sr, data: opt.data ? [L, R] : null };
}

const safe = (fn, fallback) => function () { try { return fn.apply(null, arguments); } catch (e) { return fallback; } };
export const audio = {
  init: safe(init, false),
  resume: safe(resume),
  suspend: safe(suspend),
  setMusicVolume: safe((v) => setVol(v, 'musicVol', ['musicBus', 'musicRev', 'musicDel'])),
  setSfxVolume: safe((v) => setVol(v, 'sfxVol', ['sfxBus', 'sfxRev', 'sfxDel'])),
  music: safe(music),
  setIntensity: safe(setIntensity),
  sfx: safe(sfx),
  get ready() { return !!S.G; },
  // — non-public hooks for tests / tooling —
  _renderOffline: renderOffline,
  _validate: validate,
  _tracks: TRACK_NAMES,
  _sfxNames: SFX_NAMES,
  _debug: () => ({ state: S.G ? S.G.ctx.state : 'none', live: S.G ? S.G.live : 0, sfxVoices: S.G ? S.G.sfxEnds.length : 0, track: S.current, intensity: S.intensity, time: S.G ? S.G.ctx.currentTime : 0 }),
};
export default audio;
