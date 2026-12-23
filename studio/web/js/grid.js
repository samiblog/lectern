// 값 격자의 창 (S6): 시리즈의 값을 표로 보고 칸에 바로 친다 — 행은 기간, 열은 시리즈. 계산은 griddata.js, 창의 일(탭·닫기·다시 읽기)은 windows.js.
//
// - 고친 칸은 화면에 모아 두고(draft) '저장'(Ctrl+S)을 누를 때 한 번에 equion 의 동작 edit 으로 보낸다 — 그때까지 파일은 그대로다. 한 일에는 한 줄로 남는다.
// - 하나라도 틀리면 equion 은 아무것도 고치지 않고 틀린 칸의 자리를 준다. 그 칸을 붉게 표시한다.
// - 고치는 사이 터미널의 Claude 가 파일을 바꿨으면 값을 다시 읽어 고치던 칸을 맞춘다. 그 칸의 앞 값이 그대로면 그대로 저장하고, 달라졌으면 표시하고 사람이 다시 누르게 한다.
// - 풀이 결과와 식의 열은 보기만 한다 (까닭은 equion 이 준다). 파일 끝 다음 기간은 흐린 줄로 보이고, 거기에 적으면 파일의 기간이 늘어난다.
// - 보이는 줄과 열만 그린다 (행의 높이는 ROW 로 고정). 치는 칸은 하나(.st-gi)를 옮겨 쓴다.

import { html, setHtml } from '/static/js/html.js';
import { showMenu, menuGroups } from '/static/js/ui.js';
import { askText } from '/static/js/putmenu.js';
import { copyText, toast } from '/static/js/util.js';
import { emit } from '/static/js/store.js';
import { t } from '/static/js/i18n.js';
import { call } from './engine.js';
import { undoFile } from './undo.js';
import { cellKey, readCell, sameValue, editText, digitsOf, showValue, parseBlock, boxOf, placeBlock, blockText, rebase, cellsToSend, statsOf, findPeriod, fillOn, renameDraft } from './griddata.js';

const ROW = 24;       // 행의 높이 (studio.css 의 .st-gr 과 같게)
const PERIOD = 78;    // 기간 열의 폭
const OVER = 6;       // 보이는 곳 위아래로 더 그리는 줄
const AHEAD = 4;      // 파일 끝 다음으로 늘 보이는 빈 기간
const STEPS = 200;    // 되돌릴 수 있는 걸음

/** @type {{saved: (w: any, r: any) => Promise<void>, notice: (w: any, text: string, more?: any) => void, open: (tab: any, path: string, names: string[]) => any, tabs: () => void, renamed: (w: any) => void}} */
let host;
const q = (w, sel) => /** @type {any} */ (w.view.querySelector(sel));
const num = (/** @type {number} */ n) => n.toLocaleString('en-US', { maximumSignificantDigits: 8 });

/** 창의 안 — windows.js 의 makeWin 이 부른다 */
export const gridMarkup = () => html`<div class="eq-view st-gridwin">
  <header class="st-win-head"><span class="eq-kindof"><svg class="ficon" aria-hidden="true"><use href="#i-table"/></svg><span></span></span><h1 class="eq-title"></h1><span class="eq-stale" hidden></span><span class="tb-spacer"></span>
    <input type="text" class="st-goto" placeholder="${t('기간으로 가기')}" aria-label="${t('기간으로 가기')}" title="${t('기간을 치고 Enter — 2019Q4 · 2019-4 · 2019 (Ctrl+G)')}" spellcheck="false" autocomplete="off">
    <button type="button" class="parts-send" data-act="grid-add" title="${t('이 파일의 다른 시리즈나 새 시리즈를 열로 더합니다')}">${t('열 더하기…')}</button>
    <button type="button" class="parts-send" data-act="grid-drop" hidden title="${t('저장하지 않은 값을 모두 버리고 파일의 값으로 돌아갑니다')}">${t('고친 것 버리기')}</button>
    <button type="button" class="primary" data-act="grid-save" disabled title="${t('고친 칸을 한 번에 파일에 씁니다 — 한 일에는 한 줄로 남습니다 (Ctrl+S)')}">${t('저장')}</button></header>
  <div class="eq-notice" role="status" hidden></div>
  <div class="st-grid" role="grid" tabindex="0" aria-multiselectable="true"><div class="st-gh" role="row"></div><div class="st-gb"><div class="st-gr-box"></div><input type="text" class="st-gi" hidden spellcheck="false" autocomplete="off"><i class="st-fill-box" hidden></i><i class="st-fill" title="${t('끌어서 이어 채우기 — 칸 하나면 같은 값, 간격이 같은 수면 그 간격으로')}" hidden></i></div></div>
  <footer class="st-grid-foot"><span class="st-grid-at" role="status"></span><span class="st-grid-sum"></span></footer>
</div>`;

const canEdit = (w) => !w.tab.readonly && w.grid.cols.some((c) => c.editable);
/** 보이는 줄 수 — 파일의 기간과 그다음의 빈 기간 (적은 데서 네 줄 더) */
function rowsOf(w) {
  const g = w.grid;
  if (!canEdit(w)) return g.total;
  let last = -1;
  for (const c of g.draft.values()) last = Math.max(last, c.row - g.total);
  last = Math.max(last, (g.reach ?? -1) - g.total);   // 채우기를 끌고 있는 데까지
  return g.total + Math.min(g.ahead.length, last + 1 + AHEAD);
}
const labelOf = (g, r) => (r < g.total ? g.periods[r] : g.ahead[r - g.total]);
const draftAt = (g, r, c) => (g.draft.size ? g.draft.get(cellKey(g.cols[c].name, labelOf(g, r))) : undefined);
const baseAt = (g, r, c) => (r < g.total ? g.cols[c].values[r] ?? null : null);
const valueAt = (g, r, c) => { const d = draftAt(g, r, c); return d ? (d.ok ? d.value : d.text) : baseAt(g, r, c); };
/** 저장하지 않은 칸의 수 */
export const gridDraft = (w) => w.grid?.draft.size || 0;

// ---- 읽기 -----------------------------------------------------------------------------

/** 값을 모두 읽는다. 한 번에 다 오지 않으면(5만 칸) 이어서 — 그사이 파일이 바뀌면 처음부터 */
async function readAll(w) {
  const { tab, path, names } = w;
  for (let i = 0; i < 5; i += 1) {
    const all = await call(tab, 'values', { path, names });
    let at = all.start + all.count;
    let same = true;
    while (same && at < all.total) {
      const more = await call(tab, 'values', { path, names, start: at });
      same = more.revision === all.revision && more.count > 0;
      if (!same) break;
      all.periods.push(...more.periods);
      all.columns.forEach((c, k) => c.values.push(...more.columns[k].values));
      all.ahead = more.ahead;
      at += more.count;
    }
    if (same) return all;
  }
  throw Object.assign(new Error(t('읽는 사이 파일이 계속 바뀝니다 — 잠시 뒤 다시 하세요')), { kind: 'busy' });
}

