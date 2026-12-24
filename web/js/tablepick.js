// 표 스타일 고르기 창 (D267): 표 우클릭 '표 스타일…'. 이름만 보고는 번호가 어떤 모양인지 모른다 — 그 표의 앞 몇 줄을 번호마다 작게 그려
// 나란히 보인다 (도해 고르기 창과 같은 방식 — diagrampick.js). 이 표만 바꿀지 이 문서의 표 모두를 바꿀지 고른다.
// 고르면 문서에 표시 줄 하나를 쓴다 — 쓰는 일은 lineedit 이 넘긴 save 가 한다 (한 줄 편집과 같은 저장 길, Ctrl+Z).

import { on, emit } from './store.js';
import { tableStyles, styleTable, isSum, TABLE_SAMPLE } from './tablestyles.js';
import { $, $$ } from './util.js';
import { html, setHtml } from './html.js';
import { t } from './i18n.js';

const ROWS = 5;   // 칸에 그리는 본문 행 (합계 행이 뒤에 있으면 하나 더)
const COLS = 6;

const box = () => $('#lec-tpick');
const grid = () => $('#lec-tpick-grid');
/** @type {{table: HTMLTableElement, own: number, all: number, base: number, others: number, save: (n: number | null, all: boolean, done: string) => void} | null} 지금 연 것 — 'table-pick' 의 값 */
let cur = null;
let whole = false;   // '이 문서의 표 모두'

const nameOf = (n) => `${n} ${tableStyles()[n - 1].name}`;
/** 고른 범위에서 지금 번호 */
const nowOf = (p) => (whole ? p.all || p.base : p.own || p.all || p.base);

/** 칸에 그릴 표 — 앞 몇 행과 (뒤에 있으면) 합계 행, 앞 몇 열. 화면의 자리·폭·id 는 뗀다 */
function sampleOf(table) {
  const copy = /** @type {HTMLTableElement} */ (table.cloneNode(true));
  const rows = [...copy.tBodies[0]?.rows ?? []];
  const sum = rows.findIndex((r, i) => i >= ROWS && isSum(r.cells[0]?.textContent));
  rows.forEach((r, i) => { if (i >= ROWS && i !== sum) r.remove(); });
  for (const row of copy.rows) while (row.cells.length > COLS) row.cells[COLS].remove();
  for (const el of [copy, ...copy.querySelectorAll('*')]) {
    for (const { name } of [...el.attributes]) if (/^(id|contenteditable|tabindex|title|href)$/.test(name) || name.startsWith('data-')) el.removeAttribute(name);
    el.classList.remove('lec-fit', 'lec-wide1', 'lec-pin', 'lec-words', 'lec-changed', 'lec-picked', 'lec-target');
    for (const v of ['--lec-w', '--lec-tw', '--lec-col1', '--lec-pin']) /** @type {HTMLElement} */ (el).style?.removeProperty(v);
  }
  return copy;
}

function draw() {
  const p = cur;
  if (!p) return;
  const now = nowOf(p);
  const keep = document.activeElement?.closest?.('#lec-tpick-grid');
  setHtml(grid(), tableStyles().map((s) => {
    const here = s.n === now;
    return html`<div class="dpick-card${here ? ' on' : ''}" role="option" tabindex="${here ? '0' : '-1'}" aria-selected="${here ? 'true' : 'false'}" data-n="${s.n}" title="${s.tip}">
      <div class="dpick-stage"><div class="md-body tpick-doc"><div class="table-wrap"></div></div></div><div class="dpick-name"><b>${s.n}</b> ${s.name}${here ? html`<i>${t('지금')}</i>` : ''}</div></div>`;
  }));
  for (const card of /** @type {HTMLElement[]} */ ($$('.dpick-card', grid()))) {
    const copy = sampleOf(p.table);
    card.querySelector('.table-wrap').append(copy);
    styleTable(copy, Number(card.dataset.n));
  }
  fit();
  const follow = $('#lec-tpick-follow');
  follow.hidden = !(whole ? p.all : p.own);
  follow.textContent = !whole && p.all ? t('문서의 기본 따르기 (지금 {n})', { n: nameOf(p.all) }) : t('설정 따르기 (지금 {n})', { n: nameOf(p.base) });
  $('#lec-tpick-note').textContent = whole && p.others ? t('따로 고른 표 {n}개는 그대로 둡니다', { n: p.others }) : '';
  tip($('.dpick-card.on', grid()));
  if (keep) /** @type {HTMLElement} */ ($('.dpick-card.on', grid())).focus();
}

