// Equion 추가 기능 (D249): equion 이 Lectern 에 등록되어 있으면 사이드바에 'Equion' 탭 — 이 프로젝트의 .equion 파일과 그 객체 목록,
// 메인 화면(문서 탭 하나 — 화면 종류 'equion', path = .equion 파일, '' 는 시작 화면)에서 기능을 고르고 폼을 채워 실행하면 결과가 Lectern 문서 모양으로.
//
// - 계산은 Lectern 이 띄운 equion 작업 프로세스가 한다 (lectern/equion.py — POST /api/equion/call). Lectern 은 돌려받은 md 만 그린다
//   (표·차트는 본문과 같은 렌더러 — 사람이 고른 스타일·색 조합). 기능 목록과 폼은 equion 이 주는 catalog 그대로다.
// - 원칙 1 의 예외: 파일을 고치는 것은 사람이 '실행'·'만들기'를 누를 때 그 .equion 하나(와 새 .equion 하나)뿐 — equion 이 자물쇠·고친 차례로 쓴다.
//   폼을 채울 때 본 고친 차례를 함께 보내, 그사이 터미널의 Claude 가 고쳤으면 아무것도 하지 않고 알린다(conflict).
// - 터미널의 Claude 가 같은 파일을 고치면 감시(touched·others)로 목록과 화면을 다시 그린다.
// - 'Claude 에게 맡기기'는 요청 글을 터미널에 Enter 없이 넣는다 (D51). '문서로 보내기'는 사람이 경로를 정한 새 문서·편집 중인 문서에 넣고 저장은 사람이 (D65).
// - 규약 판 2 (D252 — equion 0.11 부터): 시작 화면·폼·폼의 값으로 실행·요청 글·아이콘·머리 한 줄을 equion 이 화면 자료로 보내고, 여기서는
//   화면 낱말(V2_UI — equiondata.js)로 그리기만 한다. equion 에 기능·흐름이 늘어도 이 파일은 그대로다. 판 1(equion 0.10.x)이면 예전 화면.

import { html, raw, setHtml } from './html.js';
import { S, on, emit } from './store.js';
import { getJSON, postJSON } from './api.js';
import { showMenu } from './ui.js';
import { setToc } from './toc.js';
import { setStatus } from './status.js';
import { clearChanges } from './diffmark.js';
import { setDocSource } from './docmenu.js';
import { renderMarkdown } from './markdown.js';
import { sanitizeHtml, prepareParts, resolveRef, finishPart, settlePart } from './doc.js';
import { renderCharts } from './charts.js';
import { renderMermaid } from './mermaid.js';
import { fitTables } from './tablefit.js';
import { createDoc } from './newdoc.js';
import { insertIntoDoc, editingDoc } from './editor.js';
import { askText, projectFiles } from './putmenu.js';
import { aiName } from './aitool.js';
import { $, $$, toast, copyText, basename, dirname, debounce, screenRect } from './util.js';
import { t } from './i18n.js';
import { fieldShape, nameLists, buildRequest, cleanEquionPath, demoteHeadings, V2_UI, groupSections, parseDo, fillPrompt, foldersOf, acceptsFile } from './equiondata.js';
import { showEquionDocs } from './help.js';

/** @type {{registered: boolean, ok?: boolean, tab?: string, version?: string, problem?: string}} */
let reg = { registered: false };
const isView = (pane) => !!pane?.eqv && !!pane.view?.classList.contains('eq-view');
const q = (pane, sel) => /** @type {any} */ (pane.view.querySelector(sel));
const KIND_ICON = { equation: 'i-text', model: 'i-gather', text: 'i-note', graph: 'i-chart', table: 'i-table' };

// ---- 작업 프로세스 -------------------------------------------------------------------

/** 요청 하나 — 오류면 {error, kind} 를 단 Error 를 던진다 */
async function call(tab, op, args = {}) {
  try {
    const r = await postJSON('/api/equion/call', { p: tab.id, op, args });
    if (Array.isArray(r.ops)) {   // 이 equion 이 받는 요청 (hello 의 ops — 0.10.1 부터) — '설명서' 단추를 정한다 (D251)
      eqOf(tab).ops = r.ops;
      syncDocs(tab);
    }
    if (r.protocol) eqOf(tab).protocol = r.protocol;   // 그 equion 과 정한 규약 판 — 2 면 화면 자료로 그린다 (D252)
    if (r.prompts && Object.keys(r.prompts).length) eqOf(tab).prompts = r.prompts;
    return r.result;
  } catch (e) {
    const err = /** @type {any} */ (e);
    err.kind = String(err.code || '').replace(/^equion_/, '') || 'internal';
    throw err;
  }
}

/** 탭마다의 상태 — 파일 목록·펼친 파일·개요 캐시·catalog */
function eqOf(tab) {
  return (tab.equion ??= { files: null, open: new Set(), outlines: new Map(), catalog: null, error: '', loading: false });
}

/** '설명서' 단추 — 작업 프로세스가 docs 요청을 받을 때만 (equion 0.10.1 — 옛 equion 이면 없다, D251) */
const hasDocs = (tab) => (eqOf(tab).ops || []).includes('docs');
function syncDocs(tab) {
  for (const pane of tab.panes || []) {
    const b = isView(pane) ? pane.view.querySelector('.eq-bar [data-act="docs"]') : null;
    if (b) /** @type {HTMLElement} */ (b).hidden = !hasDocs(tab);
  }
}

async function loadCatalog(tab) {
  const st = eqOf(tab);
  if (!st.catalog) st.catalog = await call(tab, 'catalog');
  return st.catalog;
}

async function loadList(tab) {
  const st = eqOf(tab);
  st.loading = true;
  try {
    const r = await call(tab, 'list');
    st.files = r.files;
    st.error = '';
  } catch (e) {
    st.error = /** @type {any} */ (e).message;
  } finally {
    st.loading = false;
  }
  return st.files || [];
}

async function loadOutline(tab, path) {
  const o = await call(tab, 'outline', { path });
  eqOf(tab).outlines.set(path, o);
  return o;
}

// ---- 사이드바 -------------------------------------------------------------------------

const side = () => $('#lec-equion-list');
let panelShown = false;

function fileRow(f, st) {
  const open = st.open.has(f.path);
  const tip = [f.title, f.path, f.revision != null ? t('고친 차례 {n}', { n: f.revision }) : ''].filter(Boolean).join('\n');
  return html`<div class="row eq-file" tabindex="-1" data-eq="${f.path}" aria-expanded="${open ? 'true' : 'false'}" style="--d:0" title="${tip}"><span class="caret${open ? ' open' : ''}" data-toggle aria-hidden="true"></span><svg class="ficon" aria-hidden="true"><use href="#i-file"/></svg><span class="label">${f.path}</span></div>`;
}

function objectRows(f, st) {
  const o = st.outlines.get(f.path);
  if (!o) return html`<div class="row eq-more" style="--d:1"><span class="caret-space"></span><span class="label">${t('읽는 중…')}</span></div>`;
  const rows = [html`<div class="row eq-obj" tabindex="-1" data-eq="${f.path}" data-obj="" style="--d:1" title="${t('파일 개요 — 시리즈·객체·낡은 결과·최근에 한 일')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#i-toc"/></svg><span class="label">${t('개요 · 시리즈 {n}개', { n: o.series.length })}</span></div>`];
  for (const x of o.objects) {
    const icon = (x.icon && V2_ICON[x.icon]) || KIND_ICON[x.kind] || 'i-text';   // 판 2 는 equion 이 아이콘 낱말을 준다
    rows.push(html`<div class="row eq-obj${x.stale ? ' stale' : ''}" tabindex="-1" data-eq="${f.path}" data-obj="${x.name}" style="--d:1" title="${[x.info, x.stale ? t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 하면 맞습니다') : ''].filter(Boolean).join('\n')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#${icon}"/></svg><span class="label"><span class="eq-kind">${x.label}</span> ${x.name}</span>${x.stale ? html`<span class="eq-stale">${t('낡음')}</span>` : ''}</div>`);
  }
  return rows;
}