function widthOf(c) {
  const nums = c.values.filter((v) => typeof v === 'number');
  let low = 0;
  let high = 0;
  for (const v of nums) { low = Math.min(low, v); high = Math.max(high, v); }
  const text = Math.max(showValue(low, c.digits).length, showValue(high, c.digits).length, 6);
  return Math.round(Math.max(78, Math.min(200, Math.max(text * 7.6 + 22, c.name.length * 8.2 + 24))));
}

/** 새로 읽은 것을 창의 상태로 — 고치던 칸은 새 값에 맞춘다. {clash, lost} */
function take(w, all) {
  const g = w.grid;
  const cols = all.columns.map((c) => ({ ...c, digits: digitsOf(c.values) }));
  for (const name of [...g.fresh]) {
    if (cols.some((c) => c.name.toLowerCase() === name.toLowerCase())) g.fresh.delete(name);   // 그사이 만들어졌다
    else cols.push({ name, kind: 'series', editable: true, fresh: true, unit: null, desc: null, digits: 4, values: new Array(all.total).fill(null) });
  }
  for (const c of cols) c.width = widthOf(c);
  Object.assign(g, { cols, periods: all.periods, total: all.total, ahead: all.ahead, revision: all.revision, sample: all.sample, limit: all.limits?.edit || 1000, missing: all.missing || [], more: all.columns_total - all.columns.length });
  g.lefts = cols.reduce((sum, c) => [...sum, sum[sum.length - 1] + c.width], [0]);
  const { draft, clash, lost } = rebase(g.draft, { cols, periods: [...g.periods, ...g.ahead] });
  g.draft = draft;
  const rows = rowsOf(w);
  const clamp = (v, n) => Math.max(0, Math.min(v, n - 1));
  g.sel = { r: clamp(g.sel.r, rows), c: clamp(g.sel.c, cols.length), r2: clamp(g.sel.r2, rows), c2: clamp(g.sel.c2, cols.length) };
  return { clash, lost };
}

const cellsText = (list) => list.slice(0, 4).map((c) => `${c.name} ${c.period}`).join(', ') + (list.length > 4 ? ' …' : '');

/** 창을 (새 값으로) 그린다. why: 'other' 는 밖에서 바뀐 것 */
export async function drawGrid(w, why = '') {
  const first = !w.grid;
  const g = (w.grid ??= { cols: [], periods: [], ahead: [], total: 0, draft: new Map(), undo: [], redo: [], fresh: new Set(), sel: { r: 0, c: 0, r2: 0, c2: 0 }, edit: null, lefts: [0], revision: null });
  const before = g.revision;
  const all = await readAll(w);
  if (!w.el.isConnected) return;
  if (first) bind(w);
  const { clash, lost } = take(w, all);
  w.drawn = true;
  drawAll(w);
  if (g.edit) keepEdit(w);
  if (first) {   // 새 값은 끝에 적는다 — 처음에는 마지막 기간으로
    select(w, Math.max(0, g.total - 1), 0);
    reveal(w, Math.max(0, rowsOf(w) - 1), 0);
  }
  const told = [
    g.missing.length ? t('이 파일에 없는 이름입니다: {names} — 지웠거나 이름이 바뀌었습니다', { names: g.missing.join(', ') }) : '',
    g.more > 0 ? t('시리즈가 많아 앞의 {n}개만 보입니다 — 볼 것만 골라 여세요', { n: g.cols.length }) : '',
    clash.length ? t('고치는 사이 파일이 바뀌어 앞 값이 달라진 칸이 있습니다: {cells} — 표시한 칸을 본 뒤 저장하세요', { cells: cellsText(clash) }) : '',
    lost.length ? t('시리즈가 없어지거나 고칠 수 없게 되어 뺀 칸: {cells}', { cells: cellsText(lost) }) : '',
    why === 'other' && before !== null && before !== g.revision && !clash.length ? t('그사이 파일이 바뀌어 다시 읽었습니다 (고친 차례 {n})', { n: g.revision }) : '',
  ].filter(Boolean);
  if (told.length || first || before !== g.revision) host.notice(w, told.join(' · '), clash.length || lost.length ? { bad: true } : null);
}

// ---- 그리기 ---------------------------------------------------------------------------

function drawAll(w) {
  drawHeadRow(w);
  drawRows(w);
  drawBar(w);
}

/** 보이는 열 [처음, 끝] */
function colsInView(w) {
  const g = w.grid;
  const box = q(w, '.st-grid');
  const from = box.scrollLeft;
  const to = from + (box.clientWidth || 1200) - PERIOD;
  let a = 0;
  while (a < g.cols.length - 1 && g.lefts[a + 1] < from) a += 1;
  let b = a;
  while (b < g.cols.length - 1 && g.lefts[b + 1] < to) b += 1;
  return [Math.max(0, a - 1), Math.min(g.cols.length - 1, b + 1)];
}

function drawHeadRow(w) {
  const g = w.grid;
  const [a, b] = g.cols.length ? colsInView(w) : [0, -1];
  const { left, right } = boxOf(g.sel);
  const row = q(w, '.st-gh');
  row.style.width = `${PERIOD + g.lefts[g.cols.length] + 40}px`;
  setHtml(row, [html`<span class="st-gp" role="columnheader"></span><i style="width:${g.lefts[a]}px"></i>`,
    ...g.cols.slice(a, b + 1).map((c, k) => html`<span class="st-gc${c.editable ? '' : ' off'}${a + k >= left && a + k <= right ? ' sel' : ''}" role="columnheader" aria-colindex="${a + k + 2}" data-col="${a + k}" style="width:${c.width}px" title="${[c.name, c.desc, c.unit ? t('단위 {unit}', { unit: c.unit }) : '', c.why || c.note || '', c.fresh ? t('저장하면 만들어지는 새 시리즈입니다') : ''].filter(Boolean).join('\n')}"><b>${c.name}</b><small>${c.fresh ? t('새 시리즈') : c.unit || ' '}</small></span>`)]);
}

