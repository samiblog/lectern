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
// - 객체 중심 (D255 — equion 0.12 부터, hello 의 ops 에 objects 가 있을 때): 사이드바의 객체 목록(묶음마다 — 여럿 고르기), 고른 것으로 할 일의
//   오른쪽 메뉴(verbs), 객체 화면(screen 의 object — 머리·보기·할 일은 폼 위에, 첫 보기는 결과 자리에), 맨 아래의 명령 줄(equionline.js).
//   무엇을 고르고 무엇을 할 수 있는지는 모두 equion 이 보낸다. 옛 equion(0.11)이면 개요 행·고정 메뉴 그대로.

import { html, raw, setHtml } from './html.js';
import { S, on, emit } from './store.js';
import { getJSON, postJSON } from './api.js';
import { showMenu, menuGroups, moreItems } from './ui.js';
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
import { $, $$, toast, copyText, basename, dirname, debounce, screenRect, keepFocus, repeatClick } from './util.js';
import { t } from './i18n.js';
import {
  fieldShape, nameLists, buildRequest, cleanEquionPath, demoteHeadings, V2_UI, groupSections, parseDo, fillPrompt, foldersOf, acceptsFile,
  joinNames, splitNames, filterSections, rangeNames, aliveNames, splitVerbs,
} from './equiondata.js';
import { showEquionDocs } from './help.js';
import { attachLine, dropLine } from './equionline.js';
import { sendRowKey } from './tree.js';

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
    if (r.quick) eqOf(tab).quick = r.quick;   // 명령 줄의 안내 글 (D255)
    return r.result;
  } catch (e) {
    const err = /** @type {any} */ (e);
    err.kind = String(err.code || '').replace(/^equion_/, '') || 'internal';
    throw err;
  }
}

/** 탭마다의 상태 — 파일 목록·펼친 파일·개요 캐시·catalog */
function eqOf(tab) {
  return (tab.equion ??= { files: null, open: new Set(), outlines: new Map(), catalog: null, error: '', loading: false, secs: new Map(), pick: { path: '', names: [], anchor: null } });
}

/** 이 equion 이 받는 요청인지 (객체 중심의 다섯 — D255). 판 2 로 정했을 때만 — 판 1 이면 낱말을 알리지 않았다 */
const canOp = (tab, op) => isV2(tab) && (eqOf(tab).ops || []).includes(op);
const hasObjects = (tab) => canOp(tab, 'objects');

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

/** 파일 하나의 안 — 객체 목록(objects: 묶음 sections, D255)이나 옛 equion 의 개요(outline: series·objects) */
async function loadOutline(tab, path) {
  if (eqOf(tab).protocol == null) await loadCatalog(tab);   // 받는 요청을 안 뒤에
  const o = await call(tab, hasObjects(tab) ? 'objects' : 'outline', { path });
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
  if (!o) return html`<div class="row eq-wait" style="--d:1"><span class="caret-space"></span><span class="label">${t('읽는 중…')}</span></div>`;
  if (o.sections) return sectionRows(f, o, st);
  const rows = [html`<div class="row eq-obj" tabindex="-1" data-eq="${f.path}" data-obj="" style="--d:1" title="${t('파일 개요 — 시리즈·객체·낡은 결과·최근에 한 일')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#i-toc"/></svg><span class="label">${t('개요 · 시리즈 {n}개', { n: o.series.length })}</span></div>`];
  for (const x of o.objects) {
    const icon = (x.icon && V2_ICON[x.icon]) || KIND_ICON[x.kind] || 'i-text';   // 판 2 는 equion 이 아이콘 낱말을 준다
    rows.push(html`<div class="row eq-obj${x.stale ? ' stale' : ''}" tabindex="-1" data-eq="${f.path}" data-obj="${x.name}" style="--d:1" title="${[x.info, x.stale ? t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 하면 맞습니다') : ''].filter(Boolean).join('\n')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#${icon}"/></svg><span class="label"><span class="eq-kind">${x.label}</span> ${x.name}</span>${x.stale ? html`<span class="eq-stale">${t('낡음')}</span>` : ''}</div>`);
  }
  return rows;
}

/** 묶음(시리즈·식·모형…)마다 접고 펼치는 행과 그 항목 (D255). 거르는 말이 있으면 맞는 항목만, 접힌 묶음도 펼쳐서 */
function sectionRows(f, o, st) {
  const secs = filterSections(o.sections, filterWord());
  const found = !!filterWord() && secs.length > 0;
  const rows = [html`<div class="row eq-obj" tabindex="-1" data-eq="${f.path}" data-obj="" style="--d:1" title="${[t('파일 전체 — 개요와 할 일'), o.head].filter(Boolean).join('\n')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#i-toc"/></svg><span class="label">${t('개요')}</span></div>`];
  for (const s of found ? secs : o.sections) {
    const open = found || secOpen(st, f.path, s);
    rows.push(html`<div class="row eq-sec" tabindex="-1" data-eq="${f.path}" data-sec="${s.kind}" aria-expanded="${open ? 'true' : 'false'}" style="--d:1" title="${o.select || ''}"><span class="caret${open ? ' open' : ''}" aria-hidden="true"></span><span class="label">${s.label} <span class="eq-kind">${found ? s.items.length : s.count}</span></span></div>`);
    if (!open) continue;
    for (const x of s.items) {
      const icon = V2_ICON[x.icon] || KIND_ICON[x.kind] || 'i-text';
      rows.push(html`<div class="row eq-obj${x.stale ? ' stale' : ''}" tabindex="-1" data-eq="${f.path}" data-obj="${x.name}" style="--d:2" title="${[x.info, x.stale ? t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 하면 맞습니다') : ''].filter(Boolean).join('\n')}"><span class="caret-space"></span><svg class="ficon" aria-hidden="true"><use href="#${icon}"/></svg><span class="label">${x.label || x.name}</span>${x.stale ? html`<span class="eq-stale">${t('낡음')}</span>` : ''}</div>`);
    }
  }
  return rows;
}

