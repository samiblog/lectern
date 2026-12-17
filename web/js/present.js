// 발표 모드 (D59): 슬라이드로 보는 Lectern 슬라이드(slides.js)를 창 전체에 한 장씩. 상태줄 '발표'·Shift+F5·슬라이드의 ▶.
//
// - 칸의 슬라이드를 복제해 #lec-present 에 보인다 (원본은 그대로 — 그사이 문서가 바뀌어 다시 그려지면 같은 번호를 다시 복제).
//   문서의 style: CSS 는 [data-deck] 범위로 입혀져 있어 여기서도 같다 (slides.js 의 scopedCss).
// - 키(main.js 가 맨 먼저 넘긴다): → ↓ Space PageDown Enter 다음, ← ↑ PageUp Backspace 이전, Home·End, N 발표자 노트,
//   F·F11 전체 화면, Esc 끝내기. 누르면 다음, 휠로 앞뒤. 링크는 따라가지 않는다 (인터넷 주소만 브라우저로).
// - 발표 도구 (D243): 숫자+Enter 그 장으로, B·. 검은 화면, W·, 흰 화면, L 레이저 점, Ctrl+P 펜(E 지우기 — 장마다 따로, 파일은 그대로),
//   G·- 장 모아 보기(누르면 그 장으로), P 발표자 화면(지금 장·다음 장·노트·지난 시간·이 장의 시간·남은 시간 — 맨 앞 설정 duration 분).
//   Esc 는 켠 도구부터 끈다.
// - 창끼리 맞추기 (D243): 같은 프로젝트의 같은 슬라이드를 발표하는 창들은 BroadcastChannel 로 같은 장·같은 빈 화면을 보인다 —
//   슬라이드 창(청중 화면, 프로젝터)과 메인 창의 발표자 화면. 발표자 화면의 '청중 화면 창 열기' 가 그 장부터 발표하는 슬라이드 창을 띄운다.
// - 시작할 때 창을 전체 화면으로 (창 모드는 native.set_fullscreen, 브라우저는 Fullscreen API), 끝내면 되돌리고 칸을 그 장으로.

import { S, on } from './store.js';
import { native } from './api.js';
import { $, $$, toast } from './util.js';
import { slideAtTop } from './slides.js';
import { soloQuery, solo } from './solo.js';
import { t } from './i18n.js';

/**
 * @typedef {{ pane: Pane, key: string, index: number, notes: boolean, full: boolean, presenter: boolean, blank: string, typed: string,
 *   tool: string, ink: Map<number, number[][][]>, started: number, slideAt: number, spent: Map<number, number>, duration: number, grid: boolean }} PresentState
 */
/** @type {PresentState | null} */
let state = null;
let idleTimer = 0;
let wheelAt = 0;
let clock = 0;
let drawingStroke = null;   // 펜으로 긋는 중인 선 [[x, y], ...] (장 틀 기준 0~1)
const me = Math.random().toString(36).slice(2);
const channel = typeof BroadcastChannel === 'function' ? new BroadcastChannel('lectern-present') : null;

const box = () => $('#lec-present');
const wrapsOf = (pane) => $$(':scope > .lec-slide-wrap', pane.view);

export const presenting = () => !!state;
/** 시험용 — 지금 발표 {index, presenter, blank, tool, grid, typed, ink(지금 장의 선 수)} */
export const presentNow = () => (state ? { index: state.index, presenter: state.presenter, blank: state.blank, tool: state.tool, grid: state.grid, typed: state.typed, ink: (state.ink.get(state.index) || []).length } : null);

/** 장 하나를 holder 에 복제해 넣는다 (꾸밈 표시는 뗀다) — 장 모아 보기(sorter.js)도 쓴다 */
export function cloneSlide(wrap) {
  const holder = document.createElement('div');
  holder.className = 'pr-deck md-body lec-deck';
  holder.dataset.deck = wrap.dataset.deck;
  holder.dataset.slide = wrap.dataset.slide;   // 장별 CSS (<style scoped>)
  const section = wrap.querySelector('.lec-slide').cloneNode(true);
  for (const el of $$('.lec-target, .lec-changed, .lec-picked', section)) el.classList.remove('lec-target', 'lec-changed', 'lec-picked');
  holder.append(section);
  return holder;
}