function drawRows(w) {
  const g = w.grid;
  const box = q(w, '.st-grid');
  const rows = rowsOf(w);
  const high = box.clientHeight || 600;
  const first = Math.max(0, Math.floor(box.scrollTop / ROW) - OVER);
  const last = Math.min(rows - 1, Math.ceil((box.scrollTop + high) / ROW) + OVER);
  const [a, b] = g.cols.length ? colsInView(w) : [0, -1];
  const s = boxOf(g.sel);
  box.setAttribute('aria-rowcount', String(rows + 1));
  box.setAttribute('aria-colcount', String(g.cols.length + 1));
  const body = q(w, '.st-gb');
  body.style.height = `${rows * ROW}px`;
  body.style.width = `${PERIOD + g.lefts[g.cols.length] + 40}px`;
  const list = q(w, '.st-gr-box');
  list.style.top = `${first * ROW}px`;
  const lines = [];
  for (let r = first; r <= last; r += 1) {
    const out = r >= g.total ? ' ahead' : g.sample && (r < g.sample[0] || r > g.sample[1]) ? ' out' : '';
    const cells = [];
    for (let c = a; c <= b; c += 1) {
      const d = draftAt(g, r, c);
      const v = d ? d.value : baseAt(g, r, c);
      const text = d && !d.ok ? d.text : showValue(v, g.cols[c].digits);
      const cls = ['st-gc', r >= s.top && r <= s.bottom && c >= s.left && c <= s.right ? 'sel' : '', r === g.sel.r && c === g.sel.c ? 'on' : '',
        d ? 'new' : '', d && (!d.ok || d.why) ? 'bad' : '', d?.clash ? 'clash' : '', g.cols[c].editable ? '' : 'off', text ? '' : 'na'].filter(Boolean).join(' ');
      cells.push(html`<span class="${cls}" role="gridcell" id="st-g${w.id}-${r}-${c}" aria-colindex="${c + 2}" aria-selected="${r >= s.top && r <= s.bottom && c >= s.left && c <= s.right ? 'true' : 'false'}" style="width:${g.cols[c].width}px">${text || (r < g.total || d ? 'NA' : '')}</span>`);
    }
    lines.push(html`<div class="st-gr${out}" role="row" aria-rowindex="${r + 2}" data-row="${r}"><span class="st-gp${r >= s.top && r <= s.bottom ? ' sel' : ''}" role="rowheader" title="${out === ' out' ? t('표본 밖의 기간입니다 — 추정과 풀이에는 쓰지 않습니다') : out ? t('파일에 아직 없는 기간입니다 — 적고 저장하면 파일의 기간이 여기까지 늘어납니다') : ''}">${labelOf(g, r)}</span><i style="width:${g.lefts[a]}px"></i>${cells}</div>`);
  }
  setHtml(list, lines);
  drawFill(w, s);
  box.setAttribute('aria-activedescendant', `st-g${w.id}-${g.sel.r}-${g.sel.c}`);
  drawFoot(w);
}

/** 고른 칸의 오른쪽 아래 — 끌어서 채우는 손잡이. 끄는 동안은 채울 데까지 테두리 */
function drawFill(w, s) {
  const g = w.grid;
  const dot = q(w, '.st-fill');
  const cols = g.cols.slice(s.left, s.right + 1);
  dot.hidden = !cols.length || !!g.edit || w.running || w.tab.readonly || cols.some((c) => !c.editable);
  if (!dot.hidden) dot.style.cssText = `top:${(s.bottom + 1) * ROW - 5}px;left:${PERIOD + g.lefts[s.right + 1] - 5}px`;
  const box = q(w, '.st-fill-box');
  box.hidden = g.reach == null;
  if (g.reach == null) return;
  const top = Math.min(s.top, g.reach);
  box.style.cssText = `top:${top * ROW}px;height:${(Math.max(s.bottom, g.reach) - top + 1) * ROW}px;left:${PERIOD + g.lefts[s.left]}px;width:${g.lefts[s.right + 1] - g.lefts[s.left]}px`;
}

/** 아래 줄 — 지금 칸의 반올림하지 않은 값과 앞 값, 왜 못 고치는지. 여럿을 골랐으면 개수·평균·합계 */
function drawFoot(w) {
  const g = w.grid;
  const { r, c } = g.sel;
  const col = g.cols[c];
  if (!col) { q(w, '.st-grid-at').textContent = t("시리즈가 없습니다 — '열 더하기' 로 새 시리즈를 만드세요"); q(w, '.st-grid-sum').textContent = ''; return; }
  const d = draftAt(g, r, c);
  const base = editText(baseAt(g, r, c)) || 'NA';
  const say = !col.editable ? col.why : d?.why || (d?.clash ? t('고치는 사이 파일의 값이 바뀌었습니다') : col.note);
  setHtml(q(w, '.st-grid-at'), [html`<b>${col.name}</b> ${labelOf(g, r)} <code>${d ? d.text || 'NA' : base}</code>`, d ? html` <span>${t('앞 값 {v}', { v: base })}</span>` : '', say ? html` <span class="${d && (d.why || d.clash) ? 'bad' : ''}">${say}</span>` : '']);
  const s = boxOf(g.sel);
  const n = (s.bottom - s.top + 1) * (s.right - s.left + 1);
  const values = [];
  if (n > 1) for (let y = s.top; y <= s.bottom; y += 1) for (let x = s.left; x <= s.right; x += 1) values.push(valueAt(g, y, x));
  const st = statsOf(values);
  q(w, '.st-grid-sum').textContent = n > 1 ? [t('{n}칸', { n }), ...(st.count ? [t('평균 {v}', { v: num(st.mean) }), t('합계 {v}', { v: num(st.sum) })] : [])].join(' · ') : '';
}

/** 머리의 단추와 탭의 점 — 고친 칸이 있는지 */
function drawBar(w) {
  const n = gridDraft(w);
  const ro = w.tab.readonly;
  const save = q(w, '[data-act=grid-save]');
  save.hidden = ro;
  save.disabled = !n || w.running;
  save.textContent = w.running ? t('저장하는 중…') : n ? t('저장 ({n}칸)', { n }) : t('저장');
  q(w, '[data-act=grid-drop]').hidden = ro || !n;
  q(w, '[data-act=grid-add]').hidden = ro;
  if (w.told !== n) { w.told = n; host.tabs(); emit('unsaved'); }
}

// ---- 고르기와 옮기기 ---------------------------------------------------------------------

/** 칸이 보이게 */
function reveal(w, r, c) {
  const g = w.grid;
  const box = q(w, '.st-grid');
  const head = q(w, '.st-gh').offsetHeight;
  const top = r * ROW;
  if (top < box.scrollTop) box.scrollTop = top;
  else if (top + ROW > box.scrollTop + box.clientHeight - head) box.scrollTop = top + ROW - (box.clientHeight - head);
  const left = g.lefts[c] ?? 0;
  const wide = g.cols[c]?.width || 0;
  if (left < box.scrollLeft) box.scrollLeft = left;
  else if (left + wide > box.scrollLeft + box.clientWidth - PERIOD) box.scrollLeft = left + wide - (box.clientWidth - PERIOD);
}

