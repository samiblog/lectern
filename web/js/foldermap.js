// 폴더 개요의 마인드맵 (D231): 개요 맨 아래에 그 폴더의 하위 폴더와 문서를 마인드맵으로 그린다 — 보기만 한다.
// 나무는 사이드바 '문서' 트리(tab.tree)의 그 폴더 아래 — 문서(md·html·PDF)와 문서가 든 폴더만 (숨김·제외 폴더는 트리처럼 없다).
// 그리기는 리서치 지도의 마인드맵(mindmap.js, D225)과 같은 Markmap — 처음 그릴 때 web/vendor/markmap 에서 불러온다. 선은 회색 한 가지 (가지 색 없음).
// - 가운데는 이 폴더, 가지는 하위 폴더(옆의 수는 그 안의 문서), 잎은 문서. 문서를 누르면 그 문서 (Ctrl+누르기는 새 문서 탭),
//   폴더 이름을 누르면 그 폴더의 개요, 동그라미는 접고 펼친다. 열어 보기 전에 바뀐 문서는 호박색.
// - 높이는 그린 나무에 맞춘다 — 배율 1 을 넘겨 키우지 않는다. 잎이 많으면 얕은 곳부터 들어갈 만큼만 펼치고 큰 폴더는 접어 둔다 (글이 읽히게). 펼치면 그만큼 길어진다.
//   Ctrl+휠 확대, 끌어 옮기기 — 휠만 굴리면 개요가 스크롤된다. 사람이 확대하거나 옮긴 뒤에는 '맞추기' 를 누를 때까지 그대로.
// - 개요를 다시 그려도 (Claude 가 문서를 고침) 같은 폴더면 마인드맵은 그대로 둔다 — 접고 펼친 것·확대한 자리도. 바뀐 나무만 다시.
// - 하위 폴더가 없는 폴더는 문서 목록과 같아 그리지 않는다. 켜고 끈 것은 설정 overview_mindmap 에 (모든 폴더에, 기본 켜짐).
// - 개요의 종류(D233 — ovkinds.js)를 따른다: 자료·코드·모두는 그 파일들(누르면 사이드바 목록처럼 연다), 작업은 형광펜·할 일이 있는 문서와 그 수.

import { S, emit, on } from './store.js';
import { saveConfig } from './api.js';
import { html, setHtml } from './html.js';
import { t } from './i18n.js';
import { labelOf } from './tree.js';
import { markmap } from './mindmap.js';
import { bindMapZoom } from './mapzoom.js';
import { openHow } from './util.js';
import { kindTree, nodesAt, weightOf, countText } from './ovkinds.js';
import { openFile } from './others.js';

const MAX_LEAVES = 36;   // 처음에 펼쳐 둘 잎의 수 — 넘으면 큰 폴더는 이름까지만 (동그라미로 펼친다)
const MAX_LABEL = 60;    // 노드 글의 길이 — 넘으면 줄인다 (마우스를 올리면 경로)
const MIN_H = 140;       // 그림 칸의 높이 (px)
const MAX_H = 900;       // 칸이 이보다 낮으면 칸의 높이까지
const FIT = 0.95;        // markmap 의 fitRatio
const LINE = '#9a9a9a';  // 선·동그라미의 색 — 한 가지 무채색 (사용자 요청 — 가지마다 색을 달리하지 않는다. 밝은·어두운 바탕 모두에서 보이는 회색)
const SHRINK = 0.85;     // 칸에 맞추려고 글을 줄이는 끝 — 13.5px 글이 11px 남짓

const live = new Set();  // 그린 마인드맵 — 칸이 다른 화면으로 가면 걷는다 (markmap 은 전역 훅에 자신을 단다 — 걷지 않으면 남는다)

/** 개요에 마인드맵을 펼치는지 (설정 overview_mindmap — 기본 켜짐) */
export const folderMapOn = () => S.config?.overview_mindmap !== false;

/** 그 폴더 아래에 (그 종류의) 하위 폴더가 있는지 — 없으면 목록과 같아 마인드맵을 그리지 않는다 */
export function hasFolderMap(tab, path, kind = 'docs') {
  const nodes = nodesAt(kindTree(tab, kind), path);
  return !!nodes?.some((n) => n.type === 'dir');
}

/** 개요의 마지막 절 — 켜져 있으면 그림이 들어갈 자리, 꺼져 있으면 켜는 단추 */
export function folderMapHtml() {
  return folderMapOn()
    ? html`<section class="ov-sec ov-mm-sec"><h2>${t('마인드맵')}</h2><div class="ov-mm-slot"></div></section>`
    : html`<p class="ov-mm-off"><button type="button" class="text-btn" data-mm="on" title="${t('하위 폴더와 문서를 마인드맵으로 — 모든 폴더의 개요에')}">${t('마인드맵으로 보기')}</button></p>`;
}

