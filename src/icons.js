// HELLFIRE — procedural icons & portraits. Pure Canvas 2D paths, no assets, no dependencies.
//
//   drawIcon(ctx, name, cx, cy, size, { color, glow = true, alpha = 1 })
//   iconURL(name, size = 48, opts)            -> cached PNG data: URL (size * dpr, dpr default 2)
//   drawPortrait(ctx, id, x, y, w, h, t = 0)  -> bust portrait inside the rect
//   portraitURL(id, w = 160, h = 200)         -> cached PNG data: URL (static, t = 0)
//   ICON_NAMES, PORTRAIT_IDS
//
// Icons are authored in a 100x100 unit box centred on the origin; portraits in a 160x200 box
// (x -80..80, y 0..200). Every shape is a flat fill over a dark ink outline with a rim highlight.
import { drawSprite, spriteReady, spriteMeta } from './sprites.js';

const TAU = Math.PI * 2, PI = Math.PI;
const OL = '#0b0710';
let g = null;   // context being drawn into
let OW = 4;     // outline width, in current units

/* ------------------------------------------------------------------ colour */
const _rgb = new Map(), _tones = new Map();
function rgb(c) {
  let v = _rgb.get(c);
  if (v !== undefined) return v;
  const m = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(c).trim());
  if (m) {
    let h = m[1];
    if (h.length === 3) h = h[0] + h[0] + h[1] + h[1] + h[2] + h[2];
    const n = parseInt(h, 16);
    v = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  } else v = null;
  _rgb.set(c, v);
  return v;
}
function mix(a, b, t) {
  const A = rgb(a), B = rgb(b);
  if (!A || !B) return a;
  return '#' + A.map((x, i) => Math.round(x + (B[i] - x) * t).toString(16).padStart(2, '0')).join('');
}
function rgba(c, a) { const v = rgb(c) || [255, 255, 255]; return `rgba(${v[0]},${v[1]},${v[2]},${a})`; }
// m main, d dark, l light, h highlight, k deepest shade
function tones(c) {
  let t = _tones.get(c);
  if (!t) {
    t = rgb(c)
      ? { m: c, d: mix(c, '#1c0a1e', 0.5), l: mix(c, '#ffffff', 0.45), h: mix(c, '#ffffff', 0.8), k: mix(c, '#0b0710', 0.78) }
      : { m: c, d: c, l: c, h: '#ffffff', k: '#1a1420' };
    if (_tones.size > 256) _tones.clear();
    _tones.set(c, t);
  }
  return t;
}

/* ------------------------------------------------------------ path helpers */
const pth = (p, close = true) => {
  g.beginPath(); g.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 2) g.lineTo(p[i], p[i + 1]);
  if (close) g.closePath();
};
// bezier chain: [x0,y0, c1x,c1y,c2x,c2y,x,y, ...]
const bez = (p, close = true) => {
  g.beginPath(); g.moveTo(p[0], p[1]);
  for (let i = 2; i < p.length; i += 6) g.bezierCurveTo(p[i], p[i + 1], p[i + 2], p[i + 3], p[i + 4], p[i + 5]);
  if (close) g.closePath();
};
// symmetric closed shape from its right half (top-centre -> bottom-centre), mirrored about x = 0
const sym = (h) => {
  g.beginPath(); g.moveTo(h[0], h[1]);
  for (let i = 2; i < h.length; i += 6) g.bezierCurveTo(h[i], h[i + 1], h[i + 2], h[i + 3], h[i + 4], h[i + 5]);
  for (let i = h.length - 6; i >= 2; i -= 6) g.bezierCurveTo(-h[i + 2], h[i + 3], -h[i], h[i + 1], -h[i - 2], h[i - 1]);
  g.closePath();
};
const ink = (fill, w = OW) => { g.strokeStyle = OL; g.lineWidth = w * 2; g.stroke(); g.fillStyle = fill; g.fill(); };
const fil = (fill) => { g.fillStyle = fill; g.fill(); };
const stk = (col, w) => { g.strokeStyle = col; g.lineWidth = w; g.stroke(); };
const P = (p, fill, w) => { pth(p); ink(fill, w); };          // outlined polygon
const F = (p, fill) => { pth(p); fil(fill); };                // flat polygon
const circ = (x, y, r) => { g.beginPath(); g.arc(x, y, r, 0, TAU); };
const C = (x, y, r, fill, o = true, w) => { circ(x, y, r); o ? ink(fill, w) : fil(fill); };
const E = (x, y, rx, ry, fill, o = true, rot = 0, w) => { g.beginPath(); g.ellipse(x, y, rx, ry, rot, 0, TAU); o ? ink(fill, w) : fil(fill); };
const rr = (x, y, w, h, r) => {
  g.beginPath(); g.moveTo(x + r, y);
  g.arcTo(x + w, y, x + w, y + h, r); g.arcTo(x + w, y + h, x, y + h, r);
  g.arcTo(x, y + h, x, y, r); g.arcTo(x, y, x + w, y, r); g.closePath();
};
const R = (x, y, w, h, r, fill, o = true, ow) => { rr(x, y, w, h, r); o ? ink(fill, ow) : fil(fill); };
// stroked polylines; all outlines first so that overlapping strokes merge into one silhouette
const LL = (list, col, w, o = true) => {
  if (o) for (const p of list) { pth(p, false); stk(OL, w + OW * 2); }
  for (const p of list) { pth(p, false); stk(col, w); }
};
const L = (p, col, w, o = true) => LL([p], col, w, o);
const arcL = (x, y, r, a0, a1, col, w, o = true) => { g.beginPath(); g.arc(x, y, r, a0, a1); if (o) stk(OL, w + OW * 2); stk(col, w); };
const qL = (x0, y0, cx, cy, x1, y1, col, w, o = false) => { g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo(cx, cy, x1, y1); if (o) stk(OL, w + OW * 2); stk(col, w); };
const at = (x, y, s, a, fn) => { g.save(); g.translate(x, y); if (a) g.rotate(a); if (s !== 1) g.scale(s, s); fn(); g.restore(); };
const mir = (fn) => { fn(); g.save(); g.scale(-1, 1); fn(); g.restore(); };
const alpha = (a, fn) => { const p = g.globalAlpha; g.globalAlpha = p * a; fn(); g.globalAlpha = p; };
// n rotated copies of a path merged into one outlined silhouette
const spin = (n, pathFn, fill, a0 = 0) => {
  for (let pass = 0; pass < 2; pass++) for (let i = 0; i < n; i++) {
    g.save(); g.rotate(a0 + i * TAU / n); pathFn(i); g.restore();
    if (pass) fil(fill); else stk(OL, OW * 2);
  }
};
const starPts = (n, Ro, ri, a0 = -PI / 2, x = 0, y = 0) => {
  const p = [];
  for (let i = 0; i < n * 2; i++) { const a = a0 + i * PI / n, q = i % 2 ? ri : Ro; p.push(x + Math.cos(a) * q, y + Math.sin(a) * q); }
  return p;
};
const spark = (x, y, r, fill, o = true) => { pth(starPts(4, r, r * 0.3, -PI / 2, x, y)); o ? ink(fill) : fil(fill); };
// teardrop flame: base centre (x,y), width w, height h, tip leaning by lean*w
const flm = (x, y, w, h, lean = 0) => {
  const tx = x + lean * w, ty = y - h;
  g.beginPath(); g.moveTo(tx, ty);
  g.bezierCurveTo(x + w * 0.08, y - h * 0.62, x + w * 0.62, y - h * 0.5, x + w * 0.5, y - h * 0.22);
  g.bezierCurveTo(x + w * 0.42, y + h * 0.04, x - w * 0.42, y + h * 0.04, x - w * 0.5, y - h * 0.22);
  g.bezierCurveTo(x - w * 0.6, y - h * 0.52, x - w * 0.14, y - h * 0.5, tx, ty);
  g.closePath();
};
// characterful two-tongued flame filling roughly x -30..30, y -44..42
const bigFlame = () => bez([4, -45, 8, -26, 32, -14, 30, 12, 29, 32, 14, 42, 0, 42, -16, 42, -30, 30, -30, 10,
  -30, -2, -25, -11, -20, -20, -19, -9, -15, -4, -10, -5, -12, -21, -4, -34, 4, -45]);
// crescent swoosh along an arc, tapering at both ends
const cres = (x, y, Rr, a0, a1, t) => {
  const am = (a0 + a1) / 2, x0 = x + Rr * Math.cos(a0), y0 = y + Rr * Math.sin(a0), x1 = x + Rr * Math.cos(a1), y1 = y + Rr * Math.sin(a1);
  const mx = x + (Rr - t) * Math.cos(am), my = y + (Rr - t) * Math.sin(am);
  g.beginPath(); g.arc(x, y, Rr, a0, a1);
  g.quadraticCurveTo(2 * mx - (x0 + x1) / 2, 2 * my - (y0 + y1) / 2, x0, y0); g.closePath();
};
// crescent moon: disc R minus disc r offset by d along +x
const moon = (x, y, Rr, d, r) => {
  const xi = (d * d + Rr * Rr - r * r) / (2 * d), yi = Math.sqrt(Math.max(0, Rr * Rr - xi * xi));
  const a = Math.atan2(yi, xi), b = Math.atan2(yi, xi - d);
  g.beginPath(); g.arc(x, y, Rr, a, TAU - a); g.arc(x + d, y, r, TAU - b, b, true); g.closePath();
};
// droplet: round bottom centred (x,y) radius r, tip at y-h
const drop = (x, y, r, h) => {
  g.beginPath(); g.moveTo(x, y - h);
  g.bezierCurveTo(x + r * 0.3, y - h * 0.55, x + r, y - r * 0.75, x + r, y);
  g.arc(x, y, r, 0, PI);
  g.bezierCurveTo(x - r, y - r * 0.75, x - r * 0.3, y - h * 0.55, x, y - h);
  g.closePath();
};
const lens = (x, y, w, h, tilt = 0) => at(x, y, 1, tilt, () => {
  g.beginPath(); g.moveTo(-w, 0); g.quadraticCurveTo(0, -h * 2, w, 0); g.quadraticCurveTo(0, h * 2, -w, 0); g.closePath();
});
const heartPath = () => bez([0, -16, -8, -40, -44, -36, -40, -4, -37, 18, -14, 28, 0, 42, 14, 28, 37, 18, 40, -4, 44, -36, 8, -40, 0, -16]);
const gear = (n, Ro, ri) => {
  g.beginPath();
  for (let i = 0; i < n; i++) {
    const a = i * TAU / n, w = TAU / n;
    g.lineTo(Math.cos(a - w * 0.17) * Ro, Math.sin(a - w * 0.17) * Ro);
    g.lineTo(Math.cos(a + w * 0.17) * Ro, Math.sin(a + w * 0.17) * Ro);
    g.lineTo(Math.cos(a + w * 0.32) * ri, Math.sin(a + w * 0.32) * ri);
    g.lineTo(Math.cos(a + w * 0.68) * ri, Math.sin(a + w * 0.68) * ri);
  }
  g.closePath();
};
// soft additive glow (portraits; icons use a cached gradient)
const glow = (x, y, r, col, a = 0.5) => {
  const gr = g.createRadialGradient(x, y, 0, x, y, r);
  gr.addColorStop(0, rgba(col, a)); gr.addColorStop(0.45, rgba(col, a * 0.38)); gr.addColorStop(1, rgba(col, 0));
  const op = g.globalCompositeOperation;
  g.globalCompositeOperation = 'lighter'; g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
  g.globalCompositeOperation = op;
};
// outlined shape: base tone with a rim-light crescent on the side opposite (dx,dy)
const rim = (pf, base, rc, dx = -3, dy = 2) => {
  pf(); ink(rc);
  g.save(); pf(); g.clip(); g.translate(dx, dy); pf(); fil(base); g.restore();
};
// three tones: base, rim light (opposite rx,ry) and core shadow (opposite sx,sy)
const tone3 = (pf, base, rc, sc, rx = -3, ry = 2, sx = 5, sy = -3) => {
  pf(); ink(sc);
  g.save(); pf(); g.clip(); g.translate(sx, sy); pf(); fil(rc); g.clip();
  g.translate(rx - sx, ry - sy); pf(); fil(base); g.restore();
};

/* ------------------------------------------------------------ shared glyphs */
// sword pointing up, tip (0,-44), pommel (0,43)
const sword = (B, H) => {
  P([0, -45, 8, -33, 8, 13, -8, 13, -8, -33], B.l);
  F([0, -45, -8, -33, -8, 13, 0, 13], B.h);
  R(-17, 12, 34, 7, 3, H.m);
  R(-4, 19, 8, 16, 2, H.d);
  C(0, 38, 5.5, H.m);
};
const skull = (T, eye) => {
  bez([-32, -8, -32, -52, 32, -52, 32, -8, 32, 6, 26, 12, 19, 16, 19, 22, 19, 28, 19, 32, 19, 38, 15, 39, 13, 39,
    4, 39, -4, 39, -13, 39, -15, 39, -19, 38, -19, 32, -19, 28, -19, 22, -19, 16, -26, 12, -32, 6, -32, -8]);
  ink(T.m);
  bez([-26, -10, -26, -44, 10, -46, 20, -34, 4, -38, -18, -30, -18, -6, -22, -4, -26, -6, -26, -10]); fil(T.h);
  mir(() => F([5, -8, 22, -12, 24, 0, 16, 8, 7, 4], eye));
  F([0, 8, -4.5, 18, 4.5, 18], eye);
  LL([[-9, 27, -9, 39], [0, 27, 0, 39], [9, 27, 9, 39]], OL, 2.6, false);
};
const crown = (fill, shade) => {
  P([-18, 8, -20, -14, -10, -3, 0, -18, 10, -3, 20, -14, 18, 8], fill);
  F([-18, 8, -18.6, 2, 18.6, 2, 18, 8], shade);
};

/* -------------------------------------------------------------------- icons */
const ICONS = Object.create(null);
const def = (name, c, d, c2, gl = 0.42) => { ICONS[name] = { c, c2, d, gl }; };
const UI = '#e8dcc8';
const uiDef = (name, d) => def(name, UI, d, undefined, 0.2);

// --- slots
def('attack', '#ffb35a', (T) => {
  cres(0, 4, 42, 3.2, 5.7, 15); ink(T.m);
  cres(0, 4, 38, 3.6, 5.5, 6); fil(T.h);
  at(3, -1, 1.1, PI / 4, () => sword(T, T));
});
def('special', '#ff7a2a', (T, S) => {
  const arm = () => bez([0, 0, -12, -18, 0, -42, 30, -38, 16, -30, 12, -16, 14, 0, 8, 2, 4, 2, 0, 0]);
  spin(4, arm, T.m);
  g.save(); g.scale(0.62, 0.62); for (let i = 0; i < 4; i++) { g.save(); g.rotate(i * TAU / 4 + 0.25); arm(); g.restore(); fil(S.m); } g.restore();
  spark(0, 0, 13, S.h);
}, '#ffd166');
def('dash', '#7fe7ff', (T) => {
  const chev = (x, s, f) => P([x - 12 * s, -30 * s, x + 14 * s, 0, x - 12 * s, 30 * s, x - 27 * s, 30 * s, x - 1 * s, 0, x - 27 * s, -30 * s], f);
  chev(-22, 0.6, T.d); chev(0, 0.86, T.m); chev(27, 1.12, T.l);
  F([13.5, -33.6, 22, -24, 5, -24, -3.2, -33.6], T.h);
});
def('cast', '#ff5a8a', (T, S) => {
  bez([-44, 44, -34, 8, -14, -12, 2, -30, 12, -20, 22, -8, 30, 0, 8, 12, -16, 26, -44, 44]); ink(T.d);
  bez([-34, 34, -24, 12, -10, 0, 4, -14, 8, -8, 12, -4, 16, 0, 2, 10, -14, 20, -34, 34]); fil(T.m);
  C(13, -13, 21, T.m); C(10, -16, 13, T.l, false); C(6, -20, 5, T.h, false);
  spark(-28, -4, 8, S.m); spark(-6, 36, 6, S.m);
}, '#ffd166');
def('passive', '#e8c27a', (T) => {
  for (const a of [-0.62, 0, 0.62]) at(0, 6, 1, a, () => P([0, -50, 4.5, -34, -4.5, -34], T.l));
  for (const a of [-0.5, 0, 0.5]) at(0, -2, 1, PI + a, () => P([0, -42, 3.5, -30, -3.5, -30], T.d));
  lens(0, 2, 43, 19); ink(T.m);
  lens(0, 2, 33, 13.5); fil(T.k);
  C(0, 2, 11.5, T.l, false);
  F([0, -8, 4, 2, 0, 12, -4, 2], OL);
});

