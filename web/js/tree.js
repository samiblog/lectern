// 왼쪽 사이드바: 사이드바 탭 바꾸기, 파일 트리, 필터, 우클릭 메뉴. 선택된 프로젝트 탭의 것을 보인다.
// 사이드바 탭(파일·최근 변경·검색·담기)·필터·스크롤 위치는 프로젝트 탭마다 기억했다가 그 탭을 고르면 되살린다 (tab.side).
// 최근 변경 목록은 recent.js (D50).

import { S, emit, on } from './store.js';
import { saveConfig, openExternal, revealInExplorer, getJSON } from './api.js';
import { showMenu, menuGroups } from './ui.js';
import { fileIcon, folderIcon, isOffice } from './icons.js';
import { html, setHtml } from './html.js';
import { $, $$, dirname, copyText, toast, keepFocus, openHow, repeatClick, middleClickOpens, clickFromKey, isMd, isPdf, lineRef, formatSize, formatDateTime } from './util.js';
import { t } from './i18n.js';
import { sendItem, slideRequest } from './aitool.js';
import { askItems, docAskItems, projectAskItems } from './asks.js';
import { sideOrder } from './sideorder.js';
import { starItems, starHtml, starCls } from './stars.js';

const MAX_FILTER_RESULTS = 300;

// '문서' 묶음의 하위 묶음 (D143): 한 번에 하나만 펼치고 펼친 것 아래에 트리. 종류로 거르는 것(keep)과
// 문서 외 파일 목록(others.js 가 받은 '자료')에서 거르는 것(file — 오피스, D202)이 있다.
// 문서가 없는 종류와 '전체'와 같은 종류는 머리줄을 감춘다. opt 는 설정 doc_kinds 에 있을 때만 — 기본은 없음: '문서' 에는 md·html 만,
// PDF·오피스는 '자료' 에 (D206). 켠 종류는 '문서' 의 하위 묶음이 되고 '자료' 에서는 빠진다 (others.js — 한 파일은 한 곳에).
// 형광펜·할 일은 따로 '작업' 묶음 (D204 — WORK_KINDS. 업무 카드는 D218 에 걷었다). 설정 docs_kind, 프로젝트 탭마다 tab.side.docKind
const KINDS = () => [
  { id: 'all', name: t('전체') },
  { id: 'md', name: t('문서'), keep: (f) => f.kind === 'markdown' && !f.deck },
  { id: 'deck', name: t('슬라이드'), keep: (f) => !!f.deck },
  { id: 'html', name: 'HTML', keep: (f) => f.kind === 'html' },
  { id: 'pdf', name: 'PDF', opt: true, keep: (f) => f.kind === 'pdf' },   // D201 — 보기만. 켜지 않으면 '자료' 에 (D206)
  { id: 'word', name: 'Word', opt: true, file: (f) => isOffice('word', f.name) },
  { id: 'ppt', name: 'PowerPoint', opt: true, file: (f) => isOffice('ppt', f.name) },
  { id: 'excel', name: 'Excel·CSV', opt: true, file: (f) => isOffice('excel', f.name) },
  { id: 'hwp', name: t('한글(HWP)'), opt: true, file: (f) => isOffice('hwp', f.name) },
];
// '작업' 묶음 (D204 — 문서·자료·코드·작업·폴더, D205): 문서 속을 읽어 거르는 것(content — 형광펜·할 일, GET /api/marks). 업무 카드(WORK.md)는 D218 에 걷었고, 리서치 지도는 사이드바 '리서치' 탭에 (D220).
// 폴더는 늘 펼쳐 둔다. 설정 work_kind, 프로젝트 탭마다 tab.side.workKind
const WORK_KINDS = () => [
  { id: 'marks', name: t('형광펜'), content: true },
  { id: 'asks', name: t('물음'), content: true },   // 읽다가 모르는 곳 (D235 — asks.js)
  { id: 'tasks', name: t('할 일', { n: 2 }), content: true },
];
/** 하위 묶음이 있는 목록 둘 — '문서'(#lec-tree)와 '작업'(#lec-work-list). 그리기·누르기·키는 같은 코드가 목록마다 */
const LISTS = {
  docs: { box: '#lec-tree', sec: '#lec-docs', top: '#lec-doc-kinds-top', bottom: '#lec-doc-kinds-bottom', side: 'docKind', conf: 'docs_kind', kinds: KINDS },
  work: { box: '#lec-work-list', sec: '#lec-work', top: '#lec-work-kinds-top', bottom: '#lec-work-kinds-bottom', side: 'workKind', conf: 'work_kind', kinds: WORK_KINDS },
};
/** 이벤트가 난 곳의 목록 */
const listOf = (el) => (el?.closest?.('#lec-work') ? LISTS.work : LISTS.docs);
/** 묶음이 펼쳐 있는지 — 접힌 '작업' 묶음은 형광펜·할 일을 읽지 않는다 */
const listOpen = (L) => !$(L.sec)?.classList.contains('closed');
/** 설정 창과 하위 묶음 머리줄의 우클릭이 고르는 것 — 차례도 이대로 */
export const OPTIONAL_KINDS = () => KINDS().filter((k) => k.opt).map((k) => ({ id: k.id, name: k.name }));
const DEFAULT_KINDS = [];   // D206 — '문서' 에는 md·html 만
const kindOn = (id) => (Array.isArray(S.config.doc_kinds) ? S.config.doc_kinds : DEFAULT_KINDS).includes(id);
/** 그 종류가 '문서' 묶음에 있는지 (D206 — pdf·word·ppt·excel·hwp. 아니면 '자료' 목록에) */
export const docKindOn = kindOn;
/** '문서' 트리에 보일 문서인지 — PDF 는 켰을 때만 (D206) */
export const docShown = (f) => f.kind !== 'pdf' || kindOn('pdf');
/** 하위 묶음 하나를 켜고 끈다 (설정 doc_kinds) */
export async function setKindOn(id, on) {
  const now = (Array.isArray(S.config.doc_kinds) ? S.config.doc_kinds : DEFAULT_KINDS).filter((x) => x !== id);
  await saveConfig({ doc_kinds: OPTIONAL_KINDS().map((k) => k.id).filter((x) => (x === id ? on : now.includes(x))) });
  render();
  emit('doc-kinds');   // '자료' 목록도 다시 나눈다 (others.js — D206)
}
export const MARK_NAMES = () => ({ '': t('노랑'), green: t('초록'), pink: t('분홍'), blue: t('하늘') });
let panel = 'files';   // 사이드바 탭: files | recent | search | basket (모아 보기는 문서 탭으로 — D196)

