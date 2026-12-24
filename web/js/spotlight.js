// 현재 위치와 하이라이트 (D74·D75). md 문서와 코드 화면(csv·txt 포함)에서, 줄은 원문 줄이다 (lineunits.js — 한 줄로 쓴 문단·목록 항목·
// 제목·표의 행은 블록 통째, 여러 줄로 나눠 쓴 문단은 줄마다, 코드는 줄마다, 다이어그램·수식은 통째).
//
// - 현재 위치 (D75): 지금 보는 줄 — 본문 왼쪽 여백의 작은 삼각형(.lec-here). 누르면 그 줄, ↑·↓ 로 한 줄씩(화면이 따라감 — 화면보다 큰 줄은
//   그 줄 안을 먼저 스크롤). 휠·스크롤 막대·PageUp·PageDown 으로 화면 밖으로 나가면 화면 안의 가장 가까운 줄로 따라온다.
//   목차·찾기·검색·앵커로 가면 그 줄로 ('reveal'). 칸(문서 탭)마다 원문 줄로 남는다 (pane.here — 다시 그려도 같은 줄, 처음은 화면 맨 위 줄).
//   나중에 책갈피 등으로 넓힌다.
// - 고른 줄 (D75·D108·D139): 선택은 하나다 — 한 줄이면 현재 줄, Shift+↑·↓·Shift+누르기·Shift+끌기로 넓혀 여러 줄이면 고른 줄.
//   편집기의 고르기처럼 처음 줄(anchor)은 두고 끝 줄(focus)을 옮긴다 — 끝 줄이 현재 위치. Shift+↑·↓ 는 끝 줄을 옮겨 넓히거나 줄이고(처음 줄을
//   넘으면 반대쪽으로), 한 줄로 줄면 현재 줄로 돌아간다. ↑·↓ 는 풀고 현재 위치를 옮긴다.
//   한 줄짜리 범위는 둘뿐이다 — 바꾸는 키의 첫 누름이 잡은 현재 줄(armHere — 한 줄은 두 번 눌러야 바뀐다)과 한 줄의 하이라이트.
//   범위는 원문 줄로 남겨 다시 그려도 같은 곳이다 (그 줄이 없어졌거나 다른 문서면 푼다).
// - 줄 하이라이트 (D118·D139): 고른 줄의 라이트다 (dimmed). Ctrl+Enter 로 언제든 켜고 끈다 (D164 — 줄 선택, 전에는 Shift+Enter) — 현재 줄이면 그 한 줄, 고른 줄이면 그 줄들.
//   끄면 고른 줄로(한 줄이면 현재 줄로) 돌아간다 — Ctrl+Enter·Esc·버튼·흐린 곳 누르기. 켜 있어도 고른 줄이다 — 고른 줄의 키가 그대로 듣는다.
//   ↑·↓ 만 다르다 — 풀지 않고 화면만 스크롤한다.
// - 장 하이라이트: 툴바 버튼·Alt+H (줄을 골랐으면 그 줄의 라이트). 장은 문서의 맨 위 수준 절이다. H1 이 하나뿐이면(문서 제목)
//   그 아래 수준(보통 H2) 절, 아니면 H1 절. 첫 장 앞의 제목·머리말도 한 장이다. 장의 범위는 그 장 제목을 눌러 접을 때 숨는 범위와 같다
//   (다음 같은 수준 이상의 제목 앞까지, 각주 제외 — fold.js 와 같은 규칙). ↑·↓·PageUp·PageDown·버튼 옆 ∧∨ 로 앞뒤 장, 흐린 곳을 누르면 그 장,
//   목차·찾기·앵커·전체 검색·바뀐 곳으로 가면 그곳의 장으로 (fold.js 의 unfoldTo 가 보내는 'reveal'). Shift+↑·↓ 를 누르면 그 장의 처음~끝 줄을
//   줄 하이라이트로 바꿔 넓히고 줄인다.
// - 키 (main.js 의 keydown 이 spotKey 로): Shift+→ 하이라이트한 곳을 최근에 초점이 있던 터미널(D194 — 터미널이 하나면 그것)에 '@경로 a~b행' 으로 (Enter 없이 —
//   D51·D69 와 같은 길, 초점은 문서에), Ctrl+Shift+→ 같은 일을 하고 초점도 터미널로 (D79), Shift+← 그 위치 복사, Ctrl+C 원문 복사 (고른 글이 없을 때),
//   F2 현재 줄·한 줄 하이라이트를 한 줄 편집 (D76).
//   상태줄에 하이라이트한 줄 범위 (#lec-st-lit).
// - 우클릭 메뉴(docmenu.js)는 하이라이트한 곳 안이면 그 범위의 선택 상자 — litAt.
// - 그리기: 칸의 스크롤 상자에 덮개(.lec-spot — 하이라이트 위·아래를 덮는 반투명 회색 둘과 왼쪽 강조 막대)와 현재 위치 삼각형을 겹쳐 둔다 (base.css).
//   문서 DOM 은 그대로이고 장의 블록에 lec-lit 만 붙인다. 위치는 블록의 화면 위치로 재므로, 문서의 크기가 바뀌면(그림을 불러옴·접기·칸 폭·
//   글자 크기 — ResizeObserver) 다시 잰다. 덮개는 누르기를 막지 않는다 (pointer-events: none).
//   한 줄 편집 중(lineedit.js, D76)에는 회색을 걷고 막대만 둔다 (.lec-spot.editing — 위아래 글을 읽으며 고치게, ↑·↓ 로 이어 고치는 동안도).
// - html 문서(iframe)는 원문 줄을 몰라 쓰지 않는다. 슬라이드로 보는 Lectern 슬라이드(D59)는 슬라이드 하나가 한 장 (장 하이라이트만).
// - 선택된 탭의 칸(#lec-view)의 화면에 한다. 다른 탭을 고르면 하이라이트는 꺼지고, 현재 위치는 그 칸의 것이 보인다.

import { S, on, emit } from './store.js';
import { html, setHtml } from './html.js';
import { $, toast, copyText, rangeText, lineRef } from './util.js';
import { t } from './i18n.js';
import { aiName } from './aitool.js';
import { collectUnits, indexOfLine, hasLine, unitAt, markOf, baseOf, blockOfLine, isSubtitle } from './lineunits.js';
import { foldHere } from './fold.js';
import { findStep } from './find.js';

let active = false;
let mode = 'chapter';   // 'chapter' — 장 하이라이트, 'range' — 줄 하이라이트
let anchor = 0;         // 줄 하이라이트의 처음 줄·끝 줄 (원문 줄 — 단위의 첫 줄). 끝 줄이 현재 위치
let focus = 0;
let chapters = [];      // [[블록, …], …] — 블록은 #lec-view 의 자식
let current = 0;
let shownPath = null;   // 마지막으로 그린 화면의 문서·코드 경로
let painted = null;     // 마지막으로 칠한 화면 — 다른 탭을 고르면 거기서 지운다
let drag = null;        // Shift+끌기 중 {units, x, y, raf, from} — from: 고른 줄 없이 누른 때의 현재 줄 (끌지 않고 떼면 거기부터 고른다, D139)
let swallowClick = false;   // 끌기를 마친 누르기 (링크·접기로 쓰지 않는다)
let resizer = null;
let observed = null;
let cache = null;       // 줄 단위 {root, key, units}
let gen = 0;            // 다시 그리거나 크기가 바뀌면 늘려 줄 단위를 다시 잰다
let codeSrc = { text: null, lines: [] };
let followRaf = 0;
let revealing = 0;      // 'reveal' 뒤 현재 위치를 그곳으로 옮기기 전 — 그사이의 스크롤로 따라오지 않게
let revealLine = null; // 다음 'reveal' 에서 현재 위치로 삼을 원문 줄 — 여러 줄 블록 안의 자리로 돌아갈 때 (뒤로·앞으로, nav.js)

let pickedText = null;  // 고른 줄의 원문 {a: 첫 줄, lines} — 다시 그린 뒤 그 글을 따라간다 (followPick)
let dimmed = false;     // 고른 줄의 라이트를 켰는지 (D108·D118) — 켜 있어도 고른 줄의 일은 그대로 한다 (D139)
let held = null;        // 현재 줄을 잡은 키(e.code) — 누르고 있어 되풀이되는 그 키는 버린다 (한 번 눌러 바뀌지 않게, D139)
let armNoted = false;   // '한 번 더 누르면 바꿉니다' 를 알렸는지 — 한 번 실행에 처음 한 번만 (D156)

const PAD = 10;   // 하이라이트 띠의 위·아래 여유 (px)
const view = () => $('#lec-view');
/** 선택된 칸에서 한 줄 편집 중인지 — 시작해서 끝낼 때까지, ↑·↓ 로 다음 줄로 넘어가는 사이(lineEditHold)도 */
const lineEditing = () => !!(S.pane?.lineEdit || S.pane?.lineEditHold);
// 'rendered' 때는 S.view 가 아직 앞 화면이므로 화면(DOM)으로 본다. doc.js 가 그린 md 문서에 data-doc-path, codeview.js 가 data-code-path 를 단다
const isMdDoc = () => view().classList.contains('md-body') && !!view().dataset.docPath && !view().querySelector('.doc-missing');
const isCodeView = () => view().classList.contains('code-view') && !!view().dataset.codePath;
const isDeck = () => view().classList.contains('lec-deck');
/** 현재 위치·줄 하이라이트를 쓰는 화면: md 문서(Lectern 슬라이드 뺌)와 코드 화면 */
const linesOn = () => isMdDoc() || isCodeView();
const pathOf = () => (isCodeView() ? view().dataset.codePath : view().dataset.docPath);
const levelOf = (el) => (/^H([1-6])$/.exec(el.tagName) ? Number(el.tagName[1]) : 0);
const lit = () => active && (mode === 'range' ? linesOn() : chapters.length > 0);
const ranged = () => lit() && mode === 'range';
/** 줄 하이라이트 중인지 — ↑·↓ 는 화면만 스크롤하고, 흐린 곳은 누르면 끈다 (D118) */
export const lightOn = () => ranged() && dimmed;
// 누르기로 줄을 고르지 않는 곳 — 코드 화면의 머리줄·csv 의 거르기 칸 등
const NO_PICK = 'input, button, select, textarea, .cv-head, .csv-bar, .csv-filter, .csv-head';
// 본문의 할 일 체크박스는 글처럼 — 누르면 그 줄이 현재 위치, 흐린 곳이면 하이라이트만 끈다 (lineedit.js 의 onTaskClick 이 받기 전에)
const noPick = (el) => !!el.closest(NO_PICK) && !el.matches('.task-list-item-checkbox');

