// 장 모아 보기 (D243): Lectern 슬라이드의 장들을 작은 그림으로 한 화면에 — 끌어서 차례 바꾸기, 여러 장 고르기, 복제·숨기기·지우기.
//
// - 여는 길: 상태줄 '장 모아 보기'·Ctrl+Shift+G·명령 팔레트 (슬라이드로 볼 때). 작은 그림은 칸의 장을 복제한다 (present.js 의 cloneSlide).
// - 고르기: 누르기 하나, Ctrl+누르기 더하고 빼기, Shift+누르기 이어서. 키: 방향키(Shift 와 함께면 이어서), Ctrl+A 모두,
//   Ctrl+←·→ 고른 장 옮기기, Ctrl+D 복제, H 숨기기·다시 보이기, Delete 지우기, Enter·두 번 누르기 그 장으로, Esc 닫기.
// - 간지(class: lead 인 장)는 묶음의 머리 — ▾ 로 그 묶음을 접는다 (화면에서만, 파일은 그대로).
// - 고치기는 lineedit.js 의 slide-op (arrange·hide) 한 번 — 한 번에 저장하니 Ctrl+Z 한 번에 되돌린다. 파일이 바뀌면 다시 그려진 장으로 작은 그림을 새로 한다.

import { S, on, emit } from './store.js';
import { $, $$, toast } from './util.js';
import { slideAtTop } from './slides.js';
import { cloneSlide, fitInto } from './present.js';
import { t } from './i18n.js';
import { showMenu, hideMenu, menuGroups } from './ui.js';

let pane = null;
let sel = new Set();
let anchor = 0;
let focusAt = 0;
let collapsed = new Set();   // 접은 간지의 장 번호
let pending = null;          // 고친 뒤 다시 고를 장 번호들
let dragging = null;         // 끄는 장 번호들

const box = () => $('#lec-sorter');
const grid = () => $('#lec-sorter .so-grid');
const wrapsOf = (p) => $$(':scope > .lec-slide-wrap', p.view);
const sorted = () => [...sel].sort((a, b) => a - b);
const isLead = (wrap) => !!wrap.querySelector(':scope .lec-slide')?.classList.contains('lead');

export const sorterOpen = () => !!pane;
/** 시험용 — {selected, focus, count, collapsed, shown(보이는 작은 그림 수)} */
export const sorterNow = () => (pane ? { selected: sorted(), focus: focusAt, count: wrapsOf(pane).length, collapsed: [...collapsed], shown: $$('.so-thumb:not([hidden])', box()).length } : null);

/** 장 모아 보기를 연다 — 지금 보는 장을 고른 채로. 열었으면 true */
export function openSorter(p = S.pane) {
  if (!p?.view.classList.contains('lec-deck') || !wrapsOf(p).length) {
    toast(t('장 모아 보기는 Lectern 슬라이드를 슬라이드로 볼 때 씁니다'));
    return false;
  }
  pane = p;
  const at = slideAtTop(p);
  sel = new Set([at]);
  anchor = at;
  focusAt = at;
  collapsed = new Set();
  box().hidden = false;
  build();
  return true;
}

/** 닫는다. go: 고른 장(포커스)으로 칸을 옮긴다 */
export function closeSorter(go = false) {
  if (!pane) return false;
  const p = pane;
  const at = focusAt;
  pane = null;
  box().hidden = true;
  grid().replaceChildren();
  if (go) wrapsOf(p)[at]?.scrollIntoView({ block: 'start' });
  p.scroller.focus({ preventScroll: true });
  return true;
}

function titleOf(wrap) {
  const h = wrap.querySelector('.lec-slide h1, .lec-slide h2, .lec-slide h3');
  return (h?.textContent || '').trim();
}