/** holder 를 w×h 안에 맞춰 줄인다 */
export function fitInto(holder, w, h) {
  const section = holder.querySelector('.lec-slide');
  if (!section || !section.offsetWidth || w <= 0 || h <= 0) return;
  const scale = Math.min(w / section.offsetWidth, h / section.offsetHeight);
  holder.style.setProperty('--slide-scale', String(scale));
  holder.style.width = `${section.offsetWidth * scale}px`;
  holder.style.height = `${section.offsetHeight * scale}px`;
}

/** 안쪽 여백을 뺀 크기 */
function inner(el) {
  const r = el.getBoundingClientRect();
  const cs = getComputedStyle(el);
  return [r.width - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight), r.height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)];
}

function layout() {
  if (!state) return;
  const holder = $('.pr-stage .pr-deck', box());
  if (holder) fitInto(holder, ...inner($('.pr-stage', box())));
  const next = $('.pr-next .pr-deck', box());
  if (next) {
    const r = $('.pr-next', box()).getBoundingClientRect();
    fitInto(next, r.width, r.height);
  }
  paintInk();
}

/** index 장을 보인다. remote: 다른 창이 넘겼다 (알리지 않는다), quiet: 알리지 않는다, exact: 숨긴 장이어도 그 장 (번호·모아 보기로 골랐다) */
function show(index, { remote = false, quiet = false, exact = false } = {}) {
  const wraps = wrapsOf(state.pane);
  if (!wraps.length) {
    stopPresent();
    return;
  }
  // 숨긴 장은 가던 쪽으로 건너뛴다. 그쪽 끝까지 숨겼으면 반대쪽의 가장 가까운 장으로. 숨긴 장의 ▶ 로 시작하면 그 장을 보인다
  const target = Math.max(0, Math.min(wraps.length - 1, index));
  const step = remote || exact ? 0 : Math.sign(target - state.index);
  const seek = (dir) => {
    let i = target;
    while (wraps[i]?.classList.contains('lec-hidden')) i += dir;
    return wraps[i] ? i : -1;
  };
  const found = step ? seek(step) : target;
  const back = found < 0 ? seek(-step) : found;
  const was = state.index;
  state.index = back < 0 ? state.index : back;
  if (was !== state.index) {   // 이 장에서 보낸 시간
    state.spent.set(was, (state.spent.get(was) || 0) + (Date.now() - state.slideAt));
    state.slideAt = Date.now();
  }
  const wrap = wraps[state.index];
  $('.pr-stage', box()).replaceChildren(cloneSlide(wrap));
  const notes = wrap.querySelector('.lec-slide-notes')?.textContent || '';
  const notesBox = $('.pr-notes', box());
  notesBox.textContent = notes || t('이 슬라이드에는 노트가 없습니다');
  notesBox.classList.toggle('empty', !notes);
  notesBox.hidden = !state.notes && !state.presenter;
  $('.pr-count', box()).textContent = t('{n} / {total}', { n: state.index + 1, total: wraps.length });
  if (state.presenter) showNext(wraps);
  if (!remote && was !== state.index) setBlank('');
  layout();
  tick();
  if (!remote && !quiet) tell({ type: 'go', index: state.index });
}

/** 발표자 화면의 다음 장 (숨긴 장은 건너뛴다) */
function showNext(wraps) {
  const holder = $('.pr-next', box());
  let i = state.index + 1;
  while (wraps[i]?.classList.contains('lec-hidden')) i += 1;
  if (wraps[i]) holder.replaceChildren(cloneSlide(wraps[i]));
  else holder.replaceChildren(Object.assign(document.createElement('p'), { className: 'pr-end', textContent: t('마지막 장입니다') }));
  $('.pr-next-label', box()).textContent = wraps[i] ? t('다음 장 — {n}', { n: i + 1 }) : t('다음 장');
}

// ---- 시간 ------------------------------------------------------------------------------

const clockText = (ms) => {
  const s = Math.max(0, Math.round(ms / 1000));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const two = (n) => String(n).padStart(2, '0');
  return h ? `${h}:${two(m)}:${two(s % 60)}` : `${m}:${two(s % 60)}`;
};

function tick() {
  if (!state) return;
  const now = Date.now();
  const elapsed = now - state.started;
  $('.pr-elapsed', box()).textContent = clockText(elapsed);
  $('.pr-slide-time', box()).textContent = t('이 장 {time}', { time: clockText((state.spent.get(state.index) || 0) + (now - state.slideAt)) });
  const left = $('.pr-left', box());
  left.hidden = !state.duration;
  if (state.duration) {
    const rest = state.duration * 60000 - elapsed;
    left.textContent = rest >= 0 ? t('남은 시간 {time}', { time: clockText(rest) }) : t('{time} 넘음', { time: clockText(-rest) });
    left.classList.toggle('over', rest < 0);
  }
}

