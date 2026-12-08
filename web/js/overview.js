// 폴더 개요 화면: 최근 변경, 하위 폴더, 문서 목록(제목·요약·수정 시각), 맨 아래에 하위 폴더와 문서의 마인드맵 (D231 — foldermap.js).
// 머리의 단추로 종류를 고른다 — 문서·자료·코드·작업·모두 (D233 — ovkinds.js). 문서는 서버의 /api/overview, 나머지는 사이드바 목록이 받는 것으로

import { S, emit, on } from './store.js';
import { getJSON } from './api.js';
import { setToc, PARTS } from './toc.js';
import { setStatus } from './status.js';
import { clearChanges } from './diffmark.js';
import { paneOf } from './panes.js';
import { kindBadge, labelOf } from './tree.js';
import { html, setHtml } from './html.js';
import { $, timeAgo, formatDateTime, openHow } from './util.js';
import { t } from './i18n.js';
import { hasFolderMap, folderMapHtml, placeFolderMap } from './foldermap.js';
import { kindOf, loadKind, kindData, kindSub, kindButtons, kindParts, fileNodes } from './ovkinds.js';
import { openFile, fileMenuItems } from './others.js';
import { docMenuItems } from './tree.js';
import { showMenu } from './ui.js';

function crumbs(path, tab) {
  const parts = path ? path.split('/') : [];
  const items = [html`<button type="button" data-dir="">${tab.name}</button>`];
  parts.slice(0, -1).forEach((name, i) => {
    items.push(html`<button type="button" data-dir="${parts.slice(0, i + 1).join('/')}">${name}</button>`);
  });
  return parts.length ? html`<nav class="crumbs" aria-label="${t('상위 폴더')}">${items.flatMap((item, i) => (i ? [html`<span class="sep">/</span>`, item] : [item]))}</nav>` : '';
}

function relativeDir(filePath, base) {
  const dir = filePath.includes('/') ? filePath.slice(0, filePath.lastIndexOf('/')) : '';
  if (!base) return dir;
  return dir === base ? '' : dir.slice(base.length + 1);
}

/** 자료·코드·작업·모두의 개요 (D233) — 머리와 ovkinds 의 절들, 맨 아래 마인드맵 */
function renderKind(d, tab, kind) {
  const parts = [html`<header class="ov-head">${crumbs(d.path, tab)}<h1>${d.name}</h1><p class="ov-sub">${kindSub(kind, d)}</p>${kindButtons(kind)}</header>`];
  parts.push(...kindParts(tab, kind, d, d.path));
  if (d.total && hasFolderMap(tab, d.path, kind)) parts.push(folderMapHtml());
  return parts;
}