// --- patron sigils
def('fire', '#ff7a2a', (T, S) => {
  bigFlame(); ink(T.m);
  at(1, 15, 0.62, 0, bigFlame); fil(S.m);
  flm(1, 40, 17, 26, 0.1); fil(S.h);
}, '#ffd166');
def('storm', '#ffe14a', (T, S) => {
  g.lineCap = 'butt';
  arcL(0, 0, 36, -1.0, 0.9, S.m, 8); arcL(0, 0, 36, 2.15, 4.05, S.m, 8);
  arcL(0, 0, 37.5, -0.9, 0.2, S.h, 2.5, false); arcL(0, 0, 37.5, 2.6, 3.9, S.h, 2.5, false);
  g.lineCap = 'round';
  P([12, -47, -19, 5, -3, 5, -13, 47, 21, -11, 4, -11, 18, -47], T.m);
  F([12, -47, -19, 5, -11, 5, 14, -38], T.h);
}, '#7fe7ff');
def('frost', '#8fd8ff', (T, S) => {
  for (let pass = 0; pass < 2; pass++) for (let i = 0; i < 6; i++) {
    g.save(); g.rotate(i * TAU / 6);
    g.beginPath(); g.moveTo(0, 0); g.lineTo(0, -43); g.moveTo(-11, -38); g.lineTo(0, -26); g.lineTo(11, -38);
    g.restore(); pass ? stk(T.m, 6.5) : stk(OL, 6.5 + OW * 2);
  }
  for (let i = 0; i < 6; i++) { g.save(); g.rotate(i * TAU / 6); pth([0, -8, 0, -40], false); g.restore(); stk(S.m, 2.2); }
  P(starPts(3, 11, 11, -PI / 2), S.m); F(starPts(3, 5.5, 5.5, -PI / 2), T.m);
}, '#e8fbff');
def('shadow', '#b06bff', (T, S) => {
  moon(-5, 0, 39, 17, 30); ink(T.m);
  arcL(-5, 0, 34, 2.15, 4.2, T.l, 4, false);
  at(17, 0, 0.62, 0.3, () => {
    P([0, 44, -8, -8, 8, -8], S.h); F([0, 44, 8, -8, 0, -8], S.m);
    R(-15, -15, 30, 7, 3, T.l); R(-4, -32, 8, 17, 2, T.d); C(0, -35, 5.5, T.l);
  });
}, '#f0a6ff');
def('blood', '#ff3355', (T, S) => {
  drop(0, 12, 29, 58); ink(T.m);
  bez([-21, 8, -20, -4, -12, -14, -6, -24, -10, -10, -13, 0, -12, 10, -14, 14, -20, 14, -21, 8]); fil(S.m);
  g.beginPath(); g.arc(0, 13, 19, 0, PI); g.closePath(); fil(T.k);
  F([-16, 13, -4, 13, -10, 29], '#fff3ea'); F([4, 13, 16, 13, 10, 29], '#fff3ea');
}, '#ff9aa8');
def('duo', '#ffffff', (T, S) => {
  at(-10, -4, 0.9, -0.1, bigFlame); ink(S.m);
  at(-9, 9, 0.5, -0.1, bigFlame); fil(S.h);
  at(14, 10, 0.72, 0.12, () => { g.scale(-1, 1); bigFlame(); }); ink(T.h);
  at(14, 19, 0.42, 0.12, () => { g.scale(-1, 1); bigFlame(); }); fil(S.m);
}, '#ffd166');

// --- status
def('burn', '#ff7a2a', (T, S) => {
  R(-36, 28, 72, 13, 6, T.k);
  LL([[-26, 34.5, -14, 34.5], [6, 34.5, 24, 34.5]], T.m, 2.5, false);
  for (let pass = 0; pass < 2; pass++) {
    flm(-22, 32, 22, 38, -0.25); pass ? fil(T.m) : stk(OL, OW * 2);
    flm(22, 32, 22, 44, 0.3); pass ? fil(T.m) : stk(OL, OW * 2);
    flm(0, 34, 36, 78, 0.12); pass ? fil(T.m) : stk(OL, OW * 2);
  }
  flm(0, 32, 20, 46, 0.1); fil(S.m); flm(0, 31, 9, 22, 0.1); fil(S.h);
  flm(-22, 30, 10, 18, -0.2); fil(S.m); flm(22, 30, 10, 20, 0.25); fil(S.m);
}, '#ffd166');
def('shock', '#ffe14a', (T, S) => {
  P(starPts(8, 45, 24, -PI / 2 + PI / 8), S.m);
  P(starPts(8, 40, 19, -PI / 2), T.m);
  F(starPts(8, 26, 12, -PI / 2), T.h);
  F([5, -17, -10, 3, -1, 3, -5, 17, 10, -4, 1, -4], T.k);
}, '#7fe7ff');
def('chill', '#8fd8ff', (T, S) => {
  P([-36, -30, -13, -30, -25, 16], T.m); P([-13, -30, 13, -30, 0, 44], T.m); P([13, -30, 36, -30, 25, 6], T.m);
  F([-36, -30, -25, -30, -25, 16], S.m); F([-13, -30, 0, -30, 0, 44], S.m); F([13, -30, 25, -30, 25, 6], S.m);
  R(-40, -42, 80, 15, 6, T.l); R(-34, -39.5, 50, 4, 2, S.h, false);
  spark(-28, 34, 9, S.m); spark(28, 28, 7, S.m);
}, '#e8fbff');
def('doom', '#b06bff', (T, S) => {
  C(0, -38, 7.5, T.d); C(0, -38, 2.6, OL, false);
  C(0, 37, 8, S.m);
  bez([-36, 30, -30, 22, -25, 8, -24, -12, -22, -38, 22, -38, 24, -12, 25, 8, 30, 22, 36, 30, 20, 30, -20, 30, -36, 30]); ink(T.m);
  bez([-36, 30, -32, 25, -29, 20, -28, 18, -10, 18, 10, 18, 28, 18, 29, 20, 32, 25, 36, 30, 20, 30, -20, 30, -36, 30]); fil(T.d);
  bez([-18, -14, -17, -24, -12, -29, -6, -31, -11, -24, -12, -10, -14, 12, -17, 12, -19, 12, -20, 12, -19, 4, -18, -6, -18, -14]); fil(T.h);
  L([9, 30, 3, 17, 12, 8, 1, -5, 7, -17], OL, 3.6, false);
}, '#f0a6ff');
def('rend', '#ff3355', (T, S) => {
  const claw = (x, k, w) => bez([x + 15 * k, -42 * k, x + 4 + w, -14, x - 4 + w, 16, x - 15 * k, 42 * k, x - 10 - w * 0.4, 14, x - 2 - w * 0.4, -16, x + 15 * k, -42 * k]);
  for (let pass = 0; pass < 2; pass++) {
    claw(-25, 0.82, 11); pass ? fil(T.m) : stk(OL, OW * 2);
    claw(0, 1, 13); pass ? fil(T.m) : stk(OL, OW * 2);
    claw(25, 0.82, 11); pass ? fil(T.m) : stk(OL, OW * 2);
  }
  claw(-24, 0.6, 3.5); fil(S.m); claw(1, 0.75, 4.5); fil(S.h); claw(26, 0.6, 3.5); fil(S.m);
  C(-34, 38, 4, T.m); C(33, -34, 3.5, T.m);
}, '#ff9aa8');

// --- rewards
def('cinders', '#ffb347', (T, S) => {
  C(0, 6, 33, T.d); C(0, 0, 33, T.m);
  C(0, 0, 25, T.d, false);
  arcL(0, 0, 29, 3.4, 4.9, T.h, 3, false);
  at(0, 1, 0.48, 0, bigFlame); fil(S.h);
  at(0, 8, 0.24, 0, bigFlame); fil(T.m);
  spark(33, -32, 8, S.h); spark(-36, -24, 5.5, S.h);
}, '#ffe9a8');
def('soulglass', '#9d7bff', (T, S) => {
  P([6, -47, 25, -18, 17, 28, -2, 47, -23, 14, -15, -24], T.m);
  F([6, -47, -15, -24, 2, -16], S.m);
  F([-15, -24, -23, 14, -2, 14, 2, -16], T.l);
  F([24.5, -18, 17, 28, -2, 14, 2, -16], T.d);
  F([17, 28, -2, 47, -2, 14], T.k);
  F([-23, 14, -2, 47, -2, 14], T.m);
  F([6, -47, 9, -30, 2, -16, 4, -32], S.h);
  P([32, 12, 40, 26, 34, 42, 26, 28], T.m); F([32, 12, 26, 28, 34, 42, 33, 27], S.m);
  spark(-30, -30, 10, S.h);
}, '#6ff2e0');
def('heart', '#ff4d5e', (T, S) => {
  g.rotate(-0.12);
  P([-11, -24, -9, -45, 3, -45, 4, -24], T.d); P([10, -26, 12, -40, 22, -38, 21, -24], T.d);
  g.translate(0, 4); heartPath(); ink(T.m);
  bez([-31, -8, -32, -24, -20, -30, -12, -24, -22, -22, -25, -12, -24, -2, -26, 2, -30, -2, -31, -8]); fil(T.h);
  bez([40, -4, 37, 18, 14, 28, 0, 42, 20, 22, 30, 8, 30, -16, 36, -14, 40, -10, 40, -4]); fil(T.d);
  flm(2, 30, 20, 34, 0.12); fil(S.m); flm(2, 29, 9, 17, 0.1); fil(S.h);
}, '#ffd166');
def('anvil', '#cfd6e6', (T, S) => {
  g.translate(0, 5);
  P([-45, -9, -18, -16, 36, -16, 36, -2, 13, -2, 7, 8, 7, 16, 22, 24, 22, 36, -24, 36, -24, 24, -9, 16, -9, 6, -22, 0, -36, -2], T.m);
  F([-45, -9, -18, -16, 36, -16, 36, -10, -18, -10, -38, -6], T.h);
  F([7, 16, 22, 24, 22, 36, -24, 36, -24, 30, 12, 30, 0, 16], T.d);
  spark(8, -37, 13, S.m); spark(8, -37, 6, S.h, false);
  C(-18, -32, 3, S.m); C(30, -30, 2.5, S.m);
}, '#ff9a3c');
def('kindling', '#ffd166', (T, S) => {
  const wood = S === T ? T.d : '#8a5a3a';
  LL([[-32, 42, 16, 20], [32, 42, -16, 20]], wood, 9);
  LL([[-28, 39, -8, 30], [28, 39, 14, 32.5]], S === T ? T.m : '#c08a58', 2.5, false);
  at(0, -8, 0.84, 0, bigFlame); ink(S.m);
  at(0, 0, 0.56, 0, bigFlame); fil(T.m);
  LL([[-11, 8, 0, -4, 11, 8], [-11, 22, 0, 10, 11, 22]], T.h, 5.5, false);
}, '#ff7a2a');
def('shop', '#ffd54a', (T, S) => {
  C(20, -28, 10, T.l); C(20, -28, 4.5, T.m, false);
  P([-12, -14, -24, -37, -9, -30, 0, -40, 9, -30, 24, -37, 12, -14], S.m);
  bez([-12, -18, -46, 2, -42, 43, 0, 43, 42, 43, 46, 2, 12, -18, 4, -20, -4, -20, -12, -18]); ink(S.m);
  bez([12, -18, 46, 2, 42, 43, 0, 43, 26, 36, 34, 6, 12, -18]); fil(S.d);
  bez([-14, -10, -30, 2, -32, 20, -26, 30, -28, 16, -24, 2, -14, -10]); fil(S.l);
  R(-15, -22, 30, 8, 4, T.h);
  C(0, 17, 12.5, T.m); C(0, 17, 8, T.h, false); R(-2, 11.5, 4, 11, 1.5, T.d, false);
}, '#b8763a');
def('fountain', '#6ff2a0', (T, S) => {
  drop(0, -29, 7.5, 18); ink(T.m); drop(-19, -23, 5.5, 12); ink(T.m); drop(19, -24, 5.5, 12); ink(T.m);
  C(-2, -30, 2.6, T.h, false);
  bez([-31, -11, -10, -11, 10, -11, 31, -11, 31, 10, 22, 21, 6, 23, 6, 26, 6, 28, 6, 30, 12, 32, 23, 36, 23, 45,
    8, 45, -8, 45, -23, 45, -23, 36, -12, 32, -6, 30, -6, 28, -6, 26, -6, 23, -22, 21, -31, 10, -31, -11]); ink(S.m);
  bez([31, -11, 31, 10, 22, 21, 6, 23, 6, 26, 6, 28, 6, 30, 12, 32, 23, 36, 23, 45, 18, 45, 14, 45, 10, 45,
    10, 39, 0, 35, 0, 30, 0, 26, 18, 16, 19, -11]); fil(S.d);
  bez([-26, -6, -26, 6, -20, 14, -12, 17, -18, 10, -20, 2, -20, -6, -22, -6, -24, -6, -26, -6]); fil(S.h);
  E(0, -11, 31, 6.5, T.m); E(-4, -11.5, 18, 2.4, T.h, false);
}, '#cfd6e6');
def('skull', '#e9e3d5', (T) => { skull(T, OL); });
// badges for chamber twists: many small foes, a bomb, one big foe, a jar
def('swarm', '#ff9a6a', (T) => {
  at(-21, 15, 0.56, -0.12, () => skull(T, OL)); at(21, 15, 0.56, 0.12, () => skull(T, OL)); at(0, -17, 0.56, 0, () => skull(T, OL));
});
def('keg', '#a88ab4', (T, S) => {
  C(-4, 10, 31, T.m); C(-14, -1, 9, T.h, false);
  at(17, -17, 1, 0.75, () => R(-9, -8, 18, 13, 3, T.l));
  g.beginPath(); g.moveTo(20, -22); g.quadraticCurveTo(28, -38, 38, -30); stk(OL, 10); g.beginPath(); g.moveTo(20, -22); g.quadraticCurveTo(28, -38, 38, -30); stk('#e8c27a', 5);
  spark(39, -31, 13, S.h);
}, '#ff9a3a');
def('giant', '#a8ff7a', (T) => {
  P([0, -44, 36, -8, 17, -8, 17, 10, -17, 10, -17, -8, -36, -8], T.m); F([0, -44, -36, -8, -17, -8, -4, -30], T.h);
  P([-17, 20, 17, 20, 17, 38, -17, 38], T.m);
});
def('jar', '#e8a05a', (T, S) => {
  bez([-15, -26, -14, -16, -36, -8, -34, 12, -32, 30, -18, 42, 0, 42, 18, 42, 32, 30, 34, 12, 36, -8, 14, -16, 15, -26]); g.closePath(); ink(T.m);
  E(-15, 6, 6, 13, T.h, false); R(-20, -38, 40, 13, 5, T.l);
  g.beginPath(); g.moveTo(8, -12); g.lineTo(2, 2); g.lineTo(13, 8); g.lineTo(5, 24); stk(OL, 4);
}, '#ffe14a');
def('boss', '#ff5a3c', (T, S) => {
  mir(() => {
    bez([20, 4, 44, 4, 50, -24, 40, -46, 40, -30, 32, -20, 16, -18, 14, -10, 16, -2, 20, 4]); ink(T.h);
    bez([20, 4, 44, 4, 50, -24, 40, -46, 44, -24, 38, -8, 20, -4]); fil(T.l);
  });
  at(0, 12, 0.8, 0, () => { skull(T, OL); mir(() => C(14, -3, 3.2, S.h, false)); });
  at(0, -24, 0.9, 0, () => { crown(S.m, S.d); C(0, 4, 2.6, T.m, false); });
}, '#ffd54a');
def('reroll', '#e8c27a', (T) => {
  const a0 = -2.85, a1 = -0.8, r = 29, px = Math.cos(a1) * r, py = Math.sin(a1) * r, tx = -Math.sin(a1), ty = Math.cos(a1);
  const head = [px + tx * 18, py + ty * 18, px + Math.cos(a1) * 13 - tx * 3, py + Math.sin(a1) * 13 - ty * 3, px - Math.cos(a1) * 13 - tx * 3, py - Math.sin(a1) * 13 - ty * 3];
  for (let pass = 0; pass < 2; pass++) for (let k = 0; k < 2; k++) {
    g.save(); g.rotate(k * PI);
    g.beginPath(); g.arc(0, 0, r, a0, a1); pass ? stk(T.m, 9) : stk(OL, 9 + OW * 2);
    pth(head); if (pass) fil(T.l); else { stk(OL, OW * 2); }
    g.restore();
  }
  P([0, -10, 10, 0, 0, 10, -10, 0], T.h);
});
def('secondwind', '#ffd166', (T, S) => {
  g.rotate(0.6); g.translate(0, -3);
  const vane = () => bez([0, -46, 16, -38, 23, -22, 20, -8, 17, -7, 14, -6, 11, -5, 13, -1, 16, 3, 18, 7, 16, 18, 10, 26, 3, 30,
    1, 30, -1, 30, -3, 30, -12, 24, -18, 14, -19, 4, -16, 3, -13, 2, -10, 1, -14, -3, -17, -6, -20, -10, -21, -26, -12, -40, 0, -46]);
  L([0, 20, 0, 47], T.h, 4);
  vane(); ink(S.m);
  at(0, -8, 0.76, 0, vane); fil(T.m);
  at(0, -18, 0.44, 0, vane); fil(T.h);
  L([0, -30, 0, 30], S.d, 2.4, false);
  g.translate(0, 3); g.rotate(-0.6);
  spark(-28, -22, 7, T.h); spark(30, 30, 6, S.m);
}, '#ff7a2a');
def('key', '#e8c27a', (T) => {
  g.rotate(PI / 4);
  P([-4.5, -14, 4.5, -14, 4.5, 14, 18, 14, 18, 22, 4.5, 22, 4.5, 27, 14, 27, 14, 35, 4.5, 35, 4.5, 44, -4.5, 44], T.m);
  F([-4.5, -14, -1, -14, -1, 44, -4.5, 44], T.h);
  circ(0, -27, 17); g.moveTo(8, -27); g.arc(0, -27, 8, 0, TAU, true); ink(T.m);
  arcL(0, -27, 13.5, 2.6, 4.6, T.h, 3, false);
});