/** 작은 그림을 새로 만든다 (연 때와 파일이 바뀌어 다시 그려진 때) */
function build() {
  const wraps = wrapsOf(pane);
  const n = wraps.length;
  if (pending) {
    sel = new Set(pending.filter((i) => i < n));
    focusAt = Math.min(pending[0] ?? focusAt, n - 1);
    anchor = focusAt;
    pending = null;
  }
  sel = new Set([...sel].filter((i) => i < n));
  if (!sel.size) sel.add(Math.min(focusAt, n - 1));
  focusAt = Math.min(focusAt, n - 1);
  let lead = -1;
  const cells = wraps.map((wrap, i) => {
    if (isLead(wrap)) lead = i;
    const cell = document.createElement('div');
    cell.className = 'so-thumb';
    cell.setAttribute('role', 'option');
    cell.draggable = true;
    cell.tabIndex = -1;
    cell.dataset.i = String(i);
    cell.dataset.group = String(lead);
    cell.classList.toggle('lead', lead === i);
    cell.classList.toggle('hidden-slide', wrap.classList.contains('lec-hidden'));
    const frame = document.createElement('div');
    frame.className = 'so-frame';
    frame.append(cloneSlide(wrap));
    const label = document.createElement('div');
    label.className = 'so-label';
    const num = document.createElement('b');
    num.textContent = String(i + 1);
    const name = document.createElement('span');
    name.className = 'so-name';
    name.textContent = titleOf(wrap) || t('(제목 없음)');
    label.append(num, name);
    if (wrap.classList.contains('lec-hidden')) {
      const tag = document.createElement('span');
      tag.className = 'so-tag';
      tag.textContent = t('숨김');
      label.append(tag);
    }
    cell.append(frame, label);
    return cell;
  });
  // 간지마다 접기 단추 — 뒤따르는 장 수
  for (const cell of cells) {
    if (!cell.classList.contains('lead')) continue;
    const i = Number(cell.dataset.i);
    const count = cells.filter((c) => c.dataset.group === String(i) && c !== cell).length;
    if (!count) continue;
    const fold = document.createElement('button');
    fold.type = 'button';
    fold.className = 'so-fold';
    fold.title = t('이 간지의 장들 접기·펴기 (화면에서만)');
    fold.textContent = `${collapsed.has(i) ? '▸' : '▾'} ${count}`;
    cell.querySelector('.so-label').append(fold);
  }
  grid().replaceChildren(...cells);
  paint();
  for (const frame of $$('.so-frame', grid())) {
    const r = frame.getBoundingClientRect();
    fitInto(/** @type {HTMLElement} */ (frame.firstElementChild), r.width, r.height);
  }
  $('.so-count', box()).textContent = t('{n}장', { n });
  thumb(focusAt)?.focus({ preventScroll: true });
  thumb(focusAt)?.scrollIntoView({ block: 'nearest' });
}

const thumb = (i) => /** @type {HTMLElement|null} */ ($(`.so-thumb[data-i="${i}"]`, box()));

/** 고름·접힘을 화면에 */
function paint() {
  for (const cell of $$('.so-thumb', grid())) {
    const i = Number(cell.dataset.i);
    cell.classList.toggle('selected', sel.has(i));
    cell.setAttribute('aria-selected', String(sel.has(i)));
    const group = Number(cell.dataset.group);
    cell.hidden = group >= 0 && group !== i && collapsed.has(group);
  }
  const many = sel.size;
  $('.so-picked', box()).textContent = many > 1 ? t('{n}장 고름', { n: many }) : '';
  const allHidden = sorted().every((i) => thumb(i)?.classList.contains('hidden-slide'));
  $('[data-act="hide"]', box()).textContent = allHidden ? t('다시 보이기') : t('숨기기');
}

function choose(i, { add = false, range = false } = {}) {
  if (range) {
    const [a, b] = [Math.min(anchor, i), Math.max(anchor, i)];
    sel = new Set(add ? sel : []);
    for (let k = a; k <= b; k++) if (!thumb(k)?.hidden) sel.add(k);
  } else if (add) {
    if (sel.has(i) && sel.size > 1) sel.delete(i);
    else sel.add(i);
    anchor = i;
  } else {
    sel = new Set([i]);
    anchor = i;
  }
  focusAt = i;
  paint();
  thumb(i)?.focus({ preventScroll: true });
  thumb(i)?.scrollIntoView({ block: 'nearest' });
}

// ---- 고치기 (lineedit.js 의 slide-op) ----------------------------------------------------

/** 고른 장들을 before(그 장 앞, n 이면 맨 뒤)로 옮긴다 */
function moveTo(before) {
  const moving = sorted();
  const n = wrapsOf(pane).length;
  const rest = [...Array(n).keys()].filter((i) => !sel.has(i));
  const at = rest.filter((i) => i < before).length;
  const order = [...rest.slice(0, at), ...moving, ...rest.slice(at)];
  if (order.every((x, k) => x === k)) return;
  pending = moving.map((m) => order.indexOf(m));
  emit('slide-op', { op: 'arrange', order, focus: order.indexOf(moving[0]) });
}

function step(dir) {
  const moving = sorted();
  const n = wrapsOf(pane).length;
  if (dir < 0 && moving[0] > 0) moveTo(moving[0] - 1);
  else if (dir > 0 && moving[moving.length - 1] < n - 1) moveTo(moving[moving.length - 1] + 2);
}

function duplicate() {
  const n = wrapsOf(pane).length;
  const order = [];
  const picked = [];
  for (let i = 0; i < n; i++) {
    order.push(i);
    if (sel.has(i)) {
      order.push(i);
      picked.push(order.length - 1);   // 복제한 것을 고른다
    }
  }
  pending = picked;
  emit('slide-op', { op: 'arrange', order, focus: picked[0] });
}