const secKey = (path, kind) => `${path}\n${kind}`;
/** 묶음이 펼쳐져 있는지 — 사람이 접고 펼친 것이 먼저, 아니면 equion 이 접어 두라고 한 것(folded)만 접는다 */
const secOpen = (st, path, s) => st.secs.get(secKey(path, s.kind)) ?? !s.folded;
const filterWord = () => ($('#lec-equion-filter').value || '').trim().toLowerCase();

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
  const word = filterWord();
  // 펼친 파일은 그 안의 항목도 본다 (D255) — 맞는 것이 있으면 그 파일도 남는다
  const inside = (f) => st.open.has(f.path) && filterSections(st.outlines.get(f.path)?.sections, word).length > 0;
  const files = (st.files || []).filter((f) => !word || f.path.toLowerCase().includes(word) || (f.title || '').toLowerCase().includes(word) || inside(f));
  if (st.error) info.textContent = t('Equion 파일을 읽지 못했습니다: {error}', { error: st.error });
  else if (!st.files) info.textContent = t('읽는 중…');
  else if (!st.files.length) info.textContent = t('이 폴더에 Equion 파일(.equion)이 없습니다 — 위의 + 로 새로 만듭니다');
  else info.textContent = word && !files.length ? t('맞는 파일이 없습니다') : '';
  keepFocus($('#lec-equion'), () => setHtml(list, files.map((f) => (st.open.has(f.path) ? [fileRow(f, st), objectRows(f, st)] : fileRow(f, st)))));
  markCurrent();
  markPicked();
}

/** 보고 있는 파일·객체의 행을 강조 */
function markCurrent() {
  const pane = S.pane;
  const v = isView(pane) ? pane.eqv : null;
  for (const r of $$('.row', side())) {
    const name = r.dataset.obj;   // 파일·묶음의 행에는 없다
    r.classList.toggle('active', !!v && r.dataset.eq === v.path && name != null && (name ? v.names.includes(name) : !v.names.length));
  }
}

// ---- 여럿 고르기 (D255) — 한 파일 안에서. 고른 차례를 지킨다 ('식 추정(첫째가 목표)'처럼 equion 이 첫째를 본다) ---------------

/** 고른 것을 정한다 (names 가 비면 파일 전체) */
function pickNames(tab, path, names, anchor = names.at(-1) ?? null) {
  eqOf(tab).pick = { path, names, anchor };
  markPicked();
}

function markPicked() {
  const { path, names } = S.tab ? eqOf(S.tab).pick : { path: '', names: [] };
  for (const r of $$('.row.eq-obj[data-obj]', side())) {
    const on = r.dataset.eq === path && !!r.dataset.obj && names.includes(r.dataset.obj);
    r.classList.toggle('picked', on);
    if (r.dataset.obj) r.setAttribute('aria-selected', on ? 'true' : 'false');
  }
}

/** 그 파일의 보이는 항목들의 이름 (Shift 로 고르는 범위) */
const shownNames = (path) => $$('.row.eq-obj', side()).filter((r) => r.dataset.eq === path && r.dataset.obj).map((r) => r.dataset.obj);

function togglePick(tab, path, name) {
  const p = eqOf(tab).pick;
  const names = p.path === path ? p.names : [];   // 다른 파일의 것이면 비우고 이것부터
  pickNames(tab, path, names.includes(name) ? names.filter((n) => n !== name) : [...names, name], name);
}

function rangePick(tab, path, name) {
  const p = eqOf(tab).pick;
  const anchor = p.path === path ? p.anchor : null;
  pickNames(tab, path, rangeNames(shownNames(path), anchor, name), anchor ?? name);
}

/** 고른 것 가운데 없어진 것을 뺀다 (터미널이나 '지우기' 가 지웠을 때) */
function prunePick(tab, path) {
  const p = eqOf(tab).pick;
  if (p.path !== path) return;
  const names = aliveNames(p.names, eqOf(tab).outlines.get(path)?.sections);
  if (names.length !== p.names.length) eqOf(tab).pick = { path, names, anchor: names.includes(p.anchor) ? p.anchor : null };
}