// --- weapons
def('blade', '#ffb35a', (T, S) => {
  g.translate(3, -3); g.rotate(PI / 4); g.scale(1.1, 1.1);
  P([0, -47, 12, -32, 10, 12, -10, 12, -12, -32], T.l);
  F([0, -47, 12, -32, 10, 12, 0, 12], S.m);
  F([0, -37, 6, -29, 5, 12, -5, 12, -6, -29], '#3a2a36');
  L([0, -28, 0, 8], T.m, 2, false);
  P([-20, 9, -16, 19, 16, 19, 20, 9, 10, 12, -10, 12], T.m);
  R(-4.5, 19, 9, 15, 2, T.d); C(0, 38, 6, T.m); C(0, 38, 2.4, S.m, false);
}, '#ff7a2a');
def('chakram', '#ffb35a', (T, S) => {
  spin(8, () => { g.beginPath(); g.moveTo(-11, -27); g.quadraticCurveTo(-2, -41, 15, -45); g.quadraticCurveTo(7, -36, 11, -26); g.closePath(); }, S.m);
  arcL(0, 0, 25, 0, TAU, T.m, 11);
  arcL(0, 0, 27.5, 2.9, 4.9, T.h, 3, false); arcL(0, 0, 22, -0.2, 1.6, T.d, 3, false);
}, '#ff7a2a');
def('fists', '#ffb35a', (T, S) => {
  P([-22, 20, 22, 20, 27, 45, -27, 45], T.d); F([-23.5, 28, 23.5, 28, 25, 35, -25, 35], T.m);
  for (let i = 0; i < 4; i++) P([-24 + i * 12, -30, -18 + i * 12, -43, -12 + i * 12, -30], S.m);
  R(-27, -32, 54, 54, 10, T.m);
  R(-22, -28, 44, 6, 3, T.h, false);
  LL([[-13, -30, -13, -8], [0, -30, 0, -8], [13, -30, 13, -8]], OL, 2.8, false);
  at(-4, 6, 1, -0.12, () => { R(-26, -8, 42, 17, 8.5, T.l); R(-20, -5, 22, 4, 2, T.h, false); });
}, '#ff7a2a');
// Pyrelance: leaf-headed war spear, ember-hot at the heart of the blade
def('spear', '#ffb35a', (T, S) => {
  g.translate(1, -1); g.rotate(PI / 4);
  const leaf = () => sym([0, -65, 4, -56, 11, -45, 13, -37, 11, -30, 6, -23, 0, -21]);
  L([0, -20, 0, 50], T.d, 6.5);
  L([-1.3, -14, -1.3, 46], T.m, 1.6, false);
  P([0, 59, 5, 50, 0, 46, -5, 50], T.l);
  mir(() => P([4, -21, 14, -13, 12, -21, 5, -25], T.m));
  R(-6, -23, 12, 11, 3, T.m); L([-5, -17.5, 5, -17.5], T.d, 1.6, false);
  leaf(); ink(T.l);
  g.save(); g.beginPath(); g.rect(0, -62, 20, 44); g.clip(); leaf(); fil(S.m); g.restore();
  at(0, -41, 0.52, 0, () => { g.translate(0, 41); leaf(); }); fil('#3a2a36');
  glow(0, -41, 13, S.m, 0.6);
  L([0, -53, 0, -32], S.m, 4, false); L([0, -51, 0, -34], S.h, 1.6, false);
}, '#ff7a2a');
// Emberstring: recurve bow with a burning arrow on the string
def('bow', '#ffb35a', (T, S) => {
  g.translate(-2, 2); g.rotate(PI / 4);
  const limb = () => { g.beginPath(); g.moveTo(0, -12); g.bezierCurveTo(16, -20, 34, -14, 38, 2); g.quadraticCurveTo(40, 9, 47, 4); };
  g.beginPath(); g.moveTo(-40, 5); g.lineTo(0, 29); g.lineTo(40, 5); stk(OL, 5.5); stk(S.h, 2.2);
  mir(() => { limb(); stk(OL, 7 + OW * 2); });
  mir(() => { limb(); stk(T.m, 7); });
  mir(() => { g.beginPath(); g.moveTo(4, -16.5); g.bezierCurveTo(16, -22, 30, -18, 35, -6); stk(T.h, 2); });
  R(-6.5, -19, 13, 13, 3, T.d);
  L([0, 31, 0, -34], T.l, 4);
  mir(() => P([1.5, 18, 9, 23, 9, 36, 1.5, 31], S.m));
  for (let pass = 0; pass < 2; pass++) {
    flm(-7, -26, 14, 22, -0.25); pass ? fil(S.m) : stk(OL, OW * 2);
    flm(7, -26, 14, 24, 0.25); pass ? fil(S.m) : stk(OL, OW * 2);
    flm(0, -27, 22, 34, 0); pass ? fil(S.m) : stk(OL, OW * 2);
  }
  flm(0, -28, 12, 22, 0); fil(S.h);
  P([0, -54, 7, -40, 2, -42, 2, -36, -2, -36, -2, -42, -7, -40], T.l);
  F([0, -54, 7, -40, 2, -42, 0, -42], T.h);
}, '#ff7a2a');
// Anvilfall: a brick of a war hammer, split by molten cracks
def('hammer', '#ffb35a', (T, S) => {
  g.translate(-4, 4); g.rotate(PI / 4); g.scale(0.9, 0.9);
  L([0, -14, 0, 50], T.d, 8.5);
  L([-1.6, -8, -1.6, 46], T.m, 1.8, false);
  R(-6.5, 24, 13, 20, 3, T.m); LL([[-6, 30, 6, 28], [-6, 37, 6, 35]], T.d, 1.6, false);
  C(0, 52, 6.5, T.l);
  R(-28, -50, 56, 38, 4, T.k);
  F([-28, -50, 28, -50, 28, -43, -28, -43], T.d);
  R(-38, -53, 12, 44, 3, T.m); R(26, -53, 12, 44, 3, T.m);
  F([-35, -50, -31, -50, -31, -13, -35, -13], T.h); F([29, -50, 33, -50, 33, -13, 29, -13], T.l);
  R(-7, -14, 14, 6, 2, T.m);
  const cracks = [[-20, -50, -14, -40, -19, -32, -9, -22, -12, -12], [-14, -40, -4, -38], [10, -50, 5, -40, 13, -32, 8, -22], [13, -32, 22, -30]];
  glow(0, -31, 30, S.m, 0.55);
  LL(cracks, S.m, 4.2, false); LL(cracks, S.h, 1.6, false);
}, '#ff7a2a');

// --- ultimate, story & hub
def('wrath', '#ff7a2a', (T, S) => {
  P(starPts(12, 44, 27, -PI / 2 + PI / 12, 0, 12), T.d);
  P(starPts(12, 38, 23, -PI / 2, 0, 12), T.m);
  const an = [-1.15, -0.58, 0, 0.58, 1.15], hh = [26, 34, 46, 34, 26];
  const tongue = (i, k) => at(Math.sin(an[i]) * 16, 12 - Math.cos(an[i]) * 16, 1, an[i] * 0.85, () => flm(0, 5, 16 * k, hh[i] * k, 0.1 * (i - 2) / 2));
  for (let pass = 0; pass < 2; pass++) for (let i = 0; i < 5; i++) { tongue(i, 1); pass ? fil(S.m) : stk(OL, OW * 2); }
  for (let i = 0; i < 5; i++) { tongue(i, 0.55); fil(S.h); }
  C(0, 12, 19, S.m); C(0, 12, 13.5, S.h, false);
  spark(0, 12, 10, '#ffffff', false);
}, '#ffd166');
// Ember of Memory: a coal of the past sealed in a teardrop of crystal
def('memory', '#ffd59a', (T, S) => {
  const out = [0, -49, 13, -28, 25, -6, 27, 13, 18, 32, 0, 42, -18, 32, -27, 13, -25, -6, -13, -28];
  P(out, T.m);
  F([0, -49, -13, -28, -25, -6, -14, -4, -6, -24, 0, -38], T.h);
  F([0, -49, 13, -28, 25, -6, 14, -4, 6, -24, 0, -38], T.l);
  F([25, -6, 27, 13, 18, 32, 0, 42, 0, 32, 12, 24, 16, 6, 14, -4], T.d);
  F([-25, -6, -27, 13, -18, 32, 0, 42, 0, 32, -12, 24, -16, 6, -14, -4], T.m);
  drop(0, 15, 15, 40); fil(T.k);
  glow(0, 14, 26, S.m, 0.85);
  flm(0, 27, 17, 30, 0.08); fil(S.m);
  flm(0, 26, 9, 17, 0.06); fil(S.h);
  C(0, 19, 2.6, '#ffffff', false);
  L([-17, -10, -9, -27], '#ffffff', 2.4, false);
  spark(25, -30, 6, T.h, false);
}, '#ff7a2a');
// the Oathstone: a standing stone with a burning handprint pressed into it
def('oath', '#ffb347', (T, S) => {
  const st = S === T ? { m: T.d, l: T.m, d: T.k } : S;
  E(0, 42, 40, 7, st.d);
  P([-26, 42, -30, -12, -27, -32, -14, -42, -3, -48, 5, -40, 17, -44, 27, -28, 29, -6, 29, 42], st.m);
  F([-26, 42, -30, -12, -27, -32, -14, -42, -3, -48, -1, -43, -21, -30, -23, -12, -19, 42], st.l);
  F([29, 42, 29, -6, 27, -28, 17, -44, 15, -38, 21, -26, 21, 42], st.d);
  LL([[-14, 30, -8, 36, -10, 42], [5, -40, 3, -33], [24, 8, 19, 14]], st.d, 1.8, false);
  P([-30, 42, -36, 36, -38, 44], st.d); P([30, 44, 36, 34, 41, 44], st.d);
  glow(0, 6, 34, T.m, 0.7);
  const fingers = [[-8, -1, -11, -19], [-2.5, -4, -3.5, -26], [3.5, -4, 4.5, -27], [9, -1, 11.5, -19], [-11, 11, -21, 2]];
  LL(fingers, T.m, 7, false); R(-12.5, -6, 25, 24, 9, T.m, false);
  LL(fingers, T.h, 2.6, false); R(-7, -1, 14, 13, 5, T.h, false);
}, '#a99fb0');
// a keepsake locket on a fine chain
def('memento', '#e8c27a', (T, S) => {
  // the chain: a loop of links (alternately face-on and edge-on) lying above the locket
  const links = [];
  for (let i = 1; i < 18; i++) { const a = PI / 2 + i * TAU / 18; links.push([Math.cos(a) * 27, -27 + Math.sin(a) * 17, Math.atan2(Math.cos(a) * 17, -Math.sin(a) * 27), i % 2]); }
  for (let pass = 0; pass < 2; pass++) for (const [x, y, a, edge] of links) {
    g.beginPath(); g.ellipse(x, y, 4.6, edge ? 1 : 2.8, a, 0, TAU); pass ? stk(T.m, 2.6) : stk(OL, 2.6 + OW * 2);
  }
  C(0, -10, 5.5, T.m); C(0, -10, 2.2, OL, false);
  E(0, 17, 24, 28, T.m);
  E(0, 17, 18.5, 22.5, T.d, false);
  E(0, 17, 16, 20, T.l, false);
  arcL(0, 17, 21, 2.6, 4.3, T.h, 2.6, false);
  for (let i = 0; i < 8; i++) { const a = i * TAU / 8; C(Math.cos(a) * 12.5, 17 + Math.sin(a) * 15.5, 1.7, T.d, false); }
  C(0, 17, 8, S.m); C(-2.5, 14.5, 2.8, S.h, false);
  spark(29, 32, 6, T.h, false);
}, '#ff4d5e');
// the Chronicle: an old book open on a burning page
def('book', '#e8c27a', (T, S) => {
  bez([0, -12, -16, -20, -34, -24, -47, -18, -47, 0, -47, 14, -47, 32, -34, 28, -16, 30, 0, 40,
    16, 30, 34, 28, 47, 32, 47, 14, 47, 0, 47, -18, 34, -24, 16, -20, 0, -12]); ink(T.d);
  const page = (dy) => { g.beginPath(); g.moveTo(0, -16 + dy); g.bezierCurveTo(-12, -27 + dy, -30, -30 + dy, -42, -25 + dy); g.lineTo(-42, 23 + dy); g.bezierCurveTo(-30, 18 + dy, -12, 20 + dy, 0, 31 + dy); g.closePath(); };
  mir(() => { page(4); ink(T.l); });
  page(0); ink(T.h);
  g.save(); g.scale(-1, 1); page(0); ink(S === T ? T.l : '#fff3d6'); g.restore();
  LL([[-34, -16, -10, -13], [-34, -7, -10, -4], [-34, 2, -10, 5], [-34, 11, -18, 13]], T.d, 2.2, false);
  glow(21, 2, 30, S.m, 0.75);
  at(21, 12, 0.36, 0, bigFlame); fil(S.m);
  at(21, 15, 0.2, 0, bigFlame); fil(S.h);
  L([0, -15, 0, 31], T.d, 1.6, false);
  spark(30, -34, 6, S.h, false); spark(12, -40, 3.5, S.m, false);
}, '#ff7a2a');
// a straw training dummy on its post, target on the chest
def('dummy', '#d9b77e', (T, S) => {
  const wood = S === T ? T.d : '#8a5a3a', ring = S === T ? T.d : S.m, pale = S === T ? T.h : '#f4ecd8';
  LL([[0, 12, 0, 46], [-16, 46, 16, 46]], wood, 7);
  L([-38, -9, 38, -9], wood, 6);
  mir(() => LL([[34, -9, 46, -17], [34, -9, 48, -9], [34, -9, 46, -1]], T.l, 2.6));
  bez([0, -18, 18, -18, 22, -10, 22, 4, 22, 18, 18, 26, 12, 30, 4, 32, -4, 32, -12, 30, -18, 26, -22, 18, -22, 4, -22, -10, -18, -18, 0, -18]); ink(T.m);
  bez([-18, -14, -20, -6, -20, 10, -15, 24, -17, 12, -16, 0, -13, -12]); fil(T.l);
  LL([[-20, 26, 20, 26]], T.d, 2.4, false);
  C(0, 5, 13, pale, true, 2.6); C(0, 5, 9.5, ring, false); C(0, 5, 6, pale, false); C(0, 5, 2.8, ring, false);
  P([-4, -37, 0, -47, 3, -38, 9, -44, 7, -34, -2, -34], T.l);
  C(0, -28, 12, T.m); C(-4, -32, 4.5, T.l, false);
  LL([[-7, -31, -3, -27], [-3, -31, -7, -27], [3, -31, 7, -27], [7, -31, 3, -27]], T.k, 1.8, false);
  L([-5, -21.5, 5, -21.5], T.k, 1.6, false);
}, '#ff4d5e');
// a little altar burning five flames, one for each patron
def('shrine', '#ffd166', (T, S) => {
  const st = S === T ? { m: T.d, l: T.m, d: T.k } : S;
  R(-42, 31, 84, 13, 3, st.d);
  R(-33, 6, 66, 28, 3, st.m); F([-30, 9, -24, 9, -24, 31, -30, 31], st.l);
  R(-39, -2, 78, 10, 3, st.l);
  C(0, 20, 6.5, st.d, false); spark(0, 20, 4.5, T.m, false);
  const cols = ['#ff3355', '#b06bff', '#ff7a2a', '#8fd8ff', '#ffe14a'], hs = [18, 24, 32, 24, 18];
  for (let i = 0; i < 5; i++) {
    const x = (i - 2) * 15, tn = tones(S === T ? T.m : cols[i]);
    E(x, -2, 6, 2.6, st.d);
    flm(x, -3, 12, hs[i], 0.06 * (i - 2)); ink(tn.m);
    flm(x, -4, 6, hs[i] * 0.5, 0.05 * (i - 2)); fil(tn.h);
  }
}, '#9a8a9e');
// the forge: hearth fire behind an anvil, hammer ringing on it
def('forge', '#ff9a3c', (T, S) => {
  const stone = S === T ? T.k : '#4a3a44';
  g.beginPath(); g.moveTo(-36, 20); g.lineTo(-36, -14); g.arc(0, -14, 36, PI, 0); g.lineTo(36, 20); g.closePath(); ink(stone);
  g.beginPath(); g.moveTo(-23, 20); g.lineTo(-23, -12); g.arc(0, -12, 23, PI, 0); g.lineTo(23, 20); g.closePath(); fil('#140a10');
  arcL(0, -14, 30, PI + 0.2, TAU - 0.2, S === T ? T.d : '#6a5862', 3, false);
  glow(-6, -2, 30, T.m, 0.85);
  at(-8, 2, 0.5, 0, bigFlame); fil(T.m);
  at(-8, 7, 0.28, 0, bigFlame); fil(T.h);
  at(0, 16, 0.74, 0, () => {
    P([-45, -9, -18, -16, 36, -16, 36, -2, 13, -2, 7, 8, 7, 16, 22, 24, 22, 36, -24, 36, -24, 24, -9, 16, -9, 6, -22, 0, -36, -2], S.m);
    F([-45, -9, -18, -16, 36, -16, 36, -10, -18, -10, -38, -6], S.h);
    F([7, 16, 22, 24, 22, 36, -24, 36, -24, 30, 12, 30, 0, 16], S.d);
  });
  at(7, -9, 1, 1.05, () => {
    L([0, -6, 0, -42], S === T ? T.d : '#8a5a3a', 6);
    R(-15, -8, 30, 16, 3, S.l); F([-13, -6, 13, -6, 13, -2.5, -13, -2.5], S.h); F([10, -8, 15, -8, 15, 8, 10, 8], S.d);
  });
  spark(30, -6, 9, T.h); spark(-2, -6, 5, T.h, false); C(36, 6, 2, T.h, false); C(22, -22, 1.8, T.h, false);
}, '#cfd6e6');
// a half-unrolled parchment with a wax seal
def('scroll', '#efd9a6', (T, S) => {
  g.rotate(-0.2);
  P([-24, -34, 24, -34, 26, 28, -22, 28], T.m);
  F([-24, -34, -18, -34, -16, 28, -22, 28], T.l);
  LL([[-14, -22, 14, -22], [-14, -13, 16, -13], [-13, -4, 10, -4], [-12, 5, 15, 5]], T.d, 2.2, false);
  const roll = (y) => { R(-30, y - 7, 60, 14, 7, T.l); R(-26, y - 4, 50, 3, 1.5, T.h, false); C(-33, y, 5, T.d); C(33, y, 5, T.d); };
  roll(-37); roll(31);
  P([10, 22, 14, 44, 18, 36, 22, 42, 20, 22], S.d);
  C(16, 19, 9.5, S.m); C(16, 19, 5.5, S.d, false); C(13.5, 16.5, 2, S.h, false);
}, '#d0423a');

