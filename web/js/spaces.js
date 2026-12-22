// 작업 공간 (D256): 보고서 공간(지금까지의 Lectern — 사이드바·문서·목차)과 꽂힌 것의 공간 하나를 같은 무게로 바꿔 가며 쓴다.
// Lectern 판은 공간이 하나라 스위치도 키도 없다 — 아래는 addSpace 를 부른 판에서만 움직인다.
// - 전환: 탭 막대 왼쪽의 스위치나 F9. 꽂힌 공간은 보고서 공간 위를 덮는다 (터미널은 그대로) — 보고서 공간은 자리도 폭도 바뀌지 않아 읽던 자리가 그대로다.
// - 나란히: Shift+F9 — 왼쪽 문서, 오른쪽 꽂힌 공간, 경계를 끌어 폭 조절. 목차는 감추고 사이드바는 사용자가 켜 둔 대로 (Ctrl+B).
//   창이 좁으면(SPLIT_MIN) 나란히 놓지 않는다 — 전환만.
// - 어느 공간인지는 프로젝트 탭마다 (tab.space 'doc'·'ext', tab.split). 다음 실행에 되살리는 것은 꽂힌 쪽이 한다 ('space' 이벤트).
// - 문서를 열면('open') 보고서 공간으로 돌아온다 (나란히면 그대로).

import { S, on, emit } from './store.js';
import { $, toast } from './util.js';
import { html, setHtml } from './html.js';
import { t } from './i18n.js';
import { solo } from './solo.js';

const SPLIT_MIN = 1100;   // 이보다 좁은 창에서는 나란히 놓지 않는다 (px)
const SIDE_MIN = 380;     // 나란히 볼 때 양쪽의 최소 폭
const root = document.documentElement;

/** @type {{name: string, icon: string, tip: string, focus: () => void, side?: () => void, width?: () => number | null, saveWidth?: (w: number) => void} | null} */
let space = null;
let box = null;      // 꽂힌 공간의 상자 (#lec-space)
let watcher = null;

/** 꽂힌 공간이 있는지, 지금 보이는지 (덮어서나 나란히) */
export const hasSpace = () => !!space;
export const spaceShown = (tab = S.tab) => !!space && !!tab && (tab.space === 'ext' || !!tab.split);
/** 꽂힌 공간이 문서를 덮고 있는지 */
export const spaceOver = (tab = S.tab) => !!space && !!tab && tab.space === 'ext' && !tab.split;
export const canSplit = () => $('#lec-main').clientWidth - ($('#lec-term')?.offsetWidth || 0) * (root.classList.contains('term-on') && !root.classList.contains('term-bottom') ? 1 : 0) >= SPLIT_MIN;

/** 사이드바 단추·Ctrl+B — 꽂힌 공간이 덮고 있으면 그 공간의 왼쪽을. 다뤘으면 true */
export function toggleSide() {
  if (!spaceOver() || !space.side) return false;
  space.side();
  return true;
}

/** 공간을 하나 더한다 — 꽂힌 것의 register() 에서. 내용을 그릴 상자를 준다 (독립창이면 null — 공간은 메인 창에만) */
export function addSpace(def) {
  if (solo) return null;
  space = def;
  box = document.createElement('section');
  box.id = 'lec-space';
  box.hidden = true;
  box.setAttribute('aria-label', def.name);
  const handle = document.createElement('div');
  handle.id = 'lec-space-resizer';
  handle.setAttribute('role', 'separator');
  handle.setAttribute('aria-orientation', 'vertical');
  handle.title = t('끌어서 폭 조절 (두 번 누르면 반씩)');
  $('#lec-panes').after(handle, box);
  const sw = document.createElement('div');
  sw.id = 'lec-spaces';
  sw.setAttribute('role', 'group');
  sw.setAttribute('aria-label', t('작업 공간'));
  setHtml(sw, html`<button type="button" data-space="doc" title="${t('보고서 공간 — 문서 읽기와 쓰기 (F9)')}"><svg aria-hidden="true"><use href="#i-md"/></svg><span>${t('보고서')}</span></button><button type="button" data-space="ext" title="${def.tip}"><svg aria-hidden="true"><use href="#${def.icon}"/></svg><span>${def.name}</span></button><button type="button" data-space="split" class="icon" title="${t('나란히 보기 — 왼쪽 보고서, 오른쪽 {name} (Shift+F9)', { name: def.name })}" aria-label="${t('나란히 보기')}"><svg aria-hidden="true"><use href="#i-term-side"/></svg></button>`);
  $('#lec-tabbar').prepend(sw);
  sw.addEventListener('click', (e) => {
    const to = /** @type {HTMLElement | null} */ (/** @type {Element} */ (e.target).closest('button'))?.dataset.space;
    if (to === 'split') toggleSplit();
    else if (to) showSpace(to);
  });
  dragHandle(handle);
  return box;
}

