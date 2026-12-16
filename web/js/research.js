// 리서치 지도 (D219): 머리 설정이 `lectern: research` 인 md 문서가 리서치 하나 — 질문·연결·빈 곳을 보이고, 단계마다 Claude 에게 건넬 요청 글을 준다.
// 리서치는 문서를 소유하지 않는다 (사용자) — 지도는 링크로 가리킬 뿐이고, 한 문서를 여러 지도가 가리킨다. 종합은 Claude 가 한다. 이 화면은 읽기만 한다.
//
// - 재료: GET /api/research (lectern/research.py) — 탭마다 `tab.research = {maps, at}`. 트리를 새로 받거나 지도 문서가 바뀌면 다시 읽는다.
// - 지도 막대: 지도 문서를 보는 칸의 글 위에 (`.rs-bar` — 문서 밖이라 인쇄·편집에 들지 않는다). 질문, 연결 n, 빈 곳, [마인드맵], [요청 ▾].
// - 마인드맵 (D225 — mindmap.js): 막대의 '마인드맵' 을 켜면 막대 아래에 지도를 마인드맵으로 (설정 research_mindmap — 모든 지도에).
// - 상태줄 '리서치 n': 지금 문서를 가리키는 지도들 (거꾸로 연결) — 누르면 그 지도의 그 줄로.
// - 요청 글은 aitool.researchPrompt — 터미널에 Enter 없이 (D51). 탭 막대의 AI 요청 메뉴에도 (tabtools.js 가 researchMenuItems 를 쓴다).
// - 근거 (D220 — 담기가 리서치의 일부): 근거함(.lectern/clips 의 파일, 머리 줄 research=지도)이 그 리서치의 근거다. 막대의 '근거 n', 요청 글에 근거함의 @경로도.
//   사이드바 '리서치' 탭(basket.js)이 지도마다 근거함을 묶어 보인다.

import { html, setHtml } from './html.js';
import { S, on, emit } from './store.js';
import { getJSON, revealInExplorer, saveConfig } from './api.js';
import { showMenu } from './ui.js';
import { paneShown } from './panes.js';
import { isViewable } from './icons.js';
import { aiName, researchPrompt } from './aitool.js';
import { $, basename, isMd, isHtml, isPdf, toast } from './util.js';
import { t } from './i18n.js';
import { linksOf, backlinksOf, atPaths, gapsOf, mapName } from './researchdata.js';
import { boxesOf, boxName, loadClips, newBox } from './clipstore.js';
import { drawMindmap, removeMindmap } from './mindmap.js';
import { followOf, checkOf, checkText } from './checked.js';
import { loadMarks } from './tree.js';

const timers = new WeakMap();

/** 그 탭에서 그 경로가 리서치 지도인지 (트리의 표시) */
export const isMapPath = (tab, path) => !!path && !!tab?.fileMap?.get(path)?.research;

/** 읽어 둔 지도 하나 */
export const mapAt = (tab, path) => tab?.research?.maps?.find((m) => m.path === path) || null;

async function load(tab) {
  if (!tab?.files) return;
  if (!tab.files.some((f) => f.research)) {   // 지도가 없으면 묻지 않는다
    tab.research = { maps: [], at: Date.now() };
    emit('research', tab);
    return;
  }
  try {
    const d = await getJSON(`/api/research?p=${encodeURIComponent(tab.id)}`);
    tab.research = { maps: d.maps || [], at: Date.now() };
  } catch {
    return;   // 탭이 닫혔거나 서버가 잠깐 — 다음에 다시
  }
  emit('research', tab);
  loadClips(tab);   // 근거함 (D220) — 읽으면 'clips' 로 막대의 근거 수를 다시 그린다
}

/** 조금 뒤에 다시 읽는다 (트리 받기·문서 바뀜이 몰려 와도 한 번) */
function schedule(tab, ms = 300) {
  if (!tab) return;
  clearTimeout(timers.get(tab));
  timers.set(tab, setTimeout(() => load(tab), ms));
}

// ---- 요청 글 -------------------------------------------------------------------