function remove() {
  const n = wrapsOf(pane).length;
  const order = [...Array(n).keys()].filter((i) => !sel.has(i));
  if (!order.length) {
    toast(t('장을 모두 지우지는 않습니다'));
    return;
  }
  const after = Math.min(sorted()[0], order.length - 1);
  pending = [after];
  emit('slide-op', { op: 'arrange', order, focus: after });
}

/** 새 장 (D248): 템플릿을 골라 at 장 뒤에(before 면 앞에) — 다 넣으면 그 장을 고른다 */
function addSlide(at, before = false) {
  pending = [before ? at : at + 1];
  emit('slide-op', { op: before ? 'add-before' : 'add', index: at, stay: true });   // 제목 칸은 열지 않는다 — 모아 보기 뒤에 열린다
}

/** 우클릭 (D248): 장 위면 그 장(고른 장들)의 일, 빈 곳이면 맨 끝에 새 장 */
function thumbMenu(e) {
  e.preventDefault();
  const cell = e.target.closest?.('.so-thumb');
  const n = wrapsOf(pane).length;
  if (!cell) {
    showMenu(e.clientX, e.clientY, [{ header: t('장 모아 보기') }, { label: t('맨 끝에 새 장…'), tip: t('템플릿을 골라 마지막 장 뒤에'), action: () => addSlide(n - 1) }]);
    return;
  }
  const i = Number(cell.dataset.i);
  if (!sel.has(i)) choose(i);
  const picked = sorted();
  const allHidden = picked.every((k) => thumb(k)?.classList.contains('hidden-slide'));
  showMenu(e.clientX, e.clientY, menuGroups(
    [{ header: picked.length > 1 ? t('{n}장 고름', { n: picked.length }) : t('{n}장', { n: i + 1 }) }],
    [{ label: t('새 장…'), hint: 'Ctrl+M', tip: t('템플릿을 골라 이 장 뒤에'), action: () => addSlide(picked[picked.length - 1]) },
      { label: t('앞에 새 장…'), hint: 'Ctrl+Shift+M', tip: t('템플릿을 골라 이 장 앞에 — 맨 앞에도'), action: () => addSlide(picked[0], true) }],
    [{ label: t('장 복제'), hint: 'Ctrl+D', action: duplicate },
      { label: allHidden ? t('다시 보이기') : t('장 숨기기'), hint: 'H', tip: t('숨긴 장은 발표와 PDF 에서 빠집니다'), action: toggleHidden },
      { label: t('장 앞으로 옮기기'), hint: 'Ctrl+←', action: () => step(-1) },
      { label: t('장 뒤로 옮기기'), hint: 'Ctrl+→', action: () => step(1) }],
    [{ label: t('그 장으로 가기'), hint: 'Enter', action: () => closeSorter(true) }],
    [{ label: t('장 지우기'), hint: 'Delete', tip: t('Ctrl+Z 로 되돌립니다'), action: remove }]));
}

function toggleHidden() {
  const picked = sorted();
  const allHidden = picked.every((i) => thumb(i)?.classList.contains('hidden-slide'));
  pending = picked;
  emit('slide-op', { op: 'hide', indices: picked, on: !allHidden });
}

// ---- 키 · 마우스 ---------------------------------------------------------------------

/** 장 모아 보기의 키 (main.js 가 먼저 부른다). 열려 있으면 앱의 다른 단축키는 쓰지 않는다 */
export function sorterKey(e) {
  if (!pane) return false;
  // 위에 뜬 템플릿 고르기 창·우클릭 메뉴의 키는 그 창의 것 (D248 — 메뉴의 Esc 는 메뉴만 닫는다).
  // 그 창에서 온 키도 — 템플릿 창은 Enter 로 고르며 스스로 닫혀, 거품으로 올라온 Enter 가 모아 보기를 닫았다
  const from = /** @type {Element} */ (e.target)?.closest?.('#lec-gallery, #lec-menu, #lec-submenu');
  if (!$('#lec-gallery').hidden || from?.id === 'lec-gallery') return true;
  if (!$('#lec-menu').hidden || from) {
    if (e.key === 'Escape' && !$('#lec-menu').hidden) {
      e.preventDefault();
      hideMenu();
      thumb(focusAt)?.focus({ preventScroll: true });
    }
    return true;
  }
  const mod = e.ctrlKey || e.metaKey;
  const visible = $$('.so-thumb:not([hidden])', grid()).map((c) => Number(c.dataset.i));
  const pos = Math.max(0, visible.indexOf(focusAt));
  const cols = Math.max(1, Math.round(grid().clientWidth / (thumb(visible[0])?.offsetWidth || 1)));
  const arrows = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols };
  let handled = true;
  if (e.key === 'Escape') closeSorter();
  else if (mod && !e.shiftKey && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) step(e.key === 'ArrowLeft' ? -1 : 1);
  else if (!mod && arrows[e.key] != null) {
    const next = visible[Math.max(0, Math.min(visible.length - 1, pos + arrows[e.key]))];
    choose(next, { range: e.shiftKey });
  } else if (!mod && (e.key === 'Home' || e.key === 'End')) choose(e.key === 'Home' ? visible[0] : visible[visible.length - 1], { range: e.shiftKey });
  else if (mod && e.code === 'KeyA') {
    sel = new Set(visible);
    paint();
  } else if (mod && !e.shiftKey && e.code === 'KeyD') duplicate();
  else if (mod && !e.altKey && e.code === 'KeyM') addSlide(e.shiftKey ? sorted()[0] : sorted()[sel.size - 1], e.shiftKey);   // 새 장 (D248 — 슬라이드 화면과 같은 키)
  else if (!mod && !e.altKey && e.code === 'KeyH') toggleHidden();
  else if (!mod && (e.key === 'Delete' || e.key === 'Backspace')) remove();
  else if (!mod && e.key === 'Enter') closeSorter(true);
  else if (!mod && e.key === ' ') choose(focusAt, { add: true });
  else handled = e.key !== 'F12' && !(mod && e.shiftKey && e.code === 'KeyG');
  if (mod && e.shiftKey && e.code === 'KeyG') {
    closeSorter();
    handled = true;
  }
  if (handled) e.preventDefault();
  return true;
}

