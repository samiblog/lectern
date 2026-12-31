// 가운데의 객체 창들 (S2): 객체(와 함께 고른 것)마다 창 하나 — 탭으로 늘어선다. 머리(이름·보내기) · '보기' 단추(숫자 키 1~9) · '할 일' 단추 · 폼 · 결과.
// 창의 종류: object(파일 전체는 이름이 없는 것) · grid(값 격자 — 안은 grid.js) · start(새 작업 파일) · result(명령 줄에서 보기만 한 결과 — 파일마다 하나, 다음 결과로 바뀐다).
//
// - 창은 하나만 보이거나 둘 · 넷이 나란히 보인다 (S12 — 자리는 tiles.js). '지금 창'(active)은 늘 하나이고 탭 줄 · 맨 위 줄 · 명령 줄이 그것을 따른다.
// - 파일을 고치는 것은 사람이 폼의 '실행'·할 일 단추를 누르거나 명령 줄에서 Enter 를 칠 때뿐이고, equion 이 자물쇠와 고친 차례로 쓴다.
//   화면이 본 고친 차례를 함께 보내, 그사이 터미널의 Claude 가 고쳤으면 아무것도 하지 않고 알린다 (conflict).
// - 고친 뒤에는 그 파일의 창을 모두 새 내용으로 — 보이는 창은 바로, 가려진 창은 볼 때 (w.dirty).
// - 무엇을 고르고 무엇을 할 수 있는지는 equion 이 보낸다. 여기는 화면 낱말로 그리기만 한다.

import { html, setHtml } from '/static/js/html.js';
import { S, emit } from '/static/js/store.js';
import { showMenu, menuGroups } from '/static/js/ui.js';
import { aiName } from '/static/js/aitool.js';
import { $$, toast, copyText, basename, screenRect } from '/static/js/util.js';
import { showManual } from '/static/js/help.js';
import { t } from '/static/js/i18n.js';
import { defaultColors } from '/static/js/diagramstyles.js';
import { engineInfo, stateOf, call, loadCatalog, loadOutline, itemOf, askPrompt, filesNow, lookAt } from './engine.js';
import { doing, stopDoing, drawWork, longNow } from './work.js';
import { joinNames, aliveNames, parseDo, madeName, worthWindow, shellPath, renamedOf, renameIn } from './data.js';
import { bareView } from './sourcedata.js';
import { blockHtml, viewCount, drawMd, iconOf, inkOf, doAttr } from './blocks.js';
import { copyPanel, fitRow, watchRow } from './panels.js';
import { formBox, runInfo, startContext, openForm, closeForm, markForm, focusForm, readForm, refreshForm, restyleForm, pickValue, onFormInput } from './forms.js';
import { part, save } from './frame.js';
import { drawFiles, markCurrent, prunePick, refreshList, toggleFile, setOpener } from './files.js';
import { attachLine, dropLine } from './cmdline.js';
import { drawOutput, refreshLog, noteOutput, dropLog, setShowAgain } from './output.js';
import { initUndo, drawUndo, undoFile } from './undo.js';
import { initSend, sendOut, gripMenu } from './send.js';
import { initTiles, setTiles, shapeNow, shownWins, takeSeat, leaveSeat, placeWins } from './tiles.js';
import { gridMarkup, drawGrid, gridDraft, gridAct, focusGrid, initGrid, renameGrid } from './grid.js';

const winsBox = () => /** @type {HTMLElement} */ (part('.st-windows'));
const alive = (w) => w.el.isConnected;
const q = (w, sel) => /** @type {any} */ (w.view.querySelector(sel));
const outlineOf = (w) => stateOf(w.tab).outlines.get(w.path);
const revisionOf = (w) => outlineOf(w)?.revision ?? null;
const shownNow = (w) => w.tab === S.tab && shownWins(w.tab).includes(w) && !part('.st-main').closest('[hidden]');
const viewKey = (names) => `view:${joinNames(names)}`;

// ---- 창 만들기 · 고르기 · 닫기 -------------------------------------------------------------

let ids = 0;

function makeWin(tab, kind, path = '', names = []) {
  ids += 1;
  const el = document.createElement('div');
  el.className = 'st-win';
  el.id = `st-win-${ids}`;
  el.tabIndex = -1;
  el.hidden = true;
  el.setAttribute('role', 'tabpanel');
  setHtml(el, kind === 'grid' ? gridMarkup() : html`<div class="eq-view">
    <div class="eq-top"><header class="st-win-head"><span class="eq-kindof"><svg class="ficon" aria-hidden="true"><use href="#i-file"/></svg><span></span></span><h1 class="eq-title"></h1><span class="eq-stale" hidden>${t('낡음')}</span><span class="eq-desc"></span><span class="tb-spacer"></span>
      <button type="button" class="parts-send" data-act="send" draggable="true" title="${t('보이는 결과를 보고서로 보냅니다 — 누르면 보낼 곳, 끌면 옆의 보고서에 놓은 자리로')}">${t('문서로 보내기…')}</button>
      <button type="button" class="parts-send" data-act="copy" title="${t('보이는 결과를 Markdown 으로 복사합니다')}">${t('복사')}</button></header>
      <div class="eq-bar" hidden></div></div>
    <div class="eq-notice" role="status" hidden></div>
    <div class="eq-before" hidden></div>
    <form class="eq-form" hidden autocomplete="off"></form>
    <div class="eq-after" hidden></div>
    <p class="eq-cmd" hidden></p>
    <div class="eq-out"></div>
    <div class="eq-tail" hidden></div>
  </div>`);
  winsBox().append(el);
  watchTop(el);
  return {
    id: ids, tab, kind, path, names, el, view: el.querySelector('.eq-view'), title: '',
    drawn: false, drawing: null, dirty: '', running: false, peek: false, seq: 0, screen: null, shown: '', into: '', md: '', facts: null, lead: null,
    form: null, formSeq: 0, lastSent: '', values: {}, touched: false, runNote: '', liveTimer: 0,
  };
}

/** 창 위에 붙어 있는 머리(이름 · 보기 · 할 일)의 높이 — 그 아래로 초점과 차트 미리보기가 숨지 않게 (studio.css 의 --eq-top) */
const tops = new ResizeObserver((list) => {
  for (const { target } of list) {
    const win = /** @type {HTMLElement | null} */ (target.closest('.st-win'));
    const h = /** @type {HTMLElement} */ (target).offsetHeight;
    if (win && h) win.style.setProperty('--eq-top', `${h}px`);
  }
});
function watchTop(el) {
  const top = el.querySelector('.eq-top');
  if (top) tops.observe(top);
}

const findWin = (tab, kind, path, names = []) => stateOf(tab).wins.find((w) => w.kind === kind && w.path === path && joinNames(w.names) === joinNames(names));

/** 지금 창 오른쪽에 넣는다 */
function addWin(tab, w) {
  const st = stateOf(tab);
  const at = st.wins.indexOf(st.active);
  st.wins.splice(at < 0 ? st.wins.length : at + 1, 0, w);
  return w;
}

/** 미리보기 창의 자리에 새 창을 — 탭의 순번과 나란히 놓은 칸이 그대로다 (S16). 폼을 열면 남는 창이 되므로 버릴 것이 없다 */
function swapWin(tab, old, w) {
  const st = stateOf(tab);
  st.wins[st.wins.indexOf(old)] = w;
  st.view = st.view.map((x) => (x === old ? w : x));
  if (st.active === old) st.active = w;
  clearTimeout(old.liveTimer);
  old.el.remove();
  return w;
}

/** 고르느라 미리보기가 지금 창이 되었다 — '지금 창 옆에' 는 그 앞에 보던 창의 옆이다 (S16) */
function backBeforePeek(tab, path, names) {
  const st = stateOf(tab);
  const w = st.active;
  const was = st.before;
  if (!w?.peek || w.path !== path || joinNames(w.names) !== joinNames(names) || !was || !st.wins.includes(was)) return;
  const there = st.view.includes(was);
  st.view = st.view.map((x) => (x === w ? (there ? null : was) : x));
  st.active = was;
}