/** 고른 칸을 옮긴다. far: 처음 칸은 두고 끝만 (Shift) */
function select(w, r, c, far = false) {
  const g = w.grid;
  const y = Math.max(0, Math.min(rowsOf(w) - 1, r));
  const x = Math.max(0, Math.min(g.cols.length - 1, c));
  g.sel = far ? { ...g.sel, r2: y, c2: x } : { r: y, c: x, r2: y, c2: x };
  reveal(w, y, x);
  drawHeadRow(w);
  drawRows(w);
}

/** 마우스 자리의 칸 — 기간 열이면 c 가 -1, 머리행이면 r 이 -1 */
function cellAt(w, e) {
  const g = w.grid;
  const box = q(w, '.st-grid');
  const edge = box.getBoundingClientRect();
  const head = q(w, '.st-gh').offsetHeight;
  const x = e.clientX - edge.left;
  const y = e.clientY - edge.top;
  const r = y < head ? -1 : Math.floor((y - head + box.scrollTop) / ROW);
  let c = x < PERIOD ? -1 : 0;
  while (c >= 0 && c < g.cols.length && g.lefts[c + 1] <= x - PERIOD + box.scrollLeft) c += 1;
  return { r, c };
}

function goPeriod(w, text) {
  const g = w.grid;
  const labels = [...g.periods, ...g.ahead].slice(0, rowsOf(w));
  const r = findPeriod(labels, text);
  if (r < 0) { toast(t('이 파일에 없는 기간입니다: {text}', { text })); return; }
  select(w, r, g.sel.c);
  focusGrid(w);
}

export const focusGrid = (w) => q(w, '.st-grid').focus({ preventScroll: true });

// ---- 고치기 ---------------------------------------------------------------------------

/** 칸들을 고친다 — 되돌리기 한 걸음. 파일의 값과 같아지면 고친 것에서 뺀다 */
function change(w, list) {
  const g = w.grid;
  if (w.running) return false;
  if (w.tab.readonly) { toast(t('보기만 하는 프로젝트라 작업 파일을 고치지 않습니다 — 폴더를 복사해서 여세요')); return false; }
  const next = new Map(g.draft);
  let locked = null;
  let done = 0;
  for (const { row, col, text } of list) {
    const c = g.cols[col];
    if (!c?.editable) { locked ??= c; continue; }
    done += 1;
    const period = labelOf(g, row);
    const old = baseAt(g, row, col);
    const read = readCell(text);
    const key = cellKey(c.name, period);
    if (read.ok && sameValue(read.value, old)) next.delete(key);
    else next.set(key, { name: c.name, period, row, col, old, text: String(text).trim(), value: read.value, ok: read.ok, why: read.ok ? '' : t('수가 아닙니다') });
  }
  if (locked) toast(locked.why, '', 5000);
  if (!done) return false;
  if (next.size > g.limit) { toast(t('한 번에 {n}칸까지 고칩니다 — 더 많으면 나눠 고치거나 자료 파일로 가져오세요', { n: g.limit }), 'error'); return false; }
  if (next.size !== g.draft.size || [...next].some(([key, c]) => g.draft.get(key)?.text !== c.text)) {
    g.undo = [...g.undo, g.draft].slice(-STEPS);
    g.redo = [];
    g.draft = next;
  }
  redraw(w);
  return true;
}

function redraw(w) {
  host.notice(w, '');
  drawHeadRow(w);
  drawRows(w);
  drawBar(w);
}

function step(w, back) {
  const g = w.grid;
  const from = back ? g.undo : g.redo;
  if (w.running) return true;
  if (!from.length) return false;
  (back ? g.redo : g.undo).push(g.draft);
  g.draft = rebase(from.pop(), { cols: g.cols, periods: [...g.periods, ...g.ahead] }).draft;   // 그사이 파일이 바뀌었을 수 있다
  g.sel = { ...g.sel, r: Math.min(g.sel.r, rowsOf(w) - 1), r2: Math.min(g.sel.r2, rowsOf(w) - 1) };
  redraw(w);
  return true;
}

/** 적던 칸의 되돌리기 — 더 되돌릴 칸이 없으면 파일에 한 일로 (한 번 더 눌러야, 누르고 있는 동안은 아니다) */
async function stepOrFile(w, back, e) {
  if (step(w, back) || e.repeat) return;
  let redo = w.grid.redo;   // 파일에 한 일보다 뒤에 적었다 지운 칸 — 먼저 살아나면 차례가 거꾸로다. 되돌리는 동안 누른 키에도 살아나지 않게 시작할 때 비운다
  if (!await undoFile(back, { twice: true, begin: () => { redo = w.grid.redo; w.grid.redo = []; } }) && !w.grid.redo.length) w.grid.redo = redo;
}

/** 고른 범위의 칸들 */
function picked(w) {
  const s = boxOf(w.grid.sel);
  const out = [];
  for (let row = s.top; row <= s.bottom; row += 1) for (let col = s.left; col <= s.right; col += 1) out.push({ row, col });
  return out;
}

/** 치기 시작. text 가 없으면 지금 값을 고치고, 있으면 그 글자부터 새로 (화살표가 칸을 옮긴다) */
function startEdit(w, text = null) {
  const g = w.grid;
  const { r, c } = g.sel;
  const col = g.cols[c];
  if (!col || w.running) return;
  if (w.tab.readonly || !col.editable) { change(w, [{ row: r, col: c, text: '' }]); return; }   // 까닭을 알린다
  g.sel = { r, c, r2: r, c2: c };
  reveal(w, r, c);
  drawHeadRow(w);
  drawRows(w);
  const d = draftAt(g, r, c);
  const input = q(w, '.st-gi');
  const now = d ? d.text : editText(baseAt(g, r, c));
  g.edit = { r, c, now, fresh: text !== null, name: col.name, period: labelOf(g, r) };
  putInput(w);
  input.value = text ?? now;
  input.focus({ preventScroll: true });
  input.setSelectionRange(input.value.length, input.value.length);
}

function putInput(w) {
  const g = w.grid;
  const { r, c, name, period } = g.edit;
  const input = q(w, '.st-gi');
  input.hidden = false;
  input.style.cssText = `top:${r * ROW}px;left:${PERIOD + g.lefts[c]}px;width:${g.cols[c].width}px`;
  input.setAttribute('aria-label', `${name} ${period}`);
}