const STAGES = () => [
  [t('좁게 — 질문'), [['frame', t('질문 세우기 요청'), t('하위 질문·평가 기준·잠정 목차를 지도에')], ['reframe', t('질문 바꾸기 요청…'), t('바뀐 질문을 날짜·까닭과 함께 — 이어서 바꿀 질문을 적습니다')]]],
  [t('넓게 쌓기 — 조사·분석'), [['gather', t('조사 맡기기…'), t('하위 질문 하나 — 자료는 파일로, 지도에는 링크로. 이어서 하위 질문을 적습니다')],
    ['check', t('원문 대조 요청'), t('연결된 요약·메모를 원문과 표본으로')], ['recalc', t('수치 재계산 요청'), t('수치를 자료에서 코드로 다시')]]],
  [t('정확하게 깎기 — 종합'), [['synth', t('종합 요청'), t('연결된 것을 모두 읽고 질문에 답하기 — 지도의 답 절에')], ['claims', t('주장-근거 표 요청'), t('주장마다 근거의 위치')],
    ['counter', t('반대 시나리오 요청'), t('결론을 뒤집을 근거를 따로')]]],
  [t('결과물'), [['report', t('보고서 쓰기 요청…'), t('질문과 답을 엮어 새 문서로 — 함께 엮을 지도를 이어서 적습니다 (사이드바에서 Shift+→)')], ['retro', t('회고 요청'), t('바뀐 질문·빗나간 것·다음에 다르게 할 것')]]],
];

/** 그 리서치의 근거함들 (D220) — 근거 조각이 쌓인 곳 */
const evidenceOf = (tab, map) => (tab && map ? boxesOf(tab, map.path) : []);

/** 요청 글에 넣을 것: 지도의 연결과 근거함 (D220 — 조각의 원래 문서·줄을 따라 읽게). 같은 경로는 한 번 */
function requestPaths(tab, map) {
  const out = atPaths(map);
  for (const b of evidenceOf(tab, map)) {
    const at = `@.lectern/clips/${b.file}`;
    if (!out.includes(at)) out.push(at);
  }
  return out;
}

/** 지도 하나의 요청 메뉴 항목 — 단계마다 머리와 함께 */
export function researchMenuItems(map, tab = S.tab) {
  if (!map || map.error) return [];
  const ref = `@${map.path}`;
  const links = requestPaths(tab, map);
  /** @type {MenuItem[]} */
  const items = [];
  for (const [stage, rows] of STAGES()) {
    items.push({ header: stage });
    for (const [kind, label, tip] of rows) items.push({ label, tip, action: () => emit('term-paste', researchPrompt(kind, ref, links)) });
  }
  return items;
}

/** 새 리서치 시작 — 지도는 Claude 가 만든다 (1판은 Lectern 이 쓰지 않는다) */
export const newResearchItem = () => ({ label: t('새 리서치 시작 요청…'), tip: t('{ai} 에게 이 프로젝트에 리서치 지도를 하나 만들어 달라는 요청 — 이어서 질문을 적습니다 (Enter 는 누르지 않음)', { ai: aiName() }),
  action: () => emit('term-paste', researchPrompt('new')) });

// ---- 연결 열기 --------------------------------------------------------------------

function openLink(l, how = {}) {
  if (l.clips) emit('open', { type: 'clips', path: basename(l.path) });
  else if (l.dir) emit('open', { type: 'overview', path: l.path });
  else if (isMd(l.path) || isHtml(l.path) || isPdf(l.path)) emit('open', { type: 'doc', path: l.path, ...how });
  else if (isViewable(basename(l.path))) emit('open', { type: 'code', path: l.path, ...how });
  else revealInExplorer(l.path);
}

const linkState = (l, map) => (!l.exists ? t('없음') : l.clips ? t('근거함') : l.dir ? t('폴더')
  : l.mtime && map.mtime && l.mtime > map.mtime + 1 ? t('지도보다 나중에 바뀜') : '');

/** 연결된 것의 메뉴 — which: all | missing | newer */
function linksMenu(map, at, which = 'all') {
  let rows = linksOf(map);
  if (which === 'missing') rows = rows.filter((l) => !l.exists);
  if (which === 'newer') rows = rows.filter((l) => l.exists && !l.dir && l.mtime && l.mtime > map.mtime + 1);
  /** @type {MenuItem[]} */
  const items = [{ header: which === 'missing' ? t('없는 연결 — 누르면 지도의 그 줄로') : which === 'newer' ? t('지도보다 나중에 바뀐 연결') : t('연결된 것 {n}개', { n: rows.length }) }];
  for (const l of rows.slice(0, 60)) {
    items.push({ label: l.text && l.text !== l.path ? `${l.text} — ${l.path}` : l.path, hint: linkState(l, map), tip: l.path,
      action: () => (l.exists ? openLink(l) : emit('open', { type: 'doc', path: map.path, line: l.line })) });
  }
  if (rows.length > 60) items.push({ header: t('…{n}개 더', { n: rows.length - 60 }) });
  const r = at.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, items);
}

