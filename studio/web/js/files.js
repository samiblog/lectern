// 왼쪽 작업 파일 창 (S2): 이 프로젝트의 .equion 파일들과 그 안의 객체 — 시리즈 · 그룹 · 식 · 모형 …의 묶음. EViews 의 workfile 창이 하는 일이다.
// 변수(시리즈)는 이름만 여러 열로 촘촘히, 만든 것(식·모형…) 아래에 (S11).
// 누르면 고르고 미리보기 창에 보인다 (S16 — Ctrl 더하기 · Shift 사이 모두는 고르기만). 두 번 누르거나 Enter 면 창으로 연다 — 여럿이면 함께 보는 창 하나. 오른쪽 메뉴는 고른 것으로 할 일 (equion 의 verbs).
// 여는 일은 windows.js 가 — 이 모듈은 setOpener 로 받은 함수를 부른다.

import { html, setHtml } from '/static/js/html.js';
import { S, emit } from '/static/js/store.js';
import { showMenu, menuGroups, moreItems } from '/static/js/ui.js';
import { sendRowKey } from '/static/js/tree.js';
import { aiName } from '/static/js/aitool.js';
import { $$, toast, copyText, debounce, keepFocus, screenRect } from '/static/js/util.js';
import { t } from '/static/js/i18n.js';
import { engineInfo, stateOf, call, loadList, loadOutline, askPrompt } from './engine.js';
import { PLAIN, byName, filterSections, nameGrid, orderSections, rangeNames, aliveNames, splitVerbs } from './data.js';
import { iconOf, inkOf, verbLabel } from './blocks.js';
import { part, save, filesShown, toggleFiles } from './frame.js';
import { longNow } from './work.js';

/** 창을 여는 함수들 (windows.js) — open(tab, path, names, {act, side, peek}), pathOf(): 지금 창의 파일, changed(tab, path): 밖에서 고쳤다, gone(tab, path) */
let host = /** @type {any} */ (null);
export const setOpener = (h) => { host = h; };

const list = () => part('.st-list');
const filterBox = () => /** @type {HTMLInputElement} */ (part('.st-filter input'));
const filterWord = () => (filterBox()?.value || '').trim().toLowerCase();

// ---- 그리기 ---------------------------------------------------------------------------

function fileRow(f, st) {
  const open = st.open.has(f.path);
  const tip = [f.title, f.path, f.revision != null ? t('고친 차례 {n}', { n: f.revision }) : ''].filter(Boolean).join('\n');
  return html`<div class="row st-file" role="treeitem" tabindex="-1" data-eq="${f.path}" aria-expanded="${open ? 'true' : 'false'}" style="--d:0" title="${tip}"><span class="caret${open ? ' open' : ''}" data-toggle aria-hidden="true"></span><svg class="ficon" aria-hidden="true"><use href="#i-file"/></svg><span class="label">${f.path}</span></div>`;
}

const STALE = () => t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 하면 맞습니다');

/** 객체 하나의 행 — plain 이면 이름판의 칸(이름만), 아니면 아이콘·이름·한 줄 설명 */
function objRow(f, x, plain) {
  const tip = [x.label || x.name, x.info, x.stale ? STALE() : ''].filter(Boolean).join('\n');
  const old = x.stale ? html`<span class="eq-stale">${plain ? '' : t('낡음')}</span>` : '';
  return html`<div class="row st-obj${x.stale ? ' stale' : ''}" role="treeitem" tabindex="-1" data-eq="${f.path}" data-obj="${x.name}" title="${tip}">${plain ? ''
    : html`<svg class="ficon ${inkOf(iconOf(x.icon))}" aria-hidden="true"><use href="#${iconOf(x.icon)}"/></svg>`}<span class="label">${x.label || x.name}</span>${plain ? '' : html`<span class="st-info">${x.info || ''}</span>`}${old}</div>`;
}