// --- UI
uiDef('pause', (T) => { R(-27, -34, 19, 68, 5, T.m); R(8, -34, 19, 68, 5, T.m); F([-23, -30, -19, -30, -19, 30, -23, 30], T.h); F([12, -30, 16, -30, 16, 30, 12, 30], T.h); });
uiDef('play', (T) => { P([-24, -38, 36, 0, -24, 38], T.m); F([-19, -29, -13, -26, -13, 26, -19, 29], T.h); });
uiDef('settings', (T) => {
  gear(8, 42, 31); g.moveTo(13, 0); g.arc(0, 0, 13, 0, TAU, true); ink(T.m);
  arcL(0, 0, 22, 2.8, 4.7, T.h, 4, false); arcL(0, 0, 22, -0.3, 1.5, T.d, 4, false);
});
uiDef('music', (T) => {
  LL([[-9, 26, -9, -28], [29, 16, 29, -38]], T.m, 7);
  P([-12.5, -36, 32.5, -46, 32.5, -30, -12.5, -20], T.m);
  E(-20, 28, 13, 9.5, T.m, true, -0.4); E(18, 18, 13, 9.5, T.m, true, -0.4);
  E(-22, 26, 6, 3.5, T.h, false, -0.4); E(16, 16, 6, 3.5, T.h, false, -0.4);
});
uiDef('sfx', (T) => {
  P([-42, -13, -28, -13, -7, -32, -7, 32, -28, 13, -42, 13], T.m);
  F([-38, -9, -29, -9, -29, 9, -38, 9], T.h);
  arcL(-4, 0, 18, -0.85, 0.85, T.m, 6.5); arcL(-4, 0, 34, -0.8, 0.8, T.m, 6.5);
});
uiDef('close', (T) => { LL([[-27, -27, 27, 27], [27, -27, -27, 27]], T.m, 13); L([-27, -27, -8, -8], T.h, 3.5, false); });
uiDef('lock', (T) => {
  g.beginPath(); g.moveTo(-16, 4); g.lineTo(-16, -16); g.arc(0, -16, 16, PI, 0); g.lineTo(16, 4); stk(OL, 9 + OW * 2); stk(T.l, 9);
  R(-28, -4, 56, 46, 8, T.m); R(-23, 0, 46, 5, 2.5, T.h, false);
  C(0, 15, 6.5, T.k, false); F([-3, 17, 3, 17, 5.5, 31, -5.5, 31], T.k);
});
uiDef('check', (T) => { L([-32, 2, -11, 25, 33, -27], T.m, 14); L([-30, 0, -12, 20], T.h, 3.5, false); });
uiDef('arrow', (T) => { P([-40, -11, 4, -11, 4, -32, 42, 0, 4, 32, 4, 11, -40, 11], T.m); F([-36, -7, 8, -7, 8, -23, 13, -19, 13, -2, -36, -2], T.h); });
uiDef('interact', (T) => {
  rr(-21, -4, 42, 44, 14); stk(OL, OW * 2);
  LL([[-15, 4, -18, -22], [-5, 0, -6, -36], [6, 0, 6, -38], [16, 4, 18, -26], [-18, 24, -36, 4]], T.m, 10.5);
  rr(-21, -4, 42, 44, 14); fil(T.m);
  LL([[-6, -34, -5.5, -14], [6, -36, 6, -14]], T.h, 3, false);
  circ(0, 19, 8.5); stk(T.d, 4);
});
uiDef('info', (T) => {
  C(0, 0, 38, T.m); arcL(0, 0, 32, 2.9, 4.6, T.h, 3.5, false);
  C(0, -19, 6.5, T.k, false); R(-5.5, -8, 11, 32, 3, T.k, false);
});
uiDef('trophy', (T) => {
  const handle = () => { g.beginPath(); g.moveTo(24, -31); g.bezierCurveTo(47, -33, 46, -7, 20, -7); };
  mir(() => { handle(); stk(OL, 6 + OW * 2); }); mir(() => { handle(); stk(T.m, 6); });
  bez([-26, -40, -8, -40, 8, -40, 26, -40, 26, -6, 13, 6, 5.5, 9, 5.5, 14, 5.5, 18, 5.5, 23, 10, 25, 14, 27, 19, 30, 19, 33, 19, 37, 19, 41,
    6, 41, -6, 41, -19, 41, -19, 37, -19, 33, -19, 30, -14, 27, -10, 25, -5.5, 23, -5.5, 18, -5.5, 14, -5.5, 9, -13, 6, -26, -6, -26, -40]); ink(T.m);
  bez([-21, -36, -17, -36, -15, -36, -13, -36, -13, -16, -9, -6, -3, 0, -12, -4, -21, -14, -21, -36]); fil(T.h);
  F([-19, 33, 19, 33, 19, 41, -19, 41], T.d);
  spark(6, -18, 9, T.h, false);
});
uiDef('clock', (T) => {
  C(0, 0, 39, T.m); C(0, 0, 29, T.k, false);
  arcL(0, 0, 34, 2.9, 4.6, T.h, 3.5, false);
  L([0, -19, 0, 0, 13, 9], T.m, 6, false); C(0, 0, 4, T.h, false);
});
uiDef('swords', (T) => { at(0, 0, 1.08, -PI / 4, () => sword(T, T)); at(0, 0, 1.08, PI / 4, () => sword(T, T)); });

// --- stats
def('hp', '#ff4d5e', (T) => {
  g.translate(0, -2); heartPath(); ink(T.m);
  bez([-31, -8, -32, -24, -20, -30, -12, -24, -22, -22, -25, -12, -24, -2, -26, 2, -30, -2, -31, -8]); fil(T.l);
  R(-5.5, -14, 11, 34, 2.5, T.h, false); R(-17, -2.5, 34, 11, 2.5, T.h, false);
});
def('damage', '#ff7a2a', (T, S) => {
  bigFlame(); ink(T.m);
  at(1, 16, 0.6, 0, bigFlame); fil(T.l);
  at(0, 0, 0.86, 0, () => sword(S, S));
}, '#efe6d6');
def('speed', '#7fe7ff', (T) => {
  bez([-42, 12, -38, -24, -2, -46, 44, -40, 32, -32, 24, -26, 19, -19, 27, -19, 35, -17, 41, -11, 28, -7, 18, -3, 11, 3,
    18, 5, 24, 8, 29, 14, 12, 22, -6, 26, -18, 24, -24, 32, -36, 30, -42, 12]); ink(T.m);
  bez([-42, 12, -38, -24, -2, -46, 44, -40, 10, -34, -20, -22, -30, 14, -34, 18, -40, 18, -42, 12]); fil(T.h);
  LL([[-22, 8, 0, -10, 20, -15], [-18, 18, 0, 6, 14, 4]], T.d, 2.6, false);
});
def('luck', '#6ff2a0', (T) => {
  L([0, 4, 3, 26, 14, 44], T.d, 6);
  const leaf = () => bez([0, -2, -26, -8, -26, -44, -7, -41, -3, -40, 0, -37, 0, -32, 0, -37, 3, -40, 7, -41, 26, -44, 26, -8, 0, -2]);
  g.translate(0, -3);
  for (let i = 0; i < 4; i++) { g.save(); g.rotate(PI / 4 + i * TAU / 4); leaf(); g.restore(); ink(T.m); }
  for (let i = 0; i < 4; i++) { g.save(); g.rotate(PI / 4 + i * TAU / 4); bez([-17, -22, -19, -32, -13, -37, -8, -36, -13, -32, -14, -26, -12, -18, -14, -18, -16, -20, -17, -22]); g.restore(); fil(T.h); }
  C(0, 0, 4, T.d, false);
});
def('gold', '#ffd54a', (T) => {
  const coin = (y, top) => { E(-8, y + 8, 27, 10, T.d); E(-8, y, 27, 10, top); };
  coin(30, T.m); coin(16, T.m); coin(2, T.l);
  E(-10, 1, 15, 4.5, T.h, false);
  C(21, 10, 18, T.m); C(21, 10, 12, T.l, false); R(19, 3, 4, 14, 1.5, T.d, false);
  spark(26, -30, 10, T.h);
});
def('crit', '#ff5a8a', (T, S) => {
  const ticks = [[0, -43, 0, -24], [0, 43, 0, 24], [-43, 0, -24, 0], [43, 0, 24, 0]];
  circ(0, 0, 29); stk(OL, 8 + OW * 2);
  LL(ticks, T.m, 8);
  circ(0, 0, 29); stk(T.m, 8);
  arcL(0, 0, 31, 3.4, 4.5, T.h, 2.5, false);
  spark(0, 0, 17, S.h);
}, '#ffd166');

export const ICON_NAMES = Object.keys(ICONS);

const _glowCache = new WeakMap();
function iconGlow(ctx, col, a) {
  let m = _glowCache.get(ctx);
  if (!m) _glowCache.set(ctx, m = new Map());
  const key = col + a;
  let gr = m.get(key);
  if (!gr) {
    gr = ctx.createRadialGradient(0, 0, 2, 0, 0, 50);
    gr.addColorStop(0, rgba(col, a)); gr.addColorStop(0.5, rgba(col, a * 0.36)); gr.addColorStop(1, rgba(col, 0));
    if (m.size > 64) m.clear();
    m.set(key, gr);
  }
  ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = gr; ctx.fillRect(-50, -50, 100, 100);
  ctx.globalCompositeOperation = 'source-over';
}

export function drawIcon(ctx, name, cx, cy, size, opts = {}) {
  if (!ctx || !(size > 0)) return;
  const ic = ICONS[name], pg = g, pw = OW;
  const o = opts || {}, a = o.alpha == null ? 1 : o.alpha;
  ctx.save();
  try {
    g = ctx;
    OW = Math.max(3.6, Math.min(5.2, 4 + (40 - size) * 0.06));
    ctx.translate(cx, cy); ctx.scale(size / 100, size / 100);
    if (a !== 1) ctx.globalAlpha *= a;
    ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.miterLimit = 4;
    if (ctx.setLineDash) ctx.setLineDash([]);
    ctx.shadowBlur = 0; ctx.shadowColor = 'transparent';
    if (!ic) { P([0, -20, 20, 0, 0, 20, -20, 0], '#8a8094'); F([0, -20, -20, 0, 0, 0], '#b9b0c4'); }
    else {
      const col = o.color || ic.c, T = tones(col), S = o.color || !ic.c2 ? T : tones(ic.c2);
      if (o.glow !== false) iconGlow(ctx, col, ic.gl);
      ic.d(T, S);
    }
  } finally { ctx.restore(); g = pg; OW = pw; }
}