// ---- 따라온 정도 (D236) — 연결된 md 문서 가운데 확인한 것과 풀리지 않은 물음 --------------------------

/** 지도가 잇는 md 문서 (있는 것만, 같은 경로는 한 번) */
const linkedDocs = (map) => [...new Set(linksOf(map).filter((l) => l.exists && !l.dir && !l.clips && isMd(l.path)).map((l) => l.path))];

/** 문서의 풀리지 않은 물음 수 — 사이드바와 같은 것(GET /api/marks — tree.loadMarks)을 받은 뒤에만, 아니면 null */
function openAsks(tab, path) {
  const d = tab?.marks?.data;
  if (!d) return null;
  return (d.get(path)?.asks || []).filter((a) => !a.solved).length;
}

/** 물음 수를 아직 모르거나 낡았으면 받고 막대를 다시 그린다 (받는 동안은 확인 수만) */
function wantAsks(pane) {
  const m = pane.tab?.marks;
  if (m?.data && !m.stale) return;
  if (m?.loading) return;
  loadMarks(pane.tab).then(() => { if (pane.scroller?.querySelector(':scope > .rs-bar')) drawBar(pane); });
}

function followText(map, tab) {
  const docs = linkedDocs(map);
  const f = followOf(docs, tab);
  const asks = docs.reduce((sum, p) => sum + (openAsks(tab, p) ?? 0), 0);
  return [t('확인 {m}/{n}', { m: f.ok, n: f.total }), ...(asks ? [t('물음 {n}', { n: asks })] : [])].join(' · ');
}

/** 막대의 '확인 m/n' 을 누르면 — 연결된 문서마다 확인과 물음, 누르면 그 문서로 */
function followMenu(map, at, tab) {
  const docs = linkedDocs(map);
  /** @type {MenuItem[]} */
  const items = [{ header: t('연결된 문서 {n}개', { n: docs.length }) }];
  for (const p of docs.slice(0, 60)) {
    const asks = openAsks(tab, p);
    items.push({ label: p, hint: [checkText(checkOf(p, tab)), ...(asks ? [t('물음 {n}', { n: asks })] : [])].join(' · '), action: () => emit('open', { type: 'doc', path: p }) });
  }
  if (docs.length > 60) items.push({ header: t('…{n}개 더', { n: docs.length - 60 }) });
  const r = at.getBoundingClientRect();
  showMenu(r.left, r.bottom + 2, items);
}

// ---- 지도 막대 ---------------------------------------------------------------------

/** 빈 곳 하나의 글 */
const gapText = (g) => {
  switch (g.code) {
    case 'question': return t('질문이 없습니다 — 머리 설정의 question');
    case 'criteria': return t('평가 기준이 없습니다');
    case 'subq': return t('하위 질문이 없습니다');
    case 'links': return t('연결이 없습니다');
    case 'missing': return t('없는 연결 {n}', { n: g.n });
    case 'newer': return t('지도보다 나중에 바뀐 연결 {n}', { n: g.n });
    case 'unlinked': return t('연결 없는 하위 질문 {n}', { n: g.n });
    case 'answer': return t('답이 비었습니다');
    case 'noanswer': return t('답은 아직');
    case 'outside': return t('프로젝트 밖·숨김 연결 {n}', { n: g.n });
    default: return '';
  }
};
const ACTIONABLE = new Set(['missing', 'newer', 'unlinked']);
const mindmapOn = () => S.config?.research_mindmap === true;

