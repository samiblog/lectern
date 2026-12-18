// 팝업 메뉴, 확대 보기(라이트박스)

import { S, emit } from './store.js';
import { html, setHtml } from './html.js';
import { $ } from './util.js';
import { t } from './i18n.js';

// ---- 팝업 메뉴 -------------------------------------------------------------

/**
 * 메뉴 묶음을 구분선으로 잇는다 (빈 묶음은 뺀다). 묶음의 차례는 어느 메뉴나 같다 (D91 → D248):
 * 대상 고유 동작 → 고치기 → AI 로 보내기·복사 → 담기 → 보기 → 더 보기 ▸ → 위험한 동작.
 * 한 메뉴는 열두 줄 안쪽 (D248 — 넘치면 드문 것을 '더 보기' 로)
 * @param {MenuItem[][]} groups
 * @returns {MenuItem[]}
 */
export const menuGroups = (...groups) => groups.filter((g) => g?.length).flatMap((g, i) => (i ? ['-', ...g] : g));

/**
 * '더 보기 ▸' (D248): 드문 항목을 옆으로 펼치는 하위 메뉴 하나로. 묶음은 menuGroups 처럼 구분선으로 잇는다.
 * 비었으면 빈 배열 — menuGroups 에 그대로 넘긴다
 * @param {MenuItem[][]} groups
 * @returns {MenuItem[]}
 */
export function moreItems(...groups) {
  const sub = menuGroups(...groups);
  return sub.some((it) => typeof it === 'object' && 'label' in it) ? [{ label: t('더 보기'), sub, action: () => {} }] : [];
}

let menuItems = [];
let subItems = [];      // 옆으로 펼친 하위 메뉴의 항목 (D248)
let subAt = -1;         // 하위 메뉴를 연 항목의 번호 (메인 메뉴)
let subTimer = 0;
let onMenuClose = null;
let heldTerm = null;   // 메뉴가 열린 동안 누르고 있는 숫자 1~5 → 터미널 번호(0 부터) — 숫자+누르기로 그 터미널에 보낸다 (D137)

const isItem = (it) => typeof it === 'object' && it !== null && 'label' in it;

function menuItemHtml(it, i) {
  if (it === '-') return html`<div class="menu-sep" role="separator"></div>`;
  if (it.header) return html`<div class="menu-head">${it.header}</div>`;
  if (it.chips) {   // 한 줄에 칸 여럿 — 서식·형광펜·글자색 (D248)
    return html`<div class="menu-chips" role="group" aria-label="${it.label}"><span class="menu-chips-name">${it.label}</span>${it.chips.map((c, j) => html`<button role="menuitem" class="${`menu-chip${c.swatch ? ` sw-${c.swatch}` : ''}`}" data-i="${i}" data-c="${j}" title="${c.tip ? `${c.label} — ${c.tip}` : c.label}" aria-label="${c.label}">${c.text ?? ''}</button>`)}${it.hint ? html`<small>${it.hint}</small>` : ''}</div>`;
  }
  const cls = [it.icon ? 'with-icon' : '', it.sub ? 'has-sub' : ''].filter(Boolean).join(' ');
  const attrs = html`${cls ? html` class="${cls}"` : ''}${it.current ? html` aria-current="true"` : ''}${it.sub ? html` aria-haspopup="menu" aria-expanded="false"` : ''}`;
  const main = html`<button role="menuitem" data-i="${i}"${attrs}${it.tip ? html` title="${it.tip}"` : ''}>${it.icon || ''}<span>${it.label}</span>${it.hint ? html`<small>${it.hint}</small>` : ''}${it.sub ? html`<i class="menu-arrow" aria-hidden="true">▸</i>` : ''}</button>`;
  if (it.side) {   // 오른쪽의 곁단추 — 문서 점검의 '고치기' (D190)
    return html`<div class="menu-row">${main}<button role="menuitem" class="menu-side" data-side="${i}"${it.side.tip ? html` title="${it.side.tip}"` : ''}>${it.side.label}</button></div>`;
  }
  return main;
}

/** items: [{label, hint?, tip?, action, icon?, current?, sub?, chips?}], {header}(누를 수 없는 머리말) 또는 '-'(구분선). hint 는 오른쪽의 단축키, tip 은 마우스를 올리면 보이는 설명. onClose 는 메뉴가 닫힐 때.
 * icon: 앞에 둘 아이콘 HTML (icons.js — 한 줄에 아이콘·이름·흐린 hint), current: 지금 고른 것 (강조 — 열린 문서 탭 목록, D67)
 * @param {number} x
 * @param {number} y
 * @param {MenuItem[]} items
 * @param {(() => void) | null} [onClose]
 *
 * sub: 옆으로 펼치는 하위 메뉴의 항목 (또는 그것을 돌려주는 함수 — 펼칠 때 짓는다). 마우스를 올리거나 → 로 연다 (D248 — '더 보기 ▸' 는 moreItems)
 * chips: 한 줄에 칸 여럿 [{label, tip?, text?, swatch?, action}] — 서식·형광펜·글자색 (D248). label 은 줄의 이름
 * side: {label, tip?, action} — 그 항목 옆의 곁단추 (문서 점검의 '고치기' — D190)
 * send: 터미널에 보내는 항목 ('{ai}로 보내기' — aitool.sendItem, D248) — 원격에서 터미널이 꺼져 있으면 뺀다
 * pc: 집 PC 의 화면·클립보드에 닿는 항목 (탐색기·외부 편집기·파일 복사) — 원격 모드(D229)에서는 뺀다 */