/** 원문 줄 배열 — md 는 doc.js 가 넘긴 원문(docmenu.setDocSource), 코드 화면은 그 글 */
function srcLines() {
  if (isCodeView()) {
    const text = view().codeText ?? '';
    if (codeSrc.text !== text) codeSrc = { text, lines: text.replace(/^﻿/, '').split(/\r\n?|\n/) };
    return codeSrc.lines;
  }
  const src = S.pane?.source;
  return src && src.path === view().dataset.docPath ? src.lines : [];
}

/** 지금 화면의 줄 단위 (lineunits.js). 다시 그리거나 크기가 바뀌기 전까지 재지 않는다 */
function units() {
  const root = view();
  if (!linesOn()) return [];
  const key = `${gen}|${root.offsetWidth}|${root.offsetHeight}`;
  if (cache?.root !== root || cache.key !== key) cache = { root, key, units: collectUnits(root, srcLines()) };
  return cache.units;
}

/** 칸에 보이는 곳 (스크롤 상자 안 좌표). 코드 화면은 위에 붙은 머리줄(csv 는 머리행도) 아래부터 */
function viewport() {
  const root = view();
  const sc = root.parentElement;
  let inset = 0;
  if (isCodeView()) {
    inset = root.querySelector(':scope > .cv-head')?.offsetHeight || 0;
    inset += root.querySelector('.csv-table > thead')?.offsetHeight || 0;
  }
  return { sc, top: sc.scrollTop + inset, bottom: sc.scrollTop + sc.clientHeight };
}

/** 본문 글의 왼쪽 끝 (스크롤 상자 안 x) — 그 왼쪽 여백에 하이라이트 막대와 현재 위치 삼각형 */
function textLeft(root) {
  const sc = root.parentElement;
  return root.getBoundingClientRect().left - sc.getBoundingClientRect().left + parseFloat(getComputedStyle(root).paddingLeft || '0');
}

// ---- 장 -------------------------------------------------------------------------

/** 장을 나누는 제목 수준. 장이 둘 이상 나오지 않으면 0 */
function chapterLevel(blocks) {
  const heads = blocks.filter(levelOf);
  if (!heads.length) return 0;
  const h1 = heads.filter((h) => h.tagName === 'H1');
  if (h1.length === 1) {   // H1 이 하나뿐이면 문서 제목 — 그 아래 절로 나눈다 (fold.js 가 제목을 접지 않는 규칙과 같다)
    const rest = heads.filter((h) => h.tagName !== 'H1').map(levelOf);
    return rest.length ? Math.min(...rest) : 0;
  }
  return Math.min(...heads.map(levelOf));
}

function build() {
  if (isDeck()) {   // Lectern 슬라이드: 슬라이드마다 한 장 (slides.js)
    chapters = [...view().querySelectorAll(':scope > .lec-slide-wrap')].map((el) => [el]);
    if (chapters.length < 2) chapters = [];
    return;
  }
  const blocks = [...view().children].filter((el) => !el.matches('.footnotes-sep, .footnotes'));
  const lv = chapterLevel(blocks);
  chapters = [];
  if (!lv) return;
  let cur = [];
  for (const el of blocks) {
    const h = levelOf(el);
    // 메타데이터 표(frontmatter)만 있는 앞부분은 장으로 떼지 않고 다음(제목) 장에 붙인다
    if (h && h <= lv && cur.length && !cur.every((b) => b.matches('.front-matter'))) {
      chapters.push(cur);
      cur = [];
    }
    cur.push(el);
  }
  if (cur.length) chapters.push(cur);
  if (chapters.length < 2) chapters = [];
}

/** 지금 장의 블록에 든 첫·끝 줄 단위의 차례 [lo, hi] (없으면 null) */
function chapterIndexes(us) {
  const blocks = new Set(chapters[current] || []);
  let lo = -1;
  let hi = -1;
  us.forEach((u, i) => {
    let top = u.el;
    while (top && top.parentElement !== view()) top = top.parentElement;
    if (!blocks.has(top)) return;
    if (lo < 0) lo = i;
    hi = i;
  });
  return lo < 0 ? null : [lo, hi];
}

/** 지금 장의 원문 줄 처음~끝 (접힌 것도) */
function chapterLines() {
  let a = Infinity;
  let b = -Infinity;
  for (const el of chapters[current] || []) {
    for (const x of [el, ...el.querySelectorAll('[data-lines]')]) {
      const m = /^(\d+)-(\d+)$/.exec(x.dataset?.lines || '');
      if (!m) continue;
      a = Math.min(a, +m[1]);
      b = Math.max(b, +m[2]);
    }
  }
  return a <= b ? [a, b] : null;
}

/** 지금 화면 위쪽에 보이는 장 */
function chapterAtTop() {
  const top = $('#lec-content').getBoundingClientRect().top;
  let found = 0;
  chapters.forEach((blocks, i) => {
    const first = blocks.find((el) => el.getClientRects().length) || blocks[0];
    if (first.getBoundingClientRect().top <= top + 80) found = i;
  });
  return found;
}

function chapterOf(el) {
  let top = el;
  while (top && top.parentElement !== view()) top = top.parentElement;
  return top ? chapters.findIndex((blocks) => blocks.includes(top)) : -1;
}

/** 현재 위치(작은 화살표)가 든 장 — 현재 위치가 없거나 어느 장에도 들지 않으면 화면 위쪽의 장 */
function chapterHere() {
  const here = S.pane?.here;
  const el = here?.path === pathOf() ? blockOfLine(view(), here.line) : null;
  const i = el ? chapterOf(el) : -1;
  return i >= 0 ? i : chapterAtTop();
}

/** 장 하이라이트를 그 장으로. 현재 위치가 그 장 밖이면 그 장의 첫 줄로 */
function select(i, { scroll = false } = {}) {
  if (!chapters[i]) return;
  active = true;
  mode = 'chapter';
  current = i;
  paint();
  if (scroll) {
    const first = chapters[i].find((el) => el.getClientRects().length) || chapters[i][0];
    const content = $('#lec-content');
    content.scrollTop += first.getBoundingClientRect().top - content.getBoundingClientRect().top - 18;
  }
  if (!linesOn()) return;
  const us = units();
  const ix = chapterIndexes(us);
  const h = hereIndex(us);
  if (ix && (h < ix[0] || h > ix[1])) setHere(us[ix[0]].a);
}

// ---- 현재 위치 --------------------------------------------------------------------

/** 화면 맨 위·맨 아래에 보이는 줄 단위의 차례 */
function edgeIndex(us, atTop) {
  const { top, bottom } = viewport();
  if (atTop) {
    let i = us.findIndex((u) => u.top >= top - 1);
    if (i < 0 || us[i].top >= bottom) i = us.findIndex((u) => u.bottom > top + 2);
    return Math.max(0, i);
  }
  let i = us.findLastIndex((u) => u.bottom <= bottom + 1);
  if (i < 0 || us[i].bottom <= top) i = us.findLastIndex((u) => u.top < bottom - 2);
  return Math.max(0, i);
}

/** 현재 위치의 줄 단위 차례 — 이 칸에서 처음이거나 다른 문서면 화면 맨 위에 보이는 줄로 */
function hereIndex(us = units()) {
  const pane = S.pane;
  if (!pane || !us.length) return -1;
  const path = pathOf();
  if (pane.here?.path !== path) pane.here = { path, line: us[edgeIndex(us, true)].a };
  return indexOfLine(us, pane.here.line);
}

/**
 * 현재 위치를 원문 줄 line 으로. scroll: 그 줄이 보이게 (위·아래에 조금 여유를 두고).
 * follow: 스크롤을 따라온 것 — 사용자가 둔 자리(here.set)는 그대로 둔다. Shift+누르기는 그 자리부터 고른다 (D139 — 누르고, 스크롤하고, Shift+누르기)
 */
function setHere(line, { scroll = false, follow = false } = {}) {
  if (!S.pane || !linesOn()) return;
  const was = S.pane.here?.path === pathOf() ? S.pane.here : null;
  S.pane.here = { path: pathOf(), line, set: follow ? was?.set ?? was?.line ?? line : line };
  emit('here', { pane: S.pane, line });   // 마인드맵 보기(docmap.js, D262)가 그 줄의 가지를 표시한다
  if (scroll) {
    const us = units();
    const i = indexOfLine(us, line);
    if (i >= 0) showUnit(us[i]);
  }
  drawHere();
}

function showUnit(u) {
  const vp = viewport();
  const margin = Math.min(48, (vp.bottom - vp.top) * 0.15);
  if (u.top < vp.top + margin) vp.sc.scrollTop -= vp.top + margin - u.top;
  else if (u.bottom > vp.bottom - margin) vp.sc.scrollTop += Math.max(0, Math.min(u.bottom - (vp.bottom - margin), u.top - (vp.top + margin)));
}

let herePainted = null;

/** 상태줄의 현재 줄 (D119) — 고른 줄·하이라이트·칸은 #lec-st-lit 이 줄을 보여 준다 */
function showHereLine() {
  const el = $('#lec-st-here');
  const us = linesOn() && !lit() && !lineEditing() ? units() : [];
  const i = us.length ? hereIndex(us) : -1;
  el.hidden = i < 0;
  if (i >= 0) el.textContent = t('현재 줄 {where}', { where: rangeText([us[i].a, us[i].b]) });   // 묶은 문구 — 영어에서 'line' 이 겹치지 않게
}

function drawHere() {
  drawMark();
  showHereLine();
}

/** 현재 위치 삼각형을 그 줄의 첫 화면 줄 왼쪽에 (선택된 칸에만) */
function drawMark() {
  const root = view();
  if (herePainted && herePainted !== root) herePainted.parentElement?.querySelector(':scope > .lec-here')?.remove();
  herePainted = root;
  const sc = root.parentElement;
  if (!sc?.classList.contains('lec-scroll')) return;
  let mark = sc.querySelector(':scope > .lec-here');
  const us = units();
  const i = hereIndex(us);
  if (i < 0) {
    mark?.remove();
    return;
  }
  if (!mark) {
    mark = document.createElement('div');
    mark.className = 'lec-here';
    mark.setAttribute('aria-hidden', 'true');
    sc.append(mark);
  }
  // 아직 파일에 없는 새 줄을 쓰는 동안은 그 줄에 (D106 — 줄 단위가 아니다). 스크롤로 다시 그려도 그대로
  const fresh = S.pane?.lineEdit?.fresh ? S.pane.lineEdit.el : null;
  mark.style.setProperty('--here-y', `${Math.round(fresh ? freshY(fresh, baseOf(root)) : markOf(us[i], baseOf(root)))}px`);
  const cell = us[i].el.closest?.('.lec-cell');
  const left = cell ? cell.getBoundingClientRect().left - sc.getBoundingClientRect().left : textLeft(root);
  mark.style.setProperty('--here-x', `${Math.round(Math.max(1, left - 12))}px`);
}

/** 새 줄의 첫 화면 줄 가운데 (스크롤 상자 안 좌표) */
function freshY(el, base) {
  const r = el.getBoundingClientRect();
  const line = parseFloat(getComputedStyle(el).lineHeight) || r.height;
  return r.top - base + Math.min(r.height, line) / 2;
}