/**
 * 묶음(식·모형·시리즈…)마다 접고 펼치는 행과 그 객체. 거르는 말이 있으면 맞는 것만, 접힌 묶음도 펼쳐서.
 * 만든 것이 먼저이고 변수(시리즈·풀이 결과)는 아래에, 이름만 여러 열로 촘촘히 (S11 — 사람이 고르면 설명과 함께 한 줄에 하나)
 */
function objectRows(f, st) {
  const o = st.outlines.get(f.path);
  if (!o) return html`<div class="row st-wait" style="--d:1"><span class="caret-space"></span><span class="label">${t('읽는 중…')}</span></div>`;
  const secs = filterSections(o.sections, filterWord());
  const found = !!filterWord() && secs.length > 0;
  return orderSections(found ? secs : o.sections).map((s) => {
    const plain = PLAIN.has(s.kind);
    const open = found || secOpen(st, f.path, s);
    const head = html`<div class="row st-sec" role="treeitem" tabindex="-1" data-eq="${f.path}" data-sec="${s.kind}" aria-expanded="${open ? 'true' : 'false'}" style="--d:1" title="${[s.tip, o.select].filter(Boolean).join('\n')}"><span class="caret${open ? ' open' : ''}" aria-hidden="true"></span><span class="label">${s.label} <span class="eq-kind">${found ? s.items.length : s.count}</span></span>${plain ? html`<button type="button" class="icon-btn st-view" data-view tabindex="-1" title="${t('보는 법과 차례…')}" aria-label="${t('보는 법과 차례…')}"><svg aria-hidden="true"><use href="#${st.layout.info ? 'i-lines' : 'i-grid'}"/></svg></button>` : ''}</div>`;
    if (!open) return head;
    const items = plain && st.layout.byName ? byName(s.items) : s.items;
    const names = plain && !st.layout.info;
    return [head, html`<div class="${names ? 'st-names' : 'st-rows'}" role="group">${items.map((x) => objRow(f, x, names))}</div>`];
  });
}

const secKey = (path, kind) => `${path}\n${kind}`;
/** 묶음이 펼쳐져 있는지 — 사람이 접고 펼친 것이 먼저, 아니면 equion 이 접어 두라고 한 것(folded)만 접는다 */
const secOpen = (st, path, s) => st.secs.get(secKey(path, s.kind)) ?? !s.folded;

export function drawFiles() {
  const tab = S.tab;
  if (!list()) return;
  const info = part('.st-files-info');
  const say = (text) => { info.textContent = text; info.hidden = !text; };
  if (!tab || !engineInfo().ready) {
    say(tab ? engineInfo().problem || '' : t('프로젝트 폴더를 열면 그 안의 작업 파일이 보입니다'));
    setHtml(list(), '');
    return;
  }
  const st = stateOf(tab);
  const word = filterWord();
  // 펼친 파일은 그 안의 객체도 본다 — 맞는 것이 있으면 그 파일도 남는다
  const inside = (f) => st.open.has(f.path) && filterSections(st.outlines.get(f.path)?.sections, word).length > 0;
  const files = (st.files || []).filter((f) => !word || f.path.toLowerCase().includes(word) || (f.title || '').toLowerCase().includes(word) || inside(f));
  if (st.error) say(t('작업 파일을 읽지 못했습니다: {error}', { error: st.error }));
  else if (!st.files) say(t('읽는 중…'));
  else if (!st.files.length) say(t('이 폴더에 작업 파일(.equion)이 없습니다 — 위의 \'새 작업 파일\'로 만듭니다'));
  else if (word && !files.length) say(t('맞는 파일이 없습니다'));
  else say(engineInfo().newer ? t('따로 설치한 equion {v} 이 더 새 판입니다 — 여기서는 함께 든 {own} 을 씁니다. 새 Lectern Studio 가 나오면 올리세요', { v: engineInfo().newer, own: engineInfo().version || '' }) : '');
  keepPlace(() => {
    keepFocus(part('.st-files'), () => setHtml(list(), files.map((f) => html`<div role="group">${fileRow(f, st)}${st.open.has(f.path) ? objectRows(f, st) : ''}</div>`)));
    fitNames();
  });
  markCurrent();
  markPicked();
}

