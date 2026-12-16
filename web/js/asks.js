// 물음 (D235): 읽다가 모르는 글을 고르고 ? — 원문에 `<mark class="ask">글</mark>`. 모아서 AI 도구에 풀어 달라고 하고, 풀이를 읽고 지운다.
// 지식은 AI 가 빠르게 넓히지만 사람의 이해는 천천히 따라간다 — 사람이 막힌 곳을 표시하고 푸는 길이다 (사용자의 메모 '바이브 코딩과 증강 리서치의 차이').
//
// - 표시와 지우기: 형광펜과 같은 <mark> 의 class (inlinefmt.js — M 의 색 차례에는 들지 않는다). 고른 글의 ? 는 wordpick.js, 고른 줄의 ? 는 lineedit.litKey,
//   지우기는 lineedit 의 'clear-marks' (color 'ask' 일 때만 — 형광펜 모두 지우기에 들지 않는다).
// - 풀이 문서: 프로젝트 맨 위 `풀이.md` (영어 화면이면 explanations.md) — AI 도구가 쓴다, Lectern 은 쓰지 않는다. `> 물음: 「글」 — [위치](경로)` 줄로
//   그 물음에 풀이가 있다고 안다 (GET /api/explain — 그 파일 하나만 읽는다). 풀이가 있는 물음은 ? 대신 ✓.
// - 상태줄 '물음 n': 지금 문서의 물음 (원문에서 — askdata.asksIn). 누르면 메뉴 — AI 도구에, 다음 물음, 풀이 문서, 풀린 물음 지우기.
// - 사이드바 '작업' › 물음 (tree.js — GET /api/marks 의 asks). 메뉴의 항목은 여기서 짓는다 (askItems·docAskItems).
// - 결과물에서는 걷는다 — 인쇄·PDF(print.css), html·지면 틀(mdhtml.js 의 UNWRAP), Word·pptx(스킬의 lectern_md.py).

import { S, on, emit } from './store.js';
import { getJSON } from './api.js';
import { showMenu } from './ui.js';
import { aiName, askPrompt } from './aitool.js';
import { $, toast } from './util.js';
import { t } from './i18n.js';
import { asksIn, solvedLine } from './askdata.js';

const timers = new WeakMap();

/** 탭의 풀이 문서 {path, exists, items:[{path, key, line}]} — 아직 받지 않았으면 null */
export const explainOf = (tab = S.tab) => tab?.explain ?? null;

/** 풀이 문서의 경로 — 아직 없으면 화면 언어의 이름 (AI 도구가 만든다) */
export const explainPath = (tab = S.tab) => explainOf(tab)?.path || t('풀이.md');

async function load(tab) {
  if (!tab?.id) return;
  try {
    tab.explain = await getJSON(`/api/explain?p=${encodeURIComponent(tab.id)}`);
  } catch {
    tab.explain ||= { path: '', exists: false, items: [] };
  }
  emit('explain', tab);
}

function schedule(tab, ms = 300) {
  if (!tab) return;
  clearTimeout(timers.get(tab));
  timers.set(tab, setTimeout(() => load(tab), ms));
}

/** 칸이 보는 md 문서의 경로 — 아니면 '' */
const docPath = (pane) => {
  const v = pane?.view;
  return v && v.classList.contains('md-body') && !v.classList.contains('code-view') ? v.dataset.docPath || '' : '';
};

/**
 * 칸이 보는 문서의 물음 [{path, line, key, text, solved}] — solved 는 풀이 문서의 줄 (없으면 0). 원문이 그 문서의 것일 때만
 * @param {Pane} [pane]
 */
export function asksOfPane(pane = S.pane) {
  const path = docPath(pane);
  if (!path || pane.source?.path !== path) return [];
  const items = explainOf(pane.tab)?.items;
  return asksIn(pane.source.lines).map((a) => ({ ...a, path, solved: solvedLine(path, a.key, items) }));
}

