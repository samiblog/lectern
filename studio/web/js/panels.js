// 결과를 조각마다 제 틀에 (S15): 절(##) 하나가 틀 하나 — 제목 띠(이름 · 캡션 · 복사 · 보고서로)와 그 안의 표·차트·글. 문서처럼 이어 읽는 글이 아니라 조각을 골라 보는 화면이다.
// 무엇을 어떻게 놓을지는 꼴만 보고 정한다 (특정 분석의 이름을 적지 않는다 — studio/CLAUDE.md 3):
// - 모두 수인 한 줄짜리 표는 이름과 값의 짝으로. 바로 앞의 틀이 표로 끝나면 그 틀에 겹줄로 이어 붙인다 (계수표 아래의 적합 통계처럼 — 한 장이 된다).
// - 좁은 표와 차트는 폭이 되면 나란히.
// 표는 지우지 않고 감춰 둔다 — 몇째 표인지(보내기·출처)와 복사가 그대로 맞게.

import { html, setHtml } from '/static/js/html.js';
import { $$ } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { copyParts, tableData, tableSize } from '/static/js/tablecopy.js';

const NUMBER = /^[<>≤≥≈~]?\s*[-+−]?(?:\d[\d,]*)?\.?\d+(?:e[-+]?\d+)?\s*(?:%|\*{1,3})?$/i;
const isNumber = (text) => /^(?:|[-—–]|nan|inf)$/i.test(text) || NUMBER.test(text);
const PAIRS = 4;    // 이만큼은 있어야 짝으로 — 세 칸이면 표 한 줄이 더 짧다
const NARROW = 3;   // 이보다 열이 많지 않으면 좁은 틀

const make = (tag, className) => { const el = document.createElement(tag); el.className = className; return el; };
const words = (el) => (el?.textContent || '').replace(/\s+/g, ' ').trim();
const cellsOf = (row) => [...(row?.cells || [])].map(words);
/** 표·차트 — 표 안의 것은 빼고, 글에 나온 차례대로 */
const showsIn = (el) => /** @type {HTMLElement[]} */ ($$('table, pre.lec-chart', el).filter((x) => !x.parentElement.closest('table, pre.lec-chart')));
const holderOf = (x) => /** @type {HTMLElement} */ (x.closest('.lec-exhibit') || x.closest('.table-wrap') || x);

/** 수의 열은 오른쪽으로 — 코어는 5.39e-04 같은 꼴을 수로 세지 않는다. 첫 열은 줄의 이름이다 */
function alignNumbers(table) {
  if (table.tagName !== 'TABLE' || !table.tBodies[0]) return;
  const rows = [...table.tBodies[0].rows].slice(0, 60).map(cellsOf);
  [...(table.tHead?.rows[0]?.cells || [])].forEach((_, i) => {
    if (!i || !rows.some((r) => r[i]) || !rows.every((r) => isNumber(r[i] || ''))) return;
    for (const r of table.rows) r.cells[i]?.classList.add('num');
  });
}

/** 한 줄짜리 표면 이름과 값의 짝. all: 첫 칸까지 모두 수 (아니면 첫 칸은 무엇의 값인지) */
function pairsOf(table) {
  if (table.tagName !== 'TABLE' || table.tHead?.rows.length !== 1 || table.tBodies.length !== 1 || table.tBodies[0].rows.length !== 1) return null;
  const names = cellsOf(table.tHead.rows[0]);
  const values = cellsOf(table.tBodies[0].rows[0]);
  if (names.length < PAIRS || names.length !== values.length || !values.slice(1).every(isNumber)) return null;
  return { list: names.map((name, i) => ({ name, value: values[i] })), all: isNumber(values[0]) };
}

const pairsHtml = (list) => html`<dl class="eq-pairs">${list.map((x) => html`<div><dt>${x.name}</dt><dd>${x.value}</dd></div>`)}</dl>`;