/** 다시 그려도 보던 자리 — 맨 위에 보이던 파일이나 객체가 같은 높이에 남게 (위에 새 식이 생기거나 폭이 바뀌어 줄이 달라져도) */
function keepPlace(draw) {
  const box = list();
  const rows = () => $$('.row[data-eq]:not(.st-sec)', box);
  const from = box.scrollTop;
  const top = box.getBoundingClientRect().top;
  const seen = from ? rows().find((r) => r.getBoundingClientRect().top >= top) : null;
  const y = seen?.getBoundingClientRect().top || 0;
  draw();
  const now = seen && rows().find((r) => r.dataset.eq === seen.dataset.eq && r.dataset.obj === seen.dataset.obj);
  box.scrollTop = now ? box.scrollTop + now.getBoundingClientRect().top - y : from;
}

const pen = document.createElement('canvas').getContext('2d');
const CELL = 11;   // 이름판 한 칸의 안쪽 여백과 테두리 (studio.css 의 .st-names .row)
const GAP = 3;     // 칸과 칸 사이

/** 이름의 폭을 재어 이름판의 열을 나누고, 설명과 함께 볼 때는 설명이 한 줄로 서게 이름 칸의 폭을 맞춘다. 창의 폭이 바뀔 때마다 */
function fitNames() {
  for (const box of /** @type {NodeListOf<HTMLElement>} */ (list().querySelectorAll('.st-names, .st-rows'))) {
    const labels = [.../** @type {NodeListOf<HTMLElement>} */ (box.querySelectorAll('.row .label'))];
    const css = getComputedStyle(box);
    const room = box.clientWidth - parseFloat(css.paddingLeft) - parseFloat(css.paddingRight);
    if (!labels.length || room <= 0) continue;
    pen.font = getComputedStyle(labels[0]).font;
    const widths = labels.map((x) => Math.ceil(pen.measureText(x.textContent).width) + 1);
    if (box.classList.contains('st-rows')) {
      const most = widths.slice().sort((a, b) => a - b)[Math.floor((widths.length - 1) * 0.9)];
      box.style.setProperty('--name', `${Math.min(most, Math.round(room * 0.45))}px`);
      continue;
    }
    const { cols, spans } = nameGrid(widths.map((w) => w + CELL + GAP), room + GAP);
    box.style.setProperty('--cols', String(cols));
    labels.forEach((x, i) => { x.parentElement.style.gridColumn = spans[i] > 1 ? `span ${spans[i]}` : ''; });
  }
}

/** 지금 창의 파일과 객체의 행을 강조 */
export function markCurrent() {
  const w = S.tab ? stateOf(S.tab).active : null;
  for (const r of $$('.row[data-eq]', list())) {
    const here = !!w && r.dataset.eq === w.path;
    r.classList.toggle('st-here', here && r.classList.contains('st-file'));
    r.classList.toggle('active', here && w.kind === 'object' && (r.dataset.obj ? w.names.includes(r.dataset.obj) : r.classList.contains('st-file') && !w.names.length));
  }
}

// ---- 고르기 — 한 파일 안에서. 고른 차례를 지킨다 ('식 추정(첫째가 목표)'처럼 equion 이 첫째를 본다) --------------------------

function pickNames(tab, path, names, anchor = names.at(-1) ?? null) {
  stateOf(tab).pick = { path, names, anchor };
  markPicked();
}

function markPicked() {
  const { path, names } = S.tab ? stateOf(S.tab).pick : { path: '', names: [] };
  for (const r of $$('.row[data-eq]', list())) {
    const mine = r.dataset.eq === path;
    const on = mine && (r.dataset.obj ? names.includes(r.dataset.obj) : r.classList.contains('st-file') && !names.length);
    r.classList.toggle('picked', on);
    if (!r.dataset.sec) r.setAttribute('aria-selected', on ? 'true' : 'false');
  }
  showAbout();
}