/** 치는 사이 값을 다시 읽었다 — 치던 글은 둔 채 그 칸의 새 자리로. 칸이 없어졌으면 그만둔다 */
function keepEdit(w) {
  const g = w.grid;
  const c = g.cols.findIndex((x) => x.name === g.edit.name);
  const r = [...g.periods, ...g.ahead].indexOf(g.edit.period);
  if (c < 0 || r < 0 || !g.cols[c].editable) { endEdit(w, false); return; }
  Object.assign(g.edit, { r, c });
  putInput(w);
}

/** 치던 것을 끝낸다. keep 이 거짓이면 버린다 */
function endEdit(w, keep = true) {
  const g = w.grid;
  const { edit } = g;
  if (!edit) return;
  g.edit = null;
  const input = q(w, '.st-gi');
  const held = document.activeElement === input;
  const text = input.value;
  input.hidden = true;
  if (held) focusGrid(w);
  if (keep && text !== edit.now) change(w, [{ row: edit.r, col: edit.c, text }]);
}

/** 지금 보이는 열들의 이름 (아직 만들지 않은 것은 빼고) — 창의 이름이 비었으면(파일 전체) 보이는 것을 적는다 */
const namesOf = (w) => (w.names.length ? w.names : w.grid.cols.filter((c) => !c.fresh).map((c) => c.name));

/** 열 하나를 이 창에서 뺀다 — 파일의 시리즈는 그대로. 그 열의 고친 칸이 있으면 함께 (Ctrl+Z 로 살리지 못하므로 메뉴에 수를 적는다) */
async function dropColumn(w, col) {
  const g = w.grid;
  g.draft = new Map([...g.draft].filter(([, c]) => c.name !== col.name));
  if (col.fresh) g.fresh.delete(col.name);
  else w.names = w.names.includes(col.name) || !w.names.length ? namesOf(w).filter((n) => n !== col.name) : g.cols.filter((c) => !c.fresh && c !== col).map((c) => c.name);   // 그룹에서 펼친 열이면 보이는 것들로 적는다
  await drawGrid(w).catch((e) => toast(e.message, 'error'));
  focusGrid(w);
  host.renamed(w);
}

async function addColumn(w) {
  endEdit(w);
  const g = w.grid;
  const text = (await askText({ title: t('열로 더할 이름 — 파일에 있으면 그 시리즈를, 없으면 새 시리즈를 만듭니다'), placeholder: t('예: CP · dlog(Y) · NEW1') }) || '').trim();
  if (!text) { focusGrid(w); return; }
  const at = g.cols.findIndex((c) => c.name.toLowerCase() === text.toLowerCase());
  if (at >= 0) { select(w, g.sel.r, at); focusGrid(w); return; }
  let have = false;
  let why = '';
  try {   // 있는 시리즈·그룹·식인지, 새 이름으로 쓸 수 있는지는 equion 이 안다
    const all = await call(w.tab, 'values', { path: w.path, names: [text], count: 1 });
    have = all.columns.length > 0;
    const u = (all.unknown || []).find((x) => x.name === text);
    if (!have && u && !u.new) why = u.why || t('쓸 수 없는 이름입니다: {name}', { name: text });
  } catch (e) {
    const err = /** @type {any} */ (e);
    if (err.kind !== 'input' || /[(),+*/^\s-]/.test(text)) why = err.message;
  }
  if (why) { toast(why, 'error', 6000); focusGrid(w); return; }
  if (have) w.names = [...namesOf(w), text];
  else g.fresh.add(text);
  await drawGrid(w).catch((e) => toast(e.message, 'error'));
  select(w, g.sel.r, g.cols.length - 1);
  focusGrid(w);
  host.renamed(w);
}

function dropDraft(w) {
  const g = w.grid;
  endEdit(w, false);
  if (!g.draft.size) return;
  g.undo = [...g.undo, g.draft].slice(-STEPS);   // Ctrl+Z 로 다시 살린다
  g.redo = [];
  g.draft = new Map();
  g.sel = { ...g.sel, r: Math.min(g.sel.r, rowsOf(w) - 1), r2: Math.min(g.sel.r2, rowsOf(w) - 1) };
  redraw(w);
  focusGrid(w);
}

const rest = (ms) => new Promise((done) => { setTimeout(done, ms); });

/** 고친 칸들을 파일에 — 사람이 '저장'(Ctrl+S)을 누를 때만 */
export async function saveGrid(w) {
  const g = w.grid;
  if (!g || w.running) return;
  endEdit(w);
  if (!g.draft.size) return;
  const wrong = cellsToSend(g.draft).filter((c) => !c.ok);
  if (wrong.length) {
    select(w, wrong[0].row, wrong[0].col);
    host.notice(w, t('저장하지 않았습니다 — 수가 아닌 칸 {n}개: {cells}. 고치거나 Delete 로 비우세요', { n: wrong.length, cells: cellsText(wrong) }), { bad: true });
    return;
  }
  w.running = true;
  host.notice(w, '');
  drawBar(w);
  let cells = [];
  try {
    let r = null;
    for (let i = 0; !r; i += 1) {
      cells = cellsToSend(g.draft);
      if (!cells.length) return;   // 밖에서 같은 값으로 고쳤다
      try {
        r = await call(w.tab, 'run', { path: w.path, action: 'edit', revision: g.revision, args: { cells: cells.map((c) => ({ name: c.name, period: c.period, value: c.text })) },
          opts: { extend: cells.some((c) => c.row >= g.total), new: cells.some((c) => g.cols[c.col].fresh) } });
      } catch (e) {
        const { kind } = /** @type {any} */ (e);
        if (i >= 4 || (kind !== 'busy' && kind !== 'conflict')) throw e;
        if (kind === 'busy') { await rest(600); continue; }   // 터미널이 같은 파일을 쓰는 중
        const { clash, lost } = take(w, await readAll(w));   // 그사이 바뀌었다 — 고치던 칸의 앞 값이 그대로면 새 차례로 다시
        drawAll(w);
        if (!clash.length && !lost.length) continue;
        if (clash.length) select(w, clash[0].row, clash[0].col);
        host.notice(w, [clash.length ? t('저장하지 않았습니다 — 그사이 파일에서 값이 바뀐 칸이 있습니다: {cells}. 표시한 칸을 보고 다시 저장하면 이 값으로 씁니다', { cells: cellsText(clash) }) : '',
          lost.length ? t('시리즈가 없어지거나 고칠 수 없게 되어 뺀 칸: {cells}', { cells: cellsText(lost) }) : ''].filter(Boolean).join(' · '), { bad: true });
        return;
      }
    }
    const made = r.data?.created || [];
    if (w.names.length && made.length) { w.names = [...w.names, ...made]; host.renamed(w); }
    g.fresh.clear();
    g.draft = new Map();
    g.undo = [];
    g.redo = [];
    w.running = false;
    await host.saved(w, r);
  } catch (e) {
    const err = /** @type {any} */ (e);
    const bad = Array.isArray(err.body?.cells) ? err.body.cells : [];
    for (const [key, c] of g.draft) if (c.ok && c.why) g.draft.set(key, { ...c, why: '' });
    for (const b of bad) { const c = cells[b.index]; if (c) g.draft.set(cellKey(c.name, c.period), { ...c, why: String(b.why || '') }); }
    const at = cells[bad[0]?.index];
    if (at) select(w, at.row, at.col);
    host.notice(w, err.message, { bad: true });
  } finally {
    w.running = false;
    if (w.el.isConnected) { drawRows(w); drawBar(w); }
  }
}

