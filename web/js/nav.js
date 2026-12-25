// 화면 이동, 뒤로/앞으로, 다시 그리기. 칸(panes.js — 프로젝트 탭마다 하나)마다 따로 — 기본은 선택된 탭의 칸

import { S, emit, on } from './store.js';
import { showDoc, sameAsShown } from './doc.js';
import { showHtml } from './htmldoc.js';
import { showOverview } from './overview.js';
import { showCode } from './codeview.js';
import { paneShown } from './panes.js';
import { unfoldTo } from './fold.js';
import { blockOfLine } from './lineunits.js';
import { revealAt } from './spotlight.js';
import { isHtml, isPdf, toast } from './util.js';
import { t } from './i18n.js';

const renderers = {};

/** 화면 종류의 렌더러를 등록한다 (main.js — 모아 보기 'parts' 는 parts.js 가 그린다, D196. nav 가 parts 를 import 하면 순환이 커진다) */
export function addRenderer(type, show) {
  renderers[type] = show;
}

/** 화면 종류·문서 형식에 맞는 렌더러 (md: doc.js, html: htmldoc.js, 코드: codeview.js — D43, 폴더 개요: overview.js, 모아 보기: 등록된 것) */
function render(pane, target, opts) {
  if (target.type !== 'pdf' && renderers[target.type]) return renderers[target.type](pane, target.path, opts);
  if (target.type === 'code') return showCode(pane, target.path, opts);
  if (target.type === 'overview') return showOverview(pane, target.path, { ...opts, kind: target.kind });   // 종류 — 문서·자료·코드·작업·모두 (D233)
  if (isPdf(target.path)) return renderers.pdf(pane, target.path, opts);   // PDF (D201 — main.js 가 pdfview 를 등록한다)
  return isHtml(target.path) ? showHtml(pane, target.path, opts) : showDoc(pane, target.path, opts);
}

const keyOf = (target) => `${target.type}:${target.path || ''}`;

// 뒤로 기록 (pane.history): 화면마다 한 칸이고, 같은 문서 안에서 뛴 것도 한 칸이다 (D78). 칸의 자리(top — 스크롤, line — 현재 위치의 원문 줄)는 떠날 때 적는다.

/** 떠나는 자리를 지금 칸에 적는다. 바로 앞 칸과 같은 자리면(제자리로 뛴 것) 한 칸으로 — 뒤로가 아무 일도 안 한 것처럼 보이지 않게 */
function keepPlace(pane) {
  const cur = pane.history[pane.hIndex];
  if (!cur || !pane.current || keyOf(cur) !== keyOf(pane.current)) return;
  cur.top = pane.scroller.scrollTop;
  cur.line = pane.here?.path === cur.path ? pane.here.line : undefined;
  const prev = pane.history[pane.hIndex - 1];
  if (prev && keyOf(prev) === keyOf(cur) && prev.top === cur.top) {
    pane.history.splice(pane.hIndex, 1);
    pane.hIndex -= 1;
  }
}

/** 같은 문서 안에서 뛰기 직전 ('jump' — 목차·#절 링크·각주·찾기·모아 보기·검색): 지금 자리를 적고 뛴 곳의 칸을 연다. 편집 중이면 남기지 않는다 */
function noteJump(pane = S.pane) {
  if (!pane?.current || pane.editor) return;
  keepPlace(pane);
  const { type, path } = pane.current;
  pane.history.splice(pane.hIndex + 1);
  pane.history.push({ type, path });
  pane.hIndex = pane.history.length - 1;
  if (pane === S.pane) emit('history');
}

/** 기록의 자리로: 접힌 절 안이면 펴고(현재 위치도 그 줄로) 그 스크롤 위치로. 그사이 접거나 펴서 높이가 달라졌으면 그 줄이 보이게 */
function showPlace(pane, place) {
  const el = place.line ? blockOfLine(pane.view, place.line) : null;
  if (el) {
    revealAt(place.line);
    unfoldTo(el);
  }
  if (place.top != null) pane.scroller.scrollTop = place.top;
  if (!el) return;
  const box = pane.scroller.getBoundingClientRect();
  const r = el.getBoundingClientRect();
  if (r.bottom <= box.top || r.top >= box.bottom) el.scrollIntoView({ block: 'center' });
}

