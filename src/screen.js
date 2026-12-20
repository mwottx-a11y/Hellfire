// The game always plays in landscape. On a touch device whose window is portrait (the phone held upright, or turned
// with the rotation lock on), the whole page is drawn a quarter-turn clockwise, so it reads in landscape once the phone
// is turned anticlockwise (top to the left). Everything that asks how big the screen is asks `stage`, and pointer
// positions go through toStage(). Installed as an app, the manifest and orientation.lock() keep the system in
// landscape where the platform allows it (Android); elsewhere the turned page does the job.
export const stage = { w: 0, h: 0, rot: false };

const coarse = () => !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);

/** Re-read the window size. Cheap; call it at the top of any resize handler. */
export function updateStage() {
  const W = Math.max(1, window.innerWidth), H = Math.max(1, window.innerHeight);
  stage.rot = coarse() && H > W;
  stage.w = stage.rot ? H : W; stage.h = stage.rot ? W : H;
  const html = document.documentElement;
  html.classList.toggle('rot', stage.rot);
  html.style.setProperty('--sw', stage.w + 'px');
  html.style.setProperty('--sh', stage.h + 'px');
  if (document.body) document.body.classList.toggle('short', stage.h <= 520);
  return stage;
}

/** A pointer position (clientX, clientY) in stage pixels. */
export function toStage(x, y) {
  return stage.rot ? { x: y, y: window.innerWidth - x } : { x, y };
}

/** An element's bounding box in stage pixels. */
export function stageRect(el) {
  const r = el.getBoundingClientRect();
  if (!stage.rot) return r;
  const left = r.top, top = window.innerWidth - r.right, width = r.height, height = r.width;
  return { left, top, width, height, right: left + width, bottom: top + height, x: left, y: top };
}

/** Ask the system to hold landscape (works in an installed app on Android, and in fullscreen there). */
export function lockLandscape() {
  const o = window.screen && window.screen.orientation;
  if (!o || !o.lock) return;
  o.lock('landscape').catch(() => {
    // Chrome on Android allows the lock only in fullscreen: go fullscreen on this tap, then lock
    const el = document.documentElement;
    if (!coarse() || document.fullscreenElement || !el.requestFullscreen) return;
    el.requestFullscreen({ navigationUI: 'hide' }).then(() => o.lock('landscape')).catch(() => {});
  });
}

/** Touch scrolling and range sliders inside the turned page: browsers disagree on how to drag a turned scroller or
 *  slider, so while turned the game does both itself, in stage coordinates. */
export function initStage() {
  updateStage();
  window.addEventListener('resize', updateStage);
  window.addEventListener('orientationchange', () => setTimeout(updateStage, 150));
  let scroller = null, last = null;
  document.addEventListener('touchstart', (e) => {
    if (!stage.rot) return;
    const t = e.touches[0], el = e.target.closest && e.target.closest('.scroll, .p-body');
    scroller = el || null;
    last = t ? toStage(t.clientX, t.clientY) : null;
  }, { passive: true });
  document.addEventListener('touchmove', (e) => {
    if (!stage.rot || !scroller || !last) return;
    const t = e.touches[0];
    if (!t) return;
    const p = toStage(t.clientX, t.clientY);
    scroller.scrollTop -= p.y - last.y;
    last = p;
    e.preventDefault();
  }, { passive: false, capture: true });
  document.addEventListener('touchend', () => { scroller = null; last = null; });

  let slider = null;
  const setFrom = (el, e) => {
    const r = stageRect(el), p = toStage(e.clientX, e.clientY);
    const min = +el.min || 0, max = el.max === '' ? 100 : +el.max, step = +el.step || 1;
    const f = Math.max(0, Math.min(1, (p.x - r.left) / Math.max(1, r.width)));
    const v = Math.round((min + f * (max - min)) / step) * step;
    if (+el.value !== v) { el.value = v; el.dispatchEvent(new Event('input', { bubbles: true })); }
  };
  document.addEventListener('pointerdown', (e) => {
    if (!stage.rot || !e.target.matches || !e.target.matches('input[type=range]')) return;
    slider = e.target; e.preventDefault();
    try { slider.setPointerCapture(e.pointerId); } catch (_) { /* ignore */ }
    setFrom(slider, e);
  }, true);
  document.addEventListener('pointermove', (e) => { if (slider) { e.preventDefault(); setFrom(slider, e); } }, true);
  const end = () => { if (slider) { slider.dispatchEvent(new Event('change', { bubbles: true })); slider = null; } };
  document.addEventListener('pointerup', end, true);
  document.addEventListener('pointercancel', end, true);
  document.addEventListener('touchstart', (e) => { if (stage.rot && e.target.matches && e.target.matches('input[type=range]')) e.preventDefault(); }, { passive: false });
}