/** 새 줄을 열었을 때 화살표를 그리로 (lineedit.js, D106) */
export const hereAtNew = () => drawHere();

/** ↑·↓: 현재 위치를 한 줄 옮기고 그 줄이 보이게. 화면보다 큰 줄은 그쪽의 남은 곳을 먼저 스크롤해 보인다. 마지막 줄의 ↓ 는 새 줄을 연다 (D106) */
function moveHere(step, repeat = false) {
  const us = units();
  if (!us.length && step > 0) {   // 빈 문서
    emit('line-end', { arrow: true });
    return true;
  }
  const i = hereIndex(us);
  if (i < 0) return false;
  const vp = viewport();
  const u = us[i];
  const room = vp.bottom - vp.top;
  if (u.bottom - u.top > room * 0.6) {
    if (step > 0 && u.bottom > vp.bottom + 1 && u.top < vp.bottom) {
      vp.sc.scrollTop += Math.min(u.bottom - vp.bottom + 24, room * 0.4);
      return true;
    }
    if (step < 0 && u.top < vp.top - 1 && u.bottom > vp.top) {
      vp.sc.scrollTop -= Math.min(vp.top - u.top + 24, room * 0.4);
      return true;
    }
  }
  const j = Math.max(0, Math.min(us.length - 1, i + step));
  if (j === i) vp.sc.scrollTop += step * 40;   // 첫 줄·마지막 줄: 문서의 위·아래 여백까지
  setHere(us[j].a, { scroll: true });
  // ↓ 는 옮기기만 — 마지막 줄에서 멈추고 줄을 더하는 키를 알린다 (D158 — 문서 중간과 끝이 같은 키. D106 의 '끝을 지나친 ↓ 는 새 줄' 을 바꿈)
  if (j === i && step > 0 && !repeat && isMdDoc()) toast(t('마지막 줄입니다 — 아래에 새 줄은 Shift+Enter'));
  return true;
}

/** 현재 줄을 한 줄 옮긴다 — 한 줄 편집이 끝난 뒤 넘어가는 사이에 누른 ↑·↓ 가 남았을 때 (lineedit.js, D128). 끝에서 새 줄은 열지 않는다 */
export const stepHere = (dir) => moveHere(dir, true);

/** 칸의 Enter 뒤 (lineedit.js, D168): 현재 줄만 다음 줄로 — 그 줄을 열지는 않는다. 마지막 줄이면 그대로. 그 줄이 보이게 */
export function nextHere() {
  if (!linesOn()) return false;
  const us = units();
  const i = hereIndex(us);
  if (i < 0 || i >= us.length - 1) return false;
  setHere(us[i + 1].a, { scroll: true });
  return true;
}

/** 고른 줄의 한 글자 키 (D128 — Lectern 모바일과 같게): 자판 자리(e.code)로 읽어 한글 입력 상태에서도 듣는다. 누르고 있는 키는 듣지 않는다 */
const KIND_CODES = {
  Digit0: 'para', Numpad0: 'para', KeyP: 'para', KeyH: 'heading', KeyL: 'bullet', Minus: 'bullet', NumpadSubtract: 'bullet',
  KeyN: 'number', KeyT: 'task', KeyQ: 'quote', KeyC: 'box', KeyB: 'bold',
  KeyI: 'italic', KeyS: 'strike', KeyM: 'mark', KeyF: 'color',   // 줄 전체의 서식 (D141 — 형광펜·글자색은 거듭 누르면 다음 색)
};

/** 고른 줄을 바꾸는 한 글자 키면 그 종류 ('h1'~'h6'·'para'·'heading'·'bullet'·'number'·'task'·'quote'·'box'·'bold'·'italic'·'strike'·'mark'·'color'), 아니면 null */
export function kindKey(e) {
  if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey || e.repeat || !isMdDoc()) return null;
  const level = /^(?:Digit|Numpad)([1-6])$/.exec(e.code)?.[1];
  return level ? `h${level}` : KIND_CODES[e.code] ?? null;
}

/** 스크롤해서 현재 위치가 화면 밖으로 나가면 화면 안의 가장 가까운 줄로 (줄 하이라이트 중에는 끝 줄이 현재 위치라 그대로) */
function followScroll() {
  followRaf = 0;
  if (!linesOn() || drag || revealing || ranged()) return;
  const us = units();
  const i = hereIndex(us);
  if (i < 0) return;
  const { top, bottom } = viewport();
  const u = us[i];
  if (u.bottom > top + 2 && u.top < bottom - 2) return;
  setHere(us[edgeIndex(us, u.bottom <= top + 2)].a, { follow: true });
}

// ---- 줄 하이라이트 ------------------------------------------------------------------

/** 줄 하이라이트의 단위 차례 [lo, hi] */
function litIndexes(us) {
  const i = indexOfLine(us, anchor);
  const j = indexOfLine(us, focus);
  return i < 0 || j < 0 ? null : [Math.min(i, j), Math.max(i, j)];
}

function startRange(line) {
  active = true;
  mode = 'range';
  anchor = line;
  focus = line;
}

/**
 * 현재 줄을 바꿀 줄로 잡는다 (D139) — 바꾸는 키의 첫 누름(spotKey), vi 의 V. 한 줄은 두 번 눌러야 바뀐다 — 읽다가 누른 키로 파일이 바뀌지 않게.
 * 잡은 줄은 한 줄짜리 고른 줄이다 — 이어 누르는 키가 바로 듣고, ↑·↓·Esc·바깥 누르기로 풀린다
 */
export function armHere() {
  if (!linesOn() || ranged()) return false;
  const us = units();
  const i = hereIndex(us);
  if (i < 0) return false;
  dimmed = false;
  startRange(us[i].a);
  paint();
  return true;
}

/** F2: 현재 줄을 한 줄 편집 (D76) — 칸이 열리면 잡은 줄·하이라이트는 풀린다 (D119). 여러 줄을 골랐으면 열지 않고 알린다 (D139) */
export function editHere() {
  if (!linesOn()) return false;
  if (manyBlocks()) return true;
  emit('need-text');   // 마인드맵만 보고 있으면 글도 보이게 (docmap.js)
  const us = units();
  if (!us.length) {   // 빈 문서 — 처음 줄을 연다 (D106)
    emit('line-end');
    return true;
  }
  const i = hereIndex(us);
  if (i < 0) return false;
  emit('line-edit', us[i]);
  return true;
}

/** 고른 줄의 라이트를 켜고 끈다 (D118) — 꺼도 고른 줄은 그대로다. 한 줄이면 현재 줄로 돌아간다 (D139) */
function setLight(on) {
  if (!on && litOneLine()) {
    clearSpot();
    return;
  }
  dimmed = on;
  paint();
}

/** Ctrl+Enter (D139·D164 — 줄 선택): 하이라이트를 켜고 끈다 — 현재 줄이면 그 한 줄을, 고른 줄이면 그 줄들을. 장 하이라이트는 끈다 */
function dimHere() {
  if (spotlightOn()) return stopSpotlight();
  if (!ranged() && !armHere()) return false;
  setLight(!dimmed);
  return true;
}

/** 칸의 Ctrl+Enter (lineedit.js, D164): 칸을 닫은 뒤 현재 줄을 선택한다 — 이미 켜져 있으면 그대로 */
export function lightHere() {
  if (!linesOn() || lightOn()) return false;
  return dimHere();
}

/** Shift+↑·↓: 끝 줄을 옮겨 넓히거나 줄인다 (처음 줄은 그대로). 하이라이트가 없으면 현재 줄부터, 장 하이라이트면 그 장의 처음~끝 줄부터 */
const extend = (step) => extendTo((us, f) => f + step);

/** 끝 줄을 to(단위들, 지금 끝 줄의 차례) 가 돌려준 차례로 — Shift+↑·↓·Home·End·PageUp·PageDown, Ctrl+Shift+↑·↓ (D158) */
function extendTo(to) {
  const us = units();
  if (!us.length) return false;
  if (!ranged()) {
    const ch = spotlightOn() ? chapterIndexes(us) : null;
    dimmed = false;
    if (ch) {
      active = true;
      mode = 'range';
      anchor = us[ch[0]].a;
      focus = us[ch[1]].a;
    } else {
      const i = hereIndex(us);
      if (i < 0) return false;
      startRange(us[i].a);
    }
  }
  const j = Math.max(0, Math.min(us.length - 1, to(us, indexOfLine(us, focus))));
  focus = us[j].a;
  if (focus === anchor && !dimmed) {   // 한 줄로 줄면 현재 줄이다 — 한 줄짜리 고른 줄은 두지 않는다 (D139)
    clearSpot();
    setHere(focus, { scroll: true });
    return true;
  }
  paint();
  setHere(focus, { scroll: true });
  return true;
}

// ---- 읽는 화면의 기본 키 (D158) -----------------------------------------------------

const isHead = (u) => /^H[1-6]$/.test(u?.el?.tagName ?? '');

/** 현재 줄을 단위 차례 j 로 (음수는 끝에서) — 화면이 따라간다. jump: 뒤로 기록을 남긴다 (Home·End) */
function jumpTo(j, { jump = false } = {}) {
  const us = units();
  if (!us.length) return false;
  if (ranged()) clearSpot();
  if (jump) emit('jump');
  setHere(us[Math.max(0, Math.min(us.length - 1, j < 0 ? us.length + j : j))].a, { scroll: true });
  return true;
}

/** f 의 앞(-1)·뒤(+1) 제목 — 없으면 처음·끝 (Ctrl+↑·↓ — 절 단위로 훑기) */
function headFrom(us, f, dir) {
  for (let k = f + dir; k >= 0 && k < us.length; k += dir) if (isHead(us[k])) return k;
  return dir > 0 ? us.length - 1 : 0;
}

/** Ctrl+Shift+↓: f 뒤의 다음 제목 바로 앞 (지금 절의 끝) — 이미 그 자리면 그다음 절의 끝. Ctrl+Shift+↑: 앞 제목 */
function sectionFrom(us, f, dir) {
  if (dir < 0) return headFrom(us, f, -1);
  for (let k = f + 2; k < us.length; k++) if (isHead(us[k])) return k - 1;
  return us.length - 1;
}

/** Shift+PageUp·PageDown: f 에서 한 화면 위·아래의 단위 */
function pageFrom(us, f, dir) {
  const vp = viewport();
  const y = us[f].top + dir * Math.max(40, vp.bottom - vp.top - 48);
  if (dir > 0) {
    const j = us.findIndex((u) => u.top >= y);
    return j < 0 ? us.length - 1 : Math.max(j, f + 1);
  }
  const j = us.findLastIndex((u) => u.top <= y);
  return j < 0 ? 0 : Math.min(j, f - 1);
}