export function showMenu(x, y, items, onClose = null) {
  const menu = $('#lec-menu');
  hideMenu();
  items = forHere(items);
  if (S.mode === 'remote' && !items.some(isItem)) return;   // 원격에서 다 빠졌으면 띄우지 않는다
  menuItems = items;
  onMenuClose = onClose;
  setHtml(menu, items.map(menuItemHtml));
  menu.hidden = false;
  const { innerWidth: w, innerHeight: h } = window;
  const r = menu.getBoundingClientRect();
  menu.style.left = `${Math.max(8, Math.min(x, w - r.width - 8))}px`;
  menu.style.top = `${Math.max(8, Math.min(y, h - r.height - 8))}px`;
  menu.querySelector('button')?.focus();
}

/** 원격 모드(D229)면 pc 항목을 빼고(터미널이 꺼져 있으면 send 항목도), 남은 구분선을 정리한다 (앞·뒤·겹친 것). 하위 메뉴도 */
function forHere(items) {
  if (S.mode !== 'remote') return items;
  const term = !!S.remote?.terminal;
  /** @type {MenuItem[]} */
  const out = [];
  for (const it of items) {
    if (isItem(it) && (it.pc || (!term && it.send))) continue;
    if (isItem(it) && Array.isArray(it.sub) && !forHere(it.sub).some(isItem)) continue;   // 하위 메뉴가 다 빠졌으면 그 항목도
    if (it === '-' && (!out.length || out[out.length - 1] === '-')) continue;
    out.push(it);
  }
  while (out[out.length - 1] === '-') out.pop();
  return out;
}

/** 하위 메뉴를 연다 (i: 메인 메뉴 항목의 번호). focus: 첫 항목에 초점 (키로 열 때) */
function openSub(i, focus = false) {
  clearTimeout(subTimer);
  const it = menuItems[i];
  if (!it?.sub) return;
  if (subAt === i) {
    if (focus) $('#lec-submenu button')?.focus();
    return;
  }
  closeSub();
  const list = forHere(typeof it.sub === 'function' ? it.sub() : it.sub);
  if (!list.some(isItem)) return;
  const menu = $('#lec-menu');
  const sub = $('#lec-submenu');
  const btn = menu.querySelector(`button[data-i="${i}"]`);
  subItems = list;
  subAt = i;
  setHtml(sub, list.map(menuItemHtml));
  sub.hidden = false;
  btn?.setAttribute('aria-expanded', 'true');
  btn?.classList.add('sub-open');
  const { innerWidth: w, innerHeight: h } = window;
  const m = menu.getBoundingClientRect();
  const b = btn?.getBoundingClientRect() ?? m;
  const r = sub.getBoundingClientRect();
  const right = m.right - 4;
  sub.style.left = `${right + r.width + 8 <= w ? right : Math.max(8, m.left - r.width + 4)}px`;   // 오른쪽에 자리가 없으면 왼쪽에
  sub.style.top = `${Math.max(8, Math.min(b.top - 5, h - r.height - 8))}px`;
  if (focus) sub.querySelector('button')?.focus();
}

/** 하위 메뉴를 닫는다. 닫았으면 true */
function closeSub() {
  clearTimeout(subTimer);
  const sub = $('#lec-submenu');
  if (!sub || sub.hidden) return false;
  sub.hidden = true;
  subItems = [];
  const btn = $('#lec-menu').querySelector('button.sub-open');
  btn?.setAttribute('aria-expanded', 'false');
  btn?.classList.remove('sub-open');
  subAt = -1;
  return true;
}

export function hideMenu() {
  const menu = $('#lec-menu');
  if (menu.hidden) return false;
  closeSub();
  menu.hidden = true;
  menuItems = [];
  setHeld(null);
  const done = onMenuClose;
  onMenuClose = null;
  done?.();
  return true;
}

// ---- 확대 보기 ---------------------------------------------------------------

export function openLightbox(node) {
  const box = $('#lec-lightbox');
  node.classList.add('lb-content');
  if (node.tagName.toLowerCase() === 'svg') {
    node.removeAttribute('width');
    node.removeAttribute('height');
    node.style.maxWidth = 'none';
    node.style.width = '92vw';
    node.style.height = '86vh';
  }
  box.replaceChildren(node);
  box.hidden = false;
}

export function closeLightbox() {
  const box = $('#lec-lightbox');
  if (box.hidden) return false;
  box.hidden = true;
  box.replaceChildren();
  return true;
}