function toggleSection(tab, path, kind) {
  const st = eqOf(tab);
  const s = st.outlines.get(path)?.sections?.find((x) => x.kind === kind);
  if (!s || filterWord()) return;   // 거르는 동안은 맞는 것이 모두 펼쳐져 있다
  st.secs.set(secKey(path, kind), !secOpen(st, path, s));
  renderSide();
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
    if (repeatClick(e)) return;
    pickNames(S.tab, row.dataset.eq, []);
    openEquion(row.dataset.eq);
    if (!eqOf(S.tab).open.has(row.dataset.eq)) toggleFile(row.dataset.eq);
    return;
  }
  const path = row.dataset.eq;
  if (row.classList.contains('eq-sec')) { toggleSection(S.tab, path, row.dataset.sec); return; }
  if (!row.classList.contains('eq-obj')) return;
  const name = row.dataset.obj || '';
  if (name && hasObjects(S.tab) && (e.ctrlKey || e.metaKey)) { togglePick(S.tab, path, name); return; }
  if (name && hasObjects(S.tab) && e.shiftKey) { rangePick(S.tab, path, name); return; }
  if (repeatClick(e)) return;
  pickNames(S.tab, path, name ? [name] : []);
  openEquion(path, name ? [name] : []);
}

/**
 * 목록의 키 (D255 — 문서 트리와 같게): ↑·↓·Home·End, → 펼치기·첫 항목, ← 접기·위 행, Enter 는 누르기(고른 것 위면 고른 것 모두의 화면),
 * Space 는 더하고 빼기, Shift+↑·↓ 는 범위. Shift+→ 는 '@경로' 를 터미널로 (D195). 오른쪽 메뉴는 메뉴 키·Shift+F10 (main.js 의 menuHere)
 */
function onSideKey(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest?.('.row'));
  if (!row?.dataset.eq || !S.tab || e.isComposing) return;
  const tab = S.tab;
  const path = row.dataset.eq;
  const name = row.dataset.obj || '';
  const rows = $$('.row[data-eq]', side());
  const i = rows.indexOf(row);
  const go = (r) => { r?.focus({ preventScroll: true }); r?.scrollIntoView({ block: 'nearest' }); };
  const step = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0;
  if (e.shiftKey && step && !e.ctrlKey && !e.altKey && name && hasObjects(tab)) {
    const next = rows[i + step];
    if (eqOf(tab).pick.path !== path || !eqOf(tab).pick.anchor) pickNames(tab, path, [name]);
    if (next?.dataset.eq === path && next.dataset.obj) { go(next); rangePick(tab, path, next.dataset.obj); }
    e.preventDefault();
    e.stopPropagation();
    return;
  }
  if (sendRowKey(e, path)) return;
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
  const caret = row.classList.contains('eq-file') || row.classList.contains('eq-sec');
  const open = row.getAttribute('aria-expanded') === 'true';
  const flip = () => (row.classList.contains('eq-file') ? toggleFile(path) : toggleSection(tab, path, row.dataset.sec));
  if (step) go(rows[Math.max(0, Math.min(rows.length - 1, i + step))]);
  else if (e.key === 'Home') go(rows[0]);
  else if (e.key === 'End') go(rows[rows.length - 1]);
  else if (e.key === 'ArrowRight') { if (caret && !open) flip(); else if (caret) go(rows[i + 1]); }
  else if (e.key === 'ArrowLeft') {
    if (caret && open) flip();
    else go(rows.slice(0, i).reverse().find((r) => r.classList.contains('eq-file') || (name && r.classList.contains('eq-sec'))));
  } else if (e.key === 'Enter') {
    const p = eqOf(tab).pick;
    if (name && p.path === path && p.names.length > 1 && p.names.includes(name)) openEquion(path, p.names);
    else row.click();
  } else if (e.key === ' ' && name && hasObjects(tab)) togglePick(tab, path, name);
  else return;
  e.preventDefault();
  e.stopPropagation();   // 현재 줄의 ↑·↓ 등 앱 단축키로 가지 않게
}

let menuSeq = 0;

/**
 * 고른 것의 오른쪽 메뉴 (D255 — verbs): 열기, equion 이 준 할 일('보기' · '할 일' — 길면 뒤의 것은 '더 보기'), 맡기기 · 경로 복사.
 * 할 일이 없으면(섞어 골랐을 때) 그 까닭을 누를 수 없는 한 줄로
 */
async function objectMenu(tab, path, names, x, y) {
  menuSeq += 1;
  const seq = menuSeq;
  let r;
  try {
    r = await call(tab, 'verbs', { path, names });
  } catch (e) {
    r = { items: [], message: /** @type {any} */ (e).message };
  }
  if (seq !== menuSeq || tab !== S.tab) return;
  const item = (v) => ({ label: v.form && !/…$/.test(v.label) ? `${v.label}…` : v.label, tip: v.tip || '', action: () => openEquion(path, names, v.do) });
  const { main, more } = splitVerbs(r.items || [], 9);   // 열기 · 맡기기 · 경로 복사와 함께 열두 줄 (D248)
  showMenu(x, y, menuGroups(
    [{ label: names.length > 1 ? t('{n}개를 함께 열기', { n: names.length }) : t('열기'), hint: 'Enter', action: () => openEquion(path, names) }],
    ...main.map((g) => g.map(item)),
    r.items?.length ? [] : r.message ? [{ header: r.message }] : [],
    moreItems(...more.map((g) => g.map(item))),
    [{ label: t('{ai} 에게 맡기기', { ai: aiName() }), tip: t('고른 것으로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)'), send: true, action: () => emit('term-paste', askPrompt(path, names, tab)) },
      { label: t('경로 복사'), action: () => copyText(path) }],
  ));
}