/** 창 아래의 한 칸 — 가리킨 것(없으면 고른 것)이 무엇인지 (S11). 이름판에는 이름만 있으므로 뜻·단위·기간은 여기서 읽는다 */
function showAbout(row = null) {
  const box = part('.st-about');
  const st = S.tab ? stateOf(S.tab) : null;
  const path = row?.dataset.eq || st?.pick.path || '';
  const o = st?.outlines.get(path);
  box.hidden = !st || ![...st.open].some((f) => st.outlines.has(f));
  if (!o || box.hidden) { setHtml(box, ''); return; }
  const names = row ? [row.dataset.obj].filter(Boolean) : st.pick.names;
  const items = o.sections.flatMap((s) => s.items);
  const x = names.length === 1 ? items.find((i) => i.name === names[0]) : null;
  if (x) setHtml(box, html`<b>${x.label || x.name}</b> ${x.info || ''}${x.stale ? html` · ${STALE()}` : ''}`);
  else if (names.length) setHtml(box, html`<b>${t('{n}개 고름', { n: names.length })}</b> ${names.join(' · ')}`);
  else setHtml(box, html`<b>${o.title || path}</b> ${String(o.head || '').replace(`${path} · `, '')}`);
}

/** 그 파일의 보이는 객체들 (Shift 로 고르는 범위) */
const shownNames = (path) => $$('.row.st-obj', list()).filter((r) => r.dataset.eq === path).map((r) => r.dataset.obj);

function togglePick(tab, path, name) {
  const p = stateOf(tab).pick;
  const names = p.path === path ? p.names : [];   // 다른 파일의 것이면 비우고 이것부터
  pickNames(tab, path, names.includes(name) ? names.filter((n) => n !== name) : [...names, name], name);
}

function rangePick(tab, path, name) {
  const p = stateOf(tab).pick;
  const anchor = p.path === path ? p.anchor : null;
  pickNames(tab, path, rangeNames(shownNames(path), anchor, name), anchor ?? name);
}

/** 고른 것 가운데 없어진 것을 뺀다 (터미널이나 '지우기' 가 지웠을 때) */
export function prunePick(tab, path) {
  const p = stateOf(tab).pick;
  if (p.path !== path) return;
  const names = aliveNames(p.names, stateOf(tab).outlines.get(path)?.sections);
  if (names.length !== p.names.length) stateOf(tab).pick = { path, names, anchor: names.includes(p.anchor) ? p.anchor : null };
}

// ---- 접고 펼치기 · 열기 -----------------------------------------------------------------

function toggleSection(tab, path, kind) {
  const st = stateOf(tab);
  const s = st.outlines.get(path)?.sections?.find((x) => x.kind === kind);
  if (!s || filterWord()) return;   // 거르는 동안은 맞는 것이 모두 펼쳐져 있다
  st.secs.set(secKey(path, kind), !secOpen(st, path, s));
  save(tab);
  drawFiles();
  $$('.row.st-sec', list()).find((r) => r.dataset.eq === path && r.dataset.sec === kind)?.scrollIntoView({ block: 'nearest' });   // 위에 붙어 있던 것을 접으면 그 자리에 남게
}

/** 변수 묶음의 보는 법과 차례 — 프로젝트마다 기억한다 (S11) */
function viewMenu(tab, path, kind, x, y) {
  const st = stateOf(tab);
  const l = st.layout;
  const set = (key, on) => () => { l[key] = on; save(tab); drawFiles(); };
  const names = $$('.row.st-obj', list()).filter((r) => r.dataset.eq === path && r.closest('[role=group]').previousElementSibling?.dataset.sec === kind).map((r) => r.dataset.obj);
  showMenu(x, y, menuGroups(
    [{ label: t('이름만 촘촘히'), current: !l.info, action: set('info', false) }, { label: t('설명과 함께'), current: l.info, action: set('info', true) }],
    [{ label: t('파일에 든 차례로'), current: !l.byName, action: set('byName', false) }, { label: t('이름 차례로'), current: l.byName, action: set('byName', true) }],
    names.length ? [{ label: t('모두 고르기 ({n}개)', { n: names.length }), action: () => pickNames(tab, path, names) }] : [],
  ));
}