// ---- 복사 · 붙여 넣기 · 메뉴 ----------------------------------------------------------------

/** 고른 칸들의 글 — 반올림하지 않은 수. titles 면 이름 줄과 기간 열도 */
function selectionText(w, titles = false) {
  const g = w.grid;
  const s = boxOf(g.sel);
  const rows = titles ? [['', ...g.cols.slice(s.left, s.right + 1).map((c) => c.name)]] : [];
  for (let r = s.top; r <= s.bottom; r += 1) {
    const line = titles ? [labelOf(g, r)] : [];
    for (let c = s.left; c <= s.right; c += 1) line.push(editText(valueAt(g, r, c)));
    rows.push(line);
  }
  return blockText(rows);
}

const clear = (w) => change(w, picked(w).map((x) => ({ ...x, text: '' })));

function paste(w, text) {
  const g = w.grid;
  if (!g.cols.length || !text) return;
  const rows = canEdit(w) ? g.total + g.ahead.length : g.total;
  const { cells, outside, sel } = placeBlock(parseBlock(text), g.sel, rows, g.cols.length);
  if (!cells.length || !change(w, cells)) return;
  g.sel = { ...sel, r2: Math.min(sel.r2, rowsOf(w) - 1) };
  reveal(w, g.sel.r2, g.sel.c2);
  drawHeadRow(w);
  drawRows(w);
  if (outside) toast(t('격자 밖으로 나간 {n}칸은 넣지 않았습니다', { n: outside }));
}

/** 칸들의 글 — change 에 넘길 꼴 */
const textAt = (v) => (typeof v === 'string' ? v : editText(v));

/** 손잡이를 끈 데(to 행)까지 이어 채운다 (S14) */
function fillTo(w, to) {
  const g = w.grid;
  const s = boxOf(g.sel);
  const down = to > s.bottom;
  const n = down ? to - s.bottom : s.top - to;
  if (n < 1) return;
  const list = [];
  for (let col = s.left; col <= s.right; col += 1) {
    const source = [];
    for (let r = s.top; r <= s.bottom; r += 1) source.push(valueAt(g, r, col));
    if (!down) source.reverse();
    fillOn(source, n).forEach((v, i) => list.push({ row: down ? s.bottom + 1 + i : s.top - 1 - i, col, text: textAt(v) }));
  }
  if (!change(w, list)) return;
  g.sel = { r: Math.min(s.top, to), c: s.left, r2: Math.max(s.bottom, to), c2: s.right };
  redraw(w);
}

/** 고른 범위 안에서 채운다 (메뉴 · Ctrl+D) — 앞의 값 있는 칸들에 이어 나머지를. 모두 차 있으면 첫 칸(간격·증가율이면 첫 두 칸)부터. 빈 칸만 골랐으면 바로 위의 값에서 */
function fillIn(w, how) {
  const g = w.grid;
  const s = boxOf(g.sel);
  const list = [];
  let short = false;
  for (let col = s.left; col <= s.right; col += 1) {
    let have = 0;
    while (s.top + have <= s.bottom && valueAt(g, s.top + have, col) !== null) have += 1;
    if (s.top + have > s.bottom) have = how === 'same' ? 1 : 2;
    const from = s.top + have;
    const source = [from - 2, from - 1].filter((r) => r >= 0).map((r) => valueAt(g, r, col));
    const made = from <= s.bottom && source.length && source[source.length - 1] !== null ? fillOn(source, s.bottom - from + 1, how) : null;
    if (made) made.forEach((v, i) => list.push({ row: from + i, col, text: textAt(v) }));
    else short = true;
  }
  if (list.length) change(w, list);
  else if (short) toast(how === 'same' ? t('채울 값이 없습니다 — 값이 있는 칸부터 아래로 고르세요') : t('이어 갈 값 둘이 없습니다 — 값이 있는 칸 둘부터 아래로 고르세요'));
}

/** 열의 설명·단위 (S14) — 한 줄을 묻고 바로 파일에 (한 일에 한 줄) */
async function editMeta(w, col, key) {
  const now = col[key] || '';
  const text = await askText({ title: key === 'desc' ? t('{name} 의 설명', { name: col.name }) : t('{name} 의 단위', { name: col.name }), value: now });
  if (text === null || text.trim() === now) { focusGrid(w); return; }
  try {
    const r = await call(w.tab, 'run', { path: w.path, action: 'meta', args: { name: col.name }, opts: { [key]: text.trim() } });
    await host.saved(w, r);
  } catch (e) {
    host.notice(w, /** @type {any} */ (e).message, { bad: true });
  }
  focusGrid(w);
}

function cellMenu(w, x, y) {
  const g = w.grid;
  const col = g.cols[g.sel.c];
  if (!col) return;
  const mine = picked(w).filter(({ row, col: c }) => draftAt(g, row, c));
  const back = () => focusGrid(w);
  const fill = (how) => () => { fillIn(w, how); back(); };
  const meta = !w.tab.readonly && !col.fresh && col.editable;
  const short = (/** @type {string | null} */ v) => (v && v.length > 18 ? `${v.slice(0, 17)}…` : v || t('없음'));
  showMenu(x, y, menuGroups([
    { label: t('복사'), hint: 'Ctrl+C', action: () => { copyText(selectionText(w)).then(back); } },
    { label: t('기간과 이름도 함께 복사'), action: () => { copyText(selectionText(w, true)).then(back); } },
  ], w.tab.readonly ? [] : /** @type {MenuItem[]} */ ([
    { label: t('비우기 (결측으로)'), hint: 'Delete', action: () => { clear(w); back(); } },
    { label: t('아래로 채우기'), sub: () => /** @type {MenuItem[]} */ ([{ label: t('같은 값으로'), hint: 'Ctrl+D', action: fill('same') }, { label: t('같은 간격으로'), tip: t('마지막 두 값의 차이만큼씩'), action: fill('step') },
      { label: t('같은 증가율로'), tip: t('마지막 두 값의 비율대로'), action: fill('rate') }]) },
    ...(mine.length ? [{ label: t('고친 값 되돌리기 ({n}칸)', { n: mine.length }), action: () => { change(w, mine.map(({ row, col: c }) => ({ row, col: c, text: editText(baseAt(g, row, c)) }))); back(); } }] : []),
  ]), meta ? [
    { label: t('설명 고치기…'), hint: short(col.desc), action: () => editMeta(w, col, 'desc') },
    { label: t('단위 고치기…'), hint: short(col.unit), action: () => editMeta(w, col, 'unit') },
  ] : [], [
    ...(col.fresh || col.kind === 'expr' ? [] : [{ label: t('{name} 열기', { name: col.name }), action: () => host.open(w.tab, w.path, [col.name]) }]),
    ...(g.cols.length > 1 ? [{ label: t('이 열 빼기'), tip: t('이 창에서만 뺍니다 — 파일의 시리즈는 그대로입니다. 저장하지 않은 값은 버립니다'), action: () => { dropColumn(w, col); } }] : []),
  ]));
}