/** 맨 앞 설정의 duration (분) — 발표자 화면의 남은 시간 */
function durationOf(pane) {
  const lines = pane.source?.lines || [];
  if (lines[0]?.trim() !== '---') return 0;
  for (let i = 1; i < lines.length && lines[i].trim() !== '---'; i++) {
    const m = /^duration\s*:\s*["']?(\d{1,3}(?:\.\d+)?)["']?\s*(?:#.*)?$/.exec(lines[i]);
    if (m) return Number(m[1]);
  }
  return 0;
}

// ---- 빈 화면 · 레이저 · 펜 ---------------------------------------------------------------

function setBlank(kind, { remote = false } = {}) {
  if (!state) return;
  state.blank = kind;
  const el = $('.pr-blank', box());
  el.hidden = !kind;
  el.classList.toggle('white', kind === 'white');
  if (!remote) tell({ type: 'blank', blank: kind });
}

function setTool(tool) {
  state.tool = state.tool === tool ? '' : tool;
  box().classList.toggle('pr-laser-on', state.tool === 'laser');
  box().classList.toggle('pr-pen-on', state.tool === 'pen');
  $('.pr-laser', box()).hidden = true;
  $('.pr-ink', box()).hidden = false;
  if (state.tool) toast(state.tool === 'pen' ? t('펜 — 끌어서 긋습니다. E 지우기, Ctrl+P 끄기') : t('레이저 점 — L 로 끕니다'));
}

/** 지금 장 틀의 사각형 (잉크 좌표의 기준) */
const deckRect = () => $('.pr-stage .pr-deck', box())?.getBoundingClientRect();

function paintInk() {
  const canvas = /** @type {HTMLCanvasElement} */ ($('.pr-ink', box()));
  const room = box().getBoundingClientRect();
  const ratio = window.devicePixelRatio || 1;
  if (canvas.width !== Math.round(room.width * ratio) || canvas.height !== Math.round(room.height * ratio)) {
    canvas.width = Math.round(room.width * ratio);
    canvas.height = Math.round(room.height * ratio);
  }
  const ctx = canvas.getContext('2d');
  ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
  ctx.clearRect(0, 0, room.width, room.height);
  const r = deckRect();
  if (!state || !r) return;
  ctx.strokeStyle = '#e8303a';
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  ctx.lineWidth = Math.max(2, r.width / 320);
  const strokes = [...(state.ink.get(state.index) || []), ...(drawingStroke ? [drawingStroke] : [])];
  for (const stroke of strokes) {
    ctx.beginPath();
    stroke.forEach(([x, y], i) => (i ? ctx.lineTo(r.left - room.left + x * r.width, r.top - room.top + y * r.height) : ctx.moveTo(r.left - room.left + x * r.width, r.top - room.top + y * r.height)));
    if (stroke.length === 1) ctx.lineTo(r.left - room.left + stroke[0][0] * r.width + 0.1, r.top - room.top + stroke[0][1] * r.height);
    ctx.stroke();
  }
}

function inkPoint(e) {
  const r = deckRect();
  return r ? [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height] : null;
}

// ---- 장 모아 보기 (G) ----------------------------------------------------------------------

function openGrid() {
  state.grid = true;
  const grid = $('.pr-grid', box());
  const wraps = wrapsOf(state.pane);
  grid.replaceChildren(...wraps.map((wrap, i) => {
    const cell = document.createElement('button');
    cell.type = 'button';
    cell.className = `pr-thumb${wrap.classList.contains('lec-hidden') ? ' hidden-slide' : ''}${i === state.index ? ' current' : ''}`;
    cell.dataset.i = String(i);
    const frame = document.createElement('div');
    frame.className = 'pr-thumb-frame';
    frame.append(cloneSlide(wrap));
    const label = document.createElement('span');
    label.textContent = String(i + 1);
    cell.append(frame, label);
    return cell;
  }));
  grid.hidden = false;
  for (const frame of $$('.pr-thumb-frame', grid)) {
    const r = frame.getBoundingClientRect();
    fitInto(frame.firstElementChild, r.width, r.height);
  }
  const cur = $('.pr-thumb.current', grid);
  cur?.focus();
  cur?.scrollIntoView({ block: 'nearest' });
}

function closeGrid() {
  state.grid = false;
  const grid = $('.pr-grid', box());
  grid.hidden = true;
  grid.replaceChildren();
  box().focus({ preventScroll: true });
}

function gridKey(e) {
  const cells = $$('.pr-thumb', box());
  const at = Math.max(0, cells.indexOf(/** @type {HTMLElement} */ (document.activeElement)));
  const cols = Math.max(1, Math.round($('.pr-grid', box()).clientWidth / (cells[0]?.offsetWidth || 1)));
  const move = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols, Home: -Infinity, End: Infinity }[e.key];
  if (move != null) {
    const i = Math.max(0, Math.min(cells.length - 1, at + move));
    cells[i]?.focus();
  } else if (e.key === 'Enter' || e.key === ' ') {
    closeGrid();
    show(at, { exact: true });
  } else if (e.key === 'Escape' || e.key === 'g' || e.key === 'G' || e.key === '-') closeGrid();
}

