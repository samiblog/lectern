// 객체 창을 나란히 놓기 (S12): 하나 · 좌우 둘 · 위아래 둘 · 넷. 창은 탭 줄에 그대로 다 있고, 여기는 그 가운데 보이는 것과 그 자리만 정한다.
// 자리의 계산(seat · fillSeats)은 data.js. 자리가 좁으면(나란히 볼 때 등) 정해 둔 모양은 두고 지금 창 하나만 보인다.

import { html, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { showMenu } from '/static/js/ui.js';
import { screenRect } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { stateOf } from './engine.js';
import { TILES, seat, fillSeats } from './data.js';
import { part, save } from './frame.js';

const box = () => /** @type {HTMLElement} */ (part('.st-windows'));
const MIN_W = 280;   // 창 하나의 가장 좁은 폭과 높이 — 이보다 좁아지면 나누지 않는다
const MIN_H = 150;
let show = (/** @type {boolean} */ _draw) => {};

/** 지금 보이는 모양 — '' 는 하나 */
export function shapeNow(tab = S.tab) {
  const st = tab ? stateOf(tab) : null;
  const shape = st?.layout.tiles || '';
  if (!shape || !st?.wins.length) return '';
  return (shape !== 'rows' && box().clientWidth < MIN_W * 2) || (shape !== 'cols' && box().clientHeight < MIN_H * 2) ? '' : shape;
}

/** 지금 보이는 창들 */
export function shownWins(tab = S.tab) {
  const st = stateOf(tab);
  return shapeNow(tab) ? st.view.filter(Boolean) : st.active ? [st.active] : [];
}

/** 창을 앞으로 — 보이는 창이면 그 자리, 아니면 빈 자리, 없으면 지금 창의 자리에. side: 지금 창은 두고 옆자리에 */
export function takeSeat(st, w, side = false) {
  if (st.layout.tiles) st.view = seat(st.view, TILES[st.layout.tiles], w, st.active, side);
}

/** 닫힌 창의 자리를 안 보이던 창으로 채운다. i: 닫힌 창이 있던 순번 → 그 자리에 온 창 */
export function leaveSeat(st, w, i) {
  const at = st.view.indexOf(w);
  const near = st.wins[Math.min(i, st.wins.length - 1)] || null;
  if (!st.layout.tiles) { st.view = st.view.filter((x) => x !== w); return near; }
  st.view = fillSeats(st.view.map((x) => (x === w ? null : x)), TILES[st.layout.tiles], st.wins, st.active, i);
  return st.view[at] || st.view.find(Boolean) || near;
}

/** 나누기 — '' 는 하나로. 앞서 나눴던 자리를 기억해 다시 나누면 그대로 */
export function setTiles(shape, tab = S.tab) {
  if (!tab) return;
  const st = stateOf(tab);
  if (st.layout.tiles) st.layout.lastTiles = st.layout.tiles;
  st.layout.tiles = shape;
  if (shape) st.view = fillSeats(st.view, TILES[shape], st.wins, st.active, st.wins.indexOf(st.active) + 1);
  if (tab === S.tab) show(true);
  save(tab);
}

/** Ctrl+\ — 하나 ↔ 앞서 나눴던 모양 */
export function flipTiles() {
  if (!S.tab) return;
  const l = stateOf(S.tab).layout;
  setTiles(l.tiles ? '' : l.lastTiles || 'cols');
}

/** 창마다의 자리와 지금 창의 표시 */
export function placeWins(tab = S.tab) {
  const el = box();
  const st = tab ? stateOf(tab) : null;
  const shape = tab ? shapeNow(tab) : '';
  const seen = tab ? shownWins(tab) : [];
  for (const shapeName of Object.keys(TILES)) el.classList.toggle(`tile-${shapeName}`, shape === shapeName);
  el.classList.toggle('tiled', !!shape);
  el.style.setProperty('--tx', `${st?.layout.tx || 50}%`);
  el.style.setProperty('--ty', `${st?.layout.ty || 50}%`);
  for (const x of el.children) {
    if (!x.classList.contains('st-win')) continue;
    const w = seen.find((s) => s.el === x);
    /** @type {HTMLElement} */ (x).hidden = !w;
    if (shape && w && st) /** @type {HTMLElement} */ (x).dataset.slot = String(st.view.indexOf(w));
    else delete /** @type {HTMLElement} */ (x).dataset.slot;
  }
  const mark = /** @type {HTMLElement} */ (el.querySelector('.st-tile-mark'));
  mark.hidden = !shape || !st?.active;
  if (!mark.hidden && st) mark.dataset.slot = String(st.view.indexOf(st.active));
  el.querySelectorAll('.st-slot').forEach((x) => x.remove());
  if (shape && st) st.view.forEach((w, i) => {
    if (w) return;
    const slot = document.createElement('div');
    slot.className = 'st-slot';
    slot.dataset.slot = String(i);
    setHtml(slot, html`<p>${t('객체를 두 번 누르거나 위의 탭을 누르면 여기에 열립니다')}</p>`);
    el.append(slot);
  });
  const b = part('.st-tile-btn');
  b.hidden = !st?.wins.length;
  b.classList.toggle('on', !!st?.layout.tiles);
}

function tileMenu(b) {
  const now = stateOf(S.tab).layout.tiles || '';
  const r = screenRect(b);
  showMenu(r.right - 180, r.bottom + 2, [['', t('하나만')], ['cols', t('좌우로 둘')], ['rows', t('위아래로 둘')], ['four', t('넷')]]
    .map(([shape, label]) => ({ label, current: now === shape, hint: (shape ? !now && shape === (stateOf(S.tab).layout.lastTiles || 'cols') : !!now) ? 'Ctrl+\\' : '', action: () => setTiles(shape) })));
}

/** 경계를 끌어 비율을 — 두 번 누르면 반씩 */
function divider(handle, key) {
  const axis = key === 'tx' ? 'x' : 'y';
  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !S.tab) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    const l = stateOf(S.tab).layout;
    const move = (ev) => {
      const r = box().getBoundingClientRect();
      const [at, size, least] = axis === 'x' ? [ev.clientX - r.left, r.width, MIN_W] : [ev.clientY - r.top, r.height, MIN_H];
      l[key] = Math.round((Math.max(least, Math.min(size - least, at)) / size) * 1000) / 10;
      box().style.setProperty(`--${key}`, `${l[key]}%`);
    };
    const up = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      handle.removeEventListener('pointercancel', up);
      document.documentElement.classList.remove('resizing');
      save();
    };
    document.documentElement.classList.add('resizing');
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
    handle.addEventListener('pointercancel', up);
  });
  handle.addEventListener('dblclick', () => {
    if (!S.tab) return;
    stateOf(S.tab).layout[key] = null;
    placeWins();
    save();
  });
}

/** @param {(draw: boolean) => void} onShow 보이는 창이 달라졌다 — 창과 둘레를 다시 (windows.js) */
export function initTiles(onShow) {
  show = onShow;
  const el = box();
  for (const [cls, key] of [['st-tile-x', 'tx'], ['st-tile-y', 'ty']]) {
    const d = document.createElement('div');
    d.className = cls;
    d.setAttribute('role', 'separator');
    d.title = t('끌어서 비율 조절 (두 번 누르면 반씩)');
    el.append(d);
    divider(d, key);
  }
  const mark = document.createElement('div');
  mark.className = 'st-tile-mark';
  mark.hidden = true;
  el.append(mark);
  part('.st-tile-btn').addEventListener('click', (e) => tileMenu(e.currentTarget));
  let was = '';
  new ResizeObserver(() => {   // 자리가 좁아지거나 넓어졌다 — 하나만 ↔ 정해 둔 모양
    const now = shapeNow();
    if (now === was) return;
    was = now;
    if (S.tab && stateOf(S.tab).layout.tiles && el.clientWidth) show(true);
  }).observe(el);
}
