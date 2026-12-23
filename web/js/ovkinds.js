// 폴더 개요의 종류 (D233): 개요 머리의 단추 '문서 · 자료 · 코드 · 작업 · 모두' 로 고른다 — 사이드바 '파일' 탭의 묶음과 같은 나눔.
// - 문서: 서버의 /api/overview (제목·요약 — overview.js 가 그린다). 자료·코드·모두: 사이드바 목록이 받는 문서 외 파일 트리(GET /api/others —
//   others.overviewTree)를 그 폴더 아래로 잘라 최근 변경·하위 폴더·이 폴더의 파일. 작업: 형광펜·열린 할 일(GET /api/marks — tree.loadMarks)을
//   그 폴더 아래(하위 폴더도) 문서마다 — 줄을 누르면 그 문서의 그 줄로.
// - 처음 종류는 사이드바에서 펼친 묶음 (문서→문서, 자료→자료, 코드→코드, 작업→작업, 폴더→모두). 사이드바 목록의 폴더를 누르면 그 목록의 종류.
//   개요 안에서 하위 폴더·위 폴더·마인드맵으로 옮겨도 종류는 그대로. 뒤로 가면 그때의 종류 (nav.js 가 화면에 kind 를 적는다).
// - 마인드맵(foldermap.js)도 그 종류의 나무 (kindTree). 보기만 한다 — 제외 폴더(안을 훑지 않았다)·숨김은 없다.

import { loadOthers, overviewTree, openSection } from './others.js';
import { loadMarks, labelOf, kindBadge } from './tree.js';
import { fileIcon } from './icons.js';
import { html } from './html.js';
import { timeAgo, formatDateTime, formatSize, dirname } from './util.js';
import { t } from './i18n.js';

const RECENT = 6;         // 최근 변경 — 문서 개요(서버 RECENT_IN_OVERVIEW)와 같게
const MAX_FILES = 300;    // '이 폴더의 파일' — 넘으면 앞의 것만 (사이드바 목록에는 모두)
const MAX_ITEMS = 400;    // 작업의 줄 — 넘으면 앞의 것만 (사이드바 '작업' 에는 모두)

const IDS = ['docs', 'files', 'code', 'work', 'all'];
/** 개요 머리의 단추 — 차례는 사이드바 묶음과 같게 (D205) */
export const OV_KINDS = () => [
  { id: 'docs', name: t('문서'), tip: t('Markdown·HTML 문서 — 제목과 요약') },
  { id: 'files', name: t('자료'), tip: t("문서도 코드도 아닌 파일 — 사이드바 '자료' 와 같게") },
  { id: 'code', name: t('코드'), tip: t('소스·스크립트·설정 파일') },
  { id: 'work', name: t('작업'), tip: t('문서 속 형광펜과 열린 할 일 — 문서마다') },
  { id: 'all', name: t('모두'), tip: t("문서와 파일 모두 — 사이드바 '폴더' 와 같게") },
];
const FROM_SECTION = { star: 'all', docs: 'docs', others: 'files', code: 'code', work: 'work', folder: 'all' };

/** 개요의 종류 — 주지 않았거나 모르는 것이면 사이드바에서 펼친 묶음의 종류 */
export const kindOf = (kind) => (IDS.includes(kind) ? kind : FROM_SECTION[openSection()] || 'docs');

/** 그 종류의 개요에 쓸 것을 받아 둔다 — 자료·코드·모두는 문서 외 파일 목록, 작업은 형광펜·할 일 */
export async function loadKind(tab, kind) {
  if (kind === 'files' || kind === 'code' || kind === 'all') await loadOthers(tab);
  else if (kind === 'work') await loadMarks(tab);
}