function render(d, tab) {
  const recent = d.total > 3 ? d.recent : [];
  const parts = [];
  parts.push(html`<header class="ov-head">${crumbs(d.path, tab)}<h1>${d.name}</h1>
    <p class="ov-sub">${d.total ? t('문서 {n}개', { n: d.total }) : t('문서 없음')}${d.dirs.length ? `, ${t('폴더 {n}개', { n: d.dirs.length })}` : ''}</p>
    ${kindButtons('docs')}
    ${d.total ? html`<p class="ov-parts"><span>${t('모아 보기')}</span>${Object.entries(PARTS).map(([k, p]) => html`<button type="button" data-parts="${k}"
      title="${t('{scope}의 {kind} 모아 보기 — 문서 탭에 펼칩니다', { scope: d.path ? t('{folder} 폴더(하위 포함)', { folder: d.path }) : t('프로젝트 전체'), kind: p.many })}">${p.many}</button>`)}</p>` : ''}</header>`);

  if (recent.length) {
    parts.push(html`<section class="ov-sec"><h2>${t('최근 변경')}</h2><ol class="ov-rail">${recent.map((f) => {
      const fresh = tab.changed.has(f.path);
      const where = relativeDir(f.path, d.path);
      return html`<li><button type="button" data-doc="${f.path}" title="${f.path}, ${formatDateTime(f.mtime)}">
        <span class="when">${timeAgo(f.mtime)}</span><span class="mark${fresh ? ' fresh' : ''}" aria-hidden="true"></span>
        <span class="t">${labelOf(f)}${fresh ? html`<span class="sr">${t('(새 변경)')}</span>` : ''}</span>
        <span class="where">${where}</span></button></li>`;
    })}</ol></section>`);
  }

  if (d.dirs.length) {
    parts.push(html`<section class="ov-sec"><h2>${t('폴더')}</h2><ul class="ov-dirs">${d.dirs.map((x) => html`
      <li><button type="button" data-dir="${x.path}">
        <span class="name">${x.name}</span>
        <span class="meta">${t('문서 {n}개', { n: x.count })}${x.mtime ? `, ${t('{when} 수정', { when: timeAgo(x.mtime) })}` : ''}</span>
      </button></li>`)}</ul></section>`);
  }

  if (d.files.length) {
    parts.push(html`<section class="ov-sec"><h2>${d.dirs.length ? t('이 폴더의 문서') : t('문서')}</h2><ul class="ov-files">${d.files.map((f) => {
      const fresh = tab.changed.has(f.path);
      const other = labelOf(f) === f.name ? f.title : f.name;   // 목록에 보이지 않는 쪽 (D202 — 기본은 파일 이름이 위, 제목이 아래)
      return html`<li><button type="button" data-doc="${f.path}">
        <span class="t">${labelOf(f)}${kindBadge(f)}${fresh ? html`<span class="fresh-dot" title="${t('열어 보기 전에 바뀜')}"></span>` : ''}</span>
        <span class="when" title="${formatDateTime(f.mtime)}">${timeAgo(f.mtime)}</span>
        ${other && other !== labelOf(f) ? html`<span class="fname">${other}</span>` : ''}
        ${f.summary ? html`<span class="sum">${f.summary}</span>` : ''}
      </button></li>`;
    })}</ul></section>`);
  }

  if (d.total && hasFolderMap(tab, d.path, 'docs')) parts.push(folderMapHtml());   // 하위 폴더가 없으면 위의 문서 목록과 같다

  if (!d.total) {
    parts.push(html`<p class="ov-empty">${t('이 폴더에는 문서(Markdown·HTML)가 없습니다. 숨김 폴더와 node_modules 같은 제외 폴더는 보이지 않습니다.')}</p>`);
  }
  return parts;
}

/** 자료·코드·작업·모두의 개요 데이터 — 사이드바 목록이 받는 것을 그 폴더 아래로 (ovkinds.kindData) */
async function kindOverview(tab, path, kind) {
  await loadKind(tab, kind);
  const name = path ? path.slice(path.lastIndexOf('/') + 1) : tab.name;
  return { ...kindData(tab, kind, path), path, name };
}

/** 폴더 개요를 칸(pane)에 그린다. 프로젝트는 칸의 탭(pane.tab). 그 칸에서 더 나중에 시작한 렌더링이 있으면 결과를 버린다(false).
 * kind: 문서·자료·코드·작업·모두 (D233 — 없으면 사이드바에서 펼친 묶음의 종류)
 * @param {Pane} pane
 * @param {string} path
 * @param {ShowOptions & { kind?: string }} [options]
 */