/** 파일을 펼치거나 접는다. want 가 true 면 펼치기만 */
export function toggleFile(tab, path, want = !stateOf(tab).open.has(path)) {
  const st = stateOf(tab);
  if (want === st.open.has(path)) return;
  if (want) {
    st.open.add(path);
    if (!st.outlines.has(path)) loadOutline(tab, path).then(drawFiles, (e) => toast(e.message, 'error'));
  } else st.open.delete(path);
  save(tab);
  drawFiles();
}

let later = 0;   // 여럿 고른 것 가운데 하나를 눌렀다 — 두 번 누르기면 모두 함께 열고, 아니면 그것 하나만 남긴다

/** 하나만 고른 것을 미리보기 창에 (S16) — 초점은 목록에 남는다. 그사이 고른 것이 달라졌으면 하지 않는다 */
function peek(tab, path, name) {
  const p = stateOf(tab).pick;
  if (tab === S.tab && p.path === path && p.names.length === 1 && p.names[0] === name) host.open(tab, path, [name], { peek: true, focus: false });
}
const PEEK_REST = 250;   // 화살표로 지나가는 것까지 하나하나 그리지 않게 — 멈추면 보인다
let resting = 0;

function onClick(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row[data-eq]'));
  if (!row || !S.tab) return;
  const tab = S.tab;
  const path = row.dataset.eq;
  clearTimeout(later);
  clearTimeout(resting);
  row.focus({ preventScroll: true });
  const view = /** @type {HTMLElement} */ (e.target).closest('[data-view]');
  if (view) {
    const r = screenRect(view);
    viewMenu(tab, path, row.dataset.sec, r.left, r.bottom + 2);
    return;
  }
  if (row.dataset.sec) { if (e.detail < 2) toggleSection(tab, path, row.dataset.sec); return; }
  if (row.classList.contains('st-file')) {
    if (e.detail > 1) return;   // 두 번 누르기는 여는 것 — 접었다 펼쳤다 하지 않는다
    const p = stateOf(tab).pick;
    const again = p.path === path && !p.names.length;
    pickNames(tab, path, []);
    if (/** @type {HTMLElement} */ (e.target).closest('[data-toggle]') || !again || !stateOf(tab).open.has(path)) {
      toggleFile(tab, path, /** @type {HTMLElement} */ (e.target).closest('[data-toggle]') ? undefined : true);
    }
    return;
  }
  const name = row.dataset.obj;
  if (e.ctrlKey || e.metaKey) { togglePick(tab, path, name); return; }
  if (e.shiftKey) { rangePick(tab, path, name); return; }
  const p = stateOf(tab).pick;
  if (e.detail < 2 && p.path === path && p.names.length > 1 && p.names.includes(name)) later = window.setTimeout(() => { pickNames(tab, path, [name]); peek(tab, path, name); }, 350);
  else if (e.detail < 2) { pickNames(tab, path, [name]); peek(tab, path, name); }
}

/** 고른 것(행이 고른 것 가운데 하나면 고른 것 모두)을 연다 */
function openRow(row, side = false) {
  clearTimeout(resting);
  const tab = S.tab;
  const path = row.dataset.eq;
  const name = row.dataset.obj || '';
  const p = stateOf(tab).pick;
  host.open(tab, path, name && p.path === path && p.names.includes(name) ? p.names : name ? [name] : [], { side });
}

function onDblClick(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row[data-eq]'));
  if (!row || row.dataset.sec || !S.tab || /** @type {HTMLElement} */ (e.target).closest('[data-toggle]')) return;
  clearTimeout(later);
  openRow(row);
}

/**
 * ↑·↓ 로 갈 행 — 이름판(여러 열) 안에서는 보이는 줄로 한 줄 위아래, 가장 가까운 칸.
 * 묶음의 행은 위에 붙어 있을 수 있어 자리를 재지 않고 차례로 본다
 */