/** 누르고 있는 숫자를 메뉴 위에 보인다 ('→ 3번 터미널') */
function setHeld(n) {
  heldTerm = n;
  const menu = $('#lec-menu');
  menu.classList.toggle('term-held', n != null);
  if (n != null) menu.dataset.termHeld = t('→ {n}번 터미널', { n: n + 1 });
  else delete menu.dataset.termHeld;
}

const digitOf = (e) => (/^(?:Digit|Numpad)[1-5]$/.test(e.code) ? Number(e.code.at(-1)) - 1 : null);

export function initUi() {
  const menu = $('#lec-menu');
  const sub = $('#lec-submenu');
  /** 메뉴(메인·하위)의 누르기: 항목은 메뉴를 닫고 부른다. 하위 메뉴가 있는 항목은 연다 */
  const pressed = (e, items) => {
    const n = heldTerm;
    const side = e.target.closest('button[data-side]');
    if (side) {
      const item = items[+side.dataset.side];
      hideMenu();
      item?.side?.action();
      return;
    }
    const btn = e.target.closest('button[data-i]');
    if (!btn) return;
    const item = items[+btn.dataset.i];
    if (item?.sub && items === menuItems) {
      openSub(+btn.dataset.i, e.detail === 0);   // 키(Enter·Space)로 눌렀으면 첫 항목에 초점
      return;
    }
    const act = btn.dataset.c != null ? item?.chips?.[+btn.dataset.c]?.action : item?.action;
    hideMenu();
    // 숫자+누르기: 이 항목이 곧바로 터미널에 보내는 글은 그 번호로 (D137 — '{ai}로 보내기'·요청 글 등)
    if (n != null) emit('term-target', n);
    try {
      act?.();
    } finally {
      if (n != null) emit('term-target', null);
    }
  };
  menu.addEventListener('click', (e) => pressed(e, menuItems));
  sub.addEventListener('click', (e) => pressed(e, subItems));
  // 마우스를 올리면 하위 메뉴를 열고, 다른 항목으로 가면 조금 뒤에 닫는다 (비스듬히 하위 메뉴로 가는 동안 닫히지 않게)
  menu.addEventListener('mouseover', (e) => {
    const btn = e.target.closest('button[data-i]');
    if (!btn) return;
    const i = +btn.dataset.i;
    clearTimeout(subTimer);
    if (menuItems[i]?.sub) subTimer = window.setTimeout(() => openSub(i), 140);
    else if (subAt >= 0) subTimer = window.setTimeout(closeSub, 260);
  });
  sub.addEventListener('mouseover', () => clearTimeout(subTimer));
  // 메뉴가 열린 동안의 숫자 키 (메뉴가 초점을 가진다 — 문서의 숫자 키(D128)로 가지 않는다)
  document.addEventListener('keydown', (e) => {
    if (menu.hidden || e.ctrlKey || e.altKey || e.metaKey || digitOf(e) == null) return;
    e.preventDefault();
    if (!e.repeat) setHeld(digitOf(e));
  }, true);
  document.addEventListener('keyup', (e) => { if (digitOf(e) === heldTerm) setHeld(null); }, true);
  /** ↑·↓ 는 그 메뉴 안에서 돌고, 칸이 여럿인 줄(chips)에서는 ←·→ 로 칸을 옮긴다 */
  const step = (box, e) => {
    const btns = [...box.querySelectorAll('button')];
    const i = btns.indexOf(/** @type {HTMLButtonElement} */ (document.activeElement));
    btns[(i + (e.key === 'ArrowDown' || e.key === 'ArrowRight' ? 1 : -1) + btns.length) % btns.length]?.focus();
  };
  menu.addEventListener('keydown', (e) => {
    const btn = /** @type {HTMLElement} */ (document.activeElement)?.closest?.('button[data-i]');
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      step(menu, e);
    } else if (e.key === 'ArrowRight' && btn && menuItems[+btn.dataset.i]?.sub) {
      e.preventDefault();
      openSub(+btn.dataset.i, true);
    } else if ((e.key === 'ArrowRight' || e.key === 'ArrowLeft') && btn?.dataset.c != null) {
      e.preventDefault();
      step(menu, e);
    }
  });
  sub.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      step(sub, e);
    } else if (e.key === 'ArrowLeft' || e.key === 'Escape') {   // 한 단계만 닫는다 (Esc 도 — main.js 의 Esc 로 가지 않게)
      e.preventDefault();
      e.stopPropagation();
      const back = menu.querySelector('button.sub-open');
      closeSub();
      /** @type {HTMLElement | null} */ (back)?.focus();
    }
  });
  document.addEventListener('mousedown', (e) => {
    if (!menu.hidden && !menu.contains(/** @type {Node} */ (e.target)) && !sub.contains(/** @type {Node} */ (e.target))) hideMenu();
  });
  window.addEventListener('blur', () => {
    setHeld(null);
    hideMenu();
  });
  window.addEventListener('resize', hideMenu);
  $('#lec-lightbox').addEventListener('click', closeLightbox);
}
