// 슬라이드 도구 (D96): Lectern 슬라이드를 슬라이드로 볼 때 상태줄의 '구조 보기'와 '점검'.
//
// - 구조 보기: 화면에 없는 칸 머리 줄(::: a card)과 지시어·노트 주석 줄을 꼬리표로 보인다. 꼬리표는 줄 단위라서 F2·두 번 누르기로 그 줄을 한 줄 편집한다.
//   꺼 둔 동안 꼬리표는 글도 data-lines 도 없다 — 찾기·줄 단위·편집 동기화에 들지 않게 (slides.js 의 addTags 가 자리만 만든다).
// - 점검: 넘친 칸과 잘못 쓴 칸(slides.js 의 wrap.dataset.issues)을 모은다. 누르면 목록 — 고른 장으로 가거나, 목록을 터미널에 붙여 넣는다 (Enter 없이 — D51).
// - 화면 N% (D240): 1280×720 장을 칸 폭에 맞춰 줄인 비율(slides.js 의 --slide-scale). 60% 아래면 강조 — 슬라이드 위의 크기로 재는 점검에는
//   나오지 않는 '화면이 좁아서 작은 글'이다. 누르면 크게 보는 길 — 문서 폭 가득·사이드바·목차·터미널 감추기·새 창·발표 (그때 쓸모 있는 것만).

import { S, on, emit } from './store.js';
import { $, $$, copyText, toast } from './util.js';
import { showMenu } from './ui.js';
import { followLine, forgetUnits } from './spotlight.js';
import { plainText, toggleTerminal } from './terminal.js';
import { isFullWidth, widenFull } from './docwidth.js';
import { narrowWindow } from './toc.js';
import { moveToWindow } from './doctabs.js';
import { startPresent } from './present.js';
import { solo } from './solo.js';
import { t } from './i18n.js';

let structure = false;   // 구조 보기 — 앱을 켜 둔 동안 창마다 하나

const isDeck = (pane = S.pane) => !!pane?.view?.classList.contains('lec-deck');

/** 칸(pane)의 꼬리표를 구조 보기 상태에 맞춘다 */
function applyStructure(pane) {
  if (!isDeck(pane)) return;
  pane.view.classList.toggle('lec-structure', structure);
  for (const tag of $$('.lec-tag', pane.view)) {
    if (structure) {
      tag.textContent = tag.dataset.tag;
      tag.dataset.lines = `${tag.dataset.tagLine}-${tag.dataset.tagLine}`;
    } else {
      tag.textContent = '';
      delete tag.dataset.lines;
    }
  }
  if (pane === S.pane) forgetUnits();
}

function toggleStructure() {
  structure = !structure;
  applyStructure(S.pane);
  updateButtons();
}

/**
 * 지금 화면의 고칠 것들 [{page, text, line}]. 글에 문서가 쓴 이름이 섞이므로 한 줄로, 제어 문자 없이 (메뉴·붙여 넣기·복사 뒤 Ctrl+V 모두).
 * key 가 'fitted' 면 넘쳐서 글을 줄인 곳 (D188 — 고칠 것은 아니고 알림)
 */
function issuesOf(view, key = 'issues') {
  return $$(':scope > .lec-slide-wrap', view).flatMap((wrap, i) => (wrap.dataset[key]
    ? JSON.parse(wrap.dataset[key]).map((it) => ({ ...it, text: plainText(it.text).replace(/\s+/g, ' '), page: i + 1 }))
    : []));
}

const pagesOf = (items) => new Set(items.map((it) => it.page)).size;

function updateButtons() {
  const deck = isDeck();
  document.documentElement.classList.toggle('lec-deck-shown', deck);   // 인쇄가 스타일의 색을 지키게 (base.css)
  const toggle = $('#lec-st-structure');
  toggle.hidden = !deck;
  toggle.classList.toggle('on', structure);
  toggle.setAttribute('aria-pressed', String(structure));
  const pages = deck ? pagesOf(issuesOf(S.pane.view)) : 0;
  const fitted = deck && !pages ? pagesOf(issuesOf(S.pane.view, 'fitted')) : 0;   // 고칠 것이 없으면 글을 줄인 장 수
  const check = $('#lec-st-check');
  check.hidden = !pages && !fitted;
  check.querySelector('span').textContent = pages ? t('점검 {n}장', { n: pages }) : t('줄인 글 {n}장', { n: fitted });
  check.title = pages ? t('넘치거나 잘못 쓴 곳 — 눌러서 목록 보기') : t('넘쳐서 글을 줄인 곳 — 눌러서 목록 보기');
  updateZoom();
}

// ---- 화면 N% (D240) ----

/** 이 아래면 강조 — 바닥 크기의 표(12pt)가 화면에서 10px 아래가 된다 */
const SMALL_SCALE = 0.6;

const scaleOf = (pane) => parseFloat(pane?.view?.style.getPropertyValue('--slide-scale') || '') || 0;

/** 문서 폭(max-width)이 장을 막고 있는지 — 본문이 그 상한에 닿았고 칸에 남는 폭이 있다 (상한이 여백을 품는지는 box-sizing 을 따른다) */
function cappedByWidth(pane) {
  const st = getComputedStyle(pane.view);
  const cap = parseFloat(st.maxWidth);
  const w = st.boxSizing === 'border-box' ? pane.view.offsetWidth : pane.view.clientWidth - parseFloat(st.paddingLeft) - parseFloat(st.paddingRight);
  return Number.isFinite(cap) && w >= cap - 1 && pane.scroller.clientWidth - pane.view.offsetWidth > 8;
}