function barHtml(map, tab) {
  const gaps = gapsOf(map);
  const n = linksOf(map).length;
  const boxes = evidenceOf(tab, map);
  const pieces = boxes.reduce((sum, b) => sum + b.items.length, 0);
  return html`<div class="rs-top"><svg class="rs-icon" aria-hidden="true"><use href="#i-research"/></svg><b>${t('리서치 지도')}</b>
      <span class="rs-q${map.question ? '' : ' none'}">${map.question || t('(질문이 없습니다)')}</span>
      <span class="tb-spacer"></span>
      <button type="button" class="text-btn rs-links"${n ? '' : ' disabled'}>${t('연결 {n}', { n })}</button>
      ${linkedDocs(map).length ? html`<button type="button" class="text-btn rs-follow" title="${t('연결된 문서 가운데 내가 읽고 확인한 것과 풀리지 않은 물음 — AI 가 넓힌 만큼 따라왔는지')}">${followText(map, tab)}</button>` : ''}
      <button type="button" class="text-btn rs-mm-btn" aria-pressed="${mindmapOn()}" title="${t('이 지도를 마인드맵으로 — 질문이 가운데, 절과 항목이 가지 (글은 그대로)')}">${t('마인드맵')}</button>
      <button type="button" class="text-btn rs-evidence" title="${boxes.length ? t('이 리서치의 근거함 — 담은 조각') : t('이 리서치를 지금 리서치로 — 담는 것(Alt+C)이 이 리서치의 근거가 됩니다')}">${boxes.length ? t('근거 {n}', { n: pieces }) : t('여기에 담기')}</button>
      <button type="button" class="rs-ask" aria-haspopup="menu" title="${t('단계마다 {ai} 에게 건넬 요청 글 — 터미널에 넣습니다 (Enter 는 누르지 않음)', { ai: aiName() })}">${t('{ai} 에 요청', { ai: aiName() })} ▾</button></div>
    ${gaps.length ? html`<div class="rs-gaps">${gaps.map((g) => (ACTIONABLE.has(g.code)
    ? html`<button type="button" class="rs-gap ${g.code}" data-gap="${g.code}"${g.line ? html` data-line="${g.line}"` : ''}>${gapText(g)}</button>`
    : html`<span class="rs-gap ${g.code}">${gapText(g)}</span>`))}</div>` : ''}`;
}

/** 칸의 지도 막대 — 지도 문서면 글 위에 그리고, 아니면 걷는다 */
function drawBar(pane) {
  if (!pane?.scroller || !pane.view) return;
  const old = pane.scroller.querySelector(':scope > .rs-bar');
  const path = pane.view.dataset.docPath || '';
  const map = isMapPath(pane.tab, path) ? mapAt(pane.tab, path) : null;
  if (!map || map.error) {
    old?.remove();
    removeMindmap(pane);
    return;
  }
  const bar = old || document.createElement('div');
  bar.className = 'rs-bar';
  bar.dataset.path = path;
  bar.setAttribute('role', 'region');
  bar.setAttribute('aria-label', t('리서치 지도'));
  setHtml(bar, barHtml(map, pane.tab));
  if (!old) pane.scroller.insertBefore(bar, pane.view);
  if (linkedDocs(map).length) wantAsks(pane);
  if (!mindmapOn()) removeMindmap(pane);
  else {
    drawMindmap(pane, map, {
      link: (target) => {
        const l = linksOf(map).find((x) => x.path === target);
        if (l?.exists) openLink(l);
        else if (l) toast(t('없는 연결입니다 — {path}', { path: target }));
      },
      line: (n) => emit('open', { type: 'doc', path: map.path, line: n }),
      close: () => setMindmap(false),
    });
  }
}

/** 마인드맵을 켜고 끈다 — 모든 지도에 (설정 research_mindmap), 열린 지도 칸은 바로 */
async function setMindmap(on) {
  await saveConfig({ research_mindmap: on });
  for (const tab of S.tabs) for (const p of tab.panes || []) if (p.scroller?.querySelector(':scope > .rs-bar')) drawBar(p);
}

function onBarClick(e) {
  const el = /** @type {HTMLElement} */ (e.target);
  const bar = el.closest('.rs-bar');
  if (!bar) return;
  const map = mapAt(S.tab, bar.dataset.path) || S.tabs.map((tb) => mapAt(tb, bar.dataset.path)).find(Boolean);
  if (!map) return;
  const btn = /** @type {HTMLElement | null} */ (el.closest('button'));
  if (!btn) return;
  if (btn.classList.contains('rs-ask')) {
    const r = btn.getBoundingClientRect();
    showMenu(r.left, r.bottom + 2, [{ header: t('{ai} 에 요청 — 최근에 쓴 터미널에 넣습니다 (Enter 는 누르지 않음)', { ai: aiName() }) }, ...researchMenuItems(map)]);
  } else if (btn.classList.contains('rs-mm-btn')) setMindmap(!mindmapOn());
  else if (btn.classList.contains('rs-links')) linksMenu(map, btn);
  else if (btn.classList.contains('rs-follow')) followMenu(map, btn, S.tab);
  else if (btn.classList.contains('rs-evidence')) evidence(map, btn);
  else if (btn.dataset.gap === 'missing') linksMenu(map, btn, 'missing');
  else if (btn.dataset.gap === 'newer') linksMenu(map, btn, 'newer');
  else if (btn.dataset.gap === 'unlinked') emit('open', { type: 'doc', path: map.path, line: Number(btn.dataset.line) });
}

