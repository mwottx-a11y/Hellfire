// DOM user interface: HUD, touch-button state, and every panel (boons, shop talk, reliquary, armory, pause, death...).
import { lockLandscape } from './screen.js';
import { G, hooks } from './state.js';
import { clamp, fmtTime } from './util.js';
import { iconURL, portraitURL } from './icons.js';
import { BOONS, RUNES, PATRONS, RARITY, RARITY_COLOR, SLOT_NAME, SLOTS, fmt, calcVal, slotPatron } from './boons.js';
import { UPGRADES, WEAPONS, MEMENTOS, rank, nextCost, buyUpgrade, buyWeapon, saveMeta, penanceMods, savesPersist, wipeMeta, weaponLocked, maxRank, openRanks, upgradeShown, nextRankCircle } from './meta.js';
import { CIRCLES, BOSS_IDS, circlesOpen, realmId, residentCircle } from './circles.js';
import { BOSSES } from './bosses.js';
import { MEMORIES, REALM_NAMES, hasMemory, victoryLine } from './story.js';
import { oathsShown, oathDone, oathReady, oathProgress, claimOath, rewardText } from './oaths.js';
import { audio } from './audio.js';
import { resetHeld, clearInput } from './input.js';
import { editLayout } from './layout.js';
import { BIOMES, HUB_ROOMS } from './world.js';
import { WRATH_MAX, WRATHS, wrathPatron } from './wrath.js';
import { savedRun } from './runsave.js';