/** PageUp·PageDown·Space (D158): 한 화면 옮기되 현재 줄은 화면에서 같은 높이에 — 더 갈 곳이 없으면 첫 줄·끝 줄로 */
function pageHere(dir) {
  const us = units();
  if (!us.length) return false;
  const i = hereIndex(us);
  if (i < 0) return false;
  if (ranged()) clearSpot();
  const vp = viewport();
  const room = vp.bottom - vp.top;
  const y = Math.max(0, Math.min(room - 1, us[i].top - vp.top));   // 현재 줄의 화면 속 높이 (화면 밖이면 가장자리)
  const before = vp.sc.scrollTop;
  vp.sc.scrollTop = before + dir * Math.max(40, room - 48);
  const moved = Math.abs(vp.sc.scrollTop - before) > 1;
  let j;
  if (!moved) j = dir > 0 ? us.length - 1 : 0;
  else {
    const at = viewport().top + y;
    j = us.findIndex((u) => u.bottom > at);
    if (j < 0) j = us.length - 1;
  }
  setHere(us[j].a, { scroll: !moved });
  return true;
}

/** Ctrl+A (D158): 문서의 모든 줄을 고른다 — 화면은 그대로. 고른 뒤 Ctrl+C 원문 복사, Shift+→ 보내기가 그대로 듣는다 */
function pickAll() {
  const us = units();
  if (!us.length) return false;
  getSelection()?.removeAllRanges();
  dimmed = false;
  active = true;
  mode = 'range';
  anchor = us[0].a;
  focus = us.at(-1).a;
  paint();
  setHere(focus);
  return true;
}

/** 단위 u 의 글을 담은 Range — 여러 줄 문단의 한 줄이면 그 줄만 */
function rangeOfUnit(u) {
  if (u.range) return u.range;
  const r = document.createRange();
  r.selectNodeContents(u.el);
  return r;
}

/** 단위 u 안의 링크들 */
const linksIn = (u) => [...(u.el.querySelectorAll?.('a[href]') ?? [])].filter((a) => a.offsetParent && rangeOfUnit(u).intersectsNode(a));

/**
 * 현재 줄의 열기 (D158 의 Enter → D166 부터 Alt+Enter — openHere 가 부른다): 현재 줄이 제목이면 그 절을 접고 펴고, 링크가 있는 줄이면 그 링크를 연다
 * (여럿이면 고르는 메뉴). Enter 는 이제 한 줄 편집이다 (D166 — 사용자 결정)
 */
function enterHere(e) {
  if (!linesOn() || ranged() || e.target?.closest?.('a[href], button, summary, input')) return false;   // 이 줄에서 연다 — 초점이 있는 링크·단추는 openHere 가
  const us = units();
  const i = hereIndex(us);
  if (i < 0) return false;
  const u = us[i];
  if (isHead(u) && u.el.classList.contains('lec-fold')) {
    foldHere(!u.el.classList.contains('lec-folded'));
    return true;
  }
  const links = linksIn(u);
  if (!links.length) return false;
  if (links.length === 1) {
    links[0].click();
    return true;
  }
  const r = rangeOfUnit(u).getBoundingClientRect();
  import('./ui.js').then(({ showMenu }) => showMenu(r.left, r.bottom + 4, links.map((a) => ({ label: a.textContent.trim() || a.getAttribute('href'), action: () => a.click() }))));
  return true;
}

/**
 * Alt+Enter (D166 — D158 의 Enter 를 옮김): 초점이 문서 안의 링크·단추에 있으면 그것을 누르고, 아니면 현재 줄에서 — 제목이면 절 접기·펴기,
 * 링크가 하나면 그 링크, 여럿이면 고르는 메뉴. 다뤘으면 true
 */
function openHere(e) {
  const el = e.target?.closest?.('a[href], button, summary');
  if (el && view()?.contains(el)) {
    el.click();
    return true;
  }
  return enterHere(e);
}

/**
 * Tab·Shift+Tab (D158·D167 — 현재 줄 하나일 때. 여러 줄을 골랐으면 레벨 — D152): 현재 줄 안이나 그 뒤(앞)의 다음(앞) 링크로 초점을 옮기고 그 줄을 현재 줄로.
 * 마지막 링크 다음은 첫 링크로 (거꾸로도) — 초점이 문서 밖(터미널·사이드바)으로 나가지 않는다 (D167 — 사용자 요청. 문서 밖은 F6).
 * 링크가 없으면 false — main.js 의 trapTab 이 칸 안의 단추(코드 화면 머리줄 등)를 돈다. 다뤘으면 true
 */
function tabLink(dir) {
  if (!linesOn()) return false;
  const links = [...view().querySelectorAll('a[href]')].filter((a) => a.offsetParent && !a.closest('.lec-unfold'));
  if (!links.length) return false;   // 링크가 없다 — 칸 안의 단추를 돈다 (main.js 의 trapTab — 그래도 문서 밖으로는 나가지 않는다, D167)
  const us = units();
  const act = document.activeElement;
  let j = -1;
  if (links.includes(act)) j = links.indexOf(act) + dir;
  else {
    const i = hereIndex(us);
    if (i >= 0) {
      const r = rangeOfUnit(us[i]);
      j = dir > 0 ? links.findIndex((a) => r.comparePoint(a, 0) >= 0) : links.findLastIndex((a) => r.comparePoint(a, 0) <= 0);
    }
  }
  if (j < 0 || j >= links.length) j = dir > 0 ? 0 : links.length - 1;   // 끝에서는 반대쪽 끝으로 — 문서 밖으로 나가지 않는다 (D167)
  const a = links[j];
  a.focus({ preventScroll: true });
  const k = us.findIndex((u) => rangeOfUnit(u).intersectsNode(a));
  if (k >= 0) setHere(us[k].a, { scroll: true });
  else a.scrollIntoView({ block: 'nearest' });
  return true;
}

/** F3·Shift+F3 (D158): 마지막에 찾은 말의 다음·앞 곳 — 찾기 막대가 닫혀 있어도 */
function findKey(dir) {
  if (!findStep(dir)) toast(t('찾은 말이 없습니다 — Ctrl+F 로 찾습니다'));
  return true;
}

/** 하이라이트한 곳의 원문 줄 [a, b] — 줄 하이라이트는 고른 줄 그대로 (코드의 빈 줄도), 장은 끝의 빈 줄을 뺀다 */
function litLines() {
  if (!lit()) return null;
  if (mode === 'range') {
    const us = units();
    const ix = litIndexes(us);
    if (!ix) return null;
    const all = us.slice(ix[0], ix[1] + 1);
    const part = all.length > 1 ? all.filter((u) => !isSubtitle(u.el)) : all;   // 부제의 줄은 맨 앞 설정에 있다 — 함께 고르면 그 사이의 설정까지 들지 않게 (D266)
    return [part.reduce((m, u) => Math.min(m, u.a), Infinity), part.reduce((m, u) => Math.max(m, u.b), -Infinity)];
  }
  const r = chapterLines();
  if (!r) return null;
  const src = srcLines();
  let [a, b] = r;
  if (src.length) b = Math.min(b, src.length);
  while (b > a && !src[b - 1]?.trim()) b -= 1;
  return [a, b];
}

/** 하이라이트한 곳 {path, range, ref(@경로 a~b행), text(원문), code(코드 화면인지), chapter(장 하이라이트인지)} — 없으면 null */
function litInfo() {
  const range = litLines();
  if (!range) return null;
  const path = pathOf();
  return {
    path, range, ref: lineRef(path, range, isCodeView() ? view().dataset.sheet || '' : ''), text: srcLines().slice(range[0] - 1, range[1]).join('\n'), code: isCodeView(), chapter: mode === 'chapter',
  };
}

const noLit = () => toast(t('고른 줄이 없습니다 — Shift+↑·↓ 로 줄을 고릅니다'));

/** 메뉴 'Claude 로 보내기': 최근에 초점이 있던 터미널에 '@경로 a~b행 ' (Enter 없이, terminal.js 의 pasteToTerminal — Shift+→ 와 같다, D194), 초점도 터미널로 */
export function sendLit() {
  const info = litInfo();
  if (!info) noLit();
  else emit('term-paste', `${info.ref} `);
}

/**
 * Shift+→: 하이라이트한 곳(없으면 현재 줄)의 위치를 최근에 초점이 있던 터미널에 넣고 초점도 그 터미널로 (D97·D194).
 * stay (Ctrl+Shift+→): 초점은 문서에 둔다 — 여러 곳을 이어서 넣게 (D79).
 * n: 받을 터미널의 번호 (0 부터 — Shift+숫자·Ctrl+Shift+숫자, D137)
 */
function sendHere(stay = false, n = null) {
  const info = litInfo();
  const us = info ? [] : units();
  const i = info ? -1 : hereIndex(us);
  if (!info && i < 0) return false;
  const ref = info ? info.ref : lineRef(pathOf(), [us[i].a, us[i].b], isCodeView() ? view().dataset.sheet || '' : '');
  emit(stay ? 'term-paste-stay' : 'term-paste', n == null ? `${ref} ` : { text: `${ref} `, n });
  return true;
}

/** Shift+1~5 의 터미널 번호 (0 부터) — 자판 위쪽 숫자 줄의 자리로 읽는다 (한글 입력 상태에서도. 숫자 패드는 Shift 를 누르면 다른 키가 된다) */
const termDigit = (e) => (/^Digit[1-5]$/.test(e.code) ? Number(e.code.at(-1)) - 1 : null);

/** 현재 줄의 원문 줄 번호 — 없으면 0 (docmenu.js 의 담기, D197) */
export function hereLine() {
  const us = units();
  const i = hereIndex(us);
  return i < 0 ? 0 : us[i].a;
}

/** 현재 줄의 정보 — 파일을 바꾸지 않는 키는 고른 줄이 없으면 현재 줄에 한다 (D108) */
function hereInfo() {
  const us = units();
  const i = hereIndex(us);
  if (i < 0) return null;
  const range = [us[i].a, us[i].b];
  return { path: pathOf(), range, ref: lineRef(pathOf(), range, isCodeView() ? view().dataset.sheet || '' : ''), text: srcLines().slice(range[0] - 1, range[1]).join('\n') };
}

/** Shift+← · 메뉴 'Claude용 위치 복사' */
export async function copyLitRef() {
  const info = litInfo() ?? hereInfo();
  if (!info) noLit();
  else toast(await copyText(info.ref) ? t('복사했습니다: {what}', { what: info.ref }) : t('복사하지 못했습니다'));
}

/** Ctrl+C(고른 글이 없을 때) · 메뉴 '원문 복사' */
export async function copyLitSource() {
  const info = litInfo() ?? hereInfo();
  if (!info) noLit();
  else toast(await copyText(info.text) ? t('복사했습니다: {what}', { what: `${info.path} ${rangeText(info.range)}` }) : t('복사하지 못했습니다'));
}

// ---- 그리기 ------------------------------------------------------------------