// 목록에는 파일 이름을 보이고 마우스를 올리면 문서 제목 (사용자 요청, v0.7.1). '제목' 버튼(설정 show_titles)을 켜면 반대로
// 폴더 보기(others.js)의 문서 행도 같은 글을 쓴다
const showTitles = () => S.config.show_titles === true;
export const labelOf = (f) => (showTitles() ? (f.title || f.name) : f.name);
/**
 * 같은 글 가르기 (D179): 한 목록에서 labelOf 가 같은 문서가 둘 이상이면 흐리게 덧붙일 말 — 같은 파일 이름이면 폴더, 같은 제목이면 파일 이름
 * (파일 이름까지 같으면 경로). folders: 그 목록이 폴더를 이미 보이면(트리의 형제·옆에 폴더를 적는 목록) true — 그때는 폴더를 덧붙이지 않는다.
 * 문서가 아닌 것(코드·자료 — title 이 없다)도 넣어도 된다. @returns {(f: {name: string, path: string, title?: string}) => string}
 */
export function telling(files, { folders = false } = {}) {
  const count = new Map();
  const add = (k) => count.set(k, (count.get(k) || 0) + 1);
  for (const f of files) {
    const label = labelOf(f).toLowerCase();
    add(label);
    add(`${label}\n${f.name.toLowerCase()}`);
  }
  return (f) => {
    const label = labelOf(f);
    if ((count.get(label.toLowerCase()) || 0) < 2) return '';
    if (showTitles() && f.title && label === f.title) {   // 같은 제목 — 파일 이름으로, 그것도 같으면 경로로 (폴더를 보이는 목록이면 폴더가 가른다)
      if ((count.get(`${label.toLowerCase()}\n${f.name.toLowerCase()}`) || 0) > 1) return folders ? '' : f.path;
      return f.name;
    }
    return folders ? '' : (f.path.includes('/') ? f.path.slice(0, f.path.lastIndexOf('/')) : t('프로젝트 맨 위'));
  };
}
/** 가르는 말을 붙인 글 조각 — 목록의 .label 안에 (흐리게) */
export const tellHtml = (extra) => (extra ? html`<span class="tell">${extra}</span>` : '');
/** 코드·자료 파일 행의 마우스 글 — 이름, 크기·수정 시각, 경로 (others.js 가 다시 내보낸다) */
export const fileTip = (f) => `${f.name}\n${formatSize(f.size)} · ${t('수정 {when}', { when: formatDateTime(f.mtime) })}\n${f.path}`;
/** 마우스를 올리면 보일 글: 목록에 보이지 않는 쪽을 앞에 (파일 이름을 보이면 문서 제목), 그다음 경로 */
export const tipOf = (f) => {
  if (!f.title) return f.path;
  return showTitles() ? `${f.path}\n${f.title}` : `${f.title}\n${f.path}`;
};

function activeDoc() {
  return S.view?.type === 'doc' ? S.view.path : null;
}

function activeDir() {
  return S.view?.type === 'overview' ? S.view.path : null;
}

export function hasChangedInside(dirPath) {
  const prefix = `${dirPath}/`;
  for (const p of S.changed) if (p.startsWith(prefix)) return true;
  return false;
}

/** html 문서 표시 (md 와 구분) — 폴더 개요에서. 사이드바 목록은 아이콘으로 구분한다 (icons.js) */
export const kindBadge = (f) => (f.kind === 'html' ? html`<span class="kind" title="${t('HTML 문서')}">HTML</span>` : f.kind === 'pdf' ? html`<span class="kind" title="${t('PDF — 보기만')}">PDF</span>` : '');

function fileRow(f, depth, extra = null, tell = '') {
  const cls = ['row', 'file'];
  if (f.path === activeDoc()) cls.push('active');
  return [html`<div class="${cls.join(' ')}" data-doc="${f.path}" style="--d:${depth}" title="${tipOf(f)}" tabindex="-1">`, html`<span class="caret-space"></span>${fileIcon(f.name, f.kind, f.deck)}<span class="label${starCls(f.path)}">${labelOf(f)}${tellHtml(tell)}</span>${starHtml(f.path)}${extra}`, html`${S.changed.has(f.path) ? html`<span class="dot" title="${t('열어 보기 전에 바뀜')}"></span>` : ''}</div>`];
}

/** 오피스 하위 묶음의 파일 행 (D202) — '자료' 목록의 파일처럼 data-file (누르기·두 번 누르기·우클릭은 others.js 의 bindFileRows) */
function officeRow(f, depth, extra = null) {
  const active = S.view?.type === 'code' && S.view.path === f.path ? ' active' : '';
  return [html`<div class="row file office${active}" data-file="${f.path}" style="--d:${depth}" title="${fileTip(f)}" tabindex="-1">`, html`<span class="caret-space"></span>${fileIcon(f.name)}<span class="label${starCls(f.path)}">${f.name}</span>${starHtml(f.path)}${extra}</div>`];
}

/** opts: {allOpen — 폴더를 모두 펼쳐 보임(S.open 은 그대로), after(f, depth) — 문서 행 아래에 붙일 줄, office — 파일 행을 오피스 행으로} */
function nodesHtml(nodes, depth, opts = null) {
  const markup = [];
  const tell = telling(nodes.filter((n) => n.type === 'file'), { folders: true });   // 같은 폴더의 같은 제목 (D179)
  for (const n of sideOrder(nodes)) {
    if (n.type === 'file') {
      markup.push(opts?.office ? officeRow(n, depth) : fileRow(n, depth, null, tell(n)));
      if (opts?.after) markup.push(opts.after(n, depth + 1));
      continue;
    }
    const open = !!opts?.allOpen || S.open.has(n.path);
    const cls = ['row', 'dir'];
    if (n.path === activeDir()) cls.push('active');
    markup.push([html`<div class="${cls.join(' ')}" data-dir="${n.path}" style="--d:${depth}" title="${n.path}" tabindex="-1">`, html`<span class="caret${open ? ' open' : ''}" data-toggle aria-hidden="true"></span>${folderIcon()}<span class="label${starCls(n.path)}">${n.name}</span>${starHtml(n.path)}`, html`${!open && hasChangedInside(n.path) ? html`<span class="dot" title="${t('안쪽 문서가 바뀜')}"></span>` : ''}</div>`]);
    if (open) markup.push(nodesHtml(n.children, depth + 1, opts));
  }
  return markup;
}

/** keep 에 맞는 문서만 남긴 트리 (빈 폴더는 뺀다) */
function pickDocs(nodes, keep) {
  const out = [];
  for (const n of nodes) {
    if (n.type === 'file') {
      if (keep(n)) out.push(n);
    } else {
      const children = pickDocs(n.children, keep);
      if (children.length) out.push({ ...n, children });
    }
  }
  return out;
}

