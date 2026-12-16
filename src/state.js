// Single shared mutable game state. Every module imports G and reads/writes it.
export const T = 48; // tile size in world units

export const G = {
  time: 0,          // world time (affected by slow-mo / pause)
  real: 0,          // wall-clock time since boot
  dt: 0,
  timeScale: 1,
  slowmo: 0,        // seconds of slow motion remaining
  hitstop: 0,       // seconds of frozen simulation remaining
  mode: 'title',    // 'title' | 'hub' | 'run'
  paused: false,
  uiOpen: false,    // a blocking DOM panel is open (boon select, shop, ...)
  view: { w: 0, h: 0, dpr: 1, zoom: 1 },
  cam: { x: 0, y: 0, shake: 0, sx: 0, sy: 0, zoomMul: 1, zoomTarget: 1 },
  room: null,
  player: null,
  enemies: [],
  projectiles: [],
  pickups: [],
  telegraphs: [],
  zones: [],        // lingering ground effects (flame trails, pools)
  interactables: [],
  run: null,
  meta: null,
  boss: null,
  flash: 0, flashColor: '#ffffff',
  debug: { god: false, bot: false },
};

// Late-bound hooks so modules don't need circular imports.
export const hooks = {};