function renderSide() {
  const tab = S.tab;
  const list = side();
  if (!list) return;
  const info = $('#lec-equion-info');
  if (!tab) {
    info.textContent = t('프로젝트 폴더를 열면 그 안의 Equion 파일이 보입니다');
    setHtml(list, '');
    return;
  }
  if (!reg.ok) {
    info.textContent = reg.problem || '';
    setHtml(list, '');
    return;
  }
  const st = eqOf(tab);
  const word = ($('#lec-equion-filter').value || '').trim().toLowerCase();
  const files = (st.files || []).filter((f) => !word || f.path.toLowerCase().includes(word) || (f.title || '').toLowerCase().includes(word));
  if (st.error) info.textContent = t('Equion 파일을 읽지 못했습니다: {error}', { error: st.error });
  else if (!st.files) info.textContent = t('읽는 중…');
  else if (!st.files.length) info.textContent = t('이 폴더에 Equion 파일(.equion)이 없습니다 — 위의 + 로 새로 만듭니다');
  else info.textContent = word && !files.length ? t('맞는 파일이 없습니다') : '';
  setHtml(list, files.map((f) => (st.open.has(f.path) ? [fileRow(f, st), objectRows(f, st)] : fileRow(f, st))));
  markCurrent();
}

/** 보고 있는 파일·객체의 행을 강조 */
function markCurrent() {
  const pane = S.pane;
  const v = isView(pane) ? pane.eqv : null;
  for (const r of $$('.row', side())) {
    const here = !!v && r.dataset.eq === v.path && (r.classList.contains('eq-file') ? false : (r.dataset.obj || '') === (v.name || ''));
    r.classList.toggle('active', here);
  }
}

async function toggleFile(path) {
  const tab = S.tab;
  const st = eqOf(tab);
  if (st.open.has(path)) st.open.delete(path);
  else {
    st.open.add(path);
    if (!st.outlines.has(path)) loadOutline(tab, path).then(renderSide, (e) => toast(e.message, 'error'));
  }
  renderSide();
}

function onSideClick(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row'));
  if (!row?.dataset.eq) return;
  if (row.classList.contains('eq-file')) {
    if (/** @type {HTMLElement} */ (e.target).closest('[data-toggle]')) { toggleFile(row.dataset.eq); return; }
    openEquion(row.dataset.eq);
    if (!eqOf(S.tab).open.has(row.dataset.eq)) toggleFile(row.dataset.eq);
    return;
  }
  if (row.classList.contains('eq-obj')) openEquion(row.dataset.eq, row.dataset.obj || '');
}

function onSideMenu(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row'));
  if (!row?.dataset.eq) return;
  e.preventDefault();
  const path = row.dataset.eq;
  const name = row.dataset.obj || '';
  showMenu(e.clientX, e.clientY, [
    { label: t('열기'), action: () => openEquion(path, name) },
    { label: t('{ai} 에게 맡기기', { ai: aiName() }), tip: t('이 파일로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)'), send: true, action: () => emit('term-paste', askPrompt(path, name)) },
    { label: t('경로 복사'), action: () => copyText(path) },
  ]);
}

/** 사이드바 탭이 보일 때·감시가 알릴 때 목록을 다시 */
async function refreshList(tab = S.tab) {
  if (!tab || !reg.ok) return;
  const st = eqOf(tab);
  const before = new Map((st.files || []).map((f) => [f.path, f.revision]));
  const files = await loadList(tab);
  const changed = files.filter((f) => before.has(f.path) && before.get(f.path) !== f.revision).map((f) => f.path);
  const listed = files.length !== before.size || files.some((f) => !before.has(f.path));   // 파일이 생기거나 없어졌다
  for (const p of [...st.outlines.keys()]) if (!files.some((f) => f.path === p)) st.outlines.delete(p);
  await Promise.all(changed.filter((p) => st.open.has(p) || st.outlines.has(p)).map((p) => loadOutline(tab, p).catch(() => st.outlines.delete(p))));
  if (tab === S.tab) renderSide();
  for (const pane of tab.panes || []) {
    if (isView(pane) && !pane.eqv.path && listed && isV2(tab)) refreshStartBlocks(pane);   // 시작 화면의 목록 (적던 폼은 그대로)
    if (!isView(pane) || !pane.eqv.path) continue;
    const f = files.find((x) => x.path === pane.eqv.path);
    if (!f) noteGone(pane);
    else if (f.revision !== pane.eqv.revision && !pane.eqv.running) fileChanged(pane);
  }
}
const refreshSoon = debounce(() => refreshList(), 400);

// ---- 메인 화면 -------------------------------------------------------------------------

/** 파일(과 그 안의 이름)을 문서 탭에 연다 — 파일마다 탭 하나 */
export function openEquion(path, name = '') {
  emit('open', { type: 'equion', path, hash: name });
}

function skeleton(pane) {
  return [html`<header class="parts-head eq-head">
    <div class="parts-top"><h1 class="eq-title"></h1><span class="act-where eq-where"></span></div>
  </header>`, html`<div class="parts-bar eq-bar">
    <span class="eq-groups" role="toolbar" aria-label="${t('Equion 기능')}"></span>
    <span class="tb-spacer"></span>
    <button type="button" class="parts-send" data-act="overview" title="${t('파일 개요 — 시리즈·객체·낡은 결과·최근에 한 일')}">${t('개요')}</button>
    <button type="button" class="parts-send" data-act="send" title="${t('보이는 결과를 새 문서나 편집 중인 문서로 보냅니다 — 저장은 직접')}">${t('문서로 보내기…')}</button>
    <button type="button" class="parts-send" data-act="copy" title="${t('보이는 결과를 Markdown 으로 복사합니다')}">${t('복사')}</button>
    <button type="button" class="parts-send" data-act="docs" hidden title="${t('사용설명서의 Equion 장(8장)을 따로 창에서 봅니다 — 설치한 equion 이 낸 화면 설명 · 따라하기 · 명령줄 설명서, 옆에 두고 따라 해 보세요')}">${t('설명서')}</button>
    <button type="button" class="parts-send" data-act="ai" title="${t('이 파일로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)')}">${t('{ai} 에게 맡기기', { ai: aiName() })}</button>
  </div>`, html`<div class="eq-notice" role="status" hidden></div>`,
  html`<div class="eq-before" hidden></div>`,
  html`<form class="eq-form" hidden autocomplete="off"></form>`,
  html`<div class="eq-after" hidden></div>`,
  html`<p class="eq-cmd" hidden></p>`,
  html`<div class="eq-out md-body"></div>`];
}

/**
 * Equion 화면을 칸에 그린다 (화면 종류 'equion' — path 는 .equion 파일, '' 는 시작 화면. hash 는 볼 이름)
 * @param {Pane} pane
 * @param {string} path
 * @param {ShowOptions} [options]
 */