/** 문서 외 파일(others.js 가 받은 트리)에서 keep 에 맞는 것만 남긴 트리 — 제외 폴더 안은 보지 않는다 (D49). 아직 받지 않았으면 null */
function pickFiles(tab, keep) {
  const tree = tab?.others?.data?.tree;
  if (!tree) return null;
  const walk = (nodes) => {
    const out = [];
    for (const n of nodes) {
      if (n.type === 'file') {
        if (keep(n)) out.push(n);
      } else if (!n.excluded && n.children) {
        const children = walk(n.children);
        if (children.length) out.push({ ...n, children });
      }
    }
    return out;
  };
  return walk(tree);
}
const countFiles = (nodes) => nodes.reduce((sum, n) => sum + (n.type === 'file' ? 1 : countFiles(n.children)), 0);

/** 탭의 형광펜·할 일 (GET /api/marks) — Map(경로 → {marks, tasks}). 아직 받지 않았으면 null */
const marksOf = (tab) => tab?.marks?.data ?? null;

/** 형광펜·할 일을 받는다 — 받은 것이 그대로면(stale 이 아니면) 다시 받지 않는다. 서버는 바뀐 문서만 다시 읽는다 */
export function loadMarks(tab = S.tab) {
  if (!tab) return Promise.resolve();
  const m = (tab.marks ||= { data: null, loading: null, stale: true });
  if (m.loading) return m.loading;
  if (m.data && !m.stale) return Promise.resolve();
  m.stale = false;
  m.loading = getJSON(`/api/marks?p=${encodeURIComponent(tab.id)}`)
    .then((r) => { m.data = new Map(r.docs.map((d) => [d.path, { asks: [], ...d }])); m.error = null; })
    .catch((e) => { m.error = e.message; m.data ||= new Map(); })
    .finally(() => {
      m.loading = null;
      if (tab === S.tab) render();
    });
  return m.loading;
}

/** 하위 묶음마다의 개수 — 형광펜·할 일은 받은 뒤에만 (칠한 곳·열린 할 일의 수) */
function kindCounts(tab, L = LISTS.docs) {
  const got = marksOf(tab);
  const n = {};
  for (const k of L.kinds()) {
    if (k.content) n[k.id] = got ? [...got.values()].reduce((sum, d) => sum + d[k.id].length, 0) : null;
    else if (k.file) {
      const nodes = pickFiles(tab, k.file);
      n[k.id] = nodes ? countFiles(nodes) : 0;   // 파일 목록을 받으면 다시 그린다 ('others-read')
    } else n[k.id] = k.keep ? tab.files.filter(k.keep).length : tab.files.filter(docShown).length;
  }
  return n;
}

/** 보일 하위 묶음 — 문서가 없거나 '전체'와 같은 종류는 뺀다. 고르는 것(opt)은 설정에서 켠 것만 (D202).
 * '작업' 묶음: 형광펜·할 일은 Markdown 문서가 있으면 늘 (D204 — 하나여도 머리줄을 보인다) */
function shownKinds(tab, L = LISTS.docs) {
  if (!tab?.treeLoaded) return [];
  const n = kindCounts(tab, L);
  const md = tab.files.some((f) => f.kind === 'markdown');
  if (L === LISTS.work) return L.kinds().filter((k) => (k.content ? md : n[k.id] > 0)).map((k) => ({ ...k, n: n[k.id] }));
  const out = L.kinds().filter((k) => k.id === 'all' || ((!k.opt || kindOn(k.id)) && (k.file ? n[k.id] > 0 : n[k.id] > 0 && n[k.id] < n.all)))
    .map((k) => ({ ...k, n: n[k.id] }));
  return out.length > 1 ? out : [];
}

/** 펼친 하위 묶음 — 보이지 않는 것을 골라 두었으면 첫 것('문서' 는 '전체') */
function currentKind(L = LISTS.docs, kinds = shownKinds(S.tab, L)) {
  const id = S.tab?.side?.[L.side] ?? S.config[L.conf];
  return kinds.find((k) => k.id === id) ?? kinds[0] ?? L.kinds()[0];
}

/** 하위 묶음의 머리줄 — 펼친 것까지는 트리 위에, 나머지는 트리 아래에 */
function renderKinds(L, kinds) {
  const cur = currentKind(L, kinds);
  const i = kinds.findIndex((k) => k.id === cur.id);
  const head = (k) => {
    const open = k.id === cur.id;
    const n = k.content && k.n == null ? '' : String(k.n);
    return html`<button type="button" class="kind-head${open ? ' open' : ''}" data-kind="${k.id}" aria-expanded="${open}"><span class="caret${open ? ' open' : ''}" aria-hidden="true"></span><span>${k.name}</span><span class="n">${n}</span></button>`;
  };
  setHtml($(L.top), kinds.slice(0, i + 1).map(head));
  setHtml($(L.bottom), kinds.slice(i + 1).map(head));
  $(L.sec).classList.toggle('kinds', kinds.length > 0);
}

/** 형광펜·물음·할 일 줄 — 문서 행 아래 한 단 들여. 물음은 풀이가 있으면 ✓ (D235) */
function itemRows(kind, f, items, depth) {
  return items.map((it) => {
    const swatch = kind === 'marks' ? ` mark-${it.color || 'yellow'}` : kind === 'asks' ? ` ask${it.solved ? ' solved' : ''}` : ' task';
    const sign = kind === 'asks' ? (it.solved ? '✓' : '?') : '';
    const tip = kind === 'asks' && it.solved ? `${t('{a}행', { a: it.line })} · ${it.text} — ${t('풀이가 있습니다')}` : `${t('{a}행', { a: it.line })} · ${it.text}`;
    return html`<div class="row item ${kind}" data-item-doc="${f.path}" data-line="${it.line}" data-color="${it.color ?? ''}" data-solved="${it.solved ?? 0}" data-text="${it.text}" style="--d:${depth}" title="${tip}" tabindex="-1"><span class="caret-space"></span><span class="swatch${swatch}" aria-hidden="true">${sign}</span><span class="label">${it.text || '…'}</span></div>`;
  });
}

/** 형광펜·할 일 하위 묶음의 목록: 그것이 있는 문서와 그 아래 줄들 (폴더는 모두 펼친다). 거르는 중이면 이름·제목·줄의 글로 */
function contentHtml(kind, got, terms) {
  const itemsOf = (f) => got.get(f.path)?.[kind] ?? [];
  const empty = kind === 'marks' ? t('칠한 곳이 없습니다 — 글을 고르고 M 을 누르면 형광펜')
    : kind === 'asks' ? t('물음이 없습니다 — 모르는 글을 고르고 ? 를 누르면 물음') : t('열린 할 일이 없습니다');
  if (terms) {
    const found = [];
    for (const f of S.files) {
      const items = itemsOf(f);
      if (!items.length) continue;
      const named = terms.every((w) => `${(f.title || '').toLowerCase()} ${f.path.toLowerCase()}`.includes(w));
      const hits = named ? items : items.filter((it) => terms.every((w) => it.text.toLowerCase().includes(w)));
      if (hits.length) found.push([f, hits]);
    }
    const tell = telling(found.map(([f]) => f), { folders: true });   // 옆에 폴더를 적는다 — 같은 제목에만 파일 이름 (D179)
    const rows = found.map(([f, hits]) => [fileRow(f, 0, dirname(f.path) ? html`<span class="sub">${dirname(f.path)}</span>` : '', tell(f)), itemRows(kind, f, hits, 1)]);
    return rows.length ? rows : html`<p class="side-empty">${t('일치하는 문서가 없습니다')}</p>`;
  }
  const nodes = pickDocs(S.tree, (f) => itemsOf(f).length > 0);
  return nodes.length ? nodesHtml(nodes, 0, { allOpen: true, after: (f, depth) => itemRows(kind, f, itemsOf(f), depth) }) : html`<p class="side-empty">${empty}</p>`;
}

