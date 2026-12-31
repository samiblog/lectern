// 분석 공간의 틀 (S2): 맨 위 줄(새 작업 파일 · 할 일 메뉴 · 지금 파일의 표본과 상태) · 왼쪽 작업 파일 창 · 가운데 객체 창들 · 아래 출력 기록과 명령 줄.
// 상자(#lec-space)는 코어의 spaces.js 가 준다. 여기는 자리와 크기, 감추고 보이기, 다음 실행에 되살릴 상태를 맡는다.

import { html, setHtml } from '/static/js/html.js';
import { S } from '/static/js/store.js';
import { postJSON } from '/static/js/api.js';
import { debounce } from '/static/js/util.js';
import { aiName } from '/static/js/aitool.js';
import { t } from '/static/js/i18n.js';
import { stateOf } from './engine.js';

let box = null;
export const frame = () => box;
/** 분석 공간의 자리 하나 — '.st-files' 처럼 */
export const part = (/** @type {string} */ sel) => /** @type {any} */ (box?.querySelector(sel));
export const isSplit = () => document.documentElement.classList.contains('space-split');

export function buildFrame(el) {
  box = el;
  setHtml(box, [html`<header class="st-top">
      <button type="button" class="parts-send st-new" data-act="new" title="${t('새 작업 파일 — 빈 파일이나 자료 파일·예제 자료로 (Ctrl+N)')}"><svg aria-hidden="true"><use href="#i-plus"/></svg>${t('새 작업 파일')}</button>
      <span class="st-groups" role="toolbar" aria-label="${t('할 일')}"></span>
      <span class="st-undo"><button type="button" class="icon-btn" data-act="undo" hidden><svg aria-hidden="true"><use href="#i-undo"/></svg></button><button type="button" class="icon-btn" data-act="redo" hidden><svg aria-hidden="true"><use href="#i-redo"/></svg></button></span>
      <span class="st-state" role="status"></span><button type="button" class="st-old" title="${t('추정·풀이 뒤에 식이나 자료가 바뀐 결과 — 누르면 목록과 모두 다시 계산')}" aria-haspopup="menu" hidden></button>
      <span class="tb-spacer"></span>
      <button type="button" class="parts-send" data-act="docs" title="${t('사용설명서의 분석 장(11장)을 따로 창에서 봅니다 — 옆에 두고 따라 해 보세요')}">${t('설명서')}</button>
      <button type="button" class="parts-send" data-act="ai" title="${t('지금 창의 파일과 객체로 일하라는 요청 글을 터미널에 넣습니다 (Enter 는 누르지 않음)')}"><span class="st-ai">${t('{ai} 에게 맡기기', { ai: aiName() })}</span></button>
    </header>`,
  html`<div class="st-body">
      <button type="button" class="st-strip" data-act="files" hidden title="${t('작업 파일 창 펼치기 (Ctrl+B)')}"><span>${t('작업 파일')}</span></button>
      <aside class="st-files" aria-label="${t('작업 파일')}">
        <div class="st-files-head"><b>${t('작업 파일')}</b><span class="tb-spacer"></span><button type="button" class="icon-btn" data-act="files" title="${t('작업 파일 창 접기 (Ctrl+B)')}" aria-label="${t('작업 파일 창 접기')}"><svg aria-hidden="true"><use href="#i-back"/></svg></button></div>
        <div class="side-filter st-filter"><input type="search" placeholder="${t('파일·객체 거르기 (Ctrl+F)')}" aria-label="${t('파일·객체 거르기')}" spellcheck="false" autocomplete="off"></div>
        <p class="st-files-info" role="status"></p>
        <div class="side-list st-list" role="tree" aria-label="${t('작업 파일과 객체')}" aria-multiselectable="true"></div>
        <p class="st-about" aria-hidden="true" hidden></p>
      </aside>
      <div class="st-files-resizer" role="separator" aria-orientation="vertical" title="${t('끌어서 폭 조절 (두 번 누르면 처음 폭)')}"></div>
      <section class="st-main">
        <div class="st-tabrow"><div class="st-tabs" role="tablist" aria-label="${t('객체 창')}"></div><button type="button" class="icon-btn st-tile-btn" title="${t('창 나란히 놓기 — 하나 · 좌우 둘 · 위아래 둘 · 넷 (Ctrl+\\)')}" aria-label="${t('창 나란히 놓기')}" aria-haspopup="menu" hidden><svg aria-hidden="true"><use href="#i-tiles"/></svg></button></div>
        <div class="st-windows"></div>
        <div class="st-out-resizer" role="separator" aria-orientation="horizontal" title="${t('끌어서 높이 조절 (두 번 누르면 처음 높이)')}"></div>
        <div class="st-work" role="group" aria-label="${t('도는 계산')}" hidden></div>
        <section class="st-output" aria-label="${t('출력 기록')}" tabindex="-1"></section>
        <div class="st-dock"></div>
      </section>
    </div>`]);
  resizer(part('.st-files-resizer'), 'x');
  resizer(part('.st-out-resizer'), 'y');
}