/**
 * 하이라이트한 곳의 세로 범위 {top, bottom, padTop, padBottom} (스크롤 상자 안 좌표, 여유 없이). pad: 덮개를 띄울 여유 —
 * 줄 하이라이트는 이웃 줄과의 틈의 반까지(코드·표의 행처럼 붙은 줄이면 1px — 이웃 줄을 가리지 않게)
 */
function litBox() {
  if (mode === 'range') {
    const us = units();
    const ix = litIndexes(us);
    if (!ix) return null;
    const part = us.slice(ix[0], ix[1] + 1);
    const top = part.reduce((m, u) => Math.min(m, u.top), Infinity);
    const bottom = part.reduce((m, u) => Math.max(m, u.bottom), -Infinity);
    const gap = (d) => Math.max(1, Math.min(PAD, d / 2));
    return {
      top, bottom, padTop: ix[0] > 0 ? gap(top - us[ix[0] - 1].bottom) : PAD, padBottom: ix[1] < us.length - 1 ? gap(us[ix[1] + 1].top - bottom) : PAD,
    };
  }
  const shown = (chapters[current] || []).filter((el) => el.getClientRects().length);
  if (!shown.length) return null;
  const base = baseOf(view());
  return {
    top: shown[0].getBoundingClientRect().top - base, bottom: Math.max(...shown.map((el) => el.getBoundingClientRect().bottom)) - base, padTop: PAD, padBottom: PAD,
  };
}

/** 화면 좌표 y 가 하이라이트한 곳 안인지. target: 누른 요소 — 슬라이드의 칸은 나란해서 같은 높이의 다른 칸은 밖이다 */
function insideLit(y, target = null) {
  const r = lit() && painted === view() ? litBox() : null;
  if (!r) return false;
  const base = baseOf(view());
  if (y < r.top + base - r.padTop || y > r.bottom + base + r.padBottom) return false;
  const cell = target?.closest?.('.lec-cell');
  const own = cell && ranged() ? blockOfLine(view(), litLines()[0])?.closest?.('.lec-cell') : null;
  return !own || cell === own;
}

/** 지금 고른 줄의 원문을 적어 둔다 */
function notePick() {
  const r = ranged() ? litLines() : null;
  pickedText = r ? { a: r[0], lines: srcLines().slice(r[0] - 1, r[1]) } : null;
}

/**
 * 다시 그린 뒤: 고른 글이 다른 줄로 밀렸으면 따라간다 (D119 — 번호만 남기면 Claude 가 위에 줄을 더한 뒤 Delete 가 다른 줄을 지운다).
 * 같은 글이 여럿이면 가장 가까운 곳. 고른 글이 없어졌으면 false — 푼다. 고른 줄을 고치는 일은 저장한 뒤 setLitSpan 으로 다시 고른다
 */
function followPick() {
  const was = pickedText;
  if (!was?.lines.length) return true;
  const src = srcLines();
  const same = (at) => was.lines.every((s, i) => src[at + i] === s);
  const from = was.a - 1;
  if (same(from)) return true;
  let best = -1;
  for (let at = 0; at + was.lines.length <= src.length; at++) {
    if (same(at) && (best < 0 || Math.abs(at - from) < Math.abs(best - from))) best = at;
  }
  if (best < 0) return false;
  anchor += best - from;
  focus += best - from;
  return true;
}

/** 칸의 스크롤 상자에 겹친 덮개 (make: 없으면 만든다) */
function overlay(root, make) {
  const sc = root?.parentElement;
  if (!sc?.classList.contains('lec-scroll')) return null;
  let box = sc.querySelector(':scope > .lec-spot');
  if (!box && make) {
    box = document.createElement('div');
    box.className = 'lec-spot';
    box.setAttribute('aria-hidden', 'true');
    setHtml(box, html`<div class="spot-band"></div><div class="spot-shade spot-above"></div><div class="spot-shade spot-below"></div><div class="spot-bar"></div>`);
    sc.append(box);
  }
  return box;
}

/** 덮개를 하이라이트한 곳에 맞춘다: 그 위·아래(문서 끝까지)를 덮고, 본문 왼쪽 여백에 막대 */
function place() {
  const root = painted;
  const box = overlay(root, false);
  if (!box) return;
  const r = lit() && root === view() ? litBox() : null;
  box.hidden = !r;
  if (!r) return;
  box.classList.toggle('editing', lineEditing());
  box.classList.toggle('pick', ranged() && !dimmed);   // 고른 줄: 흐리지 않고 그 줄들에만 옅은 띠 (D108)
  const top = Math.max(0, r.top - r.padTop);
  const bottom = r.bottom + r.padBottom;
  const end = Math.max(bottom, root.offsetTop + root.offsetHeight);
  box.style.setProperty('--spot-top', `${Math.round(top)}px`);
  box.style.setProperty('--spot-bottom', `${Math.round(bottom)}px`);
  box.style.setProperty('--spot-end', `${Math.round(end)}px`);
  box.style.setProperty('--spot-bar', `${Math.round(Math.max(4, textLeft(root) - 22))}px`);
}

function paint() {
  const root = view();
  if (painted && painted !== root) {
    painted.classList.remove('lec-spotlight');
    for (const el of painted.querySelectorAll(':scope > .lec-lit')) el.classList.remove('lec-lit');
    overlay(painted, false)?.remove();
  }
  painted = root;
  const on = lit();
  root.classList.toggle('lec-spotlight', on);
  for (const el of root.querySelectorAll(':scope > .lec-lit')) el.classList.remove('lec-lit');
  if (on && mode === 'chapter' && chapters[current]) for (const el of chapters[current]) el.classList.add('lec-lit');
  if (on) overlay(root, true);
  place();
  drawHere();
  notePick();
  resizer ||= new ResizeObserver(() => {
    gen += 1;
    requestAnimationFrame(() => {
      place();
      drawHere();
    });
  });
  if (observed !== root) {
    resizer.disconnect();
    resizer.observe(root);
    observed = root;
  }
  updateButton();
  updateStatus();
}

function updateButton() {
  const btn = $('#lec-btn-spot');
  const hasChapters = isMdDoc() && chapters.length > 0;
  const usable = hasChapters || linesOn();
  btn.classList.toggle('on', lit() && (mode === 'chapter' || dimmed));
  btn.disabled = !usable && !lit();
  const keys = t('Shift+↑·↓·Shift+누르기·끌기: 줄 고르기 — Ctrl+Enter 하이라이트, Shift+→ {ai} 로 보내기', { ai: aiName() });
  if (ranged()) btn.title = `${dimmed ? t('하이라이트 끄기') : t('고른 줄 하이라이트')} (Ctrl+Enter)\n${keys}`;
  else if (lit()) btn.title = `${t('하이라이트 끄기')} (Esc)\n${keys}`;
  else if (hasChapters && isDeck()) btn.title = `${t('장 하이라이트 켜기')} — ${t('켜면 ↑·↓·PageUp·PageDown 으로 앞뒤 장 (Esc 로 끄기)')}\n${keys}`;
  else if (hasChapters) btn.title = `${t('절 하이라이트 켜기')} — ${t('켜면 ↑·↓·PageUp·PageDown 으로 앞뒤 절 (Esc 로 끄기)')}\n${keys}`;
  else if (usable) btn.title = `${t('현재 줄 하이라이트')} (Ctrl+Enter)\n${keys}`;
  else btn.title = t('하이라이트: Lectern 문서와 코드 화면에서 쓸 수 있습니다');
  // 옆의 ∧∨: 장 하이라이트 중에만, 첫 장·마지막 장에서는 그쪽으로 못 간다
  const chapterOn = spotlightOn();
  $('#lec-spot-prev').disabled = !chapterOn || current <= 0;
  $('#lec-spot-next').disabled = !chapterOn || current >= chapters.length - 1;
  const deck = isMdDoc() && isDeck();   // 슬라이드는 장, Lectern 문서는 절 (D248)
  $('#lec-spot-prev').title = deck ? t('앞 장 하이라이트 (↑)') : t('앞 절 하이라이트 (↑)');
  $('#lec-spot-next').title = deck ? t('다음 장 하이라이트 (↓)') : t('다음 절 하이라이트 (↓)');
  $('#lec-spot-prev').setAttribute('aria-label', deck ? t('앞 장 하이라이트') : t('앞 절 하이라이트'));
  $('#lec-spot-next').setAttribute('aria-label', deck ? t('다음 장 하이라이트') : t('다음 절 하이라이트'));
}

/** 상태줄: 하이라이트한 줄 범위 (한 줄 편집 중이면 그 줄과 키 — lineedit.js, D76) */
function updateStatus() {
  showHereLine();
  const el = $('#lec-st-lit');
  const edit = S.pane?.lineEdit;
  if (edit && painted === view()) {
    el.hidden = false;
    el.textContent = `${t('한 줄 편집')} ${rangeText([edit.line, edit.line])}`;
    el.title = t('Enter 저장하고 다음 줄로 · Esc 그만두기 · ↑·↓ 저장하고 위·아래 줄을 이어서');
    return;
  }
  const r = lit() && painted === view() ? litLines() : null;
  el.hidden = !r;
  if (!r) return;
  const pick = ranged() && !dimmed;
  const one = pick && litOneLine();   // 바꾸는 키의 첫 누름이 잡은 현재 줄 (D139)
  if (one) el.textContent = t('현재 줄 {where} · 바꾸기', { where: rangeText(r) });
  else el.textContent = pick ? t('고른 줄 {where} · {n}줄', { where: rangeText(r), n: r[1] - r[0] + 1 }) : t('하이라이트 {where} · {n}줄', { where: rangeText(r), n: r[1] - r[0] + 1 });
  if (one) el.title = t('Delete 지우기 · Alt+↑·↓ 옮기기 · Tab 레벨 · Shift+↑·↓ 여러 줄 고르기 · Esc 그만두기');
  else if (pick) el.title = t('Delete 지우기 · Alt+↑·↓ 옮기기 · Tab 레벨 · Shift+→ {ai} 로 보내기 · Shift+← 위치 복사 · Ctrl+C 원문 복사 · Ctrl+Enter 하이라이트 · Esc 풀기', { ai: aiName() });
  else if (ranged()) el.title = t('Ctrl+Enter·Esc 하이라이트 끄기 — 켠 동안에도 고른 줄의 키가 듣습니다');
  else el.title = t('Shift+→ {ai} 로 보내기 · Shift+← 위치 복사 · Ctrl+C 원문 복사 · Esc 해제', { ai: aiName() });
}

// ---- 밖에서 부르는 것 ------------------------------------------------------------

/** 장 하이라이트 중인지 (↑·↓·PageUp·PageDown 이 앞뒤 장) */
export const spotlightOn = () => active && mode === 'chapter' && chapters.length > 0;