/** 막대의 '근거 n' — 근거함이 하나면 펼치고, 여럿이면 고르고, 없으면 이 리서치를 지금 리서치로 (근거함을 만든다 — 사람이 누를 때, D220) */
async function evidence(map, btn) {
  const tab = S.tab;
  if (!tab) return;
  await loadClips(tab);
  const boxes = evidenceOf(tab, map).sort((a, b) => b.mtime - a.mtime);
  if (boxes.length === 1) {
    emit('open', { type: 'clips', path: boxes[0].file });
    return;
  }
  if (boxes.length > 1) {
    const r = btn.getBoundingClientRect();
    showMenu(r.left, r.bottom + 2, [{ header: t('이 리서치의 근거함') }, ...boxes.map((b) => ({ label: boxName(b), hint: t('{n}개', { n: b.items.length }),
      action: () => emit('open', { type: 'clips', path: b.file }) }))]);
    return;
  }
  if (tab.readonly) return;
  if (await newBox(tab, t('{name} 근거', { name: mapName(map) }), map.path)) {
    emit('show-panel', 'basket');
    toast(t('지금 리서치: {name} — 담는 것(Alt+C)이 이 리서치의 근거가 됩니다', { name: mapName(map) }));
  }
}

// ---- 상태줄 — 거꾸로 연결 ----------------------------------------------------------------

function backOfView() {
  const v = S.pane?.current;
  if (!S.tab || !v || (v.type !== 'doc' && v.type !== 'code')) return [];
  return backlinksOf(S.tab.research?.maps, v.path);
}

function renderStatus() {
  const btn = $('#lec-st-research');
  if (!btn) return;
  const back = backOfView();
  btn.hidden = !back.length;
  if (!back.length) return;
  btn.querySelector('span').textContent = t('리서치 {n}', { n: back.length });
  btn.title = [t('이 문서를 가리키는 리서치 — 누르면 그 지도로'), ...back.map((b) => `· ${mapName(b.map)}`)].join('\n');
}

function statusMenu() {
  const back = backOfView();
  if (!back.length) return;
  const r = $('#lec-st-research').getBoundingClientRect();
  /** @type {MenuItem[]} */
  const items = [{ header: t('이 문서를 가리키는 리서치') }, ...back.map((b) => ({ label: mapName(b.map), hint: b.map.question || '', tip: b.map.path,
    action: () => emit('open', { type: 'doc', path: b.map.path, line: b.line }) }))];
  showMenu(r.left, r.top - 4 - 32 * Math.min(items.length, 10), items);
}

export function initResearch() {
  on('tree', () => schedule(S.tab));
  // 연결된 것이 생기거나 지워지거나 바뀌면 (자료 파일은 트리를 바꾸지 않는다 — watch.js 의 'touched', 문서는 'changed') 연결 상태를 다시 — 지도가 있는 탭만 서버에 묻는다
  on('touched', (tab) => schedule(tab, 500));
  on('changed', () => schedule(S.tab, 500));
  on('tab', () => { if (S.tab && !S.tab.research) schedule(S.tab, 0); renderStatus(); });
  on('rendered', (pane) => {
    const path = pane?.view?.dataset.docPath || '';
    if (isMapPath(pane.tab, path)) {   // 지도가 바뀌었으면 (Claude 가 고친 뒤 다시 그림) 다시 읽는다
      const known = mapAt(pane.tab, path);
      const f = pane.tab.fileMap.get(path);
      if (!known || (f?.mtime && Math.abs(f.mtime - known.mtime) > 0.001)) schedule(pane.tab, 0);
    }
    drawBar(pane);
    if (pane === S.pane) renderStatus();
  });
  on('view', renderStatus);
  on('pane', renderStatus);
  on('clips', (tab) => { for (const p of tab?.panes || []) if (p.scroller?.querySelector(':scope > .rs-bar')) drawBar(p); });   // 근거 수 (D220)
  on('checked', (tab) => { for (const p of tab?.panes || []) if (p.scroller?.querySelector(':scope > .rs-bar')) drawBar(p); });   // 확인 수 (D236)
  on('research', (tab) => {
    for (const p of tab.panes || []) if (paneShown(p) || p.scroller?.querySelector(':scope > .rs-bar')) drawBar(p);
    if (tab === S.tab) renderStatus();
  });
  document.getElementById('lec-panes').addEventListener('click', onBarClick);
  $('#lec-st-research')?.addEventListener('click', statusMenu);
}