function lineTo(rows, row, dir) {
  const i = rows.indexOf(row);
  const near = rows[i + dir];
  const box = near?.closest('.st-names');
  if (!box || (dir > 0 && box !== row.closest('.st-names'))) return near;   // 이름판으로 내려가면 첫 칸
  const at = row.getBoundingClientRect();
  const from = row.closest('.st-names') ? at.left + 8 : box.getBoundingClientRect().left;   // 위로 이름판에 들어가면 끝줄의 첫 칸
  let best = null;
  let gap = Infinity;
  let line = null;
  for (let k = i + dir; rows[k]?.closest('.st-names') === box; k += dir) {
    const r = rows[k].getBoundingClientRect();
    if (row.closest('.st-names') === box && Math.abs(r.top - at.top) < 4) continue;   // 같은 줄
    line ??= r.top;
    if (Math.abs(r.top - line) >= 4) break;
    const d = Math.max(r.left - from, from - r.right, 0);
    if (d < gap) { gap = d; best = rows[k]; }
  }
  if (best) return best;
  let k = i + dir;
  while (rows[k]?.closest('.st-names') === box) k += dir;   // 끝줄이다 — 이름판 밖으로
  return rows[k];
}

/**
 * 목록의 키 — 문서 트리와 같게: ↑·↓·Home·End, → 펼치기·첫 항목, ← 접기·위 행, Enter 열기(고른 것 모두), Space 더하고 빼기,
 * 이름판(여러 열로 놓인 변수) 안에서는 ←·→ 가 옆 칸이고 첫 칸의 ← 가 묶음의 행이다.
 * Shift+↑·↓ 범위, Shift+→ 는 '@경로' 를 터미널로 (D195), 메뉴 키·Shift+F10 오른쪽 메뉴
 */
function onKey(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest?.('.row[data-eq]'));
  if (!row || !S.tab || e.isComposing) return;
  const tab = S.tab;
  const path = row.dataset.eq;
  const name = row.dataset.obj || '';
  const rows = $$('.row[data-eq]', list());
  const i = rows.indexOf(row);
  const done = () => { e.preventDefault(); e.stopPropagation(); };
  clearTimeout(resting);
  const go = (r) => {   // 옮겨 간 행을 고른다 — Enter 가 여는 것이 늘 눈에 보이게
    if (!r) return;
    r.focus({ preventScroll: true });
    r.scrollIntoView({ block: 'nearest' });
    if (!r.dataset.sec) pickNames(tab, r.dataset.eq, r.dataset.obj ? [r.dataset.obj] : []);
    const { eq, obj } = r.dataset;
    if (obj) resting = window.setTimeout(() => peek(tab, eq, obj), PEEK_REST);
  };
  const step = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
  const mod = e.ctrlKey || e.metaKey;
  if (e.key === 'ContextMenu' || (e.key === 'F10' && e.shiftKey)) {
    const r = screenRect(row);
    openMenu(row, r.left + (row.closest('.st-names') ? 4 : 40), r.bottom);
    done();
    return;
  }
  if (e.shiftKey && step && !mod && !e.altKey && name) {
    const next = lineTo(rows, row, step);
    if (stateOf(tab).pick.path !== path || !stateOf(tab).pick.anchor) pickNames(tab, path, [name]);
    if (next?.dataset.eq === path && next.dataset.obj) {
      next.focus({ preventScroll: true });
      next.scrollIntoView({ block: 'nearest' });
      rangePick(tab, path, next.dataset.obj);
    }
    done();
    return;
  }
  if (sendRowKey(e, path)) return;
  const side = row.closest('.st-names') ? (e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0) : 0;   // 이름판의 옆 칸
  const beside = side ? (rows[i + side]?.closest('.st-names') === row.closest('.st-names') ? rows[i + side] : null) : null;
  if (mod && (step || side) && !e.altKey && !e.shiftKey) {   // Ctrl+화살표 — 고른 것을 둔 채 자리만
    const r = step ? lineTo(rows, row, step) : beside;
    r?.focus({ preventScroll: true });
    r?.scrollIntoView({ block: 'nearest' });
    done();
    return;
  }
  if (mod && e.key === 'Enter' && !e.altKey && !e.shiftKey && !row.dataset.sec) { openRow(row, true); done(); return; }   // 지금 창 옆에 (S12)
  if (mod || e.altKey || e.shiftKey) return;
  const caret = !name;
  const open = row.getAttribute('aria-expanded') === 'true';
  const flip = () => (row.dataset.sec ? toggleSection(tab, path, row.dataset.sec) : toggleFile(tab, path));
  if (step) go(lineTo(rows, row, step) || row);
  else if (beside) go(beside);
  else if (side > 0) { /* 끝 칸 */ }
  else if (e.key === 'Home') go(rows[0]);
  else if (e.key === 'End') go(rows[rows.length - 1]);
  else if (e.key === 'ArrowRight') { if (caret && !open) flip(); else if (caret) go(rows[i + 1]); }
  else if (e.key === 'ArrowLeft') {
    if (caret && open) flip();
    else go(rows.slice(0, i).reverse().find((r) => (name ? r.dataset.sec : r.classList.contains('st-file'))));
  } else if (e.key === 'Enter') { if (row.dataset.sec) flip(); else openRow(row); }
  else if (e.key === ' ' && name) togglePick(tab, path, name);
  else return;
  done();
}