function renderTree(L = LISTS.docs) {
  const box = $(L.box);
  const scroll = box.scrollTop;
  const kinds = shownKinds(S.tab, L);
  renderKinds(L, kinds);
  if (!S.tab?.treeLoaded) {   // 탭이 없거나 아직 트리를 읽는 중
    box.innerHTML = '';
    return;
  }
  const kind = currentKind(L, kinds);
  const query = $('#lec-filter').value.trim().toLowerCase();
  if (L === LISTS.work && !kinds.length) {
    setHtml(box, html`<p class="side-empty">${t('문서가 없어 형광펜·할 일이 없습니다')}</p>`);
  } else if (kind.content) {   // 형광펜·할 일 (D143) — '작업' 묶음이 펼쳐 있을 때만 읽는다
    const got = marksOf(S.tab);
    if ((!got || S.tab.marks?.stale) && listOpen(L)) loadMarks(S.tab);
    setHtml(box, got ? contentHtml(kind.id, got, query ? query.split(/\s+/) : null) : html`<p class="side-empty">${t('문서를 읽는 중…')}</p>`);
  } else if (kind.file) {   // 오피스 (D202) — '자료' 목록의 그 파일들, 폴더는 늘 펼쳐 둔다
    const nodes = pickFiles(S.tab, kind.file) || [];
    const terms = query ? query.split(/\s+/) : null;
    if (terms) {
      const hits = [];
      const walk = (list) => { for (const x of list) if (x.type === 'file') { if (terms.every((w) => x.path.toLowerCase().includes(w))) hits.push(x); } else walk(x.children); };
      walk(nodes);
      setHtml(box, hits.length ? hits.slice(0, MAX_FILTER_RESULTS).map((f) => officeRow(f, 0, dirname(f.path) ? html`<span class="sub">${dirname(f.path)}</span>` : ''))
        : html`<p class="side-empty">${t('일치하는 파일이 없습니다')}</p>`);
    } else setHtml(box, nodes.length ? nodesHtml(nodes, 0, { allOpen: true, office: true }) : html`<p class="side-empty">${t('파일 목록을 읽는 중…')}</p>`);
  } else if (query) {
    const terms = query.split(/\s+/);
    const hits = S.files.filter((f) => {
      if (kind.keep ? !kind.keep(f) : !docShown(f)) return false;
      const hay = `${(f.title || '').toLowerCase()} ${f.path.toLowerCase()}`;
      return terms.every((w) => hay.includes(w));
    });
    const shown = hits.slice(0, MAX_FILTER_RESULTS);
    const tell = telling(shown, { folders: true });
    setHtml(box, shown.length
      ? shown.map((f) => fileRow(f, 0, dirname(f.path) ? html`<span class="sub">${dirname(f.path)}</span>` : '', tell(f)))
      : html`<p class="side-empty">${t('일치하는 문서가 없습니다')}</p>`);
  } else {
    // 프로젝트 이름은 탭에 있다 — 프로젝트 개요는 고른 프로젝트 탭을 또 누르거나 탭의 우클릭으로 (tabs.js)
    const nodes = kind.keep ? pickDocs(S.tree, kind.keep) : kindOn('pdf') ? S.tree : pickDocs(S.tree, docShown);
    setHtml(box, nodes.length ? nodesHtml(nodes, 0, L === LISTS.work ? { allOpen: true } : null) : html`<p class="side-empty">${t('문서(Markdown·HTML)가 없습니다')}</p>`);
  }
  box.scrollTop = scroll;
  rove(L);   // Tab 으로 들어올 행 (거르기·화살표 누르기처럼 render 를 거치지 않고 다시 그려도)
}

/** Tab 으로 트리에 들어올 행 하나 (D169 — 나머지는 ↑·↓ 로): row, 없으면 지금 보는 문서·폴더, 그것도 없으면 첫 행 */
function rove(L = LISTS.docs, row = null) {
  const box = $(L.box);
  const pick = row || box.querySelector('.row.active') || box.querySelector('.row');
  for (const r of $$('.row[tabindex="0"]', box)) if (r !== pick) r.tabIndex = -1;
  if (pick) pick.tabIndex = 0;
}

function renderCount() {
  const el = $('#lec-changed-count');
  el.textContent = S.changed.size;
  el.hidden = S.changed.size === 0;
}

function render() {
  const at = document.activeElement;
  for (const L of Object.values(LISTS)) {
    keepFocus($(L.box), () => renderTree(L));
    rove(L, at?.matches?.(`${L.box} .row`) ? at : null);   // 다시 그린 뒤에도 초점이 있던 행이 Tab 의 자리
  }
  renderCount();
  $('#lec-btn-titles').classList.toggle('on', showTitles());
  $('#lec-btn-sort').classList.toggle('on', sortWay() !== 'name');
}

const sortWay = () => (['time', 'type'].includes(S.config.side_sort) ? S.config.side_sort : 'name');

/** 목록의 차례 메뉴 (D97) — 문서·코드·자료를 함께 */
function openSort(e) {
  const r = e.currentTarget.getBoundingClientRect();
  const item = (way, label) => ({
    label,
    current: sortWay() === way,
    action: async () => {
      await saveConfig({ side_sort: way });
      render();
      emit('side-sort');
    },
  });
  showMenu(r.left, r.bottom + 2, [{ header: t('폴더 먼저, 그 안의 차례') }, item('name', t('이름순')), item('time', t('시간순')), item('type', t('형식순'))]);
}

/** 폴더 모두 펼치기·접기 (D125) — 문서 트리는 여기서, 코드·자료 목록은 others.js 가 'side-open' 을 듣는다. mode: all | none | first */
function setAllOpen(mode) {
  if (!S.tab?.treeLoaded) return;
  S.open.clear();
  const walk = (nodes, depth) => {
    for (const n of nodes) {
      if (n.type !== 'dir') continue;
      S.open.add(n.path);
      if (mode === 'all' && n.children) walk(n.children, depth + 1);
    }
  };
  if (mode !== 'none') walk(S.tree, 0);
  render();
  emit('side-open', mode);
}