/** 미리보기 창을 남는 창으로 (S16) */
function keepWin(w) {
  if (!w.peek) return;
  w.peek = false;
  if (w.tab === S.tab) drawTabs();
  save(w.tab);
}

/** 창 하나를 앞으로. focus: 창에 초점 (명령 줄에서 온 것이면 초점은 줄에). side: 지금 창은 두고 옆자리에 (S12) */
export function activate(tab, w, { focus = true, side = false } = {}) {
  const st = stateOf(tab);
  if (w?.peek && st.active && !st.active.peek) st.before = st.active;
  if (w) takeSeat(st, w, side);
  st.active = w;
  if (tab !== S.tab) return Promise.resolve();
  showActive();
  save(tab);
  if (focus && w) focusWin(w);
  drawBeside(tab, w);
  return w && (!w.drawn || w.dirty) ? draw(w) : Promise.resolve();
}

/** 나란히 보이는 다른 창 가운데 아직 그리지 않았거나 내용이 바뀐 것 */
function drawBeside(tab, but = null) {
  for (const w of shownWins(tab)) if (w !== but && (!w.drawn || w.dirty) && !w.running) draw(w);
}

/** 나란히 놓인 창을 누르거나 초점이 그리로 갔다 — 그 창이 지금 창 (다시 그리지 않는다) */
function lookTo(w) {
  const st = stateOf(w.tab);
  if (w.tab !== S.tab || st.active === w || !shownWins(w.tab).includes(w)) return;
  st.active = w;
  around();
  save(w.tab);
}

/** 창에 초점 — 값 격자는 칸들에 */
export function focusWin(w) {
  if (w.kind === 'grid' && w.grid) focusGrid(w);
  else w.el.focus({ preventScroll: true });
}

/** 지금 탭의 보일 창만 보이게 하고 둘레를 맞춘다 */
export function showActive() {
  drawEmpty(!!S.tab && !activeWin());
  around();
}

/** 창의 자리와 둘레(탭 줄 · 맨 위 줄 · 목록의 강조 · 기록 · 명령 줄)를 지금 창에 */
function around() {
  const st = S.tab ? stateOf(S.tab) : null;
  const w = st?.active || null;
  placeWins();
  drawTabs();
  drawTop();
  markCurrent();
  syncLine();
  drawOutput();
  if (w?.path && !st.logs.get(w.path)?.past) refreshLog(S.tab, w.path);
}

function drawEmpty(on) {
  let box = winsBox().querySelector('.st-empty');
  if (!on) { box?.remove(); return; }
  if (!box) {
    box = document.createElement('div');
    box.className = 'st-empty';
    winsBox().append(box);
  }
  setHtml(box, engineInfo().ready
    ? html`<p>${t('왼쪽에서 객체를 누르면 여기 보입니다. 두 번 누르면 창으로 남습니다.')}</p><p><button type="button" class="parts-send" data-act="new">${t('새 작업 파일')}</button></p>`
    : html`<p>${engineInfo().problem || t('equion 을 찾는 중입니다…')}</p>`);
}

const titleOf = (w) => {
  if (w.kind === 'start') return t('새 작업 파일');
  if (w.kind === 'result') return t('결과');
  const names = !w.names.length ? basename(w.path).replace(/\.equion$/i, '')
    : w.names.length > 3 ? t('{names} 외 {n}', { names: w.names.slice(0, 2).join(' · '), n: w.names.length - 2 }) : w.names.join(' · ');
  return w.kind === 'grid' ? t('{names} — 값', { names }) : names;
};
const iconFor = (w) => (w.kind === 'start' ? 'i-plus' : w.kind === 'result' ? 'i-play' : w.kind === 'grid' ? 'i-table' : !w.names.length ? 'i-file' : w.names.length > 1 ? 'i-group' : iconOf(itemOf(w.tab, w.path, w.names[0])?.icon));
const staleOf = (w) => w.kind === 'object' && w.names.length === 1 && !!itemOf(w.tab, w.path, w.names[0])?.stale;

function drawTabs() {
  const box = part('.st-tabs');
  const st = S.tab ? stateOf(S.tab) : null;
  const wins = st?.wins || [];
  const seen = S.tab && shapeNow() ? shownWins() : [];   // 나란히 보이는 창의 탭
  const many = new Set(wins.filter((w) => w.path).map((w) => w.path)).size > 1;   // 파일이 여럿이면 어느 파일인지도
  const held = box.contains(document.activeElement);
  setHtml(box, wins.map((w) => html`<div class="st-tab${w === st.active ? ' active' : seen.includes(w) ? ' seen' : ''}${staleOf(w) ? ' stale' : ''}${w.peek ? ' peek' : ''}" data-win="${w.id}" title="${[w.path, w.names.join(' · '), staleOf(w) ? t('낡음 — 다시 하면 맞습니다') : '', gridDraft(w) ? t('저장하지 않은 칸 {n}개', { n: gridDraft(w) }) : ''].filter(Boolean).join('\n')}"><button type="button" role="tab" aria-selected="${w === st.active ? 'true' : 'false'}" aria-controls="${w.el.id}" tabindex="${w === st.active ? '0' : '-1'}"><svg class="ficon ${inkOf(iconFor(w))}" aria-hidden="true"><use href="#${iconFor(w)}"/></svg><span>${titleOf(w)}${many && w.path && (w.names.length || w.kind === 'result') ? html`<small> ${basename(w.path).replace(/\.equion$/i, '')}</small>` : ''}</span>${gridDraft(w) ? html`<i class="st-unsaved" aria-label="${t('저장하지 않음')}">●</i>` : ''}</button><button type="button" class="st-tab-x" data-close tabindex="-1" title="${t('닫기 (Ctrl+W)')}" aria-label="${t('닫기')}">×</button></div>`));
  box.hidden = !wins.length;
  const tabEl = /** @type {HTMLElement | null} */ (box.querySelector('.st-tab.active'));
  tabEl?.scrollIntoView({ block: 'nearest', inline: 'nearest' });
  if (held) /** @type {HTMLElement | null} */ (tabEl?.querySelector('[role=tab]'))?.focus({ preventScroll: true });
}

/** 맨 위 줄 — 할 일 메뉴와 지금 파일의 상태 한 줄 */
/** 맨 위 줄에서 고른 할 일 — 지금 파일의 창에서 (폼이면 거기 펼치고, 바로 하는 것이면 거기 결과가 나온다) */
const topDo = (act) => { const w = activeWin(); if (w?.path && act) openWin(w.tab, w.path, [], { act }); };