// ---- 오른쪽 메뉴 ------------------------------------------------------------------------

let menuSeq = 0;

/** 고른 것의 메뉴: 열기, equion 이 준 할 일('보기' · '할 일' — 길면 뒤의 것은 '더 보기'), 맡기기 · 경로 복사. 할 일이 없으면(섞어 골랐을 때) 그 까닭 */
export async function objectMenu(tab, path, names, x, y) {
  menuSeq += 1;
  const seq = menuSeq;
  let r;
  if (longNow(tab)) r = { items: [], message: t('계산하는 중 — 끝난 뒤에 할 일을 고를 수 있습니다') };   // 끝난 뒤에야 뜨는 메뉴는 엉뚱한 자리에 뜬다
  else try {
    r = await call(tab, 'verbs', { path, names });
  } catch (e) {
    r = { items: [], message: /** @type {any} */ (e).message };
  }
  if (seq !== menuSeq || tab !== S.tab) return;
  const item = (v) => ({ label: verbLabel(v), tip: v.tip || '', action: () => host.open(tab, path, names, { act: v.do }) });
  const beside = names.length && stateOf(tab).active;   // 옆에 열 창이 있을 때만 (S12)
  const { main, more } = splitVerbs(r.items || [], beside ? 8 : 9);   // 열기 · 맡기기 · 경로 복사와 함께 열두 줄 (D248)
  showMenu(x, y, menuGroups(
    [{ label: names.length > 1 ? t('{n}개를 함께 열기', { n: names.length }) : t('열기'), hint: 'Enter', action: () => host.open(tab, path, names) },
      ...(beside ? [{ label: t('지금 창 옆에 열기'), hint: 'Ctrl+Enter', action: () => host.open(tab, path, names, { side: true }) }] : [])],
    ...main.map((g) => g.map(item)),
    r.items?.length ? [] : r.message ? [{ header: r.message }] : [],
    moreItems(...more.map((g) => g.map(item))),
    [{ label: t('{ai} 에게 맡기기', { ai: aiName() }), tip: t('고른 것으로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)'), send: true, action: () => emit('term-paste', askPrompt(tab, path, names)) },
      { label: t('경로 복사'), action: () => copyText(path) }],
  ));
}

function openMenu(row, x, y) {
  const path = row.dataset.eq;
  if (row.dataset.sec) { if (PLAIN.has(row.dataset.sec)) viewMenu(S.tab, path, row.dataset.sec, x, y); return; }
  const name = row.dataset.obj || '';
  const p = stateOf(S.tab).pick;
  if (!name || p.path !== path || !p.names.includes(name)) pickNames(S.tab, path, name ? [name] : []);   // 고르지 않은 행이면 그것 하나만
  objectMenu(S.tab, path, stateOf(S.tab).pick.names, x, y);
}