export function initSorter() {
  const el = box();
  el.addEventListener('click', (e) => {
    const act = e.target.closest('[data-act]')?.dataset.act;
    if (act) {
      ({ add: () => addSlide(sorted()[sel.size - 1]), copy: duplicate, hide: toggleHidden, delete: remove, close: () => closeSorter() })[act]?.();
      return;
    }
    const fold = e.target.closest('.so-fold');
    const cell = e.target.closest('.so-thumb');
    if (fold && cell) {
      const i = Number(cell.dataset.i);
      if (collapsed.has(i)) collapsed.delete(i);
      else collapsed.add(i);
      fold.textContent = `${collapsed.has(i) ? '▸' : '▾'} ${fold.textContent.split(' ')[1]}`;
      paint();
      return;
    }
    if (cell) choose(Number(cell.dataset.i), { add: e.ctrlKey || e.metaKey, range: e.shiftKey });
  });
  el.addEventListener('contextmenu', thumbMenu);
  el.addEventListener('dblclick', (e) => {
    const cell = e.target.closest('.so-thumb');
    if (!cell || e.target.closest('.so-fold')) return;
    focusAt = Number(cell.dataset.i);
    closeSorter(true);
  });
  // 끌어서 차례 바꾸기 — 고른 장들을 함께 (고르지 않은 장을 끌면 그 장만)
  el.addEventListener('dragstart', (e) => {
    const cell = e.target.closest?.('.so-thumb');
    if (!cell) return;
    const i = Number(cell.dataset.i);
    if (!sel.has(i)) choose(i);
    dragging = sorted();
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', dragging.map((x) => x + 1).join(','));
    for (const k of dragging) thumb(k)?.classList.add('dragging');
  });
  const clearMarks = () => $$('.so-thumb.drop-before, .so-thumb.drop-after', grid()).forEach((c) => c.classList.remove('drop-before', 'drop-after'));
  const spot = (e) => {
    const cell = e.target.closest?.('.so-thumb');
    if (!cell) return null;
    const r = cell.getBoundingClientRect();
    const after = e.clientX > r.left + r.width / 2;
    return { cell, before: Number(cell.dataset.i) + (after ? 1 : 0), after };
  };
  el.addEventListener('dragover', (e) => {
    if (!dragging) return;
    const s = spot(e);
    if (!s) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    clearMarks();
    s.cell.classList.add(s.after ? 'drop-after' : 'drop-before');
  });
  el.addEventListener('drop', (e) => {
    if (!dragging) return;
    e.preventDefault();
    const s = spot(e);
    clearMarks();
    if (s) moveTo(s.before);
  });
  el.addEventListener('dragend', () => {
    dragging = null;
    clearMarks();
    $$('.so-thumb.dragging', grid()).forEach((c) => c.classList.remove('dragging'));
  });
  $('#lec-st-sorter').addEventListener('click', () => openSorter());
  on('deck-shown', (deck) => { $('#lec-st-sorter').hidden = !deck; });
  // 파일이 바뀌어(장 모아 보기의 고치기, 다른 곳의 저장) 다시 그려지면 작은 그림을 새로, 슬라이드가 아니게 되면 닫는다
  on('rendered', (p) => {
    if (!pane || p !== pane) return;
    if (p.view.classList.contains('lec-deck') && wrapsOf(p).length) build();
    else closeSorter();
  });
  on('tab', () => closeSorter());
}