export async function showOverview(pane, path, { scrollTop, kind: want } = {}) {
  const id = ++pane.renderId;
  const { view, tab } = pane;
  const kind = kindOf(want);
  let data;
  try {
    data = kind === 'docs' ? await getJSON(`/api/overview?p=${encodeURIComponent(tab.id)}&path=${encodeURIComponent(path)}`) : await kindOverview(tab, path, kind);
  } catch (err) {
    if (id !== pane.renderId) return false;
    view.className = 'overview';
    setHtml(view, html`<div class="ov-empty"><h1>${path || tab.name}</h1><p>${t('폴더를 읽지 못했습니다 ({error}). 삭제되었거나 숨김 폴더일 수 있습니다.', { error: err.message })}</p></div>`);
    setToc(pane, null);
    clearChanges(pane);
    emit('rendered', pane);
    return true;
  }
  if (id !== pane.renderId) return false;

  const top = typeof scrollTop === 'function' ? scrollTop() : scrollTop;   // 함수면 바꿔 끼우기 직전의 위치 (refreshView)
  view.className = 'overview';
  pane.ovKind = kind;
  pane.ovFiles = kind === 'docs' ? null : fileNodes(data);
  const map = view.querySelector('.ov-mm');   // 같은 폴더·종류면 마인드맵은 옮겨 놓는다 — 접고 펼친 것·확대한 자리도 그대로
  setHtml(view, kind === 'docs' ? render(data, tab) : renderKind(data, tab, kind));
  placeFolderMap(pane, data.path, map, kind);
  setToc(pane, null);
  clearChanges(pane);
  pane.scroller.scrollTop = top ?? 0;
  setStatus({ path: path ? `${path}/` : t('{name} (프로젝트 루트)', { name: tab.name }), info: kind === 'docs' ? t('문서 {n}개', { n: data.total }) : kindSub(kind, data) }, pane);
  emit('rendered', pane);
  return true;
}

export function initOverview() {
  $('#lec-panes').addEventListener('click', (e) => {
    const pane = paneOf(e.target);
    if (!pane?.view.classList.contains('overview')) return;
    const part = e.target.closest('button[data-parts]');   // 이 폴더의 표·그림 등 모아 보기 (parts.js)
    if (part) {
      emit('parts', { path: pane.current?.path || '', kind: part.dataset.parts });
      return;
    }
    const kindBtn = e.target.closest('.ov-kinds button[data-kind]');   // 종류 (D233) — 같은 폴더, 기록은 한 칸
    if (kindBtn) {
      if (kindBtn.dataset.kind !== pane.ovKind) emit('open', { type: 'overview', path: pane.current?.path || '', kind: kindBtn.dataset.kind });
      return;
    }
    const btn = e.target.closest('button[data-doc], button[data-dir], button[data-file]');
    if (!btn || btn.closest('.ov-mm')) return;   // 마인드맵은 제가 다룬다 (foldermap.js)
    if (btn.dataset.file != null) openFile(pane.ovFiles?.get(btn.dataset.file) || { path: btn.dataset.file, name: btn.dataset.file }, openHow(e));   // 자료·코드 (D233)
    else if (btn.dataset.doc != null) emit('open', { type: 'doc', path: btn.dataset.doc, ...(btn.dataset.line ? { line: Number(btn.dataset.line) } : {}), ...openHow(e) });   // Ctrl+누르기·가운데 버튼: 새 문서 탭 (D64). 작업의 줄은 그 줄로
    else {
      if (btn.dataset.dir) S.open.add(btn.dataset.dir);
      emit('open', { type: 'overview', path: btn.dataset.dir, kind: pane.ovKind });   // 종류는 그대로 (D233)
    }
  });
  $('#lec-panes').addEventListener('contextmenu', (e) => {   // 문서·파일의 우클릭 — 사이드바 목록과 같은 메뉴 (D233)
    const pane = paneOf(e.target);
    if (!pane?.view.classList.contains('overview')) return;
    const btn = e.target.closest('button[data-doc], button[data-file]');
    if (!btn || btn.closest('.ov-mm')) return;
    const n = btn.dataset.file != null ? pane.ovFiles?.get(btn.dataset.file) : null;
    if (btn.dataset.file != null && !n) return;
    e.preventDefault();
    showMenu(e.clientX, e.clientY, n ? fileMenuItems(n) : docMenuItems(btn.dataset.doc));
  });
  on('others', (tab) => {   // 파일이 생기거나 지워짐 — 자료·코드·모두의 개요를 다시 (문서는 watch.js 가 이미)
    for (const pane of tab?.panes || []) {
      if (pane.current?.type === 'overview' && pane.ovKind && !['docs', 'work'].includes(pane.ovKind)) emit('refresh-auto', pane);
    }
  });
}