// ---- 다시 읽기 ------------------------------------------------------------------------

/** 파일 목록을 다시 — 밖(터미널의 Claude 등)에서 고친 파일은 객체 목록과 열린 창도 */
export async function refreshList(tab = S.tab) {
  if (!tab || !engineInfo().ready) return;
  const st = stateOf(tab);
  const before = new Map((st.files || []).map((f) => [f.path, f.revision]));
  const files = await loadList(tab);
  if (st.error) { if (tab === S.tab) drawFiles(); return; }
  const changed = files.filter((f) => before.has(f.path) && before.get(f.path) !== f.revision).map((f) => f.path);
  const gone = [...before.keys()].filter((p) => !files.some((f) => f.path === p));
  for (const p of gone) { st.outlines.delete(p); st.open.delete(p); }
  await Promise.all([...new Set([...changed, ...[...st.open].filter((p) => !st.outlines.has(p) && files.some((f) => f.path === p))])]
    .map((p) => loadOutline(tab, p).then(() => prunePick(tab, p), () => st.outlines.delete(p))));
  for (const p of st.moved || []) if (!changed.includes(p) && files.some((f) => f.path === p)) changed.push(p);   // 창이 먼저 새것을 읽어 간 파일 — 고친 차례만 견주면 놓친다
  st.moved?.clear();
  if (tab === S.tab) drawFiles();
  for (const p of gone) host.gone(tab, p);
  for (const p of changed) host.changed(tab, p);
  if (gone.length || files.some((f) => !before.has(f.path))) host.listed(tab);   // 시작 화면의 목록
}
export const refreshSoon = debounce(() => refreshList(), 400);

/** 거르기 칸으로 (Ctrl+F) */
export function focusFilter() {
  if (!filesShown()) toggleFiles(true);
  filterBox().focus();
  filterBox().select();
}

/** 목록으로 (F6) — 고른 행, 없으면 첫 행 */
export function focusFiles() {
  if (!filesShown()) toggleFiles(true);
  const row = list().querySelector('.row.picked, .row.active') || list().querySelector('.row[data-eq]');
  if (row) row.focus();
  else filterBox().focus();
}

export function initFiles() {
  list().addEventListener('click', onClick);
  list().addEventListener('dblclick', onDblClick);
  list().addEventListener('keydown', onKey);
  let wide = 0;
  new ResizeObserver(() => { if (list().clientWidth !== wide) { wide = list().clientWidth; keepPlace(fitNames); } }).observe(list());
  const pointed = (e) => /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest?.('.row[data-eq]:not(.st-sec)'));
  list().addEventListener('pointerover', (e) => { if (e.pointerType === 'mouse') showAbout(pointed(e)); });
  list().addEventListener('pointerleave', () => showAbout());
  list().addEventListener('focusin', (e) => showAbout(pointed(e)));
  list().addEventListener('contextmenu', (e) => {
    const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row[data-eq]'));
    if (!row) return;
    e.preventDefault();
    openMenu(row, e.clientX, e.clientY);
  });
  filterBox().addEventListener('input', debounce(drawFiles, 150));
  filterBox().addEventListener('keydown', (e) => {
    if (e.isComposing) return;
    if (e.key === 'ArrowDown' || e.key === 'Enter') {
      const found = $$('.row.st-obj', list());   // Enter — 그 이름의 것이 있으면 그것, 없으면 첫째
      const row = (e.key === 'Enter' && (found.find((r) => r.dataset.obj.toLowerCase() === filterWord()) || found[0])) || list().querySelector('.row[data-eq]');
      if (row) { row.focus(); row.click(); }
    } else if (e.key === 'Escape' && filterBox().value) {
      filterBox().value = '';
      drawFiles();
    } else return;
    e.preventDefault();
    e.stopPropagation();
  });
}