/**
 * 화면 이동. 성공하면 true.
 * index: 뒤로/앞으로처럼 기록 안의 위치로 갈 때, 렌더링이 실제로 끝난 뒤에만 pane.hIndex 를 그 값으로 바꾼다.
 * scrollTop: 이 위치로. 없으면 restoreScroll 일 때 그 문서의 마지막 위치, 아니면 맨 위나 앵커
 */
let leaveGuard = null;   // 칸에서 다른 화면으로 가기 전에 — 편집 모드(editor.js, D54)가 저장하지 않은 것을 묻는다. false 면 가지 않는다

/** 다른 화면으로 가기 전에 부를 함수 (editor.js) */
export function setLeaveGuard(fn) {
  leaveGuard = fn;
}

/**
 * @param {any} target
 * @param {{ pane?: Pane, push?: boolean, restoreScroll?: boolean, index?: number | null, scrollTop?: ShowOptions['scrollTop'] }} [options]
 */
export async function navigate(target, { pane = S.pane, push = true, restoreScroll = false, index = null, scrollTop } = {}) {
  if (!pane?.tab) return false;   // 시작 화면 (열린 탭이 없음)
  if (pane.editor && leaveGuard && !leaveGuard(pane)) return false;   // 편집 중 — 저장하지 않은 것을 버리지 않기로 함
  if (pane.current) pane.scrollPos.set(keyOf(pane.current), pane.scroller.scrollTop);
  if (index == null) pane.wanted = null;
  const next = { type: target.type, path: target.path || '' };
  if (target.type === 'overview' && target.kind) next.kind = target.kind;   // 폴더 개요의 종류 (D233) — 뒤로 가면 그 종류로
  if (index == null) {   // 뒤로·앞으로(go)는 이미 적었다
    if (push && pane.current && keyOf(pane.current) === keyOf(next) && (target.hash || target.line)) noteJump(pane);   // 보던 문서의 앵커·줄로
    else keepPlace(pane);
  }
  const top = scrollTop ?? (restoreScroll ? pane.scrollPos.get(keyOf(next)) : undefined);
  pane.pending += 1;   // 이동 중에는 자동 새로고침이 끼어들지 않게 한다
  let done;
  try {
    done = await render(pane, next, { hash: target.hash, line: target.line, scrollTop: top });
  } catch (e) {
    console.error(e);
    toast(t('화면을 그리지 못했습니다: {error}', { error: e.message }), 'error');
    done = false;
  } finally {
    pane.pending -= 1;
    if (!pane.pending && pane.missedRefresh) {   // 이동 중에 들어온 새로고침 — 그사이 바뀐 문서를 놓치지 않게
      pane.missedRefresh = false;
      setTimeout(() => refreshView(pane));
    }
  }
  if (!done) return false;   // 더 나중의 이동이 이겼음 (또는 오류, 닫힌 탭)
  if (next.type === 'overview' && !next.kind) next.kind = pane.ovKind;   // 종류를 주지 않고 열면 개요가 고른 것 (사이드바에서 펼친 묶음)
  pane.current = next;
  if (index != null) {
    pane.hIndex = index;
  } else if (push) {
    const cur = pane.history[pane.hIndex];
    if (!cur || keyOf(cur) !== keyOf(next)) {
      pane.history.splice(pane.hIndex + 1);
      pane.history.push(next);
      pane.hIndex = pane.history.length - 1;
    } else if (next.kind) cur.kind = next.kind;   // 같은 폴더의 종류만 바꿈 — 기록은 한 칸 (거르기처럼)
  }
  if (pane === S.pane) {
    S.view = next;
    emit('view', next);
  }
  return true;
}

/**
 * 탭을 처음 열 때 마지막에 보던 문서와 스크롤 위치로 (position.js 가 기록한 /api/state 의 position).
 * 문서별 위치도 넣어 두어 뒤로 가기·다시 열 때 쓴다. 그 문서가 없어졌으면 false (부르는 쪽이 폴더 개요를 연다).
 */