/** 결과의 앞글을 대신하는 짝들 (equion 의 facts) */
const factsHtml = (facts) => html`<dl class="eq-facts">${facts.map((f) => html`<div><dt>${f.label}</dt><dd>${f.code ? html`<code>${f.value}</code>` : f.value}</dd></div>`)}</dl>`;

/**
 * 그려 넣은 결과(box)를 틀로 나눈다 — 차트를 그리기 전에 (틀의 폭으로 그리게).
 * @param {HTMLElement} box
 * @param {{count?: number, facts?: {label: string, value: string, code?: boolean}[] | null}} [options] count: 글(md)에서 센 표·차트의 수 — 화면의 것과 같을 때만 보내기 단추를 단다.
 *   facts: 앞글 대신 보일 짝들 — 빈 목록이면 앞글을 감춘다, 없으면 앞글 그대로
 */
export function arrange(box, { count = 0, facts = null } = {}) {
  const shows = showsIn(box);
  const named = shows.length === count;
  shows.forEach(alignNumbers);
  const lead = make('div', 'eq-lead');
  const grid = make('div', 'eq-panels');
  /** @type {{el: HTMLElement, head: HTMLElement, body: HTMLElement, title: HTMLElement | null, loose: boolean}[]} */
  const list = [];
  const add = (title, loose) => {
    const el = make('section', 'eq-panel');
    const head = make('header', 'eq-panel-head');
    const body = make('div', 'eq-panel-body');
    if (title) head.append(title);
    el.append(head, body);
    const p = { el, head, body, title, loose };
    list.push(p);
    return p;
  };
  for (const k of /** @type {HTMLElement[]} */ ([...box.children])) {
    if (k.tagName === 'H1') continue;
    if (k.tagName === 'H2') { add(k, false); continue; }
    const now = list.at(-1);
    if (now && !now.loose) now.body.append(k);
    else if (showsIn(k).length || k.matches('table, pre.lec-chart')) add(null, true).body.append(k);   // 절 없이 바로 나온 표 — 캡션이 제목이다
    else (now ? now.body : lead).append(k);
  }
  const kept = [];
  for (const p of list) {
    const mine = showsIn(p.body);
    const caps = $$('.lec-caption', p.body).map(words);
    const pairs = mine.length === 1 ? pairsOf(mine[0]) : null;
    const before = kept.at(-1);
    if (pairs) {
      const holder = holderOf(mine[0]);
      const dl = make('div', 'eq-pairs-box');
      setHtml(dl, pairsHtml(pairs.list));
      holder.before(dl);
      for (const x of $$('.lec-source', holder)) holder.before(x);   // 표에 붙은 주·자료는 남긴다
      holder.hidden = true;
    }
    if (pairs?.all && before && before.shows.at(-1)?.tagName === 'TABLE' && !before.last) {
      const part = make('div', 'eq-join');
      part.append(...p.body.childNodes);
      before.body.append(part);
      before.names.push(...(p.title ? [words(p.title)] : []));
      before.caps.push(...caps);
      before.shows.push(...mine);
      before.last = true;
      continue;
    }
    kept.push({ ...p, shows: mine, caps, names: p.title ? [words(p.title)] : [], pairs: !!pairs, last: !!pairs });
  }
  for (const p of kept) {
    const [one] = p.shows;
    if (!p.title) { p.title = make('h2', ''); p.head.append(p.title); }
    const alone = p.shows.length === 1 || p.last;   // 표·차트가 하나이거나 이어 붙인 것 — 캡션을 띠로 올린다
    const cap = alone ? p.caps.join(' · ') : '';
    p.title.className = 'eq-panel-title';
    p.title.textContent = p.names.join(' · ') || cap || (one?.tagName === 'TABLE' ? t('표') : t('차트'));
    const note = make('small', '');
    note.textContent = p.names.length ? cap : '';
    note.title = cap;
    p.head.append(note);
    if (alone) for (const c of $$('.lec-caption', p.body)) c.hidden = true;
    if (one && named) {
      const acts = make('span', 'eq-panel-acts');
      setHtml(acts, html`<button type="button" data-act="panel-copy" title="${t('이 조각의 값 복사 — 엑셀에 붙이면 칸이 나뉩니다')}">${t('복사')}</button><button type="button" class="st-grip" draggable="true" data-items="${p.shows.map((x) => shows.indexOf(x)).join(' ')}" title="${t('끌어서 옆의 보고서에 놓기 — 누르면 보낼 곳')}">${t('보고서로')}</button>`);
      p.head.append(acts);
    }
    const cols = one?.tagName === 'TABLE' ? cellsOf(/** @type {HTMLTableElement} */ (one).rows[0]).length : 0;
    const shape = !one ? 'text' : p.shows.length > 1 && p.last ? 'sheet' : p.pairs || p.shows.length > 1 ? 'wide' : !cols ? 'chart' : cols <= NARROW ? 'narrow' : 'table';
    p.el.classList.add(`is-${shape}`);
    if (shape === 'table') p.el.style.setProperty('--cols', String(cols));
  }
  if (facts) {
    const dl = make('div', 'eq-facts-box');
    setHtml(dl, facts.length ? factsHtml(facts) : '');
    const sheet = facts.length && kept[0]?.shows.length > 1 && kept[0].last;   // 한 장으로 이어진 결과면 그 맨 위에
    if (sheet) kept[0].body.prepend(dl);
    lead.replaceChildren(...(facts.length && !sheet ? [dl] : []));
  }
  grid.append(...kept.map((p) => p.el));
  if (lead.childNodes.length) box.append(lead);
  if (kept.length) box.append(grid);
}