function openExpand(e) {
  const r = e.currentTarget.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, [{ header: t('문서·코드·자료 목록의 폴더') },
    { label: t('폴더 모두 펼치기'), tip: t('제외 폴더(흐린 폴더)는 펼치지 않습니다'), action: () => setAllOpen('all') },
    { label: t('폴더 모두 접기'), action: () => setAllOpen('none') },
    { label: t('첫 단계 폴더만 펼치기'), action: () => setAllOpen('first') }]);
}

/** 지금 보는 항목의 상위 폴더를 펼치고 트리에서 보이게 한다. */
function revealCurrent() {
  if (!S.view) return;
  if (S.view.type === 'code') {   // 코드는 '코드' 목록이 보인다 (others.js). 문서 트리의 강조만 지운다
    render();
    return;
  }
  const parts = S.view.path.split('/');
  const upto = S.view.type === 'doc' ? parts.length - 1 : parts.length;
  for (let i = 1; i <= upto; i++) S.open.add(parts.slice(0, i).join('/'));
  render();
  const sel = S.view.type === 'doc' ? `[data-doc="${CSS.escape(S.view.path)}"]` : `[data-dir="${CSS.escape(S.view.path)}"]`;
  if (panel === 'files') $(`#lec-tree ${sel}`)?.scrollIntoView({ block: 'nearest' });
}

/** 사이드바 탭을 바꾼다: files(파일) | recent(최근 변경) | search(검색) | basket(담기 — D63). focus: 검색이면 입력칸에 초점 */
export function switchPanel(next, { focus = true } = {}) {
  panel = next;
  for (const b of $$('.side-tabs button')) b.classList.toggle('active', b.dataset.tab === next);
  $('#lec-files').hidden = next !== 'files';   // 문서 트리 + 문서 외 파일 (others.js)
  $('#lec-recent-panel').hidden = next !== 'recent';   // 최근 변경 (recent.js)
  $('#lec-filter').closest('.side-filter').hidden = next !== 'files';
  $('#lec-search').hidden = next !== 'search';   // 전체 검색 (search.js)
  $('#lec-basket').hidden = next !== 'basket';   // 담기 (basket.js)
  if (next === 'search' && focus) $('#lec-search-input').focus();
  emit('panel', next);
}

/** 다른 모듈이 사이드바 탭을 보이게 (basket.js — 새 근거함의 이름을 물을 때) */
const showPanel = (name) => { if (panel !== name) switchPanel(name, { focus: false }); };

/** 프로젝트 탭을 바꾸면: 앞 탭의 사이드바 상태를 그 탭에 남기고, 새 탭의 것을 되살린다 */
function onTab({ tab, prev }) {
  if (prev && S.tabs.includes(prev)) {
    Object.assign(prev.side, { panel, filter: $('#lec-filter').value, treeScroll: $('#lec-tree').scrollTop });
  }
  const side = tab?.side || { panel: 'files', filter: '', treeScroll: 0 };
  $('#lec-filter').value = side.filter;
  switchPanel(side.panel === 'parts' ? 'files' : side.panel, { focus: false });
  render();
  $('#lec-tree').scrollTop = side.treeScroll;
}

function onRowClick(e) {
  const row = e.target.closest('.row');
  if (!row || row.dataset.file != null) return;   // 오피스 행 (D202) — others.js 의 bindFileRows
  const L = listOf(row);
  if (row.dataset.dir != null && currentKind(L).file) return;   // 오피스 묶음의 폴더는 늘 펼쳐 있다
  if (row.dataset.itemDoc != null) {   // 형광펜·할 일 줄: 그 문서의 그 줄로 (D143)
    if (!repeatClick(e)) emit('open', { type: 'doc', path: row.dataset.itemDoc, line: Number(row.dataset.line), ...openHow(e) });
    return;
  }
  if (row.dataset.doc != null) {
    if (!repeatClick(e)) emit('open', { type: 'doc', path: row.dataset.doc, ...openHow(e) });   // D91
    else if (isPdf(row.dataset.doc)) openExternal(row.dataset.doc);   // PDF 를 두 번 누르면 기본 앱으로 (D201)
    return;
  }
  const dir = row.dataset.dir;
  if (e.target.closest('[data-toggle]')) {       // 화살표: 펼치기/접기만
    if (L === LISTS.work) return;   // '작업' 묶음의 폴더는 늘 펼쳐 있다 (D204)
    if (S.open.has(dir)) S.open.delete(dir);
    else S.open.add(dir);
    renderTree(L);
    return;
  }
  if (dir) S.open.add(dir);
  emit('open', { type: 'overview', path: dir, kind: L === LISTS.work ? 'work' : 'docs' });   // 그 목록의 종류로 (D233)
}

/** 프로젝트 기준 경로 → 전체 경로 (서버 OS 의 구분자로). '' 면 프로젝트 폴더 */
export function fullPath(path) {
  return path ? `${S.root}${S.sep}${path.split('/').join(S.sep)}` : S.root;
}

async function copy(text) {
  toast(await copyText(text) ? t('복사했습니다: {what}', { what: text }) : t('복사하지 못했습니다'), '');
}

/** 터미널에 넣을 경로: 글자·숫자·경로 기호 말고 다른 것(빈칸·&·$·괄호 등)이 있으면 작은따옴표로 감싼다 — PowerShell 이 한 낱말로 읽고
 * $·` 를 풀지 않게 (안의 ' 는 '' 로). 끝에 빈칸 — 이어서 치도록 */
// PowerShell 은 ' 말고도 ‘ ’ ‚ ‛ 를 작은따옴표로 읽는다 — 이름에 그런 글자가 있어도 문자열을 끝내지 못하게 모두 겹쳐 쓴다
export const psQuote = (text) => `'${String(text).replace(/['\u2018\u2019\u201a\u201b]/g, (c) => c + c)}'`;
export const shellWord = (text) => `${/^[\p{L}\p{N}_.\-\\/:@]+$/u.test(text) ? text : psQuote(text)} `;

/** Shift+1~5 의 터미널 번호 (0 부터) — 자판 위쪽 숫자 줄의 자리로 읽는다 (spotlight.js 와 같게, D137) */
const termDigit = (e) => (/^Digit[1-5]$/.test(e.code) ? Number(e.code.at(-1)) - 1 : null);

/**
 * 사이드바 목록의 행에서 보내는 키 (D195 — 문서의 Shift+→ 와 같은 키): Shift+→ 는 그 행의 위치(ref — '@경로', 형광펜·할 일 줄은 '@경로 N행',
 * 프로젝트 폴더는 전체 경로)를 최근에 쓴 터미널에 넣고 초점도 터미널로 — 우클릭 메뉴 '@경로 복사' 옆의 ▣ 터미널과 같은 글, 같은 길 (D51·D194, Enter 없이).
 * Ctrl+Shift+→ 는 초점을 그 행에 둔다 (↓ 로 옮겨 가며 이어 넣게), Shift+1~5·Ctrl+Shift+1~5 는 그 번호의 터미널로 (D137), Shift+← 는 그 글을 복사.
 * 다뤘으면 true — 부른 쪽은 → · ← 의 펼치기·접기와 글자로 찾기를 하지 않는다
 */