export async function restorePosition(pane, pos) {
  seedScroll(pane, pos);
  if (!pos?.doc || !pane.tab.fileMap.has(pos.doc)) return false;
  return navigate({ type: 'doc', path: pos.doc }, { pane, restoreScroll: true });
}

/** 서버가 기억한 문서별 스크롤 위치를 칸에 넣어 둔다 (그 문서를 처음 열 때 — 되살린 문서 탭도, D64) */
export function seedScroll(pane, pos) {
  for (const [path, top] of Object.entries(pos?.scroll || {})) pane.scrollPos.set(keyOf({ type: 'doc', path }), top);
}

/**
 * 파일 이름이 바뀜 (D66 — rename.js): 탭(tab)의 칸(문서 탭)마다 뒤로 기록·스크롤 위치·아직 그리지 않은 탭의 from(파일 경로)을
 * 새 화면 대상으로 옮긴다 — targetOf(보던 종류 'doc'|'code') → {type, path}. 지금 from 을 보는 칸들 — 부르는 쪽이 그 칸을 다시 연다
 */
export function renamePath(tab, from, targetOf) {
  const showing = [];
  const same = (v) => v && (v.type === 'doc' || v.type === 'code') && v.path === from;
  for (const pane of tab.panes) {
    pane.history = pane.history.map((h) => (same(h) ? { ...h, ...targetOf(h.type) } : h));
    for (const type of ['doc', 'code']) {
      const key = keyOf({ type, path: from });
      if (!pane.scrollPos.has(key)) continue;
      pane.scrollPos.set(keyOf(targetOf(type)), pane.scrollPos.get(key));
      pane.scrollPos.delete(key);
    }
    if (same(pane.deferred)) pane.deferred = targetOf(pane.deferred.type);
    if (same(pane.current)) showing.push(pane);
  }
  return showing;
}

function go(step) {
  const pane = S.pane;
  if (pane.wanted == null) keepPlace(pane);
  const index = (pane.wanted ?? pane.hIndex) + step;
  if (index < 0 || index >= pane.history.length) return undefined;
  emit('went', step);   // 따라 해 보기의 확인 (D242)
  const place = pane.history[index];
  if (pane.wanted == null && pane.current && keyOf(place) === keyOf(pane.current)) {   // 같은 문서 안 — 다시 그리지 않는다
    pane.hIndex = index;
    if (!pane.editor) showPlace(pane, place);
    else if (place.line) emit('edit', { line: place.line });   // 편집 중이면 편집기가 그 줄로 (D55)
    emit('history');
    return undefined;
  }
  pane.wanted = index;   // 빠르게 여러 번 누르면 여기서 이어 간다
  return navigate(place, { pane, push: false, restoreScroll: true, index, scrollTop: place.top }).then((done) => {
    if (done && pane === S.pane && pane.hIndex === index) showPlace(pane, place);
  }).finally(() => {
    if (pane.wanted === index) pane.wanted = null;
  });
}

export const back = () => go(-1);
export const forward = () => go(1);
/** 뒤로 기록의 그 칸으로 (보기 전용의 브라우저 뒤로 — viewbar.js, D269). 다 그린 뒤에 끝난다 */
export const goToEntry = async (index) => { await go(index - (S.pane.wanted ?? S.pane.hIndex)); };

let held = null;   // 왼쪽 단추를 누르고 있는 칸 — 글을 끌어 고르는 중일 수 있다 (D94)

/**
 * 자동 새로고침이 화면을 그대로 둘지 (D94 — 화면을 바꿔 끼우면 고른 글이 사라진다). 끌어 고르는 중이면 놓을 때까지 미루고,
 * 파일의 글이 화면과 같으면 그리지 않는다: 저장은 스스로 다시 그리는데 감시가 같은 변경을 또 알린다.
 * 그리는 중이면 무엇이 그려질지 모르니 보통처럼 그린다 — 이 판정이 renderId 를 올리면 그리던 것이 버려진다.
 */
async function keepView(pane) {
  if (held === pane) {
    pane.dragMissed = true;
    return true;
  }
  const { type, path } = pane.current;
  if (type !== 'doc' || isHtml(path) || pane.pending || pane.redrawing) return false;
  return sameAsShown(pane, path);
}