/** 그린 문서의 물음에 풀이가 있으면 ✓ (class solved — 모양은 base.css) */
function decorate(pane) {
  const path = docPath(pane);
  if (!path) return;
  const marks = pane.view.querySelectorAll('mark.ask');
  if (!marks.length) return;
  const items = explainOf(pane.tab)?.items || [];
  for (const m of marks) {
    const solved = !!solvedLine(path, m.textContent || '', items);
    m.classList.toggle('solved', solved);
    m.title = pane.tab?.readonly ? (solved ? t('물음 — 풀이가 있습니다 (상태줄의 물음에서 풀이)') : t('물음 — 상태줄의 물음에서 {ai} 에 풀이를 요청합니다', { ai: aiName() }))
      : solved ? t('물음 — 풀이가 있습니다 (우클릭으로 풀이 보기)') : t('물음 — 우클릭으로 {ai} 에 풀이를 요청합니다', { ai: aiName() });
  }
}

/** 물음들을 요청 글로 터미널에 (Enter 는 사람이 — D51). 풀이가 이미 있는 것은 뺀다 */
export function sendAsks(list) {
  const open = list.filter((a) => !a.solved);
  if (!open.length) {
    toast(list.length ? t('모두 풀이가 있습니다 — 풀이를 읽고 납득하면 물음을 지우세요') : t('물음이 없습니다 — 모르는 글을 고르고 ? 를 누르면 물음'));
    return;
  }
  emit('term-paste', askPrompt(open, explainPath()));
}

/** 풀이 문서의 그 절을 연다 */
export function openSolution(line = 0) {
  const ex = explainOf();
  if (!ex?.exists) {
    toast(t('풀이 문서가 아직 없습니다 — 물음을 {ai} 에 보내면 {file} 에 풀이를 씁니다', { ai: aiName(), file: explainPath() }));
    return;
  }
  emit('open', { type: 'doc', path: ex.path, ...(line ? { line } : {}) });
}

/**
 * 물음 하나의 메뉴 항목 (고른 글의 우클릭 — wordpick.js, 사이드바의 물음 줄 — tree.js). full: 줄이지 않은 글 (solved 를 모를 때 풀이와 맞춘다)
 * @param {{ path: string, line: number, text: string, full?: string, solved?: number }} ask
 * @returns {MenuItem[]}
 */
export function askItems(ask) {
  const ai = aiName();
  const solved = ask.solved ?? solvedLine(ask.path, ask.full ?? ask.text, explainOf()?.items);
  /** @type {MenuItem[]} */
  const items = [];
  if (solved) items.push({ label: t('풀이 보기'), tip: t('{file} 의 그 절', { file: explainPath() }), action: () => openSolution(solved) });
  else items.push({ label: t('이 물음을 {ai} 에', { ai }), tip: t('풀어 달라는 요청을 터미널에 넣습니다 (Enter 는 누르지 않음)'), action: () => sendAsks([{ ...ask, solved: 0 }]) });
  if (!S.tab?.readonly) items.push({ label: t('이 물음 지우기'), tip: t('글은 그대로 두고 표시만 — 풀이를 읽고 납득했으면'), action: () => emit('clear-marks', { path: ask.path, line: ask.line, text: ask.text, color: 'ask' }) });
  return items;
}

/**
 * 문서 하나의 물음 메뉴 항목 (사이드바 '물음' 의 문서 줄, 상태줄)
 * @param {string} path
 * @param {{ line: number, text: string, solved: number }[]} asks 그 문서의 물음
 * @returns {MenuItem[]}
 */
export function docAskItems(path, asks) {
  if (!asks.length) return [];
  const ai = aiName();
  const open = asks.filter((a) => !a.solved);
  const solved = asks.filter((a) => a.solved);
  /** @type {MenuItem[]} */
  const items = [];
  if (open.length) items.push({ label: t('이 문서의 물음을 {ai} 에', { ai }), hint: String(open.length), tip: t('풀이가 없는 물음 {n}곳을 풀어 달라는 요청 — 터미널에 (Enter 는 누르지 않음)', { n: open.length }), action: () => sendAsks(asks.map((a) => ({ ...a, path }))) });
  if (explainOf()?.exists) items.push({ label: t('풀이 문서 열기'), tip: explainPath(), action: () => openSolution() });
  if (!S.tab?.readonly) {
    if (solved.length) items.push({ label: t('풀린 물음 지우기…'), hint: String(solved.length), tip: t('풀이가 있는 물음의 표시만 — 글은 그대로'), action: () => emit('clear-marks', { path, color: 'ask', texts: solved.map((a) => a.text) }) });
    items.push({ label: t('이 문서의 물음 모두 지우기…'), tip: t('{n}곳 — 글은 그대로', { n: asks.length }), action: () => emit('clear-marks', { path, color: 'ask' }) });
  }
  return items;
}