/** 공간을 바꾼다. to: 'doc' | 'ext' — 나란히 보는 중이면 그쪽으로 초점만 옮긴다 */
export function showSpace(to, { focus = true } = {}) {
  const tab = S.tab;
  if (!space || !tab) {
    if (space) toast(t('먼저 폴더를 여세요'));
    return;
  }
  if (tab.space !== to) {
    tab.space = to;
    apply();
    emit('space', { tab });
  }
  if (focus) (to === 'ext' ? space.focus() : $('#lec-content')?.focus({ preventScroll: true }));
}

/** F9 — 다른 공간으로. 나란히면 초점이 있는 쪽의 반대쪽으로 */
export function switchSpace() {
  if (S.tab?.split) S.tab.space = box.contains(document.activeElement) ? 'ext' : 'doc';
  showSpace(S.tab?.space === 'ext' ? 'doc' : 'ext');
}

/** 나란히 보기를 켜고 끈다 (Shift+F9). 끄면 초점이 있던 쪽이 남는다 */
export function toggleSplit(want = !S.tab?.split) {
  const tab = S.tab;
  if (!space || !tab) return;
  if (want && !canSplit()) {
    toast(t('창이 좁아 나란히 놓지 못합니다 — 창을 넓히거나 F9 로 바꿔 가며 보세요'));
    return;
  }
  if (!want) tab.space = box.contains(document.activeElement) ? 'ext' : tab.space || 'doc';
  tab.split = want;
  apply();
  emit('space', { tab });
}

/** 그 프로젝트에서 마지막에 쓰던 공간으로 (꽂힌 것이 기억해 준다 — tab.ext) */
function recall(tab) {
  if (!tab || tab.space) return;
  tab.space = tab.ext?.space === 'ext' ? 'ext' : 'doc';
  tab.split = !!tab.ext?.split;
}

/** 지금 탭의 공간을 화면에 — 탭을 바꾸거나 창 크기가 바뀔 때도 */
function apply() {
  if (!space) return;
  const tab = S.tab;
  const split = !!tab?.split && canSplit();
  const over = !split && !!tab && (tab.space === 'ext');
  const sw = $('#lec-spaces');
  root.classList.toggle('space-split', split);
  root.classList.toggle('space-over', over);
  box.hidden = !split && !over;
  for (const id of ['#lec-sidebar', '#lec-resizer', '#lec-panes', '#lec-toc-resizer', '#lec-toc']) $(id).inert = over;   // 덮인 것에 초점이 가지 않게
  for (const b of sw.querySelectorAll('[data-space]')) {
    const on2 = b.dataset.space === 'split' ? split : split || (b.dataset.space === 'ext') === over;
    b.setAttribute('aria-pressed', String(on2));
    b.disabled = !tab;
  }
  const w = space.width?.();
  if (w) box.style.setProperty('--space-w', `${w}%`);
  place();
  emit('space-shown', { split, over });
}