// 한 줄 편집(lineedit.js, D76)이 쓰는 것: 지금 화면의 줄 단위·원문 줄, 그 줄을 하이라이트, 상태줄 다시 쓰기
export const currentUnits = () => units();
/** 줄 단위가 달라졌다 — 다시 그리지 않고 화면의 요소를 바꿨을 때 (구조 보기, slidetools.js) */
export function forgetUnits() {
  cache = null;
}
export const sourceLines = () => srcLines();
/** 고른 줄의 원문 줄 [a, b] (lineedit.js 의 줄 지우기·옮기기) — 잡은 현재 줄, 하이라이트를 켠 줄도 (D139). 고른 줄이 아니면 null */
export const litSpan = () => (ranged() ? litLines() : null);
/** 고른 여러 줄에 부제가 들었는지 (D266 — litSpan 에는 들지 않는다) */
export function litSubtitle() {
  const us = ranged() ? units() : [];
  const ix = us.length ? litIndexes(us) : null;
  return !!ix && ix[0] !== ix[1] && us.slice(ix[0], ix[1] + 1).some((u) => isSubtitle(u.el));
}
/** 옮긴 줄들로 줄 하이라이트를 옮긴다 (lineedit.js) */
export function setLitSpan(a, b) {
  active = true;   // 저장 뒤 다시 그릴 때 글이 달라 풀렸어도 그 줄을 다시 고른다
  mode = 'range';
  anchor = a;
  focus = b;
  paint();
  setHere(b, { scroll: true });
}
/**
 * 읽는 화면에서 끌어 여러 줄에 걸쳐 고른 글을 고른 줄로 (wordpick.js, D189) — 이어서 처리할 Delete·Ctrl+X·Alt+↑·↓ 가 그 줄들에 한 번에 듣게.
 * i·j: 줄 단위의 차례 (currentUnits). 한 단위뿐이면 하지 않는다 — 한 줄은 두 번 눌러 바꾼다 (D139). 하이라이트를 켠 동안은 그 줄들이 먼저다
 */
export function pickUnits(i, j) {
  const us = units();
  if (!linesOn() || lightOn() || i === j || !us[i] || !us[j]) return false;
  active = true;
  mode = 'range';
  dimmed = false;
  anchor = us[Math.min(i, j)].a;
  focus = us[Math.max(i, j)].a;
  paint();
  setHere(focus);
  return true;
}
/** 한 줄 편집을 시작·끝낼 때 (lineedit.js): 덮개의 회색과 상태줄을 맞춘다 */
export function showLineEdit() {
  place();
  updateStatus();
}

/** 한 줄 편집이 옮겨 간 원문 줄 line 을 현재 위치로 (보이게) — 줄 하이라이트 중이면 하이라이트도 그 줄로. F2·두 번 누르기로 연 편집은 하이라이트를 만들지 않는다 */
export function followLine(line) {
  if (!linesOn()) return;
  if (ranged()) {
    startRange(line);
    paint();
  }
  setHere(line, { scroll: true });
}

/** 다음 'reveal' 의 현재 위치를 블록의 첫 줄이 아니라 원문 줄 line 으로 (뒤로·앞으로 — nav.js 의 showPlace) */
export const revealAt = (line) => { revealLine = line; };

/** 두 번 누른 곳(e)의 줄 단위 (lineedit.js) — 본문의 글이 아니거나 줄을 고르지 않는 곳이면 null */
export function unitAtPoint(e) {
  const root = view();
  if (!root?.contains(e.target) || e.target === root || !linesOn() || noPick(e.target)) return null;
  const us = units();
  const i = unitAt(us, e.clientY - baseOf(root), { x: e.clientX, y: e.clientY });
  return i < 0 ? null : us[i];
}

/** ↑·↓·PageUp·PageDown·∧∨: 앞(-1)·뒤(+1) 장으로 가서 그 장의 처음을 화면 위에 둔다 */
export function moveSpotlight(step) {
  if (!spotlightOn()) return false;
  select(Math.max(0, Math.min(chapters.length - 1, current + step)), { scroll: true });
  return true;
}

/** 고른 줄이 한 줄뿐인지 — 잡은 현재 줄이나 한 줄의 하이라이트 (D139). 우클릭 메뉴의 '여기서 편집' (F2 와 같다) */
export function litOneLine() {
  if (!ranged()) return false;
  const ix = litIndexes(units());
  return !!ix && ix[0] === ix[1];
}

/** 여러 줄을 골랐는지 (D139) — 쓰기와 넣기는 현재 줄(한 줄)에서만 한다 */
export function pickedMany() {
  if (!ranged()) return false;
  const ix = litIndexes(units());
  return !!ix && ix[0] !== ix[1];
}

/** 여러 줄을 골랐으면 알리고 true — 쓰기(F2)·넣기(Shift+Enter·/·그림)는 풀고 나서 (D139) */
export function manyBlocks() {
  if (!pickedMany()) return false;
  toast(t('여러 줄을 고른 동안에는 쓰거나 넣지 않습니다 — Esc 로 풀고 누르세요'));
  return true;
}

/** 현재 줄의 '/'·Ctrl+Shift+/ (D139): 그 줄 아래에 넣기 창을 연다 (lineedit.js 의 'line-put'). md 문서에서만 — 받았으면 true */
export function putKey() {
  if (!isMdDoc()) return false;
  if (!manyBlocks()) emit('line-put');
  return true;
}

/** 현재 줄·고른 줄의 '.' (D155): 바꾸기 창을 연다 (lineedit.js 의 'line-change-win'). md 문서에서만 — 받았으면 true */
export function changeWinKey() {
  if (!isMdDoc() || (!linesOn() && !lit())) return false;
  emit('line-change-win');
  return true;
}

/** 현재 줄을 잡은 키를 누르고 있어 되풀이되는지 (main.js — 줄을 바꾸는 처리기들 앞에서). 한 번 길게 눌러 바뀌지 않게 (D139) */
export function armHeld(e) {
  if (e.repeat) return held === e.code;
  held = null;
  return false;
}

/** Alt+H: 툴바 버튼과 같다 — 버튼을 쓸 수 있을 때만 (D91) */
export function spotButton() {
  if ($('#lec-btn-spot').disabled) return false;
  pressSpot();
  return true;
}

/** Shift+F10: 현재 줄의 화면 위치 {x, y} — 없으면 null */
export function herePoint() {
  const us = linesOn() ? units() : [];
  const i = hereIndex(us);
  if (i < 0) return null;
  const root = view();
  const box = us[i].el.closest?.('.lec-slide') && us[i].el.getBoundingClientRect();   // 슬라이드의 칸은 왼쪽 여백에서 멀다 — 그 줄 위를 눌러야 장 메뉴가 나온다
  if (box) return { x: box.left + Math.min(12, box.width / 2), y: box.top + Math.min(8, box.height / 2) };
  return { x: root.getBoundingClientRect().left + 40, y: baseOf(root) + us[i].top + 8 };
}

/** 고른 줄도 하이라이트도 모두 푼다 */
function clearSpot() {
  active = false;
  mode = 'chapter';
  dimmed = false;
  paint();
}

/** 툴바 버튼·Alt+H: 줄을 골랐으면 그 줄의 라이트를, 아니면 장 하이라이트를 켜고 끈다. 장이 없으면 Ctrl+Enter 와 같다 (D118) */
function pressSpot() {
  if (ranged()) setLight(!dimmed);
  else if (spotlightOn()) clearSpot();
  else if (isMdDoc() && chapters.length) select(chapterHere());
  else dimHere();
}

export function stopSpotlight() {
  if (!lit()) return false;
  clearSpot();
  return true;
}

/** 칸을 열 때 (lineedit.js): 쓰기를 시작하면 고르기는 끝난다 (D119) — 잡은 줄·한 줄의 하이라이트도. 장 하이라이트는 그대로 */
export function releasePick() {
  if (ranged()) clearSpot();
}

/** Esc: 하이라이트는 끄고 고른 줄로 돌아가고, 그 밖에는 푼다 (D118). 다룬 것이 있으면 true */
export function escSpotlight() {
  if (!ranged() || !dimmed) return stopSpotlight();
  setLight(false);
  return true;
}

/** 우클릭 메뉴의 푸는 항목 — 지금 상태의 이름으로 */
export function releaseItem() {
  if (ranged() && dimmed) return { label: t('하이라이트 끄기'), hint: 'Esc', action: () => setLight(false) };
  return { label: !ranged() ? t('하이라이트 해제') : litOneLine() ? t('바꾸기 그만두기') : t('고른 줄 풀기'), hint: 'Esc', action: clearSpot };
}

/**
 * 우클릭한 세로 위치(화면 좌표 y)가 하이라이트한 곳 안이면 그곳 {path, range, ref, text, code, chapter} (litInfo).
 * 우클릭 메뉴(docmenu.js)가 그 범위의 선택 상자를 띄운다
 */
export function litAt(y, target = null) {
  return linesOn() || isMdDoc() ? (insideLit(y, target) ? litInfo() : null) : null;
}

/** 본문 우클릭 메뉴(docmenu.js)의 항목: 우클릭한 곳의 장 하이라이트 / 하이라이트 해제. 쓸 수 없는 화면이면 빈 목록 */
export function spotlightItems(target) {
  if (!isMdDoc() && !isCodeView()) return [];
  const items = [];
  if (chapters.length) {
    const i = chapterOf(target);
    if (!spotlightOn() || (i >= 0 && i !== current)) {
      // Lectern 문서는 절, 슬라이드는 장 (D248 — 0.129 까지는 둘 다 '장 하이라이트'. 같은 메뉴의 다른 항목은 '이 절 …' 이다)
      const deck = isDeck();
      items.push({
        label: deck ? (i >= 0 ? t('이 장 하이라이트') : t('장 하이라이트')) : i >= 0 ? t('이 절 하이라이트') : t('절 하이라이트'),
        hint: 'Alt+H',
        tip: deck ? t('나머지는 흐리게 — ↑·↓·PageUp·PageDown 으로 앞뒤 장') : t('나머지는 흐리게 — ↑·↓·PageUp·PageDown 으로 앞뒤 절'),
        action: () => select(i >= 0 ? i : chapterHere()),
      });
    }
  }
  if (lit()) items.push(releaseItem());
  return items;
}

// ---- 키 ------------------------------------------------------------------------

// 하이라이트 키를 받는 곳: 문서 칸(본문·스크롤 상자)과 툴바·목차·상태줄의 버튼 (사이드바 목록·메뉴·대화상자는 자기 ↑·↓ 가 있다)
const KEY_PLACES = '#lec-panes, #lec-toolbar, #lec-toc, #lec-status';
const NOT_KEYS = 'input, textarea, select, [contenteditable]:not([contenteditable="false"]), #lec-doctabs, .sp-head, .lec-editor, .lec-docmap, #lec-findbar';
const OVERLAYS = '.overlay:not([hidden]), #lec-put:not([hidden]), #lec-menu:not([hidden]), #lec-help:not([hidden]), #lec-gather:not([hidden]), #lec-present:not([hidden])';