// ---- 키 · 마우스 -----------------------------------------------------------------------

/** 격자 창의 키 (main.js 의 onKey 가 맨 먼저 부른다). 다뤘으면 true */
export function gridKey(w, e) {
  const g = w?.grid;
  if (!g) return false;
  const mod = e.ctrlKey || e.metaKey;
  if (mod && !e.altKey && !e.shiftKey) {   // 초점이 탭 줄이나 명령 줄에 있어도
    if (e.code === 'KeyS') { saveGrid(w); return true; }
    if (e.code === 'KeyG') { endEdit(w); q(w, '.st-goto').focus(); q(w, '.st-goto').select(); return true; }
  }
  if (!w.view.contains(e.target)) return false;
  if (e.target.closest?.('.st-gi')) return editKey(w, e, mod);
  if (e.target.closest?.('.st-goto')) {
    if (e.key === 'Enter') { goPeriod(w, e.target.value); return true; }
    if (e.key === 'Escape') { focusGrid(w); return true; }
    return false;
  }
  if (!e.target.closest?.('.st-grid')) return false;
  const { r2, c2, r, c } = g.sel;
  const page = Math.max(1, Math.floor((q(w, '.st-grid').clientHeight - q(w, '.st-gh').offsetHeight) / ROW) - 1);
  const [y, x] = e.shiftKey ? [r2, c2] : [r, c];
  const go = (row, col) => { select(w, row, col, e.shiftKey); return true; };
  if (mod && !e.altKey) {
    switch (e.key) {
      case 'ArrowUp': return go(0, x);
      case 'ArrowDown': return go(rowsOf(w) - 1, x);
      case 'ArrowLeft': return go(y, 0);
      case 'ArrowRight': return go(y, g.cols.length - 1);
      case 'Home': return go(0, 0);
      case 'End': return go(g.total - 1, g.cols.length - 1);
      default: break;
    }
    if (e.code === 'KeyZ') { stepOrFile(w, !e.shiftKey, e); return true; }
    if (e.code === 'KeyD' && !e.shiftKey) { fillIn(w, 'same'); return true; }
    if (e.code === 'KeyY' && !e.shiftKey) { stepOrFile(w, false, e); return true; }
    if (e.code === 'KeyA' && !e.shiftKey) { g.sel = { r: 0, c: 0, r2: g.total - 1, c2: g.cols.length - 1 }; drawHeadRow(w); drawRows(w); return true; }
    return false;
  }
  if (e.altKey) return false;
  switch (e.key) {
    case 'ArrowUp': return go(y - 1, x);
    case 'ArrowDown': return go(y + 1, x);
    case 'ArrowLeft': return go(y, x - 1);
    case 'ArrowRight': return go(y, x + 1);
    case 'PageUp': return go(y - page, x);
    case 'PageDown': return go(y + page, x);
    case 'Home': return go(y, 0);
    case 'End': return go(y, g.cols.length - 1);
    case 'Tab': select(w, r, c + (e.shiftKey ? -1 : 1)); return true;
    case 'Enter': case 'F2': startEdit(w); return true;
    case 'Delete': case 'Backspace': clear(w); return true;
    case 'Escape': if (r === r2 && c === c2) return false; select(w, r, c); return true;
    default: break;
  }
  if (e.shiftKey && e.key === 'F10') return false;
  if (e.key.length === 1 && e.key !== '/' && e.key !== ' ') { startEdit(w, e.key); return true; }   // '/' 는 명령 줄로 (분석 공간의 키)
  if (e.key === 'Process') { startEdit(w, ''); return false; }   // 한글 입력기 — 글자는 칸이 받는다
  return false;
}

/** 칸에 치는 동안의 키 — 새로 치는 중이면 화살표가 칸을 옮기고, 있던 값을 고치는 중이면 ← → 는 글 안에서 */
function editKey(w, e, mod) {
  const g = w.grid;
  if (!g.edit || mod || e.altKey) return false;
  const { r, c, fresh } = g.edit;
  const leave = (row, col) => { endEdit(w); select(w, row, col); return true; };
  switch (e.key) {
    case 'Enter': return leave(r + (e.shiftKey ? -1 : 1), c);
    case 'Tab': return leave(r, c + (e.shiftKey ? -1 : 1));
    case 'Escape': endEdit(w, false); return true;
    case 'ArrowUp': return leave(r - 1, c);
    case 'ArrowDown': return leave(r + 1, c);
    case 'ArrowLeft': return fresh && !e.shiftKey ? leave(r, c - 1) : false;
    case 'ArrowRight': return fresh && !e.shiftKey ? leave(r, c + 1) : false;
    default: return false;
  }
}

/** 시리즈의 이름이 바뀌었다 — 적던 칸과 되돌릴 걸음도 새 이름으로 */
export function renameGrid(g, pairs) {
  g.draft = renameDraft(g.draft, pairs);
  g.undo = g.undo.map((d) => renameDraft(d, pairs));
  g.redo = g.redo.map((d) => renameDraft(d, pairs));
}