/**
 * 프로젝트의 풀리지 않은 물음 모두 — 사이드바 '작업' › 물음 목록의 문서 줄·빈 곳 우클릭 (tree.js). docs: GET /api/marks 의 문서들 (경로 → {asks})
 * @param {Map<string, { asks: any[] }> | null} docs
 * @returns {MenuItem[]}
 */
export function projectAskItems(docs) {
  const open = [...(docs?.entries() ?? [])].flatMap(([path, d]) => (d.asks || []).filter((a) => !a.solved).map((a) => ({ ...a, path })));
  if (!open.length) return [];
  const n = new Set(open.map((a) => a.path)).size;
  return [{ label: t('프로젝트의 물음 모두 {ai} 에', { ai: aiName() }), hint: String(open.length),
    tip: t('문서 {m}개의 풀이가 없는 물음 {n}곳 — 터미널에 (Enter 는 누르지 않음)', { m: n, n: open.length }), action: () => sendAsks(open) }];
}

// ---- 상태줄 ------------------------------------------------------------------------

function renderStatus() {
  const btn = $('#lec-st-ask');
  if (!btn) return;
  const asks = asksOfPane();
  btn.hidden = !asks.length;
  if (!asks.length) return;
  const solved = asks.filter((a) => a.solved).length;
  btn.querySelector('span').textContent = solved ? t('물음 {n} · 풀이 {m}', { n: asks.length, m: solved }) : t('물음 {n}', { n: asks.length });
  btn.title = t('이 문서에서 모르는 곳 — 누르면 {ai} 에 보내기·풀이 보기', { ai: aiName() });
}

function statusMenu() {
  const asks = asksOfPane();
  const path = docPath(S.pane);
  if (!asks.length || !path) return;
  /** @type {MenuItem[]} */
  const items = [{ header: t('이 문서의 물음') },
    ...asks.slice(0, 12).map((a) => ({ label: `${a.solved ? '✓' : '?'} ${a.text}`, hint: t('{a}행', { a: a.line }), action: () => emit('open', { type: 'doc', path, line: a.line }),
      // 풀린 물음은 곁단추로 풀이의 그 절 — 보기만 하는 프로젝트(예제)는 고른 글의 우클릭 메뉴가 없어 이 길뿐이다
      ...(a.solved ? { side: { label: t('풀이'), tip: t('{file} 의 그 절', { file: explainPath() }), action: () => openSolution(a.solved) } } : {}) })),
    '-', ...docAskItems(path, asks)];
  const r = $('#lec-st-ask').getBoundingClientRect();
  showMenu(r.left, r.top - 4 - 32 * Math.min(items.length, 14), items);
}

export function initAsks() {
  on('tab', () => { if (S.tab && !S.tab.explain) schedule(S.tab, 0); renderStatus(); });
  on('tree', () => schedule(S.tab));   // 풀이 문서가 생기거나 바뀌었을 수 있다 — 그 파일 하나만 다시 읽는다
  on('changed', () => schedule(S.tab, 500));
  on('touched', (tab) => schedule(tab, 500));
  on('rendered', (pane) => {
    decorate(pane);
    if (pane === S.pane) renderStatus();
    if (pane?.tab && docPath(pane) === explainOf(pane.tab)?.path) schedule(pane.tab, 0);   // 풀이 문서를 다시 그렸으면 (AI 도구가 고친 뒤)
  });
  on('explain', (tab) => {
    for (const p of tab?.panes || []) decorate(p);
    if (tab === S.tab) renderStatus();
  });
  on('view', renderStatus);
  on('pane', renderStatus);
  $('#lec-st-ask')?.addEventListener('click', statusMenu);
}