/** 덮는 공간의 자리 — 터미널이 오른쪽이면 그 왼쪽까지, 아래면 그 위까지 */
function place() {
  const main = $('#lec-main').getBoundingClientRect();
  const term = $('#lec-term');
  const on1 = root.classList.contains('term-on') && term?.checkVisibility();
  const r = on1 ? term.getBoundingClientRect() : null;
  const below = root.classList.contains('term-bottom');
  box.style.setProperty('--space-right', `${r && !below ? Math.max(0, main.right - r.left) : 0}px`);
  box.style.setProperty('--space-bottom', `${r && below ? Math.max(0, main.bottom - r.top) : 0}px`);
}

/** 나란히 볼 때의 경계 — 끌면 폭, 두 번 누르면 반씩 */
function dragHandle(handle) {
  const area = () => {
    const left = $('#lec-panes').getBoundingClientRect().left;
    return { left, width: box.getBoundingClientRect().right - left };
  };
  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    const { left, width } = area();
    let pct = 50;
    const move = (ev) => {
      const w = Math.min(width - SIDE_MIN, Math.max(SIDE_MIN, left + width - ev.clientX));
      pct = Math.round((w / width) * 1000) / 10;
      box.style.setProperty('--space-w', `${pct}%`);
    };
    const up = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      root.classList.remove('resizing', 'resizing-side');
      space.saveWidth?.(pct);
    };
    root.classList.add('resizing', 'resizing-side');
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
  });
  handle.addEventListener('dblclick', () => {
    box.style.setProperty('--space-w', '50%');
    space.saveWidth?.(50);
  });
}

/** 공간을 바꾸는 키인가 — F9·Shift+F9. 공간이 하나면 아니다 (터미널에서는 셸의 것) */
export const isSpaceKey = (e) => !!space && e.key === 'F9' && !e.ctrlKey && !e.metaKey && !e.altKey;

/** 그 키가 하는 일 (main.js — 다른 키보다 먼저) */
export function spaceKey(e) {
  if (e.shiftKey) toggleSplit();
  else switchSpace();
}

/**
 * 꽂힌 공간에서 앱이 받는 키 — 그 밖은 문서의 것이라 여기서 멈춘다 (덮인 문서가 고쳐지지 않게).
 * 프로젝트 탭·폴더·설정·도움말·문서 열기·명령 찾기·새로 고침·터미널·메모·한 일
 */
export function spaceStops(e) {
  if (!space || !(spaceOver() || box.contains(/** @type {Node} */ (e.target)))) return false;
  const mod = e.ctrlKey || e.metaKey;
  const key = e.key.toLowerCase();
  if (e.key === 'F1' || e.key === 'F5' || (mod && (e.code === 'Slash' || key === 'o' || key === 'p' || e.key === ',' || /^[1-9]$/.test(e.key)))) return false;
  if (mod && e.shiftKey && (key === 'w' || key === 'f' || key === 'e')) return false;
  if (e.altKey && !mod && (e.key === 'PageDown' || e.key === 'PageUp' || e.code === 'KeyM' || e.code === 'KeyW')) return false;
  if (e.key === 'Escape') return !document.querySelector('.overlay:not([hidden]), #lec-menu:not([hidden])');   // 열린 창·메뉴는 앱이 닫는다
  return true;
}

export function initSpaces() {
  if (!space) return;
  on('tab', ({ tab }) => {
    recall(tab);
    apply();
    if (spaceOver()) setTimeout(() => { if (spaceOver() && !document.querySelector('.overlay:not([hidden])')) space.focus(); });   // 탭을 고르면 초점도 보이는 쪽으로
  });
  on('tabs', apply);
  on('term-panel', () => requestAnimationFrame(place));
  on('term-place', () => requestAnimationFrame(apply));
  on('open', () => { if (spaceOver()) showSpace('doc', { focus: false }); });
  for (const ev of ['show-sidebar', 'parts', 'activity']) on(ev, () => { if (spaceOver()) showSpace('doc', { focus: false }); });
  watcher = new ResizeObserver(() => {
    if (!S.tab) return;
    if (S.tab.split && canSplit() !== root.classList.contains('space-split')) apply();
    else place();
  });
  watcher.observe($('#lec-main'));
  if ($('#lec-term')) watcher.observe($('#lec-term'));
  apply();
}