/** 채우기 손잡이를 끈다 — 놓은 데까지 (위로도). 끄는 동안 빈 기간이 이어서 나오고 가장자리에서는 따라 움직인다. Esc 는 그만두기 */
function pullFill(w, box, e) {
  const g = w.grid;
  const s = boxOf(g.sel);
  e.preventDefault();
  box.setPointerCapture(e.pointerId);
  let y = e.clientY;
  const reach = (/** @type {number} */ r) => {
    const to = Math.max(0, Math.min(rowsOf(w) - 1, r));
    if (to === g.reach) return;
    g.reach = to;
    drawRows(w);          // 늘어난 줄의 높이를 먼저 — 그래야 거기까지 민다
    reveal(w, to, s.right);
  };
  const move = (ev) => { y = ev.clientY; reach(cellAt(w, ev).r); };
  const timer = setInterval(() => {   // 가장자리에 대고 있으면 한 줄씩 더
    const edge = box.getBoundingClientRect();
    const dir = y > edge.top + box.clientHeight - ROW ? 1 : y < edge.top + q(w, '.st-gh').offsetHeight + 4 ? -1 : 0;
    if (dir && g.reach != null) reach(g.reach + dir);
  }, 60);
  const end = () => {
    clearInterval(timer);
    box.removeEventListener('pointermove', move);
    box.removeEventListener('pointerup', up);
    box.removeEventListener('pointercancel', drop);
    document.removeEventListener('keydown', esc, true);
    g.reach = null;
  };
  const up = () => { const to = g.reach; end(); if (to != null) fillTo(w, to); drawRows(w); };
  const drop = () => { end(); drawRows(w); };
  const esc = (ev) => { if (ev.key === 'Escape') { ev.stopPropagation(); ev.preventDefault(); drop(); } };
  box.addEventListener('pointermove', move);
  box.addEventListener('pointerup', up);
  box.addEventListener('pointercancel', drop);
  document.addEventListener('keydown', esc, true);
}

function bind(w) {
  const g = w.grid;
  const box = q(w, '.st-grid');
  let frame = 0;
  let down = { r: -9, c: -9, at: 0 };
  const later = () => { frame ||= requestAnimationFrame(() => { frame = 0; if (w.el.isConnected && box.clientHeight) { drawHeadRow(w); drawRows(w); } }); };
  box.addEventListener('scroll', later, { passive: true });
  new ResizeObserver(later).observe(box);
  q(w, '.st-gi').addEventListener('blur', () => endEdit(w));
  box.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || e.target.closest('.st-gi') || !g.cols.length) return;
    if (e.target.closest('.st-fill')) { pullFill(w, box, e); return; }
    const edge = box.getBoundingClientRect();
    if (e.clientX - edge.left > box.clientWidth || e.clientY - edge.top > box.clientHeight) return;   // 스크롤 막대
    endEdit(w);
    const at = cellAt(w, e);
    if (at.c >= g.cols.length || at.r >= rowsOf(w)) return;
    const now = performance.now();
    const twice = !e.shiftKey && (at.r < 0 || (g.sel.r === at.r && g.sel.c === at.c)) && down.r === at.r && down.c === at.c && now - down.at < 450;   // 누를 때마다 줄을 다시 그리므로 dblclick 이 오지 않는다 — 직접 센다
    down = twice ? { r: -9, c: -9, at: 0 } : { ...at, at: now };
    if (twice && at.c >= 0) {
      e.preventDefault();
      const col = g.cols[at.c];
      if (at.r >= 0) startEdit(w);
      else if (!col.fresh && col.kind !== 'expr') host.open(w.tab, w.path, [col.name]);   // 머리행 — 그 시리즈의 창
      return;
    }
    const whole = at.r < 0 ? 'col' : at.c < 0 ? 'row' : '';
    const put = (/** @type {{r: number, c: number}} */ p, far) => {
      const from = far ? g.sel : { r: p.r, c: p.c };
      if (whole === 'col') g.sel = { r: 0, c: from.c, r2: g.total - 1, c2: Math.max(0, p.c) };
      else if (whole === 'row') g.sel = { r: from.r, c: 0, r2: Math.max(0, p.r), c2: g.cols.length - 1 };
      else { select(w, p.r, p.c, far); return; }
      drawHeadRow(w);
      drawRows(w);
    };
    if (at.r < 0 && at.c < 0) g.sel = { r: 0, c: 0, r2: g.total - 1, c2: g.cols.length - 1 };   // 왼쪽 위 모서리 — 모두
    if (at.r < 0 && at.c < 0) { drawHeadRow(w); drawRows(w); } else put(at, e.shiftKey);
    focusGrid(w);
    e.preventDefault();
    if (at.r < 0 && at.c < 0) return;
    box.setPointerCapture(e.pointerId);
    let last = `${at.r} ${at.c}`;
    const move = (ev) => {
      const p = cellAt(w, ev);
      const next = { r: whole === 'col' ? 0 : Math.max(0, Math.min(rowsOf(w) - 1, p.r)), c: whole === 'row' ? 0 : Math.max(0, Math.min(g.cols.length - 1, p.c)) };
      if (`${next.r} ${next.c}` === last) return;
      last = `${next.r} ${next.c}`;
      put(next, true);
    };
    const up = () => { box.removeEventListener('pointermove', move); box.removeEventListener('pointerup', up); box.removeEventListener('pointercancel', up); };
    box.addEventListener('pointermove', move);
    box.addEventListener('pointerup', up);
    box.addEventListener('pointercancel', up);
  });
  box.addEventListener('contextmenu', (e) => {
    if (e.target.closest('.st-gi')) return;
    e.preventDefault();
    const at = cellAt(w, e);
    const s = boxOf(g.sel);
    if (at.r >= 0 && at.c >= 0 && at.c < g.cols.length && at.r < rowsOf(w) && !(at.r >= s.top && at.r <= s.bottom && at.c >= s.left && at.c <= s.right)) select(w, at.r, at.c);
    cellMenu(w, e.clientX, e.clientY);
  });
  for (const type of /** @type {const} */ (['copy', 'cut'])) {
    box.addEventListener(type, (e) => {
      if (e.target.closest?.('.st-gi') || !g.cols.length) return;
      e.clipboardData.setData('text/plain', selectionText(w));
      e.preventDefault();
      e.stopPropagation();
      if (type === 'cut') clear(w);
    });
  }
  box.addEventListener('paste', (e) => {
    const text = e.clipboardData?.getData('text/plain') || '';
    if (e.target.closest?.('.st-gi') && !/[\t\n]./.test(text)) return;   // 치는 칸에 글 하나 — 그 칸이 받는다
    e.preventDefault();
    e.stopPropagation();
    endEdit(w, false);
    paste(w, text);
  });
}

/** 머리의 단추 (windows.js 의 onClick 이 부른다). 다뤘으면 true */
export function gridAct(w, act) {
  if (!w.grid) return false;
  if (act === 'grid-save') saveGrid(w).then(() => { if (w.el.isConnected && !w.el.hidden) focusGrid(w); });
  else if (act === 'grid-drop') dropDraft(w);
  else if (act === 'grid-add') addColumn(w);
  else return false;
  return true;
}

export function initGrid(hooks) { host = hooks; }