const $ = (id) => document.getElementById(id);
let el = {};
let panelKeys = null;       // keyboard handler for the open panel
let last = {};              // HUD cache so we only touch the DOM when something changes
const SLOT_ICON = { attack: 'attack', special: 'special', dash: 'dash', cast: 'cast', passive: 'passive', duo: 'duo' };
/** Icon for a boon: its slot glyph, or the patron's sigil for passive blessings. */
const boonIcon = (b) => (b.slot === 'passive' ? b.patron : SLOT_ICON[b.slot]);
const esc = (s) => String(s).replace(/[&<>]/g, (m) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' }[m]));

function open(html, opts = {}) {
  el.overlay.innerHTML = html;
  el.overlay.classList.remove('hidden');
  G.uiOpen = true; G.paused = true;
  resetHeld(); clearInput();
  if (!opts.quiet) audio.sfx('uiOpen');
  return el.overlay.firstElementChild;
}
function close(quiet) {
  el.overlay.classList.add('hidden');
  el.overlay.innerHTML = '';
  G.uiOpen = false; G.paused = false; panelKeys = null;
  resetHeld(); clearInput();
  if (!quiet) audio.sfx('uiClose');
}
/** Wire a click handler that also works for taps and plays a sound. */
function on(node, fn, snd = 'uiTap') {
  if (!node) return;
  node.addEventListener('click', (e) => { e.preventDefault(); e.stopPropagation(); if (snd) audio.sfx(snd); fn(e); });
}

/** One line describing a saved descent. */
const runLine = (s) => `${BIOMES[CIRCLES[s.circle].realms[s.biome]].name}, chamber ${s.room + 1} \u00b7 ${WEAPONS[s.weapon].name} \u00b7 ${Object.keys(s.boons).length} boons.`;
/** What the soulglass in hand can buy, or how far off the next rank is: the reason to go again. */
function spendHint() {
  const g = G.meta.glass, open = UPGRADES.map((u) => ({ u, c: nextCost(u.id) })).filter((x) => x.c !== null).sort((a, b) => a.c - b.c);
  if (!open.length) return '';
  const can = open.filter((x) => x.c <= g);
  if (can.length) {
    const best = can.slice(-3).reverse().map((x) => esc(x.u.name)).join(', ');
    return `<p class="note"><b style="color:var(--glass)">You can strengthen ${best}</b> at the Reliquary.</p>`;
  }
  const n = open[0];
  return `<p class="note">${n.c - g} more soulglass for <b>${esc(n.u.name)}</b>.</p><div class="nextbar"><i style="width:${Math.round(clamp(g / n.c, 0, 1) * 100)}%"></i></div>`;
}

function restart(node, cls = 'hidden') { node.classList.add(cls); void node.offsetWidth; node.classList.remove(cls); }

export const ui = {
  init() {
    el = {
      hud: $('hud'), controls: $('controls'), overlay: $('overlay'), hpFill: $('hp-fill'), hpGhost: $('hp-ghost'), hpText: $('hp-text'), hp: $('hp'),
      pips: $('pips'), chips: $('chips'), room: $('room-label'), boss: $('boss'), bossName: $('boss-name'), bossFill: $('boss-fill'), bossGhost: $('boss-ghost'),
      cinders: $('cur-cinders'), glass: $('cur-glass'), prompt: $('prompt'), keys: $('keys'), banner: $('banner'), bossintro: $('bossintro'), toast: $('toast'), title: $('title'),
      bAttack: $('btn-attack'), bDash: $('btn-dash'), bSpecial: $('btn-special'), bCast: $('btn-cast'), bWrath: $('btn-wrath'),
      wrathBar: $('wrath-bar'), wrathFill: $('wrath-fill'),
    };
    el.cinders.querySelector('img').src = iconURL('cinders', 20);
    el.glass.querySelector('img').src = iconURL('soulglass', 20);
    $('btn-pause').querySelector('img').src = iconURL('pause', 20);
    el.bDash.querySelector('img').src = iconURL('dash', 40, { glow: false });
    el.bSpecial.querySelector('img').src = iconURL('special', 40, { glow: false });
    el.bCast.querySelector('img').src = iconURL('cast', 40, { glow: false });
    if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) document.body.classList.add('touch');
    on(el.chips, () => { if (G.run && !G.uiOpen) ui.pause(); }, null);
    window.addEventListener('keydown', (e) => { if (panelKeys && !e.repeat) panelKeys(e); });
    hooks.onHud = () => ui.updateHud();
    hooks.onWrath = (W) => ui.wrathBanner(W);
    hooks.onWrathReady = () => {
      if (!(G.meta.stats.wraths > 0) && !G.meta.settings.wrathTip) {
        G.meta.settings.wrathTip = true; saveMeta();
        ui.toast('WRATH IS READY', document.body.classList.contains('touch') ? 'Tap the blazing button to unleash it' : 'Press R to unleash it', 3600);
      }
    };
  },

  showHud(v) { el.hud.classList.toggle('hidden', !v); el.controls.classList.toggle('hidden', !v); el.keys.classList.toggle('hidden', document.body.classList.contains('touch')); },

  // -------------------------------------------------------------------------------- HUD
  updateHud() {
    const p = G.player, run = G.run;
    if (!p) return;
    const max = p.stats.maxHp || 1;
    const hpK = clamp(p.hp / max, 0, 1);
    el.hpFill.style.transform = el.hpGhost.style.transform = `scaleX(${hpK})`;
    el.hpText.textContent = `${Math.max(0, Math.ceil(p.hp))} / ${max}`;
    el.hp.classList.toggle('low', hpK < 0.3 && !!run);
    // second wind pips
    const sw = run ? run.secondWind : rank('second');
    if (last.sw !== sw) { last.sw = sw; el.pips.innerHTML = Array(sw).fill(`<img alt="" src="${iconURL('secondwind', 18)}">`).join(''); }
    // currencies
    const c = run ? run.cinders : 0;
    if (last.c !== c) { if (last.c !== undefined && c > last.c) restart(el.cinders, 'bump'), el.cinders.classList.add('bump'); last.c = c; el.cinders.querySelector('span').textContent = c; }
    el.cinders.classList.toggle('hidden', !run);
    const g = G.meta.glass;
    if (last.g !== g) { if (last.g !== undefined && g > last.g) { el.glass.classList.remove('bump'); void el.glass.offsetWidth; el.glass.classList.add('bump'); } last.g = g; el.glass.querySelector('span').textContent = g; }
    // room label
    let label = '';
    if (G.mode === 'hub') label = G.hubRoom && G.hubRoom !== 'hearth' ? 'THE LAST HEARTH · ' + HUB_ROOMS[G.hubRoom].name.replace('The ', '').toUpperCase() : 'THE LAST HEARTH';
    else if (run) {
      const B = BIOMES[realmId(run)];
      label = (run.circle ? CIRCLES[run.circle].num + ' · ' : '') + `${B.name.replace('The ', '').toUpperCase()} · ${run.room + 1} / 7` + (run.penance ? ` · PENANCE ${run.penance}` : '');
    }
    if (last.label !== label) { last.label = label; el.room.textContent = label; }
    // boon chips
    const sig = run ? Object.keys(run.boons).map((id) => id + run.boons[id].lvl + run.boons[id].rarity).join(',') + '|' + run.runes.join(',') : '';
    if (last.sig !== sig) {
      last.sig = sig;
      let h = '';
      if (run) {
        const ids = Object.keys(run.boons).sort((a, b) => SLOTS.indexOf(BOONS[a].slot) - SLOTS.indexOf(BOONS[b].slot)).slice(0, 14);
        for (const id of ids) {
          const b = BOONS[id], P = PATRONS[b.patron];
          h += `<div class="chip" style="--c:${P.color}"><img alt="" src="${iconURL(boonIcon(b), 17, { color: P.color, glow: false })}">${run.boons[id].lvl > 1 ? `<b>${run.boons[id].lvl}</b>` : ''}</div>`;
        }
        for (const id of run.runes) h += `<div class="chip" style="--c:#cfd6e6"><img alt="" src="${iconURL('anvil', 17, { glow: false })}"></div>`;
      }
      el.chips.innerHTML = h;
    }
    // action buttons
    const weapon = run ? run.weapon : G.meta.weapon;
    const colA = (run && slotPatron('attack') && PATRONS[slotPatron('attack')].color) || '#ffb35a';
    const colS = (run && slotPatron('special') && PATRONS[slotPatron('special')].color) || '#ff7a2a';
    const colD = (run && slotPatron('dash') && PATRONS[slotPatron('dash')].color) || '#7fe7ff';
    const colC = (run && slotPatron('cast') && PATRONS[slotPatron('cast')].color) || '#ff5a8a';
    const bsig = weapon + colA + colS + colD + colC;
    if (last.bsig !== bsig) {
      last.bsig = bsig;
      el.bAttack.dataset.icon = '';
      el.bAttack.style.setProperty('--c', colA); el.bSpecial.style.setProperty('--c', colS); el.bDash.style.setProperty('--c', colD); el.bCast.style.setProperty('--c', colC);
      el.bSpecial.querySelector('img').src = iconURL('special', 40, { color: colS, glow: false });
      el.bDash.querySelector('img').src = iconURL('dash', 40, { color: colD, glow: false });
      el.bCast.querySelector('img').src = iconURL('cast', 40, { color: colC, glow: false });
    }
    const pipSig = p.stats.dashMax + ':' + p.dashCharges + ':' + p.stats.castMax + ':' + p.castCharges;
    if (last.pipSig !== pipSig) {
      last.pipSig = pipSig;
      const pips = (max, n) => (max > 1 ? Array.from({ length: max }, (_, i) => `<i class="${i < n ? 'on' : ''}"></i>`).join('') : '');
      el.bDash.querySelector('.pips').innerHTML = pips(p.stats.dashMax, p.dashCharges);
      el.bCast.querySelector('.pips').innerHTML = pips(p.stats.castMax, p.castCharges);
      el.bDash.classList.toggle('empty', p.dashCharges < 1);
      el.bCast.classList.toggle('empty', p.castCharges < 1);
    }
    // boss bar
    const boss = G.boss && !G.boss.dead ? G.boss : null;
    el.boss.classList.toggle('hidden', !boss);
    el.room.classList.toggle('hidden', !!boss);
    if (boss && last.bossName !== boss.name) { last.bossName = boss.name; el.bossName.textContent = boss.name.toUpperCase(); }
    if (!boss) last.bossName = null;
  },

  /** Cheap per-frame updates: cooldown sweeps, boss health, contextual prompt. */
  frame() {
    const p = G.player;
    if (!p) return;
    const hpSig = Math.ceil(p.hp) + '/' + p.stats.maxHp;
    if (last.hpSig !== hpSig) { last.hpSig = hpSig; ui.updateHud(); }
    const cd = clamp(p.specialCd / (p.stats.specialCd || 1), 0, 1);
    const cdR = Math.round(cd * 40) / 40;
    if (last.cd !== cdR) { if (last.cd > 0 && cdR === 0) { el.bSpecial.classList.remove('ready-flash'); void el.bSpecial.offsetWidth; el.bSpecial.classList.add('ready-flash'); } last.cd = cdR; el.bSpecial.style.setProperty('--cd', cdR); el.bSpecial.classList.toggle('empty', cdR > 0); }
    const castK = p.castCharges < p.stats.castMax && p.castCharges < 1 ? clamp(p.castRegen / (p.stats.castRegen || 3.4), 0, 1) : 0;
    const castR = Math.round(castK * 30) / 30;
    if (last.castR !== castR) { last.castR = castR; el.bCast.style.setProperty('--cd', castR); }
    const dashK = p.dashCharges < 1 ? clamp(1 - p.dashRegen / (p.stats.dashRegen || 0.72), 0, 1) : 0;
    const dashR = Math.round(dashK * 20) / 20;
    if (last.dashR !== dashR) { last.dashR = dashR; el.bDash.style.setProperty('--cd', dashR); }
    // wrath meter (button on touch, thin bar under the health bar everywhere)
    const run = G.run;
    const wk = run ? clamp((run.wrath || 0) / WRATH_MAX, 0, 1) : 0;
    const wR = Math.round(wk * 60) / 60;
    const wp = run ? wrathPatron() : 'none';
    if (last.wR !== wR) {
      last.wR = wR;
      el.bWrath.style.setProperty('--cd', wR);
      el.wrathFill.style.transform = `scaleX(${wR})`;
      const full = wR >= 1;
      el.bWrath.classList.toggle('full', full); el.wrathBar.classList.toggle('full', full);
    }
    if (last.wp !== wp) {
      last.wp = wp;
      const col = WRATHS[wp].color;
      el.bWrath.style.setProperty('--c', col); el.wrathBar.style.setProperty('--c', col);
      el.bWrath.querySelector('img').src = iconURL(wp === 'none' ? 'wrath' : wp, 36, { color: col, glow: false });
      el.wrathBar.querySelector('span').textContent = 'R · ' + WRATHS[wp].name.toUpperCase();
    }
    const wOn = !!run;
    if (last.wOn !== wOn) { last.wOn = wOn; el.wrathBar.classList.toggle('off', !wOn); el.bWrath.classList.toggle('off', !wOn); }
    const boss = G.boss && !G.boss.dead ? G.boss : null;
    if (boss) {
      const k = Math.round(clamp(boss.hp / boss.maxHp, 0, 1) * 500) / 500;
      if (last.bossK !== k) { last.bossK = k; el.bossFill.style.transform = el.bossGhost.style.transform = `scaleX(${k})`; }
    }
    // prompt + attack button mode
    const pr = p.prompt && !G.uiOpen ? p.prompt : null;
    const text = pr ? (pr.label || '') : '';
    if (last.prompt !== text) {
      last.prompt = text;
      el.prompt.classList.toggle('hidden', !text);
      if (text) el.prompt.innerHTML = `<em>${document.body.classList.contains('touch') ? 'TAP' : 'E'}</em>${esc(text)}`;
    }
    const atkIcon = pr ? 'interact' : (G.run ? G.run.weapon : G.meta.weapon);
    if (el.bAttack.dataset.icon !== atkIcon) {
      el.bAttack.dataset.icon = atkIcon;
      el.bAttack.querySelector('img').src = iconURL(atkIcon, 52, { glow: false, color: pr ? '#ffe9b0' : undefined });
    }
  },

  toast(title, sub = '', ms = 2600) {
    el.toast.querySelector('b').textContent = title;
    el.toast.querySelector('span').textContent = sub;
    el.toast.style.animationDuration = ms + 'ms';
    restart(el.toast);
    clearTimeout(ui._tt); ui._tt = setTimeout(() => el.toast.classList.add('hidden'), ms);
  },
  hideToast() { clearTimeout(ui._tt); el.toast.classList.add('hidden'); },
  banner(title, sub = '') {
    el.banner.querySelector('.b-title').textContent = title;
    el.banner.querySelector('.b-sub').textContent = sub;
    restart(el.banner);
    clearTimeout(ui._bt); ui._bt = setTimeout(() => el.banner.classList.add('hidden'), 3200);
  },
  wrathBanner(W) {
    const b = $('wrathban');
    b.style.setProperty('--c', W.color);
    b.querySelector('.wb-name').textContent = W.name.toUpperCase();
    b.querySelector('.wb-title').textContent = W.title;
    restart(b);
    clearTimeout(ui._wt); ui._wt = setTimeout(() => b.classList.add('hidden'), 1500);
  },
  bossIntro(def, ms = 2700) {
    el.bossintro.querySelector('.bi-name').textContent = def.name.toUpperCase();
    el.bossintro.querySelector('.bi-title').textContent = def.title;
    el.bossintro.querySelector('.bi-quote').textContent = '“' + def.quote + '”';
    el.bossintro.style.animationDuration = ms + 'ms';
    restart(el.bossintro);
    clearTimeout(ui._it); ui._it = setTimeout(() => el.bossintro.classList.add('hidden'), ms);
  },

  // -------------------------------------------------------------------------------- Boon / rune choice
  boonChoice(o) {
    const cards = o.choices.map((ch, i) => {
      const b = BOONS[ch.id], P = PATRONS[b.patron];
      const col = b.slot === 'duo' ? '#ffe9b0' : P.color;
      const rc = RARITY_COLOR[ch.rarity];
      let tag = `<span>${b.legend ? 'Legendary' : SLOT_NAME[b.slot]}</span><span class="rar">${b.slot === 'duo' ? 'Pact' : b.legend ? 'Unique' : RARITY[ch.rarity]}</span>`;
      const cur = G.run.boons[ch.id];
      if (ch.kind === 'upgrade') tag += `<span class="up">Lv ${cur.lvl} → ${ch.lvl}</span>`;
      else if (ch.kind === 'rarity') tag += `<span class="up">${RARITY[cur.rarity]} → ${RARITY[ch.rarity]}</span>`;
      else if (b.slot === 'duo') tag += `<span class="up">${PATRONS[b.patron].name} + ${PATRONS[b.patron2].name}</span>`;
      return `<button class="card${b.legend ? ' legend' : ''}" data-i="${i}" style="--c:${col};--rc:${b.legend ? '#ffd66a' : rc}">
        <div class="ic"><img alt="" src="${iconURL(boonIcon(b), 36, { color: col, glow: false })}"></div>
        <div class="tx"><div class="nm">${esc(b.name)}</div><div class="tags">${tag}</div><div class="ds">${fmt(ch.id, ch.rarity, ch.lvl)}</div></div>
        <span class="key">${i + 1}</span></button>`;
    }).join('');
    const head = o.patron
      ? `<img class="portrait" alt="" src="${portraitURL(o.patron, 148, 184)}">`
      : `<img class="hicon" alt="" src="${iconURL(o.icon || 'passive', 44)}">`;
    const root = open(`<div class="panel wide" style="--c:${o.color || '#ffd166'}">
      <div class="p-head">${head}<div class="grow"><h2>${esc(o.title)}</h2><div class="sub">${esc(o.sub || '')}</div>${o.quote ? `<div class="quote">“${esc(o.quote)}”</div>` : ''}</div></div>
      <div class="p-body"><div class="cards row">${cards}</div></div>
      ${o.rerolls > 0 && o.onReroll ? `<div class="p-foot"><button class="btn ghost small" id="reroll">Reroll · ${o.rerolls} left</button></div>` : ''}
    </div>`, { quiet: true });
    let done = false;
    const choose = (i) => {
      if (done || !o.choices[i]) return;
      done = true;
      const card = root.querySelectorAll('.card')[i];
      card.classList.add('picked');
      audio.sfx('uiSelect');
      setTimeout(() => { close(true); o.onPick(o.choices[i]); }, 240);
    };
    root.querySelectorAll('.card').forEach((c) => on(c, () => choose(+c.dataset.i), null));
    on(root.querySelector('#reroll'), () => { if (done) return; done = true; close(true); o.onReroll(); });
    panelKeys = (e) => { if (e.key >= '1' && e.key <= '3') choose(+e.key - 1); else if (e.key.toLowerCase() === 'r' && o.rerolls > 0 && o.onReroll && !done) { done = true; close(true); o.onReroll(); } };
  },

  runeChoice(ids, onPick) {
    const cards = ids.map((id, i) => {
      const r = RUNES[id];
      return `<button class="card" data-i="${i}" style="--c:#cfd6e6;--rc:#ffffff">
        <div class="ic"><img alt="" src="${iconURL(r.weapon || 'anvil', 36, { glow: false })}"></div>
        <div class="tx"><div class="nm">${esc(r.name)}</div><div class="tags"><span>${r.weapon ? WEAPONS[r.weapon].name : 'Any weapon'}</span></div><div class="ds">${esc(r.desc)}</div></div>
        <span class="key">${i + 1}</span></button>`;
    }).join('');
    const root = open(`<div class="panel wide" style="--c:#cfd6e6">
      <div class="p-head"><img class="hicon" alt="" src="${iconURL('anvil', 44)}"><div class="grow"><h2>Anvil Rune</h2><div class="sub">Reforge your weapon</div></div></div>
      <div class="p-body"><div class="cards row">${cards}</div></div></div>`, { quiet: true });
    let done = false;
    const choose = (i) => { if (done || !ids[i]) return; done = true; root.querySelectorAll('.card')[i].classList.add('picked'); setTimeout(() => { close(true); onPick(ids[i]); }, 240); };
    root.querySelectorAll('.card').forEach((c) => on(c, () => choose(+c.dataset.i), 'uiSelect'));
    panelKeys = (e) => { if (e.key >= '1' && e.key <= '3') choose(+e.key - 1); };
  },

  // -------------------------------------------------------------------------------- Dialogue
  talk(name, portrait, lines, onDone) {
    let i = 0;
    const render = () => {
      const root = open(`<div class="panel" style="--c:#ffd9a0">
        <div class="p-head"><img class="portrait" alt="" src="${portraitURL(portrait, 148, 184)}"><div class="grow"><h2>${esc(name)}</h2>${lines.length > 1 ? `<div class="sub">${i + 1} / ${lines.length}</div>` : ''}</div></div>
        <div class="p-body"><div class="talk">${esc(lines[i])}</div></div>
        <div class="p-foot"><button class="btn" id="next">${i < lines.length - 1 ? 'Go on' : 'Farewell'}</button></div></div>`, { quiet: i > 0 });
      audio.sfx('talk', { volume: 0.7 });
      const next = () => { i++; if (i >= lines.length) { close(); if (onDone) onDone(); } else render(); };
      on(root.querySelector('#next'), next);
      panelKeys = (e) => { if (['Enter', ' ', 'e', 'E', 'Escape'].includes(e.key)) { e.preventDefault(); next(); } };
    };
    render();
  },

  // -------------------------------------------------------------------------------- Hub panels
  reliquary() {
    const render = (quiet) => {
      const m = G.meta;
      const rows = UPGRADES.filter(upgradeShown).map((u) => {
        const r = rank(u.id), cost = nextCost(u.id), open = openRanks(u), max = maxRank(u), wait = nextRankCircle(u);
        // gold pips bought, dark pips buyable, dim pips waiting on a deeper Circle (shown only for the next one)
        const shown = Math.min(max, open + (wait >= 0 ? u.costs[wait].length : 0));
        const pips = Array.from({ length: shown }, (_, k) => `<i class="${k < r ? 'on' : k >= open ? 'lk' : ''}"></i>`).join('');
        const can = cost !== null && m.glass >= cost;
        const right = cost !== null ? `<button class="btn small ${can ? '' : 'ghost'}" data-up="${u.id}" ${can ? '' : 'disabled'}><span class="cost" style="color:${can ? '#2a1050' : ''}"><img alt="" src="${iconURL('soulglass', 18)}">${cost}</span></button>`
          : wait >= 0 ? `<div class="cost no" style="text-align:right;font-size:11px;line-height:1.2">OPENS WITH<br>CIRCLE ${CIRCLES[wait].num}</div>` : '<div class="cost no">MAX</div>';
        return `<div class="row"><img class="ic" alt="" src="${iconURL(u.icon, 40)}">
          <div class="tx"><div class="nm">${esc(u.name)}</div><div class="ds">${esc(u.desc)}</div><div class="rk">${pips}</div></div>
          ${right}
        </div>`;
      }).join('');
      const sealed = circlesOpen() < CIRCLES.length ? `<p class="note">Beat ${esc(BOSSES[CIRCLES[circlesOpen() - 1].bosses[2]].name)} to open Circle ${CIRCLES[circlesOpen()].num}: deeper ranks and new relics.</p>` : '';
      const scroll = el.overlay.querySelector('.p-body');
      const top = scroll ? scroll.scrollTop : 0;
      const root = open(`<div class="panel" style="--c:#b89cff">
        <div class="p-head"><img class="hicon" alt="" src="${iconURL('soulglass', 44)}"><div class="grow"><h2>The Reliquary</h2><div class="sub">Lasting power</div></div><div class="purse"><img alt="" src="${iconURL('soulglass', 24)}">${m.glass}</div></div>
        <div class="p-body scroll"><div class="rows">${rows}</div>${sealed}${savesPersist() ? '' : '<p class="note">Progress can’t be saved in this browser session.</p>'}</div>
        <div class="p-foot"><button class="btn ghost" id="x">Close</button></div></div>`, { quiet });
      root.querySelector('.p-body').scrollTop = top;
      root.querySelectorAll('[data-up]').forEach((b) => on(b, () => { if (buyUpgrade(b.dataset.up)) { audio.sfx('levelUp'); hooks.onMetaChange && hooks.onMetaChange(); render(true); } else audio.sfx('uiDeny'); }, null));
      on(root.querySelector('#x'), () => close());
      panelKeys = (e) => { if (e.key === 'Escape') close(); };
    };
    render();
  },

  armory() {
    const render = (quiet) => {
      const m = G.meta;
      const rows = Object.values(WEAPONS).map((w) => {
        const owned = m.weapons.includes(w.id), sel = m.weapon === w.id, can = m.glass >= w.cost, locked = !owned && weaponLocked(w.id);
        const btn = sel ? '<div class="cost" style="color:#8ff0a8">EQUIPPED</div>' : owned ? `<button class="btn small" data-eq="${w.id}">Equip</button>`
          : locked ? '<div class="cost no" style="text-align:right;font-size:11px;line-height:1.2">FREE THE<br>CHAINSMITH</div>'
          : `<button class="btn small ${can ? '' : 'ghost'}" data-buy="${w.id}" ${can ? '' : 'disabled'}><span class="cost" style="color:${can ? '#2a1050' : ''}"><img alt="" src="${iconURL('soulglass', 18)}">${w.cost}</span></button>`;
        return `<div class="row ${sel ? 'sel' : ''}"><img class="ic" alt="" src="${iconURL(owned ? w.icon : 'lock', 40)}">
          <div class="tx"><div class="nm">${esc(w.name)} <span style="font-weight:400;color:#a8998f;font-size:12px">· ${esc(w.sub)}</span></div><div class="ds">${esc(w.desc)}</div><div class="ds" style="color:#d8a070">${esc(w.special)}</div>${w.melee ? '<div class="ds" style="color:#9fc4d8">Braced: 28% less damage taken mid-swing.</div>' : ''}${locked ? '<div class="ds" style="color:#ff9a4a">Ilsa can forge this once she is free. She is held in the Cinder Vaults.</div>' : ''}</div>${btn}</div>`;
      }).join('');
      const root = open(`<div class="panel" style="--c:#ffb35a">
        <div class="p-head"><img class="hicon" alt="" src="${iconURL('swords', 44)}"><div class="grow"><h2>The Armory</h2><div class="sub">Choose your weapon</div></div><div class="purse"><img alt="" src="${iconURL('soulglass', 24)}">${m.glass}</div></div>
        <div class="p-body scroll"><div class="rows">${rows}</div></div>
        <div class="p-foot"><button class="btn ghost" id="x">Close</button></div></div>`, { quiet });
      root.querySelectorAll('[data-eq]').forEach((b) => on(b, () => { m.weapon = b.dataset.eq; saveMeta(); hooks.onMetaChange && hooks.onMetaChange(); render(true); }, 'uiSelect'));
      root.querySelectorAll('[data-buy]').forEach((b) => on(b, () => { if (buyWeapon(b.dataset.buy)) { audio.sfx('anvil'); hooks.onMetaChange && hooks.onMetaChange(); render(true); } else audio.sfx('uiDeny'); }, null));
      on(root.querySelector('#x'), () => close());
      panelKeys = (e) => { if (e.key === 'Escape') close(); };
    };
    render();
  },

  gate() {
    const render = (quiet) => {
      const m = G.meta, w = WEAPONS[m.weapon], sv = savedRun();
      const pm = penanceMods(m.penance || 0);
      const M = MEMENTOS[m.memento];
      const mrow = M ? `<div class="row" style="margin-top:7px"><img class="ic" alt="" src="${iconURL(M.icon, 40, { color: M.color })}"><div class="tx"><div class="nm">${esc(M.name)}</div><div class="ds">${esc(M.desc)}${m.mementos.length > 1 ? ' <i style="color:#a8998f">Change it at the Shrine.</i>' : ''}</div></div></div>` : '';
      const pen = (m.maxPenance || 0) > 0 ? `<div class="sec center">Penance</div>
        <div class="pen"><button class="btn small ghost" id="pm">−</button><b>${m.penance || 0}</b><button class="btn small ghost" id="pp">+</button></div>
        <p class="note">${m.penance ? `Foes have +${Math.round((pm.hp - 1) * 100)}% health and hit ${Math.round((pm.dmg - 1) * 100)}% harder. Soulglass +${Math.round((pm.glass - 1) * 100)}%.` : 'A harder descent for greater reward. Unlocked up to ' + m.maxPenance + '.'}</p>` : '';
      const nOpen = circlesOpen();
      let ci = Math.min(nOpen - 1, Math.max(0, m.gateCircle === undefined ? nOpen - 1 : m.gateCircle | 0));
      const C = CIRCLES[ci];
      // once a second Circle is open, the Gate asks which one to descend into
      const circles = nOpen > 1 ? `<div class="sec">Which Circle?</div><div class="rows">${CIRCLES.map((c, k) => {
        if (k >= nOpen) return `<div class="row" style="opacity:.5"><img class="ic" alt="" src="${iconURL('lock', 40)}"><div class="tx"><div class="nm">Circle ${c.num} · Sealed</div><div class="ds">Beat ${esc(BOSSES[CIRCLES[k - 1].bosses[2]].name)} to open it.</div></div></div>`;
        const won = m.stats.circleWins[k] || 0;
        return `<button class="row ${k === ci ? 'sel' : ''}" data-circle="${k}"><img class="ic" alt="" src="${iconURL('boss', 40, { color: c.color })}"><div class="tx"><div class="nm">Circle ${c.num} · ${esc(c.name)}</div><div class="ds">${esc(c.realms.map((r) => BIOMES[r].name.replace(/^The /, '')).join(' · '))}${won ? ` <i style="color:#a8998f">Won ${won}×</i>` : ''}</div></div></button>`;
      }).join('')}</div>` : '';
      const root = open(`<div class="panel" style="--c:${C.color}">
        <div class="p-head"><img class="hicon" alt="" src="${iconURL('boss', 44)}"><div class="grow"><h2>The Gate Below</h2><div class="sub">${nOpen > 1 ? `Circle ${C.num} · ${esc(C.name)}` : 'Three realms. One flame.'}</div></div></div>
        <div class="p-body scroll">
          ${circles}
          <div class="row sel"><img class="ic" alt="" src="${iconURL(w.icon, 40)}"><div class="tx"><div class="nm">${esc(w.name)}</div><div class="ds">${esc(w.desc)}</div></div></div>
          ${mrow}
          ${pen}
          <div class="stats" style="margin-top:12px"><div>Descents <b>${m.runs}</b></div><div>Victories <b>${m.wins}</b></div><div>Foes slain <b>${m.stats.kills}</b></div><div>Best time <b>${m.bestTime ? fmtTime(m.bestTime) : '—'}</b></div></div>
        </div>
        ${sv ? `<p class="note">${esc(runLine(sv))} Descending anew lets it go out.</p>` : ''}
        <div class="p-foot"><button class="btn ghost" id="x">Not yet</button>${sv ? '<button class="btn" id="cont">Continue</button>' : ''}<button class="btn${sv ? ' ghost' : ''}" id="go">Descend${sv ? ' anew' : ''}</button></div></div>`, { quiet });
      on(root.querySelector('#x'), () => close());
      on(root.querySelector('#cont'), () => { close(true); hooks.resumeRun(); }, 'boonGet');
      on(root.querySelector('#go'), () => { close(true); hooks.startRun(ci); }, 'boonGet');
      root.querySelectorAll('[data-circle]').forEach((b) => on(b, () => { m.gateCircle = +b.dataset.circle; saveMeta(); residentCircle(m.gateCircle, false); render(true); }, 'uiSelect'));
      on(root.querySelector('#pm'), () => { m.penance = Math.max(0, (m.penance || 0) - 1); saveMeta(); render(true); });
      on(root.querySelector('#pp'), () => { m.penance = Math.min(m.maxPenance || 0, (m.penance || 0) + 1); saveMeta(); render(true); });
      panelKeys = (e) => { if (e.key === 'Escape') close(); else if (e.key === 'Enter' || e.key.toLowerCase() === 'e') { close(true); audio.sfx('boonGet'); if (sv) hooks.resumeRun(); else hooks.startRun(ci); } };
    };
    render();
  },

  // -------------------------------------------------------------------------------- Story
  /** A full-width narrative card. o: { kicker, title, lines, portrait, color, button, onDone, cls } */
  storyCard(o) {
    const lines = o.lines.map((l, i) => `<p style="animation-delay:${0.35 + i * 0.9}s">${esc(l)}</p>`).join('');
    const root = open(`<div class="panel story ${o.cls || ''}" style="--c:${o.color || '#ffe9b0'}">
      ${o.portrait ? `<img class="st-portrait" alt="" src="${portraitURL(o.portrait, 148, 184)}">` : ''}
      <div class="st-kicker">${esc(o.kicker || '')}</div><h2 class="st-title">${esc(o.title)}</h2><div class="st-line"></div>
      <div class="st-body">${lines}</div>
      <div class="p-foot"><button class="btn" id="next" style="animation-delay:${0.5 + o.lines.length * 0.9}s">${esc(o.button || 'Continue')}</button></div></div>`, { quiet: true });
    let done = false;
    const go = () => { if (done) return; done = true; close(); if (o.onDone) o.onDone(); };
    // a tap anywhere first reveals every line, then the button closes
    root.addEventListener('click', () => root.classList.add('all'));
    on(root.querySelector('#next'), go);
    panelKeys = (e) => { if (['Enter', ' ', 'e', 'E', 'Escape'].includes(e.key)) { e.preventDefault(); if (!root.classList.contains('all')) root.classList.add('all'); else go(); } };
  },
  memory(mem, n, total, done) {
    ui.storyCard({ kicker: `Ember of Memory · ${n} of ${total}`, title: mem.title, lines: mem.lines, portrait: mem.portrait, color: '#ffe9b0', cls: 'memory', button: 'Remember', onDone: done });
  },

  // -------------------------------------------------------------------------------- Chronicle (Ondine's lectern)
  chronicle() {
    const m = G.meta, st = m.stats, s = m.story;
    const fresh = s.newMem || 0;
    s.newMem = 0; saveMeta();
    const nOpen = circlesOpen();
    const realms = REALM_NAMES.map((_, r) => r).filter((r) => Math.floor(r / 3) < nOpen).map((r) => {
      const rows = MEMORIES.filter((x) => x.realm === r).map((x, k) => {
        const got = hasMemory(x.id);
        const isNew = got && s.mem.indexOf(x.id) >= s.mem.length - fresh;
        const hint = x.boss ? 'Its Guardian holds this one.' : `Waits somewhere in ${REALM_NAMES[r]}.`;
        return got ? `<button class="row mem" data-mem="${x.id}"><img class="ic" alt="" src="${iconURL('memory', 40)}"><div class="tx"><div class="nm">${esc(x.title)}${isNew ? ' <span class="new">NEW</span>' : ''}</div><div class="ds">${esc(x.lines[0])}</div></div></button>`
          : `<div class="row" style="opacity:.55"><img class="ic" alt="" src="${iconURL('lock', 40)}"><div class="tx"><div class="nm">Unremembered</div><div class="ds">${esc(hint)}</div></div></div>`;
      }).join('');
      return `<div class="sec">${r % 3 === 0 && nOpen > 1 ? `Circle ${CIRCLES[r / 3].num} · ` : ''}${esc(REALM_NAMES[r].replace(/^the /, ''))}</div><div class="rows">${rows}</div>`;
    }).join('') + (nOpen < CIRCLES.length ? `<p class="note">Deeper Circles hold more embers. ${CIRCLES.length - nOpen === 1 ? 'One Circle is' : 'Two Circles are'} still sealed.</p>` : '');
    const bk = (id) => st.bossKills[id] || 0;
    const records = `<div class="sec">Records</div><div class="stats">
      <div>Descents <b>${m.runs}</b></div><div>Victories <b>${m.wins}</b></div>
      <div>Foes slain <b>${st.kills}</b></div><div>Wraths <b>${st.wraths}</b></div>
      <div>Flawless chambers <b>${st.flawless}</b></div><div>Best time <b>${m.bestTime ? fmtTime(m.bestTime) : '—'}</b></div>
      ${BOSS_IDS.filter((id, k) => k < 3 || st.bossMeets[id]).map((id) => `<div>${esc(BOSSES[id].name)} felled <b>${bk(id)}</b></div>`).join('')}
      <div>Highest Penance <b>${m.maxPenance ? m.maxPenance - 1 : 0}</b></div></div>`;
    const root = open(`<div class="panel" style="--c:#7ff0e8">
      <div class="p-head"><img class="hicon" alt="" src="${iconURL('book', 44)}"><div class="grow"><h2>The Chronicle</h2><div class="sub">${s.mem.length} of ${MEMORIES.filter((x) => Math.floor(x.realm / 3) < nOpen).length} embers remembered</div></div></div>
      <div class="p-body scroll">${realms}${records}</div>
      <div class="p-foot"><button class="btn ghost" id="x">Close</button></div></div>`);
    root.querySelectorAll('[data-mem]').forEach((b) => on(b, () => {
      const x = MEMORIES.find((q) => q.id === b.dataset.mem);
      close(true);
      ui.storyCard({ kicker: 'Ember of Memory', title: x.title, lines: x.lines, portrait: x.portrait, color: '#ffe9b0', cls: 'memory', button: 'Back', onDone: () => ui.chronicle() });
      el.overlay.firstElementChild.classList.add('all');
    }, 'uiSelect'));
    on(root.querySelector('#x'), () => close());
    panelKeys = (e) => { if (e.key === 'Escape') close(); };
  },

  // -------------------------------------------------------------------------------- Oathstone
  oaths() {
    const render = (quiet) => {
      const m = G.meta;
      const list = oathsShown().sort((a, b) => (oathReady(b) - oathReady(a)) || (oathDone(a) - oathDone(b)));
      const rows = list.map((o) => {
        const done = oathDone(o), ready = oathReady(o), p = oathProgress(o);
        const bar = `<div class="ob"><i style="width:${Math.round((p / o.goal) * 100)}%"></i><span>${p} / ${o.goal}</span></div>`;
        const right = done ? '<div class="cost" style="color:#8ff0a8">KEPT</div>' : ready ? `<button class="btn small" data-claim="${o.id}">Claim</button>` : '';
        const icColor = o.icon in { fire: 1, storm: 1, frost: 1, shadow: 1, blood: 1 } ? undefined : '#e8c27a';
        return `<div class="row ${ready ? 'sel' : ''}" style="${done ? 'opacity:.55' : ''}"><img class="ic" alt="" src="${iconURL(o.icon, 40, { color: icColor })}">
          <div class="tx"><div class="nm">${esc(o.name)}</div><div class="ds">${esc(o.desc)} <span style="color:#b89cff">→ ${esc(rewardText(o))}</span></div>${done ? '' : bar}</div>${right}</div>`;
      }).join('');
      const kept = oathsShown().filter(oathDone).length;
      const root = open(`<div class="panel" style="--c:#e8c27a">
        <div class="p-head"><img class="hicon" alt="" src="${iconURL('oath', 44)}"><div class="grow"><h2>The Oathstone</h2><div class="sub">${kept} of ${oathsShown().length} oaths kept</div></div><div class="purse"><img alt="" src="${iconURL('soulglass', 24)}">${m.glass}</div></div>
        <div class="p-body scroll"><div class="rows">${rows}</div></div>
        <div class="p-foot"><button class="btn ghost" id="x">Close</button></div></div>`, { quiet });
      root.querySelectorAll('[data-claim]').forEach((b) => on(b, () => {
        const r = claimOath(b.dataset.claim);
        if (!r) { audio.sfx('uiDeny'); return; }
        audio.sfx('oath');
        if (r.glass) audio.sfx('soulglass');
        ui.toast('Oath kept', r.memento ? 'Memento: ' + MEMENTOS[r.memento].name + '. Carry it from the Shrine.' : '+' + r.glass + ' soulglass', 3400);
        hooks.onMetaChange && hooks.onMetaChange();
        ui.updateHud();
        render(true);
      }, null));
      on(root.querySelector('#x'), () => close());
      panelKeys = (e) => { if (e.key === 'Escape') close(); };
    };
    render();
  },

  // -------------------------------------------------------------------------------- Shrine of mementos
  shrine() {
    const render = (quiet) => {
      const m = G.meta;
      m.story.mementoSeen = m.mementos.length; saveMeta();
      const rows = Object.values(MEMENTOS).map((M) => {
        const own = m.mementos.includes(M.id), sel = m.memento === M.id;
        const right = sel ? '<div class="cost" style="color:#8ff0a8">CARRIED</div>' : own ? `<button class="btn small" data-mo="${M.id}">Carry</button>` : '';
        return own ? `<div class="row ${sel ? 'sel' : ''}"><img class="ic" alt="" src="${iconURL(M.icon, 40, { color: M.color })}"><div class="tx"><div class="nm">${esc(M.name)}</div><div class="ds">${esc(M.desc)}</div></div>${right}</div>`
          : `<div class="row" style="opacity:.5"><img class="ic" alt="" src="${iconURL('lock', 40)}"><div class="tx"><div class="nm">Unknown memento</div><div class="ds">${esc(M.from)}</div></div></div>`;
      }).join('');
      const root = open(`<div class="panel" style="--c:#ffb35a">
        <div class="p-head"><img class="hicon" alt="" src="${iconURL('memento', 44)}"><div class="grow"><h2>Shrine of Mementos</h2><div class="sub">Carry one keepsake below</div></div></div>
        <div class="p-body scroll"><div class="rows">${rows}</div></div>
        <div class="p-foot"><button class="btn ghost" id="x">Close</button></div></div>`, { quiet });
      root.querySelectorAll('[data-mo]').forEach((b) => on(b, () => { m.memento = b.dataset.mo; saveMeta(); hooks.onMetaChange && hooks.onMetaChange(); render(true); }, 'uiSelect'));
      on(root.querySelector('#x'), () => close());
      panelKeys = (e) => { if (e.key === 'Escape') close(); };
    };
    render();
  },

  // -------------------------------------------------------------------------------- Pause
  pause() {
    if (G.uiOpen || el.title && !el.title.classList.contains('out')) return;
    const run = G.run, m = G.meta;
    let build = '';
    if (run) {
      const ids = Object.keys(run.boons).sort((a, b) => SLOTS.indexOf(BOONS[a].slot) - SLOTS.indexOf(BOONS[b].slot));
      const rows = ids.map((id) => {
        const b = BOONS[id], cur = run.boons[id], P = PATRONS[b.patron];
        return `<div class="row"><img class="ic" alt="" src="${iconURL(boonIcon(b), 40, { color: P.color })}"><div class="tx"><div class="nm" style="color:${RARITY_COLOR[cur.rarity]}">${esc(b.name)}${cur.lvl > 1 ? ' · Lv ' + cur.lvl : ''}</div><div class="ds">${fmt(id, cur.rarity, cur.lvl)}</div></div></div>`;
      }).join('') + run.runes.map((id) => `<div class="row"><img class="ic" alt="" src="${iconURL('anvil', 40)}"><div class="tx"><div class="nm">${esc(RUNES[id].name)}</div><div class="ds">${esc(RUNES[id].desc)}</div></div></div>`).join('');
      build = `<div class="sec">Your build · ${esc(WEAPONS[run.weapon].name)}</div><div class="rows">${rows || '<p class="note">No boons yet. The Exiled Flames are waiting below.</p>'}</div>
        <div class="stats" style="margin-top:10px"><div>Time <b>${fmtTime(run.time)}</b></div><div>Slain <b>${run.kills}</b></div><div>Rerolls <b>${run.rerolls}</b></div><div>Second Wind <b>${run.secondWind}</b></div></div>`;
    }
    const root = open(`<div class="panel" style="--c:#ffe9b0">
      <div class="p-head"><img class="hicon" alt="" src="${iconURL('pause', 44)}"><div class="grow"><h2>Paused</h2>${run ? '<div class="sub">Your descent is kept at every chamber door. You can close the game and come back.</div>' : ''}</div></div>
      <div class="p-body scroll">
        ${build}
        <div class="sec">Settings</div>
        <div class="slider"><label>Music</label><input id="s-music" type="range" min="0" max="100" value="${Math.round(m.settings.music * 100)}"></div>
        <div class="slider"><label>Sound</label><input id="s-sfx" type="range" min="0" max="100" value="${Math.round(m.settings.sfx * 100)}"></div>
        <div class="slider"><label>Haptics</label><button class="btn small ghost" id="s-hap">${m.settings.haptics ? 'On' : 'Off'}</button><label style="margin-left:14px">Quality</label><button class="btn small ghost" id="s-q">${m.settings.quality}</button></div>
        <div class="slider"><label>Gore</label><button class="btn small ghost" id="s-gore">${m.settings.gore || 'full'}</button></div>
        <div class="slider touch-only"><label>Controls</label><button class="btn small ghost" id="s-layout">Move &amp; resize buttons</button></div>
        ${!run ? '<div class="p-foot" style="padding-bottom:0"><button class="btn small danger" id="wipe">Erase all progress</button></div>' : ''}
      </div>
      <div class="p-foot">${run ? '<button class="btn danger" id="quit">Abandon</button>' : ''}<button class="btn" id="x">Resume</button></div></div>`);
    on(root.querySelector('#x'), () => close());
    const mus = root.querySelector('#s-music'), sfx = root.querySelector('#s-sfx');
    mus.addEventListener('input', () => { m.settings.music = mus.value / 100; audio.setMusicVolume(m.settings.music); });
    sfx.addEventListener('input', () => { m.settings.sfx = sfx.value / 100; audio.setSfxVolume(m.settings.sfx); });
    mus.addEventListener('change', saveMeta); sfx.addEventListener('change', () => { saveMeta(); audio.sfx('coin'); });
    on(root.querySelector('#s-hap'), (e) => { m.settings.haptics = !m.settings.haptics; e.currentTarget.textContent = m.settings.haptics ? 'On' : 'Off'; saveMeta(); });
    on(root.querySelector('#s-q'), (e) => { const o = ['auto', 'high', 'low']; m.settings.quality = o[(o.indexOf(m.settings.quality) + 1) % 3]; e.currentTarget.textContent = m.settings.quality; saveMeta(); hooks.onQuality && hooks.onQuality(); });
    on(root.querySelector('#s-gore'), (e) => { const o = ['full', 'mild', 'off']; m.settings.gore = o[(o.indexOf(m.settings.gore || 'full') + 1) % 3]; e.currentTarget.textContent = m.settings.gore; saveMeta(); });
    on(root.querySelector('#s-layout'), () => {
      close(true);
      G.uiOpen = true; G.paused = true;       // the game stays frozen underneath while the buttons are arranged
      editLayout(() => { G.uiOpen = false; G.paused = false; ui.pause(); });
    });
    let armed = false;
    on(root.querySelector('#quit'), (e) => { if (!armed) { armed = true; e.currentTarget.textContent = 'Sure?'; return; } close(true); hooks.abandonRun(); });
    let armed2 = false;
    on(root.querySelector('#wipe'), (e) => { if (!armed2) { armed2 = true; e.currentTarget.textContent = 'Tap again to erase'; return; } wipeMeta(); saveMeta(); close(true); hooks.enterHub('wipe'); });
    panelKeys = (e) => { if (e.key === 'Escape' || e.key.toLowerCase() === 'p') close(); };
  },

  // -------------------------------------------------------------------------------- End screens
  death(s) {
    const lines = ['The dark is patient. So is the pyre.', 'Every candle gutters. Yours relights.', 'Falling is how the deep gets mapped.', 'Ash remembers the shape of the flame.'];
    const root = open(`<div class="panel" style="--c:#ff6a6a">
      <div class="p-body">
        <div class="big dead">EXTINGUISHED</div>
        <p class="lead">${lines[(Math.random() * lines.length) | 0]}</p>
        <div class="stats"><div>Reached <b>${esc(s.realm.replace('The ', ''))} ${s.room}</b></div><div>Time <b>${fmtTime(s.time)}</b></div><div>Foes slain <b>${s.kills}</b></div><div>Boons <b>${s.boons}</b></div><div>Damage dealt <b>${s.dmg}</b></div><div>Weapon <b>${esc(s.weapon)}</b></div></div>
        <div class="glassgain"><img alt="" src="${iconURL('soulglass', 26)}">+${s.glass} soulglass carried home</div>
        ${spendHint()}
      </div>
      <div class="p-foot"><button class="btn ghost" id="again">Descend again</button><button class="btn" id="x">Return to the Hearth</button></div></div>`, { quiet: true });
    const go = () => { close(true); hooks.abandonRun(); };
    on(root.querySelector('#x'), go);
    on(root.querySelector('#again'), () => { close(true); hooks.startRun(s.circle || 0); }, 'boonGet');
    panelKeys = (e) => { if (e.key === 'Enter' || e.key === ' ' || e.key.toLowerCase() === 'e') go(); };
  },
  victory(s) {
    const root = open(`<div class="panel" style="--c:#ffe9b0">
      <div class="p-body">
        <div class="big win">${['THE KING FALLS', 'THE HOUR STRIKES', 'THE FLAME RETURNS'][s.circle || 0]}</div>
        <p class="lead">${esc(victoryLine(s.circle || 0))}</p>
        ${s.opened ? `<p class="lead" style="color:${CIRCLES[s.opened].color}">Circle ${CIRCLES[s.opened].num}, ${esc(CIRCLES[s.opened].name)}, is open at the Gate. The Reliquary has deeper ranks to buy.</p>` : ''}
        <div class="stats"><div>Time <b>${fmtTime(s.time)}</b></div><div>Foes slain <b>${s.kills}</b></div><div>Boons <b>${s.boons}</b></div><div>Damage dealt <b>${s.dmg}</b></div><div>Weapon <b>${esc(s.weapon)}</b></div><div>Penance <b>${s.penance}</b></div></div>
        <div class="glassgain"><img alt="" src="${iconURL('soulglass', 26)}">+${s.glass} soulglass</div>
        <p class="note">Penance ${Math.min(10, s.penance + 1)} is now open at the Gate: a harder descent, richer in soulglass.</p>
      </div>
      <div class="p-foot"><button class="btn ghost" id="again">Descend again</button><button class="btn" id="x">Return to the Hearth</button></div></div>`, { quiet: true });
    const go = () => { close(true); hooks.abandonRun(); };
    on(root.querySelector('#x'), go);
    on(root.querySelector('#again'), () => { close(true); hooks.startRun(s.circle || 0); }, 'boonGet');
    panelKeys = (e) => { if (e.key === 'Enter') go(); };
  },

  // -------------------------------------------------------------------------------- Title
  /** `unlock` runs inside the tap itself (audio needs that); `onBegin` runs once `ready` has settled too. */
  title(onBegin, unlock, ready) {
    const btn = $('btn-begin'), s = savedRun();
    if (!document.body.classList.contains('touch')) btn.textContent = 'Click to begin';
    if (s) {
      // a descent was cut short: offer it first, with the Hearth as the second choice
      btn.textContent = 'Continue the descent';
      const h = document.createElement('button');
      h.id = 'btn-hearth'; h.textContent = 'To the Hearth';
      btn.after(h);
      $('title-note').textContent = runLine(s);
    }
    let done = false, loaded = !ready;
    if (ready) ready.then(() => { loaded = true; });
    const go = (e, hearth) => {
      if (done) return; done = true;
      if (e) { e.preventDefault(); e.stopPropagation(); }
      if (unlock) unlock();
      lockLandscape();
      const fin = () => {
        el.title.classList.add('out');
        setTimeout(() => el.title.classList.add('hidden'), 700);
        onBegin(!!s && !hearth);
      };
      if (loaded) return fin();
      btn.textContent = 'Kindling\u2026';
      Promise.race([ready, new Promise((r) => setTimeout(r, 6000))]).then(fin);
    };
    btn.addEventListener('click', (e) => go(e));
    if (s) $('btn-hearth').addEventListener('click', (e) => go(e, true));
    else el.title.addEventListener('click', (e) => go(e));
    window.addEventListener('keydown', (e) => { if (!done && (e.key === 'Enter' || e.key === ' ')) go(e); });
  },
  isOpen: () => G.uiOpen,
  close,
};
