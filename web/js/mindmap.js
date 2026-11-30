// 리서치 지도의 마인드맵 (D225): 지도 막대의 '마인드맵' 을 켜면 막대 아래(글 위)에 지도를 마인드맵으로 그린다 — 보기만 한다.
// 나무는 지도의 글에서 바로 짓는다 (researchdata.mapTree — 따로 적는 그림이 아니라 글과 어긋나지 않는다). 그리기는 Markmap(markmap-view, d3 위에서) —
// 처음 켤 때 web/vendor/markmap 에서 불러온다. md 를 읽는 markmap-lib 는 넣지 않았다 (플러그인을 인터넷에서 불러오는 길이 있다).
// - 가운데는 질문, 가지는 절과 목록 항목. 연결(프로젝트 안의 링크)을 누르면 그 문서, 글을 누르면 지도의 그 줄, 동그라미를 누르면 접고 펼친다.
// - 연결 없는 하위 질문·빈 절은 빈 곳의 색. 기록 절은 접어 둔다. Ctrl+휠 확대, 끌어 옮기기 — 휠만 굴리면 문서가 스크롤된다.
//   글이 바뀌거나 칸의 폭이 바뀌면 다시 맞춘다 — 사람이 확대하거나 옮긴 뒤에는 '맞추기' 를 누를 때까지 그대로.
// - 켜고 끈 것은 설정 research_mindmap 에 (모든 지도에). 문서 밖이라 인쇄·편집·줄 번호에 들지 않는다.

import { emit } from './store.js';
import { html, setHtml } from './html.js';
import { t } from './i18n.js';
import { mapTree } from './researchdata.js';

const LIB = '/static/vendor/markmap';
// 가지 색 — 맨 위 가지마다 하나 (밝은·어두운 바탕 모두에서 읽히는 차분한 색)
const BRANCH = ['#4e79a7', '#f28e2b', '#59a14f', '#e15759', '#76b7b2', '#b07aa1', '#9c755f', '#edc948'];

let lib = null;   // Promise<Markmap 클래스>

function script(src) {
  return new Promise((resolve, reject) => {
    const s = document.createElement('script');
    s.src = src;
    s.onload = resolve;
    s.onerror = () => reject(new Error(t('마인드맵 라이브러리를 불러오지 못했습니다. Lectern 을 다시 설치하면 고쳐집니다')));
    document.head.append(s);
  });
}

/** Markmap 을 불러온다 (한 번만 — 실패하면 다음에 다시) */
function markmap() {
  lib ??= (async () => {
    await script(`${LIB}/d3.min.js`);
    await script(`${LIB}/markmap-view.js`);
    const Markmap = /** @type {any} */ (window).markmap?.Markmap;
    if (typeof Markmap?.create !== 'function') throw new Error(t('마인드맵 라이브러리를 불러오지 못했습니다. Lectern 을 다시 설치하면 고쳐집니다'));
    return Markmap;
  })().catch((e) => {
    lib = null;
    throw e;
  });
  return lib;
}

/** 노드 하나의 글 (markmap 이 노드 안에 HTML 로 넣는다 — 값은 html`` 이 이스케이프한다) */
function content(node) {
  const parts = node.parts.map((p) => (p.path
    ? html`<a class="mm-link${p.exists ? '' : ' mm-missing'}" data-path="${p.path}" title="${p.exists ? p.path : t('없는 연결 — {path}', { path: p.path })}">${p.text}</a>`
    : p.text));
  const gap = node.gap === 'unlinked' ? t('연결 없는 하위 질문') : node.gap === 'empty' ? t('비었습니다') : '';
  return html`<span class="mm-${node.kind}${node.gap === 'unlinked' ? ' mm-gap' : node.gap === 'empty' ? ' mm-void' : ''}" data-line="${node.line}"${gap ? html` title="${gap}"` : ''}>${parts}${node.gap === 'empty' ? html` <i class="mm-empty">${t('비었음')}</i>` : ''}</span>`.text;
}

/** mapTree 의 나무 → markmap 의 {content, children, payload} */
const toMarkmap = (node) => ({ content: content(node), children: node.children.map(toMarkmap), payload: node.fold ? { fold: 1 } : {} });

const branchColor = (node) => {
  const path = String(node?.state?.path || '').split('.');
  return path.length < 2 ? '#8a8f98' : BRANCH[(Number(path[1]) - 1 + BRANCH.length) % BRANCH.length];
};

/** 칸의 마인드맵을 걷는다 */
export function removeMindmap(pane) {
  const box = pane?.scroller?.querySelector(':scope > .rs-mm');
  if (!box) return;
  box.mm?.destroy?.();
  box.remove();
  emit('view-moved', pane.view);   // 본문이 올라갔다 — 현재 위치 표시를 다시 잰다
}