/** 작업 파일 창이 보이는지 — 나란히 볼 때는 접어 두고, 펼치면 그 동안만 */
export function filesShown(tab = S.tab) {
  const l = tab ? stateOf(tab).layout : null;
  return isSplit() ? !!l?.filesSplit : !l?.filesOff;
}

export function toggleFiles(want = !filesShown()) {
  if (!S.tab) return;
  const l = stateOf(S.tab).layout;
  if (isSplit()) l.filesSplit = want;
  else l.filesOff = !want;
  applyLayout();
  save();
}

export function toggleOutput(want) {
  if (!S.tab) return;
  const l = stateOf(S.tab).layout;
  l.outputOff = !(want ?? l.outputOff);
  applyLayout();
  save();
}

const FILES_W = 250;
const OUTPUT_H = 150;

/** 지금 탭의 자리와 크기 */
export function applyLayout() {
  if (!box) return;
  const l = S.tab ? stateOf(S.tab).layout : {};
  const files = filesShown();
  part('.st-files').hidden = !files;
  part('.st-files-resizer').hidden = !files;
  part('.st-strip').hidden = files;
  box.style.setProperty('--st-files', `${l.files || FILES_W}px`);
  box.style.setProperty('--st-output', `${l.output || OUTPUT_H}px`);
  box.classList.toggle('st-output-off', !!l.outputOff);
}

function resizer(handle, axis) {
  handle.addEventListener('pointerdown', (e) => {
    if (e.button !== 0 || !S.tab) return;
    e.preventDefault();
    handle.setPointerCapture(e.pointerId);
    const l = stateOf(S.tab).layout;
    const start = axis === 'x' ? part('.st-files').offsetWidth : part('.st-output').offsetHeight;
    const from = axis === 'x' ? e.clientX : e.clientY;
    const max = axis === 'x' ? Math.min(560, box.clientWidth - 360) : part('.st-main').clientHeight - 220;
    const move = (ev) => {
      if (axis === 'x') l.files = Math.round(Math.max(160, Math.min(max, start + ev.clientX - from)));
      else {
        l.output = Math.round(Math.max(60, Math.min(max, start - (ev.clientY - from))));
        l.outputOff = false;
      }
      applyLayout();
    };
    const up = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', up);
      document.documentElement.classList.remove('resizing');
      save();
    };
    document.documentElement.classList.add('resizing');
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', up);
  });
  handle.addEventListener('dblclick', () => {
    if (!S.tab) return;
    stateOf(S.tab).layout[axis === 'x' ? 'files' : 'output'] = null;
    applyLayout();
    save();
  });
}

/** 다음 실행에 되살릴 것 — 설정 파일의 그 프로젝트 칸에 (studio/routes.py 의 clean_state) */
const send = debounce(() => { for (const tab of [...waiting]) { waiting.delete(tab); post(tab); } }, 500);
const waiting = new Set();
function post(tab) {
  const st = stateOf(tab);
  const kept = st.wins.filter((w) => w.kind === 'object' || w.kind === 'grid');
  const wins = st.restored ? kept.map((w) => ({ path: w.path, names: w.names, ...(w.kind === 'grid' ? { grid: true } : {}), ...(w.peek ? { peek: true } : {}) })) : tab.ext?.windows || [];
  const at = kept.indexOf(st.active);
  const l = st.layout;
  const view = st.restored ? st.view.map((/** @type {any} */ w) => kept.indexOf(w)) : tab.ext?.view || [];   // 자리마다의 창 — 비었거나 되살리지 않는 창이면 -1 (S12)
  const state = { space: tab.space || 'doc', split: !!tab.split, windows: wins, active: st.restored ? Math.max(0, at) : tab.ext?.active || 0, open: [...st.open], width: l.width, files: l.files, output: l.output, filesOff: l.filesOff, outputOff: l.outputOff, info: l.info, byName: l.byName, tiles: l.tiles, lastTiles: l.lastTiles, tx: l.tx, ty: l.ty, view,
    folds: [...st.secs].map(([key, open]) => [...key.split('\n'), open]).filter(([path]) => !st.files || st.files.some((f) => f.path === path)) };
  postJSON('/api/studio/state', { p: tab.id, state }).catch(() => {});   // 보기만 하는 편의 — 실패해도 하던 일은 그대로
}
export function save(tab = S.tab) {
  if (!tab) return;
  waiting.add(tab);
  send();
}