const clip = (s) => (s.length > MAX_LABEL ? `${s.slice(0, MAX_LABEL - 1)}…` : s);

/** 처음에 펼쳐 둘 폴더 — 얕은 곳부터, 한 폴더의 하위 폴더들을 함께 펼쳐 보이는 잎이 MAX_LEAVES 를 넘지 않을 만큼.
 * 형제 폴더는 함께 펼치거나 함께 접는다 (몇 장만 펼쳐 있으면 왜 그런지 읽히지 않는다). 작은 폴더는 깊이까지, 큰 폴더는 그 이름까지 */
function initialOpen(nodes) {
  const open = new Set();
  let visible = nodes.length;
  let level = [nodes];
  while (level.length) {
    const next = [];
    for (const list of level) {
      const dirs = list.filter((n) => n.type === 'dir');
      const extra = dirs.reduce((sum, d) => sum + d.children.length - 1, 0);
      if (!dirs.length || visible + extra > MAX_LEAVES) continue;
      visible += extra;
      for (const d of dirs) {
        open.add(d.path);
        next.push(d.children);
      }
    }
    level = next;
  }
  return open;
}

/** 지금 마인드맵에서 접고 펼친 폴더 (경로 → 접힘) — 다시 지을 때 그대로 두려고 */
function foldsOf(mm) {
  const folds = new Map();
  const walk = (node) => {
    if (node.payload?.dir) folds.set(node.payload.dir, !!node.payload.fold);
    node.children?.forEach(walk);
  };
  if (mm?.state?.data) walk(mm.state.data);
  return folds;
}

/** 폴더 아래의 나무 → markmap 의 {content, children, payload}. folds: 사람이 접고 펼친 것 (거기 없는 폴더는 initialOpen 이 정한다).
 * kind: 개요의 종류 (D233) — 폴더의 수는 그 종류의 것 (작업은 형광펜·할 일의 수, 문서 옆에도) */
function build(tab, name, nodes, folds, kind = 'docs') {
  const open = initialOpen(nodes);
  const weight = weightOf(tab, kind);
  const countIn = (n) => n.children.reduce((sum, c) => sum + (c.type === 'dir' ? countIn(c) : weight(c)), 0);
  const doc = (f) => ({ children: [], payload: {},
    content: html`<span class="mm-doc${tab.changed.has(f.path) ? ' mm-fresh' : ''}" data-doc="${f.path}" title="${f.path}">${clip(labelOf(f))}${f.kind === 'html' || f.kind === 'pdf' ? html` <i class="mm-kind">${f.kind.toUpperCase()}</i>` : ''}</span>${kind === 'work' ? html` <i class="mm-count">${weight(f)}</i>` : ''}`.text });
  const file = (f) => ({ children: [], payload: {}, content: html`<span class="mm-file" data-file="${f.path}" title="${f.path}">${clip(f.name)}</span>`.text });   // 자료·코드 (D233)
  const leaf = (f) => (f.kind || f.doc ? doc(f) : file(f));
  const dir = (n) => {
    const fold = folds.has(n.path) ? folds.get(n.path) : !open.has(n.path);
    const count = countIn(n);
    return { children: n.children.map((c) => (c.type === 'dir' ? dir(c) : leaf(c))), payload: fold ? { dir: n.path, fold: 1 } : { dir: n.path },
      content: html`<span class="mm-dir" data-dir="${n.path}" title="${n.path} — ${countText(kind, count)}">${clip(n.name)}</span> <i class="mm-count">${count}</i>`.text };
  };
  return { content: html`<span class="mm-root">${clip(name)}</span>`.text, payload: {}, children: nodes.map((c) => (c.type === 'dir' ? dir(c) : leaf(c))) };
}

/** 마인드맵을 걷는다 */
function drop(box) {
  live.delete(box);
  const d3 = /** @type {any} */ (window).d3;
  if (box.mm && d3) d3.select(box.mm.svg.node()).interrupt();   // 진행 중인 맞추기 전환을 멈춘다 — 떼어 낸 svg 에서 돌지 않게
  box.mm?.destroy?.();
  box.remove();
}