const _urls = new Map();
function makeCanvas(w, h) {
  if (typeof document === 'undefined') return null;
  const c = document.createElement('canvas'); c.width = Math.max(1, Math.round(w)); c.height = Math.max(1, Math.round(h));
  return c;
}
export function iconURL(name, size = 48, opts = {}) {
  const o = opts || {}, dpr = o.dpr || 2;
  const key = `i|${name}|${size}|${dpr}|${o.color || ''}|${o.glow !== false}|${o.alpha == null ? 1 : o.alpha}`;
  let u = _urls.get(key);
  if (u !== undefined) return u;
  const c = makeCanvas(size * dpr, size * dpr), ctx = c && c.getContext('2d');
  if (!ctx) return '';
  ctx.scale(dpr, dpr);
  drawIcon(ctx, name, size / 2, size / 2, size, o);
  u = c.toDataURL('image/png');
  _urls.set(key, u);
  return u;
}

/* ---------------------------------------------------------------- portraits */
const PORTRAITS = Object.create(null);
const eyeCore = '#fffbe8';

// Morrow, the Pyre-Mother
PORTRAITS.fire = (t) => {
  const c = '#ff7a2a', c2 = '#ffd166', skin = '#2a1820', gold = '#e8a13a';
  glow(0, 82, 90, c, 0.5);
  const an = [-1.3, -0.88, -0.45, 0, 0.45, 0.88, 1.3], hh = [34, 46, 54, 62, 54, 46, 34];
  for (let pass = 0; pass < 3; pass++) an.forEach((a, i) => {
    const k = 1 + 0.08 * Math.sin(t * 7 + i * 2.1), h = hh[i] * k * [1, 0.62, 0.3][pass], w = [27, 15, 7][pass];
    at(Math.sin(a) * 31, 92 - Math.cos(a) * 30, 1, a + 0.08 * Math.sin(t * 3 + i), () => flm(0, 6, w, h, 0.14 * (i % 2 ? 1 : -1)));
    pass === 0 ? ink(c) : fil(pass === 1 ? c2 : '#fff3c4');
  });
  mir(() => { P([8, 172, 40, 106, 62, 176], '#5a1318'); L([40, 110, 59, 168], gold, 2.2, false); });
  rim(() => sym([0, 150, 26, 148, 54, 154, 66, 170, 74, 180, 78, 192, 80, 206, 50, 206, 20, 206, 0, 206]), '#3a0e14', c, -3, 3);
  LL([[-40, 176, -30, 206], [40, 176, 30, 206]], '#5a1318', 2, false);
  mir(() => { qL(13, 152, 34, 160, 46, 186, gold, 1.6); for (let i = 0; i < 3; i++) P(starPts(2, 3.2, 3.2, 0, 52 + i * 5, 176 + i * 10), c2, 1.2); });
  R(-11, 126, 22, 36, 4, '#150b11');
  g.beginPath(); g.ellipse(0, 154, 25, 12, 0, 0.15, PI - 0.15); stk(OL, 7); stk(gold, 3.2);
  glow(0, 172, 14, c, 0.8); P([0, 163, 6, 172, 0, 183, -6, 172], c2); F([0, 163, 6, 172, 0, 183], c);
  mir(() => P([35, 104, 39.5, 113, 35, 124, 30.5, 113], c2, 1.8));
  tone3(() => sym([0, 52, 22, 52, 34, 68, 34, 90, 34, 112, 22, 128, 9, 138, 5, 141, 2, 142, 0, 142]), skin, '#ff9a4a', '#0f080d');
  const cracks = [[-7, 60, -11, 72, -5, 80, -13, 86], [-21, 100, -27, 108, -22, 118, -14, 124, -16, 134],
    [15, 62, 21, 74, 17, 82], [26, 102, 18, 110, 22, 122, 13, 131], [-4, 128, -7, 134, -2, 141], [-22, 118, -14, 114], [18, 110, 10, 108]];
  alpha(0.85 + 0.15 * Math.sin(t * 2.2), () => { LL(cracks, c, 2.8, false); LL(cracks, c2, 1.2, false); });
  mir(() => {
    glow(14, 95, 15, c, 0.75);
    lens(14, 95, 9, 4.4, -0.1); ink(c2, 1.3);
    lens(14, 95, 5, 2.4, -0.1); fil(eyeCore);
    qL(4, 91.5, 14, 86, 24.5, 92, '#0c060b', 3);
    qL(4, 83, 14, 77, 26, 82, gold, 1.8);
  });
  LL([[1, 98, -2.5, 110, 3, 113]], '#0b0509', 1.7, false); L([4, 100, 5.5, 108], '#4a2a2e', 1.3, false);
  bez([-9, 121, -4, 117.5, -1, 119, 0, 120, 1, 119, 4, 117.5, 9, 121, 4, 128, -4, 128, -9, 121]); ink('#b8401a', 1.3);
  qL(-5, 123.5, 0, 125.5, 5, 123.5, c2, 1.2);
  P([-34, 80, -33, 62, -25, 69, -17, 55, -9, 65, 0, 45, 9, 65, 17, 55, 25, 69, 33, 62, 34, 80, 18, 74, 0, 72, -18, 74], gold);
  F([-33, 62, -25, 69, -17, 55, -9, 65, 0, 45, 0, 52, -9, 70, -17, 61, -25, 74, -32, 68], c2);
  glow(0, 63, 9, '#ff3b1a', 0.9); P([0, 56, 4.5, 63, 0, 70, -4.5, 63], '#ff3b1a', 1.3); C(-1, 61.5, 1.3, '#ffd9c2', false);
};

// Thren, the Stormbound
PORTRAITS.storm = (t) => {
  const c = '#ffe14a', c2 = '#7fe7ff', skin = '#465275', skinD = '#262d47', skinL = '#6f80ae', hair = '#141a36', iron = '#5d6478';
  glow(0, 84, 92, c2, 0.36); glow(0, 92, 58, c, 0.26);
  const fk = 0.55 + 0.45 * Math.abs(Math.sin(t * 9));
  alpha(0.5 + 0.5 * fk, () => {
    LL([[-72, 26, -62, 50, -70, 56, -60, 82], [70, 96, 62, 116, 72, 122, 66, 140]], c2, 3.4, false);
    LL([[-72, 26, -62, 50, -70, 56, -60, 82], [70, 96, 62, 116, 72, 122, 66, 140]], '#f4feff', 1.2, false);
  });
  rim(() => pth([-34, 128, -54, 104, -42, 98, -66, 72, -48, 70, -64, 40, -42, 50, -44, 18, -24, 40, -14, 6, 0, 34, 16, 2, 22, 36,
    46, 10, 42, 42, 70, 30, 52, 62, 76, 68, 54, 86, 66, 110, 44, 104, 36, 128]), hair, c2, -2.5, 3);
  LL([[-36, 44, -28, 60, -36, 64, -30, 80], [10, 16, 15, 32, 8, 36, 14, 50], [50, 36, 42, 52, 50, 56, 44, 72]], c, 1.5, false);
  rim(() => sym([0, 136, 22, 148, 52, 146, 72, 158, 84, 166, 88, 190, 88, 206, 50, 206, 20, 206, 0, 206]), skin, c, -3, 3);
  mir(() => qL(18, 186, 36, 196, 60, 182, skinD, 2));
  R(-22, 114, 44, 46, 6, skinD);
  tone3(() => sym([0, 54, 20, 54, 31, 62, 32, 82, 33, 100, 32, 116, 25, 130, 18, 140, 8, 146, 0, 146]), skin, c, skinD);
  // broken shackle collar + chain
  g.beginPath(); g.ellipse(-22, 174, 5, 8, 0.2, 0, TAU); stk(OL, 7); stk('#8a92a8', 3);
  g.beginPath(); g.ellipse(-27, 189, 5, 8, -0.3, 0, TAU); stk(OL, 7); stk(iron, 3);
  bez([-33, 141, -12, 150, 12, 150, 33, 141, 34, 147, 34, 154, 33, 161, 12, 170, -12, 170, -33, 161, -34, 154, -34, 147, -33, 141]); ink(iron);
  qL(-31, 145, 0, 155, 31, 145, '#aab2c8', 2);
  qL(-32, 158, 0, 168, 32, 158, '#343a4a', 2.5);
  F([11, 146, 17, 153, 12, 159, 17, 171, 24, 169, 20, 160, 25, 153, 20, 145], OL);
  alpha(fk, () => { glow(18, 157, 12, c, 0.9); L([15, 150, 20, 156, 16, 160, 21, 166], c, 1.6, false); });
  C(-19, 158, 2.2, '#2c3140', false); C(-4, 161, 2.2, '#2c3140', false);
  // beard, mouth
  P([-31, 106, -28, 130, -21, 125, -18, 142, -9, 135, -5, 151, 0, 139, 5, 151, 9, 135, 18, 142, 21, 125, 28, 130, 31, 106, 22, 116, 11, 112, 0, 116, -11, 112, -22, 116], hair, 2);
  LL([[-26, 126, -20, 118], [26, 126, 20, 118], [0, 146, 0, 136]], c2, 1.2, false);
  P([-9, 121, 9, 121, 7.5, 128, -7.5, 128], '#e9eef8', 1.5); LL([[-3, 121, -3, 128], [3, 121, 3, 128], [-8, 124.5, 8, 124.5]], '#232a42', 1, false);
  // eyes, brow
  mir(() => {
    glow(15, 95, 16, c, 0.95);
    pth([5, 93.5, 25, 88, 24, 96, 8, 99]); ink('#fffbd0', 1.3);
    alpha(fk, () => LL([[26, 91, 33, 86, 32, 92, 40, 87], [24, 97, 30, 100]], c, 1.4, false));
  });
  mir(() => P([31, 80, 7, 91, 2.5, 85, 29, 73], hair, 1.8));
  LL([[-2, 78, 0, 84, 2, 78], [-9, 73, 0, 75.5, 9, 73]], skinD, 1.5, false);
  F([0, 91, 4.5, 96, 6, 109, 0, 114], skinL); LL([[-6, 109, 0, 114, 6, 109]], skinD, 2, false);
  L([-25, 100, -13, 111], skinL, 1.6, false);
  rim(() => pth([-35, 84, -39, 56, -27, 38, -21, 58, -11, 34, -3, 56, 8, 36, 14, 58, 25, 40, 29, 58, 39, 54, 35, 84, 30, 64, 20, 68, 9, 60, -3, 67, -15, 60, -29, 67]), hair, c2, -2, 3);
};

// Ysolde, the Winter Widow
PORTRAITS.frost = (t) => {
  const c = '#8fd8ff', c2 = '#e8fbff', skin = '#dbe9f6', skinS = '#9db7d6', veil = '#1a2746', veilL = '#2c3f6c', dress = '#0f1730', hair = '#0b1126';
  glow(0, 84, 92, c, 0.4);
  [[-60, 36, 6, 0], [62, 58, 5, 1.7], [-68, 112, 4, 3.1], [58, 124, 3.5, 4.4], [40, 22, 3, 5.2]].forEach(([x, y, r, ph]) =>
    alpha(0.75 + 0.25 * Math.sin(t * 2 + ph), () => spark(x, y, r, c2, false)));
  rim(() => sym([0, 38, 28, 38, 45, 70, 51, 108, 57, 148, 71, 178, 79, 206, 50, 206, 20, 206, 0, 206]), veil, c, -3, 2);
  LL([[-44, 96, -52, 150, -64, 204], [44, 96, 50, 150, 60, 204], [-36, 120, -40, 170, -46, 204]], veilL, 1.6, false);
  rim(() => sym([0, 150, 18, 152, 40, 158, 53, 174, 59, 184, 61, 196, 61, 206, 40, 206, 20, 206, 0, 206]), dress, c, -2.5, 2.5);
  R(-8, 126, 16, 36, 3, skinS, true, 2);
  P([-15, 150, 0, 165, 15, 150, 20, 170, 0, 188, -20, 170], '#1c294c', 2);
  glow(0, 176, 12, c, 0.7); P(starPts(3, 7, 7, -PI / 2, 0, 176), c2, 1.5); F([0, 169, 6, 172.5, 6, 179.5, 0, 183], c);
  tone3(() => sym([0, 58, 17, 58, 27, 72, 27, 92, 27, 112, 17, 128, 6, 138, 3, 141, 1, 142, 0, 142]), skin, '#ffffff', skinS);
  mir(() => { bez([0, 56, 16, 55, 30, 68, 30, 100, 26, 86, 17, 73, 0, 69, 0, 64, 0, 60, 0, 56]); ink(hair, 1.6); });
  rim(() => sym([0, 38, 27, 38, 43, 62, 45, 104, 44, 120, 42, 132, 40, 142, 38, 110, 36, 72, 24, 59, 16, 55, 8, 55, 0, 55]), veilL, c, -2.5, 2);
  // tiara of ice
  const shard = (x, y, h, a) => at(x, y, 1, a, () => { P([0, -h, h * 0.2, -h * 0.26, 0, 3, -h * 0.2, -h * 0.26], c2, 1.8); F([0, -h, h * 0.2, -h * 0.26, 0, 3], c); });
  shard(-26, 56, 20, -0.7); shard(26, 56, 20, 0.7); shard(-14, 51, 30, -0.33); shard(14, 51, 30, 0.33); shard(0, 50, 42, 0);
  qL(-29, 60, 0, 47, 29, 60, OL, 6); qL(-29, 60, 0, 47, 29, 60, '#cfe9ff', 2.4);
  P([0, 58, 3.5, 64, 0, 71, -3.5, 64], c, 1.4);
  spark(-2.5, 26 + Math.sin(t * 3) * 3, 4, '#ffffff', false);
  // downcast eyes, frozen tears
  mir(() => {
    glow(12, 98, 12, c, 0.7);
    lens(12, 98, 8, 3.2, 0.12); fil(c); lens(12, 98.6, 4.5, 1.6, 0.12); fil('#ffffff');
    qL(3.5, 97, 12, 91, 21.5, 99.5, hair, 2.6);
    LL([[20, 97.5, 24, 96], [17, 94.5, 20, 92]], hair, 1.2, false);
    L([4, 84.5, 13, 84.5, 21.5, 88.5], hair, 1.7, false);
  });
  LL([[-12, 102, -12, 111], [13, 102, 13, 118]], c, 1.5, false);
  P([-12, 109, -8.5, 116, -12, 123, -15.5, 116], c2, 1.3); F([-12, 109, -8.5, 116, -12, 123], c);
  P([13, 117, 16, 123, 13, 129, 10, 123], c2, 1.3); F([13, 117, 16, 123, 13, 129], c);
  LL([[0.5, 100, -1.5, 111, 2, 113]], skinS, 1.6, false);
  bez([-5.5, 123, -2, 120.5, -0.5, 122, 0, 122.5, 0.5, 122, 2, 120.5, 5.5, 123, 2, 128, -2, 128, -5.5, 123]); ink('#3d5c94', 1.1);
  for (let i = 0; i < 4; i++) mir(() => C(48 + i * 3 + (i > 1 ? (i - 1) * 4 : 0), 118 + i * 22, 1.8, c, false));
};