export async function showEquion(pane, path, { hash = '', scrollTop } = {}) {
  pane.renderId += 1;
  const id = pane.renderId;
  const { view } = pane;
  const name = decodeURIComponent(String(hash || '').replace(/^#/, ''));
  const kept = isView(pane) && pane.eqv.path === path;
  if (!kept) {
    pane.eqv = { path, name, revision: null, outline: null, action: null, analysis: null, md: '', running: false, values: {}, shown: '', form: null, formSeq: 0, lastSent: '' };
    view.className = 'eq-view';
    delete view.dataset.docPath;
    setHtml(view, skeleton(pane));
    setDocSource(pane, null);
    clearChanges(pane);
  }
  const st = pane.eqv;
  st.name = name;
  setStatus({ text: path ? t('Equion: {path}', { path }) : t('Equion') }, pane);
  if (!path) {
    await drawStart(pane);
    emit('rendered', pane);
    return true;
  }
  q(pane, '.eq-title').textContent = basename(path);
  try {
    if (!reg.ok) throw Object.assign(new Error(reg.problem || t('Equion 이 등록되어 있지 않습니다 — 터미널에서 equion lectern install 을 치면 등록됩니다')), { kind: 'missing' });
    const [catalog, outline] = await Promise.all([loadCatalog(pane.tab), loadOutline(pane.tab, path)]);
    if (id !== pane.renderId) return true;
    syncDocs(pane.tab);
    st.outline = outline;
    st.revision = outline.revision;
    drawHead(pane);
    drawGroups(pane, catalog);
    if (!kept || st.shown !== `view:${name}`) await viewName(pane, name);
    showPending(pane);
  } catch (e) {
    showError(pane, e);
  }
  if (!kept) pane.scroller.scrollTop = (typeof scrollTop === 'function' ? scrollTop() : scrollTop) ?? 0;
  markCurrent();
  emit('rendered', pane);
  return true;
}

function drawHead(pane) {
  const o = pane.eqv.outline;
  q(pane, '.eq-title').textContent = o.title || basename(pane.eqv.path);
  if (o.head) { q(pane, '.eq-where').textContent = o.head; return; }   // 판 2 — 머리 한 줄도 equion 이
  const range = o.range ? `${o.range[0]}~${o.range[1]}` : t('기간 없음');
  const freq = { Q: t('분기'), M: t('월'), A: t('연') }[o.freq] || o.freq || '';
  q(pane, '.eq-where').textContent = t('{file} · {freq} {range} · 표본 {smpl} · 고친 차례 {rev}',
    { file: pane.eqv.path, freq, range, smpl: o.smpl ? o.smpl.join('~') : '–', rev: o.revision ?? '–' });
}

function drawGroups(pane, catalog) {
  const box = q(pane, '.eq-groups');
  setHtml(box, catalog.groups.map((g) => html`<button type="button" class="parts-send eq-group" data-group="${g}" aria-haspopup="menu">${g}</button>`));
}

function groupMenu(pane, button) {
  const catalog = eqOf(pane.tab).catalog;
  const g = button.dataset.group;
  const items = catalog.actions.filter((a) => a.group === g).map((a) => ({
    label: a.label, hint: a.name, tip: [a.help, a.example].filter(Boolean).join('\n'), action: () => chooseAction(pane, a),
  }));
  const r = screenRect(button);
  showMenu(r.left, r.bottom + 2, items);
}

/** 개요나 이름 하나를 본다 (작업 프로세스의 view — 파일을 바꾸지 않는다) */
async function viewName(pane, name) {
  const st = pane.eqv;
  try {
    const r = await call(pane.tab, 'view', name ? { path: st.path, name } : { path: st.path });
    st.shown = `view:${name}`;
    await drawOut(pane, r.md, '');
  } catch (e) {
    showError(pane, e);
  }
}

/** 결과 md 를 본문과 같은 규칙으로 */
async function drawOut(pane, md, command) {
  const st = pane.eqv;
  st.md = md;
  const out = q(pane, '.eq-out');
  const { html: markup } = renderMarkdown(md, { math: S.config.math !== false });
  setHtml(out, raw(sanitizeHtml(markup)));
  prepareParts(out);
  finishPart(out, st.path, pane.tab);
  fitTables(out);
  const cmd = q(pane, '.eq-cmd');
  cmd.hidden = !command;
  if (command) setHtml(cmd, html`${t('같은 일을 터미널에서:')} <code>equion ${st.path} ${command}</code>`);
  setToc(pane, out);
  if (out.querySelector('pre.mermaid, pre.lec-chart')) {
    await renderMermaid(out);
    await renderCharts(out, { tab: pane.tab, path: st.path, sanitize: sanitizeHtml, resolveRef });
    settlePart(out);
  }
  notice(pane, '');
}

function notice(pane, text, more = null) {
  const box = q(pane, '.eq-notice');
  if (!box) return;
  box.hidden = !text;
  box.classList.toggle('bad', !!more?.bad);
  const btn = !more?.button ? '' : more.button.do
    ? html` <button type="button" class="text-btn" data-do="${doAttr(more.button.do)}">${more.button.label}</button>`
    : html` <button type="button" class="text-btn" data-act="${more.button.act}">${more.button.label}</button>`;
  setHtml(box, text ? html`<span>${text}</span>${btn}` : '');
}

function showError(pane, e) {
  const err = /** @type {any} */ (e);
  const kind = err.kind || 'internal';
  if (kind === 'conflict') notice(pane, err.message, { bad: true, button: { act: 'reload', label: t('다시 읽기') } });
  else if (kind === 'gone' || kind === 'busy') notice(pane, err.message, { bad: true, button: { act: 'retry', label: t('다시 하기') } });
  else notice(pane, err.message || String(e), { bad: true });
}

/** 감시가 알림: 그사이 파일이 바뀜 (터미널의 Claude 등) — 보기(개요·객체)를 보던 중이면 다시 그리고, 실행 결과를 보던 중이면 지우지 않고 알린다. 폼의 값은 그대로 */
async function fileChanged(pane) {
  const st = pane.eqv;
  try {
    const o = await loadOutline(pane.tab, st.path);
    const was = st.revision;
    st.outline = o;
    st.revision = o.revision;
    drawHead(pane);
    if (st.form?.scope === 'file') refreshFormV2(pane, '');
    else if (st.action) refreshLists(pane);
    if (st.shown.startsWith('view:')) {
      await viewName(pane, st.name);
      notice(pane, t('파일이 바뀌어 다시 읽었습니다 (고친 차례 {a} → {b})', { a: was ?? '–', b: o.revision }));
    } else notice(pane, t('파일이 바뀌었습니다 (고친 차례 {a} → {b}) — 폼은 새 내용으로 실행합니다', { a: was ?? '–', b: o.revision }), { button: { act: 'overview', label: t('개요 보기') } });
  } catch (e) {
    showError(pane, e);
  }
}

function noteGone(pane) {
  notice(pane, t('파일이 없어졌습니다 — 옮겼거나 지웠을 수 있습니다'), { bad: true });
}

// ---- 폼 -------------------------------------------------------------------------------

function chooseAction(pane, action) {
  const st = pane.eqv;
  st.action = action;
  st.analysis = null;
  st.values = {};
  if (isV2(pane.tab)) {   // 판 2 — 칸은 equion 이 (보던 이름을 첫 칸에 넣는 것도)
    openFormV2(pane, action.name, {}).then(() => q(pane, '.eq-form input:not([type=hidden]), .eq-form textarea, .eq-form select')?.focus());
    return;
  }
  if (st.name && action.args[0] && ['model', 'name', 'series', 'target'].includes(action.args[0].kind)) {   // 보던 이름을 첫 칸에 (모형 칸은 모형일 때만)
    const x = st.outline?.objects.find((o) => o.name === st.name);
    const isSeries = (st.outline?.series || []).some((s) => s.name === st.name);
    const fits = { model: x?.kind === 'model', series: isSeries }[action.args[0].kind] ?? true;
    if (fits) st.values[`a:${action.args[0].name}`] = st.name;
  }
  drawForm(pane);
  q(pane, '.eq-form input, .eq-form textarea, .eq-form select')?.focus();
}

function datalists(pane) {
  const lists = nameLists(pane.eqv.outline);
  return Object.entries(lists).map(([k, names]) => html`<datalist id="eq-${pane.renderId}-${k}">${names.map((n) => html`<option value="${n}"></option>`)}</datalist>`);
}

function refreshLists(pane) {
  const form = q(pane, '.eq-form');
  for (const d of $$('datalist', form)) d.remove();
  const holder = document.createElement('div');
  setHtml(holder, datalists(pane));
  form.append(...holder.children);
}

function field(pane, key, f, label) {
  const shape = fieldShape(f);
  const v = pane.eqv.values[key];
  const tip = f.help || '';
  const listId = shape.list ? `eq-${pane.renderId}-${shape.list}` : '';
  let input;
  if (shape.input === 'check') {
    return html`<label class="eq-field eq-check" title="${tip}"><input type="checkbox" name="${key}"${(v ?? f.default) === true ? html` checked` : ''}> <span>${label}</span><small>${tip}</small></label>`;
  }
  if (shape.input === 'select') {
    const choices = f.kind === 'analysis' ? (pane.eqv.action.analyses || []).map((a) => [a.name, `${a.label} (${a.name})`]) : (f.choices || []).map((c) => [c, c]);
    const cur = v ?? (f.default ?? '');
    input = html`<select name="${key}">${f.kind === 'analysis' || f.default == null ? html`<option value="">${t('— 고르기 —')}</option>` : ''}${choices.map(([c, l]) => html`<option value="${c}"${String(cur) === c ? html` selected` : ''}>${l}</option>`)}</select>`;
  } else if (shape.input === 'textarea') {
    input = html`<textarea name="${key}" rows="${f.kind === 'text' ? 5 : 3}" spellcheck="false" placeholder="${shape.many ? t('한 줄에 하나씩') : ''}">${v ?? ''}</textarea>`;
  } else {
    const ph = shape.many ? t('여럿이면 빈칸으로') : f.kind === 'period' ? t('예: 2015Q1') : f.default != null && f.default !== '' ? String(f.default) : '';
    input = html`<input type="${shape.input === 'number' ? 'number' : 'text'}" name="${key}" value="${v ?? ''}" spellcheck="false" placeholder="${ph}"${listId ? html` list="${listId}"` : ''}${shape.input === 'number' && f.type === 'float' ? html` step="any"` : ''}>`;
  }
  const need = key.startsWith('a:') && f.nargs !== '?' && f.nargs !== '*';
  return html`<label class="eq-field" title="${tip}"><span class="eq-label">${label}${need ? html`<b aria-label="${t('꼭 적기')}">*</b>` : ''}</span>${input}<small>${tip}</small></label>`;
}

function drawForm(pane) {
  const st = pane.eqv;
  const a = st.action;
  const form = q(pane, '.eq-form');
  form.hidden = !a;
  if (!a) { st.form = null; setHtml(form, ''); return; }
  const fields = [
    ...a.args.map((g) => field(pane, `a:${g.name}`, g, g.label || g.name)),
    ...a.options.filter((o) => o.type !== 'dict').map((o) => field(pane, `o:${o.name}`, o, `--${o.name}`)),
  ];
  if (a.name === 'an' && st.analysis) fields.push(...(st.analysis.options || []).map((o) => field(pane, `x:${o.name}`, o, `--${o.name}`)));
  const changes = a.changes || (a.changes_if && !!st.values[`o:${a.changes_if}`]);
  setHtml(form, [html`<div class="eq-form-head"><b>${a.label}</b> <code>${a.name}</code><span class="eq-help">${a.help}</span><button type="button" class="text-btn" data-act="close-form">${t('닫기')}</button></div>`,
    html`<div class="eq-fields">${fields}</div>`,
    a.example ? html`<p class="eq-example">${t('예:')} <code>${a.example}</code></p>` : '',
    html`<div class="eq-form-acts"><button type="submit" class="primary">${changes ? t('실행 — 파일을 고칩니다') : t('실행')}</button><span class="eq-run-info" aria-live="polite"></span><button type="button" class="text-btn" data-act="stop" hidden>${t('그만두기')}</button></div>`,
    datalists(pane)]);
}

function readForm(pane) {
  const values = {};
  for (const el of /** @type {any[]} */ ($$('[name]', q(pane, '.eq-form')))) values[el.name] = el.type === 'checkbox' ? el.checked : el.value;
  return values;
}

function onFormInput(pane, e) {
  const st = pane.eqv;
  st.values = readForm(pane);
  const el = /** @type {HTMLSelectElement} */ (e.target);
  if (st.action?.name === 'an' && el.name === 'a:analysis') {   // 분석을 고르면 그 분석의 선택지
    st.analysis = (st.action.analyses || []).find((x) => x.name === el.value) || null;
    drawForm(pane);
  } else if (st.action?.changes_if && el.name === `o:${st.action.changes_if}`) {
    const btn = q(pane, '.eq-form [type=submit]');
    if (btn) btn.textContent = el.value.trim() ? t('실행 — 파일을 고칩니다') : t('실행');
  }
}

async function runForm(pane) {
  const st = pane.eqv;
  const a = st.action;
  if (!a || st.running) return;
  const info = q(pane, '.eq-run-info');
  let req;
  if (st.form) {   // 판 2 — 칸의 글 그대로 (인자로 바꾸는 것은 equion 이)
    req = { path: st.path, action: st.form.action, values: readFormV2(pane), revision: st.revision };
  } else {
    st.values = readForm(pane);
    const { args, opts, missing } = buildRequest(a, st.values, st.analysis);
    if (missing.length) {
      info.textContent = t('꼭 적을 칸이 비었습니다: {names}', { names: missing.map((n) => a.args.find((g) => g.name === n)?.label || n).join(', ') });
      return;
    }
    req = { path: st.path, action: a.name, args, opts, revision: st.revision };
  }
  st.running = true;
  st.runNote = '';
  info.textContent = t('계산하는 중…');
  q(pane, '.eq-form [data-act=stop]').hidden = false;
  q(pane, '.eq-form [type=submit]').disabled = true;
  try {
    const r = await call(pane.tab, 'run', req);
    // 판 2 의 폼은 고친 뒤 새 내용으로 다시 그려진다 — 그때도 이 한 줄이 남게 (runNote, drawFormV2)
    st.runNote = r.changed ? t('고쳤습니다 — {summary}', { summary: r.summary || '' }) : t('끝났습니다');
    await afterFileRun(pane, req.action, r);
    const info2 = q(pane, '.eq-run-info');
    if (info2) info2.textContent = st.runNote;
  } catch (e) {
    const info2 = q(pane, '.eq-run-info');
    if (info2) info2.textContent = '';
    showError(pane, e);
  } finally {
    st.running = false;
    const stop = q(pane, '.eq-form [data-act=stop]');
    if (stop) stop.hidden = true;
    const sub = q(pane, '.eq-form [type=submit]');
    if (sub) sub.disabled = false;
  }
}

/** 실행한 결과를 그린다 — 고쳤으면 개요·머리·사이드바, 판 2 의 폼은 새 내용으로 (이름 후보) */
async function afterFileRun(pane, action, r) {
  const st = pane.eqv;
  st.shown = `run:${action}`;
  await drawOut(pane, r.md, r.command);
  if (r.changed && r.outline) {
    st.outline = r.outline;
    st.revision = r.outline.revision;
    eqOf(pane.tab).outlines.set(st.path, r.outline);
    const f = (eqOf(pane.tab).files || []).find((x) => x.path === st.path);
    if (f) f.revision = r.outline.revision;
    drawHead(pane);
    if (st.form) refreshFormV2(pane, '');
    else refreshLists(pane);
    renderSide();
  }
}

// ---- 시작 화면 · 새 파일 ------------------------------------------------------------------

async function drawStart(pane) {
  q(pane, '.eq-title').textContent = t('Equion');
  q(pane, '.eq-where').textContent = reg.ok ? t('equion {v} · 이 프로젝트의 Equion 파일', { v: reg.version || '' }) : '';
  for (const b of $$('.eq-bar [data-act]', pane.view)) /** @type {HTMLElement} */ (b).hidden = b.dataset.act !== 'ai' && !(b.dataset.act === 'docs' && hasDocs(pane.tab));
  const out = q(pane, '.eq-out');
  if (!reg.ok) {
    setHtml(out, html`<p class="act-empty">${reg.problem || t('Equion 이 등록되어 있지 않습니다 — 터미널에서 equion lectern install 을 치면 등록됩니다')}</p>`);
    return;
  }
  if (eqOf(pane.tab).protocol == null) await loadList(pane.tab);   // 그 equion 과 정할 판을 안다
  if (isV2(pane.tab)) { await drawStartV2(pane); return; }
  const files = await projectFiles((f) => /\.(csv|xlsx|xls)$/i.test(f.path)).catch(() => []);
  let examples = [];
  try { examples = (await loadCatalog(pane.tab)).examples || []; } catch { /* 작업 프로세스가 뜨지 못함 — 아래에서 알린다 */ }
  const form = q(pane, '.eq-form');
  form.hidden = false;
  form.classList.add('eq-new');
  setHtml(form, [html`<div class="eq-form-head"><b>${t('새 Equion 파일')}</b><span class="eq-help">${t('자료·식·모형·결과·한 일을 파일 하나에 — 사람은 이 화면에서, Claude 는 터미널에서 같은 파일로 일합니다')}</span></div>`,
    html`<div class="eq-fields">
      <label class="eq-field"><span class="eq-label">${t('경로')}<b>*</b></span><input type="text" name="path" spellcheck="false" placeholder="${t('예: 분석/소비.equion')}"><small>${t('이 프로젝트 안, 이미 있는 폴더에 — 같은 이름이 있으면 만들지 않습니다')}</small></label>
      <label class="eq-field"><span class="eq-label">${t('제목')}</span><input type="text" name="title" spellcheck="false"></label>
      <label class="eq-field"><span class="eq-label">${t('자료')}</span><select name="source">
        <option value="example">${t('예제 자료')}</option><option value="data">${t('자료 파일(csv·xlsx)')}</option><option value="empty">${t('빈 파일(주기·기간만)')}</option></select></label>
      <label class="eq-field" data-src="example"><span class="eq-label">${t('예제 자료')}</span><select name="example">${examples.map((x) => html`<option value="${x.name}"${x.name === 'macro_q' ? html` selected` : ''}>${x.name} — ${x.desc || ''}</option>`)}</select></label>
      <label class="eq-field" data-src="data" hidden><span class="eq-label">${t('자료 파일')}</span><input type="text" name="data" list="eq-start-files" spellcheck="false" placeholder="${t('예: 자료/분기.xlsx')}"><datalist id="eq-start-files">${files.map((f) => html`<option value="${f.path}"></option>`)}</datalist><small>${t('첫 열이 시점인 표')}</small></label>
      <label class="eq-field" data-src="empty" hidden><span class="eq-label">${t('주기')}</span><select name="freq"><option value="Q">${t('분기')}</option><option value="M">${t('월')}</option><option value="A">${t('연')}</option></select></label>
      <label class="eq-field" data-src="empty" hidden><span class="eq-label">${t('처음')}</span><input type="text" name="start" placeholder="2000Q1"></label>
      <label class="eq-field" data-src="empty" hidden><span class="eq-label">${t('끝')}</span><input type="text" name="end" placeholder="2024Q4"></label>
    </div>`,
    html`<div class="eq-form-acts"><button type="submit" class="primary">${t('만들기')}</button><span class="eq-run-info" aria-live="polite"></span></div>`]);
  const st = eqOf(pane.tab);
  if (!st.files) await loadList(pane.tab);
  const md = (st.files || []).length
    ? [`## ${t('이 프로젝트의 Equion 파일')}`, '', ...(st.files || []).map((f) => `- [${f.path}](#${encodeURIComponent(f.path)})${f.title ? ` — ${f.title}` : ''}`)].join('\n')
    : t('이 프로젝트에는 아직 Equion 파일이 없습니다. 위에서 예제 자료로 하나 만들어 보세요.');
  setHtml(out, raw(sanitizeHtml(renderMarkdown(md).html)));
  for (const a of $$('a[href^="#"]', out)) a.addEventListener('click', (e) => { e.preventDefault(); openEquion(decodeURIComponent(a.getAttribute('href').slice(1))); });
  if (st.error) notice(pane, t('Equion 파일을 읽지 못했습니다: {error}', { error: st.error }), { bad: true });
}

async function createFile(pane) {
  const values = readForm(pane);
  const info = q(pane, '.eq-run-info');
  const path = cleanEquionPath(values.path);
  if (!path) {
    info.textContent = t('경로를 적으세요 — 이 프로젝트 안의 상대 경로(예: 분석/소비.equion)');
    return;
  }
  /** @type {Record<string, any>} */
  const args = { path, ...(values.title ? { title: values.title } : {}) };
  if (values.source === 'example') args.example = values.example;
  else if (values.source === 'data') {
    if (!values.data.trim()) { info.textContent = t('자료 파일을 적으세요'); return; }
    args.data = values.data.trim();
  } else Object.assign(args, { freq: values.freq, start: values.start.trim(), end: values.end.trim() });
  info.textContent = t('만드는 중…');
  try {
    await call(pane.tab, 'new', args);
    const st = eqOf(pane.tab);
    st.open.add(path);
    await refreshList(pane.tab);
    toast(t('만들었습니다: {path}', { path }));
    openEquion(path);
  } catch (e) {
    info.textContent = /** @type {any} */ (e).message;
  }
}

// ---- 판 2 — equion 이 보낸 화면 자료를 화면 낱말로 그린다 (D252) --------------------------------------
// 시작 화면(screen)·폼(form)·실행(run 의 values)의 무엇은 모두 equion 이 정한다. 여기는 낱말(V2_UI)을 그리기만 — 모르는 칸은 글 칸으로.

const isV2 = (tab) => (eqOf(tab).protocol || 1) >= 2;
const V2_ICON = { equation: 'i-text', model: 'i-gather', note: 'i-note', chart: 'i-chart', table: 'i-table', other: 'i-text' };
const doAttr = (cmd) => JSON.stringify(cmd || {});

/** 지금 보던 폴더 — 이 탭의 다른 칸에서 보던 문서·폴더 개요 (새 파일의 '둘 곳' 처음 값) */
function viewFolder(tab) {
  for (const p of tab.panes || []) {
    const c = p.current;
    if (!c) continue;
    if (c.type === 'overview' || c.type === 'parts') return c.path || '';
    if ((c.type === 'doc' || c.type === 'code') && c.path) return dirname(c.path);
  }
  return '';
}

const startContext = (tab) => { const folder = viewFolder(tab); return folder ? { folder } : {}; };
const formContext = (pane) => (pane.eqv.path ? { name: pane.eqv.name || '' } : startContext(pane.tab));

/** 폴더 고르기의 목록 — '새 문서'와 같은 폴더들 (빈 폴더도 — D114), 못 받으면 파일들의 폴더 */
async function folderChoices(tab, files) {
  try {
    const { folders } = await getJSON(`/api/folders?p=${encodeURIComponent(tab.id)}`);
    return [...folders].filter(Boolean).sort((a, b) => a.localeCompare(b));
  } catch {
    return foldersOf(files.map((f) => f.path));
  }
}

async function drawStartV2(pane) {
  const tab = pane.tab;
  let screen;
  try {
    screen = await call(tab, 'screen', { name: 'start', context: startContext(tab) });
  } catch (e) {
    showError(pane, e);
    return;
  }
  q(pane, '.eq-title').textContent = screen.title || t('Equion');
  q(pane, '.eq-where').textContent = screen.sub || '';
  const pre = [];
  const post = [];
  let formBlock = null;
  for (const b of screen.blocks || []) {
    if (b.type === 'form' && !formBlock) formBlock = b;
    else (formBlock ? post : pre).push(b);
  }
  const before = q(pane, '.eq-before');
  const after = q(pane, '.eq-after');
  setHtml(before, pre.map(blockHtml));
  setHtml(after, post.map(blockHtml));
  before.hidden = !pre.length;
  after.hidden = !post.length;
  setHtml(q(pane, '.eq-out'), '');
  if (formBlock) await openFormV2(pane, formBlock.action, formBlock.values || {});
  else q(pane, '.eq-form').hidden = true;
  showPending(pane);
}

/** 시작 화면의 폼 밖 블록만 다시 (파일 목록 · '예제로 바로 시작') — 적던 폼은 건드리지 않는다 */
async function refreshStartBlocks(pane) {
  try {
    const screen = await call(pane.tab, 'screen', { name: 'start', context: startContext(pane.tab) });
    if (pane.eqv.path || !isView(pane)) return;
    const pre = [];
    const post = [];
    let seen = false;
    for (const b of screen.blocks || []) {
      if (b.type === 'form' && !seen) seen = true;
      else (seen ? post : pre).push(b);
    }
    const before = q(pane, '.eq-before');
    const after = q(pane, '.eq-after');
    setHtml(before, pre.map(blockHtml));
    setHtml(after, post.map(blockHtml));
    before.hidden = !pre.length;
    after.hidden = !post.length;
  } catch { /* 다음 알림 때 다시 */ }
}

/** 블록 하나 — md · list · buttons (form 은 폼 자리에) */
function blockHtml(b) {
  if (b.type === 'md') return html`<div class="eq-block md-body">${raw(sanitizeHtml(renderMarkdown(String(b.md || '')).html))}</div>`;
  const title = b.title ? html`<div class="eq-block-title">${b.title}</div>` : '';
  if (b.type === 'list') {
    const items = b.items || [];
    return html`<section class="eq-block eq-list">${title}${items.length
      ? items.map((x) => html`<button type="button" class="eq-list-item" data-do="${doAttr(x.do)}" title="${x.tip || x.desc || ''}"><span class="eq-list-label">${x.label}</span>${x.desc ? html`<small>${x.desc}</small>` : ''}</button>`)
      : html`<p class="eq-empty">${b.empty || ''}</p>`}</section>`;
  }
  if (b.type === 'buttons') {
    return html`<section class="eq-block eq-buttons">${title}<div class="eq-button-row">${(b.items || []).map((x) => html`<button type="button" class="${x.primary ? 'primary' : 'parts-send'}" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${x.label}</button>`)}</div>${b.note ? html`<p class="eq-note">${b.note}</p>` : ''}</section>`;
  }
  return '';
}

/** 폼을 연다 — 처음 값·이름 후보·도움말은 equion 이 */
async function openFormV2(pane, action, values = {}) {
  const st = pane.eqv;
  st.lastSent = '';
  st.runNote = '';
  st.formSeq += 1;
  const seq = st.formSeq;
  const args = { action, values, context: formContext(pane) };
  if (st.path) args.path = st.path;
  try {
    const f = await call(pane.tab, 'form', args);
    if (seq !== st.formSeq) return;
    await drawFormV2(pane, f);
  } catch (e) {
    showError(pane, e);
  }
}

const fieldOf = (pane, name) => (pane.eqv.form?.fields || []).find((x) => x.name === name) || null;

function readFormV2(pane) {
  const values = { ...(pane.eqv.values || {}) };   // 칸이 없는 값(equion 이 기억할 것)도 그대로 돌려보낸다
  for (const el of /** @type {any[]} */ ($$('[name]', q(pane, '.eq-form')))) values[el.name] = el.type === 'checkbox' ? el.checked : el.value;
  return values;
}

function rememberFocus(form) {
  const el = /** @type {any} */ (document.activeElement);
  if (!el || !form.contains(el)) return null;
  let start = null;
  let end = null;
  try { start = el.selectionStart; end = el.selectionEnd; } catch { /* 고르기 칸 */ }
  return { name: el.name || '', pick: el.dataset?.pick ? `${el.dataset.pick}\u0000${el.dataset.value}` : '', start, end };
}

function restoreFocus(form, at) {
  if (!at) return;
  const el = /** @type {any} */ (at.pick ? $$('[data-pick]', form).find((b) => `${b.dataset.pick}\u0000${b.dataset.value}` === at.pick)
    : $$('[name]', form).find((x) => /** @type {any} */ (x).name === at.name && /** @type {any} */ (x).type !== 'hidden'));
  if (!el) return;
  el.focus();
  try { if (at.start != null && el.setSelectionRange) el.setSelectionRange(at.start, at.end); } catch { /* 수 칸 */ }
}

/** 폼을 그리는 데 쓸 프로젝트의 파일·폴더 (project-file · project-folder 칸이 있을 때만 받는다) */
async function formLists(pane, f) {
  const wantFiles = (f.fields || []).some((x) => x.kind === 'project-file' || x.kind === 'project-folder');
  const files = wantFiles ? await projectFiles().catch(() => []) : [];
  const wantDirs = (f.fields || []).some((x) => x.kind === 'project-folder');
  return { pane, files, dirs: wantDirs ? await folderChoices(pane.tab, files) : [] };
}

/** equion 이 보낸 폼을 그린다 — 절(1·2·3)마다, '더 보기'에 접은 칸, 미리보기, 만들 수 없으면 까닭.
 * 목록(ctx)을 받아 둔 뒤 기다림 없이 그린다 — 기다리는 사이 사람이 적은 글자를 덮지 않게 (그 확인은 부르는 쪽이) */
async function drawFormV2(pane, f, lists = null) {
  const ctx = lists || await formLists(pane, f);
  const st = pane.eqv;
  st.form = f;
  st.values = { ...(f.values || {}) };
  const form = q(pane, '.eq-form');
  const focus = rememberFocus(form);
  form.hidden = false;
  form.classList.toggle('eq-new', f.scope === 'project');
  const sections = groupSections(f.fields || []);
  const pv = f.preview || null;
  const pvAt = pv ? sections.findIndex((s) => [...s.fields, ...s.more].some((x) => x.name === pv.before)) : -1;
  const file = f.scope === 'file';
  const parts = [html`<div class="eq-form-head"><b>${f.title || ''}</b>${file ? html` <code>${f.action}</code>` : ''}<span class="eq-help">${f.help || ''}</span>${file ? html`<button type="button" class="text-btn" data-act="close-form">${t('닫기')}</button>` : ''}</div>`];
  sections.forEach((s, i) => {
    if (i === pvAt) parts.push(previewHtml(pv));
    const open = s.more.some((x) => x.error || (x.value ?? '') !== '');
    parts.push(html`<div class="eq-section">${s.title ? html`<div class="eq-section-title">${s.title}</div>` : ''}${s.fields.length ? html`<div class="eq-fields">${s.fields.map((x) => fieldV2(x, ctx))}</div>` : ''}${s.more.length ? html`<details class="eq-more"${open ? html` open` : ''}><summary>${t('더 보기')}</summary><div class="eq-fields">${s.more.map((x) => fieldV2(x, ctx))}</div></details>` : ''}</div>`);
  });
  if (pv && pvAt < 0) parts.push(previewHtml(pv));
  if (f.example) parts.push(html`<p class="eq-example">${t('예:')} <code>${f.example}</code></p>`);
  parts.push(html`<div class="eq-form-acts"><button type="submit" class="primary"${f.ready === false ? html` disabled` : ''}>${f.submit || t('실행')}</button><span class="eq-run-info" aria-live="polite">${f.ready === false && f.why ? f.why : (pane.eqv.runNote || '')}</span>${file ? html`<button type="button" class="text-btn" data-act="stop" hidden>${t('그만두기')}</button>` : ''}</div>`);
  setHtml(form, parts);
  restoreFocus(form, focus);
}

function previewHtml(pv) {
  const acts = pv.actions || [];
  return html`<div class="eq-preview${pv.bad ? ' bad' : ''}"><div class="eq-preview-title">${t('미리보기')}</div><div class="md-body">${raw(sanitizeHtml(renderMarkdown(String(pv.md || '')).html))}</div>${acts.length ? html`<div class="eq-button-row">${acts.map((a) => html`<button type="button" class="parts-send" data-do="${doAttr(a.do)}">${a.label}</button>`)}</div>` : ''}</div>`;
}

/** 칸 하나 — 낱말(kind)대로. 모르는 칸은 글 칸 */
function fieldV2(f, ctx) {
  const kind = V2_UI.fields.includes(f.kind) ? f.kind : 'text';
  const name = String(f.name || '');
  const val = f.value ?? '';
  const tip = f.help || '';
  const need = f.required ? html`<b aria-label="${t('꼭 적기')}">*</b>` : '';
  const err = f.error ? html`<small class="eq-err">${f.error}</small>` : '';
  const help = tip ? html`<small>${tip}</small>` : '';
  if (kind === 'check') {
    return html`<label class="eq-field eq-check" data-field="${name}" data-kind="check" title="${tip}"><input type="checkbox" name="${name}"${val === true ? html` checked` : ''}> <span>${f.label}</span>${err}${help}</label>`;
  }
  const picks = (choices, cls, desc) => html`<div class="${cls}" role="radiogroup" aria-label="${f.label}">${choices.map((c) => {
    const on = String(val) === String(c.value);
    return html`<button type="button" class="eq-pick${on ? ' on' : ''}" role="radio" aria-checked="${on ? 'true' : 'false'}" data-pick="${name}" data-value="${c.value}" title="${c.desc || ''}"><b>${c.label}</b>${desc && c.desc ? html`<small>${c.desc}</small>` : ''}</button>`;
  })}</div><input type="hidden" name="${name}" value="${val}">`;
  let input;
  if (kind === 'cards') input = picks(f.choices || [], 'eq-cards', true);
  else if (kind === 'buttons') input = picks(f.choices || [], 'eq-seg', false);
  else if (kind === 'project-file') {
    const list = ctx.files.filter((x) => acceptsFile(x.path, f.accept)).map((x) => x.path).sort((a, b) => a.localeCompare(b));
    input = list.length ? picks(list.map((p) => ({ value: p, label: p })), 'eq-files', false)
      : html`<p class="eq-empty">${f.empty || t('이 프로젝트에 맞는 파일이 없습니다')}</p><input type="hidden" name="${name}" value="${val}">`;
  } else {
    let box;
    if (kind === 'textarea') box = html`<textarea name="${name}" rows="${f.rows || 3}" spellcheck="false" placeholder="${f.placeholder || ''}">${val}</textarea>`;
    else if (kind === 'number') box = html`<input type="number" name="${name}" value="${val}" placeholder="${f.placeholder || ''}"${f.step ? html` step="${f.step}"` : ''}${f.min != null ? html` min="${f.min}"` : ''}${f.max != null ? html` max="${f.max}"` : ''}>`;
    else if (kind === 'select') box = html`<select name="${name}">${(f.choices || []).map((c) => html`<option value="${c.value}" title="${c.desc || ''}"${String(val) === String(c.value) ? html` selected` : ''}>${c.label}</option>`)}</select>`;
    else if (kind === 'project-folder') {
      const dirs = val && !ctx.dirs.includes(val) ? [...ctx.dirs, val] : ctx.dirs;
      box = html`<select name="${name}"><option value="">${f.placeholder || t('(맨 위)')}</option>${dirs.map((d) => html`<option value="${d}"${d === val ? html` selected` : ''}>${d}</option>`)}</select>`;
    } else {
      const listId = f.suggest?.length ? `eq-${ctx.pane.renderId}-${name.replace(/[^\w-]/g, '_')}` : '';
      box = html`<input type="text" name="${name}" value="${val}" spellcheck="false" placeholder="${f.placeholder || ''}"${listId ? html` list="${listId}"` : ''}>${listId ? html`<datalist id="${listId}">${f.suggest.map((s) => html`<option value="${s}"></option>`)}</datalist>` : ''}`;
      if (f.suffix) box = html`<span class="eq-inline">${box}<span class="eq-suffix">${f.suffix}</span></span>`;
    }
    return html`<label class="eq-field${f.error ? ' has-err' : ''}" data-field="${name}" data-kind="${kind}" title="${tip}"><span class="eq-label">${f.label}${need}</span>${box}${err}${help}</label>`;
  }
  return html`<div class="eq-field${f.error ? ' has-err' : ''}" data-field="${name}" data-kind="${kind}" title="${tip}"><span class="eq-label">${f.label}${need}</span>${input}${err}${help}</div>`;
}

/** 카드·단추·파일 고르기를 눌렀다 — 값을 넣고, 살아 있는 칸이면 equion 에 다시 묻는다 */
function pickValue(pane, btn) {
  const form = q(pane, '.eq-form');
  const name = btn.dataset.pick;
  const input = /** @type {HTMLInputElement | undefined} */ ($$('input[type=hidden]', form).find((x) => /** @type {any} */ (x).name === name));
  if (!input) return;
  input.value = btn.dataset.value;
  for (const b of $$('[data-pick]', form)) {
    if (/** @type {HTMLElement} */ (b).dataset.pick !== name) continue;
    b.classList.toggle('on', b === btn);
    b.setAttribute('aria-checked', b === btn ? 'true' : 'false');
  }
  if (fieldOf(pane, name)?.live) refreshFormV2(pane, name);
}

function onInputV2(pane, e) {
  const el = /** @type {any} */ (e.target);
  if (!el?.name || !fieldOf(pane, el.name)?.live) return;
  const typing = el.tagName === 'TEXTAREA' || /^(text|number|search)$/.test(el.type || '');
  if (e.type === 'input' && typing) {   // 적는 동안은 잠시 쉬면
    clearTimeout(pane.eqv.liveTimer);
    pane.eqv.liveTimer = setTimeout(() => refreshFormV2(pane, el.name), 450);
  } else if (e.type === 'change') refreshFormV2(pane, el.name);
}

/** 값이 바뀌었다 — 그 값으로 폼을 다시 받는다 (처음 값·이름·미리보기·오류). 그사이 더 적었으면 다시 */
async function refreshFormV2(pane, changed) {
  const st = pane.eqv;
  if (!st.form) return;
  clearTimeout(st.liveTimer);
  const values = readFormV2(pane);
  const key = JSON.stringify([changed, values, st.revision]);
  if (key === st.lastSent) return;
  st.lastSent = key;
  st.formSeq += 1;
  const seq = st.formSeq;
  const args = { action: st.form.action, values, changed, context: formContext(pane) };
  if (st.path && st.form.scope === 'file') args.path = st.path;
  try {
    const f = await call(pane.tab, 'form', args);
    if (seq !== st.formSeq || !st.form) return;
    const lists = await formLists(pane, f);
    if (seq !== st.formSeq || !st.form) return;
    const now = readFormV2(pane);
    if (JSON.stringify(now) !== JSON.stringify(values)) {   // 그사이 더 적었다 — 그 값으로 다시 (적은 글자를 덮지 않는다), 바뀐 것은 그사이 고친 칸
      const later = Object.keys(now).find((k) => JSON.stringify(now[k]) !== JSON.stringify(values[k])) || changed;
      clearTimeout(st.liveTimer);
      st.liveTimer = setTimeout(() => refreshFormV2(pane, later), 200);
      return;
    }
    await drawFormV2(pane, f, lists);
  } catch (e) {
    showError(pane, e);
  }
}

/** 새 파일 같은 프로젝트 동작의 폼을 실행 */
async function runProjectForm(pane) {
  const st = pane.eqv;
  if (!st.form || st.running) return;
  const info = q(pane, '.eq-run-info');
  const sub = q(pane, '.eq-form [type=submit]');
  st.running = true;
  info.textContent = t('만드는 중…');
  if (sub) sub.disabled = true;
  try {
    await runProject(pane, st.form.action, readFormV2(pane));
  } catch (e) {
    info.textContent = /** @type {any} */ (e).message;
  } finally {
    st.running = false;
    if (sub?.isConnected) sub.disabled = st.form?.ready === false;
  }
}

async function runProject(pane, action, values) {
  const tab = pane.tab;
  const r = await call(tab, 'run', { action, values: values || {}, context: startContext(tab) });
  const st = eqOf(tab);
  await refreshList(tab);
  if (r.open) {
    st.open.add(r.open);
    if (r.notice) st.pending = { path: r.open, notice: r.notice };
    toast(t('만들었습니다: {path}', { path: r.open }));
    openEquion(r.open);
  }
}

/** 새로 만든 파일을 열면 equion 이 남긴 알림 (예: 따라하기 1 열기) */
function showPending(pane) {
  const st = eqOf(pane.tab);
  if (!st.pending || st.pending.path !== pane.eqv.path) return;
  const n = st.pending.notice || {};
  st.pending = null;
  notice(pane, n.text || '', n.do ? { button: { label: n.label || t('열기'), do: n.do } } : null);
}

/** 화면 자료의 명령 — 열기 · 폼 · 실행 · 보기 · 설명서 · Claude 에게 (낱말 V2_UI.commands) */
async function doCommand(pane, cmd) {
  if (!cmd) return;
  const st = pane.eqv;
  try {
    if (typeof cmd.open === 'string') openEquion(cmd.open, typeof cmd.name === 'string' ? cmd.name : '');
    else if (typeof cmd.ask === 'string') emit('term-paste', cmd.ask);
    else if (typeof cmd.docs === 'string' || cmd.docs === true) {
      const [file, anchor] = typeof cmd.docs === 'string' ? cmd.docs.split('#') : [];
      await showEquionDocs(file ? { file, anchor: anchor ? `#${anchor}` : '' } : null);
    } else if (typeof cmd.view === 'string' && st.path) {
      st.action = null;
      drawForm(pane);
      await viewName(pane, cmd.view);
    } else if (typeof cmd.form === 'string') {
      const a = (eqOf(pane.tab).catalog?.actions || []).find((x) => x.name === cmd.form);
      if (a) st.action = a;
      await openFormV2(pane, cmd.form, cmd.values || {});
    } else if (typeof cmd.run === 'string') {
      if (!st.path) await runProject(pane, cmd.run, cmd.values);
      else {
        const r = await call(pane.tab, 'run', { path: st.path, action: cmd.run, values: cmd.values || {}, revision: st.revision });
        await afterFileRun(pane, cmd.run, r);
      }
    }
  } catch (e) {
    showError(pane, e);
  }
}

// ---- 결과 보내기 ------------------------------------------------------------------------

/** 'Claude 에게 맡기기' 의 요청 글 — 판 2 는 equion 이 준 글 ({path}·{name} 을 채운다) */
function askPrompt(path, name = '', tab = S.tab) {
  const p = tab ? eqOf(tab).prompts : null;
  const tpl = p && (name ? p.object : p.file);
  if (tpl) return fillPrompt(tpl, { path, name });
  return name
    ? t('Equion 파일 @{path} 의 {name} 을(를) 다뤄 줘 — 먼저 equion guide 를 읽고, equion {path} show {name} 으로 지금 상태를 본 뒤: ', { path, name })
    : t('Equion 파일 @{path} 로 일해 줘 — 먼저 equion guide 를 읽고, equion {path} show 로 지금 상태를 본 뒤: ', { path });
}

async function sendOut(pane, button) {
  const st = pane.eqv;
  if (!st.md) return;
  const body = demoteHeadings(st.md, 2);
  const editing = editingDoc();
  const r = screenRect(button);
  const toNew = async () => {
    const guess = `${dirname(st.path) ? `${dirname(st.path)}/` : ''}${basename(st.path).replace(/\.equion$/i, '')}-${t('결과')}.md`;
    const where = await askText({ title: t('새 문서의 경로 — 같은 이름이 있으면 만들지 않습니다'), value: guess });
    if (!where) return;
    try {
      const made = await createDoc(where.trim(), { title: st.outline?.title || basename(st.path) });
      await insertIntoDoc(made, (text) => ({ line: text.split('\n').length, ch: 0, text: `\n${body}\n`, offset: 1, size: body.length }));
      toast(t('새 문서에 넣었습니다 — Ctrl+S 로 저장합니다'));
    } catch (e) {
      toast(/** @type {any} */ (e).message, 'error');
    }
  };
  const items = [{ label: t('새 문서로…'), action: toNew }];
  if (editing) {
    items.push({ label: t('편집 중인 문서의 커서 자리로 — {name}', { name: basename(editing.path) }), action: async () => { await insertIntoDoc(editing.path, (text, ed) => {
      const cur = ed.cm.getCursor();
      return { line: cur.line, ch: cur.ch, text: `\n${body}\n`, offset: 1, size: body.length };
    }); } });
  }
  showMenu(r.left, r.bottom + 2, items);
}

// ---- 이벤트 ---------------------------------------------------------------------------

function onPaneClick(e) {
  const target = /** @type {HTMLElement} */ (e.target);
  const view = target.closest('.eq-view');
  if (!view) return;
  const pane = (S.tab?.panes || []).find((p) => p.view === view);
  if (!pane) return;
  const g = target.closest('.eq-group');
  if (g) { groupMenu(pane, g); return; }
  const pick = /** @type {HTMLElement | null} */ (target.closest('[data-pick]'));
  if (pick) { pickValue(pane, pick); return; }
  const cmd = /** @type {HTMLElement | null} */ (target.closest('[data-do]'));
  if (cmd) { doCommand(pane, parseDo(cmd.dataset.do)); return; }
  const btn = /** @type {HTMLElement | null} */ (target.closest('[data-act]'));
  if (!btn) return;
  const st = pane.eqv;
  switch (btn.dataset.act) {
    case 'overview': st.action = null; drawForm(pane); viewName(pane, ''); break;
    case 'copy': if (st.md) copyText(st.md).then(() => toast(t('복사했습니다'))); break;
    case 'send': sendOut(pane, btn); break;
    case 'docs': showEquionDocs(); break;
    case 'ai': emit('term-paste', st.path ? askPrompt(st.path, st.name, pane.tab) : (eqOf(pane.tab).prompts?.start || t('Equion 으로 일해 줘 — 먼저 equion guide 를 읽고: '))); break;
    case 'close-form': st.action = null; drawForm(pane); break;
    case 'stop': postJSON('/api/equion/stop', { p: pane.tab.id }).then(() => toast(t('그만두었습니다 — 파일은 그대로입니다'))); break;
    case 'reload': fileChanged(pane); break;
    case 'retry': showEquion(pane, st.path, { hash: st.name }); break;
    default: break;
  }
}

function onPaneSubmit(e) {
  const form = /** @type {HTMLElement} */ (e.target);
  if (!form.classList?.contains('eq-form')) return;
  e.preventDefault();
  const pane = (S.tab?.panes || []).find((p) => p.view === form.closest('.eq-view'));
  if (!pane) return;
  if (!pane.eqv.path) {
    if (pane.eqv.form) runProjectForm(pane);
    else createFile(pane);
  } else runForm(pane);
}

function onPaneInput(e) {
  const el = /** @type {HTMLElement} */ (e.target);
  const view = el.closest('.eq-view');
  if (!view || !el.closest('.eq-form')) return;
  const pane = (S.tab?.panes || []).find((p) => p.view === view);
  if (!pane) return;
  if (pane.eqv.form) { onInputV2(pane, e); return; }   // 판 2 — 살아 있는 칸이면 equion 에 다시 묻는다
  if (!pane.eqv.path) {   // 새 파일 — 자료의 종류에 맞는 칸만
    const src = /** @type {HTMLSelectElement | null} */ (view.querySelector('[name=source]'))?.value;
    for (const l of $$('[data-src]', view)) /** @type {HTMLElement} */ (l).hidden = l.dataset.src !== src;
    return;
  }
  onFormInput(pane, e);
}

/** 사이드바 탭 줄의 'Equion' — 등록이 있을 때만 보인다 */
function showTabButton() {
  const b = $('.side-tabs [data-tab="equion"]');
  if (!b) return;
  b.hidden = !reg.registered;
  b.textContent = reg.tab || 'Equion';
  b.title = reg.ok ? t('Equion — 이 프로젝트의 .equion 파일과 그 안의 식·모형 (equion {v})', { v: reg.version || '' }) : (reg.problem || '');
}

export async function initEquion() {
  side()?.addEventListener('click', onSideClick);
  side()?.addEventListener('contextmenu', onSideMenu);
  $('#lec-equion-filter')?.addEventListener('input', debounce(renderSide, 150));
  $('#lec-equion-new')?.addEventListener('click', () => emit('open', { type: 'equion', path: '' }));
  const panes = document.getElementById('lec-panes');
  panes.addEventListener('click', onPaneClick);
  panes.addEventListener('submit', onPaneSubmit);
  panes.addEventListener('input', onPaneInput);
  panes.addEventListener('change', onPaneInput);
  on('panel', (name) => {
    panelShown = name === 'equion';
    if (panelShown) { renderSide(); refreshList(); }
  });
  on('tab', () => { if (panelShown) { renderSide(); refreshList(); } });
  on('view', markCurrent);
  on('touched', (tab) => { if (tab?.equion) refreshSoon(); });
  on('others', (tab) => { if (tab?.equion) refreshSoon(); });
  // 원격 모드(D229)는 원격 터미널을 켠 때만 — 서버가 정해 등록 없음으로 답한다 (D250)
  try {
    reg = await getJSON('/api/equion/status');
  } catch {
    reg = { registered: false };
  }
  showTabButton();
}