export function sendRowKey(e, path, line = 0) {
  if (!e.shiftKey || e.altKey || e.metaKey || e.isComposing || path == null) return false;
  const n = termDigit(e);
  const ref = line ? lineRef(path, Array.isArray(line) ? line : [line, line]) : path ? `@${path}` : '';   // line: 줄 하나, 또는 [첫 줄, 끝 줄] (담은 조각 — basket.js)
  if (e.key === 'ArrowRight' || n != null) {
    const text = ref ? `${ref} ` : shellWord(fullPath(''));
    const back = /** @type {HTMLElement} */ (e.target).closest?.('.row') || null;
    if (!e.repeat) emit(e.ctrlKey ? 'term-paste-stay' : 'term-paste', { text, n, back });   // back: 초점을 둘 곳 (Ctrl 을 더했을 때 — 문서가 아니라 이 행)
  } else if (e.key === 'ArrowLeft' && !e.ctrlKey) {
    if (!e.repeat) copy(ref || fullPath(''));
  } else return false;
  e.preventDefault();
  e.stopPropagation();
  return true;
}

/**
 * 경로의 우클릭 항목 (D248 — 트리 행·문서 빈 곳·코드 화면·PDF 가 함께 쓴다).
 * send: {ai}로 보내기·위치 복사 (@경로 — 0.129 까지는 복사 항목 옆의 '터미널' 단추, D51), copy: 전체 경로 복사,
 * open: 외부 편집기로 열기(PDF 는 기본 앱), reveal: 탐색기에서 보기, views: 모아 보기 (문서가 있는 폴더).
 * keys: 사이드바 행이면 Shift+→·Shift+← 를 오른쪽에 적는다 (D195 — 문서 안에서는 그 키가 현재 줄의 것이다)
 */
export function pathParts(path, isDoc, keys = false) {
  const ref = path ? `@${path}` : '';
  const full = fullPath(path);
  /** @type {MenuItem[]} */
  const send = [sendItem(ref ? `${ref} ` : shellWord(full), { hint: keys ? 'Shift+→' : '', tip: t('{ref} — 최근에 쓴 터미널에 (Enter 는 누르지 않음)', { ref: ref || full }) })];
  if (ref) send.push({ label: t('위치 복사'), hint: keys ? 'Shift+←' : '', tip: ref, action: () => copy(ref) });
  /** @type {MenuItem[]} */
  const open = isDoc ? [isPdf(path) ? { label: t('기본 앱으로 열기'), hint: t('두 번 누르기'), action: () => openExternal(path) } : { label: t('외부 편집기로 열기'), pc: true, action: () => openExternal(path) }] : [];
  /** @type {MenuItem[]} */
  const views = !isDoc && S.dirs.has(path)   // 문서가 있는 폴더 — 모아 보기 (parts.js)
    ? [{ label: path ? t('이 폴더 모아 보기') : t('모아 보기'), tip: t('표·그림 등을 문서 탭 하나에 펼쳐 놓습니다'), action: () => emit('parts', { path }) }]
    : [];
  return { send, copy: [{ label: t('전체 경로 복사'), tip: full, action: () => copy(full) }], open, reveal: [{ label: t('탐색기에서 보기'), pc: true, action: () => revealInExplorer(path) }], views };
}

/** 트리 행·문서 탭·모아 보기의 경로 항목 — 보내기·복사 → 열기 → 모아 보기 */
export function pathMenuItems(path, isDoc, keys = false) {
  const p = pathParts(path, isDoc, keys);
  return menuGroups(p.send, p.copy, [...p.open, ...p.reveal], p.views);
}

/** 파일 우클릭의 이름 바꾸기 (D66 — rename.js): 같은 폴더 안에서 이름만. F2 도 (트리·'코드'·'자료' 목록·최근 변경·검색) */
export const renameItem = (path) => ({ label: t('이름 바꾸기…'), hint: 'F2', action: () => emit('rename', { path }) });

/** 문서 삭제 (D104 — deletedoc.js): 이 트리의 문서만. 코드·자료 목록과 최근 변경·검색에는 넣지 않는다 */
const deleteItem = (path) => ({ label: t('문서 삭제…'), tip: t('휴지통으로 보냅니다'), action: () => emit('delete-doc', { path }) });

/** 우클릭의 새로 만들기 (D65·D105): 이 폴더에 새 문서 — 제목과 스타일을 묻고 만들어 바로 쓴다 */
export const newDocItem = (dir) => ({ label: t('새 문서 만들기…'), hint: 'Ctrl+N', action: () => emit('new-doc', { dir, section: 'docs' }) });
/** 우클릭의 새 폴더 (D114): 이 폴더 안에 — 빈 폴더는 트리에 나오지 않아 만든 뒤 그 폴더의 새 문서 창을 연다 */
export const newFolderItem = (dir) => ({ label: t('새 폴더 만들기…'), action: () => emit('new-folder', { dir }) });
/** 우클릭의 새 코드·자료 파일 (D177): 이 폴더에 — 이름을 묻고 빈 파일을 만들어 편집 모드로 연다 ('코드'·'자료' 목록의 폴더) */
export const newFileItem = (dir, kind) => ({ label: kind === 'code' ? t('새 코드 파일 만들기…') : t('새 자료 파일 만들기…'),
  action: () => emit('new-doc', { dir, section: kind === 'code' ? 'code' : 'others', kind }) });

/**
 * 문서 행의 우클릭 메뉴 — 새 창에서 열기(D95)·경로 항목·이름 바꾸기(D66) (트리·'코드'·'자료' 목록의 문서·최근 변경·검색이 함께 쓴다).
 * 누르기가 하는 일(새 문서 탭·지금 탭에서 열기)은 메뉴에 두지 않는다 (D248). 슬라이드로 바꾸기 요청은 아래쪽에 — 탭 막대 'AI 요청' 에도 있다
 * stars: 별표 항목이 다룰 경로들 — '폴더' 묶음에서 여럿 골랐으면 그것들 (D260)
 */
export function docMenuItems(path, type = 'doc', stars = [path]) {
  /** @type {MenuItem[]} */
  const asks = type === 'doc' && isMd(path) && !S.tab?.fileMap.get(path)?.deck
    ? [{ label: t('Lectern 슬라이드로 바꾸기 요청'), tip: t('터미널에 (Enter 는 누르지 않음)'), send: true, action: () => emit('term-paste', slideRequest(path)) }]
    : [];
  return menuGroups([{ header: path }], [...starItems(stars), { label: t('새 창에서 열기'), action: () => emit('open-window', { type, path }) }], pathMenuItems(path, true, true), asks, [renameItem(path)]);
}