/** 낡은 결과 (S13) — 무엇이 왜 낡았는지와 모두 다시 계산. 고르면 그 객체를 연다 */
function staleMenu(b) {
  const w = activeWin();
  const list = w?.path ? stateOf(w.tab).outlines.get(w.path)?.stale || [] : [];
  if (!list.length) return;
  const { tab, path } = w;
  const r = screenRect(b);
  showMenu(r.left, r.bottom + 2, menuGroups(
    tab.readonly ? [] : [{ label: t('모두 다시 계산 ({n})', { n: list.length }), tip: t('처음 계산할 때의 방법과 표본 그대로, 앞의 것부터 — 되돌리기 한 걸음'), action: () => topDo({ run: 'refresh', values: {} }) }],
    [{ header: t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다') }, ...list.slice(0, 12).map((x) => ({ label: x.scenario ? `${x.object} · ${x.scenario}` : x.object, tip: x.detail || '', action: () => openWin(tab, path, [x.object]) })),
      ...(list.length > 12 ? [{ header: t('외 {n}', { n: list.length - 12 }) }] : [])],
  ));
}

function drawTop() {
  const st = S.tab ? stateOf(S.tab) : null;
  const w = st?.active;
  const o = w?.path ? st.outlines.get(w.path) : null;
  const say = part('.st-state');
  setHtml(say, o?.parts?.length ? o.parts.map((x, i) => html`${i ? ' · ' : ''}${x.do ? html`<button type="button" class="st-part" data-do="${doAttr(x.do)}" title="${x.tip || ''}">${x.text}</button>` : x.text}`)
    : html`${o?.head || w?.path || ''}`);   // 고칠 수 있는 조각은 단추로 (S13) — 무엇이 그런지는 equion 이 보낸다
  say.title = o?.head || '';
  const old = part('.st-old');
  const n = o?.stale?.length || 0;
  old.hidden = !n;
  old.textContent = n ? t('낡은 결과 {n}', { n }) : '';
  setHtml(part('.st-groups'), (w?.path ? st.catalog?.groups || [] : []).map((g) => html`<button type="button" class="parts-send eq-group" data-group="${g}" aria-haspopup="menu">${g}</button>`));
  part('.st-top [data-act=new]').disabled = !engineInfo().ready || !S.tab || S.tab.readonly;
  drawUndo();
  drawWork();
}

/** 창을 닫는다. 적던 폼이 있으면 묻지 않고 닫는다 — 폼은 실행하기 전에는 아무것도 바꾸지 않는다. 값 격자에 저장하지 않은 칸이 있으면 묻는다 */
export function closeWin(w, { focus = true } = {}) {
  const st = stateOf(w.tab);
  const i = st.wins.indexOf(w);
  if (i < 0) return;
  const n = gridDraft(w);
  if (n && !window.confirm(t('{name} 에 저장하지 않은 칸이 {n}개 있습니다. 버리고 닫을까요?', { name: titleOf(w), n }))) return;
  st.wins.splice(i, 1);
  if (n) emit('unsaved');
  clearTimeout(w.liveTimer);
  w.el.remove();
  const was = st.active === w;
  if (was) st.active = null;
  const next = leaveSeat(st, w, i);
  if (was) st.active = next;
  save(w.tab);
  if (w.tab !== S.tab) return;
  if (was && next) { activate(w.tab, next, { focus }); return; }
  showActive();
  drawBeside(w.tab);
}

/** 다음·이전 창 (Ctrl+Tab), 순번의 창 (Alt+1~9) */
export function stepWin(dir) {
  const st = S.tab ? stateOf(S.tab) : null;
  if (!st || st.wins.length < 2) return;
  activate(S.tab, st.wins[(st.wins.indexOf(st.active) + dir + st.wins.length) % st.wins.length]);
}
export function nthWin(n) {
  const st = S.tab ? stateOf(S.tab) : null;
  const w = n === 9 ? st?.wins.at(-1) : st?.wins[n - 1];
  if (w) activate(S.tab, w);
}
export const activeWin = () => (S.tab ? stateOf(S.tab).active : null);

/**
 * 파일(과 그 안의 이름들)을 창으로 연다 — 있으면 그 창으로
 * @param {any} tab
 * @param {string} path
 * @param {string[]} [names] 볼 것 (비면 파일 전체)
 * @param {{act?: any, focus?: boolean, side?: boolean, peek?: boolean}} [options] peek: 미리보기로 (S16). act: 연 뒤에 할 일 — 화면 자료의 명령. side: 지금 창 옆에 — 하나만 보이면 좌우로 나눈다 (S12)
 */
export async function openWin(tab, path, names = [], { act = null, focus = true, side = false, peek = false } = {}) {
  if (side) backBeforePeek(tab, path, names);
  if (side && !stateOf(tab).layout.tiles && stateOf(tab).active) setTiles('cols', tab);
  if (Array.isArray(act?.grid)) return openGrid(tab, path, act.grid, { focus, side });
  return showWin(tab, 'object', path, names, { act, focus, side, peek });
}

/** 값 격자의 창 (S6) — names 가 비면 파일의 시리즈 모두 */
export const openGrid = (tab, path, names = [], { focus = true, side = false } = {}) => showWin(tab, 'grid', path, names.filter((n) => typeof n === 'string'), { focus, side });

async function showWin(tab, kind, path, names, { act = null, focus = true, side = false, peek = false } = {}) {
  let w = findWin(tab, kind, path, names);
  if (w && !peek) keepWin(w);
  if (!w) {
    w = makeWin(tab, kind, path, names);
    w.peek = peek;
    const old = peek ? stateOf(tab).wins.find((x) => x.peek) : null;
    if (old) swapWin(tab, old, w); else addWin(tab, w);
  }
  toggleFile(tab, path, true);
  const drawn = activate(tab, w, { focus, side });
  const start = stateOf(tab).wins.find((x) => x.kind === 'start' && !x.touched && !x.running);
  if (start) closeWin(start);   // 손대지 않은 '새 작업 파일' 은 자리를 비킨다
  await drawn;
  if (act && alive(w)) await doVerb(w, act);
  return w;
}

/** 문서의 출처에서 (S5) — 그 객체의 창에 그 보기를. 단추에 없는 보기(명령 줄에서 친 것 등)는 결과 창에 */
export async function openView(tab, path, names, view) {
  const w = await openWin(tab, path, names);
  if (!alive(w)) return;
  const { items = [] } = await call(tab, 'verbs', { path, names });
  const verb = items.find((x) => x.changes === false && x.do?.run && bareView(x.command) === view);
  if (verb && verb.id === w.into) return;   // 첫 보기 — 이미 보인다
  if (verb) { await runInto(w, verb.id, verb.do); return; }
  const now = await lookAt(tab, (await filesNow(tab)).find((f) => f.path === path) || { path }, view);
  await putResult(resultWin(tab, path), { md: now.lines.join('\n'), command: view }, '');
}

/** 새 작업 파일의 창 (시작 화면) */
export function openStart({ focus = true } = {}) {
  const tab = S.tab;
  if (!tab) return;
  const w = stateOf(tab).wins.find((x) => x.kind === 'start') || addWin(tab, makeWin(tab, 'start'));
  activate(tab, w, { focus });
}

/** 켤 때 — 지난번에 열어 둔 창들 (그리는 것은 볼 때) */
export function restoreWins(tab) {
  const st = stateOf(tab);
  if (st.restored) return;
  st.restored = true;
  for (const v of tab.ext?.windows || []) {
    const kind = v.grid ? 'grid' : 'object';
    if (!findWin(tab, kind, v.path, v.names)) st.wins.push(Object.assign(makeWin(tab, kind, v.path, v.names), { peek: !!v.peek }));
  }
  st.active = st.wins[tab.ext?.active || 0] || st.wins[0] || null;
  st.view = (tab.ext?.view || []).map((/** @type {number} */ i) => st.wins[i] ?? null);
  if (st.active) takeSeat(st, st.active);
}

// ---- 그리기 ---------------------------------------------------------------------------

/** 창의 이름에서 없어진 것을 뺀다. 그래서 다른 창과 같아지면(파일 전체의 창 등) 이 창은 닫고 그 창을 준다 */
function keepNames(w) {
  w.names = aliveNames(w.names, outlineOf(w)?.sections);
  const same = stateOf(w.tab).wins.find((x) => x !== w && x.kind === w.kind && x.path === w.path && joinNames(x.names) === joinNames(w.names));
  if (!same || w.kind !== 'object') return w;
  closeWin(w, { focus: w.el.contains(document.activeElement) });
  return same;
}

/** 창 하나를 (새 내용으로) 그린다 — 한 창은 한 번에 하나씩. 그리는 사이 또 바뀌었으면(w.dirty) 끝난 뒤 한 번 더 */
function draw(w) {
  w.drawing ??= (async () => {
    const wait = t('앞의 계산이 끝나면 보입니다');
    const slow = window.setTimeout(() => { if (alive(w) && !w.shown && longNow(w.tab)) notice(w, wait); }, 700);
    try {
      do await drawNow(w); while (w.dirty && w.drawn && shownNow(w) && !w.running);
    } finally {
      clearTimeout(slow);
      if (q(w, '.eq-notice')?.textContent === wait) notice(w, '');
      w.drawing = null;
    }
  })();
  return w.drawing;
}

async function drawNow(w) {
  if (w.kind === 'start') { await drawStart(w); return; }
  const why = w.dirty;
  w.dirty = '';
  if (w.kind === 'result') return;
  const { tab, path } = w;
  try {
    if (!engineInfo().ready) throw Object.assign(new Error(engineInfo().problem || t('equion 이 없습니다')), { kind: 'missing' });
    if (!stateOf(tab).catalog) { await loadCatalog(tab); if (shownNow(w)) drawTop(); }
    const o = outlineOf(w) || await loadOutline(tab, path);
    if (!alive(w)) return;
    if (w.kind === 'grid') {
      const held = document.activeElement === w.el;
      drawHead(w);
      await drawGrid(w, why);
      if (shownNow(w)) { drawTop(); drawTabs(); drawFiles(); }
      if (held && document.activeElement === w.el) focusGrid(w);
      return;
    }
    const lost = w.names.filter((n) => !aliveNames([n], o.sections).length);
    if (lost.length) {
      const why = t('이 파일에 없는 이름입니다: {names} — 지웠거나 이름이 바뀌었습니다', { names: lost.join(', ') });
      if (w.form && w.touched && lost.length === w.names.length) {   // 적던 폼이 있는 창은 닫지 않는다 — 실행하면 그 이름으로 다시 생긴다
        if (shownNow(w)) { drawTop(); drawTabs(); drawFiles(); }
        await refreshForm(w, '', o.revision);
        if (alive(w)) notice(w, why);
        return;
      }
      const same = keepNames(w);
      if (same !== w) { await activate(tab, same, { focus: false }); notice(same, why); return; }
    }
    const first = !w.shown;
    w.drawn = true;
    if (shownNow(w)) { drawTop(); drawTabs(); drawFiles(); }
    if (w.form && !first) refreshForm(w, '', o.revision);
    await drawObject(w, { view: first ? true : !w.shown.startsWith('view:') ? false : lost.length ? true : 'again' });
    if (lost.length) notice(w, t('이 파일에 없는 이름입니다: {names} — 지웠거나 이름이 바뀌었습니다', { names: lost.join(', ') }));
    else if (why === 'other') notice(w, t('그사이 파일이 바뀌어 다시 읽었습니다 (고친 차례 {n})', { n: o.revision }));
    showPending(w);
  } catch (e) {
    showError(w, e);
    if (/** @type {any} */ (e).kind !== 'input') w.drawn = false;   // 다시 볼 때 다시 그린다
  }
}

/** 화면의 첫 글 '**종류 이름** — 설명.' — 창 머리에 종류의 표지와 한 줄 설명으로 나눠 놓는다 (S15) */
const LEAD = /^\s*\*\*([^*\n]+)\*\*\s*(?:—\s*)?/;
function leadOf(b, name) {
  if (!b) return null;
  const what = LEAD.exec(b.md)[1].trim();
  const kind = name && what.endsWith(name) ? what.slice(0, -name.length).trim() : what;
  return { kind: what === name ? '' : kind, text: b.md.replace(LEAD, '').replace(/[*`]/g, '').replace(/\s+/g, ' ').replace(/\.\s*$/, '').trim() };
}

/**
 * 창의 화면을 그린다. view: true 는 첫 보기까지, false 는 머리와 단추만(결과는 그대로), 'again' 은 눌러 둔 보기를 다시
 * @param {any} w
 * @param {{view?: boolean | 'again'}} [options]
 */
async function drawObject(w, { view = true } = {}) {
  const { names } = w;
  w.seq += 1;
  const { seq } = w;
  const screen = await call(w.tab, 'screen', { name: 'object', context: { path: w.path, names } });
  if (!alive(w) || w.names !== names) return;
  const blocks = screen.blocks || [];
  const at = blocks.findIndex((b) => b.id === 'view');
  const top = at < 0 ? blocks : blocks.slice(0, at);
  const tail = at < 0 ? [] : blocks.slice(at + 1);
  w.screen = screen;
  const isLead = (b) => b.type === 'md' && LEAD.test(b.md || '');
  w.lead = leadOf(top.find(isLead), w.names.length === 1 ? screen.title : '');
  const items = top.flatMap((b) => (b.type === 'buttons' ? b.items || [] : []));
  const first = items.find((x) => x.into === 'view' && x.primary) || items.find((x) => x.into === 'view');
  let n = 0;
  for (const [sel, list] of /** @type {[string, any[]][]} */ ([['.eq-bar', top.filter((b) => b.type === 'buttons')], ['.eq-before', top.filter((b) => b.type !== 'buttons' && !isLead(b))], ['.eq-tail', tail]])) {
    const box = q(w, sel);
    setHtml(box, list.map((b) => { const markup = blockHtml(b, true, n); n += viewCount(b); return markup; }));
    box.hidden = !list.length;
  }
  for (const row of $$('.eq-verbs .eq-button-row', w.view)) watchRow(row);
  drawHead(w);
  const pressed = view === 'again' && w.into !== first?.id ? items.find((x) => x.id === w.into && x.into === 'view') : null;
  if (pressed) await runInto(w, pressed.id, pressed.do, { quiet: true });
  else if (view && seq === w.seq) {
    w.into = first?.id || '';
    w.shown = viewKey(names);
    await drawOut(w, at < 0 ? '' : String(blocks[at].md || ''), '', { facts: blocks[at]?.facts });
  }
  markInto(w);
}

function drawHead(w) {
  w.title = (w.kind === 'object' && w.names.length <= 1 && w.screen?.title) || titleOf(w);
  q(w, '.eq-title').textContent = w.title;
  const icon = iconFor(w);
  q(w, '.st-win-head use').setAttribute('href', `#${icon}`);
  q(w, '.eq-kindof').className = `eq-kindof ${inkOf(icon)}`;
  if (w.kind === 'grid') return;
  q(w, '.eq-kindof span').textContent = w.kind === 'object' ? (w.names.length ? w.lead?.kind || '' : t('작업 파일')) : '';
  const about = q(w, '.eq-desc');
  about.textContent = w.kind === 'object' && w.names.length < 2 ? w.lead?.text || '' : '';   // 여럿이면 이름이 이미 제목에 있다
  about.title = about.textContent;
  const stale = q(w, '.st-win-head .eq-stale');
  stale.hidden = !staleOf(w);
  stale.title = t('추정·풀이 뒤에 식이나 자료가 바뀌었습니다 — 다시 하면 맞습니다');
  for (const act of ['send', 'copy']) q(w, `.st-win-head [data-act=${act}]`).hidden = w.kind === 'start';
}

/** 지금 보이는 보기의 단추를 눌린 모양으로 */
function markInto(w) {
  for (const b of $$('[data-into]', w.view)) {
    const on = b.dataset.vid === w.into;
    b.classList.toggle('on', on);
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
  }
  markForm(w);
  for (const row of $$('.eq-verbs.views .eq-button-row', w.view)) fitRow(row);   // 보고 있는 것은 '더 보기' 뒤에 있지 않게
}

/** '더 보기' — 줄에 들지 않은 보기나 할 일 */
function moreMenu(button) {
  const row = button.parentElement;
  const hid = /** @type {HTMLElement[]} */ ($$(':scope > .over', row));
  const r = screenRect(button);
  showMenu(r.left, r.bottom + 2, hid.map((b) => ({ label: b.lastChild.textContent, hint: b.querySelector('kbd')?.textContent || '', tip: b.title, action: () => b.click() })));
}

/** 결과 md 를 결과 자리에. typed: 명령 줄에서 친 글, command: 터미널에서 같은 일을 하는 명령, view: 같은 표를 다시 보는 명령 (고친 명령의 결과에 equion 이 준다 — est → show, solve → solution), facts: 앞글 대신 보일 짝들 */
async function drawOut(w, md, command, { typed = '', view = '', facts = null } = {}) {
  w.md = md;
  w.facts = Array.isArray(facts) ? facts.filter((f) => typeof f?.label === 'string' && typeof f.value === 'string') : null;
  w.seeing = view;   // 보낼 때 이을 보기 — 고친 명령의 결과면 equion 이 준 것
  w.command = command || '';   // 보낼 때 다시 볼 명령을 찾는 데 (S5)
  w.rev = revisionOf(w);
  const cmd = q(w, '.eq-cmd');
  cmd.hidden = !command && !typed;
  if (!cmd.hidden) setHtml(cmd, [typed ? html`<span class="eq-typed"><b>›</b> <code>${typed}</code></span>` : '', command ? html`${t('같은 일을 터미널에서:')} <code>equion ${shellPath(w.path)} ${command}</code>` : '']);
  notice(w, '');
  q(w, '.eq-out').classList.toggle('own', w.shown.startsWith('view:'));
  await paint(w);
}
const paint = (w) => drawMd(q(w, '.eq-out'), w.md, { tab: w.tab, path: w.path, panels: true, facts: w.facts });

/** 결과가 창 아래로 밀려 있으면(폼·단추가 길 때) 보이게 올린다 */
function showOut(w) {
  const cmd = q(w, '.eq-cmd');
  const el = cmd.hidden ? q(w, '.eq-out') : cmd;
  const bar = q(w, '.eq-top').offsetHeight;
  const top = el.getBoundingClientRect().top - w.el.getBoundingClientRect().top;
  if (top < bar || top > w.el.clientHeight * 0.5) w.el.scrollTop += top - bar - 8;
}

function notice(w, text, more = null) {
  const box = q(w, '.eq-notice');
  box.hidden = !text;
  box.classList.toggle('bad', !!more?.bad);
  const buttons = more?.buttons || (more?.button ? [more.button] : []);
  setHtml(box, text ? [html`<span>${text}</span>`, ...buttons.map((b) => (b.do ? html` <button type="button" class="text-btn" data-do="${doAttr(b.do)}">${b.label}</button>`
    : html` <button type="button" class="text-btn" data-act="${b.act}">${b.label}</button>`))] : '');
}

function showError(w, e) {
  if (!alive(w)) return;
  const err = /** @type {any} */ (e);
  const kind = err.kind || 'internal';
  drawHead(w);
  if (kind === 'cancelled') { toast(err.message); return; }   // 사람이 그만둔 것 — 잘못이 아니다 (S9)
  if (kind === 'conflict') notice(w, err.message, { bad: true, button: { act: 'reload', label: t('다시 읽기') } });
  else if (kind === 'gone' || kind === 'busy') notice(w, err.message, { bad: true, button: { act: 'retry', label: t('다시 하기') } });
  else notice(w, err.message || String(e), { bad: true });
}

/** 새로 만든 파일을 열면 equion 이 남긴 알림 (예: 따라하기 1 열기) */
function showPending(w) {
  const st = stateOf(w.tab);
  if (!st.pending || st.pending.path !== w.path) return;
  const n = st.pending.notice || {};
  st.pending = null;
  notice(w, n.text || '', n.do ? { button: { label: n.label || t('열기'), do: n.do } } : null);
}

// ---- 파일이 바뀌었다 -------------------------------------------------------------------

/** 그 파일의 창을 새 내용으로 — 보이는 창은 바로, 가려진 창은 볼 때. from: 'own' 은 여기서 한 일, 'undo' 는 여기서 되돌린 일(S8 — 적던 폼이 있는 창은 닫지 않는다), 'other' 는 밖(터미널의 Claude 등)에서 */
async function refreshWins(tab, path, from, skip = null) {
  const sections = stateOf(tab).outlines.get(path)?.sections;
  for (const w of stateOf(tab).wins.filter((x) => x.path === path && (x.kind === 'object' || x.kind === 'grid') && x !== skip)) {
    const gone = w.kind === 'object' && w.names.length > 0 && !aliveNames(w.names, sections).length;
    if (gone && (from === 'own' || (from === 'undo' && !(w.form && w.touched)))) { closeWin(w, { focus: false }); continue; }   // 여기서 지운 객체의 창
    w.dirty = w.dirty === 'other' || from === 'other' ? 'other' : 'own';
  }
  if (tab !== S.tab) return;
  drawTop();
  drawTabs();
  await Promise.all(shownWins(tab).filter((w) => w.dirty && w.drawn && !w.running).map(draw));
}

/** 이름이 바뀌었다 — 열어 둔 창과 고른 것도 새 이름으로 (그러지 않으면 '없는 이름' 이라며 닫힌다) */
function moveNames(tab, path, pairs) {
  if (!pairs.length) return;
  const st = stateOf(tab);
  for (const w of st.wins) {
    if (w.path !== path) continue;
    w.names = renameIn(w.names, pairs);
    if (w.grid) renameGrid(w.grid, pairs);
  }
  if (st.pick.path === path) st.pick = { ...st.pick, names: renameIn(st.pick.names, pairs), anchor: st.pick.anchor && renameIn([st.pick.anchor], pairs)[0] };
  save(tab);
}

/** 고친 뒤 — 객체 목록과 창들을 새 내용으로 */
async function applied(tab, path, skip = null, from = 'own') {
  await loadOutline(tab, path);
  stateOf(tab).moved?.delete(path);
  prunePick(tab, path);
  if (tab === S.tab) drawFiles();
  await refreshWins(tab, path, from, skip);
}

/** 값 격자가 저장했다 (S6) — 기록에 한 줄, 다른 창들을 새 내용으로, 다시 해야 맞는 결과를 알린다 (다시 하는 것은 사람이) */
async function gridSaved(w, r) {
  const { tab, path } = w;
  noteOutput(tab, path, { cmd: r.command, summary: r.summary || '', md: r.md || '', changed: !!r.changed });
  if (r.changed) await applied(tab, path);
  if (!alive(w)) return;
  const stale = [...new Set((r.data?.stale || []).map((x) => x.object))].filter((n) => typeof n === 'string');
  notice(w, [r.changed ? t('저장했습니다 — {summary}', { summary: r.summary || '' }) : t('파일의 값과 같아 고칠 것이 없습니다'),
    stale.length ? t('이 값을 쓴 결과가 낡았습니다. 다시 하면 맞습니다:') : ''].filter(Boolean).join(' · '),
  { buttons: stale.slice(0, 6).map((n) => ({ label: n, do: { object: { names: [n] } } })) });
}

/** 감시가 알림: 밖에서 고쳤다 (files.js 가 객체 목록을 다시 읽은 뒤) */
async function changedOutside(tab, path) {
  refreshLog(tab, path);
  await refreshWins(tab, path, 'other');
}

function goneOutside(tab, path) {
  dropLog(tab, path);
  for (const w of stateOf(tab).wins.filter((x) => x.path === path)) notice(w, t('파일이 없어졌습니다 — 옮겼거나 지웠을 수 있습니다'), { bad: true, button: { act: 'close', label: t('창 닫기') } });
}

// ---- 하기 ----------------------------------------------------------------------------

/**
 * 끝난 일 하나를 화면에 — 기록에 한 줄, 고쳤으면 목록과 창들. 객체를 만들거나 고쳤으면 그 객체의 창에, 아니면 시킨 창(w)에, 명령 줄이면
 * 볼 만한 것만 결과 창에 보인다
 * @param {any} tab
 * @param {string} path
 * @param {any} r equion 의 답 (md · command · summary · changed · data)
 * @param {{w?: any, typed?: string}} [options]
 */
async function finish(tab, path, r, { w = null, typed = '' } = {}) {
  noteOutput(tab, path, { cmd: r.command || typed, typed, summary: r.summary || r.title || '', md: r.md || '', changed: !!r.changed, view: r.view || '' });
  const moved = renamedOf(r);
  moveNames(tab, path, moved);
  if (moved.length && w?.form) closeForm(w);   // 옛 이름을 적어 둔 폼 — 그대로 두면 없는 이름이라고 한다
  if (r.changed) await applied(tab, path, w);
  const made = madeName(r, stateOf(tab).outlines.get(path)?.sections);
  if (made && !(w && w.names.length === 1 && w.names[0] === made)) {
    if (w?.form) { w.touched = false; closeForm(w); }
    if (w) w.dirty = 'own';
    const nw = await openWin(tab, path, [made], { focus: !typed });
    if (alive(nw) && r.md && nw.md.trim() !== r.md.trim()) await putResult(nw, r, typed);   // 첫 보기와 다른 결과 (풀이 등)
    return;
  }
  if (w && r.changed) {   // 보던 것을 지웠으면 파일 전체의 창으로
    const kept = keepNames(w);
    if (kept !== w) { await activate(tab, kept, { focus: false }); await putResult(kept, r, typed); return; }
  }
  if (w) {
    await putResult(w, r, typed);
    if (r.changed && alive(w)) {
      if (w.form) {
        if (w.values) delete w.values['h:base'];   // 연 때의 모양의 지문 — 방금 여기서 고친 것을 '그사이 바뀌었다'고 하지 않게 새로 받는다
        refreshForm(w, '', revisionOf(w));
      }
      await drawObject(w, { view: false });
      if (shownNow(w)) drawTabs();
    }
    return;
  }
  if (worthWindow(r)) await putResult(resultWin(tab, path), r, typed);
  else if (stateOf(tab).layout.outputOff) toast(r.summary || t('끝났습니다'));
}

async function putResult(w, r, typed) {
  w.shown = `run:${r.command || typed}`;
  w.into = '';
  w.seq += 1;
  await drawOut(w, r.md || '', r.command, { typed, view: r.view || '', facts: r.facts });
  markInto(w);
  if (shownNow(w)) showOut(w);
}

/** 명령 줄의 결과를 보이는 창 — 파일마다 하나 */
function resultWin(tab, path) {
  let w = findWin(tab, 'result', path);
  if (!w) {
    w = addWin(tab, makeWin(tab, 'result', path));
    w.drawn = true;
  }
  drawHead(w);
  activate(tab, w, { focus: false, side: true });   // 나란히 볼 때는 보던 창 옆에
  return w;
}

/** '보기' 단추 — 결과 자리만 바꾼다 (파일은 바꾸지 않으니 고친 차례를 보내지 않는다) */
async function runInto(w, id, cmd, { quiet = false } = {}) {
  const { names } = w;
  w.seq += 1;
  const { seq } = w;
  try {
    const label = (w.screen?.blocks || []).flatMap((b) => (b.type === 'buttons' ? b.items || [] : [])).find((x) => x.id === id)?.label || cmd.run;
    const r = await doing(w.tab, { key: w, label: `${titleOf(w)} — ${label}` }, (work) => call(w.tab, 'run', { path: w.path, action: cmd.run, values: cmd.values || {}, context: { names: w.names } }, work));   // names: 머리에 이미 보이는 것은 짝에서 뺀다
    if (!alive(w) || seq !== w.seq) return;   // 그사이 다른 것을 눌렀다
    w.into = id;
    w.shown = viewKey(names);
    if (!quiet) noteOutput(w.tab, w.path, { cmd: r.command || cmd.run, summary: r.summary || r.title || '', md: r.md || '', changed: !!r.changed });
    await drawOut(w, r.md, r.command, { facts: r.facts });
    markInto(w);
    if (r.changed) await applied(w.tab, w.path, w);
    if (!quiet && shownNow(w)) showOut(w);
  } catch (e) {
    showError(w, e);
  }
}

/** 숫자 키 — 그 순번의 보기 */
export function nthView(n) {
  const b = /** @type {HTMLElement | undefined} */ (activeWin() && $$('[data-into]', activeWin().view)[n - 1]);
  if (!b) return false;
  b.click();
  return true;
}

/** 오른쪽 메뉴에서 고른 일 — 창의 '보기' 단추와 같은 것이면 그 단추를 누른 것처럼 */
function doVerb(w, act) {
  const same = JSON.stringify(act);
  const seen = (w.screen?.blocks || []).flatMap((b) => (b.type === 'buttons' ? b.items || [] : [])).find((x) => x.into === 'view' && JSON.stringify(x.do) === same);
  return seen ? runInto(w, seen.id, act) : doCommand(w, act);
}

const actionLabel = (tab, name) => (stateOf(tab).catalog?.actions || []).find((a) => a.name === name)?.label || name;

/** 화면 자료의 명령 — 열기 · 폼 · 실행 · 보기 · 설명서 · 맡기기 · 객체 (낱말 V2_UI.commands) */
async function doCommand(w, cmd) {
  if (!cmd) return;
  const { tab } = w;
  if (typeof cmd.form === 'string' || typeof cmd.run === 'string') keepWin(w);   // 여기서 일을 시작했다 — 다음 것을 눌러도 남게 (S16)
  try {
    if (typeof cmd.open === 'string') await openWin(tab, cmd.open, typeof cmd.name === 'string' && cmd.name ? [cmd.name] : []);
    else if (cmd.object && typeof cmd.object === 'object') {
      const names = Array.isArray(cmd.object.names) ? cmd.object.names.filter((n) => typeof n === 'string') : [];
      await openWin(tab, typeof cmd.object.path === 'string' ? cmd.object.path : w.path, names);
    } else if (Array.isArray(cmd.grid) && w.path) await openGrid(tab, w.path, cmd.grid);
    else if (typeof cmd.ask === 'string') emit('term-paste', cmd.ask);
    else if (typeof cmd.docs === 'string' || cmd.docs === true) openDocs(typeof cmd.docs === 'string' ? cmd.docs : '');
    else if (typeof cmd.view === 'string' && w.path) await openWin(tab, w.path, cmd.view ? [cmd.view] : []);
    else if (typeof cmd.form === 'string') {
      w.formBy = doAttr(cmd);
      if (await openForm(w, cmd.form, cmd.values || {})) focusForm(w);
    } else if (typeof cmd.run === 'string') {
      if (!w.path) { await runProject(w, cmd.run, cmd.values); return; }
      const r = await doing(tab, { key: w, label: `${titleOf(w)} — ${actionLabel(tab, cmd.run)}` }, (work) => call(tab, 'run', { path: w.path, action: cmd.run, values: cmd.values || {}, revision: revisionOf(w) }, work));
      if (alive(w)) await finish(tab, w.path, r, { w });
    }
  } catch (e) {
    showError(w, e);
  }
}

/** 설명서의 분석 장 — file: equion 문서의 파일 이름('….md#절'), 비면 장의 첫 쪽 */
export function openDocs(file = '') {
  const [name, anchor] = file.split('#');
  showManual({ file: name || '11', anchor: anchor ? `#${anchor}` : '' });
}

/** 맨 위 줄의 할 일 메뉴 — 고르면 지금 창(결과 창이면 파일 전체의 창)에 그 폼이 열린다 */
function groupMenu(button) {
  const { tab } = S;
  const st = stateOf(tab);
  const items = (st.catalog?.actions || []).filter((a) => a.group === button.dataset.group).map((a) => ({
    label: a.label, hint: a.name, tip: [a.help, a.example].filter(Boolean).join('\n'),
    action: async () => {
      if (a.name === 'undo' || a.name === 'redo') { await undoFile(a.name === 'undo'); return; }   // 단추와 같은 길 — 남이 한 일이면 묻는다 (S8)
      const w = st.active?.kind === 'object' ? st.active : await openWin(tab, st.active.path, []);
      await doCommand(w, { form: a.name });
    },
  }));
  const r = screenRect(button);
  showMenu(r.left, r.bottom + 2, items);
}

/** 폼의 '실행' */
async function runForm(w) {
  if (!w.form || w.running) return;
  if (!w.path) { await runProjectForm(w); return; }
  w.running = true;
  w.runNote = '';
  const info = runInfo(w);
  if (info) info.textContent = t('계산하는 중…');
  const stop = formBox(w).querySelector('[data-act=stop]');
  const submit = /** @type {HTMLButtonElement | null} */ (formBox(w).querySelector('[type=submit]'));
  if (stop) /** @type {HTMLElement} */ (stop).hidden = false;
  if (submit) submit.disabled = true;
  try {
    const values = readForm(w);
    const r = await doing(w.tab, { key: w, label: `${titleOf(w)} — ${actionLabel(w.tab, w.form.action)}` }, (work) => call(w.tab, 'run', { path: w.path, action: w.form.action, values, revision: revisionOf(w) }, work));
    w.touched = false;
    // 고친 뒤 폼은 새 내용으로 다시 그려진다 — 그때도 이 한 줄이 남게 (forms.js 의 drawForm)
    w.runNote = r.changed ? t('고쳤습니다 — {summary}', { summary: r.summary || '' }) : t('끝났습니다');
    if (alive(w)) {
      if (runInfo(w)) runInfo(w).textContent = w.runNote;
      await finish(w.tab, w.path, r, { w });
    }
  } catch (e) {
    const input = ['input', 'cancelled'].includes(/** @type {any} */ (e).kind) && runInfo(w);
    if (runInfo(w)) runInfo(w).textContent = input ? /** @type {any} */ (e).message : '';   // 칸을 잘못 적은 까닭은 누른 단추 옆에
    if (!input) {
      showError(w, e);
      w.el.scrollTop = 0;   // 알림은 창의 머리 아래에 있다 — 긴 폼 끝에서 눌러도 보이게
    }
  } finally {
    w.running = false;
    const again = /** @type {HTMLButtonElement | null} */ (formBox(w).querySelector('[type=submit]'));
    const stop2 = /** @type {HTMLElement | null} */ (formBox(w).querySelector('[data-act=stop]'));
    if (again) again.disabled = w.form?.ready === false;
    if (stop2) stop2.hidden = true;
    if (w.dirty && w.drawn && shownNow(w)) draw(w);   // 계산하는 동안 밖에서 고친 것
  }
}

const rest = (ms) => new Promise((done) => { setTimeout(done, ms); });

/** 명령 줄의 한 줄 — equion 의 line 으로만 간다 */
async function runLine(tab, path, text) {
  const st = stateOf(tab);
  try {
    let r;
    for (let i = 0; !r; i += 1) {
      try {
        r = await doing(tab, { key: `line:${path}`, label: text, back: () => part('.st-dock .eq-input')?.focus() }, (work) => call(tab, 'line', { path, text, revision: st.outlines.get(path)?.revision ?? null }, work));
      } catch (e) {
        if (/** @type {any} */ (e).kind !== 'busy' || i >= 4) throw e;
        await rest(600);   // 터미널이 같은 파일을 쓰는 중 — 잠시 뒤 다시
      }
    }
    if (tab !== S.tab) { noteOutput(tab, path, { cmd: r.command || text, typed: text, summary: r.summary || '', md: r.md, changed: !!r.changed }); if (r.changed) await applied(tab, path); return { ok: true }; }
    if (r.help) await putResult(resultWin(tab, path), r, text);
    else await finish(tab, path, r, { typed: text });
    return { ok: true };
  } catch (e) {
    const err = /** @type {any} */ (e);
    if (err.kind === 'input' || err.kind === 'denied') {
      noteOutput(tab, path, { cmd: text, error: err.message, changed: false });
      return { ok: false, bad: true, error: err.message };
    }
    if (err.kind === 'conflict') {   // 폼과 달리 줄은 지금 파일에 대고 친 것 — 새 내용을 읽어 두고 한 번 더 누르게
      await loadOutline(tab, path).catch(() => {});
      if (tab === S.tab) drawFiles();
      changedOutside(tab, path);
      return { ok: false, error: t('그사이 파일이 바뀌어 하지 않았습니다 — 새 내용을 읽었습니다. Enter 를 다시 누르면 합니다') };
    }
    return { ok: false, error: err.message };
  }
}

/** 명령의 설명서 — '? est' (모르는 이름이면 equion 이 까닭과 꼴 표를) */
async function lineHelp(tab, path, topic) {
  const text = topic ? `? ${topic}` : '?';
  try {
    await putResult(resultWin(tab, path), await call(tab, 'line', { path, text }), text);
  } catch (e) {
    toast(/** @type {any} */ (e).message, 'error');
  }
}

/** 맨 아래의 명령 줄을 지금 창의 파일에 맞춘다 — 고칠 수 있는 프로젝트의 파일에만 */
function syncLine() {
  const tab = S.tab;
  const path = tab ? stateOf(tab).active?.path || '' : '';
  part('.st-dock').hidden = !path || tab.readonly;
  if (!path || tab.readonly || !engineInfo().ready) { dropLine(); return; }
  attachLine(part('.st-dock'), tab, {
    path,
    quick: stateOf(tab).quick,
    call: (op, args) => call(tab, op, args),
    scroller: () => { const w = stateOf(tab).active; return w ? q(w, '.st-grid') || w.el : null; },
    run: (text) => runLine(tab, path, text),
    help: (topic) => lineHelp(tab, path, topic),
    stop: () => stopDoing(tab, `line:${path}`),
  });
}

// ---- 새 작업 파일 -----------------------------------------------------------------------

/** 시작 화면의 블록을 폼의 앞뒤로 나눠 그린다. 폼은 그대로 두고 (적던 것을 지키려고) 블록만 다시 그릴 때도 쓴다 */
function startBlocks(w, screen) {
  const pre = [];
  const post = [];
  let form = null;
  for (const b of screen.blocks || []) {
    if (b.type === 'form' && !form) form = b;
    else (form ? post : pre).push(b);
  }
  for (const [sel, list] of /** @type {[string, any[]][]} */ ([['.eq-before', pre], ['.eq-after', post]])) {
    const box = q(w, sel);
    setHtml(box, list.map((b) => blockHtml(b)));
    box.hidden = !list.length;
  }
  return form;
}

async function drawStart(w) {
  const keep = w.drawn && w.touched;
  w.dirty = '';
  drawHead(w);
  try {
    if (!engineInfo().ready) throw Object.assign(new Error(engineInfo().problem || ''), { kind: 'missing' });
    const screen = await call(w.tab, 'screen', { name: 'start', context: startContext(w.tab) });
    if (!alive(w)) return;
    const form = startBlocks(w, screen);
    w.drawn = true;
    if (form && !keep && !w.tab.readonly) await openForm(w, form.action, form.values || {});
    if (w.tab.readonly) notice(w, t('보기만 하는 프로젝트라 새 작업 파일을 만들지 않습니다 — 폴더를 복사해서 여세요'));
  } catch (e) {
    showError(w, e);
  }
}

/** 새 파일 폼의 '만들기' */
async function runProjectForm(w) {
  const info = runInfo(w);
  const submit = /** @type {HTMLButtonElement | null} */ (formBox(w).querySelector('[type=submit]'));
  w.running = true;
  if (info) info.textContent = t('만드는 중…');
  if (submit) submit.disabled = true;
  try {
    await runProject(w, w.form.action, readForm(w));
  } catch (e) {
    if (info) info.textContent = /** @type {any} */ (e).message;
  } finally {
    w.running = false;
    if (submit?.isConnected) submit.disabled = w.form?.ready === false;
  }
}

async function runProject(w, action, values) {
  const { tab } = w;
  const r = await doing(tab, { key: w, label: t('새 작업 파일') }, (work) => call(tab, 'run', { action, values: values || {}, context: startContext(tab) }, work));
  await refreshList(tab);
  if (!r.open) return;
  if (r.notice) stateOf(tab).pending = { path: r.open, notice: r.notice };
  toast(t('만들었습니다: {path}', { path: r.open }));
  closeWin(w, { focus: false });
  await openWin(tab, r.open);
}

// ---- 이벤트 ---------------------------------------------------------------------------

export function askAi() {
  const w = activeWin();
  emit('term-paste', S.tab ? askPrompt(S.tab, w?.path || '', w?.names || []) : '');
}

const winAt = (target) => {
  const el = target.closest?.('.st-win');
  return el && S.tab ? stateOf(S.tab).wins.find((w) => w.el === el) || null : null;
};

function onClick(e) {
  const target = /** @type {HTMLElement} */ (e.target);
  const act = /** @type {HTMLElement | null} */ (target.closest('[data-act]'));
  const w = winAt(target);
  if (!w) { if (act?.dataset.act === 'new') openStart(); return; }
  const pick = /** @type {HTMLElement | null} */ (target.closest('[data-pick]'));
  if (pick) { pickValue(w, pick); return; }
  const grip = /** @type {HTMLElement | null} */ (target.closest('.st-grip'));
  if (grip) { gripMenu(w, grip); return; }
  const cmd = /** @type {HTMLElement | null} */ (target.closest('[data-do]'));
  if (cmd) {
    const what = parseDo(cmd.dataset.do);
    if (cmd.dataset.into && typeof what?.run === 'string') runInto(w, cmd.dataset.vid || '', what);
    else doCommand(w, what);
    return;
  }
  if (gridAct(w, act?.dataset.act)) return;
  switch (act?.dataset.act) {
    case 'copy': if (w.md) copyText(w.md).then(() => toast(t('복사했습니다'))); break;
    case 'send': sendOut(w, act); break;
    case 'panel-copy': copyPanel(act); break;
    case 'more': moreMenu(act); break;
    case 'close-form': closeForm(w); w.el.focus({ preventScroll: true }); break;
    case 'stop': stopDoing(w.tab, w); break;
    case 'reload': loadOutline(w.tab, w.path).then(() => { drawFiles(); w.dirty = 'other'; draw(w); }, (err) => showError(w, err)); break;
    case 'retry': draw(w); break;
    case 'close': closeWin(w); break;
    default: break;
  }
}

function tabMenu(w, x, y) {
  const st = stateOf(w.tab);
  const others = st.wins.filter((o) => o !== w);
  showMenu(x, y, menuGroups([
    ...(others.length && !(shapeNow() && shownWins().includes(w)) && w !== st.active ? [{ label: t('지금 창 옆에 놓기'), action: () => { if (!st.layout.tiles) setTiles('cols'); activate(w.tab, w, { side: true }); } }] : []),
    ...(w.peek ? [{ label: t('창으로 남기기'), action: () => keepWin(w) }] : []),
    { label: t('닫기'), hint: 'Ctrl+W', action: () => closeWin(w) },
    ...(others.length ? [{ label: t('다른 창 모두 닫기'), action: () => { others.forEach((o) => closeWin(o)); activate(w.tab, w); } }, { label: t('모두 닫기'), action: () => { [...others, w].forEach((o) => closeWin(o)); } }] : []),
  ], w.path ? [
    { label: t('{ai} 에게 맡기기', { ai: aiName() }), send: true, action: () => emit('term-paste', askPrompt(w.tab, w.path, w.names)) },
    { label: t('경로 복사'), action: () => copyText(w.path) },
  ] : []));
}

export function initWindows() {
  setOpener({
    open: (tab, path, names, opt) => openWin(tab, path, names, opt),
    changed: changedOutside,
    gone: goneOutside,
    listed: async (tab) => {   // 파일이 생기거나 없어졌다 — 시작 화면의 목록 (적던 폼은 그대로)
      const w = stateOf(tab).wins.find((x) => x.kind === 'start' && x.drawn);
      if (w) { try { startBlocks(w, await call(tab, 'screen', { name: 'start', context: startContext(tab) })); } catch { /* 다음 알림 때 다시 */ } }
    },
  });
  initSend(winsBox(), winAt);
  initGrid({ saved: gridSaved, notice, open: (tab, path, names) => openWin(tab, path, names), tabs: () => { if (S.tab) drawTabs(); }, renamed: (w) => { drawHead(w); if (S.tab) drawTabs(); save(w.tab); } });
  initUndo({
    renamed: moveNames,
    done: async (tab, path) => { await applied(tab, path, null, 'undo'); await refreshLog(tab, path); },
    reread: async (tab, path) => { await loadOutline(tab, path); if (tab === S.tab) drawFiles(); await refreshWins(tab, path, 'other'); await refreshLog(tab, path); },
    windows: (tab, path) => stateOf(tab).wins.filter((w) => w.path === path && (w.kind === 'object' || w.kind === 'grid')).map((w) => ({ id: w.id, kind: w.kind, names: w.names, active: w === stateOf(tab).active })),
    open: (tab, path) => openWin(tab, path),
    reopen: async (tab, path, x) => {
      if (findWin(tab, x.kind, path, x.names)) return;
      if (x.active) { await showWin(tab, x.kind, path, x.names); return; }
      stateOf(tab).wins.push(makeWin(tab, x.kind, path, x.names));
      drawTabs();
      save(tab);
    },
  });
  setShowAgain((tab, path, entry) => { putResult(resultWin(tab, path), { md: entry.md, command: entry.cmd, view: entry.view }, entry.typed || ''); });
  initTiles((redraw) => { showActive(); if (redraw && S.tab) drawBeside(S.tab); });
  const box = winsBox();
  for (const type of ['pointerdown', 'focusin']) box.addEventListener(type, (e) => { const w = winAt(/** @type {HTMLElement} */ (e.target)); if (w) lookTo(w); }, true);
  box.addEventListener('click', onClick);
  box.addEventListener('submit', (e) => {
    e.preventDefault();
    const w = winAt(/** @type {HTMLElement} */ (e.target));
    if (w) runForm(w);
  });
  for (const type of ['input', 'change']) {
    box.addEventListener(type, (e) => {
      const target = /** @type {HTMLElement} */ (e.target);
      const w = target.closest('.eq-form') ? winAt(target) : null;
      if (w) onFormInput(w, e);
    });
  }
  box.addEventListener('keydown', (e) => {   // 폼의 Esc — 닫고 창으로
    const w = e.key === 'Escape' && !e.isComposing && /** @type {HTMLElement} */ (e.target).closest('.eq-form') ? winAt(e.target) : null;
    if (!w?.path || !w.form) return;
    closeForm(w);
    w.el.focus({ preventScroll: true });
    e.preventDefault();
    e.stopPropagation();
  });
  part('.st-top').addEventListener('click', (e) => {
    const b = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.eq-group'));
    if (b) groupMenu(b);
    const top = /** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.st-part, .st-old'));
    if (top) { if (top.dataset.do) topDo(parseDo(top.dataset.do)); else staleMenu(top); }
  });
  const tabs = part('.st-tabs');
  const tabAt = (e) => { const id = Number(/** @type {HTMLElement | null} */ (/** @type {HTMLElement} */ (e.target).closest('.st-tab'))?.dataset.win); return S.tab ? stateOf(S.tab).wins.find((w) => w.id === id) : null; };
  tabs.addEventListener('click', (e) => {
    const w = tabAt(e);
    if (!w) return;
    if (/** @type {HTMLElement} */ (e.target).closest('[data-close]')) closeWin(w);
    else {
      if (e.detail > 1) keepWin(w);   // 누를 때마다 탭 줄을 다시 그려 dblclick 은 탭에 오지 않는다
      activate(S.tab, w);
    }
  });
  tabs.addEventListener('mousedown', (e) => { if (e.button === 1) e.preventDefault(); });
  tabs.addEventListener('auxclick', (e) => { const w = e.button === 1 ? tabAt(e) : null; if (w) closeWin(w); });
  tabs.addEventListener('contextmenu', (e) => { const w = tabAt(e); if (w) { e.preventDefault(); tabMenu(w, e.clientX, e.clientY); } });
  tabs.addEventListener('keydown', (e) => {
    if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
    stepWin(e.key === 'ArrowRight' ? 1 : -1);
    tabs.querySelector('.st-tab.active [role=tab]')?.focus();
    e.preventDefault();
    e.stopPropagation();
  });
}

/** 화면이 바뀌었다 — 밝음과 어둠·색 조합·수식 설정이 달라졌을 때만 결과를 다시 그린다. 문서 스타일을 바꾸는 것만으로는 아무것도 달라지지 않는다 (S15) */
const lookNow = () => [document.documentElement.dataset.ui, defaultColors(), S.config.math, S.config.md_breaks].join('|');
let look = '';
export function restyle() {
  if (!S.tab || look === lookNow()) return;
  look = lookNow();
  for (const w of stateOf(S.tab).wins) {
    if (w.md) paint(w);
    restyleForm(w);
  }
}

/** 저장하지 않은 칸이 있는 작업 파일들 — 프로젝트를 닫거나 앱을 끄기 전에 코어가 묻는다 (ext.js 의 addUnsaved) */
export const unsavedWins = (tab) => (tab.studio?.wins || []).filter(gridDraft).map((w) => w.path);

/** 닫힌 프로젝트의 창을 치운다 */
export function dropTabs() {
  const live = new Set(S.tabs.flatMap((tab) => (tab.studio ? tab.studio.wins.map((w) => w.el) : [])));
  for (const el of [...winsBox().children]) if (el.classList.contains('st-win') && !live.has(el)) el.remove();
}
