// Touch (virtual stick + buttons), keyboard and mouse input, unified into one `input` object.
import { G } from './state.js';
import { clamp } from './util.js';
import { groundAngle } from './gfx.js';
import { layoutEditing } from './layout.js';
import { toStage } from './screen.js';

export const input = {
  mx: 0, my: 0,             // movement vector on the ground (world space), length 0..1
  jx: 0, jy: 0,             // the same as pushed on the stick or keys (screen space)
  attack: false,            // held
  buf: { attack: 0, special: 0, dash: 0, cast: 0, interact: 0, wrath: 0 },   // buffered presses (seconds remaining)
  pause: false,
  aimActive: false, aimX: 0, aimY: 0,   // mouse aim (screen px), desktop only
  touch: false,
  lastMouse: -99,
};
const BUFFER = 0.22;
const keys = new Set();
let stick = null;     // { id, ox, oy }
let els = {};
const STICK_R = 54;

export function press(act) { input.buf[act] = BUFFER; }
export function consume(act) { if (input.buf[act] > 0) { input.buf[act] = 0; return true; } return false; }

export function initInput() {
  els = {
    zone: document.getElementById('stick-zone'),
    base: document.getElementById('stick-base'),
    knob: document.getElementById('stick-knob'),
  };
  // ---- virtual stick ----
  const zone = els.zone;
  zone.addEventListener('pointerdown', (e) => {
    if (e.pointerType === 'mouse' || layoutEditing()) return;
    input.touch = true;
    document.body.classList.add('touch');
    if (stick) return;
    const q = toStage(e.clientX, e.clientY);
    stick = { id: e.pointerId, ox: q.x, oy: q.y };
    try { zone.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
    els.base.style.display = 'block';
    els.base.style.left = q.x + 'px'; els.base.style.top = q.y + 'px';
    els.knob.style.transform = 'translate(-50%,-50%)';
    e.preventDefault();
  });
  const move = (e) => {
    if (!stick || e.pointerId !== stick.id) return;
    const q = toStage(e.clientX, e.clientY);
    let dx = q.x - stick.ox, dy = q.y - stick.oy;
    const d = Math.hypot(dx, dy);
    if (d > STICK_R) {
      // drag the base along so the thumb never "falls off" the stick
      const over = d - STICK_R;
      stick.ox += (dx / d) * over; stick.oy += (dy / d) * over;
      els.base.style.left = stick.ox + 'px'; els.base.style.top = stick.oy + 'px';
      dx = (dx / d) * STICK_R; dy = (dy / d) * STICK_R;
    }
    const m = Math.min(1, d / STICK_R);
    if (m < 0.14) { input.jx = 0; input.jy = 0; } else {
      const k = (m - 0.14) / 0.86 / (d || 1);
      input.jx = dx * k * (d > STICK_R ? d / STICK_R : 1); input.jy = dy * k * (d > STICK_R ? d / STICK_R : 1);
      const l = Math.hypot(input.jx, input.jy); if (l > 1) { input.jx /= l; input.jy /= l; }
    }
    els.knob.style.transform = `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px))`;
    e.preventDefault();
  };
  const end = (e) => {
    if (!stick || e.pointerId !== stick.id) return;
    stick = null; input.jx = 0; input.jy = 0;
    els.base.style.display = 'none';
  };
  zone.addEventListener('pointermove', move);
  zone.addEventListener('pointerup', end);
  zone.addEventListener('pointercancel', end);
  zone.addEventListener('lostpointercapture', end);

  // ---- action buttons ----
  for (const btn of document.querySelectorAll('[data-act]')) {
    const act = btn.dataset.act;
    const down = (e) => {
      e.preventDefault();
      if (layoutEditing()) return;          // the buttons are being dragged around, not pressed
      if (e.pointerType !== 'mouse') { input.touch = true; document.body.classList.add('touch'); }
      btn.classList.add('down');
      try { btn.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
      if (act === 'attack') { input.attack = true; press('attack'); press('interact'); }
      else if (act === 'pause') input.pause = true;
      else press(act);
    };
    const up = (e) => {
      btn.classList.remove('down');
      if (act === 'attack') input.attack = false;
    };
    btn.addEventListener('pointerdown', down);
    btn.addEventListener('pointerup', up);
    btn.addEventListener('pointercancel', up);
    btn.addEventListener('lostpointercapture', up);
    btn.addEventListener('contextmenu', (e) => e.preventDefault());
  }

  // ---- keyboard ----
  window.addEventListener('keydown', (e) => {
    if (e.repeat) return;
    const k = e.key.toLowerCase();
    keys.add(k);
    if (k === 'j' || k === 'z') { input.attack = true; press('attack'); }
    else if (k === 'k' || k === 'x') press('special');
    else if (k === ' ' || k === 'shift') { press('dash'); e.preventDefault(); }
    else if (k === 'l' || k === 'q' || k === 'c') press('cast');
    else if (k === 'e' || k === 'enter' || k === 'f') press('interact');
    else if (k === 'r' || k === 'v') press('wrath');
    else if (k === 'escape' || k === 'p') input.pause = true;
    if (['arrowup', 'arrowdown', 'arrowleft', 'arrowright', ' '].includes(k)) e.preventDefault();
  });
  window.addEventListener('keyup', (e) => {
    const k = e.key.toLowerCase();
    keys.delete(k);
    if (k === 'j' || k === 'z') input.attack = false;
  });
  window.addEventListener('blur', () => { keys.clear(); input.attack = false; });

  // ---- mouse (desktop) ----
  const cv = document.getElementById('game');
  window.addEventListener('mousemove', (e) => { const q = toStage(e.clientX, e.clientY); input.aimX = q.x; input.aimY = q.y; input.lastMouse = G.real; });
  cv.addEventListener('mousedown', (e) => {
    if (input.touch) return;
    const q = toStage(e.clientX, e.clientY);
    input.aimX = q.x; input.aimY = q.y; input.lastMouse = G.real;
    if (e.button === 0) { input.attack = true; press('attack'); }
    else if (e.button === 2) press('special');
  });
  window.addEventListener('mouseup', (e) => { if (e.button === 0 && !input.touch) input.attack = false; });
  window.addEventListener('contextmenu', (e) => e.preventDefault());
  // stop iOS double-tap zoom / rubber-banding
  document.addEventListener('gesturestart', (e) => e.preventDefault());
  document.addEventListener('touchmove', (e) => { if (!e.target.closest || !e.target.closest('.scroll, .p-body')) e.preventDefault(); }, { passive: false });
}

export function pollInput(dt) {
  if (!stick) {
    let x = 0, y = 0;
    if (keys.has('a') || keys.has('arrowleft')) x -= 1;
    if (keys.has('d') || keys.has('arrowright')) x += 1;
    if (keys.has('w') || keys.has('arrowup')) y -= 1;
    if (keys.has('s') || keys.has('arrowdown')) y += 1;
    const l = Math.hypot(x, y);
    if (l > 0) { input.jx = x / l; input.jy = y / l; } else if (!input.touch || keys.size === 0) { input.jx = 0; input.jy = 0; }
  }
  // The stick and keys say where to go on screen; the world is seen from a camera turned 45 degrees and tilted,
  // so undo that to get the direction on the ground (same strength, so a gentle push is still a walk).
  const m = Math.hypot(input.jx, input.jy);
  if (m > 0) { const a = groundAngle(input.jx, input.jy); input.mx = Math.cos(a) * m; input.my = Math.sin(a) * m; } else { input.mx = 0; input.my = 0; }
  input.aimActive = !input.touch && G.real - input.lastMouse < 2.5;
  for (const k in input.buf) if (input.buf[k] > 0) input.buf[k] = Math.max(0, input.buf[k] - dt);
}
export function clearInput() {
  for (const k in input.buf) input.buf[k] = 0;
  input.pause = false;
}
export function resetHeld() { input.attack = false; input.mx = 0; input.my = 0; input.jx = 0; input.jy = 0; stick = null; if (els.base) els.base.style.display = 'none'; keys.clear(); }
export const vibrate = (ms) => { try { if (G.meta && G.meta.settings.haptics && navigator.vibrate) navigator.vibrate(ms); } catch (_) { /* ignore */ } };