/** 형광펜·물음·할 일 줄의 우클릭 (D143·D235): 그 자리로, 메모 달기, 형광펜이면 이것만·이 문서의 것 모두 지우기, 물음이면 풀이·AI 도구에·지우기 */
function itemMenu(row) {
  const path = row.dataset.itemDoc;
  const line = Number(row.dataset.line);
  const text = row.dataset.text;
  const mark = row.classList.contains('marks');
  const ro = !!S.tab?.readonly;
  /** @type {MenuItem[]} */
  const items = [{ header: `${path} · ${t('{a}행', { a: line })}` }, { label: t('그 자리로 가기'), action: () => emit('open', { type: 'doc', path, line }) }];
  if (row.classList.contains('asks')) {
    const asks = marksOf(S.tab)?.get(path)?.asks ?? [];
    items.push(...askItems({ path, line, text, solved: Number(row.dataset.solved) || 0 }), '-', ...docAskItems(path, asks));
    return items;
  }
  if (!ro) items.push({ label: t('메모 달기'), tip: t('메모 패널에 — 이 글이 제목이고, 메모에서 이 자리로 돌아옵니다 (줄이 밀려도 이 글로 찾습니다)'), action: () => emit('new-note', { title: text, path, line, end: line, find: text }) });
  if (mark && !ro) {
    items.push('-', { label: t('이 형광펜 지우기'), tip: t('글은 그대로 두고 칠한 것만'), action: () => emit('clear-marks', { path, line, text, color: row.dataset.color }) },
      { label: t('이 문서의 형광펜 모두 지우기…'), action: () => emit('clear-marks', { path }) });
  }
  return items;
}

/**
 * 형광펜 하위 묶음의 문서 행: 이 문서의 형광펜 모두·색마다 지우기
 * @returns {MenuItem[]}
 */
function clearItems(path) {
  const marks = marksOf(S.tab)?.get(path)?.marks ?? [];
  if (!marks.length || S.tab?.readonly) return [];
  const colors = [...new Set(marks.map((m) => m.color || ''))];
  const names = MARK_NAMES();
  return ['-', { label: t('이 문서의 형광펜 모두 지우기…'), tip: t('{n}곳 — 글은 그대로', { n: marks.length }), action: () => emit('clear-marks', { path }) },
    ...(colors.length > 1 ? colors.map((c) => ({ label: t('이 문서의 {color} 형광펜만 지우기…', { color: names[c] }), action: () => emit('clear-marks', { path, color: c }) })) : [])];
}

function onContextMenu(e) {
  const row = e.target.closest('.row');
  if (row?.dataset.file != null) return;   // 오피스 행 (D202) — others.js 의 bindFileRows 가 '자료' 목록의 메뉴를
  e.preventDefault();
  if (row?.dataset.itemDoc != null) {
    showMenu(e.clientX, e.clientY, itemMenu(row));
    return;
  }
  if (!row) {   // 목록의 빈 곳
    const L = listOf(e.target);
    const asks = L === LISTS.work && currentKind(L).id === 'asks' ? projectAskItems(marksOf(S.tab)) : [];   // 물음 목록 — 프로젝트의 물음 모두 (D235)
    /** @type {MenuItem[]} */
    const items = S.tab && !S.tab.readonly ? [newDocItem('')] : [];   // 폴더는 '폴더' 묶음에서만 (D203)
    if (asks.length && items.length) items.push('-');
    items.push(...asks);
    if (items.length) showMenu(e.clientX, e.clientY, items);
    return;
  }
  if (row.dataset.doc != null) {
    const path = row.dataset.doc;
    const kind = currentKind(listOf(row)).id;
    const asks = kind === 'asks' ? [...docAskItems(path, marksOf(S.tab)?.get(path)?.asks ?? []), ...projectAskItems(marksOf(S.tab))] : [];
    const items = [...docMenuItems(path), ...(kind === 'marks' ? clearItems(path) : [])];
    if (asks.length) items.push('-', ...asks);
    showMenu(e.clientX, e.clientY, S.tab?.readonly ? items : [...items, '-', newDocItem(dirname(path)), ...(isPdf(path) ? [] : [deleteItem(path)])]);   // PDF 는 보기만 (D201)
  }
  else showMenu(e.clientX, e.clientY, menuGroups([{ header: `${row.dataset.dir}/` }], [...starItems([row.dataset.dir]), newDocItem(row.dataset.dir)], pathMenuItems(row.dataset.dir, false)));
}

// 글자를 치면 그 글자로 시작하는 다음 행으로 (탐색기처럼 — others.js 와 같게). 잠깐 사이에 이어 치면 이어진 글자로
let typed = '';
let typedAt = 0;

/** 행의 위 행: 문서·폴더는 상위 폴더, 형광펜·할 일 줄은 그 문서 */
function parentRow(box, row) {
  if (row.dataset.itemDoc != null) return box.querySelector(`.row[data-doc="${CSS.escape(row.dataset.itemDoc)}"]`);
  const up = dirname(row.dataset.doc ?? row.dataset.dir ?? '');
  return up ? box.querySelector(`.row[data-dir="${CSS.escape(up)}"]`) : null;
}

/**
 * 문서 트리의 키 (D169 — '코드'·'자료'·'폴더' 목록과 같게): ↑·↓·Home·End 로 옮기고, → 는 폴더 펼치기(펼쳐 있으면 첫 항목), ← 는 접기·위 폴더,
 * 글자는 그 글자로 시작하는 행. Enter 는 누르기와 같고(문서 열기·폴더 개요), F2 는 이름 바꾸기, Shift+→ 는 그 행의 위치를 터미널로 (sendRowKey — D195)
 */