/** 문서의 형광펜·할 일 (줄 차례) — mark: 형광펜이면 참 */
function itemsOf(tab, f) {
  const d = tab.marks?.data?.get(f.path);
  if (!d) return [];
  return [...d.marks.map((m) => ({ ...m, mark: true })), ...d.tasks.map((x) => ({ ...x, mark: false }))].sort((a, b) => a.line - b.line);
}
/** 문서의 형광펜·할 일 수 — 작업 개요·마인드맵의 수 */
export const workCount = (tab, f) => {
  const d = tab.marks?.data?.get(f.path);
  return d ? d.marks.length + d.tasks.length : 0;
};

/** keep 에 맞는 문서만 남긴 트리 (빈 폴더는 뺀다) */
function pickDocs(nodes, keep) {
  const out = [];
  for (const n of nodes) {
    if (n.type !== 'dir') {
      if (keep(n)) out.push(n);
      continue;
    }
    const children = pickDocs(n.children, keep);
    if (children.length) out.push({ ...n, children });
  }
  return out;
}

/** 종류의 나무 (프로젝트 전체) — 받지 않았으면 null. 문서는 사이드바 '문서' 트리, 작업은 형광펜·할 일이 있는 문서만 */
export function kindTree(tab, kind) {
  if (!tab?.treeLoaded) return null;
  if (kind === 'docs') return tab.tree;
  if (kind === 'work') return tab.marks?.data ? pickDocs(tab.tree, (f) => workCount(tab, f) > 0) : null;
  return overviewTree(tab, kind);
}

/** 트리에서 그 폴더 아래의 노드 목록 (없으면 null) */
export function nodesAt(tree, path) {
  if (!tree || !path) return tree;
  const walk = (nodes) => {
    for (const n of nodes) {
      if (n.type !== 'dir' || !n.children) continue;
      if (n.path === path) return n.children;
      if (path.startsWith(`${n.path}/`)) return walk(n.children);
    }
    return null;
  };
  return walk(tree);
}

/** 잎(문서·파일) 모두 */
function* leaves(nodes) {
  for (const n of nodes) {
    if (n.type === 'dir') yield* leaves(n.children || []);
    else yield n;
  }
}

/** 잎 하나의 수 — 작업은 그 문서의 형광펜·할 일, 그 밖은 1 */
export const weightOf = (tab, kind) => (kind === 'work' ? (f) => workCount(tab, f) : () => 1);

/** 문서인지 (사이드바 '문서' 트리의 노드 — 합친 트리에서는 doc) */
const isDocNode = (f) => !!(f.kind || f.doc);

/** 종류 개요의 수: 머리 아래 한 줄 */
const COUNT = {
  files: (n) => t('자료 {n}개', { n }),
  code: (n) => t('코드 {n}개', { n }),
  all: (n) => t('파일 {n}개', { n }),
  work: (n) => t('형광펜·할 일 {n}개', { n }),
};
/** 하위 폴더 카드·마인드맵의 폴더에 붙는 수 */
export const countText = (kind, n) => (COUNT[kind] || ((x) => t('문서 {n}개', { n: x })))(n);

/**
 * 자료·코드·작업·모두의 개요 — 그 폴더 아래를 잘라 센다. 받지 못했으면 error
 * @returns {{ nodes: any[] | null, total: number, dirs: any[], files: any[], recent: any[], error?: string, truncated?: boolean, limit?: number, docs?: number }}
 */
export function kindData(tab, kind, path) {
  const all = kindTree(tab, kind);
  if (!all) {
    const error = kind === 'work' ? tab.marks?.error : tab.others?.error;
    return { nodes: null, total: 0, dirs: [], files: [], recent: [], error: error || t('목록을 읽지 못했습니다. F5 를 누르면 다시 읽습니다.') };
  }
  const nodes = nodesAt(all, path) || [];
  const weight = weightOf(tab, kind);
  const sum = (list) => [...leaves(list)].reduce((s, f) => s + weight(f), 0);
  const dirs = nodes.filter((n) => n.type === 'dir').map((n) => {
    const inner = [...leaves(n.children)];
    return { name: n.name, path: n.path, count: inner.reduce((s, f) => s + weight(f), 0), mtime: inner.reduce((m, f) => Math.max(m, f.mtime || 0), 0) };
  });
  const files = nodes.filter((n) => n.type !== 'dir');
  const every = [...leaves(nodes)];
  const recent = kind === 'work' ? [] : every.filter((f) => f.mtime).sort((a, b) => b.mtime - a.mtime).slice(0, RECENT);
  const out = { nodes, total: sum(nodes), dirs, files, recent, docs: kind === 'work' ? every.length : undefined };
  if (kind !== 'work' && tab.others?.data?.truncated) Object.assign(out, { truncated: true, limit: tab.others.data.limit });
  return out;
}