/** 그림 칸의 높이를 그린 나무에 맞추고, 사람이 확대·옮기지 않았으면 전체가 보이게 맞춘다 (force: '맞추기') */
async function fitBox(box, force = false) {
  const svg = /** @type {SVGSVGElement} */ (box.querySelector('svg.ov-mm-svg'));
  const width = svg?.clientWidth || 0;
  if (!box.mm || !box.isConnected || !width) return;   // 숨은 칸 — 보일 때 ResizeObserver 가 다시
  const { x1, y1, x2, y2 } = box.mm.state.rect;
  const w = x2 - x1;
  const h = y2 - y1;
  if (!(w > 0 && h > 0)) return;
  const scale = Math.min(1, (width * FIT) / w);
  const want = (h * scale) / FIT + 8;   // 이 폭에서 글을 줄이지 않는 높이
  const room = box.closest('.lec-scroll')?.clientHeight || 0;   // 칸에 한눈에 들어오게 — 머리 줄과 위아래 여백을 빼고
  const fits = room > MIN_H + 80 ? room - 80 : MAX_H;
  const tall = want <= fits ? want : Math.max(fits, want * SHRINK);   // 넘치면 칸에 맞춰 줄이되 SHRINK 까지만 — 그보다 크면 개요를 스크롤해 본다
  svg.style.height = `${Math.round(Math.min(MAX_H, Math.max(MIN_H, tall)))}px`;
  box.lastWidth = width;
  if (force) box.touched = false;
  if (!box.touched) await box.mm.fit(1);   // 작은 나무를 키우지 않는다
}

function makeBox(pane, path, kind) {
  const box = /** @type {any} */ (document.createElement('div'));
  box.className = 'ov-mm';
  box.dataset.path = path;
  box.dataset.kind = kind;
  box.tabId = pane.tab.id;
  box.setAttribute('role', 'region');
  box.setAttribute('aria-label', t('마인드맵'));
  const tools = html`<div class="rs-mm-tools"><span class="rs-mm-hint">${t('Ctrl+휠 확대 · 끌어 옮기기 · 동그라미를 누르면 접고 펼침 · 폴더를 누르면 그 폴더의 개요')}</span><span class="tb-spacer"></span>
    <button type="button" class="text-btn" data-mm="fit" title="${t('마인드맵 전체가 보이게')}">${t('맞추기')}</button>
    <button type="button" class="icon-btn small" data-mm="off" title="${t('마인드맵 닫기 — 모든 폴더의 개요에서')}" aria-label="${t('마인드맵 닫기')}"><svg><use href="#i-close"/></svg></button></div>
    <svg class="ov-mm-svg" aria-hidden="true"></svg>`;
  setHtml(box, tools);
  box.addEventListener('click', (e) => {
    const el = /** @type {HTMLElement} */ (e.target);
    const btn = /** @type {HTMLElement | null} */ (el.closest('[data-mm]'));
    if (btn?.dataset.mm === 'fit') fitBox(box, true);
    else if (btn?.dataset.mm === 'off') setFolderMap(false);
    else {
      const doc = /** @type {HTMLElement | null} */ (el.closest('[data-doc]'));
      const file = /** @type {HTMLElement | null} */ (el.closest('[data-file]'));
      const dir = /** @type {HTMLElement | null} */ (el.closest('[data-dir]'));
      if (doc) emit('open', { type: 'doc', path: doc.dataset.doc, ...openHow(e) });   // Ctrl+누르기: 새 문서 탭 (D64)
      else if (file) openFile(box.files?.get(file.dataset.file) || { path: file.dataset.file, name: file.dataset.file }, openHow(e));   // 자료·코드 — 사이드바 목록처럼 (D233)
      else if (dir) {
        S.open.add(dir.dataset.dir);   // 사이드바 트리도 그 폴더를 펼친다 (개요의 폴더 카드와 같게)
        emit('open', { type: 'overview', path: dir.dataset.dir, kind: box.dataset.kind });   // 종류는 그대로 (D233)
      }
    }
  });
  bindMapZoom(box, box.querySelector('svg.ov-mm-svg'), () => { box.touched = true; });   // Ctrl+휠은 마인드맵 확대만 (창 확대로 가지 않게)
  live.add(box);
  return box;
}