function updateZoom() {
  const btn = $('#lec-st-zoom');
  const k = isDeck() ? scaleOf(S.pane) : 0;
  btn.hidden = !k;
  if (!k) return;
  const n = Math.round(k * 100);
  btn.querySelector('span').textContent = t('화면 {n}%', { n });
  btn.classList.toggle('warn', k < SMALL_SCALE);
  btn.title = k < SMALL_SCALE
    ? t('슬라이드를 화면에 {n}% 로 줄여 보입니다 — 작은 글은 읽기 어렵습니다. 눌러서 크게 보는 길을 고릅니다', { n })
    : t('슬라이드를 화면에 {n}% 로 줄여 보입니다 — 눌러서 크게 보는 길을 고릅니다', { n });
}

/** 크게 보는 길 — 지금 쓸모 있는 것만 (넓힐 자리가 없는 문서 폭, 이미 감춘 패널은 빼고) */
function openZoom() {
  const pane = S.pane;
  if (!isDeck(pane)) return;
  const root = document.documentElement;
  /** @type {MenuItem[]} */
  const items = [{ header: t('슬라이드를 화면에 {n}% 로 보입니다', { n: Math.round(scaleOf(pane) * 100) }) }];
  if (!isFullWidth() && cappedByWidth(pane)) {
    items.push({ label: t('문서 폭 가득'), tip: t('툴바의 문서 폭을 가득으로 — 장이 칸 폭만큼 커집니다 (Lectern 문서도 함께)'), action: widenFull });
  }
  if (!root.classList.contains('sidebar-off')) items.push({ label: t('사이드바 숨기기'), hint: 'Ctrl+B', action: () => $('#lec-btn-sidebar').click() });
  if (!root.classList.contains('toc-off') && !narrowWindow.matches) items.push({ label: t('목차 숨기기'), hint: 'Alt+O', action: () => $('#lec-btn-toc').click() });
  if (root.classList.contains('term-on') && !root.classList.contains('term-bottom')) {
    items.push({ label: t('터미널 감추기'), hint: 'Ctrl+`', tip: t('셸은 그대로 돕니다'), action: () => toggleTerminal(false) });
  }
  if (!solo && S.mode !== 'remote') items.push({ label: t('새 창으로 옮기기'), hint: 'Ctrl+Shift+N', tip: t('슬라이드 창에서 크게 봅니다 — 터미널은 이 창에 남습니다'), action: () => moveToWindow(pane) });
  items.push({ label: t('발표'), hint: 'Shift+F5', tip: t('지금 보는 장부터 창 전체에 한 장씩'), action: () => startPresent(pane) });
  const r = $('#lec-st-zoom').getBoundingClientRect();
  showMenu(r.left, r.top, items);
}

/** 터미널에 넣을 한 줄 — 여러 줄이면 터미널이 줄마다 보낸다 */
function issuesText(path, issues) {
  const rows = issues.map((it) => t('{page}장({line}행) {text}', { page: it.page, line: it.line, text: it.text }));
  const ask = t('@{path} 슬라이드 점검 결과입니다. 고쳐 주세요: {rows}', { path, rows: rows.join(' / ') });
  return S.slidesGuide ? `${ask} ${t('(작성 안내: {path})', { path: S.slidesGuide })}` : ask;
}

/** 점검 목록. 글을 줄인 곳은 따로 묶어 보이기만 한다 — 터미널로 보내는 '고쳐 주세요' 에는 넣지 않는다 (바닥 크기 안이라 고칠 것이 아니다) */
function openCheck() {
  const pane = S.pane;
  const issues = issuesOf(pane.view);
  const fitted = issuesOf(pane.view, 'fitted');
  if (!issues.length && !fitted.length) return;
  const go = (it) => ({ label: t('{page}장 — {text}', { page: it.page, text: it.text }), action: () => { emit('jump'); followLine(it.line); } });
  /** @type {MenuItem[]} */
  const items = issues.length ? [{ header: t('넘치거나 잘못 쓴 곳') }, ...issues.map(go)] : [];
  if (fitted.length) {
    if (items.length) items.push('-');
    items.push({ header: t('넘쳐서 글을 줄인 곳') }, ...fitted.map(go));
  }
  if (issues.length) {
    const text = issuesText(pane.current?.path || '', issues);
    items.push('-',
      { label: t('목록을 터미널에 붙여 넣기'), tip: t('터미널에 (Enter 는 누르지 않음)'), action: () => emit('term-paste', text) },
      { label: t('목록 복사'), action: () => copyText(text).then(() => toast(t('복사했습니다'))) });
  }
  const r = $('#lec-st-check').getBoundingClientRect();
  showMenu(r.left, r.top, items);
}

export function initSlideTools() {
  $('#lec-st-structure').addEventListener('click', toggleStructure);
  $('#lec-st-check').addEventListener('click', openCheck);
  $('#lec-st-zoom').addEventListener('click', openZoom);
  on('slide-scale', (view) => {
    if (view === S.pane?.view) updateZoom();
  });
  on('rendered', (pane) => {
    applyStructure(pane);
    if (pane === S.pane) updateButtons();
  });
  on('pane', () => {
    applyStructure(S.pane);   // 탭마다 칸이 달라 꼬리표도 다시 맞춘다
    updateButtons();
  });
  on('deck-shown', updateButtons);
  on('deck-checked', () => {
    forgetUnits();   // 그림이 늦게 불려 칸 안의 자리가 달라졌다
    updateButtons();
  });
}