/**
 * 칸의 지도 막대 아래에 마인드맵을 그린다 (있으면 나무가 바뀐 것만 다시 — 확대·옮긴 자리는 그대로).
 * on: {link(path), line(n), close()} — 누른 연결·글·닫기
 */
export async function drawMindmap(pane, map, on) {
  const bar = pane?.scroller?.querySelector(':scope > .rs-bar');
  const lines = pane?.source?.path === map.path ? pane.source.lines : null;
  if (!bar || !lines) return;
  const tree = mapTree(map, lines);
  const key = JSON.stringify(tree);
  let box = /** @type {any} */ (pane.scroller.querySelector(':scope > .rs-mm'));
  if (box?.dataset.path === map.path && box.key === key) {
    box.on = on;
    return;
  }
  if (!box) {
    box = document.createElement('div');
    box.className = 'rs-mm';
    box.setAttribute('role', 'region');
    box.setAttribute('aria-label', t('마인드맵'));
    setHtml(box, html`<div class="rs-mm-tools"><span class="rs-mm-hint">${t('Ctrl+휠 확대 · 끌어 옮기기 · 동그라미를 누르면 접고 펼침 · 연결을 누르면 그 문서')}</span><span class="tb-spacer"></span>
      <button type="button" class="text-btn" data-mm="fit" title="${t('마인드맵 전체가 보이게')}">${t('맞추기')}</button>
      <button type="button" class="icon-btn small" data-mm="close" title="${t('마인드맵 닫기')}" aria-label="${t('마인드맵 닫기')}"><svg><use href="#i-close"/></svg></button></div>
      <svg class="rs-mm-svg" aria-hidden="true"></svg>`);
    box.addEventListener('click', (e) => {
      const el = /** @type {HTMLElement} */ (e.target);
      const btn = /** @type {HTMLElement | null} */ (el.closest('[data-mm]'));
      const act = box.on;   // 가장 나중에 그린 지도의 것 — 지도를 다시 읽으면 연결이 바뀐다
      if (btn?.dataset.mm === 'fit') {
        box.touched = false;   // 다시 저절로 맞춘다
        box.mm?.fit();
      }
      else if (btn?.dataset.mm === 'close') act.close();
      else if (el.closest('a.mm-link')) act.link(/** @type {HTMLElement} */ (el.closest('a.mm-link')).dataset.path);
      else if (el.closest('[data-line]')) act.line(Number(/** @type {HTMLElement} */ (el.closest('[data-line]')).dataset.line));
    });
    box.addEventListener('wheel', (e) => { if (e.ctrlKey) e.stopPropagation(); });   // Ctrl+휠은 마인드맵 확대만 — 마인드맵이 받은 뒤에 멈춘다 (창·PDF 확대로 가지 않게)
    bar.after(box);
    emit('view-moved', pane.view);   // 본문이 내려갔다 — 현재 위치 표시를 다시 잰다
  } else if (box.previousElementSibling !== bar) bar.after(box);
  box.on = on;
  box.dataset.path = map.path;
  box.key = key;
  let Markmap;
  try {
    Markmap = await markmap();
  } catch (e) {
    setHtml(box.querySelector('.rs-mm-hint'), html`<span class="rs-mm-bad">${e.message}</span>`);
    return;
  }
  if (!box.isConnected || box.key !== key) return;   // 불러오는 사이 칸이 바뀌었다
  const first = !box.mm;
  box.mm ??= Markmap.create(box.querySelector('svg.rs-mm-svg'), { autoFit: false, duration: 250, zoom: true, pan: false, maxWidth: 280, spacingVertical: 8,
    spacingHorizontal: 64, paddingX: 8, initialExpandLevel: -1, color: branchColor });
  if (first) {
    box.mm.zoom.filter((e) => (e.type === 'wheel' ? e.ctrlKey : !e.button && !e.ctrlKey));   // 휠만이면 문서를 스크롤
    box.mm.zoom.on('zoom.lec', (e) => { if (e.sourceEvent) box.touched = true; });   // 사람이 확대하거나 옮겼다 — 그 뒤로는 저절로 맞추지 않는다
    let timer = 0;
    new ResizeObserver(() => {   // 칸의 폭이 바뀌면 (터미널을 열고 닫음·창 크기) 다시 맞춘다
      clearTimeout(timer);
      timer = setTimeout(() => { if (box.isConnected && !box.touched) box.mm.fit(); }, 150);
    }).observe(box);
  }
  await box.mm.setData(toMarkmap(tree));
  if (first || !box.touched) await box.mm.fit();   // 글이 바뀌면 (Claude 가 지도를 채움) 다시 맞춘다 — 사람이 확대·옮긴 뒤에는 그대로
}