// ---- 발표자 화면 (P) · 창끼리 맞추기 ----------------------------------------------------------

function setPresenter(on2) {
  state.presenter = on2;
  box().classList.toggle('pr-presenter', on2);
  $('.pr-side', box()).hidden = !on2;
  const wraps = wrapsOf(state.pane);
  if (on2) showNext(wraps);
  $('.pr-notes', box()).hidden = !state.notes && !on2;
  requestAnimationFrame(layout);
}

function tell(msg) {
  if (channel && state) channel.postMessage({ ...msg, key: state.key, from: me });
}

function hear(msg) {
  if (!state || !msg || msg.from === me || msg.key !== state.key) return;
  if (msg.type === 'go' && Number.isInteger(msg.index) && msg.index !== state.index) show(msg.index, { remote: true });
  else if (msg.type === 'blank' && typeof msg.blank === 'string') setBlank(msg.blank, { remote: true });
  else if (msg.type === 'hello') tell({ type: 'go', index: state.index });   // 새로 뜬 창이 지금 장을 묻는다
}

/** 청중 화면 창: 이 슬라이드를 지금 장부터 발표하는 슬라이드 창 — 프로젝터로 옮기고 F 로 전체 화면 */
async function openAudience() {
  const path = state.pane.view.dataset.docPath;
  if (!path) return;
  const query = `${soloQuery(state.pane.tab.id, { type: 'doc', path }, 0, true, true)}&present=${state.index}`;
  const done = await native.openWindow(query);
  toast(done ? t('청중 화면 창을 열었습니다 — 프로젝터 화면으로 옮기고 F 로 전체 화면. 이 창에서 넘기면 함께 넘어갑니다') : t('새 창을 열지 못했습니다. 안 쓰는 창을 닫고 다시 하세요'), done ? '' : 'error');
}

// ---- 시작 · 끝 ------------------------------------------------------------------------

/** 발표를 시작한다. full: 전체 화면으로 (청중 화면 창은 사람이 옮긴 뒤 F) */
export function startPresent(pane = S.pane, index = null, { full = true } = {}) {
  if (!pane?.view.classList.contains('lec-deck') || !wrapsOf(pane).length) return;
  if (state) stopPresent();
  const first = index ?? slideAtTop(pane);
  state = {
    pane, key: `${pane.tab?.id}|${pane.view.dataset.docPath || ''}`, index: first, notes: false, full: false, presenter: false, blank: '', typed: '', tool: '',
    ink: new Map(), started: Date.now(), slideAt: Date.now(), spent: new Map(), duration: durationOf(pane), grid: false,
  };
  box().hidden = false;
  box().classList.remove('pr-presenter', 'pr-laser-on', 'pr-pen-on');
  $('.pr-side', box()).hidden = true;
  $('.pr-blank', box()).hidden = true;
  $('.pr-grid', box()).hidden = true;
  show(first, { quiet: true });   // 먼저 발표하던 창이 있으면 그 장으로 맞춘다 (hello 의 답)
  box().focus({ preventScroll: true });
  if (full) setFullscreen(true);
  nudge();
  clearInterval(clock);
  clock = setInterval(tick, 1000);
  tell({ type: 'hello' });
}