// Sable, the Quiet Knife
PORTRAITS.shadow = (t) => {
  const c = '#b06bff', c2 = '#f0a6ff', hood = '#1b1029', hoodL = '#332052', dark = '#0b0612', mask = '#ded6ec', maskS = '#9a8eb8', skin = '#3b2a4a';
  glow(0, 88, 92, c, 0.42);
  at(0, 92, 1, -0.55, () => moon(0, 0, 73, 17, 65)); ink('#351c5e');
  at(0, 92, 1, -0.55, () => { g.beginPath(); g.arc(17, 0, 66.5, 2.0, 4.28); }); stk(c2, 1.8);
  at(0, 92, 1, -0.55, () => { g.beginPath(); g.arc(0, 0, 70, 2.3, 3.9); }); stk('#5a34a0', 2.5);
  rim(() => sym([0, 150, 16, 150, 36, 156, 48, 170, 56, 182, 58, 194, 58, 206, 30, 206, 10, 206, 0, 206]), hood, c, -2.5, 2.5);
  rim(() => pth([-10, 164, -40, 140, -62, 176, -52, 206, -20, 206]), '#2a1840', c, 2.5, 2.5);
  P([22, 158, 31, 163, -24, 206, -38, 206], '#40246a', 2);
  at(-4, 187, 1, -0.9, () => moon(0, 0, 7, 3.5, 6)); ink(c2, 1.6);
  rim(() => bez([7, 22, 21, 38, 43, 62, 44, 98, 45, 124, 37, 144, 25, 156, 9, 165, -9, 165, -25, 156, -37, 144, -45, 124, -44, 98, -43, 62, -15, 36, 7, 22]), hood, c, -3, 2.5);
  LL([[7, 25, 1, 42, 3, 60], [-34, 80, -38, 110, -30, 140]], hoodL, 1.8, false);
  sym([0, 60, 23, 60, 32, 80, 32, 102, 32, 125, 16, 143, 0, 147]); fil(dark); stk('#4a2c7c', 1.8);
  sym([0, 76, 15, 76, 22, 88, 22, 102, 22, 118, 12, 132, 0, 139]); fil(skin);
  qL(21.5, 94, 22, 120, 5, 137, c, 1.4);
  // half mask
  P([3, 75, -15, 77, -22.5, 90, -22.5, 104, -15, 121, -6, 117, 3, 108, 0.5, 100, 4.5, 91], mask, 1.6);
  F([-22.5, 90, -22.5, 104, -15, 121, -11, 114, -17.5, 103, -17.5, 90, -14, 80, -15, 77], maskS);
  lens(-11, 98, 7, 2.3, 0.22); fil(dark);
  at(-7, 86, 1, -0.9, () => moon(0, 0, 4.5, 2.2, 3.8)); fil(c);
  L([-15, 121, -13, 110], maskS, 1.2, false);
  // the eye
  const pulse = 0.85 + 0.15 * Math.sin(t * 3);
  glow(11, 98, 18, c, 0.95 * pulse);
  alpha(0.8, () => qL(17, 96.5, 28, 88, 38, 91, c2, 1.8));
  lens(11, 98, 7.5, 3.2, -0.22); ink(c2, 1.3);
  lens(11, 98, 3.8, 1.6, -0.22); fil('#ffffff');
  qL(4, 92, 12, 88, 20, 90, dark, 1.8);
  L([-2, 125.5, 5, 126.5, 10, 123.5], '#140b1d', 1.7, false);
  rim(() => bez([-33, 145, -18, 149, -7, 155, 0, 155, 7, 155, 18, 149, 33, 145, 36, 152, 34, 160, 28, 165, 12, 174, -12, 174, -28, 165, -34, 160, -36, 152, -33, 145]), '#2b1643', c, -2, 2);
  LL([[-28, 155, -12, 163, 0, 165, 12, 163, 28, 155]], '#472a70', 1.5, false);
  at(3, 50, 1, -0.5, () => moon(0, 0, 6.5, 3.2, 5.5)); ink(c2, 1.4);
};

// Garrow, the Red Glutton
PORTRAITS.blood = (t) => {
  const c = '#ff3355', c2 = '#ff9aa8', skin = '#701927', skinL = '#9c2c3e', skinD = '#3a0b14', ivory = '#f4e8d2', gold = '#e8b23a';
  glow(0, 100, 96, c, 0.42);
  rim(() => sym([0, 120, 50, 116, 88, 150, 92, 206, 50, 206, 20, 206, 0, 206]), skinD, c, -3, 3);
  mir(() => { P([44, 80, 64, 60, 60, 92, 49, 98], skin, 2); F([50, 80, 60, 68, 58, 88, 52, 92], skinD); });
  tone3(() => sym([0, 38, 30, 36, 47, 58, 49, 86, 52, 98, 66, 114, 63, 140, 60, 164, 30, 179, 0, 179]), skin, c, skinD, -3.5, 2, 5, -3);
  mir(() => E(46, 112, 7, 12, skinL, false, 0.25));
  C(-33, 62, 2.6, skinL, false); C(-27, 67, 1.6, skinL, false);
  at(21, 37, 1, 0.4, () => {
    crown(gold, '#a86f18'); F([-20, -14, -10, -3, -12, 2, -18.6, 2], '#ffe08a');
    C(0, 5, 2.4, c, false); C(-10, 5, 1.7, '#7fe7ff', false); C(10, 5, 1.7, '#7fe7ff', false);
  });
  mir(() => {
    P([7, 76, 20, 65, 35, 71, 33, 77, 20, 72, 10, 81], skinD, 1.6);
    glow(21, 85, 13, c, 0.95);
    C(21, 85, 5.6, '#ffe9c2', true, 1.4); C(21.5, 85.5, 2.1, OL, false);
    qL(13, 92, 21, 96, 29, 91, skinD, 1.8);
  });
  E(0, 102, 12, 7.5, skinL, true, 0, 1.6); C(-5, 104, 2.2, skinD, false); C(5, 104, 2.2, skinD, false);
  // the maw
  bez([-45, 111, -34, 123, -14, 125, 0, 123, 14, 125, 34, 123, 45, 111, 41, 147, 22, 164, 0, 164, -22, 164, -41, 147, -45, 111]); ink('#1c0509', 2.6);
  E(0, 156, 21, 7, '#c01f3c', false); E(-4, 154, 9, 2.5, c, false);
  for (let i = -4; i <= 4; i++) { const x = i * 8.4, y = 123.5 - Math.abs(i) * Math.abs(i) * 0.5; F([x - 4.4, y - 1, x + 4.4, y - 1, x, y + 11 - Math.abs(i)], ivory); }
  for (let i = -2; i <= 2; i++) { const x = i * 7.5; F([x - 3.6, 164, x + 3.6, 164, x, 155], ivory); }
  mir(() => {
    bez([21, 160, 23, 142, 29, 120, 37, 102, 41, 122, 39, 146, 34, 159, 29, 163, 25, 163, 21, 160]); ink(ivory, 2);
    bez([37, 102, 41, 122, 39, 146, 34, 159, 35, 140, 37, 122, 37, 102]); fil('#cdb893');
  });
  [[-14, 13, 0], [5, 21, 1.3], [16, 9, 2.6], [-30, 7, 3.9]].forEach(([x, len, ph]) => {
    const l = len * (1 + 0.12 * Math.sin(t * 2 + ph)), y0 = 165 - Math.abs(x) * 0.12;
    R(x - 2, y0, 4, l, 2, c, false); C(x, y0 + l, 3, c, false); C(x - 0.8, y0 + l - 0.8, 1, c2, false);
  });
  qL(-44, 112, -50, 108, -52, 102, skinD, 2); qL(44, 112, 50, 108, 52, 102, skinD, 2);
};

// Mother Soot, keeper of the hub pyre
PORTRAITS.keeper = (t) => {
  const c = '#ffb347', c2 = '#ff7a2a', shawl = '#4b443f', shawlL = '#70665e', shawlD = '#26211f', skin = '#9c8370', skinL = '#bfa58c', skinD = '#5e4c40';
  glow(0, 122, 82, c2, 0.3);
  const wisp = (x, ph, a, w) => {
    const s = Math.sin(t * 1.3 + ph) * 4;
    g.beginPath(); g.moveTo(x, 78);
    g.bezierCurveTo(x - 16 + s, 62, x + 16 - s, 52, x + 2 + s, 38);
    g.bezierCurveTo(x - 8 + s, 28, x + 10 - s, 24, x + 5 + s, 12);
    alpha(a, () => stk('#8d827b', w));
  };
  wisp(-8, 0, 0.55, 5); wisp(12, 2, 0.4, 3.5); wisp(-26, 4, 0.3, 2.5);
  g.translate(0, 200); g.scale(1.12, 1.12); g.translate(0, -200);
  rim(() => sym([0, 134, 30, 134, 56, 158, 64, 206, 40, 206, 20, 206, 0, 206]), shawl, c2, -2.5, 2.5);
  LL([[-44, 170, -50, 206], [44, 170, 50, 206], [-22, 176, -26, 206], [24, 180, 28, 206]], shawlD, 1.8, false);
  LL([[34, 180, 42, 185], [38, 177, 37, 189]], shawlL, 1.5, false);
  rim(() => sym([0, 76, 28, 74, 43, 96, 43, 120, 43, 142, 30, 160, 0, 162]), shawlL, '#ff9a4a', -2.2, 2);
  LL([[-30, 92, -36, 112, -34, 134], [-8, 80, -12, 86]], shawl, 1.8, false);
  sym([0, 88, 22, 88, 32, 104, 32, 120, 32, 138, 18, 151, 0, 151]); fil(shawlD);
  mir(() => qL(23, 99, 31, 110, 25.5, 126, '#e2dad2', 2.8));
  tone3(() => sym([0, 93, 20, 93, 28, 107, 28, 120, 28, 137, 15, 149, 0, 149]), skin, c, skinD, -2.2, 1.5, 4, -2);
  qL(-12, 101.5, 0, 98.5, 12, 101.5, skinD, 1.2); qL(-9, 105.5, 0, 103.5, 9, 105.5, skinD, 1.2);
  mir(() => {
    E(15, 131, 7, 5, '#b8876a', false);
    glow(12, 117, 12, c2, 0.6);
    C(12, 117, 7.6, c, true, 1.5); C(12, 117, 4.6, '#ffe9b8', false); C(10, 115, 1.8, '#ffffff', false);
    qL(4, 111, 13, 104.5, 22.5, 110.5, '#e2dad2', 2.6);
    qL(3.5, 124.5, 12, 128.5, 21, 124.5, skinD, 1.3);
    LL([[22.5, 115, 26, 113.5], [22.5, 119, 26, 120]], skinD, 1.1, false);
    qL(7.5, 131, 12.5, 136, 9.5, 142, skinD, 1.2);
  });
  E(0, 130.5, 6.2, 5.4, skinL, true, 0, 1.4); C(-1.8, 129, 1.5, '#e6d2bc', false);
  alpha(0.5, () => { E(-17, 136, 4.5, 2.4, '#241e1c', false, -0.4); E(14, 100, 4, 1.8, '#241e1c', false, 0.3); });
  qL(-7.5, 139.5, 0, 146, 7.5, 139.5, '#33251f', 1.8);
  LL([[-32, 148, 0, 168, 32, 148]], shawlD, 2.2, false); L([0, 168, 5, 206], shawlD, 2, false);
  glow(0, 169, 14, c2, 0.9 + 0.1 * Math.sin(t * 4)); C(0, 169, 5.2, c, true, 1.6); C(-0.8, 168, 2.2, '#fff1c9', false);
};

// Vex the Coin-Eyed
PORTRAITS.peddler = (t) => {
  const c = '#ffd54a', cloak = '#15432f', cloakL = '#227350', cloakD = '#0a2116', skin = '#75617f', skinD = '#47384f', ivory = '#eadfc4', goldD = '#a87810', ink2 = '#221829';
  glow(0, 90, 90, c, 0.28); glow(0, 96, 62, '#3fd68a', 0.2);
  for (const sx of [-1, 1]) {
    g.save(); g.scale(sx, 1);
    rim(() => bez([13, 64, 15, 40, 37, 34, 45, 2, 60, 30, 49, 60, 30, 68, 24, 68, 18, 66, 13, 64]), ivory, '#ffffff', -2.2 * sx, 1.5);
    bez([45, 2, 60, 30, 49, 60, 30, 68, 44, 54, 50, 30, 45, 2]); if (sx < 0) fil('#b3a47e');
    LL([[24, 46, 40, 54], [32, 34, 47, 40]], goldD, 4, false); LL([[24, 45, 40, 53], [32, 33, 47, 39]], c, 1.8, false);
    g.restore();
  }
  rim(() => sym([0, 150, 28, 150, 54, 158, 66, 176, 73, 188, 76, 196, 76, 206, 40, 206, 20, 206, 0, 206]), cloak, c, -2.5, 2.5);
  LL([[-46, 176, -52, 206], [46, 176, 50, 206]], cloakD, 2, false);
  rim(() => sym([0, 42, 26, 42, 45, 62, 45, 98, 45, 126, 37, 146, 22, 158, 12, 164, 4, 166, 0, 166]), cloak, c, -3, 2.5);
  LL([[-36, 70, -40, 104, -34, 136], [-14, 46, -20, 52]], cloakL, 2, false);
  sym([0, 57, 25, 57, 36, 78, 36, 102, 36, 127, 20, 147, 0, 153]); ink(c, 1.8);
  mir(() => qL(6, 59.5, 26, 62, 33, 92, '#fff0b0', 1.5));
  sym([0, 63, 20, 63, 30.5, 80, 30.5, 102, 30.5, 123, 17, 142, 0, 148]); fil(cloakD);
  tone3(() => sym([0, 68, 19, 68, 26.5, 82, 26.5, 98, 26.5, 113, 15, 129, 4, 144, 2, 147, 1, 148, 0, 148]), skin, c, skinD, -2.5, 1.5, 4, -2);
  P([-3.5, 143, 0, 157, 3.5, 143], ink2, 1.6);
  mir(() => {
    glow(11, 98, 15, c, 0.85 + 0.1 * Math.sin(t * 3));
    C(11, 98, 7.8, c, true, 1.6); circ(11, 98, 5.2); stk(goldD, 1.4);
    R(9.6, 94.4, 2.8, 7.2, 1, '#3a2a06', false); C(8.2, 94.8, 1.4, '#ffffff', false);
  });
  qL(-20, 88, -12, 83, -4, 88.5, ink2, 2.2); qL(4, 86, 12, 77, 21, 84, ink2, 2.2);
  LL([[0, 101, -2.5, 114, 3, 116.5]], skinD, 1.6, false);
  bez([-17, 120, -8, 126.5, 8, 126.5, 18, 118, 15, 134, -10, 137, -17, 120]); ink('#f4ecd8', 1.6);
  F([5, 125.5, 10.5, 123.5, 9.5, 131.5, 5, 133], c);
  LL([[-10, 124.5, -9.5, 131], [-5, 126, -5, 134], [0, 126.5, 0, 135], [5, 125.5, 5, 134], [10.5, 123.5, 9.5, 131.5]], '#6a5a4a', 0.9, false);
  qL(-17, 120, -21, 119, -22, 115, ink2, 1.5); qL(18, 118, 22, 116, 22.5, 112, ink2, 1.5);
  LL([[-26, 158, 0, 178, 26, 158]], c, 2.8);
  glow(0, 178, 13, c, 0.6); C(0, 178, 8.5, c, true, 1.8); circ(0, 178, 5.6); stk(goldD, 1.3); R(-2.4, 175.6, 4.8, 4.8, 1, '#3a2a06', false);
  at(55, 134 + Math.sin(t * 3) * 4, 1, 0.3, () => {
    const ry = 8 * Math.max(0.25, Math.abs(Math.cos(t * 4)));
    glow(0, 0, 14, c, 0.5); E(0, 0, 8, ry, c, true, 0, 1.6); E(0, 0, 5, ry * 0.62, '#fff0b0', false); R(-1.2, -ry * 0.4, 2.4, ry * 0.8, 1, goldD, false);
  });
};

// chain links along a quadratic curve, alternately face-on and edge-on, outlines merged
const chainQ = (x0, y0, cx, cy, x1, y1, n, col, r = 4.6, w = 2.2) => {
  const pts = [];
  for (let i = 0; i <= n; i++) {
    const u = i / n, v = 1 - u;
    pts.push([v * v * x0 + 2 * u * v * cx + u * u * x1, v * v * y0 + 2 * u * v * cy + u * u * y1,
      Math.atan2(2 * v * (cy - y0) + 2 * u * (y1 - cy), 2 * v * (cx - x0) + 2 * u * (x1 - cx)), i % 2]);
  }
  for (let pass = 0; pass < 2; pass++) for (const [x, y, a, e] of pts) {
    g.beginPath(); g.ellipse(x, y, r, e ? r * 0.24 : r * 0.62, a, 0, TAU); pass ? stk(col, w) : stk(OL, w + OW * 2);
  }
};