/** 칸에 맞게 줄인다 — 폭에 맞추고, 칸의 높이는 그 가운데 가장 큰 것에 (너무 높으면 높이에 맞춰 더 줄인다). 크게는 늘리지 않는다 */
function fit() {
  const docs = /** @type {HTMLElement[]} */ ($$('.tpick-doc', grid()));
  if (!docs.length) return;
  const PAD = 16;
  const width = /** @type {HTMLElement} */ (docs[0].parentElement).clientWidth - PAD;
  const size = docs.map((d) => [d.offsetWidth, d.offsetHeight]);   // transform 은 이 값을 바꾸지 않는다
  const tall = Math.max(...size.map(([w, h]) => h * Math.min(1, width / w)));
  const height = Math.max(84, Math.min(tall, window.innerHeight * 0.3));
  grid().style.setProperty('--dpick-h', `${Math.ceil(height + PAD)}px`);
  docs.forEach((d, i) => {
    const [w, h] = size[i];
    const k = Math.min(1, width / w, height / h);
    d.style.transform = `translate(${((width + PAD - w * k) / 2).toFixed(1)}px, ${((height + PAD - h * k) / 2).toFixed(1)}px) scale(${k.toFixed(3)})`;
  });
}

function tip(card) {
  if (!card) return;
  const s = tableStyles()[Number(card.dataset.n) - 1];
  $('#lec-tpick-tip').textContent = `${s.n} ${s.name} — ${s.tip}`;
}

function openPick(p) {
  cur = p;
  whole = false;
  /** @type {HTMLInputElement} */ ($('#lec-tpick input[value="one"]')).checked = true;
  box().hidden = false;
  draw();
  /** @type {HTMLElement} */ ($('.dpick-card.on', grid())).focus();
}

export function closeTablePick() {
  if (!box() || box().hidden) return false;
  box().hidden = true;
  grid().replaceChildren();
  cur = null;
  return true;
}

function choose(n) {
  const p = cur;
  if (!p) return;
  closeTablePick();
  if (n === (whole ? p.all : p.own) && !(whole && p.own)) return;   // 이미 그 번호가 적혀 있다
  const { name } = tableStyles()[n - 1];
  p.save(n, whole, whole ? t('이 문서의 표 모두 — 표 스타일 {n} {name}. Ctrl+Z 로 되돌립니다', { n, name }) : t('표 스타일 {n} — {name}. Ctrl+Z 로 되돌립니다', { n, name }));
}

/** 칸 사이를 키로 — ← → 하나씩, ↑ ↓ 한 줄씩, Home·End */
function move(card, key) {
  const all = /** @type {HTMLElement[]} */ ($$('.dpick-card', grid()));
  const cols = getComputedStyle(grid()).gridTemplateColumns.split(' ').filter(Boolean).length || 1;
  const i = all.indexOf(card);
  const step = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols }[key];
  const j = key === 'Home' ? 0 : key === 'End' ? all.length - 1 : Math.max(0, Math.min(all.length - 1, i + step));
  for (const c of all) c.setAttribute('tabindex', c === all[j] ? '0' : '-1');
  all[j].focus();
  tip(all[j]);
}

export function initTablePick() {
  on('table-pick', openPick);
  const cardOf = (e) => /** @type {HTMLElement} */ (/** @type {HTMLElement} */ (e.target).closest?.('.dpick-card'));
  grid().addEventListener('click', (e) => { const card = cardOf(e); if (card) choose(Number(card.dataset.n)); });
  grid().addEventListener('mouseover', (e) => tip(cardOf(e)));
  grid().addEventListener('focusin', (e) => tip(cardOf(e)));
  grid().addEventListener('keydown', (e) => {
    const card = cardOf(e);
    if (!card) return;
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault();
      choose(Number(card.dataset.n));
    } else if (['ArrowRight', 'ArrowLeft', 'ArrowDown', 'ArrowUp', 'Home', 'End'].includes(e.key)) {
      e.preventDefault();
      move(card, e.key);
    }
  });
  $('#lec-tpick-scope').addEventListener('change', (e) => {
    whole = /** @type {HTMLInputElement} */ (e.target).value === 'all';
    draw();
  });
  $('#lec-tpick-follow').addEventListener('click', () => {
    const p = cur;
    if (!p) return;
    closeTablePick();
    p.save(null, whole, t('표시를 지웠습니다 — 기본으로 그립니다'));
  });
  $('#lec-tpick-samples').addEventListener('click', () => {
    closeTablePick();
    emit('open-sample', TABLE_SAMPLE);
  });
  $('#lec-tpick-default').addEventListener('click', () => {
    closeTablePick();
    emit('open-settings', 'view');
  });
  $('#lec-tpick-close').addEventListener('click', closeTablePick);
  window.addEventListener('resize', () => { if (!box().hidden) fit(); });
  box().addEventListener('click', (e) => { if (e.target === box()) closeTablePick(); });   // 바깥을 누르면 닫기
}