function keyPlace(el) {
  if (document.querySelector(OVERLAYS)) return false;
  if (!el?.closest || el === document.body || el === document.documentElement) return true;   // 초점이 문서 전체에 (document·body)
  return !!el.closest(KEY_PLACES) && !el.closest(NOT_KEYS);
}

/** 팝업·메뉴·사용설명서 같은 것이 문서 화면을 덮고 있는지 (main.js 의 F6) */
export const overlayOpen = () => !!document.querySelector(OVERLAYS);

/** 하이라이트 키를 받을 곳인지 — 문서 칸·툴바·목차·상태줄 (main.js 의 Ctrl+Z 되돌리기도 — lineedit.js) */
export const docKeyTarget = (e) => !e.defaultPrevented && keyPlace(e.target);

/** 서식의 한 글자 키 — 고른 상태(낱말·줄)에서만 듣는다. 현재 줄에서는 잡지도 않는다 (D142 — 사용자 결정) */
const FORMAT_KINDS = new Set(['bold', 'italic', 'strike', 'mark', 'color']);

/** 파일을 바꾸는 키인지 — 현재 줄에서는 처음 누르면 그 줄을 잡기만 하고, 한 번 더 눌러야 바꾼다 (D108·D119·D139) */
function changeKey(e) {
  const k = e.key;
  const kind = kindKey(e);
  if (kind) return !FORMAT_KINDS.has(kind) && S.config?.vi_keys !== true;   // vi 키를 켰으면 h·l 같은 글자는 vi 습관이다 — 알리지 않는다
  if (e.altKey) {
    if (e.ctrlKey) return !isCodeView() && /^Digit[0-6]$/.test(e.code);
    if (e.shiftKey) return !isCodeView() && (k === 'ArrowLeft' || k === 'ArrowRight');
    return k === 'ArrowUp' || k === 'ArrowDown';
  }
  if (e.ctrlKey) return !e.shiftKey && e.code === 'KeyX' && !getSelection()?.toString();
  return k === 'Delete' && !e.shiftKey;
}

/**
 * 문서·코드 화면의 현재 위치·하이라이트 키 (main.js 의 keydown 이 부른다). 다뤘으면 true — 부른 쪽이 기본 동작(스크롤 등)을 막는다.
 * ↑·↓ 현재 위치 (장 하이라이트 중에는 앞뒤 장 — PageUp·PageDown 도), Ctrl+Enter 하이라이트 켜고 끄기, Shift+Enter 아래에 새 줄, F2 한 줄 편집, / 아래에 넣기 창,
 * Shift+↑·↓ 넓히기·줄이기, Shift+→ Claude 로 보내기, Shift+← 위치 복사, Ctrl+C 원문 복사 (고른 글이 없을 때)
 */
export function spotKey(e) {
  if (e.defaultPrevented || e.metaKey || e.isComposing || !keyPlace(e.target)) return false;
  if (e.key === 'F3' && !e.ctrlKey && !e.altKey) return findKey(e.shiftKey ? -1 : 1);   // 다음·앞 찾은 곳 (D158)
  if (!lit() && linesOn() && changeKey(e)) {   // 한 줄은 두 번 — 처음은 그 줄을 잡기만 한다 (D139)
    if (!e.repeat && armHere()) {
      held = e.code;
      if (!armNoted) toast(t('한 번 더 누르면 이 줄을 바꿉니다 — Esc 로 그만둡니다'));   // 알림은 한 번 실행에 처음 한 번만 — 상태줄에 늘 보인다 (D156)
      armNoted = true;
    }
    return true;
  }
  if (e.altKey && !e.ctrlKey && !e.shiftKey && e.key === 'Enter') return openHere(e);   // 제목 접기·펴기, 그 줄의 링크 열기, 초점이 있는 링크·단추 (D166 — 전에는 Enter)
  if (e.altKey) return false;
  const k = e.key;
  if (e.ctrlKey) {
    const reading = linesOn() && !lightOn() && !S.pane?.lineEditHold;
    if ((k === 'Home' || k === 'End') && reading) {   // 처음·끝 (D158) — Shift 를 더하면 거기까지 고르기
      return e.shiftKey ? extendTo((us) => (k === 'Home' ? 0 : us.length - 1)) : jumpTo(k === 'Home' ? 0 : -1, { jump: true });
    }
    if ((k === 'ArrowUp' || k === 'ArrowDown') && reading) {   // 앞·뒤 제목 (D158) — Shift 를 더하면 지금 절의 처음·끝까지 고르기
      const dir = k === 'ArrowUp' ? -1 : 1;
      if (e.shiftKey) return extendTo((us, f) => sectionFrom(us, f, dir));
      const us = units();
      const i = hereIndex(us);
      return i >= 0 && jumpTo(headFrom(us, i, dir));
    }
    if (!e.shiftKey && (e.code === 'KeyA' || k.toLowerCase() === 'a') && linesOn()) return pickAll();   // 문서의 모든 줄 (D158)
    if (e.shiftKey && e.code === 'Semicolon' && isMdDoc()) {   // 특수 문자 — 현재 줄의 칸을 열고 그 끝에 (lineedit.js 의 'line-chars', D165)
      if (!manyBlocks()) emit('line-chars');
      return true;
    }
    if (k === 'Enter' && !e.shiftKey && (linesOn() || lit())) return dimHere();   // 줄 선택 — 하이라이트 켜고 끄기, 현재 줄이든 고른 줄이든 (D164 — 전에는 Shift+Enter)
    if (k === 'Enter' && e.shiftKey && linesOn()) {   // 현재 줄의 위에 새 줄 (D117). 여러 줄을 골랐으면 넣지 않는다 (D139)
      if (!manyBlocks()) emit('line-add', { below: false });
      return true;
    }
    if (e.shiftKey && k === 'ArrowRight') return sendHere(true);
    if (e.shiftKey && termDigit(e) != null) return e.repeat || sendHere(true, termDigit(e));   // Ctrl+Shift+숫자 (D137)
    if (view().classList.contains('lec-deck')) {   // 슬라이드 (D96): 구성 요소의 글자 크기, 장 더하기(뒤·앞 — D247)·복제
      if (e.shiftKey && (e.code === 'Period' || e.code === 'Comma')) {
        emit('slide-text-size', { dir: e.code === 'Period' ? 1 : -1 });
        return true;
      }
      if (!e.shiftKey && (e.code === 'KeyM' || e.code === 'KeyD')) {
        emit('slide-op', { op: e.code === 'KeyM' ? 'add' : 'copy' });
        return true;
      }
      if (e.shiftKey && e.code === 'KeyM') {   // 이 장 앞에 새 장 (D247)
        emit('slide-op', { op: 'add-before' });
        return true;
      }
    }
    if (!e.shiftKey && (e.code === 'KeyX' || k.toLowerCase() === 'x') && ranged() && !getSelection()?.toString()) {   // 잘라내기 (lineedit.js, D83)
      emit('line-delete', { cut: true });
      return true;
    }
    if (e.shiftKey || (e.code !== 'KeyC' && k.toLowerCase() !== 'c') || (!lit() && !linesOn()) || getSelection()?.toString()) return false;
    copyLitSource();
    return true;
  }
  if (e.shiftKey) {
    if (!linesOn() && !lit()) return false;
    if (k === 'Enter') {   // 현재 줄 아래에 새 줄 — 칸 안의 Shift+Enter 와 같은 키 (D164 — 전에는 Ctrl+Enter. 글을 쓸 때 파일에 들어간다, D117)
      if (!linesOn()) return false;
      if (!manyBlocks()) emit('line-add', { below: true });
      return true;
    }
    if (linesOn() && !lightOn() && (k === 'Home' || k === 'End')) return extendTo((us) => (k === 'Home' ? 0 : us.length - 1));   // 처음·끝까지 고르기 (D158)
    if (linesOn() && !lightOn() && (k === 'PageUp' || k === 'PageDown')) return extendTo((us, f) => pageFrom(us, f, k === 'PageUp' ? -1 : 1));   // 한 화면만큼 (D158)
    if (k === ' ' && linesOn() && !lightOn() && !e.target?.closest?.('a[href], button, summary')) return pageHere(-1);   // Shift+Space — 한 화면 위 (D158)
    if (k === 'Tab' && !ranged()) return tabLink(-1);   // 앞 링크 (D158 — 여러 줄을 골랐으면 litKey 의 레벨)
    if (k === 'ArrowUp' || k === 'ArrowDown') return extend(k === 'ArrowUp' ? -1 : 1);
    if (k === 'ArrowRight') return sendHere();
    if (termDigit(e) != null) return e.repeat || sendHere(false, termDigit(e));   // Shift+숫자: 그 번호의 터미널로 (D137)
    if (k === 'ArrowLeft') copyLitRef();
    else return false;
    return true;
  }
  if (k === 'F2') return editHere();
  if (k === 'Enter') return editHere();   // 현재 줄을 한 줄 편집 — F2 와 같다 (D166 — 사용자 결정: 편집이 먼저. 제목 접기·링크 열기는 Alt+Enter)
  if (k === 'Tab' && !ranged()) return tabLink(1);   // 다음 링크 (D158)
  if ((k === 'Home' || k === 'End') && linesOn() && !lightOn() && !S.pane?.lineEditHold) return jumpTo(k === 'Home' ? 0 : -1, { jump: true });   // 첫 줄·끝 줄 (D158)
  if (k === ' ' && linesOn() && !lightOn() && !e.target?.closest?.('a[href], button, summary')) return pageHere(1);   // Space — 한 화면 아래 (D158)
  if (k === '/') return putKey();   // 현재 줄 아래에 넣기 창 (D139 — vi 키를 켰으면 / 는 찾기라 여기 오지 않는다)
  if (k === '.') return changeWinKey();   // 현재 줄·고른 줄의 바꾸기 창 (D155)
  if (k === 'Delete' && ranged()) {   // 줄 지우기 (lineedit.js, D83)
    emit('line-delete', {});
    return true;
  }
  if (k !== 'ArrowUp' && k !== 'ArrowDown' && k !== 'PageUp' && k !== 'PageDown') return false;
  if (lightOn()) return false;   // 줄 하이라이트는 ↑·↓ 로 풀리지 않는다 — 브라우저가 화면만 스크롤한다 (D118)
  const step = k === 'ArrowUp' || k === 'PageUp' ? -1 : 1;
  if (S.pane?.lineEditHold && !k.startsWith('Page')) {   // 한 줄 편집이 다음 줄로 넘어가는 사이 — 그 편집에 잇는다 (lineedit.js, D128)
    emit('line-step', { dir: step });
    return true;
  }
  if (spotlightOn()) return moveSpotlight(step);
  if (!linesOn()) return false;
  if (k.startsWith('Page')) return pageHere(step);   // 한 화면 — 현재 줄은 화면에서 같은 높이에 (D158)
  if (ranged()) clearSpot();   // 편집기처럼 풀고 옮긴다
  return moveHere(step, e.repeat);
}