export function stopPresent() {
  if (!state) return false;
  const { pane, index } = state;
  if (state.full) setFullscreen(false);
  state = null;
  clearInterval(clock);
  drawingStroke = null;
  box().hidden = true;
  box().classList.remove('pr-presenter', 'pr-laser-on', 'pr-pen-on');
  $('.pr-stage', box()).replaceChildren();
  $('.pr-next', box()).replaceChildren();
  $('.pr-grid', box()).replaceChildren();
  paintInk();
  const wrap = wrapsOf(pane)[index];
  if (wrap && pane === S.pane) wrap.scrollIntoView({ block: 'start' });
  pane.scroller.focus({ preventScroll: true });
  return true;
}

async function setFullscreen(on2) {
  if (!state && on2) return;
  try {
    if (native.has('set_fullscreen')) await window.pywebview.api.set_fullscreen(on2);
    else if (on2 && !document.fullscreenElement) await document.documentElement.requestFullscreen?.();
    else if (!on2 && document.fullscreenElement) await document.exitFullscreen?.();
    if (state) state.full = on2;
  } catch { /* 전체 화면을 쓸 수 없는 곳 — 창 안에서 */ }
  requestAnimationFrame(layout);
}

/** 마우스를 잠시 움직이지 않으면 커서와 아래 안내를 감춘다 */
function nudge() {
  box().classList.remove('pr-idle');
  clearTimeout(idleTimer);
  idleTimer = setTimeout(() => box()?.classList.add('pr-idle'), 2500);
}

const NEXT = new Set(['ArrowRight', 'ArrowDown', 'PageDown', ' ', 'Enter']);
const PREV = new Set(['ArrowLeft', 'ArrowUp', 'PageUp', 'Backspace']);

function setTyped(s) {
  state.typed = s;
  const el = $('.pr-typed', box());
  el.hidden = !s;
  el.textContent = s ? t('{n}장으로 — Enter', { n: s }) : '';
}

/** 발표 중의 키 (main.js 가 맨 먼저 부른다). 발표 중이면 앱의 다른 단축키는 쓰지 않는다 */
export function presentKey(e) {
  if (!state) return false;
  if (state.grid) {
    gridKey(e);
    if (e.key !== 'F12') e.preventDefault();
    return true;
  }
  const plain = !e.ctrlKey && !e.altKey && !e.metaKey;
  const key = e.key;
  let handled = true;
  const digit = /^Digit(\d)$|^Numpad(\d)$/.exec(e.code || '');
  if (plain && !e.shiftKey && digit) {
    if (state.typed.length < 4) setTyped(state.typed + (digit[1] ?? digit[2]));
  } else if (plain && key === 'Enter' && state.typed) {
    const n = Number(state.typed);
    setTyped('');
    if (n >= 1) show(n - 1, { exact: true });
  } else if (plain && key === 'Backspace' && state.typed) setTyped(state.typed.slice(0, -1));
  else if (key === 'Escape') {   // 켠 것부터 끈다
    if (state.typed) setTyped('');
    else if (state.blank) setBlank('');
    else if (state.tool) setTool(state.tool);
    else stopPresent();
  } else if (e.ctrlKey && !e.altKey && !e.shiftKey && e.code === 'KeyP') setTool('pen');
  else if (plain && !e.shiftKey && e.code === 'KeyE') {
    state.ink.delete(state.index);
    paintInk();
  } else if (plain && !e.shiftKey && e.code === 'KeyL') setTool('laser');
  else if (plain && !e.shiftKey && (e.code === 'KeyB' || key === '.')) setBlank(state.blank === 'black' ? '' : 'black');
  else if (plain && !e.shiftKey && (e.code === 'KeyW' || key === ',')) setBlank(state.blank === 'white' ? '' : 'white');
  else if (plain && !e.shiftKey && (e.code === 'KeyG' || key === '-')) openGrid();
  else if (plain && !e.shiftKey && e.code === 'KeyP') setPresenter(!state.presenter);
  else if (plain && NEXT.has(key) && !e.shiftKey) show(state.index + 1);
  else if (plain && (PREV.has(key) || (key === ' ' && e.shiftKey))) show(state.index - 1);
  else if (plain && key === 'Home') show(0);
  else if (plain && key === 'End') show(Infinity);
  else if (plain && (key === 'n' || key === 'N')) {
    state.notes = !state.notes;
    $('.pr-notes', box()).hidden = !state.notes && !state.presenter;
    layout();
  } else if (plain && (key === 'f' || key === 'F' || key === 'F11')) setFullscreen(!state.full);
  else handled = key !== 'F12';   // 그 밖의 키는 삼킨다 (개발자 도구만 둔다)
  if (handled && !digit && state?.typed && key !== 'Shift') setTyped('');
  if (handled) e.preventDefault();
  return true;
}