function release() {
  const pane = held;
  held = null;
  if (!pane?.dragMissed) return;
  pane.dragMissed = false;
  setTimeout(() => refreshView(pane, { auto: true }));   // 누르기·두 번 누르기를 먼저 처리하고
}

/**
 * 칸의 화면을 같은 스크롤 위치로 다시 그린다 (자동 새로고침, 테마 변경). auto: 자동 새로고침 — 화면을 그대로 둘 수 있다 (keepView).
 * pane 이 없으면 모든 탭: 보이는 칸(선택된 칸, 모두 펼치기 중이면 펼친 칸들 — D73)은 바로, 숨은 칸은 표시만 해 두고 그 탭을 고를 때 그린다
 * (tabs.js — 보이지 않는 탭을 모두 그리지 않게). 위치는 시작할 때가 아니라 바꿔 끼우기 직전에 읽는다 — 그리는 동안 사용자가 스크롤해도 되돌리지 않게.
 */
export async function refreshView(pane, { auto = false } = {}) {
  if (!pane) {
    const shown = S.panes.filter(paneShown);
    for (const p of S.panes) if (!shown.includes(p) && p.current) p.stale = true;
    await Promise.all(shown.map((p) => refreshView(p)));
    return;
  }
  if (!pane.current || !S.panes.includes(pane)) return;   // 빈 칸, 닫힌 탭
  if (auto && await keepView(pane)) return;
  const view = pane.current;
  if (!view || !S.panes.includes(pane)) return;   // 기다리는 사이에 닫힘
  if (pane.pending) {
    pane.missedRefresh = true;
    return;
  }
  if (pane.lineEdit) {   // 한 줄 편집 중 (lineedit.js, D76) — 글 칸을 지우지 않게 끝낸 뒤 그린다
    pane.lineEditMissed = true;
    return;
  }
  pane.stale = false;
  const scrollTop = () => pane.scroller.scrollTop;
  pane.redrawing += 1;
  let job = (async () => render(pane, view, { scrollTop }))();
  pane.drawing = job;
  try {
    await job;
    // 그리는 사이에 다시 그리기가 또 시작되면(파일 감시의 자동 새로고침 등) 이 그리기는 버려진다 — 새 것이 끝날 때까지 기다린다.
    // 저장한 쪽이 옛 화면에 고른 줄을 놓으면 새 화면에서 한 줄 어긋나거나 풀린다 (2026-11-08 시나리오 시험에서 찾음)
    while (pane.drawing !== job) {
      job = pane.drawing;
      await job.catch(() => {});   // 그 그리기의 오류는 그쪽이 알린다
    }
  } catch (e) {
    console.error(e);
    toast(t('다시 그리지 못했습니다: {error}', { error: e.message }), 'error');
  } finally {
    pane.redrawing -= 1;
  }
}

export function initNav() {
  // 'open' 은 doctabs.js 가 받는다 (D64 — 다른 문서 탭에 열려 있으면 그 탭으로, newTab 이면 새 문서 탭에서)
  on('refresh-view', (pane) => refreshView(pane));
  on('refresh-auto', (pane) => refreshView(pane, { auto: true }));
  document.addEventListener('mousedown', (e) => {
    // 진짜 누르기만 — html 틀(htmldoc.js)은 메뉴를 닫으려고 mousedown 을 전달하고 mouseup 은 전달하지 않는다
    if (e.button === 0 && e.isTrusted) held = S.panes.find((pane) => pane.view.contains(e.target)) || null;
  }, true);
  for (const type of ['mouseup', 'dragend']) window.addEventListener(type, release, true);
  window.addEventListener('mousemove', (e) => { if (held && !(e.buttons & 1)) release(); }, true);   // 놓는 것을 놓쳤어도 자동 새로고침이 멈춘 채 남지 않게
  window.addEventListener('blur', release);   // 창을 떠남 — 잡기(capture)로 걸면 칸 안의 글 칸이 초점을 잃어도 불린다
  on('jump', () => noteJump());
}