// ---- 누르기·Shift+끌기 -----------------------------------------------------------

/** 끄는 동안: 처음 줄부터 지금 줄까지 */
function dragTo() {
  const i = unitAt(drag.units, drag.y - baseOf(view()), { x: drag.x, y: drag.y });
  if (i < 0 || drag.units[i].a === focus) return;
  focus = drag.units[i].a;
  setHere(focus);
  place();
  updateStatus();
}

/** 칸 위·아래 끝 가까이에서 끌면 스크롤한다 (프레임마다) */
function autoScroll() {
  if (!drag) return;
  const sc = view().parentElement;
  const r = sc.getBoundingClientRect();
  const edge = 36;
  let step = 0;
  if (drag.y < r.top + edge) step = -Math.ceil((r.top + edge - drag.y) / 3);
  else if (drag.y > r.bottom - edge) step = Math.ceil((drag.y - (r.bottom - edge)) / 3);
  if (step) {
    sc.scrollTop += step;
    dragTo();
  }
  drag.raf = requestAnimationFrame(autoScroll);
}

function onDragMove(e) {
  drag.x = e.clientX;
  drag.y = e.clientY;
  dragTo();
}

function endDrag() {
  if (!drag) return;
  cancelAnimationFrame(drag.raf);
  const { from } = drag;
  drag = null;
  overlay(view(), false)?.classList.remove('dragging');
  document.removeEventListener('mousemove', onDragMove);
  document.removeEventListener('mouseup', endDrag);
  window.removeEventListener('blur', endDrag);
  swallowClick = true;   // 이어 오는 click 은 링크·제목 접기로 쓰지 않는다
  setTimeout(() => { swallowClick = false; });
  if (from != null && ranged() && anchor === focus && from !== focus) {   // 끌지 않았다 — Shift+누르기: 현재 줄부터 누른 줄까지 (D139)
    anchor = from;
    paint();
    setHere(focus);
    return;
  }
  if (ranged() && !dimmed && anchor === focus) {   // 한 줄에서 끝났다 — 현재 줄이다 (D139)
    clearSpot();
    return;
  }
  notePick();
  place();
  updateButton();
  updateStatus();
}

/** 우클릭 (D119): 그 줄이 현재 줄이 된다 — 메뉴의 '여기'가 곧 현재 줄이게. 고른 줄 안이면 그대로, 밖이면 왼쪽 누르기처럼 푼다 */
function rightDown(e) {
  const root = view();
  if (e.ctrlKey || e.altKey || e.metaKey || e.shiftKey || !root?.contains(e.target) || !linesOn() || noPick(e.target) || lightOn() || lineEditing()) return;
  if (ranged()) {
    if (insideLit(e.clientY, e.target)) return;
    clearSpot();
  }
  const us = units();
  const i = unitAt(us, e.clientY - baseOf(root), { x: e.clientX, y: e.clientY });
  if (i >= 0) setHere(us[i].a);
}

/**
 * 본문 누르기: 누른 줄이 현재 위치 (고른 줄이 있으면 끝 줄이 현재 위치이므로 그 밖 — 누르면 풀리는 곳 — 을 누를 때만).
 * Shift+누르기: 현재 줄부터 그 줄까지 고른다 (편집기처럼 — D139). Shift+끌기: 누른 줄부터 끈 줄까지. 고른 줄이 있으면 처음 줄은 두고 거기까지
 * (글 고르기·끌어 놓기 대신). 누를 때는 끌기인지 모르므로 누른 줄에서 시작하고, 끌지 않고 떼면 현재 줄부터로 바꾼다 (endDrag)
 */
function onMouseDown(e) {
  if (e.button === 2) rightDown(e);
  if (e.button !== 0 || e.ctrlKey || e.altKey || e.metaKey) return;
  const root = view();
  if (!root?.contains(e.target) || !linesOn() || noPick(e.target)) return;
  if (lightOn() && !e.shiftKey) return;   // 현재 위치도 고른 줄도 그대로 (D118). 흐린 곳의 누르기는 아래 click 이 끈다. Shift+누르기는 넓힌다 (D139)
  if (!e.shiftKey && ranged() && insideLit(e.clientY, e.target)) return;
  // 고른 줄 밖을 누르면 누르는 때 푼다 — 떼는 때(click)만 풀면 끌어 고르는 동안 옛 고른 줄이 남아, 이어 누른 Delete 가 그 줄을 지웠다 (D189)
  if (!e.shiftKey && ranged() && !dimmed) clearSpot();
  const us = units();
  const i = unitAt(us, e.clientY - baseOf(root), { x: e.clientX, y: e.clientY });
  if (i < 0) return;
  if (!e.shiftKey) {
    setHere(us[i].a);
    return;
  }
  e.preventDefault();
  getSelection()?.removeAllRanges();
  root.parentElement.focus({ preventScroll: true });   // 기본 동작을 막아 초점이 옮지 않는다 — 이어서 치는 키(Shift+↑·↓·Enter)가 이 칸으로 오게
  let from = null;
  if (!ranged()) {
    const h = hereIndex(us);
    const set = S.pane.here?.set;   // 스크롤을 따라오기 전에 사용자가 둔 자리
    from = set != null && hasLine(us, set) ? us[indexOfLine(us, set)].a : h >= 0 ? us[h].a : null;
    anchor = us[i].a;
    dimmed = false;
  }
  active = true;
  mode = 'range';
  focus = us[i].a;
  drag = { units: us, x: e.clientX, y: e.clientY, raf: 0, from };
  paint();
  setHere(focus);
  overlay(root, true).classList.add('dragging');   // 끄는 동안은 덮개가 바로 따라오게 (base.css 의 transition 을 끈다)
  document.addEventListener('mousemove', onDragMove);
  document.addEventListener('mouseup', endDrag);
  window.addEventListener('blur', endDrag);
  drag.raf = requestAnimationFrame(autoScroll);
}

export function initSpotlight() {
  $('#lec-btn-spot').addEventListener('click', () => pressSpot());
  $('#lec-spot-prev').addEventListener('click', () => moveSpotlight(-1));
  $('#lec-spot-next').addEventListener('click', () => moveSpotlight(1));
  // 다시 그리면(자동 새로고침·스타일 변경) 같은 곳을 다시 강조한다 (장은 같은 제목, 줄 하이라이트는 같은 원문 줄). 다른 문서면 장은 화면 위쪽의 장부터, 줄 하이라이트는 푼다
  const rebuild = () => {
    gen += 1;
    const md = isMdDoc();
    const path = md || isCodeView() ? pathOf() : null;
    const keep = chapters[current]?.[0];
    const keepId = keep && levelOf(keep) ? keep.id : null;
    if (md) build();
    else chapters = [];
    // 줄 하이라이트는 같은 문서일 때만 — 문서가 줄어 그 줄이 없어졌으면 푼다
    if (ranged()) {
      const us = units();
      if (path !== shownPath || !followPick() || !hasLine(us, anchor) || !hasLine(us, focus)) {
        active = false;
        mode = 'chapter';
      }
    }
    if (active && mode === 'chapter' && chapters.length) {
      const same = path === shownPath && keepId ? chapters.findIndex((blocks) => blocks[0].id === keepId) : -1;
      current = same >= 0 ? same : (path === shownPath ? Math.min(current, chapters.length - 1) : chapterAtTop());
    }
    shownPath = path;
    paint();
  };
  on('rendered', (pane) => { if (pane === S.pane) rebuild(); });
  const remeasure = (el) => {
    if (el !== view()) return;
    gen += 1;
    requestAnimationFrame(() => {
      place();
      drawHere();
    });
  };
  on('rows-redrawn', remeasure);   // csv 표의 정렬·거르기 (csvview.js) — 높이가 같아도 행의 차례가 바뀐다
  on('view-moved', remeasure);     // 본문 위에 무엇이 들어서거나 걷혀 본문이 내려가거나 올라갔다 — 크기는 같다 (리서치 지도의 마인드맵 — D225)
  on('pane', () => {
    endDrag();
    active = false;
    mode = 'chapter';
    rebuild();
  });
  // 목차·찾기·앵커·바뀐 곳·검색으로 가면: 장 하이라이트 중이면 그 장을, 현재 위치는 그 줄로 (줄 하이라이트 중이면 끝 줄이 현재 위치라 그대로)
  on('reveal', (el) => {
    const line = revealLine;
    revealLine = null;
    if (spotlightOn()) {
      const i = chapterOf(el);
      if (i >= 0 && i !== current) select(i);
    }
    if (!linesOn() || ranged() || !view().contains(el)) return;
    revealing += 1;
    requestAnimationFrame(() => requestAnimationFrame(() => {   // 스크롤한 뒤에
      revealing -= 1;
      if (!el.isConnected || !view().contains(el)) return;
      const us = units();
      const r = el.getBoundingClientRect();
      const i = unitAt(us, r.top - baseOf(view()) + Math.min(r.height / 2, 8));
      if (i >= 0) setHere(line ?? us[i].a);
    }));
  });
  // 누르기·Shift+끌기 — 거품 단계에서 받는다: 모두 펼치기(spread.js)가 잡기 단계에서 누른 칸을 먼저 고른다 (D73)
  $('#lec-panes').addEventListener('mousedown', onMouseDown);
  window.addEventListener('keyup', () => { held = null; }, true);
  window.addEventListener('click', (e) => {
    if (!swallowClick) return;
    swallowClick = false;
    e.preventDefault();
    e.stopPropagation();
  }, true);
  // 흐린 곳을 누르면: 장 하이라이트는 그 장으로, 줄 하이라이트는 끄고 고른 줄로 (그 누름은 링크·접기로 쓰지 않는다). 고른 줄은 푼다
  $('#lec-panes').addEventListener('click', (e) => {
    if (!lit() || !view().contains(e.target) || e.shiftKey || noPick(e.target) || window.getSelection()?.toString()) return;
    if (mode === 'range') {
      if (insideLit(e.clientY, e.target)) return;
      if (dimmed) {   // 고른 줄은 흐린 곳이 없다 — 풀기만 하고 그 누르기는 그대로 쓴다 (D108)
        e.preventDefault();
        e.stopPropagation();
        setLight(false);
      } else clearSpot();
      return;
    }
    const i = chapterOf(e.target);
    if (i < 0 || i === current) return;
    e.preventDefault();
    e.stopPropagation();
    select(i);
  }, true);
  // 스크롤하면 현재 위치가 화면 안으로 따라온다. 스크롤은 거품처럼 올라오지 않으므로 잡기 단계에서 (선택된 칸만)
  document.addEventListener('scroll', (e) => {
    if (e.target === S.pane?.scroller && !followRaf) followRaf = requestAnimationFrame(followScroll);
  }, { capture: true, passive: true });
  window.addEventListener('resize', () => requestAnimationFrame(() => {
    place();
    drawHere();
  }));
}