function onTreeKey(e) {
  const box = /** @type {HTMLElement} */ (e.currentTarget);
  const cur = /** @type {HTMLElement} */ (e.target).closest?.('.row');
  if (!cur) return;
  if (cur.dataset.file != null && (e.key === 'Enter' || e.key === 'F2')) return;   // 오피스 행 (D202) — bindFileRows 가 연다·이름 바꾸기
  if (e.key === 'Enter') {
    clickFromKey(e);
    return;
  }
  if (e.key === 'F2') {   // 이름 바꾸기 (D66)
    if (cur.dataset.doc != null) {
      e.preventDefault();
      emit('rename', { path: cur.dataset.doc });
    }
    return;
  }
  // Shift+→ 등: 그 행의 위치를 터미널로 (D195) — 형광펜·할 일 줄은 그 줄
  if (sendRowKey(e, cur.dataset.itemDoc ?? cur.dataset.doc ?? cur.dataset.file ?? cur.dataset.dir, cur.dataset.itemDoc != null ? Number(cur.dataset.line) : 0)) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  const rows = $$('.row', box);
  const i = rows.indexOf(cur);
  const go = (row) => {
    if (!row) return;
    rove(listOf(box), row);
    row.focus({ preventScroll: true });
    row.scrollIntoView({ block: 'nearest' });
  };
  const dir = cur.dataset.dir;
  const shut = dir != null && !cur.querySelector('.caret')?.classList.contains('open');
  const L = listOf(box);
  const folds = dir != null && L === LISTS.docs && !currentKind(L).file;   // '작업' 묶음·오피스 묶음은 폴더가 늘 펼쳐 있다 — 옮기기만
  const setOpen = (open) => {
    if (open) S.open.add(dir);
    else S.open.delete(dir);
    render();   // 초점은 그 폴더 행에 남는다 (keepFocus)
  };
  if (e.key === 'ArrowDown') go(rows[Math.min(rows.length - 1, i + 1)]);
  else if (e.key === 'ArrowUp') go(rows[Math.max(0, i - 1)]);
  else if (e.key === 'Home') go(rows[0]);
  else if (e.key === 'End') go(rows[rows.length - 1]);
  else if (e.key === 'ArrowRight' && dir != null) {
    if (folds && shut) setOpen(true);
    else go(rows[i + 1]);
  } else if (e.key === 'ArrowLeft') {
    if (folds && !shut) setOpen(false);
    else go(parentRow(box, cur));   // 거른 목록에서는 위 폴더가 보이지 않아 그대로
  } else if (e.key.length === 1 && e.key !== ' ' && !e.isComposing) {
    const now = Date.now();
    typed = now - typedAt > 800 ? e.key.toLowerCase() : typed + e.key.toLowerCase();
    typedAt = now;
    const same = [...typed].every((c) => c === typed[0]);   // 같은 글자를 거듭 치면 그 글자로 시작하는 다음 행
    const want = same ? typed[0] : typed;
    const from = same ? i + 1 : i;
    const order = [...rows.slice(from), ...rows.slice(0, from)];
    go(order.find((r) => (r.querySelector('.label')?.textContent || '').toLowerCase().startsWith(want)));
  } else return;
  e.preventDefault();
  e.stopPropagation();   // 현재 줄의 ↑·↓ 등 앱 단축키로 가지 않게
}

/** 보일 하위 묶음을 고르는 메뉴 (D202) */
function kindsMenu() {
  return [{ header: t('보일 하위 묶음') }, ...OPTIONAL_KINDS().map((k) => ({ label: k.name, current: kindOn(k.id), action: () => setKindOn(k.id, !kindOn(k.id)) }))];
}

export function focusFilter() {
  switchPanel('files');
  $('#lec-filter').focus();
  $('#lec-filter').select();
}

export function initTree() {
  on('show-panel', showPanel);
  for (const L of Object.values(LISTS)) {   // '문서'·'작업' 묶음 (D204)
    const tree = $(L.box);
    tree.addEventListener('click', onRowClick);
    middleClickOpens(tree, '.row[data-doc]');   // 가운데 버튼: 새 문서 탭 (D64)
    tree.addEventListener('contextmenu', onContextMenu);
    tree.addEventListener('keydown', onTreeKey);
    tree.addEventListener('focusin', (e) => { if (e.target.matches?.('.row')) rove(L, e.target); });   // 누른 행이 Tab 의 자리
  }
  const filter = $('#lec-filter');
  filter.addEventListener('input', render);
  filter.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      $('#lec-tree .row.file')?.click();
    } else if (e.key === 'Escape' && filter.value) {
      e.stopPropagation();
      filter.value = '';
      filter.dispatchEvent(new Event('input'));   // 트리와 문서 외 파일(others.js)을 함께 다시 그린다
    }
  });
  $('#lec-btn-titles').textContent = t('제목', { n: 2 });   // 영어는 여럿 'Titles' — 캡션·제목 칸의 '제목'은 하나 'Title'
  $('#lec-btn-titles').addEventListener('click', async () => {
    await saveConfig({ show_titles: !showTitles() });   // 다시 그리기는 'titles' 로
    emit('titles');   // 최근 변경·검색·폴더 보기의 문서 행도
  });
  $('#lec-btn-sort').addEventListener('click', openSort);
  on('config-follow', (keys) => {   // 다른 창에서 바꾼 제목 보이기·차례 (D159)
    if (!keys.has('show_titles') && !keys.has('side_sort') && !keys.has('doc_kinds')) return;
    render();
    if (keys.has('doc_kinds')) emit('doc-kinds');
    if (keys.has('show_titles')) emit('titles');
    if (keys.has('side_sort')) emit('side-sort');
  });
  $('#lec-btn-expand').addEventListener('click', openExpand);
  for (const box of $$('#lec-docs .doc-kinds')) {   // 보일 하위 묶음 고르기 (D202 — 설정 창 '일반' 과 같다, 오피스 넷)
    box.addEventListener('contextmenu', (e) => {
      e.preventDefault();
      showMenu(e.clientX, e.clientY, kindsMenu());
    });
  }
  for (const box of $$('#lec-docs .doc-kinds, #lec-work .doc-kinds')) {   // 하위 묶음의 머리줄 (D143·D204)
    box.addEventListener('click', (e) => {
      const L = listOf(box);
      const id = e.target.closest('.kind-head')?.dataset.kind;
      if (!id || !S.tab) return;
      // '문서' 의 '전체' 는 가운데에도 프로젝트 전체 개요 (D232 — 이미 펼쳐 있어도. 하위 폴더를 고른 뒤 처음 화면으로 돌아가는 길).
      // 다른 하위 묶음은 사이드바 목록만 거른다 — 문서를 읽다가 목록을 거를 때 화면이 바뀌지 않게
      if (L === LISTS.docs && id === 'all' && (S.view?.type !== 'overview' || S.view.path || S.view.kind !== 'docs')) emit('open', { type: 'overview', path: '', kind: 'docs' });
      if (currentKind(L).id === id) return;
      S.tab.side[L.side] = id;
      saveConfig({ [L.conf]: id });
      $(L.box).scrollTop = 0;
      render();
    });
  }
  on('files-open', render);   // 묶음을 펼치면 — '작업' 묶음은 그때 형광펜·할 일을 읽는다 (D204)
  for (const b of $$('.side-tabs button')) b.addEventListener('click', () => switchPanel(b.dataset.tab));

  on('tree', () => {   // 문서가 바뀌었으면 형광펜·할 일도 다시 (보고 있을 때만 받는다)
    if (S.tab?.marks) S.tab.marks.stale = true;
    render();
  });
  on('changed', render);
  on('tab', onTab);
  on('view', revealCurrent);
  on('others-read', (tab) => { if (tab === S.tab) render(); });   // 오피스 하위 묶음 (D202) — 문서 외 파일 목록을 받으면
  on('stars', (tab) => { if (tab === S.tab) render(); });   // 이름 옆의 별 (D260)
  on('titles', render);   // 설정 창의 '문서 제목 보이기' (사이드바 '제목' 버튼과 같다)
}