// Ilsa the Chainsmith, who keeps the hub forge
PORTRAITS.ilsa = (t) => {
  const c = '#ff7a2a', c2 = '#ffb347', tunic = '#7a2a1c', tunicL = '#a8452c', tunicD = '#3a120c', apron = '#1f191b', apronL = '#3d3337',
    skin = '#b47a58', skinL = '#d89a70', skinD = '#6e4230', hair = '#1a1214', iron = '#4c4652', ironL = '#8a8494', scar = '#e6b49a', wood = '#6a4428';
  const fk = 0.9 + 0.1 * Math.sin(t * 4.3) * Math.sin(t * 2.1 + 1);
  glow(0, 222, 130, c, 0.6 * fk); glow(0, 96, 84, c2, 0.16);
  // broad shoulders, rust-red tunic
  rim(() => sym([0, 128, 36, 126, 68, 136, 78, 156, 84, 170, 86, 188, 86, 206, 50, 206, 20, 206, 0, 206]), tunic, c, -3, 3);
  LL([[-60, 152, -66, 180], [58, 152, 64, 180]], tunicD, 2, false);
  // neck, open collar
  sym([0, 110, 17, 110, 20, 122, 21, 134, 22, 144, 14, 152, 0, 152]); ink(skinD);
  F([-23, 137, 23, 137, 0, 158], skinD);
  LL([[-25, 136, 0, 160, 25, 136]], tunicL, 3.4);
  // soot-black leather apron: bib and straps
  LL([[-27, 168, -36, 130], [27, 168, 36, 130]], apron, 8);
  P([-31, 163, 31, 163, 40, 206, -40, 206], apron);
  LL([[-27, 168, 27, 168], [-34, 186, -12, 190]], apronL, 1.5, false);
  C(-27, 167, 2.4, ironL, true, 1.2); C(27, 167, 2.4, ironL, true, 1.2);
  alpha(0.55, () => LL([[-14, 178, -4, 181], [12, 194, 22, 190], [-30, 140, -33, 150]], apronL, 2.2, false));
  // head
  mir(() => E(33, 101, 5.5, 9, skinD, true, 0.1));
  tone3(() => sym([0, 54, 22, 54, 34, 68, 34, 88, 34, 106, 33, 122, 25, 132, 17, 139, 6, 141, 0, 141]), skin, '#ffae78', skinD, -1.5, -3, 2.5, 4);
  // cropped hair with one ember streak
  rim(() => pth([-35, 96, -37, 74, -31, 58, -18, 48, -2, 45, 16, 47, 30, 56, 37, 72, 35, 96, 31, 80, 26, 72, 14, 70, 2, 66, -10, 70, -24, 71, -31, 80]), hair, '#5a2a22', -2, 3);
  L([-4, 46, -12, 57, -16, 71], c, 6, false); L([-5, 48, -11.5, 57.5, -14.5, 67], '#ffd9a0', 1.8, false);
  // heavy brows, small warm eyes crinkled at the corners
  mir(() => {
    P([5, 85.5, 24, 81.5, 28.5, 85.5, 7, 89], hair, 1.4);
    lens(15, 96, 7, 2.6, 0.04); fil('#f2e2d2');
    C(15.5, 96, 2.7, '#3a1c10', false); C(14.6, 95, 0.9, '#ffffff', false);
    qL(7, 93.5, 15, 89.6, 23.5, 94, '#2a140c', 2.2);
    L([22.5, 93.6, 27, 90.6], '#2a140c', 1.7, false);
    circ(35, 111, 3.6); stk(OL, 4.4); stk('#8a8494', 1.8);
    L([24, 99, 27.5, 100.5], skinD, 1.1, false);
  });
  L([-27, 78, -21, 90], scar, 1.6, false); L([-22, 101, -16, 113], scar, 1.6, false);
  LL([[1, 95, -2.5, 110, 4, 113]], skinD, 1.7, false);
  E(1, 127.4, 7, 2.6, '#9a4c3a', false, -0.12);
  qL(-10, 124, 0, 126.5, 11, 121.5, '#4a1e14', 2.2); qL(11, 121.5, 13, 120, 14, 117, skinD, 1.2);
  alpha(0.45, () => { E(-20, 117, 6, 3, '#22161a', false, -0.4); E(23, 130, 5, 2.4, '#22161a', false, 0.5); });
  glow(0, 150, 46, c, 0.22 * fk);
  // her left forearm folded across the apron, shackled
  L([90, 196, 24, 193], skin, 19); L([84, 189.5, 30, 187], skinL, 3.5, false);
  LL([[62, 198, 66, 190], [52, 197, 55, 191]], scar, 1.2, false);
  R(34, 181, 13, 25, 3, iron); F([36, 183, 39, 183, 39, 204, 36, 204], ironL);
  R(11, 183, 22, 21, 7, skin); LL([[17, 185, 17, 201], [23, 184, 23, 201], [29, 185, 29, 200]], skinD, 1.2, false);
  // her right forearm raised, the forge hammer over her shoulder
  L([-33, 188, -62, 88], wood, 5.5); L([-35, 182, -60, 92], '#9a6a40', 1.4, false);
  at(-63, 82, 1, -0.28, () => {
    R(-17, -12, 34, 24, 3, iron); F([-15, -10, 15, -10, 15, -6, -15, -6], ironL);
    R(-22, -14, 7, 28, 2, ironL); R(15, -14, 7, 28, 2, iron);
    alpha(0.9 * fk, () => { glow(-19, 0, 14, c, 0.7); F([-21, -12, -17, -12, -17, 12, -21, 12], c2); });
  });
  L([-75, 214, -47, 168], skin, 20); L([-69, 205, -51, 174], skinL, 4, false);
  LL([[-66, 196, -59, 199], [-60, 186, -55, 190], [-70, 210, -64, 211]], scar, 1.3, false);
  chainQ(-60, 188, -68, 194, -66, 206, 3, iron, 4.2, 2);
  at(-55, 184, 1, 0.52, () => { R(-15, -6.5, 30, 13, 3, iron); F([-13, -4.5, 13, -4.5, 13, -1.5, -13, -1.5], ironL); C(9, 2, 1.6, ironL, false); });
  at(-44, 161, 1, -0.28, () => {
    R(-12, -12, 24, 25, 8, skin);
    LL([[-10, -5, 6, -5], [-10, 1, 7, 1], [-10, 7, 6, 7]], skinD, 1.3, false);
    E(9, -9, 4.5, 6, skinL, true, 0.4, 1.6);
  });
};

// Ondine, the Last Voice: the drowned choir's last chorister
PORTRAITS.ondine = (t) => {
  const c = '#5cf0d8', c2 = '#c8fff4', skin = '#9cd2c6', skinL = '#c4ece2', skinD = '#5a948e', hair = '#0f3a3e', hairL = '#2a6e6c', hairD = '#06191c',
    robe = '#e6eeea', robeS = '#a6bcbc', teal = '#1c6a6e', pearl = '#f6f4ea', shell = '#ecd8c8', shellD = '#b8968a';
  const fl = 0.85 + 0.15 * Math.sin(t * 6.3) * Math.sin(t * 3.7);
  glow(0, 92, 94, c, 0.28);
  // long wet hair behind, past the shoulders
  rim(() => sym([0, 44, 32, 42, 48, 62, 48, 100, 48, 136, 56, 166, 60, 206, 30, 206, 10, 206, 0, 206]), hairD, c, -2.5, 2);
  // teal cassock, tattered white surplice, stole
  rim(() => sym([0, 144, 26, 144, 54, 152, 66, 170, 73, 182, 76, 194, 76, 206, 40, 206, 20, 206, 0, 206]), teal, c, -2.5, 2.5);
  P([-66, 172, -56, 156, -30, 146, 0, 150, 30, 146, 56, 156, 66, 172, 64, 188, 57, 181, 54, 194, 46, 185, 40, 199, 32, 189, 24, 201, 16, 191,
    8, 203, 0, 193, -8, 203, -16, 191, -24, 201, -32, 189, -40, 199, -46, 185, -54, 194, -57, 181, -64, 188], robe, 2);
  LL([[-40, 162, -44, 186], [40, 162, 44, 186], [-26, 158, -28, 192]], robeS, 1.6, false);
  mir(() => { P([7, 152, 17, 150, 19, 206, 9, 206], teal, 2); LL([[10, 170, 16, 170], [13, 167, 13, 174]], c2, 1.2, false); });
  sym([0, 120, 10, 120, 11, 130, 11, 140, 12, 148, 8, 152, 0, 152]); ink(skinD);
  mir(() => LL([[5, 136, 9, 138], [5, 141, 9, 143]], '#3e7470', 1, false));
  for (let i = -3; i <= 3; i++) C(i * 7.5, 150 + Math.abs(i) * 0.8, 5.2, robe, true, 1.4);
  // face
  tone3(() => sym([0, 58, 18, 58, 28, 72, 28, 92, 28, 112, 20, 127, 10, 136, 6, 139, 2, 140, 0, 140]), skin, c2, skinD);
  mir(() => {
    glow(12, 98, 11, c, 0.55);
    lens(12, 98, 7.5, 3.1, 0.06); fil('#effffb');
    C(12, 98.4, 2.8, c, false); C(12, 98.4, 1.2, '#08302e', false); C(11, 97.2, 0.8, '#ffffff', false);
    qL(4, 96, 12, 91.5, 20.5, 96.5, hairD, 1.9);
    qL(5, 84, 12, 82, 21, 87.5, hairD, 1.3);
    qL(6, 101.5, 12, 103.5, 19, 101, skinD, 0.9);
  });
  LL([[0.5, 100, -1.5, 111, 2, 113]], skinD, 1.4, false);
  const sing = 3 + 0.7 * Math.sin(t * 2.6);
  E(0, 124, 4.4, sing, '#123236', true, 0, 1.1); E(0, 124 + sing * 0.45, 2.6, sing * 0.35, '#3a6e70', false);
  qL(-5, 121, 0, 119, 5, 121, skinL, 1);
  drop(-19, 116, 1.5, 5); fil(c2);
  // center-parted wet hair over the shoulders, a few pearls caught in it
  mir(() => {
    bez([0, 50, 18, 46, 34, 58, 36, 82, 38, 110, 34, 140, 40, 178, 30, 170, 26, 150, 26, 128, 28, 104, 26, 80, 18, 68, 10, 62, 4, 60, 0, 60]); ink(hair, 1.8);
    bez([36, 120, 44, 140, 50, 160, 50, 192, 42, 180, 38, 160, 34, 140]); ink(hair, 1.8);
    qL(16, 56, 30, 70, 31, 104, hairL, 1.4); qL(33, 120, 32, 146, 37, 168, hairL, 1.2); qL(41, 142, 46, 160, 47, 182, hairL, 1.1);
  });
  for (const [x, y] of [[-31, 100], [34, 122], [-40, 156], [29, 76], [45, 168]]) { C(x, y, 2.5, pearl, true, 1); C(x - 0.8, y - 0.8, 0.8, '#ffffff', false); }
  // water dripping from the hair
  [[-40, 178, 0], [40, 178, 0.45], [-50, 192, 0.7], [50, 192, 0.2]].forEach(([x, y, ph]) => {
    const p = (t * 0.6 + ph) % 1;
    alpha(1 - p, () => { drop(x, y + p * 18, 1.8, 5.5); fil(c2); });
  });
  // the conch-shell lantern and its cold flame
  at(50, 170, 1, -0.3, () => {
    glow(0, -14, 36, c, 0.8 * fl);
    E(1, 25, 12, 6, skin, true, 0, 1.4);
    bez([-14, -3, -17, 8, -6, 20, 6, 32, 10, 22, 18, 10, 15, -3, 6, -7, -6, -7, -14, -3]); ink(shell, 1.6);
    bez([6, 32, 10, 22, 18, 10, 15, -3, 12, 8, 8, 20, 6, 32]); fil(shellD);
    qL(-14, 6, 2, 11, 16, 4, shellD, 1.3); qL(-8, 16, 3, 19, 13, 13, shellD, 1.3); qL(-1, 24, 5, 26, 9, 21, shellD, 1.1);
    for (const [x, y] of [[15, 1], [13, 11], [9, 20]]) P([x - 1.5, y - 2, x + 5, y - 1, x + 0.5, y + 2.5], shell, 1.2);
    bez([-14, -3, -22, 2, -22, 14, -15, 20, -15, 12, -14, 4, -14, -3]); ink('#f8e6dc', 1.4);
    E(0, -4, 12, 4.6, '#16262c', true, 0, 1.4);
    flm(0, -3, 16, 30 * fl, 0.1); ink(c, 1.4);
    flm(0, -4, 8, 16 * fl, 0.08); fil('#f4ffff');
    LL([[12, 26, 17, 15], [6, 29, 12, 19]], skin, 3.6); L([-11, 24, -17, 13], skin, 4);
  });
  // a faint note drifting off her song
  const np = (t * 0.25) % 1;
  alpha(Math.sin(np * PI) * 0.7, () => at(-46 - np * 6, 80 - np * 40, 1, 0, () => { E(0, 6, 3.2, 2.4, c2, false, -0.4); L([2.8, 5, 2.8, -7, 7, -4], c2, 1.3, false); }));
};