function onSideMenu(e) {
  const row = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.row'));
  if (!row?.dataset.eq) return;
  e.preventDefault();
  const path = row.dataset.eq;
  const name = row.dataset.obj || '';
  if (hasObjects(S.tab)) {
    if (row.classList.contains('eq-sec')) return;
    const p = eqOf(S.tab).pick;
    if (!name || p.path !== path || !p.names.includes(name)) pickNames(S.tab, path, name ? [name] : []);   // 고르지 않은 행이면 그것 하나만
    objectMenu(S.tab, path, eqOf(S.tab).pick.names, e.clientX, e.clientY);
    return;
  }
  const names = name ? [name] : [];
  showMenu(e.clientX, e.clientY, [
    { label: t('열기'), action: () => openEquion(path, names) },
    { label: t('{ai} 에게 맡기기', { ai: aiName() }), tip: t('이 파일로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)'), send: true, action: () => emit('term-paste', askPrompt(path, names)) },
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
  await Promise.all(changed.filter((p) => st.open.has(p) || st.outlines.has(p)).map((p) => loadOutline(tab, p).then(() => prunePick(tab, p), () => st.outlines.delete(p))));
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

let nextAct = null;   // 열고 나서 할 일 (오른쪽 메뉴의 항목 — {path, act}). showEquion 이 가져간다

/**
 * 파일(과 그 안의 이름들)을 문서 탭에 연다 — 파일마다 탭 하나
 * @param {string} path
 * @param {string[]} [names] 볼 것 (비면 파일 전체)
 * @param {any} [act] 연 뒤에 할 일 — 화면 자료의 명령 (D255)
 */
export function openEquion(path, names = [], act = null) {
  nextAct = act ? { path, act } : null;
  emit('open', { type: 'equion', path, hash: joinNames(names) });
}

/** 화면의 자리에서 이름들을 — 링크를 거쳐 왔으면 % 로 적혀 있을 수 있다 */
function namesOf(hash) {
  const text = String(hash || '').replace(/^#/, '');
  try { return splitNames(decodeURIComponent(text)); } catch { return splitNames(text); }
}

/** 지금 보는 이름들 — name 은 하나일 때 그 이름 (폼의 첫 칸·옛 equion 의 view) */
function setNames(st, names) {
  st.names = names;
  st.name = names.length === 1 ? names[0] : '';
}
const viewKey = (names) => `view:${joinNames(names)}`;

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
  html`<div class="eq-out md-body"></div>`,
  html`<div class="eq-tail" hidden></div>`];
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
  const names = namesOf(hash);
  const act = nextAct?.path === path ? nextAct.act : null;
  nextAct = null;
  const kept = isView(pane) && pane.eqv.path === path;
  if (!kept) {
    pane.eqv = { path, name: '', names: [], revision: null, outline: null, action: null, analysis: null, md: '', running: false, values: {}, shown: '', form: null, formSeq: 0, lastSent: '', screen: null, into: '', seq: 0 };
    view.className = 'eq-view';
    delete view.dataset.docPath;
    setHtml(view, skeleton(pane));
    setDocSource(pane, null);
    clearChanges(pane);
  }
  const st = pane.eqv;
  const before = st.names;
  setNames(st, names);
  setStatus({ text: path ? t('Equion: {path}', { path }) : t('Equion') }, pane);
  if (!path) {
    await drawStart(pane);
    emit('rendered', pane);
    return true;
  }
  q(pane, '.eq-title').textContent = basename(path);
  try {
    if (!reg.ok) throw Object.assign(new Error(reg.problem || t('Equion 이 등록되어 있지 않습니다 — 터미널에서 equion lectern install 을 치면 등록됩니다')), { kind: 'missing' });
    const catalog = await loadCatalog(pane.tab);
    const outline = await loadOutline(pane.tab, path);
    if (id !== pane.renderId) return true;
    syncDocs(pane.tab);
    st.outline = outline;
    st.revision = outline.revision;
    const lost = names.filter((n) => !aliveNames(names, outline.sections).includes(n));   // 지운 것을 가리키던 링크 등
    if (lost.length) setNames(st, aliveNames(names, outline.sections));
    drawHead(pane);
    drawGroups(pane, catalog);
    syncLine(pane);
    if (!hasObjects(pane.tab)) {
      if (!kept || st.shown !== viewKey(st.names)) await viewName(pane, st.name);
    } else {
      const same = kept && !!st.screen && joinNames(before) === joinNames(st.names);
      if (!same && st.form && !st.touched) { st.action = null; drawForm(pane); }   // 앞의 객체에서 열어 둔 폼 — 적던 것이 있으면 둔다
      const runs = typeof act?.run === 'string';   // 바로 하는 일이면 첫 보기를 그리지 않는다 — 그 자리에 결과가 온다
      if (runs) { if (!same) { clearOut(pane); await drawObject(pane, { view: false }); } } else if (!same || (!act && st.shown !== viewKey(st.names))) await drawObject(pane);
      if (id !== pane.renderId) return true;
      if (act) setTimeout(() => { if (pane.eqv === st) doVerb(pane, act); });   // 오래 걸려도 화면을 여는 일은 끝난 것으로
    }
    if (lost.length) notice(pane, t('이 파일에 없는 이름입니다: {names} — 지웠거나 이름이 바뀌었습니다', { names: lost.join(', ') }));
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
  const seen = pane.eqv.screen;   // 객체 화면이면 그 객체의 제목 (D255)
  q(pane, '.eq-title').textContent = (seen && joinNames(seen.names) === joinNames(pane.eqv.names) && seen.title) || pane.eqv.name || o.title || basename(pane.eqv.path);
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
    st.shown = viewKey(st.names);
    await drawOut(pane, r.md, '');
  } catch (e) {
    showError(pane, e);
  }
}

// ---- 객체 화면 (D255) — 머리·'보기'·'할 일' 단추는 폼 위에(.eq-before), 첫 보기는 결과 자리(.eq-out)에. 폼·명령 줄의 결과도 그 자리로 와서
// 단추를 둔 채 결과만 바뀐다 ----------------------------------------------------------------------------------------

/**
 * 고른 것의 화면을 그린다. view: true 는 첫 보기까지, false 는 머리와 단추만(결과는 그대로), 'again' 은 눌러 둔 보기를 다시
 * @param {Pane} pane
 * @param {{view?: boolean | 'again'}} [options]
 */
async function drawObject(pane, { view = true } = {}) {
  const st = pane.eqv;
  const { names } = st;
  st.seq += 1;
  const seq = st.seq;
  let screen;
  try {
    screen = await call(pane.tab, 'screen', { name: 'object', context: { path: st.path, names } });
  } catch (e) {
    showError(pane, e);
    return;
  }
  if (pane.eqv !== st || st.names !== names || !isView(pane)) return;   // 그사이 다른 것을 골랐다
  const blocks = screen.blocks || [];
  const at = blocks.findIndex((b) => b.id === 'view');
  const top = at < 0 ? blocks : blocks.slice(0, at);
  const rest = at < 0 ? [] : blocks.slice(at + 1);
  st.screen = screen;
  const items = top.flatMap((b) => (b.type === 'buttons' ? b.items || [] : []));
  const first = items.find((x) => x.into === 'view' && x.primary) || items.find((x) => x.into === 'view');
  for (const [sel, list] of /** @type {[string, any[]][]} */ ([['.eq-before', top], ['.eq-tail', rest]])) {
    const box = q(pane, sel);
    setHtml(box, list.map((b) => blockHtml(b, true)));
    box.hidden = !list.length;
  }
  drawHead(pane);
  if (screen.sub) q(pane, '.eq-where').textContent = screen.sub;
  const pressed = view === 'again' && st.into !== first?.id ? items.find((x) => x.id === st.into && x.into === 'view') : null;
  if (pressed) await runInto(pane, pressed.id, pressed.do);
  else if (view && seq === st.seq) {
    st.into = first?.id || '';
    st.shown = viewKey(names);
    await drawOut(pane, at < 0 ? '' : String(blocks[at].md || ''), '');
  }
  markInto(pane);
}

/** 고른 것을 바꿔 그린다 (개요 단추 · 화면 자료의 보기 명령) */
async function showNames(pane, names) {
  setNames(pane.eqv, names);
  if (hasObjects(pane.tab)) await drawObject(pane);
  else await viewName(pane, pane.eqv.name);
  markCurrent();
}

/** 지금 보이는 보기의 단추를 눌린 모양으로 */
function markInto(pane) {
  for (const b of $$('[data-into]', pane.view)) {
    const on = b.dataset.vid === pane.eqv.into;
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
}

/** '보기' 단추 — 결과 자리만 바꾼다 (파일은 바꾸지 않으니 고친 차례를 보내지 않는다) */
async function runInto(pane, id, cmd) {
  const st = pane.eqv;
  const { names } = st;
  st.seq += 1;
  const seq = st.seq;
  try {
    const r = await call(pane.tab, 'run', { path: st.path, action: cmd.run, values: cmd.values || {} });
    if (pane.eqv !== st || seq !== st.seq) return;   // 그사이 다른 것을 눌렀다
    st.into = id;
    st.shown = viewKey(names);
    await drawOut(pane, r.md, r.command);
    markInto(pane);
    if (r.changed) await afterChange(pane);
    showOut(pane);
  } catch (e) {
    if (pane.eqv === st) showError(pane, e);
  }
}

/** 오른쪽 메뉴에서 고른 일 — 객체 화면의 '보기' 단추와 같은 것이면 그 단추를 누른 것처럼 */
function doVerb(pane, act) {
  const same = JSON.stringify(act);
  const seen = (pane.eqv.screen?.blocks || []).flatMap((b) => (b.type === 'buttons' ? b.items || [] : [])).find((x) => x.into === 'view' && JSON.stringify(x.do) === same);
  if (seen) runInto(pane, seen.id, act);
  else doCommand(pane, act);
}

/** 결과가 화면 아래로 밀려 있으면(폼·단추가 길 때) 보이게 올린다 */
function showOut(pane) {
  const cmd = q(pane, '.eq-cmd');
  const el = cmd.hidden ? q(pane, '.eq-out') : cmd;
  const bar = q(pane, '.eq-bar').offsetHeight;
  const top = el.getBoundingClientRect().top - pane.scroller.getBoundingClientRect().top;
  if (top < bar || top > pane.scroller.clientHeight * 0.5) pane.scroller.scrollTop += top - bar - 8;
}

function clearOut(pane) {
  Object.assign(pane.eqv, { md: '', shown: '', into: '' });
  setHtml(q(pane, '.eq-out'), '');
  q(pane, '.eq-cmd').hidden = true;
}

/** 파일을 고친 뒤 — 객체 목록·머리·폼·단추를 새 내용으로 (결과는 그대로 둔다) */
async function afterChange(pane) {
  const st = pane.eqv;
  const tab = pane.tab;
  const o = await loadOutline(tab, st.path);
  prunePick(tab, st.path);
  st.outline = o;
  st.revision = o.revision;
  const f = (eqOf(tab).files || []).find((x) => x.path === st.path);
  if (f) f.revision = o.revision;
  const live = aliveNames(st.names, o.sections);
  if (live.length !== st.names.length) setNames(st, live);   // 보던 것을 지웠다 — 남은 것(없으면 파일 전체)의 화면으로
  drawHead(pane);
  if (st.form) refreshFormV2(pane, '');
  renderSide();
  await drawObject(pane, { view: false });
}

/** 계산하는 동안 다른 곳(터미널)이 고친 것을 놓치지 않게 — 끝난 뒤 한 번 본다 */
function catchUp(pane) {
  const st = pane.eqv;
  const f = (eqOf(pane.tab).files || []).find((x) => x.path === st?.path);
  if (f && isView(pane) && st.revision != null && f.revision > st.revision) fileChanged(pane);
}

/** 맨 아래의 명령 줄을 붙이거나 뗀다 (equionline.js — equion 이 line 을 받고, 고칠 수 있는 프로젝트의 파일 화면에만) */
function syncLine(pane) {
  const { tab, eqv: st } = pane;
  if (!st.path || !canOp(tab, 'line') || tab.readonly) { dropLine(pane); return; }
  const { path } = st;
  attachLine(pane, {
    path,
    quick: eqOf(tab).quick,
    can: (op) => canOp(tab, op),
    call: (op, args) => call(tab, op, args),
    run: (text) => runLine(pane, text),
    help: (topic) => lineHelp(pane, topic),
    stop: () => stopWork(tab),
  });
}

const rest = (ms) => new Promise((done) => { setTimeout(done, ms); });

/** 명령 줄의 한 줄 — equion 의 line 으로만 간다. 결과는 결과 자리에, 고쳤으면 목록·머리·단추도 */
async function runLine(pane, text) {
  const st = pane.eqv;
  st.running = true;
  st.seq += 1;
  try {
    let r;
    for (let i = 0; !r; i += 1) {
      try {
        r = await call(pane.tab, 'line', { path: st.path, text, revision: st.revision });
      } catch (e) {
        if (/** @type {any} */ (e).kind !== 'busy' || i >= 4) throw e;
        await rest(600);   // 터미널이 같은 파일을 쓰는 중 — 잠시 뒤 다시
      }
    }
    if (pane.eqv !== st || !isView(pane)) return { ok: true };
    await afterFileRun(pane, 'line', r, text);
    showOut(pane);
    return { ok: true };
  } catch (e) {
    const err = /** @type {any} */ (e);
    if (err.kind === 'input' || err.kind === 'denied') return { ok: false, bad: true, error: err.message };
    if (err.kind === 'conflict' && pane.eqv === st && isView(pane)) {   // 폼과 달리 줄은 지금 파일에 대고 친 것 — 새 내용을 읽어 두고 한 번 더 누르게
      await fileChanged(pane);
      return { ok: false, error: t('그사이 파일이 바뀌어 하지 않았습니다 — 새 내용을 읽었습니다. Enter 를 다시 누르면 합니다') };
    }
    if (pane.eqv === st && isView(pane)) showError(pane, e);
    return { ok: false };
  } finally {
    st.running = false;
    if (pane.eqv === st) catchUp(pane);
  }
}

/** 명령의 설명서 — '? est' (모르는 이름이면 equion 이 까닭과 꼴 표를) */
async function lineHelp(pane, topic) {
  const st = pane.eqv;
  try {
    const r = await call(pane.tab, 'line', { path: st.path, text: topic ? `? ${topic}` : '?' });
    if (pane.eqv !== st || !isView(pane)) return;
    await afterFileRun(pane, 'help', r);
    showOut(pane);
  } catch (e) {
    showError(pane, e);
  }
}

const stopWork = (tab) => postJSON('/api/equion/stop', { p: tab.id }).then(() => toast(t('그만두었습니다 — 파일은 그대로입니다')));

/** 결과 md 를 본문과 같은 규칙으로. typed: 명령 줄에서 친 글 (D255) */
async function drawOut(pane, md, command, typed = '') {
  const st = pane.eqv;
  st.md = md;
  const out = q(pane, '.eq-out');
  const { html: markup } = renderMarkdown(md, { math: S.config.math !== false });
  setHtml(out, raw(sanitizeHtml(markup)));
  prepareParts(out);
  finishPart(out, st.path, pane.tab);
  fitTables(out);
  const cmd = q(pane, '.eq-cmd');
  cmd.hidden = !command && !typed;
  if (!cmd.hidden) setHtml(cmd, [typed ? html`<span class="eq-typed"><b>›</b> <code>${typed}</code></span>` : '', command ? html`${t('같은 일을 터미널에서:')} <code>equion ${st.path} ${command}</code>` : '']);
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
    const live = aliveNames(st.names, o.sections);
    const lost = st.names.filter((n) => !live.includes(n));
    if (lost.length) setNames(st, live);
    drawHead(pane);
    if (st.form?.scope === 'file') refreshFormV2(pane, '');
    else if (st.action && !hasObjects(pane.tab)) refreshLists(pane);
    const viewing = st.shown.startsWith('view:');
    if (hasObjects(pane.tab)) await drawObject(pane, { view: viewing ? (lost.length ? true : 'again') : false });
    if (lost.length) {
      markCurrent();
      notice(pane, t('보던 것이 없어졌습니다: {names} (고친 차례 {a} → {b})', { names: lost.join(', '), a: was ?? '–', b: o.revision }));
    } else if (viewing) {
      if (!hasObjects(pane.tab)) await viewName(pane, st.name);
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
    const x = (st.outline?.objects || []).find((o) => o.name === st.name);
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
    st.touched = false;
    st.runNote = r.changed ? t('고쳤습니다 — {summary}', { summary: r.summary || '' }) : t('끝났습니다');
    await afterFileRun(pane, req.action, r);
    const info2 = q(pane, '.eq-run-info');
    if (info2) info2.textContent = st.runNote;
    setTimeout(() => { if (pane.eqv === st && !st.running) catchUp(pane); });   // 하지 못했으면 부르지 않는다 — 충돌이면 다시 읽을지는 사람이 (알림의 단추)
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
async function afterFileRun(pane, action, r, typed = '') {
  const st = pane.eqv;
  st.shown = `run:${action}`;
  st.into = '';
  st.seq += 1;
  await drawOut(pane, r.md, r.command, typed);
  markInto(pane);
  if (hasObjects(pane.tab)) {
    if (r.changed) await afterChange(pane);
    return;
  }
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
  dropLine(pane);   // 명령 줄은 파일을 연 화면에만 (D255)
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
const V2_ICON = { equation: 'i-text', model: 'i-gather', note: 'i-note', chart: 'i-chart', table: 'i-table', other: 'i-text', series: 'i-series', group: 'i-group', scenario: 'i-scenario' };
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
  setHtml(before, pre.map((b) => blockHtml(b)));
  setHtml(after, post.map((b) => blockHtml(b)));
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
    setHtml(before, pre.map((b) => blockHtml(b)));
    setHtml(after, post.map((b) => blockHtml(b)));
    before.hidden = !pre.length;
    after.hidden = !post.length;
  } catch { /* 다음 알림 때 다시 */ }
}

/** 블록 하나 — md · list · buttons (form 은 폼 자리에). object: 객체 화면 — 결과 자리에 보일 단추(into)는 눌린 모양을 갖고, 폼이 열리는 것은 이름 뒤에 … */
function blockHtml(b, object = false) {
  if (b.type === 'md') return html`<div class="eq-block md-body">${raw(sanitizeHtml(renderMarkdown(String(b.md || '')).html))}</div>`;
  const title = b.title ? html`<div class="eq-block-title">${b.title}</div>` : '';
  if (b.type === 'list') {
    const items = b.items || [];
    return html`<section class="eq-block eq-list">${title}${items.length
      ? items.map((x) => html`<button type="button" class="eq-list-item" data-do="${doAttr(x.do)}" title="${x.tip || x.desc || ''}"><span class="eq-list-label">${x.label}</span>${x.desc ? html`<small>${x.desc}</small>` : ''}</button>`)
      : html`<p class="eq-empty">${b.empty || ''}</p>`}</section>`;
  }
  if (b.type === 'buttons' && object) {
    return html`<section class="eq-block eq-buttons eq-verbs" title="${b.note || ''}">${title}<div class="eq-button-row">${(b.items || []).map((x) => (x.into === 'view'
      ? html`<button type="button" class="parts-send" data-into="view" data-vid="${x.id || ''}" data-do="${doAttr(x.do)}" aria-pressed="false" title="${x.tip || ''}">${x.label}</button>`
      : html`<button type="button" class="parts-send" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${x.do?.form && !/…$/.test(x.label) ? `${x.label}…` : x.label}</button>`))}</div></section>`;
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
  st.touched = false;   // 적은 것이 있는지 — 없으면 다른 객체로 갈 때 닫는다 (D255)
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

/** 연 폼의 첫 칸으로 — 폼이 보이게 */
function focusForm(pane) {
  const el = q(pane, '.eq-form input:not([type=hidden]), .eq-form textarea, .eq-form select');
  if (!el) return;
  el.focus({ preventScroll: true });
  q(pane, '.eq-form').scrollIntoView({ block: 'nearest' });
}

/** 화면 자료의 명령 — 열기 · 폼 · 실행 · 보기 · 설명서 · Claude 에게 · 객체 화면 (낱말 V2_UI.commands) */
async function doCommand(pane, cmd) {
  if (!cmd) return;
  const st = pane.eqv;
  try {
    if (typeof cmd.open === 'string') openEquion(cmd.open, typeof cmd.name === 'string' && cmd.name ? [cmd.name] : []);
    else if (cmd.object && typeof cmd.object === 'object') {   // 객체 화면 (D255) — 경로가 없으면 이 파일
      const names = Array.isArray(cmd.object.names) ? cmd.object.names.filter((n) => typeof n === 'string') : [];
      openEquion(typeof cmd.object.path === 'string' ? cmd.object.path : st.path, names);
    } else if (typeof cmd.ask === 'string') emit('term-paste', cmd.ask);
    else if (typeof cmd.docs === 'string' || cmd.docs === true) {
      const [file, anchor] = typeof cmd.docs === 'string' ? cmd.docs.split('#') : [];
      await showEquionDocs(file ? { file, anchor: anchor ? `#${anchor}` : '' } : null);
    } else if (typeof cmd.view === 'string' && st.path) {
      st.action = null;
      drawForm(pane);
      await showNames(pane, cmd.view ? [cmd.view] : []);
    } else if (typeof cmd.form === 'string') {
      const a = (eqOf(pane.tab).catalog?.actions || []).find((x) => x.name === cmd.form);
      if (a) st.action = a;
      await openFormV2(pane, cmd.form, cmd.values || {});
      if (st.path && hasObjects(pane.tab)) focusForm(pane);
    } else if (typeof cmd.run === 'string') {
      if (!st.path) await runProject(pane, cmd.run, cmd.values);
      else {
        const r = await call(pane.tab, 'run', { path: st.path, action: cmd.run, values: cmd.values || {}, revision: st.revision });
        if (pane.eqv !== st) return;
        await afterFileRun(pane, cmd.run, r);
        if (hasObjects(pane.tab)) showOut(pane);
      }
    }
  } catch (e) {
    showError(pane, e);
  }
}

// ---- 결과 보내기 ------------------------------------------------------------------------

/** 'Claude 에게 맡기기' 의 요청 글 — 판 2 는 equion 이 준 글 ({path}·{name}·{names} 를 채운다). 여럿이면 objects (D255) */
function askPrompt(path, names = [], tab = S.tab) {
  const p = tab ? eqOf(tab).prompts : null;
  const name = names.join(' ');
  const tpl = p && (names.length > 1 && p.objects ? p.objects : name ? p.object : p.file);
  if (tpl) return fillPrompt(tpl, { path, name, names: name });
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
  if (cmd) {
    const what = parseDo(cmd.dataset.do);
    if (cmd.dataset.into && typeof what?.run === 'string') runInto(pane, cmd.dataset.vid || '', what);
    else doCommand(pane, what);
    return;
  }
  const btn = /** @type {HTMLElement | null} */ (target.closest('[data-act]'));
  if (!btn) return;
  const st = pane.eqv;
  switch (btn.dataset.act) {
    case 'overview': st.action = null; drawForm(pane); showNames(pane, []); break;
    case 'copy': if (st.md) copyText(st.md).then(() => toast(t('복사했습니다'))); break;
    case 'send': sendOut(pane, btn); break;
    case 'docs': showEquionDocs(); break;
    case 'ai': emit('term-paste', st.path ? askPrompt(st.path, st.names, pane.tab) : (eqOf(pane.tab).prompts?.start || t('Equion 으로 일해 줘 — 먼저 equion guide 를 읽고: '))); break;
    case 'close-form': st.action = null; drawForm(pane); break;
    case 'stop': stopWork(pane.tab); break;
    case 'reload': fileChanged(pane); break;
    case 'retry': showEquion(pane, st.path, { hash: joinNames(st.names) }); break;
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
  pane.eqv.touched = true;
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
  side()?.addEventListener('keydown', onSideKey);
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
  const leave = () => { for (const p of S.panes || []) if (p.eqline && !isView(p)) dropLine(p); };   // 그 칸이 다른 화면으로 갔다 (D255)
  on('rendered', leave);
  on('view', leave);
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