/** 개요 머리 아래 한 줄 — 수, 폴더 수 */
export function kindSub(kind, d) {
  if (d.error) return '';
  const n = kind === 'work' && d.total ? `${countText(kind, d.total)} · ${t('문서 {n}개', { n: d.docs })}` : countText(kind, d.total);
  return d.dirs.length ? `${n}, ${t('폴더 {n}개', { n: d.dirs.length })}` : n;
}

/** 개요 머리의 종류 단추 */
export function kindButtons(kind) {
  return html`<p class="ov-kinds" role="group" aria-label="${t('보일 것')}">${OV_KINDS().map((k) => html`<button type="button" data-kind="${k.id}"
    aria-pressed="${k.id === kind}" title="${k.tip}">${k.name}</button>`)}</p>`;
}

function relativeDir(filePath, base) {
  const dir = dirname(filePath);
  if (!base) return dir;
  return dir === base ? '' : dir.slice(base.length + 1);
}

/** 잎 하나의 단추 속성 — 문서는 data-doc, 파일은 data-file */
const leafAttr = (f) => (isDocNode(f) ? html`data-doc="${f.path}"` : html`data-file="${f.path}"`);
const leafLabel = (f) => (isDocNode(f) ? labelOf(f) : f.name);

/** 작업: 그 폴더 아래 문서마다 형광펜·할 일 줄 */
function workHtml(tab, d, path) {
  const docs = [...leaves(d.nodes)];
  let left = MAX_ITEMS;
  const blocks = [];
  for (const f of docs) {
    if (left <= 0) break;
    const items = itemsOf(tab, f).slice(0, left);
    left -= items.length;
    const where = relativeDir(f.path, path);
    blocks.push(html`<li class="ov-wdoc"><button type="button" class="ov-wtitle" data-doc="${f.path}" title="${f.path}">
      <span class="t">${labelOf(f)}</span>${where ? html`<span class="where">${where}</span>` : ''}<span class="n">${workCount(tab, f)}</span></button>
      <ul class="ov-witems">${items.map((it) => html`<li><button type="button" data-doc="${f.path}" data-line="${it.line}" title="${t('{a}행', { a: it.line })} · ${it.text}">
        <span class="swatch${it.mark ? ` mark-${it.color || 'yellow'}` : ' task'}" aria-hidden="true"></span><span class="txt">${it.text || '…'}</span></button></li>`)}</ul></li>`);
  }
  const more = d.total > MAX_ITEMS ? html`<p class="ov-note">${t("줄이 많아 {n}개까지만 보입니다 — 모두는 사이드바 '작업' 에", { n: MAX_ITEMS })}</p>` : '';
  return html`<section class="ov-sec"><h2>${t('형광펜·할 일')}</h2><ul class="ov-work">${blocks}</ul>${more}</section>`;
}

/**
 * 자료·코드·작업·모두의 절들 — 최근 변경·폴더·이 폴더의 파일 (작업은 문서마다의 줄)
 * @param {any} tab @param {string} kind @param {ReturnType<typeof kindData>} d @param {string} path
 */