// Gorvak, Warden of the Vaults
PORTRAITS.gorvak = (t) => {
  const c = '#ff7a2a', c2 = '#ffb347', hot = '#fff3c4', body = '#4a4048', bodyL = '#6a6068', bodyD = '#2a2228', iron = '#8a8088', ironL = '#c8c0c8', ironD = '#5a5058', dark = '#140a0a', gold = '#e8c27a', goldD = '#a8803a';
  const pulse = 0.8 + 0.2 * Math.sin(t * 6);
  glow(0, 96, 98, c, 0.36);
  // the hulking torso, iron plates seamed with slag-light
  rim(() => sym([0, 118, 44, 116, 74, 132, 84, 160, 88, 174, 90, 190, 90, 206, 50, 206, 20, 206, 0, 206]), body, c, -3, 3);
  LL([[-66, 172, -32, 164, 0, 168, 32, 164, 66, 172]], bodyD, 2, false);
  const seams = [[-46, 148, -36, 156, -40, 164, -28, 172], [-22, 150, -14, 156], [16, 150, 24, 156, 20, 162], [-64, 184, -54, 190, -58, 200], [58, 186, 50, 194, 54, 204]];
  alpha(pulse, () => { LL(seams, c, 3.4, false); LL(seams, hot, 1.2, false); });
  // furnace belly grate
  glow(0, 206, 36, c2, 0.9 * pulse);
  g.beginPath(); g.moveTo(-25, 207); g.lineTo(-25, 196); g.arc(0, 196, 25, PI, 0); g.lineTo(25, 207); g.closePath(); ink(dark);
  g.beginPath(); g.moveTo(-19, 207); g.lineTo(-19, 197); g.arc(0, 197, 19, PI, 0); g.lineTo(19, 207); g.closePath(); alpha(pulse, () => fil(c));
  alpha(pulse, () => { glow(0, 204, 18, hot, 0.9); });
  LL([[-10, 180, -10, 207], [0, 177, 0, 207], [10, 180, 10, 207]], iron, 3.4);
  // gorget
  E(0, 130, 40, 13, ironD); E(0, 127, 34, 7, bodyD, false);
  // spikes crowning the cage helm (behind it)
  for (const a of [-2.45, -1.95, -1.57, -1.19, -0.69]) at(Math.cos(a) * 36, 84 + Math.sin(a) * 36, 1, a + PI / 2, () => { P([-5, 2, 0, -16, 5, 2], ironL, 2); F([0, -16, 5, 2, 0, 2], iron); });
  // the cage helm, full of fire
  C(0, 84, 40, dark);
  g.save(); circ(0, 84, 39); g.clip();
  glow(0, 100, 54, c, 0.95);
  for (let i = -2; i <= 2; i++) {
    const h = 54 + 10 * Math.sin(t * 7 + i * 1.7) - Math.abs(i) * 8;
    flm(i * 15, 128, 30, h, 0.1 * i); fil(c); flm(i * 15, 126, 17, h * 0.62, 0.1 * i); fil(c2);
  }
  mir(() => { glow(13, 84, 16, hot, 0.95); lens(13, 84, 7.5, 3.4, -0.32); fil(hot); lens(13, 84, 4, 1.6, -0.32); fil('#ffffff'); });
  g.restore();
  const bars = () => {
    g.beginPath(); g.ellipse(0, 84, 15, 40, 0, 0, TAU); g.moveTo(0, 44); g.lineTo(0, 124);
    g.moveTo(31, 84); g.ellipse(0, 84, 31, 40, 0, 0, TAU);
  };
  bars(); stk(OL, 3.6 + OW * 2); circ(0, 84, 40); stk(OL, 5 + OW * 2);
  g.beginPath(); g.ellipse(0, 86, 40, 10, 0, 0, PI); stk(OL, 4.2 + OW * 2);
  bars(); stk(iron, 3.6); circ(0, 84, 40); stk(iron, 5);
  g.beginPath(); g.ellipse(0, 86, 40, 10, 0, 0, PI); stk(iron, 4.2);
  arcL(0, 84, 39.5, 3.5, 4.6, ironL, 1.8, false); g.beginPath(); g.ellipse(0, 86, 39, 9, 0, 1.9, 2.9); stk(ironL, 1.6);
  // the helm's open crown and the fire pouring out of it
  const fh = 26 + 6 * Math.sin(t * 8);
  flm(0, 48, 24, fh, 0.1); ink(c); flm(0, 47, 12, fh * 0.6, 0.1); fil(c2);
  E(0, 46, 14, 4.5, ironD, true);
  // spiked pauldrons
  mir(() => {
    for (const [x, y, a] of [[54, 118, -0.3], [72, 122, 0.45], [84, 140, 1.15]]) at(x, y, 1, a, () => { P([-6, 4, 0, -22, 6, 4], ironL, 2); F([0, -22, 6, 4, 0, 4], iron); });
    tone3(() => circ(60, 144, 28), bodyL, '#b4acb8', bodyD, -3, 2, 6, -4);
    arcL(60, 144, 21, 3.4, 4.6, '#9a929e', 2, false);
    C(60, 144, 3.4, ironD, true, 1.2);
  });
  // the warden's keys, on a chain across his chest
  chainQ(-50, 156, -10, 192, 34, 162, 13, iron, 4.2, 2.2);
  const sw = Math.sin(t * 2.2) * 0.12;
  circ(36, 166, 7); stk(OL, 2.6 + OW * 2); stk(gold, 2.6);
  for (const [k, len] of [[-0.45, 16], [0, 20], [0.45, 14]]) at(36, 172, 1, k + sw, () => {
    L([0, 0, 0, len], gold, 2.6); R(0, len - 5, 5, 3, 0.6, goldD); R(0, len - 9, 4, 2.6, 0.6, goldD);
    C(0, 0.5, 2.6, gold, true, 1.2);
  });
};

// Seraphine, the Hollow Cantor
PORTRAITS.seraphine = (t) => {
  const c = '#5cf0d8', c2 = '#e0fff8', robe = '#14424e', robeL = '#1f6474', robeD = '#0a2630', hood = '#185462', voidC = '#020608',
    bone = '#d8f4ee', boneD = '#8ab8b4', gold = '#d8b060', goldD = '#8a6a2a', weed = '#3e7a4c';
  const k = 0.8 + 0.2 * Math.sin(t * 2.4);
  glow(0, 84, 100, c, 0.32);
  // the spiked halo, turning slowly behind her
  at(0, 80, 1, t * 0.15, () => {
    const spikes = (o) => { for (let i = 0; i < 16; i++) { g.save(); g.rotate(i * TAU / 16); pth([-3.6, -50, 0, -(63 + (i % 2) * 12), 3.6, -50]); g.restore(); o ? fil(c) : stk(OL, OW * 2); } };
    spikes(0); circ(0, 0, 50); stk(OL, 5 + OW * 2);
    spikes(1); circ(0, 0, 50); stk(c, 5); circ(0, 0, 50); stk(c2, 1.6);
  });
  glow(0, 80, 64, c, 0.22 * k);
  // four hands: spined fingers, a gold band at the wrist, palms alight
  const hand = () => {
    for (const [x, a, l] of [[-6, -0.35, 16], [-2, -0.12, 19], [2, 0.1, 19], [6, 0.32, 16]]) at(x, 0, 1, a, () => P([-2.2, 0, 0, -l, 2.2, 0], bone, 1.6));
    E(0, 2, 8, 7, bone, true, 0, 1.6); E(-2, 0, 3, 2.4, '#ffffff', false);
    alpha(k, () => glow(0, -2, 14, c, 0.6));
  };
  // upper arms raised in blessing
  mir(() => {
    L([34, 150, 60, 98], robeL, 13);
    L([31, 146, 53, 104], hood, 3, false);
    R(52, 88, 16, 9, 3, gold, true, 1.6);
    at(61, 80, 1, 0.25, hand);
  });
  // the bell of the robe, banded with light
  rim(() => sym([0, 136, 30, 136, 56, 148, 66, 166, 72, 180, 74, 192, 74, 206, 40, 206, 20, 206, 0, 206]), robe, c, -2.5, 2.5);
  LL([[-48, 160, -56, 206], [48, 160, 56, 206]], robeD, 2, false);
  alpha(k, () => { LL([[0, 158, 0, 206], [-62, 192, -30, 198, 0, 200, 30, 198, 62, 192]], c, 2.6, false); LL([[0, 158, 0, 206]], c2, 1, false); });
  // seaweed caught on her, swaying
  for (const [x, ph] of [[-34, 0], [-22, 1.3], [24, 2.1], [36, 3.4]]) {
    const s = Math.sin(t * 1.5 + ph) * 5;
    g.beginPath(); g.moveTo(x, 152); g.quadraticCurveTo(x + s, 172, x + 3 + s * 1.4, 194); stk(OL, 2.6 + OW * 2); stk(weed, 2.6);
  }
  // gold neck rings and a little bell
  g.beginPath(); g.ellipse(0, 160, 46, 11, 0, 0.05, PI - 0.05); stk(OL, 3.6 + OW * 2); stk(gold, 3.6);
  g.beginPath(); g.ellipse(0, 148, 38, 9, 0, 0.05, PI - 0.05); stk(OL, 3.6 + OW * 2); stk(gold, 3.6);
  g.beginPath(); g.ellipse(0, 148, 37, 8, 0, 0.6, 1.4); stk('#ffe8a8', 1.2);
  bez([-5, 176, -5, 168, 5, 168, 5, 176, 6, 178, -6, 178, -5, 176]); ink(gold, 1.4); C(0, 179, 1.6, goldD, false);
  // lower hands open, palms up, each kindling a light
  mir(() => {
    L([60, 210, 34, 190], robeL, 12);
    at(27, 182, 0.82, -0.5, () => { R(-7, 4, 14, 7, 2.5, gold, true, 1.6); hand(); });
    alpha(k, () => { glow(23, 166, 12, c, 0.9); C(23, 166, 3.4, c2, true, 1.2); });
  });
  // the hood, and the hollow where her face should be
  rim(() => sym([0, 24, 6, 30, 42, 58, 42, 100, 42, 134, 28, 152, 0, 154]), hood, c, -3, 2);
  LL([[-30, 70, -34, 110, -30, 140], [6, 30, 3, 44]], robeL, 1.8, false);
  E(0, 101, 24, 31, robeD, false);
  E(0, 102, 21, 27, voidC, false);
  glow(0, 100, 30, c, 0.95 * k);
  circ(0, 100, 11); stk(c, 3.8); circ(0, 100, 11); stk(c2, 1.4);
  alpha(0.35, () => { circ(0, 100, 16); stk(c, 1); });
  // drips from the hood's edge
  [[-26, 146, 0], [22, 150, 0.5]].forEach(([x, y, ph]) => { const p = (t * 0.5 + ph) % 1; alpha(1 - p, () => { drop(x, y + p * 16, 1.6, 5); fil(c2); }); });
};

// Azhkar, the Ashen King
PORTRAITS.azhkar = (t) => {
  const c = '#c060ff', c2 = '#f0d0ff', gold = '#f0c860', goldD = '#a87a2c', goldL = '#fff0b8', armor = '#3a2a4c', armorL = '#5a4474', armorD = '#1c1428',
    cape = '#2a0f4a', capeL = '#46207a', mask = '#d6ced8', maskS = '#948aa4', hollow = '#120a18';
  const pulse = 0.8 + 0.2 * Math.sin(t * 5);
  glow(0, 86, 98, c, 0.38);
  // drifting ash
  for (let i = 0; i < 9; i++) {
    const p = (t * 0.07 + i * 0.137) % 1, x = -70 + ((i * 53) % 140) + Math.sin(t + i) * 4, y = 200 - p * 200;
    alpha(Math.sin(p * PI) * 0.7, () => R(x, y, 2.6, 2.6, 0.6, '#a49aac', false));
  }
  // the rune-lit greatsword slung across his back
  at(-58, 118, 1, -0.16, () => {
    P([-7, 50, -7, -66, 0, -82, 7, -66, 7, 50], '#241a30'); F([-7, 50, -7, -66, 0, -82, 0, 50], '#d8ccf0');
    alpha(pulse, () => { glow(0, -30, 26, c, 0.5); L([0, -64, 0, 40], c, 2.4, false); L([0, -60, 0, 36], c2, 0.9, false); });
  });
  // high collar of the cape, flared behind the head
  mir(() => { P([14, 140, 26, 72, 52, 30, 54, 78, 46, 140], capeL); L([27, 74, 51, 34], gold, 2, false); F([26, 72, 52, 30, 54, 78, 44, 100], cape); });
  // shoulders: cape, breastplate, the heart-gem
  rim(() => sym([0, 134, 36, 132, 64, 142, 76, 162, 82, 176, 84, 192, 84, 206, 50, 206, 20, 206, 0, 206]), cape, c, -3, 3);
  rim(() => sym([0, 142, 22, 140, 40, 148, 44, 168, 46, 186, 42, 200, 40, 206, 20, 206, 10, 206, 0, 206]), armor, c, -2, 2);
  LL([[-38, 150, 0, 162, 38, 150], [0, 162, 0, 206], [-42, 190, -22, 194]], gold, 2.4);
  LL([[22, 194, 42, 190]], gold, 2.4);
  glow(0, 179, 24, c, 0.9 * pulse);
  P([0, 163, 12, 179, 0, 195, -12, 179], gold, 1.8);
  P([0, 167, 8, 179, 0, 191, -8, 179], c, 1.2); F([0, 167, 8, 179, 0, 179], c2); C(-2, 175, 1.4, '#ffffff', false);
  // horned pauldrons
  mir(() => {
    bez([58, 136, 68, 120, 80, 112, 90, 92, 92, 110, 86, 128, 72, 142]); ink(gold, 1.8);
    bez([90, 92, 92, 110, 86, 128, 72, 142, 82, 124, 88, 110, 90, 92]); fil(goldD);
    P([28, 144, 52, 130, 74, 136, 84, 158, 66, 168, 40, 162], armorL);
    L([30, 143, 52, 131, 73, 136, 83, 156], gold, 2.4);
    F([40, 162, 66, 168, 84, 158, 80, 152, 64, 160, 42, 156], armorD);
  });
  // dark coif, ash-pale mask
  rim(() => sym([0, 52, 24, 52, 36, 70, 36, 96, 36, 122, 28, 140, 0, 144]), hollow, c, -2, 2);
  tone3(() => sym([0, 62, 18, 62, 27, 74, 27, 92, 27, 108, 22, 122, 14, 130, 8, 134, 3, 136, 0, 136]), mask, '#ffffff', maskS);
  mir(() => {
    P([3, 92, 12, 86, 25, 88, 23, 100, 12, 103, 5, 99], hollow, 1.4);
    glow(14, 94, 15, c, 0.95 * pulse);
    lens(14, 94, 6.2, 2.5, -0.22); fil(c); lens(14, 94, 3, 1.1, -0.22); fil('#ffffff');
  });
  P([0, 104, 3.4, 113, -3.4, 113], hollow, 1.2);
  R(-10, 120, 20, 8, 2, hollow, true, 1.2); LL([[-5, 120, -5, 128], [0, 120, 0, 128], [5, 120, 5, 128]], maskS, 1.2, false);
  const cracks = [[-19, 74, -14, 82, -18, 90], [17, 106, 22, 116, 19, 124], [6, 66, 9, 74]];
  LL(cracks, hollow, 1.6, false); alpha(0.8 * pulse, () => LL(cracks, c, 0.9, false));
  // the crown and its ash-violet flame
  const fh = 28 + 5 * Math.sin(t * 7.5);
  glow(0, 26, 26, c, 0.8);
  flm(0, 30, 18, fh, 0.12); ink(c); flm(0, 29, 9, fh * 0.6, 0.1); fil(c2); flm(0, 28, 4, fh * 0.3, 0.1); fil('#ffffff');
  P([-28, 72, -31, 40, -20, 57, -12, 30, -5, 55, 0, 20, 5, 55, 12, 30, 20, 57, 31, 40, 28, 72], gold);
  F([-31, 40, -20, 57, -12, 30, -5, 55, 0, 20, 0, 60, -27, 64], goldL);
  R(-29, 62, 58, 11, 2, goldD); L([-27, 64.5, 27, 64.5], gold, 1.4, false);
  glow(0, 67, 10, c, 0.9); P([0, 61, 4.5, 67.5, 0, 74, -4.5, 67.5], c, 1.2);
  mir(() => C(17, 67.5, 2, c2, false));
};

export const PORTRAIT_IDS = ['fire', 'storm', 'frost', 'shadow', 'blood', 'keeper', 'peddler', 'ilsa', 'ondine', 'gorvak', 'seraphine', 'azhkar'];

export function drawPortrait(ctx, id, x, y, w, h, t = 0) {
  if (!ctx || !(w > 0) || !(h > 0)) return;
  const fn = PORTRAITS[id], pg = g, pw = OW;
  ctx.save();
  try {
    g = ctx; OW = 2.4;
    ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    const s = Math.min(w / 160, h / 200);
    ctx.translate(x + w / 2, y + h - 200 * s); ctx.scale(s, s);
    ctx.lineJoin = 'round'; ctx.lineCap = 'round'; ctx.miterLimit = 4;
    if (ctx.setLineDash) ctx.setLineDash([]);
    ctx.shadowBlur = 0; ctx.shadowColor = 'transparent';
    if (fn) fn(+t || 0);
    else if (spriteReady(id)) {
      // no painted portrait: the character's own rendered sprite, three-quarter front, filling the frame
      const m = spriteMeta(id), k = 186 / (m.ay / m.scale);
      drawSprite(ctx, id, 'idle', 1, 0, 198, { scale: k });
    } else { OW = 4; ctx.translate(0, 100); P([0, -20, 20, 0, 0, 20, -20, 0], '#8a8094'); F([0, -20, -20, 0, 0, 0], '#b9b0c4'); }
  } finally { ctx.restore(); g = pg; OW = pw; }
}

export function portraitURL(id, w = 160, h = 200) {
  const key = `p|${id}|${w}|${h}`;
  let u = _urls.get(key);
  if (u !== undefined) return u;
  const c = makeCanvas(w * 2, h * 2), ctx = c && c.getContext('2d');
  if (!ctx) return '';
  ctx.scale(2, 2);
  drawPortrait(ctx, id, 0, 0, w, h, 0);
  u = c.toDataURL('image/png');
  if (!PORTRAITS[id] && !spriteReady(id)) return u;      // not cached: the sprite may still be loading
  _urls.set(key, u);
  return u;
}