/** 틀의 '복사' — 표는 표로, 차트는 그린 값으로 */
export function copyPanel(button) {
  const panel = button.closest('.eq-panel');
  const tables = /** @type {HTMLTableElement[]} */ (showsIn(panel).filter((x) => x.tagName === 'TABLE'));
  if (tables.length) {
    const data = tables.map(tableData);
    copyParts({ 'text/plain': data.map((d) => d.tsv).join('\n\n'), 'text/html': data.map((d) => d.html).join('<br>') }, tables.map((x) => `${t('표')} ${tableSize(x)}`).join(' · '));
  } else /** @type {HTMLElement | null} */ (panel.querySelector('.lec-chart-tools [data-act=copy]'))?.click();
}

// ---- 보기 · 할 일의 줄 --------------------------------------------------------------------

/** 줄에 드는 단추만 보이고 나머지는 '더 보기' 뒤로 — 보고 있는 것은 늘 보인다 */
export function fitRow(row) {
  const more = /** @type {HTMLElement | null} */ (row.querySelector(':scope > .eq-over-btn'));
  const all = /** @type {HTMLElement[]} */ ([...row.children].filter((x) => x !== more));
  const room = row.clientWidth;
  if (!more || !room) return;   // 가려진 창 — 볼 때 다시 온다
  for (const b of all) b.classList.remove('over');
  more.hidden = true;
  const widths = all.map((b) => b.offsetWidth);
  if (widths.reduce((sum, w) => sum + w, 0) <= room) return;
  more.hidden = false;
  more.textContent = t('더 보기 {n} ▾', { n: all.length });
  const on = all.findIndex((b) => b.classList.contains('on'));
  let left = room - more.offsetWidth - (on < 0 ? 0 : widths[on]);
  let full = false;
  let hid = 0;
  all.forEach((b, i) => {
    if (i === on) return;
    full ||= widths[i] > left;
    if (full) { b.classList.add('over'); hid += 1; } else left -= widths[i];
  });
  more.textContent = t('더 보기 {n} ▾', { n: hid });
}

const seenWidth = new WeakMap();
const watcher = new ResizeObserver((list) => {
  for (const { target } of list) {
    const row = /** @type {HTMLElement} */ (target);
    if (seenWidth.get(row) === row.clientWidth) continue;
    seenWidth.set(row, row.clientWidth);
    fitRow(row);
  }
});
/** 폭이 바뀔 때마다 줄을 다시 맞춘다 */
export const watchRow = (row) => watcher.observe(row);