export function kindParts(tab, kind, d, path) {
  if (d.error) return [html`<p class="ov-empty">${d.error}</p>`];
  const parts = [];
  if (d.recent.length && d.total > 3) {
    parts.push(html`<section class="ov-sec"><h2>${t('최근 변경')}</h2><ol class="ov-rail">${d.recent.map((f) => {
      const fresh = isDocNode(f) && tab.changed.has(f.path);
      return html`<li><button type="button" ${leafAttr(f)} title="${f.path}, ${formatDateTime(f.mtime)}">
        <span class="when">${timeAgo(f.mtime)}</span><span class="mark${fresh ? ' fresh' : ''}" aria-hidden="true"></span>
        <span class="t">${leafLabel(f)}</span><span class="where">${relativeDir(f.path, path)}</span></button></li>`;
    })}</ol></section>`);
  }
  if (d.dirs.length) {
    parts.push(html`<section class="ov-sec"><h2>${t('폴더')}</h2><ul class="ov-dirs">${d.dirs.map((x) => html`
      <li><button type="button" data-dir="${x.path}">
        <span class="name">${x.name}</span>
        <span class="meta">${countText(kind, x.count)}${x.mtime && kind !== 'work' ? `, ${t('{when} 수정', { when: timeAgo(x.mtime) })}` : ''}</span>
      </button></li>`)}</ul></section>`);
  }
  if (kind === 'work') {
    if (d.total) parts.push(workHtml(tab, d, path));
  } else if (d.files.length) {
    const title = { files: [t('이 폴더의 자료'), t('자료')], code: [t('이 폴더의 코드'), t('코드')], all: [t('이 폴더의 파일'), t('파일')] }[kind];
    const shown = d.files.slice(0, MAX_FILES);
    parts.push(html`<section class="ov-sec"><h2>${title[d.dirs.length ? 0 : 1]}</h2><ul class="ov-files ov-plain">${shown.map((f) => {
      const doc = isDocNode(f);
      const fresh = doc && tab.changed.has(f.path);
      const other = doc && labelOf(f) === f.name ? f.title : f.name;
      const sub = doc ? (other && other !== labelOf(f) ? other : '') : formatSize(f.size);
      return html`<li><button type="button" ${leafAttr(f)} title="${f.path}">
        <span class="t">${doc ? fileIcon(f.name, f.kind, f.deck) : fileIcon(f.name)}<span class="nm">${leafLabel(f)}</span>${doc ? kindBadge(f) : ''}${fresh ? html`<span class="fresh-dot" title="${t('열어 보기 전에 바뀜')}"></span>` : ''}</span>
        <span class="when" title="${formatDateTime(f.mtime)}">${f.mtime ? timeAgo(f.mtime) : ''}</span>
        ${sub ? html`<span class="fname">${sub}</span>` : ''}
      </button></li>`;
    })}</ul>${d.files.length > MAX_FILES ? html`<p class="ov-note">${t('파일이 많아 {n}개까지만 보입니다 — 모두는 사이드바 목록에', { n: MAX_FILES })}</p>` : ''}</section>`);
  }
  if (d.truncated) parts.push(html`<p class="ov-note">${t('파일이 많아 {n}개까지만 보입니다', { n: d.limit })}</p>`);
  if (!d.total) {
    const empty = {
      files: t('이 폴더에는 자료가 없습니다. 숨김 폴더와 node_modules 같은 제외 폴더는 보이지 않습니다.'),
      code: t('이 폴더에는 코드 파일이 없습니다. 숨김 폴더와 node_modules 같은 제외 폴더는 보이지 않습니다.'),
      all: t('이 폴더에는 파일이 없습니다. 숨김 폴더와 node_modules 같은 제외 폴더는 보이지 않습니다.'),
      work: t('이 폴더의 문서에는 형광펜도 열린 할 일도 없습니다 — 글을 고르고 M 을 누르면 형광펜'),
    }[kind];
    parts.push(html`<p class="ov-empty">${empty}</p>`);
  }
  return parts;
}

/** 개요의 파일 노드 (data-file 의 경로 → 노드) — 누를 때 연다 */
export function fileNodes(d) {
  const map = new Map();
  for (const f of leaves(d.nodes || [])) if (!isDocNode(f)) map.set(f.path, f);
  return map;
}