export function initPresent() {
  $('#lec-st-present').addEventListener('click', () => startPresent());
  // 슬라이드 틀의 ▶ (slides.js 의 prepareDeck) — 그 장부터
  $('#lec-panes').addEventListener('click', (e) => {
    const btn = e.target.closest('.lec-slide-play');
    if (!btn) return;
    const pane = S.panes.find((p) => p.view.contains(btn));
    const wrap = btn.closest('.lec-slide-wrap');
    if (pane) startPresent(pane, wrapsOf(pane).indexOf(wrap));
  });
  const el = box();
  el.addEventListener('click', (e) => {
    const a = e.target.closest('a[href]');
    if (a) {   // 복제한 화면의 링크는 앱이 다루지 않는다 — 앱 창이 떠나지 않게 막고, 인터넷 주소만 브라우저로
      e.preventDefault();
      if (a.classList.contains('ext')) window.open(a.getAttribute('href'), '_blank', 'noopener');
      return;
    }
    if (!state) return;
    const thumb = e.target.closest('.pr-thumb');
    if (thumb) {
      closeGrid();
      show(Number(thumb.dataset.i), { exact: true });
      return;
    }
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act === 'audience') openAudience();
    else if (act === 'reset') {
      state.started = Date.now();
      state.slideAt = Date.now();
      state.spent.clear();
      tick();
    } else if (e.target.closest('.pr-close')) stopPresent();
    else if (state.tool || state.grid || e.target.closest('.pr-notes, .pr-bar, .pr-side, .pr-grid')) return;
    else show(state.index + 1);
  });
  el.addEventListener('wheel', (e) => {
    if (state?.grid || e.target.closest?.('.pr-notes, .pr-side')) return;
    e.preventDefault();
    if (Date.now() - wheelAt < 350 || !state) return;
    wheelAt = Date.now();
    show(state.index + (e.deltaY > 0 ? 1 : -1));
  }, { passive: false });
  el.addEventListener('mousemove', (e) => {
    nudge();
    if (state?.tool === 'laser') {
      const dot = $('.pr-laser', el);
      dot.hidden = false;
      dot.style.transform = `translate(${e.clientX}px, ${e.clientY}px)`;
    }
  });
  el.addEventListener('pointerdown', (e) => {
    if (state?.tool !== 'pen' || e.button !== 0 || e.target.closest('.pr-bar, .pr-side, .pr-notes')) return;
    const p = inkPoint(e);
    if (!p) return;
    drawingStroke = [p];
    el.setPointerCapture(e.pointerId);
    paintInk();
  });
  el.addEventListener('pointermove', (e) => {
    if (!drawingStroke) return;
    const p = inkPoint(e);
    if (p) drawingStroke.push(p);
    paintInk();
  });
  const endStroke = () => {
    if (!drawingStroke || !state) return;
    state.ink.set(state.index, [...(state.ink.get(state.index) || []), drawingStroke]);
    drawingStroke = null;
    paintInk();
  };
  el.addEventListener('pointerup', endStroke);
  el.addEventListener('pointercancel', endStroke);
  window.addEventListener('resize', () => requestAnimationFrame(layout));
  document.addEventListener('fullscreenchange', () => {
    if (state && !document.fullscreenElement && !native.has('set_fullscreen')) state.full = false;
  });
  channel?.addEventListener('message', (e) => hear(e.data));
  // 발표하는 문서가 다시 그려지면(자동 새로고침) 같은 장을 다시, 슬라이드가 아니게 되면 끝낸다
  on('rendered', (pane) => {
    if (!state || pane !== state.pane) return;
    if (pane.view.classList.contains('lec-deck')) show(state.index, { remote: true });
    else stopPresent();
  });
  on('tab', () => stopPresent());
  // 청중 화면 창 (발표자 화면의 '청중 화면 창 열기') — 그 장부터, 창 안에서 (사람이 프로젝터로 옮기고 F)
  if (solo?.present != null) {
    let begun = false;
    const begin = (pane) => {
      if (begun || !pane?.view.classList.contains('lec-deck') || state) return;
      begun = true;
      startPresent(pane, solo.present, { full: false });
      toast(t('청중 화면 — 이 창을 프로젝터 화면으로 옮기고 F 로 전체 화면'));
    };
    on('rendered', begin);
  }
}