/** 칸의 마인드맵에 그 폴더의 나무를 그린다 (같은 나무면 그대로) */
async function draw(pane, box) {
  const tab = pane.tab;
  const path = box.dataset.path;
  const kind = box.dataset.kind || 'docs';
  const nodes = nodesAt(kindTree(tab, kind), path);
  if (!nodes) return;
  const name = path ? path.slice(path.lastIndexOf('/') + 1) : tab.name;
  box.files = pane.ovFiles || null;   // 자료·코드의 노드 — 누르면 연다 (개요가 모아 둔 것)
  const data = build(tab, name, nodes, foldsOf(box.mm), kind);
  const key = JSON.stringify(data);
  if (box.key === key) return;
  box.key = key;
  let Markmap;
  try {
    Markmap = await markmap();
  } catch (e) {
    box.querySelector('.rs-mm-hint').textContent = e.message;
    box.querySelector('.rs-mm-hint').classList.add('rs-mm-bad');
    return;
  }
  if (!box.isConnected || box.key !== key) return;   // 불러오는 사이 칸이 바뀌었다
  if (!box.mm) {
    box.mm = Markmap.create(box.querySelector('svg.ov-mm-svg'), { autoFit: false, duration: 250, zoom: true, pan: false, maxWidth: 260, spacingVertical: 6,
      spacingHorizontal: 48, paddingX: 8, initialExpandLevel: -1, color: () => LINE, fitRatio: FIT });
    const svg = box.querySelector('svg.ov-mm-svg');
    // 확대의 범위는 svg 의 크기 — d3 의 기본은 SVGLength 를 읽어, 맞추기 전환이 시작되는 다음 프레임에 개요가 다른 화면으로 바뀌어
    // svg 가 떨어져 있으면 오류를 던진다 (scen_103b — 개요에서 바로 모아 보기). 떨어져 있어도 던지지 않게
    box.mm.zoom.extent(() => [[0, 0], [svg.clientWidth || 1, svg.clientHeight || 1]]);
    box.mm.zoom.filter((e) => e.type !== 'wheel' && !e.button && !e.ctrlKey);   // 휠만이면 개요를 스크롤, Ctrl+휠은 bindMapZoom, Ctrl+누르기는 새 문서 탭
    box.mm.zoom.on('zoom.lec', (e) => { if (e.sourceEvent) box.touched = true; });   // 사람이 확대하거나 옮겼다 — 그 뒤로는 저절로 맞추지 않는다
    box.mm.handleClick = async (e, d) => {   // 동그라미 — 접고 펼친 뒤 높이를 나무에 맞춘다
      await box.mm.toggleNode(d, e.ctrlKey);
      await fitBox(box);
    };
    let timer = 0;
    new ResizeObserver(() => {   // 칸의 폭이 바뀌면 (사이드바·터미널을 열고 닫음·창 크기·숨었던 칸이 보임) 다시 맞춘다
      clearTimeout(timer);
      timer = setTimeout(() => {
        const width = box.querySelector('svg.ov-mm-svg')?.clientWidth || 0;
        if (box.isConnected && width && width !== box.lastWidth) box.mm.renderData().then(() => fitBox(box));   // 숨어 있을 때 잰 글의 크기는 0 — 다시 잰다
      }, 150);
    }).observe(box);
  }
  await box.mm.setData(data);
  await fitBox(box);
}

/**
 * 개요를 그린 뒤 — 마인드맵 자리에 마인드맵을 놓는다. old: 바꿔 끼우기 전의 마인드맵 (같은 폴더·종류면 그대로 옮겨 놓는다 — 접고 펼친 것·확대한 자리도)
 * @param {Pane} pane
 * @param {string} path
 * @param {Element | null} old
 * @param {string} [kind] 개요의 종류 (D233)
 */
export function placeFolderMap(pane, path, old, kind = 'docs') {
  const slot = pane.view.querySelector('.ov-mm-slot');
  const keep = /** @type {any} */ (old);
  const reuse = slot && keep && keep.dataset.path === path && keep.dataset.kind === kind && keep.tabId === pane.tab.id;
  if (keep && !reuse) drop(keep);
  if (!slot) return;
  const box = reuse ? keep : makeBox(pane, path, kind);
  box.pane = pane;
  slot.replaceWith(box);
  draw(pane, box);
}

/** 켜고 끈다 — 모든 폴더에 (설정 overview_mindmap), 열린 개요는 바로 */
async function setFolderMap(onOff) {
  await saveConfig({ overview_mindmap: onOff });
  for (const tab of S.tabs) for (const pane of tab.panes || []) if (pane.view?.classList.contains('overview')) emit('refresh-auto', pane);
}

/** 트리·제목 표시·바뀐 문서가 바뀌면 보이는 마인드맵을 다시 (같은 나무면 그대로) */
function redrawAll() {
  for (const box of live) if (box.isConnected && box.pane) draw(box.pane, box);
}

export function initFolderMap() {
  on('rendered', () => { for (const box of live) if (!box.isConnected) drop(box); });   // 칸이 다른 화면으로 갔거나 닫혔다
  for (const ev of ['tree', 'titles', 'changed']) on(ev, redrawAll);
  document.addEventListener('click', (e) => {
    const btn = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest?.('.ov-mm-off [data-mm="on"]'));
    if (btn) setFolderMap(true);
  });
}
